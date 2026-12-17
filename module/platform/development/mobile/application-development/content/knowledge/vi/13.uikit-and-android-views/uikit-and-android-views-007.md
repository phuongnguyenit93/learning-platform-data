# Tích hợp Compose với View và Fragment trong dự án có sẵn

Một ứng dụng Android đã phát triển nhiều năm thường có `Activity`, `Fragment`, màn hình XML, `RecyclerView`, `ViewBinding` và các thư viện dựng giao diện theo mô hình View. Khi nhóm quyết định dùng **Jetpack Compose**, không nhất thiết phải xóa toàn bộ giao diện cũ rồi viết lại. Android hỗ trợ **interoperability**: đặt Compose vào một View/Fragment đang hoạt động và nhúng những View hoặc Fragment cần giữ vào một màn hình Compose.

Tuy nhiên, **hiển thị được một composable trong màn hình XML mới chỉ là bước đầu**. Những câu hỏi khó hơn là: composition sống đến bao giờ; khi Fragment hủy view có còn coroutine đang collect không; hai phần View và Compose có sửa cùng một trạng thái hay không; navigation, quyền, bàn phím và cuộn thuộc owner nào; và ứng dụng có còn lưu dữ liệu ngoại tuyến đúng khi người dùng xoay màn hình hoặc chuyển nền không.

Đây là bài thuộc chương **UIKit và Android Views** của mô-đun `MOBILE_APPLICATION_DEVELOPMENT`, có phạm vi thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Bài này **tập trung vào Jetpack Compose tương tác với hệ thống Android View/Fragment**. UIKit là hệ thống View trên iOS, có nguyên tắc tích hợp SwiftUI riêng (ví dụ `UIHostingController` hoặc `UIViewRepresentable`); không dùng các API Compose như `ComposeView` trên iOS.

**Nguyên tắc chính:** có thể hiện đại hóa từng vùng giao diện, nhưng **owner của state, vòng đời và dữ liệu nghiệp vụ phải rõ ràng ngay từ đầu**. Không để mỗi phần View và Compose tự lưu một bản trạng thái rồi cố đồng bộ thủ công sau mỗi thao tác.

## 1. Mục tiêu và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt **Compose trong View** (dùng `ComposeView`/`setContent`) và **View trong Compose** (dùng `AndroidView`, `AndroidViewBinding`; khi cần có thể tích hợp Fragment).
2. Nhúng `ComposeView` trong một XML layout hoặc tạo nó từ `Fragment.onCreateView`, với `ViewCompositionStrategy` phù hợp vòng đời.
3. Dùng `collectAsStateWithLifecycle` và ViewModel để chia sẻ trạng thái giữa màn hình View cũ và phần Compose mới, tránh observer/callback trùng.
4. Nhúng và giải phóng một Android View tùy biến trong Compose, quản lý listener và tài nguyên theo vòng đời và cơ chế pooling.
5. Giữ `FragmentManager`/navigation hiện tại trong giai đoạn chuyển đổi, xác định tiêu chí chỉ chuyển sang Compose Navigation khi hợp lý.
6. Kiểm thử trạng thái offline, quyền truy cập, dữ liệu sau rotation/process death, bàn phím, accessibility, hiệu năng và hồi quy trên thiết bị thật.

### Ứng dụng mẫu: Nhật ký công việc

Ứng dụng “Nhật ký công việc” đã có:

- `MainActivity` dùng `AppCompatActivity` và một `NavHostFragment` để điều hướng.
- `TasksFragment` có layout XML, `Toolbar`, `RecyclerView` và các nút của nhóm dùng View.
- `TaskDetailFragment` dùng `ViewBinding` và một custom View hiển thị trạng thái.
- `TasksViewModel` lấy công việc từ repository/Room; dữ liệu tạo offline được ghi cục bộ và đồng bộ sau khi có mạng.

Nhóm muốn thay **phần danh sách công việc** bằng Compose trước, trong khi giữ toolbar, navigation graph và màn hình chi tiết XML. Sau đó, nhóm có thể giữ lại một View biểu đồ cũ hoặc một Fragment của SDK bên thứ ba trong một màn hình Compose mới.

| Thành phần | Hiện trạng | Bước chuyển phù hợp |
|---|---|---|
| `MainActivity` | Activity/fragment host cũ | **Giữ nguyên** khi chưa có lý do thay |
| `TasksFragment` | XML + RecyclerView | Thay riêng vùng danh sách bằng `ComposeView` |
| `TaskDetailFragment` | XML + ViewBinding | Giữ; chuyển thành Compose ở lần sau nếu hữu ích |
| `TasksViewModel` | State từ repository | Giữ một nguồn state; cả hai phần UI quan sát |
| `LegacyStatusView` | View tự vẽ hoặc SDK cũ | Nhúng bằng `AndroidView` khi chuyển màn hình liên quan |
| Điều hướng | Navigation Component với Fragment | Giữ nav graph và back stack trước |
| Kho dữ liệu | Room/offline queue | **Không đổi** chỉ vì thay cách render |

Đầu ra bài thực hành: một màn hình **hybrid XML + Compose** chạy được; state và sự kiện có một owner; điều hướng và dữ liệu offline không hồi quy; có bảng kiểm thử rõ điều kiện, không đánh dấu PASS cho ca chưa chạy.

## 2. Hai hướng tích hợp: chọn đúng điểm nối

| Hướng | Công cụ | Khi nên dùng | Trách nhiệm quan trọng |
|---|---|---|---|
| **Compose trong Activity** | `ComponentActivity.setContent { ... }` | Activity mới, hoặc chọn Compose làm root UI | Lifecycle, theme, navigation của Activity |
| **Compose trong Fragment/XML** | `ComposeView` | Chuyển đổi một vùng màn hình cũ, vẫn dùng Fragment navigation | Composition strategy theo **view lifecycle** |
| **View trong Compose** | `AndroidView` | Giữ custom View, map, camera preview, thành phần chưa có Compose tương đương | `factory`, `update`, listener và release |
| **XML layout trong Compose** | `AndroidViewBinding` | Tái dùng layout XML có ViewBinding | Tạo view đúng, đưa state mới vào, dọn listener |
| **Fragment trong Compose** | Thành phần AndroidX Fragment Compose phù hợp | Giữ một Fragment/SDK bên thứ ba khi vùng chủ đã là Compose | `FragmentManager`, host, arguments và vòng đời Fragment |
| **Compose trong RecyclerView** | `ComposeView` trong `ViewHolder` | Chuyển dần từng row hoặc giữ cơ chế RecyclerView hiện có | Pooling, item identity và state của row |

**Đừng chọn theo trào lưu:** nếu một màn hình XML ổn định, phức tạp vì SDK phần cứng và chưa có nhu cầu thay, vẫn có thể giữ nguyên. Ngược lại, màn hình tạo/sửa công việc nhiều trạng thái thường là ứng viên tốt để chuyển dần vì Compose giúp thể hiện state khai báo rõ ràng.

### Sơ đồ đường đi của state

```mermaid
flowchart TD
    DB["Room / repository offline"] --> VM["TasksViewModel: StateFlow & sự kiện"]
    VM --> XML["XML Toolbar / ViewBinding"]
    VM --> CV["ComposeView trong TasksFragment"]
    CV --> COMP["Composable: TaskList"]
    COMP --> EVENT["onToggle / onOpen"]
    XML --> EVENT
    EVENT --> VM
    VM --> DB
    COMP --> AV["AndroidView: LegacyStatusView (nếu cần)"]
```

Mũi tên từ `VM` tới XML và Compose chỉ có nghĩa **cả hai nhận state phù hợp của cùng một owner**. Không phải XML và Compose phải biết cách tự gọi nhau; event quay về ViewModel, repository phát dữ liệu mới, UI render lại. Đây là ranh giới giúp tránh **hai nguồn sự thật**.

## 3. Chuẩn bị một dự án Android đã có Views

Trước khi sửa màn hình, xác minh môi trường:

1. Dự án đang build được bằng **Gradle Wrapper** với Android Gradle Plugin, Kotlin, JDK và Android SDK tương thích.
2. Module cần dùng Compose đã bật các công cụ/configuration Compose tương ứng **theo phiên bản Kotlin/AGP thực tế của dự án**.
3. Thư viện Compose UI, Material tương ứng, `activity-compose` (nếu dùng `setContent`), `lifecycle-runtime-compose` (nếu dùng `collectAsStateWithLifecycle`) và các thành phần Fragment/Views liên quan đã được khai báo.
4. Dự án hiện tại vẫn có các nguồn `Activity`, `Fragment`, `ViewBinding` và navigation phù hợp; không xóa dependency cũ trước khi màn hình liên quan được chuyển đổi.
5. Có một test baseline và xác định đúng build variant, môi trường API, quyền, dữ liệu cũ và thiết bị cần kiểm tra.

Không có **một bộ version cố định** phù hợp cho tất cả project Android tồn tại nhiều năm. Những dự án dùng cấu hình Kotlin/Compose đời cũ có thể cần cập nhật theo **ma trận tương thích** của bộ công cụ đang dùng; dự án hiện đại có thể dùng Compose Compiler Gradle plugin theo cấu hình Kotlin mới. Không sao chép một version number bất kỳ vào project cũ rồi coi lỗi sync là lỗi Compose.

### 3.1. Không trộn nhầm hai hệ theme

Android View có thể dùng theme XML như Material Components, còn composable dùng `MaterialTheme` trong Compose. Việc Activity đang dùng một theme XML **không đồng nghĩa** font, màu, typography hoặc shape trong Compose tự động khớp chính xác. Khi chuyển một phần UI:

- Chọn hệ design tokens chung: màu nền, màu nhấn, typography, spacing, bo góc và dark mode.
- Bọc composable trong `MaterialTheme { ... }` phù hợp; đừng mặc định theme này giống AppCompat XML.
- Kiểm tra status/navigation bars, edge-to-edge và WindowInsets cả ở View parent lẫn Compose child.
- Không cộng padding inset hai lần chỉ vì cả XML và Compose đều xử lý safe area.
- Kiểm tra thay đổi locale, font scale, dark mode và dynamic colors theo yêu cầu hỗ trợ.

**Mục tiêu của bước chuẩn bị:** chứng minh một vùng Compose nhỏ có thể render và phản hồi tương tác trong project cũ **trước khi** di chuyển logic nghiệp vụ lớn.

## 4. Compose trong Activity: ví dụ điểm bắt đầu

Khi tạo một Activity mới độc lập (hoặc chủ động chuyển hẳn root của Activity sang Compose), cách phổ biến là:

```kotlin
class SampleComposeActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Text("Compose đã chạy trong Activity")
            }
        }
    }
}
```

Cần các import từ `androidx.activity.ComponentActivity`, `androidx.activity.compose.setContent` và Compose Material/UI. Activity phải được khai báo/điều hướng đúng theo dự án. Code này **không yêu cầu viết lại tất cả Fragment còn lại**, nhưng cũng **không giải quyết tự động việc dùng AppCompat ActionBar, Fragment navigation và shared ViewModel** trong Activity cũ.

Đối với ứng dụng đang dùng `AppCompatActivity` và chứa một `NavHostFragment`, phương án ít rủi ro hơn thường là **giữ Activity như hiện tại và chèn `ComposeView` vào layout của Fragment**. Chỉ chuyển sang `setContent` cấp Activity khi nhóm thật sự muốn thay đổi owner của navigation và hệ thống View ở cấp root.

## 5. Compose trong XML của Fragment: `ComposeView`

### 5.1. Chừa một vùng Compose có kích thước hữu hạn

Giả sử `fragment_tasks.xml` hiện có một header View và RecyclerView. Trong giai đoạn chuyển đổi, thay phần RecyclerView bằng `androidx.compose.ui.platform.ComposeView`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical">

    <TextView
        android:id="@+id/legacyHeader"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:padding="16dp"
        android:text="@string/tasks_title" />

    <androidx.compose.ui.platform.ComposeView
        android:id="@+id/composeTasks"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1" />
</LinearLayout>
```

Với danh sách dọc `LazyColumn`, thuộc tính `layout_height="0dp"` cùng `layout_weight="1"` trong LinearLayout dọc giúp cấp **chiều cao có giới hạn**. Tránh đặt một danh sách lazy cuộn dọc vào `ScrollView` XML dọc khác không ràng buộc chiều cao: có thể dẫn đến constraint vô hạn, lỗi layout hoặc xung đột thao tác cuộn.

ID `composeTasks` cần ổn định để Android và composition có thể phối hợp khôi phục state khi thích hợp. Nếu có **nhiều ComposeView trong cùng layout**, mỗi view cần ID riêng. Tên `@string/tasks_title` phải được khai báo trong resources; ví dụ này là cấu trúc minh họa, không phải tệp app hoàn chỉnh.

### 5.2. Gắn composition với vòng đời **view** của Fragment

`Fragment` có hai vòng đời đáng chú ý:

- **Fragment lifecycle:** bản thân Fragment có thể còn tồn tại, kể cả đang ở back stack.
- **Fragment view lifecycle:** view được tạo và có thể bị hủy bởi `onDestroyView()` trong khi Fragment instance vẫn còn.

Một composition render UI phải thuộc **view lifecycle** khi nó nằm trong một vùng View của Fragment. Khi view cũ bị hủy, composable không được tiếp tục giữ cây View, callback hoặc observer của view đó.

```kotlin
class TasksFragment : Fragment(R.layout.fragment_tasks) {
    private val viewModel: TasksViewModel by viewModels()

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        val composeView = view.findViewById<ComposeView>(R.id.composeTasks)
        composeView.setViewCompositionStrategy(
            ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
        )

        composeView.setContent {
            MaterialTheme {
                val state by viewModel.uiState.collectAsStateWithLifecycle()
                TaskListSection(
                    state = state,
                    onToggle = viewModel::setCompleted,
                    onOpen = viewModel::selectTask
                )
            }
        }
    }
}
```

Đây là **bộ khung Fragment**, giả định có `TasksViewModel`, `TaskListSection` và resources/layout tương ứng. Cần import AndroidX Fragment, `ComposeView`, `ViewCompositionStrategy`, Compose `MaterialTheme`, `collectAsStateWithLifecycle` và các API Android khác. Cách khởi tạo ViewModel thực tế có thể cần factory hoặc dependency injection.

**Vì sao đặt strategy trước `setContent`?**

`ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed` yêu cầu composition bị dispose khi **ViewTreeLifecycleOwner** tương ứng bị DESTROYED. Với `ComposeView` nằm trong view tree hợp lệ của Fragment, đó là ranh giới tự nhiên để giải phóng composition khi `onDestroyView` kết thúc. Strategy này được thiết kế cho trường hợp Fragment view, thay vì chờ đến khi Fragment instance thật sự bị hủy.

Nếu Fragment đang dùng ViewBinding, phải giải phóng binding theo hợp đồng hiện có trong `onDestroyView()`. Việc dispose composition **không thay thế** thao tác đặt binding về `null` nếu code cũ còn giữ nó.

### 5.3. Tạo `ComposeView` trực tiếp trong `onCreateView`

Với màn hình không cần bất kỳ XML view nào nữa nhưng **vẫn muốn ở trong Fragment navigation graph**, có thể trả một `ComposeView` làm root:

```kotlin
class ComposeTasksFragment : Fragment() {
    private val viewModel: TasksViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return ComposeView(requireContext()).apply {
            // Nếu cần khôi phục trạng thái qua hierarchy,
            // cung cấp một View ID ổn định đã định nghĩa trong resources.
            id = R.id.composeTasks

            setViewCompositionStrategy(
                ViewCompositionStrategy.DisposeOnViewTreeLifecycleDestroyed
            )
            setContent {
                MaterialTheme {
                    val state by viewModel.uiState.collectAsStateWithLifecycle()
                    TaskListSection(
                        state = state,
                        onToggle = viewModel::setCompleted,
                        onOpen = viewModel::selectTask
                    )
                }
            }
        }
    }
}
```

Nếu không có layout XML để sinh ID `composeTasks`, dự án có thể định nghĩa ID ổn định trong `res/values/ids.xml` thay vì dùng ID ngẫu nhiên mới mỗi lần tạo view. Đây vẫn là **một Fragment**: thao tác Back, deep link, fragment arguments và nav graph cũ có thể tiếp tục dùng cơ chế hiện có.

**Cẩn trọng:** đừng giữ `ComposeView` trong trường static/singleton hoặc giữ lại instance view cũ qua `onDestroyView`. View mới phải có composition và owner mới; nguồn dữ liệu dài hạn nằm ở ViewModel/repository thay vì cây view.

## 6. `ViewCompositionStrategy`: chọn theo nơi lưu trú

Compose có thể sống trong Activity, Fragment hoặc container tái sử dụng view. Chiến lược dispose khác nhau có thể gây hai nhóm lỗi trái ngược:

- **Dispose quá sớm:** mất state hoặc tạo lại composition liên tục khi view tạm thời bị detach/recycle.
- **Dispose quá muộn:** giữ composition, state, callback và tài nguyên sau khi owner UI đã kết thúc.

| Nơi chứa `ComposeView` | Chiến lược nên xem xét | Ranh giới cần chứng minh |
|---|---|---|
| Fragment view thông thường | `DisposeOnViewTreeLifecycleDestroyed` | Composition kết thúc theo **view lifecycle**, không đợi Fragment instance |
| Một view trong Activity với LifecycleOwner rõ | Theo view tree lifecycle khi phù hợp | Không giữ UI sau khi owner bị hủy |
| Item trong `RecyclerView`/pooling container | `DisposeOnDetachedFromWindowOrReleasedFromPool` | Tương tác đúng với detach/reuse/recycle, không rò state item cũ |
| View không gắn sẵn lifecycle owner | Thiết kế owner/lifecycle rõ hoặc dispose theo phương án phù hợp | Không dựa vào hành vi ngầm nếu view có thể detach/reattach |
| Cấu trúc nhiều `ComposeView` | ID ổn định và owner rõ cho mỗi view | Save/restore, scope và state không bị chồng giữa các view |

Trong các phiên bản Compose UI hiện đại, strategy mặc định thường phù hợp với view detached hoặc pooling container, nhưng **không nên dựa vào default của một thư viện chưa được đối chiếu phiên bản**. Với Fragment view, khai báo strategy tường minh giúp người review dễ biết mục đích và phòng lỗi khi chuyển layout.

### Vòng đời của composition khác vòng đời tác vụ nghiệp vụ

Hủy composition làm kết thúc những effect gắn composition như `LaunchedEffect` và `DisposableEffect`, nhưng **không có nghĩa repository, ViewModel hoặc WorkManager phải hủy tất cả công việc**. Nếu người dùng đã lưu công việc local và yêu cầu sync sau, việc rời `TasksFragment` không nên xóa work queue.

Ngược lại, một listener đọc cảm biến chỉ để hiển thị ở UI phải dừng khi màn hình không còn cần, ngay cả khi ViewModel của feature vẫn còn do navigation/back stack.

## 7. Một nguồn state cho cả Compose và View cũ

Hai phần giao diện có thể cùng tồn tại nhưng **không cần giữ hai state riêng**. Giả sử repository cung cấp luồng công việc; ViewModel ánh xạ thành `TaskScreenState`:

```kotlin
data class TaskRowUi(
    val id: String,
    val title: String,
    val completed: Boolean,
    val pendingSync: Boolean
)

data class TaskScreenState(
    val tasks: List<TaskRowUi> = emptyList(),
    val isLoading: Boolean = false,
    val message: String? = null
)

interface TaskRepository {
    fun observeTasks(): Flow<List<TaskRowUi>>
    suspend fun setCompleted(id: String, completed: Boolean)
}

class TasksViewModel(
    private val repository: TaskRepository
) : ViewModel() {
    val uiState: StateFlow<TaskScreenState> =
        repository.observeTasks()
            .map { tasks ->
                TaskScreenState(tasks = tasks, isLoading = false)
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                TaskScreenState(isLoading = true)
            )

    fun setCompleted(id: String, completed: Boolean) {
        viewModelScope.launch {
            repository.setCompleted(id, completed)
        }
    }

    fun selectTask(id: String) {
        // Gửi event chọn mục đến lớp điều hướng.
        // Đừng tự giữ một Fragment/View trong ViewModel.
    }
}
```

Đây là hợp đồng minh họa: cần imports Kotlin Flow/coroutines, AndroidX ViewModel và một ViewModel factory/DI. Phần `setCompleted` phải được bổ sung xử lý lỗi, chống lặp và thông báo trạng thái trong ứng dụng thật. `selectTask` là **chỗ mở rộng**, chưa phải navigation implementation.

### 7.1. Compose đọc `StateFlow` theo lifecycle

Trong `setContent` ở Fragment, đoạn:

```kotlin
val state by viewModel.uiState.collectAsStateWithLifecycle()
TaskListSection(
    state = state,
    onToggle = viewModel::setCompleted,
    onOpen = viewModel::selectTask
)
```

giúp Compose quan sát `StateFlow` theo LifecycleOwner của view tree, với trạng thái hoạt động tối thiểu theo chính sách của API. Khi Fragment view không còn được STARTED, việc thu thập UI được ngừng/tái khởi động phù hợp. **Đừng nhầm** việc collector dừng với repository local bị xóa hay ViewModel bị clear.

### 7.2. XML View vẫn có thể đọc cùng state

Trong phần View/Fragment cũ, dùng `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle`:

```kotlin
val owner = viewLifecycleOwner
owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            legacyHeader.text =
                "Có " + state.tasks.size + " công việc"
        }
    }
}
```

Đoạn code giả định `legacyHeader` trỏ tới TextView **thuộc view hiện tại** của Fragment. Nếu dùng `binding.legacyHeader`, binding phải được giải phóng trong `onDestroyView`. Tránh dùng `fragment.lifecycleScope` cho collector cập nhật ViewBinding vì Fragment có thể còn tồn tại khi view đã bị hủy.

**Hai collector không nhất thiết là lỗi:** một collector cập nhật header XML và một collector render danh sách Compose có thể hợp lệ nếu cùng đọc **một StateFlow chia sẻ** và mỗi collector thuộc owner thích hợp. Sai lầm là **hai nơi cùng gọi fetch hoặc cập nhật repository không có hợp đồng**, làm phát sinh dữ liệu trùng, loop sự kiện hoặc request lặp.

### 7.3. Composable chỉ nhận state và event

```kotlin
@Composable
fun TaskListSection(
    state: TaskScreenState,
    onToggle: (String, Boolean) -> Unit,
    onOpen: (String) -> Unit
) {
    when {
        state.isLoading && state.tasks.isEmpty() -> {
            CircularProgressIndicator()
        }
        state.tasks.isEmpty() -> {
            Text("Chưa có công việc")
        }
        else -> {
            LazyColumn(
                contentPadding = PaddingValues(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(
                    items = state.tasks,
                    key = { row -> row.id }
                ) { row ->
                    Row(
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Checkbox(
                            checked = row.completed,
                            onCheckedChange = { checked ->
                                onToggle(row.id, checked)
                            }
                        )
                        Column(Modifier.weight(1f)) {
                            Text(row.title)
                            if (row.pendingSync) {
                                Text(
                                    "Đã lưu trên thiết bị · Chờ đồng bộ",
                                    style = MaterialTheme.typography.bodySmall
                                )
                            }
                        }
                        TextButton(onClick = { onOpen(row.id) }) {
                            Text("Mở")
                        }
                    }
                }
            }
        }
    }
}
```

Mẫu này dùng Compose Foundation/Material thích hợp; cần import `LazyColumn`, `items`, `Checkbox`, `TextButton`, layout/modifiers và Material theme. `row.id` ổn định giúp state hàng không “đổi chủ” khi sắp xếp hoặc lọc. Nếu chỉ dùng vị trí index làm key, các hàng có thể nhận nhầm state sau khi danh sách thay đổi.

Khi dữ liệu local còn nhưng kết nối mạng lỗi, **không thay toàn bộ danh sách thành màn hình lỗi**. State nên cho phép hiển thị dữ liệu có sẵn và một cảnh báo “Chưa đồng bộ”; `message` trong mô hình trên là điểm mở rộng để thêm banner/error state có kiểm soát.

## 8. Cách truyền sự kiện qua ranh giới View – Compose

| Luồng | Cách truyền đề xuất | Tránh |
|---|---|---|
| Người dùng bấm checkbox Compose | Callback `onToggle(id, checked)` → ViewModel/use case | Compose truy cập thẳng ViewBinding hoặc sửa ô View bên ngoài |
| Người dùng nhấn nút XML | `setOnClickListener` → cùng ViewModel/use case | Fragment tự thay Compose state song song với ViewModel |
| Repository phát danh sách mới | `StateFlow` → cả XML collector và Compose collector | Gọi `setContent` mới mỗi lần dữ liệu đổi |
| Compose muốn chuyển trang | Event → lớp điều hướng Fragment/NavController | Cho ViewModel giữ tham chiếu Activity/Fragment |
| Android View cũ gửi callback | Adapter listener → callback Compose mới nhất → owner | Callback giữ màn hình cũ sau rotation |

### 8.1. Không gọi lại `setContent` mỗi lần state đổi

**Phản ví dụ:**

```kotlin
// Tránh:
owner.lifecycleScope.launch {
    viewModel.uiState.collect { state ->
        composeView.setContent {
            TaskListSection(state, onToggle, onOpen)
        }
    }
}
```

Cách này khiến trách nhiệm quan sát state nằm ngoài composition, khó quản lý saveable state và effect. **Nên gọi `setContent` một lần trong vòng đời view**, rồi để composable lấy state bằng API lifecycle-aware hoặc nhận state từ một owner đã thiết kế rõ.

### 8.2. Không phát side effect nghiệp vụ trong render

**Phản ví dụ khác:**

```kotlin
@Composable
fun WrongTasks(viewModel: TasksViewModel) {
    viewModel.refreshFromNetwork() // Có thể gọi lặp do recomposition.
    Text("Danh sách công việc")
}
```

Nếu có tác vụ cần khởi tạo khi màn hình xuất hiện, xác định **owner và điều kiện một lần** ở ViewModel hoặc effect có key thích hợp, chẳng hạn `LaunchedEffect` cho tác vụ gắn composition. Với đồng bộ phải tiếp tục sau khi UI đóng, sử dụng cơ chế nền độc lập với UI khi phù hợp; **không đặt sync bền vững trong `LaunchedEffect`** rồi nghĩ nó sẽ luôn chạy xong.

## 9. Android View trong Compose bằng `AndroidView`

Ngược lại, nếu một màn hình đã chuyển sang Compose nhưng còn một View tùy biến hoặc SDK bên thứ ba chưa có giao diện Compose, có thể nhúng View thật.

### 9.1. Ba callback cần hiểu

| Callback | Ý nghĩa | Quy tắc |
|---|---|---|
| `factory` | Tạo Android `View` instance khi cần | Khởi tạo một lần theo lần tạo View, không đặt trong render của mỗi frame |
| `update` | Đưa **state hiện tại** từ Compose sang View | Nên nhanh, idempotent; không khởi động tác vụ nặng liên tục |
| `onReset` / `onRelease` trong overload hỗ trợ reuse | Đặt lại view khi tái sử dụng; dọn vĩnh viễn khi View không dùng nữa | Tháo listener/timer/observer, giải phóng session; kiểm tra phiên bản Compose UI hỗ trợ |

Ví dụ đơn giản với một `TextView` cũ:

```kotlin
@Composable
fun LegacyReadout(
    label: String,
    modifier: Modifier = Modifier
) {
    AndroidView(
        factory = { context ->
            TextView(context).apply {
                textSize = 16f
            }
        },
        modifier = modifier,
        update = { textView ->
            if (textView.text.toString() != label) {
                textView.text = label
            }
        }
    )
}
```

`factory` tạo View; `update` chạy khi state liên quan thay đổi và cả những lần update cần thiết do Compose. Không khởi tạo lại `TextView` trong `update`. Nếu View có state nhập liệu/focus, **đừng đặt text/cursor một cách mù quáng** trên mọi update, vì có thể làm người dùng mất vị trí con trỏ.

### 9.2. View tùy biến có listener và tài nguyên cần dọn

Giả định dự án có `LegacyStatusView` với API:

- `setStatus(text: String)` cập nhật trạng thái.
- `setOnRetryListener(listener: (() -> Unit)?)` đăng ký callback retry.
- `resetTransientUi()` xóa các trạng thái UI chỉ thuộc item cũ.
- `release()` đóng observer/timer/tài nguyên do chính View sở hữu.

Một adapter Compose minh họa:

```kotlin
@Composable
fun LegacyStatusPanel(
    status: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    val currentRetry by rememberUpdatedState(onRetry)

    AndroidView(
        modifier = modifier,
        factory = { context ->
            LegacyStatusView(context).apply {
                setOnRetryListener { currentRetry() }
            }
        },
        update = { view ->
            view.setStatus(status)
        },
        onReset = { view ->
            view.resetTransientUi()
        },
        onRelease = { view ->
            view.setOnRetryListener(null)
            view.release()
        }
    )
}
```

Ví dụ này yêu cầu **overload `AndroidView` hỗ trợ `onReset`/`onRelease`**, và lớp `LegacyStatusView` là API giả định phải có trong dự án. `rememberUpdatedState` giúp callback View dùng bản `onRetry` mới nhất mà không cần tháo/đăng ký lại listener chỉ vì lambda caller thay đổi.

**Không lạm dụng `onReset`:** nếu View không phù hợp để tái sử dụng, không bật reuse chỉ vì muốn tối ưu. Trong trường hợp không cho phép reuse, dùng cơ chế dispose/cleanup được phiên bản Compose UI hỗ trợ và đảm bảo việc dọn vẫn diễn ra lúc view rời composition. `onRelease` là điểm dọn View không còn dùng; nó **không thay thế** việc pause/stop một camera hoặc media session khi màn hình chỉ chuyển background nhưng View vẫn nằm trong composition.

### 9.3. Cảnh giác với vòng cập nhật hai chiều

Với một `EditText` được nhúng trong Compose:

1. Người dùng nhập → `TextWatcher` callback → cập nhật state owner.
2. State đổi → `AndroidView.update` → chuyển dữ liệu trở lại `EditText`.

Nếu `update` luôn gọi `setText`, watcher có thể lại phát sự kiện, tạo vòng lặp, nhảy con trỏ hoặc xóa selection. Cần so sánh giá trị trước khi đặt, tách callback thay đổi do người dùng và cập nhật từ owner khi cần, đồng thời **đăng ký và tháo watcher đúng vòng đời**. Với form mới, `TextField` của Compose thường đơn giản hơn; chỉ giữ `EditText` cũ khi có lý do cụ thể (SDK, mask input phức tạp, yêu cầu chưa di chuyển).

## 10. Tái sử dụng XML layout bằng `AndroidViewBinding`

Nếu màn hình cũ có layout XML nhỏ với nhiều View, nhưng hiện đã đặt trong một trang Compose, `AndroidViewBinding` có thể giảm lượng code tự `LayoutInflater.inflate` và `findViewById`.

Ví dụ dự án đã bật ViewBinding và có `LegacySummaryBinding` sinh từ layout `legacy_summary.xml`:

```kotlin
@Composable
fun LegacySummaryBlock(
    title: String,
    onDetails: () -> Unit
) {
    val latestOnDetails by rememberUpdatedState(onDetails)

    AndroidViewBinding(LegacySummaryBinding::inflate) {
        titleText.text = title
        detailsButton.setOnClickListener {
            latestOnDetails()
        }
    }
}
```

**Giới hạn ví dụ:** `titleText` và `detailsButton` là ID giả định trong layout. Block của `AndroidViewBinding` được dùng để **cập nhật View** theo state; nếu callback/observer là tài nguyên có vòng đời, cần dùng API cleanup/phương án onRelease thích hợp hoặc một wrapper quản lý đúng lúc. Đừng lặp thêm `TextWatcher` hoặc `addOnLayoutChangeListener` trong mỗi lần block update mà không tháo lần cũ.

Với layout chứa `<fragment>` hoặc `FragmentContainerView`, vòng đời phức tạp hơn View thông thường. Hãy ưu tiên công cụ tích hợp Fragment do AndroidX cung cấp theo phiên bản đang dùng, hoặc giữ Fragment ở lớp navigation hiện tại. **Không tạo Fragment transaction tùy tiện ngay trong hàm composable**.

## 11. Compose trong RecyclerView: pooling và identity

Một dự án rất lớn có thể chưa chuyển ngay toàn bộ `RecyclerView` sang `LazyColumn`. Nhóm có thể đưa `ComposeView` vào từng `ViewHolder` để chuyển đổi dần các hàng. Đây là **một lựa chọn chuyển tiếp**, cần tính đến lifecycle của view trong pool.

### 11.1. Chiến lược tạo composition cho ViewHolder

```kotlin
class TaskComposeHolder(
    val composeView: ComposeView,
    private val onOpen: (String) -> Unit
) : RecyclerView.ViewHolder(composeView) {

    private var item by mutableStateOf<TaskRowUi?>(null)

    init {
        composeView.setViewCompositionStrategy(
            ViewCompositionStrategy
                .DisposeOnDetachedFromWindowOrReleasedFromPool
        )
        composeView.setContent {
            item?.let { row ->
                key(row.id) {
                    TaskCompactCard(
                        row = row,
                        onOpen = { onOpen(row.id) }
                    )
                }
            }
        }
    }

    fun bind(row: TaskRowUi) {
        item = row
    }

    fun unbind() {
        item = null
    }
}
```

Giả định có composable `TaskCompactCard`. Adapter tạo `ComposeView` phù hợp trong `onCreateViewHolder`, gọi `holder.bind(row)` tại `onBindViewHolder` và có thể dọn `item` trong `onViewRecycled`. Khi Fragment chứa RecyclerView hủy view, phải **ngắt adapter khỏi RecyclerView hoặc giải phóng liên kết UI theo chính sách của app** để tránh adapter/callback giữ Fragment view cũ.

**Vì sao `key(row.id)`?** Một ViewHolder có thể từng hiển thị `CV-101` rồi được bind lại cho `CV-103`. Nếu composable con có `remember` theo item, key giúp xác định **state thuộc item nào**, giảm nguy cơ tái sử dụng nhầm state của hàng trước. ID phải ổn định và duy nhất, không tạo UUID mới ở mỗi lần bind.

Chiến lược `DisposeOnDetachedFromWindowOrReleasedFromPool` được thiết kế cho container có cơ chế pooling; composition có thể được giữ khi View tạm detach để có thể tái sử dụng, và được dispose khi pool giải phóng view. Điều kiện chi tiết phụ thuộc Compose UI và pooling container trong dự án. **Không áp dụng máy móc strategy của Fragment view cho mỗi recycled row**, cũng không mặc định rằng mỗi lần scroll ra khỏi màn hình bắt buộc dispose composition ngay.

### 11.2. Khi nào bỏ RecyclerView để chuyển sang LazyColumn?

| Giữ RecyclerView + ComposeView từng hàng | Chuyển sang Compose LazyColumn |
|---|---|
| Có nhiều adapter/view type cũ và cần migration nhỏ | Màn hình danh sách đủ độc lập, ít điểm phụ thuộc XML |
| SDK/gesture/decoration cũ khó thay ngay | Muốn state/gesture/semantics Compose thống nhất |
| Cần so sánh hồi quy từng loại hàng trước khi thay container | Có thể kiểm thử lại scroll, sticky header, paging, animation |
| Cần kiểm soát pooling/lifecycle trong giai đoạn quá độ | Tránh tầng bridge cho từng item khi toàn danh sách đã là Compose |

Không coi một hướng luôn nhanh hơn. Đo scroll jank, memory, thao tác chọn hàng và accessibility trên thiết bị thật; mỗi `ComposeView` có chi phí tích hợp, trong khi chuyển toàn bộ sang `LazyColumn` cũng cần test lại rất nhiều hành vi của danh sách cũ.

## 12. Nếu cần hiển thị Fragment cũ trong Compose

Đôi khi màn hình chủ đã dùng Compose, nhưng một vùng nội dung vẫn do `Fragment` của SDK hoặc một tính năng cũ cung cấp. Có hai hướng:

1. **Giữ Fragment làm owner màn hình** và đặt ComposeView vào các vùng mới. Đây thường là phương án ít rủi ro nếu navigation và SDK phụ thuộc FragmentManager.
2. Nếu hệ thống đã có host Fragment thích hợp, dùng **API AndroidX Fragment Compose** phù hợp phiên bản dự án, chẳng hạn `AndroidFragment` trong thư viện `androidx.fragment:fragment-compose`, để nhúng Fragment với quản lý vòng đời.

Ví dụ mô tả API dành cho dự án đã dùng phiên bản thư viện có hỗ trợ `AndroidFragment`:

```kotlin
@Composable
fun LegacyChartArea() {
    AndroidFragment<LegacyChartFragment>(
        modifier = Modifier.fillMaxSize()
    )
}
```

Đây là đoạn minh họa, giả định có `LegacyChartFragment` phù hợp và một host hỗ trợ FragmentManager. Muốn truyền arguments/dữ liệu đến Fragment, dùng cơ chế được API hỗ trợ và **tách cấu hình ban đầu khỏi cập nhật state sau đó**. Không tạo một Fragment mới sau mỗi recomposition, không tự `beginTransaction().replace(...)` từ `body`, và không giữ `Fragment` trong một singleton để cố tránh tạo lại.

Nếu Fragment cũ điều hướng sang Fragment khác, phải thống nhất owner của back stack và Navigation Controller: **không để hai hệ điều hướng cùng “giành” nút Back** mà thiếu quy tắc. Với feature phức tạp, có thể để cả feature ở bên trong Fragment navigation cũ và chuyển giao diện từng màn hình trước, rồi mới quyết định migration navigation.

## 13. Navigation, back stack và owner của ViewModel

Trong giai đoạn chuyển đổi, việc giữ **NavHostFragment** hiện tại thường giảm rủi ro:

```text
MainActivity (XML/AppCompat)
  └── NavHostFragment
       ├── TasksFragment (XML header + ComposeView)
       ├── TaskDetailFragment (ViewBinding cũ)
       └── TaskEditorFragment (ComposeView toàn màn hình)
```

Compose chỉ là cách dựng UI **bên trong mỗi destination**; navigation graph, FragmentResult, Safe Args (nếu có), deep links và back stack vẫn thuộc hệ thống hiện tại. Không bắt buộc thêm một Compose NavHost mới bên trong `TasksFragment` nếu chỉ có một màn hình danh sách.

### 13.1. Scope ViewModel quyết định ai chia sẻ dữ liệu

| Scope | Phù hợp cho | Rủi ro nếu dùng sai |
|---|---|---|
| `by viewModels()` của Fragment | State riêng một destination | Mất state nếu cần chia sẻ giữa nhiều Fragment mà không có nguồn repository |
| `by activityViewModels()` | State có chủ đích dùng chung trong Activity | Giữ quá nhiều state feature và callback lâu hơn mức cần |
| ViewModel gắn navigation graph/owner khác | Nhóm màn hình trong một luồng nghiệp vụ | Cần hiểu owner bị clear khi back stack entry bị bỏ |
| `viewModel()` trong Compose | Khi ViewModelStoreOwner từ view tree hoặc nav entry đã xác định đúng | Nhận nhầm owner, tạo instance khác với XML/Fragment |

Nếu Fragment đã có `TasksViewModel`, hãy **truyền state/callback vào composable** hoặc dùng cùng instance theo scope đã chọn. Đừng tùy tiện gọi thêm một API `viewModel()` ở nơi khác rồi tin hai bên nhận cùng instance mà không xác minh `ViewModelStoreOwner`.

### 13.2. Back và deep link

Với destination thuộc Fragment navigation, hành động mở chi tiết từ Compose nên chuyển ý định ra Fragment/điều phối navigation. Đừng để callback giữ tham chiếu view cũ sau khi fragment view bị destroy; composition strategy và lifecycle giúp thu hồi callback UI, nhưng vẫn cần tránh giữ Fragment trong repository/singleton.

Nếu muốn dùng `BackHandler` của Compose cho một hộp thoại hoặc form chưa lưu, kiểm tra thứ tự ưu tiên với FragmentManager/Navigation Component và cử chỉ Back hệ thống trong các phiên bản Android hỗ trợ. Hành động Back phải thống nhất với chính sách giữ nháp và navigation hiện tại; không tự nuốt Back khiến người dùng bị kẹt.

## 14. State saving, vòng đời và các tình huống dễ mất dữ liệu

### 14.1. Rotation và hủy view

Khi xoay máy, Fragment view có thể bị hủy rồi tạo lại. `ComposeView` cũ phải được dispose, collector UI cũ ngừng; view mới tạo composition mới và nhận state từ ViewModel. `ViewModel` được giữ qua configuration change theo scope hợp lệ, nhưng **không sống qua process death**.

`rememberSaveable` hỗ trợ một phần state UI có thể lưu trong cơ chế saved instance state khi có owner/ID phù hợp, **không phải kho dữ liệu nghiệp vụ bền vững**. Nếu người dùng đã bấm Lưu, sự tồn tại của công việc phải được chứng minh bằng repository/Room khi app khởi động lại, không chỉ bằng việc checkbox còn checked trên màn hình.

### 14.2. Fragment vào back stack nhưng view đã hủy

Một Fragment instance vẫn có thể sống khi `onDestroyView` đã được gọi. Không giữ `binding`, `ComposeView` hoặc `TextView` như một trường sống lâu mà không hủy khi view lifecycle kết thúc. Khi sử dụng `DisposableEffect` hoặc `LaunchedEffect` trong composable, công việc của effect phải có semantics hủy khi composition bị dispose.

Với việc cập nhật View XML, dùng `viewLifecycleOwner.lifecycleScope`; với Compose UI, dùng `collectAsStateWithLifecycle` và một view tree lifecycle đúng. Với công việc qua nhiều màn hình, để ViewModel/repository làm owner khi hợp đồng yêu cầu thay vì “kéo dài” UI composition.

### 14.3. Offline, process death và công việc nền

- Dữ liệu công việc đã commit vào local database **không được xóa** khi XML View hoặc composition bị hủy.
- Trạng thái `pending sync` phải được lưu đủ để khôi phục, nếu đồng bộ được triển khai.
- Đồng bộ trì hoãn trên Android nên dùng cơ chế phù hợp như WorkManager, không chỉ một coroutine trong màn hình Compose.
- Một request bị hủy phía UI không chứng minh backend chưa xử lý; nếu có upload/sync, cần idempotency và trạng thái retry.
- Khi process bị hệ thống kết thúc, không có bảo đảm `onDestroy` hoặc `onDispose` sẽ chạy để kịp lưu lần cuối. **Persist tại thời điểm thao tác nghiệp vụ**, không chờ cleanup cuối.

### 14.4. Event phát một lần không nên bị phát lại

Thông báo “Lưu thành công”, điều hướng tới chi tiết và mở permission dialog là **effect/event**, không phải state cần thực hiện lại bất cứ khi nào UI render. Khi cả XML observer và Compose collector cùng nhận state, không được mỗi bên tự phát **cùng một navigation event** gây mở hai lần.

Quy định một nơi sở hữu điều hướng, định danh operation/transaction khi cần, và dùng cơ chế tiêu thụ event có hợp đồng rõ. Đặc biệt sau rotation, ứng dụng không nên tự điều hướng lại chỉ vì một giá trị `success=true` được phát lại từ `StateFlow`.

## 15. Bàn phím, insets, gesture và accessibility khi giao diện lai

### 15.1. Một container chịu trách nhiệm cuộn

Một `ComposeView` chứa `LazyColumn` phải được bố trí với kích thước phù hợp trong hệ XML. Nếu XML parent dùng `ScrollView` còn Compose child dùng `LazyColumn` dọc, hai bên có thể tranh quyền gesture và child nhận chiều cao vô hạn.

Giải pháp thường tốt hơn:

- Giữ toolbar/nhãn cố định ở XML parent không cuộn.
- Cấp phần không gian còn lại cho một `ComposeView` có lazy list dọc.
- Nếu cần header/footer cuộn cùng danh sách, đưa chúng vào **cùng LazyColumn**.
- Nếu chỉ có một form ngắn, dùng scroll dọc của Compose hoặc View, nhưng **không lồng hai hệ scroll cùng chiều** khi không có lý do rõ.
- Nếu SDK cũ phải có vùng cuộn riêng, ràng buộc kích thước và thử fling/gesture trên thiết bị thật.

### 15.2. WindowInsets và IME

View hierarchy cũ có thể đã áp dụng `fitsSystemWindows`, `WindowInsetsCompat` hoặc padding cho status/navigation bar. Compose cũng có các API xử lý insets như `imePadding()` và `WindowInsets`. Nếu cả cha lẫn con đều cộng padding của cùng một inset, người dùng có thể thấy khoảng trống dư hoặc nút Lưu bị đẩy ra khỏi màn hình.

Khi bàn phím mở, thử:

1. Ô nhập cuối vẫn nhìn thấy và có thể cuộn đến.
2. Nút Lưu không nằm dưới bàn phím hoặc gesture navigation bar.
3. TextView/Compose TextField không giành focus vô hạn khi chuyển giữa hai hệ.
4. Thay đổi orientation/font scale không làm mất bản nháp.
5. Keyboard actions hoạt động đúng, không phát một thao tác save hai lần.

Đừng “sửa” bằng cách hardcode chiều cao bàn phím vì IME, thiết bị và chế độ hiển thị khác nhau.

### 15.3. Accessibility và semantics hai hệ

Compose semantics được đưa vào accessibility tree để TalkBack tương tác, trong khi các View XML vẫn có accessibility node riêng. Một màn hình hybrid cần test **thứ tự focus xuyên qua ranh giới**:

- Header XML được đọc trước hay sau Compose list đúng ý nghĩa?
- Checkbox Compose công bố trạng thái checked/unchecked?
- Nút trong View cũ có `contentDescription` và vùng chạm phù hợp?
- Có hai control trùng chức năng nhưng đều xuất hiện trong tree do đang render UI cũ và mới cùng lúc?
- Với font scale lớn, layout có cắt nội dung hoặc bỏ nút trong vùng scroll?
- Trạng thái offline/synced được diễn đạt bằng chữ hoặc semantics, không chỉ màu?

Không coi một snapshot đẹp trên emulator là bằng chứng accessibility PASS. Cần thử TalkBack trên Android thật và điều kiện người dùng mục tiêu khi có thể.

## 16. Quyền truy cập, SDK cũ và bảo mật của ranh giới

Trong màn hình có nút đính kèm ảnh, Compose chỉ gửi **sự kiện người dùng chọn ảnh**; Android photo picker/camera và runtime permission vẫn được quản lý theo nền tảng. Việc hiển thị một composable không tự cấp quyền, và một SDK View cũ không được phép vượt qua chính sách permission chỉ vì nó được nhúng bằng `AndroidView`.

Nếu dùng Activity Result API từ Fragment/Activity để mở picker:

- Đăng ký launcher với owner phù hợp, chuyển event theo ranh giới đã thiết kế.
- Không tạo launcher mới hoặc mở permission dialog trực tiếp mỗi khi composition bị recomposed.
- Xử lý hủy, quyền từ chối và Activity/Fragment view bị tạo lại khi đang chờ kết quả.
- Không truyền toàn bộ `Activity` hoặc `Fragment` vào singleton image loader; chỉ giữ ngữ cảnh/lifecycle owner thật sự cần.

### 16.1. Custom View được nhúng vẫn phải có security contract

View của SDK có thể đăng ký broadcast, location, camera hoặc socket. Trước khi tích hợp, xác định:

1. Nó mở tài nguyên nào trong `factory`/onAttach?
2. Có API pause/resume khi scene/màn hình ngừng tương tác không?
3. Callback có giữ Activity/Fragment thông qua closure không?
4. Có thực hiện network request khi `update` không? Nếu có, liệu recomposition khiến gọi lặp?
5. Có xử lý dữ liệu sai định dạng và quyền bị thu hồi không?
6. Có thể release đúng trong `onRelease` hoặc owner lifecycle, không chờ process kết thúc?

Không dùng tính năng migration làm lý do giảm kiểm soát permission, log bí mật, hoặc truyền token production vào dữ liệu render của composable.

## 17. Kế hoạch chuyển đổi từng bước trong dự án đang chạy

### Giai đoạn A — Khảo sát

Vẽ danh sách destination/Fragment và mối liên hệ với repository, navigation, SDK, lifecycle, quyền, dữ liệu offline. Đánh giá màn hình nào ít phụ thuộc View cũ và có thể tạo một vùng Compose thử nghiệm.

**Tiêu chí:** không có thay đổi dữ liệu/schema chỉ để thử tích hợp UI; có baseline build/test hiện hành.

### Giai đoạn B — Thêm một ComposeView nhỏ

Chọn một header/card không quá rủi ro, đặt `ComposeView` vào XML; thêm strategy và `setContent` đúng lifecycle. Dùng state/callback từ ViewModel, giữ thao tác điều hướng ở Fragment cũ.

**Tiêu chí:** chạy được trên Android Emulator và máy thật đại diện, không crash khi xoay/Back; UI XML cũ vẫn còn đúng.

### Giai đoạn C — Di chuyển danh sách hoặc biểu mẫu

Chuyển vùng RecyclerView sang `LazyColumn` hoặc dùng ComposeView trong ViewHolder nếu cần migration hàng-by-hàng; kiểm tra stable key, scroll, focus, accessibility, các state empty/loading/offline/error.

**Tiêu chí:** thao tác checkbox, lọc, nhập và lưu dữ liệu cho kết quả giống nghiệp vụ cũ; không tạo request/lưu lặp.

### Giai đoạn D — Giữ View cũ có chủ đích

Nếu còn custom View/SDK, dùng `AndroidView`/`AndroidViewBinding` với cleanup rõ. Không bắt ép một phần cứng hoặc SDK phức tạp chuyển sang Compose khi chưa có phương án kiểm thử tương đương.

**Tiêu chí:** listener/camera/sensor được dừng đúng; không có leak khi vào/ra màn hình nhiều lần.

### Giai đoạn E — Cân nhắc navigation mới

Chỉ khi phần lớn destination đã thành Compose và nhóm hiểu chi phí đổi nav graph/back stack/deep links, mới cân nhắc chuyển sang Compose Navigation. Có thể **tiếp tục dùng Fragment navigation lâu dài** nếu hệ thống hoạt động ổn định.

**Tiêu chí:** back/deep links, permission và nâng cấp từ bản app cũ đã qua kiểm thử; không làm mất state offline hoặc thay đổi đường vào ngoài dự kiến.

### Giai đoạn F — Thu hồi code cũ

Chỉ xóa XML layout, adapter, ViewHolder, dependency và test cũ khi phần thay thế đã được xác nhận trên build/thiết bị phù hợp. Tránh để cùng một hành động được xử lý bởi **hai UI song song** trong thời gian dài.

**Tiêu chí:** có kết quả hồi quy, không còn đường gọi cũ chưa được kiểm tra; thông số hiệu năng và accessibility được so sánh.

## 18. Kiểm thử interoperability trên Android

Cần kiểm tra **hành vi theo vòng đời**, không chỉ chụp một ảnh màn hình. Đặc biệt, Fragment có thể còn trên back stack trong khi view đã bị hủy, RecyclerView có thể detach/reuse row, và Compose có thể recomposition nhiều lần mà không biểu thị event người dùng mới.

### 18.1. Ma trận kiểm thử

| Mã | Điều kiện và thao tác | Kết quả mong đợi | Bằng chứng |
|---|---|---|---|
| **IVC-01** | Mở `TasksFragment` chứa header XML và Compose list | Cả hai phần hiển thị đúng, không trùng danh sách | Ảnh build, view hierarchy |
| **IVC-02** | Nhấn checkbox Compose cho `CV-101` | Repository được cập nhật một lần; header View và Compose nhận state mới | Log/mock repository, UI |
| **IVC-03** | XML nút lọc thay đổi điều kiện danh sách | Compose list hiển thị cùng bộ lọc, không giữ state cũ trái ý | UI test |
| **IVC-04** | Xoay màn hình 5 lần | Không crash, không giữ ComposeView/Fragment view cũ, không nhân đôi collector | Lifecycle logs, memory graph |
| **IVC-05** | Vào chi tiết rồi quay lại qua Fragment back stack | View được tạo lại phù hợp, không update binding cũ, danh sách đúng | Log onDestroyView, UI |
| **IVC-06** | Nhấn Home, đưa Activity/Fragment view xuống dưới STARTED | UI collector tạm dừng theo lifecycle; tác vụ nền độc lập vẫn đúng | Log collection, work info |
| **IVC-07** | Khôi phục app sau process death khi có dữ liệu đã lưu | Dữ liệu đọc lại từ repository, không chỉ từ `remember` | Persistence test |
| **IVC-08** | Nhúng `LegacyStatusView` và thay status nhiều lần | `factory` không khởi tạo lại mỗi update; View nhận giá trị mới | Bộ đếm factory/update |
| **IVC-09** | Rời màn hình có custom View/listener | Listener/observer giải phóng đúng, không giữ Activity cũ | Leak/memory instrumentation |
| **IVC-10** | Đổi item trong RecyclerView chứa ComposeView | Nội dung, checkbox, focus thuộc đúng ID, không rò state item cũ | RecyclerView test |
| **IVC-11** | Cuộn RecyclerView liên tục để gây pooling | Không tạo composition/bitmap không giới hạn; dùng đúng chiến lược pool | Profiler, log holder |
| **IVC-12** | Mở bàn phím trong Compose form nằm dưới header XML | TextField và nút Lưu không bị che, không double inset | Android Emulator + máy thật |
| **IVC-13** | TalkBack di chuyển từ View header sang Compose row rồi View button | Thứ tự focus, nhãn và trạng thái đúng; không duplicate element | Test accessibility |
| **IVC-14** | Mất mạng khi đang xem danh sách | Dữ liệu local còn; hiển thị pending sync thay vì mất mục | Offline integration |
| **IVC-15** | Nhấn Lưu rồi rời Fragment ngay | Không báo success sai, dữ liệu commit hoặc lỗi theo hợp đồng | Repository/test lifecycle |
| **IVC-16** | Đổi quyền ảnh hoặc hủy picker khi màn hình tái tạo | Không mở picker nhiều lần, không crash hoặc mất nháp | Permission/Activity Result test |
| **IVC-17** | Fragment/SDK cũ được nhúng trong Compose (nếu có) | Fragment lifecycle và back stack đúng; không tạo duplicate Fragment | Integration/navigation test |
| **IVC-18** | Chạy bản build release có SDK và theme thực | Không khác biệt nguy hiểm về theme/insets, permission, deep links | Thiết bị Android thật |
| **IVC-19** | Di chuyển từ bản app trước khi tích hợp | Dữ liệu/schema và pending sync giữ nguyên qua cập nhật | Upgrade test |
| **IVC-20** | Mở/đóng màn hình hybrid 10 lần và đo | Không tăng view/collector không được giải phóng; scroll ổn định | Memory/CPU profiling |

**Trạng thái báo cáo:** `PASS` (đã thực thi đúng), `FAIL` (đã thực thi sai), `BLOCKED` (thiếu thiết bị/điều kiện), `N/A` (ngoài phạm vi và có giải thích). Không dùng test trên emulator để khẳng định cảm biến, camera, hiệu năng, permission hoặc accessibility trên mọi điện thoại thật.

### 18.2. Ví dụ UI test ở phần Compose

Giả định dự án có `TaskListSection`, `TaskScreenState` như trên và dependency Compose UI Test:

```kotlin
class TaskListSectionTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun emptyStateShowsMessage() {
        rule.setContent {
            MaterialTheme {
                TaskListSection(
                    state = TaskScreenState(),
                    onToggle = { _, _ -> },
                    onOpen = {}
                )
            }
        }

        rule.onNodeWithText("Chưa có công việc")
            .assertIsDisplayed()
    }
}
```

Đây là test cho **một composable độc lập**, không chứng minh `ComposeView` được dispose khi Fragment view bị hủy. Cần thêm instrumentation test chạy **Fragment thật** và theo dõi lifecycle/observer trên Activity/Fragment host, cũng như test repository khi xoay và process death.

### 18.3. Ví dụ log để chứng minh không giữ owner cũ

Trong bản debug nội bộ, có thể ghi:

```text
Fragment view created: instance A, view owner 1
ComposeView setContent: 1 lần cho view owner 1
Collect STARTED: owner 1
Fragment onDestroyView: owner 1
Collect stopped / composition disposed: owner 1
Fragment view created: instance A hoặc B, view owner 2
ComposeView setContent: 1 lần cho view owner 2
Collect STARTED: owner 2
```

Đây là **chuỗi kỳ vọng để đối chiếu**, không phải log đã được công cụ ghi. Nếu đo thấy một view owner có nhiều collector trùng hoặc composition cũ vẫn tham chiếu ViewBinding đã bị hủy, cần rà soát lifecycle scope, `setContent`, strategy và đường giữ callback.

### 18.4. Biên bản test mẫu

```text
Case: IVC-04
App version/build: [điền thực tế]
Build variant: [devDebug/stagingRelease/...]
Device: [model Android, API level, emulator hay máy thật]
Fragment host: NavHostFragment
State source: TasksViewModel -> Room repository
Test data: CV-101, CV-102, CV-103
Steps:
  1. Mở TasksFragment hybrid.
  2. Xoay màn hình 5 lần.
  3. Kiểm tra header XML, Compose list, checkbox.
  4. Quan sát số collector/view instance còn sống.
Expected: dữ liệu đúng, view owner cũ giải phóng, không collector trùng.
Actual: [điền]
Result: PASS / FAIL / BLOCKED / N/A
Evidence: [ảnh/log/Memory Profiler đã ẩn thông tin nhạy cảm]
```

## 19. Lỗi phổ biến khi tích hợp và cách truy nguyên

| Triệu chứng | Nguyên nhân khả dĩ | Điều chỉnh đúng trọng tâm |
|---|---|---|
| Compose hiển thị trống trong Fragment | Chưa gọi `setContent`, view chưa attach, thiếu theme/owner, state không được phát | Kiểm tra view tree, lifecycle, log và trạng thái |
| Crash khi Fragment ở back stack | Collector/binding còn dùng view cũ hoặc composition dispose sai | Dùng view lifecycle, `DisposeOnViewTreeLifecycleDestroyed`, hủy binding |
| UI cập nhật lặp, request gửi nhiều lần | Gọi `setContent` hoặc fetch bên trong mỗi lần state đổi/render | Chỉ setContent một lần; data flow owner rõ |
| Xoay màn hình mất công việc đã tạo | Chỉ giữ dữ liệu ở `remember`/View instance | Persist vào repository; ViewModel chỉ giữ screen state |
| RecyclerView row nhầm state | Dùng index làm identity, ViewHolder tái dùng không reset state | Stable business ID, `key(id)`, reset item đúng |
| RecyclerView giật do nhiều ComposeView | Quá nhiều composition/rebind và ảnh decode | Đo pooling, giảm chi phí row, cân nhắc LazyColumn |
| View cũ không cập nhật theo Compose | View và Compose dùng hai bản state độc lập | Một StateFlow/owner và callback sự kiện một chiều |
| View cũ phát event lặp | Listener được đăng ký lại trong `update` không tháo | Đăng ký một lần ở factory hoặc thay/tháo đúng contract |
| EditText nhảy cursor | `setText` trên mỗi `AndroidView.update` | So sánh trước khi cập nhật, giữ selection và nguồn event |
| Camera/map/audio vẫn chạy khi rời màn hình | Chỉ xử lý `onRelease` mà bỏ qua background/STOPPED | Pause/stop theo lifecycle, release khi owner hết |
| Mở chi tiết hai lần | XML observer và Compose effect cùng điều hướng | Chỉ một navigation owner; event tiêu thụ đúng một lần |
| Bàn phím che nút Lưu | Insets xử lý hai lần hoặc ComposeView thiếu ràng buộc | Thống nhất owner insets, layout bounded, test IME |
| TalkBack đọc phần tử trùng | Cả UI XML cũ và Compose mới cùng hiển thị/có semantics | Loại phần UI cũ đã thay, review accessibility tree |
| Mất ảnh offline sau thay UI | Xóa nhầm nguồn dữ liệu khi dọn UI/cache | Phân biệt dữ liệu bền vững và thumbnail cache |
| App release khác debug | Variant/dependency/theme/permission/manifest khác nhau | Test đúng release artifact và environment |

## 20. Bài thực hành: chuyển màn hình XML sang hybrid một cách an toàn

### Đề bài

Dự án có màn hình `TasksFragment` viết bằng XML gồm header và RecyclerView. Dữ liệu lấy từ repository local với ba bản ghi `CV-101`, `CV-102` và `CV-103` như trên. ViewModel cung cấp `StateFlow<TaskScreenState>`; thao tác đánh dấu hoàn thành phải lưu offline. `TaskDetailFragment` và navigation graph cũ phải tiếp tục hoạt động. Nhóm muốn thay **chỉ danh sách** sang Jetpack Compose và giữ một `LegacyStatusView` trên màn hình khác.

**Yêu cầu thực hiện:**

1. Vẽ sơ đồ owner: `MainActivity`, `NavHostFragment`, `TasksFragment`, `ComposeView`, ViewModel, repository và worker đồng bộ nếu có.
2. Thay vùng RecyclerView bằng `ComposeView` trong XML, đặt chiều cao có giới hạn và ID ổn định.
3. Trong `onViewCreated`, dùng `DisposeOnViewTreeLifecycleDestroyed` rồi `setContent` một lần; trong composable, thu thập state theo lifecycle.
4. Dùng cùng ViewModel để cập nhật header XML và danh sách Compose; triển khai `onToggle` gọi repository, không sửa UI trực tiếp.
5. Giữ điều hướng Fragment: `onOpen(id)` gửi một event được xử lý ở Fragment/nav owner; không tạo Compose NavHost mới chỉ vì một vùng UI.
6. Giữ một View cũ bằng `AndroidView`; mô tả `factory`, `update`, listener và điểm giải phóng. Nếu dùng RecyclerView ComposeView từng hàng, giải thích pooling và item key.
7. Thực hiện ít nhất `IVC-01`, `IVC-02`, `IVC-04`, `IVC-05`, `IVC-08`, `IVC-09`, `IVC-12`, `IVC-14` trong phạm vi chức năng thực sự có. Ca không thể chạy phải đánh dấu `BLOCKED` thay vì tự đoán.
8. Ghi sự khác biệt giữa build debug và release, thử nâng cấp từ bản trước, và đo một vòng mở/đóng màn hình nhiều lần để tìm leak.
9. Nộp bảng expected/actual có build, OS, thiết bị, số collector hoặc tham chiếu còn sống và bằng chứng đã loại dữ liệu riêng tư.

### Bảng tự đối chiếu kiến trúc

| Thành phần | Owner nên dùng | Điều không nên làm |
|---|---|---|
| `ComposeView` trong Fragment | Fragment **view lifecycle** | Giữ composition đến Fragment instance bị hủy |
| ViewBinding/TextView | Fragment view | Giữ binding qua `onDestroyView` |
| Danh sách công việc | ViewModel + repository | Compose và XML tự giữ hai danh sách độc lập |
| Event checkbox | Callback → ViewModel/use case | Sửa trạng thái cục bộ mà không lưu |
| Navigation | NavController/Fragment owner hiện có | Hai hệ navigation cùng xử lý Back thiếu hợp đồng |
| View custom SDK | Owner màn hình và API pause/release | Mở camera/listener mãi sau khi rời UI |
| Đồng bộ pending | Repository + WorkManager khi có nghiệp vụ | Hủy sync khi `ComposeView` bị dispose |
| Vị trí cuộn và focus | UI state/navigation theo chính sách | Tin `remember` là kho dữ liệu bền vững |

### Checklist nộp bài

- [ ] Xác định đúng nơi tích hợp: Compose trong Fragment bằng `ComposeView`; View cũ trong Compose bằng `AndroidView` khi cần.
- [ ] `setViewCompositionStrategy` phù hợp owner, `setContent` không bị gọi lại mỗi lần state đổi.
- [ ] Đã thử rotation/back stack và xác nhận không cập nhật ViewBinding đã hủy.
- [ ] View và Compose dùng cùng nguồn state, có event một chiều về owner.
- [ ] Danh sách có ID/key ổn định, không nhầm checkbox/scroll khi lọc hoặc tái dùng ViewHolder.
- [ ] Các View nhúng có lifecycle cho listener/camera/sensor/timer và không rò Activity.
- [ ] Navigation, deep link và hệ thống Back cũ vẫn hoạt động.
- [ ] Bàn phím, insets, TalkBack và cỡ chữ lớn đã được xem xét.
- [ ] Dữ liệu đã lưu offline và hàng đợi đồng bộ không phụ thuộc vào composition.
- [ ] Có báo cáo expected/actual trên artifact thật; không đánh dấu PASS cho ca chưa thực thi.

### Câu hỏi tự kiểm tra

1. Vì sao `ComposeView` trong Fragment thường nên dùng `DisposeOnViewTreeLifecycleDestroyed` thay vì coi `Fragment.onDestroy` là điểm kết thúc UI?
2. Khi XML header và Compose list cùng quan sát `StateFlow`, có cần hai repository độc lập không? Làm thế nào tránh event lưu bị gọi hai lần?
3. Vì sao không nên gọi `setContent` mới mỗi lần `StateFlow` phát giá trị?
4. `AndroidView.factory` và `AndroidView.update` khác nhau thế nào? Một View tự giữ camera/listener cần dừng ở những thời điểm nào?
5. Vì sao ComposeView trong `RecyclerView` phải quan tâm pooling, khác với ComposeView trong Fragment root?
6. Nếu một Fragment được nhúng trong Compose, tại sao không tự tạo Fragment transaction ở mỗi lần `body` chạy?
7. Khi XOAY máy hoặc hệ thống kết thúc process, `rememberSaveable` và ViewModel có thay thế việc ghi Room thành công không?
8. Nếu màn hình hybrid bị che bởi bàn phím, đâu là các điểm cần rà soát giữa XML WindowInsets, Compose `imePadding` và scroll owner?
9. Vì sao chỉ chạy thử trên emulator chưa đủ để kết luận một custom View camera/map và các quyền liên quan hoạt động đúng trên thiết bị thật?

**Kết luận:** tích hợp Jetpack Compose với Android Views và Fragment là một **chiến lược chuyển đổi từng phần**, không nhất thiết là bước viết lại toàn bộ ứng dụng. Phần khó không phải dựng một `ComposeView` mà là giữ **đúng owner của composition, state và tài nguyên**, truyền event một chiều, bảo toàn Fragment navigation và dữ liệu offline, rồi kiểm thử các ranh giới khi xoay màn hình, back stack, pooling, quyền và tác vụ nền. Khi các hợp đồng đó rõ ràng, nhóm có thể thay UI từng phần với rủi ro kiểm soát được.
