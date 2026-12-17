# Hiển thị lỗi rõ nguyên nhân và cách người dùng khắc phục

> **Chương:** Biểu mẫu và nhập liệu  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn đạt lỗi bằng **vấn đề cụ thể, trường hoặc bước bị ảnh hưởng, nguyên nhân có đủ bằng chứng và hành động khắc phục khả thi**.
2. Phân loại lỗi **tại trường**, **quan hệ giữa các trường**, **quy tắc nghiệp vụ**, **quyền truy cập**, **mạng**, **lưu trữ local** và **đồng bộ máy chủ**.
3. Chọn đúng thành phần UI để thông báo: inline supporting text, form summary, banner, snackbar, dialog hoặc trạng thái toàn màn hình.
4. Kiểm tra biểu mẫu ở thời điểm phù hợp: on change, on blur, on submit và xác thực bất đồng bộ, không báo đỏ quá sớm trong khi người dùng đang gõ.
5. Triển khai Kotlin/Jetpack Compose với state, validation, ViewModel, callback, isError/supportingText và trạng thái lưu offline; biết cách dùng Android Views/TextInputLayout.
6. Đối chiếu giải pháp tương tự trên SwiftUI với @State, @FocusState, thông điệp sát trường và xử lý submit.
7. Hỗ trợ TalkBack/VoiceOver, focus, cỡ chữ lớn, keyboard/IME và lỗi nhiều trường; tránh mất dữ liệu khi thao tác thất bại.
8. Thiết kế kiểm thử chống stale async error, nhấn Lưu trùng, lỗi lưu, retry và hiển thị thông báo đúng trạng thái thực.

## 1. Tình huống: người dùng bấm Lưu và chỉ thấy “Có lỗi”

Nhân viên hiện trường tạo phiếu bảo trì với các trường:

- **Mã thiết bị:** theo quy tắc ví dụ của ứng dụng, có dạng EQ-xxx với xxx gồm ba chữ số.
- **Ghi chú:** tối đa 500 đơn vị ký tự theo quy tắc sản phẩm.
- **Ảnh đính kèm:** tùy chọn, phải có quyền truy cập tệp phù hợp.
- **Lưu trên thiết bị:** vẫn hoạt động khi mất mạng nếu local storage khả dụng.
- **Đồng bộ máy chủ:** chỉ hoàn tất sau khi có xác nhận thực tế từ backend.

Nhân viên nhập **EQ-4**, ghi chú hợp lệ rồi bấm **Lưu**. Một thông báo yếu:

> Có lỗi xảy ra.

Người dùng không biết trường nào sai, cần sửa ra sao, dữ liệu đã mất chưa, bấm lại có giúp ích không.

Thông điệp tốt hơn, đặt ngay dưới trường Mã thiết bị:

> **Mã thiết bị chưa đúng định dạng.** Nhập EQ- và ba chữ số, ví dụ EQ-042.

Nếu mã đã hợp lệ nhưng database local không ghi được, lỗi cần nói về **lưu trữ**, không gắn nhầm vào ô nhập:

> **Chưa lưu được bản nháp trên thiết bị.** Thử lại hoặc kiểm tra dung lượng trống. Nội dung bạn vừa nhập vẫn đang được giữ trên màn hình này.

Đặc biệt, không được khẳng định “thiết bị hết dung lượng” nếu hệ thống chỉ trả về một lỗi ghi tổng quát. Tính chính xác của **nguyên nhân** quan trọng như tính hữu ích của **hành động**.

## 2. Cấu trúc thông điệp lỗi: rõ vấn đề, vị trí, nguyên nhân, hành động

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Vấn đề** | Thao tác nào chưa thực hiện được? | Chưa lưu được phiếu |
| **Vị trí** | Trường hoặc bước nào gặp vấn đề? | Mã thiết bị |
| **Nguyên nhân có bằng chứng** | Điều kiện nào chưa đạt? | Còn thiếu hai chữ số |
| **Hành động khắc phục** | Người dùng cần làm gì tiếp? | Nhập dạng EQ-042 và bấm Lưu |

Không phải lỗi nào cũng có đủ cả bốn phần theo đúng thứ tự. Ví dụ mất kết nối mạng không thuộc riêng một trường; lỗi nên hiện ở mức form hoặc tác vụ.

Một công thức ngắn:

- **Lỗi trường:** “Tên trường + điều chưa đáp ứng + cách sửa”.
- **Lỗi form:** “Tác vụ chưa hoàn thành + vấn đề cụ thể + bước thử lại”.
- **Lỗi sync:** “Đã lưu local hay chưa + điều gì chưa tới server + cách tiếp tục”.
- **Lỗi xung đột:** “Có bản mới của dữ liệu + lựa chọn xem/so sánh/giữ bản nháp”.

### So sánh thông điệp

| Không nên | Nên dùng khi đúng ngữ cảnh |
|---|---|
| Dữ liệu không hợp lệ | **Mã thiết bị:** Nhập theo dạng EQ-042. |
| Lỗi 422 | **Ghi chú quá dài.** Rút ngắn để không vượt giới hạn. |
| Có lỗi hệ thống | **Chưa lưu được trên thiết bị.** Thử lại; nội dung đang nhập vẫn còn. |
| Lỗi 409 | **Phiếu đã được cập nhật ở nơi khác.** Xem phiên bản mới trước khi lưu đè. |
| Không có quyền | **Chưa thể mở camera.** Cấp quyền camera hoặc tiếp tục mà không chụp ảnh. |
| Không có Internet | **Chưa đồng bộ lên máy chủ.** Phiếu đã lưu local vẫn còn; thử lại khi có mạng. |

**Các ví dụ định dạng EQ-xxx và giới hạn ghi chú là giả định của bài**, không phải chuẩn áp dụng cho mọi ứng dụng.

## 3. Phân loại trước khi viết câu thông báo

Nếu không phân loại, app dễ lặp lại cùng một lỗi “Thử lại” cho mọi tình huống, kể cả trường nhập sai mà retry không thể tự sửa.

| Loại lỗi | Nguồn | Vị trí thường hợp lý | Người dùng có thể làm gì? |
|---|---|---|---|
| **Required** | Chưa nhập trường bắt buộc | Ngay dưới field | Nhập giá trị |
| **Format** | Sai cấu trúc dữ liệu | Ngay dưới field | Nhập theo ví dụ cụ thể |
| **Length/range** | Vượt giới hạn | Ngay dưới field/bộ đếm | Rút ngắn hoặc chọn giá trị hợp lệ |
| **Cross-field** | Hai trường mâu thuẫn | Gần nhóm trường + summary | Sửa một trong hai |
| **Business rule** | Không đủ điều kiện hoàn thành | Gần tác vụ hoặc form-level | Thực hiện bước còn thiếu |
| **Conflict** | Dữ liệu có bản cập nhật mới | Form-level hoặc màn hình so sánh | Xem phiên bản mới, chọn cách xử lý |
| **Authentication** | Phiên đăng nhập hết hạn | Form-level + đường đăng nhập lại | Đăng nhập |
| **Authorization** | Không có quyền sửa | Form-level | Chọn thao tác khác hoặc xin quyền |
| **Network/service** | Timeout hoặc không kết nối được | Banner/form-level | Thử lại khi đủ điều kiện |
| **Rate limit** | Hệ thống giới hạn yêu cầu | Form-level | Chờ theo hướng dẫn hoặc giảm tần suất |
| **Local storage** | Không ghi được database/file | Form-level, gần nút Lưu | Thử lại, kiểm tra dung lượng nếu phù hợp |
| **Permission** | Chưa được cấp quyền hệ thống | Gần tác vụ chụp ảnh/chọn file | Cấp quyền hoặc bỏ qua |
| **Unexpected** | Chưa nhận diện được nguyên nhân | Form-level | Thử lại hoặc liên hệ hỗ trợ |

Lỗi mạng **không** làm cho mã thiết bị trở thành không hợp lệ. Lỗi backend **không** đồng nghĩa bản nháp local chưa lưu. Mỗi tầng cần có thông báo riêng.

## 4. Chọn phạm vi hiển thị đúng

### 4.1. Inline error ở sát trường

~~~text
Mã thiết bị
┌────────────────────────────────┐
│ EQ-4                           │
└────────────────────────────────┘
(!) Mã thiết bị chưa đúng định dạng.
    Nhập EQ- và ba chữ số, ví dụ EQ-042.
~~~

Inline error giúp người dùng nhìn thấy **lỗi và nơi khắc phục cùng một lúc**. Lỗi cần tồn tại đủ lâu để đọc, không biến mất sau một snackbar vài giây.

### 4.2. Lỗi một nhóm trường

~~~text
Ngày bắt đầu       16/12/2026
Ngày kết thúc      15/12/2026
(!) Ngày kết thúc phải bằng hoặc sau ngày bắt đầu.
    Hãy sửa một trong hai ngày.
~~~

Đây là lỗi **quan hệ giữa hai trường**, không phải lỗi định dạng ngày. Không tự gắn “Ngày kết thúc sai định dạng” khi cả hai ngày đều đúng định dạng.

### 4.3. Form error summary

Sau khi bấm Lưu, nếu có nhiều lỗi:

~~~text
Chưa lưu được phiếu. Cần sửa 2 mục:
• Mã thiết bị: nhập dạng EQ-042.
• Ngày kết thúc: không trước ngày bắt đầu.

[Đến trường có lỗi đầu tiên]
~~~

Summary giúp người dùng biết **tổng thể số vấn đề**, nhất là biểu mẫu dài, nhưng không thay thế thông báo gần từng field.

### 4.4. Banner, snackbar và dialog

- **Banner** thích hợp cho lỗi còn tồn tại của toàn form: không kết nối máy chủ, bản nháp chưa đồng bộ, xung đột phiên bản.
- **Snackbar** thích hợp cho thông điệp ngắn, sự kiện có tính tạm thời, có thể thêm Undo. Không dùng làm **kênh duy nhất** để báo lỗi cần nhập lại.
- **Dialog** chỉ nên dùng khi cần quyết định có hậu quả, xác nhận hành động quan trọng hoặc không thể tiếp tục nếu chưa chọn. Không mở dialog cho mỗi ký tự nhập sai.
- **Full-screen error** phù hợp khi nội dung của màn hình không thể tải hoặc không thể sử dụng, nhưng không nên thay thế form chỉ vì một field sai.

Cần cân nhắc **severity và recovery**: lỗi nào tự biến mất khi sửa field, lỗi nào cần thử lại và lỗi nào cần hành động bên ngoài.

## 5. Khi nào hiển thị validation?

Thông báo lỗi ở mỗi ký tự có thể làm người dùng thấy bị phạt ngay khi đang nhập đúng:

~~~text
E       → sai định dạng
EQ      → sai định dạng
EQ-     → sai định dạng
EQ-0    → sai định dạng
EQ-04   → sai định dạng
EQ-042  → hợp lệ
~~~

Nếu tất cả các bước trung gian đều chuyển sang màu đỏ và đọc bằng screen reader, trải nghiệm sẽ nhiễu và căng thẳng.

| Thời điểm | Khi phù hợp | Rủi ro cần tránh |
|---|---|---|
| **On change** | Bộ đếm/độ dài, quy tắc đơn giản, phản hồi ít gây nhiễu | Báo đỏ khi người dùng mới gõ một ký tự |
| **On blur** | Field đã được người dùng rời khỏi | Không có cơ hội blur nếu field cuối rồi submit |
| **On submit** | Bảo đảm điều kiện trước khi ghi | Chỉ hiện lỗi ở cuối mà không chỉ nơi sai |
| **Sau submit lần đầu** | Cập nhật lỗi khi người dùng sửa | Spam announce hoặc giữ lỗi của giá trị cũ |
| **Async/server validation** | Quy tắc server-only như mã duy nhất | Hiện kết quả cũ cho text mới |

Một chính sách tham khảo:

1. Trước khi người dùng nhập, hiển thị **hướng dẫn** nếu cần.
2. Khi rời field, có thể hiển thị lỗi theo quy tắc đã rõ.
3. Khi submit, kiểm tra mọi field; hiện inline + summary và điều hướng tới lỗi đầu tiên.
4. Khi sửa, cập nhật lỗi đã hiện; tránh trì hoãn không cần thiết khi lỗi đã được sửa.
5. Kết quả server chỉ áp dụng cho **giá trị đã được kiểm tra**.

Không có chiến lược duy nhất phù hợp mọi biểu mẫu. Cần xem độ rủi ro, ngữ cảnh nhập, bàn phím và trợ năng.

## 6. State của một trường không chỉ là hợp lệ hay không

Một trường có thể sai định dạng nhưng app chưa cần hiện lỗi vì người dùng vẫn đang nhập.

Ví dụ:

~~~text
value = "EQ-4"
validation = INVALID_FORMAT
touched = false
blurred = false
submitted = false
showError = false

value = "EQ-4"
validation = INVALID_FORMAT
touched = true
blurred = true
submitted = false
showError = true

value = "EQ-4"
validation = INVALID_FORMAT
submitted = true
showError = true
~~~

Quy tắc minh họa:

\[
\text{showError} = \text{hasError} \land (\text{blurredAfterTouch} \lor \text{submitted})
\]

Tách bốn yếu tố:

- **raw value**: người dùng đang gõ gì;
- **validation result**: dữ liệu có đạt điều kiện không;
- **interaction state**: đã chạm/blur/submit chưa;
- **display state**: hiện thông báo ở đâu.

Không dùng một Boolean isError để diễn đạt toàn bộ tình trạng nếu UI còn cần biết **lý do**, **thời điểm** và **hành động sửa**.

### Giữ dữ liệu khi có lỗi

Không xóa input, ngày, ảnh hoặc ghi chú khi validation fail. Nếu bắt buộc phải chuẩn hóa khoảng trắng hay chữ hoa, chọn thời điểm phù hợp để không làm hỏng vị trí con trỏ/IME, đặc biệt với việc nhập tiếng Việt có dấu.

### Lỗi biến mất khi nào?

- Required biến mất khi người dùng nhập hợp lệ.
- Format biến mất khi thỏa quy tắc.
- Lỗi server gắn với **phiên bản input** và phải được vô hiệu nếu input đổi.
- Lỗi ghi local chỉ hết khi app đã thử lại và có kết quả, không tự chuyển sang trạng thái “đã lưu” vì người dùng đã sửa một ký tự.

## 7. Viết thông điệp cụ thể, không biến kỹ thuật thành câu đố

### Trường bắt buộc

**Kém:** Required.

**Tốt:** **Chưa nhập mã thiết bị.** Nhập mã trên nhãn thiết bị.

### Định dạng sai

**Kém:** Regex mismatch.

**Tốt:** **Mã thiết bị chưa đúng định dạng.** Nhập EQ- và ba chữ số, ví dụ EQ-042.

### Vượt độ dài

**Kém:** Error 422.

**Tốt:** **Ghi chú vượt giới hạn 500 ký tự.** Hãy rút ngắn trước khi lưu.

**Chú ý Unicode:** Kotlin String.length, Swift String.count và giới hạn server có thể dùng quy tắc đếm khác nhau. Nếu sản phẩm nói “ký tự”, cần thống nhất cách đếm đối với dấu tiếng Việt, emoji và grapheme clusters.

### Ảnh chưa được chấp nhận

**Kém:** Unsupported media.

**Tốt:** **Không thêm được ảnh này.** Chọn ảnh ở định dạng hệ thống hỗ trợ rồi thử lại.

Chỉ ghi rõ JPEG/PNG nếu app/server thật có hỗ trợ và biết chính xác nguyên nhân.

### Không kết nối được máy chủ

**Kém:** Internet error.

**Tốt:** **Chưa đồng bộ được phiếu lên máy chủ.** Nếu bản nháp đã lưu trên thiết bị, bạn có thể thử lại khi kết nối ổn định.

Chỉ khẳng định **đã lưu trên thiết bị** nếu repository xác nhận commit local. Nếu chưa, thông điệp phải nêu đúng tình trạng chưa lưu.

## 8. Phân biệt lỗi biểu mẫu, lỗi lưu local và lỗi đồng bộ

Một form hợp lệ có thể lưu local thất bại. Một phiếu có thể được lưu local thành công dù mạng đang mất.

~~~mermaid
flowchart TD
    A["Người dùng nhập form"] --> B["Bấm Lưu trên thiết bị"]
    B --> C{"Validation hợp lệ?"}
    C -->|"Không"| D["Lỗi inline + summary + đến field sai"]
    C -->|"Có"| E["Repository lưu local"]
    E --> F{"Commit local thành công?"}
    F -->|"Không"| G["Lỗi lưu thiết bị, giữ input + retry"]
    F -->|"Có"| H["Đã lưu trên thiết bị, chờ đồng bộ"]
    H --> I["Queue / worker đồng bộ khi hệ thống cho phép"]
    I --> J{"Máy chủ xác nhận?"}
    J -->|"Có"| K["Đã đồng bộ"]
    J -->|"Không"| L["Vẫn chờ đồng bộ, mô tả lỗi/retry"]
~~~

| Trạng thái thật | Thông điệp |
|---|---|
| Input chưa hợp lệ | Chưa lưu được: kiểm tra mục được đánh dấu |
| Đang ghi local | Đang lưu trên thiết bị… |
| Local ghi lỗi | Chưa lưu được trên thiết bị; thử lại |
| Local ghi thành công | Đã lưu trên thiết bị — chờ đồng bộ |
| Đồng bộ lỗi | Bản nháp local vẫn còn, chưa đồng bộ |
| Server xác nhận | Đã đồng bộ |
| Người dùng đã sửa sau lần lưu gần nhất | Có thay đổi chưa lưu |

Không gom cả local save và remote sync vào một Boolean success. Nếu còn thay đổi mới, UI không được gắn nhãn “đã lưu” cho phiên bản chưa ghi.

## 9. Mô hình lỗi có kiểu và bản địa hóa

Lưu mã lỗi hoặc domain error trong state thay vì đưa nguyên văn stack trace/backend response vào UI:

~~~kotlin
enum class FieldError {
    REQUIRED,
    INVALID_FORMAT,
    TOO_LONG
}

enum class SaveError {
    NOT_ENOUGH_SPACE,
    STORAGE_UNAVAILABLE,
    UNKNOWN
}

data class FormIssue(
    val fieldId: String,
    val error: FieldError
)
~~~

FormIssue dùng String chỉ để minh họa; sản phẩm nên dùng field ID dạng enum hoặc sealed hierarchy nếu có nhiều trường để giảm nhầm chính tả.

### Không hiện thẳng lỗi kỹ thuật

~~~text
HTTP 500 Internal Server Error
SQLITE_FULL /data/user/0/com.company.app/databases/main.db
java.net.SocketTimeoutException: 10.0.0.4:8080
Bearer token rejected: eyJ...
~~~

Các chuỗi đó không giúp người dùng sửa form và có thể làm lộ đường dẫn nội bộ hoặc thông tin nhạy cảm. Log kỹ thuật, nếu cần, nên lưu error code/correlation ID theo chính sách bảo mật, còn UI cần mapping thành thông điệp và hành động dễ hiểu.

### Khi chưa rõ nguyên nhân, đừng đoán

Nếu repository chỉ trả lỗi I/O tổng quát, không nên tuyên bố “ổ cứng đầy” như sự thật. Có thể nêu “Không ghi được dữ liệu trên thiết bị. Thử lại hoặc kiểm tra dung lượng trống”; nếu API phân loại rõ lỗi đầy bộ nhớ, khi ấy thông điệp cụ thể hơn là hợp lý.

## 10. Android Compose: state biểu mẫu và validation

Ví dụ dùng **Jetpack Compose + AndroidX ViewModel + StateFlow**. Hợp đồng học tập:

- Mã thiết bị dạng **EQ- và đúng ba chữ số**.
- Ghi chú tối đa 500 đơn vị UTF-16 theo hàm Kotlin minh họa; sản phẩm thật phải đồng bộ quy tắc đếm với server.
- Người dùng có thể **Lưu trên thiết bị** khi offline.
- Server sync là tác vụ khác; mã dưới chưa triển khai.

### 10.1. State bất biến

~~~kotlin
data class DraftFormUiState(
    val deviceCode: String = "",
    val note: String = "",
    val codeError: FieldError? = null,
    val noteError: FieldError? = null,
    val saveError: SaveError? = null,
    val isSaving: Boolean = false,
    val revision: Long = 0L,
    val savedRevision: Long? = null,
    val submitAttempt: Int = 0
) {
    val hasUnsavedChanges: Boolean
        get() = savedRevision != revision
}
~~~

Giải thích: codeError/noteError là lỗi từng trường; saveError là lỗi ghi local; revision tăng khi input thay đổi; savedRevision chỉ đánh dấu snapshot đã ghi thành công; submitAttempt hỗ trợ event UI khi bấm Lưu sai.

### 10.2. Hàm validation thuần

~~~kotlin
private val DEVICE_CODE_PATTERN = Regex("^EQ-[0-9]{3}$")

fun validateDeviceCode(value: String): FieldError? {
    val trimmed = value.trim()

    return when {
        trimmed.isEmpty() -> FieldError.REQUIRED
        !DEVICE_CODE_PATTERN.matches(trimmed) ->
            FieldError.INVALID_FORMAT
        else -> null
    }
}

fun validateNote(value: String): FieldError? =
    if (value.length > 500) FieldError.TOO_LONG else null
~~~

Kotlin String.length đếm UTF-16 code units. Nếu backend quy định ký tự nhìn thấy, code points hay số byte UTF-8, cần dùng thuật toán và giới hạn đúng hợp đồng. Không dựa vào một bộ đếm không nhất quán để báo “quá 500 ký tự”.

### 10.3. Repository contract

~~~kotlin
data class DraftToSave(
    val deviceCode: String,
    val note: String,
    val revision: Long
)

interface DraftLocalRepository {
    // Chỉ trả về bình thường sau khi đã commit local thành công.
    suspend fun saveLocal(draft: DraftToSave)
}
~~~

Đây chỉ là hợp đồng. Implementation có thể dùng Room/file thích hợp, xử lý lỗi transaction và lưu bền vững. Không âm thầm nuốt exception rồi cho UI hiểu là đã lưu.

## 11. Android Compose: ViewModel xử lý lỗi và submit

~~~kotlin
class DraftFormViewModel(
    private val repository: DraftLocalRepository
) : ViewModel() {

    private val _state = MutableStateFlow(DraftFormUiState())
    val state: StateFlow<DraftFormUiState> =
        _state.asStateFlow()

    fun onCodeChanged(value: String) {
        _state.update { old ->
            old.copy(
                deviceCode = value,
                codeError = if (old.codeError != null) {
                    validateDeviceCode(value)
                } else null,
                saveError = null,
                revision = old.revision + 1
            )
        }
    }

    fun onNoteChanged(value: String) {
        _state.update { old ->
            old.copy(
                note = value,
                noteError = if (old.noteError != null) {
                    validateNote(value)
                } else null,
                saveError = null,
                revision = old.revision + 1
            )
        }
    }

    fun save() {
        val current = _state.value
        if (current.isSaving) return

        val codeIssue = validateDeviceCode(current.deviceCode)
        val noteIssue = validateNote(current.note)

        _state.update { old ->
            old.copy(
                codeError = codeIssue,
                noteError = noteIssue,
                submitAttempt = old.submitAttempt + 1
            )
        }

        if (codeIssue != null || noteIssue != null) return

        val snapshot = DraftToSave(
            deviceCode = current.deviceCode.trim(),
            note = current.note,
            revision = current.revision
        )

        _state.update {
            it.copy(isSaving = true, saveError = null)
        }

        viewModelScope.launch {
            try {
                repository.saveLocal(snapshot)
                _state.update { old ->
                    old.copy(
                        isSaving = false,
                        savedRevision = snapshot.revision
                    )
                }
            } catch (cancelled: CancellationException) {
                _state.update { it.copy(isSaving = false) }
                throw cancelled
            } catch (error: SQLiteFullException) {
                _state.update {
                    it.copy(
                        isSaving = false,
                        saveError = SaveError.NOT_ENOUGH_SPACE
                    )
                }
            } catch (error: Exception) {
                _state.update {
                    it.copy(
                        isSaving = false,
                        saveError = SaveError.UNKNOWN
                    )
                }
            }
        }
    }
}
~~~

**Imports/điều kiện:** AndroidX ViewModel và viewModelScope, kotlinx.coroutines CancellationException/launch, MutableStateFlow/StateFlow/asStateFlow/update và android.database.sqlite.SQLiteFullException. Vì ViewModel nhận repository, cần một factory hoặc DI phù hợp.

**Điểm kỹ thuật:**

1. Validation chạy trước khi ghi; nếu lỗi, repository không được gọi.
2. Input không bị xóa khi validation/storage fail.
3. Nhấn Lưu khi isSaving được bỏ qua, tránh tạo hai request từ cùng handler UI.
4. Lưu thành công chỉ đánh dấu **snapshot.revision**, không đánh dấu mọi thay đổi mới.
5. Lỗi đầy dung lượng chỉ được kết luận khi thực sự nhận được SQLiteFullException. Repository dùng cơ chế storage khác phải mapping lỗi theo hợp đồng của nó.
6. CancellationException được ném lại; không nuốt coroutine cancellation.
7. Mẫu giả định event UI vào ViewModel được xử lý tuần tự ở main thread. Nếu có nhiều nguồn/luồng gọi, cần tuần tự hóa kiểm tra-đặt isSaving.

**Phần chưa có trong ví dụ:** đọc bản nháp từ database khi mở form, đồng bộ mạng, autosave, phân quyền, test concurrency và lưu ID phiếu. Các phần đó thuộc data layer/feature thật, không tự phát sinh từ ViewModel mẫu.

## 12. Android Compose: chuyển lỗi thành thông điệp đọc được

### 12.1. Mapping mã lỗi

~~~kotlin
fun codeErrorMessage(error: FieldError?): String? =
    when (error) {
        FieldError.REQUIRED ->
            "Chưa nhập mã thiết bị. Nhập mã trên nhãn thiết bị."
        FieldError.INVALID_FORMAT ->
            "Mã thiết bị chưa đúng định dạng. Ví dụ EQ-042."
        FieldError.TOO_LONG ->
            "Mã thiết bị quá dài."
        null -> null
    }

fun noteErrorMessage(error: FieldError?): String? =
    when (error) {
        FieldError.TOO_LONG ->
            "Ghi chú vượt giới hạn. Hãy rút ngắn trước khi lưu."
        FieldError.REQUIRED ->
            "Chưa nhập ghi chú."
        FieldError.INVALID_FORMAT ->
            "Ghi chú chưa đúng yêu cầu."
        null -> null
    }

fun saveErrorMessage(error: SaveError?): String? =
    when (error) {
        SaveError.NOT_ENOUGH_SPACE ->
            "Không lưu được: thiết bị thiếu dung lượng. " +
                "Giải phóng dung lượng rồi thử lại."
        SaveError.STORAGE_UNAVAILABLE ->
            "Chưa truy cập được vùng lưu. Thử lại; " +
                "nội dung đang nhập vẫn còn."
        SaveError.UNKNOWN ->
            "Chưa lưu được trên thiết bị. Thử lại hoặc " +
                "liên hệ hỗ trợ nếu lỗi tiếp diễn."
        null -> null
    }
~~~

Trong ứng dụng thật, chuyển các chuỗi sang strings.xml để bản địa hóa, và dùng resource phù hợp cho các biến số/đơn vị. Không copy chuỗi tự do từ backend lên UI, cũng không hiển thị stack trace.

### 12.2. Presentational Composable

~~~kotlin
@Composable
fun DraftFormScreen(
    state: DraftFormUiState,
    onCodeChange: (String) -> Unit,
    onNoteChange: (String) -> Unit,
    onSave: () -> Unit
) {
    val codeIssue = codeErrorMessage(state.codeError)
    val noteIssue = noteErrorMessage(state.noteError)
    val storageIssue = saveErrorMessage(state.saveError)

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            "Phiếu bảo trì",
            style = MaterialTheme.typography.headlineSmall
        )

        if (codeIssue != null || noteIssue != null) {
            Text(
                "Chưa lưu được. Kiểm tra các mục " +
                    "được đánh dấu bên dưới."
            )
        }

        OutlinedTextField(
            value = state.deviceCode,
            onValueChange = onCodeChange,
            label = { Text("Mã thiết bị") },
            isError = codeIssue != null,
            supportingText = {
                Text(codeIssue ?: "Nhập dạng EQ-042.")
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.note,
            onValueChange = onNoteChange,
            label = { Text("Ghi chú") },
            isError = noteIssue != null,
            supportingText = {
                Text(noteIssue ?: "Tối đa 500 ký tự.")
            },
            minLines = 3,
            modifier = Modifier.fillMaxWidth()
        )

        if (storageIssue != null) {
            Text(storageIssue)
        }

        val statusText = when {
            state.isSaving -> "Đang lưu trên thiết bị..."
            storageIssue != null -> "Bản nháp chưa lưu được."
            state.savedRevision == state.revision ->
                "Đã lưu trên thiết bị — chờ đồng bộ"
            else -> "Có thay đổi chưa lưu"
        }

        Text(statusText)

        Button(
            onClick = onSave,
            enabled = !state.isSaving,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Lưu trên thiết bị")
        }
    }
}
~~~

**Điều kiện:** Compose Foundation layout/scroll, Material 3, runtime và Modifier/dp đã được import. Đây là UI component có thể preview/test bằng state giả; không bao gồm Activity/Room implementation.

**Cần hoàn thiện trong sản phẩm:** màu lỗi tương phản phù hợp, semantics.error, summary có liên kết đến field, focus/scroll khi submit, keyboard inset, logic visibility theo touched/blurred và xử lý trạng thái lỗi khi người dùng sửa trong lúc save.

### 12.3. Nối UI với ViewModel theo lifecycle

~~~kotlin
@Composable
fun DraftFormRoute(viewModel: DraftFormViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    DraftFormScreen(
        state = state,
        onCodeChange = viewModel::onCodeChanged,
        onNoteChange = viewModel::onNoteChanged,
        onSave = viewModel::save
    )
}
~~~

Cần lifecycle-runtime-compose và import collectAsStateWithLifecycle cùng Compose getValue. ViewModel phải được tạo qua factory/DI thích hợp, không tạo mới ở mỗi lần recomposition. Repo chỉ nhận event từ ViewModel, không từ TextField đang render.
## 13. Đưa người dùng tới trường lỗi đầu tiên

Một form dài có thể có trường lỗi nằm ngoài vùng nhìn thấy. Sau khi người dùng bấm Lưu, cần:

1. Hiển thị lỗi cạnh **từng trường**.
2. Có summary nếu nhiều trường sai.
3. Xác định trường lỗi đầu tiên theo thứ tự đọc.
4. Cuộn trường đó vào vùng hiển thị nếu cần.
5. Chuyển input focus có chủ đích.
6. Đảm bảo trình đọc màn hình có thể nhận biết tên trường, lỗi và cách sửa.

### Jetpack Compose: FocusRequester

Mở rộng DraftFormScreen ở phần 12 bằng ý tưởng:

~~~kotlin
val codeFocus = remember { FocusRequester() }
val noteFocus = remember { FocusRequester() }

// Gắn vào đúng hai TextField:
// modifier = Modifier.fillMaxWidth().focusRequester(codeFocus)
// modifier = Modifier.fillMaxWidth().focusRequester(noteFocus)

LaunchedEffect(state.submitAttempt) {
    if (state.submitAttempt > 0) {
        when {
            state.codeError != null -> codeFocus.requestFocus()
            state.noteError != null -> noteFocus.requestFocus()
        }
    }
}
~~~

**Điều kiện:** hai FocusRequester được gắn vào đúng trường trong composition, đã import FocusRequester, focusRequester, remember, LaunchedEffect. Đoạn trên là **mảnh code tích hợp**, không phải composable hoàn chỉnh.

Dùng submitAttempt làm key giúp tránh việc **mỗi ký tự** lại giành focus. Nếu biểu mẫu nằm trong ScrollView phức tạp, có thể cần BringIntoViewRequester hoặc điều khiển vị trí cuộn thích hợp.

**Input focus khác accessibility focus.** FocusRequester đưa con trỏ vào trường; TalkBack/VoiceOver có cách quản lý focus và thông báo riêng. Phải kiểm tra thực tế thay vì tin rằng keyboard focus luôn đủ để truyền đạt thông điệp lỗi.

## 14. Trợ năng: lỗi phải đọc được, không chỉ đổi viền sang đỏ

Viền đỏ là tín hiệu hỗ trợ người nhìn, không thể là cách duy nhất báo lỗi.

### Android Compose semantics

Compose cho phép mô tả lỗi bằng semantics:

~~~kotlin
val message = codeErrorMessage(state.codeError)

val errorModifier =
    if (message == null) {
        Modifier
    } else {
        Modifier.semantics {
            error(message)
        }
    }

OutlinedTextField(
    value = state.deviceCode,
    onValueChange = onCodeChange,
    label = { Text("Mã thiết bị") },
    isError = message != null,
    supportingText = {
        Text(message ?: "Nhập theo dạng EQ-042.")
    },
    modifier = Modifier
        .fillMaxWidth()
        .then(errorModifier)
)
~~~

Đoạn này **thay thế trường TextField tương ứng** trong DraftFormScreen, không phải render thêm field mới. Cần import semantics/error và các API Compose tương ứng.

Material components đã có một số semantics mặc định. Hãy xem cây semantics và **thử TalkBack**, tránh thêm thông tin gây đọc trùng hoặc che mất label. Một trường hợp lệ cần có tên rõ; khi lỗi cần có **nội dung lỗi và hành động khắc phục**.

### SwiftUI và VoiceOver

Trong SwiftUI, đặt error Text gần field và cung cấp accessibility hint/label phù hợp. Không đọc một thông báo lỗi qua VoiceOver **mỗi lần người dùng gõ ký tự**: nó có thể chen ngang phát âm đầu vào và gây khó chịu.

### Kiểm tra chung

| Tình huống | Điều phải quan sát |
|---|---|
| Bật TalkBack/VoiceOver | Đọc được nhãn trường và thông điệp lỗi |
| Tăng cỡ chữ cực lớn | Text lỗi không bị cắt |
| Tắt phân biệt màu sắc | Vẫn thấy text/icon báo lỗi |
| Nhấn Lưu ở cuối form | Có đường tới trường sai đầu tiên |
| Sửa lỗi thành công | Không còn semantics lỗi cũ |
| Dùng bàn phím ngoài | Có thể focus, sửa và submit |
| Bật bàn phím ảo | Lỗi/nút Lưu còn trong vùng có thể cuộn tới |
| Có hai lỗi | Summary không làm lặp nội dung khó chịu |

## 15. Android Views: TextInputLayout.error

Với Android Views truyền thống, Material TextInputLayout hỗ trợ helper/error text gắn với TextInputEditText.

### XML trường nhập

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<com.google.android.material.textfield.TextInputLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/codeContainer"
    android:layout_width="match_parent"
    android:layout_height="wrap_content"
    android:hint="Mã thiết bị">

    <com.google.android.material.textfield.TextInputEditText
        android:id="@+id/codeInput"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:inputType="textCapCharacters"
        android:singleLine="true" />

</com.google.android.material.textfield.TextInputLayout>
~~~

Cần project có Material Components for Android Views và theme phù hợp. Đây là một đoạn con của layout, chưa phải Activity/Fragment hoàn chỉnh.

### Kotlin gán lỗi

~~~kotlin
val container = findViewById<TextInputLayout>(
    R.id.codeContainer
)
val input = findViewById<TextInputEditText>(
    R.id.codeInput
)

saveButton.setOnClickListener {
    val code = input.text?.toString().orEmpty()

    val error = validateDeviceCode(code)
    container.error = when (error) {
        FieldError.REQUIRED ->
            "Chưa nhập mã thiết bị."
        FieldError.INVALID_FORMAT ->
            "Nhập theo dạng EQ-042."
        else -> null
    }

    if (error != null) {
        input.requestFocus()
    } else {
        onValidCodeSubmitted(code.trim())
    }
}
~~~

**Điều kiện:** saveButton/onValidCodeSubmitted được màn hình cung cấp; có import TextInputLayout/TextInputEditText và hàm validation. Đây là minh họa validation **một trường**; trong form thật cần kiểm tra các trường khác trước khi ghi local.

Có thể dùng TextWatcher hoặc doAfterTextChanged để cập nhật lỗi đã hiện khi người dùng sửa, nhưng không đăng ký nhiều watcher mỗi lần onResume. Hãy dùng policy hiển thị lỗi theo touched/blurred/submitted như phần 5.

**TextInputLayout.error chỉ là trạng thái của View.** Khi View được tạo lại, phải lấy validation state từ owner phù hợp hoặc kiểm tra lại input. Dữ liệu nghiệp vụ vẫn thuộc repository.

## 16. SwiftUI: lỗi inline, input focus và submit

SwiftUI có thể dùng @State để giữ raw input, @FocusState để chuyển input focus và một Text bên dưới mỗi field để diễn đạt nguyên nhân.

~~~swift
import SwiftUI

struct MaintenanceFormView: View {
    enum Field: Hashable {
        case code
        case note
    }

    @State private var deviceCode = ""
    @State private var note = ""
    @State private var codeError: String?
    @State private var noteError: String?
    @State private var status = "Chưa kiểm tra biểu mẫu"

    @FocusState private var focusedField: Field?

    var body: some View {
        Form {
            Section("Phiếu bảo trì") {
                TextField("Mã thiết bị", text: $deviceCode)
                    .textInputAutocapitalization(.characters)
                    .focused($focusedField, equals: .code)
                    .accessibilityHint(
                        codeError ?? "Nhập theo dạng EQ-042"
                    )

                if let codeError {
                    Text("Lỗi mã thiết bị: \(codeError)")
                        .foregroundStyle(.red)
                }

                TextField(
                    "Ghi chú",
                    text: $note,
                    axis: .vertical
                )
                .lineLimit(3...6)
                .focused($focusedField, equals: .note)

                if let noteError {
                    Text("Lỗi ghi chú: \(noteError)")
                        .foregroundStyle(.red)
                }
            }

            Section {
                Button("Kiểm tra và lưu") {
                    validate()
                }

                Text(status)
            }
        }
    }

    private func validate() {
        let code = deviceCode.trimmingCharacters(
            in: .whitespacesAndNewlines
        )

        if code.isEmpty {
            codeError = "Chưa nhập mã thiết bị."
        } else if code.range(
            of: "^EQ-[0-9]{3}$",
            options: .regularExpression
        ) == nil {
            codeError = "Nhập EQ- và ba chữ số, ví dụ EQ-042."
        } else {
            codeError = nil
        }

        noteError = note.count > 500
            ? "Ghi chú quá dài. Tối đa 500 ký tự."
            : nil

        if codeError != nil {
            status = "Chưa thể lưu. Sửa mã thiết bị."
            focusedField = .code
        } else if noteError != nil {
            status = "Chưa thể lưu. Rút ngắn ghi chú."
            focusedField = .note
        } else {
            status = "Biểu mẫu hợp lệ; chưa ghi vào thiết bị."
            // Sau validation cần gọi repository.
            // Chỉ báo Đã lưu khi local commit thành công.
        }
    }
}
~~~

**Điều kiện:** dùng SwiftUI với phiên bản iOS hỗ trợ @FocusState và TextField axis (ví dụ iOS 16+). Đây là demo **validation**, không triển khai file/database, nên cố ý không báo “Đã lưu” khi chỉ mới kiểm tra thành công.

**Lưu ý quan trọng:**

- Swift String.count đếm extended grapheme clusters; ví dụ Kotlin trước dùng String.length UTF-16. Quy tắc giới hạn ghi chú phải thống nhất với server và nội dung lỗi.
- Input focus do @FocusState điều khiển không thay hoàn toàn VoiceOver accessibility focus.
- Chữ đỏ chỉ là tín hiệu bổ sung; dòng lỗi có nhãn field rõ ràng.
- Dùng @State chỉ giữ state theo vòng đời View, không bảo đảm form tồn tại qua mọi process termination.
- Trên iPhone nhỏ hoặc Dynamic Type lớn, phải kiểm tra Form scroll và việc nút hành động không bị bàn phím che.
- Sản phẩm thật cần model/repository và mapping lỗi thay vì lưu mã domain error như String tự do ở mọi View.

## 17. Lỗi xác thực bất đồng bộ đến muộn

Một lỗi phổ biến: user đổi input nhưng response của lần kiểm tra cũ đến sau.

~~~text
T0: User nhập EQ-042
T1: Request A kiểm tra EQ-042 được gửi
T2: User đổi input thành EQ-043
T3: Request B kiểm tra EQ-043 được gửi
T4: Response B báo EQ-043 hợp lệ
T5: Response A báo EQ-042 đã tồn tại
~~~

Nếu tại T5 app gắn “Mã đã tồn tại” lên trường đang hiển thị **EQ-043**, thông điệp là **sai**, dù response A đúng với giá trị cũ.

### Cách xử lý

1. Debounce yêu cầu khi người dùng gõ liên tục nếu phù hợp.
2. Hủy request cũ khi input đổi nếu API cho phép.
3. Gắn request với **input value và version/revision**.
4. Trước khi áp dụng response, so lại version và value hiện tại.
5. Không tự coi **server chưa kiểm tra được** là **đã hợp lệ**.
6. Backend vẫn phải xác thực lúc commit; kết quả check trước không bảo đảm ràng buộc vẫn đúng.

Pseudocode:

~~~text
currentValue=EQ-042
currentRevision=7
request(value=EQ-042, revision=7)

currentValue=EQ-043
currentRevision=8
request(value=EQ-043, revision=8)

response(revision=7):
    ignore because revision != currentRevision

response(revision=8, value=EQ-043):
    apply only if value == currentValue
~~~

Với coroutine Flow có thể cân nhắc debounce và mapLatest/collectLatest theo hợp đồng nghiệp vụ, nhưng vẫn cần xác thực revision trước khi ghi state nếu kết quả đã bị chuyển sang nguồn bất đồng bộ khác.

## 18. Lỗi server: ánh xạ sang hành động khắc phục đúng

Dịch vụ nên cung cấp **domain error code ổn định** và thông tin field cần thiết khi phù hợp; client tránh phân tích chuỗi text tự do từ API.

| Trường hợp | HTTP thường gặp tùy hợp đồng | Trình bày UI |
|---|---|---|
| Field không đạt quy tắc | 400 hoặc 422 | Inline đúng trường, cách sửa |
| Phiên đăng nhập hết hạn | 401 | Đăng nhập lại, giữ bản nháp theo policy |
| Thiếu quyền nghiệp vụ | 403 | Không có quyền sửa; hướng liên hệ/request quyền |
| Phiếu có phiên bản mới | 409 nếu API dùng cho conflict | Xem phiên bản mới/giữ bản nháp nếu tính năng hỗ trợ |
| Tệp vượt kích thước | 413 | Nêu giới hạn thật và cách chọn/nén tệp |
| Quá nhiều request | 429 | Chờ theo Retry-After nếu đáng tin cậy |
| Lỗi dịch vụ | 5xx | Không đổ lỗi input, cho retry phù hợp |

**Không suy diễn mỗi mã HTTP có duy nhất một nguyên nhân.** Chẳng hạn 409 có thể có nhiều nghĩa. Mapping domain code phải theo hợp đồng backend của ứng dụng.

### Ví dụ conflict

~~~text
Service error code: TICKET_VERSION_CONFLICT
Ticket ID: 42

UI:
"Phiếu này đã có phiên bản mới.
 Xem bản cập nhật trước khi lưu lại."

[Xem phiên bản mới]   [Giữ bản nháp local]
~~~

Chỉ hiện **Giữ bản nháp local** nếu repository có cách lưu mà không ghi đè server. Đừng đưa nút giả không có hành động thật.

### An toàn thông tin

Không phát lộ tên người sửa, số điện thoại hoặc dữ liệu của phiếu khác trong thông báo lỗi trùng mã nếu người dùng không có quyền xem. UX cụ thể phải đi cùng quy tắc phân quyền.

## 19. Timeout không chứng minh request chắc chắn thất bại

Khi đồng bộ phiếu qua mạng, client có thể timeout sau khi server đã xử lý thành công nhưng response bị mất.

Thông báo **“Chắc chắn chưa gửi phiếu”** có thể sai. Nếu cho gửi lại một request tạo phiếu không có idempotency, backend có thể tạo phiếu trùng.

Giải pháp cần cân nhắc:

- Dùng operation ID/idempotency key ổn định cho retry.
- Lưu pending operation ở local database.
- Đối soát trạng thái từ server khi chưa rõ kết quả.
- Không gửi trùng khi một worker/request khác đang thực hiện cùng operation.
- Chỉ đánh dấu “Đã đồng bộ” sau xác nhận đáng tin cậy.

Thông điệp phù hợp:

> **Chưa xác nhận được kết quả đồng bộ.** Bản nháp đã lưu trên thiết bị vẫn còn; bạn có thể kiểm tra trạng thái hoặc thử đồng bộ lại khi kết nối ổn định.

Chỉ khẳng định bản nháp local còn khi nó **đã được repository commit thành công**.

## 20. Lỗi quyền camera, ảnh và file đính kèm

Lỗi permission cũng cần phân loại:

| Nguyên nhân được xác định | Hướng khắc phục |
|---|---|
| Không có quyền camera | Cấp quyền khi hệ thống hỏi hoặc tiếp tục không chụp |
| Quyền camera bị từ chối và không thể hỏi lại theo luồng hệ thống | Hướng đến Cài đặt ứng dụng nếu phù hợp |
| URI ảnh không còn đọc được | Chọn lại ảnh |
| File hỏng/không decode được | Chọn tệp khác |
| Dung lượng file vượt giới hạn xác nhận | Chọn/nén ảnh nhỏ hơn theo ngưỡng thật |

Android Photo Picker hoặc iOS PhotosPicker cho phép chọn ảnh theo cơ chế hệ thống phù hợp; **không mặc định phải xin quyền đọc toàn thư viện** chỉ để chọn một ảnh. Quyền truy cập camera khác quyền truy cập một URI ảnh đã chọn.

Nếu ảnh không bắt buộc, nên cung cấp lựa chọn **Tiếp tục mà không có ảnh**. Đừng buộc người dùng cấp quyền quá rộng hoặc đóng form chỉ vì permission sheet bị từ chối.

## 21. Cách viết: trung tính, ngắn, chính xác

Tránh ngôn ngữ đổ lỗi:

| Tránh | Thay bằng |
|---|---|
| Bạn nhập sai | Mã thiết bị chưa đúng định dạng |
| Bạn làm hệ thống không lưu được | Chưa lưu được trên thiết bị |
| Bạn không đủ khả năng truy cập | Tài khoản hiện không có quyền sửa phiếu |
| Sai! | Nhập ba chữ số sau EQ-, ví dụ EQ-042 |
| Thử lại chắc chắn thành công | Thử lại; nếu lỗi tiếp diễn, liên hệ hỗ trợ |

Một lỗi tốt không buộc người dùng hiểu HTTP, SQL hay exception. Nhưng cũng không nên hứa kết quả chắc chắn khi app chưa biết server/thiết bị có phục hồi hay không.

Chỉ hiện ID hỗ trợ/correlation ID nếu nó hữu ích cho support theo quy trình thật, và không làm lộ bí mật kỹ thuật.

## 22. Layout và vòng đời: không được làm mất thông điệp hoặc dữ liệu

### Bàn phím và chữ lớn

- Lỗi inline có thể xuống dòng; tránh chiều cao fixed quá thấp.
- Nút Lưu không bị che hoàn toàn bởi bàn phím.
- Form có scroll tới trường lỗi ngay cả khi IME đang mở.
- Nhãn field không chỉ là placeholder biến mất lúc nhập.
- Ở font scale/Dynamic Type lớn, thông điệp vẫn có thể đọc hết.
- Không dùng màu đỏ làm tín hiệu duy nhất.
- Trên màn hình rộng và hai pane, lỗi nằm trong pane của field đang sửa.

### Activity/scene recreation

Android Activity có thể bị tạo lại khi thay đổi cấu hình, process có thể bị hệ thống kết thúc; iOS scene/view có vòng đời riêng. ViewModel và @State **không** thay database.

- Khôi phục input nhỏ và vị trí form theo saved state phù hợp khi được hệ thống hỗ trợ.
- Revalidate dữ liệu hiện tại khi cần.
- Không tự phát lại snackbar/dialog như một event mới vô hạn.
- Lỗi bất đồng bộ gắn với giá trị cũ phải được invalidate khi state đổi.
- Phiếu đã cam kết lưu phải đọc được từ kho bền vững.
- Phiếu chưa được commit **không** được báo là đã lưu.

## 23. Retry phải an toàn và có trạng thái rõ

Một nút **Thử lại** cần:

1. Có loading hoặc phản hồi tức thì rằng request đang được xử lý.
2. Không tạo nhiều giao dịch do double click.
3. Ngừng/hủy request theo lifecycle và yêu cầu nghiệp vụ phù hợp.
4. Nếu là lỗi field, yêu cầu sửa input thay vì gửi cùng dữ liệu sai mãi.
5. Nếu là lỗi rate limit, tuân thủ thời gian chờ đáng tin cậy.
6. Nếu timeout không rõ kết quả, retry với idempotency/đối soát.
7. Nếu permission bị từ chối, không spam system prompt.
8. Nếu local storage không ghi được, giữ dữ liệu trên màn hình và có hướng khắc phục.

Tác vụ nền không nên được triển khai bằng cách giữ một Activity/SwiftUI View chạy vô hạn. Android và iOS có các API/background policies riêng, và các thông điệp lỗi từ worker có thể cần được lưu vào trạng thái queue để UI đọc khi foreground.

## 24. Ma trận kiểm thử thông báo lỗi

Không chỉ kiểm tra viền đỏ; cần kiểm tra **lý do**, **khả năng sửa**, **tính trung thực** và **trợ năng**.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| FE-01 | Form mới, chưa tương tác | Không báo đỏ quá sớm; helper text rõ |
| FE-02 | Code rỗng, bấm Lưu | Required gần Code, không gọi repository |
| FE-03 | Code EQ-4, bấm Lưu | Lỗi format và ví dụ EQ-042 |
| FE-04 | Sửa code thành EQ-042 | Không giữ lỗi format cũ |
| FE-05 | Ghi chú dài vượt limit | Báo đúng field, nêu hướng rút ngắn |
| FE-06 | Có hai field lỗi | Summary đủ lỗi + inline đúng nơi |
| FE-07 | Lỗi ngoài viewport | Focus/scroll đến được |
| FE-08 | Local storage đầy có bằng chứng | Báo lỗi lưu, không đánh dấu code sai |
| FE-09 | I/O lỗi không rõ nguyên nhân | Không bịa nguyên nhân thiếu dung lượng |
| FE-10 | Local commit thành công | Đã lưu trên thiết bị — chờ đồng bộ |
| FE-11 | Mất mạng sau local commit | Không chuyển thành đã đồng bộ |
| FE-12 | Sync timeout | Trạng thái chưa xác nhận, retry an toàn |
| FE-13 | Server conflict | Thông điệp/luồng xem bản mới đúng |
| FE-14 | Auth hết hạn | Đăng nhập lại theo luồng thích hợp |
| FE-15 | Không có quyền sửa | Không retry vô hạn, nêu cần quyền |
| FE-16 | 429/Retry-After | Thông báo thời gian chờ nếu tin cậy |
| FE-17 | Response validation A sau B | Không gắn lỗi A cho input B |
| FE-18 | Double click Lưu khi đang ghi | Không tạo hai request ngoài ý muốn |
| FE-19 | User sửa revision mới khi save cũ đang chạy | Không báo revision mới đã lưu |
| FE-20 | Rotation/resize | Input, lỗi và selection vẫn hợp lý |
| FE-21 | Process death sau local commit | Tải lại bản nháp từ storage |
| FE-22 | Keyboard che nửa màn hình | Field lỗi và nút action tiếp cận được |
| FE-23 | Font scale/Dynamic Type lớn | Không cắt error text |
| FE-24 | TalkBack/VoiceOver | Lỗi đọc được theo tên field |
| FE-25 | Không phân biệt màu | Lỗi vẫn hiểu qua text |
| FE-26 | Quyền ảnh bị từ chối | Có lựa chọn thao tác phù hợp |
| FE-27 | Dùng bàn phím ngoài | Focus và submit dễ thao tác |
| FE-28 | Dịch ngôn ngữ/RTL | Lỗi và layout đúng, không lộ technical error |

**Không đánh dấu PASS cho ca chưa thực hiện.** Cần ghi phiên bản app, OS, môi trường, input giả, kết quả và ảnh/log đã loại dữ liệu nhạy cảm.

### Unit test validation

~~~kotlin
@Test
fun invalidDeviceCodeHasFormatError() {
    assertEquals(
        FieldError.INVALID_FORMAT,
        validateDeviceCode("EQ-4")
    )
}

@Test
fun correctDeviceCodeHasNoError() {
    assertNull(validateDeviceCode("EQ-042"))
}

@Test
fun blankCodeIsRequired() {
    assertEquals(
        FieldError.REQUIRED,
        validateDeviceCode("  ")
    )
}
~~~

Cần framework unit test và import assertion tương ứng. Đây là test logic, chưa chứng minh UI/TalkBack đọc được message.

### Fake repository test

Fake repository nên có khả năng cho saveLocal:

- Thành công để test savedRevision.
- Ném lỗi đầy dung lượng hoặc lỗi không phân loại.
- Tạm dừng bằng cơ chế coroutine test để thử double click.
- Trả về muộn sau khi người dùng sửa revision mới.

Dùng coroutine TestDispatcher/runTest và kiểm soát Dispatchers.Main khi cần. Tránh Thread.sleep và giả định timing không ổn định.

## 25. Bài tập thực hành: sửa phiếu khi mạng yếu

**Bối cảnh:** một ứng dụng bảo trì Android/iOS có form Mã thiết bị, Ghi chú, ảnh tùy chọn, nút **Lưu trên thiết bị** và hàng đợi sync. Mã hợp lệ theo quy tắc **EQ-xxx** với xxx là ba chữ số; ghi chú giới hạn 500 theo hợp đồng ứng dụng. Dữ liệu chỉ được báo synced khi server xác nhận.

Một chuỗi tình huống duy nhất:

| Mốc | Sự kiện |
|---|---|
| T0 | Nhân viên nhập **EQ-4**, ghi chú **Cần thay bộ lọc** rồi bấm Lưu |
| T1 | Sửa mã thành **EQ-042** và bấm Lưu |
| T2 | Repository báo **không đủ dung lượng**, local commit chưa thành công |
| T3 | Người dùng giải phóng dung lượng, bấm Thử lưu lại |
| T4 | Repository xác nhận commit local thành công, phiếu pending sync |
| T5 | Worker gửi phiếu nhưng request timeout, chưa rõ server đã ghi hay chưa |
| T6 | Đối soát/retry an toàn nhận xác nhận từ server |

### Yêu cầu

1. Viết thông điệp inline cho T0 có tên field, nguyên nhân và ví dụ sửa.
2. Tại sao không nên hiện lỗi đỏ ngay khi user mới gõ chữ E?
3. Ở T2, chọn field-level hay form-level? Vì sao không gắn lỗi vào Mã thiết bị?
4. Ở T2, có được nói “Đã lưu trên thiết bị” chưa? Vì sao?
5. Tại T3, nút Thử lại cần state loading/disabled gì để chống gửi trùng?
6. Ở T4, viết status local save và server sync cho chính xác.
7. Ở T5, giải thích vì sao timeout chưa chứng minh server thất bại; đề xuất idempotency key.
8. Ở T6, khi nào chuyển state sang Đã đồng bộ?
9. Thiết kế FormUiState, mã lỗi và revision để response kiểm tra cũ không thắng giá trị mới.
10. Mô tả cách xử lý keyboard focus, screen-reader focus và cuộn đến lỗi.
11. Chuyển ví dụ sang SwiftUI @State/@FocusState hoặc observable model với thông điệp gần field.
12. Thiết kế ít nhất tám ca test, bắt buộc có required/format, lỗi local, stale validation, double submit, timeout và TalkBack/VoiceOver.

### Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự hoàn thành</summary>

**1.** “Mã thiết bị chưa đúng định dạng. Nhập EQ- và ba chữ số, ví dụ EQ-042.” đặt ngay dưới field.

**2.** Người dùng chưa nhập xong; có thể đợi blur/submit và cập nhật lỗi sau khi đã từng submit.

**3.** Lỗi ghi local thuộc tác vụ lưu toàn form; không phải lỗi định dạng mã. Báo “Không lưu được do thiết bị thiếu dung lượng. Giải phóng dung lượng rồi thử lại.”

**4.** Chưa. Dữ liệu ở UI vẫn có thể tồn tại tạm thời, nhưng chưa có local commit. Không hứa tồn tại qua process death nếu chưa có cơ chế autosave.

**5.** Khi isSaving = true, khóa hoặc tuần tự hóa thao tác tương đương, hiện “Đang lưu…”.

**6.** “Đã lưu trên thiết bị — chờ đồng bộ”.

**7.** Server có thể đã commit nhưng response không về. Retry dùng operation ID/idempotency hoặc đối soát.

**8.** Sau xác nhận đáng tin cậy từ server và cập nhật domain state tương ứng.

**9.** State có code/note, codeError/noteError/saveError, isSaving, revision, savedRevision, submitAttempt. Response chỉ áp dụng khi input/value version còn khớp.

**10.** Focus/scroll tới field lỗi theo tác vụ; accessibility focus và thông báo TalkBack/VoiceOver cần test thực, không chỉ requestFocus nhập liệu.

**11.** @State giữ raw input, @FocusState chọn field; Text lỗi gần field; repository giữ dữ liệu bền vững khi đã commit.

**12.** Có thể dựa FE-02/03/04/08/10/12/17/18/24. Chỉ PASS khi đã chạy thật.

</details>

## 26. Checklist nghiệm thu biểu mẫu

- [ ] Lỗi cho biết **vấn đề, phạm vi và hành động khắc phục cụ thể**.
- [ ] Không đoán nguyên nhân kỹ thuật khi chưa đủ bằng chứng.
- [ ] Required/format/length xuất hiện sát field; lỗi form có chỗ hiển thị riêng.
- [ ] Summary dẫn được tới lỗi đầu tiên khi form có nhiều field.
- [ ] Thời điểm validate phù hợp, không báo đỏ mỗi ký tự đầu.
- [ ] Khi người dùng sửa, lỗi cũ được cập nhật/invalidate đúng.
- [ ] Validation async có version/value guard, chống stale response.
- [ ] Không hiện exception raw, token, đường dẫn nội bộ hoặc thông tin người khác.
- [ ] Thông báo/lỗi có mã domain và tài nguyên bản địa hóa.
- [ ] Giữ input khi validation hoặc save lỗi; không reset form vô cớ.
- [ ] Báo local saved chỉ sau repository commit.
- [ ] Báo synced chỉ sau backend acknowledgment.
- [ ] Retry có loading/disable/idempotency hoặc đối soát theo ngữ cảnh.
- [ ] Quyền camera/ảnh được xin đúng API và scope cần thiết.
- [ ] TalkBack/VoiceOver đọc được tên field, lỗi và hướng sửa.
- [ ] Trường lỗi có thể focus/cuộn tới, không cướp focus liên tục.
- [ ] Keyboard/IME, font scale và Dynamic Type không cắt lỗi quan trọng.
- [ ] State/lỗi phục hồi đúng theo lifecycle, dữ liệu bền vững ở repository.
- [ ] Có unit test validation, UI test lỗi và fake repo test cho ghi thất bại.
- [ ] Báo cáo QA phân biệt PASS, FAIL, BLOCKED và NOT RUN.

## 27. Tài liệu để đối chiếu khi triển khai

- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state, remember và component.
- [Android Developers — User input in Compose](https://developer.android.com/develop/ui/compose/text/user-input): nhập văn bản và TextField.
- [Android Developers — Compose accessibility](https://developer.android.com/develop/ui/compose/accessibility): semantics/focus và TalkBack.
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): effect, lifecycle và side effects.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, state và event.
- [Material Components Android — Text field](https://github.com/material-components/material-components-android/blob/master/docs/components/TextField.md): TextInputLayout error/helper text.
- [Apple Developer — TextField](https://developer.apple.com/documentation/swiftui/textfield): SwiftUI text input.
- [Apple Developer — FocusState](https://developer.apple.com/documentation/swiftui/focusstate): điều khiển input focus.
- [Apple Developer — SwiftUI accessibility](https://developer.apple.com/documentation/swiftui/accessibility): hỗ trợ VoiceOver và semantic labels.
- [Apple Human Interface Guidelines — Writing](https://developer.apple.com/design/human-interface-guidelines/writing): viết ngôn từ UI rõ ràng và dễ hiểu.

## 28. Kết luận

Một lỗi biểu mẫu tốt không chỉ thông báo rằng “đã sai”. Nó giúp người dùng nhận ra **thao tác nào chưa hoàn thành, trường nào cần sửa, nguyên nhân nào có thể xác minh và bước tiếp theo nào khả thi**. Trên Android và iOS, hãy đặt lỗi trường ngay cạnh input, dùng summary khi form dài, quản lý focus và trợ năng, giữ nội dung đã nhập, chống kết quả bất đồng bộ đến muộn và không nhầm **lưu local thành công** với **server đã đồng bộ**.

Chất lượng thông báo lỗi được đánh giá bằng việc người dùng có thể **khắc phục đúng vấn đề và tiếp tục công việc an toàn**, không phải số dòng exception hay số viền đỏ mà ứng dụng hiển thị.

