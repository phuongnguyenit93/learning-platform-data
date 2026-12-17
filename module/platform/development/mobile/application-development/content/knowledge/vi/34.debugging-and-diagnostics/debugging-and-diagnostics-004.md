# Chẩn đoán crash, exception và lỗi không phản hồi

## Bối cảnh, mục tiêu và nguyên tắc chẩn đoán

Ứng dụng **Kho Di Động** trên Android và iOS cho phép nhân viên quét sản phẩm, chụp ảnh, lưu phiếu ngoại tuyến, đồng bộ dữ liệu khi có mạng và chuyển giữa nhiều tài khoản. Sau một bản phát hành, người dùng phản ánh ba hiện tượng tưởng như giống nhau: **ứng dụng tự đóng** khi mở phiếu cũ, **màn hình đứng yên** khi tải hàng nghìn sản phẩm, và **thao tác Lưu báo lỗi nhưng ứng dụng vẫn chạy**. Một số trường hợp app biến mất khỏi nền vì hệ điều hành thu hồi bộ nhớ, không có stack trace crash thông thường.

Bài thuộc chương **Gỡ lỗi và chẩn đoán** của module **MOBILE_APPLICATION_DEVELOPMENT**, nơi học cách thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, đồng thời có cơ sở đánh giá giải pháp đa nền tảng. Đề bài trực tiếp là **“Chẩn đoán crash, exception và lỗi không phản hồi”**; không có ghi chú đặc biệt bổ sung. Ví dụ, con số và trace dưới đây là **dữ kiện học tập**; tên API, công cụ và khả năng thu thập dữ liệu cần kiểm theo OS/toolchain đang dùng.

Sau bài học, bạn có thể:

1. Phân biệt **crash do exception không được xử lý**, **lỗi nghiệp vụ được xử lý**, **native crash**, **Android ANR**, **iOS hang/watchdog termination**, **OOM/jetsam**, **OS process death** và **network timeout**.
2. Thu thập **evidence có ngữ cảnh**: app version/build, device/OS, stack, thread state, event timeline, network state, lifecycle, release và tỷ lệ ảnh hưởng, mà không làm lộ bí mật/PII.
3. Đọc stack trace Android Java/Kotlin và native tombstone; phân tích Android ANR qua main thread, binder, lock, disk I/O, thread pools và traces.
4. Symbolicate iOS crash report bằng đúng **dSYM, UUID, architecture, binary version**; hiểu các trường exception/termination và dùng Instruments/MetricKit.
5. Tách nguyên nhân **UI thread/actor bị chặn** với công việc nền bị treo, OS scheduler chậm hoặc request trả lỗi.
6. Ưu tiên sự cố theo **mức độ nghiêm trọng, tần suất, lượng người ảnh hưởng, release regression và khả năng mất/lộ dữ liệu**, không chỉ theo số lượng logs.
7. Viết regression tests ở **tầng phù hợp**, thiết kế runbook debug, kiểm chứng fix bằng canary/monitoring và bảo vệ khả năng rollback.

**Nguyên tắc trung tâm:** trước khi sửa code, xác định **điều gì thật sự đã xảy ra** và **bằng chứng nào phân biệt được các giả thuyết**. Cùng một lời báo “app treo” có thể là UI main thread bị block, network spinner không có timeout, deadlock, hệ điều hành đang hiển thị permission dialog, hoặc một crash/restart nhanh.

## 1. Bản đồ các triệu chứng: không gộp mọi lỗi thành crash

### 1.1. So sánh theo cơ chế

| Triệu chứng / sự kiện | Cơ chế thường gặp | Điều có thể quan sát | Hướng thu thập đầu tiên |
|---|---|---|---|
| **Android Java/Kotlin crash** | Uncaught exception trên thread | Process bị kết thúc, FATAL EXCEPTION | Crash buffer/logcat, stack đã giải rối |
| **Android native crash** | SIGSEGV/SIGABRT, lỗi JNI/NDK/C++ | Tombstone/backtrace native | Tombstone/bugreport/NDK symbols |
| **Android ANR** | Main thread hoặc thành phần quan trọng không đáp ứng trong giới hạn hệ thống | Dialog “isn't responding” hoặc background ANR report | Android vitals, ApplicationExitInfo, ANR traces, Perfetto |
| **iOS crash** | Trap, fatalError, NSException, native memory access | Crash .ips/report, process terminate | Xcode Organizer, device crash log, symbolication |
| **iOS hang** | UI main thread không xử lý sự kiện đủ nhanh | Frame đứng, input không phản hồi, có thể không crash ngay | Instruments Hangs/Time Profiler, MetricKit hang diagnostics khi có |
| **iOS watchdog termination** | App không hoàn thành một nghĩa vụ lifecycle/launch trong hạn OS | Termination reason/watchdog code trong crash report | Crash report/launch timeline/system state |
| **OOM / jetsam / memory pressure** | Tiến trình vượt memory budget hoặc bị OS thu hồi | App bị kết thúc, có thể không có exception stack | Memory metrics, OS exit reason, jetsam reports |
| **Handled exception/error** | Repository/coroutine/Swift async trả lỗi và UI xử lý | Error banner, app còn sống | Application logs, error taxonomy, retry/UX |
| **Network timeout/failed request** | Backend/network không phản hồi hoặc lỗi | Spinner kéo dài, offline fallback | Network trace + timeout policy |
| **Bình thường process death** | OS kết thúc process nền để thu hồi tài nguyên | Khi quay lại app phải phục hồi state | Lifecycle/restore tests; không tự coi là crash |

Một sự kiện có thể thuộc **nhiều nhóm**: main thread bị chặn gây ANR rồi OS/app bị terminate; memory leak gây memory pressure, jank, sau đó OOM; native library gây crash trong camera workflow. Chẩn đoán theo **chuỗi thời gian**, không ép mỗi event vào một nhãn duy nhất khi bằng chứng cho thấy quan hệ nhân quả.

### 1.2. Exception không đồng nghĩa crash

- Kotlin `try/catch` có thể bắt lỗi parse JSON rồi hiển thị “Không tải được phiếu”.
- Swift `do/try/catch` xử lý `DecodingError` không làm process chết.
- Uncaught exception trên Android app thread thường khiến process terminate.
- Swift `fatalError()` / trap, hoặc Objective-C exception không được xử lý có thể gây crash.
- Một error được log ở mức `ERROR` có thể **đã được xử lý**; một warning lặp vô hạn lại có thể gây tắc UI.

Đừng dùng **số dòng ERROR trong logcat** để tính crash-free rate. Một crash/exit phải được xác định bằng evidence từ runtime/OS hoặc hệ thống thu crash tương ứng.

### 1.3. Android ANR là gì?

**ANR (Application Not Responding)** xảy ra khi Android xác định một thao tác/thành phần của ứng dụng không phản hồi trong thời hạn quy định, ví dụ **input dispatching** bị chặn do main thread không xử lý sự kiện; các loại ANR khác liên quan đến broadcast, service, content provider hoặc công việc khác có timeout riêng. Hạn thường được trích dẫn cho input dispatching là **khoảng 5 giây trong một số điều kiện**, nhưng **không dùng 5 giây như định nghĩa cho mọi ANR hoặc mọi phiên bản Android**.

Quan trọng:

1. Một khung hình **jank** 200 ms không tự là ANR, nhưng nếu lặp liên tục có thể khiến app khó sử dụng.
2. **Main thread blocked** là nguyên nhân phổ biến, không phải nguyên nhân duy nhất: lock contention, binder/IPC, thread starvation, I/O hoặc dependency chờ chéo đều có thể góp phần.
3. Không nhất thiết người dùng luôn thấy dialog ANR; loại ANR, trạng thái foreground/background và OS/device ảnh hưởng cách hệ thống báo cáo.
4. Android vitals/Play Console có thể phân loại ANR theo phiên bản và device, trong khi test cục bộ sử dụng logcat/bugreport/traces.

### 1.4. iOS không có cùng cơ chế dialog ANR

iOS không hiển thị **Android ANR dialog**. Ứng dụng có thể bị **hang** vì main thread blocked; nếu vượt giới hạn lifecycle/launch/response mà OS đặt ra, có thể bị **watchdog termination**. Một số trường hợp app bị **jetsam** vì áp lực bộ nhớ, có thể không có exception stack “fatal error”. Hãy tra **Exception Type, Termination Reason, binary images, thread backtraces và thời điểm sự cố** trong crash report, thay vì tìm chuỗi “ANR” trên iOS.

**Không hardcode thời gian watchdog** từ một ví dụ: ngưỡng có thể phụ thuộc app state, OS, điều kiện system và loại nghĩa vụ. MetricKit và Instruments giúp quan sát hangs/diagnostics nhưng không bảo đảm mỗi lần UI đứng đều sinh một report ngay lập tức.

### 1.5. Đường đi của một báo cáo lỗi

```mermaid
flowchart TD
    R["User report / crash dashboard / device lab"] --> C{"App exited or still running?"}
    C -->|"Exited"| E["Collect crash/exit reason, stacks, symbols"]
    C -->|"Still running"| H["Capture threads, UI responsiveness, timeline"]
    E --> K{"Exception/native/watchdog/OOM/OS kill?"}
    H --> J{"Main-thread block / long async wait / UI state?"}
    K --> N["Create reproducible hypothesis"]
    J --> N
    N --> X["Controlled reproduction + logs/traces"]
    X --> T{"Root cause supported?"}
    T -->|"No"| N
    T -->|"Yes"| F["Minimal fix + regression test"]
    F --> V["Staging/device verification + canary/metrics"]
    V --> D["Close incident with evidence and prevention"]
```

### 1.6. Nhầm lẫn thường thấy trong support ticket

| Người dùng mô tả | Chưa thể kết luận | Câu hỏi/bằng chứng hữu ích |
|---|---|---|
| “Mở app là thoát” | Crash hay OS kill? | Startup crash log, exit reason, version |
| “Bấm Lưu rồi treo” | ANR, deadlock, network wait hay nút disabled? | Main-thread traces, spinner state, request timeline |
| “App tự reset khi quay lại” | Process death hoặc lỗi restore? | Background exit reason, saved state, DB |
| “Ảnh chụp khiến app sập” | Native memory, camera permission, bitmap OOM? | Native traces, device model, memory history |
| “Chỉ xảy ra sau nâng cấp” | Migration, binary mismatch, OS behavior? | Upgrade path, old DB fixture, build/version |
| “Chỉ Android 1 hãng” | OEM-specific background/power/hardware? | Device/OS cluster, reproducible device |
| “Chỉ iOS khi restore purchase” | StoreKit error, Swift trap, network? | Symbolicated crash, transaction state, lifecycle |

**Không đổ lỗi cho người dùng/thiết bị khi chưa có bằng chứng.** Một phản hồi hỗ trợ tốt xin thời điểm, phiên bản app, bước tái hiện và mã chẩn đoán không chứa bí mật; không yêu cầu người dùng gửi token, mật khẩu hoặc dữ liệu cá nhân không cần thiết.

## 2. Thu thập chứng cứ trước khi làm biến mất lỗi

### 2.1. Mẫu hồ sơ sự cố có thể so sánh

```text
Incident ID: MOB-CR-042
First seen (UTC): 2027-02-03T08:15:00Z
Platform: Android / iOS
App version: 4.2.1
Build number / commit: 4217 / abcdef12
Release channel: production-canary
Device/OS: platform model + exact OS build
Foreground/background: foreground
Account: pseudonymous tenant/account key (no PII)
Screen / operation: IncomingReceipt / save-form
Correlation ID: trace_4f… (not auth token)
Crash/ANR/exception/hang category: evidence-backed
Top meaningful frames / involved threads: recorded
Network state / request ID: recorded safely
Recent changes / feature flags: recorded
Reproduction: known / intermittent / unknown
Severity + owner + mitigation: filled
```

**Không log** email, số điện thoại, access/refresh token, payment purchase token, full barcode/PDF/ảnh khách hàng, GPS chi tiết, nội dung phiếu nhạy cảm. Hash/pseudonym cũng có thể là dữ liệu cá nhân tùy ngữ cảnh; phải tuân thủ chính sách lưu trữ/retention/consent của sản phẩm.

### 2.2. Thứ tự lấy evidence

1. **Xác nhận triệu chứng:** crash thật, ANR/hang, process death, handled exception hay network error?
2. **Giữ artifact gốc:** crash report/ANR trace/tombstone, phiên bản binary + mapping/dSYM, thời điểm UTC, device/OS.
3. **Giữ timeline:** 5–30 giây trước sự cố có login/logout, request, DB migration, permission, background transition, feature flag nào? Con số cửa sổ là gợi ý, không bắt buộc.
4. **Group đúng chữ ký lỗi:** top application frames đã symbolicate, exception type, process/OS, app build, causal events; không group chỉ bằng dòng lỗi chung.
5. **Tạo giả thuyết có thể bác bỏ:** “main thread chờ mutex do worker giữ lock” khác “backend chậm”.
6. **Reproduce có kiểm soát:** fixture, emulator/simulator, thiết bị thực hoặc staging, không dùng production account làm vật thí nghiệm.
7. **Sửa ít nhất có thể, thêm regression test** ở nguyên nhân gốc; xác minh qua CI, device và rollout.

Nếu gặp **crash loop khi mở app**, ưu tiên giảm tác động/rollback/disable feature flag an toàn trước khi thu đủ mọi trace. Không sửa bằng cách xóa DB của người dùng mà chưa hiểu liệu dữ liệu offline/outbox có thể mất vĩnh viễn.

### 2.3. Tách signal và noise

Traces có thể hàng nghìn frames; chọn thông tin:

- Exception type, message, app frame đầu tiên có ý nghĩa.
- Causal chain: `Caused by` trên Android, nested exceptions, iOS thread triggered/termination reason.
- Threads cạnh tranh: main thread chờ lock do worker nào giữ?
- Lúc xảy ra: startup, giao diện, background, migration, network, photo decode.
- Tần suất theo **build** và tỷ lệ trên **users/sessions/executions** định nghĩa rõ.

Log “SocketTimeoutException” cạnh thời điểm crash không đủ chứng minh network timeout **gây** crash; cần liên kết call chain, uncaught propagation, UI state hoặc retry behavior.

### 2.4. Dữ liệu từ người dùng phải được bảo vệ

Crash reports có thể chứa **stack, tên class, URL paths, breadcrumbs, user identifiers và ảnh chụp**; đôi khi chứa đoạn dữ liệu do developer vô tình log. Trước khi upload:

1. Redact tokens/headers, query strings nhạy cảm và payloads.
2. Dùng correlation ID thay vì giá trị định danh tài khoản thật nếu không cần.
3. Chỉ thu thông tin theo chính sách sản phẩm, cung cấp transparency/consent khi áp dụng.
4. Hạn chế người có quyền xem crash dashboard/artifacts và đặt retention.
5. Không gửi raw bugreport/diagnostic archive vào issue công khai.

### 2.5. Mức log gợi ý

| Mức | Mục tiêu | Ví dụ an toàn |
|---|---|---|
| DEBUG | Tái hiện cục bộ, có bật/tắt | `sync operation entered retry phase` |
| INFO | Một chuyển trạng thái có giá trị vận hành | `outbox pending count changed` |
| WARN | Lỗi đã xử lý hoặc tình huống bất thường | `server 503, retry scheduled` |
| ERROR | Một operation thất bại, cần xử lý | `receipt upload failed, type=conflict` |
| FATAL/CRASH | Process termination/uncaught fatal event | Crash report + symbolized frames |

Không để `DEBUG` toàn bộ body API chạy mặc định trên production. Khi một handled failure là tình huống bình thường (mạng offline), không tạo một “nonfatal crash event” cho mỗi retry; dashboard sẽ bị bão hòa và làm mất signal của lỗi thực.

## 3. Android: từ `FATAL EXCEPTION` đến nguyên nhân gốc

### 3.1. Java/Kotlin stack trace mẫu

Đây là **trace minh họa**, không phải log thật từ thiết bị:

```text
FATAL EXCEPTION: main
Process: com.example.warehouse, PID: 23456
java.lang.IllegalStateException: Receipt F-019 not found
    at com.example.warehouse.ui.ReceiptViewModel.requireReceipt(
        ReceiptViewModel.kt:87)
    at com.example.warehouse.ui.ReceiptScreenKt$ReceiptScreen$2.invoke(
        ReceiptScreen.kt:141)
    at ...
Caused by: java.util.NoSuchElementException: List is empty.
    at kotlin.collections.CollectionsKt.first(...)
    at com.example.warehouse.data.ReceiptRepository.loadCached(
        ReceiptRepository.kt:205)
```

Đọc theo thứ tự:

1. `FATAL EXCEPTION: main` → exception không được xử lý trên main thread.
2. `IllegalStateException` là bề mặt; tìm **app frame** gần nhất.
3. `Caused by` và `ReceiptRepository.loadCached:205` gợi ý danh sách rỗng được gọi `first()`.
4. `ReceiptViewModel.requireReceipt:87` có thể đang giả định DB luôn có phiếu F-019.
5. Cần tái hiện **offline, logout/account switch, migration, deletion/concurrent sync**, không chỉ thêm một `try/catch` để giấu lỗi.

Stack chỉ chứng minh dòng code gây throw, **chưa tự chứng minh vì sao danh sách rỗng**. Root cause có thể là query sai account, migration làm mất mapping, server trả 404 hợp lệ hoặc flow chưa load xong.

### 3.2. Code Kotlin cố ý dễ crash

```kotlin
data class Receipt(
    val id: String,
    val accountKey: String,
    val quantity: Int
)

fun requireFirstReceipt(receipts: List<Receipt>): Receipt {
    // Sai nếu danh sách hợp lệ có thể rỗng.
    return receipts.first()
}
```

Một lỗi thường gặp là dùng `!!`, `first()` hoặc cast không kiểm tra trong data layer rồi đẩy thẳng exception lên UI. Thay bằng kết quả có nghĩa:

```kotlin
sealed interface ReceiptLookup {
    data class Found(val receipt: Receipt) : ReceiptLookup
    data object NotFound : ReceiptLookup
}

fun findReceipt(
    accountKey: String,
    receiptId: String,
    receipts: List<Receipt>
): ReceiptLookup {
    val found = receipts.firstOrNull {
        it.accountKey == accountKey && it.id == receiptId
    } ?: return ReceiptLookup.NotFound

    return ReceiptLookup.Found(found)
}
```

**Điểm bảo mật:** đừng sửa bằng cách “nếu phiếu A không thấy thì lấy đại phiếu đầu tiên”: thông tin cần bị scoped theo **current account**, kể cả khi màn vừa được restore sau process death. Một màn `NotFound` có thể là kết quả hợp lệ, không phải crash; UI nên hiển thị trạng thái rõ, có action quay lại/tải lại.

### 3.3. Unit test chống tái diễn

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ReceiptLookupTest {
    private val sample = listOf(
        Receipt(id = "F-019", accountKey = "A", quantity = 18)
    )

    @Test
    fun emptyListIsNotFatal() {
        assertEquals(
            ReceiptLookup.NotFound,
            findReceipt("A", "F-019", emptyList())
        )
    }

    @Test
    fun anotherAccountCannotUseSameReceipt() {
        assertEquals(
            ReceiptLookup.NotFound,
            findReceipt("B", "F-019", sample)
        )
    }

    @Test
    fun ownerReceivesExactReceipt() {
        assertEquals(
            ReceiptLookup.Found(sample.single()),
            findReceipt("A", "F-019", sample)
        )
    }
}
```

Unit tests bảo vệ **lookup behavior**. Nếu lỗi thật nằm ở Room query/migration, cần thêm **integration test với database thật**. Nếu app crash lúc Activity restore vì navigation argument cũ, cần instrumented test tái hiện restart/restore. Không biến một test unit xanh thành kết luận mọi nguyên nhân crash đã được giải quyết.

### 3.4. Logcat: lọc đúng loại nguồn

Trong môi trường phát triển có Android Debug Bridge (ADB):

```bash
# Xem crash buffer (cách hiển thị khác nhau theo Android/adb).
adb logcat -b crash -v threadtime

# Xem logcat với thời điểm và priority; lọc theo app/PID khi cần.
adb logcat -v threadtime

# Tạo bugreport trên máy kiểm thử của nhóm.
adb bugreport report.zip
```

Đây là các lệnh minh họa để chạy **trên máy phát triển đã cấu hình ADB**; chúng không được thực thi khi viết bài. Crash buffer không phải kho lưu mọi lần crash mãi mãi; có thể bị ghi đè. Một Android bugreport có thể chứa thông tin nhạy cảm về thiết bị/các ứng dụng khác, cần kiểm quyền, lọc/giới hạn và lưu an toàn.

Khi debug app:

- Xác định **PID, process name, package, app build**; thiết bị có thể chạy multi-process.
- Chọn mốc thời gian gần crash và tìm `FATAL EXCEPTION`/`Caused by`/native fatal signal.
- Nếu trace bị rút gọn do R8, dùng **mapping file đúng build** trước khi kết luận.
- Nếu crash sau nâng cấp, giữ **old DB fixture** để test migration path.
- Nếu log không có exception, xét native crash/ANR/OS kill thay vì suy “không lỗi”.

### 3.5. R8/ProGuard obfuscation và retrace

Một release stack có thể trông như:

```text
java.lang.NullPointerException
    at a.b.c.a(:37)
    at a.b.d.b(:112)
```

Không suy `a.b.c.a` là tên class thật. Bản build release có thể được **shrink/obfuscate** bởi R8. Cần lưu **mapping.txt đúng app version/build variant và đúng binary**, sau đó deobfuscate bằng công cụ R8 retrace hoặc dashboard có mapping được upload an toàn.

Ví dụ khái niệm:

```text
Release build 4.2.1+4217
  ├─ APK/AAB signed binary
  ├─ R8 mapping for that exact build
  ├─ Native symbols if NDK code is present
  └─ Source commit abcdef12

Stack from build 4217 + mapping from build 4218 = INVALID.
```

Mapping sai build **có thể cho ra tên dòng/class tưởng như có nghĩa nhưng sai**, nguy hiểm hơn việc chưa symbolicate. Mapping/native symbols là artifacts nhạy cảm về cấu trúc app, bảo vệ quyền truy cập và retention; không commit public repo nếu policy tổ chức không cho phép.

### 3.6. Native/JNI crash và tombstone

Một native crash có thể được nhận diện bằng signal:

```text
signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)
pid: 23456, tid: 23478, name: CameraWorker
backtrace:
    #00 pc ... libcamera_processor.so (decodeFrame+...)
    #01 pc ... libwarehouse_native.so (processBitmap+...)
    #02 pc ... libart.so (...)
```

Với NDK:

1. Xác định **ABI/architecture** (arm64-v8a, x86_64...), exact native library build ID.
2. Thu tombstone/native stack từ Android vitals, debugger/bugreport hoặc chỗ OS/tooling cho phép; **quyền đọc direct files như `/data/tombstones`/`/data/anr` bị hạn chế trên nhiều thiết bị**.
3. Symbolicate dùng unstripped native symbols **đúng bản build và ABI** (ví dụ công cụ `ndk-stack` hoặc symbolizer phù hợp).
4. Kiểm ownership/lifetime JNI references, buffer bounds, threading, file descriptors, bitmap decode, camera callbacks.
5. Reproduce với fixture ảnh kích thước/format và thiết bị tương ứng.

Nếu native library do bên thứ ba cung cấp, cần build ID, version SDK, crash signature và môi trường; không gửi ảnh khách hàng thật cho nhà cung cấp nếu không cần/không được phép.

### 3.7. Memory OOM không chỉ là `OutOfMemoryError`

Android có thể phát sinh `OutOfMemoryError` khi heap allocation thất bại; hệ điều hành cũng có thể **kill process** do áp lực bộ nhớ mà không có Java exception stack tiêu biểu. Trường hợp xử lý ảnh:

```text
Image 6000 × 4000 pixels
Decoded RGBA_8888 ≈ 6000 × 4000 × 4
                     = 96,000,000 bytes
                     ≈ 91.55 MiB

3 such decoded bitmaps ≈ 274.66 MiB
```

Chưa tính GPU textures, copies, compressed buffers, caches và các object khác. Đây là **ước lượng theo giả định 4 bytes/pixel**, không khẳng định ảnh luôn ở RGBA_8888. Khi app crash trong preview, cần kiểm image downsampling, pooling, lifecycle resource release và memory metrics. **Đừng giữ bitmap full-resolution cho thumbnail**.

### 3.8. Android vitals, Play Console và AppExit

Các nguồn bổ sung:

- **Android vitals / Play Console**: phân bố crash/ANR theo phiên bản, device/OS, tỷ lệ ảnh hưởng, release regression; tính năng và dữ liệu phụ thuộc quyền truy cập, Play track và chính sách thu thập.
- **ApplicationExitInfo** (trên phiên bản Android hỗ trợ): cung cấp thông tin một số lần process exit gần đây, như crash, ANR hoặc low-memory kill tùy OS; không mặc định mọi thiết bị báo đủ.
- **Perfetto / Android Studio Profiler**: timeline main thread, CPU, scheduling, binder, memory, frames trong tình huống tái hiện.
- **StrictMode** trong debug: phát hiện một số disk/network operations trên main thread và resource misuse; không phải trình phát hiện mọi ANR.
- **Crash-report SDK** như Crashlytics hoặc công cụ tổ chức dùng: hỗ trợ grouping/breadcrumbs, nhưng phải cấu hình mapping/symbols và bảo mật.

Không đánh đồng “không có event trong Play Console” với “không xảy ra lỗi”: tester sideload/debug build, người dùng ngoài store, retention và sampling/collection conditions có thể làm dashboard không đại diện toàn bộ thiết bị.

## 4. Android ANR: đọc thread dump thay vì sửa bằng sleep

### 4.1. Ví dụ main thread bị chặn

```text
"main" prio=5 tid=1 Waiting
  at java.lang.Object.wait(Native method)
  at java.util.concurrent.CountDownLatch.await(...)
  at com.example.warehouse.ui.ReceiptScreen.waitForSync(
      ReceiptScreen.kt:203)

"DefaultDispatcher-worker-2" prio=5 tid=31 Blocked
  at com.example.warehouse.data.DatabaseMutex.lock(...)
  at com.example.warehouse.sync.SyncWorker.flush(...)
```

Trace cho thấy main chờ latch nhưng chưa đủ chứng minh nguyên nhân nếu không biết **ai phải release latch**. Worker 2 lại bị chặn bởi mutex; cần tìm thread đang sở hữu mutex, network/disk state và sequence call. Một ANR stack **snapshot** chỉ cho trạng thái một thời điểm; kết luận mạnh hơn khi đối chiếu Perfetto/timeline nhiều thời điểm.

### 4.2. Các nhóm nguyên nhân thường gặp

| Nhóm | Ví dụ | Cách xác minh |
|---|---|---|
| **Disk I/O trên main** | Query Room đồng bộ, decode large image | StrictMode, thread state, Perfetto |
| **CPU-heavy main** | Parse 20 MB JSON, sort/filter hàng chục nghìn items trong callback UI | CPU sampling, method trace, frame timeline |
| **Lock contention** | Main chờ mutex worker giữ lâu | All-thread dumps, owners/blocked graph |
| **Binder/IPC wait** | System service call tắc hoặc nhiều binder transactions | Binder slices/system trace |
| **Blocking async misuse** | `runBlocking`/`Thread.sleep` trong Activity/Compose callback | Main stack, coroutine trace |
| **Thread pool starvation** | Các workers chờ nhau trong pool nhỏ | Thread dump, queues/dispatcher config |
| **Lifecycle overload** | App startup init/migration đồng bộ, receiver xử lý nặng | Startup timeline, OS component ANR reason |
| **Network wait** | Synchronous HTTP trên main hoặc chờ response bằng latch | Main stack + request timeline |
| **Native/JNI block** | Native camera processing/blocking call trên UI path | Native+Java stack, CPU/scheduling |

Không phải tất cả `Waiting` frames là lỗi: main thread **bình thường** có thể chờ message queue khi idle. Phải có bằng chứng nó **không xử lý input** vào thời điểm OS ghi ANR và xác định dependency làm tắc.

### 4.3. Kotlin: ví dụ blocking sai và sửa

**Cố ý sai** trong Activity/onClick:

```kotlin
// KHÔNG dùng trong UI callback của app.
fun onSaveClickedBad(repository: ReceiptRepository) {
    kotlinx.coroutines.runBlocking {
        repository.uploadPending()
    }
}
```

`runBlocking` chặn thread caller trong lúc coroutine hoàn tất. Gọi trên main có thể khiến giao diện không phản hồi nếu request bị kẹt. Không chữa bằng cách thay `runBlocking` bằng `Thread.sleep` hoặc bọc lỗi trong `try/catch`.

Một cách tốt hơn cho tác vụ **được phép gắn với ViewModel**:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch

interface ReceiptRepository {
    suspend fun uploadPending()
}

class ReceiptViewModel(
    private val repository: ReceiptRepository
) : ViewModel() {

    fun onSaveClicked() {
        viewModelScope.launch {
            try {
                repository.uploadPending()
                // Phát state thành công nếu screen/session còn hợp lệ.
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                // Chuyển lỗi sang UI state phù hợp, không nuốt im lặng.
            }
        }
    }
}
```

**Lưu ý quan trọng:** `suspend` không có nghĩa logic đồng bộ bên trong tự chạy khỏi main. Repository phải dùng **non-blocking I/O** hoặc chuyển **blocking disk/CPU work** sang dispatcher phù hợp, ví dụ `withContext(Dispatchers.IO)` cho blocking I/O khi cần. Tác vụ **durable offline outbox sync** không nên phụ thuộc vòng đời ViewModel để tồn tại sau user rời màn; lưu dữ liệu trước và chuyển cho WorkManager/app-level coordinator.

### 4.4. ANR từ giao diện chứ không chỉ network

Một composable hoặc View có thể làm CPU-heavy work trong mỗi recomposition/bind:

```text
Input changed
  -> render 2,000 rows
  -> recompute large sorted list on main
  -> block input dispatch
  -> ANR or long jank if severe
```

Cách sửa tùy tình huống:

- Dùng paging/lazy rendering và diffing để giới hạn work.
- Tính toán dữ liệu ở domain/repository layer ngoài main; memoization chỉ khi dependencies đúng.
- Tránh database queries đồng bộ trong composition/layout callbacks.
- Kiểm vòng lặp recomposition/observer gây update không dứt.
- Đo frame time và input latency trên thiết bị target, không chỉ xem CPU tổng.

### 4.5. ANR do deadlock và wait graph

```mermaid
flowchart LR
    M["Main thread waits for LOCK_B"] --> B["Worker B owns LOCK_B"]
    B --> A["Worker B waits for LOCK_A"]
    A --> O["Main thread owns LOCK_A"]
    O --> M
```

Đây là **deadlock cycle**: không một thread nào hoàn tất để nhả lock. Với Kotlin coroutine, tránh giữ mutex/lock xuyên network call dài, tránh synchronous wait trên main và thay cấu trúc sở hữu tài nguyên cho rõ. Đặc biệt, một thread dump “blocked at lock” chỉ nói nơi bị chặn, không chỉ đích danh mã sửa nếu chưa tìm đủ owner và vòng phụ thuộc.

### 4.6. Thực hành lấy ANR evidence

1. Reproduce trên build/test account và device profile có lỗi.
2. Thu **bugreport/ANR traces/perfetto** khi sự cố đang xảy ra hoặc qua dashboard đã ghi.
3. Xác định **ANR reason/type**, impacted process/thread.
4. Kiểm main thread: running CPU, blocked, waiting, binder, disk, native?
5. Tìm lock owners/child threads/backend calls; xây timeline.
6. Thử giả thuyết bằng **fault injection**: DB delay, fake network slow, cancellation, lock interleaving.
7. Sửa root cause, đo **latency distribution** và test lại trên device target.

Không tự đưa thread dumps nguyên bản vào bug tracker public: chúng có thể chứa đường dẫn hoặc thông tin định danh nhạy cảm.

## 5. iOS: crash report, `dSYM`, UUID và tìm nguyên nhân

### 5.1. Các nguồn crash evidence trên hệ sinh thái Apple

- **Xcode Organizer / Crashes**: nhóm crash trên các builds/versions và cung cấp crash logs/symbolication theo khả năng dịch vụ và cấu hình.
- **Device/Simulator diagnostics**: báo cáo `.ips` và logs có thể đọc qua Xcode/Console hoặc công cụ phù hợp khi điều tra thiết bị kiểm thử.
- **Crash-report SDK**: cung cấp exception grouping, breadcrumbs, metadata theo quyền/consent và cấu hình dSYM.
- **MetricKit**: các metric/diagnostics như crash/hang và một số exit/memory-related reports khi OS cung cấp; **không bảo đảm thông tin real time cho từng người dùng**.
- **Instruments**: Time Profiler, Hangs, Allocations/Leaks, Main Thread Checker, Energy/OS Signposts tùy Xcode/runtime để tái hiện performance/hang.

Một thiết bị có thể không cung cấp đầy đủ crash/diagnostic evidence vì sampling, điều kiện hệ thống, phân phối build hoặc thiết lập quyền; thiếu event trên dashboard không chứng minh app chưa từng lỗi.

### 5.2. Cấu trúc crash report iOS (ví dụ)

```text
Incident Identifier: [redacted]
Process: WarehouseApp [3456]
Identifier: com.example.warehouse
Version: 4.2.1 (4217)
Code Type: ARM-64 (Native)
Exception Type: EXC_BAD_ACCESS (SIGSEGV)
Exception Subtype: KERN_INVALID_ADDRESS
Triggered by Thread: 8

Thread 8 Crashed:
0   WarehouseKit          0x0000000100ab1234 processFrame + 84
1   WarehouseApp          0x0000000100567890 CameraCoordinator.capture + 152
2   libdispatch.dylib     0x...

Binary Images:
0x0000000100400000 - 0x0000000100a0ffff WarehouseApp arm64 <UUID>
...
```

Đọc:

1. `Exception Type` cho nhóm lỗi, nhưng không luôn cho root cause.
2. `Triggered by Thread / Thread N Crashed` xác định luồng gặp lỗi; có thể cần xem thêm các threads khác.
3. `Binary Images` cho **image UUID**, architecture và load address để symbolicate.
4. Version/build/OS/environment phải đúng; `EXC_BAD_ACCESS` có thể liên quan đến memory lifetime, use-after-free, invalid pointer hoặc lỗi trong native/ObjC bridge.
5. Đối chiếu camera frame ownership, thread isolation, SDK version và video buffer lifetime; không sửa bằng cách thêm `try?` nếu nguyên nhân là invalid memory access.

Không cố đọc raw hex address như tên method thật. Một stack đã symbolicate thiếu hoặc sai dSYM có thể gây hiểu nhầm, nhất là khi code tối ưu/inlined.

### 5.3. Exception, trap, signal và Swift Error là những thứ khác nhau

| Loại | Ví dụ | Điều cần biết |
|---|---|---|
| Swift `Error` | `DecodingError`, `URLError` | Có thể được `do/try/catch` xử lý; **không tự là crash** |
| Swift trap / `fatalError` | Assert/precondition không thỏa trong runtime thích hợp | Có thể kết thúc process |
| Objective-C `NSException` | Invalid argument/selector misuse ở ObjC framework | Không nên coi là Swift `Error` có thể `try/catch` bình thường |
| Mach exception / signal | `EXC_BAD_ACCESS`, `SIGABRT` | Cần crash report/native diagnostics |
| Watchdog termination | App bị hệ điều hành kill vì không đáp ứng nghĩa vụ | Có termination reason; không nhất thiết là exception ở app source |
| Jetsam/memory pressure | OS thu hồi process do bộ nhớ | Có thể không có triggered-thread exception kiểu Swift trap |

Một số crash như force unwrap nil có thể tạo Swift runtime trap; nếu muốn xử lý optional hợp lệ, dùng `guard let` và UI state phù hợp. Ngược lại, **không chuyển mọi invariant vi phạm thành “fallback thành công”**, vì có thể che hỏng dữ liệu; phân biệt lỗi do input bình thường và invariant đã thực sự không thể tiếp tục.

### 5.4. Symbolication là ánh xạ binary cụ thể

Để đọc địa chỉ vào source/function, phải tìm đúng:

```text
Crash:
    App build = 4217
    Architecture = arm64
    Image UUID = 5F... (example, shortened)

dSYM:
    Architecture = arm64
    UUID must match crash image UUID
    Debug symbol data for exact build 4217

If crashImageUUID != dSYMImageUUID -> DO NOT TRUST result.
```

Lấy dSYM từ archive/build pipeline của đúng phiên bản. Kiểm UUID bằng công cụ như `dwarfdump --uuid`; khi cần symbolicate một địa chỉ, có thể dùng `atos` với **architecture, dSYM DWARF binary và load address đúng**. Ví dụ cấu trúc lệnh (thay mọi placeholder bằng giá trị lấy từ crash report):

```bash
# Kiểm UUID của dSYM.
xcrun dwarfdump --uuid WarehouseApp.app.dSYM

# Symbolicate một địa chỉ cụ thể bằng binary và load address đúng.
xcrun atos -arch arm64 \
  -o WarehouseApp.app.dSYM/Contents/Resources/DWARF/WarehouseApp \
  -l 0x0000000100400000 \
  0x0000000100567890
```

Lệnh được viết cho macOS/Xcode CLI đã cài developer tools, **chỉ là ví dụ tài liệu**. Nếu build dùng nhiều frameworks, từng image/framework có dSYM/load address riêng; phải symbolicate theo đúng image chứa address. Xcode/Organizer thường hỗ trợ symbolication tự động khi symbols được cung cấp; thủ công chỉ khi cần.

### 5.5. dSYM mismatch: lỗi phát sinh từ quy trình build

Một sự cố phổ biến:

```text
Crash report from release 4.2.1 build 4217.
CI artifact stored only dSYM from build 4218.
Developer sees unsymbolicated addresses.
```

**Không lấy source code mới nhất** rồi đoán line number theo raw address. Cần giữ **archive/dSYM/build UUID/source commit** liên kết chặt chẽ. Với build distributions khác nhau, cần bảo đảm binary dSYM được xuất và upload đúng pipeline. Nếu symbolication fail, ghi rõ **UNSYMBOLICATED** để tránh report một function name không đáng tin.

### 5.6. iOS hang khi MainActor bị chặn

```swift
import Foundation

@MainActor
final class ReceiptScreenModel {
    private(set) var total: Int = 0

    func recalculateBad(items: [Int]) {
        // Giả định calculateAll() thực hiện CPU work lớn.
        total = calculateAll(items)
    }

    private func calculateAll(_ items: [Int]) -> Int {
        // Ví dụ ngắn: production có thể parse/sort/transform rất lớn.
        items.reduce(0, +)
    }
}
```

Trên dữ liệu lớn, một khối synchronous CPU work trong method `@MainActor` sẽ giữ MainActor cho tới khi xong; việc method có gắn `async` hay được gọi từ `Task { }` cũng **không tự đẩy khối tính toán sang background** nếu nó vẫn actor-isolated.

Một thiết kế tách việc tính toán thuần khỏi MainActor:

```swift
import Foundation

struct ReceiptTotals: Sendable {
    static func calculate(_ quantities: [Int]) -> Int {
        quantities.reduce(0, +)
    }
}

@MainActor
final class ResponsiveReceiptModel {
    private(set) var total = 0
    private var generation = 0

    func recalculate(items: [Int]) async {
        generation += 1
        let requestedGeneration = generation
        let immutableInput = items

        let value = await Task.detached(priority: .userInitiated) {
            ReceiptTotals.calculate(immutableInput)
        }.value

        guard !Task.isCancelled,
              requestedGeneration == generation else { return }
        total = value
    }
}
```

Trong ví dụ, `Task.detached` được dùng để minh họa công việc **thuần CPU**, không phụ thuộc UI/account actor state, trên dữ liệu value-type có thể gửi an toàn; **không nên dùng detached cho network/sync cần kế thừa lifetime/session hoặc để né mọi compiler isolation error**. Với tác vụ thực, cần điều khiển bounded concurrency, cancellation policy và tránh tạo một detached task mỗi lần người dùng gõ. CPU work của `reduce` trên mảng nhỏ không cần tách; đo **Instruments Time Profiler / main thread hangs** trước.

### 5.7. Watchdog termination và startup hang

Ví dụ giả thuyết:

```text
applicationDidFinishLaunching:
    opens database
    runs migration on main actor/thread
    decompresses 200 MB archived images
    synchronously waits for server config
    UI never gets first responsive frame

System may terminate app under watchdog/lifecycle rules.
```

Không chỉ thêm loading spinner (main thread bị chặn thì spinner cũng không chạy). Cần:

- Rút gọn synchronous startup work, ưu tiên hiển thị UI an toàn sớm.
- Chuyển CPU/IO blocking khỏi main khi framework cho phép.
- Chia migration thành transaction có kiểm soát, bảo vệ dữ liệu giữa các phiên bản.
- Không đợi remote config bằng semaphore trên main.
- Đo cold start/hang và test upgrade-from-old-data trên thiết bị representative.

Một iOS watchdog code như `0x8badf00d` thường xuất hiện trong các thảo luận về watchdog, nhưng **không dựa duy nhất vào một chuỗi mã để kết luận mọi exit là watchdog**; xem toàn bộ báo cáo và tài liệu/runtime thực.

### 5.8. Jetsam và memory budget

Khi xử lý ảnh/video trên iPhone, system có thể thu hồi app do memory pressure. Các dấu hiệu có thể gồm:

- Memory footprint tăng khi mở nhiều lần màn camera.
- Không giải phóng pixel buffer/cache/observer sau navigation.
- Allocation spikes khi decode toàn ảnh để tạo thumbnail.
- App bị kết thúc khi chạy nền/đa nhiệm, không có Swift fatalError.

Sử dụng Instruments Allocations/Leaks, memory graph, OS diagnostics và báo cáo jetsam tương ứng khi có; phân biệt **background normal reclamation** với memory-related abnormal exit theo evidence. Một app không nhất thiết có cùng memory budget trên mọi iPhone/iPad; không hardcode một “ngưỡng GB RAM an toàn” cho tất cả.

### 5.9. MetricKit: mục tiêu và hạn chế

MetricKit có thể chuyển các **diagnostic payloads** cho app theo các điều kiện OS hỗ trợ. Thiết kế nhận `MXMetricManagerSubscriber` và xử lý diagnostics để gộp:

- Hang/crash category, app version/build, thời gian tương đối.
- Telemetry không chứa dữ liệu nhạy cảm.
- Mapping về release/device cluster với nguồn báo cáo khác.

**Không coi MetricKit là callback realtime của mọi crash**, không chặn app launch để đợi diagnostic. Các payloads cần được xử lý theo thời điểm giao và quyền riêng tư. Với các trường hợp app bị terminate trước khi gửi, telemetry server-side/dashboard và OS diagnostics là nguồn bổ sung.

### 5.10. Tìm root cause khi lỗi chỉ trên phiên bản iOS mới

1. So OS build, model, Xcode/toolchain và app build, xem cluster.
2. Symbolicate trước khi so stack; cùng raw address không nhất thiết cùng function ở build khác.
3. Kiểm App lifecycle/scene change, SwiftUI/UIKit behavior, permission, memory, async actor isolation.
4. Reproduce với **same fixture** trên phiên bản iOS cũ và mới.
5. Dùng Instruments để so main-thread interval, memory, network/IO.
6. Tạo regression test theo đúng ranh giới: unit logic nếu lỗi invariant, UI/device nếu lỗi framework/OS behavior.
7. Phát hành fix với OS-targeted verification, theo dõi canary chứ không dựa riêng vào Simulator.

## 6. Phương pháp điều tra chung: dựng timeline, không dừng ở top stack

### 6.1. Ba lớp bằng chứng

| Lớp | Bằng chứng | Điều chứng minh/không chứng minh |
|---|---|---|
| **Runtime/OS** | Exception type, signal, ANR reason, watchdog/jetsam, stack, thread state | Chứng minh điều OS quan sát; chưa chắc nguyên nhân nghiệp vụ |
| **Ứng dụng** | Breadcrumb, UI state, session generation, operation ID, DB revision, feature flag | Liên kết lỗi với thao tác người dùng; phải bảo vệ riêng tư |
| **Hệ thống phân tán** | Request trace ID, backend status, idempotency key, transaction outcome, queue | Chứng minh server đã commit hay chưa; cần backend evidence |

**Ví dụ điển hình:** main thread không bận, màn chỉ hiện spinner. Server request đã gửi và bị timeout. Đây có thể là lỗi **UX thiếu timeout/retry/error state**, không phải ANR; chẩn đoán phải kiểm frame/input responsiveness thay vì nhìn spinner rồi gắn nhãn “treo CPU”.

### 6.2. Correlation ID khác session token

Trong một luồng phiếu:

```text
UI action: Save receipt F-019
Client operationId: OP-42
Safe traceId: trace-8f6a
HTTP attempt 1: timeout after server commit
HTTP attempt 2: accepted existing operation OP-42
Backend records for OP-42: exactly one

Device UI: awaiting result / retrying
Main thread: responsive
Correct diagnostic category: delayed sync / uncertain ACK
Incorrect diagnosis: ANR or double business commit
```

`traceId` dùng nối telemetry, **không phải authentication credential** và không được tự dùng làm authorization proof. `operationId` giúp idempotency; không nhất thiết được log nguyên dạng nếu nó chứa thông tin nhạy cảm. Gắn events với **account/tenant scope** theo policy nhưng không ghi raw token hoặc payload.

### 6.3. Sơ đồ timeline cần có

```mermaid
sequenceDiagram
    actor User
    participant UI as Mobile UI
    participant Repo as Repository
    participant DB as Local outbox
    participant API as Backend
    participant OS as OS diagnostics
    User->>UI: Tap Save
    UI->>Repo: save(OP-42)
    Repo->>DB: Commit form + outbox
    Repo->>API: POST OP-42
    API--xRepo: ACK lost after commit
    OS-->>UI: App still responsive
    Repo-->>UI: Retry pending state
    Repo->>API: Retry OP-42
    API-->>Repo: Same accepted result
    Repo->>DB: Mark ACKED
    Repo-->>UI: Synced
```

Người dùng có thể báo “Lưu xong bị đứng” dù app vẫn nhận input và chỉ mạng chậm. Một thread dump tại thời điểm này chưa đủ; network/DB timeline giúp loại bỏ giả thuyết deadlock/ANR. Nhưng nếu **UI xử lý response bằng JSON parsing nặng trên main**, sự kiện mạng lại có thể là tác nhân kích hoạt ANR—cần ghép timeline với profiling.

### 6.4. Lập giả thuyết có thể kiểm chứng

| Giả thuyết | Dấu hiệu ủng hộ | Bài test bác bỏ/chứng minh |
|---|---|---|
| Room query trên main gây ANR | Main stack đang ở disk access, Perfetto thấy I/O dài | Inject slow DB, đo input latency; chuyển I/O |
| Migration bị crash vì schema | Chỉ ảnh hưởng upgrade, stack từ migration | Upgrade fixture từ schema cũ |
| API chậm gây spinner vô hạn | Main responsive; request stuck, không timeout | Fake delayed server + UI error-state test |
| Actor reentrancy làm lỗi state | iOS concurrent callbacks, stale version after await | Gate ép hai callbacks xen kẽ |
| Camera memory spike gây OS exit | Memory tăng theo lần chụp, jetsam/low memory evidence | Device stress with synthetic images |
| Push callback A đến lúc B login | Breadcrumb session changes trước crash/incorrect state | Session-generation + account isolation tests |
| Native SDK lỗi theo ABI | SIGSEGV frames trong .so và một ABI/device cluster | ABI-specific symbolication/device test |

**Chỉ đổi một biến tại một thời điểm** khi có thể (network delay, fixture size, account switch, OS version). Nếu không thể reproduce, vẫn có thể điều tra theo cluster/binary/metrics và rollout flags; **không nên “sửa đại” bằng nhiều refactor cùng lúc** khiến khó xác nhận root cause.

### 6.5. Chuỗi lỗi và “root cause” có nhiều tầng

Ví dụ:

```text
Proximate event: UI thread stuck in synchronous wait.
Direct cause: wait for configuration fetch.
Architectural cause: synchronous remote dependency in startup path.
Contributing factor: backend intermittent latency.
User impact: cold-start hang / potential OS termination.
```

Giải pháp mạnh không chỉ tăng network timeout. Thiết kế startup nên không đòi backend luôn có mạng để vẽ frame đầu tiên, có cached configuration an toàn và background refresh/feature flags theo policy; test **offline startup** để ngăn tái diễn.

### 6.6. Chọn scope sửa và scope test

| Nguyên nhân | Sửa chính | Regression test |
|---|---|---|
| Unsafe `first()` trên list rỗng | Xử lý NotFound/empty state | Unit + repository integration |
| DB migration làm mất cột dữ liệu | Migration script/transaction đúng | Migration fixture + upgrade device |
| Main thread blocked disk/network | Nonblocking API/dispatcher và lifecycle | Instrumented StrictMode + UI responsiveness |
| Deadlock lock A/B | Lock ordering/scope | Deterministic concurrency gate |
| iOS stale response sau logout | Session generation/actor-scoped result | Swift concurrency unit + E2E account switch |
| Native bitmap use-after-free | Ownership/RAII/lifetime fix | Device image stress + sanitizers khi áp dụng |
| No timeout/error state | Bounded retry/cancel/UX fallback | Integration slow server + UI test |
| OOM do image full-res | Downsampling/lifecycle cache budget | Memory/performance device test |

**Không nên** biến tất cả regression thành một E2E chạy 10 phút. Chọn test nhỏ nhất bắt được root cause, bổ sung integration/device sentinel nếu lỗi nằm ở OS/backend boundary.

## 7. Kỹ thuật quan sát và logging không gây thêm sự cố

### 7.1. Breadcrumb có cấu trúc

Thay vì ghi:

```text
User john@example.com uploaded form {...entire customer payload...}
Authorization: Bearer ...
```

Ghi:

```json
{
  "event": "sync_upload_attempt",
  "traceId": "trace-8f6a",
  "operationCategory": "receipt",
  "attempt": 2,
  "accountScope": "pseudonymized",
  "networkType": "wifi",
  "result": "timeout",
  "appBuild": "4217"
}
```

Không log raw auth token, full URI có PII, purchase token, camera image, GPS chính xác hoặc dữ liệu phiếu. Hãy đặt **schema** và **PII redaction** trong logging layer, không dựa vào mọi developer nhớ xóa tay ở từng dòng.

### 7.2. Kotlin: structured events qua adapter

```kotlin
enum class SyncStage {
    ENQUEUED, UPLOADING, ACKED, RETRY_SCHEDULED, FAILED
}

data class SyncDiagnostic(
    val traceId: String,
    val stage: SyncStage,
    val attempt: Int,
    val elapsedMs: Long
)

interface DiagnosticSink {
    fun record(event: SyncDiagnostic)
}

class InMemoryDiagnosticSink : DiagnosticSink {
    private val events = mutableListOf<SyncDiagnostic>()

    @Synchronized
    override fun record(event: SyncDiagnostic) {
        events.add(event)
    }

    @Synchronized
    fun snapshot(): List<SyncDiagnostic> = events.toList()
}
```

Đây là **fixture/test adapter**, không phải production telemetry pipeline: in-memory list không bounded, không persistent và có thể giữ dữ liệu lâu. Production cần sampling/rate limits, bounded buffers, lifecycle awareness, batching, encryption/access control và xử lý consent/retention. Trong test, dùng sink để assert đúng thứ tự transitions mà không chờ logcat.

### 7.3. Swift: typed errors và UI state

```swift
import Foundation

enum ReceiptLoadError: Error, Equatable, Sendable {
    case offline
    case forbidden
    case invalidPayload
}

enum ReceiptScreenState: Equatable {
    case loading
    case ready(String)
    case unavailable
    case denied
}

struct ReceiptLoader {
    let load: @Sendable () async throws -> String

    func resolve() async -> ReceiptScreenState {
        do {
            return .ready(try await load())
        } catch ReceiptLoadError.offline {
            return .unavailable
        } catch ReceiptLoadError.forbidden {
            return .denied
        } catch {
            // Unknown error -> error state; report safely, not a crash.
            return .unavailable
        }
    }
}
```

Không gọi tất cả unknown errors là “offline” trong app thật nếu message/sự cố khác: ví dụ trên đơn giản hóa các state UI, production nên có error taxonomy/breadcrumb đủ để phân biệt decoding, authorization, HTTP failure và cancellation. Đặc biệt, nếu task đã cancel thì cần chính sách rõ: trả trạng thái idle/ignored hoặc propagate cancellation, tránh hiển thị “Mất mạng” sai.

### 7.4. Signposts/performance traces

Thời lượng quan trọng cần đo:

```text
T0: user taps Save.
T1: local DB transaction begins.
T2: local DB transaction committed.
T3: HTTP request starts.
T4: HTTP completes / timeout.
T5: UI updates state.

Local commit duration = T2 - T1
Network latency = T4 - T3
Perceived save feedback = T5 - T0
```

Trên iOS, `os_signpost`/Instruments giúp phân đoạn công việc; trên Android có Perfetto/trace sections/profiler. Mỗi span nên có tên **ổn định** và không kèm payload/PII. Nếu chỉ có total 2 giây, chưa biết bottleneck ở DB, rendering, network hay UI waiting.

### 7.5. Không log mọi event khi app đang crash loop

Một crash loop có thể khiến hệ thống logging/telemetry:

- Ghi file liên tục, làm đầy storage.
- Tăng disk I/O/CPU rồi gây thêm ANR.
- Đẩy cùng một event hàng nghìn lần, tốn băng thông/quota.
- Truyền dữ liệu nhạy cảm trong cảnh người dùng chưa đồng ý.

Áp dụng rate limit/sample, bounded queue, deduplicate crash signature/build và skip nonessential diagnostics trong low-memory mode. Một logger còn sống sau crash có thể thiếu sự kiện cuối do buffered writes; **đừng lấy “không thấy dòng kết thúc” làm chứng cứ duy nhất**.

## 8. Ngoại lệ async, coroutine và callback có thể “biến mất”

### 8.1. Kotlin coroutine: cancellation không phải lỗi network

```kotlin
import kotlinx.coroutines.CancellationException

suspend fun uploadSafely(
    repository: ReceiptRepository,
    sink: DiagnosticSink,
    traceId: String
) {
    try {
        repository.uploadPending()
        sink.record(SyncDiagnostic(
            traceId, SyncStage.ACKED, 1, 0L
        ))
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: Exception) {
        sink.record(SyncDiagnostic(
            traceId, SyncStage.RETRY_SCHEDULED, 1, 0L
        ))
        // Ví dụ đơn giản; production cần phân loại lỗi và retry policy.
    }
}
```

Catch-all khiến một coroutine cancel bị biến thành retryable failure là lỗi phổ biến. Cũng tránh `CoroutineExceptionHandler` được coi là nơi “cứ catch rồi app không crash nữa”; nó không tự thay exception handling ở suspend calls/child hierarchy, không đảm bảo DB/side effect được rollback. Kiểm supervisor structure/Job ownership theo lifecycle.

### 8.2. Swift Task: một task bị cancel vẫn có thể chạy tiếp

Swift cancellation **cooperative**, nên `task.cancel()` không tự dừng code synchronous và không nhất thiết làm mọi `await` throw. Sau điểm chờ quan trọng:

```swift
func saveIfNotCancelled(
    write: @Sendable () async throws -> Void
) async throws {
    try Task.checkCancellation()
    try await write()
    try Task.checkCancellation()
}
```

Đoạn trên **không rollback** nếu `write()` đã commit lên server rồi task bị cancel trước check cuối. Vì vậy phải định nghĩa rõ point of no return/idempotency. Test bằng **gated fake**, chủ động cancel trước/giữa/sau await, rồi query server/persistent state để biết thực tế đã commit hay chưa.

### 8.3. Hai requests cùng sửa trạng thái UI

```text
T0: Search "milk" -> request generation 11
T1: Search "milk 2%" -> generation 12
T2: generation 12 returns -> UI READY
T3: generation 11 returns late -> UI overwritten (bug)
```

App có thể không crash nhưng **dữ liệu sai** hoặc một callback sau logout ghi vào B state. Chẩn đoán cần generation/account scope breadcrumbs và deterministic race test, không chỉ đo crash-free rate. Swift MainActor/Android main dispatcher bảo vệ truy cập UI đúng thread/actor, **không tự chặn stale response** sau suspension.

### 8.4. Deadlock/suspend-forever ở API callback

Khi bridge callback sang Kotlin `suspendCancellableCoroutine` hoặc Swift `CheckedContinuation`, phải có:

- Contract **resume đúng một lần**.
- Cancel/timeout không để continuation treo vô hạn.
- Đăng ký/hủy delegate callback an toàn theo thread.
- Xử lý callback đến cùng lúc với cancellation.
- Không giữ camera/location/session resources sau màn đóng.

Một test treo do continuation không resume có thể là **test fixture bug hoặc product deadlock thật**. Chọn timeout bảo vệ CI và quan sát/cưỡng bức interleaving thay vì ngủ 5 giây rồi đoán.

### 8.5. Swift actor reentrancy: không nhầm với deadlock

Một actor có method đọc `stock=1`, `await network` rồi trừ, có thể bị **reentrant call** khác làm stock âm; đây là **logic race**, không nhất thiết UI hang hay thread deadlock. Chẩn đoán bằng test gate tạo hai lời gọi xen kẽ, assert invariant, không gắn nhãn “actor deadlock” khi không có vòng chờ.

### 8.6. Các lỗi “không phản hồi” không có exception stack

| Vấn đề | Ví dụ | Test thích hợp |
|---|---|---|
| Infinite loading state | Request failure không đưa UI ra LOADING | UI with fake timeout |
| Stalled progress | Stream không bao giờ finish | AsyncSequence/cancellation tests |
| Input disabled vĩnh viễn | Button không enable sau error | UI state transition |
| Lock contention | Repository chờ mutex | Integration concurrency gate + thread dump |
| Scheduler throttling | WorkManager/BGTaskScheduler bị trì hoãn | Eventual state/recovery tests |
| Server unavailable | API 503 nhiều lần | HTTP contract + bounded retry |
| Main thread blocked | DB/JSON work trên main | Device responsiveness/performance test |
| Process killed and not restored | OS thu hồi memory, app mất draft | Persistence/relaunch test |

Không gộp mọi case thành “crash”. Có những **mất dữ liệu/lộ quyền nghiêm trọng** mà crash dashboard hoàn toàn xanh. Sự cố chất lượng cần được quản lý theo **invariants và khả năng phục hồi**, không chỉ theo số fatal exits.

## 9. Triage sự cố và các chỉ số không được tính nhầm

### 9.1. Mức độ ảnh hưởng × khả năng xảy ra

| Priority | Mẫu tình huống | Thường phải làm |
|---|---|---|
| **P0 / release blocker** | Crash loop diện rộng, mất dữ liệu offline, rò thông tin/charge sai | Giảm tác động ngay, rollback/flag, security incident process nếu cần |
| **P1 / nghiêm trọng** | Nhiều người không login/sync, ANR thường xuyên màn chính | Owner, fix & test nhanh, rollout có kiểm soát |
| **P2 / trung bình** | Crash khi dùng tính năng hẹp, có workaround, không mất dữ liệu | Ưu tiên theo cluster và tần suất |
| **P3 / thấp** | UI jank nhỏ, handled error có fallback | Theo dõi, tối ưu theo kế hoạch |

Các nhãn P0–P3 là **ví dụ quy ước nhóm**, không phải chuẩn Apple/Google. Privacy, tài chính hoặc mất dữ liệu có thể là blocker dù tần suất thấp; quyết định phải theo chính sách tổ chức và product impact.

### 9.2. Tỷ lệ crash-free users và sessions

Cho một khoảng thời gian xác định:

```text
CrashFreeUsers = 1 − UsersWithAtLeastOneCrash / ActiveUsers
CrashFreeSessions = 1 − SessionsWithAtLeastOneCrash / TotalSessions
```

**Không lấy số crash events chia trực tiếp cho users** để tính crash-free users: một user có thể crash nhiều lần; mẫu số là số người dùng/phiên **duy nhất** theo định nghĩa của công cụ. Các crash-reporting systems có thể có cách định nghĩa **session**, sampling và collection khác nhau; phải ghi chính xác nguồn/định nghĩa trước khi so sánh.

### 9.3. Một ví dụ tính đúng

Giả sử một build có:

```text
Active users = 2,000
Users with >=1 crash = 80
Total sessions = 10,000
Sessions with >=1 crash = 150
Total crash events = 220 (some sessions have multiple)

Crash-free users = (2,000 − 80) / 2,000 = 96.0%
Crash-free sessions = (10,000 − 150) / 10,000 = 98.5%
Crash events per 1,000 sessions = 220 / 10,000 × 1,000 = 22
```

Không kết luận crash-free users = 89% từ 220/2.000: 220 là **events**, không phải **unique affected users**. “22 events trên 1.000 sessions” không có nghĩa “22% sessions crash”, vì 220 events có thể lặp ở 150 sessions.

### 9.4. ANR rate và hang rate không dùng chung mẫu số tùy tiện

Một dashboard Android có thể báo **user-perceived ANR rate** theo định nghĩa Android vitals; một công cụ khác đếm tổng ANR events/device sessions. iOS hang metrics lại có thể được tổng hợp theo thời gian/hang diagnostics. Khi so:

1. Nêu nguồn (Android vitals, crash SDK, Xcode Organizer, MetricKit, internal telemetry).
2. Nêu khoảng thời gian, app build, release channel.
3. Nêu mẫu số: users, sessions, launches, devices hoặc observed runtime time.
4. Nêu sampling/collection coverage và confidence.
5. Không trình bày “ANR 1% vs iOS hang 1%” như phép so tương đương khi hai nguồn định nghĩa khác.

### 9.5. Độ mới của lỗi và kích thước blast radius

Một crash hiếm có thể quan trọng hơn cluster to nếu nó:

- Bắt đầu ngay sau release và **tăng nhanh** trên canary.
- Xảy ra trong **checkout/payment**, mất phiếu offline hoặc account switch.
- Chỉ xuất hiện trên **min supported OS** nhưng người dùng nhóm đó có công việc critical.
- Lặp **crash loop lúc app startup**, người dùng không mở app để được cập nhật config.
- Liên quan dữ liệu nhạy cảm hoặc cơ chế xác thực.

Ưu tiên theo **tác động x người dùng x rủi ro bảo mật/dữ liệu x khả năng khắc phục**, không chỉ sắp xếp dashboard theo total event count.

### 9.6. Fingerprinting và grouping crash

Một crash signature nên dựa trên **type + symbolicated causal frames + application context/build**; không group chỉ bằng `NullPointerException` chung. Ngược lại, một root cause có thể tạo nhiều signatures theo thread/inline compiler optimization; group quá tách khiến vấn đề diện rộng trông như nhiều lỗi nhỏ. Review cluster samples, top affected OS, first-seen build và common breadcrumbs.

### 9.7. Khi nào chọn rollback/kill switch?

- **Có evidence** một release mới tăng P0/P1 so với cohort baseline.
- Feature flag có thể tắt luồng lỗi an toàn mà không mất/mismatch dữ liệu.
- Có bản cũ tương thích với DB/schema/backend hiện tại.
- Có runbook rollback và điều kiện bật lại.

Rollback không phải thao tác “đưa code cũ lên là xong” nếu DB đã migration không thể đảo ngược hoặc API đã đổi contract. Khi chưa rollback an toàn, có thể **giảm rollout/disable feature ở server**, hoặc phát hành hotfix được test targeted. Với mobile store, app đã cài trên thiết bị không biến mất ngay khi dừng rollout; cần monitor cả cohort hiện hữu.

## 10. Kế hoạch tái hiện và kiểm chứng theo triệu chứng

### 10.1. Reproduction không phải “thử bấm lại vài lần”

Một case chẩn đoán tốt có:

```text
Case ID: DIAG-MIG-01
Precondition: app 4.1 installed with DB schema v7 and 50 offline forms
Action: upgrade to app 4.2 build 4217
Network: offline throughout test
OS/device: Android target profile
Expected: app launches, 50 forms remain, no fatal exception/ANR
Observe: startup duration, DB schema, saved outbox, crash report
Cleanup: use isolated test account and disposable device image
```

**“Fresh install succeeds” không chứng minh upgrade succeeds**: migration thường chỉ chạy khi có database cũ. Tương tự “permission granted” không đủ cho branch permission denied, và “app chưa chết khi background 1 phút” không chứng minh work chạy đúng dưới hạn chế hệ thống.

### 10.2. Phân lớp test theo root cause

| Root cause đã xác định | Unit test | Integration test | Device/E2E |
|---|---|---|---|
| Empty list bị `first()` | Check `NotFound` | Query DB empty result | Open screen from stale deep link |
| Serialization mismatch | Decoder invalid fields | HTTP mock 200 malformed payload | Optional staging compatibility |
| Room migration | Mapping/default values | Migration fixture vN→vN+1 | Upgrade real build with offline data |
| Lock deadlock | Deterministic call ordering | Concurrent repository transactions | Main responsiveness smoke |
| Main CPU overload | Pure transform correctness | Bench workload/dispatcher adapter | Frame/input latency measurement |
| iOS MainActor blocked | State/output test | Async service fake/actor isolation | Instruments main hang on target device |
| Image memory surge | Downsampling policy | Cache budget/invalidation | Real-device memory stress |
| Native crash | Boundary/ownership logic where possible | Native sanitizer/test binary | ABI/device/camera session |
| Server ACK lost | Stable operation ID | Backend idempotency DB | Process death/reconnect journey |
| Logout A, response A arrives for B | Session epoch guard | Scoped cache/repository | Login switch/device E2E |

Không lấy một test green ở tầng sai làm lý do bỏ qua ranh giới có lỗi. Ví dụ **unit test async không kiểm việc iOS watchdog kill khi startup**; phải đo startup trên device/simulator có dữ liệu thật giả lập.

### 10.3. Fault injection thay vì tạo lỗi production

Tình huống có thể giả lập an toàn:

- Fake network timeout/503, response delayed, ACK lost sau backend commit.
- Fake Room DB delay/transaction conflict, migration schema cũ.
- Gated coroutine/Swift actor để tạo race và lock order có kiểm soát.
- Fake low-memory callback trong adapter; device memory stress bằng ảnh **synthetic** khi phù hợp.
- Simulated offline/background/foreground/relaunch theo test harness.
- Feature flag đổi trong session của test account, không thao tác production users.

Không cố tạo OOM/ANR trên thiết bị thật của người dùng hoặc trong CI chung có dữ liệu nhạy cảm. Các bài stress cần **cô lập môi trường, giới hạn thời gian, giới hạn tài nguyên và cleanup**. Không bật “disable OS watchdog” như phương án xử lý crash trong sản phẩm.

### 10.4. Debug main-thread responsiveness trên Android

Một test instrumentation/UI có thể:

1. Mở màn với fake repository trả fixture nhiều dòng.
2. Kích hoạt hành động dẫn đến sort/DB/network adapter.
3. Kiểm một indicator UI khác vẫn phản hồi trong ngân sách UX đã định.
4. Lưu Perfetto/trace nếu slow/hung.
5. Compare median/p95 input latency trên device representative.

Không lấy timeout test 5 giây làm “Android ANR test”: điều kiện của OS ANR khác nhau. Test responsiveness đặt **ngân sách sản phẩm** (ví dụ input phải phản hồi trong một ngưỡng đã đo), còn ANR evidence từ OS/reporting cho biết hệ điều hành thật sự đánh dấu tình trạng không đáp ứng.

### 10.5. Debug main-thread responsiveness trên iOS

1. Đo cold launch và tương tác với Instruments/Hangs/Time Profiler.
2. Tìm các đoạn synchronous work trên MainActor hoặc waits/semaphores trong UIKit/SwiftUI lifecycle.
3. Kiểm các `Task { }` được tạo từ MainActor có đang làm CPU work đồng bộ không.
4. Tách work, vẫn giữ **gating theo screen generation/account** để không áp kết quả cũ.
5. Kiểm UI sau background/foreground và memory pressure để phân biệt hang với process kill.

Không đồng nhất “async await API mất 5 giây” với main thread hang: nếu UI còn cuộn/bấm được và spinner cập nhật, vấn đề có thể là **thời gian chờ backend** và UX policy. Nếu MainActor chờ semaphore blocking thì đó mới là nghi vấn hang do cấu trúc concurrency.

### 10.6. Kiểm regression đối với crash loop

Test startup trên:

- Fresh install.
- Upgrade từ **một hoặc nhiều bản được hỗ trợ** với dữ liệu cũ.
- Offline startup, auth expired, cached config missing.
- Low storage, corrupted/incomplete but recoverable cache metadata.
- User account A logout trước crash, B login sau recovery.
- Process death bất ngờ rồi relaunch, outbox vẫn còn.

Kỳ vọng không phải “không bao giờ có lỗi”, mà là **app không vô tình crash, giữ dữ liệu bền vững, hiển thị trạng thái phục hồi an toàn hoặc từ chối thao tác nguy hiểm**.

### 10.7. Khép vòng incident

```mermaid
flowchart LR
    REPORT["Incident & scope"] --> REPRO["Reproduce with isolated fixture"]
    REPRO --> CAUSE["Root cause + supporting traces"]
    CAUSE --> FIX["Minimal correction"]
    FIX --> TEST["Unit / integration / device regression"]
    TEST --> RELEASE["Canary / phased rollout"]
    RELEASE --> METRIC{"Crash/ANR/hang metrics improved?"}
    METRIC -->|"Yes"| CLOSE["Close with evidence and prevention"]
    METRIC -->|"No"| REVISIT["Revisit hypothesis / rollback"]
    REVISIT --> REPRO
```

### 10.8. Những yếu tố cần giữ để điều tra được sau nhiều tuần

- Exact app binary version/build/commit, mapping/dSYM/NDK symbols.
- Crash/ANR/hang report ID, timestamp UTC.
- Synthetic reproduction fixture và test environment profile.
- Risk/impact/severity quyết định ở thời điểm incident.
- Code diff liên quan và regression test IDs.
- Rollout start/stop, server flags và backend API changes.
- Số liệu **trước/sau** trên cohort so sánh được; không chỉ một ảnh dashboard “xanh”.

Một khi đã fix, không xoá toàn bộ evidence để tiết kiệm dung lượng tùy tiện; lưu đủ theo retention/security policy, và loại PII/secrets ra khỏi issue logs.

## 11. Ma trận 100 tình huống chẩn đoán và regression testing

Các mã `DBG-001` đến `DBG-100` là **test objectives/checks**. Không nhất thiết mỗi mã là một unit test, và không chạy 100 thử nghiệm trên mọi PR. Chọn theo failure mode/risk; các item về symbolication, forensic artifacts, privacy hoặc release gate là **kiểm tra quy trình** cũng quan trọng như mã test.

### 11.1. Nhận dạng crash, exception và OS exit

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-001 | Android unhandled `IllegalStateException` | Classified fatal crash, giữ stack/build |
| DBG-002 | Android handled HTTP 503 | Không tính fatal crash, UI có fallback |
| DBG-003 | Android native SIGSEGV | Native signal/tombstone và ABI |
| DBG-004 | Android ANR input dispatch | OS ANR reason + main-thread evidence |
| DBG-005 | Android background/service ANR | Không dùng input timeout làm mọi loại |
| DBG-006 | iOS Swift `DecodingError` đã catch | Handled error, không gắn crash |
| DBG-007 | iOS `EXC_BAD_ACCESS` | Crash thread + binary UUID |
| DBG-008 | iOS watchdog termination | Termination reason + lifecycle timing |
| DBG-009 | iOS jetsam/low memory | OS exit/memory evidence, không đòi Swift stack |
| DBG-010 | OS bình thường kill background process | Restore logic; không tự phân loại fatal |

### 11.2. Android stack và deobfuscation

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-011 | Kotlin `first()` trên empty list | Unit returns NotFound after fix |
| DBG-012 | `!!` nil khi mở deep link | Safe UI error state/no crash |
| DBG-013 | Crash report có `Caused by` | Group causal app frame, không chỉ top frame |
| DBG-014 | Logcat nhầm PID/process | Filter đúng package/build/time |
| DBG-015 | R8 mapping khớp release build | Deobfuscated frames đáng tin |
| DBG-016 | R8 mapping sai build | Không tin tên class/line |
| DBG-017 | NDK crash arm64 | Symbolicate bằng đúng ABI/build ID |
| DBG-018 | Native library third-party crash | SDK version + vendor isolation |
| DBG-019 | Tombstone không truy cập trên device | Dùng bugreport/Play Console/approved tool |
| DBG-020 | Android app crash khi migration | Upgrade old DB fixture regression |

### 11.3. Android ANR, I/O và threading

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-021 | Main thread gọi `runBlocking` chờ mạng | Detect blocking path |
| DBG-022 | Disk read trong UI callback | StrictMode/trace + sửa I/O |
| DBG-023 | CPU JSON parse lớn trên main | Trace CPU/time, input latency giảm |
| DBG-024 | Thread lock A→B/B→A | Deterministic cycle/ordering regression |
| DBG-025 | Main thread idle waiting looper | Không gắn nhãn ANR nếu input bình thường |
| DBG-026 | Binder IPC slow | Trace binder wait/owner |
| DBG-027 | Thread pool starvation | Queue/threads diagnosis, bounded work |
| DBG-028 | Broadcast receiver xử lý dài | Correct component ANR type and fix |
| DBG-029 | Compose recomposition heavy loop | Profiling + UI response |
| DBG-030 | App có network spinner 20 giây nhưng UI responsive | UX timeout issue, không suy ANR |

### 11.4. iOS symbolication và crash classes

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-031 | Crash .ips unsymbolicated | Giữ raw report + dSYM lookup |
| DBG-032 | dSYM UUID khớp binary | Atos/Organizer symbolicate đúng |
| DBG-033 | dSYM UUID mismatch | Reject wrong symbols |
| DBG-034 | Address thuộc embedded framework | Dùng dSYM/image base của framework đó |
| DBG-035 | Swift force unwrap trap | Safe optional handling hoặc invariant |
| DBG-036 | Objective-C NSException | Không nhầm Swift Error |
| DBG-037 | iOS main actor CPU block | Instruments hang/Time Profiler evidence |
| DBG-038 | `Task { }` trên MainActor làm sync CPU work | Không assume async = background |
| DBG-039 | Startup watchdog sau migration | Verify launch responsiveness with old data |
| DBG-040 | iOS jetsam sau ba ảnh lớn | Downsampling/memory lifecycle test |

### 11.5. Async, network và dữ liệu

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-041 | Android coroutine canceled rồi catch-all | Propagate CancellationException |
| DBG-042 | Swift Task.cancel nhưng worker chưa check | Test side-effect policy |
| DBG-043 | Swift actor reentrancy làm state âm | Gate reproduces, fixed invariant |
| DBG-044 | A response tới sau B/login switch | Session-generation fence |
| DBG-045 | HTTP timeout sau server commit | Idempotency key, one logical record |
| DBG-046 | Retry tạo operation ID mới | Detect potential duplicate |
| DBG-047 | AsyncStream không finish | Test watchdog/cancellation |
| DBG-048 | Legacy continuation resume twice | Detect/fix exactly-once contract |
| DBG-049 | Network 401 refresh concurrent | Single-flight, account-safe |
| DBG-050 | Network 503 bị log thành crash | Handled error taxonomy |

### 11.6. Memory, camera, OS lifecycle

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-051 | Image 6000×4000 RGBA decode | Approx 91.55 MiB per bitmap |
| DBG-052 | Three decoded images held | Approx 274.66 MiB, budget review |
| DBG-053 | Camera callback sau view destroyed | Resource cleanup/no stale UI |
| DBG-054 | JNI local/global reference leak | NDK memory diagnostics |
| DBG-055 | GPU texture retained after scene close | Device memory profile |
| DBG-056 | App process killed in background | Offline draft restored |
| DBG-057 | Room/Core Data migration with old outbox | Data preserved |
| DBG-058 | User B sees A cache after crash/relaunch | Scoped query blocked |
| DBG-059 | iOS camera permission denied then return | No crash, correct fallback |
| DBG-060 | Android low-memory event | Adaptive cache cleanup, no unsent data loss |

### 11.7. Incident metadata và privacy

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-061 | Crash issue thiếu app build/OS | Require metadata before root-cause guess |
| DBG-062 | Stack from build 4217/mapping 4218 | Reject mismatch |
| DBG-063 | Trace ID safe but token logged | Redaction scanner rejects token |
| DBG-064 | HTTP URL chứa PII query | Sanitize path/query |
| DBG-065 | Crash logs dùng raw customer photo | Reject artifact |
| DBG-066 | Logs bùng nổ trong crash loop | Rate-limit/bounded queue |
| DBG-067 | Breadcrumbs không có operation ID | Diagnosis gap documented |
| DBG-068 | Telemetry account scope conflated | Per-account pseudonymous scope |
| DBG-069 | Bugreport chứa dữ liệu thiết bị khác | Access control/retention |
| DBG-070 | Logging bị thiếu event cuối khi crash | Không suy error absent from buffer |

### 11.8. Metrics và triage

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-071 | 80/2.000 users affected | Crash-free users 96% |
| DBG-072 | 150/10.000 sessions affected | Crash-free sessions 98.5% |
| DBG-073 | 220 crash events on 10.000 sessions | 22 events/1.000 sessions |
| DBG-074 | Một user crash 4 lần | Unique impacted user counted once |
| DBG-075 | Android ANR vs iOS hang rate | Không so mẫu số khác như cùng định nghĩa |
| DBG-076 | P0 privacy incident dù hiếm | Hard release gate |
| DBG-077 | Hotfix rollback DB incompatible | Require migration/backward compatibility plan |
| DBG-078 | Feature flag off nhưng outbox chưa gửi | Preserve pending operations |
| DBG-079 | Canary crash increases after release | Pause rollout/mitigate |
| DBG-080 | Dashboard missing from sideload build | Không suy no crashes |

### 11.9. Reproduction và test coverage

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-081 | Fresh install green nhưng upgrade crashes | Upgrade regression test |
| DBG-082 | Offline cold start and auth expired | App responsive, state safe |
| DBG-083 | Deep link stale receipt | NotFound not crash |
| DBG-084 | Input remains responsive with delayed backend | Not ANR; UX state correct |
| DBG-085 | Lock deadlock forced by two gates | Repro deterministic |
| DBG-086 | CPU sort test on real device | Input/frame latency within budget |
| DBG-087 | Camera synthetic 4K image stress | Memory stable/no fatal exit |
| DBG-088 | Process death after outbox commit | Relaunch eventual sync |
| DBG-089 | Native crash with wrong ABI symbols | Report UNSYMBOLICATED not fake frame |
| DBG-090 | Test environment lacks permissions | Fail test setup, not false product classification |

### 11.10. Release, QA và incident closure

| ID | Tình huống | Oracle |
|---|---|---|
| DBG-091 | Fix only hides exception with catch-all | Reject if data invariant still broken |
| DBG-092 | New fix has unit but not DB migration test | Coverage gap documented |
| DBG-093 | Crash rate drops in different user cohort | Do not claim causality automatically |
| DBG-094 | Canary and baseline cohorts comparable | Meaningful before/after metric |
| DBG-095 | dSYM/mapping missing on release | Release artifact gate fail |
| DBG-096 | Critical crash still reproduces after patch | Don't close incident |
| DBG-097 | Pre-release real-device hang test | Hangs/latency evidence saved |
| DBG-098 | QA uses production tokens/images | Security failure, use synthetic |
| DBG-099 | Offline draft lost after crash mitigation | Reject fix as data loss |
| DBG-100 | Incident report closed | Root cause, tests, rollout evidence, owner recorded |

### 11.11. Chọn case nào chạy ở stage nào?

```text
PR:
    Unit domain/error/cancellation guards (DBG-011, 041, 042, 043...)
    Critical migration/serialization integration tests when changed
    Static analysis/strict concurrency/linters

Merge:
    DB/network integration, representative UI error states
    Startup crash smoke on emulator/simulator

Nightly:
    Android ANR/cpu profiling on test devices
    iOS hang/memory targeted tests
    Process death and offline recovery

Pre-release:
    Old version -> new version migration on real device
    Crash/ANR/hang on OS/device clusters from telemetry
    Symbolication artifacts availability
    Rollback/feature-flag compatibility checks
```

100 mã mục tiêu không có nghĩa 100 tests luôn chạy. Test campaign cần ưu tiên đúng **mức độ tổn thất nếu lỗi lọt**, tính sẵn có của thiết bị và test cost, không tối ưu một tỷ lệ unit/UI/E2E cố định.

## 12. Bài thực hành: sáu nhánh chẩn đoán sự cố di động

### 12.1. Quy tắc dữ liệu

Sáu nhánh **A–F hoàn toàn độc lập**; không cộng crash counts, users, sessions, lượng RAM hoặc số CI lanes giữa các nhánh. Các mốc ngày giờ trong bài là **UTC** và các thông số đều là **giả định để thực hành**, không phải timeout/budget mặc định của Android/iOS.

Trong câu hỏi crash-free:

```text
CrashFreeUsers = (ActiveUsers − UniqueUsersWithCrash) / ActiveUsers
CrashFreeSessions = (Sessions − SessionsWithCrash) / Sessions
EventsPer1000Sessions = CrashEvents / Sessions × 1000
```

Một user có thể có nhiều sessions và một session có thể phát sinh nhiều crash events. Không được tự suy `crash events = affected users`.

### 12.2. Nhánh A — Tám báo cáo phải phân loại đúng

Nhóm có tám reports độc lập, mỗi report chứa bằng chứng đã xác minh:

| Report | Triệu chứng / evidence |
|---|---|
| A1 | Android `FATAL EXCEPTION: main`, `NoSuchElementException` trên app frame `loadCached()` |
| A2 | Android UI vẫn scroll, API trả 503 và spinner không chuyển error state |
| A3 | Android vitals xác nhận input-dispatch ANR, main thread đang chờ latch trong `onClick` |
| A4 | Android native signal SIGSEGV, backtrace trong camera .so library |
| A5 | iOS app kết thúc với `EXC_BAD_ACCESS`, có `Thread 8 Crashed` |
| A6 | iOS không có Swift fatal error; báo cáo OS xác nhận watchdog termination trong startup |
| A7 | iOS background app bị jetsam vì memory pressure, không có crash stack dạng Swift trap |
| A8 | Android app ở background bị OS thu hồi bình thường; khi mở lại mất draft vì app không persist |

Câu hỏi:

1. Với mỗi report A1–A8, gắn **nhóm đúng nhất**: crash exception, handled error/UX hang, Android ANR, native crash, iOS crash, watchdog, jetsam hoặc normal OS process death + restore bug.
2. Report nào **không nên tự tính như fatal exception crash** chỉ vì người dùng nói “app treo/thoát”?
3. Với A3, thứ đầu cần thu là network payload hay **main-thread/lock evidence**? Vì sao?
4. Với A5, cần giữ artifact nào để symbolicate?
5. Với A8, nên thêm regression test ở tầng nào?
6. Nếu camera .so của A4 chỉ lỗi arm64-v8a, cần loại symbol nào?

### 12.3. Nhánh B — Phân biệt users, sessions và crash events

Trong cùng **một build** và cùng khoảng báo cáo:

```text
Active users = 2,500
Users who had >=1 crash = 100

Total sessions = 12,000
Sessions who had >=1 crash = 180

Total crash events = 300
```

Giả định các số đã được dashboard deduplicate đúng theo định nghĩa trên, dữ liệu không bị thiếu hoặc sampling, các sets đều tương thích.

Câu hỏi:

1. Crash-free users là bao nhiêu %?
2. Crash-free sessions là bao nhiêu %?
3. Crash events trên 1.000 sessions là bao nhiêu?
4. Trung bình crash events **trên mỗi impacted session** bằng bao nhiêu?
5. Có được kết luận “300 người dùng bị crash” không?
6. Có được lấy `1 - 300/2.500` làm crash-free users không?
7. Khi so với build khác, cần giữ các yếu tố nào giống/được ghi rõ?

### 12.4. Nhánh C — Tính bộ nhớ để tìm nguồn camera crash

Một ảnh camera có kích thước **6.000×4.000 pixels** và trong bài giả định **decoded bitmap RGBA_8888 dùng 4 bytes/pixel**. App giữ đồng thời **3 bitmap full-resolution** cho ba màn trước, chưa tính compressed bytes, GPU texture, object overhead và các bản copy khác.

Nhóm đề xuất dùng thumbnail downsampled **1.080×720 pixels**, vẫn giả định 4 bytes/pixel, giữ tối đa **3 thumbnail**. Chỉ so bộ nhớ pixel buffers trong hai phương án, không suy memory budget cố định của iOS/Android.

Câu hỏi:

1. Một ảnh full-resolution chiếm bao nhiêu bytes và xấp xỉ bao nhiêu MiB? (`1 MiB = 1.048.576 bytes`)
2. Ba full-res bitmaps chiếm bao nhiêu bytes và MiB?
3. Một thumbnail 1.080×720 chiếm bao nhiêu bytes và MiB?
4. Ba thumbnails chiếm bao nhiêu bytes và MiB?
5. Bộ nhớ giảm bao nhiêu bytes và MiB khi thay ba full-res bằng ba thumbnails?
6. Có được kết luận giảm lượng nhớ như trên thì **chắc chắn hết jetsam/OOM** không?
7. Ngoài giảm kích thước ảnh, cần kiểm gì về lifecycle và GPU/native resources?

### 12.5. Nhánh D — Hai locks tạo một vòng chờ

Trên Android, tester thu thread dump cùng một thời điểm:

```text
Main thread:
    owns LOCK_A
    waits for LOCK_B

Worker thread:
    owns LOCK_B
    waits for LOCK_A

Both locks are non-reentrant across different threads.
No timeout or external release exists in this scenario.
```

Câu hỏi:

1. Đây là **deadlock cycle** hay chỉ hai threads chậm?
2. Nếu không ai release lock, có thread nào tiến tiếp được không?
3. Việc tăng timeout mạng từ 10 lên 60 giây có sửa vòng này không?
4. Đổi worker sang thread pool khác có tự giải quyết không?
5. Đưa ra **hai biện pháp kiến trúc** phá vòng chờ.
6. Test nào tái hiện ổn định hơn: `sleep(50ms)` hay barrier ép lock acquisition order? Vì sao?
7. Vì sao cần **toàn bộ thread dump**, không chỉ main thread?

### 12.6. Nhánh E — dSYM mismatch và kết quả A/B đến muộn

Hai câu chuyện độc lập **ngay trong nhánh E**, không cộng số liệu:

**E1 — symbolication:**

```text
iOS crash report:
    App build = 4217
    Architecture = arm64
    WarehouseApp binary image UUID = U-AAA
    Fault address = 0x100567890

Archived symbols available:
    dSYM S1: build 4217, arm64, UUID U-AAA
    dSYM S2: build 4218, arm64, UUID U-BBB
```

**E2 — stale response:**

```text
Session A, generation G11:
    request GET /forms/F-19 starts and hangs.

User logs out A; logs in B, generation G12.
A/G11 response arrives with A's private form data.

Backend rule:
    B is not authorized to read F-19.
```

Câu hỏi:

1. E1: dSYM nào được dùng và tại sao?
2. E1: trước khi symbolicate một address cần thêm thông tin gì từ Binary Images?
3. E1: có nên lấy dSYM build 4218 vì source code gần giống không?
4. E2: có được ghi A/G11 response vào B/G12 screen cache không?
5. E2: cần kết hợp những kiểm soát nào ở **ViewModel, repository/cache và backend**?
6. E2: báo cáo crash-free sessions xanh có chứng minh không có lộ dữ liệu không?
7. Với E2, test nào giúp cưỡng bức thứ tự callback sau logout?

### 12.7. Nhánh F — Canary release tăng crash và ngân sách CI

Hai cohorts được quan sát trong cùng khoảng thời gian UTC và định nghĩa sessions như nhau; để dễ tính, đề giả định sampling/collection đủ và bỏ qua khác biệt user mix:

| Cohort | Sessions | Sessions có ít nhất một crash |
|---|---:|---:|
| **Canary build 4.2** | 5.000 | 100 |
| **Baseline build 4.1** | 20.000 | 100 |

Team cũng có pipeline test fix với **3 runners độc lập**:

| Lane | Công việc | Duration |
|---|---|---:|
| L1 | Unit/regression tests | 5 phút |
| L2 | Android instrumented ANR tests | 9 phút |
| L3 | iOS simulator hang tests | 12 phút |

Overhead chung là **3 phút**, cộng **một lần sau khi các lanes hoàn tất**. Nếu một runner, lanes phải nối tiếp và overhead vẫn 3 phút. Không có dependencies/queue khác trong dữ kiện.

Câu hỏi:

1. Crash-affected session rate và crash-free sessions của **từng** cohort?
2. Canary affected-session rate lớn gấp bao nhiêu lần baseline?
3. Chênh lệch **điểm phần trăm** crash-free sessions giữa hai cohorts là bao nhiêu?
4. Có thể kết luận bản 4.2 **chắc chắn gây crash** chỉ từ hai tỷ lệ này không? Cần kiểm gì?
5. Wall-clock pipeline với ba runners và một runner?
6. Chạy song song tiết kiệm bao nhiêu phút?
7. Khi crash loop P0 bắt đầu tại canary, có nên chờ toàn bộ suite nightly rồi mới cân nhắc giảm rollout không?
8. Vì sao cần kiểm rollback compatibility nếu DB schema đã migration?

### 12.8. Bài nộp thực hành

Nhóm học viên tạo:

1. **Incident triage worksheet**: loại lỗi, evidence, app build, device/OS, affected cohort, root-cause hypotheses.
2. Một Android stack đã giải rối R8 và một iOS symbolication checklist xác minh UUID.
3. Một wait graph cho D và một timeline offline ACK loss cho E2/việc tái hiện.
4. Một Kotlin/Swift unit regression test cho lỗi input/async có thể xử lý.
5. Ít nhất **3 integration tests, 3 device/platform tests và một E2E** có lý do theo mức rủi ro.
6. Logging schema an toàn không có PII/secret và chiến lược nhóm crash signatures.
7. Kế hoạch fix/canary/rollback có dữ liệu đo và điều kiện dừng rollout.
8. Đáp án A–F với **đơn vị, mẫu số, phép tính và phân biệt các nhánh độc lập**.

## 13. Đáp án và cách tự đối chiếu

### 13.1. Nhánh A — Phân loại theo evidence, không theo lời kể

| Report | Phân loại đúng nhất | Bước tiếp theo |
|---|---|---|
| A1 | **Android Java/Kotlin fatal exception crash** | Đọc `Caused by`, app frames, account/query state |
| A2 | **Handled API 503 nhưng UI/error state không chuyển** | Kiểm timeout/retry/UX, main vẫn responsive |
| A3 | **Android ANR input dispatch** | All-thread dumps, latch/owner, trace/perfetto |
| A4 | **Native crash SIGSEGV** | Tombstone, .so unstripped symbols đúng arm64-v8a build |
| A5 | **iOS crash EXC_BAD_ACCESS** | Symbolicate đúng dSYM UUID/arm64/load image |
| A6 | **iOS watchdog termination** | Startup timeline, synchronous main work |
| A7 | **Memory-pressure jetsam** | Memory report/lifetime/camera image footprint |
| A8 | **Normal OS background process death + restore/persistence bug** | Restore from durable DB after relaunch |

Không được tự tính A2 hoặc A8 như một **fatal exception**: A2 app vẫn sống; A8 là process reclamation bình thường theo giả định nhưng có **lỗi mất draft** cần sửa. A7 là process exit do memory, phải phân loại chính xác theo công cụ và policy thay vì gộp với Swift trap; A6 cũng là OS termination khác loại.

Với A3, ưu tiên **main-thread/lock evidence**: dấu vết chờ latch mới là tín hiệu trực tiếp, network payload không đủ phân biệt ANR. Với A5 cần **crash .ips/report, Binary Images UUID, architecture, load address, app build và matching dSYM**. Với A8 cần test **persistent outbox/draft, background process death/relaunch và UI restore**. A4 cần **unstripped native symbols đúng ABI/build ID**, không dùng dSYM iOS hoặc mapping R8 Java.

### 13.2. Nhánh B — 96% crash-free users, 98,5% crash-free sessions

```text
Active users = 2,500
Users with crash = 100
Crash-free users = (2,500 - 100) / 2,500
                 = 2,400 / 2,500
                 = 0.96 = 96.00%

Total sessions = 12,000
Sessions with crash = 180
Crash-free sessions = (12,000 - 180) / 12,000
                    = 11,820 / 12,000
                    = 0.985 = 98.50%

Crash events = 300
Events per 1,000 sessions
             = 300 / 12,000 * 1,000
             = 25

Events per impacted session
             = 300 / 180
             = 1.666... ≈ 1.67.
```

Không có căn cứ để nói “300 người bị crash”: con số này là **số events**, có thể nhiều events từ cùng người dùng/phiên. Tính `1 - 300/2.500 = 88%` rồi gọi đó là crash-free users là **sai mẫu số và sai tử số**.

Khi so builds, cần đối chiếu **cùng định nghĩa users/sessions, thời gian, channel, OS/device distribution, build exposure, telemetry coverage và loại sự cố**. Một canary gồm nhiều máy đời cũ có thể có rate khác do mix thiết bị, không chỉ vì code.

### 13.3. Nhánh C — Full-res bitmap 96 MB mỗi ảnh

```text
Full-resolution:
    6,000 × 4,000 × 4 bytes = 96,000,000 bytes
    MiB = 96,000,000 / 1,048,576 ≈ 91.5527 MiB

Three full-resolution bitmaps:
    bytes = 3 × 96,000,000 = 288,000,000
    MiB ≈ 274.6582 MiB

Thumbnail:
    1,080 × 720 × 4 bytes = 3,110,400 bytes
    MiB ≈ 2.9663 MiB

Three thumbnails:
    bytes = 3 × 3,110,400 = 9,331,200
    MiB ≈ 8.8989 MiB

Reduction:
    bytes = 288,000,000 - 9,331,200
          = 278,668,800 bytes
    MiB ≈ 265.7593 MiB.
```

Đây là **mức giảm memory chỉ riêng decoded pixel buffers** theo giả định của đề, không chứng minh app chắc chắn hết jetsam/OOM. Còn GPU textures, temporary copies, compressed images, caches, memory fragmentation, thiết bị/OS memory limits và **resource lifetime**. Cần test nhiều lần mở/đóng camera, kiểm rò buffer/delegate, giới hạn cache, downsampling thật, nền/foreground và Instruments/Android memory profilers.

### 13.4. Nhánh D — Vòng chờ lock A/B là deadlock

```text
Main: holds A  -> waits for B
Worker: holds B -> waits for A

Wait graph:
Main --B--> Worker --A--> Main
```

Theo giả định **không timeout/không release từ ngoài**, cả hai không thể tiến tiếp. Tăng network timeout không liên quan; đưa worker sang thread pool khác cũng **không tự thay quan hệ sở hữu lock**. Hai hướng:

1. **Áp thứ tự lock toàn cục** (mọi code lấy A rồi B, không có nhánh lấy B rồi A), hoặc gộp state/transaction dưới một owner rõ.
2. **Không giữ lock xuyên blocking I/O/network/wait**, chia công việc thành phần đọc snapshot → I/O ngoài lock → revalidate/commit atomic, tránh synchronous wait trên main.

Test dùng **barrier/gate điều khiển thứ tự lấy lock**, không dùng sleep ngẫu nhiên. Cần toàn thread dump vì main chỉ hiện “đợi B”, còn **owner của B đang đợi A** nằm ở worker; thiếu worker sẽ khó xác định vòng chờ.

### 13.5. Nhánh E — UUID đúng và không cho A/G11 ghi vào B/G12

**E1:** chọn **dSYM S1** vì cùng build 4217, architecture arm64 và UUID U-AAA. Cần lấy **image load address và exact fault address**, cùng binary image thuộc đúng module từ crash report để dùng symbolication tương ứng. **Không dùng S2** dù source gần giống: UUID khác cho biết debug symbols không khớp binary, có thể gán sai function/line.

**E2:** response A/G11 **không được** cập nhật màn/cache của B/G12. Cần:

1. **ViewModel/UI:** request generation và current account check; cancel/ignore stale response sau logout.
2. **Repository/cache:** key theo account/tenant; kết quả cũ không được viết vào namespace B, outbox giữ đúng owner.
3. **Backend:** xác thực mỗi request và authorize quyền đọc F-19 theo account, **không tin client giữ dữ liệu đúng**.
4. **Test:** gated fake cho response A đến sau B login, repository integration test và một device/E2E account switch/deep link.

Crash-free sessions hoàn toàn có thể **100%** trong lúc dữ liệu A bị lộ cho B; độ ổn định không chứng minh **bảo mật hay đúng nghiệp vụ**.

### 13.6. Nhánh F — Canary rate cao gấp bốn, 15 phút CI song song

```text
Canary build 4.2:
    affected session rate = 100 / 5,000 = 2.00%
    crash-free sessions = 98.00%

Baseline build 4.1:
    affected session rate = 100 / 20,000 = 0.50%
    crash-free sessions = 99.50%

Relative affected-session rate:
    2.00% / 0.50% = 4 times baseline.

Difference in crash-free sessions:
    99.50% - 98.00% = 1.50 percentage points
    (canary lower by 1.50 pp).

CI with three independent runners:
    overhead 3 + max(5, 9, 12)
    = 3 + 12 = 15 minutes

CI with one sequential runner:
    overhead 3 + 5 + 9 + 12
    = 29 minutes

Saved by parallelism:
    29 - 15 = 14 minutes.
```

Tỷ lệ canary cao hơn là **tín hiệu nghiêm trọng cần triage**, nhưng **không chứng minh tuyệt đối nhân quả** nếu cohorts khác thiết bị/OS, feature flag, thời điểm, network hoặc sampling. Cần phân tích symbolicated crash signatures, first-seen build, OS/device mix, upgrade path và related server changes.

Với **crash loop P0 đang diễn ra**, cần **đánh giá dừng/giảm rollout, kill switch hoặc hotfix an toàn ngay**, không phải ngồi đợi nightly rồi mới bảo vệ người dùng. Tuy nhiên rollback phải xét **DB schema và backend compatibility**: binary cũ có thể không mở được DB đã được bản mới migrate. Biện pháp giảm tác động phải bảo vệ offline drafts/outbox trước tiên.

### 13.7. Tự kiểm nhanh

1. “Unhandled Android exception và HTTP 503 đã xử lý đều là crash.” — **Sai**.
2. “iOS không hiển thị Android ANR dialog nên không bao giờ bị hang.” — **Sai**.
3. “Mapping R8 hoặc dSYM của build gần giống cũng dùng được.” — **Sai**, phải exact matching.
4. “Main thread ở trạng thái Waiting luôn nghĩa là ANR.” — **Sai**.
5. “Tăng timeout sẽ giải quyết mọi deadlock.” — **Sai**.
6. “Crash-free users có thể tính từ total crash events/active users.” — **Sai**.
7. “Không có crash không bảo đảm không lộ dữ liệu hoặc không mất outbox.” — **Đúng**.
8. “Client cancel bảo đảm server chưa commit.” — **Sai**.
9. “Ảnh camera 6.000×4.000 decoded ở 4 bytes/pixel khoảng 96 MB.” — **Đúng** theo giả định, nhưng **MB ≠ MiB**.
10. “Dừng rollout trên store có nghĩa mọi app version lỗi đã được xóa khỏi máy.” — **Sai**.

## 14. Anti-patterns: những cách debug làm mất tín hiệu hoặc gây thêm lỗi

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Mọi lời báo “app treo” đều gọi là crash | Phân loại và ưu tiên sai | Tách exit, ANR/hang, spinner, handled error |
| Chỉ đọc top frame của exception | Bỏ mất `Caused by`/dependency | Đọc causal chain, app frames, timeline |
| Thấy `NetworkTimeout` gần crash thì đổ lỗi backend | Có thể chỉ là sự kiện song song | Liên kết request/result/uncaught path |
| Đo crash-free users từ tổng crash events | Một user có nhiều events bị đếm lặp | Dùng unique affected users |
| So Android ANR với iOS hang bằng một % không nguồn | Mẫu số không tương đương | Ghi rõ metric definition/source/cohort |
| Crash dashboard không có record nên tuyên bố không lỗi | Data collection không đủ/không hỗ trợ build | OS logs, test devices, multiple sources |
| Đọc stack R8 mà không dùng mapping | Frames bị obfuscate khó hiểu | Exact build mapping/retrace |
| Dùng mapping từ release mới nhất cho release cũ | Tên class/line có thể sai | Artifact matching theo build |
| dSYM không cùng UUID nhưng vẫn symbolicate | Gán sai function/code location | Verify UUID + architecture/image |
| Đọc hex address iOS như function name | Không có ý nghĩa nhân quả | dSYM/atos/Xcode symbolication |
| Xem iOS jetsam như Swift fatalError | Không tìm được dấu vết memory | OS exit/memory evidence |
| iOS UI đứng nên tìm Android ANR dialog | Sai OS terminology | Hangs/watchdog/MetricKit/Instruments |
| Android main thread ở Waiting nên tự kết luận deadlock | Looper idle cũng chờ | Context ANR + owner/wait graph |
| Chỉ xem main thread khi deadlock | Không biết lock owner | All-thread dump/scheduling trace |
| Tăng timeout network để sửa deadlock | Vòng chờ vẫn tồn tại | Phá lock cycle/restructure work |
| Dùng `runBlocking` trong UI callback để “đợi kết quả chắc chắn” | ANR/block main | Nonblocking API + state machine |
| Tạo `Task { }` nhưng giữ CPU work trên MainActor | UI hang vẫn xảy ra | Tách pure CPU khỏi actor, measure |
| Lạm dụng `Task.detached` để né actor checks | Lost context/data race | Explicit ownership/Sendable/isolation |
| `suspend` nghĩa tự chạy off main | Synchronous CPU/IO vẫn có thể block | Correct dispatcher/nonblocking I/O |
| Catch mọi exception rồi trả success | Che invariant hỏng, dữ liệu sai | Typed error/NotFound, safe UI state |
| Bắt cả cancellation rồi retry | Work sau logout/cancel | Propagate cancellation, bounded retry |
| Client cancel nghĩa backend rollback | Có thể đã commit | Stable idempotency key + reconcile |
| Crash do `first()` được sửa bằng lấy row bất kỳ | Rò dữ liệu tài khoản khác | Scoped query + NotFound |
| Chỉ test fresh install | Migration crash vẫn lọt | Upgrade old DB fixture |
| Dùng destructive migration tùy tiện | Mất offline drafts/outbox | Safe schema migration/backup policy |
| App bị OS kill nên coi là bug của hệ điều hành | Restore bug chưa được sửa | Persist/resume/UX recovery |
| Coi WorkManager/BGTaskScheduler phải fire đúng phút | False failure và scheduler misuse | Eventual state/OS-appropriate background policy |
| OOM ảnh được sửa bằng “tăng heap” một cách chung | Vẫn còn cache/leak/copy | Downsample/lifecycle/memory profile |
| Giữ 3 ảnh 6.000×4.000 trong UI thumbnails | Memory surge | Thumbnail decoding + bounded cache |
| Không release camera/native buffers | Leak, crash sau nhiều lần mở màn | Ownership/lifecycle test |
| Nhìn CPU% thấp nên loại bỏ hang | Main có thể blocked chờ lock/binder | Thread states/scheduling graph |
| Spinner chạy trơn thì kết luận request tốt | Backend có thể timeout vô hạn | Request timeline + bounded UX waiting |
| Crashlytics/nonfatal record cho mọi retry offline | Dashboard tràn noise | Rate limit/event taxonomy |
| Ghi full HTTP body/token để debug | Rò bí mật và dữ liệu khách | Structured redacted breadcrumbs |
| Ghi ảnh camera thật vào crash attachment | Lộ dữ liệu người dùng | Synthetic fixtures/consent policy |
| Upload bugreport public | Lộ metadata thiết bị và app khác | Private access/redaction/retention |
| Một crash signature chung cho mọi NPE | Ẩn nhiều root causes khác nhau | Group causal symbolicated app frames |
| Mỗi stack build khác nhau được coi là một bug độc lập | Phình issue, miss common root | Normalize grouping + review |
| Đổi nhiều feature cùng lúc để sửa bug | Khó xác minh điều gì hiệu quả | Minimal reversible fix + targeted tests |
| Reproduce bằng account production | Nguy cơ giao dịch/dữ liệu thật | Test tenant/synthetic fixtures |
| Stress tạo ANR/OOM không giới hạn trên shared CI | Làm hỏng hạ tầng, che dữ liệu | Isolated bounded tests |
| Chỉ thêm E2E dài cho mọi incident | Suite chậm và flaky | Root-cause unit/integration + sentinel device |
| Chỉ unit test fake DB để xác nhận migration | Không kiểm schema thật | Persistent migration fixtures |
| Regression test xanh trên simulator, bỏ real device | Native/OEM/memory khác | Representative real-device tests |
| Dừng canary rồi giả người dùng đã hết lỗi | App đã cài vẫn đang chạy | Monitor existing cohort, hotfix/flag |
| Rollback binary khi DB backward incompatible | Có thể tạo crash loop mới | Compatibility/forward-recovery plan |
| Tuyên bố “fixed” ngay khi PR merged | Chưa đo ảnh hưởng sản phẩm | Canary/metrics + support signal |
| Không lưu build commit/mapping/dSYM | Không symbolicate được tuần sau | Release artifact retention gate |

### 14.1. Tại sao “thêm try/catch” không phải thuốc chung?

Một `try/catch` hữu ích khi **lỗi có thể dự kiến, xử lý an toàn và có fallback** (ví dụ cache rỗng, HTTP timeout, JSON không hợp lệ). Nó không khôi phục bộ nhớ đã bị native use-after-free, không phá deadlock, không làm main thread responsive và không biến transaction server đã commit thành rollback.

Nếu một invariant quan trọng thật sự bị vi phạm, cần báo fail an toàn, giữ dữ liệu để chẩn đoán và sửa nguồn. Catch rồi trả object rỗng như thành công có thể làm UI hiển thị “Đã đồng bộ” dù outbox chưa hề gửi, hậu quả nghiêm trọng hơn crash rõ ràng.

### 14.2. Tại sao “tăng timeout” có thể phản tác dụng?

Với network UX, **timeout quá ngắn** có thể gây retry thừa; **timeout vô hạn** làm spinner không thoát. Với deadlock, tăng timeout chỉ kéo dài thời gian chờ. Với ANR, nếu main thread bị chặn trong lời gọi đồng bộ, tăng network timeout có thể kéo dài ANR. Hãy biết rõ timeout thuộc **network client, backend SLA, OS component hay CI watchdog** trước khi chỉnh.

### 14.3. Khi nào không nên restart app ngay?

Trong lab/test device, reboot/restart app quá sớm có thể mất thread state, ring-buffer logs hoặc trạng thái contention. Trước khi restart, lưu các bằng chứng an toàn còn có thể thu và không chứa PII. Trong production, ưu tiên phục hồi trải nghiệm và giảm rủi ro, không yêu cầu người dùng chịu đựng app treo chỉ để thu forensic dump.

## 15. Checklist triển khai và release

### 15.1. Phân loại sự cố

1. [ ] Tách fatal crash, handled error, Android ANR, iOS hang/watchdog, low-memory exit và OS process death.
2. [ ] Ghi chính xác platform/OS/app version/build/commit.
3. [ ] Ghi screen/action/lifecycle và UTC timestamp của sự cố.
4. [ ] Có thông tin foreground/background, network state, device model.
5. [ ] Đã kiểm causal chain/threads/OS exit reason, không suy từ tên exception.
6. [ ] Có source-of-truth cho từng loại metric và định nghĩa mẫu số.
7. [ ] Crash loop/data loss/privacy có ưu tiên blocker phù hợp.
8. [ ] Mỗi incident có owner, severity, impact và mitigation option.

### 15.2. Android crash và ANR

9. [ ] Logcat và crash buffer được thu khi tái hiện (nếu có quyền).
10. [ ] Exception stack có `Caused by` và frames ứng dụng.
11. [ ] R8 mapping khớp exact app build/variant.
12. [ ] NDK symbols khớp ABI/build ID cho native crashes.
13. [ ] Tombstone/bugreport được bảo vệ và chỉ dùng nơi được phép.
14. [ ] ANR reason/type được xác nhận, không tự áp một timeout chung.
15. [ ] Main thread stack được đối chiếu với blocked owners/worker threads.
16. [ ] StrictMode/Perfetto/profiler được dùng khi nghi I/O/CPU trên main.
17. [ ] Có kiểm blocking `runBlocking`/disk I/O trong UI callbacks.
18. [ ] Mọi work CPU/IO nặng có thread/dispatcher policy rõ.
19. [ ] Lifecycle/WorkManager không phụ thuộc timing OS cố định.
20. [ ] Android vitals/AppExit evidence được đối chiếu khi có.

### 15.3. iOS crash, hang và memory

21. [ ] Có crash `.ips`/Xcode Organizer hoặc device evidence theo quyền.
22. [ ] Kiểm Exception Type, termination reason, triggered thread.
23. [ ] dSYM đúng UUID, architecture và binary image.
24. [ ] Embedded frameworks có symbols riêng nếu cần.
25. [ ] Không đoán line numbers từ mismatched symbols.
26. [ ] Time Profiler/Hangs dùng để kiểm MainActor/main thread work.
27. [ ] Không giả Swift `Error` đã catch là fatal crash.
28. [ ] Watchdog/jetsam được phân loại bằng OS evidence.
29. [ ] Memory allocations/leaks được kiểm trên thiết bị representative.
30. [ ] MetricKit diagnostics được coi là bổ sung, không bắt buộc realtime.
31. [ ] Task cancellation và actor reentrancy có policy/test đúng.
32. [ ] Scene/launch/background state không bị chặn bởi remote dependency đồng bộ.

### 15.4. Data, offline và cross-account safety

33. [ ] Outbox/local drafts có persistent transaction và migration tests.
34. [ ] App restore được sau normal process death và abnormal exit.
35. [ ] Server requests có idempotency/correlation IDs an toàn khi cần.
36. [ ] Client retry sau mất ACK không tạo bản ghi nghiệp vụ trùng.
37. [ ] Account A callback không được viết B UI/cache sau logout.
38. [ ] Stale deep links/records missing được xử lý NotFound, không crash.
39. [ ] Token/session refresh được scoped theo account và có concurrency test.
40. [ ] Crash mitigation/feature flag không tự xóa unsent data.
41. [ ] Không dùng fallback “success” khi backend/data invariant chưa đạt.
42. [ ] Camera/bitmap/cache resources được giải phóng theo lifecycle.

### 15.5. Logs, privacy và observability

43. [ ] Log schema tách severity, category, traceId, operation/state.
44. [ ] Không log token, raw PII, customer photos hoặc payment secrets.
45. [ ] Crash/ANR/bugreport artifacts có access control và retention.
46. [ ] Telemetry sampling/rate limits chống crash loops gây bão logs.
47. [ ] Breadcrumbs phản ánh trạng thái nhưng không chứa payload nhạy cảm.
48. [ ] Mỗi metric có rõ users/sessions/events/OS definitions.
49. [ ] Crash-free users/sessions tính theo unique impacted counts đúng.
50. [ ] Dashboard release/device groups phân biệt canary và baseline.

### 15.6. Kiểm thử và phát hành

51. [ ] Reproduce case có fixture, steps, OS/device, expected outcome.
52. [ ] Các race/deadlock có deterministic gate, không chỉ sleep.
53. [ ] Unit regression test nằm sát root cause.
54. [ ] DB/network integration test kiểm transaction/contract thật khi cần.
55. [ ] Device tests kiểm responsiveness, memory, camera, upgrade path.
56. [ ] Fresh install và upgrade-from-old-data được test riêng.
57. [ ] Mapping/dSYM/native symbols được lưu cùng release artifacts.
58. [ ] Crash/ANR/hang release blockers có owner và status rõ.
59. [ ] Canary/phased rollout có criteria pause/rollback/hotfix.
60. [ ] DB/backend compatibility được kiểm trước rollback.
61. [ ] Sau fix có before/after metrics trên cohorts so sánh hợp lý.
62. [ ] Root cause, test case IDs và preventive action được ghi vào postmortem.

## 16. Runbook mẫu: từ sự cố thực tế đến xác minh bản sửa

### 16.1. Tình huống “crash khi mở phiếu sau nâng cấp”

```text
Symptoms:
    Android 4.2.1 exits while opening existing receipt.

Evidence:
    FATAL EXCEPTION main
    ReceiptRepository.loadCached() calls first() on empty list.
    Only reproducible on upgrade from schema v7 to v8.

Hypothesis:
    Migration/key scoping causes old receipt query to return empty.

Investigation:
    Compare DB contents before/after upgrade with synthetic fixture.
    Inspect accountKey and receiptId mapping.
    Verify repository returns NotFound for genuinely missing records.

Fix:
    Correct safe migration and account-scoped query.
    Replace unsafe first() with domain NotFound state.

Verification:
    Unit empty-list+cross-account tests.
    DB migration fixture v7 -> v8 test.
    Device upgrade/relaunch with 50 pending offline forms.

Rollout:
    Canary build + crash signature and draft-preservation metrics.
```

Đừng chỉ sửa `first()` thành `firstOrNull()` rồi xong: nếu migration làm **mất 50 phiếu** thì màn không crash nữa nhưng vẫn có data loss. Cần một **oracle về dữ liệu trước/sau**.

### 16.2. Tình huống “app đứng khi bấm Lưu”

```text
Evidence:
    Android vitals reports input-dispatch ANR.
    Main thread waits on CountDownLatch inside Save callback.
    Worker processing sync request waits on DB mutex.

Questions:
    Who owns DB mutex?
    Is there a lock-ordering cycle or just long I/O?
    Why does UI have to wait synchronously for remote commit?

Remediation:
    Persist local form + outbox atomically.
    Return responsive PENDING state to UI.
    Schedule nonblocking sync with bounded retries.

Acceptance:
    Input stays responsive under 503/timeout.
    Outbox survives process death.
    Server stores one logical operation per idempotency key.
```

**Cẩn trọng:** nếu biểu hiện ban đầu chỉ là spinner và không có OS ANR evidence, đừng khai báo “đã fix ANR”; có thể là lỗi loading/error state. Trong bản report, nên nói **“giảm synchronous main-thread blocking và giải quyết UI wait”** cho đến khi xác minh ANR signature thực.

### 16.3. Tình huống “iOS sập khi giải mã ảnh camera”

```text
Evidence:
    EXC_BAD_ACCESS / SIGSEGV, Thread 8 Crashed.
    Binary Images shows arm64 UUID.
    Symbologized frame in native image processing.
    Memory footprint spikes during multiple captures.

Hypotheses:
    use-after-free / invalid pointer ownership
    image allocation spike
    third-party SDK ABI regression

Actions:
    match dSYM and framework symbols exactly
    reproduce with synthetic images and repeated session cycles
    collect Instruments allocations/trace
    inspect memory ownership and callback lifetime

Guard:
    targeted unit/native tests
    real-device camera/large-image tests
    release candidate metrics after fix
```

**EXC_BAD_ACCESS không tự chứng minh memory pressure jetsam**: đó là hai kiểu evidence khác nhau. Một app có thể đồng thời có memory leak và use-after-free, nên cần phân biệt qua crash report, memory history và reproduction.

### 16.4. Một runbook cần chứa quyết định có thể đảo ngược

Với incident đang diễn ra:

1. **Detect:** crash/ANR/hang spike, support tickets hoặc alert.
2. **Scope:** app build, feature, platform, device/OS, account segment.
3. **Protect:** dừng tăng rollout/disable feature flag an toàn/giữ dữ liệu.
4. **Preserve evidence:** raw report + symbols + privacy-safe timeline.
5. **Diagnose:** một vài hypotheses có điều kiện bác bỏ rõ.
6. **Reproduce:** isolated fixture, test đúng platform/timing.
7. **Fix:** minimal safe change, không làm lost data/permission bypass.
8. **Verify:** regression suite + target device + migration compatibility.
9. **Release:** canary/hotfix/phased rollout, có rollback/feature flag plan.
10. **Learn:** postmortem, test gaps, monitor và owner.

**Ai có quyền bật/tắt release** cần được quyết định trước khi có P0: không để developer phải tự suy đoán khi dashboard báo spike vào cuối tuần. Đồng thời tránh tự động rollback khi điều đó có thể làm app cũ không đọc được DB đã migration; mitigation phải xét compatibility.

### 16.5. Android StrictMode hỗ trợ phát hiện I/O trên main trong debug

Một ví dụ gắn trong **debug-only startup/config**, không bật mọi policy/penalty cho mọi người dùng production:

```kotlin
import android.os.StrictMode

fun enableDebugThreadDiagnostics() {
    val policy = StrictMode.ThreadPolicy.Builder()
        .detectDiskReads()
        .detectDiskWrites()
        .detectNetwork()
        .penaltyLog()
        .build()

    StrictMode.setThreadPolicy(policy)
}
```

Hàm đặt **ThreadPolicy của thread hiện tại**, vì thế khi cần phát hiện main-thread operations phải gọi từ main thread trong debug environment. StrictMode phát hiện một số thao tác chính sách đã bật, **không bảo đảm tìm mọi lock/CPU ANR**, và `penaltyLog()` không tự ngăn lỗi. Có thể bổ sung trace sections và Perfetto để tìm nguyên nhân scheduling.

### 16.6. Swift XCTest ví dụ chẩn đoán lỗi không crash

```swift
import XCTest

final class ReceiptLoaderTests: XCTestCase {
    func testOfflineBecomesUnavailableState() async {
        let sut = ReceiptLoader(
            load: { throw ReceiptLoadError.offline }
        )
        let result = await sut.resolve()
        XCTAssertEqual(result, .unavailable)
    }

    func testForbiddenDoesNotLeakData() async {
        let sut = ReceiptLoader(
            load: { throw ReceiptLoadError.forbidden }
        )
        let result = await sut.resolve()
        XCTAssertEqual(result, .denied)
    }
}
```

Hai tests chứng minh **handled error mapping** ở tầng domain, không chứng minh UI không bị hang nếu production load chạy đồng bộ trên MainActor, và không thay backend authorization test. Với lỗi iOS liên quan memory/native, cần Instruments/device testing chứ không chỉ assert Swift Error.

## 17. Tài liệu chính thức và lưu ý về phiên bản

Các nguồn dưới đây dành để tra API, phân loại sự cố và công cụ, không phải cam kết rằng mỗi loại báo cáo luôn có cùng trường trên mọi OS. Khi sản phẩm cập nhật **Android target SDK, Play Console metrics, iOS SDK, Xcode, Swift/NDK**, phải đọc lại tài liệu/behavior tương ứng trước khi đưa ngưỡng hoặc quy trình vào release gate.

| Chủ đề | Tài liệu tham khảo |
|---|---|
| Android ANR và điều tra nguyên nhân | [Android Developers — ANRs](https://developer.android.com/topic/performance/vitals/anr) |
| Android crash và triage | [Android Developers — Crashes](https://developer.android.com/topic/performance/vitals/crash) |
| Android vitals metrics | [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals) |
| Android `ApplicationExitInfo` | [Android API — ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo) |
| Logcat và adb | [Android Studio — View logs with Logcat](https://developer.android.com/studio/debug/logcat) |
| Android system tracing/Perfetto | [Android Developers — System tracing](https://developer.android.com/topic/performance/tracing) |
| Android StrictMode | [Android API — StrictMode](https://developer.android.com/reference/android/os/StrictMode) |
| Android NDK crashes | [Android Developers — Debug native crashes](https://developer.android.com/ndk/guides/ndk-stack) |
| Android R8 retrace | [Android Developers — Retrace obfuscated stack traces](https://developer.android.com/build/shrink-code) |
| Android memory analysis | [Android Developers — Memory](https://developer.android.com/topic/performance/memory) |
| Apple crash reports và device logs | [Apple — Diagnosing issues using crash reports and device logs](https://developer.apple.com/documentation/xcode/diagnosing-issues-using-crash-reports-and-device-logs) |
| Apple crash report analysis | [Apple — Analyzing a crash report](https://developer.apple.com/documentation/xcode/analyzing-a-crash-report) |
| Apple symbolication | [Apple — Adding identifiable symbol names to a crash report](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report) |
| Apple exception categories | [Apple — Understanding the exception types in a crash report](https://developer.apple.com/documentation/xcode/understanding-the-exception-types-in-a-crash-report) |
| iOS responsiveness/Hangs | [Apple — Analyzing responsiveness issues in your app](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-app) |
| Apple performance diagnostics | [Apple — MetricKit](https://developer.apple.com/documentation/metrickit) |
| Apple Instruments profiling | [Apple — Instruments](https://developer.apple.com/documentation/xcode/instruments) |
| Swift Concurrency/cancellation | [The Swift Programming Language — Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/) |
| Apple logging và privacy | [Apple — Logging](https://developer.apple.com/documentation/os/logging) |

**Giới hạn cần nhớ:** crash logs, Android vitals, MetricKit, Xcode Organizer và crash SDKs có **sampling/collection policy khác nhau**. ANR timeouts, watchdog termination, memory ceilings và các loại exit reasons thay đổi theo OS/device/state. Không đưa một ngưỡng học tập vào CI/incident policy mà không có phép đo và xác nhận cho platform target.

## 18. Kết luận

**Chẩn đoán crash, exception và lỗi không phản hồi** là công việc nối **triệu chứng người dùng → bằng chứng OS/runtime → trạng thái ứng dụng → giao dịch dữ liệu/backend → nguyên nhân gốc → regression test → xác minh rollout**. Android cần phân biệt Java/Kotlin crash, native tombstone và ANR với all-thread/Perfetto evidence; iOS cần phân biệt crash report đã symbolicate đúng dSYM, MainActor hang, watchdog, jetsam và process death bình thường. Một exception đã được xử lý không tự là crash; spinner không thoát không tự là ANR.

Lỗi đã được sửa đáng tin khi **test tái hiện đúng failure mode**, không làm mất dữ liệu/vi phạm quyền, và **số liệu trên cohorts so sánh được cải thiện** sau canary hoặc hotfix. Từng release phải giữ mapping/R8 symbols, dSYM/UUID, release build metadata và telemetry an toàn; mọi team cần runbook giảm tác động trước khi xảy ra crash loop P0.

**Điểm cần nhớ:** **Không sửa từ cảm giác “app sập/treo”; hãy phân loại đúng, thu đúng stack/trace/exit reason, liên kết timeline và kiểm invariant còn đúng sau fix.** Crash-free rate cao là tín hiệu hữu ích, nhưng ứng dụng còn cần đáp ứng tốt, phục hồi sau process death, bảo vệ dữ liệu offline và không lộ thông tin giữa các tài khoản.









