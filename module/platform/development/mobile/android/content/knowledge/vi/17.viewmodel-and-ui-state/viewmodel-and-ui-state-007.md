# Chọn phạm vi ViewModel theo màn hình hoặc luồng điều hướng

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **phạm vi (scope) của ViewModel** phụ thuộc vào `ViewModelStoreOwner`, không chỉ phụ thuộc tên class, route hay số lần gọi composable.
2. Phân biệt **ViewModel của một màn hình (destination-scoped)** với **ViewModel dùng chung trong một luồng điều hướng (navigation-graph-scoped)** và phạm vi Activity.
3. Sử dụng **Navigation Compose**, `NavBackStackEntry` và `viewModel(viewModelStoreOwner = ...)` để chọn đúng chủ sở hữu.
4. Thiết kế luồng tạo ghi chú gồm hai bước **Nhập nội dung → Xem lại** mà dữ liệu bản nháp được chia sẻ đúng chỗ và được giải phóng khi rời luồng.
5. Phân biệt việc ViewModel sống qua **thay đổi cấu hình** với khả năng phục hồi sau **process death**, và biết khi nào dùng `SavedStateHandle`, **Room**, **DataStore** hoặc **WorkManager**.
6. Kiểm thử các tình huống đi tới/lùi, mở nhiều ghi chú, thoát luồng, xoay thiết bị và khôi phục mà không giữ dữ liệu sai thời gian.

## 1. Bài toán: mỗi màn hình có dữ liệu riêng, nhưng một luồng cần chia sẻ

Giả sử bạn đang xây dựng ứng dụng sổ tay Android bằng **Kotlin, Jetpack Compose và ViewModel**, với ghi chú lưu ở **Room**, giao diện quan sát `Flow`, và **WorkManager** đồng bộ thay đổi khi có mạng.

Ứng dụng có ba phần:

- **Danh sách ghi chú:** tìm kiếm, lọc theo thẻ, hiển thị ghi chú mới nhất.
- **Chi tiết ghi chú:** hiển thị nội dung một ghi chú theo ID; người dùng có thể mở lần lượt nhiều ID khác nhau.
- **Luồng tạo ghi chú:** bước 1 nhập tiêu đề/nội dung; bước 2 xem lại trước khi lưu; có nút Quay lại để sửa.

Bạn cần trả lời: ViewModel của danh sách có nên dùng chung với chi tiết? Hai bước tạo ghi chú có nên dùng hai ViewModel độc lập? Khi người dùng thoát luồng tạo ghi chú, bản nháp tạm còn được giữ không?

Câu trả lời không nằm ở việc “ViewModel dùng để giữ state”. Điều quyết định là **state thuộc ai và cần tồn tại đến thời điểm nào**.

| Loại state | Chủ sở hữu phù hợp | Lý do |
| --- | --- | --- |
| Từ khóa tìm kiếm riêng của danh sách | ViewModel **màn hình danh sách** | Không cần duy trì cùng state khi người dùng mở một màn hình hoàn toàn khác. |
| ID và trạng thái hiển thị của một màn hình chi tiết | ViewModel **destination chi tiết** | Mỗi lần mở một ghi chú cần có ngữ cảnh riêng. |
| Tiêu đề/nội dung đang nhập trong **hai bước tạo ghi chú** | ViewModel **graph của luồng tạo ghi chú** | Hai destination trong cùng luồng cần cùng một bản nháp. |
| Ghi chú đã bấm **Lưu** | **Room** thông qua Repository | Cần còn sau khi ViewModel bị giải phóng hoặc ứng dụng mở lại. |
| Tùy chọn chế độ tối | **DataStore** | Áp dụng qua nhiều màn hình và nhiều phiên; không cần cột chặt vào một ViewModel. |
| Đồng bộ các thay đổi offline | Room lưu bản ghi chờ; **WorkManager** lên lịch công việc | Công việc cần tiếp tục sau khi màn hình đã đóng. |

**Nguyên tắc:** ViewModel giữ **trạng thái và logic của một chủ sở hữu giao diện**. Một đối tượng sống lâu hơn không tự động tốt hơn. Chọn scope quá rộng có thể tạo rò rỉ trạng thái giữa nhiều màn hình; quá hẹp thì các bước trong cùng một luồng không chia sẻ được dữ liệu.

## 2. ViewModel sống theo ViewModelStoreOwner

ViewModel được quản lý bởi một **`ViewModelStoreOwner`**. Trên Android, owner thường có thể là Activity, Fragment hoặc **`NavBackStackEntry`** khi sử dụng Navigation Compose.

Một cách diễn giải:

```text
ViewModelStoreOwner
    |
    +-- ViewModelStore
           |
           +-- ViewModel theo class + key (nếu cần)
```

Khi cùng owner và cùng định danh ViewModel được yêu cầu, hệ thống có thể trả về **cùng instance** đang được lưu trong ViewModelStore đó. Khi owner kết thúc vĩnh viễn và store bị dọn, ViewModel tương ứng được giải phóng và `onCleared()` được gọi trong vòng đời thông thường.

**Lưu ý:** cùng class `EditorViewModel` không đồng nghĩa cùng instance. Hai `NavBackStackEntry` khác nhau có store khác nhau, nên cùng class ViewModel vẫn có thể tạo **hai bản riêng**.

### Ví dụ về ba mức phạm vi

```mermaid
flowchart TB
    A["Activity"]
    A --> N["NavHost"]
    N --> L["Entry: notes<br/>NotesListViewModel"]
    N --> D["Entry: note/101<br/>NoteDetailViewModel 101"]
    N --> D2["Entry: note/102<br/>NoteDetailViewModel 102"]
    N --> G["Entry: editor_flow<br/>EditorFlowViewModel dùng chung"]
    G --> S1["Entry: editor_input"]
    G --> S2["Entry: editor_review"]
```

Sơ đồ minh họa các **scope**, không nói rằng tất cả màn hình bắt buộc phải hiển thị đồng thời. Các entry tồn tại theo tình trạng **navigation back stack**. Khi một entry bị pop khỏi stack vĩnh viễn, ViewModel riêng của entry đó không còn là nơi giữ state lâu dài.

### ViewModel không phải một singleton mặc định

Khai báo:

```kotlin
class NotesViewModel : ViewModel()
```

không làm instance tồn tại trong toàn ứng dụng. Nếu một màn hình muốn chia sẻ state với màn hình khác, phải **chọn cùng owner** hoặc trao đổi dữ liệu qua Repository/Room. Không dùng singleton toàn cục để “vá” phạm vi ViewModel.

## 3. Mặc định trong Navigation Compose: một ViewModel theo destination entry

Giả sử `NavHost` có hai destination: danh sách ghi chú và chi tiết ghi chú.

```kotlin
import androidx.compose.runtime.Composable
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

@Composable
fun NotesNavigation() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable("notes") { backStackEntry ->
            val listViewModel: NotesListViewModel = viewModel(
                viewModelStoreOwner = backStackEntry
            )

            NotesListRoute(
                viewModel = listViewModel,
                onOpenNote = { noteId ->
                    navController.navigate("note/" + noteId)
                }
            )
        }

        composable("note/{noteId}") { backStackEntry ->
            val detailViewModel: NoteDetailViewModel = viewModel(
                viewModelStoreOwner = backStackEntry
            )

            NoteDetailRoute(
                viewModel = detailViewModel,
                onBack = { navController.popBackStack() }
            )
        }
    }
}
```

Mã giả định dự án đã có các thành phần `NotesListViewModel`, `NoteDetailViewModel`, `NotesListRoute` và `NoteDetailRoute`. Để ví dụ tập trung vào scope, hãy xem chúng là các phần đã khai báo trong ứng dụng; nếu ViewModel có constructor cần Repository, phải cung cấp **factory/dependency injection** chứ không dùng cách khởi tạo mặc định không phù hợp.

**Điểm đáng chú ý:** `viewModel(viewModelStoreOwner = backStackEntry)` chỉ rõ **entry đang hiển thị** là owner.

Khi mở ghi chú ID 101 rồi điều hướng tới ID 102 bằng một lệnh tạo entry mới, có thể xuất hiện:

- Entry A: route `note/101` → ViewModel A.
- Entry B: route `note/102` → ViewModel B.

Nếu nhấn Quay lại từ B về A, instance của A có thể vẫn tồn tại vì entry A vẫn ở trên back stack. Nếu A bị pop vĩnh viễn, ViewModel A sẽ bị giải phóng theo owner.

**Quan trọng:** hai lần điều hướng đến **cùng một route string** cũng có thể tạo **hai `NavBackStackEntry` khác nhau**, tùy `NavOptions` như `launchSingleTop` và `popUpTo`. **Route là địa chỉ destination, không phải định danh duy nhất của instance ViewModel.**

## 4. Một màn hình riêng nên sở hữu những state nào?

Màn hình danh sách ghi chú có thể có:

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

class NotesListViewModel : ViewModel() {
    private val _query = MutableStateFlow("")
    val query = _query.asStateFlow()

    fun onQueryChange(value: String) {
        _query.value = value
    }
}
```

Đây là ví dụ tối giản về state **được sở hữu bởi màn hình danh sách**. Khi màn hình vẫn còn trong back stack, người dùng mở chi tiết rồi quay lại, trạng thái tìm kiếm có thể tiếp tục tồn tại trong ViewModel của danh sách. Khi entry danh sách bị pop vĩnh viễn, ViewModel đó không còn cần thiết.

Trong ứng dụng thực tế, ViewModel còn quan sát danh sách từ Room/Repository:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

interface NotesRepository {
    fun observeNotes(): Flow<List<NoteSummary>>
}

class StoredNotesViewModel(
    repository: NotesRepository
) : ViewModel() {
    val notes: StateFlow<List<NoteSummary>> =
        repository.observeNotes().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
```

`NoteSummary` là model hiển thị do ứng dụng định nghĩa. Ở đây **Room/Repository là nguồn dữ liệu bền vững**; ViewModel chỉ quan sát và biến đổi luồng dữ liệu cho UI.

### State nào không nên giữ riêng ở destination ViewModel?

Nếu bạn muốn ghi chú đã lưu luôn tồn tại cả sau khi ứng dụng khởi động lại, đừng chỉ giữ nó trong `MutableStateFlow` của ViewModel. Tương tự, các lựa chọn áp dụng toàn ứng dụng (như giao diện tối) phù hợp hơn trong **DataStore**, với ViewModel màn hình quan sát khi cần.

## 5. Khi nào cần chia sẻ ViewModel trong một luồng điều hướng?

Giả sử người dùng tạo ghi chú theo hai bước:

1. **editor_input:** nhập tiêu đề và nội dung.
2. **editor_review:** xem lại bản nháp, có thể quay lại sửa, hoặc xác nhận lưu.

Nếu mỗi destination tự gọi `viewModel()` với **owner riêng**, hai màn hình có thể nhận hai ViewModel khác nhau. Bước xem lại sẽ không tự có dữ liệu của bước nhập.

Thay vì đưa cả bản nháp dài qua navigation arguments, bạn có thể **gắn ViewModel với một navigation graph cha** chứa cả hai destination:

```mermaid
flowchart TB
    N["NavHost"]
    N --> H["notes"]
    N --> G["editor_flow (parent graph entry)<br/>EditorFlowViewModel"]
    G --> I["editor_input<br/>Đọc/ghi draft"]
    G --> R["editor_review<br/>Đọc lại draft"]
    R -->|"Quay lại"| I
    G -->|"Thoát hẳn luồng"| X["Graph entry bị pop<br/>ViewModel được dọn"]
```

Cả hai màn hình **dùng đúng một ViewModel của graph entry** khi graph còn trên back stack. Khi người dùng thoát hẳn luồng, ViewModel dùng chung có thể được giải phóng cùng graph entry.

### Mục tiêu của graph-scoped ViewModel

- Giữ trạng thái tạm **chỉ trong một luồng nhiều màn hình**.
- Tránh truyền object bản nháp lớn qua route.
- Tránh nâng state thành Activity-wide hoặc singleton không cần thiết.
- Định nghĩa điểm bắt đầu và kết thúc của một **phiên thao tác**.

Không phải mọi màn hình liên quan cùng tính năng đều nên dùng chung ViewModel. Ví dụ, **danh sách tất cả ghi chú** và **chi tiết của một ghi chú** thường chỉ cần chia sẻ Repository và ID, không phải cùng một ViewModel màn hình.

## 6. Triển khai state của luồng tạo ghi chú

Đầu tiên định nghĩa mô hình bản nháp và ViewModel dùng chung:

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

data class EditorDraft(
    val title: String = "",
    val body: String = ""
)

class EditorFlowViewModel : ViewModel() {
    private val _draft = MutableStateFlow(EditorDraft())
    val draft: StateFlow<EditorDraft> = _draft.asStateFlow()

    fun changeTitle(value: String) {
        _draft.update { it.copy(title = value) }
    }

    fun changeBody(value: String) {
        _draft.update { it.copy(body = value) }
    }
}
```

Ví dụ này giữ **bản nháp tạm trong RAM**. Không có thao tác Room ở đây; muốn cam kết bản nháp còn sau khi ứng dụng bị kết thúc, phải bổ sung cơ chế **lưu bản nháp bền vững**.

### Hai composable của luồng

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun EditorInputStep(
    viewModel: EditorFlowViewModel,
    onNext: () -> Unit,
    onCancel: () -> Unit
) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        OutlinedTextField(
            value = draft.title,
            onValueChange = viewModel::changeTitle,
            label = { Text("Tiêu đề") }
        )
        OutlinedTextField(
            value = draft.body,
            onValueChange = viewModel::changeBody,
            label = { Text("Nội dung") },
            minLines = 3
        )
        Button(
            enabled = draft.title.isNotBlank(),
            onClick = onNext
        ) {
            Text("Xem lại")
        }
        TextButton(onClick = onCancel) {
            Text("Hủy bản nháp")
        }
    }
}

@Composable
fun EditorReviewStep(
    viewModel: EditorFlowViewModel,
    onBackToEdit: () -> Unit,
    onCancel: () -> Unit
) {
    val draft by viewModel.draft.collectAsStateWithLifecycle()

    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Xem lại ghi chú")
        Text(draft.title)
        Text(draft.body)

        Button(onClick = onBackToEdit) {
            Text("Quay lại sửa")
        }
        TextButton(onClick = onCancel) {
            Text("Hủy và về danh sách")
        }
    }
}
```

**Chú ý:** hai composable chỉ hiển thị và sửa bản nháp; nút **Hủy** chủ động rời luồng. Chúng **chưa có nút “Đã lưu”**, vì code chưa gọi Room. Khi phát triển chức năng hoàn chỉnh, hãy thêm bước xác nhận lưu qua Repository, chờ kết quả và mới thông báo thành công.

Sử dụng `collectAsStateWithLifecycle()` giúp mỗi destination quan sát trạng thái theo vòng đời giao diện; việc ViewModel dùng chung không có nghĩa collector của mọi màn hình sẽ phải hoạt động liên tục khi đang ở nền.

## 7. Navigation Compose: lấy ViewModel theo parent graph entry

Đây là phần quyết định **scope thật sự** của ViewModel:

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navigation

@Composable
fun NotebookNavHost(
    navController: NavHostController = rememberNavController()
) {
    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable("notes") {
            NotesHome(
                onStartEditor = {
                    navController.navigate("editor_flow")
                }
            )
        }

        navigation(
            route = "editor_flow",
            startDestination = "editor_input"
        ) {
            composable("editor_input") { childEntry ->
                val parentEntry = remember(childEntry) {
                    navController.getBackStackEntry("editor_flow")
                }

                val editorViewModel: EditorFlowViewModel = viewModel(
                    viewModelStoreOwner = parentEntry
                )

                EditorInputStep(
                    viewModel = editorViewModel,
                    onNext = {
                        navController.navigate("editor_review")
                    },
                    onCancel = {
                        navController.popBackStack(
                            route = "notes",
                            inclusive = false
                        )
                    }
                )
            }

            composable("editor_review") { childEntry ->
                val parentEntry = remember(childEntry) {
                    navController.getBackStackEntry("editor_flow")
                }

                val editorViewModel: EditorFlowViewModel = viewModel(
                    viewModelStoreOwner = parentEntry
                )

                EditorReviewStep(
                    viewModel = editorViewModel,
                    onBackToEdit = {
                        navController.popBackStack()
                    },
                    onCancel = {
                        navController.popBackStack(
                            route = "notes",
                            inclusive = false
                        )
                    }
                )
            }
        }
    }
}
```

Ở đây, `NotesHome` là composable danh sách có callback `onStartEditor` do ứng dụng định nghĩa. Đoạn mã dùng **route string** cho rõ ràng; dự án Navigation Compose hiện đại cũng có thể chọn cơ chế **typed destinations/routes**. Cùng một nguyên tắc scope vẫn áp dụng.

### Phân tích chính xác từng bước

1. Khi điều hướng tới `"editor_flow"`, Navigation đưa **graph cha** vào back stack cùng các destination cần thiết của luồng.
2. Ở destination `editor_input`, `childEntry` là entry của chính màn hình nhập.
3. `navController.getBackStackEntry("editor_flow")` lấy **entry của graph cha** đang nằm trên back stack.
4. `viewModel(viewModelStoreOwner = parentEntry)` yêu cầu ViewModel từ **store của graph cha**, không phải store của `childEntry`.
5. Khi chuyển sang `editor_review`, màn hình xem lại cũng dùng **parentEntry**. Vì cùng owner và cùng class, nó nhận **cùng EditorFlowViewModel**.
6. Khi bấm Quay lại sửa, `editor_review` bị pop, nhưng **graph cha vẫn trên stack**, nên bản nháp trong ViewModel vẫn còn.
7. Khi hủy và pop về `notes`, các entry của luồng cùng graph cha được loại bỏ. ViewModel của graph sẽ được dọn theo vòng đời owner.

**Điều kiện tiền đề:** `getBackStackEntry("editor_flow")` chỉ hợp lệ khi graph đó **đang tồn tại trong back stack**. Đừng lấy owner này từ một màn hình không thuộc luồng sau khi graph đã bị pop; khi không tìm thấy entry, Navigation sẽ báo lỗi.

### Vì sao dùng remember(childEntry)?

`remember(childEntry) { navController.getBackStackEntry("editor_flow") }` giữ tham chiếu parentEntry ứng với entry con đang hiển thị, tránh việc hỏi lại navigation controller không cần thiết trong mọi lần recomposition. Khi entry con thay đổi, tính toán được thực hiện lại trong ngữ cảnh mới.

**Không dùng `remember { EditorFlowViewModel() }`** để thay ViewModel framework: cách tự tạo object này không gắn đúng ViewModelStore, `SavedStateHandle` hoặc cơ chế cleanup. Cũng không gọi `viewModel()` không chỉ rõ owner khi bạn **cần owner là graph cha** mà không chắc `LocalViewModelStoreOwner` hiện đang trỏ vào đâu.

## 8. So sánh destination-scoped và graph-scoped

| Tiêu chí | Destination-scoped | Navigation-graph-scoped |
| --- | --- | --- |
| **Owner** | Entry của một màn hình/destination | Entry của graph cha |
| **Phù hợp** | Danh sách, chi tiết, tìm kiếm riêng màn hình | Luồng tạo ghi chú nhiều bước, xác nhận thao tác, onboarding |
| **Chia sẻ giữa các destination** | Không tự động; mỗi entry có store riêng | Có, nếu các destination cùng lấy ViewModel từ parent graph entry |
| **Tồn tại khi đổi bước** | ViewModel của bước trước có thể còn nếu entry đó vẫn trong back stack; bước sau không tự nhận cùng instance | ViewModel chung tồn tại khi graph cha còn trên back stack |
| **Giải phóng** | Khi entry riêng bị pop vĩnh viễn | Khi graph cha bị pop vĩnh viễn |
| **Rủi ro chọn sai scope** | Dữ liệu đa bước bị tách, phải truyền object qua route | State của nhiều màn hình không liên quan bị trộn nếu graph quá rộng |
| **Process death** | Instance cũ mất | Instance cũ mất |
| **Dữ liệu lâu dài** | Vẫn cần Room/DataStore | Vẫn cần Room/DataStore |

**Đừng chọn graph-scoped chỉ vì hai màn hình cùng truy cập ghi chú.** Nếu cả danh sách và chi tiết đều đọc Room qua Repository, việc chia sẻ ViewModel không mang lại lợi ích bắt buộc. Điều cần chia sẻ là **nguồn dữ liệu**, không phải luôn là **đối tượng điều phối UI**.

## 9. Activity-scoped ViewModel: dùng khi thật sự cần trạng thái cấp Activity

Đôi khi một trạng thái UI cần được nhiều graph/màn hình dùng chung trong cùng Activity, chẳng hạn một luồng chọn tài khoản đang hoạt động hoặc cơ chế điều phối UI cụ thể.

Một ViewModel có thể được gắn với Activity thay vì một destination. Ví dụ trong Activity:

```kotlin
import androidx.activity.ComponentActivity
import androidx.activity.viewModels

class MainActivity : ComponentActivity() {
    private val activityViewModel: ActivityUiViewModel by viewModels()
}
```

`ActivityUiViewModel` là lớp ViewModel do ứng dụng định nghĩa. Nếu có dependency trong constructor, cần factory hoặc DI tương ứng.

Phạm vi Activity có lợi khi **nhiều màn hình trong cùng Activity** thực sự phải cùng sở hữu một state. Nhưng nó cũng có nhược điểm:

- State có thể tiếp tục tồn tại sau khi người dùng đã rời một luồng con.
- Các màn hình khác có thể vô tình tác động vào state không thuộc trách nhiệm của mình.
- Khi ứng dụng mở nhiều cửa sổ/Activity, không nên mặc định mọi Activity dùng cùng instance.
- Càng nhiều dữ liệu đưa vào một ViewModel chung, càng khó kiểm thử và xác định thời điểm dọn dẹp.

**Phạm vi rộng nhất không phải mặc định tốt nhất.** Với các tùy chọn bền vững toàn ứng dụng như theme, DataStore/Repository là nguồn sự thật hợp lý hơn; những màn hình cần thông tin có thể quan sát riêng.

## 10. Chọn scope bằng ba câu hỏi

Khi gặp một state mới, tự hỏi:

**1. Ai là người sở hữu?** Chỉ một màn hình, một phiên chi tiết ghi chú, toàn bộ luồng nhiều bước hay toàn Activity?

**2. Khi nào được phép quên?** Khi đóng màn hình, khi hoàn thành luồng, khi Activity bị kết thúc hay chỉ sau khi người dùng xóa dữ liệu?

**3. Có cần tồn tại sau khi tiến trình mất không?** Nếu có, ViewModel một mình không đáp ứng; phải có saved state hoặc storage bền vững tùy yêu cầu.

Sơ đồ ra quyết định:

```mermaid
flowchart TB
    A["State mới"] --> B{"Cần dùng chung giữa nhiều destination<br/>trong cùng một luồng?"}
    B -->|"Không"| C["Destination ViewModel"]
    B -->|"Có"| D{"Các destination nằm trong<br/>một graph có điểm kết thúc rõ?"}
    D -->|"Có"| E["Graph-scoped ViewModel"]
    D -->|"Không"| F["Xem lại kiến trúc, owner và Repository"]
    C --> G{"Phải sống qua phiên ứng dụng?"}
    E --> G
    F --> G
    G -->|"Có"| H["Room / DataStore / tệp hoặc hệ thống từ xa"]
    G -->|"Không"| I["State ở đúng UI scope"]
```

Đối với dữ liệu nghiệp vụ, **Repository/Room thường là tầng chia sẻ xuyên màn hình an toàn hơn ViewModel Activity-scoped**. Phạm vi ViewModel chỉ xác định vòng đời logic trình bày; không thay thế cấu trúc lưu trữ.

## 11. Lifecycle: xoay màn hình, pop back stack và process death

Những sự kiện dễ nhầm:

| Sự kiện | Destination ViewModel | Graph ViewModel | Dữ liệu Room |
| --- | --- | --- | --- |
| **Recomposition** của composable | Vẫn là instance theo cùng owner | Vẫn là instance theo cùng owner | Không bị ảnh hưởng |
| **Activity bị tái tạo do cấu hình** nhưng navigation state/owner được giữ | Thường được giữ theo owner | Thường được giữ theo owner | Vẫn còn dữ liệu đã ghi |
| **Đi tới destination khác**, entry cũ vẫn trên back stack | Entry cũ còn ViewModel | Graph chung vẫn còn nếu chưa pop | Vẫn còn |
| **Pop destination** vĩnh viễn | ViewModel gắn entry bị dọn | Chỉ bị dọn nếu owner graph cũng bị pop | Vẫn còn |
| **Pop toàn bộ editor_flow** | ViewModel các entry thuộc luồng bị dọn | ViewModel graph bị dọn | Ghi chú/bản nháp đã lưu vẫn còn |
| **Hệ thống kết thúc tiến trình** | Object cũ mất | Object cũ mất | Dữ liệu đã ghi vẫn còn |
| **Mở phiên ứng dụng mới** | Không trông chờ instance cũ | Không trông chờ instance cũ | Đọc lại dữ liệu đã ghi |

**Quy tắc quan trọng:** ViewModel sống qua **tái tạo cấu hình theo scope được quản lý**, không bảo đảm sống qua **process death**. Sau khi tiến trình bị hệ thống kết thúc và task được khôi phục, ViewModel mới có thể được tạo với `SavedStateHandle` nếu saved state tồn tại. Đó không phải việc instance ViewModel cũ còn sống.

Việc **force-stop** ứng dụng hoặc người dùng chủ động loại bỏ task không tương đương trong mọi trường hợp với việc hệ thống giải phóng tiến trình nền. Hãy phân biệt các tình huống khi kiểm thử.

### Nếu pop một bước thì sao?

Khi ở `editor_review` và bấm Quay lại, entry của bước xem lại bị pop. Nhưng `editor_input` và graph `editor_flow` vẫn còn trên back stack, nên **graph-scoped ViewModel vẫn giữ bản nháp**.

Nếu người dùng hủy toàn bộ luồng bằng cách pop về `notes`, graph có thể được dọn. Đó thường là hành vi mong muốn cho bản nháp tạm **không có yêu cầu lưu**.

### Nếu mở lại luồng lần thứ hai?

Khi graph `editor_flow` cũ đã bị pop, lần điều hướng mới tạo một **phiên graph khác** và ViewModel mới. Không được mặc định nội dung bản nháp cũ vẫn còn; nếu sản phẩm yêu cầu “tiếp tục bản nháp lần trước”, phải đọc lại bản nháp đã lưu ở Room.

## 12. SavedStateHandle và navigation arguments: giữ khóa, không nhồi dữ liệu lớn

`SavedStateHandle` có thể cung cấp các giá trị nhỏ cho ViewModel mới trong những tình huống khôi phục task có saved state. Đối với destination chi tiết, route có thể chứa ID:

```text
note/{noteId}
        |
        +-- note/101
        +-- note/102
```

Nếu `noteId` được khai báo là tham số route kiểu chuỗi, `SavedStateHandle` của **destination-scoped ViewModel** có thể nhận giá trị tương ứng. Ví dụ:

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel

class NoteDetailArgsViewModel(
    handle: SavedStateHandle
) : ViewModel() {
    val noteId: Long = requireNotNull(
        handle.get<String>("noteId")?.toLongOrNull()
    ) {
        "Thiếu hoặc sai noteId trong route."
    }
}
```

Từ `noteId` bạn có thể dùng Repository đọc nội dung mới nhất từ Room. **ID nhỏ** là dữ liệu hợp lý cho navigation argument/saved state. Nội dung ghi chú dài, ảnh, các đối tượng Repository và coroutine Job thì không.

**Phân biệt parent/child handle:** graph-scoped ViewModel lấy `SavedStateHandle` của **graph owner**. Đừng mặc định tham số chỉ được khai báo trong route của một **child destination** sẽ tự có trong handle của ViewModel graph cha. Nếu cả luồng cần biết ID, hãy đặt tham số ở **graph route**, hoặc truyền ID vào state của ViewModel theo một cách rõ ràng và kiểm soát vòng đời.

### Những gì SavedStateHandle không bảo đảm

- Không bảo đảm phục hồi sau mọi cách người dùng đóng ứng dụng.
- Không phải database, không thích hợp cho bản nháp lớn hoặc ảnh.
- Không thay thế Room khi người dùng yêu cầu nội dung phải tồn tại qua nhiều phiên.
- Không biến graph-scoped ViewModel thành singleton sống mãi.

Nếu một bản nháp cần giữ qua việc người dùng tắt máy hoặc khởi động lại ứng dụng, hãy **ghi bản nháp vào Room/tệp** vào thời điểm phù hợp, không chỉ dựa vào SavedStateHandle.

## 13. Mẫu lưu bản nháp bền vững khi có nhiều bước

Nếu nghiệp vụ yêu cầu **bản nháp không mất dù người dùng rời luồng hoặc tiến trình chết**, graph-scoped ViewModel chỉ nên là **bộ điều phối UI**. Dữ liệu bản nháp cần được ghi qua Repository vào Room:

```text
editor_input                editor_review
     |                            |
     +------------+---------------+
                  |
                  v
       EditorFlowViewModel (scope = editor_flow)
                  |
                  v
             Repository
                  |
                  v
        Room: draftId + title + body
```

Ví dụ thiết kế dữ liệu:

```kotlin
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "note_drafts")
data class NoteDraftEntity(
    @PrimaryKey val draftId: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)
```

Một cách triển khai:

1. Khi bắt đầu luồng, tạo hoặc khôi phục `draftId` ổn định.
2. Graph ViewModel giữ `draftId` trong state nhỏ hoặc `SavedStateHandle` theo yêu cầu.
3. Repository đọc bản nháp Room theo ID và cung cấp `Flow` cập nhật.
4. Khi người dùng sửa nội dung, ghi nháp theo chính sách UX (lưu chủ động, debounce có xử lý lỗi, hoặc lưu mỗi thay đổi khi phù hợp).
5. Khi xác nhận hoàn tất, ghi thành bản ghi ghi chú chính thức theo transaction/luồng nghiệp vụ phù hợp, rồi dọn bản nháp khi đã xác nhận thành công.
6. Khi người dùng hủy, ứng dụng quyết định **giữ hay xóa bản nháp** theo yêu cầu sản phẩm. Không để việc pop graph tự xóa dữ liệu bền vững ngoài ý muốn.

**Cảnh báo:** debounce không có nghĩa dữ liệu đã lưu ngay. Nếu tiến trình kết thúc trước lần ghi tiếp theo, những ký tự mới nhất có thể chưa có trong Room. Mức bảo đảm giữ bản nháp phụ thuộc thời điểm commit và chính sách xử lý lỗi.

## 14. WorkManager: công việc nền không phụ thuộc ViewModel còn sống

Ứng dụng cho phép chỉnh sửa ngoại tuyến rồi đồng bộ khi có mạng. Nếu chỉ tạo coroutine đồng bộ trong `viewModelScope`, khi người dùng thoát màn hình hoặc graph bị dọn, công việc có thể bị hủy.

Với công việc cần tiếp tục bất chấp UI không còn, **WorkManager** là công cụ phù hợp để điều phối theo điều kiện. Dữ liệu nghiệp vụ cần đồng bộ nên được ghi vào **Room** trước:

```text
UI → ViewModel → Repository → Room
                           |
                           +-- pendingSync = true
                           |
                           +-- WorkManager lên lịch khi có mạng
                                           |
                                           v
                                   Worker đọc Room
                                           |
                                           v
                                    API từ xa
```

**Không gắn tiến độ đồng bộ bền vững vào graph-scoped ViewModel của luồng editor.** Khi graph bị pop, ViewModel sẽ bị dọn, nhưng bản ghi `pendingSync` vẫn cần được đồng bộ. Màn hình danh sách có thể quan sát trạng thái đồng bộ từ Repository/Room khi người dùng quay lại.

WorkManager lưu yêu cầu thực hiện công việc và áp dụng ràng buộc, nhưng không thay thế cơ sở dữ liệu ghi chú. Khi worker báo đã hoàn thành, Repository phải cập nhật nguồn dữ liệu theo kết quả xác nhận từ API và chính sách retry/idempotency.

## 15. Lỗi scope thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Sang bước xem lại thì bản nháp trở về rỗng | Hai màn hình dùng ViewModel của **hai child entries** khác nhau | Lấy cùng ViewModel qua **parent graph entry**. |
| Mở ghi chú 102 nhưng UI hiển thị state 101 | Chia sẻ ViewModel chi tiết quá rộng, không đổi ID/state đúng | Dùng destination-scoped VM theo entry và ID riêng; đọc dữ liệu từ Room. |
| Thoát luồng rồi mở lại vẫn thấy bản nháp không mong muốn | ViewModel được gắn Activity hoặc graph quá rộng | Thu hẹp scope; xác định rõ chính sách giữ nháp. |
| Xoay màn hình khiến tạo lại request không cần thiết | ViewModel bị tạo thủ công trong composable hoặc owner sai | Dùng `viewModel()` với owner phù hợp. |
| `getBackStackEntry()` ném lỗi | Graph đã bị pop hoặc route không có trên stack | Chỉ lấy parentEntry trong child còn thuộc graph; kiểm tra điều hướng. |
| Nhấn Quay lại làm mất bản nháp cần lưu lâu dài | State chỉ nằm trong RAM của ViewModel | Lưu nháp vào Room trước khi rời theo quy tắc sản phẩm. |
| Dùng `SavedStateHandle` cho danh sách ghi chú lớn | State quá lớn, trùng nguồn dữ liệu | Lưu ID/thuộc tính nhỏ; đọc Room. |
| Worker đồng bộ dừng khi thoát màn hình | Chạy đồng bộ chỉ trong `viewModelScope` | Dùng WorkManager cho công việc bền vững, Room giữ dữ liệu pending. |
| ViewModel chứa `NavController` hoặc Activity reference | Gắn logic với đối tượng UI có vòng đời khác, khó test | Hoist điều hướng thành callback/UI event; ViewModel không nắm controller. |
| Hai đường điều hướng cùng route cho ra VM khác nhau | Có nhiều instance `NavBackStackEntry` | Kiểm tra `launchSingleTop`/`popUpTo`, chọn owner theo mục đích. |
| Một ViewModel chung trở nên quá lớn | Đặt state không liên quan vào Activity-scoped ViewModel | Tách theo tính năng/screen; chia sẻ Repository thay vì UI state. |
| UI vẫn thu Flow dù không hoạt động | Thu collector không theo vòng đời | Dùng `collectAsStateWithLifecycle()` ở Compose khi phù hợp. |

### Chọn đúng owner, đừng truyền ViewModel khắp ứng dụng

Truyền ViewModel từ Activity xuống hàng chục composable có thể tiện lúc đầu, nhưng khiến các màn hình dùng chung trạng thái mà không xác định vòng đời rõ. Trong đa số trường hợp, nên:

- Chọn owner ở **route-level composable**.
- Truyền xuống composable con **state và callback**, thay vì luôn truyền toàn bộ ViewModel.
- Chỉ chia sẻ ViewModel giữa **các destination thực sự thuộc một luồng**.
- Chia sẻ dữ liệu bền vững qua **Repository/Room**, không bằng cách lưu những danh sách tương tự ở nhiều ViewModel.

## 16. Kiểm thử lựa chọn phạm vi

Cần kiểm tra không chỉ “có dữ liệu hiển thị” mà còn **đúng instance và đúng thời điểm dọn**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Danh sách nhập từ khóa “Room”, mở chi tiết rồi quay lại | Từ khóa còn nếu destination danh sách vẫn ở back stack. |
| Mở `note/101` rồi tạo entry mới `note/102` | Hai entry chi tiết có state riêng; không trộn dữ liệu. |
| Nhập tiêu đề trong `editor_input` rồi sang `editor_review` | Bước xem lại đọc đúng tiêu đề từ **graph-scoped VM**. |
| Từ `editor_review` quay lại `editor_input` | Nội dung người dùng nhập vẫn còn vì graph còn trên stack. |
| Hủy và pop toàn bộ `editor_flow`, sau đó bắt đầu luồng mới | Có phiên ViewModel mới; bản nháp RAM cũ không mặc nhiên còn. |
| Xoay màn hình khi đang ở editor_review | State được giữ theo owner nếu vòng đời cấu hình/navigation vẫn giữ. |
| Hệ thống kết thúc tiến trình rồi tái tạo task | ViewModel mới; state nhỏ có thể phục hồi qua SavedStateHandle khi có saved state; dữ liệu bền vững đọc lại Room. |
| Room đã ghi nháp, người dùng mở lại ứng dụng | Có thể khôi phục nháp từ Room theo `draftId`, không phụ thuộc VM cũ. |
| Sau lưu ghi chú, WorkManager đang chờ mạng và người dùng thoát editor | Việc đồng bộ vẫn được điều phối; không phụ thuộc editor graph tồn tại. |

### Kiểm thử ViewModel bằng fake Repository

Với ViewModel có logic nghiệp vụ, dùng unit test:

- Fake Repository trả `Flow` ghi chú theo ID.
- Kiểm tra ViewModel chi tiết lấy đúng ID và không phát dữ liệu của bản ghi khác.
- Với ViewModel của luồng, xác minh `changeTitle()` rồi `changeBody()` tạo đúng state khi hai composable cùng sử dụng một instance.

Ví dụ một unit test ngắn về bản nháp:

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class EditorFlowViewModelTest {
    @Test
    fun changesAreAvailableFromTheSharedViewModel() {
        val vm = EditorFlowViewModel()

        vm.changeTitle("Ôn Kotlin")
        vm.changeBody("Compose và Room")

        assertEquals("Ôn Kotlin", vm.draft.value.title)
        assertEquals("Compose và Room", vm.draft.value.body)
    }
}
```

Test này xác minh logic **trên một instance**; chưa chứng minh hai màn hình thật nhận cùng owner. Phần **navigation integration/UI test** phải chạy qua `NavHost` và kiểm tra chuyển bước, trở về, mở phiên luồng mới.

### Kiểm thử navigation bằng thao tác người dùng

1. Mở màn hình danh sách.
2. Vào luồng tạo ghi chú, nhập title và body.
3. Sang bước xem lại: nội dung phải khớp.
4. Quay lại sửa, thay title, sang xem lại: title mới xuất hiện.
5. Hủy luồng, vào lại: state phải theo chính sách (mới hoàn toàn nếu chỉ là nháp RAM; khôi phục nếu có Room draft).
6. Mở hai ghi chú khác ID, trở lại từng entry: không trộn dữ liệu.
7. Xoay thiết bị khi ở giữa luồng và kiểm tra state.

Không dùng log “ViewModel created” làm bằng chứng duy nhất; quan sát **hành vi người dùng** và vòng đời khi pop. Nếu cần điều tra kỹ, có thể thêm log test tạm thời theo owner/entry, nhưng đừng phụ thuộc log đó trong ứng dụng phát hành.

## 17. Bài thực hành: chọn owner cho từng màn hình

Giả sử ứng dụng có cấu trúc điều hướng:

```text
notes
  |
  +-- note/{noteId}
  |
  +-- editor_flow
         |
         +-- editor_input
         |
         +-- editor_review
```

Dữ kiện:

- Người dùng lọc danh sách theo từ khóa **“Compose”**.
- Người dùng mở ghi chú **101**, sau đó tạo một destination entry mới cho ghi chú **102**.
- Trong luồng editor, người dùng gõ tiêu đề **“Sổ tay offline”**, nội dung **“Room + WorkManager”**, sang màn hình xem lại rồi quay lại sửa.
- Người dùng có thể **hủy** luồng và bắt đầu luồng khác.
- Sản phẩm **không yêu cầu** giữ bản nháp tạm sau khi hủy, nhưng một ghi chú đã bấm Lưu phải tồn tại qua việc đóng/mở ứng dụng.
- Nếu đang offline, ghi chú đã lưu phải được đồng bộ sau khi có mạng.

### Đề bài

**A.** Chọn scope cho từ khóa tìm kiếm của danh sách; giải thích khi nào nó được phép bị xóa.

**B.** Hai màn hình chi tiết 101 và 102 nên dùng một ViewModel chi tiết duy nhất hay hai instance theo `NavBackStackEntry`? Nếu cả hai cần dữ liệu Room, chúng có cần chia sẻ ViewModel không?

**C.** Hai bước editor phải dùng owner nào? Viết đoạn lấy owner đúng trong `editor_review`.

**D.** Khi hủy `editor_flow` và pop về `notes`, state bản nháp tạm phải ra sao? Nếu sản phẩm đổi yêu cầu thành “khôi phục nháp sau restart”, cần bổ sung gì?

**E.** Người dùng bấm Lưu và dữ liệu được ghi xuống Room, nhưng chưa đồng bộ vì mất mạng. ViewModel của editor bị dọn sau đó; ghi chú có còn không? Job đồng bộ nên chạy ở đâu?

**F.** Điều gì sai khi một child destination gọi `viewModel()` mặc định rồi trông chờ nhận cùng instance của destination khác?

### Đáp án tự đối chiếu

| Câu | Lựa chọn và giải thích |
| --- | --- |
| **A** | Destination-scoped `NotesListViewModel`. Từ khóa tồn tại khi entry danh sách còn trên back stack, có thể quên khi entry bị pop; nếu yêu cầu qua process death thì cân nhắc SavedStateHandle cho chuỗi nhỏ. |
| **B** | Hai instance theo hai entry chi tiết. Mỗi entry sở hữu ID/state của ghi chú riêng; cùng đọc Repository/Room nhưng không cần chia sẻ ViewModel. |
| **C** | Owner là `navController.getBackStackEntry("editor_flow")` — entry của graph cha. |
| **D** | Nếu chỉ có nháp RAM và đã pop toàn graph, phiên VM bị dọn. Nếu yêu cầu qua restart, lưu draft trong Room và khôi phục bằng ID. |
| **E** | Ghi chú đã commit vào Room vẫn còn. Room giữ trạng thái `pendingSync` và WorkManager đảm nhiệm điều phối công việc nền; không dựa vào `viewModelScope` của editor. |
| **F** | `viewModel()` mặc định theo owner gần nhất trong môi trường. Hai child entries khác nhau có thể cung cấp hai store khác nhau nên không nhận cùng instance. |

Câu C có thể viết:

```kotlin
composable("editor_review") { childEntry ->
    val parentEntry = remember(childEntry) {
        navController.getBackStackEntry("editor_flow")
    }

    val editorViewModel: EditorFlowViewModel = viewModel(
        viewModelStoreOwner = parentEntry
    )

    EditorReviewStep(
        viewModel = editorViewModel,
        onBackToEdit = { navController.popBackStack() },
        onCancel = {
            navController.popBackStack("notes", inclusive = false)
        }
    )
}
```

### Bài tập mở rộng

Thêm một bước `editor_tags` giữa nhập nội dung và xem lại. Kiểm tra rằng ba destination đều dùng cùng **graph-scoped EditorFlowViewModel** và danh sách thẻ được giữ qua thao tác Đi tới/Quay lại. Sau đó thử tách `editor_tags` thành một luồng khác ngoài graph: quyết định xem state nên truyền qua **ID/Repository** hay có cần mở rộng graph một cách có chủ đích. Không mở rộng scope thành Activity chỉ để tránh thiết kế luồng rõ ràng.

## 18. Ghi nhớ

- **ViewModel gắn với ViewModelStoreOwner**, không tự gắn với một route string hoặc một class theo nghĩa singleton.
- Trong Navigation Compose, **destination `NavBackStackEntry`** là owner phù hợp cho state riêng của màn hình. Hai entry chi tiết cùng route pattern vẫn có thể có hai ViewModel riêng.
- **Navigation graph parent entry** là owner phù hợp khi nhiều bước trong một luồng phải chia sẻ bản nháp hoặc state thao tác và cần được dọn cùng luồng.
- Dùng `navController.getBackStackEntry("editor_flow")` khi graph đang trên back stack và truyền vào `viewModel(viewModelStoreOwner = parentEntry)`.
- **Activity-scoped ViewModel** chỉ dùng khi state thực sự thuộc Activity, không phải như cách chữa mọi vấn đề chia sẻ dữ liệu.
- **Pop entry/graph vĩnh viễn** làm scope tương ứng kết thúc; thay đổi cấu hình thường không kết thúc ViewModel nếu owner được giữ.
- **Process death tạo ViewModel mới**; `SavedStateHandle` chỉ hỗ trợ khôi phục trạng thái nhỏ có điều kiện, còn Room/DataStore giữ dữ liệu bền vững đã ghi.
- **Room/Repository** là nơi chia sẻ dữ liệu nghiệp vụ giữa các màn hình; **WorkManager** điều phối đồng bộ sau khi UI và ViewModel đã rời khỏi màn hình.
- Chọn phạm vi theo **người sở hữu, thời điểm được phép quên và yêu cầu phục hồi**, sau đó mới chọn API.

### Tài liệu tham khảo

- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): vòng đời, owner và vai trò của ViewModel.
- [Android Developers — ViewModel scoping APIs](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-apis): phạm vi Activity/Fragment/navigation.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): NavHost, NavBackStackEntry và điều hướng.
- [Android Developers — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate): `SavedStateHandle` và phục hồi trạng thái.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): UI state, ViewModel, Repository và Flow.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu bền vững trên thiết bị.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững.
