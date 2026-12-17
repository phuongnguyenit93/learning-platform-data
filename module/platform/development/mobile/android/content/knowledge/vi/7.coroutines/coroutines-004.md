# Dùng viewModelScope và phạm vi tác vụ theo chủ sở hữu

**Chương:** Coroutine  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Chọn đúng `CoroutineScope` cho từng công việc, sử dụng `viewModelScope` trong ViewModel, xử lý hủy tác vụ và phân biệt công việc của màn hình với công việc cần tiếp tục ngoài màn hình.

Trong ứng dụng Android, những thao tác như tải danh sách bài học, quan sát Room, đồng bộ dữ liệu và lưu thay đổi đều có thể chạy bất đồng bộ. Tuy nhiên, không phải mọi tác vụ đều có vòng đời giống nhau. Khi người dùng rời một màn hình, tác vụ chỉ phục vụ màn hình đó thường nên dừng; còn một lần đồng bộ dữ liệu quan trọng có thể cần tiếp tục ngay cả khi màn hình không còn tồn tại.

**Câu hỏi cốt lõi:** *Ai sở hữu tác vụ này, và khi nào quyền sở hữu đó kết thúc?* Coroutine scope giúp diễn đạt câu trả lời bằng mã nguồn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quan hệ giữa `CoroutineScope`, `Job`, coroutine con và **structured concurrency**.
2. Dùng `viewModelScope.launch` để thực hiện công việc bất đồng bộ phục vụ trạng thái của một ViewModel.
3. Mô tả thời điểm `viewModelScope` bị hủy và phân biệt **recomposition**, **thay đổi cấu hình**, **điều hướng khỏi màn hình** và **process death**.
4. Chọn giữa `viewModelScope`, `lifecycleScope`, `LaunchedEffect`, `rememberCoroutineScope`, phạm vi ứng dụng và WorkManager.
5. Trình bày trạng thái kết quả bằng `StateFlow` và thu thập an toàn trong Jetpack Compose.
6. Hủy lần tải cũ khi người dùng yêu cầu tải mới, xử lý `CancellationException` đúng cách và giữ tác vụ *main-safe*.
7. Kiểm thử coroutine của ViewModel bằng `kotlinx-coroutines-test`.

**Điều kiện thực hành:** Đã biết Kotlin cơ bản, `suspend fun`, `launch`, `delay`, giao diện Compose và khái niệm ViewModel. Bài dùng repository mô phỏng để có thể chạy mà chưa cần cấu hình mạng, Room hoặc WorkManager.

## 2. CoroutineScope không chỉ là nơi gọi launch

Một coroutine chạy trong một **context** gồm các thành phần như `Job` và `CoroutineDispatcher`. `CoroutineScope` giữ context đó và cung cấp một điểm bắt đầu có tổ chức cho coroutine:

```kotlin
scope.launch {
    val result = repository.loadData()
    showResult(result)
}
```

Trong ví dụ trên, `scope` được viết như một biến đã có sẵn. Điều quan trọng là phạm vi đó **thuộc về ai**. Nếu scope bị hủy, các coroutine con đang hoạt động trong scope thường cũng nhận yêu cầu hủy.

### 2.1. Structured concurrency: cha quản lý con

```text
Chủ sở hữu (ví dụ: một ViewModel)
               |
               v
       CoroutineScope + Job
               |
        +------+-------+
        |              |
      Job A          Job B
        |              |
     Job A.1        Job B.1
```

Hình dung mỗi tác vụ được khởi tạo thông qua `launch` hoặc `async` trong một scope là một coroutine con của `Job` thích hợp trong cây công việc. Khi hủy phạm vi cha, việc hủy được truyền xuống các con; những hàm suspending hợp tác với cơ chế hủy sẽ dừng sớm.

Đây là **structured concurrency**: công việc có phạm vi quản lý, quan hệ cha–con và cách kết thúc dự đoán được. Nó giúp giảm các tác vụ bị bỏ quên sau khi màn hình đã biến mất.

Không nên coi `launch` là một lệnh “đẩy mọi việc ra nền”. Coroutine chạy trên dispatcher nào phụ thuộc context của scope và context được truyền khi khởi tạo. `viewModelScope` mặc định làm việc với **Main dispatcher** trên Android.

### 2.2. Job, launch và async

| Thành phần | Vai trò | Khi sử dụng |
| --- | --- | --- |
| `Job` | Theo dõi vòng đời coroutine, cho phép `cancel()` và `join()`. | Giữ tham chiếu để dừng một tác vụ cụ thể. |
| `launch` | Khởi chạy coroutine, trả `Job`; kết quả được xử lý bằng cập nhật trạng thái hoặc hiệu ứng. | Tải dữ liệu cho màn hình, phản hồi sự kiện người dùng. |
| `async` | Khởi chạy coroutine trả `Deferred<T>` để lấy kết quả qua `await()`. | Tính toán/tải các kết quả độc lập cần kết hợp. |
| `coroutineScope { }` | Tạo phạm vi con và chờ công việc con kết thúc; lỗi con có thể hủy cả nhóm. | Nhóm các thao tác có chung điều kiện thành công/thất bại. |
| `supervisorScope { }` | Tạo phạm vi con có cơ chế giám sát để lỗi một con không tự động hủy con còn lại. | Nhóm tác vụ độc lập cần xử lý lỗi riêng. |

Ví dụ với hai thao tác phải cùng hoàn tất:

```kotlin
suspend fun loadPage(
    repository: PageRepository
): PageData = kotlinx.coroutines.coroutineScope {
    val profile = async { repository.loadProfile() }
    val lessons = async { repository.loadLessons() }
    PageData(
        profile = profile.await(),
        lessons = lessons.await()
    )
}
```

Ở ví dụ này, `PageRepository` và `PageData` là các kiểu minh họa của một dự án có hai nguồn dữ liệu. Nếu một nhánh thất bại, `coroutineScope` sẽ không trả dữ liệu kết hợp như thành công và sẽ hủy các nhánh còn lại theo quy tắc structured concurrency. Cách sử dụng `async` ở đây cần nằm **bên trong hàm suspend** hoặc coroutine thích hợp, không tự tạo `GlobalScope`.

## 3. Chọn phạm vi theo chủ sở hữu

Trong Android, nhiều thành phần cùng tồn tại nhưng mỗi thành phần quản lý một vòng đời khác nhau.

| Phạm vi | Chủ sở hữu và khi nào hủy | Việc phù hợp | Việc cần cân nhắc |
| --- | --- | --- | --- |
| **`viewModelScope`** | Một `ViewModel` cụ thể; tự hủy khi ViewModel được **clear**. | Tải dữ liệu phục vụ màn hình, cập nhật `StateFlow`, xử lý hành động của màn hình. | Không bảo đảm công việc tiếp tục khi ViewModel bị xóa hoặc tiến trình bị kết thúc. |
| **`lifecycleScope`** | Một `LifecycleOwner` như Activity/Fragment; hủy khi lifecycle đạt `DESTROYED`. | Phản ứng với sự kiện UI, thu thập flow trong `repeatOnLifecycle`. | Không mặc định tạm dừng khi Activity chỉ `STOPPED`. |
| **`viewLifecycleOwner.lifecycleScope`** | Vòng đời **view** của Fragment; hủy khi view bị destroy. | Công việc thao tác vào view/binding của Fragment. | Không dùng Fragment `lifecycleScope` nếu coroutine còn giữ tham chiếu view đã bị hủy. |
| **`LaunchedEffect(key)`** | Một hiệu ứng của composable; hủy khi composable rời Composition hoặc key thay đổi. | Hiệu ứng giao diện, animation, gọi suspend API gắn với một lần hiện diện của composable. | Không phù hợp để sở hữu thao tác nghiệp vụ cần tiếp tục dù UI được dựng lại. |
| **`rememberCoroutineScope()`** | Composable gọi hàm; hủy khi composable rời Composition. | Snackbar, animation, thao tác suspend từ callback UI. | Không dùng để giữ việc của repository lâu hơn màn hình. |
| **Phạm vi bên ngoài ViewModel được tiêm vào tầng dữ liệu** | Chủ sở hữu rộng hơn, thường là đối tượng sống cùng tiến trình; hủy theo quy ước của ứng dụng. | Công việc nên tiếp tục sau khi một màn hình mất đi **trong khi tiến trình còn chạy**. | Không bảo đảm chạy qua process death; phải quản lý scope và lỗi rõ ràng. |
| **WorkManager** | Công việc bền vững do hệ thống lập lịch theo ràng buộc và chính sách. | Đồng bộ có thể hoãn, cần retry và cần duy trì yêu cầu công việc qua việc đóng màn hình hoặc process death. | Thời điểm thực thi do hệ thống điều phối; không dành cho phản hồi giao diện tức thì. |

Nguyên tắc chọn phạm vi: **chọn chủ sở hữu nhỏ nhất nhưng vẫn bao trùm toàn bộ thời gian tác vụ cần sống**. Nếu một tác vụ phải kéo dài hơn một màn hình, hãy thể hiện yêu cầu đó trong thiết kế thay vì lén dùng `GlobalScope`.

### 3.1. Vì sao ViewModel là chủ sở hữu phù hợp cho tác vụ màn hình?

Một ViewModel giữ trạng thái và logic trình bày để màn hình tái sử dụng được khi Activity bị tái tạo do xoay màn hình hoặc thay đổi cấu hình. `viewModelScope` đi theo chính ViewModel đó, vì thế công việc tải dữ liệu **thường vẫn tiếp tục qua thay đổi cấu hình** khi ViewModel được giữ lại.

Tuy nhiên, ViewModel **không sống vĩnh viễn**:

- Nếu Activity là `ViewModelStoreOwner` và Activity thực sự kết thúc, ViewModel bị clear.
- Nếu ViewModel thuộc một `NavBackStackEntry`, nó thường bị clear khi entry đó bị loại khỏi back stack.
- Với Compose, phạm vi cụ thể phụ thuộc `ViewModelStoreOwner` tại nơi bạn lấy ViewModel và cách điều hướng quản lý owner. Việc một composable đơn lẻ recompose **không tự làm ViewModel bị clear**.
- Khi **tiến trình ứng dụng bị hệ thống kết thúc**, coroutine đang chạy không thể tiếp tục như một tiến trình riêng. Trạng thái trong bộ nhớ và Job cũ không được bảo tồn.

Ví dụ trình tự:

```text
Mở màn hình danh sách
  -> tạo hoặc lấy lại LessonsViewModel
  -> viewModelScope tải dữ liệu
      -> xoay màn hình: ViewModel được giữ lại, tác vụ tiếp tục
      -> bấm Home: Activity có thể STOPPED, ViewModel chưa chắc bị clear
      -> điều hướng pop màn hình khỏi back stack: ViewModel của entry bị clear
           -> viewModelScope cancel các Job còn chạy
      -> hệ thống kill process: không có Job trong bộ nhớ nào còn chạy
```

Không nên suy ra rằng `viewModelScope` dừng ngay mỗi khi màn hình chuyển sang nền. Nó gắn với **ViewModel**, không đồng nghĩa với trạng thái `STARTED`/`STOPPED` của Activity.

## 4. Thiết lập thư viện cần thiết

Trong dự án Compose có ViewModel, kiểm tra các phụ thuộc tương thích trong Gradle:

- **`androidx.lifecycle:lifecycle-viewmodel`**: cung cấp ViewModel và `viewModelScope` ở các bản AndroidX Lifecycle hiện hành. Ở những bộ thư viện cũ, ví dụ trước 2.8.0, phạm vi này từng được cung cấp qua `lifecycle-viewmodel-ktx`.
- **`androidx.lifecycle:lifecycle-viewmodel-compose`**: tích hợp `viewModel()` với Compose.
- **`androidx.lifecycle:lifecycle-runtime-compose`**: cung cấp `collectAsStateWithLifecycle()`.
- **`org.jetbrains.kotlinx:kotlinx-coroutines-android`**: thành phần dispatcher Android cho Kotlin Coroutines, nếu chưa được các phụ thuộc hiện tại mang vào.
- **`org.jetbrains.kotlinx:kotlinx-coroutines-test`**: dùng trong `testImplementation` để kiểm thử coroutine có kiểm soát.

Các phiên bản phải tương thích với Kotlin, Compose, Android Gradle Plugin và AndroidX Lifecycle mà dự án đang sử dụng. Hãy lấy phiên bản từ **version catalog** hoặc cấu hình dự án thực tế; không sao chép số phiên bản cũ từ một ví dụ rồi trộn tùy ý. Với AndroidX Lifecycle đời mới, `viewModelScope` cho phép **thay thế scope qua constructor** của ViewModel, hữu ích trong kiểm thử.

Các import thường dùng:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
```

## 5. Bài thực hành hoàn chỉnh: tải danh sách bài học trong ViewModel

**Tình huống:** Ứng dụng học Android có màn hình danh sách bài. Người dùng bấm **Tải lại**; lần tải trước có thể chưa xong. Khi ViewModel bị clear, không cần tiếp tục tải chỉ để cập nhật màn hình đã biến mất.

Ta sẽ xây dựng dữ liệu mẫu với `delay` để nhìn được hành vi coroutine mà không phải thiết lập mạng. Khi dùng API thật, thay repository mô phỏng bằng repository gọi Retrofit hoặc đọc Room.

### 5.1. Khai báo dữ liệu và repository

Tạo một tệp Kotlin, ví dụ `LessonsViewModel.kt`, cùng package của dự án:

```kotlin
package com.example.learning

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class Lesson(
    val id: Int,
    val title: String
)

interface LessonRepository {
    suspend fun loadLessons(): List<Lesson>
}

class DemoLessonRepository(
    private val simulateNetworkError: Boolean = false
) : LessonRepository {
    override suspend fun loadLessons(): List<Lesson> {
        // Giả lập một lời gọi bất đồng bộ: delay không chặn UI thread.
        delay(800)

        if (simulateNetworkError) {
            throw IOException("Không thể tải dữ liệu mẫu")
        }

        return listOf(
            Lesson(1, "Kotlin cơ bản"),
            Lesson(2, "Coroutine và ViewModel"),
            Lesson(3, "Room và dữ liệu cục bộ")
        )
    }
}

sealed interface LessonsUiState {
    object Idle : LessonsUiState
    object Loading : LessonsUiState
    data class Success(val lessons: List<Lesson>) : LessonsUiState
    data class Error(val message: String) : LessonsUiState
}

class LessonsViewModel(
    private val repository: LessonRepository = DemoLessonRepository()
) : ViewModel() {

    private val _uiState =
        MutableStateFlow<LessonsUiState>(LessonsUiState.Idle)

    val uiState: StateFlow<LessonsUiState> = _uiState.asStateFlow()

    private var loadJob: Job? = null

    init {
        refresh()
    }

    fun refresh() {
        // Chính sách bài thực hành: chỉ quan tâm lần yêu cầu mới nhất.
        loadJob?.cancel()

        loadJob = viewModelScope.launch {
            _uiState.value = LessonsUiState.Loading

            try {
                val lessons = repository.loadLessons()
                _uiState.value = LessonsUiState.Success(lessons)
            } catch (error: IOException) {
                // Bắt loại lỗi mà data source có thể phát sinh.
                _uiState.value = LessonsUiState.Error(
                    error.message ?: "Không thể tải bài học"
                )
            }
            // Không bắt CancellationException ở đây:
            // coroutine đã bị hủy phải được phép kết thúc.
        }
    }
}
```

**Giải thích theo thứ tự chạy:**

1. `LessonsViewModel` là chủ sở hữu màn hình; `viewModelScope.launch` tạo Job con của scope đó.
2. `init { refresh() }` khởi tạo lần tải đầu tiên khi ViewModel được tạo, thay vì chạy tải lại mỗi khi Compose recompose.
3. `_uiState` có thể thay đổi bên trong ViewModel; bên ngoài chỉ nhìn thấy `StateFlow` qua `asStateFlow()`.
4. `loadJob?.cancel()` yêu cầu dừng lần tải trước nếu người dùng tải lại. Vì `delay(800)` là hàm có hỗ trợ cancellation, lần tải cũ sẽ ngừng trước khi ghi kết quả đã lỗi thời.
5. Khi repository trả về, ViewModel công bố `Success`; nếu phát sinh `IOException`, công bố `Error`. Lỗi `CancellationException` sẽ tiếp tục truyền ra khỏi coroutine để cơ chế hủy hoạt động.
6. Nếu ViewModel bị clear, scope sẽ bị hủy; những tác vụ `loadLessons()` còn chạy sẽ được yêu cầu hủy mà không cần tự gọi `onCleared()` chỉ để hủy `viewModelScope`.

Ở đây `loadJob` chỉ xử lý chính sách **“lần mới thay thế lần cũ”**. Nó không thay thế vòng đời chung của ViewModel. Nếu có hai việc **độc lập** (ví dụ tải danh mục và kiểm tra quyền truy cập) thì không nên tự động hủy công việc này khi khởi chạy việc kia.

**Lưu ý:** Ví dụ dùng repository mặc định để dễ chạy trong mẫu dự án. Khi xây dựng sản phẩm thật, nên truyền repository qua dependency injection hoặc `ViewModelProvider.Factory` để dễ thay bằng nguồn dữ liệu thật và kiểm thử.

### 5.2. Hiển thị StateFlow bằng Compose

Trong tệp composable của màn hình, bạn có thể viết:

```kotlin
package com.example.learning

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@Composable
fun LessonsScreen(
    vm: LessonsViewModel = viewModel()
) {
    val state by vm.uiState.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(20.dp)) {
        Button(onClick = { vm.refresh() }) {
            Text("Tải lại")
        }

        when (val current = state) {
            LessonsUiState.Idle -> Text("Chưa tải bài học")
            LessonsUiState.Loading -> CircularProgressIndicator()
            is LessonsUiState.Success -> {
                current.lessons.forEach { lesson ->
                    Text(lesson.title)
                }
            }
            is LessonsUiState.Error -> {
                Text("Có lỗi: " + current.message)
            }
        }
    }
}
```

Gọi `LessonsScreen()` từ nội dung Compose của Activity hoặc từ destination của Navigation Compose. Vì dữ liệu mẫu trả sau khoảng 800 ms, bạn sẽ thấy **Loading** trước khi danh sách xuất hiện.

Trong Compose, `collectAsStateWithLifecycle()` thu thập `StateFlow` theo trạng thái vòng đời của UI trên Android; khi lifecycle xuống dưới trạng thái tối thiểu (mặc định là `STARTED`), việc thu thập được dừng và tiếp tục khi thích hợp. **Điều đó không tự hủy `viewModelScope`**: coroutine tải dữ liệu trong ViewModel có vòng đời riêng và có thể vẫn chạy.

So sánh hai câu:

- **ViewModel tạo dữ liệu:** `viewModelScope.launch { ... }`.
- **Compose quan sát dữ liệu:** `uiState.collectAsStateWithLifecycle()`.

Sự phân chia này khiến ViewModel độc lập với việc composable xuất hiện hoặc được vẽ lại bao nhiêu lần.

### 5.3. Quan sát hành vi khi tải lại và rời màn hình

Chạy ứng dụng và thử:

1. Mở màn hình → quan sát `Loading` → danh sách gồm ba bài.
2. Bấm **Tải lại** liên tiếp trong thời gian ngắn → lần tải trước bị hủy; kết quả thuộc lần tải mới nhất.
3. Xoay thiết bị trong lúc tải nếu màn hình đang sử dụng cùng `ViewModelStoreOwner` còn được giữ lại → ViewModel và Job hiện tại được tái sử dụng.
4. Điều hướng để loại destination đang sở hữu ViewModel khỏi navigation back stack → ViewModel được clear; lần tải chưa hoàn tất bị hủy.
5. Thử đặt `DemoLessonRepository(simulateNetworkError = true)` vào ViewModel qua factory/khởi tạo riêng trong môi trường thử nghiệm → UI chuyển sang `Error` thay vì treo `Loading`.

Lưu ý: khi bạn chỉ chuyển một màn hình tạm thời sang nền, chưa chắc ViewModel đã bị clear. Đừng dùng thao tác bấm Home để khẳng định rằng Job trong `viewModelScope` đã dừng.

## 6. Thực thi trên dispatcher phù hợp: scope không tự chuyển tác vụ sang IO

Mặc định trên Android, `viewModelScope` dùng `SupervisorJob` và `Dispatchers.Main.immediate`. Vì thế, đoạn sau vẫn chặn UI:

```kotlin
// Không nên làm:
viewModelScope.launch {
    val bytes = blockingFileApi.readAllBytes() // API đồng bộ, có thể chặn thread
    updateState(bytes)
}
```

`launch` tạo coroutine nhưng **không biến lời gọi chặn thành non-blocking**. Đặt chuyển dispatcher tại tầng thực hiện thao tác:

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class FileLessonRepository(
    private val blockingFileApi: BlockingFileApi,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO
) {
    suspend fun loadBytes(): ByteArray =
        withContext(ioDispatcher) {
            blockingFileApi.readAllBytes()
        }
}
```

`BlockingFileApi` là giao diện minh họa cho một API đọc tệp đồng bộ. Khi xây dựng dự án, thay bằng API thực và xử lý lỗi I/O theo hợp đồng của API đó. Tiêm `CoroutineDispatcher` giúp unit test không bị phụ thuộc vào thread pool thực.

Một repository cung cấp `suspend fun` nên hướng tới tính chất **main-safe**: người gọi từ main thread không cần tự đoán có phải `withContext(IO)` hay không. Những API như Retrofit suspend hoặc Room suspend/Flow đã cung cấp xử lý bất đồng bộ phù hợp với cơ chế riêng; không mặc định bọc mọi lời gọi suspend bằng `Dispatchers.IO` một lần nữa.

| Công việc | Dispatcher/thực thi gợi ý | Giải thích |
| --- | --- | --- |
| Chuyển trạng thái UI đơn giản, xử lý event | Main | Tính toán nhẹ, không chặn. |
| Gọi API đọc tệp/SDK đồng bộ có thể chặn | `Dispatchers.IO` trong tầng dữ liệu | Dành cho công việc chờ I/O. |
| Tính toán CPU lớn (parse nặng, biến đổi ảnh phức tạp) | `Dispatchers.Default` trong tầng xử lý | Tránh làm nghẽn main thread. |
| Retrofit/Room đã cung cấp `suspend`/`Flow` | Theo hợp đồng thư viện | Tránh chuyển dispatcher trùng lặp không cần thiết. |

## 7. Cancellation: hủy đúng và xử lý ngoại lệ đúng

### 7.1. Hủy mang tính hợp tác

Gọi `job.cancel()` hoặc hủy scope sẽ đặt Job vào trạng thái hủy. Coroutine dừng tại một điểm hợp tác, chẳng hạn `delay`, `await`, `withContext`, thao tác channel/Flow hoặc lệnh kiểm tra trạng thái hủy.

Ví dụ:

```kotlin
viewModelScope.launch {
    try {
        repeat(100) { index ->
            delay(100) // Điểm hủy được hỗ trợ
            println("Đã xử lý bước " + index)
        }
    } finally {
        println("Kết thúc hoặc bị hủy")
    }
}
```

Ngược lại, một vòng lặp CPU kéo dài không có điểm suspending có thể tiếp tục chạy dù Job đã bị hủy:

```kotlin
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

suspend fun calculateLargeBatch() {
    for (index in 0 until 10_000_000) {
        if (index % 1_000 == 0) {
            currentCoroutineContext().ensureActive()
        }
        // Tính toán ngắn cho một phần tử...
    }
}
```

`ensureActive()` ném `CancellationException` khi Job đã bị hủy. Với một thuật toán CPU dài, có thể kết hợp `isActive`, `ensureActive()` hoặc `yield()` tùy trường hợp, và đặt phép tính trên dispatcher phù hợp.

### 7.2. Không nuốt CancellationException

Lỗi thường gặp:

```kotlin
viewModelScope.launch {
    try {
        repository.loadLessons()
    } catch (error: Exception) {
        // Sai khi muốn giữ cancellation: nhánh này bắt cả CancellationException.
        showError(error.message ?: "Lỗi")
    }
}
```

Nếu cần bắt lỗi rộng vì yêu cầu cụ thể, phải cho tín hiệu hủy tiếp tục lan truyền:

```kotlin
import kotlinx.coroutines.CancellationException

viewModelScope.launch {
    try {
        val result = repository.loadLessons()
        updateUi(result)
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        reportExpectedFailure(error)
    }
}
```

Các hàm `showError`, `updateUi` và `reportExpectedFailure` ở hai ví dụ trên là hàm minh họa do ứng dụng định nghĩa. Trong code sản phẩm, **ưu tiên bắt ngoại lệ dự kiến cụ thể** (ví dụ `IOException`) và chuyển lỗi thành trạng thái nghiệp vụ; bắt mọi `Exception` mà không phân loại có thể che lỗi lập trình.

### 7.3. SupervisorJob không đồng nghĩa mọi lỗi đều vô hại

`viewModelScope` mặc định có `SupervisorJob` để một coroutine con gặp lỗi không tự động hủy mọi coroutine con độc lập khác. Nhưng **ngoại lệ chưa được xử lý trong coroutine được khởi chạy bằng `launch` vẫn có thể dẫn tới crash của ứng dụng**.

Vì vậy:

1. Xác định những lỗi dự kiến ở ranh giới repository/use case.
2. Chuyển chúng thành trạng thái UI hoặc giá trị kết quả có nghĩa.
3. Để `CancellationException` tiếp tục lan truyền.
4. Chỉ dùng `supervisorScope` khi các tác vụ con có thể thất bại độc lập và mỗi nhánh có cơ chế xử lý lỗi phù hợp.

### 7.4. Cleanup khi coroutine bị hủy

`finally` có thể dùng để giải phóng tài nguyên:

```kotlin
viewModelScope.launch {
    val resource = openResource()
    try {
        useResource(resource)
    } finally {
        resource.close()
    }
}
```

Trong ví dụ, `openResource`, `useResource` và `close` đại diện API quản lý tài nguyên thực tế. Nếu cleanup cần **gọi hàm suspending**, có thể cần một đoạn `withContext(NonCancellable)` *rất ngắn* để hoàn tất giải phóng tài nguyên. Không dùng `NonCancellable` để duy trì tải mạng hoặc nghiệp vụ dài, vì như vậy phá vỡ ý định hủy của chủ sở hữu.

## 8. Phạm vi UI: lifecycleScope, LaunchedEffect và rememberCoroutineScope

### 8.1. Fragment/Activity và repeatOnLifecycle

Với UI dựa trên Views, nên thu thập một Flow trong các trạng thái lifecycle phù hợp:

```kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

// Trong onViewCreated() của Fragment:
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
```

`render(state)` là hàm cập nhật Views do Fragment cung cấp; `viewModel` là đối tượng được lấy theo owner phù hợp. `repeatOnLifecycle` **khởi chạy lại khối thu thập** khi đạt trạng thái tối thiểu và **hủy khối đó** khi xuống dưới trạng thái ấy; `lifecycleScope` bên ngoài chỉ kết thúc khi `LifecycleOwner` bị destroy.

Điều này phù hợp với việc hiển thị dữ liệu khi UI thực sự có thể quan sát. Nó không yêu cầu ViewModel phải hủy công việc tải dữ liệu mỗi lần Fragment `STOPPED`.

### 8.2. LaunchedEffect

Trong Compose, một hiệu ứng phục vụ riêng composable:

```kotlin
@Composable
fun WelcomeBanner(userId: String) {
    LaunchedEffect(userId) {
        // Ví dụ gọi suspend API ngắn liên quan đến hiệu ứng khi userId đổi.
        trackVisibleBanner(userId)
    }
}
```

`trackVisibleBanner` là hàm suspend minh họa. Khi `userId` đổi, `LaunchedEffect` hủy coroutine cũ và khởi chạy lại. Khi composable rời Composition, coroutine của hiệu ứng bị hủy. Nếu đây là thao tác ghi nhận sự kiện bắt buộc phải gửi đến server dù UI biến mất, cần chọn cơ chế lưu/đồng bộ bền vững hơn.

Không đặt `viewModel.refresh()` trong thân composable ngoài event/effect; thân composable có thể chạy lại nhiều lần:

```kotlin
@Composable
fun Example(vm: LessonsViewModel = viewModel()) {
    // Không đặt vm.refresh() trực tiếp ở đây.
    // Ví dụ chính đã gọi refresh() trong init của ViewModel.
}
```

### 8.3. rememberCoroutineScope

Nếu người dùng bấm nút để mở Snackbar, callback `onClick` không phải hàm suspend. Dùng một scope gắn với composable:

```kotlin
import androidx.compose.material3.Button
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import kotlinx.coroutines.launch

@Composable
fun SnackbarExample() {
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { innerPadding ->
        Button(
            onClick = {
                scope.launch {
                    snackbarHostState.showSnackbar("Đã lưu nháp")
                }
            },
            modifier = Modifier.padding(innerPadding)
        ) {
            Text("Thông báo")
        }
    }
}
```

Nếu composable bị loại khỏi Composition, `rememberCoroutineScope` sẽ được hủy và snackbar hiện tại không cần tiếp tục. **Một thao tác lưu dữ liệu thực sự** nên được ViewModel/repository quản lý; snackbar chỉ phản ánh kết quả của thao tác đó.

## 9. Flow, Room và mối quan hệ với ViewModel

Ứng dụng Android thường quan sát dữ liệu liên tục từ **Room**. Nếu DAO cung cấp `Flow<List<LessonEntity>>`, ViewModel có thể chuyển nó thành `StateFlow`:

```kotlin
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class RoomLessonsViewModel(
    dao: LessonsDao
) : ViewModel() {
    val lessons: StateFlow<List<LessonEntity>> =
        dao.observeLessons().stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = emptyList()
        )
}
```

Ở đây `LessonsDao` và `LessonEntity` là các kiểu minh họa của tầng Room, chưa được định nghĩa trong bài. Mẫu này áp dụng khi `dao.observeLessons()` trả về Flow tương ứng.

Cần phân biệt:

- `viewModelScope` xác định **thời gian tối đa** của việc chia sẻ Flow khi ViewModel còn tồn tại.
- `SharingStarted.WhileSubscribed(5_000)` kiểm soát **khi nào upstream được thu thập** dựa trên subscriber; nó có thể tạm dừng upstream sau khoảng 5 giây không còn subscriber, trong khi ViewModel vẫn tồn tại.
- `collectAsStateWithLifecycle()` ở UI quyết định khi nào composable thu thập StateFlow theo vòng đời hiện tại.

Ba cơ chế này phối hợp với nhau nhưng không thay thế nhau. Một `StateFlow` chứa dữ liệu có thể giữ giá trị gần nhất dù upstream tạm ngừng; `WhileSubscribed` cũng không biến quá trình xử lý thành một tác vụ bền vững qua process death.

## 10. Khi tác vụ phải sống lâu hơn ViewModel

Lựa chọn scope phải xuất phát từ **cam kết hoàn thành công việc**.

### 10.1. Tác vụ chỉ phục vụ một màn hình

Ví dụ: tải danh sách bài học hiện tại, lọc kết quả tìm kiếm, đọc chi tiết hồ sơ cho màn hình.

**Sở hữu bởi:** ViewModel. Khi màn hình bị xóa khỏi back stack và ViewModel bị clear, công việc này có thể hủy.

### 10.2. Tác vụ tiếp tục khi rời màn hình nhưng chỉ cần trong tiến trình hiện tại

Ví dụ: một thao tác cập nhật bộ nhớ đệm của ứng dụng được bắt đầu từ màn hình A; người dùng rời sang màn hình B nhưng việc hoàn tất vẫn hữu ích.

**Sở hữu bởi:** tầng dữ liệu có một `externalScope` được tiêm, do thành phần rộng hơn như application quản lý. Scope này phải có owner, quy tắc hủy, cách giám sát lỗi và cách kiểm thử rõ ràng. Không tự tạo `CoroutineScope(Job())` mới cho từng lần gọi mà không lưu và quản lý nó.

```kotlin
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch

class CacheRepository(
    private val externalScope: CoroutineScope,
    private val cache: CacheStore
) {
    fun refreshCacheInProcess() {
        externalScope.launch {
            cache.refresh()
        }
    }
}
```

`CacheStore` là API mô phỏng có hàm suspend `refresh()`. Kiểu thiết kế này **chỉ có ý nghĩa khi owner cấp externalScope thực sự quản lý và kiểm soát được các Job**. Nó không bảo đảm tác vụ sống qua việc hệ điều hành kết thúc tiến trình.

### 10.3. Tác vụ phải bền vững khi rời màn hình và có thể qua process death

Ví dụ: một thay đổi cần được đồng bộ lên server khi có mạng, có chính sách retry và cần tồn tại sau khi ứng dụng không còn trên màn hình.

**Sở hữu bởi:** WorkManager hoặc giải pháp tác vụ bền vững phù hợp. Một `CoroutineWorker` có thể thực hiện phần xử lý bằng suspend function; công việc được WorkManager quản lý theo request, ràng buộc mạng, retry và hạn chế hệ điều hành.

```kotlin
class SyncWorker(
    appContext: android.content.Context,
    params: androidx.work.WorkerParameters
) : androidx.work.CoroutineWorker(appContext, params) {
    override suspend fun doWork(): Result {
        return try {
            syncPendingData() // Hàm suspend của tầng dữ liệu (minh họa)
            Result.success()
        } catch (error: java.io.IOException) {
            Result.retry()
        }
    }
}
```

`syncPendingData()` là hàm minh họa do ứng dụng cần triển khai; WorkManager yêu cầu các dependency phù hợp và cấu hình worker thực tế. Việc trả `Result.retry()` phải dựa trên lỗi có thể khôi phục; lỗi dữ liệu vĩnh viễn cần chính sách khác. CoroutineWorker cũng có thể bị hủy khi hệ thống dừng công việc; phải để cơ chế hủy lan truyền đúng.

**WorkManager không biến công việc thành “chạy ngay và không bao giờ ngắt”.** Nó bảo tồn yêu cầu công việc để hệ thống có thể lên lịch lại theo chính sách, đồng thời tôn trọng ràng buộc và giới hạn thực thi. Nếu dữ liệu quan trọng cần tồn tại, hãy lưu trạng thái/công việc còn chờ vào cơ chế bền vững thay vì chỉ giữ trong RAM.

## 11. Những lỗi tổ chức scope thường gặp

| Cách viết / hiện tượng | Vấn đề | Hướng giải quyết |
| --- | --- | --- |
| `GlobalScope.launch { repository.load() }` từ ViewModel | Không có owner gắn với màn hình, khó hủy và kiểm thử. | Dùng `viewModelScope` hoặc inject scope có owner rộng hơn khi yêu cầu rõ. |
| Tạo `CoroutineScope(Dispatchers.IO)` mỗi lần bấm nút | Job không thuộc vòng đời ViewModel/Composition; dễ còn chạy khi màn hình biến mất. | Khởi chạy trong phạm vi phù hợp; chuyển dispatcher ở tầng dữ liệu. |
| `runBlocking { ... }` trên main thread | Chặn giao diện, dễ ANR. | Dùng `suspend`, `launch` và API main-safe. |
| Bắt `Exception` rồi bỏ qua lỗi hủy | Coroutine có thể tiếp tục phần xử lý không mong muốn. | Bắt loại lỗi cụ thể, hoặc rethrow `CancellationException`. |
| Thực hiện I/O đồng bộ trong `viewModelScope.launch` mặc định | `viewModelScope` chạy trên Main, I/O có thể treo UI. | Chuyển blocking I/O sang `Dispatchers.IO` trong repository. |
| Gọi `refresh()` trực tiếp ở thân composable | Recomposition có thể gây tải lại không kiểm soát. | Dùng `init` trong ViewModel, sự kiện UI hoặc `LaunchedEffect` khi đúng chủ sở hữu. |
| Lấy dữ liệu trong `lifecycleScope` rồi giữ nó khi Activity bị tái tạo | Tác vụ gắn với Activity cũ bị hủy khi destroyed, dù nghiệp vụ màn hình vẫn tiếp tục. | Đưa logic dữ liệu sang ViewModel nếu vòng đời yêu cầu. |
| Dùng `viewModelScope` để bảo đảm upload qua process death | Scope bị hủy khi owner hết vòng đời và không sống qua process death. | WorkManager cùng dữ liệu bền vững, nếu công việc cần lưu lịch và retry. |
| Cho nhiều lần `refresh` đồng thời ghi StateFlow | Kết quả cũ có thể ghi đè kết quả mới. | Hủy lần trước, `collectLatest` hoặc cơ chế phân biệt request mới nhất. |
| Tạo coroutine để cập nhật view của Fragment bằng `fragment.lifecycleScope` | Fragment có thể giữ lifecycle trong khi view đã bị hủy. | Dùng `viewLifecycleOwner.lifecycleScope` và `repeatOnLifecycle`. |

## 12. Kiểm thử viewModelScope

Trong unit test, không nên chờ đúng 800 ms theo thời gian thực. `kotlinx-coroutines-test` cung cấp scheduler thời gian ảo và các dispatcher kiểm thử; cần thay `Dispatchers.Main` vì `viewModelScope` dùng Main trên Android.

Ví dụ JUnit 4 kiểm tra ViewModel ở mục 5:

```kotlin
package com.example.learning

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class LessonsViewModelTest {
    @Test
    fun initialLoadPublishesSuccess() = runTest {
        Dispatchers.setMain(StandardTestDispatcher(testScheduler))
        try {
            val vm = LessonsViewModel(DemoLessonRepository())
            advanceUntilIdle() // Chạy coroutine và delay theo thời gian ảo.

            assertEquals(
                LessonsUiState.Success(
                    listOf(
                        Lesson(1, "Kotlin cơ bản"),
                        Lesson(2, "Coroutine và ViewModel"),
                        Lesson(3, "Room và dữ liệu cục bộ")
                    )
                ),
                vm.uiState.value
            )
        } finally {
            Dispatchers.resetMain()
        }
    }
}
```

Nếu dùng nhiều test, nên gom cấu hình `setMain`/`resetMain` vào **JUnit TestRule** để tất cả test được thiết lập và dọn dẹp nhất quán. Với AndroidX Lifecycle hiện hành hỗ trợ thay `viewModelScope` qua constructor, có thể inject `TestScope`/scope kiểm thử thay cho việc ghi đè Main trong trường hợp thích hợp.

**Tình huống nên kiểm thử thêm trong dự án thật:**

1. Repository trả dữ liệu thành công → trạng thái trở thành `Success`.
2. Repository ném `IOException` → `Error` có thông báo phù hợp.
3. Người dùng gọi `refresh()` lần thứ hai trước khi lần đầu hoàn tất → dữ liệu của lần cũ không ghi đè lần mới.
4. Job bị hủy → không biến trạng thái hủy thành lỗi hiển thị.
5. Nơi sở hữu ViewModel kết thúc → các tác vụ con dừng theo quy ước hủy.

Đối với tình huống thứ năm, cần test harness quản lý lifecycle/`ViewModelStore` hoặc scope có thể điều khiển bằng test; chỉ thay một biến boolean không chứng minh được ViewModel đã được clear.

## 13. Bài thực hành tự làm

**Bối cảnh:** Một ứng dụng ghi chú học Android dùng Kotlin, Compose và ViewModel. Danh sách ghi chú được đọc từ repository; sau đó có thể chuyển sang Room. Người dùng tìm kiếm theo từ khóa và thay đổi từ khóa liên tiếp. Bạn cần tránh giữ coroutine của truy vấn cũ sau khi màn hình bị loại khỏi navigation back stack.

**Dữ kiện bài tập:**

- Repository mô phỏng `search(query)` bằng `delay(1_500)` rồi trả những tiêu đề có chứa từ khóa (không phân biệt chữ hoa/chữ thường).
- Danh sách mẫu: `["Kotlin", "Coroutine", "Room", "WorkManager", "Jetpack Compose"]`.
- Trong giây đầu tiên, người dùng lần lượt nhập `"co"` rồi `"compose"`.
- Màn hình có `Searching`, `Success(items)`, `Error(message)` hoặc trạng thái tương ứng do bạn định nghĩa.
- Kết quả của lần tìm kiếm mới nhất phải được hiển thị; dữ liệu từ yêu cầu cũ không được ghi đè yêu cầu mới.

**Yêu cầu triển khai:**

1. Tạo `NotesSearchViewModel` sở hữu `StateFlow` chỉ đọc đối với UI và giữ một `Job?` cho yêu cầu đang chạy.
2. Viết `fun search(query: String)`: hủy Job cũ, kiểm tra chuỗi trống, cập nhật `Searching` và chạy repository bằng `viewModelScope.launch`.
3. Bảo đảm repository là suspend/main-safe; nếu dùng `delay` thì không cần tự chuyển `Dispatchers.IO`.
4. Dùng `collectAsStateWithLifecycle()` để hiển thị kết quả trong Compose.
5. Kiểm tra thao tác xoay màn hình và việc pop destination khỏi back stack; ghi nhận khi nào ViewModel vẫn tồn tại và khi nào nó bị clear.
6. Viết unit test dùng scheduler thời gian ảo cho trường hợp hai query liên tiếp và xác nhận chỉ kết quả `"compose"` được hiển thị.
7. Nêu cách thiết kế lại nếu bài toán đổi thành **đồng bộ toàn bộ ghi chú lên server ngay cả sau khi người dùng rời màn hình hoặc tiến trình bị kết thúc**.

### Gợi ý, tách khỏi đề bài

```kotlin
private var searchJob: Job? = null

fun search(query: String) {
    searchJob?.cancel()
    val normalized = query.trim()
    if (normalized.isEmpty()) {
        _uiState.value = SearchUiState.Success(emptyList())
        return
    }

    searchJob = viewModelScope.launch {
        _uiState.value = SearchUiState.Searching
        val result = repository.search(normalized)
        _uiState.value = SearchUiState.Success(result)
    }
}
```

Đây là **khung xử lý**, chưa phải chương trình hoàn chỉnh: `SearchUiState`, `repository` và `_uiState` phải được bạn khai báo; cần thêm xử lý lỗi dự kiến theo hợp đồng repository. Để giảm số truy vấn khi người dùng gõ nhanh, một hướng khác là dùng `StateFlow` của từ khóa kết hợp `debounce` và `mapLatest`/`flatMapLatest` với Flow, sau đó phát trạng thái UI phù hợp.

**Tự đối chiếu:**

- Chỉ yêu cầu mới nhất được quyền cập nhật kết quả hiện tại; không hiện lại dữ liệu của `"co"` sau khi `"compose"` đã được gửi.
- `delay(1_500)` không chặn main thread; không dùng `Thread.sleep` trên Main.
- Recomposition không tạo thêm yêu cầu tự phát.
- Hủy request cũ không bị hiển thị như lỗi mạng.
- Khi ViewModel thực sự bị clear, công việc liên quan đến màn hình bị hủy.
- Nếu chuyển sang đồng bộ cần bền vững, đề xuất dùng **WorkManager + lưu dữ liệu chờ đồng bộ** thay vì kỳ vọng `viewModelScope` sống qua process death.

## 14. Câu hỏi tự kiểm tra

**1. `viewModelScope` có bị hủy mỗi lần Compose recompose không?**  
Không. Recomposition không làm ViewModel bị clear. Scope được hủy khi ViewModel hết vòng đời theo `ViewModelStoreOwner`.

**2. Khi Activity bị xoay màn hình, mọi coroutine trong `viewModelScope` đều chạy lại từ đầu?**  
Không nhất thiết. Khi ViewModel được giữ qua thay đổi cấu hình, coroutine đang chạy vẫn thuộc cùng ViewModel. Chúng không tự chạy lại chỉ vì Activity được tạo lại.

**3. Vì sao `viewModelScope.launch` không đủ để chuyển một lời gọi đọc file chặn sang thread nền?**  
Vì `viewModelScope` mặc định chạy trên Main. Phải chuyển phần I/O blocking sang dispatcher phù hợp, thường qua `withContext(Dispatchers.IO)` trong tầng dữ liệu.

**4. `collectAsStateWithLifecycle()` dừng thu thập Flow có đồng nghĩa ViewModel dừng tải dữ liệu?**  
Không. UI có thể tạm ngưng thu thập theo lifecycle, trong khi ViewModel vẫn còn sống và các Job trong `viewModelScope` tiếp tục.

**5. `SupervisorJob` có chặn crash do ngoại lệ chưa được xử lý không?**  
Không. Nó tách số phận của các coroutine con nhưng ngoại lệ không được xử lý trong `launch` vẫn có thể gây crash. Phải xử lý lỗi dự kiến tại ranh giới phù hợp.

**6. Hủy Job có lập tức dừng một vòng lặp CPU không có điểm suspending không?**  
Không. Cancellation là hợp tác; vòng lặp dài cần kiểm tra trạng thái Job định kỳ.

**7. Khi nào dùng WorkManager thay vì `viewModelScope`?**  
Khi công việc có yêu cầu bền vững, có thể hoãn, cần chính sách retry/điều kiện thực thi và không phụ thuộc màn hình còn tồn tại; ví dụ đồng bộ dữ liệu chờ gửi.

**8. Vì sao không tạo `GlobalScope.launch` để đảm bảo upload không bị hủy?**  
`GlobalScope` không có chủ sở hữu rõ, khó kiểm thử, quản lý lỗi và không bảo đảm tồn tại qua process death. Cần chọn scope theo vòng đời thật hoặc dùng cơ chế công việc bền vững.

## 15. Tài liệu tham khảo chính thức

- [Android Developers — Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines): `viewModelScope`, `lifecycleScope`, `repeatOnLifecycle` và vòng đời.
- [Android Developers — Best practices for coroutines in Android](https://developer.android.com/kotlin/coroutines/coroutines-best-practices): main-safety, dispatcher injection, ViewModel, xử lý hủy và ngoại lệ.
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): `ViewModelStoreOwner`, thay đổi cấu hình và thời điểm ViewModel được clear.
- [Android Developers — ViewModel API reference](https://developer.android.com/reference/kotlin/androidx/lifecycle/ViewModel): cấu hình `viewModelScope`, `SupervisorJob`, `Main.immediate` và cách cung cấp scope tùy chỉnh.
- [Android Developers — collectAsStateWithLifecycle](https://developer.android.com/reference/kotlin/androidx/lifecycle/compose/package-summary): thu thập Flow thành state theo vòng đời Compose.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): công việc bền vững và chính sách hệ thống.
- [Kotlin — Coroutine cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): Job, cancellation hợp tác, `finally` và `NonCancellable`.
- [Kotlin — Testing coroutines](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `runTest`, `TestDispatcher` và thời gian ảo.

**Điều cần ghi nhớ:** `viewModelScope` là phạm vi được quản lý bởi ViewModel và tự hủy khi ViewModel bị clear. Hãy đặt việc tải và xử lý trạng thái màn hình trong scope này, thu thập dữ liệu UI theo lifecycle, giữ hàm suspend ở tầng dữ liệu main-safe, để cancellation được lan truyền và chuyển những công việc cần bền vững sang cơ chế có chủ sở hữu phù hợp như WorkManager.
