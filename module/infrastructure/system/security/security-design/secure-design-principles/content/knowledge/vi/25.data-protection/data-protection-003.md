# Mã hóa at rest: bảo vệ dữ liệu lưu trữ và thiết kế vòng đời khóa an toàn

## 1. Mã hóa dữ liệu at rest giải quyết vấn đề gì?

Trong một hệ thống SaaS, dữ liệu không chỉ xuất hiện khi người dùng xem màn hình hay khi một API đang xử lý request. Dữ liệu còn tồn tại trong **database, file, block volume, object storage, snapshot, backup, cache, log, search index, message queue, export và máy tính của nhân viên vận hành**. Các bản sao này có thể tồn tại lâu sau request ban đầu.

**Encryption at rest (mã hóa dữ liệu khi lưu trữ)** là việc biến dữ liệu thành dạng mã hóa trước hoặc tại một tầng lưu trữ, sao cho kẻ không có khóa hay khả năng giải mã cần thiết không thể đọc plaintext chỉ bằng việc lấy bản sao dữ liệu đã mã hóa.

Ví dụ: một công ty sử dụng ổ đĩa mã hóa để lưu database khách hàng. Nếu ổ vật lý hoặc một snapshot volume bị lấy cắp, nội dung trên ổ không thể được đọc trực tiếp **nếu khóa không đi kèm và cơ chế mã hóa được vận hành đúng**. Tuy nhiên, nếu attacker chiếm được quyền chạy truy vấn qua ứng dụng vốn có quyền đọc dữ liệu và khóa được cung cấp tự động, **mã hóa ổ đĩa có thể không ngăn họ nhận plaintext**.

Đây là ranh giới quan trọng: **mã hóa at rest giảm rủi ro lộ dữ liệu từ phương tiện lưu trữ/bản sao hoặc miền truy cập khóa bị tách biệt; nó không tự thay thế authentication, authorization, isolation, audit, TLS và bảo vệ ứng dụng đang chạy**.

Bài **“Mã hóa at rest”** thuộc chương **Data protection**, trong module **Secure Design Principles** (`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). Mục tiêu của module là vận dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi bảo vệ hệ thống**, nhận diện trust boundary, giảm bề mặt tấn công và đánh giá kiến trúc trước triển khai.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **tài sản, bản sao và tác nhân** mà encryption at rest phải bảo vệ.
2. Phân biệt **full-disk/block encryption, TDE, file/object encryption, application/field-level encryption** và mã hóa backup.
3. Thiết kế **envelope encryption** với **DEK, KEK, KMS**, scope theo service/tenant/resource và quyền tối thiểu.
4. Chọn cơ chế mã hóa có **tính bí mật và tính toàn vẹn**, tránh lỗi tự tạo mật mã, nonce reuse hoặc thiếu xác thực dữ liệu.
5. Mô tả **key lifecycle**: phát hành, phân phối, sử dụng, rotation, thu hồi, mất khóa, backup, restore và crypto-shredding.
6. Viết **invariants, threat scenarios, kiểm thử âm tính và kế hoạch vận hành** trước khi đưa tính năng lưu dữ liệu nhạy cảm vào sản xuất.

## 2. “At rest” là trạng thái nào trong luồng dữ liệu?

Dữ liệu đi qua nhiều trạng thái và nhiều miền tin cậy:

~~~mermaid
flowchart LR
    U["User / client"] --> TLS["HTTPS / TLS"]
    TLS --> API["Application memory"]
    API --> DB[("Database")]
    API --> OBJ[("Object storage")]
    API --> Q[("Job queue")]
    DB --> SNAP[("Snapshot / backup")]
    OBJ --> REP[("Replica / archive")]
    API --> LOG[("Logs / traces")]
    DB --> IDX[("Search index / cache")]
~~~

Các khái niệm cần phân biệt:

| Trạng thái | Ví dụ | Cơ chế chính |
|---|---|---|
| **Data in transit** | Browser → API, API → database, service → KMS | TLS/mTLS và xác minh danh tính endpoint; không thay encryption at rest |
| **Data in use** | Plaintext được ứng dụng giải mã trong RAM để xử lý | Process isolation, least privilege, memory/secret handling và runtime security |
| **Data at rest** | File database, object, SSD, snapshot, cache persisted | Mã hóa tại tầng lưu trữ hoặc ứng dụng, key management và access controls |
| **Data derived** | Search index, preview, báo cáo, log, model features | Tự đánh giá bảo vệ, scope và vòng đời; có thể chứa thông tin gốc hoặc suy ra được |

**Không đồng nhất “database được mã hóa” với “mọi bản sao dữ liệu đã được mã hóa”.** Ví dụ ứng dụng bật mã hóa volume nhưng xuất CSV sang máy trạm không mã hóa hoặc ghi plaintext vào log. Luồng này tạo ra một bản sao nằm ngoài biện pháp bảo vệ ban đầu.

### 2.1. Đọc dữ liệu lúc chạy có thể vẫn thấy plaintext

Nhiều hệ thống lưu trữ tự động giải mã khi ứng dụng hợp lệ đọc file, block hoặc row. Điều này có ích cho vận hành, nhưng cũng có nghĩa:

- SQL injection/BOLA có thể đọc dữ liệu sau khi tầng lưu trữ giải mã.
- Một account DB có quyền đọc bảng có thể nhận plaintext nếu chỉ dùng TDE.
- Một workload có quyền gọi KMS giải mã và đọc ciphertext có thể tái tạo plaintext.
- Một log ghi giá trị đã giải mã sẽ không được bảo vệ chỉ bởi encryption của database.

Vì vậy phải hỏi **kẻ tấn công đang kiểm soát lớp nào**, không chỉ hỏi “AES đã bật chưa?”.

## 3. Threat model: bảo vệ trước ai và mất gì?

Mã hóa phải gắn với **tài sản, nơi lưu, khả năng của attacker và ranh giới khóa**.

| Tình huống | Mã hóa at rest có thể giúp? | Điều kiện và giới hạn |
|---|---|---|
| Ổ đĩa hoặc SSD bị mất khỏi hệ thống | Có, nếu dữ liệu và khóa không bị lấy cùng | Boot/unlock secret và recovery key phải được bảo vệ |
| Bản sao object/volume snapshot bị đọc ngoài quyền | Có, nếu ciphertext không đi kèm quyền giải mã | Provider policy, KMS grants và snapshot sharing vẫn cần kiểm tra |
| Backup bị sao chép khỏi kho | Có, nếu backup đã mã hóa và khóa độc lập phù hợp | Backup catalog, metadata, retention và restore credentials vẫn quan trọng |
| Người dùng A khai thác BOLA đọc tenant B qua API | Không tự chặn | Server vẫn có thể trả plaintext; cần object-level authorization |
| DBA có quyền đọc bảng trong hệ thống chỉ bật TDE | Thường không chặn được truy vấn plaintext | Cần tách quyền/key và field-level encryption nếu threat model đòi |
| Ransomware chạy dưới account có quyền ghi/xóa object | Mã hóa đơn thuần không giải quyết | Immutable backups, versioning, IAM, isolation và recovery |
| Workload bị chiếm có cả ciphertext và `kms:Decrypt` | Có thể không ngăn được giải mã | Giới hạn KMS context, IAM, network và workload scope |
| Kẻ tấn công sửa ciphertext | AEAD có thể phát hiện thay đổi nếu triển khai đúng | Cần xử lý lỗi xác thực và chống replay/swap |
| Khóa bị xóa hoặc không thể lấy lại | Dữ liệu có thể mất vĩnh viễn | Key backup/recovery và runbook bắt buộc |
| Metadata tên file, dung lượng, tần suất truy cập | Mã hóa nội dung chưa chắc che metadata | Đánh giá traffic analysis, phân quyền listing và data minimization |

### 3.1. Tách các mục tiêu bảo mật

- **Confidentiality:** dữ liệu đã mã hóa không được giải mã khi không có quyền/khóa.
- **Integrity:** không chấp nhận dữ liệu bị sửa hoặc tráo giữa các tenant/resource mà không được phát hiện.
- **Availability:** luôn có kế hoạch khôi phục khóa và dữ liệu khi hỏng thiết bị, KMS lỗi hoặc rotation trục trặc.
- **Accountability:** theo dõi ai thao tác khóa, cấu hình storage, export, restore hoặc giải mã theo quyền được cấp.
- **Isolation:** một service/tenant bị chiếm không tự có khả năng giải mã mọi tenant.

Mã hóa chỉ đáp ứng đầy đủ một phần của những mục tiêu này; integrity và availability cần thiết kế bổ sung.

### 3.2. Câu hỏi thiết kế trước khi chọn thuật toán

1. Dữ liệu nào cần bảo vệ, phân loại ra sao?
2. Những bản sao nào tồn tại: source, replica, temp file, export, backup, staging, log?
3. Ai có thể đọc ciphertext, ai có thể dùng khóa và ai có thể **thay đổi chính sách KMS**?
4. Có yêu cầu tách khóa theo tenant, trường dữ liệu, môi trường hoặc region không?
5. Cần search, sort, aggregate, backup và restore thế nào khi dữ liệu mã hóa?
6. Khi người dùng/tenant bị thu hồi quyền, khi xóa dữ liệu hoặc mất khóa thì xử lý ra sao?
7. Mất availability do KMS/crypto failure có chấp nhận được không?
8. Bằng chứng nào cho thấy encryption và key policy **đang có hiệu lực trong runtime thật**?

## 4. Các tầng mã hóa at rest và phạm vi bảo vệ

### 4.1. Full-disk encryption (FDE) hoặc block/volume encryption

Mã hóa ở tầng ổ đĩa, block device hoặc managed volume thường minh bạch với database và ứng dụng.

**Lợi ích:** bảo vệ dữ liệu thô trên thiết bị hoặc volume snapshot trong những điều kiện nhất định, triển khai tương đối đồng nhất cho nhiều file.

**Giới hạn:** khi volume được mount và giải mã cho hệ điều hành, process/DB có quyền vẫn có thể đọc plaintext. FDE không biết tenant, role nghiệp vụ hoặc cột dữ liệu nhạy cảm.

### 4.2. Transparent Data Encryption (TDE)

TDE mã hóa dữ liệu ở tầng database engine/storage, thường gồm datafiles và một số thành phần lưu trữ theo khả năng cụ thể của DB.

**Lợi ích:** giảm rủi ro đọc trực tiếp bản sao file database/snapshot trong một số mô hình, ít thay đổi application query.

**Giới hạn:** query được database chấp nhận thường vẫn trả plaintext; **không thay Row-Level Security, tenant filter hay quyền SELECT**. Phải kiểm chứng riêng các loại log, temp storage, backup và replica theo sản phẩm/phiên bản.

### 4.3. File/object storage encryption

Object storage có thể hỗ trợ **server-side encryption** bằng khóa được dịch vụ quản lý hoặc khách hàng quản lý, hoặc **client-side encryption** trước khi upload.

**Điểm cần xem xét:** ai được decrypt, key policy có cho nhiều workload không, version/replica/lifecycle giữ ciphertext ra sao, URL tải file có cho service giải mã hộ người nhận hay không.

Một bucket “encrypted” nhưng có object ACL public vẫn có thể trả **nội dung giải mã** qua API storage cho mọi người nếu provider xử lý decrypt tự động. Vì vậy **mã hóa và authorization của object độc lập**.

### 4.4. Application-level / field-level encryption

Ứng dụng mã hóa những trường cụ thể **trước khi đưa vào database hoặc message store**.

**Lợi ích:** có thể giữ ciphertext ngay cả với người có quyền đọc storage/DB nhưng không có khả năng sử dụng khóa tương ứng; hỗ trợ tách quyền theo nghiệp vụ.

**Giới hạn:** tăng phức tạp key management, truy vấn, indexing, migration, rotation, data model, incident response và tính khả dụng; plaintext vẫn xuất hiện ở service có quyền decrypt.

### 4.5. Database/record/client-side envelope encryption

Một mô hình phổ biến là dùng **Data Encryption Key (DEK)** mã hóa record/file, và một khóa bảo vệ khóa khác (**Key Encryption Key — KEK**) để wrap DEK. KEK có thể được quản lý qua **KMS/HSM** hoặc hệ thống khóa chuyên dụng.

Điều này giảm nhu cầu đưa khóa gốc vào data store và giúp tách vòng đời khóa dữ liệu khỏi vòng đời khóa dùng để wrap.

### 4.6. So sánh tổng hợp

| Tầng | Giảm rủi ro khi mất bản sao lưu trữ | Tách khỏi người có quyền query DB | Tác động ứng dụng | Điểm kiểm soát chính |
|---|---|---|---|---|
| FDE/volume | Thường có | Không đáng kể sau khi mount | Thấp | Unlock key, device/snapshot, IAM |
| TDE | Có trong phạm vi DB engine | Thường không | Thấp–vừa | DB role, TDE key, backup coverage |
| Object server-side | Có khi ciphertext/khóa được tách hợp lý | Không áp dụng theo SQL; API object có thể giải mã hộ | Thấp–vừa | Bucket policy, KMS key, grants |
| Object client-side | Có | Có thể tách khỏi quản trị storage | Vừa–cao | App/service key, metadata, downloads |
| Field-level | Có với trường đã chọn | Có thể, nếu DB không có key và không giải mã tự động | Cao | Policy giải mã, schema, AEAD/AAD, KMS |
| Backup-level | Có đối với bản sao backup | Tùy nơi decrypt/restore | Vừa | Backup key, restore authorization và retention |

**Không có tầng nào “tốt nhất cho mọi trường hợp”.** Có thể dùng **phòng vệ chiều sâu**: volume/TDE để bảo vệ file hệ thống và field-level encryption cho một nhóm trường mà DBA không được phép xem plaintext.

## 5. Trust boundary của khóa mới quyết định hiệu quả

Mã hóa dữ liệu nhưng lưu khóa cạnh ciphertext với cùng quyền truy cập có thể làm biện pháp bảo vệ yếu đi nghiêm trọng.

~~~mermaid
flowchart LR
    APP["Authorized application workload"] --> POLICY["Business authorization"]
    POLICY --> DB[("Encrypted records / wrapped DEKs")]
    APP --> KMS["KMS: use KEK / decrypt wrapped DEK"]
    DB --> APP
    KMS --> APP
    APP --> USER["Allowed response fields"]
    OPS["Storage administrator"] --> DB
    OPS -. "No decrypt authority by design" .-> KMS
~~~

Sơ đồ thể hiện **mục tiêu tách quyền**: người có quyền đọc ciphertext từ storage **không tự có quyền KMS decrypt**. Trong thực tế, policy IAM, key grants, resource context và credential rotation phải làm điều này thành hiện thực.

### 5.1. Ba loại quyền cần xem riêng

| Quyền | Chủ thể ví dụ | Rủi ro |
|---|---|---|
| **Đọc ciphertext** | Backup operator, storage service | Dữ liệu bị lộ có thể chưa đọc được nếu key tách biệt |
| **Dùng khóa để decrypt** | Một số workload được cấp KMS permission | Nếu lấy được ciphertext, workload có thể giải mã trong scope được cấp |
| **Quản trị khóa/policy** | Security/KMS administrator | Có thể đổi grants, disable/delete key hoặc làm tăng phạm vi quyền |

Các quyền này nên được tách khi threat model yêu cầu. **Người quản trị key policy** có thể tạo rủi ro bằng cách tự cấp quyền, nên cần separation of duties, approval và audit thích hợp.

### 5.2. Least privilege trong thao tác KMS

Ví dụ service chỉ cần mã hóa event không nhất thiết cần mọi quyền `Encrypt`, `Decrypt`, `GenerateDataKey`, `CreateKey`, `ScheduleKeyDeletion`, `PutKeyPolicy`. Chọn quyền đúng theo luồng:

- Producer chỉ cần mã hóa có thể được cấp **encryption-only** nếu kiến trúc/thư viện hỗ trợ.
- Consumer được phép giải mã chỉ cần quyền **decrypt trong scope cần thiết**.
- Backup/restore role có quyền phù hợp đối với bộ key của backup, không nhất thiết toàn bộ key hệ thống.
- Quyền tạo, sửa policy, disable hoặc xóa khóa thuộc control plane riêng.

Không viết `kms:*` vào mọi service account để “đỡ lỗi khi rotate”.

### 5.3. Encryption context không phải bằng chứng quyền tự thân

Một số KMS hỗ trợ **encryption context** (dữ liệu liên quan được ràng buộc cryptographically và/hoặc dùng trong policy). Một chuỗi context như `tenant_id=A` có thể giúp phân biệt đối tượng **nếu KMS policy và ứng dụng thực thi đúng nguồn context**.

**Cảnh báo:** nếu client có thể gửi `tenant_id=B` và workload có quyền decrypt mọi context, việc thêm context vào request không tự bảo vệ tenant B. Cần **owner từ nguồn server đáng tin, IAM conditions thực và object-level authorization**.

## 6. Envelope encryption: DEK, KEK và KMS

**DEK** là khóa dùng để mã hóa payload cụ thể. **KEK** dùng để bảo vệ DEK; KMS thường nắm quyền với KEK và/hoặc thực hiện thao tác wrap/unwrap/GenerateDataKey qua API được kiểm soát.

~~~mermaid
sequenceDiagram
    participant A as Authorized application
    participant K as KMS / key service
    participant D as Encrypted data store
    A->>A: Verify actor/action/resource
    A->>K: GenerateDataKey(key ref, context)
    K-->>A: Plaintext DEK + encrypted/wrapped DEK
    A->>A: AEAD encrypt plaintext with DEK + nonce + AAD
    A->>D: Store ciphertext, nonce, tag, wrapped DEK, metadata
    Note over A: Clear plaintext DEK when no longer needed where feasible
    A->>D: Read ciphertext envelope
    D-->>A: Encrypted payload + wrapped DEK + metadata
    A->>K: Unwrap/decrypt DEK with authorized context
    K-->>A: Plaintext DEK
    A->>A: AEAD verify+decrypt under correct AAD
~~~

### 6.1. Vì sao không mã hóa mọi record trực tiếp bằng một KMS API?

KMS có thể có giới hạn kích thước payload, latency, throughput và chi phí; envelope encryption cho phép **mã hóa dữ liệu lớn tại application/storage** bằng DEK, dùng KMS để bảo vệ các khóa đó.

Không có quy tắc “một DEK cho mỗi row” áp dụng cho mọi sản phẩm. Có thể dùng per-record, per-object, per-batch hoặc per-tenant DEK, mỗi cách có đánh đổi về blast radius, nonce, rotation và chi phí.

### 6.2. Các phần của envelope

~~~text
EncryptedRecordEnvelope {
  format_version
  algorithm_id
  key_reference / KEK version
  wrapped_dek
  nonce / IV
  ciphertext
  authentication_tag
  aad_context_version
  permitted non-secret metadata
}
~~~

**Đây là mẫu cấu trúc**, không phải format chuẩn. Cần tránh cho metadata không được xác thực quyết định hành vi nguy hiểm. Nếu field thuật toán/phiên bản chưa được ràng buộc vào xác thực, attacker có thể cố **algorithm confusion hoặc metadata swapping** trong thiết kế yếu.

### 6.3. Chuẩn bị AAD có mục đích

**Associated Authenticated Data (AAD)** là dữ liệu được kiểm tra tính toàn vẹn cùng ciphertext trong **AEAD**, nhưng **không được mã hóa**. Ví dụ có thể ràng buộc:

~~~text
AAD = canonical_encode(
  application_id,
  data_type,
  tenant_id,
  immutable_record_id,
  schema_version,
  key_purpose
)
~~~

Nếu ciphertext từ tenant A bị tráo sang record B, AAD khác có thể làm xác thực AEAD thất bại — **nếu** hệ thống dùng context đáng tin, encoding không mơ hồ và không bỏ bước kiểm tra.

**Lưu ý về thay đổi owner:** nếu tenant_id/resource_id trong AAD thay đổi do một workflow chuyển quyền hợp lệ, phải thiết kế **re-encrypt/rebind và migration có kiểm chứng**. Không tự thay metadata bên ngoài rồi kỳ vọng decrypt thành công.

## 7. Mã hóa phải có cả confidentiality và integrity

Không phải chế độ mã hóa nào cũng bảo vệ khỏi việc ciphertext bị sửa. Đối với nhiều dữ liệu ứng dụng, **Authenticated Encryption with Associated Data (AEAD)** là lựa chọn phù hợp khi dùng thư viện đã được thẩm định.

### 7.1. Thuật toán và mode

Những lựa chọn phổ biến gồm **AES-GCM** hoặc **ChaCha20-Poly1305** trong phạm vi nền tảng/thư viện hỗ trợ. Chúng cung cấp mã hóa có xác thực nếu khóa, nonce và API được sử dụng đúng.

Những điều kiện quan trọng:

- Khóa phải được tạo bằng **cryptographically secure random source** hoặc KMS phù hợp, không dùng mật khẩu người dùng làm AES key trực tiếp.
- Với **AES-GCM**, tuyệt đối tránh **reuse nonce dưới cùng một key**; cách chọn nonce phải xét throughput và mô hình phân phối.
- Với ChaCha20-Poly1305, cũng phải tuân thủ ràng buộc nonce uniqueness theo API cụ thể.
- **Không bỏ qua authentication tag**, không trả plaintext khi verify thất bại.
- AAD phải được chuẩn hóa nhất quán và lấy từ nguồn có thẩm quyền.
- Không tự cài thuật toán/chế độ mã hóa để thay thư viện crypto đáng tin.
- Chọn key length/mode theo thư viện và yêu cầu hiện hành; không dùng CBC/CTR trần mà thiếu xác thực rồi giả định ciphertext không thể bị sửa.

### 7.2. Nonce/IV là gì?

**Nonce** hoặc IV (tùy thuật toán) là giá trị đầu vào giúp mã hóa các thông điệp khác nhau an toàn dưới cùng một key. Nó **thường không phải secret**, nhưng quy tắc sinh/đếm nonce và việc không trùng có vai trò sống còn.

Ví dụ đối với AES-GCM, một cách phổ biến là nonce 96-bit được sinh từ CSPRNG **theo giới hạn số message/khóa đã phân tích**, hoặc một cơ chế cấp nonce duy nhất có trạng thái. Với lượng lớn/concurrency cao, xác suất va chạm hoặc lỗi phối hợp giữa nhiều writer phải được đánh giá nghiêm túc.

Đừng lấy timestamp có độ phân giải thấp, user ID hoặc bộ đếm bị reset sau restart làm nonce mà không chứng minh uniqueness.

### 7.3. AEAD không tự chống rollback của toàn record

Attacker có thể thay ciphertext hiện hành bằng **một ciphertext cũ vốn có tag hợp lệ** trong cùng context. AEAD bảo đảm integrity của ciphertext đối với key/AAD, nhưng **không tự bảo đảm tính mới hoặc thứ tự**.

Cần thêm:

- Revision/version có nguồn đáng tin, so sánh khi đọc/ghi.
- Append-only audit hoặc counter/ledger bảo vệ thích hợp.
- Conditional write/transaction và trạng thái workflow.
- Chính sách chống replay đối với event/backup restore.

### 7.4. Không tự coi ciphertext là “ẩn danh”

Người có khóa giải mã được nội dung; metadata, kích thước, tần suất truy cập hoặc liên hệ giữa ciphertext cũng có thể tiết lộ thông tin. Encryption là một control bảo mật, **không tự làm mất tính chất dữ liệu cá nhân hay nghĩa vụ retention**.

## 8. Ví dụ mã giả: mã hóa field có ràng buộc tenant

Một service cần bảo vệ trường `bank_account_number` ngay cả khi người vận hành có quyền đọc bản sao database. API mã hóa được gói trong một domain service, thay vì để controller tự chọn key và AAD.

### 8.1. Hướng thiết kế

~~~python
# PSEUDOCODE: các API KMS/AEAD ở đây là interface minh họa,
# không phải code crypto production có thể chạy ngay.

def encrypt_bank_account(actor, tenant_id, record_id, account_number):
    resource = repository.find_authoritative_record(
        tenant_id=tenant_id,
        record_id=record_id,
    )
    require_permission(actor, "bank_account:write", resource)
    validate_bank_account_format(account_number)

    key_ref = key_registry.for_tenant_and_purpose(
        resource.tenant_id, purpose="bank-account"
    )
    dek_plain, dek_wrapped = kms.generate_data_key(
        key_ref=key_ref,
        context={"tenant": resource.tenant_id, "purpose": "bank-account"},
    )
    try:
        aad = canonical_aad(
            app="payments",
            purpose="bank-account",
            tenant=resource.tenant_id,
            record=resource.id,
            schema_version=3,
        )
        nonce = crypto.secure_unique_nonce_for_key(dek_plain)
        ciphertext, auth_tag = aead.encrypt(
            key=dek_plain,
            nonce=nonce,
            plaintext=account_number,
            aad=aad,
        )
        repository.save_encrypted_bank_account(
            record_id=resource.id,
            tenant_id=resource.tenant_id,
            expected_version=resource.version,
            key_ref=key_ref,
            wrapped_dek=dek_wrapped,
            nonce=nonce,
            ciphertext=ciphertext,
            tag=auth_tag,
            aad_schema=3,
        )
    finally:
        crypto.clear_key_material_best_effort(dek_plain)
~~~

**Hạn chế của ví dụ:** đa số runtime managed language không bảo đảm việc xóa plaintext/key khỏi mọi bản sao trong memory. `clear_key_material_best_effort` chỉ diễn tả ý định giảm thời gian tồn tại, không phải cam kết xóa sạch RAM. Trong production cần dùng API KMS và AEAD thật, xử lý transaction/error, đảm bảo nonce uniqueness và không làm lộ data key qua log/crash dump.

### 8.2. Giải mã có kiểm tra quyền

~~~python
def read_bank_account(actor, tenant_id, record_id):
    record = repository.find_authoritative_record(
        tenant_id=tenant_id,
        record_id=record_id,
    )
    if record is None:
        raise NotFound()
    require_permission(actor, "bank_account:read_secret", record)

    aad = canonical_aad(
        app="payments",
        purpose="bank-account",
        tenant=record.tenant_id,
        record=record.id,
        schema_version=record.aad_schema,
    )
    dek = kms.unwrap_data_key(
        key_ref=record.key_ref,
        wrapped_dek=record.wrapped_dek,
        context={"tenant": record.tenant_id, "purpose": "bank-account"},
    )
    try:
        plaintext = aead.decrypt_and_verify(
            key=dek,
            nonce=record.nonce,
            ciphertext=record.ciphertext,
            tag=record.tag,
            aad=aad,
        )
        return expose_minimum_fields_for_purpose(plaintext, actor)
    finally:
        crypto.clear_key_material_best_effort(dek)
~~~

**Quan trọng:** ví dụ chỉ nhằm mô tả **thứ tự các ranh giới**. Đừng dựa vào `key_ref` do client tự khai để quyết định key cho record. Nếu cần tối ưu thông lượng KMS bằng caching DEK, phải đánh giá **TTL, scope, khả năng revocation, memory exposure và blast radius**.

### 8.3. Khi dữ liệu không giải mã được

Nếu tag không hợp lệ hoặc context không khớp, phải:

1. **Không trả plaintext đoán được** và không thử một chế độ mã hóa không xác thực.
2. Không tự fallback sang một khóa “global” rộng hơn.
3. Trả lỗi có kiểm soát và ghi audit đủ để điều tra, không log ciphertext/secret nhạy cảm quá mức.
4. Giữ bằng chứng để xác định lỗi dữ liệu, key, migration hay hành vi trái phép.
5. Không tự xóa dữ liệu gốc hoặc thay bằng giá trị rỗng nếu chưa có workflow khắc phục rõ.

## 9. Key management: vòng đời quan trọng hơn việc chọn một thư viện

Khóa có thể bị tạo, sao chép, được cache, rotate hoặc xóa trong nhiều môi trường. Một thuật toán mạnh vẫn thất bại nếu key nằm trong source code hoặc được dùng bởi quá nhiều dịch vụ.

### 9.1. Key lifecycle

~~~mermaid
flowchart LR
    G["Generate / provision"] --> A["Authorize & activate"]
    A --> U["Use: encrypt/decrypt"]
    U --> R["Rotate / rewrap / reencrypt"]
    R --> U
    U --> D["Disable / revoke"]
    D --> AR["Retain for recovery or archive"]
    AR --> X["Destroy after authorized retention decision"]
~~~

**Chú ý:** “disable key” và “destroy key” không đồng nghĩa; key bị disable có thể kích hoạt lại theo policy, trong khi key bị hủy thực sự có thể khiến dữ liệu không bao giờ giải mã lại được.

### 9.2. Phát hành key

- Dùng **KMS/HSM hoặc CSPRNG** đáng tin; xác định ownership và mục đích key.
- Không hardcode AES key, IV hoặc master secret trong repository.
- Không tự tạo key từ email/tenant ID/password mà không dùng một KDF được thiết kế cho trường hợp đó.
- Tách key giữa **dev/test/staging/prod** và giữa những mục đích có rủi ro khác nhau.
- Quản lý alias/reference và version; không tự xem alias di động là một phiên bản key bất biến.
- Quy định ai có thể tạo key và ai có thể sửa chính sách key.

### 9.3. Lưu và sử dụng key

- KMS key material cần được bảo vệ trong boundary của hệ thống quản lý khóa.
- DEK plaintext chỉ nên ở process được phép xử lý và **trong khoảng thời gian cần thiết**.
- Không serialize plaintext DEK vào database, queue, log hoặc crash report.
- Lưu **wrapped DEK** cùng record có thể phù hợp nếu KEK không thể bị dùng bởi người chỉ có ciphertext.
- Bảo vệ secrets/config, kết nối đến KMS và workload credentials.
- Audit thao tác quản lý khóa và sử dụng quyền nhạy cảm trong giới hạn khả thi.

### 9.4. Rotation

Có ít nhất hai công việc khác nhau:

| Hoạt động | Mục đích | Dữ liệu phải thay |
|---|---|---|
| **Rotate KEK / rewrap DEK** | Thay khóa bảo vệ DEK | Thay wrapped DEK, có thể không phải mã hóa lại payload |
| **Rotate DEK / re-encrypt payload** | Thay chính khóa mã hóa nội dung | Phải decrypt/re-encrypt nội dung, nonce/tag và metadata phù hợp |

**Chỉ đổi alias của KMS key không có nghĩa tất cả dữ liệu cũ đã được tái mã hóa hoặc không còn decrypt bằng khóa cũ.** Cần biết thuật toán/version và dependency thực tế.

### 9.5. Rotation mà không mất dữ liệu

Một quy trình migration có thể:

1. Inventory record và `key_version` đang dùng.
2. Cấp khóa mới, kiểm tra quyền và khả năng decrypt của các consumer liên quan.
3. Ghi mới bằng key/version mới trong khi vẫn có kế hoạch đọc bản cũ có kiểm soát.
4. Rewrap/re-encrypt dần bằng job idempotent có revision.
5. Đối chiếu số lượng record, integrity, tag và trạng thái lỗi.
6. Thử restore backup/snapshot trong môi trường được phép.
7. Chỉ disable/retire khóa cũ khi **không còn dữ liệu cần giải mã bằng khóa đó**, kể cả backup và event lâu sống.
8. Ghi approval, audit và khả năng rollback.

Đừng xóa khóa cũ chỉ vì database hiện hành đã chuyển xong trong khi backup retention vẫn giữ ciphertext phiên bản trước.

## 10. Multi-tenant encryption: giảm blast radius giữa các tenant

Một SaaS có nhiều tenant có thể dùng một **shared KEK** cho tất cả, hoặc chọn key hierarchy tách theo tenant. Quyết định phụ thuộc yêu cầu cô lập, chi phí, khả năng vận hành và threat model.

### 10.1. Mô hình khóa minh họa

~~~text
Option A: shared KEK -> per-object DEK -> encrypted records nhiều tenant

Option B:
  Tenant A KEK -> A-specific DEKs -> tenant A encrypted records
  Tenant B KEK -> B-specific DEKs -> tenant B encrypted records

Option C:
  Shared root/management system
    -> service/purpose/region-scoped keys
    -> per-tenant or per-object DEKs
~~~

### 10.2. Các đánh đổi

| Thiết kế | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Một KEK dùng chung | Dễ quản lý, ít key policy | Nếu quyền decrypt quá rộng, blast radius lớn |
| Một KEK theo tenant | Giới hạn blast radius khi policy đúng, hỗ trợ lifecycle riêng | Nhiều key/grants, chi phí, quota và automation |
| Một DEK trên mỗi object | Giới hạn phạm vi một khóa nội dung, thuận tiện selective migration | Tăng metadata và thao tác wrap/unwrap |
| Key theo mục đích/dữ liệu nhạy cảm | Tách nghiệp vụ và nhóm dữ liệu | Chính sách phức tạp, rotation/migration cần kỷ luật |
| Client-managed key | Có thể tăng quyền kiểm soát của khách hàng | Khả năng mất khóa và gián đoạn dịch vụ, SLA/recovery |

**Tách key theo tenant chỉ mạnh khi quyền sử dụng key cũng tách.** Nếu mọi worker có `Decrypt` trên toàn bộ tenant keys, thiết kế có nhiều key nhưng không giảm đáng kể thẩm quyền của một worker bị chiếm.

### 10.3. AAD và chống tráo ciphertext giữa tenant

Một hệ thống có thể mã hóa số tài khoản của tenant A và tenant B bằng những DEK khác nhau hoặc cùng cấp key hierarchy. Dùng AAD dựa trên **tenant ID và record ID từ nguồn đáng tin** giúp phát hiện dữ liệu bị tráo vào một context không khớp.

Nhưng **AAD không phải authorization**. Khi attacker gọi API đọc B và backend có quyền lấy đúng record B và dùng AAD B, dữ liệu có thể decrypt bình thường. Phải áp tenant boundary **trước mỗi hành động**.

### 10.4. Chuyển ownership giữa tenant

Nếu object A chuyển sang B theo workflow được cấp quyền, cần quyết định:

- Ai được phép yêu cầu/chấp thuận việc chuyển?
- Ciphertext có cần **re-encrypt hoặc rewrap** dưới key B?
- AAD với tenant/owner có phải cập nhật?
- Đường download/export và job/cache cũ có còn quyền không?
- Backup, lịch sử và audit về A được xử lý ra sao?
- Có giao dịch/phiên bản để tránh trạng thái nửa A, nửa B không?

Chỉ sửa `tenant_id` trong database mà không chuyển khóa/AAD và quyền cũ có thể tạo **lỗi giải mã, rò dữ liệu hoặc quyền stale**.

## 11. Backup, snapshot, replica và restore

Backup thường là bản sao **có vòng đời dài nhất**, có thể nằm ở môi trường, tài khoản hoặc region khác. Encryption at rest phải bao quát **cả khả năng khôi phục**.

### 11.1. Backup không tự kế thừa bảo vệ source

Tùy công nghệ, backup có thể được tạo qua:

- Raw encrypted snapshot.
- Database logical dump có thể chứa plaintext ở thời điểm export.
- CSV, file archive hoặc data lake export.
- Object versioning/replication.
- Third-party backup agent có key riêng.

Phải xác minh **backup thực tế đã được mã hóa ở đâu và bằng key nào**, không suy từ việc source volume bật TDE.

### 11.2. Ma trận backup/restore

| Câu hỏi | Bằng chứng mong đợi |
|---|---|
| Bản sao backup được mã hóa không? | Cấu hình job, storage encryption và test lấy artifact |
| Key của backup nằm ở đâu? | KMS/key inventory, policy và audit |
| Ai được restore và decrypt? | Separate restore role/approval, effective grants |
| Backup cross-region/account có key nào? | Copy/replica encryption policy và restore test |
| Có key cũ phải giữ không? | Versioned key dependencies theo retention |
| Nếu mất KMS/region có thể phục hồi không? | Disaster recovery runbook và thử nghiệm định kỳ |
| Khi tenant xóa dữ liệu, backup xử lý thế nào? | Retention/deletion policy có thể vận hành và giải thích |
| Backup có bị ransomware xóa/ghi đè không? | Immutability/versioning/access controls độc lập |

### 11.3. Restore phải kiểm tra tenant boundary

Một operator có thể khôi phục bản sao database toàn bộ tenant bằng quyền cao. Restore không chỉ là giải mã: nó là **tác vụ có thể thay đổi ownership, trạng thái và dữ liệu của nhiều tenant**.

Quy trình cần scope, approval khi cần, chống nhầm đích, kiểm tra consistency, audit và bảo vệ dữ liệu staging. Không tự cho rằng restore đúng key thì restore đúng tenant.

### 11.4. Mất key cũng là sự cố availability

Kẻ tấn công phá hủy key, một thao tác `ScheduleKeyDeletion` sai hoặc cấu hình KMS lệch giữa region có thể làm backup không thể giải mã. Với hệ thống quan trọng, cần **key recovery/DR policy**, separation of duties và cảnh báo trước thay đổi nguy hiểm. Không biến key backup thành một bản plaintext secret mới nằm không được bảo vệ.

## 12. Những bản sao ngoài database thường bị bỏ quên

### 12.1. Log, trace và error

~~~python
# KHÔNG AN TOÀN: mã hóa DB không cứu được plaintext trong log.
logger.info("saving customer=%s", customer.__dict__)
~~~

Structured log nên ghi **actor/action/resource ID an toàn, trạng thái và mã lỗi cần thiết**, không log raw field nhạy cảm, data key, ciphertext nội bộ không cần hoặc KMS plaintext.

### 12.2. Cache và message queue

Redis có thể dùng persistence/snapshot; broker có thể lưu message trên ổ đĩa, replica, DLQ và backup. Kiểm tra:

- Có dữ liệu nhạy cảm thật sự cần ở cache/queue không?
- Có thể dùng reference thay vì raw payload không?
- Storage/broker có mã hóa at rest và quyền truy cập phù hợp không?
- Cache TTL, keyspace, encryption key và quyền consumer có hạn chế theo tenant không?
- Khi thu hồi quyền, job cached và quyết định decrypt có còn hợp lệ không?

Không lấy việc `queue encrypted` làm bằng chứng consumer có quyền đọc mọi message.

### 12.3. Search index và data warehouse

Một trường được field-encrypt trong DB có thể được decrypt để đưa vào search index dạng plaintext. Lúc đó **search index trở thành nguồn dữ liệu nhạy cảm mới**. Cần đánh giá:

- Có cần index đúng trường này hay dùng field khác/partial token?
- Có thể chỉ lưu kết quả aggregate/bucket không?
- Ai được query index, facet, count?
- Index/warehouse snapshot có mã hóa và retention không?

Encryption ở DB chỉ bảo vệ **bản sao DB**, không bảo vệ dữ liệu đã được chuyển sang nơi khác.

### 12.4. File tạm và export

CSV, XLSX, PDF, thumbnail và report xuất ra có thể chứa plaintext. Nếu lưu trên disk của container, ở tmp directory hoặc tải lên object storage, phải có chính sách encryption, TTL, quyền download và dọn dữ liệu sau khi dùng.

Một file đính kèm được client-side encrypt nhưng **thumbnail generator viết bản preview plaintext** là một đường vượt ranh giới bảo vệ.

### 12.5. Workstation và công cụ vận hành

Một script support có thể tải production backup hoặc query result xuống laptop. Lúc này disk encryption của server không còn là câu trả lời. Cần quy định truy cập, máy trạm được quản lý, không export không cần, key material và dữ liệu không được lưu ở thiết bị cá nhân ngoài chính sách.

## 13. Tìm kiếm và truy vấn trên dữ liệu đã mã hóa

Field-level encryption làm giảm khả năng DB xử lý trực tiếp plaintext. Nếu mã hóa `email` bằng AEAD với nonce khác nhau, hai giá trị email giống nhau **thường cho ciphertext khác nhau**. Đây là tính chất bảo mật mong muốn, nhưng một query `WHERE encrypted_email = ?` không thể tự tìm giá trị bản rõ theo cách thông thường.

### 13.1. Các nhu cầu truy vấn nên được phân biệt

| Nhu cầu nghiệp vụ | Cách tiếp cận cân nhắc | Rủi ro/giới hạn |
|---|---|---|
| Chỉ hiển thị cho người được cấp quyền | Mã hóa field và decrypt tại service có quyền | Thêm KMS latency; plaintext trong application memory |
| Tìm chính xác bằng email | Có thể dùng **blind index** được thiết kế đúng | Tiết lộ sự bằng nhau và tần suất; phải bảo vệ index key |
| Lọc theo khoảng tiền/ngày | Cân nhắc giữ metadata đã phân loại riêng nếu chính sách cho phép | Có thể tiết lộ phân bố; không nên tùy tiện dùng mã hóa bảo toàn thứ tự |
| Sort theo dữ liệu nhạy cảm | Thiết kế query service/độ chi tiết phù hợp | Server-side sorting trên ciphertext không đơn giản |
| Full-text search | Có thể dùng search index có quyền riêng hoặc giải pháp chuyên dụng | Index có thể chứa plaintext hoặc leakage đáng kể |
| Tính aggregate | Tính ở service được cấp quyền hoặc trên dữ liệu đã tổng hợp | Cần giới hạn tenant, count/facet và chi phí |

### 13.2. Vì sao deterministic encryption dễ bị lạm dụng?

Nếu hai plaintext giống nhau luôn tạo cùng ciphertext, hệ thống có thể so sánh bằng nhau nhưng cũng **lộ tần suất và quan hệ bằng nhau**. Với dữ liệu có ít giá trị khả dĩ như mã trạng thái, giới tính hoặc cờ boolean, attacker có thể suy đoán dù không biết trực tiếp plaintext.

**Không thay AEAD nonce ngẫu nhiên bằng nonce cố định để tìm kiếm cho tiện.** Việc tái sử dụng nonce dưới cùng key trong GCM có thể phá tính bảo mật nghiêm trọng. Nếu yêu cầu deterministic encryption thực sự bắt buộc, phải dùng **cơ chế chuyên dụng có mô hình bảo mật được review**, không tự biến AES-GCM thành deterministic mode.

### 13.3. Blind index cũng có rò rỉ thông tin

Một mẫu dùng trong một số hệ thống là tính index từ giá trị đã chuẩn hóa bằng **HMAC có key độc lập**, lưu index cạnh ciphertext. Khi tìm đúng một giá trị, service có quyền tính HMAC rồi so bằng nhau.

~~~text
Plaintext email
   -> normalize theo contract
   -> HMAC(index_key, tenant_scope || purpose || normalized_email)
   -> blind_index dùng cho exact lookup

Plaintext email
   -> AEAD encrypt bằng DEK riêng / nonce hợp lệ
   -> ciphertext dùng cho lưu trữ
~~~

Điều kiện và rủi ro:

- Key HMAC phải được **bảo vệ riêng**, không hardcode và không dùng hash thường cho dữ liệu dễ đoán.
- Blind index vẫn lộ **equality/frequency**, có thể lộ nhiều hơn khi kết hợp dữ liệu khác.
- Chuẩn hóa email/số điện thoại có thể phức tạp; sai lệch normalization gây tìm kiếm sai hoặc trùng định danh.
- Tránh một index toàn cục nếu tenant scope cần được tách.
- Key rotation của blind index đòi **recompute index và quản lý lookup trong giai đoạn chuyển đổi**.
- Nếu kẻ tấn công có quyền gọi API lookup tùy ý, vẫn có thể thực hiện **online enumeration**; cần authorization/rate limit.

Đừng xem blind index như **ẩn danh hóa** hoặc bằng chứng quyền truy cập.

### 13.4. Mã hóa không giải quyết rò rỉ metadata

Dù payload ciphertext an toàn, database có thể lộ:

- Record có tồn tại không.
- Kích thước ciphertext gần tương ứng chiều dài plaintext.
- Tần suất tạo/sửa/đọc một record.
- Quan hệ giữa tenant/resource và backup.
- Loại object, retention, timestamp, index và audit.

Những thông tin này có thể nhạy cảm tùy nghiệp vụ. Phân loại metadata, giới hạn query, logging và access control vẫn cần thiết.

## 14. Fail securely khi KMS, khóa hoặc dữ liệu mã hóa gặp lỗi

**Encryption at rest là một dependency về tính bí mật và khả dụng.** Khi dịch vụ khóa lỗi, ứng dụng phải có kế hoạch xử lý, không được hạ cấp sang plaintext ngoài chính sách.

### 14.1. Các anti-pattern

~~~python
# KHÔNG AN TOÀN: fallback lưu plaintext nếu KMS không sẵn sàng.
try:
    encrypted = encrypt_sensitive_value(value)
except KmsUnavailable:
    encrypted = value
database.save(encrypted)
~~~

~~~text
Nếu KMS trả lỗi Decrypt -> dùng global admin key.
Nếu sai authentication tag -> bỏ verify để lấy "gần đúng" nội dung.
Nếu app field encryption lỗi -> ghi cột plaintext tạm.
Nếu key bị disabled -> tự bật lại bằng service credential thường.
Nếu volume encryption lỗi -> triển khai một volume unencrypted để dịch vụ chạy tiếp.
~~~

Những fallback này có thể biến một sự cố availability thành một sự cố confidentiality hoặc privilege escalation.

### 14.2. Ma trận lỗi và hành vi phù hợp

| Lỗi | Hành vi không an toàn | Mục tiêu fail-secure |
|---|---|---|
| KMS không sẵn sàng khi ghi | Lưu plaintext | Không commit secret chưa mã hóa; trả lỗi/retry có hạn |
| KMS không sẵn sàng khi đọc | Dùng key/credential toàn cục ngoài quyền | Chỉ dùng cache key được phê duyệt với TTL/scope rõ; nếu không thì lỗi |
| Wrong key / wrong AAD | Thử tắt integrity check | Không trả plaintext, giữ bằng chứng và báo lỗi an toàn |
| Key disabled | Bật lại tự động bằng app role rộng | Cần workflow recovery có thẩm quyền |
| Wrapped DEK bị sửa | Chấp nhận dữ liệu khác phiên bản | Từ chối, không ghi đè record |
| DB encrypted field trống | Bỏ qua validation rồi coi là không có dữ liệu | Phân biệt dữ liệu chưa tồn tại với lỗi mã hóa/di trú |
| Rotation job fail | Xóa key cũ để “hoàn tất” | Dừng, đối soát và phục hồi có kiểm soát |
| Restore không tìm thấy key | Thay dữ liệu bằng giá trị mặc định | Không báo restore thành công; escalated recovery process |
| Audit/KMS policy lỗi | Cho mọi workload decrypt | Không mở quyền; log/cảnh báo theo contract |
| Temporary disk thiếu encryption | Ghi vào tmp plaintext mà không review | Chặn tác vụ hoặc chuyển sang nơi lưu được bảo vệ hợp lệ |

### 14.3. Cache plaintext DEK có hợp lệ không?

Trong một số hệ thống, cache DEK trong process có thể giảm độ trễ và giảm số lần gọi KMS. Đây là **đánh đổi có chủ đích**, không nên bật vô hạn:

- Scope cache theo tenant/key/purpose/workload.
- Định nghĩa TTL và limit số lượng key trong RAM.
- Xét hiệu lực thu hồi permission/KMS key; cache có thể tồn tại sau khi key bị disable.
- Bảo vệ process memory, crash dump, swap/hibernation và môi trường runtime.
- Khi KMS lỗi, định nghĩa có được sử dụng key đã cache cho tác vụ nào hay không.
- Có quan sát về cache hit, key version và khả năng tắt khẩn cấp.

Nếu yêu cầu thu hồi gần tức thời, cache plaintext key dài hạn có thể không đáp ứng threat model.

### 14.4. Giảm phụ thuộc nhưng không bỏ kiểm soát

Những hành động **không cần giải mã** vẫn có thể tiếp tục hoạt động trong outage KMS, ví dụ xem thông tin trạng thái công khai đã được cache hợp lệ. Nhưng request cần giải mã dữ liệu nhạy cảm **không được tự biến thành ALLOW** vì dịch vụ key đang lỗi.

## 15. Tính khả dụng và hiệu năng của encryption

### 15.1. Các chi phí cần đo

- CPU dùng cho AEAD encryption/decryption.
- KMS request latency, quota, throughput và chi phí.
- Metadata/wrapped DEK/nonce/tag tăng dung lượng.
- Độ phức tạp khi query hoặc index field đã mã hóa.
- Tải khi rotation/re-encryption toàn tập.
- Ảnh hưởng tới backup/restore, failover và recovery time.
- Khả năng tăng latency trên đường request nóng.

### 15.2. Cách giảm chi phí mà không phá mục tiêu

| Phương án | Lợi ích | Kiểm soát đi kèm |
|---|---|---|
| Envelope encryption | Không gửi toàn bộ payload lên KMS | DEK plaintext lifecycle và local AEAD đúng |
| Batch/reuse hợp lý theo scope | Giảm số lần tạo DEK | Giới hạn data/key blast radius và nonce uniqueness |
| Cache key có hạn | Giảm unwrap latency | TTL, revocation, memory protection |
| Chỉ field-encrypt trường cần | Giảm tác động tới query | Data classification và schema review |
| Rewrap KEK thay vì reencrypt | Rotation khóa wrap nhanh hơn | Không nhầm với việc đổi DEK |
| Migration theo batch/checkpoint | Tránh outage khi rotate nhiều record | Idempotency, version, reconciliation |

**Đừng tối ưu hóa bằng cách tắt authentication tag, dùng chung nonce hoặc ghi secret ở plaintext.** Những thay đổi đó có thể làm mất mục tiêu bảo vệ ngay từ đầu.

## 16. Key deletion và crypto-shredding: hiểu đúng giới hạn

**Crypto-shredding** là làm dữ liệu trở nên không thể giải mã bằng cách hủy khả năng truy cập **khóa cần thiết**. Trong một số mô hình, nó hỗ trợ mục tiêu xóa dữ liệu khi số bản sao ciphertext phân tán rất rộng.

Nhưng chỉ có thể dựa vào phương pháp này nếu:

1. Không còn **bản sao plaintext** hoặc bản copy có thể giải mã bằng khóa khác nằm ngoài phạm vi xóa.
2. Key thật sự bị hủy/không thể khôi phục theo quy trình KMS được sử dụng.
3. Không có cache key tồn tại sau thời điểm cần xóa trong phạm vi threat model.
4. Những backup/replica và key version cũ được quản lý theo lifecycle.
5. Khóa không được chia sẻ với dữ liệu **vẫn phải giữ lại**.
6. Quy trình có audit/approval và bằng chứng kiểm chứng phù hợp.

### 16.1. Ví dụ phá hủy khóa dùng chung là sai

Tenant A yêu cầu xóa dữ liệu. Nếu A và B đang dùng **cùng KEK** và data keys của B phụ thuộc nó, hủy KEK sẽ làm mất cả khả năng giải mã của B. Cần **key granularity** phù hợp với đơn vị xóa/retention.

### 16.2. Crypto-shredding không thay chính sách retention

Đôi khi cần giữ backup theo chính sách, hợp đồng hoặc yêu cầu vận hành. “Không còn decrypt” và “đã xóa mọi byte ciphertext” là **hai khẳng định khác nhau**. Không đưa ra tuyên bố tuân thủ pháp lý tuyệt đối nếu chưa có đánh giá phù hợp.

### 16.3. Chuyển tenant và key deletion

Khi tài nguyên được chuyển từ tenant A sang B, hủy key A **trước khi re-encrypt đúng scope** có thể làm mất dữ liệu B. Vì vậy một workflow chuyển sở hữu phải kiểm soát ràng buộc key, AAD, backup và trạng thái chuyển đổi trước khi thực hiện lifecycle action không đảo ngược.

## 17. Vận hành khóa: IAM, separation of duties và audit

### 17.1. Bảng quyền theo vai trò

| Principal | Quyền được xem xét | Quyền cần tránh nếu không có lý do |
|---|---|---|
| API ghi dữ liệu | Encrypt/GenerateDataKey đúng scope | Quản trị key policy, xóa khóa |
| API đọc secret | Decrypt đúng dữ liệu/tenant được cấp | Decrypt mọi key của mọi tenant |
| Batch re-encryption worker | Đọc ciphertext, dùng key old/new theo migration plan | Toàn quyền tạo/xóa key không kiểm soát |
| Backup service | Encrypt backup theo key và region phù hợp | Truy cập plaintext business data nếu không cần |
| Restore operator | Restore trong scope được phê duyệt | Truy cập mọi tenant/sửa mọi key policy |
| Security administrator | Quản trị key lifecycle theo quy trình | Tự thao tác dữ liệu khách hàng ngoài nhiệm vụ |
| Auditor | Xem metadata/audit được phép | Trực tiếp decrypt secret |
| Tenant administrator | Cấu hình nhu cầu product-level theo policy | Thay master key hoặc IAM toàn nền tảng |

Đây là **ma trận thiết kế**, không phải một policy IAM cụ thể. Khi áp lên cloud/KMS, phải kiểm tra quyền **thực tế** từ identity policies, resource/key policies, grants, roles kế thừa và các cơ chế tương ứng.

### 17.2. Separation of duties

Cần cân nhắc tách:

- Người cấp quyền giải mã khỏi người dùng khóa để đọc dữ liệu nhạy cảm.
- Người thực thi restore khỏi người phê duyệt restore diện rộng.
- Người xoay khóa khỏi người phê duyệt hủy key có dữ liệu còn phụ thuộc.
- Người tạo tenant key khỏi người tự thay mọi tenant mapping.

Không phải tất cả thao tác đều cần hai người. Độ nghiêm ngặt phụ thuộc phân loại dữ liệu và hậu quả.

### 17.3. Sự kiện cần audit

- Tạo, rotate, disable, schedule deletion và hủy khóa.
- Thay key policy, IAM grant, workload principal và encryption context policy.
- Bật/tắt encryption trên volume, bucket, database, backup.
- Rewrap/re-encrypt, restore hoặc key migration.
- Thất bại do sai AAD/tag/key và gia tăng decrypt requests bất thường.
- Quyền decrypt dùng ở một workload/region/tenant không dự kiến.

Không ghi **plaintext DEK, secret, nguyên bản dữ liệu khách hàng** trong audit. Việc log mỗi decrypt tùy thuộc khả năng và chi phí của KMS; vẫn cần dữ liệu đủ để điều tra sử dụng khóa trái phép.

## 18. Những sai lầm thiết kế thường gặp

### 18.1. “Có AES nên đã an toàn”

**Sai.** Cần biết mode, nonce, tag, key storage, IAM, source/backup/replica và threat model. AES không tự bảo vệ quyền truy cập sau giải mã.

### 18.2. “TDE bảo vệ khỏi SQL injection”

**Sai.** TDE thường giải mã dữ liệu cho database engine khi query hợp lệ được thực hiện. SQL injection/BOLA phải xử lý ở input validation, query parameterization và object-level authorization.

### 18.3. “KMS key được lưu trong cloud là không ai lạm dụng được”

**Sai.** Nếu workload/account có `Decrypt` hoặc admin có thể thay grant quá rộng, khóa vẫn có thể được sử dụng ngoài ý định.

### 18.4. “Có một khóa cho mọi tenant thì chi phí thấp nhất”

Không hẳn sai về chức năng, nhưng **blast radius và khả năng xóa/chuyển tenant** có thể không đáp ứng rủi ro. Phải đánh giá key granularity.

### 18.5. “Mã hóa backup không cần giữ khóa cũ”

**Sai.** Bản backup cũ có thể phụ thuộc key/version cũ. Hủy khóa sớm có thể khiến restore bất khả thi.

### 18.6. “Encryption có nghĩa dữ liệu không thể bị sửa”

**Không luôn đúng.** Một số mode chỉ bảo mật confidentiality, không có integrity. Ngay cả AEAD cũng không tự chống replay của ciphertext cũ.

### 18.7. “Dùng nonce cố định để search nhanh”

**Nguy hiểm.** Reuse nonce dưới cùng AES-GCM key có thể phá confidentiality và integrity. Không biến encryption mode thành deterministic theo cách tự chế.

### 18.8. “Mã hóa toàn bộ rồi lúc search thì decrypt mọi record”

Có thể tạo tải lớn, quyền giải mã quá rộng và nhiều plaintext trong RAM/cache. Cần thiết kế query/index và phạm vi dữ liệu theo purpose.

### 18.9. “Mã hóa xong là có thể log nguyên payload”

**Sai.** Log/trace có thể ghi plaintext trước encryption hoặc sau decryption và trở thành một bản sao mới.

### 18.10. “Hủy key là đã xóa mọi bản sao”

**Không mặc định.** Có thể còn plaintext export, cached key, backup dùng key khác hoặc người nhận bên ngoài.

### 18.11. “KMS lỗi thì lưu plaintext tạm”

**Sai đối với trường yêu cầu encryption.** Đây là fail-open từ lỗi availability sang lỗi confidentiality.

### 18.12. “Mã hóa ổ đĩa bảo vệ dữ liệu khi process đang chạy”

**Không đủ.** Khi volume được unlock, các process có quyền có thể truy cập dữ liệu đã giải mã. Cần runtime isolation và authorization.

### 18.13. “Một blob có tag hợp lệ chắc chắn là phiên bản mới nhất”

**Sai.** Tag đúng không bảo vệ tính mới nếu attacker replay ciphertext cũ hợp lệ. Cần version/transaction/anti-replay.

### 18.14. “Key của tenant A không bao giờ dùng được ở B nên không cần tenant authz”

**Sai.** Nếu API/worker có quyền gọi KMS cho cả A/B, authorization nghiệp vụ vẫn là bắt buộc.

### 18.15. “Mã hóa data file là đã mã hóa mọi bản sao”

**Sai.** Index, log, backup, export, temp file, replica và BI pipeline cần inventory riêng.

## 19. Security invariants cho encryption at rest

Mỗi invariant dưới đây là **yêu cầu để kiểm chứng**, chưa phải khẳng định một hệ thống đã đạt.

| ID | Bất biến bảo mật | Bằng chứng |
|---|---|---|
| DP-01 | Dữ liệu nhạy cảm có inventory các nơi lưu/bản sao và phân loại | Data flow, asset register và storage review |
| DP-02 | Tầng mã hóa được chọn đúng threat model và mục đích | Architecture decision record, threat scenarios |
| DP-03 | Dữ liệu cần mã hóa không được commit plaintext do fallback lỗi | Fault-injection và inspection |
| DP-04 | Bản sao DB/object/backup/replica/temp thuộc scope bảo vệ tương ứng | Runtime config, backup and export tests |
| DP-05 | Plaintext key không nằm trong source, DB, log hoặc artifact thường | Secret scans, key handling review |
| DP-06 | Workload dùng khóa theo action/service/tenant scope tối thiểu | Effective KMS IAM/grant tests |
| DP-07 | Quản trị key policy và sử dụng key nhạy cảm có kiểm soát | Role mapping, approval và audit |
| DP-08 | AEAD được dùng đúng; tag và AAD không bị bỏ qua | Crypto API tests và tampering tests |
| DP-09 | Nonce không bị reuse trong phạm vi key theo thiết kế | Nonce generation review, stress/concurrency tests |
| DP-10 | Dữ liệu/ciphertext bị tráo giữa tenant/resource không được chấp nhận | Wrong AAD/tenant swap tests |
| DP-11 | Quyền giải mã business data kiểm tra principal–action–resource | Object-level authorization tests |
| DP-12 | Key rotation/rewrap/re-encrypt giữ dữ liệu và quyền đúng | Migration/recovery/version tests |
| DP-13 | Không hủy key còn cần cho backup/replica/tenant hợp lệ | Key dependency inventory và restore test |
| DP-14 | Backup thực tế mã hóa và có thể restore dưới quyền được phép | Restore drill và backup key test |
| DP-15 | Encryption không phá availability ngoài contract đã duyệt | KMS outage, quota, failover test |
| DP-16 | Encryption không tự được coi là ngăn replay/rollback ciphertext | Version/TOCTOU/replay tests |
| DP-17 | Search/index/analytics không tái lộ field đã mã hóa ngoài quyền | Data lineage và output/access test |
| DP-18 | Xóa tenant/crypto-shred không làm mất dữ liệu tenant khác | Key granularity và deletion rehearsal |
| DP-19 | Secrets và ciphertext/plaintext không bị log hay export trái mục đích | Logging/trace/DLQ/export tests |
| DP-20 | Environment và region dùng key/trust/config đúng scope | Dev/staging/prod & cross-region tests |
| DP-21 | Key disabled/revoked không tạo đường fallback admin/global | Fail-secure negative tests |
| DP-22 | Encryption context/AAD lấy từ nguồn server có thẩm quyền | Tenant spoofing/metadata integrity tests |
| DP-23 | Thay encryption config/key policy được audit và review | CI/CD, drift detection và audit |
| DP-24 | Đánh giá rủi ro runtime khi attacker đã có quyền decrypt | Blast radius tests, incident runbook |

### 19.1. Chỉ đo “encryption enabled=true” là chưa đủ

Một tag cấu hình nói volume hoặc bucket được mã hóa không chứng minh:

- DEK/KEK được bảo vệ tách biệt khỏi data reader.
- Workload chỉ được decrypt đúng tenant/resource.
- Backup logical export đã được mã hóa.
- Dữ liệu không có bản sao plaintext trong log/search.
- Restore được dữ liệu khi key cũ bị retire.
- Mọi environment và replica chạy cùng policy.

**Bằng chứng thiết kế an toàn** cần kết hợp config hiệu lực, IAM, data-flow inventory, phép thử toàn đường và kiểm tra side effect.

## 20. Ma trận kiểm thử mã hóa at rest

### 20.1. Đường đọc/ghi và confidentiality

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T01 | Tạo record nhạy cảm đúng quyền | Bản lưu trên DB chứa ciphertext/metadata, không có field plaintext ngoài contract |
| T02 | Đọc record bằng principal có quyền | Service giải mã đúng và chỉ trả field được phép |
| T03 | Đọc record bằng principal thiếu quyền | Không decrypt/trả dữ liệu, kể cả khi biết record ID |
| T04 | Tenant A đoán ID của B | Không có đường API lấy plaintext B |
| T05 | Nhân viên chỉ có quyền backup/storage đọc file | Chỉ thấy ciphertext trong phạm vi được thiết kế |
| T06 | DBA query bảng TDE đang online | Threat model xác nhận khả năng đọc plaintext và control bổ sung |
| T07 | Bucket storage có encryption nhưng object policy public | Test phát hiện policy truy cập sai |
| T08 | API export CSV/PDF | File có encryption/TTL/access đúng scope; không xuất field dư |
| T09 | Search index hoặc BI pipeline | Không giữ plaintext ngoài classification/policy |
| T10 | Local temp file/cache/queue | Bảo vệ và vòng đời đúng khi có dữ liệu nhạy cảm |

### 20.2. AEAD, AAD, nonce và integrity

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T11 | Ciphertext bị sửa một byte | AEAD verify fail; không trả plaintext |
| T12 | Authentication tag bị sửa | Decrypt thất bại có kiểm soát |
| T13 | AAD tenant A bị dùng với ciphertext B | Không giải mã hợp lệ |
| T14 | Wrapped DEK của record khác bị tráo | Không giải mã thành dữ liệu chấp nhận được |
| T15 | Nonce metadata bị sửa | Không giải mã hợp lệ |
| T16 | Tạo nhiều record đồng thời | Không tái sử dụng nonce/key ngoài thiết kế |
| T17 | Replay ciphertext cũ hợp lệ | Version/anti-replay kiểm soát tính mới |
| T18 | Sửa algorithm_id/version metadata | Không cho downgrade/algorithm confusion |
| T19 | Dữ liệu rỗng/Unicode/binary có kích thước giới hạn | Mã hóa/giải mã đúng byte semantics |
| T20 | Resource đổi owner/AAD context | Rebind/re-encrypt theo workflow, không mất dữ liệu hoặc lộ quyền |

### 20.3. KMS/IAM và key lifecycle

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T21 | Encryption-only worker cố decrypt | IAM/KMS policy từ chối |
| T22 | Tenant A workload gọi KMS context tenant B | Bị chặn theo thiết kế hiệu lực |
| T23 | App worker cố `ScheduleKeyDeletion` | Không có quyền |
| T24 | KMS timeout khi ghi | Không lưu plaintext/fallback global key |
| T25 | KMS timeout khi đọc | Fail theo contract; không vượt cache/revocation policy |
| T26 | Key disabled hoặc quyền bị revoke | Hành vi tương thích với effective cache TTL và policy |
| T27 | Rotate KEK rồi rewrap DEKs | Dữ liệu đọc đúng; không nhầm rewrap với reencrypt |
| T28 | Rotate DEK và đổi nonce/tag | Dữ liệu và AAD hợp lệ sau migration |
| T29 | Migration job crash và retry | Idempotent, không hỏng record/đánh mất version |
| T30 | Hủy key còn backup phụ thuộc | Quy trình chặn hoặc cảnh báo trước thao tác |
| T31 | Key alias/rotation thay đổi giữa hai request | Giải mã theo key reference/version đúng |
| T32 | Quyền key admin bị cấp chéo môi trường | Config review phát hiện và chặn |

### 20.4. Backup, tenancy, lỗi và vận hành

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| T33 | Raw disk snapshot bị truy cập trong test | Ciphertext không thể đọc nếu không có unlock/key theo threat model |
| T34 | Logical DB dump | Được mã hóa/bảo vệ như backup dù nguồn dùng TDE |
| T35 | Copy backup sang region/account khác | Dùng key policy/restore rights đã được kiểm chứng |
| T36 | Restore backup cũ sau rotation | Khôi phục được bằng key version hợp lệ |
| T37 | Tenant A crypto-shred | Không mất khả năng đọc dữ liệu tenant B |
| T38 | Tenant disable account khi còn jobs/cache key | Không decrypt/gửi dữ liệu ngoài contract thu hồi |
| T39 | Log, trace hoặc DLQ chứa plaintext/DEK | Test phát hiện và chặn phát hành |
| T40 | Mất KMS service trong tình huống DR | Không mất quyền kiểm soát; recovery/availability theo runbook |
| T41 | Rollback application dùng schema/AAD cũ | Không bỏ integrity verification hoặc làm sai mapping |
| T42 | App lỗi serializer trước khi ghi | Không commit một phần plaintext |
| T43 | Plaintext bị ghi vào BI/search secondary index | Inventory và kiểm tra quyền phát hiện |
| T44 | Key management API grant quyền rộng bất thường | Audit/monitoring và review phát hiện |
| T45 | Restore từ tenant A sang B nhầm scope | Không commit/sửa dữ liệu B khi thiếu quyền |
| T46 | Một worker bị chiếm nhưng có quyền nhiều tenant | Đánh giá blast radius thực thay vì giả định mỗi key riêng là đủ |
| T47 | Workload có quyền ciphertext nhưng không có `Decrypt` | Không thể gọi KMS decrypt qua đường khác được cấp nhầm |
| T48 | Dataset lớn và rotation dưới tải | Kiểm chứng quota, rate limit, checkpoint, consistency và RTO |

### 20.5. Pseudocode kiểm thử encryption boundary

~~~python
# PSEUDOCODE TEST: cần triển khai bằng framework/fixture được phép.
record_id = create_sensitive_record_as(
    principal="tenant_A_owner",
    value="TEST_ACCOUNT_NUMBER",
)

stored = read_raw_test_record(record_id)
assert "TEST_ACCOUNT_NUMBER" not in stored.raw_storage_representation
assert stored.ciphertext is not None
assert stored.wrapped_dek is not None

denied = read_sensitive_record_as("tenant_B_viewer", record_id)
assert denied.is_denied
assert no_plaintext_response_or_export(denied)

tampered = copy_test_envelope(stored)
tampered.ciphertext = flip_one_bit(tampered.ciphertext)
assert decrypt_in_test_harness(tampered).authentication_failed

with simulate_kms_unavailable():
    failed_write = create_sensitive_record_as(
        principal="tenant_A_owner",
        value="NEW_TEST_SECRET",
    )
    assert failed_write.is_rejected_or_safely_retried
    assert no_plaintext_record_committed()
~~~

**Chỉ chạy ở môi trường kiểm thử có quyền và dữ liệu giả lập.** Việc kiểm tra chuỗi plaintext không xuất hiện trong một phần dữ liệu chỉ là **smoke test**, không chứng minh toàn bộ lưu trữ, replica, temp file hay backup không có bản sao plaintext. Cần kiểm chứng đường dữ liệu thực và cấu hình hiệu lực.

### 20.6. Negative test phải kiểm cả dữ liệu và side effect

Một request giải mã bị từ chối nhưng đã ghi plaintext vào cache, trace hoặc tạo job export là **thất bại của trust boundary**. Test nên đối chiếu:

- Response và body/header.
- DB/object/backup contents.
- Thao tác KMS và key grants.
- Cache, queue, retry, DLQ, search index và temp file.
- Log/tracing và telemetry.
- Trạng thái record/version sau lỗi.
- Các bản sao cross-region/environment.

## 21. Case study: mã hóa dữ liệu khách hàng trong SaaS đa tenant

### 21.1. Bối cảnh

Một SaaS quản lý thu phí có tenant **Orchid** và **Maple**. Khách hàng lưu hồ sơ, hóa đơn, thông tin ngân hàng và tài liệu đính kèm. Hệ thống hiện có:

~~~text
API -> Shared PostgreSQL database (TDE/volume encryption)
API -> Object storage attachments
API -> Redis cache
API -> Search index
API -> Export worker -> CSV/PDF object storage
Backup service -> Cross-region backup
Admin tooling -> Restore / migration
~~~

**Tình trạng ban đầu:**

1. Database volume được mã hóa nhưng field `bank_account_number` lưu plaintext trong bảng.
2. Tài khoản DB của support có quyền query mọi tenant.
3. File CSV export được lưu không có TTL ở một bucket khác.
4. Search index giữ số tài khoản ở dạng plaintext để tìm exact match.
5. Backup job tạo logical dump vào temp storage trước khi upload.
6. Redis có cache profile và số tài khoản trong nhiều giờ.
7. Một KMS key dùng chung cho cả hai tenant; mọi worker có `Decrypt`.
8. Team định dùng AES-GCM với nonce lấy từ timestamp theo giây.
9. Rotation KEK chỉ được thực hiện với database hiện hành, không xét backup cũ.
10. Khi KMS timeout, API fallback lưu plaintext để không mất giao dịch.
11. Công cụ hỗ trợ có thể tạo plaintext export mà không cần review.

### 21.2. Yêu cầu thực hành

1. Vẽ **trust boundary** của dữ liệu và khóa qua API, DB, KMS, cache, index, object, export, backup và support.
2. Nêu **ít nhất mười rủi ro** mà “volume encryption enabled” không xử lý.
3. Chọn **tầng mã hóa** thích hợp cho mỗi loại dữ liệu; giải thích lý do.
4. Thiết kế DEK/KEK hierarchy và **quyền KMS theo workload/tenant**.
5. Xác định AAD phù hợp để phát hiện tráo encrypted record giữa Orchid/Maple.
6. Thiết kế phương án tìm exact match số tài khoản mà không tự tái sử dụng nonce hoặc lộ raw plaintext trong index.
7. Đề xuất rotation và backup restore workflow không làm mất dữ liệu cũ.
8. Viết **tám negative tests**, ba test lỗi và một test khôi phục.
9. Nêu cách chứng minh dữ liệu không bị ghi plaintext khi KMS lỗi.

### 21.3. Gợi ý lời giải

**Phân tích rủi ro:** TDE/volume không che plaintext trước DBA/support; export bucket và logical dump là bản sao độc lập; Redis/index chứa plaintext; worker có KMS quyền rộng; nonce timestamp trùng trong concurrent workload; backup key dependency bị bỏ quên; fallback lưu plaintext phá ranh giới; support export có thể vượt tenant policy.

### 21.4. Bảng control đề xuất

| Thành phần | Control minh họa |
|---|---|
| Database volume | Bật encryption at rest có key policy, backup scope và kiểm chứng |
| Bank account field | AEAD field encryption bằng DEK + AAD record/tenant, chỉ decrypt khi action được phép |
| KMS | KEK theo tenant hoặc purpose khi phù hợp, grants tối thiểu; app không có key-admin |
| Object attachments | Storage encryption và object-level permission; có thể client-side encrypt tài liệu rất nhạy cảm |
| Redis | Tránh cache secret nếu không cần; nếu phải cache, giới hạn TTL/scope/reader và data at rest |
| Search | Bỏ số tài khoản plaintext; đánh giá blind index keyed theo scope và leakage |
| Export worker | Decrypt đúng field/resource khi actor có quyền export; file private có TTL |
| Backup | Logical dump được mã hóa ở nơi lưu/tạm phù hợp, key dependency và DR restore test |
| Support | Quyền theo tenant/ticket/approval; không có đường export secret mặc định |
| KMS outage | Không ghi plaintext; lỗi/retry được kiểm soát |

### 21.5. Một số test cần chạy

| Test | Kết quả mong đợi |
|---|---|
| User Orchid dùng ID ngân hàng Maple | Không giải mã trả dữ liệu Maple |
| Support chỉ có storage/DB raw read thử lấy số tài khoản | Không đọc được plaintext của field cần bảo vệ |
| Worker tenant Orchid dùng key context Maple | KMS/policy chặn theo thiết kế |
| Ciphertext record Maple bị tráo vào record Orchid | AEAD/AAD check fail |
| Ghi nhiều bản ghi cùng giây | Không tái sử dụng nonce dưới cùng key |
| Search index được rebuild | Không đưa số tài khoản plaintext vào index |
| Export bucket và CSV được kiểm tra | Không tồn tại file public/không TTL ngoài contract |
| Tenant Maple xóa bản ghi nhưng Orchid còn dữ liệu | Không làm hỏng key/dữ liệu Orchid |
| KMS timeout khi ghi | Không có record plaintext bị commit |
| Rotate KEK khi worker đang xử lý | Dữ liệu có thể đọc/ghi đúng theo version/transition |
| Backup restore sau rotation | Đọc được dữ liệu bằng key version hợp lệ |
| Audit KMS bị mở quyền admin | Cảnh báo/review theo policy |

### 21.6. Bằng chứng kiến trúc cần bàn giao

- Data-flow inventory có cả plaintext tại app, cache, export, index, backup.
- Sơ đồ khóa và IAM KMS: ai encrypt, decrypt, rotate, destroy.
- Test AEAD tamper, wrong AAD, nonce uniqueness và record swap.
- Effective encryption configurations của DB, object, cache/queue, backup.
- Kết quả negative tests xuyên tenant và khi KMS outage.
- Kết quả restore backup cũ, rewrap/re-encrypt và key dependency mapping.
- Audit của thay đổi key policy, support access và export.
- Documented residual risks, ví dụ plaintext vẫn nằm trong app memory.

## 22. Quy trình đánh giá thiết kế trước triển khai

### 22.1. Khởi đầu bằng dữ liệu và trust boundary

1. **Inventory:** bảng/cột, object, file tạm, log, cache, queue, index, export, backup và replica.
2. **Classification:** phân biệt secret, PII, dữ liệu nghiệp vụ nhạy cảm, metadata.
3. **Threat model:** attacker có thể lấy media, snapshot, DB read, workload token hay KMS permission?
4. **Boundary:** đâu là điểm plaintext tồn tại, ai có khả năng decrypt?
5. **Encryption layer:** quyết định FDE/TDE/object/field/backup theo rủi ro từng tài sản.
6. **Key hierarchy:** DEK/KEK scope, KMS trust roots, environment/region/tenant.
7. **Authority:** ai có quyền dùng khóa, cấp grant, restore, rotate, xóa?
8. **Failure contract:** KMS outage, wrong tag/AAD, mất key, backup restore, rollover.
9. **Test:** data coverage, cross-tenant, key IAM, tampering, rotation, recovery.
10. **Review:** hiệu năng, vận hành, monitoring và rủi ro tồn dư.

### 22.2. Review khi thay schema hoặc workflow

| Thay đổi | Điều cần review |
|---|---|
| Thêm field nhạy cảm | Có cần field-level encryption, cache/index/export policy mới không? |
| Thêm job/worker | Cần decrypt không, role KMS nào và scope tenant/resource? |
| Thêm region/replica | Key residency/copy/grant và restore có đổi không? |
| Thêm warehouse/search | Dữ liệu dẫn xuất có chứa plaintext hoặc searchable leakage? |
| Đổi AAD hoặc owner | Có cần reencrypt/migrate metadata để vẫn decrypt đúng? |
| Rotate key | Những dataset/backup/version nào còn phụ thuộc? |
| Đổi KMS policy | Có mở decrypt qua role kế thừa hoặc cross-account không? |
| Cho tenant tự quản lý key | Khả năng disable/delete, recover, SLA và quyền sửa key |
| Rollback version ứng dụng | Có thể đọc format/DEK/version mới mà không bỏ tag check không? |

### 22.3. Kiểm chứng effective runtime

**Mã hóa at rest không nên được đánh giá chỉ bằng một dòng IaC.** Hãy đối chiếu:

- Bucket/database/volume encryption configuration trên môi trường triển khai.
- KMS key policy, grants, IAM effective access và credential của workload.
- Các bản snapshot/backup thực được tạo.
- Khả năng decrypt của principal có và không có quyền.
- Encryption format/version của record mới và record cũ.
- Test triển khai với storage/backup/restore và log thực.
- Phát hiện drift giữa staging/prod, region và replica.

### 22.4. Vận hành và giám sát

- Alert khi key sắp hết hạn/được schedule deletion, key disabled hoặc grants bị thay bất thường.
- Theo dõi KMS errors, throttling và latency để phát hiện rủi ro availability.
- Giám sát tăng đột biến của decrypt requests theo identity/service, trong giới hạn telemetry bảo vệ.
- Theo dõi rotation progress và các record không thể decrypt sau migration.
- Diễn tập restore và incident key compromise; rà soát quyền support/DB admin.
- Review đường export, temp file và log mới được thêm sau release.

**Audit và monitoring cũng là dữ liệu:** tránh ghi raw secret, DEK, sensitive plaintext hoặc thông tin không cần thiết để giảm thêm bề mặt chia sẻ.

## 23. Checklist mã hóa at rest

- [ ] Đã xác định dữ liệu nhạy cảm, nơi lưu và tất cả bản sao dẫn xuất/backup.
- [ ] Threat model phân biệt mất media/snapshot với application/DB/key compromise.
- [ ] Đã chọn đúng tầng FDE/TDE/object/field encryption cho mỗi tài sản.
- [ ] Có bằng chứng runtime rằng các volume, database, bucket, backup cần mã hóa đang được mã hóa.
- [ ] Không coi TDE/FDE là biện pháp ngăn SQL injection, BOLA hoặc quyền DB sai.
- [ ] Data key và key-encryption key được phân biệt; nguồn khóa và trust boundary rõ.
- [ ] Plaintext key không nằm trong source, DB thông thường, log hoặc artifact.
- [ ] KMS/IAM grants theo workload, tenant/purpose và hành động tối thiểu cần thiết.
- [ ] Quyền quản trị key được tách khỏi quyền đọc dữ liệu và có audit/approval phù hợp.
- [ ] Field-level encryption dùng cơ chế AEAD được thư viện đáng tin hỗ trợ.
- [ ] Nonce/IV generation bảo đảm không reuse theo yêu cầu của mode/key.
- [ ] Authentication tag và AAD luôn được verify; metadata được ràng buộc đúng contract.
- [ ] Tenant/resource ownership được kiểm tra từ nguồn server có thẩm quyền trước decrypt.
- [ ] Không dùng encryption context tự khai làm thay thế authorization.
- [ ] Ciphertext cũ bị replay/rollback được kiểm soát bằng revision/state phù hợp.
- [ ] Search/index/analytics không làm lộ lại plaintext ngoài data classification.
- [ ] Đã đánh giá blind index/deterministic leakage nếu cần exact lookup.
- [ ] Cache, queue, DLQ, log, trace, temp file và export có phạm vi mã hóa/quyền/retention rõ.
- [ ] Backup, snapshot, replica và copy cross-region dùng key/protection được kiểm chứng.
- [ ] Có restore test từ backup đã mã hóa, kể cả các key version cũ.
- [ ] Rotation KEK/DEK phân biệt rewrap với reencrypt và có migration/reconciliation.
- [ ] Key cũ không bị retire trước khi hết mọi data dependency, gồm backup.
- [ ] Key deletion/crypto-shredding không gây mất dữ liệu tenant/resource khác.
- [ ] KMS outage, tag mismatch, key disabled hoặc config lỗi không dẫn tới plaintext fallback.
- [ ] Plaintext/key caching trong memory có TTL/scope/risk được duyệt.
- [ ] Không dùng cùng key/credential production cho dev/staging/test.
- [ ] Worker, backup, admin và support tooling có quyền decrypt phù hợp nhiệm vụ.
- [ ] Test tính bí mật, integrity, tampering, wrong AAD, cross-tenant và permission deny.
- [ ] Có test concurrency/nonce, TOCTOU, replay, fault injection, rollback và disaster recovery.
- [ ] Báo cáo có build/config, owner, phạm vi control, bằng chứng và rủi ro tồn dư.

**Kết luận:** **Mã hóa at rest** không chỉ là chọn một thuật toán hoặc bật tùy chọn “encrypt” trên storage. Thiết kế an toàn phải trả lời **dữ liệu nào được mã hóa ở đâu, ai có ciphertext, ai được sử dụng khóa, lúc nào xuất hiện plaintext và làm sao khôi phục khi key hoặc hệ thống lỗi**. Hãy kết hợp **AEAD đúng cách, DEK/KEK, KMS/IAM theo least privilege, tách tenant và mục đích, backup/rotation/restore được kiểm chứng**, cùng authorization và quản lý các bản sao. Khi không có fallback plaintext và bằng chứng runtime chứng minh các trust boundary được cưỡng chế, encryption at rest mới thật sự góp phần giảm blast radius, bảo vệ dữ liệu và hỗ trợ quyết định kiến trúc trước khi triển khai.
