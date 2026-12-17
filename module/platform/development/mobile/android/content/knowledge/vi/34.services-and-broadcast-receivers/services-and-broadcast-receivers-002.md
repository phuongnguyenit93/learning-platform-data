# Phân biệt started service với bound service

## 1. Vấn đề thực tế: cùng là Service nhưng ai quyết định nó còn tồn tại?

Một ứng dụng học tập Android có ba nhu cầu rất khác nhau:

- Người học nhấn nút để **bắt đầu một thao tác ngắn** và có thể chuyển màn hình trước khi thao tác kết thúc.
- Một màn hình phát audio bài giảng cần **gửi lệnh phát/tạm dừng, xem vị trí và trạng thái hiện hành** trong khi người học đang tương tác.
- Ghi chú lưu offline trong **Room** cần **tự đồng bộ qua HTTPS** khi có mạng, kể cả sau khi Activity đóng hoặc tiến trình bị hệ thống dừng.

Cả ba đều có “công việc không nằm trực tiếp trong composable”. Nhưng không phải cả ba đều nên triển khai bằng một Android `Service`. Đặc biệt, khi cần sử dụng Service, cần phân biệt **cách bắt đầu** với **cách client tương tác**.

Bài **“Phân biệt started service với bound service”** thuộc chương **Service và receiver** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Phạm vi mô-đun là xây dựng ứng dụng Android với **Kotlin và Jetpack Compose**, tổ chức màn hình bằng **ViewModel, StateFlow/Flow**, lưu trữ **Room**, đồng bộ offline qua **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua Google Play. Bài này sử dụng các bối cảnh đó để dạy **vòng đời và quyền sở hữu công việc** của Service, không nhầm Service với Worker hay BroadcastReceiver.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nói được khác biệt giữa **`startService()` / `onStartCommand()`** và **`bindService()` / `onBind()`**.
2. Giải thích ai có trách nhiệm dừng một **started-only** service và khi nào một **bound-only** service được hủy.
3. Trình bày vòng đời khi một service **vừa started vừa bound**.
4. Đọc đúng `startId` và các hằng `START_NOT_STICKY`, `START_STICKY`, `START_REDELIVER_INTENT`.
5. Tạo service ví dụ nhận lệnh không block main thread và tự kết thúc đúng lúc.
6. Tạo **local bound service** dùng `Binder`, `ServiceConnection` và `BIND_AUTO_CREATE`; bind/unbind theo lifecycle.
7. Hiểu giới hạn của `LocalBinder`: chỉ dành cho **client và service cùng process**.
8. Phân biệt **started/bound** với **foreground/background service**, các giới hạn Android hiện đại và notification.
9. Chọn **WorkManager** thay vì Service cho đồng bộ offline cần bền vững.
10. Tránh rò rỉ Activity, gọi sai UI thread, quên unbind và quên stop.
11. Viết test theo vòng đời và kết quả, không dùng `Thread.sleep()` để suy luận.
12. Giải các tình huống thay đổi trạng thái, nhiều client, cấu hình lại màn hình và lỗi tiến trình.

> **Quy ước:** Các ví dụ `Service` bên dưới minh họa API lifecycle, **không dùng để chạy sync nghiệp vụ lâu dài**. Chúng không thay thế backend authorization, Room revision guards hay WorkManager retry. Các điều kiện khởi chạy của Android còn phụ thuộc API level, target SDK và trạng thái ứng dụng.

## 2. Câu trả lời ngắn nhất: start là yêu cầu công việc, bind là thiết lập kết nối

| Tiêu chí | **Started service** | **Bound service** |
| --- | --- | --- |
| Cách yêu cầu | `startService(intent)`; một số trường hợp `startForegroundService(intent)` | `bindService(intent, connection, flags)` |
| Callback phía Service | `onStartCommand(intent, flags, startId)` | `onBind(intent)` trả `IBinder` |
| Mối quan hệ với caller | **Không phải kết nối cần giữ liên tục**; caller bắt đầu rồi có thể rời đi | **Client giữ connection** để gửi lệnh và nhận giao diện tương tác |
| Vòng đời cơ bản | Chạy tới khi được yêu cầu dừng, bị hệ thống dừng/hủy, hoặc phụ thuộc policy | Bound-only tồn tại khi còn client bound; last unbind có thể dẫn tới hủy |
| Ai chủ động dọn | Service dùng `stopSelf()`/`stopSelfResult(startId)`; caller có thể `stopService()` | Mỗi client có trách nhiệm `unbindService()` |
| Gửi dữ liệu từ caller | Intent/extras hoặc giao thức ứng dụng bổ sung | `IBinder`: local Binder, Messenger, AIDL tùy IPC |
| Gọi nhiều lần | Mỗi start thường phát thêm một `onStartCommand()`, **không nhất thiết tạo service mới** | Nhiều client có thể cùng bind; `onBind()` không nhất thiết chạy một lần cho từng client |
| Phù hợp minh họa | Một lệnh tức thời do người dùng kích hoạt, có chấm dứt rõ | Điều khiển/quan sát một engine đang hoạt động khi màn hình cần |
| Không nên hiểu là | “Tự động chạy mãi và chống kill” | “Một thread nền”, “bản sao service cho từng màn hình” |

**Hai câu để nhớ:**

- **Started:** “Hãy bắt đầu thực hiện tác vụ này; nhiệm vụ dừng phải được quản lý riêng.”
- **Bound:** “Cho tôi một kết nối tới service để điều khiển/truy vấn; tôi sẽ giải phóng kết nối khi không dùng.”

`startService()` và `bindService()` không phải hai tên API cho cùng một hành vi. Một service có thể hỗ trợ **cả hai chế độ**; khi đó phải tính cả trạng thái started và tập clients bound.

## 3. Vòng đời không phải một đường thẳng duy nhất

### 3.1. Đường đi của started-only service

~~~mermaid
flowchart TD
    A["Activity/Component: startService(Intent)"] --> B["Android tạo instance nếu chưa có"]
    B --> C["onCreate() một lần cho instance"]
    C --> D["onStartCommand(intent, flags, startId)"]
    D --> E["Service tự xử lý hoặc điều phối công việc"]
    E --> F["Có thể nhận onStartCommand mới"]
    F --> E
    E --> G["stopSelf/stopSelfResult hoặc stopService"]
    G --> H["onDestroy (khi instance bị hủy)"]
~~~

- Nếu service **đã tồn tại**, một lệnh start mới có thể gọi tiếp `onStartCommand()` mà **không** gọi lại `onCreate()`.
- `onStartCommand()` trả về **chính sách khi tiến trình/service bị hệ thống dừng**, không phải “đã xong tác vụ”.
- Một service được start **không tự stop chỉ vì `onStartCommand()` return**.
- Một lần `stopService()` hoặc `stopSelf()` đủ để kết thúc trạng thái started; số lần start **không phải reference count**.
- Nếu service còn client bound khi trạng thái started đã được dừng, instance có thể **vẫn sống cho tới khi tất cả unbind**.
- Không có callback `onStop()` riêng của `Service` như `Activity.onStop()`; dọn tài nguyên ở `onDestroy()` khi service bị hủy và chủ động giải phóng tài nguyên theo nghiệp vụ.

### 3.2. Đường đi của bound-only service

~~~mermaid
flowchart TD
    A["Client A: bindService(..., BIND_AUTO_CREATE)"] --> B["Android tạo service nếu chưa có"]
    B --> C["onCreate()"]
    C --> D["onBind() -> IBinder"]
    D --> E["onServiceConnected() ở client"]
    E --> F["Client gửi lệnh/quan sát"]
    F --> G["Client B có thể bind cùng service"]
    G --> H["Mỗi client unbindService()"]
    H --> I{"Còn client bound hoặc trạng thái started?"}
    I -->|"Còn"| F
    I -->|"Không"| J["onUnbind() và onDestroy()"]
~~~

- `bindService()` là **bất đồng bộ**; Binder đến trong `ServiceConnection.onServiceConnected()`, không được giả định có ngay sau lệnh bind.
- Với `Context.BIND_AUTO_CREATE`, hệ thống có thể tạo service nếu chưa tồn tại.
- Nhiều client có thể cùng nhận **IBinder được cache**; `onBind()` không nhất thiết được gọi lại mỗi lần.
- Bound-only service thường bị hủy khi **không còn client**; nếu app cần giữ engine sống sau khi Activity unbind, phải có **started state** phù hợp và xét foreground restrictions.
- `onServiceDisconnected()` thường là tín hiệu **mất kết nối bất thường**, không phải callback chắc chắn được gọi khi chính client `unbindService()`.
- Các tài nguyên là state trong service có thể mất khi instance bị hủy; dữ liệu nghiệp vụ cần bền vững phải lưu ở Room/DataStore phù hợp.

### 3.3. onCreate và onDestroy là callback chung

Cả started lẫn bound service có thể có `onCreate()` và `onDestroy()`. Chúng mô tả việc tạo/hủy **instance Service**, không mô tả một công việc upload hay một client riêng.

~~~text
Started-only:
  onCreate -> onStartCommand -> ... -> stopSelf -> onDestroy

Bound-only (một client):
  onCreate -> onBind -> onServiceConnected(client)
           -> unbind(client) -> onUnbind -> onDestroy

Started + bound:
  onCreate -> onStartCommand -> onBind -> ...
           -> stop started + unbind mọi client -> onDestroy
~~~

**Thứ tự callback thực tế có thể khác** khi service đã tồn tại, nhiều client cùng bind, rebind, hoặc tiến trình bị kill/recreate. Các sơ đồ là vòng đời điển hình, không phải khẳng định callback nào cũng bắt buộc xảy ra đúng một lần ở mọi tình huống.

## 4. Hai trục độc lập: started/bound KHÔNG đồng nghĩa foreground/background

Có hai câu hỏi thiết kế **khác nhau**:

1. **Ai kiểm soát vòng đời?** Caller phát lệnh `start`, hay client giữ `bind`?
2. **Mức ưu tiên và loại công việc nào?** Service thường, foreground service (FGS) với notification/loại phù hợp, hay **không dùng service**?

| Trường hợp | Ý nghĩa |
| --- | --- |
| Started + không phải FGS | Có thể nhận lệnh và tự dừng, nhưng bị giới hạn background execution trên Android hiện đại |
| Bound-only + không phải FGS | Tồn tại vì client bound, phục vụ tương tác; không mặc nhiên chạy bền vững khi app không còn client |
| Started + bound + FGS | Ví dụ engine phát audio hợp lệ vừa tiếp tục chạy vừa cung cấp binder để UI điều khiển |
| WorkManager | **Không phải một kiểu start/bind của app Service**; thư viện quản lý tác vụ bền vững và có thể dùng FGS nội bộ khi cần |
| BroadcastReceiver | Thành phần nhận sự kiện broadcast, **không phải** một Service hay kết nối Binder |

**Một bound service không tự trở thành foreground service** chỉ vì Activity đang ở foreground. Và **một started service không được phép chạy vô hạn trong background** chỉ vì có tên “started”.

Android 8.0/API 26 trở lên áp đặt hạn chế đối với background services ở các ứng dụng thuộc phạm vi target liên quan. Android 12/API 31 trở lên có thêm các giới hạn khi khởi chạy foreground service từ background, Android 14/API 34 yêu cầu khai báo service type/permission phù hợp cho nhiều trường hợp FGS, và các phiên bản mới còn bổ sung timeout/chính sách khác. Vì vậy, trước khi chọn `startService` hoặc `startForegroundService`, cần xác định **use case thực sự**.

## 5. Started service: cách triển khai tối thiểu không block main thread

Giả sử màn hình học tập có nút **“Chạy mô phỏng ngắn”**. Mục tiêu của ví dụ là theo dõi lifecycle, không phải đồng bộ dữ liệu thật.

### 5.1. Sai lầm: coi onStartCommand là thread nền

~~~kotlin
// SAI: callback mặc định chạy trên main thread của process.
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    Thread.sleep(8_000) // Đóng băng main thread, gây ANR.
    stopSelf()
    return START_NOT_STICKY
}
~~~

Service **không tự tạo một worker thread**. Callback lifecycle của Service thường chạy trên **main thread** của process đang chứa nó. Nếu chạy CPU/network blocking ở đó, Activity/Compose và những component cùng process có thể giật hoặc ANR.

### 5.2. Đúng hơn: giao việc cho coroutine và dừng khi xong

~~~kotlin
import android.app.Service
import android.content.Intent
import android.os.IBinder
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex

class DemoStartedService : Service() {

    private val serviceScope = CoroutineScope(
        SupervisorJob() + Dispatchers.Main.immediate
    )
    private val serialLock = Mutex()

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int
    ): Int {
        if (intent?.action != ACTION_DEMO) {
            stopSelfResult(startId)
            return START_NOT_STICKY
        }

        serviceScope.launch {
            // Mỗi start command được xử lý tuần tự trong ví dụ.
            serialLock.lock()
            try {
                delay(500) // Chỉ giả lập công việc, không block main.
                Log.d("DemoStartedService", "Đã xử lý lệnh")
            } finally {
                serialLock.unlock()
                // Không dừng nếu đã có startId mới hơn.
                stopSelfResult(startId)
            }
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        serviceScope.cancel()
        super.onDestroy()
    }

    companion object {
        const val ACTION_DEMO = "example.action.RUN_SHORT_DEMO"
    }
}
~~~

**Đọc kỹ code:**

- `onBind() = null` vì ví dụ là **started-only**, không cung cấp Binder.
- `onStartCommand` chỉ điều phối, trả nhanh; `delay` không block main thread.
- `SupervisorJob` giúp các coroutine con có thể được quản lý; scope vẫn bị cancel trong `onDestroy()`.
- `Mutex.lock()` giữ tuần tự các lệnh, tránh lệnh thứ hai hoàn thành trước lệnh thứ nhất rồi dùng `stopSelfResult` đóng service khi lệnh trước còn làm dở. Với app thật, hãy chọn queue/dispatcher và cơ chế backpressure theo khối lượng công việc.
- `stopSelfResult(startId)` chỉ stop trạng thái started **nếu startId còn là lệnh start mới nhất**; nếu có start mới hơn, service tiếp tục.
- `START_NOT_STICKY` không bảo đảm khôi phục công việc sau process death. Vì đây là mô phỏng ngắn không quan trọng, sự mất lệnh khi process chết **được chấp nhận trong phạm vi ví dụ**.
- Không dựa vào một coroutine đang ở memory để bảo đảm upload note thật; dùng Room + WorkManager khi cần tính bền vững.

**Giới hạn sư phạm:** đoạn code ưu tiên biểu diễn lifecycle. Nếu công việc thật có lỗi/hủy liên tục, cần thêm logic timeout, cancellation, log an toàn và kiểm soát concurrent requests. Một service bị hệ thống kill **không thể được cứu** bằng `CoroutineScope` của instance đã chết.

### 5.3. Manifest và cách gọi từ màn hình đang hiển thị

Trong `app/src/main/AndroidManifest.xml`, **bên trong `<application>`**:

~~~xml
<service
    android:name=".DemoStartedService"
    android:exported="false" />
~~~

Giả sử lệnh phát từ một Activity đang ở foreground (nơi Android cho phép start service trong điều kiện đang xét):

~~~kotlin
import android.content.Context
import android.content.Intent

fun runShortDemo(context: Context) {
    val intent = Intent(
        context,
        DemoStartedService::class.java
    ).apply {
        action = DemoStartedService.ACTION_DEMO
    }
    context.startService(intent)
}
~~~

Nếu người dùng rời Activity sau khi gọi, trạng thái started **không tự biến mất chỉ vì Activity bị destroy**. Nhưng Android có thể áp đặt giới hạn background service và kill process; code không có bảo đảm sống mãi.

### 5.4. onStartCommand nhận nhiều lần, onCreate không nhất thiết nhận nhiều lần

~~~text
T0  Activity startService(A)
    Service onCreate()
    Service onStartCommand(A, startId=1)

T1  Activity startService(B)
    Cùng instance Service onStartCommand(B, startId=2)
    Không bắt buộc onCreate() lần nữa

T2  Lệnh A hoàn thành; stopSelfResult(1) -> không stop
T3  Lệnh B hoàn thành; stopSelfResult(2) -> có thể stop
    onDestroy() nếu không còn binding
~~~

Mẫu này giả định service chỉ có hai lệnh, không có start mới và không có client bound. **Lệnh stop cũ không được tự kết thúc một instance đã nhận yêu cầu mới hơn.**

### 5.5. Đừng đồng nhất stopSelfResult với cancel từng coroutine

`stopSelfResult(startId)` tác động tới **trạng thái vòng đời started**, không phải cơ chế hủy một job cụ thể trong hàng đợi. Với các lệnh cần hủy riêng, giữ `Job` hoặc một task manager có ID độc lập. Trong ví dụ, `serialLock` giúp lệnh hoàn tất theo thứ tự; các app lớn nên quản lý hàng đợi ở repository/use case layer, không chất toàn bộ nghiệp vụ vào subclass `Service`.

## 6. START_NOT_STICKY, START_STICKY và START_REDELIVER_INTENT

Giá trị trả về từ `onStartCommand()` **không bảo đảm service được chạy liên tục**. Nó cho Android hướng xử lý trong một số trường hợp service đang started bị kill bởi hệ thống. Việc được recreate còn phụ thuộc phiên bản/hạn chế tài nguyên và trạng thái app.

| Hằng | Ý nghĩa cốt lõi | Lưu ý quan trọng |
| --- | --- | --- |
| `START_NOT_STICKY` | Nếu bị kill sau callback, không nhất thiết recreate trừ khi còn start intents pending | Phù hợp lệnh ngắn có thể mất/được tạo lại qua cơ chế khác |
| `START_STICKY` | Có thể recreate service khi hệ thống cho phép, thường **không redeliver** last intent; `intent` có thể null | Thường gắn với trạng thái hoạt động liên tục như player; không phải cam kết chạy mãi |
| `START_REDELIVER_INTENT` | Có thể recreate và redeliver intent chưa được xử lý hoàn tất | Có thể xử lý lặp; phải idempotent; không thay queue bền vững |
| `START_STICKY_COMPATIBILITY` | Biến thể compatibility ít bảo đảm về recreate | Không dùng như giải pháp chống kill |

### 6.1. Ba hiểu lầm về START_STICKY

1. **Không bảo đảm chính xác thời điểm restart:** nếu hệ thống thiếu tài nguyên hoặc hạn chế background, quá trình recreate có thể không xảy ra như dự đoán.
2. **Không lưu công việc:** scope, biến Kotlin, Binder instance và state trong RAM có thể biến mất theo process.
3. **Không tự mang lại Intent cũ:** `START_STICKY` có thể gọi `onStartCommand(null, ...)` sau recreate. Code phải chịu được `intent==null`.

### 6.2. Vì sao REDeliver cũng chưa đủ cho đồng bộ ghi chú?

Nếu Worker/Service gửi revision 7 của ghi chú rồi tiến trình chết trước ACK, request có thể **đã được server áp dụng**. Redeliver intent chỉ đưa lệnh lại cho app, **không cho biết server đã commit hay chưa**. Nếu dùng cách này cho upload không idempotent, dữ liệu có thể bị nhân đôi hoặc ghi đè sai.

Đồng bộ offline-first nên lưu **pending + revision/mutation ID** bền vững trong Room, sử dụng **WorkManager** để retry có constraints và chỉ clear pending khi server ACK đúng revision. Mục tiêu này nằm ngoài contract của ba hằng trả về `onStartCommand`.

## 7. Ranh giới quan trọng: callback trên main thread, code nghiệp vụ không tự an toàn

Cho dù service được started hay bound, **Service không phải thread**. Với service trong cùng process và Binder local:

- `onCreate()`, `onStartCommand()`, `onBind()`, `onDestroy()` được gọi theo các quy tắc lifecycle trên main thread.
- Các lệnh client gọi trực tiếp qua **LocalBinder** được thực thi trên **thread của caller**, không được Android tự chuyển sang IO dispatcher.
- Nếu client chạy `service.fetchEntireDatabase()` từ callback của nút bấm, main thread vẫn bị block.
- Công việc I/O nên được giao cho coroutine/dispatcher thích hợp, ví dụ repository + `Dispatchers.IO` khi cần, và scope có quyền sở hữu rõ ràng.
- Có thể có **nhiều client**; chia sẻ state phải có quy tắc thread-safety/cancellation nếu API hỗ trợ gọi concurrent.
- Service bị hủy hoặc process chết khiến những reference Binder/Service cũ không còn đáng tin; client phải xử lý disconnect và sẵn sàng bind lại.

**Một nguyên tắc kiểm tra:** nếu bỏ chữ “Service” khỏi tên class mà logic vẫn block main thread thì thêm service **không** sửa được lỗi ANR.

Bài tiếp sẽ sử dụng `StateFlow` để đưa trạng thái từ local bound service lên Compose, nhưng **không** coi Flow/Binder là chỗ lưu dữ liệu nghiệp vụ cần tồn tại sau process death.


## 8. Bound service: client cần kết nối để gọi phương thức và quan sát trạng thái

Với **bound-only service**, Android tạo kết nối qua `bindService()`. Service trả một `IBinder` để client giao tiếp. Một use case dễ nhìn là **engine đếm sự kiện mô phỏng** (có thể thay bằng engine phát audio được thiết kế đúng trong dự án thật).

### 8.1. LocalBinder trong cùng process

~~~kotlin
import android.app.Service
import android.content.Intent
import android.os.Binder
import android.os.IBinder
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class CounterBoundService : Service() {

    private val _count = MutableStateFlow(0)
    val count: StateFlow<Int> = _count.asStateFlow()

    private val binder = LocalBinder()

    inner class LocalBinder : Binder() {
        fun getService(): CounterBoundService =
            this@CounterBoundService
    }

    override fun onBind(intent: Intent?): IBinder = binder

    fun increment() {
        _count.update { current -> current + 1 }
    }
}
~~~

**Ý nghĩa:**

- `LocalBinder` trả reference trực tiếp tới **cùng instance `CounterBoundService`**.
- Client có thể gọi `increment()` hoặc collect `count` qua `StateFlow`.
- `StateFlow` chỉ chứa trạng thái **trong RAM**, khởi tạo lại bằng 0 khi instance mới được tạo.
- `onBind()` **không** trả một database, coroutine scope hay “một thread nền” mặc định.
- Đây là giao diện **local Binder cùng process**. Nếu app khai báo service ở process khác hoặc bên thứ ba bind qua IPC, **không được cast trực tiếp** sang `CounterBoundService.LocalBinder`.

Một service có thể xử lý nhiều client cùng lúc; `count` thuộc **instance service**, nên client A và B đều có thể nhìn thấy cùng con số.

### 8.2. Manifest cho service nội bộ

Trong `<application>`:

~~~xml
<service
    android:name=".CounterBoundService"
    android:exported="false" />
~~~

Không cần `intent-filter` công khai khi chỉ dùng explicit intent từ Activity của chính app. `android:exported="false"` giúp ngăn ứng dụng khác trực tiếp dùng service. Nếu API được mở cho ứng dụng khác, phải có giao thức IPC/permission và kiểm soát input riêng, không copy cấu hình nội bộ.

### 8.3. Vì sao LocalBinder phù hợp với màn hình tương tác?

Một màn cần:

- Điều khiển một engine có state đang sống khi client cần nó.
- Nhận trạng thái hiện tại nhanh (ví dụ tiến độ, số đếm hoặc audio controls).
- Không phải qua broadcast để trả một kết quả cho mỗi lệnh.
- Có thể unbind ngay khi màn không còn cần tương tác.

LocalBinder là giao diện trực tiếp để làm điều đó **trong cùng process**. Nhưng nếu app chỉ cần đọc note qua Room/Flow, bạn thường **không cần tự tạo một bound service**; repository và ViewModel đủ để trình bày dữ liệu.

## 9. Client bind trong Activity theo onStart/onStop, Compose chỉ render state

### 9.1. ServiceConnection không đồng bộ với lệnh bind

Hai bước khác nhau:

~~~text
onStart()
    -> bindService(...)
       (trả về Boolean đã chấp nhận yêu cầu bind)

sau đó, khi kết nối sẵn sàng:
    -> onServiceConnected(ComponentName, IBinder)
       -> cast LocalBinder
       -> lấy service instance
       -> bắt đầu collect StateFlow
~~~

**Không** viết `val service = bindService(...)`. Hàm `bindService` không trả instance Service.

### 9.2. Một Activity dùng Compose và ServiceConnection

~~~kotlin
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.os.Bundle
import android.os.IBinder
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch

class CounterActivity : ComponentActivity() {

    private val displayedCount = MutableStateFlow<Int?>(null)

    // Ref chỉ có ý nghĩa khi kết nối còn sống.
    private var counterService: CounterBoundService? = null
    private var isBound = false
    private var collectJob: Job? = null

    private val connection = object : ServiceConnection {

        override fun onServiceConnected(
            name: ComponentName,
            binder: IBinder
        ) {
            if (!isBound) return

            val local = binder as? CounterBoundService.LocalBinder
                ?: return

            val service = local.getService()
            counterService = service

            collectJob?.cancel()
            collectJob = lifecycleScope.launch {
                service.count.collect { value ->
                    displayedCount.value = value
                }
            }
        }

        override fun onServiceDisconnected(
            name: ComponentName
        ) {
            // Thường là mất kết nối bất thường.
            // Normal unbind không nhất thiết gọi callback này.
            collectJob?.cancel()
            collectJob = null
            counterService = null
            displayedCount.value = null
            // isBound vẫn true vì yêu cầu binding chưa được
            // client hủy; hệ thống có thể tự khôi phục connection.
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            val number by displayedCount
                .collectAsStateWithLifecycle()

            Column {
                Text(
                    "Số sự kiện: " +
                        (number?.toString() ?: "Đang kết nối")
                )
                Button(
                    enabled = number != null,
                    onClick = { counterService?.increment() }
                ) {
                    Text("Tăng số đếm")
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()

        isBound = bindService(
            Intent(this, CounterBoundService::class.java),
            connection,
            Context.BIND_AUTO_CREATE
        )

        if (!isBound) {
            displayedCount.value = null
        }
    }

    override fun onStop() {
        // Chủ động dọn reference, không đợi onServiceDisconnected.
        collectJob?.cancel()
        collectJob = null
        counterService = null
        displayedCount.value = null

        if (isBound) {
            unbindService(connection)
            isBound = false
        }

        super.onStop()
    }
}
~~~

**Đây là ví dụ Activity-centric** để tách rõ lifecycle binding khỏi Compose. Với ứng dụng nhiều màn sử dụng Navigation/Compose, scope binding có thể cần gắn với **màn cụ thể hoặc thành phần quản lý engine** thay vì cả Activity, nhưng nguyên tắc không đổi: **mỗi successful bind phải có unbind cân xứng**, kết nối phải được hủy khi không còn cần, và state phải được dọn.

### 9.3. Các điểm quan trọng của ví dụ

- `bindService` gọi ở `onStart()` vì màn cần tương tác khi **đang hiển thị**.
- `unbindService` gọi ở `onStop()`, không giữ binder sau khi người dùng chuyển sang app khác.
- `onServiceConnected()` có thể đến **sau** câu lệnh bind, nên nút được vô hiệu hóa khi chưa có state.
- `collectJob.cancel()` ngăn coroutine cũ tiếp tục collect một instance đã mất kết nối.
- `onServiceDisconnected()` xử lý mất kết nối bất thường, không thay `onStop()`.
- `StateFlow` được dùng như **snapshot UI**. Compose gọi `collectAsStateWithLifecycle()` để render an toàn theo vòng đời.
- `counterService` là reference tạm thời thuộc client/Activity, **không** lưu vào singleton/global hoặc `SavedStateHandle`.
- Nếu có logic dài và quan trọng, chuyển nó ra một repository/use-case được inject, không chạy trong `increment()` trên main thread.
- Trong ví dụ này, khi Activity stop và không có client khác, `CounterBoundService` có thể bị hủy; khi trở lại và bind service mới, số đếm có thể **về 0**. Đó là hậu quả chủ ý của **bound-only, in-memory state**, không phải lỗi của Compose.

**Lưu ý kỹ thuật:** Ví dụ dùng LocalBinder nên chỉ hợp lệ khi Service và Activity ở cùng process. Nếu cần hỗ trợ multi-process hoặc service do ứng dụng khác cung cấp, phải thay bằng giao thức IPC thật.

### 9.4. Tại sao không bind trực tiếp ở thân Composable?

Đây là mẫu sai:

~~~kotlin
@Composable
fun CounterScreenBad(context: Context) {
    // SAI: mỗi recomposition có thể bind thêm.
    context.bindService(
        Intent(context, CounterBoundService::class.java),
        someConnection,
        Context.BIND_AUTO_CREATE
    )
}
~~~

Compose có thể recomposition nhiều lần, nên side effect trong thân Composable có thể **bind lặp** và không có unbind tương ứng. Trong dự án Compose thuần, nếu bạn thật sự cần bind theo lifecycle của destination, hãy dùng effect/lifecycle observer được quản lý đúng và cleanup theo mỗi lần bind; đơn giản hơn thường là để owner như Activity/service-controller quản lý kết nối, rồi truyền `StateFlow` qua ViewModel/bridge cho composable.

**Đừng dùng `remember { service }` để biến Binder thành dữ liệu bền vững.** `remember` không cứu một service instance sau process death, cũng không thay phép unbind.

## 10. Nhiều client: vẫn một Service instance, không phải một instance cho mỗi người dùng

Giả sử cả màn **Bài giảng** và một bảng điều khiển media trong Activity khác cùng bind `CounterBoundService`:

~~~text
T0  Client A bind với BIND_AUTO_CREATE
    onCreate + onBind được gọi; A nhận Binder.

T1  Client B bind khi service đang tồn tại
    B nhận Binder tương ứng; không nhất thiết gọi onBind lần nữa.

T2  Client A unbind
    Service vẫn tồn tại vì B còn bind.

T3  Client B unbind
    Nếu service không được started, không còn clients:
    onUnbind -> onDestroy (vòng đời thông thường).
~~~

Không nên giả định `onBind()` luôn chạy **một lần cho mỗi client**. Android có thể cache Binder và trao cùng kết nối cho các clients. Nếu bạn muốn theo dõi client A/B cụ thể, cần giao thức request/registration phù hợp, không chỉ tăng counter trong `onBind`.

### 10.1. onUnbind và onRebind

- `onUnbind(intent)` được gọi khi tất cả clients đã ngắt kết nối. Theo mặc định có thể trả false.
- Nếu bạn trả `true` từ `onUnbind()` **và instance vẫn còn tồn tại** (ví dụ vì service cũng đang started), lần bind sau có thể gọi `onRebind(intent)` thay vì `onBind(intent)`.
- `onRebind` không tạo ra một instance mới và **không trả Binder**. Android vẫn dùng interface Binder phù hợp của service.
- Với bound-only service bị hủy sau last unbind, một lần bind mới cần tạo instance mới; bạn không nên dựa vào `onRebind()` để phục hồi dữ liệu đã mất.

Ví dụ callback để log (không dùng làm persistence):

~~~kotlin
override fun onUnbind(intent: Intent?): Boolean {
    Log.d("HybridService", "Không còn client bound")
    return true
}

override fun onRebind(intent: Intent?) {
    super.onRebind(intent)
    Log.d("HybridService", "Có client bind trở lại")
}
~~~

Cặp callback này hữu ích khi **service vừa started vừa bound** và còn sống sau khi clients rời đi.

### 10.2. Bảng trách nhiệm của clients

| Hoạt động | Client A | Client B | Service |
| --- | --- | --- | --- |
| Bind | Lưu `ServiceConnection` và trạng thái binding | Lưu connection riêng | Trả Binder/interface |
| Gửi lệnh | Chỉ khi connected | Chỉ khi connected | Kiểm tra input/threading |
| Rời màn | Gọi `unbindService(A)` | Không bị ảnh hưởng | Sống nếu B còn bind |
| App B rời màn | Không liên quan | Gọi `unbindService(B)` | Hủy nếu không còn started state |
| Process chết | Reference cũ không còn hợp lệ | Reference cũ không còn hợp lệ | Có thể mất in-memory state |

**Không coi số client bound bằng số bản sao engine.** Nếu hai client cùng gửi lệnh, cần xác định lệnh nào có quyền thay state và chính sách serialize/merge.

## 11. Hybrid service: vừa started vừa bound

Đây là điểm dễ sai nhất. Một instance Service có thể:

1. Nhận `startService()` để **duy trì hoạt động** độc lập với sự hiện diện của màn hình điều khiển.
2. Nhận `bindService()` để Activity **gửi lệnh và quan sát** khi đang hiển thị.

Bối cảnh điển hình là một **engine phát audio** được triển khai đúng với Android media APIs và foreground service policy. Nếu audio đang phát và người dùng rời màn, audio có thể cần tiếp tục; khi người dùng quay lại, UI bind để điều khiển. Với sản phẩm thật, **Media3/MediaSessionService** thường phù hợp hơn một Service tự chế vì có nhiều chính sách hệ thống và media control.

### 11.1. State model hai điều kiện tồn tại

Để dễ hiểu, ký hiệu:

- **S = 1:** instance vẫn ở trạng thái started (chưa stop).
- **B:** số clients bound hiện có.

Quy tắc logic:

~~~text
Service còn cần sống khi: (S == 1) HOẶC (B > 0)

Service đủ điều kiện hủy do không còn sử dụng khi:
    (S == 0) VÀ (B == 0)
~~~

Đây là **mô hình vòng đời bình thường**, không phải bảo đảm Android không bao giờ kill process vì thiếu bộ nhớ/hạn chế hệ thống.

### 11.2. Một timeline hybrid cụ thể

| Mốc | S | B | Sự kiện | Service còn sống? |
| --- | ---: | ---: | --- | --- |
| T0 | 0 | 0 | Chưa có service | Không |
| T1 | 1 | 0 | `startService()` | Có |
| T2 | 1 | 1 | Activity A bind | Có |
| T3 | 1 | 2 | Client B bind | Có |
| T4 | 0 | 2 | Service gọi `stopSelf()` | **Có**, vì B=2 |
| T5 | 0 | 1 | Activity A unbind | **Có**, vì B=1 |
| T6 | 0 | 0 | Client B unbind | Có thể hủy → `onDestroy()` |

**Kết luận T4:** `stopSelf()` chỉ kết thúc trạng thái **started**; nó không ép hủy service đang được bind. **Kết luận T6:** khi cả started state và bindings đều không còn, instance mới đủ điều kiện hủy.

### 11.3. Timeline ngược: unbind hết nhưng chưa stop

~~~text
T0 startService() -> S=1
T1 bind A -> S=1, B=1
T2 unbind A -> S=1, B=0

Kết quả: service VẪN còn trạng thái started.
Muốn kết thúc started state: stopSelf() hoặc stopService().
~~~

Nếu developer cho rằng unbind cuối **luôn dừng service**, hybrid service có thể giữ tài nguyên không cần thiết rất lâu. Ngược lại, nếu nghĩ `stopSelf()` luôn hủy service ngay, họ có thể giải phóng state trong khi client khác vẫn cần binder.

### 11.4. Lỗi của cách đếm start/stop sai

~~~text
startService(A)
startService(B)
stopService(serviceIntent)
~~~

**Một lần stop có thể dừng trạng thái started**, mặc dù đã có hai lần start. Hệ thống **không** giữ reference count kiểu “phải stop hai lần”. Nếu mỗi lệnh là công việc riêng, bạn cần **job queue/counter/IDs** ở logic nghiệp vụ, không dựa vào số lần start.

## 12. Bound service và IPC: LocalBinder không dùng cho mọi process

### 12.1. Ba cách cung cấp interface

| Phương án | Kết nối | Khi nào chọn? |
| --- | --- | --- |
| `Binder` local | Client/service **cùng process**, gọi method trực tiếp | App nội bộ, local engine đơn giản |
| `Messenger` | Giao tiếp bằng message qua Binder IPC | Cross-process protocol tuần tự, đơn giản |
| **AIDL** | Contract IPC typed method calls | Cross-process phức tạp, nhiều client và yêu cầu đồng thời |
| Room/Repository/Flow | **Không cần bindService**; quan sát nguồn dữ liệu cục bộ | Màn list/detail ghi chú trong app học tập |

`LocalBinder` trong mục 8 **không serialize/marshal object qua process**. Nếu bạn khai báo:

~~~xml
<service
    android:name=".CounterBoundService"
    android:process=":remote"
    android:exported="false" />
~~~

thì reference `CounterBoundService` trực tiếp trong Activity **không phải** giao thức IPC hợp lệ. Thay vì cố cast Binder, hãy thiết kế `Messenger` hoặc `AIDL`, hoặc bỏ process riêng nếu không cần.

### 12.2. exported và permission

- `android:exported="false"` nên là mặc định cho service chỉ dùng trong cùng app.
- Nếu cần cho app khác bind, `exported=true` là thay đổi **ranh giới tin cậy**, cần permission bảo vệ (nếu phù hợp), kiểm tra calling UID/identity, validate input và kiểm soát dữ liệu trả về.
- Không tin `Intent extras` từ bên ngoài chỉ vì chúng được đọc trong `onStartCommand`.
- Nếu client khác có thể gửi lệnh xóa ghi chú, đọc token hoặc xuất dữ liệu, đó là **API nhạy cảm**, không phải chỉ là vấn đề lifecycle.
- Để chia sẻ dữ liệu học tập, nhiều trường hợp một **ContentProvider** có quyền được thiết kế đúng phù hợp hơn một service tùy ý.

### 12.3. Khả năng bị kill và Binder death

Ngay cả bound service không sống mãi. System có thể kill process. Với IPC ngoài process, client phải xử lý Binder death/disconnect; với local Binder, process chết thường đồng nghĩa Activity cùng process cũng chết. Không giữ một `IBinder` cũ như singleton lâu dài và nghĩ nó vẫn hợp lệ sau tái tạo tiến trình.

`onServiceDisconnected` không phải callback dành cho **normal unbind**, nên code phải dọn reference ở nơi chính mình gọi `unbindService`. Với cross-process, cần kiểm tra `onBindingDied`/`onNullBinding` nếu contract và API level liên quan.

## 13. Compose + ViewModel + Room: lựa chọn nguồn sự thật phù hợp

### 13.1. Service state không tự trở thành UI state bền vững

Ví dụ `CounterBoundService.count` chỉ là state tạm của engine. Khi Activity mất kết nối, UI có thể hiện “Đang kết nối”. Với note người học đã lưu, lại cần một chính sách khác:

~~~mermaid
flowchart LR
    UI["Compose"] --> VM["ViewModel"]
    VM --> Repo["Repository"]
    Repo --> DB["Room + Flow"]
    Repo --> API["Network API"]

    Owner["Activity/lifecycle owner"] --> Binding["ServiceConnection"]
    Binding --> Engine["Bound-only local service"]
    Engine --> Bridge["StateFlow tạm thời"]
    Bridge --> UI

    Scheduler["WorkManager"] --> Repo
~~~

- **Room** là nguồn sự thật cho note đã commit và trạng thái `pendingSync`.
- **Bound service** cung cấp engine/tương tác khi client cần, không phải database thay thế.
- **ViewModel** quản lý UI state của màn và gọi repository cho nghiệp vụ; nó không cần giữ reference Binder lâu dài để “cứu” service.
- **WorkManager** xử lý đồng bộ bền vững theo constraints, không cần UI bind.
- **Compose** quan sát state qua `collectAsStateWithLifecycle()`; không được bind hoặc startService vô điều kiện trong thân composable.

### 13.2. Trường hợp nên loại bỏ Service khỏi thiết kế

Nếu người học nhấn **“Lưu ghi chú”**:

~~~text
Compose Button -> ViewModel.save()
 -> Repository.transaction Room
 -> pendingSync=true + mutation ID
 -> WorkManager enqueue
 -> Room Flow -> Compose hiển thị "Đã lưu trên thiết bị"
~~~

**Không cần** tạo `NoteSyncStartedService` hoặc `NoteSyncBoundService` chỉ để chuyển dữ liệu từ ViewModel sang API. Dữ liệu Room bảo vệ khỏi mất trạng thái trong RAM; WorkManager là công cụ đúng hơn khi cần retry theo constraints và có thể chạy sau khi process tái tạo.

Nếu người dùng **đang nghe audio bài giảng** và cần tiếp tục nghe khi rời app, lại là một use case khác: engine/media session có vòng đời riêng, có thể dùng một service theo đúng Android foreground/media rules và binder/session interface cho điều khiển. **Không suy từ một use case này áp sang mọi tác vụ nền.**


## 14. Chọn started, bound, hybrid, foreground service hay WorkManager?

Câu hỏi không phải “làm cái gì đó nền thì chọn Service”, mà là **ai cần kết quả, mức độ tương tác và yêu cầu hoàn thành**.

| Nhu cầu trong app học tập | Hướng ưu tiên | Lý do |
| --- | --- | --- |
| UI đang mở cần đọc note hiện tại từ Room | `ViewModel + Repository + Room Flow` | Không cần client–service Binder |
| Người học lưu note offline, phải upload lại khi mạng có | **WorkManager + Room pending/outbox** | Công việc bền vững, constraints/retry, không phụ thuộc Activity |
| Người học bấm mô phỏng ngắn khi app đang hiển thị | Coroutine thuộc lifecycle hoặc started Service khi **thật sự cần** lifecycle riêng | Công việc ngắn; không tự tuyên bố cần FGS |
| Màn hình cần liên tục ra lệnh tới một engine nội bộ | **Bound service** nếu engine cần lifecycle Service | Tương tác hai chiều qua Binder |
| Audio bài giảng phải tiếp tục khi rời màn | **Media3/MediaSessionService**, có thể ở trạng thái started + bound/FGS khi hợp lệ | Playback liên tục và media controls là API chuyên dụng |
| Upload dữ liệu lớn trực tiếp do người dùng yêu cầu | Đánh giá **user-initiated data transfer jobs** hoặc cơ chế nền phù hợp | Chính sách Android có API chuyên biệt và giới hạn FGS |
| Task trì hoãn để tiết kiệm pin, có điều kiện mạng | **WorkManager** | Hệ thống điều phối thời điểm chạy |
| Một broadcast báo có thay đổi | Receiver xử lý ngắn, có thể enqueue WorkManager | Không biến `onReceive()` thành task dài |
| App bên ngoài cần gọi chức năng IPC | Exported bound service với **Messenger/AIDL và quyền** nếu thật sự phù hợp | Hợp đồng IPC/authorization riêng |
| Cập nhật UI mỗi giây khi màn còn mở | Coroutine/timer có lifecycle trong ViewModel hoặc composable effect | Không tạo service nếu không có vòng đời riêng |

**Câu hỏi quyết định:**

1. Có cần chạy khi **không có client UI** không? Nếu không, cân nhắc coroutine/lifecycle hoặc bound-only.
2. Có cần **giao diện gọi method liên tục từ client** không? Nếu có, bound service hoặc MediaSession interface phù hợp.
3. Có cần **bền vững, retry sau process death, constraints** không? Nếu có, WorkManager/Room thay vì trông cậy started Service trong RAM.
4. Có cần người dùng **nhận biết tác vụ tức thời đang tiếp diễn** không? Xem FGS và các API chuyên biệt, đồng thời kiểm tra quy định platform/Play.
5. Có thể thay Service bằng API chuẩn cho media, Bluetooth, download, sync không? Nên ưu tiên công cụ chuyên dụng.

## 15. Foreground service trên Android hiện đại: không phải phép miễn mọi hạn chế

**Foreground service (FGS)** là service thực hiện tác vụ người dùng cần nhận biết ngay, thường đi kèm **notification** và type phù hợp. Nó có thể được khởi tạo qua API start foreground service và cũng có thể cung cấp Binder cho client, nhưng “foreground” không phải một loại đối lập với “bound”.

### 15.1. Giới hạn nền tảng cần nắm

| Phiên bản/target liên quan | Điều quan trọng |
| --- | --- |
| Android 8.0/API 26 trở lên với target phù hợp | Background service execution bị hạn chế; không tùy tiện gọi `startService()` khi app ở background |
| Android 12/API 31 trở lên với target phù hợp | Nhiều trường hợp **không được** start FGS khi app đang background; chỉ có một số ngoại lệ theo platform |
| Android 14/API 34 trở lên với target phù hợp | FGS phải khai báo **type** và permission tương ứng trong manifest; có thể có runtime permission/điều kiện đặc thù |
| Android 14+ với camera/location/microphone | **While-in-use permissions** giới hạn khả năng tạo FGS từ background; có thể ném `SecurityException` khi không đủ điều kiện |
| Android 15/API 35+ với target phù hợp | FGS `dataSync` và `mediaProcessing` có **giới hạn thời gian tích lũy**, thường được tài liệu mô tả là **6 giờ trong 24 giờ** khi app ở background và có callback timeout |
| Các Android/Play phiên bản tiếp theo | Chính sách có thể thay đổi, cần kiểm tra target SDK, loại tác vụ và tài liệu chính thức trước phát hành |

**Không** suy rằng `startForegroundService()` luôn hợp lệ khi app đã nằm background. Nếu hệ thống từ chối, có thể gặp `ForegroundServiceStartNotAllowedException`; thiếu permission/type có thể tạo lỗi khác. Thiết kế phải có đường xử lý/alternative phù hợp.

### 15.2. Ví dụ khai báo type cho audio playback

Đoạn minh họa trong manifest, **không** phải một player đầy đủ:

~~~xml
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />

<application ...>
    <service
        android:name=".LessonPlaybackService"
        android:exported="false"
        android:foregroundServiceType="mediaPlayback" />
</application>
~~~

Để code hoạt động thật, cần:

- Một implementation `LessonPlaybackService` phù hợp, lý tưởng dựa vào **Media3** nếu sản phẩm phát media.
- Tạo **notification channel** khi API yêu cầu và notification hợp lệ, có icon/title thích hợp.
- Khi gọi `startForegroundService()`, service phải **promote lên foreground nhanh** bằng `startForeground()` hoặc `ServiceCompat.startForeground()` theo hướng dẫn Android; không chờ upload/network lâu rồi mới hiển thị notification.
- Đáp ứng loại FGS và các permission/runtime prerequisites tương ứng; `mediaPlayback` khác `dataSync` hay `microphone`.
- Xử lý stop, notification, audio focus và media session đúng lifecycle.

Android 14+ có các ràng buộc FGS type riêng. **Đừng đổi type thành `dataSync` chỉ vì “nó dễ được chạy”**; loại và permission phải phản ánh nghiệp vụ, còn chính sách Google Play cũng xét use case được khai báo.

### 15.3. Foreground service không tự bảo đảm hoàn thành khi process chết

FGS có ưu tiên cao hơn service thường trong nhiều trạng thái hệ thống, nhưng vẫn có thể bị hủy hoặc gặp giới hạn runtime. Không lưu mutation đang gửi **chỉ trong field của service**. Với dữ liệu học tập, bản cần đồng bộ vẫn phải ở Room/outbox và được ACK theo version, dù tác vụ được hỗ trợ bởi một Worker foreground hoặc API chuyển dữ liệu.

### 15.4. Vì sao không khởi chạy foreground service từ màn Compose để đồng bộ mỗi khi có ghi chú?

Một hành vi người học “lưu note” cần:

~~~text
UI -> ViewModel -> Room.commit(pending=true)
   -> WorkManager enqueue with network constraint
   -> server ACK đúng revision
   -> Room conditional update
~~~

Không cần bật notification FGS chỉ để sync một ghi chú ngắn. Làm vậy có thể tốn pin, gây nhiễu UX, chịu background launch restrictions và bị xem là dùng loại FGS không phù hợp.

## 16. BroadcastReceiver là thành phần nhận sự kiện, không phải started/bound Service

Tên chương là **Service và receiver** nên cần phân biệt:

| Thành phần | API khởi tạo/chạy | Đặc tính vòng đời |
| --- | --- | --- |
| Started Service | `startService()` → `onStartCommand()` | Hoạt động theo trạng thái started đến khi stop/system policy |
| Bound Service | `bindService()` → `onBind()/IBinder` | Tồn tại theo kết nối clients, trừ khi cũng started |
| BroadcastReceiver | Broadcast event → `onReceive()` | Callback ngắn, không dùng làm long-running task |
| WorkManager Worker | `enqueue()` theo constraints | Tác vụ được WorkManager lưu/điều phối, không phải Service do app tự bind |

### 16.1. Không chạy upload dài trực tiếp trong onReceive

~~~kotlin
// CỐ TÌNH SAI:
override fun onReceive(
    context: Context,
    intent: Intent
) {
    Thread.sleep(20_000)
    // Gọi API và chờ download/upload đồng bộ.
}
~~~

`onReceive()` cần kết thúc nhanh và thường chạy trên main thread. Giữ callback lâu có thể dẫn tới ANR hoặc tiến trình bị hệ thống xử lý. `goAsync()` cho phép kết thúc phần callback sau khi giao việc ngắn trong thời hạn áp dụng, **không** biến receiver thành một background job không giới hạn.

### 16.2. Receiver nên giao việc cần retry cho WorkManager

Ví dụ **một receiver nội bộ riêng của ứng dụng** chỉ yêu cầu kiểm tra các note pending:

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.work.Constraints
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

class PendingSyncTriggerReceiver : BroadcastReceiver() {

    override fun onReceive(
        context: Context,
        intent: Intent
    ) {
        if (intent.action != ACTION_CHECK_PENDING) return

        val work = OneTimeWorkRequestBuilder<PendingNotesWorker>()
            .setConstraints(
                Constraints.Builder()
                    .setRequiredNetworkType(NetworkType.CONNECTED)
                    .build()
            )
            .build()

        WorkManager.getInstance(context).enqueueUniqueWork(
            "pending-notes-reconcile",
            ExistingWorkPolicy.KEEP,
            work
        )
    }

    companion object {
        const val ACTION_CHECK_PENDING =
            "example.action.CHECK_PENDING"
    }
}
~~~

**Đây là snippet minh họa:** `PendingNotesWorker` cần được định nghĩa trong ứng dụng thật; project phải thêm dependency WorkManager. Nếu định khai báo receiver trong manifest, cần chọn `android:exported=false` cho receiver nội bộ, xác định intent/action và các hạn chế nhận broadcast theo API/target SDK.

**Không phải app nào cũng cần receiver riêng:** với nút Lưu, Repository có thể trực tiếp enqueue WorkManager; WorkManager đã quản lý các cơ chế hệ thống để điều phối lại work của nó. Không viết thêm `BOOT_COMPLETED` receiver chỉ để lặp chức năng WorkManager nếu không có lý do cụ thể.

### 16.3. Không bindService từ BroadcastReceiver

Android định nghĩa receivers là thành phần ngắn hạn, không phải một client có vòng đời binding liên tục. `BroadcastReceiver` **không phải nơi thích hợp/được hỗ trợ để giữ bindService()**. Nếu một receiver cần khởi phát công việc bền vững, enqueue WorkManager/job theo restrictions và trả về nhanh.

Một receiver **cũng không làm cho startService() hợp lệ trong mọi tình huống nền**: Android background execution/FGS restrictions vẫn áp dụng, kể cả khi sự kiện bắt đầu từ một broadcast.

## 17. Những lỗi thiết kế dễ xảy ra

| Lỗi | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| Coi Service là thread nền | Lifecycle callback có thể ở main thread | Dùng coroutine/dispatcher thích hợp |
| Coi started service là WorkManager bền vững | Process death làm mất state RAM | Room/outbox + WorkManager |
| Bắt đầu service mỗi lần recomposition | Side effect lặp, khó dừng | ViewModel/event hoặc lifecycle-aware effect |
| Bind mỗi lần recomposition | Rò connection | Bind/unbind với owner rõ ràng |
| Quên `stopSelf()` của started-only | Service sống không cần thiết | Stop khi job hoàn tất |
| Quên `unbindService()` | Client giữ connection/tài nguyên | Unbind cân xứng ở lifecycle |
| Coi `onServiceDisconnected` là callback của normal unbind | Reference/collect job có thể còn | Chủ động cleanup khi unbind |
| Đếm mỗi start là một reference | Một stop có thể dừng trạng thái started | Quản lý job queue độc lập |
| `stopSelf()` sau lệnh cũ khi có lệnh mới | Có thể stop giữa các yêu cầu | `stopSelfResult(startId)` + bảo đảm thứ tự công việc |
| Trả `START_STICKY` để “chống kill” | Không cam kết restart/tự lưu payload | Dữ liệu bền vững + WorkManager |
| Coi LocalBinder là IPC multi-process | Direct instance cast không hoạt động qua process | Messenger/AIDL |
| Dùng bound-only cho media đang phát sau UI rời đi | Last unbind có thể destroy engine | Media3/MediaSessionService + lifecycle phù hợp |
| Coi stopSelf là hủy mọi binding | Client còn bound, instance có thể sống | Theo dõi cả started và bound |
| Coi unbind hết là stop started | Started state vẫn tồn tại | Stop started riêng |
| Bật FGS cho mọi nhiệm vụ nền | Chịu restrictions và policy không phù hợp | API phù hợp, WorkManager nếu deferred |
| Chạy network lâu trong receiver | ANR/hết thời gian callback | Enqueue WorkManager |
| Export service nội bộ | Mở bề mặt IPC không cần thiết | `android:exported=false` |
| Truyền token qua Intent công khai | Có thể lộ secrets nếu IPC không bảo vệ | Lấy session từ tầng xác thực an toàn |
| Thực hiện I/O qua LocalBinder trên main | UI có thể bị block | Suspending repository/IO dispatcher |
| Cho rằng service kill thì Room cũng mất | Nhầm volatile với durable state | Room là nguồn dữ liệu bền vững |

**Dấu hiệu cần sửa kiến trúc:** Một service chứa HTTP client, truy vấn Room, navigation, toàn bộ UI state và WorkManager logic chung một class; có nhiều Boolean `isStarted`/`isBound` tự quản không rõ; Activity không unbind khi cấu hình thay đổi; hoặc app không còn gửi ghi chú sau restart chỉ vì Worker đang chạy trước đó bị kill.


## 18. Kiểm thử: chứng minh vòng đời và dữ liệu thay vì chờ một số giây

Các bài test cần tách hai câu hỏi:

1. **Lifecycle test:** hệ thống gọi/bind/stop/unbind service theo contract ra sao?
2. **Domain test:** dữ liệu, engine và công việc thực tế có được xử lý đúng không?

Kiểm tra state bằng `ServiceTestRule`, fake interfaces, hoặc instrumentation theo event. Không dựa vào `Thread.sleep(1000)` để suy luận service đã chạy hay đã bị hủy.

### 18.1. ServiceTestRule phù hợp với bound service

Artifact `androidx.test:rules` có `ServiceTestRule`, hỗ trợ `bindService()` trong test và bảo đảm kết nối sẵn sàng trước khi trả Binder.

Một instrumentation test cho `CounterBoundService` ở mục 8:

~~~kotlin
import android.content.Context
import android.content.Intent
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.rule.ServiceTestRule
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class CounterBoundServiceTest {

    @get:Rule
    val serviceRule = ServiceTestRule()

    @Test
    fun clientCanCallLocalBinderAndObserveState() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val binder = serviceRule.bindService(
            Intent(context, CounterBoundService::class.java)
        )

        val service = (
            binder as CounterBoundService.LocalBinder
        ).getService()

        assertEquals(0, service.count.value)
        service.increment()
        assertEquals(1, service.count.value)
    }
}
~~~

**Đoạn test trên xác minh:**

- Test có thể tạo **bound-only service** qua `bindService`.
- `IBinder` nhận được đúng type nội bộ.
- Gọi method local làm state thay đổi theo expected result.
- `ServiceTestRule` quản lý cleanup test binding sau ca test.

Đây không phải test chạy trên JVM thuần không có Android runtime. Nó cần AndroidX Test, WorkManager/Room không liên quan trực tiếp tới phép kiểm tra này.

### 18.2. ServiceTestRule.startService có một giới hạn dễ bỏ sót

Theo tài liệu AndroidX Test, `ServiceTestRule.startService(intent)` còn cố **bind** để chờ service connected. Vì vậy **không dùng nó một cách máy móc** với `DemoStartedService` ở mục 5, nơi `onBind()` trả `null`; test có thể timeout dù logic started hợp lệ.

Với started-only service có `onBind=null`:

- Dùng instrumentation với `Context.startService()` trong điều kiện nền tảng cho phép.
- Quan sát lifecycle/result bằng event/metric được thiết kế cho test, hoặc tách processor thành class có thể unit test độc lập.
- Dọn test bằng `stopService()` và tránh để service tồn tại giữa hai ca.
- Kiểm tra `onStartCommand` với nhiều lệnh và thứ tự hoàn tất; không chỉ assert “không throw exception”.

Nếu cần test hybrid có Binder, `ServiceTestRule.startService` có thể phù hợp hơn, nhưng vẫn phải xác minh **started state còn sống sau unbind**, không coi rule tự chứng minh điều đó.

### 18.3. Test vòng đời của Activity/Compose khi bind

Các ca nên có:

| Test | Bước | Kỳ vọng |
| --- | --- | --- |
| **B1** | Mở Activity lần đầu | `bindService` được yêu cầu, nhận Binder, UI nhận state |
| **B2** | Nhấn “Tăng số đếm” sau connected | Counter tăng đúng một đơn vị |
| **B3** | Đưa Activity tới STOP | `unbindService` được gọi, ref/job collect được dọn |
| **B4** | Quay lại Activity và bind lại | UI nhận service đang tồn tại hoặc instance mới hợp lệ; không dùng binder stale |
| **B5** | Xoay màn hình làm Activity recreate | Activity cũ unbind, Activity mới bind; không rò reference Activity |
| **B6** | Service bất ngờ disconnect | UI hiện trạng thái chưa kết nối, không gọi method trên binder cũ |
| **B7** | Hai clients cùng bind | A unbind không hủy service khi B vẫn bound |
| **B8** | Client cuối unbind, service không started | Service có thể bị destroy; state RAM mất |
| **B9** | Service started + A bound, rồi A unbind | Service tiếp tục do started state |
| **B10** | Service stopSelf khi B vẫn bound | Service còn phục vụ B tới khi B unbind |

**Quan trọng:** Test thực tế phải quan sát event/lifecycle rõ ràng thay vì chỉ assert log xuất hiện. Nếu test cần chắc chắn callback đã được gọi, dùng một test observer/channel hoặc framework kiểm thử lifecycle có điều kiện chờ; không dùng timeout cố định như “service phải sống đúng 3 giây”.

### 18.4. Test nền tảng và giới hạn hiện đại

Những bài integration/device test nên gồm:

- Gọi `startService` khi Activity hiển thị: lệnh hợp lệ được xử lý và service tự dừng.
- Thử background start trong những trường hợp bị Android hạn chế: app phải xử lý failure và chọn phương án được hỗ trợ, không crash tùy ý.
- Tạo FGS với type/permission đúng trong điều kiện hợp lệ; thiếu type/permission phải được phát hiện trong test release-like.
- Giả lập mất quyền while-in-use khi app vào background và đánh giá hành vi phù hợp.
- Test service bị hủy khi lệnh đang chạy: ứng dụng không tuyên bố hoàn thành công việc bền vững chỉ vì đã tạo Service.
- Test WorkManager xử lý note pending sau app/process restart theo đúng chính sách; không giả định service instance còn sống.
- Kiểm tra `android:exported=false` cho services nội bộ trong merged manifest.
- Nếu dùng Messenger/AIDL, test quyền gọi từ tiến trình/ứng dụng không được phép.

**Không** dùng `adb shell am force-stop` làm bằng chứng “WorkManager phải tự chạy ngay sau force-stop”: force-stop có semantics riêng và app thường cần được mở lại để tiếp tục scheduling. Tách **process death** do hệ thống khỏi **force-stop do người dùng** khi viết test.

### 18.5. Test service và test đồng bộ Room/WorkManager có oracle khác nhau

~~~text
ServiceTestRule:
    client bind -> IBinder -> call method -> state đổi đúng

Room/WorkManager:
    user sửa note -> Room.pending=true
    -> worker gửi phiên bản N
    -> server ACK phiên bản N
    -> Room conditional update
    -> pending=false nếu bản hiện tại vẫn là N
~~~

Một `CounterBoundService` hoạt động đúng **không chứng minh** ghi chú đã sync. Ngược lại, việc note sync thành công bằng WorkManager **không đòi** tạo một started/bound service do app tự quản.

## 19. Bài thực hành: xác định ai giữ service sống

### Tình huống A — Started-only, hai lệnh tuần tự

Ứng dụng có `DemoStartedService` với `onBind=null` và `onStartCommand()` trả `START_NOT_STICKY`. Giả sử hệ thống cho phép start trong tình huống và process không bị kill ngoài các sự kiện nêu ra.

~~~text
T0: Activity gọi startService(Command A).
    Service onCreate, onStartCommand(A, startId=1).

T1: Cùng Activity gọi startService(Command B).
    Service onStartCommand(B, startId=2).

T2: Công việc A hoàn thành trước.
    Service gọi stopSelfResult(1).

T3: Công việc B hoàn thành.
    Service gọi stopSelfResult(2).
~~~

**Câu hỏi:**

1. `onCreate()` được gọi mấy lần trong trường hợp này?
2. `onStartCommand()` được gọi mấy lần?
3. `stopSelfResult(1)` ở T2 có được dừng service không?
4. `stopSelfResult(2)` ở T3 có thể dừng service không?
5. Vì sao không thay hai lệnh stop bằng `stopSelf()` ngay sau A?
6. Nếu Android kill process trước T3, `START_NOT_STICKY` có bảo đảm B được xử lý lại không?

### Tình huống B — Bound-only, hai client

`CounterBoundService` **không** nhận `startService()`. Activity A và B đều thuộc **cùng process**.

~~~text
T0: A bind với BIND_AUTO_CREATE, nhận LocalBinder.
T1: B bind cùng service, nhận LocalBinder.
T2: A unbind.
T3: B vẫn kết nối và tăng số đếm.
T4: B unbind.
T5: A mở lại màn và bind tiếp.
~~~

**Câu hỏi:**

1. T0 có thể gọi những callback nào ở Service và client?
2. T1 có bắt buộc gọi lại `onCreate` hoặc `onBind` không?
3. T2 service có bị destroy ngay không? Vì sao?
4. T3 B có thể dùng Binder để tăng số đếm không?
5. T4 service có thể bị hủy không?
6. T5 số đếm có **bắt buộc** giữ nguyên từ T3 không? Nếu không, muốn giữ cần làm gì?
7. Nếu client B ở process khác, có thể cast `CounterBoundService.LocalBinder` như hiện tại không?

### Tình huống C — Hybrid, không cộng dồn với B

Một service giả định có thể start và bind, hoạt động **theo policy hợp lệ**:

~~~text
T0: Chưa tạo, S=0, B=0.
T1: startService()                 -> S=1, B=0
T2: Client A bind                 -> S=1, B=1
T3: Client B bind                 -> S=1, B=2
T4: Service gọi stopSelf()        -> S=0, B=2
T5: Client A unbind               -> S=0, B=1
T6: Client B unbind               -> S=0, B=0
~~~

**Câu hỏi:**

1. T4 service có bị destroy ngay không?
2. T5 service còn phục vụ B được không?
3. T6 service có đủ điều kiện hủy không?
4. Bây giờ xét **ca khác, bắt đầu lại từ T0**: service started, A bind rồi A unbind trước khi có `stopSelf()`. Nó có còn sống không?
5. Một lần `stopService()` có cần “trừ” một reference cho từng lần `startService` trước đó không?

### Tình huống D — Chọn công cụ phù hợp

Ứng dụng học tập cần các tính năng độc lập:

- **D1:** User đọc ghi chú đã lưu trong Room, UI cần tự cập nhật khi DB đổi.
- **D2:** User sửa ghi chú offline; hệ thống phải đồng bộ lại khi có mạng.
- **D3:** Màn hình mở có nút điều khiển engine đếm/preview, chỉ hoạt động khi client cần.
- **D4:** Audio bài giảng phải tiếp tục phát khi user chuyển app, có media controls.
- **D5:** App nhận một broadcast và cần kích hoạt reconciliation ngắn.
- **D6:** Một ứng dụng khác có quyền cần gọi một API IPC typed.
- **D7:** Một composable hiển thị progress chạy 3 giây khi màn còn hiển thị.

**Yêu cầu:** Chọn **Room/Flow, WorkManager, bound Service, started/hybrid media service, BroadcastReceiver, Messenger/AIDL hoặc coroutine theo lifecycle**. Giải thích ai sở hữu vòng đời và điều gì xảy ra khi Activity bị hủy.

### Tình huống E — Sửa lỗi code

Hãy tìm ít nhất **sáu** lỗi hoặc nguy cơ trong các đoạn code:

~~~kotlin
// E1: cố tình sai.
@Composable
fun Screen(context: Context) {
    context.bindService(
        Intent(context, CounterBoundService::class.java),
        connection,
        Context.BIND_AUTO_CREATE
    )
}
~~~

~~~kotlin
// E2: cố tình sai.
override fun onStartCommand(
    intent: Intent?,
    flags: Int,
    startId: Int
): Int {
    Thread.sleep(10_000)
    return START_STICKY
}
~~~

~~~kotlin
// E3: cố tình sai.
override fun onReceive(context: Context, intent: Intent) {
    uploadAllNotesSynchronously(context)
}
~~~

~~~xml
<!-- E4: cố tình sai về bảo mật và thiết kế. -->
<service
    android:name=".InternalNotesService"
    android:exported="true" />
~~~

Đoạn E4 là **snippet XML**, không phải Kotlin. Khi triển khai thật, phải đặt trong `<application>` của manifest. Trong đề, các đoạn được tách để phân tích riêng; không ghép bốn đoạn vào cùng một file Kotlin.

### Tình huống F — Lập kế hoạch kiểm thử

Hãy viết ít nhất **tám ca test** có đầy đủ *setup, action, expected result*. Phải có:

- Hai lần start → hai `onStartCommand`, chỉ một `onCreate` khi cùng instance.
- Hai clients bind/unbind, last unbind mới có thể destroy bound-only.
- Hybrid stopSelf khi còn bound.
- Activity stop cleanup binder.
- Compose recomposition không bind thêm.
- `LocalBinder` không được dùng cross-process.
- Lỗi background service/FGS policy được xử lý.
- Sync ghi chú vẫn còn pending khi process chết và được WorkManager phục hồi.

Các tình huống A, B, C, D, E và F là **bài riêng**. Không dùng số S/B của tình huống C làm trạng thái đầu của A/B, không cộng lần start giữa các bài.

## 20. Tự đối chiếu và lời giải

### Lời giải A — Started-only

**A1.** `onCreate()` thường **một lần** vì cả A và B chạy trong cùng một instance đang sống.

**A2.** `onStartCommand()` **hai lần** với `startId=1` và `startId=2` theo dữ kiện.

**A3.** `stopSelfResult(1)` **không dừng** trạng thái started vì đã có startId 2 mới hơn.

**A4.** Khi B hoàn thành và chưa có start mới, `stopSelfResult(2)` **có thể dừng** started state; nếu không bound, instance sẽ đủ điều kiện hủy.

**A5.** `stopSelf()` không phân biệt startId; gọi khi A xong nhưng B còn đang chạy có thể làm service kết thúc giữa công việc B. Với lệnh nhiều lần, giữ thứ tự và dùng `stopSelfResult(startId)` hoặc một job manager phù hợp.

**A6.** **Không.** `START_NOT_STICKY` không bảo đảm Android redeliver B sau process death. Nếu B là một mutation cần bền vững, hãy lưu trong Room và dùng WorkManager.

### Lời giải B — Bound-only

**B1.** Nếu chưa có instance, hệ thống có thể gọi `onCreate` rồi `onBind`. Client nhận kết nối thông qua `onServiceConnected` **bất đồng bộ**.

**B2.** **Không.** Service đã tồn tại; Binder có thể được cache và cung cấp cho B, không cần gọi lại `onCreate/onBind`.

**B3.** **Không.** B còn bound, vì vậy service vẫn có lý do tồn tại.

**B4.** **Có.** Nếu connection còn hợp lệ và B có quyền, nó có thể gọi method qua LocalBinder.

**B5.** **Có.** Khi client cuối unbind và service không ở trạng thái started, instance thường được hủy.

**B6.** **Không bắt buộc.** Service mới có thể tạo `MutableStateFlow(0)` lần nữa. Muốn state bền vững, lưu vào Room/DataStore hoặc engine owner có vòng đời phù hợp. Không dựa vào `remember` của Composable để phục hồi process.

**B7.** **Không.** LocalBinder dạng lấy instance trực tiếp chỉ phù hợp cùng process; cross-process cần Messenger/AIDL hoặc giao thức IPC khác.

### Lời giải C — Hybrid

**C1.** **Không.** Sau `stopSelf`, S=0 nhưng B=2, còn hai client bound.

**C2.** **Có.** B vẫn bound đến T6.

**C3.** **Có.** S=0 và B=0, không còn trạng thái started hoặc binding, service đủ điều kiện hủy.

**C4.** **Có.** Trong ca độc lập, nếu S=1 khi A unbind làm B=0, service **vẫn sống vì S=1**; cần stopSelf/stopService riêng.

**C5.** **Không.** Start calls không phải reference count; một stop có thể dừng started state cho instance.

### Lời giải D — Chọn công cụ

| Nhu cầu | Chọn | Lý do |
| --- | --- | --- |
| D1 | `ViewModel + Repository + Room Flow` | Room cập nhật thì UI thu thập, không cần Service |
| D2 | `Room pending/outbox + WorkManager` | Retry/constraints sau mất mạng hoặc process death |
| D3 | Bound-only service **nếu** engine thật sự cần Service | Client bind/điều khiển, last unbind có thể destroy |
| D4 | Media3/`MediaSessionService` với started/bound/FGS theo policy | Media APIs cho playback và điều khiển liên tục |
| D5 | BroadcastReceiver giao việc ngắn cho WorkManager khi cần | Receiver không giữ task dài |
| D6 | Bound service với Messenger/AIDL, quyền IPC | Contract xuyên process, không dùng local instance cast |
| D7 | Coroutine/effect theo lifecycle UI | Chỉ là progress khi màn hiển thị, không cần service |

**Điểm cần nhớ:** Không vì D2 “chạy nền” mà chọn started service; không vì D3 “có progress” mà bắt buộc bật foreground service.

### Lời giải E — Các lỗi trong code

1. E1 gọi `bindService` **trong thân Composable**, có thể gọi lại khi recomposition.
2. E1 không có chỗ `unbindService` nên có thể rò binding.
3. E1 không quản lý callback bất đồng bộ `onServiceConnected`, nên khó bảo đảm đã có Binder.
4. E1 không quản lý client lifecycle khi màn bị dispose/Activity stop.
5. E2 dùng `Thread.sleep` trong `onStartCommand`, có thể block main thread gây ANR.
6. E2 trả `START_STICKY` với ý nghĩ tiếp tục lệnh cũ nhưng không có queue/payload bền vững.
7. E2 không thấy cơ chế `stopSelf()` khi công việc hoàn thành.
8. E3 chạy I/O dài trong `onReceive`, có thể quá thời hạn callback; nên enqueue WorkManager.
9. E3 không có cơ chế retry/idempotency/pending trong Room.
10. E4 export service nội bộ không có chính sách quyền, mở IPC surface không cần thiết.
11. E4 có thể nhận `Intent` từ app khác nếu export và contract cho phép; cần validate/permission.
12. Toàn bộ thiết kế chưa đảm bảo SDK background restrictions, FGS type/permission và xử lý process death.

**Cách sửa:** dùng owner lifecycle cho bind/unbind, coroutine/dispatcher thay blocking, Room/WorkManager cho sync, exported=false cho service nội bộ, IPC có xác thực nếu cần. Đừng chỉ sửa từng dòng mà bỏ qua quyền sở hữu công việc.

### Lời giải F — Bộ test tham khảo

| Test | Setup | Action | Expected |
| --- | --- | --- | --- |
| F1 | Started service chưa tồn tại | Start A, rồi B khi vẫn cùng instance | Một onCreate, hai onStartCommand |
| F2 | Start IDs 1 và 2, xử lý tuần tự | Hoàn tất 1 rồi 2 | stopSelfResult(1) không stop; (2) có thể stop |
| F3 | Bound-only, hai clients A/B | Unbind A | Service còn vì B |
| F4 | Chỉ B còn bound | Unbind B | Service đủ điều kiện hủy |
| F5 | Hybrid S=1,B=2 | stopSelf | Instance còn sống vì B>0 |
| F6 | Hybrid S=1,B=0 | stopService | Service đủ điều kiện hủy |
| F7 | Activity có binder | onStop + onStart lại | Cleanup reference/collector; bind mới đúng |
| F8 | Compose recomposition nhiều lần | Render lại UI | Không tạo additional binding |
| F9 | Service chạy ở process khác | Client thử interface local | Không dùng LocalBinder direct cast; IPC contract phù hợp |
| F10 | App background trên API có restrictions | Thử start theo policy test | Không crash không kiểm soát, fallback đúng |
| F11 | Audio FGS không đủ type/permission | Start trong môi trường test | Phát hiện cấu hình sai, không bypass policy |
| F12 | Room note pending, Worker có network error | Mất tiến trình/retry | Pending còn; WorkManager xử lý lại hợp lệ |
| F13 | Receiver nhận event | onReceive | Enqueue job và return nhanh, không block |
| F14 | Client A/B bind đồng thời | Gọi increment | Shared state không race/mất update |
| F15 | Service destroyed và tạo instance mới | Rebind | State RAM không giả vờ đã bền vững |


## 21. Checklist triển khai và nghiệm thu

### 21.1. Khi chọn started service

- [ ] Có lý do thực sự cần một **Service lifecycle** thay vì coroutine scope của màn hình hoặc WorkManager.
- [ ] `startService()` chỉ gọi từ tình huống được platform cho phép; không dựa vào startup từ background bị hạn chế.
- [ ] `onStartCommand()` trả nhanh, không block main thread.
- [ ] Có cách dừng `stopSelf()/stopSelfResult(startId)` rõ ràng.
- [ ] Khi nhiều lệnh đến, không stop giữa một công việc còn chạy; đã xác định thứ tự và cancellation.
- [ ] `START_NOT_STICKY/STICKY/REDELIVER_INTENT` được chọn theo semantics, không coi là cơ chế persistence.
- [ ] Nếu bị kill, dữ liệu cần bền vững **không** chỉ ở field/service scope.
- [ ] Có test nhiều lần start và stopSelfResult đúng startId.
- [ ] Không tạo service đang chạy vô hạn để “đề phòng” một việc có thể được WorkManager lên lịch.

### 21.2. Khi chọn bound service

- [ ] Có **client thực sự cần tương tác** qua Binder.
- [ ] Service và client **cùng process** nếu dùng LocalBinder.
- [ ] `bindService()` dùng explicit Intent và `BIND_AUTO_CREATE` khi cần tạo service.
- [ ] Client nhận Binder **bất đồng bộ** trong `onServiceConnected()`, xử lý trạng thái chưa kết nối.
- [ ] Mỗi successful bind có `unbindService()` tương ứng; không bind trong thân composable.
- [ ] Khi unbind, tự cleanup reference, collectors và UI bridge; không đợi `onServiceDisconnected()`.
- [ ] Nhiều clients cùng bind không bị nhầm thành nhiều instance.
- [ ] Nếu last unbind làm service bị hủy, state tạm mất phải được chấp nhận hoặc lưu bền vững riêng.
- [ ] Nếu service cũng được started, logic dừng tính **cả hai trạng thái**, không chỉ số clients.
- [ ] Service nội bộ `android:exported=false`; nếu IPC công khai thì có permissions và giao thức đúng.

### 21.3. Khi dùng foreground service hoặc receiver

- [ ] Đã kiểm tra Android API/target SDK để biết background start restrictions.
- [ ] Foreground service có **type/permission/notification** phù hợp với use case.
- [ ] Đã xét while-in-use permissions và timeout của loại FGS nếu liên quan.
- [ ] Không dùng FGS làm “lối tắt” cho WorkManager khi một sync thông thường có thể trì hoãn.
- [ ] Receiver xử lý callback ngắn; không upload/downloading trong `onReceive()`.
- [ ] Receiver hoặc event trigger giao công việc bền vững cho WorkManager theo contract.
- [ ] Không bindService từ receiver, không dựa vào receiver để vượt background restrictions.
- [ ] Có test trường hợp background/foreground transition, process death và permission failure.

### 21.4. Khi kết nối tới kiến trúc ứng dụng học tập

- [ ] ViewModel/Compose đọc state từ Flow, không giữ Binder như một dữ liệu đã lưu.
- [ ] Room vẫn là nguồn sự thật cho note/`pendingSync`/mutation khi app bị kill.
- [ ] Worker có retry/constraints và kiểm tra đúng server ACK revision.
- [ ] Các lỗi lặp lại của network không làm mất thay đổi đã commit.
- [ ] Không log token, nội dung ghi chú thật hoặc Intent extras nhạy cảm.
- [ ] Có test trên thiết bị cho lifecycle khi chuyển nền/quay lại, configuration change và nhiều clients.
- [ ] Đã phân biệt **thành công kỹ thuật của start/bind** với **kết quả nghiệp vụ cuối cùng**.

## 22. Tổng kết và tài liệu tham khảo

### 22.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Cần công việc ngoài Composable?"] --> B{"Cần hoàn tất bền vững dù UI/process biến mất?"}
    B -->|"Có"| C["Room/outbox + WorkManager"]
    B -->|"Không"| D{"Client cần gọi method và quan sát engine?"}
    D -->|"Có"| E["Bound service nếu cần Service lifecycle"]
    D -->|"Không"| F{"Cần engine tiếp tục dù client unbind?"}
    F -->|"Không"| G["Coroutine theo lifecycle hoặc task ngắn"]
    F -->|"Có"| H["Started state / API chuyên dụng"]
    H --> I{"User-visible ongoing operation hợp lệ?"}
    I -->|"Có"| J["FGS đúng type / Media3 / API phù hợp"]
    I -->|"Không"| K["Xem lại WorkManager/Job API"]
    E --> L["LocalBinder cùng process; IPC thì Messenger/AIDL"]
    J --> M["Có thể bind thêm để UI điều khiển"]
~~~

### 22.2. Tám quy tắc cốt lõi

1. **Started là lời yêu cầu bắt đầu công việc; bound là lời yêu cầu kết nối giao tiếp.** Không tráo `onStartCommand` với `onBind`.
2. **Started-only cần stop rõ ràng.** Return khỏi `onStartCommand` không tự kết thúc vòng đời.
3. **Bound-only cần unbind.** Khi không còn clients và không có started state, service có thể bị hủy.
4. **Hybrid cần cả hai điều kiện về 0.** `stopSelf` không tự đóng mọi binding và `unbind` không tự xóa started state.
5. **Service không phải thread, foreground cũng không có nghĩa bất tử.** Mọi I/O phải không block main thread; tôn trọng Android background/FGS policy.
6. **LocalBinder chỉ cho cùng process.** Cross-process phải có hợp đồng Messenger/AIDL và kiểm soát quyền.
7. **Đồng bộ offline không mặc nhiên cần Service.** Room lưu dữ liệu, WorkManager quản lý retry/constraints và server ACK bảo vệ tính đúng của revision.
8. **Receiver không thay Service hay Worker.** `onReceive` xử lý ngắn; đẩy công việc có tính bền vững sang scheduler phù hợp.

### 22.3. Nguồn Android Developers và tài liệu đọc thêm

1. [Android Developers — Services overview](https://developer.android.com/develop/background-work/services) — `onCreate`, `onStartCommand`, `onBind`, `stopSelf`, `stopService` và started/bound lifecycle.
2. [Android Developers — Bound services overview](https://developer.android.com/develop/background-work/services/bound-services) — `ServiceConnection`, `LocalBinder`, Messenger/AIDL, `onUnbind` và hybrid service.
3. [Android API reference — Service](https://developer.android.com/reference/android/app/Service) — lifecycle, startId, `START_NOT_STICKY/STICKY/REDELIVER_INTENT`.
4. [Android API reference — Context.bindService](https://developer.android.com/reference/android/content/Context#bindService(android.content.Intent,android.content.ServiceConnection,int)) — binding, flags và contract.
5. [Android API reference — ServiceConnection](https://developer.android.com/reference/android/content/ServiceConnection) — connected, disconnected, binding died và null binding.
6. [Android Developers — Background tasks overview](https://developer.android.com/develop/background-work/background-tasks) — chọn API cho công việc nền.
7. [Android Developers — Android 8 background execution limits](https://developer.android.com/about/versions/oreo/background) — giới hạn khi app ở background, chuyển sang job/FGS đúng phạm vi.
8. [Android Developers — FGS background-start restrictions](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start) — khi nào không được tạo foreground service từ background.
9. [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types) — type, permission và các yêu cầu khi target Android 14+.
10. [Android Developers — Foreground service timeouts](https://developer.android.com/develop/background-work/services/fgs/timeout) — giới hạn dataSync/mediaProcessing trên Android 15+.
11. [Android Developers — ServiceTestRule](https://developer.android.com/reference/androidx/test/rule/ServiceTestRule) — instrumented testing cho started/bound services và giới hạn của `startService` test helper.
12. [Android Developers — Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts) — xử lý và đăng ký BroadcastReceiver.
13. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — persistent work có constraints và retry.
14. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first) — Room là local source of truth, xử lý offline writes.
15. [Android Developers — Compose state](https://developer.android.com/develop/ui/compose/state) — state hoisting, render UI và side effects.
16. [Android Developers — Lifecycle-aware Flow collection](https://developer.android.com/topic/libraries/architecture/coroutines) — vòng đời collection và `StateFlow`.
17. [Android Developers — Media3 background playback](https://developer.android.com/media/media3/session/background-playback) — MediaSessionService cho audio liên tục.

*Ghi chú tích hợp:* Các đoạn code là ví dụ sư phạm độc lập; muốn đưa vào ứng dụng Android thật phải khai báo dependencies tương thích, manifest components, Activity, WorkerFactory/DI, notification/FGS khi liên quan, bảo mật IPC và bộ test phù hợp. Ví dụ DemoStartedService chỉ mô phỏng lệnh ngắn; CounterBoundService là state RAM trong cùng process; các sơ đồ lifecycle mô tả hành vi thường gặp và **không hứa process tồn tại mãi**. Bài được soạn cho STEP 4; **chưa chạy Gradle, instrumentation test hay Content QA chuyên môn STEP 6**.
