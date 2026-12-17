# Bảo vệ dữ liệu cục bộ, bản sao lưu và log

## 1. Dữ liệu của ứng dụng không chỉ nằm trên màn hình

Một kỹ thuật viên dùng ứng dụng di động **Sổ tay hiện trường** để tạo nháp báo cáo, chụp ảnh hiện trường, lưu vị trí và đồng bộ lên máy chủ khi có mạng. Tài khoản **A** đăng xuất và người dùng **B** đăng nhập trên cùng điện thoại. Nếu chỉ xóa dữ liệu đang hiển thị nhưng không xử lý các tệp tạm, cache, cơ sở dữ liệu, bản sao lưu và log, B vẫn có thể gặp một trong các tình huống:

- Thấy danh sách hoặc ảnh của A từ cache chưa được phân vùng đúng.
- Khôi phục bản nháp cũ khi cài lại app từ backup mà không có khóa giải mã hợp lệ.
- Đọc được access token từ một tệp JSON hoặc từ log debug.
- Gửi một báo cáo A còn trong hàng đợi ngoại tuyến bằng phiên xác thực B.
- Được đưa một **screenshot/stack trace/analytics event** chứa nội dung báo cáo vào hệ thống hỗ trợ khách hàng không có quyền truy cập dữ liệu đó.

Đây không phải cùng một lỗi. **Lưu trữ nội bộ, quản lý khóa, sao lưu/khôi phục, cache, xóa dữ liệu và ghi log** đều có ranh giới bảo vệ khác nhau. Một công cụ được thiết kế đúng cho khóa bảo mật có thể không phù hợp để lưu 500 MB ảnh; một cache được phép xóa bất kỳ lúc nào không thích hợp cho nháp chưa đồng bộ; một `Cache-Control: no-store` không tự xóa chuỗi nhạy cảm mà lập trình viên đã ghi vào log.

Bài thuộc chương **Bảo mật ứng dụng** trong module **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS dùng SDK gốc, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. `SPECIAL_NOTE` được giao rỗng. Các tài khoản, tệp, thời điểm và dữ liệu bài tập đều là **fixture đào tạo**, không phải dữ liệu cá nhân hoặc kết quả kiểm thử đã chạy.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập **data inventory** theo độ nhạy, nguồn gốc, nhu cầu lưu trữ, sao lưu, retention và quyền xóa.
2. Giải thích **sandbox, encryption at rest, device-protected keys, app-level encryption, backup encryption** và vì sao chúng không thay thế authorization.
3. Chọn đúng Android **internal storage/Room/DataStore/Keystore/`noBackupFilesDir`**, không đưa secret vào SharedPreferences plaintext, external/public storage hay Logcat.
4. Cấu hình kiểm soát **Android Auto Backup và device-to-device transfer** theo OS/API level, đồng thời kiểm restore khi key không di chuyển.
5. Chọn đúng **Keychain accessibility và file Data Protection** trên iOS, hiểu lớp `ThisDeviceOnly`, first-unlock, background availability và migration.
6. Phân biệt **iOS iCloud/device backups**, `Caches`, Application Support, Documents, URLResourceValues và dữ liệu cần loại khỏi backup.
7. Xây dựng policy **xóa/cắt quyền theo account, logout, reinstall, cloud restore, device migration, key invalidation** mà không làm mất nháp chưa sync ngoài ý muốn.
8. Thiết kế **structured logs, privacy redaction, crash reports** không chứa token, vị trí, ảnh, report body và nhận biết hashing ID không đồng nghĩa ẩn danh.
9. Test các nhánh offline, process death, backup/restore và sự kiện lỗi mã hóa bằng fixture được phép, ghi bằng chứng mà không lộ dữ liệu thật.
10. Chuyển phát hiện từ debugger/security review thành **regression tests và release checklist** cho cả Android/iOS.

### 1.2. Tình huống xuyên suốt

| Ký hiệu | Ý nghĩa trong bài | Điều kiện bảo vệ |
|---|---|---|
| `A`, `B` | Hai tài khoản thử trên cùng thiết bị. | Không đọc hoặc ghi dữ liệu chéo. |
| `DRAFT-101` | Nháp A có 20 phút nội dung chưa đồng bộ. | Bền qua restart; không bị cache eviction xóa. |
| `PHOTO-201` | Ảnh hiện trường A, có thể chứa EXIF/GPS. | Không vào public gallery/backup/log trái policy. |
| `AT-A1`, `RT-A1` | Giá trị tên giả cho access/refresh token. | Chỉ lưu theo secure credential policy, không log. |
| `OP-301` | Operation gửi nháp A trong outbox. | Chạy với owner A; key ổn định; không gửi bằng B. |
| `LOG-401` | Sự kiện “sync_failed” giả. | Chỉ ghi category/result/latency, không raw payload. |
| `K-A` | Khóa dữ liệu cục bộ liên quan thiết bị/phiên A. | Có kế hoạch backup/restore khi key không di chuyển. |
| `t0/t1/t2` | Mốc thời gian giả để sắp xếp events. | Không suy đây là thời gian thiết bị thật. |

Không cộng dồn dữ liệu các ca thực hành độc lập. Không dùng secret thật trong ví dụ, ảnh người dùng thật hay log sản xuất để làm bài lab.

## 2. Mô hình đe dọa: bảo vệ khỏi ai, trong tình huống nào?

### 2.1. Xác định tài sản và tác nhân

| Tài sản | Rủi ro | Tác nhân/đường đi |
|---|---|---|
| Token/credential | Chiếm phiên, gửi API trái quyền. | Malware/backup/log/clipboard/debugger. |
| Nháp và nội dung báo cáo | Lộ thông tin khách hàng, mất công sức người dùng. | Account switch, cache, restore, bị xóa ngoài ý muốn. |
| Ảnh/âm thanh/vị trí | Dữ liệu riêng tư/định vị/nhận diện. | External media, EXIF, thumbnail, crash attachment. |
| DB và tệp đính kèm | Truy xuất dữ liệu offline sau mất máy. | File extraction, backup leak, cấu hình debug. |
| Encryption keys | Giải mã dữ liệu hoặc làm mất khả năng restore. | Key export sai, thiết bị bị reset, Keystore invalidation. |
| Log/analytics/crash report | Tái dựng hành vi/PII, khóa bí mật. | SDK bên thứ ba, log retention, support ticket. |
| Outbox metadata | Operation chạy sai account, duplicate reports. | Logout/login, background job, restored stale state. |

### 2.2. Các mức đối thủ và giới hạn

- **Người dùng bình thường khác trên cùng thiết bị:** cần sandbox/account isolation, logout cleanup và quyền truy cập UI/backend.
- **Người có máy đã mất, còn khóa màn hình:** bảo vệ bằng OS device encryption, Keychain/Keystore, Data Protection và timeout của phiên.
- **Người kiểm soát backup/thiết bị mới:** cần rules lọc dữ liệu, kiểm migratability và key restore.
- **Malware trong process, thiết bị root/jailbreak, debugger có đặc quyền:** có thể quan sát dữ liệu khi app đã giải mã trong RAM. **Không** hứa encryption at rest phòng được mọi runtime compromise.
- **Nhân viên vận hành/analytics vendor:** hạn chế log/telemetry, scope quyền truy cập, retention và kiểm soát xuất dữ liệu.

Security control phải gắn với threat model. Tắt backup có thể giảm bề mặt rò dữ liệu nhưng cũng khiến người dùng mất nháp khi mất điện thoại. Mục tiêu là **chọn chính sách có chủ đích**, không phải tối đa một cờ cấu hình.

### 2.3. Bốn bất biến bảo mật

**I1 — Owner isolation:** mọi dữ liệu persistent/cache/outbox có owner rõ; dữ liệu A không trở thành dữ liệu B khi chuyển phiên.

**I2 — Secrets lifecycle:** credential chỉ tồn tại trong secure storage đúng nhu cầu, không vào log/backup tùy tiện; được thu hồi theo policy và không resurrect sau logout/reinstall.

**I3 — Durability đúng loại:** nháp chưa sync phải survive process death nếu yêu cầu sản phẩm; cache có thể evict phải không là bản duy nhất.

**I4 — Backup/restore integrity:** sau restore, app không dùng nhầm khóa cũ/phiên khác; không khởi chạy pending tasks khi chưa xác thực lại.

### 2.4. Mô hình hóa đường đi

~~~mermaid
flowchart TD
  USER[User A input] --> DOMAIN[Domain data + account owner]
  DOMAIN --> DB[(Private DB + file storage)]
  DOMAIN --> OUTBOX[(Durable outbox)]
  DOMAIN --> CACHES[Memory / disk cache]
  DOMAIN --> SECRET[Token/credential]
  SECRET --> SAFE[Keystore / Keychain]
  DB --> BK[Backup/restore scope]
  OUTBOX --> BK
  CACHES --> EVICT[Evict or sanitize]
  DOMAIN --> EVENT[Sanitized event]
  EVENT --> LOG[Local logs / crash / analytics vendor]
  OUTBOX --> NET[Authenticated server sync]
  BK --> RESTORE[Restored app before login]
  RESTORE --> GUARD[Validate account, key, revision and schema]
~~~

Một log không phải cache backup nhưng vẫn có thể tồn tại ở console, bug report hay vendor portal; một tệp trong sandbox không đương nhiên được loại khỏi cloud backup.

## 3. Phân loại dữ liệu trước khi chọn nơi lưu

### 3.1. Data inventory thực hành

| Dữ liệu | Độ nhạy | Lưu ở đâu? | Backup? | Log? | Xóa khi nào? |
|---|---|---|---|---|---|
| Access token | Rất cao | Keystore-backed/keychain policy | Thường không migrate nguyên phiên | Không | Logout/revocation/expiry. |
| Refresh token | Rất cao | Secure credential store | Policy nghiêm; thường cần login lại sau device transfer | Không | Logout/rotation/revocation. |
| DRAFT-101 nội dung | Cao | App-private durable DB/file, bảo vệ phù hợp | Theo product + encryption/recovery design | Không nội dung | Sync + retention/user deletion. |
| PHOTO-201 original | Cao | App-private durable file hoặc scoped media nếu chủ ý | Chỉ khi đã có chủ đích | Không ảnh/EXIF | Theo policy, tránh xóa trước sync. |
| Ảnh thumbnail | Trung bình/cao | Account-scoped cache | Thường loại backup | Chỉ event category | Evict/logout/expiry. |
| Danh sách catalog công khai | Thấp | HTTP/disk cache | Thường không cần | Có thể metric | TTL/eviction. |
| Session account ID | Trung bình | App-private metadata | Chỉ khi cần, không đồng nghĩa credential | Pseudonymized scope | Logout/đổi account. |
| Outbox OP-301 | Cao | Durable DB, owner/key rõ | Cần thiết kế riêng | Operation category/opaque correlation | Server ACK + retention. |
| Crash stack trace | Có thể nhạy cảm | Memory rồi report provider hạn chế | Không dùng app data backup mặc định | Đã làm sạch | Retention/consent policy. |
| Analytics event | Tùy fields | Vendor queue với access controls | Không sao lưu thừa | Không PII mặc định | TTL/sampling/deletion. |

Độ nhạy không cố định theo tên kiểu: một field `title` có thể chứa số điện thoại/địa chỉ nếu user gõ; một file `.jpg` có thể chứa vị trí GPS. Luôn xét **giá trị thực, mục đích và owner**, không chỉ extension.

### 3.2. Lưu ít nhất có thể

Trước khi mã hóa cả database, hãy hỏi dữ liệu này có cần lưu không. Không lưu refresh token nếu app dùng luồng session không yêu cầu token bền; không copy EXIF location nếu sản phẩm không cần; không cache toàn bộ JSON 10 MB khi màn chỉ cần 5 field; không biến stack trace thành bug report chứa raw request headers.

### 3.3. Các mục tiêu xung đột

| Mục tiêu | Quyết định thiết kế |
|---|---|
| Bảo vệ secret khi máy mất | Keystore/Keychain + OS protection, access policy. |
| Đọc nháp khi offline | Durable private DB/file; có khóa sử dụng được đúng trạng thái máy. |
| Phục hồi sau chuyển máy | Server sync, user-approved encrypted export hoặc backup có key migration plan. |
| Không rò dữ liệu sau logout | Per-account isolation, credential deletion, cache cleanup và background cancellation/guards. |
| Điều tra lỗi production | Structured metadata-only logs, redaction, limited retention. |

Không thể đảm bảo đồng thời “**khóa chỉ ở thiết bị cũ**” và “**chuyển backup sang thiết bị mới vẫn tự giải mã tất cả nội dung bằng khóa cũ**” nếu không có một recovery mechanism khác. Đây là **trade-off kiến trúc**, không phải lỗi công cụ.

## 4. Nhiều lớp bảo vệ: sandbox, mã hóa, khóa và quyền

### 4.1. Sandbox là ranh giới mặc định, không phải permission chung

Android/iOS cấp app-private sandbox cho code của từng ứng dụng. Người dùng/app khác không được đọc trực tiếp file private theo mô hình OS thông thường, nhưng dữ liệu vẫn có thể qua backup, debug builds, exported content provider, app group, compromised process hoặc thiết bị có đặc quyền. Sandbox **không tự mã hóa từng file ở cấp app**, và mã hóa không tự thay sandbox.

### 4.2. Phân biệt ba lớp mã hóa

1. **Device/OS encryption:** hệ điều hành bảo vệ dữ liệu khi device locked/offline theo khả năng và cấu hình. Không tự xử lý owner/logout.
2. **App-level encryption at rest:** app mã hóa nội dung hoặc DB file; cần quản lý key, IV/nonce, authenticated cipher, backup/recovery.
3. **Transport encryption:** TLS bảo vệ dữ liệu lúc truyền, **không** bảo vệ bản sao tại server, local cache, log hoặc backup.

### 4.3. Quy tắc mật mã thực tế

- Ưu tiên **API mật mã chuẩn của hệ điều hành**, không tự thiết kế cipher/protocol.
- Dữ liệu cần bảo mật cả toàn vẹn: dùng **AEAD** như AES-GCM hoặc ChaCha20-Poly1305 khi platform/backend phù hợp, không dùng AES-ECB hoặc “XOR obfuscation”.
- Nonce/IV phải được sinh và xử lý đúng theo thuật toán; **không reuse nonce với cùng key** cho AES-GCM.
- Key ở Keystore/Keychain có thể giới hạn export/migration; không đặt secret key hardcoded trong source hoặc `BuildConfig`.
- Ciphertext nên có **versioned envelope** gồm thuật toán/key ID/nonce/ciphertext/tag để hỗ trợ rotation, không lưu khóa trong envelope.
- Mã hóa toàn bộ DB/file có cost CPU, memory, migration và restore; cần benchmark và test corrupted state.
- App-level encryption **không** bảo vệ nội dung đã decrypt ở RAM trên thiết bị bị compromise hoàn toàn.

### 4.4. Giữ authorization ở backend

Nếu người dùng B sửa ID trong local DB để yêu cầu dữ liệu A, server phải xác minh principal/ACL. **Không** dùng việc client mã hóa file làm bằng chứng request đã được authorized. Ranh giới tối thiểu: backend account-scoped access, signed authentication, domain ownership và log redaction.

## 5. Android: chọn nơi lưu đúng mức bảo vệ và độ bền

### 5.1. Bảng lưu trữ Android

| Công cụ/thư mục | Hợp với | Quy tắc quan trọng |
|---|---|---|
| `context.filesDir` | App-private files bền, không chỉ cache. | Có thể thuộc Auto Backup nếu không bị loại theo rules; cần phân vùng owner. |
| `context.noBackupFilesDir` | App-private files **không tự backup**, có thể sống qua process death. | Không là cache tự động, nhưng **mất khi gỡ cài đặt**; không thích hợp làm bản duy nhất cần chuyển máy. |
| `context.cacheDir` | Thumbnails, parse cache, derivative tải/tạo lại. | OS có thể dọn; không làm nguồn duy nhất cho DRAFT-101. |
| Room/SQLite DB | Domain rows, revisions, outbox, drafts. | SQLite trong app sandbox **không mặc định app-level encrypted**; file backup rules cần rõ. |
| DataStore/SharedPreferences | Preferences và settings nhỏ. | Không lưu refresh token plaintext; có thể được sao lưu theo rules. |
| Android Keystore | Cryptographic keys hoặc thao tác khóa được hệ thống bảo vệ. | Không dành cho file lớn/ảnh; keys có lifecycle và restore limitations. |
| App-specific external files | Media có yêu cầu cụ thể theo SDK. | External/app-scoped không đồng nghĩa mức bảo vệ tương tự internal cho mọi loại dữ liệu. |
| MediaStore / công khai | Nội dung user chủ động xuất ra gallery/tài liệu. | Có thể bị app khác/backup của media/đồng bộ cloud truy cập. |

`Context.getNoBackupFilesDir()` được OS loại khỏi Auto Backup mặc định; **không** suy mọi nơi lưu trong sandbox đều bị loại. Quản lý lifecycle của file, disk pressure, migration và user delete ngay cả khi path private.

### 5.2. Quyết định theo tính chất

~~~text
AT-A1 / RT-A1             -> credential store / Keystore-backed design
DRAFT-101 unsynced        -> durable Room/private files with owner + recovery
PHOTO-201 original        -> durable private media until confirmed sync
PHOTO-201 thumbnail       -> cacheDir with owner-scoped key
public catalog/icon       -> HTTP/app cache with TTL
diagnostic event LOG-401  -> structured short-retention sanitized telemetry
server API response 403   -> no persistent private stale copy for new account
~~~

Các đường dẫn có tên “private” không đủ để bảo đảm confidentiality nếu app copy dữ liệu vào exported `ContentProvider`, gửi `Intent` với URI grants quá rộng hoặc in toàn bộ vào Logcat.

### 5.3. Path traversal và tên file

Không ghép raw user input làm file path, ví dụ `filesDir.resolve(userProvidedName)` khi tên chứa `../` hoặc dấu phân cách. Tạo file ID do app kiểm soát, normalize/canonicalize nếu phải xử lý path, giới hạn cho phép trong base directory, tránh symlink surprises. Một file được phép chia sẻ qua `FileProvider` nên cấp URI grant có phạm vi hẹp và thời gian cần thiết.

### 5.4. Không tin app-private external storage là nơi đặt secret

App-specific external storage được điều chỉnh theo Android version và media permissions nhưng không nhất thiết có cùng đặc tính với internal storage trong mọi tình huống. Đặc biệt đừng đặt access token/khóa giải mã, DB private hay log chứa payload ở shared/public storage. Khi cần chia sẻ file cho user, tạo **bản xuất có chủ đích**, loại metadata không cần và dùng SAF/share sheet phù hợp.

### 5.5. Phân vùng ngay tại schema

~~~kotlin
data class DraftRecord(
    val accountId: String,
    val draftId: String,
    val localRevision: Long,
    val hasUnsyncedChanges: Boolean,
    val encryptedBodyReference: String
)
~~~

Nên có key dữ liệu theo `accountId/draftId` và điều kiện query owner. `accountId` không phải quyền truy cập; user B không được đọc A chỉ vì SQL `WHERE` bị quên. Khi app dùng nhiều profiles/tenant, owner scope cần đủ fields và backend ACL.

## 6. Android Keystore: tạo và dùng khóa mà không đưa khóa vào code

### 6.1. Vai trò thực sự

Android Keystore có thể bảo vệ **khóa mật mã** và cho phép thao tác mật mã mà app không nhận raw key material đối với key không export; mức bảo vệ phần cứng/TEE/StrongBox phụ thuộc thiết bị, thuật toán, chính sách. Không nói mọi Android Keystore key đều nằm trong StrongBox. OS file-based encryption vẫn độc lập với app-level AES.

### 6.2. Mã minh họa AES-GCM cho payload nhỏ

~~~kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

private const val KEY_ALIAS = "field-notes-local-v1"

fun getOrCreateKey(): SecretKey {
    val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
    (store.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }

    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore"
    )
    generator.init(
        KeyGenParameterSpec.Builder(
            KEY_ALIAS,
            KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT
        )
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .setRandomizedEncryptionRequired(true)
            .build()
    )
    return generator.generateKey()
}

data class EncryptedBlob(val iv: ByteArray, val ciphertextAndTag: ByteArray)

fun encryptSmallBlob(key: SecretKey, plain: ByteArray): EncryptedBlob {
    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(Cipher.ENCRYPT_MODE, key)
    return EncryptedBlob(
        iv = cipher.iv.copyOf(),
        ciphertextAndTag = cipher.doFinal(plain)
    )
}

fun decryptSmallBlob(key: SecretKey, blob: EncryptedBlob): ByteArray {
    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        GCMParameterSpec(128, blob.iv)
    )
    return cipher.doFinal(blob.ciphertextAndTag)
}
~~~

**Giới hạn demo:** key alias cố định chỉ minh họa, không chia key global cho nhiều accounts thật mà thiếu owner isolation. Cần lưu envelope có version, IV, ciphertext/tag, kiểm ciphertext integrity và xử lý `AEADBadTagException`/key invalidation/restore. AES-GCM **không được reuse IV/nonce với cùng key**; đoạn này để provider sinh IV mới mỗi lần encrypt, nhưng production phải kiểm toàn bộ key lifecycle. Không dùng `encryptSmallBlob` để đọc file 500 MiB một lần vào RAM; chọn streaming authenticated encryption/library đã được review hoặc giải pháp DB/file encryption phù hợp.

### 6.3. Keystore không thay user authentication và backend permission

Có thể cấu hình yêu cầu user authentication cho một số keys nếu workflow đòi hỏi, nhưng khi khóa màn/biometric enrollment thay đổi, key có thể bị invalidated theo policy. Đối với background sync không thể luôn gọi biometric prompt; cần cân bằng accessibility, key availability và app lifecycle. Server vẫn phải xác minh token và quyền của A cho mỗi request; Keystore bảo vệ key at rest, không xác minh owner của report.

### 6.4. Không sao lưu key bằng cách gọi `getEncoded()`

Keystore-backed key thường không cho export raw material; **đừng** cố ép export sang JSON để backup. Nếu ciphertext được Android Auto Backup copy sang máy mới nhưng key không đi theo, app không thể decrypt. Đây là một lỗi restore thường gặp, phải test và chọn rõ: exclude ciphertext/device-bound storage, hoặc dùng user-approved recovery key/sync/server rehydration theo threat model.

### 6.5. Key invalidation và ciphertext corrupt

Phân biệt:

- Key alias không tồn tại sau reinstall/restore.
- Key bị vô hiệu do bảo vệ user-auth/biometric policy.
- Data/tag bị chỉnh hoặc storage corrupt → authenticated decryption fail.
- Data thuộc account A nhưng key B được chọn.
- Migration từ format v1 sang v2 không còn giải mã đúng.

**Không** bắt mọi lỗi decrypt rồi tự động xóa nháp chưa sync. Có thể phải hiển thị “không thể mở bản lưu”, giữ ciphertext để recovery, tránh gửi raw data vào support ticket; định nghĩa rõ khi nào reset theo sự đồng ý của user và retention policy.

## 7. Android Room, file encryption và vòng đời dữ liệu

### 7.1. Room không tự biến SQLite thành “mã hóa ứng dụng”

Room cung cấp schema/DAO/transaction và bảo vệ qua Android app sandbox nhưng **không mặc nhiên mã hóa toàn bộ database bằng khóa riêng của app**. Nếu threat model yêu cầu app-level DB encryption, cần giải pháp được duy trì/kiểm thử (ví dụ SQLCipher-compatible integration tùy stack), mô hình quản lý khóa, backup/restore và migration. Đừng mô tả “Room + Keystore” là DB encryption nếu code thật chưa tích hợp cipher layer.

### 7.2. Ba mức data-at-rest

| Mức | Ví dụ | Điều còn thiếu |
|---|---|---|
| Sandbox + OS encryption | Room DB thông thường ở internal storage. | Nếu cần bí mật trước process compromise hoặc backup extraction phải xét bổ sung. |
| Encrypt selected fields/files | Body DRAFT-101 encrypted, metadata index ít nhạy cảm. | Metadata có thể vẫn tiết lộ thời gian/owner/số record; queries/rotations phức tạp. |
| Full DB encryption | DB file encrypted bằng khóa runtime/Keystore-wrapped. | Migration, WAL/caches, backup portability, key recovery và performance. |

Không mã hóa từng string tùy tiện bằng “Base64” hay XOR. Có thể dùng OS security/data protection đủ cho threat model của dữ liệu ít nhạy cảm; **mã hóa nhiều lớp không thay thế việc lưu ít dữ liệu hơn**.

### 7.3. Transaction lưu nháp và outbox

~~~text
BEGIN durable transaction for owner A:
  upsert DRAFT-101 with bodyRef and localRevision=8
  insert OP-301 with owner A, stable idempotency key
  mark state LocalSavedAndQueued
COMMIT

Only after confirmed commit:
  UI = "Đã lưu trên thiết bị, chờ đồng bộ"
~~~

Nếu app hiển thị “Đã đồng bộ” trước backend ACK, đó là lỗi correctness, không chỉ vấn đề UX. Không lưu bản gốc duy nhất trong `cacheDir` rồi coi đó là bản nháp durable.

### 7.4. Dọn tệp không orphan

Một ảnh `PHOTO-201` có thể nằm trong staging, reference DB chưa commit, hoặc row DB tồn tại mà file bị xóa. Dùng commit protocol rõ: tạo tệp private → xác minh nội dung/size → atomically record reference theo giới hạn OS → cleanup staging theo job id và retention. Khi xóa media, kiểm các derivatives/thumbnails/export copies trong phạm vi app và không hủy bản user chưa sync vì “cache expired”.

### 7.5. File deletion không bảo đảm xóa mọi bản sao vật lý

Xóa file/row ở app không đồng nghĩa tất cả cloud backup, snapshot, log, vendor telemetry và flash storage đã bị overwrite vật lý. Tránh hứa **secure wipe tuyệt đối**. Dùng crypto-erasure khi phù hợp (hủy khóa decrypt + xóa ciphertext), có policy xóa ở server/backups và giải thích giới hạn của retention windows.

## 8. Android Auto Backup và Device-to-Device: phải cấu hình theo hai đường

### 8.1. Vì sao `allowBackup=false` chưa đủ trong mọi trường hợp?

Trên một số thiết bị/target Android 12+, `android:allowBackup="false"` ngăn cloud backup nhưng **không nhất thiết chặn device-to-device transfer** do behavior OEM. Tài liệu Android yêu cầu xem cả rules cho cloud và D2D. Với app target API 31+ chạy Android 12+, dùng `android:dataExtractionRules`; vẫn cần `android:fullBackupContent` cho Android 11 trở xuống nếu hỗ trợ dải OS cũ. Phiên bản/cross-platform transfer mới có thể bổ sung hình thức chuyển dữ liệu, phải kiểm khi target có hỗ trợ.

### 8.2. Manifest mẫu

~~~xml
<application
    android:allowBackup="true"
    android:fullBackupContent="@xml/backup_rules"
    android:dataExtractionRules="@xml/data_extraction_rules">
    <!-- Other app components. -->
</application>
~~~

Đây là **một cấu hình mẫu cho app cho phép backup có chọn lọc**, không khẳng định phù hợp mọi sản phẩm. Nếu quyết định tắt backup, phải đánh giá device transfer và kiểm OEM/OS. `android:allowBackup` không là “cờ mã hóa” backup và cũng không làm file trong app sandbox tự biến mất.

### 8.3. Rules Android 12+ (API 31+)

Ví dụ file `res/xml/data_extraction_rules.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup disableIfNoEncryptionCapabilities="true">
        <exclude domain="database" path="." />
        <exclude domain="sharedpref" path="." />
        <exclude domain="file" path="sensitive_media/" />
        <exclude domain="file" path="session_state/" />
    </cloud-backup>
    <device-transfer>
        <exclude domain="database" path="." />
        <exclude domain="sharedpref" path="." />
        <exclude domain="file" path="sensitive_media/" />
        <exclude domain="file" path="session_state/" />
    </device-transfer>
</data-extraction-rules>
~~~

Policy ví dụ **loại toàn bộ DB/shared preferences và một số thư mục nhạy cảm** khỏi cả cloud và device transfer. Không phù hợp nếu người dùng cần tự restore **nháp duy nhất** từ DB lên máy mới mà không có server sync/export riêng. Nếu cần backup một tập dữ liệu, phải đặt nó trong domain/file được cho phép và mã hóa/recovery thích hợp; kiểm app-private files nằm ngoài exclude pattern không vô tình chứa secret. `disableIfNoEncryptionCapabilities` không tác động như một rào cản D2D tổng quát.

### 8.4. Rules cho thiết bị Android 11 trở xuống

Ví dụ file `res/xml/backup_rules.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <exclude domain="database" path="." />
    <exclude domain="sharedpref" path="." />
    <exclude domain="file" path="sensitive_media/" />
    <exclude domain="file" path="session_state/" />
</full-backup-content>
~~~

Hai rules phải được review **cùng nhau** với manifest/target/minSdk; Android thay đổi behavior qua các phiên bản. Không dùng wildcards/regex tuỳ ý trong đường dẫn exclude; kiểm path thực tế theo Android backup domain semantics. `noBackupFilesDir`/cache directories có exclusions riêng, không nên đưa dữ liệu muốn backup vào đó.

### 8.5. Backup không có nghĩa phiên đăng nhập vẫn được tin

Sau restore, app phải rehydrate state dưới trạng thái **chưa xác thực** nếu credentials không hợp lệ/migratable. DRAFT-101 có thể tồn tại nhưng key bị thiếu; hoặc key còn ở thiết bị cũ nhưng cloud backup mang ciphertext sang máy mới. UI phải xử lý “không thể mở dữ liệu” an toàn, không lấy token tài khoản B để thử giải mã bản A.

## 9. Android: kiểm thử backup/restore thay vì tin vào XML

### 9.1. Ma trận bắt buộc

| Kịch bản | Điều cần kiểm |
|---|---|
| Android 11/API 30 hoặc cũ hơn có hỗ trợ | `fullBackupContent` exclusions hoạt động; không vô tình backup DB/token. |
| Android 12+/API 31+ theo target tương ứng | `dataExtractionRules` cloud và D2D phù hợp. |
| Restore lên **cùng thiết bị** | Token/session policy, encrypted file accessibility và account isolation. |
| Restore lên **thiết bị mới** | Keystore key không có thì reauth/recovery, không crash hoặc xóa nháp im lặng. |
| Device-to-device copy | Đường truyền D2D có thể không theo cờ allowBackup như cloud. |
| App reinstall không kèm backup | Không giả Keychain/Keystore/data giống restore; bắt đầu state phù hợp. |
| Key invalidated / auth change | Recovery state rõ, không nuốt lỗi rồi tạo token mới và gán nó cho A. |
| Pending outbox OP-301 trong backup | Không auto sync khi chưa xác minh owner và idempotency contract. |

Đường kiểm thử restore phụ thuộc thiết bị/emulator và các hệ thống backup/đăng nhập thực tế; không thử với tài khoản sản xuất hoặc lấy file backup người khác. Nếu không có D2D test setup, ghi **NOT TESTED/INCONCLUSIVE**, không khẳng định cờ XML đã bảo vệ mọi đường.

### 9.2. Xác minh bằng marker an toàn

Đặt fixtures như `TEST_DB_MARKER_A` trong DB, `TEST_TOKEN_SHOULD_NOT_BACKUP` **không phải token thật** trong vùng credential test, và `PUBLIC_PREF_MARKER` trong preference không nhạy cảm. Sau backup/restore, chỉ kiểm *presence/absence* của marker và khả năng mở dữ liệu. Không xuất raw backup với dữ liệu thật vào CI artifact.

### 9.3. Kịch bản restore không có key

~~~mermaid
sequenceDiagram
    participant Old as Android old device
    participant Backup as Backup transport
    participant New as Android new device
    Old->>Old: Encrypt DRAFT-101 with Keystore key K-A
    Old->>Backup: Backup ciphertext by misconfigured rule
    Backup-->>New: Restore ciphertext
    Note over New: Keystore key K-A not migrated
    New->>New: Decrypt fails: key missing
    New-->>New: Keep data quarantined / reauth / recovery
~~~

**Quyết định thiết kế đúng** có thể là loại ciphertext device-bound khỏi backup, hoặc đồng bộ bản nháp đã được server authorized/encrypted, hoặc user-controlled encrypted export có recovery key. Không tự export raw Keystore key để “sửa” bài toán.

### 9.4. App update và migration

Nếu version 2 đổi vị trí file/DB, backup rules path cũ có thể không còn khớp. Test update từ version cũ bằng fixtures, kiểm sidecars của SQLite/WAL, exported archives, in-app web data và cache subdirectories. Không dùng `exclude domain="database" path="drafts.db"` rồi quên các file liên quan nếu policy bảo vệ yêu cầu toàn bộ; nên chọn phạm vi quy tắc đơn giản đủ bao phủ.

### 9.5. Cảnh báo về thư viện mã hóa cũ

Một số API thuộc `androidx.security:security-crypto` (ví dụ `EncryptedSharedPreferences`) đã bị đánh dấu **deprecated** ở các phiên bản mới. Không trình bày chúng như lựa chọn mặc định không cần xem xét. Khi bảo trì app cũ, đọc API status/version, kế hoạch migration, backup exclusions và chọn thiết kế hiện còn được duy trì; **không** đổi sang SharedPreferences plaintext để “chữa” vấn đề deprecated.

## 10. iOS: Keychain là nơi quản lý secret, không phải Documents

### 10.1. Keychain dùng để làm gì?

`Keychain Services` cho lưu secret/credential dưới protection classes. Nó khác `UserDefaults` và khác iOS sandbox files. `UserDefaults` phù hợp settings không nhạy cảm; không đặt refresh token, user password, private key raw hoặc dữ liệu đăng nhập vào UserDefaults dạng plaintext.

### 10.2. Các accessibility classes thông dụng

| Class | Khi nào truy cập? | Di chuyển khi backup/restore sang thiết bị khác? | Dùng cho |
|---|---|---|---|
| `kSecAttrAccessibleWhenUnlocked` | Khi thiết bị đang unlock. | Có thể migrate theo điều kiện backup hỗ trợ. | Credential foreground có nhu cầu di chuyển. |
| `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` | Khi unlock. | **Không migrate sang thiết bị khác**. | Secret gắn thiết bị cần foreground. |
| `kSecAttrAccessibleAfterFirstUnlock` | Sau lần unlock đầu kể từ boot. | Có thể migrate theo cơ chế phù hợp. | Background use cần quyền sau first unlock. |
| `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly` | Sau lần unlock đầu, gắn thiết bị. | **Không migrate sang thiết bị khác**. | Background secret nhưng không chuyển máy. |
| `kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly` | Chỉ trên thiết bị có passcode, lúc unlocked. | **Không migrate**. | Secret rất nhạy cảm; xóa khi user tắt passcode. |

`ThisDeviceOnly` **không** nghĩa Keychain item “biến mất khi app bị gỡ” trong mọi trường hợp. iOS Keychain items có lifecycle khác app container; không dựa vào uninstall như một cơ chế logout/revocation bảo đảm. Nếu Keychain còn một token sau reinstall, app vẫn phải xử lý “fresh install” theo app/session policy.

### 10.3. Background trade-off

`WhenUnlocked` giới hạn access khi locked; `AfterFirstUnlock` cho phép access sau lần mở khóa đầu sau boot, ngay cả khi user khóa lại, nên có thể phù hợp một số background transfers. Đổi sang mức ít hạn chế hơn chỉ để background sync chạy không phải quyết định miễn phí: threat model phải cân nhắc token exposure window, user expectations và server revocation. Có thể chọn **không sync data nhạy cảm khi máy locked**.

### 10.4. `ThisDeviceOnly` và iCloud Keychain synchronizable

Keychain `kSecAttrSynchronizable` là lựa chọn riêng. Item có accessibility suffix `ThisDeviceOnly` không được đồng bộ bằng cơ chế này theo API constraints. Không suy “mọi Keychain item đều tự iCloud sync” hoặc “mọi item đều nằm trong app backup”. Kiểm accessibility, synchronizable và backup mode của sản phẩm thật.

### 10.5. Token và key không có cùng lifecycle

Refresh token cần rotate/revoke theo IdP; encryption key gắn file có thể cần giữ để đọc nháp offline cũ trong thời gian được phép. **Không dùng một token làm encryption key**, không gán việc logout chắc chắn xóa mọi key dữ liệu nếu user đã được phép giữ nháp offline. Phải có policy cho từng loại secret và khả năng khôi phục.

## 11. Swift Keychain Services: lưu, đọc và xóa secret với policy rõ

### 11.1. Mã lưu secret minh họa

~~~swift
import Foundation
import Security

enum CredentialStoreError: Error {
    case keychainStatus(OSStatus)
}

func storeRefreshToken(_ token: Data, account: String) throws {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "field-notes.refresh-token",
        kSecAttrAccount as String: account
    ]

    // Update existing item without first deleting the only credential.
    let updatedValues: [String: Any] = [
        kSecValueData as String: token,
        kSecAttrAccessible as String:
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly
    ]
    let updateStatus = SecItemUpdate(
        query as CFDictionary,
        updatedValues as CFDictionary
    )
    if updateStatus == errSecSuccess { return }
    guard updateStatus == errSecItemNotFound else {
        throw CredentialStoreError.keychainStatus(updateStatus)
    }

    var attributes = query
    attributes.merge(updatedValues) { _, newValue in newValue }
    let status = SecItemAdd(attributes as CFDictionary, nil)
    guard status == errSecSuccess else {
        throw CredentialStoreError.keychainStatus(status)
    }
}
~~~

Đoạn code cho thấy **không in token**, chọn `ThisDeviceOnly`, kiểm `OSStatus` và **`SecItemUpdate` trước, `SecItemAdd` khi chưa có item**; tránh `delete-then-add` làm mất credential cũ nếu app crash giữa hai bước. Đây vẫn là ví dụ rút gọn: production cần coordinator để xử lý hai callers concurrent cùng thêm item (`errSecDuplicateItem`), refresh token rotation atomic ở cấp session, entitlement/access group và lỗi secure store. Chọn accessibility theo nhu cầu foreground/background, không copy code mù quáng; các Keychain calls có thể block nên tránh chạy trên UI main thread nếu có nguy cơ chờ lâu.

### 11.2. Đọc có kiểm soát

~~~swift
import Foundation
import Security

func readRefreshToken(account: String) throws -> Data? {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "field-notes.refresh-token",
        kSecAttrAccount as String: account,
        kSecReturnData as String: true,
        kSecMatchLimit as String: kSecMatchLimitOne
    ]
    var result: CFTypeRef?
    let status = SecItemCopyMatching(query as CFDictionary, &result)
    if status == errSecItemNotFound { return nil }
    guard status == errSecSuccess, let data = result as? Data else {
        throw CredentialStoreError.keychainStatus(status)
    }
    return data
}
~~~

Không gọi `String(data: token, encoding: .utf8)` chỉ để log nó. Hạn chế lifetime của plaintext token trong RAM theo khả năng SDK; không thể bảo đảm xóa tuyệt đối mọi copy trong Swift managed memory. Tránh đưa token vào `UserDefaults`, crash extras, debug watch hoặc URL query.

### 11.3. Logout và account switching

~~~text
Logout A:
  1. Freeze/invalidates A session generation
  2. Cancel/restrict A pending authenticated operations
  3. Revoke credential remotely if contract allows
  4. Delete Keychain item scoped service+account A
  5. Clear A memory cache and UI session state
  6. Apply local draft/outbox retention and deletion policy
  7. Ensure A late callbacks cannot write to B cache/keychain
~~~

**Xóa token là khác xóa draft.** App có thể phải giữ nháp A chưa sync theo product/data protection policy cho tới khi A đăng nhập lại, hoặc user chọn xóa. Không bao giờ tự chuyển owner của OP-301 từ A sang B.

### 11.4. Keychain OSStatus không phải log chứa bí mật

Có thể ghi `event=keychain_read_failed; statusClass=interaction_not_allowed` mà không ghi service/account raw/secret. `errSecInteractionNotAllowed` có thể là khóa màn/accessibility mismatch; `errSecItemNotFound` có thể là item không tồn tại sau restore. Cần phân biệt với `errSecAuthFailed` và lỗi entitlement/access group; không bắt mọi lỗi rồi giả item không có.

## 12. iOS File Data Protection: chọn lớp theo foreground và background

### 12.1. Các mức bảo vệ

| Protection class | Khả năng truy cập | Trade-off |
|---|---|---|
| `FileProtectionType.complete` | Không đọc/ghi khi thiết bị locked/booting. | Tốt cho file chỉ dùng foreground; background sync có thể fail. |
| `.completeUnlessOpen` | File mở trước lock có thể tiếp tục theo semantics lớp; bị bảo vệ khi đóng. | Cần quản lý handle và lifecycle. |
| `.completeUntilFirstUserAuthentication` | Sau lần unlock đầu kể từ reboot, truy cập được kể cả khi lock lại. | Phù hợp một số background needs, bảo vệ yếu hơn khi máy đã unlock một lần. |
| `.none` | Không có bảo vệ file bổ sung của class này. | Không nên dùng cho nháp/ảnh riêng tư chỉ vì tiện background. |

Không khẳng định Data Protection bằng cách thấy file nằm trong Documents. Mức mặc định có thể khác tùy entitlement/platform/creation; muốn bảo vệ mạnh hơn cần **đặt và kiểm attributes**.

### 12.2. Viết file với Data Protection

~~~swift
import Foundation

func savePrivateDraft(data: Data, at fileURL: URL) throws {
    try data.write(
        to: fileURL,
        options: [.atomic, .completeFileProtection]
    )
}
~~~

`.completeFileProtection` yêu cầu thiết bị ở trạng thái phù hợp để truy cập. Với app phải làm background sync khi locked, phải chọn protection policy tương thích, không khắc phục bằng cách tắt encryption cho toàn bộ file. Test đường write atomic và file protection sau tạo/thay thế file.

### 12.3. Đổi attributes khi cần

~~~swift
import Foundation

func protectExistingFile(at url: URL) throws {
    try FileManager.default.setAttributes(
        [.protectionKey: FileProtectionType.complete],
        ofItemAtPath: url.path
    )
}
~~~

Code cần file đã tồn tại; directory/file protection có thể có inheritance/creation semantics cần xác minh. Không cắt file protection giữa lúc transfer và cho rằng nó luôn khôi phục nếu app crash; dùng state machine và test trên device.

### 12.4. Những lỗi thường bị bỏ qua

- BGTask bắt đầu khi máy locked, không đọc được `DRAFT-101` do `complete`.
- File được tạo qua copy/replace có attributes khác file cũ.
- Ảnh derivative nằm trong `tmp` hoặc `Caches` không có protection theo policy.
- File dùng chung với app extension qua App Group cần entitlement/access rõ.
- Simulator không phản ánh đầy đủ khóa/thiết bị bảo mật; cần iPhone/iPad thật cho acceptance test.

### 12.5. Không đổi bảo mật chỉ để hết lỗi I/O

Nếu app cần upload trong nền mà file `complete` không đọc được, không vội chọn `.none`. Thay bằng **đợi thiết bị unlock**, chọn `UntilFirstUserAuthentication` nếu risk review cho phép, hoặc chuẩn bị transfer file/credential với protection tương thích và hạn chế retention. Có thể cần điều chỉnh product expectation “sync khi mở khóa”.

## 13. iOS Backup: Documents, Application Support, Caches và loại trừ tệp

### 13.1. Đúng thư mục, đúng mục đích

| Nơi lưu | Dữ liệu phù hợp | Về backup |
|---|---|---|
| `Documents` | Tài liệu người dùng, file được xem là nội dung cần giữ. | Có thể nằm trong backup thông thường; tránh đặt cache lớn ở đây. |
| `Library/Application Support` | DB/private app data bền và không hiển thị như tài liệu user. | Thường được backup nếu không excluded. |
| `Library/Caches` | Dữ liệu tạo/tải lại được. | Có thể bị hệ thống dọn, thường không backup. |
| `tmp` | File ngắn hạn/working files. | Không bền; không backup như user documents. |
| `Keychain` | Secret/credential theo accessibility. | Rules migration/synchronizable riêng với app files. |

`Application Support` không tự đồng nghĩa “không backup” và `Caches` không là nơi lưu original duy nhất. Nếu một encrypted draft DB cần restore sang thiết bị mới, phải có recoverable key strategy và explicit user/security consent.

### 13.2. Đánh dấu loại khỏi backup

Ví dụ cho **thumbnail có thể tái tạo** trong Application Support:

~~~swift
import Foundation

func excludeRegenerableItemFromBackup(at itemURL: URL) throws {
    var values = URLResourceValues()
    values.isExcludedFromBackup = true
    var mutableURL = itemURL
    try mutableURL.setResourceValues(values)
}
~~~

Apple mô tả `isExcludedFromBackup` như một **hướng dẫn cho hệ thống**, không phải cam kết tuyệt đối mọi restore/backup không bao giờ chứa tệp; thuộc tính có thể reset sau một số file operations. Vì vậy phải **gắn lại sau write/replace** và kiểm đường thực tế. Không dùng thuộc tính này để loại user documents tùy tiện rồi gây mất dữ liệu khi user đổi máy.

### 13.3. Lựa chọn theo dữ liệu

~~~text
Original PHOTO-201 (not yet synced):
  -> durable app-private file and explicit recovery policy

Derived PHOTO-201 thumbnail:
  -> Caches/NSCache or excluded Application Support derivative

Unsynced DRAFT-101:
  -> durable DB; protect and design backup/recovery consciously

Temporary upload chunk:
  -> temporary staging with lifecycle cleanup

AT-A1 / RT-A1:
  -> Keychain, not Documents/Application Support JSON
~~~

### 13.4. Sao lưu có thể tạo rủi ro và cũng cứu dữ liệu

Nếu user làm việc ở vùng không mạng 3 ngày, tắt backup toàn bộ sẽ khiến mất nháp khi máy hỏng. Ngược lại backup private DB nhưng key gắn thiết bị cũ có thể restore thành ciphertext không mở được. Giải pháp có thể là: sync end-to-end trước khi rời thiết bị, encrypted export dùng key do user kiểm soát, hoặc restore thành trạng thái **quarantine + re-auth + server reconciliation**. Mỗi lựa chọn có UX/security trade-off.

### 13.5. Không “restore phiên đăng nhập” chỉ bằng Keychain item

Khi app được cài mới sau uninstall hoặc khôi phục backup, Keychain token có thể vẫn hiện diện theo lifecycle/migration, trong khi app DB/session metadata đã reset. Tạo **installation state** và revalidate auth server, không lấy `readRefreshToken()!=nil` làm bằng chứng UI phải đăng nhập A. App must handle possible token invalidation/revocation, biometric changes và missing account record.

## 14. Ma trận Android/iOS: Backup, chuyển máy và cài lại

### 14.1. Phân biệt bốn sự kiện

| Sự kiện | Điều gì xảy ra? | Kiểm tra quan trọng |
|---|---|---|
| **Process death** | RAM mất, app-private DB/file thường còn. | Cold start đọc durable state, không tin in-memory flags. |
| **Uninstall + reinstall** | App container thường mất; Keychain/backup behavior tùy OS và lifecycle. | Không tự resurrect login/owner, reauth đúng. |
| **Cloud backup restore** | Chỉ dữ liệu được backup theo policy có thể quay lại. | Ciphertext có key hay không, login/ACL/version. |
| **Device-to-device transfer** | Chuyển subset dữ liệu từ thiết bị cũ sang mới. | OS/OEM rules, `ThisDeviceOnly` hoặc Android Keystore keys không mặc định migrate. |

Không suy “backup thành công” chỉ vì file tồn tại ở máy mới; phải xác minh **mở được nội dung, owner đúng, retention phù hợp, outbox không gửi sai**.

### 14.2. Một chuỗi cần được test

~~~mermaid
sequenceDiagram
    participant A as Old phone A
    participant R as Restore mechanism
    participant N as New phone
    participant S as Backend
    A->>A: Local DRAFT-101 encrypted with device key K-A
    A->>R: Backup allowed files per policy
    R-->>N: Restore selected bytes
    N->>N: Inspect installation state and key availability
    alt Key can be restored or data rehydrated securely
        N->>S: Re-authenticate account A
        S-->>N: Authorized data / sync result
        N->>N: Merge by revision, no cross-account data
    else Key missing, ciphertext unreadable
        N->>N: Quarantine, explain recovery options
        N->>N: No silent data deletion or token substitution
    end
~~~

### 14.3. Bảng quyết định product

| Yêu cầu sản phẩm | Hướng giải pháp | Cần bảo đảm |
|---|---|---|
| Không cho token di chuyển sang máy mới | Device-bound Keystore/Keychain class và rules. | Re-login sau migration. |
| Dữ liệu chưa sync phải di chuyển | User-approved encrypted backup/recovery key hoặc server sync. | Khóa có recovery mechanism an toàn; không backup raw key cạnh ciphertext. |
| Secret cho background jobs | Keystore/Keychain accessibility có điều kiện. | Không mở rộng window truy cập quá cần thiết. |
| Dữ liệu riêng tư không xuất backup | No-store/exclude rules và test cloud/D2D thực tế. | Không lộ từ crash/log/vendor/export. |
| Cache có thể tái tạo | Cache dir/exclude-from-backup. | Cache miss xử lý tốt khi restore. |

### 14.4. Backup integrity chống dữ liệu chéo

Backup/restore cần **data owner tag, schema version, integrity check, migration policy**. Nếu account B đăng nhập lần đầu trên máy restore, không bind toàn bộ restored encrypted DB của A cho B. Việc đổi tên folder A→B hoặc sửa metadata owner locally không biến data A thành hợp pháp của B.

### 14.5. Chính sách không thể chỉ dựa trên OS version

Android target SDK, runtime OS, OEM backup behavior, iOS backup mode và user settings có thể khác. Phải test những dải OS được hỗ trợ, đặc biệt khi nâng targetSdk. Khi chưa test một môi trường, ghi **UNKNOWN/NOT TESTED** thay vì khẳng định cấu hình đã bảo vệ toàn bộ.

## 15. Quản lý vòng đời khóa: tạo, dùng, xoay vòng, mất và khôi phục

### 15.1. Đừng lưu “một key cho mọi thứ mãi mãi”

Một thiết kế có thể có **device wrapping key** bảo vệ **per-account data encryption key (DEK)**; DEK mã hóa record/body, wrapping key thuộc Keystore/Keychain policy. Nhưng mô hình envelope key không tự giải quyết server backup và rotation; phải định nghĩa nơi lưu wrapped DEK và cách restore khi wrapping key không migrate.

~~~text
VersionedEnvelope:
  envelopeVersion: 2
  encryptionAlgorithm: AES-256-GCM
  keyIdentifier: "A-DEK-v2" (opaque)
  nonce: <random bytes>
  ciphertext: <encrypted content>
  authenticationTag: <tag>

Not inside envelope:
  raw DEK
  refresh token
  user's password
~~~

Ví dụ cấu trúc là **sơ đồ dữ liệu**, chưa bao gồm authenticated associated data/serialization contract và không phải code mật mã hoàn chỉnh. Khi hỗ trợ nhiều accounts, cần tránh key collisions/cross-owner use. Nếu nonce không unique theo key, AES-GCM có thể mất tính bảo mật; dùng provider và cryptographic review, không tự tạo nonce bằng timestamp.

### 15.2. Khi nào rotate?

- Secret/device compromise hoặc nghi mất khóa.
- Crypto policy/algorithm/cryptographic library migration.
- Account logout/deletion theo policy, không đồng nhất với việc xóa mọi offline draft.
- Kết thúc thời gian giữ key, thay đổi authorization nghiêm trọng.
- Device transfer/re-enrollment nếu chỉ cho phép key gắn thiết bị.

Rotation có hai hướng: lazy re-encryption khi dữ liệu được đọc hoặc background migration theo batch. Dù cách nào, cần **atomic progress tracking**, khả năng rollback/quarantine và không bỏ dở khiến nửa DB dùng key cũ đã bị xóa.

### 15.3. Key missing sau restore

App phải nhận biết trường hợp ciphertext không decrypt được vì thiếu key, khác với payload corrupt, auth revoked, account mismatch. Trạng thái gợi ý:

~~~text
Readable
LockedUntilUserUnlock
RequiresReauthentication
KeyUnavailableAfterRestore
CiphertextCorruptOrTampered
UnauthorizedOwner
RecoveryInProgress
UnrecoverableWithUserDisclosure
~~~

Không ghi raw ciphertext hoặc token vào log để “tìm lỗi”. Có thể ghi chỉ `error_class=missing_key` + `envelope_version=2` + test-safe operation ID.

### 15.4. Không trông chờ secure erase tuyệt đối

Khi hủy key để vô hiệu hóa ciphertext, có thể thực hiện **crypto-erasure** đối với dữ liệu mã hóa còn lại mà key độc nhất không thể khôi phục. Nhưng nếu data từng ở backup plaintext, ảnh xuất ra gallery, logs hoặc server snapshots thì xóa key local chưa xử lý hết các bản đó. Thiết kế deletion inventory và retention windows đồng bộ.

### 15.5. Khóa trong bộ nhớ

Khi app đã giải mã DRAFT-101, bytes có thể xuất hiện trong heap, GPU textures, undo manager, clipboard hoặc crash snapshot. Mã hóa at rest không bảo vệ những bản trong RAM trước một attacker chạy trong process. Giảm lifetime/reference, hạn chế background snapshot/screenshot theo risk, không log/buffer nhiều copy không cần. Không hứa “xóa byte array sẽ xóa sạch mọi copy” trong managed runtimes.

## 16. Tách dữ liệu theo tài khoản khi logout, login và nhiều scene

### 16.1. Phân tách theo cấu trúc dữ liệu

~~~text
Repository scope:
  accountId=A, tenantId=T1, sessionGeneration=7
  draft key: A/T1/DRAFT-101
  outbox key: A/T1/OP-301
  cache namespace: A/T1/permissionEpoch=3
  key reference: A-DEK-v2

After logout/login B:
  accountId=B, tenantId=T2, sessionGeneration=8
  no A cache entry or A job visible in B context
~~~

Một `CacheManager.clear()` tại logout **không đủ** nếu request A đang in-flight và có thể **ghi lại dữ liệu A vào cache sau khi clear**. Guard theo owner/session ngay ở **cache write, DB write và UI apply**, không chỉ ở View.

### 16.2. Logout policy cần phân biệt dữ liệu

| Dữ liệu A | Khi logout | Vì sao |
|---|---|---|
| AT/RT active | Thu hồi/xóa theo auth policy. | Không cho phiên A tiếp tục. |
| In-memory UI/cache decoded ảnh | Clear hoặc invalidate ngay. | Tránh B thấy A. |
| Cached server snapshots | Clear/partition và chặn callbacks cũ. | Không là bản user cần giữ. |
| DRAFT-101 chưa sync | Giữ có bảo vệ nếu product/user chọn, hoặc xóa minh bạch. | Không xóa mất dữ liệu trái kỳ vọng. |
| OP-301 outbox | Pause và giữ đúng owner; không gửi bằng B. | Không tạo cross-account mutation. |
| Crash/analytics queue | Xóa/sanitize per retention policy. | Tránh log chứa personal payload. |

### 16.3. Same-account relogin cũng là phiên mới

A logout `generation 7` rồi A login lại `generation 9`. Nếu request cũ gen7 về trễ, **account ID vẫn là A** nhưng phiên/permission epoch đã khác. Không dùng token/callback gen7 để tự resurrect session gen9, đặc biệt khi role bị revoke; cần request identity so đủ generation/policy.

### 16.4. Nhiều màn hình hoặc iPad scenes

Hai scenes có thể share repository account A khi được phép, nhưng UI state/generation khác. Đóng scene 1 không tự xóa draft scene 2; logout toàn account cần invalidate tất cả scenes/workers liên quan. App group/extensions có quyền truy cập được cấp rõ, không biến shared container thành vùng log/secret công khai giữa mọi app.

### 16.5. Backend luôn là điểm thực thi quyền cuối

Cho dù app xóa local A cache sau logout, backend phải từ chối B đọc A bằng ID. Local isolation làm giảm rủi ro accidental disclosure và bảo vệ offline state; nó không thay authorization ở API.

## 17. Log là một luồng xuất dữ liệu có rủi ro, không phải nơi chứa mọi giá trị

### 17.1. Các nơi log có thể nằm

| Nơi ghi | Đường tiếp cận | Rủi ro |
|---|---|---|
| Android Logcat/`Log.d` | Debugger, shell, công cụ hỗ trợ phát hiện lỗi theo device policy. | Token/PII trong message có thể bị lộ hoặc nằm trong bug report. |
| iOS `Logger`/`os_log` | Unified Logging, debug console, thiết bị và công cụ chẩn đoán. | Formatting privacy sai có thể để dữ liệu nhạy cảm trong diagnostics. |
| Local file log | App-private file/cache/backup. | Backup, file sharing, disk full, retention quá dài. |
| Crash reporter SDK | Vendor endpoint, portal, attachments. | Stack/metadata/custom keys/breadcrumbs có thể chứa dữ liệu cá nhân. |
| Analytics SDK | Event queue, upload, third-party retention. | User IDs/behavior/detailed properties có thể tái nhận diện. |
| Backend/API gateway logs | Server/service/trace storage. | Authorization header, URL query, body và IDs có thể bị giữ lâu. |
| Customer-support ticket | Human-readable screenshot/console output. | Nhân viên không có quyền vẫn xem toàn bộ dữ liệu người dùng. |

**Local private file không có nghĩa log an toàn**: nếu app chủ động upload log tới vendor, hoặc user share zip, nó đã vượt sandbox. Cần threat model từ lúc tạo event tới server lưu và khi bị xóa.

### 17.2. Data minimization cho logs

Một log tốt giúp trả lời “**lỗi gì, xảy ra ở tầng nào, khi nào, trong phạm vi nào**” mà không cần raw payload:

~~~text
GOOD:
  event=sync_failed
  operationKind=draft_upload
  attemptIndex=2
  errorClass=network_timeout
  elapsedMs=4500
  ownerScope=synthetic-A
  result=needs_reconciliation

BAD:
  Authorization: Bearer <secret>
  refreshToken=<secret>
  body={"fullName":"...","address":"...","gps":[...]}
  image=PHOTO-201 raw bytes
~~~

Không ghi body để “khắc phục” timeout; với `UnknownOutcome`, đúng cách là kiểm **server ledger/status/idempotency key**. Log thêm token không giúp xác định server đã commit.

### 17.3. Dữ liệu tưởng vô hại có thể nhạy cảm

- URL có query chứa email, mã khôi phục hoặc signed tokens.
- Header `Cookie`/`Set-Cookie` và `Authorization`.
- File path chứa tên khách hàng hoặc ảnh private.
- Object `toString()` tự in tất cả fields của DTO.
- Exception message có raw SQL/response body hoặc secret configuration.
- Stack trace có function name/path metadata; không coi mọi stack luôn công khai.
- Hash email/phone bằng SHA-256 đơn thuần có thể bị **dictionary attack**, không tự biến dữ liệu thành anonymous.

### 17.4. Logging ở debug build không phải ngoại lệ

Debug build, emulator, CI artifact, screenshot và bug tickets vẫn có thể được chia sẻ. “Chỉ log trong debug” **giảm phạm vi** nhưng không loại bỏ yêu cầu dùng fixtures, access controls và redaction. Không hardcode production credentials vào log test để dễ quan sát.

## 18. Thiết kế schema log an toàn và khả năng correlation

### 18.1. Typed structured events

~~~text
DiagnosticEvent:
  schemaVersion: 1
  eventType: SyncFailed | CacheMiss | PermissionDenied | RestoreKeyMissing
  platform: Android | iOS
  appVersion: "2.4.0-test"
  operationCategory: "draft_upload"
  correlationId: "TEST-OP-301"
  attemptIndex: 2
  errorCategory: "timeout"
  elapsedMs: 4500
  result: "needs_reconciliation"
  ownerScope: "test-A"
  occurredAt: "<coarse timestamp, as policy permits>"
~~~

**Whitelist fields by event type**, không cho phép arbitrary Map<String,Any> nhận cả object request/session. Fields như correlation ID/owner có thể là **personal data khi dùng thật**, nên cần tối thiểu hóa, giảm độ chi tiết, thời gian giữ, access controls và deletion rights theo quy định áp dụng.

### 18.2. Opaque correlation ID

Nếu cần nối client/backend events, dùng random opaque operation/request ID không mang email/phone/report content. ID ổn định dài ngày vẫn có thể theo dõi hành vi, vì vậy định nghĩa **scope và retention**. Đừng “ẩn danh hóa” bằng cách băm email bằng SHA-256 không salt; email domain nhỏ dễ brute force. Khi cần pseudonymous join có giới hạn, thiết kế có khóa HMAC trong môi trường server được bảo vệ hoặc IDs ngẫu nhiên và quản lý mục đích/quyền xóa.

### 18.3. Logs được phân lớp truy cập

| Nhóm sự kiện | Ví dụ | Giới hạn |
|---|---|---|
| Operational health | App crash count, HTTP error class, latency bucket. | Tổng hợp, sampling, không payload. |
| Security anomaly | Multiple failed auth attempts, unexpected owner guard reject. | Access chỉ nhóm bảo mật, retention đủ điều tra. |
| Debug session | Synthetic IDs, test-mode traces. | Bật có chủ đích trong thời gian ngắn, cleanup. |
| Customer support | User-approved diagnostic export đã scrub. | Không tự chứa token/ảnh/private report. |
| Audit nghiệp vụ | Ai thực hiện hành động server-authorized. | Backend với ACL và retention riêng, không copy full vào client logs. |

Không có một retention TTL phù hợp cho mọi loại log. Có thể cần tối thiểu để điều tra security incident nhưng dữ liệu cần được xử lý theo nghĩa vụ bảo mật/privacy; không để debug logs sống vô hạn trên device hoặc vendor portal.

### 18.4. Chống log injection và dữ liệu bất hợp lệ

Nếu backend đưa chuỗi lỗi do user kiểm soát vào log, newline/control characters có thể làm giả event. Không nối raw user input vào log line; dùng structured serialization có escaping, length caps và schema validation. Khi error reason do HTTP body trả về, map sang enum/error class trước khi ghi.

### 18.5. Quan sát đủ, không quan sát quá mức

Thay vì lưu tọa độ GPS mỗi lần network fail, lưu `permissionState=denied/approximate` nếu cần debug bug quyền. Thay vì lưu ảnh đính kèm, lưu `attachmentPresent=true` và `byteSizeBucket=1–5MiB`. Thay vì lưu draft text, lưu `bodyValidation=passed`/`payloadVersion=2`.

## 19. Android Kotlin: typed logging không nhận raw token

### 19.1. Logger nhận loại sự kiện thay vì string tuỳ ý

~~~kotlin
import android.util.Log

enum class SafeEventType {
    SYNC_FAILED,
    RESTORE_KEY_MISSING,
    CACHE_OWNER_REJECTED
}

enum class SafeErrorClass {
    TIMEOUT,
    ACCESS_DENIED,
    INVALID_CIPHERTEXT,
    INTERNAL_FAILURE
}

data class SafeDiagnostic(
    val event: SafeEventType,
    val error: SafeErrorClass,
    val elapsedMs: Long,
    val attemptIndex: Int,
    val isTestEnvironment: Boolean
)

fun emitSafeDiagnostic(item: SafeDiagnostic) {
    // Only enum categories + bounded numeric fields.
    if (!item.isTestEnvironment) return
    val message = "event=" + item.event.name +
        " error=" + item.error.name +
        " attempt=" + item.attemptIndex.coerceIn(0, 20) +
        " elapsedMs=" + item.elapsedMs.coerceIn(0, 300_000)
    Log.i("FieldNotesDiag", message)
}
~~~

Đây là demo **chỉ log test environment** và có numeric bounds. Production observability cần sampling, opt-in/consent khi phù hợp, vendor data processing policy và retention, không chỉ dùng Boolean `isTestEnvironment` làm security boundary. Tránh thêm `Log.e(tag, message, throwable)` khi `Throwable.message` có secrets hoặc PII; nên sanitize exception chain/cause.

### 19.2. Vì sao không truyền `data class.toString()`?

~~~kotlin
data class LoginResponse(
    val accountId: String,
    val accessToken: String,
    val refreshToken: String
)

// BAD: generated toString() includes token fields!
// Log.d("Auth", loginResponse.toString())
~~~

Lời giải là **không log LoginResponse object**. Không tin việc `override toString()` là control đủ vì DTO có thể được serialize qua crash reporter/network interceptor hoặc log khác. Đặt lint/code review rules cho `Authorization`/`Set-Cookie`/DTO secret fields.

### 19.3. HTTP logging interceptor

Nếu dùng OkHttp/Retrofit, network logging interceptors có thể in headers/bodies. Chỉ bật ở test build có mock server và cấu hình redaction; không dùng mức BODY trong bản phát hành có PII/credentials. Với signed URLs, redaction cần cả URL query; “hide Authorization header” không giải quyết mọi secrets.

### 19.4. Crash event và stack trace

Ghi `errorCategory=InvalidCiphertext` thay vì dump decrypted payload. Nếu cần stack trace, dùng sanitization/symbolication và không thêm raw `extraData["draft"]`. Crash reports/ANR traces có thể lưu qua vendor; kiểm SDK collection defaults và quyền gửi diagnostics.

### 19.5. Test log bằng fake sink

~~~kotlin
interface DiagnosticSink {
    fun record(event: SafeDiagnostic)
}

class InMemoryDiagnosticSink : DiagnosticSink {
    val events = mutableListOf<SafeDiagnostic>()
    override fun record(event: SafeDiagnostic) {
        events += event
    }
}
~~~

Vì `SafeDiagnostic` chỉ có enum/numeric/boolean fields, test có thể assert không có raw token/email/body trong schema. Vẫn cần integration audit cho HTTP interceptor/third-party crash SDK vì chúng nằm ngoài sink này.

## 20. iOS Unified Logging: Logger privacy và giới hạn

### 20.1. Sử dụng `Logger` có category rõ

~~~swift
import Foundation
import OSLog

private let syncLogger = Logger(
    subsystem: "com.example.fieldnotes",
    category: "sync"
)

enum SafeSyncFailure: String {
    case timeout
    case invalidCiphertext
    case unauthorizedOwner
}

func logSyncFailure(
    _ category: SafeSyncFailure,
    attemptIndex: Int,
    elapsedMs: Int
) {
    syncLogger.error(
        "sync_failure category=\(category.rawValue, privacy: .public) attempt=\(attemptIndex, privacy: .public) elapsedMs=\(elapsedMs, privacy: .public)"
    )
}
~~~

`category` là enum do code xác định, không phải `Error.localizedDescription`/user-supplied arbitrary string. `Logger` có privacy annotations; `.public` **chỉ** cho dữ liệu đã review là không nhạy cảm. Cú pháp OSLog interpolation/formatting và availability cần được biên dịch theo phiên bản Xcode/SDK thật.

### 20.2. Privacy annotation khi có text do user nhập

~~~swift
// Illustrative debug-only fixture, not a production user label.
let userProvidedLabel = "private-input-fixture"
syncLogger.info(
    "diagnostic label=\(userProvidedLabel, privacy: .private)"
)
~~~

Không dùng `.public` với email/địa chỉ/token vì muốn console dễ nhìn. Ngay cả `.private` **không** phải lý do để log secret nếu không có nhu cầu; phòng ngừa tốt hơn là không đưa secret vào log call.

### 20.3. `print`, `NSLog` và debug operators

Tránh `print(token)` hoặc `NSLog("user=%@", userEmail)` trong production. Không chỉ grep `Logger` mà quên legacy print statements, framework logging, network delegate và library crash extras. Với SwiftUI/Combine debug operators như `.print()` trên stream chứa dữ liệu user, điều này cũng có thể in values.

### 20.4. Crash diagnostics trên iOS

Apple diagnostic logs và third-party crash SDK có khả năng thu stack/metadata. Nếu app tự capture breadcrumbs, không thêm `requestBody`/`Authorization`/`currentScreenText`. Muốn hỗ trợ offline bug, cho user xem phạm vi thông tin gửi khi tạo diagnostic export nếu chính sách cần sự chủ động.

### 20.5. Không nghĩ `privacy: .private` là mã hóa đầu cuối

Privacy formatting điều khiển cách hệ thống hiển thị/sử dụng dữ liệu theo logging subsystem; nó **không** là replacement cho Keychain, encrypted storage, vendor data processing agreement hay xóa telemetry. Thiết kế phải giữ dữ liệu nhạy cảm **không vào log từ đầu** nếu không cần.

## 21. Crash reporting và telemetry: đường rò dữ liệu thứ hai

### 21.1. Một event có nhiều nơi sao chép

~~~mermaid
flowchart LR
    APP[App exception] --> SDK[Crash SDK buffers]
    SDK --> DISK[Local queue/disk]
    DISK --> UPLOAD[Upload to vendor]
    UPLOAD --> PORTAL[Dashboard and role access]
    PORTAL --> EXPORT[Export / support ticket]
    EXPORT --> RETENTION[Retention and deletion policy]
~~~

Nếu chỉ xóa một log file ở app nhưng đã upload event chứa token tới vendor, local deletion không sửa được sự cố. Cần inventory nơi lưu, vendor configurations, access roles, retention/deletion process và xử lý incident nếu đã lộ secrets.

### 21.2. Mặc định không tự động gửi toàn bộ payload

Trong crash context, chỉ nên đính:

~~~text
appBuild=test-204
platform=android
feature=offline_sync
errorClass=decryption_key_missing
payloadSchemaVersion=2
networkStatus=offline
pendingOperationsBucket=1-5
~~~

Không đính `draftText`, `gpsCoordinates`, photo path nếu chứa tên user, access token, refresh token, raw HTTP headers, full SQLite row hoặc screenshot có thông tin cá nhân.

### 21.3. Stack trace và exception message cũng cần review

Ví dụ exception `IllegalArgumentException("Invalid customer id: " + rawInput)` có thể ghi identifier thô vào crash report. Khi thông tin cần thiết cho chẩn đoán là “invalid format”, ghi error code/class và độ dài/bucket thay vì raw input.

### 21.4. Upload logs cần thời hạn và kích thước tối đa

Đặt giới hạn size, số events, retry budget, network constraints và max age cho queue. Không để crash SDK offline tích lũy log vô hạn chiếm dung lượng nháp. Nếu user rút sự đồng ý hoặc yêu cầu xóa dữ liệu, thực thi policy trên cả local queue và vendor nơi có thể, không chỉ disable future uploads.

### 21.5. Có thể cần security audit tách với crash telemetry

Security events có thể cần độ tin cậy cao và retention có mục đích, nhưng vẫn phải hạn chế PII. Đừng gửi toàn bộ security audit client-side rồi coi nó đáng tin cậy cho server authorization; client có thể bị chỉnh sửa/giả mạo. Những sự kiện server-authorized nên được ghi trong backend audit với ACL thích hợp.

## 22. Ảnh, vị trí, clipboard, screenshot và file tạm

### 22.1. Ảnh không chỉ là pixel

`PHOTO-201` có thể chứa EXIF: thời gian, tọa độ GPS, model thiết bị, orientation. Một thumbnail có thể được cache với filename chứa customer ID, và ảnh gốc có thể được copy vào Photos/Gallery nếu app dùng APIs không đúng đường. Quy trình đúng:

~~~text
User grants selected photo or captures camera image
  -> store in app-private staging with narrow URI/file access
  -> inspect metadata required for business purpose
  -> strip/retain EXIF according to explicit product policy
  -> protect original file/draft ownership + durable sync policy
  -> create regenerable thumbnail in account-scoped cache
  -> upload via authenticated, scoped backend
  -> cleanup temporary copies after confirmation/retention
~~~

Không mặc định “xóa mọi EXIF” nếu workflow cần orientation/location làm bằng chứng có thỏa thuận; cũng không mặc định upload toàn bộ metadata nếu user chỉ muốn ảnh minh họa.

### 22.2. Android URI và share access

- Dùng **system photo picker** khi chỉ cần người dùng chọn ảnh, hạn chế xin quyền toàn bộ thư viện.
- Khi cần cấp app khác truy cập file, dùng **FileProvider/SAF** với URI permissions có phạm vi cần thiết, không gửi raw `file://` public path.
- URI grant không là lời hứa persist vĩnh viễn; cần copy vào app-private durable storage nếu yêu cầu sau process death/permission loss.
- Không tạo exported provider với permission quá rộng để debug/sync private attachments.

### 22.3. iOS Photos và share sheet

`PhotosPicker/PHPicker` cho người dùng chọn tài nguyên theo mục đích; nếu app copy selected asset vào sandbox, nó trở thành **bản sao app phải bảo vệ/xóa riêng**, không tự xóa khi user thu hồi quyền Photos. App Group, extension, Files exporter và share sheet cần entitlement/access scope và thông báo user về nội dung được chia sẻ.

### 22.4. Clipboard có thể bị đọc ngoài ý muốn

Không copy access token, refresh token, mật khẩu hoặc report text vào clipboard để “dễ debug”. Clipboard có thể được các app, tính năng hệ thống và lịch sử clipboard xử lý tùy OS; nếu user chủ động copy nội dung, giảm thời gian lưu/nhắc cảnh báo khi phù hợp, không khẳng định app xóa clipboard chắc chắn trên mọi OS.

### 22.5. Snapshot/screenshot của app

Android có `FLAG_SECURE` cho windows khi cần ngăn một số screenshot/screen recording và hiển thị trên non-secure displays, nhưng nó ảnh hưởng UX/accessibility và không bảo vệ trước camera chụp vật lý hoặc attacker đặc quyền. Trên iOS có app switcher snapshots và cách che nội dung khi scene background/lock; không hứa có một API hệ thống bảo vệ tuyệt đối mọi ảnh chụp màn hình trên iOS.

### 22.6. File tạm khác dữ liệu chưa sync

Một upload chunk đã được server confirmed có thể được dọn theo policy; một original PHOTO-201 chưa sync **không** được đặt duy nhất trong `tmp`/`cacheDir` chỉ vì upload “sắp xong”. Khi OS dọn cache hoặc transfer fail, data phải còn trong durable location cho tới khi bản thay thế đã được bảo đảm.

## 23. Offline-first và dữ liệu chưa đồng bộ: an toàn không được thành mất dữ liệu

### 23.1. Bốn trạng thái nghiệp vụ

~~~text
EditingInMemory
  -> LocalSaved (durable transaction confirmed)
  -> QueuedForSync (outbox owner+stable key)
  -> Synced (server acknowledgement verified)

From QueuedForSync:
  -> UnknownOutcome (network timeout after possible server commit)
  -> RejectedAuthOrPolicy (server rejects; keep local for user decision)
  -> ConflictNeedsResolution (server version changed)
~~~

Không xóa nháp/local ảnh khi request bắt đầu; chờ server acknowledgement/reconciliation. `Timeout` không có nghĩa server chưa commit; retry cùng operation key theo idempotency contract.

### 23.2. Logout khi còn outbox

Ví dụ A có `DRAFT-101` và `OP-301`. Khi A logout:

1. Không để worker A tiếp tục lấy token từ `CurrentSession=B`.
2. Hủy/đóng băng việc gửi A, giữ owner scope và key bền nếu policy cho phép.
3. Clear A cache hiển thị và credentials theo policy.
4. Nếu user chọn “xóa dữ liệu trên thiết bị”, phải giải thích rõ hậu quả với nháp chưa sync.
5. Khi A login lại, có thể rehydrate outbox A nếu còn hợp lệ và user cho phép; không tự bind nó sang B.

### 23.3. Data retention khác cache TTL

Một private thumbnail có thể evict sau 7 ngày như policy ví dụ; một draft chưa sync không nên tự xóa sau 7 ngày mà không có cảnh báo/consent/backup option theo sản phẩm. Cần retention theo mục đích, không dùng chung `cleanupOldFiles(days=7)` cho mọi directory.

### 23.4. Background work và locked device

Android WorkManager/iOS BGTaskScheduler/background URLSession có lịch do OS quyết định, không bảo đảm hoàn tất đúng giờ. File protection/Keystore/Keychain accessibility có thể cản đọc nháp/token khi device locked. Xử lý `RetryWhenUnlocked` hoặc `RequiresUserAction` theo policy, không hạ security class của mọi file chỉ để worker “không lỗi”.

### 23.5. Mất thiết bị khi offline

Nếu DRAFT-101 chưa hề lên server, **không có phép màu** khôi phục nó từ server. Product phải quyết định: chấp nhận risk mất nháp, cho encrypted backup có recovery key, hoặc hỗ trợ export user-controlled; phải truyền đạt minh bạch. Không khẳng định backup excluded thì vừa không rò dữ liệu vừa phục hồi đầy đủ lên máy mới.

## 24. Xóa dữ liệu, account deletion và xử lý sự cố lộ log

### 24.1. Phân biệt ba loại xóa

| Yêu cầu | Đối tượng | Hành động hợp lý |
|---|---|---|
| Logout | Session/credential và UI/cache theo account. | Revoke/delete token, clear visible secrets, account guard. |
| Xóa dữ liệu cục bộ | Selected DB/file/cache/outbox trên thiết bị. | Xác nhận bản chưa sync, cleanup theo owner, fail safely. |
| Xóa tài khoản/dữ liệu cá nhân | Client + backend + backup/vendor theo nghĩa vụ. | Server workflow, tombstone/retention, audit có kiểm soát. |

Đừng cho nút `Logout` tự động xóa nháp 20 phút chưa sync nếu product hứa lưu offline; cũng đừng giữ token active để “bảo vệ nháp” sau khi logout.

### 24.2. Khi xóa phải nghĩ tới các bản sao

~~~text
Primary DB record
  -> WAL/journal/DB backup artifacts
  -> Original private file
  -> Temporary staging / thumbnail
  -> Exported share/copy
  -> Cloud/D2D/iCloud backups
  -> Server storage and object versions
  -> Crash/analytics/support artifacts
  -> Search index, OS snapshots, app extension caches
~~~

App không kiểm soát mọi bản sao đã được user xuất hoặc bản backup system giữ theo chính sách; báo phạm vi xóa và giới hạn. Encryption key deletion có thể giúp crypto-erasure khi đúng điều kiện nhưng không xóa các bản plaintext ngoài khóa.

### 24.3. Khi phát hiện token trong log

Một sự cố ví dụ: developer đã log raw `Authorization` trong bản thử nghiệm gửi tới crash vendor. Quy trình:

1. **Chặn log phát sinh mới** trong bản phát hành/hotfix có kiểm soát.
2. Xác định phạm vi: phiên bản, thời gian, người được truy cập logs, vendor copies.
3. **Revoke/rotate affected credentials** theo server/IdP policy, không chỉ xóa log.
4. Xóa/hạn chế truy cập/giảm retention các artifacts tại nơi kiểm soát được.
5. Đánh giá nghĩa vụ thông báo/incident response theo quy định và hợp đồng.
6. Bổ sung tests/lint/redaction và review lại SDK/network interceptors.

Không đăng token thật vào issue tracker ngay cả khi đang xử lý sự cố. Giữ audit về incident bằng event category/timestamps/IDs được bảo vệ, không lưu lại chính secret đã rò.

### 24.4. Xử lý mất khóa sau restore

Nếu backup chỉ còn ciphertext và key không có, không hứa decrypt được bằng cách reset token hoặc lấy key B. Hiển thị trạng thái recovery, thử server rehydrate dưới login A nếu phù hợp, kiểm version/owner, và hỏi user trước khi reset dữ liệu unrecoverable. Có thể bảo quản encrypted blobs trong thời hạn ngắn để hỗ trợ export/recovery đã được thiết kế; retention phụ thuộc chính sách.

### 24.5. App attestation và root/jailbreak checks

Play Integrity/App Attest có thể bổ trợ đánh giá rủi ro runtime/server trust, nhưng **không** thay bảo vệ local data, authorization, secure storage hay backend request validation. Root/jailbreak detection có false positives/bypass và không cung cấp bảo mật tuyệt đối; không khóa trái phép quyền truy cập bản nháp của user chỉ vì một tín hiệu thiếu tin cậy mà chưa có policy phù hợp.

## 25. Ma trận 48 ca kiểm thử bảo vệ dữ liệu và logging

Các ca `T01–T48` là **đề xuất kiểm thử**, không phải kết quả đã thực thi. Mỗi ca dùng fixture độc lập đã reset, synthetic data và thiết bị/test sandbox được phép. Phải ghi cả negative proof (không có dữ liệu trong bản sao/log) và positive proof (nháp cần bền vẫn còn).

### 25.1. T01–T12: lưu trữ và Keystore Android

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T01** | DRAFT-101 lưu trong app-private internal DB. | B không đọc A, DB row owner và revision đúng. |
| **T02** | Đưa token vào plaintext SharedPreferences giả lập. | Security test **FAIL**; sửa thiết kế lưu secret đúng policy. |
| **T03** | Thử lưu original PHOTO-201 duy nhất trong `cacheDir` rồi evict. | Test phát hiện mất dữ liệu; original phải durable. |
| **T04** | `noBackupFilesDir` chứa test device-bound state. | OS backup không khôi phục test marker này theo contract. |
| **T05** | Tạo AES-GCM key trong Android Keystore và encrypt small fixture. | Decrypt đúng, không serialize raw key. |
| **T06** | Cùng key cố ý sửa ciphertext/tag. | Authenticated decryption fail; không dùng dữ liệu bị sửa. |
| **T07** | Key alias không còn sau restore. | App vào `KeyUnavailableAfterRestore`, không xóa nháp im lặng. |
| **T08** | One-time/biometric key access thay đổi. | Handle auth/key invalidation, không log secret hoặc crash loop. |
| **T09** | Room bình thường được gắn nhãn “encrypted at rest by app”. | Review phát hiện statement sai nếu chưa có cipher integration. |
| **T10** | A/B có cùng draft ID nhưng account khác. | DAO/cache keys tách owner, B không đọc A. |
| **T11** | User đặt tên file chứa `../`. | Không thoát private base dir/ghi đè file khác. |
| **T12** | App chia sẻ URI ảnh private tạm thời. | Narrow grant, revoke/expire phù hợp; không exported provider rộng. |

### 25.2. T13–T24: Android backup và iOS Keychain

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T13** | Auto Backup Android 11 theo `fullBackupContent`. | Sensitive DB/prefs excluded đúng. |
| **T14** | Android 12+ cloud backup theo `dataExtractionRules`. | Chỉ allowed files backup, private markers excluded. |
| **T15** | Android 12+ D2D transfer. | Sensitive markers excluded theo D2D rules, không tin `allowBackup=false` đơn lẻ. |
| **T16** | Restore ciphertext nhưng Android Keystore key missing. | Không decrypt giả, recovery state rõ. |
| **T17** | App version nâng schema rồi restore data cũ. | Migration đúng owner/key/version hoặc quarantine. |
| **T18** | Keychain `WhenUnlockedThisDeviceOnly` trên iOS. | Đọc được khi unlocked, không migrate sang thiết bị khác. |
| **T19** | iOS keychain class `WhenUnlocked` và encrypted backup migration. | Kiểm actual migration policy, không mặc định không thể migrate. |
| **T20** | `WhenPasscodeSetThisDeviceOnly` rồi user tắt passcode. | Secret item bị xóa/inaccessible, app reauth theo policy. |
| **T21** | Background worker cần token khi device locked. | Accessibility class phù hợp; không hạ bảo vệ không review. |
| **T22** | Swift Keychain token rotation thất bại giữa delete/add. | Test phát hiện non-atomic update, có safe recovery. |
| **T23** | Reinstall iOS, app DB mới nhưng Keychain có thể còn. | Không tự login/đọc nhầm account cũ. |
| **T24** | B login, late A refresh hoàn thành. | A token không được lưu vào secure store B. |

### 25.3. T25–T36: iOS backups, media và offline

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T25** | File `completeFileProtection`, device locked. | Access denied khi locked; không đổi sang `none` vô điều kiện. |
| **T26** | File `UntilFirstUserAuthentication` trước first unlock sau reboot. | Chưa đọc được; sau first unlock policy cho phép. |
| **T27** | iOS regenerable thumbnail trong Application Support. | Excluded-from-backup attribute set/readback sau write. |
| **T28** | Replace thumbnail file sau đã set exclusion. | Recheck/reapply exclusion; không tin cờ cũ vẫn tồn tại. |
| **T29** | Original PHOTO-201 chưa sync, cache evicted. | Original durable vẫn còn. |
| **T30** | User chọn ảnh có EXIF/GPS, app tạo derivative upload. | Preserve/strip metadata theo explicit policy. |
| **T31** | Screenshot/app switcher khi app hiển thị nháp riêng tư. | Redaction/window policy hoạt động theo platform. |
| **T32** | Clipboard bị dùng để copy raw RT-A1. | Test/review bắt thao tác sai và loại bỏ. |
| **T33** | DRAFT-101 đã LocalSaved, app process death. | Draft vẫn đọc được từ DB/file sau cold start. |
| **T34** | A logout khi OP-301 outbox pending, B login. | OP-301 không chạy bằng B; A data không vào UI B. |
| **T35** | POST OP-301 server commit nhưng client timeout. | Stable key/reconcile, server record count **1**. |
| **T36** | Server rev8 xuất hiện, local DRAFT-101 base rev7 có unsynced edits. | Không overwrite edits; conflict policy. |

### 25.4. T37–T48: logs, crash và xóa dữ liệu

| Ca | Fixture/trigger | Expected oracle |
|---|---|---|
| **T37** | Login response được nối vào Log.d. | Static/dynamic test phát hiện token leak. |
| **T38** | HTTP interceptor mức BODY với report chứa PII. | Policy cấm trên release, test capture sạch. |
| **T39** | Android `SafeDiagnostic` emit enum/metrics. | Không chứa token, email, raw body. |
| **T40** | iOS `Logger` dùng `.public` với email. | Review/test phát hiện sai privacy classification. |
| **T41** | Crash SDK thêm `currentDraftText` vào custom keys. | Fail privacy; chỉ metadata sanitized. |
| **T42** | Exception message chứa email/user input. | Sanitize trước analytics/crash export. |
| **T43** | Diagnostic queue offline tăng vô hạn. | Bounded by size/age/count, không làm đầy disk. |
| **T44** | User yêu cầu xóa dữ liệu, nhưng vendor event đã upload. | Xử lý vendor retention/deletion, không chỉ local cleanup. |
| **T45** | A logout và A delayed request ghi lại cache sau clear. | Cache insertion guard chặn. |
| **T46** | Private file được export qua share sheet. | Chỉ user-approved content, URI/permissions đúng. |
| **T47** | Token từng lộ qua crash vendor; developer chỉ xóa log. | Incident chưa hoàn tất cho tới khi token revocation và scope review. |
| **T48** | Mọi code tests pass nhưng iOS background file protection không thử trên máy locked thật. | **INCONCLUSIVE** với behavior device; không báo PASS tuyệt đối. |

### 25.5. Chuẩn evidence

Một test report cần **setup/OS/device/API version, account scope, injected failure, data classification, expected vs observed, backup mode/log sink/restore state và cleanup**. Không export backup/Keychain dumps hay ảnh thật vào test attachments. Với T35, phải có **server-side record evidence**, không chỉ client timeout. Với T14–T15 phải test *cloud và D2D riêng* theo môi trường hỗ trợ.

### 25.6. Phân tầng test

- **Unit:** owner guard, encryption envelope validation, redaction fields, retention calculator.
- **Integration:** Room/SQLite/Core Data, Keychain/Keystore behavior, backup rules config review, HTTP/crash SDK log pipeline.
- **Device/OS:** khóa máy, iOS Data Protection, Android/iOS actual backup/restore/device transfer, screenshot/app switcher.
- **Backend:** ACL, token revocation, outbox idempotency, account deletion và telemetry vendor copies.

Không chuyển tất cả vào unit fake rồi tuyên bố cloud restore hoàn chỉnh. Những điều cần emulator/device/service thực phải được ghi và kiểm riêng.

## 26. Bài thực hành: đánh giá policy bảo mật của Sổ tay hiện trường

### 26.1. Điều kiện chung

Ứng dụng có tài khoản giả **A** và **B**, bản nháp `DRAFT-101` (A, chưa sync), ảnh `PHOTO-201` (A, có EXIF GPS giả), `AT-A1`/`RT-A1` (tên token giả), `OP-301` (outbox tạo báo cáo A), sự kiện `LOG-401` và khóa `K-A`. App chạy trên Android 11/12+ và iOS có Keychain; backend sandbox dùng test credentials và idempotent mutation contract.

Giả định bài tập:

- DRAFT-101 chứa **3.000 ký tự**, có **1 original image 8 MiB** chưa upload; bản gốc không được đặt duy nhất vào cache.
- Thumbnail `PHOTO-201` là file phụ có thể tái tạo, **800 KiB** (giả định).
- Log an toàn có **250 bytes/event**; mỗi ngày app phát tối đa **120 events** trong tình huống tính quota.
- App giữ tối đa **7 ngày** log local theo policy bài tập và cap riêng **1 MiB**, xóa event cũ nhất khi vượt quota.
- Một file decrypted token bị vô tình in vào console là **lỗi bảo mật**, dù chỉ là debug build.
- Cả cloud restore và device transfer đều phải được đánh giá; không suy hai đường có cùng behavior.
- Nút “Xóa dữ liệu trên thiết bị” có xác nhận riêng đối với nháp chưa sync.

**Các ca C1–C20 độc lập**: reset fixtures và account/backup/log state trước mỗi ca, không lấy sự kiện/record từ ca trước. Tên `A`, `B`, `RT-A1` và dữ liệu ảnh chỉ là nhãn, **không phải credentials/ảnh thật**.

### 26.2. Đề bài C1–C20

| Ca | Dữ kiện riêng | Câu hỏi |
|---|---|---|
| **C1 — Storage choice** | DRAFT-101 chưa sync, thumbnail 800 KiB có thể tái tạo. | Đặt hai dữ liệu ở đâu? Vì sao khác nhau? |
| **C2 — Token** | Developer lưu RT-A1 dưới key `refresh_token` trong plaintext SharedPreferences. | Rủi ro, thay bằng gì trên Android? |
| **C3 — Keystore restore** | Ciphertext DRAFT-101 được cloud restore nhưng K-A không có ở thiết bị mới. | Có giải mã được không? UX/recovery nào? |
| **C4 — AEAD** | Một byte ciphertext/tag của DRAFT-101 bị sửa. | App nên xử lý ra sao? Có log raw body không? |
| **C5 — Backup rules** | Target Android 12+, manifest `allowBackup=false`, chưa có D2D rule. | Có đủ chứng minh D2D không chuyển dữ liệu không? |
| **C6 — Version compatibility** | App cần hỗ trợ Android 11 và 13. | Cần cân nhắc bộ rules nào? |
| **C7 — Keychain** | iOS token chỉ dành cho foreground và không được migrate sang máy mới. | Chọn accessibility class nào? |
| **C8 — Background key** | iOS cần đọc file sync sau khi user unlock lần đầu và khóa màn lại. | File Data Protection class nào có thể phù hợp? |
| **C9 — Passcode** | Keychain token `WhenPasscodeSetThisDeviceOnly`, user tắt passcode. | Điều gì xảy ra và app phản ứng? |
| **C10 — Reinstall** | iOS app container mới nhưng Keychain item cũ có thể còn. | Có tự đăng nhập A không? |
| **C11 — Thumbnail backup** | Thumbnail nằm trong Application Support, chỉ tạo lại từ original. | Làm gì để loại backup trên iOS? |
| **C12 — Replace file** | Thumbnail đã đặt exclusion rồi bị replace bằng file mới. | Có thể giữ nguyên giả định exclusion không? |
| **C13 — Account switch** | A logout/B login khi request A pending, callback về sau. | Guard ở những tầng nào? |
| **C14 — Outbox** | OP-301 của A chưa sync; B login. | Có gửi OP-301 bằng token B hoặc tự xóa không? |
| **C15 — Log secret** | SDK in nguyên LoginResponse chứa AT-A1 và RT-A1. | Cách sửa và xử lý incident? |
| **C16 — Safe log size** | 120 events/ngày × 250 bytes, giữ 7 ngày. | Tổng bytes/KiB và có vượt cap 1 MiB không? |
| **C17 — GPS media** | PHOTO-201 chứa EXIF GPS, app chỉ cần ảnh minh họa. | Upload/copy EXIF như thế nào? |
| **C18 — Deletion** | User bấm xóa local data khi còn DRAFT-101 chưa sync. | UX và phạm vi xóa nào đúng? |
| **C19 — POST timeout** | Server commit R-101 cho OP-301 rồi ACK mất, client timeout. | Có thể tạo OP mới không? Server record count? |
| **C20 — Device security** | App phát hiện root/jailbreak signal; backend vẫn cần xác thực request. | Root detection có thay được ACL/secure storage không? |

### 26.3. Bài nộp

1. Lập **data inventory** cho DRAFT-101, PHOTO-201 original/thumbnail, token, outbox, LOG-401: classification, storage, backup, retention, deletion, owner.
2. Vẽ đường **local data → backup → restore → key availability → reauth/recovery** và **event → local log → vendor → export → deletion**.
3. Với C5/C6, mô tả tách **cloud backup/D2D** và dải Android OS; với C7–C12 phân biệt Keychain accessibility, file Data Protection, backup exclusion.
4. Với C13/C14, nêu **owner/session generation** và cảnh báo lost unsynced data.
5. Với C15/C16, giải thích log classification, secret handling và tính đúng dung lượng có đơn vị.
6. Đề xuất ít nhất 8 regression tests: owner isolation, ciphertext tamper, key missing restore, D2D rule, Keychain migrate, locked-file access, log redaction, durable outbox.
7. Biên soạn một báo cáo lab **không chứa token, file backup thực hay ảnh có PII**, chỉ có synthetic markers và event categories.

### 26.4. Tiêu chí đạt

| Nhóm | Tỷ trọng đề xuất |
|---|---:|
| Phân loại dữ liệu, owner isolation và durability | 25% |
| Android backup/Keystore, iOS Keychain/file protection | 30% |
| Logging/crash telemetry privacy, incident response | 20% |
| Xóa/khôi phục/offline flows | 15% |
| Test evidence và phép tính | 10% |

Đây là thang điểm **đào tạo**. Một giải pháp tiết kiệm backup size nhưng khiến DRAFT-101 mất im lặng, hoặc ghi RT-A1 vào crash SDK rồi không revoke, không đạt về mặt security/correctness.

## 27. Đáp án và lời giải C1–C20

### 27.1. Bảng tóm tắt

| Ca | Đáp án | Bằng chứng tối thiểu |
|---|---|---|
| **C1** | Original DRAFT/PHOTO chưa sync ở durable private DB/files; thumbnail tái tạo trong cache/excluded location. | Kill process/evict cache: original vẫn còn. |
| **C2** | Không lưu RT trong plaintext SharedPreferences; thiết kế credential store dùng Keystore-backed protection, lifecycle/backup exclusions. | Secret không nằm trong prefs/log/backup; account isolation. |
| **C3** | Không tự giải mã được nếu chỉ có device-bound key K-A trên máy cũ; cần recovery/rehydrate hoặc thông báo không thể mở. | Key missing phân biệt corruption; không xóa ciphertext im lặng. |
| **C4** | AES-GCM auth tag validation phải fail; không render dữ liệu sai, không log raw body. | Tampered ciphertext được reject; error category safe. |
| **C5** | **Không đủ**; `allowBackup=false` có ngoại lệ D2D trên một số OEM/target. | dataExtractionRules và actual D2D test. |
| **C6** | Android 11: `fullBackupContent`; Android 12+/target thích hợp: `dataExtractionRules` cloud và D2D. | Separate backup tests cho OS versions. |
| **C7** | `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` theo fixture. | Chỉ foreground/unlocked và không migrate new device. |
| **C8** | `FileProtectionType.completeUntilFirstUserAuthentication` có thể phù hợp nếu threat model cho phép. | Access fail trước first unlock, success sau đó khi locked. |
| **C9** | Với `WhenPasscodeSetThisDeviceOnly`, tắt passcode khiến item bị xóa; app phải yêu cầu reauth. | Keychain missing/valid auth flow, không crash. |
| **C10** | **Không** tự login A chỉ từ token còn; revalidate account/installation/session/server. | No cross-account resurrection. |
| **C11** | Chuyển vào `Caches` hoặc đặt `isExcludedFromBackup=true` cho regenerable files/dir. | Readback exclusion, test backup/restore. |
| **C12** | **Không**; file replacement có thể reset thuộc tính. | Reapply + verify after write. |
| **C13** | Guard trước cache write, DB write, UI apply, credential secure store, outbox scheduler. | A/gen cũ không ghi vào B/gen mới. |
| **C14** | Không dùng token B, không tự xóa draft A; pause/reconcile theo owner A và product policy. | OP-301 owner/key vẫn bền, B không thấy A. |
| **C15** | Ngừng logging DTO, redact vendor artifacts, revoke/rotate AT/RT bị ảnh hưởng, review incident scope. | Không token trong new logs và credential bị thu hồi. |
| **C16** | **210.000 bytes ≈205,08 KiB**, thấp hơn 1 MiB cap nếu chỉ tính raw event bytes; overhead cần đo riêng. | Calculation + quota test. |
| **C17** | Loại EXIF GPS nếu sản phẩm chỉ cần minh họa, trừ khi user/contract có mục đích rõ. | Encoded derivative không còn GPS; orientation đúng. |
| **C18** | Cảnh báo DRAFT-101/PHOTO-201 chưa sync, yêu cầu xác nhận riêng và xóa scoped copies theo policy. | User biết hậu quả, không tự xóa do cache eviction. |
| **C19** | Không tạo OP mới; retry cùng key `OP-301` hoặc lookup; server count **1**. | Server commit R-101 và idempotent replay. |
| **C20** | Root/jailbreak signal không thay authorization, secure storage hoặc data minimization. | Backend ACL/attestation policy được kiểm độc lập. |

### 27.2. C1–C4: phân biệt key, dữ liệu và khả năng đọc

**C1:** DRAFT-101 và original PHOTO-201 là user-created data; cần durable storage/DB/file protection/owner scope và kế hoạch backup/recovery. Thumbnail 800 KiB tái tạo được → `cacheDir`/`Caches` hoặc excluded derivative; OS có thể xóa và app phải tạo lại.

**C2:** refresh token có thể bị lộ nếu plaintext prefs nằm trong app sandbox/backup/debugger/malware. Keystore bảo vệ khóa hoặc credential store được thiết kế đúng, không cần tự ghi token vào một tệp và “Base64 encode”; secure credential lifecycle/rotation/revocation mới là trọng tâm.

**C3:** restore ciphertext mà thiếu K-A là **unreadable by design** nếu K-A device-bound; có thể yêu cầu login A và lấy dữ liệu đã sync từ server, hoặc dùng user-approved recovery key. Nếu DRAFT-101 chưa bao giờ sync/backup recoverable thì app không thể khôi phục nội dung. **Không** dùng token B hay reset encryption để tạo plaintext tưởng là dữ liệu cũ.

**C4:** AEAD tag mismatch phải fail an toàn. Không auto retry decrypt trong vòng lặp vô hạn, không log ciphertext/plaintext; ghi `errorClass=integrity_failure` và bảo quản/quarantine theo recovery policy.

### 27.3. C5/C6: backup policies phụ thuộc cả đường lẫn OS

~~~text
Android 11 and lower:
  fullBackupContent / legacy backup rules

Android 12+ under applicable target:
  dataExtractionRules:
    cloud-backup excludes sensitive data
    device-transfer excludes sensitive data

Critical:
  allowBackup=false alone is not universal proof
  some OEM D2D transfers may still occur
  check actual device/OS support and rules
~~~

Manifest/XML review là bước đầu, nhưng phải test restore có synthetic markers cho cả cloud/D2D được hỗ trợ. `disableIfNoEncryptionCapabilities` không phải cờ tự chặn tất cả các loại device transfers.

### 27.4. C7–C10: Keychain không giống app file

**C7:** `WhenUnlockedThisDeviceOnly` cho foreground unlocked và không migrate sang thiết bị khác. **C8:** nếu file cần đọc sau first unlock cả khi locked, `completeUntilFirstUserAuthentication` có thể phù hợp (bảo vệ yếu hơn `complete` sau khi máy đã mở khóa); phải risk review.

**C9:** disable passcode sẽ xóa item class `WhenPasscodeSetThisDeviceOnly` theo documented behavior; app xử lý mất credential bằng login lại, không cho old session chạy tiếp. **C10:** Keychain item có thể còn sau reinstall dù app DB/session đã reset; không auto coi current user là A. Revalidate installation/account/session và server authority.

### 27.5. C11/C12: backup exclusion có thể không bền qua replace

`isExcludedFromBackup=true` được Apple mô tả như chỉ dẫn backup, không là security barrier tuyệt đối; file operations có thể reset cờ. Với thumbnail, dùng `Caches` nếu có thể tạo lại; nếu ở Application Support thì reapply exclusion sau create/replace, verify và test restore. **Không** áp cách này làm mất original user document chưa sync.

### 27.6. C13/C14: logout không chỉ là clear màn hình

~~~text
At t0:
  A/gen7 request starts, owner=A, outbox OP-301 pending

At t1:
  A logs out; B/gen8 logs in
  clear/invalidate A visible data and credentials

At t2:
  A callback returns
  cache insertion guard = reject in B namespace
  UI reducer guard = reject
  secure store guard = reject A tokens in B
  OP-301 owner remains A and must not send with B
~~~

Nếu A có local draft chưa sync, policy có thể giữ encrypted data A nhưng không cho B thấy. Mã owner/generation là **điều kiện kiểm**; backend ACL mới là điểm bắt buộc xác minh quyền thực sự.

### 27.7. C15: khắc phục rò token qua log

Không đủ xóa Logcat/console ở máy dev. Token có thể đã đi vào crash SDK/analytics/vender portal và exports. Cần dừng phát log, revoke/rotate credentials, kiểm event retention/deletion vendor, hạn chế access và xem xét incident notification nghĩa vụ theo quy định. Thêm test snapshot của diagnostic event schema không có `accessToken`/`refreshToken`/`Authorization`.

### 27.8. C16: quota log 7 ngày

Giả định raw event bytes cố định:

\[
N=120\ \mathrm{events/day}\times7\ \mathrm{days}
=840\ \mathrm{events}.
\]

\[
B=840\times250
=\boxed{210\,000\ \mathrm{bytes}}.
\]

\[
B_\mathrm{KiB}
=\frac{210\,000}{1\,024}
=\boxed{205{,}078125\ \mathrm{KiB}}
\approx205{,}08\ \mathrm{KiB}.
\]

Một MiB là \(1\,048\,576\) bytes; \(210\,000\) bytes **chưa vượt** cap. Phần này chỉ tính **payload event theo giả định**, chưa tính newline/JSON framing, SQLite pages, compression, file metadata, log rotation overhead; hệ thống thật phải đo disk usage và enforce cả 7-day TTL lẫn 1MiB cap. Nếu ngày có ít events, retention vẫn không được vượt 7 ngày chỉ vì quota còn chỗ.

### 27.9. C17/C18: ảnh và quyền xóa

**C17:** user chỉ cần ảnh minh họa, không cần EXIF GPS → strip location metadata ở bản derivative upload/export và giữ orientation/color đúng; xóa metadata phải không làm mất thông tin kinh doanh cần thiết nếu có yêu cầu khác. Không log original PHOTO-201 hoặc lưu GPS phụ không có mục đích.

**C18:** nút “xóa dữ liệu cục bộ” phải cảnh báo DRAFT-101/PHOTO-201 chưa sync và phạm vi xóa: local durable DB/file, cache, logs, key material và account scope. Có thể hỏi user xác nhận “Xóa cả bản nháp chưa đồng bộ” riêng. Cloud backup/vendor/server deletion cần workflow/khẳng định phạm vi riêng, không hứa xóa vật lý mọi bản sao ngay.

### 27.10. C19/C20: local security không thay backend guarantees

**C19:** backend đã commit R-101 → client timeout là `UnknownOutcome`. Retry `OP-301` với **cùng key** hoặc query operation status, server record count **1** theo idempotency contract. Không xóa outbox chỉ vì UI đã đóng hoặc app bị backgrounded.

**C20:** root/jailbreak detection có thể là risk signal nhưng dễ bypass/false positive, không thay backend ACL, Keystore/Keychain, encryption, log redaction. App có thể hạn chế một số thao tác nhạy cảm theo sản phẩm mà vẫn minh bạch về dữ liệu đã lưu và quyền user.

## 28. Test harness: kiểm chứng không lộ dữ liệu mà không dùng secret thật

### 28.1. Thiết kế test seam

~~~text
SecurityPolicy
  -> classify(DataKind)
  -> destination(DataKind, Platform, Owner)
  -> backupPolicy(DataKind, AndroidOS/IOS)
  -> keyAccessibility(DataKind, OperationMode)
  -> logSchema(EventType)
  -> deletePolicy(Account, DataKind)

Test doubles:
  FakeAccountSession(A/B + generation)
  FakeKeyAvailability(available/missing/invalidated)
  FakeBackupTransport(cloud/D2D marker inventory)
  FakeDiagnosticSink(typed fields, no raw payload)
  FakeOutboxServer(commit then lost ACK)
  FakeClock(virtual days/retention)
~~~

Unit test chỉ kiểm **quyết định policy**, không chứng minh Android/iOS system backup đã tuân XML hay Keychain Secure Enclave thực. Phải thêm integration/device tests với sandbox/OS được hỗ trợ.

### 28.2. Kotlin: kiểm không cho late result ghi vào account B

~~~kotlin
data class OwnerSnapshot(
    val accountId: String,
    val sessionGeneration: Long
)

data class CachedDraft(
    val ownerId: String,
    val text: String
)

fun canStoreResponse(
    captured: OwnerSnapshot,
    current: OwnerSnapshot,
    responseOwner: String
): Boolean =
    captured == current && responseOwner == current.accountId
~~~

Một test thuần:

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class OwnerCacheGuardTest {
    @Test
    fun oldAResponseCannotPopulateB() {
        val a = OwnerSnapshot("A", 7)
        val b = OwnerSnapshot("B", 8)
        assertFalse(canStoreResponse(a, b, "A"))
    }

    @Test
    fun sameAccountNewSessionDoesNotReuseOldCallback() {
        val oldA = OwnerSnapshot("A", 7)
        val newA = OwnerSnapshot("A", 9)
        assertFalse(canStoreResponse(oldA, newA, "A"))
    }

    @Test
    fun sameOwnerSameSessionCanUseAuthorizedResponse() {
        val a = OwnerSnapshot("A", 7)
        assertTrue(canStoreResponse(a, a, "A"))
    }
}
~~~

Test này chứng minh **predicate**, chưa chứng minh mọi path cache/Room/HTTP layer đều dùng predicate. Cần integration test tiêm delayed response A giữa logout và login B, assert B UI/DB/cache không chứa A.

### 28.3. Kotlin: không log raw token

~~~kotlin
import kotlin.test.Test
import kotlin.test.assertEquals

class DiagnosticPrivacyTest {
    @Test
    fun eventSchemaOnlyAllowsWhitelistedFields() {
        val sink = InMemoryDiagnosticSink()
        sink.record(
            SafeDiagnostic(
                event = SafeEventType.SYNC_FAILED,
                error = SafeErrorClass.TIMEOUT,
                elapsedMs = 4500,
                attemptIndex = 2,
                isTestEnvironment = true
            )
        )
        assertEquals(1, sink.events.size)
        // Compile-time typed schema has no accessToken/refreshToken/body.
    }
}
~~~

Không chỉ kiểm ``string.contains("token")` trên event text vì token có thể mã hóa/ở URL/stack cause; typed schema giúp hạn chế nhưng phải audit **tất cả** log paths (OkHttp interceptor, SDK vendor, Analytics, crash extras, `print`/`NSLog`).

### 28.4. Swift: kiểm Keychain policy và owner

~~~swift
import XCTest

struct SecuritySession: Equatable {
    let accountID: String
    let generation: UInt64
}

func allowLocalResult(
    started: SecuritySession,
    active: SecuritySession
) -> Bool {
    started == active
}

final class SecuritySessionTests: XCTestCase {
    func testLateAResultNotAppliedToB() {
        let started = SecuritySession(accountID: "A", generation: 7)
        let active = SecuritySession(accountID: "B", generation: 8)
        XCTAssertFalse(allowLocalResult(started: started, active: active))
    }

    func testSameAccountReloginChangesGeneration() {
        let started = SecuritySession(accountID: "A", generation: 7)
        let active = SecuritySession(accountID: "A", generation: 9)
        XCTAssertFalse(allowLocalResult(started: started, active: active))
    }
}
~~~

Đây là Swift pure logic tests; Keychain `SecItemAdd/CopyMatching/Update/Delete` cần iOS integration tests trên test app/device, so attributes thật (accessibility, access group, synchronizable) và lifecycle unlock/restore, không dùng token production.

### 28.5. Test retention bằng fake clock

~~~kotlin
data class DiagnosticEntry(
    val createdAtEpochMs: Long,
    val byteSize: Long
)

fun withinRetention(
    entry: DiagnosticEntry,
    nowEpochMs: Long,
    maxAgeMs: Long
): Boolean =
    entry.createdAtEpochMs <= nowEpochMs &&
    nowEpochMs - entry.createdAtEpochMs < maxAgeMs

val sevenDaysMs = 7L * 24 * 60 * 60 * 1000
check(withinRetention(DiagnosticEntry(1_000L, 250), 2_000L, sevenDaysMs))
check(!withinRetention(
    DiagnosticEntry(1_000L, 250),
    1_000L + sevenDaysMs,
    sevenDaysMs
))
~~~

Đây là app-level retention calculator, **không** xử lý mọi wall-clock tampering/timezone/distributed timestamp. Quota manager thực phải kết hợp **age limit + bytes cap + count cap**, có overflow guard và storage transaction. Không tính bytes của `String.length` làm disk size vì UTF-8 multibyte, framing và filesystem overhead.

### 28.6. Backup/restore test có hai oracle

~~~text
Before:
  write synthetic marker "SECRET_PREF_SHOULD_NOT_RESTORE"
  write synthetic marker "PUBLIC_RECOVERABLE_ALLOWED"
  write encrypted DRAFT-101 fixture under K-A

After cloud restore / after D2D restore (separate runs):
  exclude marker absent = confidentiality oracle
  allowed marker present = restore availability oracle
  key availability known (present/missing/invalid)
  app does not auto-login old account
  inaccessible data produces explicit recovery state
~~~

Không tự sửa Android backup system directories hoặc giả restore thành công chỉ vì copy SQLite file thủ công. Test phải dùng **đường backup/restore mà người dùng thực sự dùng**, khi platform/setup cho phép.

### 28.7. Kiểm lớp ảnh và file protection

- Android: file original tồn tại sau process kill/cache eviction, không nằm trong public MediaStore nếu app không chủ động export.
- iOS: file `completeFileProtection` không đọc khi device locked; `UntilFirstUserAuthentication` được kiểm sau reboot/unlock thật trên device hỗ trợ.
- EXIF GPS: synthetic JPEG có metadata giả, derivative upload có/không có GPS theo policy.
- Thumbnail: bị dọn khỏi Caches nhưng original vẫn còn và có thể tái tạo.
- Key missing: app không lặp giải mã gây crash loop và không âm thầm xóa user draft.

### 28.8. Chứng minh lỗi dữ liệu log đã được sửa

Không chỉ “grep không thấy token hôm nay”. Dùng fixture token giả có pattern nhận diện rõ, chạy login/refresh/upload/error paths, thu **test-only** Logcat/OSLog/HTTP interceptor/crash SDK payload, quét allowlist/schema. Khi không thể kiểm vendor downstream portal, ghi rõ chưa kiểm, chặn upload test secrets thật và mở security review.

## 29. Anti-pattern và hậu quả

| Sai lầm | Hậu quả | Biện pháp |
|---|---|---|
| Token trong plaintext SharedPreferences/UserDefaults. | Có thể rò qua backup/debug/malware. | Secure credential storage và backup policy. |
| Base64 token rồi gọi là encrypted. | Giải mã công khai, không bảo mật. | OS key storage + vetted crypto. |
| Mã hóa DB bằng key hardcoded trong app. | Key dễ trích từ APK/IPA. | Device-protected keys và recovery design. |
| Dùng AES-ECB cho nội dung. | Lộ pattern, thiếu integrity. | Authenticated encryption được review. |
| Reuse GCM nonce với cùng key. | Phá thuộc tính bảo mật của AEAD. | Provider-random unique nonce và tests. |
| Mã hóa mà không xác minh tag/corruption. | Data tamper được render/ghi tiếp. | Fail closed, quarantine và recovery. |
| Decrypt fail rồi tự động xóa nháp. | Mất dữ liệu có thể còn phục hồi. | Phân loại missing key/corrupt/owner, minh bạch. |
| Room không có SQLCipher nhưng nói “DB app-level encrypted”. | Sai security claim. | Nêu rõ OS sandbox vs cipher integration. |
| Đặt original ảnh chưa sync trong cacheDir. | OS dọn, mất ảnh. | Durable private storage. |
| Đặt token trong external/public storage. | App khác/backup có thể truy cập. | Keystore/Keychain, private sandbox. |
| Xử lý tên file raw từ user. | Path traversal/overwrite. | Controlled IDs/canonical path checks. |
| Exported ContentProvider không có permission. | Rò toàn bộ attachments. | Narrow grants/authority checks. |
| Sao lưu DB encrypted nhưng không backup/recover key. | Restore thành ciphertext không mở được. | Exclusions hoặc recovery mechanism. |
| Tắt `allowBackup` rồi tin chặn mọi D2D. | D2D vẫn chuyển dữ liệu trên một số môi trường. | Separate dataExtractionRules + OS tests. |
| Chỉ viết rules Android 12+ mà hỗ trợ Android 11. | Legacy backup không theo dự kiến. | FullBackupContent cho OS cũ. |
| Backup rules path sai thư mục. | Secret lọt backup. | Synthetic marker restore test. |
| Dùng `noBackupFilesDir` làm bản duy nhất cần migrate. | Mất data khi đổi máy/reinstall. | Durable sync/user recovery policy. |
| Xem `Keychain` như file Documents. | Hiểu sai migration/accessibility. | Chọn `kSecAttrAccessible` đúng. |
| Dùng `WhenUnlocked` rồi worker cần locked access. | Background fail. | Policy phù hợp hoặc đợi unlock. |
| Chọn `AfterFirstUnlock` cho mọi secret để dễ sync. | Mở rộng accessibility không cần. | Least privilege. |
| Dùng `ThisDeviceOnly` nhưng hứa chuyển tất cả token. | Restore/login thất bại. | Reauth và UX rõ. |
| Tin uninstall iOS chắc xóa Keychain mọi trường hợp. | Phiên cũ có thể resurrect. | Installation/session validation. |
| Keychain delete-then-add bị gọi là atomic rotation. | Crash gap mất token. | SecItemUpdate/coordinator và recovery. |
| Gắn exclusion vào thumbnail rồi replace nhưng không kiểm lại. | File mới bị backup ngoài dự kiến. | Reapply/readback attribute. |
| Đặt Documents file private vào backup mặc định không review. | Rủi ro lưu quá rộng. | Data inventory + iOS backup policy. |
| File Protection `.none` cho toàn DB để background chạy. | Weak at-rest protection. | Product/OS scheduling tradeoff. |
| Thấy first unlock thành công nên tin file `complete` đọc khi locked. | Lỗi khi máy khóa. | Test lock-state đúng class. |
| Logout chỉ clear UI, không chặn callback cũ. | A response ghi lại cache/DB B. | Owner/session guard tại mọi write. |
| Same-account relogin không tăng generation. | Old token/response áp vào session mới. | Login incarnation ID. |
| Xóa token đồng nghĩa xóa cả draft chưa sync. | Mất công sức user. | Tách credential và durable data policy. |
| Worker A dùng CurrentSession token B. | Cross-account mutation. | Owner-scoped job + auth guard. |
| POST timeout tạo idempotency key mới. | Hai server records. | Durable key/reconcile. |
| Lưu JSON full response trong crash extras. | Vendor nhận PII/secret. | Typed minimal diagnostic schema. |
| Log `data class.toString()` của LoginResponse. | In raw AT/RT. | Không log DTO secret fields. |
| OkHttp logging interceptor BODY ở release. | Raw payload/token leak. | Redaction/disable cho production. |
| `Logger(... privacy: .public)` với email. | PII có thể hiện ra công khai. | Private fields không vào log nếu không cần. |
| Hash email SHA-256 rồi gọi anonymous. | Re-identification/dictionary attack. | Scope-limited opaque IDs/HMAC policy. |
| Exception message chứa request body. | Crash report lộ nội dung. | Error enum/sanitization. |
| Diagnostic queue không giới hạn. | Full disk/retention vô hạn. | Quota/TTL/sampling, cleanup. |
| Chỉ xóa log local sau upload vendor. | Bản ở vendor vẫn còn. | Lifecycle/retention/deletion end-to-end. |
| Copy ảnh/clipboard vào support ticket nguyên trạng. | Lộ dữ liệu qua nhân viên hỗ trợ. | User-approved sanitized export. |
| Hứa secure wipe mọi flash/cloud backup. | Claim không chứng minh được. | Mô tả crypto-erasure và giới hạn. |
| Root/jailbreak signal thay backend authorization. | Bypass/false positives. | ACL server và nhiều lớp bảo vệ. |
| Chỉ test fake XML, không chạy OS restore. | Không chứng minh thực tế. | Device/cloud/D2D acceptance tests. |
| Test backup với tài khoản/ảnh thật. | Privacy breach. | Synthetic markers/test accounts. |
| Báo PASS dù key missing path chưa xảy ra. | False assurance. | INCONCLUSIVE và test đúng fault. |

## 30. Checklist trước khi phát hành Android/iOS: data-at-rest, backup và log

### 30.1. Data inventory và mục đích

- [ ] Có danh sách DB/tệp/cache/credentials/outbox/logs và data owners.
- [ ] Mỗi loại có mục đích, classification, source of truth và retention.
- [ ] Data dùng cho test hoàn toàn synthetic; không credential/ảnh/PII thật.
- [ ] Không lưu field user nhạy cảm nếu màn hình/feature không cần.
- [ ] Account/tenant/permission epoch có trong cache và DB scope khi cần.
- [ ] DRAFT-101/PHOTO-201 chưa sync không nằm duy nhất trong cache/tmp.
- [ ] Không để raw URL query, EXIF GPS hoặc tên customer lọt logs/filenames vô ý.
- [ ] Đã xác định dữ liệu nào được/không được backup và lý do.
- [ ] Có kế hoạch xóa khi logout, account deletion và user local delete.

### 30.2. Mã hóa và quản lý khóa

- [ ] Không hardcode secret keys hay dùng Base64/XOR làm encryption.
- [ ] Dùng vetted cryptography/API, authenticated encryption khi cần.
- [ ] GCM nonce/IV duy nhất theo key, có versioned envelope và tag verification.
- [ ] Key lifecycle tạo/dùng/rotation/restore/deletion/revocation đã thiết kế.
- [ ] Không serialize raw device-bound keys để “tiện backup”.
- [ ] Có test tampered ciphertext, missing key, invalidation, corruption và migration.
- [ ] Không catch decrypt exception rồi tự xóa user data im lặng.
- [ ] Có recovery UX cho ciphertext không đọc được sau restore.
- [ ] Nếu dùng full DB encryption, đã xác minh **thật sự** tích hợp cipher và migration.
- [ ] Không lưu decrypted payload trong crash extras/debug snapshots hoặc clipboard.

### 30.3. Android sandbox và Keystore

- [ ] Token không nằm plaintext trong SharedPreferences/DataStore/SQLite.
- [ ] Keystore key purpose/algorithm/availability/auth policy phù hợp.
- [ ] StrongBox/TEE capability không được giả định có trên mọi device.
- [ ] App-private files và databases có owner scope rõ.
- [ ] `cacheDir`/`noBackupFilesDir` được dùng đúng mục đích/durability.
- [ ] Public/external storage và ContentProvider không để lộ private report.
- [ ] FileProvider/SAF grants narrow, có permission lifecycle và cleanup.
- [ ] Background workers không lấy token B cho operation A.
- [ ] Crash/Logcat/network interceptors đã được kiểm redaction.
- [ ] Dải Android API/target dùng đúng backup configurations.

### 30.4. Android backup/restore

- [ ] Đã review `allowBackup` riêng với cloud backup và D2D.
- [ ] Android 12+ có `dataExtractionRules` theo product support.
- [ ] Android 11 và cũ hơn có `fullBackupContent` nếu còn hỗ trợ.
- [ ] Rules cloud và D2D exclude đúng domain/path, không wildcard tùy tiện.
- [ ] Không backup encrypted prefs/DB khi key không thể migrate mà không có recovery.
- [ ] `noBackupFilesDir`/cache exclusion được hiểu, không làm mất dữ liệu cần khôi phục.
- [ ] Có synthetic marker test cho cloud restore và D2D khi môi trường hỗ trợ.
- [ ] Kiểm backup path sau app schema/file migration.
- [ ] Key missing sau restore dẫn tới state/rehydration an toàn, không crash loop.
- [ ] Không tự sign in chỉ vì backup chứa account metadata.

### 30.5. iOS Keychain và Data Protection

- [ ] Token/password không lưu trong UserDefaults/Documents như plaintext.
- [ ] Keychain `kSecAttrAccessible` chọn mức hạn chế nhất tương thích use case.
- [ ] `ThisDeviceOnly` không được hứa migrate sang máy khác.
- [ ] `WhenPasscodeSetThisDeviceOnly` có nhánh passcode disabled.
- [ ] `AfterFirstUnlock` chỉ dùng khi background access thật sự cần.
- [ ] Keychain synchronizable/migration/access group được thiết kế riêng.
- [ ] Logout xóa/revoke credential đúng account, chặn late refresh commit.
- [ ] Keychain update/rotation không phụ thuộc delete-then-add không atomic.
- [ ] Data Protection file class phù hợp foreground/background khi device locked.
- [ ] Đã test file attributes sau create/replace/move, trên device khi cần.
- [ ] App reinstall/restore không tự resurrect session cũ.
- [ ] Multi-scene/App Group/extension access có entitlement và owner scope đúng.

### 30.6. iOS backup và files

- [ ] Documents/Application Support/Caches/tmp được dùng đúng durability.
- [ ] Regenerable derivatives được đưa vào Caches hoặc excluded-from-backup khi phù hợp.
- [ ] `isExcludedFromBackup` được set/reapply sau replace và không coi là absolute guarantee.
- [ ] Không exclude original chưa sync một cách làm user mất data mà không có recovery.
- [ ] Không backup raw token cùng ciphertext/recovery key.
- [ ] Restore encrypted file có owner/key/version checks.
- [ ] iCloud/device backup migration được test theo OS được hỗ trợ.
- [ ] App switcher/screenshot/clipboard policy cho dữ liệu nhạy cảm có review.
- [ ] PhotosPicker/Files/share sheet không copy private data trái chủ đích.
- [ ] EXIF GPS metadata được giữ/xóa theo mục đích sản phẩm.

### 30.7. Log, crash và analytics

- [ ] Production log schema là **allowlist**, không arbitrary DTO/request/response.
- [ ] Không access/refresh token, password, cookies, raw payload, ảnh, GPS.
- [ ] URL query/signed links và exception messages được sanitize.
- [ ] Không `data class.toString()` của đối tượng chứa secrets.
- [ ] Android Logcat/OkHttp interceptors không còn BODY logging nhạy cảm.
- [ ] Swift `Logger` public fields chỉ là values thực sự an toàn.
- [ ] Crash/analytics SDK custom keys, breadcrumbs và auto collection đã review.
- [ ] Local diagnostic queue có TTL/size/count limits và user deletion support.
- [ ] Vendor dashboards/export/support tickets có ACL/retention/deletion process.
- [ ] Opaque IDs được scope/retention, không tuyên bố hash email là anonymous.
- [ ] Log injection được xử lý bằng structured encoding/length limits.
- [ ] Có incident workflow nếu credentials từng lộ trong logs.
- [ ] Test schema/unit và test actual SDK/network logging pipeline riêng.

### 30.8. Xóa, recovery và chứng cứ

- [ ] Xóa local data có cảnh báo nháp/outbox chưa sync.
- [ ] Logout khác account deletion, giữ đúng user intent.
- [ ] Xóa data không tự hứa secure wipe tuyệt đối mọi backup/cloud/flash.
- [ ] Có crypto-erasure design nếu khả thi và rõ giới hạn.
- [ ] Đã test backend ACL sau account switch, cùng account relogin và restore.
- [ ] POST timeout dùng same operation ID/idempotency key và đối soát server count.
- [ ] Có test actual OS process death/locked device khi liên quan.
- [ ] Security acceptance test không phụ thuộc debug-only bypass.
- [ ] Kết quả chưa xác minh thực tế ghi NOT TESTED/INCONCLUSIVE, không PASS.
- [ ] Mọi evidence/screenshot/test logs được redacted và có kế hoạch xóa.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Vì sao app sandbox không tự giải quyết vấn đề backup/log khi có dữ liệu nhạy cảm?

**Câu 2.** Mục tiêu của data inventory là gì và vì sao extension file không đủ để phân loại?

**Câu 3.** Phân biệt device encryption, app-level encryption và TLS.

**Câu 4.** Vì sao AES-GCM cần nonce unique và authentication tag?

**Câu 5.** Android Keystore được thiết kế để lưu gì? Có nên gửi ảnh 8 MiB trực tiếp vào nó?

**Câu 6.** Room database có tự được app-level encrypted chỉ vì nằm trong sandbox không?

**Câu 7.** `filesDir`, `noBackupFilesDir` và `cacheDir` khác nhau thế nào?

**Câu 8.** Vì sao original PHOTO-201 chưa sync không được nằm duy nhất trong `cacheDir`?

**Câu 9.** Vì sao backup ciphertext mà không backup/recover key có thể khiến restore vô dụng?

**Câu 10.** `android:allowBackup=false` có luôn ngăn device-to-device transfer trên mọi Android 12+ không?

**Câu 11.** Nếu hỗ trợ cả Android 11 và Android 13, cần review hai bộ backup rules nào?

**Câu 12.** Một Android restore test cần kiểm những marker nào để đánh giá cả bảo mật và độ bền?

**Câu 13.** Keychain khác UserDefaults về chức năng lưu secret?

**Câu 14.** `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` khác `WhenUnlocked` ở điểm nào khi đổi máy?

**Câu 15.** Vì sao `AfterFirstUnlock` phù hợp một số background use nhưng có security trade-off?

**Câu 16.** Với `WhenPasscodeSetThisDeviceOnly`, điều gì có thể xảy ra nếu user tắt passcode?

**Câu 17.** Keychain item có chắc biến mất khi app iOS được uninstall không?

**Câu 18.** `FileProtectionType.complete` khác `completeUntilFirstUserAuthentication` thế nào?

**Câu 19.** Vì sao `isExcludedFromBackup` trên iOS không nên được coi là bảo đảm tuyệt đối?

**Câu 20.** `ThisDeviceOnly` có đồng nghĩa encrypted document sẽ restore và decrypt ở máy mới không?

**Câu 21.** Tại sao logout phải chặn late callback ở cache write/DB/secure store chứ không chỉ UI?

**Câu 22.** Same-account relogin A/gen7 → A/gen9 có được nhận token refresh kết quả gen7 không?

**Câu 23.** Cần làm gì với outbox OP-301 của A khi B login?

**Câu 24.** Một token bị in vào crash vendor, chỉ xóa Logcat là đủ chưa?

**Câu 25.** Vì sao `LoginResponse.toString()` là lỗi phổ biến trong log?

**Câu 26.** `Logger privacy: .private` có làm việc log refresh token trở thành cần thiết/an toàn tuyệt đối không?

**Câu 27.** Hash email bằng SHA-256 không salt có biến user ID thành anonymous không?

**Câu 28.** Với 120 events/ngày, mỗi event 250 bytes, retention 7 ngày, tổng bytes/KiB bao nhiêu?

**Câu 29.** Làm sao xử lý EXIF GPS nếu sản phẩm chỉ cần ảnh minh họa?

**Câu 30.** Xóa file local có xóa được mọi cloud backup, crash report và server copy ngay không?

**Câu 31.** Vì sao Root/jailbreak detection không thay được backend authorization?

**Câu 32.** Test tình huống ciphertext bị sửa một byte nên mong đợi outcome gì?

**Câu 33.** Một bài kiểm thử backup/restore chỉ dùng fake repository có đủ để báo PASS cho D2D trên thiết bị thật không?

**Câu 34.** Nêu ít nhất tám trường có thể ghi an toàn trong log và tám trường không nên log.

### 31.2. Đáp án

1. Sandbox giới hạn apps khác đọc trực tiếp trong điều kiện OS bình thường, nhưng app vẫn có thể upload log, export file, backup/restore dữ liệu hoặc rò qua debugging/SDK. Cần policy cho toàn data lifecycle.
2. Inventory ghi classification, owner, storage, backup, retention, logging, deletion. `.jpg` có GPS/khách hàng; `.json` có token; extension không cho biết giá trị thực.
3. Device encryption bảo vệ dữ liệu ở mức hệ điều hành; app-level encryption bảo vệ nội dung riêng với keys; TLS bảo vệ lúc truyền. Không lớp nào tự thay server ACL.
4. Reuse nonce với cùng key có thể phá confidentiality/integrity của GCM; tag cho phép phát hiện ciphertext bị sửa, cần verify trước dùng plaintext.
5. Keystore bảo vệ cryptographic keys và cung cấp crypto operations; không thích hợp làm nơi lưu ảnh lớn. File/DB encryption phải dùng key từ design thích hợp và storage riêng.
6. Không. Room quản lý DB schema/query, mặc định không là app-level database encryption. Cần cryptographic integration nếu risk review yêu cầu.
7. `filesDir` dùng private durable files (có thể vào backup), `noBackupFilesDir` private files tự loại khỏi Auto Backup, `cacheDir` có thể được OS evict. Không file nào thay owner policy.
8. Cache có thể bị OS dọn, user mất ảnh trước sync; giữ original durable và chỉ thumbnails trong cache.
9. Device-bound key không tự migrate; ciphertext restore sang new device không có key thì không decrypt. Cần rehydrate/sync/encrypted recovery plan hoặc tránh backup ciphertext.
10. Không; trên một số OEM/target Android 12+ có D2D behavior khác cloud dù allowBackup=false. Review dataExtractionRules và test.
11. `fullBackupContent` cho Android 11 trở xuống và `dataExtractionRules` cloud/D2D cho Android 12+ theo target behavior.
12. Marker sensitive phải absent, marker được phép backup phải present, key availability/rehydration phải đúng, không auto-login sai owner; không dùng secret/PII thật.
13. Keychain được thiết kế cho credential/secret với access classes, còn UserDefaults cho preferences và không bảo vệ secret như Keychain.
14. Cả hai giới hạn access lúc unlocked, nhưng suffix `ThisDeviceOnly` không migrate sang thiết bị mới; `WhenUnlocked` có thể migrate theo cơ chế encrypted backup hỗ trợ.
15. Sau first unlock kể từ boot, item có thể accessible khi máy lock; giúp background jobs nhưng mở rộng availability window, cần threat model review.
16. Item class này bị xóa khi passcode bị tắt; app phải xử lý mất credential/re-login.
17. Không nên dựa vào giả định đó. Keychain có thể có lifecycle khác app container, nên fresh install/reinstall phải kiểm session/owner chính xác.
18. `complete` không truy cập khi device locked; `completeUntilFirstUserAuthentication` sau first unlock có thể truy cập dù khóa lại, đến khi reboot lại.
19. Apple mô tả nó là hướng dẫn backup và file operations có thể reset metadata; phải reapply/readback, không dùng làm security guarantee tuyệt đối.
20. Không. `ThisDeviceOnly` khiến key/item không migrate new device; encrypted file có thể backup nhưng thiếu key, cần recovery khác.
21. A callback có thể về **sau** khi clear và tái chèn A vào B DB/cache; credential refresh A có thể overwrite B secure store. Guard ở từng điểm ghi.
22. Không. Login incarnation/session generation đã đổi; cùng account ID không đủ chứng minh phiên còn hợp lệ.
23. Không dùng token B và không tự xóa nháp A; pause/reconcile đúng owner A, theo user retention policy.
24. Chưa đủ; credential có thể đã bị upload/đọc. Ngăn log mới, revoke/rotate token, review vendor copies/retention và incident obligations.
25. Generated `toString()` của data class có thể in access/refresh token fields dù developer chỉ muốn debug error.
26. Không. Privacy annotation chỉ hỗ trợ log subsystem formatting, không thay mục đích data minimization, encryption hay retention; đừng log secret nếu không cần.
27. Không. Email dễ dictionary attack, hash lâu dài vẫn có thể tracking; dùng opaque IDs scope-limited và policy khi cần correlation.
28. \(120\times7=840\) events, \(840\times250=210\,000\) bytes, \(\approx205{,}08\) KiB; thêm framing/storage overhead để tính disk cap thật.
29. Tạo derivative upload bỏ EXIF GPS nếu không cần, giữ orientation theo pipeline, không vô tình copy tọa độ vào logs/cache.
30. Không. Các backups/server/vendor/export copies có lifecycle riêng, cần deletion workflows và giải thích giới hạn; local file deletion không là secure wipe vật lý tuyệt đối.
31. Root signals có thể bị bypass/false positive; backend phải enforce ACL và apps vẫn cần Keychain/Keystore, privacy-safe logs.
32. Authenticated decryption fail, không render nội dung sai, ghi category `integrity_failure` và vào recovery/quarantine theo policy.
33. Không. Fake chỉ chứng minh policy code; cần Android OS/backup transport device test và check D2D rules thật. Nếu thiếu môi trường ghi INCONCLUSIVE.
34. Có thể ghi: event type, platform, app build, error class, operation category, attempt index, elapsed bucket, result class, synthetic correlation ID (trong test). Không nên log: AT/RT, password, cookie, raw report text, ảnh, GPS, email/phone, signed URL, Keychain/raw DB dump.

## 32. Tài liệu chính thức và những giới hạn cần xác minh

### 32.1. Android: data storage, Keystore và backup

- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore): hardware-backed/software-backed keys, key usages và hạn chế export.
- [Android Developers — KeyGenParameterSpec](https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec): key purpose, block mode, padding, user-auth policy và supported key properties.
- [Android Developers — Back up user data with Auto Backup](https://developer.android.com/identity/data/autobackup): `allowBackup`, cloud/D2D, `fullBackupContent`, `dataExtractionRules`, include/exclude paths, encryption constraints và platform variations.
- [Android Developers — Android 12 backup/restore behavior changes](https://developer.android.com/about/versions/12/behavior-changes-12): cloud vs D2D differences, vendor behavior và backup rule format.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): internal/external app-specific dirs, cache, app-private files và OS cleanup.
- [Android Developers — Data and file storage overview](https://developer.android.com/training/data-storage): storage choices và permission boundaries.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): SQLite data layer, entities/DAO/schema/transactions.
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting): permission lifecycle/one-time permissions khi sử dụng camera/media/location.
- [Android Developers — Security-crypto EncryptedSharedPreferences API](https://developer.android.com/reference/androidx/security/crypto/EncryptedSharedPreferences): **deprecated API status** và cảnh báo encrypted prefs không nên backup khi keys không restore.
- [Android Developers — Share files securely with FileProvider](https://developer.android.com/training/secure-file-sharing): content URIs và grants thay vì public raw paths.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): durable jobs, retry/constraints và background lifecycle.

**Lưu ý cập nhật:** Android backup guide hiện cũng mô tả các hình thức chuyển dữ liệu giữa nền tảng ở những phiên bản mới. Khi target Android có khả năng cross-platform transfer, phải review thêm policies tương ứng; ví dụ XML mục 8 chỉ minh họa cloud và D2D, **không khẳng định bảo vệ đầy đủ mọi transfer mode mới**.

### 32.2. Apple: Keychain, Data Protection và backup

- [Apple Developer — Keychain Items](https://developer.apple.com/documentation/security/keychain-items): secret items, attributes và access control.
- [Apple Developer — Using the Keychain to Manage User Secrets](https://developer.apple.com/documentation/security/using-the-keychain-to-manage-user-secrets): lưu/đọc credentials và user auth flow.
- [Apple Developer — Item attribute keys and values](https://developer.apple.com/documentation/security/item-attribute-keys-and-values): `kSecAttrAccessible`, `kSecAttrSynchronizable` và các classes.
- [Apple Developer — Restricting keychain item accessibility](https://developer.apple.com/documentation/security/restricting-keychain-item-accessibility): unlocked/after-first-unlock/passcode, ThisDeviceOnly migration semantics.
- [Apple Developer — SecItemCopyMatching](https://developer.apple.com/documentation/security/secitemcopymatching): đọc items bằng query, OSStatus và access groups.
- [Apple Developer — Updating and deleting keychain items](https://developer.apple.com/documentation/security/updating-and-deleting-keychain-items): `SecItemUpdate`, `SecItemDelete`, không delete/add vô điều kiện khi rotate.
- [Apple Developer — FileProtectionType](https://developer.apple.com/documentation/foundation/fileprotectiontype): `complete`, `completeUnlessOpen`, `completeUntilFirstUserAuthentication`.
- [Apple Developer — Using the file system effectively](https://developer.apple.com/documentation/foundation/using-the-file-system-effectively): Documents/Application Support/Caches/tmp và backup.
- [Apple Developer — Optimizing your app's data for iCloud Backup](https://developer.apple.com/documentation/foundation/optimizing-your-app-s-data-for-icloud-backup): `isExcludedFromBackup`, giới hạn và file replacement.
- [Apple Developer — URLResourceValues.isExcludedFromBackup](https://developer.apple.com/documentation/foundation/urlresourcevalues/isexcludedfrombackup): excluded-from-backup property, cảnh báo với user documents.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): scheduling/expiration khác foreground file access.
- [Apple Developer — PhotosPicker](https://developer.apple.com/documentation/photokit/photospicker): user-selected media và dữ liệu app tự copy.

### 32.3. Logging và security testing

- [Apple Developer — Logger](https://developer.apple.com/documentation/os/logger): structured unified logging, privacy by default for string interpolation.
- [Apple Developer — Generating log messages from your code](https://developer.apple.com/documentation/os/generating-log-messages-from-your-code): redaction/privacy options và log performance.
- [Apple Developer — OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy): public/private/sensitive formatting.
- [Android Developers — Logcat](https://developer.android.com/studio/debug/logcat): device logs và tooling.
- [Android Developers — Security best practices](https://developer.android.com/privacy-and-security/security-best-practices): credential/storage/network/privacy guidance.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): standards về mobile storage, network, platform interaction và privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): test methodology cho local storage, backup, key management, logging và sensitive data leaks.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): server-side authorization, business object ownership và resource constraints.
- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key-management principles, lifecycle và cryptographic controls.

### 32.4. Giới hạn của ví dụ trong bài

1. **Chỉ hoàn thành STEP 4 bài Markdown**. Mã Kotlin/Swift/XML trong bài chưa được biên dịch, không chạy Gradle/Xcode tests, chưa đo Keychain/Keystore trên thiết bị, chưa thực hiện real OS cloud/D2D/iCloud restore hay STEP 6 chuyên môn.
2. Tài liệu security APIs có thể thay đổi theo **targetSdk/OS/OEM/Android backup transport/iOS version**. Những ví dụ manifest/XML có mục tiêu sư phạm và phải đối chiếu actual supported platforms, đặc biệt cross-platform transfer mới.
3. Sample AES-GCM chỉ dành payload nhỏ. Production cần versioned envelope, key/IV lifecycle, authenticated associated data nếu thiết kế, streaming/file or database encryption, key invalidation và memory protection.
4. Keystore hardware backing/StrongBox không mặc định trên mọi thiết bị. `ThisDeviceOnly`/Keychain migration và file Data Protection phụ thuộc class/entitlements/user settings.
5. Ví dụ Swift `storeRefreshToken` dùng `SecItemUpdate` rồi `SecItemAdd` nếu chưa có item; vẫn chỉ là skeleton, chưa xử lý đồng thời, `errSecDuplicateItem`, secure-store errors và auth session token rotation. Dự án thật phải thử trường hợp crash/old task ghi đè phiên mới.
6. `isExcludedFromBackup` iOS là guidance, không bảo đảm loại mọi bản sao trong mọi backup; attribute có thể reset khi replace file. Android `allowBackup=false` không phải universal D2D guarantee.
7. **No backup** và **durability** là mục tiêu khác nhau: data chưa sync mà không thể restore sau mất điện thoại cần product/user recovery decision, không hứa magic cloud recovery.
8. OS sandbox/encryption không phòng toàn diện attacker có quyền runtime/root/jailbreak, screenshot ngoài thiết bị, backend permission failures hoặc third-party telemetry. Defense in depth và backend ACL vẫn bắt buộc.
9. Log redaction chỉ an toàn khi **mọi paths** được kiểm: Logcat, OSLog, print, HTTP interceptors, crash SDK, vendor, server, support tickets. Một typed sink không kiểm được SDK khác tự log raw payload.
10. Mốc log **120 events/ngày × 250 bytes × 7 ngày**, 8MiB original, A/B, K-A và IDs là fixtures; tính toán **không** là dữ liệu đo sản phẩm thật. Tính disk quota thật phải gồm encoding, framing và filesystem overhead.
11. Xóa file local không chứng minh xóa sạch flash/backup/vendor copies; crypto-erasure có điều kiện, server deletion/retention phải được xử lý theo scope và nghĩa vụ áp dụng.
12. Nếu thiếu môi trường kiểm real restore, locked-device behavior, user auth/biometric invalidation hoặc vendor deletion, ghi **NOT TESTED/INCONCLUSIVE**, không khẳng định PASS.

## 33. Tổng kết: giữ quyền kiểm soát dữ liệu trong suốt vòng đời

### 33.1. Bảy nguyên tắc

1. **Phân loại trước khi lưu:** dữ liệu cá nhân, nháp, ảnh, token, cache, log cần mục đích và owner khác nhau.
2. **Sandbox không là toàn bộ security:** Keychain/Keystore, encryption, app-private storage và backend ACL là nhiều lớp bảo vệ.
3. **Backup có ranh giới rõ:** Android cloud/D2D và iOS file backup/Keychain migration phải được thiết kế, test và giải thích khả năng restore.
4. **Key availability quyết định restore:** encrypted bytes không tự giải mã trên thiết bị mới nếu key device-bound không di chuyển; cần recovery UX hoặc server sync phù hợp.
5. **Logout không được trộn user data:** chặn response/token/outbox cũ ghi vào phiên mới ở UI, DB, cache và secure store.
6. **Log tối thiểu, theo loại:** error classes/metadata/bounded IDs giúp debug; không gửi raw credentials/PII/ảnh/vị trí vào logs hoặc vendor.
7. **An toàn và bền vững phải cùng đúng:** original draft chưa sync không bị cache eviction xóa; xóa account có quy trình khác với logout và cần xét backup/vendor copies.

### 33.2. Sơ đồ kiểm tra end-to-end

~~~mermaid
flowchart TD
  INPUT[User data from A] --> CLASS{Classification and owner?}
  CLASS -->|Credential| KEY[Keystore or Keychain policy]
  CLASS -->|Durable draft| DB[Private DB/file with revision and owner]
  CLASS -->|Regenerable| CACHE[Bounded cache with eviction]
  DB --> PROTECT[OS/app protection and encryption when required]
  PROTECT --> BACKUP{Should data be backed up?}
  BACKUP -->|Yes| RECOVERY[Backup + key recovery + version + reauth]
  BACKUP -->|No| EXCLUDE[Android rules / iOS excluded content]
  INPUT --> EVENT[Convert errors to safe diagnostic event]
  EVENT --> LOG[Allowlisted logs/crash telemetry + retention]
  KEY --> SESSION[Session owner and generation checks]
  RECOVERY --> SESSION
  EXCLUDE --> SESSION
  SESSION --> API[Backend authorization and idempotent sync]
  LOG --> DELETE[Access, deletion and incident policy]
  API --> DELETE
~~~

### 33.3. Một phút trước khi release

~~~text
Does any sensitive value reach:
  - plain preferences, public storage or a global cache?
  - cloud/D2D/iCloud backup unintentionally?
  - logs, crash vendor, analytics or support tickets?

Can we:
  - restore required offline data without silently losing its key?
  - prevent A's late response/worker/token from populating B?
  - delete/revoke credentials without wiping unsynced drafts by accident?
  - prove these behaviors with synthetic device/backup/OS tests?
~~~

**Kết luận:** bảo vệ dữ liệu cục bộ, bản sao lưu và log không thể đạt bằng một dòng “enable encryption” hoặc một cờ “disable backup”. Đội ngũ Android/iOS phải biết **dữ liệu nào được lưu bền, khóa nào được phép tồn tại và di chuyển, backup nào có thể chứa bản sao, ai được thấy nội dung sau login/logout và sự kiện nào được gửi tới hệ thống chẩn đoán**. Khi phân loại dữ liệu, bảo vệ khóa, kiểm cloud/device transfer, giữ nháp ngoại tuyến và chỉ phát sinh log an toàn được kết hợp với regression tests, ứng dụng có thể phục hồi sau sự cố **mà không tự làm mất dữ liệu người dùng, không làm sống lại phiên đã đăng xuất và không đưa bí mật ra khỏi phạm vi được phép**.
