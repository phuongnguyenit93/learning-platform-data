# Đồng bộ phản hồi chạm với trạng thái thao tác thực tế

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **phản hồi chạm tức thời** (*pressed feedback*) với **trạng thái thực thi thao tác** (*loading/success/error*) trong Jetpack Compose.
2. Tổ chức luồng tương tác **chạm → click hợp lệ → ViewModel xử lý → Repository xác nhận → giao diện phản ánh kết quả**.
3. Dùng **Material 3 Button**, `MutableInteractionSource`, `collectIsPressedAsState()` và `animateFloatAsState()` để tạo phản hồi ngắn, không giả lập tiến độ nghiệp vụ.
4. Xây dựng nút **Lưu ghi chú** có trạng thái **Sẵn sàng / Đang lưu / Đã lưu / Thất bại**, tránh gửi trùng và không làm mất nội dung khi lỗi.
5. Phân biệt **lưu thành công trên thiết bị bằng Room** với **đồng bộ thành công lên máy chủ qua WorkManager**, đặc biệt khi ứng dụng đang ngoại tuyến.
6. Kiểm thử phản hồi chạm, thao tác chậm, thao tác thất bại, hủy chạm, truy cập bằng bàn phím/công cụ hỗ trợ và thay đổi vòng đời.

## 1. Bài toán: nút đã nhúc nhích không có nghĩa dữ liệu đã lưu

Xét ứng dụng sổ tay Android viết bằng **Kotlin và Jetpack Compose**. Người dùng sửa một ghi chú rồi nhấn **Lưu**. Khi đó có ba mốc khác nhau:

- **Mốc 1 — người dùng đặt ngón tay lên nút:** nút có thể hiển thị ripple hoặc co nhẹ để xác nhận đang được nhấn.
- **Mốc 2 — một click hợp lệ được phát:** khi thao tác click được xác nhận, ViewModel bắt đầu yêu cầu lưu và nút chuyển sang **Đang lưu…**.
- **Mốc 3 — việc ghi dữ liệu thực sự hoàn tất:** chỉ khi Repository xác nhận Room đã ghi thành công, UI mới hiển thị **Đã lưu trên thiết bị**; nếu thất bại, phải báo lỗi và cho phép thử lại.

Đừng nhầm ba mốc này. Nếu biến nút thành “Đã lưu” ngay khi ngón tay vừa chạm, người dùng có thể tin rằng ghi chú đã an toàn dù thao tác chưa chạy, đã bị hủy hoặc lưu thất bại.

### Bảng đối chiếu phản hồi và sự thật

| Sự kiện | Phản hồi UI | Trạng thái dữ liệu nghiệp vụ |
| --- | --- | --- |
| Chạm xuống nút | Ripple / hiệu ứng nhấn ngắn | **Chưa có yêu cầu lưu** |
| Kéo ngón tay ra ngoài và hủy nhấn | Hiệu ứng nhấn kết thúc | **Không được lưu chỉ vì press** |
| Click hợp lệ | Bắt đầu gọi `onSave()`, đổi trạng thái thành Saving | **Đang chờ kết quả ghi** |
| Ghi Room thành công | “Đã lưu trên thiết bị” | **Bản ghi cục bộ đã được xác nhận** |
| Ghi Room thất bại | “Không lưu được”, cho phép thử lại | **Chưa được xác nhận đã lưu** |
| Room đã lưu nhưng máy chủ chưa nhận | Hiển thị “Đã lưu trên thiết bị · Chờ đồng bộ” | **Chưa thể khẳng định đã đồng bộ** |
| Server xác nhận đồng bộ | Hiển thị “Đã đồng bộ” nếu có trạng thái tin cậy | **Đã hoàn tất theo hợp đồng đồng bộ** |

**Nguyên tắc trọng tâm:** phản hồi xúc giác/hình ảnh cần **nhanh**, nhưng phản hồi về kết quả nghiệp vụ phải **đúng sự kiện thực tế**.

## 2. Hai dòng thời gian cần tách biệt

Trong Compose, interaction và trạng thái nghiệp vụ có thể được quan sát từ hai nguồn khác nhau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Material3 Button
    participant V as ViewModel
    participant R as Repository / Room
    participant W as WorkManager / API

    U->>B: Chạm xuống
    Note over B: Phản hồi pressed/ripple
    U->>B: Thả tay, click hợp lệ
    B->>V: onSave()
    V-->>B: State = Saving
    V->>R: Ghi ghi chú
    alt Room ghi thành công
        R-->>V: Thành công
        V-->>B: State = SavedLocal
        V->>W: Yêu cầu đồng bộ nếu cần
        Note over B: Chỉ công bố đã lưu trên thiết bị
    else Room ghi thất bại
        R-->>V: Exception
        V-->>B: State = Failed
        Note over B: Giữ nội dung, cho phép thử lại
    end
```

### Dòng thời gian phản hồi chạm

- `PressInteraction.Press` xuất hiện khi một thao tác nhấn bắt đầu và được thành phần tương tác nhận.
- Khi nhấn được thả hoặc hủy, `PressInteraction.Release` hoặc `PressInteraction.Cancel` có thể kết thúc trạng thái nhấn.
- Các thay đổi này phục vụ **phản hồi cảm nhận**, không khẳng định thao tác nghiệp vụ đã xảy ra.
- Một số cách kích hoạt qua bàn phím, điều khiển hỗ trợ hoặc ngữ nghĩa truy cập có thể phát click mà không đi theo cùng chuỗi thao tác chạm. Vì vậy logic lưu phải đặt trong **`onClick`**, không đặt vào tín hiệu `isPressed`.

### Dòng thời gian nghiệp vụ

- ViewModel nhận `onSave()`, kiểm tra dữ liệu và ngăn tạo thêm yêu cầu khi một yêu cầu tương tự đang chạy.
- Repository thực hiện thao tác ghi hoặc gọi API.
- ViewModel cập nhật `StateFlow` theo kết quả **đã quan sát**, không theo thời lượng animation.
- Compose chỉ dựng lại thông tin từ trạng thái đã nhận.

Điều này đặc biệt quan trọng khi hoạt ảnh nhấn kết thúc sau vài chục mili giây nhưng yêu cầu lưu cần 500 ms hoặc lâu hơn. **Kết thúc animation không có nghĩa kết thúc thao tác lưu**.

## 3. Chọn chuyển động cho đúng mục đích

| Cơ chế Compose/Material | Dùng để biểu đạt | Không được dùng để suy ra |
| --- | --- | --- |
| Hiệu ứng mặc định của `Button` (như indication/ripple) | Người dùng đang tương tác với nút | Kết quả ghi Room/API |
| `collectIsPressedAsState()` | Trạng thái press hiện tại | Đã nhận được một click hợp lệ |
| `animateFloatAsState()` | Thay đổi thuộc tính hình ảnh, ví dụ co tỷ lệ | Thời gian hoàn thành request |
| `CircularProgressIndicator()` | Một thao tác chưa biết phần trăm đang chạy | Thao tác chắc chắn sẽ thành công |
| Văn bản “Đã lưu trên thiết bị” | Repository xác nhận ghi local thành công | Server đã đồng bộ |
| Thông báo lỗi + Thử lại | Thao tác đã thất bại nhưng có hành động khắc phục | Lỗi chắc chắn biến mất khi bấm lại |

**Ưu tiên thành phần tiêu chuẩn:** Material 3 `Button` đã có xử lý click, enabled/disabled, ngữ nghĩa accessibility và chỉ báo tương tác phù hợp. Đừng tự vẽ toàn bộ hệ thống nhận chạm nếu chỉ cần một nút thông thường.

Chuyển động bổ sung nên có chủ đích, ngắn và không làm chữ khó đọc. Không nên làm nút “nhảy múa” khi mạng chậm hoặc phát một hoạt ảnh thành công trước khi Repository trả kết quả.

## 4. Mô hình trạng thái lưu ghi chú bằng sealed interface

Dùng kiểu dữ liệu biểu diễn một **hành động lưu cụ thể**:

```kotlin
sealed interface SaveStatus {
    data object Idle : SaveStatus
    data object Saving : SaveStatus
    data object SavedLocal : SaveStatus

    data class Failed(
        val message: String
    ) : SaveStatus
}

data class EditorUiState(
    val title: String = "",
    val body: String = "",
    val saveStatus: SaveStatus = SaveStatus.Idle
)
```

Mỗi trạng thái có ý nghĩa kiểm chứng được:

- **Idle:** chưa có lần lưu đang chạy; cho phép lưu nếu dữ liệu hợp lệ.
- **Saving:** Repository đang thực thi thao tác và chưa có kết luận.
- **SavedLocal:** Repository xác nhận ghi vào Room thành công. Đây **chưa phải** `Synced`.
- **Failed:** Repository/validation thất bại; có thông điệp dễ hiểu và người dùng được phép sửa rồi thử lại.

Không dùng ba boolean độc lập như `isLoading`, `isSuccess` và `hasError` nếu chúng có thể cùng trở thành `true` mà không có quy tắc. `sealed interface` giúp hạn chế những tổ hợp vô nghĩa.

### Chuyển trạng thái mong đợi

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Saving: Click Lưu, dữ liệu hợp lệ
    Idle --> Failed: Click Lưu, dữ liệu không hợp lệ
    Saving --> SavedLocal: Room xác nhận ghi
    Saving --> Failed: Ghi lỗi
    Failed --> Saving: Thử lại với dữ liệu hợp lệ
    Failed --> Idle: Người dùng sửa nội dung
    SavedLocal --> Idle: Người dùng sửa thêm
```

Trạng thái `SavedLocal` có thể được giữ cho tới khi người dùng tiếp tục sửa hoặc rời màn hình. Không bắt buộc dùng timer để xóa thông báo thành công: nếu có cơ chế ẩn tự động, phải kiểm soát vòng đời, tính tiếp cận và tránh mất ý nghĩa thông báo.

## 5. ViewModel phải sở hữu kết quả thao tác thực tế

Ví dụ sau giả định Repository cung cấp một hàm suspend để **ghi cục bộ**. Hàm này chỉ trả về thành công khi việc ghi đã hoàn tất, hoặc ném exception nếu thao tác thất bại.

```kotlin
interface NotesRepository {
    suspend fun saveLocal(
        noteId: Long,
        title: String,
        body: String
    )
}
```

ViewModel quản lý trạng thái và chặn việc gửi trùng:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class EditorViewModel(
    private val repository: NotesRepository,
    private val noteId: Long
) : ViewModel() {

    private val _uiState = MutableStateFlow(EditorUiState())
    val uiState: StateFlow<EditorUiState> = _uiState.asStateFlow()

    fun onTitleChange(value: String) {
        _uiState.update { current ->
            if (current.saveStatus == SaveStatus.Saving) {
                current
            } else {
                current.copy(
                    title = value,
                    saveStatus = SaveStatus.Idle
                )
            }
        }
    }

    fun onBodyChange(value: String) {
        _uiState.update { current ->
            if (current.saveStatus == SaveStatus.Saving) {
                current
            } else {
                current.copy(
                    body = value,
                    saveStatus = SaveStatus.Idle
                )
            }
        }
    }

    fun save() {
        val snapshot = _uiState.value

        // Chặn thao tác đang chạy hoặc đã lưu mà chưa có sửa đổi mới.
        if (
            snapshot.saveStatus == SaveStatus.Saving ||
            snapshot.saveStatus == SaveStatus.SavedLocal
        ) {
            return
        }

        if (snapshot.title.isBlank()) {
            _uiState.update {
                it.copy(
                    saveStatus = SaveStatus.Failed(
                        "Hãy nhập tiêu đề trước khi lưu."
                    )
                )
            }
            return
        }

        // Đổi trạng thái đồng bộ trước khi khởi chạy coroutine.
        // Hai lần bấm liên tiếp trong luồng UI không mở hai lần lưu.
        _uiState.update {
            it.copy(saveStatus = SaveStatus.Saving)
        }

        viewModelScope.launch {
            try {
                repository.saveLocal(
                    noteId = noteId,
                    title = snapshot.title.trim(),
                    body = snapshot.body
                )

                // Chỉ báo hoàn tất khi Repository đã ghi thành công.
                _uiState.update {
                    it.copy(saveStatus = SaveStatus.SavedLocal)
                }
            } catch (cancel: CancellationException) {
                // Coroutine bị hủy không phải một lỗi thông thường.
                throw cancel
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(
                        saveStatus = SaveStatus.Failed(
                            "Không lưu được ghi chú. Hãy thử lại."
                        )
                    )
                }
            }
        }
    }
}
```

### Những quyết định thiết kế trong mã

1. **Validation:** tiêu đề trống hoặc chỉ có khoảng trắng không được coi là đã lưu. UI hiển thị lỗi cụ thể và cho phép sửa lại.
2. **Ngăn bấm trùng:** kiểm tra `SaveStatus.Saving` trước khi tạo coroutine. Thay đổi sang Saving được thực hiện **trước `launch`** trong handler này, nên lần gọi `save()` kế tiếp trong luồng UI thông thường sẽ bị từ chối.
3. **Chụp dữ liệu để lưu:** `snapshot` cố định tiêu đề/nội dung tại thời điểm bấm Lưu. Ví dụ đơn giản khóa hai ô nhập khi Saving để tránh trường hợp UI đang hiển thị nội dung mới nhưng Repository lưu một phiên bản cũ.
4. **Xác nhận theo kết quả thật:** chỉ đổi sang `SavedLocal` sau khi `repository.saveLocal()` trả về bình thường.
5. **Giữ nội dung khi lỗi:** state vẫn giữ `title` và `body`, cho phép người dùng thử lại.
6. **Tôn trọng cancellation:** không bắt `CancellationException` như một lỗi bình thường và không tiếp tục báo thành công sau khi coroutine đã bị hủy.

Ví dụ chủ đích đơn giản hóa xử lý lưu. Ứng dụng thật có thể cho phép tiếp tục nhập khi đang lưu nhưng cần phân biệt **revision đang gửi**, **revision vừa được xác nhận** và **revision mới đã gõ**. Khi đó đừng hiển thị “Đã lưu” cho nội dung mới chỉ vì request của bản cũ hoàn thành.

**Giới hạn của chặn gửi trùng:** cờ Saving giúp tránh thao tác lặp trong cùng ViewModel, không thay thế transaction, ràng buộc duy nhất của Room hoặc idempotency khi gửi lên server. Nếu có nhiều nguồn gọi ghi cùng lúc, Repository vẫn phải bảo đảm tính đúng đắn dữ liệu.

## 6. Compose biểu diễn trạng thái và phản hồi chạm cùng lúc

Bài này dùng **hai nguồn state độc lập**:

- `isPressed` từ `InteractionSource` điều khiển hiệu ứng **khi nhấn**.
- `state.saveStatus` từ ViewModel điều khiển **Đang lưu / Đã lưu / Lỗi**.

### 6.1. Nút Lưu có phản hồi nhấn ngắn và trạng thái lưu thật

```kotlin
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun SaveNoteButton(
    status: SaveStatus,
    titleIsValid: Boolean,
    onSave: () -> Unit
) {
    val interactionSource = remember { MutableInteractionSource() }
    val isPressed by interactionSource.collectIsPressedAsState()

    val isSaving = status == SaveStatus.Saving
    val isSaved = status == SaveStatus.SavedLocal
    val canClick = titleIsValid && !isSaving && !isSaved

    // Press feedback chỉ phản ánh thao tác chạm, không phản ánh kết quả ghi.
    val pressedScale by animateFloatAsState(
        targetValue = if (isPressed && canClick) 0.97f else 1f,
        animationSpec = tween(durationMillis = 90),
        label = "savePressScale"
    )

    val label = when (status) {
        SaveStatus.Idle -> "Lưu trên thiết bị"
        SaveStatus.Saving -> "Đang lưu…"
        SaveStatus.SavedLocal -> "Đã lưu trên thiết bị"
        is SaveStatus.Failed -> "Thử lưu lại"
    }

    Button(
        onClick = onSave,
        enabled = canClick,
        interactionSource = interactionSource,
        modifier = Modifier
            .testTag("saveButton")
            .graphicsLayer {
                scaleX = pressedScale
                scaleY = pressedScale
            }
    ) {
        Row {
            if (isSaving) {
                CircularProgressIndicator(
                    modifier = Modifier.size(18.dp),
                    strokeWidth = 2.dp,
                    color = MaterialTheme.colorScheme.onPrimary
                )
                Spacer(Modifier.width(8.dp))
            }
            Text(label)
        }
    }
}
```

### 6.2. Tại sao nút này phản hồi đúng?

**Lúc ngón tay chạm xuống:** `collectIsPressedAsState()` có thể nhận `true`, nút co từ tỷ lệ 1 xuống 0,97. Hiệu ứng này thuộc **phản hồi chạm**, không gọi `onSave`.

**Khi thả tay tạo click hợp lệ:** `onClick` gọi ViewModel. ViewModel đổi sang Saving; nút vô hiệu hóa thao tác gửi lặp, đồng thời hiển thị `CircularProgressIndicator` và “Đang lưu…”.

**Khi ngón tay được thả hoặc thao tác nhấn bị hủy:** `isPressed` trở về `false`, hiệu ứng co chấm dứt. Nếu Repository vẫn đang lưu, **Saving vẫn tiếp tục**. Hai trạng thái không được buộc kết thúc cùng lúc.

**Khi ghi Room thành công:** nút hiển thị “Đã lưu trên thiết bị”, không giả vờ rằng API đám mây đã nhận dữ liệu. Khi người dùng chỉnh sửa tiếp, ViewModel chuyển về Idle và nút lại khả dụng.

**Khi lỗi:** label đổi thành “Thử lưu lại” khi tiêu đề hợp lệ. Người dùng giữ nguyên nội dung để sửa hoặc gửi lại.

Ví dụ dùng Material 3 `Button`, nên không cần tạo thêm một ripple tùy chỉnh trùng với indication có sẵn. Hiệu ứng co nhẹ là phần **tùy chọn**: nếu sản phẩm không cần, bỏ `graphicsLayer` và `animateFloatAsState`, vẫn giữ cách liên kết trạng thái nghiệp vụ.

### 6.3. Không kích hoạt thao tác lưu từ isPressed

Đây là cách sai:

```kotlin
// KHÔNG làm:
// if (isPressed) {
//     viewModel.save() // Recomposition có thể gọi nhiều lần.
// }
```

Nó sai vì press có thể bị hủy khi người dùng kéo ngón tay ra ngoài; ngoài ra, thao tác qua bàn phím hoặc accessibility không nhất thiết trải qua cùng một giá trị `isPressed`. Cũng không nên gọi tác dụng phụ khi Compose dựng lại nội dung.

**Đưa nghiệp vụ vào `onClick` và ViewModel; đưa chuyển động vào nguồn `InteractionSource`.**

## 7. Biểu mẫu sửa ghi chú: không làm mất dữ liệu khi lưu lỗi

Nút Lưu ở trên cần nằm cạnh những trường người dùng đã nhập và thông điệp kết quả. Ví dụ màn hình biểu mẫu:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorForm(
    state: EditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit
) {
    val isSaving = state.saveStatus == SaveStatus.Saving

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            enabled = !isSaving,
            label = { Text("Tiêu đề") },
            supportingText = {
                if (state.title.isBlank()) {
                    Text("Nhập tiêu đề để bật nút Lưu.")
                }
            },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChange,
            enabled = !isSaving,
            label = { Text("Nội dung") },
            minLines = 3,
            modifier = Modifier.fillMaxWidth()
        )

        SaveNoteButton(
            status = state.saveStatus,
            titleIsValid = state.title.isNotBlank(),
            onSave = onSave
        )

        val statusMessage = when (val status = state.saveStatus) {
            SaveStatus.Idle -> null
            SaveStatus.Saving -> "Đang ghi dữ liệu trên thiết bị."
            SaveStatus.SavedLocal -> "Ghi chú đã được lưu trên thiết bị."
            is SaveStatus.Failed -> status.message
        }

        statusMessage?.let { message ->
            val isError = state.saveStatus is SaveStatus.Failed

            Text(
                text = message,
                color = if (isError) {
                    MaterialTheme.colorScheme.error
                } else {
                    MaterialTheme.colorScheme.onSurfaceVariant
                },
                modifier = Modifier.semantics {
                    liveRegion = LiveRegionMode.Polite
                }
            )
        }
    }
}
```

### Quy tắc sử dụng

- **Không xóa title/body khi request lỗi.** Người dùng phải được quyền sửa rồi thử lại.
- **Vô hiệu hóa nút** khi request đang chạy hoặc đã lưu xong mà chưa có thay đổi mới. Phần chữ “Đang lưu…” vẫn có nghĩa và hiện cùng chỉ báo tiến độ.
- **Không vô hiệu hóa cả màn hình vĩnh viễn:** khi Repository trả lỗi, state phải chuyển sang Failed để người dùng có đường khôi phục.
- **Không dùng màu làm tín hiệu duy nhất:** nếu lỗi, có văn bản mô tả; nếu thành công, có thông báo chữ.
- **Không tự báo thành công từ animation:** trạng thái SavedLocal chỉ do ViewModel cập nhật theo kết quả Repository.

Mã ví dụ khóa hai trường trong lúc lưu để tránh sai lệch giữa bản người dùng đang xem và `snapshot` được ghi. Với màn hình chỉnh sửa cần cho phép nhập liên tục khi lưu nền, hãy quản lý **phiên bản nội dung** hoặc **revision ID** và chỉ công bố phiên bản tương ứng đã được xác nhận.

## 8. Thu StateFlow theo vòng đời và truyền callback

Composable không tự biết Room đang ghi hay API có phản hồi chưa. Nó nhận `EditorUiState` từ ViewModel:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(viewModel: EditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditorForm(
        state = state,
        onTitleChange = viewModel::onTitleChange,
        onBodyChange = viewModel::onBodyChange,
        onSave = viewModel::save
    )
}
```

`collectAsStateWithLifecycle()` thu luồng trạng thái phù hợp với vòng đời màn hình. ViewModel được tạo trong scope thích hợp, thường qua factory hoặc dependency injection đã cấu hình, không tạo mới bằng constructor mỗi lần recomposition.

**Điều gì xảy ra khi xoay màn hình?** ViewModel gắn cùng scope có thể sống qua thay đổi cấu hình, nên trạng thái Saving còn có cơ hội tiếp tục. Nhưng khi tiến trình bị kết thúc, đối tượng ViewModel trong RAM mất; dữ liệu quan trọng phải được lưu trong Room và khôi phục từ nguồn bền vững. Không coi trạng thái Saving trong RAM là bằng chứng có một yêu cầu vẫn đang chạy sau khi tiến trình được tạo lại.

## 9. Phân biệt lưu trên thiết bị và đồng bộ lên máy chủ

Trong ứng dụng sổ tay ngoại tuyến, thao tác **Lưu** thường nên ghi **Room** trước để tránh mất dữ liệu khi mạng đứt. Sau đó **WorkManager** có thể xử lý việc gửi các bản ghi đang chờ lên API.

Một ghi chú có thể có hai trục trạng thái:

| Trục | Những trạng thái cần phân biệt | Nguồn sự thật |
| --- | --- | --- |
| **Lưu cục bộ** | Idle → Saving → SavedLocal / Failed | Repository/Room |
| **Đồng bộ từ xa** | Chờ đồng bộ → Đang đồng bộ → Đã đồng bộ / Đồng bộ lỗi | Room (cờ/trạng thái sync), kết quả API và worker |

**Không hiển thị “Đã đồng bộ” chỉ vì `saveLocal()` thành công.** Một ứng dụng có thể đã lưu đầy đủ trên thiết bị nhưng máy chủ chưa nhận bất kỳ thay đổi nào.

### Mô hình dữ liệu gợi ý

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val pendingSync: Boolean
)
```

Ví dụ Repository ghi `title`, `body` và `pendingSync = true` trong cùng một thao tác dữ liệu phù hợp, sau đó yêu cầu WorkManager lên lịch đồng bộ.

```text
Chạm Lưu
   |
   v
ViewModel: Saving
   |
   v
Repository -> Room: ghi nội dung, pendingSync = true
   |                                   |
   v                                   v
SavedLocal                       WorkManager đồng bộ sau
   |                                   |
   v                                   v
“Đã lưu trên thiết bị”            API xác nhận thành công?
                                       |
                              +--------+--------+
                              |                 |
                             Có                Không
                              |                 |
                           Đã đồng bộ       Còn chờ / lỗi
```

**Lưu ý về thứ tự:** không có giao dịch nguyên tử đơn giản bao trùm cả SQLite và WorkManager. Vì vậy trạng thái `pendingSync` phải được lưu bền vững trong Room; nếu việc lên lịch job không thành công, ứng dụng cần cơ chế lập lịch lại dựa trên các bản ghi còn chờ. Worker nên được thiết kế **idempotent** và chỉ xóa cờ chờ sau khi nhận xác nhận hợp lệ.

### Có cần animation cho trạng thái đồng bộ?

Chỉ báo quay liên tục có thể làm người dùng nghĩ rằng app đang hoạt động gấp dù WorkManager đang chờ Wi-Fi hoặc điều kiện hệ thống. Phản hồi nên chính xác:

- **Chờ đồng bộ:** nhãn “Đã lưu trên thiết bị · Chờ đồng bộ”.
- **Đang đồng bộ:** có thể hiển thị tiến độ nếu worker thực sự chạy.
- **Đồng bộ lỗi:** hiển thị “Chưa thể đồng bộ”, dữ liệu local vẫn còn; hành động thử lại nếu thích hợp.
- **Đã đồng bộ:** chỉ khi backend xác nhận theo hợp đồng.

WorkManager có lịch chạy chịu ảnh hưởng điều kiện mạng, pin và chính sách hệ thống; không liên kết thời lượng ripple của nút với thời điểm worker hoàn tất.

## 10. Chiến lược phản hồi: bảo thủ hay lạc quan?

Một số thao tác có thể cập nhật UI trước khi xác nhận từ storage/server; đây là **optimistic update**. Không phải thao tác nào cũng nên làm như vậy.

### Lưu ghi chú quan trọng: ưu tiên xác nhận kết quả

Nếu người dùng chỉnh sửa nội dung văn bản quan trọng, nên báo “Đang lưu…” cho tới khi Room xác nhận ghi thành công. Không nên hiển thị “Đã lưu” trước rồi hy vọng thao tác sẽ thành công.

### Ghim hoặc bỏ ghim: có thể cập nhật lạc quan

Với nút ghim, sản phẩm có thể thay biểu tượng ngay để tạo cảm giác tức thời, đồng thời gửi yêu cầu ghi Room. Nhưng:

1. Phải có ID của ghi chú và **giá trị trước đó** để hoàn tác khi ghi thất bại.
2. Nếu cùng một ghi chú đang có thao tác ghim chờ xác nhận, cần quy tắc **chặn thao tác lặp hoặc tuần tự hóa**.
3. Khi lỗi, khôi phục đúng bản ghi đã thay đổi và thông báo; không được lặng lẽ coi thành công.
4. Nếu state được phát từ Room, tránh để cập nhật lạc quan và Flow Room “đấu nhau” làm UI nhấp nháy.

| Loại hành động | Chiến lược thường phù hợp | Vì sao |
| --- | --- | --- |
| Lưu nội dung quan trọng | **Pessimistic confirmation** | Tránh báo đã lưu khi storage thực tế chưa xác nhận. |
| Mở/đóng vùng mô tả | **Local UI update ngay** | Chỉ là state giao diện, không cần I/O. |
| Ghim một ghi chú | Có thể **optimistic**, cần rollback | Nhẹ, có thể đảo ngược, nếu xử lý đúng lỗi. |
| Xóa dữ liệu không thể phục hồi | Nên có xác nhận/hoàn tác phù hợp | Hậu quả lớn; tránh thao tác vô ý. |
| Đồng bộ lên cloud | **Chỉ báo theo kết quả thật** | Phụ thuộc mạng/server, không kiểm soát bằng animation. |

**Phân biệt:** tương tác chạm nhanh là yêu cầu UX; **optimistic business update** là quyết định nghiệp vụ riêng và cần cơ chế rollback, idempotency, xử lý đồng thời.

## 11. Khi nào nên dùng AnimatedVisibility, Crossfade hoặc animation khác?

Không nhất thiết mọi thay đổi phải chuyển động. Một số chi tiết có thể dùng animation nhẹ để giúp người dùng theo dõi vị trí và ý nghĩa:

- `animateFloatAsState` để co nhẹ nút **đang được nhấn**.
- `AnimatedVisibility` để hiện vùng thông báo lỗi hoặc trạng thái đồng bộ.
- `animateContentSize` khi một khối thay đổi kích thước và cần dịch chuyển mượt.
- Chuyển màu hoặc alpha có kiểm soát khi trạng thái UI thay đổi.

Ví dụ hiện thông báo lỗi từ **state thực tế**:

```kotlin
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun SaveErrorMessage(status: SaveStatus) {
    AnimatedVisibility(visible = status is SaveStatus.Failed) {
        val failed = status as? SaveStatus.Failed
        if (failed != null) {
            Text(
                text = failed.message,
                color = MaterialTheme.colorScheme.error
            )
        }
    }
}
```

Animation điều khiển **cách hiển thị** khi state đã đổi; nó không quyết định lúc nào state chuyển từ Saving sang Failed. Nếu một phiên bản Compose hỗ trợ nội dung chuyển tiếp khác, hãy chọn API theo phiên bản dự án và giữ nguyên nguyên tắc dữ liệu.

### Thời lượng ngắn và khả năng giảm chuyển động

Chuyển động khi nhấn nên **nhẹ, có thể bỏ qua mà không mất thông tin**. Người dùng có nhu cầu giảm chuyển động hoặc công cụ hỗ trợ không được phụ thuộc animation để hiểu rằng ứng dụng đang lưu. Hãy:

- Dùng thông điệp chữ “Đang lưu…” và “Đã lưu trên thiết bị”.
- Hạn chế chuyển động phóng to/thu nhỏ mạnh, nhấp nháy hoặc tự lặp không cần thiết.
- Tôn trọng các thiết lập hỗ trợ và chính sách animation của nền tảng; kiểm tra trên thiết bị thực.
- Không đặt chức năng lưu chỉ hoạt động sau khi kết thúc animation, vì animation có thể bị vô hiệu hóa hoặc thay đổi thời lượng.

## 12. Khả năng tiếp cận: click không chỉ đến từ ngón tay

Một UI chỉ hoạt động khi có `PressInteraction` từ cảm ứng sẽ bỏ sót:

- Người dùng thao tác bằng bàn phím hoặc thiết bị nhập khác.
- TalkBack và dịch vụ hỗ trợ kích hoạt action Click theo semantics.
- Tương tác có hỗ trợ focus hoặc các đường kích hoạt không giống cú chạm vật lý.

Vì vậy:

1. **Đặt nghiệp vụ ở `onClick`.** Thành phần `Button` cung cấp semantics và hành vi phù hợp; không tự tạo một vùng `pointerInput` chỉ để thay thế click.
2. **Hiển thị nhãn rõ:** “Lưu trên thiết bị”, “Đang lưu…”, “Đã lưu trên thiết bị”, “Thử lưu lại”.
3. **Phản hồi tiến độ bằng chữ**, không chỉ spinner hoặc màu.
4. **Thông báo kết quả động có thể dùng live region**, nhưng tránh phát thông báo liên tục ở mỗi recomposition.
5. **Trạng thái disabled phải có lý do dễ nhận biết.** Nếu nút không lưu được do tiêu đề trống, cần cho người dùng biết cách sửa.
6. **Kích thước vùng chạm** phải phù hợp; không thu nhỏ hit target chỉ vì animation co nhẹ. `graphicsLayer` thay đổi hình ảnh render, không cần can thiệp vào layout hay vùng hit test nếu chỉ sử dụng như ví dụ.

**Tránh rung/âm thanh báo thành công ngay khi press.** Nếu có haptic feedback cho kết quả, hãy phát từ **sự kiện thành công thực tế**, và kiểm soát tránh phát lại sau recomposition hoặc khi khôi phục màn hình.

## 13. Kiểm thử trạng thái bằng Preview, fake Repository và UI test

Vì `NoteEditorForm` nhận state cùng callback, bạn có thể xem nhiều tình huống **không cần mạng và không cần cơ sở dữ liệu thật**.

### 13.1. Preview cho các trạng thái

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(showBackground = true)
@Composable
fun SavingNotePreview() {
    MaterialTheme {
        NoteEditorForm(
            state = EditorUiState(
                title = "Kotlin",
                body = "Ghi chú về coroutine",
                saveStatus = SaveStatus.Saving
            ),
            onTitleChange = {},
            onBodyChange = {},
            onSave = {}
        )
    }
}

@Preview(showBackground = true)
@Composable
fun FailedNotePreview() {
    MaterialTheme {
        NoteEditorForm(
            state = EditorUiState(
                title = "Kotlin",
                body = "Nội dung vẫn còn",
                saveStatus = SaveStatus.Failed(
                    "Không lưu được ghi chú. Hãy thử lại."
                )
            ),
            onTitleChange = {},
            onBodyChange = {},
            onSave = {}
        )
    }
}
```

Preview kiểm tra bố cục và trạng thái đầu vào nhưng **không chứng minh đã lưu vào Room**, không kiểm tra vòng đời hoặc response từ backend.

### 13.2. UI test: đang lưu phải khóa nút

Ví dụ kiểm tra trạng thái Saving bằng Compose UI Testing và JUnit 4:

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NoteEditorUiTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun savingDisablesButtonAndKeepsInputVisible() {
        composeRule.setContent {
            MaterialTheme {
                NoteEditorForm(
                    state = EditorUiState(
                        title = "Ghi chú đang sửa",
                        body = "Nội dung thử nghiệm",
                        saveStatus = SaveStatus.Saving
                    ),
                    onTitleChange = {},
                    onBodyChange = {},
                    onSave = {}
                )
            }
        }

        composeRule.onNodeWithTag("saveButton").assertIsNotEnabled()
        composeRule.onNodeWithText("Đang lưu…").assertIsDisplayed()
        composeRule.onNodeWithText("Ghi chú đang sửa").assertIsDisplayed()
    }
}
```

Một UI test khác có thể dùng `performClick()` để xác nhận callback được gọi đúng một lần. Nhưng **UI test nút** không thay thế **unit test ViewModel**: cần fake Repository có thể tạm dừng thao tác và sau đó trả success/error để kiểm tra số lần gọi, thứ tự trạng thái và việc giữ nguyên nội dung.

### 13.3. Bảng tình huống bắt buộc

| Tình huống thử | Kết quả đúng |
| --- | --- |
| Đặt ngón tay lên nút rồi kéo ra ngoài để hủy | Có thể có phản hồi press, nhưng **không phát yêu cầu lưu**. |
| Click khi tiêu đề hợp lệ | ViewModel phát Saving; nút bị khóa gửi lặp. |
| Yêu cầu ghi chậm 2 giây | Phản hồi nhấn kết thúc nhanh, **Saving vẫn còn** đến khi ghi xong. |
| Bấm nhiều lần trong lúc Saving | Không tạo thêm lần ghi trùng trong cùng ViewModel. |
| Room ghi thành công | State chuyển SavedLocal, không tuyên bố đã đồng bộ lên server. |
| Room ghi thất bại | State Failed; title/body còn nguyên; có đường retry. |
| Người dùng sửa sau SavedLocal | State trở về Idle; lần lưu tiếp theo có thể được thực hiện. |
| Mất mạng sau khi đã lưu Room | Hiển thị đã lưu trên thiết bị và chờ đồng bộ; không xóa dữ liệu. |
| Đồng bộ bằng WorkManager thất bại | Còn trạng thái pending/error phù hợp, không báo đã đồng bộ. |
| Điều khiển bằng TalkBack/bàn phím | Kích hoạt action Click vẫn gọi onSave, không phụ thuộc pressed animation. |
| Phóng to chữ hoặc giảm chuyển động | Nhãn và thông báo còn rõ; chức năng không phụ thuộc animation. |
| Xoay thiết bị trong lúc đang lưu | UI nhận lại state từ ViewModel đúng scope hoặc khôi phục từ storage nếu tiến trình đã mất. |

Không nên chạy test bằng `Thread.sleep()` để “đợi spinner”. Với ViewModel dùng coroutine, dùng `kotlinx-coroutines-test` và dispatcher giả để điều khiển thời điểm Repository trả kết quả. Khi cần xác nhận hiệu năng animation và phản hồi cảm ứng, phải đo trên **emulator/thiết bị** thay vì coi virtual time là độ trễ khung hình thật.

## 14. Các lỗi thường gặp khi đồng bộ phản hồi chạm

| Lỗi | Vì sao gây vấn đề | Cách khắc phục |
| --- | --- | --- |
| Đổi label thành “Đã lưu” ngay trong `onClick` | Giao diện báo kết quả trước khi Repository xác nhận | Chuyển Saving trước; chỉ SavedLocal khi ghi thành công. |
| Gọi `save()` khi `isPressed` thành true | Nhấn có thể bị hủy, recomposition có thể chạy lại | Gọi qua `onClick` của Button. |
| Kết thúc loading khi animation 100 ms kết thúc | Thời lượng animation không liên quan thời lượng I/O | Để ViewModel điều khiển Saving bằng kết quả thao tác. |
| Không khóa nút trong lúc ghi | Nhiều cú click tạo request trùng | Chặn ở ViewModel và disable nút ở UI. |
| Chỉ có spinner, không có văn bản trạng thái | Người dùng không rõ đang làm gì, công cụ hỗ trợ khó diễn giải | Có nhãn “Đang lưu…” và thông báo dễ hiểu. |
| Mất mạng nhưng báo “Đã đồng bộ” vì Room ghi xong | Lẫn lưu cục bộ với lưu lên cloud | Tách SavedLocal và sync status. |
| Xóa nội dung form khi ghi thất bại | Làm mất công sức của người dùng | Giữ title/body, hiển thị lỗi và cho retry. |
| Không xử lý cancellation | Coroutine đã hủy vẫn có thể bị coi như lỗi thông thường | Ném lại `CancellationException`, giữ logic cleanup đúng. |
| Tự phát rung thành công trong composable | Có thể rung lại sau recomposition | Phát theo sự kiện thành công một lần, kiểm soát vòng đời. |
| Animation làm co cả vùng chạm một cách khó đoán | Gây khó sử dụng | Chỉ thay đổi render nhẹ, dùng Button chuẩn. |
| Có hai state source độc lập cho cùng kết quả lưu | UI có thể báo thành công khi database lỗi | Dùng Repository/ViewModel làm nguồn xác nhận. |
| Chỉ kiểm thử thao tác thành công | Dễ bỏ sót lỗi offline, chạm hủy, bấm trùng | Test loading, error, retry, accessibility và sync. |

## 15. Bài thực hành: phản hồi đúng cho nút Lưu sổ tay

Giả sử ứng dụng có một ghi chú đang chỉnh sửa:

- `noteId = 42`.
- Tiêu đề là **“Ôn Kotlin”**, nội dung là **“Flow, Room và Compose”**.
- Một lần ghi xuống Room bình thường mất khoảng **600 ms**.
- Khi mất mạng, Room vẫn có thể ghi nội dung ở máy; WorkManager sẽ đồng bộ sau khi mạng trở lại.
- Tại một lần thử khác, Repository ném exception do thao tác lưu cục bộ thất bại.
- Giả định không có thao tác lưu cạnh tranh từ nguồn khác trong ví dụ.

### Đề bài A — lập bảng sự kiện

Người dùng chạm nút tại `t=0`, thả ngón tay tạo click ở `t=80 ms`, Repository xác nhận ghi Room thành công ở `t=680 ms`.

Hãy ghi phản hồi UI đúng ở ba mốc `t=0`, `t=80` và `t=680`. Tại mốc nào được phép hiển thị “Đã lưu trên thiết bị”? Có được hiển thị “Đã đồng bộ” không?

### Đề bài B — hủy chạm

Người dùng chạm xuống nút nhưng kéo ngón tay ra ngoài rồi nhấc lên, không hình thành click hợp lệ. Có nên gọi Repository lưu ghi chú không? Nếu `isPressed` từng thành `true`, điều đó chứng minh có click hợp lệ chưa?

### Đề bài C — request lỗi

Người dùng nhấn Lưu và Repository ném exception. Hãy xác định trạng thái cuối, nội dung trường nhập và điều kiện để bật nút “Thử lưu lại”.

### Đề bài D — ngoại tuyến

Room ghi xong trong khi thiết bị mất mạng. WorkManager chưa thể gửi dữ liệu lên server. Hãy đề xuất hai nhãn riêng biệt cho **lưu cục bộ** và **đồng bộ từ xa**.

### Đề bài E — chặn thao tác trùng

Người dùng bấm Lưu ba lần rất nhanh khi một lần ghi đang diễn ra. Vì sao chỉ đặt `enabled = false` trong Compose là chưa đủ để đảm bảo dữ liệu không bị ghi lặp từ các nguồn khác? Cần kiểm tra ở đâu?

### Đáp án tự đối chiếu

**A — các mốc thời gian:**

| Mốc | Phản hồi | Cơ sở của kết luận |
| --- | --- | --- |
| `t=0`, chạm xuống | Press/ripple hoặc co nhẹ | Chỉ là tín hiệu đang nhấn, chưa có click hợp lệ. |
| `t=80 ms`, click | “Đang lưu…” và khóa gửi lặp | ViewModel đã bắt đầu yêu cầu ghi Room. |
| `t=680 ms`, Room hoàn tất | “Đã lưu trên thiết bị” | Repository xác nhận ghi thành công. |

**Không** được hiện “Đã đồng bộ” chỉ vì Room đã ghi xong; điều đó còn cần xác nhận từ API qua cơ chế đồng bộ.

**B:** Không. `isPressed` chỉ phản ánh trạng thái nhấn. Nếu người dùng hủy press và không có click, không được gọi lưu. Nghiệp vụ gắn với `onClick`.

**C:** State phải là `SaveStatus.Failed(message)`. Tiêu đề và nội dung vẫn giữ “Ôn Kotlin” và “Flow, Room và Compose”. Khi không có lần lưu đang chạy và dữ liệu hợp lệ, người dùng có thể bấm “Thử lưu lại”.

**D:** Nhãn đúng là **“Đã lưu trên thiết bị”** và **“Chờ đồng bộ”**. Nếu worker thực sự gửi và server xác nhận, nhãn đồng bộ mới chuyển thành **“Đã đồng bộ”**.

**E:** `enabled = false` chặn tương tác qua nút nhưng không bảo đảm các caller khác, các luồng khác hoặc worker khác không gọi API. ViewModel cần kiểm tra state/job đang chạy; Repository và tầng dữ liệu cần ràng buộc hoặc cơ chế idempotency phù hợp.

### Bài thực hành mở rộng

Hãy thay hàm `NotesRepository.saveLocal()` bằng một **fake Repository** cho unit test. Fake hỗ trợ ba chế độ: **trả thành công**, **ném exception**, **tạm dừng chờ được giải phóng**. Kiểm tra:

1. Gọi `save()` với title hợp lệ và fake đang tạm dừng: state phải là Saving.
2. Gọi `save()` lần nữa: số lần fake nhận request không tăng ngoài dự kiến.
3. Cho fake thành công: state chuyển SavedLocal.
4. Với fake lỗi: state chuyển Failed và nội dung nhập không bị mất.
5. Sửa title sau SavedLocal: state trở lại Idle.
6. Thử dùng click từ UI test: logic vẫn hoạt động dù không mô phỏng `PressInteraction` như chạm thật.

## 16. Ghi nhớ

- **Phản hồi chạm** (pressed/ripple/scale) xác nhận người dùng đang tương tác, **không phải kết quả nghiệp vụ**.
- **`onClick`** biểu diễn thao tác click hợp lệ; **ViewModel + Repository** quyết định khi nào có `Saving`, `SavedLocal` và `Failed`.
- Animation nên **nhẹ, ngắn và tách khỏi I/O**; không kết thúc loading chỉ vì hoạt ảnh đã hoàn tất.
- Khi lưu, **chặn gửi trùng** ở cả giao diện và tầng xử lý phù hợp, giữ nội dung khi lỗi và cho phép retry an toàn.
- **`InteractionSource` và `collectIsPressedAsState()`** chỉ phục vụ tương tác; đừng dùng chúng thay `onClick`.
- **Room xác nhận lưu cục bộ**, còn **WorkManager/API** cung cấp thông tin về đồng bộ từ xa. Hai mốc thành công phải được báo **riêng**.
- Cần kiểm tra các đường nhập **chạm, hủy chạm, bàn phím, TalkBack**, thiết bị chậm, mạng lỗi, thay đổi vòng đời và chế độ giảm chuyển động.
- Chuyển động giao diện tốt không chỉ đẹp mà còn **trung thực với trạng thái thực tế**, giúp người dùng biết thao tác nào đã xảy ra và bước tiếp theo là gì.

### Tài liệu tham khảo

- [Android Developers — Handle user interactions in Compose](https://developer.android.com/develop/ui/compose/touch-input/user-interactions/handling-interactions): `InteractionSource`, press/click và phản hồi tương tác.
- [Android Developers — Compose animation quick guide](https://developer.android.com/develop/ui/compose/animation/quick-guide): các API animation và hướng dẫn chọn hiệu ứng.
- [Android Developers — Buttons in Material 3](https://developer.android.com/develop/ui/compose/components/button): nút, trạng thái enabled và cách dùng thành phần chuẩn.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state, hoisting và recomposition.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và luồng sự kiện.
- [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics và khả năng tiếp cận.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu dữ liệu cục bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền có điều kiện và đồng bộ.
