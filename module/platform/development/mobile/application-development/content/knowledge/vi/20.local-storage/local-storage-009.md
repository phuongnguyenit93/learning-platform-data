# Mã hóa dữ liệu nhạy cảm và quản lý khóa

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Nhận diện **dữ liệu nhạy cảm** trong ứng dụng Android/iOS, từ token, ảnh, hồ sơ cá nhân đến bản nháp ngoại tuyến, metadata và tệp tạm.
2. Lập **threat model** và giải thích đúng phạm vi bảo vệ của app sandbox, mã hóa toàn thiết bị, mã hóa ở tầng ứng dụng, TLS và phân quyền backend.
3. Phân biệt **mã hóa bảo mật thông tin**, **kiểm tra toàn vẹn**, **hash**, **MAC**, **chữ ký số**, **mã hóa dữ liệu khi truyền** và **mã hóa khi lưu**.
4. Dùng thuật toán **AEAD** như AES-GCM đúng nguyên tắc nonce/IV, authentication tag và AAD; nhận biết sai lầm tái sử dụng nonce hoặc tự chế hệ mật mã.
5. Thiết kế **key lifecycle**: sinh, bảo vệ, dùng, xoay vòng, khôi phục, hủy, và liên kết khóa với tài khoản, thiết bị và bản dữ liệu.
6. Áp dụng **Android Keystore** cho khóa mã hóa không xuất trực tiếp ra ứng dụng; đánh giá user authentication, backup, khóa bị mất và Android file-based encryption.
7. Áp dụng **iOS Keychain**, **File Protection**, **CryptoKit** và hiểu giới hạn của **Secure Enclave** theo nhu cầu tiền cảnh/tác vụ nền.
8. Bảo vệ Room/SQLite, ảnh, cache, tệp tạm, outbox ngoại tuyến, attachment, backup và các đường chia sẻ dữ liệu.
9. Thiết kế **envelope encryption**, format dữ liệu có phiên bản và quá trình rotation có khả năng phục hồi sau mất điện/process death.
10. Kiểm thử khôi phục backup, thiết bị bị khóa, đổi tài khoản, mất khóa, ciphertext bị sửa, nonce uniqueness, concurrency và khả năng đồng bộ ngoại tuyến.
11. Phân biệt **lưu trữ an toàn** với **ủy quyền truy cập**: giải mã được trên thiết bị không tự chứng minh có quyền xem dữ liệu server.
12. Hoàn thành bài tập tình huống có sơ đồ, bảng phân loại, ví dụ Kotlin/Swift và checklist phát hành.

**Phạm vi mô-đun:** Bài thuộc chương **Lưu trữ cục bộ** của **MOBILE_APPLICATION_DEVELOPMENT**, gắn với thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, SDK gốc, vòng đời, quyền, offline storage và background work. Không có ghi chú đặc biệt bổ sung. Các khóa, file và ID được nêu là ví dụ, **không phải secret thật**.

**Ứng dụng xuyên suốt:** **FieldReports** cho phép nhân viên tạo biên bản hiện trường, chụp ảnh, lưu nháp offline và đồng bộ về máy chủ. Một thiết bị có thể đăng nhập nhiều tài khoản/tenant; báo cáo và ảnh có thể chứa dữ liệu cá nhân hoặc thông tin công trình nhạy cảm.

## 1. Tình huống: cơ sở dữ liệu nằm trong sandbox nhưng dữ liệu vẫn rò rỉ

Một nhóm phát triển lưu trên điện thoại:

- Access token để gọi API, refresh token để làm mới phiên.
- Bản nháp gồm tên người liên hệ, địa điểm, mô tả sự cố.
- Ảnh hiện trường kèm metadata.
- Database Room/SQLite cùng WAL/journal.
- File tạm khi nén ảnh và tạo PDF.
- Hàng đợi upload ngoại tuyến.
- Cache HTTP và thumbnail.

Nhóm kết luận: “Đã lưu vào thư mục riêng của app, Android/iOS tự mã hóa thiết bị, vậy không cần xem xét gì thêm.”

Kết luận đó **chưa đủ**. Dữ liệu có thể xuất hiện ở:

1. Backup/restore và thiết bị mới.
2. File export, share sheet, clipboard, notification hoặc widget.
3. Cache đã giải mã, ảnh xem trước, log và crash reports.
4. Thiết bị đã mở khóa, bị root/jailbreak hoặc tiến trình app bị xâm phạm.
5. SQLite WAL/journal và tệp staging không nằm trong đường xử lý chính.
6. Phiên tài khoản B dùng lại cache của A.
7. Mã hóa bằng key hardcode trong APK/IPA hoặc lưu cạnh ciphertext.

**Câu hỏi trọng tâm:** Cần bảo vệ **dữ liệu gì, trước mối đe dọa nào, trong thời điểm nào, bằng khóa do ai quản lý**, đồng thời không khiến người dùng mất dữ liệu khi thiết bị đổi hoặc khóa bị thu hồi.

## 2. Lập danh mục và phân loại dữ liệu trước khi mã hóa

| Nhóm | Ví dụ | Mức nhạy cảm gợi ý | Hướng xử lý |
| --- | --- | --- | --- |
| Credential | Refresh token, API secret theo phiên, private key | Rất cao | Hạn chế lưu; Keychain/Keystore hoặc mô hình bao khóa tương ứng |
| Nội dung nghiệp vụ | Report offline, hồ sơ người liên hệ, ghi chú kỹ thuật | Cao | Phân loại theo tenant; mã hóa dữ liệu lưu và phân quyền |
| Media | Ảnh, video, PDF, thumbnail, EXIF/location | Cao nếu chứa thông tin riêng tư | Bảo vệ cả bản gốc, bản nén và file tạm |
| Metadata | Report ID, tenant, URL, tên file, kích thước, timestamp | Tùy ngữ cảnh; có thể nhạy cảm | Giảm lộ trong tên file/index/log |
| Dữ liệu công khai | Cấu hình UI không nhạy cảm, localization | Thấp | Không nhất thiết mã hóa thêm |
| Outbox | Pending command, payload, attachment ID và retry state | Có thể cao | Lưu bền vững, account-scoped, tránh plaintext |
| Telemetry | Error type, operation ID, kết quả sync | Tùy loại | Log tối thiểu, không log token/payload |
| Dữ liệu dẫn xuất | OCR text, tìm kiếm, embeddings, ảnh preview | Cùng hoặc nhạy hơn nguồn | Kế thừa chính sách bảo vệ của dữ liệu gốc |

### 2.1. Không phải mọi byte đều cần thêm một lớp mã hóa riêng

Nếu dữ liệu hoàn toàn công khai, không có yêu cầu riêng về bảo mật, mã hóa ở tầng ứng dụng có thể làm tăng độ phức tạp mà không cải thiện đáng kể rủi ro.

Nếu dữ liệu **chỉ nên tồn tại trên server**, giải pháp tốt nhất có thể là **không tải/lưu cục bộ**. Mã hóa không làm dữ liệu đã lưu biến mất khỏi backup, cache hay process memory.

### 2.2. Tài sản cần bảo vệ

Ngoài dữ liệu, liệt kê:

- **Khóa mã hóa** và khả năng sử dụng khóa.
- **Token phiên** và quyền API.
- **Định danh tài khoản và tenant**.
- **Bảng ánh xạ khóa–dữ liệu** và key version.
- **Metadata trạng thái mã hóa/migration**.
- **Tính toàn vẹn**: biết ciphertext hoặc AAD bị sửa.
- **Khả dụng**: có thể khôi phục dữ liệu sau restore/key loss nếu chính sách yêu cầu.

## 3. Threat model: mã hóa ở trạng thái nào, chống đối tượng nào?

| Kịch bản | Điều có thể bị lộ | Biện pháp thích hợp | Giới hạn |
| --- | --- | --- | --- |
| Máy mất khi đã khóa | File, backup hoặc chip lưu trữ | OS data protection + key access policy + mã hóa app nếu cần | Không thay quản trị khóa và backup |
| Sao chép app data / backup | SQLite, media, preferences | AEAD + KEK không có trong bản backup hoặc backup có bảo vệ riêng | Có thể không khôi phục được nếu mất KEK |
| App đang mở khóa bị compromise | Plaintext trong RAM, khả năng gọi decrypt | Hardening, authz, hạn chế time-in-memory, defense in depth | At-rest encryption không ngăn được mọi tấn công runtime |
| Malware dùng API chia sẻ | URI, FileProvider, clipboard | Permission grants, share policy, không export bí mật | Không thể bảo vệ file đã được chia sẻ hợp lệ khỏi bên nhận |
| Network interception | Nội dung khi đồng bộ | TLS và xác minh endpoint | TLS không bảo vệ dữ liệu đã lưu trên máy |
| Token bị lộ | Credential có thể dùng để gọi API | Secure storage, token lifecycle, revocation, authz | Mã hóa DB không tự bảo vệ token ở log |
| Ransomware/thiết bị bị hỏng | Mất dữ liệu | Backup có chính sách khóa và recovery | Encryption không thay backup |
| Người khác dùng account B | Cache của account A | Account/tenant isolation, logout, server authz | Key chung mọi account dễ làm sai phạm vi |

**Quy tắc:** Hỏi “đang bảo vệ trước điều gì?” trước khi chọn AES, Keychain, user authentication hay mã hóa toàn database.

### 3.1. Những điều mã hóa lưu trữ không bảo đảm

- Không ngăn người dùng có quyền mở app **chụp ảnh màn hình**.
- Không tự chặn API backend trả tài nguyên sai quyền.
- Không xóa dữ liệu khỏi backup đã phát tán.
- Không bảo đảm bản plaintext trong RAM đã được zeroize.
- Không thay TLS hay certificate validation.
- Không ngăn phiên A bị render nhầm khi B đăng nhập.
- Không tự chống lỗi người dùng xóa key trước khi migration.
- Không bảo đảm mọi thao tác I/O đều atomic.

## 4. Bốn lớp bảo vệ cần phân biệt

~~~mermaid
flowchart TD
    DATA["Report / token / photo"] --> MIN["Giảm dữ liệu phải lưu"]
    MIN --> OS["OS sandbox + file/data protection"]
    OS --> APP["App-layer AEAD khi threat model cần"]
    APP --> KEY["Keystore / Keychain: bảo vệ key"]
    APP --> AUTH["Backend AuthN/AuthZ & session policy"]
    APP --> TRANSPORT["TLS khi đồng bộ"]
    APP --> LIFE["Backup, rotation, cleanup, recovery"]
~~~

**OS storage protection:** Hệ điều hành mã hóa các khu vực lưu trữ, điều chỉnh khả dụng theo thiết bị và trạng thái khóa. Phạm vi bảo vệ phụ thuộc platform/OS/configuration.

**App-layer encryption:** Ứng dụng mã hóa dữ liệu cụ thể bằng khóa của ứng dụng trước khi lưu vào file/DB. Có thể thêm lớp bảo vệ khi backup bị sao chép hoặc metadata cần phân vùng.

**Secure key storage:** Android Keystore, iOS Keychain và phần cứng bảo mật khi được hỗ trợ giúp kiểm soát khóa/credential. Chúng **không tự mã hóa mọi database** của app.

**Backend authorization:** Cấp quyền truy cập report khi đồng bộ/đọc từ server. Người dùng giải mã được bản cache A **không tự được phép** lấy mọi dữ liệu server.

### 4.1. Private storage không có nghĩa end-to-end encryption

Một app lưu vào thư mục private của Android hoặc sandbox iOS vẫn có thể lưu plaintext ở bên trong. Bảo vệ dựa trên OS, trạng thái khóa và quyền tiến trình. Nếu yêu cầu threat model cao hơn, bổ sung lớp mã hóa hợp lý và kiểm soát khóa.

## 5. Phân biệt mã hóa, hash, MAC và chữ ký số

| Cơ chế | Bảo vệ chính | Có thể khôi phục plaintext? | Ví dụ |
| --- | --- | --- | --- |
| **Encryption** | Tính bí mật | Có, với khóa phù hợp | AES-GCM |
| **AEAD** | Bí mật + kiểm tra tính xác thực/toàn vẹn ciphertext/AAD | Có nếu tag hợp lệ | AES-GCM, ChaCha20-Poly1305 |
| **Hash** | Dấu vân tay của dữ liệu, không có khóa | Không dùng để giải mã | SHA-256 |
| **HMAC** | Xác thực thông điệp bằng khóa đối xứng | Không | HMAC-SHA-256 |
| **Digital signature** | Xác thực bằng khóa riêng và kiểm tra với public key | Không giải mã nội dung | ECDSA, EdDSA theo profile |
| **KDF** | Dẫn xuất khóa từ nguồn có đủ entropy hoặc passphrase với tham số phù hợp | Không thay AEAD | HKDF, Argon2id/PBKDF theo trường hợp |

**Sai:** Dùng Base64, phép XOR tự chế, mã hóa tên trường hoặc SHA-256 của report làm “mã hóa”. Base64 chỉ là encoding; hash một chiều không giữ được nội dung cần đọc lại.

### 5.1. Mật khẩu người dùng không lưu như dữ liệu phải giải mã

Nếu server lưu password verifier, dùng **password hashing/KDF được thiết kế cho password** và salt/params phù hợp, không AES mã hóa password rồi lưu khóa ở cạnh. Ứng dụng mobile không cần tự lưu password người dùng nếu giao thức đăng nhập có thể dùng system browser, passkey hoặc token với lifecycle đúng.

## 6. AEAD: vì sao nên ưu tiên mã hóa có xác thực

Với AES-GCM, một bản ghi mã hóa gồm:

~~~text
Key K
Nonce/IV N
Plaintext P
Associated Data A (không nhất thiết bí mật)

Encrypt(K, N, P, A)
    → Ciphertext C + Authentication Tag T

Decrypt(K, N, C, A, T)
    → P nếu tag hợp lệ
    → lỗi nếu bất kỳ phần nào không khớp
~~~

**AAD (Additional Authenticated Data)** được xác thực nhưng không mã hóa. Nó có thể chứa account ID, tenant ID, loại record, schema/version để tránh ciphertext bị “chuyển nhầm” sang một ngữ cảnh khác.

### 6.1. Nonce/IV không phải secret

- Nonce có thể được lưu cùng ciphertext.
- Với AES-GCM thông dụng, IV **96 bit (12 byte)** và tag **128 bit** được sử dụng nhiều.
- Điều sống còn là **không tái sử dụng cùng nonce với cùng key** qua các phép mã hóa.
- Để provider an toàn tự tạo IV ngẫu nhiên khi hỗ trợ; hoặc dùng bộ sinh nonce được thiết kế với đảm bảo uniqueness.
- Không thay IV ngẫu nhiên bằng timestamp, reportId, số dòng hay counter có thể reset ngoài quy trình an toàn.
- Không dùng cùng key cho nhiều nơi tạo IV mà thiếu phối hợp nếu nguy cơ trùng trở nên đáng kể.

**Nonce reuse trong AES-GCM là lỗi bảo mật nghiêm trọng**, không phải chỉ gây ciphertext trùng lặp.

### 6.2. Không xử lý lỗi tag như plaintext rỗng

Sai:

~~~text
try decrypt()
catch any error:
    return emptyReport()
~~~

Điều này che giấu key mismatch, dữ liệu bị sửa hoặc migration lỗi và có thể dẫn tới **xóa đè báo cáo thật**.

Đúng hơn: phân biệt lỗi xác thực ciphertext, thiếu key, dữ liệu hỏng, quyền truy cập khóa và I/O; giữ bản gốc để điều tra hoặc khôi phục theo chính sách.

### 6.3. AAD phải ổn định khi đọc lại

Nếu mã hóa với AAD gồm account A, tenant X, report R-104 và version 1, giải mã phải cung cấp **chính xác cùng dữ liệu logic đã chuẩn hóa**. Đừng dùng display name/email có thể đổi làm AAD nếu không có chiến lược migration.

## 7. Format bản ghi mã hóa phải có phiên bản

Một record không nên chỉ là một blob opaque không biết thuật toán/khóa:

~~~text
EncryptedRecord:
    formatVersion = 1
    algorithm     = AES-256-GCM
    keyId         = account-A-key-v3
    nonce         = 12 bytes
    aadVersion    = 1
    ciphertext    = variable bytes
    tag           = 16 bytes
~~~

**Metadata format** giúp:

- Xác định đúng khóa khi rotation.
- Biết algorithm và cách decode.
- Phân biệt payload mới/cũ khi migration.
- Từ chối những bản ghi có header sai.
- Tính AAD từ context an toàn.

**Cẩn thận:** Nếu keyId/accountId/tenantId là thông tin nhạy cảm, không để chúng vào tên file dễ đọc; có thể dùng ID opaque và metadata bảo vệ riêng. KeyId không phải khóa bí mật nhưng có thể lộ cấu trúc tenant.

### 7.1. Header cần được xác thực

Các trường có ảnh hưởng tới diễn giải (version, type, account/tenant binding, algorithm) cần được **ràng buộc qua AAD hoặc cấu trúc kiểm tra tin cậy**. Không cho attacker sửa header để buộc app dùng thuật toán yếu hoặc bỏ kiểm tra tag.

## 8. DEK và KEK: envelope encryption

**DEK — Data Encryption Key:** khóa dùng mã hóa payload/file/record.

**KEK — Key Encryption Key:** khóa dùng để bọc (wrap)/bảo vệ DEK.

~~~mermaid
flowchart TD
    REPORT["Report R-104"] --> DEK["DEK cho account/report"]
    DEK --> C["Ciphertext report + tag"]
    KEK["KEK trong Android Keystore /<br/>bảo vệ qua Keychain/Secure Enclave strategy"] --> WRAP["Bọc DEK"]
    DEK --> WRAP
    WRAP --> W["Wrapped DEK + key version"]
    C --> DB["Storage + outbox"]
    W --> DB
~~~

**Lợi ích:**

- Có thể sinh DEK khác nhau theo account/dataset.
- Rotation KEK có thể chỉ yêu cầu **rewrap** DEKs, không re-encrypt toàn bộ payload.
- Rotation DEK yêu cầu re-encrypt dữ liệu liên quan.
- Một dataset có thể được khóa/xóa quyền giải mã riêng hơn một khóa chung.

**Chi phí:** Quản lý keyId, AAD, transaction, migration, recovery, bản sao khóa, trạng thái backup và lỗi unwrap.

### 8.1. Chọn phạm vi khóa

| Chiến lược | Ưu điểm | Hạn chế |
| --- | --- | --- |
| Một key thiết bị cho app | Đơn giản, ít overhead | Xóa key có thể mất mọi account; phạm vi lớn |
| Một key/account | Cách ly account tốt hơn | Cần mapping và logout chính xác |
| Một DEK/dataset | Hỗ trợ phân vùng/rotation | Nhiều metadata |
| Một DEK/report | Giảm blast radius | Nhiều unwrap, phức tạp tìm kiếm và migration |
| Khóa server quản lý để sync nhiều thiết bị | Có đường recovery đa thiết bị | Cần protocol/key access/escrow an toàn và quyền |

Không chọn “một key cho tất cả” chỉ vì dễ viết. Cũng không tạo một key mới cho mỗi field khi không có nhu cầu; điều đó có thể làm mất dữ liệu và tăng overhead.

## 9. Vòng đời khóa: sinh, lưu, sử dụng, xoay, hủy

~~~mermaid
stateDiagram-v2
    [*] --> GENERATED: CSPRNG / platform API
    GENERATED --> ACTIVE: Lưu trong key store
    ACTIVE --> ACTIVE: Encrypt / decrypt theo policy
    ACTIVE --> ROTATING: Cần đổi key/policy
    ROTATING --> MIGRATING: Rewrap / reencrypt dữ liệu
    MIGRATING --> ACTIVE_NEW: Verify migration + commit
    ACTIVE_NEW --> RETIRING_OLD: Không còn ciphertext phụ thuộc
    RETIRING_OLD --> DESTROYED: Delete theo retention
    ACTIVE --> UNAVAILABLE: Mất key / user auth không đạt
    UNAVAILABLE --> RECOVERED: Recovery được thiết kế và cho phép
    UNAVAILABLE --> UNRECOVERABLE: Không có đường recovery
~~~

### 9.1. Những lúc cần xét vòng đời

- App cài lần đầu hoặc account đầu tiên tạo dữ liệu.
- Thiết bị đặt/đổi/xóa passcode.
- Biometric enrollment thay đổi nếu key có ràng buộc user authentication.
- Thiết bị reboot trước lần mở khóa đầu.
- App logout/account switch.
- Thiết bị đổi, restore backup hoặc app reinstall.
- Key policy bị thay, thuật toán nâng cấp.
- Người dùng xóa account, retention hết hạn, pháp lý yêu cầu xóa.

**Không tự sinh key mới khi decrypt thất bại** rồi ghi đè ciphertext cũ: dữ liệu có thể trở thành không thể khôi phục.

## 10. Android: file-based encryption và Keystore khác nhau

### 10.1. Device-protected và credential-protected storage

Trên Android hiện đại có khái niệm lưu trữ liên quan **trạng thái người dùng đã mở khóa sau reboot**:

- **Credential Encrypted (CE)** storage: nội dung người dùng thường không khả dụng trước lần unlock đầu tiên sau reboot.
- **Device Encrypted (DE)** storage: có thể khả dụng trong giai đoạn Direct Boot, cần dùng đúng cho dữ liệu bắt buộc trước khi unlock.
- Android Keystore giữ key theo security provider và chính sách, không có nghĩa app tự động mã hóa từng cột Room bằng AEAD riêng.

**Không đưa token/PII vào Device Protected Storage chỉ để worker có thể chạy trước unlock**, trừ khi threat model và platform contract thật sự yêu cầu và đã có cơ chế bảo vệ phù hợp.

### 10.2. Hardware-backed không phải lúc nào cũng có

Android Keystore có thể sử dụng phần cứng bảo mật như TEE hoặc StrongBox **nếu thiết bị và key spec hỗ trợ**. Đừng viết “mọi khóa AndroidKeyStore đều chắc chắn trong StrongBox”.

Cần kiểm tra key characteristics/security level và thiết kế fallback theo sản phẩm. Phần cứng bảo vệ key material không thay kiểm tra authorization backend hoặc loại bỏ plaintext lúc giải mã.

## 11. Android Kotlin: tạo AES-256-GCM key trong Android Keystore

Ví dụ sử dụng API platform, không phụ thuộc các lớp Jetpack security-crypto đã deprecated.

~~~kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

private const val ANDROID_KEYSTORE = "AndroidKeyStore"

fun loadOrCreateAesKey(alias: String): SecretKey {
    val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply {
        load(null)
    }
    val existing = keyStore.getKey(alias, null) as? SecretKey
    if (existing != null) return existing

    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES,
        ANDROID_KEYSTORE
    )
    val spec = KeyGenParameterSpec.Builder(
        alias,
        KeyProperties.PURPOSE_ENCRYPT or
            KeyProperties.PURPOSE_DECRYPT
    )
        .setKeySize(256)
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
        .setEncryptionPaddings(
            KeyProperties.ENCRYPTION_PADDING_NONE
        )
        .setRandomizedEncryptionRequired(true)
        .build()

    generator.init(spec)
    return generator.generateKey()
}
~~~

**Hợp đồng:** Hàm dùng alias do repository quyết định và **không nhận alias do input không tin cậy điều khiển trực tiếp**. Nếu nhiều coroutine/process cùng tạo key, cần đồng bộ tạo key/migration và xử lý race; đoạn ngắn này **không** giải quyết mọi tình huống đồng thời.

### 11.1. Một key Keystore có nghĩa gì?

- Key lưu/được quản lý qua Android Keystore; app lấy handle SecretKey để dùng trong Cipher.
- Không xuất raw key bytes chỉ để lưu vào SharedPreferences.
- Key có thể mất/không khả dụng sau uninstall, restore, khóa bị invalidate hoặc thay đổi chính sách.
- Không mặc định được phép backup key sang thiết bị khác.
- Nếu dùng per-operation user authentication, phải bổ sung BiometricPrompt/CryptoObject và xử lý key invalidation theo API.

## 12. Android Kotlin: mã hóa bản ghi với IV mới và AAD

Đoạn này minh họa **AEAD cho payload nhỏ**. Dữ liệu nhạy cảm thật phải được xử lý trên dispatcher/owner phù hợp, không chạy I/O lớn trên main thread.

~~~kotlin
import java.nio.ByteBuffer
import javax.crypto.Cipher
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

object LocalAead {
    private const val VERSION = 1
    private const val IV_BYTES = 12
    private const val TAG_BITS = 128
    private const val TRANSFORMATION = "AES/GCM/NoPadding"

    // Format đơn giản: version(1) + iv(12) + ciphertext||tag.
    fun encrypt(
        key: SecretKey,
        plaintext: ByteArray,
        aad: ByteArray
    ): ByteArray {
        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(Cipher.ENCRYPT_MODE, key)
        cipher.updateAAD(aad)

        val iv = cipher.iv
        require(iv.size == IV_BYTES) {
            "Unsupported IV size for this format"
        }

        val sealed = cipher.doFinal(plaintext)
        return ByteBuffer.allocate(1 + iv.size + sealed.size)
            .put(VERSION.toByte())
            .put(iv)
            .put(sealed)
            .array()
    }

    fun decrypt(
        key: SecretKey,
        envelope: ByteArray,
        aad: ByteArray
    ): ByteArray {
        require(envelope.size >= 1 + IV_BYTES + 16) {
            "Invalid envelope"
        }

        val buffer = ByteBuffer.wrap(envelope)
        val version = buffer.get().toInt() and 0xff
        require(version == VERSION) { "Unsupported version" }

        val iv = ByteArray(IV_BYTES)
        buffer.get(iv)

        val ciphertextAndTag = ByteArray(buffer.remaining())
        buffer.get(ciphertextAndTag)

        val cipher = Cipher.getInstance(TRANSFORMATION)
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            GCMParameterSpec(TAG_BITS, iv)
        )
        cipher.updateAAD(aad)
        return cipher.doFinal(ciphertextAndTag)
    }
}
~~~

**Giải thích:**

1. Cipher encryption mode tạo IV theo provider; code kiểm tra IV đúng 12 byte cho format đã định nghĩa.
2. Hàm lưu IV cùng ciphertext/tag; IV **không bí mật**.
3. **AAD phải giống nhau khi encrypt và decrypt**.
4. Đọc sai key/IV/AAD/tag thường khiến doFinal báo lỗi xác thực, ví dụ AEADBadTagException.
5. Không return plaintext khi authentication tag sai.
6. Code ví dụ chưa xử lý streaming file lớn, quota, key version, account lock, atomic file write hoặc backup.

**Đặc biệt:** Đừng tái sử dụng IV cũ khi gọi cipher.init để mã hóa payload mới với cùng key. Không tự chuyển cùng key/ciphertext này giữa Android/iOS mà chưa thống nhất format và nguồn khóa.

## 13. Android: key cần xác thực người dùng hay hoạt động nền?

Android Keystore cho phép một số khóa chỉ được sử dụng sau user authentication.

| Chính sách | Phù hợp khi | Tác động |
| --- | --- | --- |
| Key không yêu cầu xác thực mỗi lần dùng | Dữ liệu cần sync nền sau khi có quyền hệ thống | App có thể dùng key khi process và OS cho phép |
| User auth trong khoảng thời gian | Thao tác nhạy cảm nhưng chấp nhận cửa sổ unlock | Cần policy thời hạn, khóa và trải nghiệm khi hết hạn |
| Auth cho từng cryptographic operation | Bí mật cực nhạy, thao tác chủ động | Không phù hợp với upload nền không có người |
| StrongBox request nếu có | Threat model yêu cầu phần cứng tăng cường | Có thể không được hỗ trợ, cần fallback hoặc từ chối theo policy |

Các API như setUserAuthenticationRequired và setUserAuthenticationParameters cần cấu hình authenticator types, validity duration, API level và enrollment invalidation theo phiên bản Android.

**Không đặt khóa giải mã hàng đợi đồng bộ nền vào một policy đòi hỏi user chạm vân tay mỗi lần** nếu sản phẩm yêu cầu worker chạy khi màn hình tắt. Thay vào đó phân loại dữ liệu và quyết định chính sách có ý thức.

### 13.1. Android lỗi cần dự liệu

- Khóa chưa có hoặc bị mất sau restore.
- User chưa mở khóa sau reboot.
- Key permanently invalidated do chính sách đổi biometrics/passcode.
- User hủy hoặc thất bại BiometricPrompt.
- StrongBoxUnavailableException nếu yêu cầu StrongBox nhưng máy không hỗ trợ.
- Bad authentication tag do dữ liệu/ciphertext sai.
- Quá nhiều request encrypt/decrypt trên main thread gây jank/ANR.

Không bắt mọi exception rồi sinh key khác, bởi ciphertext cũ sẽ không giải mã được.

## 14. Android: EncryptedSharedPreferences và EncryptedFile đã deprecated

**Tại thời điểm tháng 12/2026**, nhóm API Jetpack thuộc **androidx.security:security-crypto**, bao gồm:

- EncryptedSharedPreferences;
- EncryptedFile;
- MasterKey;

đã được đánh dấu **deprecated** ở phiên bản 1.1.0. Android Developers hướng dẫn ưu tiên **API nền tảng và Android Keystore trực tiếp** cho quản lý khóa, kết hợp giải pháp mã hóa phù hợp theo nhu cầu. Tài liệu API có thể nêu java.io.File hoặc SharedPreferences thay thế lớp deprecated, nhưng **File và SharedPreferences bình thường không tự là mã hóa tầng ứng dụng**. Nguồn: [Android Developers — androidx.security.crypto](https://developer.android.com/reference/kotlin/androidx/security/crypto/package-summary).

### 14.1. Hệ quả thực tế

- **Không sao chép ví dụ cũ** cho dự án mới mà không xem trạng thái bảo trì/deprecation.
- Nếu dự án đang dùng thư viện cũ, cần lập kế hoạch migration và xử lý data backup trước khi thay.
- Không giả định upgrade dependency sẽ tự mã hóa dữ liệu đã lưu plaintext.
- Nếu chọn một thư viện crypto hỗ trợ nhiều thuật toán, đánh giá lifecycle/maintenance, format/versioning và key storage.
- Không tự viết AES-GCM framework phức tạp nếu có thư viện được kiểm chứng; ví dụ trên chỉ là minh họa trực tiếp.
- Không để file encrypted cũ được backup rồi restore mà không có key, trừ khi đã có phương án khôi phục.

## 15. Android: SharedPreferences, DataStore, Room và SQLite

| Nơi lưu | Công dụng thông thường | Bảo vệ cần xét |
| --- | --- | --- |
| SharedPreferences | Settings nhỏ | Không lưu secret ở dạng plaintext |
| DataStore | Trạng thái/preferences hoặc protobuf | Không mặc định có AEAD; cần cơ chế nếu lưu dữ liệu nhạy cảm |
| Room/SQLite | Bản nháp, index, outbox | Có thể mã hóa field hoặc whole DB theo threat model |
| Internal files | Ảnh, PDF, staging | App-private + AEAD/file policy nếu cần |
| CacheDir | Thumbnail, temporary | Có thể bị tạo lại từ nguồn nhạy cảm; cleanup và bảo vệ |
| External/shared storage | File do người dùng/chia sẻ truy cập | Coi là **export boundary**, không lưu secret thô |
| Direct Boot DE storage | Dữ liệu cần trước unlock đầu | Hạn chế chứa PII/credential |

### 15.1. Room không tự mã hóa từng trường

Room là abstraction cho SQLite, **không phải encryption engine**. Có thể chọn:

1. **Field-level AEAD:** mã hóa cột payload nhạy cảm và giữ index cần thiết.
2. **Database-level encryption:** dùng giải pháp SQLite encryption phù hợp có bảo trì và key lifecycle riêng.
3. **Chỉ OS storage protection:** phù hợp khi threat model không yêu cầu thêm lớp mã hóa app.
4. **Không lưu cục bộ:** khi dữ liệu có thể truy cập online và chính sách yêu cầu.

Mỗi cách có tradeoff về tìm kiếm, hiệu năng, backup, migration và key loss. Không khẳng định database đã mã hóa chỉ vì repository dùng Room.

### 15.2. WAL/journal và migration

- SQLite có thể tạo WAL, SHM/journal.
- Một thao tác migration hoặc export có thể tạo file tạm chứa plaintext.
- Nếu chỉ mã hóa một số cột, metadata và trường không mã hóa vẫn có thể tiết lộ thông tin.
- Các file staging, transaction snapshot và debug database phải nằm trong đánh giá bảo mật.
- Đóng kết nối, checkpoint và backup cần tuân thủ database API; không xóa WAL tùy tiện khi database đang sử dụng.
- Với thay đổi scheme mã hóa, cần test upgrade/downgrade và recovery khi kill process.

## 16. iOS: Keychain, CryptoKit và File Protection là ba công cụ khác nhau

| Công cụ | Vai trò | Không nên hiểu là |
| --- | --- | --- |
| **Keychain Services** | Lưu secret/key, kiểm soát accessibility và access group | Mọi file app đều tự được encrypt bằng khóa riêng |
| **CryptoKit** | API triển khai thuật toán crypto như AES.GCM, HKDF, Curve25519 khi phù hợp | Tự giữ key bí mật hoặc tự có backup policy |
| **File Protection** | Bảo vệ file trên đĩa theo trạng thái khóa/thiết bị | Tự là encryption với key per-account |
| **Secure Enclave** | Phần cứng hỗ trợ một số thao tác khóa bất đối xứng | Kho dùng trực tiếp mọi khóa AES và mọi file |
| **LocalAuthentication** | Thử user presence/biometric/passcode theo policy | Backend authorization |
| **App sandbox** | Cách ly filesystem giữa ứng dụng | Phương án mã hóa app-level cho mọi threat model |

### 16.1. Chọn dựa theo loại dữ liệu

- Refresh token hoặc key material nhỏ: **Keychain** phù hợp.
- Báo cáo nhạy cảm trong file: **File Protection + AEAD** nếu threat model yêu cầu.
- Dữ liệu nền cần hoạt động khi lock: chọn accessibility/protection không xung đột với requirement.
- Key/signing operations phần cứng: **Secure Enclave** khi loại khóa và API hỗ trợ, không mặc định áp được cho AES symmetric.
- Bảo vệ database: cần thiết kế key management và migration; không chỉ đặt database vào Documents rồi nghĩ an toàn.

## 17. iOS Keychain: chọn accessibility theo trạng thái khóa

Một số lựa chọn quan trọng:

| Thuộc tính Keychain | Khi nào truy cập | Di chuyển sang thiết bị khác? | Gợi ý |
| --- | --- | --- | --- |
| kSecAttrAccessibleWhenUnlocked | Khi thiết bị được mở khóa | Có thể trong cơ chế backup/restore cho phép | Secret dùng tiền cảnh |
| kSecAttrAccessibleWhenUnlockedThisDeviceOnly | Khi được mở khóa | Không chuyển sang thiết bị mới | Secret khóa theo thiết bị |
| kSecAttrAccessibleAfterFirstUnlock | Sau lần unlock đầu từ reboot, kể cả khóa lại | Có thể theo backup policy | Tác vụ nền cần secret sau first unlock |
| kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly | Như trên | Không chuyển sang thiết bị mới | Nền nhưng không di chuyển |
| kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly | Cần passcode và unlock | Không chuyển | Dữ liệu rất nhạy cảm, xử lý khi passcode bị xóa |

**Không chọn giá trị AfterFirstUnlock cho mọi secret chỉ vì tiện**, nhưng cũng không chọn WhenUnlocked rồi kỳ vọng worker nền luôn giải mã khi màn hình khóa.

### 17.1. ThisDeviceOnly có nghĩa gì?

Các item có hậu tố **ThisDeviceOnly** được thiết kế để không migrate sang **thiết bị khác** qua restore. Vì vậy nếu backup có ciphertext mà KEK chỉ tồn tại trên thiết bị cũ, dữ liệu có thể **không giải mã được** trên thiết bị mới.

**Đây là tradeoff cố ý về bảo mật và khả năng phục hồi**, không phải lỗi API. Phải xác định rõ chính sách restore.

### 17.2. Accessibility khác quyền dùng sinh trắc học

- **kSecAttrAccessible** kiểm soát khi nào item khả dụng.
- **SecAccessControl** có thể yêu cầu userPresence/biometryCurrentSet và các policy khác cho hoạt động phù hợp.
- Một key item “WhenUnlocked” không tự buộc Face ID mỗi lần đọc.
- Một key được bảo vệ bằng sinh trắc học có thể không dùng trong tác vụ nền không có user tương tác.

## 18. iOS Swift: lưu một khóa trong Keychain

Đây là skeleton cho **small key material** do app được phép nắm trong RAM, lưu ở Keychain với account scope.

~~~swift
import Foundation
import Security

enum SecureStoreError: Error {
    case status(OSStatus)
    case invalidValue
}

func addAccountKey(
    accountID: String,
    keyData: Data
) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String:
            "org.example.fieldreports.local-data-key",
        kSecAttrAccount as String: accountID,
        kSecAttrAccessible as String:
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
        kSecValueData as String: keyData
    ]

    let status = SecItemAdd(query as CFDictionary, nil)
    guard status == errSecSuccess else {
        throw SecureStoreError.status(status)
    }
}

func readAccountKey(accountID: String) throws -> Data {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String:
            "org.example.fieldreports.local-data-key",
        kSecAttrAccount as String: accountID,
        kSecReturnData as String: true,
        kSecMatchLimit as String: kSecMatchLimitOne
    ]

    var result: CFTypeRef?
    let status = SecItemCopyMatching(
        query as CFDictionary,
        &result
    )

    guard status == errSecSuccess else {
        throw SecureStoreError.status(status)
    }
    guard let data = result as? Data else {
        throw SecureStoreError.invalidValue
    }
    return data
}
~~~

**Giới hạn thực tế:**

- Không đưa keyData hoặc account ID nhạy cảm vào log.
- SecItemAdd có thể trả **errSecDuplicateItem**; production cần chiến lược update/rotation có kiểm soát chứ không delete-and-add tùy tiện.
- SecItemCopyMatching có thể lỗi do key chưa tồn tại, thiết bị khóa, quyền truy cập hoặc policy. Không tự coi mọi lỗi là “không có tài khoản”.
- Với **SymmetricKey dùng CryptoKit**, có thể nạp từ key bytes Keychain, nhưng thời gian tồn tại của bytes trong memory cần hạn chế.
- Đây là **key material được lưu trong Keychain**, không tự đồng nghĩa khóa đối xứng đang nằm bên trong Secure Enclave.
- `SecAccessControl`/biometric protection không được cấu hình ở ví dụ này.

## 19. iOS Swift: AES-GCM bằng CryptoKit

~~~swift
import Foundation
import CryptoKit

enum CryptoEnvelopeError: Error {
    case noCombinedRepresentation
}

func encryptRecord(
    plaintext: Data,
    keyBytes: Data,
    aad: Data
) throws -> Data {
    let key = SymmetricKey(data: keyBytes)
    let sealed = try AES.GCM.seal(
        plaintext,
        using: key,
        authenticating: aad
    )
    guard let combined = sealed.combined else {
        throw CryptoEnvelopeError.noCombinedRepresentation
    }
    return combined
}

func decryptRecord(
    combined: Data,
    keyBytes: Data,
    aad: Data
) throws -> Data {
    let key = SymmetricKey(data: keyBytes)
    let sealed = try AES.GCM.SealedBox(combined: combined)
    return try AES.GCM.open(
        sealed,
        using: key,
        authenticating: aad
    )
}
~~~

**Lưu ý:**

1. `combined` bao gồm nonce, ciphertext và tag theo biểu diễn CryptoKit cho tình huống hỗ trợ.
2. Mã hóa với cùng dữ liệu + cùng khóa cần có nonce mới; để CryptoKit chọn nonce phù hợp thay vì cố tái dùng.
3. AAD phải **giống nhau khi decrypt**.
4. Nếu dữ liệu/tag sai, API phải **throw**; không trả về plaintext giả định.
5. Ví dụ chưa gồm header version/keyId, file protection, lưu Keychain, retry/migration và streaming.
6. Key 256-bit cần được sinh bằng nguồn ngẫu nhiên an toàn của platform; không tạo từ email, UUID hiển thị, hardcoded string hoặc password không qua KDF phù hợp.

### 19.1. Mã hóa không có nghĩa key tự an toàn

Một `SymmetricKey` hoặc `Data` trong RAM cần được quản lý theo vòng đời. Nếu app giữ key trong singleton suốt đời process hoặc log bytes để debug, mã hóa dữ liệu trên đĩa có thể ít giá trị trước runtime compromise.

## 20. iOS File Protection theo trạng thái khóa

Các mức thường gặp của `FileProtectionType`:

| Mức | Đặc điểm | Tình huống |
| --- | --- | --- |
| `.complete` | File không đọc/ghi được khi thiết bị khóa hoặc đang boot | Hồ sơ nhạy cảm dùng khi người dùng đang thao tác |
| `.completeUnlessOpen` | File đã mở có thể tiếp tục dùng sau khóa trong điều kiện hỗ trợ | Một số I/O đã bắt đầu trước khi khóa |
| `.completeUntilFirstUserAuthentication` | Sau first unlock, có thể tiếp tục truy cập ngay cả khi khóa lại | File dùng trong một số tác vụ nền |
| `.none` | Không có mức File Protection bổ sung tương ứng | Chỉ khi dữ liệu và threat model cho phép |

**Before First Unlock (BFU):** sau reboot nhưng chưa unlock lần đầu, nhiều file/key chưa khả dụng. **After First Unlock (AFU):** một số lớp bảo vệ cho phép truy cập khi máy khóa lại. Đừng nhầm “điện thoại đang khóa” với “điện thoại chưa unlock lần nào sau reboot”.

### 20.1. Swift: ghi file với File Protection

~~~swift
import Foundation

func writeProtectedDraft(
    bytes: Data,
    url: URL
) throws {
    try bytes.write(
        to: url,
        options: [.atomic, .completeFileProtection]
    )
}
~~~

`.atomic` giúp ghi qua file tạm rồi thay thế theo contract Foundation. Nó **không khiến giao dịch với database trở thành atomic**, cũng không xóa an toàn các bản tạm cũ trên mọi loại storage.

### 20.2. Chọn File Protection và Keychain cùng một hợp đồng

Ví dụ ứng dụng cần đồng bộ báo cáo khi màn hình khóa:

- File ciphertext có thể được đọc theo protection class chọn.
- Nhưng nếu DEK/KEK Keychain **WhenUnlocked**, worker không giải mã được khi locked.
- Nếu đổi Keychain sang AfterFirstUnlock thì mở rộng cửa sổ khóa khả dụng.
- Nếu không cần plaintext nền, có thể upload **file đã mã hóa** mà không unwrap key, tùy backend protocol.
- Sau reboot BFU, có thể cần hoãn công việc tới first unlock.

**Kiểm thử phải xét cả hai**: file accessibility và key accessibility.

## 21. iOS Secure Enclave: khả năng và giới hạn

Secure Enclave là phần cứng tách khỏi processor chính hỗ trợ bảo vệ một số loại khóa và cryptographic operations theo API/thiết bị. Ví dụ **Secure Enclave key bất đối xứng** có thể được dùng cho signing/key agreement trong một thiết kế bọc khóa phù hợp.

**Không đúng:** “Đưa AES-256 symmetric key trực tiếp vào Secure Enclave và dùng AES.GCM ở đó như bất kỳ key AES nào.”

Một thiết kế có thể:

1. Sinh một DEK dùng mã hóa dữ liệu bằng CryptoKit.
2. Bảo vệ DEK qua Keychain hoặc cơ chế bọc khóa hợp lệ dùng khóa phần cứng.
3. Cấp quyền sử dụng key theo user presence/access control khi cần.
4. Xử lý key loss/restore và background constraints.
5. Không dùng Secure Enclave làm lý do bỏ kiểm tra quyền server.

**Secure Enclave không phải giải pháp thay thế server-side key management** nếu sản phẩm yêu cầu giải mã cùng dữ liệu trên nhiều thiết bị hoặc khôi phục sau khi mất máy.

## 22. Database, ảnh và tệp tạm cần được kiểm kê như nhau

Một report có thể đi qua:

~~~mermaid
flowchart TD
    CAMERA["Camera / document picker"] --> STAGING["Ảnh staging"]
    STAGING --> THUMB["Thumbnail / cache"]
    STAGING --> ENCRYPT["AEAD ảnh + metadata"]
    ENCRYPT --> FILE["Encrypted file"]
    ENCRYPT --> DB["Room/SQLite report index"]
    DB --> OUTBOX["Outbox upload"]
    FILE --> OUTBOX
    OUTBOX --> SHARE["Network / share/export boundary"]
~~~

**Sai lầm:** chỉ mã hóa bảng reports nhưng quên ảnh gốc/thumbnail/EXIF và attachment upload.

### 22.1. Các vị trí kiểm tra

- File ảnh được camera/picker trả về có thể nằm ngoài sandbox app hoặc có URI permission tạm.
- Copy ảnh về staging phải có chính sách bảo vệ.
- Resize/rotate/compress thường tạo plaintext trong RAM và có thể tạo file tạm.
- Thumbnail của ảnh nhạy cảm có thể cần cùng phân loại.
- EXIF có thể chứa vị trí/ngày/thiết bị; loại bỏ khi không cần.
- PDF export là một **quyết định chia sẻ**, không chỉ là save file.
- UI snapshot khi app chuyển nền có thể hiển thị dữ liệu.
- Clipboard, share sheet và logs có thể làm lộ nội dung ngoài storage.

### 22.2. Android URI grants và iOS document access

- Android dùng `FileProvider`/`ContentProvider` với permission grant đúng phạm vi khi chia sẻ; đừng mở toàn bộ thư mục app hoặc để URI grant tồn tại vô hạn.
- iOS dùng URL/document picker/share APIs theo entitlement/sandbox scope và xóa tệp export tạm khi không cần.
- Không đính kèm plaintext report vào notification để “tiện xem”.
- Khi app có chế độ chia sẻ PDF, phải có xác nhận/authorization và biết đây là **thời điểm plaintext rời vùng bảo vệ của app**.

## 23. Dữ liệu ngoại tuyến và outbox không được đánh đổi độ bền

FieldReports cần lưu draft offline và đồng bộ sau khi có mạng. Mã hóa phải không phá các bất biến:

1. Sau local commit, báo cáo có thể tồn tại qua process death.
2. Không có key thì **không** tự xóa ciphertext hoặc đánh dấu đã sync.
3. Cùng một báo cáo/outbox gắn đúng account/tenant và phiên bản khóa.
4. Đồng bộ có retry/idempotency, không gửi lặp tạo tài nguyên trùng.
5. Chỉ ghi SYNCED sau khi backend xác nhận.
6. Key rotation không làm mất khả năng đọc bản nháp cũ giữa chừng.

### 23.1. Transaction DB khác file system

Nếu DB commit `report.hasPhoto=true` nhưng file ảnh mã hóa chưa ghi xong, hệ thống có metadata chỉ tới file không tồn tại. Ngược lại, file đã tạo nhưng transaction DB fail gây orphan file.

Cần:

- Staging ID cố định;
- Ghi file có kiểm tra tag/hash khi cần;
- Transaction ghi DB + outbox khi dữ liệu đã sẵn sàng;
- Một state machine RECOVERING/PENDING;
- Quét orphan/partial file theo policy lúc khởi động;
- Không xóa bản gốc trước khi xác nhận bản mã hóa mới đọc được.

**Mã hóa không tự cung cấp atomic transaction xuyên file + SQLite.**

## 24. Backup và restore: ciphertext tồn tại nhưng key mất

Đây là một trong những lỗi phổ biến nhất khi dùng key thiết bị.

~~~mermaid
sequenceDiagram
    participant A as Thiết bị A
    participant B as Backup
    participant N as Thiết bị mới
    A->>A: Sinh KEK trong Keystore/Keychain ThisDeviceOnly
    A->>B: Backup ciphertext
    B->>N: Restore ciphertext
    Note over N: KEK cũ không có trên máy mới
    N->>N: Thử decrypt → KEY_UNAVAILABLE
    N-->>N: Không tự tạo key mới để ghi đè ciphertext
~~~

### 24.1. Ba chính sách thường gặp

| Chính sách | Phù hợp khi | Cần triển khai |
| --- | --- | --- |
| **Không backup ciphertext nhạy cảm** | Dữ liệu có thể đồng bộ lại từ server | Exclude đúng file/DB/cache khỏi backup |
| **Backup có key recovery được thiết kế** | Offline data cần khôi phục trên thiết bị mới | Key escrow/unwrap có xác thực, hợp đồng phục hồi và consent |
| **Backup dữ liệu đã mã hóa nhưng không thể khôi phục trên thiết bị mới** | Một số ràng buộc thiết bị đặc biệt | Cần minh bạch UX; tránh restore ciphertext vô dụng |

Không backup một database ciphertext trong khi key không migrate mà lại hứa “đổi điện thoại sẽ giữ toàn bộ bản nháp”. Đây là mâu thuẫn sản phẩm.

### 24.2. Android

- AndroidKeyStore keys không nên được giả định sẽ đi theo Android Auto Backup/restore.
- Xem **dataExtractionRules**, backup exclusions và mọi preferences chứa wrapped DEK/keyset metadata.
- Nếu dữ liệu local có thể lấy lại từ server, cân nhắc loại những bản mã khóa thiết bị khỏi backup.
- Nếu offline drafts bắt buộc khôi phục, phải có key recovery scheme rõ ràng hoặc quy trình export an toàn.

### 24.3. iOS

- Keychain `ThisDeviceOnly` không migrate tới **thiết bị mới**.
- Một số accessibility classes có thể hỗ trợ migration tùy backup/restore và policy.
- iOS Data Protection, Keychain, file backup và thiết bị mới **không có cùng ngữ nghĩa**.
- Chọn backup exclusion và recovery theo dữ liệu/tenant/privacy requirements.
- Test restore qua **đúng cách sao lưu thiết bị**, không chỉ cài lại app cùng máy.

## 25. Khóa theo tài khoản, không chỉ theo điện thoại

Một điện thoại có thể đăng nhập A rồi B. Nếu một DEK chung được phép đọc mọi dữ liệu, code UI có thể vô tình giải mã và hiển thị bản nháp A trong phiên B.

**Thiết kế tốt hơn:**

~~~text
EncryptionContext:
    accountId
    tenantId
    datasetType
    recordId
    keyVersion
    aadVersion

EncryptedRecord:
    header
    ciphertext
    authenticationTag
~~~

Lúc giải mã:

1. Xác định principal/session hiện hành.
2. Kiểm tra account/tenant ownership từ local repository.
3. Lấy đúng key/DEK theo scope.
4. Xác minh AAD gắn đúng context.
5. Chỉ render nếu UI generation/account vẫn còn khớp.
6. Khi lấy từ server, backend vẫn kiểm tra AuthZ.

### 25.1. AAD giúp chống gán nhầm ciphertext

Giả sử attacker hoặc lỗi phần mềm copy ciphertext của report A sang row B. Nếu AAD được thiết kế gồm account+tenant+report identity, giải mã của row B sẽ không qua authentication tag. Nhưng AAD **không thay thế** kiểm tra quyền access hoặc schema consistency; nó chỉ gắn ciphertext vào ngữ cảnh đã xác thực.

### 25.2. Logout và shared device

- Hủy requests/UI tasks và tăng session generation.
- Thu hồi/đóng credential theo contract.
- Xác định giữ/xóa/khóa offline drafts theo policy.
- Tách cache/DB/metadata A khỏi UI B.
- Worker outbox A không dùng token B.
- Không xóa key của A nếu còn dữ liệu A cần được giữ và chính sách chưa cho phép xóa.
- Nếu chính sách yêu cầu xóa toàn bộ A, phải xử lý ciphertext, key, cache, backup/retention và audit nhất quán.

## 26. Quản lý khóa trên nhiều thiết bị và đồng bộ

**Khóa thiết bị** là lựa chọn tốt cho dữ liệu chỉ cần dùng ở một máy và không cần chuyển sang máy khác. Nhưng FieldReports có thể yêu cầu nhân viên thay điện thoại hoặc đồng bộ ảnh đa thiết bị.

Một số mô hình:

1. **Server lưu plaintext có AuthZ, client mã hóa cache local bằng key thiết bị.** Khi đổi máy, tải lại dữ liệu được phép từ server. Đơn giản nhưng không phải end-to-end encryption.
2. **Server chỉ lưu ciphertext E2EE, khách hàng quản lý khóa.** Phải thiết kế distribution/recovery/rotation và thiết bị mới; phức tạp hơn nhiều.
3. **Hybrid envelope encryption với key escrow/recovery.** Phải quy định ai có thể unwrap, auditing, trust assumptions và revocation.

Không ghi “dữ liệu end-to-end encrypted” khi server thực tế có key hoặc nhận plaintext để xử lý. Không dùng Keystore/Keychain như lời giải thích tự động cho việc hai thiết bị cùng đọc dữ liệu đã mã hóa.

## 27. Rotation: thay khóa không phải đổi tên alias

Rotation có thể do:

- Key bị nghi ngờ lộ.
- Chính sách đổi thuật toán/độ dài khóa.
- Account hoặc quyền truy cập đổi.
- Key đã dùng quá lâu hoặc đạt giới hạn usage.
- Cần tách dữ liệu theo tenant.
- Thay đổi cơ chế backup/khôi phục.

### 27.1. Rewrap KEK và re-encrypt DEK

**KEK rotation:** nếu dữ liệu dùng DEKs đã được wrapped, có thể unwrap bằng KEK cũ rồi wrap DEK bằng KEK mới; payload ciphertext có thể không đổi. Cần giữ old key đến khi tất cả DEK đã rewrap được kiểm chứng.

**DEK rotation:** mã hóa lại payload bằng DEK mới, nonce mới và tag mới. Thường cần nhiều I/O, kiểm tra tính đúng và theo dõi tiến độ.

### 27.2. Migration an toàn theo từng record

~~~mermaid
flowchart TD
    READ["Đọc record keyVersion cũ"] --> OPEN["Xác minh tag với key cũ"]
    OPEN --> SEAL["Mã hóa bằng key mới/nonce mới"]
    SEAL --> VERIFY["Giải mã thử + xác minh metadata"]
    VERIFY --> ATOMIC["Commit record mới + keyVersion"]
    ATOMIC --> NEXT{"Còn record cũ?"}
    NEXT -- "Có" --> READ
    NEXT -- "Không" --> RETIRE["Đánh giá có thể retire key cũ"]
~~~

**Quy tắc:**

- Không xóa old key trước khi dữ liệu đã migration/verify.
- Có migration checkpoint, resume được sau process death.
- Không decrypt/re-encrypt trên main thread với dataset lớn.
- Đừng để hai workers cùng rewrap cùng record mà không có concurrency control.
- Trong thời gian chuyển, reader phải biết **keyVersion** của từng record.
- Cần quan sát lỗi bằng error code, không log plaintext hoặc key.
- Với server-side key lifecycle, đồng bộ thời hạn retention và thiết bị offline.

## 28. Hủy khóa và xóa dữ liệu: hiểu giới hạn crypto-erasure

**Crypto-erasure** là làm dữ liệu không thể giải mã bằng cách hủy key phù hợp. Nó chỉ là bảo đảm trong **mô hình đã xác định** khi:

- Không còn bản sao key trong backup, key escrow hoặc bộ nhớ/proxy khác;
- Không còn bản plaintext hoặc ciphertext có thể giải mã bằng key khác;
- Các thiết bị khác không giữ một bản sao key có thể sử dụng;
- Chính sách retention được tuân thủ.

Đừng tuyên bố “xóa key là chắc chắn xóa sạch mọi bản dữ liệu khỏi flash”. Flash wear-leveling, backup, remote caches và copy plaintext khiến xóa vật lý không đơn giản.

### 28.1. Logout khác xóa tài khoản

Logout có thể chỉ xóa token phiên và ẩn dữ liệu theo chính sách, **không nhất thiết** phải xóa key của offline drafts. Xóa tài khoản hoặc yêu cầu quyền riêng tư là workflow khác, cần quy định phạm vi và khả năng phục hồi.

### 28.2. Không dùng reset key để chữa lỗi decrypt

Nếu decrypt fail:

1. Xác định key unavailable hay corrupted ciphertext.
2. Kiểm tra account/key version/AAD.
3. Tìm đường recovery theo policy.
4. Không ghi đè ciphertext.
5. Chỉ khi có quyết định xóa dữ liệu rõ ràng mới hủy key/dữ liệu liên quan.

## 29. Tác vụ nền và trạng thái khóa thiết bị

### 29.1. Android

- WorkManager có thể lên lịch đồng bộ sau reboot/process death theo OS constraints.
- Nếu cần giải mã outbox, key phải khả dụng trong điều kiện chạy.
- Credential Encrypted storage chưa khả dụng trước first unlock sau reboot.
- Key yêu cầu per-operation biometric không phù hợp cho headless worker.
- Nếu offline command đang chờ mà key không khả dụng, worker nên **hoãn/retry theo policy**, không đánh dấu failure vĩnh viễn hay xóa payload.
- Không dùng token của account khác khi session thay đổi.
- Android 12+ và các OS hiện đại có chính sách nền khác nhau; không hứa worker chạy ngay.

### 29.2. iOS

- BGTaskScheduler được OS điều phối; thời gian chạy không được bảo đảm.
- Keychain WhenUnlocked có thể không khả dụng khi thiết bị khóa.
- Keychain AfterFirstUnlock cho phép một số công việc nền sau lần unlock đầu, với tradeoff bảo mật.
- File Protection `.complete` có thể cản đọc/ghi khi khóa; `.completeUntilFirstUserAuthentication` có điều kiện khác.
- Background URLSession upload file đã mã hóa có thể tránh cần plaintext trong worker nếu backend protocol hỗ trợ.
- Trước first unlock sau reboot, cần phân biệt BFU và AFU.

### 29.3. Không hạ thấp bảo mật một cách âm thầm

Nếu worker bị kẹt vì key yêu cầu user unlock, không tự đổi Keychain attribute hoặc bỏ BiometricPrompt trong một bản vá tạm. Đây là **thay đổi threat model** phải được thiết kế, kiểm thử và phê duyệt.

## 30. Xử lý lỗi mã hóa và khóa như lỗi domain

| Lỗi | Ví dụ | Hành vi đúng |
| --- | --- | --- |
| `KEY_NOT_FOUND` | Restore ciphertext sang thiết bị mới | Hiển thị cần recovery; không generate key thay thế rồi ghi đè |
| `KEY_INVALIDATED` | Key policy thay đổi/biometric enrollment | Theo recovery/migration được phép |
| `KEY_LOCKED` | iOS WhenUnlocked khi khóa | Hoãn operation, thử lại khi đủ điều kiện |
| `AUTH_REQUIRED` | User chưa xác minh để dùng key | Yêu cầu user interaction đúng |
| `AUTH_CANCELLED` | User hủy biometric/prompt | Không xóa dữ liệu, cho thử lại |
| `TAG_MISMATCH` | Ciphertext/AAD/IV/key không đúng | Chặn plaintext, giữ chứng cứ/data để xử lý |
| `UNSUPPORTED_VERSION` | Restore bản mã mới vào app cũ | Đường migration/upgrade |
| `STORAGE_FULL` | Không ghi được ciphertext/metadata | Giữ dữ liệu cũ; không báo Saved |
| `PARTIAL_WRITE` | Process bị kill khi file đang ghi | Recovery từ staging/transaction |
| `BACKUP_KEY_MISMATCH` | Key device-bound không có ở máy mới | Policy phục hồi hoặc download lại |
| `ACCOUNT_MISMATCH` | Dữ liệu A đang mở ở B | Không decrypt/render cho B |
| `ROTATION_INTERRUPTED` | Kill giữa migration | Resume theo checkpoint/record version |

**Không nuốt tất cả rồi hiện “Dữ liệu rỗng”.** Một báo cáo không giải mã được khác với một báo cáo người dùng chưa từng tạo.

## 31. Case study FieldReports: ảnh nhạy cảm và biên bản offline

### 31.1. Dữ kiện

Nhân viên A đăng nhập tenant X, tạo biên bản R-104 với:

- Mô tả lỗi kỹ thuật và thông tin liên hệ.
- 3 ảnh hiện trường.
- Một mã định danh nghiệp vụ local.
- Outbox chờ upload khi có mạng.

App phải đọc được bản nháp khi offline, nhưng không được hiển thị cho tài khoản B đăng nhập trên cùng thiết bị.

### 31.2. Phương án sai

~~~text
- Lưu token trong plaintext preferences.
- Lưu ảnh gốc trong thư mục cache không mã hóa.
- Dùng SHA256(email) làm AES key.
- Dùng IV = reportId, giữ nguyên mỗi lần update.
- Mã hóa DB nhưng bỏ qua WAL và file tạm.
- Backup ciphertext nhưng không backup hoặc khôi phục key.
- Khi decrypt fail, tạo key mới và ghi đè record.
- Khi logout A, dùng token B đồng bộ outbox A.
- Khi worker chạy nền và key đang locked, đánh dấu report đã hỏng.
~~~

Sai vì vi phạm key entropy, nonce uniqueness, dữ liệu dẫn xuất, backup policy và account isolation.

### 31.3. Phương án đúng hơn

~~~mermaid
flowchart TD
    UI["A tạo R-104"] --> VALID["Validate + account/tenant context"]
    VALID --> STAGE["Tạo media staging an toàn"]
    STAGE --> ENC["AEAD + AAD(account,tenant,report,version)"]
    ENC --> LOCAL["Commit local DB + outbox"]
    LOCAL --> ACK["UI: Đã lưu trên thiết bị"]
    ACK --> WORK["Worker theo scheduler"]
    WORK --> KEY{"Key khả dụng?"}
    KEY -- "Không" --> WAIT["Hoãn/retry đúng policy"]
    KEY -- "Có" --> SEND["Upload đúng account + requestId"]
    SEND --> SERVER["Backend verify/authz + idempotency"]
    SERVER --> SYNC["Ack → SYNCED"]
~~~

**Thiết kế khóa gợi ý:**

- KEK hoặc key bảo vệ trong platform storage theo security policy.
- DEK có version cho dataset của account A/tenant X.
- Ciphertext + tag + nonce + header có version.
- AAD gắn account/tenant/report/loại dữ liệu.
- Local DB transaction cho report metadata + outbox.
- Ảnh staged/đánh dấu sẵn sàng và có recovery khi crash.
- Cache thumbnail được phân loại cùng ảnh nguồn.
- Thêm key recovery hoặc backup exclusion theo chính sách dữ liệu.

### 31.4. Tình huống đổi thiết bị

Thiết bị cũ lưu key có thuộc tính ThisDeviceOnly hoặc AndroidKeyStore không migrate; thiết bị mới restore ciphertext nhưng không có key.

Phải xác định trước:

1. Có thể tải report đã sync từ server sau login và backend authorization không?
2. Những drafts offline chưa sync có bắt buộc khôi phục không?
3. Nếu có, key recovery protocol nào được phép và có được kiểm toán không?
4. Nếu không, có loại bản mã không khôi phục khỏi backup và cảnh báo người dùng không?

**Không hứa “khôi phục dữ liệu đầy đủ” khi không có đường lấy key.**

### 31.5. Tình huống app bị kill giữa rotation

- Một số record đã nâng từ keyVersion 2 lên 3.
- Một số record vẫn ở 2.
- App khởi động lại, dùng version metadata để đọc đúng key.
- Resume migration sau khi xác minh dữ liệu cũ/new.
- Chỉ xóa keyVersion 2 khi không còn record phụ thuộc và backup/recovery policy được kiểm chứng.

## 32. Kiểm thử đơn vị và tích hợp: mục tiêu rõ ràng

### 32.1. Crypto primitives

- Với key và AAD đúng, decrypt(encrypt(P)) bằng P.
- Với cùng plaintext/key qua hai phép mã hóa bình thường, nonce mới; không tái dùng IV.
- Sửa một byte ciphertext/tag → decrypt thất bại.
- Đổi AAD account hoặc report → decrypt thất bại.
- Key sai → không trả plaintext.
- Header version sai → lỗi có phân loại, không âm thầm fallback plaintext.
- Trường nonce/truncated tag không hợp lệ → parser từ chối an toàn.
- Với dữ liệu rỗng, UTF-8, binary ảnh và file lớn, hành vi theo contract.

### 32.2. Key lifecycle

- Không tìm thấy key và có ciphertext: recovery/blocked, không tạo key overwrite.
- Key bị invalidate và có dữ liệu: thông báo/đường phục hồi.
- Rotation dừng giữa chừng: restart tiếp tục được.
- Old key chưa bị xóa khi còn record dùng old version.
- Account B không giải mã được A theo policy.
- Backup/restore vào máy mới: outcome theo key-migration policy.
- Session logout khi còn outbox: không trộn token/key hai account.

### 32.3. I/O và UI

- Ghi file thất bại vì hết dung lượng không được báo Saved.
- Staging hoặc WAL còn sau crash: startup reconciliation.
- Preview/thumbnail không rò plaintext ra vùng shared storage.
- UI khi key locked không đánh đồng “không có dữ liệu”.
- WorkManager/BGTaskScheduler stop không làm xóa dữ liệu.
- Các lỗi cryptographic không đưa ciphertext/token/key vào analytics.

## 33. Ma trận 36 ca kiểm thử cho FieldReports

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **ENC01** | Mã hóa rồi giải mã đúng key | Trả plaintext chính xác |
| **ENC02** | Cùng payload mã hóa hai lần | Nonce mới; ciphertext có thể khác |
| **ENC03** | Sửa một byte ciphertext | Tag verification fail |
| **ENC04** | Sửa authentication tag | Không trả plaintext |
| **ENC05** | Dùng AAD account B cho record A | Decrypt bị từ chối |
| **ENC06** | Dùng key sai | Không trả plaintext |
| **ENC07** | Envelope thiếu byte/nonce sai độ dài | Parser từ chối |
| **ENC08** | Version format không hỗ trợ | Lỗi có phân loại |
| **ENC09** | Key alias không tồn tại nhưng ciphertext còn | Không tạo key mới ghi đè |
| **ENC10** | Keystore key bị invalidate | Recovery theo policy |
| **ENC11** | Android reboot chưa first unlock | CE data/key access đúng contract |
| **ENC12** | Android device đang khóa | Chế độ auth-required không bị bypass |
| **ENC13** | StrongBox không hỗ trợ | Fallback hoặc policy deny có chủ đích |
| **ENC14** | Restore Android backup sang máy mới | Không có ciphertext vô dụng bị coi là hợp lệ |
| **ENC15** | iOS File Protection .complete khi lock | Truy cập bị hạn chế đúng policy |
| **ENC16** | iOS AfterFirstUnlock, sau reboot chưa unlock | Không truy cập khi BFU |
| **ENC17** | Keychain ThisDeviceOnly restore sang máy khác | Không giả định key tồn tại |
| **ENC18** | User hủy sinh trắc học | Không giải mã, không xóa data |
| **ENC19** | SQLite WAL/migration | Không lộ plaintext ngoài policy |
| **ENC20** | Tệp ảnh gốc, thumbnail, EXIF | Bảo vệ/loại metadata theo phân loại |
| **ENC21** | Export/share PDF | Chỉ chia sẻ theo quyền và policy |
| **ENC22** | Process kill khi ghi file | Recovery không trả file dở dang |
| **ENC23** | Process kill khi DB transaction | Bất biến data + outbox vẫn đúng |
| **ENC24** | Storage full trong local commit | Không báo Saved |
| **ENC25** | Worker dừng khi key chưa khả dụng | Hoãn/giữ outbox, không đánh dấu hỏng |
| **ENC26** | Logout A, login B | Không hiện báo cáo/ciphertext A |
| **ENC27** | Late async decrypt result từ A | Không render vào UI B |
| **ENC28** | Worker A sau logout | Không dùng token B cho outbox A |
| **ENC29** | Rotation bị kill ở giữa | Resume theo key version |
| **ENC30** | Old key vẫn còn dữ liệu phụ thuộc | Không xóa premature |
| **ENC31** | Migration hoàn tất và được verify | Chỉ khi đó retire old key |
| **ENC32** | Thiết bị mới cần offline draft chưa sync | Có recovery thật hoặc UX cảnh báo đúng |
| **ENC33** | Network timeout sau upload đã commit | Idempotency/reconciliation không tạo trùng |
| **ENC34** | Crash report/log plaintext token | Bộ kiểm tra phát hiện và khắc phục |
| **ENC35** | Dataset hàng nghìn ảnh | Không ANR/OOM, memory có giới hạn |
| **ENC36** | App bị thay đổi quyền server | Giải mã local không được coi là server AuthZ |

**Mức độ:** ENC03/04/05, ENC09/14/17, ENC22–31 và ENC34 thường là các đường rủi ro cao trong sản phẩm có dữ liệu nhạy cảm; ưu tiên theo threat model thực tế.

## 34. Kotlin test và Swift test: không cần log plaintext

### 34.1. Kotlin: test tampering và AAD

Một test instrumented/integration có thể:

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertFails

class LocalAeadTest {
    @Test
    fun sameContextCanDecrypt() {
        val key = loadOrCreateAesKey("test-crypto-key")
        val aad = "A|X|R-104|v1".toByteArray()
        val message = "sample".toByteArray()

        val encrypted = LocalAead.encrypt(key, message, aad)
        val opened = LocalAead.decrypt(key, encrypted, aad)
        assertContentEquals(message, opened)
    }

    @Test
    fun alteredCiphertextCannotDecrypt() {
        val key = loadOrCreateAesKey("test-crypto-key-2")
        val aad = "A|X|R-104|v1".toByteArray()
        val encrypted = LocalAead.encrypt(
            key, "sample".toByteArray(), aad
        )

        val tampered = encrypted.clone()
        tampered[tampered.lastIndex] =
            (tampered.last().toInt() xor 0x01).toByte()

        assertFails {
            LocalAead.decrypt(key, tampered, aad)
        }
    }
}
~~~

**Đây là test định hướng**, cần Android runtime/AndroidKeyStore nên chạy trong môi trường có provider tương thích, không mặc định chạy như JVM unit test thuần. Không xuất message/key/encrypted bytes vào log; test assertion chỉ ghi PASS/FAIL.

### 34.2. Swift: test tag hoặc AAD không hợp lệ

~~~swift
import Foundation
import CryptoKit
import XCTest

final class LocalCryptoTests: XCTestCase {
    func testCorrectAadOpens() throws {
        let key = SymmetricKey(size: .bits256)
        let message = Data("sample".utf8)
        let aad = Data("A|X|R-104|v1".utf8)

        let sealed = try AES.GCM.seal(
            message, using: key, authenticating: aad
        )
        let opened = try AES.GCM.open(
            sealed, using: key, authenticating: aad
        )
        XCTAssertEqual(opened, message)
    }

    func testWrongAadRejects() throws {
        let key = SymmetricKey(size: .bits256)
        let data = Data("sample".utf8)
        let originalAad = Data("A|X|R-104|v1".utf8)
        let otherAad = Data("B|Y|R-104|v1".utf8)

        let sealed = try AES.GCM.seal(
            data, using: key, authenticating: originalAad
        )
        XCTAssertThrowsError(
            try AES.GCM.open(
                sealed, using: key, authenticating: otherAad
            )
        )
    }
}
~~~

**Lưu ý:** Test ở đây kiểm chứng AEAD, không tự kiểm chứng Keychain accessibility/restore. Các ca đó cần integration/device tests riêng.

### 34.3. Tránh test dựa vào ngủ tùy ý

Dùng fault injection/controlled storage adapter cho:

- Fail sau khi ghi file nhưng trước DB commit.
- Fail sau khi ghi new ciphertext nhưng trước cập nhật keyVersion.
- Giả lập unavailable key hoặc auth canceled.
- Giả lập server timeout khi outbox đang chờ.

Không dùng `sleep(100ms)` rồi hy vọng process chết đúng lúc. Với restore/device lock/biometric, bổ sung kiểm thử thủ công trên thiết bị thật.

## 35. Hiệu năng và chi phí khi mã hóa

Mã hóa có chi phí CPU, I/O và memory nhưng không nên biến thành lý do bỏ bảo vệ dữ liệu được phân loại nhạy cảm.

### 35.1. Các quyết định kỹ thuật

- **Payload nhỏ:** AEAD trực tiếp theo record có thể phù hợp.
- **File ảnh lớn:** chọn chiến lược streaming/chunking đã được thiết kế, mỗi chunk có nonce/tag/AAD và format rõ, không tự cắt AES-GCM buffer tùy tiện.
- **Database lớn:** đánh giá field-level vs whole-DB encryption, index/search constraints và migration.
- **Background sync:** hạn chế decrypt không cần thiết; có thể upload ciphertext trực tiếp nếu protocol cho phép.
- **Hot path UI:** không mã hóa/decrypt hàng nghìn ảnh trên main thread.
- **Memory footprint:** đọc toàn bộ file vài GB vào RAM để seal một lần là không phù hợp.
- **Key access:** Keychain/Keystore operations có latency; tránh gọi bất hợp lý trong mỗi thao tác vẽ UI.
- **Biometric prompt:** không yêu cầu xác thực người dùng hàng chục lần cho một thao tác; chọn session/key-use policy cân bằng.

### 35.2. Đo điều gì?

- Thời gian encrypt/decrypt theo kích thước dữ liệu.
- Peak memory, IO latency, main-thread blocking.
- Số lần key unavailable/invalidation (theo error code).
- Tỷ lệ migration complete và recovery failure.
- Số plaintext temporary files còn sót.
- Số lỗi backup/restore, account isolation.
- Tất cả telemetry phải **không chứa key/token/PII/ciphertext payload**.

## 36. Bài tập thực hành

### 36.1. Đề bài

Nhóm bạn phát triển FieldReports trên Android và iOS. Một người dùng A thuộc tenant X tạo **R-104** với thông tin liên hệ, 3 ảnh và outbox offline. Thiết bị có thể:

- Bị khóa khi đang đồng bộ nền.
- Reboot, sau đó chưa được mở khóa lần đầu.
- Đổi từ tài khoản A sang B.
- Restore backup sang điện thoại mới.
- Bị kill khi ghi ảnh hoặc khi đang rotation key v2 → v3.

Thiết kế cũ:

~~~text
Android:
  token = SharedPreferences plaintext
  key = SHA256(accountEmail)
  IV = reportId, dùng lại sau mỗi update
  EncryptedSharedPreferences cũ được thêm mới không xem deprecation

iOS:
  keyBytes lưu UserDefaults
  mọi file dùng cùng mức File Protection mặc định
  worker giả định Keychain luôn truy cập được khi locked

Cả hai:
  mã hóa report body nhưng không bảo vệ thumbnail/EXIF/WAL
  backup ciphertext, không có key recovery
  decrypt fail → tạo key mới rồi ghi đè
  logout A → worker dùng token mới của B
~~~

### 36.2. Nhiệm vụ

1. Phân loại dữ liệu trong report, ảnh, outbox, token và metadata.
2. Lập threat model gồm lost locked device, unlocked compromise, backup copy, account B và plaintext export.
3. Chỉ ra ít nhất **12 vấn đề** trong thiết kế cũ.
4. Phân biệt sandbox, device encryption, app AEAD, Keychain/Keystore và TLS.
5. Thiết kế record format có version, keyId, nonce, tag và AAD.
6. Giải thích tại sao IV = reportId dùng lại gây lỗi AES-GCM.
7. Đề xuất key scope: per-device, per-account, per-report hoặc DEK/KEK.
8. Viết Android Keystore AES key generation và AEAD Kotlin cho một payload nhỏ.
9. Viết CryptoKit AES.GCM seal/open với AAD và Keychain key storage.
10. Chọn iOS Keychain accessibility và File Protection cho UI vs background; giải thích BFU/AFU.
11. Thiết kế Room/SQLite + file staging để local commit không trỏ đến file thiếu.
12. Thiết kế backup/restore khi key ThisDeviceOnly/AndroidKeyStore không migrate.
13. Thiết kế rotation v2 → v3 có checkpoint và recovery sau process death.
14. Giải thích cách giữ data A không xuất hiện ở phiên B.
15. Tạo ít nhất 15 test từ ma trận ENC01–ENC36, có tamper/restore/lock/rotation/logout.
16. Đề xuất release gate, cơ chế log tối thiểu và trải nghiệm khi key unavailable.

### 36.3. Gợi ý tự đối chiếu

<details>
<summary>Mở sau khi tự giải</summary>

**Mã hóa:** Dùng AEAD với nonce unique theo key và authentication tag; AAD ràng buộc account/tenant/report/schema. Key không được tạo từ email hoặc hardcoded string.

**Platform:** Android Keystore giữ key; DataStore/Room không tự có app AEAD. iOS Keychain quản lý secret, File Protection theo trạng thái khóa, CryptoKit thực hiện AES.GCM. Secure Enclave không dùng trực tiếp như kho AES symmetric tùy ý.

**Backup:** Key device-bound không migrate; hoặc exclude ciphertext có thể tải lại, hoặc có key recovery thật cho dữ liệu offline quan trọng.

**Rotation:** Record có keyVersion; rewrap DEK hoặc reencrypt bằng DEK mới; verify từng record và không xóa old key sớm.

**Session:** Data, key và outbox phân vùng account; worker A không dùng token B. Server AuthZ vẫn cần khi đồng bộ.

**Test:** Tag tamper, AAD mismatch, key missing, locked device, BFU, backup restore, storage full, process death, 3 ảnh staging, rotation interruption, account switch và late result.

</details>

## 37. Checklist triển khai và phát hành

- [ ] Đã thống kê PII, credential, media, metadata, outbox, cache và temp files.
- [ ] Có threat model cụ thể; không dùng mã hóa như khẩu hiệu.
- [ ] Dữ liệu không cần thiết được giảm hoặc không lưu local.
- [ ] Phân biệt device encryption, app encryption, TLS và authorization.
- [ ] Dùng AEAD đã được kiểm chứng; không tự chế thuật toán.
- [ ] Nonce/IV độc nhất theo key; tag phải được verify trước dùng plaintext.
- [ ] AAD gắn đúng tài khoản, tenant, record và schema theo contract.
- [ ] Không coi hash/Base64 là mã hóa.
- [ ] Key được sinh bằng CSPRNG/OS cryptographic API phù hợp.
- [ ] Key không hardcode hoặc lưu plaintext cạnh ciphertext.
- [ ] Có DEK/KEK/key scope đúng rủi ro và keyVersion format.
- [ ] Không tự sinh key mới thay thế khi decrypt fail mà dữ liệu cũ còn.
- [ ] Android Keystore được dùng theo key policy có thiết kế.
- [ ] Không giả định mọi khóa Keystore đều phần cứng/StrongBox.
- [ ] Có chính sách CE/DE storage và Direct Boot/BFU.
- [ ] Không thêm mới Jetpack EncryptedSharedPreferences/EncryptedFile deprecated mà bỏ qua migration.
- [ ] Room/SQLite, WAL, journal, migration và debug export đã được đánh giá.
- [ ] Thumbnail/EXIF/PDF export/temp ảnh được phân loại.
- [ ] Android FileProvider/URI grants có phạm vi phù hợp.
- [ ] iOS Keychain accessibility khớp nhu cầu foreground/background.
- [ ] File Protection của iOS phù hợp dữ liệu và khóa.
- [ ] Không coi Secure Enclave là chỗ trực tiếp lưu AES key theo ý muốn.
- [ ] Không đặt mọi key sau biometric khi worker cần chạy không có người.
- [ ] Backup và restore có **đường giải mã thật** hoặc exclusion có chủ đích.
- [ ] Khóa ThisDeviceOnly và AndroidKeyStore được xử lý đúng khi đổi thiết bị.
- [ ] Rotation có checkpoint, rollback/recovery và test process death.
- [ ] Không xóa old key khi còn ciphertext phụ thuộc.
- [ ] Logout và account switch không render/decrypt dữ liệu khác account.
- [ ] Outbox đồng bộ dùng đúng account/session, idempotency và server authz.
- [ ] Lỗi key locked, unavailable, invalidated, tag mismatch có thông báo phù hợp.
- [ ] Không ghi key/token/plaintext vào log, analytics hoặc crash reports.
- [ ] Không hiểu crypto-erasure là xóa vật lý mọi bản sao.
- [ ] Có test tag tamper, AAD mismatch, key loss, locked state, backup restore.
- [ ] Có test app restart/process death, concurrency, rotation và storage full.
- [ ] Có test background tasks Android/iOS với device thật khi cần.
- [ ] Đo CPU/RAM/IO, tránh mã hóa file lớn trên main thread.
- [ ] Có release gate với dữ liệu nhạy cảm, quyền và recovery rõ ràng.

## Tài liệu tham khảo chính thức

Đối chiếu theo SDK, OS, threat model và chính sách của sản phẩm tại thời điểm triển khai. Không coi ví dụ mã ngắn trong bài là một thư viện mã hóa production hoàn chỉnh.

1. [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore).
2. [Android Developers — KeyGenParameterSpec.Builder](https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec.Builder).
3. [Android Developers — KeyProperties](https://developer.android.com/reference/android/security/keystore/KeyProperties).
4. [Android Developers — Direct Boot](https://developer.android.com/privacy-and-security/direct-boot).
5. [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore).
6. [Android Developers — Room](https://developer.android.com/training/data-storage/room).
7. [Android Developers — Data backup overview](https://developer.android.com/identity/data/backup).
8. [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider).
9. [Android Developers — androidx.security.crypto deprecation](https://developer.android.com/reference/kotlin/androidx/security/crypto/package-summary).
10. [Android Developers — AndroidX Security release notes](https://developer.android.com/jetpack/androidx/releases/security).
11. [Apple Developer — Keychain items](https://developer.apple.com/documentation/security/keychain-items).
12. [Apple Developer — Restricting keychain item accessibility](https://developer.apple.com/documentation/security/restricting-keychain-item-accessibility).
13. [Apple Developer — Keychain accessibility values](https://developer.apple.com/documentation/security/item-attribute-keys-and-values).
14. [Apple Developer — FileProtectionType](https://developer.apple.com/documentation/foundation/fileprotectiontype).
15. [Apple Developer — CryptoKit AES.GCM](https://developer.apple.com/documentation/cryptokit/aes/gcm).
16. [Apple Developer — AES.GCM.SealedBox](https://developer.apple.com/documentation/cryptokit/aes/gcm/sealedbox).
17. [Apple Developer — Protecting keys with the Secure Enclave](https://developer.apple.com/documentation/security/protecting-keys-with-the-secure-enclave).
18. [Apple Developer — SecItemAdd](https://developer.apple.com/documentation/security/secitemadd(_:_:)).
19. [Apple Developer — SecItemCopyMatching](https://developer.apple.com/documentation/security/secitemcopymatching(_:_:)).
20. [Apple Developer — LocalAuthentication](https://developer.apple.com/documentation/localauthentication).
21. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
22. [OWASP MASVS — STORAGE](https://mas.owasp.org/MASVS/05-MASVS-STORAGE/).
23. [OWASP MASVS — CRYPTO](https://mas.owasp.org/MASVS/06-MASVS-CRYPTO/).
24. [OWASP MASWE-0001 — Sensitive Data Stored Unencrypted](https://mas.owasp.org/MASWE/MASVS-STORAGE/MASWE-0001/).
25. [OWASP MASWE-0003 — Cryptographic Keys Stored Outside Platform Keystore](https://mas.owasp.org/MASWE/MASVS-STORAGE/MASWE-0003/).
26. [OWASP Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
27. [NIST SP 800-38D — Galois/Counter Mode](https://csrc.nist.gov/pubs/sp/800/38/d/final).
28. [NIST SP 800-57 Part 1 — Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final).
29. [Google Tink — Key management](https://developers.google.com/tink/key-management-overview).
30. [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html).

**Ghi nhớ:** **Mã hóa dữ liệu nhạy cảm không kết thúc ở lệnh encrypt.** Mỗi dữ liệu cần threat model, phạm vi tài khoản, khóa và phiên bản, nonce/tag/AAD đúng, bảo vệ backup/cache, xử lý locked state, rotation, hủy khóa và recovery. Android Keystore và iOS Keychain giúp bảo vệ khóa nhưng không tự giải quyết mọi file/DB. Chỉ khi **key lifecycle, dữ liệu ngoại tuyến và phân quyền backend** được thiết kế cùng nhau, ứng dụng mới thực sự bảo vệ được thông tin mà vẫn không làm người dùng mất dữ liệu vì lỗi khôi phục.
