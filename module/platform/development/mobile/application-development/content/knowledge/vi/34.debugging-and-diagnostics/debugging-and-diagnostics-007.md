# Phân tích memory leak, retain cycle và đối tượng sống quá lâu

> **Chương:** Gỡ lỗi và chẩn đoán  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng.  
> **Trọng tâm:** Phát hiện, giải thích và sửa đối tượng được giữ **lâu hơn vòng đời cần thiết** trong Android (GC, Java/Kotlin, Compose, coroutine, JNI) và iOS (ARC, Swift/Objective-C, Combine, Task, UIKit/SwiftUI), sử dụng công cụ phân tích heap, đồ thị tham chiếu và kiểm thử tái hiện.  
> **Giới hạn:** Đây là bài học kỹ thuật và các fixture minh họa, **không phải biên bản đã chạy LeakCanary, Android Studio Profiler, Instruments hay Xcode Memory Graph**. Mã phải được đối chiếu phiên bản SDK/toolchain và điều kiện ứng dụng thực tế trước khi sử dụng.

**Tình huống dẫn nhập:** Trong FieldNotes, kỹ thuật viên mở màn hình chi tiết biên bản R-101, xem ảnh và bật theo dõi tiến độ đồng bộ. Người dùng quay về danh sách rồi mở R-202. Sau vài chục lần, ứng dụng giật, ảnh tải chậm và có thể bị hệ điều hành kết thúc khi chuyển sang camera. Lỗi không nhất thiết nằm ở kích thước từng ảnh: một `Activity` cũ có thể vẫn được giữ bởi singleton callback, một `Fragment` có thể giữ view binding sau `onDestroyView()`, hoặc một Swift `ViewModel` vẫn sống vì closure của timer giữ `self`. **Chạy GC hoặc gọi `deinit` theo mong muốn không chữa nguyên nhân**; trước hết phải tìm **ai đang sở hữu ai, tại sao, và vòng đời mong đợi là gì**.

Vấn đề cốt lõi của bài không phải “mọi đối tượng còn sống là leak”, mà là **đối tượng sống vượt hợp đồng vòng đời**. Một cache ảnh có chủ ý, một Android `ViewModel` còn gắn navigation back stack, hoặc một iOS scene đang được giữ để restoration có thể tồn tại hợp lệ. Ngược lại, một màn hình đã bị đóng vẫn bị giữ bởi timer/callback là dấu hiệu cần điều tra ngay cả khi RAM chưa tăng rõ. Chẩn đoán đáng tin cần **kịch bản lặp lại, thời điểm vòng đời chính xác, đường tham chiếu gây giữ, bằng chứng trước/sau khi sửa** và kiểm thử hồi quy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **memory leak**, retain cycle, memory retention hợp lệ, cache, high memory usage, fragmentation và out-of-memory; không gọi mọi lần RSS tăng là leak.
2. Diễn giải **GC roots và strong reference paths trên Android** so với **ARC reference-counting, strong/weak/unowned references trên iOS**.
3. Chỉ ra các mẫu leak quen thuộc: singleton giữ `Activity`, `Fragment` giữ view, listener chưa tháo, queued `Runnable`, coroutine/Flow/Task sống sai scope, closure bắt `self`, Timer và Combine subscription.
4. Sử dụng **LeakCanary/heap dumps, Android Studio Profiler**, Xcode **Memory Graph Debugger** và **Instruments Leaks/Allocations** để xây giả thuyết, không dựa một biểu đồ RAM.
5. Phân định vòng đời **Activity, Fragment view, ViewModel, Compose composition** và **UIKit view controller, SwiftUI view identity, scene, @StateObject, background task**.
6. Kiểm tra **nội dung đồ thị tham chiếu, dominator/retained size, deallocation, allocation rate và thời gian chờ xử lý** với các phép đo phù hợp.
7. Thiết kế **cleanup đối xứng** cho listener, observer, subscription, animation, receiver, callback, database cursor, ảnh và native resources.
8. Phân biệt **hủy coroutine/Task** với hủy hoạt động backend đã commit; tránh tạo leak và tránh mất công việc bền vững.
9. Viết kiểm thử xác nhận **đối tượng được giải phóng đúng thời điểm** và kiểm tra không mất tác vụ hoặc dữ liệu hợp lệ do cleanup quá sớm.
10. Hoàn thành bài thực hành FieldNotes, ma trận kiểm thử, runbook phân tích và báo cáo bằng chứng có kiểm soát dữ liệu nhạy cảm.

## 1. Mô hình trí nhớ: leak là sai vòng đời sở hữu

### 1.1. Memory leak không đồng nghĩa “RAM đang tăng”

| Khái niệm | Định nghĩa kiểm chứng | Ví dụ trong ứng dụng |
| --- | --- | --- |
| **Reachable-object leak** | Đối tượng không còn cần nhưng vẫn được GC root hoặc chủ sở hữu sống dài giữ tới. | Singleton giữ Activity đã destroy. |
| **Retain cycle (ARC)** | Các đối tượng giữ nhau bằng strong references, ARC không tự cắt chu trình. | ViewModel giữ closure; closure giữ ViewModel. |
| **Logical retention** | Dữ liệu giữ lâu hơn policy dù tham chiếu hợp lệ. | Cache giữ 5.000 ảnh trong process, không eviction. |
| **Temporary high memory** | Bộ nhớ tăng khi thao tác và có thể giảm theo chính sách allocator/GC. | Giải mã ảnh lớn rồi tải xuống. |
| **Native resource leak** | File descriptor, native buffer, image/GPU allocations không đóng/giải phóng đúng. | JNI cấp phát rồi không release. |
| **Out-of-memory (OOM)** | Hết bộ nhớ/giới hạn tại thời điểm cấp phát. | Nạp hàng loạt bitmap quá lớn; có thể xảy ra **không có leak**. |
| **OS process termination** | Hệ điều hành kết thúc app vì memory pressure hoặc lý do khác. | iOS jetsam, Android low-memory kill. |

**OOM có thể là hậu quả của leak nhưng không chứng minh leak; leak có thể tồn tại nhiều giờ chưa OOM.** Cần phân tích object lifetime và đồ thị giữ đối tượng.

### 1.2. Một object có bao nhiêu vòng đời?

~~~text
App process
  ├─ Application / DI graph
  │    └─ Shared authenticated repository/cache (scope rõ)
  ├─ Activity / UIWindowScene
  │    └─ Navigation graph
  │         └─ Screen state holder / ViewModel
  │              └─ View / Fragment view / SwiftUI view tree
  └─ Background job/outbox (có thể được persist độc lập UI)
~~~

Đây là **mô hình khái niệm**, không nói rằng ViewModel luôn nằm trong view: trên Android `ViewModelStoreOwner` có thể giữ VM qua configuration changes; trong SwiftUI, owner của `@StateObject` theo view identity; domain repository có thể sống đến logout hoặc process end.

### 1.3. Viết hợp đồng vòng đời trước khi tìm leak

Ví dụ màn hình R-101:

~~~text
Object/resource: report-detail view binding
Created: onCreateView
Expected release: onDestroyView (dù Fragment instance còn sống)
Allowed owner: Fragment view lifecycle, not app singleton
Forbidden: global listener -> Fragment -> binding -> old View tree
Evidence: binding cleared; no old view retained after teardown
~~~

Một repository cache account A có thể sống qua đóng màn hình, nhưng **không** được sống qua logout nếu giữ dữ liệu nhạy cảm trái policy. Vì vậy leak và data isolation có thể liên quan nhưng **không phải cùng định nghĩa**.

### 1.4. Đồ thị mạnh/yếu minh họa

~~~mermaid
flowchart LR
    ROOT["GC root / ARC owner"] --> SINGLE["Singleton / long-lived coordinator"]
    SINGLE --> CALLBACK["Strong callback or observer"]
    CALLBACK --> SCREEN["Closed screen controller"]
    SCREEN --> VIEW["Views, images, contexts"]
    SCREEN -. "Expected release boundary" .-> X["Screen closed"]
~~~

Mũi tên liền là các tham chiếu giữ mạnh minh họa; mũi tên đứt biểu diễn **kỳ vọng vòng đời**, không phải một GC reference. Chẩn đoán hỏi: **đường nào còn nối từ root đến screen sau khi screen phải được giải phóng?**

### 1.5. Không tìm leak bằng cảm giác

Các dấu hiệu cần điều tra:

- Mỗi lần mở/đóng màn hình, **số instance của controller/binding cũ tăng**, sau thời gian ổn định và thu gom hợp lý vẫn còn.
- Allocations hoặc native image memory tăng lặp lại cùng thao tác mà không có bounded cache/eviction policy.
- Event callback bị gọi nhiều lần do các listeners/observers cũ vẫn nhận sự kiện.
- ViewModel cũ vẫn xử lý result sau logout/chuyển screen dù không còn owner.
- iOS `deinit` của controller dự kiến giải phóng **không được gọi** sau khi navigation stack thực sự nhả nó.

Chỉ một log `onDestroy()` hoặc `viewDidDisappear` **không bảo đảm** đối tượng đã được giải phóng.

### 1.6. Dấu hiệu không đủ chứng minh leak

RAM RSS tăng sau cold start có thể là JIT, native caches, image decoding hoặc allocator giữ pages; cache có eviction cũng có thể giữ một số đối tượng tới memory pressure. Android GC không nhất thiết chạy đúng lúc `Activity.finish()`; ARC release có thể bị ảnh hưởng autorelease pools, async tasks và intentional ownership. Phải so với **expected release point** và tìm đường retention.

### 1.7. Một ví dụ không phải leak

User ở màn hình list → mở detail R-101 → quay sang tab khác nhưng detail vẫn ở navigation back stack. Detail VM có thể được giữ theo thiết kế để return nhanh. Không gọi đó là leak nếu chính sách cho phép và memory bound hợp lý. **Test deallocation chỉ nên bắt đầu khi screen đã bị pop/cleared theo owner contract**, không chỉ vì `onPause` hoặc `viewWillDisappear`.

## 2. Android GC, strong references và đường đi từ GC root

### 2.1. Java/Kotlin sử dụng tracing garbage collection

Trên Android, managed heap được GC xét **reachability** từ các GC roots như thread stacks, static fields, native/JNI handles và các roots runtime khác. Nếu một `Activity` có vòng đời kết thúc nhưng một singleton giữ strong reference tới nó, GC sẽ coi nó còn reachable.

~~~text
GC ROOT: static ApplicationScope.listeners
  -> MutableList<Callback>
      -> callback captures Activity
          -> Activity (destroyed)
              -> window / views / bitmaps
~~~

Một *chu trình tham chiếu thuần túy* trong managed Java/Kotlin **không tự tạo leak** nếu không còn reachable từ GC root: tracing GC có thể thu gom cả chu trình. Khác với ARC trên iOS, vấn đề Android thường là **đường từ root sống lâu** đến object cũ.

### 2.2. Strong và weak references

- **Strong reference:** chủ sở hữu giữ object reachable.
- **WeakReference:** không làm object reachable chỉ vì tham chiếu yếu đó; có thể trả null sau GC.
- **Soft/phantom references:** công cụ/chính sách đặc biệt, không là cách sửa chung cho UI lifecycle.
- **Native/JNI references:** một JNI global reference có thể giữ managed object; `DeleteGlobalRef` khi đúng lifecycle.

**WeakReference không thay unregister/cancel.** Một callback yếu vẫn có thể nhận sự kiện mãi, tiêu tốn CPU, giữ resources khác hoặc gây logic sai.

### 2.3. Reference cycle trong Kotlin có bị leak không?

~~~kotlin
class Node {
    var next: Node? = null
}
fun createCycle() {
    val a = Node()
    val b = Node()
    a.next = b
    b.next = a
    // No root owns a/b after this method returns.
}
~~~

Với managed Android heap, hai Node trên **có thể được GC thu gom** khi không còn root mạnh. Nói “Kotlin có cycle nên chắc chắn leak” là nhầm với quy tắc ARC. Nếu `object GlobalRegistry` giữ `a`, cả chu trình sẽ bị giữ.

### 2.4. Phân tích retained size

**Shallow size** là kích thước bản thân object; **retained size** (theo mô hình heap/dominator) xấp xỉ lượng managed memory có thể giải phóng nếu bỏ object/path sở hữu tương ứng. Một `Activity` có shallow size nhỏ nhưng giữ cây Views/Drawable/Bitmap lớn nên retained size có thể đáng kể.

Không cộng retained size của các node tùy ý: chúng có thể **chia sẻ object** hoặc quan hệ dominator lồng nhau. Với native buffers/graphics, managed heap retained bytes không nhất thiết phản ánh toàn bộ footprint.

### 2.5. GC root type giúp định vị hướng sửa

| Root/path | Ví dụ | Hành động chẩn đoán |
| --- | --- | --- |
| Static singleton | `object ListenerHub` giữ callback. | Có lifecycle owner/unregister tương ứng không? |
| Live thread stack | Thread đang giữ Activity trong tác vụ lâu. | Task có kết thúc/cancel theo scope không? |
| ThreadLocal | Thread pool giữ object theo thread local. | Có clear/remove đúng lifecycle không? |
| JNI global ref | Native module giữ view/controller. | Ai gọi release/DeleteGlobalRef? |
| Coroutine continuation/job | Suspend operation đang giữ captured object. | Job thuộc scope nào, có chờ vô hạn không? |
| Message queue | Handler postDelayed Runnable capture Activity. | Remove callback, giới hạn delay hoặc scope đúng. |

Không sửa chỉ bằng “đổi thành `applicationContext` mọi nơi”: nhiều hoạt động UI cần Activity thật, nên phải **rút ngắn vòng đời sở hữu** thay vì truyền context không đúng.

### 2.6. Đặt baseline đúng

Một kịch bản Android:

~~~text
T0 cold start FieldNotes, warm up list and image cache.
T1 open R-101 detail, load one image.
T2 pop detail (not merely background it).
T3 wait for known async cleanup / animations to finish.
T4 inspect watched Activity/Fragment view retained objects.
T5 repeat with fresh detail instances and compare.
~~~

Chỉ dùng heap snapshot tại T1 khi detail **còn hiển thị** sẽ không có ý nghĩa chứng minh leak. Cần snapshot **sau vòng đời giải phóng mong đợi**.

### 2.7. GC phải được hiểu là bất đồng bộ

`System.gc()` hoặc hành động “Force GC” trong profiler có thể hỗ trợ debug nhưng **không là bảo đảm ngay lập tức** mọi finalizer/cleaner/native allocation giải phóng và không là biện pháp production. Test không nên `sleep(1000)` rồi suy “nếu chưa null thì leak chắc chắn” khi chưa xét các owners đang active.

### 2.8. Phân biệt managed heap, native heap và graphics

Android Studio Profiler có thể hiển thị các loại bộ nhớ khác nhau. Nếu managed heap ổn định nhưng app memory tăng mạnh khi xem ảnh:

- Bitmap pixel buffers và native allocations.
- GPU textures, `ImageReader`, camera buffers.
- Decoder/cache chưa giới hạn.
- File descriptors hoặc memory-mapped regions.
- JNI hoặc C++ allocations.

**Không kết luận “không có leak” chỉ vì Java heap không tăng**.

## 3. Android leak thường gặp: Context, Activity, Fragment và View binding

### 3.1. Singleton giữ Activity

~~~kotlin
// WRONG: lives as long as process, stores a short-lived Activity.
object ReportAnalytics {
    var currentActivity: android.app.Activity? = null
}
~~~

Nếu `currentActivity` không được clear, Activity bị destroy vẫn reachable từ static object. Fix ưu tiên **không giữ Activity** trong singleton; inject application-scoped service khi cần, hoặc dùng `WeakReference` **chỉ nếu semantics cho phép** và vẫn có cleanup. Nếu cần thao tác UI, đặt callback ở owner có vòng đời màn hình, không trong global analytics registry.

### 3.2. Callback registry và unregister đối xứng

~~~kotlin
interface SyncListener {
    fun onSyncChanged(status: String)
}

class SyncHub {
    private val listeners = mutableSetOf<SyncListener>()

    fun register(listener: SyncListener) {
        listeners += listener
    }

    fun unregister(listener: SyncListener) {
        listeners -= listener
    }

    fun publish(status: String) {
        listeners.toList().forEach { it.onSyncChanged(status) }
    }
}
~~~

Mẫu này **chưa thread-safe**, phù hợp minh họa/test một luồng. Nếu UI `Activity` hoặc Fragment implement listener và đăng ký vào hub sống lâu, phải unregister tại điểm lifecycle phù hợp và test **số listener sau mỗi lần mở/đóng trở về baseline**.

### 3.3. Fragment instance và Fragment **view** có hai vòng đời

Một Fragment có thể tiếp tục tồn tại trong back stack trong khi **view của Fragment đã destroy**. Nếu giữ binding cũ, cây view và context bị retain:

~~~kotlin
// WRONG: binding from previous view lifecycle persists.
class ReportFragment : Fragment(R.layout.report_screen) {
    private var binding: ReportBinding? = null
    // If never cleared in onDestroyView, old tree survives.
}
~~~

Mẫu đúng:

~~~kotlin
class ReportFragment : Fragment(R.layout.report_screen) {
    private var _binding: ReportBinding? = null
    private val binding get() =
        requireNotNull(_binding)

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        _binding = ReportBinding.bind(view)
    }

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }
}
~~~

**Minh họa**: cần imports `Fragment`, `View`, `Bundle` và generated ViewBinding class phù hợp. Không giữ `binding` trong coroutine/listener sống dài; chỉ null field không đủ nếu callback khác vẫn capture `View` cũ.

### 3.4. Fragment viewLifecycleOwner

~~~kotlin
override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)
    viewLifecycleOwner.lifecycleScope.launch {
        viewLifecycleOwner.repeatOnLifecycle(
            Lifecycle.State.STARTED
        ) {
            viewModel.uiState.collect { state ->
                renderToCurrentView(state)
            }
        }
    }
}
~~~

`repeatOnLifecycle` kết thúc collection block khi below STARTED và restart khi active; coroutine thuộc **viewLifecycleOwner**, không Fragment lifetime. `renderToCurrentView` phải dùng binding hiện hành và không cất `View` vào service sống lâu. Nếu Fragment không có view ở thời điểm gọi, không dùng viewLifecycleOwner tùy tiện.

### 3.5. Adapter và callback giữ View

RecyclerView Adapter/listener có thể giữ Fragment/View/Activity qua lambda như `onClick = { fragment.openReport(...) }`. Nếu adapter được giữ trong singleton hoặc long-lived ViewModel, reference từ adapter tới Fragment trở thành leak. Tốt hơn:

- Adapter thuộc **view lifecycle**, được gỡ khỏi RecyclerView khi view destroy.
- Callback dùng interface hành động nhỏ, có lifecycle scope.
- ViewModel chỉ giữ **report ID/domain event**, không giữ View/Button/Binding.
- Kiểm thử repeated navigation và old adapter count.

### 3.6. Context trong dependency injection

Một singleton có thể giữ `applicationContext` cho repository thật sự process-scoped, nhưng **không** giữ Activity-scoped object qua reference graph khác. Nếu một `@Singleton` inject Activity/Fragment reference, xác minh DI scope; leak có thể là **scope mismatch**, không chỉ “quên null”.

### 3.7. Listener register trong onStart hay onCreate?

Đăng ký ở lifecycle boundary phù hợp với **khoảng cần nhận sự kiện**. Nếu chỉ quan sát khi foreground, đăng ký `onStart` và unregister `onStop`; nếu listener gắn đúng view, setup `onViewCreated`/cleanup `onDestroyView`. Quan trọng là **đối xứng**, bao gồm exceptions, navigation, configuration changes và multiple registration.

### 3.8. Popup/Window/dialog leak

PopupWindow, Dialog, Toast custom view hoặc WindowManager overlay có thể giữ context/view nếu không dismiss khi Activity bị destroy. Kiểm tra:

- Popup được dismiss khi owner kết thúc.
- Dialog không dùng Activity đã destroy.
- Camera/maps/GL surface được đóng ở lifecycle tương ứng.
- Window leak warnings kèm đường retention trong heap.

### 3.9. Dấu hiệu test đặc thù

~~~text
Open detail R-101 -> register exactly 1 UI listener.
Close detail -> unregister exactly that registration.
Repeat 20 times -> active listener count returns to 0.
Expected old Fragment view count after cleanup: 0
    (except framework/debug tooling with understood retention).
~~~

Số lượng 20 là **test fixture**, không ngưỡng universal. Nếu leak chỉ xảy ra khi rotate/back/permission dialog, thiết kế sequence phản ánh đường đó.

### 3.10. Cấm giữ view trong ViewModel theo mặc định

Android `ViewModel` có thể sống **lâu hơn View/Activity instance** qua configuration change. Cất binding/View/Activity vào ViewModel dễ giữ instance cũ. ViewModel nên xuất **StateFlow/UI state** và hành động bằng ID; view tự subscribe theo lifecycle.

## 4. Android: Handler, Coroutine, Flow và tác vụ sống sai scope

### 4.1. Công việc chưa xong có thể giữ cả màn hình

Một Runnable/lambda thường capture receiver hoặc các biến local. Nếu công việc nằm trong hàng đợi của đối tượng sống lâu, có thể giữ Activity:

~~~kotlin
class ReportActivity : AppCompatActivity() {
    private val handler = Handler(Looper.getMainLooper())
    private val update = Runnable {
        // This lambda can capture this Activity.
        findViewById<TextView>(R.id.syncStatus)
            .text = "Đã đồng bộ"
    }

    override fun onStart() {
        super.onStart()
        handler.postDelayed(update, 60_000L)
    }
}
~~~

Nếu Activity kết thúc trước 60 giây, message queue vẫn có thể giữ Runnable và Activity cho đến khi callback chạy/được gỡ. Một retention có thời hạn chưa chắc là leak vĩnh viễn, nhưng **sống lâu hơn UX cần thiết** vẫn tốn tài nguyên và có thể cập nhật view đã destroy.

### 4.2. Cleanup Handler đúng callback/owner

~~~kotlin
override fun onStart() {
    super.onStart()
    handler.postDelayed(update, 60_000L)
}

override fun onStop() {
    handler.removeCallbacks(update)
    super.onStop()
}
~~~

Điểm unregister phải tương ứng với điểm register. Nếu app phải tiếp tục đồng bộ khi Activity dừng, **đừng giữ toàn bộ Activity để làm việc đó**; chuyển domain job sang repository/WorkManager phù hợp, còn UI updates gắn view lifecycle. Không gọi `removeCallbacksAndMessages(null)` trên một Handler dùng chung khi có thể xóa nhầm công việc của owner khác.

### 4.3. GlobalScope và scope mismatch

~~~kotlin
// ANTI-PATTERN: detached job with uncontrolled lifetime.
GlobalScope.launch {
    val report = repository.load(reportId)
    activity.showReport(report)
}
~~~

Detached coroutine có thể giữ Activity trong continuation; callback về sau có thể cố hiển thị UI cũ. `GlobalScope` không được quản lý theo UI owner. Dùng `lifecycleScope` hoặc `viewModelScope` **đúng nhiệm vụ** và kiểm tra cancellation:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    val report = repository.load(reportId)
    render(report) // only while this view scope remains valid
}
~~~

Nếu cần chạy qua screen dismissal/process death, chuyển nghiệp vụ sang durable worker/repository thay vì kéo dài lifecycle scope bằng cách giữ View.

### 4.4. `viewModelScope` không phải “scope của mọi màn hình”

Android `ViewModel` tồn tại theo `ViewModelStoreOwner`, có thể được giữ qua rotation và trong navigation back stack. Một job `viewModelScope` còn chạy khi Fragment view destroy là **hợp lệ nếu ViewModel vẫn thuộc navigation destination**; leak xảy ra khi job/VM bị giữ sau owner cleared hoặc giữ **View/Activity cũ**.

~~~text
Fragment view destroyed -> binding must release now.
ViewModel navigation owner still active -> state may remain.
ViewModelStoreOwner cleared -> viewModelScope canceled.
Durable upload must outlive process -> persist work elsewhere.
~~~

### 4.5. `repeatOnLifecycle` và Flow collectors

Một Flow collect trực tiếp trong application singleton và lambda capture UI sẽ giữ screen. Với UI, dùng lifecycle-aware collection:

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        viewModel.state.collect { state ->
            renderToCurrentView(state)
        }
    }
}
~~~

**Không gắn collector UI vào `GlobalScope`**. Với `SharedFlow`/channels, kiểm tra collector đã cancel chưa và event delivery semantics khi view tạm ngừng; không tạo nhiều collectors mỗi `onResume`.

### 4.6. callbackFlow cần `awaitClose`

~~~kotlin
fun SyncHub.asFlow(): Flow<String> = callbackFlow {
    val listener = object : SyncListener {
        override fun onSyncChanged(status: String) {
            trySend(status)
        }
    }
    register(listener)
    awaitClose { unregister(listener) }
}
~~~

Code cần imports `callbackFlow`, `awaitClose`, `Flow` và một `SyncHub` đã khai báo. `awaitClose` phải unregister **đúng listener** khi Flow collector cancel. **Thiếu awaitClose** có thể làm listener tồn tại sau khi màn hình đóng. Với real listener API thread safety, callbacks có thể chạy lúc teardown; cần xử lý race/exception phù hợp.

### 4.7. Flow nóng giữ upstream

`shareIn`/`stateIn` có thể dùng scope sống dài và `SharingStarted` policy. Nếu repository tạo hot Flow trong application scope, upstream có thể vẫn thu thập dữ liệu dù mọi UI subscriber đã rời:

- Xác định ai sở hữu scope.
- Chọn `WhileSubscribed`/timeout nếu muốn ngừng upstream khi không có người nghe.
- Nếu cần sync thật trong nền, tách domain job bền khỏi UI Flow.
- Kiểm tra captured values trong operators `map`, `onEach`, `combine`.

**Hot Flow sống lâu không tự là leak**; vấn đề là nó có giữ UI object không cần thiết hoặc công việc không còn policy hợp lệ không.

### 4.8. Exception và cancellation

~~~kotlin
try {
    repository.load(reportId)
} catch (cancel: CancellationException) {
    throw cancel
} catch (error: IOException) {
    // Report a safe error category.
}
~~~

Catch `Exception` nuốt `CancellationException` có thể làm code tiếp tục sau owner cancellation và giữ nhiều objects hơn dự kiến. Ngoài việc tránh leak, cần **đảm bảo cleanup chạy trong `finally`** khi tài nguyên đăng ký thủ công.

### 4.9. Tác vụ background khác công việc UI

WorkManager hữu ích cho **công việc trì hoãn/bền** khi có điều kiện phù hợp, nhưng Worker không nên giữ Activity hoặc một Fragment view. Input nên là **ID nhỏ** như `reportId`, `operationId`, `accountScope`, còn repository đọc dữ liệu bền và kiểm tra owner. Test job không “vô hạn” khi logout; cancellation ở UI không đồng nghĩa server commit chưa xảy ra.

### 4.10. Những số cần đo

Cho mỗi mở/đóng màn hình, ghi:

~~~text
active UI listener count
in-flight jobs by owner
active Flow subscriptions
retained destroyed views
heap allocations after stable cleanup
background outbox jobs (separate lifecycle)
~~~

Nếu đóng 20 lần mà listeners từ 1 tăng thành 20, đó là dấu hiệu mạnh. Nếu jobs = 1 vì shared sync thật vẫn chạy, cần xét scope/policy trước khi gọi leak.

## 5. Android Jetpack Compose: composition không đồng nghĩa ownership vĩnh viễn

### 5.1. `remember` giữ state theo composition identity

`remember` lưu một giá trị khi composable còn trong composition; `rememberSaveable` còn hỗ trợ lưu một số state qua recreation theo khả năng Bundle/Saver. Chúng **không là nơi an toàn để giữ resource sống lâu vô hạn**. Khi node rời composition, các effects thích hợp phải được cleanup:

~~~text
Enter composition: attach observer
Recompose: do not attach observer twice
Leave composition: detach exactly that observer
~~~

### 5.2. `DisposableEffect` để đăng ký/hủy đối xứng

~~~kotlin
@Composable
fun SyncIndicator(
    hub: SyncHub,
    onStatus: (String) -> Unit
) {
    val currentOnStatus by rememberUpdatedState(onStatus)

    DisposableEffect(hub) {
        val listener = object : SyncListener {
            override fun onSyncChanged(status: String) {
                currentOnStatus(status)
            }
        }
        hub.register(listener)
        onDispose { hub.unregister(listener) }
    }
}
~~~

Khi `hub` đổi hoặc composable rời composition, `onDispose` được gọi theo effect lifecycle. `rememberUpdatedState` cho callback mới nhất mà không re-register mỗi recomposition. Đoạn code chưa có imports/hoàn chỉnh UI; kiểm tra thread dispatch nếu `onSyncChanged` từ background và callback sửa Compose state.

### 5.3. `LaunchedEffect` key quyết định restart/cancellation

~~~kotlin
@Composable
fun ReportDetail(
    reportId: String,
    viewModel: ReportViewModel
) {
    LaunchedEffect(reportId) {
        viewModel.loadIfNeeded(reportId)
    }
}
~~~

Khi `reportId` đổi, Compose hủy effect cũ và chạy effect mới; **hủy effect không đảm bảo request ở repository/backend đã dừng**. ViewModel vẫn cần request/owner generation guard. Không đặt `LaunchedEffect(Unit)` nếu hoạt động phải restart theo route id; không đặt key thay đổi mỗi recomposition làm jobs bị nhân.

### 5.4. Đừng tự đăng ký callback trong composable body

~~~kotlin
@Composable
fun BadIndicator(hub: SyncHub) {
    // WRONG: can run on every recomposition.
    hub.register(object : SyncListener {
        override fun onSyncChanged(status: String) {}
    })
}
~~~

Không có đối tượng listener ổn định để unregister, và mỗi lần UI recomposes có thể đăng ký thêm. Test **recomposition 20 lần** và assert active listeners không tăng, sau dispose về 0. Không coi lỗi số events tăng là “StateFlow gửi hai lần” khi nguyên nhân là nhiều đăng ký.

### 5.5. `rememberCoroutineScope` và long-lived work

`rememberCoroutineScope` phù hợp cho event-handling jobs cần gắn composition. Nếu dùng nó để chạy upload kéo dài qua navigation, coroutine sẽ bị cancel khi screen rời composition; sửa bằng cách chuyển **durable operation** sang repository/WorkManager thay vì giữ màn hình sống.

### 5.6. `ViewModel` trong Compose có owner nào?

`viewModel()` hoặc DI integration lấy `ViewModelStoreOwner` hiện hành; navigation có thể scope ViewModel theo destination/graph. Nếu screen pop nhưng graph owner vẫn còn, ViewModel tồn tại có thể là **expected**. Khi muốn kiểm leak, phải ghi rõ **đã xóa đúng owner khỏi back stack chưa**. Tránh giữ Activity/View trong ViewModel vì Activity có thể recreate.

### 5.7. UI callback capture dữ liệu rất lớn

Một lambda của `LazyColumn` có thể capture toàn bộ list/bitmap hoặc object graph trong long-lived listener, thay vì chỉ capture `reportId`. Thiết kế callback giao tiếp bằng **ID/domain event** và lấy nội dung từ repository theo owner, giảm retained size và rủi ro cross-account data retention.

### 5.8. Animation và resource cleanup

Compose animation primitives có effect lifecycle thích hợp, nhưng custom `InfiniteTransition`, sensors/camera/location subscription hoặc frame callbacks có thể tiếp tục nếu đăng ký sai scope. Không gắn register/deregister sensor vào mỗi recomposition. Với camera/video/map compose wrappers, kiểm `AndroidView` interop resource release đúng lifecycle.

### 5.9. Compose preview không chứng minh leak trên thiết bị

Preview/Compose test có thể kiểm **listener counts, effect disposal, state ownership** nhưng không mô phỏng đầy đủ ART GC, Activity recreation, navigation back stack, GPU/native image buffers. Để tuyên bố không retained Activity, cần Android instrumentation/LeakCanary/heap evidence ở điều kiện mục tiêu.

### 5.10. Một test component đơn giản

~~~text
Given SyncHub has 0 listeners.
Compose SyncIndicator with hub -> 1 listener.
Recompose with new display text -> still 1 listener.
Remove SyncIndicator -> 0 listeners.
Emit a sync event after removal -> no UI callback.
~~~

Thực thi bằng Compose UI test rule/controlled composition; quan sát listener count từ fake hub có test API. Đó là **component lifecycle contract**, không tự chứng minh Android OS không có memory leak ở nơi khác.

## 6. Android Studio Profiler, heap dump và LeakCanary

### 6.1. Bắt đầu bằng kịch bản có thể lặp

Đừng mở profiler rồi vuốt app ngẫu nhiên. Ghi điều kiện:

~~~text
Build: debug/internal, no production account
OS/API/device: fixed test profile
Account: synthetic A
Image fixture: stable 1024x768 sample (no user photos)
Scenario: list -> detail R-101 -> back, repeat 20 cycles
Expected owner release: detail view after pop; VM after graph cleared
Warm-up: run 3 cycles separately
Capture: after deterministic cleanup and reasonable GC observation
~~~

Kết luận có căn cứ là **object/path cụ thể được giữ vượt lifecycle**, không phải “RAM tăng 8 MB”.

### 6.2. LeakCanary quan sát object có khả năng bị giữ

**LeakCanary** thường theo dõi objects đã đến lifecycle release boundary (Activity, Fragment, Fragment view và các đối tượng được watch thủ công) bằng weak references; nếu vẫn retained sau giai đoạn phù hợp, công cụ có thể tạo heap dump và phân tích leak trace. Kết quả có thể là **suspected retained object** chứ không phải mọi trace là bug production:

- Framework/OS/3rd-party library có thể có retention đã biết.
- Debugger, profiler, instrumentation có thể thay lifetime.
- Đối tượng đang trong transient cleanup có thể vẫn reachable.
- Một `ViewModel` còn đúng navigation owner không nên đánh “leak”.

Đối chiếu **trace và lifecycle expectation**, không sửa toàn bộ code chỉ theo nhãn leak.

### 6.3. Đọc leak trace

~~~text
GC Root: static field
  -> AppSyncManager.instance
  -> listeners
  -> ReportActivity$syncListener
  -> ReportActivity (destroyed)
  -> DecorView / child hierarchy
~~~

Đây là **trace giả**, không phải kết quả LeakCanary thật. Điểm nghi vấn là registry sống dài giữ listener của Activity sau `onStop/onDestroy`. Fix là scope/unregister đúng, không “clear child views” để làm nhỏ retained size trong khi path vẫn sai.

### 6.4. Android Studio Memory Profiler

Theo phiên bản Android Studio/OS, profiler có thể hỗ trợ xem allocations, classes/instances, heap dump và Java/Kotlin/native memory categories. Quy trình:

1. Thiết lập baseline/warm-up.
2. Thực hiện chính xác sequence.
3. Chụp số instance/memory tại các mốc hợp lý.
4. Nếu có, chụp heap dump **sau release boundary**.
5. Tìm instances `ReportActivity`, `ReportFragment`, binding, Bitmap và owners.
6. Tìm path to GC root/dominator thay vì chỉ sort class count.
7. So với snapshot sau fix, dùng cùng app build/fixture/policy.

UI/vị trí nút của profiler thay đổi theo phiên bản, không dựa vào hướng dẫn screenshot cũ mà bỏ kết quả trace.

### 6.5. HPROF không phản ánh mọi native resource

Heap dump managed có thể cho thấy wrapper Java của một bitmap, nhưng graphics memory, JNI allocations, GPU textures và file descriptors có báo cáo khác. Nếu nghi camera/GL:

- Quan sát native memory và process footprint.
- Kiểm resource owners/release API.
- Đóng `ImageProxy`, cursor, file streams/surfaces theo contract.
- Đo số outstanding resources/buffers sau nhiều cycles.
- Dùng native memory profiling nếu stack có C++/JNI.

**Không lấy `Runtime.totalMemory()-freeMemory()` làm toàn bộ RSS/PSS**.

### 6.6. Retained objects và cache hợp lệ

Nếu profile thấy nhiều `NoteRow` còn trong repository cache, hỏi:

- Cache có max entries/max bytes/TTL và eviction?
- Cache có account scope và xóa khi logout?
- Nó giữ **values/IDs** hay giữ Views/Activities?
- Tăng kích thước có bounded sau warm-up không?
- Có test memory pressure/trim callback nếu được nền tảng hỗ trợ?

Một cache sống qua navigation có thể là ý định thiết kế; leak nghiêm trọng hơn nếu nó kéo cả Activity qua lambda.

### 6.7. Ghi GC và timing mà không lạm dụng

Force GC trong debug giúp kiểm chứng **đối tượng đã thật sự unreachable hay chưa**, nhưng không đảm bảo deterministic timing. LeakCanary có cơ chế chờ/kiểm tra riêng; unit tests không nên assert GC ngay trong vài mili-giây. Nếu heap trace có đường strong reachability rõ, đó là bằng chứng giải thích mạnh hơn một ngưỡng thời gian đơn lẻ.

### 6.8. Android OOM traces

~~~text
java.lang.OutOfMemoryError
  at bitmap decode / ByteArray allocation / image transformation
~~~

Thông tin stack cho biết **allocation thất bại ở đâu**, không nhất thiết nguồn giữ memory bắt đầu ở đó. Có thể một Leak giữ 10 Activity, và bitmap decode là “giọt nước tràn ly”; cũng có thể ảnh độ phân giải khổng lồ đơn lẻ là nguyên nhân. Kết hợp **allocation history + heap roots + bitmap dimensions**.

### 6.9. Triệu chứng lag/GC churn

Ngay cả khi chưa OOM, phân bổ liên tục và GC thường xuyên có thể làm rớt frame, animation giật, pin hao. Test memory performance **sau warm-up** và dưới ràng buộc máy mục tiêu; tránh cố giảm tất cả allocations bằng singleton sống mãi, vì có thể biến GC churn thành retention leak.

### 6.10. Heap dump là dữ liệu nhạy cảm

HPROF có thể chứa **access tokens, tên người dùng, địa chỉ, nội dung biên bản, ảnh, key material trong memory**. Chỉ capture trên tài khoản/dữ liệu test, bảo vệ và giới hạn quyền truy cập, không upload lên issue tracker công khai. Không gửi full heap dump từ khách hàng nếu không có quy trình bảo mật/đồng ý phù hợp. Redact sample traces trước khi chia sẻ.

## 7. Android: thiết kế kiểm thử lifecycle và chống hồi quy leak

### 7.1. Kiểm thử cleanup ở lớp nhỏ nhất trước

Nếu một Screen đăng ký với `SyncHub`, phần dễ test nhất là **số đăng ký** và đường cleanup:

~~~kotlin
class CountingSyncHub {
    private val listeners = mutableSetOf<SyncListener>()

    val activeCount: Int
        get() = listeners.size

    fun register(listener: SyncListener) {
        check(listeners.add(listener)) {
            "Already registered"
        }
    }

    fun unregister(listener: SyncListener) {
        check(listeners.remove(listener)) {
            "Registration missing"
        }
    }
}
~~~

Trong test một luồng, helper này giúp phát hiện **register hai lần** hoặc **unregister sai instance**. Nó không bảo đảm thread safety production; test real hub có scheduler/locks riêng nếu callbacks xuyên threads.

### 7.2. Unit test quy tắc đóng tài nguyên

~~~kotlin
class SyncSubscription(
    private val hub: CountingSyncHub,
    private val listener: SyncListener
) : AutoCloseable {
    private var registered = false

    fun start() {
        if (!registered) {
            hub.register(listener)
            registered = true
        }
    }

    override fun close() {
        if (registered) {
            hub.unregister(listener)
            registered = false
        }
    }
}
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class SubscriptionCleanupTest {
    @Test
    fun registrationIsRemovedAndCloseIsIdempotent() {
        val hub = CountingSyncHub()
        val listener = object : SyncListener {
            override fun onSyncChanged(status: String) {}
        }
        val sub = SyncSubscription(hub, listener)

        sub.start()
        sub.start()
        assertEquals(1, hub.activeCount)

        sub.close()
        sub.close()
        assertEquals(0, hub.activeCount)
    }
}
~~~

Test **cleanup contract**, không chứng minh Activity được GC. Nhưng nó chỉ ra lỗi logic tại nguồn, ít flaky hơn assert GC timing.

### 7.3. Android lifecycle instrumented test

~~~text
Given a dedicated test Activity with one SyncHub registration.
Start Activity -> active listener count = 1.
Rotate/recreate -> old owner unregisters,
  new owner registers; count remains 1 (after stable transition).
Finish Activity -> count returns to 0.
Repeat with navigation back stack and transient background.
~~~

Khi kiểm Fragment, đo **view registrations** tại `onDestroyView`, không chờ `onDestroy` của Fragment. Nếu owner được giữ hợp lệ trên navigation back stack, test phải phân biệt giữ ViewModel với giữ view cũ.

### 7.4. Kiểm tra WeakReference có giới hạn

~~~kotlin
fun watchObjectForDebug(target: Any): java.lang.ref.WeakReference<Any> {
    return java.lang.ref.WeakReference(target)
}
~~~

Khi đối tượng không còn owner mạnh, weak reference **có thể** thành null sau GC. Nhưng:

- `weak.get() != null` ngay sau `finish()` không tự chứng minh leak.
- `weak.get() == null` không chứng minh native resource đã đóng.
- Test compiler/JIT/debugger có thể kéo dài thời gian sống local variables.
- Một strong reference từ test fixture có thể giữ object.

Vì vậy dùng weak observation như **bằng chứng phụ** và công cụ heap-root analysis, không assert deadline cứng trừ khi framework có cơ chế rõ.

### 7.5. Mẫu kiểm thử LeakCanary trong nội bộ

~~~text
1. Launch internal test build, with LeakCanary configured.
2. Open detail R-101 and load a bounded image fixture.
3. Pop destination and clear the expected owner.
4. Wait for lifecycle transition/animations.
5. Observe whether old view/Activity is watched as retained.
6. If retained, inspect heap trace and GC root path.
7. Fix owner/unregister path.
8. Repeat identical scenario; compare evidence.
~~~

Không ghi “LeakCanary PASS” nếu mới thấy cảnh báo biến mất một lần mà chưa chạy lại trace; cũng không dùng debug-only object retention làm kết luận về production release.

### 7.6. Kiểm thử Activity rotation nhiều lần

Một ứng dụng có thể giữ Activity cũ qua `ViewModel` vì ViewModel lưu context. Test:

~~~text
Start Activity A0 -> VM V1.
Rotate -> Activity A1, VM V1 retained by owner (expected).
Rotate -> Activity A2, VM V1.
Expected:
  A0 and A1 eligible for collection,
  VM V1 remains until ViewModelStoreOwner cleared,
  no references from V1 to A0/A1 old Views.
~~~

**Không test “ViewModel phải bị deallocate sau rotation”**; đó là sai lifecycle contract. Thay vào đó assert view instances cũ không bị root giữ do ViewModel.

### 7.7. Test asynchronous response tới sau view destruction

~~~text
T0: R-101 view starts request.
T1: user pops R-101; onDestroyView nulls binding.
T2: fake repository releases result.
Expected:
  old view not accessed,
  no "binding is null" crash from stale callback,
  no old listener/subscription remains,
  durable work continues only under its correct owner.
~~~

Control async bằng `CompletableDeferred` hoặc fake gate, không `Thread.sleep`. Nếu callback vẫn cần update retained ViewModel state, điều đó **không đồng nghĩa** được gọi vào old View.

### 7.8. Test resource counts ngoài managed heap

Với CameraX/Camera2, `ImageProxy`, Cursor, FileInputStream, MediaCodec hoặc native clients, ghi **số resource đang mở** sau start/stop. Ví dụ:

~~~text
Open camera preview -> N image buffers allocated.
Close camera -> ImageProxy close called for all acquired frames.
Repeat 10 times -> outstanding images/resources bounded.
~~~

Chỉ GC Java wrapper không chắc đóng file descriptor hay giải phóng GPU buffer đúng thời điểm. Dùng `use`/`try-finally` hoặc API close/invalidate tương ứng.

### 7.9. Performance/memory regression tests

Có thể quan sát:

- Số retained old Activity/Fragment view objects sau N cycles.
- Outstanding listener/observer/coroutine counts.
- Managed and native memory delta sau warm-up theo nhiều runs.
- Image cache max entries/bytes.
- Frame time/GC pause dưới workload lặp.

**Không đặt một threshold MB duy nhất áp cho mọi thiết bị**. Memory allocator, OS, image cache và heap size khác nhau. Chọn target baseline có cùng thiết bị/OS/build, tập trung xu hướng và path giữ objects.

### 7.10. Khi nào xem test là đạt?

Một regression nên có **(a) reproduction cũ, (b) root path hoặc counter sai, (c) patch ownership, (d) test logic không còn giữ sai, (e) device/profile check không còn retained object ở release boundary**. Nếu chỉ refactor code “trông đúng” mà chưa thử sequence lỗi cũ, ghi **FIX IMPLEMENTED, NOT VERIFIED**.

## 8. iOS: ARC, strong/weak/unowned và retain cycle

### 8.1. ARC khác tracing GC

Swift/Objective-C phần lớn dựa trên **Automatic Reference Counting (ARC)** cho reference types. Một instance được giải phóng khi strong reference count xuống 0 (có thể có autorelease/bridging/runtime details). Nếu hai instances giữ strong references lẫn nhau, cả hai có thể không về 0 dù không còn owner ngoài:

~~~mermaid
flowchart LR
    VC["ReportViewController"] -->|"strong"| VM["ReportViewModel"]
    VM -->|"strong closure captures VC"| VC
~~~

**Chu trình mạnh có thể leak dưới ARC**, ngay cả khi không có global singleton. Đây là khác biệt chính với managed JVM GC, nơi isolated cycle không được root giữ có thể thu gom.

### 8.2. `strong`, `weak`, `unowned`

| Loại | Tác động ARC | Dùng khi |
| --- | --- | --- |
| **Strong** | Tăng/duy trì ownership; default cho reference properties. | Owner thật sự quản lý lifetime child. |
| **weak** | Không giữ object; thường optional và tự thành nil khi target deallocated. | Delegate/callback quan sát owner có thể biến mất. |
| **unowned** | Không giữ object; kỳ vọng target luôn còn sống khi truy cập. | Quan hệ với invariant sống lâu rõ ràng, không thích hợp cho async không chắc. |

**`unowned` có thể crash nếu đối tượng đã deallocated và vẫn bị truy cập.** Không dùng `[unowned self]` để “sửa leak” trong network callback/Task có thể tới muộn; `[weak self]` hoặc thiết kế cancellation/lifetime là an toàn hơn khi owner có thể biến mất.

### 8.3. Value types và reference types

`struct`/enum Swift có value semantics, nhưng có thể chứa strong reference đến class instances. Một `@State` value type lớn không tự tạo retain cycle, song một closure trong cấu trúc có thể giữ owner hoặc reference object. Phân tích **đồ thị reference thực**, không cho rằng dùng `struct` loại bỏ mọi rủi ro.

### 8.4. ARC không đồng nghĩa “mọi object giải phóng tức thì”

- Object có strong owner hợp lệ trong navigation stack.
- `autoreleasepool`/Objective-C bridging có thể trì hoãn việc release một số objects.
- Một `Task` đang thực thi hoặc async method đang giữ `self`.
- System animation/transition giữ view controller tạm thời.
- Một third-party framework có cache/observer riêng.

**Đừng assert `deinit` ngay trong `viewDidDisappear`**. Test sau khi controller đã pop/dismiss và không còn owner hợp lệ.

### 8.5. Ví dụ retain cycle đơn giản

~~~swift
final class ReportCoordinator {
    var onClose: (() -> Void)?

    func installCallback() {
        onClose = {
            self.finish()
        }
    }

    func finish() {}
    deinit { print("ReportCoordinator deinit") }
}
~~~

`self.onClose` giữ closure mạnh; closure giữ `self` mạnh, tạo chu trình. Một owner khác release coordinator **không đủ** để nó deinit. Fix:

~~~swift
func installCallback() {
    onClose = { [weak self] in
        self?.finish()
    }
}
~~~

Hoặc remove callback tại lifecycle boundary nếu ownership contract yêu cầu. Không tự đổi mọi closure sang weak: một callback ngắn hạn có thể cần giữ một job owner đúng trong lúc thực hiện; quyết định dựa vào **ai giữ closure và khi nào release**.

### 8.6. Delegate thường nên yếu nếu không sở hữu receiver

~~~swift
protocol SyncListener: AnyObject {
    func didChangeSyncStatus(_ status: String)
}

final class SyncController {
    weak var delegate: (any SyncListener)?
}
~~~

Delegate thường là **kênh thông báo** chứ không thuộc sở hữu lâu dài của controller. `AnyObject` giúp dùng `weak`; `weak var` là optional. Một delegate mạnh có thể hợp lệ nếu đó là explicit ownership, nhưng phải chứng minh không có chu trình.

### 8.7. iOS retained size không đồng nhất RSS

Đồ thị ARC/Objective-C object graph cho thấy reference types, trong khi file buffers, Core Graphics, Metal textures, decoded images, autorelease pools và mapped memory có footprint khác. **Instruments Allocations/Leaks, Memory Graph và process memory pressure** phải được đối chiếu; không xem `deinit` của một wrapper là bằng chứng tất cả native resources đã đóng.

### 8.8. iOS memory-pressure termination

iOS có thể kết thúc process dưới memory pressure, tùy hệ thống/thiết bị/trạng thái app. Khi điều tra, ghi app lifecycle/OS logs, footprint, ảnh/graphics allocations và retention paths. Một sự cố **jetsam** không chỉ định sẵn “retain cycle”; có thể do quá nhiều decoded images/caches dù ownership hợp lệ.

### 8.9. Một retain cycle hợp lệ trong graph có thể vẫn sai nghiệp vụ

Ngay cả khi UI vẫn đang mở, một cycle giữa view controller và timer làm **không thể cleanup sau khi đóng**. Test vòng đời không nên đợi RSS tăng mới kiểm tra: nếu `deinit` không chạy và Memory Graph thấy cycle mạnh sau pop, lỗi đã đủ rõ.

### 8.10. Quy tắc đọc đồ thị ARC

Với mỗi đường:

1. Owner nào đang giữ instance?
2. Reference property hay closure capture nào là strong?
3. Khi nào owner lẽ ra release?
4. Có cycle không, hay chỉ long-lived owner một chiều?
5. Weak hay cancellation/unregister có phá đúng đường gây giữ không?
6. Sửa có làm mất callback/tác vụ cần thiết không?

Không “fix” bằng cách đặt `unowned` trên mọi closure: có thể biến leak thành crash use-after-deallocation.

## 9. Swift closures và retain cycle trong coordinator, view controller và async callback

### 9.1. Escaping closure là điểm phải rà

Các API lưu closure để gọi sau (navigation coordinator, completion handlers, timers, notification blocks, async subscriptions) có thể tạo vòng:

~~~text
ReportViewController
  -> reportCoordinator
  -> onCompletion closure
  -> ReportViewController
~~~

Nếu coordinator tự thuộc về controller, closure phải **không sở hữu controller mạnh** hoặc callback cần được clear khi close. Khi closure là non-escaping và dùng ngay trong cùng stack, không nhất thiết có leak.

### 9.2. Ví dụ controller/closure

~~~swift
final class ReportViewController: UIViewController {
    private let coordinator = ReportCoordinator()

    override func viewDidLoad() {
        super.viewDidLoad()
        coordinator.onClose = { [weak self] in
            self?.navigationController?.popViewController(
                animated: true
            )
        }
    }
}
~~~

`[weak self]` tránh closure strong-hold controller qua coordinator. `navigationController` có thể nil nếu scene đã thay; code cần xử lý flow UX phù hợp. **Không dùng `[unowned self]`** ở callback có thể chạy sau khi view controller bị pop.

### 9.3. Weak capture chưa chắc giải phóng đúng lúc

~~~swift
Task { [weak self] in
    guard let self else { return }
    await self.longRunningStream()
}
~~~

Sau khi `guard let self` unwrap, task **giữ self mạnh** trong thời gian `longRunningStream()` đang chạy. Nếu stream vô hạn, `self` có thể không deinit để hủy Task. Cần quản lý task owner, cancellation hoặc tách stream consumer khỏi `self`:

~~~text
Task owner decides when to cancel.
Cancellation is checked in long-running loop.
Observer is removed on termination.
Screen deallocation does not depend on infinite stream finishing.
~~~

### 9.4. `[weak self]` cho một callback ngắn hạn

~~~swift
someRepository.loadReport(id: reportID) { [weak self] result in
    guard let self else { return }
    self.render(result)
}
~~~

Với callback **ngắn và có giới hạn**, strong unwrap trong callback thường hợp lý. Với **long-lived callback/stream**, cần xem mạnh hơn: capture actor/store dài hạn, cancel subscription và không giữ ViewController qua operations.

### 9.5. Không truyền ViewController làm domain owner

Một repository nên nhận `reportId` và authenticated session context, trả domain model, không giữ ViewController để gọi UI trực tiếp. UI controller có thể đăng ký observer trong thời gian hiển thị; **closure retention path phải được test**. Với account change, callback cần xác thực generation, không render data thuộc user cũ.

### 9.6. Property closure bị quên clear

~~~swift
final class ImageLoader {
    var onImage: ((UIImage) -> Void)?
}
~~~

Nếu ViewController giữ ImageLoader và `onImage` capture ViewController, cycle dễ hình thành. Một số fixes:

- Closure `[weak self]`.
- `onImage = nil` khi owner closes hoặc request completes.
- Loader không giữ callbacks sau terminal state.
- Tránh capture toàn bộ report/large bitmap khi chỉ cần một ID.

Đảm bảo **cleanup được gọi ở cả success, failure và cancel paths**, không chỉ success.

### 9.7. Long-lived singleton observer

Swift singleton giữ closure mạnh tới view controller có thể retain screen dù không có cycle do screen không giữ singleton (global root một chiều). Phải **remove observer** khi screen không cần lắng nghe nữa; weak capture chỉ tránh retain screen, nhưng callback còn tồn tại sẽ tích lũy, tiêu tốn CPU và có thể giữ dữ liệu khác.

### 9.8. `unowned` có chỗ dùng nhưng cần chứng minh

Nếu object A luôn sống ít nhất bằng B do explicit ownership invariant và callback không thể chạy sau A, `unowned` có thể phù hợp. Nhưng network, timers, navigation, Swift concurrency suspension, app background và account switch khiến lifetime **không hiển nhiên**. Ưu tiên weak + cancellation/owner-scoped design cho callbacks UI.

### 9.9. Test deinit với weak witness

~~~swift
import XCTest

final class CoordinatorLifetimeTests: XCTestCase {
    func testCoordinatorReleasedAfterOwnerGoesAway() {
        weak var witness: ReportCoordinator?

        autoreleasepool {
            let coordinator = ReportCoordinator()
            coordinator.installCallback() // must use weak capture
            witness = coordinator
            XCTAssertNotNil(witness)
        }

        XCTAssertNil(witness)
    }
}
~~~

**Giải thích:** Khi `installCallback()` dùng `[weak self]`, không còn strong owner sau block nên witness nil theo ARC (với điều kiện không có owner khác). Test thuần ARC có thể chạy dưới XCTest không cần UI, nhưng không tự chứng minh UIKit navigation/animation hoặc nền tảng iOS đã giải phóng mọi resources. Nếu dùng bản closure capture strong, test này có thể fail vì cycle.

### 9.10. Tránh chỉ log `deinit`

`deinit { print(...) }` giúp quan sát nhưng không tự lập bằng chứng tất cả references đã được giải phóng theo use case thật; một test **assert weak witness**, Memory Graph path và Instruments allocation pattern đáng tin hơn. Trong app production, không log thông tin nhạy cảm từ `deinit` của model/user.

## 10. iOS: Timer, CADisplayLink, NotificationCenter và Combine

### 10.1. Timer có thể giữ target/callback

~~~swift
import Foundation

final class PollingOwner {
    private var timer: Timer?

    func start() {
        stop()
        timer = Timer.scheduledTimer(
            withTimeInterval: 5,
            repeats: true
        ) { [weak self] _ in
            self?.refreshIfNeeded()
        }
    }

    func stop() {
        timer?.invalidate()
        timer = nil
    }

    private func refreshIfNeeded() {}

    deinit { stop() }
}
~~~

Điều quan trọng có hai lớp: **weak capture** để closure không giữ owner, và **invalidate** để timer ngừng chạy khi không còn cần. Nếu chỉ weak self mà không invalidate, timer có thể tiếp tục tick và chiếm tài nguyên sau khi UI đóng. Chỗ `stop()` phải phù hợp lifecycle: nếu màn hình chỉ cần poll khi visible, gọi stop khi rời view, không đợi đến deinit trong mọi trường hợp.

### 10.2. `CADisplayLink` có ownership riêng

`CADisplayLink` thường giữ target mạnh khi dùng target/selector. Nếu view controller giữ display link và display link giữ controller, có nguy cơ retain cycle. Giải pháp gồm:

- Invalidate display link khi không còn animation.
- Dùng proxy owner yếu hoặc một đối tượng render tách biệt với controller.
- Không để display link chạy khi app/screen background không cần thiết.
- Test FPS/native memory và deallocation khi mở/đóng screen.

Đừng dùng một self-retaining proxy sai cách rồi tin `weak` đã giải quyết mọi ownership; cần nhìn reference graph thực.

### 10.3. NotificationCenter block observer token

`NotificationCenter.addObserver(forName:object:queue:using:)` trả về **observer token**. Nếu closure capture `self` mạnh và `self` giữ token, dễ thành cycle:

~~~swift
final class ThemeWatcher {
    private var token: NSObjectProtocol?

    func start() {
        stop()
        token = NotificationCenter.default.addObserver(
            forName: UIApplication.didBecomeActiveNotification,
            object: nil,
            queue: .main
        ) { [weak self] _ in
            self?.refreshThemeDependentResources()
        }
    }

    func stop() {
        if let token {
            NotificationCenter.default.removeObserver(token)
        }
        token = nil
    }

    private func refreshThemeDependentResources() {}
    deinit { stop() }
}
~~~

**Minh họa** cần `import UIKit`; observer may need actor isolation/thread-safe handling theo Swift strict concurrency và closure executor. Nếu muốn quan sát chỉ khi UI visible, `stop()` lúc screen rời scope; không để observer tiếp tục chỉ vì class chưa deallocated. **Selector-based notification observers và block-based tokens có cleanup semantics khác**, phải theo API/version đang dùng.

### 10.4. Combine `sink` và `AnyCancellable`

~~~swift
import Combine

final class SyncViewModel {
    private var cancellables = Set<AnyCancellable>()
    let repository: SyncRepository

    init(repository: SyncRepository) {
        self.repository = repository
    }

    func start() {
        repository.statusPublisher
            .sink { [weak self] status in
                self?.handle(status)
            }
            .store(in: &cancellables)
    }

    func stop() {
        cancellables.removeAll()
    }

    private func handle(_ status: String) {}
}
~~~

`SyncRepository` là dependency placeholder có `statusPublisher`; đây không phải snippet độc lập compile. `AnyCancellable` giữ subscription; subscription giữ sink closure; closure giữ self nếu capture mạnh; self giữ cancellables: **retain cycle**. Capture yếu có thể phá cycle nhưng **không làm stop network/Flow upstream** nếu subscription vẫn còn active — cleanup `cancel`/removeAll đúng owner boundary.

### 10.5. Tránh `start()` nhiều lần tạo subscriptions trùng

Nếu `start` được gọi mỗi `onAppear` mà không stop, số subscribers tăng. Có thể:

- Guard `started` state.
- Stop trước khi start lại.
- Tạo subscription ở một owner rõ và cancel đúng thời điểm.
- Test event `SyncChanged` chỉ xử lý một lần sau 20 appear/disappear cycles.

**Một subscriber bị retain dù owner vẫn tồn tại** là vấn đề khi product chỉ cần foreground observation; cần xác định đúng desired lifetime.

### 10.6. `assign(to:on:)` và ownership

Combine operators có thể giữ recipient object theo semantics riêng. Đừng giả mọi binding tự quản lý weak references. Khi dùng `assign(to:on:)`, test reference graph nếu subscriber lifetime gắn self và recipient cũng là self; cân nhắc subscriber với weak capture hoặc property binding theo API version/policy thích hợp.

### 10.7. KVO/delegates/Notification tokens

Với KVO observation tokens, delegate callbacks, event buses và animation observers:

~~~text
Register / subscribe / schedule
          |
       token held
          |
Owner lifecycle ends
          |
Cancel / invalidate / remove observer
          |
No callbacks after close; no retained owner
~~~

Đừng giải quyết bằng `token = nil` nếu chỉ bỏ local strong reference mà provider **vẫn giữ registration**; đọc đúng API cleanup contract.

### 10.8. NotificationCenter selector observers

Một số phiên bản nền tảng có cơ chế tự loại bỏ stale observer registrations đối với selector-style observer, nhưng block observer tokens phải được quản lý theo semantics của API. **Không áp quy tắc tự cleanup của selector observer sang block observer**. Test explicit removal để giữ callback-count ổn định và tránh xử lý sự kiện không còn liên quan.

### 10.9. Timer trong SwiftUI

Một `Timer.publish(...).autoconnect()` trong SwiftUI có thể có connection/subscription dựa trên view lifecycle, nhưng nếu được giữ trong state store dài hạn hoặc `onReceive` làm domain mutation mỗi lần view xuất hiện, có thể tạo work không đúng. Thường dùng `.task(id:)`/structured async observation với cancellation phù hợp; test app background/scene disappear và view identity.

### 10.10. Không mặc định timer là lựa chọn tốt

Đồng bộ biên bản, lấy trạng thái định kỳ và background upload thường nên được trigger bằng **repository events, push notifications, work scheduling hoặc user action** tùy yêu cầu, thay vì timer mãi mỗi 5 giây. Dù timer không leak object, nó vẫn có thể gây **battery/network leak** về mặt tài nguyên.

## 11. Swift concurrency: Task, AsyncSequence, cancellation và đối tượng sống lâu

### 11.1. Swift Task cũng có ownership

`Task { ... }` giữ các captures cần để thực thi. Task có thể tiếp tục sau khi view biến mất nếu không gắn lifecycle/cancel handle đúng. Một `@MainActor` store cập nhật UI đúng thread **không tự bảo đảm** store được giải phóng khi screen pop.

~~~text
SwiftUI screen appears -> starts async observation task.
Screen disappears -> must cancel if observation is screen-scoped.
Task is awaiting an infinite AsyncSequence.
If task strongly owns store, store may never deinit.
~~~

### 11.2. Lưu task handle và cancel rõ

~~~swift
import Foundation

@MainActor
final class SyncObserver {
    private var task: Task<Void, Never>?
    private let source: any SyncEvents

    init(source: any SyncEvents) {
        self.source = source
    }

    func start() {
        stop()
        let source = self.source
        task = Task { [weak self] in
            for await status in source.events() {
                guard !Task.isCancelled else { break }
                self?.handle(status)
            }
        }
    }

    func stop() {
        task?.cancel()
        task = nil
    }

    private func handle(_ status: String) {}

    deinit { task?.cancel() }
}
~~~

`SyncEvents` là **protocol placeholder**, giả định `events() -> AsyncStream<String>` hoặc async sequence có semantics phù hợp; đoạn chưa phải file build hoàn chỉnh. Task capture `self` yếu, còn `source` là dependency sống đúng scope; cancellation phải được upstream tôn trọng. Nếu `events()` không kết thúc khi cancel hoặc giữ observer khác chưa cleanup, còn cần **AsyncStream termination handler**/unregister.

### 11.3. `AsyncStream.onTermination` cho subscriptions

~~~swift
func makeEvents(hub: SyncHub) -> AsyncStream<String> {
    AsyncStream { continuation in
        let token = hub.subscribe { status in
            continuation.yield(status)
        }
        continuation.onTermination = { _ in
            hub.unsubscribe(token)
        }
    }
}
~~~

`SyncHub` và `token` là **API giả định**; thực tế phải bảo đảm Sendable, thread safety, closure lifetime và event queue phù hợp. Mấu chốt: **khi async sequence consumer hủy/terminate, unsubscribe đúng token**. Nếu stream luôn sống và continuation/onTermination giữ hub, phân tích graph để tránh loop không cần thiết.

### 11.4. `[weak self]` trước await cần suy nghĩ

~~~swift
Task { [weak self] in
    guard let self else { return }
    await self.observeForever()
}
~~~

Ở đây `self` được giữ mạnh **trong suốt await observeForever**; nếu nó vô hạn, deinit không chạy để cancel. Đúng hơn là thiết kế **task owner có explicit stop** hoặc không cần giữ self trong long await:

~~~text
Acquire source/reference needed for suspension.
await next event without holding screen owner if feasible.
After await, check Task cancellation and weak owner.
Process event on appropriate actor.
~~~

Không biến tất cả references thành weak vì một long-lived operation có owner hợp lệ có thể cần tồn tại; trách nhiệm là xác định scope và điểm kết thúc.

### 11.5. `.task(id:)` trong SwiftUI

~~~swift
struct ReportView: View {
    let reportID: String
    let loader: any ReportLoading

    var body: some View {
        Text(reportID)
            .task(id: reportID) {
                do {
                    _ = try await loader.load(reportID)
                } catch is CancellationError {
                    return
                } catch {
                    // Map error to UI state in a real implementation.
                }
            }
    }
}
~~~

`ReportLoading` là placeholder. `.task(id:)` gắn task với view lifecycle/identity và có cancellation khi view mất/ID đổi theo SwiftUI semantics. **Cancellation cooperative**, không tự rollback server side effect. Với UI update, cần state holder và identity guard để bỏ response stale.

### 11.6. Structured concurrency và unstructured tasks

`async let`, task groups và parent-child structured tasks giúp quản lý lifetime trong phạm vi async function. `Task { ... }` tạo unstructured task có ownership cần xem xét; detached tasks còn tách khỏi actor/task context ở nhiều khía cạnh. Không dùng `Task.detached` để né lifecycle cancellation khi thực chất phải dùng durable background service/repository.

### 11.7. Actor isolation không thay release

`@MainActor` làm UI-facing state updates được serialize trên main actor; một actor store singleton vẫn có thể giữ objects cũ. Kiểm retain cycle khi Combine/closure trong MainActor object, và kiểm task cancellation khi scene bị dismiss. **Data race-free không có nghĩa memory leak-free**.

### 11.8. UI đã rời nhưng backend job phải tiếp tục

Upload ảnh trong FieldNotes có thể cần tồn tại sau khi editor đóng. Thiết kế:

~~~text
Editor view:
  owns preview image, transient UI observer;
  on dismiss -> release view resources.

Repository/outbox:
  owns persistent upload operation by ID/owner;
  may continue via platform background mechanisms;
  does not retain editor ViewController/SwiftUI View.
~~~

Một fix hủy mọi Task khi screen đóng có thể làm **mất dữ liệu cần đồng bộ**. Phải tách **đối tượng giữ UI** khỏi **công việc domain cần bền**.

### 11.9. Swift async cancellation test

Test scenario:

~~~text
T0: create screen owner, start AsyncSequence observation.
T1: fake source emits event E1 -> exactly one UI update.
T2: stop/dismiss screen, cancel Task.
T3: fake source emits event E2.
Expected:
  no UI callback after T2;
  observer registration removed;
  weak screen witness released after its real owner drops;
  durable outbox (if any) unchanged by UI cleanup.
~~~

Không dùng `Task.sleep(1000)` đoán completion. Dùng actor gate, cancellation expectation và observer-count test. Nếu AsyncSequence không hỗ trợ cancellation, fake phải tái hiện thực tế đó, không “giúp” code tự cleanup.

### 11.10. Swift strict concurrency/toolchain

Các ví dụ `AsyncSequence`, `Task`, `Sendable`, `@MainActor` chịu ảnh hưởng của Swift compiler mode/toolchain. Không bỏ qua warnings bằng `@unchecked Sendable` tùy tiện; thiết kế type isolation và đồng bộ ownership đúng. Code trong bài là kiến trúc mẫu, **chưa được build/test**.

## 12. iOS UIKit/SwiftUI: vòng đời view controller, scene và state holder

### 12.1. `viewDidDisappear` không đồng nghĩa `deinit`

UIKit view controller có thể tạm biến mất khi:

- Push một màn hình mới lên navigation stack.
- Trình bày một full-screen modal.
- Chuyển tab/scene window.
- App background hoặc bị che bởi interface khác.

Nếu view controller vẫn thuộc navigation/presentation hierarchy, nó có thể được giữ **hợp lệ**. Chỉ kỳ vọng `deinit` sau **pop/dismiss và owner thật sự nhả controller**, không sau bất kỳ `viewDidDisappear`.

### 12.2. Dùng weak witness kiểm lifetime đúng thời điểm

~~~swift
weak var closedDetail: UIViewController?

// After pushing a detail controller:
closedDetail = detailController

// After POP with navigation transition completed:
// Drop all strong refs from test/local owner.
// Then inspect closedDetail / Memory Graph.
~~~

Mẫu là pseudocode cho test; nếu test vẫn giữ `let detailController` sống trong scope thì weak witness không nil. Ngoài ra UINavigationController có thể giữ controller trong **transition animation** tới khi hoàn tất. Chọn điểm assert rõ, không dùng sleep tùy hứng.

### 12.3. Navigation coordinator giữ controllers

Một coordinator có mảng `childCoordinators` hoặc property `currentDetail` có thể giữ ViewController dù đã pop. Nếu coordinator không loại child khi flow kết thúc, heap graph cho đường:

~~~text
AppCoordinator (long-lived)
  -> childCoordinators
      -> ReportCoordinator
          -> ReportViewController (already popped)
~~~

Đây là **retention một chiều** dù không có cycle. Fix ownership: remove child coordinator khi flow complete, release callbacks, detach observers. `[weak self]` trong một closure **không sửa** trường hợp coordinator vẫn có strong property giữ controller.

### 12.4. UIView và CA layer resources

Một controller được giải phóng không đảm bảo tất cả external/native resources đã đóng nếu:

- Custom `CALayer` animation hoặc `CADisplayLink` còn active.
- `AVCaptureSession`/camera pipeline vẫn giữ buffers.
- `WKWebView`/Map/Metal resources có owner riêng.
- File/image decoding buffers còn trong cache.
- `URLSession` delegate/session đang giữ các objects theo API contract.

Kiểm `stopRunning`, `invalidate`, `cancel`, `close` hoặc owner release theo framework, không dùng `view = nil` tùy tiện để “xóa leak”.

### 12.5. SwiftUI `@StateObject` và `@ObservedObject`

`@StateObject` thường biểu diễn object **được view identity sở hữu**, `@ObservedObject` quan sát object do nơi khác sở hữu. Nếu `@StateObject` được đặt ở root scene và giữ `ReportStore` theo account, có thể tồn tại qua nhiều child screens; đó không hẳn leak. Nhưng nếu store giữ mạnh `UIViewController` hoặc closure của old editor sau logout, scope sai.

~~~text
Scene root owns SessionStore (intended scene lifetime).
Report detail owns ReportEditorStore (detail identity).
Repository owns durable report data (session/app policy).
Detail disappears and is removed -> editor observers/tasks release.
Scene remains -> SessionStore can remain.
~~~

### 12.6. SwiftUI `.onDisappear` không luôn là “delete object”

Một SwiftUI view có thể `onDisappear` khi UI chuyển trang, sheet che hoặc view hierarchy được điều chỉnh. Nếu task cần chạy khi view visible, teardown ở `.onDisappear` có thể phù hợp; nếu job cần sống qua tạm mất focus, phải tách owner. Đừng đặt business transaction trong `onDisappear` rồi mong callback không lặp khi view reappears.

### 12.7. SwiftUI view identity/conditional branches

~~~swift
if isCompact {
    CompactEditor(store: editorStore)
} else {
    ExpandedEditor(store: editorStore)
}
~~~

Đặt `editorStore` ở owner ổn định giúp giữ draft qua thay đổi size class. Nếu mỗi branch tự tạo Store và subscribe listener, resize có thể tạo hàng loạt observers. Test `compact → expanded → compact` và số observers **về mức hợp lệ** sau mỗi transition.

### 12.8. Combine + SwiftUI double subscription

`onReceive` của View, `sink` của store, và repository observer có thể cùng theo dõi một nguồn. Nếu mỗi layer lại tự tạo subscription trên `onAppear`, callback có thể lặp. Xác định owner của mỗi subscription, **tránh hai subscribers cùng thực hiện một domain mutation**. UI có thể nhận state qua một publisher; repository làm synchronization.

### 12.9. Multi-scene iPad

Nếu app hỗ trợ nhiều windows, mỗi scene có view tree/navigation/selection riêng. App-wide singleton có thể giữ scene S1 controller sau khi S1 đóng, hoặc gửi UI event của S1 sang S2. Test:

~~~text
Open scene S1 detail R-101 -> one S1 observer.
Open scene S2 list -> separate S2 observer.
Close S1 window -> release S1 observer/controller.
S2 remains functional; app-wide repository remains.
~~~

**Một scene bị background không nhất thiết deallocated**, còn scene được đóng/owner destroyed cần kiểm theo lifecycle thực.

### 12.10. Test iOS ownership không nên quá mạnh

Nếu cố assert mọi `ObservableObject` deinit ngay sau `onDisappear`, test có thể sai design. Chỉ assert khi **owner contract được định nghĩa**: pop detail, clear navigation state, release external references, cancel observers. Ngược lại, process-wide cache không nên giữ view/controller chỉ để giữ dữ liệu.

## 13. Xcode Memory Graph Debugger và Instruments Leaks/Allocations

### 13.1. Hai công cụ giải quyết câu hỏi khác nhau

| Công cụ | Trả lời tốt nhất | Giới hạn |
| --- | --- | --- |
| **Xcode Memory Graph Debugger** | Instance nào còn sống, strong references và cycles? | Một snapshot, có thể bị debugger ảnh hưởng timing/retention. |
| **Instruments Leaks** | Có allocations không còn đường sở hữu hợp lệ hoặc không được release? | Không phát hiện mọi retain cycle vì objects trong cycle vẫn được ARC coi còn sở hữu. |
| **Instruments Allocations** | Allocation history/live bytes, object lifetimes và patterns qua hành động? | Cần scenario repeat/baseline, memory caching có thể hợp lệ. |
| **VM Tracker / memory metrics (tùy platform/tool)** | Virtual memory, native/graphics footprint tăng ở đâu? | Không luôn chỉ ra Swift reference owner. |
| **XCTest deinit/weak tests** | Một owner nhỏ có được giải phóng sau release boundary? | Không chứng minh native resources hay UI lifecycle OS. |

**Một lần Instruments Leaks không thấy leak không có nghĩa không có retain cycle.** Combine **Memory Graph + Allocations + kịch bản vòng đời**.

### 13.2. Quy trình Memory Graph

~~~text
1. Start app with synthetic account/data and known device/OS.
2. Warm up list/detail once to allow legitimate caches.
3. Open detail R-101, enable sync observation/image.
4. Pop/dismiss detail and wait for transition completion.
5. Inspect memory graph after expected owner release.
6. Find ReportViewController / ReportEditorStore instances.
7. Follow strong references backward to owners/closures.
8. Hypothesize which edge is invalid after pop.
9. Fix and reproduce identical steps.
10. Confirm release and no missing feature behavior.
~~~

Với SwiftUI, class names/view hierarchy có thể khó đọc do framework wrappers; tìm **custom state holders, delegates, coordinators, closure contexts**, không chỉ tìm SwiftUI value view.

### 13.3. Một graph giả

~~~text
Root scene / AppCoordinator
 -> ReportCoordinator
 -> AnyCancellable set
 -> Sink subscriber
 -> Closure context [strong self]
 -> ReportCoordinator
~~~

Đây là **giả thuyết minh họa**, không phải snapshot Instruments thật. Cạnh `closure -> ReportCoordinator` nên chuyển weak hoặc subscription phải được cancel; đồng thời phải xác định vì sao coordinator vẫn có owner.

### 13.4. Instruments Allocations sau 20 cycles

Một biểu mẫu evidence:

~~~text
Baseline after warm-up:
  Live ReportEditorStore count: 0
  Live ReportViewController count: 0

Open/close detail 20 times:
  Expected post-close: 0 editor stores, 0 popped controllers
  Actual test run: [must be measured]
  Image cache: bounded by configured policy
  Native buffers: measured separately
~~~

Không tự điền Actual từ Expected. Nếu Allocations cho thấy 20 controllers sống sau pop, kiểm graph. Nếu chỉ còn 1 object do debugger/session reference, phân tích đúng owner.

### 13.5. Leaks instrument không phải công cụ duy nhất

Leaks instrument chủ yếu phát hiện một số allocations bị mất khả năng release; retain cycle **còn strong references** có thể không được báo theo kiểu “leak” vì runtime vẫn thấy objects reachable. Memory Graph có thể giúp thấy cycle; Allocations cho thấy count tăng qua navigation.

### 13.6. Instruments với native images

AVFoundation/Core Image/UIKit/Metal có thể cấp phát buffers/graphics ngoài Swift objects. Khi RAM tăng lúc xem ảnh:

- Resize/decode ảnh theo kích thước hiển thị, không giữ full-resolution vô hạn.
- Giới hạn image cache theo bytes/entries.
- Kiểm resource/decoder/texture release contract.
- Kiểm camera capture buffer lifecycle và frame backpressure.
- Đo memory loại native/graphics, không chỉ `deinit` của Swift wrapper.

### 13.7. Đừng gọi debugger retention là bug ngay

Xcode debugger, breakpoints, Instruments sampling, autoreleasepool và outstanding async tasks có thể kéo dài lifetime. Test production-like release builds nếu cần xác nhận performance/footprint, nhưng **không tắt mọi chẩn đoán** vì công cụ có thể ảnh hưởng; cần đối chiếu các nguồn bằng chứng.

### 13.8. Jetsam/logs và dữ liệu hệ thống

Khi iOS app bị hệ thống kill dưới memory pressure, lấy thông tin OS diagnostic phù hợp với test device, build và thời điểm. Một process kill cũng có thể có nguyên nhân khác; không kết luận leak từ thông báo “app terminated” không xác minh. Lưu crash/diagnostic dữ liệu test theo chính sách bảo mật.

### 13.9. Tối ưu sau khi đã tìm đúng owner

Sửa leak path trước, sau đó nếu footprint vẫn lớn:

1. Đo image decode sizes/cache policy.
2. Tìm object allocation hotspots.
3. Kiểm lifecycle của background tasks.
4. Kiểm autoreleasepool với vòng xử lý nhiều ảnh theo hướng dẫn framework.
5. Đo lại cùng workload và thiết bị.

Không đặt `autoreleasepool` làm “thuốc chữa” closure retain cycle; nó không phá strong reference graph.

### 13.10. Bảo mật memory snapshots

Memory Graph/Instruments traces có thể chứa names, token strings, attachments hoặc addresses của người dùng. Dùng account/test fixtures, hạn chế retention và người xem; chia sẻ **sanitized path + class names + counts** thay vì full snapshot khi không cần. Không đưa binary memory dump vào ticket công khai.

## 14. iOS XCTest: deallocation, subscription và task cancellation

### 14.1. Deallocation test đơn vị khi ownership đơn giản

Với `ReportCoordinator` không còn owner ngoài, test:

~~~swift
import XCTest

final class LifetimeUnitTests: XCTestCase {
    func testCoordinatorDoesNotRetainItself() {
        weak var witness: ReportCoordinator?

        autoreleasepool {
            let coordinator = ReportCoordinator()
            coordinator.installCallback() // weak capture
            witness = coordinator
            XCTAssertNotNil(witness)
        }
        XCTAssertNil(witness)
    }
}
~~~

**Chỉ là một ví dụ XCTest**: dùng implementation đã sửa closure `[weak self]`; test sẽ giúp phát hiện nếu implementation đổi lại strong capture. Không khẳng định UIKit navigation graph đã giải phóng đúng chỉ dựa vào một class thuần.

### 14.2. Test observer count với fake provider

Một fake Notification/Sync provider lưu registrations:

~~~swift
final class FakeSyncHub {
    private var observers: [UUID: (String) -> Void] = [:]

    var observerCount: Int { observers.count }

    func subscribe(_ listener: @escaping (String) -> Void) -> UUID {
        let id = UUID()
        observers[id] = listener
        return id
    }

    func unsubscribe(_ id: UUID) {
        observers.removeValue(forKey: id)
    }

    func emit(_ status: String) {
        for listener in observers.values {
            listener(status)
        }
    }
}
~~~

`UUID` cần `import Foundation`. Fake này dành cho test **một executor/thread**; không dùng nguyên trạng làm production thread-safe event bus. Nó cho phép kiểm:

~~~text
start -> observerCount = 1
start again -> still 1, by product policy
stop -> observerCount = 0
emit after stop -> callback count unchanged
~~~

### 14.3. Kiểm tra callback không chạy sau dismiss

Tạo `FakeSyncHub`, một `ReportStore` đăng ký khi screen active và hủy khi close. Assert callback count trước/sau và weak witness. Nếu fake tự xóa subscription khi emit, test có thể bỏ qua lỗi `stop()` của store; fake nên **giữ tới khi owner unregister**, tái hiện nguy cơ thật.

### 14.4. Test cancellation của AsyncStream

~~~text
Setup:
  fake AsyncStream with onTermination recording cancellation.
  screen-scoped Task begins consuming.
Action:
  simulate screen owner stop/dismiss.
Expected:
  task canceled;
  onTermination invoked;
  source observer removed;
  later emit does not update UI.
~~~

Dùng `XCTestExpectation`/checked continuation hoặc controlled gate để chờ **termination observed**, không `sleep`. Một no-op fake luôn kết thúc ngay không đủ để kiểm long-running stream.

### 14.5. `deinit` không thể dùng làm nơi cleanup duy nhất nếu cycle giữ object

Nếu một ViewModel có `AnyCancellable` cycle mạnh, `deinit` **không chạy**, nên `deinit { cancellables.removeAll() }` không phá được cycle ban đầu. Cần **weak capture** hoặc explicit `stop` được gọi bởi owner thật sự. Đây là bẫy thường thấy:

~~~text
Cycle prevents deinit.
Cleanup is only in deinit.
=> Cleanup never runs.
~~~

### 14.6. Test memory không nên chờ deadline tùy hứng

Với ARC objects thuần, weak witness sau autoreleasepool thường deterministic nếu không có owner khác. Với UIKit navigation, animation/async tasks, cần chờ **transition completion/owner release** bằng mechanism cụ thể. Không lấy một timeout ngắn ngẫu nhiên làm chứng nhận “memory leak”; kết quả phải gắn với expected owner state.

### 14.7. Kiểm tra Combine subscriber lặp

Nếu `onAppear` tạo một `sink` mới nhưng không cancel, mỗi status event được xử lý nhiều lần. Test:

~~~text
Appear 1 -> subscriber count 1.
Disappear -> count 0 (if screen-scoped).
Appear 2 -> count 1, not 2.
After 20 cycles -> count returns 0.
Emit once -> no duplicate analytics/save.
~~~

Nếu một subscription intended scene-lifetime, expected counts sẽ khác; ghi **owner contract** trong case.

### 14.8. View controller lifecycle test

XCUITest có thể xác minh UI navigation, nhưng **không dễ trực tiếp assert class deinit** từ process ngoài. Dùng test/internal instrumentation, Memory Graph, Instruments hoặc app-side counters trong test build. Kết hợp UI automation để tái hiện navigation và memory tooling để quan sát ownership.

### 14.9. Test mixed UIKit/SwiftUI

Khi `UIHostingController` bị pop, kiểm `ObservableObject` và subscriptions của hosted screen có release theo owner, không bị AppCoordinator giữ. Đừng nhầm SwiftUI value view được tái tạo với reference view model deinit; hai lifecycle khác nhau.

### 14.10. Báo cáo đúng phạm vi

~~~text
XCTEST_ARC: weak Coordinator witness nil = PASS
COMBINE: subscriber count after close = PASS
UI_NAVIGATION: pop/dismiss observed = PASS
MEMORY_GRAPH: not captured = NOT RUN
NATIVE_GRAPHICS: not measured = NOT RUN
~~~

**Không kết luận “iOS no memory leaks”** chỉ vì XCTEST_ARC PASS. Các tầng native/scene/async cần evidence tương ứng.

## 15. Native resources, cache, Flutter, React Native và Kotlin Multiplatform

### 15.1. Memory leak có thể xảy ra ngoài heap của ngôn ngữ chính

| Tầng | Nguồn giữ thường gặp | Công cụ/đường kiểm tra |
| --- | --- | --- |
| Android Java/Kotlin | Static context, Fragment view, coroutine listener. | LeakCanary, heap dumps, Studio Profiler. |
| Android C++/JNI | `malloc/new`, JNI global ref, native image buffers. | Native memory profiling, code/resource audits. |
| iOS Swift/Obj-C | Closure, delegate, Timer, Combine, coordinator. | Xcode Memory Graph, Instruments Allocations/Leaks. |
| iOS CoreGraphics/Metal/AV | Pixel buffers, textures, decoder, capture session. | Native/graphics footprint & resource tracking. |
| Flutter Dart | StreamSubscription, Timer, AnimationController, widget-owned objects. | Dart/Flutter DevTools Memory + native platform checks. |
| React Native | JS closures/listeners, native bridge subscriptions/images. | JS heap tools plus Android/iOS native profilers. |
| KMP/shared logic | Long-lived shared repository, coroutines, Swift bridge wrappers. | Common tests + platform-specific graph analysis. |

**Một công cụ chuyên managed heap không thể kết luận mọi native buffer đều được release.**

### 15.2. C++/JNI: phải gọi release đúng cặp

~~~cpp
// Illustrative RAII principle; does not include JNI method signatures.
class NativeBufferOwner {
public:
    explicit NativeBufferOwner(size_t bytes)
        : data_(new unsigned char[bytes]) {}

    ~NativeBufferOwner() {
        delete[] data_;
    }

    NativeBufferOwner(const NativeBufferOwner&) = delete;
    NativeBufferOwner& operator=(const NativeBufferOwner&) = delete;

private:
    unsigned char* data_;
};
~~~

Trong production, ưu tiên `std::vector`, `std::unique_ptr` hoặc library resource wrappers thay manual `new[]/delete[]`; ví dụ chỉ minh họa ownership. JNI global refs phải `DeleteGlobalRef` đúng thời điểm, native codecs/cursors/file descriptors cần close theo API. **Java GC không tự biết logic release của mọi native allocations**.

### 15.3. Cache không bị coi leak nếu bounded và đúng owner

Một image cache hợp lệ cần:

- Maximum bytes/entries.
- Eviction/LRU hoặc policy phù hợp workload.
- Reuse/downsample image theo kích thước hiển thị.
- Phân vùng theo account/tenant khi chứa ảnh nhạy cảm.
- Cleanup/clear khi logout theo privacy policy.
- Quan sát footprint sau nhiều lần mở/đóng, không tăng vô hạn.

Đừng giải phóng cache sau **mỗi recomposition** để “giảm memory leak”: có thể gây decode lại, frame drop và pin hao. Cũng đừng giữ full-resolution camera images mãi để tránh decode.

### 15.4. Flutter: StatefulWidget và disposables

~~~dart
class ReportEditorState extends State<ReportEditor> {
  final titleController = TextEditingController();
  final focusNode = FocusNode();
  StreamSubscription<String>? subscription;

  @override
  void initState() {
    super.initState();
    subscription = widget.repository.statusStream.listen((status) {
      if (!mounted) return;
      setState(() {/* update view state safely */});
    });
  }

  @override
  void dispose() {
    subscription?.cancel();
    titleController.dispose();
    focusNode.dispose();
    super.dispose();
  }
}
~~~

`ReportEditor` và `repository` là placeholders; imports Flutter/Dart stream cần có trong app thực. `mounted` guard ngăn một số lỗi UI update sau dispose nhưng **không thay `subscription.cancel()`**. Với AnimationController, ScrollController, Timer, ChangeNotifier và custom StreamController, kiểm disposals/close theo ownership.

### 15.5. Flutter DevTools memory profiling

DevTools Memory có thể giúp quan sát heap/class instances/diff theo phiên bản công cụ; heap Dart không phản ánh mọi GPU/native plugin memory. Test `push editor → pop → GC observation → repeat`; kiểm retained `State`, `ChangeNotifier`, `TextEditingController`, `AnimationController`. Plugin camera/map vẫn cần Android/iOS profiler.

### 15.6. React Native: `useEffect` cleanup

~~~tsx
import { useEffect } from "react";
import { AppState } from "react-native";

function useAppLifecycle(onActive: () => void) {
  useEffect(() => {
    const subscription = AppState.addEventListener(
      "change",
      (state) => {
        if (state === "active") onActive();
      }
    );
    return () => subscription.remove();
  }, [onActive]);
}
~~~

**Minh họa**: nếu `onActive` đổi identity trên mỗi render, effect có thể unsubscribe/resubscribe nhiều lần; dùng stable callback khi cần. Không giả React Strict Mode/development effect behavior tương đương production. Lỗi thường gặp là không cleanup JS event emitter, timers, request loops, native-module subscriptions hoặc giữ closure chứa navigation screen cũ.

### 15.7. React Native có hai tầng memory

JS heap có thể ổn định nhưng native `UIImage`/Bitmap/image decoder hoặc bridge event subscription vẫn leak. Ngược lại, JS closure giữ lớn một list/response nhưng native profiler không thấy retained controller. Cần:

~~~text
JS side: component/effect/listener ownership.
Bridge: subscriptions and native module lifecycle.
Android side: Activity/Fragment/bitmap/GC roots.
iOS side: ARC closure/delegate/UIImage/Metal memory.
~~~

### 15.8. KMP: shared object graph và Swift bridge

KMP common repository có thể sống dài và xuất Flow/callback sang iOS; Swift wrapper/subscription có thể giữ view controller hoặc store. Kiểm:

- Kotlin flow subscriptions cancellation khi Swift owner đóng.
- Main actor/thread hops không giữ strong UI object.
- Long-lived `CoroutineScope` của shared repository có owner/close contract.
- Swift Combine/AsyncSequence adapter có termination/cancel path.
- iOS ARC graph và Kotlin/Native runtime behavior theo toolchain hiện tại.

**Common Kotlin tests PASS không chứng minh iOS Swift closure graph không có cycle**; cần platform test.

### 15.9. WebView, map, camera và multimedia

Những component nặng có lifetime khác view text thường:

- WebView/WKWebView: delegates, navigation observers, JS bridge handlers, web process resources.
- Camera: session, image proxies, capture buffers, surfaces.
- Maps: render layers, location observers, markers/annotation image caches.
- Video/Audio: players, decoders, display links, audio session.
- Machine learning/on-device inference: model tensors, GPU/native contexts.

Dọn resource theo **documented API ownership**, không gọi `destroy()`/close ngẫu nhiên khi object vẫn cần; test correct foreground/background/permission-denied lifecycle.

### 15.10. Bài học chọn native hay đa nền tảng

Framework giúp chia sẻ business logic không thay việc phân tích ownership. Khi chọn công nghệ, cân nhắc khả năng nhóm **đọc trace của cả hai runtime**, test plugin/native lifecycle, quản lý memory pressure của ảnh/camera và chứng minh cleanup sau navigation. Một UI demo chạy được không cho biết leak behavior trong 50 lần mở/đóng màn hình.

## 16. Phương pháp chẩn đoán chuẩn: từ triệu chứng đến bằng chứng

### 16.1. Mở một incident có thể tái hiện

Không mở bug chỉ với “RAM tăng”. Viết:

~~~text
Symptom:
  FieldNotes becomes slow after repeated report-detail visits.

Environment:
  Android API/device OR iOS version/device (not mixed).
  App build/commit, debug/release, diagnostics tools versions.

Scenario:
  synthetic account A, R-101 image fixture.
  list -> detail -> back, repeat N times.

Expected:
  detail view released after pop;
  cache and repository remain within defined bounds.

Actual:
  [measured object counts, graph path, memory profile].
~~~

**N là tham số của test**, chẳng hạn 20 hoặc 30, không ngưỡng universal. Lặp cùng thao tác và cùng input để phân biệt lỗi có hệ thống với biến động runtime.

### 16.2. Đo baseline/warm-up/cycles tách biệt

~~~text
Cold start -> initial heap/process footprint
Warm-up cycles -> caches/JIT/fonts/images settle
Baseline A -> after expected cleanup
Cycle batch 1 (e.g., 10) -> snapshot B
Cycle batch 2 (e.g., 10) -> snapshot C
Compare:
  retained old owner instances
  GC roots / ARC references
  native buffer count
  bytes and trend
~~~

Không lấy cold-start RSS và post-20 RSS làm chứng cứ duy nhất. Cache/JIT/allocator có thể tăng rồi plateau. Khi cache có policy bounded, cần xem sau **lặp thêm** hoặc memory pressure behavior.

### 16.3. Ưu tiên tìm đường sở hữu thay vì đổi threshold

Một trace có đường rõ:

~~~text
Application singleton -> UI listener -> destroyed Activity
~~~

mạnh hơn “PSS tăng 12 MB”. Kế hoạch sửa là **unregister/scope listener**, không đặt “kill app khi PSS > threshold”. Với ARC, tìm strong cycle; với native buffer, tìm thiếu close/owner.

### 16.4. Phân biệt hai loại nghiệm thu

1. **Functional lifecycle invariant:** không còn listener cũ, callback không còn chạy, View/Controller đã đến đúng release boundary.
2. **Memory/resource invariant:** object không còn retained path trái policy, cache bounded, native resources đóng, memory trend không tăng không giới hạn dưới workload đã xác định.

Đạt 1 chưa chắc đạt 2; ví dụ listener unregister đúng nhưng image decoder cache vẫn không bounded. Đạt 2 trong một run cũng chưa chứng minh callback logic không trùng.

### 16.5. Một bảng điều tra nguyên nhân

| Hiện tượng | Giả thuyết | Bằng chứng nên thu |
| --- | --- | --- |
| 20 Activities cũ retained | Global listener Context. | LeakCanary GC root, register/unregister counts. |
| Fragment Views tăng sau pop | Binding/adapter giữ view. | onDestroyView path, heap graph, View counts. |
| RAM tăng khi xem ảnh | Decoded bitmaps/cache không bounded. | Image dimensions/cache bytes/native footprint. |
| iOS controller không deinit | Closure/Combine cycle hoặc coordinator owner. | Xcode Memory Graph strong edges. |
| Timer callbacks tăng mỗi lần mở | Timers/observers chưa cancel. | Subscriber count, sample event count. |
| Flutter editor còn sống | Controller/subscription chưa dispose. | DevTools heap diff, Widget lifecycle log. |
| RN app native memory tăng | Native image/plugin resource. | Native Android/iOS profiling, bridge owner. |

### 16.6. Negative control và positive control

Để chứng minh công cụ có thể bắt leak, trong **test-only fixture** có thể:

- Negative control: view đăng ký rồi unregister đúng → count trở lại baseline.
- Positive control: cố ý không unregister trên một test object nhỏ → observer count tăng hoặc watcher retained, sau đó cleanup trước kết thúc test.

**Không đưa positive-control leak vào production**, không tạo leak thật trên thiết bị người dùng. Nếu công cụ báo tất cả objects leaked, xem lại instrumentation/lifecycle expectations trước khi kết luận.

### 16.7. Tránh “fix” tạo lỗi mới

- Xóa listener quá sớm → màn hình không cập nhật sync status khi quay lại.
- Hủy upload bền theo view → mất dữ liệu offline.
- Dùng `unowned self` → crash khi callback tới sau pop.
- Thay Activity Context bằng Application Context trong dialog → lỗi UI/window token.
- Giải phóng ảnh mỗi frame → decode lại, lag và pin hao.
- Tắt tất cả cache → tăng network/CPU, không sửa root cause.

Mỗi fix cần **test cleanup và test hành vi chức năng** sau khi sửa.

### 16.8. Phân biệt owner release với privacy cleanup

Logout user A cần clear account-scoped cache, tokens và listeners theo security policy, nhưng một repository có thể sống đến process end để phục vụ user B. Test:

~~~text
Before: A detail viewed and account-scoped observer active.
Action: logout A, login B.
Expected:
  no old A UI/view owners retained;
  no A callback delivered under B;
  A cache cleared per retention policy;
  B repository session still functional.
~~~

Heap leak có thể trở thành **data-retention/privacy risk** khi giữ nội dung nhạy cảm lâu hơn policy; cần redaction trong evidence.

### 16.9. Đánh dấu phần chưa chạy

Một báo cáo mẫu:

~~~text
LOGIC_CLEANUP_UNIT: PASS (if actually executed)
ANDROID_LIFECYCLE_INSTRUMENTATION: NOT RUN
LEAKCANARY_HEAP_ROOT: NOT RUN
IOS_XCTEST_DEINIT: PASS (if actually executed)
INSTRUMENTS_ALLOCATIONS: NOT RUN
NATIVE_BUFFERS: NOT RUN
~~~

**Không điền PASS từ expected code snippet.** Một screenshot profiler chưa phân tích cũng không tự là chứng nhận “memory leak fixed”.

### 16.10. Kết thúc incident bằng reproduction đã đổi kết quả

Đóng bug khi:

1. Có sequence tái hiện hoặc trace giữ đối tượng cũ.
2. Nêu nguyên nhân ownership cụ thể.
3. Thực hiện cleanup/scoping đúng.
4. Kiểm thử cũ bắt bug trước sửa, pass sau sửa trong môi trường phù hợp.
5. Chứng minh chức năng và dữ liệu không bị mất do fix.
6. Ghi rõ caveats native/tester/OS/version và remaining risk.

Tập trung vào **đường ownership thay đổi**, không chỉ “đồ thị RAM trông thấp hơn”.

## 17. Ma trận 72 ca L01–L72: leak, lifetime và tài nguyên

**Đây là kế hoạch kiểm thử, chưa có ca nào tự động được đánh PASS.** Mỗi ca cần ghi initial owner graph, release boundary, event/callback/resource, Expected, Actual, evidence và layer (unit, lifecycle, device profiler, native, backend). Những ca có before-state độc lập **không lấy retained objects của ca trước làm đầu vào** trừ khi kịch bản nêu rõ.

### 17.1. L01–L08: nền tảng, baseline và phân biệt leak

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L01** | Android hai `Node` tạo cycle nhưng không có root ngoài. | Có thể GC collect; không gọi isolated cycle là leak mặc định. |
| **L02** | Android singleton giữ old Activity sau finish. | Root path tới destroyed Activity được nhận diện; unregister/remove owner. |
| **L03** | iOS hai class giữ strong closure/property cycle. | Weak witness không nil sau drop; sau weak/cleanup witness nil. |
| **L04** | Image cache tăng qua warm-up rồi plateau đúng max bytes. | Phân loại bounded cache, không tự gọi leak. |
| **L05** | Một bitmap/camera buffer quá lớn gây OOM. | Phân biệt peak allocation với retained-object leak. |
| **L06** | Heap RSS tăng nhưng managed object counts ổn. | Kiểm native/graphics/process footprint, không tuyên bố leak root cụ thể. |
| **L07** | Profile test sau cold start và sau 3 warm-up cycles. | Baseline tách JIT/cache, metrics có build/OS. |
| **L08** | Lặp 20 open/close cycles với cùng fake data. | Có snapshots và release timing, không chỉ lấy một RSS sample. |

### 17.2. L09–L16: Android Activity/Fragment/lifecycle

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L09** | Singleton lưu Activity Context, Activity finish. | Không retain old Activity qua static registry sau fix. |
| **L10** | SyncHub register onStart, unregister onStop. | Listener count 1 foreground, 0 sau stop theo policy. |
| **L11** | Register twice on every onResume. | Test bắt duplicate listener counts/events; fix có guard. |
| **L12** | Fragment view destroyed nhưng Fragment còn back stack. | View binding clear ngay onDestroyView, view tree không retained trái owner. |
| **L13** | Fragment `lifecycleScope` collect UI Flow sau destroyView. | Phát hiện sai scope; dùng viewLifecycleOwner. |
| **L14** | RecyclerView Adapter callback capture old Fragment. | Adapter/view lifecycle cleanup, old Fragment view không retained. |
| **L15** | Android rotate A0→A1→A2 với cùng ViewModel owner. | VM có thể tồn tại đúng; old Activities/Views không bị VM giữ. |
| **L16** | Dialog/popup còn mở khi Activity finish. | Dismiss/cleanup đúng, không window/context leak. |

### 17.3. L17–L24: Android Handler, coroutines, Flow và Compose

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L17** | Handler postDelayed Runnable capture Activity; stop trước fire. | RemoveCallbacks đúng Runnable, không xử lý old UI. |
| **L18** | Job GlobalScope giữ Activity sau user pop. | Test bắt wrong lifetime; chuyển owner scope, không giữ View. |
| **L19** | `viewModelScope` còn sau rotation. | Không false-positive leak; VM sống đúng owner. |
| **L20** | `viewModelScope` bị clear sau nav pop. | Job cancel, no callback to old screen; durable outbox giữ ở layer khác. |
| **L21** | `callbackFlow` listener register rồi collector cancel. | `awaitClose` unregister đúng listener, count về baseline. |
| **L22** | Compose SyncIndicator recomposes 20 lần. | `DisposableEffect` chỉ một listener, after dispose = 0. |
| **L23** | `LaunchedEffect(reportId)` R-101→R-202. | Old job cancel/supersede, no stale UI callback. |
| **L24** | UI callback sau onDestroyView do fake deferred result. | Không truy cập binding cũ, không leak view/không crash. |

### 17.4. L25–L32: Android profiler, memory, native

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L25** | LeakCanary watch destroyed Activity. | Root trace được phân tích, phân loại owner hợp lệ/sai. |
| **L26** | Heap dump chỉ ra static listeners → callback → Activity. | Root cause cụ thể, not just class count. |
| **L27** | Profiler sau 20 open/pop cycles. | Old Activity/Fragment view counts theo expected ownership. |
| **L28** | Image load nhiều lần, managed heap ổn nhưng native tăng. | Native/graphics measurement, decode/cache analysis. |
| **L29** | `ImageProxy` acquire rồi camera close. | Close/release buffers, outstanding count bounded. |
| **L30** | JNI global ref tạo khi screen open, release khi close. | DeleteGlobalRef đúng lifecycle, không giữ managed view. |
| **L31** | C++ buffer allocated in native module. | RAII/close path hoạt động cả exception/cancel. |
| **L32** | HPROF chứa mock secret token. | Evidence pipeline không upload raw dumps; redaction/access controls. |

### 17.5. L33–L40: Swift ARC, weak/unowned và navigation

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L33** | Swift coordinator callback mạnh capture `self`. | XCTest weak witness bắt cycle; fix weak/clear closure. |
| **L34** | Closure `[weak self]`, drop external owner. | Weak witness nil khi không có owner hợp lệ khác. |
| **L35** | Closure `[unowned self]` chạy sau deinit trong test design. | Nhận diện crash risk, không dùng unowned khi lifetime bất định. |
| **L36** | Delegate owner giữ controller. | Delegate weak khi semantics không sở hữu controller. |
| **L37** | ViewController pushed nhưng chưa popped. | Không kỳ vọng deinit sai trong navigation stack. |
| **L38** | Controller popped sau transition, coordinator còn giữ child. | Xcode graph tìm strong owner và cleanup child coordinator. |
| **L39** | SwiftUI @StateObject root scene. | State object được giữ khi scene hợp lệ, không false-positive. |
| **L40** | SwiftUI detail store sau branch removed/dismiss. | Không giữ editor callbacks/resources vượt owner boundary. |

### 17.6. L41–L48: iOS Timer, notification, Combine

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L41** | Timer closure capture `self` mạnh, owner drop. | Retain cycle được tái hiện, fix weak + invalidate. |
| **L42** | Timer weak self nhưng không invalidated. | Owner có thể release, nhưng timer vẫn tick; test cleanup count bắt lỗi. |
| **L43** | CADisplayLink target controller, screen closes. | Invalidate/proxy release, display callbacks dừng. |
| **L44** | NotificationCenter block observer token. | Remove observer đúng token, no post-close callback. |
| **L45** | Notification block capture `self` mạnh + self giữ token. | Memory Graph/XCTest phát hiện cycle, fix. |
| **L46** | Combine sink strong self stored in own cancellables. | Cycle bị bắt bằng witness/graph, weak/stop sửa đúng. |
| **L47** | Combine start gọi 20 lần không cleanup. | Subscriber count regression test bắt duplicate, after stop về 0. |
| **L48** | UIKit trait/theme observer khi scene đóng. | Observer được deregister, không giữ old controller. |

### 17.7. L49–L56: Swift Task, AsyncSequence và scene

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L49** | Task weak self rồi strong unwrap trước infinite await. | Phát hiện owner vẫn bị giữ, cần cancel/thiết kế loop. |
| **L50** | AsyncSequence consumer stop/cancel. | `onTermination`/unsubscribe chạy, observer count trở baseline. |
| **L51** | SwiftUI `.task(id:)` R-101→R-202. | Old task canceled, late callback không render old report. |
| **L52** | Task đang chờ backend mutation, user dismiss. | Không nhầm cancel với rollback; receipt/outbox reconcile. |
| **L53** | MainActor store có long-lived singleton closure. | Actor isolation không làm biến mất strong reference leak. |
| **L54** | iPad scenes S1/S2; đóng S1. | S1 UI owner/observers release, S2 vẫn hoạt động. |
| **L55** | UIHostingController pop với SwiftUI store. | Hosted owner/subscribers được giải phóng theo graph. |
| **L56** | Swift Strict Concurrency với actor/shared publisher. | Type isolation đúng; không dùng unchecked Sendable bừa. |

### 17.8. L57–L64: Xcode tools, memory evidence và tính hợp lệ

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L57** | Xcode Memory Graph sau pop detail. | Xác định retain path; không dừng ở một ảnh graph chung. |
| **L58** | Instruments Leaks không báo leak nhưng controller vẫn sống. | Dùng Memory Graph/Allocations, không kết luận no cycles. |
| **L59** | Allocations sau warm-up + 20 cycles. | Phân tích live instance counts/trend theo owner expected. |
| **L60** | iOS native decoded image buffer tăng. | Check CoreGraphics/Metal/AV resources và footprint riêng. |
| **L61** | `autoreleasepool` dùng quanh batch processing. | Phân biệt autorelease memory với retain cycle; không “fix” cycle bằng pool. |
| **L62** | App iOS bị OS kill do memory pressure. | Thu diagnostic, chưa suy nguyên nhân leak nếu thiếu graph/trend. |
| **L63** | XCTest weak witness nil cho Coordinator. | Chỉ kết luận ARC unit cleanup, không claim all device memory leak free. |
| **L64** | Instruments snapshot có customer data. | Dùng synthetic fixture, sanitized trace, controlled retention. |

### 17.9. L65–L72: đa nền tảng, security, release

| ID | Fixture / Thao tác | Expected / Bằng chứng |
| --- | --- | --- |
| **L65** | Flutter StatefulWidget mở/đóng 20 lần. | TextEditingController/FocusNode/subscription dispose, counts bounded. |
| **L66** | Flutter camera plugin dùng native images. | Dart heap + Android/iOS native memory được kiểm riêng. |
| **L67** | React Native `useEffect` AppState listener. | Subscription.remove cleanup, callback count không tăng. |
| **L68** | RN JS heap ổn nhưng native image buffer tăng. | Native profiler chỉ ra platform-layer issue, không dừng ở JS GC. |
| **L69** | KMP shared Flow bridge tới Swift scene. | Cancel bridge subscription khi scene closes, Swift owner release. |
| **L70** | User A logout, B login khi A sync callback pending. | Không giữ A controller/data trái retention; B owner độc lập. |
| **L71** | Chỉ unit cleanup PASS, device profiler chưa chạy. | Report đúng UNIT PASS / DEVICE NOT RUN, không claim no leaks toàn app. |
| **L72** | Release review memory regressions, image cache, ownership. | Blockers/risk/evidence rõ, tránh kết luận từ RSS duy nhất. |

### 17.10. Test evidence mẫu cho L46: Combine strong capture

~~~text
Test ID: L46
Layer: XCTest ARC unit + optional Xcode Memory Graph
Before:
  Report/SyncViewModel created by a temporary owner;
  store keeps AnyCancellable subscription.
Action:
  start a sink that captures self;
  drop all external strong references.
Expected before fix:
  weak witness may remain non-nil because of strong cycle.
Expected after fix:
  sink uses appropriate weak capture or explicit cancellation;
  weak witness nil after owner release.
Actual:
  [fill from test runner]
Evidence:
  XCTest assertions; sanitized graph showing ownership edges
Result: PASS / FAIL / NOT RUN
Unverified:
  native image memory unless separately profiled.
~~~

Không viết “L46 PASS” nếu chỉ nhìn code `[weak self]` mà chưa thực chạy. Tương tự, một weak witness nil không chứng minh all image buffers giải phóng.

### 17.11. Test report mẫu chung

~~~text
Case ID:
Test layer: UNIT | UI LIFECYCLE | PROFILER | NATIVE | SECURITY
Platform / OS / SDK / app build:
Screen and owner lifecycle boundary:
Test fixture (synthetic data):
Warm-up / repetitions / measurement points:
Expected object count / owner path / resource state:
Actual counts and retained-reference path:
Functional impact after cleanup:
Evidence location (redacted):
PASS / FAIL / NOT RUN / N/A:
Known limitations and confidence:
~~~

**Pass không phải “không tìm thấy gì trong một snapshot”**. Cần chứng minh ca đã chạy, đúng vòng đời và có bằng chứng đủ để phân biệt giữ hợp lệ với bất thường.

## 18. Bài thực hành FieldNotes: tìm đường giữ màn hình R-101

### 18.1. Dữ liệu và mục tiêu

Giả sử ứng dụng FieldNotes hỗ trợ Android/iOS, có màn hình **chi tiết báo cáo** với ảnh minh họa, đồng bộ ngoại tuyến và trạng thái UI. Người học nhận một incident: “Sau 20 lần mở/đóng chi tiết, ứng dụng chậm và vẫn nhận nhiều thông báo đồng bộ từ màn hình cũ.” Nhiệm vụ không chỉ tối ưu RAM mà còn **chứng minh controller/view cũ không còn chủ sở hữu sai**.

| Fixture | Giá trị | Ý nghĩa |
| --- | --- | --- |
| App account | `user-A` | Tài khoản giả, không dùng dữ liệu sản xuất. |
| Báo cáo | `R-101` | Mở từ danh sách rồi pop/dismiss. |
| Ảnh | `IMG-101` giả, 1024×768 | Không chứa PII/ảnh thật. |
| Upload operation | `OP-17` | Job domain cần được tiếp tục nếu policy yêu cầu. |
| Sync hub | Một registry có thể register/unregister. | Test số listener. |
| UI detail owner | Android Activity/Fragment view hoặc iOS ReportViewController. | Expected release after navigation pop/view destruction. |
| Shared repository | Account-scoped singleton/session-scoped. | Có thể sống hơn detail nhưng không giữ View. |
| Repetition | 20 open/close cycles sau warm-up. | Test fixture, không ngưỡng universal. |
| Baseline active UI listener | 0 sau khi detail đóng. | Desired owner contract. |
| Baseline active detail Views | 0 sau view teardown. | Không loại trừ legitimate framework retention tạm thời. |

**Mọi nhánh sau đây độc lập**, không cộng 20 cycles của Android với 20 cycles iOS hoặc giả một leak path hiện diện trên tất cả platform. Kết quả số lượng trong phần tự đối chiếu là **expected theo fixture**, không phải measured heap evidence.

### 18.2. Phần A — Đọc đồ thị leak Android

Cho một trace **giả định**:

~~~text
GC ROOT: static AppSyncManager.instance
  -> listeners: ArrayList
  -> ReportActivity$syncListener
  -> ReportActivity #A0 (destroyed)
  -> reportPhotoImageView
  -> image drawable
~~~

Yêu cầu:

1. Chỉ ra root, owner sai và release boundary.
2. Giải thích vì sao `Activity.onDestroy` đã chạy mà object vẫn reachable.
3. Đề xuất fix **register/unregister đúng listener** hoặc chuyển observation vào lifecycle-aware Flow.
4. Viết test với `CountingSyncHub`: sau mỗi pop, active UI listeners = 0.
5. Nêu điều **trace không chứng minh**: native bitmap/GPU footprint đã release hay chưa.

**Đầu ra A:** sơ đồ trước/sau; JUnit/instrumentation test plan; actual screenshot/traces nếu thực sự chạy.

### 18.3. Phần B — Fragment view leak

Tình huống:

~~~text
Fragment instance remains on back stack.
onDestroyView was invoked.
_binding still points to ReportDetailBinding.
RecyclerView adapter also holds lambda capturing old view.
~~~

Yêu cầu phân biệt **Fragment expected retained** với **old Fragment view unexpected retained**. Fix `_binding=null` tại `onDestroyView`; tháo adapter/listener view-scoped. Test một lần `onDestroyView` rồi kiểm old view tree eligible for collection, dù Fragment instance chưa destroyed.

### 18.4. Phần C — Compose recomposition đăng ký trùng

Tình huống:

~~~text
Initial active listeners = 0.
Render SyncIndicator -> 1.
Recompose because of title/status updates 19 more times.
Bad implementation registers inside composable body.
Potential bad count = 20.
~~~

Yêu cầu đổi sang `DisposableEffect(hub)` và unregister ở `onDispose`. **Expected sau fix**:

~~~text
While one SyncIndicator is composed: active = 1.
After 20 recompositions: active = 1.
After removal from composition: active = 0.
~~~

Khi test, dùng fake hub cho phép đọc số listeners; nếu có two simultaneously visible indicators, expected có thể là 2 theo model, không ép count 1 cho mọi màn hình.

### 18.5. Phần D — Coroutine về muộn và owner đã đóng

~~~text
T0: user opens R-101, starts Fetch report.
T1: user navigates back, Fragment view is destroyed.
T2: repository callback returns old R-101 image/status.
Expected:
  no access to destroyed binding;
  UI callback/view subscription canceled or rejected;
  no detached job keeps old Activity.
~~~

Yêu cầu dùng fake `CompletableDeferred` để release result sau T1 và kiểm: không crash, listener count 0 và không đẩy state vào old View. Nếu job là domain upload OP-17, test riêng rằng **durable outbox vẫn tồn tại** sau UI cleanup — không “sửa leak” bằng xóa pending upload.

### 18.6. Phần E — Android ảnh/native resources

Tình huống giả:

~~~text
Managed heap ReportActivity count after pop = 0.
Image preview memory remains high.
Image loader decodes full-resolution photos into an unbounded cache.
~~~

Yêu cầu:

- Phân loại **không phải Activity leak đã chứng minh**.
- Đo decoded bitmap/native/graphics allocations, cache bytes và eviction.
- Dùng thumbnail/downsampling phù hợp kích thước hiển thị.
- Kiểm file/image resource release và memory pressure.
- Không dùng một `System.gc()` làm fix.

### 18.7. Phần F — Swift closure retain cycle

Swift giả:

~~~swift
final class ReportCoordinator {
    var onFinish: (() -> Void)?
    func install() {
        onFinish = { self.finish() }
    }
    func finish() {}
}
~~~

Yêu cầu:

1. Vẽ cycle `self -> onFinish closure -> self`.
2. Sửa `[weak self]` nếu callback có thể tới sau close.
3. Viết XCTest weak witness sau `autoreleasepool`.
4. Giải thích vì sao `[unowned self]` nguy hiểm trong callback bất đồng bộ.
5. Chỉ ghi **XCTEST PASS** nếu chạy thực, không lấy lý thuyết ARC làm Actual.

### 18.8. Phần G — Combine đăng ký trùng

~~~text
ReportStore onAppear calls startSubscription.
Start stores an AnyCancellable sink capturing self strongly.
onDisappear does not cancel.
Repeated 20 opens -> observers may accumulate.
~~~

Yêu cầu phân tích cả **retain cycle** lẫn **active subscriber count**, sửa weak capture/stop/cancel theo owner và test sau close count = 0. Nếu chỉ sửa weak mà subscribers vẫn tăng, kết luận **owner leak fixed nhưng subscription/resource leak vẫn còn**.

### 18.9. Phần H — Swift Task chờ vô hạn

~~~swift
Task { [weak self] in
    guard let self else { return }
    await self.observeForever()
}
~~~

Giải thích vì sao weak capture chưa đủ: strong unwrap giữ `self` trong long await. Thiết kế lại bằng explicit task handle, cancellation khi owner stops và `AsyncStream.onTermination` để gỡ source observer. Test fake async gate/expectation để biết **task đã terminate**, không dùng `Task.sleep` với timeout đoán.

### 18.10. Phần I — iOS coordinator sau khi pop

Trace giả:

~~~text
AppCoordinator
  -> childCoordinators[0]
  -> ReportCoordinator
  -> ReportViewController #C0 (already popped)
~~~

Đây là retention một chiều, **không cần closure cycle**. Fix xóa child coordinator sau flow complete, clear references đến popped controller và release subscriptions. Test weak witness sau navigation transition/owner release, rồi Memory Graph để xác minh root path biến mất.

### 18.11. Phần J — Logout A, login B

~~~text
Before:
  user-A R-101 detail was opened.
  A sync listener and image cache may be active.
Action:
  logout A, login B.
Expected:
  no A ViewController/Activity retained by UI listeners;
  account A data/cache follows purge/privacy policy;
  B does not receive old A callback;
  durable authorized operations reconciled separately;
  B can open R-202.
~~~

**Một memory fix không thay backend authorization**. Nếu B vẫn đọc được R-101 do SQL/API thiếu owner filter, cần thêm repository/backend access control tests.

### 18.12. Phần K — Báo cáo trước/sau có bằng chứng

~~~text
Incident: FieldNotes report-detail retention
Platform/device/OS/build:
Scenario: warm-up 3, then 20 open/pop cycles
Expected release:
  old UI detail owner after pop;
  view binding after onDestroyView;
  UI listener count 0 after close.

Before fix:
  GC root / ARC graph: [actual trace]
  retained instances: [actual count]
  native resource footprint: [actual measured/unmeasured]
  symptoms: [actual]

Patch:
  ownership change, unregister/cancel/weak where justified.

After fix:
  identical scenario results: [actual]
  functional regressions: [actual]
  remaining risk: [e.g., GPU cache not profiled]

UNIT / INSTRUMENTATION / PROFILER / SECURITY:
  PASS / FAIL / NOT RUN / N/A
~~~

### 18.13. Worksheet và câu hỏi thực hành

1. Vì sao một Activity bị destroy vẫn reachable khi singleton giữ callback?
2. Vì sao isolated Java/Kotlin reference cycle có thể được GC thu gom nhưng Swift ARC strong cycle thì không?
3. Fragment view và Fragment instance phải có cùng release boundary không?
4. `[weak self]` làm timer ngừng tick tự động không?
5. `deinit { cancel() }` có luôn xử lý retain cycle khiến `deinit` không chạy không?
6. Task bị cancel có đảm bảo HTTP mutation chưa commit không?
7. Vì sao chỉ có heap RSS tăng không đủ kết luận memory leak?
8. Điều gì khác giữa Xcode Instruments Leaks và Memory Graph?
9. Nếu old A screen không còn nhưng repository cache A vẫn còn, có thể là legitimate không?
10. Một giả thuyết “OOM vì Bitmap” nên được kiểm bằng công cụ/bằng chứng nào?
11. Sau 20 Compose recompositions, một listener screen-scoped phải có count bao nhiêu theo fixture?
12. Cần ghi gì để có thể gọi test “leak fixed” chứ không chỉ “patch authored”?

### 18.14. Tự đối chiếu kết quả mong đợi

- **A:** Static root → SyncHub callback → destroyed Activity là giữ sai; cleanup registry và confirm listener count 0, trace biến mất ở release boundary.
- **B:** Fragment có thể sống trên back stack, nhưng old Fragment View phải được nhả sau `onDestroyView`; clear binding/adapter observers.
- **C:** Sau fix `DisposableEffect`, **1** listener khi composed, **0** sau dispose; recomposition không nhân số đăng ký.
- **D:** Callback old UI bị hủy/bỏ; OP-17 domain work vẫn được quản lý theo durable owner.
- **E:** Java Activity leak không được chứng minh; điều tra native/bitmap cache bound và decode policy.
- **F:** Swift closure capture mạnh tạo cycle, weak/clear giải quyết nếu owner contract phù hợp; test witness nil khi chạy.
- **G:** Có thể phải vừa weak capture vừa cancel subscription, không chỉ một trong hai.
- **H:** Strong unwrap trước await dài giữ self; task cancellation/termination và correct owner scope bắt buộc.
- **I:** Coordinator strong-child path là one-way retention, phải remove owner reference; không nhất thiết là cycle.
- **J:** UI owner A được thả và account-scoped cache cleanup theo policy, không upload bằng B credential; backend ACL test riêng.
- **K:** PASS phải có Actual, environment, trace/count và kiểm chức năng sau fix; chưa chạy thì NOT RUN.

**Đây là đáp án thiết kế cho dữ liệu giả**, không phải kết quả đã chạy. Người học phải tự ghi Actual khi thực hiện trên Android Studio, Xcode hoặc toolchain của dự án.

## 19. Checklist nghiệm thu và runbook xử lý sự cố memory

### 19.1. Định nghĩa ownership/lifetime

- [ ] Mỗi UI/resource có **owner và release boundary** cụ thể.
- [ ] Phân biệt màn hình **visible**, trong navigation back stack, Activity rotated, Fragment view destroyed và owner cleared.
- [ ] Không dùng `onPause/viewDidDisappear` làm mốc “phải deallocate” cho mọi tình huống.
- [ ] Repository/cache sống dài không giữ Activity/Fragment View/UIViewController thông qua callbacks.
- [ ] Long-lived observers, jobs và native resources có documented cleanup path.
- [ ] Retained instance được phân loại **expected vs unexpected**, không coi mọi object sống là leak.
- [ ] OOM/OS kill có bằng chứng riêng, không tự quy về retain cycle.
- [ ] Phân biệt high peak allocation với memory growth qua nhiều cycles.
- [ ] Bounded cache có max bytes, eviction và account retention policy.
- [ ] Fix ownership không làm mất sync hoặc quyền truy cập dữ liệu hợp lệ.

### 19.2. Android: managed heap và UI owners

- [ ] Không có static/singleton giữ Activity hoặc Fragment UI-scoped context sai vòng đời.
- [ ] DI scopes đúng: application singleton chỉ giữ dependencies phù hợp scope.
- [ ] Fragment binding/adapter/view references được cleanup tại `onDestroyView`.
- [ ] Flow collectors gắn `viewLifecycleOwner` và `repeatOnLifecycle` khi đúng mục tiêu.
- [ ] `viewModelScope` không capture old Views/Activity qua rotation.
- [ ] Handler Runnable/Message callbacks được remove theo lifecycle.
- [ ] `callbackFlow` có `awaitClose` unregister đúng listener.
- [ ] UI-specific coroutines không dùng GlobalScope để sống sau pop.
- [ ] CancellationException không bị nuốt và sinh UI errors muộn.
- [ ] Compose `DisposableEffect` có `onDispose` cleanup subscription.
- [ ] Compose recomposition không tự đăng ký listener mới mỗi lần.
- [ ] Compose `LaunchedEffect` keys đúng identity và jobs bị cancel khi thay route.
- [ ] Không giữ Activity Context trong popup/window sau khi Activity destroyed.
- [ ] RecyclerView/ViewHolder/Adapter callbacks không giữ old fragment view.
- [ ] Room/WorkManager background jobs chỉ giữ IDs/repository phù hợp, không giữ UI.

### 19.3. Android: profiler, native và images

- [ ] LeakCanary hoặc heap snapshot được chụp **sau expected release boundary**.
- [ ] Leak trace ghi GC root và chain giữ object cụ thể.
- [ ] Không gọi isolated Java/Kotlin cycle là leak khi không có root.
- [ ] Có baseline/warm-up, cùng data/build/OS khi so trước/sau.
- [ ] Xem shallow/retained size đúng, không cộng trùng dominators.
- [ ] Java heap bình thường không được dùng để loại trừ native leaks.
- [ ] Native/JNI global refs được release đúng `DeleteGlobalRef`.
- [ ] Camera ImageProxy/Surface/MediaCodec/decoders đóng theo API.
- [ ] Image cache có bound, downsampling và resource release.
- [ ] GC churn, frame drops và OOM được đo bằng profile phù hợp.
- [ ] HPROF/heap traces dùng synthetic data, được bảo vệ/redact.

### 19.4. iOS: ARC và reference graph

- [ ] Mọi closure property/escaping callback giữ UI owner có capture policy rõ.
- [ ] `[weak self]` được dùng khi owner có thể biến mất trước callback.
- [ ] `[unowned self]` chỉ khi lifetime invariant thật sự bảo đảm, không cho network callback bất định.
- [ ] Delegates dùng weak khi không sở hữu receiver theo contract.
- [ ] Navigation coordinator remove child owners sau flow complete.
- [ ] View controller deallocation được kiểm **sau pop/dismiss + transition**, không sau mọi `viewDidDisappear`.
- [ ] SwiftUI `@StateObject` lifetime gắn đúng view identity/scene.
- [ ] UIKit/SwiftUI host transitions không để observers của view cũ tồn tại.
- [ ] Timer invalidate, CADisplayLink invalidate và event subscription cancel đúng scope.
- [ ] NotificationCenter block observer token được remove.
- [ ] Combine AnyCancellable/sink không tạo strong cycle; stop/cancel được test.
- [ ] Task/AsyncSequence cancellation và onTermination cleanup thực sự hoàn tất.
- [ ] Strong unwrap `self` trước long await không giữ owner vô hạn ngoài chủ đích.
- [ ] App-wide repository không giữ UI window/scene-specific controller.
- [ ] Native image/Metal/AV resources và autoreleasepool behavior được đánh giá riêng.

### 19.5. iOS: Instruments/XCTest và diagnostics

- [ ] Xcode Memory Graph trace xác định đường reference owner.
- [ ] Instruments Leaks âm tính không được coi là “không có retain cycle”.
- [ ] Allocations live object count/trend được so sau warm-up/cycles.
- [ ] Weak-witness XCTest PASS được báo là **unit ARC cleanup**, không all-memory PASS.
- [ ] Test observers/subscribers sau 20 cycles về baseline.
- [ ] UI test/instrumentation tái hiện pop/dismiss/scene close thật nếu cần.
- [ ] iPad multi-scene lifecycle không giữ S1 owners sau close.
- [ ] Swift strict concurrency warnings được giải thích/sửa, không bỏ qua bằng unchecked annotations vô căn cứ.
- [ ] Memory graph/snapshots không chứa thông tin cá nhân trong artifacts công khai.

### 19.6. Flutter, React Native, KMP và native bridge

- [ ] Flutter StreamSubscription/AnimationController/TextEditingController/FocusNode/Timer được dispose theo widget owner.
- [ ] Flutter `mounted` checks không thay cancellation/dispose.
- [ ] React Native useEffect subscriptions được remove và callback identity quản lý đúng.
- [ ] RN JS heap và platform native allocations được profile riêng khi có ảnh/plugin.
- [ ] KMP shared Flow bridge và Swift listener có termination/cancel path.
- [ ] Camera/maps/WebView/AV callbacks không giữ old UI controller.
- [ ] Shared cross-platform unit tests không thay Android/iOS lifecycle/GC/ARC evidence.
- [ ] Cache/image pipeline có memory cap và privacy scope.

### 19.7. Đo lường và CI regression

- [ ] Scenario tái hiện có OS/device/build/fixture/repetitions và release point.
- [ ] Test warm-up trước baseline.
- [ ] Đo active listeners/subscribers/jobs/resources, không chỉ RSS.
- [ ] Có test lỗi cũ với đúng callback/owner path.
- [ ] Có một negative case bắt lỗi nếu cleanup bị bỏ.
- [ ] Các tests tránh `Thread.sleep/Task.sleep` đoán khi có fake gate/expectations.
- [ ] UI release không làm mất durable OP-17 hoặc false sync success.
- [ ] Có check account A→B không lộ data/callbacks.
- [ ] Test reports L01–L72 ghi PASS/FAIL/NOT RUN/N/A theo evidence.
- [ ] Known limitations và tool-induced retention được báo rõ.
- [ ] Severity đánh theo crash/data leak/CPU/battery/performance và user impact.
- [ ] Không auto-close incident khi profiler chart chỉ giảm nhẹ một lần.

### 19.8. Runbook: Android Activity vẫn sống sau `finish()`

~~~text
1. Reproduce Activity open -> finish, confirm true owner release.
2. Inspect LeakCanary/heap dump after expected teardown.
3. Follow GC root path to retained Activity.
4. Check static singletons, listener registries, Handler queue,
   ViewModel, window/dialog, adapters and coroutine continuations.
5. Fix owner scope/unregister/remove callback.
6. Verify listener counts and no late UI callbacks.
7. Reprofile with same cycles/build/device.
8. Confirm no loss of domain work due cleanup.
~~~

Nếu Activity vẫn tồn tại vì test đang giữ strong local reference hoặc debugger đang inspect nó, **đó là test contamination cần loại trừ**.

### 19.9. Runbook: Fragment view tree retained

~~~text
1. Confirm onDestroyView actually occurred.
2. Check _binding=null in onDestroyView, not only onDestroy.
3. Check adapter, listeners, ViewPager, TextWatchers,
   data-binding observers and global callbacks.
4. Check UI Flow collected with viewLifecycleOwner.
5. Reopen detail and repeat pop/recreate cycles.
6. Compare old View instances, listener counts and heap path.
7. Verify Fragment instance can still be retained legitimately.
~~~

**Không phá hủy Fragment ViewModel chỉ để làm biến mất view leak**; fix scope đang giữ view cũ.

### 19.10. Runbook: iOS controller không `deinit`

~~~text
1. Confirm controller was popped/dismissed, not merely covered.
2. Confirm navigation transition completed and test drops refs.
3. Inspect Xcode Memory Graph strong owners/cycles.
4. Check coordinator children, closure properties, delegates,
   NotificationCenter tokens, Combine sinks and timers.
5. Check Task strong unwrap across long await.
6. Fix weak/unregister/cancel/remove child owner as appropriate.
7. Add XCTest weak-witness/subscription-count regression.
8. Repeat Instruments Allocations and UI navigation scenario.
~~~

Không dùng `unowned self` để làm controller deinit “nhanh hơn” khi callback có thể xảy ra sau dismiss; đó là crash risk.

### 19.11. Runbook: memory tăng sau xem ảnh/camera

~~~text
1. Identify managed heap vs native/graphics footprint.
2. Record image dimensions, decode sizes and concurrent loads.
3. Check cache bound/eviction, downsampling and thumbnails.
4. Check ImageProxy/CVPixelBuffer/CGImage/texture release.
5. Close camera/session/player at its legitimate owner boundary.
6. Re-run same image/navigation workload after warm-up.
7. Separate peak allocation problem from root-retained UI leak.
8. Verify image quality/camera features still function.
~~~

Tránh đổi sang cache vô hạn chỉ để giảm decode CPU. Tối ưu cần đánh đổi **memory/CPU/battery/UX**.

### 19.12. Runbook: subscriber callbacks bị gọi nhiều lần

~~~text
1. Count actual registrations after each screen appear.
2. Identify register call in onResume/onAppear/composition body.
3. Track token/listener instance and matching unregister path.
4. Confirm stop on success, error, cancel and navigation.
5. Fix with DisposableEffect/viewLifecycleOwner/
   AnyCancellable cancel/Task cancellation as appropriate.
6. Test 20 appear/disappear cycles and one event delivery.
7. Assert counts remain at owner-specific baseline.
~~~

### 19.13. Runbook: lỗi chỉ xảy ra khi đổi tài khoản

~~~text
1. Start with synthetic account A and report R-101.
2. Open detail and start one pending callback/job.
3. Logout A; login B; open R-202.
4. Release late A callback.
5. Assert no A view/callback rendered under B.
6. Check cache/DI scope and account-specific observer removal.
7. Verify server authenticated ACL independently.
8. Confirm no accidental cancellation of authorized durable data.
~~~

Memory ownership và privacy can overlap, nhưng **unit cleanup không thay backend authorization**.

### 19.14. Câu hỏi chặn phát hành

1. Có đối tượng UI nào bị singleton giữ sau expected release boundary không?
2. Fragment binding/adapter có release đúng `onDestroyView` không?
3. Recomposition hoặc `onAppear` có nhân listeners/timers không?
4. Background upload có vô tình giữ Activity/UIViewController không?
5. Retain cycle Combine/closure có bị “sửa” bằng unowned gây crash không?
6. Heap Java ổn định nhưng native image memory có được kiểm không?
7. iOS Instruments Leaks âm tính có bị dùng sai để kết luận no ARC cycles không?
8. App có clear account-scoped cache và observers đúng policy logout không?
9. Fix memory có làm mất pending draft/OP-17 không?
10. Có thiết bị/build/OS/test data cụ thể và baseline so trước/sau không?
11. Có Actual từ test/profiler hay chỉ là expected snippet?
12. Có retained object root path hoặc resource counters đủ để chứng minh fix không?

Chưa có evidence cho owner leak có thể làm crash/tiết lộ dữ liệu/hao pin thì **không đủ cơ sở** đánh dấu feature production-ready chỉ vì RAM giảm một lần.

## 20. Tài liệu tham khảo, câu hỏi củng cố và kết luận

### 20.1. Android: memory, lifecycle, Compose và profiler

- [Android Developers — Manage your app's memory](https://developer.android.com/topic/performance/memory): nguyên lý sử dụng bộ nhớ, caching, memory pressure.
- [Android Developers — Memory Profiler](https://developer.android.com/studio/profile/memory-profiler): theo dõi allocations/heap và runtime footprint.
- [Android Developers — Capture a heap dump](https://developer.android.com/studio/profile/capture-heap-dump): phân tích objects/instances và đường tham chiếu.
- [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle): Fragment instance vs view lifecycle, owner release.
- [Android Developers — Kotlin coroutines with lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines): `lifecycleScope`, `viewModelScope`, `repeatOnLifecycle`.
- [Android Developers — Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects): `DisposableEffect`, `LaunchedEffect`, effect keys và disposal.
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel): ViewModelStoreOwner, lifecycle và UI state.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc cần tiếp tục độc lập vòng đời một Activity.
- [Kotlin documentation — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): structured cancellation, `CancellationException` và cleanup.
- [Kotlinx Coroutines API — callbackFlow](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-core/kotlinx.coroutines.flow/callback-flow.html): channel/Flow callback bridge và `awaitClose`.
- [LeakCanary documentation](https://square.github.io/leakcanary/): công cụ bên thứ ba kiểm tra retained objects/leak traces, không phải Android SDK core API.

**Giới hạn:** Android Studio Profiler UI, LeakCanary/Shark algorithms, Activity/Fragment lifecycle details và các APIs AndroidX/Compose/coroutines phụ thuộc phiên bản. Đọc hướng dẫn đúng với **app target/minSdk, Android Studio, Jetpack libraries và device OS**. Không hiểu tool title “Memory Leak” là tự xác minh mọi trường hợp production.

### 20.2. Apple: ARC, reference ownership và Instruments

- [The Swift Programming Language — Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/): strong/weak/unowned, reference cycles.
- [The Swift Programming Language — Closures](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/closures/): escaping closures và capture lists.
- [The Swift Programming Language — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/): Tasks, actors, structured concurrency.
- [Apple Developer — Xcode documentation](https://developer.apple.com/documentation/xcode): Memory Graph, debugging và Instruments workflow theo version.
- [Apple Developer — Instruments](https://developer.apple.com/xcode/features/): profiling memory/performance bằng Xcode toolchain.
- [Apple Developer — Timer](https://developer.apple.com/documentation/foundation/timer): timer ownership, invalidation và scheduling.
- [Apple Developer — NotificationCenter](https://developer.apple.com/documentation/foundation/notificationcenter): observer tokens và delivery.
- [Apple Developer — Combine](https://developer.apple.com/documentation/combine): publishers, subscriptions, `AnyCancellable` và operators.
- [Apple Developer — UIKit](https://developer.apple.com/documentation/uikit): view controller/navigation/scene lifecycle.
- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui): `@StateObject`, view identity, `.task`, scene lifecycle.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): deallocation/unit/lifecycle testing và expectations.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): tác vụ nền có lifetime độc lập UI.

**Giới hạn:** `@MainActor`, `Sendable`, actor initialization/isolation và SwiftUI lifecycle semantics có thay đổi theo Swift/Xcode/iOS deployment targets. Dùng Memory Graph cùng Instruments trong **môi trường phiên bản xác định**, không suy Instruments Leaks âm tính loại trừ mọi ARC retain cycle.

### 20.3. Native và đa nền tảng

- [Android Developers — JNI tips](https://developer.android.com/training/articles/perf-jni): JNI reference lifetime và native/managed interoperability.
- [C++ reference — unique_ptr](https://en.cppreference.com/w/cpp/memory/unique_ptr): RAII ownership và giải phóng native resources (tham chiếu ngôn ngữ, không là Android API).
- [Flutter DevTools — Memory](https://docs.flutter.dev/tools/devtools/memory): Dart/Flutter memory analysis.
- [Flutter API — State.dispose](https://api.flutter.dev/flutter/widgets/State/dispose.html): cleanup khi widget State bị remove.
- [React — useEffect](https://react.dev/reference/react/useEffect): thiết kế effect cleanup, dependencies.
- [React Native — AppState](https://reactnative.dev/docs/appstate): event subscriptions và lifecycle.
- [Kotlin Multiplatform documentation](https://kotlinlang.org/docs/multiplatform.html): shared/domain ownership vs platform behavior.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): data protection/privacy và mobile application security.

Các trang tài liệu trên dùng để đối chiếu **nguyên tắc chính thức hoặc tài liệu thư viện**. Chúng chưa được kiểm tra trực tuyến trong lượt soạn bài; nếu API/đường dẫn/SDK phiên bản thay đổi, hãy tra bản tài liệu mới nhất trong môi trường dự án. **Không coi bài này là tài liệu kiểm thử thực tế hoặc chứng chỉ bảo mật bộ nhớ**.

### 20.4. Mười hai câu hỏi tự kiểm tra

1. **Vì sao Activity đã `onDestroy()` mà vẫn có thể sống?**  
   Một GC root như singleton/listener/Handler/coroutine còn giữ strong reference; lifecycle callback không tự cắt mọi path.

2. **Một cycle giữa hai Kotlin objects có chắc leak trên Android?**  
   Không. Tracing GC có thể thu gom isolated cycle không reachable từ root; cần kiểm root path.

3. **Một cycle giữa hai Swift class giữ mạnh nhau có thể leak vì sao?**  
   ARC dựa strong reference counts; cycle làm count không về 0 nếu không cắt bằng weak/unowned đúng invariant hoặc release.

4. **`WeakReference`/ `[weak self]` đã đủ thay unregister không?**  
   Không. Callback/listener/timer vẫn có thể chạy và giữ resources khác; cần cleanup đúng API/lifetime.

5. **Fragment view và Fragment instance được release cùng lúc không?**  
   Không nhất thiết. Fragment có thể còn trên back stack sau `onDestroyView`, nhưng old binding/view tree phải được nhả.

6. **ViewModel tồn tại qua rotation có phải memory leak?**  
   Thường là ownership dự kiến theo ViewModelStoreOwner; bug nếu nó giữ old Activity/View trái lifetime.

7. **`DisposableEffect` giúp gì trong Compose?**  
   Đăng ký khi effect active, hủy ở `onDispose` khi key đổi/node rời composition; tránh register mỗi recomposition.

8. **Vì sao `deinit { cancel() }` đôi khi không chữa retain cycle?**  
   Vì cycle giữ instance khiến `deinit` không bao giờ chạy; cần cắt strong capture hoặc explicit stop từ owner.

9. **Task weak self rồi `guard let self` trước infinite await có còn giữ object không?**  
   Có thể. Strong unwrap giữ self trong thời gian await; cần cancellation/lifetime design.

10. **Vì sao Instruments Leaks âm tính vẫn có thể còn retain cycle?**  
    Objects trong strong cycle vẫn được xem là có owner; Memory Graph/Allocations giúp thấy references/live counts.

11. **Java heap ổn định có chứng minh không leak native image buffer?**  
    Không. Native/graphics/Metal/C++ allocations cần profile khác, có thể gây memory pressure riêng.

12. **Lúc nào được ghi “memory leak fixed”?**  
    Sau khi có release boundary và root cause cụ thể, fix ownership, test lặp same scenario cho Actual, xác minh không còn retention sai và không làm mất chức năng.

### 20.5. Một sơ đồ quyết định nhanh

~~~text
Memory usage grows / UI becomes slow
  |
  +-- Is there a specific released screen still retained?
  |     |
  |     +-- Android: trace to GC root.
  |     |     -> singleton / callback / coroutine / Fragment binding.
  |     |
  |     +-- iOS: inspect ARC strong owner/cycle.
  |           -> closure / timer / Combine / coordinator / Task.
  |
  +-- Managed objects stable but process/native memory grows?
  |     -> inspect images, camera, JNI, Metal/graphics, cache bounds.
  |
  +-- Memory rises then plateaus with bounded cache?
  |     -> likely legitimate retention; test eviction/pressure policy.
  |
  +-- OS killed app?
        -> inspect diagnostics and allocation context;
           OOM/jetsam alone does not identify retention path.

For every suspected fix:
  reproduce -> capture owner path -> change ownership
  -> rerun identical scenario -> verify app still functions.
~~~

### 20.6. Anti-pattern cần nhớ

~~~text
ANTI-PATTERN 1:
  object Global { var activity: Activity? = ... }
  -> GC root may retain destroyed UI/context.

ANTI-PATTERN 2:
  Fragment binding cleared only in onDestroy.
  -> Fragment view can be destroyed much earlier.

ANTI-PATTERN 3:
  register listener in every Compose recomposition.
  -> multiple registrations with no matching disposal.

ANTI-PATTERN 4:
  GlobalScope job captures Activity and loads indefinitely.
  -> no UI-owner cancellation.

ANTI-PATTERN 5:
  WeakReference used but callback never unregisters.
  -> observer/resource leak even if UI object is collectible.

ANTI-PATTERN 6:
  Swift self.onFinish = { self.finish() }.
  -> strong closure cycle under ARC.

ANTI-PATTERN 7:
  Combine sink captures self; self owns AnyCancellable.
  -> retain cycle unless capture/cleanup policy correct.

ANTI-PATTERN 8:
  Timer closure weak self, but timer never invalidated.
  -> owner may release, but timer still consumes resources.

ANTI-PATTERN 9:
  Task weak self then strong guard before infinite await.
  -> may keep self alive until task ends, possibly forever.

ANTI-PATTERN 10:
  Instruments Leaks finds nothing -> declare no memory issues.
  -> ARC cycles/cache/native memory may remain.

ANTI-PATTERN 11:
  Force GC every time app pauses to fix memory.
  -> hides ownership bug, may worsen performance, not guaranteed.

ANTI-PATTERN 12:
  Close all background work on view disappear.
  -> durable upload/draft sync may be lost.
~~~

### 20.7. Kết luận

**Phân tích memory leak, retain cycle và đối tượng sống quá lâu** bắt đầu từ một câu hỏi rất cụ thể: **“Đối tượng này còn được ai giữ sau khi vòng đời cần thiết đã kết thúc?”** Trên Android, tìm **GC root và strong reference path** từ singleton, Handler, coroutine, Flow, ViewModel hoặc view bindings tới Activity/Fragment View cũ. Trên iOS, tìm **strong cycles và owner paths** giữa controller, coordinator, closure, delegate, Timer, Combine và Swift Tasks. Không áp nguyên xi quy tắc GC của Kotlin sang ARC của Swift; cũng không giả weak reference tự cleanup mọi listeners.

Chẩn đoán đúng cần phân biệt **leak thực, cache được thiết kế có giới hạn, peak allocation, native/graphics memory và memory-pressure termination**. LeakCanary, Android Studio Profiler, Xcode Memory Graph và Instruments cung cấp những góc nhìn bổ trợ; một dòng log `deinit`, một ảnh heap hoặc một chỉ số RAM không đủ kết luận. Các tác vụ domain cần bền như upload offline phải được tách khỏi **UI owner**, vừa giải phóng màn hình đúng thời điểm vừa không mất dữ liệu khi người dùng đóng màn hình.

Với ma trận **L01–L72** và bài thực hành FieldNotes, người học có thể tái hiện lỗi từ **listener count → reference graph → lifecycle cleanup → functional regression test**, rồi báo rõ điều đã chứng minh ở tầng unit, instrumentation, profiler, native và security. Một bản sửa tốt không chỉ làm đồ thị memory thấp hơn: nó **cắt đúng cạnh ownership sai, giữ hành vi hợp lệ, không gây crash mới và có bằng chứng lặp lại được**.
