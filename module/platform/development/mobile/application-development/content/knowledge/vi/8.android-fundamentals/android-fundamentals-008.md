# Phân biệt API nền tảng với thư viện hỗ trợ tương thích

## 1. Vì sao cần phân biệt hai loại API?

Khi phát triển ứng dụng Android, lập trình viên thường gặp hai cách làm có vẻ giống nhau:

- Gọi trực tiếp **API nền tảng** (*platform API*) do hệ điều hành Android cung cấp.
- Gọi API từ **thư viện được thêm vào dự án**, chẳng hạn AndroidX Core, AppCompat hoặc một thành phần Jetpack.

Hai lựa chọn có thể cùng tạo ra kết quả là hiển thị thông báo, thao tác với màu sắc, xử lý điều hướng hoặc chạy công việc nền. Tuy nhiên, chúng khác nhau về **nguồn cung cấp, thời điểm có phiên bản mới, giới hạn tương thích, trách nhiệm kiểm thử và chi phí bảo trì**. Nhầm lẫn hai loại API dễ dẫn đến suy nghĩ sai rằng “cài một thư viện là có mọi tính năng Android mới trên máy cũ” hoặc “đặt minSdk thấp thì toàn bộ mã viết bằng SDK mới sẽ tự chạy”.

**Ví dụ:** trên Android 8.0 (API 26) trở lên, thông báo có cơ chế **notification channel** của hệ điều hành. Thư viện **NotificationCompat** hỗ trợ xây dựng thông báo nhất quán qua nhiều phiên bản Android, nhưng nó không thể tạo ra cơ chế notification channel của hệ điều hành trên một thiết bị Android cũ chưa có tính năng đó. Ngược lại, dùng AndroidX cũng không tự cấp quyền hiển thị thông báo khi nền tảng yêu cầu người dùng cho phép.

Trong chương **Nền tảng Android** của học phần phát triển ứng dụng di động Android/iOS, phân biệt đúng những ranh giới này giúp nhóm lựa chọn SDK gốc, thiết kế tương thích ngược, xử lý quyền và vòng đời, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng với kỳ vọng chính xác.

Sau bài học, người học có thể:

1. Nhận diện API nền tảng Android, AndroidX, Jetpack, Google Play services và thư viện bên thứ ba.
2. Giải thích vai trò của **compileSdk**, **minSdk**, **targetSdk** và phiên bản Android đang chạy.
3. Lựa chọn giữa gọi API trực tiếp, dùng thư viện tương thích và tạo trải nghiệm thay thế khi tính năng chưa có.
4. Viết mã kiểm tra API level, quyền và khả năng thiết bị mà không giả định thư viện tự giải quyết mọi khác biệt.
5. Phân tích thông báo, quyền camera, giao diện và công việc nền bằng ví dụ kỹ thuật.
6. Lập ma trận kiểm thử tương thích cho nhiều phiên bản Android và thiết bị thật.

## 2. API nền tảng Android là gì?

**API nền tảng** là các lớp, hàm, kiểu dữ liệu và khả năng được cung cấp bởi framework/hệ điều hành Android tại phiên bản chạy trên thiết bị. Những package thường gặp gồm **android.app**, **android.content**, **android.os**, **android.view**, **android.widget** và **android.hardware**.

Ví dụ:

- **android.app.NotificationManager** quản lý thông báo ở tầng hệ thống.
- **android.app.NotificationChannel** biểu diễn kênh thông báo trên các phiên bản Android có hỗ trợ.
- **android.os.Build.VERSION.SDK_INT** cho biết API level của hệ điều hành đang chạy.
- **android.content.pm.PackageManager** cung cấp thông tin về ứng dụng và khả năng thiết bị.
- **android.view.Window** và những API liên quan thao tác với cửa sổ/giao diện hệ thống.

Khi ứng dụng được biên dịch, **Android SDK** cung cấp định nghĩa API để compiler kiểm tra. Khi người dùng mở ứng dụng, phần hiện thực hệ điều hành trên **thiết bị thật hoặc emulator** mới là nơi các lệnh gọi nền tảng được thực thi.

**Hệ quả:** một phương thức được định nghĩa trong SDK mới không đương nhiên tồn tại trên điện thoại chạy bản Android cũ. Gọi API chỉ có trên phiên bản mới mà không kiểm tra tương thích có thể gây lỗi khi thực thi. Mức độ và cách xảy ra lỗi phụ thuộc vị trí truy cập lớp/phương thức và cách mã được biên dịch, nên không nên dựa vào một tên exception cố định để coi đây là cơ chế kiểm tra.

### 2.1. API level và sự sẵn có của tính năng

Android gắn các mốc phiên bản nền tảng với **API level**. Một API có thể xuất hiện từ mốc nhất định; một số API cũ bị đánh dấu không khuyến nghị (*deprecated*) hoặc thay đổi hành vi theo phiên bản.

| Khả năng minh họa | Mốc nền tảng liên quan | Điều cần hiểu |
|---|---|---|
| Cấp quyền nguy hiểm khi chạy ứng dụng (*runtime permissions*) | Android 6.0, API 23 | Ngoài khai báo manifest, nhiều quyền còn phải được yêu cầu và kiểm tra ở runtime. |
| Notification channels | Android 8.0, API 26 | Các ứng dụng chịu yêu cầu tương ứng phải tạo kênh khi hiển thị thông báo trên OS hỗ trợ. |
| Quyền thông báo **POST_NOTIFICATIONS** | Android 13, API 33 | Cần thiết kế luồng xin quyền và trạng thái từ chối cho trường hợp áp dụng. |
| Thay đổi chính sách tác vụ nền, giới hạn quyền và quyền riêng tư | Nhiều phiên bản | Phải kiểm tra cả API level, targetSdk, chính sách OS và loại tác vụ cụ thể. |

Các mốc trong bảng chỉ làm rõ nguyên tắc, **không phải danh sách đầy đủ yêu cầu Android hiện hành**. Khi dùng API mới hoặc nộp ứng dụng lên cửa hàng, cần kiểm tra tài liệu SDK và chính sách phân phối đang có hiệu lực, vì chúng có thể thay đổi theo thời gian.

## 3. AndroidX và thư viện tương thích là gì?

**AndroidX** là tập hợp thư viện phát triển được phát hành và cập nhật **tách khỏi phiên bản hệ điều hành Android trên thiết bị**. Nhiều thành phần thuộc bộ thư viện **Jetpack**, nhưng không phải mọi thư viện AndroidX đều là lớp vá tương thích cho một API nền tảng cụ thể.

Các package thường bắt đầu bằng **androidx.**; thư viện được khai báo như dependency trong dự án và được đóng gói/đưa vào sản phẩm theo cơ chế build phù hợp.

| Nhóm thư viện | Ví dụ | Giá trị điển hình | Có phải “đưa nguyên API OS mới xuống máy cũ” không? |
|---|---|---|---|
| **AndroidX Core** | ContextCompat, NotificationCompat, WindowInsetsCompat | API tiện ích và lớp tương thích cho một số hành vi hệ thống | **Không hoàn toàn.** Chỉ các tính năng được thư viện hỗ trợ, phụ thuộc khả năng OS. |
| **AppCompat** | AppCompatActivity, AppCompatDelegate | Hỗ trợ thành phần UI, chủ đề và hành vi giao diện nhất quán với dự án dùng Views | Không thay thế toàn bộ Android framework. |
| **Activity / Fragment** | ComponentActivity, Activity Result APIs, Fragment | Quản lý hoạt động, vòng đời và trả kết quả với API dễ sử dụng hơn | Chủ yếu là mô hình lập trình/thư viện, không phải bộ vá mọi API. |
| **Lifecycle / ViewModel** | Lifecycle, ViewModel, SavedStateHandle | Quản lý trạng thái và trách nhiệm theo vòng đời | Không thể biến trạng thái RAM thành dữ liệu bền vững sau process death. |
| **Room** | RoomDatabase, DAO | Lớp tổ chức truy cập SQLite và migration | Là thư viện quản lý dữ liệu, không phải phiên bản SQLite mới của OS. |
| **WorkManager** | OneTimeWorkRequest, Worker | Lập lịch công việc nền có thể trì hoãn, theo ràng buộc và cơ chế phù hợp | Không bảo đảm chạy ngay hoặc bỏ qua hạn chế hệ điều hành. |
| **Jetpack Compose** | Composable, Material UI toolkit | Xây UI khai báo, quản lý trạng thái và thành phần giao diện | Không phải một phiên bản Android OS mới. |
| **Navigation** | NavController, NavHost | Quản lý hành trình và back stack theo mô hình thư viện | Không cấp thêm khả năng hệ thống không có. |

**Phân biệt thuật ngữ:** AndroidX là không gian package và các thư viện hỗ trợ; **Jetpack** là tên tập hợp các thành phần/phương pháp phát triển Android, đa số dùng thư viện AndroidX. **Compat** thường xuất hiện trong tên các lớp có mục tiêu bọc hoặc thích nghi hành vi trên nhiều phiên bản. Tuy nhiên, **đừng suy ra mọi lớp trong AndroidX đều là compat wrapper**.

### 3.1. “Tương thích” thường có ba mức

1. **API thống nhất:** thư viện cung cấp một cách gọi chung, tự chọn cách thực hiện tùy phiên bản Android.
2. **Hành vi thay thế hợp lý:** thư viện tự hiện thực một phần giao diện/logic trên bản cũ để người dùng có trải nghiệm gần nhau.
3. **Không thể thay thế đầy đủ:** nếu tính năng yêu cầu hỗ trợ của OS, phần cứng, quyền hoặc dịch vụ đặc thù, thư viện chỉ có thể kiểm tra, giảm khác biệt hoặc yêu cầu fallback.

Ví dụ, **ContextCompat.getColor** có thể giúp lấy màu qua các cách xử lý khác nhau của Android. **NotificationCompat.Builder** giúp xây thông báo với API thuận tiện trên nhiều phiên bản, nhưng **notification channels** vẫn chỉ là khả năng OS từ API 26; **POST_NOTIFICATIONS** vẫn tuân theo cơ chế quyền từ API 33 khi áp dụng.

### 3.2. AndroidX khác Google Play services và SDK bên thứ ba

Không nên gộp các nhóm sau thành một:

- **API nền tảng:** được cung cấp bởi Android chạy trên thiết bị.
- **AndroidX/Jetpack:** phần lớn là thư viện ứng dụng do dự án khai báo và nhận bản cập nhật độc lập với OS.
- **Google Play services / Google APIs:** có thể phụ thuộc một thành phần dịch vụ được cài trên thiết bị và chính sách của nhà cung cấp; không phải mọi thiết bị Android đều có.
- **SDK bên thứ ba hoặc của hãng thiết bị:** phụ thuộc giấy phép, phần cứng, dịch vụ hoặc phiên bản do nhà cung cấp kiểm soát.

Ví dụ: **LocationManager** là API nền tảng, còn **Fused Location Provider** thường dùng qua Google Play services là một giải pháp dịch vụ khác. Không thể chỉ đổi import thành **androidx.** để nhận được mọi khả năng định vị hợp nhất. Nếu ứng dụng cần chạy trên thiết bị thiếu Google Play services, phải đánh giá cơ chế kiểm tra sự sẵn có và đường xử lý thay thế ngay trong thiết kế.

## 4. Bốn con số phiên bản dễ bị nhầm lẫn

Trong project Android có ít nhất bốn khái niệm liên quan đến tương thích:

| Khái niệm | Xác định điều gì? | Không có nghĩa là gì? |
|---|---|---|
| **compileSdk** | Mức Android SDK được dùng để biên dịch và nhận diện các API nền tảng | Không nâng cấp Android trên thiết bị người dùng. |
| **minSdk** | API level tối thiểu ứng dụng khai báo hỗ trợ cài/chạy | Không tự xử lý các lời gọi API mới trên OS cũ. |
| **targetSdk** | Mức API mà ứng dụng hướng tới; có thể tác động các hành vi tương thích và chính sách OS | Không giới hạn ứng dụng chỉ chạy trên đúng phiên bản đó. |
| **Runtime API level** | Phiên bản hệ điều hành đang thực sự chạy, đọc bằng Build.VERSION.SDK_INT | Không đồng nghĩa với phiên bản compileSdk của bản build. |

Ví dụ cấu hình Gradle Kotlin DSL **mang tính minh họa**, không phải khuyến nghị bắt buộc về phiên bản phát hành:

~~~kotlin
android {
    namespace = "com.example.fieldnotes"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.fieldnotes"
        minSdk = 23
        targetSdk = 35
    }
}
~~~

Ứng dụng trong ví dụ được biên dịch với Android SDK API 35, khai báo hỗ trợ thiết bị từ API 23, và target API 35. **Trên thiết bị API 23, mã gọi trực tiếp một phương thức mới chỉ có ở API 26 vẫn cần bảo vệ bằng kiểm tra phù hợp**; compiler cho phép gọi vì compileSdk biết phương thức đó, không phải vì phương thức đã tồn tại trên máy.

**Đừng chép những số phiên bản trong ví dụ sang dự án thật.** Chọn compileSdk theo toolchain và thư viện đang dùng, minSdk theo tập thiết bị cần hỗ trợ, targetSdk theo hành vi đã kiểm thử và yêu cầu phát hành hiện hành. Một số thư viện cũng quy định minSdk hoặc mức compileSdk tối thiểu riêng.

### 4.1. Hướng kiểm tra phiên bản khi chạy

Trong Kotlin, có thể kiểm tra API level:

~~~kotlin
import android.os.Build

fun supportsNotificationChannels(): Boolean {
    return Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
}
~~~

**Build.VERSION_CODES.O** tương ứng API 26; hằng số này chỉ dùng để đặt điều kiện rõ nghĩa. Với API ra đời sau compileSdk đang chọn, hằng tên mới có thể không được biết trong lúc biên dịch. Khi dự án nâng cấp compileSdk, cần chạy lại phân tích tương thích và test.

### 4.2. Annotation không thay kiểm tra runtime

Annotation **@RequiresApi** giúp mô tả/kiểm tra mức API yêu cầu cho một đoạn mã khi lint hoặc công cụ hỗ trợ được cấu hình. Nó **không tự ngăn lời gọi chạy trên bản Android cũ**.

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun createChannelIfSupported(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager =
            context.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(
                "sync_status",
                "Trạng thái đồng bộ",
                NotificationManager.IMPORTANCE_DEFAULT
            )
        )
    }
}
~~~

Đoạn mã minh họa dùng **runtime guard** để chỉ chạy lời gọi NotificationChannel trên hệ điều hành hỗ trợ. Trong ứng dụng thực, tên kênh nên dùng resource bản địa hóa; các import dư hoặc annotation không dùng không nên được giữ lại. Không dùng **@SuppressLint("NewApi")** làm cách thay thế cho điều kiện đúng: việc tắt cảnh báo không tạo ra API trên máy cũ.

## 5. Sơ đồ lựa chọn nguồn API

~~~mermaid
flowchart TD
    A["Nhu cầu tính năng của ứng dụng"] --> B{"Android platform API đã có trên minSdk?"}
    B -- "Có" --> C["Có thể gọi trực tiếp, vẫn kiểm tra quyền và khả năng thiết bị"]
    B -- "Không" --> D{"Có AndroidX/Jetpack API phù hợp?"}
    D -- "Có" --> E["Đọc phạm vi tương thích và hành vi theo OS"]
    D -- "Không" --> F{"Có giải pháp thay thế nghiệp vụ an toàn?"}
    E --> G{"Thư viện thực hiện được hành vi cần trên OS cũ?"}
    G -- "Có" --> H["Dùng thư viện, kiểm thử nhiều API level"]
    G -- "Không hoặc chỉ một phần" --> F
    F -- "Có" --> I["Thiết kế fallback và thông điệp cho người dùng"]
    F -- "Không" --> J["Nâng minSdk hoặc thay đổi phạm vi tính năng có căn cứ"]
    C --> K["Kiểm thử trên thiết bị, quyền, lifecycle và targetSdk"]
    H --> K
    I --> K
    J --> K
~~~

Đây là **quy trình ra quyết định**, không phải quy tắc rằng luôn phải chọn AndroidX. Nếu API nền tảng đã đơn giản, ổn định và đáp ứng minSdk, gọi trực tiếp có thể ít phụ thuộc hơn. Nếu thư viện tương thích có hành vi được duy trì và kiểm thử tốt trên nhiều phiên bản, dùng thư viện có thể giảm mã rẽ nhánh thủ công.

## 6. Các chiến lược tương thích cụ thể

| Chiến lược | Làm gì? | Ví dụ | Giới hạn |
|---|---|---|---|
| **Gọi trực tiếp API nền tảng** | Dùng lớp/hàm android.* trên OS hỗ trợ | Đọc API có từ minSdk, thao tác với PackageManager | Phải tuân thủ quyền và hành vi trên từng phiên bản. |
| **Runtime API guard** | Dựa vào Build.VERSION.SDK_INT để chọn nhánh | Tạo NotificationChannel chỉ từ API 26 | Nhánh fallback phải có ý nghĩa nếu tính năng không tồn tại. |
| **Compat wrapper** | Dùng API thư viện thống nhất cách gọi | NotificationCompat, ContextCompat | Không tự thêm tính năng hệ điều hành thiếu. |
| **Capability/feature detection** | Kiểm tra phần cứng hoặc tính năng được công bố | hasSystemFeature(FEATURE_CAMERA_ANY) | Có phần cứng không có nghĩa quyền đã được cấp hoặc thiết bị đang sẵn sàng. |
| **Thay thế trải nghiệm** | Cung cấp hành động khác khi không có khả năng mong muốn | Cho nhập mã bằng tay nếu không thể quét | Phải được nghiệp vụ và UX chấp nhận. |
| **Nâng minSdk** | Chủ động ngừng hỗ trợ OS quá cũ | Tính năng bắt buộc phụ thuộc OS mới | Tác động tập người dùng, thiết bị doanh nghiệp và kế hoạch nâng cấp. |
| **Desugaring** | Hỗ trợ một số đặc tính ngôn ngữ/API thư viện Java theo cấu hình toolchain | Một số Java language/library APIs trên Android cũ | **Không backport tùy ý các Android framework APIs**. |

### 6.1. Feature detection thường cần hơn một câu hỏi

Ví dụ muốn chụp ảnh:

1. Thiết bị có camera phù hợp không?
2. Ứng dụng định dùng **camera API trực tiếp** hay gọi một ứng dụng camera/bộ chọn ảnh hệ thống?
3. Với cách tích hợp đã chọn, có cần khai báo và yêu cầu quyền **CAMERA** không?
4. Quyền hiện đã cấp, bị từ chối hay bị thu hồi?
5. Camera có khả dụng trong hoàn cảnh đó không, hay đang bị ứng dụng khác chiếm?
6. Có phương án chọn ảnh từ thư viện hoặc lưu báo cáo chưa có ảnh không?

**Lưu ý:** chọn ảnh có sẵn bằng cơ chế hệ thống (ví dụ photo picker) không có cùng yêu cầu quyền với việc ứng dụng trực tiếp điều khiển camera. Không xin quyền quá mức chỉ vì màn hình có nút “Thêm ảnh”. Yêu cầu quyền phải khớp cách thực hiện và chức năng thật sự cần.

### 6.2. Thư viện tương thích không phải một bản sao OS

Một thư viện có thể chọn phương án tốt nhất tùy API level, nhưng không thể tự tạo các thứ chỉ có hệ điều hành quản lý, chẳng hạn:

- Mô hình quyền riêng tư và hộp thoại hệ thống đã được thêm ở phiên bản Android mới.
- Một dịch vụ nền tảng hoặc khả năng phần cứng chưa có trên thiết bị.
- Quy tắc bảo mật mới do hệ điều hành thực thi.
- Cam kết công việc nền chạy chính xác thời điểm dù OS đang giới hạn pin.

Nếu tính năng bắt buộc phụ thuộc các khả năng đó, phải thiết kế fallback, giới hạn hỗ trợ hoặc thay đổi yêu cầu sản phẩm. Không giấu khác biệt bằng một interface rồi thông báo thành công sai cho người dùng.

## 7. Ví dụ chuyên sâu: NotificationManager và NotificationCompat

Đây là ví dụ giúp thấy rõ ba lớp:

1. **API nền tảng:** NotificationManager, NotificationChannel và cơ chế quyền của hệ điều hành.
2. **Lớp tương thích:** NotificationCompat.Builder, NotificationManagerCompat.
3. **Quy trình ứng dụng:** khi nào gửi, trạng thái đồng bộ thật, lời nhắc xin quyền, nội dung và thao tác khi người dùng nhấn thông báo.

### 7.1. Manifest và điều kiện theo phiên bản

Nếu ứng dụng có loại thông báo chịu quyền thông báo runtime trên Android 13 trở lên, khai báo permission phù hợp trong manifest:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.POST_NOTIFICATIONS" />
    <!-- Những thành phần ứng dụng khác được khai báo ở phần application. -->
</manifest>
~~~

Khai báo manifest **không đồng nghĩa người dùng đã cấp quyền**. Việc yêu cầu quyền và xử lý từ chối cần diễn ra trong ngữ cảnh UX phù hợp. Một số loại thông báo và hành vi có ngoại lệ hoặc chính sách riêng; khi triển khai, phải tra cứu yêu cầu của loại thông báo cụ thể và targetSdk hiện hành.

### 7.2. Mã minh họa có điều kiện runtime và compat

Ví dụ Kotlin sau giả định project đã thêm AndroidX Core và có các resource **sync_channel_name**, **sync_title**, **sync_pending**, **ic_notification**. Các import và class đủ để minh họa đường xử lý thông báo, nhưng **chưa bao gồm luồng xin quyền trong Activity, thao tác gửi thực tế và các trạng thái kênh riêng**:

~~~kotlin
import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat

private const val SYNC_CHANNEL_ID = "sync_status"

fun ensureSyncChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager =
            context.getSystemService(NotificationManager::class.java)
        manager.createNotificationChannel(
            NotificationChannel(
                SYNC_CHANNEL_ID,
                context.getString(R.string.sync_channel_name),
                NotificationManager.IMPORTANCE_DEFAULT
            )
        )
    }
}

fun hasGeneralNotificationAccess(context: Context): Boolean {
    if (!NotificationManagerCompat.from(context)
            .areNotificationsEnabled()) return false

    return Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED
}

fun buildSyncNotification(context: Context): Notification {
    ensureSyncChannel(context)
    return NotificationCompat.Builder(context, SYNC_CHANNEL_ID)
        .setSmallIcon(R.drawable.ic_notification)
        .setContentTitle(context.getString(R.string.sync_title))
        .setContentText(context.getString(R.string.sync_pending))
        .build()
}
~~~

**Đọc mã theo trách nhiệm:**

- **Build.VERSION.SDK_INT >= O**: nhánh gọi trực tiếp API nền tảng NotificationChannel chỉ khi OS hỗ trợ.
- **NotificationCompat.Builder**: thư viện giúp xây thông báo cho nhiều phiên bản Android, nhưng không thay thế việc đăng ký kênh khi cần.
- **NotificationManagerCompat.areNotificationsEnabled**: kiểm tra trạng thái thông báo chung hữu ích, **không chứng minh một kênh cụ thể đang được bật**.
- **ContextCompat.checkSelfPermission** và điều kiện API 33: kiểm tra quyền khi hệ điều hành sử dụng quyền này trong trường hợp áp dụng; không thực hiện hành động xin quyền.
- **buildSyncNotification**: chỉ tạo đối tượng Notification, **chưa gửi**. Khi triển khai gửi thực tế cần kiểm tra quyền, kênh, cấu hình thông báo, hành động khi nhấn và tránh lặp thông báo.

Vì ví dụ sử dụng hằng **Build.VERSION_CODES.TIRAMISU** và quyền **POST_NOTIFICATIONS**, compileSdk phải đủ mới để biết các biểu tượng đó. Để tương thích hành vi với phiên bản Android cũ, mã vẫn phải được thử trên runtime cũ. Không phát thông báo chỉ vì build thành công.

### 7.3. Khi nào cần thiết kế fallback?

| Hệ điều hành | Câu hỏi kỹ thuật | Tác động UX |
|---|---|---|
| API dưới 26 | Chưa có NotificationChannel | Không yêu cầu kênh trên thiết bị đó; vẫn dùng API thông báo phù hợp. |
| API từ 26 | Kênh đã được tạo trước khi thông báo hay chưa? | Người dùng có thể tùy chỉnh/tắt kênh theo thiết lập OS. |
| API từ 33 | Người dùng đã cho phép thông báo khi loại thông báo cần quyền chưa? | Nếu từ chối, ứng dụng vẫn phải hiển thị trạng thái quan trọng trong màn hình. |
| Mọi phiên bản | Có bị tắt thông báo, giới hạn môi trường hoặc lỗi phân phối không? | Không coi thông báo là bằng chứng giao dịch đã hoàn tất. |

Trong ứng dụng báo cáo ngoại tuyến, trạng thái **“Đã đồng bộ”** chỉ được quyết định từ xác nhận dữ liệu đáng tin cậy của backend. Việc hiển thị notification hoặc AndroidX trả về kết quả tạo thông báo thành công không chứng minh máy chủ đã nhận biên bản.

## 8. Ví dụ quyền truy cập: AndroidX giúp tổ chức luồng, không cấp quyền thay OS

AndroidX Activity cung cấp **Activity Result APIs** để nhận kết quả từ các tác vụ, trong đó có việc yêu cầu quyền. AndroidX Core có **ContextCompat.checkSelfPermission**. Hai thành phần giảm mã xử lý kiểu cũ và hỗ trợ quản lý kết quả cùng vòng đời, nhưng **quyết định cấp quyền vẫn thuộc người dùng và hệ điều hành**.

Ví dụ khung Activity cho trường hợp ứng dụng **trực tiếp dùng camera** và đã khai báo quyền CAMERA trong manifest:

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class CaptureActivity : ComponentActivity() {

    private val askCameraPermission =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                openCameraWorkflow()
            } else {
                showCameraAlternative()
            }
        }

    fun beginCapture() {
        val available = packageManager.hasSystemFeature(
            PackageManager.FEATURE_CAMERA_ANY
        )
        if (!available) {
            showCameraAlternative()
            return
        }

        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            openCameraWorkflow()
        } else {
            askCameraPermission.launch(Manifest.permission.CAMERA)
        }
    }

    private fun openCameraWorkflow() {
        // Khởi động luồng camera theo SDK và quy tắc sản phẩm.
    }

    private fun showCameraAlternative() {
        // Cho chọn ảnh có sẵn hoặc giải thích cách tiếp tục hợp lệ.
    }
}
~~~

Đây là **khung học tập**; cách khởi tạo camera, cấu hình lifecycle, quyền và màn hình giải thích phải được triển khai theo nhu cầu thật. Nếu người dùng từ chối nhiều lần hoặc quyền bị giới hạn theo hành vi hệ thống, không được cố ép hộp thoại xuất hiện lại liên tục. Khi có thể, thiết kế lựa chọn ít quyền hơn, chẳng hạn dùng bộ chọn ảnh hệ thống thay vì yêu cầu quyền truy cập ảnh toàn bộ.

**Điểm cần ghi nhớ:** một thư viện tương thích có thể giúp **chuẩn hóa cách yêu cầu và nhận kết quả**, nhưng **không bảo đảm quyền được cấp**, không tạo ra phần cứng chưa có và không miễn cho ứng dụng trách nhiệm xử lý từ chối.

## 9. AndroidX giúp quản lý vòng đời và trạng thái, nhưng không thay lưu trữ bền vững

Một nhầm lẫn khác là coi AndroidX ViewModel hoặc SavedStateHandle như nơi lưu vĩnh viễn mọi dữ liệu. Các công cụ này giúp tổ chức **trạng thái giao diện** theo vòng đời, ví dụ tab đang mở, bộ lọc hoặc dữ liệu cần dựng lại khi Activity được tạo lại trong một số tình huống. Tuy nhiên:

- **ViewModel** không phải cơ sở dữ liệu, và không duy trì mãi sau khi tiến trình bị hệ điều hành kết thúc.
- **SavedStateHandle** hỗ trợ một số dạng trạng thái có thể khôi phục theo cơ chế lưu trạng thái, không thay thế việc lưu ảnh lớn hoặc dữ liệu nghiệp vụ quan trọng xuống bộ nhớ bền vững.
- **Room/SQLite hoặc cơ chế lưu trữ thích hợp** có thể dùng để lưu bản nháp; ứng dụng vẫn phải thiết kế giao dịch, schema migration và bảo vệ thông tin.
- **Thông báo “Đã lưu”** chỉ hợp lệ sau khi thao tác lưu tương ứng hoàn tất theo cam kết sản phẩm, không chỉ sau khi giá trị được gán vào biến UI.

Ví dụ: nhân viên nhập biên bản trong tầng hầm không có mạng, đang chuyển sang ứng dụng gọi điện rồi hệ điều hành kết thúc tiến trình. Khi mở lại, biên bản đã xác nhận lưu phải được nạp từ nguồn bền vững, không chỉ từ ViewModel trước đó.

### 9.1. Cách phân chia dữ liệu

| Loại trạng thái | Ví dụ | Trách nhiệm thường hợp lý |
|---|---|---|
| UI thuần túy | Tab, trạng thái mở dialog, vị trí cuộn | Compose/View, ViewModel, SavedStateHandle khi cần. |
| Dữ liệu bản nháp có giá trị nghiệp vụ | Ghi chú, ảnh, công việc đang nhập | Repository + cơ sở dữ liệu/tệp bền vững. |
| Kết quả công việc nền | Bản ghi đang chờ đồng bộ, retry | WorkManager hoặc cơ chế phù hợp + lưu trạng thái nghiệp vụ. |
| Trạng thái máy chủ | Báo cáo đã nhận, giao dịch được xác nhận | Dịch vụ backend là nguồn xác nhận; client lưu/cache và đồng bộ có kiểm soát. |

## 10. WorkManager: thư viện Jetpack không đồng nghĩa “tác vụ nền chạy ngay”

**WorkManager** là thư viện AndroidX giúp định nghĩa và lập lịch những công việc nền cần có khả năng được tiếp tục theo các ràng buộc được hỗ trợ. Nó lựa chọn cơ chế lập lịch thích hợp bên dưới theo phiên bản Android và điều kiện môi trường, nhưng vẫn chịu giới hạn về pin, mạng, tác vụ nền và chính sách hệ điều hành.

Ứng dụng có thể dùng WorkManager cho **đồng bộ bản nháp**, **tải thông tin khi có mạng** hoặc việc nền được phép trì hoãn. Không nên dùng nó như bảo đảm “đúng 10:00:00 phải chạy” hoặc thay thế một dịch vụ trực tiếp đang phục vụ tương tác thời gian thực của người dùng.

Ví dụ Kotlin minh họa tạo một yêu cầu đồng bộ **một lần**, có ràng buộc mạng:

~~~kotlin
import android.content.Context
import androidx.work.Constraints
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager

fun enqueuePendingSync(context: Context) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncDraftsWorker>()
        .setConstraints(constraints)
        .build()

    WorkManager.getInstance(context).enqueue(request)
}
~~~

**SyncDraftsWorker** là lớp Worker do dự án phải tự định nghĩa và kiểm thử; đoạn mã trên không phải một tính năng đồng bộ hoàn chỉnh. Trong dự án thực, cần:

1. Lưu danh sách bản nháp và trạng thái đồng bộ bền vững.
2. Thiết kế retry, backoff, kiểm tra phiên đăng nhập và bảo vệ dữ liệu.
3. Chọn cách đặt tên/ghép yêu cầu công việc để tránh enqueue vô hạn những công việc trùng lặp khi người dùng nhấn nhiều lần.
4. Dùng **idempotency key** hoặc cơ chế tương ứng ở backend để tránh tạo bản ghi trùng khi server đã nhận nhưng phản hồi mạng thất lạc.
5. Hiển thị trạng thái người dùng nhìn thấy mà không phụ thuộc công việc nền sẽ chạy ngay.

Đôi khi ứng dụng cần một tác vụ thực sự cấp bách hoặc liên quan trực tiếp đến tương tác hiện tại; lúc ấy phải xem xét loại công việc, foreground service, hạn chế OS, quyền và quy định hiện hành thay vì cố ép WorkManager đáp ứng mọi yêu cầu. **Thư viện không được phép vượt qua chính sách của hệ điều hành**.

## 11. Giao diện: AndroidX AppCompat, Material và Compose có vai trò khác nhau

Trong dự án Android sử dụng **Views**, AppCompat có thể hỗ trợ Activity, theme và hành vi nhất quán qua nhiều phiên bản. Với **Jetpack Compose**, lập trình viên xây UI theo mô hình khai báo, sử dụng các thư viện Compose phù hợp. **Material Components** hoặc **Material Design 3** là các hệ thống thành phần/quy tắc thiết kế; chúng không đồng nghĩa với một lớp tương thích cho mọi API nền tảng.

| Lựa chọn | Vấn đề chính giải quyết | Khi đánh giá cần kiểm tra |
|---|---|---|
| android.view / android.widget | Xây UI bằng các thành phần framework Android | API level, hành vi hệ điều hành, quyền truy cập hoặc thay đổi cấu hình. |
| AppCompat | Hỗ trợ nhiều thành phần UI/theme trên dự án dựa vào Views | Sự nhất quán của theme, dependency và tương thích với các phiên bản Android hỗ trợ. |
| Jetpack Compose | Xây UI khai báo và quản lý trạng thái UI | Phiên bản toolchain, các thư viện, minSdk, navigation, accessibility và performance. |
| Material Components / Compose Material | Thành phần UI có hệ thiết kế nhất quán | Không nhầm UI component với quyền hoặc khả năng nền tảng. |
| WindowInsetsCompat | Tiếp cận thông tin insets qua API hỗ trợ | Kiểm tra layout edge-to-edge trên từng phiên bản OS; thư viện không tự sửa mọi bố cục. |

**Ví dụ về WindowInsets:** một lớp tương thích có thể cung cấp cách truy vấn hoặc tiếp nhận insets nhất quán hơn, nhưng đội ngũ vẫn phải quyết định nội dung nào nằm dưới status bar, thanh điều hướng, bàn phím ảo và vùng cử chỉ. Khi targetSdk hoặc OS thay đổi hành vi edge-to-edge, chỉ nâng thư viện mà không chạy UI test là chưa đủ.

## 12. Core library desugaring khác với API compatibility

Trong dự án Android có hai vấn đề kỹ thuật dễ bị trộn:

1. **Dùng cấu trúc ngôn ngữ Java/Kotlin và một số API thư viện Java** trên môi trường Android cũ.
2. **Gọi một API thuộc Android framework được thêm ở phiên bản hệ điều hành mới**.

Toolchain Android có thể hỗ trợ một số tính năng/ngôn ngữ hoặc **core library desugaring** theo cấu hình Gradle và phiên bản công cụ, giúp một tập API thư viện Java hoạt động trên các thiết bị cũ hơn. Nhưng điều này **không làm NotificationChannel tồn tại trên Android trước API 26** và không thay thế việc kiểm tra quyền nền tảng.

| Trường hợp | Hướng tiếp cận |
|---|---|
| Sử dụng một đặc tính ngôn ngữ được công cụ build hỗ trợ chuyển đổi | Kiểm tra phiên bản Kotlin/Java, Android Gradle Plugin và cấu hình build. |
| Sử dụng một API thư viện Java thuộc phạm vi core library desugaring | Bật cơ chế phù hợp, kiểm tra danh sách API thực sự được hỗ trợ. |
| Gọi API mới thuộc package android.* | Kiểm tra runtime API level, dùng compat/fallback nếu có, hoặc nâng minSdk. |
| Muốn dùng một tính năng của Google Play services | Kiểm tra package/dịch vụ, quyền, phiên bản và điều kiện có trên thiết bị. |

Không bật thêm một cơ chế build theo cảm tính khi gặp lỗi. Đọc lỗi cụ thể và phân biệt **compile-time API availability**, **runtime OS availability** và **dependency compatibility**.

## 13. Quản lý dependency AndroidX mà không gây nợ kỹ thuật

Thư viện được cập nhật độc lập với OS có ưu điểm là có thể sửa lỗi hoặc bổ sung hành vi mà không cần chờ người dùng nâng cấp Android. Đổi lại, ứng dụng phải quản lý **phiên bản thư viện, yêu cầu minSdk/compileSdk, khả năng tương thích Kotlin/AGP và kích thước dependency**.

Ví dụ với **Gradle version catalog** đã được khai báo trong dự án, dependency có thể trông như:

~~~kotlin
dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.ktx)
    implementation(libs.androidx.work.runtime.ktx)
}
~~~

Đoạn trên chỉ là ví dụ về cách dùng **alias** đã định nghĩa. Nó **không thể build nếu dự án chưa khai báo các alias tương ứng** trong version catalog. Không nên tự thêm mọi thư viện AndroidX chỉ vì chúng phổ biến; chọn những thư viện thực sự giải quyết yêu cầu đã có.

Khi lựa chọn hoặc nâng cấp thư viện:

- Xác minh nguồn chính thức, yêu cầu minSdk/compileSdk, phiên bản Kotlin/compiler, AGP và các phụ thuộc liên quan.
- Đọc thay đổi hành vi, API bị deprecate và hướng dẫn migration của phiên bản mục tiêu.
- Kiểm tra dependency graph để tránh trùng hoặc kéo thêm thư viện lớn ngoài nhu cầu.
- Chạy **unit, integration, UI test** và thử trên các OS mục tiêu sau khi nâng cấp.
- Đánh giá rủi ro bảo mật, vòng đời hỗ trợ và giấy phép của dependency.
- Giữ build có thể tái tạo qua version catalog, khóa phiên bản hoặc cơ chế quản trị dependency thích hợp.

**BOM (Bill of Materials)** chỉ đồng bộ phiên bản trong phạm vi các artifact mà nó quản lý. Chẳng hạn Compose BOM giúp điều phối các phiên bản thư viện Compose được bao gồm, nhưng không tự bảo đảm tương thích với mọi Kotlin compiler plugin, Android Gradle Plugin hay các dependency không thuộc BOM đó.

## 14. Khi dùng Flutter hoặc React Native, vấn đề Android vẫn tồn tại

Đa nền tảng có thể chia sẻ giao diện hoặc nghiệp vụ, nhưng mọi tính năng cần camera, thông báo, Bluetooth, vị trí, lưu trữ hoặc tác vụ nền cuối cùng vẫn dựa vào khả năng của hệ điều hành Android và các module native/plugin tương ứng.

| Tình huống | Nếu viết SDK gốc | Nếu dùng giải pháp đa nền tảng |
|---|---|---|
| API Android chỉ có từ một mức OS | Tự guard hoặc dùng AndroidX compat/fallback | Plugin phải có guard/fallback tương ứng; framework không tự thêm OS API. |
| Quyền camera/thông báo | Khai báo manifest, xin quyền, xử lý từ chối | Plugin vẫn cần manifest, quyền và UX phù hợp. |
| Công việc nền | WorkManager hoặc cơ chế hệ thống phù hợp | Module/plugin nền vẫn bị OS hạn chế; kiểm thử thực tế. |
| Giao diện edge-to-edge | Views/Compose và insets | Framework/plugin vẫn phải xử lý insets và hành vi OS. |
| Phiên bản Android hỗ trợ | minSdk, targetSdk và dependency | Build native Android vẫn có minSdk/targetSdk và yêu cầu plugin. |
| Thư viện Google Play services | Kiểm tra dịch vụ có tồn tại không | Plugin tích hợp dịch vụ cũng cần xử lý thiết bị không có dịch vụ. |

Khi quyết định native hay đa nền tảng, hãy thử sớm **tích hợp có rủi ro cao nhất**, chẳng hạn đồng bộ nền, SDK phần cứng đặc thù hoặc quyền phiên bản mới. Một màn hình demo chạy được trên một thiết bị Android không chứng minh plugin tương thích với toàn bộ thiết bị sản phẩm sẽ hỗ trợ.

Đối với iOS, có SDK và cơ chế tương thích riêng của Apple; AndroidX **không phải** thư viện chạy trực tiếp trên iOS. Có thể chia sẻ logic ở tầng đa nền tảng, nhưng khả năng OS, quyền và quy tắc phát hành vẫn cần được xử lý cho từng nền tảng.

## 15. Thiết lập ma trận kiểm thử theo năng lực thật

Không nên chỉ kiểm thử trên emulator mới nhất. Cần phối hợp **minSdk, các mốc có thay đổi hành vi, targetSdk, quyền, thiết bị và tích hợp dịch vụ**. Ví dụ một app có minSdk 23, dùng notification channel, quyền thông báo và lưu offline:

| Môi trường thử | Điều cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| Android API 23 (nếu thuộc minSdk) | Xin quyền camera khi cần; không gọi NotificationChannel | Không crash vì API chưa có; luồng camera có fallback. |
| Android API 26 | Tạo notification channel trước khi phát thông báo liên quan | Thông báo dùng kênh đúng; người dùng có thể quản lý kênh. |
| Android API 33 | Yêu cầu quyền POST_NOTIFICATIONS khi áp dụng; xử lý từ chối | Không tự nhận đã được cấp quyền, app vẫn cho xem trạng thái trong màn hình. |
| Một phiên bản OS mới được sản phẩm hỗ trợ | Thay đổi hành vi theo targetSdk, quyền và chính sách nền | Vẫn hoàn thành tác vụ trong các hạn chế mới. |
| Thiết bị có và không có Google Play services (nếu phù hợp thị trường) | Tính năng phụ thuộc dịch vụ ngoài OS | Nhận diện thiếu dịch vụ và có giải pháp được chấp nhận. |
| Thiết bị camera yếu/không có tính năng cụ thể | Capability check và quyền bị từ chối | Không crash; có đường tiếp tục hợp lệ. |
| Mạng chập chờn, ứng dụng vào nền | WorkManager/retry và lưu bản nháp | Không mất dữ liệu đã lưu, không gửi trùng và không hứa đồng bộ ngay. |
| Chữ lớn/TalkBack và màn hình nhỏ | Các thành phần AppCompat/Compose, nhãn trạng thái | Nội dung và thao tác vẫn dễ hiểu, truy cập được. |

Nếu app có minSdk cao hơn API 23, không cần giữ API 23 trong ma trận, nhưng phải kiểm thử **phiên bản thấp nhất thật sự hỗ trợ**. Nếu thư viện mới nâng minSdk hoặc thay đổi behavior, ma trận phải được cập nhật. Thử cả Android Emulator và thiết bị thật để nhận diện khác biệt về camera, pin, tác vụ nền và dịch vụ bên thứ ba.

### 15.1. Bài kiểm thử Gherkin minh họa

~~~gherkin
Feature: Hoạt động tương thích trên nhiều phiên bản Android

  Scenario: Hiển thị thông báo trên hệ điều hành trước API 26
    Given ứng dụng đang chạy trên Android trước API 26 trong phạm vi hỗ trợ
    When một báo cáo chuyển sang trạng thái chờ đồng bộ
    Then ứng dụng không gọi API tạo NotificationChannel
    And màn hình vẫn hiển thị đúng trạng thái "Chờ đồng bộ"

  Scenario: Người dùng từ chối thông báo trên Android 13
    Given ứng dụng đang chạy trên Android API 33
    And người dùng chưa cấp quyền thông báo cần thiết
    When ứng dụng muốn thông báo kết quả đồng bộ
    Then ứng dụng tuân thủ trạng thái quyền của hệ điều hành
    And người dùng vẫn xem được kết quả đồng bộ khi mở ứng dụng

  Scenario: Không có camera phù hợp
    Given thiết bị không có khả năng camera mà ứng dụng cần
    When người dùng mở tác vụ thêm ảnh
    Then ứng dụng không khởi động trực tiếp API camera không khả dụng
    And hiển thị lựa chọn hợp lệ hoặc giải thích cách hoàn tất tác vụ

  Scenario: Đồng bộ khi mất mạng
    Given một bản nháp đã lưu bền vững trên thiết bị
    And kết nối mạng không khả dụng
    When ứng dụng xếp công việc đồng bộ theo chính sách
    Then ứng dụng không thông báo "Đã đồng bộ" trước xác nhận máy chủ
    And bản nháp còn sau khi ứng dụng được mở lại
~~~

### 15.2. Các lỗi cần phát hiện từ build đến chạy thật

| Lỗi/dấu hiệu | Nguyên nhân khả dĩ | Hướng kiểm tra |
|---|---|---|
| Compiler không tìm thấy một lớp android.* | compileSdk quá thấp cho API được viết | Đối chiếu API reference, phiên bản SDK và cấu hình build. |
| Build thành công nhưng crash trên Android cũ | Gọi API mới không có guard/compat hợp lệ | Thử runtime tại minSdk, đọc stack trace và lệnh gọi tương ứng. |
| Lint báo NewApi | Mã tham chiếu API mới hơn minSdk mà chưa có bảo vệ | Thêm kiểm tra đúng hoặc thay API; không chỉ tắt cảnh báo. |
| Không build do dependency | AndroidX phiên bản mới có yêu cầu SDK/toolchain khác | Đọc thông báo Gradle, metadata thư viện và cấu hình version. |
| Không có thông báo dù đã tạo NotificationCompat | Thiếu kênh, quyền bị từ chối, thông báo bị tắt hoặc cấu hình sai | Kiểm tra OS, target, channel, runtime permission và nhật ký. |
| Công việc WorkManager không chạy ngay | Đang chờ điều kiện hoặc bị OS trì hoãn | Xem constraints, trạng thái work và chính sách background. |
| Thiết bị A dùng được định vị, thiết bị B lỗi | Phụ thuộc Play services/phần cứng hoặc khác biệt quyền | Kiểm tra sự sẵn có của dịch vụ, feature, permission và fallback. |
| Đổi targetSdk làm hành vi khác | OS áp dụng thay đổi tương thích/quyền theo target | Đọc hướng dẫn migration và thử lại các hành trình liên quan. |
| UI bị che bởi thanh hệ thống | Insets/edge-to-edge khác theo OS/target | Kiểm tra layout ở nhiều phiên bản và kích thước màn hình. |

## 16. Bài thực hành: chọn API cho ứng dụng báo cáo hiện trường

### Đề bài

Một nhóm đang phát triển ứng dụng **báo cáo kiểm tra thiết bị** bằng Kotlin và Android SDK, có thể dùng Jetpack Compose. Sản phẩm cần hỗ trợ **Android từ API 23 trở lên** (giả định của bài), cho phép:

- Nhập biểu mẫu và **lưu cục bộ** khi không có mạng.
- Chụp hoặc chọn ảnh hư hỏng theo khả năng của thiết bị.
- Thông báo khi việc đồng bộ hoàn tất, nhưng người dùng vẫn xem được trạng thái nếu không cho phép thông báo.
- Xếp lịch đồng bộ khi kết nối khả dụng; không tạo biên bản trùng khi retry.
- Chạy trên cả thiết bị có và không có Google Play services nếu chức năng sản phẩm cho phép.

Đây là **tình huống học tập giả định**, không phải yêu cầu thật của một sản phẩm đã phát hành.

Hãy thực hiện các nhiệm vụ:

1. Lập bảng phân loại ít nhất **tám API/thành phần** dùng trong sản phẩm: đâu là android.* nền tảng, đâu là AndroidX/Jetpack, đâu có thể là Google Play services hoặc SDK bên thứ ba.
2. Viết một đoạn giải thích sự khác biệt giữa **compileSdk, minSdk, targetSdk và runtime API level**, có ví dụ thiết bị API 23 nhưng ứng dụng biên dịch bằng SDK mới hơn.
3. Chọn cách xây thông báo. Chỉ rõ vì sao **NotificationCompat không thay việc tạo channel** trên API 26+ và không thay **quyền thông báo** khi OS yêu cầu.
4. Chọn luồng thêm ảnh: khi nào cần yêu cầu CAMERA, khi nào có thể dùng hệ thống picker để giảm quyền; đề xuất fallback khi không có camera.
5. Đề xuất nơi lưu bản nháp, cách giữ trạng thái sau **process death**, nơi xếp công việc nền và cơ chế chống gửi trùng.
6. Viết một sơ đồ quyết định gồm nhánh **API khả dụng → compat → fallback → không hỗ trợ** cho ít nhất một tính năng.
7. Viết tối thiểu **năm bài thử** trên nhiều API level, bao gồm quyền bị từ chối, notification channel, mất mạng, thiết bị không có dịch vụ Google và ứng dụng bị kết thúc tiến trình.
8. Đề xuất một checklist nâng cấp AndroidX gồm phiên bản, minSdk/compileSdk, dependency graph, test hồi quy và ảnh hưởng tới phát hành.

### Tự đối chiếu

Bài làm đạt yêu cầu khi thể hiện rõ:

- **SDK nền tảng mô tả khả năng OS**, còn thư viện AndroidX có thể chuẩn hóa cách gọi hoặc hiện thực một số hành vi tương thích.
- **Không phải mọi AndroidX library đều là backport**, và không thể giả định compat wrapper cấp quyền hoặc thêm tính năng hệ điều hành chưa có.
- **Build thành công** với compileSdk mới chưa chứng minh chạy an toàn trên minSdk.
- Khi không có camera hoặc quyền bị từ chối, UX có phản hồi/đường tiếp tục, không crash.
- Đồng bộ nền có thể bị trì hoãn; dữ liệu đã lưu vẫn được giữ, chỉ thông báo thành công khi được máy chủ xác nhận.
- WorkManager và repository giúp tổ chức công việc/dữ liệu nhưng cần quy tắc retry, xung đột và idempotency thật sự.
- Có kế hoạch thử nghiệm với OS cũ, OS mới, thiết bị thật và các khác biệt dịch vụ/phần cứng.

## 17. Sai lầm thường gặp và cách tránh

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| “compileSdk mới thì Android cũ tự có API mới” | Crash hoặc không hoạt động trên thiết bị cũ | Kiểm tra runtime API level và dùng compat/fallback phù hợp. |
| “minSdk thấp là đã tương thích ngược” | Thư viện, quyền và hành vi chưa được thử | Kiểm thử trên đúng minSdk và các mốc thay đổi OS. |
| “AndroidX là một bản Android mới đóng gói trong app” | Dự đoán sai khả năng OS | Đọc hợp đồng và giới hạn từng thư viện. |
| “Mọi thư viện Jetpack đều là compat wrapper” | Áp dụng sai cho Room, Lifecycle, Compose và WorkManager | Phân biệt library quản lý kiến trúc với lớp tương thích API nền tảng. |
| “Có NotificationCompat là không cần quyền/kênh” | Thông báo không hiển thị hoặc sai chính sách | Quản lý NotificationChannel, runtime permission và trạng thái bật/tắt. |
| “@RequiresApi đủ để chạy an toàn” | Annotation không chặn lời gọi sai runtime | Dùng guard/kiến trúc điều hướng chính xác và kiểm thử. |
| “Có camera tức ứng dụng chắc chắn dùng được camera” | Thiếu quyền, phần cứng bị chiếm hoặc cách tích hợp không phù hợp | Kiểm tra feature, quyền, tình trạng tài nguyên và fallback. |
| “WorkManager bảo đảm chạy nền ngay” | Người dùng tưởng dữ liệu đã gửi dù tác vụ đang bị hoãn | Trạng thái cục bộ tách xác nhận máy chủ, retry an toàn. |
| “Bật desugaring để mọi android.* API hoạt động trên OS cũ” | Nhầm hỗ trợ Java library với Android framework | Xác định đúng loại API và phạm vi desugaring. |
| “Thiết bị Android nào cũng có Google Play services” | Lỗi ở thiết bị/địa bàn không có dịch vụ | Kiểm tra sự hiện diện và thiết kế lựa chọn thay thế. |
| “Dùng Flutter/React Native thì không cần xét API level” | Plugin vẫn gọi Android SDK và chịu giới hạn OS | Kiểm thử phần native và quyền trên thiết bị thật. |
| “Cứ nâng thư viện là có tương thích tốt hơn” | Phụ thuộc mới có thể nâng yêu cầu SDK/toolchain | Xem migration, metadata và chạy ma trận test. |

## 18. Tổng kết

**API nền tảng** là khả năng được hệ điều hành Android cung cấp trên thiết bị; **AndroidX và những thư viện hỗ trợ** là mã được đưa vào ứng dụng để cung cấp cách lập trình thuận tiện, quản lý kiến trúc hoặc giảm một phần khác biệt giữa các phiên bản. Bốn yếu tố **compileSdk, minSdk, targetSdk và runtime API level** không thể dùng thay thế cho nhau. Khi thiết kế ứng dụng di động đáng tin cậy, cần chọn đúng API, kiểm tra mức hỗ trợ và quyền ở runtime, dùng compat khi thật sự có tác dụng, tạo fallback cho tính năng thiếu, đồng thời kiểm thử vòng đời, offline và tác vụ nền trên thiết bị Android thật. Cách hiểu này cũng là cơ sở để đánh giá chính xác chi phí tích hợp native của giải pháp đa nền tảng và bảo trì ứng dụng qua nhiều đời hệ điều hành.
