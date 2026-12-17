# Tách hành vi dùng lại bằng hàm mở rộng và hàm bậc cao

> **Chương:** Kotlin thực hành  
> **Ngữ cảnh:** Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Bài này tập trung vào cách đóng gói logic Kotlin để dùng lại trong màn hình, ViewModel và tầng dữ liệu. Các ví dụ có thể chạy bằng Kotlin thuần trước khi áp dụng vào Room, Flow hoặc công việc nền với WorkManager.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

- Viết **hàm mở rộng** (*extension function*) để bổ sung cách gọi tiện dụng trên một kiểu đã có mà không sửa định nghĩa kiểu đó.
- Viết và sử dụng **hàm bậc cao** (*higher-order function*) nhận hàm làm tham số hoặc trả về một hàm.
- Dùng lambda, kiểu hàm, tham chiếu hàm và các phép **filter**, **map**, **count** để tách phần xử lý chung khỏi quy tắc riêng.
- Chọn đúng vị trí đặt logic dùng lại trong ứng dụng Android, tránh đưa nghiệp vụ hoặc tác dụng phụ không cần thiết vào composable.
- Kiểm tra được logic Kotlin độc lập trước khi nối vào giao diện hoặc cơ sở dữ liệu.

**Tình huống xuyên suốt:** ứng dụng sổ tay có các ghi chú gồm mã, nội dung và trạng thái lưu trữ. Ứng dụng cần chuẩn hóa văn bản, lấy danh sách chưa lưu trữ, tìm kiếm, biến đổi nội dung để hiển thị và thông báo sự kiện thêm hoặc lưu trữ ghi chú.

## 2. Vì sao nên tách hành vi dùng lại?

Hãy hình dung ba màn hình trong cùng ứng dụng đều cần bỏ khoảng trắng thừa trước khi lưu ghi chú. Nếu mỗi màn hình tự viết điều kiện kiểm tra riêng, một màn hình có thể chấp nhận chuỗi rỗng trong khi màn hình khác lại từ chối. Tương tự, phần lấy ghi chú chưa lưu trữ có thể được dùng tại màn hình danh sách, thanh tìm kiếm và phần thống kê.

Kotlin cung cấp hai công cụ bổ trợ nhau:

| Công cụ | Ý tưởng chính | Ví dụ trong ứng dụng sổ tay |
| --- | --- | --- |
| **Hàm mở rộng** | Diễn đạt một thao tác như thể nó thuộc về kiểu nhận (*receiver*). | Chuỗi văn bản gọi hàm chuẩn hóa; danh sách ghi chú gọi hàm lọc ghi chú đang hoạt động. |
| **Hàm bậc cao** | Cho phép nơi gọi truyền vào một hành vi dưới dạng hàm. | Truyền điều kiện lọc, cách định dạng ghi chú hoặc callback xử lý sự kiện. |

Một hàm có thể **đồng thời** là hàm mở rộng và hàm bậc cao. Chẳng hạn hàm mở rộng trên danh sách nhận hai lambda: một lambda quyết định giữ phần tử nào, lambda còn lại quyết định chuyển phần tử thành gì.

## 3. Hàm mở rộng: đặt hành vi cạnh kiểu dữ liệu

### 3.1. Cú pháp và receiver

Hàm mở rộng dùng cú pháp **TênKiểu.tênHàm(...)**:

~~~kotlin
fun String.normalized(): String = trim()

val input = "  Học Kotlin  "
val result = input.normalized() // "Học Kotlin"
~~~

Trong hàm này, **String** là *receiver type*; đối tượng trước dấu chấm là *receiver*. Có thể dùng **this** để tham chiếu receiver, nhưng ở ví dụ ngắn, gọi **trim()** trực tiếp đã đủ rõ.

Không cần kế thừa từ **String** hoặc sửa mã nguồn của thư viện chuẩn để tạo hàm mở rộng. Đây là cú pháp thuận tiện do Kotlin hỗ trợ; hàm mở rộng không thực sự được thêm vào lớp lúc chạy.

### 3.2. Ví dụ: kiểm tra văn bản của một ghi chú

Ta quy định văn bản lưu trong sổ tay:

- Bỏ khoảng trắng ở đầu và cuối.
- Không chấp nhận nội dung rỗng sau khi chuẩn hóa.
- Trong phạm vi bài thực hành, chỉ chấp nhận độ dài từ 1 đến 120 theo thuộc tính **length** của Kotlin.

~~~kotlin
fun String.toValidNoteTextOrNull(): String? {
    val normalized = trim()
    return normalized.takeIf {
        it.isNotEmpty() && it.length <= 120
    }
}

val first = "   Ôn Jetpack Compose  ".toValidNoteTextOrNull()
// first = "Ôn Jetpack Compose"

val second = "    ".toValidNoteTextOrNull()
// second = null
~~~

**String?** là kiểu trả về có thể null. **takeIf** giữ nguyên đối tượng nếu điều kiện đúng, còn nếu sai trả về null. Tên hàm kết thúc bằng **OrNull** giúp người gọi nhận ra cần xử lý khả năng không có giá trị hợp lệ. Với sản phẩm có giới hạn độ dài theo ký tự người dùng nhìn thấy, cần xử lý Unicode cẩn thận hơn vì **String.length** tính theo đơn vị mã UTF-16.

### 3.3. Hàm mở rộng cho danh sách đối tượng

Giả sử mô hình ghi chú như sau:

~~~kotlin
data class Note(
    val id: Long,
    val text: String,
    val archived: Boolean = false
)

fun List<Note>.active(): List<Note> =
    filter { note -> !note.archived }

fun List<Note>.matching(keyword: String): List<Note> {
    val query = keyword.trim()
    if (query.isEmpty()) return this

    return filter { note ->
        note.text.contains(query, ignoreCase = true)
    }
}
~~~

Hàm **active()** dùng **filter** để tạo danh sách các ghi chú chưa lưu trữ. Hàm **matching()** lọc theo nội dung, bỏ khoảng trắng xung quanh từ khóa và không phân biệt chữ hoa/chữ thường. Khi từ khóa trống, hàm trả về danh sách nhận ban đầu.

Lời gọi có thể ghép thành chuỗi dễ đọc:

~~~kotlin
val visible = notes.active().matching("kotlin")
~~~

Các hàm trên **không thay đổi** danh sách gốc. Chúng trả về danh sách kết quả để nơi gọi quyết định hiển thị hoặc xử lý tiếp.

### 3.4. Những giới hạn quan trọng của hàm mở rộng

1. **Không phá vỡ tính đóng gói:** hàm mở rộng không thể truy cập thành viên **private** của lớp chỉ vì được gọi như phương thức.
2. **Được phân giải theo kiểu tĩnh:** khi có nhiều hàm mở rộng cùng tên cho các kiểu trong quan hệ kế thừa, compiler lựa chọn theo kiểu được khai báo của biến tại nơi gọi, không theo kiểu thực tế khi chạy.
3. **Thành viên thật được ưu tiên:** nếu lớp có phương thức thành viên cùng tên và chữ ký thích hợp, lời gọi dùng phương thức thành viên thay vì hàm mở rộng.
4. **Phạm vi và import có ý nghĩa:** hàm mở rộng ở package khác phải được import hoặc gọi trong phạm vi có thể truy cập.
5. **Không tạo trạng thái bên trong đối tượng:** hàm mở rộng không tự bổ sung thuộc tính lưu trữ hoặc khả năng ghi dữ liệu vào Room.

Ví dụ về phân giải theo kiểu tĩnh:

~~~kotlin
open class BaseItem
class PinnedItem : BaseItem()

fun BaseItem.label(): String = "Mục thông thường"
fun PinnedItem.label(): String = "Mục đã ghim"

val item: BaseItem = PinnedItem()
println(item.label()) // Mục thông thường
~~~

Dù đối tượng thực tế là **PinnedItem**, compiler thấy biến **item** có kiểu **BaseItem** tại nơi gọi. Không nên dùng hàm mở rộng thay cho phương thức **open/override** nếu cần tính đa hình lúc chạy.

## 4. Hàm bậc cao: truyền hành vi cho nơi xử lý chung

### 4.1. Kiểu hàm và lambda

Kotlin biểu diễn kiểu hàm bằng ký hiệu **(ThamSố) -> KếtQuả**:

~~~kotlin
val uppercase: (String) -> String = { text ->
    text.uppercase()
}

println(uppercase("ghi chú")) // GHI CHÚ
~~~

Ở đây, **uppercase** là một giá trị chứa hàm. Lambda là khối mã giữa hai dấu ngoặc nhọn. Giá trị của biểu thức cuối lambda là giá trị trả về.

Một hàm bậc cao nhận giá trị hàm làm đối số:

~~~kotlin
fun calculate(a: Int, b: Int, operation: (Int, Int) -> Int): Int =
    operation(a, b)

val sum = calculate(3, 4) { x, y -> x + y } // 7
val max = calculate(3, 4) { x, y -> maxOf(x, y) } // 4
~~~

**calculate** phụ trách việc gọi phép toán; nơi sử dụng quyết định phép toán cụ thể. Vì lambda là đối số cuối, Kotlin cho phép viết nó bên ngoài dấu ngoặc tròn (*trailing lambda syntax*).

### 4.2. Các hàm bậc cao sẵn có: filter, map, count, forEach

~~~kotlin
val numbers = listOf(1, 2, 3, 4, 5)

val even = numbers.filter { it % 2 == 0 }      // [2, 4]
val squares = even.map { it * it }              // [4, 16]
val greaterThanTwo = numbers.count { it > 2 }   // 3
numbers.forEach { println(it) }                 // in từng số
~~~

| Hàm | Lambda làm nhiệm vụ gì? | Kết quả |
| --- | --- | --- |
| **filter** | Trả về **Boolean** quyết định giữ phần tử. | Danh sách phần tử phù hợp. |
| **map** | Chuyển một phần tử thành giá trị khác. | Danh sách có cùng số phần tử sau biến đổi. |
| **count** | Trả về **Boolean** xác định phần tử được đếm. | Số lượng phần tử phù hợp. |
| **forEach** | Thực hiện một hành động với từng phần tử. | **Unit**, thường dùng khi cần tác dụng phụ. |

Trong lambda chỉ có một tham số, có thể dùng tên mặc định **it**. Với logic phức tạp, đặt tên rõ ràng như **note** để tránh nhầm.

### 4.3. Tự viết hàm bậc cao có kiểu tổng quát

Giả sử nhiều màn hình cần cùng hai bước: **chọn phần tử** rồi **biến đổi dữ liệu**. Ta tách thành một hàm mở rộng tổng quát:

~~~kotlin
fun <T, R> List<T>.select(
    predicate: (T) -> Boolean,
    convert: (T) -> R
): List<R> = filter(predicate).map(convert)
~~~

Đây là hàm:

- **Mở rộng** vì receiver là **List<T>**.
- **Bậc cao** vì tham số **predicate** và **convert** có kiểu hàm.
- **Tổng quát** vì **T** là kiểu phần tử đầu vào và **R** là kiểu kết quả; có thể dùng cho nhiều kiểu dữ liệu.

Ví dụ với **List<Note>**:

~~~kotlin
fun display(note: Note): String =
    note.id.toString() + ". " + note.text

val lines: List<String> = notes.select(
    predicate = { note -> !note.archived },
    convert = ::display
)
~~~

Ký hiệu **::display** là *tham chiếu hàm* (*function reference*). Bạn cũng có thể thay bằng lambda **{ note -> display(note) }**. Tham chiếu hàm thường giúp mã gọn khi đã có hàm phù hợp về kiểu tham số và kiểu trả về.

### 4.4. Callback: để nơi gọi quyết định điều gì xảy ra

Đôi khi phần xử lý chung cần báo một kết quả cho nơi gọi:

~~~kotlin
fun addNoteIfValid(
    rawInput: String,
    nextId: Long,
    onAdd: (Note) -> Unit
): Boolean {
    val text = rawInput.toValidNoteTextOrNull() ?: return false
    onAdd(Note(id = nextId, text = text))
    return true
}
~~~

Hàm này kiểm tra và tạo dữ liệu **Note**. Tham số **onAdd** quyết định cách xử lý ghi chú hợp lệ: đưa vào danh sách tạm, gọi ViewModel hay chuyển sự kiện cho tầng khác. **(Note) -> Unit** biểu diễn một hàm nhận một ghi chú và không yêu cầu giá trị kết quả hữu ích. Giá trị **Boolean** từ **addNoteIfValid** cho biết đầu vào được chấp nhận hay bị từ chối.

Hàm không tự quyết định cách lưu bền vững. Điều này giúp bạn tái sử dụng quy tắc kiểm tra đầu vào mà vẫn để tầng dữ liệu chịu trách nhiệm lưu xuống Room khi ứng dụng phát triển.

## 5. Bài thực hành hoàn chỉnh: xử lý dữ liệu sổ tay

Bạn có thể sao chép toàn bộ khối mã dưới đây vào một tệp Kotlin độc lập, chẳng hạn **NotesPractice.kt** trong một dự án Kotlin có thể chạy hàm **main**, hoặc chạy trên Kotlin Playground. Ví dụ chỉ dùng thư viện chuẩn Kotlin, không phụ thuộc Android SDK.

~~~kotlin
data class Note(
    val id: Long,
    val text: String,
    val archived: Boolean = false
)

fun String.toValidNoteTextOrNull(): String? {
    val normalized = trim()
    return normalized.takeIf {
        it.isNotEmpty() && it.length <= 120
    }
}

fun List<Note>.active(): List<Note> =
    filter { !it.archived }

fun List<Note>.matching(keyword: String): List<Note> {
    val query = keyword.trim()
    return if (query.isEmpty()) {
        this
    } else {
        filter { it.text.contains(query, ignoreCase = true) }
    }
}

fun <T, R> List<T>.select(
    predicate: (T) -> Boolean,
    convert: (T) -> R
): List<R> = filter(predicate).map(convert)

fun display(note: Note): String =
    note.id.toString() + ". " + note.text

fun addNoteIfValid(
    rawInput: String,
    nextId: Long,
    onAdd: (Note) -> Unit
): Boolean {
    val text = rawInput.toValidNoteTextOrNull() ?: return false
    onAdd(Note(id = nextId, text = text))
    return true
}

fun main() {
    val notes = listOf(
        Note(1L, "Học Jetpack Compose"),
        Note(2L, "Mua sách Kotlin", archived = true),
        Note(3L, "Làm bài Room")
    )

    // Ghép hai hàm mở rộng để lấy ghi chú đang hoạt động
    // và chứa từ khóa, không phân biệt chữ hoa/chữ thường.
    val searchResult = notes.active().matching(" ROOM ")
    println(searchResult.map { it.text }) // [Làm bài Room]

    // Truyền điều kiện lọc bằng lambda và cách chuyển đổi
    // bằng tham chiếu hàm.
    val labels = notes.select(
        predicate = { !it.archived },
        convert = ::display
    )
    println(labels)
    // [1. Học Jetpack Compose, 3. Làm bài Room]

    // Tách quy tắc kiểm tra khỏi việc nhận ghi chú mới.
    val newNotes = mutableListOf<Note>()
    val accepted = addNoteIfValid("  Ôn Flow  ", 4L) { note ->
        newNotes.add(note)
    }
    println(accepted)            // true
    println(newNotes.first().text) // Ôn Flow

    // Các kiểm tra nhỏ chạy độc lập.
    check("   ".toValidNoteTextOrNull() == null)
    check("  Kotlin  ".toValidNoteTextOrNull() == "Kotlin")
    check(notes.active().size == 2)
    check(notes.active().matching("room").single().id == 3L)
    check(accepted && newNotes.single().id == 4L)
}
~~~

Khi chạy thành công, chương trình in:

~~~text
[Làm bài Room]
[1. Học Jetpack Compose, 3. Làm bài Room]
true
Ôn Flow
~~~

Các lệnh **check(...)** sẽ ném **IllegalStateException** nếu điều kiện sai. Chúng phù hợp để tự đối chiếu nhanh trong bài học; ở dự án sản xuất, bạn nên chuyển các trường hợp quan trọng sang unit test bằng bộ công cụ kiểm thử của dự án.

### Mổ xẻ đường đi của dữ liệu

~~~text
List<Note> ban đầu
       │
       ├── active() ──► List<Note> chưa lưu trữ
       │                      │
       │                      └── matching("room") ──► Kết quả tìm kiếm
       │
       └── select(
             predicate = điều kiện lọc,
             convert = cách hiển thị
           ) ──► List<String>

Chuỗi nhập ──► toValidNoteTextOrNull()
                        │
                        ├── null ──► từ chối thêm
                        └── hợp lệ ──► onAdd(Note) ──► nơi gọi xử lý
~~~

Phần có thể dùng lại là **chuẩn hóa**, **lọc** và **chuyển đổi**; phần biến đổi trạng thái hoặc lưu trữ phụ thuộc nơi gọi. Cách tách này giúp kiểm tra logic mà không cần dựng một màn hình Compose hay khởi động cơ sở dữ liệu.

## 6. Áp dụng trong Jetpack Compose, ViewModel và Flow

### 6.1. Callback trong composable

Trong Compose, một composable có thể nhận callback để báo thao tác người dùng. Ví dụ sau **giả định lớp Note và hàm active() ở phần trên đã có trong cùng package hoặc đã được import**:

~~~kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable

@Composable
fun NoteList(
    notes: List<Note>,
    onArchive: (Long) -> Unit
) {
    LazyColumn {
        items(notes.active(), key = { note -> note.id }) { note ->
            Text(text = note.text)
            TextButton(onClick = { onArchive(note.id) }) {
                Text("Lưu trữ")
            }
        }
    }
}
~~~

**NoteList** chỉ cần biết phải hiển thị dữ liệu nào và gửi mã ghi chú nào khi người dùng nhấn nút. Nó không cần biết dữ liệu được lưu trong Room hay đồng bộ lên máy chủ ra sao. Ở màn hình cha, bạn có thể truyền một hàm xử lý tương ứng của ViewModel, nếu ViewModel định nghĩa phương thức nhận mã ghi chú:

~~~kotlin
// Ví dụ minh họa: viewModel có hàm archiveNote(id: Long).
NoteList(
    notes = uiState.notes,
    onArchive = viewModel::archiveNote
)
~~~

Sự kiện đi từ composable đến ViewModel; ViewModel quyết định cập nhật trạng thái hoặc gọi repository. Không đặt thao tác ghi cơ sở dữ liệu trực tiếp trong mã vẽ từng dòng danh sách. Các hàm xử lý sự kiện có thể khởi chạy coroutine ở tầng phù hợp khi thao tác dữ liệu là bất đồng bộ.

### 6.2. Lambda trên luồng dữ liệu

Khi Room hoặc repository trả về **Flow<List<Note>>**, bạn có thể chuyển đổi **mỗi lần phát ra dữ liệu** bằng toán tử **map** của Kotlin Coroutines:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

// source là luồng do DAO hoặc repository cung cấp.
fun observeActive(source: Flow<List<Note>>): Flow<List<Note>> =
    source.map { notes -> notes.active() }
~~~

**List.map** biến đổi từng phần tử của một danh sách hiện có; **Flow.map** biến đổi từng giá trị được luồng phát ra theo thời gian. Trong trường hợp này, một giá trị của luồng là cả **List<Note>**, nên lambda nhận danh sách rồi gọi **active()**.

Ví dụ Flow yêu cầu thư viện Kotlin Coroutines và là đoạn mã minh họa để tích hợp vào dự án đã có nguồn Flow; ví dụ Kotlin thuần ở mục 5 không cần thư viện này.

### 6.3. Cân nhắc hiệu năng và vòng đời

- **filter**, **map** trên **List** thường tạo danh sách kết quả. Với danh sách lớn hoặc xử lý thường xuyên, nên cân nhắc vị trí xử lý, truy vấn lọc ở Room và tránh tính lại không cần thiết mỗi lần composable được vẽ lại.
- Một callback có thể giữ tham chiếu đến các đối tượng mà nó sử dụng. Tránh giữ lâu callback chụp **Activity**, **Context** hoặc đối tượng giao diện trong các thành phần sống lâu hơn vòng đời màn hình.
- Giữ các hàm chuyển đổi thuần túy, đầu vào như nhau thì đầu ra như nhau, để dễ kiểm thử. Logic ghi Room, đồng bộ khi mất mạng qua WorkManager và báo lỗi nên nằm ở tầng chịu trách nhiệm tương ứng.
- Nếu cần xử lý bất đồng bộ, không coi mọi lambda đều tự chạy ở luồng nền. Lambda chỉ mô tả hành vi; thread và coroutine context do nơi gọi quyết định.

## 7. Chọn công cụ phù hợp và tránh lỗi thường gặp

| Tình huống | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Chuẩn hóa nội dung một chuỗi ở nhiều nơi | Hàm mở rộng trên **String** | Có receiver rõ nghĩa, cách gọi gọn. |
| Tạo danh sách ghi chú còn hoạt động | Hàm mở rộng trên **List<Note>** | Đóng gói thao tác thường dùng. |
| Cùng thuật toán nhưng mỗi màn hình chọn điều kiện lọc khác nhau | Hàm bậc cao nhận **predicate** | Cho phép thay đổi quy tắc mà không lặp thuật toán. |
| Cho phép composable báo thao tác “Lưu trữ” | Callback **(Long) -> Unit** | Giao diện chỉ gửi sự kiện; tầng trên quyết định hành động. |
| Đọc/ghi cơ sở dữ liệu hoặc đồng bộ mạng | Repository, DAO, ViewModel, worker thích hợp | Đây là hành vi có vòng đời và tác dụng phụ; không nên giấu toàn bộ trong một tiện ích mở rộng chỉ để có cú pháp dấu chấm. |

**Lỗi 1 — Nhầm hàm mở rộng với phương thức đa hình.** Nếu muốn ghi đè hành vi theo lớp con lúc chạy, dùng cơ chế thành viên **open/override** hoặc một chiến lược được truyền tường minh.

**Lỗi 2 — Gọi hàm mà không import.** Hàm mở rộng ở package khác cần import giống các hàm Kotlin thông thường.

**Lỗi 3 — Nhầm tác dụng của map.** **map** tạo giá trị kết quả; nó không tự sửa phần tử trong danh sách gốc. Với **data class Note**, có thể dùng **copy(...)** để tạo giá trị mới thay vì phụ thuộc biến trạng thái có thể thay đổi ngầm.

**Lỗi 4 — Callback mang quá nhiều trách nhiệm.** Callback nhận **id** hoặc một sự kiện rõ ràng thường dễ kiểm soát hơn callback tự nắm giữ DAO, màn hình và logic điều hướng.

**Lỗi 5 — Dùng hàm bậc cao quá mức.** Một hàm nhỏ, được gọi một chỗ với logic đơn giản, chưa chắc cần trừu tượng hóa thành API nhận nhiều lambda. Chỉ tách khi hành vi hoặc sự thay đổi của nó đủ rõ ràng.

## 8. Bài tập tự luyện

**Bài 1 — Hàm mở rộng:** Viết hàm **String.preview(maxLength: Int): String**. Nếu độ dài không vượt giới hạn, trả về chuỗi gốc; nếu dài hơn, trả về phần đầu và dấu **…**, sao cho kết quả không vượt **maxLength** đơn vị độ dài. Yêu cầu **maxLength >= 1**. Thử với **"Jetpack Compose"**, giới hạn **8**.

**Bài 2 — Thống kê:** Viết hàm mở rộng **List<Note>.activeCount(): Int** để đếm số ghi chú chưa lưu trữ bằng **count**. Kiểm tra trên ba phần tử trong ví dụ hoàn chỉnh; kết quả mong đợi là **2**.

**Bài 3 — Kết hợp hai kỹ thuật:** Dùng **select(...)** để lấy danh sách chuỗi xem trước của ghi chú chưa lưu trữ. **predicate** lọc các ghi chú đang hoạt động; **convert** gọi hàm **preview(...)** vừa viết.

**Bài 4 — Thiết kế Android:** Cho biết **onArchive: (Long) -> Unit** trong **NoteList** nên chuyển sự kiện đến thành phần nào nếu ứng dụng dùng ViewModel, repository và Room. Giải thích tại sao hàm **active()** không có nhiệm vụ lưu dữ liệu.

### Gợi ý tự đối chiếu

~~~kotlin
fun String.preview(maxLength: Int): String {
    require(maxLength >= 1) { "maxLength phải >= 1" }
    return if (length <= maxLength) {
        this
    } else {
        take(maxLength - 1) + "…"
    }
}

fun List<Note>.activeCount(): Int =
    count { !it.archived }

// Tiếp tục dùng biến notes trong main của mục 5:
val previews = notes.select(
    predicate = { !it.archived },
    convert = { it.text.preview(8) }
)

check("Jetpack Compose".preview(8) == "Jetpack…")
check(notes.activeCount() == 2)
check(previews.size == 2)
~~~

Lưu ý: đoạn tự đối chiếu cuối dùng **notes** đã khai báo trong **main** của ví dụ trước; hãy đặt các câu lệnh sử dụng **notes** vào trong **main** khi chạy. Trong ứng dụng Android, **NoteList** gửi sự kiện đến ViewModel, rồi ViewModel có thể gọi repository cập nhật Room; khi dữ liệu thay đổi, Flow phát lại danh sách mới và Compose cập nhật giao diện.

## 9. Ghi nhớ để áp dụng vào dự án thật

Hàm mở rộng giúp mô tả những thao tác tự nhiên trên kiểu dữ liệu, còn hàm bậc cao cho phép thay đổi chính sách xử lý bằng cách truyền hành vi. Khi hai kỹ thuật kết hợp, mã Kotlin có thể diễn đạt ngắn gọn các bước chuẩn hóa, lọc và chuyển đổi ghi chú mà vẫn dễ đọc, dễ kiểm thử.

Trong quá trình xây dựng ứng dụng Android, hãy dùng các hàm thuần túy này cho logic lặp lại; để **ViewModel** quản lý trạng thái màn hình, **Flow** chuyển cập nhật dữ liệu, **Room** chịu trách nhiệm lưu trữ, và **WorkManager** xử lý tác vụ nền cần bảo đảm thực hiện. Khi mở rộng sang kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play, việc tách rõ trách nhiệm từ sớm giúp bạn kiểm soát thay đổi và kiểm tra từng tầng thuận tiện hơn.
