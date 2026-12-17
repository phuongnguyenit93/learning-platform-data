# Viết hàm @Composable nhận dữ liệu của một hàng ghi chú

## Mục tiêu bài học

Trong chương **Nền tảng Compose**, bài học này thực hành một đơn vị giao diện nhỏ nhưng rất phổ biến trong ứng dụng Android: **hàng ghi chú** trên màn hình danh sách. Người học sẽ viết hàm Kotlin có đánh dấu `@Composable`, nhận dữ liệu của **một** ghi chú qua tham số, rồi dùng Jetpack Compose để hiển thị tiêu đề, tóm tắt, thời gian cập nhật và trạng thái ghim.

Sau bài học, bạn có thể:

1. Giải thích một hàm `@Composable` nhận tham số và tạo UI khai báo như thế nào.
2. Tạo kiểu dữ liệu `NoteRowUi` dành cho giao diện, rồi viết `NoteRow(note, onNoteClick, modifier)` để **cùng một hàm** hiển thị nhiều bản ghi khác nhau.
3. Bố trí nội dung bằng `Row`, `Column`, `Text`, `Modifier`, `weight`, khoảng cách và giới hạn số dòng.
4. Chuyển sự kiện nhấn hàng ghi chú lên màn hình cha qua callback; giữ `NoteRow` không sở hữu dữ liệu Room, điều hướng hay trạng thái toàn màn hình.
5. Xem trước thành phần bằng `@Preview`, đưa nó vào `LazyColumn` với khóa ổn định và kiểm tra một số trạng thái bằng Compose UI Test.
6. Phân biệt dữ liệu hiển thị truyền vào Composable với trạng thái do ViewModel/StateFlow và Room quản lý trong ứng dụng lớn hơn.

**Bối cảnh ví dụ:** ứng dụng học tập ngoại tuyến có màn hình **Sổ tay**. Mỗi hàng cho biết người học đã ghi gì về Android. Khi nhấn hàng, ứng dụng mở màn hình soạn thảo ghi chú. Phần này chỉ xây dựng thành phần giao diện; lớp lưu dữ liệu, đồng bộ bằng WorkManager và màn hình điều hướng hoàn chỉnh sẽ được kết nối ở bước khác.

---

## 1. Từ một hàng ghi chú đến một hàm @Composable

Trong giao diện XML truyền thống, một hàng danh sách có thể là `item_note.xml` được inflate rồi gán text qua `RecyclerView.ViewHolder`. Với Compose, ta mô tả **UI ứng với dữ liệu hiện tại** bằng hàm Kotlin có annotation `@Composable`.

Ví dụ ngắn nhất:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NoteTitle(title: String) {
    Text(text = title)
}
~~~

Cách sử dụng trong một hàm Composable khác:

~~~kotlin
@Composable
fun ExampleScreen() {
    NoteTitle(title = "Ôn Kotlin cơ bản")
    NoteTitle(title = "Vòng đời Activity")
}
~~~

Hai lần gọi dùng cùng một định nghĩa `NoteTitle`, nhưng nhận dữ liệu khác nhau. Compose sẽ xây dựng và cập nhật cây UI theo các lời gọi Composable và state liên quan.

**Điểm quan trọng:**

- `@Composable` đánh dấu hàm có thể tham gia quá trình **composition**. Hàm thường trả `Unit`, nhưng mô tả các thành phần UI được phát ra qua các lời gọi Composable bên trong.
- Tham số như `title: String` là **dữ liệu đầu vào**; giá trị cụ thể do caller cung cấp.
- Khi dữ liệu mà UI quan sát thay đổi, Compose có thể gọi lại những phần cần thiết qua **recomposition**. Vì vậy hàm mô tả UI nên tránh tác dụng phụ không được kiểm soát.
- Không dùng hàm Composable như một hàm Kotlin tùy ý trong một hàm không Composable; hãy gọi nó từ một phạm vi composition hợp lệ, ví dụ bên trong `setContent { ... }`, Composable cha hoặc nội dung `@Preview`.
- `@Composable` **không** biến hàm thành Activity, Fragment hoặc ViewModel. Đó là hàm xây dựng một phần giao diện.

### 1.1. Xác định dữ liệu cần hiển thị

Thiết kế hàng ghi chú trong bài:

| Trường | Ý nghĩa trên UI | Ví dụ |
|---|---|---|
| `id` | Mã ổn định dùng để nhận biết ghi chú và mở trang chi tiết | `42L` |
| `title` | Tiêu đề ghi chú | `Ôn Jetpack Compose` |
| `summary` | Đoạn xem trước nội dung | `Composable nhận state qua tham số...` |
| `updatedLabel` | Chuỗi thời gian đã định dạng cho người dùng | `Đã sửa 14:30` |
| `isPinned` | Có ghim lên đầu danh sách không | `true` |

Không cần đưa toàn bộ `Room Entity`, file đính kèm, quyền chỉnh sửa hay trạng thái đồng bộ vào một hàng chỉ hiển thị năm thông tin trên. UI model giúp xác định rõ **hàm cần gì để vẽ**.

---

## 2. Khai báo kiểu dữ liệu một hàng ghi chú

Tạo một `data class` Kotlin dành cho UI:

~~~kotlin
data class NoteRowUi(
    val id: Long,
    val title: String,
    val summary: String,
    val updatedLabel: String,
    val isPinned: Boolean
)
~~~

Tạo dữ liệu mẫu:

~~~kotlin
val composeNote = NoteRowUi(
    id = 42L,
    title = "Ôn Jetpack Compose",
    summary = "Composable nhận dữ liệu qua tham số và vẽ UI.",
    updatedLabel = "Đã sửa 14:30",
    isPinned = true
)

val roomNote = NoteRowUi(
    id = 43L,
    title = "Room ngoại tuyến",
    summary = "Lưu tiến độ và ghi chú khi chưa có Internet.",
    updatedLabel = "Hôm qua",
    isPinned = false
)
~~~

**Vì sao chỉ dùng `val`?** Khi dữ liệu của một hàng thay đổi, ViewModel hoặc màn hình cha có thể tạo `NoteRowUi` mới rồi truyền vào. Đây là lối thiết kế dễ suy luận với Compose: UI nhận một snapshot dữ liệu thay vì tự sửa field của object đang hiển thị. `val` giúp không gán lại property, nhưng **không tự đảm bảo mọi object lồng bên trong đều bất biến**; ví dụ này chỉ có các kiểu giá trị đơn giản.

### 2.1. UI model khác Room entity

Room có thể lưu thêm `updatedAtMillis`, `createdAtMillis`, `syncedAt`, `ownerId` hoặc trạng thái đồng bộ. Hàng Compose chỉ cần `updatedLabel` đã được đổi sang chuỗi hiển thị phù hợp với ngôn ngữ và vùng giờ của người học.

Một luồng dữ liệu thường thấy:

~~~mermaid
flowchart LR
    DB[(Room: NoteEntity)] --> Repository[NoteRepository]
    Repository --> VM[NotesViewModel]
    VM -->|StateFlow danh sách NoteRowUi| Screen[NotesScreen]
    Screen -->|Mỗi NoteRowUi| Row[NoteRow Composable]
    Row -->|onNoteClick id| Screen
    Screen -->|Điều hướng| Detail[Màn hình ghi chú]
~~~

**Hàm `NoteRow` không tự mở Room, không gọi API, không khởi động WorkManager.** Nó nhận dữ liệu đã chuẩn bị và báo sự kiện nhấn cho bên sở hữu hành vi.

---

## 3. Viết hàm NoteRow đầy đủ

### 3.1. Mã Kotlin

Ví dụ dùng Material 3 và các thành phần layout cơ bản. Có thể đặt `NoteRowUi` và `NoteRow` trong file Kotlin phù hợp, chẳng hạn `NoteRow.kt`.

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
fun NoteRow(
    note: NoteRowUi,
    onNoteClick: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clickable(
                onClickLabel = "Mở ghi chú: ${note.title.ifBlank { "Chưa đặt tên" }}"
            ) {
                onNoteClick(note.id)
            }
            .padding(horizontal = 16.dp, vertical = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(
                text = note.title.ifBlank { "Ghi chú chưa đặt tên" },
                style = MaterialTheme.typography.titleMedium,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis
            )

            Text(
                text = note.summary.ifBlank { "Chưa có nội dung" },
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )

            Row(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = note.updatedLabel,
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                if (note.isPinned) {
                    Text(
                        text = "Đã ghim",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.primary
                    )
                }
            }
        }
    }
}
~~~

Để dùng được mẫu, module cần dependency Jetpack Compose UI/Foundation, Material 3 và cấu hình Compose của dự án. Trong Android Studio, IDE sẽ giúp import các `Row`, `Column`, `Modifier`, `Text` tương ứng. Các đoạn mã giả định đã có `NoteRowUi` đúng package; chúng không tự tạo project Gradle hoàn chỉnh.

### 3.2. Đọc chữ ký hàm

~~~kotlin
@Composable
fun NoteRow(
    note: NoteRowUi,
    onNoteClick: (Long) -> Unit,
    modifier: Modifier = Modifier
)
~~~

| Thành phần | Vai trò |
|---|---|
| `@Composable` | Cho phép hàm tham gia composition và phát ra UI. |
| `note: NoteRowUi` | **Dữ liệu một hàng**; caller quyết định hàng nào đang hiển thị. |
| `onNoteClick: (Long) -> Unit` | Callback nhận ID của hàng khi người dùng chạm. Không điều hướng trực tiếp trong `NoteRow`. |
| `modifier: Modifier = Modifier` | Cho caller tùy biến vị trí, kích thước, semantics hoặc test tag; có giá trị mặc định để không phải truyền mỗi lần. |

**Vì sao callback chỉ nhận `Long`?** `NoteRow` biết ID của ghi chú, nhưng không biết app sử dụng Navigation Compose, Activity riêng hay một panel hai cột. Caller có thể dùng ID đó để quyết định thao tác. Một API nhận toàn bộ `NoteRowUi` cũng có thể hợp lệ; chọn kiểu callback theo thông tin mà bên ngoài cần.

### 3.3. Hiểu bố cục Row và Column

~~~text
NoteRow (Row: chiều ngang)
└── Column (chiếm phần ngang còn lại bằng weight)
    ├── Text: tiêu đề (tối đa 1 dòng)
    ├── Text: trích đoạn (tối đa 2 dòng)
    └── Row: nhãn thời gian + nhãn ghim (nếu có)
~~~

- `Row` sắp xếp thành phần con **theo chiều ngang**.
- `Column` sắp xếp thành phần con **theo chiều dọc**.
- `Arrangement.spacedBy(12.dp)` giữ khoảng cách ngang giữa các con của Row; `spacedBy(4.dp)` giữ khoảng cách dọc giữa các Text.
- `Alignment.CenterVertically` căn giữa nội dung theo trục dọc của Row.
- `Modifier.weight(1f)` cho Column sử dụng khoảng không gian ngang được phân bổ của Row. Nếu sau này thêm một icon ở bên phải, phần text có thể co lại đúng cách.
- `weight` là modifier dùng trong scope của `Row`/`Column` tương ứng; đoạn mã này sử dụng `Modifier.weight(1f)` bên trong nội dung `Row`.
- `maxLines` kết hợp `TextOverflow.Ellipsis` giúp hàng không tăng chiều cao quá lớn khi tiêu đề hoặc nội dung dài.

**Không hiểu nhầm:** `Modifier.weight` không thay `Modifier.fillMaxWidth`. `fillMaxWidth` ở Row áp dụng chiều ngang của **toàn hàng**; `weight` bên trong Row áp dụng cách phân phối khoảng trống giữa **các con**.

### 3.4. Vai trò của Modifier và thứ tự modifier

Trong ví dụ:

~~~kotlin
modifier
    .fillMaxWidth()
    .clickable { onNoteClick(note.id) }
    .padding(horizontal = 16.dp, vertical = 12.dp)
~~~

Chuỗi này làm hàng chiếm bề ngang sẵn có, tạo vùng nhấn bao quanh cả hàng, sau đó thêm khoảng đệm bên trong. **Thứ tự modifier có ý nghĩa.** Nếu chuyển `padding` lên trước `clickable`, vùng ngoài padding không còn nằm trong vùng nhấn theo cùng cách.

Một hàng trong danh sách nên có vùng nhấn đủ rộng và phản hồi tương tác rõ ràng. `Modifier.clickable` tích hợp semantics của thao tác nhấn và phản hồi theo cơ chế Compose; có thể cung cấp nhãn truy cập bằng `onClickLabel` khi thích hợp.

### 3.5. Các trường hợp dữ liệu đặc biệt

Ví dụ có hai fallback:

~~~kotlin
note.title.ifBlank { "Ghi chú chưa đặt tên" }
note.summary.ifBlank { "Chưa có nội dung" }
~~~

`ifBlank` xử lý chuỗi rỗng hoặc chỉ toàn khoảng trắng, tránh hiển thị một hàng trống hoàn toàn. Với thời gian cập nhật, `updatedLabel` phải do tầng chuẩn bị UI cung cấp chuỗi có ý nghĩa; nếu ứng dụng cho phép chưa có thời gian, hãy xác định fallback riêng trong UI model hoặc thay đổi kiểu thành `String?` và xử lý tường minh.

Chỉ giới hạn số dòng ở giao diện **không cắt nội dung dữ liệu trong Room**. Người dùng vẫn đọc nội dung đầy đủ ở màn hình chi tiết.

---

## 4. Gọi NoteRow với dữ liệu cụ thể

Có thể hiển thị một hàng độc lập từ một Composable cha:

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable

@Composable
fun SingleNoteExample(
    onOpenNote: (Long) -> Unit
) {
    val note = NoteRowUi(
        id = 42L,
        title = "Ôn Jetpack Compose",
        summary = "Composable nhận dữ liệu và báo sự kiện về cha.",
        updatedLabel = "Đã sửa 14:30",
        isPinned = true
    )

    MaterialTheme {
        Surface {
            NoteRow(
                note = note,
                onNoteClick = onOpenNote
            )
        }
    }
}
~~~

Caller khác có thể dùng cùng `NoteRow` với `NoteRowUi(id = 43L, ...)` mà không sửa code của hàm. Vì dữ liệu đến từ tham số, đây là một **reusable composable**.

Khi màn hình cha có callback mở chi tiết:

~~~kotlin
@Composable
fun NotebookHome(
    openNoteDetail: (Long) -> Unit
) {
    val note = NoteRowUi(
        id = 43L,
        title = "Room ngoại tuyến",
        summary = "DAO và Flow giúp lưu, quan sát dữ liệu cục bộ.",
        updatedLabel = "Hôm qua",
        isPinned = false
    )

    NoteRow(
        note = note,
        onNoteClick = { noteId ->
            openNoteDetail(noteId)
        }
    )
}
~~~

`NoteRow` không cần biết `openNoteDetail` thực hiện điều hướng nào. Việc truyền sự kiện từ con lên cha thường gọi là **event hoisting**; giữ state và hành vi ở nơi có đủ ngữ cảnh. Trong app thực tế, composable cha có thể gọi `navController.navigate(...)`, nhưng không nên nhúng `NavController` vào API của một hàng dùng lại nhiều nơi nếu chỉ cần callback.

---

## 5. Stateless Composable và state hoisting

Trong một hàng ghi chú, có hai loại thông tin cần phân biệt:

- **Dữ liệu cần hiển thị**: `title`, `summary`, `updatedLabel`, `isPinned`. Chúng đến từ `note`.
- **Sự kiện người dùng**: chạm hàng để mở chi tiết. Hàm gọi `onNoteClick(note.id)` và giao quyền xử lý cho cha.

`NoteRow` ở trên **không gọi `remember { mutableStateOf(...) }`** để tự tạo bản sao `isPinned` hoặc `title`. Nếu có nút ghim/bỏ ghim tương tác, màn hình cha nên truyền thêm callback `onTogglePinned(id)`; ViewModel cập nhật dữ liệu qua repository, rồi phát `NoteRowUi` mới.

### 5.1. Ví dụ tránh giữ state trùng lặp

Mẫu **dễ lỗi**:

~~~kotlin
@Composable
fun ProblematicNoteRow(note: NoteRowUi) {
    // Không nên: trạng thái sao chép ở lần composition đầu,
    // có thể không cập nhật đúng khi caller truyền note mới.
    var localPinned by remember { mutableStateOf(note.isPinned) }
    Text(if (localPinned) "Đã ghim" else "Chưa ghim")
}
~~~

Nếu sau đó Room phát bản ghi `isPinned=false` nhưng `localPinned` vẫn giữ `true`, UI lệch khỏi nguồn dữ liệu.

Mẫu **đề xuất**:

~~~kotlin
@Composable
fun PinnedLabel(isPinned: Boolean) {
    if (isPinned) {
        Text("Đã ghim")
    }
}
~~~

`PinnedLabel` luôn phản ánh tham số hiện tại. Nếu cần thay đổi ghim, hãy nâng sự kiện lên caller và cập nhật ở một nơi thống nhất.

### 5.2. Luồng dữ liệu một chiều

~~~mermaid
flowchart TD
    A[Room / Repository] --> B[ViewModel: danh sách NoteRowUi]
    B --> C[NotesScreen]
    C --> D[NoteRow: vẽ dữ liệu]
    D -->|Chạm hàng id 42| C
    C --> E[Điều hướng tới ghi chú 42]
    E -->|Sửa và lưu| A
~~~

Trong một app ngoại tuyến, Room giữ nội dung bền vững; ViewModel biến đổi/quan sát dữ liệu thành `StateFlow`; màn hình nhận state qua API vòng đời; hàng ghi chú chỉ render một snapshot. WorkManager có thể đồng bộ với server khi có mạng, nhưng **không** nên được khởi động mỗi lần `NoteRow` recomposition.

---

## 6. Hiển thị nhiều NoteRow bằng LazyColumn

Một hàm cho **một** hàng có thể được gọi nhiều lần trong màn hình danh sách. Với dữ liệu có thể dài, Compose cung cấp `LazyColumn` để tạo và bố trí những item cần thiết theo vùng hiển thị.

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

@Composable
fun NotesList(
    notes: List<NoteRowUi>,
    onOpenNote: (Long) -> Unit,
    modifier: Modifier = Modifier
) {
    LazyColumn(modifier = modifier) {
        items(
            items = notes,
            key = { note -> note.id }
        ) { note ->
            NoteRow(
                note = note,
                onNoteClick = onOpenNote
            )
            HorizontalDivider()
        }
    }
}
~~~

Dữ liệu mẫu:

~~~kotlin
@Composable
fun NotesListExample(
    onOpenNote: (Long) -> Unit
) {
    val sampleNotes = listOf(
        NoteRowUi(
            id = 42L,
            title = "Ôn Jetpack Compose",
            summary = "Tạo giao diện bằng hàm Composable.",
            updatedLabel = "14:30 hôm nay",
            isPinned = true
        ),
        NoteRowUi(
            id = 43L,
            title = "Room ngoại tuyến",
            summary = "Lưu ghi chú và tiến độ học trên máy.",
            updatedLabel = "Hôm qua",
            isPinned = false
        ),
        NoteRowUi(
            id = 44L,
            title = "WorkManager",
            summary = "Đồng bộ khi có Internet và xử lý retry.",
            updatedLabel = "Thứ hai",
            isPinned = false
        )
    )

    NotesList(
        notes = sampleNotes,
        onOpenNote = onOpenNote
    )
}
~~~

**Vì sao dùng `key = { note.id }`?** Khóa ổn định giúp Compose nhận diện đúng item khi có chèn, xóa, sắp xếp hoặc ghim ghi chú làm thay đổi thứ tự. Nếu dùng vị trí làm danh tính, state gắn với item có thể bị áp sai sau khi sắp xếp. ID phải duy nhất trong danh sách, không đổi theo vị trí; kiểu `Long` phù hợp với nhiều trường hợp dùng Room ID.

### 6.1. Danh sách có trạng thái rỗng

`LazyColumn` không tự tạo UI giải thích khi danh sách rỗng. Caller có thể chọn hiển thị lời nhắc:

~~~kotlin
@Composable
fun NotesContent(
    notes: List<NoteRowUi>,
    onOpenNote: (Long) -> Unit
) {
    if (notes.isEmpty()) {
        Text("Chưa có ghi chú. Hãy tạo ghi chú đầu tiên.")
    } else {
        NotesList(notes = notes, onOpenNote = onOpenNote)
    }
}
~~~

Trong sản phẩm, có thể bổ sung nút tạo ghi chú, trạng thái đang tải và lỗi; đó là trạng thái của **màn hình**, không phải trách nhiệm của **một hàng ghi chú**.

---

## 7. Kết nối với ViewModel và StateFlow

`NoteRow` nhận dữ liệu tĩnh thông qua tham số, nhưng ứng dụng thực có thể lấy danh sách từ Room qua ViewModel. Ví dụ ViewModel giả định có:

~~~kotlin
class NotesViewModel : ViewModel() {
    // Được khởi tạo từ Repository hoặc DAO ở implementation thật.
    val notes: StateFlow<List<NoteRowUi>> = /* ... */
}
~~~

Trong màn hình cha, dùng API thu thập state có ý thức về vòng đời:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (Long) -> Unit
) {
    val notes by viewModel.notes.collectAsStateWithLifecycle()

    NotesContent(
        notes = notes,
        onOpenNote = onOpenNote
    )
}
~~~

Đây là mẫu kết nối **giả định ViewModel đã tồn tại**, không phải một lớp `NotesViewModel` chạy độc lập chỉ từ dòng khai báo placeholder. Trong project thực, ViewModel nên được cấp qua constructor/DI phù hợp, repository ánh xạ entity Room thành `NoteRowUi` và quản lý trạng thái loading/error riêng.

**Luồng hoạt động:**

1. Room hoặc repository phát danh sách ghi chú mới.
2. ViewModel phát danh sách `NoteRowUi` tương ứng.
3. `collectAsStateWithLifecycle()` cập nhật Compose state khi vòng đời màn hình phù hợp.
4. `NotesContent`/`NotesList` nhận danh sách mới.
5. `NoteRow` vẽ giá trị của từng `note` đang được truyền vào.

Không bắt đầu truy vấn mạng hoặc ghi database trực tiếp trong thân `NoteRow` vì Compose có thể gọi lại hàm khi recomposition. Những tác dụng phụ có chủ đích, gắn với vòng đời composition, cần dùng API side-effect phù hợp và đặt đúng tầng; trường hợp chỉ render hàng thì không cần side effect.

---

## 8. Tạo @Preview để xem NoteRow khi chưa chạy app

Preview cho phép xem nhanh một Composable trong Android Studio mà không cần tự mở Activity. Cần truyền dữ liệu mẫu và callback phù hợp.

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.ui.tooling.preview.Preview

@Preview(
    name = "Ghi chú đã ghim",
    showBackground = true
)
@Composable
private fun PinnedNoteRowPreview() {
    MaterialTheme {
        Surface {
            NoteRow(
                note = NoteRowUi(
                    id = 42L,
                    title = "Ôn Jetpack Compose",
                    summary = "Composable có thể nhận dữ liệu từ màn hình cha.",
                    updatedLabel = "Đã sửa 14:30",
                    isPinned = true
                ),
                onNoteClick = {}
            )
        }
    }
}

@Preview(
    name = "Ghi chú chưa ghim và tiêu đề dài",
    showBackground = true
)
@Composable
private fun LongNoteRowPreview() {
    MaterialTheme {
        Surface {
            NoteRow(
                note = NoteRowUi(
                    id = 43L,
                    title = "Tổng hợp ghi chú rất dài về vòng đời " +
                        "Activity, ViewModel và thay đổi cấu hình",
                    summary = "Mô tả dài để thử việc giới hạn " +
                        "hai dòng trong bố cục Compose.",
                    updatedLabel = "Hôm qua",
                    isPinned = false
                ),
                onNoteClick = {}
            )
        }
    }
}
~~~

Trong Preview, `onNoteClick = {}` là callback không thực hiện điều hướng vì mục đích chỉ hiển thị UI. Preview không chứng minh luồng điều hướng hoặc lưu dữ liệu đã chạy đúng; chúng cần được kiểm tra bằng app/test.

Nên có ít nhất bốn trạng thái hiển thị để xem xét:

| Trạng thái | Dữ liệu mẫu | Cần nhìn trên Preview |
|---|---|---|
| Bình thường | Tiêu đề ngắn, summary ngắn | Khoảng cách, kiểu chữ rõ ràng |
| Đã ghim | `isPinned=true` | Nhãn `Đã ghim` xuất hiện |
| Tiêu đề/summary dài | Chuỗi dài hơn chiều rộng | Hiển thị tối đa 1/2 dòng, có ellipsis |
| Không có tiêu đề/nội dung | Chuỗi rỗng hoặc toàn dấu cách | Fallback không làm vỡ bố cục |

Cũng nên xem ở cỡ chữ lớn hoặc thiết bị có chiều ngang hẹp, ví dụ preview với `fontScale` khác nhau khi điều kiện IDE/Compose tooling hỗ trợ. Không giả định một độ rộng màn hình cố định.

---

## 9. Khả năng tiếp cận và thao tác người dùng

Một hàng ghi chú là một đơn vị tương tác. Khi thiết kế, cần cân nhắc:

- **Vùng chạm:** đặt `clickable` trên toàn Row và thêm padding hợp lý; tránh chỉ cho phép nhấn vào vài ký tự của tiêu đề.
- **Tên hành động:** `onClickLabel` diễn đạt hành động mở ghi chú. Với ghi chú không có tiêu đề, dùng nhãn dự phòng nhất quán.
- **Thứ tự đọc:** tiêu đề, summary, nhãn thời gian và trạng thái ghim phải có nghĩa khi trình đọc màn hình đọc tuần tự.
- **Tương phản:** dùng `MaterialTheme.colorScheme` để theo màu giao diện và hỗ trợ chế độ tối; cần kiểm tra tương phản thực tế của theme.
- **Text scaling:** tránh ép chiều cao cố định quá nhỏ hoặc một kích thước chữ cứng khiến nội dung bị cắt ở font scale lớn.
- **Không phân biệt trạng thái bằng màu đơn thuần:** nhãn `Đã ghim` là text rõ nghĩa, không chỉ một chấm màu.
- **Nội dung trùng lặp:** nếu sau này thêm icon trang trí, có thể dùng `contentDescription = null` để trình đọc màn hình không phải nghe mô tả không cần thiết.

Nếu cả Row có thể nhấn và còn một nút ghim riêng, phải cân nhắc vùng chạm và semantics của từng thao tác; tránh đặt các `clickable` lồng nhau mà không xác định rõ hành vi và khả năng tiếp cận.

### 9.1. Tương thích chiều ngang hẹp và văn bản dài

UI nên dùng `maxLines` và `overflow = TextOverflow.Ellipsis` một cách có chủ đích. Một tiêu đề rất dài sẽ bị rút gọn ở hàng; phần chi tiết phải cho xem đầy đủ. Đừng cắt nội dung ghi chú **trong tầng dữ liệu** chỉ để giúp hàng danh sách trông gọn hơn.

Khi localize sang ngôn ngữ khác, nhãn fallback và `onClickLabel` nên đến từ `stringResource(R.string...)` thay vì chuỗi hardcode. Bài học dùng chuỗi tiếng Việt trực tiếp để mã đơn giản, nhưng app phát hành qua Google Play cần tài nguyên chuỗi, hỗ trợ đa ngôn ngữ khi yêu cầu và kiểm tra TalkBack.

---

## 10. Viết Compose UI Test cho một hàng ghi chú

Có thể kiểm tra hành vi quan sát được bằng `createComposeRule()`, truyền dữ liệu mẫu vào `NoteRow` và xác nhận callback nhận đúng ID.

### 10.1. Test hiển thị dữ liệu

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NoteRowRenderingTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun noteRowDisplaysTitleAndSummary() {
        val note = NoteRowUi(
            id = 42L,
            title = "Ôn Jetpack Compose",
            summary = "Giao diện khai báo bằng Kotlin.",
            updatedLabel = "14:30",
            isPinned = false
        )

        composeRule.setContent {
            MaterialTheme {
                NoteRow(note = note, onNoteClick = {})
            }
        }

        composeRule.onNodeWithText(
            "Ôn Jetpack Compose",
            useUnmergedTree = true
        ).assertExists()

        composeRule.onNodeWithText(
            "Giao diện khai báo bằng Kotlin.",
            useUnmergedTree = true
        ).assertExists()
    }
}
~~~

`useUnmergedTree = true` tìm vào các node con ngay cả khi semantics của `clickable` gộp thông tin các Text thành node tương tác của hàng. Đây là cách kiểm tra một phần **render output**, không khẳng định layout đúng ở mọi kích thước màn hình.

### 10.2. Test callback trả đúng ID

Thêm một test dùng `Modifier.testTag` để định vị hàng:

~~~kotlin
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals

@Test
fun clickingNoteRowCallsParentWithNoteId() {
    var clickedId: Long? = null

    composeRule.setContent {
        MaterialTheme {
            NoteRow(
                note = NoteRowUi(
                    id = 42L,
                    title = "Ôn Kotlin",
                    summary = "Ghi chú mẫu",
                    updatedLabel = "Hôm nay",
                    isPinned = true
                ),
                onNoteClick = { id -> clickedId = id },
                modifier = Modifier.testTag("note-row-42")
            )
        }
    }

    composeRule.onNodeWithTag("note-row-42").performClick()
    composeRule.runOnIdle {
        assertEquals(42L, clickedId)
    }
}
~~~

Mã test thứ hai được đặt **trong cùng lớp `NoteRowRenderingTest`** để dùng `composeRule` đã khai báo, hoặc cần tạo Rule tương ứng nếu đặt ở lớp khác. `assertEquals(42L, clickedId)` của JUnit cho kết quả kiểm chứng ổn định, không phụ thuộc JVM assertions có được bật hay không.

**Những gì chưa kiểm chứng:** test này chưa kiểm tra Navigation Compose mở đúng màn hình, dữ liệu Room, giao diện TalkBack hoặc tính tương phản. Các mốc đó là bài kiểm thử ở cấp màn hình/tích hợp sau khi component được gắn vào ứng dụng.

---

## 11. Lỗi phổ biến khi viết hàm @Composable nhận dữ liệu

| Dấu hiệu | Nguyên nhân hay gặp | Cách sửa |
|---|---|---|
| Mọi hàng hiển thị cùng một ghi chú | Hardcode chuỗi trong `NoteRow` thay vì dùng `note.title`/`note.summary` | Render từ tham số `note` |
| Bấm hàng 43 nhưng mở ghi chú 42 | Callback đóng trên ID cố định hoặc biến dùng chung | Gọi `onNoteClick(note.id)` của item hiện tại |
| Không đổi UI sau khi cập nhật trạng thái ghim | Sao chép `note.isPinned` vào `remember` cục bộ | Render trực tiếp `note.isPinned` từ state do cha cung cấp |
| Hàng cao bất thường | Không giới hạn số dòng summary hoặc text dài không được ràng buộc | Dùng `maxLines`/`TextOverflow.Ellipsis` và layout phù hợp |
| Hàng không nhận được modifier từ caller | Hàm không có `modifier: Modifier = Modifier`, hoặc không áp dụng vào root | Thêm tham số Modifier, dùng nó ở Row |
| Nhấn tiêu đề được nhưng khoảng trống không nhấn được | `clickable` chỉ nằm trên Text | Đặt `clickable` lên Row toàn hàng |
| Thứ tự danh sách bị thay đổi và state sai item | Không dùng key ổn định trong LazyColumn | Cấp `key = { note.id }` duy nhất, ổn định |
| Danh sách giật/treo khi cuộn | Thực hiện query DB, format phức tạp hoặc xử lý nặng trực tiếp trong body Composable | Chuẩn bị UI model trước; dùng repository/ViewModel; đo trước khi tối ưu |
| Preview không hiển thị | Hàm Preview thiếu dữ liệu hoặc phụ thuộc ViewModel/DI cần runtime | Preview hàm stateless với dữ liệu mẫu |
| Test không tìm thấy Text con | Semantics bị gộp bởi Row clickable | Kiểm tra `useUnmergedTree` hoặc test theo semantics mong muốn |

### 11.1. Một lỗi khó thấy: tác dụng phụ trong thân Composable

Tránh:

~~~kotlin
@Composable
fun BadNoteRow(note: NoteRowUi, repository: NoteRepository) {
    // Sai: có thể chạy lại khi recomposition.
    repository.recordViewed(note.id)
    Text(note.title)
}
~~~

Hàm Composable có thể được thực thi nhiều lần, bị bỏ qua, hoặc bị hủy trong quá trình recomposition. Ghi log analytics, gọi API hoặc ghi dữ liệu trực tiếp như trên có nguy cơ lặp thao tác không mong muốn.

Nếu cần ghi nhận “người dùng mở ghi chú”, đặt xử lý vào callback nhấn ở tầng phù hợp. Nếu có side effect gắn với việc hiển thị, xem xét API như `LaunchedEffect`/`DisposableEffect` và khóa theo vòng đời/danh tính, nhưng đó là nội dung tiếp theo; một `NoteRow` render thuần túy không cần chúng.

### 11.2. Tối ưu hóa khi có nhiều hàng

Với danh sách lớn, hãy bắt đầu bằng thiết kế rõ ràng: UI model dữ liệu bất biến, item key ổn định, không thực hiện việc nặng trong Composable. Compose có cơ chế tối ưu recomposition, nhưng **không nên tự ý đánh dấu `@Stable` hoặc `@Immutable` chỉ để ép hiệu năng** khi không bảo đảm hợp đồng tính ổn định của dữ liệu.

Nếu thấy giật, cần đo bằng công cụ hiệu năng và quan sát nguyên nhân cụ thể (truy vấn quá nhiều, tính toán nặng, tạo object vô ích, hình ảnh lớn, bố cục phức tạp) trước khi sửa. Bài học này tập trung vào **hợp đồng dữ liệu của một hàng**, không yêu cầu tinh chỉnh hiệu năng toàn màn hình.

---

## 12. Bài thực hành: một hàm cho hai hàng ghi chú

### 12.1. Đề bài

Bạn đang xây dựng màn hình Sổ tay trong ứng dụng học ngoại tuyến. Hãy hoàn thiện hàm `NoteRow` nhận dữ liệu và báo sự kiện ra bên ngoài.

Sử dụng hai bản ghi:

| Trường | Hàng A | Hàng B |
|---|---|---|
| `id` | `101L` | `102L` |
| `title` | `Học Compose` | `Ôn Room` |
| `summary` | `Row, Column và Modifier` | `Lưu dữ liệu offline bằng DAO` |
| `updatedLabel` | `Hôm nay` | `Hôm qua` |
| `isPinned` | `true` | `false` |

Yêu cầu:

1. Định nghĩa `data class NoteRowUi` với năm thuộc tính như bảng.
2. Viết `@Composable fun NoteRow(note: NoteRowUi, onNoteClick: (Long) -> Unit, modifier: Modifier = Modifier)`.
3. Hiển thị title, summary, updatedLabel, và chỉ hiện **Đã ghim** khi `isPinned=true`.
4. Khi nhấn vào hàng A, callback nhận `101L`; khi nhấn hàng B, callback nhận `102L`.
5. Hiển thị hai hàng bằng `LazyColumn` với `key` ổn định theo `id`.
6. Dùng `@Preview` cho ít nhất một hàng và chuẩn bị tình huống tiêu đề rất dài.

**Tự suy luận trước khi xem đáp án:** Nếu người học ghim thêm hàng B và dữ liệu mới truyền vào có `isPinned=true`, dòng nào của `NoteRow` cần sửa? Đáp án đúng là **không cần sửa thân hàm**, vì nó đã render theo giá trị mới.

### 12.2. Một lời giải tham khảo ngắn

Giả sử `NoteRowUi` và `NoteRow` đã được cài đặt theo phần 2–3:

~~~kotlin
@Composable
fun PracticeNotes(
    onOpen: (Long) -> Unit
) {
    val notes = listOf(
        NoteRowUi(
            id = 101L,
            title = "Học Compose",
            summary = "Row, Column và Modifier",
            updatedLabel = "Hôm nay",
            isPinned = true
        ),
        NoteRowUi(
            id = 102L,
            title = "Ôn Room",
            summary = "Lưu dữ liệu offline bằng DAO",
            updatedLabel = "Hôm qua",
            isPinned = false
        )
    )

    LazyColumn {
        items(
            items = notes,
            key = { it.id }
        ) { note ->
            NoteRow(
                note = note,
                onNoteClick = onOpen
            )
        }
    }
}
~~~

Từ các mẫu trên, nên nhìn thấy nhãn `Đã ghim` chỉ ở hàng A. Nhấn mỗi hàng làm callback nhận đúng mã `id`, không bắt `NoteRow` tự điều hướng. Các import tương ứng cho `LazyColumn`/`items` và các thành phần Material 3 đã được trình bày trong những ví dụ trước.

### 12.3. Câu hỏi mở rộng

1. Nếu `title` là `"   "`, hàm đang hiển thị gì? Vì sao?
2. Vì sao trong `LazyColumn` nên dùng `id` thay vì vị trí danh sách khi người dùng có thể ghim một ghi chú lên đầu?
3. Tại sao không tạo `ViewModel` mới bên trong `NoteRow` cho mỗi hàng?
4. Nếu cần nút **Bỏ ghim**, callback mới nên có dạng nào?
5. Khi màn hình cha nhận `StateFlow<List<NoteRowUi>>` từ ViewModel, ở đâu nên gọi `collectAsStateWithLifecycle()`?
6. Nếu muốn xem văn bản dài đầy đủ, nên sửa TextField của hàng hay mở màn hình chi tiết? Vì sao?
7. Vì sao preview hiển thị đúng không đủ để chứng minh nhấn hàng sẽ mở đúng ghi chú?

**Gợi ý tự đối chiếu:** (1) `Ghi chú chưa đặt tên`; (2) ID giữ danh tính ổn định qua thay đổi thứ tự; (3) hàng nên là UI thuần theo dữ liệu, tránh tạo nhiều owner/state không cần thiết; (4) `onTogglePinned: (Long) -> Unit`; (5) tại route/màn hình sở hữu state; (6) mở chi tiết, vì hàng là bản tóm tắt; (7) Preview không chạy toàn bộ điều hướng, cần UI/integration test.

---

## 13. Checklist hoàn thành

- [ ] Hàm có `@Composable` và nhận **một** đối tượng `NoteRowUi`.
- [ ] Hàm nhận `modifier: Modifier = Modifier` và áp dụng vào root.
- [ ] `title`, `summary`, `updatedLabel` và `isPinned` được đọc từ **tham số**, không hardcode trong UI.
- [ ] Hàng có bố cục Row/Column, khoảng cách đủ rõ và văn bản dài không phá layout.
- [ ] Callback `onNoteClick(note.id)` gửi đúng ID; hàng không giữ `NavController`/DAO.
- [ ] Hai bản ghi khác nhau hiển thị hai nội dung khác nhau bằng cùng một hàm.
- [ ] Danh sách dùng `LazyColumn` và `key` ổn định nếu dữ liệu có thể đổi thứ tự.
- [ ] Có Preview cho hàng bình thường, đã ghim và tiêu đề dài.
- [ ] Có ít nhất một test hiển thị và một test callback.
- [ ] Đã phân biệt UI model, state trong ViewModel và dữ liệu bền vững trong Room.

**Kết quả cần nhớ:** một Composable hữu ích là **một hàm có đầu vào rõ ràng và hành vi rõ ràng**. `NoteRow(note, onNoteClick, modifier)` nhận dữ liệu của một hàng ghi chú, vẽ UI tương ứng và trả sự kiện nhấn về caller. Nhờ vậy cùng một thành phần có thể xuất hiện trong danh sách sổ tay, kết quả tìm kiếm hoặc màn hình ghi chú đã ghim mà không sao chép logic giao diện.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Thinking in Compose](https://developer.android.com/develop/ui/compose/mental-model)
- [Android Developers — Compose layout basics](https://developer.android.com/develop/ui/compose/layouts/basics)
- [Android Developers — Modifiers in Compose](https://developer.android.com/develop/ui/compose/modifiers)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Lists and grids](https://developer.android.com/develop/ui/compose/lists)
- [Android Developers — Compose previews](https://developer.android.com/develop/ui/compose/tooling/previews)
- [Android Developers — Semantics in Compose](https://developer.android.com/develop/ui/compose/accessibility/semantics)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Stability in Compose](https://developer.android.com/develop/ui/compose/performance/stability)
- [Android Developers — Collect lifecycle-aware flows in Compose](https://developer.android.com/develop/ui/compose/state#use-other-types-of-state-in-jetpack-compose)
