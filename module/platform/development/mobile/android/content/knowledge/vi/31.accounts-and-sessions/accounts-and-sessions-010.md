# Xác thực lại bằng BiometricPrompt trước khi mở ghi chú riêng và xử lý khi người dùng hủy

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng có thể lưu những ghi chú thường và cả **ghi chú riêng**: kế hoạch cá nhân, bản nháp chứa thông tin nhạy cảm hoặc tài liệu không muốn người khác xem khi mượn điện thoại. Ứng dụng đã có tài khoản đăng nhập, ViewModel/StateFlow để quản lý màn hình, Room lưu ghi chú offline và WorkManager đồng bộ khi có mạng. Tuy nhiên, việc tài khoản đang đăng nhập **không nhất thiết đủ** để mở ngay một ghi chú riêng: sản phẩm có thể yêu cầu người đang cầm thiết bị **xác thực lại** bằng sinh trắc học hoặc mã khóa thiết bị.

AndroidX **`BiometricPrompt`** cung cấp giao diện xác thực do hệ thống điều khiển. Nhưng việc hiện một hộp thoại sinh trắc học không tự giải quyết mọi vấn đề: người dùng có thể **bấm Hủy**, quét vân tay không khớp, khóa tạm thời sau nhiều lần thất bại, đổi tài khoản hoặc rời màn hình trong lúc prompt còn mở. Một callback thành công đến muộn không được phép mở **ghi chú khác**; dữ liệu không được ló ra trong lúc chờ; một prompt xác thực tại thiết bị cũng **không thay thế** việc server kiểm tra quyền truy cập.

Bài thuộc chương **Phiên và tài khoản** này xây dựng quy tắc mở ghi chú riêng có thể kiểm thử, với ví dụ từ ứng dụng sổ tay ngoại tuyến. Trọng tâm là **xác thực lại trước khi hiển thị**, **xử lý hủy như một kết quả bình thường**, khóa lại khi phiên sử dụng thay đổi, và phân biệt một **UI gate** với bảo vệ mã hóa thật sự qua Android Keystore.

## 1. Mục tiêu học tập và dữ kiện ví dụ

Sau bài học, bạn có thể:

1. Phân biệt **đăng nhập tài khoản**, **authorization ở backend**, **xác thực cục bộ bằng BiometricPrompt** và **mã hóa dữ liệu bằng khóa có yêu cầu xác thực người dùng**.
2. Chọn cách sử dụng `BiometricManager.canAuthenticate()` và `BiometricPrompt.PromptInfo` với `BIOMETRIC_STRONG` hoặc kết hợp `DEVICE_CREDENTIAL` đúng chính sách thiết bị.
3. Phân biệt `onAuthenticationSucceeded()`, `onAuthenticationFailed()` và `onAuthenticationError()`; xử lý **người dùng hủy** mà không mở ghi chú hoặc tự động bật lại prompt.
4. Thiết kế trạng thái `Locked → Prompting → Unlocked` có **attempt ID**, `accountId` và `noteId` để chống callback cũ mở nhầm nội dung.
5. Tổ chức Activity/Fragment làm nơi điều khiển prompt, ViewModel giữ trạng thái ngắn hạn, Compose chỉ hiển thị nội dung sau khi được phép; không lưu cờ `unlocked=true` vào DataStore hay saved instance state.
6. Giải thích vòng đời mở khóa khi người dùng đổi ghi chú, chuyển tài khoản, đưa app xuống nền, process bị hủy hoặc hết hạn cho phép.
7. Nhận ra **giới hạn bảo mật của prompt chỉ bảo vệ UI** và biết khi nào cần thiết kế Android Keystore/CryptoObject để bảo vệ khóa giải mã thật.
8. Viết unit test cho state machine và lập ma trận kiểm thử trên emulator/thiết bị thật, bao gồm hủy, lỗi, thay đổi phiên, thiết bị chưa đăng ký sinh trắc học và WorkManager.

**Bối cảnh:** tài khoản đã xác thực `acct-A` có ghi chú `note-42` trong Room, được đánh dấu `isPrivate = true`. Người dùng nhấn vào ghi chú này. Ứng dụng phải hiện yêu cầu xác thực lại và **chỉ sau khi thành công** mới đưa nội dung vào màn hình riêng. Các ID chỉ phục vụ ví dụ; không được dùng ID do deep link tự cung cấp làm bằng chứng người dùng có quyền xem. Các tình huống hủy, quét sai, đổi tài khoản và thiết bị reboot ở phần thực hành là **những ca độc lập**, trừ khi đề bài yêu cầu nối tiếp.

## 2. Bốn lớp bảo vệ khác nhau: không thay thế lẫn nhau

Một ứng dụng sổ tay nhiều tài khoản cần phân biệt:

| Cơ chế | Trả lời câu hỏi | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Phiên đăng nhập** (session) | Người dùng đã đăng nhập tài khoản nào và credential còn hợp lệ không? | Người đang nhìn màn hình lúc này chắc chắn là chủ thiết bị. |
| **Authorization ở backend** | Tài khoản này có quyền đọc/sửa `note-42` theo chính sách server không? | Người khác đang cầm thiết bị không thể nhìn được UI đã mở. |
| **BiometricPrompt / device credential** | Android vừa xác thực người tương tác với thiết bị theo yếu tố được phép. | Tài khoản server nào đang được cấp quyền, hay dữ liệu Room mặc nhiên được mã hóa. |
| **Android Keystore + encryption** | Khóa giải mã có được bảo vệ bằng cơ chế thích hợp không? | Server sẽ chấp nhận yêu cầu của account này, hay mọi dữ liệu ngoài vùng mã hóa đều được bảo vệ. |

Ví dụ, dù BiometricPrompt xác thực thành công trên máy của `acct-A`, backend **vẫn phải** kiểm tra token và quyền đọc ghi chú khi API được gọi. Ngược lại, một API đã trả HTTP 200 cho tài khoản A không có nghĩa Compose nên hiện ghi chú riêng ngay mà bỏ qua chính sách xác thực lại trên thiết bị.

### 2.1. Prompt xác thực không tự làm Room trở thành kho dữ liệu bí mật

Nếu ứng dụng lưu `title/body` dưới dạng **plaintext** trong Room, một gate ở Compose chỉ ngăn người dùng thông thường **mở màn hình đó**. Nó không tự mã hóa database, không che dữ liệu trong notification, backup, log, ảnh chụp màn hình, các luồng truy vấn khác hay thiết bị đã bị xâm phạm. Với dữ liệu thật sự nhạy cảm, cần **threat model** và cân nhắc mã hóa dữ liệu cục bộ bằng khóa được bảo vệ thích hợp; phần Keystore được trình bày ở mục 10.

**Nguyên tắc:** một dòng `if (authenticated) showNote()` là điều kiện hiển thị cần thiết của UI gate, **không đủ** để tuyên bố có bảo mật mã hóa ở mức ứng dụng.

### 2.2. Xác thực lại không bằng đăng nhập lại

Một `BiometricPrompt` thành công xác minh theo cơ chế xác thực của **thiết bị**, không tạo access token backend, không tự refresh refresh token và không chọn tài khoản A hay B. Nếu session backend hết hạn trong khi ghi chú đang mở, ứng dụng vẫn phải xử lý 401/403 theo tầng phiên và quyền truy cập. Nếu người dùng hủy prompt, **không** vì thế xóa session đăng nhập hợp lệ; chỉ giữ **ghi chú riêng ở trạng thái khóa**.

## 3. State machine: trường hợp hủy phải luôn quay về khóa

Nên biểu diễn trạng thái riêng cho tính năng mở ghi chú, không trộn lẫn với boolean `isSignedIn` hay cờ `isPrivate` của dữ liệu.

```text
Người dùng chạm ghi chú riêng
                  │
                  ▼
      Kiểm tra phiên + chính sách quyền
                  │ hợp lệ
                  ▼
                LOCKED
                  │ người dùng bấm "Xác thực để mở"
                  ▼
          PROMPTING(requestId,
                 accountId, noteId)
                  │
       ┌──────────┼────────────┐
       │          │            │
  Success      User hủy    Scan không khớp
       │          │            │
       ▼          ▼            ▼
  Kiểm tra     LOCKED      Vẫn PROMPTING
  đúng attempt      │     (hệ thống có thể cho thử lại)
  + account + note  │
       │            │
       ▼            │
     UNLOCKED       │
       │            │
       ├── rời màn, hết hạn, đổi tài khoản
       ▼
     LOCKED
```

Tình huống khác như không có sinh trắc học, bị khóa tạm thời hoặc lỗi hệ thống cần trạng thái **Unavailable/ActionNeeded** để UI hướng dẫn người dùng; tất cả đều **không mở nội dung**.

| Sự kiện | Trạng thái sau sự kiện | Hành vi UI |
| --- | --- | --- |
| Vừa mở một ghi chú riêng. | `Locked` | Chỉ hiện màn che, tên chung và nút xác thực; **không hiển thị body**. |
| Người dùng chủ động yêu cầu xác thực. | `Prompting` | Hiện prompt hệ thống; không gọi prompt lặp mỗi lần Compose recomposition. |
| Quét sai nhưng prompt còn hoạt động. | `Prompting` | Không mở ghi chú; hệ thống có thể cho thử lại. |
| Người dùng bấm Hủy/Back trong prompt. | `Locked` | Giữ màn khóa; không báo đăng nhập tài khoản thất bại. |
| Xác thực thành công đúng attempt/phiên/ghi chú. | `Unlocked` | Cho phép tải/hiển thị nội dung trong phạm vi được cấp. |
| Thành công của một attempt cũ sau khi đã đổi ghi chú. | `Locked` cho ghi chú mới | Bỏ qua callback cũ, không mở nhầm. |
| Session đổi từ A sang B. | `Locked` | Xóa state hiển thị A khỏi màn B, kiểm tra lại authorization. |
| Rời màn, chuyển app xuống nền hoặc hết cửa sổ cho phép. | `Locked` | Ẩn nội dung và yêu cầu xác thực lại khi quay về. |
| Process chết/reboot. | `Locked` ở process mới | Không phục hồi quyền mở từ SavedStateHandle/DataStore. |

### 3.1. Hủy không phải thất bại xác thực sai vân tay

**Hủy** nghĩa là người dùng không hoàn tất bước xác thực ở thời điểm này. Người dùng vẫn có thể quay lại danh sách ghi chú hoặc bấm xác thực lần nữa sau đó. Nếu chính sách không bắt buộc khóa toàn ứng dụng, không nên:

- Tự động đăng xuất tài khoản.
- Xóa ghi chú khỏi Room.
- Tăng bộ đếm “nhập sai mật khẩu tài khoản” như một sự kiện backend.
- Bật prompt lại ngay trong `onAuthenticationError`, gây vòng thoại không dừng.
- Hiện một banner khẩn cấp “xác thực thất bại” chỉ vì người dùng bấm nút hủy bình thường.

### 3.2. Phải gắn kết quả với đúng yêu cầu mở

Giả sử người dùng bấm mở `(acct-A,note-42)`, prompt vẫn đang hiện, nhưng UI điều hướng sang `note-99`. Nếu callback trả thành công và code chỉ đặt `isUnlocked=true` toàn cục, note-99 có thể bị mở **mà chưa từng có yêu cầu xác thực cho nó**.

Vì vậy trạng thái yêu cầu phải mang ít nhất `(requestId, accountId, noteId)`. Khi callback về, so sánh **cả ba** với yêu cầu hiện tại và xác minh phiên đã xác thực chưa đổi. Chỉ khi tất cả còn hợp lệ mới cho phép xem nội dung. Mỗi lần người dùng tạo yêu cầu mới nên có requestId mới; **không** chuyển quyền mở từ ghi chú A sang B chỉ vì cùng tài khoản.

## 4. Cấu hình AndroidX Biometric và chọn authenticator

AndroidX Biometric cung cấp `BiometricManager` để kiểm tra khả năng xác thực và `BiometricPrompt` để hiển thị prompt có vòng đời phù hợp với Activity/Fragment. Ví dụ dependency Kotlin DSL:

```kotlin
// app/build.gradle.kts — trích đoạn, thay version theo bộ thư viện tương thích
dependencies {
    implementation("androidx.biometric:biometric:<biometric-version>")
    implementation("androidx.activity:activity-compose:<activity-version>")
    implementation("androidx.fragment:fragment-ktx:<fragment-version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<lifecycle-version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<lifecycle-version>")
}
```

Các ký hiệu `<...-version>` là chỗ điền version thực, **không** phải dependency có thể build nguyên văn. Tùy AndroidX/AGP/Kotlin và minSdk, chọn phiên bản tương thích. Trên Android phù hợp có thể khai báo quyền bình thường (normal permission) `USE_BIOMETRIC` trong manifest:

```xml
<uses-permission android:name="android.permission.USE_BIOMETRIC" />
```

Một số cấu hình dependency đã merge quyền này qua manifest thư viện; kiểm tra merged manifest để tránh hiểu nhầm. **Không yêu cầu runtime permission popup** giống camera/location chỉ vì khai báo `USE_BIOMETRIC`; người dùng tương tác với prompt hệ thống khi cần xác thực.

### 4.1. Chọn loại xác thực theo chính sách

Các hằng quan trọng từ `BiometricManager.Authenticators`:

| Lựa chọn | Ý nghĩa | Khi nào phù hợp? |
| --- | --- | --- |
| `BIOMETRIC_STRONG` | Chỉ cho phép sinh trắc học thuộc mức mạnh theo đánh giá nền tảng. | Ghi chú riêng yêu cầu sinh trắc học mạnh; không cho mở chỉ bằng PIN thiết bị trong cùng prompt. |
| `BIOMETRIC_WEAK` | Cho phép sinh trắc học đáp ứng mức yếu hơn, có thể bao gồm strong. | Tính năng rủi ro thấp hơn; không dùng thay strong nếu chính sách cần ràng buộc khóa mật mã. |
| `DEVICE_CREDENTIAL` | Cho phép mã khóa màn hình thiết bị (PIN/pattern/password). | Sản phẩm cho phép phương án thay thế khi người dùng không muốn hoặc không có sinh trắc học. |
| `BIOMETRIC_STRONG or DEVICE_CREDENTIAL` | Cho phép mạnh **hoặc** mã khóa thiết bị theo khả năng API/thư viện. | Có phương án dự phòng có chủ đích; cần kiểm thử ở các Android API level hỗ trợ. |

**Không dùng `BIOMETRIC_WEAK` như một bảo đảm tương đương `BIOMETRIC_STRONG`** khi thiết kế Keystore CryptoObject yêu cầu mức mạnh. Một số tổ hợp authenticator/Android phiên bản cũ có giới hạn hỗ trợ; hãy kiểm tra tài liệu phiên bản AndroidX Biometric mà project dùng và thử trên các thiết bị/API mục tiêu. Nếu chính sách yêu cầu “chỉ sinh trắc học”, đừng lặng lẽ bật mã khóa thiết bị để bỏ qua yêu cầu bảo mật.

### 4.2. Kiểm tra trước khi mở prompt

```kotlin
import android.content.Context
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG

fun strongBiometricReadiness(context: Context): Int =
    BiometricManager.from(context).canAuthenticate(BIOMETRIC_STRONG)
```

Ánh xạ kết quả theo trải nghiệm:

| Kết quả của `canAuthenticate` | Diễn giải | Hành động |
| --- | --- | --- |
| `BIOMETRIC_SUCCESS` | Thiết bị và trạng thái đăng ký đáp ứng lựa chọn. | Có thể bắt đầu prompt khi người dùng yêu cầu. |
| `BIOMETRIC_ERROR_NONE_ENROLLED` | Chưa đăng ký sinh trắc học phù hợp. | Hướng dẫn thiết lập trong Settings, hoặc credential fallback nếu chính sách cho phép. |
| `BIOMETRIC_ERROR_NO_HARDWARE` | Không có phần cứng phù hợp. | Hiện lựa chọn khác hợp lệ; không khởi chạy prompt vô ích. |
| `BIOMETRIC_ERROR_HW_UNAVAILABLE` | Phần cứng hiện tạm không khả dụng. | Hiện thử lại sau hoặc phương án hợp lệ; không mở note. |
| Các mã còn lại, ví dụ phiên bản không hỗ trợ/chính sách an toàn | Không bảo đảm có thể xác thực bằng lựa chọn đã chọn. | Hiện trạng thái không khả dụng, không suy ra thành công. |

Một thiết bị có camera hoặc cảm biến vân tay **không đủ** để kết luận authenticator phù hợp đang sẵn sàng; `canAuthenticate()` kiểm tra chính sách lựa chọn và khả năng tại thời điểm gọi. Kết quả có thể thay đổi nếu người dùng vừa đăng ký/xóa sinh trắc học hoặc hệ thống áp khóa tạm thời; vì vậy prompt vẫn phải xử lý mọi callback lỗi.

### 4.3. Cấu hình PromptInfo đúng với phương án đang dùng

Với **chỉ sinh trắc học mạnh**:

```kotlin
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricPrompt

val info = BiometricPrompt.PromptInfo.Builder()
    .setTitle("Xác thực để mở ghi chú riêng")
    .setSubtitle("Ghi chú sẽ chỉ hiển thị sau khi xác thực")
    .setAllowedAuthenticators(BIOMETRIC_STRONG)
    .setNegativeButtonText("Hủy")
    .build()
```

Với **sinh trắc học mạnh hoặc mã khóa thiết bị** (một **phương án cấu hình khác**):

```kotlin
import androidx.biometric.BiometricManager.Authenticators
import androidx.biometric.BiometricPrompt

val infoWithCredential = BiometricPrompt.PromptInfo.Builder()
    .setTitle("Xác thực để mở ghi chú riêng")
    .setAllowedAuthenticators(
        Authenticators.BIOMETRIC_STRONG or
            Authenticators.DEVICE_CREDENTIAL
    )
    // Không gọi setNegativeButtonText ở chế độ DEVICE_CREDENTIAL.
    .build()
```

**Quy tắc quan trọng:** `setNegativeButtonText()` **không được sử dụng cùng** cấu hình `DEVICE_CREDENTIAL` trong `setAllowedAuthenticators()`. Hệ thống tự cung cấp cách chọn phương án credential theo khả năng nền tảng; không “thêm nút Hủy” bằng cấu hình xung đột. Những snippet trên **là hai cách chọn thay thế**, không kết hợp vào một PromptInfo duy nhất.

## 5. ViewModel giữ gate theo requestId, tài khoản và ghi chú

Ví dụ sau tạo **mô hình trạng thái có thể kiểm thử**; không lưu nội dung ghi chú trong state trước xác thực. `SessionIdentity` là một abstraction cho **phiên đã xác thực** của ứng dụng; implementation thực phải lấy danh tính từ nguồn được quản lý đáng tin, không từ một ô nhập text hoặc deep link tùy ý.

### 5.1. Định nghĩa state và phiên

```kotlin
// com.example.notes.privategate.PrivateNoteGateState.kt
package com.example.notes.privategate

interface SessionIdentity {
    fun activeAccountId(): String?
}

sealed interface PrivateNoteGateState {
    data object Locked : PrivateNoteGateState

    data class Prompting(
        val requestId: String,
        val accountId: String,
        val noteId: String
    ) : PrivateNoteGateState

    data class Unlocked(
        val accountId: String,
        val noteId: String
    ) : PrivateNoteGateState

    data class ActionNeeded(
        val description: String
    ) : PrivateNoteGateState
}
```

`Locked` là trạng thái mặc định. Chỉ `Unlocked(accountId,noteId)` cho phép dữ liệu được mở cho **đúng cặp**. `ActionNeeded` dùng cho phần cứng không sẵn sàng, bị khóa tạm thời hoặc lỗi khác, không đồng nghĩa cho truy cập tạm.

### 5.2. Quy tắc chuyển trạng thái trong ViewModel

```kotlin
// com.example.notes.privategate.PrivateNoteGateViewModel.kt
package com.example.notes.privategate

import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import java.util.UUID

class PrivateNoteGateViewModel(
    private val sessions: SessionIdentity
) : ViewModel() {
    private val _state = MutableStateFlow<PrivateNoteGateState>(
        PrivateNoteGateState.Locked
    )
    val state: StateFlow<PrivateNoteGateState> = _state.asStateFlow()

    // Phạm vi route đang thực sự được yêu cầu hiển thị.
    private var currentTarget: Pair<String, String>? = null

    fun onTargetChanged(accountId: String, noteId: String) {
        val next = accountId to noteId
        if (currentTarget != next) {
            currentTarget = next
            _state.value = PrivateNoteGateState.Locked
        }
    }

    fun begin(accountId: String, noteId: String): String? {
        val target = accountId to noteId
        if (sessions.activeAccountId() != accountId ||
            currentTarget != target
        ) {
            _state.value = PrivateNoteGateState.Locked
            return null
        }

        val requestId = UUID.randomUUID().toString()
        _state.value = PrivateNoteGateState.Prompting(
            requestId = requestId,
            accountId = accountId,
            noteId = noteId
        )
        return requestId
    }

    fun onAuthenticationSucceeded(requestId: String) {
        val pending = _state.value as?
            PrivateNoteGateState.Prompting ?: return

        // Không tin callback đến muộn của prompt cũ.
        if (pending.requestId != requestId) return
        if (sessions.activeAccountId() != pending.accountId ||
            currentTarget != (pending.accountId to pending.noteId)
        ) {
            _state.value = PrivateNoteGateState.Locked
            return
        }

        _state.value = PrivateNoteGateState.Unlocked(
            pending.accountId, pending.noteId
        )
    }

    fun onAuthenticationFailedAttempt(requestId: String) {
        // Một lần quét không khớp không đồng nghĩa prompt kết thúc.
        // Không mở nội dung; giữ Prompting cho tới callback cuối.
        val pending = _state.value as?
            PrivateNoteGateState.Prompting ?: return
        if (pending.requestId != requestId) return
    }

    fun onPromptCancelled(requestId: String) {
        val pending = _state.value as?
            PrivateNoteGateState.Prompting ?: return
        if (pending.requestId == requestId) {
            _state.value = PrivateNoteGateState.Locked
        }
    }

    fun onPromptUnavailable(requestId: String, message: String) {
        val pending = _state.value as?
            PrivateNoteGateState.Prompting ?: return
        if (pending.requestId == requestId) {
            _state.value = PrivateNoteGateState.ActionNeeded(message)
        }
    }

    fun lockNow() {
        _state.value = PrivateNoteGateState.Locked
    }

    fun lockUnlockedContentOnBackground() {
        if (_state.value is PrivateNoteGateState.Unlocked) {
            lockNow()
        }
    }
}
```

Điểm quan trọng:

- `begin()` chỉ tạo một attempt khi **đúng phiên và đúng route**. Bên điều hướng phải gọi `onTargetChanged()` trước khi hiện nút mở.
- Callback từ prompt mang `requestId` được chụp tại thời điểm mở. Nếu người dùng chuyển note, logout, đóng prompt rồi mở lại, callback cũ **không thể** mở note mới.
- `onAuthenticationFailedAttempt()` không đặt Unlocked và không tự kết thúc prompt. Android có thể cho phép người dùng thử lại sau một lần nhận dạng không khớp.
- `onPromptCancelled()` trả về Locked như một kết quả bình thường, không đòi đăng nhập lại toàn tài khoản.
- `lockNow()` xóa quyền mở cục bộ; không thay đổi dữ liệu Room hoặc token backend.

**Vòng đời của trạng thái:** `StateFlow` thuộc ViewModel ở RAM và không được ghi trạng thái Unlocked vào `SavedStateHandle`, DataStore, Bundle hay Room. Khi process chết, ViewModel mới bắt đầu `Locked`. Khi Activity chỉ đổi cấu hình, ViewModel có thể sống tiếp; ứng dụng phải chọn chính sách khóa phù hợp khi app rời foreground, phiên đổi hoặc hết thời hạn, không ngầm coi cấu hình lại là lần đăng nhập mới.

### 5.3. Tại sao không dùng một biến mở khóa toàn cục?

```kotlin
// Không an toàn khi có nhiều ghi chú hoặc nhiều tài khoản:
// var unlocked = true
// if (unlocked) showAnyPrivateNote()

// An toàn hơn ở tầng UI:
val canShowThisNote =
    state is PrivateNoteGateState.Unlocked &&
    state.accountId == currentAccountId &&
    state.noteId == currentNoteId
```

Biểu thức trên là đoạn minh họa: `state` phải đã được gán kiểu thích hợp và `currentAccountId/currentNoteId` đến từ trạng thái điều hướng + phiên đáng tin. Dù gate trả `true`, repository/server **vẫn phải** kiểm tra account và quyền với tài nguyên khi thực hiện hành động truy cập.

## 6. Gọi BiometricPrompt tại Activity/Fragment và xử lý callback

`BiometricPrompt` cần một **`FragmentActivity` hoặc `Fragment`** theo constructor AndroidX tương ứng. Nó quản lý UI xác thực với sự hỗ trợ của FragmentManager và lifecycle; không tạo prompt như một SideEffect chạy mỗi lần Compose recomposition. Ở đây một **coordinator** nhận `FragmentActivity` và ViewModel, được gọi **từ thao tác người dùng**.

### 6.1. Gắn mỗi callback với requestId lúc tạo prompt

```kotlin
// com.example.notes.privategate.PrivateNotePromptLauncher.kt
package com.example.notes.privategate

import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity

class PrivateNotePromptLauncher(
    private val activity: FragmentActivity,
    private val gate: PrivateNoteGateViewModel
) {
    private var activePrompt: BiometricPrompt? = null

    fun show(accountId: String, noteId: String) {
        val requestId = gate.begin(accountId, noteId) ?: return

        val readiness = BiometricManager.from(activity)
            .canAuthenticate(BIOMETRIC_STRONG)
        if (readiness != BiometricManager.BIOMETRIC_SUCCESS) {
            gate.onPromptUnavailable(
                requestId,
                messageForReadiness(readiness)
            )
            return
        }

        val callback =
            object : BiometricPrompt.AuthenticationCallback() {
                override fun onAuthenticationSucceeded(
                    result: BiometricPrompt.AuthenticationResult
                ) {
                    super.onAuthenticationSucceeded(result)
                    gate.onAuthenticationSucceeded(requestId)
                }

                override fun onAuthenticationFailed() {
                    super.onAuthenticationFailed()
                    gate.onAuthenticationFailedAttempt(requestId)
                }

                override fun onAuthenticationError(
                    errorCode: Int,
                    errString: CharSequence
                ) {
                    super.onAuthenticationError(errorCode, errString)
                    when (errorCode) {
                        BiometricPrompt.ERROR_USER_CANCELED,
                        BiometricPrompt.ERROR_NEGATIVE_BUTTON ->
                            gate.onPromptCancelled(requestId)

                        BiometricPrompt.ERROR_CANCELED ->
                            gate.onPromptUnavailable(
                                requestId,
                                "Yêu cầu xác thực bị gián đoạn"
                            )

                        BiometricPrompt.ERROR_LOCKOUT,
                        BiometricPrompt.ERROR_LOCKOUT_PERMANENT ->
                            gate.onPromptUnavailable(
                                requestId,
                                "Thiết bị tạm khóa phương thức xác thực"
                            )

                        else ->
                            gate.onPromptUnavailable(
                                requestId,
                                "Không thể xác thực lúc này"
                            )
                    }
                }
            }

        val prompt = BiometricPrompt(
            activity,
            ContextCompat.getMainExecutor(activity),
            callback
        )
        activePrompt = prompt

        val promptInfo = BiometricPrompt.PromptInfo.Builder()
            .setTitle("Xác thực để mở ghi chú riêng")
            .setSubtitle("Xác thực ngay trên thiết bị")
            .setAllowedAuthenticators(BIOMETRIC_STRONG)
            .setNegativeButtonText("Hủy")
            .build()

        prompt.authenticate(promptInfo)
    }

    fun cancelForNavigation() {
        // Invalidate request trước: callback ERROR_CANCELED tới muộn
        // sẽ không thể đổi trạng thái ghi chú mới.
        gate.lockNow()
        activePrompt?.cancelAuthentication()
        activePrompt = null
    }

    private fun messageForReadiness(code: Int): String =
        when (code) {
            BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED ->
                "Chưa đăng ký sinh trắc học phù hợp"
            BiometricManager.BIOMETRIC_ERROR_NO_HARDWARE ->
                "Thiết bị không có sinh trắc học phù hợp"
            BiometricManager.BIOMETRIC_ERROR_HW_UNAVAILABLE ->
                "Cảm biến hiện không sẵn sàng"
            else ->
                "Phương thức xác thực này không khả dụng"
        }
}
```

**Tại sao requestId được đóng trong callback?** Khi prompt `note-42` cũ trả kết quả sau khi người dùng chuyển sang `note-99`, callback vẫn mang ID **của prompt cũ**. `gate.onAuthenticationSucceeded(requestId)` sẽ kiểm tra ID và target hiện hành, nên không cấp quyền mở note-99.

**Giới hạn vòng đời:** ví dụ này tạo coordinator/prompt cho từng yêu cầu nhằm làm rõ cách liên kết callback với attempt. AndroidX Biometric dùng FragmentManager để xử lý vòng đời prompt, và một số phiên bản khuyến nghị **thiết lập BiometricPrompt callback sớm khi Activity/Fragment được tạo**, đặc biệt khi có configuration change. Một triển khai production cần thử rotation, prompt được tái gắn callback và trường hợp Activity đã lưu state; nếu callback bị mất thì **phải fail closed** (giữ Locked), không tự chuyển sang Unlocked. Không gọi `authenticate()` khi host Activity đã bị hủy hoặc FragmentManager không còn trạng thái phù hợp.

### 6.2. Ghép launcher vào host Activity

Trong `FragmentActivity`, nơi điều hướng đã biết tài khoản/ghi chú đang được phép thử mở, tạo ViewModel bằng factory/DI và chuyển callback từ Compose sang launcher. Trích đoạn minh họa:

```kotlin
// Bên trong FragmentActivity (không phải toàn bộ Activity).
// gateViewModel: instance được tạo bằng ViewModelProvider/DI,
// với SessionIdentity là nguồn phiên đáng tin.
val launcher = PrivateNotePromptLauncher(this, gateViewModel)

setContent {
    PrivateNoteRoute(
        accountId = currentAccountId,
        noteId = currentNoteId,
        gate = gateViewModel,
        repository = privateNotesRepository,
        onRequestAuthentication = { account, note ->
            launcher.show(account, note)
        },
        onClose = {
            launcher.cancelForNavigation()
            finish()
        }
    )
}
```

Các biến `gateViewModel`, `currentAccountId`, `currentNoteId` và `privateNotesRepository` phải được cung cấp bởi navigation/session/DI của ứng dụng. Đây là **đoạn ghép**, không phải một Activity chạy độc lập khi copy nguyên văn.

Khi navigation đổi target, gọi `launcher.cancelForNavigation()` nếu prompt của ghi chú cũ còn hoạt động, rồi cập nhật `gate.onTargetChanged()`. Khi logout, khóa gate **trước khi** hiển thị phiên mới. Không bao giờ cho một deep link trực tiếp đặt trạng thái `Unlocked`.

### 6.3. Phân biệt ba loại callback

| Callback | Điều gì đã xảy ra? | Quyết định đúng |
| --- | --- | --- |
| `onAuthenticationSucceeded(result)` | Hệ thống báo xác thực thành công theo authenticator cho phép. | Kiểm tra requestId, phiên và note; nếu hợp lệ mới Unlocked. |
| `onAuthenticationFailed()` | Một lần thử nhận dạng sinh trắc học **không khớp**; prompt có thể còn mở. | Không mở nội dung; không tự gọi authenticate mới ngay. |
| `onAuthenticationError(code, text)` | Prompt **kết thúc do lỗi/hủy/gián đoạn/khóa tạm**. | Luôn giữ khóa, chọn thông điệp/hành động theo code. |

**Lỗi `ERROR_CANCELED` không nhất thiết do người dùng chủ động bấm Hủy.** Nó có thể phát sinh vì ứng dụng/hệ thống kết thúc xác thực. Vì vậy đoạn mã phân biệt `ERROR_USER_CANCELED`/`ERROR_NEGATIVE_BUTTON` với `ERROR_CANCELED`, nhưng **cả hai đều không mở ghi chú**.

### 6.4. Không lạm dụng `onAuthenticationError` để tự bật lại prompt

Một anti-pattern:

```kotlin
// SAI: có thể tạo vòng prompt không dứt khi người dùng chủ động hủy.
// override fun onAuthenticationError(code: Int, text: CharSequence) {
//     prompt.authenticate(promptInfo)
// }
```

Chính sách phù hợp là **chỉ hiện lại prompt khi người dùng có hành động mới** hoặc sau một quyết định rõ ràng của sản phẩm (ví dụ lỗi phần cứng tạm và người dùng bấm Thử lại). Khi nhận khóa tạm thời sau nhiều lần thất bại, không tìm cách bypass cơ chế hệ thống bằng cách đổi API hoặc tự nhập dữ liệu sinh trắc học.

## 7. Compose: che nội dung cho tới khi gate đúng account/note

Giao diện phải **fail closed**: khi `state` là Locked, Prompting hoặc ActionNeeded, Composable chứa nội dung riêng **không xuất hiện**. Chỉ đặt một overlay mờ lên nội dung đã vẽ nhưng vẫn giữ text trong semantics tree có thể khiến TalkBack hoặc các đường truy cập khác lộ dữ liệu; hãy **không compose phần nội dung nhạy cảm** trước khi gate hợp lệ.

### 7.1. Repository kiểm tra phạm vi dữ liệu

Ví dụ Room có khóa chính ghép `(accountId, noteId)` và DAO chỉ trả ghi chú **thuộc tài khoản được yêu cầu**:

```kotlin
// com.example.notes.data.local.PrivateNoteEntity.kt
package com.example.notes.data.local

import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class PrivateNoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val isPrivate: Boolean
)
```

```kotlin
// com.example.notes.data.local.PrivateNoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface PrivateNoteDao {
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId
          AND noteId = :noteId
          AND isPrivate = 1
        LIMIT 1
    """)
    fun observePrivateNote(
        accountId: String,
        noteId: String
    ): Flow<PrivateNoteEntity?>
}
```

Đây là schema minh họa dành cho bài học. Trong app thật, Room database cần khai báo Entity/DAO, migration khi schema thay đổi và chỉ scope theo account đã xác thực. `isPrivate=1` chỉ là **metadata phân loại**, không đồng nghĩa các cột `title/body` được mã hóa. Truy vấn đúng account là một hàng rào chống nhầm dữ liệu **ở client**, không thay quyền truy cập backend.

### 7.2. Chỉ subscribe Flow dữ liệu riêng sau khi Unlocked

```kotlin
// com.example.notes.privategate.PrivateNoteRoute.kt
package com.example.notes.privategate

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.notes.data.local.PrivateNoteDao

@Composable
fun PrivateNoteRoute(
    accountId: String,
    noteId: String,
    gate: PrivateNoteGateViewModel,
    repository: PrivateNoteDao,
    onRequestAuthentication: (String, String) -> Unit,
    onClose: () -> Unit
) {
    val state by gate.state.collectAsStateWithLifecycle()

    LaunchedEffect(accountId, noteId) {
        gate.onTargetChanged(accountId, noteId)
    }

    val allowed = state is PrivateNoteGateState.Unlocked &&
        (state as PrivateNoteGateState.Unlocked).accountId == accountId &&
        (state as PrivateNoteGateState.Unlocked).noteId == noteId

    if (allowed) {
        PrivateNoteBody(accountId, noteId, repository)
    } else {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text("Ghi chú riêng đang khóa")
            if (state is PrivateNoteGateState.ActionNeeded) {
                Text(
                    (state as PrivateNoteGateState.ActionNeeded).description
                )
            }
            Button(
                enabled = state !is PrivateNoteGateState.Prompting,
                onClick = {
                    onRequestAuthentication(accountId, noteId)
                }
            ) {
                Text("Xác thực để mở")
            }
            Button(onClick = onClose) {
                Text("Quay lại")
            }
        }
    }
}

@Composable
private fun PrivateNoteBody(
    accountId: String,
    noteId: String,
    repository: PrivateNoteDao
) {
    val noteFlow = remember(accountId, noteId, repository) {
        repository.observePrivateNote(accountId, noteId)
    }
    val note by noteFlow.collectAsStateWithLifecycle(
        initialValue = null
    )

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        if (note == null) {
            Text("Đang tải hoặc không thể mở ghi chú")
        } else {
            Text(note!!.title)
            Text(note!!.body)
        }
    }
}
```

**Tính chất quan trọng:** `PrivateNoteBody()` chỉ được compose khi cặp account/note của `Unlocked` **trùng với route đang mở**; khi Locked, composable body rời composition và flow của nội dung không còn được collect ở nhánh này. Không cache `note.body` vào một `rememberSaveable`, `SavedStateHandle`, clipboard, thông báo hay event analytics.

Khi navigation đổi rất nhanh, `LaunchedEffect` có thể chưa cập nhật target trong tick đầu; biểu thức `allowed` vẫn so khớp **trực tiếp accountId/noteId**, tránh chớp nội dung của route cũ trên route mới. Với app production, repository chứa thêm check phiên/authz ở tầng truy cập để không đọc dữ liệu của account B chỉ vì UI truyền một chuỗi ID.

### 7.3. Phân biệt màn loading và ghi chú không tồn tại

Snippet nhỏ ở trên gộp `null` khi đang tải với null khi không tìm thấy note để tập trung vào gate. Ứng dụng thật cần UI state riêng như `Loading`, `NotFound`, `AccessDenied` và `Loaded` để người dùng không bị kẹt. **Tuy vậy:** dù trạng thái cuối là lỗi, không bao giờ trả nội dung riêng trong Snackbar/Logcat để “giúp debug”.

### 7.4. Hành động Hủy của người dùng

Khi người dùng chọn **Hủy** trong prompt, callback đưa ViewModel về `Locked`. Màn hình tiếp tục hiển thị thông điệp “Ghi chú riêng đang khóa” và hai hành động **“Xác thực để mở”** / **“Quay lại”**. Không tự hiện lại prompt, không hiển thị một phần `body` và không yêu cầu mạng chỉ vì người dùng hủy bước xác thực cục bộ.

**Trợ năng:** nút phải có nhãn văn bản rõ ràng, vùng bấm đủ lớn, có focus order hợp lý và thông điệp lỗi không chỉ phân biệt bằng màu. Khi TalkBack bật, nội dung ghi chú khóa không được tồn tại trong semantics tree; nếu trạng thái `ActionNeeded` xuất hiện, có thể dùng vùng thông báo phù hợp nhưng không để nó đọc tên/body bí mật.

## 8. Xử lý chi tiết khi người dùng hủy hoặc xác thực không thành công

Một chính sách tốt phải nhận diện **sự kiện kết thúc prompt** chứ không biến mọi callback thành “thất bại sai vân tay”. Mã và thông điệp lỗi có thể phụ thuộc phiên bản AndroidX Biometric/nền tảng, vì vậy nên xử lý có **nhánh mặc định an toàn**.

### 8.1. Bảng phân loại kết quả

| Tình huống | Tín hiệu thường gặp | Phản ứng của ứng dụng |
| --- | --- | --- |
| Người dùng bấm Hủy trong prompt chỉ sinh trắc học. | `ERROR_NEGATIVE_BUTTON`. | Khóa; giữ route hoặc quay lại theo lựa chọn; không tự bật lại. |
| Người dùng bấm Back hoặc bỏ prompt theo UI hệ thống. | `ERROR_USER_CANCELED` trong luồng phù hợp. | Khóa, không gán thành lỗi tài khoản hoặc mất dữ liệu. |
| App/hệ thống làm gián đoạn xác thực. | `ERROR_CANCELED`. | Không mở note; thông điệp nhẹ “Yêu cầu bị gián đoạn”, cho thử lại có chủ đích. |
| Một lần nhận dạng sinh trắc học không khớp. | `onAuthenticationFailed()`. | Vẫn Prompting nếu prompt còn hoạt động; không ghi session Unlocked. |
| Nhiều lần không khớp, hệ thống khóa tạm. | `ERROR_LOCKOUT`. | Giữ khóa, hướng dẫn chờ hoặc dùng fallback hợp lệ nếu chính sách cho phép. |
| Khóa mạnh hơn sau nhiều lần thất bại. | `ERROR_LOCKOUT_PERMANENT`. | Giữ khóa, làm theo yêu cầu mở khóa của hệ thống/credential được phép. |
| Phần cứng hiện không khả dụng. | `ERROR_HW_UNAVAILABLE` hoặc mã tương đương. | Giữ khóa, cho xem hướng dẫn hoặc thử lại sau. |
| Thiết bị chưa đăng ký sinh trắc học. | `BIOMETRIC_ERROR_NONE_ENROLLED` từ canAuthenticate, hoặc error tương ứng. | Gợi ý đăng ký hoặc phương án khác được phép; không tự bypass. |
| Prompt thành công cho ghi chú cũ nhưng route đã đổi. | Callback `onAuthenticationSucceeded()` của requestId cũ. | Bỏ kết quả, giữ khóa cho route mới. |
| Prompt thành công nhưng session đã chuyển từ A sang B. | Callback success nhưng `SessionIdentity` không còn trùng. | Không mở nội dung A hoặc B; khóa và yêu cầu bắt đầu lại đúng phiên. |

**Hủy là kết quả được phép**, không phải exception bắt buộc. Không đếm số lần người dùng bấm Hủy như những lần quét sai ở cảm biến. Việc xử lý khóa do **nền tảng** quyết định; ứng dụng không nên tự giả vờ mở khóa cảm biến hoặc thay đổi credential ngoài luồng chính thức.

### 8.2. Trạng thái UX sau khi hủy

Ví dụ copy trên màn:

> **Ghi chú riêng vẫn đang khóa.** Bạn có thể xác thực lại khi sẵn sàng hoặc quay về danh sách.

Không cần một modal lỗi khác đè lên modal hệ thống chỉ để nói người dùng đã bấm Hủy. Nếu họ muốn xem danh sách ghi chú thường, hãy cho phép mà không bắt đăng nhập lại toàn ứng dụng.

Nếu người dùng hủy **sau khi đã sửa một ghi chú riêng và chuẩn bị khóa lại**, ứng dụng cần chính sách autosave rõ ràng: lưu local draft theo transaction khi được phép và chỉ đóng màn sau kết quả; không mặc định hủy prompt là lệnh xóa nội dung. Trong ví dụ bài học, prompt diễn ra **trước khi mở**, nên không có một bản nháp mới cần discard chỉ từ hành động Hủy đó.

### 8.3. Tình huống lỗi không có phương án sinh trắc học

Nếu sản phẩm cho phép `DEVICE_CREDENTIAL`, hãy cung cấp lựa chọn cấu hình riêng ở mục 4.3 và kiểm tra nó hoạt động trên Android versions mục tiêu. Nếu sản phẩm **chỉ cho phép BIOMETRIC_STRONG**, hãy nói rõ khi thiết bị không đáp ứng và cung cấp luồng hỗ trợ hợp lệ theo chính sách; không hạ xuống `BIOMETRIC_WEAK` hoặc thay bằng một nút “Bỏ qua xác thực” để làm cho demo chạy được.

### 8.4. Không nhầm lỗi hệ thống với đăng nhập server

`BiometricPrompt.ERROR_LOCKOUT` không đồng nghĩa access token hết hạn. HTTP 401 từ API không đồng nghĩa vân tay vừa quét sai. Một người có thể xác thực thiết bị thành công nhưng phiên tài khoản đã hết hạn; khi ấy UI cần **cả hai điều kiện**: trạng thái mở tại thiết bị vẫn phải được đánh giá theo chính sách, còn hành động đọc server phải yêu cầu phiên hợp lệ.

## 9. Vòng đời mở khóa: rời màn, xuống nền, đổi tài khoản và hết hạn

Khi một ghi chú riêng đã được mở, không nên giữ `Unlocked` không giới hạn cho **mọi lần quay lại ứng dụng**. Tùy yêu cầu sản phẩm, có thể khóa ngay khi người dùng rời màn, khi app chuyển nền, khi đổi tài khoản, khi màn hình thiết bị bị khóa, hoặc sau một **cửa sổ thời gian ngắn**.

### 9.1. Chính sách cơ bản của bài: khóa khi không còn xem ghi chú

| Sự kiện | Chính sách đề xuất | Lý do |
| --- | --- | --- |
| Người dùng nhấn Quay lại danh sách. | Gọi `lockNow()` và rời route. | Không cho quay lại bằng lịch sử điều hướng mà tự mở note. |
| Người dùng mở note riêng khác. | `onTargetChanged()` khóa và vô hiệu hóa request cũ. | Xác thực cho note-42 không mở note-99. |
| Đổi account/logout. | Khóa trước khi chuyển phiên; reset route và state nội dung. | Không lộ dữ liệu A sang UI B. |
| App chuyển xuống nền sau khi nội dung đã mở. | Khóa nội dung đã Unlocked. | Hạn chế rò khi chia sẻ/mượn thiết bị. |
| Process chết/reboot. | Tạo ViewModel mới ở Locked. | Không khôi phục quyền mở từ disk. |
| Ghi chú bị thu hồi quyền trên server. | Đóng màn/hủy truy cập; đối soát dữ liệu cục bộ theo chính sách. | Prompt cục bộ không override backend authorization. |

Trong host Activity, có thể minh họa việc khóa **nội dung đã mở** khi Activity ngừng hiển thị:

```kotlin
// Bên trong host FragmentActivity, ví dụ chính sách UI gate.
override fun onStop() {
    super.onStop()
    gateViewModel.lockUnlockedContentOnBackground()
}
```

**Vì sao không vô điều kiện hủy mọi prompt trong `onStop()`?** Một số luồng xác thực qua màn hình **device credential** có thể khiến host Activity bị pause/stop do UI xác thực của hệ thống. Nếu cứ `cancelAuthentication()` ngay trong `onStop()`, ứng dụng có thể hủy chính luồng credential hợp lệ mà người dùng đang thực hiện. Mẫu trên khóa **nội dung đã Unlocked**, còn request `Prompting` được quản lý riêng. Với threat model yêu cầu khóa mọi lần chuyển nền, cần phân biệt prompt hệ thống hợp lệ và trường hợp người dùng thật sự rời app, rồi kiểm thử nhiều API/thiết bị; không thêm callback lifecycle đơn giản mà chưa kiểm chứng.

### 9.2. Trường hợp chuyển sang nền trong khi đang Prompting

Nếu app bị đưa xuống nền **không phải** vì người dùng đang tương tác với prompt/credential của hệ thống, một chính sách nghiêm có thể hủy yêu cầu đang chờ và khóa:

```kotlin
// Pseudocode chính sách tại tầng điều phối foreground/session:
// if (reallyLeftForeground && !systemAuthenticationUiActive) {
//     launcher.cancelForNavigation()
//     gate.lockNow()
// }
```

Các biến `reallyLeftForeground` và `systemAuthenticationUiActive` cần một **cơ chế lifecycle thực tế, đáng tin và được thử nghiệm**, không phải boolean đoán từ một `onPause()`. Nếu không phân biệt được, ứng dụng phải **fail closed**, không cho callback cũ mở note khác/phiên khác; tính mượt khi resume cần được xử lý sau. Không dùng `onResume()` như tín hiệu “đã xác thực” vì người dùng quay lại từ màn khác không phải một lần xác thực thành công.

### 9.3. TTL ngắn là lựa chọn thêm, không phải bảo đảm từ đồng hồ

Một sản phẩm có thể cho phép mở note trong tối đa **60 giây** sau lần xác thực gần nhất khi người dùng vẫn ở cùng route. Nếu thêm TTL:

- Lưu `unlockedAtElapsedRealtimeMs`/`expiresAtElapsedRealtimeMs` **chỉ trong RAM**; `SystemClock.elapsedRealtime()` thích hợp để so sánh thời lượng trong **cùng lần boot** hơn wall-clock.
- Kiểm tra TTL ở tầng xác định quyền đọc **mỗi khi sử dụng**; khi hết hạn, khóa UI và hủy subscription nội dung.
- Khi reboot, trạng thái phải mặc định Locked; không lấy elapsed time từ boot cũ để cấp quyền.
- Một ViewModel không tự phát tick theo giây nếu không có cơ chế quan sát; muốn ẩn UI đúng khi TTL hết, phải có tín hiệu/timer lifecycle-aware hoặc khóa khi rời màn. Không tuyên bố đã thực thi TTL chỉ bằng việc lưu một timestamp.
- Chế độ nhiều cửa sổ, screen-off và chuyển phiên phải được tính riêng; TTL không thay những sự kiện khóa bắt buộc.

Trong mã mẫu của bài, **không có TTL**, mà có chính sách khóa khi rời route/background. Không tự tuyên bố gate đã giới hạn 60 giây khi chưa viết cơ chế thực thi thời gian.

### 9.4. Khóa dữ liệu ở Recents, notification và log

Mặc dù Compose không vẽ body trước xác thực, khi một note đã mở người dùng có thể:

- Mở màn Recents và thấy snapshot của Activity.
- Chụp screenshot/screen recording tùy cấu hình.
- Thấy nội dung trong notification, shortcut, widget hoặc màn hình tìm kiếm của app.
- Thấy dữ liệu trong crash reports/analytics nếu app ghi log title/body.

Nếu tính năng yêu cầu ngăn screenshot/Recents preview ở mức OS cho cửa sổ phù hợp, có thể cân nhắc:

```kotlin
// Trong Activity chứa dữ liệu riêng, theo chính sách sản phẩm.
window.addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE)
```

`FLAG_SECURE` có thể chặn một số cơ chế capture/preview do Android kiểm soát, nhưng **không phải bảo đảm tuyệt đối trước mọi thiết bị/camera ngoài**, và có tác động đến khả năng chia sẻ màn hình/hỗ trợ từ xa. Không dùng nó thay mã hóa, phân quyền hay việc khóa state. Chỉ bật theo yêu cầu và kiểm thử UX/accessibility phù hợp.

### 9.5. Chuyển tài khoản phải hủy mọi quyền mở cục bộ

Khi chuyển từ `acct-A` sang `acct-B`:

1. Khóa gate và vô hiệu hóa requestId chưa hoàn tất.
2. Ngừng hiển thị các note/Flow đang được subscribe của A; không để Compose giữ snapshot title/body A trong UI B.
3. Khởi tạo route/VM theo tài khoản B hoặc dùng luồng session `flatMapLatest` với cơ chế xóa state cũ.
4. Kiểm tra credential/authorization backend của B trước hành động đọc/ghi.
5. Nếu WorkManager vẫn đang đồng bộ operations A, nó phải dùng credential của **A** theo chính sách hoặc dừng chờ xác thực; không được “mượn” session B.

BiometricPrompt không tự biết người dùng vừa đổi account. Đây là trách nhiệm của session coordinator của ứng dụng.

## 10. Ranh giới bảo mật: UI gate khác Keystore/CryptoObject

Một yêu cầu “xác thực lại trước khi mở ghi chú riêng” có thể có **hai mức bảo vệ**:

**Mức A — Gate trên giao diện.** BiometricPrompt báo thành công; ứng dụng mới render dữ liệu đã có trong Room. Mức này ngăn việc mở note qua UI bình thường, hữu ích cho trải nghiệm cá nhân. Nhưng nếu Room lưu plaintext, nội dung có thể đã sẵn trong storage hoặc các đường đọc nội bộ khác.

**Mức B — Giải mã chỉ sau xác thực thật.** Nội dung được mã hóa bằng khóa quản lý thích hợp; thao tác mật mã chỉ được phép khi người dùng đáp ứng yêu cầu xác thực của Android Keystore. Khi đó `BiometricPrompt` có thể nhận `CryptoObject` để ràng buộc kết quả với một thao tác mật mã cụ thể, thay vì chỉ trả một boolean.

### 10.1. Cách hiểu đường đi của dữ liệu

```text
MỨC A: UI gate
Room (title/body plaintext)
        │  tồn tại trên storage cục bộ
        ▼
Gate Unlocked? ── Yes ──► Compose hiển thị nội dung
        │
        No ──► Không compose body

MỨC B: Crypto-enforced access (thiết kế nâng cao)
Room (ciphertext + metadata)
        │
        ▼
Android Keystore key / Cipher operation
        │ yêu cầu user authentication hợp lệ
        ▼
BiometricPrompt.authenticate(promptInfo, CryptoObject)
        │ thành công + CryptoObject hợp lệ
        ▼
Giải mã → nội dung chỉ nằm trong vùng sử dụng cần thiết
        │
        ▼
Compose sau khi kiểm tra account/note/session
```

### 10.2. CryptoObject không chỉ là tham số trang trí

Một quy trình Keystore đúng cần:

1. Tạo khóa với thuộc tính phù hợp, ví dụ yêu cầu xác thực người dùng cho thao tác mã hóa/giải mã.
2. Đặt **chính sách mức authenticator** tương thích, thường là `BIOMETRIC_STRONG` cho crypto per-use; giới hạn khác nhau theo Android API và chế độ device credential.
3. Khởi tạo một `Cipher` với IV/nonce phù hợp thuật toán và mã bản ghi cần mở; không tái sử dụng IV cho thao tác mã hóa không cho phép.
4. Truyền `BiometricPrompt.CryptoObject(cipher)` vào `authenticate(promptInfo, cryptoObject)` khi mô hình/API hỗ trợ.
5. Chỉ dùng đối tượng crypto trả về sau `onAuthenticationSucceeded()` để giải mã đúng ciphertext và xác minh toàn vẹn (ví dụ AEAD).
6. Giữ bản rõ trong RAM thời gian ngắn, xóa quyền hiển thị khi khóa màn và tránh ghi lại plaintext ra log/backup.

Đoạn ý tưởng API (không phải chương trình mã hóa hoàn chỉnh):

```kotlin
// Cipher đã được tạo và cấu hình trong lớp crypto an toàn.
// PromptInfo phải tương thích với policy Keystore/API của thiết bị.
val cryptoObject = BiometricPrompt.CryptoObject(cipher)
prompt.authenticate(promptInfo, cryptoObject)

// Trong AuthenticationCallback.onAuthenticationSucceeded(result):
val authenticatedCipher = result.cryptoObject?.cipher
    ?: error("Authenticated Cipher was not returned")
// repository giải mã đúng ciphertext, kiểm tra account/note
// và không lưu bản rõ vào DataStore hoặc log.
```

**Cảnh báo:** đoạn trên **cố ý không** tạo khóa Keystore hay tự viết AES/GCM vì việc đó đòi thiết kế quản lý IV, vòng đời khóa, backup, thiết bị mất đăng ký sinh trắc học, lỗi `UserNotAuthenticatedException`, mã hóa metadata, recovery và nhiều phiên bản Android. **Không lấy snippet này làm bằng chứng dữ liệu đã được mã hóa an toàn.** Muốn bảo vệ ghi chú nhạy cảm ở mức cryptographic enforcement, cần triển khai và kiểm thử trọn giao thức mật mã/khóa với chuyên gia và tài liệu nền tảng phù hợp.

### 10.3. Những nguy cơ cần tính trước khi khóa giải mã phụ thuộc sinh trắc học

| Rủi ro | Hệ quả | Quyết định cần có |
| --- | --- | --- |
| Người dùng xóa/đăng ký lại sinh trắc học. | Một số khóa có thể mất hiệu lực theo policy. | Phương án phục hồi dữ liệu/quản lý khóa hợp lệ, không tạo cửa hậu. |
| Thiết bị không có BIOMETRIC_STRONG. | Không đáp ứng điều kiện crypto đã chọn. | Fallback được thiết kế trước, có cùng mức bảo vệ cần thiết nếu hỗ trợ. |
| App khôi phục backup ciphertext sang máy khác. | Keystore key cũ có thể không chuyển theo backup. | Thiết kế export/recovery hoặc không backup ciphertext không thể giải mã. |
| Người dùng đổi tài khoản. | Khóa và bản ghi có thể thuộc account khác. | Ràng buộc danh tính và cách ly ciphertext/metadata theo tài khoản. |
| WorkManager chạy khi app đang nền. | Không có foreground prompt hoặc key chưa được unlock. | Không giả lập success; để operation chờ auth người dùng nếu cần khóa. |

**BiometricPrompt chứng minh một lần xác thực tại thiết bị; Keystore policy mới giúp ràng buộc thao tác mật mã khi được cấu hình đúng.** Hai lớp này bổ sung cho nhau, nhưng cả hai không thay backend authorization.

## 11. Kết nối với Room, DataStore, WorkManager và phiên đăng nhập

Một sổ tay ngoại tuyến có thể cần đồng bộ ghi chú ngay khi app không mở. Điều này tạo ra một câu hỏi quan trọng: **WorkManager có được mở ghi chú riêng trong nền mà không hiển thị BiometricPrompt không?**

**Câu trả lời phụ thuộc chính sách bảo vệ dữ liệu, không phải chỉ phụ thuộc tên thư viện.**

| Mô hình lưu trữ/chính sách | Worker có thể làm gì? | Điều không được làm |
| --- | --- | --- |
| Room có plaintext, BiometricPrompt chỉ là **UI gate**. | Worker có thể đồng bộ qua repository nếu chính sách sản phẩm, session và backend authorization cho phép, nhưng cần thừa nhận dữ liệu không được khóa mã hóa bởi gate. | Không tuyên bố mọi đường đọc Room đều bắt buộc qua biometric. |
| Ghi chú riêng được mã hóa bằng khóa **per-use biometric**. | Worker có thể quản lý metadata, báo có công việc chờ hoặc gửi bản ciphertext không cần giải mã nếu hợp đồng cho phép. | Không tự hiện BiometricPrompt trong nền, không bypass Keystore để lấy plaintext. |
| Thao tác sync bắt buộc giải mã nội dung bằng khóa yêu cầu xác thực tương tác. | Đặt operation `WAITING_USER_AUTH`/trạng thái chờ người dùng và thông báo khi phù hợp; tiếp tục sau phiên foreground + unlock hợp lệ. | Không trả `Result.retry()` vô hạn khi không có khả năng hiện prompt. |
| User đang logout hoặc token API hết hạn. | Giữ outbox theo chính sách, chờ đăng nhập **đúng tài khoản** và quyền backend phù hợp. | Không dùng biometric success thay token đăng nhập, không dùng token B gửi nội dung của A. |
| User hủy prompt mở note. | Giữ note riêng ở Locked; các tác vụ sync hợp pháp có thể tiếp tục **nếu chính sách tách biệt rõ**. | Không suy rằng user hủy đồng nghĩa “xóa outbox/đăng xuất/từ chối vĩnh viễn mọi sync”. |

### 11.1. Không để Worker mở prompt từ background

`BiometricPrompt` là tương tác của **Activity/Fragment có người dùng hiện diện**. Một `CoroutineWorker` có thể được chạy khi thiết bị đang khóa hoặc Activity không tồn tại; vì thế không có lý do để Worker cố:

```kotlin
// SAI: WorkManager không phải Activity/Fragment để tự hiện prompt.
// class SyncWorker : CoroutineWorker(...) {
//     override suspend fun doWork(): Result {
//         showBiometricPromptWithoutActivity()
//         return Result.success()
//     }
// }
```

Đường phù hợp: khi cần xác thực để giải mã, Room/outbox lưu **lý do đang chờ**; một màn hình foreground hiển thị yêu cầu “Mở khóa để tiếp tục” khi người dùng chủ động tương tác. Sau xác thực và khi các điều kiện an toàn được thỏa, tầng use case mới thực hiện thao tác hoặc enqueue work phù hợp với cửa sổ quyền được cho phép. Với khóa Keystore per-use, có thể cần giải mã/copy vào vùng trung gian bảo vệ ngay trong phiên foreground; không giả định một lần xác thực sẽ cấp quyền vô hạn cho Worker chạy nhiều giờ sau.

### 11.2. DataStore chỉ nên lưu lựa chọn, không lưu quyền mở

DataStore Preferences có thể lưu cài đặt như `requireReauthForPrivateNotes=true` hoặc tùy chọn timeout **theo chính sách**. Nhưng không ghi:

```text
isBiometricAuthenticated = true
unlockedPrivateNoteId = "note-42"
unlockedUntil = "ngày mai"   ← nếu giá trị này tự cấp quyền sau reboot
```

Một dữ liệu được khôi phục từ backup có thể khiến ứng dụng hiểu nhầm rằng người dùng đã xác thực ở thiết bị khác. **Quyền mở tạm thời** phải đến từ sự kiện xác thực thành công hiện hành, gắn đúng target/session và bị vô hiệu hóa khi cần. DataStore không thay Android Keystore.

### 11.3. Room cần tách rõ metadata và nội dung nhạy cảm

Một kiến trúc nâng cao có thể có:

```text
Room:
  NoteMetadata(accountId, noteId, isPrivate, localRevision, syncState)
  NoteCiphertext(accountId, noteId, ciphertext, iv, keyVersion)
  SyncOutbox(operationId, accountId, noteId, payloadPolicy, status)

Foreground:
  User requests private note
      → check account/authorization
      → BiometricPrompt + crypto policy
      → decrypt only selected note if allowed
      → Compose content

Background:
  WorkManager
      → no interactive prompt
      → operate on allowed metadata/ciphertext
      → else WAITING_USER_AUTH
```

Đây là **sơ đồ kiến trúc**, không phải thiết kế mã hóa hoàn chỉnh. Các trường IV/keyVersion, lựa chọn khóa và cách truyền ciphertext qua backend phải được đặc tả và kiểm toán phù hợp. Nếu ứng dụng chỉ có UI gate và Room plaintext, không nên dùng tên `NoteCiphertext` làm người đọc tin rằng hệ thống đã mã hóa.

### 11.4. Một thao tác xác thực lại không thay thế quyền server

Trước khi tải hoặc cập nhật ghi chú từ backend:

1. Kiểm tra session xác định **đúng accountId**.
2. Backend xác minh quyền trên ghi chú ở **mỗi API request**.
3. Nếu UI cần reauth cục bộ, chỉ render nội dung sau callback success đúng target.
4. Nếu server trả 401/403, không tự coi fingerprint success đã giải quyết vấn đề.
5. Khi đổi account, hủy các request/prompt đang chờ, khóa dữ liệu cũ và không dùng WorkManager operation A với credential B.

Nhờ phân tầng rõ ràng, người dùng bấm Hủy sẽ có **tác động đúng phạm vi**: không mở ghi chú riêng, nhưng không vô tình làm hỏng các tác vụ hoặc dữ liệu hợp lệ khác.

## 12. Unit test state machine, đặc biệt là hủy và callback đến muộn

State machine ở mục 5 không cần cảm biến sinh trắc học thật để kiểm tra **bất biến điều hướng**. Với một `SessionIdentity` giả, unit test có thể chứng minh mọi đường hủy/đổi account/đổi note đều giữ Locked. Kiểm thử này **không thể giả lập chính xác cảm biến hoặc prompt UI hệ thống**; phần đó cần test khác.

### 12.1. Fake session và các unit test thuần Kotlin

```kotlin
// src/test/.../PrivateNoteGateViewModelTest.kt
package com.example.notes.privategate

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PrivateNoteGateViewModelTest {
    private class FakeSession(
        var account: String?
    ) : SessionIdentity {
        override fun activeAccountId(): String? = account
    }

    @Test
    fun cancelKeepsPrivateNoteLocked() {
        val session = FakeSession("acct-A")
        val gate = PrivateNoteGateViewModel(session)

        gate.onTargetChanged("acct-A", "note-42")
        val requestId = gate.begin("acct-A", "note-42")!!
        assertTrue(
            gate.state.value is PrivateNoteGateState.Prompting
        )

        gate.onPromptCancelled(requestId)
        assertEquals(
            PrivateNoteGateState.Locked,
            gate.state.value
        )
    }

    @Test
    fun failedScanDoesNotUnlock() {
        val gate = PrivateNoteGateViewModel(FakeSession("acct-A"))
        gate.onTargetChanged("acct-A", "note-42")
        val requestId = gate.begin("acct-A", "note-42")!!

        gate.onAuthenticationFailedAttempt(requestId)
        assertTrue(
            gate.state.value is PrivateNoteGateState.Prompting
        )
    }

    @Test
    fun successAfterAccountSwitchDoesNotUnlock() {
        val session = FakeSession("acct-A")
        val gate = PrivateNoteGateViewModel(session)
        gate.onTargetChanged("acct-A", "note-42")
        val requestId = gate.begin("acct-A", "note-42")!!

        session.account = "acct-B"
        gate.onAuthenticationSucceeded(requestId)

        assertEquals(
            PrivateNoteGateState.Locked,
            gate.state.value
        )
    }

    @Test
    fun oldCallbackCannotOpenDifferentNote() {
        val gate = PrivateNoteGateViewModel(FakeSession("acct-A"))
        gate.onTargetChanged("acct-A", "note-42")
        val oldRequest = gate.begin("acct-A", "note-42")!!

        gate.onTargetChanged("acct-A", "note-99")
        val newRequest = gate.begin("acct-A", "note-99")!!
        assertNotEquals(oldRequest, newRequest)

        gate.onAuthenticationSucceeded(oldRequest)
        assertTrue(
            gate.state.value is PrivateNoteGateState.Prompting
        )
        gate.onAuthenticationSucceeded(newRequest)
        assertEquals(
            PrivateNoteGateState.Unlocked("acct-A", "note-99"),
            gate.state.value
        )
    }

    @Test
    fun noSessionCannotBeginAuthentication() {
        val gate = PrivateNoteGateViewModel(FakeSession(null))
        gate.onTargetChanged("acct-A", "note-42")

        assertNull(gate.begin("acct-A", "note-42"))
        assertEquals(
            PrivateNoteGateState.Locked,
            gate.state.value
        )
    }

    @Test
    fun backgroundLocksVisibleContent() {
        val gate = PrivateNoteGateViewModel(FakeSession("acct-A"))
        gate.onTargetChanged("acct-A", "note-42")
        val requestId = gate.begin("acct-A", "note-42")!!
        gate.onAuthenticationSucceeded(requestId)
        assertTrue(
            gate.state.value is PrivateNoteGateState.Unlocked
        )

        gate.lockUnlockedContentOnBackground()
        assertEquals(
            PrivateNoteGateState.Locked,
            gate.state.value
        )
    }
}
```

Vì trạng thái được đổi đồng bộ trên `MutableStateFlow` và ví dụ không chạy coroutine bất đồng bộ trong phương thức ViewModel, các phép assert trên có thể là **JUnit unit test**. Dự án thật cần bộ JUnit/AndroidX Lifecycle tương thích và nên thử thêm trường hợp callback lặp, logout trong lúc prompt đang hiển thị, kết quả callback sau khi route đóng, hai request gần nhau.

**Điểm đáng chú ý:** test `oldCallbackCannotOpenDifferentNote()` kiểm tra cả hai chiều: callback cũ **không mở** note-99; callback mới **đúng request** mới có thể mở. Chỉ viết test xác thực thành công thông thường sẽ không phát hiện lỗi “biến `unlocked` toàn cục”.

### 12.2. Test xử lý lỗi theo mã không dùng sensor thật

`PrivateNotePromptLauncher` phụ thuộc AndroidX Biometric nên nên tách thêm một **error classifier** thuần nếu muốn unit test các mã `ERROR_USER_CANCELED`, `ERROR_CANCELED`, `ERROR_LOCKOUT`. Ví dụ:

```kotlin
// Mô tả contract cho lớp phân loại, không phải adapter BiometricPrompt đầy đủ.
sealed interface PromptEndDecision {
    data object Cancelled : PromptEndDecision
    data object Interrupted : PromptEndDecision
    data object LockedOut : PromptEndDecision
    data object Unavailable : PromptEndDecision
}

fun classifyPromptError(code: Int): PromptEndDecision =
    when (code) {
        androidx.biometric.BiometricPrompt.ERROR_USER_CANCELED,
        androidx.biometric.BiometricPrompt.ERROR_NEGATIVE_BUTTON ->
            PromptEndDecision.Cancelled
        androidx.biometric.BiometricPrompt.ERROR_CANCELED ->
            PromptEndDecision.Interrupted
        androidx.biometric.BiometricPrompt.ERROR_LOCKOUT,
        androidx.biometric.BiometricPrompt.ERROR_LOCKOUT_PERMANENT ->
            PromptEndDecision.LockedOut
        else -> PromptEndDecision.Unavailable
    }
```

Lớp classifier có thể được test với các mã nguyên/AndroidX được chọn; mọi nhánh đều dẫn tới trạng thái **không mở ghi chú**. Không coi `ERROR_NEGATIVE_BUTTON` luôn xuất hiện: chế độ có `DEVICE_CREDENTIAL` không dùng nút negative tự tạo.

## 13. Ma trận kiểm thử thực tế trên emulator và thiết bị

Unit test đảm bảo state machine không mở nhầm ghi chú, nhưng việc Android thực sự cấp kết quả xác thực, thao tác cancel và tương tác với màn khóa cần được kiểm tra trên **emulator/thiết bị có cấu hình sinh trắc học thích hợp**. Không thể tạo một URI/tên người dùng giả rồi tuyên bố đã test cảm biến sinh trắc học thật chỉ bằng cách gọi trực tiếp `gate.onAuthenticationSucceeded()`.

### 13.1. Chuẩn bị phép thử

1. Dùng **tài khoản và ghi chú thử nghiệm**, không nhập nội dung nhạy cảm của người thật để kiểm thử.
2. Ghi Android API level, kiểu thiết bị, AndroidX Biometric version và phương án authenticator đã chọn (ví dụ chỉ `BIOMETRIC_STRONG`).
3. Với emulator hỗ trợ fingerprint test, đặt khóa màn hình và **đăng ký vân tay thử** trong Settings/Extended Controls theo hướng dẫn của emulator. Không giả định mọi emulator đã có fingerprint được đăng ký sẵn.
4. Chuẩn bị một tài khoản A, một tài khoản B, và hai ghi chú riêng khác nhau của A để kiểm tra callback đến muộn.
5. Đảm bảo API/Room test có thể phân biệt `Loaded` với `Locked`. Không chỉ dùng một ảnh chụp màn hình “không thấy title” làm bằng chứng duy nhất.
6. Nếu kiểm thử screen capture/Recents, ghi rõ chính sách `FLAG_SECURE` của Activity và phiên bản Android; các thiết bị/OEM có thể khác nhau.
7. Mỗi ca bắt đầu từ trạng thái cụ thể; **không nối kết quả của ca trước** vào ca tiếp theo nếu không được yêu cầu.

### 13.2. Ma trận kiểm thử tương tác

| Ca | Điều kiện và hành động | Kết quả đúng |
| --- | --- | --- |
| A — Mở ghi chú riêng | A nhấn `note-42` lần đầu. | UI hiển thị màn khóa, **body chưa được compose**. |
| B — Quét sinh trắc học thành công | A yêu cầu mở và xác thực thành công đúng request. | Gate Unlocked đúng `(acct-A,note-42)`, nội dung mới hiển thị. |
| C — Bấm Hủy | A yêu cầu mở rồi bấm Hủy/Back trong prompt. | Gate Locked; không tự mở lại prompt hoặc đăng xuất. |
| D — Quét không khớp một lần | Prompt còn mở, một lần nhận dạng sai. | Gate vẫn Prompting, không hiển thị body. |
| E — Nhiều lần quét sai | Thiết bị trả LOCKOUT. | Gate không Unlocked, UI hướng dẫn theo chính sách hệ thống. |
| F — Không có vân tay đăng ký | `canAuthenticate(BIOMETRIC_STRONG)` không thành công. | Không hiển thị nội dung; hướng dẫn đăng ký hoặc fallback hợp lệ. |
| G — Phần cứng không sẵn sàng | Sensor/biometric HW báo unavailable. | Trạng thái ActionNeeded, không bypass bằng nút “Mở”. |
| H — Đổi note khi prompt đang hiển thị | Request cũ cho note-42; chuyển sang note-99. | Hủy/vô hiệu hóa request cũ; callback cũ không mở note-99. |
| I — Callback cũ sau khi đã hủy | Request 1 hủy; mở request 2. Callback request 1 tới muộn. | Không ảnh hưởng request 2; chỉ callback đúng ID mới được xử lý. |
| J — Đổi account A → B | Prompt A chưa hoàn tất, app chuyển session B. | Gate Locked, không hiện dữ liệu A trong UI B. |
| K — Rời màn sau khi Unlocked | A mở note-42 rồi nhấn Quay lại. | Gate Locked; mở lại note phải xác thực theo chính sách. |
| L — App xuống nền | A đang xem note-42, nhấn Home hoặc chuyển app. | Gate khóa theo chính sách, không lộ body khi quay lại. |
| M — Recreate Activity/rotation | Trong prompt hoặc sau khi mở note, đổi cấu hình. | Không crash/bypass; callback và lifecycle có xử lý hợp lệ hoặc fail closed. |
| N — Process bị hủy | Trước đó note đã Unlocked, process chết rồi mở app lại. | Gate mới ở Locked, không phục hồi quyền bằng saved state. |
| O — Device credential fallback | Cấu hình cho phép credential và chạy trên API hỗ trợ. | Prompt cho phương án phù hợp, không dùng negative button cùng DEVICE_CREDENTIAL. |
| P — Phiên backend hết hạn | Biometric thành công nhưng API trả 401. | Không coi thành công biometric là token backend; yêu cầu xác thực tài khoản đúng cách. |
| Q — Server từ chối quyền | Account còn đăng nhập nhưng backend trả 403 cho note. | Không mở nội dung trái quyền chỉ vì prompt thành công. |
| R — WorkManager đang đồng bộ | Người dùng hủy prompt mở note riêng, work nền đã có policy hợp lệ. | Hủy gate UI không tự xóa outbox; worker không hiển thị prompt nền. |
| S — Keystore cần per-use auth | Cipher cần mở bằng user auth và Worker chạy nền. | Không bypass Keystore; operation chờ tương tác phù hợp hoặc xử lý ciphertext được phép. |
| T — TalkBack/large text | Bật TalkBack, tăng font, đi qua màn khóa/hủy. | Tên nút có nghĩa, không lộ body trong semantics khi locked. |

### 13.3. Kiểm tra callback trên thiết bị thay vì chỉ assert màu giao diện

Khi thử ca C/D/E, ghi lại:

- `requestId` giả lập hoặc một mã correlation không nhạy cảm trong hệ thống test.
- Callback đã nhận: success, failed attempt hay error cuối.
- `errorCode` nếu có, nhưng **không ghi dữ liệu sinh trắc học/credential**.
- `gate.state` cuối cùng.
- Route và account hiện hành khi callback tới.
- Bằng chứng phần nội dung riêng **không được collect/render** trước unlock và đã bị bỏ khi lock.

Một cuộc gọi `onAuthenticationFailed()` không tự kết thúc prompt, do đó ca D không nên assert `Locked` ngay nếu thiết kế vẫn ở `Prompting`. Ngược lại, `ERROR_NEGATIVE_BUTTON` là sự kiện kết thúc, nên ca C phải kết thúc ở Locked.

### 13.4. Điều gì là automation, điều gì cần thao tác người dùng?

Unit test có thể mô phỏng callback thành công/hủy ở tầng state machine. Compose UI test có thể nhấn nút “Xác thực để mở” và xác minh màn đang khóa. Nhưng **màn prompt hệ thống** không phải thành phần Compose của ứng dụng; khả năng điều khiển nó tự động tùy emulator, test harness và chính sách nền tảng. Khi không điều khiển được prompt hệ thống một cách tin cậy, hãy làm **manual/instrumented integration test** trên thiết bị thích hợp và ghi rõ bằng chứng, không ngụy tạo PASS bằng cách gọi trực tiếp callback trong app production.

### 13.5. Kiểm thử tính bí mật ngoài màn chính

Một ca có thể vượt qua UI gate nhưng vẫn lộ thông tin qua:

- Danh sách ghi chú hiển thị tiêu đề riêng ngay trước khi mở.
- Search suggestion, widget hoặc recent note list của ứng dụng.
- Notification nêu title/body trong khi device lockscreen.
- Clipboard/autofill, crash reports hoặc telemetry.
- Screenshot Recents trước khi `FLAG_SECURE` được áp.
- Flow/ViewModel của account A vẫn còn sống sau khi chuyển sang B.

Vì thế kiểm thử ghi chú riêng cần xét **tất cả bề mặt hiển thị**, không chỉ màn detail. Nếu sản phẩm quy định title cũng là nhạy cảm, danh sách phải có cách hiển thị ẩn/giới hạn tương ứng. Đây là quyết định chính sách sản phẩm, không tự suy `isPrivate` chỉ che body mà title công khai.

## 14. Những lỗi thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Coi đăng nhập tài khoản là đã hoàn tất yêu cầu xác thực lại. | Ghi chú riêng mở ngay khi ai đó mượn điện thoại đang đăng nhập. | Tách session đăng nhập khỏi BiometricPrompt gate. |
| Coi BiometricPrompt thành công là quyền đọc server. | Có thể vượt qua quy tắc authorization nghiệp vụ ở client. | Backend vẫn xác thực/ủy quyền từng request, client scope account/note. |
| Hiển thị `note.body` trước prompt rồi đặt một overlay mờ. | Nội dung có thể xuất hiện trong semantics/screenshot/khung hình chớp. | Không compose body hoặc subscribe Flow riêng khi Locked. |
| Dùng boolean `unlocked=true` toàn ứng dụng. | Xác thực note-42 có thể mở nhầm note-99/account B. | Gate gắn requestId + accountId + noteId. |
| Lưu `unlocked=true` trong DataStore/Room/SavedStateHandle. | Sau process death/backup, note có thể mở không qua xác thực mới. | Quyền mở chỉ tồn tại trong RAM, khóa khi vòng đời yêu cầu. |
| Mỗi Compose recomposition đều gọi `prompt.authenticate()`. | Prompt bị lặp, UX hỏng, callback tranh nhau. | Gọi từ hành động người dùng qua Activity/Fragment coordinator. |
| Khi người dùng Hủy thì gọi authenticate lại ngay. | Vòng lặp prompt, không tôn trọng quyết định người dùng. | Giữ Locked, chỉ thử lại khi người dùng yêu cầu. |
| Xử lý `onAuthenticationFailed()` như thành công. | Quét sai vẫn lộ note. | Giữ Prompting, không hiện nội dung. |
| Xử lý `ERROR_USER_CANCELED` như lỗi đăng nhập backend. | Đăng xuất/xóa bản nháp không liên quan. | Tách cancellation tại thiết bị khỏi trạng thái session. |
| Không kiểm tra callback đến muộn. | Thành công cũ mở ghi chú/phiên mới. | So khớp requestId + target + active account khi callback đến. |
| Dùng `setNegativeButtonText` cùng `DEVICE_CREDENTIAL`. | Cấu hình PromptInfo không hợp lệ. | Chọn cấu hình authenticator đúng; để hệ thống quản lý credential fallback. |
| Hạ xuống BIOMETRIC_WEAK khi mạnh không khả dụng dù policy yêu cầu mạnh. | Mức bảo đảm không còn như thiết kế. | Không tự hạ; hướng dẫn thiết lập hoặc phương án được chấp thuận. |
| Bỏ qua kết quả `canAuthenticate()`. | Prompt không thể bắt đầu hoặc lỗi khó giải thích. | Kiểm tra readiness và vẫn xử lý onError. |
| Quên xử lý ERROR_LOCKOUT/HW_UNAVAILABLE. | UX bị kẹt; người dùng không biết phải làm gì. | Giữ Locked/ActionNeeded, hướng dẫn phù hợp. |
| Hủy prompt trong mọi `onStop()`, kể cả luồng credential hợp lệ. | Xác thực bằng PIN của hệ thống có thể bị hủy ngoài ý muốn. | Phân biệt foreground/session với UI xác thực hệ thống và thử trên thiết bị thật. |
| Giữ Unlocked vĩnh viễn sau khi app vào nền. | Người mượn máy quay lại thấy nội dung riêng. | Khóa khi rời route/background và timeout theo policy. |
| Ghi title/body vào log để debug prompt. | Rò nội dung riêng qua logs/analytics. | Chỉ log mã trạng thái không nhạy cảm, bảo vệ dữ liệu test. |
| Dùng `FLAG_SECURE` như bằng chứng đã mã hóa Room. | DB plaintext vẫn tồn tại. | Tách screenshot policy khỏi Keystore/encryption. |
| Truyền CryptoObject nhưng không bảo vệ khóa/giao thức giải mã đúng. | Có thể tạo cảm giác an toàn giả về dữ liệu. | Thiết kế khóa và ciphertext/IV/tag/recovery trọn vẹn, review bảo mật. |
| Worker gọi BiometricPrompt khi Activity không tồn tại. | Không có UI tương tác hợp lệ; công việc bị kẹt. | Worker chờ user auth hoặc xử lý chỉ dữ liệu được phép không cần mở khóa. |
| Dùng token account B để sync outbox A sau logout/login. | Rò dữ liệu hoặc lỗi quyền backend. | Ràng buộc account/credential trong queue và kiểm tra backend. |
| Không test rotation/process death/cancel. | Chỉ đường success “happy path” chạy; lỗi truy cập trái policy bị bỏ sót. | Unit state machine + instrumented test prompt/lifecycle. |

## 15. Bài thực hành: mở ghi chú riêng, hủy prompt và giữ đúng phiên

**Đề bài.** Một ứng dụng ghi chú Android dùng Kotlin/Jetpack Compose. Dữ liệu trên thiết bị được quản lý bằng Room; ViewModel xuất luồng UI, WorkManager đồng bộ offline khi có điều kiện, backend kiểm tra phiên và quyền tài khoản.

Tài khoản `acct-A` đã đăng nhập hợp lệ, có hai ghi chú riêng:

| Trường | Ghi chú 1 | Ghi chú 2 |
| --- | --- | --- |
| `accountId` | `acct-A` | `acct-A` |
| `noteId` | `note-42` | `note-99` |
| `isPrivate` | true | true |
| Nội dung giả để kiểm thử | “Kế hoạch riêng A” | “Nhật ký riêng A” |
| Gate ban đầu | Locked | Locked |

Tài khoản `acct-B` cũng tồn tại trên hệ thống, nhưng **không được tự động thấy ghi chú của A**. Trong bài thực hành chọn chính sách **chỉ `BIOMETRIC_STRONG`**, không cho fallback bằng mã khóa thiết bị trừ khi bài yêu cầu thử một cấu hình thay thế độc lập. Mọi ca có `requestId` do ứng dụng sinh; ID trong đề dùng để dễ theo dõi chứ không phải ID cố định ở production.

**Các ca sau là độc lập.** Bắt đầu lại từ `Locked` và dữ liệu ban đầu ở trên cho mỗi ca, **không cộng dồn** dữ kiện của ca khác.

### 15.1. Ca A — Người dùng bấm Hủy

Tại thời điểm T1, A nhấn mở `note-42`. App tạo `request-1` rồi gọi prompt. Người dùng bấm **“Hủy”**.

**Câu hỏi:**

1. Trong lúc prompt đang hiển thị, state nào đúng và UI có được compose `body` ghi chú không?
2. Callback/error nào thường xuất hiện nếu dùng nút negative của prompt chỉ sinh trắc học?
3. Gate phải chuyển thành trạng thái nào sau khi nhận hủy?
4. Có nên tự gọi `authenticate()` lần nữa trong error callback, đăng xuất tài khoản A hoặc xóa `note-42` khỏi Room không?
5. Đề xuất hai hành động phù hợp trên màn hình sau khi người dùng hủy.

### 15.2. Ca B — Quét không khớp, sau đó thành công

Độc lập với A: A mở `note-42`, app tạo `request-2`. Lần quét đầu **không khớp**, prompt vẫn mở. Lần quét tiếp theo thành công, tài khoản và route vẫn là `(acct-A,note-42)`.

**Câu hỏi:**

1. Sau lần quét đầu, sự khác nhau giữa `onAuthenticationFailed()` và `onAuthenticationError()` là gì?
2. State sau lần quét không khớp phải là gì?
3. Khi nhận success cho `request-2`, cần xác minh những trường nào trước khi Unlocked?
4. Mục tiêu nào của test chỉ được chứng minh bằng unit test state machine, và mục tiêu nào cần thiết bị/emulator có authenticator phù hợp?

### 15.3. Ca C — Callback đến muộn sau khi đổi ghi chú

Độc lập với A/B:

1. A yêu cầu mở `note-42` bằng `request-3`.
2. Khi prompt chưa kết thúc, A điều hướng sang `note-99`; ứng dụng hủy/vô hiệu hóa request cũ.
3. A yêu cầu mở `note-99`, tạo `request-4`.
4. Vì một sự kiện đến muộn, callback “success” của `request-3` được gọi.
5. Sau đó callback success của `request-4` mới tới.

**Câu hỏi:**

1. Nếu code chỉ có `var unlocked = true` toàn cục, nguy cơ gì xảy ra ở bước 4?
2. Sau callback `request-3`, state nào được phép tồn tại cho note-99? Nội dung note-99 đã được hiện chưa?
3. Sau callback `request-4`, có thể mở note nào? Điều kiện kiểm tra là gì?
4. Thiết kế một unit test chứng minh request cũ không mở được note mới.

### 15.4. Ca D — Đổi tài khoản trong khi prompt đang hiển thị

Độc lập với A–C: A yêu cầu mở `note-42` bằng `request-5`. Trước khi prompt trả về, phiên của ứng dụng đổi thành `acct-B`. Ngay sau đó callback success của `request-5` tới.

**Câu hỏi:**

1. Thành công của sinh trắc học có chứng minh phiên backend vẫn là `acct-A` không?
2. `PrivateNoteGateViewModel.onAuthenticationSucceeded()` phải kiểm tra gì ngoài requestId?
3. UI của B có được hiển thị nội dung Room của A nếu hai tài khoản dùng cùng một noteId không?
4. Nếu Worker đang đợi gửi operation của A, có được dùng access token B không? Nếu không, xử lý hàng đợi thế nào?

### 15.5. Ca E — Thiết bị chưa có sinh trắc học mạnh

Độc lập với các ca trên: app yêu cầu `BIOMETRIC_STRONG`, nhưng `BiometricManager.canAuthenticate(BIOMETRIC_STRONG)` trả `BIOMETRIC_ERROR_NONE_ENROLLED`.

**Câu hỏi:**

1. Có nên gọi prompt rồi tự coi người dùng xác thực thành công nếu cảm biến không sẵn sàng không?
2. UI nên hiển thị thông điệp gì và giữ state nào?
3. Nếu sản phẩm muốn cho dùng PIN thiết bị, cần thay đổi cấu hình authenticator thế nào?
4. Có được dùng `setNegativeButtonText("Hủy")` khi `DEVICE_CREDENTIAL` được đưa vào `setAllowedAuthenticators` không?
5. Vì sao phải kiểm thử fallback trên API level/phiên bản thư viện mục tiêu thay vì giả định mọi máy hoạt động giống nhau?

### 15.6. Ca F — App xuống nền và process chết sau khi mở ghi chú

Độc lập với các ca trước: A đã xác thực thành công cho `note-42`, đang xem nội dung. Người dùng nhấn Home; sau đó process bị hệ thống kết thúc. App được mở lại từ launcher.

**Câu hỏi:**

1. Khi app xuống nền, chính sách ở mục 9 phải làm gì với nội dung đã Unlocked?
2. Sau process death, có được đọc một cờ `unlocked=true` trong DataStore để bỏ qua prompt không?
3. Nếu đã áp `FLAG_SECURE`, điều đó có nghĩa Room chắc chắn chứa ciphertext không?
4. Nếu WorkManager còn một operation cần đồng bộ ghi chú, prompt UI bị hủy có tự làm mất operation đó không?
5. Trong mô hình Keystore cần xác thực cho **mỗi lần giải mã**, worker nền có được tự bỏ qua xác thực không?

### 15.7. Gợi ý tự đối chiếu

| Ca | Kết quả mong đợi |
| --- | --- |
| A — Prompting | Chỉ hiện màn khóa và prompt; **không có body** trong màn/semantics. |
| A — User bấm Hủy | `ERROR_NEGATIVE_BUTTON` trong cấu hình có nút negative hoặc sự kiện cancel tương ứng; gate về `Locked`. |
| A — UX sau hủy | Cho **“Xác thực để mở”** / **“Quay lại”**; không tự prompt lại, không logout, không xóa note. |
| B — Quét sai | `onAuthenticationFailed()` không phải kết thúc prompt; vẫn `Prompting` nếu hệ thống còn cho thử. |
| B — Xác thực thành công | Chỉ Unlocked khi `requestId`, `accountId` và `noteId` còn khớp, session hợp lệ. |
| C — Callback cũ | `request-3` không mở note-99; `request-4` đúng target mới có thể mở note-99. |
| D — Session A→B | Callback cũ cho A bị bỏ; B không thấy nội dung A, kể cả trùng note ID. |
| D — Worker A | Không gửi bằng token B; chờ phiên A theo chính sách hoặc xử lý an toàn khác. |
| E — Chưa đăng ký sinh trắc học | Gate không Unlocked, hiển thị hướng dẫn thiết lập/fallback được phép. |
| E — Credential fallback | Dùng cấu hình `BIOMETRIC_STRONG or DEVICE_CREDENTIAL` nếu phù hợp, **không** gọi `setNegativeButtonText()` cùng cấu hình credential. |
| F — Xuống nền/process chết | Khóa nội dung; ViewModel mới mặc định Locked, không khôi phục quyền từ storage. |
| F — FLAG_SECURE | Có thể hạn chế capture; **không tự mã hóa Room**. |
| F — WorkManager | Outbox bền được quản lý riêng; Worker không tự bật prompt trong background. |
| Bảo vệ dữ liệu mật mã | Cần Keystore/key policy/CryptoObject/ciphertext đúng, không chỉ UI gate. |

### 15.8. Checklist áp dụng cho dự án thật

Trước khi phát hành tính năng ghi chú riêng:

1. **Phân loại tài liệu:** quyết định title, body, attachments, preview, search index và notification nào cần che.
2. **Định nghĩa threat model:** chỉ cần UI reauth hay cần Keystore-enforced decryption và mã hóa dữ liệu at rest.
3. **Chọn authenticator:** cấu hình `BIOMETRIC_STRONG` hoặc credential fallback theo chính sách, kiểm tra API hỗ trợ.
4. **Kiểm tra readiness:** xử lý `NONE_ENROLLED`, `NO_HARDWARE`, `HW_UNAVAILABLE` và mã bất ngờ bằng fail-closed.
5. **Giữ gate theo request:** state mang `requestId/accountId/noteId`; không dùng cờ Unlocked toàn cục.
6. **Tôn trọng cancellation:** người dùng hủy không mở nội dung, không tự bật prompt lại và không đăng xuất tài khoản khi không cần.
7. **Tách callback:** failed attempt khác terminal error; success còn phải kiểm tra phiên/route.
8. **Không đọc UI data quá sớm:** subscribe Room Flow và render Compose nội dung riêng chỉ sau state Unlocked hợp lệ.
9. **Khóa theo lifecycle:** rời route, chuyển tài khoản, vào nền, process death và timeout phải được xét rõ, đặc biệt khi credential UI có thể gây pause/stop.
10. **Không lưu quyền mở vào DataStore:** state Unlocked chỉ giữ trong RAM với vòng đời được quản lý.
11. **Backend authorization:** mọi API ghi chú kiểm tra quyền thực tế; biometric không tự phát token.
12. **WorkManager có chính sách riêng:** không gọi prompt ở nền, không gửi outbox A bằng token B, không retry vô hạn lỗi cần user auth.
13. **Kiểm thử nhiều tầng:** unit state machine, UI semantics/cancel, emulator/device sensor và lifecycle; không đánh đồng fake callback với xác thực thật.
14. **Bảo vệ dữ liệu bề mặt khác:** Recents, screenshot, notification, clipboard, log, backup và analytics theo chính sách.
15. **Bảo toàn offline:** hủy prompt không làm mất nội dung Room/outbox; thao tác cần Keystore auth thì chờ user thay vì lách bảo vệ.

**Kết luận:** yêu cầu **xác thực lại bằng BiometricPrompt trước khi mở ghi chú riêng** không chỉ là hiển thị một hộp thoại. Ứng dụng phải **giữ khóa khi người dùng hủy**, xử lý riêng lần nhận dạng không khớp và lỗi kết thúc, ràng buộc mỗi callback thành công với **đúng yêu cầu, tài khoản và ghi chú**, đồng thời khóa lại theo vòng đời phiên. Compose chỉ hiển thị nội dung khi gate hợp lệ; Room, DataStore và WorkManager không được tự biến một kết quả biometric thành quyền mở vĩnh viễn. Khi cần mức bảo vệ cao hơn, hãy thiết kế Keystore/CryptoObject và mã hóa thực sự, kết hợp với authorization backend, thay vì dựa vào một boolean Unlocked.
