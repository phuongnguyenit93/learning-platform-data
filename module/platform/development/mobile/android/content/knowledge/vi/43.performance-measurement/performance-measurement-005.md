# Đọc system trace để nối thao tác người dùng với công việc hệ thống

Người học chạm vào một ghi chú trong ứng dụng Android. Họ thấy màn hình đứng trong chốc lát, sau đó nội dung xuất hiện. Một phép đo tổng thể cho biết thao tác mất 170 ms, nhưng **170 ms đó nằm ở đâu?** Main thread đang tính toán, đang chờ khóa, bị hệ điều hành tạm ngừng chạy, đang chờ Room, đang chờ mạng, hay Compose và RenderThread phải xử lý quá nhiều khung hình? Chỉ đo thời gian từ trước đến sau lời gọi Kotlin sẽ không tự trả lời những câu hỏi này.

**System trace** giúp tái dựng những mảnh hoạt động theo trục thời gian: thao tác đầu vào, các đoạn code được đánh dấu, thread được CPU cấp lượt, công việc trong coroutine/Room, quá trình dựng khung hình, Binder và các thành phần hệ thống liên quan. Mục tiêu không phải “nhìn thấy một vạch đỏ là biết nguyên nhân”, mà là **xây dựng và kiểm chứng chuỗi nhân quả từ thao tác người dùng đến kết quả hiển thị**.

Bài **“Đọc system trace để nối thao tác người dùng với công việc hệ thống”** thuộc chương **Đo hiệu năng** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Tình huống sử dụng **Kotlin, Jetpack Compose, ViewModel, StateFlow, Room, WorkManager** và các công cụ **Android Studio System Trace, Perfetto, Frame Timeline**. Phần thực hành đi từ capture, gắn trace marker, đọc CPU scheduling đến lập báo cáo before/after, nhưng luôn phân biệt **dữ liệu thực đo** với **số liệu giả định để luyện tập**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích system trace khác gì logcat, CPU sampling, method tracing, screenshot và một stopwatch.
2. Xác định một **user journey** với điểm bắt đầu, điểm kết thúc, thiết bị và điều kiện đo có kiểm soát.
3. Thu trace bằng Android Studio hoặc Perfetto, lựa chọn các nguồn dữ liệu phù hợp và giới hạn kích thước/tác động đo.
4. Tìm đúng **process**, **thread**, **track** và các đoạn thời gian tương ứng với lần thao tác đã chọn.
5. Nhận biết các sự kiện **input**, code slice, coroutine/worker, Main thread, RenderThread, Frame Timeline và SurfaceFlinger khi trace có ghi.
6. Dùng `android.os.Trace.beginSection/endSection` để đánh dấu đoạn **đồng bộ, không suspend, trên một thread**.
7. Dùng async tracing với cookie/correlation ID cho một thao tác qua nhiều thread hoặc nhiều thời điểm.
8. Phân biệt thời gian **wall/elapsed**, **CPU running**, **runnable nhưng chưa chạy**, **sleeping/blocked** và các khoảng chờ I/O.
9. Tránh cộng các đoạn chạy song song như thể chúng là một đường thời gian tuần tự.
10. Nhận biết **frame deadline**, jank, frame overrun và mối quan hệ giữa khung hình với thao tác UI.
11. Nối sự kiện Compose, `StateFlow`, Room và thao tác vẽ màn trong một timeline có chứng cứ.
12. Đánh giá công việc WorkManager/binder/background có thực sự liên quan đến tương tác hay chỉ xuất hiện cùng lúc.
13. So sánh các bản build bằng phép đo lặp, phân vị và điều kiện thiết bị cố định.
14. Viết giả thuyết và ưu tiên thử nghiệm sửa lỗi bằng trace thay vì đoán từ tên thread.
15. Tự đọc một timeline ví dụ, tính khoảng trễ, chỉ ra giới hạn suy luận và lập kế hoạch kiểm chứng.

## 2. Một user journey cụ thể: mở ghi chú StudyNotes

Ứng dụng giả định **StudyNotes** có một danh sách ghi chú Compose. Khi người học chọn **A/N42**, app điều hướng sang màn chi tiết và lấy nội dung đã lưu trong Room theo tài khoản A.

### 2.1. Dữ kiện kịch bản

| Yếu tố | Giá trị trong bài |
|---|---|
| Tài khoản | `A` |
| Ghi chú được chọn | `A/N42`, tiêu đề “Kotlin Flow” |
| Màn xuất phát | Danh sách ghi chú |
| Hành động | Chạm một hàng N42 |
| Màn đích | Màn chi tiết Compose, đọc note từ Room |
| ViewModel | Đổi `UiState.Loading` → `UiState.Ready` |
| Dữ liệu local | Room là nguồn sự thật; offline vẫn đọc được |
| Công việc nền | Có thể đang có WorkManager sync ghi chú khác |
| Kỳ vọng | Thao tác mượt, hiển thị nội dung đúng account và không block main thread |

Không có một con số latency “đúng cho mọi Android” được áp sẵn. Các số trong ví dụ timeline về sau là **giả định học tập**, phải được thay bằng giá trị đo trên máy thật khi đánh giá sản phẩm.

### 2.2. Sơ đồ cần kiểm chứng

~~~mermaid
flowchart LR
    Input["User tap N42"] --> Handler["Compose onClick"]
    Handler --> Nav["Navigation / ViewModel"]
    Nav --> State["StateFlow Loading"]
    Nav --> DAO["Repository → Room DAO"]
    DAO --> Query["SQLite / disk / cache"]
    Query --> State2["StateFlow Ready"]
    State2 --> Compose["Compose recomposition/layout"]
    Compose --> Frame["UI thread / RenderThread"]
    Frame --> Display["SurfaceFlinger/display"]
    Other["WorkManager sync khác"] -. "Chỉ liên quan nếu có bằng chứng" .-> Query
~~~

Sơ đồ là **giả thuyết kiến trúc**, chưa phải kết luận từ trace. Một trace thực tế có thể cho thấy Room trả kết quả rất nhanh từ cache, nhưng Main thread bị giữ bởi một vòng lọc O(n²); hoặc Main đã rảnh nhưng render/CPU scheduling gây trễ. Chính vì thế phải kiểm chứng từng cạnh.

### 2.3. Câu hỏi đo có thể kiểm

- Có bao nhiêu thời gian từ **onClick bắt đầu** đến khi **nội dung lần đầu xuất hiện trong khung hình**?
- Phần nào là Main thread thực thi, phần nào là đang chờ?
- Truy vấn Room có chậm hay ViewModel/Compose xử lý sau Room mới chậm?
- Các frame bị lỡ deadline có trùng thời điểm người học chạm không?
- Một Worker đồng bộ xuất hiện trong trace có thật sự tranh CPU/khóa SQLite với UI không?
- Khi sửa một vấn đề nghi ngờ, phân phối latency và jank có cải thiện trên nhiều lần đo không?

## 3. System trace là gì và không phải là gì?

System trace là hồ sơ **các sự kiện theo thời gian** từ ứng dụng và hệ thống. Trên Android, Perfetto là hệ sinh thái tracing/analysis quan trọng; Android Studio cung cấp giao diện thu và đọc system traces tùy phiên bản công cụ và thiết bị.

| Công cụ/kỹ thuật | Thấy được | Không tự chứng minh |
|---|---|---|
| **System Trace / Perfetto** | Timeline threads, CPU scheduling, app trace markers, frame-related tracks khi có data source | Ý nghĩa nghiệp vụ của một slice không được đánh dấu |
| **Logcat** | Thông điệp do app/hệ thống log | CPU thực chạy bao lâu giữa hai log |
| **Stopwatch/`elapsedRealtimeNanos`** | Khoảng wall time giữa hai mốc | Thread đang chạy hay đợi, frame đã được trình chiếu chưa |
| **CPU profiler sampling** | Phân bố stack của thời gian CPU được lấy mẫu | Chờ lock/I/O không chạy CPU hoặc mọi frame deadline |
| **Method tracing** | Chi tiết call stacks khi được bật | Trạng thái hệ thống đầy đủ; overhead có thể lớn |
| **Frame metrics/JankStats** | Hiệu năng khung hình và jank theo thiết bị/API | Toàn bộ nguyên nhân backend/Room nếu không correlation |
| **Macrobenchmark** | Số liệu lặp cho hành trình, ví dụ startup/frame timing | Một bản trace đơn lẻ là đại diện thống kê |
| **Room/HTTP tests** | Tính đúng của SQL/API contract | Một UI frame có bị chậm trên thiết bị thật không |

### 3.1. Tường minh về quan hệ nhân quả

Hai đoạn nằm gần nhau không có nghĩa đoạn thứ nhất **gây ra** đoạn thứ hai. Ví dụ Worker đang xử lý upload khi Main thread jank; có thể Worker làm I/O tranh tài nguyên, nhưng cũng có thể chỉ trùng thời điểm. Cần dữ liệu bổ sung: CPU core saturation, runnable wait, lock contention, disk events, trace sections cho code liên quan và thử nghiệm tắt/bật Worker có kiểm soát.

### 3.2. Trace không tự biết “người học vừa chọn ghi chú”

Một event có nhãn input hoặc dispatchTouchEvent cho biết hệ thống xử lý input, nhưng không nhất thiết cho biết đó là chạm N42. **App marker** hoặc một test harness đánh dấu đúng user intent giúp phân biệt N42 với một nút khác.

### 3.3. Trace không phải video

Frame timeline có thể cho biết một frame hoàn thành muộn, nhưng không khẳng định chính xác từng pixel/chữ đã xuất hiện nếu thiếu mốc rendering phù hợp. Khi câu hỏi là “người dùng nhìn thấy nội dung nào”, kết hợp Compose/UI instrumentation, screenshot/video hoặc frame-related evidence một cách có kiểm soát.

## 4. Chuẩn bị thiết bị và phiên đo có thể lặp

Trước khi capture, ghi rõ điều kiện để một thay đổi trong trace có thể được giải thích.

| Biến cần ghi | Tại sao |
|---|---|
| Model/SoC, Android version, API level | Scheduler, GPU, SQLite và tracing khác theo thiết bị |
| App build, commit, target SDK | Debug/release, minification và code khác nhau |
| Tình trạng profileable/debuggable | Quyền thu app trace và overhead |
| Màn hình refresh rate | Deadline khoảng 16,67 ms ở 60 Hz, 8,33 ms ở 120 Hz |
| Độ sáng, nhiệt độ, pin, thermal throttling | CPU/GPU frequency và scheduling thay đổi |
| Mạng online/offline, điều kiện backend | HTTP/dữ liệu sẵn có ảnh hưởng hành trình |
| Dữ liệu Room, số ghi chú, index | Một query 20 notes khác 20.000 notes |
| Cạnh tranh nền, trạng thái WorkManager | Có thể tranh CPU/disk |
| Warm/cold navigation, app cache | Cache có thể biến đổi latency |
| Số lần đo, phương pháp chọn lần đo | Tránh chốt kết luận từ một lần |

### 4.1. Chọn loại build phù hợp

Bản debug tiện cho instrumentation nhưng có thể chạy chậm khác production do compiler, debugger, logging và tracing. Profileable/release-like build trên thiết bị đại diện hữu ích để đối chiếu hiệu năng thực tế. Không tự bật `debuggable=true` trong bản phát hành chỉ để đo; mỗi kiểu build cần báo rõ trong kết quả.

### 4.2. Giữ dữ liệu kiểm thử ổn định

Dùng một database fixture giả định như 5.000 ghi chú và N42 nằm cùng vị trí. Xác nhận Room/index và account, không để Worker xóa/đồng bộ dữ liệu ngẫu nhiên giữa các run. Đặt rõ lần đo cold cache hay warm cache; không trộn hai nhóm và lấy trung bình chung.

### 4.3. Không đo sau khi máy đã nóng rồi so với máy lạnh

CPU thermal throttling có thể khiến cùng code mất nhiều wall time hơn. Ghi nhiệt độ/trạng thái throttling nếu có công cụ, nghỉ/đổi thứ tự các run phù hợp. Không kết luận từ một kết quả tốt nhất có lợi cho thay đổi.

### 4.4. Cần thiết bị thật khi đánh giá cuối

Emulator phù hợp thử luồng instrumentation/logic, nhưng CPU/GPU, frame pipeline và I/O khác điện thoại thật. Một trace emulator có thể giúp xác định chỗ code, nhưng không nên dùng duy nhất để khẳng định p95 latency trên thiết bị người dùng.

## 5. Chọn phạm vi trace trước khi bấm Record

Trace cần **đủ dữ kiện cho câu hỏi**, nhưng nhiều dữ kiện hơn không phải lúc nào cũng tốt: trace quá dài, buffer quá nhỏ hoặc nhiều data sources có thể tăng overhead và làm mất event.

### 5.1. Những nhóm dữ liệu thường có ích

| Nhóm | Dùng để |
|---|---|
| App trace markers / atrace | Thấy tên thao tác do app đánh dấu, ví dụ `StudyNotes.openNote` |
| CPU scheduling / ftrace `sched` | Thấy thread đang running, runnable, sleeping, được cấp core nào |
| CPU frequency / power rails khi thiết bị hỗ trợ | Bổ sung ngữ cảnh tần số, không tự suy mức pin |
| Graphics/view/frame timeline | Thấy khung hình và deadline/rendering tùy Android |
| Binder / IPC | Thấy một số request hệ thống, giúp phân biệt chờ dịch vụ |
| Disk I/O/file system khi có nguồn hỗ trợ | Hỗ trợ giả thuyết Room query bị ảnh hưởng I/O |
| Memory/GC | Phát hiện pause do allocation/GC nếu trace có dữ kiện |
| WorkManager app markers | Nối công việc nền với các command cụ thể |

Tên data source và tính khả dụng thay đổi theo thiết bị, Android/Perfetto và phiên bản Studio. **Không thấy một track không đồng nghĩa hoạt động đó không diễn ra.** Có thể trace chưa cấu hình để ghi loại event đó.

### 5.2. Thời gian capture

Chọn một đoạn ngắn chứa **ít nhất một giây trước thao tác, thao tác chính và đủ thời gian sau** để thấy UI ổn định. Giá trị thời lượng cụ thể phụ thuộc kịch bản, không phải quy tắc cứng. Nếu thao tác chỉ kéo dài 100 ms nhưng capture vài phút, tìm mốc đúng sẽ khó và file lớn không cần thiết.

### 5.3. Nhãn riêng tư và bảo mật

Trace có thể lộ tên method, process, đường dẫn, chuỗi trace marker, đôi khi tên file hoặc nội dung do app nhúng. Chỉ dùng dữ liệu fixture, không đưa raw note text, access token, email, địa chỉ hoặc thông tin thiết bị vào tên marker. Giới hạn chia sẻ trace qua hệ thống CI/issue tracker.

## 6. Thu system trace bằng Android Studio

Giao diện Android Studio thay đổi theo phiên bản, nhưng luồng làm việc thường là:

1. Chọn **thiết bị thật** hoặc emulator thích hợp, cài bản ứng dụng cần đo.
2. Mở công cụ **Profiler/System Trace** hoặc lựa chọn capture system trace có sẵn trên phiên bản Studio đang dùng.
3. Kiểm tra đúng process `StudyNotes` và trạng thái được phép profile.
4. Chọn phạm vi/recording phù hợp; bật các nhóm trace cần xem.
5. Bắt đầu capture khi app đã ở trạng thái chuẩn bị, rồi thực hiện đúng thao tác **chạm N42 một lần**.
6. Dừng capture sau khi UI đã ổn định, lưu artifact trace.
7. Đọc timeline, phóng to đoạn user action, ghi timestamp/mốc và chuyển sang Perfetto UI nếu cần xem thêm track/SQL.

Không áp một đường dẫn menu cố định cho mọi bản Android Studio; cần tham chiếu hướng dẫn version đang dùng.

### 6.1. Đặt tên artifact nhất quán

~~~text
trace_open_N42_deviceX_apiXX_buildA_run01.perfetto-trace
trace_open_N42_deviceX_apiXX_buildA_run02.perfetto-trace
trace_open_N42_deviceX_apiXX_buildB_run01.perfetto-trace
~~~

Đây là **mẫu tên**, không phải file đã được tạo. Nên có metadata đi kèm: build SHA, app version, thời điểm đo, điều kiện dữ liệu, test script, chế độ cold/warm.

### 6.2. Đừng giả định profiler đo không có chi phí

Tracing, logging và gắn marker đều có overhead; tracing quá nhiều phần tử trong một vòng lặp Compose có thể thay đổi chính vấn đề đang đo. Bắt đầu bằng marker lớn có ý nghĩa, đo baseline và tăng chi tiết khi cần.

### 6.3. Tùy thiết bị có thể thiếu Frame Timeline

Nếu không có track Frame Timeline hoặc Graphics bạn mong đợi, kiểm phiên bản Android và capture config. Đừng thay bằng một nhãn “GPU jank” suy đoán. Có thể bổ sung FrameMetrics/JankStats/Macrobenchmark với giới hạn tương ứng.

## 7. Perfetto UI: điều hướng timeline như một bản đồ

Có thể mở một trace hợp lệ trong **Perfetto UI** (ví dụ `https://ui.perfetto.dev/`) để xem tracks theo thời gian. UI có thể thay đổi; nguyên tắc đọc ổn định gồm:

- **Time ruler:** mốc thời gian và khoảng cách giữa hai sự kiện.
- **Process tracks:** nhóm hoạt động của app và các process hệ thống.
- **Thread tracks:** Main, RenderThread, coroutine workers, Binder threads...
- **Slices:** các khoảng có thời điểm bắt đầu/kết thúc, có thể lồng nhau.
- **Counters:** giá trị theo thời gian, ví dụ tần số/tài nguyên khi được ghi.
- **Flows:** liên kết các sự kiện ở nhiều thread nếu instrumentation/source tạo liên kết.
- **Frame Timeline:** các khung hình, deadline và trạng thái jank khi thiết bị cung cấp.

### 7.1. Chọn process đúng

Một ứng dụng có thể dùng nhiều process. Tìm package/process và PID phù hợp tại thời điểm đo; đừng tự đồng nhất mọi thread tên “main” trên máy với Main thread của app. `system_server`, `SurfaceFlinger` là process khác.

### 7.2. Tìm mốc thao tác

Ưu tiên marker app như `StudyNotes.openNote.tap` hoặc `StudyNotes.openNote[request-42]`. Nếu chưa instrument, có thể bắt đầu từ input-related slices nhưng phải thận trọng: một event đầu vào có thể không phải tap cần đo. Trong cùng một capture có nhiều lần tap, luôn xác định lần nào được chọn.

### 7.3. Zoom theo câu hỏi

Khi đã tìm marker, phóng to đoạn từ bắt đầu xử lý đến khi UI/frame hoàn thành; rồi mở rộng trước/sau để xem scheduling context. Nếu chỉ zoom ngay slice Room 7 ms, bạn có thể bỏ mất 90 ms Main thread chờ trước nó.

### 7.4. Diễn giải slice lồng nhau

Nếu `openNote` kéo dài 90 ms và `mapRows` nằm bên trong 28 ms, **không cộng 90 + 28** thành 118 ms. Slice con đã nằm trong slice cha. Cần dùng **self time** (phần thời gian không bao gồm slice con) hoặc timeline critical path để phân rã, với lưu ý overlap giữa threads.

## 8. Đánh dấu thao tác bằng android.os.Trace

Không có tên nghiệp vụ, một slice ngắn trong trace rất khó nối với một lần chạm. Có thể thêm marker cho các đoạn code **đồng bộ, trên cùng thread**:

~~~kotlin
import android.os.Trace

fun openNoteFromTap(
    accountId: String,
    noteId: String,
    onNavigate: (String, String) -> Unit
) {
    Trace.beginSection("StudyNotes.tap.openNote")
    try {
        onNavigate(accountId, noteId)
    } finally {
        Trace.endSection()
    }
}
~~~

Marker **không** chứa nội dung ghi chú hoặc accountId thật để tránh lộ dữ liệu. `beginSection` và `endSection` phải cân bằng, kể cả khi có exception. Tên section nên ngắn, ổn định, phân biệt hành động cần đo; framework có giới hạn độ dài tên section trên các phiên bản Android.

### 8.1. Ví dụ marker trong Compose

~~~kotlin
@Composable
fun NoteRow(
    title: String,
    onOpenNote: () -> Unit
) {
    ListItem(
        headlineContent = { Text(title) },
        modifier = Modifier.clickable {
            Trace.beginSection("StudyNotes.tap.N42")
            try {
                onOpenNote()
            } finally {
                Trace.endSection()
            }
        }
    )
}
~~~

Trong ví dụ, tên marker có `N42` là **fixture kỹ thuật cố định**; ứng dụng thật nên dùng nhãn `StudyNotes.tap.openNote` hoặc một correlation ID giả ngẫu nhiên/không mang định danh người dùng. Đây là marker cho đoạn **callback đồng bộ**; nó kết thúc khi `onOpenNote()` trả về, **không phải lúc nội dung đã được render**.

### 8.2. Tại sao marker này không đo toàn bộ tap-to-display?

Một callback có thể chỉ gọi `navController.navigate(route)` hoặc `viewModel.open(id)`, return sau 1 ms. Room query và Compose frame xảy ra **sau đó**, trên thread/looper khác. Khoảng `tap.openNote` ngắn không chứng minh màn xuất hiện nhanh. Cần marker cho các giai đoạn và/hoặc async correlation.

### 8.3. Đừng đặt section đồng bộ qua suspend

**Sai về ngữ nghĩa:**

~~~kotlin
suspend fun badTrace(repo: NotesRepository) {
    Trace.beginSection("openNote")
    val note = repo.loadNote("A", "N42") // Có thể suspend!
    Trace.endSection()
}
~~~

Một coroutine có thể suspend trên một thread rồi resume trên thread khác. Sync trace section được quản lý theo thread; không được giữ `beginSection` mở qua đoạn suspend hoặc dispatcher switch. Hãy đánh dấu **những đoạn không suspend trên cùng thread** và dùng async trace section/correlation ID cho toàn bộ thao tác.

## 9. Trace marker cho ViewModel và Room không suspend qua thread

Ví dụ repository chạy một phép mapping CPU-bound sau khi DAO đã trả kết quả:

~~~kotlin
fun mapEntities(
    entities: List<NoteEntity>
): List<NotePreview> {
    Trace.beginSection("StudyNotes.mapNoteRows")
    try {
        return entities.map { row ->
            NotePreview(
                noteId = row.noteId,
                title = row.title
            )
        }
    } finally {
        Trace.endSection()
    }
}
~~~

Nếu slice `StudyNotes.mapNoteRows` chiếm 38 ms trên Main trong một lần mở ghi chú, đó là **bằng chứng mạnh rằng mapping trên Main tốn thời gian trong ca đo đó**. Nhưng chưa chắc là nguyên nhân duy nhất của jank; cần xem frame timeline và sự kiện trước/sau.

### 9.1. Room query với suspend DAO

Một hàm suspend có thể switch thread và suspend. Nên đặt marker **bên trong đoạn code đồng bộ chạy tại dispatcher phù hợp**, ví dụ một hàm mapping như trên. Để đo khoảng chờ từ lúc bắt đầu đến lúc DAO trả về, dùng async section/correlation timer hoặc trace markers ở hai đầu; không giữ sync section qua suspend.

### 9.2. Không log tên/SQL nhạy cảm trong marker

Marker `StudyNotes.queryNote` là đủ. Không nhúng body, email, auth token, đường dẫn file riêng tư hoặc hàng nghìn giá trị truy vấn vào trace. Nếu cần phân nhóm theo số records, dùng tập nhãn kỹ thuật hữu hạn như `size_small`/`size_large` không thể truy ra người dùng.

### 9.3. Kiểm marker có thực sự xuất hiện

Bật app tracing/atrace tương ứng trong capture. Nếu một đoạn `Trace.beginSection` có trong code nhưng trace không hiển thị, kiểm config và thời điểm capture; **không tự kết luận hàm không được gọi**.

## 10. Async tracing: nối một thao tác vượt qua coroutine/threads

Để biểu diễn một thao tác xuyên thời gian, có thể dùng **asynchronous trace sections**, chẳng hạn `android.os.Trace.beginAsyncSection` và `endAsyncSection` trên Android API hỗ trợ (API 29+ đối với framework methods; có thể cân nhắc AndroidX Tracing cho khả năng tương thích). Mỗi instance có **cookie ổn định trong quá trình begin–end** để phân biệt các lần thao tác cùng tên.

~~~kotlin
import android.os.Build
import android.os.Trace
import java.util.concurrent.atomic.AtomicInteger

class OpenNoteTracer {
    private val nextCookie = AtomicInteger(1)

    fun begin(): Int {
        val cookie = nextCookie.getAndIncrement()
        if (Build.VERSION.SDK_INT >= 29) {
            Trace.beginAsyncSection(
                "StudyNotes.openNote",
                cookie
            )
        }
        return cookie
    }

    fun end(cookie: Int) {
        if (Build.VERSION.SDK_INT >= 29) {
            Trace.endAsyncSection(
                "StudyNotes.openNote",
                cookie
            )
        }
    }
}
~~~

Đây là lớp **instrumentation minh họa**, cần quản lý cân bằng begin–end, phạm vi cookie khi có nhiều process/lượt đo, cancellation và tránh reuse ID gây nhầm trong một khoảng trace. Production nên thử API/capture trên dải minSdk mục tiêu, không tự coi `Build.VERSION.SDK_INT >= 29` là điều kiện duy nhất để tên trace hiện trong Perfetto.

### 10.1. Mốc bắt đầu/kết thúc nào phù hợp?

- **Begin** ở lúc callback `onClick` nhận ý định mở note.
- **End** ở lúc app biết **nội dung đã được hiển thị theo tiêu chí đo** hoặc một mốc proxy đã định nghĩa, không đơn thuần khi repository trả `Note`.
- Nếu thao tác bị hủy/logout, kết thúc section ở nhánh cancellation và phân loại outcome; không để async marker treo vô hạn.
- Nếu user tap hai note liên tiếp, mỗi request có cookie riêng, tránh end nhầm.

### 10.2. Bắt buộc hiểu giới hạn của “displayed”

Khi ViewModel phát `Ready`, Compose **chưa chắc đã hoàn tất frame và trình chiếu**. Có thể dùng callback/harness đánh dấu lần Compose đã commit/được đặt layout ở mức phù hợp, rồi đối chiếu Frame Timeline; không tự gắn `Trace.endAsyncSection` ngay lúc `uiState.value = Ready` rồi gọi đó là “tap-to-photon”.

### 10.3. Correlation ID không phải định danh ghi chú

Dùng cookie hoặc ID ngắn cho **lượt đo hiện tại**, không nhúng accountId/noteId/email vào marker. Nếu cần so với log test, có thể ghi mapping trong test harness riêng ở môi trường kín, không đưa vào log phát hành công khai.

## 11. Main thread, RenderThread và các worker thread

Android không xử lý toàn bộ một thao tác trên một thread. Việc đọc trace cần tìm **đúng luồng công việc** thay vì chỉ đếm tổng CPU của app.

| Thành phần | Việc thường liên quan | Điều cần kiểm |
|---|---|---|
| **Main/UI thread** | Dispatch input, callback Compose, recomposition/layout và các phần việc UI | Có đoạn chạy dài hoặc chờ khiến frame/input xử lý muộn không? |
| **RenderThread** | Hỗ trợ dựng và gửi công việc render cho GPU | Có frame quá deadline, render chậm hoặc phải đợi tài nguyên không? |
| **Coroutine worker / DefaultDispatcher** | Mapping, CPU-bound processing được offload | Có tranh CPU với Main? Có quay lại Main để cập nhật đúng chỗ? |
| **IO / SQLite/Room executor** | Database query, transaction, đọc/ghi dữ liệu | Thời gian truy vấn, block chờ khóa, disk I/O, queue? |
| **Binder threads** | Giao tiếp với process dịch vụ khác | Có Binder transaction/blocking làm Main phải chờ? |
| **WorkManager worker** | Sync nền, outbox, upload | Có cùng thời điểm với tap; nó có thực sự chặn/tăng tải? |
| **system_server / SurfaceFlinger** | Điều phối hệ thống và hiển thị | Phân biệt trễ ứng dụng và trễ phía hệ thống khi trace có dữ kiện |

Tên thread trong trace có thể khác bảng và có thể thay đổi sau update thư viện/hệ điều hành. Thấy `DefaultDispatcher-worker-1` không đủ để biết đó là truy vấn Room hay tính toán khác; cần marker, call stack hoặc thông tin context.

### 11.1. Mốc “onClick đã xong” chưa phải “Ready đã render”

Một callback Main ngắn chỉ cho biết handler trả về nhanh. Thao tác có thể còn đang:

- Điều hướng/khởi tạo screen-scoped ViewModel.
- Gửi yêu cầu Room trên executor.
- Đợi transaction đang mở do Worker.
- Chuẩn bị state mới.
- Recompose, measure/layout, draw.
- Gửi lệnh cho RenderThread/GPU và chờ khung hình.

Mỗi công đoạn cần một mốc rõ; **không suy toàn bộ từ một slice onClick**.

### 11.2. Tìm những đoạn bất thường trước tiên

Phóng to quanh khoảng tap-to-display và tìm:

- Một slice dài không bình thường trên Main.
- Khoảng Main runnable nhưng không được CPU cấp lượt.
- Một transaction Room trùng với thời gian UI chờ.
- GC/lock waits/Binder nếu có bằng chứng.
- Các frame deadline bị lỡ trùng với khoảng Main/RenderThread bận.

Sau đó mới mở code và kiểm logic tương ứng. Đọc trace trước khi tối ưu để tránh sửa không đúng nút thắt.

## 12. Trạng thái thread: Running khác Runnable và Sleeping

Một đoạn code “mất 50 ms” có thể chỉ thực thi CPU 8 ms, phần còn lại bị preempt hoặc chờ I/O.

| Trạng thái/tín hiệu | Giải thích thường gặp | Không thể kết luận chỉ từ đó |
|---|---|---|
| **Running** | Thread đang thực sự chạy trên một CPU core | Toàn bộ code đang làm đúng nghiệp vụ |
| **Runnable** | Thread sẵn sàng chạy, đang chờ được scheduler cấp CPU | Chắc chắn có CPU starvation do Worker của app |
| **Sleeping/blocked** | Thread không đang runnable; có thể đợi event, khóa, I/O hoặc chờ công việc | Chính xác đang chờ cái gì nếu thiếu stack/correlation |
| **Uninterruptible sleep** (nếu hiển thị) | Kernel wait, thường liên quan I/O/thiết bị trong một số ngữ cảnh | Cụ thể file SQLite nào gây chậm nếu không có evidence |
| **Unknown/no data** | Trace thiếu event, buffer overflow hoặc phạm vi không ghi | Thread chắc chắn không có công việc |

### 12.1. Khi Main thread có 40 ms wall time nhưng CPU time thấp

Giả sử Main đang ở một Binder call, trace cho thấy đoạn callback kéo dài 40 ms nhưng CPU Running chỉ 4 ms, phần còn lại chờ IPC. Chuyển một phép toán Kotlin khác sang Dispatchers.Default sẽ **không nhất thiết** sửa vấn đề. Cần xác định Binder nào, vì sao Main phải đợi và có thể tránh giao tiếp đồng bộ ở đường tương tác hay không.

### 12.2. Khi Main runnable lâu nhưng không được chạy

Nếu Main liên tục runnable trong lúc nhiều background threads chiếm CPU, có thể có vấn đề tranh CPU/scheduling; nhưng phải nhìn toàn bộ CPU run queues, core/frequency và các process khác. Một Worker xuất hiện gần đó **chưa đủ** chứng minh nó gây ra starvation.

### 12.3. Khi một query Room “dài”

Nếu async span `StudyNotes.loadFromRoom` dài 58 ms, nó bao gồm từ lúc gọi đến lúc trả kết quả — có thể là queue wait, lock, disk I/O, SQL execution hoặc dispatch về Main. Cần marker/trace của DAO và executor để tách; **không tự gọi 58 ms là thời gian SQLite chạy CPU**.

### 12.4. CPU frequency chỉ là ngữ cảnh

Tần số CPU thấp đôi khi do tải ít hoặc tiết kiệm điện, không tự động đồng nghĩa nguyên nhân jank. Cũng không thể lấy phần trăm CPU rồi chuyển trực tiếp sang mAh cho một gesture.

## 13. Frame timeline: từ dữ liệu sẵn sàng đến hình ảnh người học thấy

Một màn Compose phát `Ready` có thể vẫn phải chờ frame pipeline. Tùy Android và capture source, có thể xem:

- Các khung hình **expected** và **actual**.
- Deadline dự kiến, thời điểm app/render hoàn tất và một số dấu hiệu frame jank.
- Choreographer/`doFrame`, UI work, RenderThread, SurfaceFlinger.
- VSync/frame pacing; các track riêng cho app và display.
- Những giai đoạn bị trễ hoặc không đủ dữ liệu để quy trách nhiệm.

### 13.1. Ngân sách frame là một giới hạn hữu ích, không phải stopwatch đơn giản

Ở tần số hiển thị giả định:

\[
T_{\mathrm{frame}}=\frac{1000}{f_{\mathrm{Hz}}}\ \mathrm{ms}
\]

| Refresh rate | Khoảng thời gian lý thuyết giữa hai lần refresh |
|---|---:|
| 60 Hz | ≈ 16,67 ms |
| 90 Hz | ≈ 11,11 ms |
| 120 Hz | ≈ 8,33 ms |

**Không** diễn giải máy 120 Hz thành “mọi hàm Main phải dưới 8,33 ms hoặc app hỏng”. Công việc có thể chạy song song và được pipeline giữa frame; deadline thực, scheduling, jitter và compositor phải xem trong trace. Nhưng một đoạn CPU-bound liên tục 34 ms trên Main rất đáng kiểm tra vì có thể ngăn xử lý input/frame.

### 13.2. Frame overrun và slow frame

Khi Frame Timeline có thông tin deadline/actual, so sánh frame hoàn thành so với deadline của chính frame đó. Một frame kéo dài quá ngân sách có thể tạo jank; song vẫn phải xác định nó có liên quan trực tiếp đến **nội dung N42 đang xuất hiện** hay chỉ là animation/gesture song song.

### 13.3. Choreographer, Compose và RenderThread

Không được mặc định tất cả recomposition, layout và draw của Compose được Perfetto vẽ thành từng ô có tên rõ. Một số trace cần instrumentation/plugin/source chuyên biệt để thấy chi tiết; có thể bổ sung Android Studio Layout Inspector và Compose tracing khi được hỗ trợ, nhưng đo bằng cùng build/context và chú ý overhead.

### 13.4. GPU delay không tự chứng minh logic ViewModel chậm

Nếu state Ready đã xuất hiện trong trace trước frame jank và UI/RenderThread bận sau đó, giả thuyết bottleneck dịch từ Room sang rendering. Để kết luận GPU bị nghẽn, cần data source/timing liên quan GPU có đủ độ phân giải; chỉ thấy RenderThread dài chưa chứng minh chắc chắn GPU busy.

## 14. Đọc timeline mẫu: từ tap đến frame hiển thị

Sau đây là một **timeline hoàn toàn giả định**, dùng để luyện cách nối các mốc; không phải kết quả đo từ máy hay phiên Android cụ thể.

**Timeline giả định của một lần mở A/N42 (đơn vị mili giây từ marker tap)**

| Mốc | Khoảng | Thành phần | Ý nghĩa |
|---|---:|---|---|
| A | 0–5 ms | Main: tap handler | Xử lý click, gửi ý định mở note |
| B | 5–13 ms | Main: navigation/init | Mở route, ViewModel bắt đầu load |
| C | 13–68 ms | Room request span | Tổng elapsed 55 ms, có chờ executor/I/O |
| D | 68–100 ms | Main: mapping lớn | CPU-bound 32 ms |
| E | 100–111 ms | ViewModel/StateFlow | Publish Ready và schedule UI |
| F | 111–130 ms | Main: recomposition/layout | Chuẩn bị nội dung mới |
| G | 130–149 ms | RenderThread/graphics | Xử lý khung hình |
| H | 149–166 ms | Display pipeline | Chờ tới mốc hiển thị được quan sát |

Trong ví dụ được **cố ý đơn giản hóa thành các đoạn không overlap**, tổng elapsed:

\[
5+8+55+32+11+19+19+17=166\ \mathrm{ms}
\]

Trên trace thực, Room, Main, RenderThread và hệ thống **thường có phần chạy chồng nhau**. Khi đó cộng mọi `dur` của tất cả slices cho ra tổng work time, **không phải** tổng latency của người học.

### 14.1. Chọn start và end từ trước

**Start:** điểm app nhận callback chạm mở N42 (marker tap), không phải thời điểm ngón tay thật chạm mặt kính nếu trace không có sensor/input source phù hợp.

**End:** thời điểm frame chứa nội dung Ready được xác định hoặc một proxy cụ thể đã được kiểm chứng. Trong ví dụ end=166 ms là giả định có thể gắn với frame. Nếu trace chỉ biết state Ready tại 111 ms, **chỉ** được báo “tap-to-Ready ≈111 ms”, không báo “tap-to-displayed=111 ms”.

### 14.2. Kiểm tra ba nghi phạm

- C: Room span 55 ms, cần tách queue, query và I/O trước khi sửa SQL.
- D: mapping 32 ms **trên Main** là ứng viên lớn cho jank.
- F/G: UI/layout/render tổng nhiều thời gian, nhưng phải xác định frame schedule và overlap.

Có thể ưu tiên thử offload/giảm mapping trước, sau đó đo lại; **không kết luận chắc** lỗi chỉ từ bảng minh họa.

### 14.3. Đo chiều rộng không giống đo nguyên nhân

Nếu `Room.load` kéo dài 55 ms và `mapRows` 32 ms, hai đoạn có thể chồng nhau trong một pipeline khác với giả định. Trước khi tuyên bố “giảm 32 ms thì tap giảm 32 ms”, kiểm critical path: mapping có thực nằm trên đường quyết định frame đầu tiên không?

## 15. Critical path: tránh cộng chồng thời gian

**Critical path** là chuỗi phụ thuộc thời gian quyết định lúc một kết quả có thể hoàn thành. Nó khác tổng CPU time hoặc tổng duration của mọi hoạt động chạy trong khoảng ấy.

### 15.1. Hai công việc song song

~~~text
t=0ms ─────────────────────────────────────── t=100ms
  Worker sync A:  ████████████████████  (60ms)
  Room load N42:  ██████████            (30ms)
  Compose frame:            ████████    (25ms)

Tổng duration các slice: 60 + 30 + 25 = 115ms.
Khoảng wall từ t=0 đến t=100: 100ms.
Không thể nói user đã đợi 115ms.
~~~

Hình chỉ minh họa; các thanh không biểu thị chính xác overlap theo tỷ lệ. Nếu Worker độc lập với note đang mở, 60 ms của nó **không tự** nằm trên critical path. Có thể tác động gián tiếp qua CPU/lock contention, cần thêm evidence.

### 15.2. Dependency bắt buộc

Ví dụ Room trả row, sau đó ViewModel map và Compose render. Nếu compose không thể render nội dung cho tới khi mapping hoàn thành, mapping nằm trên đường phụ thuộc. Nhưng một analytics upload chạy song song có thể không nằm trên đường phụ thuộc, dù trace marker dài.

### 15.3. Câu hỏi tự hỏi khi đọc slice

1. Slice này làm gì, ở thread nào?
2. Nó thực sự chạy CPU hay đợi?
3. Nó nằm trước deadline/kết quả cần đo?
4. Công việc kế tiếp có phải chờ nó không?
5. Sự phụ thuộc được thể hiện bằng trace/flow marker hay chỉ suy từ khoảng gần nhau?
6. Có thể giảm nó mà không làm giảm phần khác vì overlap?
7. Test đối chứng nào chứng minh sửa nó cải thiện latency?

### 15.4. Dùng differential experiment

Thử bật/tắt một tối ưu như caching, tách mapping off Main, thêm Room index, hoặc tạm dừng một sync worker **trong môi trường đo có kiểm soát**. Nếu p95 gesture latency giảm cùng với thay đổi slice/CPU wait tương ứng, lập luận nhân quả mạnh hơn việc nhìn một trace duy nhất.

## 16. Nối Compose click, StateFlow, Room và frame bằng markers

Một thiết kế instrumentation có thể dùng tên cố định theo giai đoạn:

| Marker | Loại | Điểm đặt |
|---|---|---|
| `StudyNotes.openNote` | Async | Bắt đầu từ intent, kết thúc theo mốc outcome được định nghĩa |
| `StudyNotes.tap.openNote` | Sync | Trong `onClick`, không suspend |
| `StudyNotes.nav.submit` | Sync | Gọi navigation request |
| `StudyNotes.vm.setLoading` | Sync | Sửa state Loading trong đoạn đồng bộ |
| `StudyNotes.room.await` | Async hoặc start/end events | Từ lúc gọi DAO tới lúc có kết quả |
| `StudyNotes.mapNoteRows` | Sync | Mapping CPU-bound đồng bộ |
| `StudyNotes.vm.setReady` | Sync | Publish state Ready |
| `StudyNotes.ui.contentObserved` | Instant/short sync | Mốc app biết content vào UI state/layout theo định nghĩa |
| Frame-related tracks | Nguồn hệ thống | Đối chiếu deadline/actual frame nếu có |

### 16.1. Instrument ở ranh giới nghiệp vụ

Nên đặt marker ở những điểm **có ý nghĩa với câu hỏi** như “bắt đầu load”, “kết quả Room có mặt”, “state Ready”, “UI render”; không đặt begin/end cho từng getter/setter nhỏ gây nhiễu.

### 16.2. Không gắn sync marker qua toàn bộ `suspend fun`

Một coroutine có thể đổi thread giữa hai điểm suspend. Dùng begin/end async marker hoặc hai mốc sự kiện cộng correlation ID; nếu muốn đo CPU xử lý của từng đoạn, đặt sync section trong đoạn không suspend và đóng bằng `finally`.

### 16.3. StateFlow emission không phải frame

`MutableStateFlow.value = Ready` có thể xảy ra vài lần trước frame tiếp theo. Compose collector cũng có thể không hoạt động khi lifecycle dưới STARTED. Trace `vm.setReady` là mốc dữ liệu, không phải bằng chứng pixel N42 đã lên màn.

### 16.4. Đặt marker đúng chỗ để không tự tối ưu sai

Nếu một profile chỉ ghi `StudyNotes.loadFromRoom` và thấy 90 ms, không biết tổng tap-to-frame bao nhiêu. Trước khi tối ưu SQL, thêm `onClick` và frame evidence để biết Room có nằm trên critical path không.

## 17. WorkManager xuất hiện trong trace: liên quan hay trùng hợp?

StudyNotes có outbox đồng bộ offline qua WorkManager. Khi user mở N42, Worker có thể đang sync N43.

~~~text
t=0    User tap N42.
t=8    ViewModel bắt đầu DAO observe N42.
t=10   Worker của N43 thực hiện Room transaction.
t=25   DAO N42 chưa hoàn tất.
t=80   UI N42 Ready.
~~~

Nếu chỉ nhìn Worker chạy t=10–60, không đủ kết luận chính nó gây 55 ms chờ. Có thể:

1. Query N42 đợi transaction lock của Worker;
2. SQLite executor queue sau các công việc khác;
3. CPU core contention;
4. Disk flush I/O;
5. Hoặc không liên quan và query N42 chậm do thiếu index.

### 17.1. Dấu hiệu giúp phân biệt

| Bằng chứng | Gợi ý |
|---|---|
| Room query N42 bắt đầu nhưng bị chờ lock trùng transaction | Kiểm contention/transaction granularity |
| Main thread đang runnable lâu trong khi nhiều threads chiếm CPU | Kiểm scheduler/CPU contention |
| Worker chạy trong background nhưng Main/DAO không bị chờ, frame bình thường | Worker có thể chỉ trùng thời điểm |
| Tắt Worker trong A/B test và latency giảm lặp lại | Củng cố giả thuyết, vẫn cần kiểm biến nhiễu |
| Room index được thêm, query duration giảm qua nhiều run | Củng cố nguyên nhân dữ liệu/query |

### 17.2. Không sửa WorkManager thành polling liên tục để “tối ưu”

WorkManager dành cho việc có thể trì hoãn, có constraints và backoff, không hứa chạy đúng mốc mili giây. Nếu người dùng cần thấy note local ngay, hãy tối ưu **đường Room→UI**, không biến UI thành luồng chờ Worker upload mới render.

### 17.3. Không nhận định an toàn dữ liệu từ trace

Trace có thể cho thấy Room transaction 18 ms, nhưng không chứng minh outbox đã ACK đúng hoặc người dùng không mất bản nháp. Cần Room/integration tests riêng cho correctness. Performance improvement không được đổi lấy ghi dữ liệu sai.

## 18. Tìm Main-thread work gây jank

Ví dụ anti-pattern trong một Composable:

~~~kotlin
@Composable
fun ExpensiveNotesList(
    notes: List<NotePreview>
) {
    val sorted = notes.sortedBy { it.title.lowercase() }

    LazyColumn {
        items(sorted, key = { it.noteId }) { note ->
            Text(note.title)
        }
    }
}
~~~

Việc sort toàn bộ danh sách trong body Composable có thể chạy lại khi recomposition và tạo CPU work trên Main. Với dữ liệu nhỏ, chưa chắc có vấn đề; **trace phải chứng minh tốn đáng kể** trên hành trình đang đo.

### 18.1. Kiểm giả thuyết bằng trace

- Có slice recomposition/layout dài trên Main ngay sau state Ready.
- `StudyNotes.sortNotes` marker chứa phần lớn thời gian khi có sort.
- CPU Running chiếm nhiều trong slice đó.
- Dữ liệu Room đã sẵn từ trước nhưng frame trễ tới sau sort.
- Khi chuyển sort vào data layer/producer hoặc dùng memoization phù hợp, marker và frame metrics cải thiện trong các run tương đương.

### 18.2. Một bản sửa có thể thử

~~~kotlin
@Composable
fun NotesList(
    sortedNotes: List<NotePreview>
) {
    LazyColumn {
        items(
            items = sortedNotes,
            key = { it.noteId }
        ) { note ->
            Text(note.title)
        }
    }
}
~~~

Để danh sách được sort **trước khi render** (repository/Flow/ViewModel theo dữ liệu hiện hành), tránh recompute nếu không đổi input. Tuy nhiên, không mặc định đẩy sort xuống `Dispatchers.IO` chỉ vì là background: CPU-bound nên xét Default hoặc SQL ORDER BY nếu phù hợp database/index; đo lại. Với Paging, ổn định keys và workload khác.

### 18.3. `remember` không phải lời giải cho mọi CPU work

`remember(notes)` có thể cache theo key khi list instance/equality đúng, nhưng nếu list được tái tạo liên tục, cache vẫn không hiệu quả. Nếu sorting/query là công việc dữ liệu chính, đưa nó về đúng layer và test invariants thay vì chỉ thêm remember tùy ý.

## 19. Room: query, transaction, executor và contention

Một Room DAO có thể nhanh trên 20 rows và chậm trên 20.000 rows. Đọc trace nên liên hệ thời gian request với **kích thước dữ liệu, index và thread**.

### 19.1. Các câu hỏi gợi ý

- Query đã có index trên `(accountId, noteId)` hoặc `(accountId, updatedAt)` theo nhu cầu chưa?
- App có đang đọc toàn bộ body/attachments để dựng mỗi list item không?
- Có mapping khối lượng lớn chuyển về Main không?
- Transaction của Worker có giữ khóa lâu trong khi UI đọc không?
- DAO Flow có phát quá nhiều cập nhật do writes nhỏ liên tục không?
- Có paging/filter/sort ở đúng layer không?
- Có lỗi N+1 query khi lặp qua từng note không?

### 19.2. Trace chỉ chỉ ra thời gian, không xác nhận SQL query plan

Nếu nghi query thiếu index, cần xem SQLite query plan/Room integration ngoài trace, ví dụ `EXPLAIN QUERY PLAN` trong môi trường kiểm thử phù hợp. Trace nói “khoảng chờ lớn”, còn query plan chỉ ra cách SQLite tìm row. Kết hợp cả hai mới đủ để quyết định index có ý nghĩa.

### 19.3. Read/write contention không mặc định luôn gây UI block

SQLite WAL và Room có khả năng cho đọc/ghi đồng thời theo cấu hình; cấu trúc transaction, connection pools và lock khác theo phiên bản. Không khẳng định “cứ có Worker ghi là mọi Room read bị khóa”. Cần trace/DB evidence và một thử nghiệm tái hiện.

### 19.4. Chỉ tối ưu trên dataset đại diện

Query nhanh hơn với database rỗng không đảm bảo người dùng nhiều sổ tay được lợi. Dùng fixture mô tả row counts, index, state của WAL/cache và nhóm máy, chạy nhiều lượt.

## 20. Coroutine dispatch: đo đường chuyển context

Một hàm `withContext(Dispatchers.IO)` không làm công việc biến mất; nó đổi nơi thực thi và có thể thêm queue/scheduling. Điều cần đo là **độ trễ người dùng và mức tranh Main**, không chỉ thời gian một hàm.

~~~kotlin
class NotesMapper(
    private val computeDispatcher: CoroutineDispatcher
) {
    suspend fun map(
        rows: List<NoteEntity>
    ): List<NotePreview> =
        withContext(computeDispatcher) {
            Trace.beginSection("StudyNotes.mapRows")
            try {
                rows.map { row ->
                    NotePreview(row.noteId, row.title)
                }
            } finally {
                Trace.endSection()
            }
        }
}
~~~

Đoạn marker nằm **bên trong** khối đồng bộ của `withContext` và không có suspend call trong `rows.map`; `Trace.beginSection/endSection` được cân bằng trên thread thực thi đó. Trong ứng dụng thật, inject `Dispatchers.Default` cho CPU mapping có thể phù hợp hơn IO; nếu dùng SQL projection/sort có thể không cần map toàn bộ.

### 20.1. Vì sao cần marker trước và sau context switch?

Slice `mapRows` chỉ đo phần thực thi bên trong, **không** gồm thời gian coroutine đợi được dispatch vào worker hoặc quay về Main. Nếu nghi scheduling overhead, đặt async marker quanh toàn bộ yêu cầu mapping và sync marker cho CPU work, sau đó đối chiếu.

### 20.2. Main rảnh hơn nhưng tổng latency chưa chắc thấp hơn

Chuyển mapping 3 ms sang Default có thể thêm overhead 2 ms và không giảm frame jank rõ rệt. Chuyển mapping 35 ms khỏi Main có thể giúp frame mượt hơn, dù tổng wall của một request tăng hoặc không đổi. Đo **cả input responsiveness/frame metrics và tap-to-content**, không chỉ một stopwatch.

### 20.3. Với IO chặn thật, chọn dispatcher hợp lý

Một thao tác blocking I/O nên dùng boundary/dispatcher phù hợp; nhưng Room suspend APIs thường đã có cơ chế executor riêng. Không bọc mọi DAO suspend call bằng `withContext(Dispatchers.IO)` một cách máy móc trước khi hiểu behavior của Room và trace.

## 21. Perfetto Trace Processor SQL: tìm các slice bằng tên

Khi trace có nhiều track hoặc hàng nghìn slices, truy vấn theo tên marker giúp tìm nhanh các lần thao tác được instrument. Perfetto có **Trace Processor SQL** với những bảng như `slice`, `track`, `thread_track`, `thread` và `process` trong các trace phù hợp.

Một truy vấn cơ bản:

~~~sql
SELECT
    name,
    ROUND(ts / 1e6, 3) AS start_ms,
    ROUND(dur / 1e6, 3) AS duration_ms,
    track_id
FROM slice
WHERE name LIKE 'StudyNotes.%'
  AND dur >= 0
ORDER BY ts;
~~~

Trong schema thường dùng, `ts` và `dur` là **nanosecond**, chia `1e6` để được millisecond. Điều kiện `dur >= 0` loại các khoảng chưa có duration hữu hạn. **Không** lấy một thời điểm `start_ms` trong trace rồi xem là Unix timestamp giờ địa phương; nó là thời gian trong timeline của phiên trace.

### 21.1. Gắn thread/process cho các slices đồng bộ

~~~sql
SELECT
    p.name AS process_name,
    t.name AS thread_name,
    s.name AS slice_name,
    ROUND(s.ts / 1e6, 3) AS start_ms,
    ROUND(s.dur / 1e6, 3) AS duration_ms
FROM slice s
JOIN thread_track tt ON s.track_id = tt.id
JOIN thread t ON tt.utid = t.utid
LEFT JOIN process p ON t.upid = p.upid
WHERE s.name LIKE 'StudyNotes.%'
  AND s.dur >= 0
ORDER BY s.ts;
~~~

Truy vấn này chỉ xét **slice nằm trên thread tracks**; các **async sections** có thể nằm trên track khác và không hiện trong kết quả. Nếu một marker thiếu ở truy vấn thứ hai nhưng có ở truy vấn thứ nhất, kiểm track type/schema, không vội kết luận instrumentation lỗi. Tên cột/bảng và khả năng truy vấn tùy phiên bản Trace Processor/data source; xem schema của trace thực nếu không tương thích.

### 21.2. Vì sao không chỉ nhóm theo tên rồi SUM(duration)?

~~~sql
SELECT name, SUM(dur) / 1e6 AS total_ms
FROM slice
WHERE name LIKE 'StudyNotes.%'
  AND dur >= 0
GROUP BY name;
~~~

Câu truy vấn có thể hữu ích để xem **tổng thời lượng marker xuất hiện** trong một đoạn trace, nhưng không cho biết **latency của một tap**. Nó có thể cộng các lượt tap khác nhau, các slices lồng nhau hoặc những việc chạy song song. Muốn kết luận cho một hành trình, lọc đúng time window/correlation và phân tích critical path.

### 21.3. Không kết hợp frame SQL thiếu ngữ cảnh

Frame Timeline có các tables/tracks riêng khi trace cung cấp. Trước khi viết SQL phân vị frame, xác minh bảng và trường thực được sinh ra; **không** tự ghép `slice.dur` của `Choreographer#doFrame` rồi khẳng định đó là đầy đủ frame overrun. Có thể dùng bảng/metric dựng sẵn của Perfetto nếu có và kiểm định nghĩa metric.

### 21.4. SQL giúp tìm mốc, không tự giải thích code

Kết quả `StudyNotes.mapNoteRows duration=30ms on main` là một quan sát; nguyên nhân có thể là list lớn, allocation, GC, key derivation hoặc code khác được bọc trong marker. Phải xem slice con, stack sampling nếu có và tối ưu có đối chứng.

## 22. Capture qua dòng lệnh và giới hạn cấu hình

Android cung cấp khả năng trace qua **Perfetto command-line**, nhưng tên flags/data sources và quyền truy cập có thể khác theo hệ điều hành/thiết bị. Nếu dùng CLI, chọn config từ tài liệu Perfetto dành cho phiên bản thực tế.

Lệnh khám phá hữu ích trên thiết bị:

~~~bash
adb devices
adb shell perfetto --help
adb shell atrace --list_categories
~~~

Các lệnh trên **không tự thu trace**, chỉ giúp xác nhận thiết bị và công cụ/các categories mà thiết bị công bố. Khi capture CLI, nên xác định:

- **Config**: sources/sampling/atrace app categories cần thiết.
- **Output**: đường dẫn trace trong vùng thiết bị cho phép, rồi copy về máy phân tích theo công cụ hỗ trợ.
- **Duration/buffer**: đủ chứa gesture và tránh event loss.
- **Target package**: đảm bảo app markers được bật/thu trong đúng process.
- **Privacy**: không thu thập/đẩy trace từ user thật lên kho công khai.

### 22.1. Không tự đo bằng lệnh chưa kiểm trên thiết bị

Một đoạn command copy từ blog cũ có thể không tương thích nguồn data trên Android mới hoặc tạo trace thiếu Frame Timeline. Cần kiểm capture thành công, có mốc marker và dữ liệu frame/scheduler theo mục tiêu **trước khi** dùng kết quả làm báo cáo.

### 22.2. Trace bị tràn buffer

Khi có event loss, phần timeline mất lát cắt; việc tính duration/correlation có thể thiếu đoạn. Đọc metadata cảnh báo và điều chỉnh buffer/thời lượng/data sources. Không ước lượng một thread “rảnh” chỉ vì khoảng đó bị mất dữ liệu.

### 22.3. Dùng trace dài chỉ khi câu hỏi cần

Một lần mở N42 chỉ chiếm một phần giây; thu đoạn phù hợp giúp dễ tái hiện. Nếu câu hỏi là “Worker sync định kỳ 30 phút có gây vấn đề không?”, cần một protocol khác, có sự đồng ý và chọn sources phù hợp, không dùng cùng config sampling liên tục nặng như trace jank vài giây.

## 23. Macrobenchmark và JankStats bổ sung cho một trace cụ thể

Một trace giúp tìm **nguyên nhân khả dĩ của một lần thao tác**; benchmark cung cấp **phân phối thời gian qua nhiều lần**. Để đánh giá cải tiến, thường cần cả hai.

### 23.1. FrameTimingMetric

Trong AndroidX Macrobenchmark, `FrameTimingMetric` giúp đo phân phối frame timing trong một kịch bản thực thi trên thiết bị. Kết hợp với trace để xem những frames chậm có liên quan đến marker nào. Không mặc định một lần `FrameTimingMetric()` đã xác nhận nội dung N42 hiện trước mốc chính xác nếu block đo chứa các animation hoặc hành động khác.

### 23.2. Ví dụ benchmark theo thao tác

~~~kotlin
@RunWith(AndroidJUnit4::class)
class OpenNoteBenchmark {
    @get:Rule
    val rule = MacrobenchmarkRule()

    @Test
    fun openNoteFrameTiming() = rule.measureRepeated(
        packageName = "com.example.studynotes",
        metrics = listOf(FrameTimingMetric()),
        iterations = 10,
        setupBlock = {
            startActivityAndWait()
        },
        measureBlock = {
            val target = device.wait(
                Until.findObject(By.text("Kotlin Flow")),
                5_000
            ) ?: error("Không tìm thấy dòng N42")
            target.click()
            device.waitForIdle()
        }
    )
}
~~~

Đây là **khung benchmark minh họa**: cần dependencies/imports AndroidX Macrobenchmark, AndroidX Test/JUnit4 và UIAutomator, đúng `packageName` thực tế, benchmark build variant/profileable và test fixture nhất quán. Một kịch bản production cần reset về màn danh sách trước **mỗi lần** đo, phân biệt warm/cold state, tránh UiAutomator chọn nhầm note khác cùng tiêu đề và kiểm chính sách hệ thống trước khi chạy. Benchmark instrumentation có hạn chế chạy trên build debuggable; tham khảo tài liệu version đang sử dụng.

### 23.3. StartupTimingMetric không thay kịch bản mở note

`StartupTimingMetric` dùng cho startup app, còn bài chính là một **tap trong ứng dụng đã mở**. Nếu muốn đo cold launch mở sâu vào N42, đó là kịch bản mới, cần tách startup latency khỏi navigation/Room latency.

### 23.4. JankStats cho runtime

JankStats/FrameMetrics có thể bổ sung thông tin khung hình chậm và state người dùng đang làm, nhưng phải cấu hình/tên state ở app có kiểm soát, không nhúng dữ liệu cá nhân. Cũng cần test trên thiết bị/API mục tiêu vì thời điểm/độ chi tiết metrics không giống nhau.

### 23.5. Macrobenchmark không tự là “bằng chứng của từng cạnh”

Nếu benchmark p95 cải thiện, trace trước–sau cho biết **slice nào thay đổi**. Nếu trace chỉ rõ mapRows giảm nhưng frame p95 không đổi, bottleneck có thể chuyển sang phần khác, hoặc tác vụ đó không nằm trên critical path của user.

## 24. Mô hình so sánh before/after có đối chứng

Giả sử đội sửa màn danh sách để mapping từ Room chạy trên dispatcher CPU thích hợp thay vì Main. Trước khi đo, xác định:

**Giả thuyết:** `StudyNotes.mapNoteRows` đang chạy 30–35 ms trên Main, làm chậm phản hồi và frame khi mở N42. Sau sửa, Main nên ít bị block hơn; tap-to-content và frame metrics **có thể** cải thiện.

**Không thay cùng lúc:** database rows, thuật toán sort, API/backend, thiết bị, tình trạng cache, hình ảnh và mạng. Nếu thay nhiều biến, khó xác định nguyên nhân.

### 24.1. Ví dụ số liệu giả định cho 5 lượt

**Tap-to-Ready (ms), cùng điều kiện giả định**

| Lượt | Baseline A | Sau sửa B |
|---|---:|---:|
| 1 | 182 | 122 |
| 2 | 145 | 131 |
| 3 | 158 | 119 |
| 4 | 199 | 143 |
| 5 | 171 | 124 |

Sắp xếp A: 145, 158, **171**, 182, 199. Median(A) = 171 ms.

Sắp xếp B: 119, 122, **124**, 131, 143. Median(B) = 124 ms.

Chênh lệch median giả định:

\[
\Delta = 171 - 124 = 47\ \mathrm{ms}
\]

\[
\mathrm{Reduction} = \frac{47}{171}\cdot100\% \approx 27{,}5\%
\]

Đây **không** phải kết quả benchmark thật, và 5 lượt quá ít để báo p95/p99 một cách tin cậy. Chỉ sử dụng các số để luyện cách báo median và phân biệt **tap-to-Ready** (mốc dữ liệu) với **tap-to-displayed** (mốc frame).

### 24.2. Bổ sung frame metrics

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Median tap-to-Ready | Mức điển hình của xử lý dữ liệu | Xem phần Room/VM |
| p95 tap-to-Ready | Nhóm chậm ở đuôi phân phối | Cần nhiều run đại diện |
| Median/p95 tap-to-display proxy | Gần hơn trải nghiệm nội dung xuất hiện | Định nghĩa end marker rõ |
| Janky frame count/rate | Mức giật khi render trong hành trình | Ghi refresh rate và cách tính |
| Main CPU running | Mức tiêu thụ CPU trên đường UI | Không đồng nhất với wall latency |
| Runnable wait | Chờ CPU được cấp lượt | Cần scheduler evidence |
| Room span duration | Queue/query/dispatch elapsed | Cần tách thành phần |
| Worker contention indicator | Trùng tải background | Không tự kết luận causality |

### 24.3. Thứ tự chạy A/B

Thử nghiệm có thể dùng trình tự A–B–B–A hoặc randomize thứ tự để giảm bias do máy nóng dần/cache ấm lên. Dành thời gian chuẩn hóa điều kiện nếu máy throttling. Không chạy tất cả baseline lúc máy lạnh và tất cả optimized lúc máy nóng rồi coi chênh lệch là do code.

### 24.4. Báo độ không chắc chắn

Với nhiều lượt hơn, báo phân phối/median/p90/p95 và sự biến thiên giữa các thiết bị. Nếu độ biến thiên lớn, cần lặp thêm hoặc phân nhóm. Không dùng số lẻ quá chi tiết như “cải thiện chính xác 27,48573%” từ phép đo 5 lần và một bảng minh họa.

## 25. Phân biệt latency, throughput, jank, CPU và năng lượng

Những khái niệm sau thường bị trộn:

| Chỉ số | Câu hỏi | Không được suy |
|---|---|---|
| **Latency** | Một tap mất bao lâu tới mốc end? | Bao nhiêu tap/giây app luôn xử lý được |
| **Throughput** | Có thể xử lý bao nhiêu request/s trong tải liên tục? | Một tap riêng lẻ chắc chắn mượt |
| **Frame pacing/jank** | Frame có lỡ deadline/giật không? | Room query chắc chắn sai |
| **CPU time** | Thread dùng CPU bao lâu? | Tất cả là thời gian người dùng chờ |
| **Wall elapsed** | Từ start đến end bao lâu? | Thread luôn chạy CPU cả khoảng đó |
| **Memory/GC** | Allocation và GC có tác động thời gian không? | Mọi chậm đều do GC |
| **Energy** | Thiết bị tốn năng lượng bao nhiêu? | Một trace CPU có thể tính mAh trực tiếp |

### 25.1. Tối ưu latency không nhất thiết tối ưu pin

Một cách làm chạy nhiều threads để hoàn tất nhanh có thể cải thiện latency nhưng dùng CPU hơn hoặc kích hoạt điện năng cao; ngược lại batch background work có thể tiết kiệm điện nhưng tăng độ trễ nếu người dùng phải đợi. Với tính năng cần cân bằng, đo thêm power metrics phù hợp và UX, không dùng trace CPU làm wattmeter.

### 25.2. Thao tác mất 200 ms nhưng frame vẫn mượt

Một màn có thể render skeleton nhanh, rồi load content 200 ms trên thread nền mà không có jank. Người dùng vẫn phải chờ nội dung, nhưng UI không bị freeze. Báo **tap-to-content** và **jank** riêng, tránh gọi tất cả là “đơ màn hình”.

### 25.3. Một frame jank không định nghĩa toàn bộ hành trình

Nếu một khung hình chậm do animation không liên quan, không nên đổ cho DAO của N42. Cần đánh dấu vùng tương tác và frame cụ thể, đồng thời nhìn phân phối lặp.

## 26. GC, Binder và disk I/O: ba nghi phạm cần bằng chứng riêng

### 26.1. GC/allocations

Một lát GC nằm gần t=70 ms có thể trùng với chậm, nhưng cần nhìn pause duration và thread states. Nếu GC diễn ra song song hoặc pause nhỏ so với tổng trễ, nó có thể không nằm trên critical path. Kiểm lượng allocation và loại object tạo trong callback/recomposition; đừng tối ưu GC bằng cách giữ mọi object trong singleton gây memory leak.

### 26.2. Binder/IPC

Nếu Main thread gọi dịch vụ hệ thống đồng bộ và phải chờ response, trace có thể cho thấy Binder-related events. Xác định đường gọi và bên nhận, nhưng không suy mọi Binder call đều lỗi: nhiều hệ thống Android cần IPC. Mục tiêu là tránh **đợi lâu trên Main trong critical path**, không xóa IPC bừa bãi.

### 26.3. Disk I/O

Room/SQLite có thể đang đợi đọc trang DB hoặc flush transaction, đặc biệt ở cold cache. Nếu trace có I/O events cùng thời gian query, đó là manh mối; để xác minh, xem query plan, row count, transaction size, WAL/caches và thử nghiệm ổn định. Không kết luận “SSD chậm” chỉ vì query span dài.

### 26.4. Khóa/mutex contention

Một transaction dữ liệu kéo dài có thể chặn thao tác khác. Nếu trace có `futex`/lock wait hoặc call stacks, xem owner/đường phụ thuộc. Không di chuyển khóa sang thread khác mà không giải quyết việc giữ khóa quá lâu hoặc tranh resource.

### 26.5. Không ghi trace marker cho dữ liệu nhạy cảm

Khi chẩn đoán, chỉ dùng category như `Room.query.notes` hoặc `NoteList.mapRows`; không ghi SQL có values chứa body ghi chú, tài khoản, token hoặc dữ liệu vị trí.

## 27. Đặt giả thuyết, sửa một nguyên nhân, đo lại

Một chu trình có kỷ luật:

~~~mermaid
flowchart TD
    Question["Câu hỏi UX cụ thể: tap N42 chậm"] --> Capture["Capture trace + benchmark baseline"]
    Capture --> Find["Xác định marker, critical path, frame"]
    Find --> Hypothesis["Giả thuyết có thể bác bỏ"]
    Hypothesis --> Change["Thay một nhân tố"]
    Change --> Repeat["Lặp cùng protocol, đo A/B"]
    Repeat --> Evidence{"Latency / jank cải thiện?"}
    Evidence -->|Có, ổn định| Decide["Giữ sửa, kiểm regression"]
    Evidence -->|Không hoặc chưa rõ| Revisit["Xem lại dữ liệu và nút thắt"]
    Revisit --> Hypothesis
~~~

### 27.1. Mẫu ghi chép một phát hiện

~~~text
Hành trình:
  Từ tap N42 đến UiState.Ready, không tính final display.

Thiết bị/build:
  Device X, API XX, Build A/B, 60 Hz, warm cache.

Quan sát baseline:
  mapNoteRows trên Main ~32ms trong trace đã chọn.
  Một số frame thời điểm đó quá deadline.
  Median tap-to-Ready giả định 171ms qua 5 run.

Giả thuyết:
  CPU mapping trên Main gây chậm frame và Ready.

Can thiệp:
  Chuyển mapping sang producer ở dispatcher CPU phù hợp.
  Giữ cùng dữ liệu, sort/index và UX.

Đối chiếu:
  Marker mapNoteRows không còn chiếm 32ms trên Main.
  Median tap-to-Ready giả định 124ms.
  Cần nhiều run/thiết bị và frame metrics để kết luận chắc.

Giới hạn:
  Hai trace đại diện không chứng minh toàn bộ population.
~~~

Không dùng mẫu “đã tối ưu 27,5%” làm báo cáo production từ dữ kiện giả định; thay bằng kết quả thật với provenance, run counts và mô tả protocol.

### 27.2. Khi một thay đổi làm latency xấu hơn

Nếu offload mapping khiến dispatcher queue dài, có thể rollback hoặc thử SQL projection/paging phù hợp. Tối ưu phải phục vụ trải nghiệm người dùng, không phục vụ việc “mọi marker đều nhỏ” nhưng tổng đường đi dài hơn.

### 27.3. Regression cần đo cả tính đúng

Nếu tối ưu bằng cache dữ liệu A/N42 nhưng lại render nhầm dữ liệu khi B login, benchmark có thể đẹp còn ứng dụng sai. Bổ sung tests account scoping, Room/Flow correctness và UX before/after; không đánh đổi bảo mật/dữ liệu lấy số đo.

## 28. Quy trình đọc trace từng bước khi gặp một bug thật

Một checklist chẩn đoán ngắn:

1. **Cố định hành trình:** user tap N42 một lần, kết thúc khi Ready/render theo định nghĩa.
2. **Xác nhận capture:** có đúng process, marker, CPU scheduling và frame tracks cần thiết.
3. **Xác định window:** lưu start/end timestamps, không dựa vào cảm giác.
4. **Đọc Main thread:** running, runnable, sleeping; nhận diện các slice dài.
5. **Đọc dữ liệu:** trace Room/query/mapping, xem executor và phần chờ.
6. **Đọc graphics:** app frame/deadline/RenderThread/SurfaceFlinger nếu có.
7. **Liên kết các mốc:** dùng async marker/correlation và dependency, tránh suy gần nhau = nguyên nhân.
8. **Tìm công việc nền:** WorkManager, GC, Binder, I/O có tranh resource thật không.
9. **Đề xuất giả thuyết kiểm được:** “map 32ms trên Main gây jank” thay vì “Android chậm”.
10. **Đo đối chứng:** cùng thiết bị, dataset, build config, run counts; đối chiếu phân phối.

### 28.1. Khi trace thiếu marker

Nếu code chưa instrument, xác định input gesture bằng frame/UIAutomator timeline và bổ sung app marker cho lần đo sau. Đừng thay thế bằng một nguồn timing không đồng bộ rồi ghép timestamp không cùng clock/trace domain mà không kiểm.

### 28.2. Khi không thấy frame jank

Có thể thao tác vẫn chậm nhưng render skeleton/Loading mượt; xét tap-to-content như metric khác. Hoặc capture thiếu Frame Timeline; kiểm config trước khi tuyên bố “không có jank”.

### 28.3. Khi một slice Room rất chậm nhưng Main không bị block

Nếu UI hiển thị loading và vẫn đáp ứng input, vấn đề có thể là **latency lấy nội dung**, không phải UI thread freeze. Ưu tiên index/projection/caching và UX placeholder phù hợp, không nhất thiết đổi toàn bộ Compose structure.

## 29. Những kết luận sai khi xem system trace

### 29.1. “Một slice dài 70 ms nghĩa là CPU thực thi 70 ms”

Không chính xác. Slice là elapsed duration của vùng đánh dấu, có thể chứa chờ event, lock, I/O hoặc bị preempt. Đối chiếu CPU Running/runnable/sleeping.

### 29.2. “WorkManager xuất hiện cạnh frame jank nên nó gây jank”

Chỉ là tương quan thời gian. Kiểm contention và thí nghiệm tắt/bật Worker có kiểm soát, không tự gán nguyên nhân.

### 29.3. “ViewModel đổi Ready nghĩa là nội dung đã hiển thị”

Không chắc. Compose/render/display còn có pipeline. Ghi rõ mốc end là Ready hay frame đã trình chiếu.

### 29.4. “Một lần trace nhanh là tối ưu thành công”

Không đủ. Cần nhiều run, phân phối, điều kiện máy, tránh warm/cold cache không cùng nhóm.

### 29.5. “Nếu không thấy IO event thì không có disk IO”

Chưa chắc trace có bật đúng data source hoặc buffer còn đủ. Không thấy không phải bằng chứng âm tính khi capture thiếu.

### 29.6. “Cộng durations tất cả tracks ra tổng latency”

Sai nếu nested/overlapping/parallel. Dùng wall-time start/end và critical path.

### 29.7. “Chuyển mọi thứ sang Dispatchers.IO là hết jank”

Không đúng: CPU-bound cần dispatcher phù hợp, Room suspend có executor riêng; chuyển context còn có overhead. Đo lại.

### 29.8. “Frame 60Hz có 16,67ms nên mọi hàm >16ms đều gây jank”

Không luôn đúng vì pipeline/parallelism và vị trí hàm so với frame; nhưng Main block dài cần điều tra.

### 29.9. “CPU sử dụng 90% chứng minh app tốn pin thêm 90%”

Không có quan hệ tuyến tính đơn giản; power phụ thuộc phần cứng, frequency, workload, radio, màn hình và thời gian.

### 29.10. “System trace tự kiểm thử tính đúng của ghi chú”

Không; nó không xác minh account isolation, note content, Room transaction hay sync ACK. Cần tests ứng dụng riêng.

## 30. Thực hành đọc một trace đã có mốc: N42 mở chậm

**Bối cảnh giả định:** người học mở A/N42 trong StudyNotes. Thiết bị kiểm thử giả định có màn **60 Hz**, dữ liệu Room cố định, app đã warm launch và không có request mạng bắt buộc để render note. Kết quả dưới đây là **mô phỏng học tập**, chưa phải trace thật.

### Dữ liệu giả định E1 — một lần mở N42

| Ký hiệu | Khoảng ms | Track / marker | Điều đã biết |
|---|---:|---|---|
| T0 | 0 | Main: `StudyNotes.tap.openNote` bắt đầu | App bắt đầu xử lý click |
| T1 | 0–5 | Main: tap handler | 5 ms wall |
| T2 | 5–13 | Main: navigation/load start | 8 ms wall |
| T3 | 13–68 | Async: `StudyNotes.room.await` | 55 ms elapsed |
| T4 | 15–83 | Worker sync một note khác | 68 ms elapsed, overlap với T3 |
| T5 | 68–100 | Main: `StudyNotes.mapNoteRows` | 32 ms elapsed, mostly CPU Running theo trace giả định |
| T6 | 100–111 | VM publish `Ready` và UI scheduling | 11 ms |
| T7 | 111–130 | Compose recomposition/layout | 19 ms |
| T8 | 130–149 | RenderThread/graphics | 19 ms |
| T9 | 149–166 | Display scheduling | 17 ms |
| End | 166 | Frame có nội dung N42 theo tiêu chí giả định | Tap-to-display proxy = 166 ms |

Trong phép diễn giải mô phỏng này, đường chính từ T0 đến End mất **166 ms**; Worker T4 chạy **song song**, không được cộng 68 ms vào 166 ms. T3 `room.await` dài **55 ms** không nhất thiết có nghĩa Room dùng CPU 55 ms; T5 trên Main có CPU work ~32 ms đáng khảo sát.

### Phần A — Tính toán và định nghĩa

1. Tổng thời gian từ tap marker đến `UiState.Ready` là bao nhiêu nếu mốc Ready được đặt tại **111 ms**?
2. Tổng từ tap marker đến frame chứa nội dung là bao nhiêu nếu mốc End = **166 ms**?
3. Vì sao không được cộng `55 + 68 + 32` rồi gọi kết quả là latency?
4. Worker T4 có đủ bằng chứng gây chậm truy vấn Room T3 chưa? Nêu ít nhất hai dữ liệu cần bổ sung.
5. Nếu trace chỉ có mốc Ready nhưng không có frame, có được báo tap-to-photon =111 ms không?

### Phần B — Nhận dạng bottleneck

1. Từ T5, viết giả thuyết cụ thể về mapping trên Main.
2. Vì sao không nên chỉ bọc `Room DAO suspend` bằng `withContext(IO)` trước khi điều tra?
3. Nếu Main Runnable 20 ms nhưng Running chỉ 3 ms trong một đoạn chờ, nên xem thêm loại track nào?
4. Nếu RenderThread chiếm nhiều thời gian sau khi VM Ready, cần dữ kiện gì để kết luận GPU/graphics bottleneck?
5. Nếu frame vẫn mượt nhưng note mất 300 ms mới hiện, đó là jank hay content latency?

### Phần C — Sửa có đối chứng

Giả sử thử chuyển mapping CPU-bound ra producer ở dispatcher phù hợp, giữ nguyên dataset và hành trình. Kết quả **giả định** của 5 run:

| Lượt | A: baseline (ms) | B: sau sửa (ms) |
|---:|---:|---:|
| 1 | 182 | 122 |
| 2 | 145 | 131 |
| 3 | 158 | 119 |
| 4 | 199 | 143 |
| 5 | 171 | 124 |

1. Tính median cho A và B.
2. Tính chênh lệch ms và tỷ lệ giảm median.
3. Vì sao không nên công bố p95 chắc chắn từ 5 run?
4. Nếu frame jank vẫn không đổi, hãy nêu hai giả thuyết.
5. Đề xuất cách cân bằng thứ tự A/B và điều kiện nhiệt độ/caches.

### Hướng tự đối chiếu — dữ liệu E1

| Câu | Kết luận đúng |
|---|---|
| A1 | **111 ms** là tap-to-Ready theo mốc đã định |
| A2 | **166 ms** là tap-to-display proxy theo giả định frame |
| A3 | Worker chạy song song, async/sync slices có thể overlap; tổng durations ≠ wall latency |
| A4 | Chưa; cần thread states, DB lock/I/O evidence, thí nghiệm có đối chứng |
| A5 | Không; Ready chưa chắc frame được trình chiếu |
| B1 | Mapping ~32 ms CPU trên Main có thể trì hoãn input/frame |
| B2 | Room suspend đã có executor behavior; cần biết queue/query/CPU thực |
| B3 | CPU scheduling/run queue, cores/frequency, competing processes |
| B4 | Frame Timeline + graphics/GPU tracks thích hợp và thiết bị hỗ trợ |
| B5 | Chủ yếu content latency; UI vẫn có thể render loading mượt |
| C1 | Median A = **171 ms**, B = **124 ms** |
| C2 | Giảm **47 ms**, tương đương ≈ **27,5%** trên dữ liệu giả định |
| C3 | Đuôi phân phối cần nhiều mẫu, 5 lượt có sai số lớn |
| C4 | Bottleneck khác trên critical path hoặc cải tiến không ảnh hưởng frame cần đo |
| C5 | Xen kẽ/randomize A/B, giữ thiết bị/data/build/caches, theo dõi thermal |

**Tiêu chí đạt:** người học phân biệt được wall time với CPU time, Ready với frame displayed, correlation với causality, và biết rằng “một tối ưu tốt” cần benchmark lặp cùng bằng chứng từ trace.

## 31. Thực hành mở rộng: bốn case độc lập

Các case sau **không nối tiếp nhau**. Mỗi case có fixture riêng; không lấy kết quả của case này áp sang case khác.

### Ca K1 — Tap mở ghi chú, Room chậm

~~~text
Trace giả định:
  tap.openNote 0–4 ms.
  room.await 4–92 ms.
  DAO executor Running trong 11 ms,
  Runnable 20 ms, còn lại sleeping/blocked.
  Ready tại 100 ms; frame tại 128 ms.

Yêu cầu:
  1. Tính tap-to-Ready và tap-to-frame.
  2. Phân biệt 88 ms room.await với 11 ms CPU Running.
  3. Nêu cách tìm lock/I/O/queue wait.
  4. Chọn hai thử nghiệm có đối chứng trước khi sửa SQL.
~~~

**Gợi ý:** tap-to-Ready = **100 ms**; tap-to-frame = **128 ms** theo các mốc ví dụ. `room.await` 88 ms là elapsed; nếu thread executor Running 11 ms, không thể nói Room dùng CPU 88 ms. Cần thêm trace scheduling/lock/SQLite/query plan và kiểm dataset.

### Ca K2 — Cuộn danh sách bị giật

~~~text
Thiết bị giả định 120 Hz.
Frame A được schedule lúc 0 ms, deadline 8,33 ms.
Actual frame finish giả định lúc 24 ms.
Trong trace có Main doFrame và mapRows chạy 15 ms.

Yêu cầu:
  1. Tính thời gian hoàn thành sau deadline theo các mốc.
  2. Trình bày vì sao chưa được kết luận 15 ms mapRows là nguyên nhân duy nhất.
  3. Đề xuất một thay đổi và cách đo lại.
~~~

**Gợi ý:** `24 - 8,33 ≈ 15,67 ms` quá deadline trong fixture này; đó là **phép trừ theo mốc được cung cấp**, không phải định nghĩa frame overrun áp cho mọi Frame Timeline. Cần xem scheduling, RenderThread, công việc song song và frame association.

### Ca K3 — Worker sync trùng với tap

~~~text
Có 20 run bật Worker và 20 run tắt Worker.
Mỗi nhóm chạy xen kẽ, cùng dataset/build.
Trong các run chậm, DAO N42 có lock-wait slice
trùng transaction của Worker theo trace.

Yêu cầu:
  1. Nêu bằng chứng mạnh hơn so với chỉ “chạy cùng lúc”.
  2. Giải thích vì sao cần kiểm transaction owner/DB concurrency.
  3. Đề xuất giới hạn transaction, batch sync hoặc scheduling
     mà không làm mất bản nháp Room/outbox.
~~~

**Gợi ý:** lock-wait và khác biệt lặp theo A/B củng cố giả thuyết; vẫn cần kiểm biến nhiễu, không tự đổi tính đúng của outbox. Không tắt đồng bộ vĩnh viễn chỉ để đạt benchmark nếu sản phẩm cần offline sync.

### Ca K4 — StateFlow nhanh, frame chậm

~~~text
tap at 0 ms.
ViewModel publishes Ready at 25 ms.
Compose UI doFrame work extends beyond a deadline.
RenderThread finishes frame at 92 ms.
User-perceived content appears at 108 ms.

Yêu cầu:
  1. Báo hai metrics khác nhau.
  2. Xác định nhóm công việc nên điều tra.
  3. Giải thích vì sao một test chỉ assert UiState.Ready là không đủ.
~~~

**Gợi ý:** tap-to-Ready = **25 ms**; tap-to-content ≈ **108 ms** theo fixture. Phải xem Compose/recomposition/layout/rendering/frame pipeline, không quy chậm cho Room chỉ vì nó nằm trong ViewModel.

## 32. Ma trận kiểm chứng khi đọc system trace

Bảng này là **phạm vi kiểm chứng của một chiến lược đo**, không phải yêu cầu phải tạo một test tự động duy nhất chứa tất cả ca.

| # | Tình huống | Cần kiểm trong trace/đo |
|---:|---|---|
| 1 | Chọn nhầm process của app | Kiểm PID/package và Main thread đúng |
| 2 | Có nhiều tap trong một capture | Xác định tap marker/cookie đúng |
| 3 | Tap callback chỉ 1 ms | Không coi đó là tap-to-display |
| 4 | StateFlow Ready trước frame | Phân biệt Ready và rendered |
| 5 | Không có app marker | Kiểm capture sources trước khi kết luận hàm không chạy |
| 6 | Marker trùng tên nhiều lần | Correlation ID/cookie hoặc time window |
| 7 | Async marker không kết thúc | Cân bằng begin/end cả cancel/error |
| 8 | Sync marker giữ qua suspend | Phát hiện thiết kế tracing sai |
| 9 | BeginSection không có finally | Sửa marker không cân bằng khi exception |
| 10 | Marker chứa email/token | Phát hiện và loại bỏ dữ liệu nhạy cảm |
| 11 | Trace quá dài | Chọn lại window/buffer |
| 12 | Trace có cảnh báo event loss | Không lấy khoảng trống làm idle evidence |
| 13 | Missing Frame Timeline | Kiểm Android/config, dùng metric phù hợp khác |
| 14 | 60 Hz versus 120 Hz | Ghi refresh rate, deadline tương ứng |
| 15 | Main Running lâu | Nghi CPU-bound work, tìm slice/stack |
| 16 | Main Runnable chờ lâu | Kiểm scheduler contention/other threads |
| 17 | Main Sleeping lâu | Kiểm IPC/lock/I/O với evidence bổ sung |
| 18 | RenderThread dài | Kiểm frame/graphics source trước khi quy GPU |
| 19 | Binder call trên Main | Kiểm IPC wait/critical path |
| 20 | GC gần một frame | Kiểm GC pause và overlap/causality |
| 21 | Room query async dài | Phân rã queue, lock, CPU, I/O |
| 22 | Room mapping dài trên Main | Kiểm CPU running và số rows |
| 23 | Worker chạy trùng tap | Không mặc định causal |
| 24 | Worker lock DB trong tap | Kiểm transaction/lock wait evidence |
| 25 | Mất mạng nhưng UI đọc Room | Không quy độ trễ cho HTTP không gọi |
| 26 | Room response nhanh, UI frame chậm | Kiểm recomposition/layout/rendering |
| 27 | UI không jank nhưng content tới muộn | Đo content latency riêng |
| 28 | Main frame mượt nhưng input delay cao | Kiểm input dispatch/scheduler |
| 29 | SQL thiếu index | Trace + EXPLAIN QUERY PLAN/dataset |
| 30 | N+1 query qua các note | Trace số query và test data |
| 31 | Mapping chạy Default thay Main | Kiểm tổng latency và dispatch overhead |
| 32 | IO work bị dồn hàng đợi | Kiểm executor scheduling, không chỉ CPU |
| 33 | CPU frequency thấp | Ghi nhiệt độ/thermal và workload |
| 34 | Build debuggable đo rất chậm | So với release-like/profileable |
| 35 | Emulator khác thiết bị thật | Giới hạn kết luận |
| 36 | Cold cache vs warm cache | Phân nhóm không trộn |
| 37 | Screen refresh rate thay | Không so frame budget như nhau |
| 38 | Vừa sạc vừa đo | Ghi điều kiện pin/nhiệt |
| 39 | Traces từ hai app commits khác | Lưu build SHA/variant |
| 40 | UI dữ liệu 20 vs 20.000 rows | Fixture phải đồng nhất |
| 41 | User gesture không giống nhau | Dùng script/benchmark có điều kiện |
| 42 | Overlap slices trên threads | Không SUM durations thành latency |
| 43 | Nested slices | Không double count parent+child |
| 44 | Async section nằm trên track khác | SQL thread_track join có thể bỏ sót |
| 45 | Name LIKE trong SQL trả nhiều lần tap | Lọc đúng window/correlation |
| 46 | Trace Processor ts/dur | Chia nanosecond đúng đơn vị |
| 47 | Trace timestamp khác log wall clock | Không ghép sai domain clock |
| 48 | Frame actual > deadline | Xem đúng frame và timing semantics |
| 49 | Frame jank ngoài hành trình | Không quy cho tap N42 |
| 50 | A/B thay nhiều biến cùng lúc | Không kết luận nguyên nhân riêng |
| 51 | Benchmark chỉ 5 lần | Không công bố p95/p99 mạnh |
| 52 | A/B chạy theo thứ tự nóng/lạnh | Xen kẽ/counterbalance |
| 53 | Một outlier rất chậm | Báo tail/điều kiện thay vì xóa tùy tiện |
| 54 | Tối ưu main CPU nhưng latency tăng | Đo lại critical path/dispatch |
| 55 | Frame metrics giảm nhưng tap-to-content tăng | Cân bằng UX, không chỉ jank |
| 56 | Tối ưu Room nhưng account isolation sai | Regression tests dữ liệu |
| 57 | Worker được tạm tắt trong benchmark | Đừng dùng đó làm thay đổi production không có policy |
| 58 | App marker instrumentation gây overhead | So baseline marker granularity |
| 59 | Trace chứa note body | Redaction/privacy |
| 60 | Đưa trace lên issue tracker công khai | Kiểm access/công bố dữ liệu |
| 61 | Frame trace không có GPU source | Không kết luận chắc GPU busy |
| 62 | Readiness event không liên kết Frame Timeline | Ghi end metric dạng proxy |
| 63 | Một async marker không phân biệt request thứ 2 | Cookie/request ID riêng |
| 64 | Mở A/N42 rồi B/N42 ngay | Guard và correlation, không trộn phiên |
| 65 | App bị background khi đang đo | Loại/ghi run khác điều kiện |
| 66 | Android thermal throttles giữa run | Ghi/nhóm lại kết quả |
| 67 | Trace chỉ có Main không có scheduling | Không suy CPU wait chính xác |
| 68 | Room DAO suspend lại bọc withContext(IO) | Kiểm overhead thực trước khi sửa |
| 69 | Macrobenchmark kết thúc trước UI visible | End marker chưa hợp đồng |
| 70 | Median cải thiện, jank tail tệ hơn | Báo cả hai, kiểm regression |
| 71 | Trace SQL SUM slice durations | Không coi SUM là tap latency |
| 72 | Không có input trace | Dùng app tap marker + nêu giới hạn |
| 73 | Trace có nhiều process cùng tên thread | Join process/PID đúng |
| 74 | GC heap tăng sau tối ưu caching | Kiểm memory/GC/retention |
| 75 | Performance fix làm mất draft offline | Kiểm Room/outbox correctness riêng |
| 76 | Frame overrun từ một animation | Không quy cho note loading |
| 77 | Async span kết thúc ở Ready | Không gọi tap-to-photon |
| 78 | UI content có skeleton trước note | Tách first frame/meaningful content |
| 79 | Query cache ấm nhanh khác cold | Báo hai kịch bản |
| 80 | Báo “giảm 27,5%” từ dữ liệu minh họa | Không coi số học ví dụ là benchmark thật |

### 32.1. Chọn vài ca trọng yếu mỗi lần đo

Một run mở ghi chú thường cần ca 1, 2, 3, 4, 15–22, 42–49, 62 và 78. Một run cuộn danh sách cần ca 14, 15–18, 48–49, 61, 70, 76. Một run về Worker sync cần ca 23–26, 56–57. Không bật mọi nguồn trace không cần thiết chỉ để “bao phủ 80 dòng”.

### 32.2. Các tầng đo bổ sung lẫn nhau

- **System Trace**: xác định những mốc, chờ, scheduling và frame evidence.
- **Macrobenchmark**: lặp lại kịch bản, đo phân phối latency/frame.
- **Room/HTTP integration tests**: xác minh SQL/query/transaction/API correctness.
- **Compose UI tests**: xác minh nội dung cần hiển thị và tương tác.
- **Power measurements**: nếu mục tiêu có liên quan pin/nhiệt.

Một nguồn đo không thay thế hoàn toàn nguồn khác.

## 33. Checklist hoàn thành một buổi phân tích trace

- [ ] Có câu hỏi UX rõ, ví dụ “tap N42 đến nội dung xuất hiện”.
- [ ] Định nghĩa cụ thể điểm start và end; phân biệt Ready với displayed.
- [ ] Thiết bị, Android/API, build SHA, refresh rate và data fixture được ghi.
- [ ] Phân biệt cold/warm app và cold/warm data cache.
- [ ] Trace có đúng process/PID/thread của app.
- [ ] App markers đủ để tìm một lần tương tác cụ thể.
- [ ] Marker sync begin/end cân bằng bằng finally và không vượt suspension.
- [ ] Async marker có cookie và nhánh cancel/error cleanup.
- [ ] Không đưa dữ liệu người dùng vào marker hoặc trace report.
- [ ] Trace đủ dữ liệu scheduler/frame cần thiết, không có warning event loss nghiêm trọng.
- [ ] Khi nguồn thiếu, nói rõ **không đủ bằng chứng**.
- [ ] Đọc Main/RenderThread/worker và trạng thái Running/Runnable/Sleeping.
- [ ] Không gọi slice duration là CPU duration nếu chưa kiểm CPU states.
- [ ] Không cộng các slices nested/parallel để tính tap latency.
- [ ] Xác định critical path trước khi gợi ý tối ưu.
- [ ] Kiểm frame deadline phù hợp refresh rate và frame liên quan.
- [ ] Không dùng Ready timestamp để hứa tap-to-photon.
- [ ] Kiểm Room queue/query/mapping, index nếu trace gợi ý.
- [ ] Kiểm Worker/GC/Binder/I/O bằng correlation chứ không suy gần nhau là causal.
- [ ] Có giả thuyết có thể kiểm chứng và một thay đổi cụ thể.
- [ ] Giữ dataset/build/device/protocol nhất quán trước–sau.
- [ ] Thực hiện nhiều run, counterbalance thứ tự A/B nếu cần.
- [ ] Báo median/tail/frame metrics với số mẫu và giới hạn rõ.
- [ ] Không lấy số minh họa của bài làm benchmark thật.
- [ ] Tối ưu không làm mất dữ liệu Room hoặc rò account A/B.
- [ ] Có regression checks cho Compose/Room/WorkManager.
- [ ] Lưu artifact và metadata theo chính sách privacy/access control.
- [ ] Kết luận trình bày **quan sát → giả thuyết → thử nghiệm → kết quả → giới hạn**.

## 34. Tài liệu tham khảo

- [Android Developers — System tracing and performance](https://developer.android.com/topic/performance/tracing): nền tảng sử dụng system traces.
- [Android Developers — Android Studio CPU Profiler](https://developer.android.com/studio/profile/cpu-profiler): CPU profiler và các cách thu dữ liệu.
- [Android Developers — Inspect traces](https://developer.android.com/studio/profile/inspect-traces): đọc và phân tích traces trong công cụ Studio.
- [Perfetto documentation](https://perfetto.dev/docs/): kiến trúc tracing, data sources, analysis và visualization.
- [Perfetto UI](https://ui.perfetto.dev/): mở và quan sát một trace.
- [Perfetto — Trace Processor](https://perfetto.dev/docs/analysis/trace-processor): SQL trên trace.
- [Perfetto — Trace Processor SQL](https://perfetto.dev/docs/analysis/trace-processor#sql): schema/truy vấn và hướng dẫn liên quan.
- [Android Framework — Trace](https://developer.android.com/reference/android/os/Trace): `beginSection/endSection`, async trace sections và yêu cầu API.
- [AndroidX Tracing](https://developer.android.com/jetpack/androidx/releases/tracing): thư viện tracing tương thích.
- [Android Developers — Slow rendering and frozen frames](https://developer.android.com/topic/performance/vitals/render): khung hình, jank và công cụ đo.
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats): theo dõi janky frames theo state.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): đo hiệu năng hành trình trên thiết bị.
- [Android Developers — Benchmarking your app](https://developer.android.com/topic/performance/benchmarking): phương pháp và công cụ benchmark.
- [Android Developers — Compose performance](https://developer.android.com/develop/ui/compose/performance): tối ưu Compose, layout và state.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO/Flow/queries/transactions.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room source of truth và dữ liệu ngoại tuyến.
- [Android Developers — UI state production](https://developer.android.com/topic/architecture/ui-layer/state-production): ViewModel và StateFlow.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background scheduling/constraints và giới hạn.
- [Android Developers — Power and performance](https://developer.android.com/topic/performance/power): quan hệ hiệu năng và năng lượng.

**Ghi nhớ:** đọc system trace không phải tìm slice dài nhất rồi gọi nó là lỗi. Hãy xác định **một hành động người dùng cụ thể**, gắn mốc ở app, lần theo thread states và các giai đoạn từ **onClick → ViewModel/Room → Compose → frame**, nhận diện công việc song song và **critical path**. Phân biệt CPU Running, wall duration, Runnable wait và thời gian frame; không biến `UiState.Ready` thành bằng chứng hình ảnh đã hiển thị, cũng không kết luận Worker là nguyên nhân chỉ vì chạy gần thời điểm jank. Một cải tiến hiệu năng đáng tin phải được kiểm bằng **trace có đủ nguồn, benchmark lặp, dữ liệu đối chứng** và regression tests giữ đúng nội dung/phiên tài khoản của ứng dụng.



