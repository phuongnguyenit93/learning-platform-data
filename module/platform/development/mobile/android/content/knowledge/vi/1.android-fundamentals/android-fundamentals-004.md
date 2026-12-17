# Nhận diện Activity, Service, BroadcastReceiver và ContentProvider trong một ứng dụng Android

## Mục tiêu bài học

Sau bài này, người học có thể:

1. Giải thích vai trò của bốn loại **thành phần ứng dụng Android (app components)**: `Activity`, `Service`, `BroadcastReceiver` và `ContentProvider`.
2. Nhận diện từng thành phần qua tình huống sử dụng, lớp Kotlin, khai báo `AndroidManifest.xml`, điểm vào và vòng đời.
3. Lần theo đường đi của một hành động người dùng, một sự kiện hệ thống và một yêu cầu chia sẻ dữ liệu trong ứng dụng Kotlin + Jetpack Compose.
4. Phân biệt bốn thành phần nền tảng với `Composable`, `ViewModel`, Room, repository và WorkManager để chọn đúng công cụ.
5. Phát hiện các lỗi thiết kế phổ biến về vòng đời, tác vụ nền, công khai thành phần và quyền truy cập dữ liệu.

**Bối cảnh xuyên suốt:** một ứng dụng học tập ngoại tuyến cho phép đọc bài trong Compose, nghe bài giảng âm thanh khi khóa màn hình, lưu tiến độ cục bộ, đồng bộ khi có Internet, nhận tín hiệu pin yếu và chia sẻ tài liệu PDF cho ứng dụng khác.

---

## 1. Bốn điểm vào của ứng dụng Android

Android tổ chức ứng dụng quanh bốn loại thành phần mà hệ điều hành có thể khởi tạo và quản lý. Chúng là các **điểm vào** khác nhau để ứng dụng tương tác với người dùng, thực hiện công việc, nhận sự kiện và cung cấp dữ liệu.

| Thành phần | Nhận diện nhanh | Điểm kích hoạt tiêu biểu | Có giao diện? | Ví dụ ở ứng dụng học ngoại tuyến |
|---|---|---|---|---|
| **Activity** | Một bề mặt tương tác với người dùng | Người dùng mở ứng dụng hoặc điều hướng tới màn hình | Có, thường chứa giao diện Compose | Hiển thị danh sách bài và nội dung bài |
| **Service** | Công việc/capability cần tồn tại độc lập với màn hình | Thành phần khác bắt đầu/kết nối tới service | Không tự có giao diện | Phát bài giảng âm thanh khi màn hình tắt |
| **BroadcastReceiver** | Phản ứng với thông điệp broadcast | Hệ thống hoặc ứng dụng gửi broadcast phù hợp | Không | Nhận sự kiện hệ thống báo pin yếu |
| **ContentProvider** | Cung cấp dữ liệu qua giao diện URI có kiểm soát | Bên gọi sử dụng `ContentResolver`/URI | Không | Chia sẻ một tệp PDF qua `FileProvider` |

Đừng dùng tên lớp làm tiêu chí duy nhất. Cần hỏi **ai kích hoạt, thành phần được gọi qua API nào và thời gian tồn tại của nó là bao lâu**. Một ứng dụng chỉ có một `Activity` vẫn có thể có nhiều màn hình Compose; ngược lại, một `Service` không tự biến thành một luồng nền.

### Thành phần hệ thống và lớp kiến trúc

Trong ứng dụng hiện đại:

- **`Composable`** là hàm mô tả UI; nó không phải một `Activity`.
- **`ViewModel`** giữ trạng thái và xử lý logic cho UI; nó không phải một trong bốn app components.
- **Room** là lớp lưu trữ dữ liệu cục bộ, thường truy cập qua DAO/repository; nó không mặc nhiên cung cấp dữ liệu cho ứng dụng khác.
- **WorkManager** lên lịch tác vụ có thể trì hoãn và cần hoàn thành đáng tin cậy, ví dụ đồng bộ tiến độ khi có mạng; một `Worker` không phải chính là một `Service`.
- **`Intent`** là thông điệp mô tả hành động/đích, thường dùng để mở Activity, bắt đầu Service hoặc gửi broadcast. **`ContentResolver`** là API của bên tiêu thụ dữ liệu từ ContentProvider.

Những công cụ này có thể phối hợp nhưng giải quyết các nhu cầu khác nhau.

---

## 2. Activity: nơi người học tương tác với ứng dụng

### 2.1. Khi nào nhận diện một Activity?

Khi một thành phần chịu trách nhiệm **khởi tạo một bề mặt UI** và đáp ứng vòng đời màn hình do Android quản lý, đó thường là `Activity`. Trong dự án Kotlin + Jetpack Compose, dấu hiệu điển hình là lớp kế thừa `ComponentActivity` và gọi `setContent { ... }`.

~~~kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.Text

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            Text("Danh sách bài học ngoại tuyến")
        }
    }
}
~~~

Trong ví dụ, `MainActivity` là thành phần Android; `Text(...)` là một phần của cây UI Compose. Nếu ứng dụng dùng Navigation Compose để chuyển giữa “Danh sách”, “Chi tiết” và “Tiến độ”, các đích điều hướng này **không nhất thiết** tương ứng với ba Activity.

### 2.2. Điểm vào và vòng đời

Một Activity thường đi qua các callback:

~~~text
onCreate()
    |
onStart()
    |
onResume()   <-- giao diện đang tương tác
    |
onPause()
    |
onStop()
    |
onDestroy()  <-- khi Activity thực sự bị hủy
~~~

Đây là **đường đi thường gặp**, không phải cam kết rằng hệ thống luôn gọi mọi callback theo đúng sơ đồ trên. Chẳng hạn, hệ điều hành có thể kết thúc tiến trình sau khi Activity ở trạng thái nền mà không gọi `onDestroy()`. Khi xoay màn hình, Activity có thể được tạo lại.

Hệ quả thực tế:

- `onCreate()`: khởi tạo liên kết UI và thành phần cần cho Activity.
- `onStart()`/`onStop()`: phù hợp với việc đăng ký/hủy đăng ký những listener chỉ cần khi màn hình hiển thị.
- `onResume()`/`onPause()`: phù hợp với tài nguyên gắn với trạng thái có tương tác.
- **`ViewModel`** giúp giữ trạng thái UI qua thay đổi cấu hình; trạng thái cần khôi phục sau khi tiến trình bị hủy phải được lưu phù hợp, ví dụ `SavedStateHandle` hoặc Room.
- Hoạt động kéo dài sau khi người dùng đóng màn hình cần được thiết kế độc lập với vòng đời Activity.

### 2.3. Khai báo Activity trong Manifest

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter>
        <action android:name="android.intent.action.MAIN" />
        <category android:name="android.intent.category.LAUNCHER" />
    </intent-filter>
</activity>
~~~

Các dấu hiệu nhận diện:

- Thẻ `<activity>` khai báo lớp Android được phép tạo làm Activity.
- `MAIN` cùng `LAUNCHER` xác định điểm vào hiển thị trong trình khởi chạy.
- `android:exported="true"` ở ví dụ này cho phép launcher mở Activity. Với các Activity chỉ dùng nội bộ, nên cân nhắc `exported="false"`.
- Với các thành phần có `intent-filter`, ứng dụng nhắm Android 12 (API 31) trở lên phải khai báo tường minh thuộc tính `android:exported`.

**Nhận diện qua tình huống:** “Người học bấm vào khóa học, thấy chi tiết bài và danh sách chương” → Activity sở hữu màn hình; Composable dựng UI; ViewModel/repository cung cấp dữ liệu.

---

## 3. Service: công việc tồn tại độc lập với màn hình

### 3.1. Service làm gì?

`Service` là thành phần Android thực hiện hoặc cung cấp một hoạt động **không có UI riêng**. Hai dạng tương tác quan trọng:

| Cách dùng | API/vòng đời dễ nhận ra | Khi phù hợp |
|---|---|---|
| **Started service** | `startService()`/`startForegroundService()`, `onStartCommand()`, `stopSelf()` | Công việc cần tiếp tục sau khi thành phần khởi tạo không còn tương tác, trong phạm vi các giới hạn hệ thống |
| **Bound service** | `bindService()`, `onBind()`/`onUnbind()`, một hoặc nhiều client | Thành phần khác cần giao tiếp với một capability đang chạy, ví dụ điều khiển phát âm thanh |

Service có `onCreate()` và `onDestroy()` nhưng **không có** vòng đời màn hình như Activity. Service cũng **mặc định chạy callback trên main thread của tiến trình**: chỉ tạo một Service không tự tạo background thread. Công việc nặng phải dùng cơ chế bất đồng bộ phù hợp.

Android giới hạn việc khởi chạy/chạy service từ nền. Những việc cần hoàn tất nhưng có thể chờ điều kiện phù hợp (ví dụ đợi mạng để đồng bộ) thường nên dùng **WorkManager**; phát âm thanh do người dùng chủ động bắt đầu và cần tiếp tục khi màn hình khóa có thể phù hợp với **foreground service**.

### 3.2. Ví dụ: phát bài giảng âm thanh bằng Media3

Ứng dụng học tập cần phát bài audio ngay cả khi người dùng chuyển ứng dụng hoặc tắt màn hình. Một hướng triển khai chuẩn là **Media3 `MediaSessionService`**, lưu `Player` và `MediaSession` trong Service, còn Activity/Compose gửi lệnh qua `MediaController`.

Ví dụ tối giản để nhận diện cấu trúc (chưa có phần nạp bài học và điều khiển player):

~~~kotlin
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService

class AudioLessonService : MediaSessionService() {
    private var player: ExoPlayer? = null
    private var session: MediaSession? = null

    override fun onCreate() {
        super.onCreate()
        val exoPlayer = ExoPlayer.Builder(this).build()
        player = exoPlayer
        session = MediaSession.Builder(this, exoPlayer).build()
    }

    override fun onGetSession(
        controllerInfo: MediaSession.ControllerInfo
    ): MediaSession? = session

    override fun onDestroy() {
        session?.release()
        player?.release()
        session = null
        player = null
        super.onDestroy()
    }
}
~~~

Điểm nhận diện: lớp kế thừa `MediaSessionService` (một loại Service), có thể được controller kết nối dù Activity không hiển thị. `onCreate()` thiết lập tài nguyên; `onDestroy()` giải phóng player/session.

Một service phát media cần khai báo loại foreground service `mediaPlayback` và các quyền liên quan. Ví dụ áp dụng cho ứng dụng nhắm Android 14 (API 34) trở lên:

~~~xml
<!-- Nằm trực tiếp trong <manifest> -->
<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />

<!-- Nằm bên trong <application> -->
<service
    android:name=".AudioLessonService"
    android:exported="true"
    android:foregroundServiceType="mediaPlayback">
    <intent-filter>
        <action android:name="androidx.media3.session.MediaSessionService" />
    </intent-filter>
</service>
~~~

`exported="true"` trong mẫu Media3 cho phép những bộ điều khiển media tương thích tìm và kết nối dịch vụ; ứng dụng thực tế cần quản lý quyền điều khiển/kết nối thích hợp. Một Service nội bộ không cần công bố cho ứng dụng khác thường đặt `exported="false"`.

**Lưu ý khi triển khai thực tế:** mã phía trên chỉ minh họa cấu trúc Service. Để chạy playback cần nạp media item, tạo controller, xử lý audio focus và thông báo phát media. Media3 có cơ chế quản lý trạng thái foreground và thông báo tương ứng; không nên tự sao chép một Service phát media sơ sài vào production. Các quy tắc khởi chạy foreground service, loại dịch vụ và quyền có thể phụ thuộc phiên bản Android/`targetSdk`.

### 3.3. Phân biệt với WorkManager

Giả sử người học đã hoàn thành bài nhưng điện thoại đang ngoại tuyến. Tiến độ lưu trước vào **Room**; khi có mạng, ứng dụng dùng **WorkManager** để thực hiện yêu cầu đồng bộ có thể thử lại. Không nên giữ một Service chạy liên tục chỉ để kiểm tra Internet.

| Nhu cầu | Cơ chế phù hợp | Lý do |
|---|---|---|
| Chơi bài giảng âm thanh khi khóa màn hình | Media3 `MediaSessionService` | Phát media phải tiếp tục theo nhu cầu hiện tại của người dùng |
| Đẩy tiến độ học lên server khi có mạng | WorkManager | Công việc trì hoãn, bền vững qua lần khởi động lại ứng dụng và có điều kiện mạng |
| Chỉ tải danh sách bài trong khi màn hình đang mở | ViewModel + coroutine/repository | Tác vụ gắn với UI và có thể hủy theo vòng đời |
| Lưu vị trí đang đọc | Room/`SavedStateHandle` tùy phạm vi | Đây là lưu trạng thái, không phải nhiệm vụ Service |

Câu hỏi nhận diện: **“Công việc cần tiếp tục vì người dùng đang trực tiếp sử dụng một chức năng đang chạy, hay chỉ cần hoàn thành khi điều kiện cho phép?”** Câu trả lời giúp tránh lạm dụng Service.

---

## 4. BroadcastReceiver: lắng nghe sự kiện được phát đi

### 4.1. Nhận diện receiver

`BroadcastReceiver` nhận một `Intent` được phát (broadcast) bởi hệ thống hoặc ứng dụng. Lớp thường kế thừa `BroadcastReceiver` và cài đặt `onReceive(context, intent)`.

Ví dụ Android phát thông báo khi pin chuyển sang mức thấp. Khi màn hình bài học đang hiển thị, ứng dụng có thể thông báo cho người học cân nhắc dừng tải nội dung.

Ví dụ `MainActivity` tiếp theo là phiên bản mở rộng **độc lập** so với mẫu ở mục 2. Khi đưa vào một dự án, chỉ giữ một lớp `MainActivity` và tích hợp các phần cần dùng.

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableStateOf
import androidx.core.content.ContextCompat

class MainActivity : ComponentActivity() {
    private val lowBattery = mutableStateOf(false)

    private val batteryReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            if (intent.action == Intent.ACTION_BATTERY_LOW) {
                lowBattery.value = true
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            Column {
                Text("Bài giảng Android")
                if (lowBattery.value) {
                    Text("Pin yếu: cân nhắc tạm dừng tải tài liệu.")
                }
            }
        }
    }

    override fun onStart() {
        super.onStart()
        ContextCompat.registerReceiver(
            this,
            batteryReceiver,
            IntentFilter(Intent.ACTION_BATTERY_LOW),
            ContextCompat.RECEIVER_NOT_EXPORTED
        )
    }

    override fun onStop() {
        unregisterReceiver(batteryReceiver)
        super.onStop()
    }
}
~~~

Mẫu này **đăng ký receiver bằng code**, nên chỉ nhận sự kiện từ khi `onStart()` đăng ký đến khi `onStop()` hủy đăng ký. Nó chỉ nhận **sự kiện thay đổi sang trạng thái pin yếu** trong khoảng đó; nếu cần đọc tình trạng pin hiện tại ngay lúc mở màn hình, phải dùng cơ chế đọc trạng thái hiện tại thích hợp. `RECEIVER_NOT_EXPORTED` dùng khi receiver không dành cho các ứng dụng khác gửi broadcast; các sự kiện đến từ một số ứng dụng đặc quyền của hệ thống có thể cần cấu hình khác theo tài liệu Android.

### 4.2. Đăng ký động và khai báo trong Manifest

| Cách nhận | Dấu hiệu | Thời gian nhận | Ví dụ |
|---|---|---|---|
| **Context-registered** | `ContextCompat.registerReceiver(...)` / `unregisterReceiver(...)` | Khi context còn đăng ký | Cảnh báo pin yếu trong màn hình đang xem |
| **Manifest-declared** | Thẻ `<receiver>` và có thể có `<intent-filter>` | Hệ thống có thể kích hoạt receiver theo các broadcast được phép | Xử lý một broadcast tường minh của ứng dụng |

Ví dụ **receiver được khai báo trong Manifest** cho một hành động nội bộ được gửi bằng Intent tường minh:

~~~xml
<receiver
    android:name=".ReminderReceiver"
    android:exported="false" />
~~~

~~~kotlin
// Gửi broadcast tường minh trong cùng ứng dụng.
val intent = Intent(context, ReminderReceiver::class.java)
context.sendBroadcast(intent)
~~~

Receiver tương ứng:

~~~kotlin
class ReminderReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        // Xử lý rất nhanh, ví dụ ghi nhận sự kiện hoặc lên lịch công việc.
        // Không thực hiện network request dài trong callback.
    }
}
~~~

Ở ví dụ này, `ReminderReceiver` phải có lớp thật trong mã nguồn; `exported="false"` hạn chế ứng dụng khác gọi receiver. Hệ thống Android hiện đại hạn chế nhiều loại **implicit broadcast** khai báo tĩnh, vì vậy không thể mặc định rằng khai báo mọi action trong Manifest đều đủ để nhận chúng.

### 4.3. Quy tắc vòng đời

- `onReceive()` được gọi trong một khoảng thời gian ngắn. Receiver không phải nơi chạy vòng lặp vô hạn, tải tệp lớn hoặc đồng bộ mạng kéo dài.
- Hệ thống có thể hủy tiến trình khi callback đã kết thúc nếu không còn thành phần nào đang hoạt động. Muốn công việc được duy trì, hãy lên lịch bằng WorkManager hoặc chọn cơ chế nền phù hợp.
- Nếu đăng ký qua Context, phải hủy đăng ký ở điểm vòng đời tương ứng để tránh giữ tham chiếu tới Activity đã kết thúc.
- Không tin dữ liệu trong một broadcast chỉ vì nó có action đúng: kiểm soát `exported`, permission và dữ liệu đầu vào đối với broadcast đến từ bên ngoài.

**Nhận diện qua tình huống:** “Ứng dụng nhận thông báo pin yếu mà người dùng không phải bấm nút” → BroadcastReceiver nhận sự kiện; Activity/Compose chỉ quyết định cách hiển thị thông tin.

---

## 5. ContentProvider: chia sẻ dữ liệu qua URI và quyền truy cập

### 5.1. Khác biệt giữa lưu trữ và cung cấp dữ liệu

`ContentProvider` định nghĩa một giao diện chuẩn để **cung cấp dữ liệu/tệp** cho thành phần khác, thường qua URI dạng `content://authority/path`. Bên tiêu thụ gọi `ContentResolver` để truy vấn hoặc mở dữ liệu. Nó có thể phục vụ cả bên gọi trong cùng ứng dụng; việc cho phép ứng dụng khác truy cập tùy thuộc cấu hình và quyền.

Các phương thức quen thuộc của một ContentProvider tùy biến:

| Phương thức | Ý nghĩa |
|---|---|
| `query()` | Đọc dữ liệu phù hợp với URI/điều kiện |
| `insert()` | Thêm dữ liệu |
| `update()` | Chỉnh sửa dữ liệu |
| `delete()` | Xóa dữ liệu |
| `getType()` / `openFile()` | Mô tả kiểu dữ liệu hoặc mở nội dung dạng tệp khi provider hỗ trợ |

Ví dụ URI giả định của provider danh mục: `content://com.example.catalog/lessons/42`. Thành phần gọi có thể dùng `contentResolver.query(uri, ...)` để lấy dữ liệu, nhưng URI chỉ hoạt động nếu có provider tương ứng và người gọi có quyền. **Room** cho phép code ứng dụng thao tác database nội bộ qua DAO; dùng Room không đồng nghĩa đã tạo một ContentProvider.

### 5.2. Trường hợp thường gặp: chia sẻ PDF bằng FileProvider

Ứng dụng học ngoại tuyến có PDF được tải trong vùng lưu trữ riêng. Muốn chia sẻ tệp cho ứng dụng email, thay vì phát trực tiếp đường dẫn tệp `file://`, sử dụng `FileProvider` (một ContentProvider do AndroidX cung cấp) để tạo `content://` URI và **cấp quyền đọc tạm thời**.

**Bước 1 — định nghĩa provider.** Có thể tạo một lớp con để hệ thống khởi tạo tương thích:

~~~kotlin
import androidx.core.content.FileProvider

class LessonFileProvider : FileProvider()
~~~

Trong `AndroidManifest.xml`, bên trong `<application>`:

~~~xml
<provider
    android:name=".LessonFileProvider"
    android:authorities="com.example.offlinelearning.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
~~~

Trong ví dụ, application ID là `com.example.offlinelearning`. Nếu dự án dùng application ID khác, **authority ở Manifest và mã Kotlin phải khớp**, đồng thời là giá trị duy nhất trong phạm vi thiết bị. `exported="false"` kết hợp `grantUriPermissions="true"` cho phép cấp quyền cho tệp cụ thể mà không mở toàn bộ provider cho mọi ứng dụng.

**Bước 2 — giới hạn vùng tệp được chia sẻ.** Tạo tài nguyên cấu hình `res/xml/file_paths.xml`:

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="shared_lessons"
        path="shared_lessons/" />
</paths>
~~~

Cấu hình chỉ cho phép chia sẻ file thuộc thư mục `filesDir/shared_lessons/`, không tự động cho phép toàn bộ dữ liệu nội bộ của ứng dụng.

**Bước 3 — cấp quyền đọc URI khi gửi Intent.**

~~~kotlin
import android.app.Activity
import android.content.ClipData
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareLessonPdf(activity: Activity) {
    // Giả sử tệp đã được tải và tồn tại tại đường dẫn này.
    val file = File(activity.filesDir, "shared_lessons/lesson-01.pdf")
    val uri = FileProvider.getUriForFile(
        activity,
        activity.packageName + ".fileprovider",
        file
    )

    val share = Intent(Intent.ACTION_SEND).apply {
        type = "application/pdf"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            activity.contentResolver,
            "lesson-01.pdf",
            uri
        )
        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
    }

    activity.startActivity(Intent.createChooser(share, "Chia sẻ tài liệu"))
}
~~~

Bên nhận dùng `ContentResolver.openInputStream(uri)` hoặc `openFileDescriptor(uri, "r")` để đọc nội dung nếu được cấp quyền. Quyền chia sẻ gắn với URI và thời gian hiệu lực của hành động, không phải quyền đọc vĩnh viễn mọi tệp trong ứng dụng.

**Nhận diện qua tình huống:** “Ứng dụng email đọc PDF mà ứng dụng học lưu trong vùng riêng” → `FileProvider` cung cấp URI, hệ thống chuyển quyền truy cập, ứng dụng email đọc qua `ContentResolver`. Việc người học bấm nút “Chia sẻ” vẫn bắt đầu ở Activity/Composable.

---

## 6. Nhìn cả hệ thống: bốn thành phần phối hợp thế nào?

Sơ đồ sau mô tả luồng trong ứng dụng học tập ngoại tuyến:

~~~mermaid
flowchart TD
    U[Người học] --> A[MainActivity + Compose]
    A --> VM[ViewModel]
    VM --> R[Repository]
    R <--> DB[(Room: bài học và tiến độ)]
    R --> W[WorkManager: đồng bộ khi có mạng]
    W --> API[Máy chủ học tập]

    A -->|Lệnh phát âm thanh| MC[MediaController]
    MC <--> S[AudioLessonService: MediaSessionService]
    OS[Hệ điều hành Android] -->|Broadcast pin yếu| BR[BatteryLowReceiver]
    BR -->|Cập nhật trạng thái UI khi màn hình mở| A

    A -->|Chia sẻ PDF| FP[LessonFileProvider]
    FP -->|content URI + quyền đọc tạm thời| EXT[Ứng dụng nhận PDF]
~~~

**Diễn tiến mẫu:**

1. Người học mở biểu tượng ứng dụng. Android khởi tạo `MainActivity`, Compose vẽ danh sách bài; ViewModel lấy nội dung và tiến độ từ Room qua repository.
2. Người học bật bài giảng âm thanh. UI tương tác với `MediaController`; `AudioLessonService` giữ `Player` và `MediaSession` để phát tiếp khi Activity không còn ở trước màn hình.
3. Khi đang xem bài, Android phát broadcast pin yếu. `BatteryLowReceiver` đăng ký trong Activity nhận `onReceive()`, rồi cập nhật trạng thái cho UI. Khi Activity dừng, đăng ký đó cũng được hủy.
4. Người học hoàn thành bài lúc mất mạng. Repository lưu tiến độ vào Room; WorkManager sắp xếp việc đồng bộ khi kết nối trở lại. Không cần duy trì một Service chỉ để đợi mạng.
5. Người học chọn “Chia sẻ PDF”. `LessonFileProvider` tạo URI, hệ thống chuyển tệp tới ứng dụng khác bằng quyền đọc tạm thời.

Trong một thao tác, **nhiều loại thành phần có thể cùng góp mặt**, nhưng mỗi loại chịu trách nhiệm khác nhau. Nhận diện dựa vào trách nhiệm tại từng bước sẽ chính xác hơn việc gán một nhãn cho toàn bộ tính năng.

---

## 7. Cách đọc dự án Android để tìm đúng thành phần

Khi mới nhận mã nguồn, hãy đi theo thứ tự sau.

### Bước 1: xem các khai báo trong AndroidManifest.xml

Tìm thẻ `<application>`, sau đó lần lượt tìm:

- `<activity>`: các điểm vào UI, `MAIN`/`LAUNCHER`, deep link và `android:exported`.
- `<service>`: các Service, loại foreground nếu có, action dùng để binding/khám phá.
- `<receiver>`: các receiver được khai báo tĩnh và action liên quan.
- `<provider>`: các authority, `grantUriPermissions` và quyền đọc/ghi.

Một receiver chỉ đăng ký động **không nhất thiết** có trong Manifest. Một số thành phần/thẻ có thể do thư viện đóng góp qua manifest merging; cần xem **Merged Manifest** khi hành vi thực tế khác khai báo trực tiếp.

### Bước 2: tìm lớp Kotlin và callback đặc trưng

| Dấu hiệu trong code | Diễn giải cần kiểm tra |
|---|---|
| `: ComponentActivity()`, `setContent`, `onCreate`, `onResume` | Activity và giao diện Compose |
| `: Service()`, `: MediaSessionService()`, `onStartCommand`, `onBind` | Service và phương thức khởi động/kết nối |
| `: BroadcastReceiver()`, `onReceive` | Receiver và loại Intent có thể nhận |
| `: ContentProvider()`, `: FileProvider()`, `query`, `openFile` | Provider và dữ liệu/URI đang cung cấp |
| `registerReceiver`, `unregisterReceiver` | Receiver đăng ký theo vòng đời Context |
| `contentResolver`, `content://`, `FileProvider.getUriForFile` | Bên gọi truy cập một provider |
| `WorkManager.getInstance`, `CoroutineWorker` | Tác vụ nền được lên lịch, cần phân biệt với Service |

Đừng kết luận chỉ từ tên file: một file `MainActivity.kt` có thể chứa cả receiver ẩn danh; một `Composable` trong `LessonScreen.kt` có thể chỉ là phần UI mà Activity hiển thị.

### Bước 3: đặt bốn câu hỏi cho mỗi hành vi

1. **Ai kích hoạt?** Người dùng, một component khác, hệ thống, hay ứng dụng ngoài?
2. **Điểm vào là gì?** `onCreate`, `onStartCommand`/`onBind`, `onReceive` hay `query`/`openFile`?
3. **Nó cần sống bao lâu?** Khi màn hình hiển thị, trong lúc phát media, trong thời gian callback ngắn, hay mỗi khi có yêu cầu đọc dữ liệu?
4. **Phạm vi truy cập?** Chỉ nội bộ app, ứng dụng khác được gọi, hay chỉ URI cụ thể được chia sẻ?

Bốn câu trả lời này giúp xác minh cách tổ chức code và phát hiện thành phần bị sử dụng sai mục đích.

---

## 8. Lỗi nhận diện và thiết kế thường gặp

| Nhầm lẫn | Điều đúng cần ghi nhớ | Hướng sửa |
|---|---|---|
| “Mỗi màn hình Compose là một Activity.” | Một Activity có thể chứa nhiều route/Composable. | Kiểm tra lớp Activity và Navigation Compose thay vì đếm UI screen. |
| “Service tự chạy trên thread nền.” | Callback Service mặc định chạy trên main thread. | Chuyển xử lý nặng sang API bất đồng bộ/coroutine phù hợp. |
| “Cần đồng bộ khi có mạng, cứ chạy Service liên tục.” | Đồng bộ trì hoãn nên dùng WorkManager với điều kiện mạng và retry. | Lưu trạng thái vào Room, lập lịch Worker. |
| “Receiver có thể xử lý mọi công việc dài.” | `onReceive()` là callback ngắn, không đảm bảo sống lâu sau khi trả về. | Xử lý ngắn hoặc lên lịch công việc cho WorkManager. |
| “Room chính là ContentProvider.” | Room quản lý DB trong app; provider là giao diện URI/ContentResolver. | Chỉ tạo provider khi thực sự cần cung cấp dữ liệu qua URI. |
| “Dùng `file://` để chia sẻ tệp riêng.” | Đường dẫn tệp thô không phải cơ chế cấp quyền an toàn cho ứng dụng khác. | Dùng FileProvider và cấp quyền tạm thời với `content://`. |
| “Cứ đặt `android:exported=true` cho dễ gọi.” | Mở một component cho ứng dụng khác có thể tăng bề mặt tấn công. | Chỉ export khi có nhu cầu, xác thực input/quyền phù hợp. |
| “`onDestroy()` luôn được gọi khi app bị đóng.” | Android có thể kết thúc tiến trình mà không chạy callback này. | Lưu dữ liệu cần bền vững theo thời điểm phù hợp. |

**Lưu ý bảo mật:** một `ContentProvider` công khai có thể cho phép truy vấn/sửa dữ liệu nếu quyền không được kiểm soát; Service/Receiver công khai có thể bị ứng dụng khác kích hoạt. Xem `android:exported`, permission, intent-filter, URI permissions và việc xác minh đầu vào như một phần của thiết kế API.

---

## 9. Bài thực hành nhận diện

### 9.1. Đề bài

Xét ứng dụng “Học Android ngoại tuyến” và chọn thành phần hoặc công cụ **chịu trách nhiệm chính** ở từng trường hợp. Có trường hợp đáp án **không thuộc bốn app components**.

| Mã | Tình huống | Cần chọn |
|---|---|---|
| A | Người dùng chạm biểu tượng ứng dụng và thấy màn hình danh sách khóa học. | Activity / Service / Receiver / Provider / công cụ khác |
| B | Bài giảng âm thanh vẫn phát khi người dùng khóa màn hình. | Như trên |
| C | Khi màn hình đang mở, hệ thống báo pin yếu và ứng dụng hiện gợi ý tiết kiệm pin. | Như trên |
| D | Người học gửi PDF lưu ở vùng riêng của app sang ứng dụng email. | Như trên |
| E | Tiến độ đã lưu cục bộ cần đồng bộ sau khi điện thoại có Internet. | Như trên |
| F | Xoay điện thoại, trạng thái bài đang đọc cần duy trì trong UI. | Như trên |
| G | Một ứng dụng khác gọi `contentResolver.query()` tới URI của app học để truy vấn danh mục được cấp quyền. | Như trên |
| H | Một composable hiển thị nút “Tiếp tục học” trong cùng Activity. | Như trên |

**Yêu cầu phân tích thêm:**

1. Với A, B, C, D và G, nêu **lớp/API** cho phép nhận diện.
2. Với C, nếu receiver được đăng ký trong `onStart()` và hủy ở `onStop()`, liệu nó có tiếp tục nhận sự kiện khi màn hình không còn hiển thị không?
3. Với D, điều gì ngăn ứng dụng email tự do truy cập mọi tệp khác trong vùng riêng của ứng dụng học?
4. Với E, vì sao một Service giữ liên tục chỉ để chờ Internet không phải giải pháp tốt?

### 9.2. Đáp án và giải thích

| Mã | Đáp án chính | Giải thích |
|---|---|---|
| A | **Activity** | `MainActivity : ComponentActivity` nhận điểm vào launcher và dựng Compose UI. |
| B | **Service** | `AudioLessonService : MediaSessionService` có thể giữ media playback độc lập với Activity, theo giới hạn foreground service. |
| C | **BroadcastReceiver** | `onReceive()` nhận `ACTION_BATTERY_LOW`; Activity/Compose chỉ hiển thị thay đổi. |
| D | **ContentProvider** | `FileProvider` sinh `content://` URI và cấp quyền đọc tạm thời khi gửi Intent. |
| E | **WorkManager**, kết hợp Room | Là tác vụ đồng bộ trì hoãn với điều kiện mạng; không cần Service chạy liên tục. |
| F | **ViewModel** và cơ chế lưu trạng thái phù hợp | Quản lý/khôi phục state qua thay đổi cấu hình; không có component mới chỉ vì xoay màn hình. |
| G | **ContentProvider** | Bên gọi dùng `ContentResolver.query()` truy cập provider đã được cấp quyền qua URI. |
| H | **Composable** bên trong Activity | Nút Compose là UI function, không phải Activity riêng. |

Giải thích mở rộng: (2) **Không**; receiver đăng ký bằng Context không còn hoạt động khi hủy đăng ký. (3) `FileProvider` giới hạn thư mục hợp lệ và chỉ cấp quyền URI cụ thể, tạm thời. (4) Service không nên tồn tại để thăm dò mạng liên tục; WorkManager có cơ chế quản lý điều kiện chạy và thử lại phù hợp hơn.

---

## 10. Tự kiểm tra trước khi chuyển sang bài tiếp theo

Hãy thử tự trả lời mà không xem lại nội dung:

1. Vì sao `onReceive()` không phù hợp để tải một gói bài học dung lượng lớn?
2. Khi một app Compose có 12 màn hình điều hướng, có nhất thiết phải khai báo 12 `<activity>` không?
3. Một `Service` và một `CoroutineWorker` khác nhau ở mục tiêu và thời gian thực thi như thế nào?
4. Tại sao chỉ có DAO Room chưa đủ để ứng dụng khác truy vấn dữ liệu qua `content://`?
5. Trong Manifest, giá trị `android:exported` và quyền cấp URI giúp hạn chế những rủi ro nào?

**Tiêu chí hoàn thành:** bạn có thể nhìn vào một thao tác thực tế, chỉ ra chính xác component nhận sự kiện, nơi giữ logic nghiệp vụ/lưu dữ liệu và cơ chế chạy nền; sau đó tìm được lớp Kotlin hoặc khai báo Manifest làm bằng chứng.

---

## Tài liệu tham khảo chính thức

- [Application fundamentals — Bốn app components](https://developer.android.com/guide/components/fundamentals)
- [Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle)
- [Services overview](https://developer.android.com/develop/background-work/services)
- [Broadcasts overview và đăng ký receiver](https://developer.android.com/develop/background-work/background-tasks/broadcasts)
- [Content providers overview](https://developer.android.com/guide/topics/providers/content-providers)
- [AndroidX FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider)
- [Media3: Background playback với MediaSessionService](https://developer.android.com/media/media3/session/background-playback)
- [Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
