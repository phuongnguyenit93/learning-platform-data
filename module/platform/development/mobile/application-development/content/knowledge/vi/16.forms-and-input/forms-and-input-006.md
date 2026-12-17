# Hỗ trợ autofill và trình quản lý thông tin xác thực theo nền tảng

> **Chương:** Biểu mẫu và nhập liệu  
> **Phạm vi:** Xây biểu mẫu đăng nhập/đăng ký trên Android và iOS có thể phối hợp với hệ thống tự động điền, trình quản lý mật khẩu, passkey và xác thực theo nền tảng. Trọng tâm là trải nghiệm nhập liệu, bảo mật, quản lý phiên, khả năng truy cập và kiểm thử trên thiết bị. Bài học đặt trong bối cảnh thiết kế, kiểm thử, phát hành ứng dụng di động native hoặc đa nền tảng, có lưu trữ ngoại tuyến và tác vụ nền.

Người dùng không nên phải nhớ và gõ lại mật khẩu dài mỗi lần mở ứng dụng. Trên điện thoại, hệ điều hành và các trình quản lý thông tin xác thực có thể **gợi ý tên tài khoản**, **tự điền mật khẩu**, **tạo mật khẩu mạnh**, **cung cấp mã xác thực một lần** hoặc giúp đăng nhập bằng **passkey**. Để những trải nghiệm này hoạt động an toàn, ứng dụng phải mô tả đúng **ngữ nghĩa của các trường**, nhận credential từ cơ chế đáng tin, kiểm chứng đăng nhập trên máy chủ và xử lý mọi trường hợp người dùng hủy, chưa lưu credential hoặc không có mạng.

Bài học sử dụng ứng dụng giả định **FieldNotes**: kỹ thuật viên đăng nhập trước khi xem các biên bản thiết bị đã được phân quyền. Ứng dụng Android và iOS hỗ trợ mật khẩu và có thể bổ sung passkey. Sau khi xác thực, kỹ thuật viên tạo biên bản và ảnh ngoại tuyến; việc lưu biên bản trên thiết bị **không đồng nghĩa** đã xác thực lại với máy chủ hoặc đã đồng bộ thành công. Ví dụ tên miền **fieldnotes.example**, tài khoản thử và mã biên bản trong bài đều là dữ liệu giả định, không phải một dịch vụ đang vận hành.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **autofill**, **trình quản lý mật khẩu/credential provider**, **Android Credential Manager**, **iOS Password AutoFill**, **passkey** và **phiên đăng nhập**.
2. Gắn **autofill hints/content types** đúng với trường username, email, mật khẩu hiện tại, mật khẩu mới và mã dùng một lần.
3. Xây màn hình XML/Android Views hoặc Jetpack Compose tôn trọng autofill, truy cập bằng bàn phím và trợ năng, không ghi lộ mật khẩu.
4. Thiết kế luồng **đọc/lưu mật khẩu qua Android Credential Manager**, xử lý thành công, hủy và không có credential mà không tự động coi người dùng đã đăng nhập.
5. Giải thích **passkeys/WebAuthn** và việc liên kết app với website bằng **Digital Asset Links** trên Android, **Associated Domains** trên iOS.
6. Hỗ trợ **Password AutoFill trong UIKit/SwiftUI**, dùng **AuthenticationServices** khi triển khai passkey.
7. Phân biệt thông tin xác thực lưu ở provider với **session token** của app, đồng thời xử lý offline, đổi tài khoản, logout và quyền truy cập dữ liệu.
8. Lập ma trận kiểm thử đa thiết bị, nhiều credential providers, nhập liệu thủ công, autofill, passkey và tình huống lỗi bảo mật.

## 1. Bản đồ các cơ chế: không phải “autofill = đăng nhập”

Các thuật ngữ thường bị dùng thay nhau, nhưng chúng có vai trò khác biệt:

| Cơ chế | Công việc chính | Ai kiểm soát? | Điều không tự bảo đảm |
| --- | --- | --- | --- |
| **Autofill** | Điền giá trị thích hợp vào các input dựa trên loại trường và dữ liệu đã lưu. | Hệ điều hành, credential/autofill provider và lựa chọn người dùng. | Giá trị đúng, tài khoản còn hiệu lực, server đã xác thực. |
| **Password manager / credential provider** | Lưu, gợi ý và quản lý thông tin xác thực, có thể cung cấp passkey. | Trình quản lý do người dùng/hệ thống chọn. | Ứng dụng được phép tự đọc mọi mục trong kho mật khẩu. |
| **Android Credential Manager** | API hợp nhất yêu cầu đăng nhập/tạo thông tin xác thực, hỗ trợ mật khẩu, passkey và một số phương thức danh tính tương ứng. | AndroidX + hệ điều hành và các provider được hỗ trợ. | Server chấp nhận kết quả hoặc phiên được thiết lập tự động. |
| **iOS Password AutoFill** | Gợi ý và điền credential vào trường login, hỗ trợ password managers tích hợp. | iOS, Keychain và provider tương ứng. | Ứng dụng lấy được mật khẩu mà không có tương tác/điều kiện thích hợp. |
| **Passkey** | Dùng cặp khóa mật mã công khai để xác thực với một relying party. | Authenticator/credential provider và server xác minh WebAuthn. | Hoàn tất đăng nhập nếu challenge/origin/chữ ký không được backend kiểm chứng. |
| **Session** | Đại diện cho trạng thái người dùng đã được server xác thực, cùng hạn dùng và quyền. | Backend và session management của app. | Một credential còn trong provider sẽ khiến session tự động sống mãi. |

Sự khác biệt quan trọng: **Autofill cung cấp đầu vào; backend quyết định có đăng nhập được hay không.** Một mật khẩu được gợi ý có thể đã bị đổi. Một passkey assertion cần được backend xác minh. Một token đã hết hạn không trở nên hợp lệ chỉ vì màn hình đăng nhập trước đó từng autofill thành công.

### 1.1. Dòng dữ liệu chuẩn

~~~mermaid
flowchart TD
    U["Người dùng mở đăng nhập"] --> UI["Form / nút đăng nhập"]
    UI --> P{"Nguồn thông tin xác thực"}
    P -->|Nhập thủ công| F["Username + password"]
    P -->|Autofill| F
    P -->|Credential Manager / Password AutoFill| C["Credential do người dùng chọn"]
    P -->|Passkey| PK["WebAuthn assertion từ authenticator"]
    F --> API["Backend xác thực và cấp session"]
    C --> API
    PK --> API
    API --> V{"Thành công?"}
    V -->|Có| S["Quản lý session an toàn + kiểm tra phân quyền"]
    V -->|Không| E["Thông báo lỗi, fallback, thử lại"]
    S --> D["Mở dữ liệu FieldNotes được phép truy cập"]
~~~

### 1.2. Ba ranh giới cần tách

1. **Form input:** TextField/EditText/UITextField/SwiftUI SecureField và ngữ nghĩa autofill. Không giữ mật khẩu sau khi không cần thiết.
2. **Credential request:** hệ thống hiển thị chọn credential, tạo password/passkey hoặc trả lỗi/hủy. UI chỉ điều phối, không giả mạo giao diện chọn credential của hệ thống.
3. **Ứng dụng đã xác thực:** backend xác minh và cấp session; repository dùng session theo quyền người dùng/tenant. Session và dữ liệu nghiệp vụ có lifetime riêng.

Đừng gộp cả ba thành một biến **isLoggedIn = passwordField.isNotEmpty()** hoặc **isLoggedIn = autofillSucceeded**.

## 2. Thiết kế trải nghiệm trước khi viết API

### 2.1. Luồng vào tài khoản gồm những trường hợp nào?

| Bước người dùng | Trải nghiệm cần có | Lỗi cần xử lý |
| --- | --- | --- |
| **Đăng nhập mật khẩu** | Username/password có ngữ nghĩa autofill, có thể dán, bàn phím phù hợp, nhãn rõ. | Không có credential đã lưu, điền sai, mạng lỗi, nhiều tài khoản. |
| **Đăng ký** | Gợi ý mật khẩu mạnh, xác nhận yêu cầu backend, có thể đề nghị lưu vào provider. | Mật khẩu bị từ chối, hủy lưu, không có provider, server timeout. |
| **Đổi mật khẩu** | Đánh dấu trường **mật khẩu hiện tại** khác **mật khẩu mới**, cập nhật provider khi phù hợp. | Mật khẩu cũ không hợp lệ, thay đổi trên thiết bị khác, dialog trùng. |
| **Đăng nhập passkey** | Hệ thống cung cấp lựa chọn và xác nhận người dùng; backend kiểm chứng assertion. | Không có passkey, người dùng hủy, challenge hết hạn, thiết bị khác. |
| **Khôi phục tài khoản** | Có đường thay thế khi mất passkey/thiết bị hoặc không thể dùng provider. | Không tiết lộ tài khoản tồn tại, bảo vệ chống chiếm quyền. |
| **Mã dùng một lần (OTP)** | Trường rõ mục đích, cho phép điền/dán mã khi nền tảng có gợi ý. | Mã hết hạn, SMS không tới, nhập thủ công, thử quá số lần. |
| **Đăng xuất/đổi tài khoản** | Xóa session và cache nhạy cảm theo phạm vi tài khoản; không xóa credential của provider một cách ngầm định. | Dữ liệu ngoại tuyến của tài khoản cũ xuất hiện cho tài khoản mới. |

### 2.2. Đừng dùng giao diện đăng nhập tự chế để thay thế UI hệ thống

Khi gọi Credential Manager hoặc AuthenticationServices, hệ điều hành/credential provider có thể hiển thị một **sheet có lựa chọn tài khoản và xác nhận người dùng**. Ứng dụng không nên giả mạo một sheet mang hình dáng giống hệ thống rồi yêu cầu người dùng nhập mã PIN thiết bị hoặc mật khẩu của trình quản lý.

Một ứng dụng vẫn có thể thiết kế trang giới thiệu và nút **“Tiếp tục bằng passkey”**. Nhưng **xác minh khóa, biometric/PIN tại authenticator và màn hình lựa chọn credential** được thực hiện theo API được nền tảng cung cấp.

### 2.3. Luôn có cách dùng khi không có gợi ý

Autofill là tiện ích, không phải yêu cầu bắt buộc để hoàn tất biểu mẫu. Người dùng có thể:

- Chưa cài hoặc chưa kích hoạt provider.
- Không lưu tài khoản của ứng dụng này.
- Không đồng ý lưu mật khẩu sau đăng ký.
- Dùng trình quản lý khác với provider mà nhóm phát triển thường thử.
- Có nhiều tài khoản, cần tự chọn hoặc nhập một tài khoản chưa từng lưu.
- Đang dùng môi trường doanh nghiệp có quản lý thiết bị và chính sách riêng.

Form phải **cho phép nhập/dán mật khẩu thủ công**, có đường **quên mật khẩu/khôi phục** theo chính sách, và xử lý việc người dùng nhấn **Hủy** mà không crash hay mắc kẹt ở loading.

### 2.4. Những gì nên và không nên ghi nhớ

**Có thể nhớ** username không nhạy cảm ở phạm vi app nếu UX/chính sách cho phép; **không nên lưu mật khẩu thô vào SharedPreferences, UserDefaults, SavedStateHandle, Bundle hoặc log**. Nếu người dùng muốn lưu credential, tích hợp với hệ thống credential provider. Session có thể được lưu theo cơ chế bảo vệ thích hợp trong kho do nền tảng cung cấp hoặc thiết kế backend, kèm chính sách token lifetime, rotation và logout.

Việc nhớ một username ở UI không được coi là xác nhận người dùng vẫn đăng nhập; **kiểm tra session** là một bước riêng.

## 3. Android: Autofill Framework cho XML/Views

Với form XML truyền thống, Android Autofill Framework nhận các **autofill hints** và ngữ nghĩa của View để gợi ý dữ liệu. Khả năng hiển thị gợi ý phụ thuộc **phiên bản Android, provider đang chọn, dữ liệu đã lưu, bàn phím và bối cảnh app**.

### 3.1. Trường đăng nhập bằng EditText

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:orientation="vertical"
    android:padding="16dp">

    <EditText
        android:id="@+id/usernameInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/login_username"
        android:inputType="textEmailAddress"
        android:autofillHints="username"
        android:singleLine="true" />

    <EditText
        android:id="@+id/passwordInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:hint="@string/login_password"
        android:inputType="textPassword"
        android:autofillHints="password" />

    <Button
        android:id="@+id/signInButton"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:text="@string/login_action" />
</LinearLayout>
~~~

Các **@string** phải được định nghĩa trong resources. Đây là layout tối giản; sản phẩm thật cần nhãn có thể tiếp cận, scroll/keyboard handling, thông báo lỗi và theme phù hợp. **inputType="textPassword"** giúp hệ thống xử lý nhập mật khẩu và che ký tự hiển thị; nó **không tự bảo vệ mật khẩu nếu code log, lưu sai hoặc gửi qua mạng không an toàn**.

Nếu ứng dụng dùng email làm username, vẫn có thể dùng **autofillHints="username"** để nhận credential theo danh tính tài khoản và kết hợp inputType/email keyboard. Đừng tùy tiện gắn mọi ô “mã số” là password; hint phải phản ánh nội dung trường.

### 3.2. Tạo tài khoản và đổi mật khẩu: hint khác đăng nhập

~~~xml
<EditText
    android:id="@+id/newPasswordInput"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:hint="@string/new_password"
    android:inputType="textPassword"
    android:autofillHints="newPassword" />
~~~

| Loại trường | Hints thường dùng | Điều cần nhớ |
| --- | --- | --- |
| Username đăng nhập | username | Định danh tài khoản đã tồn tại. |
| Password đăng nhập | password | Mật khẩu hiện tại. |
| Username khi tạo tài khoản | newUsername | Cho provider hiểu đây là tài khoản đang tạo. |
| Password mới | newPassword | Gợi ý tạo/lưu mật khẩu mạnh khi provider hỗ trợ. |
| Email liên hệ | emailAddress hoặc ngữ nghĩa phù hợp | Không mặc định email liên hệ cũng là tài khoản đăng nhập. |
| Mã dùng một lần | one-time-code/hint tương ứng với API hỗ trợ | Không đánh dấu mã là mật khẩu lâu dài. |

Tên hint và cách hỗ trợ có thể khác theo framework/AndroidX; với View có thể dùng **View.AUTOFILL_HINT_USERNAME/PASSWORD/NEW_PASSWORD** hoặc hằng của AndroidX tương ứng khi có. Luôn đối chiếu phiên bản API đang dùng.

### 3.3. View Binding không thay đổi nguyên tắc

~~~kotlin
class LoginActivity : ComponentActivity() {
    private lateinit var binding: ActivityLoginBinding

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        binding = ActivityLoginBinding.inflate(layoutInflater)
        setContentView(binding.root)

        binding.signInButton.setOnClickListener {
            val username =
                binding.usernameInput.text?.toString().orEmpty()
            val password =
                binding.passwordInput.text?.toString().orEmpty()
            onSignInRequested(username, password)
        }
    }

    private fun onSignInRequested(username: String, password: String) {
        // Chuyển dữ liệu tới ViewModel/use case.
        // Không log, không lưu mật khẩu vào Bundle/SharedPreferences.
    }
}
~~~

Đoạn trên giả định **activity_login.xml** có ID tương ứng, module đã bật View Binding và import AndroidX phù hợp. **Không xem callback onSignInRequested là đăng nhập thành công**; backend phải xác minh. Với Fragment, binding chỉ sống tới **onDestroyView**, dùng viewLifecycleOwner khi observe state và tránh giữ EditText/context trong ViewModel.

### 3.4. Không tự disable autofill bằng thủ thuật layout

Những cách như **randomize ID mỗi lần mở**, tách mật khẩu thành nhiều EditText ký tự đơn, hoặc chặn paste thường làm người dùng khó dùng trình quản lý và screen reader. Chỉ cấu hình **importantForAutofill** để loại trừ một vùng thực sự không nên được thu thập, như trường có dữ liệu đặc biệt nhạy cảm không thuộc login, khi đã có lý do bảo mật/UX rõ. Đừng áp **noExcludeDescendants** toàn bộ form chỉ để ẩn đề xuất autofill.

### 3.5. Hai cơ chế lưu credential có thể gây dialog trùng

Ứng dụng dùng **Credential Manager CreatePasswordRequest** để đề nghị lưu password nhưng vẫn để dịch vụ Autofill lưu lần nữa có thể hiển thị **hai dialog**. Tài liệu Android gần đây hướng dẫn hint **saveSuppressionCredential** kết hợp với hint chuẩn, khi cần ngăn dialog lưu trùng của *Autofill with Google*. Ví dụ trên trường tạo mật khẩu:

~~~xml
<EditText
    android:id="@+id/newPasswordInput"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:inputType="textPassword"
    android:autofillHints="newPassword,saveSuppressionCredential" />
~~~

**Lưu ý phiên bản và provider:** tên **saveSuppressionCredential** là literal và cơ chế suppression chỉ áp dụng cho **Autofill with Google** theo hướng dẫn Android; provider bên thứ ba có thể xử lý khác. **Không thay thế hint newPassword**, không áp một cách mù quáng lên mọi form. Thuộc tính Android **isCredential** xuất hiện trong hướng dẫn cũ nhưng tài liệu cập nhật đánh dấu không còn cần thiết; ưu tiên các autofill hints và hướng dẫn SDK hiện dùng.

## 4. Android Jetpack Compose: ContentType và bảo toàn trải nghiệm autofill

Compose không dùng **android:autofillHints** trong XML TextField. Với các API Compose hiện đại, ta cung cấp **ngữ nghĩa loại nội dung** cho trường nhập liệu. Hệ thống và provider có thể dựa vào đó để cung cấp gợi ý mà không cần app tự truy cập kho mật khẩu.

### 4.1. TextField với ContentType

Ví dụ dùng API **Compose UI 1.9+**:

~~~kotlin
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.autofill.contentType

@Composable
fun LoginFields(
    username: String,
    onUsernameChange: (String) -> Unit,
    password: String,
    onPasswordChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = username,
            onValueChange = onUsernameChange,
            label = { Text("Tên tài khoản") },
            singleLine = true,
            modifier = Modifier
                .fillMaxWidth()
                .contentType(ContentType.Username)
        )

        OutlinedTextField(
            value = password,
            onValueChange = onPasswordChange,
            label = { Text("Mật khẩu") },
            singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            modifier = Modifier
                .fillMaxWidth()
                .contentType(ContentType.Password)
        )
    }
}
~~~

Mã giả định đã import Compose runtime/material/foundation và **PasswordVisualTransformation**. Ví dụ sử dụng **value + onValueChange** để minh họa state hoisting; state có thể nằm trong một owner màn hình. **Không dùng rememberSaveable mặc định để lưu mật khẩu vào saved state**, và không đưa password vào UI event log hay analytics.

Ở những phiên bản Compose UI như **1.8.x**, cách gắn ContentType là thông qua semantics:

~~~kotlin
OutlinedTextField(
    value = username,
    onValueChange = onUsernameChange,
    label = { Text("Tên tài khoản") },
    modifier = Modifier.semantics {
        contentType = ContentType.Username
    }
)
~~~

**Không trộn import của hai thế hệ API mà không kiểm tra phiên bản AndroidX**. Trong codebase thực, chọn cú pháp phù hợp với Compose BOM và API tài liệu đang dùng. Tài liệu Compose cập nhật mô tả các TextField/BasicTextField hỗ trợ autofill qua content type, nhưng **gợi ý có hiện hay không vẫn phụ thuộc provider và dữ liệu người dùng**.

### 4.2. Một trường có nhiều ngữ nghĩa hợp lệ

Nếu ứng dụng cho đăng nhập bằng username hoặc email trên cùng một trường, có thể kết hợp loại nội dung theo API hỗ trợ:

~~~kotlin
Modifier.contentType(
    ContentType.Username + ContentType.EmailAddress
)
~~~

Đây là hướng dẫn provider hiểu loại dữ liệu có thể dùng để điền, **không thay thế validation format**. Nếu server phân biệt email, số điện thoại và tên người dùng với quy tắc khác nhau, xử lý ở tầng validation/use case.

### 4.3. Mật khẩu mới và gợi ý tạo mật khẩu mạnh

Ở màn hình đăng ký hoặc đổi mật khẩu, dùng **NewUsername/NewPassword** thay vì loại mật khẩu đăng nhập:

~~~kotlin
OutlinedTextField(
    value = newPassword,
    onValueChange = onNewPasswordChange,
    label = { Text("Mật khẩu mới") },
    visualTransformation = PasswordVisualTransformation(),
    modifier = Modifier.contentType(ContentType.NewPassword)
)
~~~

Provider có thể đề xuất mật khẩu mạnh, tùy cài đặt/hỗ trợ. **Không tự tạo một mật khẩu ngắn hay tự lưu bản rõ** chỉ vì provider không đưa gợi ý. Thông báo cho người dùng về yêu cầu mật khẩu của server và cho phép dán/sử dụng trình quản lý.

### 4.4. Lưu tự động hay explicit commit?

Compose Autofill có thể tự tìm thời điểm thích hợp để **commit form autofill khi người dùng rời màn hình**, và cũng cung cấp **LocalAutofillManager** cho các tình huống cần yêu cầu commit/cancel:

~~~kotlin
@Composable
fun AutofillSaveControl(onCompleted: () -> Unit) {
    val autofillManager = LocalAutofillManager.current

    Button(
        onClick = {
            // Chỉ minh họa thao tác với autofill context.
            autofillManager?.commit()
            onCompleted()
        }
    ) {
        Text("Hoàn tất")
    }
}
~~~

**Đây là snippet riêng minh họa API, không phải luồng đăng ký hoàn chỉnh.** Trong sản phẩm thật, chỉ đề nghị lưu credential **sau khi backend xác nhận tài khoản/mật khẩu mới đã hợp lệ**. Không dùng **commit()** như bằng chứng đã đăng nhập; nó chỉ giao tiếp với autofill framework, provider có thể từ chối lưu. Nếu chuyển màn hình đã tự commit thì không tự thêm lời gọi làm dialog trùng không cần thiết. Khi đăng ký hủy hoặc input không nên được lưu, cân nhắc **cancel()** theo hợp đồng manager và trải nghiệm ứng dụng.

### 4.5. Khi vừa dùng Compose Autofill vừa dùng Credential Manager

Với các app gọi **CreatePasswordRequest**, có thể cần tránh dialog lưu trùng. Trong Compose UI 1.9+ có thể kết hợp:

~~~kotlin
val saveSuppression = ContentType("saveSuppressionCredential")

OutlinedTextField(
    value = newPassword,
    onValueChange = onNewPasswordChange,
    visualTransformation = PasswordVisualTransformation(),
    label = { Text("Mật khẩu mới") },
    modifier = Modifier.contentType(
        ContentType.NewPassword + saveSuppression
    )
)
~~~

**saveSuppressionCredential là một hint đặc biệt**, áp dụng trong luồng lưu password qua Credential Manager theo hướng dẫn Android; không phải cách tắt autofill hay hứa hẹn mọi provider ngừng gợi ý. Trước khi thêm, cần xác định luồng có thật sự dùng Credential Manager để đề nghị lưu password hay không.

### 4.6. Không để mật khẩu sống dài trong Composable

Giá trị nhập được dùng tạm thời để xử lý đăng nhập; **không nên đặt password trong SavedStateHandle/Room/DataStore để “khôi phục form”**. Khi thành công, xóa state password không còn cần thiết; khi thất bại, cân nhắc giữ nội dung tạm trong UI để người dùng sửa, nhưng không giữ qua quy trình persistence. Khi rời form hoặc đổi tài khoản, reset dữ liệu nhạy cảm theo chính sách.

Ẩn ký tự bằng PasswordVisualTransformation không làm string được mã hóa trong RAM; nó là **quy tắc hiển thị**, không phải cơ chế bảo mật lưu trữ.

## 5. Android Credential Manager: lấy và lưu mật khẩu

**Credential Manager** (AndroidX Credentials) là API phía ứng dụng để yêu cầu credential từ provider. Hướng tích hợp dành cho ứng dụng sử dụng native sign-in UI: hệ thống có thể trình bày **account chooser** và cung cấp kết quả mật khẩu hoặc passkey theo lựa chọn người dùng.

### 5.1. Dependency và phạm vi API

Module Android cần dependency **androidx.credentials:credentials** và các thư viện liên quan theo thiết bị/hệ sinh thái mà dự án hỗ trợ. Ví dụ dùng version catalog:

~~~kotlin
dependencies {
    implementation(libs.androidx.credentials)
    // Khai báo các thành phần Play Services integration khi
    // phiên bản, minSdk và cấu hình dự án yêu cầu.
}
~~~

Đây **không phải một file build.gradle.kts hoàn chỉnh**; alias **libs.androidx.credentials** phải được khai báo trong dự án. Các API Credentials thay đổi qua phiên bản AndroidX và provider; **không copy ngẫu nhiên phiên bản alpha** từ ví dụ rồi tự coi là phiên bản production ổn định. Đối chiếu release notes và ma trận thiết bị mục tiêu.

### 5.2. GetCredentialRequest với mật khẩu đã lưu

Ví dụ dùng Kotlin coroutine, giả định chạy từ một **Activity đang ở foreground**, đã có một instance CredentialManager và các imports AndroidX:

~~~kotlin
suspend fun chooseSavedPassword(
    activity: Activity,
    manager: CredentialManager
): PasswordCredential? {
    val request = GetCredentialRequest.Builder()
        .addCredentialOption(GetPasswordOption())
        .build()

    return try {
        val result = manager.getCredential(
            context = activity,
            request = request
        )

        when (val credential = result.credential) {
            is PasswordCredential -> credential
            else -> null
        }
    } catch (error: GetCredentialException) {
        // Hủy, không có credential hoặc lỗi provider phải được
        // phân loại khi xây UI thật, không tự coi là đăng nhập.
        null
    }
}
~~~

**Phạm vi an toàn:** không log **credential.password**, không hiển thị password trong Toast, không lưu credential vào Bundle hoặc database. Khi nhận **PasswordCredential**, sử dụng **id/password** chỉ trong yêu cầu xác thực HTTPS tới backend rồi xử lý kết quả. Nếu người dùng hủy hoặc không có tài khoản lưu, quay lại màn hình nhập thủ công.

Ví dụ trên cố ý trả null gộp các lỗi để ngắn; **sản phẩm thực tế phải phân loại** hủy của người dùng, không có credential và lỗi khả dụng/provider để tránh hiển thị thông báo “Sai mật khẩu” cho trường hợp không hề gửi request.

### 5.3. Kết nối UI và backend đúng thứ tự

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Activity / màn hình đăng nhập
    participant CM as Credential Manager
    participant AUTH as Backend xác thực
    participant REPO as Session repository
    U->>UI: Chọn đăng nhập bằng tài khoản đã lưu
    UI->>CM: getCredential(GetPasswordOption)
    CM-->>U: Trình chọn credential (nếu có)
    U->>CM: Chọn/hủy
    CM-->>UI: PasswordCredential hoặc lỗi
    alt Có credential
        UI->>AUTH: Gửi username/password qua HTTPS
        AUTH->>AUTH: Xác minh, rate limit, bảo vệ đăng nhập
        AUTH-->>UI: Session hợp lệ hoặc từ chối
        UI->>REPO: Lưu phiên an toàn khi được xác nhận
        UI-->>U: Mở dữ liệu được phân quyền
    else Không có/hủy
        UI-->>U: Form nhập thủ công / thử lại
    end
~~~

**Không tự chuyển tới màn hình biên bản ngay khi Credential Manager trả về một PasswordCredential.** Mật khẩu có thể cũ, tài khoản đã khóa, yêu cầu MFA hoặc không có quyền xem dữ liệu FieldNotes.

### 5.4. Lưu mật khẩu sau đăng ký/thay đổi thành công

~~~kotlin
suspend fun offerToSavePassword(
    activity: Activity,
    manager: CredentialManager,
    username: String,
    password: String
): Boolean {
    return try {
        manager.createCredential(
            context = activity,
            request = CreatePasswordRequest(
                id = username,
                password = password
            )
        )
        true
    } catch (error: CreateCredentialException) {
        false
    }
}
~~~

**Chỉ gọi sau khi server đã xác nhận** tài khoản hoặc mật khẩu mới được tạo/thay đổi thành công. Boolean trả về **chỉ mô tả API đề nghị lưu credential hoàn tất theo trường hợp được xử lý**; không được dùng nó để đánh dấu server đã đăng ký tài khoản. Nếu người dùng từ chối lưu, **tài khoản vẫn có thể tồn tại**, và ứng dụng vẫn phải có luồng đăng nhập bình thường.

Tài liệu Android mới khuyến nghị dùng **Activity context đang hiển thị UI**; với cấu hình thay đổi lúc system UI mở, cần tuân thủ hướng dẫn về context lifecycle (ví dụ cơ chế wrapper phù hợp của Credentials API) để tránh giữ Activity cũ. Không giữ Activity/binding trong một repository singleton chỉ để gọi credential prompt.

### 5.5. Kết quả và lỗi phải được phân loại

| Kết quả | Ý nghĩa | Phản hồi UI đúng |
| --- | --- | --- |
| **PasswordCredential** | Người dùng/provider chọn credential đã lưu. | Gửi tới backend, chờ xác minh. |
| **PublicKeyCredential** | Nhận assertion từ quy trình passkey. | Gửi assertion để backend xác minh challenge/origin/signature. |
| **CustomCredential** | Loại credential khác qua cơ chế tích hợp được hỗ trợ. | Parse/validate theo provider và backend, không cast bừa sang password. |
| **Không có credential** | Chưa lưu hoặc không khả dụng trong ngữ cảnh. | Cho nhập thủ công/luồng thay thế. |
| **Người dùng hủy** | Không muốn chọn hoặc từ chối xác minh tại thời điểm đó. | Trở về form, không gán lỗi đăng nhập. |
| **Provider/API lỗi** | Tính năng không sẵn sàng, cấu hình hoặc sự cố. | Thông báo hợp lý, fallback, telemetry không nhạy cảm. |
| **Server từ chối** | Credential không được chấp nhận hoặc phải xác thực bổ sung. | Lỗi đăng nhập/tiếp tục MFA đúng ngữ nghĩa, không sửa thành “đã lưu credential thất bại”. |

Nếu ứng dụng hỗ trợ **Sign in with Google** qua Credential Manager, kết quả custom/ID token được parse theo thư viện/provider phù hợp và **xác minh server-side** về audience, issuer, expiry, nonce khi áp dụng. Một ID token không phải password, và người dùng đăng nhập vào tài khoản Google không tự chứng minh họ có quyền xem tenant/biên bản FieldNotes.

### 5.6. Autofill ngay trong trường sau khi đóng account chooser

Với **Android 15+/API 35** và các phiên bản androidx.credentials hỗ trợ, có khả năng liên kết một **GetCredentialRequest** với một **Android View** để Credential Manager gợi ý password/passkey/identity credential trong trải nghiệm autofill sau khi người dùng focus trường. API liên quan được tài liệu gọi **PendingGetCredentialRequest**.

Đây là **tính năng theo phiên bản và hiện được tài liệu mô tả cho View**, không nên khẳng định đã hoạt động tương đương cho mọi Composable chỉ vì Compose có ContentType. Khi triển khai, cần kiểm tra Android API level, androidx.credentials release, provider, vòng đời Activity, callback và cách phối hợp với gợi ý autofill truyền thống. Không gắn cùng một listener lặp lại ở mỗi onResume khiến người dùng nhận nhiều yêu cầu trùng.

### 5.7. Phân biệt quyền sinh trắc học của thiết bị với đăng nhập passkey

BiometricPrompt có thể xác nhận người dùng đang sử dụng thiết bị để mở một chức năng cục bộ. **Điều đó không tự tạo WebAuthn assertion và không tự đăng nhập vào server.** Với passkey, authenticator dùng khóa riêng để ký challenge theo relying party, rồi server kiểm chứng. Người dùng có thể sử dụng PIN thiết bị thay cho biometrics trong một số luồng; đừng gọi toàn bộ passkey là “đăng nhập vân tay” trong thiết kế hoặc thông báo.

## 6. Passkeys/WebAuthn: xác thực bằng khóa công khai

Một **passkey** thường sử dụng cơ chế WebAuthn/FIDO: thiết bị hoặc credential provider quản lý **khóa riêng**, còn máy chủ lưu **khóa công khai** cùng metadata cần thiết. Khi đăng nhập, server phát một **challenge mới**, authenticator tạo assertion có chữ ký, và backend xác minh. Ứng dụng không cần và không được tự yêu cầu người dùng sao chép khóa riêng.

### 6.1. Vòng đời passkey có hai giai đoạn

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Android/iOS App
    participant SERVER as Backend/Relying Party
    participant AUTH as Authenticator/Provider
    Note over APP,AUTH: Đăng ký passkey
    U->>APP: Chọn tạo passkey
    APP->>SERVER: Xin registration options
    SERVER-->>APP: Challenge + rpId + user info
    APP->>AUTH: Yêu cầu tạo public-key credential
    AUTH-->>APP: Attestation/registration response
    APP->>SERVER: Gửi dữ liệu đăng ký
    SERVER->>SERVER: Kiểm tra challenge, origin, rpId, policy
    SERVER-->>APP: Xác nhận credential được lưu
    Note over APP,AUTH: Đăng nhập passkey
    U->>APP: Chọn đăng nhập
    APP->>SERVER: Xin authentication options
    SERVER-->>APP: Challenge mới + rpId
    APP->>AUTH: Yêu cầu assertion
    AUTH-->>APP: Credential ID + signed assertion
    APP->>SERVER: Gửi assertion
    SERVER->>SERVER: Xác minh và cấp session
    SERVER-->>APP: Session hoặc lỗi
~~~

**Challenge không phải mật khẩu và không được dùng mãi một giá trị cố định.** Backend phải tạo challenge có độ ngẫu nhiên cần thiết, lưu theo phiên/thời hạn, chống replay và xác minh đúng **rpId, origin, chữ ký, challenge và user verification** theo chính sách. Đối với Android native origins, backend cần kiểm tra origin ứng dụng đã được xác thực theo chuẩn/tài liệu Android.

### 6.2. Android tạo passkey qua Credential Manager

~~~kotlin
suspend fun requestPasskeyRegistration(
    activity: Activity,
    manager: CredentialManager,
    registrationOptionsJson: String
): String {
    val result = manager.createCredential(
        context = activity,
        request = CreatePublicKeyCredentialRequest(
            requestJson = registrationOptionsJson
        )
    )

    val created = result as CreatePublicKeyCredentialResponse
    return created.registrationResponseJson
}
~~~

**Đoạn mã chỉ minh họa đoạn client**, giả định JSON được lấy an toàn từ backend và đã có imports/AndroidX phù hợp; các exception phải được xử lý ở caller. Sau khi trả **registrationResponseJson**, gửi nguyên dữ liệu cần thiết tới server để **xác minh và lưu khóa công khai**. Không coi createCredential thành công trên client là “tạo tài khoản xong”, vì backend còn có thể từ chối.

Trong code production, xử lý hủy, provider không hỗ trợ, challenge hết hạn, network timeout, đăng ký trùng cùng tài khoản và việc server không xác nhận kết quả. **Không hardcode registrationOptionsJson** với challenge giả trong bản phát hành.

### 6.3. Android đăng nhập passkey

~~~kotlin
suspend fun requestPasskeyAssertion(
    activity: Activity,
    manager: CredentialManager,
    requestOptionsJson: String
): String? {
    val request = GetCredentialRequest.Builder()
        .addCredentialOption(
            GetPublicKeyCredentialOption(
                requestJson = requestOptionsJson
            )
        )
        .build()

    val credential = manager.getCredential(
        context = activity,
        request = request
    ).credential

    return (credential as? PublicKeyCredential)
        ?.authenticationResponseJson
}
~~~

**Đây là client helper**, không phải toàn bộ cơ chế đăng nhập. Caller lấy options từ server, gửi assertion về server và chỉ tạo session sau khi server trả kết quả hợp lệ. Xử lý **GetCredentialException** ở caller với phân nhánh Cancel/NoCredential/Unavailable; không tạo vòng tự động hiện sheet sau khi người dùng đã chủ động hủy.

Một **GetCredentialRequest** có thể chứa cả **GetPasswordOption** và **GetPublicKeyCredentialOption** nếu sản phẩm hỗ trợ đồng thời hai phương thức; giao diện provider quyết định những lựa chọn có thể hiển thị theo dữ liệu và môi trường.

### 6.4. Vì sao passkey giảm phishing nhưng không miễn kiểm chứng?

Passkey có tính chất **ràng buộc với relying party** (miền/identity của dịch vụ) và dùng mật mã bất đối xứng, giúp giảm nhiều nguy cơ của mật khẩu bị tái sử dụng hoặc đánh cắp qua trang giả. Nhưng hệ thống vẫn có thể lỗi do:

- Backend không xác minh **challenge, origin hoặc rpId** đúng.
- Một app giả mạo được liên kết nhầm trong cấu hình domain.
- Server bỏ qua **authorization theo tài khoản/tenant** sau authentication.
- Session/token lưu không an toàn hoặc bị tái sử dụng ngoài phạm vi.
- Luồng khôi phục tài khoản quá yếu, làm mất lợi ích xác thực mạnh.

Vì vậy cần review **cả authenticator, app-domain association, backend WebAuthn và session management**, không chỉ kiểm tra sheet passkey có xuất hiện.

### 6.5. Phương án khi chưa có passkey

Người dùng có thể chưa tạo passkey, dùng một credential provider chưa hỗ trợ thiết bị đang chạy, hoặc đăng nhập trên máy mới. Nếu có chính sách cho phép, cung cấp **mật khẩu**, phương thức xác thực liên kết đáng tin hoặc quy trình khôi phục tài khoản. Không buộc người dùng xóa biên bản ngoại tuyến chỉ vì thiết bị chưa có passkey.

Một hệ thống cần công bố rõ cách **thu hồi/thay thế passkey**, quản lý thiết bị bị mất và quy trình xác thực bổ sung cho hành động nhạy cảm. Những chi tiết đó thuộc backend và chính sách tài khoản, không thể hoàn tất chỉ bằng cách thêm một nút UI.

## 7. Gắn ứng dụng với website: điều kiện chia sẻ credential

Credential được lưu cho một website không đương nhiên được một app native cùng tên sử dụng. Hai nền tảng có **cơ chế xác thực liên kết app với domain**. Điều này bảo vệ người dùng khỏi một app không liên quan mạo danh website để xin password hoặc passkey.

### 7.1. Android Digital Asset Links (DAL)

Đối với Android, website lưu một file **assetlinks.json** theo đường dẫn:

~~~text
https://fieldnotes.example/.well-known/assetlinks.json
~~~

Ví dụ cấu trúc mang tính hướng dẫn:

~~~json
[
  {
    "relation": [
      "delegate_permission/common.get_login_creds"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldnotes",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_REAL_RELEASE_CERTIFICATE_SHA256"
      ]
    }
  }
]
~~~

**File trên chưa đủ hợp lệ để triển khai** vì fingerprint chỉ là placeholder. Với production, dùng SHA-256 fingerprint thực của **chứng chỉ ký APK/App Bundle phù hợp với bản cài**, gồm trường hợp Play App Signing và lịch sử/rotation theo chính sách. Cần xác minh package_name đúng và website cung cấp file qua HTTPS với response/nội dung hợp lệ; không thêm fingerprint của app không được ủy quyền.

**Passkey cho Android native yêu cầu cấu hình domain association đúng** để đồng nhất relying party giữa website và app; với password chia sẻ app–web, việc cấu hình DAL cũng rất quan trọng và được khuyến nghị. Một debug build ký bằng chứng chỉ khác có thể không dùng được credential của production dù package name giống nhau.

### 7.2. Origin, rpId và backend WebAuthn

Không tự đổi **rpId** theo package name Android. Với passkey, relying party ID thường là domain hợp lệ của dịch vụ; app-domain association chứng minh Android app được quyền hoạt động cho domain đó. Backend phải xác minh đúng **origin Android** của app với cấu hình chứng chỉ/chính sách phù hợp và không tin một chuỗi origin do client tự đặt tùy ý.

Việc triển khai JSON, rpId, challenge và attestation/assertion nên dùng **thư viện WebAuthn/FIDO server-side được duy trì** thay vì tự viết thuật toán xác minh chữ ký từ đầu. Kiểm thử bắt buộc với chứng chỉ debug, staging và release nếu cùng một domain có chính sách riêng.

### 7.3. iOS Associated Domains và AASA

Trong Xcode, app khai báo **Associated Domains capability** với một dịch vụ webcredentials:

~~~text
webcredentials:fieldnotes.example
~~~

Website cung cấp file **apple-app-site-association** (AASA), thường qua:

~~~text
https://fieldnotes.example/.well-known/apple-app-site-association
~~~

Với cấu hình dành cho shared web credentials, nội dung AASA có thể theo cấu trúc minh họa:

~~~json
{
  "webcredentials": {
    "apps": [
      "TEAMID1234.com.example.fieldnotes"
    ]
  }
}
~~~

**TEAMID1234 và bundle identifier đều là placeholder**, cần điền bằng **Apple Team ID/App ID thực**, cấu hình đúng entitlement, ký và phân phối app theo điều kiện của Apple. Những thông tin server/CDN cache, chuyển hướng HTTP, MIME type và file path phải tuân thủ hướng dẫn Associated Domains theo phiên bản iOS; không tự suy rằng chỉ đặt tên miền trong entitlement là passkey được chia sẻ.

**webcredentials** khác **applinks**: hai service phục vụ mục tiêu khác nhau dù cùng dựa trên associated domains. Nếu app vừa chia sẻ mật khẩu/passkey vừa xử lý Universal Links, cấu hình các khả năng tương ứng theo hợp đồng của Apple; không xem một khai báo applinks là đã thay thế webcredentials.

### 7.4. Bảng đối chiếu liên kết domain

| Chủ đề | Android | iOS |
| --- | --- | --- |
| Cơ chế liên kết | Digital Asset Links. | Associated Domains + AASA. |
| Tệp website | /.well-known/assetlinks.json | /.well-known/apple-app-site-association |
| Nhận diện app | package name + signing certificate fingerprints. | Team ID + bundle ID trong AASA/entitlement. |
| Dịch vụ credential | delegate_permission/common.get_login_creds. | webcredentials:. |
| Nguy cơ cấu hình sai | Autofill/password sharing không đúng, passkey thất bại hoặc liên kết app giả. | Password AutoFill/passkeys không được gợi ý hoặc authorization request lỗi. |
| Cách kiểm tra | Kiểm tra HTTPS, file, app signing và thiết bị/provider. | Kiểm tra AASA, entitlement, provisioning, app đã cài và hành vi hệ thống. |

**Đừng dùng một chứng chỉ debug/app ID của staging để tuyên bố bản release đã hoạt động.** Tập hợp thông tin về ký ứng dụng, domain và entitlement là một phần kiểm thử phát hành.

## 8. iOS UIKit: Password AutoFill với UITextField

iOS có thể gợi ý credential từ hệ thống Keychain và credential providers mà người dùng bật. Để tăng độ chính xác, ứng dụng nên đánh dấu **textContentType** đúng mục đích, đặc biệt khi username/password nằm trên các màn hình khác nhau.

### 8.1. Trường tên tài khoản và mật khẩu

~~~swift
import UIKit

final class LoginViewController: UIViewController {
    let usernameField = UITextField()
    let passwordField = UITextField()

    override func viewDidLoad() {
        super.viewDidLoad()

        usernameField.placeholder = "Tên tài khoản"
        usernameField.textContentType = .username
        usernameField.keyboardType = .emailAddress
        usernameField.autocapitalizationType = .none
        usernameField.autocorrectionType = .no

        passwordField.placeholder = "Mật khẩu"
        passwordField.textContentType = .password
        passwordField.isSecureTextEntry = true
        passwordField.autocapitalizationType = .none
    }
}
~~~

**Đây là snippet cấu hình field**, không phải controller hoàn chỉnh: chưa thêm hai field vào view hierarchy, chưa có Auto Layout, button, auth service hay localization. Với một tài khoản email, **keyboardType = .emailAddress** có thể phù hợp, nhưng textContentType vẫn là **.username** nếu trường nhận danh tính dùng để đăng nhập.

**isSecureTextEntry** giúp che nội dung nhìn thấy; không được tự xem đó là mã hóa khi lưu. Một UILabel/TextField bị giữ trong singleton cũng có thể kéo theo mật khẩu còn nằm trong RAM lâu không cần thiết.

### 8.2. Đăng ký và đổi mật khẩu

~~~swift
newPasswordField.textContentType = .newPassword
newPasswordField.isSecureTextEntry = true

confirmPasswordField.textContentType = .newPassword
confirmPasswordField.isSecureTextEntry = true
~~~

Khi dùng tính năng tạo mật khẩu mạnh của iOS, có thể cung cấp **passwordRules** phù hợp với chính sách mật khẩu backend. Ví dụ khái niệm:

~~~swift
newPasswordField.passwordRules = UITextInputPasswordRules(
    descriptor: "required: upper; required: lower; required: digit; minlength: 12;"
)
~~~

**Quy tắc trên là ví dụ**, không phải tiêu chuẩn bắt buộc; cần kiểm tra syntax password rules theo Apple và đảm bảo **server chấp nhận mật khẩu được gợi ý**. Nếu backend hạn chế ký tự theo cách bất thường, người dùng có thể bị từ chối sau khi provider tạo password mạnh, gây trải nghiệm kém. Nên ưu tiên chính sách mật khẩu hiện đại, chấp nhận password managers và độ dài đủ.

### 8.3. Mã OTP

~~~swift
oneTimeCodeField.textContentType = .oneTimeCode
oneTimeCodeField.keyboardType = .numberPad
~~~

Một trường nhập mã không nên bị đánh dấu là mật khẩu để hệ thống đề nghị lưu mã như credential lâu dài. UI có thể nhận mã được gợi ý từ hệ thống rồi gửi **mã đó cùng context/challenge** để server xác thực. Mã hết hạn, sai hoặc bị sử dụng lại phải bị server từ chối.

### 8.4. Password AutoFill phụ thuộc ngữ cảnh domain và người dùng

iOS có thể dựa vào heuristics và **associated domains** để đề nghị credential phù hợp. Tài khoản được lưu trên website chỉ được gợi ý khi có liên kết và điều kiện tương ứng; người dùng có thể chọn provider bên thứ ba. App không nên tự giả rằng cứ có **textContentType=.password** là chắc chắn sẽ hiện QuickType gợi ý cho mọi người dùng.

Nên sử dụng **bàn phím hệ thống** cho các trường credential thay vì thay bằng custom keyboard không tương thích. Với mã OTP, bàn phím tự dựng hoặc input view tùy biến có thể làm mất trải nghiệm gợi ý tự động mà Apple cung cấp.

### 8.5. Không tự viết bộ sưu tập mật khẩu nội bộ

Ứng dụng không nên tạo một bảng database **username/password plaintext** để “hỗ trợ AutoFill cho riêng mình”. Với iOS, Password AutoFill và credential providers đã có mô hình lưu/đề nghị credential theo hệ thống. Dữ liệu đăng nhập backend, session, refresh token và các khóa cryptographic do app quản lý có thể thuộc **Keychain/thiết kế bảo mật riêng**, nhưng **không được nhầm việc lưu token với việc lưu password trong Password AutoFill**.

## 9. iOS SwiftUI và AuthenticationServices

SwiftUI hỗ trợ truyền ngữ nghĩa của trường nhập liệu qua **textContentType(_:)**, cho phép Password AutoFill gợi ý giá trị phù hợp. Còn **passkeys** được điều phối bằng các API **AuthenticationServices**, tùy phiên bản iOS và kiểu UI ứng dụng đang sử dụng.

### 9.1. SwiftUI: TextField và SecureField

~~~swift
import SwiftUI

struct LoginForm: View {
    @State private var username = ""
    @State private var password = ""

    let onSignIn: (String, String) -> Void

    var body: some View {
        Form {
            Section("Tài khoản") {
                TextField("Tên tài khoản", text: $username)
                    .textContentType(.username)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .keyboardType(.emailAddress)

                SecureField("Mật khẩu", text: $password)
                    .textContentType(.password)
            }

            Button("Đăng nhập") {
                onSignIn(username, password)
            }
        }
    }
}
~~~

**Ví dụ này không ghi mật khẩu bền vững**; nó giữ giá trị tạm trong state của View. Callback onSignIn phải chuyển tới auth use case và đợi server xác minh, hiển thị loading/error, reset password state theo chính sách sau khi xử lý. Nếu ứng dụng có hỗ trợ iOS cũ, hãy đối chiếu tính khả dụng của các SwiftUI modifiers như **textInputAutocapitalization** trong deployment target.

Form giúp chứa nội dung khi bàn phím và Dynamic Type lớn, nhưng vẫn phải thử **VoiceOver, màn hình hẹp, trạng thái lỗi, keyboard và focus**. Nếu mỗi form field ở một màn hình khác nhau, xác định content type rõ để giúp hệ thống nhận diện đăng nhập qua nhiều bước.

### 9.2. Trường mật khẩu mới trong SwiftUI

~~~swift
SecureField("Mật khẩu mới", text: $newPassword)
    .textContentType(.newPassword)

SecureField("Nhập lại mật khẩu mới", text: $confirmPassword)
    .textContentType(.newPassword)
~~~

Hai biến **newPassword** và **confirmPassword** là state giả định ở màn hình đăng ký. Ứng dụng phải xác thực password policy và kiểm tra hai giá trị trùng nhau trước khi gửi backend. **Không tự lưu vào Keychain một bản rõ chỉ để người dùng không phải gõ lại**, và không gọi “tạo tài khoản thành công” khi server chưa xác nhận.

### 9.3. Passkey trên iOS: AuthenticationServices và backend

Apple cung cấp **ASAuthorizationPlatformPublicKeyCredentialProvider** để tạo yêu cầu public-key credential theo **relying party identifier**, và **ASAuthorizationController** để đưa yêu cầu qua giao diện xác thực của hệ thống.

Ví dụ ý tưởng tạo một assertion request:

~~~swift
import AuthenticationServices

func buildAssertionRequest(
    challengeFromServer: Data
) -> ASAuthorizationPlatformPublicKeyCredentialAssertionRequest {
    let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(
        relyingPartyIdentifier: "fieldnotes.example"
    )
    return provider.createCredentialAssertionRequest(
        challenge: challengeFromServer
    )
}
~~~

**Chỉ là bước tạo request**, không phải toàn bộ quá trình hiển thị sheet: caller cần tạo **ASAuthorizationController**, cấu hình delegate/presentationContext hoặc cơ chế authorization khác được SDK hỗ trợ và thực thi request. Khi nhận credential assertion, gửi dữ liệu cần thiết tới server để kiểm chứng challenge, rpId, origin và chữ ký. Không hardcode challenge và **không tự coi Face ID thành công là server đã cấp session**.

Để tạo passkey mới, ứng dụng dùng **credential registration request** với challenge, user ID và thông tin tài khoản từ backend; backend lưu public key sau khi xác minh kết quả. **Không lấy local username rồi tự tạo khóa với một challenge tĩnh**.

### 9.4. Conditional/AutoFill-assisted passkeys

Ở các phiên bản AuthenticationServices hỗ trợ, iOS có thể đưa **passkey suggestion vào trải nghiệm AutoFill** khi người dùng focus trường username. App cần đúng **textContentType=.username** và phối hợp một **AutoFill-assisted authorization request** theo API SDK hiện tại, thay vì chỉ tạo một TextField rồi giả định passkey sẽ tự hoạt động.

Các yêu cầu có thể có sự khác nhau giữa:

- **Explicit sign-in:** người dùng bấm nút “Đăng nhập bằng passkey”, app chủ động yêu cầu hệ thống xác thực.
- **AutoFill-assisted sign-in:** người dùng chạm trường tài khoản và hệ thống gợi ý credential/passkey theo điều kiện hỗ trợ.
- **Web sign-in:** Website dùng WebAuthn qua trình duyệt/WKWebView trong phạm vi domain được phép.

Khi một request đã bị hủy, giao diện phải cho phép người dùng chọn lại hoặc dùng phương thức khác; không tự bật liên tiếp nhiều sheet khi View reappear hoặc app chuyển foreground.

### 9.5. Mật khẩu vs passkey vs Sign in with Apple

**Password AutoFill**, **passkey** và **Sign in with Apple** là ba tích hợp khác nhau dù đều liên quan AuthenticationServices trên Apple platforms. Sign in with Apple cung cấp một luồng danh tính và token/authorization code riêng cần xác minh với backend; không phải mật khẩu được điền vào SecureField và không phải passkey của domain ứng dụng.

Khi sản phẩm hỗ trợ nhiều nút đăng nhập, hãy thiết kế một **AuthCoordinator** chuyển kết quả từng phương thức về một **session establishment use case** chung ở backend. Mỗi phương thức vẫn có điều kiện bảo mật/verification riêng.

### 9.6. Chọn scene và presentation context đúng

Trên iPad nhiều cửa sổ, một request AuthorizationServices cần liên kết **presentation anchor/scene đang tương tác** phù hợp. Không chọn ngẫu nhiên cửa sổ đầu tiên của UIApplication hoặc giữ một UIViewController cũ trong singleton. Khi người dùng đóng scene trong lúc sheet đang mở, ứng dụng phải xử lý cancellation/lifecycle an toàn và không áp kết quả vào màn hình đã bị hủy.

## 10. OTP, xác nhận email và các trường có dữ liệu tạm

**OTP** và **mật khẩu** đều có thể xuất hiện trên form, nhưng vòng đời và tính nhạy cảm khác nhau. Mã một lần chỉ dùng cho một xác thực cụ thể, có hạn dùng và giới hạn số lần thử; nó **không nên được đề nghị lưu như password**.

### 10.1. iOS: oneTimeCode

~~~swift
TextField("Mã xác thực", text: $verificationCode)
    .textContentType(.oneTimeCode)
    .keyboardType(.numberPad)
~~~

Khi iOS hỗ trợ và SMS/TOTP đáp ứng điều kiện, hệ thống có thể đề nghị mã để điền. Mã từ nhà cung cấp xác thực chỉ là **đầu vào**; backend vẫn phải kiểm chứng gắn với đúng **challenge, tài khoản, thời hạn và số lần sử dụng**.

Nếu dịch vụ gửi **domain-bound SMS code**, định dạng tin nhắn và domain phải theo hướng dẫn Apple để giảm rủi ro ứng dụng/website khác đề nghị mã sai ngữ cảnh. Không truyền mã OTP qua deep link hoặc log nếu có thể tránh.

### 10.2. Android: đừng xin quyền SMS chỉ để tự điền

Android hỗ trợ những cách hỗ trợ mã như **Autofill hints** và các API **SMS Retriever/User Consent** của Google Play services trong điều kiện phù hợp. Với luồng SMS OTP, không mặc định xin **READ_SMS/RECEIVE_SMS** rồi đọc mọi tin nhắn: quyền đó có rủi ro riêng tư và hạn chế chính sách phát hành. Ưu tiên API không cần quyền đọc toàn bộ SMS hoặc cho người dùng dán/nhập mã.

Một form Compose/Views vẫn cần label, input keyboard, thao tác dán, thông báo mã sai/hết hạn và đường gửi lại theo rate limit. Khi mã được autofill, **không log text change** hoặc gửi yêu cầu xác minh vô hạn khi screen được tạo lại.

### 10.3. OTP với nhiều ô ký tự

Một UI có sáu ô riêng nhìn có vẻ đẹp, nhưng nếu mỗi ô là input độc lập thì việc **dán một mã, autofill toàn bộ mã, dùng bàn phím hardware và screen reader** có thể khó hơn. Nếu muốn giao diện sáu ô, cân nhắc **một input thực có ngữ nghĩa one-time-code** rồi vẽ sáu ô trình bày từ giá trị của nó.

Không tự đổi vị trí focus sau mỗi ký tự mà không kiểm tra xóa/backspace, dán mã dài, ký tự Unicode, VoiceOver/TalkBack và tình huống IME tự điền toàn bộ chuỗi trong một lần.

### 10.4. Magic link và xác thực qua email

Một email magic link có thể mở app qua Android App Links hoặc iOS Universal Links. Đây là một **authentication flow qua liên kết**, khác với autofill. URL cần kiểm tra signature/token, hết hạn, binding theo request/session và chống replay ở backend. App không nên lưu token nhạy cảm trong route history/log; không xem việc mở một màn hình “Xác nhận thành công” là bằng chứng server đã xác minh liên kết.

### 10.5. Không ép dùng SMS OTP làm lựa chọn duy nhất

SMS có thể tới chậm, bị ảnh hưởng bởi roaming, thay SIM hoặc không có sóng. Nếu sản phẩm hỗ trợ passkey/other MFA, người dùng nên có đường thay thế theo chính sách. Bất kể phương thức nào, mã OTP không được coi là một phần dữ liệu lưu trữ ngoại tuyến của biên bản.

## 11. Phiên đăng nhập, ngoại tuyến và đổi tài khoản

Trong FieldNotes, **đăng nhập** thường cần kiểm chứng server, trong khi **ghi biên bản ngoại tuyến** có thể tiếp tục nếu người dùng đã đăng nhập trước đó và sản phẩm có chính sách offline được thiết kế rõ. Hai chức năng không nên được trộn lẫn.

### 11.1. Credential storage khác session storage

~~~mermaid
flowchart LR
    PM["Password manager / passkey provider"] -->|"Thông tin xác thực theo quyền người dùng"| AUTH["Auth use case + server"]
    AUTH -->|"Session token / expiry / scopes"| STORE["Session storage bảo vệ phù hợp"]
    STORE --> REPO["Repository phân quyền theo account/tenant"]
    REPO --> LOCAL["Room / file: biên bản đã lưu"]
    REPO --> WORK["Background sync theo session còn hợp lệ"]
    WORK --> SERVER["Server phân quyền từng request"]
~~~

| Dữ liệu | Nơi quản lý phù hợp | Không nên làm |
| --- | --- | --- |
| **Password dài hạn** | Password manager/credential provider và backend hash password. | Lưu plaintext password trong SharedPreferences/UserDefaults/Room. |
| **Passkey private key** | Authenticator/provider và chính sách nền tảng. | Trích xuất/đẩy lên backend như dữ liệu thường. |
| **Credential ID/public key** | Server/relying party metadata; app chỉ giữ phần cần dùng theo hợp đồng. | Xem credential ID là bí mật đủ để đăng nhập. |
| **Access/refresh token** | Session layer với lưu trữ an toàn theo nền tảng, hạn dùng/rotation. | Ghi vào log, analytics, URL, file không bảo vệ. |
| **Tên tài khoản được chọn** | UI/session state nhỏ theo nhu cầu UX. | Dùng tên tài khoản như bằng chứng đã xác thực. |
| **Biên bản/ảnh đã lưu ngoại tuyến** | Repository, Room/tệp, phân vùng/quyền theo account. | Cất trong Composable State hoặc Activity ViewBinding. |
| **Hàng đợi đồng bộ** | Durable storage và scheduler theo hệ điều hành. | Gắn vòng đời vào màn hình login hoặc credential sheet. |

### 11.2. Android và iOS có kho bảo vệ riêng

Trên Android, các khóa mật mã có thể được quản lý bằng **Android Keystore** và các API bảo vệ dữ liệu phù hợp, còn session token có thể được bảo vệ theo thiết kế ứng dụng; lựa chọn cụ thể phải xét Android SDK, threat model và thư viện đang dùng. Trên iOS, **Keychain Services** là lựa chọn phổ biến cho secret/token có lifetime thích hợp. Không nên tự viết một lớp mã hóa “đơn giản” từ khóa cứng được nhúng ngay trong app.

**Keychain/Keystore không tự giải quyết logout hoặc phân quyền server.** Đăng xuất phải xóa/revoke những session tokens phù hợp và xử lý local cache dữ liệu người dùng theo chính sách; tránh giữ ảnh/biên bản của tài khoản A ở một màn hình đang dùng session tài khoản B.

### 11.3. Thiết kế offline-first không phải bypass authentication

Ví dụ trạng thái:

~~~text
T0: User A đăng nhập online thành công.
    App nhận session và có bản sao biên bản được phép xem.

T1: Thiết bị mất mạng.
    User A có thể tạo nháp mới nếu chính sách offline cho phép.
    Nháp được lưu local, trạng thái QUEUED.

T2: Người dùng đóng app, mở lại khi vẫn offline.
    App cần chính sách rõ: mở dữ liệu local dựa trên phiên/cấp phép
    đã lưu hợp lệ, hoặc yêu cầu xác minh cục bộ bổ sung.

T3: Mạng trở lại.
    Worker chỉ gửi khi có session còn hợp lệ hoặc được refresh đúng cách.
    Backend xác minh quyền ghi từng biên bản.
~~~

**Không tự xem “từng autofill thành công” là cơ sở mở mọi dữ liệu khi offline**. Việc cho phép truy cập local sau nhiều giờ/ngày phụ thuộc mức nhạy cảm, phiên đăng nhập, quản trị thiết bị, session validity và chính sách sản phẩm. Có thể cần kiểm tra lại local user presence hoặc giới hạn offline period; không có một giá trị chung cho mọi ngành.

### 11.4. Đồng bộ khi token hết hạn

Một Worker/Background task có thể chạy khi UI không tồn tại. Nếu token hết hạn:

1. Sử dụng quy trình refresh hợp lệ theo hợp đồng backend nếu được cho phép.
2. Nếu không refresh được, **đừng gửi request dưới tài khoản không xác định hoặc tự nhập mật khẩu từ cache**.
3. Giữ hàng đợi ở trạng thái chờ xác thực, thông báo người dùng đăng nhập lại vào lúc phù hợp.
4. Không đánh dấu biên bản là **SYNCED** cho tới khi server xác nhận.
5. Giữ **requestId/revision/idempotency** cho retry để tránh tạo dữ liệu trùng.

**WorkManager không bảo đảm tác vụ chạy đúng thời điểm và không thể gọi sheet credential từ một Worker nền theo cách tùy tiện.** Việc cần có tương tác người dùng nên được xử lý khi app có UI thích hợp.

### 11.5. Đổi tài khoản và ranh giới dữ liệu

Một tình huống nguy hiểm: người dùng A đã tạo biên bản ngoại tuyến, sau đó đăng xuất và người dùng B đăng nhập trên cùng thiết bị. App không được hiển thị biên bản, ảnh hoặc hàng đợi của A cho B chỉ vì các bản ghi cùng nằm trong một Room database.

Các giải pháp có thể bao gồm **phân vùng account/tenant**, encryption key theo yêu cầu, chính sách xóa cache khi logout, kiểm tra quyền trước khi truy vấn và không gửi hàng đợi cũ dưới session mới. Việc có mật khẩu/passkey A còn trong provider không cho phép app tự chuyển về A mà không có tương tác/xác nhận hợp lệ.

### 11.6. Re-auth cho thao tác nhạy cảm

Một ứng dụng có thể yêu cầu **xác thực lại** trước khi xuất dữ liệu, đổi mật khẩu hoặc xem thông tin nhạy cảm. Có thể dùng passkey/credential provider hoặc xác minh local user presence theo policy. Tuy nhiên, **unlock local UI bằng biometrics không tự chứng minh server đã cấp quyền nâng cao**; nếu hành động cần xác minh server, backend phải có hợp đồng re-auth/step-up tương ứng.

## 12. Web, WebView và các giải pháp đa nền tảng

Khi app có đăng nhập trên website và mobile, trải nghiệm tốt thường cần **cùng tài khoản, cùng relying party/domain hợp lệ và các cơ chế chia sẻ credential được xác thực**. Không chỉ chia sẻ giao diện mà bỏ qua điều kiện riêng của Android/iOS.

### 12.1. HTML autocomplete đúng mục đích

Một trang web đăng nhập có thể khai báo:

~~~html
<form method="post" action="/session">
  <label for="username">Tên tài khoản</label>
  <input
    id="username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="password">Mật khẩu</label>
  <input
    id="password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Đăng nhập</button>
</form>
~~~

**Đây là HTML minh họa**, endpoint /session, kiểm tra server và CSRF protection phải được triển khai theo kiến trúc thật. Trường đăng ký dùng **autocomplete="new-password"**; mã dùng một lần có thể dùng **autocomplete="one-time-code"** theo hỗ trợ trình duyệt. Cũng cần nhãn thực, HTTPS và tránh scripts bên thứ ba thu thập dữ liệu đăng nhập.

Đừng dùng **autocomplete="off"** trên mọi form chỉ vì muốn “bảo mật hơn”. Việc chặn trình quản lý mật khẩu có thể khiến người dùng chọn mật khẩu yếu hoặc tái sử dụng; các trình duyệt/provider cũng có thể không tuân theo chỉ thị tắt cho credential.

### 12.2. WebView là một môi trường riêng

**Android WebView** và **iOS WKWebView** có cách tích hợp autofill/passkey phụ thuộc phiên bản, cấu hình app, website và host. Không nên mặc định credential/session được chia sẻ giống Chrome/Safari.

Ví dụ một ứng dụng hybrid:

~~~text
Native shell (Android/iOS)
  |
  +-- WebView đăng nhập qua https://fieldnotes.example
  |     +-- Input autocomplete + WebAuthn theo API hỗ trợ
  |
  +-- Native repository / camera / offline queue
        +-- Dữ liệu phân quyền theo session thực tế
~~~

Vấn đề phải giải quyết: **cookie/session của WebView, token của native API, deep link callback và trạng thái đăng xuất** có một hợp đồng rõ. Không truyền password từ JavaScript sang native bridge chỉ để “đồng bộ đăng nhập” nếu kiến trúc có thể dùng một authorization protocol an toàn hơn.

Khi ứng dụng dùng **OAuth/OIDC** với external identity provider, thường nên cân nhắc **system browser/custom tab/ASWebAuthenticationSession** hoặc cơ chế được IdP hỗ trợ thay vì luôn mở một trang IdP bên thứ ba trong WebView tùy ý. Việc dùng native Credential Manager/AuthenticationServices cho tài khoản ứng dụng và luồng OAuth qua browser là những lựa chọn có tradeoff; cần đánh giá UX, cookie, redirect và provider policy.

### 12.3. Flutter: phần UI chung vẫn cần native credentials

Một Flutter TextField có thể hỗ trợ autofill hints trên nền tảng tương ứng. Ví dụ minh họa:

~~~dart
import 'package:flutter/material.dart';

class AccountFields extends StatelessWidget {
  const AccountFields({super.key});

  @override
  Widget build(BuildContext context) {
    return AutofillGroup(
      child: Column(
        children: const [
          TextField(
            decoration: InputDecoration(labelText: 'Tên tài khoản'),
            autofillHints: [AutofillHints.username],
          ),
          TextField(
            decoration: InputDecoration(labelText: 'Mật khẩu'),
            obscureText: true,
            autofillHints: [AutofillHints.password],
          ),
        ],
      ),
    );
  }
}
~~~

Ví dụ này chỉ mô tả **trường và nhóm autofill**, không có state, validation, submit hoặc secure credential storage. Khi muốn passkey/credential chooser, ứng dụng Flutter cần một **plugin/integration phù hợp với Android Credential Manager và iOS AuthenticationServices**, và kiểm tra chính sách domain association trên từng host. Không suy ra **AutofillHints.password** tự triển khai passkey.

Nếu UI dùng **TextInput.finishAutofillContext()** trong luồng thích hợp, chỉ gọi theo hợp đồng hoàn thành/hủy form, tránh đề nghị lưu khi server còn từ chối tạo tài khoản.

### 12.4. React Native: autofill hints và security text

Trong React Native, **TextInput** có các thuộc tính dành cho autofill như **autoComplete**, **textContentType** trên nền tảng hỗ trợ, và **secureTextEntry** cho mật khẩu. Ví dụ:

~~~tsx
import React from 'react';
import {TextInput, View} from 'react-native';

export function SignInFields() {
  const [username, setUsername] = React.useState('');
  const [password, setPassword] = React.useState('');

  return (
    <View>
      <TextInput
        value={username}
        onChangeText={setUsername}
        autoComplete="username"
        autoCapitalize="none"
        placeholder="Tên tài khoản"
      />
      <TextInput
        value={password}
        onChangeText={setPassword}
        autoComplete="current-password"
        secureTextEntry
        placeholder="Mật khẩu"
      />
    </View>
  );
}
~~~

**Cần đối chiếu giá trị autoComplete theo phiên bản React Native và từng nền tảng**, đặc biệt khi dùng props iOS textContentType đồng thời với autoComplete. **secureTextEntry** chỉ che hiển thị, không bảo vệ một state object nếu nó bị log trong debugging tools. Passkey cần native module hoặc thư viện hỗ trợ Android/iOS riêng; không được giả rằng props TextInput làm đầy đủ AuthenticationServices.

### 12.5. Kotlin Multiplatform: chia sẻ domain/auth logic, không giả định chia sẻ system UI

Một shared Kotlin module có thể định nghĩa:

~~~kotlin
sealed interface SignInResult {
    data class Authenticated(val accountId: String) : SignInResult
    data object Cancelled : SignInResult
    data object NoCredential : SignInResult
    data class Failed(val reason: String) : SignInResult
}

interface AccountSessionRepository {
    suspend fun currentAccountId(): String?
    suspend fun signOut()
}
~~~

Đây là interface minh họa; **Authenticated** chỉ được tạo sau khi server xác nhận session phù hợp. Android và iOS có thể hiện thực **credential UI adapters** riêng, trong khi shared logic quản lý **session domain policy, login state và quyền truy cập**. Đừng đặt Android Activity hoặc iOS UIWindowScene vào shared state như một object cần phục hồi.

### 12.6. Tiêu chí lựa chọn giải pháp

| Khía cạnh | Câu hỏi dành cho đội phát triển |
| --- | --- |
| **Password AutoFill** | Trường có gắn hint/content type đúng trên cả Android/iOS không? |
| **Passkeys** | Plugin/native layer hỗ trợ tạo/đăng nhập, WebAuthn server, domain association và các OS mục tiêu không? |
| **SSO/OIDC** | Browser/redirect, session, cookies và deep links có đúng provider policy không? |
| **Offline** | Auth/session và dữ liệu cá nhân được phân vùng, có chính sách hết phiên không? |
| **Khả năng tiếp cận** | Credential sheet, keyboard, form lỗi có đọc/chạm/điền được bằng assistive tech không? |
| **Bảo trì** | Plugin có cập nhật khi Android/iOS đổi Credential APIs, signing và entitlement không? |
| **Kiểm thử** | Có thể thử nhiều providers và cả bản release đã ký thật trên hai nền tảng không? |

Không chọn Flutter, React Native, native hay KMP chỉ dựa vào một nút “Use passkey” có trên màn hình demo. **Xác thực liên quan UI, OS, server, domain và tài khoản**: mọi tầng phải được kiểm chứng.

## 13. Bảo mật và quyền riêng tư của biểu mẫu credentials

Hỗ trợ autofill giúp giảm thao tác nhập liệu và khuyến khích sử dụng credential mạnh, nhưng phải giữ **ranh giới tin cậy** rõ.

### 13.1. Threat model ngắn cho FieldNotes

| Mối đe dọa | Ví dụ | Phòng ngừa cần có |
| --- | --- | --- |
| **Lộ password** | Logcat, crash report, analytics event chứa text của password field. | Redact/mask; không log credential; kiểm soát SDK bên thứ ba. |
| **App/domain mạo danh** | App khác xin passkey/password cho một website. | DAL/AASA đúng ký app, backend verify origin/rpId và quyền. |
| **Phishing form** | Một màn hình giả giống Credential Manager yêu cầu PIN thiết bị. | Dùng UI hệ thống, giải thích rõ luồng, không tự xin PIN thiết bị. |
| **Credential replay** | Password bị đánh cắp hoặc passkey challenge dùng lại. | Passkey challenge một lần, server verify; mật khẩu có rate limit/MFA theo policy. |
| **Lộ session token** | Token trong query URL, log, file/plain preferences. | Secure storage, giới hạn lifetime, transport TLS và rotate/revoke. |
| **Cross-account data leak** | User B thấy biên bản của A khi đổi tài khoản. | Phân vùng cache, clear/lock dữ liệu, object-level authorization. |
| **Autofill sai trường** | Mã OTP bị đề nghị lưu như password. | Đúng content type/hint, test nhập liệu thực. |
| **Provider UI giả định** | App thấy một password và bỏ qua server xác thực. | Mọi credential phải đi qua auth backend đúng loại. |
| **Truy cập trái phép theo ID** | User A mở reportId của tổ chức B. | Kiểm tra quyền trên mỗi resource ở backend. |

### 13.2. Không đưa bí mật vào log, analytics hoặc ảnh chụp test

**Tuyệt đối tránh** các thao tác kiểu:

~~~kotlin
// KHÔNG ÁP DỤNG:
Log.d("Login", "password=" + password)
analytics.track("submit", mapOf("otp" to code))
~~~

Thay vào đó, ghi các sự kiện **không nhạy cảm**:

~~~text
auth_event=credential_requested method=password provider=system
auth_event=credential_cancelled source=login_button
auth_event=server_rejected category=invalid_or_expired
auth_event=session_established correlation_id=test-safe-id
~~~

Không log token, assertion JSON chứa vật liệu xác thực, passkey challenge, password, OTP hay email đầy đủ nếu không có cơ sở pháp lý/chính sách dữ liệu phù hợp. Cả screenshot, video kiểm thử, heap dump và telemetry SDK có thể chứa dữ liệu cá nhân: dùng **tài khoản giả và dữ liệu được làm sạch**.

### 13.3. Không ghi mật khẩu vào cơ chế lưu state giao diện

Các giải pháp như **Android SavedStateHandle, Bundle, rememberSaveable** hoặc **iOS UserDefaults/SceneStorage** thường phù hợp với state UI nhỏ không nhạy cảm; không phải kho mật khẩu an toàn. Password state cần có lifetime tối thiểu, được xóa sau sử dụng theo thực tế của ngôn ngữ/runtime.

Chỉ dùng **UI isSecureTextEntry/PasswordVisualTransformation** giúp tránh người khác nhìn vào màn hình; nó **không bảo vệ** credential nếu app tự gửi HTTP thiếu TLS, in log hoặc ghi vào crash metadata.

### 13.4. Bảo vệ backend quan trọng hơn “nhận credential đúng”

Server phải thực hiện theo phương thức xác thực:

- **Password:** TLS, hashing bằng thuật toán thích hợp, rate limiting/abuse prevention, account lockout/challenge theo policy, bảo vệ MFA và recovery.
- **Passkey:** đúng WebAuthn registration/assertion verification, challenge, RP ID, origin, signature, user verification và counter/metadata theo trường hợp.
- **Federated identity:** validate issuer, audience, expiry, nonce/state/PKCE khi áp dụng, không tin ID token chỉ vì client parse được.
- **Session:** cấp đúng account/tenant/scopes, expiry, refresh/revoke, chống session fixation/cross-account leak.
- **Object-level authorization:** kiểm tra quyền truy cập biên bản/ảnh ở từng API request sau đăng nhập.

**Autofill và passkey không tự sửa lỗi server authorization.** Một người dùng đăng nhập hợp lệ vẫn không được quyền xem mọi biên bản của toàn doanh nghiệp.

### 13.5. Việc tiết lộ trạng thái tài khoản cũng là rủi ro

Thông báo **“Email này có tài khoản nhưng mật khẩu sai”** có thể cung cấp thông tin để kẻ tấn công liệt kê tài khoản nếu áp dụng thiếu kiểm soát. Nên thiết kế phản hồi có cân nhắc UX, bảo mật, rate limits và khả năng hỗ trợ người dùng. Dùng **thông điệp lỗi rõ ràng nhưng không rò rỉ thông tin nội bộ**, đồng thời cung cấp đường phục hồi tài khoản an toàn.

### 13.6. Quyền riêng tư và tự quyết của người dùng

Ứng dụng không được âm thầm bật một provider, đọc kho mật khẩu ngoài phạm vi hoặc xóa passkeys của người dùng khi họ thoát ứng dụng. Hành vi lưu/đề nghị credential phải phù hợp với API và lựa chọn người dùng; logout app khác **xóa session hiện tại**, không đồng nghĩa **xóa credential đã lưu trên hệ thống**. Các quyền kiểm soát đó thuộc provider/OS và chính sách account của dịch vụ.

## 14. Chẩn đoán sự cố autofill và thông tin xác thực

Một lỗi “không hiện gợi ý mật khẩu” có thể do **form, cài đặt OS, provider, domain association, dữ liệu đã lưu hoặc phiên bản API**. Nếu nhảy ngay sang cách lưu mật khẩu riêng trong app, nhóm có thể làm hệ thống kém an toàn hơn.

### 14.1. Cây quyết định

~~~mermaid
flowchart TD
    A["Không đăng nhập/không hiện credential"] --> B{"Loại lỗi?"}
    B -->|Không có gợi ý input| C["Autofill hints/ContentType/textContentType"]
    B -->|Không có passkey| D["Provider, OS, DAL/AASA, rpId"]
    B -->|Sheet hiện nhưng bị hủy| E["User cancellation + lifecycle + fallback"]
    B -->|Credential trả về nhưng login thất bại| F["Server auth, expiry, challenge, scopes"]
    B -->|Hai dialog lưu mật khẩu| G["Autofill commit + CreatePasswordRequest"]
    B -->|Đăng nhập A hiện dữ liệu B| H["Session/cache tenant isolation"]
    C --> I["Tái hiện cùng thiết bị/provider và dùng tài khoản thử"]
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J["Sửa đúng tầng rồi kiểm thử hồi quy"]
~~~

### 14.2. Bảng triệu chứng và nguyên nhân thường gặp

| Triệu chứng | Giả thuyết cần thử | Bằng chứng/khắc phục |
| --- | --- | --- |
| **Không có gợi ý autofill trên Android XML** | Thiếu/wrong autofillHints, provider chưa bật, chưa có credential phù hợp, bàn phím/provider khác. | Kiểm tra UI XML đúng layout, settings provider, account test đã lưu và Android API. |
| **Compose không điền** | Dùng ContentType API sai phiên bản, thiếu semantics, field custom chưa hỗ trợ, provider không có dữ liệu. | So sánh Compose BOM/API, kiểm tra focus/text value và OS settings. |
| **iOS QuickType không hiện password** | UITextField sai textContentType, associated domain thiếu, tài khoản chưa lưu, custom keyboard. | Xem .username/.password, AASA/entitlement, thử provider và bàn phím hệ thống. |
| **Passkey Android không xuất hiện** | DAL sai signing certificate/rpId, chưa có passkey, Play services/provider hoặc phiên bản không hỗ trợ. | Xác minh assetlinks.json, APK signing, passkey ở provider, options JSON. |
| **Passkey iOS báo lỗi authorization** | webcredentials entitlement/AASA sai, rpId không thuộc associated domain, request lỗi. | Kiểm tra app ID, Team ID, AASA, challenge và device logs đã ẩn dữ liệu. |
| **Passkey UI thành công nhưng server từ chối** | Challenge hết hạn, origin/rpId mismatch, signature/credential ID không được xác minh. | Backend test với WebAuthn logs không chứa bí mật, kiểm tra correlation ID. |
| **Hai lần yêu cầu lưu password** | Credential Manager create + Autofill save cùng lúc. | Kiểm tra đường commit, saveSuppressionCredential nếu thích hợp, provider khác nhau. |
| **Mật khẩu được điền nhưng login sai** | Credential cũ, username sai, tài khoản đổi password hoặc backend có chính sách MFA. | Phân biệt credential retrieval và server auth response; cho sửa/đổi account. |
| **Gợi ý sai tenant/tài khoản** | App-domain liên kết rộng hoặc tài khoản được chọn khác; app tái sử dụng session cũ. | Hiển thị định danh được chọn trước tác vụ nhạy cảm, auth backend và phân vùng session. |
| **OTP bị lưu thành password** | Hints của trường OTP sai hoặc custom field bị nhận nhầm. | Đánh dấu one-time-code, thử dán/gợi ý/đăng nhập lại. |
| **Không hiện dialog sau nhiều lần chọn Not now** | Provider ghi nhớ từ chối gợi ý lưu. | Thử tài khoản/app data/provider test mới; không ép hiển thị liên tục. |
| **UI treo khi xoay máy giữa sheet** | Activity lifecycle/context và coroutine scope không được quản lý. | Log request instance/lifecycle không nhạy cảm, dùng context và owner đúng hướng dẫn. |

### 14.3. Ghi log theo luồng nhưng không lộ credential

Ví dụ một log **giả lập đã làm sạch**:

~~~text
09:00:00.100 authFlow=F-12 event=form_displayed platform=android
09:00:01.200 authFlow=F-12 event=credential_requested method=password
09:00:03.100 authFlow=F-12 event=credential_selected type=password
09:00:03.150 authFlow=F-12 event=server_auth_started
09:00:03.900 authFlow=F-12 event=server_auth_rejected category=expired
09:00:03.920 authFlow=F-12 event=manual_fallback_displayed
~~~

Log đủ để chứng minh **provider đã trả credential** rồi **server từ chối**, nhưng không chứa password, token, username thật hoặc dữ liệu người dùng. Nếu người dùng hủy ở 09:00:03, phải có event cancellation chứ không tạo server_auth_rejected sai.

**Không gửi bản đầy đủ của GetCredentialRequest chứa dữ liệu nhạy cảm hoặc WebAuthn assertion lên analytics.** Request ID/challenge có thể là một phần giao thức xác thực và không cần lộ trong log client.

### 14.4. Quy trình điều tra sáu bước

1. **Khoanh biểu hiện**: không xuất hiện gợi ý, không lấy credential, không lưu được, không xác minh được server, hay dữ liệu sau login sai account?
2. **Chốt môi trường**: Android/iOS version, bản debug/release, signing, credential provider, app build, package/bundle ID và domain staging/production.
3. **Xác minh form**: hints/content types, input type, auto-completion, focus, bàn phím và khả năng sử dụng thủ công.
4. **Xác minh hệ thống/provider**: dữ liệu tài khoản thử đã tồn tại, tài khoản có passkey không, người dùng đã bật autofill/provider chưa, sheet có xuất hiện không.
5. **Xác minh backend/association**: DAL/AASA, rpId, challenge, backend verification, session và tenant authorization. Không suy đoán khi chưa xem kết quả thực.
6. **Sửa đúng tầng và chạy lại ma trận**: kiểm thử cả provider mặc định và một provider khác, build đã ký tương ứng và đường fallback; kiểm tra không xuất hiện double prompt hoặc leak.

### 14.5. Những workaround nguy hiểm

| Cách sửa vội | Vì sao không nên | Thay bằng |
| --- | --- | --- |
| Lưu mật khẩu trong Room/SharedPreferences khi provider không gợi ý. | Lộ secret lâu dài và không giải quyết nguyên nhân API. | Sửa hint/association, dùng provider, giữ manual fallback. |
| Gửi credential thẳng lên analytics để debug. | Rò rỉ password/token/passkey response. | Correlation ID, event types không nhạy cảm. |
| Tự vẽ fake biometric/credential sheet. | Dễ gây phishing và nhầm với hệ thống. | APIs xác thực gốc và UX nút mở chuẩn. |
| Gọi Credential Manager mỗi lần onResume. | Có thể tạo sheet liên tục khi người dùng hủy hoặc xoay máy. | Trigger theo hành động/đường lifecycle phù hợp. |
| Bỏ kiểm tra server vì passkey sheet đã thành công. | Có thể chấp nhận assertion không hợp lệ hoặc sai quyền. | WebAuthn verification và session creation server-side. |
| Disable autofill toàn bộ app. | Cản password managers và accessibility. | Sửa từng trường và luồng save trùng cụ thể. |
| Tự xin READ_SMS chỉ để nhập OTP. | Tăng quyền nhạy cảm và rủi ro chính sách. | API OTP/Autofill hoặc nhập/dán thủ công. |
| Coi screenshot login là bằng chứng DAL/AASA hoạt động. | Form có thể hiện mà credential sharing thực tế chưa hoạt động. | Test provider trên build đã ký, domain association và phản hồi thực. |

### 14.6. Lỗi xuất hiện khác nhau giữa debug và release

Một Android debug build có thể dùng **chứng chỉ ký khác** Play release, khiến DAL không xác minh; iOS debug/staging có **bundle ID, Team ID hoặc entitlement** khác bản phát hành. Credential provider có thể chỉ có thông tin cho domain production. Vì vậy, môi trường thử phải khai báo rõ các cặp **app identity – signing – domain – server**. Không sửa assetlinks/AASA của production để thêm bừa một bản app không được ủy quyền chỉ nhằm giúp demo hoạt động.

## 15. Chiến lược kiểm thử autofill và credential manager

Các cơ chế điền và lưu credential phụ thuộc nhiều vào **người dùng, hệ điều hành và nhà cung cấp**, vì vậy kiểm thử bằng unit fake chỉ là một phần. Cần vừa kiểm tra form, state, domain association và backend, vừa kiểm tra luồng thực trên thiết bị.

### 15.1. Chọn đúng lớp kiểm thử

| Lớp test | Nên kiểm tra | Không thể chứng minh nếu chỉ có lớp này |
| --- | --- | --- |
| **Unit test** | Validation, AuthUiState, mapping kết quả Credential → request backend, lỗi/hủy/fallback. | Hệ điều hành đã hiển thị suggestion thật. |
| **ViewModel/repository test** | Loading, cancellation, backend rejection, token/session, logout/cache isolation. | DAL/AASA đúng và passkey được provider lưu thật. |
| **Compose UI Test/Espresso** | Trường có nhãn, nhập/dán thủ công, nút đăng nhập, lỗi và focus. | Password AutoFill của user hoạt động với mọi provider. |
| **XCUITest/UI test** | TextField/SecureField, tương tác lỗi, keyboard/focus, một số màn hệ thống phù hợp. | AASA/passkey provider trên mọi thiết bị hoặc mọi phiên bản iOS. |
| **Integration/WebAuthn backend test** | Challenge mới, registration/assertion verification, token, replay/expired/denied. | UI sheet thực hiện đúng với mọi credential provider. |
| **Device/provider test** | Suggestions/password save/passkey, cancellation, nhiều account, signing/associated domains. | Không tự bảo đảm backend chống replay nếu chỉ chạm UI. |
| **Security/privacy test** | Dữ liệu bị log, token ở storage, account isolation, server authorization. | Layout form có thể dùng tốt với TalkBack nếu không thử thêm trợ năng. |

### 15.2. Ma trận kiểm thử chính

| Mã | Nền tảng/điều kiện | Tình huống | Tiêu chí PASS |
| --- | --- | --- | --- |
| **A01** | Android XML/Views | Đã bật provider, có username/password test. | Gợi ý đúng trường; chọn điền giá trị; server xác thực trước khi mở dữ liệu. |
| **A02** | Compose phiên bản dự án | ContentType.Username/Password ở form. | Provider có thể điền theo hỗ trợ; không cần tự đọc kho mật khẩu. |
| **A03** | Android không có credential | Chọn “Đăng nhập đã lưu”. | Không crash, có đường nhập thủ công rõ ràng. |
| **A04** | Android có credential | Người dùng hủy system sheet. | Không coi là sai mật khẩu, không hiện lại sheet vô hạn. |
| **A05** | Android password registration | Server tạo tài khoản thành công rồi đề nghị lưu. | Provider có thể lưu nếu người dùng đồng ý; từ chối lưu không hủy tài khoản. |
| **A06** | Android với autofill + Credential Manager | Lưu password mới. | Không có dialog trùng ngoài hành vi provider được thiết kế. |
| **A07** | Android passkey | Domain association và challenge hợp lệ. | Tạo/đăng nhập passkey, backend xác minh và cấp session. |
| **A08** | Android debug vs release | Kiểm tra DAL theo signing cert thật. | Bản được ủy quyền hoạt động; bản không được ủy quyền không được chia sẻ. |
| **A09** | iOS UIKit | UITextField .username/.password và AASA. | QuickType/provider đề nghị credential đúng ngữ cảnh khi đã lưu. |
| **A10** | iOS SwiftUI | SecureField + .password, form hai bước nếu có. | Người dùng điền được; keyboard/focus và fallback hoạt động. |
| **A11** | iOS passkey | webcredentials entitlement và rpId hợp lệ. | AuthenticationServices trả assertion được backend chấp nhận. |
| **A12** | iOS Dynamic Type lớn + VoiceOver | Mở login/password/passkey CTA. | Nhãn đọc đủ nghĩa, trường/nút truy cập được. |
| **A13** | Android/iOS OTP | Mã được gợi ý hoặc nhập/dán tay. | Trường nhận mã đúng, server kiểm tra hạn dùng; không lưu như mật khẩu. |
| **A14** | Password cũ | Credential được autofill nhưng backend từ chối. | UI báo đúng lỗi/fallback; không đặt isLoggedIn=true. |
| **A15** | Server timeout | Credential đã chọn nhưng chưa có xác nhận. | Không tạo session giả; có retry hợp lý, không làm lộ password. |
| **A16** | Offline sau phiên hợp lệ | User đã đăng nhập trước, lưu nháp. | Chỉ truy cập dữ liệu theo offline policy; không yêu cầu credential UI trong background worker. |
| **A17** | Đổi tài khoản A → B | Logout rồi login B, vẫn có cache A. | B không thấy ảnh/biên bản/hàng đợi của A trái quyền. |
| **A18** | Account recovery | Người dùng mất passkey/password. | Luồng khôi phục theo policy, không mở dữ liệu nhạy cảm khi chưa xác thực. |
| **A19** | Android/iOS nhiều providers | Provider hệ thống và provider thứ ba. | Trường vẫn hỗ trợ fill/manual path, không giả định chỉ một vendor. |
| **A20** | Process/activity recreation | Xoay hoặc tái tạo app trong lúc đăng nhập. | Không leak Activity/callback, không gọi nhiều credential prompts, session đúng. |
| **A21** | Release signing + domains | Kiểm tra phân phối thử/bản ký thật. | DAL/AASA và các entitlements khớp build sản phẩm. |
| **A22** | Privacy instrumentation | Dùng tài khoản test, xem logs/crash/screenshot. | Không lưu/hiển thị password, token, OTP hoặc assertion ở kênh không phù hợp. |

**Không đánh dấu A07/A11 PASS chỉ vì có sheet của hệ điều hành.** Phải có kết quả server verify. **Không đánh dấu A16 PASS chỉ vì màn hình danh sách hiện cache**; phải kiểm tra account/tenant và dữ liệu offline theo quy tắc sản phẩm.

### 15.3. Kịch bản tự động hóa unit test

Giả sử có interface trừu tượng hóa provider:

~~~kotlin
sealed interface CredentialChoice {
    data class Password(
        val username: String,
        val password: String
    ) : CredentialChoice
    data object Cancelled : CredentialChoice
    data object NoneAvailable : CredentialChoice
    data class Failed(val category: String) : CredentialChoice
}

interface CredentialChooser {
    suspend fun choose(): CredentialChoice
}
~~~

Đây là **API giả định cho kiểm thử**, không phải kiểu sẵn có trong AndroidX. Password trong lớp mô tả chỉ được giữ tạm trong memory khi xác thực; **không serialize/log object này**, và không đưa vào saved state. Trong test, có thể dùng một giá trị mật khẩu giả không liên kết tài khoản thật.

Một test ViewModel/use case nên xác minh:

1. **Cancelled** → UI trở về trạng thái sẵn sàng, không gọi API login.
2. **NoneAvailable** → hiển thị form nhập, không đóng màn hình.
3. **Password** → gọi auth backend **một lần theo event**, không tạo session trước response.
4. **Server rejected** → UI báo thông tin phù hợp, không lưu token.
5. **Backend success** → tạo session theo account/tenant đã được xác thực.
6. **Sign out** → session bị thu hồi/xóa theo policy, dữ liệu tài khoản khác không bị trộn.

### 15.4. Kiểm thử credential provider thật không thể mock hoàn toàn

UI tests có thể **giả response của CredentialManager/AuthenticationServices** để kiểm tra state machine của app. Nhưng sự xuất hiện suggestion từ Google Password Manager, iCloud Keychain hoặc provider thứ ba là hành vi **hệ thống**; cần test trên thiết bị hoặc môi trường OS/provider được thiết lập đúng. Không gán nhãn “đã hỗ trợ mọi trình quản lý mật khẩu” chỉ từ một unit test.

Trước khi thử, sử dụng **tài khoản test riêng**, có quyền điều khiển credential, passkey và trạng thái provider; không sử dụng mật khẩu/codes của thành viên dự án, khách hàng hoặc tenant thật.

### 15.5. Accessibility và trải nghiệm lỗi

Với **TalkBack/VoiceOver**, kiểm tra:

- Tên trường, role/keyboard, mô tả mật khẩu bị che và trạng thái focus.
- CTA **Đăng nhập bằng passkey**, **Sử dụng mật khẩu**, **Khôi phục tài khoản** có nhãn rõ.
- System sheet được mở đúng lúc, có thể hủy/chọn account.
- Thông báo **“Mật khẩu không hợp lệ”**, **“Không có mạng”**, **“Không có credential đã lưu”** không bị gộp làm một.
- Khi Dynamic Type/font scaling lớn, nút và lỗi vẫn đọc/chạm được, bàn phím không che đường fallback.

Một test chỉ có assertion về chuỗi text tồn tại trong cây semantics chưa chứng minh người dùng thật có thể **thao tác từ đầu đến cuối** khi bàn phím và hệ thống credential sheet xuất hiện.

## 16. Bài thực hành: đăng nhập và tiếp tục làm việc ngoại tuyến trong FieldNotes

### 16.1. Bối cảnh bài tập và dữ kiện giả định

Đội phát triển FieldNotes cung cấp cả Android và iOS. Họ cần hỗ trợ đăng nhập mật khẩu, tận dụng autofill/password manager của hệ điều hành và bổ sung passkey cho người dùng đủ điều kiện. Sau khi đăng nhập, kỹ thuật viên có thể tạo biên bản tại hiện trường, kể cả lúc tạm thời mất mạng.

**Dữ liệu bài tập:**

| Đối tượng | Giá trị giả định | Vai trò |
| --- | --- | --- |
| **Domain website/ relying party** | fieldnotes.example | Host backend thử nghiệm trên giấy, không phải dịch vụ thật. |
| **Android app identity** | com.example.fieldnotes | Package name minh họa. |
| **iOS app identity** | com.example.fieldnotes với Team ID mẫu | Bundle/app identifier minh họa. |
| **Tài khoản A** | tech.a@example.test | Kỹ thuật viên thuộc đơn vị A. |
| **Tài khoản B** | tech.b@example.test | Kỹ thuật viên thuộc đơn vị B. |
| **Biên bản R-101** | localId local-R101, trạng thái QUEUED | Biên bản A đã lưu trên thiết bị khi không có mạng. |
| **Biên bản R-102** | localId local-R102, trạng thái SYNCED | Biên bản thuộc A đã được máy chủ xác nhận. |
| **Ảnh minh chứng** | P-01 thuộc R-101 | Tệp đã quản lý trong storage, không được đặt vào credential provider. |
| **Auth server** | Server giả hỗ trợ password/passkey + session | Tất cả kết quả xác thực phải được backend chấp nhận. |

**Không cung cấp mật khẩu hoặc token thật** trong đề. Với test, tạo tài khoản giả và secret thử riêng trong môi trường được kiểm soát. Trong bài này, không yêu cầu chạy server thật; nếu chỉ dùng fake auth service, phải ghi rõ điều gì chưa được chứng minh.

**Tình huống:** người dùng A đăng nhập trên Android bằng một mật khẩu đã lưu, tạo R-101 khi mất mạng, thoát app, trở lại và đồng bộ sau khi có mạng. Sau đó A đăng xuất, B đăng nhập trên cùng máy. Trên iOS, A có thể dùng passkey khi đã được đăng ký hợp lệ. Hệ thống phải ngăn B đọc R-101 nếu B không được cấp quyền.

### 16.2. Nhiệm vụ A — Phân biệt các thành phần

Vẽ một sơ đồ gồm:

1. **Login Form** với các trường username/password và nút passkey.
2. **Autofill/credential provider** do hệ điều hành/người dùng điều khiển.
3. **AuthCoordinator/use case** của app nhận kết quả.
4. **Backend** xác minh password hoặc WebAuthn assertion.
5. **Session repository** lưu session và account/tenant đang hoạt động.
6. **Report repository/Room/tệp** lưu R-101, P-01 và queue chờ đồng bộ.

Ghi rõ **mũi tên nào mang password tạm, assertion, session token và biên bản**. Giải thích vì sao **Credential Manager không được giữ ảnh P-01** và **Room không được giữ mật khẩu lâu dài dạng bản rõ**.

### 16.3. Nhiệm vụ B — Form Android

Chọn **XML/Views** hoặc **Jetpack Compose**:

- Đánh dấu trường username với ngữ nghĩa **Username**, password đăng nhập với **Password**.
- Tạo một luồng đăng ký riêng dùng **NewPassword** nếu bài triển khai đăng ký.
- Cung cấp cách nhập/dán thủ công và một nút rõ ràng để dùng saved credentials hoặc passkey.
- Khi hệ thống không có credential hoặc người dùng hủy sheet, quay lại form mà không crash.
- Khi người dùng nhấn đăng nhập, hiển thị loading và đợi backend; lỗi server không được đổi thành “autofill lỗi”.
- Chặn thao tác gửi trùng theo event/state hợp lý nhưng không biến disable Button thành bảo đảm backend exactly-once.

Nếu dùng Compose, ghi rõ **Compose UI version** và cú pháp **Modifier.contentType / Modifier.semantics** tương ứng. Nếu dùng Views, cung cấp **autofillHints** và quản lý binding theo lifecycle.

### 16.4. Nhiệm vụ C — Android Credential Manager

Thiết kế hai use cases:

**Lấy credential**

~~~text
Người dùng bấm "Dùng tài khoản đã lưu"
  -> Credential Manager getCredential
  -> Có PasswordCredential?
       Có -> Backend verify username/password -> session
       Không/Hủy -> Form nhập thủ công
  -> UI cập nhật state sau response
~~~

**Tạo/lưu credential**

~~~text
Người dùng đăng ký hoặc đổi mật khẩu
  -> Backend xác nhận thành công
  -> Credential Manager CreatePasswordRequest (nếu người dùng muốn)
  -> Provider có thể lưu hoặc người dùng từ chối
  -> Tài khoản/session vẫn tuân theo backend
~~~

Viết cách xử lý **GetCredentialException, CreateCredentialException, cancellation/no credential**. Xem xét tình huống **Autofill with Google hiện dialog lưu trùng** và điều kiện hợp lý cho saveSuppressionCredential, không thêm hint vô tội vạ.

### 16.5. Nhiệm vụ D — iOS Password AutoFill và passkey

Viết một form SwiftUI hoặc UIKit có:

- Username **.username**, password **.password**, trường tạo password **.newPassword** nếu có.
- Mã OTP **.oneTimeCode** nếu thiết kế cần bước xác thực bổ sung.
- Nút “Đăng nhập bằng passkey” và đường fallback mật khẩu.
- Nhãn/dynamic type/VoiceOver rõ ràng, có thể cuộn và dùng khi keyboard mở.

Vẽ quy trình passkey: **backend challenge → AuthenticationServices → assertion → backend verify → session**. Nêu **Associated Domains webcredentials** và yêu cầu AASA. Không chỉ chạy Face ID rồi tuyên bố login hoàn tất.

### 16.6. Nhiệm vụ E — Domain association và bản ký

Chuẩn bị hai checklist cấu hình:

**Android**

- Chỉ định package name thực tế của app.
- Xác định **signing SHA-256 certificate fingerprint** của build thử và build release được ủy quyền.
- Cấu hình **assetlinks.json** và relation chia sẻ credential tương ứng.
- Kiểm tra backend rpId/Android origin cho passkeys.
- Thử trên thiết bị với credential provider có dữ liệu test.

**iOS**

- Chỉ định **Team ID, bundle ID và Associated Domains entitlement**.
- Khai báo **webcredentials:domain** và cấu hình AASA hợp lệ.
- Kiểm tra app đã ký bằng profile phù hợp, domain reachable theo cơ chế Apple.
- Thử Password AutoFill/passkeys ở build thử tương ứng và build phát hành.

**Không sử dụng fingerprint/Team ID placeholder trong bản phát hành.** Nếu không có quyền cấu hình server/domain hoặc bản ký thực, báo rõ **BLOCKED/NOT RUN** cho bước đó trong bài tập.

### 16.7. Nhiệm vụ F — Offline, logout và đổi tài khoản

Trả lời bằng bảng state transition:

| Thời điểm | Sự kiện | Điều cần chứng minh |
| --- | --- | --- |
| **T0** | A đăng nhập online thành công. | Session thuộc A; server chấp nhận credential và cấp quyền phù hợp. |
| **T1** | Mạng mất, A lưu R-101 và P-01. | Repository commit; UI báo “Đã lưu trên thiết bị, chờ đồng bộ”, không báo synced. |
| **T2** | A đóng app rồi mở lại khi offline. | Cách mở local dữ liệu tuân theo chính sách session/offline; không cần password plaintext trong database. |
| **T3** | Mạng trở lại, worker bắt đầu sync. | Worker dùng session còn hợp lệ hoặc refresh policy; server xác minh quyền. |
| **T4** | A đăng xuất. | Session A bị xóa/revoke theo yêu cầu; UI không còn hiển thị dữ liệu A cho account khác. |
| **T5** | B đăng nhập. | B không nhìn thấy R-101/P-01/hàng đợi của A trái quyền. |

Nêu giải pháp khi **token hết hạn** ngay trước T3. Vì sao worker không nên bật credential chooser của Activity trong bối cảnh tác vụ nền? Nếu server yêu cầu đăng nhập lại, hàng đợi của A được giữ hoặc xóa thế nào theo chính sách, để không tự gửi dưới tài khoản B?

### 16.8. Nhiệm vụ G — Ma trận kiểm thử

Thiết kế tối thiểu **tám ca kiểm thử** từ A01–A22 ở mục 15, bắt buộc có:

- Autofill Android với ít nhất một provider và tình huống không có saved credential.
- User cancellation.
- Password đăng nhập được provider điền nhưng backend từ chối.
- Passkey Android **hoặc** iOS với backend verification.
- iOS Password AutoFill/UITextContentType (nếu nhóm triển khai iOS).
- Bản ký/domain association đúng.
- Mất mạng và token hết hạn sau một phiên hợp lệ.
- Đổi account A → B không lộ biên bản ngoại tuyến.
- Kiểm tra log không chứa mật khẩu/token/OTP.

Mỗi ca ghi rõ:

| Cột | Ý nghĩa |
| --- | --- |
| **Test ID** | Mã riêng; liên kết với yêu cầu sản phẩm. |
| **Môi trường** | Android/iOS version, provider, build/signing, domain, trạng thái mạng. |
| **Điều kiện đầu** | Credential đã lưu/chưa có, session, account, server challenge. |
| **Thao tác** | Các bước tái hiện, gồm thao tác hủy/từ chối nếu cần. |
| **Kết quả mong đợi** | UI state, server response, secure session, data isolation. |
| **Bằng chứng** | Unit/UI assertion, log đã làm sạch, provider UI, backend verify hoặc DB record. |
| **Kết quả thật** | PASS, FAIL hoặc NOT RUN; không tự suy diễn. |

**Không tuyên bố backend passkey đã an toàn nếu mới mock một callback AuthenticationServices.** Cần integration/security test cho việc xác minh WebAuthn thật hoặc nêu giới hạn rõ trong bài làm.

### 16.9. Gợi ý tự đối chiếu

Một thiết kế có cơ sở thường đạt những điểm sau:

- **Username/password/OTP** được gắn đúng ngữ nghĩa để provider gợi ý theo nền tảng.
- **Passkey** dùng challenge từ backend, app-domain association đúng và xác minh server-side.
- **Credential Manager/AuthenticationServices** được gọi ở thời điểm UI thích hợp, có cancellation/fallback.
- Không lưu **password plaintext** trong saved state/database, không log secret hay dùng mật khẩu làm URL query.
- Có sự khác nhau giữa **credential selected**, **server authenticated**, **session established** và **authorized to view R-101**.
- Session/cache/hàng đợi **phân vùng theo account**, tránh lộ A → B.
- Offline-first lưu **biên bản/ảnh**, không bypass xác thực hoặc tự phát token đăng nhập mới.
- Test trải nghiệm trên **provider và thiết bị thật**, không nhầm Preview/mock với kết quả tích hợp.

Một lời giải **chưa đạt** là tạo form login có hai EditText và một nút, sau đó gắn **isLoggedIn = true** ngay khi có password được tự động điền; điều đó bỏ qua backend và mọi vấn đề bảo mật, vòng đời, quyền và phiên.

## 17. Checklist triển khai và phát hành

### 17.1. Biểu mẫu và trải nghiệm

- [ ] Form có nhãn **username/password/new password/OTP** rõ và autofill hints/content types chính xác.
- [ ] Đăng nhập thủ công, dán mật khẩu và phương án khôi phục vẫn hoạt động khi không có provider.
- [ ] Trường password được che hiển thị nhưng không bị xem nhầm là đã mã hóa trong storage.
- [ ] Khi có nhiều tài khoản, người dùng có thể chọn đúng credential, không tự gán tài khoản cũ.
- [ ] Hủy system sheet không gây crash, loading vô hạn hoặc yêu cầu xuất hiện lặp.
- [ ] Nút đăng nhập, lỗi, bàn phím, font lớn và TalkBack/VoiceOver được kiểm tra.
- [ ] Đăng ký/đổi mật khẩu chỉ đề nghị lưu credential **sau khi backend xác nhận**.
- [ ] Không dùng autofill commit để thay thế kết quả đăng ký/đăng nhập.

### 17.2. Credential APIs và domain association

- [ ] Android Credential Manager được tích hợp với dependency/OS/provider theo phiên bản dự án.
- [ ] Có phân nhánh **PasswordCredential, passkey/custom credential, no credential, cancel, error**.
- [ ] Android app/website có **Digital Asset Links** đúng package name và signing cert cho các build được ủy quyền.
- [ ] iOS app/website có **webcredentials Associated Domains + AASA** đúng App ID.
- [ ] RpId/challenge/origin được server xác minh theo WebAuthn, không chỉ parse ở client.
- [ ] Chứng chỉ debug/staging/release và app ID/Team ID được kiểm tra riêng, không dùng placeholder.
- [ ] Luồng password save và Autofill không hiển thị double prompt ngoài chính sách.
- [ ] Nếu hỗ trợ passkey Autofill trong Android View, API level và thư viện đúng phiên bản; không mặc định có ở mọi Compose TextField.

### 17.3. Session, ngoại tuyến và bảo mật

- [ ] Không ghi password, OTP, passkey assertion, token vào Logcat, analytics, crash metadata hoặc URL.
- [ ] Không lưu password thô trong SharedPreferences, Room, DataStore, UserDefaults, Bundle hoặc SavedStateHandle.
- [ ] Session/token có secure storage, expiry, refresh/revoke và logout policy rõ.
- [ ] UI chỉ cho vào phần dữ liệu bảo vệ **sau backend authentication** và authorization phù hợp.
- [ ] Backend chống credential stuffing/replay, verify passkey và phân quyền theo entity/tenant.
- [ ] Biên bản/ảnh offline được lưu riêng khỏi credential store và có chính sách account isolation.
- [ ] Background worker không giả định UI credential chooser sẵn sàng hoặc token luôn còn hiệu lực.
- [ ] Logout/đổi tài khoản không rò rỉ dữ liệu offline và không tự xóa credential do provider quản lý.
- [ ] Luồng mất thiết bị, đổi mật khẩu, thu hồi passkey và account recovery được thiết kế theo chính sách.

### 17.4. Kiểm thử và bằng chứng

- [ ] Có unit test AuthUiState, validation và xử lý cancel/none/error.
- [ ] Có integration test server verify password/passkey, session và object-level authorization.
- [ ] Có UI test manual fallback, keyboard/focus, lỗi và khả năng tiếp cận.
- [ ] Có device test với provider thật trên Android và iOS (nếu sản phẩm hỗ trợ cả hai).
- [ ] Có thử DAL/AASA trên build ký đúng cho debug/staging/release.
- [ ] Có kiểm thử account A → B, offline, session expiry và worker retry.
- [ ] Có rà soát telemetry/screenshot/heap dump bằng tài khoản giả, không phát tán secret.
- [ ] Báo cáo **NOT RUN** cho bất kỳ trường hợp chưa thực thi; không ghi PASS chỉ từ screenshot form.

## 18. Tài liệu tham khảo chính thức

**Các API trong lĩnh vực credential thường thay đổi nhanh.** Khi triển khai production, cần đối chiếu tài liệu với **Android API level, AndroidX Credentials/Compose BOM, Xcode/iOS SDK, phiên bản Flutter/React Native, credential provider và backend WebAuthn** thực sự sử dụng:

### 18.1. Android

- [Android Developers – Authenticate with passwords](https://developer.android.com/identity/passwords) — Credential Manager cho password, save/retrieve, autofill hints và tránh lời mời lưu trùng.
- [Android Developers – Autofill in Compose](https://developer.android.com/develop/ui/compose/text/autofill) — ContentType, lưu và điền dữ liệu trong TextField.
- [Android Developers – Optimize your app for Autofill](https://developer.android.com/identity/autofill/autofill-optimize) — cấu hình hints trong Views và khắc phục vấn đề.
- [Android Developers – Integrate Credential Manager with autofill](https://developer.android.com/identity/autofill/credential-manager-autofill) — cách phối hợp lựa chọn credential với View-based inline/drop-down autofill khi OS hỗ trợ.
- [Android Developers – Credential Manager prerequisites](https://developer.android.com/identity/credential-manager/prerequisites) — Digital Asset Links, liên kết app/website và passkeys.
- [Android Developers – Choose the right passkey implementation](https://developer.android.com/identity/passkeys/architecture) — Credential Manager, browser/Auth Tab và WebView theo use case.
- [Android Developers – Create a passkey](https://developer.android.com/identity/passkeys/create-passkeys) và [Sign in with passkeys](https://developer.android.com/identity/passkeys/sign-in-with-passkeys) — registration/assertion với backend.
- [Android Developers – Security best practices](https://developer.android.com/privacy-and-security/security-best-practices) — bảo vệ thông tin người dùng và app.
- [Android Developers – App architecture](https://developer.android.com/topic/architecture) và [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — tách giao diện, session và công việc nền.

### 18.2. Apple

- [Apple Developer – Password AutoFill](https://developer.apple.com/documentation/security/password-autofill) — trải nghiệm điền và lưu mật khẩu của iOS.
- [Apple Developer – Enabling Password AutoFill on a text input view](https://developer.apple.com/documentation/security/enabling-password-autofill-on-a-text-input-view) — username, password, newPassword và oneTimeCode trong UIKit.
- [Apple Developer – UITextContentType](https://developer.apple.com/documentation/uikit/uitextcontenttype) — ngữ nghĩa trường nhập.
- [Apple Developer – ASAuthorizationController](https://developer.apple.com/documentation/authenticationservices/asauthorizationcontroller) — yêu cầu xác thực, delegate và presentation.
- [Apple Developer – Supporting passkeys](https://developer.apple.com/documentation/authenticationservices/supporting-passkeys) và [Connecting to a service with passkeys](https://developer.apple.com/documentation/authenticationservices/connecting-to-a-service-with-passkeys) — passkey/WebAuthn theo AuthenticationServices.
- [Apple Developer – Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains) — cấu hình entitlement và AASA.
- [Apple Developer – Domain-bound SMS codes](https://developer.apple.com/documentation/security/enabling-autofill-for-domain-bound-sms-codes) — mã xác thực một lần với liên kết domain.
- [Apple Developer – Keychain Services](https://developer.apple.com/documentation/security/keychain-services) — lưu secret/session của app theo chính sách nền tảng.

### 18.3. Web và đa nền tảng

- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/) — nền tảng xác thực public-key credentials và yêu cầu relying party.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/) — nguyên tắc passkey và khả năng sử dụng.
- [MDN – HTML autocomplete](https://developer.mozilla.org/en-US/docs/Web/HTML/Attributes/autocomplete) — username/current-password/new-password/one-time-code cho web forms.
- [Flutter – AutofillHints](https://api.flutter.dev/flutter/services/AutofillHints-class.html) và [AutofillGroup](https://api.flutter.dev/flutter/widgets/AutofillGroup-class.html) — hỗ trợ input autofill trong Flutter.
- [React Native – TextInput](https://reactnative.dev/docs/textinput) — autoComplete, secureTextEntry và các props liên quan.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) và [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) — kiểm soát authentication, session và lỗi phổ biến.

**Kết luận:** Hỗ trợ autofill là **gắn đúng ý nghĩa trường nhập** để hệ điều hành và trình quản lý credential giúp người dùng, không phải tự tạo kho mật khẩu riêng. Trên Android, kết hợp **Autofill Framework/Compose ContentType với Credential Manager**; trên iOS, dùng **Password AutoFill, UITextContentType, SwiftUI và AuthenticationServices**. Với passkey, cần **backend WebAuthn và liên kết app–website đúng**; với mọi phương thức, chỉ coi người dùng đăng nhập khi backend đã xác nhận và có session được quản lý an toàn. Dữ liệu biên bản ngoại tuyến, quyền truy cập và hàng đợi đồng bộ của ứng dụng di động phải có nguồn sự thật và vòng đời riêng, không phụ thuộc việc một trường mật khẩu vừa được tự động điền.
