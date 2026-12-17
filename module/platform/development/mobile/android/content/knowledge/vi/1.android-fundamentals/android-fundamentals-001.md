# Xác định vai trò của Android Framework, thư viện hệ thống và nhân Linux

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả trách nhiệm riêng của **Android Framework**, **thư viện hệ thống (native system libraries)** và **nhân Linux** trong một thiết bị Android.
2. Giải thích vì sao ứng dụng Kotlin/Jetpack Compose thường làm việc qua API Android thay vì trực tiếp điều khiển phần cứng.
3. Xác định vị trí của **Android Runtime (ART)**, **dịch vụ hệ thống (system services)**, **Hardware Abstraction Layer (HAL)** và **Android Jetpack** trong bức tranh tổng thể.
4. Lần theo một yêu cầu từ ứng dụng xuống các tầng hệ thống, đồng thời nhận diện tầng cần kiểm tra khi gặp lỗi.

## 1. Vì sao Android cần nhiều tầng?

Một ứng dụng Android có thể hiển thị giao diện, đọc cảm biến, lưu dữ liệu, nhận thông báo hoặc dùng camera mà không cần biết bộ xử lý, chip cảm biến hay bộ điều khiển lưu trữ cụ thể của điện thoại. Sự độc lập này có được nhờ Android phân chia trách nhiệm:

- **Android Framework** cung cấp các API và cơ chế cấp cao để ứng dụng sử dụng những khả năng của hệ điều hành.
- **Thư viện hệ thống** thực hiện các chức năng nền tảng và tác vụ chuyên biệt như đồ họa, cơ sở dữ liệu, xử lý media hoặc giao tiếp với hệ điều hành ở mức native.
- **Nhân Linux** quản lý tài nguyên phần cứng và các cơ chế cốt lõi như tiến trình, bộ nhớ, hệ thống tệp, mạng và trình điều khiển thiết bị.

Hãy hình dung ứng dụng đặt một yêu cầu: “Cho tôi biết thiết bị có cảm biến gia tốc không”. Ứng dụng có thể hỏi `SensorManager` thuộc Android Framework. Khi thực sự đăng ký nhận dữ liệu cảm biến, các dịch vụ hệ thống có thể phối hợp với HAL và trình điều khiển phần cứng. Ứng dụng không cần viết mã riêng cho từng dòng chip cảm biến.

### Bức tranh kiến trúc

```mermaid
flowchart TB
    APP["Ứng dụng Android<br/>Kotlin, Jetpack Compose, ViewModel"]
    FW["Android Framework<br/>API và các lớp hỗ trợ ứng dụng"]
    SYS["Dịch vụ hệ thống<br/>Activity, Window, Sensor, Notification..."]
    ART["Android Runtime (ART)<br/>Thực thi mã DEX, quản lý runtime"]
    LIB["Thư viện hệ thống C/C++<br/>Bionic, SQLite, Skia, media..."]
    HAL["HAL<br/>Giao diện phần cứng cho dịch vụ phù hợp"]
    K["Nhân Linux<br/>Tiến trình, bộ nhớ, bảo mật, tệp, mạng, driver"]
    HW["Phần cứng"]

    APP -->|"Gọi Android API"| FW
    APP -.->|"Mã ứng dụng chạy trên"| ART
    FW -->|"Kết nối dịch vụ qua Binder khi cần"| SYS
    FW -->|"Sử dụng khi cần"| LIB
    SYS -->|"Sử dụng thư viện native"| LIB
    SYS -->|"Gọi HAL cho phần cứng phù hợp"| HAL
    LIB -->|"System call / driver interface"| K
    HAL -->|"Giao tiếp với driver hoặc thiết bị"| K
    K --> HW
```

*Sơ đồ là mô hình khái niệm, không phải đường đi cố định cho mọi API.* Một số thư viện dùng giao diện nhân Linux trực tiếp; một số thao tác không cần HAL; ART và các thư viện nằm ở các vai trò bổ trợ chứ không tạo thành một chuỗi gọi duy nhất từ trên xuống dưới.

## 2. Android Framework: hợp đồng cấp cao cho ứng dụng

**Android Framework** là tập hợp API, lớp và cơ chế của nền tảng Android để lập trình viên xây dựng ứng dụng. Nó giúp chuyển yêu cầu ở mức nghiệp vụ hoặc giao diện thành những thao tác mà hệ thống có thể thực hiện.

Ví dụ các trách nhiệm tiêu biểu:

| Nhu cầu của ứng dụng | API hoặc thành phần Framework | Framework hỗ trợ điều gì? |
| --- | --- | --- |
| Tạo và quản lý màn hình | `Activity`, `Window`, các API giao diện | Vòng đời màn hình, cửa sổ, sự kiện tương tác |
| Gửi thông báo | `NotificationManager` | Giao tiếp với dịch vụ thông báo, áp dụng quy tắc hệ thống |
| Xem trạng thái kết nối | `ConnectivityManager` | Truy cập thông tin mạng được phép |
| Truy cập cảm biến | `SensorManager` | Liệt kê cảm biến, đăng ký và nhận sự kiện |
| Làm việc với camera | `CameraManager` và Camera2 API | Khám phá khả năng camera, yêu cầu phiên chụp |
| Đặt công việc nền theo chính sách hệ thống | `JobScheduler` | Đề xuất công việc để hệ thống xếp lịch theo điều kiện |

Framework tạo ra **một giao diện lập trình tương đối thống nhất** trên nhiều thiết bị. Nó cũng là nơi tích hợp các quy tắc quan trọng: vòng đời thành phần, giới hạn chạy nền, quyền truy cập, tương tác với dịch vụ hệ thống và khả năng tương thích giữa các phiên bản Android.

### Framework API và dịch vụ hệ thống có giống nhau không?

Không hoàn toàn. Ứng dụng gọi một lớp API như `NotificationManager` trong tiến trình của mình, nhưng một phần thao tác có thể được thực hiện bởi **dịch vụ hệ thống ở tiến trình khác**. Android thường dùng **Binder IPC** (inter-process communication, giao tiếp giữa tiến trình) để truyền yêu cầu qua ranh giới này.

- **API Framework** là điểm lập trình viên nhìn thấy và gọi.
- **System service** là thành phần hệ thống thực thi hoặc điều phối chức năng ở phía Android.
- **Binder** là một cơ chế giao tiếp giữa tiến trình, có thành phần trong không gian người dùng và hỗ trợ từ nhân Linux.

Không nên mặc định mọi lệnh gọi Framework đều cần IPC: nhiều thao tác là xử lý cục bộ, chẳng hạn tạo đối tượng hay biến đổi dữ liệu trong bộ nhớ.

### Framework khác Android Jetpack ở đâu?

Framework là một phần của **nền tảng Android** mà thiết bị cung cấp. **Android Jetpack/AndroidX** chủ yếu là bộ thư viện ứng dụng do nhà phát triển đưa vào dự án để giải quyết các nhu cầu phổ biến và tương thích với nhiều phiên bản Android.

| Thành phần | Thuộc nhóm nào? | Ví dụ vai trò |
| --- | --- | --- |
| `android.app.Activity` | Android Framework | Vòng đời và giao diện cấp Activity |
| `android.hardware.SensorManager` | Android Framework | Truy cập API cảm biến |
| `androidx.compose.*` | Jetpack Compose | Xây dựng giao diện khai báo bằng Kotlin |
| `androidx.lifecycle.ViewModel` | Jetpack Lifecycle | Quản lý trạng thái giao diện theo vòng đời |
| Room | Jetpack | Cung cấp lớp truy cập dữ liệu có kiểm tra truy vấn, dựa trên SQLite |
| WorkManager | Jetpack | Điều phối công việc nền đáng tin cậy qua các cơ chế lên lịch phù hợp |

Ví dụ: khi viết màn hình bằng **Jetpack Compose**, bạn vẫn chạy trong hệ sinh thái Android; cửa sổ, đầu vào và nhiều dịch vụ hệ điều hành vẫn liên hệ với Framework. **ViewModel** giúp quản lý trạng thái trong kiến trúc ứng dụng; nó không thay thế Android Framework hay nhân Linux.

## 3. Thư viện hệ thống: thực hiện các chức năng nền tảng

Trong kiến trúc Android, “**thư viện hệ thống**” thường chỉ các **native C/C++ libraries** dùng bởi Framework, dịch vụ hệ thống và đôi khi bởi ứng dụng qua NDK/JNI. Các thư viện này cung cấp những chức năng chuyên sâu hoặc tối ưu hiệu năng.

| Thư viện hoặc nhóm thư viện | Vai trò minh họa | Liên hệ với ứng dụng |
| --- | --- | --- |
| **Bionic libc** | C runtime library của Android, cung cấp giao diện C và nhiều hàm hệ thống | Mã native sử dụng để làm việc với hệ điều hành; Bionic khác glibc thường dùng trên nhiều bản phân phối Linux |
| **SQLite** | Công cụ cơ sở dữ liệu quan hệ nhúng | Room sử dụng SQLite để lưu và truy vấn dữ liệu cục bộ |
| **Skia** | Thư viện đồ họa 2D | Có thể tham gia vào việc vẽ chữ, hình và nội dung giao diện |
| **Thư viện media/codec** | Giải mã, mã hóa và xử lý luồng media | Các API media của nền tảng dựa vào thành phần native thích hợp |
| **Thư viện đồ họa và giao tiếp GPU** | Kết nối cơ chế dựng hình với các API và driver phù hợp | Hỗ trợ hiển thị giao diện, hoạt ảnh, video hoặc đồ họa tăng tốc |

Không phải thư viện nào cũng truy cập phần cứng trực tiếp. Chẳng hạn, SQLite xử lý SQL và quản lý cấu trúc dữ liệu; khi cần đọc/ghi tệp trên bộ nhớ thiết bị, thao tác I/O cuối cùng dựa vào các giao diện do nhân Linux cung cấp.

### Android Runtime (ART) nằm ở đâu?

**ART** là môi trường thực thi ứng dụng Android: tải và thực thi mã DEX, quản lý bộ nhớ tự động, garbage collection và tối ưu thực thi (có thể gồm biên dịch trước hoặc trong lúc chạy tùy môi trường). Khi viết Kotlin, mã nguồn được biên dịch thành bytecode phù hợp để ứng dụng Android chạy trên ART.

Cần phân biệt:

- **ART** phụ trách *chạy mã ứng dụng và các lớp được quản lý*.
- **Android Framework** phụ trách *API và mô hình ứng dụng/hệ thống*.
- **Native libraries** phụ trách *các chức năng C/C++ cụ thể*.
- **Linux kernel** phụ trách *tài nguyên và cơ chế hệ điều hành cấp thấp*.

Kotlin, ART, Framework và native libraries có thể phối hợp trong một chức năng, nhưng không đồng nghĩa với nhau.

### Ví dụ: ghi một bản ghi bằng Room

```text
Repository / ViewModel (mã Kotlin của ứng dụng)
    |
    v
Room (thư viện Android Jetpack)
    |
    v
SQLite (công cụ cơ sở dữ liệu)
    |
    v
Giao tiếp tệp và bộ nhớ của hệ điều hành
    |
    v
Linux kernel / filesystem / thiết bị lưu trữ
```

Khi một truy vấn chậm, tầng nào có thể là nguyên nhân? Có thể là SQL chưa tối ưu, khóa giao dịch, việc chạy truy vấn trên luồng chưa phù hợp hoặc I/O chậm. Không nên kết luận ngay “lỗi kernel” chỉ vì dữ liệu cuối cùng nằm trên bộ nhớ thiết bị.

## 4. Nhân Linux: nền tảng quản lý tài nguyên và bảo vệ hệ thống

Android dùng **nhân Linux đã được điều chỉnh và tích hợp cho Android**, nhưng môi trường Android ở phía trên không giống một bản phân phối Linux desktop thông thường.

Các trách nhiệm nổi bật của nhân:

| Nhóm trách nhiệm | Ví dụ cụ thể |
| --- | --- |
| **Quản lý tiến trình và luồng** | Lập lịch CPU, chuyển ngữ cảnh, ưu tiên thực thi |
| **Quản lý bộ nhớ** | Không gian địa chỉ, bộ nhớ ảo, phân trang, bảo vệ bộ nhớ |
| **Hệ thống tệp và I/O** | Truy cập tệp, bộ nhớ flash thông qua hệ thống tệp và driver |
| **Mạng** | TCP/IP, socket và các cơ chế mạng cấp thấp |
| **Trình điều khiển thiết bị** | Giao tiếp với màn hình, âm thanh, cảm biến, lưu trữ, mạng... tùy phần cứng |
| **Cơ chế bảo mật** | UID/GID, quyền tệp, cách ly tiến trình và thực thi chính sách SELinux; cung cấp hỗ trợ cho Binder IPC |

Một nhiệm vụ quan trọng là **cách ly ứng dụng**. Android cấp cho các ứng dụng danh tính hệ thống phù hợp (thường là UID riêng), kết hợp sandbox, quyền truy cập ở tầng Framework/dịch vụ và chính sách SELinux để hạn chế truy cập trái phép. Quyền truy cập camera hay vị trí không chỉ là một nút xin phép trong giao diện; thực tế còn phụ thuộc kiểm tra quyền tại các ranh giới hệ thống.

### Kernel không thay thế Framework

Nhân Linux biết cách quản lý CPU và các tài nguyên cấp thấp, nhưng không cung cấp trực tiếp các khái niệm Android như `Activity`, `NotificationChannel` hoặc vòng đời Compose. Ngược lại, Framework có thể cung cấp quy tắc ứng dụng cấp cao nhưng không tự đảm nhận công việc trình điều khiển ổ lưu trữ hoặc lập lịch CPU.

Hai ví dụ thường bị nhầm:

- **`WorkManager`** quyết định cách tổ chức và yêu cầu thực thi công việc nền trong phạm vi chính sách Android; **kernel scheduler** quyết định luồng nào được CPU chạy tại một thời điểm. Đây là hai loại “lên lịch” khác nhau.
- **Room/SQLite** tổ chức dữ liệu và truy vấn; **kernel/filesystem** quản lý thao tác tệp và I/O ở mức hệ điều hành.

## 5. HAL: cầu nối khi dịch vụ cần phần cứng cụ thể

**Hardware Abstraction Layer (HAL)** cung cấp các giao diện giữa các thành phần hệ thống Android và triển khai phần cứng cụ thể từ nhà sản xuất. Ví dụ, các dịch vụ liên quan camera, âm thanh hoặc cảm biến có thể làm việc với các HAL tương ứng.

HAL giúp hệ thống Android sử dụng khả năng phần cứng qua hợp đồng rõ ràng mà không buộc mỗi ứng dụng hiểu chi tiết mọi chip. Trên các phiên bản và thiết bị khác nhau, giao diện HAL có thể dùng những công nghệ như **AIDL** hoặc **HIDL** (đặc biệt ở các triển khai cũ).

**HAL không phải kernel driver.** HAL thường thuộc không gian người dùng; driver thuộc tầng nhân Linux. Một HAL có thể dùng driver, giao tiếp với bộ xử lý chuyên biệt hoặc tương tác với những thành phần khác tùy thiết kế thiết bị. Vì thế, không nên giả định mỗi yêu cầu phần cứng luôn đi qua một chuỗi lớp giống hệt nhau.

## 6. Lần theo một thao tác từ Kotlin xuống phần cứng

Giả sử ứng dụng cần phát hiện thiết bị có cảm biến gia tốc để quyết định có hiển thị tính năng theo chuyển động hay không.

```kotlin
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorManager

fun hasAccelerometer(context: Context): Boolean {
    val manager = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
    return manager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER) != null
}
```

**Đọc đoạn mã theo tầng:**

1. Ứng dụng Kotlin nhận một `Context` từ môi trường Android.
2. `getSystemService()` đưa ứng dụng tới API Framework là `SensorManager`.
3. `getDefaultSensor()` trả về thông tin cảm biến khả dụng (hoặc `null` khi không có loại cần tìm).
4. Nếu ứng dụng thực sự đăng ký nhận sự kiện chuyển động, hệ thống có thể đi qua dịch vụ cảm biến và Sensors HAL để nhận dữ liệu từ phần cứng, sử dụng các cơ chế driver thích hợp.

**Lưu ý:** đoạn mã trên chỉ **kiểm tra khả năng có cảm biến**, chưa đăng ký đọc giá trị gia tốc và không chứng minh đã thực hiện một lượt I/O tới driver. Muốn nhận dữ liệu, ứng dụng cần `SensorEventListener` và `registerListener()`; cần `unregisterListener()` khi không sử dụng (ví dụ khi màn hình chuyển sang trạng thái dừng) để tránh tiêu hao tài nguyên.

Khi cảm biến không có sẵn, ứng dụng nên ẩn hoặc vô hiệu hóa tính năng liên quan. Khác biệt phần cứng giữa điện thoại, máy tính bảng và thiết bị khác là bình thường; **không được giả định mọi máy Android đều có cùng cảm biến**.

### Một luồng khác: hiển thị thông báo

```text
Mã ứng dụng
  -> NotificationManager (Framework API)
  -> dịch vụ thông báo của hệ thống (giao tiếp IPC khi cần)
  -> hệ thống quản lý thông báo và giao diện
  -> các thành phần đồ họa / cửa sổ thích hợp
  -> driver hiển thị và phần cứng (khi nội dung được vẽ)
```

Bản thân quyết định **khi nào, nội dung nào và ứng dụng có quyền hiển thị thông báo hay không** chủ yếu là vấn đề chính sách và API của Android. Việc **đẩy pixel ra màn hình** đòi hỏi thêm chuỗi xử lý đồ họa và driver bên dưới. Một thao tác người dùng nhìn thấy có thể liên quan nhiều tầng nhưng mỗi tầng có trách nhiệm khác nhau.

## 7. Ứng dụng kiến trúc vào Compose, Room và WorkManager

Trong một ứng dụng Android hiện đại dùng Kotlin, Jetpack Compose, ViewModel, Room và WorkManager, có thể gắn các thành phần với kiến trúc như sau:

| Tình huống | Điểm làm việc chính của lập trình viên | Các tầng phối hợp phía dưới |
| --- | --- | --- |
| Người dùng bấm nút trên Compose | State, event handler, ViewModel | Framework xử lý cửa sổ/đầu vào; runtime và thư viện đồ họa hỗ trợ dựng hình |
| Lưu bài học đã tải để đọc ngoại tuyến | Repository, DAO, Room | SQLite thực thi truy vấn; kernel hỗ trợ I/O tệp |
| Đồng bộ dữ liệu sau khi có mạng | WorkManager, Worker, repository | Cơ chế lập lịch Android như JobScheduler trên môi trường phù hợp; Framework kiểm soát điều kiện chạy nền |
| Phát thông báo khi đồng bộ xong | Notification API | Framework/dịch vụ hệ thống kiểm tra quy tắc và hiển thị thông báo |
| Dùng cảm biến hoặc camera | SensorManager hoặc Camera API | Dịch vụ hệ thống, HAL/driver tùy loại phần cứng và đường đi cụ thể |

Ví dụ, nếu **đồng bộ khi mất mạng** bị trì hoãn, hãy kiểm tra constraint của WorkManager, trạng thái mạng và chính sách chạy nền trước. Nếu **đọc dữ liệu offline** chậm, hãy kiểm tra truy vấn Room/SQLite, chỉ mục và cách xử lý luồng. Biết ranh giới các tầng giúp tránh sửa nhầm chỗ.

## 8. Ranh giới bảo mật và tương thích

### Quyền truy cập theo lớp

Khi ứng dụng yêu cầu dùng camera hoặc vị trí, quá trình có thể liên quan:

1. **Khai báo quyền** và (với quyền thuộc nhóm cần xin khi chạy) **yêu cầu sự đồng ý của người dùng** theo quy tắc phiên bản Android.
2. **Framework và dịch vụ hệ thống** kiểm tra quyền, trạng thái và chính sách liên quan trước khi cho phép thao tác.
3. **Kernel và các thành phần bảo mật cấp thấp** tiếp tục thực thi giới hạn truy cập tiến trình, tệp hoặc driver.

Không phải mọi API đều yêu cầu quyền runtime. Và **viết mã native qua JNI/NDK không cho phép ứng dụng tự ý vượt sandbox hay bỏ qua kiểm tra quyền**.

### Tương thích API và phần cứng

- **`minSdk`** cho biết mức API Android thấp nhất ứng dụng hỗ trợ; **`targetSdk`** ảnh hưởng đến những hành vi và quy tắc tương thích mà nền tảng áp dụng. Không nên nhầm chúng với phiên bản kernel.
- Kiểm tra API có tồn tại trên phiên bản máy đang chạy trước khi sử dụng API mới; dùng cơ chế tương thích khi cần.
- Kiểm tra thiết bị có khả năng phần cứng cần dùng (camera, loại cảm biến...) và xử lý trường hợp không có.
- Dịch vụ Google Play và nhiều thư viện của bên thứ ba có thể bổ sung tính năng nhưng **không đồng nghĩa với Android Framework thuộc AOSP**; khả năng có sẵn phụ thuộc thiết bị và cấu hình.

## 9. Nhận diện tầng khi phân tích sự cố

| Hiện tượng | Nơi nên kiểm tra trước | Vì sao? |
| --- | --- | --- |
| `SecurityException` khi gọi API nhạy cảm | Permission, trạng thái app, chính sách Framework/dịch vụ | Yêu cầu bị từ chối theo quy tắc truy cập |
| Sử dụng API mới gây lỗi trên máy Android cũ | Mức API, kiểm tra phiên bản, thư viện tương thích | Framework API có thể chưa tồn tại hoặc có hành vi khác |
| Thao tác Room chậm | SQL, chỉ mục, transaction, luồng thực thi, I/O | Room/SQLite và cách dùng dữ liệu thường quyết định hiệu năng |
| Worker không chạy ngay | Constraint, quota, trạng thái mạng, lịch hệ thống | Công việc nền chịu chính sách lập lịch của Android |
| Cảm biến có trên một máy nhưng không có ở máy khác | `SensorManager`, tính năng phần cứng, HAL/driver | Khả năng thiết bị và triển khai phần cứng khác nhau |
| Lỗi chỉ xuất hiện khi chạy mã JNI/NDK | ABI, native libraries, bộ nhớ và quyền truy cập | Có thể là lỗi ở mã native hoặc tương tác hệ thống cấp thấp |

Bảng trên là **hướng khoanh vùng ban đầu**, không khẳng định nguyên nhân chắc chắn. Một lỗi có thể đi qua nhiều tầng; nên quan sát log, kiểm tra dữ kiện và tái hiện trên thiết bị phù hợp trước khi kết luận.

## 10. Tự kiểm tra

Hãy xác định thành phần chính chịu trách nhiệm trong từng tình huống. Có thể có nhiều tầng tham gia, nhưng hãy chỉ ra **tầng chịu trách nhiệm trực tiếp nhất** với câu hỏi.

1. Ứng dụng muốn lên lịch một lần đồng bộ dữ liệu khi mạng khả dụng và tuân thủ giới hạn chạy nền. Nên bắt đầu với tầng/thư viện nào?
2. Thành phần nào chịu trách nhiệm lập lịch luồng CPU và cách ly không gian nhớ giữa các tiến trình?
3. Thành phần nào cung cấp `SensorManager` cho mã Kotlin?
4. Room dựa vào công cụ cơ sở dữ liệu nào để xử lý lưu trữ quan hệ tại máy?
5. Một dịch vụ hệ thống cần giao tiếp camera của nhiều nhà sản xuất. HAL đóng vai trò gì?
6. Có thể thay thế permission Android chỉ bằng việc gọi driver từ mã C++ không? Vì sao?
7. `ViewModel` thuộc Android Framework hay bộ thư viện Jetpack?

### Đáp án tự đối chiếu

1. **WorkManager (Jetpack)** là lựa chọn thường dùng để khai báo công việc bền vững và constraint mạng; nó phối hợp với cơ chế lập lịch của Android như JobScheduler khi phù hợp.
2. **Nhân Linux**.
3. **Android Framework**.
4. **SQLite** (được Room trừu tượng hóa).
5. **HAL** cung cấp giao diện và các triển khai kết nối thành phần Android với phần cứng cụ thể, giúp hạn chế phụ thuộc chi tiết thiết bị.
6. **Không**. Mã native vẫn chạy trong phạm vi UID, sandbox, các quyền truy cập và chính sách bảo mật đang áp dụng.
7. **Jetpack/AndroidX Lifecycle**, không phải lớp Framework nền tảng thuộc gói `android.*`.

## 11. Ghi nhớ theo trách nhiệm

- **Android Framework:** “Ứng dụng *được yêu cầu hệ thống làm gì* và phải tuân theo vòng đời/quy tắc nào?”
- **System services và Binder:** “Yêu cầu *được thực thi và trao đổi giữa các tiến trình* ra sao?”
- **Android Runtime (ART):** “Mã DEX của ứng dụng *được thực thi và quản lý* thế nào?”
- **Native system libraries:** “Chức năng nền tảng như SQL, đồ họa hay media *được triển khai* bằng thư viện nào?”
- **HAL:** “Dịch vụ Android *giao tiếp với phần cứng đặc thù* bằng hợp đồng nào?”
- **Linux kernel:** “CPU, bộ nhớ, tệp, mạng, quyền truy cập cấp thấp và driver *được hệ điều hành quản lý* thế nào?”

Khi thiết kế hoặc gỡ lỗi một ứng dụng Kotlin/Jetpack Compose, hãy bắt đầu từ API và lớp mà bạn thực sự điều khiển, sau đó lần theo ranh giới hệ thống khi có bằng chứng cần đi sâu. Việc phân biệt rõ các tầng giúp chọn đúng API, viết ứng dụng tương thích nhiều thiết bị và khoanh vùng lỗi có cơ sở.
