# Đăng ký và giải phóng tài nguyên bằng DisposableEffect

## Mục tiêu bài học

Trong chương **Trạng thái Compose**, bài này giải quyết một tình huống rất cụ thể của ứng dụng Android viết bằng Kotlin và Jetpack Compose: **một màn hình cần đăng ký listener hoặc receiver khi phần giao diện xuất hiện và giải phóng đăng ký đó khi phần giao diện không còn cần nó**.

Sau bài học, bạn có thể:

1. Giải thích vì sao không đăng ký listener hoặc cấp phát tài nguyên trực tiếp trong thân hàm `@Composable`.
2. Viết `DisposableEffect(key) { ...; onDispose { ... } }` để **đăng ký và hủy đăng ký thành cặp**.
3. Chọn **key** đúng để effect được tạo lại khi nguồn dữ liệu hoặc đối tượng sở hữu thay đổi.
4. Dùng `rememberUpdatedState` cho callback mới nhất mà không phải đăng ký lại một listener mỗi lần callback thay đổi.
5. Phân biệt vòng đời **composition** với `ON_START`/`ON_STOP` của Android Lifecycle và với vòng đời `ViewModel`.
6. Áp dụng `DisposableEffect` cho `LifecycleEventObserver` và một `BroadcastReceiver` đăng ký động, rồi kiểm tra số lần đăng ký/hủy đăng ký bằng test.
7. Chọn đúng giữa `DisposableEffect`, `LaunchedEffect`, `SideEffect` và các giải pháp lifecycle-aware khác.

**Bối cảnh xuyên suốt:** ứng dụng học Android có màn hình **Sổ tay học tập**, xây dựng bằng Compose; trạng thái bài học được giữ trong ViewModel, bản nháp lưu qua Room và đồng bộ bằng WorkManager. Khi mở chi tiết sổ tay số `42`, UI muốn nghe sự kiện thay đổi liên quan đến ghi chú đó. Nếu người học chuyển sang sổ `43` hoặc đóng màn hình, listener cũ phải được gỡ để tránh cập nhật nhầm và rò rỉ bộ nhớ.

---

## 1. Vấn đề: thân @Composable có thể chạy lại

Một hàm `@Composable` mô tả UI dựa trên state và tham số. Khi state được quan sát thay đổi, Compose có thể gọi lại phần giao diện liên quan (**recomposition**); Compose cũng có thể bỏ qua một phần nếu đầu vào không đổi.

Đặt một thao tác đăng ký vào thân hàm là sai vì không có bảo đảm thân hàm chỉ chạy một lần:

~~~kotlin
@Composable
fun BadNotebookPanel(source: NoteEventSource) {
    // Sai: mỗi lần được thực thi có thể tạo thêm một đăng ký.
    source.addListener(NoteListener { /* xử lý sự kiện */ })
    Text("Sổ tay")
}
~~~

Nếu đăng ký nhiều lần nhưng không gỡ, ứng dụng có thể:

- Xử lý cùng một sự kiện hai, ba hoặc nhiều lần.
- Giữ tham chiếu tới màn hình, Activity hoặc callback cũ.
- Tốn tài nguyên và tiếp tục nhận sự kiện sau khi người dùng rời màn hình.
- Làm nội dung của sổ `42` xuất hiện nhầm ở sổ `43`.
- Khó kiểm thử vì số listener tăng theo số lần UI được thực thi.

**Nguyên tắc:** phần thân Composable nên chủ yếu **mô tả giao diện**. Các side effect gắn với vòng đời composition phải đặt vào **effect API** thích hợp. Với tài nguyên cần một thao tác **cấp phát/đăng ký và giải phóng/hủy đăng ký**, đó là `DisposableEffect`.

### 1.1. Composition, recomposition và rời composition

| Hiện tượng | Ý nghĩa | Điều gì xảy ra với `DisposableEffect` khi key không đổi? |
|---|---|---|
| Component lần đầu có mặt trong composition | Compose thêm nhánh UI và effect vào cây | Effect đăng ký tài nguyên |
| Recomposition do state thay đổi | Phần UI liên quan có thể chạy lại | **Không** tự đăng ký lại |
| Tham số key của effect đổi | Đăng ký cũ không còn đúng với nguồn/đích | Cleanup đăng ký cũ rồi chạy effect cho key mới |
| Component biến mất khỏi composition | Ví dụ điều kiện `if` chuyển thành `false`, route bị pop | Chạy `onDispose` để hủy đăng ký |
| Activity recreation do xoay màn hình | Composition cũ thường bị bỏ, composition mới tạo | Cleanup bên cũ, đăng ký lại ở bên mới |
| App đi vào nền nhưng UI còn trong composition | Activity chuyển trạng thái lifecycle, composition có thể vẫn tồn tại | **Không nhất thiết** dispose; cần xử lý vòng đời Android riêng nếu yêu cầu chỉ nghe khi foreground |

Không được hiểu `onDispose` là `onDestroy()` của Activity. Nó thuộc **vòng đời của effect trong composition**. Một effect có thể bị dispose do key đổi dù Activity vẫn đang chạy; ngược lại Activity dừng hiển thị nhưng effect chưa chắc bị dispose.

---

## 2. Cú pháp và hợp đồng của DisposableEffect

Cấu trúc thường dùng:

~~~kotlin
@Composable
fun ObserveSomething(
    source: EventSource,
    onValue: (Int) -> Unit
) {
    DisposableEffect(source) {
        val listener = EventListener { value ->
            onValue(value)
        }

        source.addListener(listener)

        onDispose {
            source.removeListener(listener)
        }
    }
}
~~~

`EventSource` và `EventListener` ở đoạn đầu là các tên đại diện cho API cung cấp listener; ở mục 4 ta sẽ tự khai báo interface cụ thể.

Diễn giải theo thứ tự:

1. `DisposableEffect(source)` chọn nguồn `source` làm **key**.
2. Khi effect bắt đầu, tạo `listener` và gọi `source.addListener(listener)`.
3. Giữa những lần recomposition có cùng key, listener được giữ nguyên.
4. Khi `source` thay đổi hoặc component rời composition, `onDispose { source.removeListener(listener) }` giải phóng **chính instance listener đã đăng ký**.
5. Sau đó, nếu effect vẫn còn trong UI với key mới, Compose có thể tạo đăng ký mới cho nguồn mới.

**Quy tắc cú pháp:** khối `DisposableEffect` phải kết thúc bằng `onDispose { ... }`. Không có cặp cleanup tương ứng thì thường bạn đang chọn sai effect API; `onDispose { }` rỗng không phải một giải pháp tốt cho logic chỉ cần chạy một lần.

### 2.1. Sơ đồ chu trình

~~~mermaid
stateDiagram-v2
    [*] --> Registered: Vào composition
    Registered --> Registered: Recomposition, key không đổi
    Registered --> Disposed: Key đổi hoặc rời composition
    Disposed --> Registered: Vẫn trong composition, key mới
    Disposed --> [*]: Đã rời composition
~~~

Ở mỗi vòng `Registered` tương ứng một lượt đăng ký; ở mỗi lần `Disposed` phải có một lượt giải phóng hợp lệ.

### 2.2. Những việc phù hợp và không phù hợp

| Nhu cầu | `DisposableEffect` có phù hợp? | Cơ chế thường dùng |
|---|---|---|
| Đăng ký rồi gỡ listener của một nguồn sự kiện | **Có** | `DisposableEffect(source)` + `onDispose` |
| Thêm rồi xóa `LifecycleEventObserver` | **Có** | `DisposableEffect(lifecycleOwner)` |
| Đăng ký rồi hủy `BroadcastReceiver` trong thời gian nhánh UI được compose | **Có** | `DisposableEffect(context)` |
| Chạy một coroutine để tải dữ liệu khi ID thay đổi | Thường **không** | `LaunchedEffect(id)` hoặc ViewModel |
| Viết một giá trị ra đối tượng bên ngoài sau mỗi lần recomposition thành công | Không phải trường hợp chính | `SideEffect` |
| Tính chuỗi nhãn từ hai tham số | Không | Tính trực tiếp hoặc `remember`/`derivedStateOf` khi thực sự cần |
| Lưu bản nháp dài và bảo đảm tồn tại sau khi đóng ứng dụng | **Không** | Repository/Room và cơ chế xác nhận lưu |
| Đồng bộ khi có mạng, có retry và tồn tại qua phiên app | **Không** | WorkManager với constraints |

`DisposableEffect` không tự tạo luồng nền, không thực thi coroutine suspend và không thay thế `ViewModel`, Room hoặc WorkManager.

---

## 3. Chọn key đúng: khi nào đăng ký lại?

Key là một phần **hợp đồng sở hữu tài nguyên**. Compose so sánh các key giữa những lần composition để quyết định có phải bỏ effect cũ và tạo effect mới hay không.

| Tình huống | Key hợp lý | Vì sao |
|---|---|---|
| Đăng ký receiver theo `Context` đang sử dụng | `context` | Context thay đổi thì cleanup receiver đăng ký với context cũ |
| Nghe lifecycle từ màn hình hiện tại | `lifecycleOwner` | Owner thay đổi thì observer cũ phải được gỡ |
| Nghe một sổ tay trong nguồn sự kiện | `source, notebookId` | Đổi nguồn hoặc ID sổ phải đăng ký lại đúng đích |
| Đăng ký listener với session/player | `player` hoặc `session` | Không giữ listener trên đối tượng đã bị thay |
| Tài nguyên chỉ phụ thuộc vòng đời của một nhánh UI, không có đầu vào thay đổi | `Unit` | Tạo một lượt khi nhánh vào composition, gỡ khi rời |

**Đừng dùng `Unit` một cách máy móc.** Ví dụ sai:

~~~kotlin
@Composable
fun BadObserver(source: NoteEventSource, notebookId: Long) {
    DisposableEffect(Unit) {
        val listener = NoteListener { changedId ->
            if (changedId == notebookId) {
                // ...
            }
        }
        source.addListener(listener)
        onDispose { source.removeListener(listener) }
    }
}
~~~

Nếu UI chuyển từ sổ `42` sang sổ `43` **trong cùng một nhánh composition**, key `Unit` không đổi: listener vẫn gắn với nguồn và ID của lượt cũ. Mẫu đúng:

~~~kotlin
DisposableEffect(source, notebookId) {
    val listener = NoteListener { changedId ->
        if (changedId == notebookId) {
            // ...
        }
    }
    source.addListener(listener)
    onDispose { source.removeListener(listener) }
}
~~~

Khi `source` hoặc `notebookId` đổi, lần đăng ký trước được gỡ và lần đăng ký mới được tạo.

### 3.1. Key quá nhiều cũng gây vấn đề

Đặt một callback lambda được tạo mới mỗi recomposition làm key có thể khiến listener bị gỡ rồi đăng ký lại liên tục:

~~~kotlin
// Dễ gây đăng ký lại nếu onChanged đổi identity thường xuyên.
DisposableEffect(source, notebookId, onChanged) {
    // ...
    onDispose { /* ... */ }
}
~~~

Nếu callback thay đổi nhưng nguồn và notebook ID vẫn giống nhau, ta muốn giữ listener hiện có và gọi **callback phiên bản mới nhất**. `rememberUpdatedState` giải quyết việc này.

---

## 4. Ví dụ chính: listener cho một sổ tay

Ta xây dựng API giả lập, đủ nhỏ để giải thích và kiểm thử mà không phụ thuộc vào màn hình Android hoàn chỉnh.

### 4.1. Khai báo nguồn sự kiện

~~~kotlin
fun interface NoteListener {
    fun onNoteChanged(notebookId: Long)
}

interface NoteEventSource {
    fun addListener(listener: NoteListener)
    fun removeListener(listener: NoteListener)
}
~~~

Trong ứng dụng thật, `NoteEventSource` có thể là adapter của một SDK, sự kiện từ tầng repository hoặc một callback API khác. Nếu ứng dụng đã có `Flow` của Room, **không cần** biến Room Flow thành listener bằng tay; nên dùng cơ chế thu thập Flow theo lifecycle trong ViewModel/Compose. Ví dụ interface này dùng để học rõ **cặp add/remove**.

### 4.2. Viết Composable đăng ký và giải phóng listener

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState

@Composable
fun ObserveNotebookChanges(
    source: NoteEventSource,
    notebookId: Long,
    onNoteChanged: (Long) -> Unit
) {
    val currentOnNoteChanged by rememberUpdatedState(onNoteChanged)

    DisposableEffect(source, notebookId) {
        val listener = NoteListener { changedId ->
            if (changedId == notebookId) {
                currentOnNoteChanged(changedId)
            }
        }

        source.addListener(listener)

        onDispose {
            source.removeListener(listener)
        }
    }
}
~~~

Ba điểm quan trọng:

- `source` và `notebookId` là key vì đó là **nguồn** và **đích** của đăng ký.
- `val currentOnNoteChanged by rememberUpdatedState(onNoteChanged)` cho listener luôn gọi callback mới được truyền từ caller, nhưng không làm effect restart chỉ vì một lambda mới được tạo.
- `onDispose` nhận đúng `listener` đã tạo trong effect, vì vậy gỡ đúng đăng ký.

Nếu một SDK yêu cầu việc đăng ký/hủy đăng ký trên một thread cụ thể, phải làm theo hợp đồng SDK. `DisposableEffect` thường được áp dụng trong quá trình cập nhật composition trên UI thread, **không** phải nơi phù hợp để chạy xử lý blocking dài hoặc đợi network.

### 4.3. Gắn observer vào màn hình sổ tay

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NotebookDetail(
    notebookId: Long,
    source: NoteEventSource,
    onExternalChange: (Long) -> Unit
) {
    ObserveNotebookChanges(
        source = source,
        notebookId = notebookId,
        onNoteChanged = onExternalChange
    )

    Text("Đang xem sổ tay #$notebookId")
}
~~~

Nếu `NotebookDetail(42, ...)` rời composition, listener cho sổ `42` bị gỡ. Nếu UI giữ nguyên nhánh nhưng chuyển sang `NotebookDetail(43, ...)`, `DisposableEffect(source, notebookId)` gỡ listener cũ rồi tạo listener mới cho sổ `43`.

**Không gọi `source.addListener(...)` ngay bên trong `NotebookDetail`** ngoài effect: UI có thể recompose khi state thay đổi, gây đăng ký lặp.

### 4.4. Cách xử lý callback thay đổi

Giả sử callback từ màn hình cha thay đổi vì người học chuyển sang một chế độ hiển thị mới:

~~~kotlin
@Composable
fun NotebookHost(
    notebookId: Long,
    source: NoteEventSource,
    showSnackbarFor: (Long) -> Unit
) {
    ObserveNotebookChanges(
        source = source,
        notebookId = notebookId,
        onNoteChanged = { id ->
            showSnackbarFor(id)
        }
    )
}
~~~

Lambda truyền vào có thể được tạo lại khi host recompose. Nếu key là `source, notebookId`, registration **không** bị restart không cần thiết; `rememberUpdatedState` giúp listener đang tồn tại gọi logic `showSnackbarFor` mới nhất.

**Ngoại lệ quan trọng:** nếu thay đổi callback thật sự mang ý nghĩa đổi nguồn hoặc đổi điều kiện đăng ký (ví dụ ID sổ, loại sự kiện, SDK session), phải đưa sự phụ thuộc đó vào key. `rememberUpdatedState` chỉ dùng cho giá trị cần cập nhật **mà không cần tái đăng ký**.

---

## 5. Ví dụ Android thực: đăng ký BroadcastReceiver trong composition

Một màn hình học có thể muốn hiển thị **thông báo khi hệ thống phát tín hiệu pin yếu**. Nếu chỉ cần nhận những tín hiệu **trong thời gian Composable còn được compose**, có thể dùng `DisposableEffect`.

### 5.1. Mã đăng ký/hủy đăng ký receiver

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun BatteryNotice() {
    val context = LocalContext.current
    var batteryLow: Boolean? by remember { mutableStateOf<Boolean?>(null) }

    DisposableEffect(context) {
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(
                receiverContext: Context,
                intent: Intent
            ) {
                when (intent.action) {
                    Intent.ACTION_BATTERY_LOW -> batteryLow = true
                    Intent.ACTION_BATTERY_OKAY -> batteryLow = false
                }
            }
        }

        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_BATTERY_LOW)
            addAction(Intent.ACTION_BATTERY_OKAY)
        }

        ContextCompat.registerReceiver(
            context,
            receiver,
            filter,
            ContextCompat.RECEIVER_NOT_EXPORTED
        )

        onDispose {
            context.unregisterReceiver(receiver)
        }
    }

    val message = when (batteryLow) {
        true -> "Pin yếu: cân nhắc tạm dừng tải tài liệu."
        false -> "Mức pin đã trở lại bình thường."
        null -> "Chưa có thông báo trạng thái pin mới."
    }
    Text(message)
}
~~~

Ở đây:

1. `LocalContext.current` cung cấp context dùng để đăng ký receiver.
2. Effect dùng `context` làm key: khi context thay đổi, đăng ký với context cũ được hủy rồi chuyển sang context mới.
3. `IntentFilter` chọn hai loại broadcast `ACTION_BATTERY_LOW` và `ACTION_BATTERY_OKAY`.
4. `ContextCompat.RECEIVER_NOT_EXPORTED` là cờ đăng ký **runtime** cho receiver không dành cho nguồn broadcast từ các ứng dụng ngoài thông thường. Đây là lựa chọn phù hợp cho ví dụ nhận tín hiệu hệ thống này; một số broadcast phát từ ứng dụng đặc quyền của hệ thống có thể yêu cầu cấu hình khác, phải kiểm tra theo từng action.
5. `onDispose` gọi `unregisterReceiver()` với đúng context và receiver đã đăng ký.
6. Compose đọc `batteryLow` để hiện thông báo mới khi `onReceive` thay đổi state.

Cần dependency AndroidX Core thích hợp cho `ContextCompat.registerReceiver` và cờ đi kèm. Trên một số version SDK/thiết bị, nguồn và cách gửi broadcast hệ thống thay đổi, nên kiểm thử hành vi thực tế.

### 5.2. Giới hạn của ví dụ

**Đừng suy ra trạng thái pin hiện tại từ việc đã đăng ký receiver.** Hai action trên báo những **lần chuyển trạng thái**, không cung cấp một phép đọc tức thì đáng tin khi màn hình vừa mở. Trước khi nhận action mới, `batteryLow` là `null`. Nếu sản phẩm thực sự cần biết pin hiện tại ngay khi mở màn hình, sử dụng một API đọc trạng thái hiện thời phù hợp (chẳng hạn `BatteryManager` hoặc ý nghĩa của `ACTION_BATTERY_CHANGED` khi áp dụng).

Ngoài ra, một Composable có thể vẫn ở trong composition khi Activity đã `ON_STOP`. Nếu yêu cầu sản phẩm là **chỉ nghe khi màn hình foreground**, phải phối hợp Android Lifecycle hoặc dùng API như `LifecycleStartEffect` khi version thư viện hỗ trợ. `DisposableEffect` đơn thuần ràng buộc vào **composition**, không tự bảo đảm stop khi app vào nền.

**Điều kiện giải phóng:** khi `BatteryNotice` bị loại khỏi composition hoặc context key đổi, Compose chạy `onDispose`. Không trông chờ callback cleanup này được gọi trong mọi trường hợp tiến trình bị hệ điều hành kết thúc đột ngột.

---

## 6. Ví dụ Android Lifecycle: addObserver và removeObserver

Với màn hình soạn bản nháp, đôi khi ứng dụng cần theo dõi các sự kiện lifecycle (ví dụ ghi dấu hiệu màn hình vào nền để đo lường). Có thể đăng ký `LifecycleEventObserver` ở một effect rồi gỡ trong `onDispose`.

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner

@Composable
fun NotebookLifecycleReporter(
    notebookId: Long,
    onScreenEvent: (Long, Lifecycle.Event) -> Unit
) {
    val owner = LocalLifecycleOwner.current
    val currentOnScreenEvent by rememberUpdatedState(onScreenEvent)

    DisposableEffect(owner, notebookId) {
        val observer = LifecycleEventObserver { _, event ->
            if (
                event == Lifecycle.Event.ON_START ||
                event == Lifecycle.Event.ON_STOP
            ) {
                currentOnScreenEvent(notebookId, event)
            }
        }

        owner.lifecycle.addObserver(observer)

        onDispose {
            owner.lifecycle.removeObserver(observer)
        }
    }
}
~~~

Những điều cần hiểu:

- `owner` là `LifecycleOwner` hiện tại của composable (có thể là Activity, Fragment hoặc `NavBackStackEntry` tùy cách dựng UI).
- Đăng ký bằng `owner.lifecycle.addObserver(observer)`; hủy đúng instance bằng `removeObserver(observer)`.
- `owner` và `notebookId` là key: đổi owner hoặc chuyển sang sổ tay khác buộc observer cũ được gỡ và tạo observer mới.
- `rememberUpdatedState(onScreenEvent)` tránh giữ callback cũ khi màn hình cha recompose.
- Observer được gọi khi lifecycle phát các sự kiện tương ứng; khi thêm observer vào một lifecycle đã ở trạng thái cao hơn, Android Lifecycle có thể đồng bộ các sự kiện để đưa observer tới state hiện tại.

### 6.1. Không dùng ON_STOP để bảo đảm ghi bản nháp

Giả sử người học sửa ghi chú trong Compose, ViewModel giữ text trong `StateFlow`, Room chưa lưu. Nếu `onScreenEvent` khi `ON_STOP` mới bắt đầu một coroutine lưu, thao tác bất đồng bộ này **không đảm bảo hoàn thành** trước khi tiến trình bị hủy hoặc trước khi màn hình bị giải phóng.

Vì vậy:

- ViewModel quản lý trạng thái soạn thảo.
- Room/repository lưu bản nháp theo một **chính sách lưu xác định** (nút Lưu, auto-save có flush, xử lý lỗi).
- `DisposableEffect` chỉ thêm/gỡ observer hoặc nguồn sự kiện liên quan đến UI.
- WorkManager phù hợp cho việc đồng bộ tiến độ/ghi chú lên server khi có mạng, sau khi dữ liệu local đã được lưu đáng tin cậy.

**Không chuyển việc ghi dữ liệu quan trọng vào `onDispose` rồi coi như đã bền vững**. `onDispose` có thể không chạy khi tiến trình chết, không được thiết kế để chờ lưu dài, và lifecycle effect không thay thế transaction của Room.

### 6.2. Vòng đời composition khác vòng đời màn hình

Xét các trạng thái:

| Thao tác | Composition chứa reporter | Lifecycle của owner | Hành vi |
|---|---|---|---|
| Mở màn hình ghi chú | Có | STARTED/RESUMED | Observer được đăng ký; có thể nhận lifecycle events |
| Thay state UI, cùng ID sổ | Có | Không nhất thiết đổi | Không đăng ký lại |
| Đưa app về nền | Có thể vẫn còn | `ON_STOP` | Observer có thể nhận `ON_STOP`; effect **chưa chắc dispose** |
| Chuyển hẳn khỏi route | Có thể bị loại bỏ | Owner/entry có thể bị hủy | `onDispose` gỡ observer |
| Mở sổ khác trong cùng nhánh | Vẫn có, key ID đổi | Owner có thể giữ | Gỡ observer gắn ID cũ, tạo observer mới |

Nếu chỉ cần chạy một hành động khi screen ở STARTED và gỡ ngay khi STOPPED, các helper lifecycle-aware như `LifecycleStartEffect`/`LifecycleResumeEffect` thường diễn đạt nhu cầu rõ hơn (kiểm tra phiên bản lifecycle-runtime-compose đang sử dụng). `DisposableEffect` vẫn hữu ích khi cần sở hữu một đăng ký gắn với **thời gian tồn tại của composable**.

---

## 7. Các effect API khác nhau ở đâu?

Compose có nhiều effect API vì side effect không cùng một vòng đời.

| API | Thực hiện khi nào | Cleanup/cancellation | Trường hợp phù hợp |
|---|---|---|---|
| `DisposableEffect(keys)` | Khi vào composition hoặc key đổi | **`onDispose`** khi key đổi/rời composition | Đăng ký/hủy listener, receiver, observer |
| `LaunchedEffect(keys)` | Khởi chạy coroutine trong composition | Coroutine cũ **bị cancel** khi key đổi/rời composition | Gọi suspend, debounce/timer trong UI |
| `SideEffect { ... }` | Sau mỗi composition được áp dụng thành công | Không có cặp dispose riêng | Đồng bộ giá trị mới sang đối tượng ngoài Compose |
| `remember(keys) { ... }` | Ghi nhớ giá trị giữa recompositions | Không phải cơ chế cleanup bên ngoài | Giữ object tính toán hoặc state cần nhớ |
| `rememberUpdatedState(value)` | Cập nhật state giữ giá trị mới nhất | Không sở hữu tài nguyên | Callback/giá trị mới nhất trong effect đang chạy |
| `produceState { ... }` | Sản xuất Compose State từ công việc ngoài Compose | Có cơ chế hủy, và có thể dùng `awaitDispose` cho callback | Chuyển nguồn dữ liệu khác sang Compose State |

### 7.1. Ví dụ LaunchedEffect: công việc suspend

~~~kotlin
@Composable
fun RefreshHint(notebookId: Long) {
    var showHint by remember { mutableStateOf(false) }

    LaunchedEffect(notebookId) {
        delay(1_000)
        showHint = true
    }

    if (showHint) {
        Text("Có thể tiếp tục ghi chú.")
    }
}
~~~

Đoạn này cần các import `LaunchedEffect`, `remember`, `mutableStateOf`, `getValue`/`setValue` từ `androidx.compose.runtime`, `delay` từ `kotlinx.coroutines` và `Text` từ Material 3. Vì có `delay()` (suspend), `LaunchedEffect` phù hợp; không cần một listener phải unregister.

Mẫu chỉ minh họa cơ chế, chưa reset `showHint` khi ID đổi. Nếu muốn hiển thị hint riêng theo từng sổ, cần gắn state theo `notebookId` hoặc reset theo yêu cầu sản phẩm. Đây là lý do state ownership và key cần được thiết kế đồng thời.

### 7.2. Ví dụ không cần effect: giá trị dẫn xuất

~~~kotlin
@Composable
fun DraftLabel(unsavedCount: Int) {
    Text(
        if (unsavedCount > 0) "Còn $unsavedCount thay đổi chưa lưu"
        else "Không có thay đổi chưa lưu"
    )
}
~~~

Đây là phép biểu diễn thuần từ tham số: **không cần `DisposableEffect`, `LaunchedEffect` hay coroutine**. Nếu thấy phải đăng ký hoặc gọi repository trong một hàm chỉ render nhãn, nên xem lại cách chia trách nhiệm giữa UI và ViewModel.

---

## 8. Bẫy hay gặp khi đăng ký tài nguyên

### 8.1. Đăng ký nhiều lần do thiếu effect

Sai:

~~~kotlin
@Composable
fun DuplicateRegistration(source: NoteEventSource) {
    source.addListener(NoteListener { /* ... */ })
    Text("Sổ tay")
}
~~~

Mỗi lần hàm được thực thi có thể bổ sung listener, không có cleanup. Sửa bằng `DisposableEffect(source)` và `onDispose`.

### 8.2. onDispose không gỡ đúng listener

Sai:

~~~kotlin
DisposableEffect(source) {
    source.addListener(NoteListener { /* handler */ })
    onDispose {
        // Sai: đây là instance listener mới, khác object đã đăng ký.
        source.removeListener(NoteListener { /* handler */ })
    }
}
~~~

Sửa bằng lưu tham chiếu:

~~~kotlin
DisposableEffect(source) {
    val listener = NoteListener { /* handler */ }
    source.addListener(listener)

    onDispose { source.removeListener(listener) }
}
~~~

Nhiều API yêu cầu **đúng cùng instance object** khi unregister. Không dựa vào sự giống nhau của nội dung lambda để coi hai listener là một.

### 8.3. Key không đủ

Nếu resource phụ thuộc đồng thời `source` và `notebookId` nhưng effect chỉ có key `Unit` hoặc chỉ có `source`, đổi sổ tay sẽ khiến callback vẫn gắn với ID cũ. Cần đưa mọi yếu tố làm thay đổi **đăng ký thực tế** vào key.

### 8.4. Key thay đổi liên tục

Nếu key là một object mới được tạo mỗi recomposition mà so sánh không tương đương, effect sẽ remove/add liên tục dù nguồn thực tế không đổi. Đặt nguồn ở ViewModel/DI hoặc `remember` ở scope phù hợp nếu đó là một đối tượng cần ổn định, và dùng `rememberUpdatedState` cho callback được phép đổi mà không đòi đăng ký lại.

### 8.5. Lưu state hoặc chạy công việc dài trong onDispose

Sai về mặt vòng đời:

~~~kotlin
onDispose {
    // Không nên coi đây là điểm bảo đảm lưu bản nháp quan trọng:
    // repository.saveDraftToDiskBlocking(...)
}
~~~

Cleanup cần nhanh và theo hợp đồng tài nguyên. Đọc/ghi database nặng, network và các thao tác suspend nên được điều phối ở lớp dữ liệu/tác vụ nền; việc lưu bản nháp phải có điều kiện thành công và xử lý lỗi riêng.

### 8.6. Nhầm rời composition với app vào nền

Nếu Composable vẫn nằm trong cây UI khi app `ON_STOP`, effect có thể còn đăng ký receiver. Cần xác định rõ thời gian tồn tại cần thiết:

- **Khi nhánh UI tồn tại:** `DisposableEffect`.
- **Chỉ khi lifecycle STARTED/RESUMED:** observer/cơ chế lifecycle-aware có quy tắc start/stop riêng.
- **Trong suốt phiên chạy của app:** nơi sở hữu phù hợp có thể là repository/service/application, không nên giấu vào một composable ngẫu nhiên.

### 8.7. Bắt ngoại lệ khi cleanup nhưng bỏ qua rò rỉ

Một số API có thể ném lỗi nếu unregister hai lần hoặc nếu register chưa thành công. Thiết kế effect sao cho **mỗi đăng ký thành công có đúng một cleanup**, giữ trạng thái nội bộ nếu API phức tạp, và xử lý trường hợp đăng ký thất bại có chủ đích. Không bọc tất cả bằng `catch (Exception) { }` rồi tiếp tục: lỗi đăng ký/hủy đăng ký sẽ khó phát hiện.

### 8.8. Dùng callback stale sau khi cha recompose

Nếu callback trong listener đóng trên một state cũ nhưng callback thay đổi không nằm trong keys, listener có thể gọi logic cũ. Sử dụng `rememberUpdatedState` cho logic mới nhất mà không cần đăng ký lại. Nếu bản chất subscription thay đổi, phải đổi key tương ứng.

---

## 9. Kiểm thử effect bằng nguồn sự kiện giả

Cần kiểm chứng ít nhất ba tính chất:

1. Một lần vào composition tạo **một** đăng ký.
2. Recomposition với cùng key **không** tăng số listener.
3. Khi component biến mất hoặc key thay đổi, đăng ký cũ được **gỡ đúng một lần**.

### 9.1. Fake source đếm đăng ký

~~~kotlin
class FakeNoteEventSource : NoteEventSource {
    private val listeners = mutableSetOf<NoteListener>()

    var registrationCount: Int = 0
        private set

    var removalCount: Int = 0
        private set

    val activeCount: Int
        get() = listeners.size

    override fun addListener(listener: NoteListener) {
        check(listeners.add(listener)) { "Listener đã được đăng ký" }
        registrationCount++
    }

    override fun removeListener(listener: NoteListener) {
        check(listeners.remove(listener)) { "Listener không tồn tại" }
        removalCount++
    }

    fun emitChanged(notebookId: Long) {
        listeners.toList().forEach { it.onNoteChanged(notebookId) }
    }
}
~~~

Fake này kiểm tra rằng cleanup gỡ đúng instance và cho phép quan sát số listener còn sống. `listeners.toList()` lấy snapshot trước khi phát sự kiện, giúp giả lập an toàn hơn nếu callback làm thay đổi tập listener trong lúc đang phát. Nó không mô phỏng toàn bộ tính đồng thời của SDK thực tế.

### 9.2. UI test: một đăng ký rồi dispose khi ẩn

~~~kotlin
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class DisposableEffectTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun registerOnce_thenUnregisterWhenHidden() {
        val source = FakeNoteEventSource()
        val showObserver = mutableStateOf(true)

        rule.setContent {
            if (showObserver.value) {
                ObserveNotebookChanges(
                    source = source,
                    notebookId = 42L,
                    onNoteChanged = {}
                )
            }
        }

        rule.runOnIdle {
            assertEquals(1, source.registrationCount)
            assertEquals(1, source.activeCount)
            showObserver.value = false
        }

        rule.waitForIdle()

        rule.runOnIdle {
            assertEquals(1, source.removalCount)
            assertEquals(0, source.activeCount)
        }
    }
}
~~~

Ở đây `showObserver.value = false` làm nhánh `ObserveNotebookChanges` không còn trong composition. `onDispose` phải chạy và bỏ listener. Test khẳng định hành vi observable, không chỉ kiểm tra rằng mã có chứa chữ `onDispose`.

### 9.3. UI test: đổi key thì gỡ cũ, tạo mới

Đặt test thứ hai **trong cùng lớp** `DisposableEffectTest`:

~~~kotlin
@Test
fun changingNotebookId_restartsSubscription() {
    val source = FakeNoteEventSource()
    val notebookId = mutableLongStateOf(42L)
    val seen = mutableListOf<Long>()

    rule.setContent {
        ObserveNotebookChanges(
            source = source,
            notebookId = notebookId.longValue,
            onNoteChanged = { seen.add(it) }
        )
    }

    rule.runOnIdle {
        assertEquals(1, source.registrationCount)
        source.emitChanged(42L)
        notebookId.longValue = 43L
    }

    rule.waitForIdle()

    rule.runOnIdle {
        assertEquals(1, source.removalCount)
        assertEquals(2, source.registrationCount)
        assertEquals(1, source.activeCount)

        source.emitChanged(42L) // Sổ 42 không còn được theo dõi.
        source.emitChanged(43L)
        assertEquals(listOf(42L, 43L), seen)
    }
}
~~~

Để biên dịch đoạn test này, thêm import `androidx.compose.runtime.mutableLongStateOf` và các import test ở mẫu trước. Test chỉ thay key `notebookId`, dùng cùng `source`; vì vậy nếu listener cũ bị giữ lại, sự kiện sổ `42` vẫn vào `seen` và test sẽ thất bại.

### 9.4. UI test: callback đổi nhưng không đăng ký lại

Đặt test thứ ba **trong cùng lớp** `DisposableEffectTest`. Khi chỉ callback thay đổi, nguồn và notebook ID giữ nguyên, listener cũ vẫn hoạt động và gọi callback mới:

~~~kotlin
@Test
fun updatingCallback_keepsRegistrationAndUsesLatestLambda() {
    val source = FakeNoteEventSource()
    val seen = mutableListOf<String>()
    val callback = mutableStateOf<(Long) -> Unit>({ seen.add("ban đầu") })

    rule.setContent {
        ObserveNotebookChanges(
            source = source,
            notebookId = 42L,
            onNoteChanged = callback.value
        )
    }

    rule.runOnIdle {
        assertEquals(1, source.registrationCount)
        callback.value = { seen.add("mới") }
    }

    rule.waitForIdle()

    rule.runOnIdle {
        source.emitChanged(42L)
        assertEquals(listOf("mới"), seen)
        assertEquals(1, source.registrationCount)
        assertEquals(0, source.removalCount)
    }
}
~~~

Test này phát hiện lỗi **stale callback** nếu bỏ `rememberUpdatedState`, đồng thời phát hiện đăng ký thừa nếu đưa callback làm key khi không cần.

### 9.5. Cần kiểm tra thêm khi tích hợp Android

| Kiểm thử | Kỳ vọng |
|---|---|
| Đổi trạng thái UI khiến recomposition liên tục | Không tăng registrationCount khi keys giữ nguyên |
| Điều hướng sổ `42` → `43` | Listener `42` bị gỡ, listener `43` được thêm |
| Rời màn hình sổ tay hoàn toàn | Không còn listener gắn với screen đó |
| Xoay màn hình tạo Activity mới | Đăng ký của composition cũ được gỡ; composition mới đăng ký theo owner/context mới |
| Nhận broadcast hệ thống | UI cập nhật đúng, không xử lý trùng |
| Cho app vào nền | Kết quả theo chính sách mong muốn: effect composition có thể còn; lifecycle STARTED/STOPPED phải được xử lý riêng |
| Cập nhật callback từ màn hình cha | Listener gọi callback mới nhất, không bị đăng ký lặp |

Không cần tạo test phản chiếu từng dòng implementation; các test hữu ích là những test có thể phát hiện rò rỉ listener, sai key và callback cũ.

---

## 10. Bài thực hành: gỡ listener khi đổi sổ tay

### 10.1. Đề bài

Ứng dụng học đang hiển thị sổ tay `42` và đăng ký listener để nhận sự kiện `onNoteChanged`. Người học sau đó chọn sổ `43` trên cùng màn hình (UI thay `notebookId` nhưng composable vẫn ở vị trí cũ), rồi đóng màn hình chi tiết.

Đoạn mã cần hoàn thiện:

~~~kotlin
@Composable
fun PracticeNotebookObserver(
    source: NoteEventSource,
    notebookId: Long,
    onChanged: (Long) -> Unit
) {
    // TODO: nhớ callback mới nhất.
    // TODO: đăng ký listener gắn với source và notebookId.
    // TODO: giải phóng đúng listener khi key đổi/rời composition.
}
~~~

Yêu cầu:

1. Sử dụng `DisposableEffect` với **những key đủ để phản ánh đăng ký**.
2. Chỉ xử lý sự kiện khi `changedId == notebookId`.
3. Không đăng ký lại chỉ vì callback `onChanged` thay đổi do cha recompose.
4. Mỗi lần đăng ký phải có một lần `removeListener` đúng instance.
5. Giải thích số đăng ký/hủy khi đi từ sổ `42` sang `43` rồi đóng màn hình.

Dữ liệu kiểm chứng:

| Mốc | Source hiện tại | Notebook ID | Số listener hoạt động mong đợi |
|---|---|---|---|
| Lần đầu mở | A | `42` | 1 |
| Cha recompose, source/ID không đổi | A | `42` | 1 |
| Chuyển sang sổ khác | A | `43` | 1 (listener cũ gỡ, mới thêm) |
| Rời màn hình | A | Không còn | 0 |
| Mở lại sổ `42` | A | `42` | 1 |

Không yêu cầu bất kỳ tác vụ đồng bộ WorkManager hoặc ghi Room trong bài này; ta chỉ kiểm chứng **vòng đời subscription**.

### 10.2. Lời giải tham khảo

~~~kotlin
@Composable
fun PracticeNotebookObserver(
    source: NoteEventSource,
    notebookId: Long,
    onChanged: (Long) -> Unit
) {
    val latestOnChanged by rememberUpdatedState(onChanged)

    DisposableEffect(source, notebookId) {
        val listener = NoteListener { changedId ->
            if (changedId == notebookId) {
                latestOnChanged(changedId)
            }
        }

        source.addListener(listener)

        onDispose {
            source.removeListener(listener)
        }
    }
}
~~~

**Giải thích số lần:**

- Vào sổ `42`: `addListener` một lần; tổng add = 1, remove = 0, active = 1.
- Recomposition không đổi key: không tăng add/remove.
- Chuyển `42` → `43`: `removeListener` cũ một lần rồi `addListener` mới một lần; tổng add = 2, remove = 1, active = 1.
- Rời composition: remove listener `43`; tổng add = 2, remove = 2, active = 0.
- Mở lại sổ `42`: một effect instance mới đăng ký; tổng add = 3, remove = 2, active = 1.

Những con số này giả định một instance source A và một observer ở một vị trí trong composition, không có nhánh khác cũng đăng ký cùng nguồn.

### 10.3. Câu hỏi đào sâu

1. Nếu dùng `DisposableEffect(Unit)` thay cho `DisposableEffect(source, notebookId)`, lỗi gì xuất hiện khi đổi sổ?
2. Nếu bỏ `rememberUpdatedState` và callback từ cha thay đổi nhưng key không đổi, listener có thể gọi callback nào?
3. Nếu `onDispose` tạo một `NoteListener` mới để remove, vì sao không giải phóng được listener cũ?
4. Nếu Activity vào nền nhưng Composable vẫn nằm trong composition, `onDispose` có chạy ngay không?
5. Nếu UI muốn “chỉ nghe trong trạng thái STARTED”, nên dựa vào vòng đời nào?
6. Có thể dùng `DisposableEffect` để đồng bộ ghi chú lên server khi có mạng và retry sau khi đóng app không? Vì sao?
7. Nếu callback chỉ cần phản ánh body của ghi chú đang hiển thị, nhưng dữ liệu đến từ Room `Flow`, có nhất thiết tạo `NoteEventSource` và listener riêng không?

**Đáp án tự kiểm tra:** (1) listener có thể tiếp tục lọc ID cũ; (2) callback bị đóng trong effect cũ; (3) hầu hết nguồn quản lý listener theo identity; (4) không bảo đảm; (5) Android Lifecycle với cơ chế start/stop thích hợp; (6) không, WorkManager là cơ chế phù hợp hơn cho công việc cần bảo đảm khi offline; (7) không, có thể thu thập Flow lifecycle-aware trong ViewModel/Compose.

---

## 11. Checklist hoàn thành

- [ ] Có một nhu cầu **đăng ký và gỡ đăng ký** thật sự; không lạm dụng effect cho biểu thức UI thuần.
- [ ] Đăng ký tài nguyên ở trong `DisposableEffect`, không thực hiện ở thân Composable.
- [ ] Key chứa đúng những phụ thuộc làm thay đổi subscription: nguồn, owner, ID hoặc session.
- [ ] `onDispose` là phần cleanup tương ứng và sử dụng **cùng instance** tài nguyên đã đăng ký.
- [ ] Callback có thể đổi mà không cần re-register được xử lý bằng `rememberUpdatedState`.
- [ ] Đã phân biệt **rời composition** với **Activity ON_STOP**.
- [ ] Không dựa vào `onDispose` để bảo đảm lưu bản nháp hoặc đồng bộ mạng.
- [ ] Không thực hiện xử lý blocking dài hoặc suspend trong cleanup.
- [ ] Đã thử recomposition cùng key không tạo listener trùng.
- [ ] Đã thử key đổi thì cleanup cũ và đăng ký mới.
- [ ] Đã thử rời màn hình thì active listener về 0.
- [ ] Với receiver/lifecycle observer Android, đã kiểm tra cờ, phiên bản thư viện và chính sách foreground thực tế.

**Kết quả cần ghi nhớ:** `DisposableEffect` cho phép mô tả rành mạch **“khi nhánh UI này tồn tại với key này, tôi sở hữu một đăng ký; khi không còn đúng nữa, tôi phải giải phóng nó”**. Đặt đúng key, giữ đúng listener và hiểu rõ ranh giới composition sẽ giúp màn hình Compose cập nhật chính xác mà không rò rỉ tài nguyên.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Side effects in Compose](https://developer.android.com/develop/ui/compose/side-effects)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Lifecycle in Jetpack Compose](https://developer.android.com/topic/libraries/architecture/compose)
- [Android Developers — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts)
- [Android Developers — Core ContextCompat.registerReceiver](https://developer.android.com/reference/androidx/core/content/ContextCompat#registerReceiver(android.content.Context,android.content.BroadcastReceiver,android.content.IntentFilter,int))
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
