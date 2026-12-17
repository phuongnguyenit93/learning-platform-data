# Biến đổi danh sách ghi chú bằng collection và lambda

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `List`, `MutableList`, lambda và các hàm mở rộng collection trong Kotlin.
2. Dùng `filter`, `map`, `mapNotNull`, `flatMap`, `sortedWith`, `groupBy` và các hàm liên quan để biến đổi danh sách ghi chú.
3. Ghép các phép biến đổi thành một hàm dễ kiểm thử: ẩn ghi chú đã lưu trữ, tìm kiếm theo từ khóa, ưu tiên ghi chú được ghim, sắp xếp theo thời gian và chuyển thành dữ liệu cho màn hình.
4. Tránh sửa trực tiếp collection đầu vào, xử lý chuỗi rỗng và nhận diện thời điểm nên chuyển thao tác lọc/sắp xếp xuống cơ sở dữ liệu Room.
5. Áp dụng logic collection trong luồng dữ liệu `Room → Repository/ViewModel → Jetpack Compose` của ứng dụng Android.

## 1. Bối cảnh: từ dữ liệu ghi chú đến danh sách hiển thị

Giả sử bạn đang xây dựng ứng dụng ghi chú trên Android bằng **Kotlin và Jetpack Compose**. Dữ liệu được lưu cục bộ bằng **Room** để người dùng vẫn đọc được khi mất mạng; một tác vụ **WorkManager** có thể đồng bộ dữ liệu khi kết nối trở lại. Trên màn hình danh sách, người dùng muốn:

- Không thấy ghi chú đã đưa vào kho lưu trữ.
- Tìm ghi chú theo tiêu đề hoặc nội dung.
- Thấy ghi chú **được ghim** ở trên cùng.
- Trong từng nhóm ghim/chưa ghim, ghi chú **cập nhật gần nhất** nằm trên.
- Thấy tiêu đề thay thế khi bản ghi chưa có tiêu đề.

Đây là bài toán **biến đổi một tập dữ liệu** thành tập dữ liệu khác. Kotlin cung cấp các phép toán collection và lambda để diễn đạt từng bước theo cách ngắn gọn, dễ kết hợp.

### Bộ dữ liệu dùng xuyên suốt bài

```kotlin
data class Note(
    val id: Long,
    val title: String,
    val body: String,
    val tags: List<String>,
    val pinned: Boolean,
    val archived: Boolean,
    val updatedAtMillis: Long
)

fun sampleNotes(): List<Note> = listOf(
    Note(
        1L, "Kotlin collection", "Học map và filter",
        listOf("kotlin", "study"), true, false, 1_700_000_006_000L
    ),
    Note(
        2L, "Room và SQLite", "Lưu ghi chú offline",
        listOf("room", "offline"), false, false, 1_700_000_005_000L
    ),
    Note(
        3L, "Compose state", "State hoisting",
        listOf("compose", "ui"), true, false, 1_700_000_004_000L
    ),
    Note(
        4L, "WorkManager", "Đồng bộ khi có mạng",
        listOf("offline", "sync"), false, true, 1_700_000_007_000L
    ),
    Note(
        5L, "Lambda Kotlin", "Thực hành lambda",
        listOf("kotlin", "study"), false, false, 1_700_000_006_500L
    ),
    Note(
        6L, "  ", "Nháp chưa đặt tên",
        emptyList(), false, false, 1_700_000_003_000L
    )
)
```

Trong dữ liệu mẫu:

- **ID 1 và 3** là ghi chú được ghim.
- **ID 4** đã được lưu trữ (`archived = true`).
- **ID 6** có tiêu đề chỉ chứa khoảng trắng.
- `updatedAtMillis` là số mili giây được dùng để **so sánh thứ tự cập nhật**; bài học không cần chuyển số này sang ngày tháng để tính toán.
- Giả định mỗi `id` là duy nhất và danh sách `tags` của từng ghi chú không chứa phần tử lặp.

Có thể chạy các ví dụ collection sau bằng chương trình Kotlin thông thường. Khi đưa vào ứng dụng Android, `Note` thường là mô hình dữ liệu ở tầng domain hoặc UI, có thể được chuyển đổi từ entity của Room.

## 2. Nền tảng: collection và lambda

### 2.1. `List` và `MutableList`

```kotlin
val notes: List<Note> = sampleNotes()

val firstThree = notes.take(3)   // List<Note> mới, gồm ba phần tử đầu
val mutable = notes.toMutableList()
mutable.removeAt(0)              // Chỉ thay đổi danh sách mutable này
```

`List<T>` trong Kotlin cung cấp **giao diện chỉ đọc**: mã dùng biến đó không thể gọi `add` hay `remove` trên danh sách. `MutableList<T>` cho phép thay đổi các phần tử/độ dài danh sách.

**Lưu ý:** `List` không bảo đảm bất biến sâu trong mọi trường hợp. Đối tượng phía sau vẫn có thể là một danh sách mutable được chia sẻ; và thuộc tính bên trong phần tử cũng có thể là mutable nếu kiểu dữ liệu cho phép. Trong ví dụ này, `Note` dùng `val` để hạn chế thay đổi trực tiếp và các thao tác biến đổi tạo ra collection mới.

### 2.2. Lambda là một hàm có thể truyền làm giá trị

Lambda có dạng `{ thamSo -> biểuThuc }`. Ví dụ:

```kotlin
val isActive: (Note) -> Boolean = { note ->
    !note.archived
}

val notes = sampleNotes()
val activeNotes = notes.filter(isActive) // ID: 1, 2, 3, 5, 6

// Dùng "it" khi lambda chỉ có một tham số:
val pinnedNotes = activeNotes.filter { it.pinned } // ID: 1, 3
```

Kiểu `(Note) -> Boolean` nghĩa là một hàm **nhận một Note và trả về Boolean**. Hàm `filter` gọi lambda cho từng phần tử và chỉ giữ phần tử có kết quả `true`. Lambda có thể tham chiếu biến bên ngoài (ví dụ từ khóa tìm kiếm), gọi là **capture**.

### 2.3. Chọn phép toán theo mục đích

| Hàm | Câu hỏi cần giải quyết | Kiểu kết quả tiêu biểu |
| --- | --- | --- |
| `filter` / `filterNot` | Giữ/bỏ phần tử theo điều kiện nào? | `List<Note>` |
| `map` | Mỗi phần tử được đổi thành giá trị gì? | `List<R>` |
| `mapNotNull` | Biến đổi và loại bỏ kết quả `null` ra sao? | `List<R>` |
| `flatMap` | Gộp các danh sách con thành một danh sách thế nào? | `List<R>` |
| `distinct` / `distinctBy` | Loại giá trị trùng dựa trên tiêu chí nào? | `List<T>` |
| `sortedWith` | Sắp xếp theo nhiều tiêu chí ra sao? | `List<T>` |
| `groupBy` | Gom phần tử theo khóa nào? | `Map<K, List<T>>` |
| `associateBy` | Tra cứu phần tử theo khóa bằng cách nào? | `Map<K, T>` |
| `any`, `all`, `none` | Kiểm tra điều kiện tổng hợp? | `Boolean` |
| `count` | Có bao nhiêu phần tử thỏa điều kiện? | `Int` |

## 3. Lọc ghi chú bằng `filter` và `filterNot`

Bước đầu tiên của màn hình là loại ghi chú đã lưu trữ:

```kotlin
val notes = sampleNotes()

val activeNotes = notes.filterNot { it.archived }
println(activeNotes.map { it.id }) // [1, 2, 3, 5, 6]

val pinnedNotes = activeNotes.filter { it.pinned }
println(pinnedNotes.map { it.id }) // [1, 3]

val offlineNotes = activeNotes.filter { "offline" in it.tags }
println(offlineNotes.map { it.id }) // [2]
```

`filterNot { condition }` giữ phần tử mà `condition` trả về `false`. Dùng `filter { !it.archived }` cho cùng kết quả.

### Tìm theo từ khóa, không phân biệt chữ hoa/thường

```kotlin
fun searchNotes(notes: List<Note>, query: String): List<Note> {
    val keyword = query.trim()

    if (keyword.isEmpty()) return notes

    return notes.filter { note ->
        note.title.contains(keyword, ignoreCase = true) ||
            note.body.contains(keyword, ignoreCase = true)
    }
}

val activeNotes = sampleNotes().filterNot { it.archived }

println(searchNotes(activeNotes, "  KoTlIn  ").map { it.id })
// [1, 5]

println(searchNotes(activeNotes, "  ").map { it.id })
// [1, 2, 3, 5, 6]
```

Tại sao cần `trim()`? Nếu người dùng nhập hai dấu cách, ý định thông thường là “không lọc”; nếu bỏ qua bước chuẩn hóa, `contains("  ")` có thể cho kết quả khó hiểu. `ignoreCase = true` hữu ích khi người dùng nhập `kotlin`, `KOTLIN` hoặc `KoTlIn`.

Tìm kiếm này chỉ là **so khớp chuỗi con** theo quy tắc của Kotlin. Nó chưa xử lý đầy đủ việc bỏ dấu tiếng Việt, từ đồng nghĩa hoặc tìm kiếm toàn văn. Các yêu cầu đó cần một chiến lược tìm kiếm phù hợp, ví dụ cơ chế truy vấn của cơ sở dữ liệu.

## 4. `map`, `mapNotNull` và `flatMap`

### 4.1. `map`: từ đối tượng sang thông tin cần hiển thị

```kotlin
val activeNotes = sampleNotes().filterNot { it.archived }

val titles: List<String> = activeNotes.map { it.title.trim() }
println(titles)
// [Kotlin collection, Room và SQLite, Compose state, Lambda Kotlin, ]

val ids: List<Long> = activeNotes.map(Note::id)
println(ids) // [1, 2, 3, 5, 6]
```

`map` giữ nguyên **số lượng phần tử**, nhưng có thể đổi kiểu dữ liệu. `Note::id` là tham chiếu thuộc tính, tương ứng với lambda `{ it.id }`.

### 4.2. `mapNotNull`: bỏ kết quả không hợp lệ

Không muốn hiển thị các tiêu đề rỗng trong danh sách gợi ý:

```kotlin
val activeNotes = sampleNotes().filterNot { it.archived }

val suggestedTitles = activeNotes.mapNotNull { note ->
    note.title.trim().takeIf { it.isNotEmpty() }
}

println(suggestedTitles)
// [Kotlin collection, Room và SQLite, Compose state, Lambda Kotlin]
```

`takeIf` trả về chính chuỗi nếu điều kiện đúng, ngược lại trả về `null`. `mapNotNull` chỉ đưa những kết quả khác `null` vào danh sách mới. Trong trường hợp này **ID 6 bị bỏ** khỏi danh sách gợi ý; bản ghi gốc vẫn còn trong dữ liệu.

Nếu danh sách hiển thị chính cần giữ ghi chú chưa có tiêu đề, hãy dùng **giá trị thay thế** thay vì `mapNotNull`:

```kotlin
val displayTitles = activeNotes.map { note ->
    note.title.trim().ifEmpty { "Chưa có tiêu đề" }
}
```

### 4.3. `flatMap`: trải phẳng các danh sách thẻ

Mỗi `Note` có một `List<String>` thẻ. Dùng `map { it.tags }` sẽ tạo `List<List<String>>`; còn `flatMap` nối chúng thành một danh sách thẻ duy nhất:

```kotlin
val activeNotes = sampleNotes().filterNot { it.archived }

val uniqueTags = activeNotes
    .flatMap { it.tags }
    .distinct()
    .sorted()

println(uniqueTags)
// [compose, kotlin, offline, room, study, ui]
```

`distinct()` giữ lần xuất hiện đầu tiên của mỗi giá trị trùng nhau; `sorted()` đưa các chuỗi vào thứ tự tăng dần theo cách so sánh mặc định. Với thẻ không phân biệt hoa/thường, nên chuẩn hóa về một dạng nhất quán **trước** khi loại trùng.

## 5. Sắp xếp ghi chú theo nhiều tiêu chí

Gọi `sortedByDescending { it.updatedAtMillis }` chỉ sắp xếp theo thời gian. Yêu cầu màn hình còn cần **ghim lên trên**, nên phải kết hợp các tiêu chí.

```kotlin
val activeNotes = sampleNotes().filterNot { it.archived }

val sortedNotes = activeNotes.sortedWith(
    compareByDescending<Note> { it.pinned }
        .thenByDescending { it.updatedAtMillis }
        .thenBy { it.title.lowercase() }
        .thenBy { it.id }
)

println(sortedNotes.map { it.id })
// [1, 3, 5, 2, 6]
```

Giải thích lần lượt:

1. `compareByDescending<Note> { it.pinned }` đặt `true` (đã ghim) trước `false`.
2. `thenByDescending { it.updatedAtMillis }` đặt bản ghi mới cập nhật trước **trong cùng nhóm ghim/chưa ghim**.
3. `thenBy { it.title.lowercase() }` dùng tiêu đề làm tiêu chí phụ khi thời gian trùng nhau.
4. `thenBy { it.id }` giúp quyết định thứ tự nếu các tiêu chí trước vẫn bằng nhau.

**Vì sao ID 4 không xuất hiện dù có mốc cập nhật lớn nhất?** Vì đã bị `filterNot { it.archived }` loại khỏi danh sách trước khi sắp xếp.

`sortedWith` trả về danh sách kết quả; nó không sắp xếp lại `notes` ban đầu. Nếu thật sự cần thay đổi một `MutableList` tại chỗ, Kotlin có `sortWith`, nhưng nên cân nhắc vì thay đổi tại chỗ dễ gây khó khăn cho việc theo dõi trạng thái UI.

## 6. Nhóm, tra cứu và tính thống kê

### 6.1. `groupBy`: gom theo trạng thái ghim

```kotlin
val activeNotes = sampleNotes().filterNot { it.archived }

val notesByPin: Map<Boolean, List<Note>> =
    activeNotes.groupBy { it.pinned }

println(notesByPin[true]?.map { it.id })  // [1, 3]
println(notesByPin[false]?.map { it.id }) // [2, 5, 6]
```

`groupBy` tạo bảng ánh xạ từ **khóa** đến **danh sách phần tử** thuộc khóa đó. Hàm không tự sắp xếp các phần tử trong nhóm; nếu muốn thứ tự mới nhất trước, hãy sắp xếp trước hoặc sắp xếp từng nhóm.

Có thể nhóm theo thẻ, nhưng mỗi ghi chú có **nhiều thẻ**. Khi đó cần trải phẳng các cặp `(thẻ, id)` trước khi nhóm:

```kotlin
val noteIdsByTag: Map<String, List<Long>> = activeNotes
    .flatMap { note ->
        note.tags.map { tag -> tag to note.id }
    }
    .groupBy(
        keySelector = { it.first },
        valueTransform = { it.second }
    )

println(noteIdsByTag["kotlin"]) // [1, 5]
println(noteIdsByTag["offline"]) // [2]
```

Bài này giả định `tags` của mỗi ghi chú đã không chứa giá trị trùng lặp. Nếu dữ liệu thực tế có thẻ trùng, cần chuẩn hóa hoặc `distinct()` trước khi nhóm để một ID không bị đếm lặp trong cùng thẻ.

### 6.2. `associateBy`: lập bảng tra cứu theo ID

```kotlin
val byId: Map<Long, Note> = activeNotes.associateBy { it.id }

println(byId[2L]?.title)  // Room và SQLite
println(byId[99L]?.title) // null
```

`associateBy` hữu ích khi cần tra cứu thường xuyên theo ID. **Nếu nhiều phần tử có cùng khóa, phần tử cuối sẽ ghi đè giá trị trước** trong map; vì vậy phải xác định tính duy nhất của khóa.

### 6.3. Hàm tổng hợp thay cho vòng lặp đếm thủ công

```kotlin
val activeCount = activeNotes.count()        // 5
val pinnedCount = activeNotes.count { it.pinned } // 2
val hasDraft = activeNotes.any { it.title.isBlank() } // true
val allHaveIds = activeNotes.all { it.id > 0L } // true
val noneArchived = activeNotes.none { it.archived } // true
```

`count`, `any`, `all` và `none` diễn đạt rõ mục đích của phép duyệt. Chú ý: `all` trả về `true` với collection rỗng theo quy tắc logic “không có phần tử nào vi phạm”. Nếu yêu cầu nghiệp vụ bắt buộc phải có ít nhất một ghi chú, kiểm tra `isNotEmpty()` riêng.

## 7. Ghép thành hàm biến đổi dành cho màn hình

Để không rải logic lọc và sắp xếp ở nhiều composable, hãy viết một hàm **thuần**: đầu vào chỉ gồm danh sách và từ khóa, đầu ra là danh sách để hiển thị. Hàm không sửa dữ liệu đầu vào, không truy cập cơ sở dữ liệu và không phụ thuộc đối tượng Android.

```kotlin
data class NoteRowUi(
    val id: Long,
    val title: String,
    val preview: String,
    val pinned: Boolean
)

fun visibleNoteRows(
    notes: List<Note>,
    query: String
): List<NoteRowUi> {
    val keyword = query.trim()

    return notes
        .asSequence()
        .filterNot { it.archived }
        .filter { note ->
            keyword.isEmpty() ||
                note.title.contains(keyword, ignoreCase = true) ||
                note.body.contains(keyword, ignoreCase = true)
        }
        .sortedWith(
            compareByDescending<Note> { it.pinned }
                .thenByDescending { it.updatedAtMillis }
                .thenBy { it.title.lowercase() }
                .thenBy { it.id }
        )
        .map { note ->
            NoteRowUi(
                id = note.id,
                title = note.title.trim().ifEmpty { "Chưa có tiêu đề" },
                preview = note.body.trim().take(60),
                pinned = note.pinned
            )
        }
        .toList()
}

fun main() {
    val notes = sampleNotes()

    println(visibleNoteRows(notes, "").map { it.id })
    // [1, 3, 5, 2, 6]

    println(visibleNoteRows(notes, "  kotlin  ").map { it.id })
    // [1, 5]

    println(visibleNoteRows(notes, "không có").map { it.id })
    // []

    println(visibleNoteRows(notes, "")[4].title)
    // Chưa có tiêu đề
}
```

**Đọc đường đi của dữ liệu:**

```mermaid
flowchart LR
    A["List<Note>"] --> B["filterNot: bỏ archived"]
    B --> C["filter: từ khóa"]
    C --> D["sortedWith: ghim, cập nhật, tiêu đề, ID"]
    D --> E["map: Note → NoteRowUi"]
    E --> F["List<NoteRowUi> cho UI"]
```

Nhờ xử lý nhất quán, ghi chú ID 4 bị ẩn; hai ghi chú được ghim (ID 1, 3) ở đầu; ID 6 có tiêu đề thay thế. Logic có thể kiểm tra trực tiếp bằng Kotlin, không cần khởi tạo Activity hoặc chạy giao diện Compose.

### Vì sao dùng `asSequence()`?

Với một chuỗi thao tác trên `List`, mỗi phép biến đổi như `filter` hoặc `map` thông thường tạo collection trung gian. `asSequence()` cho phép kết hợp nhiều phép biến đổi theo cách lười (lazy), và `toList()` mới thu kết quả về danh sách.

Tuy nhiên, **`sortedWith` phải thu thập dữ liệu để sắp xếp**, nên chuỗi không còn xử lý hoàn toàn từng phần tử theo luồng sau bước này. Với danh sách nhỏ, việc dùng `List` và các phép toán thông thường thường dễ đọc và đủ nhanh. Hãy đo hiệu năng trước khi chọn `Sequence` chỉ vì nghĩ rằng nó luôn nhanh hơn.

## 8. Tạo bản dữ liệu mới thay vì sửa trực tiếp

Khi người dùng ghim ID 2, một cách biến đổi collection là tạo danh sách mới chứa một bản sao của ghi chú đã đổi:

```kotlin
val original = sampleNotes()

val locallyUpdated = original.map { note ->
    if (note.id == 2L) note.copy(pinned = true) else note
}

println(original.first { it.id == 2L }.pinned)      // false
println(locallyUpdated.first { it.id == 2L }.pinned) // true
```

`copy` của `data class` tạo đối tượng mới với một số thuộc tính thay đổi. Nó **không tự động ghi thay đổi xuống Room**. Trong ứng dụng thực, thao tác ghim thường đi qua ViewModel → Repository → DAO để ghi vào cơ sở dữ liệu, rồi luồng dữ liệu phát lại danh sách cập nhật cho UI.

Vì `copy` là **sao chép nông**, danh sách `tags` có thể dùng chung tham chiếu với bản gốc. Nếu phần tử con chứa cấu trúc mutable, cần có chính sách sao chép phù hợp để tránh thay đổi ngoài ý muốn.

## 9. Đưa phép biến đổi vào ViewModel và Compose

Một cách tổ chức phù hợp cho ứng dụng học Android là:

```text
Room DAO: Flow<List<NoteEntity>>
         |
         v
Repository: chuyển entity thành Note
         |
         v
ViewModel: kết hợp danh sách ghi chú + từ khóa tìm kiếm
         |
         v
visibleNoteRows(notes, query): List<NoteRowUi>
         |
         v
Compose: LazyColumn hiển thị theo ID
```

### Kết hợp hai luồng dữ liệu

Ví dụ sau giả định Repository đã cung cấp `Flow<List<Note>>` và ViewModel quản lý luồng từ khóa:

```kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

fun observeVisibleRows(
    notesFlow: Flow<List<Note>>,
    queryFlow: Flow<String>
): Flow<List<NoteRowUi>> =
    combine(notesFlow, queryFlow) { notes, query ->
        visibleNoteRows(notes, query)
    }
```

Mỗi khi danh sách ghi chú hoặc từ khóa thay đổi, `combine` sẽ tính lại dữ liệu hiển thị từ **giá trị mới nhất** của cả hai luồng (sau khi mỗi luồng đã phát ít nhất một giá trị). ViewModel thường chuyển luồng kết quả thành `StateFlow` bằng `stateIn` với `viewModelScope` và chính sách chia sẻ phù hợp. Compose có thể thu trạng thái này theo vòng đời màn hình.

Một composable nhận **dữ liệu đã biến đổi** chỉ cần tập trung vẽ danh sách:

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NotesList(rows: List<NoteRowUi>) {
    LazyColumn {
        items(rows, key = { it.id }) { row ->
            val prefix = if (row.pinned) "📌 " else ""
            Text(text = prefix + row.title)
        }
    }
}
```

Tham số `key = { it.id }` giúp Compose nhận diện phần tử khi thứ tự thay đổi. Giá trị ID cần ổn định và duy nhất trong danh sách. UI có thể hiển thị thêm `preview`, thẻ hay thời gian tùy yêu cầu, nhưng không cần lặp lại toàn bộ quy tắc lọc/sắp xếp.

**Ranh giới trách nhiệm:** Room lưu và phát dữ liệu; ViewModel quản lý trạng thái màn hình và phối hợp dữ liệu; hàm collection tạo mô hình hiển thị; Compose vẽ giao diện. WorkManager là nơi thích hợp cho công việc đồng bộ bền vững khi đáp ứng điều kiện, không phải nơi lưu trực tiếp kết quả lọc chỉ để dựng một màn hình.

## 10. Hiệu năng, tính nhất quán và lỗi thường gặp

| Tình huống | Hướng xử lý |
| --- | --- |
| Danh sách vài chục ghi chú | Hàm collection rõ ràng thường là lựa chọn đơn giản, dễ kiểm thử. |
| Hàng chục nghìn ghi chú | Cân nhắc lọc, sắp xếp, phân trang và tạo chỉ mục qua truy vấn Room/SQLite; tránh tải toàn bộ chỉ để tìm một vài bản ghi. |
| Muốn ghim lên đầu nhưng đang `sortedByDescending { updatedAtMillis }` | Dùng comparator ghép `pinned` trước `updatedAtMillis`. |
| Tìm từ khóa có dấu cách hai đầu | Chuẩn hóa `query.trim()` một lần trước khi lọc. |
| Tiêu đề chỉ chứa khoảng trắng | Dùng `isBlank()` hoặc `trim().ifEmpty { ... }`. |
| Màn hình không cập nhật sau khi sửa collection | Xem lại nguồn trạng thái và cách phát giá trị mới; hạn chế sửa dữ liệu tại chỗ mà không thông báo cho luồng trạng thái. |
| Ghi chú trùng ID gây mất phần tử trong `associateBy` | Xác minh khóa duy nhất; `associateBy` sẽ giữ giá trị sau cùng cho mỗi khóa. |
| Lọc trong Compose mỗi lần vẽ làm chậm giao diện | Tính dữ liệu hiển thị từ trạng thái tại ViewModel/luồng dữ liệu; đo đạc trước khi tối ưu. |

Các thao tác collection trong bộ nhớ **không tự tạo phân trang, không tự ghi Room và không có cơ chế đồng bộ mạng**. Nếu cần xử lý dữ liệu lớn, SQLite có thể thực hiện `WHERE`, `ORDER BY` và `LIMIT` hiệu quả khi có chỉ mục phù hợp. Nếu việc tìm kiếm cần hỗ trợ văn bản phức tạp, có thể xem xét các cơ chế tìm kiếm chuyên dụng của SQLite thay vì gọi `contains` trên mọi ghi chú.

## 11. Bài thực hành tự làm

Dựa trên đúng `Note` và `sampleNotes()` ở mục 1, thực hiện các yêu cầu sau. Hãy viết code trước, chỉ mở phần gợi ý sau khi đã tự thử.

**Yêu cầu A — lọc và sắp xếp:** Viết hàm `fun activeNotesSorted(notes: List<Note>): List<Note>`. Hàm loại ghi chú `archived`, đưa `pinned` lên trước, sau đó sắp xếp theo `updatedAtMillis` giảm dần. In danh sách ID.

**Yêu cầu B — tìm kiếm:** Dùng hàm ở A làm dữ liệu đầu vào, tìm tất cả ghi chú có từ khóa `" KOTLIN "` trong tiêu đề hoặc nội dung, không phân biệt chữ hoa/thường, và in danh sách ID.

**Yêu cầu C — thẻ và thống kê:** Từ danh sách ghi chú đang hoạt động, tạo danh sách thẻ duy nhất theo thứ tự chữ cái; đếm số ghi chú ghim; xác định có ghi chú nào có tiêu đề trống hay không.

**Yêu cầu D — mô hình hiển thị:** Biến danh sách thành các đối tượng `NoteRowUi`. Bản ghi có tiêu đề rỗng sau khi `trim()` phải hiện `"Chưa có tiêu đề"`. Giải thích vì sao thay đổi giá trị này chỉ phục vụ UI, chưa làm thay đổi dữ liệu trong Room.

### Đối chiếu đáp án

**A — lọc, sắp xếp:**

```kotlin
fun activeNotesSorted(notes: List<Note>): List<Note> =
    notes.filterNot { it.archived }
        .sortedWith(
            compareByDescending<Note> { it.pinned }
                .thenByDescending { it.updatedAtMillis }
                .thenBy { it.id }
        )

println(activeNotesSorted(sampleNotes()).map { it.id })
// [1, 3, 5, 2, 6]
```

**B — tìm kiếm:**

```kotlin
val keyword = " KOTLIN ".trim()
val matched = activeNotesSorted(sampleNotes()).filter {
    it.title.contains(keyword, ignoreCase = true) ||
        it.body.contains(keyword, ignoreCase = true)
}
println(matched.map { it.id }) // [1, 5]
```

**C — thẻ và thống kê:**

```kotlin
val active = sampleNotes().filterNot { it.archived }

val tags = active.flatMap { it.tags }.distinct().sorted()
val pinnedCount = active.count { it.pinned }
val hasBlankTitle = active.any { it.title.isBlank() }

println(tags)          // [compose, kotlin, offline, room, study, ui]
println(pinnedCount)   // 2
println(hasBlankTitle) // true
```

**D — mô hình hiển thị:** Dùng `visibleNoteRows(sampleNotes(), "")` từ mục 7. Danh sách ID là `[1, 3, 5, 2, 6]`, và tiêu đề ID 6 là `"Chưa có tiêu đề"`. Hàm chỉ tạo `NoteRowUi` mới; muốn lưu tiêu đề thay thế vào dữ liệu bền vững phải thực hiện thao tác cập nhật qua Repository/DAO theo quy tắc nghiệp vụ.

## 12. Ghi nhớ

- **Lambda** diễn đạt quy tắc cho từng phần tử; **collection functions** áp dụng quy tắc đó cho danh sách.
- **`filter`** chọn phần tử; **`map`** đổi biểu diễn; **`mapNotNull`** bỏ kết quả null; **`flatMap`** trải phẳng; **`sortedWith`** sắp xếp theo comparator; **`groupBy`** gom theo khóa.
- Nên biểu diễn quy tắc nghiệp vụ rõ ràng qua một chuỗi **lọc → tìm kiếm → sắp xếp → ánh xạ** và biết thứ tự các bước ảnh hưởng đến kết quả.
- Dùng **dữ liệu đầu vào chỉ đọc**, thay đổi bằng danh sách hoặc bản sao mới khi phù hợp; phân biệt biến đổi trong bộ nhớ với thao tác ghi Room.
- Với ứng dụng Android sử dụng **Kotlin, ViewModel, Room, Jetpack Compose và WorkManager**, đặt logic biến đổi ở lớp dễ kiểm thử, đồng thời giữ giao diện tập trung vào hiển thị và tương tác.
