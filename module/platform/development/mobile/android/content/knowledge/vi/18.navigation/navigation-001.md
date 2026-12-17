# Mô hình hóa màn hình và back stack cho sổ tay

## Mục tiêu học tập

Trong chương **Điều hướng** của lộ trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài này hướng dẫn thiết kế **các màn hình, đường đi giữa màn hình và ngăn xếp lịch sử (back stack)** cho một ứng dụng **Sổ tay học tập**. Người học sẽ mô hình hóa đường đi trước khi viết mã Navigation Compose, rồi kiểm tra xem nhấn Back, Up, Lưu, mở kết quả tìm kiếm hoặc nhận liên kết ngoài có quay về đúng nơi hay không.

Sau bài học, bạn có thể:

1. Phân biệt **destination**, **route**, **navigation graph**, **NavController**, **NavHost** và **back stack**.
2. Xác định bộ màn hình tối thiểu cho sổ tay: **Danh sách → Chi tiết → Chỉnh sửa**, kèm **Tìm kiếm**; vẽ sơ đồ và bảng chuyển trạng thái trước khi code.
3. Định nghĩa route có kiểu bằng `@Serializable` và dùng API Navigation Compose `composable<T>()`, `navigate(route)`, `toRoute<T>()` khi dự án dùng Navigation 2.8.0+.
4. Dự đoán các thay đổi của stack khi `navigate()`, `popBackStack()`, `navigateUp()` và `popUpTo()`; tránh đẩy một màn hình danh sách mới chỉ để giả lập Back.
5. Tách sự kiện điều hướng ra khỏi Composable con; giữ `NavController` ở tầng chứa `NavHost` thay vì đưa vào ViewModel hoặc từng hàng danh sách.
6. Truyền **ID ghi chú nhỏ, ổn định** qua route, tải dữ liệu thật từ Room qua repository/ViewModel và quản lý bản nháp chưa lưu khi Back.
7. Biết cách mở ghi chú qua deep link, giữ lựa chọn khi resize/split-screen và kiểm tra lịch sử bằng Compose UI Test.
8. Phân biệt lưu trạng thái UI, lưu back stack và lưu dữ liệu bền vững: `SavedStateHandle`/`rememberSaveable` **không thay** Room.

**Bối cảnh xuyên suốt:** ứng dụng học Android ngoại tuyến có các ghi chú `42` (*Ôn Jetpack Compose*), `43` (*Room và lưu trữ*) và `44` (*WorkManager và đồng bộ*). Người học có thể xem danh sách, tìm ghi chú, đọc chi tiết, sửa bản nháp rồi lưu. Dữ liệu nằm trong Room; WorkManager đồng bộ ở nền khi có mạng. Bài này tập trung vào **luồng điều hướng**; phần lưu/đồng bộ chỉ được nhắc đến để xác định **khi nào được phép rời editor**.

---

## 1. Bắt đầu từ sơ đồ màn hình, không từ lệnh navigate()

Trước khi gọi `navController.navigate(...)`, phải hiểu mỗi màn hình thể hiện nhiệm vụ gì và một đường đi có nghĩa với người dùng ra sao.

### 1.1. Bốn màn hình của ứng dụng Sổ tay

| Màn hình | Tên route trong bài | Mục đích | Dữ liệu cần để mở |
|---|---|---|---|
| Danh sách | `NotebookList` | Xem ghi chú, chọn ghi chú, đi tới tìm kiếm | Không cần ID |
| Chi tiết | `NotebookDetail(noteId)` | Xem nội dung một ghi chú | `noteId: Long` |
| Chỉnh sửa | `NotebookEdit(noteId)` | Sửa và lưu ghi chú | `noteId: Long` |
| Tìm kiếm | `NotebookSearch` | Nhập từ khóa, chọn một kết quả | Không bắt buộc có tham số route |

**Không tạo màn hình riêng cho từng bản ghi.** Ghi chú `42` và `43` cùng dùng một destination loại `NotebookDetail`, khác nhau ở **route argument**. Người học có thể mở nhiều ghi chú theo đường đi khác nhau; NavController lưu mỗi **entry** tương ứng trong back stack.

### 1.2. Sơ đồ điều hướng

~~~mermaid
flowchart TD
    List[Danh sách ghi chú] -->|Chọn ghi chú 42| Detail[Chi tiết 42]
    Detail -->|Chỉnh sửa| Edit[Chỉnh sửa 42]
    Edit -->|Lưu thành công| Detail
    Edit -->|Back/Up, tùy bản nháp| Detail
    Detail -->|Back/Up| List
    List -->|Tìm kiếm| Search[Tìm kiếm]
    Search -->|Chọn kết quả 43| DetailB[Chi tiết 43]
    DetailB -->|Back| Search
    Search -->|Back/Up| List
~~~

Sơ đồ cho thấy **hai đường tới Chi tiết**: từ danh sách hoặc từ kết quả tìm kiếm. Vì vậy, **Back từ Chi tiết không phải lúc nào cũng trở về Danh sách**. Nó phải xét **lịch sử thật**: nếu người dùng vừa mở ghi chú từ tìm kiếm, Back hợp lý là trở về tìm kiếm với ngữ cảnh tìm kiếm còn đó.

### 1.3. Route không phải dữ liệu của ghi chú

Hãy truyền:

~~~kotlin
NotebookDetail(noteId = 42L)
~~~

Không truyền cả `NoteEntity` dài, ảnh, JSON của body, hoặc toàn bộ danh sách ghi chú qua navigation argument. ID là tham chiếu ổn định; màn hình chi tiết dùng ID để truy vấn repository/Room.

Lợi ích:

- Giảm dữ liệu phải đưa vào `Bundle`/saved state.
- Giúp mở từ deep link như `/note/42`.
- Khi Room cập nhật nội dung, màn hình đọc lại nguồn sự thật thay vì giữ bản ghi sao chép đã lỗi thời.
- Khi tiến trình bị hệ thống tạo lại, route nhỏ dễ khôi phục hơn.
- Cho phép kiểm tra ghi chú đã bị xóa hoặc không còn quyền xem, thay vì tin dữ liệu trong intent.

---

## 2. Navigation graph, destination và back stack khác nhau ra sao?

Ba khái niệm thường bị dùng lẫn:

- **Navigation graph:** tập những destination được khai báo và mối quan hệ phân cấp của chúng. Nó mô tả **những nơi có thể tới**.
- **NavController:** đối tượng xử lý các yêu cầu điều hướng, giữ back stack và làm việc với Navigator phù hợp.
- **Back stack:** lịch sử destination **đã được đưa vào** khi người dùng điều hướng. Đây là cấu trúc ngăn xếp **LIFO** (last in, first out: vào sau, ra trước).

~~~mermaid
flowchart LR
    Graph[Graph: List, Detail, Edit, Search] --> Host[NavHost]
    Controller[NavController] --> Host
    UI[Người dùng nhấn hàng 42] -->|navigate Detail 42| Controller
    Controller --> Stack[Back stack: List / Detail 42]
    Stack --> Host
    Host --> Render[Compose hiển thị destination trên cùng]
~~~

**Graph không bằng stack.** Graph có thể khai báo bốn màn hình, nhưng ngay khi mở app, stack mới có `List`. Khi mở `Detail(42)`, stack có thêm một entry. Graph không được “nhân bản” mỗi lần đó.

### 2.1. Cách đọc bảng back stack trong bài

Ta viết stack theo quy ước:

~~~text
[NotebookList, NotebookDetail(42), NotebookEdit(42)]
  đáy                                             đỉnh
~~~

**Phần tử cuối là destination trên cùng**, thường là màn hình đang được hiển thị. Bảng này là **mô hình các màn hình nhìn từ người dùng**. Bên trong Navigation, back stack có thể còn chứa entry của các graph lồng nhau; đừng coi bảng minh họa là bản chụp byte-for-byte của `NavController`.

### 2.2. Cùng một loại destination có thể xuất hiện nhiều lần

Ví dụ:

~~~text
[NotebookList, NotebookDetail(42), NotebookDetail(43)]
~~~

Hai entry `NotebookDetail` đều hợp lệ về mặt cấu trúc, nhưng có thể **không hợp lý với UX** nếu ứng dụng chỉ cần một đường từ danh sách đến chi tiết. Việc hạn chế entry trùng phải dựa trên **hành vi mong muốn**, không bằng cách đặt `launchSingleTop = true` vô điều kiện cho mọi lệnh.

---

## 3. Định nghĩa route có kiểu với Kotlin Serialization

Từ **Navigation Compose 2.8.0**, API typed destination cho phép dùng kiểu Kotlin có `@Serializable` thay vì các chuỗi như `"note/{id}"`.

### 3.1. Khai báo kiểu route

~~~kotlin
import kotlinx.serialization.Serializable

@Serializable
data object NotebookList

@Serializable
data class NotebookDetail(
    val noteId: Long
)

@Serializable
data class NotebookEdit(
    val noteId: Long
)

@Serializable
data object NotebookSearch
~~~

- `data object` phù hợp với route **không có tham số**.
- `data class` phù hợp với route **có tham số**, ví dụ `noteId`.
- `@Serializable` đến từ Kotlin Serialization plugin, không phải annotation Room.
- Đặt tên route thể hiện **đích màn hình**, không phải thao tác UI (“ClickNoteButton” là sự kiện, không phải màn hình).

### 3.2. Yêu cầu dự án

Ứng dụng cần:

- Jetpack Compose và thư viện `androidx.navigation:navigation-compose` phiên bản hỗ trợ typed routes (2.8.0+; dùng bộ version tương thích với dự án).
- Plugin `org.jetbrains.kotlin.plugin.serialization` tương ứng phiên bản Kotlin.
- Phần cấu hình Compose và Kotlin Serialization cần thiết của dự án.

Ví dụ cấu trúc `build.gradle.kts` (dùng biến version catalog của dự án nếu có):

~~~kotlin
plugins {
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.serialization")
    // Plugin Android/Compose tương ứng dự án được khai báo riêng.
}

dependencies {
    implementation("androidx.navigation:navigation-compose:<navigationVersion>")
}
~~~

`<navigationVersion>` là chỗ **thay bằng version thực của dự án**, không phải phiên bản Gradle hợp lệ nếu giữ nguyên dấu `<...>`. Đừng copy literal này rồi chạy build. Các plugin Android, Kotlin, Compose compiler, Material 3 và repository cấu hình Gradle tùy dự án hiện có.

### 3.3. Ưu thế so với route chuỗi tự ghép

Mẫu chuỗi dễ lỗi:

~~~kotlin
// Dễ mắc lỗi dấu phân cách, tên argument hoặc mã hóa dữ liệu:
navController.navigate("note/detail/$noteId")
~~~

Mẫu typed:

~~~kotlin
navController.navigate(
    NotebookDetail(noteId = 42L)
)
~~~

Khi đổi tên tham số/kiểu, trình biên dịch hỗ trợ phát hiện nhiều lỗi. Tuy nhiên **type safety không xác minh quyền đọc ghi chú**: bên ngoài vẫn có thể cố mở `noteId` không hợp lệ hoặc không được phép xem. ViewModel/repository phải kiểm tra tồn tại và quyền của tài nguyên.

---

## 4. Dựng NavHost cho luồng Danh sách – Chi tiết – Chỉnh sửa – Tìm kiếm

Một `NavHost` mô tả **các destination** và kết nối callback từ màn hình đến `NavController`.

### 4.1. Khai báo graph

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.toRoute

@Composable
fun NotebookNavHost(
    navController: NavHostController = rememberNavController(),
    modifier: Modifier = Modifier
) {
    NavHost(
        navController = navController,
        startDestination = NotebookList,
        modifier = modifier
    ) {
        composable<NotebookList> {
            NotebookListRoute(
                onOpenNote = { id ->
                    navController.navigate(NotebookDetail(id))
                },
                onSearch = {
                    navController.navigate(NotebookSearch)
                }
            )
        }

        composable<NotebookDetail> { entry ->
            val noteId = entry.toRoute<NotebookDetail>().noteId

            NotebookDetailRoute(
                noteId = noteId,
                onEdit = {
                    navController.navigate(NotebookEdit(noteId))
                },
                onUp = {
                    navController.navigateUp()
                }
            )
        }

        composable<NotebookEdit> { entry ->
            val noteId = entry.toRoute<NotebookEdit>().noteId

            NotebookEditRoute(
                noteId = noteId,
                onSaved = {
                    navController.popBackStack()
                },
                onCancel = {
                    navController.navigateUp()
                }
            )
        }

        composable<NotebookSearch> {
            NotebookSearchRoute(
                onOpenResult = { id ->
                    navController.navigate(NotebookDetail(id))
                },
                onUp = {
                    navController.navigateUp()
                }
            )
        }
    }
}
~~~

**Đây là skeleton của graph.** Các hàm `NotebookListRoute`, `NotebookDetailRoute`, `NotebookEditRoute` và `NotebookSearchRoute` là màn hình do dự án triển khai; bài này lần lượt giải thích hợp đồng của chúng. Chúng không phải API có sẵn trong Navigation Compose.

Đáng chú ý:

- `rememberNavController()` tạo/ghi nhớ NavController ở tầng cha chứa NavHost.
- `startDestination = NotebookList` xác định entry mở đầu.
- `composable<NotebookDetail>` ánh xạ **kiểu route** đến màn hình chi tiết.
- `entry.toRoute<NotebookDetail>().noteId` khôi phục argument có kiểu.
- `onSaved` chỉ được gọi sau khi việc lưu bản nháp **thực sự thành công**; nó pop màn hình Edit để quay lại entry Detail có sẵn.
- Các route con nhận **callback**, không nhận toàn bộ NavController.

### 4.2. Vì sao không truyền NavController vào từng Composable?

Không nên:

~~~kotlin
@Composable
fun NoteRow(
    noteId: Long,
    navController: NavHostController
) {
    Button(onClick = {
        navController.navigate(NotebookDetail(noteId))
    }) {
        Text("Mở")
    }
}
~~~

Nên:

~~~kotlin
@Composable
fun NoteRow(
    noteId: Long,
    onOpen: (Long) -> Unit
) {
    Button(onClick = { onOpen(noteId) }) {
        Text("Mở")
    }
}
~~~

Caller trong graph chuyển `onOpen(id)` thành `navController.navigate(NotebookDetail(id))`. Nhờ vậy `NoteRow` có thể tái sử dụng ở danh sách, tìm kiếm hoặc ghi chú ghim và unit/UI test chỉ cần quan sát callback.

**Không đặt `NavController` vào ViewModel.** ViewModel quản lý trạng thái màn hình và dữ liệu, còn tầng UI/graph điều khiển navigation. ViewModel có thể phát một sự kiện **“lưu thành công”**; Composable route xử lý sự kiện đó rồi gọi `popBackStack()`.

---

## 5. Bảng chuyển back stack: dự đoán trước khi chạy app

Hãy thử chính xác chuỗi thao tác này với ghi chú `42`.

### 5.1. Luồng bình thường

| Bước người dùng | Thao tác điều hướng | Back stack mô hình |
|---|---|---|
| 1. Mở ứng dụng | `startDestination` | `[List]` |
| 2. Chọn ghi chú 42 | `navigate(Detail(42))` | `[List, Detail(42)]` |
| 3. Bấm Chỉnh sửa | `navigate(Edit(42))` | `[List, Detail(42), Edit(42)]` |
| 4. Lưu thành công | `popBackStack()` | `[List, Detail(42)]` |
| 5. Bấm Back | Hệ thống pop entry trên cùng | `[List]` |
| 6. Bấm Back ở màn hình gốc | Hành vi Back của Activity/task | Không tự push thêm List |

Ở bước 4, **không dùng `navigate(Detail(42))` để “quay lại”**. Nếu làm vậy:

~~~text
[List, Detail(42), Edit(42), Detail(42)]
~~~

Người dùng bấm Back sẽ quay về **Edit(42)**, dù họ đã lưu và nghĩ mình đã rời editor. Đây là lỗi điều hướng phổ biến.

### 5.2. Tìm kiếm rồi mở kết quả

| Bước | Thao tác | Back stack |
|---|---|---|
| 1. Mở danh sách | Start | `[List]` |
| 2. Bấm Tìm kiếm | `navigate(Search)` | `[List, Search]` |
| 3. Chọn kết quả 43 | `navigate(Detail(43))` | `[List, Search, Detail(43)]` |
| 4. Bấm Back từ chi tiết | Pop | `[List, Search]` |
| 5. Bấm Back từ tìm kiếm | Pop | `[List]` |

Khi quay lại Search, người dùng thường mong giữ từ khóa và vị trí kết quả đã xem. State tìm kiếm nên được quản lý tại destination Search bằng `rememberSaveable` hoặc ViewModel scope phù hợp; nếu Search còn trong back stack, trạng thái có thể được giữ/khôi phục theo cơ chế Navigation và Compose. **Không mặc định** rằng query luôn còn nếu Search đã bị pop khỏi stack.

### 5.3. Mô hình LIFO bằng ví dụ thẻ

~~~text
              ĐỈNH

Bước 1:  [List]

Bước 2:  [Detail(42)]
         [List]

Bước 3:  [Edit(42)]
         [Detail(42)]
         [List]

Lưu thành công:
         [Detail(42)]    <- Edit đã bị pop
         [List]

Back:
         [List]          <- Detail đã bị pop
~~~

Nguyên tắc **vào sau – ra trước** giúp dự đoán hành vi ngay cả khi NavHost có hoạt ảnh chuyển màn hình. Hoạt ảnh không làm thay đổi nghĩa của stack.

---

## 6. Back, Up và popBackStack: giống nhau ở đường đơn giản nhưng không đồng nhất

### 6.1. Ba hành động

- **System Back:** người dùng nhấn nút/cử chỉ Back của Android. Khi Navigation Compose được tích hợp đúng, hệ thống thường pop destination hiện tại hoặc chuyển Back lên Activity/task nếu đang ở gốc.
- **Up:** mũi tên ở thanh app bar, thường gọi `navController.navigateUp()`. Đây là hướng điều hướng **lên trong thứ bậc ứng dụng**, có thể khác Back khi người dùng mở app bằng deep link từ task bên ngoài.
- **`popBackStack()`:** yêu cầu trực tiếp bỏ entry trên cùng hoặc pop tới một entry được chỉ định. Hàm trả `Boolean` cho biết có pop thành công hay không.

Ví dụ:

~~~kotlin
val popped = navController.popBackStack()
if (!popped) {
    // Không có entry trước đó trong graph để quay về.
    // Đưa quyền xử lý về Activity/task hoặc xử lý fallback có chủ đích.
}
~~~

Đừng làm popup trong vòng lặp hoặc tự tạo route gốc mới khi `popBackStack()` trả `false` nếu không xác định được hành vi mong muốn.

### 6.2. Khi nào dùng lệnh nào?

| Ngữ cảnh | Lựa chọn thường phù hợp | Vì sao |
|---|---|---|
| Mũi tên Up trên Chi tiết | `navigateUp()` | Theo thứ bậc navigation |
| System Back từ Chi tiết | Navigation tự xử lý Back | Theo lịch sử thực |
| Lưu Edit thành công để trở về Detail đang có | `popBackStack()` | Bỏ Edit, không tạo Detail trùng |
| Từ Search mở một kết quả | `navigate(Detail(id))` | Đặt Detail lên trên Search để Back về Search |
| Chuyển hẳn về gốc và bỏ các entry trên | `popBackStack(...)` hoặc `navigate { popUpTo(...) }` | Xử lý stack có mục đích |
| Màn hình Edit còn nội dung chưa lưu | `BackHandler` có điều kiện + xác nhận | Không tự bỏ dữ liệu chưa lưu |

### 6.3. BackHandler để tránh mất bản nháp

Một editor có thay đổi chưa lưu không nên pop ngay khi người dùng chạm Back. Trong Composable editor, có thể dùng:

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

@Composable
fun UnsavedDraftBackGuard(
    hasUnsavedChanges: Boolean,
    isSaving: Boolean,
    onLeave: () -> Unit
) {
    var askDiscard by remember { mutableStateOf(false) }

    BackHandler(
        enabled = hasUnsavedChanges || isSaving
    ) {
        if (!isSaving) {
            askDiscard = true
        }
    }

    if (askDiscard) {
        AlertDialog(
            onDismissRequest = { askDiscard = false },
            title = { Text("Bản nháp chưa lưu") },
            text = { Text("Bạn có muốn bỏ các thay đổi chưa lưu?") },
            confirmButton = {
                TextButton(onClick = {
                    askDiscard = false
                    onLeave()
                }) { Text("Bỏ thay đổi") }
            },
            dismissButton = {
                TextButton(onClick = { askDiscard = false }) {
                    Text("Tiếp tục viết")
                }
            }
        )
    }
}
~~~

Mẫu cần import các thành phần Material 3 `AlertDialog`, `Text` và `TextButton`. Trong sản phẩm, nút **Up**, nút “Hủy”, cử chỉ Back và thao tác điều hướng khác phải dùng **cùng một chính sách** đối với bản nháp chưa lưu; chỉ chặn system Back mà vẫn cho Up thoát thẳng là không nhất quán.

**Lưu ý:** `BackHandler` chỉ được bật khi thật sự cần chặn Back; không thêm `BackHandler(enabled = true)` cho mọi màn hình và nuốt Back ở gốc. Với predictive back trên Android mới, kiểm tra hoạt ảnh/cử chỉ theo API phiên bản đang dùng; không gắn logic xóa dữ liệu vào từng frame cử chỉ.

---

## 7. Dữ liệu ở đâu khi người dùng Back hoặc tiến trình bị hủy?

Navigation giữ đường đi, **không phải** cơ sở dữ liệu. Khi một entry được pop, ViewModel được scope với entry đó thường bị clear và state cục bộ của destination có thể bị hủy. Khi Activity recreation do đổi cấu hình, Navigation và ViewModel có các cơ chế phục hồi phù hợp nhưng không biến bản nháp thành dữ liệu bền vững.

### 7.1. Ba nhóm state độc lập

| Loại | Ví dụ | Owner thường phù hợp |
|---|---|---|
| **Navigation state** | Đang ở `Detail(42)` hay `Edit(42)`, thứ tự entry | NavController/NavHost |
| **UI state ngắn hạn** | Query tìm kiếm, selection nhỏ, trang hiện tại, cờ dialog | `rememberSaveable` hoặc `SavedStateHandle`/ViewModel |
| **Dữ liệu nghiệp vụ bền vững** | Tiêu đề/body ghi chú, trạng thái pending sync | Repository/Room |

- `rememberSaveable` có thể khôi phục state nhỏ theo vòng đời saveable của destination; không giữ dữ liệu sau mọi cách xóa task.
- `SavedStateHandle` cho ViewModel truy cập saved state/argument nhỏ khi hệ thống tạo lại destination.
- Room giữ ghi chú đã lưu ngay cả khi app đóng hoặc không có mạng.
- WorkManager phục vụ đồng bộ dữ liệu đã lưu, không sở hữu back stack của màn hình.

### 7.2. Scope ViewModel theo destination

Khi Navigation Compose dựng một `composable<NotebookEdit>`, entry đó là một `ViewModelStoreOwner`. Nếu dùng `viewModel()` hoặc DI như `hiltViewModel()` **đúng trong destination đó**, ViewModel của Edit được gắn với entry Edit, không phải một biến toàn cục dùng chung cho mọi ghi chú.

~~~mermaid
flowchart TD
    Stack[NavController back stack] --> E1[Entry List]
    Stack --> E2[Entry Detail 42]
    Stack --> E3[Entry Edit 42]
    E1 --> VM1[ListViewModel]
    E2 --> VM2[DetailViewModel]
    E3 --> VM3[EditViewModel]
    VM3 -->|noteId 42| Repo[NotesRepository / Room]
    E3 -->|pop| Clear[EditViewModel được clear khi entry thực sự bị loại]
~~~

Nếu có graph lồng nhau và ViewModel được scope **theo graph thay vì từng destination**, thời gian sống có thể dài hơn. Phải xác định đúng owner để không giữ state editor `42` khi đang sửa `43`, hoặc để ViewModel bị tạo lại khi chỉ có một recomposition.

### 7.3. Truy xuất argument trong ViewModel

Với type-safe route, `SavedStateHandle` có thể lấy ID ghi chú từ `NotebookEdit`:

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.navigation.toRoute

class EditNoteViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NotesRepository
) : ViewModel() {
    val noteId: Long =
        savedStateHandle.toRoute<NotebookEdit>().noteId

    // Truy vấn bản nháp bằng repository.observeNote(noteId),
    // không nhận toàn bộ body từ route.
}
~~~

Đây là **khung tích hợp**; `NotesRepository` là abstraction của app và phải được cung cấp bằng factory/DI phù hợp. Với Hilt, cấu hình ViewModel và cách lấy `SavedStateHandle` được DI cung cấp, không phải tự gọi constructor ở Composable.

Khi ghi chú `42` bị xóa hoặc người dùng mất quyền xem, repository có thể trả “not found/forbidden”. Màn hình phải hiển thị trạng thái thích hợp và đường quay lại an toàn; không dùng ID route như bằng chứng tài nguyên chắc chắn tồn tại.

### 7.4. Không nhầm Activity recreation và pop entry

| Tác động | Stack/destination | Nội dung nháp trong RAM | Bản nháp đã lưu Room |
|---|---|---|---|
| Recomposition trong Edit | Entry giữ nguyên | Giữ nếu state đúng scope | Còn |
| Xoay làm Activity recreate | Navigation/VM có thể phục hồi theo vòng đời | ViewModel giữ qua config change nếu đúng scope; saved state hỗ trợ trường hợp khác | Còn |
| Back pop Edit | Entry Edit bị loại | Không bảo đảm còn; ViewModel Edit có thể bị clear | Còn |
| System-initiated process death rồi restore task | Có thể khôi phục graph/route và saved state phù hợp | ViewModel instance mất, chỉ saved state nhỏ có thể phục hồi | Còn nếu đã ghi |
| Force-stop, xóa task, xóa dữ liệu | Không dựa vào saved back stack để phục hồi | Không bảo đảm | Force-stop không tự xóa Room; Clear storage thì xóa |

**Đặc biệt:** đừng đưa body ghi chú dài vào route hoặc `SavedStateHandle` để tránh viết Room. `Bundle` có giới hạn và saved state không có hợp đồng bền vững như database.

---

## 8. Chỉ điều hướng rời Edit khi lưu thực sự thành công

Lỗi thiết kế thường thấy:

~~~kotlin
Button(onClick = {
    viewModel.save()
    navController.popBackStack() // Sai: save có thể còn đang chạy.
}) {
    Text("Lưu")
}
~~~

Nếu `save()` khởi chạy coroutine nhưng Room chưa hoàn tất, pop Entry Edit có thể làm ViewModel bị clear, coroutine bị hủy và bản nháp chưa ghi. Người học quay về Detail nhưng nội dung cũ vẫn tồn tại.

### 8.1. Hợp đồng đúng

~~~text
Người học chạm "Lưu"
    ↓
EditViewModel nhận sự kiện, chuyển isSaving=true
    ↓
Repository ghi Room thành công
    ↓
ViewModel phát sự kiện SaveSucceeded
    ↓
EditRoute gọi onSaved()
    ↓
NavController.popBackStack() về Detail có sẵn
    ↓
DetailViewModel quan sát Room, hiển thị nội dung mới
~~~

Nếu Room ghi lỗi, **không** phát `SaveSucceeded`. UI hiển thị lỗi, giữ text đang nhập và cho người học thử lại. Việc xếp lịch sync WorkManager có thể xảy ra sau khi local đã lưu; không chờ server upload xong mới được phép quay về màn hình chi tiết, nếu sản phẩm thiết kế offline-first.

### 8.2. Một cách phát event chỉ sau Room commit

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.SavedStateHandle
import androidx.navigation.toRoute
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.launch

sealed interface EditEvent {
    data object Saved : EditEvent
}

interface NoteWriter {
    suspend fun saveBody(noteId: Long, body: String)
}

class NoteEditViewModel(
    savedStateHandle: SavedStateHandle,
    private val writer: NoteWriter
) : ViewModel() {
    val noteId = savedStateHandle.toRoute<NotebookEdit>().noteId

    private val eventChannel =
        Channel<EditEvent>(Channel.BUFFERED)

    val events = eventChannel.receiveAsFlow()

    fun save(body: String) {
        viewModelScope.launch {
            try {
                writer.saveBody(noteId, body) // Room ghi xong.
                eventChannel.send(EditEvent.Saved)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                // Production: cập nhật UiState lỗi, giữ nguyên body.
            }
        }
    }
}
~~~

Mẫu này **minh họa ranh giới của sự kiện điều hướng**, chưa bao gồm loading state, chặn nhấn Lưu nhiều lần, đọc dữ liệu ban đầu, xử lý lỗi cụ thể, DI và quản lý draft thực tế. Một trình soạn thảo hoàn chỉnh phải bổ sung những phần đó.

### 8.3. Route lắng nghe event, graph chỉ nhận callback

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState

@Composable
fun ObserveEditSaveEvents(
    viewModel: NoteEditViewModel,
    onSaved: () -> Unit
) {
    val latestOnSaved by rememberUpdatedState(onSaved)

    LaunchedEffect(viewModel) {
        viewModel.events.collect { event ->
            when (event) {
                EditEvent.Saved -> latestOnSaved()
            }
        }
    }
}
~~~

**Tích hợp:** `NotebookEditRoute(noteId, onSaved, onCancel)` trong graph ở phần 4 là composable của ứng dụng, không phải một hàm thư viện. Bên trong route đó, nhận `NoteEditViewModel` từ owner của entry `NotebookEdit` bằng factory/DI, gọi `ObserveEditSaveEvents(viewModel, onSaved)` rồi dựng `EditorScreen` với sự kiện Lưu gọi `viewModel.save(body)` và sự kiện Hủy gọi `onCancel()` (qua cơ chế xác nhận bản nháp chưa lưu nếu cần). `rememberUpdatedState(onSaved)` giữ callback mới nhất mà không khởi động lại collector khi chỉ callback thay đổi. Ví dụ `ObserveEditSaveEvents` chỉ minh họa một phần của route, nên không mâu thuẫn với chữ ký `NotebookEditRoute` trong graph. Không gọi `navController.popBackStack()` ở chính ViewModel.

**Lưu ý one-time event:** `Channel`/`Flow` và xử lý theo lifecycle cần được kiểm tra khi app vào nền, destination ngừng active hoặc bị process death. Event không phải dữ liệu bền vững; nếu cần khôi phục luồng sau khi process death, hãy đưa trạng thái lưu xác nhận vào repository/saved state phù hợp và xác định lại destination hợp lý, thay vì dựa vào Channel được giao đúng một lần ở mọi tình huống.

---

## 9. Điều hướng không trùng và cách dùng popUpTo

### 9.1. launchSingleTop giải quyết vấn đề gì?

Nếu ở `Detail(42)`, người dùng vô tình nhấn hai lần cùng một thao tác mở `Detail(42)`, có thể phát sinh hai entry giống nhau. Tùy UX, dùng:

~~~kotlin
navController.navigate(NotebookDetail(42L)) {
    launchSingleTop = true
}
~~~

`launchSingleTop` tránh thêm một bản sao khi **đích đang nằm ngay trên đỉnh stack** theo hành vi single-top. Nó **không tự tìm rồi loại mọi bản sao sâu hơn** trong stack. Nếu `Detail(42)` nằm dưới Search hoặc Edit, cần chính sách khác.

Cách phòng lỗi cơ bản:

- Tránh điều hướng do thân Composable recompose; chỉ điều hướng từ **sự kiện**.
- Nếu nút đang xử lý thao tác, khóa nhấn lặp hoặc debounce **ở nơi thích hợp**.
- Chỉ thêm `launchSingleTop` khi người dùng không cần hai instance độc lập của cùng destination trên đỉnh.

### 9.2. popUpTo có nghĩa gì?

Giả sử stack:

~~~text
[List, Search, Detail(43), Edit(43)]
~~~

Người dùng bấm một hành động **“Về danh sách sổ tay”**, yêu cầu bỏ toàn bộ Search/Detail/Edit khỏi lịch sử. Mục tiêu:

~~~text
[List]
~~~

Có thể dùng API pop tới entry gốc hiện có:

~~~kotlin
navController.popBackStack(
    route = NotebookList,
    inclusive = false
)
~~~

Typed route overload có từ Navigation 2.8.0; cần chắc chắn `NotebookList` đang có trong stack. `inclusive = false` giữ destination đích, còn `inclusive = true` cũng loại chính destination đó.

Hoặc dùng `navigate { popUpTo(...) }` nếu **vừa pop history vừa tới một destination mới**:

~~~kotlin
navController.navigate(NotebookList) {
    popUpTo<NotebookList> {
        inclusive = true
    }
    launchSingleTop = true
}
~~~

Mẫu này **loại List cũ rồi tạo một List mới**; khác với `popBackStack(NotebookList, false)` là giữ entry List cũ. Vì vậy, nếu mục tiêu là **trở lại đúng List đang có và giữ state của nó**, ưu tiên pop tới List thay vì recreate không cần thiết.

### 9.3. Khi graph không có entry đích

`popBackStack(route = NotebookList, inclusive = false)` chỉ hợp lý khi entry List thực sự có trong stack. Với deep link ngoài, hoặc một graph được mở theo cách khác, không được mặc định nó luôn có. Kiểm tra kết quả `Boolean`, dùng `navigateUp()` hoặc thiết kế fallback cho điểm vào ngoài app theo yêu cầu sản phẩm.

Không viết hai lệnh `navigate(List)` và `popBackStack()` liền nhau để “chắc chắn quay về”: thứ tự sai có thể pop chính List mới, khiến hành vi khó đoán.

### 9.4. Những stack độc lập khi có bottom navigation

Nếu ứng dụng mở rộng thành hai tab **Sổ tay** và **Tiến độ học**, người dùng có thể mong mỗi tab giữ nơi đang đứng. Navigation hỗ trợ multiple back stacks với các tùy chọn save/restore, không cần tự lưu một danh sách route tùy ý trong ViewModel.

Mẫu nguyên tắc khi chọn tab top-level:

~~~kotlin
import androidx.navigation.NavGraph.Companion.findStartDestination

navController.navigate(targetTopLevelRoute) {
    popUpTo(navController.graph.findStartDestination().id) {
        saveState = true
    }
    launchSingleTop = true
    restoreState = true
}
~~~

`targetTopLevelRoute` là route/đối tượng của tab đã khai báo trong graph. Đây là **mẫu cho điều hướng giữa các tab**, không nên thêm nó vào lệnh mở `Detail(42)` thông thường. `saveState`/`restoreState` quản lý **state của entry được pop theo cơ chế Navigation**, không tự lưu nội dung chưa ghi xuống Room.

---

## 10. Mở ghi chú từ deep link: route ID là đầu vào không đáng tin

Người dùng có thể nhấn liên kết từ trình duyệt, email hoặc ứng dụng nhắn tin:

~~~text
https://learn.example.com/note/42
~~~

Mục tiêu là mở đúng `NotebookDetail(noteId = 42L)`, nhưng **không** tin rằng mọi ID trong đường link đều hợp lệ/được phép xem.

### 10.1. Khai báo deep link trong graph

~~~kotlin
import androidx.navigation.navDeepLink

composable<NotebookDetail>(
    deepLinks = listOf(
        navDeepLink<NotebookDetail>(
            basePath = "https://learn.example.com/note"
        )
    )
) { entry ->
    val noteId = entry.toRoute<NotebookDetail>().noteId

    NotebookDetailRoute(
        noteId = noteId,
        onEdit = {
            navController.navigate(NotebookEdit(noteId))
        },
        onUp = {
            navController.navigateUp()
        }
    )
}
~~~

Với typed route, pattern được suy ra từ trường `noteId`. Ví dụ ở trên minh họa dạng liên kết `/note/42`; hành vi URL chính xác và cách encode argument phải được kiểm tra bằng phiên bản Navigation đang dùng.

Đây là **biến thể thay thế** cho `composable<NotebookDetail>` trong graph ở phần 4, **không đặt thêm một destination NotebookDetail trùng loại vào cùng graph**.

### 10.2. Manifest cho điểm vào trình duyệt

Phần deep link trong Navigation graph chưa đủ để Android đưa liên kết từ app khác vào Activity. Cần intent-filter cho Activity nhận liên kết:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="learn.example.com"
            android:pathPrefix="/note/" />
    </intent-filter>
</activity>
~~~

`android:autoVerify="true"` chỉ yêu cầu kiểm tra Android App Links; website cần khai báo asset links tương ứng và chứng chỉ của app phù hợp để được xác minh. Không dựa vào intent-filter làm cơ chế xác thực người dùng.

### 10.3. Xác minh noteId tại tầng dữ liệu

Dù Kotlin route dùng `noteId: Long`, các trường hợp vẫn cần xử lý:

- ID nhỏ hơn/không hợp lệ theo quy tắc domain.
- ID hợp lệ về kiểu nhưng không có bản ghi Room.
- Ghi chú đã bị xóa.
- Ghi chú thuộc tài khoản khác hoặc người dùng chưa đăng nhập.
- Liên kết bên ngoài chứa dữ liệu giả, redirect hoặc đường dẫn không đúng.

Một `DetailViewModel` nên ánh xạ kết quả repository thành UI state như **Loading / Content / NotFound / Forbidden / Error**. Nếu không tìm thấy, cung cấp nút quay về danh sách hoặc đường khắc phục; không crash vì giả định mọi ID đều tồn tại.

### 10.4. Deep link có thể tạo lịch sử khác đường vào từ danh sách

Nếu người dùng mở link từ một ứng dụng ngoài, Navigation/Android có thể tạo task và back stack thích hợp theo graph và intent flags. **Không tự giả định** trước Detail luôn là `NotebookList` trong mọi hoàn cảnh. Nút Up dùng `navigateUp()` và luồng task được kiểm tra trên thiết bị; system Back có thể đưa người dùng về ứng dụng đã mở liên kết.

Một ca kiểm thử deep link cần bao gồm cả **mở trực tiếp**, **Back/Up**, **quyền xem** và **mở lại link sau khi app đã chạy**.

---

## 11. Màn hình thích ứng và Navigation: hai khung không phải hai back stack mặc định

Trên máy tính bảng, màn hình gập hoặc cửa sổ rộng, ứng dụng có thể hiển thị **Danh sách bên trái và Chi tiết bên phải** cùng lúc. Khi cửa sổ bị thu hẹp bởi split-screen, UI chỉ hiển thị một pane.

Điều này đặt ra hai mô hình:

| Thiết kế | Cách hoạt động | Cần chú ý |
|---|---|---|
| **Một NavHost điều hướng List ↔ Detail** | Dễ hiểu ở cửa sổ hẹp | Cần điều phối để wide layout hiện hai pane mà không tạo route/trạng thái trùng |
| **Adaptive list–detail scaffold với navigator** | Quản lý list/detail, tư thế thiết bị và chuyển pane theo API thư viện | Cần chọn và dùng đúng API Material 3 Adaptive, đồng bộ destination/back semantics |
| **Một màn hình rộng với selectedNoteId trong ViewModel** | Chọn ghi chú thay đổi pane chi tiết, không push destination mới mỗi lần | Khi thu hẹp phải định nghĩa Back và deep link cho selection |

**Không mặc định** rằng nhấn hàng ở cửa sổ rộng luôn phải push thêm một `NotebookDetail` giống hệt việc ở điện thoại hẹp. Nếu wide layout là một destination lớn có hai pane, việc chọn ID có thể chỉ là một sự kiện state, còn navigation route dùng khi cần mở một màn hình hoàn toàn khác.

### 11.1. Hợp đồng chuyển đổi giữa kích thước

~~~text
Rộng:  [List pane] | [Detail của note 42]
                    selectedNoteId = 42

Thu hẹp cửa sổ:
Hẹp:   [Detail của note 42]
       selectedNoteId vẫn = 42

Nhấn Back:
Hẹp:   [List]
       selection được cập nhật theo chính sách UX

Mở rộng lại:
Rộng:  [List pane] | [Placeholder hoặc note đang chọn]
~~~

Không xóa `selectedNoteId` chỉ vì cửa sổ đổi kích thước. Giữ ID ở ViewModel/SavedStateHandle phù hợp. Nếu ghi chú đang được **chỉnh sửa**, state bản nháp và cơ chế lưu Room vẫn là trách nhiệm riêng; không mất text chỉ vì từ một sang hai pane.

### 11.2. Không tạo hai nguồn sự thật

Sai về mặt kiến trúc:

~~~text
NavController đang ở Detail(42)
ViewModel của wide layout lại có selectedNoteId = 43
→ List tô đậm 43, pane chi tiết/toolbar báo 42.
~~~

Cần chọn một hợp đồng rõ ràng:

- Suy ra selected ID từ route/back stack nếu mô hình destination thật sự là detail.
- Hoặc dùng selected ID thuộc adaptive navigator/owner để điều khiển pane, với chính sách nhất quán khi chuyển thành route hẹp.
- Không để hai nguồn state cập nhật tự phát độc lập mà không có cơ chế đồng bộ.

Material 3 Adaptive cung cấp các API như `ListDetailPaneScaffold`/navigator cho loại bố cục này. Khi tích hợp, cần dựa vào API/version thực và kiểm tra predictive back, gập/mở, resize, keyboard và hệ thống Back trên thiết bị mục tiêu.

---

## 12. Kiểm thử graph và back stack

Một navigation graph cần được kiểm tra bằng **hành vi người dùng**, không chỉ xem có lời gọi `navigate` trong mã.

### 12.1. Ma trận ca kiểm thử

| Mã | Điểm bắt đầu | Hành động | Kết quả mong đợi |
|---|---|---|---|
| NAV-01 | Vừa mở app | Không làm gì | `List` là start destination |
| NAV-02 | `List` | Chạm ghi chú 42 | `Detail(42)` là đỉnh stack |
| NAV-03 | `Detail(42)` | Chạm Chỉnh sửa | `Edit(42)`, Detail ở dưới |
| NAV-04 | `Edit(42)` | Lưu Room thành công | Pop Edit, trở lại `Detail(42)` |
| NAV-05 | `Edit(42)` | Lưu lỗi | Ở lại Edit, báo lỗi, giữ bản nhập |
| NAV-06 | `Edit(42)` | Back với bản nhập chưa lưu | Cảnh báo; không pop khi chọn tiếp tục viết |
| NAV-07 | `Detail(42)` | Back | `List` |
| NAV-08 | `List` | Search → kết quả 43 → Back | Trở về Search, không nhảy thẳng List |
| NAV-09 | `Search` | Back | `List` với state đã được giữ theo chính sách |
| NAV-10 | `List` | Mở lại Detail 42 khi đang ở đỉnh | Không tạo duplicate ngoài ý muốn với `launchSingleTop` |
| NAV-11 | `Edit(42)` | Về danh sách từ toolbar | Pop đúng history tới List, không để Edit lẩn dưới |
| NAV-12 | Link `/note/42` | Mở ngoài app → Back/Up | Hành vi task/graph hợp lý, không crash |
| NAV-13 | `Detail(999)` | Không có bản ghi Room | NotFound/Error có đường quay lại |
| NAV-14 | `Edit(42)` | Xoay màn hình / resize | Đúng route và bản nháp theo hợp đồng |
| NAV-15 | `List`/`Detail` | App bị dọn tiến trình, khôi phục | Route/ID và dữ liệu Room được xử lý đúng |
| NAV-16 | Cửa sổ rộng | Chọn 42 rồi thu hẹp | Selection nhất quán, Back không đẩy route dư |

### 12.2. Test NavHost bằng TestNavHostController

AndroidX có thư viện `androidx.navigation:navigation-testing` để kiểm tra graph. Mẫu test sau dùng graph **tối giản nhưng thật** với typed routes; không cần Room, vì mục tiêu là hành vi navigation.

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.remember
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.navigation.NavHostController
import androidx.navigation.compose.ComposeNavigator
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.hasRoute
import androidx.navigation.testing.TestNavHostController
import androidx.navigation.toRoute
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@Composable
private fun TinyNotebookGraph(
    controller: NavHostController
) {
    NavHost(controller, startDestination = NotebookList) {
        composable<NotebookList> {
            Button(
                onClick = {
                    controller.navigate(NotebookDetail(42L))
                },
                modifier = Modifier.testTag("open-note-42")
            ) {
                Text("Mở ghi chú 42")
            }
        }

        composable<NotebookDetail> { entry ->
            val noteId = entry.toRoute<NotebookDetail>().noteId

            Button(
                onClick = { controller.popBackStack() },
                modifier = Modifier.testTag("back-to-list")
            ) {
                Text("Về danh sách từ ghi chú $noteId")
            }
        }
    }
}

class TinyNotebookNavigationTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun openDetail_thenBack_returnsToList() {
        lateinit var controller: TestNavHostController

        rule.setContent {
            val context = LocalContext.current
            controller = remember(context) {
                TestNavHostController(context).apply {
                    navigatorProvider.addNavigator(ComposeNavigator())
                }
            }
            TinyNotebookGraph(controller)
        }

        rule.onNodeWithTag("open-note-42").performClick()

        rule.runOnIdle {
            assertTrue(
                controller.currentBackStackEntry
                    ?.destination?.hasRoute<NotebookDetail>() == true
            )
            assertEquals(
                42L,
                controller.currentBackStackEntry
                    ?.toRoute<NotebookDetail>()?.noteId
            )
        }

        rule.onNodeWithTag("back-to-list").performClick()

        rule.runOnIdle {
            assertTrue(
                controller.currentBackStackEntry
                    ?.destination?.hasRoute<NotebookList>() == true
            )
        }
    }
}
~~~

**Lưu ý khi triển khai test:** `TestNavHostController` và `ComposeNavigator` đến từ các artifact Navigation tương ứng. `remember(context)` giữ controller ổn định qua recomposition với cùng Context; có thể thay bằng thiết lập test ở `@Before` như hướng dẫn AndroidX. Test này không chạy WorkManager, không chứng minh ghi Room thành công và không kiểm tra quyền deep link.

### 12.3. Kiểm thử màn hình độc lập

Một `NotebookListScreen` nên nhận:

~~~kotlin
@Composable
fun NotebookListScreen(
    notes: List<NoteSummaryUi>,
    onOpenNote: (Long) -> Unit,
    onSearch: () -> Unit
) {
    // Triển khai LazyColumn hiển thị notes và các callback tại đây.
}
~~~

Với UI test:

- Truyền dữ liệu mẫu cho note `42` và `43`.
- Nhấn vào hàng `42`.
- Assert callback nhận `42L`, không phải `43L`.
- Không cần `NavController` hoặc graph trong test này.

Tương tự, `NotebookEditScreen` nhận `onSave(body)`; test của nó kiểm tra input, lỗi, disable trạng thái đang lưu. Test ViewModel/repository riêng xác nhận save success trước khi route pop. **Tách kiểm thử component khỏi kiểm thử graph** giúp dễ tìm nguyên nhân khi điều hướng sai.

### 12.4. Test trên thiết bị/emulator

Ngoài `TestNavHostController`, chạy thật:

1. Dùng Back gesture, nút Up, và Back của thiết bị để kiểm tra sự khác biệt.
2. Nhập bản nháp chưa lưu, bấm Back; xác minh cảnh báo thay vì rời trang.
3. Xoay thiết bị, đổi ngôn ngữ/hướng và kiểm tra route ID, selection và bản nháp.
4. Mở liên kết `https://learn.example.com/note/42` từ trình duyệt, cả khi app đang chạy và khi chưa chạy.
5. Gõ tìm kiếm, mở một kết quả, Back; kiểm tra query/scroll được giữ theo yêu cầu.
6. Vào split-screen hoặc kéo resize trên máy hỗ trợ; kiểm tra không thêm route/stack dư và state không bị lệch.
7. Lưu Room thành công, tắt mạng, pop Edit; Detail vẫn phải đọc được bản nháp local.
8. Thử `force-stop` rồi mở lại để **kiểm tra dữ liệu đã lưu Room**; đừng dùng force-stop như mô phỏng tương đương system-initiated process death cho `SavedStateHandle`.

### 12.5. Những gì test không chứng minh

- Assert stack đúng **không chứng minh** bản nháp đã lưu.
- Preview của Composable **không chứng minh** Back từ deep link hoạt động.
- Test trên một điện thoại không bao quát task/deep link trên tablet hoặc desktop mode.
- Activity recreation trong test không tương đương xóa app data.
- Một test Back từ List không đủ kiểm tra Back từ Search/Detail/Edit.
- Một route `@Serializable` có type safety không thay thế kiểm tra authorization.

---

## 13. Các lỗi thiết kế thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Bấm Lưu rồi Back quay về Edit | Dùng `navigate(Detail)` thay vì pop Edit | Chỉ pop sau khi save local thành công |
| Back từ kết quả tìm kiếm nhảy thẳng List | Xóa Search khỏi stack không chủ đích | Giữ `[List, Search, Detail]` |
| Bấm cùng một hàng liên tục tạo nhiều Detail giống nhau | Event bị phát trùng hoặc `navigate()` lặp | Điều phối sự kiện và cân nhắc `launchSingleTop` |
| Màn hình nào cũng tạo `rememberNavController()` mới | Có nhiều controller không cùng graph | Đặt controller ở parent/NavHost phù hợp |
| ViewModel gọi `navController.navigate(...)` | UI/navigation bị trộn vào state holder | ViewModel phát event; UI route điều hướng |
| Route truyền cả đối tượng Room Entity/body | Dữ liệu lớn/lỗi thời, khó restore | Truyền ID và tải ở repository |
| Mở `Detail(999)` làm crash | Giả định ID luôn tồn tại | Có Loading/NotFound/Forbidden/Error |
| Chuyển từ Edit về Detail trước khi Room commit | Pop sớm và coroutine bị hủy | Chờ kết quả local save thành công |
| Back có cảnh báo nhưng Up thoát ngay | Chính sách unsaved chỉ áp dụng một đường | Dùng cùng handler xác nhận cho cả Back/Up |
| Quay lại Search mất query | State giữ bằng biến cục bộ hoặc entry bị pop | `rememberSaveable`/ViewModel đúng scope và giữ entry |
| Hai ghi chú dùng chung một bản nháp | ViewModel scope quá rộng hoặc ID không được key | Scope theo entry/ID; kiểm tra repository query |
| Xoay khiến route về List | Đặt route trong state `remember` tự tạo, không dùng NavHost đúng | Dùng controller/restore của Navigation |
| Deep link có thể mở ghi chú riêng tư | Tin ID trong route như quyền truy cập | Kiểm tra xác thực/authorization tại data/domain |
| `popUpTo` inclusive sai, làm mất root | Loại cả entry đích ngoài ý định | Phân biệt inclusive true/false, test stack |
| Có bottom tabs nhưng tab mất vị trí mỗi lần đổi | Không áp dụng saveState/restoreState theo graph | Dùng multiple back stack pattern phù hợp |
| Wide layout list tô sáng 42, detail lại hiển thị 43 | Hai nguồn selected ID khác nhau | Chọn một owner cho navigation/selection |
| Mỗi recomposition lại điều hướng | Gọi navigate trong thân Composable không gắn event/effect | Điều hướng từ callback hoặc event được xử lý đúng |

### 13.1. Chống “điều hướng thay cho state”

Không phải sự thay đổi nào cũng cần push destination:

- Gõ một ký tự trong ô tìm kiếm: **cập nhật query state**, không tạo route mới.
- Tô đậm ghi chú đang chọn trong hai-pane layout: có thể chỉ đổi selection state.
- Đổi trang tab trong cùng màn hình: tùy thiết kế, có thể là state cục bộ.
- Mở màn hình chỉnh sửa mới có vòng đời/back behavior riêng: **thường** là một destination.
- Hiển thị cảnh báo bỏ bản nháp: có thể dùng `AlertDialog` như state UI cục bộ, không nhất thiết là route.

Đừng sử dụng navigation để giải quyết mọi tương tác. Route nên phản ánh **một trạng thái điều hướng có ý nghĩa với người dùng và lịch sử Back**.

---

## 14. Bài thực hành: tự vẽ stack cho sổ tay

### 14.1. Đề bài

Ứng dụng Sổ tay có các destination:

~~~text
NotebookList
NotebookSearch
NotebookDetail(noteId: Long)
NotebookEdit(noteId: Long)
~~~

Người học thực hiện theo thứ tự:

1. Khởi động ứng dụng từ launcher.
2. Bấm **Tìm kiếm**.
3. Tìm thấy ghi chú `43`, nhấn kết quả.
4. Từ chi tiết ghi chú `43`, chọn **Chỉnh sửa**.
5. Gõ thêm một câu vào bản nháp nhưng **chưa lưu**.
6. Bấm system Back, thấy cảnh báo; chọn **Tiếp tục viết**.
7. Bấm **Lưu**; Room hoàn tất thành công và ViewModel phát `Saved`.
8. Bấm Back từ chi tiết.
9. Bấm Back từ tìm kiếm.
10. Mở ghi chú `42` từ danh sách, rồi bấm Up.

**Yêu cầu A:** Vẽ hoặc ghi stack **sau các bước 1–4, 6–10**. Chỉ ghi stack màn hình, không cần entry graph nội bộ.

**Yêu cầu B:** Chỉ rõ bước nào cần `navigate`, bước nào cần `popBackStack`/`navigateUp` và bước nào **không thay stack**.

**Yêu cầu C:** Giải thích vì sao bước 7 không được gọi `navigate(NotebookDetail(43))`.

**Yêu cầu D:** Với `NotebookEdit(noteId=43)`, nêu dữ liệu nào thuộc route, dữ liệu nào phải tải từ Room và cách bảo vệ bản nháp chưa lưu.

**Yêu cầu E:** Thiết kế hai ca kiểm thử: một cho Back từ tìm kiếm, một cho lưu Room thất bại không pop Edit.

### 14.2. Tự đối chiếu stack

| Bước | Back stack sau bước | Giải thích |
|---|---|---|
| 1 | `[List]` | Start destination |
| 2 | `[List, Search]` | Push Search |
| 3 | `[List, Search, Detail(43)]` | Push Detail từ Search |
| 4 | `[List, Search, Detail(43), Edit(43)]` | Push Edit |
| 6 | `[List, Search, Detail(43), Edit(43)]` | Chọn tiếp tục viết nên **không pop** |
| 7 | `[List, Search, Detail(43)]` | Chỉ pop Edit khi Room lưu thành công |
| 8 | `[List, Search]` | Back từ Detail |
| 9 | `[List]` | Back từ Search |
| 10a | `[List, Detail(42)]` | Push Detail 42 |
| 10b | `[List]` | Up từ Detail quay về List |

Bước 5 chỉ thay **body bản nháp**, không thay back stack. Bước 6 mở/đóng dialog là UI state, không push route mới theo mô hình bài này.

### 14.3. Đáp án tình huống lỗi

- **Không navigate Detail ở bước 7** vì `Detail(43)` đã nằm ngay dưới `Edit(43)`. Nếu push Detail mới, stack thành `[List, Search, Detail(43), Edit(43), Detail(43)]`; Back sẽ đưa người học về editor cũ.
- **Argument của Edit:** `noteId = 43L`. **Không truyền cả body** qua route. ViewModel tải body từ Room/repository, giữ state nhập chưa lưu theo scope, và chỉ báo Saved khi Room ghi thành công.
- **Room lưu lỗi:** tiếp tục ở `Edit(43)`, giữ nội dung đang gõ, hiển thị lỗi cụ thể và cho thử lại; không pop.
- **Back từ Search sau khi quay lại:** quay về List với đường đi kỳ vọng, không tạo một List khác ở trên.
- **Back từ Detail sau tìm kiếm:** quay lại Search, không nhảy về List vì Search còn trong stack.

### 14.4. Mẫu câu hỏi tự kiểm tra

1. `NavHost` và `NavController` khác nhau thế nào?
2. Một `composable<NotebookDetail>` có thể phục vụ cả ghi chú `42` và `43` không?
3. Nếu route đã dùng `@Serializable`, vì sao vẫn phải kiểm tra quyền đọc ghi chú?
4. Vì sao `popBackStack()` phù hợp hơn `navigate(Detail)` sau khi lưu Edit thành công?
5. `navigateUp()` có phải luôn giống system Back khi mở deep link từ app khác không?
6. Nếu `SavedStateHandle` có `noteId`, có cần truyền cả body vào route không?
7. Bấm Back từ một kết quả tìm kiếm nên quay về đâu và vì sao?
8. `launchSingleTop` có xóa mọi entry trùng sâu trong stack không?
9. `rememberSaveable` có làm body ghi chú sống qua mọi kiểu force-stop/xóa dữ liệu không?
10. Khi wide layout dùng hai pane, có nhất thiết push destination mỗi lần chọn một hàng không?
11. Lỗi nào cần unit test ViewModel, lỗi nào cần Navigation UI Test?
12. Nếu đang ở entry gốc và `popBackStack()` trả `false`, có nên tự push thêm gốc không?

**Đáp án ngắn:** (1) Host hiển thị graph; controller quản lý navigation/stack; (2) có, ID khác; (3) type safety không phải authorization; (4) tránh entry trùng; (5) không; (6) không; (7) Search; (8) không; (9) không; (10) không; (11) save outcome vs đường đi/back stack; (12) không tự động, xác định hành vi Activity/task.

---

## 15. Checklist nghiệm thu

- [ ] Đã liệt kê destination và mục đích của mỗi màn hình trước khi code.
- [ ] Route có tên rõ và chỉ mang dữ liệu nhỏ cần thiết, ví dụ `noteId`.
- [ ] Có một `NavHost`/`NavController` owner phù hợp cho luồng Sổ tay.
- [ ] Compose screens nhận callback, không giữ NavController để tự điều hướng.
- [ ] `List → Detail → Edit` đúng thứ tự stack; Save thành công pop về Detail có sẵn.
- [ ] `List → Search → Detail` khi Back về Search, không nhảy qua lịch sử.
- [ ] System Back và toolbar Up có hành vi được định nghĩa và kiểm thử.
- [ ] Editor chặn rời khi có bản nháp chưa lưu; save lỗi không pop entry.
- [ ] Mở Edit bằng ID đúng; repository kiểm tra ghi chú tồn tại và có quyền truy cập.
- [ ] ViewModel được scope đúng entry hoặc graph; không lẫn dữ liệu ghi chú khác.
- [ ] Dữ liệu bền vững ở Room; route và saved state không gánh body lớn.
- [ ] Không điều hướng vì recomposition hay một lần Flow phát lặp ngoài ý muốn.
- [ ] Có chính sách cho double tap, `launchSingleTop` và `popUpTo` khi cần.
- [ ] Deep link được kiểm tra cả graph, Manifest, quyền truy cập và Back/Up.
- [ ] Ở cửa sổ rộng, selected ID và pane không mâu thuẫn với navigation state.
- [ ] Có test cho bắt đầu graph, click, Back/Up, query search, save success/failure.
- [ ] Đã thử Activity recreation, mất mạng và mở lại ghi chú đã lưu.
- [ ] Nếu app có bottom tabs, đã xác định có cần multiple back stacks hay không.

**Kết luận:** xây dựng điều hướng tốt không phải viết thật nhiều lời gọi `navigate()`. Hãy xác định trước **màn hình nào là destination, lịch sử Back người dùng kỳ vọng và dữ liệu nào thuộc route**. Navigation Compose giữ back stack; ViewModel quản lý state của màn hình; Room giữ ghi chú; WorkManager đồng bộ nền. Khi mỗi thành phần có trách nhiệm rõ, người học có thể tìm, mở, sửa và quay lại ghi chú mà không bị lặp màn hình, mất bản nháp hoặc lạc hướng sau deep link và thay đổi kích thước.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Android Developers — Type safety in Navigation Compose](https://developer.android.com/guide/navigation/design/type-safety)
- [Android Developers — Design your navigation graph](https://developer.android.com/guide/navigation/design)
- [Android Developers — Navigation and the back stack](https://developer.android.com/guide/navigation/backstack)
- [Android Developers — Navigate with options](https://developer.android.com/guide/navigation/use-graph/navoptions)
- [Android Developers — Support multiple back stacks](https://developer.android.com/guide/navigation/backstack/multi-back-stacks)
- [Android Developers — Deep links](https://developer.android.com/guide/navigation/design/deep-link)
- [Android Developers — Test Compose navigation](https://developer.android.com/guide/navigation/testing/compose)
- [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving)
- [Android Developers — SavedStateHandle and ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
