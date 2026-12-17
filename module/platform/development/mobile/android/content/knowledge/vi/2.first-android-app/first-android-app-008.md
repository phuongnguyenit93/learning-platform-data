# Đặt breakpoint và theo dõi dữ liệu khi thêm ghi chú

Khi xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, một thao tác tưởng như đơn giản — nhập nội dung rồi nhấn **Thêm ghi chú** — đi qua nhiều bước: giao diện nhận sự kiện, `ViewModel` xử lý dữ liệu, trạng thái thay đổi và Compose cập nhật màn hình. Nếu ghi chú không xuất hiện, xuất hiện hai lần hoặc nội dung bị sai, đọc code bằng mắt thường chưa chắc chỉ ra được lỗi.

**Breakpoint (điểm dừng)** cho phép tạm dừng chương trình tại một dòng đang thực thi và kiểm tra giá trị biến ngay lúc đó. Kết hợp với cửa sổ **Variables**, **Watches** và các thao tác **Step Over**, **Step Into**, bạn có thể xác định dữ liệu đã đi đến đâu, bị thay đổi ở bước nào và vì sao giao diện hiển thị kết quả hiện tại.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Chạy ứng dụng bằng **Debug** trên máy ảo hoặc thiết bị Android và đặt breakpoint tại một dòng Kotlin có thể thực thi.
- Theo dõi luồng dữ liệu từ `OutlinedTextField` đến hàm xử lý trong `ViewModel`, rồi trở lại màn hình qua `StateFlow`.
- Dùng **Variables**, **Watches**, **Evaluate Expression** và thao tác bước qua từng dòng để kiểm tra giá trị trước, trong và sau khi thêm ghi chú.
- Phân biệt lỗi ở bước **nhận dữ liệu**, **xử lý dữ liệu**, **cập nhật trạng thái** và **hiển thị giao diện**.
- Hiểu khi nào cần chuyển vị trí breakpoint nếu ứng dụng dùng Room hoặc công việc nền bằng WorkManager trong các bước phát triển sau.

## 2. Luồng dữ liệu cần quan sát

Trong ví dụ đầu tiên, danh sách ghi chú được giữ **trong bộ nhớ của `ViewModel`**. Ví dụ chưa dùng Room, mạng hoặc WorkManager; vì vậy ghi chú có thể mất khi tiến trình ứng dụng bị kết thúc. Phạm vi này giúp tập trung vào cách debug một thao tác trước khi bổ sung lưu trữ lâu dài hay đồng bộ khi mất mạng.

```mermaid
flowchart TD
    A[Người dùng nhập ghi chú] --> B[OutlinedTextField.onValueChange]
    B --> C[ViewModel.onDraftChange]
    C --> D[StateFlow cập nhật draft]
    D --> E[Compose hiển thị nội dung đang nhập]
    E --> F[Người dùng nhấn Thêm ghi chú]
    F --> G[ViewModel.addNote]
    G --> H[Chuẩn hóa nội dung và tạo Note]
    H --> I[StateFlow cập nhật notes và xóa draft]
    I --> J[Compose quan sát trạng thái mới]
    J --> K[Danh sách hiển thị ghi chú vừa thêm]
```

`ViewModel` nhận sự kiện và quản lý trạng thái; màn hình chỉ đọc trạng thái và phát sự kiện. Đây là cách tổ chức cơ bản có thể mở rộng thành luồng **Compose → ViewModel → Repository → Room** khi ứng dụng cần lưu trữ dữ liệu.

## 3. Chuẩn bị ứng dụng mẫu

Tạo một dự án Android dùng **Empty Activity** với Kotlin và Jetpack Compose, hoặc sử dụng dự án ghi chú đang làm. Đảm bảo dự án đã cấu hình Material 3, `lifecycle-viewmodel-compose` và `lifecycle-runtime-compose` phù hợp với phiên bản thư viện của dự án. Hai thư viện Lifecycle cung cấp `viewModel()` và `collectAsStateWithLifecycle()`.

Để thực hành độc lập, bạn có thể thay nội dung `MainActivity.kt` bằng ví dụ sau (đổi dòng `package` theo dự án):

```kotlin
package com.example.notes

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class Note(
    val id: Long,
    val text: String
)

data class NotesUiState(
    val draft: String = "",
    val notes: List<Note> = emptyList()
)

class NotesViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(NotesUiState())
    val uiState: StateFlow<NotesUiState> = _uiState.asStateFlow()
    private var nextId = 1L

    fun onDraftChange(text: String) {
        _uiState.update { oldState ->
            oldState.copy(draft = text)
        }
    }

    fun addNote() {
        val content = _uiState.value.draft.trim()
        if (content.isEmpty()) return

        val newNote = Note(id = nextId++, text = content)
        _uiState.update { oldState ->
            oldState.copy(
                notes = oldState.notes + newNote,
                draft = ""
            )
        }
    }
}

@Composable
fun NotesScreen(viewModel: NotesViewModel = viewModel()) {
    val state = viewModel.uiState.collectAsStateWithLifecycle().value

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = state.draft,
            onValueChange = viewModel::onDraftChange,
            label = { Text("Nội dung ghi chú") },
            modifier = Modifier.fillMaxWidth()
        )

        Button(
            onClick = { viewModel.addNote() },
            enabled = state.draft.isNotBlank()
        ) {
            Text("Thêm ghi chú")
        }

        Text("Số ghi chú: ${state.notes.size}")
        LazyColumn {
            items(items = state.notes, key = { it.id }) { note ->
                Text(text = "${note.id}. ${note.text}")
            }
        }
    }
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                NotesScreen()
            }
        }
    }
}
```

**Đọc nhanh các thành phần:**

| Thành phần | Vai trò | Dữ liệu cần theo dõi |
| --- | --- | --- |
| `OutlinedTextField` | Nhận nội dung khi người dùng nhập | Giá trị `text` được chuyển đến `onDraftChange()` |
| `NotesUiState.draft` | Giữ bản nháp đang nhập | Chuỗi trước khi nhấn nút |
| `NotesViewModel.addNote()` | Kiểm tra và thêm ghi chú | `content`, `newNote`, `nextId` |
| `NotesUiState.notes` | Danh sách ghi chú trong bộ nhớ | Số phần tử và phần tử vừa thêm |
| `collectAsStateWithLifecycle()` | Đưa giá trị `StateFlow` vào trạng thái Compose theo vòng đời | `state.draft`, `state.notes` |

Phép gọi `trim()` bỏ khoảng trắng ở đầu và cuối trước khi lưu. Trong ví dụ này, nút **Thêm ghi chú** bị vô hiệu hóa nếu bản nháp chỉ có khoảng trắng; kiểm tra `content.isEmpty()` trong `ViewModel` vẫn cần thiết vì hàm xử lý cũng có thể được gọi từ nơi khác.

## 4. Đặt breakpoint và chạy Debug

1. Mở `MainActivity.kt` trong Android Studio và chọn máy ảo đang chạy hoặc một thiết bị đã bật **USB debugging**.
2. Nhấp vào vùng lề bên trái số dòng `val content = _uiState.value.draft.trim()` trong `addNote()`. Một dấu chấm đỏ xuất hiện, biểu thị breakpoint đã được bật.
3. Đặt thêm breakpoint ở dòng `val newNote = Note(...)` và dòng `oldState.copy(` bên trong `_uiState.update` của `addNote()`.
4. Nhấn **Debug 'app'** (biểu tượng con bọ) thay cho **Run 'app'**. Nếu ứng dụng đang được chạy theo cách thông thường, có thể dừng và khởi chạy lại bằng Debug.
5. Trên thiết bị, nhập chính xác chuỗi `  Mua sữa  ` (hai dấu cách ở đầu và cuối), rồi nhấn **Thêm ghi chú**.

Android Studio sẽ chuyển đến dòng breakpoint đầu tiên và mở cửa sổ **Debug**. Khi đang dừng, ứng dụng có thể tạm thời không phản hồi thao tác chạm vì luồng thực thi đang được kiểm tra bị tạm ngưng; đây là hành vi bình thường của debugger.

> **Lưu ý:** Breakpoint cần đặt tại dòng có lệnh được thực thi. Nếu chỉ đặt tại khai báo kiểu, dòng trống hoặc dòng không sinh mã phù hợp, debugger có thể không dừng đúng vị trí mong muốn. Hãy dùng bản dựng Debug của ứng dụng để dễ quan sát biến và đi qua mã nguồn.

## 5. Theo dõi dữ liệu tại từng điểm dừng

### Điểm dừng A — Trước khi chuẩn hóa nội dung

Khi debugger dừng tại:

```kotlin
val content = _uiState.value.draft.trim()
```

Mở khung **Variables** và quan sát các thuộc tính trong `this` (`NotesViewModel`), hoặc thêm biểu thức vào **Watches**:

```kotlin
_uiState.value.draft
_uiState.value.notes.size
nextId
```

Giá trị mong đợi:

| Biểu thức | Giá trị tại lần thêm đầu tiên |
| --- | --- |
| `_uiState.value.draft` | `"  Mua sữa  "` |
| `_uiState.value.notes.size` | `0` |
| `nextId` | `1` |

Tại thời điểm debugger **đang đứng trên** dòng gán `content`, dòng đó chưa được thực thi. Vì vậy, có thể chưa thấy biến `content` trong Variables. Nhấn **Step Over** để thực thi dòng hiện tại rồi mới xem `content`.

### Điểm dừng B — Sau khi tạo ghi chú

Sau khi dùng **Step Over**, giá trị `content` phải là `"Mua sữa"`. Lệnh kiểm tra `if (content.isEmpty()) return` không trả về, bởi chuỗi này không rỗng.

Khi debugger đến dòng:

```kotlin
val newNote = Note(id = nextId++, text = content)
```

Nhấn **Step Over** một lần nữa. Lúc này, trong Variables hoặc Watches, xác minh:

```kotlin
newNote.id          // 1
newNote.text        // "Mua sữa"
nextId              // 2
_uiState.value.notes.size // 0: trạng thái chưa cập nhật
```

Toán tử `nextId++` dùng giá trị ID hiện tại cho ghi chú rồi mới tăng bộ đếm. Vì thế `newNote.id` bằng `1`, còn `nextId` đã bằng `2`. Nếu xem biến trước khi lệnh tạo đối tượng chạy, `newNote` chưa tồn tại trong phạm vi thực thi hiện tại.

### Điểm dừng C — Cập nhật `StateFlow`

Ở dòng `oldState.copy(` bên trong lambda của `_uiState.update`, quan sát:

```kotlin
oldState.draft              // "  Mua sữa  "
oldState.notes.size         // 0
newNote.text                // "Mua sữa"
```

Biểu thức `oldState.copy(notes = oldState.notes + newNote, draft = "")` tạo một `NotesUiState` mới. Danh sách mới gồm phần tử vừa thêm và bản nháp mới là chuỗi rỗng. **Breakpoint tại dòng `copy` đang tạm dừng trước khi phép cập nhật hoàn tất**; vì vậy nếu kiểm tra `_uiState.value` ngay lúc đó, bạn vẫn có thể thấy trạng thái cũ.

Nhấn **Resume Program** để chương trình chạy tiếp. Khi cập nhật thành công, `StateFlow` phát trạng thái mới và màn hình Compose đọc lại dữ liệu. Giao diện dự kiến hiển thị:

```text
Nội dung ghi chú: [trống]
Số ghi chú: 1
1. Mua sữa
```

Lặp lại với chuỗi `Gửi email`: danh sách sẽ có hai ghi chú mang ID `1` và `2`. Nếu muốn xem giá trị trạng thái **sau khi cập nhật**, hãy đặt thêm breakpoint tại một dòng thực thi sau khối `_uiState.update` (hoặc tách một dòng quan sát tạm thời khi thực hành); khi chương trình dừng ở đó, `_uiState.value.notes.size` phải là `1` đối với lần thêm đầu tiên.

## 6. Sử dụng các công cụ trong cửa sổ Debug

| Công cụ | Tác dụng | Khi dùng trong bài này |
| --- | --- | --- |
| **Resume Program** | Tiếp tục chạy đến breakpoint tiếp theo hoặc hết thao tác | Sau khi đã kiểm tra các biến của một điểm dừng |
| **Step Over** | Thực thi dòng hiện tại và dừng ở dòng kế tiếp trong cùng luồng thực thi | Theo dõi `content`, `newNote` và bước cập nhật trạng thái |
| **Step Into** | Đi vào hàm được gọi nếu có mã nguồn và thông tin debug phù hợp | Đi từ lời gọi `addNote()` đến bên trong hàm; không cần đi sâu vào thư viện `StateFlow` |
| **Step Out** | Chạy đến khi thoát hàm hiện tại | Quay ra khi vô tình bước vào mã thư viện |
| **Variables** | Hiển thị biến và đối tượng trong phạm vi của stack frame đang chọn | Mở rộng `this`, `newNote`, `oldState` |
| **Watches** | Theo dõi những biểu thức do bạn chọn qua các lần dừng | Xem `_uiState.value.notes.size`, `nextId` |
| **Evaluate Expression** | Tính giá trị một biểu thức tại ngữ cảnh đang dừng | Thử `_uiState.value.draft.trim()` để kiểm tra chuỗi đã chuẩn hóa |

Trong Android Studio trên Windows, các phím tắt thường dùng là **F8** (Step Over), **F7** (Step Into), **Shift+F8** (Step Out) và **F9** (Resume Program). Có thể dùng nút trong thanh công cụ Debug nếu phím chức năng bị hệ điều hành hoặc máy tính gán cho thao tác khác.

Chỉ xem hoặc tính **biểu thức không gây tác dụng phụ** khi debug. Chẳng hạn, gọi `addNote()` trực tiếp trong **Evaluate Expression** có thể thực sự thêm ghi chú lần nữa và làm sai lệch dữ liệu bạn đang kiểm tra.

### Breakpoint có điều kiện

`onDraftChange(text)` chạy mỗi khi người dùng thay đổi nội dung trường nhập. Breakpoint ở đây thường dừng ở **mỗi ký tự**. Muốn chỉ dừng khi người dùng đã nhập ít nhất năm ký tự, hãy mở thuộc tính breakpoint (nhấp chuột phải vào dấu chấm đỏ) và thiết lập điều kiện:

```kotlin
text.length >= 5
```

Điều kiện được đánh giá trong phạm vi có biến `text`. Nếu biểu thức sai, debugger tiếp tục chạy mà không dừng ở breakpoint này. Có thể tạm **Disable** breakpoint thay vì xóa khi không cần theo dõi từng lần gõ.

### Nên đặt breakpoint ở đâu trong Compose?

Tránh lấy dòng đầu của một hàm `@Composable` làm điểm dừng chính cho thao tác thêm ghi chú. Compose có thể **recompose** (thực thi lại phần giao diện cần cập nhật) nhiều lần khi trạng thái thay đổi; số lần dừng không tương ứng trực tiếp với số lần nhấn nút.

Để điều tra một lần nhấn **Thêm ghi chú**, ưu tiên đặt breakpoint ở `onClick`, `addNote()` và đoạn `_uiState.update`. Nếu danh sách trong `ViewModel` đúng nhưng giao diện sai, lúc đó mới đặt breakpoint tại phần đọc `state` và chỗ `items(state.notes)` để kiểm tra bước hiển thị.

## 7. Chẩn đoán lỗi theo nơi dữ liệu bị sai

| Triệu chứng | Nơi kiểm tra trước | Câu hỏi cần trả lời |
| --- | --- | --- |
| Nhập chữ nhưng `draft` không đổi | `onDraftChange(text)` | Callback có chạy không? `text` có đúng nội dung vừa nhập không? |
| Nhấn nút nhưng không vào `addNote()` | `enabled` và `onClick` của `Button` | Nút có đang bị vô hiệu hóa? Callback có được gọi không? |
| Nội dung ghi chú bị thừa hoặc mất ký tự | Dòng gán `content` và dòng tạo `newNote` | Dữ liệu đã sai từ lúc nhập hay chỉ sai sau `trim()`? |
| `addNote()` chạy nhưng danh sách không tăng | `if (content.isEmpty())` và `_uiState.update` | Hàm có `return` sớm? `notes` mới có chứa `newNote` không? |
| Danh sách đúng trong `ViewModel`, màn hình chưa đúng | `collectAsStateWithLifecycle()` và `LazyColumn` | Màn hình có đọc đúng `uiState` và hiển thị `state.notes` không? |
| Một lần thao tác tạo hai ghi chú | `onClick` và `addNote()` | Hàm bị gọi hai lần hay mỗi lần gọi lại tự thêm nhiều phần tử? |

Đừng vội sửa code khi mới thấy một biểu hiện bất thường. Hãy kiểm tra giá trị tại **hai phía của bước nghi ngờ**. Ví dụ, nếu `newNote.text` đúng nhưng phần tử mới trong `notes` sai, phần tiếp theo cần xem là phép cập nhật trạng thái. Nếu cả `newNote` và `notes` đều đúng, hãy điều tra phần giao diện nhận trạng thái.

**Trường hợp không dừng tại breakpoint:** kiểm tra ứng dụng có được khởi chạy bằng Debug không, breakpoint đã bật chưa, code hiện đang chạy có phải bản dựng mới nhất không và liệu dòng đặt breakpoint có thực sự đi qua trong tình huống thử nghiệm hay không. Đối với breakpoint trong `addNote()`, phải nhấn nút khi nút đang được bật.

## 8. Khi chuyển từ dữ liệu bộ nhớ sang Room và tác vụ nền

Trong ứng dụng lớn hơn, `ViewModel` có thể gọi `repository.addNote()`, repository gọi DAO của **Room**, và giao diện nhận `Flow` từ cơ sở dữ liệu. Khi đó, một ghi chú có thể đã được gửi đến repository nhưng chưa được ghi thành công, hoặc đã được lưu nhưng màn hình chưa nhận được bản cập nhật.

Hãy mở rộng các điểm dừng theo đúng đường đi thực tế:

1. **ViewModel:** kiểm tra chuỗi đầu vào và lời gọi repository.
2. **Repository/DAO:** kiểm tra đối tượng chuẩn bị ghi, thời điểm gọi `insert()` và kết quả hoặc ngoại lệ của thao tác lưu.
3. **Luồng đọc từ Room:** kiểm tra dữ liệu được phát ra và phép ánh xạ sang trạng thái UI.
4. **Compose:** kiểm tra `state.notes` sau khi màn hình nhận giá trị mới.

Các thao tác dùng coroutine, Room hoặc **WorkManager** có thể chạy trên luồng khác và ở thời điểm khác với sự kiện nhấn nút. Khi debug, hãy chọn đúng stack frame/luồng đang dừng và đặt breakpoint ngay trong hàm thực sự thực hiện tác vụ. Một lần **Step Over** tại lời gọi khởi chạy công việc bất đồng bộ không có nghĩa toàn bộ công việc đã hoàn tất. Với đồng bộ ngoại tuyến, cần quan sát riêng bước ghi dữ liệu cục bộ và bước đồng bộ nền.

## 9. Bài thực hành tự kiểm tra

**Bài 1 — Truy vết một ghi chú.** Xóa dữ liệu thử nghiệm bằng cách khởi động lại ứng dụng mẫu nếu cần, đặt breakpoint như mục 4 và nhập `  Học Kotlin  `. Trước khi nhấn **Thêm ghi chú**, dự đoán `draft`, `notes.size`, `content`, `newNote.id` và `nextId` sẽ mang giá trị nào ở từng điểm dừng. Sau đó chạy Debug để xác minh từng dự đoán.

**Bài 2 — Tìm chỗ sai khi bỏ chuẩn hóa.** Tạm thay dòng `val content = _uiState.value.draft.trim()` thành `val content = _uiState.value.draft`, nhập `  Học Kotlin  ` và kiểm tra `newNote.text` bằng breakpoint. Quan sát ghi chú trên màn hình có còn khoảng trắng thừa không. Sau khi xác minh, khôi phục `trim()`.

**Bài 3 — Phân biệt sự kiện và recompose.** Đặt một breakpoint ở `addNote()` và một breakpoint tại dòng đọc `state` trong `NotesScreen`. Nhập một vài ký tự, thêm ghi chú rồi ghi lại khi nào mỗi breakpoint dừng. Giải thích vì sao số lần đi qua `NotesScreen` không phải là số lần thêm ghi chú.

### Đối chiếu kết quả

- **Bài 1:** Trước khi chạy dòng `trim()`, `draft` là `"  Học Kotlin  "` và danh sách trống; sau dòng đó `content` là `"Học Kotlin"`; sau khi tạo ghi chú đầu tiên, `newNote.id` là `1`, `nextId` là `2`; sau khi cập nhật, `draft` rỗng và danh sách có một ghi chú.
- **Bài 2:** Khi bỏ `trim()`, `newNote.text` giữ cả khoảng trắng đầu/cuối, nên dữ liệu đã sai **trước bước cập nhật danh sách**. Breakpoint chỉ ra chính xác nơi cần sửa.
- **Bài 3:** `addNote()` chạy theo thao tác gọi hàm; mã `@Composable` có thể chạy lại khi `draft` hoặc `notes` đổi. Đặt breakpoint ở handler và `ViewModel` giúp theo dõi sự kiện rõ hơn.

## 10. Ghi nhớ khi debug

Trước mỗi lần nhấn nút, hãy xác định **giá trị mong đợi**, đặt breakpoint tại nơi tạo ra giá trị đó và dùng **Step Over** để phân biệt trạng thái **trước** và **sau** câu lệnh. Theo dõi ít biểu thức nhưng đúng điểm quan sát sẽ giúp tìm lỗi nhanh hơn việc đặt breakpoint khắp ứng dụng.

Với bài ghi chú đầu tiên, đường đi cốt lõi là **nhập nội dung → `onDraftChange()` → `draft` → `addNote()` → `newNote` → `notes` → Compose hiển thị**. Khi hiểu và kiểm chứng được từng mắt xích, bạn sẽ có nền tảng để debug dữ liệu lưu bằng Room, cập nhật bất đồng bộ và đồng bộ nền bằng WorkManager trong các bài Android tiếp theo.
