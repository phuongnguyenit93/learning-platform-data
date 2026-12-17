# Kiểm tra hiệu ứng không gửi lại thao tác lưu khi recomposition

**Chương:** Trạng thái Compose  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Phân biệt việc **vẽ lại giao diện** với **thực hiện thao tác lưu**, chọn nơi xử lý side effect, và viết kiểm thử chứng minh recomposition không tự gọi `save()` thêm lần nào.

Ứng dụng Android thường hiển thị một form chỉnh sửa ghi chú, bài học hoặc cấu hình người dùng. Khi người dùng thay đổi một trường nhập, tải dữ liệu xong hoặc chuyển sang trạng thái “Đã lưu”, Jetpack Compose có thể chạy lại một số hàm `@Composable`. Đây là cơ chế **recomposition** bình thường để giao diện phản ánh trạng thái mới.

Điều không được xảy ra là: **chỉ vì giao diện chạy lại mà ứng dụng lại lưu dữ liệu thêm một lần**. Gửi lặp yêu cầu có thể tạo hai bản ghi, hai thông báo, hai sự kiện phân tích hoặc làm tăng số phiên bản không cần thiết. Bài này sử dụng Kotlin, Compose, ViewModel, StateFlow và repository giả để xây dựng, kiểm tra và sửa tình huống đó.

## 1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích recomposition diễn ra khi nào và vì sao thân hàm composable cần tránh side effect.
2. Phân biệt **state** (dữ liệu cần hiển thị) và **event** (hành động phát sinh một lần từ người dùng).
3. Biết khi nào dùng callback `onClick`, `viewModelScope`, `LaunchedEffect`, `SideEffect`, `DisposableEffect` và `rememberCoroutineScope`.
4. Thiết kế luồng **bấm Lưu → ViewModel → repository → UI state** để việc lưu không bị kích hoạt bởi recomposition.
5. Chặn lần bấm Lưu trùng trong lúc yêu cầu trước chưa kết thúc, xử lý kết quả thành công/thất bại và để cancellation hoạt động đúng.
6. Viết Compose UI test tạo nhiều lượt recomposition có kiểm soát, xác minh số lần repository nhận `save()` vẫn là một sau một lần nhấn.
7. Phân biệt **không lưu lặp do recomposition** với **chống trùng khi retry mạng, tái tạo tiến trình hoặc gửi yêu cầu từ nhiều thiết bị**.

**Kiến thức cần có:** `@Composable`, `remember`, `mutableStateOf`, `Button`, `TextField`, ViewModel cơ bản, coroutine `launch` và `StateFlow`. Dự án Android Studio đã có Kotlin, Jetpack Compose, Material 3 và môi trường chạy test trên thiết bị hoặc emulator.

## 2. Recomposition không phải là sự kiện người dùng

### 2.1. Khi nào Compose có thể chạy lại một hàm?

Compose theo dõi các giá trị state được đọc trong giao diện. Khi những giá trị ảnh hưởng đến giao diện thay đổi, framework có thể **recompose những phần cần cập nhật**. Recomposition có thể xảy ra khi:

- người dùng gõ thêm một ký tự vào ô nhập;
- ViewModel đổi `Loading` thành `Success`;
- một bộ đếm hoặc thông báo trên màn hình thay đổi;
- parent truyền tham số mới xuống composable;
- giao diện cập nhật theo thay đổi khác trong cây state.

Không nên giả định rằng **mọi** composable luôn được chạy lại: Compose có thể **bỏ qua** các composable không cần cập nhật. Một lượt recomposition còn có thể bị hủy trước khi áp dụng. Vì vậy, mã dựng giao diện nên nhanh, có tính lặp an toàn (*idempotent*) và không tự thực hiện thao tác nghiệp vụ có tác dụng bên ngoài.

```kotlin
@Composable
fun Greeting(name: String) {
    Text("Xin chào $name")
}
```

Hàm này chỉ mô tả giao diện. Dù được gọi lại với cùng giá trị, nó không ghi file, không gửi API và không thay đổi database.

### 2.2. Side effect là gì?

Trong ngữ cảnh bài này, **side effect** là hành động tác động ra ngoài quá trình mô tả giao diện, chẳng hạn:

- gọi API lưu ghi chú;
- ghi vào Room hoặc SharedPreferences;
- gửi một sự kiện thanh toán hoặc analytics;
- đăng ký một listener của hệ thống;
- hiển thị snackbar hoặc điều hướng dưới dạng hành động một lần.

Không phải mọi side effect đều sai. Điều quan trọng là **nó được khởi phát trong môi trường có vòng đời và điều kiện thực thi được kiểm soát**.

### 2.3. Lỗi: gọi lưu trực tiếp trong thân composable

Giả sử `editorViewModel` có hàm `saveDraft()`:

```kotlin
@Composable
fun WrongEditor(editorViewModel: EditorViewModel) {
    val state by editorViewModel.uiState.collectAsStateWithLifecycle()

    // SAI: có thể được gọi mỗi khi hàm này recompose.
    if (state.text.isNotBlank()) {
        editorViewModel.saveDraft()
    }

    Text("Ghi chú: " + state.text)
}
```

`EditorViewModel` ở ví dụ lỗi này là lớp giả định để giải thích; lớp ViewModel có thể chạy thật sẽ được xây dựng ở mục 5.

Nếu `saveDraft()` đổi trạng thái từ `Idle` sang `Saving` và sau đó `Success`, chính các thay đổi state có thể gây recomposition và gọi `saveDraft()` tiếp. Dùng một cờ `isSaving` trong ViewModel có thể chặn lần gọi lúc đang lưu, nhưng khi việc lưu hoàn tất, mã trong thân composable vẫn là nguồn phát sự kiện sai.

**Quy tắc:** Thân composable nên mô tả giao diện theo state hiện tại. Hành động **“Lưu ngay”** phải bắt nguồn từ một event rõ ràng hoặc một quy trình side effect có chủ đích và được kiểm soát.

## 3. State đi xuống, event đi lên

Một luồng dữ liệu một chiều dễ kiểm soát có dạng:

```text
              NoteEditorViewModel
            StateFlow<NoteEditorUiState>
                       |
              state được quan sát
                       v
                  Compose UI
                 TextField/Button
                       |
       onValueChange / onClick callback
                       |
                       v
                ViewModel xử lý
                       |
                 repository.save()
                       |
                 kết quả/lỗi
                       |
                       v
               cập nhật UI state
                       |
              Compose recompose
           (CHỈ vẽ lại thông báo)
```

Trong mô hình này:

- **State** gồm văn bản hiện tại, trạng thái đang lưu, thông báo thành công/thất bại và bộ đếm minh họa.
- **Event** gồm `onTextChange(newValue)` và `onSaveClicked()`.
- **ViewModel** quyết định có gọi repository hay không, quản lý coroutine và công bố trạng thái mới.
- **Composable** nhận state để hiển thị, đồng thời chuyển sự kiện người dùng qua callback.

Thay đổi `state.message` từ `null` thành `"Đã lưu"` làm Compose cập nhật phần thông báo, **không** được xem như một yêu cầu lưu mới.

| Tín hiệu | Ý nghĩa | Có nên tự gọi `save()`? |
| --- | --- | --- |
| Composable được chạy lại | Framework cần dựng UI theo state | **Không** |
| `TextField` gọi `onValueChange` | Người dùng/chương trình thay giá trị nhập | Chưa; chỉ cập nhật state, trừ khi sản phẩm chủ đích thiết kế autosave |
| `Button` gọi `onClick` | Người dùng yêu cầu lưu | **Có**, thông qua ViewModel hoặc tầng xử lý có owner rõ |
| ViewModel chuyển sang `Saving` | Đang xử lý yêu cầu đã nhận | **Không** gửi thêm |
| ViewModel chuyển sang `Saved` | Yêu cầu trước đã thành công | **Không** gửi thêm |
| UI rời màn hình rồi quay lại | Composable có thể được tạo mới | **Không** tự gửi lại yêu cầu cũ nếu chưa có event mới |

## 4. Hiểu đúng các Effect API

Compose có các API xử lý side effect, nhưng **không phải Effect nào cũng thích hợp cho lệnh lưu do người dùng bấm**.

| API | Khi nào chạy/lặp lại | Mục đích phù hợp | Cần tránh |
| --- | --- | --- | --- |
| Callback `onClick`, `onValueChange` | Khi event tương ứng được phát | Gửi hành động người dùng đến ViewModel | Gọi trực tiếp repository ở nhiều nơi hoặc phát event trong thân composable |
| `LaunchedEffect(key)` | Khi vào Composition; hủy/khởi chạy lại nếu key thay đổi; hủy khi rời Composition | Tải dữ liệu phụ thuộc ID màn hình, animation, hiệu ứng suspend theo vòng đời UI | Coi đây là “bộ đảm bảo chỉ gửi save đúng một lần mãi mãi” |
| `SideEffect` | Sau **mỗi lượt composition thành công** có liên quan | Đồng bộ thuộc tính UI sang một đối tượng bên ngoài khi thao tác lặp được lành tính | Gửi yêu cầu lưu không được phép lặp |
| `DisposableEffect(key)` | Thiết lập khi vào/đổi key; chạy `onDispose` khi rời/đổi key | Đăng ký và gỡ listener, observer | Dùng để lưu trong cleanup mà chưa xét việc bị gọi nhiều lần |
| `rememberCoroutineScope()` | Scope sống cùng vị trí composable, dùng để launch khi callback diễn ra | Snackbar, scroll/animation phát sinh từ UI | Sở hữu thao tác nghiệp vụ phải sống lâu hơn màn hình |
| `viewModelScope` | Scope của ViewModel, hủy khi ViewModel được clear | Xử lý save, load và các nghiệp vụ gắn với màn hình | Công việc cần bền vững qua process death |
| `rememberUpdatedState` | Giữ tham chiếu đến giá trị mới trong hiệu ứng không muốn restart | Callback hiện hành trong listener/tác vụ dài | Coi như cờ chống gọi lại API |

### 4.1. Một điểm dễ hiểu sai về LaunchedEffect

```kotlin
LaunchedEffect(noteId) {
    viewModel.loadNote(noteId)
}
```

Đoạn này có thể hợp lý để nạp ghi chú theo `noteId`, nếu ViewModel **không đồng thời khởi động cùng lần tải ở chỗ khác**. Với **cùng key và khi call site vẫn ở trong Composition**, recomposition thông thường **không** tự restart `LaunchedEffect`. Nó chạy lại khi key đổi hoặc effect rời Composition rồi được thêm lại.

Ngược lại:

```kotlin
// Thiết kế không phù hợp với nút "Lưu" thủ công:
LaunchedEffect(Unit) {
    viewModel.onSaveClicked()
}
```

Đoạn này gửi yêu cầu lúc giao diện vừa xuất hiện, kể cả khi người dùng chưa bấm Lưu. Khi composable rời Composition và xuất hiện lại, `LaunchedEffect(Unit)` có thể được chạy thêm lần nữa. `Unit` chỉ là key ổn định **trong một vòng đời effect**, không phải mã bảo đảm thao tác lưu chỉ diễn ra một lần xuyên suốt ứng dụng.

Tương tự, `LaunchedEffect(text) { save(text) }` không chạy lại chỉ vì recomposition với cùng `text`, nhưng sẽ chạy khi `text` đổi. Đó là **autosave theo dữ liệu**, không phải “Lưu khi bấm nút”; nếu muốn autosave, cần thiết kế debounce, huỷ/đặt hàng đợi, xử lý ghi đè và idempotency riêng.

### 4.2. Tại sao SideEffect không dùng để lưu?

```kotlin
@Composable
fun WrongSaveInSideEffect(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    SideEffect {
        viewModel.onSaveClicked() // SAI mục đích: chạy sau các lượt composition thành công.
    }
    Text(state.message ?: "Sẵn sàng")
}
```

`SideEffect` thích hợp khi cần cập nhật một giá trị **được phép cập nhật lặp lại** vào đối tượng không thuộc Compose (ví dụ thuộc tính phân loại của analytics). Lưu dữ liệu mỗi lượt thành công không phải thao tác có thể lặp vô hạn một cách an toàn.

## 5. Bài thực hành chính: form ghi chú chỉ lưu khi bấm nút

**Bối cảnh:** Ứng dụng học Android cho phép ghi ghi chú về Kotlin/Compose. Người dùng chỉnh sửa nội dung rồi bấm **Lưu ghi chú**. Màn hình cần hiển thị trạng thái đang lưu và kết quả. Khi UI tự cập nhật do những trạng thái đó, repository **không được nhận thêm lệnh lưu**.

Ta dùng repository trong bộ nhớ và `delay` giả lập thao tác I/O để chạy ví dụ. Trong ứng dụng thực tế, repository có thể ghi vào Room hoặc gửi API mạng. Các ví dụ đặt trong package `com.example.learning`; đổi package phù hợp với dự án của bạn.

### 5.1. Định nghĩa repository và ViewModel

Tạo file `NoteEditorViewModel.kt`:

```kotlin
package com.example.learning

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

interface NoteRepository {
    suspend fun save(noteId: String, text: String)
}

class InMemoryNoteRepository : NoteRepository {
    private val stored = mutableMapOf<String, String>()

    override suspend fun save(noteId: String, text: String) {
        // Giả lập thao tác không chặn main thread.
        delay(350)
        stored[noteId] = text
    }

    fun read(noteId: String): String? = stored[noteId]
}

data class NoteEditorUiState(
    val text: String = "Ghi chú về Jetpack Compose",
    val isSaving: Boolean = false,
    val message: String? = null,
    val completedSaves: Int = 0
)

class NoteEditorViewModel(
    private val repository: NoteRepository = InMemoryNoteRepository()
) : ViewModel() {
    private val _uiState = MutableStateFlow(NoteEditorUiState())
    val uiState: StateFlow<NoteEditorUiState> = _uiState.asStateFlow()

    fun onTextChanged(newText: String) {
        // Quy tắc ví dụ: khóa sửa trong lúc lưu để tránh thông báo
        // "Đã lưu" cho một phiên bản khác với nội dung đang hiển thị.
        if (_uiState.value.isSaving) return

        _uiState.update {
            it.copy(text = newText, message = null)
        }
    }

    fun onSaveClicked() {
        val current = _uiState.value

        // Bảo vệ cả tầng logic, ngoài việc disable Button trên UI.
        if (current.isSaving) return

        val textToSave = current.text.trim()
        if (textToSave.isEmpty()) {
            _uiState.update {
                it.copy(message = "Hãy nhập nội dung trước khi lưu")
            }
            return
        }

        // Cập nhật đồng bộ trên luồng event UI trước khi launch coroutine:
        // nút sẽ bị vô hiệu hóa và lần nhấn ngay sau được chặn.
        _uiState.update {
            it.copy(isSaving = true, message = null)
        }

        viewModelScope.launch {
            try {
                repository.save(noteId = "note-009", text = textToSave)

                _uiState.update {
                    it.copy(
                        isSaving = false,
                        message = "Đã lưu ghi chú",
                        completedSaves = it.completedSaves + 1
                    )
                }
            } catch (error: IOException) {
                _uiState.update {
                    it.copy(
                        isSaving = false,
                        message = error.message ?: "Không thể lưu ghi chú"
                    )
                }
            }
        }
    }
}
```

**Những điểm bảo đảm không lưu lại do recomposition:**

1. `repository.save(...)` chỉ xuất hiện trong `onSaveClicked()` của ViewModel, được khởi phát từ một event cụ thể.
2. `_uiState.update { ... }` tạo dữ liệu cho UI, không chứa lời gọi lưu nào.
3. Khi trạng thái đổi từ `isSaving = true` sang `false`, Compose đọc và vẽ lại theo state; nó không tự gọi `onSaveClicked()`.
4. `isSaving` được đặt trước lúc khởi chạy coroutine để một lần bấm nhanh nữa được chặn tại ViewModel; nút UI cũng bị disable trong thời gian chờ.
5. `textToSave` được chụp tại thời điểm nhấn, vì vậy một yêu cầu cụ thể dùng đúng phiên bản dữ liệu đã được người dùng chấp nhận.
6. `IOException` là lỗi I/O dự kiến; `CancellationException` không bị bắt nên việc hủy coroutine theo vòng đời ViewModel tiếp tục hoạt động.

Trong ví dụ đơn giản này, `onSaveClicked()` được gọi từ callback UI trên main thread. Nếu ứng dụng có nhiều nguồn có thể gọi nó đồng thời từ các thread khác nhau, một cặp thao tác `if (isSaving)` rồi `update` chưa phải khóa đồng bộ nguyên tử; cần bảo vệ bằng mutex, actor hoặc cơ chế serialization phù hợp.

**Lưu ý quan trọng:** `InMemoryNoteRepository` chỉ giữ dữ liệu trong RAM, phục vụ bài thực hành và unit test. Nó **không** bảo đảm lưu khi process bị kết thúc. Với ứng dụng thật, thay bằng Room, DataStore hoặc API backend có chính sách lỗi/đồng bộ tương ứng.

### 5.2. Thành phần Compose chỉ nhận state và callback

Tạo file `NoteEditorScreen.kt`:

```kotlin
package com.example.learning

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@Composable
fun NoteEditorRoute(
    vm: NoteEditorViewModel = viewModel()
) {
    val state by vm.uiState.collectAsStateWithLifecycle()

    NoteEditorContent(
        title = "Soạn ghi chú học Android",
        state = state,
        onTextChange = vm::onTextChanged,
        onSaveClick = vm::onSaveClicked
    )
}

@Composable
fun NoteEditorContent(
    title: String,
    state: NoteEditorUiState,
    onTextChange: (String) -> Unit,
    onSaveClick: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text(title, style = MaterialTheme.typography.titleLarge)

        OutlinedTextField(
            value = state.text,
            onValueChange = onTextChange,
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth(),
            enabled = !state.isSaving,
            minLines = 3
        )

        Button(
            onClick = onSaveClick,
            enabled = !state.isSaving
        ) {
            Text(if (state.isSaving) "Đang lưu..." else "Lưu ghi chú")
        }

        if (state.isSaving) {
            CircularProgressIndicator()
        }

        state.message?.let { message ->
            Text(message)
        }

        Text("Số lượt lưu thành công: " + state.completedSaves)
    }
}
```

Đưa `NoteEditorRoute()` vào `setContent { MaterialTheme { NoteEditorRoute() } }` hoặc destination Navigation Compose đang có. Giao diện sẽ sử dụng trạng thái mặc định, hiển thị nội dung mẫu và chờ người dùng bấm Lưu.

**Điểm cần nhìn trên code:** `NoteEditorContent` không biết repository là gì và không gọi API lưu. Nó chỉ có `state`, `onTextChange` và `onSaveClick`; do vậy, ngay cả khi nội dung được render nhiều lần, bản thân việc render không phát yêu cầu ghi dữ liệu.

### 5.3. Diễn tiến sau một lần bấm Lưu

```text
T0  Màn hình hiển thị: isSaving=false, completedSaves=0
    Repository chưa nhận save()

T1  Người dùng bấm "Lưu ghi chú"
    -> onSaveClick -> ViewModel.onSaveClicked()
    -> isSaving=true
    -> viewModelScope.launch { repository.save(...) }

T2  Compose đọc state mới, hiển thị "Đang lưu..."
    -> RECOMPOSITION
    -> Không gọi save() thêm lần nào

T3  Repository trả thành công
    -> ViewModel: isSaving=false, completedSaves=1
    -> message="Đã lưu ghi chú"

T4  Compose đọc state mới, hiển thị "Đã lưu ghi chú"
    -> RECOMPOSITION
    -> Không gọi save() thêm lần nào
```

Một lần bấm tương ứng **một lần gọi repository** trong tình huống mẫu. Nếu sau đó người dùng chủ động bấm Lưu lần nữa, đó là một **event thứ hai**, không phải lỗi recomposition. Bài kiểm thử phải phân biệt rõ hai nguyên nhân.

## 6. Kiểm tra bằng Compose UI test: ép giao diện cập nhật nhưng không lưu lại

Quan sát bằng mắt chưa đủ: màn hình có thể hiển thị đúng nhưng repository đã bị gọi thêm ở phía sau. Cần một **test double** ghi đếm mỗi lần `save()`.

### 6.1. Chuẩn bị dependency kiểm thử

Trong module Android, dùng các thư viện tương thích với cấu hình Compose BOM và AndroidX Lifecycle hiện có, gồm:

- `androidx.compose.ui:ui-test-junit4` trong `androidTestImplementation`;
- `androidx.compose.ui:ui-test-manifest` trong `debugImplementation` nếu cấu hình dự án yêu cầu;
- JUnit 4 trong `androidTestImplementation`;
- một test runner Android phù hợp và cấu hình `testInstrumentationRunner`;
- `androidx.lifecycle:lifecycle-runtime-compose` cho `collectAsStateWithLifecycle()` và `lifecycle-viewmodel-compose` cho `viewModel()`.

Kiểm tra dependency theo version catalog hoặc BOM của dự án, không cần chép số phiên bản cứng từ bài này. Đặt test trong `app/src/androidTest/java/com/example/learning/NoteEditorRecompositionTest.kt`.

### 6.2. Fake repository và test chính

```kotlin
package com.example.learning

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

private class CountingNoteRepository : NoteRepository {
    var saveCalls: Int = 0
        private set

    override suspend fun save(noteId: String, text: String) {
        saveCalls++
        // Fake hoàn tất ngay, để test tập trung vào recomposition.
    }
}

class NoteEditorRecompositionTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun recompositionDoesNotResendSave() {
        val fake = CountingNoteRepository()
        val vm = NoteEditorViewModel(fake)

        // Thay đổi tick bắt NoteEditorContent nhận title mới.
        val tick = mutableIntStateOf(0)

        rule.setContent {
            val state by vm.uiState.collectAsStateWithLifecycle()

            MaterialTheme {
                Column {
                    Text("Phiên kiểm tra: " + tick.intValue)
                    NoteEditorContent(
                        title = "Ghi chú lần " + tick.intValue,
                        state = state,
                        onTextChange = vm::onTextChanged,
                        onSaveClick = vm::onSaveClicked
                    )
                }
            }
        }

        rule.runOnIdle {
            assertEquals(0, fake.saveCalls)
        }

        // Đổi một tham số của chính NoteEditorContent nhiều lần.
        repeat(5) {
            rule.runOnIdle { tick.intValue += 1 }
            rule.waitForIdle()
        }
        rule.runOnIdle {
            assertEquals(0, fake.saveCalls)
        }

        rule.onNodeWithText("Lưu ghi chú").performClick()
        rule.waitForIdle()
        rule.runOnIdle {
            assertEquals(1, fake.saveCalls)
        }

        // Cưỡng bức nhiều lượt cập nhật sau khi đã lưu.
        repeat(5) {
            rule.runOnIdle { tick.intValue += 1 }
            rule.waitForIdle()
        }
        rule.runOnIdle {
            assertEquals(1, fake.saveCalls)
        }
    }
}
```

**Test này chứng minh điều gì?**

1. Không bấm Lưu: ngay cả khi `NoteEditorContent` nhận tiêu đề mới nhiều lần, repository không nhận request.
2. Bấm đúng một lần: `fake.saveCalls == 1`.
3. Sau lần bấm, khi state `isSaving`/`message`/`completedSaves` thay đổi và nhiều lần recomposition tiếp diễn: `fake.saveCalls` **vẫn bằng 1**.
4. Fake lưu hoàn tất tức thời nên test không phụ thuộc vào kết nối mạng hoặc thời gian chờ thực.

Thay `NoteEditorContent` trong test bằng một composable **lưu trong thân hàm** sẽ khiến test bộc lộ lỗi: số lần gọi có thể tăng khi thay `tick` hoặc khi kết quả lưu làm state thay đổi. Đây là một **hồi quy** mà test giúp phát hiện.

Compose test rule mặc định đồng bộ hóa với UI để kiểm tra trạng thái sau các thay đổi; `runOnIdle` và `waitForIdle` giúp test chờ cây Compose xử lý cập nhật. Không nên dùng `Thread.sleep(...)` để đoán thời điểm recomposition.

### 6.3. Kiểm tra nhấn liên tiếp khi yêu cầu còn chạy

Recomposition và **double tap** là hai nguồn gọi lặp khác nhau. Với test thứ hai, giữ repository ở trạng thái chưa hoàn tất:

```kotlin
// Các import bổ sung cho test:
import androidx.compose.ui.test.assertIsNotEnabled
import kotlinx.coroutines.CompletableDeferred

private class PendingNoteRepository : NoteRepository {
    val release = CompletableDeferred<Unit>()
    var saveCalls = 0
        private set

    override suspend fun save(noteId: String, text: String) {
        saveCalls++
        release.await() // Chờ test chủ động cho hoàn tất.
    }
}

// Phương thức test bổ sung vào NoteEditorRecompositionTest:
@Test
fun buttonIsDisabledWhileSaving() {
    val fake = PendingNoteRepository()
    val vm = NoteEditorViewModel(fake)

    rule.setContent {
        MaterialTheme { NoteEditorRoute(vm) }
    }

    rule.onNodeWithText("Lưu ghi chú").performClick()
    rule.onNodeWithText("Đang lưu...").assertIsNotEnabled()

    rule.runOnIdle {
        assertEquals(1, fake.saveCalls)
        // Nếu logic nơi khác vẫn gọi onSaveClicked trong lúc này,
        // ViewModel cũng tự chặn bằng isSaving.
        vm.onSaveClicked()
        assertEquals(1, fake.saveCalls)
        fake.release.complete(Unit)
    }

    rule.waitForIdle()
    rule.runOnIdle {
        assertEquals(1, fake.saveCalls)
    }
}
```

Các đoạn ở mục 6.3 là **phần bổ sung** cho file test ở mục 6.2, không phải file Kotlin độc lập có nhiều khai báo package. Thêm import lên đầu file và đặt phương thức `buttonIsDisabledWhileSaving()` **bên trong** lớp `NoteEditorRecompositionTest`. Có thể chuyển `CountingNoteRepository` và `PendingNoteRepository` thành các lớp test helper ở file riêng khi dự án lớn hơn.

Test này kiểm tra hai tầng: **Button bị disable** khi đang lưu, và ViewModel vẫn chặn một lời gọi `onSaveClicked()` phát sinh khi `isSaving=true`. Việc khóa text field trong ví dụ cũng giữ một phiên bản văn bản ổn định trong thời gian lưu.

### 6.4. Cách chạy và đọc kết quả

Trong Android Studio, chạy `NoteEditorRecompositionTest` bằng biểu tượng **Run** cạnh lớp test, chọn emulator/điện thoại đã kết nối. Hoặc chạy task Gradle cho variant phù hợp, thường là:

```text
Windows:        .\gradlew.bat connectedDebugAndroidTest
macOS / Linux:  ./gradlew connectedDebugAndroidTest
```

Tên task có thể khác nếu dự án có nhiều product flavor/build variant; chọn đúng cấu hình `androidTest`. Hai bài test phải thành công.

Nếu test đầu phát hiện `saveCalls` tăng sau các lần đổi `tick`, hãy tìm các lời gọi `save()` hoặc `onSaveClicked()` trong:

- thân hàm composable;
- `SideEffect`;
- một `LaunchedEffect` đặt key theo trạng thái hiển thị;
- observer/collector được đăng ký nhiều lần mà không hủy;
- callback được gọi trong lúc dựng UI thay vì chỉ **được truyền dưới dạng lambda**.

Thay đổi UI do `message` hoặc `completedSaves` không nên tự kích hoạt lời gọi mới đến repository.

## 7. Phân biệt các cách “chống trùng” và giới hạn của chúng

| Cơ chế | Giải quyết được | Chưa giải quyết |
| --- | --- | --- |
| Lưu trong callback event, render thuần túy | Recomposition không tự gửi yêu cầu lưu | Người dùng bấm hai lần có chủ đích |
| Disable nút + `isSaving` trong ViewModel | Chặn bấm lặp lúc đang chờ | Lần bấm sau khi lưu xong; request phát từ thiết bị khác |
| `remember { mutableStateOf(false) }` | Giữ cờ qua recomposition của cùng call site | Cờ bị reset khi composable rời Composition; không bảo đảm thao tác backend đã hoàn thành |
| `rememberSaveable` / `SavedStateHandle` | Giữ phần state UI phù hợp qua những lần tái tạo được hỗ trợ | Không phải giao thức xác nhận commit dữ liệu từ server |
| Room upsert cùng khóa | Có thể làm trạng thái cuối trùng nhau khi ghi cùng dữ liệu | Side effect khác như gửi thông báo, tăng số lần analytics hoặc tạo lịch sử phiên bản |
| Request ID/idempotency key ổn định, backend áp dụng dedup | Chống lặp thao tác logic khi retry request theo hợp đồng hệ thống | Không tự khắc phục mọi lỗi nếu backend không lưu/kiểm tra khóa đúng cách |
| WorkManager unique work | Giúp quản lý lập lịch công việc theo tên và chính sách | Không tự cung cấp exactly-once cho side effect ở server |

### 7.1. Một cờ nhớ trạng thái có thể che lỗi

Ví dụ:

```kotlin
var alreadySaved by remember { mutableStateOf(false) }

if (!alreadySaved) {
    save()          // SAI: side effect nằm trong composition.
    alreadySaved = true
}
```

Vấn đề không chỉ là `remember` có thể mất hiệu lực khi composable rời Composition; ngay lần đầu chạy, việc gọi `save()` vẫn xảy ra trong quá trình dựng UI và có thể bị ảnh hưởng bởi một composition chưa được áp dụng. Hơn nữa, không có xác nhận rằng việc lưu đã thành công.

`rememberSaveable` cũng không biến đoạn này thành an toàn: nó lưu **trạng thái UI có thể khôi phục** theo cơ chế saved instance state, không phải nhật ký giao dịch bền vững hoặc xác nhận từ dịch vụ lưu trữ.

### 7.2. Màn hình vào lại khác với recomposition

`LaunchedEffect(Unit)` không tự chạy lại trong mỗi recomposition nếu key ổn định. Tuy nhiên, khi composable bị **loại khỏi Composition** rồi xuất hiện lại, effect được tạo mới. Đây là lý do code kiểu “vào màn hình thì gửi save” có thể gửi lại dù không hề có double tap.

Đối với việc tải dữ liệu theo ID khi vào màn hình, `LaunchedEffect(noteId)` có thể phù hợp. Đối với việc lưu **theo nút bấm**, đừng gắn nghiệp vụ vào sự xuất hiện của UI.

### 7.3. Exactly-once ở backend là bài toán khác

Giả sử thiết bị gửi yêu cầu lưu đến server, server đã ghi thành công nhưng phản hồi bị mất do mạng đứt. Ứng dụng có thể retry vì chưa nhận được xác nhận. Dù Compose không recompose, server vẫn có khả năng nhận **hai request** cho một hành động của người dùng.

Với thao tác cần chống tạo trùng, có thể dùng:

1. **Mã thao tác ổn định** `requestId` tạo ra lúc người dùng phát sinh hành động, dùng lại khi retry cùng hành động.
2. **Idempotency key** được backend lưu và kiểm tra theo phạm vi phù hợp, để request trùng được xử lý theo kết quả đã có.
3. **Ràng buộc uniqueness/transaction** trong database cho những trường hợp thích hợp.
4. **Cơ chế lưu hàng đợi** bền vững khi thao tác cần hoạt động offline, kèm quy tắc retry và kết quả cuối cùng.

Không tạo request ID mới ở mỗi lần retry; làm vậy sẽ khiến backend không nhận ra các lần gửi thuộc cùng một thao tác. Cũng không nên khẳng định chỉ nhờ `isSaving` trong ViewModel mà đã có đảm bảo **exactly-once** trên mạng.

## 8. Khi nào có thể dùng LaunchedEffect để gửi dữ liệu?

Không phải mọi việc ghi dữ liệu trong effect đều luôn sai. Có những hành động thực sự gắn với **vòng đời effect** thay vì một lần bấm nút, ví dụ: cập nhật trạng thái “đã xem” khi mở nội dung, đánh dấu phiên quan sát hoặc gửi một sự kiện analytics. Trong trường hợp này cần định nghĩa rõ:

- Sự kiện được coi là xảy ra một lần **mỗi phiên xem**, **mỗi ID**, hay **mỗi người dùng**?
- Effect có chạy lại khi key đổi, khi quay lại màn hình, khi process tạo lại không?
- Có cần debounce hoặc dedup ở tầng repository/server không?
- Nếu effect bị hủy giữa chừng, thao tác đã thực hiện có phải lặp lại hay tiếp tục không?

Ví dụ nạp nội dung theo ID:

```kotlin
@Composable
fun NoteDetails(
    noteId: String,
    onLoad: (String) -> Unit
) {
    LaunchedEffect(noteId) {
        onLoad(noteId)
    }

    Text("Đang xem ghi chú " + noteId)
}
```

Điều này chỉ hợp lý nếu owner của màn hình chưa tự nạp cùng dữ liệu ở nơi khác và hành vi khởi động theo `noteId` là mong muốn. Khi `onLoad` là callback có thể đổi theo recomposition mà bạn không muốn restart effect chỉ vì callback đổi, có thể dùng `rememberUpdatedState(onLoad)` để tham chiếu callback mới nhất. Còn nếu chính thay đổi của callback phải làm effect chạy lại, nên đưa nó vào key phù hợp.

**Không dùng `SideEffect` để gửi bản ghi nghiệp vụ một lần.** `SideEffect` chạy sau mỗi composition thành công của vị trí đó, do đó không thể dựa vào nó để suy ra “một thao tác của người dùng”.

## 9. Kết hợp với ViewModel, Room, offline sync và WorkManager

Trong ứng dụng Android hoàn chỉnh, lưu ghi chú thường có nhiều bước:

```text
Compose
  TextField + Button
      |
      v
ViewModel.onSaveClicked()
      |
      v
Repository
  +----------------------+
  | Room / Local data    |  <- ghi dữ liệu bền vững trên máy
  +----------------------+
      |
      v
  Đồng bộ nếu cần
  WorkManager + mạng
      |
      v
  Server có idempotency
      |
      v
  Repository cập nhật trạng thái
      |
      v
StateFlow -> Compose render
```

Ở đây cần phân biệt:

- **Lưu tại chỗ:** Ghi vào Room hoặc nguồn lưu cục bộ, và chỉ hiện “Đã lưu trên máy” khi giao dịch cục bộ hoàn tất.
- **Đồng bộ lên server:** Có thể cần một trạng thái riêng như `PendingSync`, `Syncing`, `Synced` hoặc `SyncError`. Khi mất mạng, “đã lưu trên máy” không tự đồng nghĩa “đã đồng bộ”.
- **WorkManager:** Thích hợp cho công việc bền vững, có thể hoãn và cần retry theo chính sách. Một request có thể được thực thi lại; code trong worker cũng cần xử lý idempotency.
- **ViewModel/StateFlow:** Công bố trạng thái để Compose vẽ lại. Không đặt logic gửi network request trong composable chỉ vì trạng thái `PendingSync` xuất hiện.

Nếu source of truth là Room, người dùng bấm Lưu → repository ghi Room → Room Flow phát dữ liệu mới → StateFlow cập nhật → Compose recompose. Chuỗi phản ứng này là bình thường và **không** được biến thành “Room báo mới → Compose lại gọi save”.

## 10. Những lỗi thường gặp khi kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Cách xác định và xử lý |
| --- | --- | --- |
| Vừa mở màn hình đã gọi API lưu | `save()` nằm trong thân composable hoặc trong `LaunchedEffect(Unit)`. | Truy tìm vị trí khởi phát; chuyển thao tác Lưu thủ công sang event `onClick`. |
| Mỗi lần thông báo “Đã lưu” xuất hiện lại có lần lưu mới | Mã composition quan sát state rồi phát `onSaveClicked()`. | Để state chỉ quyết định cách hiển thị, không dùng state kết quả làm lệnh gửi mới. |
| API gọi nhiều lần sau khi sửa text | `LaunchedEffect(text)` hoặc observer trên input gửi autosave không được định nghĩa rõ. | Nếu muốn lưu thủ công, chỉ lưu từ `onClick`; nếu muốn autosave, thiết kế luồng debounce và xử lý ghi đè riêng. |
| Bấm hai lần rất nhanh tạo hai request | Button chưa khóa, ViewModel không có guard. | `enabled = !isSaving`, đồng thời kiểm tra `isSaving` trong ViewModel trước khi gửi. |
| Recomposition test qua mắt thấy đúng nhưng backend có nhiều request | Test chỉ assert chuỗi hiển thị. | Dùng fake đếm lời gọi tại repository/API boundary. |
| Test thỉnh thoảng fail theo máy chạy | Dùng `Thread.sleep` hoặc phụ thuộc mạng thật. | Dùng fake hoàn tất ngay, `runOnIdle`/`waitForIdle`; test coroutine riêng bằng scheduler ảo khi cần. |
| Quay lại màn hình thì effect chạy lại | Composable rời rồi vào lại Composition; `LaunchedEffect` có vòng đời mới. | Không dùng effect vào màn hình để phát save thủ công; kiểm tra owner và key. |
| Một lần retry mạng tạo hai bản ghi | Server đã xử lý request đầu nhưng phản hồi mất. | Stable request ID, idempotency ở backend và ràng buộc database phù hợp. |
| Lưu dở thì người dùng sửa text, màn hình báo “Đã lưu” cho text mới | Payload đã chụp ở thời điểm bấm nhưng UI tiếp tục sửa không được theo dõi. | Khóa trường nhập trong lúc lưu như ví dụ, hoặc theo dõi phiên bản dirty/saved để hiển thị chính xác. |
| Dùng `rememberSaveable` cho cờ “đã lưu” rồi không thể lưu lại | Cờ UI bị dùng thay xác nhận nghiệp vụ. | Chỉ sử dụng saved state cho UI; quyết định lưu theo event và tình trạng dữ liệu thực tế. |

## 11. Bài tập thực hành: Kiểm tra chức năng lưu mục tiêu học tập

**Tình huống:** Một ứng dụng học Android lưu mục tiêu học tập trong ngày. Người dùng nhập nội dung, bấm Lưu và xem thông báo. Màn hình còn có bộ đếm “Số lần làm mới giao diện” để sinh thay đổi UI độc lập với dữ liệu ghi chú. Lưu có thể mất 700 ms và đôi lúc bị lỗi I/O.

**Dữ kiện và yêu cầu:**

1. Mô hình `GoalUiState` có `text`, `isSaving`, `statusMessage` và `successfulSaves`.
2. Tạo `GoalRepository` với `suspend fun save(goalId: String, text: String)`; bản giả có `delay(700)`, bản test đếm số lần được gọi.
3. Tạo `GoalViewModel` với `onTextChanged` và `onSaveClicked`. Chỉ gọi repository từ `onSaveClicked`; không gọi từ thân composable.
4. Form Compose nhận state/callback từ ViewModel. Nút Lưu bị disable khi `isSaving`; ViewModel cũng có guard chặn lần gọi trùng.
5. Bổ sung một `mutableIntStateOf(0)` trong một composable cha và nút **Tăng bộ đếm UI**. Mỗi lần bấm chỉ đổi bộ đếm và làm parent cập nhật.
6. Nhập `"Hoàn thành bài Compose State"`, bấm Lưu một lần. Sau khi hoàn tất, bấm nút tăng bộ đếm UI **10 lần**.
7. Viết một test xác nhận số lượt gọi repository **bằng 1**, dù bộ đếm thay đổi 10 lần và UI có cập nhật các trạng thái Saving/Success.
8. Kiểm tra thêm một lần double tap trong lúc repository chưa hoàn tất: không phát yêu cầu thứ hai.
9. Mô tả điều gì sẽ khác nếu thao tác phải gửi đến server sau khi mất mạng và người dùng đóng ứng dụng.

### Tiêu chí tự đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Luồng sự kiện | Một event nhấn Lưu đi vào ViewModel rồi đến repository. |
| Render thuần túy | Composable không gọi `save()` trong thân hàm, `SideEffect` hoặc `LaunchedEffect` không phù hợp. |
| Trạng thái UI | Có trạng thái đang lưu, thành công và lỗi dự kiến. |
| Đếm lần lưu | Trước khi bấm: 0; sau một lần bấm: 1; sau 10 lần thay đổi UI: vẫn 1. |
| Nhấn nhanh | Không phát request mới khi `isSaving=true`. |
| Kiểm thử | Fake repository và Compose UI test chạy ổn định trên thiết bị/emulator. |
| Phân biệt rủi ro | Giải thích được giới hạn của ViewModel guard và cách backend chống retry trùng. |

### Gợi ý tự đối chiếu

Quy tắc quan trọng nhất là **state của màn hình có thể thay đổi nhiều lần, nhưng chỉ event nhấn Lưu mới được quyền gọi `onSaveClicked()`**. Một khung event handler tối thiểu:

```kotlin
Button(
    onClick = onSaveClick,
    enabled = !state.isSaving
) {
    Text(if (state.isSaving) "Đang lưu..." else "Lưu")
}
```

Nếu test phát hiện số lần lưu tăng khi chỉ đổi bộ đếm UI, hãy xem lại vị trí đặt lời gọi `save()`. Nếu số lần lưu tăng khi double tap, cần bảo vệ ở ViewModel bên cạnh disable UI. Nếu server tạo bản ghi trùng sau retry, cần thêm idempotency ở tầng giao dịch/backend.

## 12. Câu hỏi tự kiểm tra

**1. Recomposition xảy ra có đồng nghĩa một sự kiện `onClick` vừa xảy ra không?**  
Không. Recomposition là cập nhật phần UI theo state; `onClick` chỉ được gọi khi hành động tương tác tương ứng được kích hoạt.

**2. `LaunchedEffect(Unit)` có chạy lại trong mọi recomposition không?**  
Không. Với cùng key và call site còn trong Composition, nó không tự restart. Nhưng khi rời rồi vào lại Composition, effect có vòng đời mới; do đó không phù hợp để thay nút Lưu thủ công.

**3. `SideEffect` có phải nơi nên đặt request lưu một lần không?**  
Không. `SideEffect` chạy sau mỗi lần composition thành công có liên quan, phù hợp với cập nhật lặp được cho hệ thống bên ngoài, không phù hợp với thao tác ghi không được phép lặp.

**4. Vì sao cần guard ở ViewModel dù đã disable nút?**  
Event lưu có thể được gọi từ nơi khác, hoặc nhiều callback được phát rất gần nhau trước khi UI cập nhật. ViewModel phải bảo vệ điều kiện nghiệp vụ của nó.

**5. Chỉ test dòng chữ “Đã lưu” có chứng minh API được gọi đúng một lần không?**  
Không. Cần fake/mock repository hoặc kiểm tra ở boundary thực sự nhận request, rồi assert số lần gọi.

**6. `rememberSaveable` có bảo đảm request đã được server thực hiện đúng một lần không?**  
Không. Nó chỉ khôi phục loại trạng thái UI có thể lưu qua cơ chế saved instance state, không xác nhận giao dịch server.

**7. Khi UI chuyển Saving → Success, điều gì nên xảy ra?**  
ViewModel cập nhật state; Compose vẽ lại. Không phát yêu cầu lưu thứ hai chỉ vì có trạng thái mới.

**8. Vì sao WorkManager unique work không đủ để chống server lưu trùng?**  
Unique work điều phối công việc cục bộ; network request vẫn có thể cần retry sau phản hồi thất lạc. Backend cần cơ chế idempotency hoặc ràng buộc nghiệp vụ tương ứng.

**9. Khi dữ liệu người dùng thay đổi trong lúc request lưu đang chạy, cách nào tránh thông báo sai?**  
Có thể khóa trường nhập tạm thời như ví dụ hoặc theo dõi phiên bản dữ liệu được lưu và phiên bản đã chỉnh sửa mới nhất để báo “Đã lưu bản trước / Có thay đổi chưa lưu”.

## 13. Tài liệu chính thức

Các tài liệu Android Developers và Kotlin phù hợp để đối chiếu:

- [Thinking in Compose](https://developer.android.com/develop/ui/compose/mental-model) — recomposition có thể bị skip, chạy lại hoặc bị hủy; hàm composable nên tránh side effect.
- [Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects) — `LaunchedEffect`, `SideEffect`, `DisposableEffect`, `rememberUpdatedState` và key của effect.
- [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — state, `remember`, `rememberSaveable` và state hoisting.
- [Where to hoist state](https://developer.android.com/develop/ui/compose/state-hoisting) — xác định chủ sở hữu state và mối quan hệ với business logic.
- [UI events in app architecture](https://developer.android.com/topic/architecture/ui-layer/events) — xử lý tương tác người dùng và chuyển kết quả thành UI state.
- [Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines) — `viewModelScope` và vòng đời tác vụ.
- [Testing Compose UI](https://developer.android.com/develop/ui/compose/testing) và [Synchronize tests](https://developer.android.com/develop/ui/compose/testing/synchronization) — quy tắc test Compose, `runOnIdle` và `waitForIdle`.
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager) — tác vụ bền vững và điều phối công việc nền.

**Điều cần nhớ:** **Không dùng recomposition làm tín hiệu lưu dữ liệu.** Hãy để composable đọc state và gửi callback khi có event, ViewModel điều phối repository, và kiểm thử bằng cách ép UI cập nhật nhiều lần rồi đếm số lượt `save()` tại boundary dữ liệu. Đây là cách xây dựng giao diện Compose có trạng thái rõ ràng và tránh side effect lặp khi dự án tiến tới ViewModel, Room, đồng bộ offline và WorkManager.
