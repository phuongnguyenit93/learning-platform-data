# Chuyển từ danh sách một cột sang hai khung danh sách và chi tiết

Một ứng dụng học Android thường có màn hình **danh sách ghi chú**. Trên điện thoại nhỏ, người học xem danh sách rồi chạm vào một ghi chú để mở chi tiết toàn màn hình. Khi ứng dụng chạy trên tablet, thiết bị gập được mở rộng hoặc cửa sổ desktop đủ rộng, màn hình có thể hiện **hai khung cạnh nhau**: danh sách bên trái và chi tiết ghi chú đang chọn bên phải. Người dùng không cần quay lại danh sách mỗi khi muốn xem ghi chú khác.

Đây là mẫu **list–detail** trong chương **Bố cục thích ứng** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, nơi ứng dụng được phát triển bằng **Kotlin và Jetpack Compose**, dữ liệu màn hình được tổ chức qua **ViewModel/StateFlow**, ghi chú lưu trong **Room**, còn **WorkManager** đồng bộ thay đổi khi có mạng. Bài học tập trung vào việc **chuyển từ bố cục một khung sang hai khung mà không làm mất định danh ghi chú đang chọn hoặc bản nháp đang sửa**.

## 1. Hiểu đúng mẫu list–detail

Cùng một dữ liệu, nhưng cách phân chia không gian khác nhau:

~~~text
Cửa sổ hẹp — ban đầu            Cửa sổ hẹp — sau khi chọn
┌───────────────────────┐      ┌───────────────────────┐
│ Danh sách ghi chú     │      │ ‹ Trở lại danh sách   │
│                       │      │                       │
│ • Kotlin và Flow      │  →   │ Kotlin và Flow        │
│ • Room offline        │      │                       │
│ • WorkManager         │      │ Nội dung ghi chú...   │
└───────────────────────┘      └───────────────────────┘

Cửa sổ đủ rộng — sau khi chọn
┌──────────────────────┬─────────────────────────────────┐
│ Danh sách ghi chú    │ Chi tiết ghi chú                │
│                      │                                 │
│ • Kotlin và Flow  ◀  │ Kotlin và Flow                  │
│ • Room offline       │                                 │
│ • WorkManager        │ Nội dung ghi chú...             │
└──────────────────────┴─────────────────────────────────┘
~~~

**Khung** (*pane*) là vùng nội dung có vai trò riêng:

- **List pane:** trình bày các ghi chú, cho phép tìm kiếm, lọc, chọn mục. Có thể dùng `LazyColumn`.
- **Detail pane:** đọc hoặc sửa một ghi chú được chọn. Trong ứng dụng học tập có thể gồm tiêu đề, nội dung, nhãn và nút Lưu.
- **Optional extra pane:** các thông tin hỗ trợ khác, chẳng hạn lịch sử phiên bản; bài này chỉ cần **list** và **detail**.

**Bố cục thích ứng** (*adaptive*) không đơn thuần là làm hai cột trên tablet. Ứng dụng phải điều chỉnh **số khung hiển thị, điều hướng, thứ tự ưu tiên, thao tác Back và trạng thái đang chọn** khi kích thước vùng hiển thị thay đổi trong lúc đang chạy.

| Đặc điểm | Một khung | Hai khung |
| --- | --- | --- |
| Vùng hiển thị | Danh sách **hoặc** chi tiết | Danh sách **và** chi tiết |
| Chọn ghi chú | Điều hướng từ list sang detail | Đổi nội dung khung detail, list vẫn nhìn thấy |
| Back | Từ detail trở lại list | Theo chính sách back của bộ điều hướng; không mặc định Back phải xóa lựa chọn |
| Chưa chọn ghi chú | Hiển thị danh sách | Giữ danh sách và vùng chi tiết trống/câu hướng dẫn |
| Ghi chú được chọn | Được thể hiện bằng detail đang mở | Nên tô dấu dòng đang chọn ở list |
| Dữ liệu nghiệp vụ | Cùng Repository/Room | **Cùng** Repository/Room; không nhân đôi kho dữ liệu |

Điều quan trọng là **một thiết kế dữ liệu và điều hướng**, không phải tạo hai màn hoàn toàn độc lập với hai bản ghi chú khác nhau.

## 2. Quyết định theo kích thước cửa sổ, không theo loại thiết bị

Không dùng điều kiện kiểu “`isTablet` thì có hai cột”. Tablet ở chế độ chia đôi màn hình có thể chỉ còn không gian hẹp; điện thoại gập khi mở có thể có cửa sổ rộng. Android cung cấp **window size classes** để mô tả **vùng cửa sổ thực sự dành cho ứng dụng**.

Các mốc tham khảo của kích thước chiều rộng:

| Window width size class | Chiều rộng cửa sổ | Gợi ý cho list–detail |
| --- | --- | --- |
| **Compact** | Dưới 600 dp | Thường ưu tiên một khung |
| **Medium** | Từ 600 dp đến dưới 840 dp | Cân nhắc một khung hoặc hai khung theo chiều cao, loại nội dung và yêu cầu tối thiểu |
| **Expanded** | Từ 840 dp đến dưới 1200 dp | Thường có thể bố trí list và detail song song |
| **Large** | Từ 1200 dp đến dưới 1600 dp | Hai khung có không gian rộng hơn, có thể cân chỉnh độ rộng hợp lý |
| **Extra large** | Từ 1600 dp trở lên | Hai khung và khả năng mở rộng nội dung nếu thực sự cần |

Đơn vị **dp** là mật độ pixel độc lập; không thay bằng số pixel màn hình. Chiều cao cũng cần xem xét: một cửa sổ ngang nhưng rất thấp có thể không thích hợp để trình bày hai vùng nội dung đầy đủ. Các mốc này là **quy tắc phân loại**, không phải mệnh lệnh “mọi cửa sổ từ 600 dp phải có hai khung”.

Một cửa sổ có thể thay đổi khi người dùng:

1. Xoay thiết bị.
2. Chuyển sang hoặc rời **split screen/multi-window**.
3. Gập/mở thiết bị có bản lề.
4. Kéo thay đổi kích thước cửa sổ trên ChromeOS hoặc môi trường desktop.
5. Kết nối màn hình ngoài, thay đổi mật độ hiển thị hoặc độ phóng đại.

Vì vậy, đừng chụp kích thước một lần ở `onCreate` rồi giữ nó mãi trong singleton. Hãy để dữ liệu kích thước trở thành **đầu vào trạng thái** và cho Compose cập nhật giao diện khi cửa sổ thay đổi.

### Đọc thông tin thích ứng trong Compose

Thư viện **Material 3 Adaptive** cung cấp hàm đọc thông tin cửa sổ:

~~~kotlin
import androidx.compose.material3.adaptive.currentWindowAdaptiveInfo
import androidx.compose.runtime.Composable

@Composable
fun WindowInfoExample() {
    val adaptiveInfo = currentWindowAdaptiveInfo()
    val windowSizeClass = adaptiveInfo.windowSizeClass

    // Sử dụng windowSizeClass để ra quyết định cấp cao.
    // Với list–detail thực tế, nên để adaptive scaffold
    // xử lý thêm hướng đặt pane và các đặc điểm thiết bị.
}
~~~

Ví dụ này minh họa cách truy cập thông tin, chưa phải một layout hoàn chỉnh. Trong ứng dụng thực, **Material 3 Adaptive list–detail scaffold** thường phù hợp hơn việc tự viết một loạt điều kiện kích thước; nó tính đến chỉ dẫn bố cục và các đặc điểm của cửa sổ, bao gồm tư thế thiết bị gập, theo khả năng của phiên bản thư viện. Khi thay đổi phiên bản Jetpack, hãy đối chiếu các API tương ứng vì giao diện thư viện Adaptive còn phát triển.

## 3. Giữ một mô hình dữ liệu chung cho cả hai chế độ

Màn danh sách cần thông tin tóm tắt, màn chi tiết cần toàn bộ bản ghi. Ví dụ:

~~~kotlin
data class NoteSummary(
    val id: String,
    val title: String,
    val preview: String
)

data class StudyNote(
    val id: String,
    val title: String,
    val content: String,
    val updatedAtMillis: Long
)
~~~

**`id` là liên kết giữa hai khung.** Không chuyển toàn bộ `StudyNote` qua một đường điều hướng chỉ để mở chi tiết; object có thể lớn, có thể nhanh lỗi thời khi Room hoặc máy chủ cập nhật. Danh sách gửi **`noteId`**, còn Repository tải nội dung chi tiết theo ID này.

~~~mermaid
flowchart TD
    A["Room / DAO"] --> B["NotesRepository"]
    B --> C["Flow danh sách tóm tắt"]
    B --> D["Flow chi tiết theo noteId"]
    C --> E["ViewModel trạng thái list"]
    D --> F["ViewModel trạng thái detail"]
    E --> G["List pane"]
    F --> H["Detail pane"]
    G --> I["Chọn noteId"]
    I --> J["Navigator / trạng thái lựa chọn"]
    J --> H
~~~

**Một nguồn dữ liệu bền vững:** Khi hai khung cùng hiển thị, không nên tạo một “bản ghi chú của list” và một “bản ghi chú của detail” rồi tự đồng bộ chúng thủ công. Cả hai nên nhận snapshot từ Repository/Room. Khi người học sửa và Save thành công, Room cập nhật và các luồng quan sát liên quan phản ánh dữ liệu mới.

### Ví dụ DAO với Room

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "study_notes")
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val content: String,
    val updatedAtMillis: Long
)

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM study_notes ORDER BY updatedAtMillis DESC"
    )
    fun observeAll(): Flow<List<NoteEntity>>

    @Query("SELECT * FROM study_notes WHERE id = :noteId")
    fun observeById(noteId: String): Flow<NoteEntity?>
}
~~~

Lưu ý `Flow<NoteEntity?>` có thể phát `null` khi ID không tồn tại. Màn chi tiết cần trạng thái **Loading**, **NotFound** và **Ready**, không hiển thị vô hạn “Đang tải” nếu bản ghi thực sự đã bị xóa. Nếu dữ liệu phân tách theo tài khoản, Repository phải kiểm tra quyền và lọc theo người dùng hiện hành; mã ID riêng lẻ không đủ để phân quyền.

## 4. Cách làm khuyến nghị: NavigableListDetailPaneScaffold

Android cung cấp **`NavigableListDetailPaneScaffold`** trong Material 3 Adaptive Navigation. Nó kết hợp `ListDetailPaneScaffold` với bộ điều hướng nội bộ giữa các pane và hỗ trợ hành vi Back thích ứng.

Thay vì tự viết “nếu là tablet thì Row, nếu là phone thì NavHost”, ta định nghĩa **list pane** và **detail pane** một lần. Scaffold quyết định bố trí thích hợp dựa trên thông tin cửa sổ.

### Thêm dependency

Kotlin DSL trong file module ứng dụng (dùng **các phiên bản tương thích** được khai báo qua version catalog hoặc BOM/chính sách quản lý phụ thuộc của dự án):

~~~kotlin
dependencies {
    implementation("androidx.compose.material3.adaptive:adaptive:<version>")
    implementation("androidx.compose.material3.adaptive:adaptive-layout:<version>")
    implementation("androidx.compose.material3.adaptive:adaptive-navigation:<version>")
}
~~~

`<version>` ở đây là chỗ điền phiên bản tương thích, không phải chuỗi phiên bản được copy nguyên để build. Tài liệu Android về list–detail yêu cầu dòng thư viện tương ứng ít nhất phiên bản đã hỗ trợ `NavigableListDetailPaneScaffold`; hãy kiểm tra **phiên bản thư viện Adaptive đang dùng** và API mới nhất trong tài liệu. Dự án cũng phải có Compose Material 3/Lifecycle và cấu hình Kotlin/Android phù hợp.

### Ví dụ cấu trúc list–detail

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.material3.adaptive.layout.AnimatedPane
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffoldRole
import androidx.compose.material3.adaptive.navigation.NavigableListDetailPaneScaffold
import androidx.compose.material3.adaptive.navigation.rememberListDetailPaneScaffoldNavigator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import kotlinx.coroutines.launch

@Composable
fun NotesListDetailWorkspace(
    notes: List<NoteSummary>,
    onShowDetail: @Composable (noteId: String) -> Unit
) {
    // String là contentKey đơn giản, lưu được trong Bundle.
    val navigator = rememberListDetailPaneScaffoldNavigator<String>()
    val scope = rememberCoroutineScope()

    val selectedId = navigator.currentDestination?.contentKey

    NavigableListDetailPaneScaffold(
        navigator = navigator,
        listPane = {
            AnimatedPane {
                LazyColumn {
                    items(
                        items = notes,
                        key = { it.id }
                    ) { note ->
                        ListItem(
                            headlineContent = { Text(note.title) },
                            supportingContent = { Text(note.preview) },
                            modifier = Modifier.clickable {
                                scope.launch {
                                    navigator.navigateTo(
                                        ListDetailPaneScaffoldRole.Detail,
                                        note.id
                                    )
                                }
                            }
                        )
                    }
                }
            }
        },
        detailPane = {
            AnimatedPane {
                if (selectedId == null) {
                    Text("Chọn một ghi chú để xem chi tiết")
                } else {
                    // Đưa noteId vào nội dung chi tiết/Repository.
                    onShowDetail(selectedId)
                }
            }
        }
    )
}
~~~

**Phạm vi của đoạn mã:** Đây là ví dụ giảng giải về điều hướng pane, giả định `NoteSummary` đã được định nghĩa và `onShowDetail(id)` gọi một Composable của ứng dụng biết tải chi tiết từ Repository. Để tích hợp sản phẩm thật, cần xử lý focus, accessibility, dấu chọn, trạng thái Loading/NotFound, Back và tình huống ghi chú bị xóa. Không coi đoạn này là toàn bộ ứng dụng sẵn sàng phát hành.

Những điểm chính:

1. `rememberListDetailPaneScaffoldNavigator<String>()` giữ lịch sử điều hướng nội bộ và content key là **mã ghi chú**. Kiểu content key phải có khả năng được lưu vào Bundle để hỗ trợ phục hồi trạng thái; `String` đáp ứng điều đó.
2. `ListDetailPaneScaffoldRole.Detail` xác định đích là khung chi tiết.
3. `navigateTo(...)` là **suspend function**, vì vậy mẫu dùng `rememberCoroutineScope().launch` khi người dùng nhấn một hàng.
4. `AnimatedPane` cung cấp cách trình bày và chuyển động pane theo cơ chế scaffold.
5. Khi cửa sổ hẹp, người dùng có thể điều hướng giữa list và detail. Khi cửa sổ rộng, scaffold có thể hiển thị hai pane cạnh nhau mà không phải thay toàn bộ cây màn hình.
6. `selectedId` lấy từ trạng thái navigator, không phải một biến “đang chọn” mới tạo riêng trong từng pane.

Khi mở đường dẫn sâu (*deep link*) vào một ghi chú, cần thiết lập **đích chi tiết trong lịch sử điều hướng** theo cơ chế phù hợp hoặc tích hợp với hệ thống điều hướng cấp ứng dụng. Không chỉ đặt một biến chọn trong ViewModel mà bỏ qua navigator, vì trên cửa sổ một khung navigator có thể vẫn đang hiển thị list.

### Nội dung detail nên nhận ID, không chỉ một bản sao object

Một Composable detail có thể đọc trạng thái từ ViewModel chuyên trách:

~~~kotlin
@Composable
fun NoteDetailRoute(
    noteId: String,
    state: NoteDetailUiState,
    onSave: (String) -> Unit
) {
    // state phải tương ứng với noteId đang yêu cầu.
    // Ví dụ minh họa hợp đồng và nội dung:
    when (state) {
        NoteDetailUiState.Loading -> Text("Đang tải ghi chú")
        NoteDetailUiState.NotFound -> Text("Ghi chú không tồn tại")
        is NoteDetailUiState.Ready -> {
            Text(state.note.title)
            // Các trường nhập liệu và nút Lưu của ứng dụng
            // được tổ chức theo bản nháp từ ViewModel.
        }
    }
}
~~~

Đoạn trên dùng `NoteDetailUiState` như kiểu ứng dụng cần khai báo, ví dụ bằng một `sealed interface` gồm Loading/NotFound/Ready; `onSave` là điểm mở rộng được truyền vào khi tích hợp với ViewModel. Tránh để `onSave` bị gọi tự động chỉ vì pane được tạo lại.

Nếu cùng một ViewModel detail được dùng cho nhiều ID liên tiếp, nó phải thay đổi nguồn dữ liệu một cách có kiểm soát (ví dụ `selectedNoteId.flatMapLatest { id -> repository.observeNote(id) }`) để tránh kết quả của ghi chú cũ hiện trên ghi chú mới. Nếu tạo ViewModel theo ID, cần có factory/owner/key thích hợp; đổi ID không phải lúc nào cũng tự tạo một instance ViewModel mới.

## 5. Điều hướng Back khi chỉ một pane và khi có hai pane

**Back** là phần dễ sai nhất khi chuyển từ một cột sang hai khung. Trên màn hẹp, Back từ detail thường quay về list. Trên màn rộng, khi list và detail cùng hiển thị, Back không nhất thiết phải đưa người dùng về “chỉ list”; điều đó còn phụ thuộc ngữ nghĩa lịch sử điều hướng và đích cấp ứng dụng.

Material 3 Adaptive Navigation cung cấp các chính sách, trong đó:

- **`PopUntilScaffoldValueChange`** (mặc định được khuyến nghị cho nhiều trường hợp): ưu tiên quay về trạng thái có cấu trúc pane khác. Trong chế độ một khung, Back từ detail có thể về list. Trong chế độ hai khung, chỉ đổi nội dung detail không đổi cấu trúc, nên Back có thể rời màn/đích hiện tại thay vì lần lượt quay lại từng mục.
- **`PopUntilContentChange`**: ưu tiên quay về nội dung chi tiết trước đó, kể cả khi hai pane vẫn đang hiển thị.
- **`PopUntilCurrentDestinationChange`**: ưu tiên đổi đích điều hướng hiện tại.
- **`PopLatest`**: loại bản ghi điều hướng mới nhất; cần thử kỹ khi thay đổi kích thước giữa chừng.

**Chọn chính sách Back theo trải nghiệm người học**, không chỉ theo màn hình hẹp hay rộng. Ví dụ muốn chạm “Room” rồi “Flow” và Back quay lại “Room” thì chọn chính sách dựa nội dung. Muốn Back trên tablet thoát vùng list–detail về danh mục khóa học thì chính sách mặc định có thể phù hợp.

Tránh duy trì **hai back stack độc lập** mà không có quy ước: một của Navigation Compose cấp ứng dụng và một của pane navigator. Nếu cả hai cùng bắt Back không có phân quyền rõ, người dùng có thể phải nhấn hai lần hoặc quay về sai vị trí.

## 6. Giữ lựa chọn và bản nháp khi cửa sổ thay đổi

Giả sử người học đang sửa `note-17` trên tablet. Khi thu nhỏ cửa sổ từ hai khung về một khung, ứng dụng không được tự chọn `note-01` vì đó là hàng đầu tiên, và không được mất nội dung vừa nhập.

Hãy tách ba lớp trạng thái:

| Trạng thái | Ví dụ | Nơi giữ |
| --- | --- | --- |
| **Đích điều hướng** | “Chi tiết của `note-17`” | Navigator/route chứa ID; lưu được cho phục hồi |
| **Dữ liệu đã lưu** | Tiêu đề, nội dung, ngày cập nhật của `note-17` | Room qua Repository |
| **Bản nháp chưa lưu** | Tiêu đề người dùng vừa gõ, con trỏ, trường đang focus | ViewModel/SavedStateHandle cho giá trị nhỏ; Room draft nếu cần bền vững |

**Mã ghi chú là đầu vào bất biến của thao tác truy vấn.** Không truyền nguyên một object `NoteEntity` rồi tin rằng nó luôn mới khi cửa sổ đổi từ một khung sang hai khung.

### Quy tắc thực tế

1. Khi chọn mục, cập nhật đích điều hướng bằng **ID**, không bằng vị trí dòng (index). Thứ tự list có thể đổi do lọc, tìm kiếm hoặc Room phát bản ghi mới.
2. Nếu cửa sổ mở rộng, render list và detail theo đích đang chọn. Nếu thu hẹp, hiển thị **pane đang được điều hướng tới** thay vì luôn ép list và làm mất ngữ cảnh.
3. Không xóa `selectedNoteId` chỉ vì chuyển size class.
4. Với form đang sửa, phân biệt **bản lưu trong Room** và **draft của người dùng**. Đổi bố cục không được gọi tự động `onSave` hoặc bỏ draft.
5. `rememberSaveable`/`SavedStateHandle` hỗ trợ phục hồi trạng thái nhỏ trong những tình huống hệ thống cho phép; không phải kho dữ liệu dài hạn cho bản nháp lớn.
6. Nếu người dùng rời màn hoặc app khởi động hoàn toàn mới, cần cơ chế **autosave draft vào Room** khi yêu cầu bảo toàn nội dung chưa lưu.
7. Khi ghi chú bị xóa hoặc tài khoản đổi, chi tiết phải có trạng thái NotFound/NoAccess; không hiển thị dữ liệu riêng tư cũ từ cache.

### Nguy cơ khi tách hai màn độc lập không chia state

Giải pháp không tốt:

~~~text
if (wide) {
    TabletNotesScreen(remember { mutableStateOf(firstNote) })
} else {
    PhoneNotesScreen(remember { mutableStateOf(firstNote) })
}
~~~

Khi `wide` đổi, nhánh Composable có thể rời composition và state dùng `remember` chỉ trong nhánh bị mất. Nếu cả hai nhánh cùng mặc định chọn phần tử đầu tiên, màn trở lại sai ghi chú. Nếu mỗi nhánh có bản draft riêng, nội dung người dùng gõ ở chế độ này có thể không có ở chế độ kia.

Cách bền vững hơn là **state được hoist lên trên chỗ rẽ layout**, hoặc để navigator và ViewModel ở scope thích hợp, rồi **truyền cùng nguồn state** xuống những pane hiện hành.

## 7. Ví dụ nền tảng tự viết: BoxWithConstraints và một/two pane

Để hiểu điều kiện chuyển đổi bên dưới scaffold, có thể tự làm một ví dụ thu nhỏ. Mẫu này **chủ ý giản lược**: giả định màn cần tối thiểu 840 dp chiều rộng và 480 dp chiều cao để đặt hai khung, chưa xử lý bản lề/occlusion và animation. Dự án phát hành nên ưu tiên adaptive scaffold hoặc xử lý posture chi tiết.

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun SimpleAdaptiveNotes(
    listPane: @Composable (onSelect: (String) -> Unit) -> Unit,
    detailPane: @Composable (noteId: String) -> Unit
) {
    // State chung nằm ngoài nhánh một/hai pane.
    var selectedId by rememberSaveable { mutableStateOf<String?>(null) }

    BoxWithConstraints(modifier = Modifier.fillMaxSize()) {
        val twoPane = maxWidth >= 840.dp && maxHeight >= 480.dp

        BackHandler(enabled = !twoPane && selectedId != null) {
            selectedId = null
        }

        if (twoPane) {
            Row(Modifier.fillMaxSize()) {
                Box(Modifier.weight(0.36f)) {
                    listPane { id -> selectedId = id }
                }
                Box(Modifier.weight(0.64f)) {
                    val id = selectedId
                    if (id == null) {
                        Text("Chọn ghi chú ở bên trái")
                    } else {
                        detailPane(id)
                    }
                }
            }
        } else {
            val id = selectedId
            if (id == null) {
                listPane { noteId -> selectedId = noteId }
            } else {
                detailPane(id)
            }
        }
    }
}
~~~

Trong ví dụ này:

- `BoxWithConstraints` cung cấp **ràng buộc kích thước thực sự của vùng đặt layout**; nó tốt hơn việc đo pixel màn hình vật lý một lần.
- `rememberSaveable` giữ một `String?` nhỏ cho lựa chọn trong phạm vi state của Composable khi Compose có cơ chế lưu/phục hồi phù hợp.
- Khi cửa sổ rộng, `Row` chia không gian cho list/detail theo trọng số `0.36/0.64`. Đây là giá trị minh họa, không phải tỷ lệ chuẩn bắt buộc.
- Khi cửa sổ hẹp, `BackHandler` quay từ detail về list. Khi hai pane hiển thị, ví dụ để Back cho luồng điều hướng phía trên; sản phẩm cần chính sách rõ ràng.
- Trong ví dụ tự viết này, nội dung danh sách được cung cấp qua `listPane`; Composable cha đọc danh sách từ ViewModel/Room rồi truyền vào implementation của lambda đó. Không tạo một danh sách dữ liệu riêng cho từng chế độ kích thước.

**Giới hạn kỹ thuật cần nhớ:** Đây không phải bản thay thế đầy đủ cho `NavigableListDetailPaneScaffold`. Một bản tự viết còn phải giải quyết foldable hinge, animation, Back phức tạp, focus khi thay pane, accessibility, scroll và phục hồi route từ deep link. Chỉ dùng ví dụ này để hiểu **state đặt ở trên điểm rẽ layout** và việc chọn ngưỡng phải dựa trên khả năng chứa nội dung.

## 8. Tích hợp ViewModel/StateFlow để chọn và sửa ghi chú

State nghiệp vụ nên độc lập với số pane. Một ViewModel có thể lưu **ID hiện hành** và quan sát chi tiết từ Room:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn

sealed interface DetailUiState {
    data object NoSelection : DetailUiState
    data object Loading : DetailUiState
    data object NotFound : DetailUiState
    data class Ready(val note: NoteEntity) : DetailUiState
}

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteSummary>>
    fun observeNote(noteId: String): Flow<NoteEntity?>
}

@OptIn(ExperimentalCoroutinesApi::class)
class NotesViewModel(
    private val savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository
) : ViewModel() {
    private val selectedIdFlow =
        savedStateHandle.getStateFlow<String?>("selectedNoteId", null)

    val selectedNoteId: StateFlow<String?> = selectedIdFlow

    val notes: StateFlow<List<NoteSummary>> =
        repository.observeNotes()
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                emptyList()
            )

    val detail: StateFlow<DetailUiState> =
        selectedIdFlow
            .flatMapLatest { id ->
                if (id == null) {
                    flowOf<DetailUiState>(DetailUiState.NoSelection)
                } else {
                    repository.observeNote(id)
                        .map<NoteEntity?, DetailUiState> { note ->
                            if (note == null) DetailUiState.NotFound
                            else DetailUiState.Ready(note)
                        }
                        .onStart { emit(DetailUiState.Loading) }
                }
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                DetailUiState.NoSelection
            )

    fun selectNote(noteId: String) {
        require(noteId.isNotBlank()) { "noteId không được để trống" }
        savedStateHandle["selectedNoteId"] = noteId
    }
}
~~~

**Chú ý:** Đoạn ViewModel minh họa cách **lưu và đổi ID nghiệp vụ** qua `SavedStateHandle`, dùng `flatMapLatest` để chuyển sang luồng Room của ID mới, và phân biệt Loading/NotFound/Ready. Chưa có triển khai DAO, database, DI hay thao tác Save trong ví dụ; cần kết nối các thành phần này khi xây dựng ứng dụng thật.

Nếu dùng **navigator của `NavigableListDetailPaneScaffold` làm nguồn sự thật cho lựa chọn**, tránh tạo một selected ID thứ hai mà không đồng bộ. Hai phương án có thể áp dụng tùy ứng dụng:

- **Scaffold navigator làm chủ lựa chọn pane:** Khi navigator có `contentKey`, truyền ID vào detail ViewModel/Repository, ưu tiên kiểm soát trạng thái điều hướng trong navigator.
- **ViewModel làm chủ lựa chọn nghiệp vụ:** Navigator nhận ID từ sự kiện chọn và cập nhật đích hiển thị; ViewModel lưu ID cho việc quan sát dữ liệu và bản nháp. Cần hợp đồng đồng bộ khi Back, deep link và process recreation, không chỉ cập nhật ở sự kiện click.

Trong cả hai trường hợp, **Room không phụ thuộc số pane**, còn bản nháp phải gắn với `noteId` để không bị dùng nhầm khi chuyển giữa hai ghi chú.

## 9. Tablet, thiết bị gập và vùng bản lề

Khi hai pane nằm cạnh nhau, chiều rộng đủ lớn vẫn có thể **không** cho phép đặt nội dung xuyên qua bản lề hoặc vùng bị che. Trên thiết bị gập, cần kiểm tra **posture và separating hinge**; Material 3 Adaptive tính chỉ dẫn bố cục từ thông tin cửa sổ, giúp bố trí pane phù hợp hơn giải pháp `Row` tự viết.

Các rủi ro:

- **Bản lề che nội dung:** TextField hoặc nút Lưu nằm đúng vùng không tương tác.
- **Màn hơi rộng nhưng rất thấp:** Hai pane không còn không gian đọc, bàn phím ảo chiếm gần hết chiều cao.
- **Độ phóng đại chữ lớn:** Danh sách hai cột trông đủ chỗ ở font nhỏ nhưng bị cắt chữ ở font scale lớn.
- **Cửa sổ thay đổi liên tục:** State local trong một nhánh layout có thể mất khi chuyển nhánh.
- **Chạm và bàn phím:** Người dùng sử dụng keyboard/trackpad cần chọn mục, trở lại list và lưu ghi chú rõ ràng.

**Không khóa xoay màn hoặc cấm resize chỉ để tránh viết adaptive layout.** Các nền tảng mới và thiết bị màn lớn có thể áp dụng cách xử lý khác với giả định của ứng dụng về hướng màn; hướng bền vững là làm giao diện chịu được thay đổi cửa sổ và kiểm thử trên thiết bị thực hoặc emulator tương ứng.

## 10. List–detail và vòng đời dữ liệu khi offline

Ứng dụng học tập có thể cho phép ghi chú offline. Khi người học sửa `note-17` ở detail pane:

1. **ViewModel** giữ bản nháp và `SaveStatus` của đúng ghi chú.
2. Khi người dùng nhấn **Lưu**, Repository ghi bản mới vào **Room** và ghi nhận thay đổi cần đồng bộ.
3. **Flow** từ Room phát dữ liệu mới; list pane hiển thị tiêu đề mới, detail pane hiển thị nội dung mới.
4. Nếu mạng không có, **WorkManager** thực hiện đồng bộ sau theo ràng buộc phù hợp; việc hiển thị hai khung không làm thay đổi trách nhiệm đó.
5. Nếu đổi từ hai pane sang một pane giữa lúc lưu, thao tác phải tiếp tục theo **scope của ViewModel/Repository**, không phụ thuộc một coroutine chỉ sống trong Composable bị gỡ.

Nếu bản nháp chỉ ở `remember` trong detail pane, khi điều hướng sang list hoặc thay đổi layout, bản nháp có thể mất. Chọn một trong các chính sách rõ ràng:

- **Lưu theo nút Save:** Khi rời detail có bản nháp chưa lưu, hiển thị xác nhận lưu/bỏ/tiếp tục; giữ draft tại scope phù hợp.
- **Autosave draft:** Ghi bản nháp xuống bảng riêng ở Room khi người dùng ngừng gõ hoặc theo giao dịch phù hợp; có trạng thái “đang lưu nháp”.
- **Lưu tức thì:** Ghi từng thay đổi hợp lệ theo chiến lược debounce và giao dịch; cần kiểm soát xung đột, không tự gửi mọi ký tự lên máy chủ.

`SavedStateHandle` chỉ dùng tốt cho trạng thái nhỏ; nó không thay thế Room khi cần giữ ghi chú dài qua việc ứng dụng bị đóng hẳn hoặc tiến trình bị kết thúc trước lúc lưu state.

## 11. Kiểm thử chuyển một khung ↔ hai khung

Việc chọn hai pane không thể xác nhận chỉ bằng ảnh tablet nằm ngang. Cần kiểm thử các **điểm chuyển đổi** và hành vi người dùng:

| Kịch bản | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Compact portrait | Mở danh sách rồi chọn `note-17` | Detail chiếm vùng nội dung, Back trở về list |
| Expanded landscape | Mở cùng tập ghi chú | Danh sách và detail nằm cạnh nhau nếu không gian phù hợp |
| Không có lựa chọn | Mở trên cửa sổ rộng | List hiển thị; detail hướng dẫn “Chọn ghi chú”, không tự sửa một mục bất kỳ |
| Chọn hai ghi chú liên tiếp | Chọn `note-17` rồi `note-18` | Detail phản ánh đúng ID mới; list đánh dấu mục đang chọn |
| Thu hẹp cửa sổ khi đang xem detail | Từ expanded kéo về compact | Giữ ngữ cảnh `note-18`; không tự chọn ghi chú đầu |
| Mở rộng lại | Kéo từ compact sang expanded | List và detail phù hợp với ID đang chọn |
| Xoay máy khi đang nhập draft | Nhập tiêu đề chưa lưu rồi xoay | Bản nháp không bị mất hoặc lưu nhầm ghi chú |
| Chia đôi màn hình | Thu nhỏ vùng khả dụng của app | Không tràn nội dung; khi cần chỉ còn một pane |
| Thiết bị gập | Gập/mở, đổi posture | Pane không đặt thành phần tương tác qua vùng bản lề |
| Độ phóng đại chữ lớn | Tăng font/display size | Không cắt nút Save, danh sách vẫn cuộn được |
| Bàn phím ảo hiện | Chạm vào ô nội dung | Detail còn khả năng cuộn và truy cập thao tác Lưu |
| Back trên một pane | Đang ở detail | Trở về list theo chính sách navigator |
| Back trên hai pane | Đang chọn note thứ hai | Theo chính sách back được thiết kế, không nhảy ngẫu nhiên |
| Ghi chú bị xóa từ nguồn khác | Xóa `note-17` trong Room | Detail hiển thị NotFound; không lưu đè mục đã xóa |
| Không có mạng | Sửa và Save ghi chú | Room chứa bản mới, list/detail cập nhật và đồng bộ chờ |
| Process death/relaunch | Có ghi chú đã lưu, quay lại màn | Truy vấn lại theo ID khi state điều hướng được phục hồi; không dựa vào object RAM |

### Các điểm cần thử gần ngưỡng

Với bộ phân loại size class cơ bản, chạy các trường hợp khoảng **599, 600, 839 và 840 dp**, thêm trường hợp chiều cao compact và các độ rộng lớn hơn. Với **adaptive scaffold**, kết quả chính xác còn phụ thuộc chỉ dẫn pane, kích thước thực và folding posture, vì vậy **không hardcode kỳ vọng “600 dp luôn đúng hai pane”**.

Trong Compose UI test, tách logic thành các Composable nhận state và kích thước có thể kiểm soát. Kiểm tra **ngữ nghĩa** như sự tồn tại của nút/list row/detail pane, trạng thái chọn và hành vi Back, thay vì chỉ so snapshot pixel. Các trường hợp foldable hinge, đa cửa sổ, process death và IME vẫn cần kiểm tra trên emulator/thiết bị phù hợp.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm |
| --- | --- | --- |
| Xét “tablet hay phone” thay vì vùng cửa sổ | Tablet split-screen hẹp vẫn bị ép hai pane | Dùng window size class/adaptive info |
| Dùng `screenWidthPx` mà không quy đổi dp | Ngưỡng sai ở mật độ màn hình khác | Dùng dp hoặc size class |
| Giữ state riêng trong nhánh `if (wide)` | Thu nhỏ cửa sổ làm mất ghi chú đang chọn hoặc bản nháp | Hoist state lên trên nhánh hoặc dùng navigator/ViewModel |
| Chọn item bằng vị trí trong list | Đổi sort/filter khiến ID tương ứng thay | Dùng `noteId` ổn định |
| Truyền cả Room entity vào route | Dữ liệu cũ, bundle lớn hoặc khó phục hồi | Truyền ID rồi đọc Room |
| Tự tạo hai Repository/nguồn dữ liệu cho hai pane | Danh sách và detail không nhất quán | Dùng cùng tầng Repository/Room |
| Mỗi pane tạo một nav stack không phối hợp | Back hoạt động khó dự đoán | Dùng navigator hỗ trợ list–detail và quy ước Back |
| Ép hai pane ở cửa sổ thấp | Nội dung chật, bàn phím che nút | Tính cả chiều cao/posture |
| Không có trạng thái khi chưa chọn | Detail trống khó hiểu hoặc crash vì ID null | Hiển thị empty state có hướng dẫn |
| Lưu nháp chỉ bằng `remember` trong detail | Thay layout hoặc navigation làm mất draft | ViewModel/SavedStateHandle/Room draft theo mức bền vững cần thiết |
| Chạy Save trong `LaunchedEffect(selectedId)` | Đổi mục hoặc re-entry có thể ghi lặp | Lưu do sự kiện người dùng/Repository |
| Coi WorkManager là thành phần UI | Giao diện phải mở thì mới đồng bộ | Worker đọc outbox bền vững độc lập UI |

## 13. Bài thực hành: xây màn ghi chú thích ứng

**Bối cảnh:** Ứng dụng học Android có các ghi chú đã lưu trong Room:

| ID | Tiêu đề | Trích đoạn |
| --- | --- | --- |
| `note-17` | Kotlin và Flow | Quan sát dữ liệu thay đổi |
| `note-18` | Room offline | Lưu dữ liệu cục bộ |
| `note-19` | WorkManager | Đồng bộ khi có mạng |

Yêu cầu sản phẩm:

1. Cửa sổ **compact** chỉ hiện một pane. Chọn `note-18` mở detail; Back về list.
2. Cửa sổ **expanded** đủ cao hiện hai pane. Chọn `note-18` làm dòng được đánh dấu; detail bên phải hiện đúng ghi chú.
3. Khi cửa sổ chuyển expanded → compact → expanded, **vẫn chọn `note-18`**, không nhảy sang `note-17`.
4. Khi người dùng đang sửa nội dung `note-18` mà chưa nhấn Save, chuyển kích thước **không được làm mất draft**.
5. Khi Save lúc không có mạng, Room phải giữ bản mới. Công việc đồng bộ sau đó không phụ thuộc màn detail còn mở.
6. Nếu `note-18` bị xóa từ Room, detail hiển thị thông báo thay vì crash hoặc tạo bản ghi rỗng.

**Hãy tự làm:** vẽ luồng dữ liệu từ thao tác chạm dòng → ID → navigator/ViewModel → Repository/Room → detail; chọn nơi giữ trạng thái đang chọn và nơi giữ draft; chọn dùng `NavigableListDetailPaneScaffold` hay layout tự viết; thiết kế ít nhất **sáu ca kiểm thử** cho resize, Back, offline và bản ghi đã xóa.

### Đáp án tự đối chiếu

- **Chọn danh sách–chi tiết:** dùng một màn **list–detail** với pane list, pane detail và `noteId` làm content key. Khi đủ chỗ hiển thị đồng thời; khi không đủ chỗ điều hướng giữa pane.
- **Tính nhất quán:** `note-18` là ID ổn định; list và detail đều lấy dữ liệu từ cùng Repository. Khi Room cập nhật, các `Flow` được quan sát lại.
- **Phục hồi:** navigator hoặc route lưu ID; ViewModel có scope phù hợp giữ trạng thái màn. Với draft dài có yêu cầu không mất, lưu bản nháp bền vững trong Room; không dựa hoàn toàn vào `remember`.
- **Back:** trên compact, quay từ detail về list; trên expanded, thực thi chính sách Back đã chọn (chẳng hạn `PopUntilScaffoldValueChange` hoặc `PopUntilContentChange`).
- **Offline:** Save trước vào Room, ghi nhận outbox cần đồng bộ và dùng WorkManager sau; không gắn việc này với layout đang một hay hai pane.
- **Xóa ghi chú:** Repository phát `null`/trạng thái NotFound; detail hiển thị lỗi rõ ràng hoặc quay về list theo quy tắc sản phẩm.

Bộ kiểm thử mẫu: (1) compact chọn item; (2) expanded hiển thị hai pane; (3) resize giữ ID; (4) Back khác nhau theo mode; (5) draft qua resize; (6) Save offline + mở lại; (7) note bị xóa; (8) font scale/IME; (9) cửa sổ có bản lề.

### Tự mở rộng

Thiết kế trường hợp người học mở hai cửa sổ của cùng một ứng dụng trên thiết bị đa cửa sổ và cùng sửa `note-18`. Vì sao **hai pane trên một cửa sổ** không đồng nghĩa với **hai phiên sửa đồng thời trên hai cửa sổ**? Đề xuất trường `revision` hoặc quy tắc optimistic locking để tránh “lần lưu sau ghi đè” một cách âm thầm. Giải thích vai trò của Room transaction và server trong việc phát hiện xung đột.

## 14. Tài liệu chính thức

- [Android Developers — Build a list-detail layout](https://developer.android.com/develop/adaptive-apps/guides/list-detail): `NavigableListDetailPaneScaffold`, vai trò pane, navigator và các hành vi Back.
- [Android Developers — Use window size classes](https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes): ngưỡng kích thước cửa sổ, thiết kế theo vùng khả dụng thay vì loại thiết bị.
- [Android Developers — Get started with adaptive apps](https://developer.android.com/develop/adaptive-apps/guides/get-started-with-adaptive-apps): tư duy adaptive và lựa chọn số pane.
- [Android Developers — ListDetailPaneScaffold API](https://developer.android.com/reference/kotlin/androidx/compose/material3/adaptive/layout/ListDetailPaneScaffold.composable): API chi tiết của scaffold.
- [Android Developers — rememberListDetailPaneScaffoldNavigator API](https://developer.android.com/reference/kotlin/androidx/compose/material3/adaptive/navigation/rememberListDetailPaneScaffoldNavigator.composable): lưu và điều hướng pane theo content key.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): `rememberSaveable`, hoist state và recomposition.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): định danh route, deep link và Back theo navigation.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): entity, DAO và Flow từ dữ liệu cục bộ.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): dữ liệu Room, outbox và WorkManager cho tác vụ nền.

**Ghi nhớ:** Chuyển từ **một khung** sang **hai khung** là thay đổi **cách trình bày và điều hướng cùng một dữ liệu**, không phải thay đổi bản chất ghi chú. Lấy quyết định dựa trên **kích thước cửa sổ đang có** và posture, giữ **`noteId`** ổn định qua các lần resize, dùng **ViewModel/StateFlow** cho trạng thái, **Room** cho dữ liệu cục bộ và **WorkManager** cho đồng bộ nền. Với Compose, `NavigableListDetailPaneScaffold` là điểm bắt đầu phù hợp cho list–detail có điều hướng thích ứng.
