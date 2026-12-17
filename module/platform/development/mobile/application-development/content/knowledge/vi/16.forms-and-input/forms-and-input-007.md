# Bảo vệ trường mật khẩu và hạn chế lưu dữ liệu nhạy cảm

## 1. Bài toán: mật khẩu bị lộ không chỉ khi hiện trên màn hình

Một biểu mẫu đăng nhập có thể trông an toàn vì mật khẩu được hiển thị bằng dấu chấm, nhưng vẫn làm lộ bí mật khi ứng dụng đưa giá trị đó vào log, analytics, state restoration, clipboard, ảnh chụp màn hình, crash report hoặc bộ nhớ/cache tồn tại lâu hơn cần thiết. Trường mật khẩu chỉ là **một điểm trong đường đi của dữ liệu** từ lúc người dùng nhập đến lúc máy chủ xác thực và phiên đăng nhập được thiết lập.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, chương **Biểu mẫu và nhập liệu**, bài **“Bảo vệ trường mật khẩu và hạn chế lưu dữ liệu nhạy cảm”** tập trung vào ứng dụng Android và iOS dùng SDK gốc, quản lý vòng đời, quyền, dữ liệu offline và tác vụ nền. Các nguyên tắc cũng có ích khi chọn Flutter, React Native hoặc Kotlin Multiplatform, nhưng mỗi nền tảng vẫn cần adapter bảo mật, Autofill, key store và kiểm thử riêng.

Ví dụ xuyên suốt là ứng dụng giao hàng **Delivery**: nhân viên đăng nhập để xem đơn, chụp biên bản và lưu offline khi mất mạng. Giả định một tài khoản có thể đăng xuất và một tài khoản khác đăng nhập trên cùng thiết bị. Nếu app dùng lại password hoặc token của tài khoản cũ trong task nền, hiển thị cache không đúng quyền hay vô tình ghi vào log, lỗi không nằm ở việc dấu chấm hiển thị thế nào mà ở **kiến trúc xử lý dữ liệu nhạy cảm**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Lập **bản đồ dữ liệu bí mật** và xác định mục đích, thời gian sống, nơi có thể rò rỉ.
2. Thiết kế password field đúng trên **Android Views/Jetpack Compose** và **UIKit/SwiftUI**.
3. Hỗ trợ **Password AutoFill, trình quản lý mật khẩu và passkeys** mà không tự lưu bản sao mật khẩu không cần thiết.
4. Phân biệt **che ký tự, bảo vệ ảnh chụp, bảo vệ khi truyền và bảo vệ khi lưu**, cùng giới hạn của mỗi biện pháp.
5. Tối thiểu hóa log, analytics, saved state, backup, offline cache, clipboard và dữ liệu trong background work.
6. Xây ma trận test bảo mật, UX/accessibility và khôi phục vòng đời trên Android/iOS.

## 2. Phân loại dữ liệu trước khi thiết kế biểu mẫu

Không phải dữ liệu nào xuất hiện trong form cũng có cùng mức độ nhạy cảm. Mô hình dưới đây là **gợi ý kiến trúc**, không thay thế phân loại dữ liệu và quy định của tổ chức.

| Dữ liệu | Độ nhạy và mối nguy | Quy tắc khuyến nghị |
| --- | --- | --- |
| **Mật khẩu tài khoản** | Bí mật xác thực, có thể bị dùng để chiếm tài khoản | Chỉ giữ ngắn hạn khi nhập/gửi; không ghi file, DB, log hay saved state |
| **Mật khẩu mới / xác nhận** | Bí mật chưa thiết lập, có thể bị lộ khi kiểm tra form | Cùng chính sách như mật khẩu; không gửi giá trị xác nhận hai lần vô ích |
| **Mã OTP/khôi phục** | Bí mật có thời hạn hoặc có thể dùng một lần | Không log, không lưu vào clipboard nếu không cần, xóa khỏi UI khi hết hiệu lực |
| **Access token** | Credential có thể dùng thay mật khẩu để truy cập API | Ưu tiên ngắn hạn và giữ trong bộ nhớ theo threat model |
| **Refresh token** | Có thể kéo dài phiên, giá trị cao | Chỉ persist khi kiến trúc yêu cầu, trong storage bảo vệ phù hợp và có rotation/revocation |
| **Tên đăng nhập/email** | Dữ liệu cá nhân; thường không phải secret như mật khẩu | Thu thập đúng mục đích; cân nhắc có nên nhớ theo sự đồng ý |
| **Số điện thoại/địa chỉ/vị trí** | Dữ liệu cá nhân có thể định danh và theo dõi | Phân quyền, retention, hạn chế analytics/log/offline |
| **Ảnh biên bản/chứng minh** | Có thể chứa mặt người, địa chỉ, giấy tờ | File app-private, quyền tối thiểu, quản lý account và xóa đúng chính sách |
| **ID thiết bị, correlation ID** | Có thể liên kết hành vi người dùng qua thời gian | Hạn chế thu thập và thời gian lưu; không giả định luôn vô hại |

Cùng một chuỗi có thể đổi mức độ nhạy cảm theo ngữ cảnh. Một mã đơn hàng công khai và một mã reset password đều “chỉ là chuỗi” nhưng tác động khác nhau. **Không đặt quy tắc bảo mật chỉ dựa trên tên biến.**

### 2.1. Nguyên tắc tối thiểu hóa

Với mỗi trường, hỏi bốn câu:

1. **Có thật sự cần thu thập?** Nếu dùng Credential Manager/passkey, liệu có thể giảm số lần user gõ mật khẩu không?
2. **Cần giữ đến khi nào?** Sau khi request xác thực thành công/thất bại, password không cần tồn tại trong screen state lâu hơn thao tác đó.
3. **Ai cần đọc?** UI, authentication use case và transport layer có nhu cầu khác nhau; analytics, crash SDK, background worker không cần mật khẩu.
4. **Xóa thế nào?** Đăng xuất, đổi tài khoản, hết phiên, hủy form và hết hạn retention phải có hành vi cụ thể.

**Tối thiểu hóa không có nghĩa tắt tiện ích hệ thống:** người dùng có thể **chủ động** lưu credential trong trình quản lý mật khẩu. Đó khác với ứng dụng tự ghi password vào SharedPreferences/UserDefaults/Room để “Remember me”.

## 3. Threat model: đi qua bao nhiêu ranh giới thì có rủi ro?

~~~mermaid
flowchart TD
    U["Người dùng nhập / Credential provider"] --> F["Password field"]
    F --> MEM["State UI tạm trong bộ nhớ"]
    MEM --> AUTH["Auth use case"]
    AUTH --> NET["TLS request tới backend"]
    NET --> SERVER["Server xác minh và cấp session"]
    SERVER --> TOKEN["Session/token theo chính sách"]
    TOKEN --> SEC["Keystore-backed storage hoặc Keychain khi cần"]
    MEM -. "Không gửi" .-> LOG["Analytics / Logs / Crash SDK"]
    MEM -. "Không lưu" .-> SAVED["Saved state / Backup / Offline DB"]
    MEM -. "Tránh copy" .-> CLIP["Clipboard / Screenshot / Screen share"]
    TOKEN -. "Không log" .-> LOG
~~~

Các cạnh nét đứt là **những đường không nên có** đối với mật khẩu, không phải mô tả API kỹ thuật tự động ngăn rò rỉ.

| Bề mặt | Ví dụ lỗi | Biện pháp chính |
| --- | --- | --- |
| **Màn hình và người nhìn bên cạnh** | Password hiện rõ quá lâu | Mặc định che, reveal có chủ đích, che lại khi rời màn hình |
| **Bàn phím/IME** | Kiểu input sai, suggestion không phù hợp | Dùng secure input trait; kiểm thử keyboard và Autofill |
| **State và vòng đời** | Mật khẩu vào `rememberSaveable`/Bundle/`@SceneStorage` | Chỉ giữ state tạm; không restore secret |
| **Logging và telemetry** | In cả form/HTTP body để debug | Chỉ log sự kiện/ID an toàn đã cho phép |
| **Clipboard** | Copy password làm hiện preview | Tránh copy không cần; nếu copy bí mật có đánh dấu sensitive và cảnh báo |
| **Screenshot/Recents/screen share** | Password khi reveal bị chụp | Mask mặc định, hạn chế reveal; bảo vệ màn nhạy cảm theo nền tảng |
| **Persistent storage/backup** | Lưu password/token plaintext | Không persist password; token trong storage phù hợp, cấu hình backup |
| **Server/network** | Password trong URL hoặc gửi HTTP | TLS, request body phù hợp, xử lý xác thực server |
| **SDK bên thứ ba** | Crash/analytics/recording SDK nhận text | Data classification, allowlist, redaction và QA |
| **Đổi tài khoản** | User B thấy cache hoặc token của A | Session/account isolation và cleanup |

**Che ký tự chỉ bảo vệ hiển thị.** Nó không tự mã hóa chuỗi trong RAM, không ngăn code đọc giá trị và không loại trừ việc credential bị gửi nhầm tới analytics.

## 4. Password field nên có những hành vi nào?

Một password field tốt cần **bảo mật và khả dụng**. Khóa mọi chức năng nhập thường phản tác dụng: người dùng không thể paste password dài do password manager sinh, phải tự chọn password ngắn dễ nhớ hoặc tạo cơ chế copy không an toàn.

### 4.1. Yêu cầu cơ bản

- **Mặc định che** bằng password-type input của SDK, không dùng TextField thường rồi chỉ tự thay chuỗi bằng dấu chấm trong UI.
- Có **nhãn rõ** và thông báo lỗi truy cập được bằng screen reader; placeholder không thay nhãn.
- Hỗ trợ **Paste/Autofill/Password Manager** khi có thể; không tự chặn vô lý những chức năng này.
- Nút **Hiện/Ẩn** tùy chọn, trạng thái rõ, có thể thao tác bằng TalkBack/VoiceOver.
- Không trim hoặc tự sửa password một cách im lặng: khoảng trắng và ký tự Unicode có thể là thành phần hợp lệ tùy hợp đồng server. Đừng tự thay đổi ý nghĩa credential.
- Tránh tự đặt giới hạn độ dài quá thấp, yêu cầu ký tự kỳ quặc hoặc cấm paste; theo chính sách server đã được kiểm tra và có thông báo rõ.
- Khi reveal, cân nhắc **che lại khi app vào nền, khi chuyển màn, khi đổi account** hoặc theo chính sách phiên.
- Sau submit thành công và rời form, **không giữ password để tiếp tục navigation/restore**.

### 4.2. “Hiện mật khẩu” không có nghĩa công bố vĩnh viễn

Nếu sử dụng nút reveal:

1. Mặc định `isRevealed = false`.
2. Khi user bật reveal, hiển thị rõ ràng rằng mật khẩu đang hiện; cân nhắc biểu tượng/nhãn “Ẩn mật khẩu”.
3. Không đưa password vào accessibility label, tooltip, toast hoặc analytics.
4. Khi màn hình vào nền hoặc user chuyển khỏi form, đưa `isRevealed` về false nếu chính sách app yêu cầu; trạng thái reveal **không cần** được lưu qua process death.
5. Khi chuyển từ secure field sang ordinary field, test **focus, selection, cursor, IME composition và autofill**: chuyển đổi identity có thể làm mất vị trí nhập.

**Không nói tuyệt đối “password field ngăn chụp màn hình”.** Khả năng che ký tự, copy/paste và screenshot khác nhau theo framework, phiên bản, loại control và việc user bật reveal.

## 5. Android Views: EditText dùng inputType mật khẩu

Android View cung cấp kiểu nhập password. Ví dụ XML minh họa:

~~~xml
<com.google.android.material.textfield.TextInputLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:hint="Mật khẩu">

    <com.google.android.material.textfield.TextInputEditText
        android:id="@+id/password"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:inputType="textPassword"
        android:saveEnabled="false"
        android:autofillHints="password"
        android:importantForAutofill="yes"
        android:singleLine="true" />
</com.google.android.material.textfield.TextInputLayout>
~~~

Mẫu cần thư viện Material Components và theme tương thích. `android:inputType="textPassword"` gắn kiểu mật khẩu cho editor; `autofillHints="password"` giúp dịch vụ Autofill hiểu đây là trường credential. **`android:saveEnabled="false"` tắt lưu view state mặc định của chính ô mật khẩu vào state hierarchy khi Activity/Fragment được khôi phục**: Android có thể tự lưu văn bản của `EditText` có ID nếu không cấu hình rõ. Tắt view-state saving khác với việc vô hiệu hóa dịch vụ Autofill mà người dùng chủ động sử dụng. `autofillHints`/`importantForAutofill` được hỗ trợ theo API level tương ứng; thử trên các phiên bản Android mục tiêu.

**Không lưu** giá trị của `editText.text` vào `SharedPreferences`/Room/Bundle; không log `editText.text.toString()`. Khi người dùng đăng nhập xong, hủy form và xóa dữ liệu nhập không còn cần. Biến `String` có thể còn những bản sao trong bộ nhớ cho tới khi được thu gom; xóa text giảm thời gian tồn tại nhưng **không bảo đảm zeroize toàn bộ RAM**.

### 5.1. Nút reveal của Material TextInputLayout

Material Components hỗ trợ cơ chế password visibility toggle/end icon khi dùng đúng widget và theme. Đây thường là lựa chọn tốt hơn việc tự thay `inputType` liên tục. Nếu dùng một nút reveal custom, phải giữ loại input dùng cho credential, focus, selection và Autofill hợp lý; test keyboard gõ tiếng Việt, password có dấu, copy/paste và input bằng password manager.

### 5.2. Tránh những “bảo mật giả”

| Cách làm | Vấn đề |
| --- | --- |
| Tự vẽ dấu `•` nhưng underlying EditText là text thường | Keyboard/Autofill/Accessibility không nhận diện trường password đúng |
| Tắt toàn bộ Autofill và Paste | Chặn mật khẩu dài do manager tạo; UX và bảo mật có thể kém |
| Gán `setText` trong mỗi lần bind khi nhập | Có thể nhảy con trỏ hoặc phá IME composition |
| Log toàn bộ ViewModel/form state | Có thể đưa mật khẩu vào Logcat/crash/remote telemetry |
| Lưu vào savedInstanceState để giữ khi xoay | Bí mật bị serialize không cần thiết |
| Chỉ che bằng overlay hoặc dấu chấm | Không ngăn mã ứng dụng/SDK đọc giá trị thật |

**Bảo mật đúng là nhiều lớp**, không phải một flag của TextInputEditText.

## 6. Jetpack Compose: PasswordVisualTransformation và Autofill

Compose có các API hiển thị và keyboard hỗ trợ nhập password. Ví dụ một trường password **không dùng `rememberSaveable`**, có nhãn, Autofill semantics và reveal có chủ đích:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.foundation.text.KeyboardOptions

@Composable
fun LoginPasswordField(
    onSubmit: (String) -> Unit
) {
    var password by remember { mutableStateOf("") }
    var revealed by remember { mutableStateOf(false) }

    Column {
        OutlinedTextField(
            value = password,
            onValueChange = { password = it },
            label = { Text("Mật khẩu") },
            singleLine = true,
            visualTransformation = if (revealed) {
                VisualTransformation.None
            } else {
                PasswordVisualTransformation()
            },
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Password
            ),
            modifier = Modifier.semantics {
                contentType = ContentType.Password
            }
        )
        TextButton(onClick = { revealed = !revealed }) {
            Text(if (revealed) "Ẩn mật khẩu" else "Hiện mật khẩu")
        }
        Button(onClick = { onSubmit(password) }) {
            Text("Đăng nhập")
        }
    }
}
~~~

**Giải thích giới hạn:**

- `PasswordVisualTransformation` che phần hiển thị; `KeyboardType.Password` cung cấp tín hiệu cho bàn phím; `ContentType.Password` trong semantics hỗ trợ Autofill với những phiên bản Compose hỗ trợ API này.
- `remember` giữ giá trị tạm trong vòng đời composition; **không biến nó thành kho dữ liệu bí mật chống truy xuất**. Khi composable rời composition, state được bỏ theo cơ chế UI, nhưng các bản sao `String` có thể vẫn tồn tại trong RAM.
- `onSubmit(password)` chỉ nên gọi authentication use case; không đưa mật khẩu vào state event log, nav arguments, snackbar hay analytics. Trong dự án thật thêm guard loading/double submit và hành vi clear theo vòng đời.
- Không dùng `rememberSaveable` cho password chỉ để tiện xoay màn hình. Nếu sản phẩm có nhu cầu giữ nhập liệu khi đổi cấu hình, phải cân nhắc rủi ro, phạm vi và chính sách riêng; mặc định tốt hơn là nhập lại nếu View bị mất.
- Thử reveal khi Autofill đang hiển thị, khi IME mở, khi bấm Back, và khi accessibility focus chuyển.
- Các API nhập liệu mới của Compose có thể cung cấp thành phần secure text chuyên dụng. Hãy khóa phiên bản thư viện và kiểm tra hỗ trợ trước khi thay ví dụ bằng API mới, không suy đoán tất cả phiên bản Compose cùng có một component.

### 6.1. Nhóm hàm Autofill mới của Compose

Hướng dẫn chính thức của Android mô tả thêm `Modifier.semantics { contentType = ContentType.Password }` và `ContentType.NewPassword` cho màn tạo mật khẩu. Provider của người dùng có thể hiển thị gợi ý hoặc lưu credential theo cơ chế hệ thống. **App không nên tự copy password vào storage riêng chỉ để tái tạo một “Remember me”**.

Nếu user nhấn Cancel hoặc đăng nhập sai, không cố buộc Autofill manager lưu credential sai. Khi cần chủ động commit/cancel Autofill context, làm theo API của phiên bản Compose đang sử dụng, không tự lưu password rồi gọi đó là Autofill.

## 7. iOS SwiftUI: SecureField và AutoFill

SwiftUI có `SecureField` để nhập nội dung riêng tư. Mã minh họa:

~~~swift
import SwiftUI

struct LoginForm: View {
    @State private var username = ""
    @State private var password = ""
    @State private var isSubmitting = false

    let submit: (String, String) -> Void

    var body: some View {
        Form {
            TextField("Tên đăng nhập", text: $username)
                .textContentType(.username)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()

            SecureField("Mật khẩu", text: $password)
                .textContentType(.password)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()

            Button("Đăng nhập") {
                guard !isSubmitting else { return }
                isSubmitting = true
                submit(username, password)
            }
            .disabled(isSubmitting || password.isEmpty)
        }
    }
}
~~~

Đoạn mã giả định callback `submit` sẽ xử lý bất đồng bộ và cập nhật lại `isSubmitting` qua nguồn state của màn hình. **Nếu chỉ copy nguyên đoạn này vào app**, nút có thể bị disable vĩnh viễn sau một lần bấm vì ví dụ chưa có kết quả xác thực. Trong sản phẩm thật, để ViewModel/Observable model sở hữu `isSubmitting` và phát lại thành công/lỗi, rồi xóa `password` khi không còn cần.

`SecureField` che văn bản và áp dụng hành vi nhập bí mật của hệ thống; `.textContentType(.password)` giúp Password AutoFill phân loại. Đừng tự tạo một `TextField` thường với dấu chấm tùy biến rồi xem đó là thay thế tương đương.

### 7.1. Màn hình tạo mật khẩu và OTP

- Màn **đăng nhập**: `.textContentType(.username)` và `.textContentType(.password)`.
- Màn **tạo hoặc đổi mật khẩu**: dùng `.textContentType(.newPassword)` cho những trường phù hợp để trình quản lý mật khẩu có thể đề xuất mật khẩu mạnh.
- Màn **mã xác thực một lần**: `.textContentType(.oneTimeCode)` là loại nội dung khác, không phải mật khẩu thường.

Không chuyển OTP thành property được lưu vĩnh viễn. Không tự đọc SMS hoặc clipboard một cách xâm lấn khi platform đã có cơ chế AutoFill OTP phù hợp.

### 7.2. Nút Hiện/Ẩn với SwiftUI

Có thể chuyển giữa `SecureField` và `TextField` theo một Boolean `revealed`. Tuy nhiên, hai view có thể có **identity khác**, làm thay đổi focus, selection, hành vi password manager và keyboard. Phải kiểm thử kỹ, đặc biệt khi ứng dụng hỗ trợ VoiceOver, Dynamic Type và nhiều phiên bản iOS. Khi reveal, giá trị hiển thị trong TextField thường **không còn được che theo cách của SecureField**, nên phải nêu rõ rủi ro trước khi cho phép chụp/chia sẻ màn hình.

Một giải pháp khác là thiết kế control UIKit bọc trong SwiftUI với `isSecureTextEntry`, nhưng cũng phải kiểm tra cursor/IME và vòng đời wrapper; **không** gợi ý chuyển đổi secure mode tự động vô điều kiện sau mỗi lần render.

## 8. UIKit: UITextField.isSecureTextEntry và textContentType

Với giao diện UIKit, khai báo secure input traits trực tiếp:

~~~swift
import UIKit

func configurePasswordInput(_ field: UITextField) {
    field.isSecureTextEntry = true
    field.textContentType = .password
    field.autocapitalizationType = .none
    field.autocorrectionType = .no
    field.spellCheckingType = .no
    field.placeholder = "Mật khẩu"
    field.accessibilityIdentifier = "auth.password"
}
~~~

`isSecureTextEntry` giúp che nội dung và có các hành vi hạn chế copy liên quan đến secure text. Nhưng **không đảm bảo toàn bộ ứng dụng không thể tiết lộ bí mật** nếu bạn vẫn gọi `print(field.text)`, log request body hoặc tự copy sang UILabel.

Nếu dùng `UITextField` nhúng trong SwiftUI qua `UIViewRepresentable`, `updateUIView` có thể chạy nhiều lần. Đừng luôn set `uiView.text` gây mất vị trí con trỏ, marked text hoặc tạo loop. State quan sát nên được đồng bộ có guard và tránh gửi mật khẩu qua delegate tới analytics.

### 8.1. Password manager là một phần của trải nghiệm an toàn

Các giá trị `.username`, `.password`, `.newPassword`, `.oneTimeCode` trên iOS giúp hệ thống đưa ra gợi ý phù hợp. Đối với những sản phẩm có website liên quan, cấu hình **Associated Domains** và credential sharing khi thực sự cần để Password AutoFill có thể liên kết đúng dịch vụ. Sai domain association không thể sửa bằng cách tự lưu mật khẩu vào `UserDefaults`.

## 9. Password manager, Credential Manager và passkeys

Người dùng có thể sử dụng trình quản lý mật khẩu để tạo chuỗi dài, độc nhất, không phải nhớ thủ công. Một ứng dụng an toàn nên **hợp tác với trình quản lý**, không tự triển khai một bản sao password vault.

| Tình huống | Android | iOS | Điều cần kiểm thử |
| --- | --- | --- | --- |
| Đăng nhập mật khẩu đã lưu | Autofill/Credential Provider theo SDK, ContentType/hints | Password AutoFill + textContentType | Gợi ý đúng tài khoản, không điền sai ô |
| Tạo mật khẩu mới | Autofill `NewPassword`, provider có thể gợi ý | `.newPassword` | Có thể dùng mật khẩu dài, dán và lưu |
| Điền OTP | Cơ chế mã xác thực phù hợp Android | `.oneTimeCode` | Không làm lộ OTP/log, xử lý hết hạn |
| Đăng nhập bằng passkey | Credential Manager khi hỗ trợ | AuthenticationServices / passkeys | Flow thành công, hủy, thay thiết bị, fallback |
| Nhiều tài khoản | Provider hiển thị lựa chọn theo người dùng | Password AutoFill theo dịch vụ | Không tự nhảy account, không lộ cache |

### 9.1. Passkey không chỉ là nút đẹp hơn

Passkey dùng cơ chế khóa mật mã và challenge thay cho việc app xử lý password trong mỗi lần đăng nhập. Nó có thể giảm nguy cơ phishing ở nhiều luồng được triển khai đúng, nhưng **không tự giải quyết authorization, session revocation, account recovery hay logic offline**. Backend vẫn phải xác minh challenge, ràng buộc origin/RP và policy phiên.

Một sản phẩm có thể cung cấp password + MFA, passkey và đăng nhập liên kết trong thời gian chuyển tiếp. Chỉ bỏ password khi đã có kế hoạch **đăng ký/khôi phục account** và sự hỗ trợ thiết bị phù hợp. Khi dùng Flutter/React Native/KMP, chọn bridge/plugin có thể quản lý Credential Manager/AuthenticationServices và xem xét bảo trì, quyền và cách xử lý token.

### 9.2. Không làm yếu bảo mật để “tiện đăng nhập”

Tránh checkbox **Ghi nhớ mật khẩu** được thực hiện bằng `SharedPreferences.putString("password",...)` hoặc `UserDefaults.standard.set(password,...)`. Nếu sản phẩm muốn **ghi nhớ phiên**, lưu **session credential được thiết kế cho mục đích đó**, đúng scope và storage, có expiry/rotation/revocation. Đây là hai hành vi khác nhau.

## 10. Bàn phím, IME và nhập liệu quốc tế

Password field làm việc với **Input Method Editor (IME)** của hệ điều hành hoặc bàn phím do người dùng chọn. Nó nên phát tín hiệu input đúng loại nhưng không thể đảm bảo một bàn phím bên thứ ba hoàn toàn đáng tin. App không được đưa ra tuyên bố “mã hóa đầu vào khỏi mọi IME” chỉ vì đã bật kiểu Password.

Cần kiểm tra:

- Nhập mật khẩu chứa **dấu cách, Unicode, ký tự ghép**, dấu tiếng Việt và ký tự đặc biệt được app/server hỗ trợ; tránh trim/ngầm chuẩn hóa sai.
- AutoFill mật khẩu dài được điền hết mà không bị cắt vì `maxLength` không có căn cứ.
- Paste password từ provider tương thích; không vô hiệu hóa tất cả paste.
- Bật/tắt reveal khi con trỏ đang giữa chuỗi không làm reset hoặc mất ký tự.
- IME action “Done/Go” có cùng guard xác thực như nút Đăng nhập; không gửi hai lần khi keyboard action và button gần nhau.
- Password có thể chứa ký tự newline không? Form thường dùng single-line input; phải có policy rõ thay vì im lặng biến đổi.
- Nếu màn hình dùng captcha/MFA, bàn phím và autofill không bị che bởi keyboard insets hoặc modal.

### 10.1. Lỗi do ràng buộc password ở client

Client-side validation có thể báo lỗi rõ (thiếu input, giới hạn server công bố) nhưng **không phải thẩm quyền xác thực**. Backend cần bảo vệ brute force, thông báo lỗi không tiết lộ account tồn tại một cách vô ích, hỗ trợ session lock/rate limiting phù hợp. Tránh một UI validation “tối thiểu phải có một ký tự đặc biệt” nếu hệ thống thực tế không yêu cầu hoặc cấm mật khẩu dài an toàn.

## 11. Clipboard: thuận tiện nhưng có ranh giới riêng

Clipboard có thể được truy cập/hiển thị qua cơ chế của hệ điều hành và trải nghiệm chia sẻ. **Không tự động copy password/OTP/token vào clipboard** chỉ để cho người dùng “dán nhanh”.

Nếu một chức năng **thực sự cần người dùng copy mã khôi phục** và sản phẩm cho phép, trên Android có thể gắn `ClipDescription.EXTRA_IS_SENSITIVE` để yêu cầu hệ thống làm mờ **preview** của dữ liệu sao chép trên những phiên bản hỗ trợ:

~~~kotlin
import android.content.ClipData
import android.content.ClipDescription
import android.content.ClipboardManager
import android.os.Build
import android.os.PersistableBundle

fun copySensitiveRecoveryCode(
    clipboard: ClipboardManager,
    recoveryCode: String
) {
    val clip = ClipData.newPlainText(
        "Mã khôi phục",
        recoveryCode
    )

    clip.description.extras = PersistableBundle().apply {
        val key = if (Build.VERSION.SDK_INT >= 33) {
            ClipDescription.EXTRA_IS_SENSITIVE
        } else {
            "android.content.extra.IS_SENSITIVE"
        }
        putBoolean(key, true)
    }

    clipboard.setPrimaryClip(clip)
}
~~~

**Giới hạn rất quan trọng:** extra trên là **rendering hint** giúp làm mờ preview, **không mã hóa clip, không thu hồi quyền đọc clipboard và không bảo đảm bí mật không bao giờ bị copy/dán**. Nên chỉ cho copy theo yêu cầu rõ của user, tránh log mã, thông báo nguy cơ khi cần và không tự xóa clipboard sau một timeout cố định nếu có thể làm mất dữ liệu khác mà người dùng vừa copy.

Trên iOS, `SecureField`/`isSecureTextEntry` có hành vi hạn chế copy từ chính secure field; một nút “Copy mã khôi phục” riêng vẫn đưa chuỗi vào **UIPasteboard** và cần được đánh giá độc lập. Đừng cho rằng secure field tự bảo vệ clipboard được cập nhật từ code ở chỗ khác.

## 12. Screenshot, screen recording, Recents và screen sharing

Có hai vấn đề khác nhau: **nội dung của secure field được che** và **toàn bộ màn hình có được chụp hay ghi hình không**.

### 12.1. Android FLAG_SECURE

Trong những màn hình rất nhạy cảm, Android có `WindowManager.LayoutParams.FLAG_SECURE` để yêu cầu hệ thống hạn chế screenshot và trình chiếu trên non-secure display:

~~~kotlin
import android.view.WindowManager

fun enableSecureScreen(activity: android.app.Activity) {
    activity.window.addFlags(
        WindowManager.LayoutParams.FLAG_SECURE
    )
}

fun disableSecureScreen(activity: android.app.Activity) {
    activity.window.clearFlags(
        WindowManager.LayoutParams.FLAG_SECURE
    )
}
~~~

Đây là **biện pháp phòng vệ bổ sung**, không thay thế che password, authorization hoặc mã hóa dữ liệu. Flag có thể ảnh hưởng khả năng chia sẻ màn hình hợp pháp, hỗ trợ từ xa, accessibility testing hoặc screenshot để báo lỗi. Cần có chính sách sản phẩm rõ về lúc bật/tắt và kiểm tra trên Android/OEM thực. Không tuyên bố flag ngăn được **camera chụp màn hình từ bên ngoài** hay mọi kiểu tấn công đã chiếm quyền hệ thống.

### 12.2. iOS và secure field

`SecureField`, `UITextField.isSecureTextEntry` có hành vi của secure text control, nhưng iOS **không cung cấp một bản sao tổng quát của `FLAG_SECURE` áp dụng tùy ý để cấm mọi screenshot của toàn bộ app**. Nếu app có màn hình nhạy cảm, cân nhắc:

- Mask hoặc ẩn thông tin bí mật khi app/scene không active, theo UX và API phù hợp.
- Bảo vệ app-switcher snapshot khi sản phẩm yêu cầu.
- Quan sát/đáp ứng trạng thái capture hoặc ảnh chụp theo khả năng của phiên bản iOS, nhưng **không giả định có thể chặn tất cả ảnh chụp trước khi chúng được tạo**.
- Không để nội dung nhạy cảm trong notification preview hoặc widget trên màn hình khóa nếu không cần.

Khi có **nút Hiện mật khẩu**, phải test screenshot, screen recording và app switcher trong trạng thái reveal. Một ảnh chụp màn hình không còn dạng “secure masked” chỉ vì người dùng đã yêu cầu hiển thị rõ password.

### 12.3. Log và screenshot của bài kiểm thử

QA có thể cần screenshot lúc UI test fail. Đừng đưa mật khẩu thật vào fixture hoặc file ảnh kết quả test. Nếu test `FLAG_SECURE`, có thể cần assert trạng thái flag bằng instrumentation thay vì dựa vào snapshot một màn hình luôn đen; **không vô hiệu hóa bảo vệ trong bản production chỉ để làm screenshot test dễ hơn**.

## 13. Tránh persist password vào state và kho không phù hợp

| Nơi dữ liệu có thể đi | Có nên lưu mật khẩu gốc? | Lý do |
| --- | --- | --- |
| `remember`/`@State` trong màn nhập | **Chỉ tạm thời khi đang nhập** | UI cần giá trị để submit, không có bảo đảm zeroize |
| `rememberSaveable`/`SavedStateHandle` | **Không nên** | Có thể đưa vào saved-state Bundle |
| `onSaveInstanceState`/`@SceneStorage` | **Không** | Được thiết kế cho state phục hồi, không phải kho secret |
| `SharedPreferences`/DataStore/UserDefaults | **Không** | Không phải kho password đăng nhập plaintext |
| Room/SQLite/Core Data | **Không** | Không cần password gốc để lưu biên bản offline |
| Log/analytics/crash breadcrumb | **Không bao giờ** | Có thể được lưu/đồng bộ ra hệ thống khác |
| Navigation arguments/deep link | **Không bao giờ** | Dễ xuất hiện ở logs, history, state và nơi khác |
| Android Keystore/Apple Keychain | **Chỉ khi có nhu cầu credential thật sự** | Ưu tiên token/session; không lưu password gốc chỉ để “tiện” |
| Password manager do người dùng chọn | **Có thể, qua cơ chế OS/provider** | User kiểm soát lưu/gợi ý credential |

### 13.1. Vì sao ngay cả “lưu tạm” cũng cần thiết kế?

Chuỗi `String` trên JVM/Swift là giá trị được quản lý bởi runtime; một phần dữ liệu có thể đã được sao chép do binding, event, callback hoặc serialization. Xóa `password = ""` giúp app **ngừng tham chiếu** tới một bản sao nhưng **không là bằng chứng mọi byte đã được ghi đè bằng 0**.

Vì vậy, biện pháp hữu hiệu là **giảm số bản sao**, giữ secret trong phạm vi hẹp, không serialise và không gửi qua những tầng không cần biết. Đừng thiết kế một “cơ chế zeroize” giả dựa vào `String.replace` rồi tuyên bố bộ nhớ tuyệt đối không còn secret.

### 13.2. Password nên được xóa khi nào?

- Khi login thành công và app chuyển sang màn hình khác.
- Khi user hủy form hoặc đăng xuất.
- Khi phiên đăng nhập/đổi account khiến secret cũ không còn liên quan.
- Khi màn hình đăng nhập được tạo lại sau process death: tốt hơn để password **trống**, không tự lấy từ saved state.
- Khi authentication use case hết nhu cầu: hủy tham chiếu của chính tầng đó, không sao chép vào retry queue.

Không cần xóa tất cả ngay khi một request chưa hoàn thành nếu UX cần cho người dùng sửa rồi thử lại; đây là trade-off cần định nghĩa. Nhưng **không ghi password vào hàng đợi offline để “đăng nhập tự động khi có mạng”**.

## 14. Android Keystore: nơi bảo vệ khóa, không phải kho String tùy ý

**Android Keystore** cung cấp cơ chế sinh/lưu và sử dụng các khóa mật mã với chính sách bảo vệ phù hợp thiết bị. Nó không có API đơn giản như `keystore.putPassword("secret")` để tự biến mọi giá trị thành an toàn.

Một thiết kế phiên có thể là:

~~~mermaid
flowchart TD
    LOGIN["Password/Passkey login qua TLS"] --> SESSION["Server cấp token/session"]
    SESSION --> RAM["Access token ngắn hạn trong bộ nhớ"]
    SESSION --> CHECK{"Cần duy trì phiên sau restart?"}
    CHECK -->|Không| END["Không persist credential"]
    CHECK -->|Có| ENC["Mã hóa/Storage được thiết kế với Android Keystore-backed key"]
    ENC --> STORE["App-private data, backup policy phù hợp"]
    STORE --> REOPEN["App mở lại, kiểm tra expiry/rotation"]
    REOPEN --> RAM
    LOGOUT["Logout/revoke"] --> DELETE["Xóa token và storage của account"]
~~~

### 14.1. Những giới hạn cần hiểu

- KeyStore thường bảo vệ **khóa**, còn giá trị token có thể cần được mã hóa và lưu riêng bằng thiết kế đã được đánh giá; không tự kết hợp AES mode/nonce/backup sai.
- Một số khóa bị ảnh hưởng bởi khóa màn hình, authentication, hardware capability hoặc thay đổi thiết bị. Bắt buộc có chiến lược **key invalidation và reauthentication**.
- Dữ liệu mã hóa đã được backup sang thiết bị khác **có thể không giải mã được** nếu key không được di chuyển; cần cấu hình Auto Backup/data extraction rules và test restore.
- Một token được mã hóa vẫn là **bearer credential** khi giải mã trong phiên; phải có expiry, rotation, revocation, giới hạn phạm vi và bảo vệ đường truyền.
- `EncryptedSharedPreferences` của AndroidX Security Crypto đã được **đánh dấu deprecated trong các phiên bản tài liệu hiện hành**. Không giới thiệu một API deprecated như “chuẩn mới duy nhất”. Chọn cơ chế lưu an toàn đang được hỗ trợ dựa trên dependency thực tế và threat model của dự án.

**Không lưu trực tiếp password gốc chỉ vì KeyStore có thể mã hóa nó.** Đa số luồng login nên chỉ xử lý password để xác thực rồi dùng token/session thích hợp.

### 14.2. Android backup và account isolation

Bản ghi offline cho account A cần tách khỏi credential của B. Khi logout hoặc đổi account, quyết định xóa những dữ liệu nào, có thể giữ những nội dung đã commit nhưng chưa sync theo quy định nghiệp vụ hay không, và **không để B xem dữ liệu của A**. Keystore/backup không tự thực hiện account-level authorization trong app.

## 15. Apple Keychain: credential theo service, account và access policy

**Keychain Services** được dùng để lưu các loại bí mật khi cần, như token phiên. `UserDefaults`, `@AppStorage` và `@SceneStorage` không phù hợp cho password/token nhạy cảm.

Ví dụ thao tác thêm **session token** với Keychain, không phải lưu mật khẩu người dùng:

~~~swift
import Foundation
import Security

func saveSessionToken(
    _ token: String,
    accountId: String
) -> OSStatus {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.delivery.session",
        kSecAttrAccount as String: accountId,
        kSecAttrAccessible as String:
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly,
        kSecValueData as String: Data(token.utf8)
    ]

    return SecItemAdd(query as CFDictionary, nil)
}
~~~

**Giới hạn và yêu cầu triển khai:**

- `SecItemAdd` có thể trả `errSecDuplicateItem` nếu cùng service/account đã tồn tại. Production cần đường `SecItemUpdate` phù hợp để thay token và kiểm tra OSStatus; không giả định add luôn thành công.
- `kSecAttrAccessibleWhenUnlockedThisDeviceOnly` chọn một mức bảo vệ chặt hơn, nhưng có thể **không cho đọc token khi thiết bị đang khóa**. Nếu tác vụ nền hợp lệ cần token khi khóa, phải phân tích và chọn access class khác theo threat model, không tắt bảo vệ tùy tiện.
- Token đã được chuyển thành `Data`/`String` trong bộ nhớ khi xử lý; Keychain giúp bảo vệ **lưu trữ**, không ngăn code của chính ứng dụng log token.
- Khi logout, phải xóa hoặc vô hiệu credential liên quan và xử lý revoke phía server; không chỉ che màn hình.
- Không dựa vào hành vi xóa app để khẳng định mọi Keychain item bị xóa trong mọi kịch bản cài lại/khôi phục; ứng dụng cần policy vòng đời credential và trạng thái tài khoản.

### 15.1. Passcode, biometrics và Keychain khác nhau

Face ID/Touch ID hoặc Android BiometricPrompt có thể được dùng để **yêu cầu người dùng xác nhận mở khóa một bí mật/token hoặc khóa**, tùy policy. Chúng không tự cung cấp authorization của backend cho đơn hàng và không thay thế việc kiểm tra quyền sau khi account đã đổi hoặc token hết hạn.

Một nút “Dùng sinh trắc học” không nên giữ mật khẩu gốc trong `UserDefaults` rồi mới hiển thị dialog biometric. Cần dùng cơ chế bảo vệ credential phù hợp với SDK.

## 16. Khi truyền qua mạng: gửi tối thiểu và tránh đường vòng

Mật khẩu được nhập để xác thực với server phải đi theo luồng network có bảo vệ:

1. Dùng **HTTPS/TLS** theo cấu hình an toàn, có xử lý lỗi chứng chỉ; không tắt certificate validation để “debug đăng nhập”.
2. Không đặt password/access token trong **URL path hoặc query string**; URL có thể rơi vào history, log/proxy, crash traces và công cụ phân tích.
3. Không đính kèm password vào **deep link, PendingIntent, notification extras, navigation arguments hoặc analytics event**.
4. Chỉ gửi những trường bắt buộc trong **request body** phù hợp; cẩn thận thư viện HTTP có interceptor log body khi debug.
5. Backend mới là nơi xác thực credential, áp dụng throttling/rate limiting, session policy và lưu password verifier theo thuật toán/password hashing thích hợp.
6. Nếu dùng OAuth/OIDC native flow, dùng **Authorization Code + PKCE** và browser/auth session theo chuẩn, không tự thu thập mật khẩu của IdP trong WebView tùy tiện.
7. Tránh “mã hóa tự chế” hoặc hash password ở client rồi gửi hash như một password mới: nếu server chấp nhận hash như credential, giá trị ấy có thể bị replay. TLS và giao thức authentication chuẩn vẫn cần thiết.

### 16.1. Tránh retry password trong tác vụ nền

Một request đăng nhập có thể thất bại do mất mạng. **Không serialize password vào WorkManager/BGTaskScheduler input data** để tự gửi sau vài giờ. Trả lỗi có thể hiểu được cho người dùng và cho phép chủ động thử lại. Sau khi có session hợp lệ, các task nền nên dùng credential phù hợp, được cấp phạm vi, có thể bị thu hồi, chứ không mang password gốc.

### 16.2. Token và quyền truy cập là hai lớp khác nhau

Có một access token hợp lệ không có nghĩa account được phép xem mọi đơn. Sau login/restart/deep link, API vẫn phải kiểm tra authorization; local cache phải được scope theo account. Không cho account B mở dữ liệu của A chỉ vì cả hai dùng cùng thiết bị và cùng file app-private.

## 17. Log, analytics, crash report và bên thứ ba

**Lỗ hổng phổ biến:** dev thêm `Log.d("Login", "state=$state")` để điều tra form, trong khi `state` chứa cả `password`. Log này có thể được ghi trong bản debug, CI, bug report hoặc crash reporter; trường password bị che trên UI vẫn vô nghĩa.

### 17.1. Sự kiện an toàn và sự kiện không nên có

| Sự kiện | Có thể thu thập | Không được gửi |
| --- | --- | --- |
| LoginAttempt | Event ID ngẫu nhiên, thời điểm tương đối, loại flow, outcome code | Password, OTP, access/refresh token, toàn request body |
| LoginFailure | Loại lỗi tổng quát, network/validation/server | Giá trị password, user secret, raw response chứa token |
| PasswordRevealUsed | Chỉ khi có mục đích rõ và privacy review; thậm chí tốt hơn là không theo dõi | Chuỗi password hoặc số ký tự chi tiết dùng để fingerprint user |
| AutofillSucceeded | Sự kiện tổng quát theo nhu cầu sản phẩm | Giá trị được Autofill điền |
| SessionExpired | Mã nguyên nhân không nhạy cảm, correlation ID phù hợp | Token, tài khoản khác, toàn headers |
| FileUploadFailed | Operation ID được kiểm soát, status/retry count | Ảnh nguyên gốc, vị trí, mật khẩu/token |

### 17.2. Allowlist thay vì “log mọi thứ rồi redact”

Cách làm hiệu quả hơn là **chỉ log những field đã được phê duyệt**, thay vì ghi toàn body rồi dùng regex tìm mật khẩu. Secret có thể ở dạng URL encoded, JSON nested, header hoặc chuỗi được mã hóa, khiến regex bỏ sót.

Không để `toString()` của data class chứa password vô tình bị đẩy vào debug log. Với Kotlin, dùng kiểu riêng cho credential và không in secret trong `toString`; với Swift, tránh logging full model/description khi chứa password. Những kiểm tra này cũng phải áp dụng cho crash breadcrumbs, analytics SDK, session replay, error-reporting middleware và HTTP logging interceptors.

### 17.3. Debug build không là ngoại lệ

Một bản debug có thể dùng tài khoản thật để tái hiện lỗi. Không bật log plaintext mật khẩu vì nghĩ “chỉ debug”, và đừng đưa trace chứa secret vào issue tracker. Dùng fake secret từ fixture và có công cụ quét artifact build/test log trước khi chia sẻ.

## 18. Vòng đời màn hình, background, saved state và đổi tài khoản

~~~mermaid
flowchart TD
    START["Mở màn Login"] --> EMPTY["Password field rỗng"]
    EMPTY --> TYPE["User nhập / Autofill có kiểm soát"]
    TYPE --> SUBMIT["Auth use case qua TLS"]
    SUBMIT -->|Success| SESSION["Session/token theo policy"]
    SESSION --> CLEAR["Xóa tham chiếu password ở UI, rời form"]
    SUBMIT -->|Failure| ERROR["Thông báo lỗi không lộ password"]
    ERROR --> TYPE
    TYPE -->|Cancel / Logout / App mất scope| CLEAR2["Xóa UI secret theo policy"]
    CLEAR --> HOME["Dữ liệu theo account hiện hành"]
    CLEAR2 --> EMPTY
~~~

**Có hai loại “remember”:**

- **Remember user/session:** app có thể nhớ một user ID không nhạy cảm hoặc duy trì session bằng token được lưu phù hợp theo policy.
- **Remember raw password:** app tự lưu secret vào storage để lần sau điền lại. **Không chọn mặc định**; để credential provider/password manager xử lý khi có thể.

### 18.1. Rotate và process death

Android Activity có thể được recreate khi xoay màn; iOS View/scene có thể được tái tạo. Bản nháp UI thông thường có thể cần khôi phục, nhưng password không bắt buộc phải khôi phục. Một thiết kế an toàn đơn giản là **password rỗng sau recreation/process death**, session được đọc riêng từ kho credential nếu hợp lệ.

Đừng đưa password vào `SavedStateHandle`, `rememberSaveable`, `@SceneStorage` hoặc iOS state restoration archives chỉ để làm test “form không mất chữ”. Nếu quyết định giữ password trong RAM qua một đổi cấu hình vì UX đặc thù, phải đánh giá phạm vi, thử memory và không coi đó là lưu trữ bền vững.

### 18.2. Khi màn vào nền

- Đưa reveal về ẩn khi user rời màn hoặc app chuyển nền theo policy.
- Bảo vệ những màn hình nhạy cảm trong app switcher khi cần; tránh hiện OTP/token ở notification.
- Không tự dump state vào saved instance state/log.
- Khi app mở lại, xác minh session expiry và quyền tài khoản; màn login không được tự submit lại password từ lifecycle callback.
- Nếu backend cần reauthentication, yêu cầu input hoặc dùng credential/passkey flow phù hợp, không truy xuất một password đã lưu tạm vào DB.

### 18.3. Khi đăng xuất hoặc đổi tài khoản

Xóa/hủy credential phiên ở client theo policy, revoke/rotate phía server, clear state đang hiển thị và tách cache dữ liệu nghiệp vụ theo account. Nếu vẫn còn outbox offline của account A, không để worker chạy bằng token của B rồi gửi biên bản A sang tài khoản B. Việc account B đăng nhập **không làm nội dung của A trở nên được phép xem**.

## 19. Hướng dẫn kiểm thử: logic, UI, OS và backend

Một màn password field che ký tự là chưa đủ. Cần kiểm tra **giá trị không đi tới nơi không được phép**.

### 19.1. Unit tests không dùng mật khẩu thật

Tạo fake auth backend và fixture `"ExampleOnly-73!NotARealCredential"`. Unit test các chính sách:

- Submit không gọi hai lần khi user nhấn button và IME Done gần nhau.
- Validation không tự trim password; Unicode/space được truyền đúng theo hợp đồng server.
- Sau auth success, UI state không còn password; auth error không chứa password.
- Không có `password` trong event analytics.
- Login failure không tự kích hoạt WorkManager lưu credential để retry nền.
- Đổi account/hết phiên xóa session phù hợp, không chuyển token A sang request của B.

Ví dụ Kotlin minh họa guard submit, không in secret:

~~~kotlin
class LoginSubmitGate {
    private var submitting = false

    @Synchronized
    fun tryBegin(): Boolean {
        if (submitting) return false
        submitting = true
        return true
    }

    @Synchronized
    fun finish() {
        submitting = false
    }
}

// Ví dụ riêng để unit test gate:
// check(gate.tryBegin())      // lần đầu true
// check(!gate.tryBegin())     // lần thứ hai false
// gate.finish()               // giải phóng khi xử lý kết thúc
~~~

Đây là ví dụ **tối giản** cho một đối tượng gate tồn tại đúng scope và một luồng xử lý. Trong kiến trúc production, auth use case/ViewModel phải quản lý state machine và cancellation/retry đồng nhất; **đừng tạo LoginSubmitGate mới mỗi lần click** rồi nghĩ đã chống trùng. Mọi lỗi/cancellation phải gọi `finish` một cách an toàn.

### 19.2. Android instrumentation / Compose UI Test

| Kiểm thử | Assert |
| --- | --- |
| InputType/password transformation | Mặc định che, keyboard nhận loại password, không dùng text plain bất cẩn |
| Autofill | Dịch vụ gợi ý đúng tên người dùng/mật khẩu, không ghi secret vào analytics |
| Reveal | Nút Hiện/Ẩn không thay đổi dữ liệu, focus/IME ổn định |
| Rotate | Mật khẩu không rơi vào saved state; UI/password lifetime đúng policy |
| Android FLAG_SECURE nếu áp dụng | Window có flag trên màn hình nhạy cảm; screenshot theo OS/thiết bị mục tiêu |
| Clipboard sensitive flag | Nếu tính năng cho copy mã, preview được đánh dấu sensitive; clip vẫn là secret |
| TalkBack/font lớn | Label, error và nút reveal đọc được; focus không lộ giá trị |
| Logout/account switch | Secret/token cũ không được dùng trong request account mới |

### 19.3. iOS XCTest / XCUITest

- `SecureField` và `UITextField.isSecureTextEntry` hiển thị và nhập đúng; reveal nếu có không làm mất focus.
- Password AutoFill có thể điền trường khi có credential provider phù hợp; màn tạo password dùng `newPassword`.
- VoiceOver đọc “Mật khẩu” và trạng thái input phù hợp mà không công bố toàn chuỗi không cần thiết.
- Khi app đi background/scene inactive, reveal và snapshot xử lý đúng policy.
- Keychain token được lưu/đọc/xóa theo service/account/access class; không đọc được khi khóa thiết bị nếu class đã chọn quy định vậy.
- Không có password/OTP/token trong crash logs, unified logging hay analytics fixture.
- Khi account A logout rồi B login, cache/worker của A không thể chạy dưới quyền B.

### 19.4. Kiểm thử thiết bị thật và giới hạn của giả lập

Keyboard bên thứ ba, password provider, biometric, app switcher, screen recording, backup/restore và Data Protection có hành vi phụ thuộc OS/device. Simulator/emulator hữu ích nhưng **không chứng minh toàn bộ nền tảng thật**. Cần ghi cụ thể OS version, API level, deployment target, app signing, credential provider, backup state và cách thiết lập dữ liệu fixture.

**Không dùng mật khẩu production trong screenshot hay hồ sơ test**; dùng tài khoản giả và server test có dữ liệu kiểm soát.

## 20. Ma trận kiểm thử bảo vệ nhập liệu và không lưu bí mật

| ID | Điều kiện / thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| PW-01 | Mở màn Login lần đầu | Password che mặc định, label truy cập được |
| PW-02 | Bật Hiện rồi Ẩn | Giá trị không đổi; trạng thái reveal rõ, không crash |
| PW-03 | Nhập mật khẩu Unicode, space, rất dài | Không trim/ngầm đổi giá trị trái hợp đồng |
| PW-04 | Paste từ password manager | Nhập được đầy đủ; app không tự chặn paste |
| PW-05 | Android Autofill provider đang bật | Gợi ý đúng trường, không nhầm password với email |
| PW-06 | iOS Password AutoFill | `textContentType` phù hợp, không lộ trong logs |
| PW-07 | Tạo mật khẩu mới | NewPassword hint và khả năng tạo mật khẩu mạnh |
| PW-08 | OTP đến qua Autofill | Không ghi OTP vào DB/log, xử lý hết hạn |
| PW-09 | Bấm Login và IME Done gần nhau | Một auth attempt logic, không spam server |
| PW-10 | Auth sai | Thông báo chung đúng; password không nằm trong error/analytics |
| PW-11 | Auth thành công | UI secret được clear theo policy, không vào saved state |
| PW-12 | Rotate / Activity recreate | Không restore password từ Bundle, không tự submit |
| PW-13 | iOS View/scene recreate | Không restore password từ SceneStorage/UserDefaults |
| PW-14 | App background khi password đang reveal | Che/snapshot theo policy, không hiện plaintext ngoài ý định |
| PW-15 | Android screenshot với FLAG_SECURE nếu dùng | Hành vi phù hợp, đánh giá cả UX screen sharing |
| PW-16 | iOS screenshot/recording khi reveal | Không khẳng định có chặn tuyệt đối; đánh giá dữ liệu đang thấy |
| PW-17 | Copy recovery code do user yêu cầu | Clipboard có cảnh báo/mờ preview trên Android hỗ trợ |
| PW-18 | Clipboard bị app khác thay sau khi copy | App không tự xóa nội dung mới của user |
| PW-19 | Log/debug HTTP request body | Không chứa password, token, OTP hoặc Authorization header |
| PW-20 | Crash report sau Login failure | Không đính kèm form state/secret |
| PW-21 | Access/refresh token hết hạn | Session xử lý expiry/rotation, yêu cầu đăng nhập lại khi cần |
| PW-22 | KeyStore key invalidated / backup restore | Không crash hoặc bỏ qua bảo mật; fallback reauth an toàn |
| PW-23 | Keychain item không truy cập lúc khóa | Xử lý theo access class; không tự giảm bảo vệ |
| PW-24 | App offline trước khi Login | Không đưa password vào hàng đợi WorkManager/BGTask |
| PW-25 | User A logout, B login | Không dùng credential/cache/outbox của A dưới quyền B |
| PW-26 | Thử passkey rồi cancel | Có fallback phù hợp, không tạo session giả |
| PW-27 | TalkBack/VoiceOver + font lớn | Password label, nút reveal, lỗi đọc được và không lộ secret |
| PW-28 | Gỡ/cài lại hoặc reset app data | Session/persisted credential theo policy, không giả định mọi storage tự xóa |
| PW-29 | User đổi mật khẩu server | Token/session cũ thu hồi theo chính sách, không còn auto-login bằng credential sai |
| PW-30 | Background sync biên bản offline | Worker chỉ dùng token/scope được phép; không cần password gốc |

Mỗi ca cần kèm **OS/version, build variant, credential provider, network/backup state, account và bằng chứng quan sát**. Một UI test có thể assert trường được che nhưng không có quyền đọc toàn crash storage của thiết bị; cần phối hợp test tự động, kiểm tra log/telemetry bằng môi trường kiểm soát và threat review.

## 21. Bài thực hành: biểu mẫu đăng nhập của Delivery

### 21.1. Bối cảnh giả định

Nhóm phát triển **Delivery** với Android Kotlin (một màn Compose và một màn XML cũ) cùng iOS SwiftUI (có UIKit login cũ). Nhân viên **A** đăng nhập để xem đơn `73`; nhân viên **B** có tài khoản khác trên cùng thiết bị. Sau đăng nhập, A có thể lưu biên bản offline vào outbox bằng operation ID `op-73`; server trả biên nhận `BB-73` khi đồng bộ hoàn tất. **Password của A không phải một phần của outbox.**

Dữ kiện sản phẩm:

- Màn Login gồm username/email, password, nút Hiện/Ẩn, Đăng nhập, Quên mật khẩu.
- Login server dùng HTTPS và trả access token ngắn hạn cùng refresh token theo chính sách phiên đã được thiết kế.
- Người dùng có thể dùng Password AutoFill hoặc chọn passkey trên thiết bị hỗ trợ.
- Ứng dụng phải hỗ trợ offline **sau khi có phiên hợp lệ và dữ liệu cache phù hợp**, nhưng không cần login bằng cách gửi một password đã cất sẵn offline.
- Một số request thất bại khi mạng rớt; app cần xử lý loading/error mà không đưa password vào background task.
- Môi trường test dùng password giả `ExampleOnly-73!NotARealCredential` và account test, **không dùng dữ liệu thật**.

### 21.2. Nhiệm vụ người học

1. Vẽ **data-flow diagram** từ secure input → auth use case → TLS backend → session store. Đánh dấu đường nào không được đưa password đi qua.
2. Viết Android XML `EditText` với `textPassword` và Autofill hint; bổ sung Compose field có `PasswordVisualTransformation`, keyboard type và `ContentType.Password`.
3. Viết SwiftUI `SecureField` và UIKit `UITextField.isSecureTextEntry` với `textContentType` tương ứng; mô tả tác động của nút reveal.
4. Lập policy về việc giữ/xóa password qua xoay màn, process death, chuyển nền, Login failure và Logout.
5. Thiết kế session token storage **không lưu password gốc**: giải thích vai trò Keystore, Keychain, thời hạn token, rotation/revoke, khả năng access khi thiết bị khóa.
6. Kiểm tra các rủi ro Clipboard/screenshot/Recents/analytics/crash SDK; nêu rõ **giới hạn** của FLAG_SECURE và Android sensitive-clipboard flag.
7. Thiết kế luồng offline: `op-73` và biên bản được lưu nhưng password không bao giờ đi vào outbox; khi đổi A → B không gửi dữ liệu A bằng token B.
8. Lập ít nhất **15 ca kiểm thử** từ PW-01…PW-30, có cả Autofill, Unicode, accessibility, key invalidation, backup, logging, process death và account switch.
9. Đề xuất cách hỗ trợ passkey trên Android/iOS và phương án fallback phù hợp khi user hủy flow/thiết bị không hỗ trợ.
10. Nêu những phần có thể chia sẻ trong Flutter/React Native/KMP và những phần phải qua native credential provider, biometric, KeyStore/Keychain.

### 21.3. Hướng tự đối chiếu

| Chủ đề | Hướng giải đạt |
| --- | --- |
| Password UI | Che mặc định, loại input đúng, reveal rõ và accessible |
| Autofill | Không bị chặn paste/provider; đúng username/password/newPassword |
| Lưu trữ | Không persist raw password; token chỉ được lưu khi cần và bảo vệ |
| State restore | Password không vào Bundle/SavedStateHandle/SceneStorage |
| Clipboard | Tránh copy không cần; sensitive extra chỉ là **preview hint** |
| Screenshot | FLAG_SECURE là bảo vệ bổ sung của Android; iOS không có API tổng quát tương đương |
| Network | TLS, không password trong URL/log/analytics, không tự hash thay giao thức |
| Offline | Không queue password; biên bản/outbox theo đúng tài khoản |
| Retry | Auth failure cho user thử lại có kiểm soát, không tự background retry password |
| Account | Logout/revoke/clear đúng scope; user B không thấy cache A |
| QA | Fake credential, unit/UI/device/log/backup test và a11y |
| Đa nền tảng | Chia sẻ policy/domain, native adapters cho SDK credential/storage |

**Tiêu chí đạt:** khi mật khẩu đang nhập, không xuất hiện trong bất kỳ artifact log, saved-state, DB, backup, crash/analytics hoặc offline job nào do ứng dụng tạo; Autofill và accessibility vẫn hoạt động phù hợp. Sau đăng nhập, session hoạt động theo đúng chính sách và dữ liệu của A không bị B truy cập.

## 22. Sai lầm thường gặp và phương án sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Password có dấu chấm nên coi là mã hóa | Log/RAM/network vẫn có plaintext | Tách visual masking khỏi bảo vệ dữ liệu |
| Lưu password vào SharedPreferences/UserDefaults | Secret tồn tại lâu, dễ rò rỉ | Dùng credential provider/session token phù hợp |
| Password nằm trong `toString()` của UI state | Log/crash report lấy toàn chuỗi | Hạn chế state chứa secret, chỉ log allowlist |
| Cho password vào `rememberSaveable` để không mất khi rotate | Secret vào saved-state mechanism | Không restore raw password |
| Chặn paste/Autofill để “an toàn” | User phải nhập mật khẩu yếu/dễ đoán | Hỗ trợ manager, secure input traits |
| Chuyển inputType khi reveal mà không test | Mất focus, autofill và selection | Dùng component chuẩn, test IME |
| Tự copy password vào clipboard | Rò qua preview/app khác | Không copy không cần; hint nếu user chủ động |
| Coi sensitive-clip flag là mã hóa clipboard | Chủ quan với copy/paste | Chỉ là preview hint |
| Chặn screenshot rồi bỏ qua log | Vẫn rò secret trong telemetry | Threat model đa lớp |
| Coi Android FLAG_SECURE bảo vệ iOS | Thiết kế sai platform | iOS dùng SecureField và biện pháp UI/scene khác |
| Tắt TLS verification trong debug | Credential dễ bị MITM | Dùng TLS đúng và test certificates |
| Gửi password trong URL để “dễ trace” | Rò qua history/log | Request body phù hợp, không log |
| Coi KeyStore là nơi lưu String trực tiếp | Thiết kế mã hóa sai | KeyStore bảo vệ khóa, storage cần thiết kế |
| Mặc định dùng API lưu trữ đã deprecated | Nợ bảo trì và rủi ro tương thích | Kiểm tra tài liệu/dependency hiện hành |
| Lưu token mà không có revoke/expiry | Phiên có thể kéo dài ngoài kiểm soát | Session policy, rotation/revocation |
| Force-stop/restart rồi tự submit password | Đăng nhập lại không có user intent | Không queue raw password trong background |
| Đổi account mà worker dùng token hiện tại | Gửi dữ liệu account A dưới quyền B | Bind jobs/outbox vào account đúng |
| Test bằng credential production | Mật khẩu thật rơi vào artifact | Fake account, môi trường test riêng |

## 23. Checklist phát hành, câu hỏi và tài liệu chính thức

### 23.1. Checklist nghiệm thu

- [ ] Password field dùng API secure của Android/iOS, che mặc định và có nhãn truy cập được.
- [ ] Reveal/Hide hoạt động đúng với IME, Unicode, paste, autofill, font lớn và screen reader.
- [ ] Không vô hiệu hóa password managers và passkeys chỉ để đơn giản hóa giao diện.
- [ ] Không persist mật khẩu gốc trong SharedPreferences, DataStore, Room, UserDefaults, Core Data, Bundle hoặc SceneStorage.
- [ ] Secret không xuất hiện trong navigation arguments, deep link, notification, crash/log/analytics.
- [ ] Code không log body/Authorization header của request xác thực; cả debug và production.
- [ ] HTTPS/TLS được xác minh, không tự tắt certificate checks hay tạo crypto client tùy tiện.
- [ ] Clipboard/recovery code và screenshot/screen recording được đánh giá đúng giới hạn nền tảng.
- [ ] Token chỉ được persist khi cần, có protection, account scope, expiry, rotation/revocation và backup policy.
- [ ] Android Keystore được dùng đúng trách nhiệm bảo vệ key; tránh hướng dẫn lưu trữ đã deprecated.
- [ ] Apple Keychain dùng service/account/accessibility class phù hợp với yêu cầu foreground/background.
- [ ] Không có login password nằm trong WorkManager/BGTaskScheduler, offline outbox hoặc task input.
- [ ] Khi login thất bại, password không lọt vào error state/telemetry; người dùng có thể chủ động thử lại.
- [ ] Khi logout/đổi tài khoản, token và cache được clear hoặc cô lập đúng; không lộ dữ liệu của user khác.
- [ ] Recreate/process death không vô tình gửi lại request auth hoặc restore secret từ saved state.
- [ ] QA sử dụng fake credentials, test autofill/provider, accessibility, backup/restore và thiết bị thật.
- [ ] Có kế hoạch ứng cứu/thu hồi session khi lộ token, không chỉ xóa input UI.

### 23.2. Câu hỏi tự kiểm tra

1. Vì sao `PasswordVisualTransformation` hoặc `SecureField` không bảo đảm password không rò qua logging?
2. Khi tạo password mới, tại sao cần `NewPassword`/`.newPassword` thay vì luôn `Password`?
3. Vì sao chặn paste và Autofill có thể làm bảo mật của người dùng kém hơn?
4. `ClipDescription.EXTRA_IS_SENSITIVE` có ngăn app khác truy cập clipboard không?
5. Android Keystore lưu khóa khác gì lưu access token?
6. Vì sao không nên dùng `rememberSaveable` hoặc `@SceneStorage` cho password?
7. Khi ứng dụng đi nền trong trạng thái reveal, điều gì phải kiểm tra?
8. Khi iOS Keychain chọn `WhenUnlockedThisDeviceOnly`, tác vụ nền lúc máy khóa có thể gặp vấn đề gì?
9. Nếu backend đã cấp session, có cần tiếp tục giữ raw password để chạy WorkManager không?
10. Sau khi account A đăng xuất và B đăng nhập, quyền truy cập cache/outbox phải xử lý thế nào?

**Đáp án định hướng:** (1) masking chỉ che UI, code/SDK vẫn có thể đọc giá trị; (2) hỗ trợ password creation và manager đúng ngữ cảnh; (3) ngăn password mạnh/ngẫu nhiên do provider cung cấp; (4) không, chỉ hint che preview; (5) Keystore quản lý key và policy, token cần storage/cơ chế mã hóa riêng; (6) saved-state không phải kho secret; (7) screenshot/app switcher/scene state và reset reveal; (8) có thể không truy cập token khi thiết bị khóa; (9) không, task dùng session credential phù hợp; (10) clear/cô lập theo account và authorize lại.

### 23.3. Tài liệu tham khảo

Tài liệu chính thức và những điểm cần đối chiếu theo phiên bản SDK:

- Android — [Autofill in Compose](https://developer.android.com/develop/ui/compose/text/autofill): `ContentType.Username`, `ContentType.Password`, `NewPassword` và hành vi Autofill trên Compose.
- Android — [Saving UI state](https://developer.android.com/topic/libraries/architecture/views/activity-lifecycle-views) và [View.saveEnabled](https://developer.android.com/reference/android/view/View#attr_android:saveEnabled): kiểm tra cơ chế `EditText` tự lưu state theo view hierarchy và cách tắt với trường bí mật.
- Android — [Credential Manager](https://developer.android.com/identity/sign-in/credential-manager) và [Autofill Credential Manager integration](https://developer.android.com/identity/autofill/credential-manager-autofill): mật khẩu, passkeys và integration theo SDK hỗ trợ.
- Android — [Secure sensitive activities](https://developer.android.com/security/fraud-prevention/activities): tác dụng, giới hạn và tình huống dùng `FLAG_SECURE`.
- Android — [ClipDescription.EXTRA_IS_SENSITIVE](https://developer.android.com/reference/android/content/ClipDescription#EXTRA_IS_SENSITIVE): rendering hint, không phải encryption/permission barrier.
- Android — [EncryptedSharedPreferences API](https://developer.android.com/reference/androidx/security/crypto/EncryptedSharedPreferences): kiểm tra trạng thái deprecated và ràng buộc backup; tránh mặc định dùng trong dự án mới.
- Apple — [SwiftUI SecureField](https://developer.apple.com/documentation/swiftui/securefield) và [Password AutoFill](https://developer.apple.com/documentation/security/enabling-password-autofill-on-a-text-input-view): hiển thị nhập bí mật và `textContentType`.
- Apple — [UITextInputTraits.isSecureTextEntry](https://developer.apple.com/documentation/uikit/uitextinputtraits/issecuretextentry): hành vi secure text của UIKit.
- Apple — [Adding a password to the Keychain](https://developer.apple.com/documentation/security/adding-a-password-to-the-keychain) và [Keychain Services](https://developer.apple.com/documentation/security/keychain-services): lưu/đọc credential theo service/account/access policy.

**Kết luận:** bảo vệ trường mật khẩu không dừng ở việc che ký tự. Một ứng dụng Android/iOS đáng tin cậy phải **giảm số lần và phạm vi chạm vào secret, dùng secure input cùng Autofill, giữ password ngoài lưu trữ/telemetry không cần thiết, quản lý session/token đúng nền tảng và kiểm thử vòng đời/offline/đổi tài khoản**. Khi người dùng đăng nhập xong, app nên tiếp tục công việc bằng một session được thiết kế có thể thu hồi, thay vì mang mật khẩu gốc xuyên suốt các màn hình và tác vụ nền.

