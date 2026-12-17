# Tìm đối tượng bị giữ sai vòng đời từ heap dump

## Mục tiêu học tập

Bài học thuộc chương **Chẩn đoán lỗi** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose; quản lý màn hình bằng ViewModel, luồng dữ liệu; lưu ghi chú bằng Room; đồng bộ ngoại tuyến và công việc nền qua WorkManager; kiểm thử, đo hiệu năng và phát hành qua Google Play.

Bài tập trung vào một kỹ năng: **tìm ra đối tượng đáng lẽ đã hết vòng đời nhưng vẫn được một đối tượng sống lâu hơn tham chiếu, bằng chứng minh họa từ heap dump**. Ví dụ xuyên suốt là ứng dụng **Sổ tay học tập**, có màn hình danh sách ghi chú (Compose), màn hình chi tiết dùng Fragment/XML, ViewModel/StateFlow, Room và Worker đồng bộ.

Sau bài, bạn có thể:

1. Phân biệt **bộ nhớ lớn nhưng hợp lệ**, **đối tượng đang chờ GC**, **giữ lại có chủ đích** và **memory leak do sai vòng đời**.
2. Đọc các khái niệm **GC root**, **strong reference**, **reachability**, **reference path**, **shallow size**, **retained size** và **dominator**.
3. Tái tạo một tình huống nghi rò rỉ theo các bước có thể lặp lại; thu heap dump từ Android Studio Memory Profiler.
4. Lọc đối tượng Activity/Fragment/View/lambda, so sánh instance count và tìm đường tham chiếu giữ chúng sống.
5. Từ đường giữ tham chiếu, chỉ rõ **ai sở hữu**, **ai phải giải phóng**, **lifecycle boundary** nào đã bị vượt và **điểm sửa** ở code.
6. Chẩn đoán các lỗi phổ biến: singleton giữ Activity, Fragment giữ View Binding sau `onDestroyView`, callback/listener không unregister, coroutine/Flow collection sai scope, Handler Runnable giữ màn hình, Compose effect không dispose.
7. Phân biệt đối tượng sống hợp lệ vì navigation back stack, configuration change, retained ViewModel, in-flight task hoặc test chưa đạt trạng thái quiescent.
8. Sửa leak mà không làm hỏng chức năng và không dùng `System.gc()`, `WeakReference` hay `clear()` tràn lan như giải pháp mặc định.
9. Kiểm chứng trước/sau bằng cùng kịch bản và bằng chứng: đường GC root biến mất, số instance cũ không tăng lặp, listener được remove, màn hình vẫn sử dụng bình thường.
10. Xác định dữ liệu cần tránh chia sẻ trong heap dump: token đăng nhập, ghi chú, URI ảnh và dữ liệu riêng tư khác.
11. Giải bài thực hành có sơ đồ reference chain, số liệu minh họa, phân biệt false positive và đề xuất test regression.

**Nguyên tắc trung tâm:** *Heap dump không tự kết luận “đây là leak”. Nó cho biết đối tượng nào còn reachable tại thời điểm chụp. Người phân tích phải đối chiếu đường tham chiếu với vòng đời mà đối tượng đó **đáng lẽ** đã kết thúc.*

---

## 1. Bộ nhớ lớn chưa chắc là leak

### 1.1. Định nghĩa rò rỉ do sai vòng đời

Trong ứng dụng Android, một đối tượng bị giữ sai vòng đời khi:

- Nó **đáng lẽ không còn cần thiết** sau một sự kiện rõ ràng, như Activity bị finish, Fragment đã phá hủy View, hoặc một composition đã rời cây UI.
- Một đối tượng khác **sống lâu hơn** vẫn giữ tham chiếu mạnh tới nó.
- Vì còn reachable qua chuỗi tham chiếu tới **GC root**, Garbage Collector không thể thu hồi nó.
- Tình trạng không được giải quyết trong khoảng quan sát thích hợp (sau callback/transition/GC hợp lệ), có thể khiến số đối tượng cũ và bộ nhớ tăng sau các vòng thao tác.

Ví dụ:

~~~text
Người dùng:
  1. Mở NoteDetailFragment.
  2. Thoát màn hình; onDestroyView() đã chạy.
  3. Mở và thoát 20 lần.

Sai:
  Một singleton có danh sách listeners.
  Mỗi lần mở, Fragment thêm listener mới.
  Không lần nào remove listener.

Sau 20 vòng:
  20 listener còn trong singleton.
  Listener giữ Fragment hoặc View.
  GC không thể thu hồi các đối tượng đó.
~~~

Nhưng nếu chỉ thấy 20 `NoteEntity` trong Room hoặc cache ảnh có giới hạn, **chưa có bằng chứng** đây là leak. Các đối tượng ấy có thể được giữ có chủ đích.

### 1.2. Phân biệt bốn hiện tượng

| Hiện tượng | Ví dụ | Kết luận |
|---|---|---|
| **Còn dùng hợp lệ** | Activity đang hiển thị, Fragment nằm trong navigation back stack đúng thiết kế | Không phải leak chỉ vì còn reachable |
| **Chưa được thu gom** | View không còn reference nhưng GC chưa chạy | Chưa đủ bằng chứng leak |
| **Cache có chủ đích** | LRU bitmap cache giữ ảnh còn dùng, có giới hạn và cơ chế eviction | Có thể bình thường; đánh giá cache policy |
| **Sai vòng đời** | `object ListenerHub` giữ callback của Fragment đã `onDestroyView()` | Nghi leak; cần xem đường tham chiếu và lifecycle |

Một đỉnh đồ thị bộ nhớ xuất hiện sau khi mở ảnh không đủ để kết luận rò rỉ. Có thể đó là allocation tạm, native image memory, backing buffer hoặc cache. Ngược lại, một đối tượng Java rất nhỏ vẫn có thể là đầu mối giữ cả cây View lớn.

### 1.3. Vòng đời cần so sánh

~~~mermaid
flowchart TD
    Process[Process / Application] --> Session[User session / Repository]
    Session --> Activity[Activity]
    Activity --> Fragment[Fragment instance]
    Fragment --> View[Fragment View tree]
    Activity --> VM[ViewModelStore / ViewModel]
    Process --> Worker[WorkManager / Worker]
    View --> Bind[Binding và listeners]
    Note[Room entities / Flow] --> VM
~~~

Sơ đồ này mô tả những quan hệ thường gặp, **không phải** lúc nào cũng là chuỗi tham chiếu thực trong heap. Điểm cần nhớ:

- `Application` thường sống suốt process.
- `Activity` cũ bị hủy sau rotation không nên còn bị giữ vô hạn bởi singleton.
- `Fragment` có thể còn ở back stack, nhưng **View của Fragment** thường phải được thả sau `onDestroyView()`.
- `ViewModel` sống qua configuration change có chủ đích và hết vòng đời khi owner/`ViewModelStore` bị clear.
- `WorkManager` và `CoroutineWorker` có thể tiếp tục hợp lệ khi màn hình đóng; **không** được giữ View/Activity của màn hình trong Worker lâu dài.
- `Room`/Repository có thể là application scope; các luồng dữ liệu và callback UI gắn vào chúng phải tuân theo lifecycle của consumer.

---

## 2. Heap dump thực sự chứa gì?

### 2.1. Đồ thị đối tượng tại một thời điểm

Heap dump là một **snapshot** thể hiện các object được runtime ghi nhận cùng quan hệ tham chiếu ở thời điểm chụp. Android Studio có thể phân tích các class instances, allocations, reference paths và size theo phiên bản IDE/runtime. Một số công cụ có thể hiển thị hoặc xử lý file **HPROF**; định dạng và cách lưu chuyển đổi có thể khác theo Android/IDE.

~~~mermaid
flowchart LR
    Root[GC Root] --> S[Singleton / static field]
    S --> L[Listener list]
    L --> C[Callback lambda]
    C --> F[Old Fragment]
    F --> B[View Binding]
    B --> V[Root View + descendants]
    V --> M[Bitmaps / drawables]
~~~

Trong hình, **mỗi mũi tên** là một quan hệ giữ tham chiếu mạnh giả định. Nếu GC có thể đi từ root đến Fragment cũ qua toàn bộ chuỗi, Fragment sẽ không thể được thu hồi ở thời điểm đó.

### 2.2. GC root

**GC root** là điểm bắt đầu mà GC xem là sống. Một số nguồn gốc thường gặp:

- Static fields/class roots; singleton giữ object.
- Thread và stack-local references của thread đang chạy.
- JNI/global/native roots và các reference liên quan framework.
- Những root nội bộ của VM/runtime.

**Không** xem mọi object trong heap là GC root. Đối tượng A giữ B chỉ là một cạnh; cần có đường từ một root tới A để B còn sống.

### 2.3. Strong reference, weak reference và SoftReference

~~~kotlin
class LeakyHolder {
    var activeActivity: android.app.Activity? = null
}

object BadGlobalStore {
    var lastView: android.view.View? = null
}
~~~

Hai trường trên là **strong references**: chừng nào holder còn reachable và trường chưa về null, object được trỏ tới có thể còn reachable.

`WeakReference<T>` không ngăn GC thu hồi đối tượng chỉ vì weak reference. Nhưng dùng weak reference để “vá” một lifecycle bug thường che giấu sai thiết kế: listener vẫn được đăng ký, callback vẫn đến sau khi màn hình biến mất, và cleanup logic không diễn ra. **Giải pháp chính** là giải phóng đúng owner, không chỉ giảm độ mạnh tham chiếu.

### 2.4. Shallow size khác retained size

- **Shallow size:** dung lượng trực tiếp của một object (các field/header của object, theo cách profiler tính).
- **Retained size:** lượng bộ nhớ sẽ có thể được giải phóng nếu object đó bị loại bỏ khỏi đồ thị reachable theo **quan hệ thống trị** và các đối tượng phụ thuộc; thường gồm nhiều object con mà nó giữ độc quyền.
- **Dominator:** object A dominates B nếu **mọi đường từ GC root đến B** đều đi qua A. Khi A mất, B có thể không còn reachable nếu không có đường khác.

Ví dụ giả định:

~~~text
Single callback lambda: shallow = 80 B
Fragment:             shallow = 160 B
View tree:            retained through this path = 8.2 MiB

Một lambda rất nhỏ có thể gián tiếp giữ View tree lớn.
Không được kết luận "lambda chỉ 80 B nên không đáng sửa".
~~~

**Chú ý:** retained size không phải phép cộng đơn giản số byte của tất cả object reachable từ A. Nếu B được giữ từ một đường độc lập khác, A có thể **không dominates B**, nên B không thuộc retained set của A. Hai retained sizes có thể không cộng được vì overlap, shared caches và sự khác nhau trong cách profiler thống kê.

### 2.5. Reference path và đường ngắn nhất

Profiler có thể hiển thị các **reference path to GC roots**; một đường đủ để chứng minh object còn reachable, nhưng **không nhất thiết là đường duy nhất**. Một số công cụ chọn đường ngắn nhất/đường đi được ưu tiên để hiển thị.

~~~text
GC Root: static class
  ↳ DiagnosticsBus.INSTANCE
  ↳ DiagnosticsBus.listeners (ArrayList)
  ↳ element[0] (callback lambda)
  ↳ this$0 (NoteDetailFragment)
  ↳ _binding (FragmentNoteDetailBinding)
  ↳ root (ConstraintLayout)
~~~

Đường này gợi nghi ngờ `DiagnosticsBus` đăng ký callback mà không gỡ khi View của Fragment bị hủy. Nhưng cần xác minh Fragment có đúng đang ở lifecycle nào và callback được đăng ký ở đâu.

### 2.6. Leak không nhất thiết làm Java heap tăng mãi

Khi Bitmap/Media/Graphics dùng native allocation, graph Java có thể giữ **wrapper** và owner nhưng phần native bytes được ghi nhận trong vùng nhớ khác. Java heap dump không thay mọi chỉ số **PSS, RSS, native heap, graphics memory**. Bài này tập trung rò rỉ **Java/Kotlin object references**; khi biểu đồ memory tăng mà heap object graph không giải thích, phải mở rộng sang native allocations/graphics/profiler khác.

---

## 3. Từ hiện tượng đến giả thuyết có thể kiểm chứng

### 3.1. Triệu chứng thường gặp trong Sổ tay

| Triệu chứng | Giả thuyết ban đầu | Cần bằng chứng |
|---|---|---|
| Mở/đóng màn hình chi tiết 30 lần thì bộ nhớ tăng liên tục | Listener giữ Fragment/View cũ | Nhiều `NoteDetailFragment` hoặc view trees thuộc phiên đã đóng và đường GC root |
| Xoay màn hình liên tiếp làm `NoteEditorActivity` cũ còn sống | Singleton giữ Activity context | Đường static field → old Activity |
| Đi khỏi Compose screen nhưng callback vị trí vẫn đến | Effect không unregister listener | Registry → lambda/composition state sau dispose |
| Background sync đang chạy thì màn hình vẫn còn trong heap | Worker/Repository giữ callback UI | Xem owner và chain; không coi worker sống là leak tự thân |
| Mở ảnh lớn gây memory spike | Bitmap cache hoặc decoding | Cache policy, retained graph, native memory; **chưa kết luận leak** |
| ViewModel còn sau rotate | ViewModelStore giữ theo thiết kế | Kiểm tra owner còn tồn tại; thường hợp lệ |

### 3.2. Đặt giả thuyết theo vòng đời

Không viết “memory leak vì object vẫn tồn tại” chung chung. Viết có thể bác bỏ:

> “Sau khi `NoteDetailFragment.onDestroyView()` đã chạy và không còn view hiển thị, `FragmentNoteDetailBinding` của view cũ phải không còn được giữ từ fragment; hiện heap có đường `Singleton → listener → Fragment → _binding → old view`.”

Giả thuyết này nêu rõ **mốc lifecycle** và **đường giữ**. Nếu test chứng minh `onDestroyView()` chưa gọi hoặc fragment vẫn có View vì thực ra chưa rời màn hình, giả thuyết phải sửa.

### 3.3. Một lỗi, một kịch bản lặp lại

~~~text
Precondition:
  Sổ tay đã đăng nhập A, có note-17.
  Mở màn hình danh sách.

Action:
  Mở chi tiết note-17.
  Bấm Back để pop màn hình chi tiết.
  Đợi transition/animation kết thúc.
  Lặp 10 lần.

Observation:
  Đếm old Fragment/View instances sau GC và heap dump.
  Tìm reference paths của old views.
  Kiểm tra listener registry count (ở debug/test).

Control:
  Giữ nguyên cùng note, cùng thao tác,
  cùng build/runtime và tương đương thời điểm đo.
~~~

Thử “mở 10 màn hình khác nhau, đồng bộ 5 lần, xoay 3 lần và chụp ảnh” trong một lượt sẽ làm khó truy tìm nguyên nhân. Nên tách từng thay đổi.

---

## 4. Thu heap dump có thể so sánh được

### 4.1. Điều kiện trước khi chụp

Để có kết quả hữu ích, hãy ghi lại:

- **Build:** debug/internal build, package name, commit hoặc version; tránh tối ưu hóa/obfuscation khác nhau giữa lần trước và lần sau khi sửa.
- **Thiết bị:** emulator hoặc máy thật, Android API level, RAM, kiến trúc CPU, phiên bản Android Studio.
- **Quy trình:** cùng note, cùng màn hình, cùng số lần mở/đóng, cùng trạng thái mạng và đăng nhập.
- **Mốc vòng đời:** kiểm tra log có `onDestroyView()` hoặc `onDestroy()` như kỳ vọng; đừng chỉ giả định vì người dùng bấm Back.
- **Nhiễu:** ảnh/cache/đồng bộ nền có thể làm tăng allocation hợp lệ; nếu muốn đo một lỗi UI, tắt các hành vi không liên quan trong test build.
- **Thông tin nhạy cảm:** dùng tài khoản, ghi chú và token giả; không để dữ liệu người dùng thật đi vào HPROF phân tích.

**Cẩn thận với log:** để theo dõi lifecycle, có thể ghi `System.identityHashCode(this)` và tên class ở debug build; tránh log nội dung ghi chú, access token, vị trí hoặc URI chứa thông tin nhạy cảm. Identity hash chỉ giúp tương quan trong một process, không phải định danh bền vững.

### 4.2. Quy trình Android Studio Memory Profiler

Tên nút và cách bố trí có thể thay đổi theo Android Studio/Android API. Với bản IDE hỗ trợ heap dump:

1. Chạy build có thể debug/profiling trên emulator hoặc thiết bị test; chọn **đúng process** của Sổ tay, đặc biệt khi ứng dụng có process phụ.
2. Mở **Profiler** (thường trong *View → Tool Windows → Profiler*) và chọn tiến trình cần quan sát.
3. Tìm công cụ memory/memory profiler, tùy phiên bản sẽ hiển thị hành động dạng **Capture heap dump**, **Dump Java heap** hoặc tương đương.
4. Dùng ứng dụng để tái tạo scenario: mở NoteDetailFragment rồi pop, đợi animation và bất kỳ thao tác cleanup/callback có hạn đã kết thúc.
5. Chụp **baseline** trước khi lặp thao tác, sau đó chụp dump **sau 10–30 vòng**; nếu muốn so trước/sau bản sửa, giữ tương đương kịch bản.
6. Khi cần, yêu cầu GC qua công cụ profiler được hỗ trợ và đợi ổn định; **không** cho rằng một lần GC bảo đảm mọi object collectible đã biến mất ngay.
7. Ở dump, lọc **classes/instances** như `NoteDetailFragment`, `NoteEditorActivity`, `FragmentNoteDetailBinding`, `RecyclerView`, `ImageView`, lambda có tên liên quan, sau đó mở từng instance đáng ngờ.
8. Tìm thông tin kiểu **References**, **Retained Size**, **Path/Reference to GC Root**, **Dominators** tùy công cụ. Ghi lại chuỗi giữ thực tế, không chỉ số lượng object.
9. Sau khi sửa, **khởi động quy trình đo mới** với cùng điều kiện và xem đường giữ bất thường có biến mất không.

**Lưu ý thuật ngữ giao diện:** các phiên bản Profiler có thể cung cấp Memory Allocations, Heap Dump và các nhóm ứng dụng/heap khác nhau; nếu không thấy đúng một nút, tìm chức năng tương đương trong công cụ của phiên bản đang dùng. Tránh báo lỗi “Android Studio không hỗ trợ heap dump” chỉ vì tên UI khác ảnh chụp màn hình của tutorial cũ.

### 4.3. Dùng “force GC” để giảm nhiễu, không dùng làm giải pháp

`System.gc()` là **yêu cầu/gợi ý** cho runtime, không phải bảo đảm rằng mọi object đủ điều kiện sẽ bị thu gom vào đúng mốc. Dù analyzer có tính năng force GC trước khi chụp, cần đánh giá thời điểm: một callback đang chạy, transition chưa hoàn tất hoặc một cache được giữ có chủ đích có thể làm object sống hợp lệ.

Không đưa `System.gc()` vào production mỗi khi rời Fragment để “sửa leak”. Nếu đường strong reference vẫn còn, GC nhiều lần cũng không thể xóa đối tượng. Nếu object đã unreachable mà GC chưa chạy, đó không tự động là leak.

### 4.4. Trình tự thu thập có đối chứng

~~~mermaid
flowchart TD
    Start[Khởi động app test, vào màn hình ổn định] --> Base[Capture baseline và ghi environment]
    Base --> Cycle[Open -> pop NoteDetail 15 lần]
    Cycle --> Settle[Đợi lifecycle/transition kết thúc]
    Settle --> Heap[Capture heap dump]
    Heap --> Query[Filter classes và chọn old instances]
    Query --> Root[Truy reference path tới GC root]
    Root --> Expected{Đáng lẽ owner đã hết vòng đời?}
    Expected -->|Chưa| Control[Điều chỉnh test / đợi đúng mốc]
    Expected -->|Rồi| Hyp[Đặt giả thuyết root giữ sai]
    Hyp --> Fix[Sửa đúng cleanup/ownership]
    Fix --> Again[Chạy lại cùng scenario, dump lần mới]
    Again --> Compare[So graph, lifecycle, chức năng]
~~~

**Không** so trực tiếp `dump A` chụp sau mở 2 màn hình với `dump B` chụp sau tạo 50 bitmap và chạy 3 workers, rồi quy chênh lệch cho thay đổi code vừa sửa.

### 4.5. Bảng ghi chép mẫu

| Trường | Trước sửa | Sau sửa |
|---|---|---|
| Build, thiết bị, API level | `debug-A`, emulator API X | `debug-B`, cùng emulator/API |
| Hành động | Mở/pop NoteDetail 15 lần | Cùng 15 lần |
| Lifecycle xác minh | `onDestroyView()` ×15 | `onDestroyView()` ×15 |
| Old binding instances còn reachable qua registry | 15 (giả định) | 0 sau khi quiescent/GC (giả định) |
| `DiagnosticsBus.listeners` | 15 | 0 |
| Đường root tới old binding | Singleton → listener → Fragment → binding | Không còn đường qua registry |
| Ghi chú Room | Không mất | Không mất |
| UI quay lại NoteDetail | Hoạt động, nhưng giữ cũ | Hoạt động và listener nhận đúng |

**Lưu ý:** con số trong bảng chỉ là **bằng chứng minh họa**, không phải số đo đã thực hiện trên máy của người học. Ở thiết bị thực, một vài object có thể còn sống tạm thời; hãy xem lifetime và đường giữ, không áp điều kiện “mọi instance phải bằng 0 tức thì” một cách máy móc.

### 4.6. Tệp heap dump chứa dữ liệu nhạy cảm

Một heap snapshot có thể chứa:

- Note title/body, chuỗi văn bản đã nhập, metadata Room entities.
- Access token, cookie/session state, mật khẩu nếu ứng dụng xử lý sai.
- Thông tin tài khoản, URL, vị trí, nội dung JSON API/response.
- Tên file ảnh và các object giữ reference tới tệp.

Vì vậy **không đính kèm HPROF công khai** vào issue tracker, không tải lên dịch vụ phân tích ngoài nếu chưa được tổ chức cho phép, và không chia sẻ qua chat/kho công khai. Dùng dữ liệu giả trong test, giới hạn quyền truy cập, xoá bản dump theo retention policy sau khi chẩn đoán. Không xem việc “chỉ phân tích memory” là miễn yêu cầu bảo vệ dữ liệu.

---

## 5. Lần theo reference path: từ dấu hiệu đến thủ phạm

### 5.1. Đọc instance, không chỉ đọc class name

Một danh sách class `NoteDetailFragment (16 instances)` chưa đủ. Cần phân biệt:

- **Instance đang hiển thị** — hợp lệ.
- **Instance nằm trong navigation back stack** — có thể hợp lệ; riêng **view** khi rời màn hình cần được đánh giá theo `onDestroyView`.
- **Instance cũ đã có `onDestroy()`** nhưng còn reachable lâu sau cleanup — nghi leak cao hơn.
- **Instance trong leak demo/test harness** — có thể do test giữ chứ không phải production code.
- **Instance đã unreachable nhưng chưa được GC** — cần thời điểm quan sát phù hợp.

Chọn một instance **cụ thể** và kiểm tra object ID/identity, các field, reference chain, lifecycle log.

### 5.2. Sơ đồ reference path mẫu

~~~text
GC ROOT: static field
  └── com.example.notes.DiagnosticsBus.INSTANCE
      └── listeners: java.util.ArrayList
          └── element[7]: NoteDetailFragment$onViewCreated$listener
              └── this$0: NoteDetailFragment@old-7
                  └── _binding: FragmentNoteDetailBinding
                      └── root: ConstraintLayout
                          ├── toolbar
                          ├── RecyclerView
                          └── preview: ImageView
                              └── drawable / bitmap
~~~

Cách diễn giải từng đoạn:

1. `GC ROOT: static field` cho biết đường bắt đầu ở một đối tượng sống theo process.
2. `DiagnosticsBus.INSTANCE` là singleton sống lâu.
3. `listeners` là collection giữ callback chưa gỡ.
4. `element[7]` là callback bị giữ; tên lớp lambda do compiler sinh có thể khác giữa phiên bản Kotlin/R8.
5. `this$0` là một field tham chiếu tới Fragment tạo callback; **không** phải local var do người lập trình chủ động đặt.
6. `_binding` có giá trị không null dù log đã xác nhận `onDestroyView()`.
7. Cây View cũ theo sau binding có thể chiếm nhiều bộ nhớ và giữ `Context`.

**Giả thuyết:** callback được add trong `onViewCreated` mà không remove khi `onDestroyView`; đồng thời binding chưa clear. Cần kiểm tra code tương ứng.

### 5.3. “Tôi tìm thấy một root path” chưa đủ

Một object có thể có **nhiều** incoming references:

~~~text
Root A → DiagnosticsBus.listeners → callback → Fragment
Root B → SomeDebugOverlay.lastFragment → Fragment
Root C → BackgroundJob.resultHandler → Fragment
~~~

Nếu chỉ remove listener của Root A nhưng Root B vẫn giữ Fragment, đối tượng có thể vẫn sống. Sau sửa, **chụp lại** và kiểm tra xem còn path khác hay không. Một path gợi ý nơi sửa đầu tiên, không chứng minh duy nhất một root giữ.

### 5.4. Ưu tiên vị trí “sống lâu giữ sống ngắn”

Khi xem graph dài, tìm **cạnh đầu tiên vượt quá lifetime hợp lệ**:

~~~text
Application singleton     [Process lifetime]
   ↓ giữ listener
Fragment callback         [View/session lifetime]
   ↓ giữ
Fragment View Binding     [View lifetime]
~~~

Lỗi không phải do GC “không dọn RecyclerView”; lỗi là **đăng ký listener scope dài hơn lifetime của View**. Thường cách sửa tốt nhất là huỷ đăng ký ở lifecycle boundary, không phải xoá tham chiếu ở mọi leaf của cây View.

### 5.5. Shallow size, retained size và dominator

Giả sử một dump minh họa có:

| Object | Shallow size | Retained size do profiler ước tính | Gợi ý |
|---|---:|---:|---|
| `SyncStatusListener` lambda | 64 B | 10.6 MiB | Lambda giữ Fragment và View tree |
| `NoteDetailFragment` cũ | 192 B | 10.5 MiB | Owner screen bị giữ |
| `FragmentNoteDetailBinding` | 48 B | 10.3 MiB | Binding giữ cây View |
| `ImageView` | 1.3 KiB | 5.0 MiB | Có thể giữ drawable/bitmap |
| `NoteRepository` singleton | 160 B | 6.2 MiB | Có thể là cache hợp lệ; kiểm graph |

Các số liệu đều **giả định** để minh họa cách đọc, không phải số liệu benchmark. Đừng cộng `10.6 + 10.5 + 10.3` MiB thành lượng rò rỉ: các retained sets có thể **lồng nhau** hoặc overlap; còn công cụ tính theo dominator hierarchy. Thay vào đó xác định **root owner** và đối tượng lẽ ra đã không còn sống.

### 5.6. Khi GC root là thread hoặc JNI

Không phải mọi leak đều có static field rõ ràng. Ví dụ:

~~~text
GC root: Java Thread
  → TaskQueue / ScheduledFuture
  → delayed Runnable
  → NoteEditorActivity (destroyed)
~~~

Hoặc:

~~~text
GC root: JNI global reference
  → SDK native wrapper
  → Java callback
  → destroyed Activity
~~~

Với thread/in-flight work, hãy xem **thời hạn thật**: một HTTP call đang hoàn thành có thể tạm giữ callback. Nếu request/handler không bao giờ được hủy hoặc cache callbacks không giới hạn sau khi UI kết thúc, mới rõ tính chất leak. JNI roots do SDK quản lý có thể cần API `close()/dispose()/unregister` theo hợp đồng của SDK.

---

## 6. Lỗi Fragment giữ View Binding sai vòng đời

### 6.1. Vì sao Fragment và View có lifecycle khác nhau?

Một `Fragment` có thể vẫn tồn tại trong navigation back stack sau khi `onDestroyView()`, nhưng **View hierarchy** đã bị hủy để tiết kiệm tài nguyên. Khi màn hình được tạo lại, Fragment có thể tạo **View mới**.

~~~text
Fragment instance:
  onCreate() ----------------------------- onDestroy()
      │                                        │
      └── onCreateView() → onViewCreated()     │
                │             │                │
                └────────→ onDestroyView()     │
                       (View lifetime kết thúc)
~~~

Nếu Fragment giữ field `binding` tham chiếu View cũ sau `onDestroyView()`, View tree cũ có thể bị giữ **dù Fragment còn sống hợp lệ**. Đây là **view lifecycle leak**, không cần Fragment phải bị hủy hoàn toàn mới được coi là lỗi.

### 6.2. Ví dụ cố ý sai

~~~kotlin
class NoteDetailFragment :
    Fragment(R.layout.fragment_note_detail) {

    // SAI: lateinit không được clear sau khi View bị destroy.
    private lateinit var binding:
        FragmentNoteDetailBinding

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        binding = FragmentNoteDetailBinding.bind(view)

        // SAI: callback giữ Fragment, được đăng ký
        // vào singleton nhưng không bao giờ remove.
        DiagnosticsBus.addListener { message ->
            binding.statusLabel.text = message
        }
    }
}
~~~

Vì callback dùng field `binding`, lambda có thể bắt tham chiếu `this` của Fragment. Khi `DiagnosticsBus` sống bằng process lifetime, graph có thể là:

~~~text
Static GC root
  -> DiagnosticsBus.listeners
  -> lambda { binding.statusLabel.text = ... }
  -> old NoteDetailFragment
  -> binding
  -> old root View
~~~

Đây là **hai vấn đề** cùng lúc:

1. Listener không được unregister nên giữ Fragment sau khi Fragment thực sự đã hết vòng đời.
2. `binding` không clear ở `onDestroyView()` nên giữ **View cũ** ngay cả khi Fragment vẫn còn ở back stack.

Chỉ gỡ listener mà quên clear binding có thể vẫn giữ old View nếu Fragment còn sống. Chỉ clear binding nhưng quên unregister có thể vẫn giữ Fragment cũ và tiếp tục gọi callback vô nghĩa. Cần xử lý **cả hai lifetimes**.

### 6.3. Contract listener minh họa

~~~kotlin
interface SyncStatusSource {
    fun addListener(
        listener: (String) -> Unit
    )

    fun removeListener(
        listener: (String) -> Unit
    )
}
~~~

Ở project thật, `SyncStatusSource` có thể là abstraction cho kết quả đồng bộ hoặc SDK callback. Nên inject object này qua DI thay vì import trực tiếp singleton; như vậy test có thể đếm listeners và giả lập sự kiện.

### 6.4. Sửa đúng View Binding và callback

~~~kotlin
import android.os.Bundle
import android.view.View
import androidx.fragment.app.Fragment

class NoteDetailFragment(
    private val statusSource: SyncStatusSource
) : Fragment(R.layout.fragment_note_detail) {

    private var _binding:
        FragmentNoteDetailBinding? = null

    private val binding:
        FragmentNoteDetailBinding
        get() = checkNotNull(_binding) {
            "Binding is only valid from onCreateView " +
                "until onDestroyView"
        }

    private var statusListener:
        ((String) -> Unit)? = null

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        _binding = FragmentNoteDetailBinding.bind(view)

        val listener: (String) -> Unit = { message ->
            // Callback chỉ sửa View khi lifecycle còn View.
            _binding?.statusLabel?.text = message
        }

        statusListener = listener
        statusSource.addListener(listener)
    }

    override fun onDestroyView() {
        // Cleanup thuộc đúng vòng đời View.
        statusListener?.let(statusSource::removeListener)
        statusListener = null

        // Nếu RecyclerView/ListAdapter có adapter/listener giữ
        // View hoặc lifecycle owner, detach theo nhu cầu.
        _binding?.notesList?.adapter = null

        _binding = null
        super.onDestroyView()
    }
}
~~~

**Đây là snippet về ownership**, không phải Fragment constructor nên copy nguyên vào production: Android có thể recreate Fragment bằng public no-arg constructor. Hãy inject `statusSource` qua FragmentFactory/Hilt hoặc lifecycle-safe injection theo kiến trúc dự án; đừng ép Fragment phụ thuộc constructor tùy ý nếu không kiểm soát recreation.

Tại `onDestroyView()`:

- Gỡ đúng **cùng instance listener** đã add; không tạo lambda mới khi gọi remove.
- Đặt `statusListener=null` để Fragment không giữ callback dư.
- Đặt `_binding=null` để thả old View.
- Detach adapter nếu adapter/recycler references gây giữ view/observer sai lifetime; **không** cần xóa toàn bộ list data trong ViewModel.
- Nếu source phát callback trên background thread, không trực tiếp sửa View; cần dispatch UI/lifecycle hợp lệ. Ví dụ trên giả định source gọi trên main thread.
- Nếu callback được phát trong khi unregister, listener code vẫn nên an toàn; đây là lý do dùng `_binding?` và kiểm tra lifecycle.

### 6.5. Sửa thiết kế tốt hơn: quan sát Flow theo viewLifecycleOwner

Nếu `SyncStatusSource` có thể cung cấp `Flow<String>`, hãy tránh tự quản lý listener ở UI khi không cần:

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)
    _binding = FragmentNoteDetailBinding.bind(view)

    viewLifecycleOwner.lifecycleScope.launch {
        viewLifecycleOwner.repeatOnLifecycle(
            Lifecycle.State.STARTED
        ) {
            viewModel.syncStatus.collect { status ->
                // Chỉ chạy khi View lifecycle STARTED trở lên.
                binding.statusLabel.text = status
            }
        }
    }
}

override fun onDestroyView() {
    _binding = null
    super.onDestroyView()
}
~~~

Ví dụ trên là hai override trích riêng để so sánh, **không đặt đồng thời** với bản callback phía trên trong cùng class. `viewLifecycleOwner.lifecycleScope` bị cancel khi View destroyed; `repeatOnLifecycle(STARTED)` hủy/restart phần collect theo trạng thái START/STOP. Quan sát dữ liệu vẫn được giữ trong ViewModel/Repository, nhưng consumer UI không tiếp tục giữ cây View cũ sau `onDestroyView()`.

**Cẩn thận:** nếu bạn dùng `fragment.lifecycleScope` thay vì `viewLifecycleOwner.lifecycleScope` để collect và lambda captures `binding`, coroutine có thể sống qua thời điểm View destroyed khi Fragment còn ở back stack. Lỗi nằm ở **owner của collect**, không phải Flow tự nhiên gây leak.

### 6.6. RecyclerView, Adapter và callback

Một pattern dễ giữ View sai vòng đời:

~~~kotlin
// SAI: adapter được singleton giữ hoặc callback giữ old View.
object DebugAdapterHolder {
    var lastAdapter: RecyclerView.Adapter<*>? = null
}

override fun onViewCreated(view: View, state: Bundle?) {
    val adapter = NotesAdapter { noteId ->
        binding.statusLabel.text = noteId
    }
    binding.notesList.adapter = adapter
    DebugAdapterHolder.lastAdapter = adapter
}
~~~

Nếu adapter callback capture Fragment/binding và singleton giữ adapter, old View tree có thể bị giữ qua callback. Hướng sửa:

- Adapter thuộc screen/view lifetime, không đưa vào singleton toàn cục.
- Truyền event theo ID/value (`noteId`), không truyền `View`/`Activity` vào ViewModel/repository.
- Nếu callback cần trạng thái màn hình, giữ trong scope hợp lệ và detach adapter/observer khi View destroyed.
- Khi dùng `ListAdapter`, ảnh/cache lớn không nên do adapter giữ sau màn hình không dùng nữa.
- Không sửa bằng cách gọi `notifyDataSetChanged()`; đó là API cập nhật danh sách, không giải phóng một reference leak.

---

## 7. Singleton giữ Activity Context

### 7.1. Path điển hình trong heap

~~~text
GC Root: com.example.notes.CaptureDebugHolder class
  → CaptureDebugHolder.lastActivity
  → NoteEditorActivity@destroyed-3
  → window/decorView/fragmentManager/bitmap
~~~

Nếu `NoteEditorActivity.onDestroy()` đã chạy nhưng singleton `object` vẫn giữ `Activity` cũ, GC không thể thu hồi Activity theo đường này.

### 7.2. Code sai: giữ Activity toàn cục

~~~kotlin
object CaptureDebugHolder {
    var lastActivity: android.app.Activity? = null
}

class NoteEditorActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // SAI: singleton sống lâu hơn Activity.
        CaptureDebugHolder.lastActivity = this
    }
}
~~~

Với rotation, hệ thống tạo Activity mới. Nếu singleton chỉ giữ **Activity mới nhất**, nó có thể làm Activity cũ bị giữ cho tới khi bị thay thế; nhiều nơi lưu thành list/map có thể giữ tất cả phiên cũ. Không kết luận có “leak tăng vô hạn” nếu chỉ còn một reference cuối; nhưng vẫn là **lifetime violation** có thể gây tốn memory hoặc callback sai.

### 7.3. Sửa bằng dữ liệu thay cho View/Activity

~~~kotlin
data class EditorDebugSnapshot(
    val noteId: String,
    val screenName: String
)

object EditorDiagnostics {
    // Không lưu Activity, View hoặc Fragment.
    @Volatile
    var currentSnapshot: EditorDebugSnapshot? = null
}

class NoteEditorActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        EditorDiagnostics.currentSnapshot =
            EditorDebugSnapshot(
                noteId = intent.getStringExtra("note_id")
                    ?: "unknown",
                screenName = "NoteEditor"
            )
    }
}
~~~

Nếu mục đích là gọi API cần một `Context` có vòng đời process (như xây repository/app-wide service), dùng `applicationContext` khi API hỗ trợ và đúng nghĩa. **Không** thay mọi `Activity context` thành `applicationContext` tùy tiện: inflation theo theme, dialog/window, permission launch, navigation phải có owner phù hợp, và context ứng dụng không thay Activity trong những tình huống đó.

### 7.4. Không giải quyết bằng `WeakReference<Activity>` làm mặc định

~~~kotlin
// Có thể tránh giữ strong reference, nhưng vẫn là thiết kế
// cần cân nhắc: callback có chạy lúc UI đã biến mất?
val maybeActivity = WeakReference(activity)
~~~

Weak reference có thể hữu ích cho **observer/debug utility** không chi phối lifecycle, nhưng với listener cần dừng hoạt động đúng lúc, tốt hơn là **unregister**/cancel khi owner hết vòng đời. Dùng weak reference không thay thế ownership/cleanup.

### 7.5. Sửa lifecycle của dialog/window

Đừng lưu `Dialog` hoặc `PopupWindow` trong singleton. Các object này có thể giữ `Window`/`DecorView`/Activity context và gây `WindowLeaked` hoặc Activity retention. Đối với dialog thuộc screen, quản lý trong Fragment/DialogFragment/Compose và dismiss/dispose khi screen không còn; không “gỡ” Activity bằng cách giữ lại dialog để dùng cho Activity tiếp theo.

---

## 8. Delayed Runnable, Executor và coroutine giữ màn hình

### 8.1. Delayed Runnable giữ View theo thread/message queue

~~~kotlin
class NoteEditorActivity : AppCompatActivity() {
    private val handler =
        android.os.Handler(android.os.Looper.getMainLooper())

    fun showSavedLabelLater() {
        val label = findViewById<TextView>(
            R.id.saveStatus
        )

        // SAI nếu Activity bị finish trước 5 phút:
        // Runnable captures label -> Activity context.
        handler.postDelayed(
            { label.text = "Đã lưu" },
            5 * 60 * 1000L
        )
    }
}
~~~

Heap có thể xuất hiện:

~~~text
GC Root: Main thread
  → MessageQueue
  → Message.callback (Runnable)
  → captured TextView
  → mContext (old Activity)
~~~

**Thời hạn phân biệt:** nếu Runnable tự chạy sau đúng 5 phút rồi reference được giải phóng, đó là *temporary retention*; có thể vẫn gây tăng bộ nhớ không cần thiết và UI callback sai. Nếu mỗi lần mở màn hình tạo delayed callbacks và không bao giờ được hủy/handler loop lâu hơn, hậu quả nghiêm trọng hơn.

### 8.2. Sửa bằng lifecycleScope

~~~kotlin
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

fun showSavedLabelLater() {
    lifecycleScope.launch {
        delay(5 * 60 * 1000L)

        // Job bị cancel khi Activity destroyed, nên
        // không sửa View của Activity đã kết thúc.
        findViewById<TextView>(R.id.saveStatus)
            .text = "Đã lưu"
    }
}
~~~

Trong Fragment, dùng **`viewLifecycleOwner.lifecycleScope`** nếu công việc chỉ phục vụ View; không dùng `fragment.lifecycleScope` cho cập nhật View có thể bị destroy sớm. Với tác vụ cần sống lâu hơn màn hình (đồng bộ Room), đưa vào Repository/WorkManager thay vì giữ callback UI bằng một coroutine lâu dài.

### 8.3. Nếu vẫn cần Handler thì cancel đúng callback

~~~kotlin
private val handler =
    Handler(Looper.getMainLooper())

private val updateUi = Runnable {
    _binding?.statusLabel?.text = "Đã lưu"
}

override fun onDestroyView() {
    handler.removeCallbacks(updateUi)
    _binding = null
    super.onDestroyView()
}
~~~

Nếu tạo callback **mỗi lần** bằng lambda mới, phải lưu reference để `removeCallbacks` tìm đúng instance. `handler.removeCallbacksAndMessages(null)` có thể xóa **tất cả** callbacks trên handler dùng chung; chỉ dùng khi bạn thực sự sở hữu toàn bộ queue đó.

### 8.4. GlobalScope và applicationScope

~~~kotlin
// SAI cho tác vụ cập nhật UI:
GlobalScope.launch {
    repository.longRequest()
    binding.statusLabel.text = "Xong"
}
~~~

`GlobalScope` không bị cancel khi View destroyed và lambda có thể capture Fragment/binding. Nếu tác vụ chỉ thuộc màn hình, dùng view lifecycle scope. Nếu nhiệm vụ cần tiếp tục và chịu process death, đưa tác vụ vào WorkManager/Room outbox với dữ liệu serializable; **không truyền Fragment/View/callback UI** vào Worker.

**ApplicationScope** có thể hợp lý cho việc sống theo process, nhưng callback bên trong nó vẫn không được giữ Activity/View nếu không có cơ chế unsubscribe. Đổi scope không tự động chữa một chain memory leak.

---

## 9. Jetpack Compose: rò rỉ listener không xuất hiện dưới tên View Binding

### 9.1. Composition có vòng đời riêng

Trong UI Compose, một Composable có thể được thực thi **nhiều lần** khi state thay đổi. Vì vậy đặt side effect dạng đăng ký listener trực tiếp trong phần thân là sai:

~~~kotlin
@Composable
fun BadSyncStatus(
    source: SyncStatusSource,
    onStatus: (String) -> Unit
) {
    // SAI: recomposition có thể gọi lại nhiều lần.
    // Mỗi lần thêm một lambda, không có remove.
    source.addListener { message ->
        onStatus(message)
    }
}
~~~

Nếu `source` sống theo Application, callback có thể giữ `onStatus`, lambda, state và đối tượng UI/caller liên quan. Heap có thể chứa nhiều lambda của cùng Composable dù màn hình đã rời composition.

### 9.2. Sửa với DisposableEffect

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberUpdatedState

@Composable
fun SyncStatusObserver(
    source: SyncStatusSource,
    onStatus: (String) -> Unit
) {
    // Luôn dùng callback mới nhất mà không phải
    // unregister/re-register mỗi lần recomposition.
    val currentOnStatus by rememberUpdatedState(onStatus)

    DisposableEffect(source) {
        val listener: (String) -> Unit = { message ->
            currentOnStatus(message)
        }

        source.addListener(listener)

        onDispose {
            source.removeListener(listener)
        }
    }
}
~~~

**Điểm cần kiểm chứng bằng heap và unit test:**

- `source.addListener` chỉ xảy ra khi effect được thiết lập hoặc key đổi, không mỗi recomposition.
- Khi Composable rời composition, `onDispose` được gọi và remove **đúng listener instance**.
- `rememberUpdatedState` bảo đảm listener dùng callback hiện tại; nó không phải cơ chế tự unregister.
- Nếu `source` thay đổi, effect cũ dispose trước khi listener mới được đăng ký theo semantics.
- Nếu callback chạy từ thread khác, phải phối hợp dispatch phù hợp; không được sửa Compose state/UI tùy tiện trên một callback thread không kiểm soát.

### 9.3. LaunchedEffect và scope của collector

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import kotlinx.coroutines.flow.Flow

@Composable
fun ObserveOneShotEvents(
    events: Flow<String>,
    onEvent: (String) -> Unit
) {
    val currentOnEvent by rememberUpdatedState(onEvent)

    LaunchedEffect(events) {
        events.collect { message ->
            currentOnEvent(message)
        }
    }
}
~~~

`LaunchedEffect` tự cancel coroutine khi effect rời composition hoặc key thay đổi. **Không** đổi nó thành `GlobalScope.launch` để “tránh bị cancel”: nếu task chỉ phục vụ màn hình, cancellation là đúng.

Nếu Flow đại diện state thay vì one-shot event, ưu tiên phương án lifecycle-aware:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NotesHomeScreen(
    viewModel: NotesHomeViewModel
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()

    // Hiển thị danh sách ghi chú từ uiState.
    // Không tự launch collector mới trong mỗi recomposition.
    NotesList(uiState.notes)
}
~~~

Mã minh họa giả định `NotesHomeViewModel.uiState` là `StateFlow<NotesHomeUiState>` và dự án có `lifecycle-runtime-compose`. Nó không là file compile độc lập vì `NotesList`/`NotesHomeViewModel` thuộc dự án.

### 9.4. “Compose giữ state” chưa chắc là leak

Một `remember { mutableStateOf(...) }` có thể còn tồn tại khi Composable vẫn nằm trong composition hoặc chuyển trạng thái giữ lại hợp lệ. `rememberSaveable` dùng cơ chế lưu state được hỗ trợ và có thể tồn tại qua recreation theo owner. Không kết luận leak chỉ vì profiler thấy `SnapshotMutableStateImpl`, `RecomposeScopeImpl` hoặc lambda generated class.

Cần tìm:

1. **Composition cũ** đã thực sự dispose chưa?
2. Có `DisposableEffect.onDispose` tương ứng không?
3. Có listener/callback của **registry sống lâu** còn giữ state/lambda không?
4. Composable còn nằm trong NavHost/back stack được giữ hợp lệ không?
5. Khi không còn đường giữ từ singleton, các object cũ có được thu gom qua những lần đo lặp không?

### 9.5. Không chuyển Activity sang ViewModel hoặc singleton vì Compose dễ lấy Context

Sai:

~~~kotlin
@Composable
fun BadEditor(viewModel: EditorViewModel) {
    val context = LocalContext.current

    // SAI: ViewModel sống qua configuration change,
    // còn Context ở đây có thể là Activity.
    viewModel.rememberContext(context)
}
~~~

Hãy truyền **ID/giá trị** (`noteId`, chuỗi, state, events) vào ViewModel; chỉ những service thật sự cần context application-scoped mới nhận `Application` hoặc `applicationContext` thông qua DI. Đừng giữ Activity, View, NavController hay Composable lambda trong ViewModel để điều khiển màn hình về sau.

### 9.6. Một tình huống Compose cần đúng mô hình

~~~text
T0 Màn hình "Đồng bộ" được composition.
T1 DisposableEffect thêm listener vào app-wide StatusBus.
T2 Người học chuyển sang màn hình Ghi chú, composition cũ dispose.
T3 onDispose remove listener.
T4 Heap dump: StatusBus không còn listener cũ.

PASS:
  Không có path StatusBus -> old callback -> old screen state.

FAIL:
  StatusBus vẫn giữ callback từ T0 sau T2
  và số listener tăng theo mỗi lượt navigation.
~~~

Trong Compose, nếu collector là `collectAsStateWithLifecycle`, UI state/collector do thư viện quản lý lifecycle. **Không tự thêm một listener thủ công song song** nếu bạn đã có Flow đủ đáp ứng nghiệp vụ.

---

## 10. ViewModel: sống lâu hơn UI là có chủ đích, nhưng không được sở hữu View

### 10.1. ViewModel bị giữ qua rotate là bình thường

Sau rotation của Activity:

~~~text
Activity A1 ──destroyed
Activity A2 ──created
ViewModelStore ── giữ cùng NotesViewModel
Room/Repository ── cùng nguồn dữ liệu
~~~

Khi phân tích heap, `NotesViewModel` vẫn reachable **không phải leak mặc định**. Nó được thiết kế để giữ UI state qua configuration change. Điều cần hỏi là **ViewModel có giữ A1 hay View của A1 không?**

### 10.2. Một anti-pattern

~~~kotlin
class NotesViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    // SAI: không giữ View/Activity trong ViewModel.
    var lastEditorView: android.view.View? = null

    fun attachEditor(view: android.view.View) {
        lastEditorView = view
    }
}
~~~

Đường heap:

~~~text
GC Root
  -> Active ViewModelStore
  -> NotesViewModel
  -> lastEditorView
  -> old EditText / mContext
  -> destroyed Activity A1
~~~

ViewModel hợp lệ tồn tại; **tham chiếu View cũ** mới sai. Xóa field `lastEditorView` và thay bằng state/ID/value. Nếu người dùng cần focus View mới sau recreation, phát UI event hoặc dùng Compose/Fragment lifecycle APIs từ màn hình mới.

### 10.3. StateFlow của dữ liệu, không phải cây View

~~~kotlin
data class NotesUiState(
    val isLoading: Boolean,
    val noteIds: List<String>,
    val errorMessage: String? = null
)

class NotesViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    val uiState: StateFlow<NotesUiState> =
        repository.observeNoteSummaries()
            .map { notes ->
                NotesUiState(
                    isLoading = false,
                    noteIds = notes.map { it.id }
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState(
                    isLoading = true,
                    noteIds = emptyList()
                )
            )
}
~~~

Các import thích hợp thuộc `kotlinx.coroutines.flow` và `androidx.lifecycle.viewModelScope`. `NoteRepository` ở đây là abstraction dự án. Bản thân `Flow`/`StateFlow` không phải nguyên nhân leak; rò rỉ xuất hiện nếu **collector hoặc callback giữ View sai scope**, hoặc ViewModel bị một singleton giữ sau khi lẽ ra bị clear.

### 10.4. Room và singleton repository

Một repository quản lý RoomDatabase thường được tạo trong Application scope. Điều này bình thường:

~~~kotlin
class NotesRepository(
    private val dao: NoteDao
) {
    fun observeNotes(accountId: String): Flow<List<NoteEntity>> =
        dao.observeNotes(accountId)
}
~~~

Ngược lại, nếu repository giữ `Fragment`/`Activity`/`ViewBinding` để “gửi thông báo đồng bộ”, nó đã vượt ranh giới tầng dữ liệu. Repository nên trả `Flow<Result>`/events; UI tự collect theo lifecycle.

### 10.5. ObserveForever và callback không được hủy

~~~kotlin
// SAI khi observer gắn với màn hình nhưng không remove:
liveData.observeForever { value ->
    binding.statusLabel.text = value
}
~~~

`observeForever` **không** tự remove theo Activity/Fragment lifecycle. Nếu bắt buộc dùng (hiếm trong UI), giữ đúng `Observer` instance rồi gọi `removeObserver(observer)` khi owner kết thúc. Tốt hơn trong UI:

~~~kotlin
liveData.observe(viewLifecycleOwner) { value ->
    binding.statusLabel.text = value
}
~~~

`viewLifecycleOwner` giúp observer không giữ View sau khi Fragment view destroyed. Còn `LiveData.observe(this)` trong Fragment có thể giữ observer qua View recreation; đó là lý do ưu tiên view owner nếu callback đụng View.

---

## 11. WorkManager/Room và các đối tượng sống lâu

### 11.1. Worker còn chạy sau màn hình đóng có thể đúng

Sổ tay lưu nháp offline và để WorkManager upload khi có mạng. Khi người dùng rời màn hình, `CoroutineWorker` có thể còn sống; đây thường là hành vi **được thiết kế**.

~~~text
Application / WorkManager
  → CoroutineWorker SyncPendingNotes
  → NotesRepository
  → RoomDatabase
  → Outbox operations
~~~

Chừng nào Worker dùng `applicationContext`, repository và dữ liệu theo ID, nó không cần tham chiếu Activity.

### 11.2. Sai: Worker giữ UI callback

~~~kotlin
object SyncUiBridge {
    // SAI: registry global giữ callback/lambda của Fragment.
    var onSynced: (() -> Unit)? = null
}

fun NoteDetailFragment.registerBadSyncCallback() {
    SyncUiBridge.onSynced = {
        binding.statusLabel.text = "Đã đồng bộ"
    }
}
~~~

Nếu callback được đặt trong singleton, nó giữ Fragment/View qua lambda. Khi Worker hoàn thành, gọi `SyncUiBridge.onSynced?.invoke()` có thể dẫn tới UI cũ đã hủy hoặc crash. Heap path sẽ bắt đầu từ `SyncUiBridge`, không nhất thiết từ WorkManager.

Hướng đúng: Worker cập nhật **Room/outbox state**; UI nhận state qua Room `Flow` với lifecycle-aware collection:

~~~kotlin
// Trong Repository:
fun observeSyncState(
    accountId: String
): Flow<SyncState> =
    syncDao.observeState(accountId)

// Trong UI:
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(
        Lifecycle.State.STARTED
    ) {
        repository.observeSyncState(accountId).collect {
            state ->
            binding.statusLabel.text = state.label
        }
    }
}
~~~

View không bị Worker giữ. Khi View destroyed, collector bị hủy; khi màn hình mở lại, Room/Flow phát trạng thái mới. Trong project thật, thường cho ViewModel làm trung gian thay vì UI gọi repository trực tiếp.

### 11.3. Không truyền Context dài hạn vào Worker bằng đường bất thường

Android WorkManager tạo Worker với `Context`/`WorkerParameters`. Nếu Worker cần service, inject application-scoped repository hoặc lấy `applicationContext` đúng cách; đừng tạo Worker với Activity context hoặc lưu Fragment trong singleton để Worker truy cập. WorkManager `Data` chỉ nhận các kiểu dữ liệu hỗ trợ, thường nên truyền `accountId`/`operationId` không nhạy cảm, **không chứa View/Activity/biến điều khiển UI**.

### 11.4. Đừng nhầm Room cache hoặc Flow replay với View leak

- Room có thể giữ nhiều entity/query result hợp lệ.
- `StateFlow` giữ **một giá trị state mới nhất** theo thiết kế; nếu state chứa một Bitmap/View lớn không cần thiết, đó là vấn đề thiết kế state/lifetime.
- Coroutine vẫn còn vì application scope có thể hợp lệ; nhưng nếu lambda nó chạy capture Activity/View, đó là vấn đề.
- WorkManager giữ work specs/WorkInfo để phục hồi background tasks; cần kiểm đường giữ tới View đã destroyed mới kết luận leak.

### 11.5. Cần phân biệt leak và delayed cleanup

Một Worker vừa hoàn tất có thể còn reachable trong executor/stack trong một thời gian ngắn. Hãy đợi job và callback kết thúc, test tình huống ở trạng thái **quiescent**, rồi chụp dump. Nếu số Worker object không tăng sau các vòng, việc thấy một instance còn sống tạm thời không đủ cho kết luận “WorkManager leak”.

---

## 12. Các nguồn giữ tham chiếu khác

| Nguồn giữ | Reference chain gợi ý | Boundary cần cleanup |
|---|---|---|
| Singleton `object`/static | Static → Activity/View/Fragment | Không giữ UI process-wide; dùng dữ liệu/application context phù hợp |
| `Handler.postDelayed` | Thread → MessageQueue → Runnable → View | Remove callback hoặc lifecycleScope |
| Executor/`Future` | Thread/queue → callable → Activity | Cancel/await theo lifecycle; không capture UI cho task nền |
| EventBus/listener | Registry → listener → Fragment | Unregister đúng instance ở đúng lifecycle |
| `LiveData.observeForever` | LiveData → observer → View | Remove observer hoặc `observe(viewLifecycleOwner)` |
| RxJava subscription | Subject/Disposable → observer → View | Dispose/clear đúng owner |
| Location/sensor callback | System service → listener → Activity | Unregister trong `onStop/onDestroyView` theo contract |
| BroadcastReceiver đăng ký động | Context/system registry → receiver → UI | `unregisterReceiver` khi hết scope |
| Dialog/PopupWindow | Window/Decor → Activity | Dismiss/dispose, không lưu singleton |
| RecyclerView Adapter | Global adapter → click lambda → View | Không giữ adapter global, detach listener đúng scope |
| Image loader callbacks | Request manager → target → ImageView | Lifecycle-aware image loading, cancel target khi cần |
| Compose `DisposableEffect` thiếu onDispose | App service → listener → lambda/state | Remove trong `onDispose` |
| ViewModel field | ViewModelStore → ViewModel → View | Giữ state/ID thay vì View |
| WorkManager helper | Application → callback → Fragment | Đồng bộ state qua Room/Flow, không gửi UI callback |
| JNI SDK callback | JNI global → wrapper → UI callback | Gọi API close/unregister của SDK |

Bảng là **bộ gợi ý**, không phải quy tắc “mọi registry đều leak”. Một listener được hủy đúng lúc có thể hợp lệ; một task chạy 2 giây khi màn hình vừa đóng có thể tạm giữ object trước khi hoàn tất. Cần chứng minh **lifetime thực và đường reachability còn sống**.

---

## 13. LeakCanary hỗ trợ chẩn đoán, không thay việc đọc heap

### 13.1. Vai trò của công cụ theo dõi đối tượng

`LeakCanary` là công cụ phổ biến giúp theo dõi các đối tượng Android đáng lẽ đã bị thu gom (như destroyed Activity, destroyed Fragment View, ViewModel đã cleared) và phân tích đường giữ từ GC root. Nó có thể tự báo **retained object** trong build debug nếu được tích hợp phù hợp.

Một cách tích hợp dự án thường gặp:

~~~kotlin
// build.gradle.kts của ứng dụng học tập, chỉ build debug.
// Alias libs.leakcanary.android phải được cấu hình trong
// Gradle Version Catalog với version phù hợp.
dependencies {
    debugImplementation(libs.leakcanary.android)
}
~~~

`libs.leakcanary.android` là alias minh họa do dự án tự cấu hình trong Version Catalog; nếu dự án không dùng catalog, khai artifact `com.squareup.leakcanary:leakcanary-android` cùng **version cụ thể** đã chọn từ tài liệu thư viện. Quy trình bài kiến thức hiện tại không yêu cầu chạy Gradle.

### 13.2. Một báo cáo retained object không thay lifecycle analysis

LeakCanary có thể phát hiện:

~~~text
Leaking: YES (example)
NoteDetailFragment instance
  onDestroyView() occurred
  retained by DiagnosticsBus.listeners
  -> callback -> Fragment -> _binding
~~~

Báo cáo giúp chỉ ra đường giữ, nhưng vẫn cần:

- Xác minh callback của màn hình nào, lifecycle nào.
- Xác minh không phải retained object do test harness/tracing.
- Xác minh bản sửa loại bỏ root reference thật, không chỉ “không còn cảnh báo” do timing.
- Kiểm thêm bằng Android Studio Heap Dump khi cần phân tích retained sizes/dominator hoặc nhiều object path.

### 13.3. Khi LeakCanary và Profiler cho kết quả khác nhau

Hai công cụ có thể lấy snapshot ở thời điểm khác, khác chính sách GC/watcher và cách hiển thị path. Một object bị watcher phát hiện còn sống ở mốc sớm rồi được giải phóng trước khi bạn chụp dump muộn. Ngược lại, heap dump có một object reachable nhưng công cụ watcher chưa theo dõi class đó.

Không kết luận “công cụ nào sai” chỉ từ một lần. So sánh **điều kiện chụp**, **lifecycle boundary** và **reference path thực tế**.

### 13.4. Không đưa trình phân tích leak vào production bừa bãi

Heap analysis tốn CPU/memory, có thể giữ snapshot và dữ liệu nhạy cảm. Thư viện debug-only phù hợp để học và triage; production diagnostics cần policy riêng. Không tải dump chứa token/note lên dịch vụ ngoài khi chưa được phép.

---

## 14. Quy trình điều tra có kỷ luật: 10 bước

**Bước 1 — Nêu symptom và tác động:** người dùng mở/đóng chi tiết 15 lần, bộ nhớ tăng và giật khi scroll, hay chỉ một warning từ profiler?

**Bước 2 — Chọn đối tượng đáng lẽ đã hết vòng đời:** `Activity A1 destroyed`, `Fragment View đã onDestroyView`, `Compose effect đã onDispose`. Không bắt đầu bằng yêu cầu “giảm tất cả retained sizes”.

**Bước 3 — Tái hiện có đối chứng:** cùng dữ liệu Sổ tay, thiết bị, build và thao tác. Tách network, image loading và navigation nếu không cần.

**Bước 4 — Xác minh lifecycle thực:** log/test hooks cho biết `onDestroyView()`/`onDestroy()` đã xảy ra, transition hết, job UI đã hủy.

**Bước 5 — Chụp heap dump:** đúng process, đúng thời điểm, với dữ liệu test; ghi số vòng tương đương.

**Bước 6 — Lọc instances cũ:** dùng class name, object identity, instance count, thời điểm/lifecycle. Một instance hợp lệ không phải leak.

**Bước 7 — Lần theo reference path tới GC root:** tìm registry/static/Handler/coroutine/adapter/VM/SDK đang giữ object. Xem nhiều đường nếu có.

**Bước 8 — Chỉ ra edge sai và owner đúng:** ví dụ `DiagnosticsBus.listeners -> callback Fragment` vượt quá View lifetime. Đặt giả thuyết đủ cụ thể để test sau sửa.

**Bước 9 — Sửa tối thiểu và đúng lifetime:** unregister listener, null binding, lifecycleScope, dispose, không để View/Activity đi vào repository/Worker. Không “xóa mọi cache” hay ép GC.

**Bước 10 — Regression test + đo lại:** giữ cùng quy trình, assert listener/collector không tăng, không còn đường root giữ old View, Room notes và UI vẫn đúng.

~~~mermaid
flowchart TD
    Symptom[Triệu chứng bộ nhớ] --> Repro[Tạo kịch bản lặp có kiểm soát]
    Repro --> Boundary[Xác minh onDestroy/onDispose]
    Boundary --> Dump[Chụp heap dump]
    Dump --> Instance[Chọn instance cũ cụ thể]
    Instance --> Path[Path to GC root]
    Path --> Edge{Cạnh nào vượt lifetime?}
    Edge --> Fix[Cleanup / ownership fix]
    Fix --> Retest[Regression và heap dump mới]
    Retest --> Pass{Không còn giữ sai?}
    Pass -->|Không| More[Kiểm path khác và nhiễu]
    More --> Path
    Pass -->|Có| Report[Đóng case với bằng chứng]
~~~

### 14.1. Cách ghi issue hữu ích

~~~text
Title:
  NoteDetailFragment view retained after onDestroyView

Reproduction:
  Debug build, emulator API X
  Open/pop note detail 15 times

Expected:
  Old view binding from popped screen is collectible

Observed:
  15 listener registrations remain
  Old bindings reachable in heap
  GC root path:
    DiagnosticsBus.INSTANCE -> listeners ->
    callback -> Fragment -> _binding -> root view

Cause hypothesis:
  Listener added onViewCreated but not removed
  Binding never nulled onDestroyView

Fix:
  Remove exact listener instance onDestroyView
  Set _binding = null
  Prefer viewLifecycleOwner repeatOnLifecycle

Validation:
  Re-run same 15 cycles
  listeners count 0
  No old binding reachable through DiagnosticsBus
  Notes can still be opened, and sync status updates
~~~

Với lỗi không chắc chắn, thay “Cause” bằng “Hypothesis” và nêu rõ phép đo nào còn thiếu. Không viết “đã fixed memory leak” nếu chưa kiểm chứng.

---

## 15. Kiểm thử vòng đời và regression

### 15.1. Đếm đăng ký listener một cách deterministic

Heap dump cho hình ảnh trực quan, nhưng test deterministic nên kiểm contract remove. Fake:

~~~kotlin
class FakeSyncStatusSource : SyncStatusSource {
    private val listeners =
        linkedSetOf<(String) -> Unit>()

    val listenerCount: Int
        get() = listeners.size

    var adds = 0
        private set
    var removes = 0
        private set

    override fun addListener(
        listener: (String) -> Unit
    ) {
        if (listeners.add(listener)) {
            adds++
        }
    }

    override fun removeListener(
        listener: (String) -> Unit
    ) {
        if (listeners.remove(listener)) {
            removes++
        }
    }

    fun emit(message: String) {
        listeners.toList().forEach { it(message) }
    }
}
~~~

Với một View owner giả lập:

~~~kotlin
class ViewStatusBindingOwner(
    private val source: SyncStatusSource
) {
    private var listener: ((String) -> Unit)? = null

    fun onViewCreated(onStatus: (String) -> Unit) {
        check(listener == null)
        val callback: (String) -> Unit = {
            onStatus(it)
        }
        listener = callback
        source.addListener(callback)
    }

    fun onDestroyView() {
        listener?.let(source::removeListener)
        listener = null
    }
}
~~~

Unit test không cần Android framework:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ViewStatusBindingOwnerTest {

    @Test
    fun repeatedViewLifecycle_leavesNoListeners() {
        val source = FakeSyncStatusSource()
        val owner = ViewStatusBindingOwner(source)

        repeat(20) {
            owner.onViewCreated { /* update fake UI */ }
            assertEquals(1, source.listenerCount)

            source.emit("Đồng bộ xong")
            owner.onDestroyView()
            assertEquals(0, source.listenerCount)
        }

        assertEquals(20, source.adds)
        assertEquals(20, source.removes)
    }
}
~~~

**Ý nghĩa:** test chỉ chứng minh contract đăng ký/hủy, không chứng minh toàn bộ heap đã không còn reference nào khác. Phải bổ sung heap analysis cho các class thực.

### 15.2. Instrumented test với ActivityScenario/FragmentScenario

Có thể mở/đóng `NoteEditorActivity` bằng `ActivityScenario`, hoặc test Fragment navigation bằng `FragmentScenario` khi phù hợp. Kịch bản:

~~~text
Given:
  Test app dữ liệu giả.
  Listener registry có listenerCount = 0.

When:
  Launch NoteDetailFragment.
  Assert view created.
  Pop/destroy view.
  Wait until onDestroyView observed.
  Repeat 10–20 cycles.

Then:
  Registry listenerCount = 0 after each destroy.
  No callback tries to update View after destroy.
  No duplicate status events when reopening.

Then manually/CI-profiling:
  Capture heap dump after quiescent/GC.
  Check old View Binding/Fragment object paths.
~~~

Tránh test kiểu:

~~~kotlin
// KHÔNG đáng tin cậy như assertion duy nhất:
System.gc()
assertNull(weakReference.get())
~~~

GC không bắt buộc thu gom ngay trong một khoảng cố định; test có thể flaky, đặc biệt khi debug heap, JIT hoặc profiler cũng giữ object trong lúc đo. Một số leak libraries có cơ chế watch/verification chuyên dụng; vẫn cần tuân thủ timing của test framework.

### 15.3. Chạy nhiều vòng thay vì một lần

Một lỗi listener leak đôi khi chỉ thấy sau 20 vòng:

~~~text
Cycle 1:   +1 listener, +1 old View.
Cycle 5:   +5 listeners, +5 old Views.
Cycle 20:  +20 listeners, +20 old Views.
~~~

Nếu chỉ chụp một dump sau một vòng, khó phân biệt instance còn đang hoạt động với instance cũ. Một đường retained graph **lặp lại theo số vòng** tăng sức nặng của giả thuyết; nhưng **không yêu cầu mỗi vòng phải tăng chính xác bao nhiêu MB** vì GC/cache chia sẻ tài nguyên.

### 15.4. Đo trước/sau cần nhất quán

| Kiểm chứng | Trước sửa | Sau sửa (kỳ vọng) |
|---|---|---|
| `onDestroyView()` được gọi | Có | Có |
| `statusSource.listenerCount` sau pop | Tăng theo vòng | Về 0 |
| Binding cũ reachable từ registry | Có | Không còn |
| Có đường root khác giữ old binding? | Chưa rõ | Kiểm và xử lý nếu còn |
| Màn hình nhận status khi mở | Có | Vẫn có |
| Sau xoay màn hình | Có thể giữ View cũ | View cũ không bị ViewModel/registry giữ |
| Room note-17 | Có | Không mất |
| WorkManager đồng bộ nền | Có | Vẫn hoạt động |

Với kết quả lệch, đừng chỉ vì “retained bytes giảm 30%” mà coi là pass hoàn toàn. Đường giữ sai có thể vẫn tồn tại nhưng số ảnh/cache tình cờ ít hơn.

### 15.5. Tách unit tests với dữ liệu heap thực

**Unit test** nên kiểm event source/cleanup, lifecycle cancellation và state ownership. **Instrumented test** kiểm hành vi Android lifecycle thực. **Heap dump** cung cấp bằng chứng reference path và retained sizes. Ba tầng bổ sung nhau, không tầng nào thay thế hoàn toàn hai tầng còn lại.

---

## 16. False positives và những bẫy thường gặp

### 16.1. Activity đổi configuration

Activity cũ sau rotation có thể được framework/transition/Window tạm giữ; nếu dump ngay trong khi activity recreation chưa kết thúc, đó chưa đủ bằng chứng leak. Đợi phiên mới ổn định và đo lặp; nếu singleton giữ old Activity mãi, tìm root path.

### 16.2. Fragment trong back stack

Fragment instance có thể còn vì navigation back stack. Đừng yêu cầu **Fragment instance = 0** trong mọi trường hợp pop/replace khi navigation semantics còn giữ Fragment. Nhưng **old binding/View** phải được thả sau `onDestroyView()` theo contract, trừ khi có chính sách view retention đặc biệt và được chứng minh hợp lệ.

### 16.3. Compose remember và navigation

`remember` không tự tạo GC root process-wide. State vẫn sống khi composition owner còn sống. Khi màn hình rời composition, các resources được gắn qua `DisposableEffect` phải cleanup; nếu đang animation/chuyển screen thì có thể còn tồn tại tạm. Không coi mỗi `SnapshotMutableState` là một leak.

### 16.4. ViewModel retention

ViewModel còn sau rotation là hành vi hợp lệ. Nếu viewModel bị sở hữu bởi navigation back stack entry vẫn đang sống, không được buộc nó clear trước thời điểm owner kết thúc. Kiểm path có đi qua View/Activity cũ không, thay vì chỉ thấy tên `NotesViewModel`.

### 16.5. System caches, image loader và String pool

Một số cache/framework giữ class, drawable hoặc string lâu hơn màn hình theo thiết kế. Retained bytes cao nhưng có giới hạn eviction và không tăng sau mỗi vòng có thể bình thường. Ngược lại, cache key dùng Activity/View hoặc danh sách listener không xóa có thể thật sự sai.

### 16.6. Instrumentation và debugger

Test runner, `ActivityScenario`, debug variable inspector hoặc profiler có thể giữ reference để hỗ trợ quan sát. Không dùng một dump giữa lúc debugger đang giữ biến local như bằng chứng chắc chắn production leak. Hãy so sánh test run không bị debugger pin object, hoặc kiểm theo path thấy rõ test harness.

### 16.7. Object còn trong thread stack vì đang thực thi

Một thread còn đang xử lý `Activity.onPause` hoặc một callback đang chạy có thể giữ local var tới Activity. Đợi stack frame kết thúc, rồi kiểm lại. Ngược lại một executor queue vô hạn hoặc job coroutine không cancel sẽ giữ object lâu dài và cần sửa.

### 16.8. Nhiều root paths

Việc xóa listener A mà dump vẫn có object có thể do singleton B hoặc JNI callback khác giữ. Xem **all retained references** khi công cụ hỗ trợ; một đường root không đại diện toàn bộ graph.

### 16.9. Native memory không hiện đầy đủ trong HPROF

Nếu RAM/PSS tăng chủ yếu ở native heap/graphics, Java heap có thể không có đủ object retained để giải thích. Dùng Memory Profiler, native allocation tracking hoặc Graphics/Perfetto công cụ phù hợp theo nghi ngờ. Đừng cố sửa Fragment Binding nếu không có đường heap ủng hộ.

### 16.10. LeakCanary cảnh báo nhưng function vẫn đúng

Một screen có thể vẫn thao tác được dù rò rỉ vì chỉ vài MB mỗi lần. “Không có crash” không phủ định leak; ngược lại “memory peak cao” không chứng minh leak. Cần dựa vào lifecycle + reachability + repeatability.

---

## 17. Ma trận nghiệm thu khi tìm object bị giữ sai vòng đời

Các tình huống cần rà soát trong bài chẩn đoán heap. Với mỗi ca, phải nêu lifecycle boundary và bằng chứng trong reference chain, không chỉ một con số RAM.

| Mã | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| HL-01 | Capture heap khi màn hình còn mở | Không kết luận Activity hiện hành là leak |
| HL-02 | Activity finish, dump ngay lập tức | Đợi transition/callback/GC phù hợp |
| HL-03 | Old Activity sau GC, root là singleton | Nghi leak Activity context |
| HL-04 | Fragment còn ở navigation back stack | Có thể hợp lệ |
| HL-05 | Old View còn sau `onDestroyView` | Tìm đường giữ Binding/View tree |
| HL-06 | `_binding` không null sau `onDestroyView` | Sửa clear binding |
| HL-07 | Callback add `onViewCreated` không remove | Remove theo view lifecycle |
| HL-08 | Remove một lambda mới khác instance | Không unregister; phải giữ đúng instance |
| HL-09 | Callback giữ Fragment và binding | Sửa cả listener và binding |
| HL-10 | Xóa listener A nhưng root B vẫn giữ | Kiểm thêm incoming root paths |
| HL-11 | Shallow callback 64 B, retained nhiều MiB | Không coi nhẹ callback nhỏ |
| HL-12 | Retained sizes của objects lồng nhau | Không cộng mù retained sets |
| HL-13 | ViewModel sống qua rotation | Có thể đúng thiết kế |
| HL-14 | ViewModel giữ `Activity A1` đã destroyed | Sai vòng đời |
| HL-15 | ViewModel giữ `EditText` của View cũ | Sai; lưu value/state thay |
| HL-16 | Repository giữ `applicationContext` hợp lệ | Có thể đúng |
| HL-17 | Repository giữ Activity context không cần thiết | Sửa ownership |
| HL-18 | Room Flow collect theo viewLifecycleOwner | Được cancel khi view destroyed |
| HL-19 | Collector fragment lifecycle giữ View | Có thể giữ old View |
| HL-20 | `LiveData.observeForever` không remove | Nghi observer leak |
| HL-21 | `LiveData.observe(viewLifecycleOwner)` | Lifecycle-aware |
| HL-22 | Delayed Runnable giữ Activity | Remove/cancel đúng owner |
| HL-23 | Runnable còn trên stack đang chạy | Chưa đủ bằng chứng leak dài hạn |
| HL-24 | `GlobalScope.launch` capture binding | Sai scope UI |
| HL-25 | Worker còn chạy khi UI đóng | Có thể hợp lệ |
| HL-26 | Worker giữ callback UI/View | Sai; dùng Room/Flow |
| HL-27 | Worker giữ application-scoped repository | Có thể đúng |
| HL-28 | WorkManager Data chỉ có IDs | Không giữ View |
| HL-29 | Compose addListener trong body | Nguy cơ thêm mỗi recomposition |
| HL-30 | Compose `DisposableEffect.onDispose` remove | Cleanup theo composition |
| HL-31 | `rememberUpdatedState` nhưng không dispose | Không tự unregister |
| HL-32 | Compose `LaunchedEffect` bị dispose | Coroutine cancel theo effect |
| HL-33 | `remember` trong active composition | Không tự gọi là leak |
| HL-34 | `collectAsStateWithLifecycle` đúng scope | Phù hợp observation |
| HL-35 | Singleton giữ Dialog/PopupWindow | Nghi Window/Activity leak |
| HL-36 | Registry giữ location listener của màn hình cũ | Unregister |
| HL-37 | Adapter global giữ callback View | Sửa ownership adapter |
| HL-38 | Bitmap trong active LRU cache | Xem cache policy trước |
| HL-39 | Native RAM tăng, Java heap không rõ | Native/graphics tools bổ sung |
| HL-40 | Heap dump chứa token/note cá nhân | Không chia sẻ công khai |
| HL-41 | Chỉ xem instance count một lần | Cần lifecycle và root path |
| HL-42 | Gọi GC nhưng strong ref vẫn còn | GC không sửa leak |
| HL-43 | Object chưa GC nhưng không còn root path | Chưa chứng minh leak |
| HL-44 | Debugger giữ local reference | Xác định nguồn test/debug |
| HL-45 | Fake listener sau 20 vòng về 0 | Unit cleanup PASS |
| HL-46 | ActivityScenario test navigation | Xác minh lifecycle/cleanup |
| HL-47 | So before/after với scenario khác | So sánh không hợp lệ |
| HL-48 | Listener count 0 nhưng còn root khác | Tiếp tục điều tra |
| HL-49 | Hết leak nhưng sync status không cập nhật | Fix làm hỏng chức năng |
| HL-50 | Chỉ dùng WeakReference, không remove | Chưa đủ |
| HL-51 | JNI wrapper giữ UI callback | API dispose/unregister SDK |
| HL-52 | GC root là Thread/MessageQueue | Xem duration/task owner |
| HL-53 | Nhiều old Fragment tăng theo số vòng | Tăng sức nặng giả thuyết |
| HL-54 | Room note text vẫn còn sau đóng UI | Dữ liệu cần bền: bình thường |
| HL-55 | Dump ngay lúc Worker vừa kết thúc | Đợi quiescent |
| HL-56 | Path bắt đầu từ static field | Tìm edge vượt lifetime |
| HL-57 | Test chỉ `System.gc(); assertNull` | Flaky; thêm deterministic test |
| HL-58 | Ảnh tạo RAM spike rồi ổn định | Cache/peak có thể hợp lệ |
| HL-59 | LeakCanary báo, Profiler chưa thấy | So snapshot timing |
| HL-60 | Sau sửa, old binding không còn đường lỗi | Bằng chứng tốt; regression |

**Điểm PASS:** xác định **đối tượng cũ**, **lifecycle boundary**, **GC root**, **cạnh sai**, **điểm cleanup** và **bằng chứng sau sửa**. Một chỉ số retained size lớn không tự là kết luận cuối.

---

## 18. Bài thực hành: đọc bốn heap dump giả lập

### 18.1. Quy tắc và dữ kiện chung

Bài tập dùng **dữ liệu giả định** để rèn phương pháp phân tích; không có file HPROF thực trong nhiệm vụ này. **Mỗi kịch bản A–D độc lập**, không được cộng số instances/retained bytes giữa các kịch bản rồi báo tổng bộ nhớ của một ứng dụng.

Sổ tay có:

~~~text
Màn hình danh sách: NotesHomeScreen (Compose)
Màn hình chi tiết: NoteDetailFragment + View Binding
Màn hình sửa: NoteEditorActivity
Status source: DiagnosticsBus (process singleton)
Data layer: NotesRepository + RoomDatabase
Background: SyncPendingNotesWorker + WorkManager

Yêu cầu vòng đời:
  - Sau onDestroyView của NoteDetailFragment:
    không giữ root View cũ qua _binding/listener UI.
  - Sau onDestroy của NoteEditorActivity:
    không giữ Activity cũ trong singleton/debug store.
  - Sau khi Compose screen dispose:
    listener của screen phải unregister.
  - SyncPendingNotesWorker và Room có thể tiếp tục
    khi screen đã đóng, nhưng không giữ UI View.
~~~

**Cần giải cho mỗi kịch bản:**

1. Đối tượng nào **đáng lẽ đã hết vòng đời**?
2. Bằng chứng nào cho thấy nó **vẫn reachable**?
3. GC root và đường tham chiếu nào giữ nó?
4. Cạnh nào là **lifetime violation**?
5. Nên sửa ở lifecycle owner/API nào?
6. Cần test/dump nào để chứng minh sửa thành công?
7. Có dữ liệu nào chưa đủ để kết luận hay không?

### 18.2. Kịch bản A — Fragment View bị giữ qua listener

**Điều kiện:**

~~~text
Build debug; cùng emulator; note-17.
Người học mở/pop NoteDetail 12 lần.
Log xác nhận onDestroyView() gọi 12 lần.
Không có Fragment detail đang hiển thị cuối test.
Đợi animation và các callback view ngắn đã hoàn tất.

Heap analyzer (số liệu minh họa):
  Old FragmentNoteDetailBinding reachable: 12
  DiagnosticsBus.listeners count:           12
  Shallow size của mỗi lambda:              64 B
  Tổng retained do DiagnosticsBus dominator: 28 MiB

Reference path chọn một instance:
  GC ROOT (static field)
    → DiagnosticsBus.INSTANCE
    → listeners[3]
    → NoteDetailFragment$listener
    → this$0: NoteDetailFragment@old3
    → _binding: FragmentNoteDetailBinding
    → root: ConstraintLayout
    → RecyclerView + preview ImageView
~~~

**Câu hỏi A:**

1. Có thể kết luận 12 old bindings đều còn reachable qua registry không?
2. 64 B của lambda có làm vấn đề không đáng kể không?
3. Có nên cộng `28 MiB` với retained size từng Fragment/binding để tính tổng leak?
4. Vì sao chỉ thêm `_binding=null` nhưng không unregister listener vẫn chưa xử lý hết?
5. Nêu phép kiểm chứng sau sửa (chính sách 12 vòng) và một regression test.

### 18.3. Kịch bản B — Activity cũ bị singleton giữ qua configuration change

**Điều kiện:**

~~~text
Người học mở NoteEditorActivity và xoay 6 lần.
Mỗi lần onDestroy() của Activity cũ đã log thành công.
Heap sau settle/GC cho thấy 1 old Activity vẫn reachable.

Path:
  GC ROOT (static field)
    → CaptureDebugHolder.INSTANCE
    → lastActivity
    → NoteEditorActivity@old5
    → DecorView / Window / resources

CaptureDebugHolder chỉ có MỘT field lastActivity,
không phải List hay Map.
~~~

**Câu hỏi B:**

1. Có lifetime violation đáng nghi không?
2. Có đủ bằng chứng để nói “singleton đang giữ **6 Activity cũ**” không?
3. Nên thay thế field gì để vẫn ghi được thông tin debug?
4. Vì sao `applicationContext` không thay Activity trong mọi API UI?
5. Đo lại theo cách nào?

### 18.4. Kịch bản C — Compose listener nhân lên

**Điều kiện:**

~~~text
StatusBus app-wide sống theo Application.
Composable SyncStatusIndicator gọi addListener
trực tiếp trong thân Composable, không onDispose.

Người học vào/ra screen 8 lần, mỗi lượt recompose 3 lần.
Fake source ghi:
  addListener calls = 24
  removeListener calls = 0
  active listeners = 24

Heap reference:
  GC Root → StatusBus.listeners
  → lambda → onStatus callback
  → old Compose state / screen context
~~~

**Câu hỏi C:**

1. Vì sao 8 lần mở screen tạo 24 listener chứ không chỉ 8?
2. Khi chuyển màn hình, lifecycle nào phải hủy listener?
3. `rememberUpdatedState` một mình có giải quyết không?
4. Nếu sửa bằng `DisposableEffect(source)`, sau mỗi screen dispose `active listeners` nên là bao nhiêu (giữ cùng kịch bản)?
5. Cần test callback add/remove như thế nào?

### 18.5. Kịch bản D — Chưa đủ bằng chứng leak

**Điều kiện:**

~~~text
Người học tạo note mới trong Room.
Đóng NotesHomeScreen.
WorkManager vẫn đồng bộ outbox op-42 trên nền.

Heap path:
  Application
  → WorkManager
  → SyncPendingNotesWorker
  → NotesRepository
  → RoomDatabase
  → NoteEntity(note-17)

Không có Activity, Fragment, View, Binding hoặc
UI callback cũ trên đường vừa xem.
Worker đang RUNNING hợp lệ.
~~~

**Câu hỏi D:**

1. Có thể gọi đây là leak màn hình chỉ vì Worker/Room còn sống không?
2. Nếu process RAM tăng trong lúc Worker upload ảnh, cần kiểm gì tiếp?
3. Nếu sau đó phát hiện `SyncUiBridge.onSynced` giữ Fragment cũ, kết luận thay đổi ra sao?
4. Khi Worker kết thúc nhưng heap còn một instance ở stack, có đủ bằng chứng leak ngay không?

### 18.6. Bảng tự đối chiếu ngắn

| Case | Phân loại | Đường giữ quan trọng | Nơi cần sửa hoặc kiểm thêm |
|---|---|---|---|
| A | **Leak rất có cơ sở** vì old View sau `onDestroyView` | Singleton → listener → Fragment → binding → View | Gỡ listener + null binding đúng View lifecycle |
| B | **Giữ Activity sai vòng đời** theo root path | Static holder → `lastActivity` → old Activity | Không lưu Activity trong singleton |
| C | **Leak callback/Compose scope rõ** | StatusBus → 24 lambdas → state/context | `DisposableEffect.onDispose` và không add trong body |
| D | **Chưa có bằng chứng UI leak** | WorkManager → Repository → Room | Worker sống hợp lệ; kiểm thêm nếu memory tăng bất thường |

---

## 19. Đáp án và giải thích

### 19.1. Đáp án kịch bản A

1. Dữ kiện nói **12 old bindings còn reachable** và registry có 12 listeners. Có path cụ thể tới một binding cũ qua listener; để chứng minh **tất cả 12** cùng bị giữ từ registry cần kiểm path của từng instance hoặc xác minh mapping 12 listeners ↔ 12 bindings. Không chỉ thấy cùng số lượng rồi tự xem là bằng chứng mọi cạnh đều giống nhau.
2. Lambda **64 B** vẫn có thể giữ cả View tree nhiều MiB qua chuỗi strong references. Shallow size không đại diện cho tác động giữ cả graph.
3. **Không.** `28 MiB` được mô tả là retained bytes của `DiagnosticsBus` dominator trong ví dụ; nếu cộng thêm retained bytes của Fragment/binding bên dưới, rất có thể đếm trùng các đối tượng nằm trong dominator subtree.
4. Chỉ clear binding có thể giải phóng View cũ khỏi Fragment nhưng singleton vẫn giữ Fragment/lambda, gây callback sai sau khi screen rời hoặc làm leaked Fragment theo thời gian. Phải remove listener đúng instance, null listener field, null binding. Ngược lại chỉ remove listener chưa đảm bảo View được thả nếu Fragment còn ở back stack và `_binding` vẫn khác null.
5. Sau bản sửa: lặp **12 vòng giống hệt**; xác minh `onDestroyView()` ×12, mỗi vòng `source.listenerCount==0` sau pop, final heap **không còn đường từ DiagnosticsBus tới old binding**; screen mới vẫn nhận status event. Có thể dùng fake `SyncStatusSource` unit test `add=remove=12` và instrumented Fragment lifecycle test.

### 19.2. Đáp án kịch bản B

1. Có: `CaptureDebugHolder.lastActivity` là strong reference từ singleton sống theo process tới Activity cũ sau `onDestroy()`. Nếu không có nhu cầu hợp lệ giữ Activity đó, đây là lifetime violation và nghi memory leak.
2. **Không.** Chỉ có **một** field `lastActivity`, dữ kiện dump cho **1 old Activity**; không được suy 6 Activity cũ cùng bị giữ. Có thể Activity nào được giữ thay đổi sau mỗi vòng, nhưng một field không tự giữ 6 Activity đồng thời.
3. Lưu dữ liệu đơn giản `EditorDebugSnapshot(noteId, screenName)` hoặc account-safe identifiers, không lưu Activity/View. Nếu thực sự cần context app-wide, dùng `applicationContext` khi API cho phép.
4. `applicationContext` không thay được Activity theme/window/dialog/navigation/lifecycle owner. Dùng sai context có thể gây UI behavior lỗi; mục tiêu là **không có reference process-wide tới Activity** khi không cần.
5. Mở/rotate **6 lần trên cùng môi trường**, kiểm onDestroy cũ, heap paths sau settle/GC: không còn `CaptureDebugHolder.lastActivity -> old Activity`. Kiểm chức năng editor vẫn giữ draft theo ViewModel/Room hợp lệ.

### 19.3. Đáp án kịch bản C

1. `8 screen visits × 3 recompositions mỗi visit = 24 lần` vào body gọi `addListener`. Không có cleanup nên active listeners = 24 theo dữ kiện. Đây là lỗi side effect được gọi trong composition body.
2. **Composition lifecycle** phải gỡ listener khi Composable rời composition. Nếu listener phục vụ cả screen chỉ khi active, có thể cần thêm lifecycle start/stop với effect phù hợp; không chờ tới process death.
3. **Không.** `rememberUpdatedState` chỉ giúp listener đọc callback mới nhất, không gọi `removeListener`.
4. Dùng `DisposableEffect(source)` với `onDispose { source.removeListener(theSameListener) }`: trong mỗi visit chỉ đăng ký khi effect setup, và **sau dispose** active listeners phải về **0**. Trong khi screen đang hiện có thể là **1** (mỗi active owner).
5. Test fake source: sau 8 visits/recomposition 3 lần, kỳ vọng `adds=8`, `removes=8`, `active=0` nếu mỗi visit có đúng một effect setup/cleanup và key source không đổi. Dùng Compose UI test/semantics để xác nhận callback vẫn cập nhật screen khi hiện. Heap sau dispose không còn StatusBus root path tới old screen state.

### 19.4. Đáp án kịch bản D

1. **Không.** Worker đang RUNNING và Room/Repository còn giữ dữ liệu hợp lệ là thiết kế offline-first. Không có path từ Worker/Room tới destroyed UI trong dữ kiện.
2. Nếu RAM tăng: quan sát Java vs native/graphics memory, byte buffers/bitmap decode, upload stream, cache eviction, worker lifecycle/quota và có/không có root tới UI; dùng profiler phù hợp với miền memory. Không quy ngay leak View.
3. Nếu tìm thấy path `GC Root → SyncUiBridge.onSynced → old Fragment → binding → View` sau `onDestroyView()`, đó là **bằng chứng khác** cho lifetime violation của callback UI. Sửa bridge/observer scope; không cần xóa WorkManager hoặc Room.
4. **Chưa đủ.** Một Worker object còn trong thread stack/queue ngay sau hoàn thành có thể là temporary retention. Đợi quiescent và chụp lại; cần graph còn giữ sai lâu dài/đều tăng mới nâng kết luận.

### 19.5. Biến thể độc lập E — Hai root paths tới cùng old View

Giả sử sau khi sửa registry, old View vẫn reachable:

~~~text
Root 1 → DiagnosticsBus.listeners (đã remove)
Root 2 → DebugOverlay.lastView → old ImageView → Activity
~~~

**Đáp án:** fix ở Registry đúng nhưng **chưa đủ**; phải sửa `DebugOverlay.lastView` hoặc lifecycle của overlay. Không công bố hết leak chỉ vì listenerCount=0. Dominator/path có thể đổi sau khi cắt một cạnh.

### 19.6. Biến thể độc lập F — Retained bytes không cộng được

Giả sử profiler hiển thị:

~~~text
Listener lambda retained = 12 MiB
Fragment retained        = 11.8 MiB
Binding retained         = 11.5 MiB
~~~

**Đáp án:** **không** tính `12 + 11.8 + 11.5 = 35.3 MiB` là tổng leak. Nếu retained sets lồng nhau như reference chain, số này đếm trùng. Cần đọc dominator hierarchy và retained set thực; có thể listener là đầu mối giữ gần toàn bộ ~12 MiB, chứ không phải 35.3 MiB.

### 19.7. Biến thể độc lập G — Chỉ có native/graphics memory tăng

Một ứng dụng mở nhiều ảnh, Java heap dump không có old Activity/Fragment View path đáng ngờ nhưng GPU/graphics memory tăng.

**Đáp án:** không cố kết luận rò rỉ ViewBinding. Tiến hành native allocation/graphics profiling, kiểm bitmap/image decoder/renderer/cache/close resources. Heap Java có thể không đủ để giải thích ảnh native.

### 19.8. Bài tập nâng cao tự làm

1. Tạo một `SyncStatusSource` fake, đăng ký và hủy qua View lifecycle 20 lần; assert `listenerCount=0` sau mỗi lần.
2. Dùng `ActivityScenario` mở/recreate/close một Activity test; quan sát log lifecycle và chụp heap khi quiescent.
3. Tạo một Composable dùng `DisposableEffect`; recompose 5 lần mà add listener không tăng, rời composition thì remove.
4. Dựng một graph có **hai root paths** đến Fragment; thử cắt lần lượt từng cạnh và giải thích vì sao object vẫn reachable qua cạnh còn lại.
5. Với một danh sách 10 old Activity instances, phân biệt old instances nào còn reachable hợp lệ qua debugger/callback đang chạy và instances nào thật sự bị static root giữ sai.
6. Viết issue report có reproduction, lifecycle evidence, root path, code location, fix và validation; không chia sẻ HPROF chứa dữ liệu người dùng thật.

---

## 20. Checklist chẩn đoán trước khi đóng lỗi

### Bằng chứng và thời điểm đo

- [ ] Đã ghi rõ Android API level, thiết bị, build, phiên bản Android Studio và process.
- [ ] Đã chọn một thao tác có thể tái hiện liên tục, không trộn quá nhiều chức năng.
- [ ] Đã xác minh lifecycle `onDestroyView`/`onDestroy`/`onDispose` thực sự xảy ra.
- [ ] Đã đợi animation, callback ngắn hạn, coroutine phù hợp kết thúc trước khi đo.
- [ ] Đã chụp heap đúng process và dùng dữ liệu test không nhạy cảm.
- [ ] Đã lọc instance cũ, không chỉ class count tổng.
- [ ] Đã biết object nào vẫn sống **hợp lệ** (Activity hiện hành, ViewModel owner còn tồn tại, Worker đang RUNNING).
- [ ] Đã tránh kết luận leak chỉ từ một spike hoặc một GC chưa chạy.

### Đọc heap graph

- [ ] Đã xem **reference path tới GC root** của đối tượng nghi ngờ.
- [ ] Đã phân biệt strong reference và weak reference.
- [ ] Đã xác định cạnh đầu tiên vượt quá lifetime hợp lệ.
- [ ] Đã xem liệu có **nhiều root paths** giữ cùng instance hay không.
- [ ] Đã phân biệt shallow size với retained size và dominator.
- [ ] Không cộng các retained sizes lồng nhau/overlap như tổng memory leak.
- [ ] Đã cân nhắc native/graphics memory khi Java heap không giải thích triệu chứng.
- [ ] Nếu root là stack/debugger/test harness, đã kiểm tra timing và nhiễu.

### Ownership và sửa mã

- [ ] Fragment View Binding đã `_binding=null` trong `onDestroyView()` nếu dùng binding field.
- [ ] Listener register theo View lifecycle được unregister ở đúng boundary.
- [ ] Callback remove sử dụng **cùng instance** đã add.
- [ ] RecyclerView adapter/listener không bị singleton giữ quá view lifetime.
- [ ] LiveData observer/Flow collector dùng `viewLifecycleOwner` khi cập nhật Fragment View.
- [ ] Compose listener được quản lý bằng `DisposableEffect`/`onDispose`.
- [ ] Không add listener trực tiếp mỗi lần Composable recomposition.
- [ ] Coroutine cập nhật UI dùng đúng scope, không `GlobalScope` giữ binding.
- [ ] Delayed Runnable/Executor callbacks bị cancel hoặc không giữ old View.
- [ ] ViewModel chỉ giữ data/state, không giữ Activity/Fragment/View/Binding.
- [ ] Application-scoped repository/WorkManager không giữ callback UI cũ.
- [ ] Không dùng `WeakReference` hoặc `System.gc()` như cách thay thế cleanup đúng.
- [ ] Khi cần Context dài hạn, đã cân nhắc `applicationContext` chỉ ở API phù hợp.

### Validation và an toàn dữ liệu

- [ ] Đã có deterministic test đếm listener add/remove.
- [ ] Đã có test lifecycle mở/đóng/rotate theo kịch bản tái hiện.
- [ ] Đã thu heap sau sửa với **cùng điều kiện** và tìm root path cũ.
- [ ] Nếu path A đã biến mất nhưng path B vẫn còn, tiếp tục điều tra.
- [ ] Đã kiểm màn hình hoạt động bình thường sau cleanup, không bỏ mất status event.
- [ ] Đã kiểm Room notes, ViewModel state và WorkManager sync không bị phá hỏng.
- [ ] HPROF không bị đính kèm công khai; chỉ chia sẻ bản được phép và đã xử lý dữ liệu nhạy cảm.
- [ ] Issue report có reproduction, expected lifetime, root path, fix, test và giới hạn kết luận.

### Cây quyết định rút gọn

~~~mermaid
flowchart TD
    Object[Có object nghi bị giữ trong heap] --> Lifetime{Owner đã hết vòng đời?}
    Lifetime -->|Chưa / không chắc| Verify[Kiểm lifecycle và test timing]
    Lifetime -->|Rồi| Reach{Vẫn reachable từ GC root?}
    Reach -->|Không rõ| Repeat[Chụp lại và xem instance cụ thể]
    Reach -->|Có| Chain[Đọc chain và các root paths khác]
    Chain --> Edge{Có cạnh mạnh vượt lifetime?}
    Edge -->|Có| Cleanup[Unregister / cancel / clear ownership]
    Edge -->|Chưa rõ| Compare[So cache, back stack, task đang chạy]
    Cleanup --> Retest[Kiểm deterministic test + heap mới]
    Retest --> Result{Đường giữ sai đã hết và UI còn đúng?}
    Result -->|Có| Done[Đóng lỗi kèm bằng chứng]
    Result -->|Không| Chain
~~~

**Kết luận:** một heap dump hữu ích nhất khi gắn với một **lời hứa vòng đời cụ thể**. Khi thấy old Activity/Fragment View/lambda còn reachable, hãy truy về GC root, đọc từng field trên đường giữ và tìm chỗ một owner sống lâu đang giữ object sống ngắn. Chẩn đoán đúng giúp sửa ở **listener registration, binding cleanup, coroutine scope hoặc repository ownership** — thay vì chỉ gọi GC, xóa cache hay giảm bitmap. Với Sổ tay dùng Compose, ViewModel, Room và WorkManager, cách kiểm chứng tốt là kết hợp **reference graph sau lifecycle boundary**, **unit/instrumented test cleanup** và **giữ nguyên chức năng offline-first** sau khi sửa.

---

## Tài liệu tham khảo chính thức và tài liệu công cụ

- [Android Developers — Profile your app's memory usage](https://developer.android.com/studio/profile/memory-profiler)
- [Android Developers — Capture a heap dump](https://developer.android.com/studio/profile/capture-heap-dump)
- [Android Developers — Android memory management overview](https://developer.android.com/topic/performance/memory-overview)
- [Android Developers — Investigate memory usage](https://developer.android.com/topic/performance/memory)
- [Android Developers — Android Studio Profiler](https://developer.android.com/studio/profile)
- [Android Developers — Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle)
- [Android Developers — View Binding](https://developer.android.com/topic/libraries/view-binding)
- [Android Developers — Handle lifecycle with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle)
- [Android Developers — Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Compose side-effects](https://developer.android.com/develop/ui/compose/side-effects)
- [Android Developers — Compose lifecycle](https://developer.android.com/develop/ui/compose/lifecycle)
- [Android Developers — Collect state with lifecycle](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Test Compose UI](https://developer.android.com/develop/ui/compose/testing)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Test activities](https://developer.android.com/guide/components/activities/testing)
- [LeakCanary — Official documentation](https://square.github.io/leakcanary/)
- [LeakCanary — Fundamentals](https://square.github.io/leakcanary/fundamentals/)
- [LeakCanary — How LeakCanary works](https://square.github.io/leakcanary/fundamentals-how-leakcanary-works/)
- [Kotlin — Coroutines cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
