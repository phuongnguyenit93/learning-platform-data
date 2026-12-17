# Phân tích ANR qua trạng thái luồng và khóa đang chờ

Một ứng dụng sổ tay Android viết bằng **Kotlin và Jetpack Compose** có nút **Lưu ghi chú**. Người dùng chạm nút, màn hình ngừng phản hồi và hệ thống có thể hiện hộp thoại **“Ứng dụng không phản hồi” (Application Not Responding – ANR)**. Đội phát triển tìm thấy hai luồng trong dấu vết: luồng chính đang **BLOCKED** ở một `synchronized`, còn luồng nền giữ khóa ấy trong lúc đợi một công việc trên main thread. Nếu chỉ nhìn dòng `main` rồi kết luận “Compose bị chậm”, sửa sai vị trí sẽ không hết ANR.

Bài thuộc chương **Chẩn đoán lỗi** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Nó kết nối **UI thread/Looper**, **Jetpack Compose**, **ViewModel/StateFlow**, **Room**, **WorkManager**, **Kotlin coroutines**, đồng bộ offline-first và thực hành đo hiệu năng trên thiết bị. Trọng tâm duy nhất là **đọc trạng thái luồng, xác định luồng nào chờ tài nguyên gì, ai đang giữ tài nguyên, và dựng đường nhân quả dẫn tới ANR**.

**Nguyên tắc cốt lõi:** một ảnh chụp stack của `main` thường chỉ cho thấy **nơi đang mắc kẹt**, chưa chắc là **nơi gây lỗi**. Cần tìm **chủ sở hữu monitor/lock**, các luồng phụ thuộc, tác vụ Binder/DB/I/O và thời điểm ANR xảy ra; sau đó xác minh bằng nhiều nguồn trước khi thay đổi kiến trúc.

> **Giới hạn quan sát:** Trạng thái thread, thông báo `waiting to lock`/`held by thread` và format trace khác nhau theo phiên Android Runtime, thiết bị và công cụ thu thập. Stack traces, log và thời gian trong bài là **ví dụ giả định được tạo cho mục đích học tập**, không phải kết quả đo một thiết bị thật. Ngưỡng ANR cụ thể còn tùy loại component, Android version và điều kiện foreground/background; không xem một con số cố định như hợp đồng cho mọi trường hợp.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **ANR là gì** và phân biệt ANR với crash, jank, cold start chậm hay deadlock chưa gây ANR.
2. Nhận biết các tình huống **input-dispatching ANR**, broadcast receiver, service, content provider và các điểm nghẽn liên quan.
3. Đọc stack của `"main"`, thread `"DefaultDispatcher-worker-..."`, `"Binder:..."` và luồng ứng dụng khác.
4. Hiểu sự khác nhau giữa `RUNNABLE`, `BLOCKED`, `WAITING`, `TIMED_WAITING` theo `java.lang.Thread.State`.
5. Phân biệt **Java monitor** của `synchronized` với `ReentrantLock`, `Mutex`, `CountDownLatch`, `Future.get()` và Binder waits.
6. Dùng dấu vết `- waiting to lock`/`- locked` và thread ID để tìm **lock owner**.
7. Vẽ **wait-for graph** (đồ thị luồng chờ tài nguyên), nhận diện khóa bị giữ quá lâu và **deadlock vòng**.
8. Không nhầm `main WAITING` vì Looper đang rảnh với ANR do main bị khóa.
9. Xác minh quan hệ giữa main thread, worker đang giữ khóa, Room transaction và callback cần chạy trên main.
10. Điều tra các lỗi Kotlin coroutine như `runBlocking` trên main, `Thread.sleep` trong coroutine và gọi blocking I/O trên main.
11. Nhận ra `Dispatchers.IO` chỉ đổi nơi thực thi công việc, không tự loại bỏ **deadlock/lock contention**.
12. Thu thập ANR traces bằng Android Studio, **ADB bugreport**, Logcat, **ApplicationExitInfo**, Play Console/vitals và Perfetto khi phù hợp.
13. Phân biệt thông tin có thể lấy trên **debuggable app/device test** và giới hạn quyền trên production/non-root devices.
14. Tạo timeline từ thao tác người dùng tới timeout mà không kết luận từ một stack snapshot duy nhất.
15. Xác định các phương án sửa: không giữ khóa khi chờ callback/I/O, khóa theo thứ tự nhất quán, dùng Room transactions và state bất biến.
16. Kiểm tra không phát sinh dữ liệu trùng, mất ghi chú hoặc gửi outbox sai tài khoản sau khi giảm khóa.
17. Thiết kế kiểm thử hồi quy về deadlock/ANR với **timeout và đồng bộ deterministic**.
18. Đo sự cải thiện bằng traces, main-thread responsiveness, jank và Android vitals sau sửa lỗi.

## 2. Bài toán xuyên suốt: lưu ghi chú khi mạng chập chờn

Bối cảnh ứng dụng giả định:

- `NotesScreen` được viết bằng Compose, người dùng đang sửa ghi chú `A/n-42`.
- ViewModel nhận thao tác `save()`, repository ghi Room và tạo outbox command.
- Một `SyncWorker` đang gửi các ghi chú cũ lên server.
- Repository có một khóa `notesLock` dùng chung cho cache/đồng bộ.
- Trong một nhánh legacy, worker giữ khóa rồi đợi main thread chạy một callback cập nhật state.
- Khi người dùng Save, main thread cố lấy cùng khóa.

Dòng thời gian:

```text
12:00:00.000  SyncWorker lấy notesLock.
12:00:00.010  SyncWorker yêu cầu main cập nhật UI và chờ hoàn tất.
12:00:00.020  User chạm Save → main cố lấy notesLock.
12:00:00.021  main bị BLOCKED, chưa xử lý sự kiện kế tiếp.
12:00:05.xxx  Hệ thống ghi nhận input ANR theo điều kiện tương ứng.
```

Vòng chờ:

```text
main ── cần notesLock ──► SyncWorker đang giữ notesLock
SyncWorker ── cần main chạy callback ──► main đang blocked
```

**Đây là deadlock**, không phải đơn thuần một query Room chậm. Giải pháp đúng là cắt vòng phụ thuộc và giữ vùng khóa cực ngắn — không tăng timeout hoặc thêm coroutine một cách ngẫu nhiên.

## 3. ANR khác crash, jank và UI đang tải

| Hiện tượng | Dấu hiệu | Cách điều tra chính |
| --- | --- | --- |
| **Crash** | Process ném exception không xử lý hoặc kết thúc bất thường | Exception stack/crash report |
| **ANR** | App/component không phản hồi trong thời hạn giám sát của Android | ANR reason + thread traces + timeline |
| **Jank** | Một số frame vượt budget nhưng app vẫn nhận input | Frame timeline/Perfetto/Macrobenchmark |
| **Slow operation** | UI có loading lâu nhưng vẫn tương tác được | Latency trace, network/db metrics |
| **Deadlock** | Hai hay nhiều luồng/tài nguyên chờ nhau thành vòng | Wait-for graph và stack nhiều thread |
| **Starvation** | Công việc cần chạy nhưng scheduler/queue liên tục không cho cơ hội | Executor/coroutine dispatch/priority timeline |
| **Livelock** | Luồng vẫn chạy nhưng không tạo tiến triển | CPU sampling và state transitions |

Deadlock có thể gây ANR nếu khóa chặn một đường nhạy thời hạn của hệ thống, nhưng **không phải mọi deadlock đều tạo một dialog ANR ngay**. Ngược lại, ANR có thể xuất hiện khi main đang **RUNNABLE** vì thực hiện tính toán quá lâu hoặc bận chờ Binder/I/O, **không cần deadlock**.

### Ví dụ phân biệt

```text
ANR:
  main không dispatch input đủ lâu.

Jank:
  frame 70 ms ở màn cuộn nhưng event kế tiếp vẫn chạy.

Crash:
  java.lang.IllegalStateException trong onClick,
  process bị terminate vì exception.

Loading:
  WorkManager đợi mạng 60 giây;
  Compose vẫn render và Back vẫn dùng được.
```

Cách xử lý của bốn tình huống khác nhau. Đừng tăng `timeoutMillis` của test để “chữa” một ANR trong production.

## 4. Các loại ANR và đường gây lỗi

Android giám sát nhiều loại công việc mà ứng dụng phải phản hồi kịp thời:

| Nhóm | Tình huống điển hình | Thread/stack nên quan sát |
| --- | --- | --- |
| **Input dispatching** | Activity có focus nhưng không nhận/xử lý input kịp | `main`, render/event callback, lock owner |
| **Broadcast receiver** | `onReceive` hoặc `goAsync` không hoàn tất đúng hạn | Receiver path, pending result, background work |
| **Executing service** | Service lifecycle callback không trở về theo giới hạn | `main`, service callbacks và worker phụ thuộc |
| **Foreground service** | Khởi động/kéo dài thao tác foreground không đúng yêu cầu | Lifecycle, `startForeground` timing, FGS rules |
| **Content provider** | Provider/IPC thao tác bị treo quá lâu | Binder pool, provider locks, DB |
| **App cold startup / focus** | App không đủ nhanh để sẵn sàng nhận input | `Application.onCreate`, Activity init, provider |
| **Job/WorkManager liên quan** | Worker chặn component hoặc làm bão tài nguyên | Worker stack + main/DB/Binder wait |

Các ngưỡng thường được nhắc như **khoảng 5 giây cho input dispatching** hoặc các hạn mức receiver/service dài hơn chỉ là quy tắc định hướng; hệ thống tính khác nhau theo loại component, độ ưu tiên, phiên OS và trạng thái hệ thống.

### Phải bắt đầu bằng **ANR reason**

Khi lấy report, ghi rõ:

```text
Reason: Input dispatching timed out
Component: com.example.notebook/.MainActivity
Process: com.example.notebook
Time: ...
Device API: ...
App version/build: ...
```

Tên package/component và thời điểm ở đây là **minh họa**. Nếu reason là broadcast timeout, đừng tự động kết luận do user nhấn nút Save chỉ vì UI cũng chậm lúc đó.

## 5. Tại sao main thread đặc biệt nhạy cảm?

Trên Android, UI thread thường chạy một **Looper** và xử lý tuần tự nhiều message/callback:

- Input events, click, focus.
- Activity/Fragment lifecycle.
- Compose UI event dispatch và công việc phối hợp render.
- Một số callback của framework/SDK.
- Kết quả `Handler.post`/`runOnUiThread`.
- Đồng bộ từ các thành phần phải chuyển qua main.

Khi main bị chặn bởi một khóa hay thao tác blocking, các message mới không thể được xử lý bình thường.

```mermaid
flowchart LR
    IN["Touch / InputDispatcher"] --> Q["Main Looper message queue"]
    Q --> UI["OnClick / lifecycle / Compose UI work"]
    UI --> LOCK{"Lock available?"}
    LOCK -->|Không| WAIT["BLOCKED: không trả về Looper"]
    WAIT --> TIME["Timeout → có thể ANR"]
    LOCK -->|Có| DONE["Hoàn thành nhanh, quay lại Looper"]
```

### UI còn “đang vẽ” không đồng nghĩa còn phản hồi

Một frame cũ có thể tiếp tục hiển thị dù main đã bị chặn. Khi chẩn đoán cần xem **sự kiện mới có được xử lý** hay không, thay vì đánh giá chỉ từ screenshot.

## 6. Quy tắc đọc một ANR report

Đừng xem mỗi 10 dòng đầu. Thu thập/đọc:

1. **Reason, event time, process name, PID, device API, app build**.
2. Stack của `"main"` tại thời điểm lấy trace.
3. Trạng thái `RUNNABLE/BLOCKED/WAITING/TIMED_WAITING`.
4. Dòng `waiting to lock`, `locked`, `parking to wait for` nếu có.
5. Thread ID/monitor address dùng để đối chiếu với luồng giữ khóa.
6. Các luồng ứng dụng cùng repository/DB/cache.
7. Binder threads, main binder call, remote process nếu có evidence.
8. Các coroutine/worker đang chạy và nơi block thực tế.
9. CPU, I/O, GC/scheduler pressure quanh khoảng timeout.
10. Dấu vết thứ hai hoặc timeline event để phân biệt **nguyên nhân** với hệ quả.

### Câu hỏi chính

**Main đang chờ ai/cái gì? Ai giữ tài nguyên? Luồng giữ tài nguyên đang làm gì và cần điều gì để hoàn thành?**

Nếu trả lời được ba câu hỏi, hướng sửa thường rõ hơn nhiều so với việc nhìn tên hàm Compose.

## 7. Trạng thái Thread.State: bảng đối chiếu

| Java state | Ý nghĩa cơ bản | Ví dụ stack/mệnh lệnh | Điều không được suy ngay |
| --- | --- | --- | --- |
| `NEW` | Thread tạo nhưng chưa start | Ít gặp trong ANR trace | Không chứng minh lỗi |
| `RUNNABLE` | Thread đang chạy hoặc sẵn sàng chạy theo JVM | CPU loop, native syscall, Binder boundary | **Không** đồng nghĩa đang dùng CPU 100% |
| `BLOCKED` | Chờ vào Java monitor (`synchronized`) do thread khác giữ | `waiting to lock <0x...>` | Không tự chứng minh deadlock vòng |
| `WAITING` | Đợi vô thời hạn điều kiện/park/monitor wait/join | `Object.wait`, `LockSupport.park` | Có thể là Looper idle bình thường |
| `TIMED_WAITING` | Đợi với timeout hoặc sleep | `Thread.sleep`, timed wait/park | Không tự chứng minh app bị lỗi |
| `TERMINATED` | Thread đã kết thúc | Thường không nằm trong active dump | Không liên quan nếu không ảnh hưởng task |

### Lưu ý Android Runtime

Trên ART, dump có thể thêm native state, `schedstat`, `utm/stm`, `sysTid`, priority, tên pthread và thông tin monitor. Không cố ánh xạ tuyệt đối một native frame sang trạng thái Java đơn giản. Đặc biệt, `RUNNABLE` có thể chứa thời gian kẹt trong native/Binder/I/O; cần lấy **wait point thật và timeline**.

## 8. RUNNABLE không luôn là tính toán CPU

Hai stack đều có thể biểu diễn `RUNNABLE`:

```text
"main" RUNNABLE
  at com.example.notebook.search.HighlightEngine.findAll(...)
  at com.example.notebook.ui.NoteScreenKt...
```

Và:

```text
"main" RUNNABLE
  at android.os.BinderProxy.transactNative(Native Method)
  at android.os.BinderProxy.transact(...)
  at com.example.notebook.permissions.SomeService.call(...)
```

Trường hợp 1 gợi ý vòng lặp CPU/thuật toán. Trường hợp 2 gợi ý **chờ IPC/Binder** trong native dù Java state có thể báo RUNNABLE.

### Cách phân biệt

- CPU samples: main có tích lũy CPU cao trong 5 giây không?
- Perfetto: thread đang Running hay Sleeping/Blocked?
- Binder transaction đi tới service/process nào?
- Có remote thread bị giữ monitor/đợi DB không?
- Có contention GC hoặc I/O nền làm chậm hệ thống không?

**Không viết “main RUNNABLE → nguyên nhân chắc chắn là vòng lặp vô hạn”** nếu chỉ có một stack snapshot.

## 9. BLOCKED là dấu hiệu trực tiếp của monitor contention

Ví dụ Kotlin:

```kotlin
private val notesLock = Any()

fun readSnapshot(): List<NoteSnapshot> =
    synchronized(notesLock) {
        cache.values.toList()
    }
```

Nếu thread khác đang chạy code trong `synchronized(notesLock)`, thread đến sau phải đợi monitor.

Dạng trace minh họa:

```text
"main" prio=5 tid=1 BLOCKED
  at com.example.notebook.data.NotesRepository.readSnapshot(...)
  - waiting to lock <0x00000007abc00120>
    (a java.lang.Object)
    held by thread 24
  at com.example.notebook.ui.NoteViewModel.save(...)
```

Thông tin đáng giá:

- Thread đang chờ: `main, tid=1`.
- Monitor identity: `<0x00000007abc00120>`.
- Chủ sở hữu: `thread 24` nếu dump ghi.
- Entry point: `NotesRepository.readSnapshot`.
- Nơi phát sinh từ UI: `NoteViewModel.save`.

**Chưa đủ để nói có deadlock.** Nếu thread 24 chỉ xử lý trong 20 ms, contention có thể biến mất. Cần xem **thread 24 đang bị kẹt hay đang giữ khóa làm việc lâu**.

## 10. Tìm chủ sở hữu monitor trong cùng dump

Tìm thread có ID được ghi ở dòng `held by thread` và/hoặc dòng `- locked <...>` trùng monitor identity.

```text
"DefaultDispatcher-worker-2" prio=5 tid=24 WAITING
  at java.lang.Object.wait(Native Method)
  at java.lang.Thread.join(Thread.java:...)
  at com.example.notebook.sync.LegacySync.awaitUiConfirmation(...)
  - locked <0x00000007abc00120>
    (a java.lang.Object)
  at com.example.notebook.sync.SyncCoordinator.pushPending(...)
```

Từ đây ta thấy:

- Worker **giữ monitor** `<0x...120>`.
- Worker đang **WAITING**, có thể chờ main làm xong callback.
- Main đang cần monitor đó.
- Để chứng minh deadlock, phải xác định WAITING của worker **phụ thuộc vào main** (qua `join`/latch/Future hoặc callback/dispatch) chứ không phải một chờ điều kiện không liên quan.

### Cẩn trọng khi đối chiếu ID

Trace có thể có **Java tid**, **Linux sysTid**, **PID** và các identifier khác. `held by thread 24` trong format cụ thể thường chỉ thread theo ID được dump ghi; **không tự thay bằng `sysTid=24`** nếu không xác minh loại ID. So khớp monitor address và thread section là bằng chứng mạnh hơn chỉ đoán từ tên thread.

## 11. WAITING có thể là bình thường

Một stack như:

```text
"main" WAITING
  at android.os.MessageQueue.nativePollOnce(Native Method)
  at android.os.MessageQueue.next(...)
  at android.os.Looper.loopOnce(...)
  at android.os.Looper.loop(...)
```

có thể là **main đang chờ message mới**, trạng thái rảnh bình thường. Một số dump cũng có thể gắn native `RUNNABLE` ở entry `nativePollOnce`. Không vì thấy chữ WAITING mà kết luận “main đang deadlock”.

### Khi nào phải nghi vấn?

- ANR reason có timestamp khác xa thời điểm dump.
- Trace được lấy **sau khi app đã thoát trạng thái ANR**.
- Một process khác hoặc system_server mới là điểm nghẽn.
- Main đã quay lại Looper khi dump được thu.
- Có nhiều process cùng package, bạn đang xem nhầm PID.

**Nếu main trông rảnh trong một ANR report, không kết luận app vô tội hay trace sai ngay.** Hãy đối chiếu thời điểm, event lý do, traces khác, CPU/scheduler và system_server/remote process evidence khi có.

## 12. TIMED_WAITING: timeout không khiến việc chờ là an toàn

Ví dụ sai:

```kotlin
fun onSavePressed() {
    // Main thread, minh họa mã lỗi:
    Thread.sleep(6_000L)
    saveNote()
}
```

`TIMED_WAITING` trong 6 giây vẫn có thể chặn Looper đủ lâu dẫn tới input ANR.

Một dạng khác:

```kotlin
val ready = java.util.concurrent.CountDownLatch(1)

// Nếu chạy trên main, vẫn là blocking wait:
ready.await(10, java.util.concurrent.TimeUnit.SECONDS)
```

Ngay cả có timeout 10 giây, main không dispatch input trong thời gian chờ. Hạn thời gian của hệ thống có thể ngắn hơn khoảng chờ đó.

### Phân biệt `delay` và `sleep`

- `Thread.sleep` chặn **OS thread**.
- `kotlinx.coroutines.delay` tạm ngưng **coroutine** mà không giữ OS thread bận trong lúc delay.
- Nhưng `delay` trong **vùng khóa/transaction** vẫn có thể kéo dài thời gian tài nguyên đang bị chiếm; bản thân suspension không đồng nghĩa thiết kế không deadlock.

## 13. Thread dump không phải timeline đầy đủ

Một trace thường là **ảnh chụp tại một thời điểm**:

```text
t0: main đang chạy vòng tính toán.
t1: main bị block monitor.
t2: hệ thống quyết định có ANR.
t3: dump được lấy, main đã thoát monitor và đang idle.
```

Nếu chỉ thấy tại t3, ta không tìm được nơi chặn tại t1.

### Cần ghép chứng cứ

- Timestamp input/ANR reason.
- Log event UI/DB/worker đã redact.
- Nhiều stack snapshots nếu công cụ cung cấp.
- Perfetto/system trace để xem Running/Blocked/Binder/I/O.
- Chỉ số CPU time, GC, scheduler delays.
- Play Console ANR clusters và thiết bị/API distribution.

Sử dụng dấu vết để **hình thành giả thuyết**, sau đó chứng minh bằng tái hiện kiểm soát và đo trước/sau sửa.

## 14. Bốn cách “đợi” thường gặp trong Kotlin/Java

| Cơ chế | Tầng tài nguyên | Có thể chặn OS thread? | Dấu vết gợi ý |
| --- | --- | --- | --- |
| `synchronized(lock)` | Java object monitor | **Có** khi tranh monitor | `BLOCKED`, `waiting to lock` |
| `ReentrantLock.lock()` | AQS + parking | **Có** | `Unsafe.park`/`LockSupport.park` |
| `CountDownLatch.await()` | AQS blocking wait | **Có** | `WAITING/TIMED_WAITING` |
| `Future.get()` | Blocking thread chờ result | **Có** | `FutureTask.get`/park |
| `runBlocking { ... }` | Chặn caller thread đến khi coroutine hoàn tất | **Có** | `BlockingCoroutine.joinBlocking` |
| `Mutex.withLock { ... }` | Coroutine-friendly lock | Coroutine **suspend** khi chờ, không cần block caller OS thread | Coroutine stacks có thể tách khỏi thread dump |
| `Deferred.await()` trong `suspend` | Coroutine suspension | Không trực tiếp chặn OS thread | Không nhất thiết hiện chỗ chờ trong thread dump |
| Binder synchronous call | IPC request–reply | Thread có thể bị chặn trong native | `BinderProxy.transact` |
| Room query synchronous path | DB/SQLite + disk/locks | Có nếu gọi blocking API | SQLite frames/I/O/transaction waits |

**Không gọi `Mutex` là “không thể deadlock”.** Coroutine Mutex cũng có thể tạo vòng phụ thuộc logic nếu một coroutine giữ mutex và đợi một coroutine khác cần mutex đó để hoàn thành.

## 15. Deadlock và giữ khóa quá lâu là hai lỗi khác nhau

### Giữ khóa quá lâu (contention không vòng)

```mermaid
flowchart LR
    A["main"] --> L["waiting for notesLock"]
    W["SyncWorker"] --> H["holding notesLock"]
    H --> IO["network call 12s"]
    IO --> REL["eventually release lock"]
    REL --> L
```

Worker cuối cùng trả khóa nhưng mất 12 giây; main có thể ANR. Không có vòng chờ nhất thiết. **Root cause là công việc lâu nằm trong critical section**.

### Deadlock vòng

```mermaid
flowchart LR
    M["main"] --> L1["notesLock"]
    L1 --> W["SyncWorker (owner)"]
    W --> CALLBACK["wait for main callback"]
    CALLBACK --> M
```

Không bên nào có thể tự tiến triển. **Root cause là dependency cycle**.

### Sửa tương ứng

- Contention lâu: **đưa I/O/CPU ra ngoài khóa**, chỉ cập nhật state nhanh trong critical section.
- Deadlock vòng: **cắt một cạnh chờ**, thống nhất lock order và loại synchronous callback vào main khi đang giữ khóa.
- Cả hai: cải thiện account-scoped state, tests, instrumentation và giảm nhu cầu shared mutable state.

## 16. Phân tích theo đồ thị “thread → resource → owner”

Mỗi dấu vết cung cấp một hoặc nhiều cạnh:

```text
Thread main → waits for monitor L
Monitor L → owned by worker-2
Worker-2 → waits for latch C
Latch C → signaled only by main callback
```

Diễn tả vòng:

```text
main → L → worker-2 → C → main
```

### Checklist dựng đồ thị

1. Với từng thread bị chặn, ghi resource đang đợi.
2. Với từng monitor, tìm owner; nếu chưa rõ, đánh dấu **UNKNOWN**, không bịa.
3. Với từng `await/park/join/Future.get`, xác định điều kiện nào giải phóng.
4. Với Binder call, tìm remote service/process nếu đủ evidence.
5. Với Room/SQLite, tìm transaction owner và query đang giữ/đợi DB lock.
6. Tìm đường quay về thread đã xét → **cycle**.
7. Nếu không có cycle, tìm resource đang được giữ quá lâu và task tiến triển chậm.
8. Kiểm timestamp để tránh ghép hai stack từ những lần chạy không liên quan.

**Wait-for graph là mô hình chứng cứ**, không phải tự động suy từ tên method trong stack.

## 17. Trace giả định đầy đủ: main và worker tạo vòng chờ

```text
ANR reason: Input dispatching timed out
Process: com.example.notebook
At: 12:00:05.0xx

"main" tid=1 BLOCKED
  at com.example.notebook.data.NoteCache.snapshot(NoteCache.kt:87)
  - waiting to lock <0x71ca0010>
    (a java.lang.Object) held by thread 23
  at com.example.notebook.editor.EditorViewModel.save(EditorViewModel.kt:144)
  at com.example.notebook.ui.EditorScreenKt.SaveButton(...)

"DefaultDispatcher-worker-3" tid=23 WAITING
  at java.util.concurrent.CountDownLatch.await(...)
  at com.example.notebook.sync.LegacyNotifier.confirmOnMain(...)
  - locked <0x71ca0010> (a java.lang.Object)
  at com.example.notebook.sync.SyncCoordinator.flush(...)

"main" requested callback:
  posted Runnable to main Handler but it never executed.
```

**Mọi địa chỉ, số dòng, class và timestamps trên là minh họa.** Trace thật không nhất thiết đưa “main requested callback” thành một section; đó là chú thích được ghép từ mã nguồn/log sự kiện.

### Suy luận có căn cứ

- Main đang chờ monitor `<0x71ca0010>`.
- Worker tid=23 giữ monitor ấy.
- Worker đang chờ `CountDownLatch.await`.
- Nếu latch chỉ được `countDown` từ callback đã post tới main, main không thể chạy callback khi còn blocked.
- Tồn tại vòng chờ: **deadlock gây input ANR**.

### Điều chưa đủ căn cứ

Nếu chưa kiểm `confirmOnMain` và code `countDown`, không thể khẳng định chắc chắn latch do main mở. Có thể một thread khác sẽ countDown; khi đó lỗi có thể là giữ lock quá lâu/timeout, không phải deadlock vòng.

## 18. Mã lỗi điển hình: giữ monitor rồi đợi callback main

Đây là mã **sai có chủ đích**:

```kotlin
class BadSyncCoordinator(
    private val cacheLock: Any,
    private val mainHandler: android.os.Handler
) {
    fun flushPending() {
        synchronized(cacheLock) {
            val latch =
                java.util.concurrent.CountDownLatch(1)

            mainHandler.post {
                updateUiSummary()
                latch.countDown()
            }

            // Worker giữ cacheLock trong khi chờ main.
            latch.await()
        }
    }

    private fun updateUiSummary() {
        // UI callback có thể cần cacheLock.
    }
}
```

Nếu main đang cố `synchronized(cacheLock)` trước khi chạy `updateUiSummary`, worker sẽ chờ vô hạn. Kể cả callback không cần cùng khóa, việc bắt worker chờ main trong critical section làm ứng dụng dễ bị tắc khi main bận.

### Sai lầm quan trọng

- `Handler.post` là bất đồng bộ, không hứa callback chạy ngay.
- `CountDownLatch.await` là blocking wait.
- Không nên yêu cầu UI đồng bộ xác nhận để quyết định một DB/Sync transaction thành công.
- Không được giữ monitor trong lúc chờ callback/UI/network.
- `try/finally` chỉ giúp mở khóa khi code thoát; **không phá vòng chờ** nếu không ai tiến triển được.

## 19. Mã sửa: ghi dữ liệu trước, phát state bất đồng bộ

Hướng hợp lý:

1. Hoàn thành phần transaction/command nghiệp vụ mà không phụ thuộc callback main.
2. Cập nhật cache trong critical section **ngắn, không I/O**.
3. Thả khóa.
4. Phát `StateFlow`/event ra UI, để Compose render theo lifecycle.
5. Không chờ UI “đã vẽ” như điều kiện để worker commit.

```kotlin
class BetterSyncCoordinator(
    private val cacheLock: Any,
    private val state: kotlinx.coroutines.flow.MutableStateFlow<
        SyncSummary
    >
) {
    fun publishResult(result: SyncResult) {
        val newSummary = synchronized(cacheLock) {
            // Chỉ tạo snapshot rất nhanh ở đây.
            updateCacheAndBuildSummary(result)
        }

        // Đã thoát critical section.
        state.value = newSummary
    }
}
```

`SyncSummary`, `SyncResult` và `updateCacheAndBuildSummary` là **model/logic giả định của app**. Tầng repository thật cần đảm bảo state nhất quán với Room commit và không phát “đã sync” trước server ACK.

### Cần nhớ về StateFlow

Gán `state.value` thread-safe theo contract của StateFlow, nhưng không biến nhiều cập nhật DB/cache độc lập thành một transaction nguyên tử. Với nghiệp vụ ghi chú, **Room mới là nguồn dữ liệu bền vững**; nếu đã có `Flow` từ Room, có thể bỏ cache mutable/monitor hoàn toàn.

## 20. `runBlocking` trên main thread

Một lỗi Kotlin điển hình là gọi API suspend từ callback UI bằng `runBlocking`:

```kotlin
// SAI: runBlocking chặn thread gọi nó.
fun onSavePressed() {
    kotlinx.coroutines.runBlocking {
        repository.saveNote("Cà phê sáng")
    }
}
```

`runBlocking` là cầu nối giữa mã blocking và coroutine cho một số entry point/test nhất định; **không dùng làm adapter mặc định trong callback main**.

Trace gợi ý:

```text
"main" WAITING
  at java.util.concurrent.locks.LockSupport.park(...)
  at kotlinx.coroutines.BlockingCoroutine.joinBlocking(...)
  at kotlinx.coroutines.BuildersKt.runBlocking(...)
  at com.example.notebook.ui.EditorClickHandler.onSave(...)
```

Nếu coroutine bên trong phải quay về `Dispatchers.Main` để hoàn tất, có thể xảy ra vòng chờ:

```text
main blocked trong runBlocking
  → coroutine đợi resume trên main
  → main không thể dispatch resume
```

Không phải mọi `runBlocking` đều deadlock, nhưng nó chặn thread và tăng nguy cơ ANR.

## 21. Mẫu ViewModel không chặn UI

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.launch

sealed interface SaveState {
    data object Idle : SaveState
    data object Saving : SaveState
    data object SavedLocally : SaveState
    data class Failed(val message: String) : SaveState
}

interface NoteWriter {
    suspend fun save(
        accountId: String,
        noteId: String,
        title: String
    )
}

class EditorViewModel(
    private val writer: NoteWriter,
    private val accountId: String,
    private val noteId: String
) : ViewModel() {
    private val _saveState =
        MutableStateFlow<SaveState>(SaveState.Idle)
    val saveState: StateFlow<SaveState> = _saveState

    fun onSave(title: String) {
        viewModelScope.launch {
            _saveState.value = SaveState.Saving
            try {
                writer.save(accountId, noteId, title)
                _saveState.value = SaveState.SavedLocally
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                _saveState.value = SaveState.Failed(
                    "Không lưu được ghi chú trên thiết bị"
                )
            }
        }
    }
}
```

### Phân biệt SavedLocally và Synced

- `SavedLocally` chỉ khi Room transaction ghi **note + outbox** thành công.
- `Synced` chỉ khi server ACK đúng account/note/revision.
- `CancellationException` phải được truyền tiếp; không coi coroutine bị hủy là lỗi I/O chung.
- Không log nguyên title/body nhạy cảm.
- Việc cần sống qua process death phải có Room/outbox hoặc WorkManager/reconciliation thay vì chỉ giữ coroutine ở ViewModel.

**Quan trọng:** một `suspend fun` vẫn có thể chặn main nếu implementation tự chạy `Thread.sleep`, `Future.get` hay blocking file/network trong main context. `viewModelScope.launch` không phải bảo đảm không bao giờ ANR.

## 22. `Dispatchers.IO` không tự sửa tranh khóa

```kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

interface LegacyFileStore {
    fun writeBlocking(bytes: ByteArray)
}

suspend fun persistAttachment(
    store: LegacyFileStore,
    payload: ByteArray
) = withContext(Dispatchers.IO) {
    store.writeBlocking(payload)
}
```

Đưa blocking I/O khỏi main là cần thiết trong các tình huống thích hợp. Nhưng nếu worker giữ `notesLock` trong lúc ghi file hoặc gọi network, main có thể tiếp tục bị `BLOCKED`:

```text
SyncWorker:
  lock(notesLock)
  write file / await HTTP (12 giây)
  unlock(notesLock)

main:
  lock(notesLock) → bị chặn 12 giây
```

Cách sửa: **đưa I/O/CPU ra ngoài critical section**, giảm shared state và kiểm atomicity bằng Room transaction; không chỉ chuyển nguyên khối `synchronized` sang `Dispatchers.IO`.

## 23. ReentrantLock: WAITING cũng có thể là đợi khóa

`ReentrantLock` dùng cơ chế `AbstractQueuedSynchronizer`. Khi contention, trace có thể hiện `LockSupport.park` và Java thread `WAITING/TIMED_WAITING`, **không bắt buộc là `BLOCKED` như `synchronized`**.

```kotlin
import java.util.concurrent.locks.ReentrantLock
import kotlin.concurrent.withLock

class NoteCache {
    private val lock = ReentrantLock()
    private val titles = mutableMapOf<String, String>()

    fun title(noteId: String): String? =
        lock.withLock { titles[noteId] }
}
```

Các câu hỏi cần hỏi:

- Thread nào hiện `ReentrantLock.lock`/`LockSupport.park`?
- Ai sở hữu `lock`? Có thể dùng debugger/trace instrumentation hoặc phân tích code và các snapshot khác.
- Owner đang làm gì: CPU, network, DB hay chờ main?
- Có `tryLock`/timeout không? Timeout tránh chờ mãi nhưng không sửa chỗ giữ lock lâu.

Đổi `synchronized` thành `ReentrantLock` chỉ để mất chữ `BLOCKED` trong report **không giải quyết root cause**.

## 24. Lock inversion: thứ tự hai khóa bị đảo

```kotlin
private val noteLock = Any()
private val outboxLock = Any()

fun updateNoteThenOutbox() {
    synchronized(noteLock) {
        synchronized(outboxLock) {
            // Cập nhật snapshot trong RAM.
        }
    }
}

fun recoverOutboxThenNote() {
    synchronized(outboxLock) {
        synchronized(noteLock) {
            // Đường khác lấy theo thứ tự ngược.
        }
    }
}
```

Nếu Thread A giữ `noteLock` và đợi `outboxLock`, Thread B giữ `outboxLock` và đợi `noteLock`:

```mermaid
flowchart LR
    TA["Thread A"] --> OL["outboxLock"]
    OL --> TB["Thread B"]
    TB --> NL["noteLock"]
    NL --> TA
```

### Phòng ngừa

- Áp **thứ tự lấy khóa duy nhất** trên mọi code path; nếu cần nhiều khóa theo noteId thì sắp thứ tự ID.
- Tránh gọi callback sang module khác khi đang giữ khóa.
- Không lồng khóa để thực hiện network/DB dài.
- Nếu dữ liệu bền ở Room, cân nhắc bỏ cache-lock đôi và dùng transaction.
- Audit tất cả đường: UI Save, sync, logout, recovery, notification/deep link, không chỉ sửa một hàm.

## 25. Mutex thân thiện coroutine vẫn có deadlock logic

`kotlinx.coroutines.sync.Mutex` cho coroutine **suspend** khi chờ khóa, thay vì block OS thread như monitor. Nhưng dependency cycle vẫn có thể tồn tại:

```text
Coroutine A giữ mutex M.
A đợi Deferred hoàn thành bởi B.
B cần lấy M để hoàn thành Deferred.
A đợi B; B đợi M.
```

Mã **anti-pattern** để hình dung:

```kotlin
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.sync.Mutex

suspend fun badMutexCycle(
    mutex: Mutex,
    resultCompletedByB: CompletableDeferred<Unit>
) {
    mutex.lock()
    try {
        resultCompletedByB.await()
    } finally {
        mutex.unlock()
    }
}
```

Nếu B thực sự cần mutex này để `complete`, vòng chờ không thể tự giải quyết. Một thread dump có thể chỉ thấy dispatcher workers đang rảnh, vì coroutine bị suspend. Cần đọc coroutine dumps/debugger, topology dependencies và mã nguồn, không chỉ Java `Thread.State`.

## 26. Binder IPC: main có thể chờ không có monitor Java

Một lời gọi từ UI có thể đi qua `BinderProxy.transact`:

```text
main → Binder transact đồng bộ
     → remote process/service
     → remote worker chờ DB lock
     → reply chưa có
     → main không xử lý input
```

Stack:

```text
"main" RUNNABLE
  at android.os.BinderProxy.transactNative(Native Method)
  at android.os.BinderProxy.transact(...)
  at android.os.SomeManager.someOperation(...)
```

`RUNNABLE` ở đây không chứng minh main đang tính CPU. Cần:

1. Xác định API và transaction từ main.
2. Xem trace/scheduling/Binder track để đánh giá thời gian chờ.
3. Xem remote process/service thread khi có evidence và quyền phù hợp.
4. Kiểm re-entrant IPC callback làm vòng phụ thuộc không.
5. Tái hiện theo API/OEM; đừng quy lỗi cho remote service chỉ từ một native frame.

## 27. Binder thread pool starvation

Nếu nhiều Binder threads bị chặn bởi cùng DB transaction hoặc monitor:

```text
Binder:123_1 → waiting DB transaction
Binder:123_2 → waiting DB transaction
Binder:123_3 → waiting notesLock
Remote request → không có Binder thread phản hồi
```

Hướng xử lý:

- Không làm công việc dài trong Binder callback.
- Không giữ DB transaction khi network call.
- Chuyển phần có thể trì hoãn sang executor/WorkManager phù hợp.
- Tránh khóa toàn app nếu các account/note có thể xử lý độc lập.
- Kiểm queue saturation/scheduler với trace; không giả định tăng thread pool luôn giải quyết được.
- Việc callback chạy trên Binder thread cũng **không** cho phép cập nhật trực tiếp Android Views trái thread-affinity.

## 28. Room transaction dài gây DB contention

Một Room transaction tốt giữ tính nguyên tử cho note và outbox. Nhưng **network call không thuộc cùng DB transaction**:

```kotlin
// SAI: minh họa transaction chờ network.
suspend fun saveAndUploadBadly(
    db: NotesDatabase,
    api: NotesApi,
    note: NoteEntity
) {
    db.withTransaction {
        db.noteDao().upsert(note)
        api.upload(note) // Có thể chờ nhiều giây.
    }
}
```

`NotesDatabase`, `NotesApi`, `NoteEntity` là model app giả định. `withTransaction` có cơ chế suspend/executor của Room: **không khẳng định main bị block trực tiếp chỉ vì coroutine gọi nó**, nhưng transaction dài khiến các query/transaction khác chờ, có thể dẫn tới chuỗi contention liên quan UI.

### Thiết kế offline-first

```text
Room transaction ngắn:
  upsert note A/n-42
  insert outbox CREATE/UPDATE
  COMMIT

Worker sau commit:
  lấy pending command
  HTTP upload ngoài transaction
  nhận ACK đúng account/revision
  Room transaction ngắn đánh dấu synced
```

### Khi thấy SQLite frames trong trace

- Tìm query/transaction holder và duration.
- Đo query plan/index, disk I/O, WAL/checkpoint nếu liên quan.
- Kiểm thread khác đang giữ Java lock trong lúc chờ DB.
- Giảm độ dài transaction nhưng giữ invariant **note + outbox commit cùng nhau**.
- Test rollback, duplicate worker và version conflict sau thay đổi.

## 29. Ví dụ transaction ngắn giữ note + outbox

```kotlin
import androidx.room.withTransaction
import java.util.UUID

suspend fun saveNoteLocally(
    db: NotesDatabase,
    note: NoteEntity,
    nowMillis: Long
): String = db.withTransaction {
    db.noteDao().upsert(note)

    val commandId = UUID.randomUUID().toString()
    db.outboxDao().insert(
        OutboxCommandEntity(
            commandId = commandId,
            accountId = note.accountId,
            noteId = note.noteId,
            operation = "UPSERT",
            status = "PENDING",
            createdAtMillis = nowMillis
        )
    )

    commandId
}
```

Các class/DAO trong ví dụ là **skeleton** cần định nghĩa theo schema dự án. Không network/Handler callback trong transaction. Sau commit cần enqueue WorkManager **hoặc recovery path** nếu process chết trước enqueue. UUID mới mỗi lần save không tự chống double-tap; idempotency cần thiết kế riêng.

## 30. StateFlow/Room Flow giảm nhu cầu shared cache

Một pattern dễ ANR:

```text
Worker giữ cache monitor
  → gọi callback main và chờ
  → main đọc cache qua monitor
  → vòng chờ
```

Nếu nguồn dữ liệu ở Room, có thể dùng:

```kotlin
interface NoteReadDao {
    fun observeActive(
        accountId: String
    ): kotlinx.coroutines.flow.Flow<List<NoteEntity>>
}
```

ViewModel tạo UI state từ Flow bằng `stateIn`/`combine`, Compose thu thập qua `collectAsStateWithLifecycle`. Điều này giúp giảm cache mutable/monitor.

### Chú ý

- Flow không biến mọi transaction thành nhanh: query lớn vẫn cần tối ưu.
- StateFlow cập nhật thread-safe nhưng không thay database transaction.
- Khi A logout/B login, collector cũ phải hủy và không replay note A vào UI B.
- Đừng chạy CPU-heavy map/sort trong mỗi recomposition trên main.
- Nếu có cache, dùng snapshot bất biến, ownership rõ và không giữ lock trong I/O.

## 31. WorkManager có thể giữ khóa nhưng không nên đổ lỗi mặc định

`CoroutineWorker.doWork` chạy nền theo cơ chế WorkManager, tuy nhiên worker có thể gọi cùng repository/caches với UI.

Checklist điều tra:

- Worker ID/command ID/account nào đang chạy? (log đã redact)
- Đang đọc Room, giữ transaction, upload, xử lý ACK hay cleanup?
- Có `synchronized`/`ReentrantLock`/`Mutex` toàn app không?
- Có chờ callback hoặc coroutine quay về main không?
- Có nhiều retry/workers cùng claim command không?
- Dùng token đúng account của outbox không?
- Đang có network constraints/throttle nào?
- Room transaction có kéo dài qua HTTP call không?

### Cách sửa

- Giữ WorkManager `Data` chỉ gồm IDs nhỏ.
- Không giữ lock trong network.
- Claim command/idempotency để tránh worker song song.
- Không dùng credential B cho outbox A.
- Main UI không phải đợi WorkManager kết thúc mới cho user tương tác.
- Có reconciliation khi app restart và worker enqueue gap.

## 32. Tăng số worker có thể làm contention xấu hơn

Nếu main chờ `notesLock` mà worker giữ khóa qua HTTP request:

```text
1 Worker  → 1 operation giữ lock lâu
4 Workers → nhiều operation tranh lock/DB/network
```

Việc tăng concurrency có thể:

- Tăng thời gian chờ monitor và DB.
- Tăng CPU/GC, disk IO và scheduler pressure.
- Làm race và lock inversion dễ xảy ra.
- Tăng số phiên upload đồng thời nhưng không tăng tốc đường critical.

**Ưu tiên cắt I/O ra khỏi khóa**, giảm state dùng chung và giới hạn đồng thời theo tài nguyên. Chỉ tăng pool khi trace cho thấy throughput bị thiếu worker và dependency graph không có chờ vòng.

## 33. Thread pool starvation không cần hai monitor

```text
Executor có đúng 1 thread.
Task A chạy.
A submit Task B vào chính executor đó.
A gọi Future.get() và chờ B.
B không thể chạy vì thread duy nhất đang bị A chiếm.
```

Mã **anti-pattern**:

```kotlin
val executor =
    java.util.concurrent.Executors.newSingleThreadExecutor()

val a = executor.submit<String> {
    val b = executor.submit<String> { "done" }
    b.get() // Không có thread trống để thực hiện B.
}
```

Nếu main còn chờ A qua một API blocking, đường input có thể ANR.

### Cách sửa

- Không tạo dependency cùng một single-thread executor rồi blocking wait.
- Chạy bước B trực tiếp trong task A hoặc tạo pipeline bất đồng bộ đúng cách.
- Với `CompletableFuture`/coroutines, hiểu executor/dispatcher mà continuation cần quay lại.
- Nếu phải chờ kết quả, caller UI không được block main.
- Tăng pool có thể che biểu hiện nhưng không giải quyết hợp đồng thứ tự và giới hạn tài nguyên.

## 34. Main RUNNABLE có thể là CPU loop, không phải tranh khóa

```kotlin
fun filterNotesBadly(notes: List<Note>): List<Note> {
    // SAI nếu thực thi tính toán nặng từ UI/main thread.
    return notes.map { expensiveNormalize(it) }
        .filter { matchesComplexRule(it) }
}
```

Khi dữ liệu lớn, main có thể luôn `RUNNABLE`, CPU time tăng và không dispatch input.

| Dấu hiệu | CPU loop | Lock contention |
| --- | --- | --- |
| Main stack | Hàm tính toán lặp | `monitor enter`/`LockSupport.park` |
| Main CPU time | Tăng đáng kể | Có thể thấp |
| Lock owner | Không bắt buộc có | Cần tìm nếu chờ lock |
| Perfetto | Main thường Running | Main có thể Sleeping/Blocked |
| Hướng sửa | Tối ưu thuật toán, paging, `Dispatchers.Default` | Cắt critical section, giải dependency |

Không suy “có chữ RUNNABLE thì chắc CPU 100%” — native Binder cũng có thể hiển thị RUNNABLE.

## 35. Compose: side effect/blocking code trong composition

```kotlin
@Composable
fun BadNotesScreen(repository: NotesRepo) {
    // SAI: mỗi recomposition có thể gọi blocking I/O.
    val notes = repository.loadNotesBlocking()
    NotesList(notes)
}
```

### Thiết kế tốt

- ViewModel tạo `StateFlow<NotesUiState>` từ Room `Flow`.
- Compose dùng `collectAsStateWithLifecycle`.
- UI chỉ gửi intent về ViewModel thay vì đọc Room/network blocking.
- `LaunchedEffect`/`DisposableEffect` đúng key và cleanup; không launch sync trên mọi recomposition.
- Không giữ một monitor/bitmap/file descriptor trong `remember` không có lifecycle quản lý.
- Với danh sách lớn, dùng LazyColumn/Paging và precomputed search key.

### Test hiệu năng

Tái hiện với 10.000 ghi chú, tiêu đề Unicode dài, gõ vào search và xoay màn hình. Quan sát responsiveness/main trace thay vì chỉ đo số lần recompose.

## 36. GC, I/O và scheduler stalls làm ANR phức tạp hơn

Một số nguyên nhân làm toàn app chậm mà không có monitor vòng:

- Bitmap ảnh đính kèm quá lớn làm memory pressure/GC.
- Disk gần đầy hoặc SQLite query scan nhiều row.
- Device RAM thấp phải tranh CPU/I/O với ứng dụng khác.
- Thermal throttling/power saver.
- Binder remote provider quá chậm.
- Native driver/system service bị kẹt.
- Thread priority inversion: luồng ưu tiên thấp giữ lock main cần.

### Bằng chứng cần

- Main CPU samples + schedstat/run queue của Perfetto.
- GC/memory/native allocations quanh thời điểm.
- I/O/SQLite transaction spans.
- ANR distribution theo model/API/OEM.
- So sánh máy RAM thấp và emulator.
- Nhiều trace snapshots để phân biệt ảnh chụp tạm với pattern lặp.

**Đừng quy mọi ANR cho GC chỉ vì log có dòng “GC freed…”**, hoặc kết luận thiết bị yếu là root cause trong khi code giữ monitor khi upload.

## 37. Logcat: thu đúng thời điểm và đúng process

Trên thiết bị test đã được phép:

```bash
adb devices -l
adb shell getprop ro.build.version.sdk
adb shell pidof com.example.notebook
adb logcat -v threadtime
```

Package `com.example.notebook` là **minh họa**. Khi có nhiều thiết bị, chỉ định `adb -s <device-serial>`; không chạy lệnh trên một thiết bị ngoài phạm vi thử nghiệm.

### Trình tự hợp lý

1. Ghi app build SHA/version, PID, model/API và giờ hệ thống.
2. Chuẩn bị fixture note thử nghiệm không nhạy cảm.
3. Bắt Logcat trước khi chạm Save.
4. Tái hiện, ghi khi UI ngừng nhận input.
5. Giữ log quanh thời điểm xảy ra và ANR reason.
6. Thu thêm trace/bugreport khi có.
7. Redact token, account IDs thật, body ghi chú và URI nhạy cảm.

### Logcat không luôn chứa full ANR trace

Một số stack nằm trong bugreport/historical process exit/Play vitals thay vì toàn bộ Logcat thông thường. Không lặp lại test vô tội vạ chỉ vì Logcat không in mọi luồng.

## 38. ADB bugreport để xem bối cảnh hệ thống

`adb bugreport` có thể thu log, dịch vụ hệ thống, process state và ANR traces **nếu còn khả dụng** trong dump hiện tại.

```bash
# Chỉ ví dụ trên thiết bị kiểm thử.
adb bugreport anr-notebook-debug.zip
```

### Điều cần ghi

- Chính xác build/version và API.
- Thời gian xảy ra ANR và time zone nếu cần.
- App package, PID nếu có.
- Input/broadcast/service ANR reason.
- File bugreport gắn với một lần tái hiện.
- Bảo mật tệp vì bugreport có thể chứa network/account/thiết bị metadata.

### Giới hạn quyền

Traces có thể được Android quản lý trong `/data/anr` hoặc vị trí khác tùy OS. **Thiết bị production không root thường không cho phép đọc trực tiếp**; không hứa `adb pull /data/anr` thành công. Dùng bugreport, Play Console/Android vitals, Android Studio profiler hoặc các API được hỗ trợ.

## 39. ApplicationExitInfo từ Android 11 (API 30)

`ActivityManager.getHistoricalProcessExitReasons(...)` cho phép ứng dụng đọc lịch sử kết thúc process phù hợp. Với `ApplicationExitInfo.REASON_ANR`, `getTraceInputStream()` **có thể** cung cấp ANR trace.

```kotlin
import android.app.ActivityManager
import android.app.ApplicationExitInfo
import android.content.Context
import android.os.Build

fun recentAnrExits(
    context: Context
): List<ApplicationExitInfo> {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        return emptyList()
    }

    val am = context.getSystemService(
        ActivityManager::class.java
    )

    return am.getHistoricalProcessExitReasons(
        context.packageName,
        0, // PID 0: không lọc theo PID cụ thể
        10
    ).filter {
        it.reason == ApplicationExitInfo.REASON_ANR
    }
}
```

### Đọc một snippet có giới hạn

```kotlin
import android.app.ApplicationExitInfo
import java.io.ByteArrayOutputStream

fun readTraceSnippet(
    info: ApplicationExitInfo,
    maxBytes: Int = 64 * 1024
): ByteArray? {
    require(maxBytes in 1..256 * 1024)

    val stream = info.traceInputStream ?: return null

    return stream.use { input ->
        val result = ByteArrayOutputStream()
        val buffer = ByteArray(4096)

        while (result.size() < maxBytes) {
            val remaining = maxBytes - result.size()
            val read = input.read(
                buffer,
                0,
                minOf(buffer.size, remaining)
            )
            if (read < 0) break
            if (read > 0) result.write(buffer, 0, read)
        }
        result.toByteArray()
    }
}
```

### Giới hạn

- API chỉ có từ Android 11, cần guard như trên.
- `traceInputStream` có thể `null` hoặc dữ liệu không đầy đủ.
- App có thể ANR rồi **không** kết thúc theo cách tạo historical `REASON_ANR` mong đợi.
- History là hữu hạn và có thể bị ghi đè.
- Traces chứa dữ liệu môi trường/stack, phải có consent/policy retention và **không upload thô mặc định**.
- Đừng đọc file trace lớn trên main: xử lý trên dispatcher thích hợp, có size cap và redaction.

## 40. Play Console/Android vitals với ANR production

Play Console giúp xem ANR clusters và tỷ lệ lỗi theo phiên bản app/device/API.

Cần hỏi:

- ANR reason là input, broadcast, service hay nhóm khác?
- Vừa có release/targetSdk/Compose/Room/WorkManager update không?
- Tập trung ở model/OEM/API/ABI nào?
- Main stack có lặp lại class repository/lock không?
- ANR tăng theo thời gian offline, khi sync hay lúc mở note chứa ảnh lớn?
- Có thể so sánh phân nhóm bị ảnh hưởng với rollout controls không?

### Đừng tin cluster như nguyên nhân đã chứng minh

Cluster dựa trên dấu vết có thể gộp/tách nhiều cơ chế. Dashboard có độ trễ và thiếu timeline. Cần tái hiện hoặc bổ sung Perfetto/traces để xác nhận root cause.

## 41. Perfetto/System Trace: bổ sung timeline

Một thread dump chỉ là snapshot, còn Perfetto giúp nhìn diễn biến:

```text
12:00:00.000 SyncWorker RUNNING, enters notesLock
12:00:00.010 Main RUNNING, enters Save callback
12:00:00.011 Main BLOCKED waiting notesLock
12:00:00.014 SyncWorker SLEEPING waiting main signal
12:00:05.xxx Input dispatch timeout
```

Những dòng trên là **timeline minh họa**, không phải kết quả đo thật.

### Các tracks có ích

- CPU scheduler state: Running, Runnable, Sleeping.
- Main thread, Binder threads, executor pool threads.
- Binder transactions và remote process nếu có capture.
- UI frame timeline/jank.
- GC và memory pressure khi liên quan.
- Disk/SQLite spans, app trace sections.
- WorkManager events cùng timestamps với UI Save.

### Chèn trace marker cho critical section

```kotlin
import android.os.Trace

fun updateCacheWithTrace(action: () -> Unit) {
    Trace.beginSection("note-cache-update")
    try {
        action()
    } finally {
        Trace.endSection()
    }
}
```

Không đưa note content/token/account secret vào tên trace section. `beginSection`/`endSection` phải khớp trên thread gọi nó. Marker không tự chứng minh root cause; kết hợp với scheduling và wait graph.

## 42. Timeline chứng cứ: phân biệt quan sát và suy luận

| Thời điểm | Nguồn | Quan sát | Kết luận tạm |
| --- | --- | --- | --- |
| 12:00:00.000 | Trace | Worker bắt đầu flush | Có thể dùng cache |
| 12:00:00.014 | Trace | Worker vào `notesLock` | Có critical section |
| 12:00:00.018 | Event | UI Save clicked | Main xử lý intent |
| 12:00:00.019 | Stack | main BLOCKED monitor L | Main đợi L |
| 12:00:00.019 | Stack | worker giữ L, WAITING latch | Worker chưa tiến triển |
| 12:00:00.020 | Code review | Latch cần callback main | Có khả năng deadlock vòng |
| 12:00:05.xxx | ANR | Input dispatch timeout | Hậu quả |
| Sau sửa | Perfetto | Main không còn đợi L dài | Giả thuyết được hỗ trợ |

**Dữ liệu ví dụ, không phải quan sát thực.**

Cách đánh dấu mức chắc chắn:

- **Observed:** main blocked trên L, worker giữ L.
- **Correlated:** input timeout cùng khoảng thời gian.
- **Inferred:** worker WAITING có thể do callback main.
- **Confirmed:** code/test xác minh callback main là bên duy nhất giải latch, bản sửa cắt vòng và không còn tái hiện.

Không chuyển một suy đoán thành kết luận “root cause confirmed” nếu chưa thấy cạnh phụ thuộc cuối cùng của đồ thị.

## 43. Quy trình chẩn đoán ANR tám bước

Một quy trình làm việc có thể lặp lại:

1. **Định danh sự cố:** loại ANR, app build/OS/API, thời điểm, hành động đang diễn ra.
2. **Bảo toàn bằng chứng:** report gốc, traces, logcat/bugreport, thiết bị và cấu hình.
3. **Kiểm main thread:** RUNNABLE, BLOCKED, WAITING, TIMED_WAITING; top frames và call path.
4. **Tìm cạnh chờ:** monitor owner, ReentrantLock, AQS, Future, Binder hoặc Room DB.
5. **Lần theo owner/dependency:** owner đang làm gì, chờ gì, có cần main xử lý không?
6. **Ghép timeline:** so sánh timestamp với CPU/IO/GC/worker/background activity.
7. **Sửa nguyên nhân:** cắt vòng hoặc thu hẹp critical section, giữ invariant dữ liệu.
8. **Chứng minh hồi quy:** test deterministic và test thiết bị/ANR metrics trước–sau.

### Ghi lại giả thuyết dưới dạng kiểm chứng được

Sai: “Có thể do Kotlin/Compose bị chậm”.

Tốt hơn: “Vào lúc Save, main `BLOCKED` trên monitor L; Worker tid=23 giữ L và đợi latch được giải phóng duy nhất từ main. Nếu bỏ chờ main trong critical section, test có cùng lịch xen kẽ phải hoàn tất, ANR không tái hiện và Room/outbox vẫn đúng”.

Câu thứ hai chỉ ra **bằng chứng, cạnh nguyên nhân và test có thể bác bỏ**.

## 44. Vị trí đầu stack chưa chắc là nơi giữ khóa

Một stack như:

```text
"main" BLOCKED
  at NotesRepository.listNotes(...)
  at NoteViewModel.save(...)
  at EditorScreenKt.SaveButton(...)
```

nói UI **đang đợi** ở `listNotes`. Nếu chỉ sửa giao diện Button, bỏ animation hoặc tăng timeout, có thể không giải quyết `SyncWorker` giữ khóa.

### Câu hỏi audit

- Lớp nào sở hữu object lock?
- Thread nào đã vào critical section sớm hơn?
- Owner có thể thoát khi main bị block không?
- Có network/DB/callback ở bên trong critical section không?
- Trace có cho thấy địa chỉ monitor **trùng** không?
- Nếu nhiều khóa, có vòng lấy khóa theo thứ tự ngược không?

### Không suy từ tên hàm

`NotesRepository.readSnapshot` có thể chỉ là nạn nhân của một lock global. **Root cause** nằm ở đường write/sync giữ lock, không nhất thiết ở đường read của main.

## 45. Ví dụ phân tích một trace không đủ để kết luận deadlock

Trace:

```text
"main" BLOCKED
  - waiting to lock <0x7a21> held by thread 18
  at NoteCache.snapshot(...)

"SyncWorker" tid=18 RUNNABLE
  - locked <0x7a21>
  at ImageCompressor.encodePreview(...)
```

### Có thể kết luận

- Main đợi khóa do worker giữ.
- Worker đang chạy xử lý ảnh trong critical section.
- Khóa đang bị giữ quá lâu nếu quá trình encode kéo dài.

### Không thể kết luận ngay

- Chưa có vòng chờ; worker có thể tự hoàn tất và thả khóa.
- Worker `RUNNABLE` không có nghĩa đã dùng CPU bao lâu.
- Không biết ảnh có đúng size policy hay không.
- Chưa biết đây là **snapshot đúng lúc ANR** hay sau đó.

### Bước tiếp theo

Đo encode duration, kích thước ảnh, duration giữ monitor, CPU/GC/memory và tạo test với ảnh lớn có kiểm soát. Chuyển encode ra ngoài lock; giữ lock chỉ để commit metadata/snapshot. Không giải mã ảnh gốc 108MP chỉ để làm thumbnail trong khi giữ khóa cache UI.

## 46. Owner đang chờ Binder: phải tìm chuỗi ngoài process

Ví dụ:

```text
main:
  - waiting to lock <L>, owner tid=18

worker tid=18:
  - locked <L>
  at android.os.BinderProxy.transactNative(...)
  at SomeRemoteProvider.read(...)
```

Tại đây `worker` chờ IPC remote khi còn giữ L. Có thể là:

- Provider cloud đang offline.
- Remote service bị nghẽn.
- App đang đọc một Content URI.
- System service chậm do disk/permission check.

### Sửa ranh giới

Đưa lời gọi Binder/ContentResolver ra ngoài vùng khóa L; nếu kết quả thay đổi sau đó, cập nhật state bằng transaction/compare-and-set/revision check. Nếu dữ liệu bên ngoài không còn hợp lệ, trả lỗi rõ thay vì chặn main đợi.

**Không vì remote service chậm mà được bỏ account/permission validation.** Cần chặn chính đường synchronous wait, không bỏ lớp bảo vệ dữ liệu.

## 47. Điều tra slow lock bằng timestamp instrumentation

Có thể bọc một critical section **chỉ trong debug/testing** để đo thời gian:

```kotlin
import android.os.SystemClock
import android.util.Log

inline fun <T> measureCriticalSection(
    label: String,
    action: () -> T
): T {
    val startedAt = SystemClock.elapsedRealtimeNanos()
    try {
        return action()
    } finally {
        val elapsedMs =
            (SystemClock.elapsedRealtimeNanos() -
                startedAt) / 1_000_000.0
        if (elapsedMs >= 16.0) {
            Log.w(
                "LockDebug",
                "section=$label elapsedMs=$elapsedMs"
            )
        }
    }
}
```

### Một hạn chế quan trọng

Nếu gọi `measureCriticalSection { synchronized(lock) { ... } }`, thời gian đo gồm cả **thời gian chờ lấy khóa** lẫn thời gian giữ khóa. Để phân biệt:

1. Đo từ trước khi acquire tới sau acquire: **wait duration**.
2. Đo từ acquire tới release: **hold duration**.
3. Với `synchronized`, không có hook acquire riêng tự động; đặt timestamp ở bên trong và bên ngoài `synchronized`.
4. Với `ReentrantLock`, đo quanh `lock()` và critical section riêng.
5. Chỉ log metric/label không nhạy cảm.

`16 ms` chỉ là ngưỡng log minh họa để quan sát tác động lên một frame, **không phải ngưỡng ANR**. Chọn ngưỡng theo loại công việc và đo thực.

## 48. Một ví dụ đo wait time và hold time

```kotlin
import android.os.SystemClock
import android.util.Log
import java.util.concurrent.locks.ReentrantLock

class InstrumentedCache {
    private val lock = ReentrantLock()
    private var count = 0

    fun increment() {
        val beforeLock =
            SystemClock.elapsedRealtimeNanos()

        lock.lock()
        val acquired =
            SystemClock.elapsedRealtimeNanos()

        try {
            count += 1
        } finally {
            val beforeUnlock =
                SystemClock.elapsedRealtimeNanos()
            lock.unlock()

            val waitMs =
                (acquired - beforeLock) / 1_000_000.0
            val holdMs =
                (beforeUnlock - acquired) / 1_000_000.0

            if (waitMs > 20 || holdMs > 20) {
                Log.w(
                    "LockDebug",
                    "cache waitMs=$waitMs holdMs=$holdMs"
                )
            }
        }
    }
}
```

### Cần thận trọng

- Log có thể tốn chi phí và chính nó làm tăng contention; chỉ bật có kiểm soát hoặc sampling.
- Nếu debug critical section giữ lock rất ngắn, không tự khẳng định mọi trường hợp production đều vậy.
- `elapsedRealtimeNanos` là đồng hồ đơn điệu phù hợp đo duration, không dùng `currentTimeMillis` dễ nhảy theo wall clock.
- Nếu code throw, thời gian vẫn được đo trong `finally`.
- Tránh gọi logging chậm/format phức tạp **khi còn giữ lock**; ví dụ trên đã unlock trước khi log.

## 49. StrictMode: tín hiệu hữu ích nhưng không bắt được mọi deadlock

Trong build debug/test, `StrictMode` có thể phát hiện thao tác disk/network không mong muốn trên main:

```kotlin
import android.os.StrictMode

fun configureStrictModeForDebug() {
    StrictMode.setThreadPolicy(
        StrictMode.ThreadPolicy.Builder()
            .detectAll()
            .penaltyLog()
            .build()
    )

    StrictMode.setVmPolicy(
        StrictMode.VmPolicy.Builder()
            .detectAll()
            .penaltyLog()
            .build()
    )
}
```

### Điều StrictMode giúp

- Phát hiện một số disk/network operations trên thread sai.
- Gợi ý call sites khiến UI block.
- Giúp ngăn regressions mới trước khi release.

### Điều StrictMode **không** bảo đảm

- Không chứng minh mọi ANR có nguồn gốc ở disk/network.
- Không phải công cụ tự động phát hiện mọi deadlock/mutex/monitor.
- Không thay Android vitals/Perfetto/bugreport.
- Có false positives/overhead tùy chính sách và SDK; bật theo flavor/debug phù hợp.
- Không dùng `penaltyDeath` vô tội vạ trong production.

## 50. Từ trace sang thiết kế sửa: decision table

| Dấu vết chính | Giả thuyết ưu tiên | Hướng sửa | Phải kiểm sau sửa |
| --- | --- | --- | --- |
| `main BLOCKED` monitor L | Lock contention | Tìm owner, rút ngắn critical section | Wait/hold time giảm |
| `main BLOCKED`, worker chờ callback main | Deadlock vòng | Không chờ callback khi giữ lock | No cycle + UI responsive |
| `main WAITING runBlocking` | Caller thread bị block | Dùng ViewModel coroutine/suspend | Save local vẫn commit |
| `main WAITING Future.get` | Blocking future/queue | Async chain hoặc không block main | Không starvation |
| `main RUNNABLE CPU hot loop` | Tính toán lớn | Optimize/Default/Paging | CPU/jank giảm |
| `main RUNNABLE BinderProxy` | IPC synchronous wait | Chuyển path/block boundary, kiểm remote | Remote wait timeline |
| SQLite transaction giữ lâu | DB contention | Transaction ngắn, network ngoài | Data/outbox atomic |
| Worker giữ cache lock khi upload | I/O trong monitor | I/O ngoài, immutable snapshot | Không rò/cache stale |
| Nhiều workers cùng chờ | Executor starvation/lock crowding | Bounded concurrency, ordering | No duplicate command |
| GC/memory pressure | Heap/native/graphics pressure | Bounded bitmap decode/cache | Peak footprint giảm |
| Main rảnh ở `nativePollOnce` | Snapshot không trùng thời điểm | Tìm reason/timestamp/trace khác | Reproduce với timeline |

**Không dùng bảng này như classifier tự động**: mỗi nhánh là giả thuyết, phải được xác minh trong code và traces.

## 51. Sửa deadlock không được phá tính đúng của dữ liệu offline

Một thay đổi tưởng đơn giản:

```text
Trước: lock toàn bộ save + upload.
Sau: thả lock trước upload.
```

Có thể loại ANR nhưng phát sinh:

- Hai workers cùng upload command.
- ACK phiên cũ ghi đè revision mới.
- Người dùng logout A, worker dùng token B cho outbox A.
- UI báo `Synced` khi server chưa ACK.
- Process chết giữa Room commit và enqueue, không có đường recovery.
- Archive ghi note nhưng quên outbox command.

### Bất biến sau sửa

1. `Room transaction` vẫn ghi note + outbox nguyên tử.
2. Worker claim command theo account/command ID/revision.
3. Không giữ lock qua network.
4. ACK chỉ update đúng version chưa bị thay.
5. UI chỉ báo “SavedLocally” sau local commit.
6. Retry có idempotency key; không tạo note duplicate.
7. Khi đổi account, cache/Flow và worker credentials được scope đúng.
8. Có test process death và offline→online recovery.

**Fix ANR phải là fix an toàn**, không chỉ làm biến mất một số dòng trong thread dump.

## 52. Lựa chọn đồng bộ theo tài nguyên

| Tài nguyên | Cơ chế có thể dùng | Điều cần tránh |
| --- | --- | --- |
| Room note + outbox | `withTransaction` | Network/Handler callback trong transaction |
| UI state | `StateFlow` với state bất biến | Mutex toàn app để cập nhật một label |
| In-memory cache nhỏ | `synchronized` rất ngắn hoặc snapshot atomic | I/O bên trong lock |
| Điều phối coroutine | `Mutex` khi thực sự cần mutual exclusion | Giữ mutex rồi await task cần mutex |
| Command queue | Unique keys/DB claim/idempotency | Chỉ dựa vào `synchronized` process-local |
| File write | IO dispatcher, atomic temp-file policy | Ghi 100 MB trên main |
| Upload | WorkManager/transfer API phù hợp | Chờ HTTP trong callback UI |
| Cross-process | DB/version/server contract | Java monitor không bảo vệ được process khác |

### Bản chất của `synchronized`

Một Java monitor chỉ đồng bộ **các thread cùng process dùng cùng object**. Nó không khóa transactional state trên server, không bảo vệ giữa hai thiết bị và không sống qua process death. Với offline-first, **Room DB transaction + backend idempotency** mới phù hợp cho nhiều invariant.

## 53. Kế hoạch tái hiện có kiểm soát

Tái hiện một ANR **không cần cố làm crash máy test**. Cách an toàn hơn:

1. Dùng test-only fake API và data fixture.
2. Tạo worker đang ở một điểm nhất định bằng latch/barrier.
3. Kích hoạt UI Save khi worker đã chiếm lock (trong test lab).
4. Thu một stack snapshot trước khi hệ thống ANR nếu có thể.
5. Test bản **đã sửa** với cùng lịch sự kiện.
6. Assert Save hoàn tất trong deadline test phù hợp và DB/outbox chính xác.
7. Dọn mọi latch/executor trong `finally` để test không treo runner.
8. Có test device riêng để xác minh input responsiveness/ANR thực tế.

### Tránh ngụy tạo timing

Đừng dùng `Thread.sleep(100)` rồi đoán worker đã lấy khóa. Dùng `CountDownLatch` có timeout hoặc một barrier thể hiện **worker đã vào critical section**. Timing-dependent reproduction sẽ flaky và khó xác nhận sửa lỗi.

## 54. Test unit cho deadlock logic mà không treo UI thật

Tách phần coordination khỏi Android view; ví dụ interface:

```kotlin
interface SyncCompletionNotifier {
    fun publishFinished(commandId: String)
}

interface NoteCacheUpdater {
    fun updateFromServer(commandId: String)
}
```

Một test fake notifier có thể ghi nhận thứ tự:

```text
Given updater giữ một lock bảo vệ cache trong đoạn ngắn.
When sync hoàn tất.
Then updater thả lock trước khi notifier chạy.
And notifier không cần main callback mới giải phóng updater.
```

### Đừng viết test bằng cách deadlock vô hạn trong `@Test`

Một `@Test` tạo hai threads mắc deadlock monitor thật rồi đợi vô hạn có thể làm treo cả JVM/CI. Tốt hơn:

- Đo thứ tự call/lock acquisition qua hooks/fakes.
- Dùng `Future.get(timeout)` trên test thread và hủy/cleanup có kiểm soát.
- Cẩn trọng: `cancel(true)` **không phá được mọi monitor deadlock**. Không xem cleanup bằng interrupt là bảo đảm.
- Có test integration trên process test riêng/timeout orchestration nếu cần tái hiện deadlock thật.
- Không test trên tài khoản/dữ liệu production.

## 55. Test hồi quy: concurrent Save và Sync

Dữ liệu giả định:

```text
accountId = A
noteId = n-42
initial revision = 7
UI save revision mới = 8
outbox command = update-n-42-r8
worker đang sync revision 7
server ACK revision 7 đến sau khi local r8 đã commit
```

Expected:

1. Save UI không block main chờ worker.
2. Room có note revision 8.
3. Outbox vẫn có lệnh r8 pending.
4. ACK r7 không đánh dấu r8 synced.
5. Không có duplicate command r8 khi bấm Save một lần.
6. Worker không giữ cache monitor trong HTTP wait.
7. Sau server ACK r8, UI mới chuyển synced.
8. Nếu account chuyển A→B, không dùng token B để upload r8.

### Đo responsiveness

- Capture input-to-result latency và lock wait.
- Không assert một ngưỡng cố định cho mọi emulator khi không kiểm soát tải máy.
- Với integration test deterministic, dùng fake server ACK/hold và chờ state có timeout.
- Với performance regression, đo percentile trên thiết bị/profile ổn định.

## 56. Test thao tác Back khi Save đang chờ

Giả định user bấm Save rồi bấm Back trong lúc worker sync:

- UI vẫn phải xử lý Back theo policy (cảnh báo draft hoặc trở lại list).
- Ghi chú đã commit local không bị mất.
- Network chậm không khóa Looper/main.
- Không chờ WorkManager xong mới cho navigation.
- Nếu Save còn đang thực hiện transaction, UI không được báo “Đã lưu” trước khi commit.
- Nếu Activity recreated trong lúc Save, dữ liệu bền và state được đồng bộ lại.
- Cancel UI coroutine không tự xóa outbox đã commit.

Nếu Back/gesture không phản hồi trong khi offline sync, đó là bằng chứng mạnh rằng main path còn phụ thuộc tài nguyên/tác vụ nền.

## 57. Bảng phân tích anti-pattern của coroutine và khóa

| Anti-pattern | Tại sao nguy hiểm | Thay bằng |
| --- | --- | --- |
| `runBlocking` trong `onClick` | Chặn Looper | `viewModelScope.launch` + suspend repository |
| `Thread.sleep` trong Compose callback | Chặn OS thread | State async/`delay` ở coroutine phù hợp |
| `Future.get` trên main | Đợi blocking | Suspend/async bridge |
| `synchronized` bao HTTP | Giữ monitor nhiều giây | Network ngoài critical section |
| `Mutex.lock` rồi await coroutine cần mutex | Vòng dependency logic | Thả mutex trước await |
| Đảo lock order A→B/B→A | Deadlock | Thứ tự khóa duy nhất |
| DB transaction bao network | DB lock kéo dài | Room transaction note+outbox ngắn |
| Worker chờ main xác nhận UI | Đảo phụ thuộc UI/background | StateFlow/snapshot sau commit |
| Callback UI gọi blocking legacy SDK | Input dispatch bị trì hoãn | API async/IO path |
| Nâng thread pool vô hạn | Cạnh tranh CPU/DB/memory | Bounded concurrency |
| Cache giữ monitor cho nhiều account | Contention và rò state | Account-scoped immutable data |
| Chỉ bắt `Exception` rồi retry toàn bộ | Lặp lỗi cấu trúc | Sửa root cause, phân loại retry |
| Dựa vào `java.lang.Thread.State` duy nhất | Bỏ Binder/coroutine waits | Timeline + owner graph |
| Giữ raw ANR traces trong analytics mặc định | Rò thông tin nhạy cảm | Consent/redact/retention |

## 58. Ma trận tình huống ANR trên ứng dụng ghi chú

| Kịch bản | Main/thread state nghi vấn | Luồng/tài nguyên cần theo | Test xác nhận |
| --- | --- | --- | --- |
| Save trong lúc worker upload | Main BLOCKED monitor | Worker giữ cacheLock khi HTTP | Worker hold request + Save |
| Save trong lúc Room transaction dài | Main chờ kết quả DB/worker | Transaction owner, queue | Fake slow DB/network ngoài transaction |
| Tìm 50k ghi chú trong UI | Main RUNNABLE CPU | Normalize/filter loop | Large dataset + trace |
| Bấm mở picker cloud | Main Binder wait | Remote provider, ContentResolver | Offline cloud provider + URI |
| Resize ảnh 108MP khi mở note | Main RUNNABLE hoặc GC stalls | Decoder/native/graphics memory | Bounded thumbnail test |
| Worker đợi Handler main callback | Worker WAITING latch; main BLOCKED | Monitor owner + latch signaler | Deterministic order/barrier |
| Single-thread executor lồng Future | Worker WAITING Future.get | Executor queue owner | Unit test dependency queue |
| Hai monitor lấy ngược thứ tự | Hai threads BLOCKED | Lock A/B owners | Lock order audit/test |
| Resume coroutine sau runBlocking main | Main WAITING runBlocking | Dispatcher.Main continuation | Replace async + UI responsiveness |
| Tap Back khi Room đang migrate | Main có thể chờ DB/open | Startup/migration/executor | Upgrade DB fixture + ANR trace |
| Notification click gọi DB blocking | Main BLOCKED/RUNNABLE | Receiver/Activity init, DB | Notification tap process restart |
| Cold startup tải toàn bộ notes | Main CPU/disk pressure | Application/onCreate, repository | Startup Macrobenchmark + trace |
| Logout A khi Sync A đang chạy | Locks + cross-account race | Worker credentials/account scope | A→B switch test |
| Worker retry vô hạn làm bão máy | Executor/CPU/I/O pressure | Work queue, backoff, DB | Fake 503 + worker concurrency |
| UI main idle khi dump | nativePollOnce | ANR report timing/remote process | Multi-source timeline |

### Nhắc lại

Các trạng thái trong bảng là **dấu hiệu gợi ý**, không phải kết luận. Cùng một nút Save có thể tạo nhiều nguyên nhân khác nhau trên các thiết bị/API khác nhau.

## 59. Triage khi main thread trông hoàn toàn rảnh

Một báo cáo input ANR nhưng stack main:

```text
"main" ... 
  at android.os.MessageQueue.nativePollOnce(...)
  at android.os.Looper.loop(...)
```

Điều này có thể xảy ra khi:

1. Trace lấy muộn, main đã hết block.
2. Input target/process/window state khác thời điểm snapshot.
3. Hệ thống rất bận, main chưa được schedule đúng lúc.
4. ANR liên quan component/process khác trong cùng flow.
5. Binder/remote bottleneck đã giải phóng trước dump.
6. Snapshot không thuộc đúng PID hoặc khoảng thời gian.

### Không làm

- Không xóa issue vì “main idle”.
- Không đoán ngay lỗi của Android OS.
- Không thêm `Thread.sleep` để “làm trace rõ hơn” trên máy người dùng.

### Làm

Đọc reason/timestamps, kiểm PID/app version, so CPU scheduler/Perfetto, trace khác, sự kiện lifecycle và device distribution. Nếu chưa đủ chứng cứ, đánh dấu **INCONCLUSIVE – cần tái hiện**.

## 60. Khi có nhiều ANR clusters, ưu tiên theo tác động

Một release có thể có:

```text
Cluster A: input ANR khi Save, 42% nhóm ANR.
Cluster B: broadcast timeout, 11%.
Cluster C: startup lock contention, 7%.
Cluster D: unknown stack, còn lại.
```

Đây là **số liệu minh họa**, không phải số liệu thực của ứng dụng.

### Cách ưu tiên

- Phân loại theo số user/sessions ảnh hưởng và mức độ cản trở tính năng cốt lõi.
- Ưu tiên mất dữ liệu hoặc UX bị khóa khi Save hơn jank trang phụ.
- Xem có ảnh hưởng nhiều thiết bị hay chỉ một OEM/OS.
- Kiểm regression so với build/rollout mới.
- Với cluster unknown, đầu tư thêm instrumentation để không xem “không rõ nguyên nhân” như “không có lỗi”.

### Metric sau sửa

- ANR rate theo nhóm/phiên bản.
- Main input responsiveness và frame jank.
- p95/p99 **lock wait** và **lock hold** với sampling/trace.
- Save local commit latency.
- DB transaction duration.
- Worker pending age và sync success/ACK.
- Crash/ANR trên thiết bị RAM thấp.
- Dữ liệu ghi chú/command không bị mất hoặc nhân đôi.

## 61. Quy trình phát hành bản sửa ANR

1. **Giữ nguyên reproduction test** dùng fake backend/barrier.
2. Refactor nhỏ để cắt đúng dependency/cắt critical section.
3. Chạy unit/repository/Room tests, đặc biệt note + outbox atomicity.
4. Chạy UI Save/Back khi Sync đang pending trên emulator/API đại diện.
5. Chạy test process death, đổi tài khoản A→B và đồng bộ offline→online.
6. Đo Perfetto/main-lock duration trước và sau.
7. Chạy ít nhất một thiết bị thật thuộc phân khúc ảnh hưởng.
8. Rollout có kiểm soát khi qua release gate.
9. Theo dõi Android vitals ANR clusters và secondary regressions.
10. Nếu còn lỗi, kiểm lại root cause/trace chứ không chỉ tăng retry/timeout.

### Không xem unit test đã chạy là bằng chứng đủ

Một unit test về lock order không phát hiện hết Binder/OEM/system process cases. Ngược lại, một UI test không làm người dùng thấy dialog ANR sau một lần chạy cũng chưa chứng minh không còn lock contention hiếm gặp.

## 62. Case study: xác minh sửa vòng chờ main ↔ worker

### Trước sửa

```text
Worker:
  synchronized(notesLock) {
     upload(...)
     notifyMainAndWait()
  }

Main Save:
  synchronized(notesLock) { read snapshot }
```

Tại một lịch xen kẽ xấu:

```text
Worker owns L
Worker waits main
Main waits L
→ deadlock
```

### Sau sửa

```text
Worker:
  snapshot = acquire lock very briefly
  release lock
  upload(snapshot) without lock
  persist ACK in Room transaction
  StateFlow updates UI without waiting for UI ACK

Main Save:
  Room transaction note + outbox
  update UI from Room Flow
```

### Bộ assertion

- Không còn bất kỳ đường worker cần callback main **trong khi giữ** L.
- Khi fake upload chờ, Save vẫn hoàn tất local và Back vẫn đáp ứng.
- Không có rò account A/B.
- ACK không đánh dấu revision mới trước khi server xác nhận.
- Lệnh outbox không nhân đôi do worker retry.
- Perfetto cho thấy không có main monitor wait kéo dài như trước.
- Nếu server offline, UI báo **SavedLocally/PendingSync**, không nói Synced.

### Kết luận đúng mức

Có thể nói “reproduction của cluster này không tái hiện sau fix và lock wait giảm trong môi trường đo”. Không hứa “mọi ANR trên mọi Android đã hết” nếu chưa có dữ liệu production tương ứng.

## 63. Bài thực hành: đọc traces và quyết định bước tiếp theo

Mỗi bài là **một kịch bản độc lập**, không cộng dồn thời gian hoặc số lượng note giữa các bài. Hãy ghi **Observed – Hypothesis – Evidence missing – Fix – Regression test** trước khi xem đáp án ở mục 64.

### Bài 1 — Main BLOCKED tại Save

```text
"main" tid=1 BLOCKED
  - waiting to lock <0xA1> held by thread 17
  at NoteCache.snapshot(...)

"worker" tid=17 RUNNABLE
  - locked <0xA1>
  at ImageEncoder.encode(...)
```

**Yêu cầu:** Có đủ chứng cứ về deadlock vòng không? Nên điều tra gì tiếp?

### Bài 2 — Worker chờ callback main

```text
main: BLOCKED monitor L held by worker tid=22
worker tid=22: WAITING CountDownLatch.await, locked L
Code: latch.countDown() chỉ trong Handler.post(main)
```

**Yêu cầu:** Dựng wait-for graph và đề xuất cách cắt vòng.

### Bài 3 — Main RUNNABLE ở Binder

```text
main RUNNABLE
  at BinderProxy.transactNative(...)
  at SomeProviderClient.read(...)
```

**Yêu cầu:** Tại sao không thể kết luận main đang chạy CPU loop? Cần theo dõi gì?

### Bài 4 — Main WAITING ở Looper

```text
main WAITING
  at MessageQueue.nativePollOnce(...)
  at Looper.loop(...)
```

**Yêu cầu:** Có nên kết luận main deadlock không? Nêu ít nhất ba lý do trace có thể trông rảnh trong ANR report.

### Bài 5 — ReentrantLock không hiện BLOCKED

Một thread đang `WAITING` tại `LockSupport.park`/`ReentrantLock.lock`.

**Yêu cầu:** Có thể là đang đợi gì? Vì sao chỉ lọc Java state `BLOCKED` sẽ bỏ sót?

### Bài 6 — Coroutine Mutex

Coroutine A giữ Mutex M rồi `Deferred.await()`. Coroutine B cần M để hoàn thành Deferred.

**Yêu cầu:** Có deadlock không? Thread dump có thể hiện điều gì gây hiểu nhầm?

### Bài 7 — `runBlocking` từ onClick

Mã:

```kotlin
fun onClickSave() = runBlocking {
    viewModel.persist()
}
```

**Yêu cầu:** Nếu persist chờ resume trên main, chuyện gì có thể xảy ra? Cách viết tốt hơn?

### Bài 8 — `Dispatchers.IO` nhưng vẫn ANR

Developer chuyển toàn bộ `synchronized(notesLock) { api.upload(note) }` sang `withContext(Dispatchers.IO)`. Main vẫn BLOCKED khi Save.

**Yêu cầu:** Vì sao chuyển dispatcher không đủ? Refactor thế nào?

### Bài 9 — Đảo thứ tự lấy hai khóa

A lấy `noteLock` rồi `outboxLock`. B lấy `outboxLock` rồi `noteLock`.

**Yêu cầu:** Dựng vòng chờ và quy tắc khóa để sửa.

### Bài 10 — Room transaction chứa HTTP

Room transaction upsert note, rồi gọi network 15 giây, rồi insert outbox.

**Yêu cầu:** Hệ quả đối với DB contention/atomicity là gì? Luồng đúng cho offline-first?

### Bài 11 — Future trên single-thread executor

Task A submit B vào chính single-thread executor rồi gọi `B.get()`.

**Yêu cầu:** Vì sao không thể tiến triển? Có nên chỉ tăng pool size không?

### Bài 12 — Thread.sleep trong Compose

OnClick gọi `Thread.sleep(6_000)` để “chờ đồng bộ”.

**Yêu cầu:** Đây là trạng thái thread gì; có nguy cơ input ANR không; UI/Worker nên phối hợp bằng gì?

### Bài 13 — Chỉ có một stack snapshot

ANR report chụp sau khi main đã trở về Looper. Log trước đó có Save latency 8 giây.

**Yêu cầu:** Cần bằng chứng nào để xác nhận nguyên nhân, thay vì bác bỏ report?

### Bài 14 — ApplicationExitInfo

Sản phẩm hỗ trợ API 26–36, team định dùng `getHistoricalProcessExitReasons` để lấy trace trên tất cả thiết bị.

**Yêu cầu:** Điều gì không đúng? Trace có luôn khả dụng trên API phù hợp không?

### Bài 15 — Bugreport và quyền riêng tư

Một developer yêu cầu người dùng cuối gửi nguyên `bugreport.zip` lên nhóm chat công khai.

**Yêu cầu:** Rủi ro là gì? Đường thu thập nào phù hợp hơn?

### Bài 16 — GC và ảnh 108 MP

ANR khi mở note có ảnh 108 MP. Main đôi lúc RUNNABLE, Logcat có GC entries.

**Yêu cầu:** Có thể kết luận GC là root cause không? Nên kiểm gì và thay đổi decode thế nào?

### Bài 17 — Sửa lock nhưng lệnh sync nhân đôi

Sau khi bỏ lock quanh upload, hai workers gửi cùng outbox command hai lần, server tạo hai note.

**Yêu cầu:** Vì sao đây là regression nghiêm trọng? Thiết kế claim/idempotency/ACK ra sao?

### Bài 18 — Test bị treo trên CI

Một JUnit test cố tạo deadlock thật bằng hai `synchronized` và không có timeout, khiến suite đứng vô hạn.

**Yêu cầu:** Thiết kế test an toàn hơn, có thể lặp và không làm treo runner.

### Bài 19 — Account isolation trong fix ANR

Worker A đang sync, A logout, B login. Team bỏ global lock để giảm ANR nhưng worker dùng `currentToken()` của B.

**Yêu cầu:** Lỗi bảo mật gì xảy ra? Bổ sung assertion vào test nào?

### Bài 20 — Điều tra hoàn chỉnh

Dữ liệu:

```text
Build 2.1.0-test, emulator API 33.
Input ANR lúc 12:00:05.
Main BLOCKED <L>, worker tid=24 giữ <L>.
Worker WAITING tại CountDownLatch.await().
NotesRepository uses shared cache lock.
SyncWorker has Handler.post(main) callback.
Room outbox still has A/n-42 PENDING.
```

**Yêu cầu:** Viết báo cáo ngắn gồm quan sát trực tiếp, giả thuyết cần xác minh, sửa kiến trúc, ít nhất 6 regression assertions và cách đo trước/sau. Không coi dữ liệu đề bài là sản phẩm thật.

## 64. Đáp án và cách tự đối chiếu

**Bài 1:** Main đợi monitor A1, worker giữ A1 và đang encode ảnh. Đây là **lock contention**, chưa thấy vòng chờ. Đo encode/lock hold duration, ảnh đầu vào/bitmap memory, worker CPU, thêm snapshots. Đưa encode ra ngoài critical section, test Save với ảnh lớn.

**Bài 2:** Đồ thị: main→L→worker→latch→main. Vì `countDown` chỉ chạy trên main và main đang đợi L, có deadlock. Thả L trước khi gửi/chờ notification, tốt hơn không đợi UI ACK; phát StateFlow sau Room commit.

**Bài 3:** `BinderProxy.transactNative` có thể là IPC synchronous wait dù Java state báo RUNNABLE. Kiểm Binder transaction duration, remote process/service, thread pool/monitor và Perfetto scheduling, không chỉ CPU time main.

**Bài 4:** `nativePollOnce` thường cho thấy Looper idle. Không đủ kết luận deadlock. Có thể trace lấy muộn, main đã hồi phục, đang xem nhầm PID, hệ thống bị scheduling delay hoặc ANR reason thuộc component khác. Ghép reason/time/PID/traces.

**Bài 5:** `ReentrantLock` dùng AQS/park, trạng thái có thể WAITING/TIMED_WAITING thay vì BLOCKED. Tìm lock owner qua debugger/trace/code, không chỉ lọc monitor wait.

**Bài 6:** Nếu B chỉ hoàn thành Deferred sau khi lấy M, A giữ M và await B thì deadlock logic. Threads có thể trông idle vì coroutines đang suspend; xem coroutine dependencies/dumps và flow code.

**Bài 7:** `runBlocking` chặn main; coroutine muốn resume main không thể chạy, có nguy cơ deadlock/ANR. Dùng `viewModelScope.launch`, repository suspend đúng, Room transaction ngắn; không chặn main.

**Bài 8:** `Dispatchers.IO` chỉ đổi nơi thực thi. Monitor vẫn bị giữ suốt HTTP upload, main vẫn BLOCKED. Snapshot/claim command trong critical section ngắn, thả khóa rồi upload, ACK trong Room transaction riêng.

**Bài 9:** A giữ noteLock đợi outboxLock; B giữ outboxLock đợi noteLock. Quy định một lock order bất biến, không lồng khóa khi gọi module khác; tốt hơn dùng Room transaction nếu bảo vệ dữ liệu bền.

**Bài 10:** Network trong Room transaction kéo dài DB lock/queue, có thể trì hoãn truy vấn/transaction khác. Đúng là Room transaction ghi note+outbox→commit, Worker HTTP ngoài transaction→ACK bằng transaction ngắn.

**Bài 11:** A chiếm thread duy nhất, B nằm trong queue, A block đợi B → starvation deadlock. Chạy tuần tự cùng task hoặc dùng pipeline async với dependency/scheduler phù hợp; tăng pool chỉ che triệu chứng.

**Bài 12:** `Thread.sleep` đưa main vào `TIMED_WAITING` nhưng vẫn chặn UI trong 6 giây và có thể input ANR. Dùng coroutine/StateFlow, lưu note local rồi đồng bộ bằng WorkManager, render PendingSync khi chưa ACK.

**Bài 13:** Cần ANR reason/time/PID, log app event, thread dump gần thời điểm, Perfetto CPU/locks/Binder và tái hiện fixture. Một snapshot sau hồi phục không bác bỏ timeout xảy ra trước đó.

**Bài 14:** `ApplicationExitInfo` chỉ có từ **API 30**, không dùng trực tiếp trên API 26–29; phải guard. `getTraceInputStream()` có thể null/không đầy đủ hoặc exit không được lưu như mong đợi. Dùng nguồn khác phù hợp trên các API cũ.

**Bài 15:** Bugreport có thể chứa thông tin thiết bị, account/network/log và dữ liệu nhạy cảm. Dùng kênh support bảo mật/consent, hướng dẫn redaction, test fixture nếu có thể; không đưa raw zip vào nhóm chat công khai.

**Bài 16:** GC entries chưa chứng minh root cause. Cần đo pixel count, bitmap peak/native/graphics allocations, decode thread, lock hold, CPU/GC/Perfetto. Decode bounded thumbnail trước, không full 108 MP trên main/giữ lock.

**Bài 17:** Bỏ monitor không được phá idempotency. Room/DB claim command theo account/id/revision, unique command key và backend idempotency; ACK chỉ update đúng version; test hai workers cùng claim và process death.

**Bài 18:** Test thứ tự call/lock với fake/barrier, timeout trên test thread, cleanup `finally`; không tạo deadlock không thể interrupt trong cùng test runner. Với repro thật dùng process test cô lập/harness có timeout, không vô hạn.

**Bài 19:** Worker A dùng token B là cross-account authorization/data leak. Bind credential và outbox theo A, kiểm token ở mỗi request, đợi reauth A nếu cần. Test đổi A→B khi worker pending và assert không gửi command A bằng phiên B.

**Bài 20:** Quan sát: main BLOCKED L, worker tid=24 giữ L, worker WAITING latch, outbox còn PENDING. Giả thuyết: latch chỉ được giải bởi main callback tạo vòng main→L→worker→main; cần kiểm code `countDown` và timeline. Sửa: không giữ shared cache lock khi đợi UI/network, dùng Room transaction ngắn + StateFlow; WorkManager xử lý outbox. Regression: Save không block, Back xử lý, note+outbox atomic, không duplicate command, ACK đúng revision, account scope đúng, process restart recover, offline status trung thực. Đo lock wait/hold, Perfetto main scheduling, save latency và ANR rate.

## 65. Checklist trước khi đóng một sự cố ANR

| Kiểm tra | Điều kiện hoàn tất |
| --- | --- |
| ANR reason | Xác định input/broadcast/service/provider và timestamp |
| Device/build | Ghi API, model, app version, targetSdk |
| Main stack | Biết thread state + call path |
| Monitor contention | Tìm identity của lock và owner, hoặc ghi UNKNOWN |
| AQS/Mux/Binder | Không bỏ sót wait ngoài `synchronized` |
| Wait-for graph | Có các cạnh dựa trên code/trace, không đoán |
| Root cause | Phân biệt vòng chờ, lock lâu, CPU, I/O, remote |
| Timeline | Có dữ liệu đủ gần thời điểm ANR |
| Fix | Không giữ lock trong network/main callback |
| Room | Note+outbox commit nguyên tử |
| WorkManager | Retry/idempotency đúng account/revision |
| UI | Save/Back/Compose không block main |
| Coroutine | Không `runBlocking`/`Future.get` trên main |
| Recovery | Process death và offline→online ổn |
| Security | Không rò token/note/cross-account |
| Regression tests | Có deterministic fixture + test thiết bị |
| Performance | Đo wait/hold/main responsiveness trước–sau |
| Production signal | Theo dõi vitals clusters sau rollout |
| Reports | Không đánh dấu confirmed khi bằng chứng chưa đủ |
| Privacy | Logs/ANR traces được redact và lưu đúng policy |

## 66. Tài liệu tham khảo để tiếp tục

Các nguồn chính thức sau giúp xác minh chi tiết theo phiên Android/SDK đang dùng:

1. [Android Developers — ANRs](https://developer.android.com/topic/performance/vitals/anr): loại ANR, nguyên nhân, cách giảm.
2. [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/anrs/diagnose-and-fix-anrs): phân tích thread dumps, input dispatch và phương án sửa.
3. [Android Developers — Find performance problems with system tracing](https://developer.android.com/topic/performance/tracing): Perfetto/System Trace, CPU scheduling và UI performance.
4. [Android Developers — ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo): `REASON_ANR`, historical exit traces và hạn chế.
5. [Android Developers — ActivityManager](https://developer.android.com/reference/android/app/ActivityManager): `getHistoricalProcessExitReasons`.
6. [Android Developers — StrictMode](https://developer.android.com/reference/android/os/StrictMode): phát hiện thao tác disk/network không mong muốn.
7. [Android Developers — Room transactions](https://developer.android.com/training/data-storage/room/transactions): giao dịch nguyên tử trong Room.
8. [Android Developers — Coroutines on Android](https://developer.android.com/kotlin/coroutines): structured concurrency và dispatchers.
9. [Kotlin — Shared mutable state and concurrency](https://kotlinlang.org/docs/shared-mutable-state-and-concurrency.html): mutex, atomicity và coroutine concurrency.
10. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền bền vững, constraints và retries.
11. [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): theo dõi ANR/performance production.
12. [Android Developers — App architecture](https://developer.android.com/topic/architecture): ViewModel, repository và UI state.

> **Giới hạn của bài:** Mọi thread dump, địa chỉ lock, PID, timestamp, class `NoteEntity/NotesDatabase/SyncSummary` và các ví dụ WorkManager/Room chưa có schema cụ thể là **tình huống học tập minh họa**. Không có thiết bị, bugreport hay ứng dụng production nào được truy cập trong STEP 4 này; bài học chưa chạy Gradle, profiler hoặc vòng QA chuyên môn. Khi triển khai, kiểm các APIs và cấu hình theo Android/Compose/Room/Kotlin versions thực tế.

## 67. Ghi nhớ

**ANR không được chẩn đoán bằng cách nhìn một dòng “main BLOCKED” rồi lập tức sửa Composable.** Hãy bắt đầu từ **ANR reason**, lấy stack main đúng thời điểm, phân biệt `RUNNABLE/BLOCKED/WAITING/TIMED_WAITING`, tìm lock monitor hoặc cơ chế chờ khác, xác định **owner** và đọc stack của owner. Từ đó dựng **wait-for graph** để biết đây là deadlock vòng hay một critical section giữ khóa quá lâu.

**`synchronized` chờ monitor thường hiện `BLOCKED`; `ReentrantLock`, `Future.get`, `CountDownLatch` và `runBlocking` có thể hiện `WAITING/TIMED_WAITING`; coroutine `Mutex` có thể suspend mà không để lại một Java thread đang blocked; Binder IPC có thể hiển thị `RUNNABLE` ngay cả khi đang chờ phản hồi remote.** Một `main WAITING` ở `MessageQueue.nativePollOnce` có thể là Looper đang rảnh sau khi ANR đã xảy ra. Vì vậy phải ghép stack với **thời gian, CPU/scheduler traces, Binder/DB/WorkManager và mã nguồn**, không suy từ một từ trạng thái đơn độc.

Với ứng dụng **Kotlin + Jetpack Compose + ViewModel/StateFlow + Room + WorkManager**, sửa ANR bền vững thường là: **không chặn main; không giữ khóa hoặc transaction qua network/callback; lưu note+outbox trong Room transaction ngắn; phát trạng thái UI bất đồng bộ; và dùng worker/reconciliation idempotent theo account/revision**. Không đánh đổi dữ liệu đúng hoặc bảo mật A/B chỉ để làm luồng chính “mượt” trên một emulator.

**Bất biến cuối cùng:** khi Save và Sync xảy ra đồng thời, main vẫn xử lý input/Back; không có chuỗi chờ vòng; dữ liệu ghi chú được lưu bền vững và chỉ báo synced sau ACK; WorkManager không nhân lệnh hoặc dùng sai tài khoản. Một bản sửa chỉ được xem là đáng tin khi **đồ thị chờ đã được cắt bằng chứng cứ và hồi quy được kiểm thử**, sau đó theo dõi Android vitals để xác nhận tác động trên thiết bị người dùng.
