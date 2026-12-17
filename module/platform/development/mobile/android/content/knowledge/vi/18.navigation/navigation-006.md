# Giữ back stack phù hợp khi chuyển bố cục danh sách và chi tiết

Một ứng dụng học Android có màn **Danh sách ghi chú**. Trên điện thoại hẹp, người học chọn ghi chú `note-17` để mở nội dung chi tiết toàn màn hình; nhấn **Back** thường đưa họ về danh sách. Trên máy tính bảng hoặc cửa sổ đủ rộng, **danh sách và chi tiết** hiển thị cạnh nhau. Chạm `note-18` chỉ thay nội dung pane bên phải, nên Back **không nhất thiết** phải trở về `note-17`: hành vi hợp lý có thể là thoát khu vực ghi chú để về màn khóa học.

Khi người học **thu nhỏ hoặc mở rộng cửa sổ trong lúc đang sử dụng**, lịch sử điều hướng phải giữ được ngữ cảnh thay vì bị xây lại tùy tiện. Đây là trọng tâm của bài học thuộc chương **Điều hướng**: **“Giữ back stack phù hợp khi chuyển bố cục danh sách và chi tiết”**.

Trong mô-đun **ANDROID_APPLICATION_DEVELOPMENT**, ứng dụng được phát triển bằng **Kotlin và Jetpack Compose**, tổ chức màn hình với **ViewModel và Flow/StateFlow**, lưu bản ghi cục bộ bằng **Room**, đồng bộ ngoại tuyến bằng **WorkManager**, sau đó kiểm thử trên thiết bị và phát hành qua Google Play. Bài sẽ kết hợp các thành phần đó nhưng tập trung vào **lịch sử điều hướng, lựa chọn ghi chú và hành vi Back**; việc thay layout không được biến thành một tác vụ ghi dữ liệu.

## 1. Mục tiêu của back stack trong bố cục thích ứng

**Back stack** là lịch sử các đích điều hướng mà người dùng có thể quay về. Với một màn **list–detail**, cần trả lời ba câu hỏi:

1. **Người dùng đang ở khu vực nào của ứng dụng?** Ví dụ `Khóa học → Ghi chú`, hoặc `Khóa học → Cài đặt`. Đây là lịch sử điều hướng **cấp ứng dụng**.
2. **Người dùng đang tương tác với pane nào và nội dung nào?** Ví dụ `List`, `Detail(note-17)`, `Detail(note-18)`. Đây có thể là lịch sử điều hướng **bên trong list–detail scaffold**.
3. **Sau Back, kết quả nhìn thấy phải thay đổi thế nào?** Trở về danh sách, quay về nội dung trước, đóng pane phụ hay rời màn ghi chú?

Hai dạng lịch sử không nhất thiết phải là **hai ngăn xếp do lập trình viên tự quản**. Mỗi thư viện có cách biểu diễn khác nhau; mục tiêu là có **một nguồn sự thật rõ ràng cho navigation state**, không để `NavController` và một biến `selectedNoteId` riêng lẻ tự tạo hai lịch sử mâu thuẫn.

### Cùng một chuỗi thao tác, trải nghiệm Back có thể khác nhau

~~~text
Bắt đầu ở Ghi chú:
  List
   └─ chọn note-17
        └─ chọn note-18

Cửa sổ hẹp (chỉ một pane):
┌───────────────────────┐
│ ‹ Chi tiết note-18    │
│                       │
│ Nội dung note-18...   │
└───────────────────────┘
Back → thường trở về List

Cửa sổ rộng (hai pane):
┌──────────────────┬────────────────────────────┐
│ Danh sách        │ Chi tiết note-18           │
│                  │                            │
│ • note-17        │ Nội dung note-18...        │
│ • note-18 ◀      │                            │
└──────────────────┴────────────────────────────┘
Back → có thể rời khu vực Ghi chú
      hoặc quay lại note-17, tùy chính sách
~~~

**Không có quy tắc “Back luôn pop một ID” phù hợp mọi bố cục.** Android Material 3 Adaptive hỗ trợ nhiều chính sách điều hướng ngược để ứng dụng quyết định hành vi có ý nghĩa với người dùng.

## 2. Khái niệm đích, nội dung, pane và cấu trúc scaffold

Dễ nhầm bốn khái niệm này:

| Khái niệm | Ví dụ | Có thay đổi khi chọn ghi chú khác? |
| --- | --- | --- |
| **App destination** | `notes`, `settings`, `course/42` | Có khi chuyển tính năng; thường không đổi khi chỉ chọn một ghi chú trong cùng workspace |
| **Pane role** | `List` hoặc `Detail` | Có khi từ danh sách chuyển sang chi tiết trên màn hẹp; trên màn rộng cả hai pane có thể đang hiện |
| **Content key** | `note-17`, `note-18` | Có; xác định bản ghi chi tiết đang xem |
| **Scaffold value** | List hiện, Detail hiện hoặc cả hai | Phụ thuộc vùng cửa sổ, posture và ưu tiên điều hướng; đổi ID không nhất thiết đổi scaffold value |

Một lịch sử bên trong scaffold có thể được hiểu khái niệm là:

~~~text
[List]
  → [Detail, contentKey=note-17]
  → [Detail, contentKey=note-18]
~~~

Trên màn hẹp, các bước này thường làm người dùng chuyển **pane nhìn thấy**. Trên màn rộng, `List` và `Detail` có thể **đều đang nhìn thấy**, và việc đổi `contentKey` chỉ làm nội dung detail thay đổi. Vì thế, “pop lần cuối” và “pop tới khi số pane hiển thị thay đổi” là **hai chính sách khác nhau**.

### Đừng gán lịch sử cho số cột

Một thiết kế dễ lỗi là:

~~~kotlin
// Phản ví dụ khái niệm:
if (isWide) {
    selectedNoteId = notes.firstOrNull()?.id
    showTwoPanes()
} else {
    selectedNoteId = null
    showListOnly()
}
~~~

Việc cửa sổ rộng hay hẹp là **thông tin trình bày**, không phải một hành động “quay về list” hoặc “chọn ghi chú đầu tiên”. Đổi kích thước không được tự xóa lịch sử đã chọn. Những cập nhật như `selectedNoteId = null` chỉ nên xảy ra theo **hành động điều hướng có chủ đích** hoặc theo quy tắc hợp lệ khi bản ghi bị xóa/không còn truy cập được.

## 3. Hai hướng triển khai phổ biến: chọn một nguồn sự thật

Có hai cách tổ chức phù hợp, tùy phiên bản Navigation mà dự án dùng.

### Cách A — Material 3 Adaptive pane navigator

- Cấp ứng dụng vẫn có màn `NotesWorkspace` cùng các màn khác, ví dụ khóa học, tìm kiếm, cài đặt.
- **`NavigableListDetailPaneScaffold`** điều khiển điều hướng **bên trong** workspace.
- **`rememberListDetailPaneScaffoldNavigator`** giữ lịch sử pane và `contentKey` của ghi chú đang chọn.
- `BackNavigationBehavior` quy định pop lịch sử nội bộ ra sao, tùy trạng thái bố cục.
- Không phải tạo thêm một app destination cho từng lần chọn ghi chú nếu việc chọn chỉ thay nội dung detail.

Ưu điểm là tương đối đơn giản khi một khu vực tính năng được xây bằng list–detail scaffold. Cần phối hợp rõ Back nội bộ với Back cấp ứng dụng và deep link.

### Cách B — Navigation 3 với một back stack và scene strategy thích ứng

Với dự án áp dụng **Navigation 3**, back stack chứa những **đích logic** (ví dụ List, Detail(note-17), Detail(note-18)); **Material list–detail `SceneStrategy`** quyết định hiển thị một hay hai pane tùy không gian cửa sổ. Khi đó, **cùng một app back stack** có thể được dùng để hiển thị các entry trong layout thích ứng, thay vì tự điều phối thêm pane history độc lập.

Tài liệu Navigation 3 có ví dụ **Material List-Detail Recipe** với `rememberListDetailSceneStrategy` và metadata phân vai trò list/detail/extra. API và cách đánh dấu entry phụ thuộc phiên bản Navigation 3 và Material 3 Adaptive tương ứng; hãy theo đúng một bộ phiên bản tài liệu khi triển khai.

**Quy tắc thiết kế:** Chọn **pane navigator làm chủ lịch sử nội bộ** *hoặc* dùng **Navigation 3 back stack kết hợp scene strategy** làm chủ lịch sử tương ứng. Tránh đồng thời:

- đẩy một entry `Detail(noteId)` mới vào `NavController`,
- gọi `paneNavigator.navigateTo(Detail, noteId)`,
- lại cập nhật một `MutableList<NoteId>` dùng như back stack thứ ba,

trong cùng một thao tác, trừ khi bạn đã thiết kế rõ cơ chế đồng bộ và thử nghiệm toàn bộ Back/deep link/process recreation. Bài này dùng **Cách A** làm ví dụ triển khai chi tiết, đồng thời nêu nơi cần thay đổi khi chuyển sang Navigation 3.

## 4. Chính sách BackNavigationBehavior của Material 3 Adaptive

Với `NavigableListDetailPaneScaffold`, `defaultBackBehavior` có thể tùy chỉnh. Các lựa chọn quan trọng:

| Chính sách | Điều kiện tìm mục trong lịch sử | Hành vi thường thấy |
| --- | --- | --- |
| **`PopUntilScaffoldValueChange`** | Pop tới khi **cấu trúc pane/scaffold value** đổi | Trên một pane: Back từ detail về list; trên hai pane: đổi note-17 → note-18 không nhất thiết tạo bước Back riêng |
| **`PopUntilContentChange`** | Pop tới khi **nội dung được chọn** thay đổi | Back từ note-18 có thể trở về note-17, kể cả khi cả hai pane đang hiển thị |
| **`PopUntilCurrentDestinationChange`** | Pop tới khi **pane là đích hiện tại** thay đổi | Ưu tiên thay đổi đích pane, không chỉ bản ghi trong cùng detail |
| **`PopLatest`** | Chỉ pop entry lịch sử gần nhất | Từng lần chọn có thể trở thành một bước Back; dễ bất ngờ nếu lịch sử được tạo khi hai pane nhưng cửa sổ bị thu hẹp giữa chừng |

**Chính sách mặc định:** `PopUntilScaffoldValueChange`. Android Developers giới thiệu đây là lựa chọn phù hợp cho nhiều màn list–detail vì Back thường thể hiện một **thay đổi cấu trúc giao diện** chứ không cần đi lại từng ghi chú đã bấm.

### Chọn chính sách dựa trên yêu cầu sản phẩm

- **Ứng dụng ghi chú học tập:** Người dùng chỉ dùng list như bộ chọn ghi chú bên trái; trên tablet, Back thường được kỳ vọng về màn khóa học. `PopUntilScaffoldValueChange` là lựa chọn hợp lý để bắt đầu.
- **Trình đọc có nhu cầu duyệt lại từng mục:** Người học muốn Back từ ghi chú B về ghi chú A vừa xem, dù đang ở hai pane. `PopUntilContentChange` đáng cân nhắc.
- **Ứng dụng cần từng thao tác chọn là một bước lịch sử:** `PopLatest` có thể cần thiết nhưng phải thử kỹ khi resize hoặc mở deep link vào giữa chuỗi.

**Lưu ý:** Bảng mô tả **ý nghĩa chính sách**, không khẳng định một màn Back luôn dẫn đến một entry cụ thể trong mọi cấu hình. Kết quả còn tùy **lịch sử đang có, scaffold value do cửa sổ quyết định**, và phiên bản thư viện. Nếu không còn mục nội bộ phù hợp, Back có thể được xử lý ở cấp ứng dụng/hệ thống.

## 5. Bảng tình huống Back cần thống nhất từ đầu

Giả định người dùng vào màn Ghi chú từ màn Khóa học, rồi chọn `note-17`, tiếp theo `note-18`. Những kết quả sau minh họa **mục tiêu UX**, cần được xác minh với navigator thực tế.

| Tình huống | Chính sách | Kỳ vọng điều hướng |
| --- | --- | --- |
| Compact, đang ở `Detail(note-17)` | `PopUntilScaffoldValueChange` | Trở về `List` trong workspace |
| Compact, vừa chọn `note-17` rồi `note-18` | `PopUntilScaffoldValueChange` | Thường bỏ qua các lần đổi nội dung detail để về `List` |
| Expanded, đang ở `Detail(note-18)`, list vẫn hiện | `PopUntilScaffoldValueChange` | Không bắt buộc quay `note-17`; có thể Back cấp app về màn Khóa học |
| Expanded, đang ở `Detail(note-18)` | `PopUntilContentChange` | Có thể quay về nội dung `note-17` |
| Compact hoặc expanded | `PopLatest` | Lùi một entry lịch sử, tùy entry trước đó là gì |
| Từ expanded thu về compact khi `note-18` đang chọn | Không phát sinh lệnh navigate mới | Vẫn ưu tiên hiển thị detail của `note-18` |
| Từ compact mở rộng lại | Không phát sinh lệnh navigate mới | List và detail phản ánh cùng `noteId` đã chọn |
| Ghi chú được chọn bị xóa | Chính sách riêng của sản phẩm | Hiển thị NotFound, chuyển về list hoặc yêu cầu chọn mục khác; không tự tạo nội dung |

Thao tác **resize không phải là lệnh Back**. Không thêm/xóa một entry trong navigator chỉ vì cửa sổ đổi từ compact sang expanded hoặc ngược lại.

## 6. Triển khai mẫu với NavigableListDetailPaneScaffold

Ví dụ sử dụng **Material 3 Adaptive Navigation**. Các phụ thuộc tương thích được khai báo qua version catalog hoặc phiên bản thư viện phù hợp trong dự án.

~~~kotlin
// app/build.gradle.kts — chỉ minh họa các artifact cần thiết.
dependencies {
    implementation("androidx.compose.material3.adaptive:adaptive:<version>")
    implementation("androidx.compose.material3.adaptive:adaptive-layout:<version>")
    implementation("androidx.compose.material3.adaptive:adaptive-navigation:<version>")
}
~~~

Các chuỗi `<version>` là **ký hiệu giữ chỗ**, không phải bản phụ thuộc có thể build nguyên văn. Kiểm tra tài liệu Material 3 Adaptive và phiên bản API của dự án; một số API vẫn yêu cầu opt-in `ExperimentalMaterial3AdaptiveApi`.

### Xây một workspace cho cả một và hai pane

~~~kotlin
import androidx.compose.foundation.clickable
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.ListItem
import androidx.compose.material3.Text
import androidx.compose.material3.adaptive.ExperimentalMaterial3AdaptiveApi
import androidx.compose.material3.adaptive.layout.AnimatedPane
import androidx.compose.material3.adaptive.layout.ListDetailPaneScaffoldRole
import androidx.compose.material3.adaptive.navigation.BackNavigationBehavior
import androidx.compose.material3.adaptive.navigation.NavigableListDetailPaneScaffold
import androidx.compose.material3.adaptive.navigation.rememberListDetailPaneScaffoldNavigator
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import kotlinx.coroutines.launch

data class NoteSummary(
    val id: String,
    val title: String,
    val preview: String
)

@OptIn(ExperimentalMaterial3AdaptiveApi::class)
@Composable
fun NotesWorkspace(
    notes: List<NoteSummary>,
    detailContent: @Composable (noteId: String) -> Unit
) {
    // Content key là ID ổn định, nhỏ và lưu được trong Bundle.
    val navigator = rememberListDetailPaneScaffoldNavigator<String>()
    val scope = rememberCoroutineScope()

    // Không tạo selectedNoteId thứ hai trong remember.
    val selectedId = navigator.currentDestination?.contentKey

    NavigableListDetailPaneScaffold(
        navigator = navigator,
        defaultBackBehavior =
            BackNavigationBehavior.PopUntilScaffoldValueChange,
        listPane = {
            AnimatedPane {
                LazyColumn {
                    items(notes, key = { it.id }) { note ->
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
                    detailContent(selectedId)
                }
            }
        }
    )
}
~~~

Đoạn mã tập trung vào **điều hướng pane**. `detailContent(id)` là hàm của ứng dụng để lấy và hiển thị dữ liệu ghi chú, chẳng hạn thông qua ViewModel/Repository. Các import và dependency có thể thay đổi giữa các phiên bản Material 3 Adaptive, vì vậy hãy kiểm tra đúng API của version đang dùng.

Các quyết định có chủ đích:

1. `rememberListDetailPaneScaffoldNavigator<String>()` quản lý **pane destination history** và có `contentKey` kiểu `String`. Kiểu này lưu được trong `Bundle`, phù hợp cho phục hồi trạng thái khi Android cung cấp saved state.
2. `navigateTo(Detail, note.id)` được gọi **khi người dùng chọn dòng**, không nằm trong thân Composable hoặc một phép `LaunchedEffect` phụ thuộc mỗi lần recomposition.
3. `navigateTo` là hàm `suspend`, nên ví dụ khởi chạy trong `rememberCoroutineScope()` của callback click.
4. `selectedId` lấy từ `navigator.currentDestination?.contentKey`; không cần vừa ghi `navigator` vừa ghi thêm một `mutableStateOf(selectedNoteId)` thiếu đồng bộ.
5. Scaffold quyết định có hiển thị list, detail hay cả hai dựa trên **pane directive/window context**, thay vì code tự đặt `if (isTablet)`.
6. `AnimatedPane` hỗ trợ chuyển động pane; không cần tạo hai Composable riêng hoàn toàn cho phone/tablet chỉ để thay cách bố trí.

**Không chọn ghi chú đầu tiên tự động mỗi khi màn mở rộng.** Nếu chưa có lựa chọn, detail có thể hiển thị một empty state. Nếu sản phẩm yêu cầu mở sẵn một ghi chú, hãy coi đó là một **quyết định điều hướng khởi tạo** rõ ràng, không phải side effect bất kỳ mỗi lần width thay đổi.

### Về dấu chọn trong list và khả năng tiếp cận

Trong sản phẩm, hàng tương ứng `selectedId` nên có hình thức chọn rõ ràng và **semantics** phản ánh trạng thái `selected`. Đừng chỉ dùng màu nền: người dùng TalkBack phải biết đang xem ghi chú nào. Nút chỉ có icon Back/Close cũng cần `contentDescription` cụ thể.

## 7. Back hệ thống, nút Up và nút đóng detail

**System Back** và **toolbar Up** không phải lúc nào cũng có hợp đồng giống nhau:

- **Back** đưa người dùng về ngữ cảnh trước theo lịch sử.
- **Up** thường đưa lên cấp cha trong cấu trúc ứng dụng, ví dụ từ ghi chú về danh sách hoặc từ workspace về khóa học, tùy thiết kế.
- **Close detail** có thể là một thao tác riêng, không nhất thiết tương đương “pop đúng một entry”.

`NavigableListDetailPaneScaffold` đã cung cấp xử lý Back thích ứng trong phạm vi của nó. **Không đặt thêm một `BackHandler` luôn bật** cho toàn màn mà không kiểm tra sự ưu tiên; hai handler cạnh tranh có thể pop hai tầng hoặc làm predictive back sai.

### Nút Back/Close chủ động trong detail

Nếu sản phẩm muốn có một nút quay về list trong chế độ một pane, có thể gọi chính navigator đang làm chủ history:

~~~kotlin
import androidx.compose.material3.adaptive.navigation.BackNavigationBehavior
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

// Đặt logic này trong callback đã được người dùng kích hoạt,
// với navigator và scope của NotesWorkspace.
fun requestPaneBack(
    scope: CoroutineScope,
    navigatorBack: suspend () -> Boolean,
    onExitWorkspace: () -> Unit
) {
    scope.launch {
        val movedInsideWorkspace = navigatorBack()

        if (!movedInsideWorkspace) {
            onExitWorkspace()
        }
    }
}

// Truyền callback từ NotesWorkspace:
// requestPaneBack(
//     scope = scope,
//     navigatorBack = {
//         navigator.navigateBack(
//             BackNavigationBehavior.PopUntilScaffoldValueChange
//         )
//     },
//     onExitWorkspace = onExitWorkspace
// )
~~~

`navigator.navigateBack(...)` trả kết quả cho biết có thể điều hướng về một đích nội bộ hay không. Nếu không còn đích phù hợp, caller có thể yêu cầu điều hướng **cấp ứng dụng**, nhưng phải tránh callback thoát được gọi hai lần bởi handler khác.

Đây là minh họa **đường xử lý cho nút do ứng dụng tự đặt**, không phải hướng dẫn thay thế handler Back đã có của scaffold. Nút Up có thể cần hợp đồng khác: quay thẳng về parent thay vì dùng chính sách `PopUntilContentChange` đang áp dụng cho system Back. Hai hành vi phải được chốt trong đặc tả UX.

### Predictive Back

Trên những phiên bản Android và target SDK hỗ trợ, **predictive back** cho người dùng xem trước đích sắp trở về. Material 3 Adaptive hỗ trợ animation/handling cho list–detail. Đừng tự tạo animation trượt rồi đồng thời để navigator cũng xử lý cùng cử chỉ, nếu không chuyển động có thể không đồng bộ với stack.

Cấu hình predictive back có thể khác theo target SDK và phiên bản Android. Kiểm tra hướng dẫn Android mới nhất về `enableOnBackInvokedCallback` và cách nền tảng bật mặc định trên target mới, thay vì áp dụng một chỉ dẫn Manifest cũ cho mọi build.

## 8. Giữ cùng lựa chọn khi compact ↔ expanded

Một lỗi hay gặp là lưu lựa chọn dưới nhánh có điều kiện theo chiều rộng:

~~~kotlin
// Không tốt khi mục tiêu là giữ điều hướng xuyên resize.
if (wide) {
    var selected by remember { mutableStateOf<String?>(null) }
    // TwoPane(selected)
} else {
    var selected by remember { mutableStateOf<String?>(null) }
    // OnePane(selected)
}
~~~

Khi nhánh bị thay, các biến `remember` có thể bị loại khỏi composition và tạo lại. Lịch sử lựa chọn không thể được bảo toàn đáng tin cậy.

**Cách đúng:** để navigator hoặc back stack **được nhớ ở một vị trí ổn định bên ngoài chỗ phân nhánh**. Pane scaffold đọc tình trạng kích thước cửa sổ, nhưng lịch sử điều hướng không bị tái tạo tùy chế độ màn hình.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant N as Pane navigator
    participant W as Window layout
    participant R as Room/Repository
    U->>N: Chọn note-17
    N-->>W: Destination Detail(note-17)
    W->>R: Đọc note-17
    R-->>W: Nội dung note-17
    U->>W: Thu nhỏ cửa sổ
    Note over N: History và contentKey không thay đổi
    W-->>U: Một pane Detail(note-17)
    U->>W: Mở rộng cửa sổ
    Note over N: Vẫn là Detail(note-17)
    W-->>U: List + Detail(note-17)
~~~

Một vài điều cần kiểm tra trong thực tế:

- **Không thay `noteId` thành index**. Nếu list sắp xếp lại theo ngày cập nhật, phần tử ở index 0 có thể là ghi chú khác.
- **Không push thêm entry khi resize.** Chỉ bố cục thay đổi.
- Nếu **pane detail biến mất khỏi composition** khi hẹp/rộng, những biến `remember` chỉ sống bên trong detail có thể bị mất; bản nháp có giá trị cần lưu trong ViewModel/`SavedStateHandle` hoặc Room draft.
- `LazyListState` nên được giữ ở scope thích hợp nếu muốn nhớ vị trí cuộn khi pane list bị ẩn rồi hiện lại.
- **Hinge/folding posture** trên thiết bị gập có thể ảnh hưởng cách pane được bố trí ngay cả khi chiều rộng cửa sổ lớn. Dùng adaptive directive hoặc tài liệu phù hợp thay vì chỉ xét màn hình vật lý.

## 9. Không tạo bản sao navigation state trong ViewModel nếu chưa cần

Ví dụ dễ lệch:

~~~text
paneNavigator.currentDestination.contentKey = note-18
viewModel.selectedNoteId.value                = note-17
navController.currentDestination              = notes/note-19
~~~

Lúc này ba thành phần bất đồng về ghi chú đang mở. Khi bấm Back hoặc khôi phục Activity, không rõ giá trị nào thắng.

**Hai cách hợp lý hơn:**

**Phương án 1 – Navigator là nguồn sự thật:** `currentDestination?.contentKey` cung cấp `noteId` cho route/detail. ViewModel detail quan sát Repository theo ID đó; bản nháp và trạng thái Save gắn với ID, không tự duy trì một “đích điều hướng” độc lập.

**Phương án 2 – Back stack cấp ứng dụng là nguồn sự thật:** với Navigation 3 scene strategy, `NoteDetail(noteId)` là một entry trong back stack chung; scene strategy bố trí entry ở pane phù hợp. ViewModel đọc ID từ entry. Không cần một history phụ tự đẩy các ID tương đương.

Nếu buộc phải có cả `SavedStateHandle["selectedNoteId"]` để phục vụ ViewModel và pane navigator, phải định nghĩa rõ **hướng đồng bộ**, điểm khởi tạo, Back, deep link và process recreation. Không nên viết hai biến rồi hy vọng chúng luôn giống nhau.

### Dữ liệu và trạng thái không có cùng vòng đời

| Dữ liệu | Nơi nên giữ | Lý do |
| --- | --- | --- |
| Workspace cấp ứng dụng đang ở màn nào | `NavController` hoặc back stack Navigation 3 | Quyết định đích app |
| Pane hiện tại và lịch sử chọn trong cách A | Pane navigator | Quyết định list/detail và content key |
| Mã ghi chú đang xem | ID từ navigation destination | Là khóa truy vấn bền vững, nhỏ |
| Ghi chú đã Save | Room qua Repository | Không mất khi UI bị tạo lại |
| Bản nháp đang gõ | ViewModel; Room draft nếu cần bền vững lâu dài | Không được xóa do resize |
| Trạng thái thuần UI như menu mở | `rememberSaveable` khi phù hợp | Không phải bản ghi nghiệp vụ |
| Đồng bộ còn chờ | Room/outbox và WorkManager | Độc lập với back stack |

## 10. Kết nối detail theo noteId và Room Flow

Back stack chỉ lưu **định danh của nội dung**, không nên chứa toàn bộ Room entity, danh sách ảnh hay dữ liệu đăng nhập. Detail nhận `noteId` rồi dùng Repository đọc lại bản ghi:

~~~kotlin
import kotlinx.coroutines.flow.Flow

data class NoteRecord(
    val id: String,
    val title: String,
    val content: String,
    val revision: Long
)

interface NoteRepository {
    fun observeNote(noteId: String): Flow<NoteRecord?>
}
~~~

Một ViewModel có thể dùng `StateFlow<String?>` của ID được truyền tới nó và `flatMapLatest` để tránh hiển thị kết quả của ID cũ:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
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
    data class Ready(val note: NoteRecord) : DetailUiState
}

@OptIn(ExperimentalCoroutinesApi::class)
class NoteDetailViewModel(
    private val repository: NoteRepository
) : ViewModel() {
    private val selectedId = MutableStateFlow<String?>(null)

    val uiState: StateFlow<DetailUiState> =
        selectedId.flatMapLatest { noteId ->
            if (noteId == null) {
                flowOf<DetailUiState>(DetailUiState.NoSelection)
            } else {
                repository.observeNote(noteId)
                    .map<NoteRecord?, DetailUiState> { note ->
                        if (note == null) DetailUiState.NotFound
                        else DetailUiState.Ready(note)
                    }
                    .onStart { emit(DetailUiState.Loading) }
            }
        }.stateIn(
            viewModelScope,
            SharingStarted.WhileSubscribed(5_000),
            DetailUiState.NoSelection
        )

    fun showNote(noteId: String?) {
        selectedId.value = noteId
    }
}
~~~

Mẫu này minh họa một ViewModel **nhận ID như đầu vào**, không tự làm chủ pane history. Composable/route có thể gọi `viewModel.showNote(selectedId)` khi ID từ navigator đổi, theo một cơ chế lifecycle thích hợp; tránh gọi lặp không cần thiết hoặc tạo ViewModel mới với owner không đúng khi recomposition.

**Điều kiện quan trọng:** `showNote` phải nhận ID đã được kiểm tra và có quy tắc cho trường hợp null. Nếu bản ghi bị xóa, Repository phát null; UI hiển thị NotFound thay vì quay về ghi chú cũ trong memory. Nếu app đa tài khoản, Repository cũng cần ràng buộc quyền theo người dùng hiện tại.

### Chọn ViewModel scope để không trộn bản nháp

Nếu một ViewModel detail được chia sẻ cho nhiều ID, bản nháp cần **gắn theo noteId**, hoặc khi đổi ID cần hỏi lưu/bỏ/giữ và thay đúng state. Nếu mỗi màn detail được scope theo một `NavBackStackEntry`, cần bảo đảm việc đổi pane không vô tình làm mất owner của draft. Đừng giữ một `draftTitle` không có ID rồi dùng nó cho `note-17` và `note-18`.

## 11. Deep link và điều hướng trực tiếp đến một ghi chú

Deep link có thể mở thẳng ghi chú `note-18` mà **chưa từng bấm vào danh sách**. Cần thiết kế câu hỏi “khi Back thì về đâu?” ngay từ đầu:

- Nếu mở từ bên ngoài ứng dụng, back stack cấp ứng dụng có thể được nền tảng/Navigation dựng khác so với khi người dùng bắt đầu từ màn khóa học.
- Khi hiển thị list–detail trên cửa sổ rộng, nếu có một note ID trong deep link, danh sách và detail có thể cùng xuất hiện.
- Trên cửa sổ hẹp, phải mở **pane Detail(note-18)** chứ không chỉ lưu một biến ID trong ViewModel trong khi navigator vẫn cho biết đích là List.
- Nếu không có quyền truy cập note ID hoặc ID bị xóa, hiển thị lỗi/NotFound; không tự tạo ghi chú cùng ID.

Quy trình ở mức kiến trúc:

~~~mermaid
flowchart TD
    A["App link / deep link mở noteId"] --> B["Navigation cấp ứng dụng giải mã route"]
    B --> C["Kiểm tra định dạng ID, xác thực phiên người dùng"]
    C --> D["Workspace list–detail"]
    D --> E["Khởi tạo/điều hướng đích Detail(noteId)"]
    E --> F["Repository đọc noteId từ Room"]
    F --> G{"Có và được phép?"}
    G -->|Có| H["Hiển thị detail"]
    G -->|Không| I["NotFound / NoAccess / Đăng nhập"]
~~~

**Với pane navigator:** Cần một bước nối (bridge) từ deep link cấp ứng dụng đến đích pane. Bước này phải **idempotent** trong phạm vi yêu cầu điều hướng: khi recomposition, đổi kích thước hoặc thu thập lại state, không được liên tục `navigateTo(Detail, noteId)` và bơm bản sao vào history. Có thể điều hướng **một lần cho từng yêu cầu deep link được tiếp nhận** hoặc tạo lịch sử khởi tạo hợp lệ qua API của navigator; cách nào phù hợp tùy phiên bản và cấu trúc app.

**Với Navigation 3 scene strategy:** Đích `NoteDetail(noteId)` đã có trong back stack cấp ứng dụng, nên scene strategy có thể dùng chính entry này để bố trí. Tránh tạo một pane navigator thứ hai chỉ để mô phỏng lại ID.

Đối với route dạng chuỗi, mã ID cần được mã hóa đúng khi đưa vào đường dẫn (ví dụ qua `Uri.encode` và decode theo API Navigation phù hợp). Không đặt token bí mật hoặc nội dung ghi chú cá nhân trong URL. Backend vẫn phải kiểm tra quyền, không coi việc biết ID là có quyền xem.

## 12. Giữ back stack qua xoay màn và process recreation

**Thay đổi cấu hình** (ví dụ xoay máy) và **system-initiated process death** đều có thể tạo lại UI, nhưng không có bảo đảm giống nhau:

| Tình huống | Điều cần phục hồi | Nguồn phù hợp |
| --- | --- | --- |
| Xoay máy, đổi kích thước Activity | Lịch sử pane, đích hiện tại, ID ghi chú | Navigator/back stack được nhớ và lưu đúng scope |
| Chuyển compact → expanded | ID và ngữ cảnh chọn, không tự tạo entry | Cùng navigator/back stack, chỉ scaffold value đổi |
| Activity bị tạo lại sau system process death có saved state | Route/pane history nếu giá trị được lưu hợp lệ | Saved state của Navigation/navigator; ID phải Bundle-saveable |
| Force-stop rồi khởi chạy ứng dụng mới | Không bảo đảm khôi phục UI stack trước đó | Route mới/deep link được mở lại; Room vẫn giữ dữ liệu đã commit |
| Người dùng xóa dữ liệu ứng dụng | Database, route state và draft có thể mất | Không hứa khôi phục từ dữ liệu cục bộ đã xóa |

Chỉ lưu **ID nhỏ** trong content key. `String` hoặc một class `Parcelable` phù hợp là lựa chọn đơn giản hơn việc lưu toàn bộ `NoteEntity` hoặc danh sách dài vào Bundle. Các đối tượng chứa dữ liệu sống có thể trở nên lỗi thời, tăng kích thước saved state và làm kiểm soát quyền khó hơn.

**Room là nguồn dữ liệu đã lưu**, không phải back stack. Sau khi một destination được phục hồi, ViewModel dùng ID đọc lại Room; trạng thái đã commit tồn tại độc lập với lịch sử UI. Ngược lại, Room **không nên** bị yêu cầu lưu mỗi thao tác Back hay lần mở pane nếu đó chỉ là lịch sử giao diện ngắn hạn.

## 13. Điều hướng khi có bản nháp chưa lưu

Một thao tác Back trên màn edit không chỉ là thay destination; có thể làm mất **draft chưa lưu**. Giả sử người học sửa `note-17` nhưng chưa nhấn Lưu, sau đó chọn `note-18`:

1. **UI/VM nhận ý định điều hướng** từ thao tác chọn mục hoặc Back.
2. **Nếu draft không thay đổi**, cho phép navigator tiếp tục theo chính sách.
3. **Nếu draft đang dirty**, hiển thị “Lưu / Bỏ thay đổi / Tiếp tục sửa” hoặc cơ chế autosave draft.
4. Chỉ sau khi quyết định phù hợp mới thực hiện `navigateTo`/`navigateBack`; với Save, đợi Repository xác nhận commit hoặc xử lý lỗi.
5. **Không dùng việc resize như tín hiệu bỏ draft**: compact ↔ expanded không phải một lần rời màn nghiệp vụ.
6. Nếu app cần giữ draft ngay cả khi đóng hẳn, lưu draft trong Room; `rememberSaveable`/`SavedStateHandle` không phải kho bền vững tuyệt đối.

Dữ liệu draft cần được ràng buộc **theo noteId và revision cơ sở**. Nếu Room đồng bộ bản mới từ server trong lúc có draft, Repository/ViewModel phải phát hiện xung đột, không để việc đổi pane tự ghi đè nội dung nguồn.

### BackHandler khi có xác nhận rời màn

Có thể dùng `BackHandler(enabled = isDirty)` để mở dialog xác nhận, nhưng không được mặc định handler này luôn có ưu tiên chính xác so với handler nội bộ của `NavigableListDetailPaneScaffold` trong mọi cách đặt composition. Cần tổ chức điểm xử lý navigation ở **một nơi có trách nhiệm**, kiểm thử Back hệ thống, toolbar Up và predictive back, rồi mới cho navigator pop. Với Navigation 3, kiểm soát phép sửa back stack tại luồng xử lý action của app.

Đối với thao tác xóa bản ghi hoặc gửi lên server, **điều hướng và ghi dữ liệu là hai công việc khác nhau**. Không tự gọi `repository.save` chỉ vì Composable bị gỡ. Save là ý định nghiệp vụ; Back cần một thỏa thuận rõ.

## 14. Phối hợp với Room và WorkManager khi offline

Sự tồn tại của back stack không bảo đảm một coroutine ghi dữ liệu đã hoàn tất. Một ví dụ đúng trách nhiệm:

~~~text
Người học chọn note-17, chỉnh sửa và nhấn Save
       ↓
ViewModel gọi Repository.save(note-17, ...)
       ↓
Repository ghi Room + outbox chờ đồng bộ
       ↓
Room phát bản cập nhật, UI hiển thị "Đã lưu trên thiết bị"
       ↓
WorkManager đọc pending/outbox khi điều kiện mạng cho phép
       ↓
Server xác nhận → cập nhật Room → UI đọc trạng thái đồng bộ

Song song:
Back/resize chỉ điều chỉnh navigation/layout của màn
~~~

**Đừng đặt WorkManager trong BackHandler** để “cứu dữ liệu khi người dùng quay lại”. Nếu Save yêu cầu bền vững, repository nên commit theo hành động Save, bảo vệ transaction/outbox; Worker đọc trạng thái đã lưu mà không cần UI đang mở.

Nếu người dùng chuyển từ detail về list trong lúc một tác vụ Save ở `viewModelScope` đang chạy, tác vụ có thể tiếp tục hoặc bị hủy tùy ViewModel scope và việc pop owner. Không coi “đã nhấn Save” là “chắc chắn dữ liệu đã commit”. Khi quay lại, hãy đọc Room để biết kết quả thật; với công việc cần trì hoãn/retry, dùng cơ chế đồng bộ bền vững, không dựa vào back stack hay `SharedFlow(replay=0)`.

## 15. Dùng Window Size Classes nhưng không để kích thước quyết định history

Window size classes mô tả **không gian cửa sổ dành cho ứng dụng** theo dp, không phải loại thiết bị. Mốc tham khảo thường dùng:

| Width size class | Chiều rộng | Kỳ vọng list–detail |
| --- | --- | --- |
| Compact | Dưới 600 dp | Thường một pane |
| Medium | Từ 600 đến dưới 840 dp | Tùy thiết kế; có thể một pane |
| Expanded | Từ 840 đến dưới 1200 dp | Thường có thể hai pane |
| Large / Extra large | Từ 1200 dp trở lên | Hai pane rộng hơn hoặc thêm nội dung nếu có nhu cầu |

Không hardcode điều kiện “`isTablet` thì Back tới list” vì tablet ở split screen có thể hẹp và thiết bị gập có thể chuyển posture. Thay vào đó, để adaptive scaffold quyết định cách bố trí pane, còn **policy Back** được chọn từ hành vi mong muốn của sản phẩm.

Bên cạnh width, cần kiểm tra chiều cao, IME/bàn phím, font scale, bản lề và khả năng người dùng điều chỉnh kích thước cửa sổ liên tục. Màn có hai pane nhưng quá thấp có thể không đủ khả năng thao tác. **Window adaptation không phải một lần navigation event**: đừng gọi `navigateTo` trong một `LaunchedEffect(windowSizeClass)` chỉ để “chuyển mode”.

## 16. Kiểm thử đúng ngữ nghĩa Back với nhiều cấu hình

Một bộ kiểm thử tốt phải tách **trạng thái/route**, **kích thước cửa sổ** và **hành động Back**. Chỉ chụp ảnh tablet ngang sẽ không chứng minh back stack đúng.

| Mã | Trạng thái ban đầu | Thao tác | Kết quả cần xác minh |
| --- | --- | --- | --- |
| T01 | Compact, List | Chọn `note-17` | Hiển thị Detail(note-17), list không chiếm toàn màn |
| T02 | Compact, Detail(note-17) | Back, policy mặc định | Về List, không thoát app bất ngờ |
| T03 | Compact, chọn A rồi B | Back với `PopUntilScaffoldValueChange` | Về List thay vì bắt buộc ghé A |
| T04 | Expanded, list + Detail(A), chọn B | Back với `PopUntilContentChange` | Quay về Detail(A) nếu history chứa A |
| T05 | Expanded, list + Detail(B) | Back với `PopUntilScaffoldValueChange` | Không tạo một lần Back vô nghĩa giữa hai detail; kiểm tra fallback cấp app |
| T06 | Expanded đang chọn B | Thu về compact | Cùng ID B, pane Detail còn ngữ cảnh |
| T07 | Compact đang xem B | Mở rộng lại | List + Detail(B), không tự tạo bản ghi lịch sử |
| T08 | Không chọn ghi chú | Chuyển compact ↔ expanded | Đúng empty state, không ép chọn mục đầu |
| T09 | Detail có draft chưa lưu | Back hoặc chọn note khác | Có xác nhận phù hợp; draft không bị bỏ âm thầm |
| T10 | Detail có draft chưa lưu | Chỉ resize | Giữ draft; không tự Save hoặc Back |
| T11 | App link vào `note-18` | Mở trực tiếp trên compact | Đích pane Detail(note-18), không bị kẹt ở list |
| T12 | App link vào `note-18` | Back | Theo quy tắc parent/task stack; không tạo vòng lặp route |
| T13 | Detail đang mở | Xoay màn nhiều lần | Đích và dữ liệu đúng ID |
| T14 | App ở nền bị hệ thống hủy | Khôi phục theo saved state | ID có thể được phục hồi khi state được hệ thống lưu; Room đọc lại bản ghi |
| T15 | Ghi chú bị xóa ở Room | Trở về detail của ID đó | NotFound/NoAccess, không crash hoặc hiện nội dung cũ mãi |
| T16 | Đang Save khi offline | Back rồi mở lại | Bản đã commit còn trong Room; outbox phản ánh đồng bộ |
| T17 | Thiết bị có hinge | Đổi trạng thái gập/mở | Pane không đặt nội dung qua vùng che; ID và Back policy không lệch |
| T18 | TalkBack + keyboard | Mở detail rồi Back/Up | Focus, vai trò và nút Back có mô tả rõ |
| T19 | Predictive back | Vuốt quay lại rồi hủy cử chỉ giữa chừng | History không bị pop trước khi gesture hoàn tất |
| T20 | Cài đặt ở nav cấp app | Từ Notes sang Settings rồi Back | Trở đúng Notes; không mất history pane ngoài ý muốn |

**Đặc biệt cần thử thay đổi kích thước ngay giữa chuỗi A → B**. Với `PopLatest`, một lịch sử được tạo trên expanded có thể trở nên khó hiểu trên compact; đó là lý do không nên chọn chính sách chỉ vì nhìn giống `popBackStack()` truyền thống.

### Kiểm tra navigation state, không chỉ ảnh màn

Một test UI có thể xác minh rằng khi click hàng `note-18`, màn detail hiển thị một thành phần có `testTag("note-detail-note-18")` và hàng `note-18` được đánh dấu chọn. Nhưng để kết luận Back đúng, cần **thực sự kích hoạt Back và kiểm tra destination** cùng lịch sử sau thao tác.

Ví dụ Kotlin khái niệm cho điều kiện test:

~~~kotlin
// Pseudocode ở tầng kiểm thử: cần thích ứng
// với ComposeTestRule, Activity và navigator của dự án.
tapNote("note-17")
assertDetailId("note-17")

resizeWindowToCompact()
assertDetailId("note-17")

pressSystemBack()
assertListVisible()

resizeWindowToExpanded()
assertNoUnexpectedDuplicateDetailNavigation()
~~~

Đây là **pseudocode kiểm thử**, không phải một hàm chạy được nếu chưa cung cấp test helper/driver. Trên thiết bị/emulator, có thể dùng instrumented Compose tests, API điều khiển Activity/window và công cụ kiểm thử navigation, đồng thời xác minh bằng UI semantics. Với window size class, thử các điểm quanh ngưỡng **599/600/839/840 dp** và trường hợp cửa sổ vừa rộng nhưng chiều cao nhỏ; kết quả pane cụ thể còn tùy adaptive directive và posture.

### Unit test cho quy tắc điều hướng

Có thể tách **quyết định nghiệp vụ** ra khỏi UI để kiểm thử thuần Kotlin:

~~~kotlin
sealed interface LeaveEditorDecision {
    data object NavigateNow : LeaveEditorDecision
    data object ConfirmUnsavedChanges : LeaveEditorDecision
}

fun decideLeavingEditor(
    hasUnsavedDraft: Boolean
): LeaveEditorDecision =
    if (hasUnsavedDraft) {
        LeaveEditorDecision.ConfirmUnsavedChanges
    } else {
        LeaveEditorDecision.NavigateNow
    }
~~~

Test nhỏ cho việc có draft:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class LeaveEditorDecisionTest {
    @Test
    fun dirtyDraftRequiresConfirmation() {
        assertEquals(
            LeaveEditorDecision.ConfirmUnsavedChanges,
            decideLeavingEditor(hasUnsavedDraft = true)
        )
        assertEquals(
            LeaveEditorDecision.NavigateNow,
            decideLeavingEditor(hasUnsavedDraft = false)
        )
    }
}
~~~

Unit test này **không** chứng minh Material 3 Adaptive pop history đúng; nó chỉ kiểm tra quy tắc có draft của ứng dụng. Navigation behavior cần được thử trên UI/thiết bị với các window configurations thật.

## 17. Những lỗi điều hướng cần tránh

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Tự pop stack vì `isWide` đổi | Thu hẹp màn làm mất ID được chọn | Chỉ đổi layout, không đổi history |
| Gắn `selectedNoteId` vào `remember` trong từng nhánh phone/tablet | Resize có thể xóa lựa chọn | Để state ở scope ổn định/navigator |
| Dùng **vị trí dòng** thay content key | Sort/filter làm mở sai ghi chú | Dùng ID bền vững như `noteId` |
| Mỗi lần chọn push cả `NavController` lẫn pane navigator | Một thao tác tạo hai entry; Back có thể cần nhấn hai lần | Chọn một nơi làm chủ history |
| Chọn `PopLatest` mà không test resize | Back có thể đi qua các trạng thái không hợp lý trên một pane | Xem xét `PopUntilScaffoldValueChange` hoặc `PopUntilContentChange` |
| Hardcode “Back từ detail luôn về list” trên tablet | Người dùng không bao giờ rời workspace hoặc phải Back hai lần | Thiết kế theo policy và parent navigation |
| Dùng `BackHandler` luôn bật đè handler scaffold | Hủy predictive back hoặc pop sai tầng | Phân quyền điểm xử lý Back rõ ràng |
| Deep link chỉ cập nhật ViewModel nhưng không chuyển pane | Trên compact vẫn hiện List | Đưa ID vào destination thực sự |
| Dùng `LaunchedEffect(width) { navigateTo(...) }` | Resize bơm entry lặp | Layout và history là hai trách nhiệm khác |
| Lưu Room entity trong content key/route | Saved state lớn, dữ liệu lỗi thời, có rủi ro riêng tư | Chỉ lưu ID, đọc lại Room |
| Giữ draft chỉ ở Composable detail | Pane bị gỡ làm mất nội dung chưa lưu | ViewModel hoặc Room draft theo yêu cầu |
| Tự Save hoặc enqueue Worker khi Back | Pop/recreation gây ghi lặp | Save theo action rõ; đồng bộ từ outbox bền vững |
| Chỉ kiểm thử Back ở một kích thước | Lỗi chỉ xuất hiện trên split-screen/foldable | Dùng ma trận compact/expanded/resize |
| Không có trạng thái NotFound khi ghi chú bị xóa | Detail hiển thị sai ID/dữ liệu cũ | Repository/VM phát NotFound, UI điều hướng phù hợp |

## 18. Bài thực hành: thiết kế back stack cho ứng dụng ghi chú học tập

**Dữ liệu ban đầu trong Room:**

| ID | Tiêu đề | Nội dung đã lưu |
| --- | --- | --- |
| `note-17` | Kotlin và Flow | Quan sát ghi chú bằng StateFlow |
| `note-18` | Room offline | Lưu ghi chú trên thiết bị |
| `note-19` | WorkManager | Đồng bộ ghi chú khi có mạng |

App có `CourseScreen`, `NotesWorkspace` và `SettingsScreen`. Danh sách ghi chú và chi tiết được bố trí một hoặc hai pane bằng Material 3 Adaptive. Người học đang ở `NotesWorkspace` và thực hiện:

1. Trên cửa sổ **expanded**, chọn `note-17`.
2. Tiếp tục chọn `note-18`, khiến detail đổi nội dung, list vẫn nhìn thấy.
3. Thu nhỏ cửa sổ thành **compact** trong khi `note-18` vẫn được chọn.
4. Nhấn Back.
5. Mở rộng cửa sổ trở lại.
6. Mở trực tiếp `note-19` từ một deep link.
7. Sửa một dòng chưa Save rồi nhấn Back.
8. Sau khi Save thành công khi offline, rời màn và mở lại.

**Yêu cầu:**

- Vẽ hai loại state: **app destination** và **pane destination/contentKey**. Chỉ rõ ai làm chủ mỗi loại trong cách A.
- Chọn `PopUntilScaffoldValueChange` hoặc `PopUntilContentChange` cho yêu cầu: “Trên tablet, Back quay về CourseScreen; trên điện thoại, Back từ detail về list”.
- Nếu sản phẩm đổi yêu cầu thành “Back lần lượt duyệt lại ghi chú đã mở”, nên cân nhắc policy nào?
- Ở bước 3, có nên gọi `navigateBack` chỉ vì cửa sổ thu hẹp không? Vì sao?
- Sau bước 4, hãy mô tả khác biệt nếu người dùng đã thực hiện bước 1–2 trên expanded so với cùng chuỗi thao tác trên compact.
- Khi deep link vào `note-19`, làm thế nào bảo đảm trên compact hiển thị detail thay vì list?
- Khi có draft chưa Save, ai quyết định cho phép rời màn và draft được giữ ở đâu?
- Lập **ít nhất tám testcase** trải đều: compact, expanded, resize, Back policy, deep link, process recreation, NotFound và offline Save.

### Đáp án/gợi ý tự đối chiếu

1. **App destination** quản lý `CourseScreen/NotesWorkspace/SettingsScreen`; trong cách A, **pane navigator** quản lý `List` hoặc `Detail(noteId)` và lịch sử nội bộ.
2. `PopUntilScaffoldValueChange` phù hợp để bắt đầu: trên một pane, Back từ detail hướng về list; trên hai pane, các lần đổi ID không nhất thiết tạo bước Back riêng, nên Back cấp app có thể rời workspace khi không có một thay đổi scaffold value cần đảo.
3. Nếu Back phải đi lần lượt từ `note-18` về `note-17` ngay cả trên tablet, xem xét `PopUntilContentChange`. `PopLatest` cũng có thể đi từng entry, nhưng đòi hỏi kiểm thử resize cẩn thận hơn.
4. **Không** gọi navigate chỉ vì resize; chỉ thị hiển thị pane thay đổi, còn ID/history vẫn giữ nguyên.
5. Kết quả Back phụ thuộc history và scaffold value hiện hành. Không đưa ra một quy tắc pop thủ công cứng nhắc cho mọi phiên bản/cấu hình; viết kiểm thử thực tế cho trường hợp expanded → compact trước khi Back.
6. Deep link phải chuyển thành **đích pane Detail(note-19)** hoặc một entry Navigation 3 có vai trò detail, không chỉ đặt ID trong biến hiển thị.
7. Nếu `isDirty`, ViewModel/UI kích hoạt luồng xác nhận **Save/Bỏ/Tiếp tục**. Một bản nháp dài cần tồn tại qua đóng ứng dụng phải có lưu draft trong Room. Không gắn Save tự động vào sự kiện Back nếu chưa định nghĩa hợp đồng đó.
8. Ghi chú đã Save tồn tại trong Room. Đồng bộ chờ mạng phải có outbox/trạng thái bền vững và được WorkManager xử lý, **không phụ thuộc** pane navigator vẫn tồn tại.

Bộ test có thể bắt đầu từ T01, T02, T04, T06, T07, T09, T11, T14, T15 và T16 ở ma trận kiểm thử. Điều quan trọng không phải số lượng hàng test mà là **mỗi hàng đo một kết quả điều hướng có thể quan sát và khôi phục lại**.

### Tự mở rộng

Thiết kế thêm trường hợp người học xem ghi chú ở **hai cửa sổ của cùng ứng dụng** trên màn lớn. Vì sao mỗi cửa sổ nên có navigation state riêng nhưng cùng một nguồn dữ liệu Room? Khi cả hai cùng sửa `note-17`, đề xuất optimistic locking theo `revision` để tránh phiên này ghi đè phiên kia. Giải thích tại sao **điều hướng đúng** và **đồng bộ dữ liệu đúng** là hai bài toán tách biệt nhưng phải hoạt động cùng nhau.

## 19. Tài liệu chính thức

- [Android Developers — Build a list-detail layout](https://developer.android.com/develop/adaptive-apps/guides/list-detail): `NavigableListDetailPaneScaffold`, navigator, lựa chọn content key, các chính sách Back trong list–detail.
- [Android Developers — ThreePaneScaffoldNavigator](https://developer.android.com/reference/kotlin/androidx/compose/material3/adaptive/navigation/ThreePaneScaffoldNavigator): `currentDestination`, `navigateTo`, `navigateBack` và trạng thái scaffold.
- [Android Developers — BackNavigationBehavior](https://developer.android.com/reference/kotlin/androidx/compose/material3/adaptive/navigation/BackNavigationBehavior): `PopUntilScaffoldValueChange`, `PopUntilContentChange` và các lựa chọn khác.
- [Android Developers — Navigation 3 Material List-Detail Recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/material-listdetail): cách dùng một back stack cùng list–detail scene strategy.
- [Android Developers — Navigation and the back stack](https://developer.android.com/guide/navigation/backstack): `popBackStack`, `navigateUp` và nguyên tắc pop lịch sử cấp ứng dụng.
- [Android Developers — Get started with adaptive apps](https://developer.android.com/develop/adaptive-apps/guides/get-started-with-adaptive-apps): các pane thay đổi theo vùng cửa sổ.
- [Android Developers — Use window size classes](https://developer.android.com/develop/adaptive-apps/guides/use-window-size-classes): mốc phân loại cửa sổ và bố cục thích ứng.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): route, arguments, deep link và sở hữu navigation state.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): cơ chế khôi phục trạng thái và giới hạn lưu Bundle.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room) và [Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): nguồn dữ liệu ghi chú bền vững và đồng bộ nền.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững không phụ thuộc vòng đời UI.

**Tổng kết:** Back stack của list–detail phải phản ánh **hành trình người dùng**, không phải **số cột đang hiển thị**. Trên compact, Back thường đưa từ detail về list; trên expanded, việc chọn ghi chú khác có thể chỉ là thay nội dung pane và Back có thể rời workspace. Chọn `BackNavigationBehavior` theo yêu cầu UX, giữ **content key là noteId ổn định**, không nhân đôi navigation state, và không push/pop chỉ vì thay kích thước cửa sổ. Compose/ViewModel quyết định cách hiển thị, **Room** giữ dữ liệu đã lưu, còn **WorkManager** chịu trách nhiệm đồng bộ dù người dùng đã quay về màn trước.
