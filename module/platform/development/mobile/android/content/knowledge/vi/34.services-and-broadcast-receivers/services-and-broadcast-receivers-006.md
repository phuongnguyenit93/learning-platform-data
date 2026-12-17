# Đăng ký BroadcastReceiver trong mã hoặc manifest theo giới hạn của hệ thống

> **Học phần:** Service và receiver  
> **Phạm vi:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose; ViewModel, StateFlow và luồng dữ liệu một chiều; Room lưu dữ liệu ghi chú; WorkManager thực hiện đồng bộ khi mất mạng và tác vụ nền; kiểm thử trên thiết bị và phát hành qua Google Play. Bài tập trung vào **quyết định đăng ký BroadcastReceiver trong mã hay AndroidManifest.xml**, cách xử lý giới hạn phát broadcast theo phiên bản Android và các hàng rào bảo mật/vòng đời.

## 1. Bài toán: một ứng dụng ghi chú có nhiều “sự kiện hệ thống”

Hãy xét ứng dụng ghi chú offline-first với các nhu cầu sau:

1. Khi người dùng đang mở màn hình, giao diện muốn biết **thiết bị vừa cắm hoặc rút sạc** để cập nhật một nhãn.
2. Khi ứng dụng **được cập nhật**, nhóm muốn kiểm tra lại các cài đặt và đặt lịch một công việc bảo trì nhỏ.
3. Ghi chú đang chờ đồng bộ cần được gửi khi **có kết nối mạng phù hợp**, kể cả khi màn hình đã đóng.
4. Nhóm muốn hiển thị thông báo “Đã đồng bộ xong” cho các màn hình **trong cùng tiến trình**.
5. Sau khi khởi động lại điện thoại, các công việc nền chưa hoàn tất cần **không bị quên**.

Một lỗi thiết kế dễ gặp là khai báo một `BroadcastReceiver` trong manifest cho mọi tình huống, để nó mở service hoặc tự làm mạng trong `onReceive()`. Trên Android hiện đại, cách đó vừa **không đáng tin về thời điểm nhận**, vừa có thể **vi phạm giới hạn chạy nền** và tạo bề mặt tiếp nhận broadcast ngoài ý muốn.

> **Thông điệp chính:** Chọn hình thức đăng ký theo **vòng đời cần lắng nghe**, **loại broadcast có được phép khai báo trong manifest hay không**, **độ tin cậy cần thiết** và **quyền truy cập của sender**. Broadcast chỉ thông báo sự kiện; dữ liệu bền vững và công việc dài cần cơ chế khác.

## 2. Mục tiêu sau bài

Bạn sẽ có thể:

- Nêu khác biệt giữa **context-registered receiver** và **manifest-declared receiver**.
- Nhận diện broadcast **implicit** và **explicit**, phân biệt chúng với công việc nền bền vững.
- Giải thích giới hạn manifest implicit broadcast từ Android 8.0 (API 26) và ý nghĩa danh sách ngoại lệ.
- Dùng `ContextCompat.registerReceiver` với cờ `RECEIVER_NOT_EXPORTED` hoặc `RECEIVER_EXPORTED` thích hợp.
- Quản lý `register/unregister` theo `onStart/onStop`, `onCreate/onDestroy` hoặc vòng đời Compose.
- Hiểu yêu cầu khai báo `android:exported` trên Android 12+ khi component có intent filter.
- Viết receiver ngắn gọn, **không chạy upload/Room transaction lớn** trực tiếp trong `onReceive()`.
- Dùng WorkManager thay cho receiver lắng nghe mạng để xử lý outbox Room bền vững.
- Bảo vệ custom broadcast bằng tính tường minh của đích, permission và kiểm tra dữ liệu đầu vào.
- Xử lý trường hợp app bị force-stop, process death, reboot, logout và thay đổi tài khoản.
- Thiết kế test trên các API level khác nhau, kể cả test từ ứng dụng có UID khác.

## 3. BroadcastReceiver thực chất là gì?

`BroadcastReceiver` là điểm nhận `Intent` được hệ thống hoặc ứng dụng phát qua cơ chế broadcast. Một receiver thường ghi đè `onReceive(context, intent)`, đọc `action` và xử lý **một việc ngắn, có giới hạn thời gian**.

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log

class DemoReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_POWER_CONNECTED ->
                Log.i("PowerEvents", "Power connected")
            Intent.ACTION_POWER_DISCONNECTED ->
                Log.i("PowerEvents", "Power disconnected")
            else -> Unit
        }
    }
}
```

Receiver không phải Activity, Service hoặc Worker:

| Thành phần | Trách nhiệm điển hình | Điều không nên giả định |
|---|---|---|
| `Activity`/Compose | Hiển thị và nhận thao tác UI. | Vẫn sống khi người dùng đóng màn hình. |
| `ViewModel`/StateFlow | Giữ UI state và phản ứng với nguồn dữ liệu. | Có quyền nhận broadcast sau khi process chết. |
| `BroadcastReceiver` | Nhận một tín hiệu sự kiện, xử lý nhanh hoặc bàn giao. | Được chạy nhiều phút hoặc sẽ nhận mọi sự kiện. |
| `Service`/Foreground service | Thực hiện công việc theo mô hình service, có chính sách nền/FGS. | Có thể tự do khởi động từ mọi background broadcast. |
| `WorkManager` | Lập lịch công việc **bền vững**, có constraints và retry. | Chạy đúng giây hoặc tự bảo đảm idempotency server. |
| `Room` | Lưu dữ liệu ứng dụng, trạng thái pending/outbox. | Tự thực hiện công việc mạng. |

Một receiver có thể là **điểm kích hoạt** WorkManager, nhưng không biến nó thành một công việc bền vững. Đừng lưu payload chưa đồng bộ chỉ trong `Intent` của broadcast rồi mong Android giữ mãi.

## 4. Hai cách đăng ký: trong mã và trong manifest

### Đăng ký trong mã (context-registered)

Gọi `registerReceiver` (hoặc API tương thích `ContextCompat.registerReceiver`) khi một `Context`/vòng đời đang hoạt động. Dùng khi chỉ cần nhận tín hiệu **trong thời gian đăng ký**.

```text
Activity onStart
    ↓
registerReceiver(...)
    ↓
Receiver hoạt động khi screen Started
    ↓
Activity onStop
    ↓
unregisterReceiver(...)
```

### Đăng ký trong manifest (manifest-declared)

Khai báo `<receiver>` và `<intent-filter>` trong `AndroidManifest.xml`. Hệ thống có thể tạo process/app receiver cho **những broadcast được phép** ngay cả khi Activity chưa mở, tùy phiên bản Android và tình trạng ứng dụng.

```text
Android gửi broadcast thuộc loại được phép
    ↓
Hệ thống xác định receiver đã khai báo
    ↓
Có thể khởi tạo process và BroadcastReceiver
    ↓
onReceive() thực hiện nhanh
    ↓
Process có thể bị dừng sau đó
```

**Khác biệt lớn nhất:** đăng ký trong mã có **vòng đời do ứng dụng sở hữu**; đăng ký trong manifest có thể được hệ thống gọi khi process chưa sống, nhưng Android hiện đại **hạn chế nghiêm ngặt loại implicit broadcast được khởi tạo theo cách này**.

## 5. Bảng quyết định nhanh

| Nhu cầu | Cách chọn khởi đầu | Vì sao |
|---|---|---|
| Màn đang mở muốn phản ứng với cắm/rút sạc | Receiver đăng ký trong `onStart`, hủy trong `onStop`. | Chỉ cần lúc người dùng đang nhìn thấy UI. |
| Màn Compose muốn hiện một sự kiện khi đang hiện trên màn | Đăng ký trong lifecycle/`DisposableEffect` hoặc thu thập Flow phù hợp. | Tránh đăng ký lại mỗi lần recomposition. |
| Ứng dụng nhận `ACTION_MY_PACKAGE_REPLACED` sau cập nhật | Manifest receiver không exported, kiểm action, enqueue work ngắn. | Broadcast hướng tới chính package và có chính sách phù hợp. |
| Tự lắng nghe mọi thay đổi mạng kể cả khi process chết | **Không dùng manifest receiver cho CONNECTIVITY_ACTION** trong ứng dụng hiện đại. | Dùng WorkManager network constraints cho sync; NetworkCallback cho trạng thái mạng trực tiếp. |
| Khi reboot muốn tiếp tục công việc đã lên lịch bởi WorkManager | Để WorkManager quản lý/reschedule. | Thông thường không cần BootReceiver tự viết. |
| Một sự kiện chỉ dành cho các màn hình trong cùng app | Repository/Flow/StateFlow hoặc callback. | Không cần broadcast IPC khi đã có kiến trúc luồng dữ liệu. |
| Nhận sự kiện của đối tác khác ứng dụng | Receiver explicit/exported có permission và kiểm nguồn/đầu vào. | Đây là giao diện liên ứng dụng cần mô hình quyền riêng. |
| Tải file vài trăm MB hoặc sync offline | Room + WorkManager (hoặc giải pháp tác vụ dài hợp lệ). | `onReceive` không dành cho công việc kéo dài. |

Bảng này là **heuristic**. Cần kiểm tra action cụ thể, API level, target SDK, quyền và chính sách nền ở phiên bản Android được dự án hỗ trợ trước khi phát hành.

## 6. Implicit broadcast và explicit broadcast

Hai khái niệm quyết định receiver nào có thể nhận:

- **Implicit broadcast:** Intent nêu action nhưng không chỉ rõ component đích, ví dụ `Intent(Intent.ACTION_POWER_CONNECTED)`; hệ thống phân phối theo receiver/filter và chính sách nền.
- **Explicit broadcast:** Intent chỉ rõ component cụ thể, ví dụ `Intent(context, ReminderActionReceiver::class.java)` hoặc điều hướng đến package được chỉ định phù hợp với contract.

```kotlin
// Ví dụ explicit intent tới receiver thuộc app.
val explicit = Intent(
    context,
    ReminderActionReceiver::class.java
).apply {
    action = "com.example.notes.action.DISMISS_REMINDER"
}

// Ví dụ implicit intent, chỉ định action:
val implicit = Intent("com.example.notes.action.DEMO_EVENT")
```

**Không gửi `implicit` ở trên tới ứng dụng tùy ý như một thông điệp bí mật.** Nếu muốn IPC có chủ đích, giới hạn đích và permission; nếu chỉ muốn báo trạng thái trong app, dùng Flow/callback sẽ rõ và ít bề mặt bảo mật hơn.

### Explicit không phải “miễn mọi hạn chế”

Intent có component đích không tự cho phép receiver thực hiện công việc lâu, vượt giới hạn foreground service hoặc bỏ qua Android permission. Receiver vẫn phải validate action/extra, kiểm quyền sender và bàn giao công việc phù hợp.

## 7. Giới hạn từ Android 8.0 (API 26): không khai báo tùy ý implicit broadcast trong manifest

Từ Android 8.0, với ứng dụng **target API 26+**, Android giới hạn phần lớn **implicit broadcasts** được đăng ký bằng manifest. Ngoại lệ tồn tại cho một số broadcast hệ thống có ý nghĩa đặc biệt; danh sách và chi tiết **phụ thuộc tài liệu/platform hiện hành**.

Vì vậy, khai báo manifest kiểu này thường **không đạt mục tiêu**:

```xml
<!-- Anti-pattern với app target Android hiện đại. -->
<receiver
    android:name=".receiver.ConnectivityChangedReceiver"
    android:exported="false">
    <intent-filter>
        <action
            android:name="android.net.conn.CONNECTIVITY_CHANGE" />
    </intent-filter>
</receiver>
```

Không kỳ vọng receiver trong manifest được gọi mỗi khi Wi-Fi bật/tắt và process app đang chết. Android còn có thay đổi về connectivity APIs; đối với đồng bộ bền vững, hãy dùng **WorkManager** với `NetworkType.CONNECTED` hoặc `UNMETERED`.

Đối với UI đang chạy, nếu thực sự cần cập nhật trạng thái mạng theo thời gian thực, cân nhắc **ConnectivityManager.NetworkCallback** với quyền và vòng đời thích hợp thay vì một BroadcastReceiver manifest.

### Ngoại lệ không phải quyền mở rộng vô hạn

Một số sự kiện như `BOOT_COMPLETED` hoặc `MY_PACKAGE_REPLACED` có đặc điểm riêng và có thể khai báo trong manifest theo các điều kiện tương ứng. Không suy rằng **mọi** broadcast bắt đầu bằng `ACTION_` đều được miễn trừ.

**Phải kiểm tra từng action được dùng** với target SDK của dự án. Nếu dự án muốn hỗ trợ một action lạ, thử nghiệm trên các phiên bản thiết bị và đọc tài liệu Android cho action đó thay vì thêm receiver rồi chờ nó hoạt động.

## 8. Các mốc nền tảng cần nhớ

| Mốc Android | Ảnh hưởng đáng chú ý |
|---|---|
| **Android 8.0 / API 26** | Giới hạn manifest receivers cho phần lớn implicit broadcasts khi target 26+, hạn chế background execution. |
| **Android 12 / API 31** | Với app target 31+, component có `intent-filter` cần khai báo `android:exported` rõ ràng để build/install hợp lệ. |
| **Android 13 / API 33** | Nền tảng bổ sung cờ exported/not-exported cho context-registered receivers trong các trường hợp phù hợp. |
| **Android 14 / API 34** | Với app target 34+, khi đăng ký receiver runtime không chỉ dành riêng cho system broadcasts, phải chỉ định cờ exported/not-exported phù hợp. |
| **Các bản Android mới hơn** | Giới hạn công việc nền, foreground service và phân phối broadcast có thể thay đổi; không suy từ một thiết bị/emulator duy nhất. |

Đây là các **mốc chính** để định hướng thiết kế, không phải bảng toàn bộ quy tắc tương thích. `compileSdk`, `targetSdk` và API của máy chạy là ba thông số khác nhau; hành vi còn phụ thuộc action và chính sách hệ điều hành.

## 9. Runtime registration với AndroidX ContextCompat

Với một broadcast liên quan đến UI, dùng `ContextCompat.registerReceiver` để thể hiện rõ tính exported và hỗ trợ các phiên bản nền tảng khác nhau.

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import androidx.core.content.ContextCompat

class PowerEventSubscription(
    private val context: Context,
    private val onEvent: (Boolean) -> Unit
) {
    private var receiver: BroadcastReceiver? = null

    fun start() {
        if (receiver != null) return

        val candidate = object : BroadcastReceiver() {
            override fun onReceive(
                context: Context,
                intent: Intent
            ) {
                when (intent.action) {
                    Intent.ACTION_POWER_CONNECTED ->
                        onEvent(true)
                    Intent.ACTION_POWER_DISCONNECTED ->
                        onEvent(false)
                }
            }
        }

        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_POWER_CONNECTED)
            addAction(Intent.ACTION_POWER_DISCONNECTED)
        }

        ContextCompat.registerReceiver(
            context,
            candidate,
            filter,
            ContextCompat.RECEIVER_NOT_EXPORTED
        )
        receiver = candidate
    }

    fun stop() {
        val active = receiver ?: return
        receiver = null
        context.unregisterReceiver(active)
    }
}
```

Đoạn này giả định nhận **các sự kiện chuyển trạng thái sạc**, **không** tự đọc trạng thái sạc tại thời điểm màn hình vừa mở. `onEvent` cũng phải xử lý nhanh; nếu cần I/O hãy thông báo sang tầng repository/work.

### Vì sao dùng NOT_EXPORTED?

Trong ví dụ ta không cần nhận custom broadcast từ ứng dụng ngoài. `RECEIVER_NOT_EXPORTED` giới hạn phạm vi nguồn theo semantics nền tảng. Tuy nhiên, **một số system broadcasts do ứng dụng hệ thống đặc quyền nhưng không chạy dưới system UID phát ra** có thể yêu cầu receiver exported để nhận đủ. Khi ứng dụng cần loại broadcast đó, hãy dùng cờ và quyền phù hợp, không máy móc chọn NOT_EXPORTED cho mọi action.

**Một receiver nhận từ bên ngoài phải coi Intent là dữ liệu không đáng tin**, kể cả khi tên action giống sự kiện hợp lệ. Không bật `RECEIVER_EXPORTED` chỉ để sửa một trường hợp không hiểu tại sao app không nhận được event.

## 10. Đăng ký theo Activity onStart/onStop

Với nhu cầu hiển thị sự kiện sạc khi màn hình đang hoạt động, gắn subscription vào Activity:

```kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity

class PowerStatusActivity : ComponentActivity() {

    private lateinit var subscription: PowerEventSubscription

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        subscription = PowerEventSubscription(this) { connected ->
            // Chỉ cập nhật ViewModel/UI state, không làm I/O nặng.
            updateChargingLabel(connected)
        }
    }

    override fun onStart() {
        super.onStart()
        subscription.start()
    }

    override fun onStop() {
        subscription.stop()
        super.onStop()
    }

    private fun updateChargingLabel(connected: Boolean) {
        // Minh họa: chuyển event tới ViewModel/StateFlow.
    }
}
```

**Bảo đảm:**

- `onStart` có thể được gọi nhiều lần; `start()` có guard để không đăng ký trùng.
- `onStop` tháo đúng receiver đã đăng ký.
- Receiver không hoạt động khi Activity đã dừng; đó là **hành vi mong muốn** nếu chỉ cần UI.
- `onCreate/onDestroy` có thể được chọn cho nhu cầu sống lâu hơn vòng đời hiển thị, nhưng không đăng ký bằng Activity context rồi bỏ quên unregister.
- Không dùng Activity context để tạo **app-lifetime receiver**; cần cân nhắc `applicationContext` và chính sách quản lý vòng đời khác.

**Một lỗi hay gặp:** tạo instance receiver mới khi unregister thay vì tháo instance đã register. `unregisterReceiver` cần nhận **đúng object receiver** tương ứng.

## 11. Compose: không register trong body mỗi lần recomposition

Ví dụ sai:

```kotlin
@Composable
fun PowerBadgeWrong() {
    val context = LocalContext.current

    // SAI: có thể chạy qua mỗi lần recomposition.
    context.registerReceiver(
        object : BroadcastReceiver() {
            override fun onReceive(
                context: Context,
                intent: Intent
            ) {
                // Event sẽ bị nhận lặp khi register trùng.
            }
        },
        IntentFilter(Intent.ACTION_POWER_CONNECTED)
    )

    Text("Đang theo dõi nguồn điện")
}
```

Mỗi recomposition có thể tạo thêm receiver và không có nơi tháo đáng tin cậy. Điều này dẫn đến memory leak, callback lặp và dữ liệu UI sai.

Dùng `DisposableEffect` cho vòng đời composition; ví dụ đơn giản:

```kotlin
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
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat

@Composable
fun PowerBadge() {
    val context = LocalContext.current
    var lastEvent by remember { mutableStateOf("Chưa có sự kiện") }
    val onEvent by rememberUpdatedState<(String) -> Unit>(
        newValue = { lastEvent = it }
    )

    DisposableEffect(context) {
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(
                context: Context,
                intent: Intent
            ) {
                when (intent.action) {
                    Intent.ACTION_POWER_CONNECTED ->
                        onEvent("Vừa cắm sạc")
                    Intent.ACTION_POWER_DISCONNECTED ->
                        onEvent("Vừa rút sạc")
                }
            }
        }
        val filter = IntentFilter().apply {
            addAction(Intent.ACTION_POWER_CONNECTED)
            addAction(Intent.ACTION_POWER_DISCONNECTED)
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

    Text(lastEvent)
}
```

Điểm chính của ví dụ:

- `DisposableEffect` đăng ký khi composable đi vào composition và tháo khi rời composition hoặc key thay đổi.
- `rememberUpdatedState` giữ callback đang dùng mới nhất mà không cần register lại mỗi recomposition.
- State chỉ phản ánh **sự kiện quan sát được**, không khẳng định đây là trạng thái sạc hiện tại.
- Nếu màn hình vẫn tồn tại trong composition nhưng lifecycle đã `STOPPED`, cần gắn đăng ký với lifecycle `STARTED` bằng `LifecycleEventObserver`/API lifecycle tương ứng; **composition không đồng nghĩa màn hình đang hiển thị**.
- Với chức năng dài hạn, ưu tiên chuyển event qua repository/Flow và chỉ render từ ViewModel thay vì mỗi composable tự sở hữu một receiver.

### Khi nào UI cần trạng thái ban đầu?

`ACTION_POWER_CONNECTED`/`DISCONNECTED` chủ yếu là tín hiệu chuyển trạng thái. Nếu cần biết **đang sạc ngay lúc mở màn** chứ không đợi sự kiện tiếp theo, phải truy vấn trạng thái pin ban đầu bằng API phù hợp như `BatteryManager`/battery sticky intent, kết hợp cập nhật khi có sự kiện.

## 12. Sticky broadcast: truy vấn trạng thái và những giới hạn

`ACTION_BATTERY_CHANGED` là một ví dụ broadcast có hành vi **sticky** đặc biệt, thường truy vấn bằng runtime registration; không dùng manifest receiver để nhận nó.

```kotlin
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager

fun isChargingSnapshot(context: Context): Boolean? {
    val battery = context.registerReceiver(
        null,
        IntentFilter(Intent.ACTION_BATTERY_CHANGED)
    ) ?: return null

    val status = battery.getIntExtra(
        BatteryManager.EXTRA_STATUS,
        -1
    )

    return when (status) {
        BatteryManager.BATTERY_STATUS_CHARGING,
        BatteryManager.BATTERY_STATUS_FULL -> true
        BatteryManager.BATTERY_STATUS_DISCHARGING,
        BatteryManager.BATTERY_STATUS_NOT_CHARGING -> false
        else -> null
    }
}
```

Ở đây `registerReceiver(null, filter)` chỉ đọc sticky Intent được hệ thống cung cấp, **không đăng ký một receiver object để callback lâu dài**, nên không có object receiver để `unregisterReceiver`. Đây là mẫu sử dụng riêng cho một số sticky system broadcasts, không có nghĩa mọi broadcast đều sticky.

**Không dùng sticky broadcast tự chế như một state store an toàn**. Đối với trạng thái nghiệp vụ trong app, dùng Room/DataStore/StateFlow theo nhu cầu.

## 13. Manifest receiver phù hợp: MY_PACKAGE_REPLACED

Khi app được cập nhật, hệ thống có thể phát `Intent.ACTION_MY_PACKAGE_REPLACED` hướng tới package vừa được thay. Đây là ví dụ phù hợp để nhận bằng manifest khi cần một thao tác rà soát sau nâng cấp.

Manifest:

```xml
<application ...>
    <receiver
        android:name=".receiver.AppUpdatedReceiver"
        android:enabled="true"
        android:exported="false">
        <intent-filter>
            <action
                android:name="android.intent.action.MY_PACKAGE_REPLACED" />
        </intent-filter>
    </receiver>
</application>
```

Receiver ngắn, chỉ xếp lịch bảo trì:

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

class AppUpdatedReceiver : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) {
            return
        }

        val request =
            OneTimeWorkRequestBuilder<PostUpdateMaintenanceWorker>()
                .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "post_update_maintenance",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
```

`PostUpdateMaintenanceWorker` là lớp WorkManager của dự án, sẽ được định nghĩa ở mục tiếp theo. Receiver chỉ **đặt lịch**, không truy vấn hàng nghìn ghi chú, không chuyển database và không gọi HTTP ngay trong `onReceive()`.

**Lưu ý:** nhiều công việc migration/versioning đã được Room/App Startup xử lý ở tầng riêng; đừng dùng MY_PACKAGE_REPLACED như cơ chế duy nhất để cập nhật schema quan trọng. Khi WorkManager chưa được khởi tạo vì app có cơ chế DI/custom initialization, cần bảo đảm initializer có thể hoạt động ngay cả khi Activity chưa từng mở.

## 14. Worker được kích hoạt từ receiver: nhiệm vụ phải idempotent

Một Worker minh họa cho bảo trì sau cập nhật:

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

interface MaintenanceRepository {
    suspend fun reconcileLocalIndexes()
}

class PostUpdateMaintenanceWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        // Skeleton: lấy repository từ dependency graph
        // ứng dụng và chạy idempotent:
        //
        // repository.reconcileLocalIndexes()
        //
        // Cần phân loại lỗi và Result.retry() nếu phù hợp.
        return Result.success()
    }
}
```

Ví dụ cố ý là **skeleton**: nó không giả vờ thực hiện migration thật mà chưa có repository/DI. Một lần work có thể chạy lại sau crash hoặc yêu cầu gửi trùng; thao tác bảo trì nên **idempotent** — chạy lần nữa vẫn cho trạng thái đúng.

Tương tự, nếu Worker gửi ghi chú tới backend, phải đọc Room outbox và dùng **command ID bền vững**; WorkManager không bảo đảm HTTP exactly once khi server commit nhưng phản hồi bị mất.

## 15. BOOT_COMPLETED: được phép trong trường hợp nào?

`BOOT_COMPLETED` là một loại system broadcast có thể khai báo trong manifest với quyền thích hợp. Nhưng **được phép nhận** không có nghĩa nên tạo receiver để làm tất cả việc sau reboot.

Manifest ví dụ:

```xml
<uses-permission
    android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

<application ...>
    <receiver
        android:name=".receiver.DeviceBootReceiver"
        android:enabled="true"
        android:exported="false">
        <intent-filter>
            <action
                android:name="android.intent.action.BOOT_COMPLETED" />
        </intent-filter>
    </receiver>
</application>
```

Receiver nên làm **việc điều phối ngắn**; không tự mở Activity, tải tệp lớn hoặc chạy foreground service vô điều kiện.

**Nếu bạn đã dùng WorkManager cho pending sync**, thông thường hãy để WorkManager tự quản lý và khôi phục lịch sau reboot theo thiết kế của nó. Không cần tạo `DeviceBootReceiver` chỉ để “khởi động lại mọi Worker” một cách thủ công. Điều này tránh công việc trùng.

### Hai trường hợp rất dễ nhầm

- `BOOT_COMPLETED` thường được xử lý sau giai đoạn khởi động phù hợp, nhưng hành vi còn phụ thuộc trạng thái người dùng/app và phiên bản Android.
- `LOCKED_BOOT_COMPLETED` liên quan **Direct Boot**, đòi receiver được khai báo `directBootAware` và sử dụng storage khả dụng **trước khi người dùng mở khóa**, không truy cập bừa Room/credential-encrypted files hoặc token còn khóa.

Không bắt đầu thêm Direct Boot support chỉ để giải quyết bài toán đồng bộ ghi chú thông thường. Nếu thực sự cần, phải thiết kế dữ liệu device-protected tối thiểu và kiểm thử trước/sau unlock riêng.

## 16. Force-stop, chưa từng mở ứng dụng và giới hạn giao hàng

Một số tình huống khác nhau:

| Trạng thái | Điều không nên hứa |
|---|---|
| Activity đóng nhưng process vẫn sống | Receiver runtime đã unregister sẽ không tiếp tục nhận; manifest có chính sách riêng. |
| Process bị Android kết thúc | Receiver runtime không còn; manifest receiver được phép có thể khiến process được tạo lại. |
| App vừa cài mà người dùng chưa từng mở | Không giả định nhận mọi implicit/system event; trạng thái stopped có ảnh hưởng. |
| Người dùng **Force stop** trong Settings | Android giữ app ở trạng thái stopped cho tới khi được khởi chạy lại theo cơ chế phù hợp; nhiều broadcast/job sẽ không đánh thức app. |
| Thiết bị reboot | Không phải mọi event phát trước đó được “phát lại”; chỉ các cơ chế đã có hợp đồng bền vững có thể reschedule. |
| Tắt ứng dụng từ recent apps | Không mặc định tương đương force-stop; hệ thống/OEM có thể xử lý nền khác nhau. |

Một BroadcastReceiver không phải sổ sự kiện bền vững. Nếu nội dung ghi chú P2 chưa đồng bộ, **Room outbox** mới giữ lệnh; nếu cần thực thi khi đủ mạng/pin, **WorkManager** mới giữ yêu cầu lập lịch. Broadcast bỏ lỡ không được dẫn tới mất dữ liệu.

## 17. onReceive có giới hạn thời gian và ngữ cảnh

`onReceive()` được gọi trong thời gian xử lý broadcast giới hạn; với receiver thông thường code chạy trên main thread của process nếu không cấu hình cách khác, và hệ thống có thể coi app không phản hồi nếu giữ quá lâu.

**Phù hợp trong onReceive:**

- Kiểm `intent.action`.
- Đọc vài trường extra nhỏ, validate input.
- Chuyển một sự kiện ngắn vào luồng trạng thái đang hoạt động.
- Enqueue WorkManager hoặc ghi một chỉ dấu nhỏ bằng cơ chế an toàn/phù hợp.
- Trả về nhanh.

**Không phù hợp trong onReceive:**

- Upload video 300 MB hoặc pull vài nghìn ghi chú.
- Gọi API HTTP đồng bộ.
- Thực hiện migration Room dài.
- Chờ kết nối mạng bằng vòng lặp ngủ.
- Mở một service nền tùy ý bất chấp hạn chế foreground/background start.
- Gọi `Thread.sleep(30_000)` hoặc `runBlocking` để đợi I/O.

Quy tắc thực hành: **giữ onReceive thật ngắn**, tránh dựa vào một con số timeout cố định cho mọi trường hợp. Hệ thống áp dụng các giới hạn và chính sách khác nhau tùy loại broadcast, receiver foreground/background và phiên bản.

## 18. goAsync() không biến BroadcastReceiver thành service dài hạn

`BroadcastReceiver.goAsync()` trả về một `PendingResult`, cho phép hoàn thành việc xử lý broadcast ngắn sau khi `onReceive` trả về. Nhưng thời gian xử lý vẫn bị giới hạn bởi hợp đồng broadcast; **không** phải giấy phép làm công việc hàng phút.

Ví dụ chỉ xử lý tác vụ nhỏ:

```kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

class SmallAsyncReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != ACTION_REFRESH_BADGE) return

        val pendingResult = goAsync()
        val appContext = context.applicationContext

        CoroutineScope(Dispatchers.IO).launch {
            try {
                // Minh họa: một thao tác ngắn.
                // Không chờ server/đồng bộ dài trong đây.
                appContext.packageName.length
            } finally {
                pendingResult.finish()
            }
        }
    }

    companion object {
        const val ACTION_REFRESH_BADGE =
            "com.example.notes.action.REFRESH_BADGE"
    }
}
```

Mẫu trên cho thấy **phải gọi `finish()` cả khi lỗi**. Một scope ad hoc như vậy chỉ phù hợp ví dụ thao tác có giới hạn và chính sách hủy/timeout được quản lý; trong dự án thật thường nên **enqueue WorkManager** nếu công việc cần sống qua process death.

Một lỗi phổ biến là tạo coroutine rồi **không gọi `goAsync()`**: `onReceive` trả về, process có thể bị dừng trước khi coroutine hoàn thành. Lỗi ngược lại là dùng `goAsync()` nhưng không gọi `finish()` trong các nhánh lỗi.

## 19. Giao việc cho WorkManager: sync ghi chú khi có mạng

Đối với ứng dụng offline-first, yêu cầu “khi có mạng thì gửi outbox” không cần một `CONNECTIVITY_ACTION` manifest receiver.

```mermaid
sequenceDiagram
    participant UI as Compose
    participant DB as Room outbox
    participant WM as WorkManager
    participant API as Backend
    UI->>DB: Transaction lưu note + command R1
    UI->>WM: enqueueOneTime(CONNECTED)
    Note over WM: Có thể chờ mạng và chính sách OS
    WM->>DB: Đọc R1 đã lưu
    WM->>API: Gửi R1 với commandId/payload cố định
    API-->>WM: ACK hoặc timeout
    WM->>DB: ACK hợp lệ hoặc giữ R1 pending
    DB-->>UI: Flow/StateFlow cập nhật trạng thái
```

Một work request Kotlin:

```kotlin
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun scheduleNotesSync(
    context: Context,
    accountStorageId: String
) {
    val request = OneTimeWorkRequestBuilder<NotesSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    WorkManager.getInstance(context).enqueueUniqueWork(
        "notes_sync_" + accountStorageId,
        ExistingWorkPolicy.KEEP,
        request
    )
}
```

`NotesSyncWorker` là Worker của dự án: nó đọc pending từ Room và kiểm credential/session đúng account. Ví dụ chỉ minh họa cách đặt lịch, **chưa** phải code đầy đủ sync worker.

### Hai giới hạn phải nói rõ

1. `CONNECTED` là điều kiện để scheduler xem xét chạy, **không bảo đảm server reachable** hoặc chạy ngay. Worker vẫn cần retry/backoff theo lỗi.
2. `ExistingWorkPolicy.KEEP` có race: một edit mới đến khi work cũ đọc queue trống rồi sắp kết thúc; yêu cầu enqueue mới có thể bị bỏ qua vì work cũ chưa hoàn tất. Cần **reconciliation** từ Room hoặc một cơ chế handoff đáng tin khác.

BroadcastReceiver không giải quyết được hai giới hạn này chỉ bằng việc bắt thêm sự kiện mạng.

## 20. NetworkCallback hay BroadcastReceiver khi cần quan sát mạng trong UI?

Có hai nhu cầu khác nhau:

| Mục tiêu | API nên xem xét |
|---|---|
| “Nút Sync nên báo đang offline ngay lúc UI mở” | `ConnectivityManager.NetworkCallback` hoặc quan sát trạng thái mạng theo lifecycle, nhưng UX vẫn cần xử lý request failure. |
| “Gửi command khi mạng sẵn sàng, kể cả app không mở” | `WorkManager` `NetworkType.CONNECTED`/`UNMETERED` và Room outbox. |
| “Chỉ biết app nhận ACTION_POWER_CONNECTED khi màn mở” | Context-registered `BroadcastReceiver`. |
| “App đã được cập nhật, cần enqueue bảo trì” | Manifest `ACTION_MY_PACKAGE_REPLACED` nếu phù hợp. |

NetworkCallback phù hợp quan sát mạng, nhưng **mạng báo available không đồng nghĩa API backend sẵn sàng**, và callback không phải một hàng đợi sync bền vững. Nếu chỉ dùng callback trong UI để kích hoạt đồng bộ, khi process bị kill vẫn cần WorkManager.

Đừng thiết kế: `BroadcastReceiver CONNECTIVITY_ACTION → startService() → gọi HTTP ngay`. Đây là mô hình dễ vướng giới hạn Android 8+ và gây lỗi trên thiết bị thật.

## 21. Android 12+: android:exported trong manifest

Khi app target Android 12 (API 31) trở lên, các component có `intent-filter` phải có `android:exported` rõ ràng. Thiếu thuộc tính có thể khiến build/install thất bại theo toolchain/OS.

Ví dụ receiver nội bộ:

```xml
<receiver
    android:name=".receiver.AppUpdatedReceiver"
    android:exported="false">
    <intent-filter>
        <action
            android:name="android.intent.action.MY_PACKAGE_REPLACED" />
    </intent-filter>
</receiver>
```

Ví dụ receiver dành cho giao tiếp từ app khác cần mô hình quyền:

```xml
<!-- Chỉ là mô hình minh họa, cần ứng dụng thực thi policy
     kiểm soát sender và dữ liệu đầu vào tương ứng. -->
<permission
    android:name="com.example.notes.permission.SEND_PARTNER_EVENT"
    android:protectionLevel="signature" />

<application ...>
    <receiver
        android:name=".receiver.TrustedPartnerReceiver"
        android:exported="true"
        android:permission=
            "com.example.notes.permission.SEND_PARTNER_EVENT">
        <intent-filter>
            <action
                android:name="com.example.notes.action.PARTNER_EVENT" />
        </intent-filter>
    </receiver>
</application>
```

**Phân biệt:**

- `exported=false`: không mở receiver để ứng dụng ngoài gọi theo cách bình thường, ngoại lệ quyền/system semantics vẫn phải hiểu theo Android.
- `exported=true`: có thể nhận từ bên ngoài, **không có nghĩa tin cậy mọi Intent**.
- `android:permission` ở receiver yêu cầu sender có quyền tương ứng; quyền `signature` được hệ thống cấp theo mối quan hệ chữ ký và cấu hình thực tế.
- Sender từ app đối tác còn phải khai báo `<uses-permission>` nếu contract yêu cầu và được hệ thống cấp permission.
- `setPackage`/component explicit có thể hạn chế đích, nhưng **không thay thế** kiểm tra quyền và danh tính đối tác.

Không gắn permission `android.permission.INTERNET` để bảo vệ broadcast: INTERNET không phải một cơ chế giới hạn nguồn gửi tin nhạy cảm.

## 22. Runtime flags: RECEIVER_EXPORTED và RECEIVER_NOT_EXPORTED

Khi đăng ký runtime, cờ quyết định khả năng nhận từ app khác tùy chính sách platform:

| Cờ | Mục đích | Khi nào dùng |
|---|---|---|
| `ContextCompat.RECEIVER_NOT_EXPORTED` | Receiver không nhằm nhận broadcast từ app bất kỳ bên ngoài. | Phần lớn tín hiệu nội bộ/những system broadcasts phù hợp với chế độ not-exported. |
| `ContextCompat.RECEIVER_EXPORTED` | Cho phép nhận broadcast ngoài ứng dụng theo mô hình phù hợp. | Khi thực sự cần inter-app IPC hoặc một số broadcast từ hệ thống đặc quyền không phải system UID. |

Trên Android 14 (target 34+), việc chỉ định cờ khi đăng ký runtime receiver **không dành riêng cho các system broadcasts** là yêu cầu quan trọng; dùng AndroidX Core giúp biểu diễn rõ lựa chọn và giảm nhánh theo API level.

Trong trường hợp phải nhận broadcast từ bên ngoài, có thể cần overload `ContextCompat.registerReceiver` với `broadcastPermission` để hạn chế sender:

```kotlin
ContextCompat.registerReceiver(
    context,
    partnerReceiver,
    IntentFilter("com.example.notes.action.PARTNER_EVENT"),
    "com.example.notes.permission.SEND_PARTNER_EVENT",
    null, // scheduler handler, nếu không dùng
    ContextCompat.RECEIVER_EXPORTED
)
```

**Lưu ý:** `broadcastPermission` trong overload đăng ký receiver giới hạn các broadcaster có quyền gửi đến receiver (theo semantics API). Ngược lại, tham số permission của `sendBroadcast(intent, receiverPermission)` là cách **sender** giới hạn những receiver có permission được nhận broadcast. Hai hướng bảo vệ **không đồng nghĩa**.

### Không cho cùng receiver xử lý hai phạm vi lẫn lộn

Nếu cần cả broadcast nội bộ và broadcast từ app khác, nên **tách receiver/registration** để tránh bật EXPORTED cho phần nội bộ chỉ vì một action liên ứng dụng. Validate action và extras ngay cả khi có signature permission.

## 23. Bảo vệ payload của broadcast

Broadcast Intent có thể mang extras, nhưng không phải nơi đáng tin để đưa credential hoặc dữ liệu private dung lượng lớn.

**Không đưa vào extras:**

- Access token hoặc refresh token.
- Toàn bộ nội dung hàng nghìn ghi chú.
- URI private file chưa được bảo vệ bằng cơ chế permission phù hợp.
- Bí mật server, mã khóa phiên hoặc thông tin định danh nhạy cảm không cần thiết.

**Nên dùng:**

- Action có namespace của ứng dụng.
- ID opaque nhỏ được validate và gắn đúng account.
- Cờ trạng thái đơn giản hoặc thời gian sự kiện nếu không nhạy cảm.
- Đọc dữ liệu thật từ Room/repository sau khi kiểm quyền.

```kotlin
object PartnerEvents {
    const val ACTION_NOTE_REFRESH =
        "com.example.notes.action.NOTE_REFRESH"
    const val EXTRA_NOTE_ID = "noteId"
}

fun makeNoteRefreshIntent(
    context: Context,
    noteId: String
): Intent = Intent(
    context,
    TrustedPartnerReceiver::class.java
).apply {
    action = PartnerEvents.ACTION_NOTE_REFRESH
    putExtra(PartnerEvents.EXTRA_NOTE_ID, noteId)
}
```

Dù là explicit Intent, `noteId` vẫn phải kiểm format, owner và quyền. Không query Room chỉ bằng `WHERE noteId = :noteId` khi ứng dụng có tài khoản A/B trùng ID.

Nếu sender không đáng tin, đừng mặc định `EXTRA_NOTE_ID` đã được xác minh; ngay cả trường hợp signature permission, vẫn phải xử lý input xấu/cũ hoặc schema version không phù hợp.

## 24. Receiver từ notification và PendingIntent: đích phải rõ

Một broadcast receiver cũng có thể nhận action từ nút của notification qua `PendingIntent`. Khi tạo PendingIntent, dùng đích explicit và cờ mutability thích hợp theo Android hiện đại:

```kotlin
import android.app.PendingIntent
import android.content.Context
import android.content.Intent

fun dismissReminderPendingIntent(
    context: Context
): PendingIntent {
    val intent = Intent(
        context,
        ReminderActionReceiver::class.java
    ).apply {
        action = "com.example.notes.action.DISMISS_REMINDER"
    }

    return PendingIntent.getBroadcast(
        context,
        1001,
        intent,
        PendingIntent.FLAG_UPDATE_CURRENT or
            PendingIntent.FLAG_IMMUTABLE
    )
}
```

`ReminderActionReceiver` cần được khai báo theo cách Android có thể gọi với explicit PendingIntent, và `onReceive` xử lý ngắn. `FLAG_IMMUTABLE` là lựa chọn phù hợp nếu receiver không cần bên khác thay nội dung PendingIntent. Đừng cấp mutable khi không có lý do.

Nếu hành động dismiss còn phụ thuộc account/note, thêm định danh scope phù hợp và **xác minh phiên/quyền ngay khi receiver chạy**, vì notification có thể tồn tại sau logout. Không đưa token vào PendingIntent extras.

## 25. Receiver và giới hạn khởi động Service/Foreground Service

Trước đây, code thường viết:

```kotlin
override fun onReceive(
    context: Context,
    intent: Intent
) {
    // Anti-pattern: không được giả định luôn hợp lệ.
    context.startService(
        Intent(context, UploadEverythingService::class.java)
    )
}
```

Từ Android 8+ và các bản sau, background service execution/start restrictions khiến việc khởi động service từ nền **không luôn hợp lệ**. Các bản Android mới cũng có yêu cầu về foreground service types, quyền, thông báo, tình huống được phép khởi động từ background và hạn chế bắt đầu FGS từ boot.

Không thể sửa bằng cách đơn giản thay mọi `startService` thành `startForegroundService`: vẫn phải thỏa điều kiện background start và foreground service policy của Android, cùng yêu cầu đưa notification/`startForeground` đúng hạn khi áp dụng.

**Định hướng cho bài toán đồng bộ ghi chú:**

- Receiver làm trigger rất ngắn → enqueue WorkManager nếu công việc bền vững, không đòi tức thì.
- File upload lớn → xem xét WorkManager long-running/resumable upload và chính sách foreground phù hợp thiết bị/target SDK.
- Tác vụ cần hiển thị tiến độ rõ và user chủ động khởi chạy → đánh giá cơ chế foreground/user-initiated transfer được nền tảng hỗ trợ, không mượn broadcast để vượt hạn chế.

Receiver không phải “cửa hậu” để chạy bất kỳ service nào.

## 26. Broadcast không phải event bus đáng tin cho nghiệp vụ

Một số kỳ vọng sai:

- “Gửi `sendBroadcast` là chắc chắn tất cả màn hình sẽ nhận.”
- “Nếu receiver đã khai trong manifest thì process chết vẫn nhận mọi sự kiện.”
- “Broadcast đảm bảo thứ tự toàn cục và chỉ một lần.”
- “Dùng ordered broadcast thì hệ thống sẽ giữ lệnh trong queue đến khi app chạy lại.”
- “Bấm logout sẽ hủy tất cả broadcast đã nằm trên đường truyền.”

Không có bảo đảm chung như vậy cho mọi broadcast/receiver/version. `sendOrderedBroadcast` có semantics thứ tự trong một lần phân phối, **không biến broadcast thành hệ thống message queue bền vững**.

Với sự kiện nội bộ như “outbox còn 3 ghi chú”:

```kotlin
data class SyncStatus(
    val pendingCount: Int,
    val isRunning: Boolean
)

interface SyncStatusRepository {
    val status: StateFlow<SyncStatus>
}
```

ViewModel thu thập từ Room Flow hoặc repository; Compose render từ StateFlow. Không cần tự gửi broadcast mỗi khi Worker ACK xong R1. Dùng broadcast khi có **ranh giới IPC/hệ thống thực sự**, không vì nó có tên “receiver”.

## 27. Process death và bộ nhớ sự kiện: nguồn sự thật phải bền vững

Khi process bị Android kill:

- Receiver đã đăng ký bằng Context trong process không tồn tại nữa.
- ViewModel/Compose state không tồn tại, trừ phần được khôi phục qua cơ chế riêng.
- Manifest receiver cho action được phép có thể được hệ thống khởi tạo lại khi nhận broadcast, tùy stopped state và hạn chế OS.
- WorkManager có thể tiếp tục quản lý yêu cầu đã enqueue.
- Room vẫn giữ ghi chú, outbox và metadata đã commit.

Dòng dữ liệu an toàn:

```text
Người dùng sửa ghi chú
  ↓
[Room transaction] note + outbox command
  ↓
WorkManager được enqueue theo chính sách
  ↓
Process death
  ↓
Ứng dụng/process được khởi tạo lại khi phù hợp
  ↓
Repository đọc pending từ Room
  ↓
Worker retry an toàn/idempotent
```

**Không dùng BroadcastReceiver như nguồn sự thật** để nhớ có bao nhiêu note đang chờ. Khi UI quay lại, trạng thái phải khôi phục từ Room, không từ việc đếm broadcast từng nhận.

## 28. Nhiều tài khoản: receiver không được lấy token của account mới cho lệnh cũ

Tình huống:

1. Account A có lệnh R1 cần đồng bộ.
2. Một broadcast trigger enqueue worker của A.
3. Người dùng chuyển sang account B trước khi worker chạy.
4. Worker đọc `currentToken` của B rồi gửi R1 của A.

Đây là lỗi owner scope, không phải lỗi registration.

Nguyên tắc:

- WorkRequest hoặc outbox mang owner account ID rõ; không đưa token vào Intent.
- Worker lấy credential **đúng account được phép** tại thời điểm gửi.
- Trước ghi ACK Room, kiểm session gate/generation và owner trong transaction nếu chính sách chỉ cho account active sync.
- Nếu A bị logout, không tự gửi R1 của A bằng quyền B.
- Khi đổi A → B → A, response từ phiên A cũ không được chấp nhận chỉ vì accountId giống.
- Nếu broadcast đến từ ngoài app và mang noteId, repository còn phải kiểm quyền user/tenant.

Receiver chỉ nhận **tín hiệu**. Nó không làm thay đổi quyền truy cập note chỉ vì Intent có `EXTRA_ACCOUNT_ID`.

## 29. Test thủ công theo API level

| Thử nghiệm | Android/API hoặc tình huống | Kỳ vọng |
|---|---|---|
| Runtime `NOT_EXPORTED` nhận sự kiện sạc khi màn mở | Các API hỗ trợ của ứng dụng | Event được xử lý nhanh, unregister đúng. |
| Runtime receiver đã unregister | Màn hình stopped | Không còn callback vào UI cũ. |
| Compose recomposition nhiều lần | Màn được render lại | Không tạo nhiều receiver/callback trùng. |
| Manifest CONNECTIVITY_ACTION | App target 26+ | Không thiết kế dựa vào việc đánh thức process để sync. |
| `MY_PACKAGE_REPLACED` sau cập nhật | Thiết bị thực/emulator hỗ trợ | Receiver xử lý đúng action, chỉ enqueue maintenance. |
| `BOOT_COMPLETED` | Sau reboot và app đã được khởi chạy hợp lệ | Nếu app có receiver cần thiết, nhận theo chính sách; không thực thi upload trực tiếp. |
| App force-stop trong Settings | Stopped app | Không kỳ vọng hệ thống đánh thức theo scheduler như bình thường. |
| Target 31+ component có intent-filter | Manifest | Có `android:exported` rõ ràng, build/install hợp lệ. |
| Target 34+ runtime custom broadcast | Android 14+ | Cờ exported/not-exported hợp lệ, không gặp `SecurityException` do thiếu flag. |
| Sender khác UID gửi custom event | App test riêng | Không vượt permission/exported của receiver. |
| Gửi Intent có extras xấu | App test riêng | Bị validate/reject, không ghi sai Room. |
| Worker được trigger hai lần | WorkManager + fake repository | Dedupe/idempotency, không tạo hai sửa đổi server. |
| A đang logout khi callback đến | Test race | Không gửi/ACK dữ liệu A bằng session B. |

**Không dùng thao tác tự gửi một broadcast được hệ thống bảo vệ** như cách chứng minh BootReceiver hoạt động. Hệ thống có giới hạn ai được phát các protected broadcasts; test phải theo tình huống nền tảng thực hoặc dùng một action nội bộ giả để kiểm logic receiver.

## 30. Test unit cho phân loại sự kiện

Tách logic diễn giải action khỏi Android framework:

```kotlin
sealed interface PowerEvent {
    data object Connected : PowerEvent
    data object Disconnected : PowerEvent
    data object Ignored : PowerEvent
}

fun parsePowerEvent(action: String?): PowerEvent =
    when (action) {
        Intent.ACTION_POWER_CONNECTED ->
            PowerEvent.Connected
        Intent.ACTION_POWER_DISCONNECTED ->
            PowerEvent.Disconnected
        else -> PowerEvent.Ignored
    }
```

Test JUnit:

```kotlin
import android.content.Intent
import org.junit.Assert.assertEquals
import org.junit.Test

class PowerEventTest {
    @Test
    fun connectedActionIsParsed() {
        assertEquals(
            PowerEvent.Connected,
            parsePowerEvent(Intent.ACTION_POWER_CONNECTED)
        )
    }

    @Test
    fun unknownActionIsIgnored() {
        assertEquals(
            PowerEvent.Ignored,
            parsePowerEvent("com.example.other.UNKNOWN")
        )
    }

    @Test
    fun nullActionIsIgnored() {
        assertEquals(
            PowerEvent.Ignored,
            parsePowerEvent(null)
        )
    }
}
```

Đoạn này dùng `Intent` constants. Nếu chạy local JVM test không có môi trường Android phù hợp, hãy dùng Robolectric hoặc tách literal action bằng abstraction để test thuần JVM. Đây là **unit test cho quyết định nghiệp vụ**, không chứng minh Android đã phân phối broadcast tới receiver.

## 31. Test receiver runtime và unregister

Một test AndroidX instrumentation có thể:

1. Tạo receiver/`PowerEventSubscription` với callback ghi vào thread-safe collector.
2. Đăng ký trong môi trường test.
3. Kiểm tra `ContextCompat.registerReceiver` không ném lỗi theo API level.
4. Truyền một **custom action do app kiểm soát** vào receiver test riêng, không cố phát system protected broadcast.
5. Chờ bằng synchronization/test infrastructure phù hợp, không phụ thuộc `Thread.sleep` tùy tiện.
6. Unregister receiver, gửi lại custom event rồi khẳng định không có callback mới trong thời gian quan sát phù hợp.
7. Kiểm tình huống đăng ký/unregister lặp và Activity recreate.

Với `PowerEventSubscription` ở mục 9, vì receiver chỉ nghe system power actions, nên kiểm registration lifecycle/mapper có thể tách riêng; test broadcast phân phối dùng **receiver dành cho action test**, không giả mạo ACTION_POWER_CONNECTED.

### Vì sao một test “onReceive() được gọi trực tiếp” chưa đủ?

`DemoReceiver().onReceive(context, intent)` là kiểm tra **code handler**, không chứng minh manifest `exported`, flag runtime, app stopped state, permission hoặc background delivery thực tế. Cần test hệ thống ở **ranh giới phân phối**.

## 32. Test liên ứng dụng với sender khác UID

Để kiểm tra một exported receiver có permission signature:

- **App A:** khai báo `TrustedPartnerReceiver` với permission.
- **App P (đối tác hợp lệ):** có signing relationship phù hợp và permission đã được hệ thống cấp.
- **App X (không đáng tin):** package/UID khác, không được cấp permission.
- Cả hai test gửi **explicit broadcast tới receiver của A** theo contract, không dựa vào implicit manifest broadcast đã bị giới hạn.

Assertions:

1. P có quyền phù hợp gửi được event hợp lệ.
2. X không vượt qua permission/exported check dù biết action và component.
3. Intent thiếu `EXTRA_NOTE_ID` hoặc format sai không làm thay đổi DB.
4. Intent của P mang noteId thuộc account B khi A active vẫn bị chặn bởi authorization.
5. Receiver không gửi token/ghi chú vào response/result extras.
6. Nếu X đoán đúng package/component, vẫn không có quyền.
7. Khi app A tắt/switch session, event đến muộn không tạo side effect trái quyền.

Một test **bên trong cùng app A** có thể có đặc quyền same UID nên không chứng minh sender bên ngoài bị chặn. App test khác UID mới kiểm được permission boundary.

## 33. Kiểm tra manifest và receiver sau build

Những lỗi manifest thường bị phát hiện muộn do placeholder/flavor:

- Receiver bị khai báo hai lần trong merged manifest.
- `android:exported` bị giá trị khác ghi đè từ dependency manifest.
- Một action thực ra không được phép nhận bằng manifest trên target SDK.
- App debug có applicationIdSuffix nên explicit package/action không khớp.
- Bên nhận custom broadcast không có permission hoặc signing certificate không phù hợp.
- Có exported receiver không chủ đích do thư viện thêm vào.

Quy trình review:

1. Xem **merged manifest** của đúng debug/release variant.
2. Liệt kê receiver, action filters, `android:exported` và permission đi kèm.
3. Kiểm tra hành vi khi chạy trên API thấp nhất và API cao nhất dự án hỗ trợ.
4. Kiểm build release sau minify/shrink; xác nhận WorkManager/DI và receiver được tạo.
5. Đo thời gian `onReceive`, không cho HTTP/chặn main.
6. Test force-stop/reboot/update trên ít nhất một thiết bị và emulator phù hợp.
7. Khi sửa target SDK, chạy lại test receiver để phát hiện thay đổi policy.

Đừng chỉ nhìn source `AndroidManifest.xml` vì kết quả cuối bị ảnh hưởng bởi manifest merge.

## 34. Những lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Không nhận thay đổi mạng khi app đóng | Dùng CONNECTIVITY_ACTION trong manifest trên app target mới. | WorkManager constraints cho sync; NetworkCallback cho UI. |
| Nhận callback 3 lần sau vài lần mở màn | Register trong Compose body/onStart mà không unregister đúng. | DisposableEffect/lifecycle và guard registered. |
| `Receiver not registered` exception | Unregister object chưa đăng ký hoặc unregister nhiều lần. | Quản lý instance và trạng thái đăng ký. |
| Android 14 ném SecurityException khi register | Không chỉ định flags cho runtime broadcast phù hợp. | `ContextCompat.registerReceiver` với cờ chính xác. |
| Build/install target 31+ lỗi manifest | Component có intent-filter thiếu exported. | Khai báo rõ exported đúng quyền. |
| Event từ app đặc quyền không tới NOT_EXPORTED | Nhầm privileged app UID với system UID. | Xác định nguồn, chọn exported/permission phù hợp. |
| Receiver báo ANR | HTTP/DB nặng, ngủ/chờ trong `onReceive`. | Xử lý ngắn, enqueue Worker. |
| Coroutine đang chạy thì biến mất | Launch async rồi return mà không goAsync hoặc job bền vững. | WorkManager; goAsync chỉ cho việc ngắn và finish. |
| BOOT_COMPLETED làm sync hai lần | Tự enqueue trùng với WorkManager reschedule. | Chọn một cơ chế điều phối, idempotent. |
| Tưởng Force stop vẫn tiếp tục sync ngay | Không hiểu stopped state của Android. | Trạng thái local bền vững; reschedule khi app được kích hoạt hợp lệ. |
| Bất kỳ app nào kích hoạt hành động private | Receiver exported và không có permission/validation. | exported=false hoặc signature permission, kiểm sender và payload. |
| A logout nhưng receiver vẫn gửi token A/B sai | Dùng current account mutable thay owner của work. | AccountScope, session gate, outbox theo owner. |
| Thông báo đã sync dù HTTP timeout | Broadcast được nhận nhưng server chưa ACK. | Room ACK/sequence là nguồn trạng thái sync. |
| Ảnh hưởng pin do polling mạng trong receiver | Sử dụng broadcast để lặp request thay vì constraints. | WorkManager, exponential backoff, tránh polling liên tục. |
| App chỉ nhận system event khi Activity đã mở | Đăng ký runtime theo vòng đời, không manifest. | Đúng nếu chỉ là UI; nếu cần nền, chọn cơ chế được OS hỗ trợ. |
| Gửi secret trong Intent extras | Tin broadcast là kênh kín. | Chỉ ID nhỏ không nhạy cảm; dữ liệu thật qua repository có quyền. |
| Test trong cùng app pass nhưng bên ngoài gọi được | Không test UID/permission. | App test thứ hai để kiểm boundary. |
| Dùng receiver để khởi động FGS từ boot bất chấp policy | Không xem background start/FGS restrictions. | Thiết kế công việc phù hợp theo Android/target SDK. |

## 35. Bài tập thực hành

### Bài 1 — Chọn cách đăng ký

Cho các nhu cầu: (A) màn đang mở phản ứng khi cắm sạc; (B) sau cập nhật app chạy bảo trì ngắn; (C) note pending cần sync khi có mạng kể cả app đóng; (D) trạng thái sync cần hiển thị ở hai composable trong cùng app. Chọn context receiver, manifest receiver, WorkManager hoặc StateFlow và giải thích.

### Bài 2 — Manifest CONNECTIVITY_ACTION

Một nhóm khai receiver với action `android.net.conn.CONNECTIVITY_CHANGE` trong manifest và target API 35. Vì sao không thể coi đây là cơ chế chắc chắn đánh thức app khi Wi-Fi xuất hiện? Thiết kế lại quy trình gửi outbox.

### Bài 3 — exported và permission

Một receiver có `android:exported="true"` và nhận action `DELETE_ALL_NOTES` nhưng không có permission. Nêu nguy cơ và cách sửa; làm gì với extras mang `accountId`?

### Bài 4 — Lifecycle

Một Activity đăng ký receiver ở `onStart` nhưng chỉ unregister ở `onDestroy`. Điều gì có thể xảy ra khi Activity `onStop` rồi `onStart` nhiều lần? Hãy viết quy tắc đăng ký/hủy đối xứng.

### Bài 5 — Compose recomposition

Tại sao `context.registerReceiver(...)` trực tiếp trong body composable là lỗi? `DisposableEffect` và `rememberUpdatedState` giải quyết những vấn đề gì? Khi nào cần lifecycle `STARTED` thay vì composition?

### Bài 6 — Android 14 runtime flags

App target 34 đăng ký receiver cho custom broadcast mà không cung cấp cờ exported/not-exported. Nêu vấn đề có thể gặp và cách sửa với `ContextCompat.registerReceiver`.

### Bài 7 — BootReceiver

Một ứng dụng đã dùng WorkManager để sync mọi lệnh khi có mạng, lại viết BootReceiver khởi chạy toàn bộ sync service. Vì sao có thể dư thừa và nguy hiểm? Khi nào có thể cần receiver boot riêng?

### Bài 8 — goAsync

Một receiver nhận broadcast, gọi `CoroutineScope.launch` để upload ảnh rồi return ngay mà không goAsync. Có nguy cơ gì? goAsync có cho phép upload 30 phút không? Đề xuất cách đúng.

### Bài 9 — Receiver chỉ phản ánh sự kiện

Màn UI vừa mở cần biết thiết bị **đang sạc hay không**, nhưng receiver chỉ nghe `ACTION_POWER_CONNECTED/DISCONNECTED`. Vì sao cần truy vấn trạng thái ban đầu? API nào có thể cung cấp trạng thái hiện hành?

### Bài 10 — Broadcast liên ứng dụng

Ứng dụng A muốn nhận một action từ app P cùng signing certificate, không cho app X gửi. Thiết kế manifest permission/exported và kiểm thử từ hai UID khác nhau.

### Bài 11 — Process death và force-stop

Giải thích khác nhau giữa Activity đóng, process bị kill và người dùng Force stop trong Settings. Nêu dữ liệu/cơ chế nào giúp ghi chú offline không mất và sync có cơ hội tiếp tục.

### Bài 12 — Tài khoản A/B

Worker được trigger từ broadcast liên quan ghi chú của A, nhưng khi worker bắt đầu thì B đang active. Worker cần kiểm owner, token và ACK ra sao? Vì sao receiver không thể chỉ đọc `currentAccountId`?

### Bài 13 — PendingIntent

Một notification có nút “Dismiss” dùng implicit PendingIntent mutable. Nêu cải tiến về explicit component và mutability, đồng thời giải thích vì sao noteId vẫn cần validation khi receiver chạy.

### Bài 14 — Test chính sách hệ thống

Thiết kế một ma trận test cho app target 31, 34 và một bản mới hơn: manifest export, runtime flags, màn Compose, gửi từ app khác, force-stop, reboot và `MY_PACKAGE_REPLACED`. Vì sao test gọi `onReceive` trực tiếp không đủ?

## 36. Tự đối chiếu và lời giải gợi ý

**Bài 1.** A: đăng ký receiver runtime theo `onStart/onStop`. B: manifest `MY_PACKAGE_REPLACED` nếu cần và enqueue maintenance ngắn. C: Room outbox + WorkManager network constraint, không dùng manifest CONNECTIVITY_ACTION. D: StateFlow từ repository/ViewModel thay vì broadcast IPC.

**Bài 2.** Từ Android 8, phần lớn implicit broadcasts không được nhận qua manifest với app target mới; CONNECTIVITY_ACTION không phải trigger đáng tin. Khi save note: transaction Room tạo outbox rồi enqueue WorkManager `CONNECTED`; Worker đọc pending, retry/idempotency, đối soát nếu enqueue bị gián đoạn.

**Bài 3.** Bất kỳ app phù hợp điều kiện export có thể gửi intent xóa dữ liệu nếu không kiểm quyền. Chọn `exported=false` nếu chỉ nội bộ; nếu đối tác cần gửi, dùng permission `signature` hoặc cơ chế xác thực tương ứng. Không tin `accountId` từ extras; repository kiểm owner từ session và quyền thực.

**Bài 4.** Receiver có thể được register thêm ở lần `onStart` sau trong khi cái cũ còn sống; callback lặp/leak hoặc lỗi hủy không đối xứng. Đăng ký onStart, hủy onStop; guard để không register/unregister trùng.

**Bài 5.** Compose recomposition gọi body nhiều lần; register liên tục gây leak và callback trùng. `DisposableEffect` sở hữu đăng ký/dispose, `rememberUpdatedState` giữ callback mới nhất. Nếu màn còn trong composition khi stopped, gắn registration với lifecycle STARTED thay vì chỉ composition.

**Bài 6.** Có thể gặp `SecurityException` vì thiếu flags cho runtime custom receiver khi target 34+. Dùng `ContextCompat.registerReceiver(context, receiver, filter, ContextCompat.RECEIVER_NOT_EXPORTED)` nếu không cần bên ngoài, hoặc EXPORTED với permission/validation khi cần.

**Bài 7.** WorkManager đã có cơ chế persistence/rescheduling; BootReceiver có thể sinh công việc trùng và cố gọi service nền trái giới hạn. Chỉ bổ sung boot receiver nếu có nghiệp vụ riêng thực sự cần và action/permission/lifecycle phù hợp; onReceive chỉ bàn giao nhanh.

**Bài 8.** Process có thể mất sau `onReceive`, coroutine chưa hoàn tất. `goAsync` đòi `finish` và vẫn bị giới hạn thời gian, không cho phép 30 phút. Upload bằng WorkManager/giải pháp upload dài phù hợp, queue/chunk trong Room.

**Bài 9.** Power connected/disconnected chỉ là sự kiện chuyển trạng thái, không có event ngay khi màn vừa mở. Có thể đọc battery sticky `ACTION_BATTERY_CHANGED` bằng `registerReceiver(null, ...)` hoặc API pin phù hợp để lấy snapshot, rồi cập nhật từ events.

**Bài 10.** Manifest receiver exported true và `android:permission` trỏ đến custom permission `protectionLevel=signature`; app P được cấp permission, app X không được. Test explicit broadcast từ hai package/UID, assert P thành công/X bị chặn, extras xấu vẫn không tạo tác vụ trái quyền.

**Bài 11.** Activity đóng không đồng nghĩa process chết; runtime receiver đã unregister không nhận. Process death xóa registration RAM, manifest action được phép có thể tạo lại process. Force-stop đưa app vào stopped state, không kỳ vọng job/broadcast tự chạy ngay. Lệnh sync lưu Room bền vững, WorkManager lập lịch khi app được phép hoạt động.

**Bài 12.** Worker phải đọc owner A từ outbox, không dùng token B; kiểm session/credential trước HTTP và guard account/generation trước ACK Room. Nếu A không hợp lệ, dừng/giữ pending theo policy, không biến broadcast thành quyền mới.

**Bài 13.** Dùng `Intent(context, ReminderActionReceiver::class.java)` explicit, `PendingIntent.FLAG_IMMUTABLE` nếu không cần bên ngoài sửa. Dismiss phải kiểm note/account khi chạy vì notification có thể sống qua logout hoặc xóa note.

**Bài 14.** Test manifest exported đúng target, runtime flags trên API 34+, đăng ký/hủy khi composition/lifecycle đổi, inter-app permission, force-stop, reboot và update. Gọi trực tiếp `onReceive` chỉ test handler; không chạy qua Android dispatcher, manifest, target policy, quyền hay trạng thái stopped.

## 37. Checklist triển khai

- [ ] Đã phân loại mỗi yêu cầu: UI event, system broadcast được phép, inter-app IPC hay công việc nền bền vững.
- [ ] Không dùng manifest receiver cho CONNECTIVITY_ACTION để đảm bảo gửi sync trên app target Android hiện đại.
- [ ] Với runtime receiver, chọn lifecycle register/unregister đối xứng và guard instance.
- [ ] Compose không register trong body; dùng DisposableEffect/lifecycle phù hợp và rememberUpdatedState khi cần.
- [ ] Hiểu composition và lifecycle STARTED là hai phạm vi khác nhau.
- [ ] `ContextCompat.registerReceiver` có cờ NOT_EXPORTED/EXPORTED đúng nguồn.
- [ ] Trên target 31+, mọi component có intent-filter khai `android:exported` rõ ràng.
- [ ] Đối với manifest receiver, kiểm action đó có được phép/ngoại lệ trên phiên bản Android mục tiêu.
- [ ] Không cho receiver exported truy cập dữ liệu private khi thiếu permission/sender validation.
- [ ] Intent extras chỉ chứa dữ liệu nhỏ/được validate; không chứa token hoặc toàn bộ ghi chú.
- [ ] `onReceive` xử lý nhanh, tránh network/Room transaction dài/Thread.sleep/runBlocking.
- [ ] `goAsync` chỉ dùng cho việc ngắn có finish() ở mọi nhánh; không xem là giải pháp upload dài.
- [ ] Đồng bộ offline dùng Room outbox và WorkManager network constraints, retry/idempotency.
- [ ] Không dựa vào broadcast đã nhận như nguồn trạng thái Synced của UI; dùng Room ACK/Flow.
- [ ] Đặt WorkManager unique work có policy và reconciliation cho race enqueue/worker finishing.
- [ ] Không tạo BootReceiver chỉ để thay cơ chế khôi phục công việc của WorkManager.
- [ ] Không tự khởi chạy foreground service từ broadcast mà không xem FGS/background start restrictions theo target SDK.
- [ ] Receiver/Worker ràng buộc owner AccountScope; không gửi A bằng token B.
- [ ] PendingIntent từ notification có component rõ và mutability flags phù hợp.
- [ ] Kiểm merged manifest đúng release variant, không chỉ source manifest.
- [ ] Kiểm thử API 26/31/33/34+ tùy min/target, đặc biệt runtime export flags và implicit restrictions.
- [ ] Kiểm thử cả khi màn dừng, process bị kill, force-stop, reboot, app update.
- [ ] Có test liên ứng dụng từ UID khác khi receiver exported/permission.
- [ ] Không log action extras nhạy cảm, token hoặc dữ liệu riêng tư.

## 38. Tổng kết

**Đăng ký BroadcastReceiver trong mã hoặc manifest theo giới hạn của hệ thống** không đơn giản là chọn nơi viết một dòng cấu hình. **Context registration** phù hợp với sự kiện cần quan sát trong một vòng đời đang hoạt động; **manifest registration** chỉ phù hợp với các broadcast và quyền được Android cho phép, đặc biệt phải xét giới hạn implicit broadcasts từ Android 8+, `android:exported` trên Android 12+ và flags của runtime receivers trên Android 13/14+.

Trong ứng dụng Kotlin/Jetpack Compose, hãy quản lý receiver theo lifecycle, **giữ `onReceive` thật ngắn**, coi Intent từ ngoài app là input không đáng tin và ưu tiên Room/StateFlow cho dữ liệu và trạng thái nghiệp vụ. Với đồng bộ ghi chú offline, **Room outbox + WorkManager** mới là nền tảng bền vững để thử lại khi có mạng, không phải một receiver chờ `CONNECTIVITY_ACTION`. Test trên nhiều API level, giữa hai UID và qua process death/reboot giúp bảo đảm ứng dụng nhận **đúng sự kiện, đúng quyền và đúng thời điểm được hệ điều hành cho phép**.

