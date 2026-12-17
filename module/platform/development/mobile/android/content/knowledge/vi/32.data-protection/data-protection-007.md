# Phân biệt khóa màn hình sinh trắc với quyền truy cập phía máy chủ

Một ứng dụng sổ tay Android có nút **“Mở bằng vân tay”**. Người dùng chạm cảm biến và nhìn thấy ghi chú của mình. Đó có phải là bằng chứng để server cho phép đọc, sửa hoặc xóa ghi chú trên tài khoản trực tuyến không? **Không.** Sinh trắc học trên thiết bị và xác thực/ủy quyền từ máy chủ là **hai ranh giới tin cậy khác nhau**.

Một `BiometricPrompt` thành công có thể giúp ứng dụng xác nhận một thao tác **cục bộ** và, nếu gắn với một khóa trong **Android Keystore**, cho phép sử dụng khóa mã hóa theo chính sách đã khai báo. Nó **không tự sinh access token**, **không cấp quyền với tài khoản**, **không chứng minh ghi chú thuộc người đang đăng nhập** và **không buộc máy chủ phải chấp nhận request**.

Bài thuộc chương **Bảo vệ dữ liệu** trong chương trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý màn hình bằng **ViewModel/StateFlow**, lưu dữ liệu bằng **Room**, đồng bộ ngoại tuyến và xử lý công việc nền bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bối cảnh xuyên suốt là ứng dụng sổ tay có khóa cục bộ, nhiều tài khoản A/B, ghi chú riêng tư và hàng đợi đồng bộ.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Phân biệt **mở khóa giao diện bằng sinh trắc**, **giải mã dữ liệu bằng khóa Keystore** và **xác thực/ủy quyền trên máy chủ**.
2. Giải thích rõ **đối tượng nào được xác minh** và **bên nào quyết định quyền** trong từng bước.
3. Hiểu sự khác nhau giữa lời nhắc `BiometricPrompt` không có `CryptoObject` và xác thực cho một phép toán mật mã dùng Android Keystore.
4. Chọn `BIOMETRIC_STRONG`, `BIOMETRIC_WEAK` hoặc `DEVICE_CREDENTIAL` theo yêu cầu sản phẩm và giới hạn API.
5. Tránh nhầm `isUnlocked = true` hoặc `BiometricPrompt.AuthenticationResult` là một credential có thể gửi lên server.
6. Giải thích vì sao **passkey/WebAuthn** có thể dùng sinh trắc để mở khóa private key, nhưng server xác minh **chữ ký với challenge**, không kiểm ảnh vân tay.
7. Thiết kế khóa màn hình cục bộ không tự thay quyền truy cập ghi chú của **tài khoản A/B**.
8. Phân biệt token truy cập, token làm mới, phiên hết hạn, logout, server revocation và kiểm tra permission.
9. Thiết kế Room/WorkManager sao cho lệnh chờ thuộc A **không được gửi bằng token B** dù màn hình đã mở khóa bằng sinh trắc.
10. Xây dựng luồng xử lý người dùng từ chối sinh trắc, thiết bị không hỗ trợ, khóa bị vô hiệu, mất mạng và đổi máy.
11. Kiểm thử hành vi khóa màn hình, ranh giới mã hóa cục bộ, API authorization và kịch bản đa tài khoản.
12. Trình bày rõ với người dùng sinh trắc giúp **mở trên thiết bị** chứ không bảo đảm mọi quyền trên máy chủ.

## 2. Hai câu hỏi hoàn toàn khác nhau

| Câu hỏi | Cơ chế thường dùng | Ai kiểm tra? | Kết quả hợp lệ |
| --- | --- | --- | --- |
| **“Có cho người đang cầm máy mở màn hình ghi chú này không?”** | `BiometricPrompt`, credential thiết bị; tùy thiết kế có Keystore | Android + ứng dụng | Cho tiếp tục thao tác UI cục bộ theo chính sách |
| **“Có cho request này đọc/sửa note của account A không?”** | Token/phiên, server authentication và authorization | Máy chủ ứng dụng | Cho/từ chối thao tác tài nguyên |
| **“Có thể giải mã file ghi chú local không?”** | Khóa Android Keystore với chính sách dùng khóa | Android Keystore/crypto + ứng dụng | Phép giải mã thành công hoặc lỗi |
| **“Người dùng có thể đăng nhập không cần mật khẩu bằng passkey không?”** | WebAuthn/FIDO2 với challenge và chữ ký | Authenticator + server xác minh | Server xác minh assertion và tạo phiên theo chính sách |

### Mấu chốt

Một lần quét vân tay thành công chỉ giải đáp câu hỏi thứ nhất, và đôi khi hỗ trợ câu thứ ba hoặc thứ tư **khi có giao thức phù hợp**. Nó **không tự trả lời** câu hỏi thứ hai.

### Ví dụ ngắn

Người dùng mở ứng dụng bằng vân tay nhưng access token đã hết hạn.

- UI có thể **mở dữ liệu local đã được phép** nếu chính sách/offline encryption cho phép.
- API `GET /notes` vẫn có thể trả **401** vì phiên không còn hợp lệ.
- Nếu tài khoản bị thu hồi quyền, API có thể trả **403** dù UI local đã được mở.
- Không được gửi giá trị `biometricSucceeded=true` như bằng chứng để server bỏ qua 401/403.

## 3. Tình huống thực tế: tài khoản A, tài khoản B và màn hình khóa

Giả sử một thiết bị Android được dùng lần lượt bởi hai tài khoản:

```text
09:00  A đăng nhập và mở note n-42.
09:05  A sửa ghi chú ngoại tuyến; Room lưu command chờ sync của A.
09:10  A đăng xuất.
09:11  B đăng nhập trên cùng thiết bị.
09:12  B dùng vân tay mở màn hình ghi chú của ứng dụng.
09:13  WorkManager chạy và thấy command A còn chờ.
```

Nếu hệ thống nhầm lẫn:

```text
biometricSuccess == true
  ⇒ currentTokenB được phép gửi mọi command trong Room
```

thì một command A có thể bị gửi bằng credential B, rò rỉ payload hoặc gán nhầm quyền.

### Chính sách đúng

- **Biometric unlock** chỉ kiểm soát màn hình/dữ liệu local theo thiết kế.
- **Room** luôn lưu chủ sở hữu note/command.
- **Credential provider** chỉ trả credential được phép cho đúng account của command.
- **Server** kiểm tra principal, tenant/account và permission trên từng request.
- Nếu Worker cần token A nhưng chỉ có token B: **không gửi request**; giữ command A và chờ xác thực lại A.

Vân tay trên cùng một điện thoại không làm A và B trở thành một tài khoản.

## 4. Mô hình ranh giới tin cậy

```mermaid
flowchart TB
    U["Người dùng thao tác trên thiết bị"] --> P["Android BiometricPrompt"]
    P --> G{"Local gate / key authorization"}
    G -->|Được phép| UI["Compose UI"]
    UI --> VM["ViewModel / Repository"]
    VM --> DB["Room note và outbox đã scope account"]
    DB --> W["WorkManager đồng bộ"]
    W --> CP["Credential provider theo accountId"]
    CP --> REQ["HTTPS API request + credential"]
    REQ --> SRV["Server xác thực phiên và kiểm quyền"]
    SRV -->|Được phép| R["Read/Write đúng tài nguyên"]
    SRV -->|Không được phép| DENY["401 / 403 / lỗi nghiệp vụ"]
    P -. "Không phải access token" .-> SRV
```

Đường nét đứt nhắc một điều: **BiometricPrompt không phải một API xác thực tài khoản phía server**. Nếu ứng dụng dùng passkey, phải có **luồng challenge–signature–verification riêng**, được trình bày ở phần sau.

### Đối tượng tin cậy ở từng tầng

| Tầng | Điều có thể tin | Điều không thể tự suy ra |
| --- | --- | --- |
| Android BiometricPrompt | Nền tảng báo phương thức xác thực đã được chấp nhận theo cấu hình | Người đó sở hữu account A trên server |
| Android Keystore | Phép toán dùng khóa đã được áp điều kiện của khóa theo nền tảng | Token server còn hiệu lực, note có quyền sửa |
| Room local | Dữ liệu app ghi/đọc được theo schema và sandbox | Account ID trong DB là chứng minh ủy quyền server |
| WorkManager | Công việc được lập lịch theo constraint/trạng thái nền | Request có credential đúng hoặc đã ACK |
| Máy chủ | Token/challenge được xác minh, permission đối với tài nguyên | Một màn hình app đang mở khóa sinh trắc |
| Passkey/WebAuthn | Chữ ký của credential đã đăng ký với challenge hợp lệ | Tự động có quyền với mọi account/tài nguyên |

## 5. Đặt câu hỏi trước khi tích hợp sinh trắc

Khi có yêu cầu sản phẩm “Khóa ứng dụng bằng vân tay”, cần xác định rõ:

1. **Khóa gì?** Toàn bộ app, một ghi chú nhạy cảm, màn cài đặt hay thao tác chuyển tiền/xóa?
2. **Bảo vệ trước ai?** Người cầm máy đã mở khóa hệ điều hành, người mượn máy, ứng dụng khác, người có bản sao file?
3. **Cho phép cách thay thế nào?** Mật mã thiết bị, đăng nhập lại, recovery key?
4. **Dữ liệu có được mã hóa thực sự không?** Hay chỉ ẩn UI phía trên Room plaintext?
5. **Hết thời gian mở khóa thế nào?** Mỗi lần vào app, mỗi lần vào note hay sau một khoảng không hoạt động?
6. **Có nhiều account không?** Mở khóa local có liên quan tới account đang active hay không?
7. **Khi offline?** Có được mở bản ghi đã có trên máy hay phải cần xác minh server?
8. **Khi đổi thiết bị / thay vân tay?** Có cách khôi phục khóa bí mật hoặc chỉ tải lại từ server không?
9. **Khi app ở background?** Worker có cần chạy hay bị chặn bởi credential?
10. **Dữ liệu nhạy cảm nằm ở đâu?** Room, file, DataStore, backup, clipboard, log, thông báo?

Một thiết kế chỉ thêm một dialog vân tay nhưng **không trả lời được các câu trên** chưa phải chính sách bảo vệ dữ liệu hoàn chỉnh.

## 6. Ba mức sử dụng sinh trắc phổ biến

| Mức | Cách làm | Bảo vệ được gì? | Giới hạn |
| --- | --- | --- | --- |
| **Khóa UI thuần** | Hiển thị `BiometricPrompt`; sau success, đổi state cho xem màn | Điều khiển một số luồng giao diện trong app bình thường | Không tự mã hóa DB; không phải server auth; phụ thuộc code UI |
| **Cổng mở khóa dựa trên Keystore** | Prompt gắn `CryptoObject` cho key có yêu cầu xác thực | Cho phép phép toán giải mã/ký khi điều kiện key thỏa | Key có thể bị vô hiệu hoặc không di chuyển được; vẫn cần kiểm account |
| **Đăng nhập bằng passkey** | Authenticator tạo chữ ký trên challenge, thường cho người dùng xác minh cục bộ | Server có thể xác minh sở hữu credential và cấp phiên | Phải triển khai server challenge verification; không phải gửi `biometricSuccess` |

### Không gọi cả ba là “biometric login” rồi coi như tương đương

Nếu UI chỉ bật `isUnlocked = true` thì nói rõ là **mở khóa cục bộ**. Nếu server chấp nhận WebAuthn, nói **đăng nhập bằng passkey**. Nếu ứng dụng yêu cầu một khóa Keystore để giải mã dữ liệu local, nói **mở khóa dữ liệu mã hóa**.

## 7. AndroidX BiometricPrompt làm gì?

`BiometricPrompt` là API AndroidX phối hợp với thành phần xác thực của hệ điều hành để hiển thị một màn hình xác thực chuẩn và nhận callback. Người dùng có thể được yêu cầu dùng vân tay/khuôn mặt hoặc credential thiết bị theo cấu hình và khả năng nền tảng.

Các thành phần:

- `BiometricManager`: kiểm tra khả năng xác thực với các **authenticator types** yêu cầu.
- `BiometricPrompt.PromptInfo`: mô tả tiêu đề, nội dung và phương thức được phép.
- `BiometricPrompt.AuthenticationCallback`: nhận thành công, lỗi hoặc một lần thử không nhận dạng được.
- `BiometricPrompt.CryptoObject`: khi có, gắn phép toán mật mã phù hợp với xác thực.
- `Android Keystore`: quản lý khóa có thể được đặt điều kiện xác thực người dùng.

**Không được nhận ảnh vân tay hoặc mẫu khuôn mặt từ BiometricPrompt.** Ứng dụng nhận kết quả xác thực theo API, không có quyền truy cập trực tiếp vào template sinh trắc của hệ điều hành.

### Quy tắc phiên bản

Các khả năng và tổ hợp authenticator được hỗ trợ **phụ thuộc API level, phiên bản AndroidX Biometric và thiết bị**. Cần kiểm tra giới hạn thực tế của phiên bản thư viện đã dùng, nhất là khi kết hợp `BIOMETRIC_STRONG` với `DEVICE_CREDENTIAL` và `CryptoObject` trên thiết bị Android cũ.

## 8. BIOMETRIC_STRONG, BIOMETRIC_WEAK và DEVICE_CREDENTIAL

| Phương thức | Dùng khi nào | Lưu ý |
| --- | --- | --- |
| `BIOMETRIC_STRONG` | Khi ràng buộc với khóa yêu cầu xác thực mạnh, hoặc policy bảo vệ cao | Thích hợp cho luồng crypto-per-use, tùy API thiết bị |
| `BIOMETRIC_WEAK` | Khi chỉ cần một cổng UI có độ bảo đảm phù hợp mức rủi ro | Không mặc định đủ cho mọi phép toán Keystore |
| `DEVICE_CREDENTIAL` | Khi cho phép PIN/pattern/password thiết bị thay thế | Cần quy tắc fallback và tương thích API rõ |
| `BIOMETRIC_STRONG or DEVICE_CREDENTIAL` | Khi UX yêu cầu hai đường xác thực | Kiểm tra tổ hợp có được hỗ trợ ở API thư viện/OS cụ thể |

**Không tự khẳng định mọi vân tay, khuôn mặt hoặc thiết bị đều đạt `BIOMETRIC_STRONG`.** Lớp bảo đảm do nền tảng và khả năng của thiết bị xác định.

### Quy tắc UI khi có fallback

Nếu `PromptInfo` cho phép `DEVICE_CREDENTIAL`, không đồng thời cấu hình negative button như một nút `setNegativeButtonText(...)` theo cách trái yêu cầu API. Thử nghiệm trên các API mục tiêu và dùng cấu hình được thư viện hỗ trợ.

Một luồng biometric-only có thể có nút “Hủy”, nhưng **không nên biến nút hủy thành “mặc định cho xem dữ liệu”**.

## 9. Kiểm tra có thể xác thực trước khi hiện prompt

Ví dụ cho khóa UI yêu cầu sinh trắc mạnh:

```kotlin
import android.content.Context
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators

sealed interface LocalAuthAvailability {
    data object Available : LocalAuthAvailability
    data object NeedEnrollment : LocalAuthAvailability
    data object NotAvailable : LocalAuthAvailability
    data object TemporaryUnavailable : LocalAuthAvailability
}

fun checkStrongBiometric(
    context: Context
): LocalAuthAvailability {
    val result = BiometricManager
        .from(context)
        .canAuthenticate(Authenticators.BIOMETRIC_STRONG)

    return when (result) {
        BiometricManager.BIOMETRIC_SUCCESS ->
            LocalAuthAvailability.Available

        BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED ->
            LocalAuthAvailability.NeedEnrollment

        BiometricManager.BIOMETRIC_ERROR_HW_UNAVAILABLE ->
            LocalAuthAvailability.TemporaryUnavailable

        else -> LocalAuthAvailability.NotAvailable
    }
}
```

Mã chỉ minh họa cách phân loại. Có nhiều mã kết quả khác tùy nền tảng, vì vậy app sản xuất cần xem tài liệu API tương ứng, cung cấp phương án hợp lệ (đăng nhập server, credential thiết bị, recovery) và không tạo một đường bypass không xác thực.

### Đừng kiểm tra khả năng rồi coi như đã xác thực

`canAuthenticate(...) == BIOMETRIC_SUCCESS` chỉ cho biết **khả năng xác thực có sẵn**. Nó **không** có nghĩa người dùng vừa chứng minh sự hiện diện hoặc có quyền xem note.

## 10. Ví dụ Prompt mở khóa giao diện, không có CryptoObject

Ví dụ dưới dùng `FragmentActivity` và `androidx.biometric.BiometricPrompt`. Nó chỉ kích hoạt **cổng UI cục bộ**, không mở khóa một secret mật mã và không đăng nhập máy chủ.

```kotlin
import androidx.biometric.BiometricManager.Authenticators
import androidx.biometric.BiometricPrompt
import androidx.fragment.app.FragmentActivity
import androidx.core.content.ContextCompat

fun showUiUnlockPrompt(
    activity: FragmentActivity,
    onSuccess: () -> Unit,
    onError: (Int) -> Unit
) {
    val executor =
        ContextCompat.getMainExecutor(activity)

    val prompt = BiometricPrompt(
        activity,
        executor,
        object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(
                result: BiometricPrompt.AuthenticationResult
            ) {
                super.onAuthenticationSucceeded(result)
                onSuccess()
            }

            override fun onAuthenticationError(
                errorCode: Int,
                errString: CharSequence
            ) {
                super.onAuthenticationError(
                    errorCode, errString
                )
                onError(errorCode)
            }

            override fun onAuthenticationFailed() {
                super.onAuthenticationFailed()
                // Một lần thử không khớp; prompt có thể tiếp tục.
            }
        }
    )

    val info = BiometricPrompt.PromptInfo.Builder()
        .setTitle("Mở khóa sổ tay trên thiết bị")
        .setSubtitle("Xác minh để xem màn hình ghi chú")
        .setAllowedAuthenticators(
            Authenticators.BIOMETRIC_STRONG
        )
        .setNegativeButtonText("Hủy")
        .build()

    prompt.authenticate(info)
}
```

### Điều đoạn code đã làm

- Sử dụng giao diện xác thực của Android.
- Chỉ gọi `onSuccess()` khi callback xác thực thành công.
- Phân biệt một lần thử thất bại (`onAuthenticationFailed`) với lỗi kết thúc (`onAuthenticationError`).
- Không thu thập hoặc gửi vân tay.
- Không gửi HTTP request hoặc nhận credential server.

### Điều đoạn code chưa làm

- **Chưa mã hóa Room**, chưa kiểm tra quyền note, chưa bảo đảm dữ liệu không thể đọc bằng đường UI khác.
- Không tự xử lý key invalidation, credential fallback hoặc lifecycle của một app hoàn chỉnh.
- Không có bằng chứng cho server rằng tài khoản A hợp lệ.
- Không bảo vệ khỏi app bị can thiệp hoặc thiết bị có quyền cao trong threat model khác.

**Nếu yêu cầu là bảo vệ dữ liệu local bằng mật mã**, cần kết hợp Keystore/CryptoObject và thiết kế storage thích hợp, không chỉ ẩn `TextField` sau một boolean.

## 11. Khóa màn hình UI không đồng nghĩa mã hóa Room

Giả sử Room có:

```text
notes.db:
  (accountId=A, noteId=n-42, body="Nội dung riêng tư")
```

UI ban đầu hiển thị:

```kotlin
if (uiState.isUnlocked) {
    NotesScreen()
} else {
    LockedScreen()
}
```

Nếu `notes.db` vẫn chứa plaintext trong storage nội bộ, **khóa UI** không tự mã hóa nó. Room được Android sandbox bảo vệ với các ranh giới quyền hệ điều hành phù hợp, nhưng mức bảo vệ đó khác với yêu cầu **dữ liệu phải được mã hóa bằng một khóa cần xác thực để sử dụng**.

### Phải tách hai mục tiêu

1. **Ngăn người dùng vô tình xem nội dung khi mượn máy:** cổng UI + lifecycle/session policy có thể có ích.
2. **Bảo vệ dữ liệu khi bản sao storage bị đọc hoặc khi app bị truy cập ngoài luồng:** cần mô hình mã hóa/key management và threat model phù hợp.

Không tuyên bố “đã bật vân tay nên toàn bộ dữ liệu trên đĩa được mã hóa” nếu chỉ đang khóa giao diện.

## 12. Khi nào dùng Android Keystore?

Android Keystore cung cấp khả năng sinh/lưu khóa theo chính sách, có thể cấu hình điều kiện xác thực người dùng trước khi dùng khóa cho phép toán mật mã. Một số thiết bị có hỗ trợ phần cứng bảo vệ khóa, nhưng **không giả định mọi khóa đều có cùng mức bảo đảm phần cứng**.

Ứng dụng có thể dùng khóa cho:

- Giải mã một secret cục bộ đã mã hóa.
- Cho phép một phép toán ký hoặc giải mã nhạy cảm sau khi người dùng xác thực.
- Bảo vệ một khóa dữ liệu khác theo kiến trúc envelope encryption.
- Gating một thao tác cụ thể với yêu cầu mạnh hơn một cổng UI đơn thuần.

### KeyStore không phải “kho token phía server”

Một khóa AES local trong Keystore không phải access token. Sau khi dùng khóa thành công, server vẫn cần credential/authorization hoặc một giao thức proof được server hỗ trợ.

### Không xuất được khóa đồng nghĩa sao lưu phải thiết kế riêng

Khóa trong Keystore thường được thiết kế **không thể xuất raw key material**. Nếu chỉ backup ciphertext rồi khôi phục sang thiết bị mới, có thể thiếu khóa cần thiết để giải mã. Giải pháp là phương án sync/recovery key được thiết kế, không phải sao chép file ciphertext và kỳ vọng khóa theo sang máy mới.

## 13. Khóa Keystore yêu cầu xác thực cho từng lần sử dụng

Ví dụ dưới minh họa API **Android 11 (API 30) trở lên**, dùng `BIOMETRIC_STRONG` để mở phép toán key **mỗi lần sử dụng**. Tương thích thiết bị/API thấp hơn phải triển khai đường khác và test riêng.

```kotlin
import android.os.Build
import androidx.annotation.RequiresApi
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey

private const val KEY_ALIAS = "notes-local-key-v1"

@RequiresApi(Build.VERSION_CODES.R)
fun generateAuthBoundAesKey(): SecretKey {
    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES,
        "AndroidKeyStore"
    )

    val spec = KeyGenParameterSpec.Builder(
        KEY_ALIAS,
        KeyProperties.PURPOSE_ENCRYPT or
            KeyProperties.PURPOSE_DECRYPT
    )
        .setBlockModes(
            KeyProperties.BLOCK_MODE_GCM
        )
        .setEncryptionPaddings(
            KeyProperties.ENCRYPTION_PADDING_NONE
        )
        .setUserAuthenticationRequired(true)
        .setUserAuthenticationParameters(
            0,
            KeyProperties.AUTH_BIOMETRIC_STRONG
        )
        .setInvalidatedByBiometricEnrollment(true)
        .build()

    generator.init(spec)
    return generator.generateKey()
}

fun findKey(alias: String): SecretKey? {
    val keyStore = KeyStore.getInstance(
        "AndroidKeyStore"
    )
    keyStore.load(null)
    return keyStore.getKey(
        alias, null
    ) as? SecretKey
}
```

### Giải thích cấu hình

- `KEY_ALGORITHM_AES` + `BLOCK_MODE_GCM` dùng AES-GCM, một chế độ mã hóa có xác thực.
- `setUserAuthenticationRequired(true)` yêu cầu xác thực cho việc dùng khóa.
- `setUserAuthenticationParameters(0, AUTH_BIOMETRIC_STRONG)` thể hiện chế độ **xác thực cho mỗi lần sử dụng khóa** theo API 30+.
- `setInvalidatedByBiometricEnrollment(true)` chỉ định hành vi invalidation liên quan thay đổi đăng ký sinh trắc trong phạm vi nền tảng hỗ trợ.
- `KEY_ALIAS` là tên tham chiếu local, **không phải** bí mật và không phải account ID.

### Những điều không được suy ra

- Sinh khóa thành công không nghĩa một note đã được mã hóa.
- Một khóa Keystore có alias không có nghĩa luôn sử dụng được: có thể bị invalidated, thiếu phương thức xác thực hợp lệ hoặc thay đổi trạng thái thiết bị.
- Không thể lấy một key mới với cùng alias rồi giải mã ciphertext cũ.
- Việc yêu cầu biometrics mạnh không đồng nghĩa server biết ai đang truy cập.

### Một key cho toàn bộ app hay tách theo account?

Nếu ứng dụng đa tài khoản cần mã hóa khác nhau, nên cân nhắc **phân vùng khóa/khóa dữ liệu theo account và chính sách logout**. Chỉ dùng một key app-wide khiến mở khóa local của người có thể dùng thiết bị không tự phân biệt quyền nội dung của A/B. Dù có nhiều key, **server vẫn phải kiểm authorization**.

## 14. Gắn một phép giải mã với BiometricPrompt.CryptoObject

Giả sử ứng dụng có một **ciphertext local đã mã hóa đúng** bằng AES-GCM và biết IV cùng key alias tương ứng. Để giải mã theo khóa per-use, chuẩn bị `Cipher` rồi truyền qua `CryptoObject`.

### Dữ liệu lưu trữ

```kotlin
data class EncryptedLocalSecret(
    val iv: ByteArray,
    val ciphertextAndTag: ByteArray
)
```

IV, ciphertext và authentication tag cần được lưu đúng định dạng có version. **Không dùng IV cố định hoặc tái sử dụng nonce với cùng AES-GCM key**.

### Chuẩn bị cipher giải mã

```kotlin
import javax.crypto.Cipher
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

fun prepareDecryptCipher(
    key: SecretKey,
    iv: ByteArray
): Cipher {
    require(iv.size == 12) {
        "Ví dụ yêu cầu IV 96-bit cho AES-GCM"
    }

    return Cipher.getInstance(
        "AES/GCM/NoPadding"
    ).apply {
        init(
            Cipher.DECRYPT_MODE,
            key,
            GCMParameterSpec(128, iv)
        )
    }
}
```

Đây chỉ là bước chuẩn bị `Cipher`. Vì khóa yêu cầu **xác thực cho mỗi lần sử dụng**, phép giải mã phải thực hiện sau khi xác thực thành công với đúng `CryptoObject` đã chuẩn bị.

### Callback khi prompt thành công

```kotlin
import androidx.biometric.BiometricManager.Authenticators
import androidx.biometric.BiometricPrompt
import androidx.fragment.app.FragmentActivity
import androidx.core.content.ContextCompat
import javax.crypto.AEADBadTagException

fun decryptViaBiometric(
    activity: FragmentActivity,
    key: SecretKey,
    encrypted: EncryptedLocalSecret,
    onDecrypted: (ByteArray) -> Unit,
    onFailure: (String) -> Unit
) {
    val cipher = prepareDecryptCipher(
        key,
        encrypted.iv
    )

    val prompt = BiometricPrompt(
        activity,
        ContextCompat.getMainExecutor(activity),
        object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(
                result: BiometricPrompt.AuthenticationResult
            ) {
                val authorizedCipher =
                    result.cryptoObject?.cipher

                if (authorizedCipher == null) {
                    onFailure("Không nhận được phép toán giải mã.")
                    return
                }

                try {
                    val plaintext =
                        authorizedCipher.doFinal(
                            encrypted.ciphertextAndTag
                        )
                    onDecrypted(plaintext)
                } catch (error: AEADBadTagException) {
                    onFailure("Dữ liệu mã hóa không hợp lệ.")
                } catch (error: Exception) {
                    onFailure("Không thể mở dữ liệu mã hóa.")
                }
            }

            override fun onAuthenticationError(
                errorCode: Int,
                errString: CharSequence
            ) {
                onFailure("Không thể hoàn tất xác thực.")
            }
        }
    )

    val promptInfo =
        BiometricPrompt.PromptInfo.Builder()
            .setTitle("Mở dữ liệu ghi chú")
            .setAllowedAuthenticators(
                Authenticators.BIOMETRIC_STRONG
            )
            .setNegativeButtonText("Hủy")
            .build()

    prompt.authenticate(
        promptInfo,
        BiometricPrompt.CryptoObject(cipher)
    )
}
```

### Phạm vi của ví dụ

- Dùng `BIOMETRIC_STRONG` với `CryptoObject` cho một khóa cấu hình tương thích theo API đã nêu.
- Không gọi `doFinal` trước callback thành công.
- Mã ví dụ xử lý payload nhỏ và tối giản phần lifecycle; một app thật cần tránh làm xử lý lớn trên main thread, giới hạn vòng đời plaintext trong RAM và xóa tham chiếu khi không còn dùng.
- Mã hóa ban đầu cũng phải theo thiết kế tương ứng: lấy IV ngẫu nhiên đúng cách, thực hiện phép mã hóa đã được ủy quyền, giữ tag và định dạng dữ liệu.
- `onFailure` không tự xóa ciphertext/khóa. Lỗi có thể do thiếu xác thực, invalidation, dữ liệu hỏng hoặc thay đổi thiết bị.

**Điều quan trọng:** phép giải mã thành công chỉ cho phép **đọc secret local đã mã hóa** theo thiết kế. Nó vẫn không đưa ra access token của A hoặc sự chấp thuận của server cho note A.

## 15. Lưu plaintext sau mở khóa bao lâu?

Một anti-pattern thường gặp:

```kotlin
// Không dùng như chính sách bảo vệ lâu dài.
object GlobalSecretCache {
    var decryptedNotes: List<String> = emptyList()
}
```

Sau khi người dùng mở khóa, app giữ toàn bộ plaintext trong singleton RAM và nhiều màn hình/Worker có thể truy cập, kể cả khi session/Activity đã đổi.

### Hướng thiết kế

- Giới hạn scope của plaintext theo **màn hình và tài khoản đã được xác minh**.
- Không lưu plaintext bí mật vào `SavedStateHandle`, Navigation arguments, `Bundle` hoặc WorkManager `Data`.
- Nếu UX cần giữ trạng thái mở khóa một khoảng, định nghĩa thời gian/điều kiện **re-lock** rõ ràng, không chỉ một boolean sống vô hạn.
- Khi logout/đổi account, vô hiệu hóa màn hình cũ và xóa những tham chiếu plaintext còn được giữ theo chính sách.
- Tránh đưa plaintext vào logs, crash reports, clipboard hoặc notification không được phép.
- Nếu Room chứa plaintext trong file DB, việc xóa RAM không thay thế bảo vệ storage.

### Một boolean có thể dùng khi nào?

`isUiUnlocked` có thể là **trạng thái trình bày** để ẩn/hiện giao diện trong một phiên. Nó không nên là **định danh tài khoản**, token hoặc bằng chứng mật mã. Nếu dữ liệu cần bảo vệ mạnh, phải xác minh **nguồn dữ liệu được giải mã đúng key và account**.

## 16. Khi người dùng thay vân tay, khóa điện thoại hoặc đổi máy

Hãy chuẩn bị cho:

- Người dùng đăng ký thêm/xóa biometric.
- Thiết bị không còn đáp ứng lớp mạnh yêu cầu.
- Người dùng đổi PIN/pattern/password thiết bị.
- Khóa Keystore bị invalidated theo policy.
- App bị gỡ, cài lại hoặc chuyển thiết bị.
- Ciphertext còn nhưng key không còn.

### Quy tắc ứng xử

1. Phân biệt lỗi **không có key**, **key invalidated**, **không được xác thực** và **ciphertext/tag không hợp lệ**.
2. Không tự tạo một key mới rồi xóa ciphertext cũ trong `catch(Exception)`.
3. Nếu dữ liệu có server copy, yêu cầu **đăng nhập/xác thực lại** và tải về theo quyền.
4. Nếu dữ liệu chỉ có local encrypted copy, cần **recovery key/export được thiết kế riêng**; không hứa luôn phục hồi.
5. Không biến “vân tay mới trên máy” thành chứng cứ được phép mở **account server cũ**.
6. Báo rõ trạng thái cho người dùng và chỉ dọn dữ liệu theo chính sách đã thống nhất.

### Ví dụ lỗi không được làm

```kotlin
fun decryptOrEraseBad(
    encryptedFile: java.io.File
): ByteArray =
    try {
        decryptLocalFile(encryptedFile)
    } catch (error: Exception) {
        encryptedFile.delete()
        byteArrayOf()
    }
```

`decryptLocalFile` là hàm minh họa, không phải API có sẵn. Đoạn này **nguy hiểm** vì một lỗi tạm thời cũng có thể phá bản sao cuối cùng.

## 17. DEVICE_CREDENTIAL là mật mã khóa thiết bị, không phải mật khẩu server

`DEVICE_CREDENTIAL` đại diện cho PIN, pattern hoặc password **mở thiết bị** theo mô hình Android. Nó **không đồng nghĩa** mật khẩu đăng nhập tài khoản của ứng dụng.

Ví dụ:

- Người dùng biết PIN điện thoại; có thể unlock thiết bị theo cấu hình.
- Người dùng **không** biết mật khẩu tài khoản A hoặc token A đã bị thu hồi.
- Server vẫn phải yêu cầu credential hợp lệ cho A.

### Fallback đúng là gì?

Nếu app cho phép **mật mã thiết bị thay sinh trắc** để mở cổng local, cần cấu hình authenticator phù hợp và kiểm tra tương thích API. Nếu app yêu cầu **đăng nhập server**, fallback là **phương thức đăng nhập server được hỗ trợ** (passkey, OAuth/OIDC, password, MFA...), không chỉ PIN máy.

### Lưu ý với CryptoObject

Không giả định `DEVICE_CREDENTIAL` có thể kết hợp với **mọi** luồng `CryptoObject`/khóa xác thực mỗi lần dùng trên **mọi** API level. Chọn policy, khóa và đường prompt tương thích; test trên các dải Android mà ứng dụng thực sự hỗ trợ.

## 18. Sinh trắc không trả template và không gửi dấu vân tay lên backend

Một hiểu lầm thường thấy:

> “Người dùng quét vân tay. Ứng dụng gửi kết quả xác thực sinh trắc tới backend để server tin rằng đó chính là account A.”

Chỉ một cờ local như:

```json
{"accountId":"acct-A","biometricVerified":true}
```

**không đủ an toàn**. Server không có cách đáng tin để kết luận cờ đó đến từ lần xác thực Android hợp lệ hoặc được gắn với A và challenge server hiện tại; client có thể bị sửa hoặc gọi API trực tiếp mà không hiển thị prompt.

### Server cần bằng chứng thuộc giao thức server hiểu

Một số lựa chọn:

- Access token hợp lệ được máy chủ/identity provider chấp nhận.
- Session cookie với chính sách CSRF/bảo mật phù hợp.
- WebAuthn/passkey assertion trả lời **challenge mới** của server.
- Bước xác thực tăng cường (step-up) theo chính sách và giao thức được server kiểm tra.

**Không gửi ảnh vân tay, template sinh trắc hoặc chuỗi “biometricSuccess” làm bí mật đăng nhập.** BiometricPrompt tiêu chuẩn không cấp những dữ liệu ấy cho ứng dụng.

## 19. Xác thực khác ủy quyền ở server

Hai câu hỏi mà backend phải xử lý riêng:

- **Authentication:** Request đến từ principal nào, với credential hợp lệ không?
- **Authorization:** Principal đó có được thao tác **tài nguyên cụ thể** trong **account/tenant cụ thể** không?

### Ví dụ

Server có:

```text
principal.userId = user-7

acct-A:
  membership = viewer

acct-B:
  membership = editor
```

Request:

```http
PUT /accounts/acct-A/notes/n-42
Authorization: Bearer ACCESS_TOKEN_VALID
Content-Type: application/json

{"title":"Ghi chú mới"}
```

Token có thể hợp lệ (**authentication PASS**) nhưng principal chỉ có quyền `viewer` ở A (**authorization FAIL**). Server phải trả lỗi quyền phù hợp, ví dụ 403. Người dùng vừa xác thực vân tay trên thiết bị **không làm quyền viewer thành editor**.

### Bảng kết quả

| Token / phiên | Quyền tài nguyên | Kết quả |
| --- | --- | --- |
| Không hợp lệ/hết hạn | Bất kỳ | 401 hoặc luồng xác thực phù hợp API |
| Hợp lệ | Không có quyền đọc/sửa note | 403 hoặc phản hồi phù hợp chính sách không tiết lộ tài nguyên |
| Hợp lệ | Có quyền đọc nhưng không sửa | GET được phép, PUT bị từ chối |
| Hợp lệ | Có quyền thao tác | Server tiếp tục kiểm validation/version/idempotency |
| Hợp lệ nhưng phiên bị revoke | Không còn chấp nhận theo chính sách | Từ chối, cần auth lại |

Các status và cách không tiết lộ resource tùy hợp đồng API. **Đừng diễn giải 401/403 là “vân tay thất bại”.**

## 20. Access token, refresh token và thời hạn phiên

| Thành phần | Vai trò | Có thể do BiometricPrompt tự cấp? |
| --- | --- | --- |
| **Access token** | Chứng minh quyền truy cập API theo thời hạn/scope | **Không** |
| **Refresh token** | Xin access token mới theo chính sách auth | **Không** |
| **Local Keystore key** | Cho phép phép toán mật mã local | **Có thể yêu cầu xác thực cục bộ**, không phải token |
| **BiometricPrompt success** | Kết quả xác thực trên thiết bị | Không phải bearer credential backend |
| **Passkey private key** | Ký challenge được server gửi theo giao thức | Có thể được mở quyền dùng bằng biometric/PIN |
| **Server session** | Trạng thái authenticated do backend/IdP duy trì | Cần giao thức xác thực hợp lệ |

### Ví dụ khi access token đã hết hạn

Người dùng dùng vân tay mở khóa sổ tay local. API trả 401 khi đồng bộ.

**Hành vi đúng:**

1. Không coi biometric success là lý do bỏ qua 401.
2. Nếu có refresh token hợp lệ, thực hiện refresh theo chính sách **đúng account**.
3. Nếu refresh thất bại, yêu cầu đăng nhập lại.
4. Giữ ghi chú/outbox chưa ACK trong Room theo chính sách bảo mật.
5. Không dùng token của một account khác hoặc tạo token giả bằng local key.

### Logout là một chuyển trạng thái quyền truy cập

Khi logout, ứng dụng cần vô hiệu hóa luồng dùng credential cũ, xóa/hủy cache session phù hợp và tuân theo server revocation policy. **Đóng màn hình bằng biometric lock không đồng nghĩa logout**, và **logout không đồng nghĩa xóa mọi bản nháp Room** nếu chưa có chính sách dọn dữ liệu.

## 21. Passkey dùng sinh trắc khác với chỉ hiện BiometricPrompt

Passkey thường dùng các chuẩn FIDO2/WebAuthn và một **credential bất đối xứng**. Sinh trắc hoặc PIN thiết bị có thể được sử dụng để xác minh người đang thao tác **trước khi authenticator dùng private key**. Server không nhận vân tay; nó nhận **assertion có chữ ký**.

### Luồng khái niệm

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant APP as Ứng dụng Android
    participant AUTH as Authenticator/Passkey
    participant S as Máy chủ
    APP->>S: Xin challenge đăng nhập
    S-->>APP: Challenge ngẫu nhiên, context
    APP->>AUTH: Yêu cầu assertion cho RP
    AUTH->>U: Sinh trắc/PIN cục bộ khi cần
    U-->>AUTH: Xác thực trên thiết bị
    AUTH-->>APP: Signed assertion + metadata
    APP->>S: Gửi assertion và challenge context
    S->>S: Kiểm chữ ký, challenge, RP ID/origin, counter/flags theo giao thức
    S-->>APP: Phiên/access token theo policy
```

### Phân biệt ba bằng chứng

1. **Xác thực sinh trắc cục bộ**: thiết bị xác nhận người dùng hiện diện theo authenticator policy.
2. **Assertion được ký**: server xác minh bằng public key đăng ký tương ứng và challenge đang hiệu lực.
3. **Quyền thao tác ghi chú**: sau khi có phiên, server vẫn kiểm note/account/role khi GET/PUT/DELETE.

**Passkey login là một giao thức server được thiết kế**, không thể thay bằng `BiometricPrompt.authenticate(info)` rồi gửi `{ "success": true }`.

### Chống replay

Một WebAuthn assertion phải gắn với challenge/server context, origin/RP ID và kiểm chứng theo chuẩn; không tái sử dụng một chữ ký cũ để “mở” session mới. Không tự viết backend passkey chỉ bằng việc xác minh một chữ ký không gắn challenge hoặc resource.

## 22. API server phải kiểm tra phiên và quyền từng tài nguyên

Giả sử API của ứng dụng sổ tay có hai endpoint:

```http
GET /accounts/acct-A/notes/n-42
Authorization: Bearer ACCESS_TOKEN_A
```

và:

```http
PUT /accounts/acct-A/notes/n-42
Authorization: Bearer ACCESS_TOKEN_A
If-Match: "rev-12"
Idempotency-Key: cmd-A-13
Content-Type: application/json

{"title":"Việc cần làm","body":"Mua sữa"}
```

Biometric prompt ở client **không nằm trong hợp đồng ủy quyền của hai endpoint này**. Server cần:

1. Xác minh token/phiên bằng cơ chế được hệ thống xác thực hỗ trợ.
2. Xác định principal và các scope, tenant/workspace được phép.
3. So account trong đường dẫn với quyền của principal.
4. Kiểm tra resource `n-42` thuộc namespace và người dùng có đúng quyền đọc/sửa.
5. Với PUT, kiểm tra `If-Match` hoặc version precondition theo chính sách đồng bộ.
6. Với retry, thực thi idempotency theo account và `commandId`.
7. Chỉ sau đó mới lưu thay đổi và trả ACK thích hợp.

### Ba lỗi cần phân biệt

| Response | Diễn giải phù hợp | Điều không nên làm |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu/hết hạn/không hợp lệ credential theo API | Bật lại biometric prompt rồi gửi cùng token cũ vô hạn |
| `403 Forbidden` | Đã xác định principal nhưng không được phép truy cập tài nguyên hoặc theo hợp đồng tương ứng | Dùng token của account B để “vượt” quyền A |
| `409 Conflict` / `412 Precondition Failed` | Server state/version khác với điều kiện gửi | Đánh dấu biometric thất bại hoặc ghi đè server không điều kiện |

Một số API có quy tắc 404 để tránh tiết lộ sự tồn tại tài nguyên; cách chọn mã phản hồi cần tuân theo hợp đồng server. **Mọi trường hợp đều phải tách xác thực/ủy quyền khỏi local unlock.**

## 23. OAuth/OIDC: BiometricPrompt không thay thế Authorization Code + PKCE

Nếu ứng dụng sử dụng OAuth 2.0 / OpenID Connect để đăng nhập, luồng native app thường dựa trên **Authorization Code với PKCE** qua user-agent phù hợp, redirect/deep link đã bảo vệ và token exchange theo chính sách nhà cung cấp. Tùy sản phẩm, identity provider có thể hỗ trợ passkey hoặc MFA trong trang xác thực.

Các khái niệm:

| Thành phần | Vai trò |
| --- | --- |
| Authorization request | Yêu cầu đăng nhập/ủy quyền theo scope |
| State/nonce theo giao thức | Chống nhầm luồng, CSRF/replay tùy thành phần |
| PKCE verifier/challenge | Ràng buộc việc đổi authorization code với client khởi tạo |
| Authorization code | Mã ngắn hạn cần đổi tại token endpoint |
| Access token | Dùng cho request API theo scope/expiry |
| Refresh token nếu được cấp | Xin token mới theo policy |
| BiometricPrompt local | Có thể bảo vệ việc sử dụng credential đã có, **không thay luồng OAuth** |

### Sai lầm thường gặp

```text
BiometricPrompt SUCCESS
  → client tự tạo "accessToken=biometric-ok"
  → gửi API
```

Server không thể coi chuỗi đó là credential hợp lệ. Nếu người dùng đã đăng nhập OAuth trước và chỉ cần mở khóa UI local, đây là **một cơ chế bổ sung**, không phải nguồn tạo access token.

### Đừng đưa mã/tokens vào URL không kiểm soát

Khi tích hợp đăng nhập, cần bảo vệ redirect URI, không log token hoặc authorization code và tuân theo hướng dẫn identity provider. Phần này không thay bài học OAuth riêng; mục tiêu là nhận diện **ranh giới sinh trắc vs server authentication**.

## 24. Khóa UI trong ViewModel: trạng thái, không phải quyền

Một ViewModel có thể quản lý trạng thái màn hình cục bộ:

```kotlin
sealed interface LocalGateState {
    data object Locked : LocalGateState
    data object Prompting : LocalGateState

    data class Unlocked(
        val accountId: String,
        val unlockedAtElapsedMillis: Long
    ) : LocalGateState

    data class Error(
        val reason: LocalGateError
    ) : LocalGateState
}

enum class LocalGateError {
    CANCELLED,
    NOT_ENROLLED,
    TEMPORARY_UNAVAILABLE,
    KEY_INVALIDATED,
    UNKNOWN
}
```

### Phân biệt local gate với server session

```kotlin
sealed interface AccountSessionState {
    data object SignedOut : AccountSessionState

    data class SignedIn(
        val accountId: String
    ) : AccountSessionState

    data class NeedsReauthentication(
        val accountId: String
    ) : AccountSessionState
}
```

Hai state khác nhau:

- `LocalGateState.Unlocked("acct-A", ...)`: app cho phép xem màn hình nội bộ của A theo chính sách.
- `AccountSessionState.SignedIn("acct-A")`: client có phiên A được quản lý theo hợp đồng xác thực.
- Server vẫn là nơi kiểm request thực tế và có thể từ chối token dù UI state chưa kịp cập nhật.

**Không gộp chúng thành `isAuthenticated = biometricSucceeded`.**

## 25. State machine UI: khóa, mở và đổi phiên

```mermaid
stateDiagram-v2
    [*] --> Locked
    Locked --> Prompting: Người dùng chọn mở
    Prompting --> UnlockedA: Xác thực A hợp lệ theo policy
    Prompting --> Locked: Hủy / lỗi
    UnlockedA --> Locked: Hết thời gian / app ra nền theo policy
    UnlockedA --> SignedOut: Logout A
    SignedOut --> SignedInB: Server xác thực B
    SignedInB --> Locked: UI cần local unlock mới
    Locked --> UnlockedB: Xác thực local cho ngữ cảnh B
```

Trạng thái `UnlockedA` và `UnlockedB` là **mô hình UI**, không phải trạng thái được Android tự lưu. Nếu app muốn khóa lại sau một khoảng không hoạt động, cần định nghĩa trigger/timer/lifecycle phù hợp; không dựa vào chính xác thời gian callback mọi trường hợp khi tiến trình bị kill.

### Những bất biến khi đổi A → B

1. Không tiếp tục hiển thị `UnlockedA` khi account active đã là B.
2. Không giữ màn hình chi tiết A trong navigation back stack của B.
3. Không replay list/note StateFlow của A vào UI B.
4. Không coi biometric success trước đó ở A là quyền xem toàn bộ nội dung B.
5. Không mở dữ liệu local B chỉ vì một boolean app-wide `isUnlocked` còn true.
6. Không dùng local unlock để cho phép Worker A gửi bằng token B.

### Xử lý xác thực thất bại

- **Người dùng hủy:** ở màn hình khóa, không xóa note hoặc đăng xuất máy chủ một cách mặc định.
- **Biometric không đăng ký:** có hướng dẫn đăng ký hoặc đường đăng nhập/recovery được phép.
- **Tạm khóa sau nhiều lần thử:** tôn trọng policy hệ điều hành, không tạo “mã PIN riêng” yếu hơn để bypass tùy tiện.
- **Key bị invalidated:** báo giới hạn mở local encrypted data và hướng khôi phục.
- **Server token hết hạn:** yêu cầu refresh/re-auth server, không gắn nhãn “vân tay sai”.

## 26. Compose chỉ render dữ liệu của đúng account đã mở cổng

Ví dụ UI host đã có một `GateUiModel` kết hợp từ phiên và local gate:

```kotlin
sealed interface NotesAccessUi {
    data object SignedOut : NotesAccessUi
    data object LocalLocked : NotesAccessUi
    data object Loading : NotesAccessUi

    data class Ready(
        val accountId: String,
        val notes: List<NotePreview>
    ) : NotesAccessUi
}

data class NotePreview(
    val noteId: String,
    val title: String
)
```

### Composable chỉ hiển thị theo trạng thái đã xác minh

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.material3.Text

@Composable
fun NotesAccessScreen(
    state: NotesAccessUi,
    activeAccountId: String?,
    onUnlockRequested: () -> Unit
) {
    when (state) {
        NotesAccessUi.SignedOut ->
            Text("Đăng nhập để xem ghi chú")

        NotesAccessUi.LocalLocked ->
            UnlockLocalScreen(
                onUnlockRequested = onUnlockRequested
            )

        NotesAccessUi.Loading ->
            Text("Đang tải dữ liệu...")

        is NotesAccessUi.Ready -> {
            if (state.accountId != activeAccountId) {
                Text("Đang chuyển tài khoản...")
            } else {
                NotesList(
                    notes = state.notes
                )
            }
        }
    }
}
```

`UnlockLocalScreen` và `NotesList` là composable do ứng dụng định nghĩa, không phải API AndroidX. Ví dụ cố tình **không hiển thị ghi chú** khi `Ready(A)` phát lại trong phiên B.

### Không khởi tạo prompt ngay trong thân composable

Tránh:

```kotlin
@Composable
fun WrongScreen() {
    showBiometricPromptOnEveryRecomposition()
}
```

`showBiometricPromptOnEveryRecomposition` là tên giả lập. Recomposition có thể xảy ra nhiều lần; gọi prompt như một side effect vô điều kiện có thể gây lặp dialog. Nên gắn prompt với **ý định người dùng hoặc sự kiện được điều phối rõ**, và quản lý instance theo Activity/Fragment lifecycle bằng API tương ứng.

### Dữ liệu phải được bảo vệ ngoài UI

Giả sử một đường navigation/deep link gọi repository trực tiếp. Repository vẫn phải kiểm account scope; ẩn màn hình không thay thế kiểm quyền đối với các thao tác nhạy cảm trong app.

## 27. Repository và Room: user unlock không thay account scope

Đối với app nhiều tài khoản, bảng ghi chú nên có danh tính đầy đủ:

```kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val localRevision: Long,
    val syncStatus: String
)
```

DAO:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY noteId
        """
    )
    fun observeForAccount(
        accountId: String
    ): Flow<List<NoteEntity>>

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
        LIMIT 1
        """
    )
    suspend fun findOne(
        accountId: String,
        noteId: String
    ): NoteEntity?
}
```

### Tại sao vẫn cần kiểm tra account?

Vân tay thành công trên thiết bị chỉ cho biết phương thức local mà nền tảng chấp nhận. Nó **không biến một câu query `SELECT * FROM notes`** thành truy vấn chỉ dành cho A. Nếu B có cùng noteId `n-42`, query theo noteId đơn có thể trả row sai.

### Phân biệt bảo vệ bằng UI và bảo vệ bằng crypto

- Nếu Room lưu plaintext, local biometric gate chỉ chặn **luồng giao diện bình thường**; phải nêu giới hạn này.
- Nếu Room/attachment được mã hóa bằng key cần xác thực, repository phải thực sự dùng **phép giải mã đã được ủy quyền** và account-bound key mapping; đừng chỉ gọi prompt rồi đọc plaintext từ DB.
- Nếu cần mã hóa toàn DB hoặc field-level, cần thiết kế/thuật toán/library phù hợp và kiểm tra migration, query/index, backup, performance.

**Biometric unlock không thay thế encryption-at-rest, và encryption-at-rest không thay thế server authorization.**

## 28. DataStore và token: ranh giới lưu trữ cũng quan trọng

DataStore hỗ trợ lưu state/preferences bất đồng bộ; **Preferences DataStore mặc định không tự mã hóa mọi giá trị**. Nếu app ghi refresh token dạng plaintext vào cùng file với theme và sau đó allowlist file UI settings vào Android backup, token có thể bị đưa vào một bản sao ngoài mong muốn.

### Phân loại thông tin

| Loại | Có nên đặt chung với UI settings? | Cần bảo vệ |
| --- | --- | --- |
| Theme/font size | Có thể | Backup theo chính sách UI |
| `localUnlockEnabled` | Có thể nếu phù hợp | Không được coi là bằng chứng đã mở khóa |
| `lastActiveAccountId` | Cân nhắc metadata riêng tư | Không tự khôi phục phiên hay quyền |
| Access/refresh token | **Không** dùng chung với UI settings được backup | Credential storage, crypto/retention policy |
| Khóa mã hóa local | Không đưa raw key vào preferences | Android Keystore/key management |
| Bản nháp riêng tư | Không coi là preference đơn giản | Room/local encryption/backup policy |

### Nguyên tắc

**Token còn hiệu lực hay không do nhà cung cấp xác thực/server quyết định**, không do người dùng vừa mở màn hình biometric. Nếu app chọn mở khóa việc dùng token bằng Keystore, đó là bảo vệ **khả năng lấy/giải mã credential local**, không phải cơ chế gia hạn quyền server.

### Không dựa vào alias Keystore cố định như chứng cứ tài khoản

Alias có thể được đặt theo account nhưng **tên alias không phải một chữ ký định danh**. Client phải duy trì mapping account/key đáng tin, xóa/revoke theo policy, còn server kiểm chính xác principal và resource permission.

## 29. WorkManager có cần mở vân tay trước khi chạy không?

**Không nên thiết kế đồng bộ nền phụ thuộc vào việc hiển thị BiometricPrompt tương tác bất cứ lúc nào.** WorkManager có thể chạy khi app không hiển thị, màn hình khóa hoặc người dùng không ở gần thiết bị.

### Tách các trường hợp

| Công việc | Đòi hỏi tương tác biometric? | Giải pháp |
| --- | --- | --- |
| Hiển thị ghi chú local nhạy cảm | Có thể theo policy | Prompt ở foreground/UI |
| Người dùng muốn giải mã một secret local | Có nếu key policy yêu cầu | Prompt + CryptoObject phù hợp |
| Đồng bộ outbox text thông thường | Không nên cần prompt ngẫu nhiên trong background | Credential theo account có thể dùng theo policy, Worker không hiển thị prompt |
| Upload tệp mã hóa có thể gửi dạng ciphertext | Tùy kiến trúc | Gửi ciphertext nếu server xử lý được mà không phải giải mã local |
| Gửi lệnh cần một chữ ký user-present mới | Có thể cần người dùng có mặt | Chuyển sang `NEEDS_USER_ACTION`; chờ foreground |
| Cập nhật token hết hạn | Theo giao thức auth | Refresh đúng account hoặc yêu cầu re-login |

### Quyết định kiến trúc không thể né

Nếu access token của app **chỉ có thể giải mã sau một phép toán Keystore bắt buộc biometric mỗi lần**, Worker chạy nền có thể **không thể lấy token khi người dùng vắng mặt**. Khi đó phải lựa chọn rõ:

1. Chấp nhận sync chỉ khi có phiên tương tác đã được mở quyền trong khoảng cho phép.
2. Dùng một kiến trúc credential/sync phù hợp background theo threat model, vẫn được bảo vệ tại chỗ.
3. Chỉ enqueue chờ người dùng mở app và xác thực.
4. Với dữ liệu end-to-end encrypted, đồng bộ ciphertext không cần mở plaintext nếu giao thức hỗ trợ.

**Không thêm đường bypass biometric cho Worker** chỉ để đồng bộ chạy được; như vậy sẽ phá chính sách key ban đầu.

## 30. Command của A không được dùng token B dù màn hình đã được mở

Một outbox command:

```kotlin
data class PendingNoteCommand(
    val commandId: String,
    val accountId: String,
    val noteId: String,
    val localRevision: Long,
    val titleSnapshot: String,
    val bodySnapshot: String
)
```

Provider:

```kotlin
data class AccountCredential(
    val accountId: String,
    val accessToken: String
)

interface AccountCredentialProvider {
    suspend fun credentialFor(
        accountId: String
    ): AccountCredential?
}
```

### Hàm chặn gửi nhầm account

```kotlin
sealed interface AuthorizationForSync {
    data class Ready(
        val credential: AccountCredential
    ) : AuthorizationForSync

    data object NeedsLogin : AuthorizationForSync
}

suspend fun credentialForCommand(
    command: PendingNoteCommand,
    provider: AccountCredentialProvider
): AuthorizationForSync {
    val credential = provider.credentialFor(
        command.accountId
    )

    if (credential == null ||
        credential.accountId != command.accountId
    ) {
        return AuthorizationForSync.NeedsLogin
    }

    return AuthorizationForSync.Ready(
        credential
    )
}
```

### Trường hợp A/B

```text
Room outbox: accountId = acct-A
Active UI:   accountId = acct-B
Credential provider:
    acct-A → null
    acct-B → TOKEN_B
Local biometric:
    vừa thành công với thiết bị
```

Hàm phải trả `NeedsLogin` cho A. **Không có request nào chứa body A được gửi bằng TOKEN_B.**

### Điều WorkManager phải làm tiếp

- Giữ command A trong Room, ví dụ trạng thái `NEEDS_AUTH`.
- Không đổi `accountId` sang B.
- Không xóa command chỉ vì WorkManager WorkRequest đã kết thúc.
- Chỉ khi A xác thực lại hoặc policy cho phép credential A độc lập, mới thử gửi bằng quyền A.
- Server vẫn kiểm quyền đối với note A.

**Không truyền token trong `WorkRequest.inputData` hoặc lưu token trong outbox.** WorkData là dữ liệu điều phối nhỏ, không phải kho secrets.

## 31. Server authorization cho command đồng bộ

Giả sử Worker gửi:

```http
PUT /accounts/acct-A/notes/n-42
Authorization: Bearer TOKEN_A
Idempotency-Key: cmd-A-7
If-Match: "rev-8"
Content-Type: application/json

{"title":"Kế hoạch","body":"Việc riêng tư"}
```

Server cần:

- Xác minh TOKEN_A hợp lệ.
- Kiểm principal có quyền trên `acct-A`.
- Kiểm quyền sửa `n-42`.
- Kiểm `If-Match` với server revision.
- Thực thi idempotency trong namespace A cho `cmd-A-7`.
- ACK đúng account/note/command/revision khi thành công.

Nếu request thay TOKEN_A bằng TOKEN_B, server phải từ chối khi B không được phép truy cập A. Không được âm thầm viết note A thành note B vì token có identity khác path.

### Những gì biometric không giải quyết

- Không chống xung đột two-device giữa revision 8 và 9.
- Không bảo đảm request chỉ thực thi một lần sau timeout.
- Không biến một command của A thành command B.
- Không ngăn lỗi 403 do quyền bị thu hồi.
- Không chứng minh server đã ACK khi Room chưa ghi ACK.

Vì vậy, cần riêng **optimistic concurrency**, **idempotency**, **account-scoped outbox** và **server authorization**.

## 32. Offline: có thể đọc local nhưng không có quyền mới từ server

Một số sản phẩm cho phép người dùng xem bản ghi đã lưu cục bộ khi mất mạng, sau khi mở khóa cục bộ theo chính sách. Điều này có ích cho ứng dụng sổ tay ngoại tuyến, nhưng cần phân biệt:

- **Cached local access:** app có thể đọc được bản ghi đã tồn tại và được policy local cho phép.
- **Fresh server permission:** không thể kiểm tra lại trực tuyến trong lúc mất kết nối.
- **Deferred sync:** outbox chờ, chưa được server xác nhận thay đổi.

### Trường hợp quyền bị thu hồi từ server khi điện thoại offline

Server có thể thu hồi quyền account A lúc điện thoại đang offline. App không thể biết ngay cho đến khi có kết nối hoặc nhận tín hiệu đáng tin khác.

Cần quyết định chính sách:

1. Với app ghi chú cá nhân thông thường, có thể cho phép offline access với những giới hạn đã công bố.
2. Với dữ liệu doanh nghiệp nhạy cảm, có thể áp dụng thời hạn local authorization, policy managed device hoặc yêu cầu xác thực lại theo thời gian.
3. Nếu local encryption yêu cầu key auth mỗi lần, người dùng phải vượt qua cổng đó; nhưng vẫn **không chứng minh server permission còn tồn tại**.
4. Khi kết nối lại và server trả 403/revocation, ứng dụng phải xử lý theo retention/security policy, không tự dùng biometric để bỏ qua.

Không đưa ra lời hứa “mở vân tay thành công nên quyền tài khoản chắc chắn còn hợp lệ”.

## 33. Tính riêng tư của prompt và màn hình nhạy cảm

### Không phơi nội dung khi app bị khóa

Một màn hình “Đã khóa” vẫn có thể vô tình lộ dữ liệu qua:

- Preview của màn hình trong app switcher.
- Notification chứa title/body.
- Deep link mở trực tiếp màn ghi chú.
- Accessibility labels hoặc semantics của thành phần còn tồn tại.
- Clipboard/clipboard preview.
- Toast/snackbar từ công việc của account trước.
- Screenshot do hệ thống/tác vụ kiểm thử khác tạo.
- Nội dung state retained trong memory/UI tree.

Tùy threat model, dùng giải pháp hạn chế screenshot/screen recording phù hợp, ẩn preview khi background, redaction notification, reset navigation và loại bỏ UI dữ liệu khi chuyển sang Locked. Không khẳng định một thuộc tính màn hình bảo vệ toàn bộ dữ liệu ở mức mật mã.

### Tránh prompt giả

Dùng `BiometricPrompt` do Android cung cấp thay vì vẽ một màn hình giống dialog hệ thống yêu cầu người dùng nhập PIN thiết bị. App không nên thu thập PIN/pattern/password mở máy trong TextField riêng để “xác thực sinh trắc dự phòng”.

### Cung cấp thông báo đúng

- “Dùng vân tay để mở ghi chú **trên thiết bị này**.”
- “Bạn cần đăng nhập lại để đồng bộ với máy chủ.”
- “Tài khoản không có quyền sửa ghi chú này.”
- “Không thể giải mã bản sao cục bộ bằng khóa hiện có.”

Không viết “Đã xác minh với máy chủ” sau một callback BiometricPrompt local khi chưa có trao đổi server.

## 34. Key invalidation, backup và đổi thiết bị

Hãy xét:

```text
Thiết bị A:
  Keystore key K_A
  Ciphertext C = Encrypt(K_A, note)

Android backup/device transfer:
  Có thể mang C sang thiết bị B
  nhưng không tự mang nguyên K_A
```

Khi thiết bị B mở lại, một `BiometricPrompt` thành công **không tạo lại `K_A`**. Một key mới có tên alias giống nhau cũng không có cùng giá trị, nên không thể giải mã C.

### Các đường phục hồi có chủ đích

| Nguồn dữ liệu | Đường phục hồi |
| --- | --- |
| Nội dung note đã đồng bộ server và có quyền | Đăng nhập/authorization lại, tải dữ liệu |
| Dữ liệu local mã hóa bằng Keystore, không có copy khác | Có thể **không phục hồi được** nếu mất key |
| Export mã hóa có recovery key độc lập | Người dùng nhập recovery secret, xác minh archive |
| Dữ liệu end-to-end encrypted với recovery design | Theo giao thức/key hierarchy của sản phẩm |
| UI setting ít nhạy cảm | Khôi phục từ allowlisted backup nếu chính sách cho phép |

### Quy tắc Android backup

- Không sao lưu token/khóa vật liệu bí mật không phù hợp.
- Tách local-only DataStore/file khỏi dữ liệu được phép backup.
- Xem xét `android:dataExtractionRules` và `android:fullBackupContent` theo API mục tiêu.
- Không coi `noBackupFilesDir` là mã hóa; nó điều chỉnh phạm vi sao lưu tự động được hỗ trợ.
- Test riêng cloud backup, chuyển thiết bị và export của người dùng.
- Không sao lưu ciphertext không phục hồi được rồi quảng cáo “mọi dữ liệu sẽ trở lại”.

**Local biometric không phải cơ chế phân phối hay khôi phục khóa cho máy mới.**

## 35. Thao tác nhạy cảm: local prompt và server step-up

Một số thao tác có rủi ro cao hơn việc mở danh sách ghi chú:

- Xóa toàn bộ ghi chú.
- Xuất dữ liệu riêng tư ra file.
- Thay email, thay mật khẩu hoặc bật thiết bị mới.
- Chuyển quyền sở hữu hoặc chia sẻ thư mục với người khác.
- Tắt mã hóa hoặc chính sách khóa của app.

Sản phẩm có thể yêu cầu **xác minh cục bộ thêm một lần** để hạn chế thao tác nhầm hoặc chống mượn máy. Nhưng nếu hành động là **server operation quan trọng**, backend vẫn phải thực thi chính sách **reauth/step-up** bằng một giao thức đủ mạnh: phiên mới, MFA/passkey assertion hoặc điều kiện được xác minh từ server/IdP.

### Ví dụ

```text
Người dùng bấm "Xuất toàn bộ ghi chú".
      ↓
BiometricPrompt local: tránh thao tác khi mượn máy.
      ↓
App kiểm tra account A đang active.
      ↓
Nếu cần quyền export trên server:
  API yêu cầu phiên/scope/step-up phù hợp.
      ↓
Server kiểm quyền và chỉ trả dữ liệu được phép.
      ↓
App mã hóa archive và lưu theo lựa chọn người dùng.
```

**Một prompt local không thay một policy server** như “phải xác thực lại trong 5 phút gần nhất” nếu server không có bằng chứng đáng tin về bước đó.

## 36. Không gửi trạng thái mở khóa lên server như quyền

Anti-pattern:

```kotlin
data class DangerousServerRequest(
    val accountId: String,
    val biometricPassed: Boolean,
    val targetNoteId: String
)
```

Nếu API dựa trên `biometricPassed=true` để bỏ qua kiểm quyền, client có thể gọi trực tiếp request giả:

```json
{"accountId":"acct-A","biometricPassed":true,"targetNoteId":"n-42"}
```

### Thiết kế đúng

- Server xác thực principal bằng token/phiên hoặc assertion hợp lệ.
- Server kiểm principal có quyền với note.
- Biometric local được dùng như UX/protection layer **không phải trust signal server tự phát minh**.
- Nếu cần chứng minh sự hiện diện bằng một thiết bị/key, dùng giao thức challenge–response với khóa đăng ký và các ràng buộc phù hợp; server kiểm chữ ký/challenge/context.

### Play Integrity, attestation và các tín hiệu thiết bị

Một số hệ thống có thể bổ sung tín hiệu về tính toàn vẹn môi trường hoặc khóa phần cứng. Những tín hiệu đó **không tự thay thế** authentication của user hay authorization của từng tài nguyên. Không coi “thiết bị trông đáng tin” là “được sửa mọi ghi chú”.

## 37. Kiểm thử hàm quyết định quyền ở tầng domain

Hãy tách logic cổng local khỏi quyền được phép gửi request.

### Model tối giản

```kotlin
data class AccessContext(
    val localGateUnlockedFor: String?,
    val signedInAccountId: String?,
    val requestedAccountId: String
)

fun mayDisplayLocalAccountData(
    context: AccessContext
): Boolean =
    context.localGateUnlockedFor ==
        context.requestedAccountId &&
    context.signedInAccountId ==
        context.requestedAccountId
```

Hàm này **chỉ biểu diễn chính sách UI cục bộ cho ví dụ**, không quyết định authorization phía server. App thực tế còn cần tình trạng dữ liệu đã giải mã, entitlement/offline policy và validation quyền.

### Unit tests

```kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LocalGateAccountTest {

    @Test
    fun localGateForAAndSessionAAllowsLocalUiA() {
        val context = AccessContext(
            localGateUnlockedFor = "acct-A",
            signedInAccountId = "acct-A",
            requestedAccountId = "acct-A"
        )

        assertTrue(
            mayDisplayLocalAccountData(context)
        )
    }

    @Test
    fun localGateAAndSessionBMustNotDisplayA() {
        val context = AccessContext(
            localGateUnlockedFor = "acct-A",
            signedInAccountId = "acct-B",
            requestedAccountId = "acct-A"
        )

        assertFalse(
            mayDisplayLocalAccountData(context)
        )
    }

    @Test
    fun signedInWithoutLocalUnlockIsNotEnough() {
        val context = AccessContext(
            localGateUnlockedFor = null,
            signedInAccountId = "acct-A",
            requestedAccountId = "acct-A"
        )

        assertFalse(
            mayDisplayLocalAccountData(context)
        )
    }
}
```

### Không để test này “chứng minh” server authorization

Ngay cả khi `mayDisplayLocalAccountData(...)` trả true, request tới server có thể vẫn bị 403. Test server phải làm riêng; không kết luận user có quyền API từ bất kỳ boolean local nào.

## 38. Test credential A/B: không request nhầm

Một test ở tầng use case:

```text
Given:
  command.accountId = acct-A
  command.body = "Nội dung riêng A"
  credentialProvider:
      acct-A → null
      acct-B → TOKEN_B
  localBiometricGate = Unlocked(acct-B)

When:
  WorkManager xử lý command A

Then:
  credentialFor("acct-A") được gọi
  AuthorizationForSync.NeedsLogin
  HTTP request count = 0
  Outbox A còn nguyên, NEEDS_AUTH
  Không có payload A trên đường request B
```

### Provider trả nhầm record B khi hỏi A

```text
credentialFor("acct-A") → 
  AccountCredential(
      accountId="acct-B",
      accessToken="TOKEN_B"
  )
```

`credentialForCommand(...)` vẫn phải từ chối vì mapping không khớp. Đây là một bước defense-in-depth; server authorization tiếp tục là ranh giới cuối.

### Test HTTP 403 khi biometric thành công

Giả lập:

1. BiometricPrompt cục bộ success.
2. App gửi request API với token A hợp lệ.
3. Server trả 403 vì A chỉ có quyền xem.
4. Client không cập nhật note local như thể server đã chấp thuận quyền sửa.
5. UI hiển thị **“Không có quyền sửa”**, không báo **“Xác thực sinh trắc thất bại”**.

## 39. Test AndroidX BiometricPrompt và Keystore trên thiết bị

Hãy tách unit test pure Kotlin khỏi instrumentation/e2e:

| Nhóm test | Mục tiêu |
| --- | --- |
| Unit test UI state | Không render dữ liệu khi Locked hoặc account mismatch |
| Unit test command authorization | Không gửi A bằng credential B |
| Biometric integration | Prompt success/cancel/error, không tạo local unlock giả |
| Keystore integration | Key auth per-use, cipher chỉ dùng được theo policy |
| Lifecycle/Compose test | Mở app lại, relock, xoay màn hình, đổi account |
| Server mock/API test | 401/403/version conflict ngay cả sau biometric success |
| Backup/reinstall test | Ciphertext không có key, đường recovery trung thực |
| WorkManager test | Background sync không tự bật prompt và không bypass quyền |

### Trường hợp 1 — sinh trắc success

- User còn phiên account A theo policy.
- Prompt xác thực thành công.
- Nếu chỉ là UI lock: màn hình được phép mở cục bộ, nhưng API vẫn dùng token A.
- Nếu là CryptoObject: thử phép giải mã được ủy quyền, kiểm tag/integrity và account mapping.
- Không tuyên bố token server vừa được cấp nếu không có flow đăng nhập server.

### Trường hợp 2 — người dùng hủy

- Không hiển thị nội dung nhạy cảm.
- Không đặt `Unlocked`.
- Không xóa ciphertext/Room.
- Không gửi một request privileged chỉ vì prompt đã mở trước đó.
- Có đường retry/cancel phù hợp.

### Trường hợp 3 — thiết bị không có biometric được hỗ trợ

- `BiometricManager.canAuthenticate(...)` trả mã phù hợp.
- Không hiển thị một nút giả “đã xác minh” để bỏ qua policy.
- Hướng dẫn người dùng cấu hình thiết bị hoặc chọn fallback **được phép và tương thích API**.
- Nếu không có recovery, nói rõ giới hạn truy cập.

### Trường hợp 4 — thay đổi enrollment làm key không dùng được

- Khóa có policy invalidation tương ứng.
- Phép giải mã có thể thất bại dù prompt thành công.
- App hiển thị recovery flow, không overwrite ciphertext cũ.
- Nếu có server copy, buộc auth server trước khi tải lại.

### Trường hợp 5 — process death

- Không khôi phục `isUiUnlocked` từ một giá trị RAM không còn.
- Room chỉ là nguồn dữ liệu persisted; quyền xem plaintext cần gate theo policy hiện hành.
- Không giữ token cũ trong Bundle hay WorkManager Data.
- Khi app mở lại, xác minh session và local gate theo đúng thứ tự.

### Giới hạn thử nghiệm tự động

Các emulator/thiết bị có cách mô phỏng biometric khác nhau, và không phải môi trường test nào cũng có thể kiểm cùng mức bảo đảm phần cứng. Test **UI callbacks** và **key-bound crypto** có thể cần thiết bị/OS thực để xác nhận chính sách. Không dùng fake `onSuccess` của unit test làm bằng chứng mã hóa thực đã được bảo vệ.

## 40. Test end-to-end: mở local nhưng server từ chối

Thiết kế ca test xuyên tầng:

```text
Server:
  account A có note n-42.
  principal A chỉ có quyền VIEW, không WRITE.

Device:
  local store có note A được mã hóa/khóa UI.
  user đã đăng nhập A với token hợp lệ.

Steps:
  1. BiometricPrompt success.
  2. Người dùng đọc local note A.
  3. Người dùng sửa và lưu local: Room PENDING.
  4. WorkManager gửi PUT có token A.
  5. Server trả 403.
  6. UI hiển thị không có quyền sửa trên server.
  7. Không gắn note SYNCED; không xóa outbox mù.
```

### Bất biến cần assert

- Local unlock success **không** thay server permission.
- Server trả 403 **không** bị client chuyển thành 2xx.
- Outbox không mất dữ liệu chưa được ACK.
- Worker không dùng token B để “thử lại cho thành công”.
- UI phân biệt **đã lưu trên thiết bị** với **đã đồng bộ**.
- Nếu chính sách tổ chức yêu cầu xóa data khi quyền bị thu hồi, việc xử lý tuân theo chính sách riêng và có cơ chế nhất quán; không tự xóa dựa trên một lỗi mạng tạm thời.

## 41. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Sửa thế nào |
| --- | --- | --- |
| `biometricSucceeded=true` được backend tin như token | Client giả mạo quyền | Server auth + authorization hoặc WebAuthn assertion |
| Biometric unlock = đăng nhập account A | Nhầm xác thực cục bộ với server | Tách LocalGateState và AccountSessionState |
| Prompt thành công = Room đã mã hóa | Hiểu sai storage protection | Key-bound crypto/DB encryption theo threat model |
| `canAuthenticate` success = đã xác thực | Mở dữ liệu chưa có prompt | Chỉ dùng để kiểm capability |
| Lưu `isUnlocked=true` vĩnh viễn vào DataStore | Bypass policy sau restart | State ngắn hạn gắn account/time, kiểm lại |
| Tạo key Keystore mới cùng alias để mở bản cũ | Không giải mã được ciphertext | Recovery design/sync hoặc key riêng |
| Catch mọi lỗi decrypt rồi xóa file | Mất bản copy duy nhất | Phân loại lỗi, giữ archive/crypto data |
| Dùng `DEVICE_CREDENTIAL` làm mật khẩu server | Sai ranh giới quyền | Server login/step-up riêng |
| Biometric success làm 403 trở thành success | Lạm quyền server | Giữ 403, giải thích quyền |
| Dùng token của B đồng bộ command A | Rò dữ liệu xuyên account | Credential theo `command.accountId` |
| Dùng `SELECT * FROM notes` trong UI B | Lộ ghi chú A | DAO/account scoped + UI guard |
| Logout A nhưng giữ `UnlockedA` khi B login | Rò nội dung qua state cache | Reset Navigation/ViewModel/gate |
| Truyền access token trong WorkManager Data | Tăng bề mặt rò secret | Credential store, selector account ID |
| Background Worker tự mở prompt bất kỳ lúc nào | Không có UI, work không chạy | Thiết kế sync phù hợp credential policy |
| Backup ciphertext nhưng bỏ key recovery | Restore không mở được | Server copy/recovery key có đánh giá |
| Gửi mẫu vân tay tới server | Vi phạm mô hình API/bảo mật | Dùng chuẩn passkey, không thu mẫu |
| Tự viết WebAuthn chỉ kiểm chữ ký không challenge | Replay hoặc sai RP | Triển khai WebAuthn chuẩn |
| Dùng một key app-wide như bằng chứng quyền A | Sai account boundary | Mapping account + server permission |
| Lưu plaintext note vào log sau decrypt | Rò nội dung | Redaction, hạn chế RAM/telemetry |
| Server chỉ kiểm token tồn tại | Broken object-level authorization | Kiểm tenant, note ID, operation |
| Coi device integrity = authenticated user | Bỏ qua quyền tài khoản | Xem integrity là tín hiệu bổ sung |
| Mở khóa local rồi bỏ qua token expiry | Đồng bộ bằng phiên vô hiệu | Refresh/re-auth đúng account |
| Coi Activity recreation test = Keystore restore test | Bỏ sót mất key qua reinstall | Test backup/cold start/recovery riêng |
| Không test biometric error/cancel | UI có đường mở nhầm | Test đầy đủ callback và gate |
| Bật fallback yếu ngoài policy để “giúp người dùng” | Phá mức bảo đảm | Fallback được thiết kế và công bố |

## 42. Bài thực hành và tự đối chiếu

### Bài 1 — Hai cánh cửa

Ứng dụng yêu cầu vân tay trước khi mở danh sách ghi chú. Người dùng xác thực thành công. Khi bấm **Đồng bộ**, API trả 401.

**Yêu cầu:** Giải thích tại sao hai kết quả không mâu thuẫn. Vẽ hai ranh giới và nêu hành động tiếp theo.

### Bài 2 — Khóa UI hay khóa mật mã?

Code ứng dụng chỉ có:

```kotlin
if (isUnlocked) NotesScreen() else LockedScreen()
```

Room vẫn lưu title/body dạng plaintext.

**Yêu cầu:** Biện pháp trên bảo vệ được gì? Nó **chưa** bảo vệ điều gì? Nếu chính sách yêu cầu dữ liệu phải giải mã bằng key sau khi xác thực, cần thêm lớp nào?

### Bài 3 — Khả năng có cảm biến không phải đã xác thực

`canAuthenticate(BIOMETRIC_STRONG)` trả `BIOMETRIC_SUCCESS` khi app khởi chạy. Developer lập tức hiển thị ghi chú.

**Yêu cầu:** Chỉ ra lỗi logic và đề xuất state machine đúng.

### Bài 4 — A/B và Worker

Room có:

```text
commandId=cmd-A-7
accountId=acct-A
noteId=n-42
payload="Bản nháp riêng của A"

active UI account=acct-B
credentialProvider:
  acct-A=null
  acct-B=TOKEN_B
```

BiometricPrompt vừa báo success trên cùng thiết bị.

**Yêu cầu:** Worker có được dùng TOKEN_B không? Trạng thái Room nên là gì và có bao nhiêu HTTP request được gửi?

### Bài 5 — Backend tin cờ biometric

API nhận:

```json
{"accountId":"acct-A","noteId":"n-42","biometricPassed":true}
```

và cho phép PUT mà không kiểm token hay quyền.

**Yêu cầu:** Phân tích lỗ hổng và thay bằng cơ chế nào để server tin request thật sự được ủy quyền.

### Bài 6 — DEVICE_CREDENTIAL

Một người dùng biết PIN của điện thoại nhưng đã bị thu hồi quyền sửa ghi chú trên account A.

**Yêu cầu:** Nếu họ mở khóa UI bằng PIN, server có phải chấp nhận PUT của A không? Tại sao?

### Bài 7 — Keystore không phục hồi

Người dùng chuyển sang điện thoại mới. Ciphertext local được chuyển sang, nhưng key Keystore từ máy cũ không còn. Họ quét vân tay thành công trên máy mới.

**Yêu cầu:** Vì sao không giải mã được file cũ? Đề xuất hai đường khôi phục hợp lệ.

### Bài 8 — Passkey khác prompt thuần

So sánh:

1. `BiometricPrompt` success rồi app gửi `{ "success": true }`.
2. Authenticator passkey ký một challenge mới của server.

**Yêu cầu:** Chỉ ra dữ liệu mà server cần xác minh ở cách thứ hai và tại sao cách thứ nhất không tương đương.

### Bài 9 — Quyền server sau khi UI đã mở

Tài khoản A có access token hợp lệ nhưng chỉ có quyền VIEW với note `n-42`. Người dùng đã xác thực biometric và bấm sửa.

**Yêu cầu:** Phân biệt bước lưu local và PUT server, response nào hợp lý, cách UI thông báo và trạng thái outbox.

### Bài 10 — WorkManager và key cần biometric mỗi lần

Worker muốn gửi dữ liệu khi app ở nền, nhưng token được mã hóa dưới key yêu cầu xác thực `BIOMETRIC_STRONG` **mỗi lần dùng**.

**Yêu cầu:** Vì sao thiết kế này có thể làm đồng bộ nền không chạy được? Đề xuất hai phương án kiến trúc không bypass chính sách key.

### Bài 11 — Màn hình B nháy ghi chú A

Sau logout A, app đăng nhập B. `StateFlow` cached danh sách A phát lại trong frame đầu, mặc dù `BiometricPrompt` dành cho B vừa success.

**Yêu cầu:** Nêu ít nhất ba lớp kiểm tra để B không thấy note A.

### Bài 12 — Phân loại lỗi

Hãy điền hướng xử lý cho:

1. `BiometricPrompt` bị hủy.
2. `BiometricManager` báo chưa đăng ký biometric.
3. Key Keystore bị invalidated.
4. API trả 401.
5. API trả 403.
6. API trả 412.
7. Mạng bị mất sau khi Worker gửi PUT.
8. App bị kill sau server ACK nhưng trước Room ACK.

Với mỗi case, nêu **có cần prompt local, re-auth server, recovery, retry/reconcile hay giải quyết conflict**.

### Bài 13 — Thiết kế kiểm thử bảo mật

Lập ít nhất tám test, bắt buộc có:

- Local biometric success nhưng token invalid.
- Provider chỉ có TOKEN_B, command thuộc A.
- Backend trả 403.
- Prompt cancel.
- Key invalidated.
- Process death khi app Unlocked.
- Account switch khi UI A còn trong back stack.
- Passkey assertion/challenge bị replay.
- Restore ciphertext sang thiết bị mới.
- WorkManager chạy khi không có foreground UI.

Với mỗi test, xác định **dữ liệu nào không được hiện/gửi**, cùng điều kiện để được phép phục hồi.

### Bài 14 — Viết thông điệp sản phẩm

Viết ba thông điệp phân biệt:

- Mở khóa nội dung **trên thiết bị**.
- Cần **đăng nhập lại để đồng bộ**.
- Tài khoản **không có quyền** với thao tác trên server.

Không dùng một thông điệp “Vân tay không hợp lệ” cho cả ba.

### Tự đối chiếu

**Bài 1:** Biometric xác thực **cục bộ**, API 401 cho biết credential server không hợp lệ. Cần refresh/re-auth theo đúng account, không bật prompt để tự tạo token.

**Bài 2:** Boolean UI chỉ khóa luồng hiển thị thông thường; Room plaintext chưa được bảo vệ bởi một key-bound decrypt. Cần thiết kế mã hóa và Keystore CryptoObject phù hợp cùng threat model, không chỉ ẩn composable.

**Bài 3:** `canAuthenticate` là kiểm tra capability. UI phải còn Locked, hiện prompt khi yêu cầu và chỉ chuyển Unlocked sau callback success hợp lệ với đúng account.

**Bài 4:** Không dùng TOKEN_B, không gửi HTTP; command A giữ trong Room `NEEDS_AUTH`/blocked theo policy. Biometric success không đổi account owner.

**Bài 5:** Cờ local có thể bị giả mạo. Server phải xác thực token/phiên và permission tài nguyên; nếu cần user verification mạnh, triển khai chuẩn challenge–response/passkey/WebAuthn hoặc step-up được server kiểm tra.

**Bài 6:** PIN thiết bị có thể thỏa local gate, nhưng server vẫn từ chối PUT thiếu quyền. Local device credential không cấp quyền account.

**Bài 7:** Key mới trên máy mới không phải giá trị khóa cũ. Có thể đăng nhập server và tải lại dữ liệu đã sync, hoặc dùng encrypted export/recovery key độc lập đã được thiết kế.

**Bài 8:** Server kiểm challenge mới, RP ID/origin, chữ ký credential đã đăng ký, các cờ/điều kiện theo chuẩn và chống replay. `BiometricPrompt` success thuần không cho server assertion tin cậy.

**Bài 9:** Local có thể giữ thay đổi trong Room PENDING theo policy offline; server trả 403 cho PUT không có quyền; outbox không được báo ACK/SYNCED, UI nêu rõ quyền sửa bị từ chối.

**Bài 10:** Worker chạy khi background không thể tự hiển thị biometric prompt tương tác theo yêu cầu. Có thể sync sau khi người dùng mở quyền trong phiên foreground, hoặc chọn kiến trúc token/sync có thể chạy nền phù hợp policy; với E2EE cân nhắc gửi ciphertext không cần local decrypt.

**Bài 11:** Gắn `accountId` với UI snapshot, DAO/Repository query có account filter, reset nav/back stack và gate khi session đổi, không render `Ready(A)` trong B. Có thể dùng `flatMapLatest` nhưng vẫn phải chống replay cached state.

**Bài 12:** Cancel/none enrolled là lỗi/không đủ điều kiện local; invalid key cần recovery; 401 re-auth, 403 kiểm quyền; 412 rebase/merge; mất mạng và crash sau server ACK phải retry/reconcile với commandId ổn định, không xóa outbox mù.

**Bài 13:** Test tách local prompt/Keystore, server authorization, Room account scope và Worker retry. Assert không có request A với TOKEN_B, không render A trong B, không xóa ciphertext khi thiếu key và không coi prompt success là server auth.

**Bài 14:** “Xác minh để mở nội dung trên thiết bị”; “Phiên đăng nhập đã hết hạn. Đăng nhập lại để đồng bộ”; “Tài khoản này không có quyền thực hiện thao tác.” Ba thông báo chỉ ra ba vấn đề khác nhau.

## 43. Checklist trước khi phát hành lên Google Play

| Nhóm | Câu hỏi kiểm tra |
| --- | --- |
| Tên tính năng | UI ghi rõ “mở khóa cục bộ”, không gọi sai là server login? |
| Threat model | Đã phân biệt khóa UI với encryption-at-rest? |
| BiometricPrompt | Dùng API chuẩn, không thu mẫu sinh trắc? |
| Authenticator | `BIOMETRIC_STRONG/WEAK/DEVICE_CREDENTIAL` có policy rõ và test API? |
| Keystore | Key auth policy, invalidation, recovery và account binding đúng? |
| CryptoObject | Phép toán dùng key thật, không chỉ một boolean? |
| DataStore | Secret không nằm trong UI settings được backup tùy tiện? |
| Room | Note/account ID, encryption policy và local persistence được kiểm? |
| Session | Không gộp local unlock với `SignedIn` server? |
| Logout | Relock, reset navigation/cache, vô hiệu hóa credential theo policy? |
| A/B | Không render/sync dữ liệu A bằng token B? |
| WorkManager | Không cần prompt tương tác bất ngờ khi background? |
| Server API | Kiểm token, account, role, resource và operation mỗi request? |
| Passkey | Challenge, RP/origin, chữ ký và chống replay theo giao thức? |
| 401/403 | UI phân biệt hết phiên và thiếu quyền? |
| 409/412 | Conflict/rebase không bị gọi là lỗi sinh trắc? |
| Backup | Ciphertext/Keystore key không tạo restore không thể dùng? |
| Tests | Có unit, instrumentation, server và process/reinstall tests? |
| Accessibility | Prompt và màn hình lỗi có hướng thao tác rõ? |
| Telemetry | Không chứa token, note text, biometric secrets? |
| Google Play | Chính sách dữ liệu/người dùng và mô tả quyền phản ánh đúng chức năng? |

## 44. Ghi nhớ

**Khóa màn hình bằng sinh trắc là một lớp bảo vệ cục bộ; quyền truy cập phía máy chủ là một quyết định xác thực và ủy quyền độc lập.** `BiometricPrompt` thành công không tạo access token, không chứng minh account A có quyền sửa note và không làm server phải bỏ qua 401/403. `CryptoObject` có thể gắn một phép toán mã hóa/giải mã với khóa Android Keystore cần xác thực, nhưng **phép toán local thành công không phải là server authorization**.

Nếu muốn **đăng nhập bằng passkey**, dùng một giao thức server có **challenge và chữ ký được xác minh**, không chỉ gửi một cờ “biometric passed”. Với ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, hãy tách **LocalGateState**, **AccountSessionState**, **Room account scope** và **credential provider theo account**. Giữ outbox A thuộc A dù B đang active; không dùng token B hoặc biometric success của B để gửi note A.

**Điều cần chứng minh bằng kiểm thử:** người dùng có thể mở khóa UI trên thiết bị mà server vẫn từ chối một thao tác không được phép; và khi command thuộc A nhưng chỉ TOKEN_B tồn tại, **không một request nào chứa dữ liệu A được gửi bằng quyền B**. Thiết kế đúng bảo vệ cả dữ liệu đang có trên máy lẫn quyền của người dùng trên server.
