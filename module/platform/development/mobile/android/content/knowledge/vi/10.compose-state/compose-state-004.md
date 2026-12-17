# Tránh cập nhật đối tượng mutable mà Compose không quan sát được

## 1. Vấn đề: dữ liệu đổi nhưng màn hình không đổi

Bạn xây dựng một ứng dụng Android bằng **Kotlin và Jetpack Compose**. Người học nhấn **Hoàn thành** trong danh sách bài học. Debugger cho thấy thuộc tính `completed` đã đổi từ `false` sang `true`, nhưng dòng chữ trên màn hình vẫn là “Chưa hoàn thành”. Khi người dùng chuyển tab hoặc cuộn danh sách, giao diện đôi lúc mới cập nhật.

Hiện tượng này thường bắt nguồn từ việc ứng dụng **thay đổi một đối tượng mutable mà cơ chế snapshot state của Compose không quan sát được**. Đối tượng thay đổi trong bộ nhớ chưa đủ để bảo đảm Compose biết cần chạy lại các composable đã đọc dữ liệu đó.

Ví dụ lỗi điển hình:

~~~kotlin
data class MutableLesson(
    val id: Long,
    val title: String,
    var completed: Boolean
)

@Composable
fun BrokenLessonCard() {
    val lesson = remember {
        MutableLesson(
            id = 1L,
            title = "Compose State",
            completed = false
        )
    }

    Column {
        Text(
            text = if (lesson.completed) {
                "Đã hoàn thành"
            } else {
                "Chưa hoàn thành"
            }
        )

        Button(onClick = {
            lesson.completed = true
        }) {
            Text("Hoàn thành")
        }
    }
}
~~~

Đoạn code **thay đổi giá trị Kotlin hợp lệ** nhưng thuộc tính `MutableLesson.completed` chỉ là `var` thông thường. Compose không nhận được thông báo thay đổi snapshot state từ phép gán này, nên **không có bảo đảm giao diện được recomposition ngay**. Nếu một trạng thái khác vô tình kích hoạt recomposition, giá trị mới có thể xuất hiện, khiến lỗi khó tái hiện.

Đây là bài học của chương **Trạng thái Compose**, thuộc module **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin/Jetpack Compose, quản lý màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng qua WorkManager, kiểm thử trên thiết bị và đo hiệu năng. Trong các kiến trúc này, việc truyền state đúng cơ chế quan sát quyết định giao diện có phản ánh dữ liệu mới hay không.

**Sau bài học**, bạn sẽ có khả năng:

1. Giải thích vì sao `var`, `MutableList` hoặc một đối tượng mutable thông thường không tự khiến Compose cập nhật.
2. Sửa lỗi bằng `mutableStateOf`, phép gán state mới và mô hình dữ liệu UI bất biến.
3. Dùng `mutableStateListOf`/`mutableStateMapOf` đúng phạm vi theo dõi thay đổi.
4. Cập nhật `StateFlow` trong ViewModel mà không sửa đối tượng hiện có tại chỗ.
5. Phân biệt state UI tạm thời với dữ liệu bền vững trong Room và công việc đồng bộ WorkManager.
6. Viết kiểm thử chứng minh UI phản ánh thay đổi ngay sau sự kiện.

## 2. Compose quan sát điều gì?

### State được đọc trong composition

Một composable có thể đọc một giá trị từ **Compose snapshot state**:

~~~kotlin
@Composable
fun Counter() {
    var count by remember { mutableIntStateOf(0) }

    Column {
        Text("Số lần nhấn: " + count)
        Button(onClick = { count += 1 }) {
            Text("Tăng")
        }
    }
}
~~~

`mutableIntStateOf(0)` là dạng state dành cho số nguyên; `mutableStateOf(0)` cũng có thể dùng trong ví dụ này. Khi Compose đọc `count` để hiển thị, nó ghi nhận sự phụ thuộc vào state đó. Khi event `onClick` thay đổi giá trị thành `1`, state báo thay đổi và Compose có thể lập lịch **recomposition** cho các phạm vi liên quan đã quan sát state.

Recomposition là quá trình Compose gọi lại những composable cần thiết để tính lại UI; nó có thể **bỏ qua** các phần không bị ảnh hưởng và không đồng nghĩa với “vẽ lại toàn bộ Activity”.

### Kotlin `var` khác Compose `MutableState`

So sánh:

~~~kotlin
// Chỉ là biến Kotlin; thay đổi không tự phát tín hiệu Compose.
var ordinaryCounter = 0

// Đối tượng trạng thái mà Compose biết cách theo dõi.
val observableCounter = mutableIntStateOf(0)

ordinaryCounter += 1
observableCounter.intValue += 1
~~~

`ordinaryCounter` có thể được đọc và thay đổi như mọi biến khác, nhưng Compose không tự quan sát các phép gán vào biến đó. `observableCounter` chứa state và thông báo thay đổi qua hệ thống snapshot.

Không nên hiểu rằng Compose chỉ quan sát state **được tạo trong composable**. State có thể được quản lý ở một lớp khác; điều quan trọng là API cung cấp giá trị có thể quan sát và composable **đọc** giá trị đó qua cơ chế phù hợp.

### Luồng sự kiện và state

~~~mermaid
flowchart LR
    A["Người dùng nhấn nút"] --> B["Event callback"]
    B --> C["Cập nhật state<br/>Compose State hoặc StateFlow"]
    C --> D["Compose quan sát<br/>giá trị mới"]
    D --> E["Recomposition phần<br/>UI cần cập nhật"]
    F["Sửa var bên trong<br/>object thông thường"] -.-> G["Không có thông báo<br/>state bắt buộc"]
~~~

Mấu chốt là **phép ghi phải đi qua một cơ chế mà tầng hiển thị đang theo dõi**. Chỉ nhìn thấy dữ liệu mới trong debugger chưa chứng minh đường truyền thay đổi state đã được thiết lập đúng.

## 3. Cách sửa đơn giản nhất: lưu state và gán đối tượng mới

Trong trường hợp một thẻ bài học, tạo model UI với các thuộc tính `val`. Khi người học đánh dấu hoàn thành, dùng `copy` để tạo một **giá trị mới** rồi gán lại vào Compose state.

~~~kotlin
data class LessonUi(
    val id: Long,
    val title: String,
    val completed: Boolean
)

@Composable
fun LessonCard() {
    var lesson by remember {
        mutableStateOf(
            LessonUi(
                id = 1L,
                title = "Compose State",
                completed = false
            )
        )
    }

    Column {
        Text(text = lesson.title)

        Text(
            text = if (lesson.completed) {
                "Đã hoàn thành"
            } else {
                "Chưa hoàn thành"
            }
        )

        Button(
            onClick = {
                lesson = lesson.copy(completed = true)
            },
            enabled = !lesson.completed
        ) {
            Text("Hoàn thành")
        }
    }
}
~~~

Điều khác biệt ở đây:

1. `LessonUi` có **`val`** và không cần sửa nội dung object hiện tại.
2. `lesson` được lưu trong `mutableStateOf`, nên việc **gán một đối tượng mới** đi qua cơ chế snapshot state.
3. `lesson.copy(completed = true)` tạo một object khác chứa giá trị cần hiển thị.
4. Các composable đọc `lesson` sẽ có cơ hội được chạy lại khi giá trị state thực sự thay đổi theo chính sách so sánh của state.

**Không cần gọi lại `setContent`, `invalidate` hoặc tự ép Activity tái tạo** khi cập nhật state đúng cách.

### Vì sao `val` hữu ích?

Một model dùng `val` hạn chế những phép sửa trường trực tiếp như `lesson.completed = true`, buộc code gọi `copy` khi tạo thay đổi. Điều này làm rõ nơi giá trị mới xuất hiện, hỗ trợ debug, kiểm thử, cập nhật Flow và tránh việc hai thành phần cùng sửa một object dùng chung.

Tuy nhiên, **`val` không có nghĩa bất biến sâu**:

~~~kotlin
data class LessonGroup(
    val title: String,
    val lessonTitles: MutableList<String>
)
~~~

Dù `lessonTitles` là `val`, code vẫn có thể gọi `lessonTitles.add("Bài mới")`. List này vẫn mutable và Compose **không tự theo dõi** thay đổi của nó. Tương tự, `List<T>` của Kotlin là giao diện chỉ đọc từ vị trí sử dụng, nhưng không bảo đảm collection nền không bị sửa ở nơi khác.

**Quy tắc thiết kế:** dùng `val` cho field; dùng các giá trị con bất biến hoặc tạo bản sao mới khi cập nhật; hạn chế chia sẻ tham chiếu mutable giữa nhiều tầng.

## 4. `mutableStateOf` vẫn có thể bị dùng sai

Một sai lầm khó nhận ra là **bọc object mutable trong `mutableStateOf` nhưng tiếp tục sửa thuộc tính của object đó**, không gán lại giá trị state.

~~~kotlin
data class MutableProfile(
    val studentId: Long,
    var displayName: String
)

@Composable
fun BrokenProfile() {
    var profile by remember {
        mutableStateOf(
            MutableProfile(7L, "An")
        )
    }

    Column {
        Text(profile.displayName)

        Button(onClick = {
            // Không gán profile mới vào MutableState.
            profile.displayName = "Bình"
        }) {
            Text("Đổi tên")
        }
    }
}
~~~

`profile` là state được Compose biết, nhưng `profile.displayName` là `var` thông thường. Phép gán vào **field bên trong object** không thay đổi `MutableState.value` qua setter của state, nên không có thông báo recomposition tương ứng.

Đừng cố sửa bằng:

~~~kotlin
profile.displayName = "Bình"
profile = profile // Vẫn là object đó.
~~~

Theo chính sách mặc định **structural equality** của `mutableStateOf`, phép gán một giá trị được xem là bằng giá trị hiện tại thường không kích hoạt recomposition. Hơn nữa, phép gán lại chính object đã bị sửa không giải quyết vấn đề chia sẻ tham chiếu mutable.

Cách sửa:

~~~kotlin
data class ProfileUi(
    val studentId: Long,
    val displayName: String
)

@Composable
fun ProfileCard() {
    var profile by remember {
        mutableStateOf(ProfileUi(7L, "An"))
    }

    Column {
        Text(profile.displayName)

        Button(onClick = {
            profile = profile.copy(displayName = "Bình")
        }) {
            Text("Đổi tên")
        }
    }
}
~~~

### Chính sách so sánh state

`mutableStateOf` mặc định dùng **structuralEqualityPolicy**: giá trị mới được so sánh bằng `equals` với giá trị cũ trước khi quyết định đó có phải thay đổi cần thông báo hay không.

- `state.value = state.value`: thường được coi là không đổi.
- `state.value = old.copy(completed = true)`: có thay đổi nếu `equals` cho biết hai giá trị khác nhau.
- `state.value = old.copy()` với tất cả trường giống nhau: thường không phát tín hiệu cập nhật.
- Sửa object mutable đang được giữ bên trong state có thể **làm hỏng ý nghĩa của so sánh** vì cả tham chiếu “cũ” và “mới” đã cùng nhìn thấy nội dung bị sửa.

Compose có những mutation policy khác cho nhu cầu chuyên biệt, nhưng **đổi sang referential equality hoặc never-equal policy không phải giải pháp mặc định** cho việc quản lý object mutable sai thiết kế. Model UI bất biến và cập nhật state rõ ràng thường dễ kiểm tra hơn.

## 5. Danh sách mutable: bẫy phổ biến nhất

Trong ứng dụng học tập, danh sách bài thường thay đổi khi:

- Người học hoàn thành một bài.
- Một bài mới được đồng bộ từ server.
- Người dùng xóa mục khỏi danh sách yêu thích.
- Sắp xếp hoặc lọc danh sách theo trạng thái.

Nếu giữ một `mutableListOf` thông thường bằng `remember`, việc gọi `add`, `remove` hoặc sửa một phần tử **không tự tạo tín hiệu snapshot state**:

~~~kotlin
@Composable
fun BrokenLessons() {
    val lessons = remember {
        mutableListOf("Kotlin", "Compose")
    }

    Column {
        Text("Số bài: " + lessons.size)

        Button(onClick = {
            lessons.add("Room")
        }) {
            Text("Thêm bài")
        }
    }
}
~~~

Khi bấm nút, `lessons.size` trong bộ nhớ tăng, nhưng Compose không được báo rằng đoạn `Text` cần cập nhật. Một recomposition ngẫu nhiên từ state khác có thể khiến số lượng mới xuất hiện.

### Cách A — Lưu một list mới trong `mutableStateOf`

~~~kotlin
@Composable
fun LessonsWithImmutableList() {
    var lessons by remember {
        mutableStateOf(listOf("Kotlin", "Compose"))
    }

    Column {
        Text("Số bài: " + lessons.size)

        Button(onClick = {
            lessons = lessons + "Room"
        }) {
            Text("Thêm bài")
        }
    }
}
~~~

Biểu thức `lessons + "Room"` tạo một danh sách mới. Phép gán vào `mutableStateOf` cho Compose biết giá trị state đã thay đổi.

Cách này thuận tiện khi danh sách ở cấp màn hình và mỗi lần có thay đổi, bạn muốn một phiên bản danh sách mới dễ so sánh. Với dữ liệu lớn, cần cân nhắc chi phí sao chép hoặc dùng cấu trúc dữ liệu phù hợp.

### Cách B — `mutableStateListOf` cho những thao tác trên danh sách

Compose cung cấp **`SnapshotStateList`**:

~~~kotlin
@Composable
fun LessonsWithStateList() {
    val lessons = remember {
        mutableStateListOf("Kotlin", "Compose")
    }

    Column {
        Text("Số bài: " + lessons.size)

        Button(onClick = {
            lessons.add("Room")
        }) {
            Text("Thêm bài")
        }
    }
}
~~~

`mutableStateListOf` theo dõi các thao tác trên **cấu trúc danh sách**, như `add`, `remove`, `set(index, value)`. Nhờ đó, composable đã đọc các phần tương ứng của danh sách có thể được recomposition.

**Nhưng:** `SnapshotStateList` chỉ bảo đảm quan sát những thay đổi mà chính danh sách biết; nó **không tự biến thuộc tính `var` của object trong danh sách thành snapshot state**.

Ví dụ sai tiếp theo:

~~~kotlin
data class MutableLessonRow(
    val id: Long,
    var completed: Boolean
)

@Composable
fun BrokenStateListItems() {
    val lessons = remember {
        mutableStateListOf(
            MutableLessonRow(1L, false)
        )
    }

    Column {
        Text(
            if (lessons[0].completed) {
                "Đã hoàn thành"
            } else {
                "Chưa hoàn thành"
            }
        )

        Button(onClick = {
            lessons[0].completed = true
        }) {
            Text("Hoàn thành")
        }
    }
}
~~~

`lessons[0].completed = true` **không thay đổi danh sách ở mức `SnapshotStateList`**; nó chỉ sửa field thông thường của phần tử. Giải pháp là dùng model bất biến và thay phần tử bằng giá trị mới:

~~~kotlin
data class LessonRow(
    val id: Long,
    val title: String,
    val completed: Boolean
)

@Composable
fun LessonsWithObservableRows() {
    val lessons = remember {
        mutableStateListOf(
            LessonRow(1L, "Kotlin", completed = false),
            LessonRow(2L, "Compose", completed = false)
        )
    }

    Column {
        lessons.forEachIndexed { index, lesson ->
            Text(
                lesson.title + ": " +
                    if (lesson.completed) "Đã học" else "Chưa học"
            )

            Button(onClick = {
                lessons[index] = lesson.copy(
                    completed = !lesson.completed
                )
            }) {
                Text("Đổi trạng thái")
            }
        }
    }
}
~~~

Ở đây phép gán **`lessons[index] = ...`** là thao tác danh sách có thể quan sát, còn object mới chỉ chứa `val`. Đối với danh sách thực tế có thể thay đổi thứ tự, lọc hoặc thêm/xóa phần tử, cần dùng **ID ổn định** và kiểm tra thao tác đúng mục; trong `LazyColumn`, nên cung cấp `key = { it.id }` khi có state gắn với item.

### `mutableStateMapOf` và `mutableStateSetOf`

Với bản đồ trạng thái, bạn có thể dùng:

~~~kotlin
val completedById = mutableStateMapOf<Long, Boolean>()

completedById[1L] = true
completedById[2L] = false
~~~

Các cập nhật trên map state được Compose theo dõi. Nếu bạn thay vào đó lưu `MutableMap<Long, MutableLesson>`, rồi sửa một field thường bên trong từng `MutableLesson`, vẫn gặp vấn đề tương tự.

Chọn dạng state theo cấu trúc dữ liệu và cách cập nhật. Không cần biến mọi collection thành một collection mutable; nhiều màn hình đơn giản chỉ cần `State<List<LessonUi>>` và các phiên bản danh sách mới.

## 6. ViewModel và StateFlow: cùng nguyên tắc ở tầng màn hình

Trong ứng dụng thực, danh sách bài học và tiến độ thường thuộc **ViewModel** thay vì một composable đơn lẻ. ViewModel có thể công khai `StateFlow<UiState>`, Compose thu thập luồng đó thành state.

Một lỗi có thể xuất hiện khi ViewModel **sửa object/collection hiện tại tại chỗ** rồi cố phát lại cùng tham chiếu. `StateFlow` áp dụng **so sánh bằng `Any.equals`** để hợp nhất các giá trị bằng nhau (equality-based conflation). Nó cũng không tự quan sát các field `var` trong object.

### Ví dụ sai trong ViewModel

~~~kotlin
data class MutableScreenState(
    val lessons: MutableList<LessonRow>
)

class BrokenProgressViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(
        MutableScreenState(
            mutableListOf(
                LessonRow(1L, "Kotlin", false)
            )
        )
    )

    val uiState = _uiState.asStateFlow()

    fun markCompleted(id: Long) {
        val current = _uiState.value

        val index = current.lessons.indexOfFirst { it.id == id }
        if (index < 0) return

        current.lessons[index] = current.lessons[index].copy(
            completed = true
        )

        // Nội dung bên trong object đã bị sửa.
        // StateFlow vẫn đang giữ chính object 'current'.
        _uiState.value = current
    }
}
~~~

Mặc dù `LessonRow` là data class bất biến, **`MutableList`** trong `MutableScreenState` đã bị sửa tại chỗ. Việc gán lại `current` không bảo đảm phát giá trị mới cho collector; dữ liệu cũ đã bị biến đổi bên trong ngay cả trước phép gán `StateFlow.value`.

Thậm chí `current.copy(lessons = current.lessons)` cũng **không sửa được lỗi**: cả hai state tiếp tục chia sẻ cùng một list đã bị thay đổi.

### Mẫu đúng: StateFlow + data class + copy + map

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class ProgressUiState(
    val lessons: List<LessonRow> = emptyList(),
    val isLoading: Boolean = false,
    val errorMessage: String? = null
)

class ProgressViewModel : ViewModel() {

    private val _uiState = MutableStateFlow(
        ProgressUiState(
            lessons = listOf(
                LessonRow(1L, "Kotlin", false),
                LessonRow(2L, "Compose", false)
            )
        )
    )

    val uiState = _uiState.asStateFlow()

    fun markCompleted(id: Long) {
        _uiState.update { old ->
            old.copy(
                lessons = old.lessons.map { lesson ->
                    if (lesson.id == id) {
                        lesson.copy(completed = true)
                    } else {
                        lesson
                    }
                }
            )
        }
    }
}
~~~

Mẫu này có các ưu điểm:

1. `ProgressUiState` chỉ công khai `List<LessonRow>` và các giá trị con bất biến, không đưa `MutableList` ra ngoài.
2. `map` tạo danh sách mới; phần tử cần thay đổi được thay bằng `copy`.
3. `old.copy` tạo state mới rõ ràng, không sửa state cũ tại chỗ.
4. `MutableStateFlow.update { ... }` hỗ trợ cập nhật nguyên tử khi các luồng khác nhau có thể cùng thay đổi state. **Lambda update có thể được chạy lại khi có tranh chấp**, vì vậy tránh đặt side effect trong lambda.
5. `uiState` là `StateFlow` chỉ đọc đối với UI, hạn chế thành phần ngoài ViewModel tự sửa state.

Một lưu ý nhỏ: nếu `id` không tồn tại hoặc bài đã có `completed = true`, `map` có thể tạo danh sách khác về tham chiếu nhưng **bằng nhau về cấu trúc**. `StateFlow` không nhất thiết phát giá trị mới vì dữ liệu UI thực tế không đổi. Đây là hành vi hợp lý; không cần “ép recomposition” khi state không thay đổi về ý nghĩa.

### Collect theo lifecycle trong Compose

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun ProgressScreen(vm: ProgressViewModel) {
    val uiState by vm.uiState.collectAsStateWithLifecycle()

    Column {
        uiState.lessons.forEach { lesson ->
            Text(
                lesson.title + ": " +
                    if (lesson.completed) "Đã học" else "Chưa học"
            )

            Button(onClick = {
                vm.markCompleted(lesson.id)
            }) {
                Text("Đánh dấu hoàn thành")
            }
        }
    }
}
~~~

`collectAsStateWithLifecycle()` chuyển giá trị `StateFlow` sang Compose state theo trạng thái vòng đời thích hợp của UI. Nhưng **API này không thể phát hiện thay đổi âm thầm của một MutableList bị sửa tại chỗ**. Nếu ViewModel không phát giá trị mới, collector không có gì đáng tin cậy để chuyển sang UI.

**Nguồn state thuộc ViewModel, sự kiện được gửi từ UI, và UI chỉ hiển thị giá trị nhận được** là một cách tổ chức rõ trách nhiệm, thường gọi là *state hoisting* kết hợp luồng dữ liệu một chiều.

## 7. State hoisting: thành phần sở hữu state ở đâu?

Không phải mọi state đều cần nằm trong ViewModel. Hãy phân loại theo **ai cần giá trị đó** và **giá trị cần tồn tại bao lâu**.

| Loại state | Ví dụ | Vị trí phù hợp |
| --- | --- | --- |
| Tạm thời của một composable | Popup đang mở, tab nhỏ chưa ảnh hưởng nghiệp vụ | `remember { mutableStateOf(...) }` |
| UI state nhỏ cần phục hồi khi tạo lại Activity | Text nhập tìm kiếm, mục đang chọn | `rememberSaveable` hoặc `SavedStateHandle` tùy phạm vi |
| State dùng giữa nhiều composable cùng màn hình | Bộ lọc, danh sách đã tải, trạng thái Loading/Error | Hoist lên cha hoặc ViewModel |
| State của nghiệp vụ | Tiến độ đã học, bài đã lưu, lịch sử | Repository/Room; ViewModel trình bày dưới dạng StateFlow |
| Đồng bộ nền bền vững | Gửi hàng đợi tiến độ khi có mạng | Repository/Room + WorkManager |

### Ví dụ text field có state rõ ràng

~~~kotlin
@Composable
fun SearchBox() {
    var query by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = query,
        onValueChange = { newValue ->
            query = newValue
        },
        label = { Text("Tìm bài học") }
    )
}
~~~

Mỗi khi người dùng gõ, `query` được gán giá trị mới, vì vậy UI nhận tín hiệu thay đổi. `rememberSaveable` giúp lưu một số state UI nhỏ qua lần tạo lại khi hệ thống có saved state; nó **không thay thế cơ sở dữ liệu** và không bảo đảm tồn tại sau mọi kiểu kết thúc ứng dụng.

### State hoisting cho composable có thể tái sử dụng

Một thành phần không cần sở hữu state:

~~~kotlin
@Composable
fun LessonCompletedSwitch(
    completed: Boolean,
    onCompletedChange: (Boolean) -> Unit
) {
    Switch(
        checked = completed,
        onCheckedChange = onCompletedChange
    )
}
~~~

Ở đây, giá trị `completed` đến từ cha/ViewModel, còn thay đổi được báo lại qua `onCompletedChange`. Điều này giúp UI dễ kiểm thử và tránh hai nguồn state song song không đồng bộ.

Không nên lưu một bản sao `completed` khác bằng `remember` trong `LessonCompletedSwitch` nếu người dùng bên ngoài có thể thay đổi giá trị: bản sao nội bộ rất dễ trở nên lỗi thời.

## 8. Room và Flow: nguồn dữ liệu thực không nên bị sửa tại chỗ

Trong ứng dụng học tập, **Room** thường lưu tiến độ đã hoàn thành. DAO có thể phát một `Flow<List<...>>` để ViewModel chuyển thành state UI.

Một mô hình đơn giản:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "lesson_progress")
data class LessonProgressEntity(
    @PrimaryKey val lessonId: Long,
    val title: String,
    val completed: Boolean
)

@Dao
interface LessonProgressDao {

    @Query("SELECT * FROM lesson_progress ORDER BY lessonId")
    fun observeAll(): Flow<List<LessonProgressEntity>>

    @Query(
        "UPDATE lesson_progress SET completed = :done " +
            "WHERE lessonId = :id"
    )
    suspend fun setCompleted(id: Long, done: Boolean)
}
~~~

Repository:

~~~kotlin
class LessonProgressRepository(
    private val dao: LessonProgressDao
) {
    val lessons: Flow<List<LessonProgressEntity>> =
        dao.observeAll()

    suspend fun setCompleted(id: Long, done: Boolean) {
        dao.setCompleted(id, done)
    }
}
~~~

ViewModel:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

class RoomProgressViewModel(
    private val repository: LessonProgressRepository
) : ViewModel() {

    val lessons = repository.lessons.stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = emptyList()
    )

    fun completeLesson(id: Long) {
        viewModelScope.launch {
            repository.setCompleted(id, true)
        }
    }
}
~~~

Trong Compose:

~~~kotlin
@Composable
fun RoomProgressScreen(vm: RoomProgressViewModel) {
    val lessons by vm.lessons.collectAsStateWithLifecycle()

    Column {
        lessons.forEach { lesson ->
            Text(
                lesson.title + ": " +
                    if (lesson.completed) "Đã học" else "Chưa học"
            )

            Button(onClick = {
                vm.completeLesson(lesson.lessonId)
            }) {
                Text("Hoàn thành")
            }
        }
    }
}
~~~

Luồng chính:

~~~mermaid
flowchart TD
    A["Button onClick"] --> B["ViewModel.completeLesson(id)"]
    B --> C["Repository.setCompleted"]
    C --> D["Room DAO: UPDATE"]
    D --> E["Room invalidates query<br/>và phát dữ liệu mới"]
    E --> F["ViewModel StateFlow"]
    F --> G["collectAsStateWithLifecycle"]
    G --> H["Compose hiển thị giá trị mới"]
~~~

Với cách này, ViewModel gửi **lệnh thay đổi dữ liệu** vào repository/Room, còn UI hiển thị kết quả từ luồng dữ liệu đã lưu. Không cần tự sửa `lessons[0].completed` trong composable.

**Hai lưu ý thực tế:**

- `initialValue = emptyList()` trong `stateIn` là giá trị khởi đầu kỹ thuật, **không chứng minh cơ sở dữ liệu thực sự rỗng**. Với UI production nên dùng state `Loading / Content / Error` nếu cần phân biệt.
- Khi repository có thể ghi thất bại, cần bắt và báo lỗi đúng cách trong ViewModel; đừng hiển thị “đã lưu thành công” chỉ vì nút đã được nhấn.

### Liên hệ với đồng bộ khi mất mạng

Khi thiết bị offline, ứng dụng có thể lưu tiến độ vào Room ngay rồi enqueue công việc WorkManager để đồng bộ với server khi có mạng. UI nên tiếp tục quan sát Room/StateFlow và có trạng thái riêng cho đồng bộ:

- `completed = true`: bài học được ghi là hoàn thành **cục bộ**.
- `syncStatus = Pending`: cần gửi hoặc xác nhận với server.
- `syncStatus = Synced`: đã được server xác nhận.
- `syncStatus = Failed`: đồng bộ lỗi, có thể thử lại.

Đừng tự động diễn giải “đã cập nhật UI” thành “server đã đồng bộ xong”. **WorkManager** giúp điều phối công việc nền theo ràng buộc và chính sách retry; Compose chỉ cần quan sát trạng thái được lưu/phát đúng cách.

## 9. Vì sao giao diện đôi khi chỉ cập nhật sau khi chạm nơi khác?

Hiện tượng “bấm một nút không đổi gì, nhưng sau khi cuộn hoặc mở menu thì UI bỗng đúng” thường liên quan tới việc **recomposition được kích hoạt bởi state khác**.

Ví dụ:

~~~kotlin
data class MutableItem(
    var title: String
)

@Composable
fun SometimesUpdates() {
    val item = remember { MutableItem("Bài A") }
    var debugClicks by remember { mutableIntStateOf(0) }

    Column {
        Text(item.title)

        Button(onClick = {
            item.title = "Bài B" // Không phải snapshot state.
        }) {
            Text("Đổi tên bài")
        }

        Button(onClick = {
            debugClicks++ // Đây mới là state Compose.
        }) {
            Text("Bấm để làm mới: " + debugClicks)
        }
    }
}
~~~

Nhấn **Đổi tên bài** chỉ sửa thuộc tính thường nên không bảo đảm `Text(item.title)` được recomposition. Sau đó nhấn nút thứ hai, `debugClicks` thay đổi và có thể khiến đoạn composable chạy lại; lúc ấy `item.title` đã là “Bài B”.

Điều này **không chứng minh cách cập nhật ban đầu đúng**. Nó chỉ cho thấy giá trị mutable đã tồn tại trong bộ nhớ nhưng thiếu cơ chế thông báo khi thay đổi.

### Không nên tự ép recomposition bằng biến phụ

Một cách sửa sai là tạo biến `version` rồi tăng nó sau mọi thao tác:

~~~kotlin
var version by remember { mutableIntStateOf(0) }

fun mutateSomething() {
    // Sửa một object mutable không được quan sát...
    version++ // Ép một recomposition khác diễn ra.
}
~~~

Lối này làm state khó dự đoán, có thể bỏ sót đường cập nhật và khuyến khích chia sẻ mutable object. Thay vào đó, hãy **đưa dữ liệu cần hiển thị vào state quan sát được**, rồi cập nhật chính state đó.

Chỉ dùng một biến version/refresh khi nó có **ý nghĩa nghiệp vụ rõ ràng** (ví dụ kích hoạt tải mới theo yêu cầu), không dùng nó để che lỗi quản lý state.

## 10. Những lưu ý về stability, recomposition và hiệu năng

Compose compiler có các cơ chế phân tích **stability** và tối ưu việc bỏ qua composable. Chi tiết thay đổi theo phiên bản Compose compiler và cấu hình, nhưng các nguyên tắc dưới đây ổn định:

1. **Stability không tạo khả năng quan sát cho một `var` thông thường.** Đánh dấu một class là `@Stable` hoặc `@Immutable` không làm các field mutable bất kỳ tự phát sự kiện snapshot.
2. **Không gắn `@Immutable` cho class có nội dung có thể bị sửa** chỉ để “tăng tốc Compose”. Annotation là một lời cam kết về hợp đồng dữ liệu; dùng sai có thể khiến tối ưu bỏ qua những cập nhật bạn mong đợi.
3. **Snapshot state cần được đọc đúng chỗ.** Thay đổi state được đọc trong composition có thể làm phạm vi liên quan được recomposition, nhưng không có cam kết toàn bộ cây UI sẽ chạy lại một lần cho mỗi phép gán.
4. **State phải có nguồn sở hữu rõ ràng.** Càng nhiều nơi cùng giữ và sửa một tham chiếu mutable, càng khó xác định ai chịu trách nhiệm thông báo thay đổi.
5. **Không tạo state mới trong mỗi lần recomposition mà không có `remember` hoặc cơ chế lưu thích hợp.** Việc đó có thể đặt lại giá trị và làm UI mất dữ liệu người dùng nhập.

### `derivedStateOf` dùng cho giá trị dẫn xuất, không để sửa mutation ẩn

Ví dụ khi có danh sách trạng thái Compose thật:

~~~kotlin
@Composable
fun CompletedSummary() {
    val lessons = remember {
        mutableStateListOf(
            LessonRow(1L, "Kotlin", false),
            LessonRow(2L, "Compose", true)
        )
    }

    val completedCount by remember {
        derivedStateOf {
            lessons.count { it.completed }
        }
    }

    Column {
        Text("Đã hoàn thành: " + completedCount)

        Button(onClick = {
            lessons[0] = lessons[0].copy(completed = true)
        }) {
            Text("Hoàn thành Kotlin")
        }
    }
}
~~~

`derivedStateOf` giúp tạo state dẫn xuất từ những state được Compose theo dõi, hữu ích khi muốn hạn chế những lần recomposition do thay đổi đầu vào thường xuyên mà kết quả dẫn xuất không đổi.

**Nó không sửa được** trường hợp `lessons[0].completed` là `var` thường rồi bị sửa trực tiếp, vì khi đó không có tín hiệu snapshot state phù hợp để phép tính dẫn xuất biết cần tính lại.

Tránh lạm dụng `derivedStateOf` cho các phép tính chuỗi hoặc cộng số đơn giản nếu không có lợi ích rõ ràng; nó cũng có chi phí quản lý state.

### Cập nhật list với số lượng lớn

Với hàng nghìn bài học, thay toàn bộ list qua `map` có thể có chi phí. Có thể cân nhắc cấu trúc state phù hợp, phân trang, Room Paging, collections bất biến bền vững hoặc `SnapshotStateList`. Dù chọn cách nào, vẫn phải **thay đổi thông qua API quan sát được**, không sửa âm thầm object mutable rồi hy vọng UI tự phát hiện.

## 11. Quy trình chẩn đoán khi UI không cập nhật

Nếu debugger cho thấy giá trị mới đã xuất hiện nhưng màn hình vẫn cũ, kiểm tra lần lượt:

| Câu hỏi | Dấu hiệu cần tìm | Hướng xử lý |
| --- | --- | --- |
| Giá trị có nằm trong Compose snapshot state hoặc Flow được thu thập không? | Chỉ có `var`/MutableList thuần | Đưa vào `mutableStateOf`, `SnapshotStateList` hoặc Flow phát giá trị mới |
| Có gán state mới hay chỉ sửa field của object hiện tại? | `state.value.items[0].done = true` | Thay item/list/state bằng object mới |
| `StateFlow` có phát ra giá trị khác không? | Gán lại cùng tham chiếu sau khi mutate | Dùng `copy`, `map` và `update` không mutate |
| Có dùng hai nguồn state cùng lúc không? | UI giữ `remember` bản sao của prop/ViewModel | Hoist state, cho UI đọc một nguồn đáng tin |
| Dữ liệu đã được ghi bền vững chưa? | Room thao tác ghi lỗi, UI chỉ đổi cục bộ | Xử lý lỗi repository, quan sát Flow của Room |
| Collector đang hoạt động ở lifecycle phù hợp không? | Activity ở Stopped, màn hình rời composition | Dùng `collectAsStateWithLifecycle`, kiểm tra thời điểm tái thu thập |
| ID và key của item có ổn định không? | Danh sách reorder nhưng state của item bị giữ sai chỗ | Dùng key ổn định và mô hình state theo ID |
| Có thể chỉ do một recomposition khác che lỗi không? | Cập nhật sau cuộn/tab hoặc sau bấm nút không liên quan | Bỏ cách ép cập nhật gián tiếp; sửa nguồn state |
| Giá trị mới có thực sự khác giá trị cũ theo `equals` không? | `copy()` với các field y hệt | Không kỳ vọng phát lại khi không có thay đổi có ý nghĩa |

Một quy trình thực hành hiệu quả:

1. **Tái hiện:** bấm đúng thao tác khiến UI không đổi.
2. **Xác định dữ liệu gốc:** thuộc tính nào thực sự bị sửa, thuộc kiểu gì?
3. **Kiểm tra cơ chế quan sát:** `MutableState`, `SnapshotStateList`, `StateFlow`, Room Flow hoặc chỉ `var` thuần?
4. **Theo dõi thao tác ghi:** nó có gán một state mới hay chỉ mutate object đang được giữ?
5. **Sửa tại ranh giới sở hữu:** event → ViewModel/state → UI, tránh tự sửa dữ liệu ở nhiều nơi.
6. **Xác minh:** chạy lại cùng input và thêm test để phát hiện hồi quy.

## 12. Thực hành: từ ví dụ lỗi đến UI cập nhật đúng

### Đề bài A — Sửa một object mutable

Đoạn code sau gặp lỗi sau khi nhấn nút:

~~~kotlin
data class MutableStudent(
    val id: Long,
    var name: String
)

@Composable
fun StudentScreen() {
    val student = remember {
        MutableStudent(12L, "Lan")
    }

    Column {
        Text(student.name)
        Button(onClick = {
            student.name = "Minh"
        }) {
            Text("Đổi tên")
        }
    }
}
~~~

**Yêu cầu:**

1. Giải thích vì sao `student.name = "Minh"` không bảo đảm cập nhật `Text`.
2. Sửa thành model với `val name`, giữ bằng `mutableStateOf` và cập nhật `student = student.copy(name = "Minh")`.
3. Nêu vì sao `student = student` hoặc thêm nút “làm mới UI” không phải giải pháp phù hợp.

### Đề bài B — Sửa danh sách tiến độ

Bạn có hai bài:

| ID | Tên bài | Hoàn thành ban đầu |
| ---: | --- | --- |
| 101 | Kotlin cơ bản | false |
| 102 | Trạng thái Compose | false |

Khi người học nhấn **Hoàn thành bài 102**, ứng dụng phải hiển thị:

| ID | Tên bài | Hoàn thành sau thao tác |
| ---: | --- | --- |
| 101 | Kotlin cơ bản | false |
| 102 | Trạng thái Compose | true |

**Yêu cầu:**

1. Định nghĩa `data class LessonUi(val id: Long, val title: String, val completed: Boolean)`.
2. Viết một hàm thuần `markCompleted(old: List<LessonUi>, id: Long): List<LessonUi>` tạo list mới và `copy` item có ID tương ứng.
3. Sử dụng hàm đó trong `MutableStateFlow.update { old.copy(lessons = ...) }` hoặc một `mutableStateOf<List<LessonUi>>`.
4. Chứng minh list cũ chưa bị sửa và giá trị mới đúng với ID 102.
5. Giải thích vì sao `MutableList` bị sửa tại chỗ rồi gán lại cùng tham chiếu không bảo đảm phát state mới.

### Đề bài C — Phân biệt ba cách lưu trạng thái

Với ứng dụng học tập, chọn nơi lưu phù hợp cho:

- Nội dung người dùng đang gõ trong ô tìm kiếm.
- Danh sách bài học mà hai composable cần cùng hiển thị.
- Tiến độ hoàn thành phải còn sau khi đóng app và mở lại.
- Trạng thái một yêu cầu đồng bộ tiến độ đang chờ có mạng.

Giải thích vì sao một biến `remember { mutableStateOf(...) }` trong màn hình không thay thế hoàn toàn Room hoặc WorkManager.

### Tự đối chiếu

**A.** `name` là mutable field thông thường nên Compose không quan sát phép gán. Cần dùng:

~~~kotlin
data class StudentUi(
    val id: Long,
    val name: String
)

@Composable
fun CorrectStudentScreen() {
    var student by remember {
        mutableStateOf(StudentUi(12L, "Lan"))
    }

    Column {
        Text(student.name)
        Button(onClick = {
            student = student.copy(name = "Minh")
        }) {
            Text("Đổi tên")
        }
    }
}
~~~

**B.** Một hàm thuần có thể là:

~~~kotlin
fun markCompleted(
    old: List<LessonUi>,
    id: Long
): List<LessonUi> =
    old.map { lesson ->
        if (lesson.id == id) {
            lesson.copy(completed = true)
        } else {
            lesson
        }
    }
~~~

Với danh sách đầu vào hai phần tử, kết quả:

~~~text
old[101].completed = false
old[102].completed = false

new[101].completed = false
new[102].completed = true
~~~

Vì `LessonUi` chỉ chứa các `val`, hàm không sửa item hoặc list đầu vào. Khi gọi trong ViewModel:

~~~kotlin
_uiState.update { old ->
    old.copy(
        lessons = markCompleted(old.lessons, id = 102L)
    )
}
~~~

`StateFlow` nhận một `ProgressUiState` mới có dữ liệu khác `equals`, nên collector có thể nhận được thay đổi.

**C.** Nội dung tìm kiếm nhỏ: `rememberSaveable` nếu cần phục hồi UI. Danh sách chung của màn hình: hoist lên cha hoặc ViewModel với `StateFlow`. Tiến độ bền vững: Room/repository. Đồng bộ chờ mạng: lưu trạng thái công việc/tiến độ thích hợp và dùng WorkManager. State trong bộ nhớ một composable không thay thế persistence hay scheduler nền.

## 13. Kiểm thử để phát hiện UI không quan sát state

### Kiểm thử hàm cập nhật bất biến

Với JUnit 4, có thể kiểm thử hàm thuần `markCompleted` mà không cần emulator:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class LessonStateTest {

    @Test
    fun updatesOnlyTargetLessonWithoutMutatingOldList() {
        val old = listOf(
            LessonUi(101L, "Kotlin cơ bản", false),
            LessonUi(102L, "Trạng thái Compose", false)
        )

        val updated = markCompleted(old, 102L)

        assertFalse(old.single { it.id == 102L }.completed)
        assertFalse(updated.single { it.id == 101L }.completed)
        assertTrue(updated.single { it.id == 102L }.completed)

        assertEquals(old.size, updated.size)
    }
}
~~~

Test này kiểm tra một thuộc tính quan trọng của mô hình state: **dữ liệu đầu vào không bị thay đổi**, còn danh sách mới phản ánh đúng hành động.

### Kiểm thử Compose sau khi nhấn nút

Một kiểm thử UI có thể xác nhận màn hình thực sự thay đổi:

~~~kotlin
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test

class LessonCardComposeTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun buttonUpdatesDisplayedCompletionState() {
        composeRule.setContent {
            LessonCard()
        }

        composeRule
            .onNodeWithText("Chưa hoàn thành")
            .assertExists()

        composeRule
            .onNodeWithText("Hoàn thành")
            .performClick()

        composeRule
            .onNodeWithText("Đã hoàn thành")
            .assertExists()
    }
}
~~~

Test này giả định **`LessonCard()`** ở mục 3 được dùng với các import Compose/Material phù hợp và dự án có dependency `ui-test-junit4`. Tùy cách cấu hình kiểm thử, Compose UI test thường được đặt trong source set instrumented `androidTest` để chạy trên emulator/thiết bị.

Một test tương đương cho **`BrokenLessonCard()`** có thể thất bại vì UI không nhận tín hiệu recomposition sau khi chỉ sửa field mutable. Đó là bằng chứng hữu ích về hành vi người dùng, bổ sung cho test hàm thuần.

### Test thêm khi dùng ViewModel/Room

- ViewModel: sau khi `markCompleted(102L)`, collector của `uiState` thấy mục 102 thành `true`; dữ liệu mục 101 vẫn `false`.
- Room: khi DAO cập nhật `completed`, Flow truy vấn phát danh sách phản ánh dữ liệu đã lưu; kiểm tra các lỗi migration hoặc ghi thất bại.
- Đồng bộ offline: UI ghi nhận trạng thái hoàn thành cục bộ, đồng thời hiển thị trạng thái đồng bộ riêng; không tự coi UI updated là server thành công.
- Danh sách có reorder: state của mỗi row vẫn gắn với đúng `id`, không nhảy sang row khác.

**Không cần đo số lần recomposition như mục tiêu duy nhất.** Điều cần xác minh trước tiên là **UI phản ánh đúng state sau sự kiện**. Việc tối ưu số lần recomposition chỉ nên thực hiện dựa trên profiling khi có vấn đề hiệu năng thực tế.

## 14. Các nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Một `var` trong data class sẽ tự làm Compose cập nhật.” | `var` thuần không tạo snapshot state; cần state quan sát được. |
| “Bọc object trong `mutableStateOf` thì mọi field bên trong đều observable.” | `mutableStateOf` theo dõi việc thay đổi giá trị state; mutable field thuần bên trong không tự được quan sát. |
| “`mutableStateListOf` theo dõi mọi thay đổi trong mọi object con.” | Nó theo dõi các thao tác trên danh sách; field thường của phần tử vẫn không tự tạo tín hiệu. |
| “Gán lại cùng tham chiếu sau khi mutate sẽ khiến UI cập nhật.” | Chính sách equality và StateFlow có thể xem là không đổi; phải tạo state mới có nội dung khác. |
| “Đánh dấu `@Stable`/`@Immutable` sẽ tự sửa bug.” | Annotation không biến mutation thường thành snapshot state; dùng sai còn gây hiểu nhầm về hợp đồng dữ liệu. |
| “Chỉ cần tăng một biến refresh ẩn để ép vẽ lại.” | Đây là cách che lỗi quản lý state; nên cập nhật state thật. |
| “`collectAsStateWithLifecycle()` quan sát mọi MutableList trong ViewModel.” | Nó nhận các emission từ Flow; nếu Flow không phát giá trị mới thì UI không có thông tin đáng tin để cập nhật. |
| “`remember` lưu được tiến độ học sau khi app bị đóng.” | `remember` gắn với composition, không phải persistence. |
| “Room tự cần `mutableStateListOf` để hiển thị được.” | Room Flow phát dữ liệu; ViewModel có thể chuyển thành StateFlow và Compose thu thập theo lifecycle. |
| “Một thao tác UI thành công nghĩa là đồng bộ server thành công.” | Cần theo dõi riêng kết quả ghi cục bộ và đồng bộ nền. |
| “Nếu UI có lúc cập nhật sau khi cuộn thì state đúng rồi.” | Đó có thể là recomposition từ nguồn khác, che giấu mutation không observable. |

## 15. Tổng kết và tài liệu tham khảo

**Quy tắc cốt lõi:** một giá trị thay đổi trong bộ nhớ chỉ được Compose phản ánh đáng tin cậy khi **thay đổi đi qua state mà Compose đang quan sát**.

Có hai hướng chính:

~~~text
State trong composable:
    val mới -> mutableStateOf / SnapshotStateList
    -> Compose đọc state -> UI cập nhật

State trong ViewModel:
    Event -> ViewModel
    -> tạo UiState/list/item mới (copy/map/update)
    -> StateFlow phát giá trị mới
    -> collectAsStateWithLifecycle
    -> Compose cập nhật UI
~~~

Dữ liệu bền vững đi qua repository/Room; đồng bộ nền đi qua WorkManager. Những tầng đó không thay đổi nguyên tắc **không sửa âm thầm object mutable rồi kỳ vọng UI tự quan sát**.

Nguồn tham khảo chính thức:

1. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): snapshot state, `remember`, `mutableStateOf`, `rememberSaveable` và state hoisting.
2. [Android Developers — Manage state in Compose](https://developer.android.com/develop/ui/compose/state-hoisting): sở hữu state, event và state holder.
3. [Android Developers — Stability in Compose](https://developer.android.com/develop/ui/compose/performance/stability): ý nghĩa stability và dữ liệu bất biến trong Compose.
4. [Android Developers — Fix stability issues](https://developer.android.com/develop/ui/compose/performance/stability/fix): các lưu ý về collection và kiểu dữ liệu ổn định.
5. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): tạo và thu thập trạng thái trong ViewModel.
6. [Android Developers — Kotlin Flow in Android](https://developer.android.com/kotlin/flow): cách dòng dữ liệu kết nối với UI.
7. [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu lưu bền vững và Flow từ DAO.
8. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): đồng bộ nền có ràng buộc khi người dùng rời ứng dụng.

*Ghi chú thực hành:* Các đoạn code là những ví dụ tự chứa theo từng mục. Khi ghép vào ứng dụng thực, cần cấu hình dependency Compose, Material, Lifecycle/StateFlow, Room và công cụ kiểm thử phù hợp; đồng thời xem lại package, import và cơ chế khởi tạo ViewModel bằng factory hoặc dependency injection.
