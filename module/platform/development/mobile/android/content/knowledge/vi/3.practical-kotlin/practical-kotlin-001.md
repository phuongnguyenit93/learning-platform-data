# Mô hình hóa ghi chú bằng data class và thuộc tính bất biến

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, dữ liệu không chỉ được lưu trong cơ sở dữ liệu: chúng còn đi qua **Repository**, **ViewModel**, các luồng `Flow/StateFlow` và giao diện. Một mô hình dữ liệu khó thay đổi ngoài ý muốn giúp các tầng này trao đổi thông tin rõ ràng hơn, nhất là khi người dùng chỉnh sửa ghi chú trong lúc thiết bị mất mạng và ứng dụng đồng bộ sau đó bằng **WorkManager**.

Bài học thuộc chương **Kotlin thực hành**. Ta sẽ xây dựng mô hình **ghi chú học tập** bằng `data class` và `val`, cập nhật bằng `copy()`, kiểm tra tính bằng nhau, hiểu giới hạn của tính bất biến với collection, rồi đưa mô hình vào luồng trạng thái màn hình. Ví dụ dùng ghi chú gắn với bài học; phần lưu bằng **Room** và đồng bộ được giới thiệu ở mức liên hệ kiến trúc, không giả định một cơ sở dữ liệu hay API máy chủ đã có sẵn.

## 1. Yêu cầu của mô hình ghi chú

Giả sử học viên có thể ghi lại những điều quan trọng khi học Kotlin/Android. Mỗi ghi chú cần:

| Thuộc tính | Kiểu Kotlin | Ý nghĩa |
| --- | --- | --- |
| `id` | `String` | Mã định danh ổn định của ghi chú, dùng để tìm và cập nhật đúng bản ghi. |
| `lessonId` | `String` | Mã bài học mà ghi chú thuộc về. |
| `title` | `String` | Tiêu đề ghi chú; có thể tạm rỗng trong lúc nhập. |
| `content` | `String` | Nội dung người học viết. |
| `updatedAtMillis` | `Long` | Thời điểm lưu/cập nhật gần nhất theo mili giây tính từ Unix epoch. |
| `tags` | `Set<String>` | Nhãn chủ đề, tránh trùng lặp trong một ghi chú. |

Một **ghi chú** là một nhóm giá trị có liên quan. Thay vì truyền rời rạc sáu tham số qua nhiều hàm, ta gom chúng trong một kiểu có tên, tự mô tả và dễ kiểm tra.

`id` là **định danh nghiệp vụ**, còn cả đối tượng chứa một **ảnh chụp trạng thái dữ liệu** ở một thời điểm. Khi người dùng đổi tiêu đề, chúng ta vẫn giữ nguyên `id` và tạo một giá trị ghi chú mới với tiêu đề đã sửa.

## 2. Khai báo data class với các thuộc tính val

~~~kotlin
data class StudyNote(
    val id: String,
    val lessonId: String,
    val title: String,
    val content: String,
    val updatedAtMillis: Long,
    val tags: Set<String> = emptySet()
) {
    val preview: String
        get() = content.take(80)
}
~~~

**Những điểm cần hiểu trong khai báo:**

- Từ khóa `data class` cho biết lớp chủ yếu biểu diễn dữ liệu. Kotlin tự sinh `equals()`, `hashCode()`, `toString()`, `componentN()` và `copy()` dựa trên những thuộc tính `val`/`var` của **primary constructor**.
- `val` chỉ cho phép **gán một lần** cho thuộc tính của một đối tượng. Sau khi tạo, không thể thực hiện `note.title = "Tiêu đề khác"`. Với `String` và `Long`, giá trị bên trong bản thân cũng không thể sửa trực tiếp.
- `tags = emptySet()` cung cấp giá trị mặc định để tạo ghi chú chưa gắn nhãn. `Set` không chứa phần tử trùng và giao diện `Set` trong Kotlin không có thao tác thêm/xóa phần tử.
- `preview` là thuộc tính được tính từ `content` mỗi lần truy cập, không phải trường lưu riêng. Vì nằm **ngoài primary constructor**, nó không tham gia vào `equals()`, `hashCode()`, `copy()` hay `componentN()`. Khi nội dung khác đi, `preview` của đối tượng mới cũng khác theo.

Tạo một ghi chú bằng **named arguments** để dễ đọc khi kiểu dữ liệu có nhiều tham số cùng là `String`:

~~~kotlin
val original = StudyNote(
    id = "note-001",
    lessonId = "lesson-kotlin-01",
    title = "Kotlin data class",
    content = "data class phù hợp để mô tả các giá trị dữ liệu.",
    updatedAtMillis = 1_700_000_000_000L,
    tags = setOf("Kotlin", "Android")
)

println(original.title)   // Kotlin data class
println(original.preview) // Nội dung tối đa 80 ký tự
~~~

Ký tự `L` sau số biểu diễn literal kiểu `Long`. Dùng tên `updatedAtMillis` thay vì `updatedAt` giúp người đọc không nhầm số này với giây Unix, chuỗi ngày tháng hay giờ địa phương. Trong sản phẩm thực, thời điểm phải được lấy từ nguồn thời gian phù hợp; con số trên là **dữ liệu cố định để minh họa**, thuận tiện cho ví dụ và kiểm thử.

### val khác var như thế nào?

~~~kotlin
data class MutableNote(
    var title: String
)

val mutable = MutableNote("Bản đầu")
mutable.title = "Bản sau" // Hợp lệ vì thuộc tính là var

val fixed = StudyNote(
    id = "n2",
    lessonId = "lesson-01",
    title = "Bản đầu",
    content = "",
    updatedAtMillis = 0L
)
// fixed.title = "Bản sau" // Lỗi biên dịch: title là val
~~~

`val` đối với thuộc tính có nghĩa là **không thể gán lại tham chiếu/giá trị của thuộc tính đó qua đối tượng**. Nó không tự bảo đảm toàn bộ đồ thị đối tượng là bất biến; phần sau sẽ phân biệt rõ điều này.

## 3. Sửa ghi chú bằng copy() thay vì thay đổi đối tượng cũ

Khi học viên đổi tiêu đề, giữ nguyên `original` và tạo phiên bản mới:

~~~kotlin
val renamed = original.copy(
    title = "Kotlin data class và copy"
)

println(original.title) // Kotlin data class
println(renamed.title)  // Kotlin data class và copy
println(original.id == renamed.id) // true
~~~

`copy()` là hàm do Kotlin sinh cho `data class`. Các tham số không truyền vào `copy()` sẽ giữ lại giá trị của đối tượng nguồn. Có thể thay nhiều trường một lần:

~~~kotlin
val edited = original.copy(
    title = "Ghi chú về bất biến",
    content = "Dùng val cho dữ liệu và copy để sinh phiên bản mới.",
    tags = original.tags + "StateFlow"
)

// Chỉ cập nhật mốc thời gian khi ghi chú thực sự được lưu:
val saved = edited.copy(updatedAtMillis = 1_700_000_123_000L)

println("StateFlow" in saved.tags) // true
println("StateFlow" in original.tags) // false
~~~

Biểu thức `original.tags + "StateFlow"` trả về một tập hợp mới theo thao tác ở cấp giao diện collection, không cần gọi `add()` để sửa tập hợp cũ. Điều này rất phù hợp khi ViewModel cập nhật `StateFlow`: mỗi lần người dùng sửa, ta phát ra một **giá trị state mới**.

**Lưu ý về thời điểm:** Thay đổi ký tự trong ô nhập liệu chưa chắc là một lần *lưu thành công*. Nếu mô hình định nghĩa `updatedAtMillis` là thời điểm lưu, không nên cập nhật trường này theo từng lần gõ. Khi lưu thành công vào Room, Repository có thể xác nhận và công bố phiên bản mới với thời gian cập nhật đã chọn; cần thiết kế rõ cách xử lý khi lưu thất bại.

### Kiểm tra và chuẩn hóa trước khi lưu

Trong quá trình nhập, tiêu đề có thể rỗng. Ta giữ mô hình đủ linh hoạt cho bản nháp, rồi kiểm tra ở ranh giới nghiệp vụ trước khi lưu:

~~~kotlin
fun prepareForSave(
    draft: StudyNote,
    nowMillis: Long
): StudyNote {
    val normalizedTitle = draft.title.trim()
    require(normalizedTitle.isNotBlank()) {
        "Tiêu đề không được để trống"
    }
    require(nowMillis >= 0L) {
        "Thời điểm cập nhật không hợp lệ"
    }

    return draft.copy(
        title = normalizedTitle,
        tags = draft.tags
            .map { it.trim() }
            .filter { it.isNotEmpty() }
            .toSet(),
        updatedAtMillis = nowMillis
    )
}
~~~

Hàm này **trả về đối tượng mới**, nên bản nháp vẫn nguyên vẹn. `require` ném `IllegalArgumentException` khi dữ liệu sai; trong màn hình thật, ViewModel nên chuyển lỗi xác thực thành trạng thái có thể hiển thị cho người dùng, thay vì để ngoại lệ làm ứng dụng dừng đột ngột.

**Quy tắc thiết kế:** Nếu ứng dụng cần cho phép người dùng xóa hết chữ khi sửa tiêu đề, đừng đặt `require(title.isNotBlank())` ngay trong `init` của mọi bản `StudyNote`; thao tác `copy(title = "")` lúc gõ sẽ thất bại. Có thể tách `NoteDraft` và `StudyNote` đã hợp lệ nếu hệ thống cần phân biệt nghiêm ngặt hai trạng thái.

## 4. equals(), hashCode() và định danh bản ghi

Dữ liệu giống nhau và cùng đối tượng là hai khái niệm khác nhau:

~~~kotlin
val sameValues = original.copy()

println(original == sameValues)  // true: equals so sánh giá trị
println(original === sameValues) // false: hai đối tượng khác nhau
println(original.hashCode() == sameValues.hashCode()) // true
~~~

Với `data class StudyNote`, Kotlin dùng **tất cả thuộc tính trong primary constructor** để thực hiện so sánh giá trị. Vì vậy:

~~~kotlin
val newContent = original.copy(content = "Nội dung đã sửa")

println(newContent.id == original.id) // true
println(newContent == original)       // false
~~~

Hai đối tượng có cùng `id` vẫn có thể **không bằng nhau** nếu nội dung, nhãn hoặc mốc thời gian khác nhau. Khi muốn hỏi "đây có phải cùng bản ghi ghi chú không?", hãy so sánh `id`; khi muốn hỏi "hai snapshot dữ liệu có giống hệt không?", dùng `==`.

Điều này còn có ý nghĩa trong luồng dữ liệu: `StateFlow` dùng cơ chế so sánh giá trị bằng `equals` để tránh phát lại những giá trị không thay đổi theo so sánh đó. Nếu cập nhật bằng `copy()` nhưng tất cả thuộc tính giữ nguyên, giao diện nhận `StateFlow` có thể không có đợt cập nhật mới — đó thường là hành vi mong muốn.

**Cẩn trọng với `toString()`:** `data class` tự sinh nội dung hiển thị cho các trường constructor. Nếu `content` chứa ghi chú riêng tư, mã truy cập hoặc thông tin nhạy cảm, đừng ghi trực tiếp `StudyNote.toString()` vào log/analytics. Chỉ ghi các trường chẩn đoán cần thiết và an toàn.

## 5. Bất biến nông và bất biến sâu: điều val không bảo đảm

Xét một lớp chứa danh sách có thể thay đổi:

~~~kotlin
data class BadNote(
    val title: String,
    val labels: MutableList<String>
)

val labels = mutableListOf("Kotlin")
val a = BadNote("Ghi chú", labels)
val b = a.copy()

labels.add("Room")

println(a.labels) // [Kotlin, Room]
println(b.labels) // [Kotlin, Room]
~~~

`title` và `labels` đều là `val`, nhưng **đối tượng danh sách** mà `labels` trỏ tới vẫn thay đổi được. Hơn nữa, `copy()` của data class chỉ thực hiện **sao chép nông (shallow copy)**: `a.labels` và `b.labels` cùng trỏ đến danh sách cũ.

Khai báo `List<String>` hoặc `Set<String>` thay cho `MutableList<String>`/`MutableSet<String>` giúp *người sử dụng thuộc tính* không gọi được phương thức sửa qua giao diện kiểu đó. Tuy nhiên, **collection chỉ đọc (read-only) không đồng nghĩa với dữ liệu bất biến thực sự**:

~~~kotlin
val externalTags = mutableSetOf("Kotlin")

val unsafe = original.copy(
    tags = externalTags // Truyền trực tiếp một tập hợp vẫn sửa được nơi khác
)

externalTags.add("Room")
println("Room" in unsafe.tags) // true, dù thuộc tính tags là val

val snapshot = original.copy(
    tags = externalTags.toSet() // Sao chép dữ liệu tại thời điểm tạo
)

externalTags.add("Compose")
println("Compose" in snapshot.tags) // false
~~~

Trong mã ứng dụng thông thường, dùng `Set<String>` và tạo bản sao bằng `toSet()` ở những ranh giới nhận dữ liệu từ nguồn có thể sửa là một **quy ước an toàn thiết thực**. Nếu cần bảo đảm cấu trúc bất biến mạnh hơn, cân nhắc các collection bất biến chuyên dụng như `PersistentSet` của thư viện `kotlinx.collections.immutable` (cần khai báo phụ thuộc riêng).

Một số nguyên tắc giúp mô hình ổn định hơn:

1. Ưu tiên `val` cho thuộc tính; dùng `var` cho trạng thái thực sự cần sửa trong đối tượng khi có lý do rõ ràng.
2. Ưu tiên `String`, `Long`, `Boolean`, `enum class` hoặc các kiểu giá trị có quy tắc bất biến rõ ràng.
3. Tránh lộ `MutableList`, `MutableSet`, `MutableMap` qua public property của mô hình dữ liệu dùng chung giữa nhiều tầng.
4. Tạo bản sao khi nhận collection có thể bị thay đổi từ bên ngoài; nhớ rằng `copy()` của data class **không** tự sao chép đệ quy các phần tử bên trong.
5. Nếu có các đối tượng con thay đổi được, cần thiết kế cách snapshot sâu hoặc dùng mô hình con bất biến tương ứng.

## 6. Đưa StudyNote vào ViewModel và StateFlow

Trong Android, giao diện Compose cần biết khi dữ liệu thay đổi. Bản thân `val` hay `copy()` không tự thông báo tới giao diện; ta đặt snapshot của `StudyNote` trong một **nguồn trạng thái có thể quan sát**.

Ví dụ ViewModel nhận một ghi chú ban đầu. Mã dưới đây tập trung vào thao tác sửa dữ liệu trong bộ nhớ, chưa triển khai lưu Room:

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class NoteEditorViewModel(initialNote: StudyNote) : ViewModel() {
    private val _note = MutableStateFlow(initialNote)
    val note: StateFlow<StudyNote> = _note.asStateFlow()

    fun onTitleChanged(text: String) {
        _note.update { old ->
            old.copy(title = text)
        }
    }

    fun onContentChanged(text: String) {
        _note.update { old ->
            old.copy(content = text)
        }
    }

    fun onTagAdded(rawTag: String) {
        val tag = rawTag.trim()
        if (tag.isEmpty()) return

        _note.update { old ->
            old.copy(tags = old.tags + tag)
        }
    }

    fun onTagRemoved(tag: String) {
        _note.update { old ->
            old.copy(tags = old.tags - tag)
        }
    }

    fun currentDraft(): StudyNote = note.value
}
~~~

`MutableStateFlow` chỉ nằm bên trong ViewModel, còn bên ngoài nhận `StateFlow` chỉ đọc. Hàm `update { old -> ... }` dùng giá trị hiện tại để tính snapshot mới, phù hợp với các cập nhật liên tiếp. Các hàm không sửa trực tiếp `old.title` hoặc `old.tags`.

Giao diện Compose quan sát state đó:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteEditorScreen(viewModel: NoteEditorViewModel) {
    val note by viewModel.note.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = note.title,
            onValueChange = viewModel::onTitleChanged,
            label = { Text("Tiêu đề") }
        )
        OutlinedTextField(
            value = note.content,
            onValueChange = viewModel::onContentChanged,
            label = { Text("Nội dung") }
        )
    }
}
~~~

Đoạn Compose giả định dự án đã khai báo phụ thuộc **Compose Material 3** và **`androidx.lifecycle:lifecycle-runtime-compose`**. Cách tạo/cung cấp ViewModel phụ thuộc cơ chế điều hướng và dependency injection của ứng dụng; ví dụ nhận ViewModel qua tham số để tập trung vào luồng dữ liệu.

Luồng hoạt động:

~~~mermaid
flowchart LR
    U["Học viên nhập văn bản"] --> C["onTitleChanged / onContentChanged"]
    C --> N["StudyNote.copy(...)"]
    N --> S["MutableStateFlow"]
    S --> O["Compose thu thập StateFlow"]
    O --> R["Vẽ lại nội dung liên quan"]
~~~

Khi cần lưu, màn hình phát sự kiện cho ViewModel; ViewModel gọi Repository trong coroutine, chuẩn hóa dữ liệu theo quy tắc nghiệp vụ, rồi Repository ghi Room. Nếu lưu thành công, Repository có thể cung cấp snapshot mới cho UI; nếu thất bại, ViewModel hiển thị lỗi và giữ bản nháp để người dùng không mất nội dung.

## 7. Liên hệ Room và đồng bộ ngoại tuyến

Một `data class` là mô hình Kotlin thông thường, **không tự trở thành bảng Room**. Để lưu, ứng dụng cần entity có `@Entity` và DAO. Có hai hướng tổ chức phù hợp:

| Cách tổ chức | Khi nên dùng | Điều cần chú ý |
| --- | --- | --- |
| Dùng một `data class` làm **Room entity** và dùng luôn trong một phạm vi nhỏ | Dữ liệu đơn giản, ánh xạ trực tiếp sang các cột cơ sở dữ liệu | Phải khai báo `@Entity`/`@PrimaryKey`; không phải mọi kiểu collection đều lưu thành một cột được nếu thiếu converter. |
| Tách `StudyNote` (domain/UI) và `StudyNoteEntity` (persistence), chuyển đổi qua mapper | Ứng dụng lớn, cấu trúc lưu trữ khác cấu trúc nghiệp vụ, có logic đồng bộ | Mapper phải duy trì đầy đủ trường dữ liệu, định danh và thời gian; tránh vô tình mất `tags` hoặc trạng thái đồng bộ. |

Ví dụ entity cho **các trường vô hướng** của ghi chú:

~~~kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "study_notes")
data class StudyNoteEntity(
    @PrimaryKey val id: String,
    val lessonId: String,
    val title: String,
    val content: String,
    val updatedAtMillis: Long
)
~~~

Đây chỉ là **minh họa cấu trúc entity**; nó chưa lưu `tags`. Nếu cần lưu nhãn, hãy thiết kế bảng nhãn liên kết hoặc `TypeConverter` thích hợp, rồi triển khai mapper hai chiều có kiểm thử. Không được âm thầm bỏ `tags` khi lưu vì sẽ làm mất dữ liệu học viên. Room có thể tạo entity với các thuộc tính `val`; việc đọc/ghi cơ sở dữ liệu không đòi hỏi biến tất cả thuộc tính thành `var`.

Với đồng bộ mất mạng, một hướng xử lý phổ biến là:

1. Nhận hành động sửa ghi chú và tạo bản mới bằng `copy()`.
2. Lưu bản mới vào Room, đánh dấu trạng thái cần đồng bộ bằng cơ chế phù hợp trong tầng dữ liệu.
3. Luồng dữ liệu từ Room phát bản ghi đã lưu; ViewModel chuyển thành UI state để Compose hiển thị.
4. WorkManager lên lịch đẩy các thay đổi chưa đồng bộ khi đạt điều kiện mạng.
5. Khi máy chủ xác nhận, Repository cập nhật trạng thái đồng bộ hoặc giải quyết xung đột theo quy tắc sản phẩm.

Tính bất biến của mô hình giúp theo dõi **snapshot nào được gửi hoặc hiển thị**, nhưng **không tự xử lý** xung đột giữa hai thiết bị, giao dịch Room, idempotency hay quy tắc "sửa sau ghi đè sửa trước". Các vấn đề đó thuộc thiết kế lưu trữ và đồng bộ.

## 8. Lỗi thường gặp và cách nhận diện

| Lỗi thiết kế | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng `var` cho toàn bộ thuộc tính chỉ để "dễ cập nhật" | Nhiều tầng có thể sửa cùng một đối tượng; khó theo dõi biến đổi | Dùng `val`, thay giá trị qua `copy()` hoặc hàm nghiệp vụ có kiểm soát. |
| Nghĩ rằng `val tags: MutableList<String>` là bất biến | Vẫn sửa được phần tử trong danh sách | Ưu tiên collection chỉ đọc và snapshot tại ranh giới nhận dữ liệu. |
| Cho rằng `copy()` sao chép cả đối tượng lồng nhau | Các bản copy vẫn chia sẻ tham chiếu đến đối tượng con có thể sửa | Thiết kế các thành phần con bất biến hoặc tự tạo bản sao thích hợp. |
| So sánh ghi chú theo `==` khi muốn so sánh định danh | Cùng `id` nhưng khác nội dung có thể cho kết quả `false` | So sánh `id` nếu câu hỏi là "cùng bản ghi?". |
| Đưa thuộc tính ảnh hưởng so sánh vào body của data class | `equals()` và `copy()` không xét thuộc tính ngoài primary constructor | Đặt toàn bộ thành phần cần tham gia vào constructor. |
| Lưu `Set<String>` trực tiếp vào Room mà không có ánh xạ phù hợp | Room có thể không biết cách chuyển đổi kiểu sang cột SQL | Dùng converter/bảng quan hệ và thử round-trip đọc/ghi. |
| Sửa một collection trong state hiện tại rồi phát lại cùng tham chiếu | Bộ quan sát có thể không thấy dữ liệu đổi; dễ tạo UI lỗi | Tạo snapshot mới và cập nhật qua `MutableStateFlow.update`. |
| Ghi log nguyên `data class` | `toString()` có thể làm lộ nội dung ghi chú | Chỉ ghi metadata an toàn cần thiết. |

## 9. Bài thực hành có lời giải đối chiếu

**Tình huống:** Học viên đang học bài `lesson-room-01` và tạo ghi chú:

- `id = "note-102"`
- `title = "Room"`
- `content = "Room giúp lưu dữ liệu cục bộ."`
- `updatedAtMillis = 1_700_000_000_000L`
- `tags = {"Android", "Database"}`

Yêu cầu:

1. Tạo `StudyNote` bằng named arguments.
2. Tạo bản `edited` có tiêu đề `"Room và offline-first"`, thêm nhãn `"Offline"` nhưng giữ `id`, `lessonId` và các giá trị khác.
3. Tạo bản `saved` bằng `prepareForSave(edited, 1_700_000_060_000L)`.
4. Xác định kết quả `edited == original`, `edited.id == original.id`, `"Offline" in original.tags` và giải thích.
5. Thử viết `original.content = "..."` rồi xác định đây là lỗi ở thời điểm biên dịch hay lúc chạy.

**Gợi ý đối chiếu:**

~~~kotlin
val original = StudyNote(
    id = "note-102",
    lessonId = "lesson-room-01",
    title = "Room",
    content = "Room giúp lưu dữ liệu cục bộ.",
    updatedAtMillis = 1_700_000_000_000L,
    tags = setOf("Android", "Database")
)

val edited = original.copy(
    title = "Room và offline-first",
    tags = original.tags + "Offline"
)

val saved = prepareForSave(
    draft = edited,
    nowMillis = 1_700_000_060_000L
)

check(edited != original)              // Thay đổi title/tags
check(edited.id == original.id)        // Vẫn cùng định danh bản ghi
check("Offline" !in original.tags)     // Dữ liệu cũ không đổi
check("Offline" in saved.tags)
check(saved.updatedAtMillis == 1_700_000_060_000L)
// original.content = "..."           // Lỗi biên dịch: thuộc tính val
~~~

Đối chiếu thêm: `saved == edited` là `false` vì `updatedAtMillis` khác nhau. Việc này hợp lý bởi hai đối tượng là hai snapshot khác nhau của cùng ghi chú. Nếu một yêu cầu nghiệp vụ muốn so sánh chỉ theo `id`, phải diễn đạt phép so sánh đó riêng.

### Tự mở rộng

- Thêm thuộc tính `isPinned: Boolean = false` vào primary constructor rồi tạo một bản `pinned = saved.copy(isPinned = true)`. Hãy kiểm tra điều gì thay đổi trong `equals()`.
- Viết hàm `removeTag(note: StudyNote, tag: String): StudyNote` trả về bản sao có tập nhãn bỏ đi một giá trị bằng toán tử `-`.
- Mô tả tình huống người dùng sửa ghi chú ở hai thiết bị khi không có mạng. Hãy nêu **ít nhất hai dữ kiện** Repository cần để có thể phát hiện và giải quyết xung đột; giải thích vì sao `data class` và `val` không đủ để giải quyết việc đó.

## 10. Ghi nhớ và tài liệu đọc thêm

- **`data class`** biểu diễn một snapshot dữ liệu và tự sinh các hàm so sánh/sao chép từ những thuộc tính trong primary constructor.
- **`val`** ngăn gán lại thuộc tính; **`copy()`** tạo phiên bản mới để cập nhật một phần dữ liệu.
- **`copy()` sao chép nông**; `List/Set` chỉ đọc không đồng nghĩa bất biến sâu. Xử lý collection có thể sửa ở ranh giới nhận dữ liệu.
- **`id`** biểu diễn cùng bản ghi; **`==`** đối với data class mặc định so sánh toàn bộ các giá trị trong primary constructor.
- **ViewModel + StateFlow + Compose** quan sát các snapshot mới; **Room** lưu dữ liệu và **WorkManager** hỗ trợ đồng bộ nền, mỗi tầng có trách nhiệm riêng.

Tài liệu chính thức:

1. [Kotlin — Data classes](https://kotlinlang.org/docs/data-classes.html): những hàm được sinh, `copy()` và giới hạn sao chép nông.
2. [Kotlin — Properties](https://kotlinlang.org/docs/properties.html): `val` và `var`.
3. [Kotlin — Collections overview](https://kotlinlang.org/docs/collections-overview.html): collection chỉ đọc và có thể sửa.
4. [Android — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): giữ trạng thái và xử lý logic giao diện.
5. [Android — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): công bố và thu thập trạng thái.
6. [Android — Room](https://developer.android.com/training/data-storage/room): entity, DAO và nguồn dữ liệu cục bộ.
7. [Android — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): phối hợp lưu trữ cục bộ và đồng bộ.

Khi thiết kế một mô hình mới, hãy tự hỏi: **những trường nào quyết định giá trị của đối tượng, ai được phép cập nhật nó, và cập nhật có tạo snapshot mới hay làm thay đổi dữ liệu dùng chung?** Trả lời rõ ba câu hỏi này sẽ giúp mã Kotlin dễ đọc và ứng dụng Android dễ kiểm thử hơn.
