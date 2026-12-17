# Hiển thị danh sách bằng LazyColumn với khóa ổn định

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Sử dụng **`LazyColumn`** và hàm `items` để dựng danh sách ghi chú bằng **Kotlin và Jetpack Compose**.
2. Giải thích vì sao khóa `key` theo **ID ổn định** giúp Compose giữ danh tính phần tử khi thêm, xóa, lọc và sắp xếp lại danh sách.
3. Phân biệt **item key**, **vị trí index**, trạng thái cục bộ `remember`/`rememberSaveable` và khái niệm ổn định của đối tượng Compose.
4. Dùng `LazyListState`, `contentType` và các cách tổ chức trạng thái để cải thiện trải nghiệm cuộn và tính nhất quán.
5. Kết nối danh sách với **Room → Flow → Repository → ViewModel → Compose**, giữ ID không đổi khi đồng bộ ngoại tuyến bằng WorkManager.
6. Tự kiểm tra việc bảo toàn trạng thái của từng hàng sau thao tác ghim, đổi thứ tự, cuộn và tái tạo màn hình.

## 1. Bài toán sổ tay: một ghi chú có thể đổi vị trí

Trong ứng dụng sổ tay Android, người dùng có thể ghim ghi chú, thêm mục mới, tìm kiếm hoặc cập nhật dữ liệu từ máy chủ khi có mạng. Danh sách mà **Compose** nhận có thể liên tục đổi thứ tự, dù bản thân ghi chú vẫn là cùng một bản ghi.

Giả sử màn hình có ba ghi chú:

| Vị trí | ID | Tiêu đề |
| ---: | ---: | --- |
| 0 | 101 | Room ngoại tuyến |
| 1 | 102 | Compose cơ bản |
| 2 | 103 | Đồng bộ ghi chú |

Người dùng mở rộng hàng **102** để xem mô tả. Tiếp theo, họ ghim hàng 103 và yêu cầu hàng này lên đầu. Thứ tự mới trở thành **[103, 101, 102]**. Ghi chú **102** đã từ vị trí 1 xuống vị trí 2, nhưng người dùng vẫn kỳ vọng nó **đang mở rộng**.

Compose cần có cách trả lời câu hỏi: “Hàng ở vị trí mới có phải cùng bản ghi ở lần hiển thị trước?” Nếu danh tính được dựa vào **vị trí**, trạng thái hàng có thể bị gắn nhầm. Nếu dùng **khóa theo ID bản ghi**, Compose có thể liên hệ đúng phần tử cũ với phần tử mới.

Bài học này tập trung vào cách chọn và sử dụng khóa khi hiển thị danh sách. Các tầng khác vẫn giữ vai trò riêng: **Room** lưu ghi chú ngoại tuyến, **ViewModel** cung cấp trạng thái hiển thị, và **WorkManager** điều phối đồng bộ nền khi cần.

## 2. LazyColumn và Column khác nhau thế nào?

`Column` xếp nội dung theo chiều dọc; nếu đặt hàng trăm lời gọi composable trực tiếp vào `Column`, chúng cùng thuộc cấu trúc composition đang tạo. `LazyColumn` sử dụng một DSL để mô tả danh sách và chỉ compose/layout nội dung theo nhu cầu vùng nhìn thấy, có thể chuẩn bị thêm những item gần đó.

| Thành phần | Trường hợp sử dụng | Đặc điểm |
| --- | --- | --- |
| `Column` | Một số khối giao diện cố định | Dựng nội dung theo cấu trúc khai báo trực tiếp. |
| **`LazyColumn`** | Danh sách dọc dài, thay đổi thường xuyên | Cơ chế lazy, cuộn dọc, quản lý item theo key. |
| `LazyRow` | Danh sách cuộn ngang | Cùng ý tưởng lazy theo chiều ngang. |
| `LazyVerticalGrid` | Danh sách theo lưới | Tổ chức ô trong nhiều cột. |

Cú pháp tối giản:

```kotlin
LazyColumn {
    item {
        Text("Ghi chú của tôi")
    }

    items(notes) { note ->
        Text(note.title)
    }
}
```

`item { ... }` khai báo một mục độc lập (chẳng hạn tiêu đề), còn `items(notes) { ... }` khai báo mỗi phần tử dữ liệu thành một mục trong danh sách. `LazyColumn` có thể cuộn sẵn; không thêm `verticalScroll` cho chính LazyColumn.

**Lưu ý:** lazy UI không đồng nghĩa tự tải dữ liệu từ API theo trang. Nếu danh sách có hàng chục nghìn bản ghi, việc phân trang hoặc truy vấn theo lô vẫn cần được xử lý riêng ở tầng dữ liệu, ví dụ Room kết hợp Paging.

## 3. Dựng danh sách có khóa theo ID

Đầu tiên, mô tả dữ liệu hiển thị:

```kotlin
data class NoteItem(
    val id: Long,
    val title: String,
    val preview: String,
    val pinned: Boolean
)

val exampleNotes = listOf(
    NoteItem(101L, "Room ngoại tuyến", "Lưu bằng Room", false),
    NoteItem(102L, "Compose cơ bản", "State và recomposition", false),
    NoteItem(103L, "Đồng bộ ghi chú", "Worker chạy khi có mạng", true)
)
```

Một composable danh sách có thể viết như sau:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun NotesList(
    notes: List<NoteItem>,
    onOpen: (Long) -> Unit
) {
    LazyColumn(contentPadding = PaddingValues(vertical = 8.dp)) {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            NoteRow(
                note = note,
                onOpen = { onOpen(note.id) }
            )
        }
    }
}

@Composable
private fun NoteRow(
    note: NoteItem,
    onOpen: () -> Unit
) {
    Column {
        Row {
            if (note.pinned) {
                Text("📌")
                Spacer(Modifier.width(8.dp))
            }
            Text(note.title)
        }
        Text(note.preview)
        TextButton(onClick = onOpen) {
            Text("Mở ghi chú")
        }
    }
}
```

Dòng quan trọng nhất:

```kotlin
items(
    items = notes,
    key = { note -> note.id }
) { note ->
    NoteRow(note, onOpen = { onOpen(note.id) })
}
```

Lambda `key` trả về một giá trị **duy nhất, không đổi** cho mỗi ghi chú. Khi ID 102 chuyển sang vị trí khác, key vẫn là `102L`. Compose có thông tin để duy trì danh tính hàng cùng trạng thái phù hợp của nó.

Trong ví dụ, `Long` là một kiểu key thích hợp. Cần bảo đảm key duy nhất trên phạm vi các item của **cùng LazyColumn**, kể cả item đặc biệt như header.

## 4. Không khai báo key có thể làm state đi theo vị trí

Xét đoạn mã:

```kotlin
LazyColumn {
    items(notes) { note ->
        NoteRow(note, onOpen = { /* ... */ })
    }
}
```

Khi không được cung cấp key, lazy list mặc định nhận diện item theo **vị trí**. Giả sử mỗi hàng có trạng thái cục bộ `expanded`:

```text
Trước khi sắp xếp
Index 0 → ID 101 → expanded = false
Index 1 → ID 102 → expanded = true
Index 2 → ID 103 → expanded = false

Sau khi chuyển ID 103 lên đầu
Index 0 → ID 103
Index 1 → ID 101
Index 2 → ID 102
```

Nếu state vẫn gắn với index 1, **ID 101** có thể nhận trạng thái `expanded = true` dù chính **ID 102** mới là ghi chú người dùng đã mở.

Khi dùng key theo ID, mối liên hệ cần giữ là:

```text
ID 101 → expanded = false
ID 102 → expanded = true
ID 103 → expanded = false
```

Việc đổi thứ tự không thay đổi những danh tính này. Tuy nhiên, key **không phải là cơ chế lưu dữ liệu vĩnh viễn**: nếu item bị loại khỏi danh sách và state bị dọn, ứng dụng có thể cần sở hữu state đó ở một phạm vi cao hơn.

## 5. Cách chọn khóa ổn định

Một key tốt cần đáp ứng:

1. **Duy nhất:** hai item cùng tồn tại trong LazyColumn không được trùng key.
2. **Ổn định:** sửa tiêu đề, ghim, đổi vị trí hoặc đồng bộ không làm key thay đổi đối với cùng bản ghi.
3. **Hỗ trợ lưu trạng thái khi cần:** trên Android, nên sử dụng kiểu có thể lưu được vào `Bundle`, như `Long` hoặc `String`.

| Cách chọn key | Đánh giá | Lý do |
| --- | --- | --- |
| `key = { it.id }` với ID Room không đổi | **Đúng** | Bám theo danh tính bản ghi. |
| `key = { it.localUuid }` với UUID đã lưu | **Đúng** | Dùng được cho ghi chú tạo offline. |
| `key = { index }` | **Sai với danh sách động** | Vị trí đổi khi chèn, xóa hoặc sắp xếp. |
| `key = { it.title }` | **Không an toàn** | Tiêu đề có thể trùng hoặc đổi. |
| `key = { it.hashCode() }` | **Không an toàn** | Có thể trùng hoặc thay đổi theo thuộc tính. |
| `key = { System.currentTimeMillis() }` | **Sai** | Không ổn định giữa các lần đánh giá. |
| `key = { UUID.randomUUID().toString() }` | **Sai** | Sinh ID mới khi Compose tính key. |

### Stable key không phải thuộc tính @Stable

Hai khái niệm khác nhau:

- **Stable item key** trả lời: “Đây có phải cùng một mục dữ liệu sau khi thứ tự thay đổi không?”
- **Stability của tham số/kiểu Compose** liên quan cách Compose xác định khả năng thay đổi và phạm vi recomposition; các annotation như `@Stable` và `@Immutable` có hợp đồng riêng.

Đánh dấu data class bằng `@Stable` **không thay thế** `key = { it.id }`. Và key đúng cũng **không tự bảo đảm** hiệu năng tối ưu: vẫn cần chú ý dữ liệu, truy vấn và cấu trúc item.

## 6. Ví dụ chạy được: ghim một item và giữ trạng thái mở rộng

Ví dụ sau có một nút đưa ghi chú **102** lên đầu. Mỗi hàng có `expanded` được lưu bằng `rememberSaveable`; trạng thái đó phải đi theo ID thay vì vị trí.

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun ReorderNotesDemo() {
    val notes = remember {
        mutableStateListOf(
            NoteItem(101L, "Room ngoại tuyến", "Lưu bằng Room", false),
            NoteItem(102L, "Compose cơ bản", "State và recomposition", false),
            NoteItem(103L, "Đồng bộ ghi chú", "Worker", false)
        )
    }

    Column {
        Button(
            onClick = {
                val position = notes.indexOfFirst { it.id == 102L }
                if (position > 0) {
                    val moved = notes.removeAt(position)
                    notes.add(0, moved)
                }
            }
        ) {
            Text("Đưa ghi chú 102 lên đầu")
        }

        LazyColumn {
            items(
                items = notes,
                key = { note -> note.id }
            ) { note ->
                ExpandableNoteRow(note)
            }
        }
    }
}

@Composable
private fun ExpandableNoteRow(note: NoteItem) {
    var expanded by rememberSaveable { mutableStateOf(false) }

    TextButton(onClick = { expanded = !expanded }) {
        Text(note.id.toString() + ": " + note.title)
    }

    if (expanded) {
        Text(note.preview)
    }
}
```

**Thử theo trình tự:** mở hàng 102 bằng cách bấm vào tiêu đề, thấy dòng “State và recomposition”; sau đó bấm nút đưa ID 102 lên đầu. Hàng 102 thay vị trí nhưng vẫn mở. Có thể tạm bỏ tham số `key`, chạy lại cùng chuỗi thao tác và đối chiếu.

**Vì sao dùng `mutableStateListOf`?** Nó là danh sách snapshot state của Compose, nên việc thêm/xóa/sắp xếp làm UI có thể nhận biết dữ liệu thay đổi. Một `MutableList` thông thường được sửa tại chỗ không nhất thiết phát tín hiệu cập nhật Compose nếu không được đặt trong cơ chế state phù hợp.

**Vì sao `rememberSaveable`?** Trạng thái mở rộng nhỏ có thể cần được khôi phục khi item rời composition vì cuộn và khi Activity được tái tạo trong điều kiện saved state thích hợp. `remember` có thể giữ trạng thái qua recomposition và dịch chuyển item trong danh sách có key, nhưng không bảo đảm giữ lại khi item rời composition.

Nếu một trạng thái bắt buộc tồn tại **sau khi người dùng đóng và mở lại ứng dụng**, cần lưu dữ liệu đó trong ViewModel phối hợp storage bền vững (chẳng hạn Room) theo yêu cầu nghiệp vụ. `rememberSaveable` và item key không thay thế Room.

## 7. Thêm, xóa, lọc và sắp xếp phải giữ ID

Với `exampleNotes`:

```kotlin
// Chèn ghi chú 104 ở đầu.
val inserted = listOf(
    NoteItem(104L, "Mục mới", "Nhập khi offline", false)
) + exampleNotes

// Xóa ghi chú 101.
val removed = exampleNotes.filterNot { it.id == 101L }

// Ghim trước, sau đó theo ID.
val reordered = exampleNotes.sortedWith(
    compareByDescending<NoteItem> { it.pinned }
        .thenBy { it.id }
)

// Chỉ lấy ghi chú liên quan Compose.
val filtered = exampleNotes.filter {
    it.title.contains("Compose", ignoreCase = true)
}
```

Các danh sách có thể khác về thứ tự, số lượng và đối tượng `List` bên ngoài, nhưng ghi chú 102 vẫn dùng **ID 102**. Nếu ứng dụng thay key bằng index, phép chèn 104 đầu danh sách khiến index của mọi ghi chú phía sau dịch chuyển.

```mermaid
flowchart TB
    A["Dữ liệu [101, 102, 103]"] --> B["Thêm 104<br/>[104, 101, 102, 103]"]
    A --> C["Xóa 101<br/>[102, 103]"]
    A --> D["Ghim trước<br/>[103, 101, 102]"]
    A --> E["Lọc Compose<br/>[102]"]
    B --> F["Ghi chú 102 vẫn có key 102"]
    C --> F
    D --> F
    E --> F
```

*Nhánh ghim sử dụng `exampleNotes` có ghi chú 103 được ghim; các phép biến đổi trên là những tình huống độc lập.*

### Khi item tạm biến mất vì bộ lọc

Không nên hiểu rằng key sẽ giữ state vô thời hạn cho item **không còn tham gia danh sách hiển thị**. Khi một ghi chú bị lọc ẩn hoặc bị xóa, state Compose liên quan có thể được dọn. Nếu sản phẩm yêu cầu giữ trạng thái hàng qua nhiều lần ẩn/hiện hoặc chuyển màn hình, hãy nâng phần state quan trọng lên ViewModel theo **map từ ID đến state**, hoặc lưu bền vững nếu cần qua nhiều phiên.

## 8. Quản lý vị trí cuộn với LazyListState

`rememberLazyListState()` tạo và ghi nhớ trạng thái cuộn của LazyColumn; bạn có thể đọc `firstVisibleItemIndex`, `firstVisibleItemScrollOffset` hoặc cuộn theo yêu cầu.

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import kotlinx.coroutines.launch

@Composable
fun ScrollableNotes(notes: List<NoteItem>) {
    val listState = rememberLazyListState()
    val scope = rememberCoroutineScope()

    Column {
        Button(
            onClick = {
                scope.launch {
                    listState.animateScrollToItem(0)
                }
            }
        ) {
            Text("Lên đầu danh sách")
        }

        LazyColumn(state = listState) {
            items(notes, key = { it.id }) { note ->
                Text(note.title)
            }
        }
    }
}
```

`LazyListState` theo dõi vị trí và hỗ trợ cuộn bằng coroutine. `rememberLazyListState()` sử dụng cơ chế lưu/khôi phục vị trí theo trạng thái Compose trong những tình huống phù hợp.

Khóa ổn định hỗ trợ duy trì vị trí của phần tử đang nhìn thấy khi các item **phía trước** được thêm hoặc xóa. Song nếu người dùng bấm “Lên đầu danh sách”, lệnh `animateScrollToItem(0)` chủ động thay đổi vị trí; key không ngăn điều đó.

**Quyết định UX nên rõ ràng:** việc ghim một ghi chú có cần tự cuộn lên đầu hay nên giữ vùng người dùng đang đọc? Kết quả không chỉ do kỹ thuật, mà phụ thuộc yêu cầu sản phẩm.

## 9. Kết hợp header, item rỗng và contentType

Nếu một LazyColumn có header, thông báo rỗng và các hàng ghi chú, hãy đặt **key riêng** cho từng mục và có thể khai báo `contentType` để Compose nhận biết những loại nội dung có cấu trúc tương tự.

```kotlin
@Composable
fun NotesWithHeader(notes: List<NoteItem>) {
    LazyColumn {
        item(
            key = "notes-header",
            contentType = "header"
        ) {
            Text("Danh sách ghi chú")
        }

        if (notes.isEmpty()) {
            item(
                key = "empty-message",
                contentType = "message"
            ) {
                Text("Chưa có ghi chú nào")
            }
        }

        items(
            items = notes,
            key = { note -> "note-" + note.id },
            contentType = { "note" }
        ) { note ->
            Text(note.title)
        }
    }
}
```

Trong ví dụ này:

- `"notes-header"` và `"empty-message"` là key cho item đặc biệt.
- `"note-" + note.id` đặt tên riêng cho key ghi chú, tránh va chạm với key của header/message.
- Tất cả ghi chú có `contentType = "note"` vì dùng cấu trúc hàng tương tự.
- **`contentType` được phép giống nhau** giữa nhiều item; **`key` thì phải duy nhất** trong LazyColumn.

Khi hai item có cùng key, Compose không thể ánh xạ duy nhất state theo item; lazy layout thường báo lỗi khóa trùng. Đừng sửa bằng cách cộng index vào key nếu index sẽ đổi theo thứ tự. Hãy bảo đảm ID duy nhất từ nguồn dữ liệu.

## 10. Khóa ổn định khi tạo ghi chú ngoại tuyến

Ứng dụng dùng Room và WorkManager có thể tạo ghi chú khi không có mạng. Khi đồng bộ, server mới cấp ID chính thức. Nếu UI dùng **remote ID** làm key, key có thể thay đổi tại thời điểm đồng bộ, khiến Compose coi bản ghi là item khác.

Một phương án là giữ **ID cục bộ bất biến** cho mỗi bản ghi:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val localId: String,
    val remoteId: String?,
    val title: String,
    val body: String,
    val pendingSync: Boolean
)
```

Tạo ID **một lần** khi tạo ghi chú ở tầng Repository:

```kotlin
import java.util.UUID

fun createOfflineNote(title: String, body: String): NoteEntity =
    NoteEntity(
        localId = UUID.randomUUID().toString(),
        remoteId = null,
        title = title,
        body = body,
        pendingSync = true
    )
```

Khi server trả `remoteId`, Repository cập nhật trường này và cờ đồng bộ, nhưng **không đổi localId**. LazyColumn dùng:

```kotlin
items(
    items = notes,
    key = { note -> note.localId }
) { note ->
    Text(note.title)
}
```

**Không tạo `UUID.randomUUID()` trong lambda `key`.** Khi đó mỗi lần Compose đánh giá key có thể tạo một danh tính khác. Với ID `Long` tự tăng do Room cấp, cũng phải dùng ID đã được lưu ổn định, không lấy giá trị tạm bị thay thế tùy ý.

### Ranh giới trách nhiệm

```text
Room → DAO Flow → Repository → ViewModel → LazyColumn(key = localId)
                          ^
                          |
                     WorkManager
              đồng bộ dữ liệu pending
```

LazyColumn chỉ **hiển thị và quản lý danh tính UI**. Room lưu dữ liệu người dùng; Repository xử lý mapping và ghi cờ đồng bộ; WorkManager điều phối công việc nền có ràng buộc mạng. Key đúng không thay thế xử lý xung đột, tính duy nhất database hay idempotency của API.

## 11. Luồng ViewModel → Compose với danh sách có ID

Giả định Repository có `observeNotes()` phát `Flow<List<NoteItem>>`. ViewModel chuyển thành `StateFlow`:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteItem>>
}

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val notes: StateFlow<List<NoteItem>> =
        repository.observeNotes()
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = emptyList()
            )
}
```

Composable thu state theo vòng đời:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpen: (Long) -> Unit
) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()

    NotesList(
        notes = notes,
        onOpen = onOpen
    )
}
```

Dữ liệu qua các lần phát Flow có thể là những đối tượng `NoteItem` mới và thứ tự có thể đổi. Khi ID giữ nguyên, LazyColumn vẫn nhận diện từng ghi chú.

**Phân chia state:** trạng thái mở rộng nhỏ của một hàng có thể ở Compose; trạng thái điều hướng, thao tác và nghiệp vụ thuộc ViewModel; nội dung ghi chú đã lưu nằm trong Room. Khi đồng bộ từ WorkManager, Repository ghi Room để Flow phát danh sách mới. Không cần giữ thêm một danh sách mutable riêng tại Compose nếu nguồn dữ liệu chính đã là Flow.

## 12. Hiệu năng và hiệu ứng thay đổi vị trí

Key giúp danh tính đúng, nhưng không làm biến mất mọi recomposition hoặc tự tối ưu truy vấn. Để danh sách dài mượt, cần lưu ý:

- **Truy vấn dữ liệu:** lọc, sắp xếp và phân trang ở Room/Repository khi tập dữ liệu lớn; tránh tải tất cả ghi chú để tìm vài mục.
- **Composable của từng hàng:** hạn chế tính toán nặng, kết nối mạng, I/O hoặc tạo đối tượng không cần thiết trong phần thân item.
- **Nguồn trạng thái:** dùng `StateFlow`, `mutableStateListOf` hoặc các cơ chế quan sát phù hợp; sửa `MutableList` thường ở ngoài state có thể không kích hoạt UI cập nhật.
- **Nhiều kiểu item:** dùng `contentType` để cung cấp thông tin hỗ trợ tái sử dụng bố cục khi cần.
- **Danh sách cuộn lồng nhau:** tránh đặt một LazyColumn cuộn dọc trong vùng cuộn dọc có chiều cao không giới hạn.
- **Đo đạc thực tế:** thử trên emulator và thiết bị mục tiêu, quan sát jank và thời gian khung hình trước khi tối ưu.

Với phiên bản Compose Foundation hỗ trợ API, `Modifier.animateItem()` có thể tạo hiệu ứng thêm/xóa/đổi vị trí item:

```kotlin
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.animateItem
import androidx.compose.material3.Text
import androidx.compose.ui.Modifier

LazyColumn {
    items(notes, key = { it.id }) { note ->
        Text(
            text = note.title,
            modifier = Modifier
                .fillMaxWidth()
                .animateItem()
        )
    }
}
```

**Lưu ý phiên bản:** nếu dự án đang dùng Compose Foundation cũ chưa có `animateItem()`, phải kiểm tra phiên bản thực tế và dùng API tương ứng. Khóa theo ID giúp hệ thống hiểu **item nào đang di chuyển**; hiệu ứng không thể suy ra đúng nếu key thay đổi ngẫu nhiên.

## 13. Bảng xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân nên kiểm tra | Cách khắc phục |
| --- | --- | --- |
| Mở ghi chú 102 rồi sắp xếp, ghi chú khác lại mở rộng | State bị gắn theo vị trí | Sử dụng key theo ID và đặt state đúng phạm vi. |
| Hàng thu gọn khi cuộn rất xa rồi quay lại | Dùng `remember` cho state bị loại khỏi composition | Dùng `rememberSaveable` cho state UI nhỏ nếu cần. |
| Có lỗi trùng key | Hai ghi chú trùng ID hoặc header trùng với key item | Bảo đảm key duy nhất; có thể thêm tiền tố loại item. |
| Dữ liệu đổi nhưng danh sách không cập nhật | Sửa `MutableList` không được Compose quan sát | Dùng snapshot state list hoặc phát danh sách mới qua Flow. |
| Đồng bộ xong hàng bị coi là item mới | Key dùng remote ID mới được cấp | Giữ local ID ổn định và ánh xạ remote ID riêng. |
| Header và hàng ghi chú có cùng key | Không có namespace key | Dùng `"header"`, `"note-" + id` riêng. |
| Thêm mục mới khiến vùng cuộn nhảy | Key theo index hoặc có lệnh cuộn tự động | Dùng ID, xem lại `LazyListState` và UX cuộn. |
| Danh sách rất dài bị giật | Item phức tạp, xử lý dữ liệu quá lớn trong UI | Kiểm tra query, Paging, contentType và đo hiệu năng. |
| State bị mất sau lọc ẩn dài | Item đã bị loại khỏi composition, state không được giữ | Nâng state cần thiết lên ViewModel theo ID. |
| Key thay đổi mỗi lần recomposition | Tạo UUID/thời gian ngay trong key | Sinh ID một lần khi tạo bản ghi, lưu Room. |

## 14. Bài thực hành và đáp án tự đối chiếu

Dùng dữ liệu sau, xem mọi phép biến đổi là **độc lập**, trừ khi đề bài nói rõ khác:

```kotlin
val notes = listOf(
    NoteItem(101L, "Room ngoại tuyến", "A", false),
    NoteItem(102L, "Compose cơ bản", "B", false),
    NoteItem(103L, "Đồng bộ ghi chú", "C", true)
)
```

### Đề bài

**A.** Viết một LazyColumn có header và ba hàng. Mỗi hàng sử dụng key gắn với `NoteItem.id`, phân biệt với key của header.

**B.** Hàng 102 sử dụng `rememberSaveable` để giữ `expanded = true` sau khi người dùng mở rộng. Khi sắp xếp ghi chú ghim lên trước, trạng thái mở rộng phải thuộc hàng nào?

**C.** Xác định thứ tự ID sau từng thao tác: thêm ID 104 lên đầu; xóa ID 101; chỉ giữ những tiêu đề chứa “Compose”. Cho biết key của ghi chú 102 có thay đổi không.

**D.** Ghi chú mới có `localId = "local-a"`; server cấp `remoteId = "server-42"` sau đồng bộ. Nên dùng trường nào làm key?

**E.** Đoạn mã dưới có giải quyết vấn đề vị trí hay không?

```kotlin
items(notes.size) { index ->
    Text(notes[index].title)
}
```

**F.** Một hàng đang có `expanded = true`, sau đó biến mất vì bộ lọc và được đưa trở lại. Nếu sản phẩm bắt buộc khôi phục trạng thái mở rộng, bạn có nên chỉ trông chờ vào item key không? Nêu hướng xử lý.

### Đáp án tự đối chiếu

**A.** Ví dụ:

```kotlin
LazyColumn {
    item(key = "header") {
        Text("Sổ tay")
    }

    items(
        items = notes,
        key = { note -> "note-" + note.id }
    ) { note ->
        Text(note.title)
    }
}
```

**B.** Hàng **102** phải giữ `expanded = true`. Dữ liệu được sắp xếp là **[103, 101, 102]** nếu dùng `sortedWith(compareByDescending<NoteItem> { it.pinned })` và giữ thứ tự tương đối của hai hàng chưa ghim. Khóa ID 102 không đổi dù hàng chuyển xuống.

**C.**

| Phép biến đổi trên danh sách ban đầu | Thứ tự ID | Key ghi chú 102 |
| --- | --- | --- |
| Chèn 104 lên đầu | `[104, 101, 102, 103]` | `102` |
| Xóa 101 | `[102, 103]` | `102` |
| Lọc tiêu đề chứa Compose | `[102]` | `102` |

Nếu sử dụng prefix như câu A, key luôn là `"note-102"`.

**D.** Chọn **`localId`** vì ID đó được tạo một lần, lưu tại máy và không thay đổi khi server cấp remote ID. Cần quy định ánh xạ giữa hai ID trong Repository/Room.

**E.** **Không.** Hàm `items(count)` đang nhận diện phần tử theo vị trí. Khi chèn hoặc sắp xếp, `notes[index]` đổi bản ghi. Chọn overload `items(items = notes, key = { it.id })` để gắn danh tính theo ID.

**F.** Không nên chỉ dựa vào key nếu trạng thái phải tồn tại qua việc item bị loại khỏi composition lâu hoặc chuyển màn hình. Hãy giữ map trạng thái theo ID trong ViewModel hoặc một chủ sở hữu state phù hợp. Nếu bắt buộc khôi phục sau mở lại ứng dụng, lưu giá trị cần thiết vào storage bền vững.

### Kiểm tra thủ công trên Android Emulator

1. Hiển thị ba ghi chú, xác nhận ID và thứ tự.
2. Mở hàng 102 rồi ghim/đưa hàng 103 lên đầu; trạng thái phải vẫn gắn với 102.
3. Chèn và xóa ghi chú phía trước vùng nhìn thấy; kiểm tra vị trí cuộn có phù hợp với yêu cầu UX.
4. Cuộn xuống xa rồi trở lại; kiểm tra trạng thái hàng đã chọn và cơ chế `rememberSaveable`.
5. Xoay thiết bị để kiểm tra phục hồi trạng thái trong trường hợp Activity được tái tạo.
6. Giả lập Room phát danh sách mới sau đồng bộ, giữ nguyên local ID; kiểm tra từng hàng vẫn đại diện đúng ghi chú.

## 15. Ghi nhớ

- **`LazyColumn`** hiển thị danh sách dọc theo cơ chế lazy và hỗ trợ key cho từng item.
- **`items(notes, key = { it.id })`** giúp Compose theo dõi đúng danh tính khi item thay vị trí, có bản ghi mới hoặc xóa mục khác.
- Key phải **duy nhất, không đổi với cùng bản ghi** và có kiểu phù hợp với cơ chế saved state khi cần. Index, tiêu đề, UUID sinh trong composition không đáp ứng yêu cầu cho danh sách động.
- **`rememberSaveable`** phù hợp với trạng thái UI nhỏ; dữ liệu ghi chú cần tồn tại qua nhiều phiên nên được lưu trong Room.
- **`LazyListState`** quản lý cuộn; **`contentType`** mô tả loại layout để hỗ trợ tái sử dụng, không thay cho key.
- Với kiến trúc **Kotlin + Compose + ViewModel + Room + WorkManager**, giữ **local ID ổn định** từ dữ liệu tới UI, kể cả khi mạng quay lại và worker cập nhật bản ghi.

### Tài liệu tham khảo

- [Android Developers — Lists and grids in Compose](https://developer.android.com/develop/ui/compose/lists): lazy lists, key, content type.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): remember, recomposition và quản lý state.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): rememberSaveable và khôi phục trạng thái.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel và UI state.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu bền vững trên thiết bị.
