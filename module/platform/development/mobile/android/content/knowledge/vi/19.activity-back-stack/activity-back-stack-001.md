# Phân biệt back stack của Activity với điều hướng bên trong Compose

> **Học phần:** Activity và task stack  
> **Phạm vi:** Phát triển Android bằng Kotlin và Jetpack Compose, điều phối màn hình với ViewModel và StateFlow, đọc ghi chú qua Room, đồng bộ ngoại tuyến với WorkManager, kiểm thử trên thiết bị và chuẩn bị phát hành Google Play. Bài tập trung vào **hai tầng lịch sử điều hướng khác nhau**: back stack của các `Activity` do Android quản lý và back stack của các **destination** do Navigation Compose quản lý.

## 1. Bài toán: nhấn Back đang quay về đâu?

Một ứng dụng ghi chú có những màn hình sau:

- **Danh sách ghi chú**.
- **Chi tiết ghi chú**.
- **Chỉnh sửa ghi chú**.
- **Xem ảnh đính kèm** bằng một Activity riêng hoặc một ứng dụng khác.

Trên giao diện, người dùng có thể lần lượt vào danh sách → chi tiết → chỉnh sửa → xem ảnh. Nhưng **không thể kết luận rằng cả bốn màn hình đều là bốn Activity**. Với kiến trúc một Activity và Navigation Compose, ba màn hình đầu có thể chỉ là ba *destination* bên trong **cùng một Activity**. Màn hình xem ảnh mới có thể tạo thêm Activity nếu ứng dụng thiết kế như vậy.

Nhấn nút **Back** có thể:

1. Đóng dialog hoặc hủy thao tác chỉnh sửa đang cần xác nhận.
2. Pop một destination trong Navigation Compose.
3. Trở về Activity trước đó trong task của hệ thống.
4. Khi đã ở gốc task, đưa ứng dụng về nền hoặc thực hiện hành vi Back của hệ thống tương ứng phiên bản/cấu hình.

Bốn kết quả này thuộc những tầng quyết định khác nhau. Bài học giúp nhận diện tầng nào đang nắm lịch sử điều hướng, ai xử lý Back, và cách giữ dữ liệu nhất quán dù người dùng rời hoặc quay lại màn hình.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích **task, Activity back stack, NavController, NavBackStackEntry** bằng ví dụ cụ thể.
2. Vẽ hai back stack cùng lúc mà không nhầm composable với Activity.
3. Dùng `NavHost`, `navigate`, `popBackStack` và `navigateUp` đúng trường hợp.
4. Hiểu `BackHandler`, toolbar Up, deep link, nhiều tab, nhiều Activity và predictive Back.
5. Chọn scope ViewModel và cách khôi phục state theo vòng đời của destination.
6. Kiểm thử thứ tự Back, process death, offline-first và giới hạn của các công cụ tự động.

## 2. Task và Activity back stack do Android quản lý

**Task** là một nhóm Activity đại diện cho một công việc người dùng đang thực hiện. Hệ thống quản lý lịch sử Activity thuộc task, thường theo cơ chế **last in, first out**: một Activity mới được đưa lên trên; khi Activity trên cùng bị kết thúc hoặc được loại bỏ phù hợp, Activity trước đó xuất hiện lại.

Ví dụ khi ứng dụng có ba Activity độc lập:

```text
Task #1 (trên cùng nằm bên phải)

[ MainActivity ] -> [ AccountActivity ] -> [ PhotoViewerActivity ]
                                                  ^ foreground

Back từ PhotoViewerActivity
    -> PhotoViewerActivity kết thúc theo luồng thông thường
    -> AccountActivity ở phía dưới lại hiển thị
```

Những điều cần hiểu:

- Mỗi Activity có **vòng đời Activity** như `onCreate`, `onStart`, `onResume`, `onPause`, `onStop` và `onDestroy`.
- Android quản lý các bản ghi Activity trong task; **Activity không phải nơi lưu bền vững nội dung ghi chú**.
- Việc gọi `startActivity(...)` có thể đưa Activity lên task; `finish()` yêu cầu kết thúc Activity hiện tại.
- Task stack **không nhất thiết luôn là một ngăn xếp LIFO đơn giản**: launch mode, intent flags, deep link, task affinity và hành vi hệ thống có thể thay đổi cách tái sử dụng hay làm sạch Activity.
- Một ứng dụng có thể tham gia nhiều task; một task cũng có thể chứa Activity của các ứng dụng khác, tùy cách khởi chạy và chính sách hệ thống.

**Cẩn thận với nút Back tại gốc task.** Trên những phiên bản Android mới, hành vi Back khi đang ở root launcher Activity có thể là đưa task về nền thay vì kết thúc Activity ngay. Vì vậy, không nên giảng dạy quy tắc tuyệt đối “nhấn Back lúc nào cũng gọi `finish()`”.

## 3. Navigation Compose quản lý back stack của destination

Ứng dụng Android hiện đại thường dùng **một Activity làm host** cho giao diện Compose. Bên trong Activity, `NavHost` hiển thị destination đang điều hướng; `NavController` giữ lịch sử các **NavBackStackEntry**.

```text
Task do Android quản lý:
[ MainActivity ]
       |
       v
NavController bên trong MainActivity:
[ notes ] -> [ notes/42 ] -> [ notes/42/edit ]
                                    ^ destination đang hiện
```

Khi nhấn Back tại màn chỉnh sửa:

- Navigation Compose có thể pop `notes/42/edit` khỏi **NavController back stack**.
- Destination `notes/42` trở thành destination hiện tại.
- **Task vẫn chỉ chứa MainActivity**, không có Activity nào vừa bị pop.
- `MainActivity.onDestroy()` **không** xảy ra chỉ vì chuyển từ editor về chi tiết.

### Một destination là gì?

Trong Navigation Compose, một destination thường là một khai báo `composable(route) { ... }` trong graph điều hướng. Nó được đại diện trong lịch sử bằng `NavBackStackEntry`, không phải một instance Activity.

Một `NavBackStackEntry` gắn với thông tin như:

- Route và arguments của destination.
- `LifecycleOwner` của entry.
- `ViewModelStoreOwner` và `SavedStateRegistryOwner` phù hợp.
- Saved state hỗ trợ tạo lại nội dung khi điều hướng hoặc hệ thống khôi phục.

**Quan trọng:** “back stack có ba entry” không có nghĩa Compose đồng thời dựng và giữ nguyên **ba cây UI hoàn chỉnh**. Navigation có thể điều phối lifecycle/transition và nội dung trong composition theo trạng thái thực tế; UI đã pop thường không được giữ sống như một Activity riêng.

## 4. So sánh hai back stack

| Tiêu chí | Activity / task back stack | Navigation Compose back stack |
|---|---|---|
| Ai quản lý? | Android framework và Activity/task manager. | `NavController` thông qua Navigation library. |
| Đơn vị lịch sử | **Activity record** thuộc task. | **NavBackStackEntry** trong graph điều hướng. |
| Thao tác tạo mục mới | Thường là `startActivity(intent)`. | Thường là `navController.navigate(route)`. |
| Thao tác quay lại | Hệ thống dispatch Back; Activity trên cùng có thể kết thúc/đưa task về nền theo tình huống. | Navigation có thể `popBackStack()`, hiện destination trước. |
| Vòng đời chính | `Activity` lifecycle. | `NavBackStackEntry` lifecycle và composition của destination. |
| ViewModel thường gắn ở đâu? | Activity-scoped ViewModel nếu dùng owner Activity. | Entry-scoped hoặc graph-scoped ViewModel, theo owner đã chọn. |
| Khi pop một mục | Có thể kết thúc một Activity. | Có thể loại một entry trong cùng Activity. |
| Deep link | Android Intent/task quyết định Activity được mở. | `NavController` quyết định destination/arguments trong graph. |
| Hệ thống Recents | Hiển thị task hoạt động gần đây. | Không hiển thị từng destination Compose như từng app/task riêng. |
| Process death | Các instance Activity cũ mất; task có thể được phục hồi có điều kiện. | NavController và ViewModel cũ trong RAM mất; có thể khôi phục trạng thái điều hướng nhờ saved state, rồi dựng lại data. |

Một ứng dụng **có thể dùng cả hai**. Ví dụ một `MainActivity` chứa Navigation Compose để quản lý danh sách và chi tiết, nhưng mở `DocumentViewerActivity` riêng để hiển thị tài liệu. Khi đó, người dùng có lịch sử Activity ở ngoài và lịch sử destination ở trong.

## 5. Hai tầng stack cùng tồn tại: ví dụ ghi chú và xem ảnh

Giả sử người dùng đi theo thứ tự:

1. Mở ứng dụng vào `MainActivity`.
2. Đi từ `notes` sang `notes/42` trong Navigation Compose.
3. Đi tiếp đến `notes/42/edit` cũng trong NavHost.
4. Nhấn **Xem ảnh** và mở `PhotoViewerActivity` bằng Intent.

Trạng thái lúc đó:

```mermaid
flowchart TD
    T["Task của Android"] --> A["MainActivity"]
    T --> B["PhotoViewerActivity - foreground"]
    A --> N["NavController trong MainActivity"]
    N --> N1["notes"]
    N --> N2["notes/42"]
    N --> N3["notes/42/edit - destination hiện hành"]
```

Bây giờ nhấn Back:

- **Lần đầu** (khi `PhotoViewerActivity` đang ở trên): xử lý Back của hệ thống cho Activity xem ảnh, thường đóng Viewer và trở về `MainActivity`.
- **Lần thứ hai** (sau khi quay lại `MainActivity`): Navigation Compose có thể pop `notes/42/edit` và về `notes/42`.
- **Lần thứ ba**: Navigation Compose có thể pop `notes/42` và về `notes`.
- **Ở màn gốc `notes`**: nếu không còn destination nội bộ phù hợp để pop, Back được xử lý theo hành vi Activity/task/root của hệ thống.

Không nên mô tả lần Back đầu tiên là “NavController pop một destination” vì **NavController không sở hữu PhotoViewerActivity**. Tương tự, lần Back thứ hai không yêu cầu hệ thống hủy `MainActivity`.

### Một đoạn Activity mở viewer

```kotlin
import android.content.Intent
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {
    fun openPhotoViewer(noteId: Long) {
        val intent = Intent(this, PhotoViewerActivity::class.java).apply {
            putExtra("note_id", noteId)
        }
        startActivity(intent)
    }
}
```

Đoạn mã minh họa việc **mở Activity** bằng Intent; `PhotoViewerActivity` phải được định nghĩa/khai báo phù hợp trong ứng dụng. Một tác vụ tương tự chỉ chuyển màn hình Compose không nên gọi `startActivity`.

## 6. NavHost cơ bản: danh sách và chi tiết là hai destination

Ví dụ một Activity host duy nhất, các màn hình con là composable:

```kotlin
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

@Composable
fun NotesApp() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable("notes") {
            NotesListRoute(
                onOpenNote = { noteId: Long ->
                    navController.navigate("notes/$noteId")
                }
            )
        }

        composable("notes/{noteId}") { entry ->
            val noteId = entry.arguments
                ?.getString("noteId")
                ?.toLongOrNull()

            if (noteId == null || noteId <= 0L) {
                InvalidNoteRoute(
                    onBack = { navController.popBackStack() }
                )
            } else {
                NoteDetailRoute(
                    noteId = noteId,
                    onBack = { navController.popBackStack() }
                )
            }
        }
    }
}
```

Trong ví dụ:

- `rememberNavController()` tạo/ghi nhớ controller cho graph của màn hình.
- `NavHost` kết nối controller với khai báo các destination.
- `composable("notes")` là destination danh sách.
- `composable("notes/{noteId}")` là destination chi tiết; `noteId` là **route argument**, không phải ID của Activity.
- `navigate("notes/42")` thêm đường đi điều hướng nội bộ vào NavController theo chính sách hiện hành.
- `popBackStack()` yêu cầu quay lại destination trước trong NavController, **không gọi `finish()` trên Activity**.

Các hàm `NotesListRoute`, `NoteDetailRoute` và `InvalidNoteRoute` là composable do ứng dụng triển khai ở tầng UI; ví dụ này chỉ tập trung vào logic điều hướng. Khi xây app thật, cần cung cấp repository/ViewModel và hiển thị trạng thái tải/lỗi cho mỗi route.

**Ghi chú về argument:** mã minh họa parse chuỗi ID từ route đơn giản. Với hệ thống thực tế, cân nhắc **route kiểu an toàn** theo phiên bản Navigation đang dùng để tránh ghép chuỗi tùy tiện, đặc biệt với argument có ký tự đặc biệt. Với ID lấy từ deep link bên ngoài, luôn kiểm tra định dạng và quyền truy cập trước khi đọc dữ liệu.

## 7. Navigate không phải startActivity

Hai thao tác sau có **tác động khác nhau**:

```kotlin
// Điều hướng giữa destination trong cùng NavController:
navController.navigate("notes/42")

// Khởi chạy một Activity:
startActivity(Intent(this, PhotoViewerActivity::class.java))
```

Sự khác nhau thường quan sát được trong những tình huống:

- **Activity lifecycle:** `startActivity` có thể khiến Activity hiện tại chuyển sang trạng thái paused/stopped; `navigate` đến destination khác trong `NavHost` không nhất thiết khiến Activity host đổi trạng thái lifecycle.
- **State trong ViewModel:** Activity-scoped ViewModel có thể sống khi điều hướng giữa nhiều destination. Entry-scoped ViewModel có thể bị xóa khi entry bị pop, dù Activity vẫn sống.
- **Task của Android:** một destination mới không tự tạo thêm task hay Activity record.
- **Recents và app switching:** chuyển destination trong một Activity thường không tạo một mục Recents mới.
- **API result:** giao tiếp giữa hai Activity có cơ chế Activity Result phù hợp; dữ liệu giữa các destination Compose có thể được truyền qua route, ViewModel dùng chung có scope rõ, hoặc saved-state result tùy nhu cầu.

Đừng dùng `startActivity` chỉ vì muốn hiển thị “màn hình mới”. Nếu mọi màn hình thuộc cùng trải nghiệm Compose, **single-Activity + Navigation Compose** thường tạo ranh giới điều hướng rõ ràng hơn.

## 8. Ai nhận nút Back trước?

Trên Android hiện đại, hệ thống Back được điều phối qua cơ chế của Activity, chẳng hạn `OnBackPressedDispatcher`/AndroidX Activity, và các callback đang được đăng ký, enabled, theo thứ tự ưu tiên của dispatcher. Navigation Compose tích hợp với cơ chế này để pop destination khi có thể.

Không nên ghi nhớ quy tắc quá đơn giản “NavController luôn được gọi trước” hoặc “Activity luôn được gọi trước”. Thứ tự thực tế phụ thuộc **callback nào đang enabled** và cấu trúc composition/lifecycle.

Một thứ tự xử lý về mặt ý định UX có thể là:

1. Dialog đang mở nhận và xử lý việc đóng của chính nó.
2. Màn chỉnh sửa có bản nháp chưa lưu hỏi xác nhận rời màn.
3. Nếu không có chặn đặc biệt, Navigation Compose quay lại destination trước.
4. Nếu graph không còn destination phù hợp để quay lại, Activity/system xử lý Back theo task.

**Đừng đặt một `BackHandler(enabled = true)` vô điều kiện ở gốc ứng dụng rồi bỏ qua Back.** Nó có thể chặn cơ chế quay lại đúng, khiến người dùng mắc kẹt ở màn hiện tại và làm predictive Back hoạt động không phù hợp.

## 9. BackHandler: chặn Back khi có thay đổi chưa lưu

Màn chỉnh sửa ghi chú có thể yêu cầu xác nhận trước khi bỏ bản nháp. Ta chỉ xử lý Back tùy chỉnh **khi thực sự có thay đổi chưa lưu**.

```kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun EditBackGuard(
    hasUnsavedChanges: Boolean,
    onDiscardAndLeave: () -> Unit
) {
    var confirmDiscard by rememberSaveable {
        mutableStateOf(false)
    }

    BackHandler(enabled = hasUnsavedChanges && !confirmDiscard) {
        confirmDiscard = true
    }

    if (confirmDiscard) {
        AlertDialog(
            onDismissRequest = { confirmDiscard = false },
            title = { Text("Bỏ thay đổi?") },
            text = {
                Text("Những thay đổi chưa lưu có thể bị mất.")
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        confirmDiscard = false
                        onDiscardAndLeave()
                    }
                ) {
                    Text("Bỏ và quay lại")
                }
            },
            dismissButton = {
                TextButton(onClick = { confirmDiscard = false }) {
                    Text("Tiếp tục sửa")
                }
            }
        )
    }
}
```

**Cách dùng:** đặt `EditBackGuard` trong destination chỉnh sửa và truyền callback `onDiscardAndLeave` (thường gọi `navController.popBackStack()` trong môi trường có destination trước). Toolbar Back/Up **cũng phải đi qua cùng quy tắc xác nhận**; nếu toolbar gọi trực tiếp `popBackStack()` thì người dùng có thể bỏ qua cảnh báo.

`rememberSaveable` ở đây phục vụ trạng thái dialog nhỏ khi UI được dựng lại theo đường saved state phù hợp. **Bản nháp quan trọng** cần ViewModel và cơ chế lưu/khôi phục riêng, không nên chỉ nằm trong một biến `remember`.

Khi `hasUnsavedChanges = false`, `BackHandler` bị vô hiệu hóa; Navigation/system có thể xử lý Back bình thường. Khi dialog mở, dialog thường quản lý việc dismiss theo semantics riêng của nó; cần kiểm thử trên phiên bản Compose/Material thực tế và với gesture Back.

## 10. Nút Back của hệ thống khác nút Up trên toolbar

**System Back** biểu thị “quay về trạng thái/ngữ cảnh người dùng vừa đi qua” theo lịch sử và callback đang hoạt động. **Up** trên thanh ứng dụng thường biểu thị “đi lên màn cha có thứ bậc trong ứng dụng”.

Ví dụ:

- Người dùng mở `notes` → `notes/42` bằng thao tác trong ứng dụng: Back và Up thường cùng trở về danh sách.
- Người dùng mở `notes/42` **trực tiếp từ một deep link bên ngoài**: lịch sử trước đó có thể ở ứng dụng khác hoặc task khác. Back có thể đưa người dùng về nguồn đã mở link; Up có thể cần điều hướng đến màn danh sách thuộc ứng dụng.
- Khi ở một dialog, Back có thể đóng dialog trước, còn Up trên toolbar có thể theo chính sách điều hướng của màn hình nền.

Navigation có `navController.navigateUp()` và `navController.popBackStack()`:

```kotlin
// Quay lại entry trước trong NavController nếu tồn tại.
val didPop = navController.popBackStack()

// Hành vi điều hướng "Up" theo graph/cấu hình Navigation.
val didNavigateUp = navController.navigateUp()
```

Trong nhiều đường đi đơn giản, hai lệnh cho kết quả giống nhau. Nhưng **đừng mặc định chúng hoàn toàn tương đương**, đặc biệt với deep link, task hierarchy và cấu trúc graph. Khi xử lý toolbar Up, hãy xác định hành vi mong muốn nếu màn chi tiết được mở trực tiếp mà không có entry danh sách trước.

### Nếu popBackStack() trả false

`popBackStack()` trả về Boolean cho biết lời gọi có pop thành công hay không theo điều kiện của controller. Không nên tiếp tục gọi `popBackStack()` lặp vô hạn. Hãy thiết kế fallback có ý nghĩa, chẳng hạn điều hướng về destination danh sách nếu đang ở màn mở trực tiếp, hoặc để hệ thống xử lý Activity/task ở ranh giới thích hợp.

Đừng gọi `finish()` từ một composable chỉ vì `popBackStack()` trả `false` mà chưa xác định app/task và trải nghiệm deep link cần gì.

## 11. Điều hướng nhiều lần: tránh tạo entry trùng

Người dùng có thể chạm cùng ghi chú nhiều lần hoặc nhấn nhanh nút chuyển tab. Với `navigate(route)` mặc định, có thể xuất hiện các entry trùng route, tùy đường đi và graph.

Ví dụ muốn không thêm lại **cùng destination đang ở đỉnh**:

```kotlin
navController.navigate("notes/42") {
    launchSingleTop = true
}
```

`launchSingleTop` giúp tránh tạo bản sao mới của cùng destination nếu nó đã là điểm đến ở đỉnh stack theo quy tắc Navigation. Nó **không** phải biện pháp tổng quát ngăn mọi bản sao route đã xuất hiện sâu trong history, và không thay thế việc chống click trùng khi yêu cầu có side effect dữ liệu.

Một lựa chọn khác là pop về màn danh sách trước khi chuyển sang chi tiết:

```kotlin
navController.navigate("notes/42") {
    popUpTo("notes") {
        inclusive = false // Giữ màn danh sách.
    }
    launchSingleTop = true
}
```

Khi route `notes` có trong stack, hành vi trên loại các destination phía trên nó theo `popUpTo` rồi chuyển vào chi tiết. Nếu `notes` **không nằm trong stack** (ví dụ đường mở deep link hoặc graph khác), không nên giả định quy tắc này luôn thành công như khi đi từ màn danh sách.

**Không dùng popUpTo như một lệnh xóa lịch sử tùy tiện.** Việc xóa entry có thể làm mất ViewModel và saved state thuộc entry đó khi chúng không được lưu giữ có chủ đích.

## 12. Bottom navigation: nhiều lịch sử nội bộ, không tạo nhiều task Android

Một ứng dụng có ba tab `Ghi chú`, `Tìm kiếm`, `Cài đặt`. Người dùng muốn mở chi tiết ghi chú trong tab Ghi chú, chuyển sang Cài đặt, rồi quay lại Ghi chú mà **không mất vị trí và lịch sử điều hướng**.

Navigation có cơ chế lưu/khôi phục state của entry khi chuyển giữa các tab; mẫu thường gặp:

```kotlin
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController

fun selectTab(
    navController: NavHostController,
    tabRoute: String
) {
    navController.navigate(tabRoute) {
        popUpTo(navController.graph.findStartDestination().id) {
            saveState = true
        }
        launchSingleTop = true
        restoreState = true
    }
}
```

Đoạn code giả định `tabRoute` là destination hợp lệ trong graph của ứng dụng và controller đã gắn với `NavHost`.

- `popUpTo(...){ saveState = true }` cho phép Navigation lưu state của các entry bị pop theo cơ chế hỗ trợ.
- `restoreState = true` yêu cầu khôi phục state đã lưu khi quay lại route phù hợp.
- `launchSingleTop = true` giúp tránh chồng thêm một tab đã ở đỉnh.

**Điều này không tạo ba Activity task khác nhau.** Người dùng vẫn ở trong cùng Activity host và graph điều hướng, dù trải nghiệm giống nhiều lịch sử con. Cách tổ chức graph, các entry và trạng thái được lưu có ảnh hưởng đến kết quả; nên kiểm thử các đường đi thực tế thay vì chỉ dựa trên một đoạn cấu hình điều hướng.

Đặc biệt, `saveState/restoreState` của Navigation không thay thế **Room** cho dữ liệu đã lưu hoặc **WorkManager** cho tác vụ nền.

## 13. Deep link: hai hệ thống tham gia vào cùng một lần mở màn hình

Giả sử người dùng chạm vào link `https://example.com/notes/42` trong trình duyệt hoặc thông báo.

Có hai phần khác nhau:

1. **Android quyết định Activity/task nào nhận Intent**, dựa trên intent filter, trạng thái task, launch mode/flags và cấu hình ứng dụng.
2. **Navigation Compose quyết định destination/arguments cần hiển thị**, khi link được kết nối với graph và NavController xử lý phù hợp.

```mermaid
flowchart LR
    A["Browser / Notification / Intent"] --> B["Android Activity & task routing"]
    B --> C["MainActivity"]
    C --> D["NavController / deep link"]
    D --> E["notes/42"]
    E --> F["DetailsViewModel + Room"]
```

Link không có nghĩa là Android tự tạo một `NoteDetailActivity`. Trong kiến trúc single-Activity, Intent có thể mở `MainActivity` rồi Navigation đi tới `notes/42`.

### Các câu hỏi cần kiểm tra

- App đã khai báo đúng **intent filter** và xử lý xác minh link theo yêu cầu sản phẩm chưa?
- Nếu Activity hiện có được **tái sử dụng** và nhận Intent mới qua `onNewIntent`, luồng đã bàn giao Intent cho Navigation đúng cách chưa?
- Có thể nhận một ID không hợp lệ hoặc một ghi chú đã bị xóa không? UI phải hiển thị state phù hợp.
- System Back từ màn chi tiết được mở từ ngoài ứng dụng đi về đâu? Toolbar Up đi về đâu? **Không mặc định hai hướng giống nhau.**
- Link có thể chứa dữ liệu nhạy cảm không? Không tin một ID trên URL là đủ để cấp quyền đọc ghi chú; kiểm tra quyền tại tầng dữ liệu/server khi cần.

Deep link và notification còn có thể sử dụng `PendingIntent` cùng các cờ liên quan đến task. Đường đi từ notification cần test **riêng**, vì lịch sử Activity có thể khác đường đi do người dùng mở app từ launcher.

## 14. Activity flags, launch mode và tác động lên stack hệ thống

Trong hệ thống nhiều Activity, các flag và launch mode thay đổi cách task stack được hình thành.

| Khả năng | Tác động khái niệm | Cảnh báo |
|---|---|---|
| `Intent.FLAG_ACTIVITY_NEW_TASK` | Có thể tìm/tạo task phù hợp để khởi chạy Activity theo quy tắc hệ thống. | Không đồng nghĩa luôn tạo task mới. |
| `Intent.FLAG_ACTIVITY_CLEAR_TOP` | Khi Activity đích đã có trong task phù hợp, các Activity phía trên có thể bị loại bỏ để đưa đích lên. | Hành vi instance đích còn phụ thuộc launch mode/các flag khác. |
| `Intent.FLAG_ACTIVITY_CLEAR_TASK` kết hợp `NEW_TASK` | Có thể dọn task đích trước khi đưa Activity mới vào. | Có thể phá lịch sử Back mong muốn; chỉ dùng khi có lý do rõ. |
| `singleTop` | Có thể tái sử dụng instance nếu Activity đó đã ở đỉnh task. | Không có nghĩa chỉ tồn tại duy nhất một instance trong mọi task. |
| `singleTask` và các chế độ đặc biệt khác | Áp dụng chính sách task/instance phức tạp hơn. | Tránh sử dụng để chữa lỗi back stack trong NavController. |

Những cờ này tác động **lịch sử Activity do Android quản lý**. Chúng không trực tiếp gọi `navController.popBackStack()` hay `popUpTo` để chỉnh lịch sử destination.

Ví dụ, nếu màn hình chi tiết Compose bị tạo trùng trong cùng `MainActivity`, sửa bằng cấu hình Navigation hoặc logic sự kiện UI; đừng tùy tiện thêm `FLAG_ACTIVITY_CLEAR_TOP` vào Intent, vì có thể ứng dụng không hề tạo Activity thứ hai.

### Đăng xuất và xóa lịch sử bảo mật

Khi đăng xuất, bạn có thể muốn xóa các destination yêu cầu xác thực khỏi **NavController stack**, đồng thời xóa token và state nhạy cảm ở những nơi sở hữu thích hợp. Nếu ứng dụng còn **nhiều Activity** mở nội dung riêng tư, việc dọn một NavController không tự kết thúc những Activity khác.

Chính sách đăng xuất phải xác định cả **session/authentication**, **navigation graph** và **task/activity state** khi cần. Không coi lệnh pop UI là biện pháp bảo mật dữ liệu duy nhất.

## 15. ViewModel sống theo owner: Activity khác destination

Một lỗi kiến trúc thường gặp là nghĩ rằng mọi ViewModel bị xóa khi màn Compose đổi, hoặc ngược lại nghĩ rằng ViewModel giữ mãi vì Activity vẫn đang sống.

Sự thật phụ thuộc **ViewModelStoreOwner**:

| Owner ViewModel | Khi nào thường tiếp tục tồn tại? | Khi nào có thể bị clear? |
|---|---|---|
| `MainActivity` | Qua nhiều destination trong cùng Activity và các thay đổi cấu hình phù hợp. | Khi Activity kết thúc hẳn/theo lifecycle owner; không sống qua process death. |
| `NavBackStackEntry` của `notes/42` | Trong vòng đời entry đang thuộc lịch sử điều hướng được quản lý. | Khi entry bị pop và không được Navigation giữ theo chính sách save/restore state. |
| Parent navigation graph | Chia sẻ giữa những destination con thuộc cùng graph-scope. | Khi graph entry tương ứng bị loại bỏ. |

Trong `composable("notes/{noteId}") { entry -> ... }`, ViewModel có thể được lấy theo owner của entry:

```kotlin
import androidx.lifecycle.viewmodel.compose.viewModel

composable("notes/{noteId}") { entry ->
    val detailsViewModel: NoteDetailsViewModel =
        viewModel(viewModelStoreOwner = entry)

    NoteDetailsScreen(
        viewModel = detailsViewModel,
        onBack = { navController.popBackStack() }
    )
}
```

Đoạn này giả định `NoteDetailsViewModel` có constructor/factory được cấu hình đúng. `entry` chính là `NavBackStackEntry`, nên ViewModel được scope theo destination đó. Một ViewModel được dùng chung cho editor và detail có thể cần **owner của parent graph**, không đơn giản gọi `viewModel()` ở mỗi màn rồi mong cùng instance.

Nếu ViewModel là owner cấp Activity, điều hướng từ ghi chú 42 sang 90 có thể giữ một ViewModel lâu hơn cả hai destination. Nếu scope theo mỗi entry, chúng có vòng đời riêng. Cả hai đều hợp lệ tùy trạng thái được dùng chung hay riêng.

## 16. SavedStateHandle, Room và process death: cái gì khôi phục cái gì?

Khi Android kết thúc tiến trình nền:

- **Instance Activity và ViewModel trong RAM mất.**
- Navigation có thể khôi phục **trạng thái back stack/route** từ saved state nếu hệ thống và cấu hình cho phép.
- `SavedStateHandle` có thể cung cấp lại những argument hoặc giá trị UI nhỏ được lưu hợp lệ cho entry/owner mới.
- Room lưu dữ liệu đã commit; repository đọc lại nội dung ghi chú từ Room.
- `StateFlow` cũ không tồn tại nữa. ViewModel mới tạo một StateFlow mới với initial state, rồi nhận emission từ repository.

```mermaid
flowchart TD
    A["Tiến trình cũ mất"] --> B["Android restore Activity/task khi có state"]
    B --> C["NavController restore route / entry"]
    C --> D["ViewModel mới + SavedStateHandle"]
    D --> E["Repository.observeNote(noteId)"]
    F["Room đã lưu"] --> E
    E --> G["UiState mới qua StateFlow"]
    G --> H["Compose hiển thị lại"]
```

**Không khôi phục toàn bộ nội dung Room bằng cách chép vào `SavedStateHandle`.** Lưu ID màn hình và các trạng thái UI nhỏ; sử dụng repository để lấy dữ liệu thực. Nếu ghi chú đã bị xóa trong lúc app không hoạt động, màn chi tiết phải hiển thị `NotFound` thay vì một bản chụp dữ liệu cũ.

Cũng không nên đảm bảo rằng back stack cũ **luôn** được phục hồi: force-stop, fresh launch, thao tác xóa task và các đường khởi động khác có hành vi khác nhau. Khi không có state cũ, ứng dụng phải có start destination rõ ràng.

### Đường dữ liệu minh họa cho một ghi chú

```kotlin
import kotlinx.coroutines.flow.Flow

data class Note(
    val id: Long,
    val title: String,
    val body: String,
    val pendingSync: Boolean
)

interface NotesRepository {
    fun observeNote(noteId: Long): Flow<Note?>
}
```

Khi destination `notes/42` xuất hiện, một ViewModel lấy ID 42 từ route argument/`SavedStateHandle` và quan sát `repository.observeNote(42)`. ViewModel chuyển kết quả thành `Loading`, `Ready`, `NotFound` hay `Error` rồi cho UI `collectAsStateWithLifecycle()`.

Cả việc đổi destination lẫn việc khôi phục tiến trình đều **không bắt buộc ghi lại note vào database**. Room chỉ thay đổi khi có thao tác dữ liệu thực sự, không phải khi NavController pop hoặc Compose recompose.

## 17. Room, WorkManager và trạng thái offline không thuộc back stack

Ứng dụng có thể có một ghi chú mới được lưu cục bộ khi mất mạng:

1. Repository ghi `Note(id=42, pendingSync=true)` vào Room.
2. WorkManager được lên lịch khi có yêu cầu đồng bộ nền phù hợp.
3. Người dùng chuyển từ màn chỉnh sửa sang danh sách; NavController đổi lịch sử destination.
4. Người dùng rời app; hệ thống có thể dừng hoặc kết thúc tiến trình.
5. WorkManager điều phối đồng bộ theo lịch/ràng buộc, ghi kết quả về Room.
6. Khi màn hình mở lại, repository phát dữ liệu mới; UI hiển thị `pendingSync=false` nếu đồng bộ thành công.

**Không có bước nào yêu cầu giữ một destination Compose đang mở để đồng bộ hoàn tất.**

Một `viewModelScope.launch { repository.sync() }` gắn với màn hình không phải bảo đảm tác vụ tồn tại qua process death. WorkManager phù hợp với đồng bộ trì hoãn, có ràng buộc và yêu cầu được quản lý bền vững. Đồng thời, bản ghi pending/outbox cần nằm trong Room để có thể đối soát khi việc enqueue và ghi cục bộ không hoàn tất cùng một transaction.

Điều hướng sang màn khác **không phải sự kiện xóa nội dung**: không đặt lại bản ghi từ Room chỉ vì UI đã bị pop. Nếu người dùng đang sửa bản nháp chưa lưu, đây là trường hợp khác, cần chính sách xác nhận bỏ bản nháp hoặc autosave trước khi rời destination.

## 18. Kiểm thử: phải xác minh cả hai tầng lịch sử

Để không chỉ kiểm tra “nút Back có vẻ hoạt động”, hãy phân biệt kết quả mong đợi ở **NavController stack** và **task/activity stack**.

| Kịch bản | Hành động | Kết quả cần kiểm chứng |
|---|---|---|
| Chuyển trong Compose | `notes → notes/42 → notes/42/edit` | Task vẫn chứa cùng MainActivity; NavController có history phù hợp. |
| Back từ editor | Nhấn system Back khi không có draft | NavController về `notes/42`; Activity không bị kết thúc. |
| Back từ detail | Nhấn Back ở `notes/42` | Về `notes`; dữ liệu Room không bị sửa. |
| Back ở root | Nhấn Back khi đang ở `notes` | Hành vi Activity/task đúng yêu cầu hệ thống, không mắc kẹt vì BackHandler. |
| Mở Activity mới | Từ editor mở `PhotoViewerActivity` | Activity stack có thêm Viewer; Navigation trong MainActivity chưa tự pop. |
| Back từ Viewer | Nhấn Back ở Viewer | Trở về MainActivity và destination trước khi mở Viewer theo trường hợp thông thường. |
| Dữ liệu chưa lưu | Thay đổi editor rồi nhấn Back | Cảnh báo hoặc autosave theo UX; không mất draft ngoài ý muốn. |
| Deep link | Mở `notes/42` từ browser | Hiển thị đúng ID; thử Back/Up và task hierarchy thực tế. |
| Bottom tabs | Vào detail, đổi tab, quay lại | History/state của tab được giữ/khôi phục theo thiết kế. |
| Nhấn nút rất nhanh | Mở cùng detail nhiều lần | Không chồng entry trùng trái yêu cầu. |
| Process death | Nền → tiến trình bị hệ thống kết thúc → restore | Activity/Nav state được dựng lại khi được hỗ trợ; nội dung lấy từ Room, không từ ViewModel cũ. |
| Offline/sync | Lưu note khi mất mạng rồi đổi destination | Note vẫn có trong Room; WorkManager đồng bộ độc lập khi có điều kiện. |
| Predictive Back | Dùng cử chỉ Back trên cấu hình hỗ trợ | Preview/animation và hành vi kết thúc phù hợp, không có callback chặn vô cớ. |

### Phân tầng phép kiểm thử

- **Unit test ViewModel/repository:** đảm bảo mở `noteId` sẽ dẫn tới đúng state dữ liệu, kể cả dữ liệu không có hoặc offline.
- **Compose navigation test:** dùng controller kiểm thử phù hợp (ví dụ `TestNavHostController` cùng `ComposeNavigator`) và xác minh current destination sau `navigate`/Back; có thể thay route thật bằng fake UI.
- **Instrumented test:** thử với Activity thật, Intent/`startActivity`, task stack, deep link, ứng dụng nền và các gesture Back.
- **Test trên thiết bị/emulator:** kiểm tra Android khác phiên bản, multi-window, notification/deep link, process death. Không đánh đồng xoay màn hình với process death.

### Một phép kiểm tra route đơn giản

```kotlin
// Ý tưởng kiểm thử bên trong Android/Compose navigation test:
navController.navigate("notes/42")

check(
    navController.currentBackStackEntry
        ?.destination?.route == "notes/{noteId}"
)

navController.popBackStack()

check(
    navController.currentBackStackEntry
        ?.destination?.route == "notes"
)
```

Đây là **đoạn minh họa**, không phải test độc lập có thể chạy ngay; cần khởi tạo `NavController` với graph/navigator/lifecycle ở môi trường kiểm thử trước khi thao tác. `destination.route` thường thể hiện **route pattern** `notes/{noteId}`, không nhất thiết là đường dẫn đã điền argument `notes/42`. Muốn xác minh ID thực tế, kiểm tra `arguments` của `NavBackStackEntry`.

## 19. Những lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân | Hướng khắc phục |
|---|---|---|
| Bấm Back từ detail mà app thoát | Detail không được mở bằng NavController/graph đúng hoặc BackHandler nuốt sự kiện. | Kiểm tra tuyến điều hướng và callback đang enabled. |
| Một lần Back đóng Activity thay vì pop Compose | Màn mới được tạo qua `startActivity` chứ không phải `navigate`, hoặc graph chưa được thiết lập đúng. | Xác định tầng mong muốn, dùng đúng API. |
| Nút Up thoát app thay vì về danh sách | Xử lý Up như một lệnh finish bất kể deep link. | Thiết kế Up theo hierarchy/Navigation và fallback phù hợp. |
| Back liên tục lặp cùng màn | Mỗi lần click tạo entry trùng hoặc navigation callback bị phát lại. | `launchSingleTop`/`popUpTo` có chủ đích, guard sự kiện. |
| Về lại tab thì mất vị trí | Tab không lưu/restore state, scope ViewModel bị thay. | Cấu trúc graph phù hợp, `saveState/restoreState` và state UI đúng owner. |
| Về detail mà ghi chú cũ hiện ra | ViewModel giữ snapshot cũ thay vì quan sát Room. | Route mang ID, repository/Room cung cấp dữ liệu hiện hành. |
| Pop detail làm mất dữ liệu người dùng | Dùng ViewModel của destination làm nơi lưu duy nhất dữ liệu đã commit. | Room làm nguồn sự thật bền vững. |
| Process death khiến Back history bị reset | Hiểu nhầm instance NavController/ViewModel được giữ vĩnh viễn. | Hỗ trợ saved state và có start destination hợp lý khi không restore. |
| Logout còn nhìn thấy nội dung cũ khi Back | Chỉ xóa một biến state, không dọn navigation/session/task khác. | Xác định và xóa đúng các entry, bảo vệ dữ liệu bằng auth. |
| Back trên màn edit làm mất bản nháp | Không có cơ chế xác nhận hoặc autosave. | Guard Back/Up, lưu draft nếu cần. |
| Predictive Back không hoạt động đúng | Callback Back tùy chỉnh không đúng vòng đời/gesture. | Dùng API AndroidX phù hợp, kiểm thử trên hệ điều hành hỗ trợ. |
| Dùng Intent flags để sửa lỗi NavController | Nhầm Activity stack với destination stack. | Sửa route/`popUpTo` trong NavController, không thêm flag bừa bãi. |

## 20. Bài tập thực hành

### Bài 1 — Vẽ hai stack

Ứng dụng dùng `MainActivity` và Navigation Compose:

1. Người dùng ở `notes`.
2. Mở `notes/42`.
3. Mở `notes/42/edit`.
4. Mở `PhotoViewerActivity` bằng Intent.

Hãy vẽ **Activity/task back stack** và **NavController back stack** ngay sau bước 4. Dự đoán kết quả hai lần Back liên tiếp và giải thích vì sao chúng thuộc hai tầng khác nhau.

### Bài 2 — Chọn API thích hợp

Với từng yêu cầu, chọn `startActivity`, `navigate`, `popBackStack` hoặc API khác và giải thích:

- Mở chi tiết ghi chú Compose từ danh sách Compose.
- Trở về chi tiết sau khi đóng editor Compose.
- Mở Activity chuyên hiển thị tài liệu.
- Chọn tab Cài đặt mà muốn quay về tab Ghi chú giữ lịch sử.
- Nhấn Back tại màn gốc sau khi không còn entry nội bộ.

### Bài 3 — Back hay Up từ deep link?

Người dùng mở ghi chú 42 từ một link trong trình duyệt. So sánh ý nghĩa **system Back** và **toolbar Up**. Vì sao không nên gọi `finish()` cho cả hai? Nêu các kịch bản cần kiểm thử với task stack khác nhau.

### Bài 4 — Nhấn trùng nhiều lần

Một nút mở `notes/42` bị nhấn ba lần rất nhanh. Khi quay lại, người dùng phải nhấn Back nhiều lần mới về danh sách. Giải thích nguyên nhân; đề xuất cách phối hợp `launchSingleTop`, `popUpTo` và phòng tránh sự kiện click trùng nếu thực sự cần.

### Bài 5 — Scope ViewModel

Trong `MainActivity` có `notes` và `notes/42`. Một ViewModel ghi chú được tạo theo `NavBackStackEntry` chi tiết; một ViewModel phiên đăng nhập được scope theo Activity. Khi pop `notes/42`, ViewModel nào có thể được clear? Vì sao dữ liệu ghi chú đã lưu phải lấy lại được?

### Bài 6 — Offline và process death

Người dùng tạo ghi chú số 90 khi offline, mở chi tiết, sau đó đưa ứng dụng về nền để hệ thống kết thúc tiến trình. Room có bản ghi `pendingSync=true`. Hãy mô tả các bước khởi tạo lại Activity/NavController/ViewModel, đường dữ liệu dẫn đến UI và trách nhiệm của WorkManager.

### Gợi ý tự đối chiếu

**Bài 1.** Task: `[MainActivity, PhotoViewerActivity]`, viewer ở đỉnh. NavController trong MainActivity: `[notes, notes/42, notes/42/edit]` (bỏ qua các entry graph nội bộ). Back lần một thường kết thúc Viewer và trở lại MainActivity ở editor; Back lần hai pop editor để về detail. Không có chuyện lần đầu Back phải pop `notes/42/edit`.

**Bài 2.** Chi tiết Compose: `navigate("notes/42")`; từ editor về detail: `popBackStack()`; viewer Activity: `startActivity(Intent(...))`; tab: graph với `navigate(tabRoute)`, `popUpTo(saveState=true)` và `restoreState=true` khi phù hợp; Back ở root giao cho cơ chế Activity/task thay vì tạo loop pop không kết thúc.

**Bài 3.** Back tôn trọng lịch sử người dùng và task, Up theo hierarchy của ứng dụng. Deep link có thể không tạo entry danh sách trước màn chi tiết; cần kiểm tra điều hướng từ browser, notification và launcher cũng như hành vi khi có/không có task cũ.

**Bài 4.** Có thể có nhiều entry `notes/42` được push. `launchSingleTop` xử lý trường hợp destination đã ở đỉnh; `popUpTo("notes")` có thể làm phẳng history đến danh sách khi danh sách hiện diện. Chặn click trùng khi cần, nhất là nếu handler còn gây side effect dữ liệu.

**Bài 5.** ViewModel của `NavBackStackEntry` có thể bị clear khi entry bị pop không được giữ qua policy save/restore. ViewModel Activity không bị clear chỉ vì một destination bị pop. Cả hai đều mất khi process chết; Room/repository phải giữ ghi chú đã lưu.

**Bài 6.** Nếu task state được restore, Android tạo Activity mới, Navigation khôi phục route theo saved state, ViewModel mới đọc ID và quan sát Room. Room phát bản ghi 90 với pending flag, Compose dựng chi tiết và nhãn chờ đồng bộ. WorkManager điều phối đồng bộ khi mạng hợp lệ; sau khi cập nhật Room, Flow giúp UI đổi trạng thái. Nếu không có saved state hợp lệ, app đi theo start destination thay vì giả định route được giữ.

## 21. Checklist trước khi hoàn tất

- [ ] Đã xác định màn đang mở là **Activity** mới hay **destination trong NavHost**.
- [ ] Mỗi điều hướng gọi đúng API: `navigate`/`popBackStack` cho Compose, `startActivity` cho Activity.
- [ ] Hiểu `NavBackStackEntry` không phải Activity và có owner/lifecycle riêng.
- [ ] System Back hoạt động đúng khi có/không có destination phía trước.
- [ ] Toolbar Up tuân theo hierarchy; đường mở bằng deep link có xử lý rõ ràng.
- [ ] `BackHandler` chỉ enabled khi cần can thiệp và không nuốt Back vĩnh viễn.
- [ ] Có quy tắc xử lý form chưa lưu cho cả Back và toolbar Up.
- [ ] Có chính sách `launchSingleTop` và `popUpTo` cho các thao tác có thể bị lặp.
- [ ] Bottom navigation được thử qua nhiều lịch sử con và trạng thái phục hồi.
- [ ] ViewModel được scope đúng Activity, destination hoặc parent graph.
- [ ] Room giữ dữ liệu đã commit; UI state lấy lại từ repository sau process death.
- [ ] WorkManager không phụ thuộc một destination phải luôn ở foreground.
- [ ] Đã thử launcher, deep link, notification, Back, predictive Back và đổi kích thước cửa sổ.
- [ ] Đã thử đa Activity/task nếu ứng dụng có chúng; không suy từ Compose test rằng task stack đã đúng.
- [ ] Không dùng Intent flags hay `finish()` để che giấu lỗi thiết kế graph điều hướng.

## 22. Tổng kết

**Back stack của Activity** là lịch sử các Activity trong **task do Android quản lý**. **Back stack của Navigation Compose** là lịch sử các **NavBackStackEntry/destination** trong một `NavController`, thường nằm bên trong **cùng một Activity**. Hai cơ chế tương tác khi người dùng nhấn Back, nhưng không đồng nhất về đơn vị lịch sử, vòng đời, owner của ViewModel hay API thao tác.

Trong ứng dụng Kotlin/Jetpack Compose, hãy dùng `NavController` cho lịch sử màn hình nội bộ, để hệ thống quản lý task/Activity theo ngữ cảnh, chọn scope ViewModel đúng owner, đọc dữ liệu bền vững từ Room và giao việc nền phù hợp cho WorkManager. Khi phân biệt rõ hai tầng, bạn có thể xử lý Back/Up, deep link, nhiều tab, khôi phục sau process death và kiểm thử trên thiết bị mà không làm mất dữ liệu hoặc tạo lịch sử điều hướng khó dự đoán.

