# Phân biệt remember với rememberSaveable

Trong một ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, người học có thể nhập từ khóa để tìm bài giảng, mở rộng phần mô tả, chọn tab “Ghi chú”, đổi hướng thiết bị hoặc rời ứng dụng rồi quay lại. Những tương tác này đều liên quan đến **trạng thái giao diện (UI state)**, nhưng không phải trạng thái nào cũng cần tồn tại trong cùng một khoảng thời gian.

Hai API dễ gặp nhất trong Compose là `remember` và `rememberSaveable`. Cả hai giữ giá trị giữa các lần **recomposition** tại cùng vị trí trong cây Compose. Khác biệt chính là `rememberSaveable` còn tích hợp với cơ chế **saved instance state** để lưu/khôi phục những giá trị phù hợp khi Android tái tạo giao diện, chẳng hạn sau thay đổi cấu hình hoặc sau khi hệ thống khôi phục một Activity đã bị hủy tiến trình trong điều kiện có saved state.

Bài học thuộc chương **Trạng thái Compose**, trong lộ trình **xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose**. Việc chọn đúng cách giữ state giúp các màn hình được tổ chức qua ViewModel và luồng dữ liệu hoạt động nhất quán, còn dữ liệu lâu dài vẫn được lưu trong Room, đồng bộ qua WorkManager, kiểm thử trên thiết bị và phát hành phù hợp trên Google Play.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **recomposition** là gì và vì sao biến cục bộ thông thường không đủ để giữ trạng thái UI.
2. Phân biệt vòng đời của `remember` và `rememberSaveable` khi recomposition, xoay màn hình, Activity được tạo lại và tiến trình bị hủy.
3. Chọn nơi giữ trạng thái phù hợp: Compose local state, ViewModel, `SavedStateHandle` hoặc Room.
4. Viết ví dụ đúng với `remember { mutableStateOf(...) }` và `rememberSaveable { mutableStateOf(...) }`.
5. Lưu kiểu dữ liệu tùy chỉnh bằng `Saver` hoặc `listSaver` khi giá trị không có cơ chế lưu mặc định.
6. Áp dụng state hoisting, luồng dữ liệu một chiều, `StateFlow` và `collectAsStateWithLifecycle()`.
7. Kiểm thử khôi phục state và nhận ra những giới hạn quan trọng của saved instance state.

## 2. Vấn đề xuất phát từ recomposition

Compose tạo giao diện bằng những hàm `@Composable`. Khi một trạng thái mà UI đọc thay đổi, Compose có thể gọi lại những phần Composable liên quan để cập nhật màn hình. Quá trình này gọi là **recomposition**.

Một biến cục bộ bình thường không phải cơ chế state của Compose:

~~~kotlin
@Composable
fun CounterIncorrect() {
    var count = 0

    Column {
        Text("Đã nhấn: " + count)
        Button(onClick = { count++ }) {
            Text("Tăng")
        }
    }
}
~~~

Đoạn mã trên có hai vấn đề:

- `count` là biến cục bộ được khởi tạo lại khi hàm được thực thi lại.
- Thay đổi biến này **không được Compose theo dõi như state có thể quan sát**, nên không bảo đảm phát sinh recomposition để cập nhật văn bản.

Dùng state có thể quan sát kết hợp `remember`:

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@Composable
fun CounterRemember() {
    var count by remember { mutableIntStateOf(0) }

    Column {
        Text("Đã nhấn: " + count)
        Button(onClick = { count++ }) {
            Text("Tăng")
        }
    }
}
~~~

Ở đây:

1. `mutableIntStateOf(0)` tạo một trạng thái có thể quan sát.
2. `remember` giữ đối tượng state giữa các lần recomposition khi lời gọi vẫn ở cùng vị trí logic trong composition.
3. Toán tử `by` giúp đọc/ghi trực tiếp `count`; cần import `getValue` và `setValue`.
4. Khi người dùng nhấn nút, thay đổi state khiến phần UI đọc state được cập nhật.

**Chú ý:** `remember` không có nghĩa “ghi vào bộ nhớ vĩnh viễn”. Nó giữ giá trị **trong composition hiện hành**. Nếu composition bị hủy, bản thân `remember` không bảo đảm khôi phục được giá trị đó.

## 3. `remember` giữ state trong composition

Ví dụ một nút mở/đóng phần giải thích:

~~~kotlin
@Composable
fun LessonExplanation(
    title: String,
    explanation: String
) {
    var expanded by remember { mutableStateOf(false) }

    Column {
        Text(title)

        TextButton(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Xem giải thích")
        }

        if (expanded) {
            Text(explanation)
        }
    }
}
~~~

Khi người học mở rộng phần giải thích, một recomposition xảy ra, nhưng `expanded` vẫn là `true`. Nếu `LessonExplanation` ra khỏi composition rồi được thêm trở lại mà không có cơ chế giữ state ở nơi khác, trạng thái này thường được khởi tạo lại bằng `false`.

### 3.1. Đừng nhầm recomposition với tạo lại Activity

Hai tình huống khác nhau:

- **Recomposition:** Compose thực thi lại một số Composable để phản ánh trạng thái mới. Activity có thể vẫn là đối tượng cũ; `remember` thường giữ giá trị khi vị trí gọi được duy trì.
- **Activity recreation:** Android hủy và tạo lại Activity, ví dụ trong nhiều cấu hình ứng dụng khi người dùng xoay thiết bị hoặc thay đổi cấu hình. Composition cũ bị hủy; `remember` đơn lẻ sẽ bắt đầu lại.

Nếu sản phẩm **muốn** phần giải thích tự đóng khi người dùng xoay máy, `remember` là lựa chọn hợp lệ. Nếu muốn giữ phần đang mở sau khi xoay, cân nhắc `rememberSaveable`.

### 3.2. Vị trí lời gọi và khóa quyết định danh tính state

Compose gắn những lời gọi `remember` với danh tính trong cây composition. Khi cùng một Composable được dùng cho dữ liệu khác, state có thể phải được khởi tạo lại:

~~~kotlin
@Composable
fun LessonExplanation(
    lessonId: Long,
    title: String,
    explanation: String
) {
    var expanded by remember(lessonId) {
        mutableStateOf(false)
    }

    Column {
        Text(title)
        TextButton(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Xem giải thích")
        }
        if (expanded) Text(explanation)
    }
}
~~~

Ví dụ trên là **phiên bản thay thế** của hàm trước, không khai báo cả hai hàm có cùng chữ ký tương đương trong một file. `remember(lessonId)` tính lại giá trị khi `lessonId` thay đổi: chuyển từ bài A sang B thì B không thừa hưởng trạng thái mở rộng của A.

**Khóa của `remember` không làm state tồn tại qua Activity recreation.** Nó chỉ kiểm soát thời điểm khởi tạo lại trong composition hiện hành.

## 4. `rememberSaveable`: lưu state nhỏ qua saved instance state

Nếu người học đang điền ô tìm kiếm, xoay điện thoại rồi thấy từ khóa mất hết, trải nghiệm có thể khó chịu. Đổi `remember` thành `rememberSaveable`:

~~~kotlin
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun LessonSearchField() {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { Text("Tìm bài học") }
    )
}
~~~

`rememberSaveable` cũng giữ `query` trong recomposition, đồng thời phối hợp với **saveable state registry** của môi trường Compose. Trên Android, registry thường dùng saved instance state để lưu những giá trị đủ điều kiện khi hệ thống yêu cầu lưu trạng thái.

Nếu Activity được tạo lại và saved state được cung cấp để khôi phục, giá trị `query` có thể trở về đúng nội dung đang nhập. Tương tự, khi hệ thống hủy tiến trình của ứng dụng ở nền rồi tạo lại Activity với saved state hợp lệ, Compose có thể khôi phục phần UI state đó.

Không nên hiểu `rememberSaveable` là một cơ sở dữ liệu tự động:

- Nó **không bảo đảm** sống sót sau khi người dùng chủ động đóng phiên, xóa tác vụ, force-stop hoặc khi Android không còn saved state để khôi phục.
- Nó **không phù hợp** để lưu một tệp ghi chú quan trọng hoặc toàn bộ kết quả truy vấn Room.
- Nó chỉ có tác dụng khi trạng thái còn thuộc phạm vi được saveable state registry quản lý, chẳng hạn một màn hình điều hướng có cơ chế lưu và khôi phục đúng.
- Các kiểu dữ liệu tùy chỉnh có thể cần `Saver` để chuyển thành giá trị lưu được.

## 5. So sánh theo từng tình huống vòng đời

| Tình huống | `remember` | `rememberSaveable` | Lưu ý |
|---|---|---|---|
| Composable recomposition nhưng vẫn ở cùng vị trí | Giữ giá trị | Giữ giá trị | Cả hai đều phù hợp |
| State thay đổi qua nhấn nút hoặc nhập văn bản | Có thể phát recomposition nếu dùng observable state | Tương tự | `remember`/`rememberSaveable` không tự làm biến thường thành observable |
| Composable ra khỏi composition và bị thêm lại | Thường khởi tạo lại | Không mặc nhiên giữ được | Cần cơ chế saveable state holder/điều hướng nếu muốn giữ ngoài composition |
| Activity tạo lại do thay đổi cấu hình | Khởi tạo lại | Có thể khôi phục | Điều kiện có saved state và giá trị lưu được |
| Hệ thống hủy tiến trình ở nền, sau đó khôi phục Activity | Khởi tạo lại | Có thể khôi phục | Saved instance state phải được Android cung cấp khi quay lại |
| Người dùng force-stop hoặc xóa dữ liệu ứng dụng | Không bảo đảm | Không bảo đảm | Dữ liệu lâu dài phải lưu riêng |
| Mở lại ứng dụng sau một phiên đã kết thúc | Không bảo đảm | Không bảo đảm | Room/DataStore phù hợp hơn khi cần tồn tại lâu dài |
| Dữ liệu ghi chú cần đồng bộ máy chủ | Không phù hợp | Không phù hợp làm nguồn sự thật | Dùng Room + WorkManager và tầng repository |

Từ bảng trên, **`rememberSaveable` có phạm vi khôi phục rộng hơn `remember`**, nhưng không biến mọi dữ liệu của màn hình thành dữ liệu bền vững.

### 5.1. Một ví dụ cụ thể sau khi xoay màn hình

Giả sử cả hai counter đều đang có giá trị 7:

~~~kotlin
@Composable
fun TwoCounters() {
    var temporary by remember { mutableIntStateOf(0) }
    var saveable by rememberSaveable { mutableIntStateOf(0) }

    Column {
        Text("remember: " + temporary)
        Text("rememberSaveable: " + saveable)

        Button(onClick = { temporary++ }) {
            Text("Tăng temporary")
        }
        Button(onClick = { saveable++ }) {
            Text("Tăng saveable")
        }
    }
}
~~~

Sau **một lần recomposition thông thường**, cả hai vẫn là 7. Sau **Activity recreation có lưu/khôi phục saved state**, `temporary` thường quay về 0 còn `saveable` trở về 7.

Các kết quả được mô tả theo **điều kiện cụ thể**; nếu hệ thống không lưu state hay composable không được khôi phục dưới cùng danh tính phù hợp, không được khẳng định `rememberSaveable` chắc chắn sẽ giữ giá trị.

## 6. Khi nào chọn từng API?

Đừng chọn API chỉ dựa trên việc code có một dòng hay hai dòng. Hãy trả lời: *Người dùng có kỳ vọng giá trị còn ở đó sau khi Android tạo lại màn hình không?* Và *nếu dữ liệu bị mất hẳn, tác vụ nghiệp vụ có bị ảnh hưởng không?*

| Trạng thái | Gợi ý nơi lưu | Vì sao |
|---|---|---|
| Tooltip đang hiển thị tạm thời | `remember` | Có thể đóng khi tạo lại màn hình |
| Hiệu ứng nhấn, animation cục bộ thoáng qua | `remember` hoặc API animation riêng | Không cần ghi vào saved instance state |
| Tab đang chọn trong một màn hình | `rememberSaveable` | Khôi phục vị trí người dùng đang xem |
| Từ khóa tìm bài học, bộ lọc checkbox | `rememberSaveable` hoặc ViewModel + `SavedStateHandle` | Dữ liệu UI nhỏ, người dùng kỳ vọng được giữ |
| Vị trí cuộn danh sách | API scroll state có saver tích hợp | Trải nghiệm trở lại đúng vị trí |
| Có đang mở một hộp thoại xác nhận? | Tùy nghiệp vụ: `remember` hoặc `rememberSaveable` | Cần quyết định mong muốn sau tạo lại màn hình |
| Danh sách bài học tải từ máy chủ | Repository/Room, ViewModel phát state | Tải lại hoặc lấy dữ liệu cục bộ, không sao chép list lớn vào Bundle |
| Nội dung ghi chú đã chỉnh sửa cần được bảo toàn | Room (hoặc lưu bền vững khác) | Không phụ thuộc saved instance state |
| Cờ `pendingSync` của dữ liệu offline | Room | Cần tồn tại khi WorkManager chạy lại |
| Cài đặt người dùng, ví dụ theme lựa chọn | DataStore hoặc lưu trữ phù hợp | Phải sống qua nhiều lần mở ứng dụng |

**Quy tắc quyết định nhanh:** giá trị thoáng qua ở UI thì bắt đầu từ `remember`; trạng thái UI nhỏ nên khôi phục khi Activity được tạo lại thì dùng `rememberSaveable`; dữ liệu nghiệp vụ hoặc thông tin phải tồn tại ổn định qua các phiên cần lưu ở tầng dữ liệu.

## 7. `rememberSaveable` lưu được những kiểu nào?

Trên Android, cơ chế saved state thường dựa trên những giá trị có thể đưa vào `Bundle`: các kiểu nguyên thủy, `String` và một số kiểu/đối tượng có cơ chế hỗ trợ phù hợp, chẳng hạn `Parcelable`. Compose cung cấp các `Saver` mặc định cho một số lớp state và UI.

Ví dụ các giá trị đơn giản:

~~~kotlin
@Composable
fun ReaderPreferences() {
    var selectedTab by rememberSaveable {
        mutableIntStateOf(0)
    }

    var showDownloadedOnly by rememberSaveable {
        mutableStateOf(false)
    }

    var searchText by rememberSaveable {
        mutableStateOf("")
    }

    // Dùng các state trên để điều khiển tab, checkbox và TextField.
}
~~~

Đoạn này là ví dụ state, chưa tạo đầy đủ giao diện. Với một lớp domain tùy chỉnh, đừng giả định Compose biết cách lưu và khôi phục toàn bộ đối tượng, đặc biệt khi lớp có đối tượng repository, file handle, callback, coroutine scope hay cấu trúc lồng nhau.

**`rememberSaveable` không phải công cụ serialize mọi object.** Dữ liệu cần lưu phải được diễn đạt qua các kiểu mà cơ chế lưu hỗ trợ; với kiểu tùy chỉnh, dùng `Saver` hoặc một phương thức phù hợp.

### 7.1. Lưu một kiểu tùy chỉnh bằng `listSaver`

Giả sử màn hình ghi chú có hai giá trị nhỏ: từ khóa và cờ “Chỉ ghi chú ghim”:

~~~kotlin
data class NotesFilterDraft(
    val query: String = "",
    val pinnedOnly: Boolean = false
)
~~~

Nếu muốn giữ chúng trong cùng một đối tượng state, tạo saver:

~~~kotlin
import androidx.compose.runtime.saveable.listSaver

val NotesFilterDraftSaver = listSaver<NotesFilterDraft, Any>(
    save = { filter ->
        listOf(filter.query, filter.pinnedOnly)
    },
    restore = { saved ->
        NotesFilterDraft(
            query = saved[0] as String,
            pinnedOnly = saved[1] as Boolean
        )
    }
)
~~~

Hai giá trị `String` và `Boolean` đều phù hợp với cơ chế lưu thông dụng. Thứ tự trong `save` phải khớp với thứ tự đọc ở `restore`. Trong dự án phức tạp, nên cân nhắc thay đổi cấu trúc schema và cách xử lý dữ liệu khôi phục không đúng định dạng.

Dùng saver đó với một `MutableState` của kiểu tùy chỉnh:

~~~kotlin
@Composable
fun NotesFilterControls() {
    var filter by rememberSaveable(
        stateSaver = NotesFilterDraftSaver
    ) {
        mutableStateOf(NotesFilterDraft())
    }

    Column {
        OutlinedTextField(
            value = filter.query,
            onValueChange = { typed ->
                filter = filter.copy(query = typed)
            },
            label = { Text("Tìm ghi chú") }
        )

        Row {
            Text("Chỉ mục ghim")
            Switch(
                checked = filter.pinnedOnly,
                onCheckedChange = { enabled ->
                    filter = filter.copy(pinnedOnly = enabled)
                }
            )
        }
    }
}
~~~

Ví dụ cần các import Compose tương ứng. Nếu muốn đặt một saver cho **giá trị state** thay vì toàn bộ `MutableState`, tham số `stateSaver` như trên là cách thể hiện rõ ý định với overload dành cho `MutableState<T>`.

### 7.2. `Saver` và `Parcelize` không cần dùng mọi nơi

Nếu state chỉ gồm một `String` và một `Boolean`, dùng hai lời gọi `rememberSaveable` có thể ngắn và dễ bảo trì hơn một saver riêng. `Saver` đặc biệt có ích khi cần giữ một cấu trúc UI state nhất quán, hoặc chuyển một đối tượng sang biểu diễn đơn giản hơn để khôi phục.

Một lớp triển khai `Parcelable` cũng có thể lưu được trong cơ chế Android phù hợp, nhưng không nên đưa annotation/serialization vào mọi model domain chỉ để phục vụ một màn hình. Đừng lưu tham chiếu repository, coroutine `Job` hay những đối tượng chứa context vào saved state.

## 8. `rememberSaveable` không phù hợp cho dữ liệu lớn

Trên Android, saved instance state được chuyển qua cơ chế của hệ thống và có giới hạn dung lượng; dung lượng này còn được chia sẻ với các thành phần khác trong Activity. Ghi toàn bộ danh sách hàng nghìn bài học hoặc ảnh bitmap lớn vào đó có thể gây vấn đề hiệu năng và lỗi như `TransactionTooLargeException`.

Tránh ví dụ:

~~~kotlin
// Không nên: danh sách lớn được đưa vào cơ chế saveable state.
var allLessons by rememberSaveable {
    mutableStateOf(listOf<Lesson>())
}
~~~

Ngay cả khi cấu trúc `Lesson` có thể serialize bằng một cách nào đó, dữ liệu mạng lớn vẫn nên được tải lại hoặc đọc từ Room. `rememberSaveable` chỉ cần giữ **tham số UI nhỏ** như `selectedLessonId`, `query` hoặc `selectedTab`; repository xác định nội dung thực tế dựa trên những tham số này.

### 8.1. Lưu khóa rồi khôi phục nội dung

Giả sử người học đã mở bài có ID 42:

~~~kotlin
@Composable
fun LessonChooser(
    onSelectLesson: (Long) -> Unit
) {
    var selectedLessonId by rememberSaveable {
        mutableStateOf<Long?>(null)
    }

    Button(
        onClick = {
            selectedLessonId = 42L
            onSelectLesson(42L)
        }
    ) {
        Text("Mở bài minh họa")
    }
}
~~~

Ở đây ví dụ chỉ lưu một ID nhỏ; logic điều hướng và khôi phục nội dung phải được kết nối với ID đó trong kiến trúc thực tế. Nếu đã dùng Navigation Compose, ID của bài học có thể được chứa trong **route arguments** hoặc `SavedStateHandle`, tránh lưu một bản thứ hai không cần thiết trong Compose.

Nếu dữ liệu là **bản nháp chưa gửi có giá trị đối với người dùng**, chỉ lưu vào saved state có thể chưa đủ. Nên có cơ chế lưu nháp bền vững vào Room, độc lập với việc Android có gửi callback lưu trạng thái hay không.

## 9. State hoisting: ai thực sự sở hữu trạng thái?

Trong Compose, **state hoisting** nghĩa là chuyển state lên cấp phù hợp để nhiều Composable có thể đọc và thay đổi nhất quán. Thay vì mỗi Composable con tự tạo bản `query` riêng, cha có thể giữ giá trị và truyền `value`/`onValueChange` xuống:

~~~kotlin
@Composable
fun SearchTextInput(
    query: String,
    onQueryChange: (String) -> Unit
) {
    OutlinedTextField(
        value = query,
        onValueChange = onQueryChange,
        label = { Text("Tìm bài") }
    )
}
~~~

Một cha dùng state nhỏ được lưu qua saved state:

~~~kotlin
@Composable
fun LessonSearchSection() {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    Column {
        SearchTextInput(
            query = query,
            onQueryChange = { query = it }
        )

        Text("Từ khóa hiện tại: " + query)
    }
}
~~~

Cách này tạo **một nguồn sự thật** cho ô nhập và văn bản phản chiếu. Khi có Composable khác cần biết từ khóa, cha tiếp tục truyền giá trị hoặc nâng state lên cao hơn.

Không phải mọi state đều phải đưa vào ViewModel. Nếu state chỉ liên quan một ô nhập nhỏ, không ảnh hưởng nghiệp vụ và không cần các màn hình khác sử dụng, `rememberSaveable` ngay tại cha gần nhất thường là đủ.

### 9.1. Khi nào đưa state lên ViewModel?

Chọn ViewModel khi trạng thái cần:

- Kết hợp nhiều nguồn dữ liệu và quy tắc nghiệp vụ.
- Điều phối repository, tải ghi chú, lọc danh sách bằng Flow.
- Được nhiều thành phần trên màn hình dùng chung.
- Trải qua tác vụ bất đồng bộ có cancellation và cập nhật trạng thái.
- Có trách nhiệm rõ ràng vượt ra ngoài một control UI.

**ViewModel tồn tại qua những thay đổi cấu hình thông thường**, nhưng **không tự tồn tại sau khi tiến trình ứng dụng bị hủy**. Khi cần khôi phục tham số UI nhỏ sau process recreation, dùng `SavedStateHandle` trong ViewModel; với dữ liệu thực tế, đọc lại từ Room hoặc nguồn bền vững.

## 10. `rememberSaveable` và `SavedStateHandle` khác nhau thế nào?

Cả hai đều có thể làm việc với cơ chế saved state trên Android, nhưng khác nơi sở hữu và cách sử dụng.

| Tiêu chí | `rememberSaveable` | `SavedStateHandle` |
|---|---|---|
| Nơi sử dụng chủ yếu | Hàm `@Composable` hoặc state holder của Compose | ViewModel |
| Phạm vi sở hữu | State của một phần composition/destination | State của ViewModel |
| Loại dữ liệu phù hợp | State UI nhỏ: tab, nhập tạm, trạng thái mở rộng | Tham số nhỏ điều khiển UI và truy vấn nghiệp vụ |
| Cách cập nhật UI | Compose quan sát `MutableState` | Có thể dùng `StateFlow` từ `getStateFlow` |
| Khôi phục sau Activity/process recreation | Dựa trên saved state registry | Dựa trên saved state của ViewModel owner |
| Thay thế Room không? | Không | Không |
| Có cần cả hai cho cùng một giá trị? | Thường không | Tránh hai nguồn sự thật cạnh tranh |

### 10.1. Ví dụ ViewModel lưu từ khóa với SavedStateHandle

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class NotesViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    val query: StateFlow<String> =
        savedStateHandle.getStateFlow(
            key = "notes_query",
            initialValue = ""
        )

    fun onQueryChanged(value: String) {
        savedStateHandle["notes_query"] = value
    }
}
~~~

Compose lấy state và chuyển sự kiện:

~~~kotlin
@Composable
fun NotesSearchRoute(viewModel: NotesViewModel) {
    val query by viewModel.query.collectAsStateWithLifecycle()

    SearchTextInput(
        query = query,
        onQueryChange = viewModel::onQueryChanged
    )
}
~~~

Với thiết kế này, **ViewModel là chủ sở hữu từ khóa**. Không tạo thêm một biến `rememberSaveable { mutableStateOf("") }` cho cùng một từ khóa ở UI, vì hai bản sao có thể không đồng bộ với nhau.

Đoạn mã cần các import AndroidX lifecycle-compose, Compose runtime và cách khởi tạo ViewModel tương ứng. `SavedStateHandle` vẫn lưu dữ liệu nhỏ qua cơ chế saved state, không phải database. Nếu từ khóa phải nhớ lại sau khi người dùng chủ động đóng ứng dụng và mở phiên mới, hãy cân nhắc DataStore hay cơ chế lưu bền vững thích hợp.

### 10.2. Kết hợp với Room và StateFlow

Một ứng dụng học tập có thể giữ ghi chú ở Room và từ khóa trong `SavedStateHandle`:

~~~kotlin
data class NotesUiState(
    val query: String = "",
    val visibleTitles: List<String> = emptyList()
)

interface NotesRepository {
    fun observeTitles(): Flow<List<String>>
}
~~~

~~~kotlin
class NotesViewModel(
    savedStateHandle: SavedStateHandle,
    repository: NotesRepository
) : ViewModel() {

    private val query = savedStateHandle.getStateFlow(
        "notes_query",
        ""
    )

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeTitles(),
            query
        ) { titles, term ->
            NotesUiState(
                query = term,
                visibleTitles = titles.filter { title ->
                    title.contains(term, ignoreCase = true)
                }
            )
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = NotesUiState()
        )

    fun onQueryChanged(value: String) {
        savedStateHandle["notes_query"] = value
    }
}
~~~

Các lớp ViewModel cùng tên ở mục 10.1 và 10.2 là **hai phiên bản minh họa khác nhau**; chọn một cách triển khai nếu đưa vào dự án. Đoạn ví dụ cần import coroutines Flow, ViewModel và định nghĩa cụ thể của repository. Mục đích là cho thấy state **có thể khôi phục** (từ khóa) và dữ liệu **bền vững** (Room) được kết hợp trong một `UiState`; `StateFlow` chỉ cung cấp trạng thái hiện tại cho Compose.

Nếu Worker đồng bộ dữ liệu ghi chú khi mất mạng và ghi kết quả vào Room, Flow từ repository sẽ phát giá trị tương ứng. UI được vẽ lại mà không cần lưu toàn bộ danh sách ghi chú bằng `rememberSaveable`.

## 11. Tình huống navigation và composable rời khỏi composition

Một nhầm lẫn khác là cho rằng mọi `rememberSaveable` sẽ giữ giá trị vô thời hạn khi rời màn hình.

Khi một Composable rời composition, state tại vị trí đó có thể bị quên. Nếu Navigation Compose đang quản lý destination và back stack với cơ chế giữ saved state phù hợp, việc quay về một destination còn trong back stack có thể khôi phục state saveable của destination ấy. Nhưng nếu destination đã bị **pop khỏi back stack** hoặc bị loại bỏ mà không được giữ trạng thái, không nên kỳ vọng `rememberSaveable` vẫn còn.

Ví dụ màn hình danh sách bài học:

~~~kotlin
@Composable
fun LessonsTabScreen() {
    var selectedTab by rememberSaveable {
        mutableIntStateOf(0)
    }

    TabRow(selectedTabIndex = selectedTab) {
        listOf("Tất cả", "Đã tải").forEachIndexed { index, name ->
            Tab(
                selected = selectedTab == index,
                onClick = { selectedTab = index },
                text = { Text(name) }
            )
        }
    }
}
~~~

Nếu màn hình được khôi phục trong back stack có lưu state, tab đã chọn có thể được giữ. Nếu mở một bản mới của destination với identity khác, tab mặc định 0 là hành vi hợp lý.

### 11.1. State của item trong danh sách động

Khi mỗi thẻ bài có trạng thái `expanded`, danh sách thay đổi thứ tự hoặc chèn phần tử có thể làm state gắn nhầm với item nếu danh tính không ổn định.

~~~kotlin
@Composable
fun LessonList(lessons: List<Lesson>) {
    LazyColumn {
        items(
            items = lessons,
            key = { lesson -> lesson.id }
        ) { lesson ->
            LessonRow(lesson)
        }
    }
}

@Composable
fun LessonRow(lesson: Lesson) {
    var expanded by rememberSaveable {
        mutableStateOf(false)
    }

    Column {
        TextButton(onClick = { expanded = !expanded }) {
            Text(lesson.title)
        }
        if (expanded) {
            Text(lesson.summary)
        }
    }
}
~~~

Đoạn trên giả định `Lesson(id, title, summary)` có ID duy nhất và ổn định trong danh sách; cần import Compose LazyColumn và `items`. Khóa ở `items(key = ...)` giúp Compose liên kết state với item khi dữ liệu đổi thứ tự, và hỗ trợ cơ chế lưu/khôi phục của Lazy list. Khi danh sách thuộc nhiều tài khoản, khóa phải không gây lẫn item giữa các tài khoản nếu UI cũ còn được giữ.

Không dùng vị trí trong danh sách làm khóa khi thứ tự có thể thay đổi. Đồng thời, không nên mặc định rằng state của item đã bị loại khỏi danh sách mãi mãi vẫn được giữ vô hạn.

### 11.2. `rememberSaveableStateHolder` là công cụ nâng cao

Khi tự xây dựng một UI thay đổi giữa các màn hình mà không dùng Navigation Compose, `rememberSaveableStateHolder` có thể giúp quản lý saveable state của những nội dung được thay ra khỏi composition theo key. Đây là một cơ chế riêng cần quản lý danh tính và xóa state khi không dùng nữa.

Trong phần lớn ứng dụng có Navigation Compose, hãy tận dụng hệ thống quản lý destination/back stack sẵn có trước khi tự tạo state holder. Không nên đưa công cụ nâng cao vào màn hình chỉ có một ô tìm kiếm.

## 12. Ảnh hưởng của cấu hình thiết bị và nhiều cửa sổ

Trên Android, thay đổi hướng thiết bị, chế độ giao diện sáng/tối, ngôn ngữ hoặc các cấu hình khác có thể làm Activity tạo lại, tùy cấu hình manifest và kiến trúc. Khi Compose được khôi phục, `rememberSaveable` có thể giúp giữ các lựa chọn UI mà người dùng đã thực hiện.

Tuy nhiên, **kích thước cửa sổ hiện tại** và các giá trị suy ra từ cấu hình không nhất thiết nên lưu bằng `rememberSaveable`. Ví dụ chiều rộng vùng hiển thị cần được đọc lại từ môi trường/window measurement sau khi đổi cấu hình; lưu con số cũ có thể khiến bố cục sai ở cửa sổ mới.

| Giá trị | Cách quản lý thường phù hợp |
|---|---|
| Chế độ sáng/tối của hệ thống | Đọc trạng thái theme/configuration hiện tại |
| Chiều rộng cửa sổ | Đọc API kích thước cửa sổ trong Compose |
| Tab người dùng vừa chọn | `rememberSaveable` hoặc ViewModel |
| Vị trí cuộn | Scroll state và saver phù hợp |
| Bài học đã tải offline | Room/file storage |
| Tham số filter tìm kiếm | `rememberSaveable` hoặc `SavedStateHandle` |

Nếu màn hình có bố cục một cột ở điện thoại và hai cột trên thiết bị gập, state người dùng như “đang xem bài nào” có thể cần giữ qua chuyển đổi bố cục, còn quyết định một hay hai cột phải lấy từ không gian hiện tại. Không dùng `rememberSaveable` để đóng băng kết quả phân loại màn hình.

## 13. Hiệu năng và những điều không nên lưu

### 13.1. `remember` cũng có thể dùng để ghi nhớ phép tính

Ngoài state thay đổi bởi người dùng, `remember` còn hữu ích để cache một giá trị được tính từ đầu vào:

~~~kotlin
@Composable
fun LessonStats(
    scores: List<Int>
) {
    val average = remember(scores) {
        if (scores.isEmpty()) 0.0 else scores.average()
    }

    Text("Điểm trung bình: " + average)
}
~~~

`remember(scores)` tính lại khi khóa `scores` thay đổi theo so sánh khóa mà Compose áp dụng. Điều này khác mục tiêu của `rememberSaveable`: **điểm trung bình là giá trị có thể suy ra từ danh sách**, không cần lưu nó vào saved instance state chỉ để né tính toán lại.

Với danh sách lớn hoặc nguồn mutable có thay đổi tại chỗ mà không đổi danh tính theo cách Compose theo dõi, cần thiết kế dữ liệu bất biến và cập nhật state đúng cách để đảm bảo kết quả không bị cũ.

### 13.2. Không lưu đối tượng gắn với tài nguyên hệ thống

Không nên lưu trong `rememberSaveable`:

- `Context`, `Activity`, `ViewModel`, DAO hoặc repository.
- `CoroutineScope`, `Job`, HTTP client, socket hoặc stream đang mở.
- Bitmap lớn, danh sách dữ liệu nhiều megabyte, toàn bộ response API.
- Token hoặc thông tin nhạy cảm chưa được xem xét theo chính sách bảo mật.
- Trạng thái có thể tính lại trực tiếp từ `StateFlow` hoặc Room.

Một số giá trị có thể đặt trong `remember` như một đối tượng helper gắn với composition và được dọn theo vòng đời phù hợp; điều đó cũng không có nghĩa chúng được phép sống mãi hoặc tự được quản lý tài nguyên. Dùng `DisposableEffect` hoặc cơ chế vòng đời đúng với resource cần mở/đóng.

### 13.3. Lưu quá nhiều state nhỏ cũng có chi phí

Mỗi field saveable không nhất thiết lớn, nhưng hàng nghìn thành phần cùng lưu state có thể làm phình dữ liệu saved instance state và tăng chi phí khôi phục. Chỉ lưu phần trạng thái **thực sự cần được khôi phục**.

Với form lớn, cân nhắc giữ bản nháp ở ViewModel và lưu bền vững theo chính sách nghiệp vụ. Đừng dựa hoàn toàn vào saved state cho nội dung mà người học đã dành nhiều thời gian nhập.

## 14. Lỗi thường gặp và cách khắc phục

### 14.1. Tưởng `remember` giữ state qua xoay màn hình

~~~kotlin
var query by remember { mutableStateOf("") }
~~~

Giá trị có thể bị reset khi Activity tạo lại. Nếu trải nghiệm cần giữ từ khóa, dùng `rememberSaveable` hoặc chuyển state lên ViewModel/`SavedStateHandle` theo trách nhiệm.

### 14.2. Dùng `rememberSaveable` cho mọi thứ

Lưu cả danh sách Room, response mạng, bitmap hoặc đối tượng context không phải cách dùng phù hợp. Chỉ lưu state UI nhỏ và dữ liệu có thể khôi phục theo cơ chế lưu được.

### 14.3. Cho rằng `rememberSaveable` thay thế `Room`

Người học ghi chú dài rồi bấm “Lưu”. Nếu không có bước ghi vào lưu trữ bền vững, việc lưu tạm qua saved state không bảo đảm ghi chú còn sau mọi tình huống ứng dụng bị kết thúc. Ghi vào Room khi nghiệp vụ xác nhận lưu; WorkManager có thể đồng bộ sau khi có mạng.

### 14.4. Tạo hai bản sao state cạnh tranh

~~~kotlin
var localQuery by rememberSaveable { mutableStateOf("") }
val viewModelQuery by viewModel.query.collectAsStateWithLifecycle()
~~~

Nếu cả hai đều được dùng như nguồn sự thật cho cùng ô nhập mà không có quy tắc đồng bộ, UI có thể hiển thị giá trị này nhưng tìm kiếm theo giá trị khác. Chọn một owner: Compose giữ query và truyền cho ViewModel, hoặc ViewModel giữ query và Compose chỉ hiển thị.

### 14.5. Quên khóa của một item trong danh sách thay đổi

Khi nhiều `LessonRow` được render theo vị trí và danh sách được sắp xếp lại, trạng thái mở rộng có thể gắn nhầm với bài khác. Dùng khóa item ổn định trong `LazyColumn` và đảm bảo dữ liệu có định danh phù hợp.

### 14.6. Nhầm recomposition với việc gọi lại tất cả logic bất đồng bộ

Composable có thể chạy lại nhiều lần. Không nên gọi API mạng hoặc ghi Room trực tiếp trong thân Composable rồi giả định `rememberSaveable` sẽ ngăn tác vụ lặp. Dùng ViewModel, `LaunchedEffect` với key và lifecycle thích hợp, hoặc repository/WorkManager cho công việc cần bền vững.

### 14.7. Tin rằng saved state luôn sống qua process death

Khôi phục phụ thuộc việc hệ thống đã lưu state và đang tái tạo cùng Activity/destination với registry hợp lệ. Force-stop, người dùng hoàn tất task hoặc các trường hợp không có saved state không có hợp đồng khôi phục giống nhau. Chỉ lưu dữ liệu quan trọng trong Room/DataStore mới đáp ứng yêu cầu tồn tại giữa các phiên.

### 14.8. Dùng một kiểu tùy chỉnh chưa có Saver

~~~kotlin
data class ReaderDraft(
    val selectedLessonId: Long,
    val fontScale: Float
)

// Tùy phiên bản/cơ chế lưu, đối tượng này không có saver mặc định.
// Hãy cung cấp Saver hoặc lưu từng thành phần tương thích.
~~~

Dùng `rememberSaveable` cho một data class tùy chỉnh mà không bảo đảm nó saveable có thể gây lỗi ở thời điểm lưu. Khi chỉ có hai field đơn giản, lưu riêng `Long` và `Float` là phương án rõ ràng; khi muốn một object thống nhất, cung cấp saver thích hợp.

## 15. Kiểm thử: chứng minh state khôi phục như mong muốn

Không nên chỉ bấm nút rồi thấy văn bản đổi: trường hợp đó mới chứng minh observable state và recomposition hoạt động. Cần kiểm tra **khôi phục state**.

### 15.1. Ma trận kiểm thử

| Tình huống | Thao tác | Kỳ vọng |
|---|---|---|
| Recomposition | Nhấn “Tăng” nhiều lần | Cả `remember` và `rememberSaveable` giữ giá trị |
| Activity recreation | Nhập từ khóa rồi xoay thiết bị | `rememberSaveable` khôi phục khi có saved state |
| Thay đổi cấu hình UI | Đổi font scale, ngôn ngữ hoặc dark mode trong điều kiện gây recreation | Trạng thái phù hợp vẫn giữ; giao diện lấy cấu hình mới |
| Khôi phục do hệ thống | App ra nền, hệ thống hủy tiến trình và tái tạo có saved state | State saveable có thể được khôi phục |
| App bị force-stop/phiên đã kết thúc | Mở lại từ đầu | Không dựa vào saved state cho dữ liệu quan trọng |
| Chuyển bài A → B | Thay `lessonId` của Composable | State có khóa theo bài không lẫn từ A sang B |
| Sắp xếp lại danh sách | Chèn/đổi thứ tự bài | State item theo stable key |
| Nội dung dài | Nhập bản nháp dài và thử lưu/khôi phục | Draft quan trọng được lưu bền vững; tránh quá nhiều Bundle state |
| Đổi tài khoản | Đăng xuất A, vào B | State cục bộ và ghi chú không bị lẫn giữa các tài khoản |
| Mất mạng | Chỉnh sửa ghi chú và tắt mạng | Nội dung đã lưu vẫn ở Room; WorkManager xử lý đồng bộ sau |

### 15.2. Dùng StateRestorationTester cho Compose UI test

Compose Test cung cấp `StateRestorationTester` để mô phỏng quá trình lưu rồi khôi phục state của thành phần được kiểm thử:

~~~kotlin
@get:Rule
val composeRule = createComposeRule()

@Test
fun searchQuerySurvivesSavedStateRestoration() {
    val restorationTester = StateRestorationTester(composeRule)

    restorationTester.setContent {
        var query by rememberSaveable {
            mutableStateOf("")
        }

        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            modifier = Modifier.testTag("lesson_query")
        )
    }

    composeRule.onNodeWithTag("lesson_query")
        .performTextInput("Coroutine")

    restorationTester.emulateSavedInstanceStateRestore()

    composeRule.onNodeWithTag("lesson_query")
        .assertTextContains("Coroutine")
}
~~~

Đây là ví dụ instrumentation/Compose UI test; cần các import và dependencies tương ứng của Compose UI Test, JUnit, `StateRestorationTester` và AndroidX. Kiểm thử giả lập lưu/khôi phục state trong composition; nó **không thay thế** việc kiểm tra Activity recreation/process recreation thật trên thiết bị.

### 15.3. Kiểm thử Activity tạo lại

Trong instrumentation test, có thể dùng `ActivityScenario.recreate()` hoặc thao tác xoay trên emulator/máy thật để quan sát state. Đối với điều kiện process recreation, cần một kế hoạch test phù hợp với hệ điều hành và công cụ phát triển; bật “Don't keep activities” có thể giúp lộ các lỗi vòng đời nhưng không tương đương mọi tình huống hệ thống hủy tiến trình.

Khi đo trên thiết bị, nên xác nhận riêng:

- UI có khôi phục từ khóa/tab/scroll theo đúng yêu cầu không?
- Dữ liệu đã lưu trong Room còn nguyên không?
- Có thao tác tải lại mạng/ghi dữ liệu bị gọi lặp ngoài ý muốn không?
- Tài khoản hiện tại có bị lẫn state từ tài khoản cũ không?
- Sau khi khôi phục, kích thước cửa sổ và resource locale/theme có được tính lại chính xác không?

## 16. Ví dụ tổng hợp: màn hình ghi chú của người học

**Yêu cầu:** ứng dụng học tập có ô tìm kiếm, danh sách ghi chú của tài khoản hiện tại và một panel lọc ghim. Người dùng có thể mất mạng, xoay màn hình hoặc mở ứng dụng lại sau khi hệ thống tái tạo Activity. Ghi chú và trạng thái đồng bộ được lưu trong Room, một Worker gửi thay đổi khi đủ điều kiện.

Một thiết kế cân đối:

~~~mermaid
flowchart TD
    UI["Jetpack Compose"] --> State["Bộ lọc/tùy chọn UI nhỏ"]
    State --> Owner{"State thuộc về ai?"}
    Owner -->|Chỉ UI cục bộ| Saveable["rememberSaveable"]
    Owner -->|ViewModel cần để lọc dữ liệu| Handle["SavedStateHandle + StateFlow"]
    Handle --> Repo["Repository + Room"]
    Repo --> VM["ViewModel UiState"]
    VM --> UI
    Worker["WorkManager đồng bộ nền"] --> Repo
    Saveable --> UI
~~~

Cách tổ chức cụ thể:

1. Ghi chú và cờ `pendingSync` được lưu trong Room theo tài khoản.
2. ViewModel quan sát ghi chú từ repository qua `Flow` và công khai `StateFlow<UiState>`.
3. Nếu từ khóa lọc cần sử dụng ở nhiều nguồn và nằm trong logic ViewModel, lưu nó trong `SavedStateHandle`.
4. Nếu một panel chỉ có trạng thái đang mở/đóng ở UI, dùng `remember` hoặc `rememberSaveable` tùy yêu cầu khôi phục.
5. Compose dùng `collectAsStateWithLifecycle()` để vẽ danh sách, lỗi, trạng thái rỗng và nhãn đồng bộ.
6. WorkManager gửi dữ liệu chờ khi có mạng; sau khi nhận xác nhận server thì cập nhật Room. UI theo dõi thay đổi Room, không dùng saved state làm hàng đợi công việc.
7. Khi đổi tài khoản, nguồn ghi chú phải được chuyển đúng chủ sở hữu, và state cá nhân cần được reset/khôi phục theo chính sách phiên.

### 16.1. Tại sao không chỉ dùng `rememberSaveable` cho mọi state?

Nếu toàn bộ danh sách ghi chú được lưu trong saved state, hệ thống phải ghi/khôi phục dữ liệu lớn, trong khi Room đã có bản dữ liệu ổn định. Bên cạnh đó, một ghi chú mới từ WorkManager sẽ không tự thay đổi danh sách đã lưu trữ như một snapshot trong `rememberSaveable`. Sử dụng Room làm nguồn sự thật cho ghi chú giúp UI phản ánh cả thay đổi cục bộ và nền.

### 16.2. Vị trí cuộn nên được giải quyết thế nào?

Với `LazyColumn`:

~~~kotlin
@Composable
fun LessonsList(lessons: List<Lesson>) {
    val listState = rememberLazyListState()

    LazyColumn(state = listState) {
        items(
            items = lessons,
            key = { lesson -> lesson.id }
        ) { lesson ->
            Text(lesson.title)
        }
    }
}
~~~

`rememberLazyListState()` sử dụng cơ chế lưu/khôi phục phù hợp cho trạng thái `LazyListState`. Không cần tự tạo `rememberSaveable` chứa toàn bộ các item chỉ để ghi nhớ vị trí cuộn. Khi nội dung thay đổi mạnh, ví dụ danh sách được lọc theo tài khoản khác, sản phẩm có thể cần chủ động đặt lại vị trí cuộn theo UX và ranh giới dữ liệu.

## 17. Bài thực hành: chọn đúng nơi lưu state

**Bối cảnh giả định.** Bạn đang viết ứng dụng Android bằng Kotlin và Jetpack Compose cho người học đọc bài, ghi chú và tải tài liệu. Màn hình “Bài học của tôi” có:

- Một ô tìm kiếm `query`.
- Một tab được chọn `selectedTab`.
- Một bảng trợ giúp có thể mở/đóng `showHelp`.
- Danh sách bài học lấy từ Room `lessons`.
- Bản nháp ghi chú chưa gửi `draft` mà người học có thể nhập nhiều đoạn dài.
- Trạng thái đang đồng bộ `syncStatus` từ WorkManager/repository.

Người học muốn sau khi xoay thiết bị vẫn thấy từ khóa, tab đang chọn và những gì đã nhập. Nếu ứng dụng bị hệ thống hủy tiến trình hoặc người dùng chủ động đóng ứng dụng, **bản nháp quan trọng không được mất**. Danh sách bài phải cập nhật khi Room thay đổi.

**Yêu cầu:**

1. Phân loại sáu trạng thái theo `remember`, `rememberSaveable`, ViewModel/`SavedStateHandle` và Room/nguồn dữ liệu bền vững. Giải thích các lựa chọn có thể thay đổi tùy owner state.
2. Viết Composable có `query` và `selectedTab` bằng `rememberSaveable`, không dùng biến cục bộ thường để giữ giá trị sau tương tác.
3. Đưa `showHelp` vào một state do bạn chọn; nêu hành vi mong đợi khi Activity tạo lại.
4. Tạo một `NotesFilterDraft` có `query` và `pinnedOnly`, dùng `listSaver` để khôi phục.
5. Mô tả cách ViewModel kết hợp Flow từ Room và bộ lọc để tạo `UiState` và vì sao không cần nhớ cả danh sách bằng saved state.
6. Xây dựng kế hoạch test ít nhất năm trường hợp: recomposition, xoay, hệ thống khôi phục Activity, chuyển bài, tắt mạng và nhập bản nháp.
7. Giải thích vì sao câu “đã dùng `rememberSaveable` nên chắc chắn không bao giờ mất dữ liệu” là không chính xác.

### Gợi ý tự đối chiếu

Một ví dụ đơn giản cho từ khóa, tab và bảng trợ giúp:

~~~kotlin
@Composable
fun LessonControls() {
    var query by rememberSaveable {
        mutableStateOf("")
    }

    var selectedTab by rememberSaveable {
        mutableIntStateOf(0)
    }

    var showHelp by remember {
        mutableStateOf(false)
    }

    Column {
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Tìm bài học") }
        )

        Row {
            listOf("Tất cả", "Đã tải").forEachIndexed { index, label ->
                TextButton(onClick = { selectedTab = index }) {
                    Text(
                        if (selectedTab == index) {
                            label + " (đang chọn)"
                        } else {
                            label
                        }
                    )
                }
            }
        }

        TextButton(onClick = { showHelp = !showHelp }) {
            Text("Trợ giúp")
        }
        if (showHelp) {
            Text("Nhập từ khóa để lọc bài học.")
        }
    }
}
~~~

Trong ví dụ này, `showHelp` được chọn là state tạm: khi Activity tạo lại, phần trợ giúp được thu gọn. Nếu sản phẩm muốn khôi phục trạng thái mở, đổi sang `rememberSaveable`.

Các kết luận tự đối chiếu:

- `query` và `selectedTab` là state UI nhỏ phù hợp với `rememberSaveable`; nếu logic tìm kiếm thuộc ViewModel, dùng `SavedStateHandle` cho query.
- `lessons` phải lấy lại từ Room/Flow; state saveable không phải cache nội dung bài học.
- `draft` quan trọng cần được ghi vào Room hoặc nơi lưu bền vững theo chính sách sản phẩm, dù có thể giữ một bản UI tạm trong Compose khi người học đang gõ.
- `syncStatus` đến từ repository/WorkManager; Compose chỉ quan sát và hiển thị.
- Không khẳng định saved state phục hồi sau mọi kiểu đóng ứng dụng. Phải phân biệt **khôi phục Activity** với **mở một phiên hoàn toàn mới**.

### Câu hỏi mở rộng

Nếu ứng dụng hỗ trợ chuyển nhanh giữa tài khoản A và B trên cùng thiết bị, bạn sẽ ngăn `rememberSaveable` của màn hình B hiển thị từ khóa riêng tư hoặc trạng thái mở bài của A như thế nào? Hãy đề xuất ranh giới state theo danh tính phiên, ổn định khóa danh sách, cách dữ liệu Room gắn `ownerId` và test chuyển tài khoản. Chỉ dùng một `Boolean isLoggedIn` không đủ để quyết định state nào thuộc về người dùng nào.

## 18. Checklist đưa vào dự án

Trước khi hoàn tất một màn hình Compose, hãy tự kiểm tra:

- [ ] State dùng để phát cập nhật UI có loại observable phù hợp (`mutableStateOf`, `StateFlow`...).
- [ ] Tôi biết state này cần sống qua **recomposition**, **Activity recreation**, **process recreation** hay nhiều lần mở app.
- [ ] State UI tạm dùng `remember`, còn state UI nhỏ cần khôi phục được cân nhắc `rememberSaveable`.
- [ ] Dữ liệu quan trọng và dữ liệu lớn nằm trong Room/DataStore hoặc nguồn bền vững phù hợp.
- [ ] Nếu state thuộc ViewModel, cơ chế khôi phục tham số UI nhỏ có thể dùng `SavedStateHandle`.
- [ ] Không có hai nguồn sự thật cạnh tranh cho cùng ô nhập hoặc cùng bộ lọc.
- [ ] Kiểu dữ liệu tùy chỉnh dùng saver phù hợp hoặc được tách thành các giá trị lưu được.
- [ ] Các item trong danh sách động có khóa ổn định, tránh gắn state nhầm phần tử.
- [ ] State không chứa object nặng, context hoặc resource chỉ có ý nghĩa trong một tiến trình.
- [ ] Tôi đã thử xoay, thay đổi cấu hình, ra nền, khôi phục và chuyển màn hình theo nghiệp vụ.
- [ ] Không phụ thuộc saved state để bảo đảm hoàn thành đồng bộ ngoại tuyến bằng WorkManager.

## 19. Tài liệu tham khảo

- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): mô hình state, `remember`, state hoisting và sự quan sát state trong Compose.
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving): `rememberSaveable`, `Saver` và giới hạn lưu/khôi phục trạng thái.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): so sánh UI state, SavedStateHandle, ViewModel và lưu trữ bền vững.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): phạm vi và vòng đời ViewModel.
- [Android Developers — SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): sử dụng saved state trong ViewModel.
- [Android Developers — Collect Flow in Compose](https://developer.android.com/develop/ui/compose/state#collectAsStateWithLifecycle): thu thập StateFlow theo lifecycle.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): màn hình, route và back stack.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): nguồn dữ liệu cục bộ bền vững.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền và đồng bộ dữ liệu.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): kiểm thử hành vi giao diện.

**Ghi nhớ:** dùng `remember` để giữ đối tượng hoặc state trong composition hiện tại; dùng `rememberSaveable` cho **state UI nhỏ cần khôi phục** qua saved instance state trong những điều kiện được hệ thống hỗ trợ. Để ViewModel và `SavedStateHandle` quản lý state gắn với logic màn hình, còn Room/WorkManager xử lý dữ liệu và công việc bền vững. Lựa chọn dựa trên **trách nhiệm và thời gian sống của state**, không dựa vào thói quen thay mọi `remember` bằng `rememberSaveable`.
