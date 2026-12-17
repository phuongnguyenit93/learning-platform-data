# Phát hiện công việc chặn luồng chính bằng StrictMode và trace

Một màn hình **Jetpack Compose** trong ứng dụng ghi chú mở ra rất chậm. Người dùng chạm vào danh sách nhưng giao diện đứng hình trong khoảng một giây, dù mạng vẫn hoạt động. Logcat xuất hiện `StrictMode policy violation` về đọc tệp. Người lập trình thấy `Room`, `DataStore`, một phép lọc danh sách dài và một thư viện đọc ảnh đều được gọi gần thời điểm mở màn. **Thao tác nào đang chặn luồng chính? Violation nào có quan hệ nhân quả với khung hình bị trễ?**

Muốn trả lời có căn cứ, cần kết hợp hai loại công cụ:

- **StrictMode** phát hiện một số thao tác **đáng ngờ** trên luồng hiện tại, đặc biệt truy cập đĩa hoặc mạng trên main/UI thread, và một số vấn đề tài nguyên ở cấp VM. Nó có thể cho stack trace để tìm đường gọi.
- **System trace** (Android Studio System Trace hoặc Perfetto) hiển thị các lát thời gian của tiến trình, main thread, RenderThread, scheduler, frame, Binder và những vùng mã ứng dụng đã đánh dấu. Trace giúp thấy main thread **bận tính toán, bị chặn khi chờ I/O/lock, hay không được CPU scheduling**.

Bài **“Phát hiện công việc chặn luồng chính bằng StrictMode và trace”** thuộc chương **Chẩn đoán lỗi**, nằm trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: viết Android bằng Kotlin và Jetpack Compose, tổ chức màn hình qua ViewModel/Flow, lưu bằng Room, đồng bộ ngoại tuyến và xử lý WorkManager, kiểm thử trên thiết bị rồi đo hiệu năng trước khi phát hành qua Google Play.

> **Nguyên tắc:** StrictMode là **bộ phát hiện có chọn lọc**, không phải đồng hồ đo mọi khối lệnh. Trace là **bằng chứng thời gian**, không tự chứng minh nguyên nhân nếu không đối chiếu stack/call site và điều kiện chạy. Một kết luận tốt cần **tái hiện → phát hiện → khoanh vùng trace → sửa nguyên nhân → đo lại cùng kịch bản**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích vai trò của main thread/Looper với input, lifecycle, Compose và frame scheduling.
2. Phân biệt **jank**, **frozen UI**, **ANR**, chậm mở màn và chậm đồng bộ nền.
3. Hiểu một khung hình 60 Hz có chu kỳ tham chiếu khoảng **16,67 ms**, 120 Hz khoảng **8,33 ms**, nhưng ngân sách thực tế phụ thuộc pipeline và deadline.
4. Đặt đúng `StrictMode.ThreadPolicy` trong bản **debug/test** để phát hiện disk read, disk write và network trên main thread.
5. Dùng `StrictMode.VmPolicy` để chẩn đoán leak tài nguyên, không nhầm với main-thread blocking.
6. Phân biệt `detect...` với `penalty...`, đặc biệt `penaltyLog` và những penalty làm crash.
7. Hiểu policy **theo thread** và policy **theo VM/process**, không áp nhầm cấu hình main thread cho mọi background thread.
8. Giải thích vì sao `StrictMode.noteSlowCall` cần đánh dấu thủ công và **không tự đo duration** của một khối code.
9. Tìm stack trace/Logcat của violation và liên kết nó với đường gọi Kotlin/Compose cụ thể.
10. Bọc các đoạn đồng bộ bằng `Trace.beginSection/endSection` hoặc `androidx.tracing.trace { }` đúng thread và `try/finally`.
11. Phân biệt synchronous trace sections với asynchronous trace sections khi có coroutine suspension.
12. Ghi và đọc System Trace bằng Android Studio/Perfetto, xác định main thread, frame timeline, CPU scheduling và trace slices.
13. Phân loại main thread **Running/Runnable/Sleeping/Blocked** theo bằng chứng, không suy mọi khoảng trống là I/O.
14. Tìm nguyên nhân chậm do `File`/`SharedPreferences`, JSON/crypto/bitmap CPU, lock, synchronous Binder hoặc Compose composition.
15. Chuyển **blocking** file/network/CPU công việc khỏi main thread đúng lớp repository/use case và dispatcher.
16. Giữ việc cập nhật state/UI trên main; không truy cập Compose/View hierarchy từ worker thread.
17. Hiểu `suspend`/`launch` không tự bảo đảm một phép tính đồng bộ đã rời main.
18. Biết Room suspend DAO và DataStore Flow đã hỗ trợ bất đồng bộ ở mức nào, không thêm dispatcher vô nghĩa hoặc đọc chặn trong Composable.
19. Tránh `runBlocking`, `Thread.sleep`, `Future.get` hoặc khóa đồng bộ trong event handler của UI.
20. Đo trước/sau bằng kịch bản giống nhau, warm-up, frame metrics và release-like build khi thích hợp.
21. Dùng Macrobenchmark/`FrameTimingMetric`, composition tracing hoặc custom trace để xác nhận cải thiện.
22. Biết giới hạn của công cụ debug, false positives, overhead và cách bảo vệ dữ liệu cá nhân trong trace/log.
23. Tạo bộ ca kiểm thử có **StrictMode logs + trace evidence + UI assertion** và không dựa vào một số millisecond cứng trên mọi máy.
24. Phân tích tình huống mở màn ghi chú bị trễ, Room query, file import, sắp xếp 10.000 item và WorkManager cập nhật UI.

## 2. Tình huống xuyên suốt: Notes Offline mở màn bị đứng

Ứng dụng **Notes Offline** chứa:

- Account **A** với ghi chú `N01`; account **B** cũng có `N01` nhưng dữ liệu khác.
- Màn `NotesHomeScreen` dùng **Jetpack Compose**, `NotesViewModel` và Room `Flow` cho danh sách.
- `DataStore` lưu tùy chọn sắp xếp.
- Một attachment ảnh có thể được import bằng `ContentResolver`.
- Outbox trong Room chứa mutation cần WorkManager gửi lên server; WorkManager cập nhật trạng thái sync.
- Backend và dữ liệu mẫu được kiểm soát khi đo; không dựa tốc độ Internet công cộng.

Bản đang có lỗi giả định:

```text
User chạm "Mở sổ tay"
   |
   +-- UI Compose đọc preferences bằng API blocking
   +-- Repository đọc JSON metadata trong file nhỏ
   +-- Sort 10.000 note bằng comparator tốn CPU
   +-- Flow Room phát danh sách sau I/O
   +-- Compose dựng danh sách và ảnh thumbnail
   |
   +-- Người dùng thấy lag/touch không phản hồi
```

Ta phải xác định **nhánh nào ở main thread, khi nào, bao lâu**, rồi sửa một cách đo được. Không được kết luận lỗi chỉ vì code path có từ “database” hoặc “network”.

## 3. Main thread chịu trách nhiệm gì?

Android UI thread xử lý các thông điệp của main Looper, input callbacks, lifecycle dispatch, nhiều cập nhật UI/View và các bước của **Compose composition/layout/draw**. Main thread không được bị một tác vụ chặn kéo dài, vì:

- Input mới phải chờ message đang chạy hoàn tất.
- Frame deadline có thể bị lỡ dù RenderThread/GPU vẫn hoạt động.
- Activity/Service/BroadcastReceiver callbacks có thể phản hồi chậm.
- Một khối đồng bộ không nhường quyền điều khiển cho scheduler coroutine.
- ANR có thể xảy ra nếu hệ thống chờ quá thời hạn theo **loại ANR**, không phải cứ đúng một mốc cho mọi tình huống.

### 3.1. So sánh hiện tượng

| Hiện tượng | Dấu hiệu | Công cụ nên dùng |
| --- | --- | --- |
| **Một frame jank** | Frame vượt deadline, cuộn giật | Frame timeline, Macrobenchmark frame metrics, Perfetto |
| **Nhiều frame liên tiếp trễ** | UI chậm khi mở/scroll | Trace main thread + Compose |
| **UI freeze** | Không phản hồi tạm thời | System trace, Thread dump, Logcat |
| **ANR input dispatch** | Event không được phản hồi trong deadline OS | ANR report, tombstone/trace, Perfetto |
| **Nền sync chậm** | WorkManager mất lâu nhưng UI vẫn mượt | Worker/HTTP tracing, WorkInfo/Room state |
| **Jank dù main không làm I/O** | CPU scheduling, locks, RenderThread hoặc GPU bottleneck | Trace threads + frame timeline |

**Không** coi mọi biểu hiện “màn trống” là main-thread violation: có thể UI đúng thiết kế đang ở `Loading`, network chậm hoặc một `StateFlow` chưa có collector.

### 3.2. Frame budget phải dựa thiết bị

| Tần số làm tươi | Chu kỳ một frame (xấp xỉ) |
| --- | ---: |
| 60 Hz | 16,67 ms |
| 90 Hz | 11,11 ms |
| 120 Hz | 8,33 ms |

Đây là **chu kỳ tham chiếu**, không phải toàn bộ thời gian được dành riêng cho Kotlin trên main. Frame pipeline còn input, animation, layout, draw, RenderThread và hệ thống. Một việc đồng bộ 12 ms có thể nguy hiểm ở 120 Hz, trong khi 12 ms đơn lẻ không tự bảo đảm frame sẽ jank trên 60 Hz; đo **frame overrun** thực tế sẽ chính xác hơn.

## 4. StrictMode: công cụ phát hiện chứ không phải profiler

`StrictMode` cung cấp:

- **ThreadPolicy:** phát hiện một số hành vi trên **thread được gắn policy** — disk read/write, network, custom slow call, v.v.
- **VmPolicy:** phát hiện hành vi đáng ngờ liên quan toàn tiến trình/VM — leak `Closeable`, SQLite cursor, Activity, registration và một số vấn đề khác theo API level.
- **Penalties:** xử lý khi phát hiện — log, listener, crash và một số phương án khác.

```mermaid
flowchart TD
    A[App debug/test] --> B[Set ThreadPolicy cho main thread]
    A --> C[Set VmPolicy cho process]
    B --> D{Phát hiện disk/network/custom marker?}
    C --> E{Leak/resource/VM issue?}
    D --> F[StrictMode violation + stack/log]
    E --> F
    F --> G[Tái hiện action và capture System Trace]
    G --> H[So khớp time window + main thread slice]
    H --> I[Định vị code, sửa và đo lại]
```

### 4.1. Không phải mọi thao tác “chậm” đều bị bắt

StrictMode thường phát hiện **loại hành vi**; nó không đo được:

- Một `List.sortedWith` chạy CPU 250 ms không gọi I/O.
- Một vòng lặp JSON parse thuần CPU không dùng `StrictMode.noteSlowCall`.
- Main thread chờ `CountDownLatch.await` mà không chạm disk/network.
- Binder IPC chậm, nếu không có violation phù hợp.
- Frame bị trễ do GPU/RenderThread.
- Network của Worker chạy trên background thread, nếu policy chỉ được gắn vào main.

Đây là lý do **“không có StrictMode violation” không tương đương “không có main-thread blocking”**.

### 4.2. Violation không đồng nghĩa ANR

Một disk read rất nhỏ trong startup có thể bị log dù frame vẫn đạt deadline; một CPU loop gây ANR có thể không bị StrictMode báo. Mục tiêu là **dùng StrictMode để tìm đường gọi đáng ngờ và trace để đo mức độ/tác động**.

## 5. Cấu hình `StrictMode.ThreadPolicy` cho debug build

### 5.1. Ứng dụng Kotlin

```kotlin
import android.app.Application
import android.os.StrictMode

class NotesApplication : Application() {

    override fun onCreate() {
        super.onCreate()

        if (BuildConfig.DEBUG) {
            installDebugStrictMode()
        }
    }

    private fun installDebugStrictMode() {
        // Application.onCreate() chạy trên main thread
        // trong process ứng dụng thông thường.
        val threadPolicy =
            StrictMode.ThreadPolicy.Builder()
                .detectDiskReads()
                .detectDiskWrites()
                .detectNetwork()
                .detectCustomSlowCalls()
                .penaltyLog()
                .build()

        StrictMode.setThreadPolicy(threadPolicy)
    }
}
```

Cần khai báo `NotesApplication` trong `AndroidManifest.xml`:

```xml
<application
    android:name=".NotesApplication"
    ... />
```

**Đây là đoạn cấu hình chính của ứng dụng**, đặt trong đúng package/module để có `BuildConfig.DEBUG` của variant hiện hành. Nếu `BuildConfig` thuộc namespace khác, import đúng hoặc truyền một flag debug từ build configuration. Không giả định thêm toàn bộ code sample là có thể chạy nếu chưa có Android Gradle app.

### 5.2. Vì sao phải đặt ở main?

`StrictMode.setThreadPolicy` áp dụng cho **thread gọi nó**. Trong ứng dụng Android thông thường, `Application.onCreate` được gọi trên main thread của process chính. Nếu đặt policy trong một `launch(Dispatchers.IO)` rồi tưởng main đã được giám sát, test sẽ bỏ sót I/O ở UI.

### 5.3. App nhiều process

Nếu ứng dụng khai báo `android:process=":sync"` cho một Service hoặc có tiến trình riêng, `Application` có thể được tạo trong từng process. `VmPolicy` là theo **process**, còn `ThreadPolicy` là theo **thread**. Khi test cần kiểm tra main thread của tiến trình khác, phải hiểu nơi policy đã được cài và log thuộc PID nào.

### 5.4. Vì sao không dùng `penaltyDeath` mặc định?

`penaltyLog()` đủ cho bước học/debug quan sát. `penaltyDeath()` hoặc `penaltyDeathOnNetwork()` có thể kill process; điều đó hữu ích với **test chủ động nhắm một vi phạm**, nhưng khiến app debug crash ngay trong framework startup hoặc các thư viện thứ ba và làm mất cơ hội capture trace.

Không bật penalty crash mặc định cho người dùng production. Tùy chính sách đội dự án, có thể có một CI/debug variant nghiêm ngặt riêng, với phạm vi rõ và false-positive triage.

## 6. `StrictMode.VmPolicy`: bổ trợ, không thay ThreadPolicy

Một số lỗi tài nguyên như không đóng `InputStream`, `Cursor` hoặc leaked registration không nhất thiết làm main bị chặn trong lượt đo, nhưng sẽ gây áp lực tài nguyên và tạo bất ổn về sau.

```kotlin
private fun installDebugStrictMode() {
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectDiskReads()
            .detectDiskWrites()
            .detectNetwork()
            .detectCustomSlowCalls()
            .penaltyLog()
            .build()
    )

    StrictMode.setVmPolicy(
        StrictMode.VmPolicy.Builder()
            .detectLeakedClosableObjects()
            .detectLeakedSqlLiteObjects()
            .detectActivityLeaks()
            .penaltyLog()
            .build()
    )
}
```

Nếu dùng ví dụ thứ hai, hãy **thay** phương thức `installDebugStrictMode` của ví dụ đầu, không khai báo hai phương thức trùng chữ ký trong cùng class.

**Những điều không được suy sai:**

- `detectLeakedClosableObjects` có thể phát hiện muộn khi đối tượng được finalization/GC; không là assertion deterministic “ngay lúc user đóng màn”.
- Một log leak VM **không tự chứng minh** main đang bị block ngay lúc đó.
- `detectAll()` có thể bật nhiều rule khác theo phiên bản Android; nếu dùng, phải rà noise và chính sách dữ liệu.
- Một API mới trong `StrictMode.VmPolicy.Builder` có thể chỉ có từ Android API level mới; không gọi method chưa hỗ trợ trên minSdk cũ mà không gate.

## 7. Lựa chọn detector và penalty

| Cấu hình | Dùng để | Ranh giới |
| --- | --- | --- |
| `detectDiskReads()` | Phát hiện đọc disk trên thread có policy | Không tự cho duration |
| `detectDiskWrites()` | Phát hiện ghi disk | Không chứng minh mọi I/O đều gây lag |
| `detectNetwork()` | Phát hiện thao tác network trên thread | Không chứng minh server request nào cũng sync/block |
| `detectCustomSlowCalls()` + `noteSlowCall()` | Đánh dấu nơi code tự tuyên bố đáng nghi | `noteSlowCall` là **marker**, không đo elapsed |
| `detectLeakedClosableObjects()` | Phát hiện closeable leak theo VM policy | Có thể nondeterministic theo GC |
| `penaltyLog()` | Ghi Logcat/stack để debug | Có overhead/log có thể rate-limited |
| `penaltyDeath()` | Làm process chết khi policy violation | Chỉ test/variant có chủ ý |
| `penaltyListener(...)` | Gửi violation tới listener trên Executor | Phải xét API level/giới hạn listener và không log dữ liệu nhạy cảm |
| `permitDiskReads()` | Tạm cho một trường hợp đọc disk | Làm giảm độ phủ trong phạm vi bật |
| `permitAll()` | Tắt detector trên thread | Thường che bug; không là “cách sửa” |

**Mẹo:** Lúc đầu tập trung `disk/network + penaltyLog`, tái hiện được một vấn đề rồi mới mở rộng rule. Bật tất cả các detector cùng lúc có thể trộn framework/library violations với lỗi nghiệp vụ cần ưu tiên.

## 8. Đọc một StrictMode violation từ Logcat

Ví dụ **log minh họa**, không phải log thu từ máy đang chạy:

```text
2026-12-15 12:00:02.115  19021-19021  StrictMode
D  StrictMode policy violation; ~duration=28 ms:
android.os.strictmode.DiskReadViolation
 at java.io.FileInputStream.open0(Native Method)
 at .../settings/BlockingSettingsStore.read(...)
 at .../NotesHomeScreen(...)
 at ...
```

**Cách đọc:**

1. `19021-19021` có cùng PID/TID trong ví dụ; với main thread thường PID=main TID, nhưng cần đối chiếu thông tin tiến trình/tên thread thực.
2. `DiskReadViolation` là loại rule bị bắt.
3. Stack frame **đầu tiên thuộc mã app** mới thường là nơi nên điều tra, không phải `FileInputStream`.
4. Duration trong log, nếu có, là thông tin của cơ chế StrictMode và **không tự là toàn bộ latency màn hình**.
5. Cần chụp trace **đúng lúc user bấm mở sổ tay** để xem read này có nằm trong slice gây frame overrun hay không.

### 8.1. Phân loại nơi có vi phạm

| Stack/call site | Giả thuyết | Bước tiếp theo |
| --- | --- | --- |
| `NotesHomeScreen` gọi `File.readText()` | Disk I/O trong composition | Mark trace, đưa I/O vào data layer |
| `ViewModel.init` gọi blocking read | Main bị block lúc init | Chuyển sang suspend/IO + Loading |
| `SharedPreferences` trong click/constructor | Synchronous disk/cache access | DataStore Flow hoặc preload async |
| `ContentResolver.openInputStream` ở onClick | Provider Binder/file I/O | Import qua IO dispatcher |
| `SQLiteDatabase.rawQuery` sync | Query trực tiếp main | Room suspend DAO và repository |
| `WorkManager` tạo lần đầu từ UI | Initialization có thể chạm disk | Profiling startup, tránh tạo/đợi sync từ UI |
| `BitmapFactory.decode...` trên main | Decode file/CPU ảnh | Lazy loading/image library/IO hoặc Default tùy workload |
| Hệ thống/thư viện | Có thể là platform startup hoặc SDK | Khoanh vùng và có bằng chứng mới sửa |

### 8.2. Logcat không phải định dạng contract cố định

Tên thread, độ dài stack, ghi duration và kiểu message có thể khác theo Android/API/OEM hoặc dạng penalty. Không parse một chuỗi duy nhất rồi coi không khớp = không có lỗi. Trong CI, đọc `Violation` qua listener khi có hỗ trợ, hoặc dùng instrumentation đo kết quả; vẫn cần trên-device trace cho performance.

## 9. Những thao tác dễ gây blocking trong Kotlin/Compose

```kotlin
// PHẢN VÍ DỤ: đều nằm trong đường tạo UI.
@Composable
fun BadNotesHomeScreen(
    file: File,
    allNotes: List<Note>
) {
    // Đọc file đồng bộ khi composition:
    val json = file.readText()

    // Việc tính toán CPU dài xảy ra trên main:
    val sorted = allNotes.sortedWith(
        compareBy(
            { expensiveNormalize(it.title) },
            { it.noteId }
        )
    )

    Text("Đọc " + json.length +
        " ký tự, có " + sorted.size + " ghi chú")
}
```

Ví dụ này chỉ là **phản ví dụ**, `Note`/`expensiveNormalize` là model/hàm của ứng dụng. Không dùng mã này trong release app. Các rủi ro:

- Composition được gọi lại, khiến công việc lặp.
- `File.readText()` có disk I/O → StrictMode có thể bắt.
- Sort/normalize tốn CPU nhưng **không tạo DiskViolation**.
- Nếu `allNotes` lớn, vừa sort vừa Compose trên main có thể vượt frame deadline.
- Chuyển `Text(...)` sang worker thread là sai; chỉ chuyển data processing khỏi main.

### 9.1. Một `remember` không tự chuyển công việc khỏi main

```kotlin
// PHẢN VÍ DỤ:
val sorted = remember(allNotes) {
    allNotes.sortedWith(expensiveComparator)
}
```

`remember` có thể giảm số lần tính lại **khi key không đổi**, nhưng phép tính ban đầu vẫn chạy trong composition trên main. Cần tối ưu thuật toán/truy vấn/đặt tính toán ở data layer nếu thật sự nặng.

### 9.2. `LaunchedEffect` cũng có thể chặn main

```kotlin
// PHẢN VÍ DỤ:
LaunchedEffect(noteId) {
    // LaunchedEffect được chạy trên coroutine context
    // của composition, thường Main.
    val bytes = File(path).readBytes()
    renderable = expensiveDecode(bytes)
}
```

`suspend` syntax không tự làm `readBytes()` hoặc `expensiveDecode()` non-blocking. Cần dùng `withContext(Dispatchers.IO)` cho blocking file API và `Dispatchers.Default` cho CPU-heavy transform, hoặc dùng thư viện đã cung cấp hàm suspend main-safe.

## 10. Cách sửa: repository chịu trách nhiệm main-safe

Chúng ta chuyển phần I/O và CPU transform sang data layer, rồi ViewModel publish một `StateFlow` cho Compose.

### 10.1. Model và contracts

```kotlin
data class NoteSummary(
    val accountId: String,
    val noteId: String,
    val title: String,
    val updatedAtMillis: Long
)

interface NoteSummarySource {
    suspend fun loadSummaries(
        accountId: String
    ): List<NoteSummary>
}

interface SettingsSource {
    suspend fun loadSortAscending(): Boolean
}
```

`loadSummaries` và `loadSortAscending` là **suspend contract**: implementation phải thật sự main-safe, không làm blocking I/O trong body rồi nói rằng vì có `suspend` nên an toàn.

### 10.2. Repository với dispatcher được tiêm

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class NotesHomeRepository(
    private val notes: NoteSummarySource,
    private val settings: SettingsSource,
    private val cpuDispatcher: CoroutineDispatcher =
        Dispatchers.Default
) {
    suspend fun load(
        accountId: String
    ): List<NoteSummary> {
        val ascending =
            settings.loadSortAscending()

        val sourceItems =
            notes.loadSummaries(accountId)

        return withContext(cpuDispatcher) {
            val byTime =
                if (ascending) {
                    compareBy<NoteSummary> {
                        it.updatedAtMillis
                    }
                } else {
                    compareByDescending<NoteSummary> {
                        it.updatedAtMillis
                    }
                }

            sourceItems.sortedWith(byTime)
        }
    }
}
```

Nếu `notes.loadSummaries` là Room **suspend DAO**, nó có cơ chế thực thi truy vấn ngoài main theo Room; nếu là `File.readText` sync được bọc vào một suspend function không dispatch, implementation vẫn **chặn caller**. Main-safety phải được kiểm tra ở từng adapter.

### 10.3. Adapter đọc file thật qua IO dispatcher

```kotlin
import java.io.File
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class FileSettingsSource(
    private val file: File,
    private val io: CoroutineDispatcher =
        Dispatchers.IO
) : SettingsSource {

    override suspend fun loadSortAscending(): Boolean =
        withContext(io) {
            if (!file.exists()) {
                true
            } else {
                file.readText().trim()
                    .equals("asc", ignoreCase = true)
            }
        }
}
```

**Trong ứng dụng thật:** Tùy chọn đơn giản nên ưu tiên DataStore/Flow. `FileSettingsSource` chỉ là ví dụ tương phản rõ “blocking file read có thể bị StrictMode bắt” với “file read ở dispatcher dành cho I/O”.

### 10.4. CPU khác IO

- `Dispatchers.IO`: file stream, blocking database API legacy, đọc ảnh từ URI, socket blocking.
- `Dispatchers.Default`: sắp xếp tập lớn, JSON parse đồng bộ, hash/transform CPU, lọc phức tạp.
- `Dispatchers.Main`: nhận state và cập nhật UI, điều phối lifecycle.

Đây là **hướng dẫn tổng quan**, không phải một lựa chọn dispatcher cố định cho mọi SDK. Nhiều suspend APIs như Retrofit suspend/Room suspend đã main-safe; không cần bọc toàn bộ trong `Dispatchers.IO` để “an toàn thêm”, vì có thể tăng context-switch không cần thiết.

## 11. Compose và StateFlow: Loading trước, danh sách sau

### 11.1. ViewModel chủ động gọi repository

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

sealed interface NotesHomeUiState {
    data object Loading : NotesHomeUiState

    data class Ready(
        val accountId: String,
        val notes: List<NoteSummary>
    ) : NotesHomeUiState

    data class Error(
        val message: String
    ) : NotesHomeUiState
}

class NotesHomeViewModel(
    private val repository: NotesHomeRepository
) : ViewModel() {

    private val mutableUiState =
        MutableStateFlow<NotesHomeUiState>(
            NotesHomeUiState.Loading
        )

    val uiState: StateFlow<NotesHomeUiState> =
        mutableUiState

    fun load(accountId: String) {
        viewModelScope.launch {
            mutableUiState.value =
                NotesHomeUiState.Loading

            try {
                val result = repository.load(accountId)
                mutableUiState.value =
                    NotesHomeUiState.Ready(
                        accountId,
                        result
                    )
            } catch (cancelled:
                kotlinx.coroutines.CancellationException
            ) {
                throw cancelled
            } catch (error: Exception) {
                mutableUiState.value =
                    NotesHomeUiState.Error(
                        "Không đọc được danh sách"
                    )
            }
        }
    }
}
```

**Giới hạn của ví dụ:** `load(accountId)` nếu được gọi liên tục với A rồi B có thể có callback cũ A về muộn và ghi UI sai account. Với sản phẩm multi-account, cần cancel job cũ, `flatMapLatest` theo account hoặc guard account/generation trước khi publish. Không suy rằng di chuyển I/O khỏi main đã tự giải quyết mọi race nghiệp vụ.

### 11.2. UI Compose nhận state, không đọc file

```kotlin
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NotesHomeContent(
    state: NotesHomeUiState
) {
    when (state) {
        NotesHomeUiState.Loading ->
            CircularProgressIndicator()

        is NotesHomeUiState.Error ->
            Text(state.message)

        is NotesHomeUiState.Ready ->
            LazyColumn {
                items(
                    items = state.notes,
                    key = {
                        it.accountId + ":" + it.noteId
                    }
                ) { note ->
                    Text(note.title)
                }
            }
    }
}
```

**Ghi nhớ:** `LazyColumn` không tự sửa việc sắp xếp 10.000 note trong Composable hoặc query `Room` blocking trên main. Nó chỉ giúp dựng item khi cần, còn nguồn dữ liệu và transform phải ở tầng phù hợp.

## 12. StrictMode và Room/DataStore: các hiểu nhầm phổ biến

| Tình huống | Đánh giá |
| --- | --- |
| `Room DAO suspend fun getNotes()` gọi từ ViewModel | Room đã tổ chức query bất đồng bộ theo contract; không kết luận blocking chỉ từ caller Main |
| `Room DAO fun getNotes(): List<...>` sync gọi từ UI | Có nguy cơ chặn và Room thường ngăn DB access main theo mặc định |
| `allowMainThreadQueries()` | **Không phải cách chữa** lag; bỏ một guard an toàn |
| `DataStore.data` dùng `Flow` và `stateIn` | Phù hợp đọc bất đồng bộ theo lifecycle; đo operator/transform của app vẫn có thể nặng |
| `dataStore.data.first()` trong `runBlocking` trên Main | Có thể chặn; `runBlocking` là vấn đề lớn |
| `SharedPreferences.getString` lúc startup | Có thể kích hoạt disk/cache initialization trên đường main; cần trace thực |
| `SharedPreferences.apply()` | Không cho phép kết luận mọi ghi đều không ảnh hưởng main; đo đường apply/flush nếu có jank |
| WorkManager enqueue từ click | Scheduler call không phải ACK; có thể có init/disk overhead; đừng `get()` Future trên Main |
| `collectAsStateWithLifecycle` | Thu state theo lifecycle, không làm mỗi operator phía trước trở nên rẻ |

### 12.1. Không gọi API blocking dưới lớp `suspend` tự tạo

```kotlin
// PHẢN VÍ DỤ: không tự chuyển thread.
suspend fun readBigFileWrong(file: File): String {
    return file.readText()
}
```

Sửa:

```kotlin
suspend fun readBigFileRight(
    file: File
): String =
    withContext(Dispatchers.IO) {
        file.readText()
    }
```

Một API suspend chỉ main-safe nếu implementation thực sự không chặn main, hoặc đã dispatch blocking work đúng nơi.

## 13. `StrictMode.noteSlowCall` cho code tự nghi ngờ

Nếu nghi thuật toán chuẩn hóa tiêu đề chậm nhưng **không làm I/O**, StrictMode không tự phát hiện CPU calculation đó. Có thể đánh dấu vị trí chủ động:

```kotlin
fun normalizeTitles(
    raw: List<String>
): List<String> {
    if (android.os.Looper.myLooper() ==
        android.os.Looper.getMainLooper()
    ) {
        // Đây là marker do developer gọi.
        StrictMode.noteSlowCall(
            "Notes.normalizeTitles on main"
        )
    }

    return raw.map { value ->
        value.trim().lowercase()
    }
}
```

**Quan trọng:** `noteSlowCall` không đo thời gian của `raw.map`, không tự xác định nó đã vượt 16 ms. Nó chỉ báo “tôi đánh dấu call này đáng nghi” nếu policy thread có `detectCustomSlowCalls`. Phải dùng **trace section hoặc benchmark** để có duration thực tế.

### 13.1. Tránh gọi marker mọi frame ở production

`noteSlowCall` tạo overhead/log nếu phát nhiều lần. Chỉ dùng trong debug/diagnostic mode, giới hạn phạm vi và không cho tên section/marker chứa nội dung note hoặc user ID.

## 14. Không dùng suppression để “sửa” performance

```kotlin
// PHẢN VÍ DỤ: che toàn bộ violations:
StrictMode.setThreadPolicy(
    StrictMode.ThreadPolicy.LAX
)
```

Hoặc:

```kotlin
// Chỉ nên dùng nếu đã có chứng cứ và phạm vi rõ.
// Đây KHÔNG phải giải pháp mặc định.
val oldPolicy = StrictMode.allowThreadDiskReads()
try {
    // Một phần platform/library initialization
    // thật sự chưa thể chuyển khỏi main.
    initializeKnownSmallResource()
} finally {
    StrictMode.setThreadPolicy(oldPolicy)
}
```

Trường hợp thứ hai phải được giải thích trong code, có trace chứng minh chi phí chấp nhận được, giới hạn đúng block và **khôi phục policy trong finally**. Không dùng nó quanh toàn bộ `Activity.onCreate`, `ComposeView.setContent` hoặc toàn bộ repository để làm Logcat yên lặng.

## 15. Trace là gì và khác method profiling như thế nào?

**System tracing** ghi các sự kiện/timeline từ ứng dụng và hệ thống: thread states, sched scheduling, frame timings, graphics pipeline, Binder IPC và **custom slices** app. Công cụ đọc phổ biến là Android Studio **System Trace** và **Perfetto UI**.

**Method tracing** ghi việc gọi/thoát các method ở mức chi tiết cao hơn, thường có overhead đáng kể và có thể thay đổi hiệu năng đáng kể. Khi tìm jank hoặc blocking ở main, **system tracing là bước khởi đầu tốt hơn**; method tracing dùng có chọn lọc khi đã khoanh vùng.

| Công cụ | Quan sát tốt | Giới hạn |
| --- | --- | --- |
| StrictMode | Loại vi phạm + stack đến call site | Không đo mọi CPU/lock hoặc frame |
| System Trace/Perfetto | Timeline thread/frame/scheduler/Binder | Cần chọn window đúng, có thể thiếu tên hàm app |
| Android Studio CPU profiler | CPU usage và thread/method tùy capture | Overhead và chế độ trace khác nhau |
| Compose composition tracing | Các composable/phase trong system trace | Cần dependency/cấu hình/version; overhead khác nhau |
| Recomposition tracing | State write gây recomposition | Overhead cao hơn; dùng để debug, **không** benchmark |
| Macrobenchmark | Frame timing/journey trên release-like APK | Không tự giải thích code path nếu không xem trace |
| Logcat | Violation/stack/crash/ANR tín hiệu | Timestamp/log sampling không là performance metric đủ |

## 16. Đánh dấu custom trace section trong Kotlin

### 16.1. `Trace.beginSection/endSection`

Android có API `android.os.Trace.beginSection` từ **API 18**. Section là khoảng thực thi **đồng bộ trên một thread**. Bắt buộc đóng đúng thread, thứ tự lồng nhau.

```kotlin
import android.os.Trace

fun sortNotesForDisplay(
    items: List<NoteSummary>
): List<NoteSummary> {
    Trace.beginSection("Notes.sortForDisplay")
    return try {
        items.sortedByDescending {
            it.updatedAtMillis
        }
    } finally {
        Trace.endSection()
    }
}
```

Khi bật system tracing phù hợp, có thể thấy slice `Notes.sortForDisplay` trên thread thật. Nếu nó chạy trên Main trong 90 ms, trace cung cấp bằng chứng rõ CPU processing đang chiếm frame window; nếu nó chạy trên Default worker thread, điều đó không trực tiếp chứng minh Main bị blocked.

### 16.2. Giới hạn tên trace section

Theo Android API reference:

- Tên `beginSection` giới hạn **127 Unicode code units**.
- Không cho tên chứa nội dung ghi chú, email, token hoặc URI nhạy cảm.
- Không cần thêm timestamp vào tên; Perfetto đã có thời gian.
- Một section ngắn, ổn định giúp so sánh các lần đo.
- `Trace.endSection` phải nằm trong `finally` để đóng cả khi exception.
- Đừng tạo hàng chục nghìn sections ở một vòng lặp nóng nếu overhead làm lệch kết quả.

## 17. `androidx.tracing.trace { }` giúp đóng section đúng

AndroidX Tracing cung cấp wrapper scope cho code đồng bộ (cần khai `androidx.tracing:tracing` theo version compatible).

```kotlin
import androidx.tracing.trace

fun prepareNoteList(
    items: List<NoteSummary>
): List<NoteSummary> =
    trace("Notes.prepareList") {
        items.sortedWith(
            compareBy<NoteSummary>(
                { it.accountId },
                { it.noteId }
            )
        )
    }
```

Ưu điểm: scope tự đóng khi block kết thúc/throw. **Không dùng một synchronous trace wrapper để đo toàn bộ suspend function xuyên qua `delay` hoặc `withContext`**, vì coroutine có thể suspend/resume ở thread khác và vi phạm yêu cầu begin/end cùng thread.


## 18. Trace bất đồng bộ qua nhiều thread

### 18.1. Vì sao synchronous trace section không đi xuyên `suspend`?

```kotlin
// PHẢN VÍ DỤ khi function có thể suspend
// và resume trên thread khác:
suspend fun loadWrong(): List<NoteSummary> {
    Trace.beginSection("Notes.loadWrong")
    try {
        return withContext(Dispatchers.IO) {
            blockingFileAndDbRead()
        }
    } finally {
        // Có thể khác thread với beginSection!
        Trace.endSection()
    }
}
```

Synchronous slices được gắn với **thread nơi bắt đầu và kết thúc**. Một coroutine có thể suspend, nhường thread, sau đó resume trên thread khác. Nếu dùng `beginSection/endSection` bao trùm suspension, trace có thể ghép section sai hoặc khó diễn giải.

### 18.2. Hai cách an toàn

**Cách A — chỉ trace một đoạn đồng bộ thật sự:**

```kotlin
suspend fun loadNoteMetadata(
    file: File,
    io: CoroutineDispatcher
): String =
    withContext(io) {
        trace("Notes.readMetadataBlocking") {
            file.readText()
        }
    }
```

`trace { }` chỉ bao quanh `file.readText()` — không có điểm suspend trong block. Trong Perfetto, section xuất hiện trên IO worker thread, giúp kiểm tra **main không bị chặn bởi việc đọc**. Code cần imports `File`, `CoroutineDispatcher`, `withContext` và `androidx.tracing.trace` như các phần trước.

**Cách B — async trace theo operation trên API 29+:**

```kotlin
import android.os.Build
import android.os.Trace
import java.util.concurrent.atomic.AtomicInteger

class TraceOperationIds {
    private val ids = AtomicInteger(0)

    fun next(): Int = ids.incrementAndGet()
}

suspend fun loadNotesWithAsyncTrace(
    repository: NotesHomeRepository,
    accountId: String,
    ids: TraceOperationIds
): List<NoteSummary> {
    val enabled = Build.VERSION.SDK_INT >= 29 &&
        Trace.isEnabled()

    val cookie = ids.next()
    val name = "Notes.loadAccountSummaries"

    if (enabled) {
        Trace.beginAsyncSection(name, cookie)
    }

    return try {
        repository.load(accountId)
    } finally {
        if (enabled) {
            Trace.endAsyncSection(name, cookie)
        }
    }
}
```

Async trace có thể kết nối một operation bắt đầu và kết thúc trên những thread khác nhau, dùng **cùng tên và cookie**. `Trace.isEnabled()` giúp tránh overhead cho các trường hợp không capture, nhưng không phải yêu cầu để correctness; `beginAsyncSection/endAsyncSection` có từ API 29, nên cần version gate nếu `minSdk<29`.

**Lưu ý:** `cookie` phải là ID duy nhất cho các async operations cùng tên **đang diễn ra đồng thời**; ví dụ `AtomicInteger` đủ cho bài học ngắn nhưng production cần chiến lược tránh va chạm và giới hạn lifetime. **Không đưa accountId, noteId hay token vào tên trace**.

### 18.3. Đừng dùng async trace để che main-thread blocking

Một async slice kéo dài 400 ms chỉ chứng minh operation tồn tại 400 ms; nó **có thể bao gồm chờ server/network** không chặn UI. Phải mở rộng thread lanes để xem:

- Main có đang Running lâu không?
- IO worker có đang Sleeping/Blocked?
- Main có frame bị lỡ đúng time window?
- Async operation có đánh dấu giai đoạn read/parse/sort khác nhau không?

## 19. Android Studio: capture System Trace cho một hành động

Quy trình chung (giao diện Android Studio có thể thay đổi theo phiên bản):

1. Chạy **debug variant** của ứng dụng trên emulator/thiết bị test đủ mạnh để tái hiện lỗi, có `StrictMode.penaltyLog`.
2. Chuẩn bị dữ liệu cố định: account A, N01, danh sách 10.000 ghi chú và cache trạng thái đã xác định.
3. Mở **Profiler / CPU profiler**, chọn ứng dụng và thiết bị, chọn chế độ **System Trace** hoặc **Capture System Trace**.
4. **Bắt đầu ghi trace trước** khi user bấm mở màn có lỗi.
5. Thực hiện **một thao tác**: nhấn “Mở sổ tay”; tái hiện lag.
6. Ngừng capture **sau** khi màn ổn định, ghi chú khoảng thời gian/nhãn custom section.
7. Mở bản trace ngay trong Android Studio hoặc xuất để xem trong **Perfetto UI**.
8. Tìm process đúng package/PID và thread `main`.
9. Phóng to khoảng custom section `Notes.loadAccountSummaries`, `Notes.readMetadataBlocking`, `Notes.sortForDisplay` và khung hình trễ.
10. Ghi lại bằng chứng và phân loại nguyên nhân trước khi sửa.

**Không chụp trace hàng giờ** để tìm một lần mở màn 200 ms nếu có thể tái hiện có kiểm soát; trace quá dài dễ tràn buffer hoặc khó tìm window. Nếu dữ liệu cần riêng tư, dùng fixture giả trên máy test và lưu trace trong vị trí được phép.

### 19.1. Trace cần đủ category

Tùy công cụ và phiên bản Android, phải bật các track/category phù hợp: scheduling (`sched`), ứng dụng (`app`/atrace), graphics/frame (`gfx`, `view`, `wm`), Binder (nếu nghi IPC) và CPU frequency nếu thiết bị hỗ trợ. **Không** kết luận “không có custom slice” là code không chạy nếu capture config thiếu app tracing hoặc trace bị tràn.

### 19.2. Mỗi trace chỉ đại diện một kịch bản

| Thuộc tính cần ghi | Ví dụ |
| --- | --- |
| Device | Emulator API 35 hoặc điện thoại test Android thật |
| Refresh rate | 60 Hz / 120 Hz |
| Build | Debug StrictMode + tracing, hoặc release-like benchmark |
| Data | A: 10.000 note, 3 ảnh, N01 |
| Cache | Cold first open / warm reopen |
| Network | Offline fake / MockWebServer ổn định |
| User action | Nhấn “Mở sổ tay” một lần |
| Window | Từ trước onClick tới màn Ready |
| Violation | Có/không + loại + app stack |
| Trace | Main slice, frame overrun, thread state |
| Outcome | Hypothesis và cách thử nghiệm xác nhận |

Không so cold start với warm start rồi tuyên bố “giảm 70% thời gian CPU” do chỉ một thay đổi dispatcher.

## 20. Perfetto: đọc timeline theo thứ tự có căn cứ

Một quy trình phân tích cho người mới:

1. Mở trace tại **<https://ui.perfetto.dev>** hoặc trong Android Studio.
2. Chọn **process app** đúng PID và **main thread**.
3. Xác định **frame timeline** hoặc hàng `Choreographer/doFrame`, Input, Compose phase gần lúc user bấm.
4. Tìm custom section do app tạo.
5. Xem thread state track dưới main: **Running, Runnable, Sleeping, Uninterruptible Sleep/Blocked** tùy thiết bị và cách hiển thị.
6. Phóng to slice kéo dài hơn frame deadline.
7. Mở rộng call chain/track khác: RenderThread, worker, Binder thread, system server, CPU scheduler.
8. Kiểm tra liệu phần trễ là **CPU chạy**, **đang chờ I/O/lock/IPC**, **bị OS scheduler giữ lại**, hay **RenderThread/GPU**.
9. Gắn giả thuyết với code path và viết thử nghiệm có thể tái hiện.
10. Sau khi sửa, capture lại cùng kịch bản.

### 20.1. Bốn nhóm trạng thái phải phân biệt

| Main thread state trên trace | Có thể có nghĩa | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Running** | Đang được CPU chạy | Có slice CPU sort/JSON/Compose dài? |
| **Runnable** | Sẵn sàng nhưng đang chờ được CPU schedule | CPU contention, device thermal, các thread khác đang chiếm CPU? |
| **Sleeping / waiting** | Thread đang chờ I/O/event/IPC/condition | Có blocking syscall/Binder/lock hay đang idle hợp lệ? |
| **Blocked** | Có thể chờ lock/resource | Thread nào giữ lock, có deadlock/long critical section? |

Tên state/cách tô màu là **của công cụ/OS**, không ổn định tuyệt đối. `Sleeping` tự nó có thể là bình thường khi main Looper đang rảnh; chỉ khi có **input/frame cần được xử lý mà main đang chờ** và có causal chain mới kết luận nghẽn.

### 20.2. Không chỉ xem một luồng

Ví dụ main dừng ở một call `BinderProxy.transact`. Không có disk violation trên main, nhưng thread phía system server hoặc provider có thể xử lý chậm. Cần mở track Binder/đích IPC nếu trace có dữ liệu.

Tương tự, nếu main chờ `CountDownLatch.await()` và worker đang giữ database mutex 300 ms, việc tối ưu Compose cũng không sửa được nguyên nhân. Phải tìm **thread giữ tài nguyên**.

## 21. Ví dụ trace giả lập: một thao tác bị chặn vì hai nguyên nhân

Dữ liệu dưới đây **được tạo để học**, không phải số đo thực tế của máy:

| Mốc thời gian từ onClick | Sự kiện | Thread | Duration |
| --- | --- | --- | ---: |
| t=0–8 ms | `Notes.openHome` + Compose event | main | 8 ms |
| t=8–43 ms | `Notes.readMetadataBlocking` | main | 35 ms |
| t=43–130 ms | `Notes.sortForDisplay` | main | 87 ms |
| t=130–148 ms | Compose measure/layout/draw | main/RenderThread | 18 ms |
| t≈148 ms | Màn bắt đầu phản hồi | UI | — |

StrictMode báo **DiskReadViolation** trong đoạn t=8–43 ms. Trace cho thấy:

- Read disk đúng là một nguyên nhân: nó chiếm 35 ms trên main.
- CPU sort **87 ms** mới là phần lớn khoảng blocking, nhưng **không cần có StrictMode violation**.
- Tổng hơn 100 ms của hai slice rất có thể làm lỡ nhiều deadline trên thiết bị 60/120 Hz; **số frame lỡ phải đo từ FrameTimeline**, không tính máy móc `148/16.67` do pipeline/điều kiện khác.
- Nếu chỉ thay `File.readText()` bằng một đọc async mà để sort 87 ms ở Compose, UI **vẫn jank**.

### 21.1. Kết luận dựa bằng chứng

```text
Triệu chứng: mở NotesHome đứng hình.
StrictMode: DiskReadViolation từ BlockingSettingsStore.
Trace: main có slice read 35 ms + sort 87 ms.
Giả thuyết: hai đoạn cùng nằm trong critical path.
Thay đổi:
  - Đọc metadata trên IO worker / DataStore Flow.
  - Sort trong data layer Default/Room query.
  - UI chỉ render state Ready.
Kiểm chứng:
  - Violation ở đường UI biến mất.
  - Main slices giảm, frame overrun cải thiện
    trên cùng kịch bản và cấu hình đo.
```

Điều này mạnh hơn một kết luận mơ hồ như “Room chậm”.

## 22. Case phân biệt: I/O chạy background nhưng UI vẫn chậm

Giả sử trace:

```text
main: [onClick 3 ms] [Idle] ... [Compose Ready 6 ms]
IO worker: [Files.read 420 ms]
HTTP worker: [Socket recv 280 ms]
UI: hiển thị Loading trong 430 ms, vẫn nhận touch.
StrictMode main: không có disk/network violation.
```

Đây chủ yếu là **loading latency**, **không phải main-thread blocking**. Muốn cải thiện trải nghiệm, cần UI Loading/placeholder/cache, preload hoặc tối ưu I/O; không phải di chuyển một việc vốn đã chạy trên IO thêm một lần nữa.

### 22.1. Trạng thái trải nghiệm nên tách riêng

| Vấn đề | Mô tả UI | Cách kiểm |
| --- | --- | --- |
| Main bị chặn | User chạm mà không có response | Frame timeline/input latency |
| I/O background chậm | UI vẫn responsive nhưng chờ dữ liệu | Async operation duration, Loading state |
| API cloud chưa ACK | Note local vẫn có, sync pending | Room outbox/WorkInfo/network logs |
| Compose recompose nhiều | Có thể jank hoặc không | Composition/recomposition tracing + frame metrics |
| Worker bị quota | Sync chậm nhưng edit UI có thể mượt | WorkManager/system job logs |

Không giải quyết một vấn đề **kết nối server** bằng cách tắt StrictMode hoặc ưu tiên mọi coroutine lên Main.

## 23. Case phân biệt: CPU loop, không có StrictMode log

```kotlin
fun expensiveScore(
    values: List<Int>
): Long {
    var total = 0L
    repeat(200) {
        for (value in values) {
            total += value.toLong()
        }
    }
    return total
}
```

Nếu gọi `expensiveScore(largeList)` trong onClick/Compose, không có disk/network. StrictMode có thể **im lặng**. Trace section:

```kotlin
fun scoreWithTrace(values: List<Int>): Long =
    trace("Notes.computeScore") {
        expensiveScore(values)
    }
```

Nếu trace cho thấy `Notes.computeScore` Running trên main 180 ms trong kịch bản giả lập, giải pháp là:

- Không chạy trên đường vẽ UI.
- Tối ưu thuật toán/tiền tính/caching có invalidation đúng.
- Nếu không cần main, đưa `withContext(Dispatchers.Default)` vào domain/data layer.
- Kiểm tra độ chính xác output và frame timeline sau thay đổi.

**Đừng** cho UI được tạo từ worker thread; Kotlin coroutines trả kết quả lại Main để ViewModel publish state.

## 24. Case phân biệt: Binder IPC hoặc ContentResolver chậm

Android có nhiều API gián tiếp gọi **Binder** sang process khác: content providers, PackageManager, một số system services. Main thread có thể chờ rất lâu, nhưng StrictMode không nhất thiết phát hiện một violation phù hợp.

```kotlin
// PHẢN VÍ DỤ trong onClick:
fun importAttachmentBlocking(
    resolver: ContentResolver,
    uri: Uri
): ByteArray {
    return resolver.openInputStream(uri)
        ?.use { it.readBytes() }
        ?: error("Không mở được URI")
}
```

`ContentResolver.openInputStream` có thể có Binder/provider/file I/O, còn `readBytes` có memory overhead. Không đọc ảnh lớn vào RAM vô điều kiện khi có thể stream sang private file.

Sửa theo hướng:

```kotlin
import android.content.ContentResolver
import android.net.Uri
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File

suspend fun importIntoPrivateFile(
    resolver: ContentResolver,
    uri: Uri,
    destination: File,
    io: CoroutineDispatcher = Dispatchers.IO
): Boolean = withContext(io) {
    val input = resolver.openInputStream(uri)
        ?: return@withContext false

    input.use { source ->
        destination.outputStream().use { target ->
            source.copyTo(target)
        }
    }
    true
}
```

**Production lưu ý:** Kiểm tra URI grant ở lúc đọc; xử lý `SecurityException`, IOException, cancel, file temp/orphan, giới hạn kích thước, owner account và commit Room metadata sau copy; ví dụ chỉ minh họa ranh giới dispatch. `copyTo` vẫn có thể chặn **worker IO thread**, nhưng main có thể tiếp tục phản hồi.

### 24.1. Một truy vấn Room cũng có thể có Binder gián tiếp

Tùy provider/driver/adapters, một số API không trực tiếp gọi disk file ở thread caller nhưng vẫn đồng bộ chờ process khác. Lúc này trace cho thấy main waiting/Binder slice; hãy tối ưu **call site** chứ không chỉ săn DiskReadViolation.

## 25. Case phân biệt: lock contention giữa main và worker

```kotlin
private val gate = Any()

fun updateOnMain() {
    synchronized(gate) {
        // Main chờ nếu worker đang giữ gate.
        updateUiModel()
    }
}

fun persistOnWorker() {
    synchronized(gate) {
        // PHẢN VÍ DỤ: giữ monitor trong suốt I/O.
        blockingFileWrite()
    }
}
```

Không nên giữ monitor/Mutex của UI shared state trong suốt disk/network I/O. Trace có thể cho thấy main **Blocked/Waiting** và worker Running/Sleeping trong critical section.

### 25.1. Các bước điều tra

1. Trên main, tìm khoảng wait/monitor contention trùng input freeze.
2. Tìm thread đang giữ lock qua stack trace hoặc sections có tên rõ.
3. Xác định bên giữ lock làm I/O/call chậm gì.
4. Thu nhỏ critical section; chuyển I/O ra ngoài lock hoặc dùng queue/actor phù hợp.
5. Không “sửa” bằng `Thread.sleep()`, `runBlocking` hoặc thay synchronized bằng spinlock.
6. Đo lại trên hai luồng.

**Không** cho rằng cứ thêm `Dispatchers.IO` là hết vấn đề: main vẫn có thể chờ cùng lock dù I/O chuyển sang worker.

## 26. StrictMode và thread policy xuyên Coroutine dispatcher

`StrictMode.ThreadPolicy` là theo thread, còn coroutine có thể được dispatch giữa các threads. Khi `withContext(Dispatchers.IO)`, code chạy trên một thread khác với policy riêng; StrictMode đặt ở main không nhất thiết log file read ấy.

### 26.1. Điều nào cần kiểm?

| Đường chạy | Kỳ vọng |
| --- | --- |
| Main UI → blocking file read | `detectDiskReads` trên main có thể log |
| Main UI → `withContext(IO)` → file read | File read off main; main chờ **bất đồng bộ** |
| Main UI → `withContext(Default)` → CPU sort | CPU sort off main; không chắc hết CPU contention |
| Main UI → `runBlocking(IO)` | **Main bị chặn** chờ kết quả; dispatcher bên trong không cứu UI |
| Main UI → suspend Retrofit API | Có thể main-safe theo Retrofit; đo actual behavior |
| IO worker → blocking database I/O | Không là main disk violation, nhưng vẫn có thể gây throughput contention |

### 26.2. Phản ví dụ `runBlocking`

```kotlin
// PHẢN VÍ DỤ: gọi từ click/Activity onCreate.
val result = kotlinx.coroutines.runBlocking {
    withContext(Dispatchers.IO) {
        readMetadataFromDisk()
    }
}
```

Kết quả `readMetadataFromDisk` có thể chạy IO thread nhưng **Main bị block bởi `runBlocking`** cho đến khi xong. StrictMode detector main không nhất thiết báo DiskReadViolation (I/O ở thread khác), nhưng trace main sẽ cho thấy wait.

### 26.3. Test “đã chuyển I/O” không nên chỉ assert không có log

Nếu bật StrictMode trên main, chuyển `File.readText` ra IO có thể làm log biến mất. **Còn cần** trace/FrameTimingMetric xác nhận input response và frame overrun cải thiện. Một implementation thay file read bằng `Thread.sleep(400)` trên main cũng có thể không có DiskReadViolation.

## 27. Compose: composition tracing theo tên composable

Compose runtime đã tạo các event hệ thống ở một số phases (recomposition, measure/layout, draw, lazy prefetch). Để thấy **mỗi composable** trong system trace, Android Developers hướng dẫn thêm runtime tracing library:

```kotlin
// build.gradle.kts (:app)
// Khi project đã dùng Compose BOM tương thích:
dependencies {
    implementation(
        "androidx.compose.runtime:runtime-tracing"
    )
}
```

Các tên event/đường enable phụ thuộc **phiên bản Compose runtime, tooling và capture mode**. Với bản Android/Compose không hỗ trợ, trace vẫn có thể cho thấy phase tổng quát nhưng không có per-composable slices.

### 27.1. Đọc đúng kết quả

Một composable gọi lại 200 lần **không tự chứng minh** jank. Điều quan trọng là **thời gian và việc nó nằm trong critical path**. Một composable chỉ recomposed một lần nhưng block 100 ms có thể nguy hiểm hơn 200 recompositions rất ngắn.

### 27.2. Recomposition tracing mới: đo lường khác debug

Tài liệu Compose runtime-tracing (2026) phân biệt:

- **Composition tracing:** hiển thị slices cho composable, hỗ trợ tìm đoạn chậm.
- **Recomposition tracing:** thêm state reads/writes và causality arrows để xem **state nào kích hoạt recomposition**; có overhead lớn hơn, phù hợp **debug** chứ không dùng trực tiếp làm performance benchmark.

Theo tài liệu hiện hành, recomposition tracing cần Compose Runtime Tracing 1.13.0+ (Compose BOM 2026.11.00+) và thiết bị API 29+. Cần kiểm tra dependency/tooling thực tế trước khi áp dụng. Đừng bật chế độ nhiều overhead rồi dùng kết quả làm so sánh hiệu năng release-like.

## 28. Dùng FrameTimingMetric để chứng minh cải thiện UI

System trace giúp giải thích nguyên nhân. Khi đo định lượng trên một hành trình UI, Jetpack **Macrobenchmark** có `FrameTimingMetric()`.

Các metric thường gặp:

- `frameDurationCpuMs`: thời gian CPU góp vào một frame của app theo công cụ.
- `frameOverrunMs`: thời gian vượt deadline; **dương** có thể biểu hiện frame trễ/jank. Chỉ có từ Android 12 (API 31) theo tài liệu hiện hành.
- P50/P90/P95/P99: các percentile giúp thấy tail latency chứ không chỉ average.

### 28.1. Khung Macrobenchmark

```kotlin
import androidx.benchmark.macro.FrameTimingMetric
import androidx.benchmark.macro.MacrobenchmarkScope
import androidx.benchmark.macro.StartupMode
import androidx.benchmark.macro.junit4.MacrobenchmarkRule
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class OpenNotesHomeBenchmark {

    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun openNotesHome() = benchmarkRule.measureRepeated(
        packageName = "com.example.notes",
        metrics = listOf(FrameTimingMetric()),
        iterations = 5,
        startupMode = StartupMode.WARM,
        setupBlock = {
            pressHome()
            startActivityAndWait()
        },
        measureBlock = {
            val open = device.findObject(
                By.res("com.example.notes:id/open_notes")
            )
            checkNotNull(open) {
                "Không thấy nút mở sổ tay test"
            }
            open.click()
            device.waitForIdle()
        }
    )
}
```

**Cần tùy chỉnh** `packageName`, selector `By.res`/semantics accessibility, startup mode và test setup. Trong Compose, `By.res` chỉ tìm được một resource-id thực có thể truy cập qua UiAutomator; nếu nút chỉ có text/semantics, dùng selector tương ứng trong bản test thật. Ví dụ là **khung bài tập**, không phải benchmark đã chạy trên máy.

### 28.2. Build benchmark phải phù hợp

Macrobenchmark được thiết kế cho ứng dụng **release-like/profileable**, chạy ngoài target app process. Không dùng chỉ một debug run có StrictMode/Composition tracing nhiều overhead để đánh giá hiệu năng production. Giữ StrictMode debug để **tìm lỗi**; đo Macrobenchmark trên build/release-like có dữ liệu fixture nhất quán để **đánh giá**.

### 28.3. Chưa có trace không thể kết luận code đã sửa đúng

Nếu P95 `frameOverrunMs` giảm sau refactor, kết luận hữu ích hơn khi:

1. Người dùng chạy **cùng hành động**, cùng data/caching/network.
2. Trace mới cho thấy slice blocking của app đã được chuyển hoặc rút ngắn.
3. StrictMode violation cụ thể biến mất hoặc được triage có căn cứ.
4. Không có regression về correctness/Room outbox/account scope.
5. Metric ổn qua nhiều iteration/thiết bị đại diện, không chỉ một con số tốt.


## 29. Phân biệt ba loại “đo”: debug, diagnosis và benchmark

Một lỗi phổ biến là dùng cùng một capture và một ngưỡng cứng để kết luận tất cả.

| Mục đích | Cấu hình nên dùng | Kết quả |
| --- | --- | --- |
| **Phát hiện sớm** | Debug + StrictMode penaltyLog | Stack/call site đáng nghi |
| **Điều tra nguyên nhân** | Debug/profileable + system trace có category phù hợp | Causal timeline trên main và các thread |
| **Đo cải thiện** | Release-like/Macrobenchmark + cùng hành trình dữ liệu | Phân bố frame timing, startup/scroll |
| **Giám sát production** | Android vitals, metric jank/ANR tổng hợp với quyền riêng tư phù hợp | Xu hướng thiết bị thật theo phiên bản |
| **Regression chức năng** | Unit/Room/Compose UI tests | State, account scope, correctness sau refactor |

**Không** bật StrictMode penaltyDeath trong benchmark release-like rồi so sánh với build trước không có strict penalties. Điều đó đo cả overhead detector/logging và có thể khiến app crash.

### 29.1. Không chỉ dùng average

Ví dụ **số liệu giả lập cho bài học**:

| Metric | Trước sửa | Sau sửa |
| --- | ---: | ---: |
| P50 frameDurationCpuMs | 9 ms | 7 ms |
| P95 frameDurationCpuMs | 41 ms | 14 ms |
| P99 frameDurationCpuMs | 110 ms | 20 ms |
| P95 frameOverrunMs | +26 ms | −2 ms |
| DiskReadViolation tại onClick | 3 lần | 0 lần |

Nếu có các kết quả như trên sau **cùng setup**, ta có tín hiệu cải thiện. Nhưng P95/P99 vẫn phụ thuộc số frame, startup/cache, nhiệt độ, background tasks và thiết bị. Số trong bảng không phải kết quả đã chạy từ ứng dụng thật.

## 30. Xem custom traces bằng Perfetto SQL (tùy chọn)

Khi trace có nhiều `Notes.*` slices, Perfetto SQL giúp liệt kê sections theo duration. Cấu trúc chuẩn thường có bảng `slice`, `thread_track`, `thread`, `process`:

```sql
-- Ví dụ truy vấn trong Perfetto SQL UI.
-- Duration lưu theo nanoseconds;
-- chuyển sang milliseconds để dễ đọc.
SELECT
    p.name AS process_name,
    t.name AS thread_name,
    s.name AS section_name,
    ROUND(s.dur / 1000000.0, 3)
        AS duration_ms
FROM slice AS s
JOIN thread_track AS tt
  ON s.track_id = tt.id
JOIN thread AS t
  ON tt.utid = t.utid
LEFT JOIN process AS p
  ON t.upid = p.upid
WHERE s.name GLOB 'Notes.*'
  AND s.dur >= 0
ORDER BY s.dur DESC
LIMIT 30;
```

**Ý nghĩa:**

- `duration_ms` là thời lượng **wall time** của slice, không nhất thiết là toàn bộ CPU time của một thread.
- Nếu slice đồng bộ trên Main kéo dài 80 ms, xem **thread state/sched** trong khoảng ấy để biết Running bao nhiêu và Waiting bao nhiêu.
- Async slices có thể ở track khác, không xuất hiện trong join `thread_track`; truy vấn trên **không** thống kê toàn bộ async operations.
- Tên process/track và schema có thể thay đổi theo phiên bản trace processor; kiểm tra dữ liệu thực trước khi chạy SQL.
- Không lọc `s.name` theo giá trị chứa nội dung note/user, vì tên sections nên cố định.

### 30.1. Kiểm tra ý nghĩa của “duration”

Nếu `Notes.loadAccountSummaries` async span dài 400 ms:

```text
t=0   start async operation
t=5   Main dispatch sang IO
t=10  IO bắt đầu đọc file
t=120 IO kết thúc đọc
t=400 HTTP hoàn tất / StateFlow nhận kết quả
```

Không được nói “main bị block 400 ms”. Cần phân biệt **operation latency**, **IO duration**, **main CPU slices** và **frame deadline missed**.

## 31. ADB: thu Logcat, kiểm tra PID và số liệu frame cơ bản

Các lệnh là **hướng dẫn để người học thử trên emulator/thiết bị test**; không phải các lệnh đã chạy trên repository khi soạn bài. Thay `com.example.notes` bằng applicationId thật.

### 31.1. Xác minh thiết bị/ứng dụng

```bash
adb devices
adb shell getprop ro.build.version.sdk
adb shell pidof com.example.notes
```

Nếu có nhiều process (`:sync`, `:remote`), cần kiểm tra đúng PID/TID của màn UI.

### 31.2. Logcat có timestamp và thread ID

```bash
adb logcat -v threadtime
```

Trong Android Studio Logcat có thể lọc package và từ khóa `StrictMode`, `DiskReadViolation`, `DiskWriteViolation`, `NetworkViolation` hoặc tên của chính stack method. Trên terminal Linux/macOS có thể pipe qua `grep StrictMode`; trên PowerShell dùng `Select-String StrictMode`. Logcat có thể chứa dữ liệu nhạy cảm, chỉ thu từ **debug fixture** đã được phép.

### 31.3. Đo frame stats sơ bộ

```bash
adb shell dumpsys gfxinfo com.example.notes framestats
```

`dumpsys gfxinfo` có thể cung cấp thống kê frame của app, tùy phiên bản Android/render pipeline. Đây là công cụ chẩn đoán nhanh, **không thay FrameTimeline/Perfetto** để tìm nguyên nhân cụ thể. Không so số từ hai lần chạy khác device/cache rồi kết luận regression.

### 31.4. Không trộn lệnh debug với production telemetry

Không sử dụng `adb shell setprop` hoặc chính sách tắt bảo mật như cách “tối ưu” người dùng. Khi chia sẻ file trace, logcat hay screenshots, phải rà metadata gồm package, process, thời điểm, URI, tag và thông tin nhạy cảm. Tốt nhất dùng account/note giả.

## 32. Instrumentation test: xác minh adapter không đọc file trên Main

StrictMode logs giúp **phát hiện**, còn test chức năng có thể xác minh đường gọi đã chuyển khỏi Main. Với một adapter thực sự cần đọc file, dùng một **thread guard** test double để fail nếu I/O chạy trên UI thread.

### 32.1. Thêm interface tại điểm I/O

```kotlin
interface TextFileReader {
    fun readTextBlocking(): String
}

class GuardedFakeFileReader(
    private val value: String
) : TextFileReader {

    var calledOnMain = false
        private set

    override fun readTextBlocking(): String {
        calledOnMain =
            android.os.Looper.myLooper() ==
                android.os.Looper.getMainLooper()

        check(!calledOnMain) {
            "Blocking read đã chạy trên Main"
        }
        return value
    }
}
```

### 32.2. Repository test với dispatcher có thể tiêm

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class GuardedReadRepository(
    private val reader: TextFileReader,
    private val io: CoroutineDispatcher =
        Dispatchers.IO
) {
    suspend fun load(): String =
        withContext(io) {
            reader.readTextBlocking()
        }
}
```

Một instrumentation test trên Android:

```kotlin
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class MainSafeFileReaderTest {

    @Test
    fun blockingReaderNeverRunsOnUiThread() =
        runBlocking {
            val fake = GuardedFakeFileReader("asc")
            val repository = GuardedReadRepository(
                fake, Dispatchers.IO
            )

            // runBlocking ở instrumentation test thread,
            // KHÔNG gọi runBlocking trong app UI callback.
            val result =
                withContext(Dispatchers.Main) {
                    repository.load()
                }

            assertEquals("asc", result)
            assertFalse(fake.calledOnMain)
        }
}
```

**Giới hạn:** Test này xác minh **ràng buộc thread** qua fake, không đo latency thực của disk hoặc frame. `runBlocking` ở đây chạy trên **test runner thread**, không phải main UI; đừng copy nó vào Activity/Compose. Nếu muốn kiểm tra `FileSettingsSource` thật, dùng file test app-private với nội dung cố định và Android instrumentation, không dùng file của người dùng.

### 32.3. Một test có thể fail vì thiếu Looper

Trong local JVM test, `Looper.getMainLooper()` hoặc Android APIs có thể chưa được mô phỏng đúng. Dùng **instrumented Android test** hoặc một `ThreadChecker` được tiêm để unit test logic. Không tự bỏ thread guard vì local JVM không có Android main Looper.

## 33. Kiểm chứng StrictMode qua test chủ động, không dựa vào timer

Với API 28+, `ThreadPolicy.Builder.penaltyListener(executor, listener)` có thể báo violation về một `Executor`.

Một test điều tra có thể cài policy trên main trong **test Activity/process**, cố ý gọi `StrictMode.noteSlowCall("test.marker")` và assert listener nhận `Violation` thuộc nhóm custom slow call. **Không** viết test kiểu này trên app production để gây crash.

### 33.1. Cấu trúc thử nghiệm

```text
Test setup:
  - Device API >= 28.
  - Activity test được mở.
  - Ghi nhớ ThreadPolicy cũ trên main.
  - Cài detectCustomSlowCalls + penaltyListener.
  - Trigger noteSlowCall("test.marker") trên main.

Test assert:
  - Listener đã được gọi trong timeout kiểm soát.
  - Có thể nhận loại violation có tên phù hợp.
  - Không phát tán stacktrace/token ra telemetry.

Test teardown:
  - Khôi phục ThreadPolicy cũ trên cùng main thread.
  - Shutdown executor test nếu cần.
```

**Không lấy số lượng callback chính xác bằng số thao tác disk** làm hợp đồng cứng: StrictMode có thể áp dụng rate limiting, gộp hoặc thay hành vi giữa API versions; GC-based VmPolicy violations càng không deterministic. Test chủ động này chỉ kiểm tra **instrumentation được cài**, không thay bài trace về frame performance.

### 33.2. Vì sao `noteSlowCall` hữu ích cho test harness?

Nó có thể tạo tín hiệu rõ cho đúng test trong khi không cần đọc một file thật có nguy cơ vô tình đụng dữ liệu hoặc thay DB. Nhưng do marker chỉ báo nơi gọi, nó không xác minh thuật toán đã mất bao nhiêu thời gian.

## 34. Đo frame jank: chọn tolerance và kịch bản đúng

Một test Compose UI tự động:

1. Mở màn chứa danh sách fixture A:N01 và nhiều item.
2. Bấm nút mở/mở lại, kéo cuộn 3 lần.
3. Chờ UI xuất hiện text `Ready`, xác minh đúng note được hiển thị.
4. Dùng Macrobenchmark `FrameTimingMetric` để đo nhiều iterations.
5. Lưu .perfetto-trace nếu có spike.
6. Kết luận nguyên nhân theo trace, không theo số frame summary đơn lẻ.

**Không** đặt một ngưỡng “P99 < 8 ms trên mọi điện thoại” khi thiết bị có tần số khác, nhiệt độ khác và phần cứng khác. Nếu CI có một lớp thiết bị cố định, baseline threshold có thể được đặt sau thống kê lặp nhiều lần; phải báo rõ thiết bị/build/điều kiện.

### 34.1. Tách cold/warm startup

| Lượt đo | Cache/khởi tạo | Có thể phát hiện |
| --- | --- | --- |
| Cold start | Process chưa chạy, class/DB init | Startup disk, DI, SDK initialization |
| Warm start | Process còn, Activity có thể được tạo lại | UI/DB query, state restore |
| Hot revisit | Screen quay lại trong process | Recomposition, list rebuilding, cache invalidation |
| Scroll | Data đã load, gesture liên tục | CPU sort trong recomposition, images, layout |

Nếu StrictMode có warning trong cold startup của một SDK nhưng jank user thường gặp lúc hot revisit vì sort CPU, hai lỗi có thể cần xử lý riêng.

## 35. WorkManager và main thread: hiểu đúng chiều tác động

WorkManager đảm nhiệm **persistent background work**, nhưng UI vẫn có thể bị chặn nếu app:

- Đồng bộ chờ `ListenableFuture.get()` từ onClick/main.
- Gọi `runBlocking` để đọc WorkInfo hoặc truy vấn outbox.
- Quan sát một `Flow` rồi map 10.000 mutations trên Main trong `collect`.
- Khởi tạo hoặc mở database nặng synchronous trong composition.
- Khóa `synchronized` trên main trong lúc Worker giữ lock để ghi file.
- Đẩy JSON encoding/network blocking vào callback của ViewModel thay vì repository.

### 35.1. Không lấy WorkInfo bằng blocking Future trên Main

```kotlin
// PHẢN VÍ DỤ trong onClick/Compose:
val infos = WorkManager.getInstance(context)
    .getWorkInfosByTag("sync")
    .get() // Blocking chờ Future trên UI thread.
```

Đúng hướng là dùng **`LiveData`/`Flow` APIs** hoặc suspend bridge theo phiên bản WorkManager, được observe theo lifecycle, xử lý data transforms trên dispatcher phù hợp.

### 35.2. Worker cloud sync và UI là hai measurement lanes

```text
Thread main:     onClick -> Compose render -> UI Ready
Worker/Default:  claim mutation -> Retrofit -> commit ACK
Room Flow:       emits changes -> ViewModel state -> UI update
```

Một Worker tốn 2 giây do network vẫn có thể hoàn toàn hợp lệ nếu UI responsive. Nếu Room Flow mapping 10.000 rows trên Main mỗi lần Worker ACK, đó là **một nghẽn UI khác** cần trace riêng.

## 36. Phân tích callback nhiều account và hậu quả của refactor

Khi chuyển phép sort/query khỏi Main, công việc có thể hoàn tất **không theo thứ tự user chuyển tài khoản**:

```text
t0  A foreground, bắt đầu load A:N01.
t1  User chuyển sang B; bắt đầu load B:N01.
t2  B hoàn tất trước A; UI hiển thị B.
t3  A hoàn tất muộn; nếu không guard, UI hiện A.
```

Refactor performance **không được đánh đổi tính đúng của state**.

### 36.1. Giải pháp theo key/generation

Với nguồn account là `Flow<ActiveAccount>`, dùng `flatMapLatest` để cancel collection cũ khi đổi account. Hoặc trong ViewModel giữ `requestGeneration` và chỉ publish khi `generation` khớp. Nếu source/adapter có non-cancellable I/O, cần kết hợp guard trước khi publish; cancellation không luôn dừng synchronous side effect đã bắt đầu.

### 36.2. Room query đúng owner

```kotlin
@Dao
interface NoteSummaryDao {
    @Query(
        "SELECT accountId, noteId, title, updatedAtMillis " +
        "FROM notes " +
        "WHERE accountId=:accountId " +
        "ORDER BY updatedAtMillis DESC"
    )
    fun observeByAccount(
        accountId: String
    ): Flow<List<NoteSummary>>
}
```

Đây là **ví dụ schema giả định có bảng `notes`**, phải điều chỉnh theo Room entity thật của dự án. Dùng `ORDER BY` tại SQL để tránh sort 10.000 note trong mỗi Compose recomposition khi SQLite có thể xử lý phù hợp, nhưng vẫn cần index/query plan và Paging khi danh sách lớn. Lệnh SQL đúng owner không thay kiểm thử race A → B ở ViewModel.

## 37. Cách ghi một bug report có bằng chứng đủ để sửa

Một báo cáo tốt không chỉ có câu “app lag, có StrictMode”. Mẫu:

```text
ID: PERF-014 / Mở NotesHome sau login A
Build: debug (StrictMode), targetSdk=...
Device: Android API ... / 120 Hz
Data: A có 10.000 notes; cache cold
Action: tap "Mở sổ tay" từ Home

Observed:
  - Main phản hồi input chậm (mốc từ trace)
  - StrictMode DiskReadViolation
    at BlockingSettingsStore.read(...)
  - Trace:
      Notes.readMetadataBlocking on main: ... ms
      Notes.sortForDisplay on main: ... ms
      FrameTimeline overrun: ... ms (P95/P99 nếu đo)
  - Có/không binder/lock wait
  - Screenshot/UI state của fixture (nếu cần)

Hypothesis:
  - Blocking read + CPU sort nằm trong critical path.

Fix:
  - IO adapter với IO dispatcher.
  - Data transform/SQL ORDER BY hoặc Default.
  - UI chỉ nhận StateFlow; guard account switch.

Validation:
  - StrictMode path UI không còn DiskReadViolation.
  - Trace mới đối chiếu đúng hành trình.
  - Macrobenchmark P95/P99 cải thiện so baseline.
  - Functional tests A/B và outbox vẫn pass.
```

**Không để trống mục Validation rồi đóng ticket** chỉ vì log violation đã biến mất. Một `permitAll()` cũng làm log biến mất mà không cải thiện gì.

## 38. Những lỗi chẩn đoán thường gặp

| Chẩn đoán sai | Hệ quả | Cách kiểm |
| --- | --- | --- |
| “Không có StrictMode log, chắc không block” | Bỏ sót CPU/lock/Binder | Xem System Trace main thread |
| “Có DiskReadViolation, đó là toàn bộ jank” | Bỏ sót sort/Compose dài | Timeline cả window |
| “Mọi slice async lâu đều là main-blocking” | Nhầm loading latency | So thread tracks/main frame |
| “Composables recompose nhiều => chậm” | Tối ưu sai chỗ | Duration/FrameOverrun |
| “suspend nghĩa non-blocking” | API sync vẫn chặn | Kiểm tra implementation/dispatcher |
| “Dispatchers.IO rồi runBlocking Main” | Main vẫn wait | Xóa blocking bridge |
| “Room query luôn phải bọc IO” | Context switch không cần, có thể tăng overhead | Hiểu suspend DAO/Flow contract |
| “Đặt StrictMode trong IO coroutine để theo dõi UI” | Policy ở sai thread | Cài trên main trong Application |
| “VmPolicy leak log = frame bị block” | Sai causal attribution | Tách leak investigation |
| “Thêm permitDiskReads sửa bug” | Che detector | Refactor đường I/O và đo |
| “Một lần P99 đẹp là regressions hết” | Flaky do nhiệt/cache | Repeat, controlled benchmark |
| “Lệnh Logcat không in violation nên đã sạch” | Filter tag/version và không tái hiện đúng | Xác minh policy + action |
| “Chỉ xem thread Running” | Bỏ blocked/runnable delays | Thread state, CPU scheduling |
| “Chỉ xem main” | Không biết worker giữ lock | Threads/Binder tracks |
| “Bật full recomposition tracing rồi benchmark” | Overhead làm sai metric | Debug riêng, benchmark release-like |
| “Đưa Compose UI sang IO” | Vi phạm UI threading | IO chỉ cho data transforms, emit Main |
| “Dùng WorkInfo SUCCEEDED nghĩa UI mượt” | Không đo frame | Frame timing/screen journey |
| “Sau tối ưu danh sách A/B trộn cũng được” | Lỗi dữ liệu/riêng tư | Account/generation tests |

## 39. Quy trình chẩn đoán đề xuất từ đầu đến cuối

```mermaid
flowchart TD
    A[Bug report: UI giật/đứng] --> B[Tạo fixture + tái hiện ổn định]
    B --> C[Debug StrictMode penaltyLog]
    C --> D{Có violation liên quan window?}
    D -- Có --> E[Đọc stack, ghi app call site]
    D -- Không --> F[Không loại trừ CPU/lock/Binder]
    E --> G[Capture System Trace]
    F --> G
    G --> H[Tìm frame deadline + main thread]
    H --> I{Main đang Running hay waiting?}
    I -- Running --> J[Khoanh CPU/composition]
    I -- Waiting/Blocked --> K[Khoanh I/O/Binder/lock và thread khác]
    J --> L[Giả thuyết có thể thử]
    K --> L
    L --> M[Refactor ở data/domain layer]
    M --> N[Unit/Room/UI tests]
    N --> O[Benchmark cùng journey]
    O --> P{Lỗi hết và metric tốt hơn?}
    P -- Không --> G
    P -- Có --> Q[Ghi bằng chứng + ngăn regression]
```

Cách làm này tránh sửa mù và giảm nguy cơ “tối ưu” thành một race condition mới. Luôn quay lại kịch bản tái hiện ban đầu.


## 40. Ma trận nghiệm thu khi phát hiện công việc chặn main

| Mã | Tình huống | Bằng chứng cần có | Kết luận đúng |
| --- | --- | --- | --- |
| TR01 | File.readText trên Main | DiskReadViolation + slice Main | I/O đáng nghi, cần xác định duration |
| TR02 | File.writeText trên Main | DiskWriteViolation + slice Main | Ghi disk trong đường UI |
| TR03 | Synchronous HTTP trên Main | NetworkViolation hoặc error + trace | Không làm network blocking từ UI |
| TR04 | `runBlocking { withContext(IO)... }` từ onClick | Main waiting dù IO worker chạy | Main vẫn bị block |
| TR05 | `File.readText()` trong `suspend` thiếu dispatcher | StrictMode/trace | `suspend` không tự main-safe |
| TR06 | Đọc qua IO dispatcher | File slice trên IO, Main không waiting sync | Không còn blocking read ở Main |
| TR07 | Sort 10.000 item trong composition | Main Running dài, không cần violation | CPU jank, chuyển/tối ưu |
| TR08 | `remember` cache sort nặng | First composition slice dài | Cache không sửa initial cost |
| TR09 | DataStore Flow + map nặng ở Main | Trace operator/collect window | Dời transform hay thay thuật toán |
| TR10 | Room suspend DAO | DB query worker, Main responsive | Không gán lỗi chỉ do gọi Room |
| TR11 | Room sync DAO ở UI | Room guard/trace/I/O | Không dùng main-thread query |
| TR12 | `allowMainThreadQueries` | Tracing vẫn có slice SQL | Bỏ workaround, dùng DAO main-safe |
| TR13 | ContentResolver import ảnh | Binder/IO + main waiting | Import ngoài Main, private copy hợp lệ |
| TR14 | Bitmap decode trên Main | Main CPU + optional disk violation | Decode/resize ngoài UI |
| TR15 | Main Binder IPC kéo dài | IPC trace + Main waiting | Không cần DiskViolation |
| TR16 | Main chờ monitor lock | Thread state blocked + holder | Thu nhỏ critical section |
| TR17 | Worker ghi file và giữ shared lock | Main chờ worker | Chuyển IO khỏi lock |
| TR18 | Main chỉ idle chờ state | No frame overrun/input block | Loading latency, không gọi freeze |
| TR19 | HTTP suspend remote 400 ms | Async slice dài; Main responsive | Network latency không đồng nghĩa UI block |
| TR20 | Worker sync chậm trong background | Worker lane dài, UI mượt | Không báo UI jank |
| TR21 | WorkManager Future.get trên main | Main waiting + caller stack | Thay LiveData/Flow |
| TR22 | WorkInfo update khiến UI sort 10k rows | Main CPU slice sau Flow emit | Tối ưu operator/data pipeline |
| TR23 | StrictMode.VmPolicy resource leak | VM violation, GC timing | Điều tra leak riêng |
| TR24 | Debug `detectAll` gây nhiều log | Nhiều platform/sdk stacks | Triage, không suppress toàn cục |
| TR25 | `penaltyDeath` bật ngoài ý muốn | Crash khi startup | Tách test variant, penaltyLog debug |
| TR26 | Trace section không có `finally` | Slice không đóng khi throw | Scope/try-finally |
| TR27 | Sync trace bọc suspend đổi thread | Slice sai/không cân bằng | Sync chỉ cho block một thread |
| TR28 | Async section thiếu cookie duy nhất | Slices ghép sai khi concurrent | Name/cookie pair hợp lệ |
| TR29 | Tên trace chứa note text | PII leak trong trace | Tên ổn định, không raw data |
| TR30 | Không thấy custom slices | Capture thiếu app track/cấu hình | Xem trace config trước kết luận |
| TR31 | Main Runnable dài nhưng không Running | CPU scheduling contention | Không quy trực tiếp cho code app |
| TR32 | 60Hz vs120Hz cùng tác vụ 12ms | Frame deadline khác | Dùng FrameTimeline thực |
| TR33 | Composition count cao, duration nhỏ | Frame metrics vẫn tốt | Không ưu tiên chỉ theo count |
| TR34 | Recomposition tracing trong benchmark | Overhead cao | Chế độ debug tách benchmark |
| TR35 | Frame P95 cải thiện chỉ một lượt | Nhiệt/cache có thể sai lệch | Lặp/chạy release-like |
| TR36 | Chuyển sort IO/Default xong A→B | Response A về muộn | Account/generation guard |
| TR37 | StrictMode log biến mất do `permitAll` | Performance slice không đổi | Không coi suppression là fix |
| TR38 | Unit test main-safe adapter | Guard không đọc trên Main | Bổ sung trace, không thay benchmark |
| TR39 | App có process `:sync` | PID/TID riêng | Theo dõi đúng process |
| TR40 | Sau refactor Room/outbox | State/queue không mất, UI mượt hơn | Performance + correctness cùng PASS |

**Điều kiện nghiệm thu chung:** Có kịch bản tái hiện rõ, công cụ capture đúng thread/trace categories, bằng chứng xác định **việc chặn main hay chỉ chờ dữ liệu**, và ít nhất một phép đo hậu kiểm sau sửa. **Không** coi việc tắt warning là thành công.

## 41. Bài thực hành: từ dấu hiệu đến kết luận

### 41.1. Dữ kiện nền chung

Mỗi ca dưới đây là **một thí nghiệm độc lập**, reset lại app/trace/fixture của ca trước. Không cộng dồn kết quả thời gian, cache hoặc tài khoản giữa các ca.

- App **Notes Offline** chạy trên Android, viết bằng Kotlin + Jetpack Compose.
- Màn `NotesHomeScreen` dùng ViewModel/Room/StateFlow, chọn account **A**, có 10.000 summary notes trong fixture; account **B** có dữ liệu riêng.
- Main thread là UI thread của app; Logcat đã bật `StrictMode.ThreadPolicy` với `detectDiskReads`, `detectDiskWrites`, `detectNetwork`, `detectCustomSlowCalls` và `penaltyLog`, **chỉ trong debug**.
- `StrictMode.VmPolicy` phát hiện resource leaks, nhưng các ca dùng VM policy sẽ nêu rõ.
- Các duration đều là **số liệu giả lập để học**, không phải kết quả đo của thiết bị thật.
- Khi đề nói “không có StrictMode violation”, nghĩa là **không có rule phù hợp bị log trong cửa sổ đo**, không chứng minh không có blocking.
- Không một ca nào được tự giả định việc chuyển dispatcher thành công đã giữ đúng dữ liệu A/B; nếu dữ liệu/account đổi cần kiểm tra riêng.
- Bài toán tập trung nhận diện **main-thread blocking**, không xét server ACK/WorkManager thành công trừ khi ca nêu cụ thể.
- Nếu thiếu thông tin như frame timeline, phải trả lời **chưa đủ bằng chứng** thay vì tự đoán số frame lỡ.

### 41.2. Ca A — disk read và sort cùng nằm trên Main

```text
Device: 60 Hz, debug.
User action: Mở NotesHome từ Home.

StrictMode:
  DiskReadViolation at BlockingSettingsStore.read()

Trace:
  Notes.onOpen              Main    0-8 ms
  Notes.readSettings        Main    8-48 ms
  Notes.sortForDisplay      Main   48-133 ms
  Compose.measureAndLayout  Main  133-148 ms
FrameTimeline:
  Có một số frames overrun dương.
```

**Câu hỏi:** (1) Tác vụ nào có dấu hiệu StrictMode? (2) Tác vụ nào có CPU delay không nhất thiết bị StrictMode bắt? (3) Có đủ bằng chứng kết luận cả 40 ms + 85 ms nằm trong critical path? (4) Vì sao chỉ chuyển file read sang IO chưa chắc hết jank?

### 41.3. Ca B — `suspend` nhưng vẫn đọc blocking trên Main

```kotlin
suspend fun loadSettings(file: File): String {
    return file.readText()
}

viewModelScope.launch {
    val settings = loadSettings(file)
    uiState.value = settings
}
```

Trong trace, `File.readText` chạy trên Main 65 ms và Logcat có DiskReadViolation.

**Câu hỏi:** (5) `suspend` có tự tạo worker thread không? (6) Cần sửa ở lớp nào? (7) Dùng dispatcher nào cho đọc file blocking?

### 41.4. Ca C — dùng `runBlocking` dù I/O đã chuyển đi

```text
Main onClick:
  runBlocking {
      withContext(IO) { readBigFile() }
  }

Trace:
  IO worker read file: 300 ms.
  Main Waiting:        302 ms.
StrictMode Main:
  Không có DiskReadViolation.
UI:
  Không nhận input trong khoảng đợi.
```

**Câu hỏi:** (8) Đây có phải main-thread blocking? (9) Vì sao StrictMode im lặng? (10) Cần sửa gì ngoài `withContext(IO)`?

### 41.5. Ca D — CPU sort không bị StrictMode bắt

```text
Device: 120 Hz, debug.
UI action: mở A:N01 và load 10.000 notes.

StrictMode: không có disk/network violation.
Trace:
  Main Running Notes.sortForDisplay: 115 ms.
  RenderThread: chờ kết quả layout.
FrameTimeline: nhiều overrun dương.
```

**Câu hỏi:** (11) Có thể kết luận “không có blocking vì StrictMode sạch” không? (12) Cách sửa đúng thuộc dispatcher nào hoặc SQL layer nào? (13) `remember` có loại bỏ 115 ms ở lần đầu không?

### 41.6. Ca E — I/O chậm nhưng UI responsive

```text
Trace:
  IO worker Notes.loadFromDisk: 430 ms.
  Main onClick/Loading:      5 ms.
  Main sau khi IO xong:      7 ms.
  Không có Main Waiting synchronous.
  FrameTimeline: không overrun đáng kể.
User:
  Thấy Loading trong 430 ms, vẫn cuộn/chạm được.
```

**Câu hỏi:** (14) 430 ms là thời gian blocking của Main không? (15) UX có vấn đề gì khác? (16) Nên tối ưu gì thay vì chỉ “đẩy IO thêm lần nữa”?

### 41.7. Ca F — Binder IPC làm Main chờ

```text
Trace:
  Main BinderProxy.transact: 260 ms (Waiting).
  System service thread: chạy một lời gọi chậm.
StrictMode Main: không có DiskReadViolation.
User input trong thời gian đó bị trì hoãn.
```

**Câu hỏi:** (17) Có nên kết luận lỗi disk read của app không? (18) Cần xem lane/process nào nữa? (19) Hướng sửa có thể là gì?

### 41.8. Ca G — lock do Worker giữ

```text
Main cần lock M để cập nhật UI state.
Worker đang giữ lock M và ghi file 240 ms.
Trace:
  Main Blocked/Wait ~205 ms.
  Worker trong critical section, nhiều I/O.
StrictMode Main: không có disk violation.
```

**Câu hỏi:** (20) Tại sao moving Worker I/O sang IO dispatcher **chưa đủ**? (21) Cần thay đổi phạm vi khóa thế nào? (22) Nếu chỉ đổi `synchronized` thành `Mutex` nhưng Main vẫn chờ kết quả đồng bộ thì có hết lag không?

### 41.9. Ca H — trace async dài không đồng nghĩa jank

```text
Async section:
  Notes.loadAccountSummaries: 510 ms
Inside:
  Main active 4 ms at start + 6 ms at finish.
  IO/network wait: ~500 ms.
FrameTimeline: không có overrun đáng kể.
StrictMode Main: sạch.
```

**Câu hỏi:** (23) Có thể kết luận Main bị block 510 ms không? (24) Vì sao cần async slice và sync slice riêng? (25) Nếu user phàn nàn màn Loading lâu, hướng cải thiện là gì?

### 41.10. Ca I — composition count cao nhưng duration nhỏ

```text
Composition tracing:
  NoteRow recomposed 200 lần trong một hành trình.
  Mỗi lần 0.08 ms (giả định để học).
FrameTimingMetric:
  frameOverrunMs P95 < 0.
UI vẫn mượt.
```

**Câu hỏi:** (26) Có đủ căn cứ ưu tiên tối ưu recomposition ngay không? (27) Số lần recomposition có tương đương frame deadline missed không? (28) Loại trace nào giúp biết state write gây recomposition, và có nên bật nó khi benchmark không?

### 41.11. Ca J — sửa perf làm dữ liệu account sai

```text
Before:
  Sort ở Main; UI bị jank.
After:
  Sort chuyển sang Dispatchers.Default.
Timeline:
  t0 A foreground, load A đang tính.
  t1 user chuyển B, load B bắt đầu.
  t2 B Ready.
  t3 A Ready đến muộn và ghi đè UI.
Performance:
  StrictMode sạch, frame tốt hơn.
```

**Câu hỏi:** (29) Có thể đánh dấu nhiệm vụ hoàn thành không? (30) Cần guard nghiệp vụ gì? (31) Vì sao test hiệu năng không thể thay test account/session?

### 41.12. Ca K — sau sửa StrictMode sạch nhưng frame không tốt hơn

```text
Before:
  DiskReadViolation tại Main,
  FrameOverrunMs P95=+25.
After developer thêm:
  StrictMode.ThreadPolicy.LAX
After:
  Không còn log StrictMode,
  FrameOverrunMs P95=+24.
Data/Build/Device: giống nhau.
```

**Câu hỏi:** (32) Có cải thiện main-thread performance có căn cứ không? (33) Sai lầm nằm ở đâu? (34) Cách sửa và đo lại đúng là gì?

### 41.13. Ca L — benchmark đã cải thiện nhưng cần kết luận có giới hạn

```text
Device/test configuration: cùng device 120 Hz,
release-like build, cùng 10.000 notes, 10 iterations.

Before:
  frameOverrunMs P95=+18 ms
  main Notes.sortForDisplay=92 ms
After:
  frameOverrunMs P95=-1 ms
  main Notes.sortForDisplay không còn trong
  critical path; worker Default ~85 ms
  Compose vẫn hiển thị đúng 10.000 note summary.
StrictMode:
  Debug route UI không còn disk violation.
```

**Câu hỏi:** (35) Có cơ sở nói UI cải thiện không? (36) Vì sao không nói “mọi Android device đều cải thiện đúng 19 ms”? (37) Phép kiểm chức năng nào cần giữ sau khi chuyển sort off-main?

### 41.14. Ca M — VM leak nhưng không có frame block

```text
StrictMode.VmPolicy:
  LeakedClosableViolation: InputStream chưa đóng.
Trace main:
  Không có frame overrun trong cửa sổ đó.
InputStream thuộc một import file trên worker.
```

**Câu hỏi:** (38) Có chứng cứ Main bị chặn ngay lúc violation không? (39) Lỗi thực sự cần sửa là gì? (40) Nên dùng công cụ/kiểm thử nào kiểm tra riêng?

### 41.15. Câu hỏi tổng hợp

41. Lập một **playbook sáu bước** từ bug report tới bằng chứng sửa.
42. Nêu ít nhất **tám test độc lập** cho StrictMode/trace/repo/Compose/WorkManager.
43. Phân biệt `StrictMode.noteSlowCall`, `Trace.beginSection` và `FrameTimingMetric` bằng mục tiêu của từng công cụ.
44. Vì sao `Trace.beginSection` không nên bao một `suspend function` có thể resume ở thread khác?
45. Trong báo cáo ANR, tại sao phải đọc main thread stack **cùng scheduler state** thay vì thấy `nativePollOnce` là kết luận “app idle”?
46. Liệt kê ít nhất **năm dữ liệu nhạy cảm** không được đặt vào trace section name/logcat/debug benchmark fixture của khách hàng.

## 42. Đáp án bài thực hành và tự đối chiếu

<details>
<summary>Xem đáp án cho 13 ca độc lập và câu hỏi tổng hợp</summary>

**1.** `Notes.readSettings` chạy từ t=8–48 ms (40 ms) có DiskReadViolation, stack ở `BlockingSettingsStore.read`. Đó là điểm cần chuyển khỏi Main/đổi API async.

**2.** `Notes.sortForDisplay` chạy t=48–133 ms, tức **85 ms**; đây là CPU sort, không nhất thiết có disk/network violation.

**3.** Trong dữ kiện, cả read và sort đều là sections nối tiếp trên Main, nằm trước bước render và trong cửa sổ người dùng chờ. Có căn cứ chúng góp vào critical path; frame overrun từ FrameTimeline chứng minh deadline miss. Không tự quy chính xác số frame từ tổng 148 ms.

**4.** Vì 85 ms sort vẫn trên Main; chuyển read 40 ms sang IO có thể giảm một phần, nhưng vẫn còn CPU work vượt một chu kỳ frame.

**5.** Không. `suspend fun` có thể chạy đồng bộ trên thread caller cho tới điểm suspend thực, và `file.readText()` là blocking.

**6.** Sửa tại `SettingsSource`/repository adapter, không đọc file ở UI, đảm bảo Main chỉ nhận kết quả qua ViewModel.

**7.** `Dispatchers.IO` hoặc injected dispatcher phù hợp cho blocking file read. Xử lý cancellation/errors và cập nhật UI sau khi về Main.

**8.** Có. `runBlocking` giữ Main chờ kết quả 302 ms, dù I/O xảy ra trên worker.

**9.** Detector disk-read trên Main không thấy I/O vì nó chạy ở IO worker; StrictMode không tự báo việc Main đợi `runBlocking`.

**10.** Loại bỏ `runBlocking` khỏi UI event; dùng `viewModelScope.launch` và suspend repository, hiển thị Loading rồi publish state khi xong.

**11.** Không. Main Running 115 ms trong `Notes.sortForDisplay` và frames overrun dương là bằng chứng jank do CPU path.

**12.** Nếu cần sort tập lớn tại app layer, chuyển sang `Dispatchers.Default` và giảm tính toán; hoặc dùng `ORDER BY`/index/Paging ở Room nếu nghiệp vụ phù hợp.

**13.** Không. `remember` cache khi key không đổi nhưng lần đầu vẫn có thể mất 115 ms trên Main.

**14.** Không. 430 ms là **operation latency/background IO**, Main chỉ dùng 5+7 ms và vẫn responsive theo trace.

**15.** Người dùng phải chờ Loading 430 ms, dù không bị freeze. Có thể cần placeholder/caching/preload hoặc giảm lượng dữ liệu tải.

**16.** Xem kích thước file, số lượt đọc, incremental loading, cache và UI Loading; không có lý do dispatch IO thêm lần nữa nếu nó đã chạy IO.

**17.** Không. StrictMode không có DiskReadViolation, trace là Binder call Main Waiting 260 ms; chưa có bằng chứng app đang đọc disk trực tiếp.

**18.** Xem Binder transaction, system service/provider thread ở process đích, thread state và scheduling để tìm đoạn chậm.

**19.** Không làm synchronous Binder call nặng từ Main nếu có thể; giảm số lần IPC hoặc cache kết quả hợp lệ, tối ưu provider/service nếu do app kiểm soát.

**20.** Vì Main vẫn chờ cùng lock M. Việc Worker ở IO thread không thay đổi phạm vi `synchronized` có file write 240 ms.

**21.** Chỉ giữ lock khi thay đổi state tối thiểu; thực hiện file I/O ngoài critical section hoặc dùng queue/actor và snapshot immutable.

**22.** Không chắc. `Mutex` có thể cho coroutine suspend thay vì block nếu dùng đúng, nhưng nếu UI vẫn đồng bộ đợi kết quả trước khi render hoặc gọi blocking bridge, latency/jank có thể còn; cần nhìn trace/thực thi sau refactor.

**23.** Không. Async operation là 510 ms, Main chỉ hoạt động 10 ms. Chưa có bằng chứng Main bị chặn suốt khoảng đó.

**24.** Async slice diễn tả **toàn bộ operation** qua suspend/threads; sync slices diễn tả những đoạn thực thi trên từng thread (I/O, CPU, Main rendering). Dùng cả hai để phân rã latency.

**25.** Cải thiện loading UX, cache, phân trang, streaming và latency network/I/O; không cần “chuyển thread” cho công việc vốn đã off-main.

**26.** Không nhất thiết. Có 200 recompositions ngắn và frameOverrun P95 âm, UI đang mượt trong thí nghiệm. Có thể tối ưu nếu có nhu cầu khác, nhưng không nên ưu tiên chỉ dựa số lần.

**27.** Không. Recomposition count không bằng số frame trễ; phải nhìn duration và frame timeline.

**28.** Recomposition tracing giúp truy state write/causality, nhưng có overhead cao; dùng để debug, **không** dùng trực tiếp làm benchmark release-like.

**29.** Không. Mặc dù metric hiệu năng tốt hơn, UI đã leak dữ liệu A sang màn B — lỗi correctness/riêng tư nghiêm trọng.

**30.** Dùng `flatMapLatest`/cancel request cũ và guard `accountId + generation` trước publish; bảo vệ cả Room query theo account.

**31.** Benchmark đo latency/frame, không tự phát hiện UI hiển thị sai account/note. Cần unit/Compose/UI tests cho race A→B.

**32.** Không. P95 chỉ giảm +25 → +24 ms, không có cải thiện đáng kể có thể quy cho StrictMode warning biến mất; log đã bị tắt.

**33.** LAX policy che detector, không sửa code blocking. Bỏ suppression và tìm stack/slice thật.

**34.** Refactor blocking read sang repository/IO, chuyển CPU transform phù hợp, capture lại StrictMode/trace và benchmark cùng kịch bản với dữ liệu, thiết bị, build ổn định.

**35.** Có cơ sở: P95 frame overrun đổi từ +18 sang −1 ms trên cùng journey/device, Main không còn sort 92 ms trong critical path. Đây là cải thiện UI có bằng chứng đo và trace.

**36.** Vì các thiết bị khác nhau về refresh rate, CPU, nhiệt độ, ROM, background load và data/caching. Kết quả chỉ đại diện mẫu thí nghiệm đã nêu, không là cam kết mọi máy.

**37.** Test đúng thứ tự note, owner A/B, không publish kết quả A sau khi active B, không mất Room drafts/outbox, state Loading/Ready và cancellation hợp lệ.

**38.** Không. VM leak violation có thể xuất hiện muộn theo GC; trace Main không có frame overrun trong cửa sổ đó.

**39.** InputStream chưa đóng làm leak tài nguyên; bọc `use { }`, đảm bảo close khi exception/cancel và giữ import logic ở IO worker.

**40.** Unit/instrumentation test cleanup/close resources và VmPolicy listener trong môi trường test; cần xem heap/resource lifecycle khi phù hợp. Không dùng `VmPolicy` leak event làm main performance metric.

**41.** Playbook: (1) tái hiện bằng fixture ổn định; (2) bật StrictMode debug lấy violation/stack; (3) capture System Trace đúng action; (4) đọc Main frame/thread state và liên hệ worker/Binder/CPU; (5) sửa ở data/domain/UI đúng lớp rồi chạy correctness tests; (6) đo lại benchmark/traces cùng journey và ghi bug report.

**42.** Ví dụ: Main synchronous file read violation; background IO không Main; `runBlocking` Main waiting; CPU sort không disk warning; `noteSlowCall` marker; Binder waiting; lock contention; coroutine suspend/trace async; A/B race sau refactor; Compose jank P95; WorkManager Future.get; StrictMode VmPolicy leak; benchmark cold vs warm.

**43.** `noteSlowCall` là **developer marker cho ThreadPolicy**; `Trace.beginSection/endSection` tạo **slice thời gian trên cùng thread**; `FrameTimingMetric` đo **hành trình frame** và deadline overrun trong Macrobenchmark. Không một công cụ tự thay hai công cụ còn lại.

**44.** Vì sync trace phải begin/end trên cùng thread và đúng nesting; coroutine có thể suspend và resume ở thread khác. Chỉ trace phần synchronous hoặc dùng async section API phù hợp.

**45.** `nativePollOnce` có thể là Main đang idle hợp lệ, nhưng ANR đôi khi liên quan scheduler/thread misattribution, leaked sync barriers, lock hoặc system contention. Phải xem loại ANR, thời gian input/deadline, stack cùng Perfetto scheduling, không kết luận chỉ từ một frame stack.

**46.** Không đưa **nội dung ghi chú**, token đăng nhập, email/số điện thoại, account ID thật, URI tệp riêng tư, MAC/Wi‑Fi SSID nhạy cảm, tọa độ vị trí hoặc raw payload JSON vào trace/Logcat. Dùng IDs giả trong fixtures và tên sections cố định như `Notes.sortForDisplay`.

</details>


## 43. Checklist cấu hình StrictMode

- [ ] `StrictMode` chỉ bật theo **debug/test policy** đã định, không ngẫu nhiên ở release.
- [ ] `ThreadPolicy` được cài trên **main thread của app process** cần quan sát.
- [ ] Nếu app nhiều process, đã xác định main thread/PID tương ứng.
- [ ] `VmPolicy` được cấu hình tách biệt cho leak/resource checks.
- [ ] Chỉ bật những detector phù hợp rồi mở rộng dần nếu cần.
- [ ] `detectDiskReads/detectDiskWrites/detectNetwork` có `penaltyLog` cho bước debug.
- [ ] `detectCustomSlowCalls` được bật trước khi dùng `StrictMode.noteSlowCall`.
- [ ] Không diễn giải `noteSlowCall` là phép đo duration.
- [ ] Không bật `penaltyDeath` toàn cục mà không có test/variant chủ động.
- [ ] Không dùng `permitAll` để che tình trạng nghẽn.
- [ ] Nếu có suppression thật cần thiết, phạm vi nhỏ và khôi phục policy trong `finally`.
- [ ] Đã xác định callback/stack của violation thuộc **mã ứng dụng** hay thư viện/platform.
- [ ] Đã kiểm tra Android API level trước khi gọi detector/listener mới.
- [ ] Không dùng số violation tuyệt đối làm chỉ tiêu duy nhất vì policy/rate-limiting có thể khác.
- [ ] Không log nội dung note, token hay dữ liệu riêng tư trong diagnostic listener.
- [ ] VM leak violation được xử lý như vấn đề resource riêng, không tự gán là UI jank.

## 44. Checklist capture và đọc System Trace

- [ ] Có một hành động user cụ thể để tái hiện, ví dụ “Mở NotesHome”.
- [ ] Đã cố định **account, data size, cache, network, build và thiết bị**.
- [ ] System trace capture đủ window trước/sau hành động.
- [ ] Capture config có thread scheduling/frame/app tracing phù hợp.
- [ ] Xác định đúng app process, main thread và RenderThread.
- [ ] Tìm frame timeline và **overrun/delayed frames**, không chỉ thời gian load tổng.
- [ ] Main Running dài đã được đối chiếu với CPU/Compose slices.
- [ ] Main Waiting/Blocked đã được đối chiếu với lock/IO/Binder và thread khác.
- [ ] Main Runnable dài đã được đối chiếu CPU contention/scheduler.
- [ ] Async spans không bị diễn giải sai thành main CPU time.
- [ ] Synchronous trace `begin/end` đóng đúng thread trong `finally`.
- [ ] Không đặt sync trace bao quanh `suspend` có thể chuyển thread.
- [ ] Async trace API 29+ sử dụng tên/cookie nhất quán, không trùng active operation.
- [ ] Tên trace section ngắn và **không chứa PII**.
- [ ] Đã xác minh custom slices thực sự được capture trước khi kết luận chúng vắng mặt.
- [ ] Nếu dùng composition tracing, dependency/capture phù hợp phiên bản Compose.
- [ ] Recomposition tracing nhiều overhead chỉ dùng debug, không so benchmark release.
- [ ] Nếu có nghi Binder, đã mở process/track đích khi dữ liệu có sẵn.
- [ ] Nếu có nghi lock, đã tìm thread giữ resource và phạm vi critical section.
- [ ] Lưu bằng chứng trace/bug report có quản lý quyền truy cập nội bộ phù hợp.

## 45. Checklist sửa lỗi và chống regression

- [ ] Chỉ sửa sau khi có giả thuyết nối được stack violation với trace time window.
- [ ] Blocking file/network I/O được đưa vào repository/data layer đúng dispatcher.
- [ ] CPU sort/JSON decode nặng có pipeline phù hợp, không còn trong composition.
- [ ] Không sử dụng `runBlocking`, `Thread.sleep`, `Future.get` ở UI.
- [ ] Room DAO/API được dùng đúng hợp đồng suspend/Flow, không `allowMainThreadQueries`.
- [ ] DataStore được observe bất đồng bộ, không ép `first()` vào `runBlocking` Main.
- [ ] UI Compose chỉ render state, không đọc file hoặc sort tập lớn trực tiếp.
- [ ] ViewModel có Loading/Error/Ready rõ, không báo lỗi mạng thành lỗi permission.
- [ ] `CancellationException` không bị nuốt rồi publish kết quả đã hủy.
- [ ] Khi A→B, công việc A về muộn không publish lên màn B.
- [ ] Mutation/Room outbox của A không bị worker B ghi/xóa sai.
- [ ] Attachment import dùng ContentResolver trên IO, dọn resources bằng `use`.
- [ ] Nếu cần khóa shared state, không giữ khóa xuyên blocking IO/network.
- [ ] Không chuyển thao tác truy cập UI/View hierarchy sang worker thread.
- [ ] Có unit/instrumentation test cho thread guard hoặc adapter main-safe.
- [ ] Có test Compose StateFlow cho Loading, Ready, Error và account switch.
- [ ] Có trace mới xác nhận slice blocking giảm hoặc rời khỏi Main.
- [ ] Có đo frame timing trên **cùng kịch bản** sau sửa.
- [ ] Ưu tiên P95/P99 và frame overrun, không chỉ FPS trung bình.
- [ ] Benchmark dùng build release-like/profileable, không so debug StrictMode với release.
- [ ] Đã chạy nhiều iterations và ghi device/refresh rate/cache/test environment.
- [ ] Nếu vẫn chậm, tiếp tục kiểm tra CPU scheduling/Binder/RenderThread thay vì tắt detector.
- [ ] Không dùng Logcat im lặng làm bằng chứng duy nhất để đóng bug.
- [ ] Các hiệu năng khác (pin, memory, throughput sync) không bị regression rõ rệt.
- [ ] Các số liệu trong tài liệu/bug report có ghi rõ **đo thật hay minh họa**.

## 46. Tham khảo chính thức

Những tài liệu dưới đây dùng để kiểm tra API và triển khai phù hợp với phiên bản Android/Jetpack thực tế:

- [Android Developers — StrictMode API](https://developer.android.com/reference/android/os/StrictMode): `setThreadPolicy`, `setVmPolicy`, `noteSlowCall`, tạm cho disk read có scope.
- [Android Developers — StrictMode ThreadPolicy.Builder](https://developer.android.com/reference/android/os/StrictMode.ThreadPolicy.Builder): `detectDiskReads`, `detectDiskWrites`, `detectNetwork`, `detectCustomSlowCalls`, penalties và listener.
- [Android Developers — StrictMode VmPolicy.Builder](https://developer.android.com/reference/android/os/StrictMode.VmPolicy.Builder): leaked closables/SQLite, Activity leaks và các detector khác theo API level.
- [Android Developers — Trace API](https://developer.android.com/reference/android/os/Trace): `beginSection/endSection`, `beginAsyncSection/endAsyncSection`, giới hạn tên, `isEnabled`.
- [Android Developers — Overview of system tracing](https://developer.android.com/topic/performance/tracing): System Trace, Perfetto, Android Studio CPU profiler và các lựa chọn capture.
- [Android Developers — Diagnose and fix ANRs](https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs): main-thread blocking, Binder, lock contention, CPU scheduling và phân tích loại ANR.
- [Android Developers — ANRs and slow code](https://developer.android.com/topic/performance/issues/anr): nguồn ANR phổ biến, slow I/O, long calculations.
- [Android Developers — Practical performance problem solving in Compose](https://developer.android.com/codelabs/jetpack-compose-performance): system trace, Compose runtime tracing, phân tích đường recomposition.
- [Android Developers — Composition and recomposition tracing](https://developer.android.com/develop/ui/compose/tooling/tracing): per-composable traces, cấu hình dependency và chế độ debug recomposition.
- [Android Developers — Capture Macrobenchmark metrics](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-metrics): `FrameTimingMetric`, `frameDurationCpuMs` và `frameOverrunMs`.
- [Android Developers — Macrobenchmark overview](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): release-like benchmark, đo hành trình người dùng.
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats): frame data và gắn UI state vào jank metrics.
- [Android Developers — Jetpack Compose performance](https://developer.android.com/develop/ui/compose/performance): tối ưu composition/layout, state và list.
- [Android Developers — Test Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): dispatchers/test scheduler để test main-safety/repository.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO suspend/Flow và kiểm soát database access.
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore): đọc preferences theo Flow, tránh synchronous access.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work, WorkInfo/state.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): local source of truth và UI responsiveness.
- [Android Developers — ViewModel and UI state](https://developer.android.com/topic/libraries/architecture/viewmodel): tổ chức state, tránh gắn blocking I/O vào UI.
- [Kotlin — Coroutines and cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): suspension, cancellation và cooperative work.
- [Perfetto — Documentation](https://perfetto.dev/docs/): mở trace, thread scheduling, SQL và các công cụ phân tích.
- [Perfetto UI](https://ui.perfetto.dev/): xem/điều tra system traces đã thu.
- [AndroidX Tracing release notes](https://developer.android.com/jetpack/androidx/releases/tracing): chọn phiên bản `androidx.tracing` tương thích khi dùng `trace { }`.

## 47. Tổng kết: từ warning đến bằng chứng

Bước đầu tiên của việc sửa lỗi đứng hình không phải là thêm `Dispatchers.IO` khắp nơi. Hãy hỏi theo thứ tự:

1. **Ai đang chậm?** Main thread bị chặn hay background task chỉ trả dữ liệu muộn?
2. **Đang chậm ở đâu?** StrictMode phát hiện file/network nào, stack app nào; System Trace cho biết main Running/Waiting/Blocked ở section nào?
3. **Vì sao chậm?** I/O, CPU sort, Binder IPC, lock contention, Compose layout, RenderThread hay system scheduling?
4. **Sửa lớp nào?** Data source/repository/use case, SQL/Paging, lifecycle state, lock protocol hoặc UI composition?
5. **Có làm sai nghiệp vụ không?** Room, account A/B, outbox, CancellationException và UI state vẫn phải đúng.
6. **Đã đo lại chưa?** Trace cùng kịch bản, StrictMode debug và Macrobenchmark P95/P99 trên build/thiết bị phù hợp.

**Điều cần nhớ:** `StrictMode` là **tín hiệu hành vi nguy hiểm**, còn **System Trace/Perfetto** là **timeline để tìm căn nguyên**. Một log `DiskReadViolation` không tự nói cả màn chậm bao lâu; một CPU loop hoặc Binder wait có thể khiến Main đứng hình dù StrictMode không báo. Chỉ khi có **bằng chứng trên đúng thread, đúng time window, và phép đo sau khi sửa** mới kết luận đã xử lý công việc chặn luồng chính — thay vì chỉ làm cho Logcat im lặng.

