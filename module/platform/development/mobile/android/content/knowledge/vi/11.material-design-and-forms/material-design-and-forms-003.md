# Xử lý nhập tiêu đề, nội dung và kiểm tra dữ liệu ghi chú

Một ứng dụng ghi chú Android có thể có biểu mẫu rất đơn giản: ô **Tiêu đề**, ô **Nội dung** và nút **Lưu ghi chú**. Tuy nhiên, để biểu mẫu hoạt động đáng tin cậy, ứng dụng phải xử lý nhiều tình huống: người dùng chưa nhập tiêu đề, chỉ gõ dấu cách, nhập nội dung quá dài, bấm Lưu nhiều lần, mất kết nối hoặc gặp lỗi khi ghi dữ liệu.

Trong chương **Material và biểu mẫu** thuộc lộ trình **ANDROID_APPLICATION_DEVELOPMENT**, bài này hướng dẫn triển khai biểu mẫu bằng **Kotlin, Jetpack Compose và Material 3**, quản lý dữ liệu bằng **ViewModel/StateFlow**, tách quy tắc kiểm tra dữ liệu khỏi giao diện và kết nối điểm lưu với repository. Khi dự án dùng **Room** để lưu ghi chú cục bộ, cách thiết kế này tiếp tục phù hợp cho ứng dụng offline-first, đồng bộ với máy chủ bằng WorkManager, kiểm thử và phát hành.

Mục tiêu là làm rõ ba việc khác nhau: **nhập dữ liệu**, **xác thực dữ liệu** và **lưu dữ liệu**. Một ô nhập đang hiển thị văn bản không chứng minh dữ liệu hợp lệ; một lần bấm nút Lưu cũng không đồng nghĩa bản ghi đã được lưu thành công.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Tạo biểu mẫu Compose với hai `OutlinedTextField` cho tiêu đề và nội dung.
2. Thiết kế UI theo nguyên tắc **state đi xuống, event đi lên** (state hoisting).
3. Định nghĩa và áp dụng quy tắc kiểm tra dữ liệu rõ ràng, gồm bắt buộc nhập, giới hạn chiều dài và xử lý khoảng trắng.
4. Hiển thị lỗi đúng trường thông qua `isError` và `supportingText` của Material 3.
5. Quản lý trạng thái **đang lưu, lưu thành công, lưu thất bại** trong ViewModel.
6. Tránh gửi nhiều yêu cầu lưu khi người dùng bấm nút liên tiếp.
7. Kết nối biểu mẫu với repository/Room bằng thao tác bất đồng bộ mà không truy cập cơ sở dữ liệu trong composable.
8. Viết kiểm thử đơn vị cho hàm validation và xây dựng ma trận kiểm thử UI/thiết bị.

**Kiến thức đầu vào:** Kotlin cơ bản, `@Composable`, `Modifier`, ViewModel, coroutine và khái niệm repository. Dự án đã cấu hình Compose và Material 3. Phần lưu Room là mở rộng có ví dụ riêng; bạn có thể dùng fake repository khi mới thực hành giao diện.

## 2. Phân tích yêu cầu biểu mẫu ghi chú

Giả sử một ứng dụng có tính năng tạo hoặc sửa ghi chú. Trong phạm vi bài học, đặt ra quy tắc minh họa:

| Trường | Bắt buộc? | Quy tắc | Ví dụ hợp lệ |
| --- | --- | --- | --- |
| **Tiêu đề** | Có | Sau khi bỏ khoảng trắng đầu/cuối, không được rỗng và tối đa **80** đơn vị độ dài Kotlin `String.length`. | `"Họp nhóm Android"` |
| **Nội dung** | Có | Sau khi bỏ khoảng trắng đầu/cuối, không được rỗng và tối đa **5.000** đơn vị độ dài Kotlin `String.length`. Được chứa xuống dòng. | `"Chuẩn bị bản demo Compose."` |
| **Hành động Lưu** | — | Chỉ gửi xuống repository khi hai trường hợp lệ và không có thao tác lưu khác đang chạy. | Nút “Lưu ghi chú” |
| **Thành công** | — | Chỉ thông báo đã lưu **sau khi thao tác repository hoàn tất thành công**. | `"Đã lưu trên thiết bị"` |
| **Thất bại** | — | Không đánh dấu lưu thành công; giữ nội dung để người dùng thử lại. | `"Không thể lưu ghi chú. Hãy thử lại."` |

**Đây là quy tắc của ví dụ**, không phải hạn mức chuẩn do Android hoặc Material Design áp đặt. Ứng dụng thật cần tự quyết định có bắt buộc nội dung hay không, giới hạn bao nhiêu, có cho phép ghi chú chỉ có tiêu đề không và dữ liệu được lưu ở đâu.

Quy tắc “tối đa 80/5.000” sử dụng `String.length` để minh họa, nên tính theo **đơn vị UTF-16**, không nhất thiết trùng số ký tự mà người dùng nhìn thấy. Chẳng hạn một số emoji dùng nhiều hơn một đơn vị. Với yêu cầu sản phẩm về số ký tự hiển thị, cần thiết kế cách đếm code point hoặc grapheme cluster phù hợp và kiểm thử Unicode.

### 2.1. Những tình huống cần xử lý

- Người dùng chưa nhập gì rồi bấm Lưu.
- Chỉ nhập dấu cách hoặc xuống dòng.
- Nhập tiêu đề rất dài và nội dung nhiều dòng.
- Gõ sai, bấm Lưu thấy lỗi, sau đó sửa lại.
- Bấm Lưu hai lần gần nhau.
- Lưu vào cơ sở dữ liệu thất bại tạm thời.
- Xoay màn hình hoặc rời màn hình khi đang soạn.
- Sau khi lưu, người dùng sửa thêm nội dung.
- Người dùng làm việc không có mạng, nhưng vẫn cần lưu ghi chú vào Room.

**Một quy tắc UX quan trọng:** Không nên tự động báo “Tiêu đề bắt buộc” ngay khi người dùng vừa mở một biểu mẫu rỗng nếu họ chưa tương tác. Trong ví dụ, ta chỉ bật hiển thị lỗi khi người dùng **đã thử Lưu**; sau đó lỗi được tính lại khi họ sửa từng trường.

## 3. Kiến trúc: trạng thái và sự kiện đi theo hướng nào?

Một thiết kế thuận tiện cho Compose là:

```mermaid
flowchart TD
    A["Người dùng nhập tiêu đề/nội dung"] --> B["NoteEditorContent: onValueChange"]
    B --> C["NoteEditorViewModel"]
    C --> D["MutableStateFlow<NoteEditorUiState>"]
    D --> E["Compose quan sát và hiển thị UI"]
    E --> F["Người dùng nhấn Lưu"]
    F --> G["ViewModel gọi hàm validate thuần Kotlin"]
    G --> H{"Hợp lệ?"}
    H -- "Không" --> D
    H -- "Có" --> I["Repository.save"]
    I --> J["Room / lưu bền vững"]
    J --> D
```

Vai trò của từng lớp:

| Thành phần | Sở hữu trách nhiệm | Không nên làm |
| --- | --- | --- |
| **Composable trình bày** | Hiển thị field, nhãn, lỗi, trạng thái nút và gọi callback. | Tự truy vấn Room hoặc sở hữu quy tắc lưu dữ liệu. |
| **ViewModel** | Giữ nội dung đang nhập, nhận event, chạy validation, gọi repository, phát trạng thái. | Giữ trực tiếp `Activity`, `NavController` hoặc làm I/O blocking trên main thread. |
| **Hàm validation** | Nhận dữ liệu đầu vào và trả kết quả hợp lệ/lỗi, không có side effect. | Hiển thị Toast hay ghi database. |
| **Repository** | Thực thi thao tác lưu, che giấu chi tiết nguồn dữ liệu. | Quyết định màu viền, nội dung composable hoặc focus của bàn phím. |
| **Room** | Lưu bản ghi trong cơ sở dữ liệu cục bộ và cung cấp DAO. | Thay thế toàn bộ kiểm tra đầu vào mang tính sản phẩm. |

Sự phân chia này cho phép viết **unit test** validation không cần Android và tạo **Compose Preview** với dữ liệu mẫu mà không khởi tạo ViewModel hay database.

## 4. Tạo mô hình dữ liệu nhập và kết quả validation

Bắt đầu bằng các kiểu dữ liệu Kotlin độc lập với Compose. Đặt trong lớp hoặc tệp thuộc tầng UI/domain thích hợp theo cấu trúc dự án.

```kotlin
const val MAX_NOTE_TITLE_LENGTH = 80
const val MAX_NOTE_BODY_LENGTH = 5_000

data class NoteDraft(
    val id: String,
    val title: String,
    val body: String
)

data class NoteValidation(
    val normalizedTitle: String,
    val normalizedBody: String,
    val titleError: String?,
    val bodyError: String?
) {
    val isValid: Boolean
        get() = titleError == null && bodyError == null
}

fun validateNote(
    rawTitle: String,
    rawBody: String
): NoteValidation {
    val title = rawTitle.trim()
    val body = rawBody.trim()

    val titleError = when {
        title.isEmpty() -> "Vui lòng nhập tiêu đề."
        title.length > MAX_NOTE_TITLE_LENGTH ->
            "Tiêu đề không được vượt quá 80 ký tự."
        else -> null
    }

    val bodyError = when {
        body.isEmpty() -> "Vui lòng nhập nội dung."
        body.length > MAX_NOTE_BODY_LENGTH ->
            "Nội dung không được vượt quá 5.000 ký tự."
        else -> null
    }

    return NoteValidation(
        normalizedTitle = title,
        normalizedBody = body,
        titleError = titleError,
        bodyError = bodyError
    )
}
```

Hàm `validateNote` là **pure function**: cùng đầu vào luôn cho cùng đầu ra, không thay đổi biến toàn cục và không phụ thuộc ViewModel, mạng hay Android SDK.

### 4.1. Vì sao cần chuẩn hóa?

Nếu chỉ kiểm tra `rawTitle.isNotEmpty()` thì `"    "` vẫn được coi là tiêu đề có dữ liệu. `trim()` bỏ các ký tự khoảng trắng ở **đầu và cuối** chuỗi theo quy tắc Kotlin, trong khi vẫn giữ các ký tự nằm **bên trong** nội dung.

| Giá trị người dùng nhập | Giá trị dùng để kiểm tra/lưu | Kết quả |
| --- | --- | --- |
| `""` | `""` | Tiêu đề bắt buộc → lỗi. |
| `"   "` | `""` | Tiêu đề bắt buộc → lỗi. |
| `"  Lịch họp  "` | `"Lịch họp"` | Hợp lệ nếu không vượt giới hạn. |
| `"Việc  cần làm"` | `"Việc  cần làm"` | Giữ khoảng trắng bên trong theo ví dụ. |
| `"\n\n"` ở ô nội dung | `""` | Nội dung bắt buộc → lỗi. |
| Nội dung nhiều dòng có chữ | Nội dung đã bỏ whitespace ở hai đầu | Hợp lệ trong giới hạn. |

**Điểm đánh đổi:** Với ghi chú có định dạng đặc biệt, khoảng trắng đầu dòng có thể mang ý nghĩa. Ví dụ dùng `trim()` để minh họa validation thông thường, nhưng sản phẩm hỗ trợ Markdown/code có thể chỉ dùng `isBlank()` để kiểm tra rỗng và **giữ nguyên raw body** khi lưu. Hãy thống nhất quy tắc chuẩn hóa trước khi đưa app tới người dùng.

### 4.2. Không nên chỉ kiểm tra ở giao diện

Nếu màn hình Compose có kiểm tra nhưng một luồng khác gọi repository trực tiếp, dữ liệu không hợp lệ vẫn có thể được ghi. Một hệ thống thực tế nên có quy tắc validation hoặc invariant tại **ranh giới nghiệp vụ phù hợp** và ràng buộc ở tầng lưu trữ/server theo nhu cầu.

Ví dụ: dữ liệu nhập phải hợp lệ trước khi gọi repository, nhưng server cũng cần kiểm tra lại các giới hạn nghiệp vụ; client không phải biện pháp bảo vệ duy nhất cho API.

## 5. Mô hình trạng thái ViewModel của biểu mẫu

Thay vì quản lý hai `mutableStateOf` rời rạc trong từng field rồi khó đồng bộ trạng thái lưu, ta dùng một state biểu diễn toàn bộ biểu mẫu.

```kotlin
data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val hasAttemptedSave: Boolean = false,
    val titleError: String? = null,
    val bodyError: String? = null,
    val isSaving: Boolean = false,
    val isSaved: Boolean = false,
    val saveError: String? = null
)
```

Ý nghĩa:

- `title`, `body`: giá trị **đang hiển thị** trong ô nhập.
- `hasAttemptedSave`: người dùng đã nhấn Lưu ít nhất một lần, từ đây có thể hiển thị lỗi theo từng trường.
- `titleError`, `bodyError`: thông điệp validation dành riêng cho field.
- `isSaving`: đang có thao tác repository chưa hoàn tất.
- `isSaved`: dữ liệu tương ứng đã được repository xác nhận lưu thành công.
- `saveError`: lỗi từ thao tác lưu, **khác** lỗi thiếu dữ liệu ở field.

Đây là ví dụ **state cho một biểu mẫu soạn ghi chú**. Khi mở một bản ghi đã tồn tại, ViewModel cần nạp tiêu đề/nội dung cũ trước khi cho phép ghi đè; có thể bổ sung `isLoading` và thông báo lỗi đọc dữ liệu. Bài minh họa trường hợp **tạo ghi chú mới** để làm rõ quá trình nhập và validation.

### 5.1. Vì sao không dùng một biến `hasError`?

Khi tiêu đề sai nhưng nội dung đúng, bạn cần viền đỏ đúng ô tiêu đề. Nếu chỉ có một Boolean `hasError`, UI phải tự đoán trường nào không hợp lệ.

Ngoài ra, **lỗi kiểm tra dữ liệu** và **lỗi ghi dữ liệu** có cách xử lý khác nhau. Một thông báo “Vui lòng nhập tiêu đề” giúp người dùng sửa field; lỗi “Không thể lưu trên thiết bị” có thể cần nút thử lại hoặc kiểm tra dung lượng/thiết bị.

## 6. ViewModel: xử lý thay đổi field, validation và lưu

Định nghĩa repository nhỏ để ViewModel không phụ thuộc trực tiếp Room DAO:

```kotlin
interface NoteRepository {
    suspend fun save(note: NoteDraft)
}
```

Hàm `save` nên hoàn tất bình thường **khi thao tác ghi đã thành công** hoặc ném lỗi/cancellation nếu không thành công. Nó không nên tự trả thành công ngay sau khi chỉ tạo một công việc bất đồng bộ chưa được xác nhận.

### 6.1. Một ViewModel mẫu

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val noteId: String,
    private val repository: NoteRepository
) : ViewModel() {

    private val _uiState = MutableStateFlow(NoteEditorUiState())
    val uiState: StateFlow<NoteEditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChanged(newTitle: String) {
        _uiState.update { current ->
            if (current.isSaving) return@update current

            val validation = validateNote(newTitle, current.body)
            current.copy(
                title = newTitle,
                titleError = if (current.hasAttemptedSave) {
                    validation.titleError
                } else null,
                isSaved = false,
                saveError = null
            )
        }
    }

    fun onBodyChanged(newBody: String) {
        _uiState.update { current ->
            if (current.isSaving) return@update current

            val validation = validateNote(current.title, newBody)
            current.copy(
                body = newBody,
                bodyError = if (current.hasAttemptedSave) {
                    validation.bodyError
                } else null,
                isSaved = false,
                saveError = null
            )
        }
    }

    fun save() {
        val current = _uiState.value
        if (current.isSaving || current.isSaved) return

        val validation = validateNote(current.title, current.body)

        if (!validation.isValid) {
            _uiState.update {
                it.copy(
                    hasAttemptedSave = true,
                    titleError = validation.titleError,
                    bodyError = validation.bodyError,
                    saveError = null,
                    isSaved = false
                )
            }
            return
        }

        // Đánh dấu đang lưu TRƯỚC khi khởi chạy coroutine,
        // tránh hai lần nhấn liên tiếp tạo hai tác vụ.
        _uiState.update {
            it.copy(
                hasAttemptedSave = true,
                titleError = null,
                bodyError = null,
                isSaving = true,
                isSaved = false,
                saveError = null
            )
        }

        viewModelScope.launch {
            try {
                repository.save(
                    NoteDraft(
                        id = noteId,
                        title = validation.normalizedTitle,
                        body = validation.normalizedBody
                    )
                )

                _uiState.update {
                    it.copy(
                        // Hiển thị đúng nội dung chuẩn hóa đã lưu.
                        title = validation.normalizedTitle,
                        body = validation.normalizedBody,
                        isSaving = false,
                        isSaved = true,
                        saveError = null
                    )
                }
            } catch (error: CancellationException) {
                _uiState.update { it.copy(isSaving = false) }
                throw error
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        isSaved = false,
                        saveError = "Không thể lưu ghi chú. Hãy thử lại."
                    )
                }
            }
        }
    }
}
```

Mẫu này cho phép người dùng sửa lại thông tin, sau đó gọi `save()` nhiều lần **theo những thay đổi mới**. Sau một lần lưu thành công, `isSaved = true`; khi người dùng thay tiêu đề hoặc nội dung, trạng thái này được đưa về `false`.

### 6.2. Các quyết định quan trọng trong ViewModel

**1. Kiểm tra dữ liệu tại thời điểm nhấn Lưu.** Nếu không hợp lệ, cập nhật lỗi và **không gọi repository**.

**2. Cập nhật `isSaving` trước khi `launch`.** Nếu đánh dấu đang lưu bên trong coroutine mà không chặn ở ngoài, hai cú nhấn rất sát nhau có thể cùng nhìn thấy `isSaving = false` và khởi tạo hai tác vụ.

**3. Vô hiệu hóa sửa field trong khi lưu.** Ví dụ chọn chính sách đơn giản để nội dung người dùng nhìn thấy không thay đổi trong lúc bản chụp đang được ghi. Với UI cần cho phép chỉnh sửa liên tục khi ghi, hãy dùng revision/snapshot và tuần tự hóa tác vụ để biết chính xác phiên bản nào đã commit.

**4. Giữ nội dung sau lỗi.** Khi repository ném lỗi, ViewModel chỉ cập nhật `saveError`, **không xóa `title`/`body`**. Người dùng có thể nhấn Lưu lần nữa.

**5. Đừng nuốt `CancellationException`.** Nếu scope bị hủy do vòng đời, cancellation phải được truyền tiếp. Không hiển thị thông báo lỗi lưu bình thường chỉ vì coroutine đã bị hủy.

**6. Không xem `isSaved` là event điều hướng một lần.** Ở đây `isSaved` là trạng thái UI hiển thị thông báo. Nếu sản phẩm muốn điều hướng sau lưu, nên dùng một cơ chế event/điều hướng rõ ràng, tránh điều hướng lặp lại khi màn hình được compose lần nữa.

### 6.3. Hạn chế của mẫu

Đây là mẫu dành cho **một màn hình, một ViewModel và một tiến trình tạo ghi chú**. Để dùng trong dự án có nhiều bản ghi, truyền một `noteId` ổn định từ tuyến điều hướng hoặc tạo id một lần rồi giữ trong state được phục hồi. Không tạo UUID mới **mỗi lần bấm Lưu**, vì thao tác thử lại có thể tạo bản ghi trùng.

Ngoài ra, ví dụ giả định `save()` được gọi từ luồng sự kiện UI chính và cập nhật state tuần tự trên main thread. Nếu nhiều coroutine/màn hình cùng có thể sửa một bản ghi, cần thiết kế quản lý phiên bản, tránh stale write ở repository. Cập nhật một Boolean trong ViewModel không thay thế cơ chế toàn vẹn dữ liệu ở tầng lưu.

## 7. Tạo biểu mẫu Material 3 bằng Jetpack Compose

Màn hình trình bày nên nhận toàn bộ state cùng các callback thay vì tự tạo ViewModel. Nhờ vậy bạn có thể xem **Preview**, viết Compose UI test và dùng fake data.

```kotlin
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusDirection
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorContent(
    state: NoteEditorUiState,
    onTitleChanged: (String) -> Unit,
    onBodyChanged: (String) -> Unit,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    val focusManager = LocalFocusManager.current

    Column(
        modifier = modifier
            .fillMaxSize()
            .imePadding()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(
            text = "Soạn ghi chú",
            style = MaterialTheme.typography.headlineSmall
        )

        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChanged,
            label = { Text("Tiêu đề") },
            placeholder = { Text("Ví dụ: Kế hoạch học Compose") },
            singleLine = true,
            enabled = !state.isSaving,
            isError = state.titleError != null,
            supportingText = {
                Text(
                    state.titleError
                        ?: "Bắt buộc; tối đa 80 đơn vị độ dài."
                )
            },
            keyboardOptions = KeyboardOptions(
                capitalization = KeyboardCapitalization.Sentences,
                imeAction = ImeAction.Next
            ),
            keyboardActions = KeyboardActions(
                onNext = {
                    focusManager.moveFocus(FocusDirection.Down)
                }
            ),
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChanged,
            label = { Text("Nội dung") },
            placeholder = {
                Text("Nhập nội dung ghi chú của bạn...")
            },
            minLines = 6,
            maxLines = 12,
            enabled = !state.isSaving,
            isError = state.bodyError != null,
            supportingText = {
                Text(
                    state.bodyError
                        ?: "Bắt buộc; tối đa 5.000 đơn vị độ dài."
                )
            },
            keyboardOptions = KeyboardOptions(
                capitalization = KeyboardCapitalization.Sentences,
                imeAction = ImeAction.Default
            ),
            modifier = Modifier.fillMaxWidth()
        )

        if (state.saveError != null) {
            Text(
                text = state.saveError,
                color = MaterialTheme.colorScheme.error
            )
        }

        if (state.isSaved) {
            Text("Đã lưu ghi chú trên thiết bị.")
        }

        Button(
            onClick = onSave,
            enabled = !state.isSaving && !state.isSaved
        ) {
            if (state.isSaving) {
                CircularProgressIndicator(
                    modifier = Modifier.size(20.dp),
                    strokeWidth = 2.dp
                )
            } else {
                Text("Lưu ghi chú")
            }
        }
    }
}
```

**Các điểm cần chú ý:**

- `value = state.title` và `onValueChange = onTitleChanged` tạo **controlled field**. Compose không âm thầm sở hữu bản sao dữ liệu trái với state của ViewModel.
- `label` vẫn giúp nhận biết trường khi người dùng bắt đầu gõ; `placeholder` chỉ gợi ý nội dung ví dụ.
- `singleLine = true` dành cho tiêu đề; nội dung hỗ trợ nhiều dòng và bàn phím nhập xuống dòng.
- `isError` bật cách hiển thị lỗi của Material 3; `supportingText` cung cấp thông báo **cụ thể**, không chỉ đổi màu viền.
- `imePadding()` và `verticalScroll(...)` giúp nội dung có thể cuộn khi bàn phím làm giảm vùng hiển thị, nhưng vẫn cần kiểm tra thiết bị thực tế.
- Trong lúc lưu, hai ô bị vô hiệu hóa và nút hiển thị tiến trình. Đây là **chính sách của ví dụ**, không phải yêu cầu bắt buộc của Material Design.
- Nút Lưu **không bị vô hiệu hóa chỉ vì đầu vào đang sai**: người dùng vẫn có thể bấm để thấy lỗi validation. Sau thành công, nút tạm vô hiệu đến khi người dùng chỉnh sửa.

### 7.1. Trạng thái lỗi xuất hiện khi nào?

Lần đầu mở form:

```text
title = ""
body = ""
hasAttemptedSave = false
titleError = null
bodyError = null
```

Màn hình hiển thị hai field rỗng cùng hướng dẫn ngắn, **chưa có lỗi đỏ**.

Sau khi nhấn Lưu:

```text
hasAttemptedSave = true
titleError = "Vui lòng nhập tiêu đề."
bodyError = "Vui lòng nhập nội dung."
```

Người dùng gõ tiêu đề hợp lệ; `onTitleChanged` tính lại lỗi tiêu đề và đặt `titleError = null`, trong khi lỗi nội dung vẫn còn cho đến khi nội dung hợp lệ. Tránh chỉ có một cờ lỗi chung rồi xóa hết thông báo khi người dùng sửa bất kỳ field nào.

### 7.2. Lỗi validation và lỗi repository phải tách biệt

Ví dụ:

- **“Vui lòng nhập tiêu đề.”** → sửa ngay tại ô Tiêu đề.
- **“Nội dung không được vượt quá 5.000 ký tự.”** → sửa ngay tại ô Nội dung.
- **“Không thể lưu ghi chú. Hãy thử lại.”** → dữ liệu có thể hợp lệ nhưng thao tác lưu thất bại; giữ dữ liệu và cho phép thử lại.

Nếu dùng một thông báo chung ở cuối trang cho cả ba loại lỗi, người dùng khó biết cần chỉnh trường nào.

## 8. Kết nối ViewModel với Compose theo vòng đời

Ở route/container, thu thập `StateFlow` bằng `collectAsStateWithLifecycle` rồi truyền trạng thái và event vào composable trình bày.

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorContent(
        state = state,
        onTitleChanged = viewModel::onTitleChanged,
        onBodyChanged = viewModel::onBodyChanged,
        onSave = viewModel::save
    )
}
```

Với ví dụ này, màn hình **không** tạo ViewModel trực tiếp mỗi lần recomposition. Bạn phải cung cấp ViewModel từ scope phù hợp qua `viewModel(factory = ...)` hoặc dependency injection trong ứng dụng thật, kèm `noteId` ổn định và một `NoteRepository` hoạt động.

`collectAsStateWithLifecycle` giúp việc thu thập Flow phù hợp vòng đời của composable. Nó **không tự lưu dữ liệu** và không biến ViewModel thành cơ sở dữ liệu. Nếu tiến trình bị hệ thống hủy, thông tin chưa được lưu bền vững vẫn có thể mất. Khi cần khôi phục bản nháp, hãy thiết kế tầng lưu Room/DataStore phù hợp và tải lại thông tin khi ViewModel mới được tạo.

### 8.1. Vì sao không lưu ngay trong `onValueChange`?

Cách dễ gây vấn đề:

```kotlin
OutlinedTextField(
    value = state.title,
    onValueChange = { text ->
        // Không gọi Room/API trực tiếp trong đây.
        // repository.save(...) sẽ trộn UI với I/O.
    }
)
```

`onValueChange` có thể được gọi rất nhiều lần. Nếu mỗi lần nhập chữ lại gửi request hoặc ghi file không có chính sách, việc theo dõi lỗi, thứ tự ghi và tác vụ đang chạy sẽ khó khăn.

Trong bài này, **nút Lưu** quyết định thời điểm ghi. Nếu sản phẩm yêu cầu **tự lưu**, hãy xây dựng pipeline/debounce trong ViewModel/repository, dùng chiến lược tuần tự hóa và hiển thị trạng thái đã lưu chính xác. Đừng thay đổi callback Compose thành một đoạn code I/O tùy tiện.

## 9. Preview biểu mẫu ở các trạng thái

Do `NoteEditorContent` chỉ nhận state và callback, bạn có thể tạo các Preview mà không cần Room, ViewModel hay kết nối mạng. Ví dụ:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(name = "Form - mới", showBackground = true)
@Composable
private fun NoteEditorEmptyPreview() {
    MaterialTheme {
        NoteEditorContent(
            state = NoteEditorUiState(),
            onTitleChanged = {},
            onBodyChanged = {},
            onSave = {}
        )
    }
}

@Preview(name = "Form - có lỗi", showBackground = true)
@Composable
private fun NoteEditorErrorPreview() {
    MaterialTheme {
        NoteEditorContent(
            state = NoteEditorUiState(
                title = "   ",
                body = "",
                hasAttemptedSave = true,
                titleError = "Vui lòng nhập tiêu đề.",
                bodyError = "Vui lòng nhập nội dung."
            ),
            onTitleChanged = {},
            onBodyChanged = {},
            onSave = {}
        )
    }
}

@Preview(name = "Form - đang lưu", showBackground = true)
@Composable
private fun NoteEditorSavingPreview() {
    MaterialTheme {
        NoteEditorContent(
            state = NoteEditorUiState(
                title = "Tổng kết tuần",
                body = "Đã hoàn thành màn hình Compose.",
                isSaving = true
            ),
            onTitleChanged = {},
            onBodyChanged = {},
            onSave = {}
        )
    }
}
```

Các callback `{}` chỉ để xem bố cục; nhấn nút trong Preview không chứng minh chức năng lưu hoạt động. Dùng Compose UI test hoặc thiết bị/emulator để kiểm tra hành vi thật.

Các trường hợp nên thử thêm: tiêu đề dài hơn 80 đơn vị, nội dung có nhiều đoạn, cỡ chữ lớn, chế độ tối, màn hình hẹp và thông báo lỗi rất dài. Với ứng dụng đa ngôn ngữ, nên dùng `stringResource` thay chuỗi cố định trong ví dụ.

## 10. Lưu vào Room: tách biệt UI và dữ liệu

Khi ứng dụng có nhu cầu lưu offline, `NoteRepository` có thể được triển khai bằng Room. Một ví dụ dữ liệu tối thiểu:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)
```

DAO tạo hoặc cập nhật bản ghi có cùng id:

```kotlin
import androidx.room.Dao
import androidx.room.Upsert

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

Repository triển khai:

```kotlin
class RoomNoteRepository(
    private val noteDao: NoteDao
) : NoteRepository {

    override suspend fun save(note: NoteDraft) {
        noteDao.upsert(
            NoteEntity(
                id = note.id,
                title = note.title,
                body = note.body,
                updatedAtMillis = System.currentTimeMillis()
            )
        )
    }
}
```

Khi `noteDao.upsert` hoàn tất bình thường, ViewModel mới chuyển trạng thái sang `isSaved = true`. Với Room, dữ liệu được ghi trong cơ sở dữ liệu cục bộ, không cần kết nối mạng để thực hiện thao tác này.

**Để ví dụ Room build được**, dự án còn phải có `@Database` kế thừa `RoomDatabase`, cấu hình dependency Room runtime, Room compiler qua KSP (hoặc cơ chế processor phù hợp phiên bản), tạo instance database và cung cấp DAO. Các đoạn mã trên tập trung vào ranh giới giữa **biểu mẫu** và **lưu dữ liệu**; không thay thế toàn bộ cấu hình Room.

### 10.1. Vì sao cần `id` ổn định?

Nếu lưu ghi chú mới bằng một id khác **mỗi lần bấm Lưu**, khi request đầu đã thành công nhưng UI chưa nhận được phản hồi, người dùng bấm lại có thể tạo hai bản ghi. Trong ví dụ, `NoteDraft.id` được cung cấp cho ViewModel và giữ ổn định trong suốt một lần soạn.

Với ứng dụng thật, hãy tạo id một lần khi bắt đầu tạo ghi chú hoặc khi lưu bản ghi lần đầu, sau đó giữ id qua các lần thử lại. Nếu cần hỗ trợ khôi phục sau process death, id và bản nháp cần được quản lý bằng cơ chế trạng thái/nguồn lưu phù hợp. `@Upsert` giúp cập nhật đúng bản ghi khi id không đổi.

### 10.2. Bản ghi đã lưu không đồng nghĩa với đã đồng bộ

Nếu sản phẩm còn đồng bộ ghi chú lên máy chủ:

```text
Người dùng nhấn Lưu
        ↓
ViewModel validate
        ↓
Repository ghi Room
        ↓
UI: "Đã lưu trên thiết bị"
        ↓
WorkManager / quy trình đồng bộ khi thích hợp
        ↓
Server xác nhận
        ↓
UI: "Đã đồng bộ" (nếu sản phẩm có trạng thái này)
```

Chỉ sau khi server xác nhận phiên bản dữ liệu tương ứng mới nên hiển thị “Đã đồng bộ”. Không gộp trạng thái lưu cục bộ và trạng thái đồng bộ máy chủ; nếu ngoại tuyến, Room vẫn giữ ghi chú nhưng server chưa có dữ liệu mới.

WorkManager hỗ trợ tác vụ nền bền vững khi điều kiện chạy phù hợp, **không phải** công cụ để kiểm tra tiêu đề rỗng hay kéo dài sự sống của ViewModel.

## 11. Xử lý việc sửa ghi chú đã tồn tại

Biểu mẫu tạo mới và sửa ghi chú dùng các field gần giống nhau nhưng có khác biệt quan trọng:

| Tạo mới | Chỉnh sửa |
| --- | --- |
| Trạng thái ban đầu rỗng. | Phải tải bản ghi hiện có theo id trước khi hiển thị/chỉnh sửa. |
| Lần lưu đầu tạo bản ghi. | Lần lưu cập nhật bản ghi với id cũ. |
| Có thể tạo id trước khi vào màn hình. | Id lấy từ route/navigation hoặc nguồn dữ liệu đang chọn. |
| Có thể báo “Đã tạo ghi chú”. | Có thể báo “Đã cập nhật ghi chú”. |

Khi sửa ghi chú, ViewModel nên có trạng thái **Loading** riêng, nạp dữ liệu cũ từ repository, rồi cho phép chỉnh sửa. Không tự động khởi tạo hai chuỗi rỗng và lưu chúng **trước khi** hoàn tất việc nạp dữ liệu cũ, vì điều đó có thể ghi đè nội dung của người dùng.

Nếu có nhiều màn hình hoặc thiết bị cùng sửa một ghi chú, chỉ dùng cùng `id` và `@Upsert` chưa giải quyết được việc ghi đè lẫn nhau. Cần thêm revision/version, kiểm tra xung đột hoặc chính sách merge phù hợp với sản phẩm.

### 11.1. Khi người dùng rời màn hình mà chưa Lưu

Một biểu mẫu giữ dữ liệu trong ViewModel có thể sống qua thay đổi cấu hình khi scope phù hợp, nhưng **không bảo đảm** giữ toàn bộ nội dung nếu tiến trình bị hủy. Nếu yêu cầu phục hồi bản nháp quan trọng, cần lưu bản nháp xuống Room hoặc nguồn bền vững với chính sách auto-save phù hợp.

Không nên đợi đến `onDestroy()` mới bắt đầu ghi dữ liệu; callback cuối vòng đời không phải cơ hội lưu đáng tin cậy trong mọi tình huống.

Một cách UX thường gặp là hiển thị hộp thoại khi người dùng có thay đổi chưa lưu và muốn rời màn hình. Điều đó là **bổ sung**, không thay thế việc lưu bền vững khi sản phẩm yêu cầu.

## 12. Các khía cạnh Material Design và khả năng tiếp cận

Biểu mẫu tốt không chỉ đúng về validation mà còn dễ dùng trên điện thoại thật.

### 12.1. Label, placeholder và supporting text

- **Label** nên nói rõ trường dữ liệu: “Tiêu đề”, “Nội dung”.
- **Placeholder** đưa ra gợi ý, không thay label. Khi người dùng nhập, placeholder biến mất.
- **Supporting text** giải thích giới hạn hoặc lỗi. Không chỉ dùng viền đỏ mà không có lời giải thích.
- **Nút Lưu** cần tên rõ ràng, không chỉ là icon mơ hồ.
- Trạng thái đang lưu cần có thông báo dễ hiểu; spinner một mình có thể chưa đủ cho người dùng công nghệ hỗ trợ.

Nội dung hướng dẫn như “Tối đa 80 đơn vị độ dài” khá kỹ thuật, phù hợp trong bài học. Khi phát hành, nên viết lại theo ngôn ngữ tự nhiên của người dùng, ví dụ “Tối đa 80 ký tự”, đồng thời lựa chọn phương pháp đếm tương ứng với lời hứa UI.

### 12.2. Focus và bàn phím

Trong ví dụ, tiêu đề dùng `ImeAction.Next` và gọi `moveFocus(FocusDirection.Down)` để chuyển sang nội dung. Nội dung cho phép xuống dòng nên không dùng hành vi **Done** gây mất thao tác nhập nhiều dòng.

Đừng ép ẩn bàn phím khi validation thất bại; người dùng cần sửa ngay tại field. Với biểu mẫu phức tạp, bạn có thể đưa focus tới trường lỗi đầu tiên sau khi nhấn Lưu, nhưng cần kiểm tra hành vi cuộn và TalkBack.

### 12.3. Trạng thái lỗi phải dễ nhận biết

`OutlinedTextField(isError = true)` cung cấp kiểu hiển thị lỗi theo Material 3. Tuy nhiên, khả năng tiếp cận còn phụ thuộc nội dung error, semantics và việc thông báo sự thay đổi trạng thái.

Nếu cần TalkBack đọc rõ lỗi, có thể dùng semantics thích hợp hoặc phần tử báo lỗi riêng được mô tả rõ. Không dựa vào **màu đỏ duy nhất** để truyền thông tin. Kiểm tra độ tương phản, cỡ chữ lớn, TalkBack và vùng chạm trên thiết bị.

### 12.4. Bố cục khi bàn phím mở

Khi bàn phím xuất hiện, chiều cao khả dụng giảm. `imePadding` và `verticalScroll` giúp biểu mẫu có thể cuộn, nhưng bạn vẫn phải kiểm tra:

- nút Lưu có đến được bằng cuộn không;
- supporting text dài có che nội dung không;
- ở fontScale lớn có bị cắt chữ không;
- màn hình ngang có đủ không gian tương tác không;
- TalkBack có đọc đúng thứ tự các trường không.

Không mặc định Preview không có bàn phím là bằng chứng layout đã ổn định khi người dùng thật nhập.

## 13. Kiểm thử hàm validation trước khi kiểm thử UI

Vì `validateNote` là hàm Kotlin thuần, nó dễ viết unit test. Ví dụ:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class NoteValidationTest {

    @Test
    fun missingTitleIsRejected() {
        val result = validateNote("   ", "Có nội dung")

        assertFalse(result.isValid)
        assertEquals(
            "Vui lòng nhập tiêu đề.",
            result.titleError
        )
        assertNull(result.bodyError)
    }

    @Test
    fun missingBodyIsRejected() {
        val result = validateNote("Ghi chú", "\n   \n")

        assertFalse(result.isValid)
        assertEquals(
            "Vui lòng nhập nội dung.",
            result.bodyError
        )
    }

    @Test
    fun tooLongTitleIsRejected() {
        val result = validateNote(
            "A".repeat(81),
            "Nội dung hợp lệ"
        )

        assertFalse(result.isValid)
        assertTrue(result.titleError != null)
    }

    @Test
    fun validInputIsTrimmed() {
        val result = validateNote(
            "  Kế hoạch  ",
            "  Viết giao diện Compose.  "
        )

        assertTrue(result.isValid)
        assertEquals("Kế hoạch", result.normalizedTitle)
        assertEquals(
            "Viết giao diện Compose.",
            result.normalizedBody
        )
    }
}
```

Dự án cần dependency JUnit test thích hợp. Các test trên là kiểm tra **thuần Kotlin**; chúng không yêu cầu khởi tạo Compose hoặc Room.

### 13.1. Ma trận kiểm tra các trường hợp biên

| Trường hợp | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| T1 | Tiêu đề và nội dung đều rỗng. | Hai lỗi bắt buộc; không gọi repository. |
| T2 | Tiêu đề chỉ có dấu cách. | Lỗi tiêu đề bắt buộc. |
| T3 | Nội dung chỉ có khoảng trắng/xuống dòng. | Lỗi nội dung bắt buộc. |
| T4 | Tiêu đề đúng 80 đơn vị `String.length`. | Hợp lệ nếu nội dung hợp lệ. |
| T5 | Tiêu đề 81 đơn vị. | Lỗi độ dài tiêu đề. |
| T6 | Nội dung đúng 5.000 đơn vị. | Hợp lệ nếu tiêu đề hợp lệ. |
| T7 | Nội dung 5.001 đơn vị. | Lỗi độ dài nội dung. |
| T8 | Đầu/cuối có khoảng trắng. | Chuẩn hóa bằng `trim` trước khi kiểm tra/lưu. |
| T9 | Sau khi bấm Lưu lỗi, sửa tiêu đề cho hợp lệ. | Lỗi tiêu đề biến mất, lỗi nội dung còn nếu vẫn sai. |
| T10 | Nhấn Lưu hai lần trong lúc đang lưu. | Không khởi tạo hai thao tác lưu song song từ một ViewModel. |
| T11 | Repository ném lỗi. | Giữ nội dung và hiển thị lỗi lưu; cho phép thử lại. |
| T12 | Repository hoàn tất thành công. | Hiển thị “Đã lưu”; dữ liệu được gửi là bản chuẩn hóa. |
| T13 | Sửa nội dung sau khi đã lưu. | `isSaved` chuyển về `false`; người dùng có thể lưu thay đổi mới. |
| T14 | Có nhiều ký tự Unicode/emoji. | Kết quả theo quy tắc độ dài đã chọn; không suy đoán số grapheme. |
| T15 | Mạng bị ngắt khi lưu Room. | Có thể lưu cục bộ nếu database hoạt động; không báo “Đã đồng bộ” khi chưa có xác nhận server. |

Với form thực tế, nên kiểm tra thêm nhập từ bàn phím tiếng Việt, copy/paste văn bản dài, tự điền, xoay màn hình và thay đổi cỡ chữ hệ thống.

## 14. Kiểm thử ViewModel và thao tác lưu

Unit test validation chưa kiểm tra chuyện **repository có bị gọi khi form sai hay không**, hoặc thao tác Lưu có bị lặp lại không. Có thể dùng fake repository và `kotlinx-coroutines-test` để kiểm tra việc điều phối trong ViewModel.

Ví dụ fake tối thiểu:

```kotlin
class FakeNoteRepository : NoteRepository {
    val savedNotes = mutableListOf<NoteDraft>()
    var shouldFail = false

    override suspend fun save(note: NoteDraft) {
        if (shouldFail) {
            error("Lỗi giả lập")
        }
        savedNotes += note
    }
}
```

Giả lập các ca:

1. **Chưa nhập gì:** gọi `save()`; kết quả không có bản ghi trong `savedNotes`.
2. **Hợp lệ:** nhập tiêu đề/nội dung, gọi `save()` và đợi coroutine hoàn tất; chỉ một bản ghi đúng id, title, body được lưu.
3. **Lỗi ghi:** đặt `shouldFail = true`; sau khi coroutine xử lý, `saveError` khác `null` và hai field vẫn giữ giá trị.
4. **Thử lại:** chuyển `shouldFail = false`, gọi `save()` lần nữa; repository nhận bản ghi và state chuyển sang thành công.
5. **Nhấn liên tục:** dùng fake có `delay` hoặc `CompletableDeferred` để giữ thao tác chưa hoàn tất; nhấn Lưu lần hai và xác nhận chỉ có một thao tác đang chạy.
6. **Chỉnh sửa sau lưu:** đổi nội dung, xác nhận `isSaved = false` và có thể lưu lại với **cùng id**.

Để các test bất đồng bộ ổn định, dùng test dispatcher và scheduler kiểm soát thời gian; không chỉ gọi `Thread.sleep` rồi đoán coroutine đã chạy xong. Khi ViewModel sử dụng `viewModelScope` trên Main dispatcher, môi trường unit test cần thay Main dispatcher theo cơ chế của `kotlinx-coroutines-test` và khôi phục sau test.

### 14.1. Compose UI test

Ở tầng UI, điều cần kiểm tra là người dùng thực sự có thể:

- Nhập tiêu đề và nội dung qua hai field.
- Bấm Lưu khi rỗng và nhìn thấy đúng lỗi.
- Sửa dữ liệu, rồi nhìn thấy lỗi biến mất.
- Nhận trạng thái lưu và thông báo thành công/thất bại.
- Cuộn tới nút Lưu khi bàn phím mở và cỡ chữ lớn.
- Dùng TalkBack để hiểu field và lỗi.

Trong dự án lớn, nên thêm test tags/semantics thích hợp để chọn các thành phần một cách ổn định. Kiểm thử trên emulator/thiết bị bổ sung xác nhận về IME, tương tác bàn phím, cấu hình màn hình và các lỗi chỉ xuất hiện ở runtime.

## 15. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Ô nhập gõ nhưng không thay đổi chữ | `value` lấy từ state nhưng `onValueChange` không cập nhật state đó. | Truyền callback vào ViewModel và quan sát `StateFlow` đúng cách. |
| Lỗi xuất hiện ngay khi mở form rỗng | Kiểm tra và hiển thị lỗi từ lúc khởi tạo UI. | Chỉ hiển thị lỗi sau mốc tương tác/chủ ý Lưu theo thiết kế UX. |
| Tiêu đề chỉ có dấu cách vẫn được lưu | Chỉ dùng `isNotEmpty` trên raw input. | Dùng `trim()` rồi kiểm tra `isEmpty` hoặc quy tắc `isBlank` phù hợp. |
| Nội dung vượt giới hạn vẫn được lưu | Không kiểm tra độ dài hoặc chỉ giới hạn bằng UI. | Kiểm tra ở ViewModel/tầng nghiệp vụ trước repository; server cũng kiểm tra khi có API. |
| Người dùng sửa tiêu đề nhưng lỗi nội dung bị xóa | Dùng một cờ lỗi chung hoặc clear toàn bộ lỗi. | Giữ lỗi riêng cho từng trường, tính lại trường đang sửa. |
| Nút Lưu gửi hai request | `isSaving` chỉ cập nhật sau khi coroutine bắt đầu. | Đánh dấu đang lưu trước khi launch, chặn nhấn lại. |
| Lưu lỗi nhưng UI báo thành công | Đánh dấu thành công ngay khi tạo coroutine. | Đợi repository hoàn tất mới cập nhật `isSaved`. |
| Lưu lỗi thì mất toàn bộ nội dung | Reset state trong khối `catch` hoặc khi đóng màn hình. | Giữ field hiện có; hiển thị lỗi và cho phép retry. |
| Lưu xong có hai ghi chú giống nhau | Tạo id mới mỗi lần bấm hoặc retry. | Giữ id ổn định và thiết kế thao tác upsert/idempotency phù hợp. |
| Mở form sửa mà nội dung bị xóa | Ghi state rỗng trước khi tải dữ liệu cũ. | Thêm Loading; chỉ cho sửa/lưu sau khi dữ liệu đã được nạp. |
| Tắt mạng thì không lưu được ghi chú | Biểu mẫu buộc gọi server dù sản phẩm cần offline. | Dùng Room làm nguồn lưu cục bộ, đồng bộ riêng khi phù hợp. |
| Preview đẹp nhưng lưu không hoạt động | Preview dùng callback rỗng và fake state. | Chạy test ViewModel/repository và test trên thiết bị. |
| Màn hình nhỏ làm nút Lưu bị che | Không hỗ trợ scroll/IME insets hoặc bố cục quá cứng. | Kiểm tra `verticalScroll`, `imePadding` và thiết bị thực. |

### 15.1. Quy trình gỡ lỗi theo từng lớp

Khi biểu mẫu có sự cố, đừng sửa tất cả cùng lúc. Hãy lần lượt xác nhận:

1. **Compose:** `onValueChange` có được gọi và field có cập nhật tức thời không?
2. **ViewModel:** `uiState` có nhận đúng title/body và flags không?
3. **Validation:** `validateNote` có trả đúng lỗi với input đang thấy trên UI không?
4. **Submit gate:** `isSaving` có được bật trước khi bắt đầu công việc và chặn lần nhấn tiếp theo không?
5. **Repository:** Thao tác `save` đã thực sự hoàn tất hay đang ném lỗi?
6. **Room:** Dữ liệu được ghi theo đúng id và có thể đọc lại không?
7. **Lỗi/UI:** Sau khi save thất bại, dữ liệu còn nguyên và có cách retry không?
8. **Thiết bị:** Bàn phím, xoay màn hình, font lớn và khả năng tiếp cận có gây khó dùng không?

## 16. Bài thực hành: tạo và kiểm tra biểu mẫu ghi chú

**Tình huống:** Ứng dụng Android dùng Kotlin và Jetpack Compose cần màn hình tạo ghi chú. Người dùng có thể lưu ghi chú vào Room ngay cả khi không có mạng. Một màn hình đơn giản phải xử lý nhập, validation và trạng thái lưu.

### 16.1. Đề bài

Triển khai chức năng với các yêu cầu sau:

1. Tạo hai ô `OutlinedTextField` có label **Tiêu đề** và **Nội dung**.
2. Tiêu đề bắt buộc và dài tối đa **80** đơn vị `String.length` sau `trim()`.
3. Nội dung bắt buộc và dài tối đa **5.000** đơn vị `String.length` sau `trim()`; cho phép nhập nhiều dòng.
4. Bấm **Lưu ghi chú** khi dữ liệu không hợp lệ phải hiển thị lỗi riêng từng trường và không gọi repository.
5. Sau lần bấm Lưu lỗi, khi sửa trường sai, lỗi của **trường đó** phải được tính lại.
6. Khi dữ liệu hợp lệ, gọi `NoteRepository.save` bằng coroutine từ ViewModel.
7. Trong lúc lưu, không cho gửi thao tác lưu thứ hai từ nút.
8. Nếu repository thất bại, giữ nguyên hai giá trị đang nhập và cho phép người dùng thử lại.
9. Sau khi lưu thành công, hiển thị thông báo “Đã lưu ghi chú trên thiết bị”.
10. Nếu có Room, dùng một id ổn định để upsert. Nếu chưa có Room, dùng `FakeNoteRepository`.
11. Tạo ít nhất hai Preview: form mới và form có lỗi.
12. Kiểm tra trên emulator một trường hợp màn hình hẹp với bàn phím mở.

### 16.2. Dữ liệu kiểm thử độc lập

| Ca | Tiêu đề nhập | Nội dung nhập | Kỳ vọng |
| --- | --- | --- | --- |
| A | `""` | `""` | Hai lỗi bắt buộc; không lưu. |
| B | `"    "` | `"Ghi chú thử nghiệm"` | Lỗi tiêu đề; không lưu. |
| C | `"Họp nhóm Android"` | `"    "` | Lỗi nội dung; không lưu. |
| D | `"A"` lặp 81 lần | `"Hợp lệ"` | Lỗi độ dài tiêu đề. |
| E | `"Hợp lệ"` | `"B"` lặp 5.001 lần | Lỗi độ dài nội dung. |
| F | `"  Kế hoạch học Compose  "` | `"  Làm màn hình ghi chú.  "` | Lưu dữ liệu đã `trim()`. |
| G | `"Lịch họp"` | `"Nội dung hợp lệ"` | Fake repository ném lỗi → giữ nội dung, có retry. |
| H | `"Lịch họp"` | `"Nội dung hợp lệ"` | Nhấn Lưu nhanh hai lần → một thao tác đang chạy. |

Các ca là **độc lập**; không cộng dồn trạng thái ghi chú của ca này sang ca khác khi đếm kết quả.

### 16.3. Bảng ghi nhận

| Kiểm tra | Kết quả kỳ vọng | Kết quả thực tế | PASS/FAIL |
| --- | --- | --- | --- |
| Hai ô nhập hiển thị và nhận chữ | Đúng, không lag do I/O trực tiếp. | [Ghi nhận] | [Kết luận] |
| Bấm Lưu với dữ liệu rỗng | Lỗi ở hai field, không gọi repository. | [Ghi nhận] | [Kết luận] |
| Sửa dữ liệu sau lỗi | Lỗi biến mất tại trường được sửa khi hợp lệ. | [Ghi nhận] | [Kết luận] |
| Input vượt giới hạn | Có thông báo cụ thể, không lưu. | [Ghi nhận] | [Kết luận] |
| Bấm Lưu liên tiếp | Không tạo thao tác song song ngoài ý muốn. | [Ghi nhận] | [Kết luận] |
| Lỗi repository | Không mất title/body, có thể lưu lại. | [Ghi nhận] | [Kết luận] |
| Lưu Room thành công | Đọc lại đúng id và nội dung chuẩn hóa. | [Ghi nhận] | [Kết luận] |
| Xoay màn hình / bàn phím | Nội dung và bố cục hoạt động như thiết kế. | [Ghi nhận] | [Kết luận] |

**Tiêu chí hoàn thành:** Hàm validation có unit test cho trường hợp rỗng, khoảng trắng và giới hạn; ViewModel không gọi repository khi invalid; Compose hiện lỗi đúng ô; lưu hợp lệ có trạng thái rõ ràng; lỗi ghi không xóa dữ liệu; Preview xem được biểu mẫu mà không kết nối runtime.

### 16.4. Câu hỏi tự kiểm tra

1. Vì sao `"   ".isNotEmpty()` không đủ để xác nhận tiêu đề?
2. Khác biệt giữa lỗi của `titleError` và `saveError` là gì?
3. Tại sao không nên hiển thị trạng thái “Đã lưu” ngay lúc gọi `viewModelScope.launch`?
4. Vì sao phải bật `isSaving` trước khi bắt đầu coroutine trong mẫu này?
5. `OutlinedTextField(isError = true)` đã đủ để người dùng hiểu lỗi chưa?
6. Nếu bấm Lưu thất bại do Room, hai field nên bị xóa hay giữ nguyên?
7. Vì sao ViewModel cần một `noteId` ổn định khi người dùng lưu lại cùng một ghi chú?
8. Nếu nội dung đã lưu vào Room nhưng chưa lên server, có nên báo “Đã đồng bộ” không?
9. Tại sao Unit Test validation không cần Android Emulator, còn bài kiểm tra bàn phím nên chạy trên thiết bị?
10. Nếu sản phẩm hỗ trợ ghi chú Markdown có thụt đầu dòng, bạn có nên luôn `trim()` nội dung trước khi lưu?

**Gợi ý tự đối chiếu:**

1. Chuỗi chứa dấu cách vẫn không rỗng; cần kiểm tra sau chuẩn hóa hoặc `isBlank()`.
2. Lỗi validation do input sai; lỗi lưu do I/O/repository thất bại dù input có thể hợp lệ.
3. Coroutine chưa chắc đã hoàn tất hoặc có thể ném lỗi.
4. Để lần nhấn tiếp theo nhìn thấy trạng thái đang lưu và bị chặn.
5. Chưa; cần thông điệp bằng chữ và kiểm tra khả năng tiếp cận.
6. Giữ nguyên để người dùng thử lại.
7. Để retry/cập nhật đúng bản ghi, tránh tạo bản trùng.
8. Không; “Đã lưu trên thiết bị” và “Đã đồng bộ” có ý nghĩa khác.
9. Hàm thuần Kotlin độc lập Android; IME và bố cục phụ thuộc thiết bị/runtime.
10. Không mặc định; việc trim phần thân là quyết định sản phẩm, có thể ảnh hưởng định dạng.

## 17. Ghi nhớ

- **`OutlinedTextField`** mô tả giao diện nhập; state và callback cần được tổ chức rõ ràng theo Compose.
- **Validation là quy tắc dữ liệu**, nên viết thành hàm thuần để kiểm thử độc lập; kiểm tra cả chuỗi rỗng, whitespace và giới hạn chiều dài.
- **Lỗi của từng field khác với lỗi lưu**. Hiển thị thông điệp đúng vị trí và không chỉ dựa vào màu sắc.
- **ViewModel quản lý quá trình lưu**, chặn submit lặp và chỉ báo thành công khi repository hoàn tất.
- **Room lưu dữ liệu cục bộ**, còn đồng bộ máy chủ là quy trình khác; WorkManager không thay thế validation hoặc thao tác ghi đầu tiên.
- **Không xóa dữ liệu nhập khi lưu thất bại.** Nếu cần phục hồi sau process death, thiết kế lưu bản nháp bền vững thay vì chỉ dựa vào ViewModel.
- Kết hợp **unit test validation, test ViewModel, Compose Preview và kiểm thử trên thiết bị** để bảo đảm trải nghiệm biểu mẫu thực tế.

### Tài liệu tham khảo chính thức

- [Android Developers — Material 3 Text fields](https://developer.android.com/develop/ui/compose/text/user-input).
- [Android Developers — State và Jetpack Compose](https://developer.android.com/develop/ui/compose/state).
- [Android Developers — Kiến trúc và unidirectional data flow](https://developer.android.com/develop/ui/compose/architecture).
- [Android Developers — StateFlow và SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow).
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room).
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing).
