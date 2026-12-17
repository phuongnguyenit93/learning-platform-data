# Tích hợp sinh trắc học như một phần của trải nghiệm xác thực

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chính xác vai trò **sinh trắc học tại thiết bị** trong trải nghiệm mở khóa, xác nhận ý định, truy cập khóa mật mã và vì sao nó **không tự đồng nghĩa** đăng nhập/xác thực với máy chủ.
2. Phân biệt **đăng nhập ban đầu, mở khóa ứng dụng, làm mới phiên, xác thực lại (step-up), ủy quyền tài nguyên và passkey/WebAuthn**; xác định ranh giới tin cậy của từng thao tác.
3. Tích hợp **Android BiometricPrompt, BiometricManager, Android Keystore** và **iOS LocalAuthentication, Keychain** bằng API phù hợp với phiên bản OS, có xử lý enrollment, lockout, quyền chọn phương thức khác và lỗi người dùng hủy.
4. Thiết kế luồng đăng nhập có **OAuth/OIDC Authorization Code + PKCE**, lưu trữ token an toàn, sinh trắc học tùy chọn, và quy tắc server-side cho quyền/phiên/revocation.
5. Phân biệt một **prompt xác minh người dùng ở mức local** với **xác thực có bằng chứng mật mã** (khóa bảo vệ bằng xác thực người dùng, server challenge, passkey hoặc cơ chế được backend tin cậy).
6. Xử lý tình huống app ở nền, thiết bị bị khóa, thay đổi dữ liệu sinh trắc học, thay tài khoản, offline, nhiều cửa sổ, SDK callback đến muộn và các đường khôi phục mà không làm mất dữ liệu đã lưu.
7. Lập ma trận kiểm thử về bảo mật, UX, quyền riêng tư, khả năng tiếp cận và phát hành trên Android/iOS, gồm cả thử nghiệm trên thiết bị thật.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android và iOS cần kết hợp SDK gốc, vòng đời ứng dụng, quyền truy cập, dữ liệu offline và các tác vụ nền. Vì vậy, thêm nút “Mở bằng vân tay/Face ID” không phải chỉ là gọi một hộp thoại hệ thống. Nó là một **quyết định về danh tính, phiên, dữ liệu được phép hiển thị, khóa được mở khi nào và khả năng khôi phục khi sinh trắc học không dùng được**.

**Nguyên tắc xuyên suốt:** *hệ điều hành xác minh người dùng cục bộ; client quản lý trải nghiệm và tài nguyên cục bộ; máy chủ vẫn chịu trách nhiệm xác thực phiên, quyền truy cập và hành động nghiệp vụ*. Muốn chứng minh với máy chủ rằng thiết bị đang giữ một khóa và đã đáp ứng yêu cầu xác minh người dùng, cần **giao thức mật mã thích hợp**, không chỉ gửi `{"biometricPassed": true}`.

## 1. Tình huống xuyên suốt: mở lại ứng dụng kiểm kê

Giả định một doanh nghiệp vận hành ứng dụng kiểm kê trên Android và iOS:

- Nhân viên đăng nhập lần đầu bằng hệ thống danh tính doanh nghiệp qua **OIDC/OAuth với Authorization Code + PKCE**, có thể kèm MFA theo chính sách tổ chức.
- Sau khi phiên đã được thiết lập, ứng dụng đề xuất **bật mở khóa nhanh bằng sinh trắc học** cho những lần mở lại trên cùng thiết bị.
- Ứng dụng lưu bản nháp phiếu, ảnh chụp và outbox khi offline.
- Khi nhấn **Duyệt điều chỉnh tồn kho** hoặc sửa phiếu có giá trị cao, backend yêu cầu **xác thực lại theo chính sách**.
- Người dùng có thể thay đổi vân tay/Face ID, khóa màn hình, đổi tài khoản hoặc bị thu hồi quyền trong lúc app không có mạng.

Mục tiêu UX là mở app nhanh và thuận tiện nhưng vẫn không:

1. Hiển thị phiếu của tài khoản cũ cho tài khoản mới.
2. Coi việc vượt qua prompt sinh trắc học là có quyền duyệt phiếu.
3. Gửi thao tác nhạy cảm bằng token hết hạn/chưa được server kiểm tra.
4. Mất nháp do người dùng hủy prompt hoặc không có sinh trắc học.
5. Xác nhận một giao dịch hai lần khi response server đến muộn.

Những lựa chọn chi tiết như thời gian khóa lại sau khi rời app, loại MFA bắt buộc và thời hạn hiệu lực của step-up **phải do mô hình rủi ro/chính sách sản phẩm quyết định**, không có một con số mặc định an toàn cho mọi ứng dụng.

## 2. Ba câu hỏi mà một prompt sinh trắc học không thể trả lời cùng lúc

### 2.1. Ai đang được OS xác minh?

**Android BiometricPrompt** và **iOS LocalAuthentication** nhờ hệ điều hành thực hiện kiểm tra cục bộ với những yếu tố được thiết bị hỗ trợ và đã đăng ký. Ứng dụng nhận **kết quả thành công/thất bại/hủy** hoặc được phép dùng khóa có điều kiện xác thực; nó **không nhận ảnh khuôn mặt, mẫu vân tay thô hay template sinh trắc học** thông qua các API chuẩn này.

Tùy chính sách prompt, yếu tố được chấp nhận có thể bao gồm sinh trắc học và/hoặc **mã khóa màn hình thiết bị**. Vì vậy tên nút hiển thị phải nói đúng phương thức thực tế: “Mở khóa bằng bảo mật thiết bị” có thể chính xác hơn “Bằng vân tay” khi cho phép device credential.

### 2.2. Ai được backend nhận diện?

Backend cần có **identity và session** theo hệ thống đăng nhập được tin cậy: mã định danh tài khoản, access token/session cookie, điều kiện MFA, thời điểm xác thực, phạm vi quyền và chính sách thu hồi. Một app gửi `biometricSuccess=true` là **một lời tự khai từ client**, không phải chứng cứ mật mã mà server nên tin.

**Sinh trắc học local không tự tạo một access token hợp lệ.** Nó có thể giúp người dùng được phép **mở tài nguyên cục bộ được bảo vệ** hoặc kích hoạt một thao tác có bằng chứng khóa mật mã, nhưng server vẫn phải kiểm tra thông tin nhận được theo giao thức và chính sách của mình.

### 2.3. Hành động này có được phép không?

Ngay cả khi người dùng vừa mở app thành công, backend còn phải kiểm:

- Người dùng có quyền sửa phiếu thuộc kho này không?
- Phiếu còn ở trạng thái được sửa không?
- Session có còn hiệu lực và chưa bị revoke không?
- Hành động có đòi hỏi MFA/step-up gần đây không?
- Revision, idempotency key và các điều kiện nghiệp vụ đã hợp lệ chưa?

**Authentication (xác thực danh tính), authorization (ủy quyền) và local unlock (mở khóa cục bộ)** là ba trách nhiệm khác nhau. Không lấy màu xanh của một hộp thoại sinh trắc học để thay thế một trong hai quyết định phía server.

### 2.4. Bảng phân biệt các thao tác gần nhau

| Thao tác | Dữ liệu đầu vào | Thành phần có thẩm quyền | Kết quả |
| --- | --- | --- | --- |
| Đăng nhập tài khoản | Luồng OAuth/OIDC, thông tin nhà cung cấp danh tính, MFA nếu có. | Identity Provider / backend theo hợp đồng. | Session/access token hợp lệ theo chính sách. |
| Mở khóa lại UI | Sinh trắc học hoặc mã khóa thiết bị. | Hệ điều hành ở mức local; app quyết định UI. | Cho xem một phần tài nguyên local nếu đủ điều kiện; không tự gia hạn quyền server. |
| Mở khóa khóa mật mã | Prompt gắn với private key/Keychain item. | Hệ điều hành/secure key store bảo vệ thao tác khóa. | Sử dụng khóa hoặc đọc item theo access control. |
| Làm mới token | Refresh token/session bảo vệ phù hợp. | Authorization server. | Token mới hoặc từ chối/thu hồi. |
| Xác thực lại hành động nhạy cảm | Policy step-up/MFA, challenge nếu có. | IdP/backend, có thể kiểm chứng bằng chứng mật mã. | Cho phép hoặc từ chối hành động có ràng buộc. |
| Passkey | WebAuthn/FIDO2 challenge, credential public/private key. | Authenticator tạo chữ ký; server xác minh challenge + credential. | Xác thực với máy chủ dựa trên khóa công khai, có thể yêu cầu user verification. |
| Kiểm tra quyền kho | Session, claims, role và trạng thái nghiệp vụ. | Backend. | Cho phép/từ chối API. |

## 3. Mô hình đe dọa trước khi chọn phương thức

Không thể nói “bật Face ID là an toàn hơn” nếu chưa biết ta bảo vệ cái gì và khỏi đối thủ nào.

### 3.1. Tài sản cần bảo vệ

- Access token, refresh token hoặc session cookie.
- Bản nháp phiếu kiểm kê, ảnh hiện trường và dữ liệu khách hàng lưu offline.
- Khóa mã hóa cục bộ hoặc private key cho giao thức xác thực.
- Những thao tác có hậu quả: duyệt sửa tồn kho, xác nhận giao hàng, đổi thông tin nhận tiền.
- Dữ liệu hiển thị trong app switcher, notification preview và nhiều scene.

### 3.2. Những kịch bản cần phân biệt

| Kịch bản | Sinh trắc học local giúp được gì? | Giới hạn còn lại |
| --- | --- | --- |
| Người khác cầm thiết bị đã đăng nhập nhưng đang khóa màn hình. | Tăng cản trở khi mở lại vùng dữ liệu app. | Nếu token/ảnh nằm dạng plaintext hoặc app không khóa lại, prompt không bảo vệ phần đó. |
| Thiết bị bị mở khóa bằng passcode của chủ thiết bị. | Nếu policy cho phép device credential, người biết mã có thể vượt prompt. | Phải chọn yếu tố theo rủi ro; tuyệt đối không hứa “chỉ chủ vân tay mới vào được” khi có fallback passcode. |
| Token bị lộ ra ngoài ứng dụng. | Prompt cục bộ **không thu hồi** token đã lộ. | Server phải có expiry, revocation, rotation và kiểm tra quyền; bảo vệ token khi lưu. |
| Ứng dụng bị sửa đổi hoặc request bị giả mạo. | Một biến `isBiometricPassed` không có giá trị chứng minh với server. | Cần giao thức mật mã, kiểm attestation nếu chính sách cần, TLS và server validation. |
| Người dùng bị thu hồi quyền khi offline. | Có thể mở bản nháp cục bộ theo policy. | Không được coi local unlock là quyền backend hiện hành; khi sync phải tái kiểm. |
| Dữ liệu bị nhìn thấy qua recent-app preview. | Prompt chưa chạy nên không ngăn việc xem ảnh snapshot màn hình. | Che nội dung nhạy cảm khi app inactive và quản lý window/screen capture theo OS/policy. |

**Phạm vi bảo đảm:** không thể mặc định mọi thiết bị có phần cứng sinh trắc học giống nhau. Đặc tính bảo mật phụ thuộc OS, loại cảm biến, cấp bảo đảm được nền tảng phân loại, khóa thiết bị và cấu hình chính sách. Với ứng dụng rủi ro cao, cần đánh giá mức bảo đảm, khả năng bị chiếm quyền thiết bị và phương án xác thực bổ sung.

### 3.3. Sơ đồ ranh giới tin cậy

```mermaid
flowchart TD
    U["Người dùng"] --> OS["OS biometric/device credential prompt"]
    OS --> C["Ứng dụng nhận kết quả local"]
    C --> V["Mở UI / truy cập dữ liệu được bảo vệ"]
    C --> K["Keystore / Keychain thao tác khóa"]
    K --> P["Bằng chứng mật mã nếu có giao thức"]
    P --> S["Server kiểm challenge, session, quyền"]
    T["OAuth/OIDC login + PKCE"] --> S
    S --> R["Quyết định API nghiệp vụ"]
    C -.->|Không dùng cờ local làm bằng chứng| S
```

Sơ đồ cho thấy một luồng **mở khóa cục bộ** có thể dừng tại client, còn một luồng **xác thực với server** phải đi qua cơ chế được backend tin cậy. Không tự thiết kế một protocol ký challenge từ đầu nếu đã có giải pháp chuẩn như **passkeys/WebAuthn** đáp ứng yêu cầu.

## 4. Thiết kế trải nghiệm: opt-in, fallback và recovery

### 4.1. Hỏi bật sinh trắc học sau khi đã đăng nhập thành công

Luồng gợi ý:

1. Người dùng hoàn tất đăng nhập ban đầu theo quy trình chuẩn.
2. Ứng dụng kiểm tra thiết bị có thể dùng policy local phù hợp không.
3. Giải thích **mục đích**: “Bật mở khóa nhanh trên thiết bị này?” và cho phép **Bỏ qua**.
4. Người dùng đồng ý, app cấu hình **bảo vệ tài nguyên/token/khóa** theo kiến trúc (nếu có), sau đó mới lưu lựa chọn đã bật.
5. Khi mở lại, app kiểm tra policy/phiên, gọi prompt OS đúng thời điểm cần truy cập.
6. Nếu prompt thất bại/hủy/không còn khả dụng, cung cấp đường **đăng nhập lại hoặc phương thức thay thế** phù hợp chính sách.

**Không bật sinh trắc học tự động chỉ vì thiết bị có cảm biến.** Cần sự lựa chọn có thông tin rõ ràng, và thiết kế sao cho người không có/không dùng được cảm biến vẫn có lối đăng nhập hợp lệ.

### 4.2. Fallback khác recovery

- **Fallback trong cùng lượt xác minh:** OS có thể cho dùng mã khóa thiết bị nếu prompt policy cho phép.
- **Recovery:** sinh trắc học không khả dụng, người dùng đổi điện thoại, token bị revoke hoặc Keychain/Keystore item bị invalidated; cần đăng nhập lại theo server/IdP.
- **Step-up khác local fallback:** hành động nhạy cảm do backend yêu cầu một mức bảo đảm cụ thể; OS passcode fallback có thể **không** đáp ứng cùng mức theo policy server.

Không gọi một password field tự tạo trong app là “mã khóa thiết bị”: app không nên thu thập PIN/passcode hệ điều hành. Nếu cần mật khẩu tài khoản, chuyển sang màn hình hoặc luồng đăng nhập của hệ thống danh tính theo thiết kế.

### 4.3. Quy tắc hiển thị lỗi

| Tình huống | Thông báo nên có | Hành động đề xuất |
| --- | --- | --- |
| Người dùng bấm Hủy | Không gọi đây là “lỗi bảo mật”. | Quay lại màn hình khóa; chọn Đăng nhập/Thử lại. |
| Thiết bị chưa đăng ký sinh trắc học | “Chưa thiết lập sinh trắc học trên thiết bị.” | Cho lựa chọn phương thức khác; dẫn tới Settings nếu phù hợp. |
| Thiết bị không có khả năng tương ứng | “Không hỗ trợ mở khóa nhanh bằng phương thức này.” | Duy trì đăng nhập bình thường. |
| OS tạm khóa sau nhiều lần thất bại | “Phương thức đang tạm khóa.” | Theo OS policy: thiết bị có thể yêu cầu passcode hoặc chờ; cho đường đăng nhập. |
| Đổi enrollment khiến khóa cũ không dùng được | “Cần thiết lập lại mở khóa nhanh trên thiết bị này.” | Xóa binding local lỗi thời; đăng nhập/xác minh lại. |
| Network offline | “Không thể kiểm tra phiên với máy chủ.” | Phân biệt xem dữ liệu local và thao tác cần online. |
| Server từ chối token/phiên | “Phiên đã hết hiệu lực. Vui lòng đăng nhập lại.” | Không chỉ lặp prompt sinh trắc học. |

### 4.4. Tránh prompt fatigue

Không gọi prompt mỗi lần một composable render hoặc mỗi khi một view được rebuild. Nếu cứ chuyển tab là lại hỏi, người dùng dễ nhấn xác nhận theo phản xạ. Chọn sự kiện có nghĩa:

- Mở lại vùng dữ liệu nhạy cảm sau một khoảng app không hoạt động theo policy.
- Truy cập tài nguyên cục bộ được bảo vệ khi chưa có trạng thái local unlock hợp lệ.
- Xác nhận hành động nhạy cảm nếu server/workflow yêu cầu và giao thức thực sự liên kết được hành động với xác minh.

Hãy xác định **local unlock TTL** và **server step-up TTL** riêng; chúng không tự đồng bộ với nhau.

## 5. Android: BiometricPrompt và BiometricManager

### 5.1. Các thành phần

Trên Android hiện đại, thư viện AndroidX Biometric cung cấp:

- `BiometricManager.from(context).canAuthenticate(authenticators)`: kiểm tra khả năng đáp ứng nhóm authenticators dự kiến tại thời điểm gọi.
- `BiometricPrompt`: hiển thị hộp thoại hệ thống và callback thành công/lỗi/thất bại một lần.
- `BiometricPrompt.PromptInfo.Builder`: tiêu đề, phụ đề, các phương thức được phép, nút hủy hoặc negative button theo chính sách.
- `BIOMETRIC_STRONG`, `BIOMETRIC_WEAK`, `DEVICE_CREDENTIAL`: các lựa chọn policy **không tương đương** về mức bảo đảm.
- `BiometricPrompt.CryptoObject`: liên kết xác minh với **thao tác sử dụng khóa mật mã** khi cấu hình tương thích.

Ứng dụng khai báo permission `android.permission.USE_BIOMETRIC` theo yêu cầu của API (đây không phải runtime permission xin quyền camera/vị trí). Thư viện AndroidX, cách xử lý device credential và mức tương thích với API level khác nhau tùy phiên bản; cần kiểm tài liệu của **phiên bản thư viện và minSdk cụ thể** trước khi phát hành.

### 5.2. Chọn authenticators theo mục tiêu

| Cấu hình | Ý nghĩa trải nghiệm | Khi nào cân nhắc |
| --- | --- | --- |
| `BIOMETRIC_STRONG` | Chỉ cho biometric đạt phân loại mạnh theo nền tảng. | Luồng cần yêu cầu mạnh hoặc thao tác khóa mật mã có ràng buộc. |
| `BIOMETRIC_WEAK` | Cho loại biometric được nền tảng phân loại yếu hơn. | Local gate nguy cơ thấp, tùy chính sách; không mặc định đủ cho crypto. |
| `BIOMETRIC_STRONG or DEVICE_CREDENTIAL` | Cho sinh trắc học mạnh hoặc mã khóa thiết bị theo điều kiện tương thích. | Mở khóa ứng dụng cho phép fallback device credential. |
| `BIOMETRIC_WEAK or DEVICE_CREDENTIAL` | Bao gồm fallback và biometric không nhất thiết là strong. | Chỉ khi threat model/policy chấp nhận và API version hỗ trợ đúng. |

**Không kết hợp `CryptoObject` với cấu hình yếu hoặc giả định mọi tổ hợp `DEVICE_CREDENTIAL` đều hoạt động với một khóa chỉ cho biometric trên mọi API level.** Với khóa yêu cầu BIOMETRIC_STRONG và xác thực mỗi lần, thiết kế prompt/cấp bảo đảm riêng. Khi cần bao gồm credential, phải đặt chính sách user-auth key và kiểm tra tương thích thật của OS/AndroidX.

### 5.3. Ví dụ Kotlin: local unlock bằng BiometricPrompt

```kotlin
import android.content.Context
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity

class LocalUnlockController(
    private val activity: FragmentActivity
) {
    private val allowed =
        BiometricManager.Authenticators.BIOMETRIC_STRONG or
            BiometricManager.Authenticators.DEVICE_CREDENTIAL

    fun canOfferDeviceUnlock(): Boolean =
        BiometricManager.from(activity).canAuthenticate(allowed) ==
            BiometricManager.BIOMETRIC_SUCCESS

    fun requestUnlock(
        onAccepted: () -> Unit,
        onRejected: (String) -> Unit
    ) {
        if (!canOfferDeviceUnlock()) {
            onRejected("Thiết bị chưa sẵn sàng cho mở khóa nhanh.")
            return
        }

        val prompt = BiometricPrompt(
            activity,
            ContextCompat.getMainExecutor(activity),
            object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(
                    result: BiometricPrompt.AuthenticationResult
                ) {
                    super.onAuthenticationSucceeded(result)
                    onAccepted()
                }

                override fun onAuthenticationError(
                    errorCode: Int,
                    errString: CharSequence
                ) {
                    super.onAuthenticationError(errorCode, errString)
                    // Ứng dụng thật phân loại canceled/lockout/enroll/error.
                    onRejected("Không hoàn tất được xác minh thiết bị.")
                }

                override fun onAuthenticationFailed() {
                    super.onAuthenticationFailed()
                    // Một lần so khớp không thành công, prompt có thể vẫn mở.
                    // Không kết thúc lượt xác minh tại callback này.
                }
            }
        )

        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Mở khóa ứng dụng kiểm kê")
            .setSubtitle("Xác minh bằng bảo mật thiết bị")
            .setAllowedAuthenticators(allowed)
            .build()

        // Với policy cho phép DEVICE_CREDENTIAL, không thêm
        // setNegativeButtonText(); hai lựa chọn có điều kiện loại trừ.
        prompt.authenticate(info)
    }
}
```

**Đọc đúng ví dụ:**

1. Đây là **local UI gate**, không có `CryptoObject`, không ký challenge và **không chứng minh cho server rằng đã có bước xác thực mạnh**.
2. `onAuthenticationFailed()` có thể được gọi nhiều lần khi lần thử chưa đúng; prompt thường chưa kết thúc. **Không** coi callback này như lỗi cuối cùng.
3. `onAuthenticationError()` bao gồm các trường hợp hủy và lỗi; production cần ánh xạ `errorCode` thay vì hiển thị cùng một lỗi cho tất cả.
4. `FragmentActivity` là owner của prompt. Không giữ instance `Activity` trong singleton sống lâu hoặc gọi lại prompt từ callback của màn hình đã đóng.
5. Cần xử lý lifecycle/configuration changes theo contract của AndroidX Biometric, bảo đảm không gọi `onAccepted` cho account/scene đã thay đổi.

**Quan trọng:** việc gọi `onAccepted()` trong ví dụ chỉ cho phép chuyển từ màn hình local locked sang local unlocked **theo policy ứng dụng**. Trước khi hiển thị dữ liệu nhạy cảm cần kiểm tra owner/session còn phù hợp; backend vẫn xác minh access token và quyền khi API được gọi.

### 5.4. Các kết quả từ canAuthenticate

`canAuthenticate` có thể cho biết không có phần cứng, chưa enrolled, không bảo đảm tính khả dụng hoặc trạng thái unsupported cho tổ hợp authenticators trong một số OS/library versions. Khi không trả `BIOMETRIC_SUCCESS`, app cần quyết định hiển thị CTA hợp lý (thiết lập trong Settings, dùng phương thức khác, hoặc đăng nhập lại).

**Đừng “test sensor” bằng cách tự thu ảnh khuôn mặt/vân tay.** Hệ điều hành cung cấp prompt và kết quả theo chính sách; app không quản lý template biometric thô.

## 6. Android Keystore: xác minh có gắn với khóa khác local gate

### 6.1. Vì sao một Boolean không đủ để bảo vệ khóa?

Phản mẫu:

```kotlin
// KHÔNG dùng làm chứng minh xác thực với server:
if (biometricPassed) {
    api.approveInventoryChange(documentId)
}
```

Một biến client có thể bị giả lập trên thiết bị đã bị can thiệp hoặc app bị sửa đổi; ngay cả khi không bị can thiệp, session server có thể đã bị thu hồi. Cần phân biệt:

- **UI gate:** kiểm tra local để ẩn/hiện vùng dữ liệu.
- **User-auth-bound key:** Keystore chỉ cho phép thao tác khóa sau điều kiện xác thực phù hợp.
- **Server-authenticated operation:** server kiểm thử thách và chữ ký/credential theo giao thức, rồi kiểm quyền/revision.

### 6.2. Ý tưởng về khóa gắn xác thực

Android Keystore hỗ trợ tạo khóa với các policy như `setUserAuthenticationRequired(true)` và, trên API level phù hợp, `setUserAuthenticationParameters(timeoutSeconds, authenticators)`. Với **xác thực mỗi lần sử dụng** (timeout 0) và loại xác thực hợp lệ, app có thể dùng `BiometricPrompt.CryptoObject` khi API/library hỗ trợ.

Một mô hình rút gọn:

```text
Enrollment (sau khi đã có session tin cậy):
  Tạo key pair trong Android Keystore với user-auth policy.
  Đăng ký public key với backend qua kênh xác thực được bảo vệ.

Action cần xác thực:
  Backend phát challenge ngẫu nhiên, một lần, thời hạn ngắn.
  App chuẩn bị Signature với private key được Keystore bảo vệ.
  BiometricPrompt(CryptoObject(signature)) xác minh người dùng.
  Khi thành công, dùng Signature đã được xác thực để ký challenge.
  Backend kiểm chữ ký/public key/challenge/session/action/permission.
  Backend đánh dấu challenge đã dùng, kiểm revision/idempotency.
```

Đây là **mô hình kiến trúc**, không phải lời khuyên tự tạo protocol thay WebAuthn. Nếu backend cần user verification/step-up có mức đảm bảo chuẩn, nên cân nhắc **passkey/WebAuthn hoặc SDK định danh được hỗ trợ**; việc thiết kế thủ công yêu cầu threat model, binding challenge vào transaction, chống replay và xử lý lifecycle khóa.

### 6.3. Ví dụ Kotlin: cấu hình khóa cần xác thực

```kotlin
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyPairGenerator
import java.security.spec.ECGenParameterSpec
import androidx.biometric.BiometricManager

fun createPerUseBiometricKey(alias: String) {
    require(Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
        "Ví dụ này dùng API user-auth parameters trên Android 11+."
    }
    val generator = KeyPairGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_EC, "AndroidKeyStore"
    )
    val spec = KeyGenParameterSpec.Builder(
        alias,
        KeyProperties.PURPOSE_SIGN or KeyProperties.PURPOSE_VERIFY
    )
        .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
        .setDigests(KeyProperties.DIGEST_SHA256)
        .setUserAuthenticationRequired(true)
        .setUserAuthenticationParameters(
            0,
            KeyProperties.AUTH_BIOMETRIC_STRONG
        )
        .build()

    generator.initialize(spec)
    generator.generateKeyPair()
}
```

**Giới hạn ví dụ:**

- `AUTH_BIOMETRIC_STRONG` ở trên là hằng số **của `KeyProperties`**, khác nhóm authenticators trong `BiometricManager`; import không thay thế hợp đồng.
- Ví dụ tạo key pair, **chưa** khởi tạo `Signature`, đóng gói `CryptoObject`, đăng ký public key hoặc ký challenge. Một phương thức gọi `createPerUseBiometricKey` không làm server tin cậy hơn nếu không có protocol đầy đủ.
- Với timeout 0, phải dùng cơ chế xác thực **gắn với chính key operation** theo tài liệu API; không gọi local prompt thường rồi cho rằng key chắc chắn đã được ủy quyền.
- Nếu enroll/remove biometric làm key bị vô hiệu hóa theo policy, app phải bắt trường hợp key invalidation và cho người dùng đăng nhập/thiết lập lại. Không trông chờ private key có thể export hoặc sao chép sang thiết bị khác.
- Mức **hardware-backed/StrongBox** không được giả định trên mọi thiết bị. Kiểm tra capability thực tế nếu mức bảo đảm này là yêu cầu sản phẩm.

### 6.4. Điều gì xảy ra khi sinh trắc học thay đổi?

Một thiết bị có thể được thêm/sửa thông tin sinh trắc học. Với user-auth-bound key, tùy chính sách và loại khóa, **khóa có thể bị invalidated**, khiến operation thất bại. Đừng nuốt exception rồi tạo khóa mới và tiếp tục ký dưới cùng identity mà server chưa rebind; phải có luồng **đăng nhập tin cậy → đăng ký lại public key → thu hồi binding cũ theo policy**.

Biometric enroll thay đổi cũng là lý do cần test trên thiết bị thật. Simulator/emulator hỗ trợ mô phỏng vài trạng thái prompt, nhưng không chứng minh hành vi bảo vệ khóa ở mọi phần cứng.

## 7. iOS: LocalAuthentication, Face ID và Touch ID

### 7.1. LAContext và policy

Framework **LocalAuthentication** cung cấp `LAContext` cùng các policy:

- `.deviceOwnerAuthenticationWithBiometrics`: yêu cầu xác minh bằng biometric đã cấu hình; app cần có đường fallback/recovery khi không đáp ứng được.
- `.deviceOwnerAuthentication`: cho phép hệ điều hành dùng phương thức xác minh chủ thiết bị phù hợp, **bao gồm device passcode** theo policy/khả năng thiết bị.

Ứng dụng gọi `canEvaluatePolicy` để kiểm khả dụng, rồi `evaluatePolicy` để hiển thị prompt do OS quản lý. iOS có thể cung cấp Face ID hoặc Touch ID tùy thiết bị; **app không lấy template, ảnh khuôn mặt hoặc dữ liệu fingerprint thô** từ những API này.

Nếu sử dụng Face ID, cần cấu hình **`NSFaceIDUsageDescription`** với mô tả lý do rõ ràng trong Info.plist theo yêu cầu nền tảng. Hãy kiểm tra entitlement, deployment target và thông tin privacy theo API/khả năng đang dùng; không tự nghĩ rằng mọi lời gọi LocalAuthentication cần runtime permission giống camera.

### 7.2. Ví dụ Swift: mở khóa cục bộ

```swift
import Foundation
import LocalAuthentication
import SwiftUI

enum LocalGateState {
    case locked
    case checking
    case unlocked
    case unavailable
}

@MainActor
final class LocalGateModel: ObservableObject {
    @Published private(set) var state: LocalGateState = .locked
    @Published private(set) var message: String?

    private var attempt = 0

    func requestUnlock() {
        attempt += 1
        let current = attempt
        state = .checking
        message = nil

        let context = LAContext()
        var policyError: NSError?
        let policy: LAPolicy = .deviceOwnerAuthentication

        guard context.canEvaluatePolicy(policy, error: &policyError) else {
            state = .unavailable
            message = "Thiết bị chưa sẵn sàng để mở khóa nhanh."
            return
        }

        Task { [weak self] in
            do {
                let accepted = try await context.evaluatePolicy(
                    policy,
                    localizedReason: "Mở khóa ứng dụng kiểm kê"
                )
                guard let self, self.attempt == current else { return }
                self.state = accepted ? .unlocked : .locked
            } catch {
                guard let self, self.attempt == current else { return }
                self.state = .locked
                // App thật phân loại LAError/userCancel/lockout.
                self.message = "Chưa hoàn tất xác minh thiết bị."
            }
        }
    }

    func lock() {
        attempt += 1
        state = .locked
        message = nil
    }
}
```

**Đọc đúng ví dụ:** `context.evaluatePolicy` có async overload trên những SDK/OS phù hợp; cần xác minh deployment target và Swift/Xcode version của dự án. `Task` tạo trong `@MainActor` model thừa hưởng context thích hợp để cập nhật `@Published`; `await` không yêu cầu main thread đứng chờ người dùng tương tác với hộp thoại. `attempt` bảo vệ trước response cũ sau `lock()` hoặc lượt unlock mới.

**Chưa được phép suy ra:** việc `state == .unlocked` là bằng chứng ký challenge/đủ điều kiện thực hiện API nhạy cảm. Ví dụ chỉ biểu diễn **local gate**, không mở khóa một Keychain item thật. Bất kỳ tài nguyên cần bảo vệ phải dùng chính sách access control phù hợp.

### 7.3. Các trường hợp LAError cần phân loại

Các nhóm lỗi có thể bao gồm:

- `userCancel` hoặc hủy do hệ thống: quay lại trạng thái locked, không trừng phạt người dùng.
- `biometryNotAvailable`, `biometryNotEnrolled`, `biometryLockout`: thông báo và fallback theo policy.
- `passcodeNotSet` hoặc lỗi khiến policy device owner authentication không thực hiện được.
- `authenticationFailed` hoặc context invalidated: không cập nhật state thành công.
- Lỗi ngoài dự kiến: thông báo tổng quát, log an toàn mã lỗi nếu được phép.

Tên/khả năng cụ thể của `LAError.Code` và hành vi lỗi cần được đối chiếu với SDK/deployment target; đừng so text system-localized để quyết định logic. Một prompt có thể kết thúc vì app chuyển nền hoặc context bị vô hiệu hóa; phải xem đây là **lifecycle event** chứ không phải tự động “mật khẩu sai”.

## 8. iOS Keychain và Secure Enclave: bảo vệ tài nguyên, không chỉ view

### 8.1. Keychain có vai trò gì?

Keychain lưu những item nhạy cảm như credential hoặc khóa với **accessibility/access control** được OS thực thi. Những lựa chọn liên quan:

- `kSecAttrAccessibleWhenUnlockedThisDeviceOnly`: item chỉ khả dụng khi thiết bị đang mở khóa, không di chuyển theo backup/sync sang thiết bị khác theo ý nghĩa ThisDeviceOnly.
- `SecAccessControlCreateWithFlags`: tạo điều kiện truy cập như `.userPresence` hoặc `.biometryCurrentSet`.
- `kSecAttrAccessControl`: gắn điều kiện truy cập vào item.
- `kSecUseAuthenticationContext`: cung cấp `LAContext` cho lời gọi Keychain tương ứng.

**Đừng nhầm Keychain và Secure Enclave.** Keychain là dịch vụ lưu bí mật; Secure Enclave có thể thực hiện thao tác mật mã cho **khóa được tạo/cấu hình phù hợp** trên thiết bị hỗ trợ. Không phải mọi item Keychain đều là private key trong Secure Enclave.

### 8.2. userPresence và biometryCurrentSet khác nhau

| Access control | Ý nghĩa khái quát | Hệ quả thiết kế |
| --- | --- | --- |
| `.userPresence` | Yêu cầu xác minh chủ thiết bị bằng phương thức OS cho phép, có thể bao gồm passcode. | Thích hợp khi sản phẩm cho phép đường dự phòng theo OS. |
| `.biometryAny` | Yêu cầu biometry nhưng không ràng buộc chặt tập enrollment hiện hành theo cùng cách như CurrentSet. | Cân nhắc threat model khi enrollment thay đổi. |
| `.biometryCurrentSet` | Chỉ cho phép khi biometric set vẫn là tập đã có lúc tạo item. | Tăng khả năng phát hiện thay đổi enrollment, có thể khiến item không thể truy cập; phải có recovery. |

**Không suy ra `.biometryCurrentSet` đồng nghĩa phải có Face ID**: trên thiết bị phù hợp có thể là Touch ID. Và nếu muốn cho passcode fallback, phải thiết kế access control tương ứng; không mặc định rằng một item bị buộc vào current biometric set luôn có thể mở bằng passcode.

### 8.3. Ví dụ Swift: lưu một khóa phiên cục bộ có access control

```swift
import Foundation
import Security

enum KeychainWriteError: Error {
    case cannotCreateAccessControl
    case unhandledStatus(OSStatus)
}

func storeProtectedSecret(
    data: Data,
    account: String
) throws {
    var error: Unmanaged<CFError>?
    guard let control = SecAccessControlCreateWithFlags(
        nil,
        kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
        .biometryCurrentSet,
        &error
    ) else {
        throw KeychainWriteError.cannotCreateAccessControl
    }

    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.inventory.local-gate",
        kSecAttrAccount as String: account,
        kSecValueData as String: data,
        kSecAttrAccessControl as String: control
    ]

    let status = SecItemAdd(query as CFDictionary, nil)
    guard status == errSecSuccess else {
        throw KeychainWriteError.unhandledStatus(status)
    }
}
```

**Phạm vi ví dụ:** đây là một thao tác **thêm mới** item Keychain giả định. Nó không xử lý item đã tồn tại (`errSecDuplicateItem`), update, delete, đọc item hoặc lifecycle access token thật; đó là trách nhiệm của repository bảo mật. Không dùng literal `com.example...` làm service identifier production. Chọn `.biometryCurrentSet` trong bài để minh họa một lựa chọn **khắt khe**, có thể gây mất khả năng truy cập sau khi thay enrollment; nếu cần fallback, phải thay policy theo threat model.

### 8.4. Đọc item cần đúng context, không dùng Boolean trước đó

Để truy cập item, app thường truy vấn bằng `SecItemCopyMatching` với service/account thích hợp, `kSecReturnData=true` và (nếu cần) `kSecUseAuthenticationContext`. OS thực thi access control được gắn vào item tại thời điểm truy cập; không chỉ dựa vào biến `unlocked=true` của view.

Phải xử lý `errSecItemNotFound`, `errSecAuthFailed`, hủy xác minh, item không còn truy cập được sau thay enrollment, máy bị khóa hoặc app bị gỡ/cài lại. Không log data trả về từ Keychain, không fallback bằng cách lưu bản plaintext vào `UserDefaults`.

### 8.5. Khi nào cần Secure Enclave key?

Nếu backend đòi **chữ ký của private key được bảo vệ trên thiết bị**, có thể dùng khóa có thuộc tính phù hợp và (trên thiết bị hỗ trợ) Secure Enclave. Điều này khác việc lưu một chuỗi refresh token trong Keychain. Việc tạo key pair, đăng ký public key với server, challenge freshness, chống replay, khôi phục khi mất khóa và xác minh quyền tạo thành **một protocol đầy đủ**.

**Cẩn trọng:** giải pháp mật mã tự xây có thể thiếu transaction binding hoặc bảo đảm mà sản phẩm cần. Với xác thực server hiện đại, ưu tiên **WebAuthn/passkeys hoặc giải pháp IdP tiêu chuẩn** khi đáp ứng yêu cầu.

## 9. Passkeys/WebAuthn: khi sinh trắc học tham gia xác thực máy chủ

### 9.1. Vì sao passkey không giống một local biometric prompt?

Một passkey là một **credential khóa công khai** theo mô hình FIDO2/WebAuthn. Khi đăng ký, authenticator tạo một cặp khóa gắn với relying party; server giữ public key/credential metadata. Khi xác thực, server gửi **challenge** và authenticator tạo assertion có chữ ký để server kiểm.

Sinh trắc học hoặc mã khóa thiết bị có thể được dùng để **user verification** tại authenticator. Điều quan trọng là **server xác minh bằng chứng khóa mật mã và thuộc tính user verification theo policy**, chứ không tin vào biến `biometricSucceeded` do app tự gửi.

Không phải mọi passkey assertion đều chứng minh **chính một vân tay/Face ID cụ thể** đã được sử dụng. Authenticator có thể đáp ứng yêu cầu xác minh người dùng bằng phương thức khác được hỗ trợ, chẳng hạn mã thiết bị. Giao diện và chính sách backend phải diễn đạt đúng mức đảm bảo.

### 9.2. So sánh local unlock, user-auth-bound key và passkey

| Tiêu chí | Local biometric prompt | Khóa local gắn user authentication | Passkey/WebAuthn |
| --- | --- | --- | --- |
| Chứng thực chủ yếu ở đâu? | OS của thiết bị. | OS/secure key store bảo vệ key operation. | Authenticator tạo chữ ký; server xác minh WebAuthn. |
| Server nhận bằng chứng có thể kiểm chứng? | **Không**, nếu chỉ có callback success. | Có thể, nếu thiết kế protocol challenge-sign-verify đúng. | **Có** theo giao thức WebAuthn. |
| Lưu trên thiết bị gì? | Không bắt buộc có key riêng. | Key và access policy. | Credential private key do authenticator quản lý. |
| Dùng được để mở lại UI nhanh? | Có, nếu chính sách cho phép. | Có thể cho một tài nguyên/khóa cụ thể. | Có thể là một phương thức đăng nhập/xác thực, nhưng không chỉ là “ẩn màn hình”. |
| Có hỗ trợ đồng bộ/cross-device? | Theo enrollment/OS của thiết bị; không được copy dữ liệu biometric. | Phụ thuộc loại key, thường không xuất private key bảo vệ. | Passkey có thể đồng bộ hoặc device-bound tùy nhà cung cấp/credential; server phải theo chính sách. |
| Mục tiêu phù hợp | Tiện lợi ở mức local. | Bảo vệ bí mật/chứng minh sở hữu key nếu protocol cho phép. | Đăng nhập chống phishing theo WebAuthn và user verification tùy policy. |

### 9.3. Quy trình passkey ở mức kiến trúc

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as Android/iOS app
    participant OS as Platform authenticator
    participant S as Relying party / Backend
    App->>S: Xin registration/authentication options
    S-->>App: RP ID + challenge + policy
    App->>OS: Credential Manager / AuthenticationServices
    OS->>U: Xác minh người dùng theo OS/policy
    U-->>OS: Chấp nhận hoặc hủy
    OS-->>App: Public-key credential/assertion
    App->>S: Gửi response có chữ ký/challenge
    S->>S: Kiểm RP ID, origin, challenge, chữ ký, UV, account
    S-->>App: Session hoặc lỗi
```

**Những kiểm tra quan trọng ở server:** challenge có độ ngẫu nhiên và thời hạn phù hợp, chỉ dùng một lần hoặc theo anti-replay policy; đúng relying party ID/origin, đúng credential public key/ID, signature, cờ User Presence/User Verification theo yêu cầu, state tài khoản và chính sách thu hồi. Một JSON chứa credential mà **không được server kiểm chữ ký** cũng không đủ.

### 9.4. API native và phạm vi tích hợp

Trên Android hiện đại, có thể sử dụng **Credential Manager** để tích hợp passkeys (cùng các loại credential được hỗ trợ), thay vì tự giả lập một form biometric + password. Trên iOS, sử dụng **AuthenticationServices** cho passkeys/public-key credentials và cấu hình ứng dụng/liên kết miền theo yêu cầu của relying party.

SDK, dependency, minimum OS version, Digital Asset Links/Associated Domains, RP ID và các lựa chọn UX tùy release. Trước khi triển khai cần kiểm hợp đồng API ở phiên bản đang dùng. Một màn hình demo thành công trên simulator **không chứng minh** thiết lập tên miền, đồng bộ passkey, recovery và đăng nhập cross-device đã đúng trên production.

### 9.5. Khi nào **không** dùng passkey để thay local gate?

Nếu yêu cầu chỉ là “che danh sách phiếu cho tới khi nhân viên xác minh thiết bị đã mở”, gọi một vòng WebAuthn tới server **mỗi lần mở tab** có thể không cần thiết. Nếu yêu cầu là “xác thực danh tính với backend không dùng mật khẩu” hoặc “step-up phải có bằng chứng mật mã”, chỉ gọi prompt local **không đủ**. Chọn giải pháp theo **ranh giới tin cậy**, không theo tên tính năng “Face ID”.

## 10. Gắn sinh trắc học vào luồng đăng nhập và phiên chuẩn

### 10.1. Đăng nhập lần đầu không phải là mở khóa cục bộ

Với ứng dụng di động có backend, một lựa chọn phổ biến là **Authorization Code + PKCE** trong OAuth/OIDC, dùng hệ thống đăng nhập/IdP có uy tín:

1. App bắt đầu luồng đăng nhập và tạo `code_verifier`, `code_challenge`, `state`; dùng `nonce` theo luồng OIDC và yêu cầu thực tế.
2. Chuyển đến **browser/system authorization session** được nền tảng hỗ trợ, không tự nhúng password form của IdP vào một WebView không được khuyến nghị.
3. Người dùng đăng nhập và đáp ứng MFA nếu được yêu cầu.
4. App nhận authorization code qua redirect đã đăng ký; kiểm `state` và các điều kiện cần thiết.
5. Đổi code lấy token qua token endpoint với `code_verifier`, kiểm validation của OIDC ID token khi sử dụng.
6. Lưu token theo policy (bảo vệ trong Keychain/Keystore-backed solution phù hợp, không đặt trong plaintext preferences).
7. **Sau khi** đã có session tin cậy, người dùng có thể chọn bật mở khóa local bằng biometric/device credential.

`PKCE` giảm nguy cơ một authorization code bị chặn được đổi lấy token mà không có verifier; **không thay thế** TLS, state/nonce checks, redirect URI policy, token audience/scope validation và bảo vệ phiên phía server.

### 10.2. Sơ đồ hai đường đi

```mermaid
flowchart TD
    A["Mở ứng dụng"] --> B{"Có session local?"}
    B -->|Không| C["Đăng nhập IdP qua OAuth/OIDC + PKCE"]
    C --> D["Backend/IdP cấp phiên hợp lệ"]
    B -->|Có| E{"Đang local-locked?"}
    E -->|Không| F["Hiển thị nội dung được phép"]
    E -->|Có| G["OS biometric/device credential prompt"]
    G -->|Thành công| H["Mở tài nguyên local theo policy"]
    G -->|Hủy/không khả dụng| I["Fallback hoặc đăng nhập lại"]
    D --> F
    H --> J{"Session server vẫn hợp lệ?"}
    J -->|Có khi truy cập API| F
    J -->|Không / chưa thể kiểm| K["Online reauth hoặc offline-limited state"]
    F --> L["API có quyền + phiên + revision"]
```

**Phân biệt rõ trạng thái `offline-limited`:** người dùng có thể được phép xem nháp đã lưu trên thiết bị theo chính sách, nhưng không có cơ sở khẳng định quyền mới nhất của backend. Không tự đổi `serverSessionValid=true` chỉ vì bước sinh trắc học thành công.

### 10.3. Refresh token phải có chính sách riêng

Refresh token là một bí mật có giá trị cao, thường sống dài hơn access token. Khi dùng phương thức “Mở nhanh”, có ít nhất hai lựa chọn kiến trúc:

1. **Local gate chỉ bảo vệ UX:** token đã lưu bằng cơ chế OS phù hợp, app hỏi local unlock khi mở vùng UI; session vẫn cần refresh/validation với server.
2. **Bảo vệ truy cập credential bằng xác minh người dùng:** item/khóa bảo vệ với Keychain access control hoặc Keystore authorization policy, khiến thao tác truy cập thực sự cần xác minh. Điều này có thể tác động UX của refresh **tự động chạy nền**, vì không phải lúc nào OS cũng cho hiện prompt.

**Không nên đồng thời đòi refresh token luôn phải bật prompt và kỳ vọng background sync sẽ âm thầm làm mới phiên ở mọi thời điểm.** Hai mong muốn có thể mâu thuẫn; giải pháp có thể yêu cầu phân tách phạm vi token, dùng short-lived operations phù hợp, giảm quyền tác vụ nền hoặc chỉ đồng bộ khi người dùng xác thực lại. Quyết định phải qua đánh giá rủi ro, không âm thầm lưu thêm một bản refresh token không được bảo vệ để “fix background”.

### 10.4. Refresh token rotation và concurrent 401

Nếu ba API cùng nhận 401 do access token hết hạn, app không nên thực hiện ba lượt refresh không phối hợp, nhất là khi IdP dùng refresh token rotation.

```text
GET A -> 401
GET B -> 401       Auth coordinator: single-flight refresh
GET C -> 401
                   -> token mới (hoặc reauth)
                   -> retry có giới hạn với token mới
```

Khi người dùng logout/đổi tài khoản giữa lúc refresh, **không được áp token kết quả của account cũ** lên phiên hiện tại. Dùng **account/session generation** và nơi sở hữu duy nhất state xác thực. Đừng retry 401 vô hạn hoặc refresh 403 (thiếu quyền) theo cùng quy tắc.

## 11. Đăng nhập, mở khóa UI và thời hạn phiên

### 11.1. Bốn loại thời hạn

| Loại | Ví dụ | Ai quyết định? |
| --- | --- | --- |
| **Local unlock duration** | App cho xem dữ liệu sau khi vượt prompt, rồi khóa lại sau một khoảng không hoạt động. | Client policy dựa trên rủi ro, OS/lifecycle. |
| **Access token expiry** | API token hết hiệu lực sau thời gian được IdP cấp. | Authorization server/backend. |
| **Refresh/session validity** | Phiên có thể refresh đến khi hết hạn/revoke hoặc cần MFA lại. | IdP/backend theo security policy. |
| **Step-up freshness** | Hành động nhạy cảm cần chứng cứ xác thực vừa diễn ra trong một khoảng hợp lệ. | Backend/IdP với policy ứng dụng. |

Không có quan hệ đẳng thức mặc định. Một lần local unlock mới **không làm mới access token**, và một access token còn hạn **không tự có nghĩa local gate phải mở vĩnh viễn**.

### 11.2. Khi nào khóa lại màn hình?

Ứng dụng có thể dùng kết hợp:

- Scene/Activity chuyển background đủ lâu theo policy.
- Người dùng bấm “Khóa ngay”.
- Session/account thay đổi hoặc logout.
- OS/device bị khóa, app bị tắt/mở lại hoặc dữ liệu nhạy cảm được yêu cầu.
- Tác vụ nhạy cảm cần step-up riêng, dù app vẫn đang mở.

**Không dựa duy nhất vào `onPause` hoặc `scenePhase == .inactive` để suy ra người dùng đã khóa điện thoại.** App có thể tạm inactive vì system dialog, cuộc gọi hoặc chuyển app. Định nghĩa rõ policy và kiểm tra thời điểm foreground/scene active, dùng clock/monotonic time phù hợp cho thời gian trôi nếu chỉ kiểm local UX. Quyền server vẫn được quyết định ở backend.

### 11.3. State machine phân biệt local lock và server session

```mermaid
stateDiagram-v2
    [*] --> SignedOut
    SignedOut --> SignedInLocalLocked: OIDC login thành công
    SignedInLocalLocked --> Unlocking: Bấm Mở khóa nhanh
    Unlocking --> SignedInUnlocked: OS xác minh local
    Unlocking --> SignedInLocalLocked: Hủy hoặc lỗi
    SignedInUnlocked --> SignedInLocalLocked: App lock theo policy
    SignedInUnlocked --> ReauthRequired: Server token/session hết hạn
    SignedInLocalLocked --> ReauthRequired: Không còn session server hợp lệ
    ReauthRequired --> SignedInUnlocked: Đăng nhập lại + local policy
    SignedInUnlocked --> SignedOut: Logout/revoke
    SignedInLocalLocked --> SignedOut: Logout
```

Đây là sơ đồ đơn giản hóa. Sản phẩm thật có thể dùng **hai state machine trực giao**: `LocalGateState` và `ServerSessionState`. Việc phân tách giúp không đồng nhất “mở khóa UI” với “đã được server chấp nhận”.

## 12. Step-up cho thao tác nhạy cảm: xác nhận cái gì, ở đâu?

### 12.1. Đừng dùng hộp thoại chung như chữ ký giao dịch

Nhân viên bấm “Duyệt điều chỉnh tồn kho 500 sản phẩm tại kho WH-01”. Sau khi app hiện BiometricPrompt và nhận success, code sau là **thiếu bằng chứng backend**:

```text
if localBiometricPromptSucceeded:
    send POST /approve
    body: { approved: true, biometric: true }
```

Server không thể dựa vào `biometric: true` để chứng minh prompt thực sự diễn ra, xác minh ai, có liên kết với số lượng 500 hay không hoặc có bị replay không.

### 12.2. Hai chiến lược step-up

**Chiến lược A — Reauthentication do IdP/backend quản lý:** server yêu cầu xác thực lại với mức bảo đảm cụ thể, app mở flow được IdP hỗ trợ (có thể là passkey/MFA) và server xác minh freshness/assurance. Đây thường là đường ít rủi ro hơn khi tổ chức đã có hạ tầng định danh.

**Chiến lược B — Proof-of-possession bằng khóa bảo vệ:** server đăng ký public key đáng tin cậy, phát challenge ràng buộc với user/session/action, key operation yêu cầu user verification, app ký challenge, server kiểm chữ ký/challenge/nonce/expiry/transaction binding trước khi commit. Chỉ triển khai theo chuẩn/giao thức đã được review kỹ.

### 12.3. Ví dụ challenge có ràng buộc hành động

```json
{
  "challengeId": "CH-202",
  "nonce": "server-generated-unpredictable-value",
  "accountId": "EMP-17",
  "documentId": "DOC-101",
  "action": "APPROVE_ADJUSTMENT",
  "quantity": 500,
  "expectedRevision": 8,
  "expiresAt": "2027-01-01T10:01:00Z"
}
```

Tất cả ID, giá trị và thời gian là **dữ liệu minh họa**. Challenge trong sản phẩm cần **entropy đủ mạnh**, chống dùng lại, canonical representation của dữ liệu ký, liên kết đúng tài khoản/tenant/session và có chính sách expiry/clock. Nếu người dùng sửa quantity từ 500 thành 600 sau prompt, **không tái dùng bằng chứng cũ** cho payload mới.

### 12.4. Server có trách nhiệm kiểm chứng cuối cùng

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as App / Device
    participant IdP as IdP / Key Authenticator
    participant S as Server
    U->>App: Duyệt điều chỉnh DOC-101
    App->>S: Xin yêu cầu step-up
    S-->>App: Policy + challenge/reauth context
    App->>IdP: Reauth/passkey hoặc key-backed prompt
    IdP-->>App: Kết quả xác thực có thể kiểm
    App->>S: Proof/token + action + revision/idempotency
    S->>S: Xác minh freshness, account, quyền, replay, revision
    S-->>App: ACK hoặc lỗi có cấu trúc
```

**Không đồng nhất một prompt hoàn thành với một giao dịch đã duyệt.** Có thể bị từ chối vì quyền kho, phiếu đã khóa hoặc revision không còn đúng; UI phải hiển thị rejection và giữ nháp/ảnh phù hợp, không tự gắn trạng thái APPROVED.

## 13. Offline-first: sinh trắc học hỗ trợ xem nháp, không tạo quyền mới

### 13.1. Những việc có thể và không thể làm khi offline

| Tình huống | Có thể cho phép | Không được khẳng định |
| --- | --- | --- |
| Thiết bị không có mạng nhưng đã có nháp mã hóa/được bảo vệ cục bộ. | OS xác minh local để truy cập dữ liệu theo policy. | Phiên server vẫn hợp lệ hoặc quyền kho chưa bị thu hồi. |
| Nhân viên tạo bản nháp phiếu. | Lưu transaction DB/outbox theo chính sách. | Phiếu đã được backend kiểm tra/chấp nhận. |
| Duyệt giao dịch yêu cầu server step-up. | Có thể lưu yêu cầu ở trạng thái pending nếu sản phẩm cho phép. | Giao dịch đã được duyệt chỉ vì prompt local thành công. |
| Token hết hạn khi offline. | Hiển thị nháp local nếu vẫn thỏa local policy. | Có thể gọi API đã được cấp quyền khi chưa có reauth. |
| Thiết bị bị thay enrollment sinh trắc học. | Yêu cầu thiết lập lại mở khóa nhanh/đăng nhập lại. | Có thể lặng lẽ thay khóa và bảo toàn danh tính server cũ. |

### 13.2. Mô hình outbox sau xác minh local

```text
Đăng nhập online -> server session hợp lệ
User bật local unlock -> OS/key protection theo policy

Offline:
  User unlock local -> xem/sửa nháp được phép
  User lưu -> DB transaction: document + outbox + operationId
  UI: "Đã lưu trên thiết bị · Chờ máy chủ xác nhận"

Online:
  Sync worker xác minh session/quyền theo chính sách
  Server kiểm validation, version, idempotency, step-up nếu yêu cầu
  ACK -> repository cập nhật SYNCED
  Reject -> NEEDS_CORRECTION hoặc REAUTH_REQUIRED
```

**Một câu hỏi thiết kế khó:** nếu refresh token chỉ được dùng sau prompt biometric, worker nền không thể giả định người dùng sẽ thấy prompt khi OS cho lịch chạy. Có thể phải **giới hạn background sync**, yêu cầu mở ứng dụng và xác minh lại, hoặc thiết kế cơ chế credential riêng phù hợp rủi ro và chính sách IdP. Không lưu một bản token “bỏ qua biometric” trong preferences như giải pháp tắt.

### 13.3. Quyền được thu hồi khi thiết bị offline

Một nhân viên có thể bị thu hồi quyền kho vào lúc thiết bị offline. Local unlock chỉ chứng minh điều kiện trên **thiết bị**, không cập nhật được server authorization. Khi gửi lại, backend từ chối yêu cầu không còn quyền; client:

1. Giữ dữ liệu đã nhập theo chính sách retention và tài khoản.
2. Không báo đã duyệt/đồng bộ thành công.
3. Hiển thị lý do quyền không đủ, phương án liên hệ quản trị hoặc export theo policy.
4. Không retry vô hạn cùng payload nếu server đã từ chối vì quyền.

### 13.4. Nhiều tài khoản trên một thiết bị

Nếu app cho chuyển tài khoản A → B, kho nháp/ảnh/token/khóa cần được **tách theo account/tenant**, và local unlock của A không tự cho phép đọc dữ liệu của B. Một callback unlock A đến muộn sau khi đã chuyển B phải bị bỏ qua bằng session generation. Khi logout, xóa/invalidate token và dữ liệu cần hủy theo chính sách; không xóa nhầm nháp được phép lưu/khôi phục trước khi người dùng được thông báo.

## 14. Vòng đời Android/iOS, callback muộn và nhiều cửa sổ

### 14.1. Tại sao lifecycle quan trọng với prompt?

Một prompt có thể vẫn đang mở khi:

- Android Activity bị recreate do rotation hoặc thay đổi cấu hình.
- Người dùng nhận cuộc gọi, ứng dụng vào background.
- iOS scene chuyển từ active sang inactive và quay lại.
- Người dùng chuyển tài khoản trong một scene khác.
- Hệ điều hành hủy prompt, khóa thiết bị hoặc cần nhập passcode.
- Network request của màn hình trước hoàn tất trong lúc đang prompt.

Do đó, không dùng một biến toàn cục `biometricApproved=true` không có owner/expiry rồi cho mọi màn hình quyền truy cập.

### 14.2. Tách state theo đúng owner

| State | Chủ sở hữu đề xuất | Vòng đời |
| --- | --- | --- |
| Prompt currently shown | Activity/Fragment hoặc scene/controller thích hợp. | Tạm thời theo interaction. |
| Local gate locked/unlocked | Session/scene presentation owner theo policy. | Bị invalidated khi khóa/logout/account change. |
| Server session/auth state | Auth manager/repository tập trung. | Theo tài khoản, token, revocation và expiry. |
| Keychain/Keystore resource | Security storage service. | Theo access control và user enrollment/device. |
| Pending business operation | Repository + DB/outbox bền vững. | Không phụ thuộc prompt/view còn sống. |
| Step-up approval/challenge | Backend và challenge/attempt owner. | Thời gian ngắn, chỉ đúng action/snapshot. |

Nếu iPad có nhiều scene, scene A đang mở prompt trong khi scene B logout, khi A nhận callback success **không được phục hồi phiên cũ**. Luồng UI phải kiểm lại `sessionGeneration`, `accountId` và owner trước khi chấp nhận.

### 14.3. Phác họa guard chống callback cũ

```kotlin
data class UnlockAttempt(
    val id: Long,
    val accountId: String,
    val sessionEpoch: Long
)

fun shouldAcceptUnlock(
    result: UnlockAttempt,
    latest: UnlockAttempt?,
    activeAccount: String,
    activeEpoch: Long
): Boolean =
    latest == result &&
        result.accountId == activeAccount &&
        result.sessionEpoch == activeEpoch
```

Đây là **pure predicate** để dạy việc so identity, không phải trình xác thực. `accountId` lấy từ auth manager, không phải một string do callback biometric tạo ra. `sessionEpoch` phải tăng theo logout/relogin/account switch; kiểm tra này chỉ ngăn stale UI callback, **không** thay validation token phía server.

### 14.4. Đừng trông chờ process death chạy cleanup

Khi OS chấm dứt tiến trình, `onDestroy`/`deinit` không phải lúc nào cũng được gọi theo đường ứng dụng dự kiến. Vì vậy:

- Nháp/ảnh/outbox phải được lưu bền theo policy trước khi thông báo đã lưu.
- “Local unlocked” là trạng thái nhạy cảm cần có chiến lược **khôi phục mặc định là locked** sau process restart khi thích hợp.
- Không lưu boolean unlock bền vững không có hiệu lực thực sự trong preferences rồi tự bỏ qua prompt sau restart.
- Token/keys được quản lý bởi Keychain/Keystore access control, không chỉ có một điều kiện UI.

## 15. Lỗi, khóa xác minh và thao tác phục hồi

### 15.1. State machine rõ ràng cho local gate

```mermaid
stateDiagram-v2
    [*] --> Locked
    Locked --> CheckingAvailability: User chọn mở nhanh
    CheckingAvailability --> Prompting: Device đủ điều kiện
    CheckingAvailability --> Unavailable: Không đủ điều kiện
    Prompting --> UnlockedLocal: OS xác minh thành công
    Prompting --> Locked: Hủy
    Prompting --> TemporarilyLocked: Quá số lần thử / OS lockout
    Prompting --> Locked: Lỗi không thể xác minh
    UnlockedLocal --> Locked: Idle/background/logout theo policy
    Unavailable --> Recovery: Đăng nhập/thiết lập lại
    TemporarilyLocked --> Recovery: Device credential/reauth theo policy
    Recovery --> Locked: Khôi phục thành công
```

Một state `UnlockedLocal` **chỉ mô tả local gate**; server session có thể đã hết hạn. Khi nhận 401/revocation, phải cập nhật auth state độc lập và yêu cầu đăng nhập lại trước API protected.

### 15.2. Android callback: error khác failed

**`onAuthenticationFailed()`:** một lần so khớp không đạt, prompt có thể tiếp tục. Không tạo vòng lặp gọi lại `authenticate()` từ callback này.

**`onAuthenticationError(code, message)`:** luồng prompt kết thúc vì hủy/khóa/lỗi khác. Client nên phân loại error code vào cancellation, lockout, hardware unavailable, no enrollment và fallback. Đừng log `errString` có thông tin người dùng hoặc phụ thuộc text địa phương hóa để ra quyết định.

**`onAuthenticationSucceeded()`:** chỉ áp cho attempt còn phù hợp context; nếu dùng CryptoObject, dùng chính key operation được prompt ủy quyền, không thay bằng một boolean lưu lâu.

### 15.3. iOS LocalAuthentication và Keychain errors

`LAError` phản ánh tình trạng đánh giá policy; `OSStatus` từ Keychain phản ánh truy cập item. Hai nhóm lỗi **khác tầng**, ví dụ:

| Tình huống | Tầng | Hành động |
| --- | --- | --- |
| User cancel prompt | LocalAuthentication. | Quay lại màn hình khóa, không hiện “sai mật khẩu”. |
| Biometry not enrolled | LocalAuthentication/capability. | Mời thiết lập trong Settings hoặc dùng login khác. |
| Biometry lockout | LocalAuthentication. | Theo hướng dẫn OS; thiết bị có thể cần passcode hoặc đăng nhập lại. |
| Keychain item not found | Security storage. | Kiểm enrollment/binding; khôi phục có kiểm tra auth. |
| Keychain auth failed | Security storage/access control. | Không đọc plaintext fallback; cho phương thức hợp lệ khác. |
| Token revoked/expired | Backend/IdP. | Đăng nhập/refresh theo policy, không chỉ lặp prompt. |
| Không có mạng | Transport. | Giới hạn vào dữ liệu local được phép; không báo phiên server còn hiệu lực. |

### 15.4. Không tự quản lý số lần thử biometric

OS quản lý giới hạn thử, tạm khóa và cơ chế xác minh thiết bị. App không cần và **không nên** tự lấy kết quả “khớp 70%” hoặc tự tạo cơ chế nhận diện mặt từ camera để thay platform authenticator. Với sản phẩm cần chính sách bảo mật bổ sung, triển khai tại IdP/server ở tầng xác thực/ủy quyền phù hợp.

## 16. Quyền riêng tư, trợ năng và thiết kế nhất quán

### 16.1. Chỉ thu thập dữ liệu thật sự cần

Với BiometricPrompt và LocalAuthentication, app nhận **outcome**, không nhận biometric template của hệ điều hành. Vì vậy:

- Không xây luồng thu hình khuôn mặt qua camera để “so Face ID của app” trừ khi sản phẩm có một use case nhận diện riêng, được thẩm định pháp lý/bảo mật và có cơ sở xử lý dữ liệu phù hợp.
- Không gửi trạng thái “người dùng dùng ngón tay nào” hoặc nội dung suy đoán từ biometrics lên analytics.
- Đối với số liệu vận hành, ghi nhận **attempt ID ngẫu nhiên**, loại kết quả (success/cancel/lockout/unavailable), thời gian và platform ở mức cần thiết; giới hạn retention.
- Không log access token, refresh token, Keychain data, private key, ảnh hiện trường hay mẫu nhận dạng.
- Bảo vệ recent-app snapshot và notification preview nếu chứa dữ liệu cá nhân/kinh doanh nhạy cảm.

**Không cố suy luận danh tính sinh học từ callback:** API xác minh chủ thiết bị theo phương thức OS cho phép, không xác minh “nhân viên có mã số EMP-17 đang đứng trước máy” nếu thiết bị đăng ký nhiều người hoặc biết passcode. Ràng buộc tài khoản doanh nghiệp vẫn đến từ hệ thống danh tính.

### 16.2. Quyền lựa chọn của người dùng

Một luồng có chất lượng cần:

1. Nêu lợi ích thực tế: “Mở lại ứng dụng mà không cần lặp quy trình đăng nhập nếu phiên còn hợp lệ”.
2. Nêu giới hạn: “Ứng dụng không lưu ảnh vân tay/khuôn mặt”.
3. Cho phép **Bật sau**, **Tắt mở khóa nhanh**, hoặc **Đăng nhập bằng phương thức khác** phù hợp chính sách.
4. Khi user tắt, thu hồi binding/đường mở local đúng thiết kế; nếu có key pair đăng ký với server, xử lý unregister/revocation theo protocol chứ không chỉ xóa toggle UI.
5. Không buộc người dùng sử dụng cảm biến mà họ không có khả năng sử dụng, trừ khi môi trường/đơn vị thực sự có một chính sách xác thực bắt buộc và phương án thay thế tương đương.

### 16.3. Accessibility

| Vấn đề | Android | iOS | Cách kiểm |
| --- | --- | --- | --- |
| Nút bắt đầu mở khóa | Compose semantics/Views accessibility label. | SwiftUI accessibility label/hint. | TalkBack/VoiceOver đọc “Mở khóa bằng bảo mật thiết bị”. |
| Prompt hệ thống | BiometricPrompt do OS quản lý. | LAContext prompt do OS quản lý. | Không phủ custom overlay cản thao tác. |
| Hủy prompt | Quay lại nội dung không nhạy cảm. | Tương tự. | Người dùng vẫn chọn lại được bằng bàn phím/trợ năng. |
| Thông báo lỗi | Văn bản có ngữ nghĩa, không chỉ màu. | Dynamic Type và VoiceOver. | Font lớn vẫn không che nút Đăng nhập. |
| Timeout/recovery | CTA rõ và có thể focus. | Focus/announcement phù hợp. | Không tự lặp prompt khiến screen reader bị gián đoạn. |
| Biometric không khả dụng | Đường đăng nhập thay thế. | Đường đăng nhập thay thế. | Kiểm cả máy không enrolled/không sensor. |

**Đừng làm một màn hình “nhập PIN riêng của thiết bị” để tránh hệ thống prompt khó tương tác.** Mã khóa thiết bị không nên bị ứng dụng thu thập; hệ điều hành đã cung cấp giao diện xác minh chuẩn.

### 16.4. Bản địa hóa và kỳ vọng thực tế

Tránh viết “Dấu vân tay của bạn đã được xác thực” khi thiết bị vừa cho phép **device credential**. Thông báo trung tính hơn là “Đã mở khóa trên thiết bị này”. Mã lỗi nội bộ nên tách khỏi chuỗi ngôn ngữ và nội dung prompt theo bản địa hóa của OS; đừng parse localized OS error string để quyết định logic.

## 17. Kiến trúc ứng dụng: tách biometric adapter khỏi auth/session domain

### 17.1. Sơ đồ thành phần

```mermaid
flowchart TB
    V["Compose / SwiftUI View"] --> PM["Presentation Model"]
    PM --> G["LocalGateCoordinator"]
    G --> BA["Android BiometricPrompt / iOS LAContext"]
    G --> KS["Keystore / Keychain access service"]
    PM --> AM["Auth/Session Manager"]
    AM --> IDP["OAuth/OIDC IdP / Passkey/WebAuthn"]
    PM --> R["Use Case / Repository"]
    R --> DB["Local DB + Protected Files + Outbox"]
    R --> API["Backend API"]
    AM --> API
    API --> RULE["Authorization + Revision + Step-up + Idempotency"]
```

Phân chia trách nhiệm:

- **View:** hỏi bật/tắt, hiện trạng thái local locked/unlocked và lỗi; không giữ token, không tự ký request.
- **LocalGateCoordinator:** điều phối prompt OS, owner, cancellation, attempt ID, fallback và local unlock TTL.
- **SecureStorage:** Keychain/Keystore access policy, key invalidation, đọc/ghi credential/khóa theo rủi ro.
- **AuthSessionManager:** account, OIDC token validity, refresh single-flight, logout/revocation và phân tách tenant.
- **Repository:** dữ liệu bền, offline outbox, đối chiếu revision và trạng thái API.
- **Backend/IdP:** xác thực session, quyền, yêu cầu step-up, proof validation và giao dịch nghiệp vụ.

### 17.2. Abstraction giúp test mà không cần cảm biến thật

Ví dụ Kotlin:

```kotlin
sealed interface DeviceUnlockResult {
    object Accepted : DeviceUnlockResult
    object Canceled : DeviceUnlockResult
    object Unavailable : DeviceUnlockResult
    object LockedOut : DeviceUnlockResult
    object Failed : DeviceUnlockResult
}

interface DeviceUnlocker {
    suspend fun requestLocalUnlock(): DeviceUnlockResult
}

class FakeDeviceUnlocker(
    var outcome: DeviceUnlockResult
) : DeviceUnlocker {
    var calls: Int = 0
        private set

    override suspend fun requestLocalUnlock(): DeviceUnlockResult {
        calls += 1
        return outcome
    }
}
```

Tầng presentation có thể sử dụng interface này để test UI không cần hệ điều hành hiện prompt. Adapter production dùng BiometricPrompt để chuyển callback sang kết quả suspend/event, nhưng cần đảm bảo:

- Không resume cùng một continuation/deferred **hai lần** khi một prompt có nhiều callbacks.
- Hủy UI owner không làm adapter nhận callback muộn rồi mở nhầm account khác.
- Một lần `onAuthenticationFailed` không bị coi như prompt đã kết thúc.
- Không đánh đồng `Accepted` với token do backend cấp hoặc proof step-up.

Các giá trị `calls` trong fake dành cho test tuần tự; nếu test gọi từ nhiều threads, cần đồng bộ phù hợp.

### 17.3. Swift interface cho LocalAuthentication

```swift
import Foundation

enum DeviceUnlockOutcome: Sendable, Equatable {
    case accepted
    case canceled
    case unavailable
    case lockedOut
    case failed
}

protocol DeviceUnlocking: Sendable {
    func requestUnlock() async -> DeviceUnlockOutcome
}

struct FakeDeviceUnlocker: DeviceUnlocking {
    let result: DeviceUnlockOutcome

    func requestUnlock() async -> DeviceUnlockOutcome {
        result
    }
}
```

Trong production, implementation bọc `LAContext` hoặc truy cập Keychain có điều kiện. Khả năng `Sendable`, actor isolation và callback queue phải được thiết kế theo Swift/Xcode version hiện hành; ví dụ ở trên chỉ là **seam cho unit test**, chưa triển khai LAContext thật.

### 17.4. Phải định nghĩa thời điểm stale

Một kết quả biometric local **không còn hợp lệ** nếu:

- Người dùng đã chuyển sang tài khoản khác.
- App đã logout hoặc auth session epoch đổi.
- Màn hình đang chờ đã bị đóng.
- Có một attempt mới hơn hoặc user đã bấm Khóa.
- Policy đã yêu cầu reauthentication nhưng backend từ chối.
- Dữ liệu cần bảo vệ không còn đúng document/scene.

Trong model, lưu `attemptId` và `sessionEpoch` cho thao tác đang chạy, kiểm lại **ngay trước khi áp kết quả**, không chỉ trước khi gọi prompt. Đây là cách chống callback muộn; **không dùng riêng nó để bảo vệ khóa hoặc token**.

### 17.5. Các quyết định cần ghi trong tài liệu kiến trúc

| Quyết định | Câu hỏi bắt buộc |
| --- | --- |
| Loại prompt | Dùng strong, weak hay cho device credential? Vì sao phù hợp rủi ro? |
| Tài nguyên được bảo vệ | Chỉ UI, Keychain item, private key hay bằng chứng server? |
| Người dùng bật/tắt | Đặt lựa chọn ở đâu, cách tắt và xóa key binding thế nào? |
| Session TTL | Khi app inactive bao lâu thì khóa; server session có policy gì? |
| Step-up | Những hành động nào phải reauth online; dùng IdP hay passkey? |
| Offline | Có được xem/sửa nháp không; quyền thu hồi xử lý thế nào? |
| Background sync | Không có prompt thì token/operation đi qua đường nào, có chấp nhận không? |
| Recovery | Thay thiết bị, thay enrollment, mất khóa thì đăng nhập lại ra sao? |
| Logging & privacy | Được ghi loại event nào, thời hạn lưu bao lâu, ai truy cập? |

## 18. Unit test: giả lập prompt thành công, lỗi và kết quả đến muộn

### 18.1. Không phụ thuộc phần cứng trong mọi unit test

Unit test chủ yếu xác minh **logic state**:

1. Local gate ở trạng thái locked khi app khởi động lại theo policy.
2. User bấm mở nhanh, adapter gọi đúng một lần.
3. Accepted cho phép chuyển state local unlocked **nếu account/session vẫn phù hợp**.
4. Canceled trả về locked, không xóa nháp/phiên.
5. Unavailable/LockedOut hiện fallback có thể sử dụng.
6. Success tới sau logout phải bị bỏ qua.
7. User chuyển account A → B trong lúc prompt: callback của A không mở B.
8. Token bị revoke thì dù local gate vừa mở, API vẫn yêu cầu reauth.
9. Mất mạng không làm client tuyên bố server đã duyệt phiếu.
10. Một prompt success không tự khởi chạy step-up API nếu người dùng chưa xác nhận hành động.

### 18.2. Kotlin: test reducer/guard bằng fake

```kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class LocalUnlockTests {
    @Test
    fun canceledPromptIsNotAuthenticationSuccess() = runTest {
        val device = FakeDeviceUnlocker(DeviceUnlockResult.Canceled)
        val result = device.requestLocalUnlock()
        assertEquals(DeviceUnlockResult.Canceled, result)
        assertEquals(1, device.calls)
    }

    @Test
    fun oldSessionAttemptCannotUnlockNewAccount() {
        val attemptA = UnlockAttempt(
            id = 12L,
            accountId = "account-A",
            sessionEpoch = 8L
        )
        val accepted = shouldAcceptUnlock(
            result = attemptA,
            latest = attemptA,
            activeAccount = "account-B",
            activeEpoch = 9L
        )
        assertFalse(accepted)
    }
}
```

Đây là **unit test tối giản** cho fake và guard, chưa kiểm tra OS prompt. Test logic thật nên đặt việc gọi unlock trong presentation model và dùng fake `DeviceUnlocker`, không tự kiểm một fake độc lập rồi kết luận luồng app đúng.

### 18.3. Swift XCTest: quyết định theo outcome

```swift
import XCTest

final class DeviceUnlockTests: XCTestCase {
    func testCancelDoesNotCountAsAccepted() async {
        let fake = FakeDeviceUnlocker(result: .canceled)
        let outcome = await fake.requestUnlock()
        XCTAssertEqual(outcome, .canceled)
        XCTAssertNotEqual(outcome, .accepted)
    }
}
```

Với test integration của model, thay fake bằng một actor/test continuation để điều khiển callback:

```text
T0: Account A, attempt 11 bắt đầu
T1: User logout A, login B; sessionEpoch tăng
T2: Attempt 11 trả "accepted" từ fake (đến muộn)
T3: UI B vẫn locked; không dùng token/key/account A
```

**Đừng dùng `sleep(2)` để mong response đúng thứ tự.** Fake có gate/continuation giúp kiểm soát deterministic. Ở tầng OS prompt thật, dùng emulator/simulator và thiết bị thật theo test plan riêng; unit test không thay thế được việc thử cảm biến/Keychain/Keystore.

### 18.4. Kiểm thử adapter callback

Android:

- `onAuthenticationFailed` trước `onAuthenticationSucceeded`: adapter không resume hai lần.
- `onAuthenticationError` với canceled/lockout: trả outcome đúng.
- Fragment/Activity recreate khi prompt đang hoạt động: không còn callback cập nhật owner cũ.
- Khi dùng CryptoObject, kiểm chữ ký tạo ra bởi key operation, không chỉ success callback.

iOS:

- `canEvaluatePolicy` false khi chưa enrollment: hiển thị fallback.
- `evaluatePolicy` userCancel hoặc context invalidated: không mở UI.
- Keychain item bị invalidated: recovery yêu cầu đăng nhập tin cậy.
- Không gửi event từ scene A vào scene B khi A đã bị đóng.

## 19. Integration và thiết bị thật: kiểm tra lớp OS và server

### 19.1. Vì sao mock thành công chưa đủ?

Fake `DeviceUnlockResult.Accepted` chỉ chứng minh code presentation đã xử lý kết quả đúng; **không** chứng minh:

- OS đã bảo vệ đúng Keychain/Keystore item.
- Key chỉ dùng được sau policy biometric/credential.
- Hành vi khi người dùng thêm/xóa biometric sau khi tạo khóa.
- App có xử lý được Face ID usage description/biometric prompt trên iOS thật.
- AndroidX Biometric hiển thị đúng trên các API levels và các loại device credential.
- Passkey RP ID/Associated Domains/Digital Asset Links khớp production.
- Backend thực đã kiểm user verification, challenge, chữ ký và quyền.
- Background sync còn hoạt động theo giới hạn OS khi không có prompt.

### 19.2. Các tầng cần kiểm tra

| Tầng | Đối tượng kiểm | Công cụ/phương pháp |
| --- | --- | --- |
| Pure unit test | State machine, fallback, sessionEpoch, replay guard. | Fake adapters, test scheduler/continuation. |
| UI test | Bật/tắt, text lỗi, focus, TalkBack/VoiceOver. | Espresso/Compose UI test, XCTest UI test theo dự án. |
| Native OS integration | Prompt behavior, enrollment, lockout, key access. | Emulator/simulator có khả năng mô phỏng + **thiết bị thật**. |
| Auth/IdP integration | PKCE redirect, token expiry, MFA, logout, refresh rotation. | Test tenant/staging IdP; credentials giả. |
| Backend security | Quyền, step-up freshness, anti-replay, revision, idempotency. | API/contract/security integration tests. |
| Offline/device | Local unlock, nháp DB, process death, background restrictions. | Device tests với mạng thay đổi và lifecycle. |
| Release | Manifest/Info.plist, entitlements, signing, native SDK. | Bản Android/iOS Release trên thiết bị mục tiêu. |

### 19.3. Ma trận kiểm thử đề xuất

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| BIO-01 | Đăng nhập đầu tiên, chưa bật biometric. | Đăng nhập OIDC đúng luồng; không tự bật prompt. |
| BIO-02 | Đã đăng nhập, user chủ động chọn Bật. | Có mô tả và consent; lưu lựa chọn sau thiết lập thành công. |
| BIO-03 | Thiết bị hỗ trợ và đã enrolled. | Prompt OS xuất hiện, local gate mở sau xác minh. |
| BIO-04 | Chưa enrolled. | Không crash; thông báo thiết lập/fallback. |
| BIO-05 | Thiết bị không hỗ trợ policy đã chọn. | Cho đường đăng nhập thay thế. |
| BIO-06 | Bấm Hủy trong prompt. | State vẫn locked; không xóa nháp/token do hủy. |
| BIO-07 | Một lần biometric match thất bại nhưng prompt còn mở. | Không coi là lỗi cuối, không tạo prompt mới. |
| BIO-08 | OS khóa biometric tạm thời. | Fallback/recovery theo OS policy, không vòng retry vô hạn. |
| BIO-09 | Cho DEVICE_CREDENTIAL trên Android. | UI không nói chắc “vân tay”; không dùng cấu hình CryptoObject sai. |
| BIO-10 | iOS Face ID usage description chưa đủ trong bản dev. | Phát hiện và sửa cấu hình trước Release. |
| BIO-11 | Keychain item yêu cầu biometryCurrentSet; enrollment thay đổi. | Item không còn truy cập nếu bị invalidated; có recovery an toàn. |
| BIO-12 | Android user-auth-bound key, biometric enrollment thay đổi. | Bắt invalidation theo policy; không tự đăng ký key mới dưới account cũ. |
| BIO-13 | Prompt local thành công, server session hết hạn. | Reauth/refresh theo policy; không coi success local là token mới. |
| BIO-14 | Logout khi prompt đang mở. | Callback đến sau không mở tài khoản cũ. |
| BIO-15 | Chuyển account A → B khi prompt A đang xử lý. | B vẫn locked, dữ liệu A không hiện ở B. |
| BIO-16 | Hai scene trên iPad cùng đăng nhập một account. | Gate theo owner/policy, không nhầm callback scene. |
| BIO-17 | App background rồi foreground trong thời hạn khóa local. | Gate đúng theo thời hạn đã định, không prompt liên tục vô cớ. |
| BIO-18 | Process bị OS chấm dứt. | Khôi phục locked theo policy, nháp/outbox còn nếu đã commit. |
| BIO-19 | Offline, token server không xác minh được. | Local-only access theo policy, không duyệt/sync giả. |
| BIO-20 | Server thu hồi quyền kho khi app offline. | Backend reject lúc đồng bộ, client không âm thầm bỏ qua. |
| BIO-21 | Nhiều API cùng nhận 401. | Refresh single-flight có kiểm soát, không refresh storm. |
| BIO-22 | Refresh xong sau khi user đổi account. | Token account cũ không thay token account mới. |
| BIO-23 | Local prompt thành công, gửi POST duyệt phiếu không có step-up hợp lệ. | Backend từ chối nếu policy đòi hỏi bước xác thực lại. |
| BIO-24 | Passkey assertion sai challenge/origin/RP ID. | Backend từ chối; không phát hành session. |
| BIO-25 | Passkey assertion thiếu user verification khi policy bắt buộc. | Backend từ chối hoặc yêu cầu phương thức khác. |
| BIO-26 | Proof step-up đã dùng lại hoặc hết hạn. | Backend phát hiện replay/expiry. |
| BIO-27 | User đổi quantity sau khi challenge step-up đã tạo. | Chứng cứ cũ không được chấp nhận cho payload mới. |
| BIO-28 | Hai POST duyệt cùng operation ID sau timeout. | Server idempotent, không duyệt hai lần. |
| BIO-29 | Thiết bị khóa màn hình khi Keychain/Keystore item đang được yêu cầu. | Không rò plaintext; lỗi được xử lý đúng. |
| BIO-30 | Mở khóa qua TalkBack/VoiceOver và font lớn. | Prompt, fallback, error text có thể thao tác/đọc. |
| BIO-31 | Người dùng chọn Tắt mở khóa nhanh. | State/binding được hủy theo policy, phương thức đăng nhập vẫn hoạt động. |
| BIO-32 | Bản Release trên thiết bị thật Android và iOS. | Key access, redirect, privacy, background và SDK hoạt động đúng. |

### 19.4. Quy tắc tự động hóa

Mỗi test nên reset account/session, state fake, Keychain/Keystore test aliases và data fixture mà test **có quyền sửa**. Với phần mềm thật, không xóa Keychain items ngoài namespace thử nghiệm hoặc thay đổi biometric enrollment người dùng mà không có consent/quy trình thử nghiệm được phê duyệt. Test sinh trắc học/thiết bị có thao tác thủ công nên ghi rõ điều kiện tiền đề và dữ liệu dự kiến.

Sử dụng test IdP/backend và tài khoản giả; **không** ghi lại thông tin đăng nhập hoặc raw token trong console output. Phân tách các bài test cần UI OS và test pure logic để CI chạy nhanh mà vẫn có device verification trước phát hành.

## 20. Tình huống thực tế: nhân viên mở app offline rồi duyệt phiếu

### 20.1. Giả định nghiệp vụ

Một ứng dụng kiểm kê hỗ trợ Android và iOS có các đặc điểm:

1. Nhân viên `EMP-17` đăng nhập với IdP qua OIDC Authorization Code + PKCE.
2. Tại thời điểm login, server cho nhân viên quyền xem/sửa phiếu tại kho `WH-01`, nhưng thao tác **APPROVE_ADJUSTMENT** yêu cầu step-up do server kiểm chứng.
3. Trên thiết bị của mình, nhân viên đã chọn bật “Mở khóa nhanh bằng bảo mật thiết bị”.
4. Có bản nháp `DOC-101` với `revision=8`; ảnh và outbox được lưu cục bộ theo policy.
5. Thiết bị mất mạng, người dùng mở lại app và xác minh bằng sinh trắc học/credential được OS cho phép.
6. Trong thời gian offline, admin thu hồi quyền duyệt ở `WH-01`; client chưa biết thay đổi này.
7. Nhân viên sửa số lượng thành **500**, nhấn Lưu nháp, rồi nhấn **Duyệt điều chỉnh** khi mạng hoạt động lại.
8. Server yêu cầu step-up. Khi hoàn tất step-up, server kiểm tra **quyền đã bị thu hồi**, nên từ chối hành động duyệt.

Các ID, revision và số lượng ở đây là **giả định của bài thực hành**, không phải schema hoặc quy định cụ thể của một sản phẩm.

### 20.2. Luồng nên hoạt động

```mermaid
sequenceDiagram
    participant U as EMP-17
    participant App as App Android/iOS
    participant OS as OS Biometric/Keychain/Keystore
    participant DB as Local DB/Outbox
    participant IdP as IdP/Step-up
    participant S as Backend
    U->>App: Mở app khi offline
    App->>OS: Xác minh theo local policy
    OS-->>App: Local unlock success
    App->>DB: Đọc nháp DOC-101 (rev 8)
    DB-->>App: Nháp và ảnh đã lưu
    U->>App: Sửa quantity=500, Lưu nháp
    App->>DB: Transaction lưu document + outbox
    DB-->>App: Đã commit local
    App-->>U: Đã lưu trên thiết bị, chờ server
    Note over S: Quyền duyệt WH-01 đã bị thu hồi
    U->>App: Nhấn Duyệt khi online
    App->>S: Yêu cầu duyệt / kiểm tra policy
    S-->>App: Cần step-up
    App->>IdP: Reauth/passkey theo policy
    IdP-->>App: Proof/token phù hợp
    App->>S: Duyệt với proof + revision + operation ID
    S->>S: Kiểm proof, quyền kho và trạng thái phiếu
    S-->>App: Forbidden / không đủ quyền
    App->>DB: Giữ nháp + trạng thái cần xử lý
    App-->>U: Không có quyền duyệt; nháp vẫn được lưu
```

**Điểm quan trọng nhất:** app **được phép mở nháp cục bộ** sau local unlock nếu policy cho phép, nhưng **không được phép coi yêu cầu duyệt đã thành công** chỉ vì hai lần xác minh đều thành công. Step-up chứng minh thêm một yếu tố của xác thực; **authorization nghiệp vụ vẫn có thể từ chối**.

### 20.3. Những lỗi thiết kế cần tìm

| Lỗi | Tác động | Cách sửa |
| --- | --- | --- |
| App hiển thị “Đã duyệt” ngay khi nhận local biometric success. | Giao dịch bị xác nhận giả. | Đợi server ACK sau kiểm auth, quyền, step-up, revision. |
| Local gate hiển thị toàn bộ phiếu tài khoản B sau khi A login nhanh. | Rò dữ liệu giữa tài khoản. | Scope dữ liệu theo account/tenant và invalidation session epoch. |
| User cancel Face ID thì app xóa mọi nháp để “an toàn”. | Mất công việc offline. | Giữ nháp mã hóa/bảo vệ cục bộ; chỉ khóa truy cập UI. |
| App tạo lại key khi enrollment thay đổi mà không rebind server. | Server không thể xác minh thiết bị/credential đúng. | Buộc login tin cậy, đăng ký lại key/passkey theo protocol. |
| Background worker tự tắt yêu cầu biometric của refresh token để sync. | Mở đường truy cập token thiếu bảo vệ. | Quyết định policy đồng bộ nền/reauth rõ; không lưu bản plaintext để đi tắt. |
| Response step-up của phiên trước về sau logout. | Phiên cũ có thể mở lại UI hoặc duyệt sai tài khoản. | Request/attempt ID + session epoch + server session validation. |
| Cùng một lệnh duyệt bị gửi lại với ID mới sau timeout. | Có thể ghi giao dịch hai lần. | Idempotency key bền, đối soát kết quả trước khi báo thành công. |

### 20.4. Bản thiết kế state tối thiểu

```text
LocalGate:
  LOCKED | PROMPTING | UNLOCKED | UNAVAILABLE

ServerSession:
  SIGNED_OUT | VALID | REFRESHING | REAUTH_REQUIRED

Document:
  DRAFT_LOCAL | PENDING_SERVER | SYNCED | NEEDS_CORRECTION

SensitiveAction:
  IDLE | STEP_UP_REQUIRED | PROOF_READY
  | SUBMITTING | ACKNOWLEDGED | REJECTED
```

Không nên ép bốn trục này vào **một enum khổng lồ** hoặc chỉ một boolean `isAuthenticated`. Các trục có owner và thời điểm chuyển khác nhau; thiết kế rõ ràng sẽ ngăn “mở UI = đã có quyền = đã lưu server”.

### 20.5. Tiêu chí nghiệm thu

| ID | Tiêu chí | Cách kiểm |
| --- | --- | --- |
| ID-01 | Đăng nhập đầu tiên đi qua IdP/OIDC + PKCE. | Test auth trên môi trường test, redirect và state/nonce hợp lệ. |
| ID-02 | Bật mở khóa nhanh là opt-in. | UI test Bật/Bỏ qua/Tắt. |
| ID-03 | Local unlock không tự thay server session. | Fake local success, server 401 → yêu cầu reauth. |
| ID-04 | Hủy prompt không làm mất dữ liệu. | Cancel, restart, local draft vẫn có. |
| ID-05 | Đổi enrollment có recovery. | Key invalidation test trên thiết bị hỗ trợ. |
| ID-06 | Offline chỉ lưu nháp/pending theo policy. | Không có mạng, lưu DB và kiểm thông báo. |
| ID-07 | Quyền thu hồi được backend enforce. | Test 403 khi duyệt sau khi revoke quyền WH-01. |
| ID-08 | Step-up được backend kiểm chứng. | Proof sai challenge/thiếu freshness → reject. |
| ID-09 | Kết quả của account cũ không mở phiên mới. | Logout A, login B, trả callback prompt A. |
| ID-10 | Retry có idempotency. | Server commit, drop ACK, retry cùng operation ID. |
| ID-11 | Có phương án thay thế và trợ năng. | Máy không enrolled; TalkBack/VoiceOver, Dynamic Type. |
| ID-12 | Bản Release thử trên thiết bị thật. | Android biometric hardware/KeyStore và iOS Face ID/Keychain. |

## 21. Bài tập thực hành

**Đề bài:** thiết kế tính năng **Mở khóa nhanh và Duyệt phiếu có xác thực lại** cho ứng dụng giao nhận đa nền tảng Android/iOS. Không yêu cầu tự xây thuật toán nhận dạng ảnh/vân tay; sử dụng API xác thực chuẩn của hệ điều hành và hệ thống danh tính.

### 21.1. Dữ kiện

- Người dùng đã đăng nhập với OIDC/OAuth Authorization Code + PKCE trên thiết bị cá nhân.
- Mở lại app thường cho phép xác minh qua sinh trắc học hoặc mã khóa thiết bị nếu chính sách chấp nhận.
- Server yêu cầu **step-up gần đây** khi bấm `CONFIRM_DELIVERY`.
- Có thể lưu bản nháp và ảnh offline; backend mới có quyền chấp nhận lệnh xác nhận giao hàng.
- App cho phép chuyển giữa tài khoản A và B trên cùng thiết bị.
- Thiết bị có thể bị thu hồi quyền hoặc thay enrollment khi offline.
- Mạng chập chờn, callback từ prompt/IdP và response HTTP có thể đến sau khi màn hình đã đổi.

### 21.2. Yêu cầu triển khai

1. **Phân tích ranh giới tin cậy.** Vẽ ít nhất ba luồng: login ban đầu, local unlock, step-up server. Với mỗi luồng, chỉ ra ai có thẩm quyền và dữ liệu được kiểm.
2. **Quyết định policy Android.** Chọn `BIOMETRIC_STRONG`, `BIOMETRIC_WEAK` hoặc `DEVICE_CREDENTIAL` theo threat model; giải thích hệ quả UX, khả năng dùng `CryptoObject` và thiết bị không hỗ trợ.
3. **Thiết kế adapter Android.** Dùng BiometricPrompt; phân biệt `onAuthenticationSucceeded`, `onAuthenticationFailed`, `onAuthenticationError`; đặt owner và kiểm attempt/session epoch.
4. **Thiết kế adapter iOS.** Dùng LAContext; nêu khác nhau giữa hai policy và cách xử lý userCancel/lockout. Chọn Keychain access control `.userPresence` hay `.biometryCurrentSet` theo yêu cầu recovery.
5. **Phân biệt passkey.** Giải thích vì sao backend có thể xác minh WebAuthn assertion nhưng không thể tin vào `biometricPassed=true`; nêu những kiểm tra server cần thực hiện.
6. **Thiết kế token storage.** Nêu nơi lưu access/refresh token, cách refresh single-flight và hành vi khi logout/account change. Giải thích tác động của user-auth-bound token lên đồng bộ nền.
7. **Tạo state machine.** Tách `LocalGate`, `ServerSession`, `SensitiveAction`, `OutboxOperation`; mô tả transitions khi offline, token hết hạn, đổi quyền và step-up không hợp lệ.
8. **Thiết kế recovery.** Người dùng không enrolled, OS khóa biometric, đổi thiết bị, đổi enrollment hoặc user chọn Tắt mở nhanh sẽ đi theo đường nào?
9. **Lập test matrix.** Tối thiểu 15 tình huống gồm hủy prompt, callback muộn, logout A/login B, Keychain/Keystore invalidation, auth 401/403, backend chống replay và Retry POST.
10. **Kiểm thử thực tế.** Chỉ rõ phần nào unit test dùng fake, phần nào cần emulator/simulator, phần nào bắt buộc chạy trên thiết bị thật và backend test.

### 21.3. Gợi ý tự đối chiếu

- **Login** là việc IdP/backend thiết lập một identity/session tin cậy, không phải kết quả từ biometric callback của app.
- **Local unlock** có thể tăng tiện lợi khi đã có session; app vẫn phải giới hạn hiển thị dữ liệu đúng account và theo policy offline.
- **Step-up** cần mức xác thực lại mà backend kiểm chứng được; prompt local đơn lẻ không đủ cho server.
- **Key access** phải được OS thực thi bằng Keystore/Keychain access control nếu mục tiêu là bảo vệ bí mật, không chỉ dùng một biến Boolean.
- **Passkeys** dựa trên public-key cryptography/WebAuthn; user verification không đồng nghĩa có chứng cứ raw fingerprint.
- **Cancellation** không hứa callback hay giao dịch đã gửi sẽ biến mất; generation/session identity và idempotency vẫn cần.
- **Offline** không cho phép giả định quyền/phiên server vẫn hiện hành; bản nháp chỉ được báo đã lưu **trên thiết bị** nếu transaction local đã commit.
- **Recovery** không được khiến người dùng mất quyền đăng nhập hợp lệ chỉ vì thiết bị thiếu cảm biến hoặc enrollment thay đổi.
- **Test** phải có backend authorization/step-up/replay và test thiết bị, không chỉ fake `Accepted`.

## 22. Checklist trước khi phát hành

- [ ] Đã ghi rõ khác biệt giữa local biometric unlock, server authentication, authorization, key access và passkey.
- [ ] Không gửi `biometricPassed=true` như bằng chứng mật mã được server tin cậy.
- [ ] Đăng nhập ban đầu dùng flow được hỗ trợ như OAuth/OIDC Authorization Code + PKCE với redirect/state/nonce validation phù hợp.
- [ ] Người dùng chủ động bật mở khóa nhanh, có nút Bỏ qua và Tắt theo chính sách.
- [ ] Cấu hình Android BiometricPrompt authenticators theo rủi ro và API/library version; có fallback trên thiết bị không hỗ trợ.
- [ ] Android có `USE_BIOMETRIC` và lifecycle/owner callback phù hợp; không giữ Activity trong singleton.
- [ ] Phân biệt `onAuthenticationFailed` và `onAuthenticationError`; không gọi prompt liên tục khi match chưa đạt.
- [ ] Với user-auth-bound key, policy Keystore/CryptoObject và đăng ký public key được thiết kế đúng, kiểm invalidation.
- [ ] Có kiểm tra phần cứng, user enrollment, thiết bị khóa và StrongBox/hardware-backed nếu sản phẩm bắt buộc.
- [ ] iOS sử dụng LocalAuthentication policy phù hợp; có `NSFaceIDUsageDescription` khi cần.
- [ ] Keychain item có accessibility/access control đúng; không lưu token hoặc bí mật nhạy cảm trong plaintext preferences.
- [ ] Đã hiểu `.userPresence` khác `.biometryCurrentSet`; có recovery khi Keychain/Keystore item bị invalidated.
- [ ] Không giả định mọi Keychain item đều là khóa Secure Enclave hoặc biometric set có thể copy sang máy mới.
- [ ] Nếu sử dụng passkeys, backend kiểm RP ID/origin, challenge, chữ ký, user verification và credential/account binding.
- [ ] Server vẫn kiểm quyền, trạng thái phiếu, phiên, step-up freshness, revision và idempotency cho hành động nhạy cảm.
- [ ] Access/refresh token có TTL/rotation/revocation policy, refresh single-flight và chống token response cũ ghi vào account mới.
- [ ] Local unlock duration, server session expiry và step-up freshness được quản lý riêng, không gộp thành một Boolean.
- [ ] Khi logout, đổi tài khoản hoặc scene, prompt/result đang chờ bị invalidated bằng owner/session epoch.
- [ ] App phục hồi mặc định local locked sau process restart khi policy yêu cầu; không lưu persistent unlock Boolean để bypass.
- [ ] Không coi prompt userCancel/lockout là “đăng nhập sai”; có thông báo/đường phục hồi tiếp cận được.
- [ ] Người dùng không có/không thể dùng biometrics vẫn có phương thức hợp lệ thay thế theo policy.
- [ ] Offline có local DB/outbox được commit trước khi báo đã lưu; dữ liệu được scope theo account và bảo vệ đúng.
- [ ] Không hứa background sync có thể hiện prompt biometric tùy ý khi OS đã đình chỉ ứng dụng.
- [ ] Không coi local unlock khi offline là bằng chứng quyền server chưa bị thu hồi.
- [ ] Không log biometric templates, token, private key, ảnh cá nhân hoặc payload nhạy cảm; có data retention policy.
- [ ] Nội dung nhạy cảm trong app switcher/notifications được xử lý theo rủi ro và các API OS phù hợp.
- [ ] Có unit tests bằng fake, state/reducer tests, native integration tests, backend challenge/authorization/replay tests.
- [ ] Đã kiểm thử thay biometric enrollment, passcode/device lock, account switch, multiple scenes, callback muộn, offline, process death và reauth.
- [ ] Có test accessibility TalkBack/VoiceOver, font lớn, landscape, thiết bị không hỗ trợ, chính sách fallbacks.
- [ ] Bản Android/iOS Release đã được thử trên thiết bị thật với SDK/native credentials và cấu hình signing/entitlements đúng.

**Ghi nhớ:** **Sinh trắc học là một phương thức xác minh người dùng do hệ điều hành quản lý, không phải một danh tính tài khoản do ứng dụng tự có quyền tuyên bố với server.** Trên Android/iOS, hãy dùng BiometricPrompt/LocalAuthentication để tạo trải nghiệm mở khóa có kiểm soát, Keystore/Keychain để bảo vệ tài nguyên và **OIDC/passkeys/WebAuthn hoặc protocol mật mã đã được thẩm định** khi máy chủ thật sự cần bằng chứng xác thực. Mọi trường hợp vẫn phải giữ **fallback và recovery, phân tách phiên và quyền, xử lý offline trung thực, chống callback lỗi thời và kiểm thử trên thiết bị thật**. Một trải nghiệm xác thực tốt vừa nhanh và dễ sử dụng, vừa không đánh đổi tính đúng của quyền, dữ liệu và giao dịch.



