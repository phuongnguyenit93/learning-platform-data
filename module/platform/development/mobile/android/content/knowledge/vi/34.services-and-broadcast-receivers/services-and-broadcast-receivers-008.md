# Kiểm tra khi hệ thống dừng tiến trình hoặc người dùng buộc dừng ứng dụng

Một ứng dụng Android viết bằng **Kotlin và Jetpack Compose** có thể mở một màn hình ghi chú, chạy `Service`, lắng nghe một `BroadcastReceiver`, lưu ghi chú bằng **Room** và dùng **WorkManager** để đồng bộ sau khi mất mạng. Trong lúc đó, Android có quyền thu hồi tiến trình để quản lý bộ nhớ; người dùng cũng có thể đóng tác vụ, bấm **Stop** trong Task Manager hoặc chọn **Force stop** từ Settings. Những hành động nghe giống nhau nhưng **không có cùng ngữ nghĩa**. Một ứng dụng đúng phải giữ dữ liệu đã lưu, không gửi trùng thay đổi và không cố tự khởi động trái ý người dùng khi package bị buộc dừng.

Bài thuộc chương **Service và receiver** tập trung vào cách **kiểm thử từng kiểu dừng tiến trình** và kết quả có thể mong đợi ở `Activity`, `Service`, `BroadcastReceiver`, WorkManager và Room. Ví dụ xuyên suốt là sổ tay offline-first: tài khoản `acct-A` sửa `note-42`, Room lưu thay đổi chưa gửi trong outbox `op-101`, và ứng dụng lên lịch đồng bộ. Các đoạn mã là mô hình học tập độc lập; không giả định chúng đã được biên dịch hoặc chạy trên thiết bị thật.

## 1. Mục tiêu học tập và dữ kiện ban đầu

Sau bài học, bạn có thể:

1. Phân biệt **hệ thống thu hồi process**, **vuốt ứng dụng khỏi Recents**, **Force stop trong Settings**, và **Stop của Task Manager trên Android 13+**.
2. Giải thích vì sao `onDestroy()`, `onTaskRemoved()` hoặc `onReceive()` **không phải callback bảo đảm** trước khi một process bị kết thúc đột ngột.
3. Hiểu `START_NOT_STICKY`, `START_STICKY`, `START_REDELIVER_INTENT` trong **phạm vi system kill**; không suy chúng sẽ vượt qua force-stop.
4. Thiết kế receiver chạy ngắn, không dựa vào receiver động còn sống sau process death và không phát foreground service trái giới hạn Android.
5. Sử dụng Room transaction và outbox để giữ dữ liệu, WorkManager để lên lịch lại khi được phép, và `operationId` để đối soát HTTP khi server đã commit nhưng process bị kill trước ACK.
6. Quan sát dấu vết bằng Room, `WorkInfo`, `ApplicationExitInfo`, logcat và lệnh ADB mà không coi một tín hiệu đơn lẻ là bằng chứng tuyệt đối.
7. Xây dựng ma trận PASS/FAIL/INCONCLUSIVE cho ít nhất bốn tình huống độc lập, bảo vệ đúng tài khoản và không tự gửi dữ liệu khi người dùng đã buộc dừng ứng dụng.

**Dữ kiện minh họa:** server đang có ghi chú `note-42` thuộc `acct-A` tại version `v7`. Trên thiết bị, người dùng offline lưu bản sửa thứ nhất thành `localRevision=1` với `operationId=op-101`. Một API cập nhật hỗ trợ `If-Match: "v7"` và `Idempotency-Key: op-101`. Sau một transaction Room thành công, ứng dụng mới enqueue đồng bộ. Nếu người dùng sửa tiếp khi offline, một revision/operation mới sẽ được lưu; không ghi đè payload đã bắt đầu gửi.

## 2. Bảng phân biệt các hành động “dừng ứng dụng”

Đây là bảng quan trọng nhất trước khi viết test. Cần ghi rõ **ai dừng** và **thao tác được dùng**, không chỉ ghi “app bị kill”.

| Tình huống | Ý nghĩa chủ yếu | Kỳ vọng về callback và công việc nền |
| --- | --- | --- |
| Nhấn **Home**, Activity xuống nền | UI rời foreground; process có thể vẫn tồn tại. | Lifecycle Activity có thể chạy; **không** chứng minh process đã chết. |
| **Vuốt khỏi Recents** | Loại task của ứng dụng; cách hệ thống/OEM xử lý process có thể khác. | `onTaskRemoved()` có điều kiện, **không được bảo đảm cho mọi lần dừng**. Không mặc nhiên gọi đây là force-stop. |
| Android **thu hồi process** do thiếu bộ nhớ hoặc quản lý hệ thống | Process bị kill để thu hồi tài nguyên; dữ liệu trên đĩa còn nếu đã commit. | `onDestroy()` của Activity/Service **có thể không chạy**. Service có thể được tạo lại tùy loại và điều kiện; Worker có thể được lên lịch lại. |
| User vào **Settings → Apps → Force stop** | Package bị đặt vào trạng thái **stopped** và process bị dừng; người dùng đã yêu cầu ngừng hoạt động. | App **không tự khởi động lại nhờ broadcast/job thông thường** khi vẫn stopped. Chờ một cách mở lại hợp lệ từ người dùng/hệ thống. |
| Android 13+ **Task Manager → Stop** với app có foreground service | Tính năng dừng ứng dụng đang chạy FGS từ khu vực thông báo. | Toàn bộ process/back stack và thông báo FGS bị dừng; **không có callback khi bấm Stop**. Theo Android Developers, jobs/alarms đã lên lịch thông thường vẫn chạy theo lịch. **Khác Settings Force stop**. |
| Tác vụ bị `WorkManager.cancelWorkById()` hoặc worker stop vì constraint | Chỉ công việc cụ thể bị ngừng theo scheduler. | Có thể có cơ chế cancellation/`onStopped()` khi process còn sống; không đồng nghĩa toàn package bị force-stop. |
| **Reboot thiết bị** | Hệ điều hành và các process khởi động lại. | Cần kiểm thử lịch bền/boot restrictions và storage unlock; khác với package force-stop. |
| **Clear storage / uninstall** | Dữ liệu ứng dụng riêng bị xóa. | Không thể kỳ vọng Room/outbox còn lại như tình huống kill process thông thường. |

**Chú ý hai chữ “Stop” khác nhau:** lệnh ADB `am force-stop` mô phỏng hành vi Force stop của package; lệnh `cmd activity stop-app` (trên nền tảng hỗ trợ) dùng để kiểm thử hành vi **Task Manager Stop**. Không tráo hai lệnh này trong báo cáo. Đặc biệt, kết luận “mọi jobs đều bị hủy sau Task Manager Stop” là không đúng cho **jobs thông thường** theo tài liệu Android 13+. Một số loại job đặc biệt, như *user-initiated data transfer job*, có quy tắc Stop riêng.

### 2.1. Kỳ vọng tối thiểu: mất RAM không được làm mất dữ liệu đã ghi bền

```text
Người dùng bấm Lưu
       │
       ▼
Room transaction:
  note(localRevision=1) + outbox(op-101, PENDING)
       │ COMMIT thành công
       ▼
WorkManager.enqueueUniqueWork(...)
       │
       ├── Hệ thống kill process → phục hồi khi được phép
       ├── Task Manager Stop → app dừng, lịch jobs thường có thể tiếp tục
       ├── Settings Force stop → package stopped, không tự chạy nền
       └── Người dùng mở lại → kiểm tra phiên + đối soát outbox
                                  │
                                  ▼
                           Gửi an toàn khi được phép
                                  │
                                  ▼
                           Server ACK op-101
                                  │
                                  ▼
                           Room xác nhận revision 1
```

**Bằng chứng lưu bền** là dữ liệu trong Room sau khi process mới khởi tạo, không phải giá trị text đang hiện trong Compose trước lúc dừng. Một Activity hoặc ViewModel vẫn còn RAM sau khi nhấn Home không chứng minh ứng dụng chịu được process death.

### 2.2. Những nhận định cần tránh

- “Service trả `START_STICKY` nên chắc chắn khởi động lại sau Settings Force stop” — **sai phạm vi**.
- “Không thấy `onDestroy()` nên Android bị lỗi” — **không đúng** khi hệ thống kill process.
- “Vuốt Recents luôn là Force stop” — **không phải contract chung**.
- “`WorkInfo.SUCCEEDED` nghĩa là server đã nhận mọi ghi chú” — **sai** nếu Worker chỉ xử lý một phần queue.
- “Sau khi force-stop phải tự nhận một broadcast để tự hồi sinh” — **ngược ý người dùng và cơ chế stopped**.
- “Task Manager Stop luôn hủy toàn bộ jobs đã lên lịch” — không đúng với **scheduled jobs thông thường** theo hành vi Android 13+ được công bố.

## 3. Vòng đời tiến trình và giới hạn của callback

Android quản lý tuổi thọ process dựa trên mức quan trọng của thành phần đang hoạt động, mức độ người dùng tương tác và tài nguyên. Một app không thể sử dụng `while (true)`, một Service trống hoặc receiver đăng ký tràn lan để ép process sống mãi. Khi process chết đột ngột, **hệ thống không phải chạy lần lượt mọi hàm dọn dẹp trong ứng dụng**.

| Callback hoặc tín hiệu | Có ích để làm gì? | Không nên dùng để làm gì? |
| --- | --- | --- |
| `Activity.onPause()/onStop()` | Dừng hiệu ứng UI, bỏ observer, thay trạng thái foreground. | Commit **duy nhất** của bản ghi chú trước khi process chết; Android có thể kill khi không có callback được gọi như bạn kỳ vọng. |
| `Activity.onDestroy()` | Dọn tài nguyên cho vòng đời Activity khi được gọi. | Bằng chứng bắt buộc rằng người dùng đã Force stop. |
| `Service.onDestroy()` | Hủy resource của service khi framework gọi hủy có trật tự. | Bảo đảm ghi trạng thái cuối sau low-memory kill hoặc force-stop. |
| `Service.onTaskRemoved()` | Nhận sự kiện loại task **khi service vẫn đang chạy và cấu hình phù hợp**. | Callback chung cho Settings Force stop, Task Manager Stop và mọi dạng process kill. |
| `BroadcastReceiver.onReceive()` | Xử lý **một broadcast thực sự được phân phối**. | “Được gọi chắc chắn” khi package đang stopped hoặc khi một process bị kill. |
| `ListenableWorker.onStopped()` | Tín hiệu worker bị scheduler stop trong process còn khả năng xử lý callback. | Cơ chế lưu dữ liệu **duy nhất** nếu process bị kill tức thì. |
| `ApplicationExitInfo` | Tra cứu **lịch sử lý do** process rời đi khi ứng dụng khởi chạy lại (API 30+). | Callback real-time trước khi process bị kill, hoặc bằng chứng tuyệt đối về thao tác người dùng. |

### 3.1. Lưu trước khi trả “Đã lưu”

Trong Compose, khi người dùng bấm Lưu:

1. ViewModel gọi repository trên coroutine phù hợp.
2. Repository commit nội dung note và outbox **cùng một transaction Room**.
3. Khi commit thành công, UI mới nói **“Đã lưu trên thiết bị — Chờ đồng bộ”**.
4. Sau đó scheduler enqueue WorkManager. Nếu enqueue lỗi hoặc process chết ở khoảng giữa commit và enqueue, **outbox vẫn phải còn** để lần mở app sau đối soát.

Không trông đợi `onStop()` lưu bản nháp còn nằm trong `TextField` khi người dùng đã bấm Lưu trước đó. Nếu sản phẩm có autosave, chính autosave cũng phải commit theo quy tắc rõ ràng; không được chỉ cập nhật một `MutableStateFlow` rồi xem như ghi bền.

### 3.2. “Dừng” không phải một sự kiện đồng bộ với code đang chạy

Một worker đang gửi HTTP có thể bị kết thúc **trước** khi callback nhận response hoặc transaction ACK Room kịp chạy. Server có thể đã commit dù client không biết. Vì vậy một thiết kế chịu được kill phải coi kết quả mạng **chưa chắc chắn**, giữ operation ID và xác minh ACK ở lần xử lý sau, thay vì suy “process chết tức là request chắc chắn chưa tới server”.

## 4. Service bị dừng: hiểu đúng các giá trị trả về của onStartCommand

Một `Service` là **thành phần Android** có vòng đời riêng, nhưng thường vẫn chạy **trong process của ứng dụng**; nó không phải process riêng tự động và không có bảo đảm bất tử. Có thể phân biệt:

- **Started service:** component được gọi start; phương thức `onStartCommand()` trả về một chế độ mô tả cách system có thể khởi động lại trong một số trường hợp service bị kill.
- **Bound service:** component phục vụ client đang bind; khi mọi client unbind, bound-only service thường bị hủy. UI/Activity bị kết thúc có thể khiến kết nối bị ngắt.
- **Foreground service (FGS):** một service thực hiện công việc đủ điều kiện hiển thị thông báo cho người dùng theo policy, ưu tiên process cao hơn nhưng **vẫn có thể bị dừng** bởi người dùng/hệ thống và chịu các hạn chế bắt đầu/chạy nền theo phiên bản Android.
- **WorkManager worker:** cơ chế cho công việc nền bền và có thể trì hoãn; **không cần** tự giữ một Service sống liên tục chỉ để đẩy outbox.

### 4.1. START_NOT_STICKY, START_STICKY, START_REDELIVER_INTENT

| Return value | Khi **hệ thống kill process** trong lúc started service còn đang chạy | Không được suy diễn |
| --- | --- | --- |
| `START_NOT_STICKY` | Không chủ động tái tạo service nếu không còn start intent đang chờ; thích hợp khi công việc chưa xong sẽ được khôi phục qua hệ thống khác. | “Mọi intent luôn được redeliver” là sai. |
| `START_STICKY` | Hệ thống có thể tái tạo service ở tình huống phù hợp nhưng không nhất thiết redeliver last intent; `onStartCommand()` có thể nhận `null`. | “Intent cũ không bao giờ null” hoặc “vượt qua Force stop” đều sai. |
| `START_REDELIVER_INTENT` | Hệ thống lên kế hoạch tạo lại và chuyển lại start intent trước đó trong những điều kiện có hỗ trợ. | “Được xử lý đúng một lần” là sai; request cũ có thể chạy lại. |

**Phạm vi:** các chế độ này mô tả phục hồi **started service khi hệ thống kill process**, không phải quyền vượt qua package stopped state do người dùng Force stop. Chúng cũng không miễn trừ giới hạn tạo/background-start/FGS type/quota mới của Android.

### 4.2. Ví dụ Service chỉ ghi log vòng đời, không giả vờ bền

```kotlin
// com.example.notes.diagnostics.LifecycleProbeService.kt
package com.example.notes.diagnostics

import android.app.Service
import android.content.Intent
import android.os.IBinder
import android.os.Process
import android.util.Log

class LifecycleProbeService : Service() {
    override fun onCreate() {
        super.onCreate()
        Log.i("SvcProbe", "onCreate pid=" + Process.myPid())
    }

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        Log.i(
            "SvcProbe",
            "onStartCommand id=" + startId +
                " nullIntent=" + (intent == null)
        )

        // Chỉ probe vòng đời; không xử lý HTTP hoặc chạy lâu.
        // Chọn không sticky cho ví dụ để không lặp service vô ích.
        stopSelfResult(startId)
        return START_NOT_STICKY
    }

    override fun onTaskRemoved(rootIntent: Intent?) {
        Log.i("SvcProbe", "onTaskRemoved")
        super.onTaskRemoved(rootIntent)
    }

    override fun onDestroy() {
        Log.i("SvcProbe", "onDestroy")
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
```

Đoạn code **chỉ để quan sát callback**; vì `stopSelfResult(startId)` dừng service sau một thao tác rất ngắn, nó **không phù hợp** để đo Android giết một service đang chạy dài. Nếu muốn thử các chế độ `START_*`, cần dùng một probe có lifecycle và giới hạn nền **đúng chính sách nền tảng** và dừng sau khi kiểm thử, không giữ service rỗng chạy mãi để chờ bị kill.

Đăng ký một probe nội bộ trong manifest:

```xml
<!-- Trong <application>; dùng đúng class của bản debug/test -->
<service
    android:name=".diagnostics.LifecycleProbeService"
    android:exported="false" />
```

**Cảnh báo Android 8+:** app không được tự ý gọi `startService()` từ background rồi kỳ vọng chạy như trước; giới hạn background services và FGS start khác nhau theo targetSdk/platform. Thí nghiệm trên nên được khởi chạy từ UI foreground/luồng được phép. Không coi một service chạy thử là lựa chọn production cho đồng bộ ghi chú offline.

### 4.3. onTaskRemoved không phải callback cho mọi lần người dùng dừng

`onTaskRemoved()` được gọi trong điều kiện cụ thể khi task của ứng dụng bị loại và service đang chạy, với ảnh hưởng của `stopWithTask`/cấu hình liên quan. Nó **không được dùng** làm nơi duy nhất:

- Lưu bản ghi cuối cùng đang ở RAM.
- Tạo báo cáo “người dùng đã Force stop”.
- Tự tạo lịch báo thức để kéo ứng dụng sống lại.
- Xóa outbox vì cho rằng người dùng muốn hủy đồng bộ.

Một test đúng sẽ ghi “service có chạy tại thời điểm vuốt task không?”, “có cấu hình `stopWithTask` không?”, “API/OEM nào?”, rồi mới diễn giải việc thấy hoặc không thấy callback. **Không có `onTaskRemoved()` khi Task Manager Stop** không phải bằng chứng service bug.

### 4.4. Một foreground service cũng chịu quyền dừng của người dùng

Trên Android 13 (API 33) trở lên, **Task Manager** cho người dùng bấm **Stop** với app đang có foreground service. Khi đó Android dừng **toàn bộ process**, gỡ task/back stack và thông báo FGS mà không gửi callback cho ứng dụng tại thời điểm Stop. Một app không được tự làm hiện lại cùng FGS ngay sau đó như thể đây là crash cần vượt qua.

Ngoài ra, từ Android 14/15, **FGS types**, permission liên quan và chính sách bắt đầu FGS từ background/`BOOT_COMPLETED` có giới hạn ngày càng rõ. Ví dụ với ứng dụng target Android 15+, một receiver `BOOT_COMPLETED` **không được** dùng để khởi chạy FGS loại `dataSync`; nỗ lực này có thể ném `ForegroundServiceStartNotAllowedException`. Với sổ tay đồng bộ bền, sử dụng WorkManager/JobScheduler phù hợp thay vì tự phát FGS từ mọi broadcast.

## 5. BroadcastReceiver: chỉ hành động khi broadcast thực sự được phân phối

`BroadcastReceiver` là một entry point cho sự kiện. Một receiver khai báo trong manifest có thể khiến Android tạo process khi broadcast **được phép** phân phối; receiver đăng ký bằng `registerReceiver()` trong Activity/process chỉ tồn tại khi registration/process còn hiệu lực. Hai trường hợp này không thay thế nhau.

### 5.1. Manifest receiver và receiver động

| Loại | Khi nào nhận? | Sau process death / Force stop? |
| --- | --- | --- |
| **Context-registered receiver** | Được đăng ký trong vòng đời context/process, nhận các broadcast phù hợp trong thời gian đăng ký. | Khi process chết, registration mất; không thể giả định vẫn nhận được. |
| **Manifest-declared receiver** | Android có thể khởi tạo component khi một broadcast đủ điều kiện đến, theo restrictions/permission. | System kill thông thường **không đồng nghĩa** cấm phân phối mãi; nhưng khi package đang **stopped** do Force stop, không kỳ vọng tự chạy lại qua broadcast thông thường. |
| **ACTION_BOOT_COMPLETED receiver** | Broadcast hệ thống sau boot/điều kiện unlock theo nền tảng, cần permission. | Không phải đường vòng để bỏ trạng thái stopped; không được tự khởi chạy FGS bị cấm theo target/platform. |

Từ Android 8.0 (API 26), nhiều **implicit broadcast** không còn được phép đăng ký manifest cho app target API 26+ trừ ngoại lệ; `ACTION_BOOT_COMPLETED` là một ngoại lệ được liệt kê chính thức. Với thay đổi kết nối, nên dùng WorkManager `NetworkType.CONNECTED` hoặc callback mạng phù hợp khi app đang hoạt động, không phụ thuộc manifest receiver cho `CONNECTIVITY_ACTION` như API cũ.

### 5.2. onReceive phải nhanh, không phải nơi chạy đồng bộ mạng

Một receiver nên:

1. Xác minh `intent.action` đúng sự kiện cần xử lý.
2. Kiểm tra context/permission phù hợp, không tin extras từ ứng dụng khác nếu không được bảo vệ.
3. Enqueue một công việc nền **được phép** hoặc cập nhật một lượng state nhỏ.
4. Trả về nhanh; không giữ vòng lặp đợi mạng, không chạy HTTP nhiều phút ngay trong `onReceive()`.

`goAsync()` cho phép kết thúc thao tác ngắn trên thread khác và phải gọi `PendingResult.finish()`; nó **không mở ra thời gian vô hạn** để đồng bộ. Khi cần gửi outbox, WorkManager/JobScheduler xử lý tốt hơn. Nếu app nhận broadcast trong process vừa khởi tạo, đừng giả định singleton/field static từ lần chạy trước còn tồn tại.

### 5.3. BootReceiver chỉ gợi ý đối soát, không cố hồi sinh

Nếu sản phẩm **thật sự cần** một receiver tự quản lý để đăng ký lại lịch riêng sau boot, có thể minh họa:

```xml
<!-- app/src/main/AndroidManifest.xml (bên trong manifest) -->
<uses-permission
    android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

<!-- Bên trong <application> -->
<receiver
    android:name=".sync.BootReconcileReceiver"
    android:exported="false">
    <intent-filter>
        <action android:name="android.intent.action.BOOT_COMPLETED" />
    </intent-filter>
</receiver>
```

Receiver ví dụ **không đọc tất cả ghi chú và không gọi startForegroundService**:

```kotlin
// com.example.notes.sync.BootReconcileReceiver.kt
package com.example.notes.sync

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

class BootReconcileReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != Intent.ACTION_BOOT_COMPLETED) return
        // Chỉ dùng trigger ngắn, không mở Activity/FGS ở đây.
        SyncScheduler(context.applicationContext)
            .scheduleReconciliation()
    }
}
```

Đây là **receiver tùy chọn minh họa**; WorkManager tự có cơ chế lưu lịch/khôi phục trong những điều kiện được hỗ trợ. Không tự thêm receiver boot riêng chỉ vì muốn “bảo đảm WorkManager sống lại” mà chưa xác định nhu cầu thực. Nếu có logic reconcile, nó cần **idempotent** để một trigger sau boot, một trigger lúc mở app và một WorkRequest cũ không tạo nhiều request mạng không kiểm soát.

**Android 15+ lưu ý:** `ACTION_BOOT_COMPLETED` có thêm hành vi liên quan khi package thoát stopped state trong một số điều kiện; không dùng “nhận BOOT_COMPLETED” làm bằng chứng duy nhất rằng thiết bị vừa reboot. Tốt hơn dùng một test ghi boot session/time và phân biệt trigger từ app được mở lại với reboot thật.

### 5.4. Không tự cho người khác gửi broadcast để bật sync ngoài ý muốn

Nếu receiver xử lý custom action như `com.example.notes.ACTION_RECONCILE`, hãy cân nhắc `exported=false` hoặc permission phù hợp, validate intent, và đừng nhận `accountId/token/path` tùy ý để tự gửi dữ liệu. Tên action trong namespace riêng **không phải bảo mật**; bảo vệ bằng permission, identity, cấu trúc input và logic repository.

## 6. Force stop trong Settings: tôn trọng trạng thái stopped

Khi người dùng chọn **Settings → Apps → [ứng dụng] → Force stop**, Android không chỉ dọn process như một lần thu hồi bộ nhớ thông thường. Package được đánh dấu **stopped**, và theo cơ chế hệ thống một ứng dụng ở trạng thái này không tự khởi động lại bằng các yêu cầu nền thông thường. Việc app chưa nhận receiver hoặc Worker chưa chạy trong lúc vẫn stopped **không mặc nhiên là bug**.

### 6.1. Điều chắc chắn cần giữ và điều không nên hứa

| Thành phần | Sau Settings Force stop | Điều cần làm khi app được mở lại hợp lệ |
| --- | --- | --- |
| RAM/Compose/ViewModel | Biến mất cùng process. | Xây dựng lại UI từ Room/nguồn tin cậy; không tin cờ chỉ lưu RAM. |
| Started/foreground Service | Không còn chạy. | Không tự khởi động để “chống force-stop”; chỉ tạo lại nếu use case mới thực sự hợp lệ. |
| Dynamic BroadcastReceiver | Registration trong process cũ biến mất. | Đăng ký lại ở vòng đời thích hợp nếu tính năng còn cần. |
| Manifest receiver | Không mong nhận broadcast thông thường khiến package tự chạy khi còn stopped. | Phụ thuộc broadcast thực được phép, không tự mô phỏng quá trình “bù” vô hạn. |
| WorkManager/JobScheduler | Không dựa vào lịch nền để vượt qua quyết định force-stop; tác vụ có thể bị hủy/ngưng và thư viện phải đối soát khi app khởi động lại. | Đọc WorkInfo + outbox, enqueue lại **đúng các operation hợp lệ còn pending**; không hồi sinh mọi công việc từng có. |
| Room đã commit | Dữ liệu trên storage app-private vẫn tồn tại nếu user **không Clear storage/uninstall**. | Đọc lại note/outbox, kiểm tra bất biến trước đồng bộ. |
| Request HTTP đã tới server trước Stop | Có thể đã commit dù client không nhận response. | Retry/tra cứu **cùng operationId** với idempotency; không tạo dữ liệu trùng. |

**Phân biệt mất lịch với mất dữ liệu:** nếu WorkManager WorkRequest cũ không còn được chạy cho tới khi user mở app, **Room vẫn có thể còn bản ghi chưa gửi**. Do đó outbox trong Room mới là bằng chứng nghiệp vụ để khôi phục. Đừng thay “worker phải luôn tự chạy” bằng cách bí mật dùng alarm/broadcast/FGS để vượt Force stop.

### 6.2. Android 15+ có thay đổi liên quan BOOT_COMPLETED

Theo API `Intent.ACTION_BOOT_COMPLETED`, từ Android 15 (API 35) có trường hợp broadcast này được chuyển tới ứng dụng sau khi package thoát trạng thái stopped và người dùng đã mở khóa, ví dụ **lần khởi chạy đầu sau force-stop**. Vì vậy:

- **Nhận BOOT_COMPLETED không luôn chứng minh thiết bị vừa khởi động lại.**
- Không dùng receiver này để “báo app đã tự thoát Force stop” khi chưa có yêu cầu khởi chạy hợp lệ.
- Không chạy migration/đồng bộ dựa trên giả định “đúng một BOOT_COMPLETED cho mỗi phiên app”.
- Trigger phải **idempotent**, và một cơ chế đối soát khi app mở cũng phải chịu được việc receiver/tác vụ được gọi thêm một lần.

Điểm này đặc biệt quan trọng trong bài kiểm thử: **reboot thiết bị** và **mở app sau Force stop** phải là các ca độc lập với log/ID riêng, không chỉ ghi chú “nhận BOOT_COMPLETED”.

### 6.3. Không nhầm Force stop với dừng một Service

Khi `stopService()` hoặc `stopSelf()` được gọi, chỉ lifecycle của Service tương ứng thay đổi; package và các component khác có thể còn hoạt động. Khi Settings Force stop, **toàn bộ app/package** bị tác động. Không được nhìn thấy `onDestroy()` của Service sau một thao tác dừng có trật tự rồi suy ra Force stop của hệ thống cũng sẽ gọi callback đó.

## 7. Android 13+ Task Manager Stop: một tình huống khác Force stop

Trên Android 13 trở lên, app đang chạy foreground service có thể xuất hiện trong **Active apps** ở khu vực thông báo. Người dùng bấm **Stop**. Android Developers mô tả:

1. App process bị loại khỏi bộ nhớ, **toàn bộ ứng dụng dừng**, không chỉ service FGS.
2. Activity back stack bị xóa, media playback dừng và notification liên quan foreground service biến mất.
3. **Không có callback** thông báo cho app tại thời điểm người dùng bấm Stop.
4. **Scheduled jobs thông thường** vẫn chạy vào thời điểm được lên lịch; alarm thông thường vẫn theo lịch của chúng (chịu các ràng buộc hệ thống khác).
5. App vẫn có thể xuất hiện trong lịch sử/Recents theo hành vi nền tảng, nhưng process cũ không còn.

Nguồn: [Android Developers — Handle user-initiated stopping of apps running foreground services](https://developer.android.com/develop/background-work/services/fgs/handle-user-stopping).

### 7.1. Không áp một quy tắc cho mọi loại job

Một số cơ chế nền đặc thù như **user-initiated data transfer jobs (UIDT)** có quy tắc riêng khi user bấm Stop: running job có thể bị kết thúc lập tức, không có callback `onStopJob()`, và không tự reschedule theo cùng cách job thông thường. **Không** thay thế quan sát của từng loại job bằng câu “mọi jobs tiếp tục” hoặc “mọi jobs bị hủy”.

Đối với một ứng dụng sổ tay, hãy chỉ rõ bạn đang đo **WorkManager ordinary work**, **JobScheduler user-initiated job**, **foreground service**, hay **AlarmManager**. Cách Android xử lý từng loại cần được kiểm tra theo API level và target SDK.

### 7.2. Vì sao cần kiểm thử bằng lệnh khác?

Android cung cấp lệnh thử hành vi Task Manager Stop:

```bash
# Chỉ dùng trên emulator/thiết bị thử nghiệm hỗ trợ Android 13+.
adb shell cmd activity stop-app com.example.notes
```

So sánh với Settings Force stop:

```bash
# Mô phỏng force-stop package của ứng dụng test.
adb shell am force-stop com.example.notes
```

Hai lệnh phục vụ **hai giả thuyết khác nhau**. Nếu test yêu cầu chứng minh Task Manager Stop, không được chạy `am force-stop` rồi ghi kết quả là Task Manager Stop. Sau Task Manager Stop, kiểm tra process cũ đã dừng, Room còn nội dung và WorkManager/job đã được lên lịch có kết quả gì khi đủ điều kiện. Không đòi foreground service “tự bật lại ngay” để chống hành động Stop.

### 7.3. Khi mở app lần kế tiếp

Ứng dụng mới phải dựng UI từ trạng thái bền:

- Không phục hồi màn đang chỉnh từ một biến singleton của process cũ.
- Nếu đã lưu ghi chú, hiển thị nội dung Room và nhãn “Đã lưu trên thiết bị — Chờ đồng bộ” khi chưa ACK.
- Nếu một job đã hoàn tất trong lúc app không ở foreground, hiển thị ACK thực tế trong Room; **không** suy nó đã chạy chỉ vì user bấm Stop.
- Nếu có operation cần phiên người dùng, phải xác nhận **đúng account** trước khi chạy; không dùng token từ tài khoản mới để gửi outbox cũ.

## 8. Bảo toàn thay đổi trong Room và outbox

Đừng sử dụng Service callback để quyết định ghi dữ liệu cuối cùng. Hãy thiết kế thao tác lưu để **đã bền trước khi tiến trình có thể bị dừng**.

### 8.1. Entity minh họa cho một ghi chú và operation

```kotlin
// com.example.notes.data.local.NoteEntity.kt
package com.example.notes.data.local

import androidx.room.Entity
import androidx.room.Index

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val localRevision: Long,
    val acknowledgedRevision: Long,
    val serverVersion: String
)

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"],
    indices = [
        Index(value = ["accountId", "noteId", "localRevision"]),
        Index(value = ["accountId", "status"])
    ]
)
data class OutboxEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val localRevision: Long,
    val titleSnapshot: String,
    val baseServerVersion: String,
    val status: String = "PENDING"
)
```

**Ý nghĩa:** `titleSnapshot` là nội dung cụ thể cần gửi trong operation, không phải title thay đổi theo từng khung Compose. `operationId` do app cấp một lần và lưu bền; retry sau process death/force-stop **không tạo ID mới cho cùng request**. Cặp `(accountId,noteId)` ngăn đọc nhầm cache của tài khoản khác nếu noteId trùng.

Ví dụ giả định ghi chú đã có `serverVersion=v7`. Nếu người dùng tạo nhiều revision trước khi gửi, cần xếp theo note và cập nhật baseline server version của **operation chưa bắt đầu gửi** trước lần gửi đầu, hoặc sử dụng cơ chế merge/rebase được thiết kế riêng; không tự gửi song song nhiều request cùng `If-Match: "v7"` rồi cho rằng tất cả sẽ thành công.

### 8.2. DAO và database dùng chung một transaction

```kotlin
// com.example.notes.data.local.NoteDao.kt
package com.example.notes.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        noteId: String
    ): NoteEntity?

    @Query("""
        SELECT * FROM notes
        WHERE accountId = :accountId AND noteId = :noteId
        LIMIT 1
    """)
    fun observe(
        accountId: String,
        noteId: String
    ): Flow<NoteEntity?>

    @Update
    suspend fun update(note: NoteEntity): Int
}

@Dao
interface OutboxDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(operation: OutboxEntity)

    @Query("""
        SELECT * FROM sync_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
        LIMIT 1
    """)
    suspend fun find(
        accountId: String,
        operationId: String
    ): OutboxEntity?

    @Query("""
        SELECT * FROM sync_outbox
        WHERE accountId = :accountId
          AND status IN ('PENDING', 'RETRY')
        ORDER BY localRevision ASC
        LIMIT 1
    """)
    suspend fun nextRunnable(
        accountId: String
    ): OutboxEntity?

    @Query("""
        UPDATE sync_outbox SET status='IN_FLIGHT'
        WHERE accountId = :accountId
          AND operationId = :operationId
          AND status IN ('PENDING', 'RETRY')
    """)
    suspend fun tryClaim(
        accountId: String,
        operationId: String
    ): Int

    @Query("""
        DELETE FROM sync_outbox
        WHERE accountId = :accountId
          AND operationId = :operationId
    """)
    suspend fun delete(
        accountId: String,
        operationId: String
    ): Int
}
```

```kotlin
// com.example.notes.data.local.NotesDatabase.kt
package com.example.notes.data.local

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class, OutboxEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
    abstract fun outboxDao(): OutboxDao
}
```

Trong môi trường thực, `nextRunnable()`/`tryClaim()` trên là **mô hình tối giản**: cần bảo vệ thứ tự operation cùng ghi chú, xử lý lease timeout, owner của claim, retryAt, trạng thái chờ auth/conflict và không để worker khác xóa hàng đã claim. Khi không có cơ chế lease recovery, một process bị kill sau `IN_FLIGHT` có thể khiến operation kẹt. Phần sau sẽ nêu cách khôi phục; không xem hai lệnh SQL đơn giản là toàn bộ outbox engine production.

### 8.3. Lưu note và outbox nguyên tử trước khi enqueue

```kotlin
// com.example.notes.data.LocalNotesRepository.kt
package com.example.notes.data

import androidx.room.withTransaction
import com.example.notes.data.local.NotesDatabase
import com.example.notes.data.local.OutboxEntity
import java.util.UUID

class LocalNotesRepository(
    private val db: NotesDatabase
) {
    suspend fun saveOffline(
        accountId: String,
        noteId: String,
        title: String
    ): String = db.withTransaction {
        val dao = db.noteDao()
        val current = checkNotNull(dao.find(accountId, noteId))
        val nextRevision = current.localRevision + 1
        val operationId = UUID.randomUUID().toString()

        check(dao.update(
            current.copy(
                title = title,
                localRevision = nextRevision
            )
        ) == 1)
        db.outboxDao().insert(
            OutboxEntity(
                accountId = accountId,
                operationId = operationId,
                noteId = noteId,
                localRevision = nextRevision,
                titleSnapshot = title,
                baseServerVersion = current.serverVersion
            )
        )
        operationId
    }
}
```

Tại thời điểm transaction commit, **hai bản ghi nhất quán**. Nếu process chết ngay sau đó, `note.title` và `outbox` vẫn được giữ. Nếu process chết **trước** transaction commit, toàn bộ giao dịch rollback; UI phải phân biệt “đang lưu” với “đã lưu trên thiết bị”. Không enqueue dựa vào một Operation ID do UI tự tạo mà chưa có transaction thành công.

**Điểm cần xử lý khi có nhiều lần sửa:** ví dụ dùng `current.serverVersion` tại thời điểm lưu. Với rev2 được lưu trước khi rev1 được ACK, base version của rev2 sẽ cũ; drainer phải **xếp tuần tự** và điều chỉnh baseline khi operation đó chưa được gửi lần nào, hoặc thực hiện chiến lược gộp/merge có transaction. Khi một operation đã bắt đầu gửi, cần giữ **operationId + payload + baseVersion** bất biến qua retry để bảo toàn idempotency.

### 8.4. Giao diện Compose chỉ nói đúng phần đã biết

Sau `saveOffline()` trả về, ViewModel có thể hiển thị:

> **Đã lưu trên thiết bị — Chờ đồng bộ.**

Sau khi WorkManager enqueue, không đổi thông điệp đó thành “Đã đồng bộ”. Chỉ khi server trả ACK cho đúng operation/revision và repository commit metadata ACK trong Room, UI mới có thể nói “Đã xác nhận trên máy chủ”. Khi force-stop, nội dung local vẫn có ý nghĩa dù app không được phép chạy nền.

## 9. WorkManager phục hồi công việc khi được phép, không vượt Force stop

Đồng bộ ghi chú là **công việc có thể trì hoãn, cần chạy tin cậy**. Thay vì giữ một background Service vô thời hạn hoặc một BroadcastReceiver chờ mạng, ứng dụng có thể enqueue WorkManager với network constraint. WorkManager có database/scheduler riêng nhưng **không thay thế** outbox nghiệp vụ trong Room và không có quyền “đánh thức app bằng mọi giá” sau khi người dùng Force stop.

### 9.1. Lên lịch một công việc theo tài khoản

```kotlin
// com.example.notes.sync.SyncScheduler.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.workDataOf
import java.util.concurrent.TimeUnit

class SyncScheduler(context: Context) {
    private val work = WorkManager.getInstance(
        context.applicationContext
    )

    fun scheduleAccount(accountId: String) {
        val request = OneTimeWorkRequestBuilder<SyncNotesWorker>()
            .setInputData(workDataOf("accountId" to accountId))
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .setBackoffCriteria(
                BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS
            )
            .build()

        work.enqueueUniqueWork(
            "sync-account-" + accountId,
            ExistingWorkPolicy.KEEP,
            request
        )
    }

    fun scheduleReconciliation() {
        val request =
            OneTimeWorkRequestBuilder<ReconcileOutboxWorker>()
                .build()

        work.enqueueUniqueWork(
            "reconcile-outbox",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

**Ý nghĩa:**

- `enqueueUniqueWork(..., KEEP, ...)` tránh tạo nhiều work cùng unique name đang hoạt động. Nó **không** tự bảo đảm mọi thay đổi mới được xử lý: nếu enqueue đúng lúc work cũ vừa drain xong, có thể xảy ra race; cần reconciliation hoặc drain đến trạng thái ổn định.
- `NetworkType.CONNECTED` là điều kiện mạng do Android cung cấp, không cam kết server reachable hoặc token còn hiệu lực.
- Lệnh `scheduleReconciliation()` là **cơ chế ứng dụng gọi khi được phép**, không phải cách tự khởi động trong package stopped.
- Đặt accountId trong InputData chỉ là **định danh**, không đưa token, nội dung ghi chú hay khóa bí mật vào WorkRequest.

### 9.2. Worker chỉ điều phối, trả kết quả đúng loại

```kotlin
// com.example.notes.sync.SyncNotesWorker.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

sealed interface DrainOutcome {
    data object FinishedThisPass : DrainOutcome
    data object RetryTransient : DrainOutcome
    data object InvalidInput : DrainOutcome
}

interface SyncDrain {
    suspend fun drainAccount(accountId: String): DrainOutcome
}

class SyncNotesWorker(
    context: Context,
    params: WorkerParameters,
    private val drain: SyncDrain
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val accountId = inputData.getString("accountId")
            ?: return Result.failure()
        return try {
            when (drain.drainAccount(accountId)) {
                DrainOutcome.FinishedThisPass -> Result.success()
                DrainOutcome.RetryTransient -> Result.retry()
                DrainOutcome.InvalidInput -> Result.failure()
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        }
    }
}
```

`SyncNotesWorker` có thêm dependency `SyncDrain`, nên code production **phải cấu hình WorkerFactory/Hilt** tương thích; một Worker có constructor tùy ý không tự tạo được bằng WorkManager mặc định. `drainAccount()` chịu trách nhiệm claim operation, kiểm tra session đúng account, gửi HTTP, phân loại response và cập nhật Room trong transaction.

`Result.success()` của Worker chỉ xác nhận **lượt xử lý công việc** đã hoàn tất. Nó **không** có nghĩa toàn bộ outbox đã ACK nếu có operation đang chờ đăng nhập lại/xung đột. `Result.retry()` dùng cho lỗi tạm thời, không dùng để spam HTTP 401/422. Nếu worker bị ngừng khi constraints thay đổi, cần cộng tác với cancellation và **không xóa dữ liệu chưa ACK**.

### 9.3. Reconciliation cho những lần process chết trước enqueue

```kotlin
// com.example.notes.sync.ReconcileOutboxWorker.kt
package com.example.notes.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import kotlinx.coroutines.CancellationException

interface OutboxRecovery {
    // Đọc trạng thái bền; trả về các account có operation
    // hợp lệ cần được schedule hoặc đối soát.
    suspend fun accountsWithRunnableWork(): Set<String>
}

class ReconcileOutboxWorker(
    context: Context,
    params: WorkerParameters,
    private val recovery: OutboxRecovery
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        return try {
            val scheduler = SyncScheduler(applicationContext)
            recovery.accountsWithRunnableWork().forEach { accountId ->
                scheduler.scheduleAccount(accountId)
            }
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: java.io.IOException) {
            Result.retry()
        }
    }
}
```

Đây là **kiến trúc ví dụ**; `OutboxRecovery` phải implement và có DI/factory, không được chọn account khác vì user vừa đăng nhập B. Khi quét outbox, chỉ schedule operation có session phù hợp/chính sách cho phép. Các operation chờ người dùng như `WAITING_AUTH`/`WAITING_RESOLUTION` **không được** tự biến thành PENDING sau restart. Nếu `ReconcileOutboxWorker` chạy khi ứng dụng vừa thoát stopped state, đó là một luồng hợp lệ; không có yêu cầu nó chạy **trong khi** Settings Force stop vẫn có hiệu lực.

### 9.4. Một operation ở IN_FLIGHT sau process death phải được đối soát

Không giải quyết bằng `UPDATE outbox SET status='PENDING' WHERE status='IN_FLIGHT'` trong mọi lần khởi chạy. Worker trước có thể còn sống hoặc server đã commit request. Cần:

1. Gắn attempt với **lease/owner** và thời điểm bắt đầu gửi, lưu bền nếu cần nhiều worker.
2. Khi lease hết hạn, xác định worker cũ không còn quyền sở hữu, rồi **tra cứu backend theo operationId** nếu contract hỗ trợ.
3. Nếu cần retry, giữ **operationId, payload snapshot, baseServerVersion** của lần gửi trước.
4. Chỉ một worker được claim tại một thời điểm; khi callback muộn tới, kiểm tra owner/version trước khi ghi Room.
5. Khi có ACK, ghi đúng revision và xóa/đóng đúng operation trong transaction. Không đổi nội dung localRev mới hơn.

Lease bảo vệ tranh chấp **ở thiết bị**; HTTP idempotency giúp backend không áp nhiều lần cùng một operation. Không có hợp đồng từ server, client **không thể** tự bảo đảm exactly-once effect chỉ bằng WorkManager.

## 10. Nếu server đã commit trước khi process bị kill

Hãy xét timeline:

```text
T0  Room lưu localRevision=1, op-101 PENDING, base=v7
T1  Worker gửi HTTP:
       PATCH /notes/note-42
       If-Match: "v7"
       Idempotency-Key: op-101
T2  Server commit op-101 thành v8
T3  Android kill process / người dùng bấm Stop
    trước khi response/ACK được ghi vào Room
T4  App được phép chạy lại, Room vẫn có op-101 chưa ACK
T5  Client đối soát hoặc retry CÙNG op-101 và payload/base
T6  Backend nhận diện duplicate và trả kết quả commit cũ
T7  Room ghi acknowledgedRevision=1, serverVersion=v8
    và đóng op-101 trong cùng transaction
```

**Không được làm:**

- Đặt `acknowledgedRevision=1` ngay sau khi gửi request, trước response.
- Tạo `op-102` với **cùng nội dung** chỉ vì lần trước process bị kill và chưa thấy ACK.
- Gửi lại `op-101` nhưng đổi payload/If-Match sang một phiên bản bất kỳ mà không qua đối soát.
- Xóa outbox nếu HTTP timeout, `CancellationException` hoặc không thấy callback.
- Nhìn thấy backend version `v8` rồi mặc định đây là lỗi xung đột của người khác; version đó có thể chính do `op-101` tạo ra.

**Hợp đồng backend cần có:** idempotency key được ràng buộc với account/note/payload/base version, có chính sách lưu kết quả đủ lâu, hoặc endpoint tra cứu operation status. Nếu server chỉ kiểm tra `If-Match="v7"` và không nhớ ID, lần retry sau khi chính operation đã commit có thể trả 412; ứng dụng phải **đối soát** thay vì giả định cả thành công hoặc thất bại.

### 10.1. ACK revision cũ không xóa sửa đổi mới

Giả sử trước khi server ACK rev1, người dùng đã lưu rev2. Khi ACK rev1 về, trạng thái đúng là:

| Trường | Ngay sau ACK rev1 |
| --- | --- |
| `localRevision` | 2 |
| `acknowledgedRevision` | 1 |
| `serverVersion` | v8 |
| Outbox | Vẫn còn operation cho revision 2 |
| UI | **Đã lưu trên thiết bị — Còn thay đổi chờ đồng bộ** |

Chỉ sau ACK rev2 và không còn operation chưa được xử lý mới có thể hiển thị **Đã xác nhận trên máy chủ** cho nội dung hiện tại. Nếu process chết ngay sau ACK rev1 mà trước khi gửi rev2, Room/outbox phải giữ rev2. Đây là bất biến quan trọng hơn việc Service có tự restart không.

## 11. Quan sát lý do process chết bằng ApplicationExitInfo

Từ Android 11 (API 30), `ActivityManager.getHistoricalProcessExitReasons()` có thể cung cấp **một số bản ghi lịch sử** lý do kết thúc process, ví dụ `REASON_LOW_MEMORY`, `REASON_CRASH` hoặc `REASON_USER_REQUESTED`. Dùng kết quả này **sau khi ứng dụng được mở lại** để hỗ trợ chẩn đoán, không làm tín hiệu điều khiển nghiệp vụ.

```kotlin
// com.example.notes.diagnostics.ProcessExitReader.kt
package com.example.notes.diagnostics

import android.app.ActivityManager
import android.content.Context
import android.os.Build

data class ExitSummary(
    val processName: String,
    val reason: Int,
    val timestampMs: Long
)

fun recentExitHistory(context: Context): List<ExitSummary> {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
        return emptyList()
    }
    val manager = context.getSystemService(
        ActivityManager::class.java
    )
    return manager.getHistoricalProcessExitReasons(
        context.packageName,
        0, // Tất cả process thuộc package theo API tương ứng.
        10
    ).map { info ->
        ExitSummary(
            processName = info.processName,
            reason = info.reason,
            timestampMs = info.timestamp
        )
    }
}
```

Khi hiển thị cho nhà phát triển hoặc ghi chẩn đoán:

- `REASON_LOW_MEMORY` là một tín hiệu về thu hồi do bộ nhớ, không có nghĩa mọi lệnh `adb shell am kill` đều sẽ báo cùng reason.
- `REASON_USER_REQUESTED` có thể bao gồm nhiều dạng dừng do người dùng, ví dụ Force stop hoặc loại khỏi Recents; **không phân biệt được chính xác nút nào chỉ từ mã này**.
- Lịch sử có thể bị giới hạn số lượng, bị thay thế hoặc không chứa sự kiện mong đợi trên thiết bị cụ thể; cần ghi **thao tác ADB/Settings đã sử dụng** và các mốc bên ngoài.
- Đây là thông tin **post-mortem**, không phải callback nhận được ngay trước khi package stopped.
- Không log token, body ghi chú hoặc thông tin riêng tư chỉ để ghi nhận quá trình chết process.

Trong Android Task Manager Stop, tài liệu nền tảng gợi ý kiểm tra `REASON_USER_REQUESTED` ở lần mở app sau, nhưng đây vẫn là **dấu vết bổ trợ**. Không dùng nó để tự xoá queue, đổi trạng thái đăng nhập hoặc bỏ qua quyền của người dùng.

## 12. Quy trình kiểm thử ADB trên emulator hoặc thiết bị thử nghiệm

**Chỉ thực hiện những lệnh dưới đây trên thiết bị/emulator do bạn kiểm soát, với dữ liệu thử.** Các lệnh dừng app có thể làm mất bản nháp **chưa được lưu**, gián đoạn âm thanh/foreground service và ảnh hưởng bài test đang chạy. Nếu kết nối nhiều thiết bị, hãy chỉ rõ serial bằng `adb -s <serial> ...`; không chạy nhầm trên điện thoại production.

### 12.1. Ghi baseline trước khi tạo biến cố

Trước mỗi ca độc lập:

1. Cài và chạy bản app **debug/test** có ghi chú `acct-A/note-42`, outbox `op-101` và UI chẩn đoán.
2. Để app ở điều kiện cần đo: có mạng/không có mạng, có hoặc không có foreground service theo ca.
3. Lưu một bản ghi Room bền với `experimentId`, `operationId`, `localRevision`, `acknowledgedRevision` và thời điểm test; **không chỉ dựa vào logcat**.
4. Ghi PID process hiện tại, WorkRequest ID/unique name, trạng thái `WorkInfo` nếu có.
5. Ghi Android API level, target SDK, loại thiết bị/OEM, tình trạng pin/Doze, thời gian và cách người dùng/ADB tạo sự kiện.
6. Nếu test mạng, kiểm tra đúng mạng thực tế: tắt Wi-Fi nhưng dữ liệu di động vẫn hoạt động không đồng nghĩa offline.

Lệnh quan sát ví dụ:

```bash
# Kiểm tra thiết bị và API level.
adb devices
adb shell getprop ro.build.version.sdk

# PID của package nếu process đang chạy; output rỗng
# không tự cho biết tại sao process đã dừng.
adb shell pidof com.example.notes

# Xem thông tin package; định dạng dumpsys có thể thay đổi.
adb shell dumpsys package com.example.notes

# Xem những job do hệ thống biết tới; output có thể rất dài.
adb shell dumpsys jobscheduler

# Quan sát log test; không lấy logcat làm chứng cứ duy nhất.
adb logcat -s SvcProbe SyncProbe
```

`dumpsys package` có thể chứa trường phản ánh trạng thái package stopped trên thiết bị phù hợp; cách trình bày khác theo Android version. **Ghi rõ giá trị thực quan sát**, không giả định một chuỗi duy nhất xuất hiện trên mọi máy. `pidof` có thể trả nhiều PID nếu app có nhiều process; một lần không thấy PID không chứng minh force-stop do người dùng.

### 12.2. Ca A — Hệ thống kill process khi app ở nền

Mục tiêu: đo **process death thông thường**, không đặt package vào stopped state. Có thể thử:

```bash
# Mở app trước, lưu dữ liệu vào Room, rồi đưa app xuống nền.
# Khi process ở trạng thái có thể bị kill:
adb shell am kill com.example.notes

# Kiểm tra process còn hay không; lệnh kill có thể không
# tác dụng nếu hệ thống chưa cho phép kill process đó.
adb shell pidof com.example.notes
```

`am kill` yêu cầu hệ thống kill process thuộc package khi phù hợp; **không bảo đảm giết một process đang foreground/được bảo vệ**. Nếu PID không đổi hoặc log cho thấy process chưa chết, test phải ghi **INCONCLUSIVE** chứ không nói “đã kiểm tra system kill”. Việc tạo tình huống low-memory thực còn tùy thiết bị; lệnh ADB không tự đồng nhất với Android Low Memory Killer.

Sau khi xác minh process cũ đã biến mất:

1. Không kỳ vọng `onDestroy()` đã chạy để commit dữ liệu.
2. Mở lại app bằng thao tác bình thường hoặc để một sự kiện nền hợp lệ khởi động process khi có thể.
3. Kiểm tra Room còn `op-101`/nội dung note và UI khởi tạo lại từ disk.
4. Kiểm tra Worker có thể tiếp tục đúng điều kiện và không tạo operationId mới cho request cũ.
5. Nếu app nhận response server sau khi được chạy lại, xác minh ACK đúng revision chứ không chỉ `WorkInfo.SUCCEEDED`.

**PASS:** đã chứng minh process cũ chết; dữ liệu commit trong Room còn; hoạt động được phục hồi hợp lệ, không trùng ACK. **INCONCLUSIVE:** `am kill` không thực sự làm process chết hoặc không có snapshot Room trước test.

### 12.3. Ca B — Settings Force stop (hoặc am force-stop)

Mục tiêu: xác nhận ứng dụng **không tự hồi sinh trái trạng thái stopped**, nhưng **dữ liệu bền còn lại khi user mở app**.

```bash
# Chỉ dùng với package app thử nghiệm.
adb shell am force-stop com.example.notes

# Quan sát process đã biến mất.
adb shell pidof com.example.notes

# Có thể kiểm tra trạng thái package bằng dumpsys,
# không phụ thuộc một định dạng output cố định.
adb shell dumpsys package com.example.notes
```

Các bước:

1. Trước lệnh, chắc chắn note/outbox đã commit; có một operation đang chờ, nhưng không gửi mạng trong lúc offline.
2. Gọi `am force-stop`; kiểm tra process bị dừng.
3. **Không** mở app ngay; quan sát một khoảng thời gian thích hợp. Không phát broadcast giả/explicit start tới package trong lúc đang muốn đo stopped state, vì hành động đó có thể làm thí nghiệm không còn đúng điều kiện.
4. Không bắt buộc receiver/Worker phải chạy khi package còn stopped; đây là **kỳ vọng đúng**, không phải lỗi.
5. Mở app **bằng thao tác người dùng hợp lệ**. Kiểm tra Room giữ note/outbox, session còn hợp lệ hay phải đăng nhập lại.
6. Chạy đối soát hợp lệ: nếu có pending và phiên đúng account, WorkManager được enqueue/xử lý lại theo điều kiện. Nếu user cần đăng nhập, giữ `WAITING_AUTH`, không gửi bằng credential khác.

**PASS:** không mất dữ liệu đã commit và không cố tự chạy trái force-stop; khi user mở lại, app đối soát dữ liệu còn chờ. **FAIL:** tự xóa outbox vì Force stop hoặc tự gửi bằng account sai. **Không đủ bằng chứng:** sau Force stop đã có tác nhân khác explicit-start package trong lúc đo.

### 12.4. Ca C — Android 13+ Task Manager Stop

Mục tiêu: đo **nút Stop với foreground service đang hoạt động**, không nhầm với Settings Force stop. Điều kiện:

- Thiết bị chạy Android 13+ hỗ trợ Task Manager Active apps.
- App có foreground service **được khởi chạy hợp lệ**, thông báo FGS và mục hiển thị trong Task Manager.
- Trước khi Stop, có **một WorkRequest/job thông thường** đã được lên lịch; lưu ID và điều kiện của nó.

Thao tác thực tế: mở khu vực thông báo → **Active apps** → chọn ứng dụng thử → **Stop**. Hoặc dùng lệnh tương đương do Android cung cấp khi hỗ trợ:

```bash
adb shell cmd activity stop-app com.example.notes
```

Kiểm tra:

1. Process cũ/back stack và thông báo FGS bị dừng; không kỳ vọng `Service.onDestroy()` hoặc receiver được gọi ngay.
2. Room note/outbox đã commit không biến mất vì user dừng app.
3. **Scheduled jobs thông thường** có thể tiếp tục chạy vào thời điểm được lên lịch, theo constraint/quota. Không cần nhìn thấy worker chạy trong một khoảng giây cố định sau Stop để kết luận đúng.
4. Nếu test dùng **UIDT job**, đánh dấu đây là nhánh riêng vì quy tắc dừng/reschedule khác job thông thường.
5. Khi user mở lại app, đối chiếu dấu vết WorkInfo/Room/server ACK và `ApplicationExitInfo`.

**PASS:** app ngừng ngay mà không phụ thuộc callback dọn dẹp, dữ liệu bền còn; trạng thái các công việc được diễn giải theo **đúng loại job**. **FAIL:** app cố bật FGS lại vô điều kiện trong response tới Stop hoặc xóa dữ liệu chưa gửi. **INCONCLUSIVE:** không có FGS hợp lệ/Task Manager chưa hiện app, hoặc lệnh test không được nền tảng hỗ trợ.

### 12.5. Ca D — Vuốt khỏi màn hình Recents

Thực hiện trên app thử nghiệm:

1. Đặt một started service (nếu test nhắm `onTaskRemoved()`) ở trạng thái chạy hợp lệ, lưu PID/state.
2. Vuốt task khỏi Recents.
3. Ghi có hay không `onTaskRemoved()`, `onDestroy()`, thay đổi PID, và cấu hình `stopWithTask`.
4. Mở app lại, kiểm tra Room note/outbox.

**Không coi thiếu `onTaskRemoved()` là FAIL mặc định.** Với bound-only service không còn client hoặc OEM/task behavior khác, điều kiện callback có thể không thỏa. Cũng không coi swipe task là Settings Force stop chỉ vì `ApplicationExitInfo` có reason thuộc nhóm người dùng yêu cầu.

### 12.6. Ca E — Reboot thật và boot receiver

Nếu muốn kiểm thử thêm:

```bash
# Chỉ trên thiết bị/emulator thử nghiệm do bạn quản lý.
adb reboot
```

Sau boot, ghi thời điểm unlock và kiểm tra WorkInfo/outbox. **Không** bấm enqueue một WorkRequest mới để “chứng minh” request cũ sống qua reboot; hãy giữ Work ID trước/sau. Nếu có custom `BOOT_COMPLETED` receiver, nó chỉ nên **lên lịch đối soát có điều kiện** và không tự start FGS loại `dataSync` khi target Android 15+ theo hạn chế nền tảng.

Nếu app vẫn stopped do một lần Settings Force stop trước đó, việc mong broadcast boot đánh thức nó như bình thường **không phải kỳ vọng hợp lệ**. Và trên Android 15+, nhận `BOOT_COMPLETED` có thể gắn với việc package được mở lại sau force-stop, nên cần dựa vào dấu vết reboot thực thay vì broadcast đơn lẻ.

### 12.7. Không tự thay đổi điều kiện của phép đo

Một số thao tác ADB có thể làm mất giá trị thí nghiệm:

- Gửi broadcast mô phỏng vào package đang stopped có thể là explicit-start, không còn đo “tự chạy khi stopped”.
- Mở Activity chỉ để đọc WorkInfo **trước khi** quan sát kết quả background có thể làm app ra khỏi trạng thái stopped/active.
- Reinstall/clear data sẽ xóa dữ liệu cần chứng minh bền.
- Gọi `WorkManager.enqueue()` sau khi mở app rồi lấy Work ID mới làm bằng chứng lịch cũ phục hồi.
- Trả mạng lại đồng thời rời Doze, mở app và đăng nhập khiến bạn không biết sự kiện nào làm Worker chạy.

Mỗi test cần một **biến cố chính**, thời điểm rõ và bằng chứng trước/sau; nếu thay đổi nhiều thứ cùng lúc, ghi lại tất cả và có thể kết luận INCONCLUSIVE.

## 13. Ma trận kiểm thử hồi quy và các tầng kiểm chứng

| Mã | Ca độc lập | Trạng thái mong đợi | Chứng cứ chính |
| --- | --- | --- | --- |
| P01 | App foreground → Home | Activity background; process có thể còn. | Lifecycle log + PID; không gọi là process death. |
| P02 | Hệ thống kill process đã đưa nền | Room note/outbox vẫn bền; UI phục hồi khi chạy lại. | PID thay đổi/exit history + đọc Room ở process mới. |
| P03 | `onDestroy()` không xuất hiện khi process kill | Không tự coi là lỗi. | DB commit trước kill; không trông đợi callback. |
| P04 | Started Service `START_NOT_STICKY` bị system kill | Không tự tái tạo khi không có start intent chờ. | Service log + điều kiện test; không áp cho Force stop. |
| P05 | Service `START_STICKY` bị system kill | Có thể tái tạo với null Intent trong điều kiện phù hợp. | Service log; nhận diện nếu có restart. |
| P06 | Service `START_REDELIVER_INTENT` bị system kill | Có khả năng redeliver; handler phải idempotent. | start intent ID và số lần xử lý, không đòi exactly-once. |
| P07 | Swipe Recents | Không suy là package stopped. | Task behavior/`onTaskRemoved` có điều kiện. |
| P08 | Settings Force stop | Không tự chạy nền khi stopped; Room đã commit còn. | `am force-stop`/package state + kiểm tra sau user launch. |
| P09 | Mở lại sau Settings Force stop | Reconcile outbox đúng session, không xóa note. | Room operation và WorkInfo sau mở. |
| P10 | Android 13+ Task Manager Stop với FGS | Process/back stack/FGS notification dừng; không callback. | Nút Stop/`cmd activity stop-app` + state. |
| P11 | Task Manager Stop có scheduled job thông thường | Job theo lịch/constraint hệ thống, không mặc nhiên bị hủy. | Work ID/WorkInfo/scheduler và kết quả thực. |
| P12 | UIDT job khi user bấm Stop | Áp quy tắc UIDT riêng, không suy từ P11. | Job type + trạng thái/reschedule thật. |
| P13 | Context-registered receiver sau process death | Registration cũ mất, phải đăng ký lại. | PID/session registration mới. |
| P14 | Manifest receiver khi package stopped | Không tự khởi động qua broadcast thông thường. | Ghi điều kiện stopped; không ép explicit-start. |
| P15 | Boot receiver trên Android 15+ | Không tự start `dataSync` FGS bị cấm; trigger đối soát không phụ thuộc chỉ 1 broadcast. | Reboot thật + targetSdk + Work ID. |
| P16 | Process chết sau HTTP commit trước ACK | Giữ op-101; retry/đối soát cùng ID; không duplicate effect. | Server operation log + Room ACK cuối. |
| P17 | ACK rev1 khi localRev2 | ack=1, local=2, rev2 vẫn pending. | Room transaction sau ACK. |
| P18 | Logout A rồi login B trong lúc A pending | B không thấy/gửi outbox A. | Scope account/credential và backend authorization. |
| P19 | WorkManager bị stop vì constraint mất | Chưa ACK không xóa operation; thử lại theo lịch. | Outbox state + WorkInfo. |
| P20 | Clear app storage | Dữ liệu bị xóa theo chủ đích; không phải process kill. | Setup độc lập, không dùng để đo độ bền. |

### 13.1. Unit test: kiểm tra trạng thái domain, không giả lập kill

Không cần kill process để unit test những bất biến như **“ACK cũ không xác nhận revision mới”**, **“401 không tự dùng session B”**, **“Retry giữ operationId”**. Dùng fake repository/API và Room in-memory test cho transaction. Những test này chạy nhanh, có thể kiểm tra mỗi khi thay đổi code.

Ngược lại, **Room in-memory không phù hợp để chứng minh sống qua process death** vì database tự mất khi process bị dừng. Với P02/P08/P10/P16, cần Room on-disk trên emulator/thiết bị và process thật bị dừng, hoặc một bộ instrumented end-to-end có lưu trạng thái trên disk giữa các bước.

### 13.2. Instrumented test Room: lưu và đọc lại sau reopen database

Ví dụ test dưới đây xác nhận transaction local save **giữ cả note và outbox khi đóng/mở kết nối Room**, nhưng **chưa chứng minh process bị kill**:

```kotlin
// src/androidTest/.../LocalSaveDurabilityTest.kt
package com.example.notes.data

import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.example.notes.data.local.NoteEntity
import com.example.notes.data.local.NotesDatabase
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LocalSaveDurabilityTest {
    @Test
    fun committedNoteAndOutboxSurviveDbReopen() = runTest {
        val context = ApplicationProvider
            .getApplicationContext<Context>()
        val dbName = "local-save-test.db"
        context.deleteDatabase(dbName)

        try {
            val first = Room.databaseBuilder(
                context, NotesDatabase::class.java, dbName
            ).build()
            val opId: String
            try {
                first.noteDao().let { noteDao ->
                    // Ví dụ giả định DAO có insert cho setup
                    // như bổ sung bên dưới, không dùng data thật.
                    noteDao.insertForTest(
                        NoteEntity(
                            accountId = "acct-A",
                            noteId = "note-42",
                            title = "Bản cũ",
                            localRevision = 0,
                            acknowledgedRevision = 0,
                            serverVersion = "v7"
                        )
                    )
                }
                opId = LocalNotesRepository(first).saveOffline(
                    "acct-A", "note-42", "Bản sửa offline"
                )
            } finally {
                first.close()
            }

            val reopened = Room.databaseBuilder(
                context, NotesDatabase::class.java, dbName
            ).build()
            try {
                val note = reopened.noteDao()
                    .find("acct-A", "note-42")
                assertEquals("Bản sửa offline", note?.title)
                assertEquals(1L, note?.localRevision)
                assertEquals(0L, note?.acknowledgedRevision)

                val pending = reopened.outboxDao()
                    .find("acct-A", opId)
                assertNotNull(pending)
                assertEquals("PENDING", pending?.status)
                assertEquals(
                    "Bản sửa offline", pending?.titleSnapshot
                )
            } finally {
                reopened.close()
            }
        } finally {
            context.deleteDatabase(dbName)
        }
    }
}
```

Để test compile, thêm vào `NoteDao` ở mục 8 một method setup:

```kotlin
// Bổ sung trong NoteDao, chỉ dùng để tạo dữ liệu test có chủ đích:
@Insert(onConflict = OnConflictStrategy.ABORT)
suspend fun insertForTest(note: NoteEntity)
```

**Giới hạn:** code kiểm tra đóng/mở một database disk **trong cùng process**, không phải test system kill. Test end-to-end phải commit dữ liệu, xác nhận, kết thúc process bằng phép thử đúng, khởi động process mới rồi kiểm tra dữ liệu, thay vì chỉ gọi `db.close()`. Với code production, có thể đặt tên method `insert()` thay vì `insertForTest()` nếu hợp đồng repository thực sự cho tạo ghi chú; việc thêm một API setup test vào DAO là ví dụ có chủ đích, không yêu cầu copy y nguyên.

### 13.3. Compose lấy lại state từ Room, không giữ cờ từ process cũ

Một ViewModel cho màn hình ghi chú quan sát dữ liệu đã commit:

```kotlin
// com.example.notes.ui.NoteStatusViewModel.kt
package com.example.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.data.local.NoteEntity
import com.example.notes.data.local.NotesDatabase
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.stateIn

class NoteStatusViewModel(
    db: NotesDatabase,
    accountId: String,
    noteId: String
) : ViewModel() {
    val note: StateFlow<NoteEntity?> =
        db.noteDao().observe(accountId, noteId)
            .stateIn(
                viewModelScope,
                SharingStarted.WhileSubscribed(5_000),
                null
            )
}
```

```kotlin
// com.example.notes.ui.NoteStatusCard.kt
package com.example.notes.ui

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteStatusCard(viewModel: NoteStatusViewModel) {
    val note by viewModel.note.collectAsStateWithLifecycle()
    if (note == null) {
        Text("Đang tải ghi chú hoặc không tìm thấy")
    } else {
        Text(note!!.title)
        Text(
            if (note!!.localRevision ==
                note!!.acknowledgedRevision
            ) "Phiên bản đã được xác nhận"
            else "Đã lưu trên thiết bị — Chờ đồng bộ"
        )
    }
}
```

**Phạm vi ví dụ:** trạng thái nhãn chỉ minh họa so sánh revision và phải được kết hợp với outbox/conflict/auth states thực tế; một bản `localRevision==acknowledgedRevision` có thể vẫn có operation phụ thuộc, lỗi metadata hoặc cần refresh. Trong app hoàn chỉnh, repository xuất **UI state riêng** cho Loading/NotFound/Pending/Confirmed/Conflict và chỉ hiển thị Confirmed khi có bằng chứng ACK đúng. Khi process mới bắt đầu, ViewModel tạo mới và đọc Room; nó không được tự đặt `confirmed=true` vì một WorkRequest từng chạy.

### 13.4. Nên kiểm thử callback như một tín hiệu, không làm cơ sở dọn dữ liệu

Tạo một bảng đếm callback nếu muốn:

| Biến cố | Có thể quan sát | Không phải assertion bắt buộc |
| --- | --- | --- |
| Dừng service bằng `stopSelf()` | Có thể thấy `onDestroy()` theo lifecycle thông thường. | Không suy ra callback này luôn chạy khi process chết. |
| Vuốt task khi service còn chạy và cho phép callback | Có thể thấy `onTaskRemoved()`. | Không suy “không callback = lỗi” trên mọi cấu hình. |
| Low-memory/process kill | Process biến mất, `ApplicationExitInfo` có thể có reason. | Không đòi callback dọn dẹp. |
| Settings Force stop | Package stopped; callback không phải cơ chế phục hồi. | Không đòi `onReceive()` để tự bật sync. |
| Task Manager Stop | Không callback khi bấm Stop. | Không đòi FGS nhận một lệnh dọn “bắt buộc”. |

Đếm callback bằng logcat là hữu ích khi debug nhưng thiếu log không tự chứng minh callback không xảy ra; log có thể bị xoay vòng hoặc process chết trước khi ghi log được flush. Ghi kết quả **theo nhiều nguồn** (PID, WorkInfo, Room, log, mốc thao tác) và xem thử nghiệm có đủ bằng chứng hay chưa.

## 14. Lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Gọi nhấn Home là kill process. | Test không thực sự thử process death. | Kiểm tra PID trước/sau và phân biệt Activity lifecycle. |
| Dùng `am force-stop` để mô phỏng low-memory kill. | Package chuyển stopped, scheduler behavior khác. | Test low-memory/system kill riêng và xác nhận process thực sự chết. |
| Dùng `cmd activity stop-app` rồi báo Settings Force stop. | Kết luận sai về jobs và stopped state. | Ghi đúng lệnh và phiên bản Android; hai ca độc lập. |
| Coi vuốt Recents luôn giống Force stop. | Kỳ vọng receiver/service sai trên OEM khác. | Kiểm thử task removal, package state và service type riêng. |
| Chỉ ghi dữ liệu cuối vào `onDestroy()`. | Process bị kill không gọi callback, mất bản nháp. | Commit Room transaction trước khi UI nói đã lưu. |
| Phụ thuộc `onTaskRemoved()` để lưu note. | Callback không chắc chắn khi user/system dừng. | Dữ liệu nghiệp vụ độc lập với callback dọn dẹp. |
| Trả `START_STICKY` để “vượt” Force stop. | Không tôn trọng lựa chọn của người dùng, không hoạt động như mong muốn. | Hiểu scope của START flags; dùng WorkManager khi phù hợp. |
| Dùng `START_REDELIVER_INTENT` để cam kết HTTP đúng một lần. | Intent có thể được redeliver, gây thao tác trùng. | OperationId + backend idempotency và Room ACK. |
| Giữ Service trống chạy mãi để process không chết. | Tốn pin, vi phạm giới hạn nền, không bền thật. | Chọn đúng API theo use case; outbox và scheduler. |
| Cố start FGS từ mọi receiver boot. | Có thể bị chặn theo Android 15+ hoặc policy FGS type. | Xét đúng type/API và dùng job/WorkManager hợp lệ. |
| Receiver dùng `goAsync()` để gửi HTTP lâu. | Receiver timeout/ANR, process có thể chết sau return. | Chỉ xử lý ngắn, enqueue công việc phù hợp. |
| Cho rằng dynamic receiver còn sau process death. | Bỏ lỡ sự kiện, app không xử lý khi tưởng đã đăng ký. | Đăng ký lại theo lifecycle; không dùng cho tác vụ phải bền. |
| Coi mọi implicit broadcast được phép trong manifest. | Broadcast không được phân phối trên Android 8+. | Xem giới hạn/ngoại lệ; ưu tiên WorkManager/NetworkCallback thích hợp. |
| Cố gửi broadcast giả để “đánh thức” app đang stopped. | Test mất ý nghĩa, trái cơ chế Force stop. | Chờ user explicit launch và đối soát. |
| Nhận `BOOT_COMPLETED` rồi khẳng định vừa reboot thật. | Android 15+ có nhánh sau unstopped state. | Ghi boot session/adb reboot và ID lịch trước/sau. |
| Nhìn WorkInfo SUCCEEDED rồi xóa mọi outbox. | Có thể còn operation đang chờ auth hoặc chưa ACK. | ACK từng operation/revision bằng transaction Room. |
| Chỉ tạo WorkRequest, không lưu outbox trước. | Process chết giữa lúc chuẩn bị có thể mất nội dung. | Ghi note+outbox atomically, enqueue sau commit. |
| Gặp `IN_FLIGHT` sau restart rồi xóa hàng. | Server có thể chưa ACK, mất bản nháp. | Lease/đối soát, retry với cùng operationId. |
| Retry HTTP với operationId mới sau kill. | Server có thể xử lý hai lần. | Dùng idempotency key ổn định, backend contract. |
| ACK rev1 làm note rev2 thành Confirmed. | Che mất thay đổi mới. | Phân biệt localRevision/acknowledgedRevision và outbox còn lại. |
| Logout A, login B rồi dùng token B gửi op của A. | Rò dữ liệu/không đúng quyền. | Scope account, session và backend authorization. |
| Tự requeue mọi operation khi app mở lại. | Retry 401/422/409 vô hạn, vi phạm người dùng. | Chỉ requeue runnable; giữ WAITING_AUTH/RESOLUTION. |
| Nghĩ app bị clear storage giống force-stop. | Kỳ vọng sai về dữ liệu còn lại. | Test cleanup/uninstall thành bài riêng. |
| Dùng `ApplicationExitInfo.REASON_USER_REQUESTED` để quyết định đã Force stop. | Reason có thể biểu diễn nhiều thao tác user-requested. | Correlate với lệnh test, package state và timestamp. |
| Dùng Room in-memory để chứng minh dữ liệu còn sau process kill. | DB mất cùng process. | Test Room on-disk qua process mới. |
| Thấy `adb shell am kill` trả về mà không xác minh PID. | Lệnh có thể không giết process foreground. | Xác minh process chết thực trước khi đánh PASS. |

## 15. Bài thực hành: cùng một outbox, bốn cách dừng khác nhau

**Đề bài.** Ứng dụng Android Kotlin/Compose dùng Room và WorkManager để đồng bộ một sổ tay. Dữ liệu ban đầu như sau:

| Thuộc tính | Giá trị |
| --- | --- |
| Tài khoản | `acct-A`, session ban đầu còn hợp lệ |
| Ghi chú | `note-42` |
| Phiên bản máy chủ | `v7` |
| `localRevision` | 1 |
| `acknowledgedRevision` | 0 |
| Nội dung local | “Lịch họp mới” |
| Outbox | `op-101`, snapshot “Lịch họp mới”, base version v7, `PENDING` |
| WorkManager | Một ordinary one-time work `sync-account-acct-A` yêu cầu mạng `CONNECTED` |
| Loại dữ liệu | Room on-disk, không phải database in-memory |

Trong mọi ca, ứng dụng đã **commit transaction** trước khi tạo sự kiện dừng. Server có hợp đồng idempotency cho `op-101`, không tự gán một hành động chưa có ACK là đã đồng bộ.

**Bốn ca A–D độc lập:** hãy khởi tạo lại đúng bảng trên ở đầu **mỗi** ca, không nối kết quả từ ca A sang B hoặc từ B sang C. Nếu đề yêu cầu một server event khác (ca E), dữ kiện đó chỉ áp dụng trong ca E.

### 15.1. Ca A — Hệ thống thu hồi process ở nền

Người dùng nhấn Home; hệ thống thu hồi process trong lúc note/outbox đã lưu bền và trước khi worker gửi HTTP. Người kiểm thử xác minh PID cũ thực sự biến mất.

1. Có được đòi `Activity.onDestroy()` hoặc `Service.onDestroy()` chắc chắn đã chạy không?
2. Sau khi mở ứng dụng ở process mới, Room phải còn gì?
3. UI nên hiện câu nào: “Đã lưu trên thiết bị” hay “Đã xác nhận trên máy chủ”?
4. `START_STICKY` của một Service (nếu app có) có tự chứng minh work đồng bộ đã hoàn thành không?
5. Viết ít nhất ba loại bằng chứng để đánh PASS cho ca này.

### 15.2. Ca B — Người dùng Settings Force stop

Trong ca độc lập, app vẫn có `op-101` pending, chưa gửi. Người dùng mở Settings và bấm **Force stop** (hoặc test chạy `adb shell am force-stop com.example.notes`). Sau đó thiết bị vẫn bật nhưng người dùng **chưa mở app lại**.

1. Có nên mong một receiver thông thường tự kích hoạt app và gửi op-101 trong lúc package stopped không?
2. Không thấy Service tự restart có phải bug không?
3. Room note/outbox đã commit có tự mất vì Force stop không?
4. Khi user mở app lại, bước đối soát nào được phép làm, với điều kiện nào về tài khoản?
5. Nếu người dùng đăng nhập tài khoản B sau đó, có được gửi `op-101` của A bằng token B không?

### 15.3. Ca C — Android 13+ Task Manager Stop

Trong ca độc lập trên Android 13+, ứng dụng đang chạy một foreground service hợp lệ. Đồng thời ordinary WorkManager job đã được lên lịch và có mạng. Người dùng bấm **Active apps → Stop**.

1. Những phần nào của ứng dụng bị dừng ngay theo tài liệu Android?
2. Có callback nào bắt buộc được gọi khi người dùng bấm Stop không?
3. Có thể nói “mọi scheduled jobs thông thường đã bị hủy” không?
4. Nếu app dùng user-initiated data transfer job, có được áp y nguyên kết luận ở câu 3 không?
5. Vì sao không được dùng `adb shell am force-stop` để làm bài test C rồi báo kết quả tương đương?

### 15.4. Ca D — Vuốt task khỏi Recents

Trong ca độc lập, một started service đang hoạt động hợp lệ khi người dùng vuốt task ứng dụng ra khỏi Recents.

1. Có được xem hành động này là Settings Force stop trên mọi Android/OEM không?
2. `Service.onTaskRemoved()` được gọi trong những điều kiện nào? Có thể vắng mặt hợp lệ không?
3. Nếu không thấy `onTaskRemoved()`, có thể kết luận bản ghi Room bị mất không?
4. Cần thêm những quan sát nào để phân biệt “task bị loại” với “process bị kill”?
5. Nếu receiver được đăng ký bằng `registerReceiver()` trong Activity đã biến mất, có thể giả định registration vẫn còn không?

### 15.5. Ca E — Server đã commit trước khi process bị kill

Ca này **độc lập với A–D**, dùng dữ liệu ban đầu và thêm chuỗi sự kiện: Worker đã gửi `op-101` với `If-Match: "v7"`; server commit thành `v8`, nhưng process bị kill **trước khi Room lưu ACK**.

1. Có thể xóa outbox vì server “chắc đã nhận” hay tự đặt `acknowledgedRevision=1` không?
2. Khi chạy lại, phải giữ các thuộc tính nào của request cũ?
3. Backend phải làm gì khi nhận lại cùng idempotency key?
4. Nếu server trả 412 cho bản base v7, vì sao chưa thể kết luận chắc chắn một thiết bị khác đã sửa?
5. Khi ACK thật sự được đối soát, thao tác nào phải cùng transaction trong Room?

### 15.6. Ca F — Kiểm tra sự kiện boot và receiver

Trong ca độc lập, app có `BootReconcileReceiver`. Người kiểm thử thử hai tình huống riêng: (1) reboot thật khi app đang hoạt động hợp lệ; (2) force-stop app rồi user chủ động mở lại trên Android 15+.

1. Trong hai tình huống, chỉ thấy một `ACTION_BOOT_COMPLETED` có đủ để phân biệt không?
2. Receiver có nên start foreground service loại `dataSync` trực tiếp trên app target Android 15+ không?
3. Nếu cả receiver và logic khởi tạo app cùng gọi `scheduleReconciliation()`, điều kiện nào giúp không xử lý trùng?
4. Receiver động đã đăng ký trước reboot có còn không?

### 15.7. Gợi ý tự đối chiếu

| Ca | Kết luận mong đợi |
| --- | --- |
| A — system kill | `onDestroy()` không bắt buộc; process mới đọc lại Room note/outbox, UI vẫn Pending khi chưa ACK. |
| A — START_STICKY | Chỉ mô tả restart của started service trong điều kiện phù hợp, không xác nhận dữ liệu server. |
| B — Force stop | Package stopped không tự khởi chạy bởi cơ chế nền thông thường; Service không restart trái ý user. |
| B — dữ liệu Room | Đã commit vẫn còn khi không Clear storage/uninstall; mở app lại mới đối soát operation hợp lệ. |
| B — đổi account | Không gửi operation A bằng token B; phải có phiên/quyền phù hợp cho A. |
| C — Task Manager Stop | Toàn process/back stack/FGS notification bị dừng, không callback; ordinary scheduled jobs có chính sách tiếp tục theo lịch. |
| C — UIDT | Có quy tắc user Stop riêng, không khẳng định mọi jobs đều tương đương. |
| C — lệnh ADB | `cmd activity stop-app` khác `am force-stop` về cơ chế cần kiểm tra. |
| D — Recents | Loại task không mặc nhiên là Force stop; `onTaskRemoved` phụ thuộc service/cấu hình. |
| D — receiver động | Không tồn tại sau process death; đăng ký lại theo lifecycle nếu cần. |
| E — commit nhưng mất ACK | Giữ outbox, retry/đối soát cùng operationId/payload/base; backend idempotency trả kết quả commit cũ. |
| E — ghi ACK | Chỉ xác nhận đúng revision và đóng đúng operation sau ACK bền trong transaction. |
| F — BOOT_COMPLETED | Không nhất thiết đồng nghĩa reboot thật trên Android 15+; cần mốc/test khác. |
| F — FGS | Không start `dataSync` FGS trực tiếp từ boot receiver khi target Android 15+. |
| F — reconciliation | Có unique scheduling/idempotency/claim, không double sync; receiver động mất qua reboot. |

### 15.8. Checklist trước khi đánh dấu phép thử hoàn thành

1. Đã ghi **lệnh/hành động dừng chính xác**: Home, Recents, `am kill`, Settings Force stop, Task Manager Stop hay reboot.
2. Đã xác minh **process thực sự chết** khi test process kill, không chỉ dựa vào một lệnh trả exit code 0.
3. Đã commit note/outbox **trước** biến cố và đọc lại từ **Room on-disk** trong process mới.
4. Không đòi `onDestroy/onTaskRemoved/onReceive` là những callback bảo đảm trước kill/force-stop.
5. Đã phân biệt started/bound/foreground service, loại Worker/job và phiên bản Android/target SDK.
6. Không giả định receiver động sống qua process death hoặc manifest receiver vượt stopped state.
7. Không tìm cách “chống Force stop” bằng broadcast, alarm hoặc foreground service bí mật.
8. Đã kiểm tra WorkManager/JobScheduler với constraints, backoff và Work ID cũ, không tự enqueue lại rồi nhận vơ kết quả.
9. Đã bảo toàn operationId/payload/base khi retry một request không chắc đã commit, có backend idempotency/đối soát.
10. Chỉ ghi “đã xác nhận” khi có ACK cho revision hiện hành; ACK rev cũ không xóa sửa mới.
11. Khi đổi account, không dùng credential khác để gửi outbox cũ; xử lý `WAITING_AUTH` đúng chính sách.
12. Kết quả thiếu PID, WorkInfo gốc, Room hoặc ID backend thì ghi **INCONCLUSIVE** thay vì PASS không có bằng chứng.

### 15.9. Tài liệu nền tảng để đối chiếu khi thay target SDK

Các quy tắc nền tảng có thể thay đổi theo phiên bản Android và loại công việc; khi triển khai thực tế cần đối chiếu tài liệu chính thức:

- [Android Developers — Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle): vòng đời process và giới hạn của callback.
- [Android Developers — Services overview](https://developer.android.com/develop/background-work/services): started/bound services và ý nghĩa `START_*`.
- [Android Developers — Handle user-initiated stopping of foreground-service apps](https://developer.android.com/develop/background-work/services/fgs/handle-user-stopping): Task Manager Stop trên Android 13+.
- [Android Developers — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts): manifest/dynamic receivers và xử lý ngắn.
- [Android Developers — Background work / Manage work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work): stop/cancellation của WorkManager.
- [Android Developers — Android 15 behavior changes](https://developer.android.com/about/versions/15/behavior-changes-15): hạn chế FGS khởi từ `BOOT_COMPLETED`.
- [Android Developers — ApplicationExitInfo](https://developer.android.com/reference/android/app/ApplicationExitInfo): lịch sử process exit và ý nghĩa reason.

**Kết luận:** kiểm thử “ứng dụng bị dừng” chỉ có giá trị khi bạn **phân biệt rõ cơ chế dừng**. Android có thể thu hồi process mà không gọi `onDestroy()`; Settings Force stop đặt package ở trạng thái stopped và không nên bị vượt qua; Android 13+ Task Manager Stop dừng process/FGS nhưng có quy tắc riêng đối với jobs/alarms đã lên lịch; vuốt Recents không phải một phép thử tương đương cho mọi thiết bị. Service và BroadcastReceiver không được dùng để giữ sống dữ liệu đang ở RAM. Thay vào đó, hãy **commit Room và outbox trước**, dùng WorkManager cho tác vụ nền hợp lệ, xử lý retry với idempotency và đối soát ACK. Khi app được phép chạy lại, ViewModel/Compose đọc dữ liệu đã lưu bền rồi hiển thị đúng trạng thái — không làm mất bản nháp, không gửi nhầm tài khoản và không đi ngược quyết định buộc dừng của người dùng.
