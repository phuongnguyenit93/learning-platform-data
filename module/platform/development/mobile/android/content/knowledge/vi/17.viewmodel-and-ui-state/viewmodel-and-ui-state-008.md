# Giữ bản sửa mới khi kết quả lưu phiên bản cũ về muộn

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người dùng có thể tiếp tục gõ khi thao tác lưu đang chạy. Việc lưu có thể chậm do Room bận xử lý, thiết bị thiếu tài nguyên, mạng không ổn định hoặc yêu cầu gửi tới máy chủ phải đợi. Nếu ViewModel áp dụng **toàn bộ kết quả lưu cũ** lên state hiện tại, nội dung mới của người dùng có thể bị thay bằng bản trước đó.

Bài **“Giữ bản sửa mới khi kết quả lưu phiên bản cũ về muộn”** thuộc chương **ViewModel và UI state** của lộ trình **Android Application Development**. Ta sẽ bảo vệ bản nháp trong **StateFlow**, phân biệt phiên bản người dùng vừa sửa với phiên bản đã được xác nhận lưu, đồng thời bảo vệ nguồn dữ liệu trong **Room** và phần đồng bộ qua **WorkManager**. Những ví dụ dùng một màn hình chỉnh sửa ghi chú Compose có khả năng làm việc offline-first.

> **Quy tắc quan trọng nhất:** Kết quả của thao tác lưu **phiên bản N** chỉ xác nhận việc xử lý **phiên bản N**. Nó không được tự ý thay thế bản nháp **phiên bản N+1** mà người dùng đã tiếp tục chỉnh sửa.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **race condition** khi kết quả bất đồng bộ về sau những thao tác sửa mới.
2. Phân biệt **state người dùng đang nhập**, **snapshot đã gửi đi lưu**, **revision đã lưu** và **trạng thái đang lưu**.
3. Dùng số phiên bản tăng dần để không ghi đè chỉnh sửa mới bằng phản hồi cũ.
4. Thiết kế ViewModel với `MutableStateFlow`, `update`, snapshot bất biến và coroutine trong `viewModelScope`.
5. Biểu diễn các trạng thái “Đang lưu bản trước”, “Có sửa đổi chưa lưu”, “Đã lưu trên thiết bị” một cách chính xác.
6. Bảo vệ Room khỏi thao tác ghi cũ đến muộn, không chỉ bảo vệ Compose.
7. Phân biệt xác nhận lưu **cục bộ** với xác nhận **đồng bộ lên server**.
8. Viết kiểm thử coroutine điều khiển thứ tự trả kết quả, không phụ thuộc `Thread.sleep`.

## 2. Tình huống lỗi: kết quả lưu A về sau khi người dùng đã sửa thành B

Giả sử người dùng đang sửa tiêu đề ghi chú:

| Thời điểm | Hành động / sự kiện | Bản nháp đang hiển thị | Thao tác lưu |
| --- | --- | --- | --- |
| `t0` | Mở màn hình | `"Kotlin"` | Chưa có |
| `t1` | Gõ thêm `" Flow"` | `"Kotlin Flow"` (A) | Chưa có |
| `t2` | Nhấn **Lưu** | `"Kotlin Flow"` (A) | Bắt đầu lưu A |
| `t3` | Gõ tiếp `" nâng cao"` | `"Kotlin Flow nâng cao"` (B) | A còn đang chạy |
| `t4` | Repository trả kết quả **lưu A thành công** | **Phải giữ B** | Chỉ xác nhận A đã lưu |
| `t5` | Người dùng lưu tiếp B | B | Bắt đầu lưu B |
| `t6` | Repository xác nhận B | B | B đã lưu |

**Lỗi thường gặp tại `t4`:** ViewModel gán tiêu đề lấy từ phản hồi A vào state, khiến người dùng mất đoạn `" nâng cao"`.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as ViewModel
    participant R as Repository
    U->>VM: Nhập A (revision 1)
    U->>VM: Nhấn Lưu
    VM->>R: save(snapshot A, revision 1)
    U->>VM: Nhập B (revision 2)
    R-->>VM: Kết quả lưu revision 1
    Note over VM: Chỉ cập nhật revision đã lưu
    VM-->>U: Giữ B, báo còn sửa đổi chưa lưu
    U->>VM: Lưu B
    VM->>R: save(snapshot B, revision 2)
    R-->>VM: Kết quả lưu revision 2
    VM-->>U: Giữ B, báo đã lưu bản mới nhất
```

Điểm mấu chốt là **cả phản hồi A lẫn bản nháp B đều có thể đúng**, nhưng chúng đúng ở **hai phạm vi khác nhau**:

- Phản hồi A nói rằng một snapshot cũ đã được lưu.
- State B nói rằng người dùng hiện đã sửa thêm nội dung.
- Việc lưu A thành công **không có nghĩa B đã được lưu**.
- Không cần loại bỏ hoặc hoàn tác B để “đồng bộ UI” với phản hồi A.

## 3. Vì sao lỗi xảy ra trong ViewModel và StateFlow?

Compose cập nhật UI theo state. Điều này rất hữu ích, nhưng nếu ViewModel cập nhật state sai, Compose sẽ **hiển thị chính xác dữ liệu sai** đó.

Một kiểu code có nguy cơ:

```kotlin
fun save() {
    viewModelScope.launch {
        val titleAtStart = uiState.value.title
        val response = repository.saveTitle(titleAtStart)

        // SAI: phản hồi cũ có thể ghi đè chữ mới người dùng vừa gõ.
        _uiState.update { current ->
            current.copy(
                title = response.savedTitle,
                isSaving = false
            )
        }
    }
}
```

Nếu `response.savedTitle` là `"Kotlin Flow"` trong khi người dùng đang nhập `"Kotlin Flow nâng cao"`, ứng dụng mất sửa đổi mới.

Một số biến thể cùng lỗi:

- Chỉ lưu một `isSaving: Boolean` và không biết nó đại diện yêu cầu nào.
- Khi lưu thành công, gán `uiState = repository.fetchNote()` mà không xét form đang có dữ liệu mới chưa lưu.
- Sau mỗi phản hồi mạng, thay toàn bộ `EditorUiState` bằng DTO hoặc Room Entity trả về.
- Cho phép nhiều yêu cầu lưu đồng thời rồi áp dụng kết quả theo thứ tự **hoàn tất**, thay vì thứ tự logic của bản sửa.
- Coi “đã lưu bản A” là “đã lưu mọi thứ đang hiển thị”, nên điều hướng khỏi màn hình và bỏ mất B.

**StateFlow không tự sửa race condition.** `MutableStateFlow.update` giúp cập nhật state nguyên tử, nhưng **logic bên trong phép cập nhật** vẫn phải quyết định phản hồi nào còn hợp lệ để tác động vào dữ liệu đang hiển thị.

## 4. Bốn khái niệm phải tách biệt

Một form nên có đủ thông tin để trả lời bốn câu hỏi khác nhau:

| Khái niệm | Biến ví dụ | Câu hỏi |
| --- | --- | --- |
| **Bản nháp hiện tại** | `draft.title`, `draft.body` | Người dùng đang nhìn thấy và sửa nội dung nào? |
| **Phiên bản bản nháp** | `draft.revision` | Lần sửa hiện tại mới đến đâu? |
| **Phiên bản đã lưu được xác nhận** | `savedRevision` | Snapshot mới nhất nào đã được xác nhận lưu ở tầng đang xét? |
| **Phiên bản đang lưu** | `savingRevision` | Coroutine hiện đang gửi/lưu snapshot nào? |

Giả sử:

```text
draft.title       = "Kotlin Flow nâng cao"
draft.revision    = 8
savedRevision     = 7
savingRevision    = null
```

Khi đó:

- Người dùng đang xem **revision 8**.
- Tầng lưu trữ mới xác nhận **revision 7**.
- Không có lần lưu đang chạy.
- Ứng dụng phải báo **còn chỉnh sửa chưa lưu**.

Trong khi đó:

```text
draft.revision    = 8
savedRevision     = 6
savingRevision    = 7
```

nghĩa là đang lưu revision 7, **nhưng bản nháp hiện tại đã sang revision 8**. Không nên hiển thị đơn thuần “Đang lưu mọi thay đổi”, vì những thay đổi ở revision 8 vẫn chưa được gửi.

### 4.1. Revision là gì?

`revision` trong bài là một **số phiên bản cục bộ tăng dần** mỗi khi nội dung bản nháp thay đổi có ý nghĩa:

```text
revision 0: "Kotlin"
revision 1: "Kotlin Flow"
revision 2: "Kotlin Flow nâng cao"
revision 3: "Kotlin Flow nâng cao!"
```

Số này không phải:

- Thời gian hệ thống tính bằng milliseconds;
- `UUID` của request mạng;
- Server ETag;
- Số lần Compose recomposition;
- Số bản ghi Room;
- ID ghi chú.

Revision cần có **phạm vi rõ ràng**: trong ví dụ, nó là phiên bản của **một bản nháp/ghi chú cụ thể**. Với dữ liệu cần tồn tại qua process death, revision có ý nghĩa cho việc ghi nên được duy trì trong tầng lưu trữ hoặc cơ chế quản lý phiên bản bền vững; đừng tự đặt lại về 0 mỗi khi ViewModel mới được tạo rồi so với dữ liệu đã có revision lớn hơn.

### 4.2. Snapshot là gì?

Snapshot là **bản sao bất biến của dữ liệu tại đúng thời điểm nhấn Lưu**. Khi repository đang xử lý, người dùng vẫn có thể tiếp tục thay đổi bản nháp hiện tại.

```kotlin
data class DraftSnapshot(
    val noteId: String,
    val title: String,
    val body: String,
    val revision: Long
)
```

Vì dữ liệu là các giá trị bất biến `String` và `Long` trong `data class`, snapshot không bị thay đổi chỉ vì form nhận ký tự mới. Nếu snapshot chứa `MutableList` hoặc đối tượng mutable sâu bên trong, cần sao chép bất biến hoặc bảo đảm không chia sẻ tham chiếu có thể thay đổi.

## 5. State của màn hình: phản hồi cũ không sở hữu nội dung mới

Ta xây một `EditorUiState` có đủ thông tin để xác định hành động nào hợp lệ:

```kotlin
data class EditorUiState(
    val draft: DraftSnapshot,
    val savedRevision: Long,
    val savingRevision: Long? = null,
    val saveError: String? = null
) {
    val isSaving: Boolean
        get() = savingRevision != null

    val hasUnsavedChanges: Boolean
        get() = draft.revision > savedRevision

    val canSave: Boolean
        get() = draft.title.isNotBlank() &&
            hasUnsavedChanges &&
            !isSaving
}
```

Các giá trị như `isSaving`, `hasUnsavedChanges` và `canSave` là **derived state** từ những trường đã có. Không tạo thêm ba `MutableStateFlow<Boolean>` riêng cho các giá trị này nếu chỉ để đồng bộ lại bằng tay, vì rất dễ xuất hiện trạng thái mâu thuẫn.

Ví dụ:

| draft.revision | savedRevision | savingRevision | Ý nghĩa |
| --- | --- | --- | --- |
| 4 | 4 | `null` | Bản hiện tại đã lưu. |
| 5 | 4 | `null` | Có sửa đổi mới chưa lưu. |
| 5 | 4 | 5 | Đang lưu đúng bản hiện tại. |
| 6 | 4 | 5 | Đang lưu bản cũ; bản mới đã phát sinh. |
| 6 | 5 | `null` | Bản cũ đã lưu, bản mới vẫn chưa lưu. |
| 6 | 6 | `null` | Bản mới nhất đã lưu. |

**Bất biến quan trọng:**

1. `savedRevision <= draft.revision` trong ví dụ chỉ có một nguồn sửa state.
2. Revision của bản nháp **không giảm** khi người dùng chỉnh sửa.
3. Kết quả lưu không tự thay `draft.title` hoặc `draft.body`.
4. `savedRevision` chỉ tăng khi có xác nhận lưu phù hợp.
5. Chỉ kết quả của yêu cầu đang được theo dõi mới được giải phóng trạng thái `savingRevision`.

Nếu nhiều tác nhân có thể sửa cùng ghi chú (thiết bị khác, Room observer, sync worker), cần xác định rõ nguồn và quan hệ giữa local revision, remote revision và trạng thái xung đột; không so sánh những revision thuộc **hai hệ thống khác nhau** như thể chúng cùng một bộ đếm.

## 6. ViewModel an toàn khi người dùng tiếp tục sửa trong lúc lưu

Ví dụ này dùng chính sách **tối đa một thao tác lưu cục bộ đang chạy trong một ViewModel**. Người dùng **vẫn được gõ tiếp**, nhưng nút Lưu tạm disabled cho đến khi thao tác cũ kết thúc. Sau đó, nếu còn bản sửa mới, nút Lưu sẽ lại enabled.

Đây là chiến lược đơn giản, tránh hai lần ghi từ cùng một màn hình chạy đồng thời. Nó **không khóa form** và **không tự bỏ bản sửa mới**.

### 6.1. Repository nhận snapshot, không nhận state có thể đổi

```kotlin
interface DraftRepository {
    suspend fun saveSnapshot(snapshot: DraftSnapshot)
}
```

Repository nhận đúng dữ liệu đã chụp tại lúc bắt đầu save. Đừng cho repository giữ tham chiếu tới `MutableStateFlow<EditorUiState>` rồi đọc ngẫu nhiên giữa quá trình lưu: điều đó làm một request không còn tương ứng với một snapshot xác định.

### 6.2. ViewModel đầy đủ cho tình huống chính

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
    private val repository: DraftRepository,
    initialDraft: DraftSnapshot
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        EditorUiState(
            draft = initialDraft,
            savedRevision = initialDraft.revision
        )
    )

    val uiState: StateFlow<EditorUiState> =
        _uiState.asStateFlow()

    fun onTitleChange(newValue: String) {
        _uiState.update { old ->
            if (old.draft.title == newValue) {
                old
            } else {
                old.copy(
                    draft = old.draft.copy(
                        title = newValue,
                        revision = old.draft.revision + 1
                    ),
                    saveError = null
                )
            }
        }
    }

    fun onBodyChange(newValue: String) {
        _uiState.update { old ->
            if (old.draft.body == newValue) {
                old
            } else {
                old.copy(
                    draft = old.draft.copy(
                        body = newValue,
                        revision = old.draft.revision + 1
                    ),
                    saveError = null
                )
            }
        }
    }

    fun save() {
        val snapshot = reserveSnapshotForSave() ?: return

        viewModelScope.launch {
            try {
                repository.saveSnapshot(snapshot)

                _uiState.update { current ->
                    if (current.savingRevision != snapshot.revision) {
                        current
                    } else {
                        current.copy(
                            savedRevision = maxOf(
                                current.savedRevision,
                                snapshot.revision
                            ),
                            savingRevision = null
                        )
                    }
                }
            } catch (cancelled: CancellationException) {
                // Không biến cancellation thành một lỗi lưu thông thường.
                throw cancelled
            } catch (error: Exception) {
                _uiState.update { current ->
                    if (current.savingRevision != snapshot.revision) {
                        current
                    } else {
                        current.copy(
                            savingRevision = null,
                            saveError =
                                if (current.draft.revision ==
                                    snapshot.revision
                                ) {
                                    "Không lưu được bản hiện tại"
                                } else {
                                    // Lỗi của snapshot cũ không được
                                    // gắn nhầm cho bản mới đang nhập.
                                    null
                                }
                        )
                    }
                }
            }
        }
    }

    private fun reserveSnapshotForSave(): DraftSnapshot? {
        // CAS giúp không nhận cùng một yêu cầu nhiều lần
        // ngay cả khi các caller gọi save() gần đồng thời.
        while (true) {
            val current = _uiState.value

            if (!current.canSave) return null

            val next = current.copy(
                savingRevision = current.draft.revision,
                saveError = null
            )

            if (_uiState.compareAndSet(current, next)) {
                return current.draft
            }
        }
    }
}
```

### 6.3. Vì sao code này không mất bản sửa mới?

Hãy theo dõi:

1. `initialDraft` có revision 0, và `savedRevision = 0` (ví dụ bản đã lưu được tải từ Room).
2. Người dùng nhập A → `onTitleChange` tăng `draft.revision` lên 1.
3. `save()` lấy **snapshot A, revision 1** và đặt `savingRevision = 1`.
4. Người dùng gõ B → `draft.revision` tăng lên 2; `savingRevision` vẫn bằng 1.
5. Repository xác nhận A → nhánh thành công cập nhật **chỉ** `savedRevision = 1` và `savingRevision = null`.
6. `draft` giữ **B, revision 2**, không bị gán lại nội dung A.
7. `hasUnsavedChanges == true` nên UI có thể thông báo vẫn còn thay đổi chưa lưu, và nút Lưu lại enabled.
8. Người dùng lưu B → sau khi repository xác nhận, `savedRevision = 2`; khi đó bản đang hiển thị mới thật sự được coi là đã lưu.

```mermaid
stateDiagram-v2
    [*] --> Clean: Đã tải revision 0 từ Room
    Clean --> Dirty: Sửa thành revision 1
    Dirty --> Saving: Gửi snapshot revision 1
    Saving --> DirtyDuringSave: Người dùng sửa revision 2
    DirtyDuringSave --> Dirty: ACK revision 1
    Dirty --> Saving: Gửi snapshot revision 2
    Saving --> Clean: ACK revision 2 nếu không sửa thêm
```

**Điểm thiết kế:** `save()` không gán `draft = snapshot` ở nhánh thành công. Nếu muốn chuẩn hóa nội dung sau lưu (ví dụ server tự cắt khoảng trắng), phải có chính sách riêng: chỉ cập nhật form khi phản hồi thực sự tương ứng với revision **đang hiện hành** và việc thay đổi đó là hành vi sản phẩm mong muốn. Không tự động áp phản hồi cũ lên bản nháp mới.

### 6.4. Vì sao dùng compareAndSet?

Hai sự kiện gần nhau có thể cùng gọi `save()`. Nếu chỉ làm:

```kotlin
if (!uiState.value.isSaving) {
    // Gửi yêu cầu lưu...
}
```

việc kiểm tra và đổi trạng thái không nguyên tử nếu nhiều caller/thread cùng chạy. `reserveSnapshotForSave()` đọc state, tính state mới và dùng `compareAndSet`. Chỉ caller thắng phép so sánh/cập nhật mới được gửi snapshot; caller khác thấy `isSaving` và không gửi lần nữa.

Trong ứng dụng Compose thông thường, sự kiện UI chủ yếu đến từ main thread, nhưng dùng phép chuyển trạng thái nguyên tử giúp thể hiện **bất biến** rõ ràng. Không viết side effect như gọi API trong lambda `StateFlow.update` vì lambda đó có thể được gọi lại khi tranh chấp cập nhật.

### 6.5. Giới hạn có chủ ý của ví dụ

Ví dụ dùng một ViewModel, một bản nháp đã được tải và một thao tác save đang chạy. Nó **chưa bao gồm**:

- Hàng đợi autosave liên tục;
- Xử lý nhiều cửa sổ cùng sửa một ghi chú;
- Migrations hoặc chiến lược khôi phục draft sau process death;
- Conflict resolution với server;
- Trạng thái chi tiết khi Room ghi thành công nhưng server đồng bộ lỗi.

Các vấn đề này được tách ở phần tiếp theo. Đừng vội thay chính sách một-save-at-a-time bằng nhiều request song song nếu tầng lưu trữ chưa hỗ trợ cập nhật có kiểm soát phiên bản.

## 7. Compose phản ánh trạng thái lưu mà không khóa nội dung nhập

Component form chỉ nhận state và callback, không tự gọi repository:

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NoteEditorContent(
    state: EditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onSave: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.draft.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.draft.body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") },
            minLines = 4,
            modifier = Modifier.fillMaxWidth()
        )

        Text(
            text = when {
                state.isSaving &&
                    state.draft.revision >
                    (state.savingRevision ?: -1L) ->
                    "Đang lưu bản trước; có sửa đổi mới"

                state.isSaving ->
                    "Đang lưu trên thiết bị"

                state.hasUnsavedChanges ->
                    "Có sửa đổi chưa lưu"

                else ->
                    "Đã lưu bản hiện tại trên thiết bị"
            }
        )

        state.saveError?.let { error ->
            Text(error)
        }

        Button(
            onClick = onSave,
            enabled = state.canSave,
            modifier = Modifier.fillMaxWidth()
        ) {
            Text("Lưu")
        }
    }
}
```

**Quan sát quan trọng:** `OutlinedTextField` **vẫn enabled trong lúc lưu**. Chỉ nút Lưu bị disabled trong thời gian một snapshot đang xử lý. Vì người dùng được phép gõ tiếp, giao diện phải giữ đúng văn bản mới và thông báo tình trạng bản mới.

Tùy sản phẩm, có thể muốn khóa form tạm thời; nhưng nếu chọn như vậy cần chủ động quản lý UX, không phải chỉ vì ngại xử lý race condition. Bài này tập trung vào yêu cầu **giữ bản sửa mới** ngay cả khi thao tác cũ chưa hoàn thành.

### 7.1. Route thu thập StateFlow theo vòng đời

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(
    viewModel: NoteEditorViewModel
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    NoteEditorContent(
        state = state,
        onTitleChange = viewModel::onTitleChange,
        onBodyChange = viewModel::onBodyChange,
        onSave = viewModel::save
    )
}
```

ViewModel được tạo thông qua factory hoặc dependency injection của Android và gắn với `ViewModelStoreOwner` phù hợp. Không tự khởi tạo ViewModel trong body Compose mỗi lần recomposition. `collectAsStateWithLifecycle` giúp UI theo dõi state khi vòng đời phù hợp.

### 7.2. Đừng điều hướng khỏi màn hình ngay khi save A thành công

Nếu sản phẩm muốn tự động quay lại danh sách sau khi lưu, phải kiểm tra:

```kotlin
val latestIsSaved =
    state.draft.revision <= state.savedRevision &&
    !state.isSaving
```

Ở `t4`, ACK của A làm `savedRevision = 1` nhưng B đã là `draft.revision = 2`. Điều kiện là **false**; không được điều hướng đi và bỏ phần người dùng vừa sửa.

Nếu navigation có thể xảy ra từ nút Back, cần chính sách xác nhận bỏ bản nháp hoặc lưu bền vững. Nếu form có tác vụ lưu sau cùng, hãy phát một **kết quả gắn revision** cho caller thay vì một sự kiện chung `SaveSucceeded` không có thông tin phiên bản.

## 8. Tầng Room cũng phải bảo vệ dữ liệu khỏi ghi cũ đến muộn

**Bảo vệ ViewModel chỉ giúp giữ nội dung đang hiển thị**. Nếu Repository vẫn để thao tác ghi cũ cập nhật Room **sau** thao tác ghi mới, dữ liệu bền vững có thể bị quay về phiên bản cũ. Khi người dùng mở lại màn hình, họ vẫn thấy mất dữ liệu.

Ví dụ:

```text
Room ban đầu: revision 1 / "Kotlin"

Writer B: lưu revision 3 / "Kotlin Flow nâng cao" → hoàn tất
Writer A: lưu revision 2 / "Kotlin Flow" → hoàn tất muộn

Nếu DAO chỉ dùng upsert không kiểm tra:
Room cuối cùng có thể là revision 2 → dữ liệu mới bị ghi đè.
```

Do đó, nếu ứng dụng có nhiều nguồn ghi (autosave, ViewModel, Worker, nhiều màn hình), cần bảo đảm **tầng lưu trữ** không áp dụng revision cũ lên bản ghi mới.

### 8.1. Entity giữ local revision

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "note_drafts")
data class DraftEntity(
    @PrimaryKey val noteId: String,
    val title: String,
    val body: String,
    val revision: Long
)
```

`revision` thuộc cùng một bản nháp/`noteId`. Một snapshot với revision nhỏ hơn dữ liệu đã lưu **không được ghi đè** bản ghi có revision lớn hơn.

### 8.2. DAO cập nhật có điều kiện

```kotlin
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query

@Dao
interface DraftDao {
    @Query(
        "SELECT * FROM note_drafts " +
        "WHERE noteId = :noteId LIMIT 1"
    )
    suspend fun findById(noteId: String): DraftEntity?

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(entity: DraftEntity)

    @Query(
        "UPDATE note_drafts " +
        "SET title = :title, body = :body, revision = :revision " +
        "WHERE noteId = :noteId AND revision < :revision"
    )
    suspend fun updateOnlyIfNewer(
        noteId: String,
        title: String,
        body: String,
        revision: Long
    ): Int
}
```

Phương thức `updateOnlyIfNewer(...)` trả về số dòng được cập nhật. Nếu Room đang có revision 8 mà snapshot tới là revision 7, điều kiện `revision < :revision` sai và câu lệnh **không thay đổi dữ liệu**. Nếu revision bằng nhau, cũng không tự ghi lại nội dung khác dưới cùng một số phiên bản.

### 8.3. Repository xử lý tạo mới và cập nhật trong transaction

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.withTransaction

@Database(
    entities = [DraftEntity::class],
    version = 1,
    exportSchema = true
)
abstract class DraftDatabase : RoomDatabase() {
    abstract fun draftDao(): DraftDao
}

class RoomDraftRepository(
    private val database: DraftDatabase
) : DraftRepository {

    private val dao = database.draftDao()

    override suspend fun saveSnapshot(
        snapshot: DraftSnapshot
    ) {
        database.withTransaction {
            val old = dao.findById(snapshot.noteId)

            if (old == null) {
                dao.insert(
                    DraftEntity(
                        noteId = snapshot.noteId,
                        title = snapshot.title,
                        body = snapshot.body,
                        revision = snapshot.revision
                    )
                )
            } else {
                dao.updateOnlyIfNewer(
                    noteId = snapshot.noteId,
                    title = snapshot.title,
                    body = snapshot.body,
                    revision = snapshot.revision
                )
            }
        }
    }
}
```

Đây là **lớp bảo vệ bổ sung**. Transaction giúp giữ việc kiểm tra/tạo mới nhất quán trong cùng database; câu `UPDATE ... WHERE revision < :revision` ngăn snapshot cũ thay thế snapshot mới. Với nhiều tiến trình hoặc nhiều thiết bị, phải có chiến lược version/lock mạnh hơn ở hệ thống tương ứng; **local revision không phải server revision**.

**Điều cần kiểm tra:** Nếu một request có revision bằng nhưng nội dung khác, đó là dấu hiệu lỗi quy tắc sinh revision hoặc hai writer không cùng giao ước. Đừng xem cập nhật bị bỏ qua là “mọi thứ đều ổn” mà không có log/telemetry hoặc chính sách xử lý phù hợp.

### 8.4. Giữ revision liên tục khi ViewModel được tạo lại

Khi mở một ghi chú đã lưu trong Room, tạo `initialDraft` từ entity đã có:

```kotlin
fun DraftEntity.toSnapshot(): DraftSnapshot =
    DraftSnapshot(
        noteId = noteId,
        title = title,
        body = body,
        revision = revision
    )
```

Sau đó khởi tạo ViewModel với `savedRevision = initialDraft.revision` như trong ví dụ phần 6.

Nếu Room có revision 12 mà ViewModel mới tự bắt đầu lại từ revision 0, các thay đổi mới với revision 1 có thể bị DAO từ chối là “cũ”. Vì vậy, **không reset bộ đếm một cách tùy tiện** khi cùng bản nháp được mở lại.

Trong hệ thống có nhiều writer đồng thời, một cách an toàn hơn là cấp revision/sequence trong database transaction hoặc dùng revision/ETag do server quản lý. Chỉ tăng một biến `Long` trong ViewModel là đủ cho **một luồng sửa độc lập** minh họa, không phải giao thức phân tán.

## 9. Kết quả lưu không đồng nghĩa toàn bộ màn hình đã “sạch”

Một ACK cũ có thể có ba tình huống:

| Khi kết quả của revision N về | Trạng thái đang hiển thị | Cách xử lý |
| --- | --- | --- |
| `draft.revision == N` | Người dùng chưa sửa thêm | Cập nhật `savedRevision`; có thể báo “Đã lưu bản hiện tại”. |
| `draft.revision > N` | Đã có sửa mới | Cập nhật bản đã lưu, **không đổi draft**; vẫn báo “Có sửa đổi chưa lưu”. |
| Một request khác đã thay thế request đang theo dõi | Kết quả cũ/lặp | Không dùng kết quả đó để xóa trạng thái của request mới. |
| Save N thất bại và không có sửa mới | Bản hiện tại chưa lưu | Hiển thị lỗi và tùy chọn thử lại. |
| Save N thất bại nhưng đã có bản N+1 | Bản mới vẫn chưa lưu | Không gán lỗi hoặc dữ liệu N lên draft mới; cân nhắc thông báo “Chưa lưu bản mới”. |

Điểm quan trọng nhất: phản hồi có thể cập nhật **metadata của thao tác lưu**, nhưng không được ghi vào **source of truth của nội dung đang nhập** khi bản nội dung đã chuyển sang revision khác.

### 9.1. Có nên tự động lưu lại bản mới sau ACK cũ?

Nếu UX muốn người dùng chỉ cần nhấn một lần rồi có thể gõ tiếp mà hệ thống tự lưu thay đổi tiếp theo, có thể tổ chức **autosave/queued save**. Khi save N hoàn tất, kiểm tra liệu `draft.revision > savedRevision`; nếu có, chụp snapshot mới nhất và gửi tiếp.

Tuy nhiên:

- Không chạy vô hạn các request khi người dùng nhập từng ký tự với tốc độ cao.
- Không dùng request cũ để overwrite dữ liệu mới.
- Không tuyên bố “đã lưu hết” khi snapshot mới chưa được xác nhận.
- Cần dừng/gộp việc theo scope và yêu cầu sản phẩm.
- Khi một commit đã bắt đầu, việc hủy coroutine **không bảo đảm** server hoặc database đã hủy thao tác ghi.

Bài này chọn **Lưu thủ công** để cơ chế phiên bản dễ quan sát. Nếu mở rộng thành autosave, nên giữ nguyên các bất biến thay vì chỉ thêm `debounce`.

## 10. Đừng nhầm lưu cục bộ với đồng bộ lên máy chủ

Trong ứng dụng offline-first, thường có **hai loại xác nhận khác nhau**:

| Cột mốc | Nguồn xác nhận | Thông điệp có thể hiển thị |
| --- | --- | --- |
| Draft đã commit vào Room | Giao dịch cục bộ hoàn tất | “Đã lưu trên thiết bị”. |
| Có thay đổi chờ gửi | Room/repository đánh dấu pending | “Đã lưu cục bộ, chờ đồng bộ”. |
| WorkManager đang đồng bộ | Trạng thái công việc và repository | “Đang đồng bộ”. |
| Server đã chấp nhận revision tương ứng | Response/ACK đúng giao thức | “Đã đồng bộ” cho revision đã xác nhận. |
| Server từ chối vì xung đột | API/repository | “Có xung đột đồng bộ”, cần xử lý riêng. |

**Không dùng cùng một `savedRevision` để khẳng định cả hai tầng** nếu khái niệm khác nhau. Một model thực tế có thể dùng:

```kotlin
data class DraftPersistenceState(
    val currentLocalRevision: Long,
    val persistedLocalRevision: Long,
    val serverAcknowledgedRevision: Long?
)
```

Các revision trong ví dụ có thể chỉ cùng nguồn nếu ứng dụng định nghĩa **một bộ đếm local** và server chấp nhận chính định danh đó. Khi server dùng revision/ETag của riêng mình, cần lưu cặp quan hệ rõ ràng giữa **client mutation** và **server version**, không so sánh số phiên bản của hai hệ thống trực tiếp.

### 10.1. Một ACK server cũ về muộn

Giả sử client gửi hai bản thay đổi:

```text
Client mutation A: "Kotlin Flow", local revision 7
Client mutation B: "Kotlin Flow nâng cao", local revision 8

ACK B đến trước ACK A.
```

Nếu giao thức cho phép nhiều request đồng thời và server áp cả A sau B, **server có thể bị quay về A**. ViewModel giữ B trên màn hình **không đủ** bảo đảm dữ liệu phía server vẫn là B.

Các cách bảo vệ tùy API:

- **Serialize write theo từng note** nếu nghiệp vụ muốn áp lần lượt.
- Sử dụng **optimistic concurrency control** như ETag và `If-Match` hoặc server version, để server từ chối ghi từ một bản quá cũ.
- Dùng **client mutation ID** và hợp đồng idempotency nếu cần retry mà không tạo bản ghi trùng.
- Lưu outbox thay đổi cục bộ trong Room; Worker xử lý và đánh dấu ACK đúng revision/mutation.
- Thiết kế conflict resolution nếu nhiều thiết bị sửa cùng một note.

**Không dùng timestamp máy khách làm cơ sở duy nhất để quyết định bản mới hơn** trong hệ thống phân tán; đồng hồ các thiết bị có thể lệch nhau, và thứ tự hoàn thành mạng không phản ánh thứ tự sửa.

### 10.2. WorkManager không tự giải quyết ordering

WorkManager phù hợp để thực hiện công việc nền cần tồn tại lâu hơn ViewModel và có điều kiện mạng. Nhưng việc enqueue nhiều work requests không tự bảo đảm mỗi server write được áp theo đúng thứ tự nghiệp vụ cho một ghi chú.

Repository/SyncWorker phải quyết định:

1. Revision nào đang pending;
2. Có được gửi đồng thời hay phải xếp hàng;
3. ACK ứng với phiên bản nào;
4. Khi thất bại thì retry gì;
5. Có xóa pending flag hay vẫn còn bản mới cần gửi;
6. Khi có conflict, dữ liệu nào được bảo toàn.

Trong offline-first, **Room nên giữ dữ liệu cục bộ mới nhất** để UI có thể hiển thị dù mạng chậm. Worker chỉ nên cập nhật trạng thái sync khi nhận được xác nhận tương ứng, không ghi đè bản nháp mới bằng DTO cũ.

## 11. Những sự kiện khác cũng có thể tạo kết quả cũ

Race condition không chỉ đến từ nút Lưu:

| Tình huống | Kết quả cũ về muộn | Cách bảo vệ |
| --- | --- | --- |
| Tìm kiếm | Query “Ko” trả về sau query “Kotlin” | Gắn query/generation hoặc dùng `flatMapLatest` phù hợp cho luồng truy vấn hủy được. |
| Validation từ server | Lỗi của tiêu đề cũ tới sau khi đã sửa tiêu đề | Chỉ áp lỗi nếu input hiện tại vẫn khớp snapshot validation. |
| Tải ghi chú | Fetch từ mạng tới khi user đã sửa bản trong form | Không gán toàn bộ dữ liệu fetch nếu đang có dirty edits. |
| Chọn tài khoản | Response của account A tới khi UI đã chuyển sang B | Gắn identity của request với account đang xem. |
| Upload tệp | Upload phiên bản tệp cũ thành công sau khi file đã được thay | ACK theo ID/version của tệp, không xóa pending upload của bản mới. |
| Đồng bộ WorkManager | ACK của mutation cũ tới sau mutation mới | Xác thực revision/mutation và thứ tự trên repository/server. |

Với **search** hoặc nguồn chỉ đọc, `collectLatest`/`flatMapLatest` đôi khi giúp tránh áp kết quả cũ. Nhưng với **tác vụ ghi có side effect**, hủy coroutine **không đồng nghĩa** bản ghi đã bị rollback bên ngoài ứng dụng. Cần thiết kế version/ordering của chính thao tác ghi.

## 12. Khôi phục khi đổi cấu hình và process death

Một màn hình chỉnh sửa còn phải giữ bản nháp qua các trường hợp vòng đời:

- **Recomposition**: StateFlow ViewModel tiếp tục cung cấp dữ liệu.
- **Configuration change**: ViewModel thường sống qua Activity recreation nếu owner còn phù hợp.
- **System-initiated process death**: ViewModel và dữ liệu trong RAM bị mất; state phải được dựng lại từ saved state nhỏ và/hoặc nguồn lưu bền vững.
- **Task bị loại bỏ/force-stop**: không thể dựa vào saved state để giữ bản nháp lâu dài.

Nếu bản nháp có ý nghĩa quan trọng, **không chỉ dựa vào StateFlow trong bộ nhớ**. Một kiến trúc phù hợp có thể:

1. Có `draftId`/`noteId` ổn định.
2. Lưu nội dung bản nháp vào Room theo chính sách của sản phẩm, có revision nhất quán.
3. Dùng `SavedStateHandle` giữ ID, query hoặc dữ liệu khôi phục nhỏ.
4. Tạo ViewModel mới, tải snapshot mới nhất từ Room, giữ lại `revision` đã lưu.
5. Nếu có WorkManager đang chờ đồng bộ, Room vẫn hiển thị bản mới nhất trong khi worker chạy.

**Giới hạn cần công khai cho người dùng:** Nếu bản nháp chỉ được lưu khi bấm “Lưu”, mọi ký tự chưa bấm lưu vẫn có thể mất khi tiến trình bị hủy và không có cơ chế lưu dự phòng. Việc bảo vệ UI khỏi ACK cũ không tự biến bản nháp thành dữ liệu bền vững.

### 12.1. Tránh observer Room ghi đè form đang dirty

Một bẫy khác: ViewModel collect `Flow<NoteEntity>` từ Room và **mỗi emission** đều gán `title/body` lên form.

```kotlin
// Sai hướng nếu form cho phép sửa chưa lưu:
repository.observeNote(noteId).collect { entity ->
    _uiState.update { old ->
        old.copy(
            draft = entity.toSnapshot()
        )
    }
}
```

Nếu Room emit bản N sau khi người dùng đã gõ bản N+1, đoạn trên có thể ghi đè form giống hệt trường hợp save response.

Khi observer phát bản mới, cần phân biệt:

- Form **clean**: có thể dùng dữ liệu mới để hiển thị.
- Form **dirty**: không tự ghi đè; có thể cập nhật metadata, hiển thị “Dữ liệu trên thiết bị đã thay đổi” hoặc yêu cầu giải quyết conflict.
- Bản ghi **khác ID**: phải đổi phiên làm việc hoặc điều hướng theo chủ đích.
- Revision local và server không cùng hệ: không so sánh trực tiếp.

**Một source of truth cho mỗi loại dữ liệu:** Room có thể là nguồn sự thật của bản đã commit; **draft đang nhập** là nguồn sự thật tạm thời của form cho đến khi được lưu hoặc người dùng chọn bỏ thay đổi.

## 13. Kiểm thử không phụ thuộc thời gian thực: trì hoãn ACK có chủ đích

Các race condition khó tái hiện nếu chỉ chờ mạng chậm tự nhiên. Dùng **fake repository** và `CompletableDeferred` để quyết định chính xác khi nào save hoàn tất.

### 13.1. Fake Repository giữ yêu cầu đang chờ

```kotlin
import kotlinx.coroutines.CompletableDeferred

data class PendingSave(
    val snapshot: DraftSnapshot,
    val response: CompletableDeferred<Unit> =
        CompletableDeferred()
)

class ControlledDraftRepository : DraftRepository {
    val pending = mutableListOf<PendingSave>()

    override suspend fun saveSnapshot(
        snapshot: DraftSnapshot
    ) {
        val request = PendingSave(snapshot)
        pending += request

        // Test quyết định khi nào coroutine được tiếp tục.
        request.response.await()
    }
}
```

Mỗi yêu cầu ghi nhận **snapshot thực tế**. Khi unit test gọi `response.complete(Unit)`, fake mới cho thao tác save thành công.

### 13.2. Main dispatcher rule cho ViewModel test

Vì `viewModelScope` thường sử dụng Main dispatcher, test cần thay Main bằng dispatcher của `kotlinx.coroutines.test`:

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {

    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
```

Các test nên dùng `runTest` và `runCurrent`; không cần `Thread.sleep`. Khi ViewModel/coroutine còn tồn tại, quản lý cancellation và scope theo cơ chế test phù hợp, tránh để coroutine vô hạn làm test treo.

### 13.3. Test quan trọng nhất: ACK cũ không được ghi đè B

```kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class NoteEditorViewModelTest {

    @get:Rule
    val mainRule = MainDispatcherRule()

    @Test
    fun oldSaveAckDoesNotReplaceNewEdit() = runTest {
        val repository = ControlledDraftRepository()

        val viewModel = NoteEditorViewModel(
            repository = repository,
            initialDraft = DraftSnapshot(
                noteId = "note-42",
                title = "Kotlin",
                body = "",
                revision = 0
            )
        )

        // Người dùng tạo A.
        viewModel.onTitleChange("Kotlin Flow")
        viewModel.save()
        runCurrent()

        val oldRequest = repository.pending.single()
        assertEquals(
            1L,
            oldRequest.snapshot.revision
        )

        // Khi A đang lưu, người dùng tạo B.
        viewModel.onTitleChange("Kotlin Flow nâng cao")
        assertEquals(
            2L,
            viewModel.uiState.value.draft.revision
        )

        // ACK của A về trễ.
        oldRequest.response.complete(Unit)
        runCurrent()

        val state = viewModel.uiState.value

        assertEquals(
            "Kotlin Flow nâng cao",
            state.draft.title
        )
        assertEquals(2L, state.draft.revision)
        assertEquals(1L, state.savedRevision)
        assertTrue(state.hasUnsavedChanges)
        assertFalse(state.isSaving)
        assertTrue(state.canSave)
    }
}
```

Đây là điều kiện nghiệm thu cốt lõi: **B vẫn còn**, `savedRevision` chỉ là 1, và người dùng có thể tiếp tục lưu bản mới. Test này bắt lỗi mà một test “nhấn Lưu rồi chờ thành công” thông thường không phát hiện.

### 13.4. Test lỗi của snapshot cũ

Có thể bổ sung trong cùng test class:

```kotlin
@Test
fun oldSaveErrorDoesNotOverwriteCurrentInput() = runTest {
    val repository = ControlledDraftRepository()
    val viewModel = NoteEditorViewModel(
        repository,
        DraftSnapshot(
            noteId = "note-42",
            title = "A",
            body = "",
            revision = 0
        )
    )

    viewModel.onTitleChange("A1")
    viewModel.save()
    runCurrent()

    val request = repository.pending.single()

    viewModel.onTitleChange("A2")
    request.response.completeExceptionally(
        IllegalStateException("Lỗi ghi bản A1")
    )
    runCurrent()

    val state = viewModel.uiState.value
    assertEquals("A2", state.draft.title)
    assertEquals(2L, state.draft.revision)
    assertEquals(0L, state.savedRevision)
    assertTrue(state.hasUnsavedChanges)
    assertFalse(state.isSaving)
}
```

Lỗi của snapshot A1 không sửa tiêu đề A2 và không được đánh dấu A2 đã lưu. Trong ví dụ ViewModel, `saveError` chỉ được gán cho bản hiện hành nếu revision còn khớp; sản phẩm thực tế có thể chọn một thông báo nhẹ rằng lần lưu trước thất bại mà không gắn lỗi trực tiếp với nội dung mới.

### 13.5. Test Room không giảm revision

Với database test dùng Room in-memory:

```kotlin
// Pseudocode cho thứ tự ghi ở tầng persistence.
// Tạo RoomDraftRepository với database in-memory.

repository.saveSnapshot(
    DraftSnapshot("note-42", "Bản mới", "", 2)
)

repository.saveSnapshot(
    DraftSnapshot("note-42", "Bản cũ", "", 1)
)

// DAO đọc lại phải có:
// title = "Bản mới"
// revision = 2
```

Bài test này phải chạy trong môi trường có Room database thực hoặc fake DAO mô phỏng đúng điều kiện SQL. **Không coi pseudocode này là JUnit test chạy độc lập**; nó minh họa expected invariant của tầng lưu trữ.

### 13.6. Test thao tác Lưu lặp

Với `reserveSnapshotForSave()`, gọi `save()` hai lần liên tiếp trước khi coroutine thứ nhất hoàn tất. Sau `runCurrent()`, fake repository phải nhận **đúng một yêu cầu**. Bản nháp vẫn có thể thay đổi khi save đang chạy, nhưng không tạo thêm yêu cầu cho tới khi yêu cầu trước kết thúc.

Nếu sản phẩm dùng autosave thay vì nút Lưu, cần kiểm tra chính sách queue/conflate riêng và xác nhận revision cuối cùng cuối cùng được lưu; không suy điều đó từ test này.

## 14. Ma trận kiểm thử theo thứ tự sự kiện

Một bộ test tốt phải bao gồm cả success, failure và thay đổi nội dung trong lúc chờ.

| Tình huống | Thứ tự sự kiện | Kỳ vọng |
| --- | --- | --- |
| Lưu khi không sửa thêm | Sửa A → save A → ACK A | Bản hiện tại A được đánh dấu đã lưu. |
| **ACK cũ đến muộn** | Sửa A → save A → sửa B → ACK A | Giữ B; A được lưu, B vẫn dirty. |
| Lỗi cũ đến muộn | Sửa A → save A → sửa B → lỗi A | Giữ B; không áp lỗi A như lỗi nội dung B. |
| Bấm Lưu hai lần | Sửa A → save → save trước ACK | Theo chính sách một-save-at-a-time, chỉ một request được gửi. |
| Sửa khi đang lưu | Save A → thay tiêu đề/nội dung nhiều lần | Input không bị khóa; revision tăng đúng với thay đổi. |
| Lưu xong bản mới | ACK A → save B → ACK B | `savedRevision == draft.revision` nếu không sửa thêm. |
| Kết quả Room phát muộn | Sửa B → observer phát bản A | Không tự ghi đè form đang dirty bằng A. |
| Ghi DB cũ sau ghi mới | Save revision 2 → save revision 1 | Room giữ revision 2. |
| Nhiều request network | Gửi A, B → ACK B, ACK A | Không hạ trạng thái B và không ghi server lùi nếu có OCC/ordering. |
| Xoay màn hình khi save | Save A → Activity recreation → sửa B | ViewModel/state theo scope hợp lệ; không mất B. |
| Process death | Bản nháp đã commit vào Room → tiến trình bị hủy | Mở lại đọc nội dung/revision từ Room; không dựa vào ViewModel cũ. |
| Mất mạng | Lưu Room thành công, server chưa ACK | Hiển thị “Đã lưu trên thiết bị, chờ đồng bộ”. |

Nếu chỉ cần một test ưu tiên cao nhất cho bài học, hãy chọn **ACK A về sau khi B đã được nhập**. Đó là kịch bản trực tiếp thể hiện mục tiêu “giữ bản sửa mới”.

## 15. Bài thực hành: ba phiên bản của một ghi chú

### 15.1. Dữ kiện ban đầu

Người dùng mở một ghi chú `note-17`. Dữ liệu đã lưu trong Room:

```text
noteId        = "note-17"
title         = "Compose"
body          = "Bản nháp"
revision      = 10
savedRevision = 10
```

Người dùng thao tác theo thứ tự:

1. Sửa tiêu đề thành **“Compose UI”** → revision 11.
2. Nhấn **Lưu** → gửi snapshot revision 11.
3. Trong lúc save đang chờ, sửa tiêu đề thành **“Compose UI state”** → revision 12.
4. Tiếp tục sửa nội dung thành **“Bản nháp mới”** → revision 13.
5. Repository trả kết quả **lưu revision 11 thành công**.
6. Người dùng nhấn **Lưu** lần nữa → gửi snapshot revision 13.
7. Repository xác nhận revision 13 thành công.

**Giả định:** Người dùng không sửa thêm sau bước 4; mỗi lần thay đổi có ý nghĩa tăng revision 1; repository tuân thủ quy tắc không ghi snapshot cũ đè snapshot mới; chỉ có một save đang chạy trong ViewModel tại một thời điểm.

### 15.2. Nhiệm vụ

1. Sau bước 4, `draft.revision`, `savingRevision` và `savedRevision` là bao nhiêu?
2. Sau bước 5, **tiêu đề và body phải là gì**? Có được lấy nội dung từ response revision 11 để ghi vào form không?
3. Sau bước 5, `hasUnsavedChanges` có giá trị nào?
4. Snapshot ở bước 6 phải mang `revision` nào và nội dung nào?
5. Sau bước 7, khi không sửa thêm, `savedRevision` và `hasUnsavedChanges` là gì?
6. Nếu repository trả lỗi của revision 11 tại bước 5, nội dung revision 13 có được sửa hoặc xóa không?
7. Nếu một writer ngoài ViewModel cố ghi revision 11 **sau khi** Room đã lưu revision 13, DAO nên làm gì?
8. Nếu server ACK revision 11 về sau server ACK revision 13, client có được coi bản server là revision 11 không? Điều kiện nào bảo vệ dữ liệu phía server?
9. Nêu một lý do vì sao `StateFlow.update` không tự động sửa được race condition.
10. Thiết kế một unit test bằng `CompletableDeferred` để tái hiện bước 3–5 mà không ngủ chờ thời gian thực.

### 15.3. Tự đối chiếu

<details>
<summary>Xem đáp án tham khảo</summary>

**1.** Sau bước 4: `draft.revision = 13`, `savingRevision = 11`, `savedRevision = 10`. Bản nháp hiển thị đã tiến hơn snapshot đang được lưu.

**2.** Sau khi ACK 11 về: tiêu đề vẫn là **“Compose UI state”**, body vẫn là **“Bản nháp mới”**. Không dùng phản hồi 11 để gán lại field của revision 13. `savingRevision` trở về `null`; `savedRevision` tăng thành 11.

**3.** `hasUnsavedChanges = true` vì `13 > 11`.

**4.** Bước 6 gửi snapshot revision **13**, tiêu đề **“Compose UI state”**, body **“Bản nháp mới”**.

**5.** ACK 13 về khi không có sửa mới: `savedRevision = 13`, `draft.revision = 13`, `hasUnsavedChanges = false`. Lúc này mới có thể báo “Đã lưu bản hiện tại trên thiết bị”.

**6.** Không. Lỗi 11 không cho phép xóa hoặc thay nội dung 13. Form vẫn dirty và có thể lưu lại snapshot mới.

**7.** DAO có điều kiện `WHERE revision < :newRevision`, nên không cập nhật nếu revision Room đã là 13 mà snapshot mới đến chỉ mang 11.

**8.** Không. Client cần gắn ACK với mutation/revision phù hợp và tránh hạ trạng thái mới nhất. Muốn bảo vệ **server** khỏi áp A sau B, dùng serialization theo note, optimistic concurrency server version/ETag hoặc giao thức giải quyết xung đột phù hợp. Chỉ kiểm tra state trong ViewModel không đủ.

**9.** `update` cung cấp phép chuyển state nguyên tử, nhưng nếu code bên trong vẫn gán `draft.title = oldResponse.title` thì logic vẫn sai.

**10.** Fake Repository lưu snapshot 11 và đợi `CompletableDeferred`. Trong lúc chờ, gọi `onTitleChange`/`onBodyChange` để tạo revision 13. Hoàn tất deferred, dùng `runCurrent()` rồi assert nội dung 13 còn nguyên, `savedRevision = 11` và form dirty.

</details>

## 16. Những lỗi thường gặp và hướng sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gán toàn bộ response save vào UI state | ACK A ghi đè bản nháp B. | Chỉ cập nhật metadata của revision A; giữ draft đang nhập. |
| Chỉ dùng `isSaving: Boolean` | Không biết phản hồi ứng với bản nào. | Gắn `savingRevision` hoặc request token với snapshot. |
| Không có revision | Khó phân biệt bản hiện hành với bản đã gửi. | Số phiên bản tăng dần theo từng bản nháp. |
| Chụp snapshot sau khi gọi suspend | Dữ liệu có thể đã đổi trong lúc chờ. | Chụp dữ liệu **trước** khi bắt đầu I/O bất đồng bộ. |
| Dùng đối tượng mutable làm snapshot | Request vô tình thay nội dung sau khi gửi. | Dùng data class bất biến và sao chép collection cần thiết. |
| Đánh dấu “Đã lưu” khi ACK bản cũ tới | Người dùng tưởng B đã được lưu. | Kiểm tra `draft.revision == savedRevision`. |
| Điều hướng khỏi form ngay khi save A xong | Mất bản B chưa lưu. | Chỉ điều hướng khi phiên bản hiện hành đã được xác nhận hoặc có chính sách autosave. |
| Bấm Lưu liên tục gây nhiều request | Dữ liệu ghi có thể đảo thứ tự. | Reserve in-flight snapshot, serialize hoặc thiết kế queue. |
| `collectLatest` dùng cho mọi thao tác ghi | Hủy coroutine không chắc hủy side effect. | Quản lý revision và write ordering tại repository/server. |
| Room `upsert` mọi snapshot không xét revision | Bản ghi cũ ghi đè bản mới trên đĩa. | Conditional update/transaction/compare-and-set. |
| Observer Room luôn ghi đè form | Emission của dữ liệu cũ xóa bản đang sửa. | Phân biệt committed entity và dirty draft. |
| Reset revision về 0 sau process death | DAO bỏ nhầm bản sửa mới; so phiên bản sai. | Load revision persisted hoặc cấp revision trong database. |
| ACK cục bộ được coi là server ACK | Hiển thị sai “Đã đồng bộ”. | Tách local persistence và remote synchronization. |
| Dùng timestamp client làm revision phân tán | Clock skew và thứ tự mạng gây sai. | ETag/server version/mutation ID theo giao thức. |
| Unit test chỉ đợi save thành công | Không tái hiện thứ tự phản hồi lỗi. | Fake deferred và test ACK đến sau edit mới. |

## 17. Checklist trước khi đưa vào ứng dụng thực tế

- [ ] Mỗi bản nháp có ID ổn định và revision có phạm vi rõ.
- [ ] Khi người dùng sửa nội dung, revision tăng đúng lúc.
- [ ] Snapshot gửi repository là bất biến và được chụp **trước** I/O.
- [ ] ViewModel phân biệt draft đang nhập, revision đã lưu và revision đang lưu.
- [ ] Kết quả của phiên bản cũ không thay tiêu đề/body của phiên bản mới.
- [ ] Save success chỉ đánh dấu **phiên bản thực sự được xác nhận**.
- [ ] Save failure cũ không bị gán nhầm thành lỗi validation của nội dung mới.
- [ ] UI không tuyên bố “đã lưu hết” khi `draft.revision > savedRevision`.
- [ ] Nút Lưu được chống double tap hoặc có chính sách queue rõ.
- [ ] Nếu autosave, có cơ chế gộp bản sửa và ghi bản mới nhất sau khi cần thiết.
- [ ] Room bảo vệ khỏi writer cũ ghi đè dữ liệu mới.
- [ ] Revision không bị reset thiếu kiểm soát khi tạo lại ViewModel.
- [ ] Observer Room không tự ghi đè dirty form.
- [ ] Tách trạng thái “đã lưu cục bộ” và “đã đồng bộ server”.
- [ ] Với remote sync, có chính sách ordering, idempotency và conflict phù hợp.
- [ ] Bản nháp quan trọng có chiến lược lưu bền vững khi process death.
- [ ] Có test ACK cũ sau chỉnh sửa mới, lỗi cũ, double save và lưu lại revision mới.
- [ ] Có integration test Room không giảm revision.
- [ ] Các callback Compose chỉ gửi ý định; ViewModel/repository sở hữu logic lưu.
- [ ] Trải nghiệm thông báo và điều hướng không làm mất bản mới.

## 18. Tài liệu tham khảo

- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): mô hình UI state và luồng dữ liệu một chiều.
- [Android Developers — State holders and UI state](https://developer.android.com/topic/architecture/ui-layer/stateholders): ViewModel, state holders và phạm vi trách nhiệm.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): vòng đời ViewModel và các trách nhiệm.
- [Android Developers — State in Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state hoisting và quan sát state.
- [Android Developers — Collect flows with lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines): ViewModel scope và lifecycle-aware collection.
- [Kotlin Coroutines — StateFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/-state-flow/): `MutableStateFlow`, `compareAndSet`, `update`.
- [Kotlin Coroutines — Testing](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, `StandardTestDispatcher`, quản lý thời gian ảo.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): transaction và cập nhật dữ liệu bền vững.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu cục bộ và đồng bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền khi màn hình không còn hoạt động.

**Ghi nhớ:** Hãy để **bản nháp mới nhất** là dữ liệu mà người dùng đang sửa, còn **phản hồi lưu** chỉ xác nhận snapshot mà thao tác đó đã nhận. Với `ViewModel + StateFlow`, dùng revision và snapshot bất biến để giữ B khi ACK A đến muộn. Với `Room`, cần bảo vệ revision khi ghi xuống đĩa; với `WorkManager` và server, cần chính sách ACK/ordering/conflict riêng. Cách phân tầng này giúp người dùng không mất sửa đổi chỉ vì một tác vụ bất đồng bộ trả kết quả chậm.
