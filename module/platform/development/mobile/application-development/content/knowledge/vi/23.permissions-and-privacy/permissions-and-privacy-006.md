# Phân biệt quyền foreground với nhu cầu truy cập khi chạy nền

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quyền truy cập dữ liệu (permission/authorization)**, **trạng thái foreground/background của ứng dụng**, **quyền được thực thi tác vụ nền**, **dịch vụ foreground**, và **trạng thái đồng ý của người dùng theo nghiệp vụ**. Biết rằng được cấp một quyền không đồng nghĩa hệ điều hành bảo đảm tiến trình hoạt động liên tục.
2. Phân tích nhu cầu nghiệp vụ để quyết định **chỉ cần quyền khi dùng ứng dụng (while-in-use/foreground)** hay thực sự cần **truy cập vị trí khi ứng dụng không còn hiển thị**, và biết giảm nhu cầu thu thập thay vì mặc định xin quyền rộng nhất.
3. Thiết kế luồng Android theo phiên bản OS: `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION`, `ACCESS_BACKGROUND_LOCATION`, lựa chọn vị trí gần đúng/chính xác, runtime permission, service type, foreground service và giới hạn background start.
4. Thiết kế luồng iOS dựa trên Core Location: `When In Use` so với `Always`, `CLAuthorizationStatus`, accuracy, usage descriptions, Background Modes và điều kiện OS cho phép cập nhật vị trí.
5. Chọn đúng cơ chế thực thi như **WorkManager**, **BGTaskScheduler**, **background URLSession** hoặc cập nhật vị trí theo API nền tảng, không coi chúng là cách vượt qua điều kiện cấp quyền.
6. Xử lý thay đổi quyền trong lúc ứng dụng đang chạy, permission bị từ chối/thu hồi, one-time permissions, approximate/reduced accuracy, thiết bị offline, OS kill process, nhiều scene và quyền doanh nghiệp bị thu hồi.
7. Thiết kế trải nghiệm **giải thích đúng mục đích, xin quyền đúng thời điểm, có phương án thay thế**, giảm thu thập và lưu trữ dữ liệu nhạy cảm, cùng ma trận kiểm thử trên Android/iOS.

Trong dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng phải kết hợp SDK gốc, vòng đời Android/iOS, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền. Một lỗi thường gặp là người phát triển nhận được vị trí khi màn hình bản đồ mở rồi suy ra ứng dụng cũng có thể tiếp tục đọc GPS suốt nhiều giờ khi người dùng đã rời ứng dụng. **Hai tình huống đó chịu những quy tắc khác nhau**.

**Nguyên tắc xuyên suốt:** *Chỉ yêu cầu mức truy cập mà tính năng thật sự cần; quyền người dùng cấp, cơ chế chạy nền và chính sách nền tảng là ba cổng kiểm soát khác nhau.* Thành công ở một cổng **không tự mở** các cổng còn lại. Khi dữ liệu là vị trí, micro, camera hoặc hoạt động cơ thể, việc hỏi đúng quyền còn là vấn đề **minh bạch, riêng tư và niềm tin**.

## 1. Tình huống xuyên suốt: ứng dụng giao nhận hàng

Giả sử một đội xây dựng ứng dụng cho nhân viên giao hàng trên Android và iOS. App có bốn nhu cầu:

1. **Xem vị trí hiện tại trên bản đồ** khi nhân viên mở màn hình “Điểm giao”.
2. **Lấy tọa độ tại thời điểm bấm “Xác nhận giao hàng”**, lưu cùng bản ghi biên nhận ngoại tuyến.
3. **Ghi hành trình trong một ca giao hàng đang diễn ra**, kể cả khi nhân viên chuyển sang ứng dụng khác hoặc khóa màn hình, nếu đã chọn “Bắt đầu ca có theo dõi” và tổ chức thực sự cần chức năng đó.
4. **Đồng bộ biên nhận đã lưu** khi có mạng, ngay cả khi nhân viên không mở ứng dụng.

Một câu trả lời kỹ thuật đúng không phải “cấp location permission một lần, mọi thứ sẽ chạy”. Bốn nhu cầu dùng **những quyền và cơ chế khác nhau**:

| Nhu cầu | Truy cập dữ liệu | Có cần lấy vị trí liên tục khi không hiển thị? | Tác vụ nền có thể dùng |
| --- | --- | --- | --- |
| Xem bản đồ | Vị trí khi dùng ứng dụng, mức chính xác phù hợp. | Không. | Không cần theo dõi nền. |
| Gắn vị trí vào biên nhận | Quyền vị trí tại lúc thao tác, nếu người dùng chọn dùng vị trí. | Không. | Lưu biên nhận vào DB/outbox; upload sau đó **không cần đọc lại GPS**. |
| Theo dõi ca giao hàng | Có nhu cầu vị trí khi ở nền nếu sản phẩm thật sự yêu cầu. | Có, với điều kiện OS và quyền phù hợp. | Cơ chế cập nhật vị trí do nền tảng cho phép, có trạng thái “Đang theo dõi” rõ ràng. |
| Đồng bộ biên nhận | Quyền mạng/session, truy cập file/DB phù hợp. | **Không cần quyền vị trí nền.** | WorkManager, BGTaskScheduler hoặc background URLSession tùy loại công việc. |

**Dữ kiện trong bài là giả định**, không quy định bắt buộc một công ty giao nhận phải theo dõi mọi nhân viên. Việc thu thập vị trí ngoài lúc dùng ứng dụng cần có **mục đích cụ thể, chính sách doanh nghiệp, căn cứ pháp lý và lựa chọn phù hợp với người dùng**. “Có thể xin quyền” không đồng nghĩa “nên xin”.

### 1.1. Hai ca dễ bị nhầm

**Ca A — đơn giao hàng đã được ghi khi app đang mở:** nhân viên bấm “Hoàn tất”, app lưu vị trí hiện có và ảnh chụp vào bản nháp. Sau đó mạng mất, worker nền tải bản nháp lên server. **Worker không cần GPS nền** nếu payload chứa tọa độ được ghi lúc xác nhận.

**Ca B — ghi lại hành trình thực tế của một ca đang hoạt động:** sau khi nhân viên chủ động bật theo dõi, app cần nhận dữ liệu vị trí trong lúc giao diện không hiển thị. Đây là **nhu cầu truy cập nền riêng**, có thể cần quyền/thực thi/foreground service hoặc background location mode theo nền tảng, kèm thông báo và nút dừng theo dõi.

Nếu sản phẩm chỉ có ca A, yêu cầu quyền background location vì “app cần sync ở background” là **xin quá phạm vi**.

## 2. Bốn trục trạng thái phải phân biệt

### 2.1. Trục 1 — người dùng đã cho phép dữ liệu nào?

Tùy hệ điều hành và loại dữ liệu, một app có thể được cấp:

- Không có quyền, đang chưa hỏi, đã từ chối hoặc bị thu hồi.
- Quyền khi dùng ứng dụng / foreground / while-in-use.
- Quyền hoạt động ngoài thời gian dùng ứng dụng nếu OS có loại quyền tương ứng.
- Quyền chỉ sử dụng một lần hoặc trong khoảng OS cho phép.
- Dữ liệu **gần đúng** thay vì **chính xác**.
- Quyền vào một tập con tài nguyên (ví dụ những ảnh người dùng chọn), không phải toàn thư viện.

Đây không phải một boolean `permissionGranted`. Hãy xây **model quyền có ngữ nghĩa** và kiểm đúng loại dữ liệu cần cho từng tính năng.

### 2.2. Trục 2 — app/scene có đang ở foreground?

Foreground/background mô tả trạng thái thực thi/hiển thị mà OS quản lý. Trên Android, Activity đang tương tác với người dùng và app có foreground service là hai khái niệm liên quan nhưng **không giống nhau**. Trên iOS, app có thể có nhiều scene; một scene inactive không có nghĩa toàn bộ app đã bị đóng.

Điều kiện “while in use” do **nền tảng** xác định, không phải do app tự đặt `isForeground=true`. Những trường hợp đặc biệt như foreground service, indicator hoặc một phiên background location đã bắt đầu khi app còn tương tác có quy tắc riêng, cần kiểm theo OS và API thực tế.

### 2.3. Trục 3 — OS có cho chạy công việc đó lúc này không?

Hệ điều hành có thể hạn chế:

- CPU, bộ nhớ, network khi app không hiển thị.
- Việc khởi động foreground service từ background.
- Truy cập location/camera/microphone khi permission chỉ áp dụng while-in-use.
- Các job bị hoãn do pin yếu, Doze/App Standby hoặc điều kiện thiết bị.
- Việc phát background location events, cập nhật vùng địa lý hoặc đánh thức tiến trình.

**Permission không phải lịch chạy.** WorkManager có thể nhận một công việc cần network nhưng vẫn không được cấp quyền vị trí nền. Ngược lại, quyền location nền không làm một job chạy đúng từng giây.

### 2.4. Trục 4 — dữ liệu có được phép sử dụng cho nghiệp vụ này không?

OS cho truy cập vị trí không chứng minh rằng người dùng:

- Đã bắt đầu ca theo dõi.
- Đã đồng ý với chính sách thu thập ngoài giờ làm.
- Vẫn đang thuộc tài khoản/đội giao nhận được phép.
- Cho phép upload dữ liệu vị trí cụ thể tới backend.

Cần **consent/business policy** và kiểm server-side authorization độc lập. Không dùng trạng thái `authorizedAlways` hay `ACCESS_BACKGROUND_LOCATION granted` làm bằng chứng app được thu thập vị trí bất cứ lúc nào.

### 2.5. Sơ đồ bốn cổng

```mermaid
flowchart TB
    A["Tính năng thực sự cần dữ liệu"] --> P{"Đúng OS permission?"}
    P -->|Không| ALT["Fallback / request đúng thời điểm"]
    P -->|Có| B{"OS cho truy cập ở trạng thái hiện tại?"}
    B -->|Không| HOLD["Hoãn, chuyển foreground hoặc dùng cơ chế được hỗ trợ"]
    B -->|Có| C{"Công việc được OS lên lịch/thực thi?"}
    C -->|Không| WAIT["Persist intent, đợi cơ hội thực thi"]
    C -->|Có| D{"Đã có business authorization/consent?"}
    D -->|Không| STOP["Không thu thập/không upload"]
    D -->|Có| EXEC["Đọc dữ liệu tối thiểu, xử lý theo chính sách"]
```

Sơ đồ minh họa **các điều kiện cùng phải đúng**. Nó không có nghĩa các cổng luôn được kiểm theo đúng một thứ tự tại runtime; ví dụ auth có thể được kiểm trước khi yêu cầu prompt OS để tránh hỏi quyền vô ích.

## 3. Quyết định cần quyền foreground hay background bằng câu hỏi nghiệp vụ

Trước khi sửa Android Manifest hay iOS Info.plist, trả lời:

1. **Sự kiện nào đòi dữ liệu?** Người dùng bấm nút, mở bản đồ, hay một sự kiện xảy ra khi app không mở?
2. **Dữ liệu cần chính xác tới đâu?** Cấp thành phố, khoảng cách gần đúng hay tọa độ ở cấp điểm giao?
3. **Có thể thu dữ liệu khi foreground rồi xử lý ở background không?** Nếu có, thường không cần quyền nền.
4. **Có thể dùng cơ chế ít thu thập hơn?** Geofence/sự kiện vùng, một tọa độ lúc check-in, nhập địa chỉ thủ công, quét QR.
5. **Tần suất và thời hạn?** Một lần, trong một ca do user bắt đầu, hay 24/7? Nếu 24/7, cần đánh giá kỹ sự cần thiết và quyền riêng tư.
6. **Nếu user từ chối thì sao?** Có cách sử dụng chức năng cốt lõi mà không theo dõi nền không?
7. **Cần báo người dùng đang thu thập thế nào?** Thông báo liên tục, biểu tượng OS, màn hình trạng thái ca, nút Dừng.
8. **Ai nhận dữ liệu, lưu bao lâu, quyền xóa/kiểm soát ra sao?** Đội phát triển phải có câu trả lời trước khi xin quyền rộng.

### 3.1. Cây quyết định đơn giản

```mermaid
flowchart TD
    A["Có cần vị trí?" ] -->|Không| N["Không xin quyền vị trí"]
    A -->|Có| B{"Chỉ dùng khi người dùng đang thao tác?"}
    B -->|Có| C["Xin foreground/When In Use đúng thời điểm"]
    B -->|Không| D{"Chỉ cần dùng dữ liệu đã ghi sẵn?"}
    D -->|Có| E["Lưu khi foreground, sync nền không xin location nền"]
    D -->|Không| F{"Cần vị trí mới khi app không hiển thị?"}
    F -->|Không| E
    F -->|Có| G["Đánh giá nền tảng, quyền nền, execution và privacy"]
    G --> H["Theo dõi có giới hạn, hiển thị rõ, có nút dừng"]
```

**Tối ưu dữ liệu trước khi tối ưu permission.** Một tính năng được thiết kế để lấy tọa độ một lần có thể tránh hàng loạt hạn chế nền, tiết kiệm pin và giảm rủi ro bị từ chối trên cửa hàng ứng dụng.

## 4. Android: lớp quyền vị trí và chính xác/gần đúng

### 4.1. Foreground location

Trên Android, quyền vị trí foreground thường liên quan đến:

- `android.permission.ACCESS_COARSE_LOCATION`: truy cập vị trí gần đúng trong phạm vi được cho phép.
- `android.permission.ACCESS_FINE_LOCATION`: truy cập vị trí chính xác nếu app yêu cầu và người dùng/OS cho phép.
- Cấp quyền trong runtime, không chỉ khai báo trong `AndroidManifest.xml`.

Từ Android 12, người dùng có thể chọn **Approximate** ngay cả khi app yêu cầu chính xác. Với những bản Android áp dụng, khi yêu cầu fine location cần khai báo/yêu cầu coarse phù hợp và phải kiểm **kết quả thực**, không suy đoán người dùng đã cho phép precise.

### 4.2. Background location là quyền riêng

`android.permission.ACCESS_BACKGROUND_LOCATION` được Android giới thiệu từ **Android 10 (API 29)** để quản lý vị trí nền trong những trường hợp phù hợp. Có quyền vị trí khi dùng app **không đồng nghĩa** có quyền background location. Trên Android 11 trở lên, luồng yêu cầu vị trí nền thường phải hướng dẫn người dùng tới **trang thiết lập quyền của app** để chọn quyền phù hợp; không mặc định hộp thoại foreground có nút “Allow all the time”.

**Không gửi đồng thời yêu cầu foreground và background rồi kỳ vọng OS tự cấp tất cả.** Android 11+ có quy tắc cấp quyền theo từng bước; người dùng cần hiểu giá trị khi dùng app trước, sau đó mới được giải thích việc mở rộng quyền cho một chức năng chạy nền thật sự.

### 4.3. Quyền một lần, tự thu hồi và thay đổi khi chạy

Android có thể cho người dùng cấp quyền một lần, thu hồi quyền từ Settings, hoặc tự reset những quyền ít sử dụng theo khả năng OS. Khi app quay lại foreground sau thời gian dài, **kiểm lại `checkSelfPermission`** trước khi bắt đầu truy cập, và xử lý `SecurityException` hoặc API error nếu quyền đã đổi giữa các bước.

### 4.4. Ma trận Android theo nhu cầu

| Nhu cầu | Quyền thường cần đánh giá | Điều **không** được suy ra |
| --- | --- | --- |
| Xem bản đồ khi Activity đang hiển thị | Coarse hoặc fine foreground theo mức chính xác. | Không mặc định được cập nhật khi app ở nền. |
| Xác nhận giao hàng với vị trí lúc bấm nút | Foreground location nếu tính năng dùng location; có thể cho fallback thủ công. | Worker upload sau đó **không cần** ACCESS_BACKGROUND_LOCATION. |
| Theo dõi vị trí qua nhiều giờ khi app không hiển thị | Có thể cần background location cùng cơ chế runtime được OS hỗ trợ và review của nền tảng. | Có manifest permission là chắc chắn chạy được 24/7. |
| Geofencing/sự kiện ở nền | Quyền location nền và các API/giới hạn phù hợp với phiên bản. | Event đến tức thời hoặc không bị trì hoãn. |
| Upload phiếu đã có GPS/ảnh | Network/storage/auth và WorkManager nếu cần. | Không cần đọc GPS nền chỉ để gửi payload. |

### 4.5. Vì sao chỉ “dùng foreground service” không tự giải quyết vấn đề?

Một **foreground service** là cơ chế chạy công việc người dùng nhận biết qua notification/chính sách hệ thống và service type phù hợp; nó không làm `ACCESS_BACKGROUND_LOCATION` biến thành không cần trong mọi trường hợp. Android còn giới hạn **việc khởi động foreground service từ background** và **truy cập các quyền while-in-use** (như location, camera, microphone) khi app không ở trạng thái được phép. Hành vi khác nhau theo API level/target SDK/loại service và các ngoại lệ đã được tài liệu Android mô tả.

Nếu tính năng cần vị trí trong lúc user khởi động ca ở foreground, hãy thiết kế luồng bắt đầu rõ ràng **ngay lúc ứng dụng còn tương tác**, và kiểm điều kiện quyền/service type thực tế. Nếu cần **tự bắt đầu từ background** hoặc cần vị trí lâu dài dù app đã rời foreground, đánh giá quy tắc `ACCESS_BACKGROUND_LOCATION`, policy và hạn chế OS; **không có cách cấp một cờ manifest để bỏ qua mọi giới hạn**.

## 5. Android: xin quyền vị trí khi người dùng đang dùng bản đồ

### 5.1. Khai báo permission phù hợp với tính năng

Ví dụ `AndroidManifest.xml` cho tính năng bản đồ foreground:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <application>
        <!-- Activity/Service được khai báo riêng theo dự án. -->
    </application>
</manifest>
```

Chỉ khai báo **background location** khi thực sự có tính năng sử dụng vị trí ngoài lúc app được xem là đang sử dụng, và đã có thiết kế UX/privacy/OS execution rõ ràng. Không thêm tất cả dangerous permissions vào manifest “để phòng sau này”.

### 5.2. Kotlin: kiểm và xin coarse/fine theo AndroidX Activity Result API

Đoạn mã sau minh họa **quyền vị trí foreground cho màn hình bản đồ**, không phải dịch vụ theo dõi nền:

```kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class DeliveryMapActivity : ComponentActivity() {

    private val locationPermissionLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestMultiplePermissions()
        ) { granted ->
            val approximate =
                granted[Manifest.permission.ACCESS_COARSE_LOCATION] == true
            val precise =
                granted[Manifest.permission.ACCESS_FINE_LOCATION] == true

            if (precise) {
                showMapWithBestAvailableLocation()
            } else if (approximate) {
                showMapWithApproximateLocation()
            } else {
                showMapWithManualAddressEntry()
            }
        }

    fun onShowCurrentPositionSelected() {
        val coarse = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
        val fine = ContextCompat.checkSelfPermission(
            this, Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        when {
            fine -> showMapWithBestAvailableLocation()
            coarse -> showMapWithApproximateLocation()
            else -> locationPermissionLauncher.launch(
                arrayOf(
                    Manifest.permission.ACCESS_COARSE_LOCATION,
                    Manifest.permission.ACCESS_FINE_LOCATION
                )
            )
        }
    }

    private fun showMapWithBestAvailableLocation() {
        // Gọi location provider phù hợp, kiểm availability/timeouts.
    }

    private fun showMapWithApproximateLocation() {
        // Độ chính xác thấp hơn, không khẳng định đúng cửa nhà.
    }

    private fun showMapWithManualAddressEntry() {
        // Không chặn toàn bộ tính năng giao hàng.
    }
}
```

**Đọc đúng ví dụ:**

1. Các hàm `showMap...` là **placeholders**; bài này dạy **permission flow**, không triển khai SDK bản đồ hay trả một Location cụ thể.
2. Trên các phiên bản Android hỗ trợ lựa chọn approximate, app có thể được cấp coarse nhưng không được cấp fine. **Đừng đánh dấu chính xác** hoặc chặn UI vô cớ nếu use case không cần.
3. `registerForActivityResult` được tạo theo lifecycle Activity; không giữ `Activity` trong singleton lâu sống.
4. Trước khi gọi location provider, **kiểm lại quyền và xử lý SecurityException** vì người dùng/OS có thể thay đổi quyền.
5. Với nút cần vị trí chính xác để xác minh địa chỉ, nêu lý do cụ thể. Nếu không đủ độ chính xác, cho nhập địa chỉ thủ công, quét mã hoặc thử lại lúc app đang foreground.

### 5.3. Rationale và lần từ chối

`ActivityCompat.shouldShowRequestPermissionRationale` có thể hỗ trợ chọn thời điểm giải thích vì sao cần quyền sau một lần từ chối, nhưng **không dùng một giá trị `false` để suy ra chắc chắn chưa bao giờ hỏi hoặc bị từ chối vĩnh viễn**. Trên những phiên bản/luồng khác nhau, trạng thái của API có thể không đủ để phân biệt các trường hợp đó.

Nên có một màn hình giải thích ngắn **trước prompt hệ thống** khi người dùng chủ động bật tính năng. Khi bị từ chối, không lặp hộp thoại ngay lập tức, và cung cấp chức năng không yêu cầu GPS nếu khả thi. Chỉ dẫn tới Settings khi điều đó thật sự cần và người dùng chọn.

### 5.4. Foreground grant không phải quyền chính xác vĩnh viễn

Ngay cả khi `ACCESS_FINE_LOCATION` từng được cấp:

- Người dùng có thể chuyển từ precise sang approximate hoặc thu hồi hoàn toàn.
- Hệ thống có thể tạm không định vị được vì GPS yếu, chế độ máy bay hoặc Location Services bị tắt.
- Kết quả `Location` có thể là cache cũ; ứng dụng phải kiểm **age/accuracy** theo yêu cầu nghiệp vụ.
- Quyền truy cập **không chứng minh tọa độ là bằng chứng chống gian lận**; cần xác thực nghiệp vụ/server và phòng trường hợp dữ liệu không đáng tin.

Khi người dùng xác nhận giao hàng, nếu mục tiêu là ghi một mốc vị trí, cần lưu **thời gian đo, độ chính xác ước lượng, nguồn và trạng thái có/không có vị trí**, không tự điền một tọa độ giả để hệ thống tin rằng đã định vị được.

## 6. Android: chỉ yêu cầu ACCESS_BACKGROUND_LOCATION khi thực sự cần

### 6.1. Luồng xin quyền nên tiến hóa theo giá trị tính năng

Một thiết kế có tính tôn trọng:

1. Nhân viên mở màn hình bản đồ và cấp foreground location khi muốn xem vị trí.
2. Sau một thời gian dùng sản phẩm, nhân viên được giới thiệu tính năng **“Theo dõi hành trình trong ca giao hàng”** với mô tả mục đích, thời gian và dữ liệu thu.
3. Chỉ khi user **chủ động bật theo dõi nền**, app kiểm capability/foreground grant và giải thích rằng cần quyền bổ sung.
4. Ứng dụng làm theo **luồng platform theo API level** để người dùng chọn quyền nền trong cài đặt nếu cần.
5. Khi quay lại app, **đọc trạng thái quyền thực tế**; không tự coi người dùng đã đồng ý vì họ mở Settings.
6. Nếu không đủ quyền, đưa lựa chọn **ghi vị trí khi mở app**, check-in thủ công hoặc không bật theo dõi nền.

**Không đặt một pop-up cấp quyền "Allow all the time" trong bước login trước khi người dùng biết vì sao sản phẩm cần.** Prompt đúng thời điểm thường dễ hiểu hơn và phù hợp nguyên tắc dữ liệu tối thiểu.

### 6.2. Khai báo Android background permission theo giới hạn OS

Khi tính năng và chính sách thực sự yêu cầu:

```xml
<uses-permission
    android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />
<uses-permission
    android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />
```

`ACCESS_BACKGROUND_LOCATION` không thể thay foreground location: ứng dụng thường cần foreground grant phù hợp trước. Với Android 11+, cấp quyền nền có quy trình settings riêng; không nên phát lệnh xin background cùng một lần xin foreground rồi mặc định hoạt động.

### 6.3. Kotlin: capability check trước khi mở luồng nền

```kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.content.ContextCompat

fun hasForegroundLocation(context: Context): Boolean {
    val coarse = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    val fine = ContextCompat.checkSelfPermission(
        context, Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED
    return coarse || fine
}

fun hasBackgroundLocationCapability(context: Context): Boolean {
    if (!hasForegroundLocation(context)) return false

    // Android 10+ có permission riêng cho background location.
    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
        ContextCompat.checkSelfPermission(
            context, Manifest.permission.ACCESS_BACKGROUND_LOCATION
        ) == PackageManager.PERMISSION_GRANTED
    } else {
        // Trên OS cũ không có runtime background permission riêng.
        // Điều này KHÔNG bảo đảm thực thi liên tục khi app ở nền.
        true
    }
}
```

Đây là **capability predicate**; nó **không kiểm** người dùng có đang trong ca theo dõi hay không, không kiểm foreground-service start restrictions, vị trí toàn thiết bị đang bật, chính sách nền tảng hoặc quyền doanh nghiệp. Đừng gọi tên hàm `canTrackForever`.

### 6.4. Điều hướng tới Settings phải do user lựa chọn

Ví dụ gợi ý cho Android 11+ sau khi màn hình giải thích đã hiện:

```kotlin
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.provider.Settings

fun openThisAppPermissionSettings(context: Context) {
    val intent = Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS)
        .setData(Uri.parse("package:" + context.packageName))
    context.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
}
```

**Không tự điều hướng Settings lặp vô hạn** mỗi khi app resume. Khi user trở lại, app kiểm permission rồi chuyển sang trạng thái `READY`/`LIMITED`/`DENIED`. Trên Android 10 có thể có hệ thống prompt background location riêng sau foreground authorization; phải branch theo OS và target SDK của sản phẩm.

### 6.5. Thiết lập background permission không đồng nghĩa tracking đã bắt đầu

Phải có **cờ ca nghiệp vụ** do user kích hoạt, ví dụ:

```text
foregroundLocationGranted  = true
backgroundLocationGranted  = true
activeDeliveryShift        = false

=> KHÔNG bắt đầu theo dõi; không thu thêm vị trí.

foregroundLocationGranted  = true
backgroundLocationGranted  = true
activeDeliveryShift        = true
OSAllowsLocationExecution  = true

=> Có thể bắt đầu theo dõi theo policy và giới hạn OS.
```

Khi user bấm **Dừng ca**, app ngừng đăng ký location updates phù hợp, dừng service liên quan, đóng trạng thái thu thập và không tiếp tục upload vị trí mới. Nếu có dữ liệu đã thu cần đồng bộ, xử lý theo chính sách retention/consent, không tự biến “dừng theo dõi” thành “xóa toàn bộ chứng từ giao hàng đã được lưu hợp lệ”.

## 7. Android: foreground service không đồng nghĩa app ở foreground

### 7.1. Foreground service và Activity là hai owner khác nhau

Một Activity còn hiển thị là **UI foreground**. Foreground service (FGS) cho phép hệ thống xem công việc là **người dùng nhận biết, có loại công việc và notification tương ứng**, nhưng không đồng nghĩa Activity đang mở. Quyền while-in-use và khả năng khởi động FGS từ background chịu **quy tắc riêng theo Android API level và service type**.

Nếu một tính năng cần ghi hành trình khi user đang thực sự làm việc, FGS loại `location` có thể là một phần kiến trúc. Nhưng:

- FGS phải khai báo **foreground service type** phù hợp.
- Với target SDK/version áp dụng, cần quyền foreground service/type-specific permission thích hợp.
- Phải có **quyền location đúng thời điểm** và thỏa điều kiện OS cho phép truy cập.
- Service phải hiển thị chỉ báo người dùng nhận biết theo OS policy; không che giấu hoạt động thu thập.
- Android hạn chế các lần **startForegroundService từ background** trừ những trường hợp được tài liệu cho phép.
- Ngay cả FGS cũng có thể bị dừng; OS không cam kết luôn chạy vô thời hạn hay cập nhật GPS ở tần suất mong muốn.

### 7.2. Manifest ví dụ cho tracking foreground service

```xml
<uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
<!-- Chỉ thêm background khi tính năng thực sự cần. -->
<uses-permission android:name="android.permission.ACCESS_BACKGROUND_LOCATION" />

<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
<!-- Android 14+ có permission riêng cho FGS type location khi áp dụng. -->
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_LOCATION" />

<application>
    <service
        android:name=".DeliveryLocationService"
        android:exported="false"
        android:foregroundServiceType="location" />
</application>
```

Đây là **đoạn manifest minh họa**, không phải lời khuyên copy cho mọi ứng dụng. Kiểm `targetSdkVersion`, API level, chính sách foreground service và **Google Play permissions declaration** hiện hành. Nếu tính năng chỉ cần vị trí khi đang mở màn hình, **không** thêm service/background location vì ví dụ này có chúng.

### 7.3. Quy tắc khi bắt đầu ca

```mermaid
flowchart TD
    A["User bấm Bắt đầu ca theo dõi"] --> B{"Business policy + account hợp lệ?"}
    B -->|Không| STOP["Không bắt đầu"]
    B -->|Có| C{"Foreground location đã có?"}
    C -->|Không| ASK["Xin foreground location, có fallback"]
    C -->|Có| D{"Nhu cầu nền + OS grant phù hợp?"}
    D -->|Không| LIMIT["Theo dõi chỉ khi được phép / mời bật theo policy"]
    D -->|Có| E{"Được bắt đầu FGS theo OS hiện tại?"}
    E -->|Không| WAIT["Không tự lách; đợi user action/cơ chế hợp lệ"]
    E -->|Có| F["Start service, promote, notification, register location updates"]
    F --> G["Dừng khi kết thúc ca / quyền bị thu hồi"]
```

**Điểm khó:** trên Android mới, một app đang background có thể có foreground location grant **nhưng vẫn không được tạo location FGS từ background** do các ràng buộc while-in-use và background-start, trừ trường hợp được OS cho phép. Ngay cả khi `PermissionChecker` báo quyền còn cấp, điều đó không đủ để gọi API location từ mọi execution context.

### 7.4. Android 13 notifications và Android 14 foreground service types

Từ Android 13, thông báo ứng dụng có runtime permission `POST_NOTIFICATIONS` trong những điều kiện áp dụng. Tình trạng cho phép thông báo **khác** với quyền định vị; quy tắc hiển thị thông báo của FGS khi người dùng từ chối notification permission có ngoại lệ/biểu hiện OS riêng. Không suy ra tắt thông báo = app được phép chạy tracking bí mật, hoặc có notification permission = được truy cập location nền.

Từ Android 14, các yêu cầu về **FGS types và type-specific permissions** cùng kiểm tra quyền while-in-use trở nên chặt chẽ cho ứng dụng target tương ứng. Có thể gặp `SecurityException`, lỗi khởi động service hoặc không đủ runtime prerequisites. Để tránh phiên bản phụ thuộc lỗi, thử **đúng target SDK hiện hành** với thiết bị Android 10, 11, 12/13, 14+ theo tập người dùng mục tiêu.

### 7.5. Pseudocode service, không hứa “chạy mãi”

```text
User starts shift while allowed:
    verify foreground/required background location grants
    verify business consent and active account
    start location foreground service if OS allows
    call startForeground promptly with proper location type/notification
    subscribe to location updates with frequency/accuracy bounds
    persist samples or aggregate minimally

If permission revoked, shift ended or user stops:
    stop location updates
    stop foreground service/notification
    keep legitimate local draft/outbox according to retention policy

If OS kills process:
    on supported restart/recovery, re-evaluate permission and shift state
    do not assume continuous sampling across the interruption
```

Một service tracking production còn phải quản **battery, notification channel, security of PendingIntent, startForeground timing, start restrictions, exception paths, restart policy và không hiện dữ liệu vị trí quá nhạy cảm trong notification**. Pseudocode trên cố ý không giả là full implementation.

## 8. Android WorkManager: chạy nền không cấp thêm quyền location

### 8.1. Công việc đúng dành cho WorkManager

WorkManager phù hợp với **deferrable persistent work** như:

- Gửi phiếu đã lưu offline, ảnh và metadata lên server khi có mạng.
- Làm sạch dữ liệu đã hết hạn và tác vụ không cần tương tác liên tục.
- Đồng bộ định kỳ có giới hạn theo chính sách và constraints.

Nó **không phải** API để “giữ GPS bật liên tục khi điện thoại khóa” hoặc “yêu cầu chính xác 5 giây mỗi lần”. Điều kiện mạng/pin của WorkManager được OS quyết định; công việc có thể bị trì hoãn, retry hay dừng.

### 8.2. Kotlin: upload bản nháp mà không xin background location

```kotlin
import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class UploadReceiptWorker(
    context: Context,
    params: WorkerParameters,
    private val repository: ReceiptSyncRepository
) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        return when (repository.uploadPendingReceipts()) {
            SyncStatus.NoPending -> Result.success()
            SyncStatus.Uploaded -> Result.success()
            SyncStatus.TemporaryFailure -> Result.retry()
            SyncStatus.NeedsUserAction -> Result.success()
        }
    }
}

interface ReceiptSyncRepository {
    suspend fun uploadPendingReceipts(): SyncStatus
}

enum class SyncStatus {
    NoPending, Uploaded, TemporaryFailure, NeedsUserAction
}
```

**Đọc đúng code:** đây là skeleton; `ReceiptSyncRepository` cần được cấp qua WorkerFactory/DI đúng cách, vì WorkManager mặc định không tự inject tham số này. `doWork()` đọc payload đã persist, không gọi `FusedLocationProviderClient` để lấy vị trí mới. Những mẫu dữ liệu đã lưu có thể chứa tọa độ lúc nhân viên bấm xác nhận, nhưng **việc upload chính dữ liệu đó không yêu cầu mở quyền vị trí nền**.

### 8.3. Tại sao worker đọc lại permission có thể vẫn sai?

Nếu worker **chủ động thu thập GPS mới**, nó phải có đường dữ liệu/permission/execution hợp lệ tại đúng thời điểm, không chỉ `hasForegroundLocation()==true`. Nếu chỉ upload file, worker cần điều kiện **file có thể truy cập, phiên server còn hiệu lực, outbox ID ổn định**, và **không cần location permission**. Phân tách trách nhiệm này giúp giảm lỗi privacy và đỡ đụng hạn chế Android 14+.

### 8.4. Geofencing và các sự kiện không liên tục

Nếu nghiệp vụ chỉ cần biết **xe đã tới gần kho chưa**, geofencing hoặc API theo thay đổi đáng kể có thể giảm lượng GPS cần thu; tuy vậy chúng vẫn có **quy tắc quyền nền, độ trễ, accuracy và hạn chế OS**. Không hứa sự kiện geofence sẽ đến ngay tại ranh giới hoặc luôn hoạt động sau force-stop. Thử trên thiết bị thật, không dùng bộ giả lập vị trí đơn lẻ làm bằng chứng mọi trường hợp đã đạt.

## 9. iOS: When In Use và Always trong Core Location

### 9.1. Hai loại authorization có mục đích khác nhau

Core Location quản lý quyền vị trí qua `CLLocationManager` và trạng thái `CLAuthorizationStatus`. Hai mức thường được quan tâm:

- **When In Use** (`.authorizedWhenInUse`): cho phép truy cập vị trí trong những tình huống hệ thống coi ứng dụng **đang được sử dụng**. Đây là lựa chọn khởi đầu hợp lý cho bản đồ, check-in hoặc gắn vị trí vào biên nhận khi người dùng đang thao tác.
- **Always** (`.authorizedAlways`): mức authorization cho những tình huống cần nhận vị trí khi app **không được xem là đang sử dụng**, theo quy tắc của loại location service và OS. Đây là một mức truy cập rộng hơn, đòi hỏi giải thích và lựa chọn rõ ràng.

**Không diễn giải giản lược “iOS When In Use tuyệt đối không thể có bất cứ update nào sau khi app chuyển background”.** Với một phiên vị trí **đã được user khởi đầu khi app đang được sử dụng**, có cấu hình Background Modes và điều kiện Core Location tương ứng, hệ thống có các cơ chế tiếp tục cập nhật trong background kèm chỉ báo. Điều đó **khác** quyền Always cho các nhu cầu lấy vị trí không phụ thuộc phiên đang dùng hoặc nhận sự kiện khi app không active, và **không bảo đảm** theo dõi nền vô thời hạn. Cần thiết kế theo API vị trí và phiên bản iOS cụ thể.

### 9.2. Những trạng thái CLAuthorizationStatus

| Trạng thái | Ý nghĩa khái quát | Hành vi UI |
| --- | --- | --- |
| `.notDetermined` | Người dùng chưa quyết định theo cơ chế OS. | Giải thích ngắn, hỏi khi bắt đầu tính năng. |
| `.restricted` | OS/chính sách thiết bị hạn chế truy cập. | Không lặp prompt; phương án khác hoặc hướng dẫn quản trị. |
| `.denied` | Người dùng hoặc hệ thống từ chối. | Fallback, CTA Settings khi phù hợp. |
| `.authorizedWhenInUse` | Có quyền sử dụng khi app đang được dùng theo OS. | Mở bản đồ/check-in; đánh giá riêng trường hợp background. |
| `.authorizedAlways` | Có authorization rộng hơn cho một số hoạt động nền. | Chỉ theo dõi khi business policy + OS conditions hợp lệ. |

Các phiên bản iOS cũng có khái niệm **độ chính xác đầy đủ hoặc giảm** (Full Accuracy/Reduced Accuracy). `authorizedAlways` **không mặc định** có độ chính xác tối đa; truy cập location có thể bị giảm chính xác tùy lựa chọn của người dùng.

### 9.3. Khi nào cân nhắc Always?

Nếu app cần một loại sự kiện vị trí có thể đến khi ứng dụng không còn được xem là đang được sử dụng, hoặc yêu cầu **background relaunch** cho các cơ chế Core Location hỗ trợ, hãy xác định:

1. Loại service thực tế: standard location updates, significant location changes, visits hoặc region monitoring.
2. Quy tắc authorization và Background Modes phù hợp API đó.
3. Mục đích thu thập, thời hạn, quyền tắt, indicator và chính sách App Store.
4. Điều gì xảy ra khi user chọn **Keep Only While Using** hoặc tắt location service.
5. Những tình huống hệ điều hành không đánh thức hoặc trì hoãn sự kiện.

**Không dùng `requestAlwaysAuthorization()` để “bảo đảm app không bao giờ bị kill”.** Nó chỉ yêu cầu một mức authorization; quyền quản lý tiến trình, pin, GPS và khởi động lại vẫn thuộc hệ điều hành.

## 10. iOS: xin quyền Core Location theo ngữ cảnh

### 10.1. Info.plist cần mô tả đúng mục đích

Ví dụ nếu ứng dụng thật sự có **bản đồ foreground và ca theo dõi nền**:

```xml
<key>NSLocationWhenInUseUsageDescription</key>
<string>Ứng dụng dùng vị trí khi bạn xem bản đồ hoặc xác nhận giao hàng.</string>

<key>NSLocationAlwaysAndWhenInUseUsageDescription</key>
<string>Khi bạn bật theo dõi ca giao hàng, ứng dụng có thể ghi hành trình ngay cả khi bạn rời màn hình, cho đến lúc bạn dừng ca.</string>
```

Nội dung trong Info.plist là **minh họa tiếng Việt**; trong production, localize usage descriptions và bảo đảm khớp dữ liệu được thu thật sự. Các khóa cần thiết phụ thuộc **authorization flow/SDK/deployment target**: nếu app chỉ có tính năng When In Use, **không xin Always hoặc khai báo lời hứa theo dõi nền không hề có**.

### 10.2. Swift: theo dõi trạng thái cấp quyền, không tự suy ra

```swift
import Foundation
import Combine
import CoreLocation

final class DeliveryLocationPermissionModel:
    NSObject, ObservableObject, CLLocationManagerDelegate {

    @Published private(set) var authorization:
        CLAuthorizationStatus = .notDetermined
    @Published private(set) var accuracy:
        CLAccuracyAuthorization = .reducedAccuracy

    private let manager = CLLocationManager()

    override init() {
        super.init()
        manager.delegate = self
        authorization = manager.authorizationStatus
        accuracy = manager.accuracyAuthorization
    }

    func requestMapLocation() {
        // Chỉ gọi khi người dùng chọn tính năng cần vị trí.
        manager.requestWhenInUseAuthorization()
    }

    func requestAlwaysForUserSelectedShift() {
        // Nút riêng sau khi user hiểu rõ tracking nền.
        guard manager.authorizationStatus == .authorizedWhenInUse else {
            return
        }
        manager.requestAlwaysAuthorization()
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        let nextAuthorization = manager.authorizationStatus
        let nextAccuracy = manager.accuracyAuthorization

        // Model được hiển thị qua SwiftUI; đưa UI state về main.
        DispatchQueue.main.async { [weak self] in
            self?.authorization = nextAuthorization
            self?.accuracy = nextAccuracy
        }
    }
}
```

**Đọc đúng ví dụ:**

- `requestMapLocation()` và `requestAlwaysForUserSelectedShift()` là các **hành động riêng**; không tự gọi Always ngay sau khi một prompt When In Use kết thúc.
- iOS quyết định thời điểm/hình thức prompt và có thể yêu cầu những bước xác nhận bổ sung; sau `requestAlwaysAuthorization()` **không được giả định trạng thái chắc chắn sẽ thành authorizedAlways**.
- `locationManagerDidChangeAuthorization` phản ánh **state hệ điều hành**, không tự bật hay tắt ca nghiệp vụ. Một service/coordinator khác nên quyết định tracking theo state và user intent.
- Ví dụ dùng `ObservableObject`/`Combine` cho dễ đọc. Khi bật Swift 6 strict concurrency, cần kiểm annotation/actor isolation theo SDK hiện tại; không dùng property wrapper trong context không thỏa concurrency rules.
- Chỉ tạo và gọi `CLLocationManager` trong context đúng khuyến nghị của Apple, giữ instance còn sống khi cần nhận callbacks; không tạo một manager mới trong mỗi lần SwiftUI render.

### 10.3. Vị trí giảm chính xác và quyền tạm thời nâng độ chính xác

Với iOS hỗ trợ reduced accuracy, đừng yêu cầu full accuracy chỉ để hiển thị khu vực gần đúng. Nếu một thao tác check-in cụ thể cần độ chính xác hơn và user đang chủ động thực hiện, Core Location có cơ chế yêu cầu **temporary full accuracy** với purpose key đã khai báo.

Phác họa:

```swift
import CoreLocation

func askTemporaryPreciseForCheckIn(
    manager: CLLocationManager,
    completion: @escaping (Error?) -> Void
) {
    guard manager.authorizationStatus == .authorizedWhenInUse ||
          manager.authorizationStatus == .authorizedAlways else {
        completion(nil)  // Caller vẫn phải xử lý trạng thái thiếu quyền.
        return
    }

    guard manager.accuracyAuthorization == .reducedAccuracy else {
        completion(nil)  // Đã full accuracy; không cần prompt mới.
        return
    }

    manager.requestTemporaryFullAccuracyAuthorization(
        withPurposeKey: "DeliveryCheckIn",
        completion: completion
    )
}
```

Để dùng cơ chế này, dự án phải khai báo `NSLocationTemporaryUsageDescriptionDictionary` với purpose key `DeliveryCheckIn` và mô tả rõ tính năng. Đây **không phải API biến quyền When In Use thành Always**; nó chỉ liên quan đến **accuracy** trong phạm vi authorization OS đang cho phép. Lưu ý: `completion(nil)` ở những nhánh guard không phải dấu hiệu cấp quyền thành công; caller **phải đọc lại authorization/accuracy** rồi quyết định fallback.

### 10.4. Nếu user chọn chỉ When In Use?

Ứng dụng vẫn có thể phục vụ:

- Xem bản đồ khi được phép.
- Gắn vị trí tại thời điểm nhân viên hoàn tất giao hàng nếu OS cho phép.
- Lưu biên nhận offline và upload bằng background transfer/scheduling không đòi thêm location.

Chức năng cần lấy vị trí không liên quan đến một phiên app đang được dùng có thể bị giới hạn/không khả dụng. **Nói thẳng tính năng nào bị giới hạn**, thay vì từ chối quyền Always rồi chặn toàn bộ đăng nhập hay cố mở lại prompt sau mỗi lần chuyển màn hình.

## 11. iOS: Background Modes và những điều kiện để nhận location updates

### 11.1. Authorization không thay capability

Đối với app thực sự cần cập nhật vị trí khi không hiện giao diện, có thể phải bật capability **Background Modes → Location updates** theo tài liệu Core Location, cấu hình mục `UIBackgroundModes` phù hợp và dùng đúng loại location service.

Ví dụ biểu diễn Info.plist:

```xml
<key>UIBackgroundModes</key>
<array>
    <string>location</string>
</array>
```

Chỉ khai báo background mode khi **tính năng thật sự hoạt động như mô tả** và qua được review/policy; đây không phải lệnh buộc OS chạy liên tục. Một cấu hình background mode hợp lệ **không thay authorization**, và có Always không đồng nghĩa mọi API location tự kích hoạt khi app bị suspend.

### 11.2. Standard updates khác significant-change/visits/regions

| Cơ chế Core Location | Bản chất | Điểm cần đánh giá khi ở nền |
| --- | --- | --- |
| Standard location updates | Dòng cập nhật vị trí theo yêu cầu của ứng dụng. | Nhu cầu continuous tracking, battery, authorization, background mode, OS suspend rules. |
| Significant-change location service | Sự kiện khi vị trí thay đổi đáng kể theo khả năng nền tảng. | Tiết kiệm hơn trong một số bài toán, **không** phải mẫu GPS mỗi giây. |
| Visits | Sự kiện đến/rời những địa điểm mang tính suy luận theo OS. | Độ trễ, quyền phù hợp, không dùng làm bằng chứng thời điểm chính xác tuyệt đối. |
| Region monitoring | Theo dõi vào/ra vùng được cấu hình. | Giới hạn số vùng/accuracy/authorization, không bảo đảm kích hoạt tức thì. |

Nếu sản phẩm chỉ cần biết nhân viên đã đến khu vực kho, thử **region monitoring** trước khi yêu cầu cập nhật GPS thường xuyên. Ngược lại, nếu UX hứa hiển thị đường đi chi tiết từng đoạn, sự kiện visit/significant-change không đủ độ hạt.

### 11.3. Khi một phiên vị trí được bắt đầu khi app foreground

Với những API và cấu hình Core Location phù hợp, iOS có cơ chế cho một **phiên sử dụng vị trí đang hoạt động** tiếp tục khi app chuyển background, có chỉ báo hệ thống đối với trường hợp cần thiết. Điều đó không đồng nghĩa:

- App được nhận vị trí trước khi người dùng hề bắt đầu phiên.
- Mọi trường hợp With In Use đều nhận background events sau khi app bị terminate.
- Một lần gọi `startUpdatingLocation` sẽ cung cấp tọa độ liên tục bất chấp OS.
- User không thể thay đổi quyền/location services giữa chừng.

Khi yêu cầu sản phẩm là **nhận vị trí không phụ thuộc phiên đang foreground** hoặc được hệ thống **đánh thức để xử lý sự kiện nền**, hãy kiểm loại location API và yêu cầu Always theo hướng dẫn Apple thay vì áp dụng một quy tắc đơn giản cho mọi trường hợp.

### 11.4. Không che chỉ báo vị trí và không thu thập sau khi dừng ca

Ứng dụng nên có:

- Màn hình trạng thái **Đang theo dõi hành trình** với thời điểm bắt đầu.
- Nút **Dừng theo dõi** có thể dùng bằng VoiceOver.
- Chỉ báo hệ thống/notification phù hợp với nền tảng.
- Mục giải thích thu dữ liệu nào, chia sẻ cho ai và thời gian lưu.
- Chính sách tự ngừng khi ca kết thúc hoặc account đổi.

Đừng dùng một checkbox “Đã đồng ý” nội bộ để vượt prompt iOS, hoặc dùng background mode cho tác vụ không được khai báo. Chính sách OS và sự đồng ý nghiệp vụ phải cùng được tôn trọng.

## 12. iOS: BGTaskScheduler và background URLSession không cấp quyền định vị

### 12.1. Phân biệt ba nhu cầu

| Nhu cầu | Cơ chế phù hợp để đánh giá | Điều không được hứa |
| --- | --- | --- |
| Ghi vị trí thực tế khi đang trong ca, app không còn hiển thị | Core Location service với authorization/background conditions đúng. | Không bảo đảm tần suất GPS cố định hay luôn relaunch. |
| Đồng bộ những biên nhận đã lưu | `BGTaskScheduler`/background processing phù hợp và local outbox. | Không hứa chạy ngay khi vừa offline→online. |
| Upload file lớn khi app không tương tác | Background `URLSession` với file-backed upload, delegate/lifecycle thích hợp. | Không biến request thành quyền location nền hoặc quyền bỏ qua data protection. |

### 12.2. BGTaskScheduler chỉ là cơ chế lên lịch

Tùy loại task và cấu hình, ứng dụng có thể đăng ký các tác vụ refresh/processing với `BGTaskScheduler`. OS quyết định khi nào kích hoạt theo điều kiện pin, tài nguyên, hành vi người dùng và trạng thái thiết bị. Mỗi task có expiration handler và cần quản cancellation/checkpoint.

Một skeleton ý tưởng:

```text
On local receipt commit:
  store receipt + upload operation in durable database
  schedule background sync when supported

When BG task executes:
  load pending operations
  obtain valid session credentials
  attempt upload without querying GPS
  save server ACK / retry state durably
  honor task expiration and reschedule if needed

On next app launch:
  read outbox and resume pending operations
```

**Không** đưa toàn bộ ảnh và phiếu chưa đồng bộ vào một `@State` array, rồi mong BGTaskScheduler hồi sinh nó sau process death. Outbox trong Core Data/SwiftData/SQLite hoặc storage bền tương đương phải là nguồn sự thật.

### 12.3. URLSession nền có semantics riêng

Đối với upload ảnh từ file, background `URLSessionConfiguration.background(withIdentifier:)` giúp hệ thống quản lý một số truyền tải khi app không active theo các điều kiện hỗ trợ. Không áp dụng giống hệt cho mọi request in-memory data task. Phải kiểm:

- File upload nằm trong vùng lưu bền phù hợp.
- Session identifier/delegate và đường xử lý sự kiện khi app được hệ thống khởi động lại.
- Auth token/redirect và API idempotency để không upload trùng.
- Khi thiết bị bị khóa, file protection có cho phép đọc file không.
- Lỗi do mạng/OS và hành vi khi người dùng force quit; không hứa truyền tải luôn tiếp tục bất kể hoàn cảnh.

Với một biên nhận đã có tọa độ lưu từ lúc check-in, background URLSession **không cần xin Always location**. Nó chỉ gửi **dữ liệu đã được thu hợp lệ**, dưới chính sách bảo mật và retention.

### 12.4. Foreground session có thể giúp bảo đảm UX hơn background poll

Nếu business yêu cầu thao tác **phải hoàn tất trong vài giây và cần phản hồi ngay**, nên yêu cầu người dùng giữ app ở foreground cho bước bắt buộc hoặc thiết kế giao diện trạng thái pending, không dựa vào một BGTask được OS tự chọn thời điểm. Tác vụ nền phù hợp nhất cho công việc **có thể trì hoãn** và có khả năng tiếp tục sau gián đoạn.

## 13. Không phải mọi quyền nhạy cảm đều có “bản background” tương đương

### 13.1. Phân biệt loại dữ liệu và phương thức cấp quyền

| Tính năng | Android | iOS | Điểm cần tránh |
| --- | --- | --- | --- |
| **Location** | Foreground coarse/fine và background location khi cần; FGS/OS restrictions. | When In Use/Always + API/background modes. | Không dùng location background cho tác vụ upload đơn thuần. |
| **Camera** | `CAMERA` runtime permission khi app trực tiếp dùng camera theo API; while-in-use restrictions áp dụng ở các trường hợp. | `NSCameraUsageDescription` và AVFoundation/camera API. | Không ngầm quay hình khi user đã rời UI mà không có tính năng/policy hợp lệ. |
| **Microphone** | `RECORD_AUDIO`, giới hạn while-in-use/FGS types với OS áp dụng. | `NSMicrophoneUsageDescription`, audio session/background mode nếu cần thiết và được phép. | Không suy ra “đã cấp micro” = được âm thầm thu âm liên tục. |
| **Photos** | Ưu tiên system photo picker khi chỉ chọn vài ảnh; media permissions nếu thật cần phạm vi rộng theo OS. | Photos picker có thể cho chọn asset theo user intent, quyền thư viện có thể limited. | Đừng xin toàn bộ thư viện để đính kèm một ảnh. |
| **Bluetooth** | Permission theo phiên bản Android và loại scan/connect; một số nhu cầu liên quan location privacy. | Core Bluetooth usage description và background modes khi hợp lệ. | Không coi Bluetooth luôn giống GPS permission. |
| **Motion/activity** | Permission như ACTIVITY_RECOGNITION theo phiên bản và API. | Core Motion authorization/usage description theo API. | Không thu dữ liệu sức khỏe/hoạt động chỉ vì app có lịch chạy nền. |
| **Notifications** | Quyền thông báo theo Android 13+ khi áp dụng. | User notification authorization và các loại delivery khác nhau. | Thông báo không tạo thêm quyền vị trí hay thời gian chạy nền. |

Các tên permission/Info.plist keys phụ thuộc **SDK, target version, API và tính năng thực tế**. Bảng giúp tránh tư duy “bất cứ permission nào đã được cấp thì background cũng được đọc”. Không dùng nó như manifest đầy đủ cho mọi loại sensor.

### 13.2. Camera và microphone có rủi ro riêng

Ghi hình/quay audio là hoạt động dữ liệu nhạy cảm. Nền tảng hiện đại có chỉ báo camera/microphone và hạn chế truy cập khi ứng dụng không được xem là đang được dùng. Nếu tính năng đòi thu âm hợp pháp trong một cuộc gọi hoặc phiên ghi âm user khởi đầu, cần dùng **audio APIs, background modes/FGS type và privacy policy** tương ứng; không đổi quyền `RECORD_AUDIO` thành một quyền location rồi mong hợp lệ.

Một chức năng giao hàng chỉ **chụp ảnh bằng camera khi user bấm nút** nên dừng sử dụng camera ngay sau khi capture, lưu ảnh bền và dùng background upload cho việc gửi; không giữ camera active trong worker nền.

### 13.3. Chọn file/ảnh qua system picker để giảm quyền

Nếu user chỉ chọn một ảnh biên nhận:

- Dùng Android Photo Picker hoặc hệ thống chọn nội dung phù hợp để nhận **quyền truy cập có phạm vi vào item được user chọn**.
- Dùng PHPicker/Photos Picker của Apple khi tính năng chỉ cần user chọn ảnh.
- Lưu file/URI với lifetime truy cập và cơ chế persistence phù hợp trước khi background upload.

**Không** từ quyền chọn một item mà suy ra app có quyền đọc toàn bộ Photos library. Và permission mà user đã cho phép ở foreground không giải quyết được việc worker nền **mất quyền đọc URI tạm hoặc item đã bị gỡ**; cần thiết kế copy/staging/permission persistence theo API và quyền thực tế.

### 13.4. Permission không phải entitlement/capability

iOS Background Modes, Associated Domains hoặc các entitlements khác có thể cần để bật API nhất định. Android manifest foreground service type và runtime permissions cũng có các bước khác nhau. **Một capability build-time chỉ khai báo app có chức năng gì**, không phải bằng chứng user đã đồng ý và không ép OS bỏ qua giới hạn runtime.

## 14. UX: xin quyền theo ngữ cảnh, giải thích quyền nền và có fallback

### 14.1. Progressive disclosure

Một luồng có trách nhiệm không mở ba prompt quyền ngay sau splash screen. Thay vào đó:

1. Người dùng muốn xem “Vị trí của tôi” → giải thích lý do và xin location **khi dùng ứng dụng**.
2. Khi user chọn “Gắn vị trí vào biên nhận” → app dùng vị trí foreground **nếu có**; nếu thiếu, cho nhập địa chỉ hoặc chọn vị trí trên bản đồ khi nghiệp vụ chấp nhận.
3. Chỉ khi user chọn **“Theo dõi hành trình trong ca”** → giới thiệu rõ cần vị trí ngoài lúc app hiển thị, thời lượng ca, người nhận dữ liệu và quyền dừng, rồi mới khởi động luồng background authorization nếu thật sự cần.
4. Khi user từ chối hoặc OS không hỗ trợ → giới hạn chức năng theo dõi nền, **không khóa hết ứng dụng**.

Quy trình này giảm việc xin quyền “cho tương lai”, dễ giải thích trên Android/iOS và giúp reviewer hiểu vì sao quyền nền cần thiết.

### 14.2. Bản giải thích quyền không nên hứa sai

Mẫu nội dung tốt:

> Khi bạn chọn **Bắt đầu theo dõi ca**, ứng dụng dùng vị trí trong lúc ca đang hoạt động, kể cả khi bạn chuyển sang ứng dụng khác, để hỗ trợ xác minh hành trình giao hàng. Bạn có thể chọn **Dừng theo dõi** bất cứ lúc nào. Nếu không cho phép vị trí nền, bạn vẫn có thể xem bản đồ và xác nhận giao hàng khi ứng dụng đang mở.

Mẫu không tốt:

> Bắt buộc cấp vị trí mọi lúc để chúng tôi đảm bảo ứng dụng hoạt động đúng.

Câu không tốt che giấu **tính năng nào** cần quyền, **bao lâu**, **có lựa chọn nào khác** và **vì sao foreground grant chưa đủ**. Ngoài ra “mọi lúc” có thể tạo kỳ vọng OS sẽ lấy GPS liên tục, điều không được bảo đảm.

### 14.3. Permission request khác lời đồng ý nghiệp vụ

Người dùng có thể:

- Cấp `ACCESS_BACKGROUND_LOCATION` ở Settings nhưng **không** bật ca theo dõi trong app.
- Chọn `Always` ở iOS nhưng sau đó kết thúc ca.
- Tắt công tắc theo dõi trong app, dù quyền OS vẫn còn.
- Thu hồi quyền OS trong lúc app vẫn lưu `activeShift=true` từ lần trước.

Trạng thái business consent/active shift và OS authorization phải được quản riêng. **Chỉ thu vị trí khi cả hai hợp lệ**, cộng điều kiện OS execution và quy định nội bộ. Nút “Dừng” phải thực sự ngừng đăng ký updates; không chỉ ẩn indicator của app.

### 14.4. Rationale, prompt và kết quả phải là ba bước

| Bước | Owner | Ví dụ |
| --- | --- | --- |
| **Rationale** | UI của ứng dụng. | “Cho phép vị trí khi xem bản đồ để xác định kho gần nhất.” |
| **System prompt/Settings** | Hệ điều hành. | Android runtime dialog hoặc iOS Core Location prompt; Settings cho quyền nền theo OS. |
| **Result/policy decision** | Permission coordinator + use case. | Nếu chỉ coarse/reduced, dùng bản đồ gần đúng; nếu denied, nhập thủ công; nếu Always phù hợp và user bật ca, bắt đầu tracking. |

Không xây một **prompt giả giống hệ điều hành** để đánh lừa người dùng rằng đã được cấp quyền. Không lặp prompt ngay sau khi họ từ chối; tránh gây prompt fatigue.

### 14.5. Cách thông báo khi không có quyền

| Trạng thái | Thông báo gợi ý | Tùy chọn tiếp theo |
| --- | --- | --- |
| Chưa xin foreground location | “Bản đồ có thể hiển thị vị trí của bạn khi được cho phép.” | “Dùng vị trí hiện tại”, “Nhập địa chỉ”. |
| Chỉ approximate/reduced accuracy | “Vị trí hiện tại chỉ ở mức gần đúng.” | Xem bản đồ gần đúng; chỉ hỏi chính xác khi thao tác đòi hỏi. |
| Từ chối foreground | “Bạn vẫn có thể nhập địa chỉ điểm giao.” | Nhập thủ công hoặc Settings nếu user muốn. |
| Foreground granted, background denied | “Không thể ghi hành trình khi bạn rời ứng dụng.” | Theo dõi khi đang mở hoặc hướng dẫn bật quyền nền có chủ đích. |
| OS ngăn khởi động service | “Không thể bắt đầu theo dõi ở trạng thái hiện tại.” | Mở app vào màn hình ca, thử lại khi phù hợp. |
| Permission bị thu hồi giữa ca | “Theo dõi đã tạm dừng vì quyền vị trí thay đổi.” | Hướng dẫn cập nhật quyền, không tiếp tục thu thập lén. |
| Offline | “Dữ liệu đã lưu trên thiết bị; đang chờ đồng bộ.” | Thử lại khi có mạng, **không xin lại GPS vì upload lỗi**. |

### 14.6. Trợ năng

Khi thiết kế:

- Nội dung rationale và CTA phải đọc được bằng **TalkBack/VoiceOver**.
- Không chỉ dùng màu xanh/đỏ để biểu thị tracking đang bật/tắt.
- Nút **Dừng theo dõi** đủ lớn, có nhãn rõ ràng và không bị che khi Dynamic Type/font lớn.
- Không tự bật prompt ngay khi người dùng vừa back khỏi Settings làm trình đọc màn hình bị gián đoạn.
- Dùng text phân biệt “Đã cấp quyền” với “Đang thu thập vị trí”; chúng không phải cùng trạng thái.

## 15. Privacy-by-design: giảm dữ liệu, minh bạch và thời hạn lưu

### 15.1. Xin quyền rộng chưa chắc làm sản phẩm tốt hơn

Vị trí là dữ liệu có thể suy ra **nhà ở, tuyến đi làm, địa điểm nhạy cảm hoặc lịch sinh hoạt**. Việc thu dữ liệu liên tục có thể gây rủi ro cao hơn rất nhiều so với lưu **một mốc check-in**. Trước khi chọn Always/background location, xem có cách giảm dữ liệu:

- Lưu **thời điểm/địa điểm giao hàng** thay vì toàn bộ hành trình 24/7.
- Thu thập **khi ca đang hoạt động** và dừng đúng lúc kết thúc ca.
- Giảm tần suất lấy mẫu/độ chính xác nếu nghiệp vụ không cần tọa độ chi tiết.
- Lưu **sự kiện vùng** thay vì đường GPS thô khi phù hợp.
- Chỉ chia sẻ dữ liệu cho backend/nhóm công việc thật sự cần, có RBAC và audit.

### 15.2. Ma trận dữ liệu và thời hạn lưu minh họa

| Dữ liệu | Mục đích | Nơi lưu | Nguyên tắc retention |
| --- | --- | --- | --- |
| Tọa độ check-in một lần | Ghi nhận điểm giao. | DB biên nhận/outbox. | Theo thời hạn chứng từ nghiệp vụ được công bố. |
| Điểm vị trí trong ca | Theo dõi hành trình khi ca đang hoạt động. | DB cục bộ được bảo vệ, server nếu được phép. | Thời gian tối thiểu phục vụ mục đích; không lưu vô hạn theo mặc định. |
| Bản nháp offline chưa upload | Tránh mất thao tác khi không có mạng. | Local DB và file được bảo vệ. | Cho phép khôi phục, gửi hoặc xóa theo chính sách minh bạch. |
| Permission state hiện tại | Biết UI/tính năng nào khả dụng. | Đọc từ OS, có thể cache ngắn cho UI. | Không dùng bản cache làm thay quyền hiện hành. |
| Active shift consent | Biết người dùng có bật theo dõi ca không. | Preference/domain store theo account. | Xóa/đổi khi ca kết thúc, logout và retention policy. |
| Diagnostic events | Phát hiện lỗi permission/background. | Log có giới hạn/truy cập kiểm soát. | Chỉ các trường cần thiết; không log tọa độ raw nếu không cần. |

Các mốc retention cụ thể phải do **pháp lý, hợp đồng doanh nghiệp và chính sách sản phẩm** quy định. Bài không mặc định một số ngày nào là đủ cho mọi loại dữ liệu. Việc chọn một giá trị trong code không thay thế quyền của người dùng đối với dữ liệu theo luật áp dụng.

### 15.3. Tách mục đích sử dụng dữ liệu

Không nên thu vị trí cho “xác minh giao hàng” rồi mặc định dùng cùng dữ liệu để **theo dõi hiệu suất nhân viên ngoài ca** hoặc quảng cáo. Mỗi mục đích sử dụng thứ cấp cần được đánh giá về thông báo, căn cứ xử lý, quyền truy cập và retention. Việc OS cấp location permission không làm mọi xử lý tiếp theo trở nên hợp lệ.

### 15.4. Bảo vệ dữ liệu ở client và backend

- Mã hóa/protection phù hợp khi lưu SQLite/Room/Core Data/SwiftData và tệp đính kèm theo cơ chế OS.
- Không ghi tọa độ nhạy cảm vào unprotected preferences hoặc log hệ thống để debug.
- Dùng TLS và authentication/authorization khi upload; backend kiểm scope tài khoản/kho/ca.
- Nếu app lưu hàng đợi offline, tách dữ liệu theo `tenantId/accountId` và dùng operation IDs bền để retry không tạo trùng.
- Khi logout hoặc đổi tài khoản, ngăn worker dùng token của B để upload dữ liệu vị trí từ ca A.
- Thao tác xóa/ẩn dữ liệu cần phân biệt “xóa local”, “xóa server” và “giữ theo nghĩa vụ chứng từ” theo policy.

### 15.5. Công bố trên cửa hàng ứng dụng

Android và iOS có những yêu cầu riêng về **khai báo quyền, mục đích thu thập, nền tảng đánh giá background location, nhãn/biểu mẫu quyền riêng tư và dữ liệu được chia sẻ**. Các tiêu chí, biểu mẫu và chính sách thay đổi theo thời gian. Khi phát hành phải đối chiếu **Google Play policy** và **App Store Review Guidelines/Privacy declarations** hiện hành, không coi việc Android Studio/Xcode build thành công là đủ để được phân phối.

**Đặc biệt**, background location là quyền nhạy cảm và thường cần được giải thích bằng **giá trị lõi của tính năng và luồng người dùng thực tế**. Đừng khai báo nó chỉ để tránh lỗi khi worker nền đọc dữ liệu.

## 16. Quyền có thể thay đổi: thiết kế state machine thay vì một Boolean

### 16.1. State phụ thuộc nhiều chiều

Một `LocationAccessState` tốt nên biểu diễn được:

- Loại quyền: denied/restricted/notDetermined/foreground/background.
- Mức accuracy: approximate/reduced so với precise/full.
- OS location services/capability availability.
- Tính năng người dùng đang yêu cầu: map/check-in/track-shift.
- Business consent: activeShift on/off, account/tenant.
- Execution: foreground/allowed background mode/service active/suspended.

Đừng tạo một enum `LOCATION_GRANTED` rồi dùng nó cho mọi màn hình và worker.

### 16.2. State machine minh họa cho theo dõi ca

```mermaid
stateDiagram-v2
    [*] --> ShiftStopped
    ShiftStopped --> CheckRequirements: User bấm Bắt đầu theo dõi
    CheckRequirements --> ExplainForeground: Chưa có quyền vị trí
    ExplainForeground --> CheckRequirements: Người dùng cấp lại
    CheckRequirements --> ExplainBackground: Cần quyền nền và chưa đủ
    ExplainBackground --> CheckRequirements: User thay đổi quyền
    CheckRequirements --> Tracking: OS cho phép + policy hợp lệ
    CheckRequirements --> LimitedMode: Chỉ có quyền khi dùng app
    Tracking --> PausedByPermission: Permission revoked / restricted
    Tracking --> PausedByOS: Service suspended / OS restriction
    Tracking --> ShiftStopped: User dừng hoặc ca kết thúc
    LimitedMode --> ShiftStopped: User dừng
    PausedByPermission --> CheckRequirements: User chủ động thử lại
    PausedByOS --> CheckRequirements: Có cơ hội thực thi hợp lệ
    PausedByPermission --> ShiftStopped: User dừng
```

**Không có cạnh tự động `permissionGranted → Tracking`**: người dùng chưa chắc đã bật ca, tài khoản chưa chắc còn được phép, và OS có thể không cho thực thi. Nếu user thu hồi quyền trong khi app chạy, ngừng đọc dữ liệu và cập nhật UI, không liên tục bật lại location provider gây crash.

### 16.3. Android: re-check khi quay lại foreground

Trong Android Activity, có thể kiểm lại quyền trong `onResume`:

```kotlin
import androidx.activity.ComponentActivity

class DeliveryHomeActivity : ComponentActivity() {

    override fun onResume() {
        super.onResume()
        val hasMapLocation = hasForegroundLocation(this)
        renderLocationCapability(hasMapLocation)
    }

    private fun renderLocationCapability(available: Boolean) {
        // Chỉ update UI state. KHÔNG tự request location ở onResume.
        // Theo dõi nền là một use case riêng có policy/owner riêng.
    }
}
```

Đoạn code này tiếp tục dùng hàm `hasForegroundLocation` ở mục 6. Production phải cập nhật trạng thái từ **permission result callback, lifecycle, OS API failures** và bảo vệ trường hợp permission bị thu hồi **sau** kiểm tra nhưng **trước** lời gọi location. Không coi `onResume` là thời điểm duy nhất có quyền thay đổi.

### 16.4. iOS: re-evaluate trong callback và khi scene active

`locationManagerDidChangeAuthorization(_:)` là nơi nhận thay đổi authorization, nhưng một app SwiftUI có thể còn cần kiểm lại khi scene active để cập nhật UI/chính sách. Tuy nhiên, gọi `requestAlwaysAuthorization()` hoặc `requestWhenInUseAuthorization()` trong mỗi lần `scenePhase == .active` **là phản mẫu**: app có thể spam prompt và làm sai luồng người dùng.

Khi người dùng mở Settings rồi quay lại, đọc `manager.authorizationStatus` và `accuracyAuthorization`, so với business state. Nếu không còn phù hợp, dừng tracking/ẩn tính năng không được phép; nếu có quyền nhưng ca đã tắt, **không tự khởi động lại tracking**.

### 16.5. OS may revoke and kill/restart

Không trông chờ:

- Luôn nhận được một callback ngay trước lúc OS chấm dứt tiến trình.
- Một service location còn sống sau mọi lần force-stop/reboot.
- Permission có hiệu lực chỉ vì trước đó đã được cache trong database.
- Khi user đổi Settings, app sẽ nhận lại một “grant result” có cấu trúc như lúc request ban đầu.

Ứng dụng cần khôi phục từ **trạng thái persisted có ý nghĩa nghiệp vụ**, đọc quyền thật từ OS, kiểm account/consent và chỉ đăng ký lại updates khi execution hợp lệ. Nếu không thể phục hồi, hiển thị trạng thái “Theo dõi tạm dừng” thay vì lặng lẽ cho rằng GPS vẫn đang hoạt động.

## 17. Ngoại tuyến: lưu vị trí đúng lúc và đồng bộ sau

### 17.1. Trường hợp chỉ cần một vị trí tại thời điểm thao tác

Một luồng phù hợp với đa số ứng dụng ghi biên nhận:

```mermaid
sequenceDiagram
    participant U as Nhân viên
    participant App as Android/iOS App
    participant OS as Location service
    participant DB as Local DB + Outbox
    participant Sync as Background worker
    participant S as Backend
    U->>App: Bấm Xác nhận giao hàng (foreground)
    App->>OS: Xin vị trí nếu user cho phép
    OS-->>App: Tọa độ + accuracy hoặc unavailable
    App->>DB: Transaction lưu biên nhận + operation
    DB-->>App: Local commit OK
    App-->>U: Đã lưu trên thiết bị
    Note over App,Sync: Người dùng rời ứng dụng
    Sync->>DB: Đọc operation pending
    Sync->>S: POST payload đã lưu, không gọi GPS
    S-->>Sync: ACK hoặc lỗi
    Sync->>DB: Cập nhật trạng thái sync
```

Trong luồng này **không có lý do xin Always/ACCESS_BACKGROUND_LOCATION chỉ vì upload chạy khi app ở nền**. Quyền foreground có thể đã được thu hồi vào thời điểm worker upload; vì worker không lấy vị trí mới, việc gửi dữ liệu đã thu hợp lệ phụ thuộc **chính sách dữ liệu, tài khoản, session và quyền upload**, không cần xin lại vị trí.

### 17.2. Nếu user từ chối vị trí lúc check-in

Ứng dụng có thể lưu:

```json
{
  "receiptId": "R-101",
  "location": null,
  "locationSource": "NOT_PROVIDED",
  "locationCapturedAt": null,
  "note": "Người dùng nhập địa chỉ điểm giao thủ công",
  "syncState": "PENDING"
}
```

Tùy nghiệp vụ, app có thể yêu cầu hình ảnh, mã QR hoặc xác nhận người nhận thay vì GPS. **Đừng giả tọa độ `0,0` hoặc lấy một cached location rất cũ mà không ghi dấu nguồn/thời gian**, vì downstream có thể hiểu đó là bằng chứng vị trí thực.

### 17.3. Nếu theo dõi hành trình đang bật nhưng mất mạng

Khi chức năng tracking nền đã có permission/execution/consent hợp lệ:

1. Thu dữ liệu theo sampling policy và bộ lọc chất lượng.
2. Lưu batch vị trí cục bộ trong DB/file bảo vệ, với timestamps/accuracy.
3. Đặt giới hạn dung lượng/retention; khi hết storage, ngừng thu hoặc giảm dữ liệu theo policy, thông báo rõ.
4. Sync theo outbox/batch IDs ổn định khi có mạng.
5. Server kiểm auth, account/shift và idempotency; không coi mỗi batch retry là nhiều hành trình.
6. Kết thúc ca thì ngừng lấy **vị trí mới**, xử lý dữ liệu đang pending theo policy.

**Đừng âm thầm tiếp tục thu thập khi ca đã kết thúc chỉ vì còn một batch chưa upload**. Upload backlog và tracking runtime là hai chức năng khác nhau.

### 17.4. Tác vụ nền không nên tạo dữ liệu nhạy cảm mới khi không có quyền

Thiết kế repository:

```text
LocationCollector:
  requires OS location access + valid shift state
  writes samples/check-in data to protected storage

ReceiptRepository:
  stores receipts + outbox atomically
  no direct dependency on location permission for reading stored records

SyncDispatcher:
  requires network/session/storage access
  uploads persisted operations
  does NOT call location provider as a retry side effect
```

Nếu một sync worker hiện đang gọi GPS để “lấy vị trí mới nhất lúc gửi”, hãy hỏi lại **định nghĩa sự kiện nghiệp vụ**: server cần vị trí **lúc giao hàng**, không phải vị trí **lúc điện thoại có mạng**. Hai thời điểm có thể cách nhau hàng giờ và có ý nghĩa khác nhau.

### 17.5. ACK, cancellation và dữ liệu đúng tài khoản

Timeout sau server commit không chứng minh server chưa nhận biên nhận. Mỗi operation có `operationId` ổn định, retry idempotent và không tự lấy vị trí mới để thay payload sau timeout. Khi logout/đổi account, repository tách tenant và worker không dùng token của tài khoản B để upload vị trí của A. Đây là một phần của **tính toàn vẹn dữ liệu riêng tư**, không chỉ tối ưu mạng.

## 18. Kiến trúc điều phối quyền và truy cập vị trí

### 18.1. Đề xuất tách các thành phần

```mermaid
flowchart TB
    UI["Map / Check-in / Shift UI"] --> UC["Use Cases"]
    UC --> POLICY["LocationAccessPolicy"]
    POLICY --> PERM["OS Permission Adapter"]
    POLICY --> SHIFT["Active Shift / Consent Store"]
    POLICY --> AUTH["Session + Business Authorization"]
    UC --> COLLECT["Location Collector"]
    COLLECT --> OS["Android Location API / iOS Core Location"]
    COLLECT --> REPO["Local Receipt/Route Repository"]
    REPO --> OUT["Outbox"]
    OUT --> WORK["WorkManager / BGTask / URLSession"]
    WORK --> API["Backend permissions + retention"]
```

**Không nên** để một ViewModel gọi `requestAlwaysAuthorization`, tự tạo worker, đọc Keychain, ghi DB và upload trong cùng callback nút bấm. Tách lớp giúp kiểm thử điều kiện quyền, lifecycle và tính năng nền **mà không cần giả lập cảm biến trong từng unit test**.

### 18.2. Policy decision dạng immutable input

Ví dụ Kotlin thuần để dạy logic, **không thay Android permission API**:

```kotlin
enum class LocationGrant {
    NONE, FOREGROUND_APPROXIMATE, FOREGROUND_PRECISE,
    BACKGROUND_APPROXIMATE, BACKGROUND_PRECISE
}

data class TrackingRequirements(
    val grant: LocationGrant,
    val shiftActive: Boolean,
    val authenticatedAccountMatches: Boolean,
    val executionAllowedByOS: Boolean
)

sealed interface TrackingDecision {
    object Stop : TrackingDecision
    object ForegroundOnly : TrackingDecision
    object CanRunInBackground : TrackingDecision
}

fun decideTracking(r: TrackingRequirements): TrackingDecision {
    if (!r.shiftActive || !r.authenticatedAccountMatches) {
        return TrackingDecision.Stop
    }
    if (!r.executionAllowedByOS) {
        return TrackingDecision.Stop
    }
    return when (r.grant) {
        LocationGrant.BACKGROUND_APPROXIMATE,
        LocationGrant.BACKGROUND_PRECISE ->
            TrackingDecision.CanRunInBackground

        LocationGrant.FOREGROUND_APPROXIMATE,
        LocationGrant.FOREGROUND_PRECISE ->
            TrackingDecision.ForegroundOnly

        LocationGrant.NONE -> TrackingDecision.Stop
    }
}
```

**Giới hạn quan trọng:** hàm này minh họa một **policy đơn giản bảo thủ**: cần background grant để đi nhánh `CanRunInBackground`. Trong thực tế, một số phiên vị trí Android/iOS được bắt đầu khi user đang dùng app có thể tiếp tục theo những cơ chế nền tảng hợp lệ **mà không tương đương quyền background luôn luôn**. Nếu sản phẩm hỗ trợ các chế độ đó, policy model cần thêm `activeForegroundStartedSession`, service type và OS conditions phù hợp; **không lấy pure function này thay tài liệu platform**.

Điểm có thể test độc lập: dù đã cấp quyền background, khi `shiftActive=false` hoặc `authenticatedAccountMatches=false`, kết quả là Stop. Không được coi một permission grant là phép hoạt động ngoài ca.

### 18.3. Tương đương ở tầng Swift domain

```swift
import Foundation

enum TrackingMode: Equatable {
    case stopped
    case foregroundOnly
    case backgroundEligible
}

struct TrackingContext {
    let hasSuitableOSAccess: Bool
    let osAllowsBackgroundExecution: Bool
    let shiftIsActive: Bool
    let accountIsAuthorized: Bool
}

func decideTrackingMode(_ context: TrackingContext) -> TrackingMode {
    guard context.hasSuitableOSAccess,
          context.shiftIsActive,
          context.accountIsAuthorized else {
        return .stopped
    }
    return context.osAllowsBackgroundExecution
        ? .backgroundEligible
        : .foregroundOnly
}
```

Đây là **phần quyết định domain** sau khi các adapter đã diễn giải trạng thái Core Location/Android API. Đừng thiết kế `hasSuitableOSAccess=true` bằng cách đọc duy nhất một preference lưu từ lần trước; adapter phải đọc authorization thật và xử lý thay đổi khi chạy. `backgroundEligible` chỉ là **đủ điều kiện để thử chạy**, không phải OS cam kết sẽ luôn có GPS.

### 18.4. Test seam: thay permission provider bằng fake

Các adapter có thể lộ giao diện:

```text
interface LocationPermissionGateway:
  currentGrant()
  observePermissionChanges()
  requestForegroundFromUserAction()
  navigateToBackgroundSettingsFromUserAction()

interface ShiftState:
  isActive()
  activeAccount()

interface LocationCollector:
  startWhenAllowed()
  stopAndRelease()

interface ReceiptSync:
  uploadStoredPendingOnly()
```

Trong unit test, fake OS permission trả các trạng thái đã dự kiến; test **lệnh điều khiển** nào được gọi và lúc nào. Trong device test, dùng adapter thật để xem prompt/Settings/foreground service/background mode đúng hành vi. **Không cố fake quyền đã được cấp bằng cách sửa SharedPreferences/UserDefaults rồi kết luận OS chắc chắn cho phép.**

### 18.5. Tách active tracking khỏi pending upload

Một trường hợp dễ sai:

```text
Shift status = STOPPED
Outbox status = PENDING

Allowed:
  upload historical samples that were lawfully collected
  if still authorized and retention policy permits

Not allowed:
  request new location silently
  restart tracking simply because pending uploads exist
```

Chìa khóa kiến trúc là **hai lệnh khác nhau**: thu thập dữ liệu mới vs chuyển dữ liệu cũ đã được lưu. Chúng cần các cổng quyền và lifecycle khác nhau.

## 19. Kiểm thử: permission, background, dữ liệu offline và quyền riêng tư

### 19.1. Đừng chỉ kiểm trường hợp “bấm Allow”

Nếu test chỉ có một thiết bị emulator luôn cấp `ACCESS_FINE_LOCATION` và không bao giờ chuyển background, bạn chưa chứng minh thiết kế foreground/background đúng. Phải kiểm:

- Quyền chưa xin, denied, restricted, granted khi dùng app, background granted.
- Approximate/reduced accuracy, one-time permission và auto-reset khi áp dụng.
- Người dùng đổi Settings trong lúc app không hiển thị.
- Activity/scene thay đổi, process bị chấm dứt, service không được phép start.
- OS hoãn worker nền dù điều kiện mạng sẵn sàng.
- Ca giao hàng kết thúc nhưng outbox vẫn pending.
- Tài khoản A logout, B login khi vị trí cũ chưa upload.
- Vị trí không khả dụng dù quyền đã được cấp.
- Background tracking bị từ chối nhưng **biên nhận vẫn lưu và sync được**.

### 19.2. Ma trận 36 ca kiểm thử

| ID | Tình huống | Hành vi cần đạt | Tầng |
| --- | --- | --- | --- |
| PER-01 | Cài app lần đầu, chưa mở màn hình bản đồ. | Không tự hiển thị prompt vị trí; UI cơ bản vẫn dùng được. | UX/UI. |
| PER-02 | Người dùng chọn xem vị trí hiện tại. | Xin quyền foreground ở thời điểm có giá trị, rationale rõ. | Android/iOS UI. |
| PER-03 | Người dùng từ chối vị trí foreground. | Có địa chỉ thủ công/chế độ giới hạn, không vòng prompt. | UI. |
| PER-04 | Android chỉ cấp coarse/approximate. | Bản đồ gần đúng; không ghi nhận vị trí chính xác giả. | Android/device. |
| PER-05 | Android fine permission được cấp. | Provider cho kết quả theo khả năng thực; kiểm accuracy/staleness. | Android/device. |
| PER-06 | Android cấp one-time rồi quyền hết hiệu lực. | Kiểm lại khi cần; không crash khi truy cập. | Android/device. |
| PER-07 | Android auto-reset hoặc user thu hồi foreground location. | State/UX cập nhật, dừng truy cập không hợp lệ. | Android/lifecycle. |
| PER-08 | Android 10: foreground đã cấp, user muốn tracking nền. | Luồng xin background theo policy/API level riêng, không xin cùng lần foreground. | Android 10. |
| PER-09 | Android 11+: người dùng muốn bật quyền nền. | Rationale và Settings flow có chủ đích; đọc lại grant khi quay về. | Android 11+. |
| PER-10 | User mở Settings rồi không thay quyền. | App không giả định đã được cấp background; có fallback. | Android/UI. |
| PER-11 | Có ACCESS_BACKGROUND_LOCATION nhưng chưa bật ca. | Không bắt đầu lấy GPS nền. | Domain/policy. |
| PER-12 | User bắt đầu ca từ foreground, quyền và OS cho phép. | Tracking có notification/indicator đúng; có nút dừng. | Android/FGS. |
| PER-13 | App cố start location FGS khi background không có ngoại lệ. | Xử lý restriction/error; không tự crash hoặc lách hệ thống. | Android 14+/device. |
| PER-14 | Thiếu FGS type/type-specific permission khi target yêu cầu. | Phát hiện cấu hình trước Release; không nuốt SecurityException. | Manifest/release. |
| PER-15 | Android 13+ user từ chối notifications. | App xử lý notification policy đúng, không coi deny là quyền GPS nền. | Android/device. |
| PER-16 | FGS bị OS dừng hoặc app process bị kill. | Hiển thị trạng thái thực, phục hồi có kiểm lại quyền/ca; không hứa lấy đủ điểm. | Lifecycle. |
| PER-17 | WorkManager upload biên nhận đã có GPS. | Không xin hoặc truy vấn location background; chỉ dùng payload đã lưu. | Android/sync. |
| PER-18 | WorkManager bị hoãn do constraints. | Biên nhận/outbox còn; UI vẫn pending trung thực. | Android/device. |
| PER-19 | iOS chưa hỏi, user chọn mở bản đồ. | `requestWhenInUseAuthorization` đúng lúc; Info.plist đủ. | iOS/UI. |
| PER-20 | iOS user chỉ chọn When In Use. | Map/check-in hoạt động khi OS cho phép; không mặc định Always. | iOS/device. |
| PER-21 | iOS user từ chối Always sau khi có When In Use. | Không spam prompt; giới hạn tracking nền, vẫn dùng app. | iOS/privacy. |
| PER-22 | iOS user cho Always nhưng không bật ca. | Không thu GPS tự động. | iOS/domain. |
| PER-23 | iOS reduced accuracy. | Có UI gần đúng và đường temporary full accuracy nếu thực sự cần. | iOS/device. |
| PER-24 | Temporary full accuracy bị từ chối hoặc unavailable. | Không coi completion là granted; fallback đúng nghiệp vụ. | iOS/Core Location. |
| PER-25 | iOS theo dõi phiên được user bắt đầu khi foreground và chuyển background. | Hành vi đúng theo authorization/API/background mode; không hứa tất cả OS đều giống nhau. | iOS/device. |
| PER-26 | iOS không được cấp Background Mode cần thiết. | Không tuyên bố có tracking nền; phát hiện cấu hình/build. | iOS/release. |
| PER-27 | BGTaskScheduler hoãn upload do OS. | Outbox không mất, app không báo server đã ACK. | iOS/sync. |
| PER-28 | Background URLSession upload file khi app không mở. | Dùng file-backed upload/lifecycle đúng; không xin location để upload. | iOS/integration. |
| PER-29 | User dừng ca khi vẫn có batch GPS pending. | Dừng **thu mới**; xử lý backlog theo retention và quyền upload. | Domain/privacy. |
| PER-30 | User đổi từ tài khoản A sang B. | Không tiếp tục thu theo ca A hoặc gửi dữ liệu A bằng token B. | Security. |
| PER-31 | Thu hồi quyền kho ở backend khi thiết bị offline. | Server từ chối theo policy khi sync; không coi OS grant là business authorization. | Backend/sync. |
| PER-32 | GPS tạm không có fix, chỉ có vị trí cũ. | Không tự đóng dấu “vị trí hiện tại”; kiểm age/accuracy hoặc lưu null. | Location domain. |
| PER-33 | Người dùng chọn ảnh từ system picker. | Chỉ yêu cầu phạm vi asset đã chọn; upload file an toàn qua lifecycle. | Media/privacy. |
| PER-34 | TalkBack/VoiceOver, font lớn, tab/bản đồ. | Rationale, tracking indicator và nút dừng dễ thao tác; không dựa vào màu. | Accessibility. |
| PER-35 | Dữ liệu vị trí xuất hiện trong logs/notification preview. | Được redacted/protected theo policy, không hiển thị tọa độ nhạy cảm ngoài ý muốn. | Security/release. |
| PER-36 | Android/iOS Release đúng target/version, policy store. | Mô tả permission, capability, data disclosures phù hợp hành vi thật. | Release. |

### 19.3. Unit test policy không phụ thuộc thiết bị

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class TrackingDecisionTests {
    @Test
    fun backgroundGrantWithoutActiveShiftMustNotTrack() {
        val result = decideTracking(
            TrackingRequirements(
                grant = LocationGrant.BACKGROUND_PRECISE,
                shiftActive = false,
                authenticatedAccountMatches = true,
                executionAllowedByOS = true
            )
        )
        assertEquals(TrackingDecision.Stop, result)
    }

    @Test
    fun foregroundGrantDoesNotBecomeBackgroundGrant() {
        val result = decideTracking(
            TrackingRequirements(
                grant = LocationGrant.FOREGROUND_APPROXIMATE,
                shiftActive = true,
                authenticatedAccountMatches = true,
                executionAllowedByOS = true
            )
        )
        assertEquals(TrackingDecision.ForegroundOnly, result)
    }

    @Test
    fun accountMismatchPreventsTracking() {
        val result = decideTracking(
            TrackingRequirements(
                grant = LocationGrant.BACKGROUND_PRECISE,
                shiftActive = true,
                authenticatedAccountMatches = false,
                executionAllowedByOS = true
            )
        )
        assertEquals(TrackingDecision.Stop, result)
    }
}
```

Các test này chỉ xác nhận logic của **hàm quyết định đơn giản** ở mục 18, không phải test OS permission, khả năng foreground service hoặc Core Location. Đặc biệt, test foreground grant ở trên minh họa chính sách bảo thủ và **không phủ nhận** những phiên theo dõi bắt đầu khi foreground có thể tiếp tục hợp lệ theo cơ chế OS cụ thể.

### 19.4. Swift XCTest: kiểm policy theo user intent

```swift
import XCTest

final class TrackingPolicyTests: XCTestCase {
    func testOSAccessWithoutActiveShiftMustStop() {
        let state = TrackingContext(
            hasSuitableOSAccess: true,
            osAllowsBackgroundExecution: true,
            shiftIsActive: false,
            accountIsAuthorized: true
        )
        XCTAssertEqual(decideTrackingMode(state), .stopped)
    }

    func testForegroundLimitedMode() {
        let state = TrackingContext(
            hasSuitableOSAccess: true,
            osAllowsBackgroundExecution: false,
            shiftIsActive: true,
            accountIsAuthorized: true
        )
        XCTAssertEqual(decideTrackingMode(state), .foregroundOnly)
    }
}
```

Một unit test có `osAllowsBackgroundExecution=true` chỉ là dữ kiện giả được inject. **Device/integration test** mới xác nhận iOS có cho nhận updates với authorization, background modes, scene state và API thực tế hay không.

### 19.5. Thử trên thiết bị thật là bắt buộc cho giả định về nền

Simulator/emulator giúp mô phỏng GPS và permission nhưng không đại diện đầy đủ:

- Pin và chế độ tiết kiệm pin.
- App bị OS giới hạn CPU/tài nguyên.
- Thiết bị lock/unlock, GPS yếu hoặc network chập chờn.
- Các chính sách của hãng Android và target SDK khác nhau.
- iOS scene suspension, location indicator, hệ thống đánh thức background task.

Đo **số mẫu vị trí thực nhận**, **độ trễ**, **mức tiêu thụ pin**, **trạng thái notification/indicator** và **số hoạt động cần user can thiệp** trên thiết bị dùng thật, không chỉ assert callback được gọi trong giả lập.

### 19.6. Kiểm thử không được xâm phạm người thật

Chỉ dùng tài khoản và hành trình thử nghiệm, thiết bị test được phép cấu hình. Không tự theo dõi vị trí nhân viên thật để “test background chạy chưa”. Nếu cần device test ngoài đường, làm trong phạm vi được chấp thuận, minimization và retention rõ. Logs/ảnh/video kiểm thử không được vô tình lưu địa chỉ nhà, tuyến đường cá nhân hoặc mã truy cập thật.

## 20. Tình huống tích hợp: ca giao hàng, từ chối Always và sync offline

### 20.1. Dữ kiện giả định

Một ứng dụng giao nhận triển khai trên Android 12–15 và iOS 16–18 có ba nhân viên giả:

- **NV-01 (Android):** cho phép foreground **approximate**, từ chối background location. Cần xem bản đồ và lưu biên nhận tại điểm giao. Sau khi lưu, nhân viên chuyển ứng dụng sang background; mạng di động mất 15 phút.
- **NV-02 (iOS):** cho phép **When In Use**, giảm độ chính xác, từ chối mở rộng sang Always. Nhân viên chọn chức năng **“Theo dõi ca khi ứng dụng đang hoạt động”** thay vì theo dõi liên tục ở nền.
- **NV-03 (Android/iOS khác):** đã cấp quyền phù hợp và **chủ động bật ca theo dõi**, nhưng tài khoản bị thu hồi quyền giao hàng trong lúc offline; khi có mạng lại, server phải kiểm quyền trước khi nhận dữ liệu.
- Mỗi biên nhận có một `receiptId`, timestamp, location nếu có, accuracy/source và `operationId` ổn định trong outbox.
- Mục tiêu nghiệp vụ của check-in cho phép **địa chỉ nhập tay hoặc quét QR** nếu không có tọa độ đủ chính xác.
- Dữ liệu hành trình của ca đang theo dõi phải được hạn chế theo thời gian ca và chính sách retention đã công bố.

Các ID, phiên bản hệ điều hành và 15 phút là **giả định trong bài**, không phải SLA OS hoặc yêu cầu thực tế cho mọi đội giao nhận.

### 20.2. Luồng NV-01: upload offline không cần vị trí nền

```mermaid
sequenceDiagram
    participant U as NV-01
    participant App as Android App
    participant OS as Foreground Location
    participant DB as Local DB + Outbox
    participant WM as WorkManager
    participant S as Backend
    U->>App: Mở bản đồ
    App->>OS: Xin/coarse location khi cần
    OS-->>App: Approximate grant/location
    U->>App: Xác nhận điểm giao, có thể nhập tay/QR
    App->>DB: Lưu receipt + operation ID, commit
    DB-->>App: Local save success
    App-->>U: Đã lưu, chờ đồng bộ
    U->>App: Chuyển sang ứng dụng khác
    Note over WM: Mạng offline 15 phút
    WM->>DB: Đọc operation pending
    WM->>S: Upload khi OS/network cho phép
    S-->>WM: ACK hoặc lỗi
    WM->>DB: Đối soát operation, lưu ACK
```

**Quyết định đúng:** NV-01 không cần cấp `ACCESS_BACKGROUND_LOCATION` cho worker chỉ upload receipt. Nếu bản đồ approximate không đủ xác minh địa chỉ, dùng phương án nhập tay/QR theo giả định nghiệp vụ; **không tự làm background tracking** chỉ để tăng độ chính xác sau khi nhân viên đã rời điểm giao.

### 20.3. Luồng NV-02: When In Use và theo dõi có giới hạn

NV-02 đã cấp When In Use nhưng không chọn Always. Ứng dụng:

1. Cho xem bản đồ và check-in khi điều kiện Core Location cho phép.
2. Hiển thị việc đang dùng vị trí gần đúng; nếu check-in cần full accuracy, xin temporary precision **theo ngữ cảnh** hoặc cho lựa chọn thủ công.
3. Không hứa tự thu hành trình khi app không còn được coi là in use. Nếu sản phẩm có một active location session có thể tiếp tục theo quy tắc Core Location cụ thể, điều đó phải được **thiết kế và kiểm trên OS thật**, không biến thành lời hứa chung.
4. Khi user kết thúc ca, ngừng cập nhật vị trí, nhưng vẫn có thể upload những biên nhận đã được lưu.

**Không** ép NV-02 vào vòng `requestAlwaysAuthorization` lặp vô hạn để “đạt KPI nhận đủ GPS”.

### 20.4. Luồng NV-03: business permission vẫn là nguồn kiểm soát

NV-03 đã cấp quyền OS và từng bật ca theo dõi. Trong lúc offline, admin thu hồi quyền truy cập khu vực giao hàng. Khi kết nối lại:

- App nên đối soát phiên/quyền theo policy, ngừng thu/đẩy dữ liệu mới nếu không còn hợp lệ.
- Server **không mặc định chấp nhận tất cả batch vị trí** chỉ vì OS của thiết bị từng cấp Always/background.
- Receipt/outbox bị từ chối cần giữ trạng thái hợp lý, không tự đánh dấu synced hoặc gửi bằng tài khoản khác.
- Dữ liệu đã lưu và việc xóa/giữ phải theo retention/căn cứ xử lý đã công bố; không xóa vô điều kiện gây mất chứng từ khi từ chối auth.

### 20.5. Bảng quyết định và tiêu chí nghiệm thu

| ID | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| ACC-01 | NV-01 chỉ coarse, không background grant. | Bản đồ approximate, check-in có fallback, không đòi background location để sync. |
| ACC-02 | NV-01 mất mạng 15 phút. | Outbox còn; UI vẫn pending; WorkManager có thể upload sau mà không gọi GPS. |
| ACC-03 | NV-01 nhận server ACK sau khi app background. | Chỉ operation tương ứng chuyển ACKED, không tạo receipt thứ hai. |
| ACC-04 | NV-02 từ chối Always. | App vẫn dùng được khi foreground, có limited mode rõ ràng. |
| ACC-05 | NV-02 bật reduced accuracy. | Không tuyên bố tọa độ chính xác; temporary precision là lựa chọn theo lúc cần. |
| ACC-06 | NV-02 OS không cho nhận background updates. | Tracking pause/limited state, không âm thầm đi đường khác để lấy GPS. |
| ACC-07 | NV-03 bật active shift nhưng OS chặn execution. | Hiển thị tạm dừng, không báo vẫn thu đều mẫu. |
| ACC-08 | NV-03 bị server revoke khi offline. | Backend enforce quyền; không coi OS permission là authorization nghiệp vụ. |
| ACC-09 | NV-03 đổi tài khoản khi có batch pending. | Không dùng token B để upload batch A; bảo vệ dữ liệu. |
| ACC-10 | Người dùng bấm Dừng ca. | Ngừng GPS mới, xử lý dữ liệu cũ theo retention; indicator/state cập nhật. |
| ACC-11 | Bản Release trên thiết bị thật. | Prompt/Settings/FGS/Core Location/background capabilities hoạt động đúng OS mục tiêu. |
| ACC-12 | Kiểm privacy/UX. | Rationale rõ, có fallback, nội dung location không lộ ở log/notification. |

### 20.6. Điều gì sẽ sai nếu thiết kế gộp quyền và đồng bộ?

| Phản mẫu | Tác hại | Cách sửa |
| --- | --- | --- |
| “Đồng bộ ảnh khi background thì xin Always location.” | Xin quyền quá phạm vi, dễ bị từ chối và gây lo ngại quyền riêng tư. | Worker chỉ upload dữ liệu đã lưu. |
| “Nếu OS có quyền location nền, tracking luôn bật.” | Thu dữ liệu ngoài thời gian ca/không có consent. | Gate bằng shift state/account/policy. |
| “Cứ có FGS là GPS chạy mãi.” | App lỗi khi start từ background, tiêu pin, gây hiểu nhầm UX. | Theo quy tắc OS/version/service type, hiển thị trạng thái tạm dừng. |
| “When In Use = không có bất cứ xử lý nào khi app ở nền.” | Đánh đồng quyền Core Location với mọi background transfer/session. | Phân biệt dữ liệu đã thu, Core Location session và BGTask/URLSession. |
| “GPS mới nhất lúc upload = vị trí lúc giao.” | Bằng chứng nghiệp vụ sai thời điểm. | Capture timestamp/accuracy tại lúc user check-in và persist. |
| “User thu hồi quyền chỉ cần ignore callback.” | Truy cập trái quyền, crash hoặc tiếp tục thu thập. | Re-evaluate permission, stop collector, update UI. |
| “Tài khoản mới được phép dùng cache vị trí tài khoản cũ.” | Rò dữ liệu doanh nghiệp. | Tenant-scoped storage, auth generation và server authorization. |

## 21. Bài tập thực hành và gợi ý tự đối chiếu

**Đề bài:** Thiết kế module **“Xác nhận giao hàng + Theo dõi ca tùy chọn”** cho ứng dụng native Android/iOS. Phải hỗ trợ check-in offline và sync nền, đồng thời **không yêu cầu quyền vị trí nền cho khách hàng chỉ dùng check-in**.

### 21.1. Dữ kiện

- Android minimum API 26, target SDK theo bản phát hành hiện tại của dự án; có thiết bị Android 10, 11, 12/13 và 14+.
- iOS minimum **16**, có thiết bị iPhone/iPad hỗ trợ reduced accuracy/Location Services.
- Check-in có thể lấy **một vị trí lúc user bấm nút** hoặc nhập địa chỉ thủ công.
- Với tính năng nâng cao, user có thể bật **ca theo dõi tối đa 6 giờ** do doanh nghiệp định nghĩa. Thời hạn 6 giờ là **giả định của đề**, không phải giới hạn OS.
- Offline được phép lưu receipt + location sample hợp lệ ở local DB, rồi upload bằng outbox có operation ID ổn định.
- User có thể từ chối background permission, thu hồi giữa ca hoặc chuyển tài khoản.
- Backend có quyền từ chối upload nếu user không còn được giao việc, kể cả dữ liệu đã được thu trước đó.

### 21.2. Nhiệm vụ

1. Lập bảng **tính năng → dữ liệu cần → thời điểm truy cập → quyền → cơ chế thực thi** cho xem bản đồ, check-in, tracking ca, upload receipt.
2. Giải thích vì sao **upload receipt đã có tọa độ không cần `ACCESS_BACKGROUND_LOCATION`/Always**.
3. Vẽ hai flow Android: foreground coarse/fine request; nâng cấp sang background chỉ khi user chọn tracking ca, với Android 11+ Settings path.
4. Chỉ ra khi nào foreground service loại location phù hợp, những điều kiện Android 14+ phải kiểm và lý do **không thể start service ở background tùy ý**.
5. Vẽ flow iOS từ `.notDetermined` đến When In Use; sau đó giải thích lúc nào cân nhắc Always/Background Modes và vì sao app vẫn có thể bị OS hạn chế.
6. Thiết kế cách hỗ trợ **Approximate/Reduced Accuracy** khi nghiệp vụ cho phép, cùng trường hợp cần temporary full accuracy có purpose key.
7. Viết `LocationAccessPolicy` (pure function) nhận grant, active shift, business authorization và execution state; trả chế độ Stop/ForegroundOnly/BackgroundEligible.
8. Định nghĩa phương án fallback cho denied/restricted, OS không có location fix, user không muốn theo dõi nền và thiếu network.
9. Lập schema lưu receipt với `capturedAt`, `accuracy`, `source`, optional coordinates, account ID, operation ID và trạng thái sync.
10. Thiết kế local transaction/outbox để worker upload **không truy cập vị trí mới** và không gửi dữ liệu tài khoản A dưới token B.
11. Lập ít nhất **15 test cases** gồm revoke permission, Android one-time, iOS reduced accuracy, background FGS restriction, BGTask hoãn, app bị kill, chuyển account và server từ chối quyền.
12. Viết một đoạn **thông báo quyền riêng tư** ngắn, giải thích dữ liệu thu, thời gian ca, nút dừng, quyền từ chối, đơn vị nhận dữ liệu và retention theo chính sách.

### 21.3. Gợi ý tự đối chiếu

- Với bản đồ và check-in, **foreground/When In Use thường là điểm bắt đầu**; không xin Always vì một worker nền gửi dữ liệu.
- Android 10+ có ACCESS_BACKGROUND_LOCATION; Android 11+ có flow nâng quyền riêng và Settings; Android 12+ cần xử lý approximate/precise; Android 14+ cần chú ý FGS type/while-in-use restrictions khi target áp dụng.
- iOS When In Use khác Always; background location mode và loại Core Location service quyết định điều kiện tiếp tục; **Always không cam kết GPS chạy vĩnh viễn**.
- Mọi OS grant chỉ là **khả năng truy cập**; tracking còn cần user đang trong ca, account hợp lệ, và execution được phép.
- Dữ liệu check-in được ghi tại **thời điểm check-in**, không thay bằng vị trí lúc retry upload.
- Offline outbox cần transaction và stable operation ID; background worker không giữ dữ liệu chỉ trong RAM.
- Thông báo quyền phải có **mục đích, thời gian theo dõi, cách dừng và fallback**, không chỉ câu “vui lòng cấp quyền”.
- Test OS trên thiết bị thật song song với unit test chính sách, không chỉ một emulator luôn granted.

## 22. Checklist trước khi phát hành và tài liệu tra cứu

### 22.1. Checklist quyết định quyền

- [ ] Đã mô tả **mỗi tính năng cần dữ liệu gì, vào lúc nào và vì sao**.
- [ ] Phân biệt **truy cập location mới khi app background** với **upload dữ liệu location đã lưu khi app background**.
- [ ] Không xin background location nếu chỉ cần bản đồ/check-in khi app foreground.
- [ ] Không dùng permission rộng hơn mức dữ liệu chính xác/tần suất thực sự cần.
- [ ] Có lựa chọn nhập địa chỉ, quét QR hoặc thao tác thủ công khi permission denied và nghiệp vụ cho phép.
- [ ] Theo dõi nền là tính năng có mục đích rõ, user chủ động bật/tắt và có chính sách ca/retention.
- [ ] Không coi OS granted permission là business consent hoặc server authorization.

### 22.2. Checklist Android

- [ ] Manifest có đúng `ACCESS_COARSE_LOCATION`/`ACCESS_FINE_LOCATION`; không tự động khai báo mọi dangerous permission.
- [ ] App dùng runtime permission flow theo Activity Result APIs hoặc API được hỗ trợ phù hợp với lifecycle.
- [ ] Xử lý approximate/precise, one-time và quyền thay đổi sau khi app trở lại foreground.
- [ ] Trước khi gọi location provider, đã kiểm quyền và có xử lý lỗi khi bị revoke giữa các bước.
- [ ] Chỉ dùng `ACCESS_BACKGROUND_LOCATION` khi nhu cầu nền thật sự chính đáng và phù hợp chính sách.
- [ ] Android 10 và 11+ có luồng nâng quyền tương ứng; không yêu cầu foreground + background đồng thời trên các OS có giới hạn.
- [ ] Khi đưa user tới Settings, app chỉ mở theo lựa chọn của user và kiểm lại quyền khi họ quay về.
- [ ] Foreground service có type và permission đúng target SDK, notification/indicator rõ và nút Dừng.
- [ ] Kiểm quy tắc start FGS from background và while-in-use restrictions, đặc biệt các OS/target hiện đại.
- [ ] Android 13+ notifications không bị đánh đồng với quyền location.
- [ ] WorkManager chỉ upload dữ liệu đã lưu, không tự gọi GPS như side effect của retry.
- [ ] WorkManager scheduling được thiết kế cho **deferrable work**, không hứa deadline/tần suất vị trí cố định.
- [ ] Đã thử các biến thể Android 10, 11, 12/13, 14+ và target SDK thực tế, bao gồm permission denial, battery và process death.

### 22.3. Checklist iOS

- [ ] Info.plist có usage description đúng và được localize cho loại quyền thực sự dùng.
- [ ] Dùng `requestWhenInUseAuthorization()` cho chức năng foreground thích hợp.
- [ ] Chỉ cân nhắc `requestAlwaysAuthorization()` khi có use case nền rõ; không tự gọi ngay sau prompt đầu.
- [ ] Phân biệt `.notDetermined`, `.restricted`, `.denied`, `.authorizedWhenInUse`, `.authorizedAlways`.
- [ ] Đã xử lý `accuracyAuthorization` và có fallback cho reduced accuracy.
- [ ] Nếu dùng temporary full accuracy, đã khai báo purpose key/mô tả tương ứng, không coi completion là permission granted.
- [ ] Background Modes/Location updates chỉ bật khi cần và thực sự có code tương ứng.
- [ ] Đã xác định loại Core Location service (standard/significant-change/visits/regions) theo tần suất, pin và điều kiện nền.
- [ ] Không coi Always là bảo đảm OS sẽ không đình chỉ app hay sẽ phát vị trí tức thời.
- [ ] Đã kiểm tình huống phiên vị trí bắt đầu từ foreground có thể tiếp tục/không tiếp tục theo cơ chế OS phù hợp, không diễn giải When In Use bằng một quy tắc tuyệt đối.
- [ ] BGTaskScheduler/background URLSession chỉ dùng để đồng bộ phù hợp, **không xin Always cho việc upload**.
- [ ] Đã kiểm hạn chế Data Protection/file access khi thiết bị khóa và background upload đang chờ.
- [ ] Đã thử trên thiết bị thật khi app chuyển inactive/background, khóa màn hình, thay quyền và OS không cấp restoration.

### 22.4. Checklist privacy, bảo mật và dữ liệu offline

- [ ] Có rationale ngắn gọn nêu đúng **dữ liệu, mục đích, người nhận, thời gian và cách dừng**.
- [ ] Người từ chối quyền nền vẫn có thể dùng chức năng foreground phù hợp.
- [ ] Không gọi prompt liên tục hoặc điều hướng tới Settings tự động sau mỗi lần user từ chối.
- [ ] Đã xem xét tác động pin và giảm frequency/accuracy/retention nếu có thể.
- [ ] Chỉ thu vị trí khi active shift/account/authorization và điều kiện OS phù hợp.
- [ ] Nút Dừng theo dõi thực sự ngừng location updates/FGS theo điều kiện nền tảng.
- [ ] Khi revoke permission giữa ca, app dừng thu/giới hạn tính năng và cập nhật UI có ý nghĩa.
- [ ] Dữ liệu receipt/route được lưu bằng DB/files bảo vệ, có source/time/accuracy và không giả tọa độ.
- [ ] Outbox và operation IDs bền, retry không tự tạo vị trí mới thay cho sự kiện cũ.
- [ ] Backend kiểm authentication/authorization khi upload, kể cả dữ liệu được thu khi offline.
- [ ] Đổi tài khoản/logout không làm lộ vị trí của tài khoản trước hoặc upload dưới token mới sai chủ.
- [ ] Log/analytics/notification preview không tiết lộ vị trí raw, token hoặc hành trình ngoài phạm vi.
- [ ] Retention, xuất/xóa dữ liệu và chia sẻ cho bên thứ ba được xác định theo chính sách/luật áp dụng.
- [ ] Khai báo dữ liệu và background location phù hợp với yêu cầu review hiện hành của Google Play/App Store.

### 22.5. Checklist kiểm thử

- [ ] Pure unit tests cho policy dừng/cho phép theo grant, shift consent, account và OS execution.
- [ ] UI tests cho rationale, cancel/deny, approximate, Settings round-trip và fallback thủ công.
- [ ] Device tests cho foreground service và Core Location background session thật.
- [ ] Đã thử permission revocation, one-time/auto reset, reduced accuracy, location service off và không có GPS fix.
- [ ] Đã thử app background/kill, worker bị hoãn, network offline, file protection và upload retry.
- [ ] Đã thử ca dừng trong lúc có pending outbox, đổi tài khoản và server revoke quyền khi offline.
- [ ] Đã kiểm TalkBack/VoiceOver/Dynamic Type và privacy indicator/notification đúng.
- [ ] Đã chạy bản Release với target SDK/deployment target/capabilities thực sự sẽ phân phối.

### 22.6. Tài liệu chính thức để đối chiếu theo SDK đang dùng

Các đường dẫn là điểm bắt đầu tra cứu. **Quy tắc runtime, target SDK và chính sách cửa hàng có thể thay đổi**; trước khi phát hành cần mở tài liệu đúng phiên bản, kiểm chính xác các trường hợp ngoại lệ và thử trên thiết bị mục tiêu:

- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions)
- [Android Developers — Background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background)
- [Android Developers — Foreground service types](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [Android Developers — Restrictions on starting a foreground service from the background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker)
- [Apple Developer — Core Location](https://developer.apple.com/documentation/corelocation)
- [Apple Developer — CLLocationManager](https://developer.apple.com/documentation/corelocation/cllocationmanager)
- [Apple Developer — CLLocationManager Authorization](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Google Play — Permissions and APIs that access sensitive information](https://support.google.com/googleplay/android-developer/answer/9888170)
- [Apple — App Store Review Guidelines](https://developer.apple.com/app-store/review/guidelines/)

**Ghi nhớ:** **Quyền foreground** giúp ứng dụng truy cập dữ liệu khi người dùng thực sự đang sử dụng tính năng theo cơ chế OS; **nhu cầu truy cập ở background** là một yêu cầu khác, phải được biện minh bằng giá trị nghiệp vụ, xin quyền và chọn API nền tảng phù hợp. **Quyền được cấp không đồng nghĩa công việc nền sẽ chạy, và công việc nền được chạy không có nghĩa được phép thu dữ liệu mới.** Trên Android, phân biệt location foreground/background, FGS type và WorkManager; trên iOS, phân biệt Core Location When In Use/Always, Background Modes và BGTaskScheduler/background URLSession. Nếu chỉ cần **đồng bộ biên nhận đã lưu**, hãy làm điều đó bằng outbox mà không xin thêm quyền GPS nền; nếu thật sự cần **theo dõi hành trình**, phải minh bạch, cho phép dừng, kiểm quyền đang có và chấp nhận giới hạn hệ điều hành.





