# Dùng repeatOnLifecycle để chỉ thu thập Flow khi màn hình ở trạng thái cần thiết

> **Chương:** Flow  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình với ViewModel và luồng dữ liệu, dùng Room để lưu trữ, WorkManager để xử lý đồng bộ khi mất mạng, kiểm thử trên thiết bị và phát hành qua Google Play.

Giả sử màn hình danh sách công việc thu thập `Flow` từ Room. Khi người dùng bấm Home, ứng dụng không còn hiển thị trên màn hình, nhưng coroutine tạo trong `lifecycleScope.launch { flow.collect { ... } }` vẫn có thể tiếp tục nhận dữ liệu cho đến khi Activity/Fragment bị hủy. Nó có thể cập nhật giao diện không còn hiển thị, tiêu tốn tài nguyên hoặc gây lỗi do View đã bị phá hủy.

`repeatOnLifecycle` giải quyết vấn đề này bằng cách **khởi chạy việc thu thập khi vòng đời đạt một trạng thái tối thiểu và hủy collector khi vòng đời xuống dưới trạng thái đó**. Khi màn hình trở lại trạng thái phù hợp, khối thu thập được chạy lại. Với UI viết bằng Jetpack Compose, API `collectAsStateWithLifecycle` thường là cách ngắn gọn, được khuyến nghị để đạt hiệu quả tương đương khi hiển thị dữ liệu từ Flow.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa thời gian sống của `lifecycleScope` và khoảng thời gian màn hình thực sự cần nhận dữ liệu.
2. Dùng `repeatOnLifecycle(Lifecycle.State.STARTED)` trong Activity hoặc Fragment, nhất là với `viewLifecycleOwner` của Fragment.
3. Thu thập nhiều Flow đồng thời mà không vô tình chặn Flow thứ hai.
4. Hiểu điều gì xảy ra với cold Flow, `StateFlow`, `SharedFlow` và Room Flow khi collector bị hủy rồi tạo lại.
5. Viết phiên bản tương ứng trong Compose bằng `collectAsStateWithLifecycle()`, biết khi nào cần `RESUMED` thay `STARTED`.
6. Kiểm tra hoạt động start/stop/restart, phát hiện collector trùng lặp và những sai lầm với công việc nền.

## 1. Vì sao lifecycleScope.launch chưa đủ?

Android có các trạng thái vòng đời `CREATED`, `STARTED`, `RESUMED`, cùng trạng thái kết thúc `DESTROYED`. Thường một màn hình có thể **đang tồn tại nhưng không hiển thị**: sau `onStop()`, Lifecycle giảm xuống dưới `STARTED`, song Activity hoặc View của Fragment chưa chắc đã bị hủy.

Đoạn code sau dễ gây lãng phí hoặc lỗi khi cập nhật View:

```kotlin
// Ví dụ chưa an toàn cho UI cần chỉ nhận dữ liệu khi hiển thị:
viewLifecycleOwner.lifecycleScope.launch {
    viewModel.taskCount.collect { count ->
        binding.taskCount.text = "Có $count công việc"
    }
}
```

`viewLifecycleOwner.lifecycleScope` chỉ bị hủy khi **vòng đời View của Fragment bị DESTROYED**. Trong thời gian Fragment đã `STOPPED` nhưng View chưa bị hủy, collector trong ví dụ vẫn có thể chạy. Nếu Flow phát thường xuyên (cảm biến, vị trí, đồng hồ, đồng bộ, trạng thái dữ liệu), việc xử lý có thể tiếp tục dù UI không cần nó.

**Không được nhầm**:

| Thành phần | Tác dụng | Có tự dừng collect khi xuống dưới STARTED? |
| --- | --- | --- |
| `lifecycleScope.launch` | Tạo coroutine gắn với Lifecycle, bị hủy khi Lifecycle DESTROYED. | **Không**, nếu chỉ `launch` rồi `collect`. |
| `repeatOnLifecycle(STARTED)` | Khởi chạy/hủy **khối con** theo trạng thái vòng đời. | **Có**, khi Lifecycle xuống dưới STARTED; khởi chạy lại khi đạt STARTED. |
| `viewModelScope.launch` | Công việc do ViewModel sở hữu, thường tồn tại khi màn hình tạm dừng. | **Không**; ViewModel thường sống qua cấu hình và chỉ bị clear theo quy tắc chủ sở hữu. |
| `collectAsStateWithLifecycle()` | Chuyển Flow thành Compose `State` có ý thức vòng đời. | **Có**, mặc định dùng STARTED. |

Dùng `viewModelScope` cho truy vấn, chuyển đổi dữ liệu hoặc trạng thái ở tầng ViewModel khi hợp lý; dùng bộ thu có ý thức vòng đời ở **tầng hiển thị** để tránh tiêu thụ dữ liệu khi UI không cần. Hai scope giải quyết hai trách nhiệm khác nhau.

## 2. repeatOnLifecycle vận hành ra sao?

`repeatOnLifecycle` là một **hàm suspend**. Khi gọi trong coroutine, nó theo dõi Lifecycle và quản lý một coroutine con chạy khối được truyền vào.

Với `Lifecycle.State.STARTED`:

```text
Lifecycle         Collector bên trong repeatOnLifecycle
---------         -------------------------------------
CREATED           Chưa bắt đầu
STARTED           Khởi chạy block, bắt đầu collect
RESUMED           Tiếp tục collect
STARTED           Tiếp tục collect
CREATED (STOP)    Hủy block/collector
STARTED lần nữa   Chạy block mới, collect lại
DESTROYED         Hủy mọi block còn chạy, repeatOnLifecycle kết thúc
```

Tại Android, sự kiện `ON_STOP` thường đưa Lifecycle về trạng thái `CREATED`; trong tài liệu người ta hay nói ngắn gọn “màn hình STOPPED”. Đây **không phải một hằng** `Lifecycle.State.STOPPED`. Trạng thái `STARTED` bao gồm cả khi màn hình `RESUMED`.

Mẫu chung:

```kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        someFlow.collect { value ->
            // Cập nhật UI khi Lifecycle ở STARTED trở lên.
        }
    }
}
```

Ba điểm cần nhớ:

1. **Không gọi `repeatOnLifecycle` trực tiếp như một hàm đồng bộ trong `onCreate` hoặc `onViewCreated`**: đây là suspend function. Bọc nó trong `lifecycleScope.launch { ... }`.
2. Khi xuống dưới `STARTED`, **coroutine thu thập bị hủy**, không phải chỉ “đóng băng” toàn bộ collector trong khi vẫn tiếp tục chạy upstream; khi trở lại nó được **tạo mới**. Chi tiết upstream có dừng ngay hay không phụ thuộc cold/hot flow và cách chia sẻ.
3. Các lần chạy của block được **tuần tự hóa**: lần chạy mới chờ lần cũ hoàn tất cả phần dọn dẹp. Nếu mã trong `finally` xử lý quá lâu hoặc cố tình chặn hủy, màn hình trở lại vẫn có thể chưa thu thập ngay.

Không dùng `Lifecycle.State.INITIALIZED` làm ngưỡng; API từ chối trạng thái này bằng `IllegalArgumentException`. `STARTED` là lựa chọn thông thường cho dữ liệu cần hiển thị; `RESUMED` phù hợp hơn khi xử lý chỉ được thực hiện lúc màn hình thực sự đang tương tác (ví dụ một số tín hiệu UI đặc biệt). Chọn ngưỡng dựa trên yêu cầu màn hình, tránh tăng lên `RESUMED` chỉ vì sợ tốn tài nguyên mà không xét trải nghiệm người dùng.

## 3. Ví dụ Fragment: thu thập StateFlow theo vòng đời của View

Giả sử màn hình sử dụng XML Views, có `TextView` mang ID `taskCount` trong layout `fragment_tasks.xml`. ViewModel xuất một luồng số lượng công việc:

```kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class TasksViewModel : ViewModel() {
    private val _taskCount = MutableStateFlow(0)
    val taskCount: StateFlow<Int> = _taskCount.asStateFlow()

    fun addTask() {
        _taskCount.update { oldCount -> oldCount + 1 }
    }
}
```

Fragment thu thập như sau:

```kotlin
import android.os.Bundle
import android.view.View
import android.widget.TextView
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

class TasksFragment : Fragment(R.layout.fragment_tasks) {
    private val viewModel: TasksViewModel by viewModels()

    override fun onViewCreated(view: View, savedInstanceState: Bundle?) {
        super.onViewCreated(view, savedInstanceState)

        val countView = view.findViewById<TextView>(R.id.taskCount)

        viewLifecycleOwner.lifecycleScope.launch {
            viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.taskCount.collect { count ->
                    countView.text = "Có $count công việc"
                }
            }
        }
    }
}
```

Đoạn code minh họa giả định Fragment đã khai báo layout và ViewModel phù hợp trong dự án; các import `R` và `TasksViewModel` tùy package thực tế.

**Vì sao dùng `viewLifecycleOwner`?** Fragment có vòng đời của **Fragment** và vòng đời riêng của **View**. View có thể bị hủy ở `onDestroyView()` trong khi Fragment còn tồn tại (ví dụ điều hướng trong back stack). Sử dụng `fragment.lifecycleScope` để giữ tham chiếu tới `TextView` cũ sau khi View bị hủy dễ gây rò rỉ hoặc cập nhật sai. `viewLifecycleOwner.lifecycleScope` gắn với View hiện tại và tự hủy khi View bị phá hủy.

**Đặt lệnh ở đâu?** Tạo một collector trong `onViewCreated()`, mỗi lần View mới được tạo thì gắn đúng vào `viewLifecycleOwner` mới. Trong Activity truyền thống, thường đặt tương tự tại `onCreate()` với `lifecycleScope.launch { repeatOnLifecycle(...) { ... } }`. Tránh mở collector mới trong `onStart()` hoặc `onResume()` mỗi lần vòng đời lặp lại; điều đó có thể tạo nhiều collector song song trên cùng Flow.

Nếu bạn sử dụng ViewBinding thay `findViewById`, hãy bảo đảm binding chỉ được giữ trong khoảng sống của View và được dọn ở `onDestroyView()` theo quy ước Fragment tương ứng.

## 4. Nhiều Flow cần được thu thập song song

Hàm `collect` thường treo trong suốt thời gian luồng còn hoạt động. Nếu đặt hai lệnh thu thập liên tiếp bên trong cùng block, lệnh thứ hai có thể **không bao giờ chạy**:

```kotlin
viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
    viewModel.tasks.collect { tasks ->
        renderTasks(tasks)
    }
    viewModel.syncStatus.collect { status ->
        renderSyncStatus(status) // Có thể không bao giờ tới đây.
    }
}
```

Với hai luồng liên tục (`StateFlow` hoặc Room Flow), hãy tạo hai coroutine **con trong block**:

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        launch {
            viewModel.tasks.collect { tasks ->
                renderTasks(tasks)
            }
        }
        launch {
            viewModel.syncStatus.collect { status ->
                renderSyncStatus(status)
            }
        }
    }
}
```

Các hàm `renderTasks` và `renderSyncStatus` minh họa cập nhật View đã tồn tại của Fragment; bạn đặt khối trên ở `onViewCreated()`, không lặp lại trong các callback khác.

Khi màn hình STOP, cả hai coroutine con đều bị hủy. Khi START lại, cả hai cùng được tạo lại. Vì chúng là con của cùng block, cấu trúc này tránh tạo collector “mồ côi” sống vượt vòng đời UI.

Nếu một lỗi không được xử lý thoát khỏi coroutine con, nó có thể ảnh hưởng coroutine anh em và scope theo quy tắc structured concurrency. Xử lý lỗi ở repository/Flow đúng loại lỗi dự kiến, **không nuốt `CancellationException`**. Đừng dùng `GlobalScope.launch` cho từng Flow để né chuyện hủy.

Với **một** Flow, có thể dùng:

```kotlin
viewModel.tasks
    .flowWithLifecycle(viewLifecycleOwner.lifecycle, Lifecycle.State.STARTED)
    .onEach { tasks -> renderTasks(tasks) }
    .launchIn(viewLifecycleOwner.lifecycleScope)
```

Mẫu này cần import `androidx.lifecycle.flowWithLifecycle`, `kotlinx.coroutines.flow.onEach` và `launchIn`. `flowWithLifecycle` phù hợp khi chỉ cần một Flow. Với nhiều luồng, `repeatOnLifecycle` và các `launch` con thường giúp dễ kiểm soát phạm vi và hiệu quả hơn.

## 5. Jetpack Compose: ưu tiên collectAsStateWithLifecycle

Trong một ứng dụng Compose thuần, bạn thường không cần viết thủ công `repeatOnLifecycle` để chuyển `StateFlow` của ViewModel thành trạng thái UI. Android khuyến nghị `collectAsStateWithLifecycle()` từ artifact `androidx.lifecycle:lifecycle-runtime-compose`.

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@Composable
fun TasksScreen(viewModel: TasksViewModel = viewModel()) {
    val count by viewModel.taskCount.collectAsStateWithLifecycle()
    Text(text = "Có $count công việc")
}
```

Mẫu này lấy giá trị hiện tại từ `StateFlow` để tạo Compose `State` và tự bắt đầu thu thập khi LifecycleOwner tương ứng đạt **STARTED**, dừng khi thấp hơn STARTED, thu thập lại khi phù hợp. Mỗi lần `State` thay đổi, phần Compose đọc nó có thể được recompose.

Nếu chỉ muốn thu thập khi `RESUMED`:

```kotlin
val count by viewModel.taskCount.collectAsStateWithLifecycle(
    minActiveState = Lifecycle.State.RESUMED
)
```

Với **Flow thông thường không phải StateFlow**, cần truyền `initialValue`:

```kotlin
val count by viewModel.countFlow.collectAsStateWithLifecycle(initialValue = 0)
```

Tùy code dự án, bạn dùng `StateFlow` để có giá trị hiện tại rõ ràng, hoặc dùng `Flow` với giá trị ban đầu. `collectAsStateWithLifecycle` chỉ quản lý bộ thu UI trong Compose. Nó **không tự làm cho repository ngừng đồng bộ trên nền**, và không thay thế `WorkManager`.

Nếu muốn thu thập hai luồng trong Compose, bạn có thể gọi riêng `collectAsStateWithLifecycle()` cho từng luồng. API quản lý các coroutine thu thập độc lập; không cần đặt hai `collect` liên tiếp trong cùng `LaunchedEffect`.

| UI đang dùng | Cách tiêu thụ luồng thường phù hợp |
| --- | --- |
| Activity/Fragment với XML Views | `lifecycleScope.launch { repeatOnLifecycle(STARTED) { flow.collect { ... } } }` |
| Fragment có View | Chọn **`viewLifecycleOwner`** để không giữ tham chiếu View cũ. |
| Jetpack Compose, dữ liệu hiển thị liên tục | `collectAsStateWithLifecycle()`; mặc định STARTED. |
| Compose, tác vụ phụ có hành vi đặc biệt theo lifecycle | Xem xét lifecycle-aware effect, hoặc `repeatOnLifecycle` khi thực sự cần công việc suspend theo trạng thái vòng đời. |
| Tác vụ đồng bộ phải tiếp tục dù rời màn hình | Điều phối bởi ViewModel/repository hoặc WorkManager tùy yêu cầu; đừng gắn công việc bền vững với collector UI. |

## 6. Điều gì xảy ra với cold Flow, StateFlow và Room?

Hãy tách **producer** (nguồn phát) và **collector** (bộ nhận). `repeatOnLifecycle` quản lý collector; tác động tới producer tùy cách Flow được xây dựng.

| Kiểu luồng | Khi UI STOP | Khi UI START lại |
| --- | --- | --- |
| Cold Flow tạo bằng `flow { ... }` | Collection bị hủy; công việc trong cold flow thường bị hủy theo. | Collection mới chạy lại phần upstream từ đầu. |
| `StateFlow` trong ViewModel | UI dừng collect, nhưng StateFlow vẫn lưu **giá trị mới nhất**; producer do ViewModel sở hữu có thể tiếp tục. | UI nhận ngay trạng thái hiện tại, không cần replay toàn bộ thay đổi trung gian. |
| `SharedFlow` không có replay | UI không còn subscriber; các sự kiện phát lúc không có collector có thể không được nhận lại. | Không mặc định phát lại các sự kiện bị bỏ lỡ. |
| Room DAO trả `Flow<List<TaskEntity>>` | Collector UI dừng; nếu trực tiếp thu thập cold Flow của Room, subscription tương ứng được hủy. | Room có thể thực hiện lại truy vấn/đăng ký để phát dữ liệu hiện tại khi thu thập lại. |
| `stateIn(viewModelScope, SharingStarted.WhileSubscribed(...))` | UI ngừng đăng ký, nhưng chia sẻ upstream có thể tiếp tục trong thời gian chờ ngừng. | UI dùng giá trị StateFlow hiện tại và tiếp tục nhận các thay đổi mới. |

Ví dụ DAO Room, giả sử `TaskEntity` là entity đã khai báo trong dự án:

```kotlin
import androidx.room.Dao
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface TaskDao {
    @Query("SELECT * FROM tasks ORDER BY id DESC")
    fun observeTasks(): Flow<List<TaskEntity>>
}
```

Có thể chuyển Flow Room thành `StateFlow` dùng chung cho UI:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class TaskListViewModel(dao: TaskDao) : ViewModel() {
    val tasks: StateFlow<List<TaskEntity>> = dao.observeTasks()
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
```

Ở đây `WhileSubscribed(5_000)` cho phép upstream chia sẻ **chạy thêm tối đa khoảng 5 giây** sau khi không còn subscriber, giúp hạn chế tái khởi tạo nguồn khi chuyển màn hình ngắn. Đây là độ trễ dừng *upstream* do ViewModel chủ động chọn; **không có nghĩa collector UI tiếp tục chạy trong 5 giây**. Khi UI STOP, collector của UI đã bị hủy ngay khi Lifecycle đi xuống dưới ngưỡng (theo khả năng hợp tác hủy của công việc).

`StateFlow` rất phù hợp với **trạng thái hiện tại** như danh sách công việc hoặc trạng thái đang đồng bộ. Đừng xem `StateFlow`/`SharedFlow(replay=0)` là hàng đợi bảo đảm xử lý mọi thông báo. Nếu sự kiện từ nguồn nóng phát khi màn hình ngừng thu thập, nó có thể bị bỏ lỡ. Những lệnh không được phép mất (ví dụ một đơn hàng cần gửi) cần lưu trạng thái bền vững hoặc có cơ chế hàng đợi xử lý phù hợp.

## 7. Ranh giới với ViewModel và WorkManager

Phạm vi sống của việc **hiển thị** khác phạm vi sống của việc **thực hiện công việc**.

**ViewModel và Flow:** Nếu màn hình danh sách quan sát Room Flow để hiển thị, bạn muốn UI ngừng xử lý dữ liệu khi ra nền. Nhưng một coroutine riêng trong `viewModelScope` dùng để lưu bản nháp có thể cần hoàn tất theo vòng đời ViewModel; `repeatOnLifecycle` không nên được áp lên toàn bộ công việc này chỉ vì màn hình đã STOP.

**WorkManager và đồng bộ khi mất mạng:** Việc tải lên các thay đổi chưa đồng bộ cần tiếp tục hoặc được lên lịch lại dù Activity/Fragment bị hủy. Nên đưa tác vụ phù hợp vào WorkManager, quan sát **trạng thái công việc** của nó bằng Flow có ý thức vòng đời trong UI. Ví dụ:

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        workManager.getWorkInfoByIdFlow(syncWorkId).collect { workInfo ->
            // Chỉ hiển thị trạng thái lên View còn tồn tại.
            // Worker được WorkManager quản lý, không bị hủy vì UI STOP.
            showSyncState(workInfo?.state)
        }
    }
}
```

Mẫu trên giả định `workManager`, `syncWorkId` và `showSyncState` đã được thiết lập. `WorkInfo` có thể là `null` khi không tìm thấy công việc; hàm hiển thị phải xử lý được. Dừng collector **không đồng nghĩa hủy `WorkRequest`**. Nếu cần chủ động hủy công việc, phải dùng API điều khiển WorkManager phù hợp.

## 8. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| `lifecycleScope.launch { flow.collect(...) }` để cập nhật UI | Vẫn collect sau STOP cho đến DESTROYED. | Đặt `collect` bên trong `repeatOnLifecycle(STARTED)`. |
| Gọi `repeatOnLifecycle` mới mỗi lần `onStart()` | Tạo nhiều block lặp trùng lặp, dễ cập nhật UI nhiều lần. | Đăng ký **một lần** trong `onCreate()` hoặc `onViewCreated()`. |
| Fragment dùng `lifecycleScope` của Fragment và giữ `binding` View | Có thể giữ View đã bị hủy trong khi Fragment còn sống. | Dùng `viewLifecycleOwner.lifecycleScope` và `viewLifecycleOwner.repeatOnLifecycle`. |
| Viết hai `collect` liên tiếp | Flow thứ hai có thể không được thu thập. | Mỗi Flow trong một `launch` con của block. |
| Dùng `launchWhenStarted`/`whenStarted` cho thu thập lặp lại lâu dài | Cơ chế treo coroutine khác với hủy/restart block, có thể giữ upstream làm việc không cần thiết. | Ưu tiên `repeatOnLifecycle` hoặc `collectAsStateWithLifecycle`. |
| Trong Compose dùng `collectAsState()` khi cần quản lý theo vòng đời Android | Bộ thu không tự theo dõi ngưỡng STARTED của Lifecycle. | Dùng `collectAsStateWithLifecycle()` cho UI Android. |
| Mỗi lần START lại đều gọi API mạng tốn kém trong cold Flow | Có thể tạo request mới không cần thiết. | Xem xét chia sẻ dữ liệu ở ViewModel, cache, `stateIn` và chính sách `WhileSubscribed`. |
| Giả định sự kiện `SharedFlow(replay=0)` phát khi STOP sẽ được phát lại | Mất sự kiện do không còn collector. | Dùng trạng thái bền vững hoặc cơ chế giao hàng thích hợp nếu không được mất. |
| `catch (Exception)` biến hủy thành dữ liệu bình thường | Collector khó dừng đúng, UI có thể hiển thị lỗi giả. | Truyền lại `CancellationException`; chỉ xử lý lỗi thực sự. |
| Thu thập nặng trên main thread | UI giật/ANR dù có lifecycle awareness. | Chuyển tác vụ CPU/IO sang dispatcher phù hợp ở tầng producer, giữ callback UI nhẹ. |

`repeatOnLifecycle` không có khả năng tự hủy một vòng lặp CPU không kiểm tra hủy hoặc API blocking không hợp tác. Khi cần hủy công việc tốn CPU, sử dụng các điểm kiểm tra như `ensureActive()` hoặc thư viện hỗ trợ cancellation. Thêm `repeatOnLifecycle` sẽ **không sửa** lỗi kiến trúc nếu luồng dữ liệu làm việc nặng trên main thread.

## 9. Cách xác minh trên thiết bị và trong log

Một cách quan sát rõ ràng là ghi lại mỗi khi collector bắt đầu và kết thúc. Ví dụ trong `onViewCreated()` của Fragment:

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.taskCount
            .onStart { Log.d("FlowLifecycle", "Collector bắt đầu") }
            .onCompletion { cause ->
                Log.d(
                    "FlowLifecycle",
                    "Collector kết thúc, cause = ${cause?.javaClass?.simpleName}"
                )
            }
            .collect { count ->
                countView.text = "Có $count công việc"
            }
    }
}
```

Cần import `android.util.Log`, `kotlinx.coroutines.flow.onStart` và `onCompletion`; `countView` được lấy từ View hiện tại như ví dụ Fragment ở mục 3. Khi màn hình STOP, `onCompletion` có thể nhận ngoại lệ hủy; đây thường là **hủy có chủ đích**, không phải crash.

Thực hiện các tình huống sau với máy thật hoặc emulator:

1. **Mở màn hình:** ghi nhận collector bắt đầu một lần và nhận số công việc hiện tại.
2. **Bấm Home:** Activity/Fragment đi xuống dưới STARTED; kiểm tra thông điệp kết thúc collector. Nếu upstream chia sẻ vẫn chạy một lúc, phân biệt nó với **collector UI** đã ngừng.
3. **Quay trở lại:** collector mới bắt đầu. Với StateFlow, giao diện nhận giá trị hiện tại; nếu dữ liệu thay đổi khi đang ở nền, màn hình phản ánh giá trị mới.
4. **Chuyển tab/điều hướng:** với Fragment, xem thời điểm View bị hủy và tạo lại; đảm bảo không còn collector giữ View cũ.
5. **Xoay thiết bị:** kiểm tra collector của View cũ bị hủy và collector của View mới được tạo đúng một lần.
6. **Bật chế độ lỗi nguồn dữ liệu:** xác minh lỗi được hiển thị đúng, collector không nhân đôi hay khởi động công việc vô hạn khi màn hình thay đổi trạng thái.

Để đánh giá đúng, đối chiếu log với sự kiện Lifecycle quan sát trên thiết bị. Không dựa vào số log “Collector bắt đầu” độc lập với thao tác vì mỗi vòng STOP → START hợp lệ **sẽ tạo một lượt bắt đầu mới**. Đừng ghi token, dữ liệu người dùng hoặc thông tin nhạy cảm vào Logcat.

## 10. Bài thực hành: sửa màn hình nhận trạng thái đồng bộ

**Tình huống:** Ứng dụng Android dùng Fragment để hiển thị số công việc từ Room và trạng thái đồng bộ do WorkManager quản lý. ViewModel đã cung cấp hai `StateFlow`:

- `tasks: StateFlow<List<TaskEntity>>`, danh sách công việc hiện tại.
- `syncStatus: StateFlow<String>`, mô tả trạng thái đồng bộ.

Màn hình dùng hai hàm cập nhật View là `renderTasks(tasks)` và `renderSyncStatus(status)`, được gọi khi View đang tồn tại. Nhưng code `onViewCreated()` hiện tại là:

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewModel.tasks.collect { tasks ->
        renderTasks(tasks)
    }
    viewModel.syncStatus.collect { status ->
        renderSyncStatus(status)
    }
}
```

**Yêu cầu:**

1. Chỉ ra **hai vấn đề chính** khi đặt hai collector như vậy.
2. Viết lại bằng `viewLifecycleOwner.repeatOnLifecycle(STARTED)` để cả hai Flow được thu thập song song.
3. Mô tả chuyện gì xảy ra khi người dùng bấm Home rồi mở lại: collector UI, giá trị StateFlow và công việc Worker đang chạy.
4. Nếu chuyển màn hình sang Compose, viết cách đọc `tasks`/`syncStatus` mà không cần tự tạo block `repeatOnLifecycle`.
5. Nêu ba dấu hiệu trong log hoặc UI chứng minh việc START → STOP → START diễn ra đúng và không tạo collector trùng.

### Tự đối chiếu sau khi thực hiện

**1. Hai lỗi:** `lifecycleScope.launch` không tự ngừng collect khi STOP; ngoài ra, `tasks.collect` thường không kết thúc nên lệnh `syncStatus.collect` đặt sau nó không có cơ hội chạy.

**2. Sửa cách thu thập trong Fragment:**

```kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        launch {
            viewModel.tasks.collect { tasks ->
                renderTasks(tasks)
            }
        }
        launch {
            viewModel.syncStatus.collect { status ->
                renderSyncStatus(status)
            }
        }
    }
}
```

**3. Khi ứng dụng vào nền:** cả hai collector bị hủy khi Lifecycle xuống dưới STARTED; `StateFlow` trong ViewModel vẫn giữ trạng thái mới nhất. WorkManager quản lý công việc đồng bộ độc lập với việc UI có đang collect hay không. Khi màn hình START trở lại, cả hai collector mới bắt đầu và nhận trạng thái hiện tại.

**4. Trong Compose:**

```kotlin
@Composable
fun TasksDashboard(viewModel: DashboardViewModel) {
    val tasks by viewModel.tasks.collectAsStateWithLifecycle()
    val syncStatus by viewModel.syncStatus.collectAsStateWithLifecycle()

    Text(text = "Có ${tasks.size} công việc")
    Text(text = "Đồng bộ: $syncStatus")
}
```

Đây là phần thân composable minh họa; giả sử đã import `Composable`, `getValue`, `Text`, `collectAsStateWithLifecycle` và khai báo `DashboardViewModel`. Mỗi `collectAsStateWithLifecycle` quản lý một bộ thu theo vòng đời.

**5. Bằng chứng:** (a) một cặp log bắt đầu/kết thúc tương ứng mỗi lần màn hình START/STOP; (b) khi STOP, View không tiếp tục nhận cập nhật; (c) khi START lại, cả hai trường hiển thị trạng thái mới nhất mà không cập nhật lặp do hai collector cùng tồn tại.

## Ghi nhớ

**`lifecycleScope` xác định coroutine sống đến khi Lifecycle DESTROYED; `repeatOnLifecycle(STARTED)` giới hạn khoảng thời gian thực hiện thu thập Flow ở khi màn hình thực sự cần nó.** Với Fragment, phải gắn với **`viewLifecycleOwner`** để tránh giữ View cũ. Nhiều Flow cần được thu thập song song trong các coroutine con; cold Flow có thể khởi chạy lại upstream, còn StateFlow cung cấp giá trị mới nhất. Trong Jetpack Compose, hãy ưu tiên `collectAsStateWithLifecycle()` cho dữ liệu UI. Quá trình đồng bộ bền vững với WorkManager vẫn có vòng đời riêng với collector hiển thị.

### Tài liệu tham khảo chính thức

- [Android Developers — Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): hướng dẫn `repeatOnLifecycle` và `collectAsStateWithLifecycle`.
- [Android Developers — Use Kotlin coroutines with lifecycle-aware components (Views)](https://developer.android.com/topic/libraries/architecture/views/coroutines-views): Fragment, thu thập song song và `flowWithLifecycle`.
- [Android Developers — Lifecycle.repeatOnLifecycle API](https://developer.android.com/reference/kotlin/androidx/lifecycle/Lifecycle): trạng thái hợp lệ, cách hủy/khởi chạy lại và chạy tuần tự.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): sự khác biệt giữa các luồng nóng và kết hợp với vòng đời UI.
- [Android Developers — collectAsStateWithLifecycle API](https://developer.android.com/reference/kotlin/androidx/lifecycle/compose/collectAsStateWithLifecycle.composable): cách chuyển Flow thành Compose State.
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): quan sát trạng thái trong Compose.
