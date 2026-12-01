# Encrypted backup — Mã hóa bản sao lưu an toàn và vẫn khôi phục được dữ liệu

## 1. Encrypted backup là gì?

**Encrypted backup** là bản sao dữ liệu phục vụ mục đích khôi phục, được **mã hóa bằng thuật toán và khóa được quản lý phù hợp** để hạn chế người không có quyền truy cập nội dung khi backup nằm trong kho lưu, được truyền qua mạng hoặc chuyển tới môi trường phục hồi.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chương **Backup và bản sao** không chỉ dạy bật tùy chọn encryption. Nó yêu cầu hiểu **phân loại dữ liệu, tối thiểu hóa, giới hạn mục đích, quyền truy cập, retention, hard delete, bản sao phái sinh và ngăn dữ liệu cũ xuất hiện trở lại khi restore**. Backup là một **bản sao dữ liệu có quyền, thời hạn và rủi ro riêng**, không phải một kho ngoại lệ được phép giữ mọi thông tin vô thời hạn.

Một chuỗi backup có thể gồm:

~~~text
Production DB and application objects
  -> snapshot/export/incremental backup job
  -> temporary buffers/staging
  -> compression/deduplication
  -> encryption/envelope encryption
  -> backup repository + replicas + archives
  -> catalog/manifests + recovery metadata
  -> restore into restricted recovery environment
~~~

Ở mỗi bước, phải biết **dữ liệu đang là bản rõ hay bản mã, khóa ở đâu, ai có quyền giải mã, copy nào còn tồn tại và khi nào sẽ bị xóa**.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt mã hóa dữ liệu nguồn, mã hóa khi truyền, mã hóa backup và mã hóa phía provider.
2. Thiết kế mô hình **confidentiality, integrity, availability và recoverability** cho backup.
3. Mô tả envelope encryption, khóa dữ liệu, khóa bọc, KMS/HSM và vòng đời khóa.
4. Chọn phạm vi khóa theo dataset/tenant/backup set nhưng không làm mất dữ liệu ngoài scope.
5. Hiểu giới hạn giữa mã hóa backup với immutability, chống ransomware và hard deletion.
6. Phân loại và hạn chế quyền trên snapshot, dump, log, manifest, catalog và metadata.
7. Quản lý encryption cho full/incremental/differential backups, object versions và replicas.
8. Thiết kế restore workflow có kiểm tra quyền, khóa, integrity, deletion ledger và data minimization.
9. Lập retention, key rotation, key retirement và crypto-erasure có điều kiện.
10. Xây chính sách YAML, pseudo-workflow, ma trận kiểm thử, tình huống và checklist triển khai.

## 2. Encryption bảo vệ gì và không bảo vệ gì?

| Mục tiêu | Mã hóa backup giúp gì? | Cần biện pháp khác |
|---|---|---|
| **Confidentiality at rest** | Hạn khả năng đọc bản sao khi không có khóa | Key access, identity, isolation, audit |
| **Confidentiality in transit** | Bảo vệ dữ liệu chuyển qua kênh mã hóa phù hợp | TLS/mTLS và quản lý endpoint |
| **Integrity** | AEAD/MAC có thể phát hiện thay đổi trong phạm vi được xác thực | Signed manifests, hashes, independent verification |
| **Availability** | Bản mã có thể lưu ở nhiều vị trí an toàn | DR architecture, redundancy, monitoring |
| **Recoverability** | Có thể khôi phục khi còn khóa và chain đầy đủ | Key escrow phù hợp, drills, restore procedures |
| **Ransomware resilience** | Kẻ lấy riêng bản mã có thể khó đọc nội dung | Immutability, separate privileges, offline/isolated copies |
| **Retention compliance** | Có thể bảo vệ dữ liệu khi phải giữ bản sao | Expiration, legal hold và policy review |
| **Data deletion** | Có thể hỗ trợ crypto-erasure trong một số thiết kế | Active deletion, restore gate, physical copy lifecycle |
| **Data minimization** | Không thay đổi số trường hay chủ thể trong backup | Scope backup/purpose, classification và selective backup |
| **Vendor governance** | Hạn truy cập bản rõ nếu provider không giữ khóa | Contract, regional placement, subprocessors, access policies |

**Mã hóa không xóa dữ liệu thừa.** Một backup chứa full customer profile vẫn là bản sao có rủi ro và thời hạn xử lý, kể cả khi mã hóa bằng thuật toán mạnh.

### 2.1. Mã hóa không ngăn thao tác được phép nhưng sai mục đích

Một admin có quyền giải mã và restore có thể truy cập thông tin nhạy cảm nếu không có authorization, segregation of duties và audit. Encryption chỉ hữu ích khi **khóa và hành động giải mã được kiểm soát độc lập với quyền xem/ghi object**, ở mức phù hợp với threat model.

### 2.2. Mã hóa không tự bảo đảm không bị xóa/sửa

Kẻ tấn công có quyền xóa cả encrypted backup và key có thể làm mất khả năng khôi phục. Một bản mã bị sửa có thể không giải mã thành công, nhưng dù phát hiện được sửa đổi vẫn không tạo ra bản backup thay thế. **Encryption + authenticated integrity + immutable/isolated copies + restore testing** phục vụ những rủi ro khác nhau.

## 3. Threat model cho encrypted backup

Trước khi chọn công nghệ, cần mô tả tài sản và đường tấn công.

### 3.1. Tài sản cần bảo vệ

- Nội dung dữ liệu nguồn trong bản backup, gồm PII, secrets, hồ sơ nghiệp vụ, log.
- Backup catalog, manifests, filenames, object keys, metadata, bảng ánh xạ và version.
- Khóa dữ liệu, wrapping keys, KMS policies, credentials, recovery shares.
- Backup job definitions, schedules, destination ACLs và service identities.
- Temporary files, memory buffers, compression archives, chunks/dedup index.
- Replica/cross-region copies, offline media, vendor backups.
- Restore scripts, approval records, deletion barriers và audit events.

### 3.2. Những rủi ro đặc trưng

| Threat | Kịch bản | Thiết kế phòng vệ |
|---|---|---|
| **Backup theft** | Lộ file dump từ storage | Encrypt at rest với key management độc lập |
| **Misconfigured bucket/share** | Object public hoặc link bị forward | Private ACL, scoped downloads, review sharing |
| **Key compromise** | Service identity đọc backup và decrypt key | Least privilege, IAM separation, KMS audit, rotation |
| **Insider misuse** | Admin giải mã backup phục vụ mục đích không duyệt | Approval, purpose controls, restore isolation, audit |
| **Ransomware** | Xóa/mã hóa production và backup | Isolated/immutable/offline copies, admin separation |
| **Data corruption** | Block/snapshot hỏng | Integrity checks, restore drills, redundant copies |
| **Key loss** | Key bị destroy trước retention expiry | Key lifecycle/escrow và restore tests |
| **Metadata leakage** | Backup filename chứa email hay tenant bí mật | Opaque naming, metadata minimization |
| **Cross-tenant restore** | Snapshot tenant A được mở ở tenant B | Tenant-scoped authorization and restore checks |
| **Old-data resurrection** | Restore backup trước khi có deletion | Deletion/restriction ledger + restore gate |
| **Unapproved replication** | Copy tới region/vendor khác | Destination allowlist, classification and copy registry |
| **Retention drift** | Bản mã được giữ vô hạn “vì đã mã hóa” | Expiry, hold review, disposal verification |

### 3.3. Câu hỏi threat modeling

1. Kẻ tấn công có thể lấy **ciphertext**, **khóa**, hay cả hai?
2. KMS có cùng admin domain với storage không?
3. Backup endpoint/worker có quyền đọc production secrets không cần thiết?
4. Backup format có **authentication/integrity** hay chỉ confidentiality?
5. Có thể phát hiện rollback xuống snapshot cũ không?
6. Đối tượng nào được phép restore, ở môi trường nào, vì mục đích gì?
7. Những backup nào phải giữ nguyên vì hold/DR và backup nào phải đến hạn xóa?
8. Nếu một key/copy bị mất, có còn khả năng restore dataset hợp lệ?

## 4. Những lớp mã hóa trong một quy trình backup

### 4.1. Encryption at rest tại nguồn

Cơ sở dữ liệu có thể mã hóa disk/volume hoặc tablespace; điều này bảo vệ **nơi lưu nguồn** trong phạm vi cơ chế. Nhưng một `pg_dump` hoặc logical export có thể tạo **file plaintext** dù disk nguồn đã mã hóa. Không suy rằng source TDE tự động mã hóa mọi file export.

### 4.2. Encryption in transit

Backup job gửi nội dung qua network cần kết nối được xác thực và mã hóa tương thích: TLS, mTLS hoặc secure transport do nền tảng hỗ trợ. TLS bảo vệ **kênh**, không khiến bản sao ở destination tự mã hóa at rest.

### 4.3. Backup-side encryption trước khi ghi

Có thể mã hóa bản backup **trước khi chuyển** tới object storage, làm giảm số trust boundaries nơi plaintext được cung cấp. Nhưng pipeline vẫn có thể có plaintext trong memory/staging, và job decrypt/restore cần keys.

### 4.4. Provider-managed encryption at rest

Object storage có thể cung cấp server-side encryption, sử dụng keys do provider hoặc khách hàng quản lý tùy cấu hình. Khi đó provider/storage service có thể có vai trò trong việc giải mã theo quyền; phải đánh giá **key ownership, IAM, logs, access path, regional coverage** và không đơn giản coi “SSE enabled” là zero-knowledge.

### 4.5. Double/envelope encryption

Một bản backup có thể vừa được client-side encrypted vừa nằm trên volume/bucket mã hóa. Hai lớp không tự nhân đôi mức an toàn nếu **cùng danh tính có thể đọc cả keys và ciphertext**, hoặc metadata/chunks ngoài layer chưa được bảo vệ.

### 4.6. Ma trận lớp bảo vệ

| Lớp | Nơi thường áp | Giới hạn |
|---|---|---|
| Source disk encryption | Disk/tablespace | Logical export có thể ở plaintext |
| TLS | Network | Data at rest không được bảo vệ bởi TLS |
| Client-side backup encryption | Backup producer | Key lifecycle và restore path cần xử lý |
| Server-side object encryption | Storage backend | Provider/storage permissions có thể giải mã |
| Backup archive encryption | Full/incremental archive | Header/catalog/filename có thể còn metadata |
| Encrypted replicas | Secondary region/provider | Phải xác minh replication thực dùng key chính sách |
| Encrypted local restore workspace | DR worker/volume | Giải mã trong memory và logs vẫn cần bảo vệ |

## 5. Cấu trúc envelope encryption

**Envelope encryption** thường dùng một **data encryption key (DEK)** để mã hóa payload và một khóa khác (**key encryption key, KEK**, đôi khi nằm dưới KMS/HSM) để bọc DEK. Việc tách khóa giúp quản lý access/rotation của key hierarchy ở mức phù hợp.

~~~mermaid
flowchart TD
  A["Backup plaintext in restricted worker"] --> B["Generate per-backup data key DEK"]
  B --> C["Authenticated encryption<br/>ciphertext + integrity tag"]
  A --> C
  D["KMS / HSM-backed wrapping key KEK"] --> E["Wrap DEK under key policy"]
  B --> E
  C --> F["Encrypted backup object"]
  E --> G["Wrapped DEK metadata"]
  F --> H["Private versioned backup repository"]
  G --> H
  H --> I["Restricted restore worker"]
  I --> J["Authorize + unwrap DEK<br/>through KMS policy"]
  J --> K["Verify integrity + decrypt"]
  K --> L["Isolated restore and deletion gate"]
~~~

### 5.1. Vai trò DEK/KEK

- **DEK:** khóa dùng cho bản dữ liệu hoặc đối tượng backup theo phạm vi thiết kế.
- **KEK:** khóa bảo vệ DEK, thường gắn với key management service hoặc phần cứng bảo vệ khóa.
- **Wrapped DEK:** giá trị có thể lưu cạnh ciphertext nếu cơ chế wrapping phù hợp và IAM cho phép.
- **Key ID/version:** metadata nhận diện khóa cần dùng khi restore; không phải nội dung key.
- **Nonce/IV và authentication tag:** tham số cần được quản lý theo thuật toán cụ thể.
- **AAD (Additional Authenticated Data):** có thể ràng buộc context như backup-set ID/tenant/format version nếu encryption mode hỗ trợ và quy trình xác minh nhất quán.

### 5.2. Mã hóa có xác thực

Nên ưu tiên các cơ chế mã hóa có bảo đảm xác thực tính toàn vẹn phù hợp, ví dụ **AEAD** (như AES-GCM hoặc ChaCha20-Poly1305 khi đáp ứng policy/nền tảng). Không dùng thuật toán tự chế hoặc chỉ gọi hàm encode/base64. Việc dùng AEAD còn cần quản lý nonce đúng: **tái sử dụng nonce với cùng khóa trong các mode không cho phép có thể phá an toàn**. Hãy dùng thư viện/vault/KMS/backup tool được đánh giá; không tự thiết kế IV theo timestamp rồi tin rằng luôn duy nhất.

### 5.3. Header và manifest được bảo vệ đến đâu?

Một archive có thể để lộ schema version, tenant ID, kích thước, object name, ngày backup hoặc danh sách file ngay cả khi payload đã mã hóa. Cần quyết định **metadata minimization**, opaque IDs, protection của manifest và integrity verification. Không nhất thiết mọi metadata đều phải mã hóa, nhưng phải **phân loại và hạn chế quyền**.

### 5.4. Đừng nhúng khóa trong bản backup

Không lưu raw DEK, password, private key hay cloud access credential **cạnh ciphertext dưới dạng có thể đọc được**. “Backup file được mã hóa, key.txt trong cùng ZIP” gần như vô hiệu hóa mục tiêu bảo mật. Key references và wrapped keys có thể lưu trong manifest khi thiết kế đảm bảo, nhưng **không phải secret plaintext**.

## 6. Vòng đời khóa: tạo, dùng, rotate, revoke, destroy

| Giai đoạn | Yêu cầu | Anti-pattern |
|---|---|---|
| **Generate** | Khóa ngẫu nhiên mạnh từ nguồn được đánh giá | Key từ password yếu hoặc giá trị đoán được |
| **Activate** | Gắn owner, scope, key ID/version | Key không rõ ai quản lý |
| **Use** | Quyền encrypt/decrypt theo workload/purpose | Một admin có mọi quyền ở mọi nơi |
| **Back up/recover keys** | Có kế hoạch recover hợp lệ, hạn quyền | Chỉ có một bản key trên laptop |
| **Rotate** | Đổi key/rewrap theo chính sách | Vô hiệu hóa key cũ khi còn backup cần restore |
| **Restrict** | Disable compromised access, review tác động | Vẫn cấp decrypt cho service không cần |
| **Retire** | Ngừng dùng để mã hóa dữ liệu mới | Tự xóa key trước mốc backup retention |
| **Destroy** | Destroy khi đủ điều kiện, có evidence | Tuyên bố tất cả dữ liệu đã xóa dù plaintext copies còn |

### 6.1. Key rotation có nhiều hình thức

- **Rotate KEK:** có thể rewrap DEK dưới key version mới mà không mã hóa lại toàn bộ payload, tùy kiến trúc.
- **Rotate DEK:** cần tạo ciphertext mới cho dữ liệu liên quan hoặc cơ chế re-encryption thích hợp.
- **Rotate credentials:** thay token/role cho phép gọi KMS, không nhất thiết thay encryption key.
- **Retire old key version:** chỉ khi không còn backup hợp lệ cần version đó hoặc đã chuyển/verify thành công.

Không áp dụng nguyên tắc “xóa key cũ mỗi 30 ngày” nếu backups phải phục hồi dữ liệu cũ trong vài tháng và chưa có rewrap plan.

### 6.2. KMS/HSM và quyền

KMS quản lý sử dụng/rotation của keys; HSM có thể hỗ trợ bảo vệ thao tác crypto theo tính năng. Nhưng việc **có HSM không tự bảo đảm IAM đúng**: một service role có permission decrypt trên mọi key vẫn có thể lạm dụng. Cần key policy theo workload/dataset, approver và audit, định danh riêng cho backup producer và restore operator.

### 6.3. Encryption context và tenant binding

Nếu nền tảng hỗ trợ encryption context/AAD, có thể ràng buộc backup-set ID, tenant/dataset và môi trường để giảm nguy cơ ciphertext bị dùng sai context. Không truyền thông tin nhạy cảm trong context nếu provider/audit có thể log chúng dạng plaintext. Context phải có integrity semantics đúng theo dịch vụ.

### 6.4. Key escrow và khả năng phục hồi

Một backup còn nguyên ciphertext nhưng không còn key thì **không thể phục hồi theo mục đích đã định**. Kế hoạch DR phải bảo đảm keys/key policy và identity khôi phục trong tình huống KMS/account/region gặp sự cố, đúng threat model và yêu cầu legal hold. Không sao chép key plaintext ra file văn bản không được bảo vệ chỉ để “chắc chắn”.

## 7. Phân quyền backup và key: tránh một actor nắm mọi thứ

### 7.1. Quyền nên tách

| Vai trò | Chức năng cần thiết | Không mặc định |
|---|---|---|
| **Backup scheduler** | Khởi tạo job đúng dataset | Xem plaintext mọi backup |
| **Backup writer** | Ghi object vào repo hạn quyền | Delete mọi versions hoặc decrypt tất cả |
| **KMS encrypt role** | Tạo/wrap DEK theo policy | Unwrap mọi DEK và grant cho người khác |
| **Backup inventory auditor** | Xem metadata/manifest phù hợp | Đọc file decrypted |
| **Restore approver** | Phê duyệt case và purpose | Tự truy cập plaintext |
| **Restore worker** | Tạm được decrypt đúng backup-set | Quyền decrypt vĩnh viễn toàn tổ chức |
| **Retention operator** | Quản lý lịch hết hạn/hold | Bỏ retention lock trái quy trình |
| **Security auditor** | Xem key usage/access evidence | Export key material |
| **Incident responder** | Break-glass có scope | Bypass mọi hold/approval vô thời hạn |

### 7.2. Quyền đọc ciphertext khác quyền giải mã

Một service có thể liệt kê hoặc di chuyển encrypted object mà không cần quyền decrypt. Một restore workflow phải **xác minh backup set, tenant, purpose và destination** trước khi cấp giải mã, không đơn thuần dựa vào việc actor có URL tải ciphertext.

### 7.3. Hạn blast radius

Nếu dùng một key chung cho toàn bộ backup của mọi tenant, compromise hoặc destroy key có thể ảnh hưởng rất rộng. Có thể chia theo backup set, dataset, region hoặc tenant tùy data map, chi phí, hiệu năng và yêu cầu xóa. Nhưng **một key/tenant cũng không tự đủ** nếu trong cùng tenant có records có retention/hold khác nhau. Key granularity phải phù hợp **đơn vị phục hồi và đơn vị xóa**.

## 8. Classification và minimization cho dữ liệu được backup

Mục đích backup là khôi phục dữ liệu cần thiết theo RPO/RTO và business continuity, **không phải nhân bản mọi thứ có thể đọc được**.

### 8.1. Asset-to-backup matrix

| Asset | Backup need | Dữ liệu cần cân nhắc |
|---|---|---|
| Database giao dịch | Phục hồi state/consistency | PII, payment references, retention |
| Object attachments | Phục hồi tài liệu còn mục đích | Chứng từ, ảnh, OCR, old versions |
| Application configs | Khôi phục cấu hình | Có thể chứa secrets/connection strings |
| Logs/APM | Khôi phục điều tra cần thiết nếu chính sách yêu cầu | Raw request/response PII |
| Cache | Thường có thể tái tạo, tùy ứng dụng | Không nên backup toàn cache nếu không cần |
| Derived search index | Có thể rebuild từ source | Raw snippet, index metadata |
| Analytics tables | Có thể tái tạo hoặc có purpose riêng | Subject linkability, retention |
| Development/test | Không mặc định sao chép production | Synthetic hoặc subset kiểm soát |
| Backup catalog/manifest | Cần để restore | Có thể tiết lộ structure/asset names |
| Keys/key policies | Cần khôi phục theo DR design | Bảo vệ ngoài backup repository |

### 8.2. Dữ liệu tạm không nên được nhân bản vì dễ làm

File staging, debug dumps, full request logs, expired export artifacts hoặc synthetic test data có thể không cần backup theo cùng policy như dữ liệu nghiệp vụ. Cần chọn **backup exclusions** theo owner, retention và khả năng rebuild. Loại trừ sai cũng gây mất dữ liệu, nên cần review hệ quả DR.

### 8.3. Retention của backup không tự theo retention của source

Dữ liệu nguồn có thể có deadline xóa trước khi một snapshot backup đến hạn. Cần thiết kế **backup retention và restore gate** để không tái phục vụ dữ liệu đã xóa; không suy rằng “backup luôn giữ tất cả 7 năm vì đã mã hóa”.

### 8.4. Data lineage cho bản sao

Một backup manifest tốt nên biết:

- `source_asset_ref`, tenant/dataset scope.
- Backup set/job/snapshot ID và loại full/incremental.
- Classification phù hợp cho bản sao.
- Encryption profile, key refs, algorithm/version không chứa key raw.
- Destinations, regions, replicas, providers.
- Creation/cutoff time, dependency chain.
- Retention/hold và review owner.
- Restore compatibility, deletion ledger checkpoint.
- Integrity verification references và disposition.

## 9. Full, incremental, differential và snapshot: mã hóa phần nào?

### 9.1. Full backup

Sao lưu dữ liệu cần thiết tại một mốc. Encryption có thể bảo vệ archive toàn phần nhưng cũng tạo **một bản mã lớn** với key/manifest cần quản lý. Nếu một key bị mất, một phần lớn lịch sử có thể không recover được.

### 9.2. Incremental backup

Lưu thay đổi kể từ một baseline/thời điểm theo định nghĩa sản phẩm. Khôi phục có thể cần **chuỗi full + incrementals liên tục**, cùng keys và metadata tương ứng. Một incremental thành công **không chứng minh cả recovery chain còn đầy đủ**.

### 9.3. Differential backup

Lưu thay đổi theo baseline full (tùy định nghĩa nền tảng). Thường giúp giảm số thành phần so với incremental chain dài, nhưng phải đánh giá chi phí/retention/restore. Không coi mọi giải pháp dùng chính xác cùng semantics.

### 9.4. Storage snapshots

Snapshot ở volume/block/object có thể được mã hóa bởi storage service, nhưng cần xác minh **snapshot encryption inheritance, replica keys, copy operations và sharing policies** trên nền tảng thực. Không tự suy “source volume encrypted nên mọi snapshots/cross-account copies cũng tuân key policy”.

### 9.5. Deduplication/compression

- Nén trước encryption thường hiệu quả hơn nén ciphertext, nhưng thực thi phải tránh plaintext artifact ngoài nơi kiểm soát.
- Deduplication giữa tenants có thể tiết lộ thông tin hiện diện hoặc tạo leakage qua metadata/timing tùy thiết kế.
- Global chunks và shared keys làm phức tạp selective delete/crypto-erasure theo tenant.
- Encrypted manifests/chunk indexes cần bảo vệ integrity và quyền.
- Không tự xây deterministic encryption cho cross-tenant dedup mà thiếu security review.

### 9.6. Recovery chain là đơn vị cần kiểm tra

Một chuỗi được coi là có thể phục hồi khi **full/incremental/snapshot components, catalog, wrapped keys, KMS access, integrity và restore procedure** đều được xác minh với data target. Thử giải mã một file nhỏ không chứng minh restore toàn bộ ứng dụng thành công.

## 10. Backup storage: cách ly, versioning và immutability

Một backup được mã hóa vẫn cần bảo vệ **khả năng tồn tại**.

~~~mermaid
flowchart TD
  A["Production workload"] --> B["Scoped backup producer"]
  B --> C["Encrypt + authenticate<br/>and create manifest"]
  C --> D["Primary backup repository<br/>private and versioned"]
  D --> E["Isolated copy / secondary account"]
  E --> F["Separate protection domain<br/>immutable or offline as justified"]
  K["KMS key lifecycle and policies"] --> C
  K --> G["Controlled restore service"]
  D --> G
  E --> G
  F --> G
  G --> H["Restricted recovery zone"]
  H --> I["Integrity, data quality,<br/>deletion/ACL restore gate"]
~~~

### 10.1. Versioning không phải immutability

Versioning giữ các phiên bản object nhưng một actor có quyền delete versions có thể phá nhiều phiên bản. Immutability/WORM hoặc retention lock phù hợp có thể bảo vệ khỏi xóa/sửa trong khoảng quy định; vẫn cần phân quyền, lifecycle và khả năng kiểm toán.

### 10.2. Mã hóa không chống ransomware phá hủy backup

Kẻ có quyền storage có thể xóa ciphertext, khiến dữ liệu không phục hồi được dù khóa vẫn an toàn. Kẻ có quyền KMS có thể disable/destroy keys hoặc thay policy gây gián đoạn. Cần **separate security domains, least privilege, isolated/offline copies, immutability và tập phục hồi đã thử nghiệm**.

### 10.3. Quy tắc nhiều bản sao là nguyên tắc, không phải một cấu hình mặc định

Nguyên tắc phân tán bản sao trên các failure domains khác nhau có thể tăng resilience, nhưng mỗi copy tạo thêm trách nhiệm **classification, encryption key, region, retention, recipient, deletion và cost**. Không nhân backup sang một cloud cá nhân hoặc vendor chưa duyệt chỉ để “có thêm bản”.

### 10.4. Backup copy phải có hồ sơ riêng

~~~text
backup_copy_registry:
  backup_set -> source assets / sensitivity / owners
  copy A -> primary encrypted repository
  copy B -> secondary protected region/account
  copy C -> offline or immutable tier (when justified)
  for each copy -> key policy, retention, hold, restore status
~~~

## 11. Retention, deletion và legal hold cho encrypted backups

Backup có thể giữ dữ liệu sau khi source record đã hard delete. Đây là **mâu thuẫn thời gian cần quản lý**, không phải lý do ngăn xóa dữ liệu nguồn.

### 11.1. Những lớp thời hạn khác nhau

- **Source retention:** dữ liệu nghiệp vụ còn được dùng/giữ theo căn cứ.
- **Backup retention:** snapshot còn tồn tại phục vụ DR trong thời hạn duyệt.
- **Key retention:** key versions còn để giải mã backup hợp lệ.
- **Catalog/manifest retention:** metadata phục vụ tìm/verify/restore.
- **Legal hold:** ngoại lệ có scope, thẩm quyền và release review.
- **Deletion ledger retention:** đủ để ngăn replay/restore dữ liệu đã xóa.
- **Audit retention:** chứng cứ job/restore/key usage theo purpose riêng.

Một key phải còn phục vụ backup hợp lệ nhưng không nên được giữ lâu hơn cần mà không lý do. Destroy key quá sớm có thể **mất khả năng phục hồi**; giữ key vô hạn làm tăng blast radius.

### 11.2. Legal hold không đồng nghĩa giữ mọi backup mãi mãi

Một hồ sơ/chứng từ nằm trong hold phải được xử lý theo scope. Nếu snapshot chứa cả dữ liệu ngoài hold, phải review khả năng tách/lưu bằng chứng tối thiểu hoặc kiểm soát chính sách retention, không tự biến một ngoại lệ nhỏ thành lý do giữ vô hạn toàn production snapshot.

### 11.3. Object versions và snapshot expiration

Xóa current backup object có thể chưa xóa noncurrent versions, replicas hoặc immutable copies. Cần inventory và lifecycle theo từng version, object lock, vùng lưu và policy expiration. Không tuyên bố disposed khi còn copy cần xử lý.

### 11.4. Crypto-erasure: cần thẩm định theo domain

Xóa hoặc vô hiệu hóa key có thể khiến ciphertext không thể giải mã trong phạm vi thiết kế, nhưng:

- Bản rõ có thể còn ở staging, logs, restore workspace hoặc người nhận.
- DEK/KEK copies, cache, backups hoặc escrow có thể còn.
- Key có thể dùng chung với backup khác đang còn nghĩa vụ.
- Ciphertext và metadata vẫn có thể tồn tại.
- Đánh giá pháp lý/retention có thể đòi cách xử lý khác.

Không dùng crypto-erasure như “nút xóa mọi data” nếu chưa có **key-to-data lineage** và evidence thích hợp.

## 12. Restore gate: phục hồi dữ liệu mà không làm sống lại thông tin đã xóa

Một backup chụp lúc 01:00 có thể chứa hồ sơ được xóa hợp lệ lúc 10:00. Nếu DR restore snapshot đó rồi mở API tại 11:00, hồ sơ có thể xuất hiện trở lại. **Encrypted backup chỉ bảo vệ bản copy khi chưa giải mã; không tự áp dụng các deletion decisions mới hơn snapshot**.

### 12.1. Quy trình restore có kiểm soát

~~~mermaid
flowchart TD
  A["Restore request<br/>actor + purpose + incident"] --> B["Authorize exact backup set<br/>target environment and recipients"]
  B --> C["Identify backup chain, manifest<br/>key versions and classifications"]
  C --> D["KMS grant for scoped decrypt"]
  D --> E["Verify authenticity/integrity<br/>and recovery chain"]
  E --> F["Restore into restricted environment<br/>no direct user serving"]
  F --> G["Load current deletion and<br/>restriction ledger"]
  G --> H["Reapply eligible deletes,<br/>labels, masking and ACLs"]
  H --> I["Rebuild/validate indexes and<br/>derived caches"]
  I --> J{"Data and policy checks pass?"}
  J -->|"No"| K["Quarantine / review / rollback"]
  J -->|"Yes"| L["Approve controlled cutover"]
  L --> M["Revoke temporary restore grants<br/>and clean staging"]
~~~

### 12.2. Các ranh giới cần xác minh

- Backup source có đúng tenant/asset, region và timestamp phù hợp case không?
- Key ID/version có khớp wrapped DEK và manifest không?
- Các incremental/differential parts có đầy đủ và đúng thứ tự không?
- Tính toàn vẹn và format có được kiểm tra trước khi phục vụ không?
- Môi trường restore có mạng, quyền và logging hạn chế không?
- Deletion ledger/restriction list sau backup snapshot có sẵn không?
- Đã apply lại current authorization và classification chưa?
- Có raw data đổ vào debug logs, analytics hoặc index mới không?
- Sau cutover đã revoke/deactivate temporary access và xử lý staging chưa?

### 12.3. Backups không phải kênh để truy xuất hồ sơ cũ

Một admin có quyền DR không được dùng snapshot như một “lối tắt” để xem dữ liệu người dùng đã xóa/hạn chế. Các request lấy chứng cứ cần dùng quy trình evidence/retention có căn cứ và quyền riêng. Recovery zone phải có **purpose-limited access**, không dùng làm data lake mới.

### 12.4. Restore test và production restore khác nhau

Một restore drill có thể dùng synthetic fixtures hoặc dữ liệu được cấp phép. Production restore khẩn cấp có rủi ro cao hơn: key access, external connectivity, cache, CDC replay, backups khác và trạng thái khách hàng có thể thay đổi. Cần playbook rõ các điểm no-go trước khi bật traffic.

## 13. KMS availability và tình huống mất khóa

Sao lưu mã hóa tốt phải xét **khi chỉ storage hoạt động, nhưng KMS/account/region gặp sự cố**.

### 13.1. Khóa mất không phải một lỗi “nhỏ”

Một encrypted archive có thể nguyên vẹn nhưng không khôi phục được nếu key version bị destroy, KMS không còn khả dụng hoặc IAM/credential mất. Do đó **encrypted-backup success** phải được đánh giá cùng **key-recoverability** chứ không chỉ “upload ciphertext thành công”.

### 13.2. Recovery dependencies

| Phụ thuộc | Nếu hỏng | Biện pháp |
|---|---|---|
| KMS service | Không unwrap data key | DR design cho key service và tested recovery |
| KMS key policy | Restore role không thể decrypt | Scoped emergency access có approval/audit |
| Key version | Backup cũ không giải mã | Retire đúng hạn, kiểm kê dependency |
| Provider account | Bị khóa hoặc compromise | Isolated account/copy và quyền DR phù hợp |
| Network/IAM | Worker không truy cập KMS/storage | Offline/runbook và pre-authorized recovery mechanism |
| Backup catalog | Không tìm được chain/key refs | Bảo vệ và dự phòng catalog |
| Escrow material | Bị lộ hoặc mất | Hạn quyền, separation of duties, kiểm thử |
| Recovery secrets | Mất cùng production secrets | Backup secret/key recovery ở trust domain phù hợp |

### 13.3. Không giải quyết bằng “copy raw keys vào wiki”

Khi cần có phương án recovery trong sự cố region, sử dụng cơ chế key backup/escrow/hierarchy được quản trị và test. Không đưa raw KEK, DEK, recovery shares hay mật khẩu vào README, spreadsheet, email hoặc backup manifest đọc công khai.

### 13.4. Thay đổi key policy cũng cần change control

Một thao tác disable key, revoke decrypt grants hoặc sửa IAM có thể làm hỏng restore dù ciphertext không đổi. Key policy changes nên được review tác động lên **backup sets còn retention**, test staged recovery và có cơ chế rollback/contingency được duyệt.

### 13.5. Phân biệt disable, schedule deletion, destroy

- Disable một key có thể tạm chặn decrypt nhưng chưa chứng minh key bị hủy.
- Schedule key deletion là một yêu cầu có thời hạn/trạng thái, chưa phải sự kiện đã destroy.
- Destroy key, tùy dịch vụ, phải được đối soát với versions/copies và khả năng khôi phục.
- Một key alias trỏ sang version mới không có nghĩa backup cũ đã tự re-encrypt.

Mọi evidence phải dùng trạng thái thực của provider/KMS và các backup dependencies.

## 14. Integrity, authenticity và chống rollback

Encryption thuần có thể không phát hiện mọi dạng thay đổi có chủ ý, tùy mode. Một backup cần **bảo mật, xác thực tính toàn vẹn và độ tin cậy của chain**.

### 14.1. Tầng kiểm chứng

| Tầng | Nhiệm vụ | Điểm cần chú ý |
|---|---|---|
| AEAD tag/MAC | Phát hiện thay đổi payload theo phạm vi auth | Bắt buộc verify trước dùng plaintext |
| Cryptographic digest | Kiểm tra bytes có khớp manifest | Hash không xác thực nguồn nếu manifest bị thay cùng lúc |
| Signed/authenticated manifest | Ràng buộc danh sách parts, version, scope | Quản trị signing key và anti-rollback |
| Source/database checks | Kiểm tra tính nhất quán dữ liệu | Không thể chỉ dựa vào checksum của archive |
| Backup chain validation | Đảm bảo full + incrementals phù hợp | Tránh thiếu đoạn hoặc sai thứ tự |
| Restore application test | Xác thực khả năng phục vụ và integrity nghiệp vụ | Tránh restore test chỉ “file unzip thành công” |
| Independent catalog/audit | Phát hiện sửa/xóa hoặc rollback | Access log và integrity bảo vệ khỏi cùng actor |

### 14.2. Digest không thay authentication

~~~text
archive.bin       -> SHA-256 digest
manifest.json     -> expected digest
~~~

Nếu kẻ tấn công sửa được **cả archive lẫn manifest**, hash vẫn khớp. Cần bảo vệ manifest bằng quyền, chữ ký/MAC hoặc hệ thống nguồn tin cậy độc lập tương xứng threat model. Ví dụ SHA-256 là minh họa checksum cryptographic; phải quản lý xác thực và khóa riêng khi cần.

### 14.3. Replay/rollback backup cũ

Một backup cũ có thể hoàn toàn hợp lệ về crypto nhưng không đúng state được phê duyệt: thiếu deletion decisions, security patches, policy labels hoặc revocation events. Vì vậy **authenticated archive ≠ authorized current restore**. Restore gate phải đối soát policy/state mới hơn snapshot.

### 14.4. Không để giải mã lỗi thành dữ liệu phục vụ

Nếu authentication tag hoặc manifest mismatch, không nên cố parse output từng phần rồi phát hành; quarantine, ghi status và phục hồi từ copy khác theo quy trình. Một lỗi decrypt không có nghĩa file chắc chắn bị tấn công — có thể do key/nonce/format sai — nhưng phải **ngừng sử dụng** cho đến khi được xác minh.

## 15. Automation cho backup job: tránh raw temporary copies

Mã hóa tại bước cuối vẫn để lại nguy cơ nếu pipeline đã tạo file plaintext ở vùng tạm chưa được bảo vệ.

### 15.1. Anti-pattern

~~~text
database -> /tmp/prod-customers.sql (plaintext)
         -> compress plaintext to /tmp/prod-customers.zip
         -> encrypt zip -> upload
         -> leave plaintext sql/zip in temp for 30 days
~~~

Điểm yếu: raw dump, compressed plaintext, diagnostic logs và error artifacts có thể thành kho PII/secret mới.

### 15.2. Mẫu kiến trúc tốt hơn

~~~text
trusted database snapshot/stream
  -> scoped backup worker in restricted environment
  -> format-aware consistent capture
  -> authenticated encryption with managed data keys
  -> private encrypted repository
  -> commit protected manifest/catalog
  -> verify usable backup and lifecycle
  -> cleanup transient material/permissions
~~~

Streaming encryption có thể giảm plaintext on-disk, nhưng **không có nghĩa không tồn tại plaintext trong memory** hoặc không có scratch files do DB/backup tool tạo. Phải biết từng component và verify thực tế.

### 15.3. Pseudocode orchestrator

~~~text
function runEncryptedBackup(jobSpec, workloadIdentity):
    authenticateWorkload(workloadIdentity)
    assertAuthorizedBackupAssetAndDestination(jobSpec)

    policy = loadApprovedBackupPolicy(
        jobSpec.assetRef,
        jobSpec.classification,
        jobSpec.purpose
    )

    assertBackupTypeAndRetentionAllowed(jobSpec, policy)
    assertDestinationAndRegionApproved(jobSpec, policy)
    assertKeyPolicyAvailableForBackupAndRestore(policy)

    capture = openConsistentScopedBackupStream(
        source=jobSpec.assetRef,
        sourceSnapshot=resolveAuthorizedSnapshotPoint()
    )

    encryptionContext = createApprovedContext(
        backupSetRef=jobSpec.backupSetRef,
        tenantOrDatasetRef=jobSpec.scopeRef,
        policyVersion=policy.version
    )

    encryptedStream = encryptWithAuthenticatedBackupFormat(
        plaintextStream=capture,
        keyService=policy.kmsKeyRef,
        encryptionContext=encryptionContext,
        noRawPayloadLogging=true
    )

    object = writePrivateBackupObject(
        destination=policy.repository,
        content=encryptedStream,
        stableOperationId=jobSpec.operationId
    )

    manifest = buildMinimalAuthenticatedManifest(
        sourceSnapshotRef=capture.snapshotRef,
        encryptedObjectRef=object.ref,
        keyVersionRef=encryptionContext.keyVersion,
        backupChainRef=jobSpec.chainRef,
        retentionPolicyRef=policy.retentionRef
    )

    verifyBackupIntegrityAndChain(object, manifest)
    registerCopyLineageAndExpiry(object, manifest, policy)
    scheduleRestrictedRestoreVerification(jobSpec.backupSetRef)
    cleanTemporaryBuffersAndRevokeTransientGrants()
    return "BACKUP_RECORDED_PENDING_RESTORE_TEST"
~~~

Đây là **giả mã**, không phải backup SDK hoạt động trực tiếp. Ngoài kiểm tra backup artifact, cần restore test hoặc verification theo policy để chuyển sang “recoverability verified”.

### 15.4. Crash recovery và idempotency

Worker có thể crash sau khi upload ciphertext nhưng trước khi commit catalog. Cần operation ID, object manifest, retry/reconciliation, orphan cleanup, không tự tạo nhiều raw buffers hoặc copy ngoài retention. Khi retry, **không tái sử dụng nonce cùng key trái yêu cầu mode mã hóa**; dùng thư viện/format được thiết kế đúng.

### 15.5. Không để backup job quá quyền

Backup service có thể cần đọc dữ liệu phạm vi lớn, nhưng không cần quyền tự đổi retention locks hoặc delete mọi versions. Service có thể mã hóa mà không được phép decrypt dữ liệu đã lưu; restore service riêng được cấp decrypt scoped theo case.

## 16. Multi-tenant encrypted backups và khôi phục chọn lọc

### 16.1. Ba mô hình backup thường gặp

| Mô hình | Ưu điểm | Giới hạn |
|---|---|---|
| Backup chung toàn database | Đơn giản/hiệu quả cho DR toàn bộ | Khó selective restore/deletion theo tenant |
| Backup per-tenant | Cách ly và lựa chọn phục hồi tốt hơn | Nhiều jobs/keys, chi phí và consistency |
| Backup theo data domain/cohort | Cân bằng mục đích và vận hành | Cần lineage, mapping và quyền rõ |

Không có một mô hình tối ưu cho mọi ứng dụng. Số tenants, multi-tenant schema, foreign keys, chi phí, RPO/RTO, nghĩa vụ deletion và legal holds ảnh hưởng lựa chọn.

### 16.2. Cross-tenant confidentiality

Nếu một snapshot chung chứa tenants A/B, cấp decrypt toàn snapshot cho operator tenant A có thể tiết lộ dữ liệu tenant B. Không coi **mã hóa cả snapshot bằng một key** là tenant isolation. Có thể cần isolated restore zone, row-level export gate sau restore, tenant-specific backup sets hoặc các thiết kế tách ciphertext/keys phù hợp.

### 16.3. Key-per-tenant và rủi ro mất dữ liệu

Key-per-tenant giảm một số blast radius, nhưng destroy key tenant A có thể làm mất cả invoices/records còn nghĩa vụ. Cần mapping **key → objects → retention units → backup chain** trước crypto-erasure hoặc key retirement.

### 16.4. Recovery theo tenant

Phục hồi một tenant từ snapshot chung có thể yêu cầu trích xuất chọn lọc trong vùng kín, với authorization, deletion ledger, conflict resolution và field minimization. Không tạo full cross-tenant dump ra thiết bị admin “để lọc sau”.

## 17. RPO, RTO và khả năng phục hồi thật

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa được chấp nhận tính theo mốc thời gian khi phục hồi.
- **RTO (Recovery Time Objective):** mục tiêu thời gian để khôi phục dịch vụ.
- **Backup completion:** file đã được tạo/lưu.
- **Integrity verified:** backup parts/chains được kiểm tra theo kỹ thuật.
- **Restore validated:** có thử khôi phục/kiểm tra data và workflow.
- **Business readiness:** ứng dụng đã hoạt động đúng với ACL/deletion restrictions và dependency.

### 17.1. Mã hóa ảnh hưởng RTO

Độ trễ KMS, giải mã, truyền cross-region, tìm key versions, quét integrity và áp deletion ledger đều tăng thời gian phục hồi. Không “tối ưu RTO” bằng cách tắt các kiểm soát access/restriction trước khi mở production.

### 17.2. Đo recoverability, không chỉ % backup jobs thành công

| Chỉ số | Cần đo | Cảnh báo |
|---|---|---|
| Backup job completion | Jobs tạo artifact đúng policy | Upload success ≠ usable backup |
| Chain integrity | Phần full/incremental đủ | Missing delta làm fail restore |
| Key availability | Đúng key versions có thể dùng theo quyền DR | Không nên kiểm tra bằng plaintext key export |
| Restore success | Đã giải mã/khôi phục vào môi trường giới hạn | Test dữ liệu/ACL sau restore |
| Restore freshness | Snapshot phù hợp RPO | Backup cũ có thể vẫn valid crypto |
| Restore duration | Gần RTO mục tiêu | Bổ sung time cho policy/deletion gate |
| Unauthorized decrypt attempts | Truy cập key ngoài case | Cần triage, không log raw key |
| Retention compliance | Backups/copies hết hạn đúng policy | Có legal hold exceptions |
| Copy inventory coverage | Bản sao/region/provider đã đăng ký | Unknown shadow copies |
| Deletion barrier success | Restore không tái phục vụ deleted records | Kiểm thử có snapshot trước deletion |

### 17.3. Thiết kế drills có căn cứ

Một thử nghiệm tốt không chỉ kiểm tra decrypt một file. Cần restore backup chain, xác minh dữ liệu ứng dụng, role/ACL, key access, recovery time, và chạy lại deletion/restriction decisions mới hơn snapshot. Với môi trường production, dùng workflow được duyệt và dữ liệu giả/giới hạn khi có thể.

## 18. Metadata, audit, logging và secrets trong backup

### 18.1. Những thứ dễ lộ dù payload đã mã hóa

- Tên file `customer_email@company.backup`.
- Object key chứa user ID/tenant secret hoặc project confidential.
- Backup manifest liệt kê toàn bộ thư mục hoặc tên chủ thể.
- DB schema names, row counts, classification và timestamps.
- KMS encryption context chứa email hoặc tài khoản.
- Job error dumps ghi raw SQL parameters.
- HTTP headers/presigned URLs hoặc cloud access token trong log.
- Restore console/screenshot hiển thị thông tin người dùng.
- Catalog và snapshot labels được chia sẻ quá rộng.

**Encrypted data không làm metadata mặc nhiên an toàn**. Metadata cần classification và least privilege riêng.

### 18.2. Audit event mẫu

~~~yaml
encrypted_backup_event:
  event_ref: BKP-EVT-2026-0042
  occurred_at: 2026-11-30T08:15:00Z
  operation_ref: backup-job-opaque-42
  actor_ref: scoped-backup-service
  source_asset_ref: commerce.orders
  data_scope_ref: tenant-scope-opaque-7
  classification: restricted
  backup:
    backup_set_ref: set-opaque-42
    type: incremental
    source_snapshot_ref: snapshot-opaque-41
    chain_manifest_ref: manifest-opaque-42
    repository_ref: encrypted-dr-repository
    copy_refs: [encrypted-copy-a, encrypted-copy-b]
  encryption:
    profile_ref: authenticated-encryption-v2
    key_ref: kms-key-alias-scoped
    key_version_ref: version-opaque-9
    plaintext_key_in_logs: false
  validation:
    artifact_integrity: passed
    backup_chain: passed
    restore_test: scheduled_not_yet_verified
  lifecycle:
    retention_ref: policies/backup-dr
    hold_status: none_known_at_capture
    deletion_barrier_ref: deletion-ledger-current
  status: encrypted_artifact_recorded
~~~

Đây là minh họa. `none_known_at_capture` không bảo đảm không có hold phát sinh sau; `scheduled_not_yet_verified` không phải pass restore. Audit phải phản ánh **sự kiện thực, phạm vi kiểm tra và phần chưa hoàn tất**.

### 18.3. Key usage telemetry

Theo dõi yêu cầu `Encrypt/Decrypt/GenerateDataKey` theo identity, key version, scope và mục đích, nhưng không log raw keys, DEKs, secret payload hay decrypted customer records. KMS audit cũng có retention và quyền riêng; đặc biệt khi encryption context mang metadata liên kết cá nhân.

### 18.4. Incident evidence

Khi nghi lộ backup/key, cần lưu evidence tối thiểu trong kho hạn quyền; không copy toàn bộ plaintext backup vào ticket/chat để điều tra. Cần phân biệt **ciphertext-only exposure**, **key exposure**, **restore credential exposure** và **confirmed plaintext disclosure** theo bằng chứng.

## 19. Policy YAML cho encrypted backups

Ví dụ sau là **hợp đồng chính sách (policy as code) mang tính minh họa**, không phải cấu hình trực tiếp của một dịch vụ cloud. Các policy refs, thuật toán, retention windows, region và target services phải được lựa chọn, kiểm thử và phê duyệt thực tế.

~~~yaml
encrypted_backup_policy:
  id: commerce-backup-confidentiality
  version: 2026-11-30-v1
  owner: platform-security-and-data-governance
  purpose: disaster_recovery
  source_assets:
    - commerce.orders
    - commerce.customer_profiles
    - commerce.object_attachments

  eligibility:
    data_inventory_required: true
    classification_propagation: required
    source_retention_review: required
    include_temporary_exports: false
    unknown_asset_behavior: review_before_backup
    subject_scope_and_tenant_isolation: required

  capture:
    consistency_profile_ref: policies/application-consistent-snapshot
    backup_types: [full, incremental]
    backup_chain_manifest: required
    avoid_unencrypted_temp_files: true
    approved_source_worker_required: true

  encryption:
    payload_format: authenticated_encryption
    algorithm_profile_ref: profiles/reviewed-aead-backup
    data_key_granularity: backup_set_or_smaller_when_justified
    key_management_service_ref: kms/approved-recovery-domain
    raw_key_material_in_repository: prohibited
    key_escrow_or_recovery_ref: policies/key-recovery
    verified_nonce_and_format_handling: required
    protect_catalog_and_metadata: required
    audit_key_use_without_secret_values: true

  transport:
    authenticated_encrypted_channel: required
    destination_verification: required
    no_unapproved_external_replication: true

  storage:
    approved_repositories:
      - encrypted-primary-dr
      - encrypted-isolated-secondary
    private_access: true
    public_links: prohibited
    replication_regions_ref: policies/approved-dr-regions
    backup_immutability_ref: policies/ransomware-resilience
    version_inventory: required
    all_copy_destinations_registered: true
    encryption_per_copy_verified: true

  access:
    scoped_backup_writer_identity: required
    restore_approval: required
    decrypt_grant_duration_ref: policies/restore-key-grants
    separate_restore_and_storage_admin_roles: required
    cross_tenant_restore: disallowed_without_separate_review
    break_glass_requires_case_and_audit: true

  retention:
    backup_retention_ref: policies/commerce-dr-retention
    source_deletion_policy_ref: policies/data-deletion
    legal_hold_registry_ref: records/approved-holds
    key_retirement_after_last_required_backup: true
    object_version_expiration: required
    orphan_staging_cleanup: required
    expired_copy_disposition_evidence: required

  restore:
    restricted_recovery_environment: required
    verify_backup_chain_and_integrity: required
    verify_key_version_and_scope: required
    apply_current_deletion_barriers: required
    apply_current_access_and_classification: required
    no_serving_before_restore_gate_passes: true
    test_with_synthetic_deletion_fixtures: true
    revoke_temporary_decrypt_access_after_use: true

  observability:
    raw_backup_payload_in_logs: prohibited
    raw_dek_or_kek_in_logs: prohibited
    register_manifests_and_copy_lineage: required
    key_usage_alerting: required
    verification_state_is_explicit: true
    alerts_have_owner_and_resolution_ref: required

  review_on:
    - encryption_profile_change
    - kms_key_policy_or_version_change
    - new_backup_destination_or_region
    - source_schema_or_classification_change
    - new_tenant_or_recovery_requirement
    - retention_or_hold_policy_change
    - restore_runbook_change
    - suspected_key_or_backup_compromise
~~~

### 19.1. Policy refs không tự thực thi

Một YAML chỉ mô tả ý định. Runtime phải thật sự enforce: chặn backup tới bucket ngoài allowlist; kiểm tra key policy; fail closed hoặc review khi thiếu KMS; xác minh private ACL; ngăn restore chưa qua deletion gate; và cleanup temporary objects.

### 19.2. Không ấn định một thuật toán/cấu hình bất biến cho mọi hệ thống

Các thư viện/nền tảng có cách quản lý nonce, chunking và key wrapping khác nhau. Cần dùng profile được security team duyệt với format/version rõ, kiểm tra khả năng restore về lâu dài, không tự triển khai encryption scheme hoặc hardcode keys vào scripts.

### 19.3. Encryption profile cần versioning

Nếu chuyển từ profile A sang B, backups cũ vẫn cần reader/format và key versions phù hợp tới khi hết retention hoặc được migrate/re-encrypt có kiểm chứng. Đừng xóa old algorithms/keys chỉ vì hệ thống sản xuất đã tạo backup mới bằng profile B.

## 20. Một runbook minh họa cho restore có kiểm soát

Một playbook phục hồi không chỉ nói “decrypt file và import database”. Nó phải kiểm tra identity, purpose, bản sao, khóa và policy hiện hành.

~~~text
function requestRestore(restoreRequest, actor):
    authenticate(actor)
    authorization = authorizeRestore(
        actor=actor,
        caseRef=restoreRequest.caseRef,
        backupSetRef=restoreRequest.backupSetRef,
        targetEnvironment=restoreRequest.environment,
        purpose=restoreRequest.purpose
    )

    if authorization.denied:
        return safeDeniedReceipt()

    chain = resolveBackupChainAndManifest(restoreRequest.backupSetRef)
    ensureChainAndCopiesWithinApprovedScope(chain)
    assertKeyVersionsAreAvailableUnderApprovedKmsPolicy(chain)

    case = createRestoreCase(
        requesterRef=actor.opaqueRef,
        backupSetRef=chain.ref,
        targetRef=authorization.approvedTarget,
        policyVersion=authorization.policyVersion
    )

    return enqueueRestrictedRestore(case.id)


function executeRestrictedRestore(caseId):
    case = loadAuthorizedRestoreCase(caseId)
    revalidateCaseAndKmsGrant(case)

    chain = loadProtectedBackupManifest(case.backupSetRef)
    verifyBackupChainAndCryptographicIntegrity(chain)

    workspace = createIsolatedEncryptedRecoveryWorkspace(
        source=chain,
        destination=case.approvedEnvironment
    )

    decryptUsingScopedKmsAccess(
        chain=chain,
        workspace=workspace,
        requireAuthenticatedDecrypt=true
    )

    verifyRecoveredApplicationData(workspace)
    currentDecisions = loadCurrentDeletionAndRestrictionLedger()
    reapplyAuthorizedDeletionAndRestrictions(workspace, currentDecisions)
    rebuildAndVerifyDerivedIndexesWithCurrentPolicy(workspace)

    if not verifiedForControlledServing(workspace, case):
        quarantineRestoreAndRecordReason(case, workspace)
        return "RESTORED_BUT_NOT_APPROVED_FOR_SERVING"

    recordApprovedCutover(case, workspace)
    revokeTemporaryDecryptPermissions(case)
    cleanRestrictedTemporaryFilesAndAuditMetadata(case)

    return "RESTORE_GATE_VERIFIED"
~~~

**Đây là pseudocode**, không phải SDK cụ thể. Cần xử lý worker crash, retry, consistency across services, KMS outage, rollback và snapshot/versioning. “Backup đã decrypt thành công” vẫn chưa đạt trạng thái “được phép đưa vào production”.

### 20.1. Checklist trước khi giải mã

- Case/actor/approval còn hiệu lực.
- Backup set và source tenant được xác minh.
- Chain đầy đủ, integrity valid.
- Destination là isolated recovery environment đã duyệt.
- Key version, KMS access và region đúng.
- Có deletion/restriction ledger mới nhất và khởi tạo restore gate.
- Không lưu plaintext vào logs hoặc folder public.
- Có kế hoạch revoke grants/cleanup sau restore.

### 20.2. Các trạng thái cần phân biệt

~~~text
BACKUP_REQUESTED
BACKUP_ENCRYPTED_UPLOADED
BACKUP_CHAIN_INTEGRITY_VERIFIED
BACKUP_RESTORE_TEST_PENDING
BACKUP_RESTORE_TEST_PASSED
BACKUP_RESTORE_TEST_FAILED
RESTORE_APPROVAL_PENDING
RESTORE_DECRYPTION_AUTHORIZED
RESTORED_TO_RESTRICTED_ENV
RESTORE_DELETION_GATE_PENDING
RESTORE_GATE_VERIFIED
BACKUP_RETENTION_DUE
BACKUP_COPIES_DISPOSITION_PENDING
BACKUP_DISPOSITION_VERIFIED
~~~

Không gộp `BACKUP_ENCRYPTED_UPLOADED` thành “DR ready” khi chưa kiểm tra restore chain, key access và data state.

## 21. Kiểm thử encrypted backup: từ mã hóa đến khôi phục an toàn

Một bài test tốt kiểm tra confidentiality, integrity, recoverability, policy, retention và behavior khi failure.

### 21.1. Ma trận kiểm thử

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Source TDE only | Tạo logical dump từ encrypted source | Không coi dump tự encrypted |
| TLS only | Gửi file qua TLS, storage không encrypt | Policy yêu cầu at-rest encryption chặn |
| Client-side encryption | Backup producer mã hóa trước upload | Storage không nhận plaintext artifact |
| SSE configuration | Bucket có server-side encryption | Verify actual key mode/policy và scope |
| Wrong key | Restore không có đúng key version | Fail rõ, không fallback plaintext |
| KMS unavailable | Backup/restore không gọi KMS được | Fail/retry/review, không publish raw |
| KEK rotated | Backup cũ còn wrapped DEK | Restore được hoặc migrate theo policy |
| DEK rotation | Re-encrypt output bằng data key mới | Verify integrity và compatibility |
| Old key destroyed early | Backup còn retention nhưng mất decrypt | Test/approval ngăn premature destruction |
| Key alias changed | Alias trỏ version mới | Không suy backup cũ tự được re-encrypt |
| Wrong encryption context | Tenant/key context không khớp | Decrypt bị chặn khi cơ chế hỗ trợ |
| Missing nonce/tag | Artifact hỏng metadata crypto | Fail authenticated decryption |
| Altered ciphertext | Bit thay đổi trong backup | Integrity/authentication fail |
| Manifest tampered | Sửa digests/parts | Authenticated manifest check fail |
| Missing incremental | Chain thiếu part | Restore không được đánh dấu pass |
| Wrong incremental ordering | Chain không nhất quán | Chain verification fail |
| Metadata leak | Object name chứa email | Reject/sanitize metadata |
| Access without decrypt | Storage admin có ciphertext | Không tự có quyền plaintext |
| Unauthorized restore | User không có case/permission | Deny restore |
| Temporary KMS grant | Restore case hoàn tất | Grant được revoke/expire |
| Cross-tenant restore | Operator tenant A thử restore B | Deny hoặc workflow phê duyệt riêng |
| Backup source scope drift | Job thu thêm bảng Restricted | Classification/owner review |
| Excluded ephemeral data | Temp/debug dump không cần DR | Không nằm trong backup set |
| Object copied to region mới | Replica chưa được phê duyệt | Chặn hoặc review |
| Object versions | Noncurrent copy còn | Copy register/version lifecycle cập nhật |
| Public repository ACL | Bucket/link public ngoài policy | Enforce private, alert |
| Backup overwrite/delete | Ransomware có storage write | Immutability/separate copy đủ theo threat model |
| Backup key disable | KMS bị disable | Alarm và DR recovery plan |
| KMS region outage | Recovery ở vùng khác | Test approved alternate recovery path |
| Encrypted catalog | Restore cần catalog/key refs | Catalog tồn tại/bảo vệ/truy cập đúng |
| Restore isolated | Snapshot không được public serve ngay | Environment restricted |
| Deletion after snapshot | Một synthetic subject bị xóa sau backup | Reapply ledger trước serving |
| ACL changed after snapshot | Quyền tenant/user đã bị thu hồi | ACL hiện hành được áp |
| Legal hold | Snapshot có chứng cứ phải giữ | Không tiêu hủy trái hold |
| Retention expiry | Backup đến hạn và không hold | Dispose eligible copies, evidence |
| Crypto-erasure shared key | Key dùng cho nhiều datasets | Không xóa key phá data khác |
| Crypto-erasure key copies | Escrow/backup key còn | Không báo key destroyed everywhere |
| Backup catalog rollback | Manifest cũ hợp lệ crypto nhưng policy stale | Restore gate review current state |
| Streaming encryption worker crash | Job dừng giữa stream | Partial artifact không được coi backup valid |
| Retry/idempotency | Worker chạy lại | Không tạo orphan/plaintext copies trùng |
| Restore data correctness | Application chạy nhưng record count sai | Restore test fail theo business checks |
| RPO | Snapshot cũ hơn mốc cho phép | Alert/review, không báo RPO met |
| RTO | KMS unwrap làm trễ restore | Đo đầy đủ thời gian workflow |
| Secrets in job logs | Error chứa raw key/token | Không xuất hiện trong audit/SIEM |
| Backup in QA | Restore prod vào test môi trường chưa duyệt | Deny; dùng synthetic hoặc restricted case |
| Downstream recipient | Vendor còn copy khác | Status pending, không giả định xóa |
| Restore cleanup | Decrypted staging còn sau test | Cleanup và verification |
| Immutable retention | Actor cố giảm retention trái thẩm quyền | Deny + audit |
| Break-glass access | Emergency decrypt workflow | Scoped approval, expiry, audit |

### 21.2. Fixtures tổng hợp

~~~yaml
test_backup_fixture:
  source:
    asset_ref: synthetic-commerce-orders
    tenant_ref: TENANT-TEST-A
    sensitivity: restricted
    records:
      - ref: SYNTHETIC-ORDER-1
        customer_ref: SYNTHETIC-CUSTOMER-1
        email: demo@example.invalid
  backup:
    type: full_plus_incremental
    encryption_profile_ref: reviewed-aead-test
    key_ref: isolated-test-key
    repository_ref: restricted-test-backups
  lifecycle:
    baseline_snapshot_time: 2026-11-29T00:00:00Z
    deletion_event_after_snapshot: SYNTHETIC-CUSTOMER-1
    test_restore_target: isolated-dr-test
  expected:
    encrypted_at_rest: true
    archive_integrity_passes: true
    restore_requires_authorized_key_access: true
    deletion_event_applied_before_serving: true
    customer_deleted_after_snapshot_not_exposed: true
    no_plaintext_in_logs_or_public_staging: true
~~~

Không sử dụng private keys hoặc real production PII trong fixtures. Nếu một kiểm thử cần dữ liệu thật, phải có purpose và approval, hạn quyền và cleanup riêng.

### 21.3. Các bất biến quan trọng

~~~text
for each backup_artifact:
    assert approved_source_and_destination()
    assert classification_and_copy_register_exist()
    assert encrypted_under_approved_profile()
    assert protected_manifest_and_integrity_verified()
    assert required_key_versions_have_recovery_plan()
    assert retention_and_disposition_policy_present()

for each restore_operation:
    assert actor_purpose_target_authorized()
    assert decryption_is_scoped_and_audited()
    assert isolated_target_used_before_cutover()
    assert current_deletion_barriers_applied()
    assert current_access_and_labels_enforced()
    assert temporary_plaintext_and_grants_cleaned()

for each deletion_or_key_retirement:
    assert legal_hold_and_key_to_backup_dependencies_checked()
    assert no_required_backup_became_unrecoverable_unintentionally()
    assert only_verified_targets_claim_disposed()
~~~

Đây là yêu cầu kiểm thử logic, không phải code thực thi. Không thể chỉ kiểm tra “encrypted=true” trong metadata rồi kết luận confidential, resilient và recoverable.

### 21.4. Thử nghiệm sự cố KMS bằng cách có kiểm soát

Mô phỏng key policy deny, KMS outage hoặc key alias drift bằng sandbox hoặc test keys; không destroy production keys để test tính năng backup. Phải xác minh policy fallback **không ghi plaintext backup** khi KMS không trả key.

## 22. Tình huống thực hành: backup có mã hóa cho nền tảng thương mại đa tenant

Một nền tảng thương mại chạy:

~~~text
Orders DB, Customers DB, Support attachments
  -> production backup jobs
  -> encrypted object storage primary
  -> secondary region / isolated account
  -> KMS and backup catalog
  -> DR restore into isolated workspace
  -> search/warehouse and vendor integrations
~~~

Nguồn có:

~~~text
customers(
  customer_id, tenant_id, name, email,
  phone, shipping_address, classification
)

orders(
  order_id, tenant_id, customer_id,
  status, amount, completed_at
)

support_attachments(
  attachment_id, tenant_id, customer_id,
  object_ref, content_classification
)

backup_catalog(
  backup_set_ref, source_snapshot_ref,
  copy_ref, wrapped_dek_ref, key_version_ref,
  retention_ref, verification_status
)
~~~

### 22.1. Tám tình huống

**A — Logical dump plaintext:** Database nguồn bật disk encryption, nhưng job `pg_dump` ghi file plaintext vào thư mục temp và chỉ mã hóa khi upload; temp file tồn tại sau job.

**B — Key và ciphertext cùng quyền:** Backup bucket private, nhưng cùng IAM role có quyền đọc object, unwrap mọi backup keys và bỏ storage retention.

**C — Rotation không kiểm kê:** Đội platform thay key alias và dự định destroy key version cũ dù full+incremental chains vẫn cần nó để restore.

**D — Snapshot nhiều tenant:** Tenant A xin restore một nhóm dữ liệu nhưng backup chứa cả tenants A/B, cùng một key.

**E — Backup không xóa được bằng ransomware:** Storage có versioning nhưng role bị compromise có quyền xóa noncurrent versions và disable backup key.

**F — Deletion resurrection:** Snapshot được chụp ngày 1, chủ thể xóa ngày 2; DR restore snapshot ngày 1 và mở API ngay không áp deletion ledger.

**G — Bản mã ở nhiều vùng:** Secondary copy được tạo tới region/provider mới; không có key/copy registry hay review retention/recipient.

**H — Backup hợp lệ nhưng restore sai:** Artifact tải lên thành công và checksum khớp, nhưng chain thiếu một incremental; dashboard vẫn hiển thị “DR verified”.

### 22.2. Nhiệm vụ người học

1. Phân biệt confidentiality, integrity, availability và recoverability trong A–H.
2. Xác định mọi điểm có thể tạo plaintext, gồm dump, tmp, logs và recovery zone.
3. Đề xuất key roles cho backup writer, restore operator, KMS admin và auditor.
4. Vẽ envelope-encryption flow và xác định DEK/KEK, wrapped key, manifest, AAD.
5. Với C, lập key-to-backup dependency map và rotation/retirement plan.
6. Với D, thiết kế restore scope theo tenant không mở toàn snapshot cho người không có quyền.
7. Với E, phân biệt versioning, immutability, isolated account và key protection.
8. Với F, thiết kế restore gate dùng current deletion ledger.
9. Với G, lập copy registry/region/retention và key policy cho mỗi replica.
10. Với H, thiết kế full-chain integrity và restore drill có business validation.
11. Viết YAML backup policy theo classification và data purpose.
12. Đưa ra ít nhất 12 test có KMS outage, expired approval, wrong key, integrity tamper, restoration và key cleanup.
13. Xác định các mục audit không làm lộ raw PII, file secrets hoặc key material.
14. Thiết kế RPO/RTO monitoring và alert khi key hoặc chain không khả dụng.
15. Nêu điều kiện crypto-erasure có thể hoặc không thể dùng khi source data hết retention.
16. Phân biệt “backup object encrypted”, “backup restore test passed” và “backup copies disposed verified”.

### 22.3. Đáp án gợi ý

| Case | Điểm yếu | Phương án |
|---|---|---|
| **A** | Plaintext temp dù source encrypted | Tránh/sanitize raw staging, kiểm soát worker và cleanup |
| **B** | Một actor có cả ciphertext/key/delete | Least privilege, separation of duties, scoped decrypt grants |
| **C** | Destroy key phá recovery chain | Retain old keys until dependency cleared or verified rewrap/re-encrypt |
| **D** | Full snapshot và key không bảo vệ row/tenant scope | Restricted restore, scoped extraction hoặc backup per-tenant |
| **E** | Versioning không chặn xóa mọi versions | Isolated immutable/offline copy, key IAM resilience |
| **F** | Restore làm sống lại dữ liệu đã xóa | Restricted restore + deletion/ACL reapply before serving |
| **G** | Replica không quản trị classification/region/key | Destination approval, encryption/copy registry, retention |
| **H** | Checksum một object không xác minh recovery chain | Full-chain validation và application restore drill |

### 22.4. Tiêu chí hoàn thành

Một thiết kế đạt yêu cầu phải chứng minh **ciphertext được bảo vệ, key và quyền tách hợp lý, backup set có thể giải mã khi cần, recovery chain nhất quán, môi trường restore không mở quyền trái phép, dữ liệu đã xóa không xuất hiện lại và bản copy có retention/disposition rõ**.

## 23. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Source TDE = encrypted dump | Logical export có thể là plaintext | Mã hóa backup output thực |
| TLS = encryption at rest | Destination vẫn lưu bản rõ | Kiểm soát at-rest riêng |
| Base64/ZIP password yếu = crypto | Không bảo vệ phù hợp | Profile chuẩn và key management |
| Tự viết crypto/nonce management | Rủi ro lỗi thiết kế | Thư viện/format đã review |
| SSE enabled = zero knowledge | Provider/storage service có thể decrypt | Đánh giá trust/key ownership |
| Encrypt xong để file tmp raw | Rò rỉ staging | Tránh/sanitize transient copies |
| Key trong cùng ZIP với backup | Confidentiality gần như mất | Tách key management |
| Một IAM role có mọi quyền | Compromise toàn backup/key/retention | Separation of duties |
| Một shared key cho mọi tenant | Blast radius và xóa chọn lọc khó | Granularity review |
| Rotate KEK là re-encrypt toàn bộ | Hiểu sai dependency | Kiểm kê wrapped DEK/key versions |
| Xóa key cũ quá sớm | Backup hợp lệ không thể restore | Dependency map + test |
| Giữ key vĩnh viễn không review | Tăng exposure | Retention và retirement policy |
| Không test KMS outage | DR không có decrypt path | Recovery design/drills |
| Mã hóa = chống ransomware | Ciphertext vẫn có thể bị xóa | Immutability và isolated copies |
| Versioning = immutable | Admin có thể xóa versions | WORM/retention lock khi cần |
| Checksum = authenticated origin | Manifest cùng bị sửa | Authenticated manifest/trusted log |
| Restore test = unzip file | Application/ACL sai vẫn chưa thấy | End-to-end restore tests |
| Backup cũ là nguồn sự thật cho quyền | ACL/deletion bị hồi sinh | Restore gate |
| Không xác minh incremental chain | Missing delta làm mất dữ liệu | Chain manifest/verify |
| Chỉ encrypt primary copy | Replica/exports plaintext | Per-copy encryption checks |
| Không quản trị backup filename | Metadata lộ thông tin | Opaque keys và metadata review |
| Backup cả debug/log và cache | Nhân dữ liệu không cần | Backup necessity matrix |
| Legal hold = giữ mọi bản mã | Retention vượt purpose | Scope và review hold |
| Link hết hạn = backup đã xóa | Object versions/replicas còn | Disposition verification |
| Crypto-erasure = hard delete mọi nơi | Plaintext/escrow vẫn tồn tại | Threat model, copy/key lineage |
| Một backup success = DR ready | Key/chain/restore chưa verify | Phân biệt states/metrics |
| Mở recovery zone cho mọi admin | Plaintext tập trung | Least privilege và isolation |
| Production data restore vào QA | Mở rộng bản sao trái scope | Synthetic/approved test datasets |
| Audit log raw keys/PII | Tạo leak mới | Minimal audit, evidence store |
| Không revoke restore grant | Quyền decrypt kéo dài | Scoped temporary access |
| Không review region/vendor | Bản copy ngoài phạm vi | Destination and subprocessor governance |
| Không có owner của key retirement | Backup hỏng mà không ai biết | Ownership và change review |

## 24. Checklist triển khai Encrypted backup

- [ ] Kiểm kê data assets, classifications, backup needs và owners.
- [ ] Phân biệt source TDE, TLS, backup payload encryption và SSE.
- [ ] Có threat model cho theft, IAM, ransomware, key loss và rollback.
- [ ] Backup purpose, RPO/RTO và retention được phê duyệt.
- [ ] Backup scope tránh dữ liệu tạm, log raw và export dư nếu không cần.
- [ ] Có format encryption chuẩn đã review, có authenticated integrity.
- [ ] Nonce/chunk/key format được quản lý bằng công cụ đã kiểm định.
- [ ] DEK/KEK lifecycle, KMS key IDs và version dependencies rõ ràng.
- [ ] Không lưu raw DEK/KEK/credentials trong backup files, source code hoặc logs.
- [ ] Key recovery/escrow phù hợp có kiểm soát và test.
- [ ] Rotation/re-encryption/rewrap có kế hoạch cho old backups.
- [ ] Key retirement không phá các backup còn retention/hold.
- [ ] Backup writer, storage admin, KMS admin và restore approver tách quyền.
- [ ] Restore decrypt có case, scope, approval và expiry.
- [ ] Mọi backup destinations/regions/providers và replicas đều được duyệt.
- [ ] Versioning và immutability/ransomware resilience được đánh giá riêng.
- [ ] Repository private, có least privilege và audit access.
- [ ] Catalog, manifests và object names không chứa PII thừa.
- [ ] Authenticated manifest/chain integrity được verify.
- [ ] Full/incremental dependencies và source snapshot consistency rõ.
- [ ] Worker không để plaintext artifacts mồ côi trong tmp/ETL staging.
- [ ] Retry/idempotency không tạo duplicate copies sai lifecycle.
- [ ] Backup job success tách khỏi restore-test verified.
- [ ] Restore có isolated recovery environment và data-quality checks.
- [ ] Current deletion/restriction ledger được áp trước serving.
- [ ] ACL/classification/tenant scope hiện hành được kiểm tra khi restore.
- [ ] Không dùng backup phục hồi để truy xuất dữ liệu hết quyền/purpose.
- [ ] Restore drills có synthetic deletion, KMS outage và partial-chain cases.
- [ ] Có RPO/RTO và key availability metrics.
- [ ] Retention và legal hold có scope, owner và review trigger.
- [ ] Khi xóa, kiểm tra current/noncurrent versions, replicas và catalogs.
- [ ] Crypto-erasure chỉ dùng sau khi kiểm tra key-to-data mapping/plaintext copies.
- [ ] Audit key usage và backup events không lộ keys hoặc payload.
- [ ] Có incident response khi ciphertext/key/restore access bị lộ.
- [ ] Có copy registry với trạng thái `verified`, `pending`, `not_verifiable`.
- [ ] Review khi thêm tenant, dữ liệu, region, vendor, backup type hoặc key policy.

## 25. Tổng kết và mô hình ra quyết định

Một quyết định backup có mã hóa nên được giải đáp theo thứ tự:

~~~text
1. Cần backup dữ liệu này để phục hồi mục đích gì?
2. Dữ liệu nào phải/không phải sao lưu, với nhãn và thời hạn nào?
3. Dữ liệu được bảo vệ ở đâu (source, transit, backup, replicas, restore)?
4. Ai có thể lấy ciphertext, ai có thể dùng keys và ai phê duyệt restore?
5. Backup chain và cryptographic integrity được xác minh thế nào?
6. Nếu mất KMS/key version, còn khôi phục được hay không?
7. Nếu bị ransomware, có isolated/immutable copy và access separation?
8. Khi restore, current deletion, hold, labels và ACL có được áp lại không?
9. Khi hết retention, xử lý object versions, key dependencies và metadata thế nào?
10. Có evidence chứng minh kết quả đúng phạm vi, không ghi raw PII/key không?
~~~

**Điểm cần ghi nhớ:** *Encrypted backup* không chỉ là thêm mật khẩu vào file .zip hoặc bật một flag trên bucket. Một bản sao lưu tốt phải **được mã hóa có xác thực, quản lý khóa độc lập và có thể khôi phục trong kịch bản DR**, đồng thời có **phân quyền, minimization, retention, audit và ngăn backup cũ khôi phục dữ liệu đã xóa**. Mã hóa bảo vệ confidentiality khi không có khóa; nó **không tự ngăn ransomware xóa ciphertext, không xóa bản sao thừa, không thay authorization và không chứng minh khả năng phục hồi nếu chưa từng thử restore**.





