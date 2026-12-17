# Giữ receiver ngắn gọn và chuyển công việc dài sang cơ chế phù hợp

> **Chương:** Service và receiver  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose; tổ chức màn hình bằng ViewModel/luồng dữ liệu, dùng Room lưu ghi chú, đồng bộ ngoại tuyến qua WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành lên Google Play.

Một ứng dụng sổ tay Android cần biết rằng **gói ứng dụng vừa được cập nhật**, hoặc nhận một sự kiện **BroadcastReceiver** khác để kiểm tra những ghi chú còn chờ đồng bộ. Nếu viết toàn bộ vòng lặp đọc Room, gọi REST API, retry và cập nhật giao diện ngay trong `onReceive()`, kết quả thường là **ANR, tác vụ bị dừng giữa chừng, bỏ sót dữ liệu hoặc vi phạm giới hạn chạy nền**.

Mô hình tốt hơn là: **receiver nhận và xác định tín hiệu thật nhanh → lập lịch công việc phù hợp → trả về ngay**. Dữ liệu nghiệp vụ được lưu bền vững trong Room; WorkManager đọc outbox và thực hiện đồng bộ khi có điều kiện. Nếu có yêu cầu khác — tác vụ tức thời gắn với màn hình, báo thức đúng giờ hay tác vụ foreground do người dùng khởi tạo — ta chọn cơ chế khác, chứ không cố gắn mọi việc dài vào một receiver hoặc service.

Bài học tập trung vào ranh giới giữa **nhận broadcast**, **xử lý ngắn** và **xử lý dài**, cùng ví dụ Kotlin/Jetpack Compose, Room, WorkManager, kiểm thử và các hạn chế phiên bản Android.

> **Phạm vi ví dụ:** ứng dụng NotePocket (giả định) có bảng Room chứa ghi chú và hàng đợi đồng bộ. Receiver ví dụ nhận sự kiện hệ thống `ACTION_MY_PACKAGE_REPLACED` sau khi **chính gói ứng dụng** được cập nhật và yêu cầu quét các operation còn chờ. WorkManager vốn đã có khả năng lập lịch bền vững và phục hồi qua các tình huống hệ thống hỗ trợ; **không nhất thiết phải đăng ký receiver cập nhật/khởi động chỉ để WorkManager tiếp tục chạy**. Ở đây receiver là ví dụ minh họa một tín hiệu phụ có ích cho **reconciliation/catch-up**, không phải yêu cầu bắt buộc của mọi ứng dụng. Một số lớp repository/DI được trình bày như các thành phần mẫu, cần ghép vào schema và backend của dự án thật; không thay migration của Room bằng cách tạo mới database khi đã có dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `BroadcastReceiver`, `Service`, `Foreground Service`, coroutine, `WorkManager`, `JobScheduler` và `AlarmManager` theo vòng đời, điều kiện, thời điểm thực thi.
2. Giải thích vì sao `onReceive()` không phải nơi chạy network, Room migration nặng hoặc vòng lặp retry.
3. Nêu giới hạn xử lý broadcast, hiểu `goAsync()` vẫn phải gọi `PendingResult.finish()` và không phải giấy phép chạy nền vô thời hạn.
4. Viết receiver xác minh `Intent.action` rồi enqueue `OneTimeWorkRequest` có network constraint, unique work và backoff.
5. Nêu giới hạn `enqueueUniqueWork()`: yêu cầu gửi lên lịch khác với “Worker đã chạy” và “backend đã xác nhận”.
6. Dùng Room outbox để giữ dữ liệu cần đồng bộ khi app bị dừng ngay sau receiver hoặc giữa request.
7. Phân biệt receiver đăng ký trong manifest với receiver đăng ký động theo vòng đời và cấu hình `android:exported`/flags đúng.
8. Không dựa vào các implicit broadcast bị hạn chế từ Android 8+ và không dùng manifest `CONNECTIVITY_ACTION` để tự thức dậy đồng bộ.
9. Chọn foreground service **chỉ khi loại tác vụ và điều kiện thực sự cho phép**, có xét hạn chế Android 12+, Android 14+ và Android 15+.
10. Viết kiểm thử cho broadcast nhanh, trùng sự kiện, receiver crash, mất mạng, process death, idempotency, đổi tài khoản và hành vi UI.
11. Xác định lỗi ANR/worker không chạy từ Logcat và WorkManager diagnostics mà không phỏng đoán “receiver đã nhận nghĩa là xong”.
12. Hoàn thành bài thực hành lựa chọn cơ chế và thiết kế pipeline broadcast → WorkManager → Room.

## 1. Bài toán: sự kiện chỉ là tín hiệu, không phải nơi thực thi hết công việc

Ứng dụng NotePocket có hai ghi chú chưa đồng bộ vì thiết bị từng mất mạng:

| Ghi chú | Local ID | Trạng thái Room | Operation chờ gửi |
| --- | --- | --- | --- |
| “Ôn Kotlin” | `local-17` | Đã lưu trên máy, `localRevision=2` | `op-17-r2` |
| “Học Compose” | `local-18` | Đã lưu trên máy, `localRevision=1` | `op-18-r1` |

Sau khi người dùng cập nhật ứng dụng, Android gửi `Intent.ACTION_MY_PACKAGE_REPLACED` cho ứng dụng. Receiver có thể nhận thông báo để yêu cầu kiểm tra lại outbox. Nhưng sự kiện này **không bảo đảm lúc đó có mạng** và cũng không có nghĩa nên upload ngay trong `onReceive()`.

```mermaid
sequenceDiagram
    participant OS as Android
    participant RX as BroadcastReceiver
    participant WM as WorkManager
    participant DB as Room + outbox
    participant API as Server
    OS->>RX: ACTION_MY_PACKAGE_REPLACED
    RX->>WM: enqueueUniqueWork(notes-sync)
    RX-->>OS: onReceive() trả nhanh
    Note over WM,API: Có thể đợi mạng/hệ thống cấp lịch
    WM->>DB: Đọc pending operations
    DB-->>WM: op-17-r2, op-18-r1
    WM->>API: Gửi op-17-r2 (idempotent)
    API-->>WM: ACK op-17-r2
    WM->>DB: Xóa đúng op đã ACK
    WM->>API: Gửi op-18-r1
    API-->>WM: ACK op-18-r1
    WM->>DB: Xóa đúng op đã ACK
```

**Kết quả cần đảm bảo:** ngay cả khi receiver trả về trước khi mạng hoạt động, ghi chú **vẫn nằm trong Room**; WorkManager không coi enqueue là ACK, và UI Compose vẫn cho người dùng sửa/lưu ghi chú ở địa phương.

### Phản mẫu gây ANR hoặc mất công việc

```kotlin
// SAI: không dùng đoạn này làm receiver production.
class WrongReceiver(
    private val remote: NotesApi
) : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
            // Giả sử blockingCall là một request HTTP đồng bộ.
            val results = remote.blockingCall()
            for (result in results) {
                Thread.sleep(1000) // Khóa main thread mỗi lần retry.
            }
        }
    }
}
```

Đây là **pseudocode phản mẫu**, không phải class có thể tạo tự động từ manifest (constructor cần dependency). Những lỗi chủ yếu: gọi mạng và `Thread.sleep` trên main thread, không có timeout đúng nghiệp vụ, không có lưu bền vững, vi phạm thời gian xử lý receiver và không có retry an toàn khi process bị kill. Không dùng `StrictMode` hay tăng timeout để “chữa” kiến trúc này.

## 2. Vòng đời BroadcastReceiver và giới hạn thực thi

Khi Android chuyển một broadcast tới receiver, framework gọi `onReceive(context, intent)`. Với cách xử lý thông thường, lời gọi chạy trên **main thread** của process và cần **trả về nhanh**. Receiver không phải một Service dài hạn: Android có thể xem tiến trình không còn cần thiết để duy trì công việc receiver sau khi `onReceive()` trả về.

### 2.1. Không có “thời gian không giới hạn”

Theo [Android BroadcastReceiver API](https://developer.android.com/reference/android/content/BroadcastReceiver), quy tắc thực hành là broadcast receiver chỉ nên chạy trong **khoảng thời gian rất ngắn, thường ở mức dưới 10 giây**. Các dạng broadcast không phải foreground có thể được hệ thống cho thời gian dài hơn trong một số điều kiện, nhưng **không được dựa vào phần thời gian cộng thêm như một SLA**. Với main thread, chỉ vài giây xử lý blocking đã đủ làm giao diện bị giật và có nguy cơ ANR.

Ví dụ công việc **không nên đặt trong `onReceive()`**:

- Gửi toàn bộ ghi chú lên server, kể cả POST từng ghi chú và thử lại nhiều lần.
- Truy vấn Room hàng chục nghìn bản ghi hoặc chạy migration/compact database.
- Đọc/ghi tệp lớn, mã hóa hàng trăm MB ảnh, upload/download file.
- Chờ mạng phục hồi, chờ người dùng đăng nhập, chờ ứng dụng được cấp quyền.
- Chạy vòng lặp `while (true)`, `Thread.sleep` hoặc `runBlocking` để “giữ receiver sống”.
- Gọi UI/Compose state trực tiếp từ receiver rồi kỳ vọng nó còn tồn tại khi Activity đóng.

Công việc receiver **nên ngắn**: xác minh action/nguồn, đọc rất ít metadata nếu thật cần, tạo yêu cầu lên lịch, hoặc ghi một dấu hiệu nhỏ theo chính sách có cơ chế kiểm tra lại.

### 2.2. goAsync() giúp rời main thread, không biến receiver thành Worker

`BroadcastReceiver.goAsync()` trả một `PendingResult` và cho phép `onReceive()` trả về trước, trong khi phần xử lý ngắn tiếp tục ở luồng khác. Nhưng **thời gian xử lý broadcast vẫn được tính** cho tới khi gọi `PendingResult.finish()`. Nó **không cho phép** gửi request 60 giây hoặc tự ý duy trì process sau khi bị hệ thống dừng.

Quy tắc:

1. Chỉ dùng `goAsync()` khi cần làm **một thao tác ngắn** không thích hợp trên main thread, ví dụ đọc metadata cấu hình nhỏ.
2. Đảm bảo `finish()` được gọi **chính xác một lần** trên mọi đường thành công/lỗi; dùng `finally` trong task.
3. Không dùng công việc mở rộng, không treo ở `await()` mạng, không dùng vòng retry dài trong phần chờ `finish()`.
4. Nếu quá hạn, Android vẫn có thể đánh giá receiver là không phản hồi; `goAsync()` không phải “bảo hiểm” khi process chết.
5. Nếu xử lý cần tồn tại sau tiến trình, ghi nhu cầu vào Room hoặc enqueue `WorkManager`; `goAsync()` không thay thế tính bền vững.

### 2.3. Khi onReceive() trả về, coroutine tự tạo chưa chắc được chạy hết

Phản mẫu:

```kotlin
// SAI về vòng đời / độ bền công việc.
override fun onReceive(context: Context, intent: Intent) {
    CoroutineScope(Dispatchers.IO).launch {
        remote.uploadAllPendingNotes()
    }
    // onReceive() trở về ngay, công việc tự tạo không được
    // hệ thống bảo đảm tiếp tục sau khi process bị dừng.
}
```

Coroutine tự tạo trong receiver không được hệ thống quản lý để phục hồi khi process chết. Dù có `SupervisorJob` hoặc chuyển sang `Dispatchers.IO`, nó không tự trở thành durable work. Một `Service` khởi chạy tùy tiện từ background cũng chịu giới hạn phiên bản Android; không thể coi là cách tránh vấn đề.

## 3. Chọn cơ chế thực thi theo yêu cầu thật

Trước khi viết code, hỏi: công việc cần **ngay**, **đúng giờ**, **phụ thuộc phiên UI**, hay **có thể trì hoãn nhưng phải tiếp tục được lập lịch**?

| Nhu cầu | Cơ chế nên cân nhắc | Lý do |
| --- | --- | --- |
| Xác minh action, đếm/ghi một dấu hiệu nhỏ, enqueue | `BroadcastReceiver.onReceive()` | Ngắn, không phải làm network hay xử lý nặng. |
| Đọc metadata nhỏ nhưng không muốn block main thread trong receiver | `goAsync()` với task cực ngắn + `finish()` | Vẫn chịu giới hạn tổng thời gian broadcast. |
| Đồng bộ Room outbox sau khi có mạng, ngay cả khi app bị hệ thống kết thúc | **WorkManager** | Durable, có constraint và retry/backoff; không bảo đảm chạy đúng giờ. |
| Công việc hệ thống cần JobScheduler API trực tiếp vì điều khiển riêng | `JobScheduler` | Lên lịch job theo cơ chế Android; WorkManager thường đơn giản hơn cho app phổ thông. |
| Nút UI cần cập nhật kết quả tức thời và không cần tồn tại sau khi rời màn | Coroutine trong `ViewModel`/repository | Gắn lifecycle, hủy khi không còn người dùng tương ứng. |
| Báo thức chính xác theo yêu cầu người dùng | `AlarmManager` và loại alarm/quyền thích hợp | WorkManager periodic không đảm bảo mốc thời gian. |
| Tác vụ người dùng thấy liên tục, yêu cầu thông báo, foreground hợp lệ | Foreground service hoặc API chuyên biệt | Chỉ khi đáp ứng loại service, quyền và giới hạn start. |
| Upload/download dài do người dùng trực tiếp khởi tạo | API truyền dữ liệu do người dùng khởi tạo hoặc cơ chế phù hợp | Đánh giá quota/FGS và phiên bản Android, không tự mở FGS từ receiver. |
| Theo dõi kết nối mạng để hiển thị trạng thái khi màn còn hoạt động | `ConnectivityManager.NetworkCallback` / Flow | Không nên đăng ký manifest `CONNECTIVITY_ACTION` để “đánh thức app” đồng bộ. |
| Lưu ghi chú nội bộ trên thiết bị | Repository + Room transaction | Việc ghi local không đợi mạng hay broadcast. |

**Quy tắc lựa chọn:** Receiver **không mang trách nhiệm làm xong** tất cả công việc. Receiver chỉ chuyển **ý định/nguyên nhân** tới một thành phần có vòng đời và đảm bảo phù hợp.

## 4. Hai cách đăng ký receiver và giới hạn hệ điều hành

Android có hai cách nhận broadcast: receiver **khai báo trong manifest** và receiver **đăng ký bằng `Context.registerReceiver`**. Hai cách có phạm vi sống và các hạn chế khác nhau.

| Đặc điểm | Manifest-declared receiver | Context-registered receiver |
| --- | --- | --- |
| Cách đăng ký | Thẻ `<receiver>` trong `AndroidManifest.xml`. | Gọi `registerReceiver` khi một `Context` còn sống. |
| Vòng đời | Hệ thống có thể khởi tạo process để phân phối **những broadcast được phép**. | Chỉ hoạt động trong thời gian còn đăng ký/context còn hợp lệ. |
| Khi Activity đóng | Có thể vẫn được nhận **nếu loại broadcast và hạn chế hệ thống cho phép**. | Receiver đăng ký trong Activity thường phải được hủy đăng ký theo lifecycle. |
| Broadcast implicit | Nhiều loại bị hạn chế trong manifest trên Android 8+ (app target API 26+). | Có thể nhận trong khi app đang hoạt động theo điều kiện API. |
| Nguy cơ rò rỉ | Manifest/component exported/permission sai có thể mở điểm vào không mong muốn. | Không `unregisterReceiver` có thể giữ Activity/context và callback ngoài vòng đời. |
| Phù hợp | Sự kiện hệ thống được phép, hoặc explicit broadcast hợp lệ. | Sự kiện tức thời cần phản ánh khi màn hình/app còn hoạt động. |

Theo [Android broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts), app target Android 8.0 (API 26) trở lên không thể đăng ký trong manifest cho **phần lớn implicit broadcasts**. Có những broadcast hệ thống **ngoại lệ**; phải xem tài liệu từng action thay vì kết luận mọi action đều cấm hoặc mọi action đều được.

### 4.1. Manifest receiver cho cập nhật chính gói ứng dụng

`Intent.ACTION_MY_PACKAGE_REPLACED` là ví dụ hợp lý cho một receiver cực ngắn khi app vừa được cập nhật. Chỉ khai báo receiver phục vụ sự kiện này nếu thực tế ứng dụng cần một lượt kiểm tra bổ sung sau update.

```xml
<!-- AndroidManifest.xml, phần minh họa cần ghép vào manifest app. -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.INTERNET" />

    <application
        android:name=".NotesApplication">
        <receiver
            android:name=".receiver.PackageReplacedReceiver"
            android:enabled="true"
            android:exported="false">
            <intent-filter>
                <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
            </intent-filter>
        </receiver>
    </application>
</manifest>
```

- `android:exported="false"` phù hợp vì đây không phải endpoint công khai để các app khác gửi broadcast tùy ý. Broadcast do hệ thống gửi vẫn phải xét chính sách nguồn theo từng loại; nếu nhận từ những ứng dụng hệ thống có UID đặc quyền khác, có thể cần lựa chọn phù hợp được kiểm tra.
- Hành vi `ACTION_MY_PACKAGE_REPLACED` liên quan đến việc **chính ứng dụng được thay thế/cập nhật**, không đồng nghĩa thiết bị đã boot hoặc mạng vừa kết nối.
- `INTERNET` ở đây phục vụ Worker thực hiện đồng bộ khi có mạng, **không phải giấy phép chạy request ngay trong receiver**.
- `NotesApplication` là tên ứng dụng minh họa; nếu dự án đã có `Application` class, không khai báo trùng. Manifest phải được ghép với package namespace/code thật.
- Nếu receiver không cần thiết, **không thêm vào manifest** chỉ để “an tâm WorkManager chạy lại”. WorkManager đã có cơ chế riêng quản lý lịch bền vững.

### 4.2. Receiver đăng ký theo Activity/Compose lifecycle

Khi chỉ muốn hiển thị một tín hiệu hệ thống lúc màn hình đang mở, dùng receiver đăng ký động và hủy đăng ký đúng lúc. Ví dụ nhỏ theo dõi thay đổi thông tin pin bằng `ACTION_BATTERY_CHANGED`, **không dùng broadcast này để tự động bắt đầu upload**:

```kotlin
// ui/BatteryInfo.kt — ví dụ Compose chỉ có tác dụng quan sát UI.
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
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
fun BatteryInfo() {
    val context = LocalContext.current
    var batteryPercent by remember { mutableStateOf<Int?>(null) }

    DisposableEffect(context) {
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(
                context: Context,
                intent: Intent
            ) {
                if (intent.action != Intent.ACTION_BATTERY_CHANGED) {
                    return
                }
                val level = intent.getIntExtra(
                    BatteryManager.EXTRA_LEVEL, -1
                )
                val scale = intent.getIntExtra(
                    BatteryManager.EXTRA_SCALE, -1
                )
                batteryPercent = if (level >= 0 && scale > 0) {
                    (100 * level) / scale
                } else null
            }
        }

        ContextCompat.registerReceiver(
            context,
            receiver,
            IntentFilter(Intent.ACTION_BATTERY_CHANGED),
            ContextCompat.RECEIVER_NOT_EXPORTED
        )

        onDispose {
            context.unregisterReceiver(receiver)
        }
    }

    Text(
        text = batteryPercent?.let { "Pin: $it%" }
            ?: "Chưa đọc được mức pin"
    )
}
```

`ContextCompat.registerReceiver` cần phiên bản AndroidX Core hỗ trợ flags đã nêu. `RECEIVER_NOT_EXPORTED` phù hợp với nguồn hệ thống/trường hợp không muốn nhận broadcast tùy ý từ app khác; nếu một receiver cần nhận broadcast của ứng dụng bên ngoài hoặc một số nguồn hệ thống đặc biệt, phải theo hướng dẫn `RECEIVER_EXPORTED` và **bảo vệ bằng permission/validation**, không bật exported một cách tùy tiện. Xem [AndroidX Core registerReceiver](https://developer.android.com/reference/androidx/core/content/ContextCompat).

Vì `DisposableEffect` có `onDispose`, receiver không tiếp tục giữ màn hình sau khi composable rời composition. Ví dụ có thể nhận thông tin sticky ban đầu. Với app thực tế, chỉ dùng trường dữ liệu cần thiết, tránh tính toán/đọc I/O nặng trong callback.

### 4.3. Không dùng manifest CONNECTIVITY_ACTION để đánh thức đồng bộ

Việc đăng ký `android.net.conn.CONNECTIVITY_CHANGE` trong manifest không phải cách đáng tin cho app target Android hiện đại; `CONNECTIVITY_ACTION` có những hạn chế từ Android 7+ và implicit broadcast còn chịu giới hạn từ Android 8+.

Đối với sổ tay cần đồng bộ khi có mạng:

- Lưu pending operation vào Room.
- WorkManager dùng `NetworkType.CONNECTED` để hệ thống chọn khi nào thử chạy.
- Nếu UI đang hiển thị trạng thái mạng theo thời gian thực, dùng `ConnectivityManager.registerDefaultNetworkCallback`/API tương ứng và quản lý vòng đời; không xem tín hiệu “có mạng” là bằng chứng API của server hoạt động.
- Không lên lịch một job dài từ mỗi network change; WorkManager/catch-up có thể xử lý việc mới phát sinh.

### 4.4. Thay đổi Android 14–16 không nên bỏ qua

- **Android 14:** hệ thống có thể trì hoãn một số broadcast ít quan trọng khi process ở trạng thái cached; không thiết kế logic đòi event luôn đến ngay trong vài mili giây.
- **Android 16:** mức ưu tiên broadcast giữa **các process khác nhau** không còn bảo đảm thứ tự như trước; không dùng `android:priority` để giả định app A phải nhận broadcast trước app B.
- **Nhiều broadcast không được bảo đảm có thời điểm phân phối chính xác.** Khi cần truyền thông realtime/IPC ít trễ, nghiên cứu API phù hợp thay vì yêu cầu receiver mang tính thời gian thực.

## 5. Kiến trúc đích: receiver → scheduler → Room outbox → Worker

Thiết kế phù hợp với ứng dụng ghi chú có thể tách các tầng:

```mermaid
flowchart TD
    OS["Sự kiện hệ thống hợp lệ"] --> RX["Receiver: xác minh & enqueue"]
    RX --> WM["WorkManager: unique one-time work"]
    NOTE["UI Compose"] --> VM["ViewModel"]
    VM --> REP["Repository: saveLocal()"]
    REP --> TX["Room transaction"]
    TX --> N["notes"]
    TX --> Q["pending_note_ops (outbox)"]
    REP --> WM
    WM --> CON{"Đủ mạng/quota?"}
    CON -->|Chưa| WAIT["Chờ điều kiện"]
    WAIT --> CON
    CON -->|Có| WK["CoroutineWorker"]
    WK --> Q
    WK --> API["Backend: idempotent upload"]
    API --> WK
    WK --> ACK["Room ACK transaction"]
    ACK --> N
    ACK --> Q
    N --> FLOW["Room Flow"]
    FLOW --> VM
    VM --> NOTE
```

**Vai trò rõ ràng:**

| Thành phần | Được phép làm | Không nên làm |
| --- | --- | --- |
| `BroadcastReceiver` | Xác minh `action`, yêu cầu lập lịch ngắn. | Tự chờ network, mở database để sync hàng trăm note, sleep/retry. |
| `WorkManager` | Lưu WorkRequest, chờ constraints, retry theo chính sách. | Được coi là nguồn dữ liệu nghiệp vụ duy nhất hay ACK của server. |
| `Room` | Lưu note, outbox, revision và trạng thái bền vững. | Gắn một bảng global notes chung cho nhiều account mà thiếu owner scope. |
| `CoroutineWorker` | Đọc operation, gọi repository/HTTP, update ACK, phân loại retry. | Giữ coroutine chạy mãi, nuốt cancellation, xóa outbox trước ACK. |
| `ViewModel/Flow` | Chuyển Room Flow thành UI state; giữ bản nháp, hiển thị sync. | Khóa ô nhập chỉ vì một Worker đang chờ mạng. |
| Backend | Kiểm tra auth/ownership, idempotency, revision/concurrency. | Dựa vào client “đã enqueue” để giả định request chỉ đến một lần. |

### Lập lịch bền vững không bằng nghiệp vụ bền vững

Sau `WorkManager.enqueueUniqueWork(...)`, Android/WorkManager có thể **trì hoãn việc chạy**, và hành động enqueue được lưu vào database của WorkManager qua cơ chế bất đồng bộ. Nếu receiver chỉ gọi enqueue rồi trả, **không nên hứa rằng mọi event đã được bền vững hóa tuyệt đối ngay tại dòng return của onReceive**. Vì vậy dữ liệu nghiệp vụ **phải có ở Room outbox trước** và còn cần một đường **startup/catch-up** quét outbox trong các tình huống scheduler chưa nhận được yêu cầu.

Trong kịch bản cập nhật app, receiver chỉ là tín hiệu phụ. Nếu nó không chạy vì hạn chế hệ thống, **ghi chú vẫn ở Room**; khi người dùng mở app hoặc coordinator được khởi tạo đúng cách, app có thể kiểm tra outbox và xếp lịch bổ sung.

## 6. Receiver thực tế: xác nhận action rồi enqueue WorkManager

Bước đầu tiên là viết một scheduler nhỏ có thể được gọi **từ receiver, ViewModel/repository và startup coordinator**. Scheduler không cần biết note nào đang chờ; Worker sẽ đọc Room outbox.

### 6.1. Scheduler dùng one-time unique work

```kotlin
// data/sync/NotesSyncScheduler.kt
import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

object NotesSyncScheduler {
    const val UNIQUE_WORK = "notes-outbox-sync"

    fun requestSync(context: Context) {
        val appContext = context.applicationContext

        val network = Constraints.Builder()
            .setRequiredNetworkType(NetworkType.CONNECTED)
            .build()

        val request =
            OneTimeWorkRequestBuilder<NotesOutboxWorker>()
                .setConstraints(network)
                .setBackoffCriteria(
                    BackoffPolicy.EXPONENTIAL,
                    30L,
                    TimeUnit.SECONDS
                )
                .addTag("notes-outbox")
                .build()

        WorkManager.getInstance(appContext)
            .enqueueUniqueWork(
                UNIQUE_WORK,
                ExistingWorkPolicy.KEEP,
                request
            )
    }
}
```

Ý nghĩa:

- `OneTimeWorkRequest` dùng cho **một lượt drain outbox**, không phải đồng hồ lặp chính xác.
- `NetworkType.CONNECTED` bảo đảm WorkManager chỉ dự định chạy khi có kết nối mạng phù hợp. Server vẫn có thể trả 503 hoặc token đã hết hạn.
- `BackoffPolicy.EXPONENTIAL` quy định retry khi Worker trả `Result.retry()`. Nó không thay cho timeout HTTP hoặc idempotency.
- `ExistingWorkPolicy.KEEP` giảm enqueue dư khi đã có work cùng tên đang chờ/chạy.
- `addTag("notes-outbox")` phục vụ chẩn đoán/quan sát, không phải tên unique work.
- Hàm `requestSync` **không chờ thực thi đồng bộ**; nó chỉ yêu cầu lên lịch.

**Giới hạn của `KEEP`:** có một race khi Worker cũ vừa xem hàng đợi trống thì một operation mới được chèn và lệnh `enqueueUniqueWork(KEEP)` mới bị bỏ qua do Worker cũ chưa kết thúc. Phần kiểm thử và recovery ở dưới sẽ chỉ ra cách phát hiện tình huống này. Một giải pháp có thể xem xét là `APPEND_OR_REPLACE` cùng cơ chế **gộp yêu cầu enqueue**, hoặc thiết kế drain/re-enqueue có kiểm tra cuối trong một coordinator thích hợp; `APPEND_OR_REPLACE` cũng không tự giới hạn độ dài chuỗi work nếu mỗi lần lưu đều enqueue.

### 6.2. Receiver chỉ thực hiện phần chuyển giao

```kotlin
// receiver/PackageReplacedReceiver.kt
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

class PackageReplacedReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) {
            return
        }

        // Không gọi Room, Retrofit, runBlocking hoặc sleep.
        // Scheduler chỉ tạo yêu cầu chạy một Worker riêng.
        NotesSyncScheduler.requestSync(
            context.applicationContext
        )
    }
}
```

Chỉ cần kiểm tra action rồi gọi scheduler; `onReceive()` kết thúc nhanh. **Không cần `goAsync()` chỉ để thực hiện lời gọi ngắn này** khi thao tác enqueue không bị chặn quá lâu. Nếu WorkManager khởi tạo lần đầu hoặc cấu hình DI quá nặng khiến `onReceive()` bị chậm, phải đo và cải thiện initialization; không coi `goAsync()` là cách che đi một tác vụ dài.

`Intent.ACTION_MY_PACKAGE_REPLACED` được Android dùng cho sự kiện gói **của chính ứng dụng** được thay thế. Không dùng một action do ứng dụng khác gửi không đáng tin làm chứng cứ rằng “server cần upload ghi chú”. Tín hiệu có thể lặp; unique work và outbox phải **idempotent**.

### 6.3. “Đã enqueue” chưa phải “đã lưu chắc chắn mọi thứ”

API `enqueueUniqueWork(...)` trả về đối tượng `Operation` để theo dõi việc lập lịch. Ở ví dụ receiver đơn giản, ta không block chờ operation hoàn tất. Nếu ứng dụng cần xác nhận enqueue trong một phần xử lý ngắn đặc biệt, có thể sử dụng `goAsync()` và chờ **kết quả lập lịch** trong thời gian giới hạn, nhưng **vẫn không được biến nó thành chờ WorkManager chạy, chờ mạng hay ACK server**.

Thiết kế bền vững trong bài **không dựa vào thời điểm receiver hoàn thành** để quyết định ghi chú có tồn tại hay không: dữ liệu đã được commit trong Room outbox từ **trước sự kiện này**, và việc lập lịch có thể được yêu cầu lại khi mở app.

### 6.4. Đừng gửi toàn bộ dữ liệu trong Intent hay WorkManager Data

Broadcast có thể chứa extras, nhưng chúng không phải database. Không đưa `note.content`, access token, email hoặc tệp nhiều MB vào `Intent` để truyền từ receiver sang Worker. Với WorkManager, `Data` cũng có giới hạn kích thước nhỏ (khoảng 10 KiB), không phải kho lưu ghi chú.

Trong ví dụ này **không cần một inputData nào**: Worker tự mở repository và đọc operation theo thứ tự. Nếu phải truyền một `operationId` nhỏ, hãy kiểm tra ID/owner/permission khi xử lý, vì một mã đến từ Intent **không phải bằng chứng quyền sở hữu**.

## 7. Room outbox: bảo đảm dữ liệu cần xử lý còn tồn tại khi receiver đã trả về

Hãy đặt dữ liệu nghiệp vụ tại một nguồn bền vững trong ứng dụng, không cất trong biến toàn cục của Receiver hoặc `ViewModel`.

### 7.1. Entity ghi chú và operation

```kotlin
// data/local/NoteEntity.kt
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["ownerAccountId", "localId"]
)
data class NoteEntity(
    val ownerAccountId: String,
    val localId: String,
    val title: String,
    val content: String,
    val localRevision: Long,
    val acknowledgedRevision: Long,
    val serverRevision: Long?
)
```

```kotlin
// data/local/PendingNoteOperation.kt
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "pending_note_ops",
    indices = [
        Index(value = ["ownerAccountId", "noteLocalId"])
    ]
)
data class PendingNoteOperation(
    @PrimaryKey val operationId: String,
    val ownerAccountId: String,
    val noteLocalId: String,
    val targetRevision: Long,
    val titleSnapshot: String,
    val contentSnapshot: String,
    val createdAtMillis: Long,
    val state: String = "PENDING"
)
```

Giả định backend hỗ trợ một idempotency key ổn định (`operationId`) và concurrency token (`serverRevision`). `localRevision` tăng khi ghi local, `acknowledgedRevision` chỉ tăng khi server ACK một bản đã gửi. Mỗi operation giữ **snapshot bất biến** để retry cùng payload.

**Lưu ý:** Đây là schema của **dự án minh họa mới**. Khi app đã có Room schema/dữ liệu người dùng, phải tạo migration bảo toàn dữ liệu và kiểm thử upgrade; không dùng destructive migration để thử một ví dụ rồi làm mất ghi chú chưa đồng bộ.

### 7.2. DAO tối thiểu

```kotlin
// data/local/NotesDao.kt
import androidx.room.Dao
import androidx.room.Insert
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NotesDao {
    @Query(
        "SELECT * FROM notes WHERE ownerAccountId = :owner " +
            "AND localId = :localId LIMIT 1"
    )
    suspend fun getNote(
        owner: String,
        localId: String
    ): NoteEntity?

    @Upsert
    suspend fun upsertNote(note: NoteEntity)

    @Insert
    suspend fun insertPending(op: PendingNoteOperation)

    @Query(
        "SELECT * FROM pending_note_ops " +
            "WHERE state IN ('PENDING', 'RETRY_WAIT') " +
            "ORDER BY createdAtMillis, operationId LIMIT 1"
    )
    suspend fun nextProcessable(): PendingNoteOperation?

    @Query(
        "SELECT * FROM pending_note_ops " +
            "WHERE operationId = :id LIMIT 1"
    )
    suspend fun getPending(id: String): PendingNoteOperation?

    @Query(
        "DELETE FROM pending_note_ops WHERE operationId = :id"
    )
    suspend fun deletePending(id: String)

    @Query(
        "UPDATE pending_note_ops SET state = :state " +
            "WHERE operationId = :id"
    )
    suspend fun updatePendingState(id: String, state: String)

    @Query("SELECT COUNT(*) FROM pending_note_ops")
    suspend fun countAllPending(): Int

    @Query(
        "SELECT COUNT(*) FROM pending_note_ops " +
            "WHERE ownerAccountId = :owner"
    )
    fun observePendingCount(owner: String): Flow<Int>
}
```

`nextProcessable()` ở đây lấy operation theo thời gian và ID làm ví dụ, **chưa đủ để xử lý mọi tình huống** multi-account/multi-worker, conflict, logout, priority hoặc chuỗi operation có phụ thuộc. Một Worker thực tế cần chỉ lấy operation thuộc owner đang được phép đồng bộ, sắp xếp thứ tự **per-note**, và có cơ chế claim/lease nếu có nhiều Worker đồng thời. Trạng thái `BLOCKED` cho lỗi auth/conflict không được đưa vào vòng retry tự động.

### 7.3. Database và transaction lưu note + outbox

```kotlin
// data/local/NotesDatabase.kt
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [
        NoteEntity::class,
        PendingNoteOperation::class
    ],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun notesDao(): NotesDao
}
```

```kotlin
// data/NotesLocalRepository.kt
import androidx.room.withTransaction
import java.util.UUID

class NotesLocalRepository(
    private val database: NotesDatabase,
    private val dao: NotesDao,
    private val scheduler: () -> Unit
) {
    suspend fun saveExistingNote(
        owner: String,
        localId: String,
        title: String,
        content: String
    ) {
        require(title.isNotBlank())
        database.withTransaction {
            val old = requireNotNull(dao.getNote(owner, localId))
            val revision = old.localRevision + 1L

            dao.upsertNote(
                old.copy(
                    title = title,
                    content = content,
                    localRevision = revision
                )
            )
            dao.insertPending(
                PendingNoteOperation(
                    operationId = UUID.randomUUID().toString(),
                    ownerAccountId = owner,
                    noteLocalId = localId,
                    targetRevision = revision,
                    titleSnapshot = title,
                    contentSnapshot = content,
                    createdAtMillis = System.currentTimeMillis()
                )
            )
        }

        // Không chờ HTTP, chỉ yêu cầu lên lịch.
        // App thật: nếu scheduler lỗi sau commit, vẫn phải
        // nói "đã lưu local" và có đường schedule catch-up.
        scheduler()
    }
}
```

Trong ví dụ, repository chỉ sửa **ghi chú đã tồn tại**. Tạo note mới cần tạo ID local và chèn note + operation đầu tiên trong **cùng transaction**. `scheduler` ở đây là callback `() -> Unit` có thể bọc `NotesSyncScheduler.requestSync(applicationContext)` để repository không phụ thuộc trực tiếp Android `Context`. Thao tác gọi scheduler nằm **ngoài** transaction Room, vì Room và WorkManager **không có transaction chung**.

**Điểm cần sửa cho production:** nếu scheduler ném exception sau khi Room commit, không được cho UI nghĩ local save thất bại. Có thể trả `LocalSaveReceipt(saved=true, schedulingRequested=false)`, log lỗi đã redact rồi catch-up theo policy. Không cố “rollback Room” sau khi enqueue thất bại — dữ liệu người dùng đã được lưu là nguồn sự thật.

### 7.4. Trường hợp process chết trước khi Worker được enqueue

```text
t0: user lưu B vào Room thành công
t1: Room transaction commit note B + op-2
t2: app process bị kill trước lệnh WorkManager enqueue
t3: người dùng mở app lại

Điều đúng:
  Room vẫn có note B và op-2.
  Startup coordinator thấy outbox chưa xử lý.
  App yêu cầu enqueue lại, không tạo op-2 thứ hai.

Điều sai:
  UI nói "đã đồng bộ" chỉ vì note đã lưu local.
  Hoặc tạo operationId mới cho cùng op-2 và gửi trùng.
```

Một `StartupSyncReconciler` có thể kiểm tra `dao.countAllPending()` ở tầng ứng dụng/repository rồi gọi scheduler **khi ứng dụng được khởi tạo và phiên xác thực phù hợp**. Không đặt vòng lặp quét vô hạn trong `Application.onCreate()` và không block main thread bằng `runBlocking` chỉ để đối soát.

## 8. CoroutineWorker xử lý tác vụ dài ở bên ngoài receiver

Receiver ở mục 6 chỉ gọi `NotesSyncScheduler.requestSync()`. Phần làm việc thực tế được chuyển sang `CoroutineWorker` với repository/remote API riêng.

### 8.1. Phân loại kết quả của một operation

```kotlin
// data/sync/PushOutcome.kt
sealed interface PushOutcome {
    data class Ack(
        val serverRevision: Long
    ) : PushOutcome

    data object TemporaryFailure : PushOutcome

    data class NeedsAction(
        val code: String
    ) : PushOutcome
}

interface NotesPushGateway {
    // Gửi snapshot bất biến của operation, kèm credential
    // đúng ownerAccountId và expected serverRevision.
    suspend fun push(
        operation: PendingNoteOperation,
        note: NoteEntity
    ): PushOutcome
}
```

Một backend có thể dùng operation ID như idempotency key. Cùng một `operationId` qua retry phải mang **cùng payload**; server kiểm tra quyền sở hữu tài khoản và áp revision/ETag đúng theo hợp đồng.

| Tình huống từ mạng | Phân loại gợi ý | Hành vi |
| --- | --- | --- |
| HTTP 200/201 có ACK hợp lệ | `Ack` | Ghi metadata trong Room và xóa **đúng operation**. |
| Timeout/`IOException`, HTTP 502/503/504 | `TemporaryFailure` | Giữ operation và dùng retry/backoff. |
| HTTP 429 | Tạm thời, theo hạn mức và `Retry-After` khi có | Backoff; không lặp vòng mạng dày. |
| HTTP 401 | `NeedsAction("NEEDS_SIGN_IN")` | Giữ dữ liệu local, yêu cầu xác thực phù hợp. |
| HTTP 409/412 | `NeedsAction("CONFLICT")` | Giữ bản local, xử lý xung đột theo server revision. |
| HTTP 422 | `NeedsAction("INVALID_DATA")` | Không retry cùng payload không hợp lệ vô hạn. |
| HTTP 202 Accepted | Phụ thuộc contract | Chỉ là server **đã nhận để xử lý**, chưa tự coi đã ACK hoàn tất. |

**Không gắn `NeedsAction.code` trực tiếp từ raw HTTP body** vào Room/UI. Chỉ nhận các mã do app định nghĩa; phần chi tiết kỹ thuật/PII cần xử lý an toàn. Một server error không nhất thiết làm mất bản ghi chú đã được Room lưu.

### 8.2. Processor giữ đúng bản local mới nhất khi ACK cũ đến

```kotlin
// data/sync/NotesSyncProcessor.kt
import androidx.room.withTransaction
import java.io.IOException
import kotlinx.coroutines.CancellationException

enum class SyncStep {
    DRAINED,
    PROCESSED,
    RETRY_LATER
}

class NotesSyncProcessor(
    private val database: NotesDatabase,
    private val dao: NotesDao,
    private val gateway: NotesPushGateway
) {
    suspend fun processNext(): SyncStep {
        val operation = dao.nextProcessable()
            ?: return SyncStep.DRAINED

        val snapshotNote = dao.getNote(
            operation.ownerAccountId,
            operation.noteLocalId
        )

        if (snapshotNote == null) {
            // Bản local bị xóa; không gửi nội dung sai owner.
            dao.updatePendingState(
                operation.operationId,
                "BLOCKED"
            )
            return SyncStep.PROCESSED
        }

        val outcome = try {
            gateway.push(operation, snapshotNote)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (io: IOException) {
            PushOutcome.TemporaryFailure
        }

        when (outcome) {
            is PushOutcome.Ack -> {
                database.withTransaction {
                    val pending = dao.getPending(
                        operation.operationId
                    )
                    if (pending != null &&
                        pending.ownerAccountId ==
                            operation.ownerAccountId &&
                        pending.noteLocalId ==
                            operation.noteLocalId
                    ) {
                        val latest = dao.getNote(
                            pending.ownerAccountId,
                            pending.noteLocalId
                        )
                        if (latest != null) {
                            dao.upsertNote(
                                latest.copy(
                                    acknowledgedRevision =
                                        maxOf(
                                            latest.acknowledgedRevision,
                                            pending.targetRevision
                                        ),
                                    serverRevision =
                                        outcome.serverRevision
                                    // Không thay title/content hay
                                    // localRevision vừa được sửa.
                                )
                            )
                            dao.deletePending(
                                pending.operationId
                            )
                        }
                    }
                }
                return SyncStep.PROCESSED
            }

            PushOutcome.TemporaryFailure -> {
                dao.updatePendingState(
                    operation.operationId,
                    "RETRY_WAIT"
                )
                return SyncStep.RETRY_LATER
            }

            is PushOutcome.NeedsAction -> {
                val allowed = setOf(
                    "NEEDS_SIGN_IN",
                    "CONFLICT",
                    "INVALID_DATA"
                )
                require(outcome.code in allowed)
                dao.updatePendingState(
                    operation.operationId,
                    "BLOCKED"
                )
                return SyncStep.PROCESSED
            }
        }
    }
}
```

**Quan trọng:** khi `op-17-r2` ACK, người dùng có thể đã sửa note thêm lần nữa thành `localRevision=3`. Transaction đọc lại `latest` ở thời điểm ACK và chỉ thay **`acknowledgedRevision` / `serverRevision`**, không ghi đè title/content mới. `op-17-r3` vẫn còn trong outbox. Đây là minh họa về **guard theo revision**, không phải cơ chế merge hoàn chỉnh cho nhiều thiết bị.

Các giới hạn của đoạn mã cần xử lý ở dự án thật:

- `nextProcessable()` chỉ an toàn trong ví dụ **một processor xử lý tuần tự**; nếu nhiều Worker/process cùng truy vấn, phải có transaction claim/lease/unique chain để không gửi cùng operation đồng thời.
- **Từng note cần thứ tự operation** phù hợp với version server. Không gửi revision 3 trước revision 2 khi backend yêu cầu `If-Match` theo revision 2.
- `gateway.push` cần kiểm tra token/owner account và idempotency **tại backend**; một client-side `ownerAccountId` không thay authorization.
- Khi response server ACK một operation đã được xử lý từ lượt khác, code không xóa dữ liệu mới. Cần chính sách version monotonic (không ghi lùi serverRevision) nếu có nhiều đường sync.
- Lỗi bất ngờ không được retry vô hạn; log đã redact, phân loại lỗi hệ thống và có cơ chế báo trạng thái nghiệp vụ.
- Sau process death hoặc `STOP`, một request đã đến server có thể chưa có ACK được ghi vào Room; retry phải giữ **operationId và snapshot**, không tạo ID mới.
- Với operation `BLOCKED`, UI cần hiển thị lỗi cần hành động, và cơ chế giải quyết phải tạo/sửa operation theo đúng contract trước khi gửi lại.

### 8.3. CoroutineWorker chỉ làm việc khi hệ thống cho phép

```kotlin
// data/sync/NotesOutboxWorker.kt
import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject

@HiltWorker
class NotesOutboxWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val processor: NotesSyncProcessor
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        repeat(30) {
            when (processor.processNext()) {
                SyncStep.DRAINED ->
                    return Result.success()

                SyncStep.PROCESSED ->
                    Unit

                SyncStep.RETRY_LATER ->
                    return Result.retry()
            }
        }

        // Xử lý một batch hữu hạn, không giữ Worker vô hạn.
        // Tác vụ lớn cần cơ chế drain/re-enqueue tối ưu hơn.
        return Result.retry()
    }
}
```

Đây là **khung Hilt Worker**; WorkManager mặc định không biết tự tạo Worker có tham số `NotesSyncProcessor`. Một dự án có Hilt phải:

1. Khai báo dependency WorkManager/Hilt WorkManager + compiler/KSP/kapt tương thích.
2. Cung cấp binding của `NotesSyncProcessor`, `NotesPushGateway`, `NotesDatabase`/DAO.
3. Cấu hình `HiltWorkerFactory` và `Configuration.Provider` của `Application`, cùng quy trình khởi tạo WorkManager đúng phiên bản thư viện.
4. Không tạo database mới trong `doWork()` mỗi lần chạy; dùng instance/scope được DI quản lý.
5. Viết test với `WorkerFactory`/fake dependency thay vì chỉ giả định annotation đã được cấu hình.

`Result.success()` chỉ nói Worker hoàn tất phần việc theo logic của nó; **không bảo đảm tất cả ghi chú đã đồng bộ** khi có operation bị `BLOCKED`. `Result.retry()` cho lỗi tạm thời và lô cần chạy lại; WorkManager áp backoff/constraints nhưng **không hứa giờ chạy chính xác**. Worker cần tuân theo cancellation; đừng bao `processNext()` trong `catch (Exception)` rồi nuốt `CancellationException`.

**Tại sao không làm những bước này trong receiver?** Processor có thể gọi HTTP, chờ kết nối, xử lý retry và transaction sau nhiều phút. Đây là công việc cần **scheduler chịu trách nhiệm vòng đời**, không phải lời gọi `onReceive()` ngắn trên main thread.

## 9. Khi nào goAsync() thật sự có ích?

`goAsync()` có thể phù hợp khi receiver phải đọc một flag nhỏ từ ổ đĩa **trước khi quyết định có cần enqueue**. Thao tác này vẫn phải ngắn; không nên biến thành đọc toàn bộ Room outbox hay chờ mạng.

### 9.1. Ví dụ một bước kiểm tra rất nhỏ trên executor

```kotlin
// receiver/ShortHintReceiver.kt
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException

class ShortHintReceiver : BroadcastReceiver() {
    companion object {
        const val ACTION_RECHECK =
            "com.example.notepocket.action.RECHECK_OUTBOX"

        // Executor tồn tại theo process, không có bảo đảm durable.
        private val shortExecutor =
            Executors.newSingleThreadExecutor()
    }

    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != ACTION_RECHECK) return

        val appContext = context.applicationContext
        val result = goAsync()

        try {
            shortExecutor.execute {
                try {
                    val prefs = appContext.getSharedPreferences(
                        "sync_hints",
                        Context.MODE_PRIVATE
                    )
                    val hint = prefs.getBoolean(
                        "maybe_pending",
                        false
                    )
                    if (hint) {
                        NotesSyncScheduler.requestSync(appContext)
                    }
                } catch (failure: RuntimeException) {
                    // Không log nội dung ghi chú, token, request body.
                    Log.w(
                        "ShortHintReceiver",
                        "Could not schedule optional sync hint"
                    )
                } finally {
                    // Bắt buộc gọi một lần để kết thúc broadcast.
                    result.finish()
                }
            }
        } catch (rejected: RejectedExecutionException) {
            // Không được để broadcast chờ khi executor từ chối.
            result.finish()
        }
    }
}
```

`ACTION_RECHECK` là **custom action thuộc namespace của app**; để nhận nó cần đăng ký receiver đúng phạm vi và quyền, ví dụ explicit broadcast nội bộ `Intent(context, ShortHintReceiver::class.java).setAction(ShortHintReceiver.ACTION_RECHECK)`, đồng thời khai báo receiver `android:exported="false"` nếu dùng manifest. Ví dụ không yêu cầu ứng dụng khác tự gửi action đó.

**Đoạn code có giới hạn rõ:**

- `SharedPreferences` chỉ chứa một **hint** nhỏ; giá trị `false` không chứng minh Room outbox thực sự rỗng. Muốn bảo đảm không mất sync, cần đường **startup/catch-up đọc Room** độc lập.
- Executor và coroutine trong process **không bền vững**; `goAsync()` vẫn phải xong nhanh. Nếu executor đang có nhiều task đợi, nhiều receiver cùng kích hoạt có thể **vượt giới hạn broadcast**; với nhiều event, ưu tiên enqueue trực tiếp và coalesce.
- `finally` gọi `finish()` khi task bắt đầu chạy; nhánh `RejectedExecutionException` gọi `finish()` khi task không được nhận. Không gọi `finish()` hai lần.
- `catch` không được cố xử lý lỗi kéo dài trong receiver; nếu cần retry, dữ liệu nghiệp vụ vẫn phải bền vững ở Room và WorkManager mới là nơi retry.
- Không dùng `goAsync()` rồi `delay(30_000)` hoặc chờ Retrofit `await()`; thiết kế đó vẫn có thể ANR.

### 9.2. Khi không cần goAsync

Nếu receiver chỉ cần:

```kotlin
override fun onReceive(context: Context, intent: Intent) {
    if (intent.action == Intent.ACTION_MY_PACKAGE_REPLACED) {
        NotesSyncScheduler.requestSync(context.applicationContext)
    }
}
```

thì **không cần thêm `goAsync()` theo thói quen**. Lập lịch đơn giản nhanh hơn và ít đường lỗi hơn một executor tự tạo. Hãy đo cold start và dùng instrumentation/trace nếu thấy initialization bất thường.

### 9.3. Sai lầm phổ biến với goAsync()

```kotlin
// SAI: giữ broadcast cho tới khi mạng trả về lâu.
override fun onReceive(context: Context, intent: Intent) {
    val result = goAsync()

    Thread {
        remote.uploadAllPendingNotes() // Có thể chờ vài phút.
        result.finish()                 // Có thể không bao giờ tới.
    }.start()
}
```

Dù chuyển sang `Thread`, nó vẫn không có nghĩa receiver được cấp thời gian dài hoặc tác vụ được hệ thống bảo đảm. Thiếu `try/finally` còn làm `finish()` bị bỏ khi HTTP ném lỗi. Dùng WorkManager hoặc API nền thích hợp thay vì kéo dài broadcast.

## 10. Có nên start Service hoặc Foreground Service từ receiver?

Một sai lầm thường gặp là: “receiver không được chạy lâu, vậy gọi `startService()` hoặc `startForegroundService()` từ receiver là xong”. Trên Android hiện đại, **background execution và foreground service có hạn chế rất cụ thể**. Chuyển việc dài sang một service tùy tiện **không làm mất giới hạn hệ điều hành**.

### 10.1. Phân biệt các loại service

| Cơ chế | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Started/background `Service` truyền thống | Thành phần chạy trong app process, không tự tạo background thread; chịu giới hạn khi app ở background. | Chỉ dùng cho tình huống hợp lệ theo API và vòng đời; **không phải** cách mặc định xử lý broadcast. |
| Bound `Service` | Cung cấp giao tiếp cho client đang bind; phụ thuộc quan hệ vòng đời client. | Chia sẻ API với một client/IPC, không phải scheduler đồng bộ offline. |
| Foreground service (FGS) | Công việc hiển thị với người dùng qua notification/foreground semantics, yêu cầu khai type/permission hợp lệ. | Hoạt động đang diễn ra cần tiếp tục ngay theo loại được phép, không thay WorkManager cho việc có thể trì hoãn. |
| `WorkManager` | Công việc bền vững, có constraints và retry/backoff. | Đồng bộ ghi chú, upload nhỏ theo outbox, xử lý có thể trì hoãn. |
| `JobScheduler` | Hệ thống quản lý job với constraints/quota. | Khi app cần điều khiển JobScheduler trực tiếp hoặc API chuyên biệt. |

**Service không tự tạo thread riêng.** Trong `Service.onStartCommand()`, nếu chạy code blocking trên main thread, app vẫn có thể ANR. Và nếu gọi `startForegroundService()`, app cần gọi `startForeground()` kịp thời theo quy định; nếu không, có thể gặp lỗi hệ thống. Do đó “đổi receiver thành service” mà giữ network trên main thread vẫn sai.

### 10.2. Android 12+: hạn chế start foreground service từ background

Với app target Android 12 (API 31) trở lên, không thể tùy ý start FGS khi app đang ở background. Hệ thống có một số **ngoại lệ được định nghĩa**, nhưng broadcast bất kỳ **không tự động là ngoại lệ**. Vi phạm có thể ném `ForegroundServiceStartNotAllowedException`.

Ví dụ phản mẫu:

```kotlin
// SAI nếu mặc định receiver nào cũng được start FGS.
override fun onReceive(context: Context, intent: Intent) {
    context.startForegroundService(
        Intent(context, UploadEverythingService::class.java)
    )
}
```

Đoạn này là phản mẫu, không có `UploadEverythingService` thật trong ví dụ. Không dùng `try/catch` exception làm chiến lược chính rồi tiếp tục upload bằng thread khác. Với pending note sync, chọn WorkManager và Room outbox là hợp lý hơn.

### 10.3. Android 14+: loại FGS và quyền liên quan

Khi target Android 14 (API 34) trở lên, app phải tuân thủ các yêu cầu khai **foreground service type** và permission tương ứng. Đặc biệt, những type dùng quyền **while-in-use** như camera/microphone/location thường **không được tạo từ background** nếu chưa đáp ứng những điều kiện ngoại lệ chặt chẽ; kiểm tra `PermissionChecker` trả GRANTED không chứng minh app có quyền dùng camera/microphone/location ngay khi đang chạy nền.

Với một dịch vụ data sync `foregroundServiceType="dataSync"`, vẫn cần xét chính sách start và thời lượng; **không tự khai type `dataSync` chỉ để vượt giới hạn broadcast**.

### 10.4. Android 15+: boot receiver không được mở FGS dataSync tùy ý

Trên app target Android 15 (API 35) trở lên, một `BOOT_COMPLETED` receiver không được start các foreground service type bị hạn chế, trong đó có **`dataSync`**. Một số type như `camera`, `mediaPlayback`, `phoneCall` và `mediaProjection` cũng nằm trong hạn chế được Android công bố; `microphone` đã có hạn chế liên quan từ Android 14. Nếu cố start FGS type bị cấm từ boot broadcast, hệ thống có thể ném `ForegroundServiceStartNotAllowedException`.

Một `BOOT_COMPLETED` receiver chỉ nên làm xử lý hợp lệ, ngắn hoặc yêu cầu scheduler phù hợp; **đừng dùng nó làm cửa sau mở FGS để sync toàn bộ ghi chú lúc khởi động máy**.

Android 15 còn đặt giới hạn thời lượng với các FGS type nhất định như `dataSync`/`mediaProcessing`. Điều này củng cố lựa chọn WorkManager cho công việc deferrable; nếu thực sự cần truyền dữ liệu lớn do người dùng khởi tạo, xem API user-initiated data transfer và yêu cầu foreground phù hợp.

### 10.5. Android 16+: cũng phải xét quota của job chạy nền

Theo [Android foreground-service changes](https://developer.android.com/develop/background-work/services/fgs/changes), trên Android 16 trở lên, một số job được bắt đầu từ foreground service vẫn phải tuân theo **runtime quota** của scheduler tương ứng, bao gồm job do WorkManager quản lý. Vì vậy không thể “bọc Worker bằng FGS” rồi kỳ vọng quota biến mất.

Tùy loại tác vụ do người dùng khởi tạo, Android có API data transfer phù hợp với những quy tắc quota riêng. Chọn công cụ theo **mục đích thật** và các yêu cầu API hiện hành, không theo mẹo mở lối chạy nền.

### 10.6. Khi nào BOOT_COMPLETED receiver có nghĩa?

Nếu sản phẩm có một tác vụ riêng thật sự phải xem xét khi khởi động thiết bị (ngoài khả năng WorkManager tự phục hồi), một manifest receiver có thể cần:

```xml
<!-- Mẫu minh họa có điều kiện, không thêm nếu không cần. -->
<uses-permission
    android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

<receiver
    android:name=".receiver.BootSignalReceiver"
    android:exported="false">
    <intent-filter>
        <action android:name="android.intent.action.BOOT_COMPLETED" />
    </intent-filter>
</receiver>
```

`BootSignalReceiver` phải có class thật, triển khai `onReceive()` nhanh, và chỉ làm việc **được phép** trên API target của ứng dụng. Đây là **mẫu XML riêng**, không chép nguyên vào một manifest có `<manifest>` khác mà không ghép đúng.

Nếu cần xử lý **trước khi người dùng mở khóa** bằng `LOCKED_BOOT_COMPLETED`, phải hiểu Direct Boot, `android:directBootAware` và sự khác nhau giữa **device-protected** với **credential-protected** storage. Database chứa ghi chú của người dùng trong credential-encrypted storage có thể **chưa truy cập được trước unlock**. Không tự chuyển ghi chú sang device-protected storage chỉ để có thể đồng bộ sớm.

Ngoài ra, trạng thái **Restricted** và chính sách battery/OEM có thể hoãn/không giao một số boot broadcast cho đến khi app được khởi chạy theo điều kiện hệ thống. Không xây dựng bảo đảm “chắc chắn có broadcast sau mỗi lần reboot rồi gửi ngay” cho dữ liệu quan trọng.

## 11. Bảo mật BroadcastReceiver và dữ liệu trong Intent

Broadcast là một cơ chế thông điệp có thể xuyên process/app trong những cấu hình nhất định. Một receiver xử lý “đã đến lúc upload tài khoản X” có thể là cửa vào nhạy cảm nếu exported/permission sai hoặc app tin mọi extra.

### 11.1. exported và permission

- Với receiver **chỉ nội bộ**, chọn `android:exported="false"` khi phù hợp; dùng explicit Intent trong cùng app nếu phải gửi tín hiệu nội bộ.
- Nếu **cố ý cho app khác** gọi receiver, cấu hình `android:exported="true"` và bảo vệ theo mức tin cậy: permission thích hợp (có thể signature permission cho các app cùng tổ chức) cùng xác minh người gửi và nội dung. Đừng chỉ dựa vào tên action là bí mật.
- Với receiver khai báo `intent-filter`, app target Android 12+ cần nêu rõ `android:exported` theo yêu cầu manifest component; không bỏ trống và trông chờ default.
- Với context-registered receiver, dùng flags `RECEIVER_EXPORTED` hoặc `RECEIVER_NOT_EXPORTED` phù hợp loại nguồn, xem [hướng dẫn đăng ký receiver](https://developer.android.com/develop/background-work/background-tasks/broadcasts).
- Không dùng implicit broadcast chứa token, note content, tên người dùng hoặc thông tin tài khoản nhạy cảm để “gửi cho mọi nơi”.

### 11.2. Validate mọi input có thể đến từ bên ngoài

```kotlin
// Hàm thuần minh họa kiểm tra dữ liệu nhận.
data class SyncSignal(
    val action: String,
    val operationId: String?
)

fun validateSyncSignal(signal: SyncSignal): Boolean {
    if (signal.action !=
        "com.example.notepocket.action.RECHECK_OUTBOX"
    ) return false

    val id = signal.operationId ?: return false
    return id.length in 1..80 &&
        id.all { ch ->
            ch.isLetterOrDigit() || ch == '-' || ch == '_'
        }
}
```

Hàm chỉ kiểm tra **format** và tránh một chuỗi quá dài/không hợp lệ; nó **không xác nhận quyền sở hữu**. Sau đó repository còn phải kiểm tra operation ID tồn tại trong Room, owner đúng session đã được xác thực, state hợp lệ và backend thực thi authorization. Không lấy `ownerAccountId` do một broadcast công khai gửi để chọn token tùy ý.

Đối với `ACTION_MY_PACKAGE_REPLACED`, receiver trong bài **không đọc extras người gửi** và chỉ yêu cầu kiểm tra outbox sẵn có; đó là thiết kế an toàn hơn so với việc tin một danh sách note ID do Intent ngoài ứng dụng cung cấp.

### 11.3. Hạn chế thông tin trong log

Không log:

```kotlin
// SAI: extras/payload có thể chứa dữ liệu nhạy cảm.
Log.d("Receiver", "event=$intent")
Log.d("Receiver", "noteBody=${note.content}")
```

Nếu cần chẩn đoán, log **mã action đã biết**, tên Worker, trạng thái WorkInfo hoặc mã lỗi kỹ thuật đã redact. URL mạng, email, token, nội dung ghi chú và định danh thiết bị có thể được SDK crash tự động upload nếu đưa vào Logcat; phải đối chiếu cả chính sách quyền riêng tư/Data safety với hành vi của SDK.

## 12. UI Compose quan sát Room, không chờ receiver hoặc Worker xong

Với sổ tay offline, nhiệm vụ trước mắt là **cho người dùng nhập/lưu ghi chú**, còn tiến độ đồng bộ là một dòng trạng thái độc lập.

### 12.1. Phân biệt các trạng thái bền vững

| Trạng thái thực | Thông điệp hiển thị đúng | Nguồn sự thật |
| --- | --- | --- |
| Người dùng đang gõ nhưng chưa ghi local | “Có thay đổi chưa lưu trên thiết bị”. | Bản nháp ViewModel/Compose so với bản đã commit. |
| Room đã lưu nhưng chưa có server ACK | “Đã lưu trên thiết bị · Chờ đồng bộ”. | Note + outbox/ack revision trong Room. |
| Worker đang gửi | “Đang đồng bộ · Vẫn có thể soạn”. | Outbox/processor state và WorkInfo bổ sung. |
| Lỗi tạm thời | “Chưa đồng bộ · Sẽ thử lại”. | Lỗi đã ghi vào repository/outbox, WorkManager retry. |
| Token hết hạn hoặc conflict | “Cần xử lý đồng bộ”. | Issue bền vững và hành động UI thích hợp. |
| Latest local revision ACK, không còn pending | “Đã đồng bộ”. | ACK trong Room + outbox rỗng + không có issue. |

**Đừng dùng `WorkInfo.State.SUCCEEDED` một mình để kết luận một ghi chú đã đồng bộ.** Worker có thể hoàn thành sau khi đã đánh dấu một ghi chú `BLOCKED` vì 409/401, hoặc có operation mới xuất hiện ngay sau khi Worker nhìn hàng đợi trống. Ngược lại, `WorkInfo.State.ENQUEUED` không nói server đang lỗi — có thể chỉ đang đợi mạng/constraint.

### 12.2. Ví dụ Composable không khóa TextField khi sync

```kotlin
// ui/NoteEditorScreen.kt
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

enum class SyncPhase {
    UNKNOWN,
    PENDING,
    SENDING,
    RETRY_WAIT,
    SYNCED,
    NEEDS_ACTION
}

data class NoteEditorUiState(
    val title: String = "",
    val content: String = "",
    val dirtyLocal: Boolean = false,
    val savingLocal: Boolean = false,
    val syncPhase: SyncPhase = SyncPhase.UNKNOWN
)

@Composable
fun NoteEditorScreen(
    state: NoteEditorUiState,
    onTitleChange: (String) -> Unit,
    onContentChange: (String) -> Unit,
    onSaveLocal: () -> Unit
) {
    Column(modifier = Modifier.padding(16.dp)) {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề") },
            modifier = Modifier.fillMaxWidth()
            // Không disabled vì WorkManager đang chạy.
        )
        OutlinedTextField(
            value = state.content,
            onValueChange = onContentChange,
            label = { Text("Nội dung") },
            modifier = Modifier.fillMaxWidth()
        )

        if (state.dirtyLocal) {
            Text("Có thay đổi chưa lưu trên thiết bị")
        }

        Button(
            enabled = state.dirtyLocal &&
                !state.savingLocal,
            onClick = onSaveLocal
        ) {
            Text(
                if (state.savingLocal) {
                    "Đang lưu trên thiết bị..."
                } else {
                    "Lưu trên thiết bị"
                }
            )
        }

        val syncLabel = when (state.syncPhase) {
            SyncPhase.UNKNOWN -> "Đang kiểm tra đồng bộ"
            SyncPhase.PENDING ->
                "Đã lưu trên thiết bị · Chờ đồng bộ"
            SyncPhase.SENDING ->
                "Đang đồng bộ · Vẫn có thể soạn"
            SyncPhase.RETRY_WAIT ->
                "Chưa đồng bộ · Sẽ thử lại"
            SyncPhase.SYNCED -> "Đã đồng bộ"
            SyncPhase.NEEDS_ACTION ->
                "Cần xử lý vấn đề đồng bộ"
        }
        Text(syncLabel)
    }
}
```

Đoạn trên là **Composable thuần**; ViewModel thật cần quản lý bản nháp, local save error và ánh xạ Flow từ Room. Nếu Room transaction bị lỗi, **không** chuyển `dirtyLocal` thành false và không nói “đã lưu trên thiết bị”; giữ nháp để người dùng thử lại. Trong sản phẩm thật có thể thêm thao tác giải quyết sync issue, thông báo khả năng truy cập (TalkBack) và string resources.

Cách route thu thập state theo vòng đời:

```kotlin
// Bên trong một @Composable route đã nhận viewModel.
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

val ui by viewModel.uiState.collectAsStateWithLifecycle()

NoteEditorScreen(
    state = ui,
    onTitleChange = viewModel::onTitleChanged,
    onContentChange = viewModel::onContentChanged,
    onSaveLocal = viewModel::saveLocally
)
```

Đây là **phần thân route**, cần ViewModel phù hợp. `viewModelScope` có thể lưu Room và quản lý state UI, nhưng **không** tự thay `WorkManager` làm đường đồng bộ duy nhất. Không gọi `scheduler.requestSync` trực tiếp trong thân Composable mỗi lần recomposition.

### 12.3. Đã lưu local không đồng nghĩa đã sync

Một sự kiện broadcast chỉ yêu cầu **thử xử lý công việc**, không được chuyển `SyncPhase.SYNCED` ngay khi nhận. Khi app restart, Room Flow tái dựng trạng thái nghiệp vụ; Snackbar của receiver hoặc biến `isUploading` trong Activity không phải nguồn sự thật lâu dài.

Nếu muốn hiển thị WorkInfo cho debug, nên tách `WorkInfo` kỹ thuật với trạng thái note đã ACK. Chỉ kết luận đã đồng bộ khi repository đã xác nhận phiên bản local mới nhất, outbox rỗng và không có issue thuộc ghi chú đó.

## 13. Kiểm thử nhận broadcast ngắn và chuyển giao chính xác

Một test tốt phải phân biệt ba điều: **receiver nhận đúng tín hiệu**, **scheduler nhận yêu cầu**, và **dữ liệu thực sự được đồng bộ**. Chúng không xảy ra đồng thời.

### 13.1. Unit test đường định tuyến action

Tách hàm kiểm tra action thành logic nhỏ, không cần thật sự gửi system protected broadcast trong unit test:

```kotlin
// receiver/ReceiverDecision.kt
import android.content.Intent

fun shouldRequestSync(action: String?): Boolean =
    action == Intent.ACTION_MY_PACKAGE_REPLACED
```

```kotlin
// test/ReceiverDecisionTest.kt
import android.content.Intent
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ReceiverDecisionTest {
    @Test
    fun onlyOwnPackageReplacedRequestsSync() {
        assertTrue(
            shouldRequestSync(
                Intent.ACTION_MY_PACKAGE_REPLACED
            )
        )
        assertFalse(
            shouldRequestSync(
                Intent.ACTION_BOOT_COMPLETED
            )
        )
        assertFalse(
            shouldRequestSync(null)
        )
        assertFalse(
            shouldRequestSync("com.example.UNKNOWN")
        )
    }
}
```

Đây là unit test **logic quyết định** (hằng action Android có thể được compiler inlined); nó **không tự chứng minh** manifest đã đăng ký đúng hoặc WorkManager đã lưu work. Receiver ở mục 6 có thể gọi `shouldRequestSync(intent.action)` để dùng chung quy tắc trong test.

### 13.2. Kiểm thử receiver trên Android và manifest

Trong instrumentation/emulator hoặc test environment phù hợp:

1. Tạo một **explicit test broadcast không protected** được khai riêng cho build QA, hoặc dùng cơ chế test receiver trực tiếp theo lifecycle — **không giả định shell/app bình thường luôn có quyền giả mạo** `ACTION_BOOT_COMPLETED`/`ACTION_MY_PACKAGE_REPLACED` của hệ thống.
2. Xác minh đúng action được nhận, action lạ bị bỏ và receiver chỉ gọi scheduler **một lần theo logic**.
3. Đảm bảo `onReceive()` trả về nhanh trong cold start; không có truy vấn DB nặng, network hoặc thao tác `Thread.sleep`.
4. Kiểm tra `android:exported`, component permissions và manifest merge trong **variant release**.
5. Gửi lặp nhiều tín hiệu để kiểm tra không sinh quá nhiều worker/duplicate operation.
6. Kiểm tra receiver không hiển thị Activity/dialog từ background; nếu cần phản hồi cho người dùng, dùng notification theo quyền và chính sách tương ứng.

**Không đặt một giới hạn millisecond cứng vào unit test để tuyên bố Android bảo đảm**; thời gian trên CI/emulator thay đổi. Đo phân phối latency và kiểm tra Logcat/ANR traces để đánh giá có blocking/initialization đáng kể.

### 13.3. Kiểm thử WorkManager với TestDriver

AndroidX cung cấp `work-testing`/`WorkManagerTestInitHelper` và `TestDriver` để điều khiển constraints trong môi trường test. Quy trình tổng quát:

1. Khởi tạo WorkManager dành riêng cho test với đúng `Configuration` và **WorkerFactory** phù hợp với `NotesOutboxWorker`.
2. Tạo `OneTimeWorkRequest` có `NetworkType.CONNECTED` với worker fake/repository fake.
3. Cho công việc vào hàng đợi, chưa cấp điều kiện mạng; kiểm tra fake gateway **chưa bị gọi**.
4. Sau đó dùng `TestDriver.setAllConstraintsMet(request.id)` nếu phù hợp version work-testing để làm đủ constraints.
5. Cho fake gateway trả `TemporaryFailure`, xác nhận WorkManager retry và **operation vẫn ở Room**.
6. Điều khiển lần retry tiếp theo bằng test utilities tương ứng, cho fake trả `Ack`, kiểm tra ACK metadata và xóa đúng operation.
7. Không dừng ở assert WorkInfo `SUCCEEDED`; phải assert **Room note/outbox** và dữ liệu owner đúng.

Đây là **quy trình test cần tích hợp vào source set `androidTest`**, không phải test đã chạy trên tài liệu này. Khi dùng Hilt, cung cấp `HiltWorkerFactory` và fake bindings; thiếu factory có thể làm test fail lúc Worker được khởi tạo, không phải fail vì retry logic.

### 13.4. Kiểm thử race và dữ liệu bền vững

| Ca test | Thao tác kiểm soát | Kết quả đúng |
| --- | --- | --- |
| Offline và có broadcast | Room có op-17-r2, mạng chưa đủ điều kiện. | Receiver nhanh; Work chờ; outbox vẫn có op. |
| Receiver gọi hai lần | Gửi cùng tín hiệu hợp lệ 2 lần. | Unique work/coalescing không tạo hai POST tác động riêng biệt. |
| Process chết ngay sau Room commit | Ghi note + op, dừng app trước enqueue. | Startup catch-up tìm op và schedule lại. |
| Process chết ngay sau server ACK | Server đã nhận op, Room chưa kịp xóa. | Retry **cùng op ID/payload**, server dedup. |
| User sửa khi Worker gửi bản cũ | Op-17-r2 đang gửi, user lưu r3. | TextField vẫn enabled, ACK r2 không xóa hoặc ghi đè r3. |
| Hết token | Fake trả 401. | Giữ note; yêu cầu login, không retry mù. |
| Server conflict | Fake trả 409. | Operation blocked/issue, không ghi đè server. |
| Mạng biến mất giữa request | Ngắt constraint/transport. | Worker hợp tác cancellation; retry hoặc đợi scheduler. |
| WorkManager KEEP race | Worker vừa đọc outbox rỗng, op mới được chèn. | Catch-up/re-enqueue bảo đảm op mới không kẹt vô hạn. |
| BOOT receiver với target 35 | Thử flow giả định start `dataSync` FGS từ boot. | App **không** dùng đường bị cấm, tránh exception. |
| Direct Boot | Thử trước khi user unlock khi có luồng hỗ trợ. | Không đọc credential-encrypted notes sớm hoặc rò rỉ dữ liệu. |
| Đổi tài khoản A→B | Outbox A còn, Worker chạy trong phiên B. | Không gửi A bằng token B, không gán ACK A vào B. |
| Manifest vs runtime receiver | Đóng Activity/unregister. | Không còn callback từ receiver chỉ thuộc Activity. |
| goAsync bị lỗi trong bước ngắn | Fake executor báo lỗi/nhánh task throw. | `finish()` vẫn được gọi, không giữ broadcast treo. |
| App bị hạn chế battery/background | Chạy trên thiết bị/phiên bản tương ứng. | Không hứa thời gian sync cố định; giữ pending bền vững. |

### 13.5. Chẩn đoán ANR và WorkManager chờ chạy

Nếu ứng dụng có dấu hiệu “Broadcast of Intent” ANR hoặc nhận event nhưng upload không bắt đầu, kiểm tra đúng tầng:

- **Receiver:** `onReceive()` có blocking Room/network, `Thread.sleep`, `runBlocking`, lock giữ lâu, `goAsync()` không gọi `finish()` không?
- **Manifest:** receiver có bị implicit broadcast restrictions, sai `android:exported`, sai action, thiếu permission hoặc chưa được hệ thống phân phối không?
- **Scheduler:** `requestSync` có được gọi/WorkRequest có được chấp nhận; `KEEP` có work cũ; constraints có làm Work chờ không?
- **Worker:** factory/DI có tạo được Worker, coroutine có bị cancel, có retry/failure/timeout không?
- **Data:** Room outbox có pending thật không, có bị xóa trước ACK, có lỗi owner/auth/revision không?
- **Hệ thống:** mạng, Doze, battery restrictions, OEM policy, quota và target SDK có đang hạn chế công việc nền?
- **Backend:** request đã tới server chưa, có response/ACK hợp lệ, có idempotency hay conflict không?

Dùng Logcat đã redact, WorkManager diagnostics, Room test DB và Android Studio profiler/Perfetto để tách thời gian xử lý main thread khỏi thời gian Worker chạy. **Không đổ lỗi cho receiver** chỉ vì Worker chưa chạy ngay: đó có thể là hành vi scheduler hợp lệ.

## 14. Bảng lỗi thường gặp và cách khắc phục

| Dấu hiệu / phản mẫu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `onReceive()` gọi Retrofit rồi `Thread.sleep` nhiều lần | Blocking main thread, dễ ANR và không có bảo đảm sống qua process death. | Receiver chỉ enqueue; Worker làm mạng và retry. |
| Dùng `CoroutineScope(Dispatchers.IO).launch` ngay trong receiver | Coroutine không tự được hệ thống duy trì sau `onReceive()`. | WorkManager/JobScheduler hoặc cơ chế phù hợp, kèm Room state. |
| Dùng `goAsync()` để upload tệp lớn | Thời gian broadcast vẫn bị giới hạn; dễ quên `finish()`. | Chỉ thao tác rất ngắn trong goAsync; tệp lớn giao API transfer/WorkManager phù hợp. |
| `goAsync()` chỉ finish khi thành công | Một exception làm pending broadcast treo. | `try/finally`, xử lý nhánh executor từ chối, không retry trong receiver. |
| Gọi `runBlocking` trong receiver | Chặn main thread khi coroutine chờ. | Đọc metadata cực nhỏ hoặc lập lịch bất đồng bộ. |
| Bật foreground service từ bất kỳ broadcast nào | Background start restrictions, type/permission/timeout. | Kiểm tra API 12+ và FGS type; ưu tiên Worker cho sync deferrable. |
| Start FGS `dataSync` từ `BOOT_COMPLETED` khi target API 35+ | Một đường start bị Android 15 hạn chế. | Dùng cơ chế scheduler/worker được phép; không mở FGS bị cấm. |
| Dùng `CONNECTIVITY_ACTION` trong manifest để chờ Wi-Fi | Implicit/manifest restrictions trên Android mới. | Network constraint WorkManager; `NetworkCallback` cho UI realtime. |
| Cho rằng mọi broadcast manifest đều nhận bất kể app state | Một số implicit bị cấm, cached broadcasts có thể bị trì hoãn. | Xem doc action/version và có đường catch-up. |
| Dùng priority của receiver để định thứ tự toàn hệ thống | Android 16 không bảo đảm thứ tự qua các process. | Không xây luồng nghiệp vụ phụ thuộc thứ tự broadcast giữa app. |
| Không nêu `android:exported` khi có intent filter | Manifest target mới có yêu cầu bắt buộc, có thể làm build fail. | Khai báo rõ exported/permission theo use case. |
| Receiver exported nhận một `noteId` bất kỳ rồi upload | App khác có thể kích hoạt gây gửi sai owner. | Không expose nếu không cần; validate source, quyền và ownership. |
| Gửi token/nội dung note trong broadcast extras | Tăng nguy cơ rò rỉ/giả mạo. | Chỉ dùng action/ID nhỏ, dữ liệu nghiệp vụ ở Room. |
| Enqueue xong rồi xóa pending operation | Server chưa ACK, app chết sẽ mất khả năng retry. | Chỉ xóa đúng operation khi ACK hợp lệ được ghi vào Room. |
| `KEEP` là bảo đảm không bỏ sót mọi operation mới | Race khi Worker vừa drain trống. | Startup/catch-up hoặc scheduling/drain protocol chặt chẽ. |
| Mỗi broadcast tạo `REPLACE` và hủy Worker cũ | Request mạng cũ có thể đã tới server; retry lặp tạo trùng. | Coalesce unique work và server idempotency. |
| Worker tạo operation ID mới sau timeout | Backend có thể coi retry là hành động mới. | Giữ operation ID/payload snapshot bất biến. |
| Một Worker gửi outbox A bằng token B | Sai owner khi người dùng chuyển tài khoản. | Phân vùng owner + credential per-session, kiểm tra backend. |
| ACK op-1 ghi đè toàn bộ note khi có bản mới | Mất dữ liệu local revision mới. | Đọc lại latest note trong transaction, chỉ cập nhật sync metadata. |
| WorkInfo `SUCCEEDED` → toàn bộ UI “Đã đồng bộ” | Một số note có thể blocked/pending hoặc vừa được sửa. | Suy trạng thái từng note từ Room ACK/outbox và issue. |
| Worker Hilt có constructor dependency nhưng thiếu Factory | WorkManager không tạo được class. | Cấu hình HiltWorkerFactory/DI và test startup. |
| Receiver tạo Room/Retrofit mỗi lần chạy | Cold start chậm, tài nguyên dư, nguy cơ giữ main thread. | Dùng app-scoped DI, receiver chỉ lập lịch. |
| Direct Boot đọc Room chứa ghi chú trước unlock | Credential-encrypted storage chưa sẵn sàng. | Dùng `BOOT_COMPLETED` sau unlock hoặc thiết kế Direct Boot đúng phạm vi. |
| Mỗi lần mở màn tạo thêm runtime receiver không unregister | Leak Activity và nhận nhiều callback trùng. | Đăng ký/hủy theo lifecycle, ví dụ `DisposableEffect`. |
| Test bằng gửi protected broadcast tùy ý qua `adb shell` | Hệ thống có thể hạn chế người gửi; không chứng minh manifest/scheduler. | Dùng instrumentation/QA broadcast hợp lệ và test action riêng. |
| Đặt network constraint là bảo đảm HTTP thành công | CONNECTED không chắc DNS/server/token hoạt động. | Phân loại error và retry/backoff an toàn. |
| Không thử trạng thái background restricted | Job/broadcast có thể bị trì hoãn. | Device/emulator matrix, để outbox bền vững và thông báo thực tế. |
| Chỉ thử debug, bỏ release manifest | Auto-init, minification, receiver exported có thể khác. | Kiểm tra merged manifest/release variant và test máy thật. |

## 15. Bài thực hành: receiver nhận update, Worker đồng bộ mà không làm chậm ứng dụng

**Bối cảnh:** Ứng dụng NotePocket dùng Kotlin, Jetpack Compose, ViewModel, Room và WorkManager. Người dùng **có thể dùng offline**. Khi họ lưu ghi chú, repository ghi note và pending operation trong **một Room transaction**. Đồng bộ chỉ chạy sau khi hệ thống cấp điều kiện. Backend hỗ trợ **idempotency key theo `operationId`** và xác nhận revision.

Dữ liệu lúc ban đầu:

| Thuộc tính | Giá trị |
| --- | --- |
| Tài khoản đang đăng nhập | `account-a` |
| Ghi chú | `local-17`, tiêu đề “Ôn Kotlin” |
| `localRevision` | 2 |
| `acknowledgedRevision` | 1 |
| Outbox | `op-17-r2` (snapshot rev2, trạng thái `PENDING`) |
| Kết nối | Offline |
| Target app ở tình huống thực hành | Android 15 (API 35), dùng Google Play target policy phù hợp |
| Receiver | `PackageReplacedReceiver` chỉ nghe `ACTION_MY_PACKAGE_REPLACED` |
| WorkRequest | Unique name `notes-outbox-sync`, `NetworkType.CONNECTED`, `KEEP` |
| UI | Có hai ô tiêu đề/nội dung, nút “Lưu trên thiết bị”, nhãn sync |

Timeline **chính**:

```text
t0: Người dùng đang offline, op-17-r2 vẫn trong Room.
t1: NotePocket được cập nhật → Android gửi ACTION_MY_PACKAGE_REPLACED.
t2: Receiver kiểm tra action và enqueue WorkManager rồi trả về.
t3: Trong lúc Work chờ mạng, người dùng sửa tiêu đề thành
    "Ôn Kotlin và Flow", lưu localRevision=3, tạo op-17-r3.
t4: Có mạng; Worker gửi op-17-r2 và backend ACK rev2.
t5: Worker gửi op-17-r3 và backend ACK rev3.
t6: Một tín hiệu cập nhật/kiểm tra trùng lại được nhận.
```

Ở t4, **response rev2 đến sau khi rev3 đã được lưu local**. Các câu hỏi có ghi “ca độc lập” sẽ dùng dữ kiện riêng, không được cộng dồn thành một timeline khác trừ khi đề nói rõ.

### Đề bài

**1.** Ở `t1–t2`, `PackageReplacedReceiver.onReceive()` nên thực hiện chính xác những bước nào? Có nên mở Room, gọi Retrofit rồi đợi đủ hai ACK trước khi trả về không?

**2.** Một lập trình viên muốn thay receiver bằng `goAsync()` và trực tiếp upload trong 60 giây. Điều này có phù hợp không? `PendingResult.finish()` phải được xử lý như thế nào nếu chỉ có thao tác ngắn?

**3.** Vì sao `ACTION_MY_PACKAGE_REPLACED` là ví dụ cho manifest receiver, còn hiển thị phần trăm pin trên Compose nên đăng ký receiver theo lifecycle? Chỉ ra nơi cần `unregisterReceiver`.

**4.** Có thể dùng `CONNECTIVITY_ACTION` trong manifest để “mở app và upload ngay khi Wi-Fi kết nối” trên target Android mới không? Giải pháp thay thế cho đồng bộ offline là gì?

**5.** Ở `t2`, hãy viết cấu hình WorkRequest có `NetworkType.CONNECTED`, exponential backoff 30 giây, unique name `notes-outbox-sync` và policy `KEEP`. Việc enqueue có nghĩa hai note đã được server nhận chưa?

**6.** Ở `t3`, Work vẫn chờ mạng. Room phải chứa những operation nào và giá trị `localRevision/acknowledgedRevision` ra sao?

**7.** Sau ACK `op-17-r2` ở `t4`, tiêu đề, `localRevision`, `acknowledgedRevision` và outbox còn lại là gì? Vì sao không được báo `SYNCED` ở thời điểm này?

**8.** Sau ACK `op-17-r3` ở `t5`, khi không có error/operation khác, điều kiện nào cho phép note hiển thị `SYNCED`?

**9.** Ở `t6`, receiver nhận sự kiện lặp. `KEEP` bảo vệ điều gì? Vì sao vẫn cần operation ID và cơ chế idempotency phía server?

**10.** **Ca độc lập:** WorkManager đang xử lý op-17-r2, client timeout sau khi server đã xử lý. Lần retry được phép tạo operation ID mới không? WorkManager bảo đảm điều gì và không bảo đảm điều gì?

**11.** **Ca độc lập:** Worker vừa đọc outbox rỗng thì người dùng thêm một operation mới; scheduler dùng `KEEP`. Mô tả race và đưa ra một đường khắc phục.

**12.** **Ca độc lập:** app chết sau transaction Room tạo operation mới nhưng **trước** khi `requestSync` được gọi. Khi mở lại, có được bỏ qua operation đó vì không có broadcast mới không?

**13.** **Ca độc lập:** người dùng chuyển từ account A sang account B trong khi Worker của A chưa chạy. Có được dùng token B để gửi payload A không? Vì sao?

**14.** **Ca độc lập:** trong receiver `BOOT_COMPLETED` trên app target API 35, lập trình viên gọi `startForegroundService` với type `dataSync`. Việc đó có được phép mặc định không? Nên dùng cơ chế nào cho pending note sync?

**15.** **Ca độc lập:** nhận `LOCKED_BOOT_COMPLETED` trước khi người dùng mở khóa, trong khi Room notes nằm ở credential-encrypted storage. Có nên đọc Room đó ngay không? Giải thích.

**16.** **Ca độc lập:** ứng dụng muốn báo thức chính xác 06:00 mỗi ngày. Có thể dùng `PeriodicWorkRequest` hoặc receiver priority để bảo đảm đúng giờ không? Công cụ nào thích hợp hơn?

**17.** Vì sao `SyncPhase.SENDING` trong UI không được đặt `enabled=false` cho các `OutlinedTextField`? Cần phân biệt lưu local với sync server thế nào?

**18.** Liệt kê ít nhất **tám ca kiểm thử** gồm ANR/receiver nhanh, duplicate broadcast, WorkManager constraints, timeout, ACK cũ, restart, Android 15 FGS restrictions và tài khoản.

### Tự đối chiếu

**1.** Receiver so sánh `intent.action` với `ACTION_MY_PACKAGE_REPLACED`; nếu đúng, gọi `NotesSyncScheduler.requestSync(applicationContext)` rồi trả nhanh. Không đọc toàn bộ Room, không gọi Retrofit, không chờ ACK trong receiver. Dữ liệu đã được lưu trong Room outbox.

**2.** `goAsync()` vẫn phải kết thúc broadcast nhanh, không cho upload dài 60 giây. Nếu dùng cho một thao tác ngắn ngoài main thread, `PendingResult.finish()` được gọi **chính xác một lần** ở `finally` và đường executor từ chối; không chờ mạng trong receiver.

**3.** `ACTION_MY_PACKAGE_REPLACED` là sự kiện hệ thống được phép theo phạm vi phù hợp, có thể được nhận khi Activity không còn hoạt động. `ACTION_BATTERY_CHANGED` dùng cho thông tin UI khi đang mở, đăng ký động; `DisposableEffect.onDispose` phải `unregisterReceiver`. Không đăng ký lặp qua mỗi recomposition.

**4.** Không dựa vào manifest `CONNECTIVITY_ACTION` vì hạn chế implicit/network broadcasts ở Android mới. Ghi pending operation Room và dùng WorkManager `NetworkType.CONNECTED`; UI mạng realtime nếu cần dùng network callback theo lifecycle.

**5.** Dùng `OneTimeWorkRequestBuilder<NotesOutboxWorker>()`, `Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED)`, `BackoffPolicy.EXPONENTIAL` 30 giây, `enqueueUniqueWork("notes-outbox-sync", ExistingWorkPolicy.KEEP, request)`. Enqueue **không** nghĩa server đã nhận; Worker có thể vẫn chờ constraint.

**6.** Sau t3, Room có `localRevision=3`, `acknowledgedRevision=1`; outbox còn `op-17-r2` và `op-17-r3`. Nội dung local là “Ôn Kotlin và Flow”, dù server mới xác nhận rev1.

**7.** Sau ACK rev2, note vẫn có title “Ôn Kotlin và Flow”, `localRevision=3`, `acknowledgedRevision=2`. Xóa **đúng `op-17-r2`**, giữ `op-17-r3`. Vì `acknowledgedRevision < localRevision` và outbox chưa rỗng, chưa được báo `SYNCED`.

**8.** Khi server ACK rev3, `acknowledgedRevision=localRevision=3`, không còn pending operation và không có issue/conflict cần xử lý, UI có thể hiện `SYNCED`. Worker `SUCCEEDED` tự nó chưa phải điều kiện đủ nếu có dữ liệu khác.

**9.** `KEEP` giảm enqueue trùng khi có unique work đang chờ/chạy, nhưng không giải quyết request HTTP đã tới server rồi client retry. `operationId` ổn định + backend idempotency mới hạn chế tạo tác động trùng; mọi signal lặp không được tạo thêm operation mới cho cùng lần lưu.

**10.** Retry **cùng op-17-r2 và payload snapshot rev2**, không sinh ID mới. WorkManager quản lý lịch/retry theo điều kiện, **không bảo đảm exactly-once business effect** trên backend hoặc thời gian hoàn tất chính xác.

**11.** Worker xem outbox rỗng → operation mới được chèn → `enqueueUniqueWork(KEEP)` bỏ yêu cầu do Worker cũ chưa kết thúc → Worker cũ kết thúc → operation mới có nguy cơ kẹt. Cần startup/catch-up hoặc thiết kế scheduler/drain/re-enqueue có kiểm tra cuối; `APPEND_OR_REPLACE` có thể phù hợp với coalescing nhưng không tự giới hạn số request.

**12.** Không bỏ qua. Room operation vẫn còn bền vững, coordinator quét outbox khi mở lại/phiên thích hợp và enqueue WorkManager. Không xóa dữ liệu hoặc tạo operation ID mới chỉ vì không có broadcast mới.

**13.** Không. Outbox A cần giữ owner A và credential A hợp lệ theo policy, hoặc tạm hoãn cho đến khi A đăng nhập lại. Không chuyển payload A sang account B; backend cũng phải xác minh ownership.

**14.** App target Android 15+ không được start FGS `dataSync` trực tiếp từ `BOOT_COMPLETED` theo hạn chế của hệ thống. Với note sync có thể trì hoãn, dùng WorkManager/Room outbox phù hợp và kiểm tra constraint/quota. Không dùng catch exception rồi cố upload trên thread receiver.

**15.** Không đọc credential-encrypted Room khi người dùng chưa unlock. Chỉ làm tác vụ Direct Boot đúng phạm vi trong device-protected storage nếu có lý do được phép, hoặc chờ `BOOT_COMPLETED`/user unlock để xử lý database ghi chú.

**16.** Không. Periodic WorkManager có khoảng lặp tối thiểu nhưng thời điểm chạy tùy scheduler/constraints; priority broadcast giữa app/process cũng không bảo đảm thứ tự theo Android 16. Báo thức đúng giờ nên đánh giá `AlarmManager` và quyền/chính sách exact alarm tương ứng.

**17.** `SENDING` nói bản đã lưu trong Room đang được upload, không quyết định quyền gõ nội dung mới. TextField vẫn enabled; local commit chỉ báo đã lưu trên thiết bị khi Room transaction thành công; server ACK mới quyết định đã sync bản mới nhất.

**18.** Ví dụ: receiver chỉ xử lý action đúng và trả nhanh; `goAsync()` lỗi vẫn `finish()`; duplicate broadcast không nhân operation; Work chờ khi offline; khi online Worker chạy đúng constraint; timeout retry cùng operation ID/payload; ACK rev2 sau khi rev3 đã lưu không đè rev3; process death giữa Room commit/enqueue; `KEEP` race; 401/409 giữ dữ liệu; Android 15 boot FGS bị hạn chế; Direct Boot không truy cập note sớm; đổi A→B không gửi outbox A bằng token B; Compose nhập được khi `SENDING`.

## 16. Checklist triển khai và phát hành Android

Trước khi đưa receiver và đồng bộ nền vào bản Google Play:

- **Tính cần thiết:** chỉ đăng ký receiver có use case rõ, không thêm `BOOT_COMPLETED` chỉ để “WorkManager chắc hơn” khi không cần.
- **Nhanh:** `onReceive()` không có network, sleep, Room scan/migration nặng hoặc vòng retry; kiểm tra cold start/ANR.
- **goAsync:** chỉ dùng cho việc cực ngắn, gọi `finish()` đúng một lần mọi đường lỗi, không dùng để upload lâu.
- **Manifest:** receiver action/permission/`android:exported` đúng; kiểm tra merged manifest và build variant; không dựa vào implicit broadcast bị cấm.
- **Vòng đời:** receiver đăng ký trong Activity/Compose được unregister khi không còn cần; không giữ context leak.
- **An toàn:** không nhận ID/token/nội dung từ broadcast untrusted mà không xác minh; tránh log dữ liệu người dùng.
- **Cơ chế nền:** chọn WorkManager cho việc bền vững có thể trì hoãn; FGS/JobScheduler/AlarmManager chỉ khi phù hợp yêu cầu và luật API hiện hành.
- **Constraints:** chỉ dùng điều kiện mạng/sạc/pin có căn cứ; không hứa lịch chính xác.
- **Dữ liệu:** Room note và operation commit trong cùng transaction; không đưa payload lớn vào Intent/WorkManager Data.
- **Idempotency:** operation ID/payload ổn định qua retry và backend dedup; ACK cũ không ghi đè local revision mới.
- **Worker:** DI/WorkerFactory tạo được worker, retry/cancellation đúng, không nuốt `CancellationException`.
- **Recovery:** có catch-up cho process chết giữa commit/enqueue và race `KEEP`; không phụ thuộc một broadcast duy nhất.
- **Tài khoản:** outbox phân vùng owner, Worker không dùng token B cho dữ liệu A, backend kiểm tra quyền.
- **UI:** ViewModel/Compose đọc Room Flow theo lifecycle, hiển thị local save và sync riêng, TextField không khóa vì upload.
- **Phiên bản Android:** test manifest implicit receiver restrictions, cached broadcast, FGS types/boot restrictions, Direct Boot, quota và background restrictions.
- **Kiểm thử:** unit action dispatch, WorkManager test helper, Room integration, fake HTTP, process death, ANR, test trên emulator và thiết bị.
- **Hiệu năng/phát hành:** theo dõi ANR/Android vitals, battery/network usage, worker run attempts; staged rollout và không đánh đổi dữ liệu người dùng lấy một “sửa nhanh” như destructive migration.

## Ghi nhớ

**Receiver nhận thông báo, không phải nơi hoàn thành mọi công việc.** `onReceive()` cần trả về nhanh; `goAsync()` chỉ hỗ trợ một chút xử lý ngắn ngoài main thread và vẫn phải `finish()` trong giới hạn broadcast. Với đồng bộ ghi chú có thể đợi mạng và cần tồn tại sau vòng đời process, hãy giữ **Room outbox** và chuyển việc thực thi sang **WorkManager/CoroutineWorker** có constraints, retry và backend idempotency.

Không dùng một Service/FGS mở từ bất kỳ broadcast nào để lách giới hạn Android. Khi chọn giải pháp, kiểm tra Android 8 implicit broadcast restrictions, Android 12+ background FGS start, Android 14+ service types/while-in-use, Android 15 boot dataSync restrictions và Android 16 scheduler/priority changes. Mọi UI/metadata phải phân biệt **đã lưu local**, **đang chờ đồng bộ** và **đã được server ACK**.

### Tài liệu tham khảo chính thức

- [Android Developers — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts): receiver manifest/context, giới hạn implicit broadcast, nhận event và ANR.
- [Android Developers — BroadcastReceiver API](https://developer.android.com/reference/android/content/BroadcastReceiver): `onReceive()`, `goAsync()` và `PendingResult.finish()`.
- [Android Developers — Background work overview](https://developer.android.com/develop/background-work/background-tasks): chọn công cụ nền theo nhu cầu.
- [Android Developers — WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager): durable deferrable work.
- [Android Developers — Define Work Requests](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work): constraints, backoff và periodic work.
- [Android Developers — Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): unique work, WorkInfo, cancel/replace/append.
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/testing): `WorkManagerTestInitHelper`/`TestDriver`.
- [Android Developers — Background work restrictions](https://developer.android.com/develop/background-work/background-tasks/bg-work-restrictions): hạn chế chạy nền, quota và trạng thái battery-restricted.
- [Android Developers — Foreground service background-start restrictions](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start): ngoại lệ, `ForegroundServiceStartNotAllowedException` và quyền while-in-use.
- [Android Developers — Foreground-service changes](https://developer.android.com/develop/background-work/services/fgs/changes): thay đổi Android 14/15/16.
- [Android Developers — Android 15 behavior changes](https://developer.android.com/about/versions/15/behavior-changes-15): FGS `BOOT_COMPLETED` và timeouts.
- [Android Developers — Direct Boot](https://developer.android.com/privacy-and-security/direct-boot): device-protected/credential-protected storage.
- [Android Developers — Use AndroidX Core registerReceiver](https://developer.android.com/reference/androidx/core/content/ContextCompat): receiver flags và compatibility.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room local-first và đồng bộ mạng.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): DAO, transaction và Flow.
- [Android Developers — Compose lifecycle-aware state](https://developer.android.com/develop/ui/compose/state): `collectAsStateWithLifecycle`.
- [Kotlin — Coroutine cancellation](https://kotlinlang.org/docs/cancellation-and-timeouts.html): hủy hợp tác, không nuốt `CancellationException`.
