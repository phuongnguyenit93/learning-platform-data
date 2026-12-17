# Quản lý focus, chuyển trường và cuộn khi bàn phím xuất hiện

## Mục tiêu và bối cảnh

Người dùng đang tạo một phiếu kiểm kê trên điện thoại: nhập **mã hàng**, chuyển sang **số lượng**, viết **ghi chú**, sau đó nhấn **Lưu**. Khi bàn phím ảo mở, vùng nhìn thấy bị thu hẹp. Nếu giao diện xử lý không đúng, con trỏ có thể nhảy về trường đầu, nút Lưu bị che, nút **Next** trên bàn phím không chuyển được trường, lỗi validation nằm ngoài vùng cuộn hoặc bản nháp mất khi xoay thiết bị.

Trên máy tính bảng và iPad, tình huống còn phức tạp hơn: người dùng có thể mở hai ứng dụng song song, kéo thay đổi kích thước cửa sổ, dùng bàn phím phần cứng, bàn phím nổi hoặc máy quét mã hoạt động như bàn phím. **Không thể xây luồng nhập liệu chỉ dựa vào giả định “bàn phím luôn chiếm nửa dưới màn hình”.**

Bài thuộc chương **Biểu mẫu và nhập liệu** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Trọng tâm ở đây là **quản lý focus, thứ tự nhập và khả năng tiếp cận trường đang chỉnh sửa khi bàn phím xuất hiện** trong Jetpack Compose/Android Views và SwiftUI/UIKit.

Sau bài học, bạn có thể:

- Giải thích **focus**, **first responder**, **IME**, **keyboard action**, **scroll viewport** và tác động của keyboard insets.
- Thiết kế thứ tự chuyển trường bằng **Next**, **Done**, **Return**, nút hữu hình, phím Tab và phương thức trợ năng.
- Sử dụng `FocusRequester`, `LocalFocusManager`, `KeyboardOptions`, `KeyboardActions` và `BringIntoViewRequester` trong Jetpack Compose.
- Tổ chức Android View hierarchy với `ScrollView`, `EditText`, `WindowInsetsCompat` và listener hành động nhập.
- Sử dụng `@FocusState`, `.focused`, `.submitLabel`, `.onSubmit`, `ScrollViewReader` và keyboard toolbar trong SwiftUI.
- Sử dụng `UITextFieldDelegate`, `UIScrollView`, `contentLayoutGuide`, `frameLayoutGuide` và `UIKeyboardLayoutGuide` trong UIKit.
- Tránh mất dữ liệu, chuyển focus ngoài ý muốn, inset bị cộng hai lần, vòng lặp scroll và tác vụ async cũ.
- Kiểm thử với bàn phím ảo/phần cứng, font lớn, screen reader, ngôn ngữ dài, xoay máy, split-screen và lưu phiếu khi offline.

## 1. Focus là trạng thái tương tác, không phải nội dung biểu mẫu

**Focus** chỉ ra thành phần đang là mục tiêu của thao tác nhập. Khi một trường văn bản được focus, hệ thống có thể hiện con trỏ, mở bàn phím mềm, điều khiển selection/caret và chuyển sự kiện gõ phím tới trường đó.

| Thuật ngữ | Ý nghĩa | Ví dụ |
|---|---|---|
| **Input focus** | Control đang nhận thao tác gõ hoặc chỉnh sửa | Ô “Mã hàng” đang có con trỏ |
| **First responder (UIKit)** | Đối tượng ưu tiên xử lý một số loại sự kiện trong responder chain | `UITextField` sau `becomeFirstResponder()` |
| **IME** (*Input Method Editor*) | Phương thức nhập liệu của hệ điều hành | Gboard, bàn phím iOS, bộ gõ tiếng Việt |
| **IME action** | Gợi ý hành động trên phím chức năng của bàn phím | Next, Done, Search, Go |
| **Focus traversal** | Quy tắc chuyển focus giữa các trường/controls | Mã hàng → Số lượng → Ghi chú |
| **Viewport** | Phần giao diện đang nhìn thấy sau layout và các vùng che | Form còn 300dp chiều cao khi bàn phím hiện |
| **Bring into view** | Yêu cầu container cuộn để vùng tương tác được nhìn thấy | Cuộn tới ô Ghi chú |
| **Accessibility focus** | Phần tử đang được TalkBack/VoiceOver điều hướng đọc | Nút Lưu được screen reader chọn |

**Focus nhập liệu khác accessibility focus.** TalkBack/VoiceOver có thể đang đọc nhãn lỗi hoặc nút bấm trong khi một text field vẫn giữ trạng thái nhập. Không tự đồng bộ hai loại focus bằng những lệnh cưỡng bức nếu không có lý do UX rõ.

### 1.1. Bàn phím có thể không hiện dù trường đang focus

Trường có thể nhận focus khi:

- Người dùng đang gõ bằng bàn phím Bluetooth/phần cứng.
- Một số bàn phím hệ thống bị ẩn hoặc được thay bằng input accessory.
- Thiết bị có trình đọc mã vạch hoạt động như thiết bị nhập phím.
- Người dùng dùng trợ năng, điều khiển công tắc hoặc thiết bị đặc thù.

Vì vậy, **focus không đồng nghĩa bàn phím ảo đang hiện**. Ngược lại, một bàn phím có thể đang chuyển trạng thái hoặc tương tác với editor mà ứng dụng chưa kịp cập nhật kích thước. Không dùng một biến `isKeyboardVisible` tự đặt để thay thế thông tin focus hoặc luồng validation.

### 1.2. Ai sở hữu focus?

Trong một biểu mẫu, nội dung `code`, `quantity`, `note` có thể thuộc **screen model** hoặc một bản nháp bền vững. Nhưng trường đang focus thường là **UI state ngắn hạn** của view/controller.

Ví dụ:

```text
EditorModel / ViewModel:
    code = "SP-001"
    quantityText = "12"
    note = "Kệ 4"
    saveState = Idle

UI Focus state:
    activeField = Quantity
    selection/caret = cuối ô số lượng
    keyboard = do hệ điều hành quản lý
```

Khi xoay máy hoặc thay đổi kích thước cửa sổ, **không được đánh mất nội dung đang nhập** chỉ vì view được dựng lại. Nhưng không nhất thiết phải tự động mở bàn phím ngay khi khôi phục màn hình: khôi phục giá trị và khôi phục trạng thái tương tác là **hai quyết định khác nhau**.

## 2. Vẽ luồng nhập trước khi dùng API focus

Giả sử biểu mẫu kiểm kê có bốn trường:

1. **Mã hàng**: bắt buộc; có thể nhập tay hoặc lấy từ camera/thiết bị quét.
2. **Số lượng**: số nguyên dương; bắt buộc.
3. **Vị trí kệ**: có thể để trống; giá trị chọn hoặc nhập.
4. **Ghi chú**: nhiều dòng; tùy chọn.

Cuối form có nút **Lưu phiếu** và một vùng trạng thái **Đang lưu / Đã lưu trên thiết bị / Lỗi**. Các điều kiện cần được quyết định trước khi code:

| Tại trường | Hành động mong muốn | Chuyển tới | Ngoại lệ |
|---|---|---|---|
| Mã hàng | Next | Số lượng | Nếu mã không hợp lệ, giữ lỗi theo chính sách, không xóa mã |
| Số lượng | Next | Vị trí kệ | Bàn phím số có thể không hiển thị phím Next |
| Vị trí kệ | Next | Ghi chú | Nếu dropdown chỉ cho chọn, thiết kế thứ tự riêng |
| Ghi chú | Done hoặc thao tác hoàn tất rõ ràng | Kết thúc chỉnh sửa, giữ form | Với text nhiều dòng, phím Return có thể cần xuống dòng |
| Bất kỳ trường nào | Nhấn Lưu | Validate toàn form | Focus tới trường lỗi đầu tiên nếu hữu ích |
| Bấm Back/đóng màn hình | Điều hướng hoặc hỏi về bản nháp | Theo chính sách dữ liệu | Không tự xóa dữ liệu cần bảo toàn |

Thứ tự trên là **hợp đồng UX**. Có thể thay đổi theo nghiệp vụ; một ghi chú nhiều dòng thường cần **phím xuống dòng**, không nên ép toàn bộ Return thành hành động Lưu. Bàn phím mềm chỉ là **một trong nhiều cách** để thực hiện luồng đó.

### 2.1. Sơ đồ chuyển focus

```mermaid
flowchart LR
    CODE["Mã hàng"] -->|"Next / Tab"| QTY["Số lượng"]
    QTY -->|"Next / Tab"| LOC["Vị trí kệ"]
    LOC -->|"Next / Tab"| NOTE["Ghi chú"]
    NOTE -->|"Done / kết thúc chỉnh sửa"| READY["Sẵn sàng bấm Lưu"]
    READY -->|"Save"| CHECK{"Validation"}
    CHECK -->|"Có lỗi"| ERR["Focus lỗi đầu tiên, cuộn tới và mô tả"]
    ERR --> CODE
    ERR --> QTY
    ERR --> LOC
    CHECK -->|"Hợp lệ"| DB["Commit cục bộ qua use case"]
```

Các mũi tên từ lỗi tới trường thể hiện lựa chọn **trường lỗi đầu tiên**, không có nghĩa một lần validation phải tự focus đồng thời ba trường. Đừng tạo một vòng lặp “TextField đổi → validate → focus → TextField đổi” làm bàn phím bật/tắt liên tục.

### 2.2. Thứ tự nhập không phải thứ tự lưu trữ

Sắp xếp thứ tự focus nhằm giúp người dùng nhập thuận tiện. Nó không thay thế:

- Validation ở domain/use case, kể cả khi dữ liệu đến từ paste, camera hay API.
- Lưu nháp theo chính sách sản phẩm.
- Transaction ghi phiếu khi người dùng xác nhận.
- Xử lý quyền camera và phản hồi từ hệ điều hành.
- Trạng thái đồng bộ mạng độc lập với màn hình.

Nếu muốn hỗ trợ người dùng quét mã, luồng có thể nhận `Scanned(code)` rồi cập nhật trường **mã hàng**; sau đó **chỉ yêu cầu focus sang số lượng khi scanner đã kết thúc và UI thích hợp**. Không mở bàn phím trong lúc camera còn hiển thị modal và cũng không tự tạo thêm một phiếu chỉ vì quét thành công.

## 3. Hai quá trình riêng: chuyển focus và giữ trường trong vùng nhìn thấy

Khi người dùng bấm Next, ứng dụng thường phải phối hợp:

1. **Chọn trường tiếp theo**: `Quantity` chẳng hạn.
2. **Yêu cầu trường đó nhận focus**.
3. **Hệ thống quyết định bàn phím/IME nào hiện** theo loại input.
4. **Viewport thay đổi** hoặc vùng nhìn thấy bị overlay.
5. **Container cuộn** để trường và thông điệp liên quan nằm trong vùng khả dụng.

Không phải mọi API focus tự động cuộn theo chính xác mong muốn; không phải mọi API cuộn tự mở bàn phím. Hai mục tiêu cần được hiểu và kiểm thử độc lập.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant F1 as Field Mã hàng
    participant HOST as Focus owner
    participant IME as Keyboard/OS
    participant SCROLL as Scroll container
    participant F2 as Field Số lượng
    U->>F1: Nhấn Next
    F1->>HOST: onNext
    HOST->>F2: Request focus
    F2->>IME: Chỉnh input session nếu cần
    IME-->>SCROLL: Insets/viewport thay đổi
    HOST->>SCROLL: Bring F2 into view khi cần
    SCROLL-->>U: Ô Số lượng trong vùng nhìn thấy
```

Đây là **luồng mong muốn**, không phải thứ tự callback cố định của mọi IME. Một số bước có thể đến qua animation, bị hoãn hoặc không xảy ra khi dùng bàn phím phần cứng. Vì vậy cần tránh xử lý dựa vào `delay(300)` hoặc “bàn phím cao 280 pixel”.

### 3.1. Cuộn tới vùng có ý nghĩa, không chỉ tới điểm chạm

Khi validate và focus trường số lượng, người dùng cần thấy:

- Nhãn **Số lượng**.
- TextField và con trỏ.
- Lỗi **“Số lượng phải lớn hơn 0”** nếu có.
- Nút hoặc hướng dẫn cần thiết để tiếp tục.

Cuộn vừa đủ để nhìn thấy TextField nhưng che mất thông điệp lỗi **không phải trải nghiệm hoàn chỉnh**. Với form dài, có thể cuộn tới **section chứa nhãn + field + error**, thay vì chỉ cuộn đúng một pixel của con trỏ.

## 4. Bàn phím mềm: loại input không thay thế validation

Mỗi trường nên khai báo **loại bàn phím và hành động thích hợp**, nhưng những cấu hình đó chủ yếu hỗ trợ UX.

| Kiểu giá trị | Android | iOS | Phải kiểm tra thêm |
|---|---|---|---|
| Mã hàng | Text hoặc ASCII phù hợp, có thể vô hiệu gợi ý nếu cần | `UITextField`/SwiftUI text, autocorrection theo nghiệp vụ | Độ dài, ký tự, chuẩn hóa, tính duy nhất nếu cần |
| Số lượng nguyên dương | `KeyboardType.Number` / `inputType=number` | `.numberPad` | Paste, bàn phím phần cứng, overflow, > 0 |
| Số thập phân | Decimal input phù hợp locale | `.decimalPad` | Dấu phân cách, kiểu Decimal, miền hợp lệ |
| Email | Email keyboard/action Done | `.emailAddress` | Validation và xác minh nghiệp vụ ở backend nếu cần |
| Mật khẩu | Password/secure field | `SecureField` / `isSecureTextEntry` | Không ghi log, autofill hợp lệ, không lưu bản rõ tùy tiện |
| Ghi chú nhiều dòng | TextField đa dòng, IME newline theo UX | TextEditor hoặc UITextView | Return có thể là xuống dòng, giới hạn độ dài |

Một trường số lượng có `keyboardType=number` vẫn có thể nhận chuỗi không hợp lệ từ **paste, phần cứng, autofill, test automation** hoặc luồng dữ liệu khác. Luôn xác thực giá trị trong use case trước khi ghi. Đừng lọc từng ký tự một cách quá cứng nếu nó phá bộ gõ đang composition; chọn điểm validation phù hợp và hỗ trợ văn bản quốc tế.

### 4.1. Nút Next/Done không luôn xuất hiện

Tùy IME, loại bàn phím và nền tảng:

- Keyboard action được cấu hình có thể được hiển thị khác nhau.
- Bàn phím số trên iOS thường **không có phím Return/Done** như bàn phím văn bản.
- Phím Tab/Enter trên bàn phím cứng có thể có hành vi và callback khác phím IME.
- Bộ gõ tiếng Việt hoặc CJK có trạng thái **composition**; phím Enter có thể đang xác nhận chữ.
- Một accessibility service có thể kích hoạt nút Lưu mà không đi qua Next.

Do đó, **không làm luồng nhập phụ thuộc tuyệt đối vào một phím ảo**. Phải có cách tiếp cận hữu hình hoặc qua công cụ trợ năng để lưu, chuyển focus và kết thúc nhập liệu.

## 5. Jetpack Compose: một nguồn trạng thái, nhiều thao tác focus

Trong Compose, `FocusRequester` đề nghị focus cho một thành phần, `LocalFocusManager` quản lý thao tác focus ở vùng UI, `KeyboardOptions` gợi ý loại bàn phím/hành động và `KeyboardActions` nhận các IME actions. `BringIntoViewRequester` đề nghị các container cuộn phù hợp đưa thành phần vào vùng nhìn thấy.

| API | Trách nhiệm | Không nên coi là |
|---|---|---|
| `FocusRequester` | Yêu cầu focus cho thành phần đã gắn vào cây UI | Một nơi lưu dữ liệu của TextField |
| `Modifier.focusRequester(...)` | Kết nối requester với focus target phù hợp | Lệnh tự tạo TextField |
| `LocalFocusManager` | Di chuyển hoặc xóa focus trong vùng Compose | Công cụ bảo đảm ẩn mọi bàn phím cứng |
| `KeyboardOptions` | Gợi ý keyboard type, IME action, capitalisation… | Bộ kiểm tra input bảo mật |
| `KeyboardActions` | Phản ứng với Next/Done/Search… khi IME gửi | Luồng duy nhất người dùng có thể kích hoạt |
| `BringIntoViewRequester` | Yêu cầu container cuộn để hiện vùng quan trọng | Hợp đồng cố định bàn phím cao bao nhiêu |
| `Modifier.imePadding()` | Áp vùng IME inset thích hợp vào layout | Lệnh gọi mở hoặc đóng bàn phím |
| `rememberScrollState()` | State vị trí cuộn cho container | Kho lưu nội dung form qua mọi vòng đời |

### 5.1. State của form phải do owner ngoài layout quyết định

```kotlin
data class InventoryDraftUiState(
    val code: String = "",
    val quantityText: String = "1",
    val note: String = "",
    val codeError: String? = null,
    val quantityError: String? = null,
    val saving: Boolean = false
)
```

`codeError` và `quantityError` trong ví dụ có thể được dựng từ validation; không nhất thiết phải được lưu bền vững. Text đang nhập do ViewModel/screen owner quản lý nếu cần giữ qua thay đổi cấu hình. Một composable con không nên tạo thêm bản sao `remember { mutableStateOf(code) }` rồi đồng bộ thủ công với nguồn của cha trừ khi có **quy tắc draft/commit** rõ.

### 5.2. Ví dụ Compose: Next, Done và cuộn tới trường đang focus

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@Composable
fun InventoryInputForm(
    state: InventoryDraftUiState,
    onCodeChanged: (String) -> Unit,
    onQuantityChanged: (String) -> Unit,
    onNoteChanged: (String) -> Unit,
    onSave: () -> Unit
) {
    val focusManager = LocalFocusManager.current
    val quantityFocus = remember { FocusRequester() }
    val noteFocus = remember { FocusRequester() }
    val codeBring = remember { BringIntoViewRequester() }
    val quantityBring = remember { BringIntoViewRequester() }
    val noteBring = remember { BringIntoViewRequester() }
    val scope = rememberCoroutineScope()
    val scroll = rememberScrollState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(scroll)
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.code,
            onValueChange = onCodeChanged,
            label = { Text("Mã hàng") },
            isError = state.codeError != null,
            supportingText = {
                state.codeError?.let { Text(it) }
            },
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Next),
            keyboardActions = KeyboardActions(
                onNext = { quantityFocus.requestFocus() }
            ),
            modifier = Modifier
                .fillMaxWidth()
                .bringIntoViewRequester(codeBring)
                .onFocusChanged {
                    if (it.isFocused) {
                        scope.launch { codeBring.bringIntoView() }
                    }
                }
        )

        OutlinedTextField(
            value = state.quantityText,
            onValueChange = onQuantityChanged,
            label = { Text("Số lượng") },
            isError = state.quantityError != null,
            supportingText = {
                state.quantityError?.let { Text(it) }
            },
            singleLine = true,
            keyboardOptions = KeyboardOptions(
                keyboardType = KeyboardType.Number,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = { noteFocus.requestFocus() }
            ),
            modifier = Modifier
                .fillMaxWidth()
                .focusRequester(quantityFocus)
                .bringIntoViewRequester(quantityBring)
                .onFocusChanged {
                    if (it.isFocused) {
                        scope.launch { quantityBring.bringIntoView() }
                    }
                }
        )

        OutlinedTextField(
            value = state.note,
            onValueChange = onNoteChanged,
            label = { Text("Ghi chú") },
            // Mẫu này coi ghi chú là một dòng với hành động Done.
            singleLine = true,
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(
                onDone = { focusManager.clearFocus() }
            ),
            modifier = Modifier
                .fillMaxWidth()
                .focusRequester(noteFocus)
                .bringIntoViewRequester(noteBring)
                .onFocusChanged {
                    if (it.isFocused) {
                        scope.launch { noteBring.bringIntoView() }
                    }
                }
        )

        Button(
            onClick = {
                focusManager.clearFocus()
                onSave()
            },
            enabled = !state.saving,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(if (state.saving) "Đang lưu…" else "Lưu phiếu")
        }
    }
}
```

**Phạm vi ví dụ:** composable nhận `InventoryDraftUiState` và callback từ ViewModel/owner, không tự tạo repository; dự án cần các Compose dependencies/import tương ứng. Văn bản giao diện trong sản phẩm phải chuyển thành **string resources** để bản địa hóa. Để tối giản, trường ghi chú được coi là **một dòng**; khi dùng ghi chú nhiều dòng, cần thay chiến lược IME Done/Return để không tước chức năng xuống dòng.

Điểm quan trọng:

1. `quantityFocus` và `noteFocus` được `remember` theo scope composable, không tạo mới mỗi recomposition.
2. `keyboardActions.onNext` **yêu cầu focus**, không chỉnh trực tiếp giá trị của trường tiếp theo.
3. Mỗi `BringIntoViewRequester` được gắn vào thành phần tương ứng. Khi focus thay đổi, coroutine yêu cầu cuộn.
4. `.imePadding()` tạo khoảng bố cục tương ứng với IME **nếu hierarchy và cấu hình insets phù hợp**. Nếu Scaffold/parent đã xử lý phần IME inset, phải tránh áp trùng.
5. `onSave` là sự kiện nghiệp vụ. `clearFocus()` ở ví dụ mang tính UX; nếu validation thất bại, controller/viewmodel có thể **yêu cầu focus lại trường lỗi** theo chính sách.
6. `KeyboardType.Number` và `ImeAction.Next` là **gợi ý** cho IME; nút Lưu vẫn hiện trong UI để người dùng không bị kẹt nếu bàn phím không đưa ra Next/Done.

### 5.3. BringIntoView không thay thế việc thiết kế vùng cuộn

Nếu form không nằm trong container cuộn phù hợp, hoặc chiều cao bị constraint cứng không cho phép di chuyển, `bringIntoView()` có thể không đạt trải nghiệm mong đợi. Bố cục cần:

- Vùng nội dung **có thể cuộn** khi viewport nhỏ.
- Trường và text lỗi có khả năng tăng chiều cao.
- Không có nhiều container cuộn lồng nhau xung đột gesture một cách không kiểm soát.
- Insets từ IME được xử lý ở **một owner rõ ràng**.
- Tác vụ cuộn chỉ xảy ra khi thực sự cần, không ở mọi lần recomposition.

Một số TextField/Compose framework đã có hành vi tự đưa caret vào vùng nhìn thấy. Đừng thêm nhiều cơ chế scroll thủ công theo mỗi lần nhập mà chưa kiểm tra: hai nguồn cùng điều khiển scroll có thể làm màn hình **nhảy liên tục**. Chỉ dùng `BringIntoViewRequester` bổ sung khi bài kiểm thử cho thấy cần điều chỉnh vùng nhãn/lỗi hoặc container đặc biệt.

### 5.4. Yêu cầu focus ban đầu: chỉ sau khi node đã sẵn sàng

Trường hợp muốn auto focus khi mở màn hình, không gọi `requestFocus()` ngay trong `body`:

```kotlin
val codeFocus = remember { FocusRequester() }

LaunchedEffect(Unit) {
    codeFocus.requestFocus()
}

// Gắn Modifier.focusRequester(codeFocus) vào TextField tương ứng.
```

Đây là **mảnh mã trong Composable**, cần import `LaunchedEffect`. `LaunchedEffect` chạy sau khi composition phù hợp, nhưng **đừng tự động focus trên mọi màn hình**. Auto focus có thể làm bàn phím bật ngay khi deep link mở, che nội dung hoặc gây khó cho TalkBack; hãy cân nhắc mục tiêu của người dùng, focus semantics và màn hình lớn có bàn phím phần cứng.

### 5.5. `clearFocus()` và ẩn IME là hai ý định khác nhau

`LocalFocusManager.current.clearFocus()` thường làm text field rời trạng thái đang nhập và có thể khiến IME ẩn theo hành vi hệ thống. Nếu chỉ muốn ẩn bàn phím mà giữ focus, Compose có `LocalSoftwareKeyboardController` ở những API phù hợp:

```kotlin
val keyboardController = LocalSoftwareKeyboardController.current
Button(onClick = { keyboardController?.hide() }) {
    Text("Ẩn bàn phím")
}
```

Mảnh mã cần nằm trong Composable và import thích hợp. **Ẩn bàn phím không đồng nghĩa bỏ focus**: nếu trường vẫn focus, người dùng có thể tiếp tục gõ qua bàn phím cứng hoặc IME có thể hiện lại. Chọn hành vi theo UX thay vì kết hợp `clearFocus`, `hide` và thao tác back theo thứ tự ngẫu nhiên.

## 6. Compose với Scaffold, Insets và thanh hành động

### 6.1. Phân quyền sở hữu insets

Một app dùng Material 3 `Scaffold` có thể nhận `innerPadding` và cơ chế window insets. Nếu màn hình con tiếp tục áp đầy đủ `safeDrawingPadding()`, `navigationBarsPadding()` và `imePadding()` mà không phân biệt loại inset, có thể xuất hiện **khoảng trắng lớn bất thường** hoặc một thanh hành động bị đẩy hai lần.

Hãy quyết định:

```text
App root / Scaffold:
    quản lý status bars, navigation bars, top bar, bottom bar

Scrollable form:
    nhận padding/không gian từ parent
    quản lý IME inset nếu chưa được parent xử lý
    hỗ trợ BringIntoView cho field + error

Save action:
    thuộc form hoặc bottom bar có ràng buộc với vùng an toàn
```

Không tồn tại một tổ hợp modifier cố định phù hợp mọi app. Thứ tự modifier cũng ảnh hưởng kết quả đo/scroll. Kiểm thử cả hệ điều hướng cử chỉ, bàn phím điều khiển bằng phần mềm, bàn phím phần cứng và ứng dụng chạy edge-to-edge.

### 6.2. Scroll toàn bộ form hay ghim nút Lưu?

Hai kiểu UI thường gặp:

| Kiểu | Điểm mạnh | Rủi ro cần xử lý |
|---|---|---|
| **Form và nút Lưu cùng cuộn** | Đơn giản, dễ đọc với nhiều trường và font lớn | Người dùng có thể cần cuộn để tới Lưu; cần focus traversal tốt |
| **Form cuộn + thanh Lưu cố định** | Hành động quan trọng luôn trong tầm mắt khi đủ không gian | Bàn phím và thanh điều hướng có thể che/đẩy nút; vùng form còn quá nhỏ |

Với bàn phím đang mở trên điện thoại ngang, **thanh Lưu cố định** có thể chiếm gần hết chiều cao còn lại. Có thể cho thanh hành động thích ứng hoặc đưa Lưu vào luồng cuộn khi không gian quá thấp. Không cố giữ một thanh cao 80dp bằng mọi giá rồi để không còn chỗ hiển thị trường đang gõ.

### 6.3. Back khi bàn phím đang hiện

Trên Android, hành động Back có thể được hệ thống/IME sử dụng để ẩn bàn phím trước khi ứng dụng xử lý navigation. Không tự bắt mọi Back và `navigateUp()` vô điều kiện nếu đang trong form, vì người dùng có thể chỉ muốn đóng bàn phím. Với predictive back và các phiên bản API khác nhau, để hệ thống xử lý đúng vai trò mặc định khi có thể; chỉ thêm `BackHandler` ở đúng scope và khi yêu cầu nghiệp vụ cần chặn mất nháp.

Không xem việc ẩn IME là `SaveDraft`: dữ liệu đang nhập vẫn cần owner và chính sách persistence riêng.

## 7. Android Views: EditText, ScrollView và action chuyển trường

Với ứng dụng dùng XML Views/Fragments, `EditText` được focus qua cơ chế của Android View system. `imeOptions` và `inputType` giúp điều khiển loại bàn phím và hành động; `setOnEditorActionListener` xử lý IME action khi cần chuyển trường tùy biến.

### 7.1. XML minh họa một form cuộn

```xml
<?xml version="1.0" encoding="utf-8"?>
<ScrollView
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:id="@+id/formScroll"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:fillViewport="true"
    android:clipToPadding="false">

    <LinearLayout
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:orientation="vertical"
        android:padding="16dp">

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/code_label"/>

        <EditText
            android:id="@+id/codeField"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/code_hint"
            android:inputType="textCapCharacters"
            android:imeOptions="actionNext"/>

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/quantity_label"/>

        <EditText
            android:id="@+id/quantityField"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:hint="@string/quantity_hint"
            android:inputType="number"
            android:imeOptions="actionDone"/>

        <Button
            android:id="@+id/saveButton"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:text="@string/save_form"/>

        <TextView
            android:id="@+id/statusLabel"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:accessibilityLiveRegion="polite"/>
    </LinearLayout>
</ScrollView>
```

Đây là **layout XML minh họa**: dự án phải khai báo các string resources và có thêm xử lý validation, focus order, insets, style, privacy. `EditText` dùng `wrap_content` giúp thích ứng khi font lớn; tuy nhiên vẫn phải kiểm thử chiều cao và kích thước chạm. `number` chỉ gợi ý bàn phím số, **không thay thế validation**.

### 7.2. Chuyển từ mã hàng sang số lượng

```kotlin
import android.view.inputmethod.EditorInfo
import android.widget.EditText

fun wireEditorActions(
    codeField: EditText,
    quantityField: EditText
) {
    codeField.setOnEditorActionListener { _, actionId, _ ->
        if (actionId == EditorInfo.IME_ACTION_NEXT) {
            quantityField.requestFocus()
            true
        } else {
            false
        }
    }

    quantityField.setOnEditorActionListener { field, actionId, _ ->
        if (actionId == EditorInfo.IME_ACTION_DONE) {
            field.clearFocus()
            true
        } else {
            false
        }
    }
}
```

Chỉ xử lý những action đã định nghĩa; khi listener trả `false`, hệ thống còn cơ hội thực hiện hành vi mặc định. **Bàn phím phần cứng và một số IME có thể gửi sự kiện khác**, nên kiểm tra luồng Tab/Enter và thứ tự focus mặc định. Không luôn `performClick()` nút Lưu khi nhận Done trừ khi quy tắc sản phẩm đã quy định rõ.

Đối với form nhiều trường, có thể thiết lập các thuộc tính focus traversal và `nextFocusForwardId`/thứ tự tương tác phù hợp với phiên bản Android. **Thứ tự accessibility traversal cần được kiểm tra riêng**, không tự suy rằng sửa thứ tự focus gõ phím sẽ sửa mọi thứ TalkBack đọc.

### 7.3. Insets bằng WindowInsetsCompat

Với giao diện edge-to-edge, cách tiếp cận là áp inset **động** theo thông tin hệ thống thay vì viết cố định “bàn phím cao 300px”. Ví dụ điều chỉnh phần đệm đáy của ScrollView ở **một owner**:

```kotlin
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.updatePadding
import android.widget.ScrollView

fun installKeyboardInsets(formScroll: ScrollView) {
    val baseBottom = formScroll.paddingBottom

    ViewCompat.setOnApplyWindowInsetsListener(formScroll) { view, insets ->
        val imeBottom = insets.getInsets(
            WindowInsetsCompat.Type.ime()
        ).bottom
        val navigationBottom = insets.getInsets(
            WindowInsetsCompat.Type.navigationBars()
        ).bottom

        view.updatePadding(
            bottom = baseBottom + maxOf(imeBottom, navigationBottom)
        )
        insets
    }

    ViewCompat.requestApplyInsets(formScroll)
}
```

**Giới hạn của đoạn mã:**

- Đây là **một chiến lược áp padding** khi root chưa nhận inset tương đương từ nơi khác. Nếu parent đã xử lý IME hoặc system bars, cần thay đổi listener để tránh **double inset**.
- `baseBottom` được chụp **một lần**, không lấy padding đã tăng rồi cộng tiếp qua từng callback.
- `maxOf(imeBottom, navigationBottom)` tránh cộng chồng hai vùng đáy trong mô hình minh họa; trường hợp hệ thống/overlay có hình học đặc biệt vẫn phải test thật.
- Nếu `ScrollView` nằm trong một container đã resize khi IME xuất hiện, padding có thể cần cấu hình khác. Hãy dựa vào hành vi WindowInsets và bố cục thực của app.
- Không khởi tạo listener mới vô hạn trong `onLayout`; đăng ký theo vòng đời View/Fragment và làm sạch tham chiếu khi view bị hủy.

### 7.4. `adjustResize`, edge-to-edge và resize của Activity

Các cấu hình truyền thống như `windowSoftInputMode="adjustResize"` có thể giúp vùng nội dung thay đổi khi IME hiện trong một số kết hợp hệ điều hành/target SDK. Nhưng không được coi nó là **giải pháp vạn năng** cho app edge-to-edge hoặc cửa sổ đa nhiệm. Với hệ thống insets hiện đại, hãy xác định rõ ai áp padding, ai tính viewport và ai cuộn tới child.

Trong Fragment, nếu dùng View Binding và callback insets, tránh giữ binding/view sau `onDestroyView()`. Khi Android tái tạo Activity do configuration change, lập lại listener trên **view mới**, trong khi dữ liệu form phải đến từ ViewModel/repository.

## 8. Đưa vùng lỗi và trường nhập vào vùng cuộn

### 8.1. Cuộn vì focus khác cuộn vì validation

Một trường có thể đang focus nhưng hợp lệ; không cần cuộn quá mức khi đã hiển thị. Ngược lại, người dùng bấm Lưu ở cuối form, lỗi nằm ở ô đầu: cần một hành động **dẫn tới lỗi đầu tiên** ngay cả khi focus đang ở nút Lưu.

Đề xuất:

```text
OnSave:
    run validation on immutable snapshot of draft
    if errors:
        choose first error according to stable form order
        display error text near that field
        request appropriate input focus
        request scroll so field AND error are visible
        do not write to database
    else:
        call SaveFormUseCase
```

**Không phát `focus` cho tất cả trường lỗi cùng lúc.** Hành vi sẽ phụ thuộc vào callback cuối cùng, màn hình có thể cuộn lên xuống liên tục và screen reader khó theo dõi. Có thể hiển thị tóm tắt lỗi ở đầu form rồi cho người dùng điều hướng từng lỗi nếu form rất dài.

### 8.2. Đừng cuộn ở mọi lần nhập ký tự

Một lỗi thường gặp:

```text
onTextChanged -> validate -> scrollToField
onLayoutChanged -> scrollToField
onFocusChanged -> scrollToField
```

Khi người dùng đang nhập, ba cơ chế này có thể chạy đan xen, gây **giật scroll**, mất vị trí caret, di chuyển nhãn lỗi khỏi tầm mắt hoặc làm bàn phím liên tục hoạt ảnh. Hãy chọn **thời điểm trigger**:

- Khi focus chuyển sang trường khác mà trường bị che.
- Sau khi validation toàn form thất bại và biết chính xác lỗi ưu tiên.
- Khi cấu hình thay đổi khiến trường đang focus rời viewport, nếu hệ thống chưa tự xử lý.

Các tác vụ cuộn có thể phải chờ một lần layout ổn định; dùng API layout/insets phù hợp, **không dựa vào delay cứng** với hy vọng mọi bàn phím mở trong cùng thời gian.

## 9. SwiftUI: @FocusState và luồng chuyển trường

SwiftUI có `@FocusState` để liên kết trạng thái focus với các trường trong view. Với biểu mẫu nhiều trường, dùng **enum** giúp tránh các boolean không đồng bộ như `isCodeFocused`, `isQuantityFocused`, `isNoteFocused` cùng bằng `true`.

### 9.1. Mô hình focus có kiểu

```swift
enum InventoryField: Hashable {
    case code
    case quantity
    case note
}
```

Biến `InventoryField?` cho phép **một trường hoặc không có trường** giữ focus theo mô hình của form. SwiftUI liên kết trường với enum bằng `.focused($focusedField, equals: .code)`. Không lưu enum focus vào database chỉ để khôi phục một phiếu; đó là UI state, có thể được thiết lập lại theo nhu cầu của người dùng khi view xuất hiện.

### 9.2. Ví dụ form SwiftUI có Next/Done và toolbar cho bàn phím số

```swift
import SwiftUI

struct InventorySwiftUIForm: View {
    @Binding var code: String
    @Binding var quantityText: String
    @Binding var note: String
    let isSaving: Bool
    let onSave: () -> Void

    @FocusState private var focusedField: InventoryField?

    var body: some View {
        Form {
            Section("Thông tin phiếu") {
                TextField("Mã hàng", text: $code)
                    .textInputAutocapitalization(.characters)
                    .autocorrectionDisabled()
                    .submitLabel(.next)
                    .focused($focusedField, equals: .code)
                    .onSubmit { focusedField = .quantity }

                TextField("Số lượng", text: $quantityText)
                    .keyboardType(.numberPad)
                    .submitLabel(.next)
                    .focused($focusedField, equals: .quantity)
                    .onSubmit { focusedField = .note }
            }

            Section("Ghi chú") {
                TextEditor(text: $note)
                    .frame(minHeight: 100)
                    .focused($focusedField, equals: .note)
                    .accessibilityLabel("Ghi chú")
            }

            Section {
                Button(isSaving ? "Đang lưu…" : "Lưu phiếu") {
                    focusedField = nil
                    onSave()
                }
                .disabled(isSaving)
            }
        }
        .scrollDismissesKeyboard(.interactively)
        .toolbar {
            ToolbarItemGroup(placement: .keyboard) {
                Button("Trường tiếp") { focusNext() }
                Spacer()
                Button("Xong") { focusedField = nil }
            }
        }
    }

    private func focusNext() {
        switch focusedField {
        case .code:
            focusedField = .quantity
        case .quantity:
            focusedField = .note
        case .note, .none:
            focusedField = nil
        }
    }
}
```

**Điều kiện và giới hạn:**

- Mẫu dùng `.scrollDismissesKeyboard(.interactively)`, API có từ **iOS 16**; nếu hỗ trợ iOS cũ hơn, dùng cách tương thích hoặc chỉ áp dụng modifier theo availability.
- `@Binding` cho biết **view cha/model ngoài form** sở hữu giá trị `code`, `quantityText` và `note`. Form này không tạo bản sao dữ liệu riêng.
- Trường `quantityText` có `.numberPad`. **Không bảo đảm nút Next thực sự xuất hiện** trên mọi bàn phím số; keyboard toolbar cung cấp cách chuyển trường/đóng bàn phím qua nút hữu hình.
- `TextEditor` nhận nội dung nhiều dòng. Không gắn `.onSubmit` để biến mọi Return thành Lưu, vì Return có thể cần chèn xuống dòng.
- Toolbar keyboard có thể có hành vi khác khi dùng bàn phím phần cứng hoặc cửa sổ iPad; **nút Lưu** vẫn nằm trong form và phải truy cập được bằng touch/trợ năng.
- Nếu màn hình nằm trong `NavigationStack` hoặc một container có toolbar riêng, kiểm tra xem thanh công cụ có được hiển thị như mong muốn trong cấu trúc app thật không.
- Mẫu chưa xử lý lỗi validation hoặc scrolling tới lỗi; các mục sau bổ sung chiến lược đó.

### 9.3. `@FocusState` không lưu nội dung

Ví dụ:

```text
focusedField = .quantity
quantityText = "12"
```

Hai giá trị là **hai nguồn khác nhau**. Khi view đổi identity, focus có thể trở về `nil`; nhưng nếu `quantityText` thuộc ViewModel hoặc một bản nháp bền vững, số `12` phải vẫn được giữ theo chính sách dữ liệu. Việc tự mở bàn phím lại sau khi người dùng chuyển scene **không phải điều bắt buộc**.

### 9.4. Focus trường chưa được render sẽ không tự tạo trường

Nếu UI đang hiển thị bước 1 của wizard và bạn đặt `focusedField = .note` trong khi bước 2 chưa có trong cây view, không thể kỳ vọng hệ thống lập tức focus một `TextEditor` chưa tồn tại. Cách giải:

1. Chuyển wizard sang bước có field mong muốn.
2. Chờ view đích được dựng qua cơ chế lifecycle/phase phù hợp.
3. Đặt focus khi field đã có mặt, không tạo vòng `.onAppear` lặp.
4. Nếu người dùng hủy điều hướng hoặc màn không còn active, bỏ yêu cầu focus cũ.

Không dùng `DispatchQueue.main.asyncAfter(deadline: .now() + 0.3)` như một hợp đồng đảm bảo focus, vì thời gian animation/keyboard có thể thay đổi.

## 10. SwiftUI: cuộn tới trường lỗi và xử lý vùng bàn phím

`Form` trong SwiftUI vốn có hành vi cuộn, nhưng **không hứa mọi trường lỗi luôn được tự đặt đúng vị trí** sau validation; đặc biệt khi có các section động, bottom action, Dynamic Type lớn hoặc bàn phím nổi trên iPad.

### 10.1. ScrollViewReader và định danh ổn định

Một pattern khi xây form bằng `ScrollView`:

```swift
import SwiftUI

struct ErrorScrollExample: View {
    @State private var code = ""
    @State private var quantity = ""
    @FocusState private var active: InventoryField?

    var body: some View {
        ScrollViewReader { proxy in
            ScrollView {
                VStack(alignment: .leading, spacing: 20) {
                    TextField("Mã hàng", text: $code)
                        .focused($active, equals: .code)
                        .id(InventoryField.code)

                    TextField("Số lượng", text: $quantity)
                        .keyboardType(.numberPad)
                        .focused($active, equals: .quantity)
                        .id(InventoryField.quantity)

                    Button("Kiểm tra") {
                        let valid = Int(quantity).map { $0 > 0 } ?? false
                        if !valid {
                            active = .quantity
                            withAnimation {
                                proxy.scrollTo(
                                    InventoryField.quantity,
                                    anchor: .center
                                )
                            }
                        }
                    }
                }
                .padding()
            }
        }
    }
}
```

Đây là ví dụ đơn giản về **gắn ID cho vùng cần cuộn** và chỉ cuộn khi người dùng yêu cầu kiểm tra. Sản phẩm phải có thông điệp lỗi cạnh field, kiểm tra mã hàng, hỗ trợ các giá trị bàn phím khác và xử lý tình huống scroll bị thay đổi bởi animation keyboard. Nếu cần nhìn thấy cả **nhãn + lỗi**, gắn `.id` vào **container chứa trường và thông báo**, thay vì chỉ mỗi TextField.

### 10.2. ScrollViewReader không phải API đo bàn phím

`scrollTo(id, anchor:)` tìm item đã được render trong một vùng cuộn. Nó **không đo chiều cao bàn phím** và cũng không bảo đảm focus hoặc show IME. Kết hợp `@FocusState`, safe area và cấu trúc scroll của SwiftUI; đừng trộn nhiều listener tự set `contentOffset` cùng lúc.

Khi keyboard mở mà layout và SwiftUI tự cuộn đã đúng, **không cần tự gọi `scrollTo` trên từng lần focus**. Chỉ thêm hành vi tùy chỉnh nếu bài kiểm thử thực tế cho thấy field/lỗi vẫn bị che.

### 10.3. Thanh hành động sát vùng an toàn

Nếu sản phẩm muốn nút Lưu nằm dưới form khi đủ không gian:

```swift
ScrollView {
    // Các trường và trạng thái validation.
}
.safeAreaInset(edge: .bottom) {
    Button("Lưu phiếu") {
        // Gửi sự kiện tới owner/use case.
    }
    .frame(maxWidth: .infinity)
    .padding()
    .background(.regularMaterial)
}
```

Đây là **mảnh View/Modifier**, cần được đặt bên trong `body` và quyết định ownership của nút/validation trong app. `.safeAreaInset` giúp đưa thanh tác vụ vào layout có xét safe area, nhưng **không tự bảo đảm** trên mọi bàn phím, màn hình có quá ít chiều cao hay font cực lớn. Kiểm tra nút có che nội dung không, nội dung có cuộn được đến cuối không và điều gì xảy ra khi iPad dùng floating keyboard.

## 11. UIKit: UITextFieldDelegate và UIScrollView

UIKit sử dụng **first responder** để quản lý focus của `UITextField`/`UITextView`. Một controller có thể dùng `textFieldShouldReturn(_:)` để chuyển trường, và `inputAccessoryView` để thêm nút Done cho bàn phím thiếu phím Return.

### 11.1. Thiết kế cây view cho form có bàn phím

```text
InventoryInputViewController
  root UIView
    UIScrollView (viewport thay đổi khi keyboard xuất hiện)
      content UIView
        vertical UIStackView
          UILabel "Mã hàng"
          UITextField code
          UILabel "Số lượng"
          UITextField quantity
          UILabel "Trạng thái"
          UIButton "Lưu phiếu"
```

Để ScrollView tính chiều cao nội dung đúng, cần ràng buộc:

- Bốn cạnh của content view với **`scrollView.contentLayoutGuide`**.
- Chiều rộng content view bằng **`scrollView.frameLayoutGuide.widthAnchor`** khi muốn cuộn dọc.
- Stack bên trong content view có ràng buộc **top–bottom** đầy đủ qua layout margins.
- ScrollView được đặt giữa đầu safe area và **vùng trên bàn phím**/đáy container theo API có sẵn.

Chỉ kéo một `UIScrollView` vào storyboard **không tự tạo đầy đủ các constraints nội dung**.

### 11.2. Controller mẫu dành cho iOS 15 trở lên

```swift
import UIKit

@MainActor
final class InventoryInputViewController:
    UIViewController, UITextFieldDelegate {

    private let scrollView = UIScrollView()
    private let content = UIView()
    private let stack = UIStackView()
    private let codeField = UITextField()
    private let quantityField = UITextField()
    private let statusLabel = UILabel()
    private let saveButton = UIButton(type: .system)

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        title = "Nhập phiếu"

        configureFields()
        installHierarchy()
        installConstraints()
    }

    private func configureFields() {
        codeField.placeholder = "Mã hàng"
        codeField.borderStyle = .roundedRect
        codeField.returnKeyType = .next
        codeField.autocorrectionType = .no
        codeField.delegate = self
        codeField.accessibilityLabel = "Mã hàng"
        codeField.accessibilityIdentifier = "inventoryCode"

        quantityField.placeholder = "Số lượng"
        quantityField.borderStyle = .roundedRect
        quantityField.keyboardType = .numberPad
        quantityField.delegate = self
        quantityField.accessibilityLabel = "Số lượng"
        quantityField.accessibilityIdentifier = "inventoryQuantity"

        statusLabel.numberOfLines = 0
        statusLabel.font = .preferredFont(forTextStyle: .body)
        statusLabel.adjustsFontForContentSizeCategory = true
        statusLabel.accessibilityIdentifier = "inventoryStatus"

        saveButton.setTitle("Lưu phiếu", for: .normal)
        saveButton.accessibilityIdentifier = "saveInventory"
        saveButton.addTarget(
            self, action: #selector(saveTapped), for: .touchUpInside
        )

        stack.axis = .vertical
        stack.alignment = .fill
        stack.spacing = 16
        scrollView.keyboardDismissMode = .interactive

        // Bàn phím số có thể không có Return/Done.
        let toolbar = UIToolbar()
        toolbar.items = [
            UIBarButtonItem(
                barButtonSystemItem: .flexibleSpace,
                target: nil,
                action: nil
            ),
            UIBarButtonItem(
                barButtonSystemItem: .done,
                target: self,
                action: #selector(dismissKeyboard)
            )
        ]
        toolbar.sizeToFit()
        quantityField.inputAccessoryView = toolbar
    }

    private func installHierarchy() {
        view.addSubview(scrollView)
        scrollView.addSubview(content)
        content.addSubview(stack)

        let codeLabel = UILabel()
        codeLabel.text = "Mã hàng"
        let quantityLabel = UILabel()
        quantityLabel.text = "Số lượng"

        [codeLabel, codeField, quantityLabel,
         quantityField, statusLabel, saveButton].forEach {
            stack.addArrangedSubview($0)
        }

        for label in [codeLabel, quantityLabel] {
            label.font = .preferredFont(forTextStyle: .body)
            label.adjustsFontForContentSizeCategory = true
            label.numberOfLines = 0
        }

        content.directionalLayoutMargins = .init(
            top: 24, leading: 16, bottom: 24, trailing: 16
        )
        [scrollView, content, stack].forEach {
            $0.translatesAutoresizingMaskIntoConstraints = false
        }
    }

    private func installConstraints() {
        NSLayoutConstraint.activate([
            scrollView.topAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.topAnchor
            ),
            scrollView.leadingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.leadingAnchor
            ),
            scrollView.trailingAnchor.constraint(
                equalTo: view.safeAreaLayoutGuide.trailingAnchor
            ),
            // iOS 15+: layout guide theo vùng bàn phím.
            scrollView.bottomAnchor.constraint(
                equalTo: view.keyboardLayoutGuide.topAnchor
            ),

            content.topAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.topAnchor
            ),
            content.leadingAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.leadingAnchor
            ),
            content.trailingAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.trailingAnchor
            ),
            content.bottomAnchor.constraint(
                equalTo: scrollView.contentLayoutGuide.bottomAnchor
            ),
            content.widthAnchor.constraint(
                equalTo: scrollView.frameLayoutGuide.widthAnchor
            ),

            stack.topAnchor.constraint(
                equalTo: content.layoutMarginsGuide.topAnchor
            ),
            stack.leadingAnchor.constraint(
                equalTo: content.layoutMarginsGuide.leadingAnchor
            ),
            stack.trailingAnchor.constraint(
                equalTo: content.layoutMarginsGuide.trailingAnchor
            ),
            stack.bottomAnchor.constraint(
                equalTo: content.layoutMarginsGuide.bottomAnchor
            ),

            saveButton.heightAnchor.constraint(
                greaterThanOrEqualToConstant: 44
            )
        ])
    }

    func textFieldShouldReturn(_ textField: UITextField) -> Bool {
        if textField === codeField {
            quantityField.becomeFirstResponder()
            return false
        }
        textField.resignFirstResponder()
        return true
    }

    @objc private func dismissKeyboard() {
        view.endEditing(true)
    }

    @objc private func saveTapped() {
        let code = (codeField.text ?? "")
            .trimmingCharacters(in: .whitespacesAndNewlines)
        let quantity = Int(quantityField.text ?? "")

        guard !code.isEmpty, let quantity, quantity > 0 else {
            statusLabel.text =
                "Nhập mã hàng và số lượng nguyên dương"
            if code.isEmpty {
                codeField.becomeFirstResponder()
            } else {
                quantityField.becomeFirstResponder()
            }
            return
        }
        dismissKeyboard()
        statusLabel.text =
            "Dữ liệu hợp lệ; cần gọi use case để lưu cục bộ"
        // TODO: gọi SaveFormUseCase, hiển thị SavedLocally
        // CHỈ khi repository đã commit phiếu và outbox.
    }
}
```

**Giới hạn minh họa:** controller này cho thấy focus, scroll và keyboard guide; nó **chưa** implement use case lưu phiếu. Phần trình bày dùng literal tiếng Việt để dễ đọc; dự án thật phải dùng resources bản địa hóa, xử lý lỗi trường cạnh field, hỗ trợ phần cứng và VoiceOver đầy đủ. `view.keyboardLayoutGuide` có từ **iOS 15**; cần chọn giải pháp khác hoặc kiểm tra availability nếu deployment target thấp hơn.

### 11.3. Vì sao phải dùng keyboardLayoutGuide có kiểm thử?

Phần lớn giao diện iOS mới có thể dùng `UIKeyboardLayoutGuide` để đặt vùng cuộn hoặc thanh công cụ tương đối với vùng bàn phím. Tuy nhiên, cần xác minh với:

- Bàn phím phần mềm docked và các trạng thái xuất hiện/ẩn.
- Bàn phím nổi hoặc bàn phím tách trên các phiên bản iPadOS hỗ trợ.
- Bàn phím phần cứng: keyboard guide có thể mang hình học khác.
- Nhiều scene/cửa sổ có kích thước riêng.
- Safe area và presentation sheet.

Một số phiên bản API có tùy chọn theo dõi keyboard **undocked** khi cần; không bật một tính năng trôi theo bàn phím nổi rồi giả định nó luôn tạo bố cục lý tưởng. Với form cuộn, mục tiêu là **trường đang nhập được nhìn thấy**, không phải giữ đáy ScrollView dính theo mọi vị trí bàn phím bất kể có che nội dung hay không.

### 11.4. Không ràng buộc hai đáy xung đột

Sai:

```swift
// Hai required constraints đáy có thể mâu thuẫn khi keyboard hiện.
scrollView.bottomAnchor.constraint(
    equalTo: view.safeAreaLayoutGuide.bottomAnchor
).isActive = true

scrollView.bottomAnchor.constraint(
    equalTo: view.keyboardLayoutGuide.topAnchor
).isActive = true
```

Nếu hai anchors đó không trùng nhau, Auto Layout có thể phải phá một constraint. Hãy **chọn một cách điều phối đáy**, hoặc dùng priorities/activate–deactivate với chủ ý, không thêm required constraints mới ở mỗi callback keyboard.

## 12. UIKit với iOS cũ: keyboard notifications và tọa độ

Trên các deployment target không dùng được `UIKeyboardLayoutGuide`, một cách truyền thống là quan sát thông báo bàn phím và điều chỉnh `contentInset`/scroll indicator inset của `UIScrollView`. Tuy nhiên, **frame bàn phím là tọa độ màn hình**, không được mặc định áp thẳng vào content view.

### 12.1. Các bước chuyển hình học

```text
Keyboard frame từ thông báo
    -> convert sang hệ tọa độ view/window hiện tại
    -> tính phần giao với vùng bị che của scroll view
    -> tính inset phù hợp, tránh cộng trùng safe area
    -> animate theo thông tin hệ thống khi có
    -> cuộn trường/nhãn lỗi đang tương tác vào vùng còn trống
```

Đặc biệt trên iPad, **floating keyboard có thể không che toàn bộ chiều ngang**. Lấy `keyboardHeight` rồi áp phần đệm đáy tương ứng cho cả màn hình có thể để lại khoảng trống khổng lồ và gây khó nhập. Cần tính **vùng thực bị che** theo chính sách UX hoặc dùng API guide phù hợp.

### 12.2. Mẫu tính giao nhau của vùng bàn phím

```swift
// Mảnh mã trong một UIViewController đang quan sát keyboard notification.
guard let screenFrame = notification.userInfo?[
    UIResponder.keyboardFrameEndUserInfoKey
] as? CGRect else {
    return
}

let localFrame = view.convert(screenFrame, from: nil)
let covered = view.bounds.intersection(localFrame)
let coveredHeight = covered.isNull ? 0 : covered.height
// coveredHeight là dữ kiện hình học, KHÔNG phải công thức
// inset đúng cho mọi tình huống; còn phải xét safe area,
// vị trí ScrollView và floating keyboard.
```

Đây là **đoạn code minh họa về tọa độ**; `notification` và `view` thuộc ngữ cảnh controller. Nếu dự án dùng notification observer dạng block, giữ token, dùng weak capture phù hợp và hủy theo vòng đời; không đăng ký lặp mỗi lần keyboard xuất hiện. Khi keyboard ẩn, **phục hồi inset cơ sở**; không cộng dồn các giá trị từ những lần hiện trước.

### 12.3. Giữ field đang chỉnh sửa trong viewport

Trong UIKit, `scrollRectToVisible(_:animated:)` là một lựa chọn khi đã chuyển rect sang đúng **hệ tọa độ của ScrollView**:

```swift
func revealField(_ field: UIView, in scrollView: UIScrollView) {
    let fieldRect = field.convert(field.bounds, to: scrollView)
    scrollView.scrollRectToVisible(fieldRect, animated: true)
}
```

Đừng truyền `field.frame` trực tiếp nếu field nằm trong nhiều container lồng nhau: frame đang ở hệ tọa độ superview gần nhất. Với keyboard animation đang diễn ra, có thể cần chờ layout cập nhật thích hợp trước khi cuộn; tránh delay cố định. Nếu đã có cơ chế UIKit tự bảo đảm caret visible, chỉ thêm scroll thủ công khi trường hoặc thông báo lỗi vẫn bị che.

## 13. Validation và focus phải có thứ tự ưu tiên rõ

Một lỗi validation có thể hiển thị ngay khi nhập, khi rời trường hoặc khi bấm Lưu. Để UX ổn định, phải quyết định **thời điểm hiển thị** và **hành vi focus**.

### 13.1. Ba kiểu validation

| Thời điểm | Phù hợp khi | Nguy cơ |
|---|---|---|
| **Trong lúc nhập** | Bộ đếm ký tự, định dạng ngay, giới hạn rõ | Làm gián đoạn composition và khiến người dùng bị báo lỗi quá sớm |
| **Khi rời trường** (*on blur*) | Phát hiện dữ liệu không hợp lệ sau khi người dùng nhập xong | Không nên tự quay focus liên tục để giữ người dùng ở trường cũ |
| **Khi Submit/Save** | Quy tắc toàn form hoặc cần đối chiếu nhiều trường | Phải dẫn người dùng trở về lỗi đầu tiên dễ hiểu |

Ví dụ mã hàng không được rỗng, số lượng phải là số nguyên dương. Một người đang gõ `1` rồi `12` không cần bị reset focus do validation ở mỗi ký tự. Validation quan trọng nhất vẫn phải được thực hiện trong **use case** tại thời điểm Save để dữ liệu từ các nguồn khác không vượt qua kiểm tra.

### 13.2. Chọn trường lỗi đầu tiên bằng một hàm thuần

```kotlin
enum class InputField {
    CODE, QUANTITY, NOTE
}

data class DraftFields(
    val code: String,
    val quantityText: String,
    val note: String
)

fun firstInvalidField(draft: DraftFields): InputField? {
    if (draft.code.trim().isEmpty()) {
        return InputField.CODE
    }
    val quantity = draft.quantityText.toIntOrNull()
    if (quantity == null || quantity <= 0) {
        return InputField.QUANTITY
    }
    return null
}
```

Ưu điểm của hàm thuần là có thể **unit test** mà không cần khởi tạo IME. Presentation nhận `InputField.CODE` hoặc `QUANTITY`, sau đó ánh xạ sang FocusRequester/`@FocusState`/UITextField thích hợp và yêu cầu cuộn. Không để use case giữ `Activity` hay `UITextField` chỉ để chuyển focus.

### 13.3. Đừng tự focus trường lỗi trong lúc ghi dữ liệu thành công

Luồng:

```text
User bấm Lưu
    -> snapshot draft
    -> validation
    -> invalid: show error, focus/reveal first invalid field
    -> valid: chuyển Saving
    -> repository.saveLocally(...)
    -> DB commit success: SavedLocally
    -> optional: clear focus / navigate to detail
```

Chỉ điều hướng hoặc reset form sau khi có **bằng chứng commit cục bộ**. Nếu I/O thất bại, giữ nội dung để người dùng thử lại; đừng xóa TextField vì vừa nhận `onSubmit` hay vì bàn phím đã ẩn.

## 14. Focus và dữ liệu nhập qua thay đổi vòng đời

### 14.1. Xoay màn hình không phải hành động xóa bản nháp

Trên Android, thay đổi cấu hình có thể tạo lại Activity. Compose `remember` không đủ để giữ state khi owner bị tạo lại; có thể dùng ViewModel, `SavedStateHandle` hoặc `rememberSaveable` cho giá trị UI nhỏ theo yêu cầu. Trên iOS, `@State` gắn với identity của view, còn một số cơ chế scene state có thể khôi phục trải nghiệm khi hệ điều hành hỗ trợ.

| Trạng thái | Yêu cầu sống qua | Cơ chế thường phù hợp |
|---|---|---|
| Mã và số lượng tạm trong một màn | Recomposition, recreation khi có snapshot | Owner màn hình và saved UI state nhỏ |
| Nháp quan trọng chưa bấm Lưu | Thoát/kill app theo yêu cầu sản phẩm | Auto-save draft vào database/storage |
| Vị trí cuộn | Tùy UX, có thể khôi phục ở same route | Scroll state của view và snapshot UI nhỏ nếu phù hợp |
| Trường đang focus | Thường phục hồi có chọn lọc, không tự bật bàn phím vô điều kiện | Focus owner; không phải dữ liệu nghiệp vụ |
| Phiếu đã commit | Mọi lần mở app tiếp theo theo chính sách lưu | Repository/database |
| Trạng thái đồng bộ | Cho tới khi server xác nhận hoặc xử lý | Outbox/data layer |
| Quyền camera | Theo quyền thực tế của hệ điều hành | Truy vấn lại OS lúc cần dùng |

Không đưa cả một danh sách hàng nghìn phiếu hoặc ảnh vào Bundle/saved state để “giữ màn hình”. Thay vào đó, lưu **ID**, bộ lọc và những giá trị nhỏ, rồi dựng lại từ repository.

### 14.2. Process death khác việc ẩn bàn phím

Hành động ẩn bàn phím, `clearFocus()`, `resignFirstResponder()` hay chuyển tab không phải lý do xóa nháp. Ngược lại, việc focus vẫn có mặt trong state UI không làm biến mất giới hạn của process death. **ViewModel và controller đều sống trong RAM**; khi tiến trình bị kết thúc, chúng không còn.

Không dựa duy nhất vào `onDestroy()`, `onDisappear` hoặc `deinit` để ghi dữ liệu quan trọng. Chúng không được đảm bảo chạy trên mọi đường hệ thống dừng ứng dụng. Nếu biểu mẫu dài cần bảo toàn, triển khai **autosave theo chính sách rõ** với trạng thái commit, debounce/throttle có kiểm soát và kiểm thử khi ứng dụng bị dừng đột ngột.

### 14.3. Resize và đa cửa sổ

Trên Android tablet/iPad, app có thể đổi từ form rộng sang hẹp trong lúc bàn phím đang hiện. Nguồn dữ liệu nhập không nên sống riêng trong nhánh layout rộng hoặc hẹp:

```text
FormOwner:
    code, quantityText, note, validation, saveState

WideLayout(FormOwner)  <---- resize ----> CompactLayout(FormOwner)
        cùng một bản nháp và ID
```

Hai cửa sổ khác nhau có thể có **focus và vị trí cuộn khác nhau** nhưng cùng đọc dữ liệu đã commit từ repository. Nếu cả hai mở chỉnh sửa cùng một phiếu, cần chính sách xung đột/version chứ không dùng một global `currentlyFocusedField` cho mọi scene.

## 15. Luồng ngoại tuyến và công việc nền không được phụ thuộc IME

Trong ứng dụng kiểm kê, người dùng có thể bấm Lưu ngay khi mất mạng. Bàn phím có đang hiện hay không **không quyết định dữ liệu đã được lưu**. Hợp đồng rõ ràng:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Biểu mẫu và Focus Owner
    participant VM as Editor Model
    participant DB as Local DB + Outbox
    participant BG as Sync Service
    participant API as Backend
    U->>UI: Nhập mã, số lượng, bấm Lưu
    UI->>VM: Save(snapshot draft)
    VM->>VM: Validate
    alt Input lỗi
        VM-->>UI: InvalidField
        UI-->>U: Focus + cuộn tới lỗi
    else Input hợp lệ
        VM->>DB: Transaction: phiếu + operationID
        DB-->>VM: Commit thành công
        VM-->>UI: SavedLocally(formID)
        UI-->>U: Đã lưu trên thiết bị; chờ đồng bộ
    end
    Note over UI,DB: Người dùng có thể đóng màn hình; phiếu vẫn còn
    BG->>DB: Đọc pending theo điều kiện OS
    BG->>API: Gửi operationID ổn định
    API-->>BG: ACK hoặc lỗi
    BG->>DB: Synced / Pending / Conflict
```

Đây là sơ đồ **nghiệp vụ**, không quy định chính xác thời điểm background scheduler chạy. Android `WorkManager` và iOS `BGTaskScheduler`/background transfer phù hợp có điều kiện và giới hạn; không hứa một lần bấm Next hay Done sẽ khởi chạy đồng bộ ngay trong nền.

### 15.1. Những trạng thái không nên gộp

| Sự thật | UI đúng | Không nên làm |
|---|---|---|
| Input sai | “Số lượng phải lớn hơn 0”; focus/reveal lỗi | Báo “Lỗi mạng” |
| Phiếu chưa commit vì storage lỗi | “Chưa lưu được trên thiết bị” | Xóa mọi trường |
| Phiếu và outbox đã commit | “Đã lưu trên thiết bị — Chờ đồng bộ” | Báo “Đã đồng bộ” |
| Server ACK | “Đã đồng bộ” | Phát sinh form ID khác khi hiển thị |
| Server conflict | “Cần giải quyết xung đột” | Ghi đè im lặng |

Một task lưu cục bộ không nên bị hủy **chỉ vì bàn phím biến mất hoặc view cuộn**. Nếu màn hình đóng trong lúc transaction đang chạy, owner/use case cần có chính sách xử lý completion/cancellation và khả năng khôi phục trạng thái từ DB. Với retry lên server, dùng outbox và **operation ID ổn định**; backend cần hỗ trợ idempotency để tránh tạo trùng khi ACK bị mất.

## 16. Bàn phím phần cứng, autofill, bộ gõ và trợ năng

### 16.1. Bàn phím phần cứng và thiết bị quét mã

Một nhân viên kho có thể gắn máy quét mã vạch dạng **keyboard wedge**. Khi quét, thiết bị gửi chuỗi ký tự và có thể gửi Enter/Tab sau mã. App cần quyết định:

- Mã được chèn vào **trường nào** khi scanner hoạt động?
- Enter có nghĩa hoàn tất mã, chuyển sang số lượng hay gửi cả phiếu?
- Khi quét lặp hoặc thiết bị gửi ký tự nhanh, có validation/paste an toàn?
- Nếu focus bị rơi khỏi ô mã hàng, có cách phục hồi hoặc hướng dẫn người dùng không?
- Có cần một chế độ “quét liên tục” khác form nhập thủ công hay không?

Đừng tự gán mọi Enter thành `Save`. Enter có thể là kết thúc chuỗi quét hoặc xác nhận composition của IME. Thiết kế hành vi riêng cho scanner và kiểm thử với thiết bị thực.

### 16.2. Autofill và dữ liệu nhạy cảm

Các trường email, tên, địa chỉ, mật khẩu hoặc OTP có thể tương tác với **Autofill** của nền tảng. Sử dụng content type/hints phù hợp, không vô hiệu hóa autofill toàn ứng dụng chỉ để tránh một bug cục bộ. Riêng mật khẩu:

- Sử dụng secure input của OS và cơ chế bảo mật phù hợp.
- Không log text đang nhập, password hay OTP.
- Không dùng `@AppStorage`/plain preferences để lưu bí mật.
- Không đọc clipboard liên tục hoặc gửi field value trong analytics.
- Kiểm tra trạng thái focus/keyboard khi chuyển sang trình quản lý mật khẩu hoặc biểu mẫu xác thực hệ thống.

### 16.3. TalkBack và VoiceOver

Khi báo lỗi, người dùng dùng screen reader cần nghe **trường nào sai và sửa thế nào**. Thiết kế:

- Nhãn trường luôn có ý nghĩa độc lập với placeholder.
- Thông điệp lỗi được đặt gần field và có thể được đọc.
- Thứ tự traversal hợp lý với thứ tự hiển thị sau reflow.
- Khi focus chuyển vì validation, screen reader không bị giật giữa nhiều vùng.
- Thay đổi trạng thái quan trọng có thể được thông báo bằng cơ chế accessibility announcement/live region phù hợp, nhưng không lặp vô hạn.
- Nút Lưu và nút Xong/trường tiếp có mô tả rõ, không chỉ là icon.

**Không đồng nhất accessibility focus với input focus.** Một chương trình `focusRequester.requestFocus()` có thể làm bàn phím hiện nhưng không tự đảm bảo TalkBack đọc đúng lỗi; trên iOS, `becomeFirstResponder` cũng không thay thế việc quản lý VoiceOver focus khi cần.

### 16.4. Dynamic Type và font scale

Ở cỡ chữ lớn, nhãn lỗi có thể dài nhiều dòng. Giao diện phải:

1. Cho phép label/error tăng chiều cao, không ép `height=24` tùy tiện.
2. Cung cấp vùng cuộn đủ linh hoạt.
3. Không đẩy nút Done/Lưu ra ngoài mà không có đường truy cập.
4. Giữ kích thước tương tác phù hợp; các hướng dẫn phổ biến thường dùng khoảng **48dp Android** và **44pt iOS** làm tham chiếu.
5. Kiểm thử cả thông điệp lỗi dài bằng tiếng Việt và các ngôn ngữ mà ứng dụng thực sự hỗ trợ.

## 17. Các lỗi thường gặp và cách sửa

| Sai lầm | Biểu hiện | Cách sửa |
|---|---|---|
| Gán focus vào một trường chưa render | Focus không đổi hoặc chạy sai khi điều hướng | Chờ field xuất hiện, kiểm tra owner/identity |
| Tạo `FocusRequester()` ở mỗi recomposition | Next đôi lúc không hoạt động | `remember` requester theo đúng scope |
| Dùng ba boolean focus có thể cùng true | Con trỏ nhảy không ổn định | Enum field + một nguồn focus |
| Xem Next/Done là nút luôn có trên IME | Không thể hoàn tất khi dùng numeric keyboard | Có toolbar/nút Lưu/Xong hữu hình |
| Kích hoạt cuộn ở mọi ký tự gõ | Màn hình nhảy, mất caret | Cuộn khi focus/lỗi thay đổi thực sự |
| Chỉ focus lỗi nhưng không cuộn | TextField vẫn bị bàn phím che | Focus + bring into view vùng field/error |
| Lấy chiều cao keyboard cố định | Split-screen/iPad floating keyboard bị sai | Insets/layout guide và geometry thực |
| Cộng IME inset ở cả root và child | Form có khoảng trắng đáy quá lớn | Xác định owner của insets, áp một lần |
| Tăng padding theo padding hiện tại mỗi callback | Padding phình dần | Giữ baseline và tính lại từ inset mới |
| Ghim hai bottom constraints required trong UIKit | Auto Layout unsatisfiable | Chọn/điều phối một constraint đáy |
| Lấy frame keyboard theo screen rồi dùng trực tiếp | Cuộn sai vị trí trên iPad hoặc sheet | Convert tọa độ, tính giao nhau đúng |
| Đặt `singleLine` cho ghi chú dài | Không thể xuống dòng | Dùng multi-line editor và lối thoát rõ |
| Chỉ validate bằng keyboardType.number | Paste và input ngoại lệ vượt qua | Domain/use case validation |
| Nhận Next rồi tự bấm Lưu | Tạo phiếu ngoài ý muốn khi scan hoặc Enter | Next chỉ chuyển trường; Save là hành động riêng |
| Clear focus cũng xóa text | Mất form khi ẩn bàn phím | Tách focus khỏi dữ liệu |
| Lưu form duy nhất trong một TextField/View | Process death làm mất dữ liệu | Saved UI state nhỏ + autosave/DB theo yêu cầu |
| Xuất lỗi kỹ thuật vào field | Lộ thông tin hoặc khó hiểu | Mapping thông điệp an toàn, bản địa hóa |
| Callback sau khi view đóng vẫn request focus | Modal xuất hiện bất ngờ, crash | Hủy task/observer, kiểm tra owner còn hoạt động |
| Screen reader chỉ nghe “Không hợp lệ” | Người dùng không biết trường nào sai | Label + lỗi cụ thể + navigation trợ năng |
| Nút Lưu nằm sau keyboard không thể chạm | Form không hoàn tất được | Scroll/keyboard guide/focus actions |
| Resize tạo lại toàn bộ form model | Mất draft và focus mỗi lần đổi kích thước | Hoist state ra ngoài nhánh layout |

## 18. Ma trận kiểm thử từ hàm thuần tới thiết bị thật

### 18.1. Các ca kiểm thử cần có

| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| INPUT-01 | Android Compose: Mã hàng → Next | Focus chuyển đúng sang Số lượng |
| INPUT-02 | Android Compose: Số lượng → Next | Focus chuyển tới Ghi chú nếu IME gửi Next |
| INPUT-03 | Android Compose: Done ở trường cuối | Kết thúc chỉnh sửa theo UX, không tự lưu |
| INPUT-04 | Bàn phím số không có Next/Done | Có cách chuyển/hoàn tất qua UI hữu hình |
| INPUT-05 | Nhấn Lưu khi mã trống | Hiện lỗi cụ thể, focus và cuộn tới Mã hàng |
| INPUT-06 | Nhấn Lưu khi số lượng bằng 0 | Không ghi DB; focus và lộ rõ lỗi Số lượng |
| INPUT-07 | Nhập số lượng hợp lệ bằng paste | Validation đúng, không phụ thuộc keyboardType |
| INPUT-08 | Gõ tiếng Việt/CJK có composition | Không bị cắt/gỡ ký tự khi đang nhập |
| INPUT-09 | Android edge-to-edge/gesture navigation | IME insets không che trường hoặc tạo double padding |
| INPUT-10 | Android Views: listener IME Next | Không nuốt phím/đổi focus ngoài ý muốn |
| INPUT-11 | Android phone ngang, keyboard đang hiện | Trường focus và nút hoàn tất vẫn truy cập được |
| INPUT-12 | Android tablet chia đôi màn hình | Content reflow/scroll đúng khi viewport nhỏ |
| INPUT-13 | Android Activity recreate trong lúc nhập | Giá trị cần giữ còn, không tự lưu thêm phiếu |
| INPUT-14 | Android process death sau khi đã lưu offline | Phiếu/outbox còn trong DB |
| INPUT-15 | iOS SwiftUI: `@FocusState` Next | Mã hàng → Số lượng đúng |
| INPUT-16 | iOS number pad + keyboard toolbar | Có nút Xong hoặc đường điều hướng khả dụng |
| INPUT-17 | iOS UIKit: `textFieldShouldReturn` | First responder chuyển đúng và không nhân callback |
| INPUT-18 | UIKit keyboardLayoutGuide với bàn phím docked | ScrollView không bị bàn phím che |
| INPUT-19 | iPad floating/hardware keyboard | Insets/scroll không tạo khoảng trắng vô lý |
| INPUT-20 | iPad resize hoặc hai scene | Draft/selection riêng theo scene, dữ liệu chung nhất quán |
| INPUT-21 | Dynamic Type/font scale rất lớn | Label lỗi xuống dòng, nút còn truy cập được |
| INPUT-22 | TalkBack/VoiceOver duyệt form | Nhãn, lỗi, focus và thứ tự đọc rõ ràng |
| INPUT-23 | Trường nhập có máy quét gửi Enter | Không tự ghi phiếu trùng, focus đúng theo scanner mode |
| INPUT-24 | Save DB thất bại | Giữ draft, báo chưa lưu, cho retry |
| INPUT-25 | Save offline thành công nhưng chưa đồng bộ | Hiện “Đã lưu trên thiết bị — Chờ đồng bộ” |
| INPUT-26 | ACK backend bị mất và sync retry | Operation ID không đổi, server không tạo phiếu trùng |
| INPUT-27 | Chuyển foreground/background khi đang focus | Không yêu cầu focus/callback tới màn đã kết thúc |
| INPUT-28 | Thay ngôn ngữ và chuỗi lỗi dài | Input/form cuộn và labels không bị cắt |

### 18.2. Unit test validation và thứ tự trường

```kotlin
fun nextInputField(field: InputField): InputField? = when (field) {
    InputField.CODE -> InputField.QUANTITY
    InputField.QUANTITY -> InputField.NOTE
    InputField.NOTE -> null
}

@Test
fun nextField_orderIsStable() {
    assertEquals(InputField.QUANTITY, nextInputField(InputField.CODE))
    assertEquals(InputField.NOTE, nextInputField(InputField.QUANTITY))
    assertNull(nextInputField(InputField.NOTE))
}

@Test
fun firstInvalidField_prioritizesCodeThenQuantity() {
    assertEquals(
        InputField.CODE,
        firstInvalidField(DraftFields("", "0", "ghi chú"))
    )
    assertEquals(
        InputField.QUANTITY,
        firstInvalidField(DraftFields("SP-001", "0", ""))
    )
    assertNull(
        firstInvalidField(DraftFields("SP-001", "12", ""))
    )
}
```

Mẫu dùng `@Test`/assertions từ JUnit với import tương ứng và các kiểu đã định nghĩa ở mục 13. Nó chứng minh **thứ tự logic** và validation, chưa chứng minh focus thật hoặc bàn phím thật. Phải thêm UI/instrumentation tests.

### 18.3. UI automation với focus

Ví dụ thao tác Compose UI test ở mức ý tưởng:

```kotlin
// Trong một test có ComposeTestRule và màn InventoryInputForm:
composeTestRule.onNodeWithText("Mã hàng")
    .performTextInput("SP-001")
composeTestRule.onNodeWithText("Mã hàng")
    .performImeAction()
composeTestRule.onNodeWithText("Số lượng")
    .assertIsFocused()
```

Các import Compose testing và cơ chế matching semantics tùy component; `onNodeWithText` đôi khi match **label node** không phải editable node, nên test thật có thể cần `onNodeWithTag`/semantics phù hợp. Ví dụ minh họa điều cần xác nhận: **trường tiếp theo thực sự nhận focus**, không chỉ callback đã được gọi.

Với XCTest UI trên iOS, có thể dùng `accessibilityIdentifier` cho text fields rồi xác nhận nhập liệu, chuyển first responder và tiếp cận nút Done/Lưu. Tự động hóa bàn phím ảo không thể thay thế hoàn toàn thử **bàn phím phần cứng** và VoiceOver trên thiết bị thật.

### 18.4. Kiểm thử keyboard + resize

Quy trình khuyến nghị:

1. Nhập mã hàng, số lượng và ghi chú dài bằng một bản thử có dữ liệu không nhạy cảm.
2. Khi ô Số lượng đang focus, **xoay điện thoại** hoặc thu hẹp cửa sổ tablet.
3. Xác minh text không đổi, caret/focus có hành vi hợp lý, field và error vẫn được thấy hoặc cuộn tới.
4. Nhấn Next/Done và thử **Tab/Enter với bàn phím phần cứng** nếu thiết bị hỗ trợ.
5. Bật cỡ chữ lớn, mở bàn phím, cố gắng tới nút Lưu bằng touch và screen reader.
6. Lưu khi offline, đóng màn và mở lại; dữ liệu đã commit phải còn dù focus không được khôi phục.
7. Thử process death và force-stop/force-quit **riêng biệt**, không giả định mọi loại kết thúc có cùng saved-state restoration.

Đo trên thiết bị, ghi rõ model, OS version, target SDK, navigation mode, IME, locale, font scale, kích thước cửa sổ và cách bật bàn phím. Khi báo lỗi “nút bị che”, cần có **ảnh, bounds/insets và các bước focus** để nhóm tái hiện.

## 19. Bài thực hành: sửa biểu mẫu bị bàn phím che

### Đề bài

Ứng dụng **Kiểm Kê Nhanh** chạy trên Android và iOS. Nhân viên nhập mã hàng, số lượng, vị trí kệ, ghi chú rồi bấm Lưu. Dữ liệu cần được ghi **trên máy trước**; khi mất mạng, phiếu vẫn có thể xem và sẽ đồng bộ sau.

Nhóm phát triển hiện có những đoạn mã sau:

```kotlin
// Android Compose: ví dụ sai về ý định.
@Composable
fun BrokenForm() {
    var code by remember { mutableStateOf("") }
    var quantity by remember { mutableStateOf("") }
    Column(Modifier.fillMaxSize()) {
        OutlinedTextField(value = code, onValueChange = { code = it })
        OutlinedTextField(
            value = quantity,
            onValueChange = { quantity = it }
        )
        Button(onClick = { upload(code, quantity) }) {
            Text("Đã lưu")
        }
    }
}
```

```swift
// UIKit: ví dụ sai về bố cục.
override func viewDidLoad() {
    super.viewDidLoad()
    codeField.frame = CGRect(x: 20, y: 100, width: 300, height: 42)
    quantityField.frame = CGRect(x: 20, y: 170, width: 300, height: 42)
    saveButton.frame = CGRect(x: 20, y: 620, width: 300, height: 42)
}
```

`upload`, `codeField`, `quantityField`, `saveButton` và context controller là các phần **minh họa**, không phải implementation hoàn chỉnh. Nhóm quan sát các lỗi:

- Khi bàn phím mở trên điện thoại ngang, nút Lưu bị che; lỗi validation ở cuối form không thấy.
- Người dùng bấm Next trên trường Mã hàng nhưng focus không chuyển; với bàn phím số iOS, không thấy Done.
- Xoay Android làm nội dung nhập mất; đổi kích thước cửa sổ iPad làm focus nhảy.
- TalkBack/VoiceOver chỉ đọc “Không hợp lệ”, không nói trường nào sai.
- Một callback bàn phím cộng thêm padding mỗi lần, khiến form có khoảng trắng lớn dần.
- Người dùng bấm Lưu khi offline; UI đổi sang “Đã lưu”, nhưng đóng app rồi mở lại không có phiếu.
- Máy quét bàn phím gửi Enter và đôi lúc tạo phiếu trùng.

Hãy thực hiện:

1. Phân biệt **trạng thái focus**, **nội dung field**, **viewport** và **sự thật dữ liệu đã lưu** trong ứng dụng này.
2. Vẽ thứ tự `Code → Quantity → Location → Note`; quy định Next/Done/Enter/Tab và đường thao tác khi bàn phím số không có Next.
3. Sửa Compose bằng `FocusRequester`, `KeyboardActions`, `rememberScrollState`, `imePadding` và chỉ dùng `BringIntoViewRequester` khi thực sự cần.
4. Thiết kế Android Views bằng `ScrollView`, `EditText` và insets tính từ `WindowInsetsCompat`; chỉ ra cách tránh cộng dồn padding.
5. Thiết kế SwiftUI bằng `@FocusState`, `.submitLabel`, keyboard toolbar và một vùng form có thể cuộn.
6. Thiết kế UIKit với `UITextFieldDelegate`, `UIScrollView.contentLayoutGuide`, `frameLayoutGuide`, `UIKeyboardLayoutGuide` hoặc phương án tương thích iOS cũ.
7. Khi số lượng không hợp lệ, nêu cách focus **chỉ một trường lỗi**, cuộn tới **field + thông điệp** và không tạo vòng focus–scroll lặp.
8. Tách bản nháp khỏi state nhánh layout; nêu dữ liệu nào cần saved state nhỏ và dữ liệu nào phải auto-save bền vững.
9. Thay `upload` trực tiếp bằng transaction **phiếu + outbox**, phân biệt SavedLocally và Synced; xử lý mất ACK bằng operation ID ổn định.
10. Thiết kế **ba unit tests, ba integration tests và sáu device/UI tests**, trong đó có numeric keyboard iOS, split-screen Android, font rất lớn, hardware keyboard và screen reader.

### Gợi ý tự đối chiếu

**Các lỗi nổi bật:** hai TextField không có IME actions hay focus owner; Column không có scroll/IME insets; state lưu trong `remember` cục bộ không đáp ứng recreation; frame cứng không phản ánh viewport; thiếu keyboard toolbar; lỗi validation thiếu ngữ cảnh; cập nhật padding từ giá trị đã tăng; HTTP trực tiếp không có transaction/offline outbox; nút ghi “Đã lưu” trước khi có commit; Enter của scanner không được phân biệt với Save.

**Cấu trúc đề xuất:**

```text
InventoryEditorOwner:
    code, quantityText, location, note, validation, saveState
    firstInvalidField()
    onSave -> SaveInventoryUseCase

Android/iOS adaptive form:
    focus field enum / focus requester / first responder
    Next/Done + hardware keyboard traversal
    keyboard insets + scroll/bring into view
    errors cạnh field + accessibility

Repository:
    transaction { form + outbox(operationID) }
    đọc phiếu đã lưu theo ID khi màn hình mở lại

Sync service:
    gửi pending với operationID ổn định khi OS cho phép
    backend xử lý idempotency
```

**Kiểm thử gợi ý:** unit tests cho thứ tự trường, validation và snapshot trước Save; integration tests cho transaction nguyên tử, lỗi storage và ACK mất; UI/device tests cho Compose Next/Done, iOS number pad toolbar, Android split-screen/rotation, iPad keyboard nổi, font lớn/VoiceOver/TalkBack, máy quét phím và process death sau khi đã commit. Nếu lỗi chỉ xảy ra trên một IME, ghi rõ loại IME thay vì suy rằng API focus của mọi bàn phím giống nhau.

## 20. Checklist trước khi phát hành

1. **Source of truth rõ:** giá trị field thuộc ViewModel/screen owner hay một bản nháp được lưu bền vững, không phụ thuộc trạng thái con trỏ?
2. **Thứ tự trường có chủ đích:** Next/Done/Return/Tab và nhánh tùy chọn được mô tả, không chỉ giao cho mặc định của IME?
3. **Có đường thao tác thay thế:** người dùng với number pad, bàn phím phần cứng hoặc trợ năng vẫn lưu/hoàn tất được?
4. **Focus đúng scope:** không request focus cho field chưa render, không tự mở bàn phím mọi lần vào app hoặc sau process death?
5. **Keyboard insets có một owner:** không cộng double padding hay dùng chiều cao keyboard cứng?
6. **Form cuộn được:** field, label và thông điệp lỗi vẫn thấy hoặc tới được sau khi bàn phím mở/resize?
7. **Không scroll loop:** cuộn khi chuyển focus/lỗi có ý nghĩa, không chạy trên mọi ký tự/recomposition?
8. **Validation độc lập IME:** paste, hardware keyboard, scanner, autofill và phần mềm đều qua use case?
9. **Accessibility được kiểm tra:** nhãn trường, lỗi cụ thể, thứ tự đọc, vùng chạm và cỡ chữ lớn?
10. **Lifecycle được xử lý:** xoay/split-screen không xóa dữ liệu; callback cũ không focus vào view đã đóng?
11. **Thông điệp lưu chính xác:** chỉ nói SavedLocally sau transaction; chưa ACK thì vẫn PendingSync?
12. **Đã test thật:** ít nhất một Android IME, bàn phím số iOS, hardware keyboard nếu hỗ trợ, thiết bị nhỏ/ngang, iPad/tablet đa nhiệm, screen reader và mạng offline?

**Điểm cần nhớ:** **Focus** xác định nơi người dùng đang nhập, **IME action** đề nghị cách chuyển trường, còn **scroll và insets** bảo đảm vùng nhập vẫn tiếp cận được khi bàn phím thay đổi không gian hiển thị. Chúng là các trách nhiệm giao diện khác nhau, không phải cơ chế lưu dữ liệu. Khi kết hợp đúng owner của form, điều hướng focus rõ ràng, kiểm thử bàn phím thật và repository bền vững, ứng dụng Android/iOS có thể xử lý biểu mẫu dài mà không che khuất thao tác, không làm mất bản nháp và không báo lưu thành công trước khi dữ liệu thực sự được commit.

