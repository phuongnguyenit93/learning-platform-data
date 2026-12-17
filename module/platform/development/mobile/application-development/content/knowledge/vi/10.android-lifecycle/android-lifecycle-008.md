# Hủy tác vụ hoặc giải phóng tài nguyên khi owner hết vòng đời

Ứng dụng Android không phải một chương trình chạy thẳng từ đầu đến cuối. Người dùng xoay màn hình, chuyển sang ứng dụng khác, điều hướng qua lại, khóa điện thoại; hệ thống có thể dừng hiển thị hoặc kết thúc tiến trình để thu hồi tài nguyên. Trong mỗi trường hợp, **một đối tượng đang sở hữu giao diện hoặc công việc có thể kết thúc trước khi tác vụ bất đồng bộ trả kết quả**.

Nếu không xử lý đúng, ứng dụng dễ gặp các lỗi: coroutine cập nhật một `View` đã bị hủy; cảm biến/camera tiếp tục hoạt động sau khi rời màn hình; `BroadcastReceiver` bị đăng ký lặp; callback giữ tham chiếu `Activity` gây rò rỉ bộ nhớ; tác vụ ghi dữ liệu bị hủy ở sai thời điểm; hoặc công việc đồng bộ chỉ sống theo màn hình nên biến mất khi người dùng nhấn Back.

Bài thuộc chương **Vòng đời Android** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Toàn mô-đun hướng đến thiết kế, kiểm thử, phát hành ứng dụng Android/iOS với SDK gốc, quyền, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng. Chủ đề hiện tại giải quyết một nguyên tắc xuyên suốt: **tài nguyên phải có owner rõ ràng; tác vụ chỉ sống lâu bằng vòng đời mà yêu cầu nghiệp vụ cho phép**. API cụ thể dưới đây áp dụng cho Android; iOS có các ranh giới vòng đời và cơ chế quản lý công việc khác.

## 1. Mục tiêu và bài toán xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt **vòng đời Activity**, **vòng đời Fragment**, **vòng đời view của Fragment**, **vòng đời ViewModel** và **vòng đời composition của Jetpack Compose**.
2. Quyết định công việc nào phải **hủy khi màn hình biến mất**, công việc nào tiếp tục qua thay đổi cấu hình và công việc nào cần cơ chế độc lập với UI.
3. Dùng `lifecycleScope`, `viewLifecycleOwner.lifecycleScope`, `repeatOnLifecycle` và `viewModelScope` đúng phạm vi.
4. Giải phóng listener, sensor, callback, observer, camera, media player và các tài nguyên được đăng ký hoặc mở theo vòng đời.
5. Phân biệt **hủy coroutine** với **dừng I/O chặn** và **hoàn tất dữ liệu đã lưu**; không coi `onDestroy()` là nơi chắc chắn được gọi trước khi tiến trình biến mất.
6. Viết và kiểm thử các kịch bản điều hướng, xoay màn hình, background, process death, offline và quyền bị thu hồi.

### Ứng dụng mẫu: Nhật ký công việc

Ứng dụng có một màn hình **Danh sách công việc**:

- Quan sát danh sách công việc từ repository có kho lưu cục bộ.
- Tải thêm một số thông tin không quan trọng khi có mạng.
- Người dùng mở một công việc để sửa, có thể rời màn hình giữa lúc dữ liệu đang được tải.
- Một màn hình tùy chọn hiển thị cảm biến chuyển động để minh họa việc đăng ký/hủy listener.
- Khi có kết nối, hệ thống có thể đồng bộ những bản ghi đã lưu ngoại tuyến, nhưng việc đồng bộ không được phụ thuộc vào việc màn hình danh sách còn hiển thị.

Bài toán không chỉ là “gọi `cancel()` ở đâu?”. Ta cần chỉ ra **ai sở hữu**, **khi nào quyền sở hữu kết thúc**, **hủy hay tạm dừng**, **tài nguyên nào phải giải phóng** và **dữ liệu nào phải được bảo toàn**.

## 2. Hiểu đúng “owner” và ranh giới vòng đời

**Owner** là thành phần chịu trách nhiệm tạo, theo dõi và kết thúc một công việc hoặc tài nguyên. Nhiều loại owner cùng tồn tại nhưng không kết thúc tại cùng thời điểm.

| Owner | Thời điểm còn phù hợp | Khi không còn phù hợp | Ví dụ |
|---|---|---|---|
| **View của Fragment** | Từ khi view được tạo đến khi view bị hủy | `onDestroyView()` / view lifecycle `DESTROYED` | View binding, observer cập nhật TextView, listener phụ thuộc view |
| **Fragment instance** | Khi Fragment tồn tại, kể cả có thể không còn view | Fragment bị hủy thực sự | Trạng thái gắn với Fragment, không nên giữ binding cũ |
| **Activity instance** | Cho đến khi Activity instance bị hủy | `onDestroy()` khi có callback; rotation có thể tạo instance mới | Listener/đối tượng UI gắn trực tiếp Activity |
| **ViewModel** | Trong phạm vi `ViewModelStoreOwner` mà nó được lấy từ | ViewModel được `clear` khi owner không còn cần nó | Trạng thái màn hình, thao tác dữ liệu qua xoay |
| **Compose composition / effect** | Khi đoạn UI còn trong composition và key của effect không đổi | Composition bị tháo hoặc key thay đổi | `LaunchedEffect`, `DisposableEffect` |
| **Application/repository** | Phạm vi quá trình chạy ứng dụng và tài nguyên dùng chung do app quản lý | Theo chiến lược đóng của hạ tầng | Database dùng chung, client mạng, cache |
| **WorkManager work** | Theo trạng thái yêu cầu công việc bền vững, không theo một màn hình | Hoàn tất, bị hủy hoặc bị hệ thống ngừng theo chính sách | Đồng bộ nền có ràng buộc mạng |

**Phân biệt quan trọng:** một `Activity` có thể bị hủy rồi tạo lại do **thay đổi cấu hình**; `ViewModel` gắn với Activity đó thường được giữ qua quá trình tạo lại trong phạm vi hợp lệ. Nhưng **ViewModel không sống qua việc tiến trình bị hệ thống kết thúc** và không phải nơi cất dữ liệu bền vững. Fragment có **view lifecycle riêng**: view có thể bị hủy khi Fragment còn trên back stack.

### Ba loại nhu cầu thay vì một lệnh hủy chung

| Công việc | Phạm vi mong muốn | Cách tổ chức phù hợp |
|---|---|---|
| Vẽ dữ liệu lên màn hình | Chỉ khi UI có thể nhận cập nhật | `repeatOnLifecycle(STARTED)` hoặc cơ chế quan sát lifecycle-aware |
| Nghe cảm biến/camera phục vụ màn hình | Chỉ khi màn hình đang hoạt động theo chính sách | Đăng ký ở `onStart`/`onResume`, tháo ở `onStop`/`onPause` tương ứng |
| Tính toán/call repository cho màn hình, cần sống qua rotation | Trong vòng đời ViewModel | `viewModelScope`, không nắm tham chiếu View |
| Hiệu ứng chỉ dùng trong một composable | Trong composition/key cụ thể | `LaunchedEffect`, `DisposableEffect` |
| Ghi dữ liệu cục bộ quan trọng | Phải hoàn tất theo hợp đồng nghiệp vụ; không trì hoãn đến lúc đóng UI | Repository + transaction, trạng thái lỗi và chiến lược bền vững |
| Đồng bộ offline có thể đợi và cần tiếp tục sau khi đóng màn hình | Độc lập với vòng đời màn hình | WorkManager và kho trạng thái bền vững |

**Hủy** tác vụ không đồng nghĩa **xóa kết quả đã lưu**, và **đóng UI** không đồng nghĩa **ngừng tất cả hoạt động của ứng dụng**.

## 3. Vòng đời Android: sự kiện nào thực sự xảy ra?

### 3.1. Activity: `onStart`, `onResume`, `onStop`, `onDestroy`

Một chuỗi phổ biến lúc mở lần đầu:

```text
onCreate -> onStart -> onResume
         (Activity ở foreground và nhận tương tác)
onPause -> onStop
         (Activity không còn hiển thị)
onRestart -> onStart -> onResume
         (quay lại sau khi bị stop)
onPause -> onStop -> onDestroy
         (có thể xảy ra khi finish hoặc tạo lại do cấu hình)
```

Không coi đây là **mọi chuỗi callback luôn được bảo đảm**. Hệ thống có thể chấm dứt **process** khi app ở nền mà không gọi thêm `onDestroy()`; thời điểm `onPause()`, `onStop()` và khả năng UI còn thấy một phần cũng phụ thuộc multi-window, Picture-in-Picture và phiên bản Android. Chọn callback theo **thực tế cần tài nguyên khi nào**, không chỉ theo thói quen.

- `STARTED`: thích hợp cho nhiều luồng quan sát trạng thái UI khi thành phần đang hiển thị.
- `RESUMED`: cân nhắc cho tài nguyên cần tương tác foreground hoặc quyền sở hữu tập trung; có thể khác `STARTED` trong multi-window.
- `STOPPED`: thường là lúc dừng camera/sensor hoặc ngừng việc hiển thị cần cập nhật liên tục.
- `DESTROYED`: kết thúc scope/owner tương ứng khi callback vòng đời được thực thi, nhưng **không phải chốt bảo đảm lưu dữ liệu khi process chết**.

### 3.2. Fragment: view kết thúc trước Fragment

Với Fragment dùng `ViewBinding`, một lỗi quen thuộc:

```kotlin
// PHẢN VÍ DỤ: scope của Fragment có thể sống lâu hơn view của nó.
lifecycleScope.launch {
    repository.observeTasks().collect { tasks ->
        binding.taskCount.text = tasks.size.toString()
    }
}
```

Nếu Fragment ở back stack và `onDestroyView()` đã xảy ra, scope gắn với **Fragment lifecycle** có thể vẫn còn sống, trong khi `binding` đang trỏ tới view cũ hoặc đã bị đặt `null`. Đây không chỉ là nguy cơ crash; việc giữ `binding` có thể giữ nguyên cây view và `Context` không còn cần thiết.

**Đối với cập nhật view trong Fragment, ưu tiên `viewLifecycleOwner.lifecycleScope` và theo dõi STARTED/STOPPED của view lifecycle.** ViewModel, ngược lại, có thể tiếp tục nắm trạng thái dữ liệu qua lúc view bị tạo lại.

### 3.3. Rotation, back navigation, background và process death

| Sự kiện | View/Activity | ViewModel | Tác vụ UI nên ra sao? |
|---|---|---|---|
| Xoay màn hình dẫn đến tạo lại Activity | View và Activity instance cũ bị hủy, instance mới tạo | ViewModel thường được giữ nếu owner tương ứng vẫn hợp lệ | Collector của view cũ hủy; view mới đăng ký lại, không nhân đôi |
| Fragment bị đưa vào back stack | View cũ có thể bị hủy, Fragment còn | ViewModel gắn với Fragment/nav scope có thể còn | Không cập nhật view cũ; trạng thái data vẫn có thể được giữ |
| Người dùng nhấn Home | Activity có thể STOPPED, view chưa hủy | ViewModel thường vẫn tồn tại trong process | Dừng collector chỉ để vẽ UI; công việc khác tùy yêu cầu |
| Người dùng thực sự đóng màn hình/owner bị loại bỏ | Owner bị DESTROYED theo chu kỳ bình thường | ViewModel được clear khi đúng phạm vi kết thúc | Hủy job UI và job ViewModel tương ứng |
| Hệ thống kết thúc process khi app ở nền | Không có bảo đảm `onDestroy`/callback dọn cuối | Đối tượng trong bộ nhớ biến mất | Dữ liệu phải được ghi trước; dùng lưu trữ/WorkManager khi cần |

Vì thế, không dùng `onDestroy()` để thực hiện một lần lưu cuối cùng bắt buộc. **Lưu sớm ở thao tác nghiệp vụ**, dùng `SavedStateHandle`/`onSaveInstanceState` cho lượng trạng thái giao diện nhỏ phù hợp và kho lưu bền vững cho dữ liệu nghiệp vụ.

## 4. Kotlin Coroutines: vòng đời của một `Job`

Coroutine có quan hệ cha–con trong **structured concurrency**: tác vụ con nằm trong scope của owner sẽ được hủy khi scope bị hủy. Với các thư viện AndroidX Lifecycle và ViewModel, có những scope định nghĩa sẵn.

```mermaid
flowchart TD
    A["Activity/Fragment lifecycleScope"] --> B["Job của lifecycle owner"]
    C["Fragment viewLifecycleOwner.lifecycleScope"] --> D["Job của vòng đời View"]
    E["ViewModel viewModelScope"] --> F["Job nghiệp vụ gắn ViewModel"]
    G["Compose composition"] --> H["LaunchedEffect / rememberCoroutineScope job"]
    I["WorkManager"] --> J["Yêu cầu nền độc lập với UI"]
```

Sơ đồ minh họa **quan hệ vòng đời**, không có nghĩa tất cả Job đều là con cùng một cha. Đặc biệt, `viewModelScope` và `lifecycleScope` của view **khác phạm vi**. `WorkManager` có cơ chế quản lý công việc của riêng nó, không phải một coroutine được thừa kế từ `Activity`.

### 4.1. `lifecycleScope` hủy lúc owner bị `DESTROYED`

```kotlin
lifecycleScope.launch {
    // Job này thuộc Activity hoặc Fragment (tùy nơi gọi).
    doSmallUiRelatedWork()
}
```

Khi owner lifecycle `DESTROYED`, scope được hủy và các coroutine con nhận yêu cầu cancellation. Nhưng nếu Activity chỉ `STOPPED`, scope vẫn còn. Vì vậy **`lifecycleScope.launch { flow.collect { ... } }` đơn thuần không tự ngừng collect khi màn hình chỉ dừng hiển thị**.

### 4.2. `repeatOnLifecycle`: tự bắt đầu lại khi đủ trạng thái

```kotlin
// Trong Fragment.onViewCreated(...)
val owner = viewLifecycleOwner
owner.lifecycleScope.launch {
    owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            binding.statusText.text = state.message
        }
    }
}
```

Đoạn minh họa giả định Fragment có `binding.statusText`, `viewModel.uiState` là `Flow` hoặc `StateFlow` và các import AndroidX/coroutines phù hợp.

**Cách hoạt động:**

1. Khi view lifecycle đạt ít nhất `STARTED`, `repeatOnLifecycle` chạy block.
2. Khi rơi xuống dưới `STARTED`, **block đang chạy bị hủy**.
3. Khi trở lại `STARTED`, block **được khởi chạy lại**, thường nhận trạng thái mới nhất nếu nguồn là `StateFlow`.
4. Khi view lifecycle `DESTROYED`, scope của view kết thúc, không còn đăng ký collect cho view cũ.

Từ “repeat” rất quan trọng: nếu đặt một request ghi tiền, tạo bản ghi hoặc thao tác không idempotent **bên trong block**, nó có thể chạy lại mỗi lần màn hình trở về foreground. Hãy giữ nơi này cho **quan sát** và tài nguyên phải được quản lý theo trạng thái; đặt side effect nghiệp vụ ở ViewModel/use case có cơ chế chống lặp rõ ràng.

### 4.3. Đừng dùng `launchWhenStarted` để thay `repeatOnLifecycle`

Các biến thể `launchWhenStarted`/`launchWhenResumed` trong hướng dẫn Android hiện đại đã nhường chỗ cho cơ chế `repeatOnLifecycle` trong nhiều trường hợp thu thập luồng dữ liệu. Lý do cốt lõi: chỉ **tạm treo** một coroutine khi UI không hoạt động có thể để upstream vẫn chạy và tiêu thụ tài nguyên; `repeatOnLifecycle` hủy và khởi chạy lại block theo trạng thái, thích hợp hơn khi quan sát luồng UI.

Với nhiều `Flow` độc lập, có thể chạy các `launch` con **bên trong cùng block repeat** để tất cả cùng dừng/khởi động theo trạng thái; không chạy hàng loạt `collect` tuần tự vì collector đầu tiên có thể không bao giờ kết thúc.

## 5. Fragment view: ví dụ đầy đủ về thu thập trạng thái

Giả sử một ViewModel cung cấp `StateFlow<TaskUiState>`. Tại Fragment, chỉ giữ binding khi view tồn tại:

```kotlin
class TasksFragment : Fragment() {
    private var _binding: FragmentTasksBinding? = null
    private val binding get() = requireNotNull(_binding)
    private val viewModel: TasksViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        _binding = FragmentTasksBinding.inflate(inflater, container, false)
        return binding.root
    }

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)
        val owner = viewLifecycleOwner
        owner.lifecycleScope.launch {
            owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.uiState.collect { state ->
                    binding.statusText.text = state.message
                }
            }
        }
    }

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }
}
```

Đây là mẫu cấu trúc; để chạy cần layout sinh `FragmentTasksBinding`, `TasksViewModel`, phụ thuộc `androidx.fragment`, `androidx.lifecycle`, `kotlinx.coroutines`, import và cấu hình ViewBinding phù hợp. Mục tiêu không phải thay toàn bộ app bằng một Fragment mà là chỉ rõ **`viewLifecycleOwner` thay vì `Fragment.lifecycle`** khi cập nhật view.

**Sai lầm thường thấy:**

- Dùng `fragment.lifecycleScope` rồi giữ tham chiếu `binding` qua `onDestroyView`.
- Gọi `collect` trong mỗi `onStart` mà không quản lý job, dẫn đến nhiều collectors song song.
- Chỉ hủy trong `onDestroy` của Fragment dù view đã bị hủy trước.
- Cho `binding`, `TextView` hoặc `Activity` vào ViewModel/singleton để “giữ màn hình”.
- Khi quay lại Fragment, tạo request mạng mới chỉ vì collector bị restart; cần tách luồng quan sát trạng thái và logic fetch có chủ đích.

## 6. ViewModel: giữ trạng thái qua rotation nhưng không giữ View

ViewModel phù hợp với **trạng thái màn hình và các thao tác dữ liệu mà việc tạo lại view không nên làm mất**. Một `viewModelScope` thường được hủy khi ViewModel được clear; nó **không bị hủy chỉ vì view của Fragment bị hủy** nếu ViewModel còn được giữ trong scope của owner.

### 6.1. Ví dụ `StateFlow` và repository

```kotlin
data class TaskUiState(
    val message: String = "Đang tải...",
    val loading: Boolean = true
)

interface TaskRepository {
    fun observeTitles(): Flow<List<String>>
    suspend fun getTitle(id: String): String
    suspend fun saveTitle(title: String)
}

class TasksViewModel(
    private val repository: TaskRepository
) : ViewModel() {

    val uiState: StateFlow<TaskUiState> =
        repository.observeTitles()
            .map { titles ->
                TaskUiState(
                    message = "Có " + titles.size + " công việc",
                    loading = false
                )
            }
            .catch { error ->
                if (error is CancellationException) throw error
                emit(TaskUiState(message = "Không đọc được danh sách", loading = false))
            }
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                TaskUiState()
            )

    fun addTask(title: String) {
        viewModelScope.launch {
            repository.saveTitle(title)
        }
    }
}
```

Ví dụ cần các import `ViewModel`, `viewModelScope`, `Flow`, `StateFlow`, `CancellationException`, toán tử Flow, `launch`, và factory/DI để tạo `TasksViewModel(repository)`. Đoạn này mô tả ranh giới trách nhiệm, **chưa xử lý đầy đủ trạng thái đang lưu và lỗi ghi**. Trong sản phẩm thật, `addTask` phải phản ánh thành công/thất bại, tránh gửi trùng và xử lý khôi phục.

`SharingStarted.WhileSubscribed(5_000)` là một **chính sách chia sẻ** minh họa: upstream có thể dừng khi không còn người quan sát sau khoảng đệm và hoạt động lại khi có subscriber. Nó không biến `StateFlow` thành kho lưu dữ liệu. Repository phải xác định dữ liệu thật nằm ở đâu và có còn sau process death không.

### 6.2. Khi nào không dùng `viewModelScope`?

Không đưa công việc **bắt buộc phải hoàn tất dù người dùng rời hẳn màn hình và hệ thống kết thúc ứng dụng** vào ViewModel như một cơ chế bền vững duy nhất. Ví dụ:

- Việc đồng bộ bản ghi đã lưu offline lên server có thể bị hủy khi người dùng điều hướng và ViewModel được clear.
- Upload ảnh lớn cần có trạng thái công việc bền vững và chính sách retry thay vì chỉ giữ Job trong ViewModel.
- Đặt lịch nhắc việc dài hạn không nên phụ thuộc một màn hình sống trong bộ nhớ.

Trong các tình huống đó, dùng repository lưu trạng thái yêu cầu và cơ chế lập lịch phù hợp như **WorkManager** cho công việc trì hoãn có thể đảm bảo thực thi theo điều kiện của hệ thống, hoặc API khác được Android quy định cho từng loại công việc. Không giả định WorkManager thực thi **tức thì hoặc chính xác từng giây**.

### 6.3. Không giữ `Activity`/binding trong ViewModel

ViewModel có thể sống lâu hơn Activity instance được tạo lại. Nếu ViewModel giữ `Activity`, `Fragment`, ViewBinding hoặc callback lambda vô tình capture View, đối tượng cũ có thể không được GC. Truyền **giá trị nghiệp vụ**, interface repository và `applicationContext` khi thực sự cần hạ tầng có vòng đời app; tránh truyền tham chiếu UI. Nếu cần thao tác điều hướng, mô hình hóa sự kiện/hành động ở tầng UI với cách tiêu thụ rõ ràng.

## 7. Hủy coroutine: hiểu cancellation và giới hạn

Trong Kotlin Coroutines, `Job.cancel()` **gửi yêu cầu hủy**, còn coroutine thường phải đi qua điểm có khả năng hủy hoặc chủ động kiểm tra trạng thái để dừng. `delay`, nhiều API suspend có hỗ trợ cancellation; nhưng một lời gọi Java hoặc SDK đồng bộ đang chặn có thể **không dừng ngay** chỉ vì coroutine bị cancel.

```kotlin
val job = lifecycleScope.launch {
    try {
        val result = withContext(Dispatchers.IO) {
            legacyStore.loadBlocking()
        }
        showResult(result)
    } catch (cancelled: CancellationException) {
        throw cancelled  // giữ ngữ nghĩa hủy
    } catch (error: Exception) {
        showError(error)
    } finally {
        releaseSmallResourceIfOwned()
    }
}

// Khi owner hoặc thao tác người dùng không còn cần:
job.cancel()
```

**Điều kiện khi áp dụng:** đoạn này minh họa logic trong thành phần sở hữu UI; `showResult`/`showError` phải chỉ cập nhật view khi còn hợp lệ; `releaseSmallResourceIfOwned` chỉ đóng tài nguyên **mà job thực sự sở hữu**, không đóng database dùng chung. Nếu `legacyStore.loadBlocking()` không hỗ trợ ngắt/hủy, cần cơ chế hủy riêng của thư viện hoặc chính sách giới hạn thời gian. Việc chuyển sang `Dispatchers.IO` giúp tránh chặn main thread, **không bảo đảm tác vụ blocking dừng lập tức**.

### Quy tắc quan trọng

1. **Không nuốt `CancellationException` trong `catch (Exception)`.** Nếu cần log, ghi tối thiểu và ném lại; không đổi một cancellation thành lỗi “mất mạng”.
2. **Dọn trong `finally` hoặc `use`** các tài nguyên có owner rõ. Tránh I/O kéo dài hay chặn main thread trong cleanup.
3. **Không dùng `GlobalScope` để lẩn tránh vòng đời.** Nó làm khó hủy, theo dõi lỗi và thu hồi tài nguyên.
4. **Không dùng `runBlocking` trong callbacks UI.** Nó chặn thread gọi, có thể tạo ANR.
5. **Nếu công việc có side effect, cần idempotency.** Cancellation có thể đến **sau khi** repository đã ghi xong nhưng **trước khi** UI nhận thông báo thành công; bấm lại không được tạo bản ghi trùng một cách mù quáng.
6. **Không đồng nhất cancellation với rollback.** Database transaction có semantics riêng; HTTP request bị hủy phía client không chứng minh server chưa xử lý.

### Hủy thủ công theo phiên thao tác

Nếu màn hình có ô tìm kiếm và mỗi lần gõ nên bỏ kết quả cũ, có thể giữ một `Job?` trong ViewModel rồi `cancel()` khi query thay đổi, hoặc dùng `Flow.debounce` và `flatMapLatest` với repository có cancellation semantics phù hợp. Nhưng **đó là hủy theo phiên tác vụ**, không phải thay thế scope gắn vòng đời.

## 8. Giải phóng tài nguyên: đăng ký và tháo theo đúng cặp

Một số thứ không tự biến mất khi coroutine bị hủy: listener được đăng ký với SDK, `SensorManager`, `LocationManager`, camera session, media player, socket, `BroadcastReceiver` đăng ký động, `ContentObserver` hoặc subscription API callback. Nếu API yêu cầu `register/unregister`, `open/close` hay `start/stop`, **phải giữ các thao tác thành một cặp rõ ràng**.

| Tài nguyên | Thời điểm bắt đầu thường phù hợp | Thời điểm giải phóng | Lưu ý |
|---|---|---|---|
| Listener chỉ dùng cho view | View ở trạng thái đủ điều kiện (`STARTED` hoặc `RESUMED`) | Khi view xuống dưới trạng thái cần thiết | Không giữ callback của view cũ |
| Cảm biến chuyển động hiển thị trực tiếp | `onStart` hoặc `onResume` tùy trải nghiệm | `onStop` hoặc `onPause` tương ứng | Tiết kiệm pin, tránh phát dữ liệu khi không dùng |
| Camera preview | Khi màn hình cần camera và đã đủ quyền | Khi camera UI dừng hoặc bị đóng | Xử lý quyền, tài nguyên độc quyền, camera bị app khác dùng |
| `BroadcastReceiver` đăng ký động | Khi cần nhận broadcast | `unregisterReceiver` đúng cùng owner | Phân biệt receiver đăng ký runtime với receiver ở manifest |
| `ContentObserver`/callbackFlow | Khi có collector/consumer cần | `unregister` qua `awaitClose` hoặc cleanup | Đảm bảo dừng khi consumer bị hủy |
| Media player/audio focus | Khi bắt đầu nhu cầu phát, theo loại playback | Pause/stop/release theo lifecycle và yêu cầu sản phẩm | Playback nền hợp lệ có thể cần owner khác UI |
| Camera/location connection | Khi feature active, có quyền hợp lệ | Theo lifecycle/permission hoặc lỗi | Đừng giả định permission không thể bị thu hồi |
| Database/repository dùng chung | App tạo và dùng nhiều màn hình | Theo owner của hạ tầng dùng chung | Không đóng khi một Fragment bị hủy |
| File/stream/socket sở hữu ngắn hạn | Khi thao tác mở tài nguyên | `use`/`close` ngay sau thao tác | Không trì hoãn đến `onDestroy` |

### 8.1. Ví dụ `DefaultLifecycleObserver` cho cảm biến

Một đối tượng quản lý sensor có thể gắn với **vòng đời view của Fragment**, không phải với một singleton toàn ứng dụng:

```kotlin
class MotionSensorLease(
    private val manager: SensorManager,
    private val sensor: Sensor,
    private val listener: SensorEventListener
) : DefaultLifecycleObserver {
    private var registered = false

    override fun onStart(owner: LifecycleOwner) {
        if (!registered) {
            registered = manager.registerListener(
                listener,
                sensor,
                SensorManager.SENSOR_DELAY_NORMAL
            )
        }
    }

    override fun onStop(owner: LifecycleOwner) {
        release()
    }

    override fun onDestroy(owner: LifecycleOwner) {
        release()
    }

    private fun release() {
        if (registered) manager.unregisterListener(listener)
        registered = false
    }
}
```

Áp dụng khi view đã tạo:

```kotlin
val manager = requireContext()
    .getSystemService(Context.SENSOR_SERVICE) as SensorManager
val sensor = manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)

if (sensor != null) {
    viewLifecycleOwner.lifecycle.addObserver(
        MotionSensorLease(manager, sensor, sensorListener)
    )
} else {
    // Thiết bị không có sensor tương ứng: hiển thị fallback phù hợp.
}
```

`sensorListener` là một `SensorEventListener` do màn hình tạo, **không được giữ tham chiếu view cũ trong đối tượng sống dài hơn view**. Cần các import Android hardware và Lifecycle phù hợp. Đoạn minh họa có thể phải mở rộng kiểm tra quyền với các loại sensor đặc biệt, xử lý `registerListener` thất bại, giới hạn tốc độ nhận sự kiện và xác nhận callback không cập nhật view đã đóng. Với cảm biến chỉ cần khi người dùng tương tác, có thể chọn `onResume/onPause` thay vì `onStart/onStop`, nhưng phải dùng cặp nhất quán.

**Đóng và đăng ký là hành động theo owner.** Không gọi `manager.unregisterListener` cho listener do màn hình khác sở hữu; không chia sẻ một lease giữa nhiều view mà không có chính sách tham chiếu và hủy.

### 8.2. `callbackFlow` có `awaitClose`

Khi đưa callback SDK vào `Flow`, nên định nghĩa vị trí đăng ký và tháo callback ngay trong adapter:

```kotlin
fun ContentResolver.observeSettingsChanges(): Flow<Unit> = callbackFlow {
    val observer = object : ContentObserver(
        Handler(Looper.getMainLooper())
    ) {
        override fun onChange(selfChange: Boolean) {
            trySend(Unit)
        }
    }

    registerContentObserver(
        Settings.System.CONTENT_URI,
        true,
        observer
    )
    awaitClose {
        unregisterContentObserver(observer)
    }
}
```

Đây là ví dụ minh họa `ContentObserver` trên một URI hệ thống, không phải cơ chế kiểm tra kết nối mạng hoặc quyền truy cập dữ liệu công việc. Cần import `android.content.ContentResolver`, `android.database.ContentObserver`, `android.os.Handler/Looper`, `android.provider.Settings`, `Flow`, `callbackFlow`, `awaitClose` và cấu hình coroutine. Khi collector bị hủy, `awaitClose` giúp tháo observer; đồng thời cần xử lý exception trong lúc đăng ký hoặc điều kiện không được phép truy cập URI trong sản phẩm thật.

Nếu `Flow` này được collect bên trong `repeatOnLifecycle(STARTED)`, observer sẽ được gỡ khi màn hình STOPPED rồi đăng ký lại khi STARTED. Nhờ vậy **cơ chế quan sát và vòng đời phối hợp với nhau**, không cần một danh sách biến `isRegistered` rải rác ở nhiều màn hình.

### 8.3. `use` với tài nguyên ngắn hạn

```kotlin
fun readLocalText(file: File): String =
    file.inputStream().bufferedReader(Charsets.UTF_8).use { reader ->
        reader.readText()
    }
```

`use` đóng reader/stream khi khối kết thúc, kể cả khi ném exception. Đây là tài nguyên của **một lần thao tác**, không cần chờ Activity hay Fragment bị hủy. Nếu file lớn, cần thêm giới hạn kích thước, điều kiện I/O thread, xử lý lỗi và không đọc hết vào bộ nhớ một cách mù quáng.

## 9. Jetpack Compose: effect có owner riêng

Compose quản lý một **composition** được cập nhật theo trạng thái. Thời điểm một composable rời composition không luôn trùng với `Activity.onDestroy`. Khi thiết kế UI Compose, cần phân biệt:

| API | Cách sống/dừng | Dùng cho |
|---|---|---|
| `LaunchedEffect(key)` | Coroutine bắt đầu khi vào composition; hủy khi rời composition hoặc key đổi | Công việc suspend phụ thuộc màn hình/key |
| `rememberCoroutineScope()` | Scope bị hủy khi vị trí composition sở hữu scope bị tháo | Job khởi chạy từ click/gesture của UI |
| `DisposableEffect(key)` | `onDispose` chạy khi effect rời composition hoặc key đổi | Đăng ký rồi tháo listener/observer |
| `collectAsStateWithLifecycle()` | Thu thập `Flow` theo lifecycle owner và trạng thái tối thiểu | Quan sát `StateFlow` của ViewModel để vẽ UI |
| `viewModelScope` | Sống theo ViewModelStoreOwner, có thể lâu hơn composable | Trạng thái và use case gắn phạm vi màn hình |

### 9.1. Một `LaunchedEffect` được hủy theo key

```kotlin
@Composable
fun TaskPreview(taskId: String, repository: TaskRepository) {
    var title by remember(taskId) { mutableStateOf("Đang tải...") }

    LaunchedEffect(taskId, repository) {
        title = repository.getTitle(taskId)
    }

    Text(title)
}
```

Đoạn minh họa giả định `TaskRepository.getTitle(id)` là `suspend` và tự xử lý luồng I/O phù hợp; cần mô hình trạng thái lỗi/loading cho app thật. Khi `taskId` đổi, effect cũ bị hủy và effect mới bắt đầu. Khi composable biến mất, effect được hủy. Nhưng nếu repository gọi API chặn không hợp tác với cancellation, tác vụ dưới đó **có thể vẫn chưa dừng tức thì**.

Đối với dữ liệu nghiệp vụ cần giữ qua điều hướng/rotation, ưu tiên ViewModel và `collectAsStateWithLifecycle`; không lạm dụng `LaunchedEffect` để phát sinh tác vụ ghi lặp qua các lần recomposition/điều hướng.

### 9.2. `DisposableEffect` cho listener

```kotlin
@Composable
fun ObserveOwnerForDebug(onStopped: () -> Unit) {
    val owner = LocalLifecycleOwner.current
    val latestOnStopped by rememberUpdatedState(onStopped)

    DisposableEffect(owner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) {
                latestOnStopped()
            }
        }
        owner.lifecycle.addObserver(observer)

        onDispose {
            owner.lifecycle.removeObserver(observer)
        }
    }
}
```

Ví dụ này **chỉ quan sát sự kiện stop**, không bảo đảm `onStopped` được gọi khi process bị hệ thống giết. `DisposableEffect` chỉ tự tháo observer khi composition/key đổi; nếu mục tiêu là giữ sensor hoạt động **chỉ khi lifecycle ở STARTED**, cần tự dừng ở sự kiện lifecycle hoặc dùng effect đặc thù cho vòng đời, chẳng hạn `LifecycleStartEffect`/cơ chế lifecycle-aware tương ứng phiên bản thư viện. Không nhầm “composable còn trong composition” với “màn hình đang foreground”.

### 9.3. Thu thập state thay vì tự quản job UI

```kotlin
@Composable
fun TasksRoute(viewModel: TasksViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    Text(state.message)
}
```

`collectAsStateWithLifecycle` thuộc thư viện AndroidX Lifecycle Compose và cần dependency phù hợp. Nó thường dùng lifecycle tối thiểu `STARTED` theo API mặc định, ngừng thu thập khi owner dưới trạng thái đó và tiếp tục khi đủ điều kiện. Nếu dữ liệu phải tồn tại sau process death, **ViewModel + Compose vẫn cần repository/lưu trữ thật**.

## 10. Lưu dữ liệu quan trọng và công việc cần sống ngoài màn hình

### 10.1. Lưu cục bộ không được chờ `onDestroy`

Với ứng dụng Nhật ký công việc, khi người dùng nhấn “Lưu”, cần có hợp đồng rõ:

1. Kiểm tra dữ liệu nhập.
2. Ghi vào kho local bằng cơ chế transaction/atomicity phù hợp.
3. Chỉ thông báo **“Đã lưu trên thiết bị”** khi thao tác ghi cục bộ thực sự thành công.
4. Nếu có đồng bộ, ghi trạng thái `pending sync` theo một cơ chế bền vững, để tác vụ nền tiếp tục đúng khi đủ điều kiện.
5. Không báo **“Đã đồng bộ”** cho đến khi backend xác nhận.

Nếu người dùng nhấn Back ngay sau khi bấm Lưu, `viewModelScope` có thể bị hủy trước khi repository hoàn thành. Vì vậy cần thiết kế UX **khóa hoặc trì hoãn rời màn hình khi cần**, hoặc chuyển trách nhiệm ghi quan trọng sang một owner/hàng đợi có khả năng hoàn tất phù hợp; luôn chỉ ra tình huống nào được phép hủy. Không tuyên bố `withContext(NonCancellable)` trong UI là giải pháp bảo đảm ghi dữ liệu bền vững khi process chết.

### 10.2. WorkManager thay vì “để coroutine chạy mãi”

Với đồng bộ không cần chạy ngay từng giây và cần tiếp tục khi người dùng rời màn hình, WorkManager là một lựa chọn phù hợp. Ví dụ tạo một yêu cầu chỉ chạy khi có kết nối mạng:

```kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val request = OneTimeWorkRequestBuilder<SyncTasksWorker>()
    .setConstraints(constraints)
    .build()

WorkManager.getInstance(applicationContext).enqueueUniqueWork(
    "tasks-sync",
    ExistingWorkPolicy.KEEP,
    request
)
```

Đây là code minh họa nơi khởi tạo sync, giả định có `SyncTasksWorker` triển khai đúng giao thức `Worker`/`CoroutineWorker` và các import AndroidX WorkManager. `ExistingWorkPolicy.KEEP` giúp không chèn một yêu cầu mới khi một công việc **cùng unique name còn ở trạng thái chưa hoàn tất**; nó không chứng minh không có request duplicate ở phía server. Worker phải xử lý retry, backoff, idempotency, hủy theo chính sách và thông tin người dùng khi đăng xuất.

**Không gọi `cancelUniqueWork("tasks-sync")` tự động trong `Activity.onDestroy`** nếu yêu cầu nghiệp vụ là sync tiếp tục sau khi UI đóng. Ngược lại, khi người dùng đăng xuất hoặc thu hồi quyền xử lý dữ liệu, cần xác định ai có trách nhiệm hủy/tách dữ liệu của tài khoản cũ và tránh worker dùng credential không còn hợp lệ.

### 10.3. Không nhầm scope với bảo đảm

| Cơ chế | Sống qua rotation? | Sống qua owner UI bị loại bỏ? | Dùng cho dữ liệu bền vững? |
|---|---|---|---|
| `viewLifecycleOwner.lifecycleScope` | Không, view cũ bị hủy | Không | Không |
| `Activity.lifecycleScope` | Không qua Activity instance bị tạo lại | Không | Không |
| `viewModelScope` | Thường có, khi ViewModel được giữ hợp lệ | Không sau `onCleared` | Không, nếu chỉ lưu trong bộ nhớ |
| Compose `LaunchedEffect` | Tùy composition mới và key; không xem là bảo đảm | Không khi effect bị tháo | Không |
| WorkManager + kho trạng thái được lưu | Không phụ thuộc rotation | Có thể tiếp tục/được lập lịch lại theo chính sách | Phù hợp với deferred durable work; vẫn cần repository đúng |

Ngay cả WorkManager cũng không bảo đảm kết thúc ngay lập tức hoặc đúng thời điểm tuyệt đối. Nó là công cụ quản lý công việc được hệ thống lập lịch, còn **dữ liệu nghiệp vụ và trạng thái đồng bộ phải được quản lý riêng**.

## 11. Kiểm thử lifecycle và phát hiện rò rỉ tài nguyên

Không thể khẳng định đúng vòng đời chỉ vì một màn hình mở được. Cần kiểm tra cả sự kiện chuyển trạng thái lẫn số lần đăng ký/hủy thực tế.

### 11.1. Chuẩn bị dữ liệu và bằng chứng

Ứng dụng mẫu có `CV-101` “Gọi khách hàng”, `CV-102` “Gửi báo cáo” và có thể tạo `CV-103` “Kiểm tra thiết bị”. Chuẩn bị ít nhất:

- **Bản debug** có thể xem logs của `onStart`, `onStop`, `onDestroyView`, `ViewModel.onCleared`, collector start/cancel và register/unregister listener; tuyệt đối không ghi dữ liệu nhạy cảm.
- **Android Emulator** ở một API level trong phạm vi hỗ trợ và **thiết bị thật** nếu có, nhất là khi thử camera, sensor, pin và chính sách nền.
- **Kho lưu cục bộ** kiểm chứng được việc mở lại sau process death. Nếu chỉ dùng fake trong bộ nhớ, không coi là test dữ liệu bền vững.
- Công cụ Android Studio như **Profiler/Memory Profiler**, Logcat, Lifecycle tracing hoặc công cụ phát hiện leak phù hợp với dự án.

Mỗi test ghi build, API level, loại thiết bị, thao tác, expected/actual, log hoặc ảnh đã làm sạch. Trong các bản Android/thiết bị khác nhau, chuỗi callback có thể có khác biệt hợp lệ; tập trung vào **bất biến tài nguyên và dữ liệu**.

### 11.2. Ma trận ca kiểm thử

| Mã | Tình huống | Kỳ vọng quan trọng | Bằng chứng |
|---|---|---|---|
| **LFC-01** | Mở danh sách lần đầu | Một collector UI hoạt động khi STARTED, không có nhiều bản sao | Log start/collect |
| **LFC-02** | Nhấn Home, đưa Activity về STOPPED | Block `repeatOnLifecycle` ngừng; các listener chỉ cần UI được tháo | Log cancel/unregister |
| **LFC-03** | Quay về ứng dụng | Collector đăng ký lại một lần, hiển thị state mới nhất | Log start, ảnh UI |
| **LFC-04** | Xoay màn hình nhiều lần | View/binding cũ được giải phóng, không tăng số collectors | Log onDestroyView, memory |
| **LFC-05** | Fragment vào back stack rồi quay lại | Không cập nhật view đã hủy; view mới nhận state, không crash | Log Fragment và view lifecycle |
| **LFC-06** | ViewModel được giữ qua rotation | Job ViewModel không bị hủy chỉ vì tạo lại Activity nếu owner vẫn giữ | Log ViewModel instance/scope |
| **LFC-07** | Đóng màn hình thực sự và clear ViewModel | Job ViewModel bị hủy; lỗi hủy không hiển thị như lỗi kết nối | Log cancellation/onCleared |
| **LFC-08** | Thoát màn hình lúc request chậm | Không cập nhật UI cũ; xử lý request/cancellation đúng hợp đồng | Log kết quả và lifecycle |
| **LFC-09** | Cảm biến bắt đầu khi STARTED | Listener đăng ký đúng số lần; không giữ khi STOPPED | Bộ đếm register/unregister |
| **LFC-10** | Thiết bị không có sensor tương ứng | Giao diện fallback, không crash hoặc lặp đăng ký | Ảnh/trạng thái |
| **LFC-11** | Gõ tìm kiếm liên tiếp | Không hiển thị kết quả cũ sau query mới; không có job thừa | Log query và Job |
| **LFC-12** | Nhấn Lưu rồi rời màn hình ngay | Dữ liệu không mất trái hợp đồng, UI không báo thành công khi chưa lưu | Kết quả repository/DB |
| **LFC-13** | Ghi dữ liệu khi offline rồi mở lại | Dữ liệu local còn; không báo “đã sync” nếu chưa sync | DB/ảnh offline |
| **LFC-14** | Process bị hệ thống kết thúc khi ở nền | Khôi phục từ lưu trữ, không dựa vào `onDestroy` để ghi cuối | Test khôi phục có ghi cách kết thúc |
| **LFC-15** | Job đồng bộ đã enqueue, người dùng đóng UI | WorkManager vẫn quản lý yêu cầu theo trạng thái; không bị Activity tự hủy | Work info và dữ liệu |
| **LFC-16** | Logout khi có sync pending | Xử lý đúng công việc tài khoản cũ/credential, không gửi nhầm dữ liệu | Test worker/authorization |
| **LFC-17** | Compose effect thay key hoặc rời composition | Job cũ được hủy, listener được `onDispose` đúng | Log effect và callback |
| **LFC-18** | Quyền camera/location bị rút khi app còn tồn tại | Tài nguyên được xử lý an toàn, UI thông báo/fallback hợp lý | Kết quả permission và resource |

Chạy thử trên emulator là bằng chứng hữu ích cho lifecycle và phần lớn UI; **camera, sensor, điều kiện hệ thống nền và hiệu năng** cần bổ sung bằng máy thật. Không đánh dấu `PASS` cho hành vi chưa thực sự thực thi; dùng `BLOCKED` nếu thiếu thiết bị/quyền hoặc `N/A` nếu app không có feature.

### 11.3. Phân biệt các kịch bản kết thúc tiến trình

`adb shell am force-stop`, swipe app khỏi recent apps, thao tác Back và tình huống hệ thống thu hồi process **không hoàn toàn giống nhau**. Force-stop có thể ảnh hưởng riêng đến khả năng chạy job, alarm hoặc broadcast; không dùng nó như một bản sao tuyệt đối của process death tự nhiên. Trong từng ca ghi rõ **cách app kết thúc** và điều kiện môi trường. Để kiểm tra khôi phục sau process kill, chọn kỹ thuật kiểm thử phù hợp và xác minh dữ liệu đã được lưu từ trước.

### 11.4. Dùng log/Profiler để tìm leak

Một mẫu kiểm tra thủ công:

1. Mở màn hình cảm biến, ghi số listener đang đăng ký (dự kiến 1).
2. Nhấn Home hoặc điều hướng sang màn hình khác, ghi số listener còn hoạt động (dự kiến 0 nếu tài nguyên chỉ phục vụ UI).
3. Quay lại, lặp lại 10 lần; không tăng dần số listener, coroutine collectors hay instance view cũ.
4. Dùng Memory Profiler xem object tham chiếu và GC, nếu có bằng chứng leak thì tìm đường giữ tham chiếu từ singleton, callback hoặc job.
5. Chạy lại trên thiết bị thật khi phần cứng/điều kiện tương tác có liên quan.

Đếm object sau GC hoặc quan sát bộ nhớ cao **không đủ để khẳng định leak** nếu không có đường tham chiếu và phép thử lặp phù hợp. Đừng xóa log hoặc tắt tính năng để “che” lỗi thay vì xác định owner.

## 12. Lỗi thường gặp và phương án sửa

| Hiện tượng | Nguyên nhân điển hình | Điều chỉnh |
|---|---|---|
| `NullPointerException` khi update binding | Coroutine của Fragment còn chạy sau `onDestroyView` | Dùng `viewLifecycleOwner.lifecycleScope` + `repeatOnLifecycle`; xóa binding đúng lúc |
| Dữ liệu hoặc observer chạy khi Activity STOPPED | Chỉ dùng `lifecycleScope.launch` không có trạng thái tối thiểu | Thu thập UI bằng `repeatOnLifecycle(STARTED)` |
| Quay lại màn hình tạo request lặp | Side effect được đặt trong block repeat hoặc callback onStart | Đưa fetch vào ViewModel, dùng caching/idempotency |
| Xoay màn hình mất task quan trọng | Tác vụ sai owner hoặc trạng thái chỉ ở View | Dùng ViewModel cho việc theo màn hình; persist nghiệp vụ bằng repository |
| Job vẫn chạy dù người dùng đã bỏ màn hình | Dùng `GlobalScope` hoặc scope quá dài | Gắn scope vào owner thật, hoặc chỉ dùng app/worker khi có yêu cầu |
| Sensor vẫn tiêu hao pin khi vào nền | `registerListener` nhưng không `unregisterListener` | Dùng cặp START/STOP hoặc RESUME/PAUSE và owner phù hợp |
| Callback SDK giữ Activity cũ | Không unsubscribe, singleton nắm callback/UI | Dùng registration token/`awaitClose`/`onDispose` và không giữ UI |
| Đã cancel nhưng I/O Java vẫn chạy | Blocking API không hỗ trợ cancellation | Cơ chế hủy SDK, timeout, quản lý executor/thread, xử lý kết quả đến muộn |
| Thao tác ghi trả success rồi mất dữ liệu | Báo thành công trước khi commit hoặc chỉ giữ state trong ViewModel | Ghi transaction local, xác nhận kết quả, test mở lại |
| Sync ngừng khi user đóng màn hình | Đưa sync vào `viewModelScope` | WorkManager hoặc cơ chế độc lập UI theo nghiệp vụ |
| Sync chạy nhầm tài khoản sau logout | Work request không gắn trạng thái tài khoản phù hợp | Chính sách cancel/revoke và kiểm tra credential trong Worker |
| `onDestroy()` không chạy khi process chết | OS kết thúc tiến trình không gửi callback cuối | Lưu sớm, khôi phục từ kho bền vững, không dựa cleanup cuối |
| Compose cập nhật view sau điều hướng | Job tạo ở scope ngoài composition hoặc listener không `onDispose` | Dùng effect đúng key, scope đúng owner và lifecycle-aware collection |
| `catch(Exception)` biến cancel thành lỗi | Nuốt `CancellationException` | Rethrow cancellation, xử lý lỗi thật riêng |

## 13. Bài thực hành: phân ranh giới owner và chứng minh bằng test

### Đề bài

Ứng dụng Nhật ký công việc có các yêu cầu sau:

- Màn hình danh sách đang collect một `Flow<List<Task>>` từ repository.
- Một Fragment hiển thị số công việc bằng `ViewBinding`; màn hình có thể được đưa vào back stack.
- Một ViewModel quản lý trạng thái danh sách và thao tác thêm công việc.
- Trang xem chuyển động sử dụng `SensorManager`.
- Khi offline, người dùng vẫn tạo công việc; đồng bộ lên server thực hiện sau nếu có mạng.
- Người dùng có thể xoay màn hình hoặc nhấn Back ngay sau khi lưu.

**Nhiệm vụ của người học:**

1. Lập **bảng owner** cho mỗi loại công việc/tài nguyên: UI collector, ViewBinding, ViewModel, sensor listener, thao tác lưu local và yêu cầu đồng bộ.
2. Viết code Fragment thu thập `uiState` với `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle(STARTED)`, xóa binding ở `onDestroyView`.
3. Viết ViewModel giữ `StateFlow` và repository interface. Giải thích vì sao `viewModelScope` thường tồn tại qua rotation nhưng không đủ cho sync bền vững.
4. Tạo một đối tượng sensor listener đăng ký/tháo theo `onStart/onStop` hoặc `onResume/onPause`, có cách xử lý thiết bị không có sensor.
5. Thiết kế luồng Lưu cục bộ: định nghĩa thời điểm thông báo thành công, hành vi khi rời màn hình giữa lúc lưu và xử lý lỗi/không mất dữ liệu.
6. Nếu đã có `SyncTasksWorker`, đưa sync vào WorkManager với điều kiện mạng; chỉ ra hành vi khi người dùng logout và khi request bị retry.
7. Chạy tối thiểu `LFC-02`, `LFC-04`, `LFC-05`, `LFC-08`, `LFC-09`, `LFC-12`, `LFC-13`, `LFC-17` ở phạm vi ứng dụng có đủ tính năng. Ghi rõ kết quả chưa thể thử.

### Bảng trả lời gợi ý

| Hạng mục | Owner đề xuất | Cơ chế kết thúc | Bằng chứng cần có |
|---|---|---|---|
| Thu thập trạng thái vào TextView | Vòng đời **view** của Fragment | Hủy block khi dưới STARTED, hủy scope khi view DESTROYED | Không còn cập nhật view cũ |
| ViewBinding | Fragment view | Đặt `null` trong `onDestroyView` | Không giữ cây view cũ |
| Trạng thái danh sách | ViewModel theo owner phù hợp | `viewModelScope` hủy khi `onCleared` | Rotation không tạo request thừa |
| Sensor listener | View hoặc màn hình đang sử dụng sensor | Unregister ở STOP/PAUSE và destroy fallback | Không đọc sensor sau rời màn hình |
| Ghi công việc local | Repository/hợp đồng tác vụ lưu | Kết thúc sau commit hoặc báo lỗi; không phụ thuộc cleanup cuối | Dữ liệu còn sau mở lại |
| Đồng bộ nền có thể trì hoãn | WorkManager + kho trạng thái pending | Completed/cancelled/retry theo chính sách | UI đóng không làm mất yêu cầu |

### Checklist tự đánh giá

- [ ] Có owner rõ cho mỗi `Job`, listener, binding, stream và giao dịch lưu trữ.
- [ ] Không dùng `Fragment.lifecycleScope` để giữ collector cập nhật view qua `onDestroyView`.
- [ ] UI thu thập trạng thái theo STARTED/STOPPED; không tạo collector/job trùng khi quay lại.
- [ ] ViewModel giữ dữ liệu qua rotation mà không giữ `Activity`, ViewBinding hoặc `View`.
- [ ] `CancellationException` không bị biến thành lỗi mạng; blocking I/O được xử lý riêng.
- [ ] Cảm biến/camera/callback được tháo đúng lúc và không tiếp tục dùng pin khi không cần.
- [ ] Dữ liệu người dùng không dựa vào `onDestroy` để lưu cuối; có test mở lại và mất mạng.
- [ ] Đồng bộ nền có cơ chế độc lập UI và được xử lý retry, logout, idempotency.
- [ ] Kết quả PASS có build, API level, thiết bị, expected/actual và bằng chứng; phần chưa kiểm chứng được ghi trung thực.

### Câu hỏi tự đối chiếu

1. Vì sao `Fragment.lifecycleScope` có thể gây lỗi khi collector dùng binding, còn `viewLifecycleOwner.lifecycleScope` phù hợp hơn?
2. Tại sao `lifecycleScope` bị hủy khi owner DESTROYED vẫn chưa đủ để ngừng một `Flow` đang chạy lúc màn hình STOPPED?
3. `ViewModel` sống qua rotation có nghĩa `viewModelScope` chắc chắn sống qua process death không? Dữ liệu nào cần `SavedStateHandle`, dữ liệu nào cần database?
4. Vì sao `cancel()` không chắc dừng lập tức một thư viện Java đang đọc file đồng bộ? Nếu kết quả từ server đã ghi xong, hủy coroutine UI có rollback được không?
5. Khi một composable biến mất nhưng Activity còn sống, nên dùng effect nào để hủy Job hoặc tháo listener? Điều gì xảy ra nếu composable vẫn tồn tại trong composition nhưng Activity STOPPED?
6. Vì sao không nên gọi `WorkManager.cancelUniqueWork` trong `Activity.onDestroy` đối với yêu cầu sync phải tiếp tục khi màn hình đóng?
7. Bạn chứng minh bằng log và test thế nào rằng 10 lần mở/đóng màn hình không để lại 10 sensor listeners?

**Kết luận:** “Hủy khi owner hết vòng đời” không phải công thức đặt mọi lệnh `cancel()` trong `onDestroy()`. Đúng hơn, ta **chọn owner theo trách nhiệm**, gắn coroutine/observer vào phạm vi thích hợp, dừng thu thập và phần cứng khi UI không còn cần, giải phóng tài nguyên bằng cặp đăng ký–tháo rõ ràng, và lưu dữ liệu quan trọng bằng cơ chế bền vững trước khi process có thể bị kết thúc. Kiến trúc đó giúp ứng dụng Android an toàn hơn khi xoay màn hình, điều hướng, chạy offline và thực hiện công việc nền.
