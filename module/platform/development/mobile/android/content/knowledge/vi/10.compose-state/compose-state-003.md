# Thiết kế thành phần nhận giá trị và gửi yêu cầu thay đổi

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, một ô nhập tiêu đề ghi chú thường thay đổi khi người dùng gõ phím. Có hai câu hỏi quan trọng: **giá trị hiện tại do ai sở hữu?** và **khi người dùng muốn sửa, thành phần giao diện phải làm gì?** Nếu ô nhập vừa tự giữ một bản sao của tiêu đề vừa nhận tiêu đề từ ViewModel, hai nguồn dữ liệu có thể lệch nhau. Nếu thành phần giao diện trực tiếp ghi Room mỗi khi người dùng gõ phím, nó sẽ khó tái sử dụng và kiểm thử.

Bài học thuộc chương **Trạng thái Compose** hướng dẫn thiết kế thành phần theo nguyên tắc **state hoisting**: thành phần nhận **giá trị** từ nơi sở hữu trạng thái và gửi **yêu cầu thay đổi** ra ngoài bằng callback. Cách này tạo luồng dữ liệu một chiều, phù hợp khi màn hình lớn dần với ViewModel, `StateFlow`, repository/Room và đồng bộ nền bằng WorkManager.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa thành phần **tự quản lý trạng thái** (*stateful*) và thành phần **nhận trạng thái từ bên ngoài** (*stateless/controlled*).
2. Thiết kế API Compose kiểu `value` + `onValueChange`, hoặc `state` + các callback sự kiện cụ thể.
3. Mô tả luồng **state đi xuống, sự kiện đi lên** (*state down, events up*) mà không tạo hai nguồn sự thật.
4. Kết nối một màn hình chỉnh sửa ghi chú với `ViewModel`/`StateFlow`, xử lý xác thực, lưu qua repository và biểu diễn trạng thái đang lưu/thông báo.
5. Chọn ranh giới giữ trạng thái UI ngắn hạn với dữ liệu quan trọng cần lưu trong Room, đồng thời kiểm thử component mà không cần khởi chạy database.

**Bối cảnh thực hành:** người dùng có màn hình **Sửa ghi chú** gồm tiêu đề, nội dung, công tắc ghim và nút Lưu. Các mẫu code tập trung vào hợp đồng giữa UI và nơi sở hữu trạng thái; đường dẫn package và tên lớp có thể đổi theo dự án.

## 2. Phân biệt giá trị đang hiển thị và yêu cầu thay đổi

Một thành phần nhập liệu nhận `value: String` biết **hiện phải hiển thị gì**. Callback `onValueChange: (String) -> Unit` thông báo **người dùng muốn giá trị mới là gì**. Việc gọi callback **không tự chứng minh** dữ liệu đã được cập nhật hoặc lưu bền vững: nơi sở hữu trạng thái phải xử lý sự kiện rồi phát giá trị mới.

```text
ViewModel / màn hình cha (sở hữu state)
        │
        │ value = "Ghi chú hôm nay"
        ▼
NoteTitleField (hiển thị giá trị được cấp)
        │
        │ Người dùng gõ thêm ký tự
        │ onValueChange("Ghi chú hôm nay!")
        ▼
ViewModel / màn hình cha (quyết định chấp nhận/biến đổi)
        │
        │ state mới được phát ra
        └─────────────────────────────────────────► UI cập nhật
```

Luồng này gọi là **unidirectional data flow**. Nó giúp người đọc biết giá trị nào là nguồn chính, nơi nào quyết định thay đổi và điều kiện nào làm UI cập nhật. Compose có thể *recompose* những phần cần thiết khi state quan sát được thay đổi; không cần gọi hàm vẽ lại màn hình bằng tay.

| Vai trò | Nhận gì? | Trách nhiệm | Không nên làm |
| --- | --- | --- | --- |
| Composable nhập liệu | Giá trị hiện tại và callback | Hiển thị, nhận tương tác, phát **yêu cầu** bằng callback. | Tự đổi một bản sao độc lập của dữ liệu đã được cha quản lý. |
| Màn hình cha hoặc ViewModel | Yêu cầu thay đổi từ UI | Kiểm tra/chuẩn hóa theo quy tắc phù hợp, cập nhật state, thực thi hành động cần thiết. | Mặc định coi sự kiện UI là đã ghi thành công xuống server. |
| Repository/Room | Lệnh lưu dữ liệu nghiệp vụ | Lưu/truy vấn dữ liệu bền vững, phát thay đổi dữ liệu khi phù hợp. | Chứa logic căn chỉnh và hiển thị `TextField`. |
| WorkManager | Công việc nền đã được lập lịch | Thực thi đồng bộ bền vững theo điều kiện. | Giữ tham chiếu trực tiếp tới Composable hoặc ViewModel của một màn hình. |

## 3. Ví dụ nhỏ nhất: `value` và `onValueChange`

Một ô nhập có thể được định nghĩa như sau:

```kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun NoteTitleField(
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text("Tiêu đề") },
        singleLine = true,
        modifier = modifier
    )
}
```

`NoteTitleField` không khai báo `remember { mutableStateOf(...) }` cho nội dung tiêu đề. Nó **hiển thị đúng giá trị được cấp** và **chuyển tiếp yêu cầu thay đổi**. Nếu cha không cập nhật `value`, text có thể không tiến triển như người dùng mong đợi; đó là một phần của hợp đồng controlled component, chứ không phải một lỗi mà component nên âm thầm sửa bằng state riêng.

Màn hình cha có thể làm chủ state bằng `rememberSaveable`:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun NoteTitleDemo() {
    var title by rememberSaveable { mutableStateOf("Ghi chú đầu tiên") }

    NoteTitleField(
        value = title,
        onValueChange = { requestedTitle -> title = requestedTitle }
    )
}
```

Đây là **state hoisting**: state được “nâng” lên caller gần nhất cần sở hữu nó. Trong demo đơn giản, caller là `NoteTitleDemo`; trong ứng dụng có nhiều quy tắc lưu/đồng bộ, nơi sở hữu có thể là ViewModel. `rememberSaveable` hữu ích với chuỗi nhỏ khi Android cấp saved instance state phù hợp, nhưng **không thay thế Room** nếu bản nháp phải tồn tại bền vững sau Back hoặc các tình huống tiến trình không được cấp lại saved state.

### 3.1. Vì sao không giữ hai bản sao tiêu đề?

Đoạn code sau có vấn đề khi giá trị từ bên ngoài đổi:

```kotlin
// Ví dụ KHÔNG NÊN DÙNG nếu "initialTitle" có thể đổi từ bên ngoài.
@Composable
fun ConfusingTitleField(initialTitle: String) {
    var localTitle by remember { mutableStateOf(initialTitle) }
    OutlinedTextField(
        value = localTitle,
        onValueChange = { localTitle = it }
    )
}
```

`remember` giữ `localTitle` qua các lần recomposition tại cùng vị trí trong composition; nó không tự đồng bộ lại khi `initialTitle` đổi (ví dụ ViewModel vừa tải ghi chú khác). Kết quả là UI có thể hiển thị tiêu đề cũ dù parent đã nhận dữ liệu mới. Nếu thật sự cần bản nháp riêng trong component, phải thiết kế rõ **khi nào khởi tạo, khi nào đồng bộ hoặc bỏ bản nháp**; không ngầm coi `initialTitle` là một state được cập nhật tự động.

Quy tắc thực hành: **mỗi mẩu dữ liệu có một chủ sở hữu chính**. Component có thể giữ state thuần trình bày như mở rộng/thu gọn, hiệu ứng, focus hay vị trí scroll nếu các state đó không cần chia sẻ; còn tiêu đề ghi chú đang chỉnh sửa nên được đặt ở nơi có thể quyết định cách lưu và xác thực.

## 4. Thiết kế API của component: đủ dữ liệu, callback đúng ý nghĩa

Với một `NoteEditor`, các thành phần cần nhiều hơn một chuỗi. Có hai cách thiết kế hợp lý:

- **Tham số tách rời:** `title`, `body`, `isPinned`, `onTitleChange`, `onBodyChange`, `onPinnedChange`, `onSaveRequested`. Dễ đọc khi component nhỏ.
- **Đối tượng UI state bất biến:** `state: NoteEditorUiState` kèm các callback cụ thể (hoặc một callback nhận `NoteEditorAction`). Dễ mở rộng cho màn hình có loading, lỗi và nhiều trường.

Tên callback cần phản ánh chính xác mức độ cam kết:

| Callback | Phát biểu đúng | Không có nghĩa |
| --- | --- | --- |
| `onTitleChange(newTitle)` | Người dùng muốn nội dung tiêu đề đổi thành `newTitle`. | Tiêu đề đã được ghi vào Room. |
| `onPinnedChange(true)` | Người dùng yêu cầu bật trạng thái ghim. | Máy chủ đã đồng bộ việc ghim. |
| `onSaveRequested()` | Người dùng yêu cầu lưu bản nháp hiện tại. | Lưu đã hoàn tất thành công. |
| `onDeleteRequested()` | Người dùng yêu cầu xóa, có thể cần xác nhận. | Dữ liệu đã bị xóa vĩnh viễn. |

`onValueChange` của `OutlinedTextField` nhận **toàn bộ giá trị chuỗi mới**, không phải chỉ ký tự vừa gõ. Nếu cần kiểm tra độ dài, chuẩn hóa hoặc cập nhật nhiều trường, callback chỉ thông báo ý định, còn nơi sở hữu thực hiện quy tắc đó. Tránh `trim()` chuỗi sau *mỗi lần gõ* nếu có thể làm vị trí con trỏ hoặc thao tác nhập khoảng trắng trở nên khó chịu; thường hợp lý hơn khi chuẩn hóa lúc lưu hoặc tại ranh giới nghiệp vụ được xác định.

## 5. Ví dụ hoàn chỉnh: trình soạn ghi chú nhận state từ bên ngoài

Ta tạo một model UI bất biến và một Composable nhận model đó. Đây là mã dùng Material 3; các import Compose được nêu để có thể đặt vào dự án mẫu có dependency Compose tương ứng.

```kotlin
// NoteEditor.kt
package com.example.notes.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val isPinned: Boolean = false,
    val isSaving: Boolean = false,
    val message: String? = null
)

@Composable
fun NoteEditor(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onPinnedChange: (Boolean) -> Unit,
    onSaveRequested: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            enabled = !state.isSaving,
            label = { Text("Tiêu đề ghi chú") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChange,
            enabled = !state.isSaving,
            label = { Text("Nội dung") },
            minLines = 3,
            modifier = Modifier.fillMaxWidth()
        )

        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("Ghim ghi chú", modifier = Modifier.weight(1f))
            Switch(
                checked = state.isPinned,
                onCheckedChange = onPinnedChange,
                enabled = !state.isSaving
            )
        }

        Button(
            onClick = onSaveRequested,
            enabled = !state.isSaving
        ) {
            Text("Lưu")
        }

        if (state.isSaving) {
            CircularProgressIndicator()
            Text("Đang lưu trên thiết bị...")
        }

        state.message?.let { Text(text = it) }
    }
}
```

`NoteEditor` chỉ nhận giá trị và phát callback. Nó **không gọi Room, không giữ `MutableStateFlow` và không tự kết luận lưu thành công**. Trạng thái `isSaving` do caller cấp; trong ví dụ này, các trường nhập bị khóa khi lưu để tránh người dùng tạo thay đổi mới trong lúc một snapshot cũ đang được ghi.

Ở vị trí `Text(..., modifier = Modifier.weight(1f))`, `weight` được dùng trong `RowScope` của `Row`, để nhãn nhận phần chiều ngang còn lại và không đẩy `Switch` ra ngoài. Component vẫn có thể được dùng trong Compose Preview hoặc bài kiểm thử mà không cần khởi tạo một ViewModel thật.

### 5.1. Một parent đơn giản dùng `rememberSaveable`

Để chạy thử component mà chưa có database, tạo một caller giữ giá trị ở tầng trên:

```kotlin
// NoteEditorDemo.kt
package com.example.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun NoteEditorDemo() {
    var title by rememberSaveable { mutableStateOf("Ghi chú đầu tiên") }
    var body by rememberSaveable { mutableStateOf("") }
    var pinned by rememberSaveable { mutableStateOf(false) }
    var notice by rememberSaveable { mutableStateOf<String?>(null) }

    NoteEditor(
        state = NoteEditorUiState(
            title = title,
            body = body,
            isPinned = pinned,
            message = notice
        ),
        onTitleChange = { title = it; notice = null },
        onBodyChange = { body = it; notice = null },
        onPinnedChange = { pinned = it; notice = null },
        onSaveRequested = { notice = "Demo: chưa lưu vào Room" }
    )
}
```

Trong `NoteEditorDemo`, chính parent chịu trách nhiệm giữ ba giá trị; `NoteEditor` có thể dùng nguyên vẹn khi sau này thay parent bằng `ViewModel`. Dòng thông báo là minh họa chủ ý, **không báo rằng dữ liệu đã được lưu thật**. Trạng thái `title`, `body`, `pinned` là loại được `rememberSaveable` hỗ trợ trong ví dụ nhỏ, nhưng sản phẩm cần lưu nội dung quan trọng vào kho bền vững nếu người dùng kỳ vọng bản nháp tồn tại sau khi rời màn hình.

### 5.2. Hoisting ở mức nào là đủ?

Nâng state lên **nơi thấp nhất trong cây UI có đầy đủ caller cần đọc hoặc sửa state đó**. Nếu một thành phần tự quản lý hiệu ứng mở/đóng không ảnh hưởng đến thành phần khác, giữ tại component là hợp lý. Nếu tiêu đề đang nhập cần hiển thị đồng thời trong thanh công cụ, nút Lưu và màn hình xem trước, nâng tiêu đề lên một parent chung hoặc ViewModel sẽ tránh việc ba nơi giữ ba bản sao.

Không cần đưa mọi biến `remember` vào ViewModel. Ví dụ trạng thái animation hoặc focus hoàn toàn thuộc giao diện có thể ở Compose. Ngược lại, thông tin ghi chú đã lưu, bản nháp quan trọng và tiến trình đồng bộ cần nơi sở hữu vượt vòng đời của một Composable.

## 6. Kết nối với ViewModel, `StateFlow` và repository

Trong ứng dụng có nhiều màn hình, ViewModel thường giữ **UI state của màn hình**, nhận sự kiện từ Compose và gọi repository để lưu ghi chú. Giả sử lớp repository có hợp đồng sau:

```kotlin
// NotesRepository.kt — hợp đồng minh họa
package com.example.notes.domain

data class NoteDraft(
    val title: String,
    val body: String,
    val isPinned: Boolean
)

interface NotesRepository {
    suspend fun saveLocally(draft: NoteDraft)
}
```

`saveLocally` thể hiện **lưu ghi chú vào kho dữ liệu trên thiết bị**, chẳng hạn Room. Đồng bộ từ Room lên máy chủ qua WorkManager là một trách nhiệm riêng; một callback `onSaveRequested` không nên được hiểu là xác nhận đã đồng bộ với server.

### 6.1. ViewModel là nơi chấp nhận thay đổi và quản lý trạng thái lưu

```kotlin
// NoteEditorViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.domain.NoteDraft
import com.example.notes.domain.NotesRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(NoteEditorUiState())
    val uiState: StateFlow<NoteEditorUiState> = _uiState.asStateFlow()

    fun onTitleChange(requested: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(title = requested, message = null)
        }
    }

    fun onBodyChange(requested: String) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(body = requested, message = null)
        }
    }

    fun onPinnedChange(requested: Boolean) {
        _uiState.update { current ->
            if (current.isSaving) current
            else current.copy(isPinned = requested, message = null)
        }
    }

    fun onSaveRequested() {
        val snapshot = _uiState.value
        if (snapshot.isSaving) return

        val titleForStorage = snapshot.title.trim()
        if (titleForStorage.isBlank()) {
            _uiState.update { it.copy(message = "Hãy nhập tiêu đề") }
            return
        }

        // Trong ví dụ này các trường bị khóa trong thời gian lưu.
        _uiState.update { it.copy(isSaving = true, message = null) }

        viewModelScope.launch {
            try {
                repository.saveLocally(
                    NoteDraft(
                        title = titleForStorage,
                        body = snapshot.body,
                        isPinned = snapshot.isPinned
                    )
                )
                _uiState.update {
                    it.copy(isSaving = false, message = "Đã lưu trên thiết bị")
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _uiState.update {
                    it.copy(isSaving = false, message = "Không lưu được, hãy thử lại")
                }
            }
        }
    }
}
```

`_uiState` là `private MutableStateFlow`; phía UI chỉ được quan sát qua `StateFlow`. Mỗi callback tạo một **giá trị `NoteEditorUiState` mới** bằng `copy`, giữ trạng thái bất biến ở ranh giới giao diện. `StateFlow` phát thay đổi cho collector phù hợp; Compose sẽ cập nhật các thành phần phụ thuộc giá trị mới.

Điểm cần chú ý trong `onSaveRequested()`:

- Màn hình yêu cầu lưu, nhưng **ViewModel mới là nơi kiểm tra** tiêu đề và gọi repository.
- `snapshot` là dữ liệu tại thời điểm nhấn Lưu. Ví dụ khóa nhập trong lúc lưu để không phát sinh bản nháp mới không được tính trong snapshot đó; khi sản phẩm cho phép chỉnh sửa đồng thời, cần quản lý phiên bản hoặc trạng thái dirty thay vì khóa.
- **Trạng thái `isSaving` khác kết quả thành công**; chỉ sau khi `saveLocally` trả về thành công, ViewModel phát thông báo đã lưu trên thiết bị.
- `CancellationException` phải được truyền tiếp để coroutine cancellation hoạt động đúng; việc hủy ViewModel không tự hoàn tác một ghi dữ liệu đã commit.
- Đây là ví dụ minh họa. Một ứng dụng thực tế cần repository hỗ trợ ID ghi chú, sửa bản ghi đúng ID, quản lý lỗi rõ hơn và tạo ViewModel bằng factory/dependency injection phù hợp với constructor có tham số.

**Lưu ý về các lần nhấn liên tiếp:** ngoài việc khóa nút theo `isSaving`, luồng lệnh lưu trong sản phẩm cần cơ chế chống xử lý trùng nếu hai sự kiện đến gần nhau, đặc biệt khi có nhiều nguồn gọi. Ví dụ trên dành cho tương tác UI tuần tự cơ bản; nếu thao tác có side effect quan trọng, hãy có cơ chế tuần tự hóa/idempotency tại tầng nghiệp vụ hoặc lưu trữ phù hợp.

### 6.2. Route Compose thu thập state và truyền callback

```kotlin
// NoteEditorRoute.kt
package com.example.notes.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorRoute(viewModel: NoteEditorViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NoteEditor(
        state = state,
        onTitleChange = viewModel::onTitleChange,
        onBodyChange = viewModel::onBodyChange,
        onPinnedChange = viewModel::onPinnedChange,
        onSaveRequested = viewModel::onSaveRequested
    )
}
```

`collectAsStateWithLifecycle()` là API của `androidx.lifecycle:lifecycle-runtime-compose`. Nó thu thập `StateFlow` phù hợp với lifecycle của owner để UI không tiếp tục thu thập khi không cần thiết. Component `NoteEditor` **không phụ thuộc trực tiếp vào ViewModel**; chỉ phần route biết cách lấy ViewModel và ghép các callback. Khi muốn dùng `NoteEditor` trong Compose Preview hoặc một màn hình khác, bạn chỉ cần cấp `NoteEditorUiState` và các hàm giả/thử nghiệm.

```text
Room / Repository ──> ViewModel.uiState: StateFlow<NoteEditorUiState>
                               │
                               ▼
                    NoteEditorRoute (collect state)
                               │ state + callbacks
                               ▼
                        NoteEditor (UI)
                               │ onTitleChange / onSaveRequested
                               ▼
                         ViewModel xử lý
                               │
                               └──> repository.saveLocally(...) → Room
```

Không đưa logic tải dữ liệu, đọc Room hay tạo WorkManager request trực tiếp vào body của `NoteEditor` mỗi khi nó recompose. Composable có thể được gọi lại nhiều lần; những hành động có side effect phải đặt trong luồng sự kiện hoặc effect có vòng đời được thiết kế rõ ràng.

## 7. Phân biệt yêu cầu thay đổi, trạng thái UI và sự kiện dùng một lần

Trong thực tế, một callback có thể yêu cầu thay đổi nhưng **nơi sở hữu từ chối hoặc điều chỉnh** yêu cầu. Ví dụ tiêu đề bị giới hạn tối đa 80 ký tự:

```kotlin
fun onTitleChange(requested: String) {
    _uiState.update { current ->
        current.copy(title = requested.take(80))
    }
}
```

Nếu UI nhận 90 ký tự, sau khi callback chạy ViewModel chỉ phát lại 80 ký tự. Component cần hiển thị **state đã được chấp nhận**, không tự giả định mọi yêu cầu đều đã được giữ nguyên. Giới hạn 80 ký tự ở đây chỉ là ví dụ; nếu sản phẩm có quy tắc riêng, cần thống nhất với backend và giải thích cho người dùng.

### 7.1. UI state có thể biểu diễn nhiều giai đoạn

| Trạng thái | UI nên hiển thị | Điều chưa nên kết luận |
| --- | --- | --- |
| Đang nhập | Giá trị mới khi ViewModel đã cập nhật state. | Dữ liệu đã lưu vào Room. |
| Đang lưu | Loading, khóa nút Lưu hoặc hiển thị tiến trình phù hợp. | Repository đã commit. |
| Lưu cục bộ thành công | Thông báo **“Đã lưu trên thiết bị”**. | Máy chủ đã đồng bộ thành công nếu chưa có xác nhận. |
| Lưu lỗi | Thông báo và phương án thử lại có nghĩa. | Dữ liệu đã hoàn tất hoặc có thể bỏ qua lỗi. |
| Chờ đồng bộ | Trạng thái đồng bộ từ repository/Room hoặc worker. | Công việc chắc chắn hoàn tất ngay khi người dùng rời màn hình. |

`onSaveRequested()` nên được xem là **một lệnh từ người dùng**. UI không cần biết repository dùng Room, DataStore hay API. Nếu việc lưu chỉ xảy ra sau một request mạng có thể mất phản hồi, cần phân biệt **đã xác nhận**, **đã thất bại** và **kết quả chưa rõ**, thay vì hiển thị thành công ngay khi người dùng bấm.

### 7.2. Trạng thái liên tục khác sự kiện điều hướng một lần

Giá trị `title`, `body`, `isSaving` phù hợp để biểu diễn bằng `StateFlow` vì UI cần đọc trạng thái hiện tại mỗi khi xuất hiện. Một hành động như **đi đến màn hình Danh sách** sau khi lưu xong lại là sự kiện có thể chỉ cần thực hiện một lần. Nếu viết `if (state.isSaved) navController.navigate(...)` trực tiếp trong body Composable, việc recomposition hoặc tái thu thập state có thể kích hoạt điều hướng nhiều lần.

Cần thiết kế riêng cách giao tiếp sự kiện điều hướng một lần (ví dụ trạng thái có dấu mốc được tiêu thụ có kiểm soát, hoặc luồng effect phù hợp với lifecycle) và kiểm thử khi Activity/Composable được tạo lại. Trong ví dụ chính, màn hình **chỉ hiển thị thông báo** để giữ trọng tâm là hợp đồng `state` + callback và tránh đưa tác dụng phụ điều hướng vào body của component.

## 8. Khi nào dùng một callback hành động duy nhất?

Khi component có nhiều thao tác, nhiều callback vẫn rõ ràng; ở màn hình rất lớn, có thể gom các yêu cầu vào một kiểu `sealed interface`:

```kotlin
sealed interface NoteEditorAction {
    data class TitleChanged(val value: String) : NoteEditorAction
    data class BodyChanged(val value: String) : NoteEditorAction
    data class PinnedChanged(val value: Boolean) : NoteEditorAction
    data object SaveRequested : NoteEditorAction
}

// Ví dụ API thay thế của cùng component:
// @Composable
// fun NoteEditor(
//     state: NoteEditorUiState,
//     onAction: (NoteEditorAction) -> Unit
// ) { ... }
```

Khi người dùng gõ, `NoteEditor` gọi `onAction(NoteEditorAction.TitleChanged(newText))`. Parent hoặc ViewModel phân nhánh theo kiểu action để cập nhật state. **Đây là một phương án thay thế API**, không cần dùng song song cả `onAction` và toàn bộ callback riêng nếu không có lý do. Callback riêng có ưu điểm người đọc dễ tra cứu hợp đồng của component nhỏ; `onAction` hữu ích khi số lượng sự kiện lớn và muốn điều phối tập trung.

Sự kiện nên mang **dữ liệu đủ để quyết định**, chẳng hạn giá trị chuỗi mới hoặc ID ghi chú. Tránh truyền cả `NavController`, `RoomDatabase`, `Context` hoặc một `MutableStateFlow` cho component con chỉ để nó thực hiện thao tác bên ngoài phạm vi chịu trách nhiệm.

## 9. Lỗi thường gặp khi thiết kế component nhận giá trị

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Người dùng gõ nhưng chữ không thay đổi. | Composable gọi `onValueChange` nhưng parent không phát `value` mới. | Parent cập nhật state và truyền giá trị mới xuống. |
| Dữ liệu từ ViewModel thay đổi mà ô nhập vẫn hiện giá trị cũ. | Component giữ `remember { mutableStateOf(initialValue) }` như một bản sao độc lập. | Dùng controlled component hoặc thiết kế cơ chế đồng bộ bản nháp rõ ràng. |
| Giao diện báo “Đã lưu” ngay khi nhấn nút. | Callback bị hiểu thành kết quả nghiệp vụ. | Dùng `isSaving` và thông báo chỉ sau phản hồi repository. |
| Composable nhận `MutableStateFlow` và gán `.value`. | UI có quyền thay đổi state từ mọi nơi, khó kiểm thử và kiểm soát. | Chỉ truyền giá trị/`StateFlow` chỉ đọc và callback. |
| Gõ một ký tự làm ghi dữ liệu mạng ngay. | Callback nhập liệu thực hiện side effect nặng mỗi lần thay đổi. | Cập nhật UI state tức thời, lưu theo chính sách rõ ràng (nút Lưu, debounce autosave, lưu bản nháp…). |
| Component phụ thuộc vào `NotesViewModel` trong chữ ký. | UI bị buộc vào lớp sở hữu state cụ thể. | Đặt ViewModel ở route, truyền `state` và callbacks cho component. |
| `onSaveRequested` chạy lặp khi recomposition. | Hàm thao tác nghiệp vụ bị gọi trong body Composable thay vì event handler. | Chỉ gọi từ `onClick` hoặc cơ chế effect được kiểm soát. |
| Một callback chuẩn hóa text bằng `trim()` ngay lúc gõ. | Làm mất khoảng trắng người dùng đang nhập hoặc gây nhảy con trỏ. | Chuẩn hóa lúc lưu, hoặc dùng quy tắc nhập được thiết kế rõ. |
| ViewModel giữ bản nháp nhưng process death làm mất dữ liệu. | UI state trong RAM không phải kho lưu bền vững. | Dùng `SavedStateHandle` cho state nhỏ có thể phục hồi; Room cho bản nháp quan trọng. |
| Đồng bộ nền bị hủy khi đóng màn hình. | Thao tác đồng bộ gắn chặt vào scope của UI. | Lưu ý định đồng bộ trong dữ liệu bền vững; lập lịch WorkManager khi phù hợp. |

### Trạng thái nhỏ và trạng thái nghiệp vụ có vòng đời khác nhau

`remember` thích hợp cho trạng thái cần giữ qua recomposition trong composition hiện tại. `rememberSaveable` có thể phục hồi giá trị nhỏ qua tái tạo khi Android cấp saved state. ViewModel giữ trạng thái màn hình qua thay đổi cấu hình trong phạm vi owner, nhưng **không sống qua process death**; `SavedStateHandle` hỗ trợ lưu/khôi phục những tham số nhỏ cần thiết để xây dựng lại state. Dữ liệu ghi chú đã lưu hoặc bản nháp cần bền vững nên ghi vào Room; công việc cần tiếp tục khi app không còn ở foreground có thể dùng WorkManager. Chọn nơi sở hữu theo vòng đời và kỳ vọng sản phẩm, rồi giữ hợp đồng `value`/callback nhất quán.

## 10. Thực hành: tách thành phần ghi chú khỏi nơi sở hữu state

Cho một màn hình Compose hiện có dạng sau:

```kotlin
@Composable
fun OldNoteEditor(initialTitle: String) {
    var title by remember { mutableStateOf(initialTitle) }

    OutlinedTextField(
        value = title,
        onValueChange = { title = it },
        label = { Text("Tiêu đề") }
    )

    Button(onClick = { /* gọi Room hoặc HTTP trực tiếp ở đây */ }) {
        Text("Lưu")
    }
}
```

**Nhiệm vụ:**

1. Viết lại ô nhập thành `NoteTitleField(value: String, onValueChange: (String) -> Unit)` và mô tả nơi nào sở hữu `title` sau khi refactor.
2. Mở rộng thành `NoteEditor(state, onTitleChange, onBodyChange, onPinnedChange, onSaveRequested)` với state bất biến gồm tiêu đề, nội dung, ghim và trạng thái lưu.
3. Thiết kế ViewModel cho phép người dùng nhập tiêu đề dài nhưng chỉ chấp nhận lưu khi `title.trim().isNotBlank()`. Giải thích callback nhập liệu khác kết quả lưu ra sao.
4. Giả sử ghi chú được lưu vào Room, rồi WorkManager đồng bộ khi có mạng: hãy nêu thông báo nào tương ứng với **lưu cục bộ** và thông báo nào chỉ hiển thị sau **đồng bộ được xác nhận**.
5. Mô tả cách thử `NoteEditor` với state giả lập: tiêu đề rỗng, đang lưu, lỗi lưu, đã ghim; nêu callback cần ghi nhận khi người dùng gõ hoặc nhấn Lưu.

### Gợi ý tự đối chiếu

| Yêu cầu | Điểm cần đạt |
| --- | --- |
| Component nhận giá trị | `NoteTitleField` hiển thị `value` từ cha, gọi `onValueChange(newValue)` khi người dùng nhập. |
| Chủ sở hữu state | Một parent hoặc ViewModel quản lý `title` và các trường; component không tạo bản sao không đồng bộ. |
| Yêu cầu thay đổi | Callback gửi **ý định**, ViewModel xác thực và phát state mới; việc gọi callback chưa đồng nghĩa lưu thành công. |
| Lưu ghi chú | ViewModel kiểm tra tiêu đề, gọi repository/Room, cập nhật `isSaving`/thông báo theo kết quả. |
| Đồng bộ nền | WorkManager xử lý yêu cầu sau khi dữ liệu/ý định được lưu bền vững; UI không kết luận server thành công trước khi được xác nhận. |
| Test/Preview | Có thể cấp `NoteEditorUiState` giả và callback ghi nhận sự kiện mà không cần chạy Room, Retrofit hay Worker. |

**Điều cần nhớ:** một component Compose có thể được tái sử dụng tốt khi **giá trị đi vào qua tham số, yêu cầu thay đổi đi ra qua callback**. Nơi sở hữu state chịu trách nhiệm chấp nhận, kiểm tra và lưu thay đổi; UI chỉ biểu diễn trạng thái đã được cung cấp. Đây là nền tảng để màn hình Android có ViewModel, `StateFlow`, Room và WorkManager phát triển mà không làm rối quyền sở hữu dữ liệu.
