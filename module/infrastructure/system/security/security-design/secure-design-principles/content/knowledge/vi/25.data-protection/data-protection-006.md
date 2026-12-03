# Key separation và key rotation

> **Chương:** Data protection  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Trọng tâm:** Phân tách khóa theo **mục đích, môi trường, tenant, mức độ tin cậy và quyền sử dụng**; thiết kế **vòng đời xoay, thu hồi, vô hiệu hóa, tái bọc và tái mã hóa khóa** cho hệ thống có dữ liệu nhạy cảm. Bài học vận dụng **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **fail secure**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và review quyết định kiến trúc trước triển khai.

## 1. Tình huống mở đầu: một khóa bảo vệ quá nhiều thứ

Một nền tảng SaaS quản lý tài liệu cho ba tenant A, B và C. Ở phiên bản ban đầu, đội phát triển tạo một biến môi trường:

```text
MASTER_SECRET=<một-bí-mật-dài>
```

Rồi tái sử dụng trực tiếp bí mật này để:

- Mã hóa tài liệu của mọi tenant.
- Tạo HMAC cho webhook.
- Ký token phiên nội bộ.
- Mã hóa file backup và dữ liệu export.
- Phát sinh mã xác minh dùng trong tác vụ hỗ trợ.

Khi một export worker bị lộ biến môi trường, người vận hành muốn “đổi `MASTER_SECRET` ngay”. Nhưng đổi một biến gây ba tác động đối nghịch: dữ liệu cũ không giải mã được, webhook/token cũ mất hiệu lực không có kế hoạch và việc giải mã backup trở nên không chắc chắn. Nếu tiếp tục giữ khóa cũ để tương thích, phạm vi rủi ro của khóa đã lộ vẫn rất rộng.

**Sai lầm kiến trúc không chỉ là khóa bị lộ**: hệ thống đã không tách **key purpose**, **key ownership**, **khả năng decrypt/verify**, **phạm vi tenant** và **vòng đời mỗi loại khóa**. Một sự cố ở worker xuất báo cáo không nên mặc nhiên khiến attacker có thể ký token xác thực hay giải mã mọi backup của toàn platform.

**Hai nguyên tắc phối hợp:**

1. **Key separation:** Không tái sử dụng cùng một material bí mật tùy tiện giữa những mục đích, tài sản, tenant hoặc trust domain có quyền khác nhau; chia phạm vi sử dụng và quản trị để giảm blast radius.
2. **Key rotation:** Thay key material/phiên bản đang sử dụng theo một quy trình được kiểm soát, **duy trì khả năng đọc hoặc xác minh dữ liệu hợp lệ cần giữ** và có cách loại bỏ quyền dùng khóa cũ theo chính sách.

Một key alias mới hoặc tên biến môi trường mới **không đồng nghĩa đã thay key material**. Một khóa mới **không đồng nghĩa dữ liệu cũ đã được mã hóa lại**. Một key bị disabled **không xóa plaintext hoặc bản sao dữ liệu đã bị lộ**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt symmetric encryption key, AEAD key, HMAC key, signing private key, verification public key, data-encryption key (DEK), key-encryption key (KEK), root/master key và key reference.
2. Thiết kế phân tách khóa theo mục đích, tenant/cell, môi trường, vùng địa lý, workload và quyền KMS.
3. Hiểu *envelope encryption*, cách bọc/giải bọc DEK và phân biệt **rewrap**, **reencrypt dữ liệu** và **rotation của key để ký**.
4. Xây dựng vòng đời `issue → active → decrypt/verify-only → retire → disable → destroy` phù hợp loại khóa và dữ liệu.
5. Phân tích rủi ro của nonce/IV, AAD/encryption context, key ID, phiên bản metadata và cache khóa.
6. Lập kế hoạch rotation theo lịch và phản ứng khi nghi khóa bị lộ, bao gồm backup, hàng đợi, DR, token và hệ thống nhiều vùng.
7. Đánh giá least privilege, separation of duties, access control, HSM/KMS, audit và kiểm thử tránh mất dữ liệu hoặc fail-open.

## 2. Từ điển: “key” là nhiều vật có nhiệm vụ khác nhau

| Khái niệm | Chức năng | Bằng chứng/đầu ra | Không được đánh đồng |
|---|---|---|---|
| **Encryption key** | Bảo vệ bí mật nội dung theo thuật toán phù hợp | Ciphertext, thường kèm nonce/tag | Khóa ký hoặc HMAC |
| **AEAD key** | Mã hóa đồng thời bảo vệ toàn vẹn theo authenticated encryption | Ciphertext + tag, thường có nonce/AAD | Khả năng ngăn truy cập trái quyền sau decrypt |
| **DEK – Data Encryption Key** | Mã hóa dữ liệu nghiệp vụ hoặc một nhóm dữ liệu | Ciphertext tài liệu/report | KEK/root key |
| **KEK – Key Encryption Key** | Bảo vệ/wrap một DEK hoặc key khác | Encrypted/wrapped DEK | Bản thân dữ liệu được mã hóa bởi DEK |
| **Root/master key** | Gốc của cấu trúc quản trị/derivation, tùy thiết kế | Khả năng quản trị hoặc cấp key bên dưới | Một secret dùng trực tiếp cho mọi nghiệp vụ |
| **HMAC key** | Sinh/kiểm tra MAC của thông điệp | Authentication tag/MAC | Encryption key hoặc password verifier |
| **Signing private key** | Ký số dữ liệu/token/artifact | Digital signature | Khóa giải mã tài liệu |
| **Verification public key** | Xác minh chữ ký | Kết quả xác minh | Bí mật cấp quyền ký |
| **Key reference/ID** | Xác định key và phiên bản trong namespace tin cậy | ID/version ở metadata/KMS | Key material hay bằng chứng có quyền decrypt |
| **Key alias** | Tên logic trỏ đến key/key version theo sản phẩm | `reports-active` | Bằng chứng material đã được rotate |
| **Nonce/IV** | Giá trị đầu vào cho chế độ mã hóa có yêu cầu riêng | Được lưu cùng ciphertext khi phù hợp | Secret/key thứ hai có thể dùng tùy ý |
| **AAD** | Dữ liệu liên kết được xác thực nhưng không nhất thiết mã hóa | Binding tenant/resource/purpose | Metadata client tự khai đã đáng tin |
| **KMS/HSM** | Hệ thống quản lý khóa và thao tác mật mã có policy | Key operations, audit và lifecycle | AuthZ nghiệp vụ đầy đủ cho mọi object |

### 2.1. Key material, identity và authorization

```text
Key identity:      kms://region/service/tenant-A/documents/v7
Key material:      bytes bí mật do hệ thống quản lý khóa giữ
Allowed usage:     Encrypt/Decrypt/Wrap/Unwrap theo policy
Authorized actor:  document-api-prod hoặc export-worker scoped
Lifecycle:         ACTIVE / DECRYPT_ONLY / DISABLED / DESTROYED
```

Không phải mọi KMS có trạng thái hoặc tên thao tác như ví dụ; đây là mô hình logic. Key ID có thể xuất hiện trong metadata, nhưng ID **không chứng minh caller có quyền dùng key**. Key material không nên xuất hiện trong log, source, URL, event hoặc API response.

### 2.2. Một secret không thành key đúng chỉ vì đủ dài

Sử dụng key sinh bằng nguồn ngẫu nhiên mật mã đủ entropy và thuật toán/mode được thư viện tin cậy hỗ trợ. Password do con người đặt không nên dùng trực tiếp như AES key; nếu cần mã hóa từ password, phải dùng KDF dành cho mật khẩu với tham số và threat model phù hợp.

Tương tự, `SHA256(password)` không tự là phương pháp quản lý key/password an toàn. **Phân tách khóa là quyết định kiến trúc**, không phải đổi tên biến hoặc hash một secret chung tùy tiện.

## 3. Vì sao key separation quan trọng với security design?

Một attacker không cần phá thuật toán nếu lấy được key hoặc khiến service có quyền gọi KMS giải mã hộ. Phạm vi tác động phụ thuộc **key làm được gì và nằm ở đâu**.

| Sự cố | Nếu dùng một shared master secret | Nếu tách key và quyền đúng |
|---|---|---|
| Export worker bị RCE | Lấy key toàn platform và dùng nhiều mục đích | Worker chỉ có quyền decrypt phạm vi job/cell; không ký auth token |
| Webhook HMAC key bị lộ | Kéo theo decrypt document/giả token nếu tái dùng | Giới hạn thông điệp và đối tác liên quan; vẫn cần rotate |
| Tenant A bị offboard | Không thể quản lý lifecycle A độc lập | Key/grants scope A giúp thu hồi và retention có kiểm soát |
| Backup restore bị đọc | Lộ dữ liệu online và quyền ký nếu dùng chung | Backup key/quyền restore riêng; vẫn cần AuthZ tại điểm sử dụng |
| Token signing key lộ | Giả token và decrypt dữ liệu nếu chung secret | Ảnh hưởng ký trong scope; có quy trình thay signer |
| Rotation định kỳ | Một lần đổi làm gián đoạn mọi luồng | Lịch theo purpose, dataset, SLA và thời gian retention |
| Audit/DR recovery | Không có owner cho khóa cũ và bản sao | Key catalog/version, backup và thủ tục khôi phục |

### 3.1. Separation of duties trên key management

**Tách material** không đủ nếu một runtime role có thể:

- Unwrap mọi DEK.
- Tạo/disable/delete bất kỳ KMS key.
- Sửa key policy để cấp decrypt cho chính mình.
- Thay key alias trỏ sang tenant khác.
- Đọc tất cả ciphertext và sử dụng mọi wrapping authority.

Cần tách **key administration** khỏi **key usage**, production khỏi staging, bảo vệ quyền cấp phát/thu hồi và kiểm soát audit. Một operator cần thay cấu hình không mặc nhiên được xem plaintext khách hàng.

### 3.2. Không phân tách vô hạn

Một key cho **mỗi byte/request** có thể làm chi phí KMS, vận hành và recovery tăng mạnh. Phạm vi hợp lý có thể dựa trên **purpose × tenant/cell × classification × environment** và DEK theo object/lô. Chọn granularity dựa vào blast radius, khả năng revoke, hiệu năng, retention và key catalog.

## 4. Mô hình đe dọa: ai đọc dữ liệu, ai sử dụng khóa?

Một Document SaaS lưu file, báo cáo và webhook:

```text
User -> API -> Object Storage (ciphertext + metadata)
         |
         +-> KMS/Key Service
         |
         +-> Queue -> Export Worker -> Result Storage
         |
         +-> Audit/Analytics

CI/CD, SRE, Support -> IAM/KMS/Policy Control Plane
```

**Tài sản:** Ciphertext, DEK plaintext trong bộ nhớ, wrapped DEK, KEK/secret, key ID/version/AAD, quyền KMS `Decrypt/Sign`, key policies, logs và các bản backup.

| Đối thủ hoặc lỗi | Khả năng ban đầu | Rủi ro | Bất biến cần giữ |
|---|---|---|---|
| User A đổi resource ID | Có token của A, gọi API | Decrypt object B | AuthZ theo resource + binding/least privilege |
| Worker bị RCE | Có credential process và memory | Unwrap mọi tenant, ký token giả | Workload role scoped, isolation và purpose separation |
| Người có storage snapshot | Đọc ciphertext, wrapped DEK | Khôi phục plaintext nếu key lộ | AEAD, key secrecy và kiểm soát KMS |
| IAM admin lạm quyền | Thay key policy/grant | Tự cấp khả năng giải mã | SoD, review, audit, quyền admin có hạn |
| Attacker sửa metadata | Đổi tenant/key ID/AAD/ciphertext | Tráo tài liệu hoặc cross-decrypt | AEAD và trusted metadata/authorization |
| Rotation bị lỗi | Thay version/config | Mất khả năng đọc dữ liệu cũ | Catalog, phased rollout, recovery tests |
| Backup bị lộ | Có ciphertext và wrapped key cũ | Giải mã nếu key bị compromise | Backup scope, lifecycle, incident response |
| Token issuer bị xâm nhập | Phát credential quyền cao | Mạo danh để gọi KMS | Trust boundary, IAM, audit và thu hồi |

**Điểm quan trọng:** KMS có thể giữ key material an toàn, nhưng một **process hợp lệ có quyền `Decrypt`** vẫn có thể bị lợi dụng làm *decryption oracle* nếu object authorization hoặc điều kiện gọi KMS sai. Phải giới hạn **ai dùng key, với dữ liệu/context nào, cho nhiệm vụ nào và nơi nào có plaintext**.

## 5. Phân tách theo mục đích sử dụng

| Purpose | Key/cơ chế | Principal dùng | Không nên chia sẻ với |
|---|---|---|---|
| `document.data.encrypt` | DEK/AEAD | Document encryption layer | JWT signer/webhook handler |
| `document.dek.wrap` | KEK/KMS | Document service được cấp quyền | Public consumer hoặc service ngoài scope |
| `report.export.encrypt` | DEK/result key phù hợp | Export worker/output service | Admin session token signer |
| `backup.archive.encrypt` | Backup/DR key theo policy | Backup/restore service có kiểm soát | Mọi application user-facing |
| `token.sign` | Private signing key | Auth/token issuer | Report worker/tenant API |
| `token.verify` | Public verification key | Resource server đúng issuer/audience | Quyền gọi `Sign` |
| `webhook.mac.partner-X` | HMAC key theo partner/purpose | Sender/verifier tương ứng | Tenant khác hoặc KMS data decrypt |
| `audit.integrity` | MAC/signing key nếu dùng | Audit producer/sink được cấp | Runtime có quyền sửa log |
| `service.transport` | TLS/mTLS private key | Workload/agent được cấp | Document encryption hoặc JWT signing |

### 5.1. Sign không phải encrypt

Chữ ký số xác minh nguồn/toàn vẹn theo mô hình khóa; JWT ký thông thường không được giữ bí mật chỉ vì có chữ ký. Không đặt PII nhạy cảm vào token nếu không cần và không dùng signing private key làm encryption key chỉ vì cùng là mật mã.

### 5.2. HMAC không thay password hashing

HMAC dùng secret để xác thực thông điệp; password verifier cần KDF dành cho mật khẩu, salt và tham số phù hợp. Tránh dùng cùng secret cho webhook HMAC, password verifier và encryption.

### 5.3. Purpose được bảo vệ bởi policy, không chỉ tên

```text
KeyRecord:
  key_id: kms://prod/cell-1/tenant-A/document-wrap/v7
  purpose: document.dek.wrap
  tenant_scope: tenant-A
  environment: production
  allowed_operations: GenerateDataKey / Decrypt / ReEncrypt
  status: ACTIVE
  owner: platform-key-management
```

Đây là ví dụ logic, không phải cú pháp KMS tiêu chuẩn. Key ID có chữ `tenant-A` **không tự hạn quyền** nếu runtime role vẫn được gọi mọi key. Hợp đồng quyền phải được KMS/IAM hoặc một service PEP đáng tin thực thi.

## 6. Phân tách theo tenant, environment và trust domain

- **Per environment:** Production/staging tách material và policy.
- **Per purpose:** Data encryption, backup, token signing, webhook MAC tách riêng.
- **Per tenant/cell:** Sự cố A không tự mở quyền decrypt B nếu key mapping/IAM đúng.
- **Per dataset/classification:** Hồ sơ nhạy cảm có key hoặc policy hẹp hơn.
- **Per object/DEK:** Một đối tượng/lô dữ liệu có DEK riêng dưới KEK scoped.
- **Per workload:** Runtime chỉ được dùng key cần thiết, không có quyền key administrator.

| Phương án | Lợi ích | Chi phí/đánh đổi |
|---|---|---|
| Một KEK toàn platform | Ít key và policy | Blast radius lớn, khó cô lập tenant/rotation |
| KEK theo purpose/environment | Giảm tái sử dụng sai mục đích | Tenant vẫn chia sẻ domain key |
| KEK theo cell | Blast radius và key count cân bằng | Quản trị mapping/migration |
| KEK theo tenant | Quản trị vòng đời/thu hồi per tenant rõ | Quota, chi phí, IAM complexity |
| KEK riêng cho dataset đặc biệt | Tách dữ liệu có classification cao | Key catalog và recovery phức tạp |
| DEK theo object dưới KEK | Giới hạn lộ DEK, hỗ trợ envelope encryption | Wrapped-key metadata, cache, migration |

Không có đáp án “per-tenant KEK luôn tốt nhất”. Khi cần cô lập mật mã theo tenant, phải chứng minh **material, quyền sử dụng và control-plane scope** đều được phân tách. Một key riêng nhưng cùng runtime role có quyền decrypt mọi tenant có thể không giới hạn được sự cố process như mong muốn.

### 6.1. Production và staging

QA worker không được gọi KMS production. Copy ciphertext production sang staging không đồng nghĩa staging được cấp quyền giải mã; nếu cần dữ liệu thử, dùng quy trình mask/sanitize hoặc chuyển đổi có thẩm quyền theo policy.

### 6.2. Tenant ID trong ciphertext metadata không là authorization

Nếu client tự thay `tenantId=B` và service dùng nó để chọn KEK B, service có thể thành *confused deputy*. Key selection phải dựa vào **tenant/resource metadata đáng tin** và policy cho principal/action, không chỉ prefix object key do caller cung cấp.

## 7. Dẫn xuất khóa và domain separation bằng KDF

Một hệ thống có thể cần nhiều key **phân biệt mục đích** từ một secret gốc được bảo vệ. Khi đó có thể dùng *Key Derivation Function (KDF)* đã được chuẩn hóa, chẳng hạn HKDF trong điều kiện sử dụng phù hợp, với nhãn ngữ cảnh không mơ hồ.

```text
Root secret (được giữ ở vùng có quyền hạn chế)
    |
    +-- HKDF(info = "app-X / documents / tenant-A / v1")
    |       -> K_doc_A
    |
    +-- HKDF(info = "app-X / webhook-MAC / partner-B / v1")
            -> K_webhook_B
```

Đây là **tách miền sử dụng dưới một nguồn bí mật chung**, không phải cô lập hoàn toàn khi root bị lộ. Root compromise có thể ảnh hưởng mọi khóa dẫn xuất; phân tách IAM/KMS/HSM và giới hạn quyền truy cập root vẫn quan trọng.

### 7.1. Điều kiện thiết kế đúng

- Dùng **KDF được chuẩn hóa** và thư viện mật mã được duy trì, không tự tạo công thức hash nối chuỗi.
- Root secret phải có entropy và mức bảo vệ phù hợp; HKDF không thay thế KDF chống đoán mật khẩu.
- Nhãn `info` phải biểu diễn rõ application, purpose, tenant/cell, phiên bản và role; mã hóa các thành phần bằng encoding/canonicalization không mơ hồ.
- Hiểu vai trò **salt** và **info** theo giao thức KDF; không gán “salt là secret thứ hai” nếu không có thiết kế đó.
- Không expose root cho một workload chỉ cần khóa con; ưu tiên KMS/HSM hoặc cơ chế cấp khả năng dẫn xuất có scope.
- Định nghĩa vòng đời cho khóa con và cho root; nếu root rotation, cần biết dữ liệu phiên bản cũ phụ thuộc root nào.

### 7.2. Anti-pattern dẫn xuất tự chế

```text
// Không coi hai công thức sau là thiết kế key separation đáng tin:
keyA = SHA256(password)
keyB = SHA256(rootSecret + callerSuppliedTenantId)
```

Hash password bằng một hàm nhanh không đáp ứng mục đích password hashing; `callerSuppliedTenantId` không được biến thành nguồn có thẩm quyền quyết định key. Vấn đề không chỉ là đầu ra có đủ byte, mà còn là **nguồn, miền sử dụng, khả năng đoán, version và quyền cấp phát key**.

### 7.3. Chọn độc lập key hay key dẫn xuất?

| Cách tạo key | Có ích khi | Điểm cần review |
|---|---|---|
| Sinh key độc lập từ CSPRNG | Muốn vòng đời/cô lập từng key rõ | Lưu trữ, backup và quản trị từng key |
| KMS tạo DEK ngẫu nhiên, wrap bằng KEK | Dữ liệu lớn, nhiều object, cần envelope encryption | Plaintext DEK, encrypted DEK, KMS permissions |
| HKDF từ root có bảo vệ | Protocol đã định nghĩa domain separation theo mục đích | Root compromise, context collisions, kiểm soát derivation |
| Password-based KDF | Buộc tạo key từ bí mật entropy thấp do con người nhớ | Độ mạnh password, tham số, salt, recovery |

Một giải pháp dùng KMS sinh DEK rồi mã hóa theo AEAD thường giảm nguy cơ đưa root key vào application memory. Không cần dùng HKDF chỉ để tạo “nhiều key đẹp” nếu nhà cung cấp đã hỗ trợ quản trị các key độc lập phù hợp.

## 8. Envelope encryption: tách data encryption khỏi key wrapping

Với một file lớn, gọi KMS để mã hóa trực tiếp toàn bộ file không nhất thiết phù hợp giới hạn API/hiệu năng. **Envelope encryption** thường dùng:

1. Sinh **DEK ngẫu nhiên** để mã hóa dữ liệu bằng thuật toán AEAD phù hợp.
2. Dùng **KEK** được quản lý tại KMS/HSM để wrap/encrypt DEK.
3. Lưu **ciphertext dữ liệu**, **wrapped DEK**, **key reference/version** và các metadata cần thiết.
4. Khi đọc, xác thực principal/action/resource rồi chỉ khi được phép mới unwrap DEK, giải mã và kiểm tra authentication tag.

```mermaid
flowchart TD
    IN["Document plaintext"] --> AEAD["AEAD Encrypt với DEK"]
    KMS["KMS/HSM KEK tenant/purpose scoped"] -->|"Generate/wrap DEK"| WRAP["Wrapped DEK"]
    KMS -->|"Cấp plaintext DEK theo API được phép"| AEAD
    AEAD --> C["Encrypted document + nonce + tag"]
    C --> STORE[("Object Storage: ciphertext")]
    WRAP --> STORE
    META["Key ID/version + trusted AAD schema"] --> STORE
    READ["Authorized read request"] --> PEP["PEP theo principal/action/resource"]
    PEP -->|"ALLOW"| UNWRAP["KMS unwrap với đúng key/context"]
    STORE --> UNWRAP
    UNWRAP --> DECRYPT["AEAD decrypt + verify tag"]
    STORE --> DECRYPT
    DECRYPT --> OUT["Scoped plaintext response"]
```

Sơ đồ mô tả logic; một API `GenerateDataKey` có thể trả cả plaintext và wrapped DEK trong bộ nhớ ứng dụng theo quyền được cấp, trong khi một HSM/crypto service khác có thể không bao giờ trả DEK. **Ranh giới nơi DEK plaintext được phép tồn tại phải được threat model xác định**.

### 8.1. Cấu trúc bản ghi gợi ý

```json
{
  "format_version": 2,
  "object_id": "doc-A-17",
  "tenant_id": "tenant-A",
  "purpose": "document.content",
  "algorithm": "AES-256-GCM",
  "kek_ref": "tenant-A/document-kek/v7",
  "wrapped_dek": "<binary-encoded-data>",
  "nonce": "<binary-encoded-data>",
  "ciphertext": "<binary-encoded-data>",
  "tag": "<binary-encoded-data>",
  "aad_schema_version": 1
}
```

Đây là dữ liệu **minh họa schema**, không phải format mật mã đầy đủ hoặc interoperable. Không chấp nhận `algorithm`, `kek_ref` hay `tenant_id` từ object do attacker tự tạo mà không kiểm tra provenance, allowlist và policy. Việc đưa các metadata vào AAD/tính toàn vẹn phải nhất quán với format và luồng giải mã.

### 8.2. Quyền bọc/giải bọc không giống quyền đọc tất cả

Một service được phép `GenerateDataKey/Wrap` để tạo object mới không nhất thiết cần `Unwrap/Decrypt` mọi object. Tùy sản phẩm, có thể tách role:

- `document-writer`: tạo bản mã hoặc key mới trong phạm vi tenant/cell.
- `document-reader`: chỉ unwrap khi đã được API PEP xác nhận quyền trên object.
- `rotation-worker`: có quyền rewrap theo một danh sách object và phiên bản được phê duyệt.
- `backup-restorer`: chỉ dùng key backup dưới quy trình khôi phục có kiểm soát.
- `key-admin`: quản trị policy/rotation nhưng không tự có quyền xem plaintext.

**Tách chức năng logic không tự tạo ranh giới chắc chắn** khi mọi role dùng chung một principal/KMS credential quyền rộng. Phải kiểm tra effective IAM/key policy và nơi application giữ quyền gọi `Decrypt`.

### 8.3. Wrapped DEK không phải secret plaintext nhưng vẫn cần bảo vệ integrity

Wrapped DEK có thể được lưu cạnh ciphertext theo thiết kế envelope encryption, nhưng không nên cho caller tự tráo sang một DEK khác hoặc thay metadata mapping key/tenant. Cần xác minh integrity, context binding, resource association và xử lý version để tránh **key substitution**, mix-and-match và cross-tenant confused deputy.

## 9. AEAD, nonce, tag và dữ liệu liên kết (AAD)

Encryption key rotation không thể khắc phục việc dùng thuật toán sai hoặc tái sử dụng nonce trái yêu cầu của mode mã hóa. AEAD như AES-GCM hoặc ChaCha20-Poly1305 bảo vệ confidentiality và integrity khi **key, nonce, AAD và API được dùng đúng**.

### 9.1. Quy tắc của nonce

**Nonce thường không cần bí mật**, nhưng nhiều mode AEAD yêu cầu **không tái sử dụng cùng nonce với cùng key**. Tái sử dụng nonce với AES-GCM có thể gây hậu quả nghiêm trọng cho bí mật và toàn vẹn; không được coi nonce chỉ như timestamp/prefix vô hại có thể trùng.

```text
Ciphertext = AEAD_Encrypt(
  key   = DEK,
  nonce = nonce_unique_for_this_key,
  aad   = canonical_context,
  data  = plaintext
)
```

Lựa chọn random nonce hay counter/sequence phải theo **giới hạn thuật toán, số bản mã trên mỗi key, phân phối worker và khả năng crash/retry**. Ví dụ AES-GCM thường dùng nonce 96-bit với yêu cầu uniqueness; random nonce có xác suất va chạm tăng theo số lượng thao tác, còn counter cần quản lý phân phối và khôi phục sau lỗi. Không đưa ra một công thức chung “UUID là nonce an toàn cho mọi mode”.

Một số AEAD có tính chất **nonce-misuse resistance** tốt hơn trong những điều kiện nhất định, nhưng cũng có giới hạn và không miễn trừ quản lý nonce. Chọn mode theo threat model và thư viện được duyệt.

### 9.2. AAD gắn bản mã với tài sản/ngữ cảnh

**Associated Authenticated Data (AAD)** là dữ liệu được xác thực cùng ciphertext, nhưng bản thân AAD có thể hiện rõ. Với một document, AAD có thể bao gồm:

```text
aad = canonical_encode({
  application: "document-service",
  purpose: "document.content",
  tenant_id: resource.owningTenantId,
  document_id: resource.id,
  format_version: 2
})
```

Khi giải mã, service tái tạo AAD **từ metadata tin cậy** và policy đã xác minh. Nếu ciphertext bị tráo từ document B sang A và context khác, kiểm tra AEAD tag sẽ thất bại khi AAD thực sự khác. Nhưng **AAD không phải user authorization**: người có quyền gọi decrypt không được suy rằng đã được phép đọc document B chỉ vì có thể tạo AAD của B.

### 9.3. Encryption context của KMS

Một số KMS cung cấp `encryption context` được dùng như AAD cho key operations. Nó có thể giúp bind wrapped DEK với `tenant_id`, `object_id`, `purpose` hoặc loại dữ liệu theo policy. Trong nhiều API, encryption context **không phải secret** và có thể được ghi trong audit; không đặt token, password hay PII thừa vào đó.

Key policy/IAM có thể dùng context conditions tùy nhà cung cấp; nhưng nếu runtime role có quyền tự chọn `tenant_id` không được kiểm soát và chính role đó có quyền gọi mọi tenant, context từ caller **không tạo ranh giới authorization**. PEP phải quyết định từ principal/resource đáng tin trước khi gọi KMS.

### 9.4. Đừng sửa AAD khi rotation mà quên dữ liệu cũ

Nếu AAD chứa `format_version`, `tenant_id` và `document_id`, khi chuyển tenant hoặc nâng schema phải định nghĩa **migration ngữ nghĩa**. Không thể giải mã ciphertext cũ với AAD mới tùy ý. Cần có bản mô tả/version AAD cũ đáng tin để giải mã và tái mã hóa nếu mục đích thay đổi context.

## 10. Key catalog và metadata: biết dữ liệu nào dùng key nào

Không nên mong một `CURRENT_KEY` duy nhất có thể giải mã mọi bản mã của 10 năm trước. Mỗi ciphertext hoặc record cần đủ thông tin **để chọn đúng key version và thuật toán theo format đã phê duyệt**, không phụ thuộc mutable alias ở lúc ghi.

| Metadata | Dùng để làm gì? | Điều kiện bảo mật |
|---|---|---|
| Data format version | Chọn decoder/schema | Allowlist phiên bản hỗ trợ, validate chiều dài/kiểu |
| Algorithm identifier | Chọn chế độ giải mã | Không nhận mode yếu/không được duyệt từ attacker |
| Key ID/version | Tìm key dùng để wrap dữ liệu | Namespace tin cậy, policy theo principal/resource |
| Wrapped DEK | Unwrap data key tương ứng | Integrity, scope, context binding |
| Nonce/IV | Cung cấp tham số giải mã | Validate length/uniqueness assumptions theo mode |
| Authentication tag | Kiểm tra integrity/authenticity | Verify trước khi sử dụng plaintext |
| AAD schema/version | Tái tạo đúng associated data | Canonical encoding, nguồn thuộc tính đáng tin |
| Resource/tenant reference | Liên kết bản mã với object nghiệp vụ | Không suy quyền từ client-supplied metadata |
| Creation/rotation state | Hỗ trợ migration, audit, retry | Không được dùng làm `ALLOW` nếu attacker sửa |

### 10.1. Key alias so với key version

```text
Alias: document-tenant-A/active
  tại T0 -> KEK v7
  tại T1 -> KEK v8

Object X được wrap dưới v7 tại T0.
Object Y được wrap dưới v8 tại T1.
```

Nếu reader nhìn alias active v8 rồi thử unwrap cả X và Y mà không có cơ chế multi-version, X có thể thất bại. Cần metadata hoặc KMS format đủ để định vị **key material/phiên bản đã được dùng**, cùng quyền decrypt-only cho v7 đến lúc migration/retention được hoàn tất.

Một số hệ thống KMS quản lý version trong cùng một logical key và tự chọn bản material phù hợp từ ciphertext blob; hệ thống khác dùng key ID/vật thể KMS khác nhau. Không nên tự giả định alias, ID và version tương đương trên mọi nền tảng.

### 10.2. Tránh key ID injection

Nếu một request có thể gửi `kek_ref=tenant-B/root-key` và application dùng giá trị đó gọi KMS, service quyền cao có thể bị lạm dụng. Reader phải xác minh resource/tenant/owner, allowlist key namespace, format và policy; không dùng đường dẫn KMS từ client như một quyền tự cấp.

## 11. Mô hình vòng đời khóa theo mục đích

Một vòng đời điển hình:

```mermaid
stateDiagram-v2
    [*] --> PLANNED: Policy/owner/usage defined
    PLANNED --> GENERATED: Generate by approved authority
    GENERATED --> ACTIVE: Activate for new writes/signs
    ACTIVE --> READ_ONLY: Stop new encrypt/sign, allow approved decrypt/verify
    READ_ONLY --> RETIRED: No remaining required usage
    RETIRED --> DISABLED: Block key operations
    DISABLED --> DESTROYED: Approved destruction after evidence/retention
    DESTROYED --> [*]
    ACTIVE --> COMPROMISED: Incident suspected
    READ_ONLY --> COMPROMISED: Incident suspected
    COMPROMISED --> DISABLED: Emergency containment per policy
```

**Đây là mô hình logic.** Nhiều KMS không hỗ trợ “decrypt-only” ở trạng thái key vật lý, mà phải đạt tính chất đó bằng IAM/grants, key aliases hoặc tầng application. Không được tự gắn nhãn `READ_ONLY` trong DB rồi để application tiếp tục gọi Encrypt/Sign bằng credential cũ.

### 11.1. Các loại rotation khác nhau

| Loại key | Khi chuyển version | Old key cần giữ trong trường hợp |
|---|---|---|
| DEK mã hóa dữ liệu | New writes dùng DEK mới, old ciphertext vẫn dưới DEK cũ | Còn dữ liệu cần đọc, trừ khi đã re-encrypt |
| KEK wrap DEK | New wraps dùng KEK mới; old DEK vẫn wrapped bằng key cũ | Còn wrapped DEK chưa rewrap và key cũ là bắt buộc |
| JWT/token signing | Token mới ký bằng private key mới | Verifier còn phải xác thực token cũ chưa hết hạn theo policy |
| HMAC webhook | Message mới dùng key mới/ID version | Đối tác còn xử lý message hợp lệ cũ trong overlap có hạn |
| mTLS private key | Cert/key mới được cấp và đưa vào service | Kết nối/rollout có overlap được kiểm soát |
| Backup encryption | Backup mới theo key policy mới | Archive/restore hợp lệ còn cần key cũ |

### 11.2. Những điều rotation không làm được

- Không xóa dữ liệu plaintext đã bị người không được phép đọc.
- Không thu hồi bản sao ciphertext và DEK mà attacker đã lấy.
- Không sửa lỗi AuthZ đang cho service yêu cầu decrypt mọi object.
- Không tự re-encrypt data nếu chỉ thay alias hoặc KEK.
- Không loại bỏ bản sao key khỏi backup, dump, memory hoặc log nếu có rò rỉ trước đó.

**Rotation cần gắn với mô hình sự cố, không được xem là động tác tự động “tẩy sạch” hậu quả compromise.**

## 12. Phân biệt rewrap và re-encrypt: câu hỏi quan trọng nhất khi xoay KEK

Với envelope encryption:

```text
Payload ciphertext = AEAD_Encrypt(DEK_v1, plaintext)
Wrapped DEK        = Wrap(KEK_v7, DEK_v1)
```

Nếu KEK được thay từ v7 sang v8, có ít nhất **hai chiến lược khác nhau**.

### 12.1. Rewrap DEK: thay lớp bọc, không thay data ciphertext

```text
Before:
  ciphertext = Encrypt(DEK_1, document)
  wrapped    = Wrap(KEK_7, DEK_1)

After rewrap:
  ciphertext = Encrypt(DEK_1, document)       # không thay
  wrapped    = Wrap(KEK_8, DEK_1)             # thay
```

Một API KMS `ReEncrypt` hoặc dịch vụ tương đương có thể nhận wrapped key và trả wrapped key dưới KEK đích mà không lộ plaintext DEK ra process ứng dụng, **tùy sản phẩm và loại key**. Nếu ứng dụng tự unwrap/rewrap, DEK plaintext có thể xuất hiện trong memory; cần đánh giá process, logging và memory lifecycle.

**Khi phù hợp:** KEK rotation định kỳ, yêu cầu giảm phụ thuộc vào material cũ, DEK chưa bị lộ và ciphertext hiện tại không cần thay thuật toán/scope.

**Khi chưa đủ:** Nếu DEK đã bị lộ hoặc attacker có bản sao **DEK plaintext**, rewrap dưới KEK mới không thu hồi khả năng giải mã bằng DEK cũ. Nếu KEK v7 bị lộ và attacker đã thu thập wrapped DEK cùng ciphertext, việc rewrap về sau **không thể thu hồi khả năng giải mã các bản sao đã có**.

### 12.2. Re-encrypt dữ liệu: thay DEK và bản mã

```text
Before:
  ciphertext_1 = AEAD_Encrypt(DEK_1, plaintext)
  wrapped_1    = Wrap(KEK_7, DEK_1)

After data re-encrypt:
  plaintext    = AEAD_Decrypt(DEK_1, ciphertext_1, old_context)
  ciphertext_2 = AEAD_Encrypt(DEK_2, plaintext, new_context)
  wrapped_2    = Wrap(KEK_8, DEK_2)
```

Re-encrypt tạo bản mã mới, nonce mới và DEK mới theo policy, có thể cần thay AAD/metadata schema. Nó tiêu tốn I/O/CPU, đưa plaintext vào một vùng xử lý được cấp quyền, cần bảo vệ tính nhất quán khi dữ liệu đang thay đổi và cập nhật mọi bản copy/index/backup liên quan.

### 12.3. Bảng quyết định

| Tình huống | Biện pháp thường cần xem xét | Vì sao |
|---|---|---|
| Scheduled KEK rotation, không có compromise | Dùng key mới cho wraps mới; rewrap wrapped DEK cũ nếu policy yêu cầu | Có thể không cần đọc/rewrite payload lớn |
| DEK bị lộ | Sinh DEK mới và re-encrypt dữ liệu còn cần bảo vệ | Key cũ vẫn decrypt bản mã cũ |
| KEK v7 nghi lộ, attacker có thể đã lấy wrapped DEKs | Khoanh vùng, kiểm tra dữ liệu đã truy cập, rewrap/re-encrypt theo risk assessment và xử lý bản sao | Không thể giả định rewrap thu hồi những gì đã bị lộ |
| Chuyển thuật toán/mode hoặc AAD scheme | Re-encrypt theo format được duyệt, kiểm tra dữ liệu | Old ciphertext không đổi semantics chỉ bằng key alias |
| Một tenant bị offboard | Revoke quyền và xử lý key/dữ liệu/backup theo retention/xóa | Key deletion có thể gây mất dữ liệu hợp lệ hoặc không xóa bản sao |
| Token signer nghi lộ | Rotate signing key và kiểm soát việc accept signatures cũ | Không có dữ liệu để rewrap theo cơ chế DEK/KEK |
| HMAC webhook key lộ | Đổi secret hai phía, giới hạn overlap và replay | Message cũ và verifier có semantics riêng |

**Câu hỏi review:** “Xoay khóa” ở ticket này có nghĩa **new writes dùng key mới**, **wrapped DEK được thay**, **data được mã hóa lại**, hay **mọi phiên/capability cũ bị từ chối**? Không dùng một trạng thái `ROTATED` chung để khẳng định tất cả đã hoàn thành.

## 13. Rotation có kế hoạch: dual-read, single-write

Một mẫu migration thường gặp là **ghi mới bằng key active mới**, còn **đọc có thể hỗ trợ key version cũ** trong khoảng thời gian được duyệt. Đây là mô hình *single-write / multi-version read* (hay thường gọi *dual-read* khi chỉ hai version).

```mermaid
sequenceDiagram
    participant CTRL as Key Admin / Change Control
    participant KMS as KMS/Key Store
    participant API as Document API
    participant DB as Metadata + Ciphertext
    participant MIG as Rotation Worker
    CTRL->>KMS: Provision KEK v8 under approved policy
    CTRL->>API: Publish active key reference v8
    API->>KMS: Generate/wrap DEK for new writes with v8
    API->>DB: Store new ciphertext + wrapped DEK + version
    MIG->>DB: Select old wrapped DEKs (v7)
    MIG->>KMS: Authorized rewrap v7 -> v8
    KMS-->>MIG: New wrapped DEK (protected)
    MIG->>DB: Conditional metadata update old->new
    API->>DB: Read object (v7 or v8 metadata)
    API->>KMS: Authorized unwrap under stored version/context
    CTRL->>DB: Check remaining references, restores, evidence
    CTRL->>KMS: Remove v7 usage after approved retire plan
```

### 13.1. Giai đoạn triển khai

1. **Inventory:** Tìm tất cả data stores, wrapped DEKs, backups, archives, object versions, jobs, clients và vùng có key cũ.
2. **Policy:** Xác định key mới, purpose, tenant/cell, region, IAM/grants, quotas và tiêu chí thành công.
3. **Provision:** Sinh/đăng ký key mới trong hệ thống quản trị được phép, với policy tối thiểu.
4. **Readiness:** Kiểm tra đường decrypt dữ liệu mẫu cũ, encrypt/decrypt mới và khả năng rollback an toàn.
5. **Switch writes:** Mọi writer mới dùng key active mới; không để writer legacy tiếp tục sinh vật liệu v7 vô hạn.
6. **Compatibility reads:** Các reader còn cần dùng dữ liệu cũ có quyền decrypt theo đúng version và scope.
7. **Migrate:** Rewrap hoặc re-encrypt có idempotency, concurrency guard và checkpoint.
8. **Verify:** Đếm objects, sampling theo rủi ro, test restore và so sánh integrity/metadata.
9. **Retire:** Ngừng decrypt/verify cũ khi không còn nhu cầu hợp lệ và mọi phụ thuộc đã được xử lý.
10. **Disable/destroy:** Theo chính sách, approvals, lịch retention và bằng chứng không gây mất dữ liệu.

### 13.2. Vì sao “dual-write old+new” cần thận trọng?

Một số migration ghi **hai bản ciphertext** để chuyển đổi, nhưng điều này có thể nhân đôi dữ liệu nhạy cảm và quyền truy cập, tạo khác biệt giữa các bản khi cập nhật đồng thời. Không bắt buộc dual-write nếu có metadata version và reader hỗ trợ key cũ. Nếu chọn dual-write, phải định nghĩa bản nào là nguồn chuẩn, tính nhất quán, TTL của bản cũ và cleanup.

### 13.3. Hạn chế thời gian coexistence

Nếu v7 và v8 cùng có quyền encrypt/Sign vô hạn, hệ thống khó biết đã hoàn thành rotation. Chuyển v7 sang **không dùng cho ghi mới** theo cách thực sự có enforcement; hỗ trợ decrypt/verify cũ có hạn theo nhu cầu. Đối với key nghi lộ, overlap có thể **không chấp nhận được** và phải ưu tiên containment thay vì khả dụng.

## 14. Migration online: version guard, retry và idempotency

Rotation worker có thể mất kết nối, bị restart hoặc chạy song song với user đang cập nhật document. Không nên load metadata v7, rewrap rồi blind-save toàn bộ record vì có thể ghi đè document version hoặc key mới mà một writer khác đã commit.

### 14.1. Conditional update minh họa

```sql
-- Cập nhật wrapped DEK khi object còn ở đúng key/version cũ.
-- Thực tế cần thêm tenant scope, AAD binding và giao dịch phù hợp.
UPDATE encrypted_objects
SET wrapped_dek = :new_wrapped_dek,
    kek_ref = :new_kek_ref,
    crypto_metadata_version = crypto_metadata_version + 1
WHERE object_id = :object_id
  AND tenant_id = :authorized_tenant
  AND kek_ref = :expected_old_kek_ref
  AND crypto_metadata_version = :expected_crypto_metadata_version;
```

Nếu `affected_rows=0`, migration không được ép ghi; có thể một worker khác đã migrate hoặc object đã bị thay. Tải lại metadata rồi quyết định retry/skip theo trạng thái. Không ghi dữ liệu nhạy cảm hoặc DEK plaintext vào log khi có conflict.

### 14.2. Checkpoint theo object, không phải trạng thái toàn cục mơ hồ

```text
RotationJob:
  job_id: rotate-tenant-A-2026
  source_key: KEK_v7
  destination_key: KEK_v8
  tenant_scope: A
  data_scope: document objects + declared archives
  migration_mode: REWRAP
  policy_approval: change record
  state: DISCOVERING | MIGRATING | VERIFYING | DONE | FAILED
  progress: scanned, attempted, succeeded, skipped, conflict, failed
  audit: actor/workload, key refs, timestamps, reason codes
```

Tính idempotent quan trọng vì một object có thể được xử lý lại. Một workflow cần nhận biết đã ở destination version và **không vô tình re-encrypt cùng dữ liệu nhiều lần với nonce bị tái sử dụng hoặc metadata không tương thích**.

### 14.3. Tác vụ giải mã đang chạy

Nếu một export job dùng v7 và đang chạy khi admin disable v7, job có thể thất bại. Tùy rủi ro:

- Với scheduled rotation, có thể cho job hoàn tất trong khoảng read-only có kiểm soát.
- Với key compromise, có thể buộc hủy hoặc chờ cấp lại dữ liệu an toàn, không “bật lại key cho đủ KPI”.
- Với backup/restore, chỉ giữ key theo retention đã được phê duyệt và quyền riêng.

Không để retry tự chuyển sang một key tùy chọn khác khi `Decrypt` báo access denied hoặc integrity failure.

## 15. Rotate signing key, verification key và token

Signing key rotation có ngữ nghĩa khác envelope encryption. Với JWT dùng chữ ký bất đối xứng, **private key chỉ ở issuer**, còn resource server có thể nhận public verification key theo trust policy.

### 15.1. Luồng thay signing key theo lịch

```text
T0: Issuer ký token mới bằng private key K1.
T1: Công bố verification key K2 đáng tin tới verifier (prepublication nếu phù hợp).
T2: Issuer bắt đầu ký token mới bằng K2; ngừng ký bằng K1.
T3: Verifier vẫn có thể xác minh token K1 còn hợp lệ theo policy.
T4: Hết mọi token/điều kiện cần giữ K1, rút K1 khỏi tập verify.
```

Thứ tự cụ thể phụ thuộc cơ chế phân phối JWKS/keys, cache TTL, max token lifetime và rollout. Phải xử lý token không rõ `kid` bằng **key lookup có giới hạn trong nguồn tin cậy**, không tải trust anchor từ một URL do token tự khai.

### 15.2. Khóa ký bị lộ: vấn đề không chỉ là token đã phát

Nếu attacker có private signing key K1, họ có thể tự tạo token giả còn được verifier tin **cho đến khi K1 bị loại khỏi trust**. Chờ mọi token hết hạn có thể không đủ, vì attacker có thể chọn `exp` giả nếu verifier tin chữ ký K1 và không áp giới hạn claim/lifetime/issuer policy đúng.

Cần containment:

- Xác định signer/key ID và verifier phụ thuộc.
- Phát key mới từ nguồn an toàn, rút key bị lộ khỏi trust theo kế hoạch khẩn.
- Cập nhật verifier caches, JWKS/discovery, failover và những resource server ít kết nối.
- Kiểm tra issuer/audience/time/max lifetime/algorithms và token revocation khi cần.
- Chấp nhận mất khả dụng của token cũ nếu cần bảo vệ hệ thống; không giữ private key đã lộ để “đỡ logout”.

### 15.3. Symmetric signer cần phân quyền chặt hơn

Với MAC-based token signing, bên có secret để **verify** thường cũng có khả năng **ký** nếu dùng đúng material/algorithm. Vì vậy phát cùng secret cho mọi verifier làm tăng blast radius. Khi mô hình cho phép, ký bất đối xứng có lợi thế rõ giữa quyền **Sign** và **Verify**. Nhưng không có lựa chọn phổ quát; cần căn cứ protocol, performance, issuer và trust boundaries.

### 15.4. Không nhầm `kid` với quyền

`kid` là định danh/gợi ý chọn key, không phải assertion rằng một token được ký bởi key có thẩm quyền trong mọi issuer/audience. Verifier phải khóa thuật toán, issuer, nguồn key và policy chấp nhận đúng mục đích. Đổi `kid` trong header không được khiến verifier tin một key ngoài trust store.

## 16. Rotate HMAC/webhook secrets với bên thứ ba

Webhook MAC thường dùng shared secret của sender và receiver. Thay secret có thể cần phối hợp **hai đầu**, nên một “rotate ngay lập tức” không kiểm chứng có thể làm hỏng delivery hoặc mở cửa chấp nhận secret cũ quá lâu.

### 16.1. Mẫu chuyển tiếp

1. Chuẩn bị secret S2 do nguồn được phép cấp, bảo vệ trong secret manager.
2. Thông báo hoặc đồng bộ S2 với verifier theo kênh có thẩm quyền.
3. Sender bắt đầu ký bằng S2; message có key ID/version hoặc cơ chế chọn key đã được thống nhất.
4. Verifier chỉ chấp nhận S1 trong khoảng overlap có hạn nếu rủi ro cho phép.
5. Theo dõi tỷ lệ message hợp lệ bằng S1/S2, kiểm tra retry, backlog và bản tin đến chậm.
6. Ngừng chấp nhận S1; thu hồi và kiểm tra hệ thống log, queue, đối tác còn giữ S1.

**Khi S1 nghi lộ**, tiếp tục chấp nhận S1 có thể cho attacker giả webhook. Cần chính sách containment và phối hợp đối tác; không coi độ sẵn sàng là lý do giữ một secret đã bị chiếm mà không đánh giá rủi ro.

### 16.2. MAC đúng vẫn cần chống replay

Webhook signature chứng minh tính toàn vẹn/xác thực nguồn **nếu shared secret chưa lộ**, nhưng một thông điệp đã ký có thể bị gửi lại. Thiết kế có thể dùng timestamp/nonce/message ID, thời gian chấp nhận ngắn, idempotency và so sánh MAC an toàn theo thư viện/giao thức. Key rotation không thay chống replay và phân quyền hành động của nội dung webhook.

### 16.3. Đừng dùng cùng HMAC secret cho tất cả đối tác

Nếu đối tác B có quyền biết secret chung mà đối tác A cũng dùng, B có thể tạo MAC hợp lệ trông như thông điệp của A. Phân tách per partner/purpose và xác minh đúng đối tác khi nhận message là yêu cầu quan trọng; có thể dùng cơ chế ký bất đối xứng nếu giao thức nghiệp vụ phù hợp.

## 17. Sự cố key compromise: phải đổi ưu tiên từ “mượt” sang “an toàn”

**Scheduled rotation** và **incident-driven rotation** không có cùng mục tiêu. Khi chỉ nâng version định kỳ, có thể duy trì read-only key cũ để di chuyển. Khi nghi key lộ, cần đánh giá **ai có key, attacker đã sao chép dữ liệu gì và key còn được dùng ở đâu**.

### 17.1. Bảng phân loại sự cố

| Tài sản lộ | Có thể dẫn đến | Hành động cần xem xét |
|---|---|---|
| **Một DEK plaintext** | Decrypt ciphertext được mã hóa bằng DEK đó | Khoanh phạm vi, thay DEK và re-encrypt dữ liệu còn cần bảo vệ, điều tra bản sao |
| **KEK riêng tenant** | Unwrap DEK mà attacker có wrapped blobs và đủ context | Chặn usage sai, rotate/re-wrap; cân nhắc re-encrypt dữ liệu, kiểm soát bản sao đã lộ |
| **KMS credential runtime** | Gọi `Decrypt/GenerateDataKey` trong quyền role | Revoke session/credential, giảm policy, audit KMS calls, kiểm tra data access |
| **Signing private key** | Forged signed tokens/artifacts | Rút key khỏi trust, phát signer mới, invalidate token/grant khi cần |
| **Webhook shared secret** | Forged partner messages | Rotate hai đầu, chặn S1, replay defense và audit các hành động |
| **Private CA/issuer key** | Có thể cấp identity/certificate giả cho nhiều principal | Quy trình PKI incident response riêng, xác minh lại toàn trust chain |
| **Backup key/restore credential** | Decrypt archive hoặc tạo bản restore trái quyền | Chặn access, key management và audit recovery endpoints |

### 17.2. Quy trình ứng cứu

```text
1. CONTAIN: chặn credential/role/caller, bảo vệ logs và evidence.
2. IDENTIFY: key material/ID/purpose, affected tenants, datasets, time window.
3. ASSESS: attacker có ciphertext, wrapped DEK, plaintext hay quyền KMS nào?
4. REVOKE: vô hiệu quyền/capability bị lạm dụng, không tự động xóa vật liệu cần điều tra.
5. REPLACE: cấp key sạch, switch writers/verifiers theo incident policy.
6. MIGRATE: rewrap hoặc re-encrypt theo loại compromise và dữ liệu còn cần bảo vệ.
7. VERIFY: kiểm tra integrity, access, recovery, signed token/webhook và caches.
8. RETIRE: disable/delete key cũ theo quyết định có bằng chứng và retention.
9. LEARN: khắc phục nguồn lộ, hạn blast radius, review IAM và monitoring.
```

**Không nên vội xóa key cũ trước khi hiểu phục hồi và dữ liệu bắt buộc lưu**, trừ khi việc giữ key gây nguy cơ cao hơn và quyết định khẩn đã được cấp thẩm quyền. Có thể isolate/disable access trước, bảo toàn bằng chứng và quyết định destruction theo quy trình.

### 17.3. Tại sao rewrap không “xóa dấu vết”

Giả sử attacker đã lấy `KEK_v7`, wrapped DEK và ciphertext từ backup ngày hôm qua. Dù hệ thống hôm nay rewrap mọi DEK sang KEK v8 và disable v7, attacker **vẫn có thể giải mã bản sao cũ mà họ giữ**. Rotation giúp bảo vệ hệ thống hiện tại/tương lai và giảm cửa sổ quyền, nhưng không thu hồi thông tin đã bị giải mã hoặc key material đã bị sao chép.

Với compromise của plaintext DEK, rewrap cũng không thay gì. Hãy chọn chiến lược theo **thứ thực sự bị lộ**, không theo tên sự cố “key leak”.

## 18. KMS/HSM authorization: ai được mã hóa, giải mã, quản trị và thu hồi?

Một KMS bảo vệ key material tốt vẫn có thể để một service bị chiếm quyền **gọi `Decrypt` trên dữ liệu ngoài phạm vi** nếu policy quá rộng. Threat model cần mô tả hai hướng:

1. **Đường dữ liệu:** Caller có thể đọc ciphertext/wrapped DEK và dùng key service giải mã hay không?
2. **Đường điều khiển:** Caller có thể tạo key, thay alias, sửa policy, cấp grant, disable hoặc schedule deletion hay không?

### 18.1. Phân vai

| Principal | Quyền có thể cần | Quyền không nên mặc định có |
|---|---|---|
| **Document writer** | Tạo DEK/wrap dưới key đúng tenant/purpose | Unwrap mọi tenant, thay KMS policy, xóa key |
| **Document reader service** | Decrypt cho object đã qua application PEP | Sign JWT, decrypt backup, đổi alias |
| **Export worker** | Dùng key/capability theo job và cell được ủy quyền | Tự chọn tenant bất kỳ và gọi mọi key |
| **Rotation worker** | Rewrap/re-encrypt theo rotation job có scope | Tạo grant admin vô thời hạn, thay key policy toàn platform |
| **Backup service** | Encrypt archive và thao tác backup riêng | Runtime API key cho user sessions |
| **Restore operator** | Kích hoạt restore có phê duyệt vào vùng phù hợp | Xem plaintext dữ liệu bất kỳ mà không có kiểm soát |
| **Key administrator** | Tạo/disable/rotate key và quản lý policy theo thẩm quyền | Đọc dữ liệu khách hàng theo mặc định |
| **Security auditor** | Xem audit metadata đã giảm dữ liệu | Đọc private key hoặc tự ký token |
| **CI/CD deployer** | Deploy artifact và config được duyệt | Tự cấp `kms:Decrypt` cho mọi production workload |

Quyền thực tế tùy KMS và provider, nhưng phải có **ma trận operation × principal × resource × context**. Một điều kiện `resource: *` ở KMS có thể làm vô hiệu toàn bộ phân tách key theo tenant ngay cả khi tên key có prefix rõ.

### 18.2. Tách administrator khỏi user của key

Có thể dùng separation of duties:

```text
Key Admin:
  create / schedule rotate / manage grants with approvals
  may not decrypt protected customer documents

Document Runtime:
  decrypt within assigned tenant/cell/purpose
  may not modify key policy or create arbitrary grants

Security Auditor:
  inspect key usage audit and change history
  may not call decrypt/sign or disable policy
```

**Lưu ý thực tế:** Một cloud account owner hoặc role có khả năng thay mọi IAM policy vẫn có thể tự cấp quyền sau nhiều bước. Cần xác định các **principal có đặc quyền tối cao** trong threat model, kiểm soát bù (approval, account isolation, monitoring, hardware/organizational controls) và không tuyên bố “admin không thể decrypt” nếu họ có thể cấp lại quyền decrypt cho mình mà không bị ngăn.

### 18.3. KMS encryption context phải gắn nguồn đáng tin

```text
KMS request:
  actor_workload = document-api-prod
  operation = Decrypt
  key = tenant-A/document-wrap
  encryption_context = {
    tenant_id: A,
    purpose: document.content,
    document_id: doc-A-17
  }
```

Nếu context do document metadata đáng tin cung cấp và policy chỉ chấp nhận key đúng scope, có thể giảm khả năng dùng DEK ở ngữ cảnh sai. Nếu attacker kiểm soát cả `document_id`, `tenant_id` và role có quyền decrypt mọi key, context này không tự bảo đảm tenant isolation. **Application AuthZ đi trước KMS key usage**, và KMS/IAM làm lớp giới hạn quyền bổ sung.

### 18.4. Khóa trong cache/memory

Một runtime có thể cache plaintext DEK để giảm số cuộc gọi KMS. Quyết định này có rủi ro:

- Một DEK có thể được dùng lâu hơn policy dự định sau revoke.
- Nếu cache key thiếu tenant/resource/context, DEK của A có thể bị trả cho B.
- Process dump hoặc RCE có thể thấy nhiều plaintext DEK cùng lúc.
- Việc rotation KEK không lập tức thay DEK đã nằm trong bộ nhớ.

Hãy giới hạn thời gian giữ plaintext key, quyền truy cập process, số object dùng một DEK và cách purge cache theo policy. **Đừng hứa xóa sạch key khỏi memory tức thời** nếu runtime có copy nội bộ, GC hoặc thiếu cơ chế memory hygiene được kiểm chứng.

## 19. Backup, archive, disaster recovery và multi-region

Rotation thường thành công với dữ liệu “hot” nhưng thất bại ở **backup và dữ liệu lưu lâu**. Một bản backup có thể chứa ciphertext v5, wrapped DEK dưới KEK v2 và metadata format cũ. Nếu xóa KEK v2 chỉ dựa vào object database hiện tại, bản backup hợp lệ sẽ không restore được.

### 19.1. Inventory phải bao gồm các bản sao

| Vùng dữ liệu | Phụ thuộc key | Vấn đề khi rotation |
|---|---|---|
| Primary object storage | DEK/KEK và metadata hiện hành | Readers/writers chưa đồng bộ version |
| Database backup/snapshot | Key, encrypted columns, storage-level keys | Restore yêu cầu key cũ |
| Object version history | Các ciphertext trước khi overwrite | Có key version cũ ngoài index hiện tại |
| Audit archive | Log key integrity hoặc encrypted fields | Integrity verification và retention |
| Search index/analytics | Encryption at rest và field-level ciphertext | Dữ liệu dẫn xuất cần reindex/re-encrypt |
| Export files/download cache | Result-specific DEK/KEK hoặc storage policy | Link và file đã phát còn tồn tại |
| Replication/multi-region | Key địa phương hoặc replicated key policies | Khác biệt key material/ID, latency, consistency |
| Offline disaster recovery | Key escrow/restore procedure theo chính sách | Mất key nghĩa là mất backup dù bản sao còn |
| Legacy data formats | Algorithm, AAD schema, key ID cũ | Decoder/migration path không còn được duy trì |

### 19.2. KMS key replication không tự an toàn

Multi-region có thể dùng key độc lập theo vùng hoặc cơ chế multi-region key của nhà cung cấp. **Tên key giống nhau không bảo đảm cùng material**, và **cùng material không bảo đảm cùng IAM/revocation policy**. Cần kiểm chứng:

- Region nào được phép lưu plaintext, ciphertext và wrapped DEK?
- Chính sách data residency và quyền vận hành có áp dụng cho key copies không?
- Key version/replication có độ trễ; cách client chọn key tại failover?
- Nếu source key bị compromised, những region/backup nào bị ảnh hưởng?
- Khi revoke một region, liệu region khác còn chấp nhận key cũ không?

### 19.3. Thử restore bằng quyền đúng

Một backup được đánh dấu `SUCCESS` không chứng minh có thể **giải mã và phục hồi nghiệp vụ**. Cần định kỳ thử restore trong môi trường cô lập, bằng identity/permission và key references đúng, với dữ liệu phù hợp chính sách. Test bao gồm:

```text
Backup v-old -> Restore:
  verify metadata, wrapped DEK and key version
  obtain approved restore capability
  verify AEAD tags / integrity
  restore selected data without broad data exposure
  apply current tenant/user permissions where required
  avoid reactivating revoked principal or public bucket settings
```

Khôi phục ciphertext có thể đưa **ACL/permission state cũ** trở lại; quy trình restore cần đối soát với chính sách hiện hành, không xem “decrypt thành công” là tất cả.

### 19.4. Key escrow và recovery

Một số hệ thống cần cơ chế giữ material/khả năng khôi phục key do yêu cầu pháp lý/DR. Điều này tạo một **đường truy cập nhạy cảm** phải được kiểm soát bằng phê duyệt, dual control nếu phù hợp, theo dõi, bảo vệ key/secret và kiểm tra định kỳ. Đừng xây “emergency backup of keys” bằng cách copy plaintext KEK ra một file mà mọi SRE có thể đọc.

## 20. Cryptographic erasure (crypto-shredding): khả năng và giới hạn

Khi một dataset được mã hóa bằng key độc lập, **hủy không thể phục hồi key cần thiết** có thể khiến ciphertext còn lại không giải mã được theo threat model. Đây là một kỹ thuật hỗ trợ vòng đời dữ liệu, thường được gọi *cryptographic erasure* hoặc *crypto-shredding*.

Nhưng một thao tác `DisableKey` hay `ScheduleDeletion` **không tự bằng chứng dữ liệu đã được xóa khỏi mọi nơi**.

### 20.1. Điều kiện cần đánh giá

1. Dữ liệu được mã hóa bằng cơ chế đủ mạnh, key có entropy phù hợp.
2. Dữ liệu không còn plaintext copy trong cache, logs, exports, endpoint devices, analytics hoặc backup khác.
3. Không còn bản key material/DEK/wrapping capability có thể phục hồi qua escrow, replica, snapshot, memory hoặc key version cũ.
4. Key chỉ dành cho dataset/tenant dự định xóa; không hủy key chung làm mất dữ liệu phải giữ.
5. Quá trình hủy được **phê duyệt**, có audit và bằng chứng hệ thống không còn dùng key.
6. Đánh giá yêu cầu retention, legal hold và chính sách xóa dữ liệu thực tế.

### 20.2. Case: shared KEK, DEK theo object

Nếu mọi tài liệu A và B dùng DEK riêng nhưng đều wrapped dưới KEK chung, xóa KEK chung **sẽ ảnh hưởng cả B**. Nếu muốn xóa riêng A, cần xem DEK của A, bản sao DEK, wrapped DEK, KEK usage và các bản plaintext/ciphertext tồn tại. Một thiết kế per-tenant key có thể dễ quản lý hơn, nhưng vẫn không đảm bảo xóa nếu có plaintext backup hoặc key đã sao chép.

### 20.3. Disable và destroy khác nhau

**Disable** thường tạm chặn key operations theo policy; key material có thể vẫn được quản lý và có thể re-enable bởi người có thẩm quyền. **Destroy** mới hướng tới loại bỏ material theo nghĩa không thể phục hồi trong phạm vi hệ thống, thường có quy trình/phạm vi đợi hoặc bảo vệ chống xóa nhầm. Chi tiết phụ thuộc KMS/HSM, bản sao và chính sách tổ chức.

Không tuyên bố đạt crypto-erasure nếu chưa chứng minh **mọi bản key có khả năng phục hồi và mọi bản dữ liệu ngoài phạm vi đã được xử lý**.

## 21. Fail secure: lỗi KMS, key ID và integrity không được biến thành plaintext hoặc bypass

Trong thực tế, một luồng decrypt có thể gặp lỗi:

| Trường hợp | Anti-pattern | Hành vi an toàn |
|---|---|---|
| KMS timeout | Dùng hard-coded fallback key quyền rộng | Chờ/retry có hạn hoặc từ chối protected action |
| `AccessDenied` từ KMS | Đổi role sang platform-admin tự động | Không tự nâng quyền; sửa IAM qua change control |
| Key ID không rõ | Thử mọi key trong vault để tìm key giải mã được | Reject/điều tra metadata, allowlist namespace/format |
| Key bị disabled | Tạm enable key cũ trong code khi đọc lỗi | Theo quy trình key owner/incident; không bypass |
| AEAD tag không khớp | Trả plaintext “best effort” | Không dùng plaintext, phát hiện integrity failure |
| AAD sai tenant | Dùng AAD client khai cho dễ decrypt | Dùng trusted resource metadata; từ chối nếu không khớp |
| Key format cũ | Dùng cipher/algorithm mặc định yếu | Migration được duyệt, không tự downgrade |
| Mất DEK plaintext trong cache | Đọc wrapped DEK và re-unlock ngoài scope | Chỉ unwrap với principal/key context được phép |
| Quota/rate limit KMS | Bật chế độ “unencrypted” cho new writes | Backpressure, queue, fail safe theo policy |
| Rotation v7/v8 lệch | Ghi ciphertext mới nhưng metadata v7 | Atomic metadata/version và rollback được thiết kế |
| Backup key không sẵn | Bỏ encrypt archive để giữ SLA | Không xuất plaintext trái chính sách; fail backup có cảnh báo |
| Import key material lỗi | Accept material không xác minh nguồn | Không activate; kiểm tra provenance/integrity |
| Audit bắt buộc thất bại | Tiếp tục key deletion không dấu vết | Giao dịch/quy trình có log bền hoặc không thực hiện |
| Client sai tenant | Cho decrypt vì key dùng chung cell | PEP theo action/resource và KMS usage scoped |

### 21.1. Fail secure khác fail silent

Một lỗi integrity/KMS quan trọng cần log **reason code, key reference, job/resource reference và correlation ID** đã được giảm dữ liệu, không ghi plaintext, raw DEK, KEK, token hay full key material. Phát cảnh báo cho key mismatch bất thường, rotation drift hoặc nhiều `Decrypt` bị từ chối.

### 21.2. Không dùng mã hóa như điều kiện AuthZ duy nhất

Nếu API chỉ kiểm tra có giải mã được object bằng key hay không, một process có quyền dùng key tenant B vẫn có thể trả dữ liệu B cho user A. **Khả năng decrypt là quyền kỹ thuật**, không thay authorization cho principal/action/resource.

### 21.3. Xử lý lỗi khi key đã bị lộ

Đừng dùng key bị nghi compromise để “khôi phục tính khả dụng” thông qua một fallback ẩn. Quy trình khẩn có thể cần cân nhắc giữa availability và confidentiality với owner/chủ thể được cấp quyền phê duyệt. Khi rủi ro cao, nên chặn một số thao tác, giữ dữ liệu mã hóa nguyên trạng, rồi migration có kiểm soát thay vì mở plaintext.

## 22. Case study: Key architecture cho Document SaaS đa tenant

Một nền tảng có:

- Tenant A, B và C chia sẻ một cluster ứng dụng.
- Documents có classification khác nhau; một số report được export bởi worker.
- API dùng token của user; worker dùng workload identity riêng.
- Database chứa metadata, object storage chứa ciphertext, KMS bảo vệ KEK.
- Một số tài liệu được chia sẻ có kiểm soát sang đối tác tenant khác.
- Support và SRE vận hành platform, nhưng không mặc nhiên được xem nội dung khách hàng.

### 22.1. Kiến trúc ban đầu có lỗi

```text
All services:
  MASTER_SECRET từ cùng environment variable

API:
  Encrypt/Decrypt mọi tenant bằng MASTER_SECRET
Worker:
  Đọc mọi object, có MASTER_SECRET để export
Token Service:
  Ký token bằng MASTER_SECRET
Backup:
  Cũng mã hóa dưới MASTER_SECRET
Support:
  isEmployee=true -> export tài liệu mọi tenant
```

Nếu worker bị chiếm, attacker có thể tìm material dùng cho data encryption, auth token và backup. Nếu đổi secret đột ngột, hệ thống có thể mất khả năng đọc dữ liệu cũ. Một `if principal.tenantId == request.tenantId` cũng không đủ chống BOLA nếu request tự khai tenant.

### 22.2. Thiết kế đề xuất

```mermaid
flowchart TD
    U["User/partner"] --> API["Document API: AuthN + object AuthZ"]
    API --> META[("Metadata DB: trusted tenant/owner/version")]
    API --> PEP["Permission evaluator"]
    PEP --> IAM["Scoped KMS usage authority"]
    IAM --> KMS["KMS/HSM: KEK per tenant/cell + purpose"]
    API --> AEAD["AEAD data encryption/decryption with DEK"]
    AEAD --> OBJ[("Private object ciphertext + wrapped DEK")]
    API --> Q["Queue: bounded export job"]
    Q --> W["Export worker: separate workload identity/PEP"]
    W --> IAM
    W --> OBJ
    SIGN["Auth Issuer: separate signing private key"] --> API
    BACK["Backup/DR: distinct keys & restore authority"] --> OBJ
    ADMIN["Key admin: policy + rotation job approval"] -. "No routine document plaintext" .-> KMS
```

**Ranh giới quan trọng:** User/partner authorization vẫn do service theo object thực hiện. KMS được dùng với key đúng tenant/purpose và role có scope. Worker phải xác minh job; không được tùy ý gửi `tenant=B` để KMS cấp DEK tenant B. Signing key được giữ ở issuer và không nằm trong report worker.

### 22.3. Bản ghi document và binding minh họa

```text
Document:
  id: doc-A-17
  owning_tenant: tenant-A
  classification: confidential
  content_version: 13
  crypto_version: 4
  ciphertext_object: private://cell-1/doc-A-17/v13
  kek_ref: kms://prod/cell-1/tenant-A/documents/v8
  wrapped_dek_ref: encrypted-object-metadata
  aad_schema: document-content-v2
```

Một reader muốn đọc `doc-A-17`:

1. Xác minh user/workload credential đúng issuer/audience và principal.
2. Lấy **document metadata từ DB tin cậy**, không nhận owner/tenant từ request.
3. Kiểm tra `document.read` với principal, object, ACL, classification, state và quyền chia sẻ nếu có.
4. Nếu `VALID_ALLOW`, dùng policy KMS để unwrap DEK theo **tenant/purpose/context** của object.
5. Xác minh AEAD tag với AAD xây từ metadata tin cậy, rồi chỉ trả projection cần thiết.
6. Không log plaintext, token, raw DEK/KEK; audit action/key usage reference theo scope.

### 22.4. Ma trận key và quyền

| Principal | Key/purpose | Thao tác được cấp | Thao tác không được cấp |
|---|---|---|---|
| Document API A cell | Document KEK theo cell/tenant được phân công | Create/unwrap phục vụ object đã qua AuthZ | Sign token hoặc backup restore |
| Export Worker cell-1 | Document KEK theo job/cell được phép | Decrypt đúng object/job đã xác minh | Decrypt toàn bộ cell B hoặc sửa policy |
| Auth issuer | Token signing key | Sign token đúng issuer/scope | Document DEK/KEK decrypt |
| Webhook sender partner-X | HMAC partner-X | Sign/verify message của partner-X theo giao thức | Partner-Y MAC |
| Backup system | Archive key và storage role | Encrypt backup theo tập dữ liệu được cấp | Auth token signing và document API grants |
| Restore operator | Restore key trong phiên được duyệt | Restore dữ liệu cần thiết tới vùng kiểm soát | Export plaintext mọi tenant theo mặc định |
| Key administrator | KEK lifecycle/policy scoped | Create/rotate/disable theo approval | Read document plaintext thường nhật |
| Tenant admin A | Quản lý key lifecycle request theo sản phẩm, nếu có | Yêu cầu rotate của tenant A trong chính sách | Trực tiếp lấy KEK material hoặc key B |

Không phải sản phẩm nào cũng cấp quyền trực tiếp cho tenant admin gọi KMS. Một thiết kế thường tốt hơn là **tenant admin gửi yêu cầu** qua control plane có PEP, còn KMS key management chạy bằng principal được cấp quyền riêng theo workflow.

### 22.5. Kịch bản rotation v7 → v8

```text
T0: Objects cũ wrapped dưới KEK A/v7; writer đang active v7.
T1: Key admin tạo/activate A/v8, kiểm tra quyền và recovery.
T2: Writer chuyển sang v8; v7 không còn quyền wrap/encrypt mới.
T3: Rotation worker rewrap các DEK dưới v8 với context chuẩn.
T4: Reader hiểu metadata v7 hoặc v8 trong khoảng được duyệt.
T5: Audit progress, phát hiện objects v7 còn ở archive/backup.
T6: Restore test cho dữ liệu cần giữ từ các snapshot phù hợp.
T7: v7 được retire/disable theo retention, policy và approval.
```

Nếu v7 **nghi lộ**, thứ tự có thể cần thay: chặn quyền bị lạm dụng, cô lập workload, khóa đường truy cập nghi vấn và cân nhắc re-encrypt payload. Không dùng lịch thông thường làm justification để giữ `Decrypt` key đã bị lộ vô thời hạn.

### 22.6. Chia sẻ xuyên tenant

Nếu Bob thuộc tenant B được cấp quyền đọc document A17, hệ thống **không** cần đưa KEK tenant A cho Bob hoặc tenant B. Document API có thể kiểm tra explicit share grant, sau đó giải mã trong một service có thẩm quyền và trả dữ liệu qua channel được bảo vệ. Một mô hình E2EE hoặc BYOK với key share bên nhận sẽ khác, cần protocol và quyền key distribution riêng.

Không tạo bản sao dữ liệu B bằng cách đổi `tenant_id` trên ciphertext cũ rồi đổi AAD tùy tiện. Khi chuyển ownership/copy, cần policy, encryption context, key scope, re-encryption và retention rõ.

## 23. Quan sát key usage mà không làm lộ key

Một kế hoạch rotation không hoàn chỉnh nếu không biết:

- Bao nhiêu object còn được wrap bằng key v7?
- Writer nào vẫn tạo ciphertext hoặc token dưới key cũ?
- KMS operation `Decrypt` nào bị từ chối bất thường?
- Region/backup nào chưa nhận key v8?
- Có workload nào bắt đầu gọi `Decrypt` trên key ngoài purpose/tenant không?
- Khi vô hiệu key cũ, có workload hoặc restore path nào vẫn phụ thuộc không?

### 23.1. Tín hiệu đo lường

| Metric/sự kiện | Ý nghĩa | Hành động khi bất thường |
|---|---|---|
| `new_encrypts_by_key_version` | Kiểm tra writer dùng key active | Nếu còn v7, tìm legacy writer hoặc config drift |
| `objects_by_wrapping_key` | Tồn đọng migration | Rewrap/re-encrypt có kiểm soát |
| `kms_decrypt_denied` | Sai quyền hoặc truy cập trái scope | Điều tra principal, key/context và nguồn request |
| `integrity_verification_failed` | AAD/tag/ciphertext mismatch | Cách ly object, điều tra lỗi hoặc tampering |
| `rotation_conflicts` | Nhiều writer/migration cạnh tranh | Kiểm tra OCC, retries, consistency |
| `backup_restore_success` | Khả năng khôi phục bằng quyền đúng | Nếu thất bại, chặn retire key liên quan |
| `signatures_by_kid` | Theo dõi signer/verifier key cũ | Gỡ K1 sau khi chính sách cho phép |
| `key_policy_changes` | Thay quyền trong control plane | Alert/change review, drift detection |
| `key_age/expiry/deletion_scheduled` | Quản lý vòng đời | Cảnh báo trước khi ảnh hưởng dữ liệu |
| `unexpected_key_region_use` | Phát hiện vi phạm locality/scope | Điều tra failover, IAM hoặc credential compromise |

Không phải provider nào cung cấp đủ các metric này; một số cần thống kê từ metadata ứng dụng, audit KMS hoặc rotation job. Tránh quét toàn bộ dữ liệu nhạy cảm chỉ để có một dashboard đẹp nếu đã có key catalog và chỉ số metadata tin cậy.

### 23.2. Ghi audit tối thiểu

```json
{
  "event": "crypto.key_rewrap_completed",
  "operation_id": "rotation-A-2026-42",
  "workload_principal": "rotation-worker-cell-1",
  "tenant_reference": "tenant-A",
  "source_kek_ref": "document-kek-v7",
  "destination_kek_ref": "document-kek-v8",
  "object_reference": "doc-A-17",
  "outcome": "committed",
  "approval_reference": "change-482"
}
```

Không ghi **raw private key, root secret, plaintext DEK, full ciphertext, session credential hoặc object plaintext**. Key IDs và tenant/object references cũng có thể nhạy cảm; giảm thông tin, giới hạn quyền xem và retention theo yêu cầu.

### 23.3. Audit key usage không thay authorization

Một sự kiện KMS `Decrypt` thành công chỉ xác nhận KMS đã chấp nhận thao tác theo key policy trong ngữ cảnh; không chứng minh user cuối có quyền đọc document. Để điều tra, đối chiếu correlation ID/operation ID, resource policy decision và data access audit. Không để auditor có quyền decrypt chính nội dung họ đang điều tra trừ khi được cấp theo quy trình.

## 24. Architecture review: key boundaries và những câu hỏi khó

Đánh giá nên bắt đầu từ **tài sản, đối thủ và nơi plaintext/key xuất hiện**, không bắt đầu từ câu “bật KMS chưa?”:

1. **Vẽ sơ đồ dữ liệu:** Object, metadata, ciphertext, wrapped DEK, key service, queue, backup, export và restore.
2. **Liệt kê key purpose:** Data encrypt, DEK wrap, token sign, webhook MAC, TLS key, backup và audit.
3. **Đánh dấu trust domain:** Tenant/cell/environment/region/classification và service có quyền read/write/unwrap.
4. **Gắn owner và key catalog:** Key ID, alias, material/version, status, retention và nguồn phát hành.
5. **Kiểm kê IAM:** Ai được GenerateDataKey, Encrypt/Decrypt, Sign/Verify, policy update, grant, disable/delete?
6. **Xác định plaintext boundaries:** DEK plaintext ở đâu, trong bao lâu; ai đọc process memory và backup?
7. **Xác định AAD và crypto format:** Context binding, nonce uniqueness, tag verification, allowlist algorithm và decoder.
8. **Kiểm tra authorization trước key usage:** Principal/action/resource/tenant/owner từ nguồn nào; có key ID injection không?
9. **Mô tả rotation thực:** Rewrap hay re-encrypt? New writes dùng gì? Readers dùng version nào? Key cũ retire khi nào?
10. **Tính đến concurrency và replay:** Conditional metadata update, idempotent migration, checkpoint và retry đúng scope.
11. **Xem đời sống dữ liệu:** Archive, object versions, replication, backups, key escrow, retention và crypto-erasure.
12. **Giả lập compromise:** DEK lộ, KEK lộ, KMS role lộ, signer key lộ; cách containment khác nhau thế nào?
13. **Thử lỗi và khôi phục:** KMS timeout, wrong AAD, key disabled, restore cũ, policy/alias drift.
14. **Ghi ADR:** Kiến trúc lựa chọn, chi phí, rủi ro còn lại, owner và bằng chứng triển khai.

### 24.1. Ma trận kiến trúc theo boundary

| Boundary | Điều cần kiểm chứng | Rủi ro nếu sai | Bằng chứng |
|---|---|---|---|
| User → API | User AuthN, resource AuthZ, tenant trusted | API chọn key tenant khác cho user | Cross-tenant negative tests |
| API → KMS | Workload identity và key policy đúng purpose | Decrypt oracle toàn platform | KMS usage audit/IAM effective permissions |
| KMS → application memory | DEK plaintext lifecycle | RCE/dump thấy nhiều DEK | Role isolation/cache/TTL tests |
| Application → storage | AEAD tag/nonce/AAD + metadata version | Tamper, key substitution, cross-object swap | Integrity/metadata mismatch tests |
| API → Queue → Worker | Job authority và scope còn hiệu lực | Worker decrypt dữ liệu sai tenant | Replay/expired/forged job tests |
| Rotation worker → metadata | Conditional update, idempotency | Mất wrapped DEK, stale write | Concurrent migration tests |
| Key admin → KMS policy | SoD, approval, audit và IAM | Admin tự cấp decrypt hoặc xóa nhầm | Privilege abuse simulation |
| CI/CD → Runtime | Env/role/key separation | Staging decrypt production | Cross-environment IAM test |
| Backup/DR → KMS | Key cũ còn theo retention, restore role hẹp | Không restore được hoặc lộ archive | Restore rehearsal |
| Region A → Region B | Key availability, data locality và version | Sai key hoặc sai data residency | Failover tests |
| Signer → Verifier | JWKS/trust, `kid`, issuer/audience/TTL | Accept forged token hoặc outage | Old/new/unknown key tests |
| Partner → Webhook | HMAC key per partner, replay defense | Giả thông điệp partner khác | Rotation/replay tests |

### 24.2. Đánh đổi hiệu năng và chi phí

| Lựa chọn | Lợi ích | Chi phí/rủi ro cần quản lý |
|---|---|---|
| KEK per tenant | Phân tách key lifecycle rõ | Số lượng KMS key, IAM/quota, config drift |
| KEK per cell + DEK per object | Cân bằng chi phí và blast radius | Cần policy object + cell mapping chuẩn |
| KMS unwrap mỗi read | Giảm thời gian giữ DEK trong memory | KMS latency/price/throttling và availability |
| Cache DEK có TTL | Giảm KMS calls | RCE/blast radius, invalidation, stale revoke |
| Rewrap wrapped DEKs | Ít I/O payload, phù hợp scheduled KEK rotation | Không xử lý DEK compromised hoặc old copies |
| Re-encrypt entire payload | Đổi DEK/algorithm/AAD context | Nhiều I/O/CPU, plaintext migration, concurrency |
| New writes active key, old reads allowed | Migration ít downtime | Rủi ro coexistence key cũ, cần retirement evidence |
| Tắt key cũ ngay | Giảm usage window khi compromise | Outage/data loss nếu dependency chưa xử lý |
| Token signer bất đối xứng | Verifier không cần private signing material | JWKS lifecycle, crypto ops và cache management |
| Key destruction cho tenant data | Hỗ trợ crypto-erasure theo threat model | Rủi ro xóa nhầm và bản sao/key escrow còn lại |

Một thiết kế chỉ nhìn chi phí **mỗi key operation** có thể bỏ qua chi phí sự cố/rò dữ liệu, nhưng một thiết kế tạo hàng tỷ key riêng cũng có thể gây availability/recovery failure. Cần đo **p95/p99 latency, key usage, restore success, rotation backlog và độ rộng privilege**, không tối ưu đơn chiều.

## 25. Kiểm thử: chứng minh tách key đúng và rotation không làm mất dữ liệu

Không nên tuyên bố key separation hoàn tất chỉ vì có ba key IDs, hoặc rotation thành công chỉ vì API `RotateKey` trả trạng thái thành công. Test cần chứng minh:

- Dữ liệu hợp lệ **vẫn decrypt và kiểm tra integrity** sau rotation hoặc restore.
- Caller ít quyền **không thể dùng key ngoài tenant/purpose hoặc vượt operation**.
- Dữ liệu/metadata giả hoặc bị tráo **không được giải mã dưới context sai**.
- Writer/reader/worker ở nhiều version hoạt động theo contract trong khi migrate.
- Key cũ **không còn được dùng để ghi mới** sau switch và được retire an toàn theo policy.
- Tất cả access/side effects không hợp lệ đều bị chặn, không có plaintext fallback.

### 25.1. Ma trận kiểm thử mật mã và IAM

| # | Test | Kỳ vọng để PASS |
|---|---|---|
| 1 | Encrypt/decrypt document A bằng đúng DEK và AAD | Plaintext khôi phục đúng, tag valid |
| 2 | Thay một byte ciphertext | Decrypt/tag verification thất bại, không sử dụng plaintext |
| 3 | Thay authentication tag | Integrity failure, không trả nội dung |
| 4 | Dùng AAD của document B với ciphertext A | Authentication failed, không tự thử AAD khác |
| 5 | Đổi `tenant_id` trong metadata sang B | Không được truy cập/decrypt nhờ metadata tự khai |
| 6 | Chọn `kek_ref` ngoài allowlist key namespace | Không cho dùng key ngoài scope, không dò thử mọi key |
| 7 | Dùng nonce trùng theo điều kiện test mode | Test invariant/phát hiện lỗi generator; không phát hành ciphertext trái mode |
| 8 | Gửi algorithm identifier yếu hoặc không được hỗ trợ | Decoder từ chối, không downgrade |
| 9 | Document reader A gọi `Decrypt` với KEK B | IAM/KMS hoặc service PEP từ chối theo phạm vi |
| 10 | Document writer có quyền tạo key thử `Sign` JWT | Không có signing capability |
| 11 | Auth issuer thử unwrap DEK tài liệu | Không có quyền data-decrypt |
| 12 | Rotation worker thử sửa key policy | Không thể dùng runtime role thay policy |
| 13 | Key administrator thử đọc plaintext customer | Không có quyền content theo cấu trúc đã chọn |
| 14 | Staging workload dùng key production | Không được chấp nhận |
| 15 | Export worker xử lý job tenant B ngoài quyền | Không có KMS usage hoặc object result trái scope |
| 16 | HMAC secret partner A dùng để giả message partner B | Verification thất bại khi key scope đúng |
| 17 | JWT token hợp lệ với unknown/untrusted `kid` | Không tải trust anchor do token chỉ định tùy ý |
| 18 | JWKS quay K1→K2 và token K1 hết hạn | Token mới K2 hợp lệ; K1 được rút theo policy |
| 19 | Signing K1 nghi lộ, verifier còn cache K1 | Hệ thống cập nhật revoke/trust theo incident plan |
| 20 | Worker mất KMS access | Không chuyển sang key hard-code, chế độ plaintext hoặc admin role |

### 25.2. Ma trận rotation, storage và recovery

| # | Test | Kỳ vọng để PASS |
|---|---|---|
| 21 | New writes sau khi switch v7→v8 | Mọi writer được chỉ định dùng v8, không dùng v7 |
| 22 | Reader load ciphertext v7 trong overlap | Decrypt được theo đúng key/context và role hợp lệ |
| 23 | Rewrap DEK từ KEK v7 sang v8 | Dữ liệu decrypt đúng, ciphertext payload không đổi theo mode rewrap |
| 24 | Re-encrypt với DEK mới | Ciphertext/tag/nonce/metadata phù hợp; plaintext và bất biến giữ đúng |
| 25 | Rewrap job chạy hai lần | Không double-migrate làm sai metadata; trạng thái idempotent |
| 26 | Hai worker đồng thời rewrap một object | Version guard chặn stale overwrite |
| 27 | User cập nhật document trong lúc re-encrypt | Không mất update, không mix ciphertext cũ với metadata mới |
| 28 | KMS timeout giữa rewrap và metadata commit | Record vẫn ở một trạng thái decrypt được hoặc phục hồi được; retry an toàn |
| 29 | Một object có wrapped DEK hỏng/corrupt | Object được cách ly, job báo thất bại, không bỏ qua integrity |
| 30 | Key v7 disabled trước khi migration xong | Test phát hiện dependency; không tuyên bố rotation DONE |
| 31 | Restore backup cũ với encrypted DEK version cũ | Khôi phục đúng theo quyền restore, không làm rộng ACL |
| 32 | Object version history còn tham chiếu v7 | Catalog không bỏ sót; retention/retirement hợp lệ |
| 33 | Multi-region failover khi v8 chưa sẵn | Không chuyển sang key tùy ý hoặc plaintext; lỗi có kiểm soát |
| 34 | Thu hồi credential rotation worker giữa job | Không còn quyền tiếp tục operation trái chính sách |
| 35 | KMS audit export/logging | Không có raw key, DEK, plaintext, session token |
| 36 | Test crypto-erasure theo phạm vi đã được phê duyệt | Không key copy/bản sao ngoài policy; không xóa nhầm dữ liệu phải giữ |
| 37 | Restore diễn ra sau tenant offboard | Không khôi phục grant/session cũ ngoài current policy |
| 38 | Key alias đổi nhưng stored key version không đổi | Reader vẫn chọn đúng material, không đọc nhầm object |
| 39 | Dữ liệu format legacy không hỗ trợ | Không chạy decrypt ở mode yếu không được phê duyệt |
| 40 | Workload tạo operation hợp lệ mới | Được phép encrypt/decrypt theo đúng key/resource và audit |

**Không chạy thử xóa thật production key hoặc làm lộ private key để kiểm thử.** Dùng key/test dataset riêng, isolated accounts/roles, bản backup kiểm soát, giả lập lỗi KMS và quy trình phê duyệt như production. Một ca kiểm thử cắt quyền KMS trên tài sản thật có thể gây outage hoặc mất dữ liệu.

### 25.3. Đặc tả kiểm thử rewrap có concurrency

```text
TEST: rewrap-keeps-data-readable-and-avoids-stale-overwrite
Given:
  Object D, tenant A, content_version=13, crypto_version=4.
  Ciphertext C13 được AEAD-encrypt bởi DEK_1.
  DEK_1 được wrapped dưới KEK_v7.
  Tenant A đã activate KEK_v8; decrypt v7 còn được cấp cho job.
When:
  1. Rotation worker đọc metadata crypto_version=4.
  2. Một writer khác cập nhật D hoặc rewrap trước và commit version mới.
  3. Worker thử rewrap DEK_1 v7->v8 rồi conditional update version=4.
Then:
  - Conditional update không ghi đè version mới.
  - Worker reload/skip/retry có kiểm soát.
  - D luôn có một cặp wrapped DEK + keyRef + context nhất quán.
  - Reader được ủy quyền decrypt nội dung hiện hành đúng AAD.
  - Reader không được ủy quyền hoặc tenant B không thể decrypt D.
Evidence:
  - Object metadata/version, encryption tags,
    KMS operation audit, DB rows, rotation job state,
    key policy, API authorization logs.
PASS:
  - Không mất dữ liệu, không plaintext fallback, không cross-tenant side effect.
```

### 25.4. Test incident key-compromise

```text
TEST: revoked-service-credential-does-not-become-key-admin
Given:
  Worker W có quyền decrypt data key trong cell A theo job scope.
  Token/credential W bị đánh dấu compromised.
When:
  - Thử gọi KMS bằng credential bị revoke.
  - Thử gọi key-policy update hoặc decrypt tenant B bằng role W.
Expected:
  - Các hành động ngoài scope hoặc sau revoke bị từ chối theo contract.
  - Không có grant IAM mới, key export hoặc plaintext object B.
  - Không có fallback sang `global-service-key`.
  - Audit ghi principal, key reference, reason code; không có secret.
  - Job hợp lệ khác được xử lý bằng identity/plan không bị compromise.
```

### 25.5. Test restore là điều kiện để retire key

Trước khi đánh dấu `v7 retired`, hãy kiểm tra một tập backup/archive theo retention thực tế, bao gồm object version cũ và vùng DR. Một thống kê “zero old keys in live database” **không đủ** nếu backup còn dùng v7. Sau đó mới áp dụng phương án disable/delete được phê duyệt, có rollback hoặc chứng cứ recovery phù hợp. Với **key bị lộ**, quyết định giữ key cũ phải ưu tiên containment và không được tự động coi là an toàn chỉ vì restore còn phụ thuộc.

## 26. ADR minh họa: phân tách khóa và chiến lược rotation

**Bối cảnh:** Document SaaS dùng một `MASTER_SECRET` cho token, object encryption và backup; worker có quyền decrypt rộng. Khách hàng yêu cầu giới hạn blast radius giữa tenant, rotate theo lịch và xử lý sự cố KEK mà không mất dữ liệu còn trong retention.

| Hạng mục ADR | Nội dung |
|---|---|
| **Tên** | Phân tách key purpose và áp dụng envelope encryption có version |
| **Tài sản** | Customer documents, wrapped DEKs, KEKs, token signing keys, backup, API keys |
| **Threat model** | Worker RCE, storage snapshot lộ, operator IAM lạm quyền, metadata tampering, KMS outage, rotate lỗi |
| **Bất biến** | Một sự cố key trong scope A/purpose P không tự mở quyền tất cả tenant/purpose; không plaintext fallback; không mất dữ liệu trong retention |
| **Phương án A** | Giữ một MASTER_SECRET, dùng các prefix trong code, đổi biến theo lịch |
| **Phương án B** | Key độc lập theo purpose/environment và tenant/cell, DEK theo object, KEK KMS, PEP theo resource, policy riêng cho signer/backup |
| **Phương án C** | BYOK/HYOK hoặc per-object customer-controlled key cho mọi dữ liệu ngay lập tức |
| **Quyết định minh họa** | Chọn B làm baseline; đánh giá C khi có yêu cầu khách hàng/threat model và năng lực vận hành rõ |
| **Rationale** | Giảm reuse sai, hạn quyền KMS, rotation có phạm vi và recovery theo key version |
| **Key boundaries** | Token signing riêng; webhook HMAC per partner; documents KEK theo tenant/cell; backup KEK riêng; workload roles không có key admin |
| **Crypto format** | AEAD được duyệt, nonce theo mode, AAD tenant/resource/purpose, key ID/version và wrapped DEK có integrity |
| **Rotation** | New writes dùng key mới, old reads trong thời hạn được duyệt, rewrap cho scheduled KEK; re-encrypt nếu DEK/format đổi hoặc incident yêu cầu |
| **Revocation** | Key usage grants/session thu hồi; key old decrypt-only/disable theo policy, không tự re-enable khi lỗi |
| **Recovery** | Backup inventory, thử restore encrypted data + metadata, key version trong retention, DR role riêng |
| **IAM/SoD** | Key admins không có quyền content mặc định; runtime role không sửa key policy; thao tác xóa qua approval |
| **Failure policy** | KMS timeout, unknown key, bad tag, wrong AAD, authorization denied đều không tạo protected plaintext |
| **Migration** | Catalog keys/objects, conditional metadata updates, checkpoint/idempotency, progress metrics, old-version accounting |
| **Trade-offs** | KMS calls, chi phí key per tenant, metadata/versioning, latency, cache risk, migration I/O, restore complexity |
| **Bằng chứng** | Cross-tenant key usage, key purpose isolation, rewrap/re-encrypt, AAD tamper, stale write, restore, signer rollover |
| **Rủi ro còn lại** | Key admin tối cao, compromised process được phép decrypt, DEK cache, root compromise, bản sao cũ, policy bug |
| **Owners** | Security architecture, PKI/KMS, document domain, data/storage, IAM, SRE/DR và compliance |
| **Review triggers** | Tenant isolation tăng, BYOK yêu cầu, data retention đổi, KMS provider/region thay, key compromise hoặc rotation failures |

### 26.1. Vì sao “nhiều tên khóa từ một biến secret” không đủ?

Nếu các key được tạo bằng cách nối tên hoặc hash tùy tiện từ cùng `MASTER_SECRET` nằm trong mọi process, worker RCE vẫn có thể lấy root và tạo mọi key. Phân tách purpose bằng HKDF chuẩn có giá trị mật mã trong một số giao thức, nhưng **không tạo isolation giữa process** nếu root được phát đại trà. B cần thực thi cả **key custody và quyền sử dụng**.

### 26.2. Vì sao không chọn per-object KMS key ngay?

Một key KMS riêng cho mỗi object có thể làm policy, quota, rotation và recovery phức tạp hơn lợi ích trong một số workload. DEK theo object được wrapped dưới KEK scoped thường là mô hình phù hợp; nếu một đối tượng có phân loại đặc biệt hoặc yêu cầu customer-controlled key, có thể xét key độc lập hơn.

### 26.3. Kế hoạch chuyển đổi từng giai đoạn

```text
Phase 1: Classify data, discover secrets, key uses, owners, dependencies.
Phase 2: Separate token signer, webhook MAC, backup and document purposes.
Phase 3: Introduce KMS/IAM and versioned envelope-encryption metadata.
Phase 4: New writes use DEKs + KEKs; protect readers with dual-version support.
Phase 5: Migrate old ciphertext via approved decrypt-and-reencrypt.
Phase 6: Test restore, old token/webhook compatibility and multi-region DR.
Phase 7: Remove shared MASTER_SECRET from workloads and old credentials.
Phase 8: Retire old material after dependency and incident-risk assessment.
```

Đối với dữ liệu cũ dùng một `MASTER_SECRET` trực tiếp, **rewrap DEK không thể thay được việc re-encrypt** nếu trước đó không tồn tại DEK tách biệt. Cần một migration có thể giải mã bản cũ trong một vùng được phê duyệt, tạo DEK/key metadata mới, mã hóa lại, kiểm tra integrity và dọn bản cũ theo retention.

## 27. Bài tập thực hành: thiết kế key separation và rotation cho Data Platform

Xét một nền tảng phân tích giao dịch gồm ba tenant:

```text
Browser -> Gateway -> Analytics API -> Shared Metadata DB
                                 |
                                 +-> Object Storage: encrypted datasets
                                 +-> Search/Vector Index
                                 +-> Job Queue -> Export Worker -> Result Bucket
                                 +-> KMS/Secret Service

Partner Webhook -> Ingestion Service
Identity Provider -> JWT Signing Service
Operator / CI-CD -> IAM / KMS / Policy / Deployment
Backup Service -> Archive + DR Region
```

Trạng thái hiện tại:

1. Một `MASTER_SECRET` nằm trong config của API, worker, webhook service và auth signer.
2. Documents và exports đều được mã hóa trực tiếp bằng cùng key; không có DEK, không lưu key version trong object.
3. Tenant A và B dùng chung bucket; object key prefix là tenant ID do client truyền.
4. Report worker có `kms:Decrypt` trên mọi key và được sửa KMS policy.
5. JWT có `kid` nhưng verifier lấy URL key từ header do token tự khai.
6. Webhook partner A và B có cùng HMAC key; không có timestamp/nonce replay protection.
7. Metadata chứa `tenant_id`, nhưng một endpoint cho phép `PATCH` field này.
8. Encryptor dùng AES-GCM, nonce được tạo từ một counter chỉ nằm trong memory; khi restart counter lại về 0.
9. Đã có KMS KEK mới nhưng team chỉ đổi alias rồi tuyên bố mọi object đã “rotated”.
10. Rotation worker load object v7 rồi blind-save metadata; nếu user cập nhật đồng thời, wrapped key có thể sai phiên bản.
11. Old backups còn chứa ciphertext dưới master key; chưa có restore rehearsal.
12. Key của export có thể bị log trong debug; object results được phát bằng signed URLs dài hạn.
13. Khi KMS timeout, worker chuyển sang plaintext export để “không trễ SLA”.
14. Support agent có thể đọc data của mọi tenant qua export job, vì mạng là nội bộ.
15. KMS audit chỉ có key ID, thiếu workload principal/operation correlation.
16. CI/CD role có quyền cấp IAM, sửa key policy, tắt audit và xóa key production mà không có bước review.

### 27.1. Nhiệm vụ phân tích

1. **Phân loại tài sản và key purpose:** Tách encryption of documents, result exports, backups, JWT signature, webhook MAC, TLS/mTLS credentials và audit integrity.
2. **Xác định trust boundaries:** Browser/API, worker, KMS, object storage, IdP, partner webhook, backup/DR và control plane.
3. **Thiết kế key scope:** Chọn KEK per tenant hay per cell, DEK per object/batch, tách production/staging và backup purpose; giải thích trade-offs.
4. **Thiết kế data record:** Mô tả keyRef/version, wrapped DEK, AEAD nonce, tag, AAD schema và resource metadata trusted.
5. **Sửa nonce lifecycle:** Làm sao tránh reuse với cùng key khi nhiều writer, restart hoặc retry?
6. **Sửa authorization:** Principal/user/worker nào được decrypt dataset nào, ai được tạo grant và ai được rotate key?
7. **Chọn migration từ legacy:** Vì sao cần decrypt-and-reencrypt trực tiếp dữ liệu từng dùng MASTER_SECRET; làm sao thử từng lô và rollback an toàn?
8. **Chọn rotation chuẩn:** Với dữ liệu mới theo envelope encryption, phân biệt KEK rewrap, DEK re-encrypt và signer/webhook rollover.
9. **Thiết kế concurrency:** Dùng crypto metadata version guard, idempotent rotation job và khả năng resume khi worker crash.
10. **Xử lý backup:** Inventory key references cũ, restore rehearsal, quyền DR và retention trước khi retire key.
11. **Thiết kế incident response:** Nếu `MASTER_SECRET` bị lộ, cần thay token trust, webhook MAC, data encryption, worker/CI-CD credential và kiểm tra bản sao như thế nào?
12. **Thiết kế key IAM/SoD:** Không cho worker sửa policy; không cho key administrator thường nhật decrypt dữ liệu khách hàng.
13. **Thay fail-open:** Khi KMS timeout/unknown key/tag mismatch, xử lý trạng thái job mà không xuất plaintext.
14. **Thiết kế observability:** Metrics writer còn dùng key cũ, KMS denied, rotation backlog, object corrupt, restore success và policy drift.
15. **Viết test:** Tối thiểu 10 kiểm thử phủ định và 5 kiểm thử hợp lệ, gồm wrong tenant, wrong purpose, nonce reuse, key ID injection, stale rewrap, backup restore, signer rollover, KMS timeout.
16. **Viết ADR:** So sánh một shared master key, tách purpose + envelope encryption, per-tenant BYOK và cách chuyển đổi không gây mất dữ liệu.

### 27.2. Khung giải đáp

| Vấn đề | Hướng xử lý |
|---|---|
| Một `MASTER_SECRET` cho mọi protocol | Key độc lập theo purpose; signer/webhook/data/backup tách material và IAM |
| No DEK ở dữ liệu cũ | Migration bằng giải mã hợp lệ rồi AEAD-encrypt bằng DEK mới, wrapped bởi KEK scoped |
| Tenant key bị client chọn | Resource owner/tenant từ metadata có thẩm quyền + PEP trước khi chọn key |
| Worker global decrypt/policy admin | Runtime role chỉ key usage theo job/cell; control-plane role riêng và review |
| Nonce reset sau restart | Thay generator/coordination theo mode với uniqueness guarantee; test collision/failover |
| Alias đổi nhưng dữ liệu cũ | Lưu version thực; xác định old refs; rewrap hoặc re-encrypt theo vật liệu thực |
| Metadata blind-save | Conditional update theo object/tenant/cryptoVersion, checkpoint và idempotency |
| Backup dưới key cũ | Inventory và restore test trước retire; quyết định incident khác scheduled rotation |
| JWKS `kid` injection | Verifier chỉ chọn từ trust store của issuer/audience hợp lệ, giới hạn thuật toán |
| Webhook shared secret | Tách secret per partner, overlap có hạn, timestamp/message ID chống replay |
| KMS timeout -> plaintext | Chặn protected action, retry/backpressure an toàn, không downgrade |
| Support đọc mọi tenant | Workload identity và ticket/tenant/resource authorization độc lập với khả năng decrypt |
| IAM admin tự cấp quyền | Least privilege, separation of duties, approvals, giám sát và audit control plane |

### 27.3. Ví dụ bảng key policy sau khi thiết kế lại

```text
Role document-api-prod-cell1:
  may generate/wrap for approved document KEK in cell1
  may decrypt only through authorized document use cases
  cannot sign JWT or manage key policy

Role export-worker-prod-cell1:
  may unwrap permitted document/result keys under bounded job scope
  cannot read unrelated cell data or create IAM grants

Role auth-issuer-prod:
  may sign tokens with auth signing key, not decrypt customer documents

Role backup-restorer:
  may restore approved archives through separately audited workflow
  cannot bypass customer data authorization casually

Role key-admin:
  may request/approve rotation and policy changes according to SoD
  cannot routinely obtain plaintext document content
```

**Nhận xét:** Policy ví dụ là **hợp đồng logic**; một KMS có thể không biết `job scope` nghiệp vụ. Khi đó application service/PEP và workload role phải phối hợp để bảo đảm chỉ tài nguyên được phê duyệt mới tới KMS. Không ghi policy đẹp mà không kiểm tra **effective permissions** thực tế.

### 27.4. Câu hỏi nâng cao

Một worker có thể decrypt DEK của tenant A, rồi được cấp khả năng đọc ciphertext của tenant B qua lỗi storage. Nếu A và B dùng cùng KEK cell-1, liệu key separation đã bảo vệ đầy đủ chưa? **Chưa chắc.** Nếu worker có quyền unwrap cùng KEK, phải xét AAD/resource binding, application PEP và IAM/storage segmentation. Nếu cần cô lập trước một process bị chiếm, per-tenant KEK và quyền theo tenant, hoặc kiến trúc chia cell/worker hẹp, có thể giảm blast radius hơn.

Một trường hợp khác: Toàn bộ wrapped DEKs cũ đã rewrap sang KEK mới, nhưng attacker có KEK cũ và backup ciphertext cũ. Có thể tuyên bố mọi dữ liệu cũ đã được bảo vệ khỏi attacker không? **Không.** Rewrap không xóa bản sao mà attacker đang giữ; cần đánh giá compromise và bản sao độc lập.

## 28. Checklist kiến trúc và vận hành

- [ ] Đã thống kê các secret và key usages, không có master secret dùng trực tiếp cho nhiều protocol ngoài thiết kế được đánh giá?
- [ ] Có key ownership, purpose, algorithm, material/version và lifecycle/retention rõ?
- [ ] Encryption key, HMAC key, signing key, TLS key và backup key được tách theo nhu cầu/trust boundary?
- [ ] Có phân biệt DEK, KEK, root/master key, key ID, alias và wrapped DEK?
- [ ] Key separation theo tenant/cell/environment/classification có threat model và trade-off rõ?
- [ ] Production/staging/test không tái sử dụng key material hoặc quyền trái chính sách?
- [ ] Root/KDF material không được phát cho workload chỉ cần khóa con?
- [ ] Nếu dùng HKDF/KDF, nhãn purpose/tenant/version không mơ hồ, thực thi bằng thư viện chuẩn?
- [ ] Không dùng password/raw hash của mật khẩu trực tiếp như key có entropy cao?
- [ ] Có AEAD được duyệt, nonce uniqueness/limits theo mode, authentication tag và xử lý lỗi integrity an toàn?
- [ ] AAD/encryption context được ràng buộc với resource/tenant/purpose từ nguồn tin cậy?
- [ ] KMS encryption context không chứa secret hoặc PII thừa và không bị coi là AuthZ độc lập?
- [ ] KeyRef/algorithm/AAD schema có version, allowlist và quy tắc chọn trusted metadata?
- [ ] Key ID từ client không thể khiến service decrypt ngoài scope hoặc dò thử mọi key?
- [ ] Caller được xác thực và phân quyền action/resource trước khi gọi KMS giải mã?
- [ ] KMS/IAM role được hạn theo principal, key resource, operation, purpose và context phù hợp?
- [ ] Key administrators và runtime key users có quyền riêng, không có self-grant tùy ý?
- [ ] Workload bị compromise không tự đọc được key của mọi tenant hoặc ký token issuer?
- [ ] DEK plaintext tồn tại trong memory theo scope/thời gian hạn chế; cache có TTL và invalidation đúng?
- [ ] Log, traces, events, queue, image và crash dumps không chứa raw key, DEK, private key hoặc secret?
- [ ] Có quy trình issue, activate, switch writes, decrypt/verify-old, retire, disable và destroy key?
- [ ] Đã phân biệt scheduled rotation và rotation do key compromise, không giữ old key bất chấp rủi ro?
- [ ] `RotateKey` hay đổi alias không được ghi nhận là data re-encryption khi thực tế chưa làm?
- [ ] Rewrap chỉ thay wrapping của DEK, không bị tuyên bố đã đổi data DEK hoặc ciphertext?
- [ ] Khi DEK/format/AAD bị thay hoặc compromised, có phương án re-encrypt phù hợp?
- [ ] Những dữ liệu cũ mã hóa trực tiếp bằng master secret có migration decrypt-and-reencrypt riêng?
- [ ] New writes chỉ dùng key active được duyệt; writer legacy bị ngăn dùng key cũ vô hạn?
- [ ] Old reads được giữ hoặc chặn theo mục tiêu dữ liệu/incident, có TTL/retirement conditions?
- [ ] Metadata update có OCC/conditional write, không blind-save khi concurrency hoặc retry?
- [ ] Rotation job idempotent, checkpoint được, có thống kê success/conflict/failure và quarantine object corrupt?
- [ ] Key cũ không disable/delete chỉ dựa vào số object live nếu còn backup/archive/version history?
- [ ] Có restore rehearsal và recovery role riêng cho dữ liệu thuộc retention, kể cả legacy format?
- [ ] Multi-region/DR key material, identity, policy, replication và data residency được kiểm chứng?
- [ ] Có kế hoạch khôi phục khi KMS/key store outage mà không xuất plaintext hoặc tự nâng quyền?
- [ ] Signing key rotation có trust/JWKS version, issuer/audience/algorithm validation và cache lifetime rõ?
- [ ] Signer private key bị lộ thì verifier rút trust theo incident plan, không giữ key cũ để ưu tiên login vô điều kiện?
- [ ] Webhook HMAC key được tách theo partner/purpose và có overlap/replay defense phù hợp?
- [ ] Cryptographic erasure được chứng minh xét key replicas, escrow, plaintext copies, backup và retention?
- [ ] KMS policy/grant/alias/change có approval, audit và drift detection?
- [ ] Không có `AccessDenied` → global admin, unknown key → thử mọi key, bad tag → trả plaintext?
- [ ] Test wrong key/purpose/tenant, AAD mismatch, tag tamper, nonce lifecycle, stale rewrap, signer rollover?
- [ ] Test trạng thái DB/object/queue/KMS/IAM thực tế, không chỉ KMS API trả `success`?
- [ ] Có bằng chứng luồng hợp lệ sau rotation, đọc dữ liệu cũ, restore/DR và hủy key theo phê duyệt?
- [ ] ADR ghi threat model, phạm vi key, phương án rotation, ownership, hiệu năng, residual risks và điều kiện review lại?

## 29. Tổng kết: phân tách để giới hạn tác động, xoay khóa để quản trị vòng đời

**Key separation** trả lời: *Vì sao một key chỉ nên bảo vệ đúng dữ liệu, đúng mục đích, đúng tenant/trust domain và đúng loại thao tác?* **Key rotation** trả lời: *Làm thế nào thay khả năng mã hóa/ký/xác thực mà không tự làm mất dữ liệu hợp lệ hoặc giữ đường truy cập cũ quá lâu?*

```text
Verified principal + resource authorization
    -> Resolve trusted tenant/purpose/data classification
    -> Select authorized KMS key/reference
    -> Generate/unwrap DEK under key usage policy
    -> AEAD encrypt/decrypt with nonce + authenticated context
    -> Store ciphertext, wrapped DEK, format/key metadata version
    -> Rotate new writes and migrate old material safely
    -> Verify restore, revocation, logs, data copies, residual risks
```

Để áp dụng đúng:

1. **Không tái dùng một shared secret cho encrypt, HMAC, token signing, backup và workload authentication** chỉ vì thuận tiện.
2. **Không chỉ đổi tên key.** Phải phân biệt key alias, material version, rewrap, re-encrypt và điều kiện chấp nhận old key.
3. **Không đồng nhất mã hóa với authorization.** Một KMS key có thể được bảo vệ vật lý nhưng một service có quyền `Decrypt` vẫn có thể bị lạm dụng nếu PEP hoặc IAM quá rộng.
4. **Không xóa key theo cảm tính.** Backup, archive, object versions, data retention và DR có thể còn phụ thuộc key cũ; key compromise có thể buộc hạn chế quyền nhanh hơn kế hoạch scheduled rotation.
5. **Không coi rotation là hoàn tác rò rỉ.** Attacker giữ key/ciphertext/plaintext cũ không bị mất khả năng đã có chỉ vì hệ thống phát key mới.
6. **Đo kết quả thực:** Không rò cross-tenant, không plaintext fallback, không mất dữ liệu sau migration, không writer dùng key cũ ngoài hạn, và restore thành công dưới quyền được phê duyệt.

Các nguyên tắc secure design hỗ trợ nhau: **least privilege** hạn KMS/IAM operations; **secure defaults** không cho decrypt khi thiếu nguồn/metadata/quyền; **defense in depth** kết hợp application PEP, KMS, AEAD, isolation và audit; **fail secure** chặn plaintext fallback khi KMS lỗi; **separation of duties** bảo vệ key control plane; **attack surface reduction** giảm nơi tồn tại plaintext key, secret copies và quyền wildcard.

**Điểm cần nhớ:** *Key separation* **giảm phạm vi tác động khi một khóa, service hoặc trust domain bị xâm phạm**; *key rotation* **thay material/phiên bản và thu hồi khả năng sử dụng theo một vòng đời có kiểm soát**. Hai nguyên tắc chỉ thực sự bảo vệ dữ liệu khi key material, quyền sử dụng, bản mã, metadata, phiên bản cũ, backups và tác vụ khôi phục đều được thiết kế nhất quán. **Tách mục đích, giới hạn quyền, quản trị phiên bản và kiểm thử restore** là những bằng chứng quan trọng hơn một nút “Rotate” hay trạng thái “Encryption enabled” trên dashboard.
