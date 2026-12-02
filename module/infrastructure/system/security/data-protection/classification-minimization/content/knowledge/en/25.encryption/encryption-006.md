# Application-level encryption: Mã hóa dữ liệu tại tầng ứng dụng theo mục đích và vòng đời

> **Chương:** Encryption  
> **Chủ đề:** Application-level encryption  
> **Phạm vi:** Bảo vệ dữ liệu ngay trước khi rời ranh giới xử lý của ứng dụng bằng mã hóa có xác thực, gắn với phân loại nhạy cảm, tối thiểu hóa thu thập/chia sẻ, phân quyền giải mã, quản lý khóa và vòng đời bản sao. Mã hóa bổ sung, **không thay thế**, masking, retention, xóa, kiểm soát log, backup và dữ liệu kiểm thử trong mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **application-level encryption** và khác biệt với TLS, full-disk encryption, database TDE, storage-side encryption, hashing và tokenization.
2. Xác định **threat model, trust boundary, loại dữ liệu và mục đích xử lý** để chọn field, record hay object cần mã hóa trước khi ghi lưu hoặc chia sẻ.
3. Thiết kế **authenticated encryption with associated data (AEAD)** với AES-GCM hoặc thư viện hỗ trợ ChaCha20-Poly1305, quản lý **nonce, tag, AAD, định dạng envelope và khóa** đúng cách.
4. Phân biệt **data encryption key (DEK)** và **key-encryption key (KEK)**, giải thích envelope encryption, KMS/HSM, key wrapping, tách quyền đọc ciphertext và quyền decrypt.
5. Vận dụng chính sách **purpose + actor + tenant + record + field + classification** để không giải mã hoặc phát plaintext ngoài nhu cầu recipient.
6. Phân tích search, filtering, indexing, equality leakage, blind index, deterministic encryption, sao chép ciphertext và metadata; hiểu tại sao mã hóa không làm dữ liệu tự trở thành vô danh.
7. Thiết kế rotation, key compromise response, revoke quyền decrypt, backup/restore và crypto-shredding với giới hạn thực tế.
8. Đọc ví dụ Java/JCA, pseudo Spring Boot, JSON/YAML contract, SQL và các test chống tamper, sai AAD, reuse nonce, cross-tenant, logging leakage.
9. Trình bày rõ các điều mã hóa **không bảo vệ**: ứng dụng đã bị chiếm quyền, plaintext trong RAM/browser/log, phép giải mã được cấp quá rộng, suy luận qua metadata và dữ liệu đã gửi cho bên nhận.

## 1. Application-level encryption là gì?

**Application-level encryption** là cơ chế **ứng dụng chủ động mã hóa dữ liệu bằng khóa và thuật toán phù hợp trước khi dữ liệu được lưu ở nơi mà ứng dụng muốn giới hạn khả năng đọc plaintext**. Điểm mã hóa thường nằm trong service, domain boundary, data access adapter hoặc một thành phần mã hóa chuyên trách được gọi bởi ứng dụng. Khi cần dùng dữ liệu, ứng dụng **kiểm tra quyền, mục đích và bối cảnh**, rồi mới cho thành phần được cấp phép giải mã.

Ví dụ hệ thống quản lý giao hàng có địa chỉ và số liên hệ thuộc nhóm dữ liệu cá nhân nhạy cảm theo taxonomy nội bộ. Service có thể:

- Chỉ thu **địa chỉ cần để thực hiện chuyến giao hiện tại** thay vì cả hồ sơ cư trú.
- Trước khi ghi, mã hóa **delivery_address** và **recipient_contact** bằng AEAD.
- Lưu envelope chứa **ciphertext, nonce, thuật toán và tham chiếu khóa**, không lưu plaintext tại cột cần bảo vệ.
- Trả trạng thái giao hàng cho Notification Service mà **không giải mã địa chỉ**.
- Chỉ giải mã địa chỉ cho đúng shipper đang được phân công, trong workflow giao hàng, và chỉ khi cần.
- Sau khi nhiệm vụ kết thúc, thu hồi quyền giải mã hoặc quyền đọc dữ liệu theo assignment.
- Khi hết retention, áp chính sách xóa đối với ciphertext và các bản sao phù hợp.

**Mã hóa không biến một field không cần thiết thành cần thiết.** Nếu Notification Service chỉ cần trạng thái đơn hàng, không nên gửi địa chỉ đã mã hóa rồi yêu cầu consumer tự bỏ; tốt hơn là không chia sẻ trường đó.

### 1.1. Ba mục tiêu phải giữ riêng

1. **Confidentiality:** người không có khóa hoặc quyền giải mã phù hợp không đọc được plaintext từ ciphertext.
2. **Integrity/authenticity của ciphertext và ngữ cảnh:** phát hiện sửa đổi dữ liệu hoặc đổi ngữ cảnh trái phép bằng AEAD và AAD khi được dùng đúng.
3. **Purpose limitation và minimization:** ứng dụng quyết định **có cần xử lý/giải mã/chia sẻ dữ liệu hay không**, độc lập với việc ciphertext đang tồn tại.

AEAD không tự chứng minh **ai đã tạo bản ghi** hoặc **người dùng có được phép đọc**; các thuộc tính này cần nguồn danh tính, authorization, kiểm soát nguồn ghi và audit riêng.

## 2. So sánh các lớp bảo vệ dữ liệu

| Cơ chế | Bảo vệ chính | Không tự bảo vệ |
| --- | --- | --- |
| **TLS** | Dữ liệu khi truyền giữa các endpoint đã xác thực | Plaintext trong ứng dụng, log, DB hay tại endpoint |
| **Full-disk encryption** | Thiết bị/ổ đĩa khi bị truy cập trái phép trong tình trạng cụ thể | Người có quyền qua OS/DB sau khi volume được mở |
| **Database TDE** | Tệp database, WAL hoặc một số backup theo cơ chế DB | Query hợp lệ của DB engine hoặc tài khoản SQL có quyền |
| **Storage-side encryption** | Object/blob được storage mã hóa ở lớp lưu | Service có quyền đọc plaintext qua API storage |
| **Application-level AEAD** | Field/document đã mã hóa trước khi ghi/truyền qua một ranh giới | Ứng dụng trước mã hóa/sau giải mã, quyền decrypt quá rộng |
| **Field masking** | Hạn chế giá trị hiển thị với một recipient | Bản raw ở backend nếu vẫn được gửi/ghi |
| **Tokenization** | Thay giá trị gốc bằng token; mapping ở vùng bảo vệ | Khả năng liên kết và quyền truy cập vault mapping |
| **Cryptographic hash** | Tạo dấu vết một chiều cho mục đích phù hợp | Không phải mã hóa có thể giải ngược; dữ liệu ít entropy có thể bị dò |
| **Password hashing/KDF** | Xác minh mật khẩu mà không cần lưu mật khẩu gốc | Không thay mã hóa cho dữ liệu cần đọc lại |

**Các lớp này có thể bổ sung nhau.** Một địa chỉ mã hóa tại ứng dụng vẫn cần TLS, quyền DB hạn chế, bảo vệ khóa, backup, monitoring và retention. Một hệ thống dùng TDE không tự có bảo vệ ở mức field khi một SQL reader hợp lệ có quyền đọc dữ liệu.

### 2.1. Mã hóa và ký số không giống nhau

AEAD tag kiểm tra dữ liệu không bị sửa mà không có quyền sử dụng khóa đối xứng và AAD tương ứng. **Chữ ký số** nhằm xác minh bằng khóa công khai theo mô hình riêng; nó không tự mã hóa nội dung. Khi cần chứng minh nguồn phát hành tài liệu giữa các bên, có thể phải dùng **chữ ký số hoặc cơ chế xác minh nguồn riêng** bên cạnh mã hóa.

## 3. Bắt đầu từ threat model thay vì thuật toán

Trước khi chọn AES-GCM, xác định:

- **Tài sản:** field, file, OCR text, token, chứng từ, cache hay bản dẫn xuất?
- **Đối thủ/rủi ro:** DB reader quá rộng, SQL dump, backup bị lộ, nhân viên nội bộ, provider storage, service bị chiếm quyền, file export hay log?
- **Ranh giới tin cậy:** ứng dụng, DB, KMS, data warehouse và consumer nào được phép thấy plaintext?
- **Chức năng:** hệ thống cần đọc lại, tìm kiếm, so khớp, báo cáo, chia sẻ raw hay chỉ kết quả?
- **Dữ liệu trong sử dụng:** lúc nào plaintext nằm trong RAM, UI, request, response hoặc analytics?
- **Khóa:** ai giữ, ai được dùng, khi revoke hoặc bị lộ sẽ xảy ra gì?
- **Vòng đời:** khi nào xóa dữ liệu, khóa, wrapped DEK, index và bản copy?
- **Khả năng vận hành:** latency KMS, rotate hàng loạt, DR/restore, mất mạng, failure modes?

### 3.1. Bảng threat–control minh họa

| Threat | AEAD tại ứng dụng có thể giúp gì? | Kiểm soát bổ sung |
| --- | --- | --- |
| DB dump bị lộ | Giảm khả năng đọc field đã mã hóa | Khóa ngoài DB, IAM, backup encryption |
| SQL reader có SELECT | Chỉ đọc ciphertext khi app mã hóa trước DB | Tránh plaintext/index nhạy cảm, RLS |
| Backup chứa bản dữ liệu cũ | Ciphertext giữ bí mật khi khóa không lộ | Backup key separation, restore reconciliation |
| Tenant A nhận ciphertext tenant B | AAD có thể phát hiện đổi ngữ cảnh nếu kiểm tra đúng | Tenant/record authorization ở mọi API |
| Ứng dụng bị chiếm quyền và có quyền decrypt | **Không bảo đảm ngăn đọc plaintext** | Least privilege, isolation, rate limit, detection |
| Phát raw data qua log trước mã hóa | AEAD lưu DB không giúp | Không log body, redaction và audit |
| File export plaintext đã tải | Mã hóa ở DB không tự giúp | Export authorization, output protection, lifecycle |
| Khóa bị lộ cùng ciphertext | Bảo vệ có thể mất | KMS/HSM, rotation, điều tra, scope khóa |
| Sai dữ liệu trước mã hóa | Mã hóa bảo vệ đúng giá trị sai | Validation, accuracy, provenance |
| Truy vấn theo giá trị ciphertext | Có thể lộ pattern hoặc không query được | Blind index có review và giới hạn leakage |

### 3.2. Mã hóa không phải thay thế authorization

Một service **được phép gọi KMS Decrypt cho mọi tenant** vẫn có thể giải mã mọi ciphertext nếu các kiểm soát khác yếu. Kiến trúc phải bảo đảm **actor–purpose–tenant–resource–field** được đánh giá trước khi gọi đường giải mã, kể cả với workload nội bộ.

## 4. Chọn granularity: Field, record, object hay tenant

| Đơn vị | Khi phù hợp | Ưu điểm | Thách thức |
| --- | --- | --- | --- |
| **Field-level** | Phone, address, ID, medical note | Chỉ giải mã trường cần | Query/index, mapping, nested fields |
| **Record-level** | Một hồ sơ được dùng và quản trị như đơn vị | Dễ đóng gói/restrict theo record | Muốn đọc 1 field có thể cần giải mã cả record |
| **Document/object-level** | PDF, ảnh, file OCR, ZIP | Bảo vệ file và bản sao lưu | Preview/search, kích thước, streaming |
| **Dataset/batch** | Bản export hoặc data pipeline có recipient riêng | Quản trị một gói giao dữ liệu | Khó giới hạn từng row/field |
| **Per-tenant key domain** | Tách quyền theo tenant | Blast radius nhỏ hơn khóa toàn hệ thống | Nhiều key refs, kiểm soát tenant đúng |
| **Per-record/per-object DEK** | Nhạy cảm cao, cần vòng đời hẹp | Rotation/crypto-shred hẹp hơn | Metadata, độ trễ KMS/wrapping, chi phí |

**Đơn vị mã hóa không nhất thiết trùng đơn vị quyền.** Một document mã hóa chung vẫn phải có **field redaction, role-based viewer và kiểm soát export** nếu một người chỉ được xem một phần.

### 4.1. Không mã hóa mọi thứ theo một cách máy móc

Khóa chính, thời điểm vận hành và mã vùng có thể cần filter/join. Mã hóa bừa bãi có thể phá index, tăng chi phí và khiến đội phát triển lén tạo **plaintext shadow columns**. Thiết kế nên chọn **field cần mã hóa, trường metadata được giữ rõ, query tối thiểu và leakage chấp nhận được** theo threat model.

## 5. AEAD: Mã hóa đồng thời xác thực dữ liệu

**Authenticated Encryption with Associated Data (AEAD)** cung cấp **confidentiality** cho plaintext và **xác thực tính toàn vẹn** của ciphertext cùng phần metadata **AAD (additional authenticated data)**. Hai lựa chọn thông dụng trong thư viện mật mã được bảo trì là **AES-GCM** và **ChaCha20-Poly1305**; lựa chọn cụ thể phụ thuộc nền tảng, chính sách và khả năng tăng tốc phần cứng.

Với AES-GCM, thao tác khái niệm:

~~~text
Input:
  plaintext = dữ liệu được phép mã hóa
  DEK = khóa bí mật dùng với thuật toán
  nonce = giá trị không được tái sử dụng với cùng key
  AAD = ngữ cảnh ổn định cần ràng buộc integrity

Output:
  ciphertext || authentication_tag

Decrypt:
  key + nonce + AAD + ciphertext_and_tag
  -> plaintext hoặc AUTHENTICATION_FAILURE
~~~

**Tag verification phải xảy ra trước khi plaintext được tin cậy hoặc đưa vào nghiệp vụ.** Với Java/JCA, gọi doFinal trả plaintext hoặc ném lỗi nếu tag không hợp lệ; không tự dùng plaintext trung gian khi decryption thất bại.

### 5.1. Vì sao không tự ghép AES-CBC và checksum?

Chỉ mã hóa AES-CBC mà không có xác thực có thể bị sửa ciphertext hoặc padding oracle nếu xử lý lỗi kém. Nếu chọn cấu trúc khác, cần thiết kế **encrypt-then-MAC chuẩn với thư viện và chuyên môn phù hợp**. Với ứng dụng mới, dùng **AEAD đã được thẩm định** thay vì tự chế phối hợp cipher, IV và MAC.

### 5.2. Chỉ thuật toán mạnh vẫn chưa đủ

AES-GCM dùng đúng thuật toán nhưng nonce trùng, khóa bị hardcode, AAD bị bỏ, key service trả mọi khóa cho mọi actor hoặc logger ghi plaintext đều có thể gây lộ. **Mật mã mạnh là một thành phần của kiến trúc**, không phải kết quả bảo vệ tự động.

## 6. Khóa, nonce, tag và AAD: Bốn khái niệm khác nhau

| Thành phần | Bí mật? | Vai trò | Quy tắc |
| --- | --- | --- | --- |
| **DEK/secret key** | Có | Giải mã dữ liệu | Bảo vệ bằng KMS/HSM/keystore, quyền tối thiểu |
| **Nonce/IV của AEAD** | Không cần bí mật | Bảo đảm mỗi lần mã hóa với key có ngữ cảnh nonce phù hợp | Không tái sử dụng cùng key theo yêu cầu thuật toán |
| **Authentication tag** | Không phải khóa bí mật | Phát hiện sửa ciphertext/AAD hoặc sai key/nonce | Không bỏ qua xác minh |
| **AAD** | Không bí mật, nhưng được xác thực | Ràng buộc ngữ cảnh như tenant/record/field | Dạng byte phải giống khi encrypt/decrypt |
| **Key reference/algorithm ID** | Thường không bí mật | Hỗ trợ định tuyến giải mã/rotation | Kiểm soát integrity, version và quyền |
| **Plaintext** | Có thể nhạy cảm | Giá trị cần bảo vệ | Không ghi log hoặc giữ ngoài scope |

### 6.1. Nonce uniqueness với AES-GCM

Với cấu hình thông dụng, AES-GCM dùng **nonce 96-bit** và tag **128-bit**. **Tái sử dụng nonce với cùng key có thể phá vỡ bảo mật nghiêm trọng**. Tạo nonce bằng **SecureRandom** đúng cách có thể phù hợp với lượng mã hóa đã được giới hạn và đánh giá; với số lượng rất lớn hoặc nhiều tiến trình, cần **chiến lược đảm bảo uniqueness**, phân vùng key/nonce hoặc giới hạn vòng đời khóa. Không khẳng định random 96-bit khiến collision bất khả thi.

Nếu sử dụng counter-based nonce, phải chống **reuse sau restart, rollback, backup restore, race giữa nhiều instance và clone VM**. Không đơn giản dùng timestamp hoặc record ID khi không chứng minh uniqueness theo key.

### 6.2. Không tự tái dùng nonce khi retry

Một request mã hóa bị retry nên được **mã hóa lại với nonce mới** hoặc dùng kết quả ciphertext đã tạo trước như một artifact bất biến nếu workflow idempotent. Không dùng lại nonce cố định với plaintext mới. Nếu cùng ciphertext được phát lại, đó là **replay của artifact**, khác với thao tác encrypt mới.

### 6.3. Tag không nên bị rút ngắn tùy ý

Độ dài tag và limits phải theo thuật toán, thư viện và profile đã được duyệt. Ví dụ trong bài sử dụng **128-bit tag** với AES-GCM. Không tự chọn tag rất ngắn chỉ để giảm vài byte mà không đánh giá xác suất forgery và giới hạn số lần xử lý.

## 7. Associated data: Ràng buộc ciphertext với đúng ngữ cảnh

Một ciphertext có thể bị copy từ record A sang B nếu ứng dụng chỉ lưu chuỗi ciphertext và luôn dùng cùng khóa. **AAD** giúp phát hiện tráo đổi ngữ cảnh được đưa vào khi encrypt.

Một AAD có thể bao gồm:

~~~text
format=enc-v1
tenantRef=TENANT-DEMO
assetType=order_contact
recordRef=ORDER-DEMO-021
fieldPath=delivery.recipientPhone
contextVersion=1
~~~

Khi decrypt, ứng dụng cần **tự dựng expected AAD từ ngữ cảnh đã xác minh**, không lấy AAD do attacker gửi rồi coi đó là đúng. Nếu ciphertext thuộc ORDER A được chép sang ORDER B, expected recordRef khác, AEAD verification sẽ thất bại khi dữ liệu được ràng buộc đúng.

### 7.1. AAD không được mã hóa

AAD được **xác thực nhưng không che giấu**. Không đặt số điện thoại, nội dung ghi chú hay token bí mật vào AAD chỉ vì tiện; metadata có thể xuất hiện trong storage, log hoặc truy vấn. **Tham chiếu record/tenant vẫn có thể liên kết cá nhân**, nên cần phân loại và quyền phù hợp.

### 7.2. Stable AAD và dữ liệu có thể đổi

Không đưa vào AAD một nhãn dễ đổi, ví dụ **classification hiện hành** hoặc purpose của lượt đọc, nếu việc thay đổi hợp pháp khiến ciphertext cũ không thể giải mã. Thay vào đó:

- Gắn AAD với **identity/field/record/version ổn định** theo contract.
- Lưu **AAD format version** để migration.
- Xem policy và authorization **ở runtime** độc lập với AAD.
- Nếu cần đổi identity/context được ràng buộc, **giải mã và mã hóa lại có kiểm soát**, không chỉ sửa metadata ngoài ciphertext.

### 7.3. Canonical encoding

Các thành phần AAD phải có **thứ tự và encoding byte cố định**, UTF-8 nếu là text, phân biệt rõ delimiter/length và normalize ID theo quy tắc. Hai service cùng ý nghĩa nhưng khác khoảng trắng hoặc thứ tự field có thể gây decrypt thất bại. Không để user nhập chuỗi tự do có thể làm mơ hồ AAD.

## 8. Envelope format: Mỗi ciphertext phải biết giải mã thế nào

Không nên lưu một chuỗi Base64 trần rồi dựa vào cấu hình hiện tại để suy thuật toán/khóa dùng lúc tạo. Một **cipher envelope** có thể gồm:

~~~json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyRef": "kms://illustrative/tenant-dek-7",
  "nonceB64": "BASE64_NONCE_DEMO",
  "ciphertextAndTagB64": "BASE64_CIPHERTEXT_TAG_DEMO",
  "aadFormat": "tenant-record-field-v1"
}
~~~

Các chuỗi **BASE64_..._DEMO** là placeholder không giải mã được, chỉ minh họa schema. Với thiết kế envelope encryption, có thể cần thêm **wrappedDEK**, wrapping algorithm, KEK reference và version; những thành phần đó là metadata/bản khóa được bọc, không được phép chứa raw DEK.

### 8.1. Parse không đồng nghĩa tin cậy

Kẻ tấn công có thể đổi **keyRef, algorithm, nonce, metadata** trong storage. Hệ thống cần:

1. Hạn chế algorithm và format version theo allowlist đã phê duyệt.
2. Không chấp nhận thuật toán “NONE” hoặc downgrades từ input.
3. Xác minh keyRef nằm trong **đúng tenant/key domain** và policy.
4. Dùng expected AAD do server tạo.
5. Chỉ trả plaintext sau khi tag pass và authorization được kiểm tra.
6. Hạn chế kích thước input và xử lý lỗi để tránh lạm dụng tài nguyên.

### 8.2. Ciphertext không tự là định dạng đã chuẩn hóa

Base64 là **encoding**, không phải mã hóa. Phần payload có thể có **nonce + ciphertext + tag** dạng nhị phân, nhưng cần format/version rõ để giải mã về sau. Không dựa vào thứ tự byte tự chế không được ghi tài liệu.

## 9. Key hierarchy: DEK, KEK, KMS và HSM

Trong **envelope encryption** thường có:

- **DEK (data encryption key):** khóa đối xứng trực tiếp mã hóa dữ liệu.
- **KEK (key-encryption key):** khóa dùng để bọc/mở DEK theo cơ chế đã được duyệt.
- **KMS:** dịch vụ quản lý quyền, vòng đời và thao tác với khóa.
- **HSM:** phần cứng chuyên biệt có thể bảo vệ hoặc thực hiện một số thao tác khóa; không phải lúc nào kiến trúc cũng cần HSM riêng.
- **Wrapped DEK:** bản khóa dữ liệu được bọc, có thể lưu cùng ciphertext nếu cơ chế đáp ứng threat model.

~~~mermaid
flowchart TD
    A[Ứng dụng: dữ liệu đã được duyệt] --> B[DEK tạm trong vùng đáng tin]
    C[KMS/HSM quản lý KEK và policy] --> D[Wrap hoặc Unwrap DEK]
    B --> E[AEAD: plaintext + nonce + expected AAD]
    E --> F[Ciphertext + tag + envelope metadata]
    D --> G[Wrapped DEK]
    G --> F
    F --> H[(DB, object store, backup)]
    I[Actor request + purpose + label] --> J[PDP/PEP]
    J -->|ALLOW| K[Unwrap DEK đúng domain]
    C --> K
    K --> L[AEAD decrypt + verify tag/AAD]
    H --> L
    L --> M[Chỉ field cần trong response]
    J -->|DENY| N[Không giải mã hoặc không phát raw]
~~~

### 9.1. Tách quyền KMS và quyền DB

Một tài khoản chỉ đọc DB có thể thấy ciphertext nhưng **không có quyền Unwrap/Decrypt**. Một service có quyền KMS không tự có quyền truy vấn tất cả bản ghi. Cần đặt **hai hoặc nhiều ranh giới phân quyền độc lập** để giảm nguy cơ actor có một loại quyền chiếm được toàn bộ dữ liệu.

### 9.2. Phạm vi khóa

| Phạm vi DEK | Ưu điểm | Rủi ro/trade-off |
| --- | --- | --- |
| Chung cho toàn ứng dụng | Ít metadata, đơn giản ban đầu | Blast radius lớn, rotation khó |
| Theo tenant | Phân tách tenant, dễ quản trị chính sách | Không tách rủi ro giữa các record trong tenant |
| Theo nhóm dữ liệu/mục đích | Phù hợp nhóm quyền và vòng đời | Cần mapping và migration cẩn thận |
| Theo record/object | Thu hồi hoặc xử lý khóa ở scope nhỏ | Nhiều DEK/wrapped DEK và chi phí quản lý |
| Theo field nhạy cảm | Granularity cao | Phức tạp index, read paths, latency và lifecycle |

Không có lựa chọn phổ quát: chọn theo **độ nhạy cảm, số lượng bản ghi, yêu cầu revoke/restore, tải, threat model và khả năng kiểm soát metadata**.

### 9.3. Cache DEK

Một cache DEK ngắn hạn có thể giảm số lần gọi KMS, nhưng nó **tạo thêm bản sao plaintext key trong RAM**. Cần hạn TTL, kích thước, isolation, quyền process, handling khi bị lộ, rotation và clear/restart tương ứng. Không cache DEK vô hạn trong singleton rồi coi đó là KMS bảo vệ hoàn chỉnh.

## 10. Quy trình ghi dữ liệu đã mã hóa

Ví dụ thiết kế cho field **recipientPhone**:

1. API chỉ nhận field khi task/purpose đòi hỏi; từ chối hoặc loại input thừa trước khi log.
2. Xác thực actor và quyền **write_contact** đúng tenant/record.
3. Validate định dạng, giới hạn độ dài, normalize theo hợp đồng nghiệp vụ.
4. Chọn key domain và DEK hợp lệ theo policy; nhận khóa qua KMS/keystore bảo vệ.
5. Tạo **nonce mới duy nhất theo key** cho thao tác.
6. Tự xây **AAD ổn định từ record/tenant/field**.
7. AEAD encrypt, nhận ciphertext và tag; tạo envelope có version.
8. Ghi ciphertext/envelope trong transaction, không lưu shadow plaintext.
9. Tạo event **không chứa raw contact** cho recipient không cần.
10. Ghi audit **metadata** về thao tác và phiên bản, không ghi plaintext/key.

~~~text
Client -> authenticated API -> field necessity/validation
       -> policy/key selection -> AEAD encrypt with AAD
       -> ciphertext envelope -> database
       -> event metadata/projection (not raw values)
~~~

### 10.1. Lỗi trước mã hóa nguy hiểm hơn lỗi sau

Reverse proxy, request logger, error handler, debugger, tracing và analytics SDK có thể ghi raw body **trước khi code mã hóa chạy**. Application-level encryption không che được dữ liệu đã chảy qua các điểm đó. Phải kiểm soát **toàn ingress path**.

## 11. Quy trình đọc và giải mã theo nhu cầu

Một endpoint chỉ cần status không nên giải mã phone rồi bỏ field trước khi trả response. Luồng phù hợp:

~~~text
GET /orders/{ref}/status
 -> authorize read_status
 -> query projection (orderRef, status)
 -> return status

GET /orders/{ref}/delivery-contact
 -> authenticate actor, verify tenant/assignment/purpose
 -> authorize read_sensitive_contact
 -> fetch encrypted field envelope for approved record
 -> resolve right keyRef with KMS authorization
 -> reconstruct expected AAD from trusted identifiers
 -> AEAD decrypt and verify tag
 -> return only recipient-allowed output
 -> audit metadata
~~~

### 11.1. Decrypt on demand

Giải mã **càng gần thời điểm sử dụng càng tốt**, chỉ trên lượng dữ liệu cần thiết. Tránh load cả CustomerEntity vào service rồi decrypt mọi field cho tiện, khi nghiệp vụ chỉ cần một mã vùng hoặc trạng thái.

### 11.2. Quyền giải mã và quyền chia sẻ khác nhau

Actor có quyền **read_raw_contact** trong một màn hình chưa chắc được phép **bulk_export**, **share_external** hoặc **download_unredacted_document**. Một gateway hoặc worker tạo file có thể là **recipient mới** với vòng đời riêng. Không tái dùng decision cho một action sang action khác.

## 12. Java/JCA: Ví dụ AES-GCM field encryption

Đoạn Java sau minh họa **primitive AEAD và envelope dữ liệu**, không phải một dịch vụ production hoàn chỉnh. Chỉ triển khai khi key management, authorization, metadata và lifecycle đã được thiết kế. Java runtime cần hỗ trợ mức khóa theo thuật toán đã chọn.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class FieldAead {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    public record Envelope(
        int formatVersion,
        String algorithm,
        String keyRef,
        String nonceB64,
        String ciphertextAndTagB64,
        String aadFormat
    ) {}

    public static Envelope encrypt(
            byte[] plaintext,
            SecretKey dek,
            String approvedKeyRef,
            byte[] canonicalAad) throws GeneralSecurityException {

        if (plaintext == null || dek == null || canonicalAad == null)
            throw new IllegalArgumentException("Missing input");

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce); // policy phải giới hạn số lần dùng cùng DEK

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                    new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(canonicalAad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new Envelope(
            1, "AES-256-GCM", approvedKeyRef,
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(ciphertextAndTag),
            "tenant-record-field-v1"
        );
    }

    public static byte[] decrypt(
            Envelope env,
            SecretKey approvedDek,
            byte[] expectedCanonicalAad) throws GeneralSecurityException {

        if (env == null || approvedDek == null ||
            expectedCanonicalAad == null || env.formatVersion() != 1 ||
            !"AES-256-GCM".equals(env.algorithm()) ||
            !"tenant-record-field-v1".equals(env.aadFormat())) {
            throw new GeneralSecurityException("Invalid envelope");
        }

        byte[] nonce = Base64.getDecoder().decode(env.nonceB64());
        byte[] encrypted = Base64.getDecoder()
                .decode(env.ciphertextAndTagB64());

        if (nonce.length != NONCE_BYTES || encrypted.length < TAG_BITS / 8)
            throw new GeneralSecurityException("Invalid AEAD length");

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, approvedDek,
                    new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(expectedCanonicalAad);

        // Nếu ciphertext/tag/AAD/key sai, doFinal thất bại.
        return cipher.doFinal(encrypted);
    }

    private FieldAead() {}
}
~~~

**Điều kiện bắt buộc trước khi áp dụng:**

- Đoạn code này **không tạo/lưu/quản lý khóa**. DEK phải được cấp từ một hệ thống key management có kiểm soát; **không hardcode** hay đưa DEK vào source/config/log.
- Nhãn AES-256-GCM đúng khi **DEK là AES 256-bit**; ứng dụng thực phải xác minh loại/độ dài khóa trước khi đặt nhãn hoặc mã hóa.
- **approvedKeyRef** chỉ từ registry/authority tin cậy, không lấy từ input tự khai.
- Nonce random 96-bit có rủi ro collision tăng theo số lần dùng một khóa; **phải quản lý hạn mức/lifecycle và concurrency** theo thiết kế được duyệt.
- Cần **giới hạn kích thước, xử lý lỗi Base64, DoS, transaction và ciphertext envelope parsing** ở tầng bao ngoài.
- Trả plaintext dưới dạng **byte[]** thay vì lưu lâu thành String bất biến khi có thể; Java không đảm bảo xóa sạch mọi bản sao trong heap/runtime.
- Không dùng output **sau một lỗi xác thực tag**; audit reason code, không in plaintext/ciphertext/tag/keys.
- KeyRef không được **tự chuyển khóa** sang tenant hoặc purpose khác chỉ vì metadata trong DB yêu cầu.

### 12.1. Dựng AAD từ nguồn tin cậy

Một helper đơn giản có thể xây AAD bằng chuỗi canonical có delimiter an toàn hoặc format length-prefix. Ví dụ ý tưởng:

~~~java
public record CryptoContext(
    String tenantRef, String recordRef, String fieldPath
) {}

public static byte[] aad(CryptoContext ctx) {
    // Minh họa: các ID phải chuẩn hóa và không chứa dấu phân tách.
    // Trong hệ thống thật, có thể dùng binary length-prefix encoding.
    String encoded = "tenant-record-field-v1|" +
        ctx.tenantRef() + "|" +
        ctx.recordRef() + "|" +
        ctx.fieldPath();
    return encoded.getBytes(StandardCharsets.UTF_8);
}
~~~

Đừng để client tự gửi **expected AAD** rồi giải mã theo nó; service dựng từ **tenant đã xác thực, asset record và field path được phép**. Với dữ liệu đã được chuyển record/tenant hợp lệ, thực hiện **decrypt theo ngữ cảnh cũ đã xác minh → re-encrypt theo ngữ cảnh mới**.

## 13. Spring Boot: Service boundary và authorization trước decrypt

Một pattern triển khai:

~~~java
// Minh họa cấu trúc: phụ thuộc domain/KMS/PEP chưa định nghĩa.
public final class ContactReader {
    private final AccessPolicy policy;
    private final EncryptedContactRepository repository;
    private final AuthorizedKeyResolver keys;

    public ContactReader(
            AccessPolicy policy,
            EncryptedContactRepository repository,
            AuthorizedKeyResolver keys) {
        this.policy = policy;
        this.repository = repository;
        this.keys = keys;
    }

    public String readForActiveDelivery(
            AuthenticatedActor actor, String orderRef) throws Exception {
        var resource = repository.requireTrustedOrder(
            actor.tenantRef(), orderRef);

        policy.requireAllowed(
            actor, "read_delivery_contact",
            resource, "active_delivery");

        var envelope = repository.readContactEnvelope(
            actor.tenantRef(), orderRef);

        // KMS/key resolver kiểm tra keyRef, tenant và workload identity.
        var dek = keys.resolveForApprovedDecrypt(
            envelope.keyRef(), actor.tenantRef(), resource);

        byte[] canonicalAad = AadCodec.forField(
            actor.tenantRef(), orderRef, "delivery.recipientPhone");

        byte[] plaintext = FieldAead.decrypt(
            envelope, dek, canonicalAad);

        // Ví dụ return String cho contract; thực tế hạn chế nơi tồn tại
        // plaintext và không ghi ra log, trace hoặc analytics.
        return new String(plaintext, java.nio.charset.StandardCharsets.UTF_8);
    }
}
~~~

Các kiểu **AccessPolicy, AuthenticatedActor, AuthorizedKeyResolver, AadCodec** là interface/domain giả định; mẫu này **không biên dịch độc lập**. Mục tiêu là thể hiện thứ tự: **verify identity → permission/record/purpose → key policy → AEAD tag/AAD → minimal response**.

### 13.1. Chống bypass qua các đường khác

Một controller có policy nhưng **batch worker, GraphQL resolver, BI query, admin console, object download** có thể dùng repository giải mã trực tiếp. Tách API decrypt phía sau **service boundary dùng chung** và scope IAM; kiểm tra mọi consumer, không chỉ web request.

### 13.2. Không coi “decrypt thành công” đồng nghĩa “có quyền”

Nếu một user gọi API giải mã nội bộ và doFinal trả plaintext, điều đó chỉ chứng minh **có key phù hợp**. Authorization là một quyết định khác dựa **actor/action/purpose/resource**. Không thiết kế “ai đưa được ciphertext lên thì được nhận plaintext”.

## 14. Envelope encryption với KMS: Trình tự có kiểm soát

Với mô hình **DEK riêng cho một object**:

~~~text
WRITE
  1. Policy kiểm tra mục đích và scope.
  2. KMS cấp hoặc giúp tạo DEK theo key domain được duyệt.
  3. Ứng dụng dùng DEK để AEAD encrypt object với nonce/AAD.
  4. Ứng dụng nhận wrapped DEK hoặc KMS wrap DEK bằng KEK.
  5. Lưu ciphertext + wrappedDEK + keyRef + format metadata.
  6. Không lưu raw DEK, không log plaintext.

READ
  1. Actor/session/purpose được xác minh.
  2. Chỉ đọc đúng object và envelope hợp lệ.
  3. KMS/IAM kiểm tra workload, keyRef, tenant/key domain.
  4. Unwrap DEK được kiểm soát.
  5. AEAD decrypt với expected AAD, chỉ phát trường được phép.
~~~

### 14.1. Khác biệt giữa KMS wrap và tự giữ DEK

Một số KMS cho phép thao tác trực tiếp trên dữ liệu kích thước giới hạn; với object lớn hơn thường dùng **DEK ở ứng dụng + KEK tại KMS**. Không đưa khóa dữ liệu vào logger, message broker hoặc business event. Key material tồn tại trong process là rủi ro cần quản lý.

### 14.2. Key policy phải theo workload

KMS có thể không biết từng user cuối đang đọc record nào. Do đó quyền gọi KMS của một **service identity** phải kết hợp policy tại service/PEP. Không cấp **Decrypt toàn bộ key ring** cho mọi instance hoặc chức năng chỉ cần thống kê.

### 14.3. Không mã hóa dùng một khóa global vô hạn

Một DEK dùng chung cho mọi record khiến compromise có blast radius lớn và nonce-budget khó theo dõi. Envelope và key domains giúp tách rủi ro, nhưng tăng độ phức tạp; thiết kế theo threat model thay vì mặc định cực đoan per-field cho mọi byte.

## 15. AAD và bảo vệ chống tráo dữ liệu liên tenant

Giả sử hệ thống có một field mã hóa:

~~~text
tenant=A, order=1, phoneCiphertext=C1
tenant=B, order=2, phoneCiphertext=C2
~~~

Nếu app chỉ decrypt theo nonce + key, kẻ có quyền sửa DB có thể thử thay **C1 vào row B**. Nếu cùng key được dùng và không có ràng buộc ngữ cảnh, thao tác có thể trả dữ liệu A ở ngữ cảnh B.

Một thiết kế đúng:

- AAD được tạo từ **tenantRef + recordRef + fieldPath + formatVersion** đã xác minh.
- Khi đọc row B, expected AAD trỏ **B/order2/phone**.
- Tráo ciphertext A sang B khiến tag authentication thất bại, nếu đã mã hóa bằng AAD khác.
- Đồng thời **row-level authorization** ngăn B yêu cầu dữ liệu A qua API.
- Key domain theo tenant khi phù hợp bổ sung bảo vệ.

### 15.1. Khi dữ liệu được chuyển hợp pháp giữa tenant/record

Không copy nguyên ciphertext rồi chỉ thay keyRef hoặc AAD metadata. Migration cần:

1. Authorization và quyết định purpose hợp lệ.
2. Kiểm chứng nguồn/đích và thuộc tính tenant.
3. Giải mã theo expected AAD/key cũ.
4. Mã hóa mới bằng nonce/key và AAD đích phù hợp.
5. Ghi provenance, version, trạng thái bản copy cũ theo lifecycle.
6. Kiểm tra quyền recipient và không log plaintext.

## 16. Khi không thể query plaintext: Search và index

AEAD ngẫu nhiên hóa thường khiến **cùng plaintext tạo ciphertext khác nhau**. Điều này tốt cho bảo mật nhưng khiến truy vấn **WHERE encrypted_phone = ?** không hoạt động như truy vấn plaintext thông thường.

Các lựa chọn:

| Nhu cầu | Hướng tiếp cận | Rủi ro cần đánh giá |
| --- | --- | --- |
| Lấy theo record ID | Index metadata tối thiểu rồi decrypt field được duyệt | ID/quan hệ có thể nhạy cảm |
| Lọc theo category không nhạy cảm | Giữ thuộc tính phân loại/tác vụ đúng mức ở cột riêng | Metadata leakage |
| So khớp chính xác | **Keyed blind index/HMAC** trên giá trị canonical | Lộ equality, frequency, online guessing qua oracle |
| Tìm kiếm full-text trên dữ liệu nhạy cảm | Xem có cần tính năng hoặc có thể giảm nhu cầu | Searchable encryption phức tạp, leakage đáng kể |
| Tổng hợp analytics | Tính kết quả được duyệt trong boundary tin cậy hoặc dùng aggregate | Độ chi tiết nhóm và re-identification |
| Prefix/range query | Cân nhắc thiết kế lại workflow, coarse values | Order/frequency leakage từ các cấu trúc đặc thù |
| Kiểm tra password | Password hash có salt và KDF chuyên dụng | Không dùng reversible encryption như mặc định |

### 16.1. Blind index cơ bản

Blind index có thể dùng **HMAC với khóa riêng**, trên giá trị đã chuẩn hóa theo hợp đồng:

~~~text
normalized = normalizePhone(input)
blindIndex = HMAC(indexKey, tenantRef || fieldPath || normalized)

database:
  phone_ciphertext = AEAD_Encrypt(DEK, normalized, AAD)
  phone_blind_index = blindIndex
~~~

**Không dùng SHA-256 trần** cho số điện thoại hoặc giá trị có không gian nhỏ; rất dễ dò dictionary. HMAC giảm nguy cơ đoán offline khi indexKey được bảo vệ, nhưng **không che equality/frequency** giữa các bản ghi cùng domain, không chặn hoàn toàn guessing qua API lookup và không tự phân quyền query.

### 16.2. Khóa index tách khóa mã hóa

Index HMAC key nên **khác DEK**, có domain và rotation riêng. Khi đổi index key, có thể cần xây lại index bằng dữ liệu được phép giải mã. Không dùng cùng key một cách tùy tiện cho AES-GCM, HMAC, token và password.

### 16.3. Deterministic encryption không phải lựa chọn mặc định

Mã hóa tất định có thể hỗ trợ equality nhưng làm lộ pattern; không tự chọn AES-GCM với **nonce cố định** để có ciphertext giống nhau — đây là lỗi nghiêm trọng. Nếu thật sự cần deterministic/searchable encryption, dùng **cơ chế được thiết kế và review riêng**, nêu rõ leakage/trade-off, không tự chế bằng cách phá nonce uniqueness của AEAD.

## 17. Mã hóa và tokenization/masking

**Tokenization** thay raw value bằng một token tham chiếu tới giá trị gốc trong vault hoặc mapping riêng. **Encryption** biến giá trị thành ciphertext có thể giải bằng key. **Masking** biến đổi đầu ra để recipient thấy ít thông tin hơn.

Ví dụ:

~~~text
Nguồn được duyệt:
  phone (plaintext chỉ tại boundary cần)

Vault / encrypted store:
  phone -> ciphertext (+ encrypted key metadata)

Consumer notification:
  contactRelayRef = CONTACT-DEMO-021

Dashboard support:
  maskedPhone = "***-***-0123"

Shipping assigned:
  rawPhone chỉ nếu không thể dùng relay và đã có quyền
~~~

### 17.1. Dữ liệu dẫn xuất vẫn có thể cá nhân hóa

Ciphertext, token, mã tham chiếu và masked value có thể **liên kết với một chủ thể** qua record ID, mapping, quyền hoặc dữ liệu bổ sung. Không tự gắn nhãn Public chỉ vì không còn thấy số gốc.

### 17.2. Chia sẻ ít dữ liệu hơn trước khi cần giải mã

Nếu một service chỉ cần biết **ageEligible=true** hay **documentVerified=true**, producer có thể thực hiện verification trong ranh giới đáng tin rồi trả trạng thái được kiểm soát, thay vì cho consumer khóa giải mã ảnh giấy tờ. Trạng thái này cũng có thể nhạy cảm và cần policy riêng.

## 18. Mã hóa field có cấu trúc và dữ liệu phi cấu trúc

### 18.1. Field và nested JSON

Một object JSON có thể chứa:

- field text cá nhân;
- free text note chứa dữ liệu nhạy cảm bất ngờ;
- thuộc tính quan hệ/tenant;
- file reference và attachment metadata.

Không giả định **mã hóa vài key đã biết** bảo vệ mọi nội dung. Cần inventory field paths, validation, classification scanner hỗ trợ review và giới hạn free text. Một JSON blob mã hóa toàn bộ tăng bảo mật storage nhưng có thể khiến ứng dụng decrypt thừa để đọc một field.

### 18.2. File PDF, ảnh và OCR

Đường dữ liệu có thể tạo nhiều bản:

~~~text
Raw upload -> thumbnail -> OCR text -> searchable metadata
           -> redacted version -> export PDF
           -> provider cache -> backup
~~~

Mỗi bản có **nhãn, người nhận, quyền decrypt và retention**. Mã hóa raw ảnh không che OCR text được lưu plaintext ở search index hoặc embedding store. Một file PDF có thể chứa **text layer, annotations, metadata và file nhúng**; bản đã che phải được redaction thực, không chỉ mã hóa một lớp hiển thị.

### 18.3. Object lớn và streaming

Với file lớn, không tải toàn bộ vào RAM chỉ để mã hóa nếu thư viện/kiến trúc hỗ trợ xử lý theo chunk. **Không tự áp một nonce/key AES-GCM cho từng chunk** rồi coi toàn file an toàn; cần **chunk-specific nonce, integrity, ordering, length và finalization** theo một format streaming AEAD được thiết kế đúng và thư viện đã thẩm định. Nếu không có format được review, cân nhắc dùng encryption của storage SDK được quản trị tốt.

## 19. API, message broker và sự khác biệt giữa ciphertext và payload cần thiết

Một event producer có thể phát ciphertext thay raw value để giảm rò rỉ ở broker. Tuy nhiên:

- **Mọi consumer nhận ciphertext** vẫn có bản sao metadata và có thể có quyền decrypt không cần thiết.
- Nếu nhiều consumer cùng có khóa, ranh giới bảo mật bị mở rộng.
- KeyRef, recordRef và event metadata có thể lộ quan hệ.
- Replay, DLQ và retention topic vẫn tạo vòng đời dữ liệu.
- Một sự kiện bổ sung field mã hóa có thể làm **contract drift** dù không chứa plaintext.

### 19.1. Chọn event theo recipient, không gửi full encrypted entity

~~~mermaid
flowchart LR
    A[(Đơn hàng và contact đã mã hóa)] --> B[Order Service]
    B --> C[OrderStatusChanged: ref + status]
    B --> D[ShipmentAssigned: scoped contact capability]
    B --> E[DeliverySummary: aggregate]
    C --> F[Notification]
    D --> G[Assigned Shipping]
    E --> H[Analytics]
~~~

Notification không cần ciphertext của địa chỉ. Analytics không cần DEK. Shipping có thể cần token liên hệ hoặc giải mã qua một boundary được duyệt. **Encryption không làm việc chia sẻ dư dữ liệu trở nên tối thiểu**.

### 19.2. Không gửi raw DEK trong event

Một encrypted field envelope có thể cần keyRef/wrappedDEK, nhưng **không phát raw DEK** qua Kafka, queue hoặc webhook. Quyền giải mã của recipient phải kiểm soát độc lập.

## 20. Ranh giới plaintext: RAM, log, APM và lỗi

Application-level encryption bảo vệ sau khi encrypt, nhưng plaintext vẫn tồn tại:

- request body trước khi xử lý;
- bộ nhớ service khi validate/normalize/decrypt;
- error handler hoặc exception message;
- logger, APM, tracing, request replay và debug dump;
- process heap dump và crash report;
- browser response, client-side cache hoặc clipboard;
- file tạm dùng cho export;
- thư viện SDK/provider được gọi sau decrypt;
- screenshot, PDF preview hoặc tool analytics.

### 20.1. Log tối thiểu

Một audit event có thể lưu:

~~~json
{
  "eventType": "sensitive_field.decrypt.allowed",
  "actorRef": "USER-DEMO-031",
  "assetRef": "ORDER-DEMO-021",
  "fieldRef": "delivery.recipientPhone",
  "purposeRef": "active_delivery",
  "policyRef": "contact-access-v4",
  "keyDomainRef": "TENANT-DEMO",
  "outcome": "ALLOW"
}
~~~

**Không ghi plaintext, secret key, wrapped DEK, raw token, nonce/ciphertext toàn bộ hay Authorization header chỉ để debug**. Kể cả các mã tham chiếu có thể liên kết cá nhân; audit cần quyền/retention riêng.

### 20.2. Kiểm soát lỗi xác thực tag

Trả lỗi thống nhất như **ciphertext invalid/unavailable** cho đường người dùng, tránh lộ chi tiết “sai tenant”, “sai key” hay “tag mismatch” giúp dò cơ chế nội bộ. Nội bộ có thể ghi reason code hạn chế, không ghi dữ liệu nhạy cảm. Đồng thời alert khi lỗi tag tăng bất thường, vì có thể là corruption, bug migration hoặc thao tác can thiệp.

### 20.3. Zeroization có giới hạn

Có thể giảm thời gian plaintext/key nằm trong RAM, ưu tiên byte arrays ở boundary thích hợp và clear khi không dùng. Nhưng **Java GC, String bất biến, serialization, JIT, heap dump và SDK** có thể tạo bản sao không thể xóa chắc chắn bằng một lệnh fill. Không tuyên bố đã zeroize mọi byte trong memory nếu runtime không bảo đảm.

## 21. Key rotation: Đổi KEK, DEK và dữ liệu

**Key rotation** là thay khóa để quản trị tuổi khóa, rủi ro lộ hoặc thay đổi chính sách. Phải phân biệt:

| Thay đổi | Làm gì? | Có cần mã hóa lại plaintext? |
| --- | --- | --- |
| **Rotate KEK / rewrap DEK** | Bọc lại DEK dưới KEK/version mới | Không nhất thiết cần nếu DEK vẫn giữ |
| **Rotate DEK / re-encrypt data** | Giải mã bằng DEK cũ, mã hóa bằng DEK mới và nonce mới | Có |
| **Change key domain/tenant** | Chuyển ciphertext qua policy/key domain khác | Thường cần giải mã/mã hóa lại và AAD mới |
| **Change AAD format** | Đổi encoding/context binding | Có thể cần migration có kiểm soát |
| **Disable key for decrypt** | Ngăn dùng khóa ở KMS | Có thể làm dữ liệu cũ không thể đọc |
| **Retire old key version** | Kết thúc khả năng sử dụng khóa cũ | Chỉ khi đã kiểm chứng tất cả ciphertext cần giữ |

### 21.1. Quy trình rotation an toàn

1. Inventory các ciphertext/envelope đang dùng keyRef/version cũ.
2. Xác định đâu là **KEK rewrap** và đâu cần **DEK re-encrypt**.
3. Tạo key version mới, áp policy/IAM và kiểm thử.
4. Với DEK rotation, giải mã theo AAD cũ rồi mã hóa lại với nonce/AAD/DEK mới.
5. Ghi envelope mới bằng **atomic update/version precondition**.
6. Theo dõi record failed, unreadable và backup/DR copies.
7. Rebuild blind indexes nếu index key cũng đổi.
8. Kiểm chứng reads/writes, latency và không trộn metadata cũ/mới.
9. Chỉ retire/revoke key cũ khi retention, backup/restore và migration cho phép.
10. Ghi bằng chứng, không log key hoặc plaintext.

### 21.2. Không coi đổi KEK là chữa DEK bị lộ

Nếu **DEK đã bị lộ**, chỉ rewrap chính DEK ấy dưới KEK mới **không thay đổi khả năng giải ciphertext cũ bằng DEK đã lộ**. Cần đánh giá tái mã hóa với DEK mới, phạm vi ciphertext từng tiếp cận, khóa cũ trong backup/cache và ứng phó sự cố.

### 21.3. Key rotation phải có rollback/restore plan

Không xóa khóa cũ ngay khi bước migration mới chạy được một phần. Phải xác định trạng thái bản nào dùng version cũ, khôi phục sau lỗi và thời điểm retirement được phê duyệt. **Backup ciphertext cũ nhưng thiếu khóa giải mã có thể trở thành backup không phục hồi được**.

## 22. Key compromise response: Khi một khóa bị lộ

Một tình huống lộ khóa cần xử lý cả **quyền, dữ liệu và bản sao**:

- Ngăn actor/service không còn thẩm quyền gọi KMS hoặc truy cập key material.
- Thu hồi/rotate credential và kiểm tra những service keys/instances bị ảnh hưởng.
- Đánh giá **DEK/KEK nào bị lộ**, scope theo tenant/record/version và thời gian.
- Xác định ciphertext đã được đọc/export hay chưa, bao gồm backup, log và provider.
- Nếu cần, **mã hóa lại dữ liệu bằng DEK mới**, không chỉ đổi wrapping.
- Giới hạn quyền decrypt tạm cho tác vụ thiết yếu, có cơ chế review.
- Rà soát nội dung plaintext đã đi qua log, crash dumps, staging và file.
- Theo dõi điều kiện ứng phó sự cố và thông báo phù hợp theo chính sách/khuôn khổ áp dụng.
- Kiểm tra bản sao cũ vẫn còn có thể giải bằng key lộ hay không.
- Ghi nhận rõ phần xử lý đã VERIFIED và phạm vi chưa thể kiểm chứng.

### 22.1. Không hứa bảo mật được khôi phục cho bản ciphertext đã bị sao chép

Re-encryption bảo vệ **bản ciphertext mới**, nhưng **bản ciphertext cũ đã rời hệ thống** có thể vẫn bị giải nếu kẻ tấn công giữ DEK cũ. Tương tự, nếu plaintext đã bị đọc, rotation không xóa ký ức hoặc file đã tải. Cần phân tích tác động và biện pháp ngoài rotation.

## 23. Thu hồi quyền giải mã khác hủy khóa

**Revoke decrypt permission** làm một actor/workload không còn được phép gọi KMS hoặc đường giải mã, trong khi **DEK/KEK vẫn tồn tại** để phục vụ người khác hoặc retention được duyệt.

**Destroy key material** có thể khiến dữ liệu trở nên không thể khôi phục bằng bản khóa còn lại, tùy mô hình. Đây là hành động có thể gây mất dữ liệu và phải được quản trị chặt.

### 23.1. Revoke phải bao trùm nhiều đường

| Đường | Cần kiểm tra |
| --- | --- |
| Application policy | Actor còn read_raw ở record/field không? |
| KMS IAM/grants | Workload còn quyền unwrap/decrypt không? |
| Cached DEK | Instance có plaintext key từ trước không? |
| Session/JWT | Permission cũ còn trong token hoặc cache không? |
| Async worker | Job có revalidate trước decrypt không? |
| Backup/restore | IAM/key policy cũ có sống lại không? |
| Export/client | File plaintext đã tải không tự bị xóa |
| Provider | Bên ngoài có key riêng hoặc đã nhận plaintext không? |

### 23.2. Key deletion là điểm phá hủy, không phải phím tắt cho revoke

Nếu một key dùng chung nhiều record hoặc tenant, xóa nó để thu hồi một user có thể làm mất khả năng giải mã **dữ liệu của những người khác**. Chọn domain khóa hẹp và tách quyền **là tiền đề** để quản trị revoke/crypto-shred chính xác.

## 24. Crypto-shredding và giới hạn của xóa bằng khóa

**Crypto-shredding/cryptographic erasure** là làm dữ liệu mã hóa **không thể giải mã bằng cách loại bỏ khóa cần thiết**, với điều kiện các bản sao khóa và plaintext được kiểm soát phù hợp. Nó có thể hữu ích khi file/backup không hỗ trợ xóa từng phần ngay, nhưng không thể tuyên bố xóa dữ liệu tuyệt đối chỉ vì disable một key trong giao diện KMS.

Điều kiện cần đánh giá:

1. Dữ liệu **thực sự chỉ tồn tại ở dạng ciphertext** trong các kho mục tiêu, không có raw shadow copy.
2. Khóa bị loại bỏ là **khóa duy nhất hoặc những bản đủ dùng để giải mã** đã được kiểm kê.
3. Không còn bản DEK/KEK trong cache, export, key backup, escrow, device hoặc provider cho phạm vi được tuyên bố.
4. Không còn plaintext hợp lệ ở logs, search index, analytics, PDF, cache hoặc consumer khác.
5. Scope của khóa đúng tài sản cần xử lý; không phá dữ liệu khác phải giữ.
6. Không mâu thuẫn với retention exception/preservation hold hoặc nhu cầu restore đã xác minh.
7. Có bằng chứng thực thi và thừa nhận những bản copy chưa quan sát được.

### 24.1. Vì sao hủy một KEK chưa chắc đủ?

Nếu raw DEK từng được lưu ngoài KMS, hoặc đã được unwrap và cache trong RAM/service khác, việc xóa KEK có thể **không ngăn DEK ấy giải ciphertext**. Một DEK bọc dưới nhiều KEK hoặc tồn tại trong backup cũng gây vấn đề tương tự.

### 24.2. Crypto-shredding không xóa file đã nhận

Một đối tác đã tải plaintext PDF, ảnh đã giải mã hoặc CSV không bị xóa bởi việc hủy khóa của nguồn. Cần quy trình **recipient obligations, deletion/retention theo bản sao và xác minh thực tế**.

### 24.3. Backup và immutable media

Một số backup có thể giữ ciphertext trong snapshot bất biến; nếu đảm bảo không còn khóa giải thích hợp và có evidence, crypto-erasure có thể góp phần giảm khả năng đọc, nhưng cách khẳng định “đã xóa” phải dựa **quy định, threat model, phương thức lưu và phạm vi chứng minh**. Không tạo lời hứa pháp lý phổ quát.

## 25. Retention, xóa dữ liệu và backup có mã hóa

Mã hóa không thay đổi nguyên tắc retention: **chỉ giữ dữ liệu cho purpose và khoảng thời gian cần thiết theo policy đã duyệt**. Có thể còn:

- Ciphertext trong database.
- Wrapped DEK hoặc key material tại KMS/keystore.
- Plaintext trong log, export, file tạm.
- Derived data: index, aggregate, OCR, token, thumbnail, embedding.
- Data warehouse và downstream copies.
- Backup, transaction logs và object versions.
- Snapshot staging hoặc CI artifact.
- File đối tác/người dùng đã tải.

### 25.1. Quy trình xóa theo scope

~~~text
1. Xác minh người/asset/tenant/field và quyền yêu cầu.
2. Tính baseline retention + exception/hold có hiệu lực.
3. Xác định các bản sao và nơi có plaintext.
4. Chặn dùng/chia sẻ thừa trong lúc xử lý khi cần.
5. Xóa hoặc giảm dữ liệu tại active stores theo decision.
6. Xử lý ciphertext, key material và indexes đúng scope.
7. Thông báo/đối soát downstream recipients được phép.
8. Ghi kế hoạch backup expiry và restore reconciliation.
9. Verify các đường đọc không phục vụ dữ liệu đã xóa.
10. Báo target VERIFIED, PENDING hoặc ngoại lệ có thẩm quyền.
~~~

### 25.2. Restore có thể hồi sinh dữ liệu hoặc quyền cũ

Backup có thể phục hồi ciphertext và metadata version cũ; key registry khác phiên bản có thể không đọc được, hoặc key cũ được mở lại làm dữ liệu đã xử lý xuất hiện. Khi restore:

- Khôi phục policy/revocation/deletion manifest và key version tin cậy.
- Áp correction/deletion/hold state hiện hành trước phục vụ.
- Rebuild indexes/caches không giữ raw field quá hạn.
- Kiểm tra ciphertext có thể/không thể giải theo retention và quyền.
- Không mở luồng tải/BI/analytics trước đối soát.

**Không giữ key cũ mãi chỉ để phục hồi dữ liệu đã hết mục đích**; nhưng cũng không hủy key làm mất chứng cứ phải được bảo toàn.

## 26. Application encryption trong dữ liệu test và môi trường phi sản xuất

Staging, QA và CI có thể vô tình chứa:

- Khóa production được sao chép vào config.
- Snapshot production cùng ciphertext và grant decrypt còn hiệu lực.
- Raw plaintext sample trong test fixtures, screenshot hoặc CI log.
- File PDF/OCR/ảnh từ khách hàng để tái hiện lỗi.
- Credential cloud của developer có quyền KMS production.
- Bản dump heap của service từng decrypt dữ liệu thật.

### 26.1. Default cho kiểm thử

- Tạo **synthetic data** với nhãn và field paths giống production nhưng giá trị giả.
- Dùng **test keys** và KMS/project/keyring riêng.
- Chặn khả năng test workload dùng production DEK/KEK.
- Không hardcode secret test giống khóa production.
- Kiểm thử encryption/decryption bằng vector/fixture hợp lệ; nonce vẫn theo rule.
- Không nhúng plaintext cá nhân thật vào unit test.
- Giới hạn quyền người xem build artifacts và CI logs.
- Khi dùng ngoại lệ dữ liệu thật, có owner, purpose, minimization, retention và cleanup được duyệt.

### 26.2. Khi migrate dữ liệu

Không dùng staging có quyền rộng để decrypt toàn bộ production rồi re-encrypt nếu không có kế hoạch bảo mật. Một migration worker phải có **identity chuyên trách, scope, quota, giám sát, quyền hết hạn và kế hoạch phục hồi**, không tự giữ DEK hoặc plaintext sau khi job kết thúc.

## 27. Policy-as-code: Mã hóa gắn nhãn và purpose

Ví dụ YAML là **đặc tả học tập**, không phải cấu hình của một KMS/policy engine cụ thể.

~~~yaml
policy_id: application_encryption_data_protection
version: 4
taxonomy_ref: company-data-classification-v2

defaults:
  unknown_label: review_required
  unapproved_new_recipient: deny
  raw_personal_field_in_operational_log: forbidden
  decryption_without_task_purpose: deny
  key_reference_from_untrusted_client: reject

data_profiles:
  - id: DELIVERY_CONTACT
    category: personal.contact
    classification: confidential
    collection_purpose: active_delivery
    encryption:
      boundary: before_database_write
      algorithm_profile: AES_256_GCM_AEAD
      key_domain: per_tenant_or_narrower
      aad_format: tenant_record_field_v1
      nonce_strategy_ref: reviewed_unique_nonce_strategy
      tag_bits: 128
    decrypt_authorization:
      action: read_delivery_contact
      require:
        - trusted_actor_identity
        - tenant_match
        - active_shipment_assignment
        - approved_purpose
      default_projection: masked_or_relay_reference
    retention_ref: approved_delivery_contact_lifecycle

  - id: IDENTITY_DOCUMENT
    category: personal.identity_document
    classification: restricted
    encryption:
      boundary: before_object_storage
      key_domain: per_document_or_scoped_key
      aad_format: tenant_document_version_v1
    decrypt_authorization:
      action: read_case_document
      require:
        - case_assignment
        - case_purpose
        - authorized_document_scope
    retention_ref: approved_document_lifecycle

key_governance:
  keys_not_in_source_or_plain_config: true
  separate_kms_and_database_privileges: true
  audit_decrypt_without_plaintext: true
  rotate_keys_with_versioned_envelopes: true
  review_crypto_shredding_scope: true
  restore_requires_reconciliation: true

verification:
  test_tamper_and_wrong_aad: true
  test_cross_tenant: true
  test_missing_key: true
  test_nonce_lifecycle: true
  test_no_raw_in_log_event_export: true
~~~

### 27.1. Chính sách cần nối tới enforcement

Một file policy chưa tự chặn code gọi decrypt. Cần mapping tới **PDP, PIP, PEP, KMS IAM, API, job, object store và audit**. Những thay đổi nhãn, recipient, schema hoặc key profile phải kích hoạt review và regression test.

## 28. Pseudo orchestration: Encrypt, authorize, decrypt

~~~text
function storeSensitiveField(actorToken, recordRef, field, rawInput):
    actor = authenticateFromTrustedSource(actorToken)
    resource = loadAuthorizedResource(recordRef, actor.tenant)
    policy = resolveApprovedFieldPolicy(resource, field)

    if field not necessary for current task/purpose:
        return DENY_COLLECTION

    authorize(actor, write_field, resource, policy)
    normalized = validateAndMinimize(rawInput, policy)

    keyDomain = trustedKeyDomain(resource, policy)
    dek = keyService.getAuthorizedEncryptionKey(keyDomain)
    nonce = nonceService.nextUniqueNonceForKey(dek)
    aad = canonicalAad(resource.tenant, resource.id, field, policy.aadFormat)

    envelope = AEAD.encrypt(dek, nonce, normalized, aad)
    repository.saveVersionedEnvelope(resource.id, field, envelope)
    auditMetadataOnly(actor, field, policy.version)

function readSensitiveField(actorToken, recordRef, field, purpose):
    actor = authenticateFromTrustedSource(actorToken)
    resource = loadAuthorizedResource(recordRef, actor.tenant)
    policy = resolveApprovedFieldPolicy(resource, field)

    authorize(actor, read_field, resource, purpose, policy)

    if only masked or derived answer needed:
        return produceApprovedMinimalAnswerWithoutRawWhenPossible()

    envelope = repository.readVersionedEnvelope(resource.id, field)
    key = keyService.unwrapAuthorizedKey(
        envelope.keyRef, resource.tenant, policy.keyDomain
    )
    aad = canonicalAad(resource.tenant, resource.id, field, envelope.aadFormat)

    plaintext = AEAD.decryptAndVerifyTag(key, envelope, aad)
    output = minimizeForRecipient(plaintext, actor, purpose, policy)
    auditMetadataOnly(actor, field, policy.version)
    return output

# Không log rawInput/plaintext, không tin client-provided AAD/keyRef,
# không phát plaintext nếu authorization hoặc tag không pass.
~~~

### 28.1. Điểm dễ sai

- **Mã hóa trước khi cấp recordRef:** nếu AAD yêu cầu recordRef ổn định, cần **ID đã được cấp trước encryption** và transaction phù hợp.
- **Nhiều bản ghi dùng một DEK/nonce:** phải bảo đảm nonce lifecycle giữa các instance, retry và restore.
- **Token/cached policy stale:** cần reauthorize ở thời điểm decrypt/download.
- **Không kiểm tra tag:** mất tính toàn vẹn và an toàn plaintext.
- **Lấy AAD từ envelope:** dễ cho phép chuyển ciphertext trái ngữ cảnh.
- **Rò qua lỗi:** exception serializer in nguyên dữ liệu.
- **Thêm search plaintext:** phá mục tiêu bảo vệ cột gốc.
- **Đổi nhãn/purpose:** không tự giải mã theo quyền cũ; migration AAD tách khỏi access policy.
- **Ciphertext lưu lâu:** vẫn phải quản trị retention và bản copy.

## 29. Kiểm thử bảo mật và chất lượng AEAD

| Test case | Kết quả kỳ vọng |
| --- | --- |
| Encrypt–decrypt đúng key/nonce/AAD | Plaintext khôi phục đúng trong scope |
| Sửa một byte ciphertext | Decrypt thất bại khi xác thực tag |
| Sửa một byte authentication tag | Decrypt thất bại |
| Dùng sai key | Decrypt thất bại, không trả raw |
| Dùng sai AAD/recordRef/tenantRef | Decrypt thất bại hoặc authorization deny |
| Chép ciphertext tenant A sang B | Không giải mã ở ngữ cảnh B |
| Trùng nonce với cùng DEK trong test kiểm soát | Mechanism/policy phát hiện hoặc thiết kế không tạo reuse; không dùng làm production pattern |
| Encrypt cùng plaintext hai lần | Với nonce khác, ciphertext khác trong profile random AEAD |
| Envelope algorithm lạ | Reject, không downgrade |
| Envelope malformed/nonce sai độ dài | Reject an toàn, không log bí mật |
| Missing keyRef/DEK | Thất bại có kiểm soát, không fallback plaintext |
| KMS unavailable | Không tự bypass decrypt policy |
| Actor không còn assignment | Không gọi decrypt hoặc không phát raw |
| Role khác có read_status | Không cần giải mã phone |
| JWT claim stale sau revoke | Không mở raw access ngoài policy hiệu lực |
| Copy object sang tenant khác | AAD + auth chống tráo |
| Migration recordRef hợp lệ | Re-encrypt với AAD đích, không copy ciphertext bừa |
| Rotate KEK | DEK có thể unwrap hợp lệ sau rewrap; giữ quy trình rollback |
| Rotate DEK | Envelope/key version mới, không lẫn old/new |
| Old key retired quá sớm | Test phục hồi để phát hiện lỗi trước production |
| Blind index tìm khớp | Chỉ trả records trong tenant/purpose, không oracle mở |
| File PDF/OCR có bản plaintext phụ | Inventory phát hiện và kiểm soát bản sao |
| Event/queue/log/APM lỗi | Không xuất plaintext, key, token hoặc raw file |
| Key cache/heap dump policy | Giới hạn và quản lý memory/key material |
| Backup restore | Đồng bộ policy/keys/deletion, không phục vụ data quá hạn |
| Crypto-shredding workflow | Không tuyên bố hoàn tất nếu còn DEK/plaintext ngoài scope |
| Provider có bản copy | Trạng thái NOTIFIED/ACK/APPLIED/VERIFIED được phân biệt |
| Test environment | Không dùng production keys/PII mặc định |

### 29.1. Given–When–Then

~~~text
Given:
  - field phone của ORDER-A thuộc tenant A
  - field đã mã hóa AEAD với AAD tenant=A, record=ORDER-A
When:
  - ciphertext được chép vào row ORDER-B thuộc tenant B
  - server dựng expected AAD theo tenant=B, record=ORDER-B
Then:
  - decrypt phải thất bại xác thực hoặc bị chặn trước ở policy
  - không trả giá trị phone của A cho B
  - audit ghi reason code, không ghi plaintext

Given:
  - staff được xem order status, không có quyền raw contact
When:
  - staff gọi API status và API raw contact
Then:
  - status được trả từ projection không cần decrypt
  - raw contact bị deny ở PEP/KMS boundary
  - không có raw value trong error và trace

Given:
  - key version cũ có nhiều ciphertext chưa migrate
When:
  - chạy key rotation
Then:
  - từng record được rewrap hoặc re-encrypt đúng loại rotation
  - bản chưa migrate vẫn đọc được theo chính sách hiện hành
  - old key không bị retire trước khi verified đầy đủ
~~~

### 29.2. Không tự tạo “known-answer test” từ dữ liệu cá nhân thật

Dùng fixture giả và các test vectors được kiểm chứng, không đưa raw contact khách hàng vào CI log hoặc tài liệu. Một unit test chỉ kiểm tra ciphertext không bằng plaintext **chưa chứng minh đã dùng AEAD hoặc không lộ dữ liệu ở đường khác**.

## 30. Threat-focused checklist khi review code

- **Classification:** Field/object có label và purpose, key domain phù hợp.
- **Necessity:** Có thật sự cần thu và lưu raw field không?
- **Algorithm:** AEAD từ thư viện được bảo trì, không tự chế AES-CBC/MAC.
- **Key size/type:** Khớp algorithm profile, không gắn nhãn AES-256 sai.
- **Nonce:** Có uniqueness theo key và giới hạn khối lượng; retry/restore không reuse.
- **AAD:** Canonical, versioned, xây từ nguồn tin cậy, không chứa secret.
- **Tag:** Được kiểm tra, không phát plaintext sau failure.
- **Envelope:** Có version/algorithm/keyRef/nonce/ciphertext+tag, parse an toàn.
- **KMS:** Tách quyền DB/KMS, không để mọi workload unwrap mọi key.
- **Key cache:** Scope/TTL và rủi ro memory được đánh giá.
- **AuthZ:** Actor/action/purpose/tenant/record/field được kiểm tra trước decrypt.
- **Field projection:** Không giải mã rồi gửi nguyên object chỉ để client bỏ.
- **Search:** Không sinh plaintext shadow column hoặc SHA-256 trần cho ID dễ đoán.
- **Tokens:** Không log signed URL/access token/secret trong error.
- **Events:** Subscriber chỉ nhận field cần, kể cả ciphertext.
- **Files:** OCR/thumbnail/metadata/search index và attachment copies được kiểm soát.
- **Logs:** Không lưu plaintext, key, raw headers/body ở gateway/APM/trace.
- **Rotation:** Có plan rewrap/re-encrypt, read old versions và verify.
- **Revoke:** Quyền decrypt khác destroy key và khác xóa ciphertext.
- **Deletion:** Có inventory, retention/hold và đánh giá crypto-shredding có giới hạn.
- **Backup:** Chìa khóa cũ/metadata/restored record được đối soát.
- **Nonprod:** Synthetic data và test keys tách production.
- **Recipients:** Đã đánh giá nơi nào sẽ thấy plaintext sau decrypt.
- **Evidence:** Có kiểm thử tamper, wrong AAD/key, cross-tenant, KMS outage, key retirement.
- **SLA:** Có giới hạn thực tế của stale tokens, offline clients và key caches.

## 31. Quan sát và vận hành hệ thống mã hóa

Các chỉ số phải tránh tiết lộ nội dung nhạy cảm.

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| AEAD decryption failures | Lỗi tag, wrong AAD/key, data corruption | Không tiết lộ chi tiết cho client |
| Key unwrap failures | IAM/KMS/key policy hoặc keyRef lỗi | Phân loại theo reason code an toàn |
| Time spent in KMS | Tác động latency decrypt/encrypt | Không lưu key material vào trace |
| Data encrypted coverage | Tài sản nhạy cảm đã mã hóa đúng boundary? | Metadata đầy đủ không thay kiểm thử |
| Nonce budget/usage | Khối lượng encrypt theo key/partition | Cần kế hoạch trước khi vượt giới hạn |
| Number of active key versions | Key đang dùng và chưa được retire | Không tự tối ưu bằng xóa phiên bản cũ |
| Rotation progress | Tỷ lệ ciphertext rewrap/re-encrypt | Kiểm chứng read/restore thực tế |
| Raw plaintext leakage findings | Log/export/search nào vẫn chứa raw? | Scanner có thể sai hoặc thiếu |
| Unauthorized decrypt requests | Enforcement/actor behavior bất thường | Không suy ngay ý định xấu |
| Cross-tenant decrypt denials | Phát hiện sai mapping hoặc truy cập | Review false positives và rủi ro |
| Crypto-shred verification coverage | Những target thực sự không còn key/plaintext? | Giới hạn ở đối tác/bản copy |
| Backup restore failures | Mất key version, AAD mismatch hoặc stale policy | Diễn tập có kiểm soát |
| Key material in nonprod | Rủi ro key production bị sao chép | Ngăn theo IAM và secrets scanner |

**Không đếm số field mã hóa càng nhiều càng tốt** làm mục tiêu. Một hệ thống mã hóa mọi field nhưng giữ quá mức, giải mã rộng, log plaintext hoặc không xóa bản sao chưa đạt minimization.

## 32. Case study: Mã hóa thông tin người nhận cho giao vận

Một nền tảng thương mại có:

~~~text
orders(
  order_ref, tenant_ref, shipment_state,
  recipient_phone, delivery_address,
  recipient_note, status, created_at
)

delivery_documents(
  document_ref, order_ref, object_ref,
  ocr_text_ref, classified_label
)

shipment_assignments(
  shipment_ref, courier_ref, active
)
~~~

Các vấn đề hiện tại:

1. Phone, address và free text note lưu plaintext trong database.
2. DB backup và một SQL reader của team báo cáo có thể thấy các trường raw.
3. Notification Service chỉ cần status nhưng nhận toàn OrderEntity.
4. Shipper được phân công cần contact nhưng sau khi giao xong vẫn xem được raw.
5. Một số PDF đã có mã hóa storage-side nhưng OCR text ở search index là plaintext.
6. API export dùng SELECT * và tạo CSV chứa phone/address.
7. Logging interceptor ghi request body, error handler đôi lúc in DTO.
8. Staging đang dùng bản snapshot production.
9. Một partner tải file qua signed URL và có thể giữ bản trên thiết bị.
10. Hệ thống muốn thực hiện key rotation, xóa dữ liệu hết hạn và phục hồi backup.

### 32.1. Phân loại dữ liệu và thiết kế scope

| Tài sản | Tính cần thiết | Thiết kế bảo vệ |
| --- | --- | --- |
| orderRef/status | Dùng rộng hơn theo quyền nghiệp vụ | Không tự cần mã hóa field; vẫn kiểm soát row/purpose |
| recipientPhone | Chỉ cần khi liên hệ giao hàng | AEAD field, key domain, AAD record/field, relay/masking |
| deliveryAddress | Chỉ cần cho nhiệm vụ được giao | AEAD, decrypt on demand, hạn row/time |
| recipientNote | Free text có thể chứa thông tin nhạy cảm ngoài dự kiến | Giới hạn thu, classification, AEAD và người nhận |
| PDF chứng từ | Có thể nhạy cảm, cần giữ theo lifecycle | Encryption object + ACL, có thể dùng DEK riêng |
| OCR text | Dẫn xuất từ PDF, có thể cùng mức nhạy cảm | Mã hóa/giới hạn index và purpose độc lập |
| Notification event | Chỉ cần orderRef/status/notificationRef | Không gửi phone ciphertext nếu không cần |
| Analytics | Báo cáo count theo vùng | Aggregate, không cấp quyền decrypt raw |
| Support viewer | Có thể cần masked info | Server-side masking/projection, quyền raw riêng |
| Backup | Cần phục hồi | Ciphertext + key/version lifecycle, restore reconciliation |
| Test dataset | Kiểm thử format và dữ liệu giả | Synthetic values, test KMS/key domain |

### 32.2. Thiết kế kiến trúc đích

~~~mermaid
flowchart TD
    A[Checkout: field cần theo workflow] --> B[Service xác minh purpose + actor]
    B --> C[AEAD Encrypt phone/address/note]
    D[KMS: KEK + key policy] --> C
    C --> E[(DB chỉ giữ cipher envelope)]
    E --> F[API status projection]
    F --> G[Notification: chỉ status]
    E --> H[PEP: active shipment assignment]
    H --> I{read_raw được duyệt?}
    I -->|Có| J[Authorized unwrap + AEAD decrypt]
    I -->|Không| K[Không phát raw]
    J --> L[Assigned courier/relay]
    E --> M[Retention + deletion/copy registry]
    M --> N[Backup, log, export, partner review]
~~~

### 32.3. Contract minh họa

Request cho delivery workflow:

~~~json
{
  "orderRef": "ORDER-DEMO-021",
  "recipientContact": "PHONE-DEMO-PLACEHOLDER",
  "deliveryAddress": "ADDRESS-DEMO-PLACEHOLDER"
}
~~~

Storage envelope của một field:

~~~json
{
  "fieldPath": "delivery.recipientPhone",
  "recordRef": "ORDER-DEMO-021",
  "encryptedValue": {
    "formatVersion": 1,
    "algorithm": "AES-256-GCM",
    "keyRef": "TENANT-DEMO/DEK-V7",
    "nonceB64": "BASE64_NONCE_DEMO",
    "ciphertextAndTagB64": "BASE64_CT_TAG_DEMO",
    "aadFormat": "tenant-record-field-v1"
  }
}
~~~

Notification response/event:

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-021",
  "status": "IN_DELIVERY",
  "notificationRef": "NOTIFY-DEMO-021"
}
~~~

**Mã ví dụ không chứa ciphertext hay nonce thực**. Encryption thật phải tạo nonce và tag bằng API crypto, không điền placeholder vào database.

### 32.4. Quy trình nâng cấp

1. Inventory mọi nơi có phone/address/note: DB, views, index, cache, log, events, provider và export.
2. Phân loại trường, xác định purpose và field necessity, giảm input không cần.
3. Chọn **field-level AEAD** cho contact và object encryption cho chứng từ, phù hợp threat model.
4. Thiết lập KMS key domains, IAM, DEK/KEK policy và owner.
5. Thiết kế AAD canonical: tenantRef + orderRef + fieldPath + formatVersion.
6. Chọn envelope schema có version; triển khai write path **encrypt before storage**.
7. Áp field authorization/decrypt on demand cho assigned courier.
8. Giảm event và analytics sang status/aggregate, không phát encrypted full entity.
9. Rà soát plaintext shadows trong DB/index/log/APM/CSV/OCR; xử lý theo lifecycle.
10. Migration dữ liệu cũ có kiểm soát, tránh log plaintext và không để plaintext copy không còn cần.
11. Triển khai key rotation, hạn mức nonce và thử restore bản cũ.
12. Đặt policy retention, revoke và xóa theo source/copy/key scope.
13. Tách key và synthetic fixtures cho staging/CI.
14. Kiểm thử cross-tenant, wrong AAD/tag/key, export, partner, backup.
15. Đo coverage và evidence, ghi rõ giới hạn của ciphertext đã rời hệ thống hoặc file đã tải.

### 32.5. Bài toán nâng cao: Shipper offline

Người giao nhận có thể cần địa chỉ khi không có mạng. Không thể giả định mọi lượt decrypt đều hỏi KMS online. Cần quyết định:

- Chỉ tải **những chuyến đã được phân công**, không tải cả tenant.
- Field tối thiểu: có thể dùng điểm giao và relay thay raw phone.
- Key/payload offline phải có domain, hạn sử dụng, bảo vệ trên thiết bị.
- Dữ liệu đã giải mã có thể nằm trong RAM/cache; mã hóa trên thiết bị không tự ngăn người dùng hợp lệ sao chép.
- Khi mất thiết bị hoặc revoke assignment, remote wipe có thể không thực thi ngay.
- Sau khi online, phải revalidate assignment và cleanup.
- Tình huống liên quan an toàn cần đường fallback được phê duyệt, không mở raw cache vô hạn.

### 32.6. Tiêu chí nghiệm thu

- DB/backup chỉ chứa **ciphertext hợp lệ** cho field được chọn; không còn shadow plaintext ngoài phạm vi đã review.
- Decrypt đòi **actor, purpose, tenant, record, field, key policy** hợp lệ.
- AAD và tag chặn tráo dữ liệu giữa records/tenant trong tests.
- Key không hardcode, không có trong config/source/log; IAM theo workload hẹp.
- Nonce strategy có giới hạn, không reuse khi retry/concurrency/restore.
- Notification và analytics không cần key hoặc phone ciphertext.
- Courier không đọc raw contact chuyến đã kết thúc qua API thông thường.
- PDF và OCR text được kiểm soát cả file gốc, dẫn xuất, metadata.
- Export/log/APM không làm lộ raw contact khi giải mã thất bại hoặc thành công.
- Rotation có evidence rewrap/re-encrypt, không phá dữ liệu cần giữ.
- Retention/xóa và crypto-shredding có điều kiện/bản sao rõ ràng.
- Backup restore không tái phục vụ dữ liệu/permission quá hạn.
- Test dùng dữ liệu giả và key tách production.
- Các giới hạn về file đã tải, partner/offline được mô tả trung thực.

### 32.7. Câu hỏi tự kiểm tra

1. Application-level encryption khác TDE và TLS thế nào?
2. Vì sao mã hóa không cho phép giữ ngày sinh “để dùng sau”?
3. Tại sao AEAD bảo vệ cả confidentiality và integrity?
4. Nonce reuse với AES-GCM gây rủi ro gì?
5. AAD nên chứa những trường gì và vì sao không nên chứa dữ liệu nhạy cảm?
6. Vì sao phải tự dựng expected AAD từ ngữ cảnh tin cậy?
7. KMS có thay authorization từng record ở ứng dụng không?
8. Rewrap KEK khác re-encrypt với DEK mới như thế nào?
9. Nếu DEK đã lộ, chỉ rewrap có đủ chưa?
10. Vì sao masked phone ở UI chưa chắc tránh rò raw?
11. Blind index HMAC có làm hệ thống query hoàn toàn không lộ thông tin không?
12. Vì sao không dùng AES-GCM nonce cố định để hỗ trợ tìm kiếm?
13. Mã hóa PDF gốc có bảo vệ OCR text trong search index không?
14. Khi nào crypto-shredding có thể không đáp ứng yêu cầu xóa?
15. Vì sao hủy key khi backup vẫn cần khôi phục có thể gây mất dữ liệu?
16. Một request decrypt thành công có chứng minh actor được phép không?

## 33. Những lỗi triển khai thường gặp

**Sai lầm 1 — “Bật TDE là đã mã hóa ở tầng ứng dụng.”**  
DB engine vẫn có thể trả plaintext cho SQL reader; application-level encryption tạo ranh giới bổ sung trước DB khi dùng đúng.

**Sai lầm 2 — “Ciphertext được lưu nên có thể thu mọi field.”**  
Minimization và purpose phải được quyết định trước encryption, không sau.

**Sai lầm 3 — “Mã hóa dùng AES-GCM nhưng dùng cùng nonce cho mọi record.”**  
Nonce reuse cùng key có thể gây phá bảo mật nghiêm trọng; không đổi nonce lấy query dễ hơn.

**Sai lầm 4 — “Tag là phần thừa, bỏ cho nhẹ.”**  
Không có xác thực tag thì không còn bảo đảm AEAD như thiết kế.

**Sai lầm 5 — “AAD là nơi cất metadata bí mật.”**  
AAD không được mã hóa; dùng dữ liệu ngữ cảnh ổn định không nhạy cảm quá mức.

**Sai lầm 6 — “Bất cứ keyRef nào trong DB đều có thể dùng decrypt.”**  
KeyRef từ storage không tự được tin; phải kiểm tra domain/tenant và policy.

**Sai lầm 7 — “Service có quyền KMS thì ai gọi cũng được giải mã.”**  
Phải có PEP ở actor, action, purpose, row/field và key access.

**Sai lầm 8 — “Token/masked value chắc chắn vô danh.”**  
Dữ liệu dẫn xuất có thể liên kết với cá nhân; cần classification và retention.

**Sai lầm 9 — “Dùng SHA-256(phone) làm index chắc an toàn.”**  
Giá trị có entropy thấp dễ bị dò; keyed index vẫn rò equality và cần review.

**Sai lầm 10 — “Key rotation luôn chỉ cần thay KEK.”**  
Nếu DEK bị lộ hoặc policy đòi đổi DEK, phải đánh giá re-encrypt data.

**Sai lầm 11 — “Revoke key là đã xóa mọi dữ liệu.”**  
Có thể còn DEK, plaintext, backup, file đã tải và provider copies.

**Sai lầm 12 — “Mã hóa field gốc đủ, OCR/thumbnail không cần quản lý.”**  
Bản dẫn xuất có thể chứa cùng thông tin nhạy cảm.

**Sai lầm 13 — “Java String đã được giải mã xong rồi tự bị xóa khỏi RAM.”**  
Runtime có thể giữ nhiều bản sao, cần giảm lifetime và bảo vệ process/heap dumps.

**Sai lầm 14 — “Chỉ test decrypt đúng plaintext là đủ.”**  
Phải kiểm tra tamper, wrong AAD, wrong key, cross-tenant, schema/key rotation, logging, restore và quyền truy cập.

## 34. Checklist triển khai Application-level encryption

Trước khi chấp thuận thiết kế hoặc đưa lên production:

- **Purpose:** Mỗi field mã hóa có nhu cầu và purpose cụ thể.
- **Scope:** Asset/tenant/record/field, version và người nhận được xác định.
- **Classification:** Category, nhãn, lineage, nguồn xác nhận và conflict đã review.
- **Threat model:** Hiểu rõ đối thủ và ranh giới plaintext còn tồn tại.
- **Layering:** TLS/TDE/storage encryption được xem là các lớp, không bị nhầm với app AEAD.
- **Algorithm:** Dùng AEAD từ thư viện đúng, không tự tạo cipher/MAC.
- **Key:** DEK/KEK đúng domain, không hardcode, KMS/IAM tách khỏi DB.
- **Nonce:** Uniqueness per key, kiểm soát concurrency, retry và restore.
- **Tag:** Độ dài theo profile, verify trước khi tin plaintext.
- **AAD:** Expected context từ server, canonical và có version.
- **Envelope:** Algorithm/keyRef/nonce/ciphertext-tag đầy đủ; parse an toàn.
- **Authorization:** Actor/action/purpose/tenant/row/field trước decrypt.
- **Minimal output:** Trả status/relay/masked/aggregate khi đủ; không decrypt thừa.
- **Query:** Không lưu plaintext shadow; blind indexes có leakage review.
- **Files:** PDF/OCR/thumbnail/search/backup được phân loại và quản trị.
- **Events:** Không phát raw DEK hoặc ciphertext của field mà recipient không cần.
- **Logs:** Gateway, app, APM, audit không ghi plaintext, key hoặc token.
- **Key cache:** Có thời gian tồn tại và phạm vi phù hợp.
- **Rotation:** Kế hoạch rewrap/re-encrypt, versioning và rollback/restore.
- **Compromise:** Có thủ tục xử lý lộ khóa và ciphertext cũ đã bị sao chép.
- **Revoke:** Phân biệt ngừng quyền decrypt với destroy key.
- **Retention:** Xóa theo asset/copy/purpose, kiểm tra hold và exceptions.
- **Crypto-shred:** Không tuyên bố tuyệt đối khi chưa xử lý key/plaintext copies.
- **Nonproduction:** Key/test data tách production.
- **Availability:** Khi KMS lỗi, không tự bypass mã hóa hoặc quyền.
- **Monitoring:** Có metric lỗi AEAD/key, coverage, nonce budgets và rotation.
- **Tests:** Tamper, AAD mismatch, key wrong, tenant isolation, job/export/log và restore.
- **Evidence:** Ghi kết quả được chứng minh và những phần còn PENDING.

## 35. Tổng kết

**Application-level encryption** giúp bảo vệ trường và tài liệu **trước khi lưu hoặc đi qua các ranh giới mà ứng dụng không muốn để lộ plaintext**. Cách thiết kế đáng tin cậy bắt đầu bằng **phân loại dữ liệu và nhu cầu**, sau đó chọn **AEAD, nonce không tái sử dụng theo khóa, AAD ràng buộc ngữ cảnh, envelope có version, KMS/DEK/KEK và quyền decrypt theo actor/purpose/tenant/field**. Nó phải đi cùng kiểm soát dữ liệu tại **UI/API, event, search, log, export, PDF/OCR, cache, backup, test và bên nhận**.

Chuỗi thực hành là **xác định purpose và threat model → giảm dữ liệu thu/chia sẻ → chọn ranh giới và đơn vị mã hóa → cấp và bảo vệ khóa → AEAD encrypt với nonce/AAD đúng → lưu ciphertext envelope → authorize trước decrypt → trả output tối thiểu → rotation/revoke/retention/xóa theo bản sao → kiểm thử và audit trung thực**.

Mã hóa tốt **không cho phép giữ dữ liệu quá mục đích, không bảo vệ plaintext đã xuất hiện ở điểm khác và không thay thế trách nhiệm quản lý bản sao**. Một hệ thống đạt yêu cầu khi chỉ đúng chủ thể, đúng nhiệm vụ và đúng thời điểm mới có thể giải mã phần dữ liệu cần thiết; khóa, metadata và ciphertext có vòng đời được quản trị; và các giới hạn của bảo vệ được kiểm chứng, không phóng đại.

