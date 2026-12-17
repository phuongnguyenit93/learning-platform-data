# Phân biệt tiến trình, luồng chính và vòng lặp xử lý sự kiện

> **Học phần:** Nền tảng Android  
> **Phạm vi:** Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose. Bài này giải thích nền tảng thực thi cần hiểu trước khi tổ chức UI bằng ViewModel, xử lý dữ liệu với Room, đồng bộ ngoại tuyến và lên lịch công việc với WorkManager.

## 1. Vì sao cần phân biệt ba khái niệm?

Giả sử người dùng đang cuộn danh sách trên một ứng dụng Android, sau đó nhấn nút **Tìm kiếm**. Ứng dụng phải nhận thao tác chạm, chạy xử lý tìm kiếm và hiển thị kết quả. Nếu mã tìm kiếm chiếm luồng xử lý giao diện trong vài giây, màn hình có thể đứng, thao tác chạm đến sau không được phục vụ kịp và hệ thống có thể báo **Application Not Responding (ANR)**.

Để lý giải tình huống này, cần phân biệt:

- **Tiến trình (process):** Không gian thực thi và tài nguyên mà hệ điều hành cấp cho ứng dụng.
- **Luồng chính (main thread/UI thread):** Luồng thực thi mặc định tiếp nhận nhiều callback của ứng dụng và xử lý công việc giao diện.
- **Vòng lặp xử lý sự kiện (event loop):** Cơ chế trên luồng chính lấy các công việc đến hạn từ hàng đợi rồi gọi mã xử lý tương ứng.

Ba khái niệm liên quan trực tiếp nhưng **không đồng nghĩa**: tiến trình chứa các luồng; luồng chính là một trong những luồng đó; vòng lặp sự kiện chạy **trên** luồng chính, không phải một tiến trình hay luồng thứ ba.

## 2. Tiến trình Android: ranh giới thực thi và bộ nhớ

Một tiến trình là thực thể do hệ điều hành quản lý, có **PID (process ID)**, vùng nhớ và các luồng thực thi. Trên Android, mỗi ứng dụng thường chạy trong tiến trình riêng, với UID và môi trường sandbox phù hợp để cách ly dữ liệu, tài nguyên giữa các ứng dụng. Khi cần chạy một thành phần, hệ thống có thể khởi tạo tiến trình ứng dụng nếu nó chưa tồn tại.

Trong cấu hình thông thường, các thành phần như `Activity`, `Service` và `BroadcastReceiver` của cùng ứng dụng chạy trong **tiến trình mặc định**. Tuy nhiên, cấu hình `android:process` có thể đặt một thành phần vào tiến trình khác. Khi đó, từng tiến trình có bộ nhớ riêng và có **luồng chính riêng**; đối tượng Kotlin, biến `singleton` và `ViewModel` trong hai tiến trình không tự động chia sẻ với nhau. Việc trao đổi dữ liệu liên tiến trình cần cơ chế IPC phù hợp, chẳng hạn Binder.

```xml
<!-- Minh họa về cấu hình; không cần thêm tiến trình riêng cho một tác vụ thông thường. -->
<service
    android:name=".SyncService"
    android:process=":sync" />
```

Với tiền tố `:`, `SyncService` được cấu hình chạy trong một tiến trình riêng **thuộc ứng dụng**. Điều này không biến mọi tác vụ của service thành công việc ngoài luồng chính: thành phần trong tiến trình mới vẫn có luồng chính của **chính tiến trình ấy**. Tạo nhiều tiến trình còn làm tăng chi phí bộ nhớ và độ phức tạp đồng bộ, nên không phải cách mặc định để tránh đóng băng UI.

**Vòng đời của tiến trình khác vòng đời của màn hình.** Một `Activity` có thể bị hủy/tạo lại trong khi tiến trình vẫn sống; ngược lại, Android có thể chấm dứt tiến trình ở nền để thu hồi tài nguyên mà không bảo đảm gọi `onDestroy()` trước. Vì vậy, dữ liệu quan trọng phải được lưu bền vững bằng cơ chế phù hợp như Room hoặc DataStore; `ViewModel` và biến trong RAM không bảo đảm tồn tại sau khi tiến trình bị kết thúc.

## 3. Luồng chính: nơi xử lý giao diện

**Thread** là một luồng thực thi bên trong tiến trình. Nhiều thread trong cùng tiến trình có thể dùng chung vùng nhớ của tiến trình nhưng có ngăn xếp thực thi riêng; do đó, khi truy cập dữ liệu dùng chung cần chú ý tính an toàn đồng thời.

Khi tiến trình ứng dụng Android được khởi chạy theo cơ chế thông thường, runtime thiết lập một **main thread**. Đây thường cũng là **UI thread**, nơi hệ thống gọi các callback như `Activity.onCreate()`, xử lý nhiều sự kiện chạm, các tác vụ cập nhật giao diện và nhiều callback liên quan đến vòng đời thành phần. Một `Service` thông thường **không tự tạo luồng nền** chỉ vì tên là service; callback của nó cũng chạy trên main thread của tiến trình, trừ trường hợp một API hoặc thành phần nêu rõ cách thực thi khác.

Quy tắc thực hành quan trọng:

1. Giữ callback trên main thread **ngắn, không chặn** để hệ thống tiếp tục nhận sự kiện và dựng khung hình.
2. Đưa tính toán CPU đáng kể sang `Dispatchers.Default`; với lời gọi I/O **đồng bộ, có chặn**, dùng `Dispatchers.IO` hoặc API bất đồng bộ tương ứng.
3. Đưa kết quả về luồng phù hợp để cập nhật trạng thái giao diện. Với `viewModelScope`, coroutine khởi chạy trên Main theo cấu hình mặc định và có thể quay lại Main sau `withContext(...)`.

Ở màn hình có tần số quét 60 Hz, mỗi nhịp hiển thị dài khoảng **16,7 ms**; ở 120 Hz là khoảng **8,3 ms**. Đây là mốc thời gian khung hình để hình dung vì sao xử lý dài trên main thread gây giật hình, không phải lời hứa rằng ứng dụng có trọn khoảng đó cho một callback. ANR là vấn đề phản hồi bị chậm quá mức đối với loại sự kiện cụ thể; ví dụ timeout chờ xử lý thao tác nhập có thể vào khoảng **5 giây**, nhưng không có một ngưỡng duy nhất áp dụng cho mọi loại ANR.

## 4. Vòng lặp sự kiện: Looper, MessageQueue và Handler

Android có các thành phần cốt lõi sau:

| Thành phần | Vai trò |
|---|---|
| `Looper` | Chạy vòng lặp lấy công việc đến hạn và phân phối chúng trên một thread. |
| `MessageQueue` | Giữ các `Message`/`Runnable` chờ được xử lý, có hỗ trợ lịch thực thi. |
| `Handler` | Gửi thông điệp hoặc `Runnable` vào hàng đợi gắn với một `Looper`. |
| `Choreographer` | Điều phối các callback liên quan đến nhịp khung hình, như xử lý frame và dựng giao diện. |

Main thread đã có `Looper` do runtime thiết lập; lập trình viên **không gọi lại** `Looper.loop()` trên main thread. Có thể hình dung vòng lặp dưới dạng giả mã (không phải mã nguồn của Android):

```text
trong khi Looper còn hoạt động:
    đợi và lấy công việc đến hạn từ MessageQueue
    thực thi callback của công việc đó trên thread sở hữu Looper
    sau khi callback kết thúc, chuyển sang công việc tiếp theo
```

Khi chưa có việc cần xử lý, hệ thống có thể cho thread chờ hiệu quả; vòng lặp không phải một vòng `while` liên tục đốt CPU. Trong một thời điểm, **một main thread chỉ trực tiếp thực thi một callback**. Nếu callback giữ main thread quá lâu, các callback đang chờ phía sau không thể được phục vụ kịp.

Ví dụ đăng công việc về hàng đợi của main thread từ một thread khác:

```kotlin
import android.os.Handler
import android.os.Looper

val mainHandler = Handler(Looper.getMainLooper())

// Khi chạy từ một luồng nền:
mainHandler.post {
    // Callback được thực thi trên main thread khi đến lượt.
    // Ví dụ: cập nhật trạng thái UI do main thread sở hữu.
}
```

`post` **xếp lịch**, không tạo thread mới và không bảo đảm callback chạy ngay lập tức. Nếu main thread đang bận, công việc vẫn phải chờ. Trong ứng dụng Kotlin hiện đại, coroutine với `Dispatchers.Main` và luồng trạng thái của ViewModel thường thuận tiện hơn việc điều khiển `Handler` trực tiếp; hiểu `Handler` giúp giải thích cơ chế bên dưới.

### Một lần chạm nút đi qua những đâu?

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant OS as Android/input
    participant Main as Main thread + Looper
    participant VM as ViewModel
    participant Worker as Thread nền
    participant Compose as Jetpack Compose
    User->>OS: Chạm nút Tìm kiếm
    OS->>Main: Phân phối sự kiện
    Main->>VM: onClick gọi search()
    VM->>Worker: Chuyển tính toán với withContext(Default)
    Note over Main: Có thể tiếp tục xử lý sự kiện và frame
    Worker-->>Main: Hoàn tất, tiếp tục coroutine trên Main
    Main->>VM: Cập nhật StateFlow
    VM-->>Compose: Trạng thái mới được quan sát
    Compose-->>User: Recomposition và hiển thị kết quả
```

Đây là sơ đồ **khái quát**: hệ thống Android còn có nhiều bước lập lịch input, callback frame và render. Điểm cần nhớ là callback `onClick` chạy trên main thread; khi công việc nặng được đưa sang worker, main thread có cơ hội xử lý các sự kiện khác. Khi state thay đổi, Compose lập lịch cập nhật giao diện thích hợp.

## 5. Coroutine không đồng nghĩa với thread

Trong Kotlin, **coroutine** là đơn vị công việc có thể tạm dừng rồi tiếp tục mà không nhất thiết giữ một thread trong lúc chờ. **Dispatcher** quyết định coroutine được thực thi trên nhóm thread nào tại từng đoạn:

| Cách gọi | Điều gì xảy ra? | Phù hợp với |
|---|---|---|
| `viewModelScope.launch { ... }` | Thông thường bắt đầu trên `Dispatchers.Main.immediate`. | Điều phối sự kiện màn hình và cập nhật `StateFlow`. |
| `withContext(Dispatchers.Default) { ... }` | Chạy đoạn tính toán trên dispatcher tối ưu cho CPU. | Lọc, biến đổi dữ liệu lớn, phép tính tốn CPU. |
| `withContext(Dispatchers.IO) { ... }` | Chạy đoạn có I/O chặn trên dispatcher dành cho I/O. | API đồng bộ đọc/ghi file hoặc I/O chặn. |
| `delay(1_000)` | Tạm dừng coroutine, không giữ thread chỉ để chờ. | Trì hoãn bất đồng bộ, mô phỏng chờ. |
| `Thread.sleep(1_000)` | Chặn thread hiện tại trong thời gian ngủ. | Tránh dùng trên main thread. |

Một hàm được đánh dấu `suspend` **không tự động chạy nền**. Nếu thân hàm thực hiện vòng lặp CPU lớn hoặc I/O chặn ngay trên `Dispatchers.Main`, nó vẫn có thể làm đứng UI. Ngược lại, API suspend bất đồng bộ đã tự xử lý thread, như các API suspend phù hợp của Room hoặc nhiều lời gọi mạng của Retrofit, thường **không cần bọc thêm** `withContext(Dispatchers.IO)` chỉ vì chúng là tác vụ I/O; phải xem hợp đồng của API thực tế.

Ví dụ sai, vì `Thread.sleep` giữ main thread:

```kotlin
// Minh họa hành vi cần tránh trong callback UI:
Button(onClick = {
    Thread.sleep(2_000) // Main thread bị chặn khoảng 2 giây.
}) {
    Text("Tải dữ liệu")
}
```

Thay vì chặn callback, màn hình nên phát một **ý định hành động** cho ViewModel; ViewModel dùng coroutine để tổ chức công việc và phát trạng thái mới cho Compose.

## 6. Ví dụ Kotlin + Jetpack Compose + ViewModel

Ví dụ dưới đây tìm từ khóa trong một danh sách tài liệu mẫu tương đối lớn. Phép đếm được thực hiện trên `Dispatchers.Default`, còn việc điều phối và thay đổi `StateFlow` diễn ra trong `viewModelScope`. Đây là bài tập CPU, không phải ví dụ gọi mạng hoặc Room.

**ViewModel:**

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class SearchUiState(
    val isLoading: Boolean = false,
    val message: String = "Nhập từ khóa rồi nhấn Tìm kiếm"
)

class SearchViewModel : ViewModel() {
    private val _uiState = MutableStateFlow(SearchUiState())
    val uiState = _uiState.asStateFlow()

    fun search(query: String) {
        viewModelScope.launch {
            _uiState.value = SearchUiState(isLoading = true, message = "Đang tìm...")

            val normalizedQuery = query.trim()
            val total = withContext(Dispatchers.Default) {
                // Cả tạo dữ liệu mẫu lẫn lọc đều chạy ngoài Main.
                val documents = List(40_000) { index ->
                    "Tài liệu $index về Kotlin và Jetpack Compose"
                }
                documents.count { document ->
                    document.contains(normalizedQuery, ignoreCase = true)
                }
            }

            // Sau withContext, coroutine tiếp tục ở context ban đầu (Main).
            _uiState.value = SearchUiState(message = "Tìm thấy $total tài liệu")
        }
    }
}
```

**Màn hình Compose** (giả định project đã có Material 3, `lifecycle-viewmodel-compose` và `lifecycle-runtime-compose`; các `import` UI được lược bớt):

```kotlin
@Composable
fun SearchScreen(vm: SearchViewModel = viewModel()) {
    var query by rememberSaveable { mutableStateOf("") }
    val state by vm.uiState.collectAsStateWithLifecycle()

    Column {
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Từ khóa") }
        )
        Button(onClick = { vm.search(query) }) {
            Text("Tìm kiếm")
        }
        if (state.isLoading) {
            CircularProgressIndicator()
        }
        Text(state.message)
    }
}
```

**Giải thích từng bước:**

1. Người dùng nhấn nút; `onClick` được xử lý trên main thread và gọi `vm.search(query)`.
2. `viewModelScope.launch` tổ chức coroutine gắn với vòng đời ViewModel; cập nhật `isLoading` để Compose có thể hiển thị tiến trình.
3. `withContext(Dispatchers.Default)` chuyển phép đếm sang worker, **tạm dừng coroutine đang chờ**; main thread không phải ngồi đếm 40.000 phần tử.
4. Khi phép đếm xong, coroutine tiếp tục trên dispatcher ban đầu; `StateFlow` nhận kết quả và Compose quan sát thay đổi để cập nhật màn hình.

Ví dụ ưu tiên minh họa luồng thực thi. Trong ứng dụng thật, tìm kiếm liên tục còn phải xử lý truy vấn mới, kết quả cũ, lỗi và hủy công việc khi phù hợp. Với dữ liệu lớn lưu trong Room, nên thiết kế truy vấn tại tầng dữ liệu và dùng `suspend`/`Flow` của DAO thay vì kéo toàn bộ bản ghi lên main thread rồi lọc. `viewModelScope` hủy coroutine khi ViewModel bị xóa, nhưng **không giúp lưu trạng thái qua process death**.

## 7. Phân biệt với tác vụ nền và lưu trữ lâu dài

Các khái niệm trong bài quyết định lựa chọn công cụ ở tầng kiến trúc:

| Nhu cầu | Cách tiếp cận thường dùng | Lý do |
|---|---|---|
| Đổi màu nút, đổi text, phát state UI | Callback ngắn trên Main; trạng thái Compose/ViewModel | Chỉ là công việc nhỏ liên quan giao diện. |
| Tính toán nặng khi người dùng chạm nút | Coroutine + `Dispatchers.Default` | Tránh chiếm main thread bằng công việc CPU. |
| Truy vấn Room theo API suspend/Flow | Repository/DAO suspend hoặc Flow, ViewModel thu thập và đưa state tới UI | Cho phép luồng dữ liệu bất đồng bộ, tôn trọng vòng đời. |
| Đọc file bằng API đồng bộ có thể chặn | `Dispatchers.IO` hoặc API bất đồng bộ | Chuyển công việc chặn khỏi main thread. |
| Đồng bộ dữ liệu trì hoãn được, cần thử lại khi có mạng | WorkManager cùng `Constraints` và chiến lược retry | Công việc có thể được hệ thống lên lịch ngay cả khi màn hình không còn mở; không bảo đảm chạy đúng thời điểm tuyệt đối. |
| Giữ dữ liệu sau khi tiến trình bị hệ thống kết thúc | Room/DataStore và cơ chế khôi phục trạng thái phù hợp | Dữ liệu trong RAM, `remember` và ViewModel không đủ cho phục hồi sau process death. |

**Phân biệt điểm quan trọng:** `WorkManager` giải quyết việc **lên lịch và duy trì công việc đủ điều kiện** qua các tình huống vòng đời ứng dụng; `Dispatcher` giải quyết nơi **thực thi một đoạn coroutine**. Chúng không thay thế nhau. Kết nối mạng mất khi offline cũng không được khắc phục chỉ bằng đổi thread: cần lưu công việc/dữ liệu và chiến lược đồng bộ khi mạng trở lại.

## 8. Quan sát và gỡ lỗi trên thiết bị

Khi thấy UI đứng hoặc thao tác phản hồi chậm, có thể kiểm tra theo trình tự:

1. **Android Studio Profiler:** xem CPU, thread và các đoạn thực thi dài trên main thread; dùng System Trace khi cần đối chiếu với lịch frame.
2. **Logcat / dấu vết ANR:** tìm callback gây chậm, stack trace của main thread và các thread liên quan. Đọc cả trạng thái khóa chờ nếu có, vì main có thể bị kẹt do `lock`, không nhất thiết đang tính toán CPU.
3. **StrictMode trong bản debug:** phát hiện truy cập mạng hoặc đĩa không phù hợp trên main thread. Cảnh báo là điểm khởi đầu điều tra; đánh giá trong ngữ cảnh mã cụ thể.
4. **Kiểm tra kết quả sửa:** cuộn hoặc nhấn liên tục khi tác vụ chạy; xác nhận màn hình vẫn nhận thao tác, spinner có thể hiển thị và cập nhật trạng thái đến đúng thứ tự.

Ví dụ lệnh ADB để quan sát PID (thay `com.example.app` bằng application ID thật):

```bash
adb shell pidof com.example.app
adb shell ps -A
```

Một PID cho thấy **một tiến trình** đang chạy; không cho biết tiến trình đó chỉ có một thread. Nếu cấu hình nhiều tiến trình, có thể xuất hiện nhiều tên tiến trình liên quan ứng dụng.

Lưu ý thêm: với Compose, **recomposition không đồng nghĩa tạo một thread mới**. Không khởi chạy tác vụ tùy tiện trong thân hàm `@Composable`, vì hàm có thể được gọi lại nhiều lần; nên dùng callback, API effect như `LaunchedEffect` hoặc ViewModel tùy vòng đời mong muốn.

## 9. Bài tập tự kiểm tra

**Bài 1 — Phân loại:** Cho ba phát biểu sau. Hãy xác định phát biểu đúng và giải thích:

1. “Mỗi lần người dùng bấm nút, Android tạo một tiến trình mới.”
2. “`Handler(Looper.getMainLooper()).post { ... }` có thể xếp một callback chạy trên main thread.”
3. “Viết `suspend fun` là đủ để phép tính CPU dài không chặn giao diện.”

**Bài 2 — Dự đoán hành vi:** Một callback Compose thực hiện `Thread.sleep(2_000)` trên main thread. Trong hai giây này, người dùng tiếp tục chạm vào màn hình. Hãy mô tả ảnh hưởng đến phản hồi và dựng frame. Sau đó nêu sự khác biệt nếu một coroutine dùng `delay(2_000)` và không thực hiện công việc chặn nào khác.

**Bài 3 — Chọn giải pháp:** Ứng dụng ghi chú cần (a) lọc danh sách lớn khi người dùng tìm kiếm, (b) lưu ghi chú để lần sau mở app vẫn có, và (c) tải ghi chú lên máy chủ khi có mạng trở lại, kể cả khi màn hình đã đóng. Hãy ghép mỗi yêu cầu với dispatcher/thư viện Android phù hợp và giải thích vì sao.

### Gợi ý tự đối chiếu

- **Bài 1:** (1) sai: thao tác chạm chỉ là sự kiện; (2) đúng: `post` đưa công việc vào hàng đợi gắn với main Looper; (3) sai: `suspend` tự nó không thay đổi dispatcher hay biến vòng lặp CPU thành bất đồng bộ.
- **Bài 2:** `Thread.sleep` chặn main, khiến input và frame chờ; có thể gây giật/đứng tạm thời. `delay` tạm dừng coroutine mà không khóa thread, vì thế main có thể tiếp tục xử lý sự kiện. Cả hai cách đều không có nghĩa cứ chờ hai giây là chắc chắn có ANR.
- **Bài 3:** (a) chạy lọc CPU đáng kể trên `Dispatchers.Default` hoặc chuyển truy vấn xuống tầng Room nếu dữ liệu nằm trong cơ sở dữ liệu; (b) dùng Room cho dữ liệu ghi chú bền vững; (c) dùng WorkManager với ràng buộc có mạng và cơ chế retry phù hợp. ViewModel cung cấp state cho UI, nhưng không thay thế lưu trữ hoặc lập lịch công việc bền vững.

## 10. Ghi nhớ

| Khái niệm | Câu hỏi nó trả lời | Dấu hiệu dễ nhầm |
|---|---|---|
| **Process** | “Ứng dụng/thành phần đang chạy trong không gian tài nguyên nào?” | Một process có thể chứa nhiều thread; hai process không trực tiếp dùng chung biến Kotlin. |
| **Main thread** | “Mã callback và UI đang chạy trên luồng nào?” | Callback chạy trên main quá lâu có thể chặn input và frame; tạo service không mặc định chuyển callback sang nền. |
| **Event loop** | “Công việc chờ được nhận và phân phối như thế nào?” | `Looper`/`MessageQueue` là cơ chế trên thread; `post` là xếp lịch, không tạo thread. |
| **Coroutine/dispatcher** | “Làm sao tổ chức công việc và chọn nơi thực thi?” | `suspend` không tự động có nghĩa là background; `withContext` và loại API quyết định xử lý chặn hay không. |

Khi viết ứng dụng Kotlin và Jetpack Compose, hãy để main thread phục vụ giao diện, chuyển công việc nặng sang dispatcher thích hợp và biểu diễn kết quả bằng trạng thái quan sát được. Thiết kế dữ liệu bền vững và công việc đồng bộ nền là những quyết định riêng, dựa trên Room, WorkManager và yêu cầu vòng đời thực tế.
