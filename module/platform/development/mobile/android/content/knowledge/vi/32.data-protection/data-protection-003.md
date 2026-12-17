# Chọn cách mã hóa dữ liệu cục bộ và quản lý khóa bằng Android Keystore

> **Chương:** Bảo vệ dữ liệu  
> **Ngữ cảnh:** Ứng dụng sổ tay Android dùng **Kotlin, Jetpack Compose, ViewModel/Flow, Room** để lưu ghi chú cục bộ; một **WorkManager** có thể đồng bộ khi có mạng. Nội dung ghi chú, token đăng nhập và bản sao ngoại tuyến có yêu cầu bảo vệ khác nhau. Bài này hướng dẫn chọn mức mã hóa thích hợp, dùng **Android Keystore** giữ khóa mã hóa không xuất ra ứng dụng, thiết kế định dạng bản mã, thử nghiệm lỗi mất khóa và kết hợp an toàn với Room/WorkManager.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **dữ liệu nào cần bảo vệ**, ai có thể tấn công và dữ liệu đi qua những nơi nào: Room, file, backup, log, hàng đợi đồng bộ và bộ nhớ.
2. Phân biệt **mã hóa tệp của Android (FBE)**, **mã hóa dữ liệu ở tầng ứng dụng**, **TLS khi truyền mạng** và **mã hóa đầu cuối (E2EE)**.
3. Chọn giữa **không mã hóa riêng**, **mã hóa từng trường**, **mã hóa cả cơ sở dữ liệu** và **mã hóa file/stream** theo nhu cầu truy vấn, khối lượng dữ liệu và yêu cầu bảo mật.
4. Dùng **Android Keystore** tạo/lấy **khóa AES 256-bit**, giới hạn cho AES/GCM/NoPadding và hiểu khóa không được xuất thẳng ra dưới dạng bytes.
5. Mã hóa/giải mã với **AES-GCM**, IV/nonce duy nhất mỗi lần mã hóa, authentication tag và **Associated Authenticated Data (AAD)** gắn accountId/noteId.
6. Định nghĩa **định dạng bản mã có version**, xử lý dữ liệu hỏng/tamper, nhầm tài khoản và không tự sinh khóa mới để “chữa” dữ liệu cũ không giải mã được.
7. Thiết kế **backup/restore, key rotation, reset tài khoản, BiometricPrompt và StrongBox** mà không nhầm khóa gắn thiết bị với khóa có thể chia sẻ nhiều thiết bị.
8. Kiểm thử bằng các ca **round-trip, sửa bản mã, AAD sai, key bị xóa, restore trên thiết bị khác**; liên hệ với Room, ViewModel và WorkManager.

**Đầu ra thực hành:** Bản demo mã hóa một nội dung ghi chú UTF-8 bằng AES-GCM với khóa Android Keystore. Bản ghi chứa **version + IV + ciphertext/tag**, không chứa khóa. Khi đọc bằng đúng khóa và đúng phạm vi account/note, lấy lại được nội dung. Khi chỉnh sửa một byte bản mã hoặc dùng sai AAD, ứng dụng **từ chối giải mã**, không hiển thị nội dung giả.

## 2. Bắt đầu bằng mô hình đe dọa, không bắt đầu bằng một thư viện mã hóa

Giả sử người dùng lưu ghi chú:

~~~text
accountId = acct-A
noteId = note-42
title = Nhật ký học tập
body = Kế hoạch học Kotlin, Room và WorkManager.
~~~

Ứng dụng cần trả lời những câu hỏi sau:

- Người khác mượn điện thoại **đã mở khóa** có được xem nội dung không?
- Khi mất thiết bị nhưng **đang khóa màn hình**, dữ liệu có được bảo vệ bằng cơ chế hệ điều hành không?
- Một **bản sao lưu** vô tình chứa file database có thể giải mã ở nơi khác không?
- Người dùng **A đăng xuất, B đăng nhập** có thể thấy ghi chú của A không?
- Một **Worker chạy nền** cần đọc nội dung để đồng bộ khi không có người dùng tương tác; điều đó có mâu thuẫn với chính sách “chỉ giải mã sau sinh trắc học” không?
- Nếu **khóa bị mất hoặc hết hiệu lực**, ứng dụng cần phục hồi bằng cách nào mà không phá hủy bản sao duy nhất của ghi chú offline?

### 2.1. Tài sản, nguy cơ và ranh giới

| Tài sản | Nguy cơ điển hình | Biện pháp phù hợp |
| --- | --- | --- |
| Ghi chú nhạy cảm trong Room | Lộ file DB/backup, đọc nhầm account, debugger hoặc log. | Account isolation, mã hóa ở tầng phù hợp, hạn chế log/backup, khóa màn hình ứng dụng khi cần. |
| Access/refresh token | Bị đánh cắp và dùng để gọi API. | Secret storage dựa trên Keystore/thiết kế phù hợp, hạn chế scope, rotation và revoke server. |
| File đính kèm | File lớn bị sao chép hoặc bị sửa ngoài ý muốn. | Kho file riêng của app, mã hóa xác thực theo stream/file và kiểm soát tài nguyên. |
| Outbox WorkManager | Chứa snapshot plaintext trong hàng chờ lâu ngày. | Mã hóa payload cần thiết, account scope, không đưa token/body vào WorkData hoặc log. |
| Dữ liệu trên đường truyền | Nghe lén/chỉnh sửa request. | HTTPS/TLS và xác minh server; không thay bằng mã hóa file local. |
| Khóa mã hóa | Khóa bị xuất ra, lưu plaintext hoặc dùng sai quyền. | Android Keystore, key lifecycle, chính sách auth/hardware rõ ràng. |

**Không có một cờ “encrypted=true” giải quyết được tất cả.** Mã hóa dữ liệu lưu trữ không ngăn được một ứng dụng đã được cấp quyền đọc giải mã sai tài khoản; nó cũng không tự xóa token khỏi log, ngăn ảnh chụp màn hình hoặc xác minh quyền trên backend.

### 2.2. Ba tầng bảo vệ độc lập

~~~text
Người dùng → Compose/ViewModel
                 │
                 ▼
          Repository / Room
                 │
                 ├── Mã hóa tầng ứng dụng (tùy yêu cầu)
                 │       └── AES-GCM + key Android Keystore
                 │
                 ▼
          Android file storage
                 └── Android File-Based Encryption (FBE)

          HTTPS/TLS khi gửi server là một lớp khác.
          Server authorization vẫn phải kiểm tra account/quyền.
~~~

**FBE** giúp bảo vệ dữ liệu ở mức hệ điều hành, đặc biệt ở trạng thái thiết bị chưa được mở khóa. Nó không tự cung cấp chính sách “mỗi tài khoản một khóa”, không thay thế việc kiểm tra accountId tại Room và không bảo đảm plaintext không xuất hiện khi app được phép truy cập sau khi người dùng mở khóa.

**TLS** bảo vệ dữ liệu trên đường truyền tới server. **Android Keystore** bảo vệ việc sử dụng khóa cục bộ. **E2EE** đòi hỏi các bên đầu cuối quản lý khóa theo giao thức riêng; chỉ mã hóa Room bằng Keystore rồi để server nhận plaintext **không phải E2EE**.

## 3. Chọn giải pháp: không phải dữ liệu nào cũng cần mã hóa riêng

| Nhu cầu | Cách thường phù hợp | Đánh đổi |
| --- | --- | --- |
| App lưu theme, lựa chọn UI không nhạy cảm | DataStore/filesDir với bảo vệ chuẩn của Android. | Thêm AES-GCM riêng có thể chỉ làm tăng phức tạp. |
| Ghi chú nhạy cảm, vẫn cần tra cứu một số trường | **Mã hóa từng trường/payload** bằng AEAD, giữ metadata tối thiểu được phép lộ. | Không thể FTS/LIKE trực tiếp trên ciphertext; phải thiết kế chỉ mục/tìm kiếm riêng. |
| Muốn bảo vệ nhiều bảng Room, index và journal cùng lúc | **Mã hóa toàn DB** bằng giải pháp SQLite mã hóa được bảo trì và tương thích Room, có quản lý passphrase. | Tăng chi phí vận hành, migration, hiệu năng, backup; Keystore không tự mã hóa file DB. |
| File nhỏ độc lập (cấu hình bí mật, export) | AES-GCM với định dạng versioned, atomic write và khóa được bảo vệ. | Cần quản lý IV, tag, backup và phục hồi khi mất khóa. |
| Tệp lớn, đính kèm/media | **Authenticated streaming encryption** của thư viện đáng tin cậy, dùng chunk/segment đúng thiết kế. | Không nên nạp toàn file vào RAM hoặc tự sáng chế AES-GCM chunking. |
| Bí mật phải tồn tại trên nhiều thiết bị | Thiết kế **đồng bộ/khôi phục khóa** có xác thực và bảo vệ thích hợp. | Khóa Android Keystore theo thiết bị **không tự chuyển** sang thiết bị khác. |
| Dữ liệu phải giải mã được trong background | Key policy cho phép Worker sử dụng không cần tương tác người dùng, hoặc lưu payload đã mã hóa theo cơ chế phù hợp. | Không đồng thời hứa “chỉ mở bằng vân tay” và “Worker luôn giải mã khi máy khóa” nếu cùng một key bắt buộc mỗi lần xác thực. |

### 3.1. Room không tự được mã hóa khi bạn dùng Keystore

Việc tạo một khóa trong Android Keystore **không làm Room/SQLite tự mã hóa**. Nếu trường `body` trong Entity là String plaintext, SQLite vẫn có thể ghi nội dung đó vào database, index, WAL hoặc bản backup tùy cấu hình.

Để mã hóa từng trường, Repository mã hóa trước khi **DAO.insert/upsert**, rồi giải mã sau khi đọc. Để mã hóa toàn DB, bạn cần một **SQLite encryption engine/provider** tương thích và quản lý passphrase, migration, schema, journal và rủi ro. Không có câu lệnh Room chuẩn như `@Database(encrypted = true)` giúp tự thực hiện toàn bộ.

### 3.2. DataStore không phải kho mã hóa mặc định

**Preferences DataStore** và **Proto DataStore** hỗ trợ lưu trạng thái bền vững, an toàn về thao tác cập nhật; không nên suy ra mọi giá trị trong đó đều được mã hóa riêng bằng khóa Keystore. Có thể lưu account ID không bí mật trong DataStore, nhưng không để refresh token plaintext chỉ vì DataStore tiện dùng.

**Lưu ý thư viện:** Một số API trong `androidx.security:security-crypto`, bao gồm `EncryptedSharedPreferences`, `EncryptedFile` và `MasterKey`, đã được đánh dấu deprecated trong tài liệu AndroidX. Không chọn chúng chỉ vì hướng dẫn cũ gọi là “mặc định an toàn”; cần xác minh tình trạng API và chọn giải pháp được hỗ trợ cho phiên bản dự án. Với ví dụ nhỏ trong bài, dùng trực tiếp **JCA + Android Keystore** để minh họa cơ chế.

## 4. Android Keystore lưu gì và không lưu gì?

**Android Keystore** là hệ thống quản lý khóa mật mã của Android. Ứng dụng có thể tạo khóa và yêu cầu các phép toán mật mã mà không cần lấy **raw key bytes** ra không gian ứng dụng. Tùy phần cứng/thiết bị, khóa và phép toán có thể được bảo vệ bởi môi trường phần cứng; **không được mặc định mọi thiết bị có StrongBox hoặc mọi khóa đều hardware-backed**.

~~~text
App request: "Tạo AES key alias notes_aes_gcm_v1"
                         │
                         ▼
                   Android Keystore
                         │
                         ▼
          SecretKey handle / alias trong app
                         │
              Cipher.init(key) + doFinal()
                         │
                         ▼
          Ciphertext + IV + authentication tag

Không ghi key.getEncoded() vào file, log hay Room.
~~~

### 4.1. Key alias không phải secret key

Ví dụ:

~~~text
key alias = "notes_aes_gcm_v1"
secret key = vật liệu khóa được Keystore giữ
encrypted blob = version || IV || ciphertext || tag
~~~

**Alias** chỉ là tên để tra cứu khóa. Nó không phải mật khẩu hoặc bản mã; lưu alias trong metadata không tạo ra một cơ chế xác thực mới. **Khóa AES thực** được dùng bởi Keystore provider qua `SecretKey` và `Cipher`.

### 4.2. API và thuật toán được dùng trong bài

- **KeyGenerator**: `KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")`.
- **KeyGenParameterSpec**: khai báo mục đích `PURPOSE_ENCRYPT | PURPOSE_DECRYPT`, `BLOCK_MODE_GCM`, `ENCRYPTION_PADDING_NONE` và kích thước 256-bit.
- **KeyStore**: `KeyStore.getInstance("AndroidKeyStore")`, `load(null)` rồi `getKey(alias, null)`.
- **Cipher**: `Cipher.getInstance("AES/GCM/NoPadding")`; dùng `init(ENCRYPT_MODE, key)` để provider tạo IV mới; khi giải mã dùng `GCMParameterSpec(128, iv)`.

Các API tạo khóa Keystore kiểu này yêu cầu **Android API 23+**. Ứng dụng phải kiểm thử trên các Android version/thiết bị mà sản phẩm hỗ trợ; không áp dụng y nguyên cho thiết bị không có provider/thuật toán phù hợp.

### 4.3. StrongBox và hardware-backed là hai khả năng cần kiểm tra

Android Keystore có thể dùng khả năng bảo vệ bằng phần cứng tùy thiết bị. **StrongBox** là lựa chọn tăng mức cô lập trên những thiết bị hỗ trợ; yêu cầu StrongBox không đồng nghĩa chắc chắn sẽ có. Trên Android API 28+, có thể cân nhắc `setIsStrongBoxBacked(true)` khi chính sách bắt buộc; nếu không có, thao tác tạo khóa có thể báo lỗi `StrongBoxUnavailableException`.

**Quyết định sản phẩm:** Nếu StrongBox là yêu cầu bảo mật bắt buộc thì từ chối tạo khóa/đưa ra luồng phù hợp trên thiết bị không hỗ trợ. Nếu chỉ là tùy chọn cải thiện, có thể fallback theo **chính sách rõ ràng**, không âm thầm mô tả khóa software-backed là StrongBox-backed. Kiểm tra đặc tính thực tế của khóa khi cần bằng **KeyInfo** hoặc cơ chế attestation phù hợp, không suy từ tên thiết bị.

## 5. Chọn AES-GCM để mã hóa và kiểm tra toàn vẹn

**AES-GCM** là một chế độ **Authenticated Encryption with Associated Data (AEAD)**. Nó vừa mã hóa nội dung vừa phát hiện khi ciphertext hoặc AAD không khớp với dữ liệu đã được xác thực.

~~~text
Khóa AES-256 trong Keystore
                │
Plaintext ───────┼───────────────┐
                │               │
IV mới mỗi lần ──┤               ▼
AAD: note + account + version → AES-GCM encrypt
                                │
                                ▼
                       ciphertext + tag
                                │
                                ▼
                         Lưu vào Room/file
~~~

**Khi giải mã** phải có **đúng khóa, IV, AAD và ciphertext/tag nguyên vẹn**. Nếu không, `Cipher.doFinal()` từ chối bản mã, thường bằng `AEADBadTagException` hoặc một lỗi mật mã liên quan.

### 5.1. IV/nonce khác secret key

- **Key:** bí mật, giữ trong Keystore theo alias; không ghi vào file.
- **IV/nonce:** không cần bí mật; lưu cùng bản mã để giải mã. Nó phải **không được lặp với cùng một khóa AES-GCM**. Trong ví dụ, để provider sinh IV mới khi `Cipher.init(ENCRYPT_MODE, key)`.
- **Ciphertext:** nội dung đã mã hóa, có thể lưu.
- **Authentication tag:** bằng chứng kiểm tra toàn vẹn của ciphertext/AAD; trong JCA `AES/GCM/NoPadding`, `doFinal()` khi mã hóa thông thường trả ciphertext **kèm tag ở cuối**.
- **AAD:** metadata **không mã hóa** nhưng được xác thực, ví dụ accountId/noteId và nhãn mục đích sử dụng.

**Cấm tái sử dụng IV với cùng khóa GCM.** Dùng cùng nội dung và cùng AAD để mã hóa lần hai vẫn phải tạo IV mới. Không lấy IV từ timestamp, noteId, số tăng thủ công không có quản lý, hoặc giá trị `ByteArray(12)` toàn số 0. Với số lượng bản ghi lớn/tốc độ ghi cao, cần quản lý giới hạn số lần mã hóa, xác suất trùng nonce và chính sách xoay khóa phù hợp.

### 5.2. AAD bảo vệ ngữ cảnh nhưng không mã hóa metadata

Giả sử một bản mã của ghi chú `note-42` thuộc `acct-A`. App có thể đưa vào AAD:

~~~text
purpose = "note-body"
version = 1
accountId = "acct-A"
recordId = "note-42"
~~~

Nếu một bug cố gắng lấy bản mã của note-42 và giải mã dưới ID note-99 hoặc account B, AAD khác và GCM từ chối. Điều đó giúp ngăn **tráo bản ghi trong cùng app**; **không** phải một cơ chế server authorization, và accountId/noteId vẫn có thể lộ trong cột metadata của DB nếu lưu plaintext.

Đừng nối metadata mơ hồ bằng `accountId + ":" + noteId` khi các trường có thể chứa dấu phân cách. Nên dùng **độ dài + byte UTF-8** hoặc một dạng chuẩn hóa không nhập nhằng.

**Giới hạn quan trọng:** AEAD phát hiện sửa đổi không có khóa, nhưng **không tự chống rollback/replay**. Nếu kẻ tấn công thay blob hôm nay bằng một blob cũ vẫn hợp lệ với cùng khóa/AAD, GCM có thể giải mã thành công. Nếu cần phát hiện phiên bản cũ bị khôi phục, dùng version/sequence được xác minh ở một nguồn tin cậy hoặc giao thức đối soát được thiết kế riêng.

### 5.3. Định dạng bản mã có version

Ví dụ bài học dùng dạng binary:

~~~text
┌──────────┬─────────────┬────────────────┬──────────────────────┐
│ version  │ IV length   │ IV             │ ciphertext + GCM tag │
│ 1 byte   │ 1 byte      │ 12 bytes       │ dài biến đổi         │
└──────────┴─────────────┴────────────────┴──────────────────────┘
              v1: IV 96-bit, authentication tag 128-bit
~~~

Không tự đoán IV bằng cách cắt một đoạn ciphertext không có metadata. **Version** cho biết thuật toán và cách đọc dữ liệu để phục vụ migration/key rotation trong tương lai. **IV được lưu công khai**, còn khóa không nằm trong blob. Giới hạn kích thước trước khi phân tích blob từ nguồn không đáng tin.

## 6. Ví dụ Kotlin: tạo khóa AES-256 trong Android Keystore

Bài minh họa trên thiết bị/emulator **API 23+**. Mỗi lần lưu một ghi chú, code sử dụng **khóa đã được tạo trước**; nó **không âm thầm tạo khóa mới trong hàm decrypt**. Trong ứng dụng thật, chỉ tạo vault key khi chắc chắn đây là một vault mới chưa có dữ liệu mã hóa hoặc khi quy trình key rotation/phục hồi đã được người dùng chấp thuận.

Tạo file `KeystoreNoteCrypto.kt`:

~~~kotlin
package com.example.securejournal

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.nio.ByteBuffer
import java.nio.charset.StandardCharsets
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

class MissingVaultKeyException : IllegalStateException(
    "Không tìm thấy khóa giải mã. Không được tự tạo khóa " +
        "mới để thay khóa của dữ liệu đã tồn tại."
)

class KeystoreNoteCrypto(
    private val alias: String = "secure_notes_aes_gcm_v1"
) {
    companion object {
        private const val KEY_PROVIDER = "AndroidKeyStore"
        private const val CIPHER_NAME = "AES/GCM/NoPadding"
        private const val VERSION = 1
        private const val IV_BYTES = 12
        private const val TAG_BITS = 128
        private const val TAG_BYTES = TAG_BITS / 8
    }

    private fun openKeystore(): KeyStore =
        KeyStore.getInstance(KEY_PROVIDER).apply {
            load(null)
        }

    /**
     * Chỉ gọi khi khởi tạo vault MỚI, đã xác minh không có
     * bản mã cũ cần giải mã. Không gọi khi dữ liệu bị lỗi.
     */
    @Synchronized
    fun createKeyForNewVault(): Boolean {
        if (openKeystore().containsAlias(alias)) return false

        val generator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES,
            KEY_PROVIDER
        )
        val specification = KeyGenParameterSpec.Builder(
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
            // Background sync dùng được key khi chính sách cho phép.
            .setUserAuthenticationRequired(false)
            .build()

        generator.init(specification)
        generator.generateKey()
        return true
    }

    private fun existingKey(): SecretKey {
        val key = openKeystore().getKey(alias, null)
        return key as? SecretKey
            ?: throw MissingVaultKeyException()
    }

    private fun associatedData(
        accountId: String,
        noteId: String
    ): ByteArray {
        require(accountId.isNotBlank() && noteId.isNotBlank())

        val purpose = "note-body:v1".toByteArray(
            StandardCharsets.UTF_8
        )
        val account = accountId.toByteArray(
            StandardCharsets.UTF_8
        )
        val note = noteId.toByteArray(
            StandardCharsets.UTF_8
        )

        return ByteBuffer.allocate(
            4 + purpose.size +
                4 + account.size +
                4 + note.size
        )
            .putInt(purpose.size).put(purpose)
            .putInt(account.size).put(account)
            .putInt(note.size).put(note)
            .array()
    }

    fun encrypt(
        accountId: String,
        noteId: String,
        plaintext: ByteArray
    ): ByteArray {
        val cipher = Cipher.getInstance(CIPHER_NAME)
        cipher.init(Cipher.ENCRYPT_MODE, existingKey())
        cipher.updateAAD(associatedData(accountId, noteId))

        // Provider tự tạo IV cho mỗi lần encrypt.
        val iv = cipher.iv
        check(iv.size == IV_BYTES) {
            "Định dạng ví dụ yêu cầu IV 96-bit."
        }
        val encryptedWithTag = cipher.doFinal(plaintext)

        return ByteBuffer.allocate(
            2 + IV_BYTES + encryptedWithTag.size
        )
            .put(VERSION.toByte())
            .put(IV_BYTES.toByte())
            .put(iv)
            .put(encryptedWithTag)
            .array()
    }

    fun decrypt(
        accountId: String,
        noteId: String,
        blob: ByteArray
    ): ByteArray {
        require(blob.size >= 2 + IV_BYTES + TAG_BYTES) {
            "Bản mã quá ngắn."
        }

        val input = ByteBuffer.wrap(blob)
        val version = input.get().toInt() and 0xFF
        require(version == VERSION) {
            "Định dạng mã hóa chưa được hỗ trợ."
        }

        val ivLength = input.get().toInt() and 0xFF
        require(ivLength == IV_BYTES) {
            "IV length không hợp lệ."
        }

        val iv = ByteArray(IV_BYTES)
        input.get(iv)
        val cipherWithTag = ByteArray(input.remaining())
        input.get(cipherWithTag)

        val cipher = Cipher.getInstance(CIPHER_NAME)
        cipher.init(
            Cipher.DECRYPT_MODE,
            existingKey(),
            GCMParameterSpec(TAG_BITS, iv)
        )
        cipher.updateAAD(associatedData(accountId, noteId))

        // Lỗi tag/key/AAD => không trả plaintext.
        return cipher.doFinal(cipherWithTag)
    }
}
~~~

**Quan trọng về initialization:** `createKeyForNewVault()` chỉ được gọi trong quy trình tạo dữ liệu mã hóa mới. Nếu database có ciphertext nhưng không tìm thấy khóa, **không gọi createKeyForNewVault rồi thử giải mã lần nữa**; khóa mới không thể giải mã ciphertext cũ. Báo lỗi khôi phục phù hợp, giữ dữ liệu để người dùng quyết định hoặc sử dụng cơ chế recovery đã thiết kế.

**Quan trọng về đồng thời:** `@Synchronized` chỉ bảo vệ cùng một instance trong một process. Nếu nhiều process cùng quản lý vault/key alias, cần ứng dụng có một coordinator/khóa thích hợp, không dựa vào annotation này như một transaction phân tán.

### 6.1. Một lần encrypt không được tái sử dụng Cipher đã hoàn tất

Mỗi `encrypt()` tạo một `Cipher` mới và để Keystore/provider sinh IV mới. **Không reuse `Cipher` và IV**, không lấy IV đầu tiên rồi gán lại cho các bản ghi. Kích thước AES-256 không bù đắp được việc sử dụng GCM nonce sai.

### 6.2. Lỗi khi giải mã không phải tín hiệu “dữ liệu trống”

Khi giải mã thất bại, có thể do:

- Khóa chưa tồn tại, đã bị xóa hoặc bị vô hiệu theo key policy.
- AAD đang dùng sai accountId/noteId.
- Bản mã bị sửa hoặc bị cắt giữa chừng.
- Định dạng version khác hoặc blob bị hỏng.
- Keystore/provider gặp lỗi tạm thời hoặc yêu cầu người dùng xác thực.

**Không bắt mọi Exception rồi trả chuỗi rỗng**, vì một ghi chú bị hỏng sẽ trông giống ghi chú trống và có nguy cơ bị ghi đè. Ứng dụng cần báo một trạng thái lỗi riêng; với bản mã nhạy cảm, không đưa nội dung lỗi chi tiết, khóa, IV hay ciphertext lên Logcat/analytics.

## 7. Tích hợp Room: mã hóa trước khi ghi, giải mã sau khi đọc

Trong trường hợp **mã hóa từng trường**, lớp Repository giữ ranh giới dữ liệu rõ ràng:

~~~text
Compose TextField
       │  draft plaintext trong RAM (chỉ khi người dùng được phép xem)
       ▼
ViewModel.onSave()
       │
       ▼
Repository
       ├── Chuyển String sang UTF-8
       ├── KeystoreNoteCrypto.encrypt(accountId, noteId, bytes)
       └── Room NoteDao.upsert(ciphertextBlob)
                        │
                        ▼
                    SQLite file
                   (chỉ blob mã hóa)

Room Flow đọc ciphertext
       │
       ▼
Repository.decrypt() kiểm tra key/AAD/tag
       │
       ▼
ViewModel phát nội dung đủ quyền cho Compose
~~~

**Điều kiện bắt buộc:** Không để một cột thứ hai như `bodyPlaintext`, FTS index chứa body thật, debug table, outbox snapshot plaintext hoặc log chứa toàn bộ ghi chú. Nếu không, mã hóa một trường đơn lẻ không ngăn dữ liệu xuất hiện ở chỗ khác.

### 7.1. Entity lưu BLOB, không lưu plaintext String

~~~kotlin
package com.example.securejournal

import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "secure_notes",
    primaryKeys = ["accountId", "noteId"]
)
data class SecureNoteEntity(
    val accountId: String,
    val noteId: String,
    // Blob gồm version, IV và ciphertext+tag.
    val encryptedBody: ByteArray,
    val updatedAtMillis: Long
)

@Dao
interface SecureNoteDao {
    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(note: SecureNoteEntity)

    @Query(
        "SELECT * FROM secure_notes " +
            "WHERE accountId = :accountId AND noteId = :noteId LIMIT 1"
    )
    suspend fun find(
        accountId: String,
        noteId: String
    ): SecureNoteEntity?

    @Query(
        "SELECT * FROM secure_notes WHERE accountId = :accountId " +
            "ORDER BY updatedAtMillis DESC"
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<SecureNoteEntity>>
}
~~~

**Tại sao `accountId + noteId` là khóa chính kết hợp?** Hai tài khoản trên cùng thiết bị có thể dùng noteId giống nhau; query phải luôn lọc đúng account. AAD cũng chứa accountId/noteId để xác thực ngữ cảnh của mỗi blob.

**Giới hạn bảo mật:** Trong schema này, **accountId, noteId, updatedAtMillis và số lượng ghi chú** vẫn có thể quan sát nếu file database bị lộ. Nếu chính những metadata đó là nhạy cảm, cần mã hóa/mô hình khác hoặc bảo vệ toàn DB, không chỉ body. Trường `title` bị lược khỏi schema để tránh vô tình giữ tiêu đề plaintext.

### 7.2. Repository dùng Dispatchers.IO

~~~kotlin
package com.example.securejournal

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.nio.charset.StandardCharsets

class SecureNoteRepository(
    private val dao: SecureNoteDao,
    private val crypto: KeystoreNoteCrypto
) {
    suspend fun save(
        accountId: String,
        noteId: String,
        body: String
    ) = withContext(Dispatchers.IO) {
        require(body.length <= 100_000) {
            "Nội dung vượt giới hạn của ví dụ."
        }

        val plaintext = body.toByteArray(
            StandardCharsets.UTF_8
        )
        try {
            val blob = crypto.encrypt(
                accountId = accountId,
                noteId = noteId,
                plaintext = plaintext
            )
            dao.upsert(
                SecureNoteEntity(
                    accountId = accountId,
                    noteId = noteId,
                    encryptedBody = blob,
                    updatedAtMillis = System.currentTimeMillis()
                )
            )
        } finally {
            // Chỉ dọn bản copy ByteArray thuộc ứng dụng.
            // Không thể xóa chắc chắn String/bitmap/cache đã tạo trước.
            plaintext.fill(0)
        }
    }

    suspend fun read(
        accountId: String,
        noteId: String
    ): String? = withContext(Dispatchers.IO) {
        val saved = dao.find(accountId, noteId)
            ?: return@withContext null
        val decrypted = crypto.decrypt(
            accountId = saved.accountId,
            noteId = saved.noteId,
            blob = saved.encryptedBody
        )
        try {
            String(decrypted, StandardCharsets.UTF_8)
        } finally {
            decrypted.fill(0)
        }
    }
}
~~~

**Cách dùng:** Trước khi lưu ghi chú đầu tiên của một vault mới, ứng dụng phải thực hiện **quy trình khởi tạo khóa** có kiểm soát bằng `createKeyForNewVault()`. Nếu vault đã có encryptedBody, chỉ được mở khóa hiện có hoặc chuyển qua quy trình recovery/rotation; không tạo một key tùy ý.

**Quan trọng về sự cố:** Nếu `crypto.encrypt()` thành công nhưng `dao.upsert()` lỗi, blob chỉ còn trong RAM và Room không ghi thành công; UI phải báo **“Không lưu được”**. Nếu `dao.upsert()` thành công, ứng dụng đã commit một ciphertext local, **chưa đồng nghĩa đã đồng bộ lên server**.

### 7.3. Vì sao không đặt giải mã trong chính Composable?

Một composable có thể recompose nhiều lần và không sở hữu vòng đời khóa/IO. Không gọi Keystore hoặc Room query đồng bộ trong thân `@Composable`; việc đó có thể chặn main thread, lặp phép toán và tăng nguy cơ lộ plaintext trong UI state.

Thiết kế thích hợp:

~~~text
Room Flow / Repository
       │
       ▼
ViewModel chuyển đổi dữ liệu, xử lý lỗi key và account
       │
       ▼
StateFlow<NoteUiState>
       │
       ▼
Compose hiển thị theo lifecycle
~~~

**Đừng đặt key alias hoặc raw key trong Compose state.** Một `SecretKey` từ Keystore nên được sử dụng ở tầng crypto/repository với vòng đời phù hợp; không cần truyền nó qua navigation, `SavedStateHandle` hay WorkManager inputData.

### 7.4. Truy vấn dữ liệu đã mã hóa có giới hạn

Nếu body đã được AES-GCM mã hóa với IV ngẫu nhiên, hai ghi chú có cùng body sẽ có ciphertext khác nhau. SQLite không thể thực hiện `WHERE encryptedBody LIKE '%Kotlin%'` như truy vấn văn bản.

**Những lựa chọn khả thi:**

1. **Chỉ mã hóa nội dung nhạy cảm**, còn metadata được phép lộ giữ plaintext cho filter/sort (phải đánh giá rủi ro).
2. **Đọc và giải mã tập dữ liệu giới hạn** rồi tìm kiếm trong RAM khi người dùng đã mở khóa (không phù hợp dataset lớn).
3. Dùng giải pháp **search/index được thiết kế riêng cho dữ liệu mã hóa** hoặc làm việc với backend có quyền phù hợp; đánh giá khả năng rò rỉ từ index.
4. Dùng **full database encryption** nếu cần bảo vệ cả index/schema/page và vẫn giữ các phép truy vấn SQLite trong lúc DB được mở; lưu ý dữ liệu khi database đang unlocked vẫn có thể xuất hiện ở RAM.

**Không dùng SHA-256 không có khóa của các từ khóa dễ đoán như một “chỉ mục an toàn”** rồi cho rằng nó không lộ thông tin. Giá trị có entropy thấp có thể bị đoán và thử dictionary. Cần thiết kế search theo mô hình đe dọa, không tự chế thuật toán.

## 8. File mã hóa: ghi nguyên tử và tránh tự tạo một format thiếu an toàn

Với file độc lập **nhỏ**, có thể dùng `KeystoreNoteCrypto` để tạo blob rồi ghi vào **filesDir**. Nếu tiến trình chết giữa lần ghi, file cũ không nên bị thay bởi bản mã dở dang.

### 8.1. Ghi bằng AtomicFile

~~~kotlin
package com.example.securejournal

import android.content.Context
import android.util.AtomicFile
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

suspend fun saveSmallEncryptedFile(
    context: Context,
    fileName: String,
    ciphertext: ByteArray
) = withContext(Dispatchers.IO) {
    // Ví dụ chỉ nhận tên file nội bộ do ứng dụng kiểm soát.
    require(fileName.matches(Regex("[a-zA-Z0-9_-]+[.]bin")))
    val target = File(context.filesDir, fileName)
    val atomic = AtomicFile(target)
    val output = atomic.startWrite()
    try {
        output.write(ciphertext)
        atomic.finishWrite(output)
    } catch (error: Exception) {
        atomic.failWrite(output)
        throw error
    }
}
~~~

**AtomicFile giúp giảm rủi ro file bị ghi nửa chừng**, nhưng không phải giao thức transaction giữa Room, file, backup và server. Nếu một nghiệp vụ cần đồng bộ cả Room row và tệp, cần thiết kế trạng thái/staging/commit và cơ chế dọn dẹp khi crash.

**Không gọi `File(uri.path)` với content URI của Storage Access Framework.** Đoạn này dành cho một tên file **nội bộ** do app tạo. Khi người dùng chọn tài liệu bằng SAF, thao tác qua ContentResolver/DocumentProvider và chính sách file xuất nhập riêng.

### 8.2. Tệp lớn: không dùng `readBytes()` cho toàn bộ video

Ví dụ ở mục 6 mã hóa một `ByteArray` và do đó không nên dùng nguyên xi cho video hoặc backup lớn. Với file lớn:

- Chọn một **thư viện authenticated streaming encryption** được bảo trì (ví dụ một triển khai Streaming AEAD đáng tin cậy) theo yêu cầu sản phẩm.
- Đọc/ghi trên Dispatchers.IO hoặc luồng nền thích hợp, đặt giới hạn kích thước, cancellation và cleanup file tạm.
- Gắn loại tài liệu, account và ID vào ngữ cảnh xác thực của định dạng.
- Không tự chia một GCM IV thành nhiều phần rồi tái dùng **cùng IV cho mỗi chunk**.
- Nếu mỗi chunk có key/nonce riêng, cần một thiết kế đã được thẩm định cho **thứ tự, độ dài, kết thúc stream và chống tráo chunk**; không tự phát minh cho production.

**Encryption ở file không tự giải quyết Android backup.** Nếu bản mã được sao lưu nhưng Keystore key không đi theo, file khôi phục có thể không đọc được. Đó là vấn đề lifecycle chứ không phải do AES-GCM giải mã sai.

## 9. WorkManager, Room outbox và khóa yêu cầu xác thực người dùng

Một ứng dụng sổ tay ngoại tuyến có thể lưu ghi chú trong Room và dùng WorkManager đọc outbox để đồng bộ khi có mạng:

~~~text
Người dùng nhấn Lưu
       │
       ▼
Repository tạo snapshot và mã hóa nội dung
       │
       ▼
Room transaction
   ├── note bản địa: encryptedBody
   └── outbox operation: encryptedPayload
       │
       ▼
COMMIT
       │
       ▼
WorkManager enqueue
       │
       ▼
Worker đọc đúng operation/account, giải mã theo chính sách
       │
       ▼
HTTPS API → server xác thực và nhận đồng bộ
~~~

**Bất biến giữ nguyên:** Ghi local và thao tác chờ gửi phải được commit trong cùng **Room transaction** trước khi enqueue; mã hóa không thay thế transactional outbox. Khi server đã ACK đúng operation, Repository mới đánh dấu/xóa lệnh theo transaction local.

### 9.1. Outbox plaintext là một đường rò rỉ phổ biến

Một sai lầm:

~~~text
notes.encryptedBody       = [encrypted blob]
note_outbox.payloadJson   = {"body":"Kế hoạch bí mật"}
~~~

Nội dung nhạy cảm vẫn còn nguyên trong file SQLite dưới dạng outbox. **Hãy bảo vệ toàn bộ đường đi**: nếu note và operation snapshot đều phải bí mật, outbox cũng phải lưu blob mã hóa, với **AAD có purpose riêng** (ví dụ `outbox:v1 + accountId + operationId`) để không thể tráo ciphertext giữa loại bản ghi.

**Không sử dụng AAD của note-body cho một đối tượng outbox khác chỉ vì cả hai có cùng body.** Mỗi loại dữ liệu nên có nhãn mục đích ổn định để ngăn nhầm ngữ cảnh. Khi op-A được gửi lại sau timeout, Worker đọc lại **snapshot đã lưu**, không tạo operationId mới hoặc đổi nội dung theo TextField.

### 9.2. Background sync có thể cần khóa không yêu cầu mở khóa tương tác

Nếu bạn tạo key với:

~~~text
setUserAuthenticationRequired(true)
authentication validity = mỗi lần sử dụng
~~~

thì một WorkManager đang chạy lúc người dùng không tương tác **không thể giả định sẽ giải mã được**. Tác vụ nền không nên lén gọi BiometricPrompt, tự vòng lặp chờ vân tay hoặc tắt chính sách auth để cho qua.

**Có hai mô hình khác nhau cần chọn rõ:**

| Chính sách sản phẩm | Cách tiếp cận | Đánh đổi |
| --- | --- | --- |
| Đồng bộ nền không cần mở ứng dụng | Dùng khóa mã hóa được phép sử dụng khi Worker chạy, kết hợp quyền, Android storage và secret lifecycle phù hợp. | Khi app/process được phép dùng khóa, nội dung có thể giải mã mà không cần prompt mỗi lượt. |
| Nội dung chỉ giải mã sau xác thực cục bộ mỗi lần | Dùng khóa yêu cầu user authentication và BiometricPrompt/CryptoObject theo flow. | Worker không thể bảo đảm đồng bộ plaintext trong lúc người dùng chưa mở khóa. |
| Máy chủ chỉ lưu ciphertext, end-to-end protection | Dùng giao thức đồng bộ bản mã cùng key-sharing/recovery giữa các thiết bị. | Phức tạp hơn nhiều: quản lý nhiều thiết bị, backup khóa, xung đột và metadata. |

**Không thể đồng thời cam kết “chỉ có người dùng đang xác thực sinh trắc học mới dùng được khóa” và “Worker luôn giải mã plaintext bất kỳ lúc nào khi máy khóa” nếu cùng một khóa có policy bắt buộc tương tác mỗi lần.** Cần chọn ưu tiên hoặc thiết kế tách khóa/luồng dữ liệu rõ ràng.

### 9.3. Account scope và đổi tài khoản

Một máy có thể có `acct-A` và `acct-B`. Khi Worker đọc operation của A:

1. Xác minh tài khoản thực sự sở hữu operation.
2. Chọn khóa/key alias và AAD đúng A; không dùng context B.
3. Không lấy token “đang đăng nhập” của B để gửi operation A.
4. Nếu phiên A không hợp lệ, giữ outbox theo chính sách và yêu cầu xác thực lại, không xóa dữ liệu chưa gửi.
5. Khi nhận ACK, kiểm tra đúng operationId/account trước khi cập nhật Room.

**Keystore là hàng rào bảo vệ khóa, không phải hệ thống phân quyền nhiều tài khoản.** Nếu cùng một alias AES được dùng cho nhiều tài khoản, AAD giúp phát hiện tráo bản ghi, nhưng app vẫn phải thực hiện account isolation ở repository/DAO và kiểm tra quyền server. Nếu chính sách yêu cầu tách khóa A/B, hãy quản lý alias/vòng đời của từng tài khoản có kiểm soát; logout A có thể không đồng nghĩa xóa ngay khóa và mọi ghi chú chưa đồng bộ của A.

## 10. Khóa yêu cầu BiometricPrompt: dùng đúng mục đích và thời điểm

Một số sản phẩm muốn người dùng xác thực sinh trắc học trước khi giải mã các ghi chú riêng tư, **ngay cả khi điện thoại đã được mở khóa trước đó**. Có thể tạo khóa Keystore yêu cầu xác thực người dùng và dùng `BiometricPrompt` với `CryptoObject` theo chính sách.

### 10.1. Chế độ mã hóa nền và chế độ mỗi lần giải mã cần xác thực

| Chính sách khóa | Ý nghĩa thực tế | Phù hợp với |
| --- | --- | --- |
| `setUserAuthenticationRequired(false)` | Cipher được phép sử dụng key không cần callback người dùng mỗi lần. | Ghi chú cần background sync hoặc dữ liệu ứng dụng được giải mã tự động theo policy. |
| `setUserAuthenticationRequired(true)` với khoảng thời gian hiệu lực | Cần user authentication gần đây theo loại/thời hạn đã cấu hình. | Tác vụ mà app chỉ muốn cho dùng khóa sau khi chủ thiết bị vừa xác thực. |
| `setUserAuthenticationRequired(true)` với yêu cầu mỗi lần sử dụng | Cần cho phép phép toán mật mã theo flow xác thực, thường dùng `BiometricPrompt.CryptoObject`. | Mở nội dung đặc biệt nhạy cảm trước một tương tác rõ ràng. |
| `setUnlockedDeviceRequired(true)` | Ràng buộc trạng thái **thiết bị đang được mở khóa** theo semantics và API level hỗ trợ. | Một chính sách khác, **không** tương đương yêu cầu xác thực sinh trắc học mỗi lần. |

Khi dùng `setUserAuthenticationParameters()` trên API 30+, code cần xác định **validity duration** và **loại authenticator** được phép; việc kết hợp `BIOMETRIC_STRONG` với `DEVICE_CREDENTIAL` phải khớp API/flow. Không dùng những option không được hỗ trợ trên thiết bị rồi silently bỏ qua.

### 10.2. Ví dụ chính sách dành cho key chỉ mở sau xác thực mạnh

Đoạn cấu hình minh họa **key khác** với khóa nền ở mục 6:

~~~kotlin
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties

// Chỉ dùng nhánh này sau khi đã kiểm tra API và chính sách.
require(Build.VERSION.SDK_INT >= Build.VERSION_CODES.R)

val spec = KeyGenParameterSpec.Builder(
    "sensitive_note_auth_key_v1",
    KeyProperties.PURPOSE_ENCRYPT or
        KeyProperties.PURPOSE_DECRYPT
)
    .setKeySize(256)
    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
    .setEncryptionPaddings(
        KeyProperties.ENCRYPTION_PADDING_NONE
    )
    .setUserAuthenticationRequired(true)
    .setUserAuthenticationParameters(
        0, // Một lần xác thực cho mỗi phép dùng khóa.
        KeyProperties.AUTH_BIOMETRIC_STRONG
    )
    .build()
~~~

**Đây mới là cấu hình KeyGenParameterSpec**, chưa phải một flow `BiometricPrompt` hoàn chỉnh. Để giải mã với per-use key, cần khởi tạo phép toán Cipher theo policy, truyền `CryptoObject(cipher)` vào `BiometricPrompt.authenticate()`, rồi dùng chính Cipher đã được xác thực khi callback thành công. App phải xử lý Cancel, key invalidation, app chuyển background và thay đổi lifecycle.

**Không đưa khóa auth-per-use này cho Worker chạy bất kỳ lúc nào.** Nếu thiết bị khóa và người dùng không tương tác, Worker có thể không sử dụng được key. Để vừa có sync nền vừa bảo vệ ghi chú riêng tư theo local gate, cần xác định **dữ liệu nào Worker thật sự cần đọc**, có được đồng bộ ciphertext hay không và các key policy phù hợp; không âm thầm bỏ `setUserAuthenticationRequired(true)` chỉ để bài test WorkManager PASS.

### 10.3. Key invalidation khi thay đổi sinh trắc học hoặc màn hình khóa

Với những key yêu cầu user authentication, việc tắt/đặt lại khóa màn hình hoặc thay đổi enrollment sinh trắc học có thể khiến khóa không còn sử dụng được, tùy API và cấu hình. Hệ thống có thể ném **KeyPermanentlyInvalidatedException**, `UserNotAuthenticatedException` hoặc ngoại lệ liên quan.

**Hai trường hợp khác nhau:**

- **Chưa xác thực đủ gần:** có thể cho người dùng thực hiện lại luồng BiometricPrompt/device credential đúng policy.
- **Khóa đã bị vô hiệu vĩnh viễn:** xác thực lại không phục hồi được key cũ; cần dùng cơ chế recovery khác nếu có hoặc chấp nhận mất khả năng đọc dữ liệu cũ.

Trên API hỗ trợ, `setInvalidatedByBiometricEnrollment()` điều khiển một phần hành vi khi người dùng thêm/xóa sinh trắc học; nới lỏng chính sách này là **một quyết định bảo mật**, không nên thay đổi chỉ vì test thay vân tay làm key không dùng được.

### 10.4. Local biometric thành công không phải xác thực server

BiometricPrompt có thể cho phép dùng key local, nhưng không xác minh quyền truy cập API của account. Nếu ứng dụng gọi server, backend vẫn phải kiểm tra phiên và authorization.

Nếu ứng dụng muốn **đăng nhập bằng passkey**, đó là luồng khác: Android Credential Manager/authenticator ký challenge và backend xác minh assertion. Không lấy callback của một BiometricPrompt tùy ý rồi coi là server login.

## 11. Vòng đời khóa: tạo, sử dụng, xoay và hủy

Một thiết kế mã hóa không hoàn chỉnh nếu chỉ viết `encrypt()` và `decrypt()`. Hãy định nghĩa vòng đời khóa tương ứng với vòng đời dữ liệu.

~~~text
Vault mới, chưa có bản mã
    │
    ▼
Tạo khóa alias v1 trong Keystore
    │
    ▼
Mã hóa dữ liệu với format v1 / AAD v1
    │
    ├── Bình thường: encrypt/decrypt và backup policy
    │
    ├── Cần xoay khóa:
    │       ├── Tạo khóa v2
    │       ├── Giải mã v1, mã hóa lại v2 có kiểm soát
    │       ├── Cập nhật version/alias metadata từng bản ghi
    │       └── Chỉ hủy v1 khi bảo đảm không còn cần nó
    │
    ├── Khóa bị mất / invalidated:
    │       └── Phục hồi theo policy, không tự tạo khóa thay thế
    │
    └── Người dùng yêu cầu xóa vault:
            └── Xóa dữ liệu, khóa và bản sao theo phạm vi đã công bố
~~~

### 11.1. Format version khác key version

Blob ví dụ có **version = 1** mô tả cấu trúc `version|IV|ciphertext/tag`. **Key version** là thứ khác: `secure_notes_aes_gcm_v1`, `secure_notes_aes_gcm_v2`, hoặc một key ID khác.

Trong sản phẩm hỗ trợ rotation, cần lưu metadata đủ để biết **bản ghi này dùng khóa nào và giải mã theo format nào**, ví dụ:

~~~text
accountId = acct-A
noteId = note-42
formatVersion = 1
keyVersion = 2
encryptedBody = [blob]
~~~

**Không đoán key version chỉ từ timestamp.** Nếu dữ liệu được restore, copy hoặc migrate nhiều lần, timestamp không thay thế metadata giải mã và kế hoạch giữ key cũ.

### 11.2. Quy trình xoay khóa an toàn

Một phương án migrate tăng dần:

1. Khóa tác vụ ghi hoặc thiết kế dual-key read/serialization rõ ràng cho cùng vault.
2. Tạo key v2 bằng chính sách đã duyệt; không xóa key v1.
3. Với mỗi bản ghi có `keyVersion = 1`, giải mã bằng v1 và AAD của bản ghi.
4. Mã hóa lại bằng v2 với **IV mới**; metadata format/keyVersion được cập nhật **trong cùng một transaction Room** của bản ghi.
5. Ghi checkpoint để sau process death có thể tiếp tục migration, không cố ghi nhớ tiến độ chỉ bằng biến RAM.
6. Kiểm tra dữ liệu và outbox/file phụ thuộc đã migrate, cũng như backup/recovery cũ theo chính sách.
7. Chỉ sau đó mới cân nhắc hủy key v1.

Nếu transaction lỗi giữa chừng, bản ghi phải còn ở **v1 hợp lệ hoặc v2 hợp lệ**, không giữ ciphertext v2 nhưng metadata vẫn bắt dùng khóa v1.

**Một cảnh báo quan trọng:** Xoay khóa sau nghi ngờ lộ khóa cũ không thể “thu hồi” những bản mã cũ mà kẻ tấn công đã sao chép trước đó. Rotation giúp giảm tác động tương lai, nhưng không xóa sự cố đã xảy ra.

### 11.3. Xóa khóa không giống xóa account hoặc file

Gọi `KeyStore.deleteEntry(alias)` có thể khiến dữ liệu mã hóa bằng key đó không còn đọc được từ app, nhưng:

- Một bản mã khác được mã hóa bằng key khác vẫn tồn tại.
- Dữ liệu plaintext từng được log/export/backup vẫn có thể tồn tại.
- File, SQLite journal, cloud backup hoặc bản sao trên server không tự bị xóa.
- App cần tuân thủ chính sách retention và yêu cầu xóa dữ liệu thực tế.

**Không dùng deleteEntry như nút logout mặc định** nếu outbox/ghi chú offline chưa đồng bộ vẫn cần phục hồi. Nếu sản phẩm cố ý triển khai “xóa khóa để xóa khả năng đọc” (cryptographic erasure), cần hiểu phạm vi và cảnh báo người dùng khi dữ liệu không thể khôi phục.

### 11.4. Phân loại lỗi và phương án phục hồi

| Lỗi | Ý nghĩa có thể | Hướng xử lý |
| --- | --- | --- |
| MissingVaultKeyException | Alias không có trên thiết bị/installation. | Không tự tạo khóa rồi ghi đè; kiểm tra restore, xóa app data hoặc quy trình chuyển thiết bị. |
| AEADBadTagException | Bản mã/key/AAD không khớp, có thể bị sửa. | Dừng giải mã, đánh dấu dữ liệu cần kiểm tra; không trả plaintext giả. |
| KeyPermanentlyInvalidatedException | Key yêu cầu auth đã bị vô hiệu theo policy. | Recovery theo thiết kế hoặc thông báo không thể đọc dữ liệu cũ. |
| UserNotAuthenticatedException | Chưa đủ xác thực gần đây hoặc per-use operation. | Chạy luồng xác thực hợp lệ; không bypass bằng key khác. |
| IOException/SQLiteException | Lỗi đọc/ghi dữ liệu, đầy bộ nhớ hoặc DB. | Bảo toàn ciphertext có thể; không coi lỗi lưu là thành công. |
| Không có StrongBox | Thiết bị không đáp ứng yêu cầu StrongBox. | Theo policy: từ chối hoặc fallback được giải thích, kiểm chứng mức bảo vệ thật. |

**Lỗi giải mã và lỗi quyền có thể cần hỗ trợ người dùng**, nhưng không nên đưa thông tin thô của key alias, ciphertext, account hoặc stack trace lên màn hình production.

## 12. Backup/restore: giữ ciphertext không có nghĩa còn khả năng giải mã

Khóa do Android Keystore tạo gắn với môi trường khóa/cài đặt trên thiết bị; không thể mặc định rằng một bản backup dữ liệu ứng dụng sẽ chứa hoặc chuyển được **secret key** sang thiết bị khác.

### 12.1. Kịch bản restore sang máy mới

~~~text
Điện thoại D1
    Room: encryptedBody = ciphertext C
    Keystore: key K1
          │
          │  Backup dữ liệu ứng dụng
          ▼
Thiết bị D2
    Room được restore: ciphertext C
    Keystore: không có K1
          │
          ▼
    Không thể decrypt C
          │
          ▼
    Tuyệt đối không:
      - tự sinh K2 rồi giả sử C được phục hồi
      - xóa C để app khởi động "cho sạch"
      - báo "ghi chú trống" và ghi đè C
~~~

**Đây là sự khác biệt giữa backup ciphertext và backup khả năng truy cập nội dung.** Nếu muốn chuyển ghi chú sang thiết bị mới, sản phẩm phải có **quy trình khôi phục hợp pháp và bảo mật**, ví dụ tải lại từ server sau đăng nhập nếu server có quyền giữ plaintext, hoặc cơ chế E2EE key recovery nếu sản phẩm có mã hóa đầu cuối.

### 12.2. Chọn chính sách backup trước khi triển khai

| Chiến lược | Lợi ích | Rủi ro và yêu cầu |
| --- | --- | --- |
| **Không backup vault device-bound** | Tránh ciphertext không giải mã được sau restore và giảm bản sao dữ liệu. | Dữ liệu chỉ có offline có thể mất nếu điện thoại hỏng; phải nói rõ với người dùng. |
| **Backup ciphertext, không có recovery key** | Có bản sao vật lý để phục vụ forensic/hỗ trợ đặc biệt. | Không đủ phục hồi trên thiết bị mới; có thể gây hiểu nhầm “đã backup an toàn”. |
| **Đồng bộ với backend sau xác thực** | Người dùng đăng nhập trên thiết bị mới và tải lại dữ liệu theo quyền. | Cần tin backend theo mô hình đã chọn, xử lý thao tác offline chưa gửi. |
| **E2EE + key recovery đa thiết bị** | Server không cần biết plaintext, có thể khôi phục có kiểm soát. | Thiết kế khó: mật khẩu khôi phục/thiết bị tin cậy/escrow, chống brute force, rotation và mất khóa. |

**Không hứa “đã sao lưu ghi chú an toàn” nếu backup chỉ có ciphertext mà khóa giải mã không đi theo hoặc không thể khôi phục qua một luồng đã kiểm thử.**

### 12.3. Android Auto Backup và device-to-device transfer

Ứng dụng cần kiểm tra cấu hình backup theo Android version và target SDK:

- Android 11/API 30 trở xuống thường dùng `android:fullBackupContent` trỏ đến XML backup rules.
- Với app target Android 12/API 31+ trên Android 12+, dùng `android:dataExtractionRules` để kiểm soát **cloud backup** và **device-transfer**.
- `android:allowBackup="false"` có thể không vô hiệu hóa mọi dạng chuyển dữ liệu từ thiết bị sang thiết bị trên mọi hệ điều hành/OEM; đừng chỉ dựa vào một cờ này nếu chính sách yêu cầu loại trừ cụ thể.
- `noBackupFilesDir` được thiết kế cho dữ liệu không đưa vào Auto Backup; không coi đó là vùng mã hóa hoặc cơ chế khôi phục.

Ví dụ khái niệm trong manifest:

~~~xml
<application
    android:allowBackup="true"
    android:fullBackupContent="@xml/backup_rules"
    android:dataExtractionRules="@xml/data_extraction_rules"
    ... />
~~~

Ví dụ **res/xml/data_extraction_rules.xml** cho sản phẩm quyết định **không transfer database chứa ciphertext gắn key thiết bị**:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>
        <exclude domain="database" path="." />
        <exclude domain="file" path="secure/" />
    </cloud-backup>
    <device-transfer>
        <exclude domain="database" path="." />
        <exclude domain="file" path="secure/" />
    </device-transfer>
</data-extraction-rules>
~~~

Ví dụ **res/xml/backup_rules.xml** cho hệ điều hành cũ hơn:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>
    <exclude domain="database" path="." />
    <exclude domain="file" path="secure/" />
</full-backup-content>
~~~

**Cảnh báo:** Hai file trên **loại toàn bộ database** khỏi backup, không chỉ bảng encryptedBody. Đây là **chính sách minh họa**, có thể quá rộng với sản phẩm của bạn. Trước khi dùng production, phải kiểm tra đúng đường dẫn thực của database, journal, file encrypted, DataStore, token store, các domain backup và những dữ liệu offline khác; thiết kế khôi phục riêng cho dữ liệu không được sao lưu.

**Không được sao chép XML vào dự án mà chưa đánh giá mất dữ liệu:** Nếu ứng dụng có ghi chú chưa đồng bộ chỉ tồn tại trong Room, loại cả DB khỏi backup khiến ghi chú đó không thể khôi phục khi thiết bị hỏng. Không backup có thể là lựa chọn bảo mật đúng cho một số vault, nhưng cần UX/consent và đồng bộ chính sách rõ.

### 12.4. Phân biệt cấp lại credential và cấp lại khóa dữ liệu

Người dùng đăng nhập lại tài khoản server **không mặc nhiên có lại key Keystore cũ**. Nếu server giữ bản ghi plaintext (theo kiến trúc không E2EE), app có thể tải và mã hóa lại dưới **khóa mới của thiết bị mới**. Nếu server chỉ lưu ciphertext được mã hóa với key không thể xuất từ D1, đăng nhập account không đủ để giải mã nó.

**Đừng trộn hai quy trình:** **account recovery** khôi phục quyền xác thực với backend; **data encryption key recovery** khôi phục khả năng giải mã dữ liệu. Chúng có thể liên quan, nhưng không đồng nghĩa.

## 13. ViewModel/Compose: bảo vệ nội dung mà vẫn mô tả lỗi chính xác

UI không nên hiển thị lỗi mật mã thô hoặc cập nhật màn hình bằng plaintext thuộc tài khoản khác.

### 13.1. Một mô hình UI state tách các trường hợp

~~~kotlin
package com.example.securejournal

sealed interface SecureNoteUiState {
    data object Loading : SecureNoteUiState
    data object Locked : SecureNoteUiState

    data class Ready(
        val accountId: String,
        val noteId: String,
        val body: String
    ) : SecureNoteUiState

    data object NotFound : SecureNoteUiState
    data object KeyUnavailable : SecureNoteUiState
    data object InvalidCiphertext : SecureNoteUiState
    data class Error(val message: String) : SecureNoteUiState
}
~~~

**Không gom `KeyUnavailable` hoặc `InvalidCiphertext` thành `Ready(body="")`**. Bản ghi bị hỏng/mất khóa khác với ghi chú thật sự rỗng. Nếu UI ghi lại string rỗng lên Room, nó có thể phá hủy bản mã duy nhất còn lại.

### 13.2. ViewModel điều phối việc đọc và scope tài khoản

~~~kotlin
package com.example.securejournal

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.security.GeneralSecurityException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

class SecureNoteViewModel(
    private val accountId: String,
    private val noteId: String,
    private val repository: SecureNoteRepository
) : ViewModel() {

    private val _state =
        MutableStateFlow<SecureNoteUiState>(SecureNoteUiState.Loading)
    val state: StateFlow<SecureNoteUiState> =
        _state.asStateFlow()

    fun loadNote() {
        _state.value = SecureNoteUiState.Loading
        viewModelScope.launch {
            try {
                val text = repository.read(accountId, noteId)
                _state.value = if (text == null) {
                    SecureNoteUiState.NotFound
                } else {
                    SecureNoteUiState.Ready(
                        accountId = accountId,
                        noteId = noteId,
                        body = text
                    )
                }
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (missing: MissingVaultKeyException) {
                _state.value = SecureNoteUiState.KeyUnavailable
            } catch (invalid: GeneralSecurityException) {
                _state.value = SecureNoteUiState.InvalidCiphertext
            } catch (other: Exception) {
                _state.value = SecureNoteUiState.Error(
                    "Không đọc được ghi chú. Hãy thử lại hoặc " +
                        "xem phương án khôi phục."
                )
            }
        }
    }
}
~~~

**Giới hạn ví dụ:** Nếu gọi `loadNote()` nhiều lần, một phép đọc cũ có thể trả về sau phép mới. Trong ứng dụng thật, dùng `collectLatest`, job cancellation hoặc request generation để không cho response thuộc note/account cũ ghi đè state mới. Nếu UI cần local gate, chỉ bắt đầu đọc/decrypt sau khi chính sách mở khóa đã được thỏa; code này minh họa tầng xử lý lỗi, không chứa BiometricPrompt.

### 13.3. Compose chỉ hiển thị state, không tự mở Keystore

~~~kotlin
package com.example.securejournal

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SecureNoteScreen(vm: SecureNoteViewModel) {
    val state by vm.state.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        when (val current = state) {
            SecureNoteUiState.Loading ->
                Text("Đang mở ghi chú...")

            SecureNoteUiState.Locked ->
                Text("Nội dung đang khóa.")

            is SecureNoteUiState.Ready ->
                Text(current.body)

            SecureNoteUiState.NotFound ->
                Text("Không tìm thấy ghi chú.")

            SecureNoteUiState.KeyUnavailable ->
                Text(
                    "Không tìm thấy khóa cho dữ liệu này. " +
                        "Cần khôi phục theo chính sách ứng dụng."
                )

            SecureNoteUiState.InvalidCiphertext ->
                Text("Không xác thực được nội dung mã hóa.")

            is SecureNoteUiState.Error ->
                Text(current.message)
        }

        Button(onClick = vm::loadNote) {
            Text("Thử đọc lại")
        }
    }
}
~~~

Trong Activity/navigation host cần tạo ViewModel bằng factory/DI, truyền đúng account/note và chỉ cho phép `Ready` hiển thị khi local auth policy chấp nhận. **Không đặt `loadNote()` vào thân composable** vì recomposition có thể lặp phép giải mã; chỉ gọi từ lifecycle event/state machine đã điều phối hoặc sự kiện người dùng.

### 13.4. Plaintext trên màn hình vẫn cần được bảo vệ

Ngay cả khi database chỉ chứa ciphertext, sau khi giải mã, `String` plaintext vẫn tồn tại trong RAM để Compose vẽ. Cần cân nhắc:

- Khóa hoặc che màn hình khi app rời foreground theo policy.
- Cẩn trọng với screenshot, screen recording, recent-apps thumbnail; `FLAG_SECURE` có thể giúp giới hạn một số đường ghi hình nhưng có đánh đổi UX/accessibility và không là bảo vệ tuyệt đối.
- Không đưa body vào navigation URL, analytics, clipboard hay exception message.
- Dọn trạng thái hiển thị khi chuyển account/đăng xuất hoặc khi chính sách khóa cục bộ yêu cầu.
- Không hứa có thể xóa mọi bản sao `String` trong JVM heap; việc `ByteArray.fill(0)` chỉ xóa những mảng mà ứng dụng đang kiểm soát.

**Mã hóa at-rest bảo vệ dữ liệu đã lưu, không ngăn app tự làm lộ plaintext khi hiển thị hoặc truyền sai nơi.**

## 14. Kiểm thử Android Keystore: round-trip, thay đổi bản mã và mất khóa

Kiểm thử mật mã không chỉ kiểm tra `encrypt()` có trả một ByteArray. Phải kiểm tra **giải mã đúng**, **ngữ cảnh sai bị từ chối**, **bản mã bị sửa bị từ chối**, **IV khác nhau** và **mất khóa không làm dữ liệu bị ghi đè**.

**Các test Keystore cần chạy trên thiết bị hoặc emulator**, vì `AndroidKeyStore` là provider của Android, không phải một implementation JCA mặc định trong JVM unit test thông thường. Sử dụng `androidTest` và dữ liệu giả.

### 14.1. Instrumented test cho ví dụ ở mục 6

~~~kotlin
package com.example.securejournal

import java.nio.charset.StandardCharsets
import java.security.GeneralSecurityException
import java.security.KeyStore
import java.util.UUID
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class KeystoreNoteCryptoTest {

    private fun newTestVault(): Pair<String, KeystoreNoteCrypto> {
        val alias = "secure_note_test_" + UUID.randomUUID()
        val crypto = KeystoreNoteCrypto(alias)
        assertTrue(crypto.createKeyForNewVault())
        return alias to crypto
    }

    private fun deleteTestKey(alias: String) {
        val store = KeyStore.getInstance("AndroidKeyStore")
        store.load(null)
        if (store.containsAlias(alias)) {
            store.deleteEntry(alias)
        }
    }

    @Test
    fun roundTripUsesDifferentIvForEachEncryption() {
        val (alias, crypto) = newTestVault()
        try {
            val data = "Ghi chú bí mật về Kotlin".toByteArray(
                StandardCharsets.UTF_8
            )

            val first = crypto.encrypt("acct-A", "note-42", data)
            val second = crypto.encrypt("acct-A", "note-42", data)

            assertFalse(first.contentEquals(second))
            assertFalse(
                first.copyOfRange(2, 14)
                    .contentEquals(second.copyOfRange(2, 14))
            )
            assertArrayEquals(
                data,
                crypto.decrypt("acct-A", "note-42", first)
            )
            assertArrayEquals(
                data,
                crypto.decrypt("acct-A", "note-42", second)
            )
        } finally {
            deleteTestKey(alias)
        }
    }

    @Test
    fun tamperingWithCiphertextOrContextFailsAuthentication() {
        val (alias, crypto) = newTestVault()
        try {
            val data = "Nội dung A".toByteArray(
                StandardCharsets.UTF_8
            )
            val encrypted = crypto.encrypt(
                "acct-A", "note-42", data
            )

            // Đổi một byte phần ciphertext/tag.
            val modified = encrypted.copyOf()
            modified[modified.lastIndex] =
                (modified.last().toInt() xor 1).toByte()

            var tamperRejected = false
            try {
                crypto.decrypt("acct-A", "note-42", modified)
            } catch (expected: GeneralSecurityException) {
                tamperRejected = true
            }
            assertTrue(tamperRejected)

            // Cùng ciphertext, nhưng AAD account hoặc note khác.
            var wrongAccountRejected = false
            try {
                crypto.decrypt("acct-B", "note-42", encrypted)
            } catch (expected: GeneralSecurityException) {
                wrongAccountRejected = true
            }
            assertTrue(wrongAccountRejected)

            var wrongNoteRejected = false
            try {
                crypto.decrypt("acct-A", "note-99", encrypted)
            } catch (expected: GeneralSecurityException) {
                wrongNoteRejected = true
            }
            assertTrue(wrongNoteRejected)
        } finally {
            deleteTestKey(alias)
        }
    }

    @Test
    fun deletingVaultKeyDoesNotCreateReplacementOnDecrypt() {
        val (alias, crypto) = newTestVault()
        try {
            val encrypted = crypto.encrypt(
                "acct-A",
                "note-42",
                "Bản sao duy nhất".toByteArray(
                    StandardCharsets.UTF_8
                )
            )
            // Chỉ xóa KEY TEST có alias ngẫu nhiên.
            deleteTestKey(alias)

            try {
                crypto.decrypt("acct-A", "note-42", encrypted)
                fail("Không được giải mã khi khóa đã mất.")
            } catch (expected: MissingVaultKeyException) {
                // Đúng: không tự sinh khóa mới để thay thế.
            }
        } finally {
            deleteTestKey(alias)
        }
    }
}
~~~

**Cảnh báo:** Test này cố ý xóa **khóa kiểm thử có alias ngẫu nhiên**, không được chạy phương thức `deleteEntry` lên khóa production. Lệnh xóa khóa dữ liệu thật có thể khiến ghi chú của người dùng không thể đọc lại.

### 14.2. Kết quả kỳ vọng

| Test | Điều kiện | Kết quả |
| --- | --- | --- |
| Round-trip | Cùng account/note/key, IV nguyên vẹn | Plaintext giải mã bằng plaintext gốc. |
| Mã hóa hai lần | Cùng plaintext và AAD, cùng key | IV mới; blob hai lần khác nhau. |
| Chỉnh 1 byte ciphertext/tag | Có sửa đổi không có khóa | Giải mã thất bại, không trả plaintext. |
| AAD sai account | Dùng acct-B cho blob acct-A | Giải mã thất bại. |
| AAD sai note | Dùng note-99 cho blob note-42 | Giải mã thất bại. |
| Key alias bị xóa | Blob còn nhưng Keystore thiếu key | MissingVaultKeyException, không tự tạo khóa mới. |

**Đây là kỳ vọng của mã mẫu**, không phải kết quả đo đã thực thi. Bài viết chỉ thực hiện bước soạn Markdown, không chạy Gradle, emulator hoặc test suite.

### 14.3. Những test khó hơn cần làm trong dự án thật

- **DB transaction và crash:** Lưu ciphertext cùng outbox trong một transaction; mô phỏng lỗi giữa hai write, xác minh cả hai rollback.
- **Backup/restore:** Tạo dữ liệu mã hóa trên D1, khôi phục lên D2 theo chính sách, xác minh ứng dụng không nói “không có ghi chú” chỉ vì thiếu khóa.
- **Key rotation:** Có 100 bản ghi dùng key v1, migrate từng phần sang v2, kill process giữa chừng rồi resume; mọi bản ghi phải vẫn giải mã bằng đúng keyVersion.
- **Sinh trắc học:** Test Cancel, thiết bị không có biometric mạnh, thay đổi enrollment, thiết bị khóa, lỗi `UserNotAuthenticatedException` và khả năng phục hồi.
- **StrongBox:** Trên thiết bị có và không hỗ trợ StrongBox, xác minh fallback hoặc từ chối theo đúng policy, không hardcode “hardware-backed = true”.
- **Đồng bộ ngoại tuyến:** WorkManager chạy sau logout, đổi account và khi màn hình khóa; không được bypass chính sách khóa hoặc gửi token của tài khoản khác.
- **Tệp lớn:** Đo bộ nhớ, thời gian, cancellation, mất điện khi đang ghi; bản mã không bị cắt thành dữ liệu trông hợp lệ.
- **Sai format/metadata:** Đổi byte version, cắt bớt IV/tag, dùng blob rỗng hoặc file có kích thước bất thường; UI báo lỗi có kiểm soát.
- **Tính riêng tư của log:** Chạy test với dữ liệu giả và tìm plaintext trong Logcat, báo cáo crash, notification và file debug/export.

### 14.4. Trường hợp không thể kiểm tra đầy đủ bằng một unit test

Một round-trip test với keystore không chứng minh khóa **hardware-backed**, không chứng minh app an toàn trước malware có đặc quyền cao, và không chứng minh các bản backup bên ngoài đã được xóa. Những yêu cầu này cần đánh giá hệ thống, attestation/hardware capability phù hợp, review kiến trúc và kiểm thử bảo mật theo mô hình đe dọa.

**Không suy luận an toàn toàn diện chỉ vì AES-GCM round-trip PASS.**

## 15. Ma trận kiểm thử trên thiết bị và tại tầng lưu trữ

| Ca | Đầu vào / thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| 01 | Vault mới, tạo key một lần | Keystore có alias phù hợp; không xuất raw key bytes. |
| 02 | Lưu một ghi chú UTF-8 | Room chứa encryptedBody, không có body plaintext trong cột khác. |
| 03 | Đọc đúng account và note | Giải mã đúng nội dung, UI hiển thị theo policy. |
| 04 | Mã hóa cùng body hai lần | IV khác; cả hai blob giải mã đúng. |
| 05 | Thay đổi byte cuối blob | AEAD từ chối, UI không tạo ghi chú rỗng thay thế. |
| 06 | Đổi accountId khi decrypt | AAD khác, từ chối giải mã. |
| 07 | Đổi noteId khi decrypt | AAD khác, từ chối giải mã. |
| 08 | Blob bị cắt còn 1 byte | Báo dữ liệu không hợp lệ, không crash/đọc tràn buffer. |
| 09 | Blob có version chưa biết | Từ chối và yêu cầu migration, không đoán thuật toán. |
| 10 | Key alias bị xóa trong test | Không tự sinh key mới khi decrypt. |
| 11 | App restart cùng thiết bị, key còn | Giải mã nội dung cũ được. |
| 12 | Restore ciphertext sang D2 thiếu key | Có trạng thái key unavailable/recovery, không xóa dữ liệu im lặng. |
| 13 | BiometricPrompt bị hủy | Không có phép decrypt trái policy. |
| 14 | Thay đổi biometric enrollment | Xử lý invalidated key nếu policy/key bị ảnh hưởng. |
| 15 | Worker chạy khi thiết bị khóa | Tuân theo chính sách key, không cố bypass user authentication. |
| 16 | A logout, B login | Room/Worker không lấy khóa, blob, token sai account. |
| 17 | Outbox chứa body plaintext | Đây là lỗi cần sửa, không coi bảo vệ notes là đủ. |
| 18 | Ghi file mã hóa và kill process giữa chừng | Atomic file giữ trạng thái có thể khôi phục theo policy. |
| 19 | Dữ liệu file quá lớn | Không dùng mã hóa ByteArray toàn bộ trong RAM. |
| 20 | Key rotation v1 → v2 rồi kill process | Có thể resume; không để metadata và ciphertext khác version. |
| 21 | Storage gần đầy khi ghi Room | Không báo đã lưu nếu DAO transaction không commit. |
| 22 | Cloud Backup và D2D transfer | Quy tắc backup áp dụng đúng; có đường phục hồi hoặc cảnh báo mất dữ liệu. |
| 23 | File SQLite WAL/backup/debug | Không còn bản copy plaintext ngoài chủ đích và quyền của policy. |
| 24 | StrongBox không hỗ trợ | Từ chối/fallback đúng, không nói sai khả năng phần cứng. |
| 25 | Backend session hết hạn nhưng local decrypt được | UI tách local access và remote authorization, không tự đồng bộ. |
| 26 | Hai thiết bị cùng một account | Không giả định Keystore key chuyển qua mạng; dùng recovery/sync hợp lệ. |

### 15.1. Cách dùng Database Inspector để kiểm tra mã hóa từng trường

Trong bản debug trên emulator phù hợp, mở Android Studio **App Inspection → Database Inspector**, chọn đúng process và database chứa bảng `secure_notes`. Chạy:

~~~sql
SELECT accountId, noteId, length(encryptedBody) AS blobBytes,
       hex(substr(encryptedBody, 1, 2)) AS headerHex
FROM secure_notes
WHERE accountId = 'acct-A'
ORDER BY noteId;
~~~

Với format v1, header kỳ vọng là **010C** (version 1, IV length 12 = 0x0C). Kết quả giúp xác nhận **blob format** và có dữ liệu được ghi, **không chứng minh mật mã an toàn**.

Để tìm lỗi schema vô tình giữ plaintext, kiểm tra thiết kế bảng/index/outbox và schema migration. **Không kết luận DB an toàn chỉ vì không nhìn thấy từ “Kotlin” trong một vài hàng**: nội dung có thể bị ghi vào WAL, log, backups, crash report hoặc cột khác.

**Cảnh báo:** Database Inspector có thể cho phép xem hoặc chỉnh sửa dữ liệu thật của bản debug. Chỉ dùng dữ liệu giả, không chụp/đăng ảnh có ciphertext hoặc metadata riêng tư mà không có quyền.

## 16. Những lỗi triển khai cần tránh

### Lỗi 1 — Nghĩ rằng Android Keystore tự mã hóa Room

Tạo được một alias AES không làm SQLite biến plaintext thành ciphertext. **Cách sửa:** chọn mã hóa từng trường ở Repository, mã hóa toàn DB qua giải pháp tương thích hoặc kết hợp theo mục tiêu thực; kiểm tra toàn bộ đường ghi dữ liệu.

### Lỗi 2 — Sử dụng AES/ECB hoặc “AES/GCM” với IV cố định

ECB làm lộ mẫu dữ liệu. GCM dùng lại IV với cùng key có thể phá hỏng cả bảo mật và toàn vẹn. **Cách sửa:** chọn AEAD phù hợp, để provider sinh IV mới khi encrypt, lưu IV kèm blob và kiểm thử không tái sử dụng.

### Lỗi 3 — Mã hóa nhưng không xác thực dữ liệu

Chỉ mã hóa một đoạn bytes bằng cơ chế không bảo đảm toàn vẹn rồi nhận mọi kết quả giải mã có thể khiến app dùng dữ liệu đã bị sửa. **Cách sửa:** dùng AEAD có tag, và chỉ trả plaintext khi `doFinal()` xác thực thành công.

### Lỗi 4 — Không gắn account/note vào AAD

Một blob có thể bị sao chép nhầm giữa hai bản ghi. **Cách sửa:** dùng AAD có nhãn mục đích, version, accountId và recordId được mã hóa không nhập nhằng; không thay thế account authorization.

### Lỗi 5 — Tạo khóa mới khi decrypt lỗi

Blob còn nhưng alias key mất. Code tự tạo key mới cùng alias rồi xem lỗi giải mã là “ghi chú hỏng” hoặc ghi đè bằng bản rỗng. **Cách sửa:** hàm decrypt chỉ lấy key đã tồn tại; mất key là một trạng thái phục hồi riêng.

### Lỗi 6 — Không có version trong blob

Sau nâng cấp thuật toán/format, app không biết blob nào dùng IV/tag/key version nào. **Cách sửa:** có định dạng version, thông tin khóa và kế hoạch migration.

### Lỗi 7 — Coi alias hay ciphertext là secret key

Tên alias không phải vật liệu khóa; ciphertext/IV cũng không phải password. **Cách sửa:** dùng Keystore `SecretKey` với `Cipher`; không lấy `getEncoded()` để xuất/lưu raw key.

### Lỗi 8 — Dùng một key cho cả offline WorkManager và “mỗi lần mở phải có vân tay”

Background Worker không thể tự yêu cầu một người dùng đang không tương tác thực hiện BiometricPrompt. **Cách sửa:** xác định rõ policy, tách dữ liệu/key nếu cần và tránh cam kết mâu thuẫn về đồng bộ nền.

### Lỗi 9 — Dùng cùng AAD cho mọi loại record

Ciphertext của note body bị dùng nhầm như outbox payload hoặc như một secret khác. **Cách sửa:** bổ sung **purpose/domain separation**, không chỉ accountId hoặc noteId.

### Lỗi 10 — Chỉ mã hóa notes nhưng outbox chứa plaintext

Tầng đồng bộ giữ bản sao body để retry; dữ liệu vẫn lộ ở `note_outbox.payload`. **Cách sửa:** rà soát toàn bộ snapshot/outbox/attachments/index/exports và mã hóa hoặc giảm dữ liệu cần lưu.

### Lỗi 11 — Mã hóa body nhưng title, FTS index hoặc WAL còn plaintext

Tìm kiếm theo nội dung, migration cũ hay log có thể giữ bản sao. **Cách sửa:** đánh giá **metadata leakage** và dữ liệu tồn dư; không nghĩ rằng `body` mã hóa là bảo vệ cả hệ thống.

### Lỗi 12 — Mã hóa tệp lớn bằng một `readBytes()`

Tệp hàng trăm MB có thể làm tăng RAM, gây lỗi bộ nhớ và chặn UI. **Cách sửa:** chọn authenticated streaming encryption được duy trì, xử lý chunk/nonce/tag theo giao thức đã thẩm định.

### Lỗi 13 — Coi DataStore thường là kho secret

Token đăng nhập nhạy cảm được lưu plaintext chỉ vì DataStore cho API bất đồng bộ. **Cách sửa:** phân biệt cấu hình không nhạy cảm với credential; dùng secret storage phù hợp Keystore/Android policy.

### Lỗi 14 — Bật StrongBox nhưng không kiểm tra thiết bị

Thiết bị không có StrongBox; app gặp lỗi khi tạo key hoặc âm thầm fallback rồi báo sai mức bảo vệ. **Cách sửa:** kiểm tra capability và thực hiện policy fail-closed hoặc fallback minh bạch.

### Lỗi 15 — Bắt mọi Exception và trả body rỗng

Key invalidated, sai AAD hoặc blob bị sửa bị biến thành một ghi chú trống; lần lưu sau ghi đè dữ liệu. **Cách sửa:** biểu diễn `KeyUnavailable`, `InvalidCiphertext`, `NotFound` và `Ready` khác nhau.

### Lỗi 16 — Backup ciphertext mà không có kế hoạch khôi phục khóa

Restore sang D2 đưa được DB nhưng không đưa được Keystore key D1. **Cách sửa:** có chính sách backup/restore và dữ liệu offline rõ ràng; test cả cloud backup lẫn device transfer.

### Lỗi 17 — Xóa alias khi logout dù còn thao tác offline

Outbox chưa đồng bộ và ciphertext mất khả năng giải mã. **Cách sửa:** làm rõ logout current session khác xóa vault; tách auth credential và data encryption key.

### Lỗi 18 — Đổi key alias nhưng không migrate dữ liệu

Sau update, app chỉ tìm v2 còn mọi blob dùng v1. **Cách sửa:** giữ key version, đọc hai version khi migration, cập nhật blob/metadata nguyên tử và hủy v1 sau khi hoàn tất.

### Lỗi 19 — Dùng cùng một alias của A cho B và coi như đã phân quyền

Ứng dụng có cùng key có thể giải mã dữ liệu khi AAD và metadata được biết; Keystore không quản lý quyền nghiệp vụ theo tài khoản. **Cách sửa:** kiểm tra account tại repository/DAO/server, tách khóa theo account nếu policy yêu cầu.

### Lỗi 20 — Cho rằng AES-GCM tự chống replay/rollback

Một bản mã cũ nhưng hợp lệ vẫn có thể vượt qua GCM với đúng key/AAD. **Cách sửa:** nếu cần freshness, liên kết version/sequence với trạng thái đáng tin cậy hoặc hệ thống đối soát, không chỉ tag mật mã.

### Lỗi 21 — Dùng `setUserAuthenticationRequired(true)` rồi ép Worker bỏ qua lỗi

Worker không thể giải mã khi chưa có user authentication, dev tạo một đường fallback plaintext để “chạy cho được”. **Cách sửa:** thiết kế lại policy/key split hoặc chỉ đồng bộ khi người dùng mở khóa hợp lệ; không tạo đường plaintext bí mật.

### Lỗi 22 — In thông tin nhạy cảm ra Logcat để debug

Thử nghiệm vô tình ghi `plaintext`, access token, ciphertext và metadata định danh vào log. **Cách sửa:** dùng dữ liệu giả, log mã lỗi/trạng thái chung, tắt logging nhạy cảm và đánh giá crash analytics.

### Lỗi 23 — Xóa DB toàn bộ để giải quyết lỗi migration

Với sổ tay offline, DB chứa bản duy nhất của ghi chú chưa sync. **Cách sửa:** viết migration có kiểm thử; không dùng destructive migration như cách “sửa” lỗi schema.

### Lỗi 24 — Nhầm mã hóa at-rest với E2EE

App giải mã ghi chú rồi gửi plaintext tới backend, nhưng tài liệu sản phẩm nói server không thể đọc. **Cách sửa:** định nghĩa rõ bên nào nắm khóa, dữ liệu nào được giải mã ở đâu và có cơ chế nhiều thiết bị/recovery hay không; chỉ gọi E2EE khi giao thức thực sự có thuộc tính đó.

## 17. Bài tập thực hành

### Bài 1 — Chọn cách bảo vệ cho từng loại dữ liệu

Ứng dụng có các dữ liệu:

1. Theme tối/sáng và cỡ chữ.
2. Refresh token để xin access token.
3. Ghi chú cá nhân cần xem offline và tìm theo ngày.
4. File PDF 250 MB mà người dùng đã nhập vào app.
5. Một khóa dùng cho ghi chú cần vân tay trước mỗi lần đọc.
6. Ghi chú phải chuyển được sang máy mới khi người dùng đăng nhập lại.

Với từng trường hợp, chọn **DataStore/Room/filesDir**, có cần mã hóa tầng ứng dụng hay không, key policy và phương án backup/restore. Không trả lời mọi trường hợp chỉ bằng “dùng AES-GCM”.

### Bài 2 — Nhìn vào format blob

Định dạng v1:

~~~text
[01] [0C] [12-byte IV] [ciphertext + 16-byte tag]
~~~

Hãy giải thích:

1. Byte `01` và `0C` có ý nghĩa gì?
2. IV có phải secret phải giấu không?
3. Dữ liệu có phần tag dài bao nhiêu byte?
4. Nếu một blob chỉ còn 10 bytes, hàm decrypt nên làm gì?
5. Nếu cần thêm một loại thuật toán ở phiên bản v2, app nên phân biệt ra sao?

### Bài 3 — IV không được lặp

Một lập trình viên viết:

~~~kotlin
val iv = ByteArray(12)
val params = GCMParameterSpec(128, iv)
cipher.init(Cipher.ENCRYPT_MODE, key, params)
~~~

Anh ấy gọi đoạn này cho mọi ghi chú. Tìm lỗi nghiêm trọng và viết cách khởi tạo Cipher phù hợp hơn với Android Keystore AES-GCM.

### Bài 4 — AAD theo tài khoản và ghi chú

Giả sử một blob được tạo cho:

~~~text
accountId = acct-A
noteId = note-42
body = "Bí mật của A"
~~~

Ứng dụng cố giải mã blob đó lần lượt với:

- acct-A / note-42
- acct-A / note-99
- acct-B / note-42

Nêu kỳ vọng cho từng lần và giải thích vì sao kết quả AAD **không thay thế việc kiểm tra quyền ở backend**.

### Bài 5 — Khóa bị mất sau restore

D1 có ciphertext C và Keystore key K1. Backup chuyển file database C sang D2 nhưng không mang K1 theo. Người dùng đăng nhập vào tài khoản server trên D2.

1. Có thể gọi `createKeyForNewVault()` rồi tự giải mã C bằng K2 không?
2. Nếu server có bản sao plaintext được phép cung cấp, quy trình phục hồi phù hợp là gì?
3. Nếu sản phẩm tuyên bố E2EE và server chỉ có ciphertext, cần có gì khác?
4. UI nên nói thế nào để không khiến người dùng tin rằng ghi chú đã bị xóa?

### Bài 6 — Xung đột giữa BiometricPrompt và WorkManager

Yêu cầu sản phẩm:

~~~text
Ghi chú chỉ được giải mã sau vân tay mạnh mỗi lần.
WorkManager phải giải mã và đồng bộ ghi chú ngay cả khi máy khóa.
~~~

Tại sao hai yêu cầu có thể mâu thuẫn nếu dùng cùng một per-use authenticated key? Nêu hai phương án kiến trúc và đánh đổi.

### Bài 7 — Room encrypt body nhưng outbox lưu plaintext

Một database có:

~~~text
secure_notes.encryptedBody = [AES-GCM blob]
note_outbox.payloadJson = {"body":"Nội dung cá nhân"}
~~~

Vì sao yêu cầu bảo vệ ở tầng lưu trữ chưa đạt? Hãy đề xuất thiết kế bản ghi outbox giữ snapshot không thay đổi cho retry nhưng giảm nguy cơ lộ body, kèm AAD phù hợp.

### Bài 8 — Tại sao không tìm kiếm LIKE trên ciphertext?

Hai bản ghi có nội dung giống nhau được mã hóa bằng cùng khóa nhưng IV khác. Hãy giải thích:

1. Vì sao blob khác nhau?
2. Query SQLite `LIKE '%Kotlin%'` trên ciphertext có ý nghĩa không?
3. Nếu cần lọc theo ngày mà ngày không phải dữ liệu bí mật, nên lưu thế nào?
4. Nếu ngay cả ngày/thời điểm tạo cũng nhạy cảm, phải xem xét điều gì?

### Bài 9 — Migration khóa v1 → v2

Vault có 300 ghi chú mã hóa bằng key v1. App nâng cấp và muốn đổi sang v2. Sau khi migrate 120 ghi chú, process chết.

Thiết kế cách ghi **keyVersion**, giữ key v1, tiếp tục migrate 180 ghi chú còn lại và xác minh trước khi hủy v1. Nếu metadata nói v2 nhưng blob vẫn dùng v1, lỗi nào sẽ xuất hiện?

### Bài 10 — Test bản mã bị chỉnh sửa

Viết pseudocode/đoạn JUnit sao cho:

1. Tạo key test.
2. Mã hóa plaintext bằng AES-GCM.
3. Đổi một byte trong ciphertext/tag.
4. Gọi decrypt.
5. Xác nhận decrypt báo lỗi thay vì trả nội dung rỗng hoặc rác.

Tại sao chỉ kiểm tra `ciphertext != plaintext` là chưa đủ để chứng minh xác thực toàn vẹn?

### Bài 11 — Thiết kế chính sách backup

Ứng dụng có ghi chú ngoại tuyến chưa đồng bộ và ciphertext chỉ đọc được với khóa Keystore của máy. Nhóm đề xuất loại database khỏi Auto Backup để tránh dữ liệu không giải mã được sau restore.

Đề xuất phương án UX và recovery. Nêu khác biệt giữa **cloud backup**, **device-to-device transfer**, **đồng bộ server** và **cơ chế phục hồi khóa dữ liệu**. Khi nào không backup có thể gây mất dữ liệu?

### Bài 12 — So sánh ba hệ thống lưu trữ

Sản phẩm phải lưu **1.000 ghi chú**, cho tìm kiếm theo title/body, hỗ trợ offline và bảo vệ data-at-rest. So sánh ba phương án:

1. Plain Room + FBE mặc định của Android.
2. Room mã hóa riêng từng body bằng Keystore AES-GCM.
3. Room chạy trên SQLite engine có hỗ trợ full-database encryption.

Nêu ưu điểm, nhược điểm về query, migration, key storage, WAL/backup và hiệu năng. Vì sao không có phương án đúng cho mọi mô hình đe dọa?

### Bài 13 — Đổi tài khoản trong lúc Worker đang chạy

Worker của acct-A đọc outbox, giải mã payload bằng một key được quản lý trong Keystore. Sau đó người dùng logout A, login B trước khi Worker gọi API.

Nêu các kiểm tra ở **lúc lấy dữ liệu, lúc chọn credential và lúc áp dụng ACK**. Chỉ có AAD chứa accountId đã đủ ngăn gửi dữ liệu A bằng token B chưa?

### Bài 14 — Thiết kế bộ kiểm thử hồi quy

Tạo ít nhất **10 ca test** bao gồm: vault mới, round-trip UTF-8, hai lần encrypt cùng nội dung, sai AAD, blob sửa, mất key, process death, backup sang thiết bị mới, auth-per-use key, WorkManager offline, account switching và rotation v1 → v2. Với mỗi ca, ghi đầu vào, kết quả kỳ vọng và công cụ kiểm tra (instrumented test, Database Inspector, emulator, staging server).

### Gợi ý tự đối chiếu

- **Bài 1:** Theme có thể ở DataStore không cần mã hóa riêng nếu không nhạy cảm. Refresh token cần kho bí mật được bảo vệ. Ghi chú ở Room, có thể mã hóa body hoặc cả DB tùy nguy cơ và yêu cầu query. PDF 250 MB dùng file riêng + authenticated streaming encryption, không đọc toàn bộ vào RAM. Key per-use cần policy xác thực tương thích BiometricPrompt. Dữ liệu nhiều thiết bị cần server sync và recovery/key-sharing có kiểm soát; Keystore key của một máy không tự chuyển sang máy khác.
- **Bài 2:** `01` = format v1, `0C` = IV 12 byte; IV được lưu công khai nhưng phải duy nhất cho cùng key. Tag 128 bit = 16 byte. Blob quá ngắn phải bị từ chối trước khi đọc IV/tag. App cần branch theo version và migration/format riêng khi thay đổi thuật toán.
- **Bài 3:** IV toàn số 0 bị dùng lặp với cùng AES-GCM key là lỗi nghiêm trọng. Để provider tạo IV mới bằng `Cipher.getInstance("AES/GCM/NoPadding")` rồi `cipher.init(Cipher.ENCRYPT_MODE, key)`; lấy `cipher.iv` và lưu nó cùng ciphertext/tag.
- **Bài 4:** Chỉ acct-A/note-42 với đúng key và bản mã nguyên vẹn giải mã được. Sai note hoặc account làm AAD khác, tag không khớp và bị từ chối. Backend vẫn phải xác minh session/quyền cho mỗi tài khoản/tài nguyên; AAD không thay authorization.
- **Bài 5:** K2 không thể giải mã C vốn được mã hóa dưới K1. Nếu server có bản sao đúng quyền, người dùng xác thực rồi tải lại và mã hóa bằng K2 trên D2. Nếu E2EE thì cần một giao thức khôi phục khóa/khôi phục dữ liệu được thiết kế trước. UI nên nói “Có dữ liệu mã hóa nhưng không có khóa đọc trên thiết bị này” và cung cấp đường khôi phục, không tự coi là mất note.
- **Bài 6:** Per-use authenticated key đòi xác thực người dùng trước mỗi thao tác, Worker nền không thể giả định có BiometricPrompt. Có thể chỉ sync sau khi người dùng mở khóa theo policy, hoặc thiết kế dữ liệu/key riêng để nền được phép đọc; một mô hình khác là sync ciphertext E2EE nhưng cần giao thức và quản lý khóa riêng.
- **Bài 7:** Outbox plaintext làm rò body dù bảng notes mã hóa. Giữ snapshot bất biến dưới dạng authenticated ciphertext, purpose/AAD riêng như `outbox:v1` + accountId + operationId, không thay operationId/payload khi retry. Room transaction phải commit note và operation cùng nhau.
- **Bài 8:** IV mới tạo ciphertext mới ngay cả khi plaintext giống nhau. `LIKE` trên ciphertext không tìm được nội dung. Ngày không nhạy cảm có thể là metadata plaintext được phép lọc; nếu ngày nhạy cảm, cần phương án mã hóa/index và phân tích rò rỉ từ metadata/khối lượng truy vấn.
- **Bài 9:** Mỗi record có keyVersion, read v1/v2 trong quá trình migrate, ghi blob mới và metadata v2 nguyên tử, có checkpoint để resume 180 record còn lại. Không xóa key v1 trước khi tất cả dữ liệu cần dùng đã được chuyển và kiểm tra backup. Metadata sai sẽ khiến dùng nhầm key/format và giải mã thất bại.
- **Bài 10:** Instrumented test dùng khóa có alias test, `encrypt`, copy blob rồi XOR một byte ciphertext/tag, gọi `decrypt` và assert có lỗi mật mã; dọn key test. `ciphertext != plaintext` chỉ cho thấy dữ liệu đã biến đổi, không chứng minh xác thực toàn vẹn.
- **Bài 11:** Không backup DB có thể làm mất bản duy nhất của outbox/note offline nếu thiết bị hỏng. Cần chính sách và UX rõ, có thể yêu cầu sync trước, export/recovery an toàn hoặc cảnh báo mất dữ liệu. Cloud backup và D2D transfer có rule khác tùy Android version; đồng bộ server và phục hồi khóa là những cơ chế khác nhau.
- **Bài 12:** Plain Room + FBE đơn giản, hỗ trợ query nhưng dữ liệu app đang chạy có thể lộ. Per-field AEAD bảo vệ body nhưng mất tìm kiếm SQL trực tiếp trên field và có rủi ro metadata/outbox. Full-DB encryption giữ query SQLite khi DB mở nhưng cần driver, passphrase, migration, backup, kiểm thử hiệu năng và quản lý khóa. Chọn theo nguy cơ thực tế.
- **Bài 13:** Worker cần accountId thuộc operation, lựa chọn key/AAD chính xác, phiên/token phù hợp A trước HTTP và kiểm tra scope của ACK khi ghi Room. AAD phát hiện tráo ciphertext sai account nhưng **không ngăn** một bug đưa plaintext của A vào request dùng token B; authorization và coordinator vẫn bắt buộc.
- **Bài 14:** Kết hợp instrumented Android Keystore test, Room transaction test, emulator backup/restore, thử biometric policy, mock API, WorkManager test và staging server. Không coi JUnit round-trip là bằng chứng StrongBox, E2EE hoặc khả năng phục hồi trên nhiều thiết bị.

## 18. Checklist trước khi dùng mã hóa trong sản phẩm

### Chọn đúng phương án

- [ ] Đã xác định loại dữ liệu nhạy cảm, bên tấn công và cách dữ liệu đi qua local/server/backup.
- [ ] Đã phân biệt FBE, mã hóa từng trường, full-DB encryption, TLS và E2EE.
- [ ] Đã đánh giá nhu cầu truy vấn/tìm kiếm trên các trường được mã hóa.
- [ ] Đã kiểm tra liệu token, outbox, index, file tạm, log và backup còn giữ plaintext không.
- [ ] Dữ liệu lớn dùng authenticated streaming encryption phù hợp, không dùng mã hóa toàn bộ bằng ByteArray không giới hạn.

### Thuật toán và định dạng

- [ ] Dùng thuật toán/mode AEAD được hỗ trợ; không dùng ECB hoặc giải pháp mã hóa tự chế.
- [ ] AES-GCM key và phép toán được giới hạn bởi KeyGenParameterSpec phù hợp.
- [ ] Mỗi lần encrypt có IV mới, không tái sử dụng IV với cùng key.
- [ ] Blob có format version, IV length, ciphertext/tag và metadata key version khi cần rotation.
- [ ] AAD có purpose/version/accountId/recordId theo định dạng không nhập nhằng.
- [ ] Khi sai key/AAD/tag/version, ứng dụng **từ chối**, không trả nội dung rỗng rồi ghi đè.
- [ ] Có chính sách chống replay/rollback khi yêu cầu freshness, không chỉ dựa trên GCM tag.

### Android Keystore và key lifecycle

- [ ] Không export/lưu raw AES key trong Room, DataStore, file, WorkManager inputData hoặc log.
- [ ] Chỉ tạo key mới khi vault thật sự mới hoặc theo quy trình rotation/recovery đã xác định.
- [ ] Không tự tạo key mới khi mở encrypted data cũ mà alias đã mất.
- [ ] Chính sách biometric/device credential phù hợp mục tiêu foreground/background.
- [ ] StrongBox là optional hay mandatory được quyết định rõ, có test trên thiết bị không hỗ trợ.
- [ ] Key invalidation, thay đổi enrollment, khóa thiết bị và chuyển máy đã có hướng phục hồi.
- [ ] Rotation cập nhật blob và keyVersion nguyên tử; chỉ xóa key cũ khi không còn cần.
- [ ] Logout không vô tình hủy khóa của ghi chú/outbox chưa đồng bộ.

### Room, WorkManager và UI

- [ ] Ghi chú và outbox được ghi trong cùng Room transaction trước khi enqueue.
- [ ] Worker chỉ dùng account scope và credential hợp lệ của operation đó.
- [ ] AAD của note và outbox dùng purpose khác nhau.
- [ ] Không đọc/giải mã trên main thread hoặc trong thân composable khi gây I/O lặp lại.
- [ ] ViewModel có trạng thái NotFound, KeyUnavailable, InvalidCiphertext, Locked khác nhau.
- [ ] Không để response cũ của A cập nhật màn hình của B sau account switching.
- [ ] Không hiển thị dữ liệu khi local gate/remote policy chưa cho phép.
- [ ] Khi màn hình giải mã plaintext, đã cân nhắc screenshot, analytics, recent tasks và lifecycle.

### Backup, test và vận hành

- [ ] Đã thiết kế backup/restore cho cả ciphertext và khả năng khôi phục khóa.
- [ ] Đã kiểm tra cloud backup, D2D transfer và XML backup rules theo API/target SDK.
- [ ] Nếu DB bị loại khỏi backup, đã đánh giá mất ghi chú ngoại tuyến chưa sync và có thông báo rõ.
- [ ] Có instrumented test round-trip, IV mới, tamper, wrong AAD, key missing, restore.
- [ ] Có test migration v1/v2 với process death và dữ liệu thật giả lập.
- [ ] Có phân loại lỗi bảo mật thay vì bắt mọi Exception rồi ghi đè.
- [ ] Có đánh giá hiệu năng, pin, dung lượng, latency KeyStore và tác vụ nền.
- [ ] Có quy trình theo dõi lỗi mà không log plaintext, token hoặc raw key.

## 19. Tài liệu tham khảo chính thức

- **Android Developers — Android Keystore system:** https://developer.android.com/privacy-and-security/keystore
- **Android Developers — KeyGenParameterSpec và ví dụ AES/GCM:** https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec
- **Android Developers — KeyGenParameterSpec.Builder:** https://developer.android.com/reference/android/security/keystore/KeyGenParameterSpec.Builder
- **Android Developers — Cryptography:** https://developer.android.com/privacy-and-security/cryptography
- **Android Developers — Biometric authentication:** https://developer.android.com/identity/sign-in/biometric-auth
- **Android Developers — Auto Backup / data extraction rules:** https://developer.android.com/identity/data/autobackup
- **AndroidX Security Crypto API reference:** https://developer.android.com/reference/androidx/security/crypto/package-summary
- **Android Developers — Room:** https://developer.android.com/training/data-storage/room
- **Android Developers — WorkManager:** https://developer.android.com/topic/libraries/architecture/workmanager

API mã hóa, StrongBox, KeyInfo và backup có thể khác theo Android version, provider và cấu hình thiết bị. Khi áp dụng, đối chiếu chính sách hỗ trợ của phiên bản thư viện/Android thực tế, kiểm thử trên thiết bị mục tiêu và không dùng kết quả một emulator để khẳng định mọi thiết bị đều có cùng mức hardware protection.

## 20. Ghi nhớ

**Chọn cách mã hóa bắt đầu từ dữ liệu và mô hình đe dọa.** Room/SQLite không được tự động mã hóa chỉ vì app tạo một khóa Android Keystore. Với dữ liệu cần bảo vệ, ứng dụng có thể chọn mã hóa từng trường, full-database encryption hoặc encrypted file/stream tùy mức độ nhạy cảm, truy vấn cần hỗ trợ và chi phí vận hành.

**Android Keystore bảo vệ việc quản lý và sử dụng khóa; AES-GCM bảo vệ bí mật và toàn vẹn của từng bản mã** khi được dùng đúng. Phải tạo IV mới cho mỗi lần encrypt với cùng key, lưu IV cùng ciphertext/tag, ràng buộc account/record qua AAD và có định dạng version để nâng cấp. Khi thiếu key, sai AAD hoặc tag lỗi, ứng dụng phải báo trạng thái có thể xử lý; **không tự sinh khóa mới rồi ghi đè dữ liệu cũ**.

Trong ứng dụng Kotlin và Jetpack Compose, đặt việc mã hóa/giải mã ở Repository, dùng ViewModel/Flow cho UI state và Room transaction cho dữ liệu cục bộ/outbox; WorkManager chỉ đồng bộ trong phạm vi phiên/tài khoản và key policy cho phép. Thiết kế backup, key rotation, biometric và phục hồi nhiều thiết bị ngay từ đầu, vì một blob đã mã hóa nhưng **không còn khóa giải mã** không phải một bản sao lưu hữu ích.

Sau cùng, **mã hóa at-rest không thay thế phân quyền server, TLS, quản lý token, bảo vệ plaintext trong RAM/log hay E2EE**. Kết hợp các tầng bảo vệ có thể kiểm chứng, chạy thử tình huống mất khóa và phục hồi dữ liệu trước khi đo hiệu năng hoặc phát hành sổ tay Android qua Google Play.
