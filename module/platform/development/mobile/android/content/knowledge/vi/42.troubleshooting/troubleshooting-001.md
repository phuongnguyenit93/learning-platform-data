# Đọc stack trace và tìm nguyên nhân gốc của crash

Một ứng dụng sổ tay Android đang chạy ổn định, nhưng người dùng chạm vào ghi chú từ thông báo thì ứng dụng đóng đột ngột. Logcat hiển thị `FATAL EXCEPTION: main` cùng hàng chục dòng `at ...`, trong đó có lớp Android framework, Kotlin coroutine, Compose, Navigation và code ứng dụng. Nếu sửa theo **dòng đầu tiên trông đáng sợ** hoặc chỉ thêm `try/catch` quanh mọi chỗ, có thể làm crash biến mất mà giữ nguyên lỗi dữ liệu, quyền truy cập hoặc vòng đời.

Kỹ năng quan trọng là **đọc stack trace có phương pháp**: xác định exception nào thực sự kết thúc tiến trình, tìm chuỗi nguyên nhân sâu hơn (`Caused by`), phân biệt nơi lỗi **phát nổ** với nơi lỗi **được tạo ra**, đưa ra giả thuyết về điều kiện gây lỗi, rồi tái hiện và viết kiểm thử hồi quy. Một stack trace là **bằng chứng về đường thực thi tại thời điểm xảy ra lỗi**, chưa phải câu trả lời hoàn chỉnh về nguyên nhân gốc.

Bài thuộc chương **Chẩn đoán lỗi** trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, ViewModel và luồng dữ liệu, Room, đồng bộ offline-first với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành Google Play. Các ví dụ dùng một ứng dụng sổ tay hư cấu, **không phải kết quả crash thật** hay dữ liệu của người dùng.

> **Nguyên tắc:** Lấy đủ bằng chứng trước khi sửa; khoanh vùng ranh giới gây lỗi; sửa **bất biến bị vi phạm**, không chỉ xử lý triệu chứng; xác nhận bằng test và crash report đúng phiên bản.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt crash do exception, native crash, ANR và lỗi nghiệp vụ không làm tiến trình chết.
2. Nhận biết `FATAL EXCEPTION`, process/PID, thread, exception type, message và stack frames.
3. Đọc `Caused by`, `Suppressed`, `... N more` và biết lúc nào phải xem toàn bộ chuỗi.
4. Giải thích `Class.method(File.kt:line)` và các frame Android/AndroidX/Kotlin/generated code.
5. Khoanh vùng frame code ứng dụng nhưng không nhầm **frame gần lỗi nhất** với nguyên nhân gốc trong mọi trường hợp.
6. Tách dữ kiện quan sát khỏi suy đoán và giả thuyết.
7. Tìm đúng version/variant/commit khi dòng nguồn đã thay đổi.
8. Dùng Android Studio Logcat, `is:crash`, `is:stacktrace` và ADB log capture trong môi trường phù hợp.
9. Đọc ví dụ `NullPointerException` từ Kotlin `!!` ở màn hình ghi chú.
10. Đọc `IllegalStateException` của Room khi query bị thực hiện trên main thread.
11. Đọc lỗi thiếu migration Room và phân biệt với lỗi user data/constraint.
12. Khoanh vùng exception từ ViewModel/coroutine/Compose mà không lạm dụng `try/catch`.
13. Phân biệt cancellation hợp lệ với lỗi cần report.
14. Phân biệt Worker thất bại có xử lý với crash thực trong process chạy Worker.
15. Nhận biết ảnh hưởng lifecycle, process recreation, deep link, Navigation và session/account.
16. Biết khi nào cần thêm log/breadcrumb, fake clock, network fixture hoặc dữ liệu tái hiện.
17. Đọc crash release đã R8 obfuscate bằng mapping đúng build và `retrace`.
18. Dùng App Quality Insights, Android vitals hoặc Crashlytics để ưu tiên các crash production.
19. Giữ quyền riêng tư khi thu thập log, breadcrumb, screenshot và crash reports.
20. Viết trình tự tái hiện, giả thuyết, patch nhỏ và regression test theo đúng ranh giới.
21. Nhận diện trường hợp cần chuyển sang ANR trace/native tombstone thay vì Java stack thông thường.
22. Lập ma trận kiểm thử, phản biện “sửa lỗi” kiểu nuốt exception và báo cáo PASS/FAIL/NOT RUN trung thực.

## 2. Tình huống xuyên suốt: mở ghi chú từ thông báo

Ứng dụng **Notebook** dùng Kotlin/Jetpack Compose, Room làm nguồn dữ liệu cục bộ, ViewModel/`StateFlow` để hiển thị UI, WorkManager đồng bộ lên server khi có mạng. Người dùng có thể nhận một thông báo và chạm vào để mở `noteId`.

Fixture của bài:

| Thuộc tính | Giá trị giả định | Ý nghĩa |
| --- | --- | --- |
| Package | `com.example.notebook` | App hư cấu dùng trong trace. |
| Account đang active | `user-a` | Chủ sở hữu hiện tại. |
| Ghi chú hợp lệ | `note-a-101` | Đã lưu trong Room. |
| Ghi chú đã bị xóa | `note-a-404` | Notification cũ vẫn mang ID này. |
| Account khác | `user-b` | Không có quyền đọc note A. |
| Đường mở | `MainActivity` → `NoteDetailRoute` | Activity nhận Intent/deep link, điều hướng đến màn hình. |
| Thiết bị | Android API 35, debug variant | Giá trị **giả định** của bài, không phải môi trường đã chạy. |
| Crash biểu kiến | `NullPointerException` ở `NoteDetailScreen.kt:42` | Trace minh họa bên dưới. |

**Tính độc lập:** Tình huống xóa note, đổi tài khoản, mất mạng, xoay màn hình, nâng schema được xem như các test case **khác nhau**, không tự cộng dồn trạng thái trừ khi một kịch bản ghi rõ chuỗi bước.

Đường nghiệp vụ mong muốn:

```mermaid
flowchart TD
    N["Người dùng chạm thông báo noteId"] --> A["Activity/Navigation nhận ID"]
    A --> VM["ViewModel gọi Repository"]
    VM --> DB[("Room query theo noteId + activeAccount")]
    DB --> C{"Có ghi chú và được phép đọc?"}
    C -- Có --> R["Render NoteDetail"]
    C -- Không còn --> M["Render NotFound"]
    C -- Khác account/đã logout --> L["Yêu cầu đăng nhập / từ chối"]
    DB -- Query lỗi --> E["Error state + báo lỗi phù hợp"]
```

Điều không được xảy ra: `Room query null` → code dùng `!!` → crash.

## 3. Crash, ANR, non-fatal và lỗi nghiệp vụ khác nhau thế nào?

| Hiện tượng | Dấu hiệu | Tài liệu chẩn đoán ưu tiên |
| --- | --- | --- |
| **Java/Kotlin uncaught exception** | `FATAL EXCEPTION`, exception type, stack frame. | Logcat Java/Kotlin stack trace, crash reporting. |
| **Native crash** | Signal như `SIGSEGV`/`SIGABRT`, native backtrace. | Tombstone, debugger/native symbols/NDK. |
| **ANR** | Ứng dụng không phản hồi kịp, có thể chưa chết ngay. | ANR report, thread dumps, Perfetto/system traces. |
| **Non-fatal exception đã được bắt** | Có log exception nhưng process tiếp tục. | Error reporting + trace + trạng thái ứng dụng. |
| **Lỗi nghiệp vụ** | UI sai, đồng bộ thất bại, ghi chú chưa lưu. | App state, repository/network/Room logs, tests. |
| **Process bị hệ điều hành kết thúc do tài nguyên** | Có thể không có `FATAL EXCEPTION` Java. | Lifecycle/process/system logs, memory/LMK evidence. |

**Không có `FATAL EXCEPTION` trong một đoạn Logcat ngắn chưa đủ để kết luận app không crash.** Process có thể bị kill theo chính sách bộ nhớ, native abort, thiếu log vì buffer bị cuộn, hoặc sự cố được báo qua công cụ khác.

### 3.1. Crash có thể ở process khác main process

Ứng dụng có thể dùng process riêng cho service hoặc thành phần bên thứ ba. Đọc **process name** và PID, không tự mặc định mọi trace đều từ `com.example.notebook` ở UI process. WorkManager thông thường hoạt động trong app process được cấu hình, nhưng công việc/background components vẫn có thể tạo stack ở worker thread thay vì `main`.

### 3.2. Main thread exception khác main thread bị block

- `FATAL EXCEPTION: main` nghĩa exception **không được xử lý** trên main thread, thường làm process chết.
- **ANR** có thể do main thread bị block I/O/lock quá lâu nhưng **không** có uncaught exception.
- `IllegalStateException` do Room chặn truy vấn đồng bộ trên main thread là **crash nếu không bắt**; ANR do code block I/O là tình huống khác.

## 4. Cấu trúc một Java/Kotlin stack trace

Ví dụ minh họa, có rút ngắn các framework frames:

```text
2026-12-15 10:15:02.132 24680-24680 AndroidRuntime E
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 24680
java.lang.NullPointerException
    at com.example.notebook.ui.NoteDetailScreenKt.titleFor(
        NoteDetailScreen.kt:42
    )
    at com.example.notebook.ui.NoteDetailScreenKt.NoteDetailContent(
        NoteDetailScreen.kt:87
    )
    at androidx.compose.runtime.ComposerImpl.composeContent(
        Composer.kt:...
    )
    at android.view.Choreographer.doFrame(
        Choreographer.java:...
    )
```

Các dòng xuống hàng trong ví dụ dùng để dễ đọc; Logcat thật thường đặt một frame `at ...` trên **một dòng**.

### 4.1. Giải mã từng phần

| Thành phần | Câu hỏi cần trả lời |
| --- | --- |
| Timestamp | Sự cố xảy ra lúc nào, so với event/save/logout ngay trước đó? |
| PID/process | Chính xác app process nào đang chết? Có restart sau đó không? |
| Thread | Exception trên `main`, `DefaultDispatcher-worker`, `WM.task-...` hay thread khác? |
| `java.lang.NullPointerException` | Exception **loại gì**? |
| Message (nếu có) | Điều kiện nền tảng/đối tượng nào bị vi phạm? |
| `at com.example.notebook...titleFor` | Hàm nào có mặt ở frame gần điểm ném? |
| `NoteDetailScreen.kt:42` | File và line tương ứng của **đúng build**? |
| `androidx.compose...` | Framework đi qua đường nào để gọi code ứng dụng? |
| `Caused by` (nếu có) | Có exception thấp hơn đã bị wrap không? |

### 4.2. Thứ tự các frame

Thông thường các frame trên cùng gần **điểm throw** hơn; frame bên dưới thường là những hàm gọi dẫn đến nó. Nhưng khi có `Caused by`, coroutine exception transformation, reflection, inline/generated code, rethrow hoặc stack trace bị rút gọn, **không thể đơn giản chọn dòng đầu tiên có tên app** mà bỏ bối cảnh.

### 4.3. Dòng file:line không phải “số dòng vĩnh viễn”

`NoteDetailScreen.kt:42` tương ứng với source khi APK/AAB đó được build. Nếu source sau đó được chỉnh sửa, dòng 42 ở nhánh hiện tại có thể khác. Tìm versionCode/commit/build variant của crash và so với mã nguồn đúng thời điểm.

## 5. Đọc exception type và message trước khi nhảy vào code

| Exception thường gặp | Dấu hiệu khả dĩ | Chưa thể kết luận ngay |
| --- | --- | --- |
| `NullPointerException` | Một tham chiếu null bị dùng không an toàn, có thể `!!`. | Chính xác dữ liệu null xuất phát từ đâu. |
| `IllegalStateException` | Bất biến/vòng đời/trạng thái không hợp lệ. | Lỗi nằm ở framework hay app contract. |
| `IllegalArgumentException` | Truyền input không hợp lệ cho API. | Người dùng nhập sai hay app map sai. |
| `IndexOutOfBoundsException` | Chỉ số ngoài phạm vi tập hợp. | Do list rỗng, list đổi giữa hai lần đọc, hay index stale. |
| `ClassCastException` | Cast kiểu không tương thích. | Do API payload, saved state hay generated code. |
| `SQLiteConstraintException` | DB constraint/unique/foreign key bị vi phạm. | SQL nào, phiên/account nào, transaction state nào. |
| `SQLiteException` | Một nhóm lỗi SQLite khác. | Không có đủ schema/SQL để kết luận. |
| `SecurityException` | Thiếu quyền/truy cập platform API không hợp lệ. | Quyền nào, ở OS/target nào và lúc nào bị revoke. |
| `JsonSyntaxException` hoặc parse exception | JSON không khớp schema/converter. | Server sai, DTO sai hay migration API. |
| `CancellationException` | Coroutine/task bị hủy. | Thường là cancellation **bình thường**, chưa phải crash. |
| `OutOfMemoryError` | Hết memory/không cấp phát được. | Leak, bitmap lớn, dataset hay giới hạn hệ thống. |

Một message chính xác có thể gợi ý rất mạnh (ví dụ Room nói “Cannot access database on the main thread”), nhưng vẫn phải kiểm tra **app frame** gây lời gọi đó và điều kiện khiến đường đi ấy được kích hoạt.

### 5.1. Đọc message như bằng chứng, không như “lời phán”

`"Required value was null"` là hậu quả của null tại một điểm kiểm tra. Nguyên nhân có thể là note đã bị xóa, intent sai, repository trả null hợp lệ, account đổi hoặc dữ liệu chưa load xong. Không sửa bằng cách chèn một note giả chỉ để im lỗi.

## 6. Đọc `Caused by`, `Suppressed` và `... N more`

Một crash Android thường bị **wrap**: framework gọi Activity, Activity gọi DI/repository, repository ném exception, framework bọc nó thành `RuntimeException`.

Ví dụ tổng hợp:

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 24680
java.lang.RuntimeException: Unable to start activity
  ComponentInfo{com.example.notebook/.MainActivity}
    at android.app.ActivityThread.performLaunchActivity(
        ActivityThread.java:...
    )
    at android.app.ActivityThread.handleLaunchActivity(
        ActivityThread.java:...
    )
Caused by: java.lang.IllegalStateException:
  Active account is required for the selected note
    at com.example.notebook.auth.SessionGate.requireAccount(
        SessionGate.kt:61
    )
    at com.example.notebook.ui.MainActivity.onCreate(
        MainActivity.kt:48
    )
    ... 12 more
```

**Phân tích:**

1. Ngoài cùng là `RuntimeException: Unable to start activity` — **triệu chứng**.
2. `Caused by` chỉ ra `IllegalStateException` của logic app.
3. `SessionGate.kt:61` là frame cần đọc trước tiên.
4. Cần hỏi vì sao `onCreate` yêu cầu account nhưng user có thể mở app sau logout/deep link không hợp lệ.
5. “Sửa” bằng cách bắt `RuntimeException` ở Activity không bảo đảm xử lý đúng luồng thiếu account.

### 6.1. `... N more` nghĩa gì?

Khi in nested causes, Java có thể rút gọn những frame trùng với exception cha thành `... 12 more`. Nó **không** có nghĩa còn 12 exception chưa xem. Muốn hiểu full chain, xem cả parent và `Caused by`, không bỏ qua chỉ vì phần sau bị rút gọn.

### 6.2. `Suppressed` không đồng nghĩa root cause

`Suppressed` có thể xuất hiện khi một exception thứ hai xảy ra lúc đóng tài nguyên (`close` trong try-with-resources) hoặc lúc cleanup. Thường:

- Exception chính làm thao tác thất bại.
- Suppressed exception cung cấp lỗi phụ khi cleanup.

Cần đọc cả hai nếu resource leak/cleanup có thể ảnh hưởng, nhưng **không tự chọn suppressed cuối cùng làm root cause**.

### 6.3. Có thể có nhiều tầng `Caused by`

```text
RuntimeException: Unable to create application
Caused by: IllegalStateException: Repository initialization failed
Caused by: SQLiteException: no such table: notes
    at com.example.notebook.data...
```

**Hướng điều tra:** schema/database version, migration/test seed, tên DB, thứ tự khởi tạo; không chỉ sửa wrapper “Unable to create application”.

## 7. Quy trình đọc trace theo 8 câu hỏi

Một lần triage crash có thể đi theo thứ tự:

1. **Trace thuộc bản build nào?** Package, versionCode/versionName, flavor, debug/release, commit.
2. **Process/thread nào?** Main/worker/native, PID và thời điểm.
3. **Loại lỗi cuối cùng là gì?** `FATAL EXCEPTION`, native signal, ANR hay chỉ non-fatal?
4. **Exception chain đầy đủ?** Đi tới `Caused by` có ý nghĩa, không bỏ `Suppressed`.
5. **Frame app nào liên quan nhất?** File/line của nguồn đúng build, method/call site.
6. **Bất biến nào bị vi phạm?** Null khi phải có note, đọc DB main, thiếu migration, account mismatch...
7. **Điều kiện nào làm nó xảy ra?** Deep link cũ, offline, process recreation, race, dữ liệu legacy, permission.
8. **Cách chứng minh sửa được?** Reproduce trước, patch nhỏ, regression test và theo dõi crash ở đúng version.

```mermaid
flowchart TD
    A["Crash report + context"] --> B{"Java/Kotlin uncaught?"}
    B -- Không --> N["Native tombstone / ANR trace / process logs"]
    B -- Có --> C["Lấy full exception + Caused by"]
    C --> D["Đối chiếu build, mapping và app frame"]
    D --> E["Đặt giả thuyết vi phạm bất biến"]
    E --> F["Reproduce với fixture + event ordering"]
    F --> G{"Tái hiện được nguyên nhân?"}
    G -- Chưa --> H["Bổ sung evidence an toàn, thu hẹp giả thuyết"]
    H --> E
    G -- Có --> I["Sửa nguyên nhân + test regression"]
    I --> J["Xác minh build/device/release + monitor"]
```

**Đừng nhảy từ stack trace sang “thêm try/catch” khi chưa xác định bất biến đã bị phá.**

## 8. Thu thập stack trace bằng Android Studio Logcat

Ở môi trường phát triển, chạy ứng dụng trên emulator/thiết bị đã kết nối và mở **Logcat** trong Android Studio. Chọn đúng thiết bị/process/package, sau đó tái hiện thao tác gây crash.

### 8.1. Filter hữu ích của Logcat mới

Các Logcat query sau dùng cú pháp được Android Studio hỗ trợ theo phiên bản IDE phù hợp:

```text
is:crash
is:stacktrace
package:mine is:crash
level:ERROR package:mine
```

- `is:crash` lọc event crash Java/native.
- `is:stacktrace` tìm log có hình dạng Java stack trace, kể cả không phải fatal.
- `package:mine` giúp lọc package thuộc project của bạn trong IDE hỗ trợ.
- `level:ERROR` chỉ mức log, **không đồng nghĩa mọi lỗi ở mức ERROR là crash**.
- Nếu cần xem event dẫn đến crash, nới filter để thấy navigation/session/Room logs **ngay trước** `FATAL EXCEPTION`.

Cú pháp filter có thể thay đổi theo phiên bản Android Studio; xem hướng dẫn Logcat của phiên bản đang dùng. Nếu `is:crash` không có kết quả vì đã chọn nhầm process/time window, đừng kết luận không có crash.

### 8.2. Trình tự thu thập

1. Chọn thiết bị/emulator và debug variant đúng.
2. Ghi nhận versionCode/commit để biết line numbers.
3. Mở Logcat và đặt filter phù hợp.
4. Tái hiện đúng chuỗi thao tác (ví dụ xóa note rồi chạm notification cũ).
5. Lưu **đủ các dòng** từ `FATAL EXCEPTION` qua mọi `Caused by`, không chỉ screenshot hai dòng đầu.
6. Ghi nhận thời gian, PID, thread và event gần trước đó.
7. Nếu app restart, phân biệt `PROCESS ENDED` và `PROCESS STARTED` do Android Studio hiển thị.
8. Gỡ dữ liệu nhạy cảm trước khi gửi báo cáo.

### 8.3. Đọc trace từ nguồn ngoài

Android Studio có chức năng mở/phân tích stack trace dán từ issue tracker hoặc crash dashboard, cho phép đi tới source khi mapping/version đúng. Không copy một trace release đã obfuscate vào project debug mới rồi tin line mapping sẽ tự đúng.

## 9. Sử dụng ADB logcat khi cần bằng chứng có thể lưu

Các lệnh sau **chỉ là ví dụ chạy trên máy phát triển đã cài Android SDK/ADB**, không được thực thi trong bài viết.

```bash
# Liệt kê thiết bị, kiểm tra đúng emulator/phone.
adb devices

# Theo dõi log có timestamp/thread.
adb logcat -v threadtime

# Dump buffer crash khi cần.
adb logcat -b crash -d -v threadtime

# Lưu bản snapshot log vào file ở máy phát triển.
adb logcat -d -v threadtime > notebook-debug-log.txt
```

**Lưu ý:** `adb logcat` có thể trả log của nhiều process; dùng tùy chọn filter phù hợp OS/IDE hoặc lọc theo PID khi biết PID. PID có thể thay đổi sau restart, vì vậy một filter PID cũ có thể bỏ lỡ crash mới. Tệp log **có thể chứa tokens, note body, account ID, địa chỉ và dữ liệu cá nhân**; chỉ thu thập khi được phép và giữ trong nơi an toàn, không đẩy log thô lên repo.

### 9.1. Không xóa log trước khi đã lưu

`adb logcat -c` có thể làm sạch log buffer trên thiết bị. Nó không sửa bug và có thể **xóa bằng chứng** của lỗi vừa xảy ra; đừng chạy như phản xạ đầu tiên, nhất là trên thiết bị người dùng/QA có sự cố cần điều tra.

### 9.2. Nếu app không xuất hiện trong log

Kiểm tra package/filter/PID, buffer, device, thời điểm, crash có xảy ra trước khi attach debugger không, app dùng process khác không, native crash hay ANR. Khi chỉ có crash report sản phẩm, cần đúng build/symbols thay vì tìm log không còn trên thiết bị.

## 10. Tìm “frame app” nhưng không dừng suy luận ở đó

Trong ví dụ:

```text
at com.example.notebook.ui.NoteDetailScreenKt.titleFor(
    NoteDetailScreen.kt:42
)
at androidx.compose.runtime.ComposerImpl.composeContent(...)
at android.view.Choreographer.doFrame(...)
```

`NoteDetailScreen.kt:42` là **điểm ném gần nhất nhìn thấy trong code app**. Đọc hàm `titleFor`, rồi lần theo **input và người gọi**:

- `note` được tạo từ đâu?
- Query có thể trả null không?
- UI đang ở trạng thái Loading/Empty/Ready/NotFound?
- Có phải route nhận `note-a-404` sau khi note bị xóa?
- Tại sao code giả định note chắc chắn tồn tại?
- Account hiện tại có còn được phép đọc note này không?

Một root-cause statement tốt không chỉ là **“NPE ở dòng 42”** mà là:

> “Notification mang noteId đã bị xóa. Repository trả null hợp lệ; lớp UI dùng `!!` thay vì hiển thị NotFound, khiến NullPointerException trên main thread.”

### 10.1. Frame thư viện không phải luôn là lỗi thư viện

Nếu frame đầu là `androidx.room.RoomDatabase.assertNotMainThread`, nguyên nhân có thể là app gọi một synchronous DAO trên main. Nếu frame đầu là Compose runtime, có thể chính composable đã thay đổi state sai chỗ. **Đọc frame gọi của code app** và hợp đồng API trước khi kết luận bug thư viện.

### 10.2. Frame “gần throw” không giải thích đủ dữ liệu đầu vào

`IndexOutOfBoundsException` ở `list[index]` cho biết index vượt phạm vi, nhưng không cho biết index đến từ stale selection, việc lọc danh sách mới, hay concurrency. Cần tái hiện dataset và thời điểm cập nhật, không chỉ clamp index mù quáng.

## 11. Ví dụ 1 — Kotlin `!!` làm crash khi note đã bị xóa

Mã sai:

```kotlin
data class Note(
    val id: String,
    val accountId: String,
    val title: String,
    val body: String
)

fun titleFor(note: Note?): String =
    note!!.title
```

Trường hợp `note=null` (ghi chú đã xóa, query sai owner, chưa load xong) sẽ ném NullPointerException. Dấu `!!` là một **giả định bắt buộc không null**, không phải một phép kiểm tra.

### 11.1. Test minh họa tái hiện bug

```kotlin
import org.junit.Assert.assertThrows
import org.junit.Test

class NoteTitleBugTest {
    @Test
    fun missingNoteCrashesWithUnsafeBangBang() {
        assertThrows(NullPointerException::class.java) {
            titleFor(null)
        }
    }
}
```

Đây là **test minh họa cho bug**, không phải hành vi nên giữ trong sản phẩm. Không nên duy trì test “phải crash” như acceptance khi đã sửa; chuyển sang regression test cho hành vi NotFound an toàn.

### 11.2. Sửa bằng kết quả có nghĩa nghiệp vụ

```kotlin
sealed interface NoteLookup {
    data object Loading : NoteLookup
    data class Found(
        val note: Note
    ) : NoteLookup
    data object NotFound : NoteLookup
    data object SignInRequired : NoteLookup
    data object AccessDenied : NoteLookup
    data class Failed(
        val reason: String
    ) : NoteLookup
}

fun toLookup(
    note: Note?,
    activeAccount: String?
): NoteLookup =
    when {
        activeAccount == null ->
            NoteLookup.SignInRequired

        note == null ->
            NoteLookup.NotFound

        note.accountId != activeAccount ->
            NoteLookup.AccessDenied

        else ->
            NoteLookup.Found(note)
    }
```

**Giới hạn bảo mật:** Hàm `toLookup` dùng `accountId` để mô tả policy UI. Trong app thật, repository/DAO cũng phải **lọc theo active account và kiểm tra quyền tại data boundary**. Không xem một điều kiện ở Compose UI là authorization hoàn chỉnh.

### 11.3. Regression test

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteLookupTest {
    @Test
    fun deletedNoteReturnsNotFound() {
        assertEquals(
            NoteLookup.NotFound,
            toLookup(
                note = null,
                activeAccount = "user-a"
            )
        )
    }

    @Test
    fun loggedOutDoesNotExposeCachedNote() {
        val cached = Note(
            id = "note-a-101",
            accountId = "user-a",
            title = "Kế hoạch tuần",
            body = "Nội dung"
        )

        assertEquals(
            NoteLookup.SignInRequired,
            toLookup(
                cached, activeAccount = null
            )
        )
    }

    @Test
    fun otherAccountIsDenied() {
        val noteA = Note(
            id = "note-a-101",
            accountId = "user-a",
            title = "Kế hoạch tuần",
            body = "Nội dung"
        )

        assertEquals(
            NoteLookup.AccessDenied,
            toLookup(
                noteA, activeAccount = "user-b"
            )
        )
    }
}
```

Một unit test xanh **chưa chứng minh** notification route, ViewModel, Room và Android back stack đã được nối đúng. Thêm integration/UI test ở đúng ranh giới lỗi.

### 11.4. Phân biệt NotFound và Error

Nếu Room query ném exception, không biến mọi lỗi thành `null` rồi báo “không có ghi chú”. Phải có state `Failed` để không che mất migration/permission/database corruption, và log exception an toàn ở tầng repository.

## 12. Compose: render trạng thái, đừng giả định luôn có note

Một composable dễ test nhận `NoteLookup` thay vì một `Note?` rồi dùng `!!`.

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun NoteDetailContent(state: NoteLookup) {
    when (state) {
        NoteLookup.Loading ->
            Text("Đang tải ghi chú")

        is NoteLookup.Found ->
            Text(state.note.title)

        NoteLookup.NotFound ->
            Text("Ghi chú không còn tồn tại")

        NoteLookup.SignInRequired ->
            Text("Cần đăng nhập để xem ghi chú")

        NoteLookup.AccessDenied ->
            Text("Không có quyền xem ghi chú")

        is NoteLookup.Failed ->
            Text("Không thể mở ghi chú lúc này")
    }
}
```

### 12.1. Không gọi API có side effect trực tiếp trong body composable

Mã dễ gây bug:

```kotlin
@Composable
fun BadDetailRoute(
    noteId: String,
    viewModel: NoteDetailViewModel
) {
    // Sai: mỗi recomposition có thể gọi load thêm lần.
    viewModel.load(noteId)
}
```

Hướng đúng với UI route có lifecycle rõ:

```kotlin
import androidx.compose.runtime.LaunchedEffect

@Composable
fun DetailRoute(
    noteId: String,
    viewModel: NoteDetailViewModel
) {
    LaunchedEffect(noteId, viewModel) {
        viewModel.load(noteId)
    }

    // Thu StateFlow bằng collectAsStateWithLifecycle()
    // rồi chuyển state vào NoteDetailContent.
}
```

`NoteDetailViewModel` trong snippet là **class thuộc ứng dụng cần định nghĩa**. `LaunchedEffect` chỉ minh họa cách gắn lệnh load với key; ViewModel/repository thật cần chống duplicate, xử lý cancellation và thay đổi account. Đừng đổi bug crash thành spam request.

## 13. Deep link, notification và thiếu dữ liệu sau process death

Một `Intent`/navigation argument mang `noteId` có thể không còn hợp lệ:

- Note đã bị xóa trong Room.
- User đã logout hoặc account active đã đổi.
- Deep link được nhận sau khi process mới được tạo lại.
- Notification token cũ còn tồn tại sau update.
- Room migration/restore chưa hoàn tất hoặc query lỗi.

**Không** giả định “vì màn hình được mở từ notification” thì note chắc chắn có. Validate route argument, repository query theo account và xử lý NotFound/SignInRequired/Error. Trường hợp note tồn tại nhưng người dùng không có quyền, tùy threat model có thể dùng message không tiết lộ sự tồn tại (ví dụ một NotFound chung), nhưng data boundary vẫn phải chặn truy cập.

### 13.1. Khi stack trace trỏ vào `SavedStateHandle`/navigation

Kiểm tra:

1. Route có bắt buộc tham số nào?
2. Tham số có được encode/decode đúng không?
3. Khi process recreation, `SavedStateHandle` có khôi phục ID hợp lệ không?
4. Giao diện đã xử lý ID không tồn tại trong DB chưa?
5. User/owner có thay đổi từ lúc tạo deep link không?
6. Đường Back/TaskStackBuilder có dẫn vào một màn hình đòi session đã mất không?

Chỉ sửa bằng `savedStateHandle["noteId"] ?: "note-a-101"` là nguy hiểm: nó có thể mở **sai ghi chú**. Không tạo ID mặc định giả để che lỗi route.

## 14. Ví dụ 2 — Room bị gọi đồng bộ trên main thread

Một trace minh họa:

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 24680
java.lang.IllegalStateException:
  Cannot access database on the main thread since it
  may potentially lock the UI for a long period of time.
    at androidx.room.RoomDatabase.assertNotMainThread(...)
    at com.example.notebook.data.NoteDao_Impl.getByIdBlocking(...)
    at com.example.notebook.ui.NoteDetailViewModel.open(
        NoteDetailViewModel.kt:66
    )
    at com.example.notebook.ui.NoteDetailScreenKt.onClick(
        NoteDetailScreen.kt:114
    )
```

**Dấu vết có giá trị:**

- Exception nói rõ Room bảo vệ main thread khỏi blocking database query.
- Frame app ở `NoteDetailViewModel.open` gọi một DAO đồng bộ.
- Vấn đề không phải “Room hỏng”, mà là code app đặt blocking I/O sai ranh giới thread.

### 14.1. Anti-pattern

```kotlin
@Dao
interface BadNoteDao {
    @Query(
        "SELECT * FROM notes WHERE id = :id LIMIT 1"
    )
    fun getByIdBlocking(id: String): NoteEntity?
}

// Không gọi DAO blocking trực tiếp từ main/UI onClick.
```

`NoteEntity` ở đây là entity của app, không phải type sẵn trong Kotlin.

### 14.2. Sửa theo contract DAO

```kotlin
@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND id = :id
        LIMIT 1
        """
    )
    suspend fun getById(
        accountId: String,
        id: String
    ): NoteEntity?
}
```

Gọi từ một coroutine quản lý bởi ViewModel/repository. Room hỗ trợ `suspend` queries và các observable `Flow` tùy use case; tránh chuyển blocking query lên main hoặc dùng `allowMainThreadQueries()` để xóa exception. Nếu bất kỳ công việc I/O/CPU nặng nào không được Room tự điều phối cần dispatcher phù hợp, đảm bảo không block UI.

### 14.3. Đừng dùng `runBlocking` để “làm suspend chạy được” trên main

`runBlocking { dao.getById(...) }` trong callback UI có thể chặn main dù DAO là suspend. Đường đúng là `viewModelScope.launch { ... }` và state UI rõ, không phải ép tác vụ bất đồng bộ chạy đồng bộ để giữ API cũ.

### 14.4. Regression test cần kiểm tra gì?

- ViewModel gọi suspend DAO/repository từ coroutine, UI không bị block.
- Room DAO query theo account trên instrumented test.
- UI có trạng thái Loading/NotFound và không crash khi query chậm.
- Nếu vấn đề performance thật, đo frame time/ANR thay vì tuyên bố hết ANR chỉ nhờ một unit test.


## 15. Ví dụ 3 — Room migration lỗi khi mở database

Sau khi nâng ứng dụng, màn hình danh sách ghi chú crash ngay lần mở đầu tiên. Stack trace minh họa, thông báo chính xác có thể khác theo phiên bản Room:

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 24680
java.lang.RuntimeException: Unable to create application
    at android.app.ActivityThread.handleBindApplication(...)
Caused by: java.lang.IllegalStateException:
  A migration from 3 to 4 was required but not found.
    at androidx.room.RoomOpenHelper.onUpgrade(...)
    at androidx.sqlite.db.framework.FrameworkSQLiteOpenHelper(...)
    at com.example.notebook.data.NotebookDatabaseFactory.open(
        NotebookDatabaseFactory.kt:52
    )
```

### 15.1. Đọc đúng chuỗi nguyên nhân

- Wrapper ngoài cùng là **không khởi tạo được app**.
- `Caused by` cho biết database phiên bản 3 cần migration lên 4 nhưng không có đường chuyển hợp lệ.
- Frame app `NotebookDatabaseFactory.kt:52` là nơi xây Room; không đồng nghĩa lỗi nằm ở constructor của Activity.
- Đây là **lỗi tương thích schema**, thường xuất hiện với dữ liệu nâng cấp từ bản cũ, không nhất thiết xuất hiện khi cài app mới với DB rỗng.

### 15.2. Điều cần kiểm tra

1. `@Database(version = ...)` ở APK gặp crash là bao nhiêu?
2. Schema file bản 3 đã được export và giữ lại chưa?
3. Đường migration `3 → 4` có được đăng ký qua `addMigrations` hoặc cơ chế auto migration hợp lệ chưa?
4. Người dùng có thể nâng từ bản **2 → 4** không? Có đủ chuỗi migration không?
5. Test có seed DB phiên bản cũ **chứa note và outbox pending** không?
6. Migration có giữ `accountId`, note body, revision và pending flags không?
7. Có schema validation error khác sâu hơn trong `Caused by` không?

### 15.3. Không “sửa” bằng xóa dữ liệu người dùng

`fallbackToDestructiveMigration()` có thể làm database được tạo lại khi thiếu migration theo policy, **có thể xóa dữ liệu local**. Trong sổ tay offline-first, đây có thể là mất ghi chú chưa đồng bộ. Không dùng fallback phá dữ liệu chỉ để làm crash biến mất nếu chưa có yêu cầu sản phẩm và chiến lược dữ liệu hợp lệ.

### 15.4. Regression test cho migration

Dùng `MigrationTestHelper`/Room testing APIs tương thích phiên bản Room dự án:

```text
Tạo DB schema version 3
  → Seed note-a-101 thuộc user-a, body, pendingSync=true
  → Đóng DB version 3
  → Chạy migration 3 -> 4
  → Validate schema version 4
  → Truy vấn theo account + noteId
  → Assert nội dung và pendingSync không đổi
  → Thử cả đường nâng từ version cũ còn được hỗ trợ
```

Đây là **kịch bản kiểm thử**, không phải kết quả đã chạy. Test install mới không thay thế test upgrade; hai đường có tiền điều kiện khác nhau.

## 16. Ví dụ 4 — `SQLiteConstraintException` và xung đột ID

Giả định Room entity có khóa chính kết hợp `(accountId, id)` hoặc unique constraint. Một thao tác tạo mới vô tình ghi trùng cùng khóa:

```text
android.database.sqlite.SQLiteConstraintException:
  UNIQUE constraint failed: notes.accountId, notes.id
    at android.database.sqlite.SQLiteConnection.nativeExecuteForChangedRowCount(...)
    at com.example.notebook.data.NoteDao_Impl.insert(...)
    at com.example.notebook.data.NoteRepository.create(
        NoteRepository.kt:91
    )
```

Dòng `NoteRepository.kt:91` giúp tìm hành động insert, nhưng **root cause** có thể là:

- Save được gọi hai lần do double-tap.
- Retry sau mất response tạo một operation mới mà không dedupe.
- App dùng cùng ID cố định cho nhiều note.
- Upsert/create semantics không thống nhất.
- Hai coroutine ghi đồng thời sau cùng một event.
- Account key hoặc migration đã thay đổi cấu trúc uniqueness.

### 16.1. Xác minh thay vì xóa constraint

Hỏi:

- ID được sinh **một lần** khi người dùng tạo note hay sinh lại trong retry?
- `INSERT`/`@Upsert`/`@Insert(onConflict=...)` dùng đúng ý nghĩa không?
- Double-tap có bị chặn trong ViewModel không?
- Tại sao hai lệnh ghi cùng key xuất hiện?
- Constraint đúng theo domain không?

**Không** xóa unique constraint chỉ vì nó ném exception; constraint có thể đang bảo vệ dữ liệu khỏi trùng. Chuyển mọi conflict thành `REPLACE` cũng có thể ghi đè dữ liệu hợp lệ, nhất là với nhiều account.

### 16.2. Regression test phù hợp

- Unit: double-tap Save khi `Saving` không phát hai use case calls.
- Room integration: insert cùng key theo contract; test conflict/upsert có kết quả đúng.
- Sync integration: retry cùng operation ID sau mất mạng không tạo note duplicate.
- E2E: bấm nhanh Save, đổi màn hình, trở lại danh sách chỉ có một ghi chú khi nghiệp vụ yêu cầu.

## 17. Kotlin coroutine: stack trace có thể khó theo dõi luồng gọi

Coroutine khiến một chức năng bắt đầu trên main thread nhưng sau `suspend` lại tiếp tục trên dispatcher khác. Stack trace có thể có:

```text
kotlinx.coroutines...
com.example.notebook.ui.EditorViewModel$save$1.invokeSuspend(
    EditorViewModel.kt:84
)
kotlin.coroutines.jvm.internal.BaseContinuationImpl.resumeWith(...)
kotlinx.coroutines.DispatchedTask.run(...)
...
```

`invokeSuspend` là tên hàm do compiler sinh cho state machine của suspend lambda, **không phải một hàm bạn nhất thiết tự viết**. Hãy mở `EditorViewModel.kt:84` ở đúng bản build và xem lời gọi suspend/logic tại đó. Nếu trace thiếu đoạn caller trước suspend, dựa vào coroutine debug metadata, breadcrumbs hoặc structured logs thay vì suy đoán call chain đầy đủ từ một frame.

### 17.1. Exception không được xử lý trong coroutine

Ví dụ nguy hiểm:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.launch

class EditorViewModel(
    private val repository: NoteRepository
) : ViewModel() {

    fun save(title: String, body: String) {
        viewModelScope.launch {
            repository.save(title, body)
            // Nếu save ném exception chưa được xử lý,
            // coroutine có thể báo fatal qua handler của scope.
        }
    }
}
```

`NoteRepository` ở đây là interface/class của ứng dụng giả định. `viewModelScope` dùng structured concurrency, nhưng **không có nghĩa** mọi exception của coroutine tự biến thành một UI error đẹp. Unhandled exception ở root/supervised child có thể được chuyển tới handler và gây crash theo runtime/platform.

### 17.2. Tách lỗi nghiệp vụ được dự đoán trước

Mẫu ViewModel:

```kotlin
import kotlinx.coroutines.CancellationException
import java.io.IOException

sealed interface SaveUiState {
    data object Idle : SaveUiState
    data object Saving : SaveUiState
    data object SavedLocally : SaveUiState
    data object TemporaryError : SaveUiState
    data object StorageError : SaveUiState
}

fun saveNoteSafely(
    repository: NoteRepository,
    scope: kotlinx.coroutines.CoroutineScope,
    title: String,
    body: String,
    setState: (SaveUiState) -> Unit
) {
    scope.launch {
        setState(SaveUiState.Saving)

        try {
            repository.save(title, body)
            setState(SaveUiState.SavedLocally)
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            // Chỉ dùng nhánh này nếu repository thực sự
            // định nghĩa save có thể ném lỗi network.
            setState(SaveUiState.TemporaryError)
        } catch (storage: android.database.sqlite.SQLiteException) {
            setState(SaveUiState.StorageError)
        }
    }
}
```

Để dùng snippet trong project thật cần import `kotlinx.coroutines.launch` và định nghĩa `NoteRepository.save`. Đây là **khung minh họa xử lý lỗi đã biết**; repository offline-first có thể chỉ ghi Room trong `save`, còn network sync tách qua WorkManager, lúc ấy `IOException` nên được xử lý ở sync path thay vì editor.

### 17.3. Không bắt `CancellationException` rồi nuốt

`CancellationException` thường là tín hiệu hủy công việc theo lifecycle hoặc coroutine scope. Nếu `catch (Exception) { ... }` nuốt cancellation và tiếp tục phát state/ghi dữ liệu, code có thể chạy sau khi màn hình đã đóng hoặc account đã đổi. Hãy **rethrow cancellation**, sau đó xử lý các lỗi nghiệp vụ dự đoán trước ở phạm vi hợp lý.

### 17.4. Không dùng catch-all để “hết crash” giả tạo

```kotlin
try {
    repository.save(title, body)
} catch (error: Exception) {
    // Sai: im lặng, UI vẫn có thể báo Saved.
}
```

Nuốt exception làm dữ liệu không được lưu nhưng UI tưởng đã thành công. Với lỗi lập trình không dự đoán được, ghi báo cáo an toàn và để cơ chế lỗi/test phát hiện; với lỗi được hỗ trợ, chuyển thành result/state rõ ràng. **Không catch `Throwable` chỉ để im app**, đặc biệt không che các lỗi `OutOfMemoryError` hay tình huống nghiêm trọng khác.

## 18. Stack trace của Compose không luôn là lỗi runtime Compose

Ví dụ minh họa:

```text
java.lang.IllegalStateException: Invalid editor state
    at com.example.notebook.ui.EditorReducer.reduce(
        EditorReducer.kt:102
    )
    at com.example.notebook.ui.EditorViewModel.update(
        EditorViewModel.kt:67
    )
    at com.example.notebook.ui.EditorScreenKt.EditorContent(
        EditorScreen.kt:156
    )
    at androidx.compose.runtime.ComposerImpl...
```

Compose gọi code ứng dụng để dựng UI, nên stack có thể chứa nhiều `ComposerImpl`, `Recomposer`, `ComposableLambda` hoặc frame generated. Điều cần điều tra là:

- Logic app đã ném lỗi ở `EditorReducer.kt:102` vì state nào?
- Có cập nhật `MutableState` trong composition thay vì event/side effect không?
- `remember`/`rememberSaveable` có đúng trách nhiệm không?
- Danh sách có stable keys hay item ID bị trùng không?
- UiState từ `StateFlow` có được mô hình hóa `Loading/Ready/Empty/Error` đầy đủ không?
- Một callback có được gọi nhiều lần do code đặt side effect trực tiếp trong composable không?

### 18.1. Không suy “mọi recomposition đều gây crash”

Compose recomposition là cơ chế bình thường. Một trace có `Recomposer` chỉ nói crash xảy ra trên đường render. Tìm bất biến bị vi phạm trong **code app**, không tắt recomposition hoặc cố giữ UI không cập nhật.

### 18.2. Chẩn đoán danh sách thay đổi trong lúc click

Nếu list từ Room `Flow` được sắp theo updatedAt, user chọn item index 3, sau đó list cập nhật và index 3 trỏ sang note khác. Lỗi có thể là **điều hướng sai dữ liệu** trước khi có crash. Test cần dùng **note ID ổn định**, không giữ index làm định danh nghiệp vụ.

## 19. Activity/Fragment lifecycle và view access sau khi bị hủy

Một callback network, Flow collector hoặc Fragment callback có thể đến sau khi UI owner đã bị destroy. Stack trace có thể trỏ tới `Fragment.requireContext()` hoặc `requireView()` khi fragment không attached, hoặc code dùng binding đã bị clear.

### 19.1. Ví dụ Fragment binding bị truy cập muộn

```kotlin
class ExampleFragment : androidx.fragment.app.Fragment() {
    private var _binding: ExampleBinding? = null

    override fun onDestroyView() {
        _binding = null
        super.onDestroyView()
    }

    fun unsafeLateCallback() {
        // Sai nếu callback xảy ra sau onDestroyView:
        _binding!!.title.text = "Đã lưu"
    }
}
```

`ExampleBinding` là generated View Binding class của layout giả định, không phải thư viện có sẵn. Đây là **anti-pattern**. Một callback phải được hủy/thu theo view lifecycle, không gọi view khi đã phá hủy. Đối với Fragment, dùng `viewLifecycleOwner` đúng thời điểm; đối với Compose dùng state và lifecycle-aware collection.

### 19.2. Lỗi không chỉ là `!!`

Thay `_binding!!.title` bằng `_binding?.title` có thể tránh crash, nhưng **không bảo đảm callback được quản lý đúng**. Nếu callback vẫn sống, có thể gây leak, update view cũ hoặc giữ reference Activity lâu hơn cần thiết. Root cause là ownership/lifecycle của collector/callback.

### 19.3. Với Activity recreation

Xoay thiết bị/đổi kích thước có thể tạo Activity mới. Stack của callback cũ có thể trỏ tới ViewModel/Activity đã bị hủy. Dùng `viewModelScope`, lifecycle-aware collection, `rememberSaveable` và persistence đúng tầng, rồi test recreation/process restoration riêng.

## 20. WorkManager: lỗi của Worker khác với crash toàn app

Một Worker đồng bộ có thể:

- Trả `Result.retry()` khi mất Internet.
- Trả `Result.failure()` khi dữ liệu đầu vào không hợp lệ.
- Trả `Result.success()` sau một lần xử lý hợp lệ.
- Ném exception không mong đợi trong `doWork()`.
- Bị system stop/cancel vì constraints/quota/process.

**Không mặc định mọi Worker không chạy thành công đều là `FATAL EXCEPTION` của app.** Hãy đọc `WorkInfo`/Worker logs, nguyên nhân kết thúc, retry state và trace nếu có.

### 20.1. Một lỗi Worker được kiểm soát

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException
import java.io.IOException

class SyncNotesWorker(
    context: Context,
    params: WorkerParameters,
    private val sync: SyncPendingNotes
) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        return try {
            sync.execute()
            Result.success()
        } catch (cancel: CancellationException) {
            throw cancel
        } catch (network: IOException) {
            Result.retry()
        }
    }
}
```

Đây là **Worker skeleton**: `SyncPendingNotes` thuộc app và constructor với dependency bổ sung cần `WorkerFactory`/Hilt Worker injection đúng. Không copy nguyên constructor rồi mong WorkManager tự instantiate nếu chưa cấu hình. Đặc biệt, `sync.execute()` phải có contract bảo đảm ACK/Room update đúng trước khi báo success; bản thân `Result.success()` **không chứng minh** dữ liệu đã lên server.

### 20.2. Crash “Cannot instantiate worker” bắt nguồn từ DI

Một log wrapper như `Could not instantiate Worker ...` có thể do:

- WorkerFactory chưa đăng ký.
- Constructor không khớp.
- Dependency bị null.
- Module DI chưa được tạo.
- App process khởi động lại không có cùng init path.

Mở chuỗi `Caused by` để thấy `NoSuchMethodException`/`IllegalStateException` cụ thể, rồi test WorkerFactory setup và Android startup path. Đừng sửa bằng cách vô hiệu WorkManager nếu công việc nền là chức năng cần thiết.

### 20.3. Retry không sửa được lỗi lập trình lặp lại

Nếu Worker luôn ném `NullPointerException` do missing dependency, retry có thể lặp vô hạn mà không chữa được gì. Phân loại bug lập trình (cần patch), lỗi tạm thời (retry) và lỗi cần người dùng giải quyết (reauth/conflict).

## 21. Network/Retrofit: lỗi transport, HTTP và parse không giống nhau

Một call tới API có thể có nhiều kết quả:

| Quan sát | Ý nghĩa tối thiểu | Hành động |
| --- | --- | --- |
| HTTP 200 + JSON hợp lệ | Server đã gửi response thành công theo contract. | Map/validate domain; update Room sau điều kiện phù hợp. |
| HTTP 401 | Server báo không được xác thực hợp lệ theo contract. | Reauth/token policy; không lặp vô hạn. |
| HTTP 409 | Conflict hoặc key mismatch theo API. | Reconcile, không blind overwrite. |
| HTTP 503 | Server tạm không sẵn sàng; có status response. | Retry idempotent theo policy. |
| `IOException`/timeout/reset | Transport không hoàn tất, trạng thái server có thể không rõ. | Giữ local/outbox; retry cùng operation key nếu giao thức hỗ trợ. |
| JSON parse exception | Response/body không khớp converter/DTO. | Điều tra API/schema; không đánh dấu đồng bộ khi ACK chưa hợp lệ. |

### 21.1. Ví dụ: parser crash trong use case

```text
com.google.gson.JsonSyntaxException: ...
Caused by: java.lang.IllegalStateException:
  Expected BEGIN_OBJECT but was STRING
    at com.google.gson.stream.JsonReader.beginObject(...)
    at com.example.notebook.data.RemoteNotesSource.fetch(
        RemoteNotesSource.kt:93
    )
```

Root cause có thể là server đổi schema, DTO sai hoặc nhầm endpoint trả error body vào success converter. Cần lưu **thông tin schema/mã phản hồi không nhạy cảm**, dùng MockWebServer test với body lỗi giả; không log raw note body/token để debug.

### 21.2. Không gọi mọi HTTP error là app crash

Một `HttpException(503)` được xử lý thành `UiState.Error` không phải fatal. Ngược lại, một `IOException` bị ném ra khỏi `viewModelScope.launch` mà không xử lý có thể làm app crash. **Chẩn đoán cả nơi lỗi phát sinh và cách exception được propagate.**

### 21.3. Đặc biệt với đồng bộ offline-first

Nếu WorkManager gửi ghi chú, server đã commit R1 nhưng kết nối rơi trước ACK, stack có thể chỉ cho thấy `SocketException`. Không suy server chưa ghi, và không xóa outbox. Retry theo cùng `operationId` + server idempotency, rồi cập nhật Room sau ACK hợp lệ. Đây là một root-cause investigation ở ranh giới **data/network**, không phải UI.

## 22. `SecurityException`: kiểm tra quyền tại thời điểm gọi

Trên Android, quyền có thể thay đổi giữa lúc app đang chạy. Ví dụ BLE `BLUETOOTH_SCAN`/`BLUETOOTH_CONNECT` trên Android 12+, quyền thông báo ở phiên bản phù hợp, hoặc quyền đọc `content://` được cấp tạm.

Stack minh họa:

```text
java.lang.SecurityException:
  Need android.permission.BLUETOOTH_SCAN permission
    at android.bluetooth.le.BluetoothLeScanner.startScan(...)
    at com.example.notebook.ble.AndroidScanGateway.start(
        AndroidScanGateway.kt:128
    )
```

### 22.1. Điều cần hỏi

1. OS/target SDK/manifest quyền nào?
2. User đã cho quyền runtime ở thời điểm thao tác chưa?
3. Permission có bị thu hồi sau khi app vào background không?
4. API có cần `BLUETOOTH_CONNECT` cho thao tác phụ như đọc tên device không?
5. Code có check permission rồi gọi API cách quá lâu không?
6. Có bắt `SecurityException` ở **platform boundary** để trả trạng thái `PermissionNeeded` thay vì crash không?
7. Test có chạy trên API 30 và API 31+ khi policy khác không?

Không xin tất cả permissions một cách mù quáng; chỉ yêu cầu quyền hợp lý với chức năng và tuân thủ UX/privacy. Một `SecurityException` không nên được xử lý bằng việc thêm permission nguy hiểm không cần thiết.

## 23. Khi không có Java stack: native crash và tombstone

Một native crash có thể xuất hiện dạng:

```text
Fatal signal 11 (SIGSEGV), code 1, fault addr ...
pid: ..., tid: ..., name: ...
backtrace:
  #00 pc ... libnative-lib.so (...)
  #01 pc ... libart.so (...)
```

Đó là **minh họa dạng native log**, không phải trace có địa chỉ thật. Các frame `pc` trong thư viện `.so` thường cần **native debug symbols** và mapping đúng ABI/build để giải mã.

### 23.1. Hướng chẩn đoán

- Xác định ứng dụng thực sự dùng NDK/JNI/native dependency nào.
- Thu thập tombstone/bugreport khi có quyền và thiết bị test.
- Ghép đúng symbol file, ABI và build của native library.
- Điều tra invalid pointer/lifetime/race của native code bằng debugger/sanitizers khi phù hợp.
- Không sửa native `SIGSEGV` chỉ bằng Kotlin `try/catch`; đó là tầng lỗi khác.

**Quyền riêng tư:** Native tombstone/bugreport cũng có thể chứa dữ liệu nhạy cảm. Thu thập tối thiểu, kiểm soát truy cập và thời hạn lưu.

## 24. ANR không phải một Java uncaught exception

ANR thường liên quan main thread không phản hồi, ví dụ đọc file/network trên main, deadlock, lock contention, xử lý callback quá nặng. Trace có thể là **thread dump** của nhiều thread mà không có `FATAL EXCEPTION`.

### 24.1. Hướng phân tích ANR

1. Lấy ANR report đúng timestamp và process.
2. Xem **main thread đang làm gì**: blocked, waiting, native call, layout hoặc long computation.
3. Xem các thread liên quan giữ lock nào.
4. Ghép với Perfetto/CPU trace, lifecycle event và dữ liệu hiện trường.
5. Tái hiện trên device phù hợp, đo chứ không đoán.
6. Sửa block I/O/CPU/lock ở ranh giới thật, không chỉ tăng timeout.

### 24.2. Ví dụ

Nếu một hàm `runBlocking` nằm trong `onCreate` và chờ Room/network, root cause là chặn main trong đường khởi động. Nhưng nếu ANR dump chỉ hiển thị `Object.wait`, cần kiểm tra **đang chờ cái gì và ai giữ lock**, không tự khẳng định `wait` là bug.

## 25. Crash release đã R8 obfuscate: phải khôi phục đúng mapping

Bản release có thể dùng R8 để shrink/optimize/obfuscate. Stack trace lúc đó có thể có class/method ngắn như `a.b.c` thay vì `NoteRepository.save`.

```text
java.lang.NullPointerException
    at a.b.c(Unknown Source:42)
    at a.d.e(Unknown Source:17)
```

**Không** đoán `a.b.c` là class nào dựa trên source hiện tại. Phải dùng mapping file **đúng bản build phát hành**.

### 25.1. `mapping.txt` là dữ liệu theo version/build

R8 tạo `mapping.txt` trong build output, thường ở một đường như `app/build/outputs/mapping/release/mapping.txt`, nhưng thực tế có flavors/build variants khác. Mapping có thể bị ghi đè sau build mới; lưu lại mapping tương ứng **mỗi release đã phát hành**.

### 25.2. Dùng `retrace` theo tài liệu Android

Lệnh minh họa chạy ở môi trường phát triển có Android SDK command-line tools:

```bash
# Đường dẫn và tên file chỉ là ví dụ.
retrace path/to/mapping.txt path/to/crash.txt

# Trên máy có cmdline-tools phù hợp:
$ANDROID_HOME/cmdline-tools/latest/bin/retrace \
  app/build/outputs/mapping/release/mapping.txt \
  crash.txt
```

**Không chạy** những lệnh này trong bước soạn bài; khi thực hành cần đường dẫn SDK thực tế. Trên Windows, dùng file `retrace.bat`/tool tương ứng và cú pháp shell phù hợp. Một mapping sai version có thể tạo kết quả **trông hợp lý nhưng sai class/line**.

### 25.3. Crashlytics/Play có thể hỗ trợ symbolication

Các dịch vụ báo crash có cơ chế deobfuscation khi upload mapping/symbols đúng. Phải xác nhận đã liên kết artifact đúng versionCode/variant; không khẳng định “Crashlytics đã giải mã” chỉ vì dashboard hiển thị một tên class.

### 25.4. Inline/optimization có thể ảnh hưởng line mapping

R8/Kotlin compiler có thể inline hay đổi frames. Retrace có thể khôi phục thông tin dựa trên mapping, nhưng điều tra vẫn cần so khớp source và behavior. Một “line 42” sau retrace là điểm bắt đầu tốt, không thay thế bước tái hiện.

## 26. Crash production: Android vitals, Crashlytics và App Quality Insights

Khi crash chỉ xuất hiện trên thiết bị người dùng, Android Studio có **App Quality Insights** tích hợp dữ liệu từ Android vitals và Firebase Crashlytics khi nguồn tương ứng đã được cấu hình và tài khoản có quyền.

Có thể dùng để:

- Gom các crash liên quan theo issues/variants, so stack traces.
- Xem tỷ lệ/tần suất sự cố và thiết bị/OS.
- Lọc app version, thời gian và mức nghiêm trọng.
- Mở stack trace để điều hướng tới source khi có thông tin đúng.
- So sánh source hiện tại với source ở version gặp crash.
- Xác định crash tăng sau release nào.

**Điều kiện:** Cần công cụ Studio/SDK, integration và account access tương ứng. Số lượng crash có thể **khác nhau** giữa Play vitals và Crashlytics do phạm vi thu thập, thời điểm SDK khởi tạo, consent/reporting và chính sách đo khác nhau; không mặc định các nguồn phải có cùng số sự kiện.

### 26.1. Không chỉ ưu tiên theo một stack trace đẹp

Một crash bị report nhiều lần có thể liên quan một người dùng bấm lại liên tục; một crash hiếm nhưng làm mất ghi chú có thể nghiêm trọng hơn. Kết hợp:

- Người dùng/phiên bị ảnh hưởng.
- Tần suất theo version mới.
- Khả năng gây mất dữ liệu hoặc rò tài khoản.
- Mức độ tái hiện và workaround.
- Thiết bị/OS và phạm vi thị trường.
- Lỗi có tái phát sau lần fix trước không.

### 26.2. Nhóm crash theo nguyên nhân, không chỉ theo dòng

Hai stack traces khác nhau có thể có chung nguyên nhân (ví dụ thiếu session guard gây NPE ở hai màn hình). Một stack trace giống nhau có thể đến từ các nguyên nhân khác (null vì note bị xóa, vì logout, hoặc vì repository lỗi). **Nhóm để triage, nhưng root cause cần kiểm chứng theo biến thể dữ liệu và event.**

## 27. Bằng chứng trước crash quan trọng không kém stack trace

Một stack trace chứa điểm throw, nhưng root cause thường ở một **sự kiện trước đó**: đổi tài khoản, user xóa ghi chú, WorkManager sync xong, Room migration, quá trình khôi phục Activity hoặc network callback đến muộn.

Thay vì log toàn bộ body ghi chú, ghi **breadcrumb an toàn**:

```text
event=notification_opened, route=note_detail, id_hash=***
event=session_checked, has_session=true
event=note_lookup, result=missing
event=ui_transition, state=NotFound
```

Đây là **bản ghi giả định có redaction**, không phải dữ liệu thật. `id_hash` không mặc định an toàn nếu ID có entropy thấp hoặc hashing không có salt/secret; khi không cần correlation, **bỏ hẳn note ID** khỏi telemetry. Không ghi token, tên/địa chỉ người dùng, body ghi chú, password, vị trí nhạy cảm.

### 27.1. Log tại ranh giới có ý nghĩa

- Lúc nhận navigation/deep link: route type, có ID hay không.
- Lúc session policy quyết định: authenticated/unauthenticated, không log credentials.
- Lúc repository query: success/missing/denied/error, không log note body.
- Lúc Room migration: schema version/path, không dump DB user.
- Lúc network: endpoint category, status, request ID không nhạy cảm.
- Lúc Worker: operation phase/retry class, không log payload outbox.

### 27.2. Giữ exception chain khi wrap

Nếu cần thêm ngữ cảnh, giữ original cause:

```kotlin
fun wrapStorageFailure(error: Exception): Exception =
    IllegalStateException(
        "Cannot load local note state",
        error // Giữ original cause trong stack trace.
    )
```

Không tự viết `throw IllegalStateException("storage failed")` mà bỏ original throwable nếu làm thế mất stack nguồn cần chẩn đoán. Chỉ bọc khi bổ sung ngữ cảnh **thực sự hữu ích**; đừng tạo 5 tầng wrapper chỉ lặp cùng một message.

## 28. Root cause là một chuỗi nhân quả, không chỉ một dòng

Ví dụ vụ việc:

**Dấu hiệu:** `NullPointerException` khi user mở note từ notification.

**Điểm throw:** `titleFor(note!!.title)` ở `NoteDetailScreen.kt:42`.

**Điều kiện ngay trước:** `NoteRepository` trả null vì note đã bị xóa.

**Nguyên nhân sâu hơn:** UI/route thiết kế giả định “noteId từ notification luôn hợp lệ”, trong khi notification có thể cũ hơn database và account có thể thay đổi.

**Nguyên nhân gốc có thể hành động:** Thiếu state `NotFound`/`SignInRequired` và thiếu kiểm soát owner ở đường mở note.

### 28.1. Mô hình “5 Vì sao” dùng có kiểm chứng

1. Vì sao app crash? Vì dereference null.
2. Vì sao note null? Vì query theo ID không tìm thấy row.
3. Vì sao ID không còn? Vì ghi chú đã bị xóa sau khi notification được tạo.
4. Vì sao UI không xử lý? Vì UI contract chỉ có Ready/Loading, không có NotFound.
5. Vì sao contract thiếu? Vì acceptance/test không có ca notification cũ sau delete/logout.

Đây là **một chuỗi giả thuyết hợp lý cho fixture**. Trong incident thật, từng “vì sao” cần được xác nhận bằng log/test/data. Không coi phương pháp 5 Vì sao là phép toán bảo đảm câu trả lời chỉ qua suy luận.

### 28.2. Phân biệt symptom fix, mitigation và root-cause fix

| Hành động | Vai trò | Giới hạn |
| --- | --- | --- |
| `try { ... } catch { }` rồi bỏ qua | Che triệu chứng | Có thể gây silent data loss, không nên dùng. |
| `note?.title ?: "Không có ghi chú"` | Mitigation/UX có thể hữu ích | Có thể bỏ sót owner, error vs not-found. |
| Repository query theo account, state model NotFound/Denied/Error | Root-cause fix đúng contract | Cần test data boundary và UI. |
| Hủy notification khi xóa note | Giảm xác suất trigger | Không xử lý deep link cũ hoặc notification chưa hủy trên mọi host. |
| Unit/Room/UI/E2E regression tests | Chống tái diễn | Cần chạy đúng môi trường, không tự tuyên bố PASS. |

Một bản sửa tốt thường có cả **policy dữ liệu đúng**, **UI state an toàn**, và **regression tests**.


## 29. Tái hiện crash bằng giả thuyết có thể bác bỏ

Một root-cause investigation nên có **giả thuyết** và **phép thử khiến giả thuyết sai nếu không đúng**.

Ví dụ:

> Giả thuyết H1: “App crash vì một thông báo cũ mở `note-a-404` đã bị xóa; repository trả null và UI dùng `!!`.”

Điều kiện tái hiện:

1. Dùng account `user-a` và tạo note `note-a-404` trong Room **test database**.
2. Tạo notification hoặc deep link trỏ đúng ID đó.
3. Xóa `note-a-404` trong Room, xác minh row không còn.
4. Chạm notification cũ.
5. Trên bản lỗi: ghi nhận NPE và frame `NoteDetailScreen.kt:42`.
6. Trên bản sửa: hiện NotFound, không crash, không mở nhầm note khác.
7. Đổi sang `user-b`, chạm notification tương tự, xác minh không lộ nội dung A.
8. Mở một note A đang tồn tại, xác minh màn hình Ready vẫn đúng.

**Nếu note đã xóa mà code không crash**, H1 chưa được chứng minh; xem liệu ID đã tự đổi, notification bị hủy, UI có fallback, version khác hoặc race thời điểm truy vấn.

### 29.1. Mỗi lần chỉ đổi một điều kiện chính

| Lượt | Note tồn tại? | Account active | Đường mở | Kỳ vọng |
| --- | --- | --- | --- | --- |
| T1 | Có A1 | A | Từ danh sách | Ready. |
| T2 | Không có A404 | A | Notification cũ | NotFound, không crash. |
| T3 | Có A1 | B | Deep link của A | Denied/NotFound theo privacy policy. |
| T4 | Có A1 | A | Sau Activity recreation | Tải lại an toàn. |
| T5 | Có A1 | A | Offline Internet | Đọc Room local; không cần backend. |

Mỗi lượt là **một ca độc lập**, không cộng dồn user B từ T3 sang T4. Điều này giúp biết crash do **missing note**, **session** hay **network**.

### 29.2. Dấu hiệu một bug là race

- Không xảy ra mọi lần dù input giống nhau.
- Xảy ra khi chuyển tài khoản, xoay màn hình, bấm Save/Back nhanh.
- Log chỉ ra callback cũ hoặc operation ID cũ.
- Reproduction cải thiện khi thêm fake/deferred response.
- Stack có cùng điểm ném nhưng điều kiện khởi tạo khác nhau.

Tái hiện bằng controllable fake clock, `CompletableDeferred`, test dispatcher và injected repository, **không** dùng random sleep để cố làm timing trùng.

## 30. Dùng debugger để xác minh giả thuyết

Android Studio debugger bổ sung trạng thái runtime mà stack trace không có. Với crash ở `titleFor`:

1. Mở đúng source/build có line tương ứng.
2. Đặt breakpoint tại `titleFor` hoặc hàm gọi `repository.load(noteId)`.
3. Tái hiện thao tác từ notification.
4. Quan sát `noteId` có đúng ID mong đợi không (không xuất ID nhạy cảm ra log).
5. Xác minh `note` có null không; nếu có, vì sao query trả null.
6. Step into từ ViewModel sang repository/DAO khi có thể.
7. So sánh active account trước và sau suspend point.
8. Dừng debugging rồi chạy lại test không debugger vì breakpoints có thể **thay đổi timing**, làm race biến mất.

### 30.1. Exception breakpoints

Có thể thiết lập exception breakpoint phù hợp để dừng khi throwable được ném, tránh phải tìm chỗ đặt breakpoint thủ công. Nhưng Android/Kotlin/Compose có thể ném và bắt nhiều exception nội bộ phục vụ hoạt động bình thường; **dừng ở mọi caught exception** dễ tạo nhiễu. Bắt đầu bằng uncaught exception hoặc loại lỗi được báo trong crash report.

### 30.2. Breakpoint không thay thế regression test

Debugger giúp tìm root cause, nhưng một lần chạy thủ công không tự phát hiện lỗi khi refactor. Viết unit/integration/UI/E2E assertions để CI có thể kiểm tra lại.

### 30.3. Với crash chỉ xảy ra trên release

Debugging source debug variant có thể thay timing, optimization và DI wiring. Reproduce trên **release-like build** trong môi trường QA hợp pháp, lấy mapping đúng và so SDK/version trước khi nói bug đã được khắc phục. Tránh vô hiệu mọi optimization rồi dùng kết quả đó để khẳng định lỗi production biến mất.

## 31. Chọn đúng kiểm thử hồi quy cho root cause

Một test hồi quy phải **thất bại trên bản có bug** và **đạt trên bản sửa** trong ranh giới nó được thiết kế. Một bài test chỉ khởi chạy app và assert “không crash” có thể thiếu dữ kiện để chạm vào nhánh gây lỗi.

### 31.1. Unit test chính sách kết quả NoteLookup

Hàm `toLookup` ở mục 11 đã có thể test `null → NotFound`. Bổ sung các trường hợp:

- `activeAccount=null` → SignInRequired.
- Note của A nhưng active B → AccessDenied.
- Note hợp lệ thuộc A và active A → Found.
- Dữ liệu repository lỗi phải là `Failed`, không bị chuyển thành null/NotFound.
- Route ID rỗng/sai định dạng → state lỗi route/NotFound theo policy thay vì crash.

Unit test nhanh, nhưng chưa chứng minh DAO SQL đúng hay Navigation đi đúng đường.

### 31.2. Integration Room: kiểm tra `WHERE accountId`

DAO nên query theo owner. Một schema hư cấu:

```kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "id"]
)
data class NotebookNoteRow(
    val accountId: String,
    val id: String,
    val title: String,
    val body: String
)

@Dao
interface NotebookNoteDao {
    @Upsert
    suspend fun upsert(row: NotebookNoteRow)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId AND id = :id
        LIMIT 1
        """
    )
    suspend fun find(
        accountId: String,
        id: String
    ): NotebookNoteRow?
}

@Database(
    entities = [NotebookNoteRow::class],
    version = 1,
    exportSchema = true
)
abstract class NotebookDb : RoomDatabase() {
    abstract fun dao(): NotebookNoteDao
}
```

`version=1` chỉ dành cho **database demo mới**, không phải hướng dẫn đặt lại version của app phát hành. Repository thật phải quản lý active account và auth boundary; DAO query owner không tự xác minh token.

### 31.3. Room instrumented test

```kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class NotebookNoteDaoTest {

    @Test
    fun deletedOrWrongAccountNoteIsMissing() =
        runBlocking {
            val context =
                ApplicationProvider
                    .getApplicationContext<Context>()

            val db = Room.inMemoryDatabaseBuilder(
                context, NotebookDb::class.java
            ).build()

            try {
                val dao = db.dao()
                dao.upsert(
                    NotebookNoteRow(
                        accountId = "user-a",
                        id = "note-a-101",
                        title = "Kế hoạch tuần",
                        body = "Nội dung"
                    )
                )

                assertEquals(
                    "Kế hoạch tuần",
                    dao.find(
                        "user-a", "note-a-101"
                    )?.title
                )

                assertNull(
                    dao.find(
                        "user-a", "note-a-404"
                    )
                )

                assertNull(
                    dao.find(
                        "user-b", "note-a-101"
                    )
                )
            } finally {
                db.close()
            }
        }
}
```

Test này có Room/SQL thật nên bắt được query lọc sai account hoặc mapping sai. Nó chưa kiểm tra notification `PendingIntent`, Activity lifecycle hay server. **In-memory DB cũng không chứng minh dữ liệu tồn tại qua process death**.

### 31.4. Compose component test cho NotFound

```kotlin
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.junit4.createComposeRule
import org.junit.Rule
import org.junit.Test

class NoteDetailContentTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun missingNoteShowsMessageInsteadOfCrash() {
        rule.setContent {
            NoteDetailContent(NoteLookup.NotFound)
        }

        rule.onNodeWithText(
            "Ghi chú không còn tồn tại"
        ).assertIsDisplayed()
    }
}
```

Đây là **UI component test**: kiểm tra render khi được cung cấp state NotFound. Nó chưa chứng minh ViewModel thật tạo đúng state từ Room null. Với app sử dụng Compose testing API phiên bản khác, chọn `createComposeRule`/test environment đúng release hiện hành.

### 31.5. E2E từ notification

Một test thiết bị/emulator cần:

1. Tạo note A404, cấp notification permission theo OS/target và thiết lập notification channel phù hợp.
2. Phát notification mang đúng note ID bằng code sản phẩm.
3. Xóa note từ Room.
4. Chạm notification qua cách test có quyền và hỗ trợ của OS.
5. Assert app không crash và hiện NotFound/đăng nhập theo policy.
6. Đổi account rồi thử token cũ; không đọc được note A.
7. Kiểm tra Back stack để không đi vào màn hình nội dung bị chặn.

**Không tự ghi PASS** nếu mới chạy Compose component test hoặc launch Activity bằng Intent giả mà chưa click notification thật.

### 31.6. Test Room migration nếu trace xuất phát từ nâng phiên bản

Tạo DB schema cũ bằng fixture/schema export rồi migrate lên mới. Assert dữ liệu note A1 còn. Test crash NPE và test migration là **hai nguyên nhân khác nhau** dù cùng làm app không mở được; không thay thế nhau.

## 32. Bảng lỗi → ranh giới test → bằng chứng

| Lỗi tìm được | Test gần nguyên nhân | Test tích hợp/E2E bổ sung |
| --- | --- | --- |
| `note!!` khi note null | Unit policy `toLookup` | Room + notification route NotFound. |
| Room blocking DAO từ main | Unit ViewModel coroutine mapping | Room/Activity performance test. |
| Migration 3→4 thiếu | Room migration test | Upgrade app trên thiết bị test. |
| SQL query thiếu owner | Room DAO integration | Logout A/login B/deep link. |
| Double-tap tạo duplicate | ViewModel deferred fake | Room uniqueness/E2E double-tap. |
| Coroutine cancellation bị nuốt | Coroutine unit test với `runTest` | Lifecycle/navigation integration. |
| Worker DI fail | WorkerFactory instrumented test | App cold start/background worker. |
| HTTP 503 bị coi là success | Unit sync policy | HTTP fake + Room pending. |
| Server ghi nhưng ACK mất | Idempotency policy | MockWebServer/Room/work retries. |
| Notification `PendingIntent` trùng | Logic noteId/action identity | Android E2E hai notifications. |
| BLE callback cũ phá connection mới | Pure reducer attempt ID test | BLE hardware integration. |
| R8 mapping sai version | Artifact/version check | Release-like crash retrace. |
| UI mất data qua process death | Repository/file-backed Room | App restart E2E. |
| ANR do blocking main | Threading unit/benchmark nếu phù hợp | ANR/device performance tracing. |

Không viết 20 E2E cho mọi biến thể dấu cách của title nếu unit validation đã phủ; nhưng không chỉ dùng unit khi bug nằm ở Room/Android platform.

## 33. Mẫu báo cáo điều tra crash có thể tái sử dụng

Một bản báo cáo giúp người khác kiểm tra thay vì tin kết luận suông.

```text
INCIDENT_ID: NOTE-CRASH-001
STATUS: INVESTIGATING | ROOT_CAUSE_CONFIRMED | FIXED | VERIFIED

Symptom:
  App closes when old notification opens deleted note.

Observed:
  java.lang.NullPointerException
  NoteDetailScreen.kt:42; process com.example.notebook
  Build variant/versionCode: [fill from real report]

Environment:
  Device / API / app version / account state: [fill]
  Network / local database version: [fill]

Reproduction:
  1) Create note-a-404 for user-a.
  2) Create notification for note-a-404.
  3) Delete note-a-404 from test Room DB.
  4) Open old notification.

Hypothesis:
  Repository returns null; UI uses !! without NotFound state.

Evidence supporting:
  [code path, query result, trace, log/recording reference]

Evidence contradicting / uncertainty:
  [not yet checked]

Root cause:
  [state invariant / missing contract and data race]

Patch:
  [repository owner-scoped lookup + UI NotFound + safe route]

Regression tests:
  JVM policy: [PASS/FAIL/NOT RUN]
  Room DAO: [PASS/FAIL/NOT RUN]
  Compose UI: [PASS/FAIL/NOT RUN]
  Notification E2E: [PASS/FAIL/NOT RUN]

Release verification:
  [commit, variant, versionCode, crash trend window]

Security/privacy:
  No raw tokens, note bodies or account identifiers in reports.
```

**Các trường trong ngoặc là chỗ học viên phải điền**, không phải kết quả đã được xác minh. Nếu chưa chạy, giữ `NOT RUN`. Không lấy “source nhìn đúng” làm kết quả test.

### 33.1. Viết root cause đủ cụ thể

Kém:

> “Do Android và lỗi null.”

Tốt hơn:

> “Khi một notification cũ mở ghi chú đã xóa, DAO trả null đúng contract. `NoteDetailContent` không có trạng thái NotFound và gọi `note!!` ở dòng 42, ném NullPointerException trên main. Đã bổ sung state model, data access theo account và regression tests cho deleted note/old notification.”

### 33.2. Ghi rõ điều chưa chứng minh

Nếu mới có unit + Room tests, báo “not yet tested on Android notification host”. Nếu đã test Android API 35 emulator nhưng chưa test API 30/OEM launcher, không nói “đã bảo đảm mọi thiết bị”.

## 34. Ma trận 36 tình huống luyện phân tích stack trace

**Mỗi ca độc lập**, trừ khi bản thân dòng đó mô tả chuỗi nhiều bước. Ghi nhận dấu hiệu, nguyên nhân khả dĩ, nơi kiểm chứng và một hành vi sau sửa. Những nguyên nhân trong bảng là **giả thuyết hướng dẫn**, chưa thay thế chứng cứ thực.

| Mã | Dấu hiệu/trace | Giả thuyết đầu tiên cần kiểm chứng | Test ưu tiên |
| --- | --- | --- | --- |
| **CR-01** | `NullPointerException` ở `note!!.title` | Note query trả null hợp lệ. | Unit + Room NotFound. |
| **CR-02** | NPE ngay sau notification cũ | Note bị xóa sau phát notification. | Android E2E old notification. |
| **CR-03** | NPE sau logout | Cache của A được dùng khi session null. | Unit auth + E2E A→B. |
| **CR-04** | NPE chỉ khi offline | UI giả định remote result có sẵn. | Fake network + Room offline test. |
| **CR-05** | `IndexOutOfBoundsException` ở item list | Index stale sau Flow cập nhật. | Unit list reducer + UI click. |
| **CR-06** | `ClassCastException` route arg | SavedState/Navigation type không khớp. | Navigation integration. |
| **CR-07** | `IllegalArgumentException` invalid UUID | Parse input thiếu validation. | Unit bad input/route. |
| **CR-08** | Activity wrapper + `Caused by` ở DI | App container/session init fail. | Startup/instrumented. |
| **CR-09** | Room `Cannot access database on main` | Synchronous DAO trong UI. | ViewModel/Room + device. |
| **CR-10** | Room missing migration 3→4 | Chưa có migration path. | MigrationTestHelper. |
| **CR-11** | Room schema validation mismatch | SQL/schema mới không đúng expected. | Migration schema test. |
| **CR-12** | SQLite unique constraint | Insert trùng hoặc key generation sai. | Room conflict + double-tap. |
| **CR-13** | SQLite foreign key constraint | Thứ tự transaction/owner relation sai. | Room integration. |
| **CR-14** | `NoSuchElementException` from `first()` | List/Flow chưa có phần tử. | Unit empty state/Flow. |
| **CR-15** | Coroutine `invokeSuspend` NPE | Logic sau suspend giả định dữ liệu có. | Unit ViewModel + deferred fake. |
| **CR-16** | Cancellation bị log như crash | Phân biệt cancellation hợp lệ. | Coroutine lifecycle test. |
| **CR-17** | Worker cannot instantiate | WorkerFactory/DI sai. | WorkerFactory instrumented. |
| **CR-18** | Worker luôn retry sau fatal programming bug | Phân loại lỗi sai. | Worker implementation test. |
| **CR-19** | HTTP parse JSON `Expected OBJECT...` | DTO/API contract mismatch. | MockWebServer/parser integration. |
| **CR-20** | HTTP IOException sau POST | Kết quả remote chưa rõ (ambiguous). | Outbox/idempotency integration. |
| **CR-21** | HTTP 401 bị retry vô hạn | Auth policy sai. | Sync unit + worker test. |
| **CR-22** | `SecurityException` BLE scan | Runtime permission/OS mismatch. | Android permission matrix. |
| **CR-23** | Permission FileProvider URI revoked | Grant lifetime/scope sai. | Cross-app instrumented. |
| **CR-24** | Compose runtime frames với app reducer throw | UI state invariant sai. | Pure reducer + Compose UI. |
| **CR-25** | Compose click bị gọi liên tục | Side effect nằm trong composition. | Compose recomposition test. |
| **CR-26** | Fragment `requireView` after destroy | Callback không gắn view lifecycle. | Fragment lifecycle test. |
| **CR-27** | Process restart mất bản nháp | Chỉ lưu RAM, không Room/DataStore. | Persistence E2E. |
| **CR-28** | `OutOfMemoryError` khi mở ảnh note | Bitmap/attachment quá lớn/leak. | Memory profiling + device. |
| **CR-29** | `Fatal signal 11` trong `.so` | Native pointer/race. | Tombstone + symbols. |
| **CR-30** | ANR main waiting lock | Deadlock/lock contention. | Thread dump/Perfetto. |
| **CR-31** | ANR main performing disk I/O | Blocking operation. | Device performance tracing. |
| **CR-32** | Release trace chỉ có `a.b.c` | Cần mapping đúng release. | R8 retrace. |
| **CR-33** | Crash chỉ ở một ABI/OEM | Native/device-specific behavior. | Device matrix. |
| **CR-34** | Crash tăng từ versionCode mới | Regression release/SDK change. | Version comparison + bisect. |
| **CR-35** | Crash report chỉ có screenshot | Thiếu exception chain/build context. | Thu full trace/metadata. |
| **CR-36** | Test QA chưa chạy nhưng báo PASS | Quy trình bằng chứng sai. | Báo NOT RUN + lý do. |

### 34.1. Khi nào cần nhiều tầng test?

Ví dụ CR-02 cần **unit** để kiểm NotFound state, **Room integration** để biết DAO null đúng, **Android E2E** để kiểm notification ID/back stack. Ba test khác nhau bảo vệ ba đường lỗi, không phải lặp cùng một assertion vô nghĩa.

### 34.2. Chỉ “không crash” chưa đủ

Nếu UI mở nhầm note `note-a-101` khi người dùng chạm notification của `note-a-404`, ứng dụng không crash nhưng **vẫn sai nghiêm trọng**. Test phải khẳng định đúng note ID/account/NotFound, không chỉ sự sống của process.

## 35. Bài thực hành: ba stack traces, ba nguyên nhân khác nhau

**Đề bài:** Với mỗi trace dưới đây, hãy phân biệt triệu chứng và nguyên nhân khả dĩ. Không sửa chỉ bằng cách bắt mọi exception. Dùng fixture `com.example.notebook` và tài khoản A/B của bài.

### 35.1. Trace A — Mở note từ notification cũ

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 30101
java.lang.NullPointerException
    at com.example.notebook.ui.NoteDetailScreenKt.titleFor(
        NoteDetailScreen.kt:42
    )
    at com.example.notebook.ui.NoteDetailScreenKt.NoteDetailContent(
        NoteDetailScreen.kt:87
    )
    at androidx.compose.runtime.ComposerImpl.composeContent(...)
```

Bổ sung dữ kiện:

- Note ID trong notification: `note-a-404`.
- Note đã được xóa khỏi Room trước khi notification được chạm.
- Account active là `user-a`.
- Mã ở dòng 42: `return note!!.title`.
- Repository query theo account trả `null`.

**Nhiệm vụ:** Chỉ ra loại exception, frame app, bất biến bị phá, bản sửa và hai regression tests ở hai cấp khác nhau.

### 35.2. Trace B — Nâng app từ database version 3 lên 4

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 30102
java.lang.RuntimeException: Unable to create application
    at android.app.ActivityThread.handleBindApplication(...)
Caused by: java.lang.IllegalStateException:
  A migration from 3 to 4 was required but not found.
    at androidx.room.RoomOpenHelper.onUpgrade(...)
    at com.example.notebook.data.NotebookDatabaseFactory.open(
        NotebookDatabaseFactory.kt:52
    )
    ... 8 more
```

Bổ sung dữ kiện:

- Cài mới version 4 trên thiết bị trắng **không crash**.
- Thiết bị có DB version 3 chứa `note-a-101`, `pendingSync=true`.
- App version 4 khai báo Room schema 4 nhưng chưa đăng ký migration `3 → 4`.
- Không có backup dữ liệu note chưa đồng bộ lên server.

**Nhiệm vụ:** Chỉ ra `Caused by` có ý nghĩa, vì sao chỉ cài mới không tái hiện, một hướng sửa không làm mất dữ liệu và một integration test cần chạy.

### 35.3. Trace C — Room query sai thread

```text
FATAL EXCEPTION: main
Process: com.example.notebook, PID: 30103
java.lang.IllegalStateException:
  Cannot access database on the main thread since it may
  potentially lock the UI for a long period of time.
    at androidx.room.RoomDatabase.assertNotMainThread(...)
    at com.example.notebook.data.NoteDao_Impl.getByIdBlocking(...)
    at com.example.notebook.ui.NoteDetailViewModel.open(
        NoteDetailViewModel.kt:66
    )
```

Bổ sung dữ kiện:

- User bấm vào một note hợp lệ.
- ViewModel gọi `dao.getByIdBlocking(id)` trực tiếp trong callback UI.
- DAO truy vấn được bản ghi trong môi trường background test.
- Màn hình chưa có state Loading.

**Nhiệm vụ:** Chỉ ra root cause, nêu vì sao `allowMainThreadQueries()` không phải fix phù hợp, đề xuất API/flow chuẩn và regression test.

### 35.4. Phiếu làm bài

| Câu hỏi | Trace A | Trace B | Trace C |
| --- | --- | --- | --- |
| Exception ngoài cùng | [Điền] | [Điền] | [Điền] |
| `Caused by` hữu ích nhất | [Điền] | [Điền] | [Điền] |
| Frame app cần xem trước | [Điền] | [Điền] | [Điền] |
| Nguyên nhân gốc giả thuyết | [Điền] | [Điền] | [Điền] |
| Dữ kiện nào còn cần xác minh? | [Điền] | [Điền] | [Điền] |
| Sửa ở tầng nào? | [Điền] | [Điền] | [Điền] |
| Unit/Room test | [Điền] | [Điền] | [Điền] |
| Android E2E/upgrade test | [Điền] | [Điền] | [Điền] |
| Sai lầm cần tránh | [Điền] | [Điền] | [Điền] |

### 35.5. Các thao tác học viên phải thực hiện

1. Vẽ mũi tên từ action người dùng đến frame app trong mỗi trace.
2. Nêu rõ **nơi exception được throw** và **điều kiện từ trước khiến nó xảy ra**.
3. Viết một root-cause statement một hoặc hai câu có thể kiểm chứng.
4. Viết patch Kotlin/Room logic ở phạm vi phù hợp.
5. Tạo ít nhất một test **phải FAIL trên bản lỗi**.
6. Có ít nhất một test theo ranh giới Android/Room thật, không chỉ mock.
7. Ghi bằng chứng test đã chạy và các ca chưa chạy.
8. Trả lời câu hỏi: nếu thêm `try/catch(Exception) {}` tại UI, lỗi nghiệp vụ nào vẫn còn?

## 36. Lời giải tự đối chiếu bài thực hành

### 36.1. Trace A

- **Exception:** `NullPointerException` trên main.
- **Frame quan trọng:** `titleFor`, `NoteDetailScreen.kt:42`.
- **Nguyên nhân:** notification cũ giữ note ID không tồn tại, query trả null hợp lệ, UI dùng `!!`.
- **Sửa:** chuyển màn hình sang `NoteLookup.NotFound`, thêm session/owner policy, không mở note khác.
- **Unit test:** `toLookup(null,"user-a") == NotFound`.
- **Integration:** Room query note bị xóa trả null, account B không thấy A.
- **E2E:** user chạm notification cũ, app hiển thị thông báo không tìm thấy thay vì crash.
- **Sai lầm:** “Nếu null thì mở ghi chú đầu tiên” có thể làm lộ/sai dữ liệu.

### 36.2. Trace B

- **Wrapper:** `RuntimeException: Unable to create application`.
- **Cause cần xem:** `IllegalStateException` thiếu migration 3→4.
- **Frame app:** `NotebookDatabaseFactory.kt:52`, nơi xây DB.
- **Nguyên nhân:** app đã nâng schema 4 nhưng thiếu đường migration từ dữ liệu version 3.
- **Sửa:** bổ sung migration/auto migration hợp lệ và schema export/test; bảo toàn note + `pendingSync`.
- **Integration:** migration test tạo DB 3 chứa note A1, migrate lên 4, assert schema và record.
- **E2E:** upgrade APK từ phiên bản cũ có dữ liệu local trên thiết bị thử.
- **Sai lầm:** destructive migration xóa note chưa sync chỉ để tránh crash.

### 36.3. Trace C

- **Exception:** `IllegalStateException` do Room cấm blocking query trên main.
- **Frame app:** `NoteDetailViewModel.open` ở dòng 66.
- **Nguyên nhân:** callback UI gọi blocking DAO đồng bộ.
- **Sửa:** `suspend fun getById(accountId,id)` hoặc `Flow`, gọi từ `viewModelScope.launch`, expose Loading/Ready/NotFound/Error.
- **Unit:** fake repository chậm rồi emit state, không block callback UI.
- **Integration:** Room DAO thật trả đúng note/account trên instrumented test.
- **Device:** mở note khi DB có tải, đo/quan sát main thread nếu nghi có ANR.
- **Sai lầm:** `allowMainThreadQueries()` hoặc `runBlocking` trên main.

### 36.4. Những điều chưa được chứng minh chỉ từ đề bài

Vì các trace/dữ kiện được **cung cấp như fixture**, lời giải có thể khẳng định chuỗi nguyên nhân **trong phạm vi bài**. Khi xử lý incident thật, còn phải xác minh app build, version, mã thật, concurrency, device, test thực tế và crash trend sau phát hành.

## 37. Câu hỏi tự kiểm tra

1. Stack trace cho biết những thông tin cơ bản nào?
2. `FATAL EXCEPTION: main` khác ANR như thế nào?
3. `Process: ... PID: ...` giúp phân biệt điều gì?
4. Frame nào thường gần nơi exception được throw?
5. Vì sao không luôn chọn “dòng app đầu tiên” rồi kết luận root cause?
6. `Caused by` biểu diễn gì?
7. `... 12 more` có nghĩa còn 12 exception khác không?
8. `Suppressed` thường biểu thị gì?
9. Vì sao phải dùng source của đúng build?
10. Khi code đã đổi, line 42 hiện tại có chắc là line 42 của crash report không?
11. `is:crash` và `is:stacktrace` trong Logcat dùng làm gì?
12. `level:ERROR` có đồng nghĩa `FATAL EXCEPTION` không?
13. Vì sao không chạy `adb logcat -c` trước khi lưu evidence?
14. Khi trace có `androidx.compose`, có chắc framework Compose bị lỗi không?
15. Khi `note!!.title` crash, cần hỏi note lấy từ đâu?
16. Ghi chú bị xóa nhưng notification cũ còn, UI nên xử lý thế nào?
17. Vì sao không đặt note ID mặc định khi route thiếu ID?
18. Vì sao UI NotFound chưa đủ thay authorization ở repository?
19. Room nói “Cannot access database on main thread” thì không nên sửa bằng gì?
20. Khi nào cần migration test với DB phiên bản cũ?
21. Vì sao test cài mới không phát hiện thiếu migration?
22. SQLite unique constraint failed có nhất thiết là lỗi constraint không?
23. Vì sao cần phân biệt double-tap và retry duplicate?
24. `invokeSuspend` là dấu vết của cấu trúc nào?
25. `CancellationException` có nên bị nuốt bởi catch-all không?
26. Khi WorkManager retry, điều gì khác với process crash?
27. Một HTTP 503 đã có response khác một EOF ở điểm nào?
28. Một `IOException` sau POST chứng minh server đã rollback không?
29. Vì sao không log raw token/note body trong crash analytics?
30. Native `SIGSEGV` nên xem loại báo cáo nào?
31. ANR không có Java uncaught exception thì cần gì?
32. R8 obfuscation có thể biến tên class thành gì?
33. `mapping.txt` dùng lại cho mọi release được không?
34. `retrace` cần những artifact nào?
35. Vì sao số issue của Crashlytics và Android vitals có thể khác nhau?
36. Một crash hiếm gây mất note có thể ưu tiên hơn crash UI nhiều lần không?
37. “Bug đã sửa” nên có những bằng chứng nào?
38. Vì sao test “không crash” chưa chứng minh app mở đúng note?
39. Làm thế nào tái hiện race mà không dùng `Thread.sleep` ngẫu nhiên?
40. Nếu chưa chạy notification E2E, báo cáo trạng thái thế nào?

### 37.1. Đáp án gợi ý

1. Exception type/message, thread/process, các hàm đã gọi, file/line.
2. Fatal uncaught exception vs tình trạng app không phản hồi kịp.
3. Tiến trình hiện tại và lần restart; worker/process khác.
4. Các frame trên cùng trong stack của exception liên quan.
5. Có wrapping, rethrow, coroutine frames và data trigger trước đó.
6. Một exception gốc bị exception khác wrap.
7. Không, là số frame bị rút gọn vì trùng với parent.
8. Lỗi phụ trong cleanup/resources.
9. Mapping/line numbers theo build cụ thể.
10. Không, mã nguồn có thể đổi.
11. Lọc crash event và stacktrace-like logs.
12. Không, có nhiều error logs không fatal.
13. Có thể xóa bằng chứng.
14. Không; Compose có thể đang gọi code app bị lỗi.
15. Route ID, Room query, account, lifecycle và state.
16. NotFound/sign-in/denied theo policy, không dereference null.
17. Có thể mở nhầm hoặc lộ dữ liệu.
18. UI không phải data access boundary.
19. `allowMainThreadQueries()` hoặc `runBlocking` trên main.
20. Khi đổi schema và cần bảo toàn data qua nâng cấp.
21. Cài mới không có old schema để migrate.
22. Không; có thể là lỗi ID/retry/double-tap hoặc transaction.
23. Hai cơ chế gây duplicate khác nhau, cần chặn đúng nguyên nhân.
24. Suspend lambda/coroutine state machine do compiler sinh.
25. Không; thường rethrow để giữ structured cancellation.
26. Worker có Result/retry/scheduler policy, không mặc định là fatal.
27. HTTP 503 có status; EOF có thể không có ACK.
28. Không, server có thể đã commit.
29. Bảo vệ privacy/security và tránh rò dữ liệu người dùng.
30. Tombstone/native backtrace + symbols đúng build.
31. Thread dump/ANR report/Perfetto và điều kiện timing.
32. Tên rút gọn kiểu `a.b.c`.
33. Không; phải match đúng version/variant/build.
34. Stack trace obfuscated và `mapping.txt` phù hợp.
35. Khác nguồn thu thập, thời điểm init, phạm vi/consent.
36. Có, do severity/data loss/privacy.
37. Root cause có chứng cứ, patch, regression tests, device/release verification.
38. Có thể không crash nhưng điều hướng sai note/account.
39. Controlled fake, deferred response, test dispatcher/clock.
40. **NOT RUN** kèm lý do và giới hạn bằng chứng.

## 38. Tổng kết và tài liệu tham khảo

- **Đọc toàn bộ stack trace:** exception type/message, process/thread, `Caused by`, `Suppressed` và frames app/framework.
- **Điểm throw không phải lúc nào cũng là nguyên nhân gốc.** Phải lần theo input, trạng thái và sự kiện trước crash.
- **Kết luận bằng bất biến bị vi phạm:** null do notification cũ, blocking DAO trên main, migration thiếu, account khác hoặc callback đến muộn.
- **Đừng che lỗi bằng catch-all hay xóa DB.** Biến lỗi dự đoán được thành UI/data states và giữ nguyên dữ liệu người dùng.
- **Đúng ranh giới test:** unit logic, Room/HTTP/WorkManager integration, Compose UI và Android E2E.
- **Không đánh đồng crash với ANR/native/Worker retry.** Mỗi loại cần evidence và công cụ phù hợp.
- **Release crash cần mapping đúng build**, telemetry an toàn và đối chiếu version.
- **Không log thông tin nhạy cảm** chỉ để debug. Breadcrumb tối thiểu, được redaction và có thời hạn lưu.
- **Sửa root cause phải đi kèm regression test** từng fail trên bản lỗi, cùng xác minh hành trình thực tế nếu cần.
- **Báo PASS/FAIL/NOT RUN dựa trên bằng chứng**, không tuyên bố đã chạy khi mới có mã mẫu.

### Nguồn chính thức để học và đối chiếu

- [Android Developers — Analyze a stack trace](https://developer.android.com/studio/debug/stacktraces).
- [Android Developers — View logs with Logcat](https://developer.android.com/studio/debug/logcat).
- [Android Developers — Debug your app](https://developer.android.com/studio/debug).
- [Android Developers — App Quality Insights: Crashlytics and Android vitals](https://developer.android.com/studio/debug/app-quality-insights).
- [Android Developers — R8 retrace](https://developer.android.com/tools/retrace).
- [Android Developers — Troubleshoot app optimization](https://developer.android.com/topic/performance/app-optimization/troubleshoot-the-optimization).
- [Android Developers — App startup and ANRs](https://developer.android.com/topic/performance/vitals/anr).
- [Android Developers — Diagnose native crashes](https://source.android.com/docs/core/tests/debug).
- [Android Developers — Room](https://developer.android.com/training/data-storage/room).
- [Android Developers — Migrate Room databases](https://developer.android.com/training/data-storage/room/migrating-db-versions).
- [Android Developers — Test and debug Room databases](https://developer.android.com/training/data-storage/room/testing-db).
- [Android Developers — ViewModel and state holders](https://developer.android.com/topic/architecture/ui-layer/stateholders).
- [Android Developers — Kotlin coroutines on Android](https://developer.android.com/kotlin/coroutines).
- [Android Developers — Test Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test).
- [Android Developers — Testing Jetpack Compose](https://developer.android.com/develop/ui/compose/testing).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
- [Android Developers — Test Android apps](https://developer.android.com/training/testing).

> **Lưu ý về tính chất tài liệu:** Các trace, class và đường dẫn file trong bài là ví dụ sư phạm được xây dựng để minh họa cách suy luận. Một stack trace thật phải được kiểm tra với đúng APK/AAB, source, mapping và các dữ kiện runtime trước khi đưa ra kết luận chắc chắn.
