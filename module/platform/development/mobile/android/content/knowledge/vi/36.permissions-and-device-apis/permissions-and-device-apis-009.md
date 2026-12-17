# Thực hiện tính năng cốt lõi khi thiết bị không có camera hoặc định vị

## Mục tiêu học tập

Trong chương **Quyền và tích hợp thiết bị** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT** — xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose, quản lý màn hình với ViewModel và luồng dữ liệu, lưu trữ bằng Room, đồng bộ khi mất mạng với WorkManager — bài này trình bày cách ứng dụng **vẫn làm được nhiệm vụ chính ngay cả khi thiếu camera hoặc khả năng định vị**.

Ví dụ xuyên suốt là ứng dụng **Sổ tay học tập**: người dùng tạo một ghi chú bằng văn bản, có thể thêm ảnh chụp trang sách và gắn vị trí nơi học. Trên máy tính bảng không có camera, thiết bị không có dịch vụ vị trí, trình giả lập, máy dùng Android không có Google Play services, hoặc khi người dùng từ chối quyền, ứng dụng **vẫn phải tạo, sửa và lưu ghi chú vào Room**. Ảnh và vị trí là phần bổ sung, không phải điều kiện để dữ liệu cốt lõi tồn tại.

Sau bài này, bạn có thể:

1. Xác định ranh giới giữa **core functionality** và **optional enhancement**; thiết lập hợp đồng UX cho tình huống thiếu phần cứng.
2. Phân biệt **hardware feature**, **runtime permission**, **dịch vụ hệ thống**, **thành phần xử lý Intent**, **kết quả API thực tế** và **quyền người dùng chủ động**.
3. Dùng `<uses-feature android:required="false">` để không vô tình loại trừ thiết bị khỏi danh sách tương thích trên Google Play.
4. Kiểm tra `PackageManager.hasSystemFeature()` một cách đúng phạm vi và tránh xem nó là bảo đảm mọi lời gọi API sẽ thành công.
5. Thiết kế luồng **chụp ảnh nếu có camera**, nhưng luôn có nhánh **chọn ảnh có sẵn**, **đính tệp** hoặc **chỉ lưu văn bản**.
6. Dùng `ActivityResultContracts.TakePicture()` với `FileProvider` cho camera app bên ngoài hoặc `PickVisualMedia()` làm phương án không cần camera.
7. Thiết kế vị trí tùy chọn: người dùng bấm **Gắn vị trí hiện tại** mới cân nhắc xin quyền; nếu không có provider, không có quyền, dịch vụ tắt hoặc không có fix thì có **nhập vị trí thủ công** hoặc **bỏ qua**.
8. Xử lý cấp **vị trí gần đúng** trên Android 12+ và sự khác biệt giữa GPS, network provider và fused provider.
9. Đảm bảo ViewModel, Room, Flow và WorkManager **không phụ thuộc camera/location để lưu nháp và đồng bộ văn bản**.
10. Viết test khi thiếu hardware, không có camera app, location tắt, Play services không khả dụng, permission denied, process death và account switch.
11. Giải bài thực hành xác định đường đi hợp lệ qua các tình huống thiết bị và quyền.

**Nguyên tắc xuyên suốt:** *Thiếu camera không đồng nghĩa không thể thêm ảnh; thiếu định vị không đồng nghĩa không thể ghi lại nơi học; thiếu cả hai không đồng nghĩa không thể lưu ghi chú.*

---

## 1. Định nghĩa “tính năng cốt lõi” trước khi kiểm tra thiết bị

### 1.1. Hợp đồng sản phẩm của Sổ tay

Đề bài nghiệp vụ: người học tạo ghi chú `"Ôn Jetpack Compose"` với nội dung văn bản. Ảnh trang sách và vị trí học chỉ làm phong phú ghi chú.

| Nghiệp vụ | Bắt buộc? | Điều kiện | Nếu không khả dụng |
|---|---|---|---|
| Tạo ghi chú có tiêu đề/nội dung | **Có** | Người dùng nhập dữ liệu hợp lệ; Room hoạt động | Hiển thị lỗi lưu local nếu Room thực sự lỗi |
| Chỉnh sửa/xem ghi chú đã lưu | **Có** | Dữ liệu đã có trong Room | Không phụ thuộc camera/location/network |
| Thêm ảnh mới từ camera | Không | Có phương thức chụp + quyền/CameraX nếu cần | Chọn ảnh từ thiết bị hoặc bỏ qua |
| Chọn ảnh đã có | Không | Photo Picker/SAF trả URI đọc được | Tiếp tục lưu ghi chú không ảnh |
| Gắn vị trí hiện tại | Không | Người dùng cho phép và có nguồn vị trí/fix | Nhập tên địa điểm hoặc bỏ qua |
| Gắn địa điểm bằng văn bản | Không | Người dùng nhập | Lưu text, không cần tọa độ |
| Đồng bộ ghi chú | Có theo policy ứng dụng | Internet + phiên phù hợp | Room/outbox giữ dữ liệu chờ WorkManager |
| Xem lịch ôn tập | Có theo phạm vi ứng dụng | Room/Flow | Hoạt động dù không có camera/location |

**Chọn cách suy nghĩ đúng:** hành động `Save Note` phải nhận một `NoteDraft` hợp lệ ngay cả khi `photo=null` và `location=null`. Không tạo API lưu có chữ ký bắt buộc `save(note, photoUri, lat, lon)` nếu nghiệp vụ không thực sự cần ba tham số đó.

### 1.2. Một bản ghi tối thiểu hợp lệ

~~~kotlin
data class NoteDraft(
    val title: String,
    val body: String,
    val attachmentLocalId: String? = null,
    val placeLabel: String? = null,
    val latitude: Double? = null,
    val longitude: Double? = null
)
~~~

**Hợp đồng:**

- `title`/`body` phải theo validation của ứng dụng, không phụ thuộc thiết bị.
- `attachmentLocalId` chỉ có sau khi ảnh/tệp đã được ứng dụng sở hữu an toàn.
- `placeLabel` có thể là `"Thư viện trường"` do người dùng nhập, **không cần** GPS.
- `latitude`/`longitude` cùng null khi không có tọa độ; nếu có thì phải nằm trong miền hợp lệ, gắn nguồn và thời điểm đo khi cần.
- Không tự gán `0.0, 0.0` để biểu diễn “không có vị trí”: đó là tọa độ thật, không phải null.
- Không ghi `"Permission denied"` vào cột location như một giá trị nghiệp vụ.

### 1.3. Luồng tối thiểu phải độc lập

~~~mermaid
flowchart TD
    Start[Người học nhập tiêu đề và nội dung] --> Validate{Hợp lệ?}
    Validate -->|Không| Correct[Hiển thị lỗi nhập]
    Validate -->|Có| Save[Repository.saveDraft]
    Camera[Chụp ảnh tùy chọn] -.-> Save
    Picker[Chọn ảnh có sẵn] -.-> Save
    Location[Gắn vị trí hiện tại] -.-> Save
    Manual[Nhập tên địa điểm] -.-> Save
    Save --> Room[(Room: Note + optional metadata)]
    Room --> Ui[Compose/StateFlow: Đã lưu trên thiết bị]
    Room --> Outbox[(Room: Sync outbox)]
    Outbox --> Work[WorkManager]
    Work -->|Không có mạng| Outbox
    Work -->|Có mạng/phiên hợp lệ| Api[Remote API]
~~~

**Đường chính** chỉ đi từ nhập nội dung → validation → Room. Các nhánh camera/location là những nguồn dữ liệu bổ sung; trạng thái lỗi của chúng không được chặn nút lưu ghi chú.

---

## 2. Thiếu camera/location có thể mang nhiều nghĩa

### 2.1. Sáu tình huống phải phân biệt

| Tình huống | Camera | Vị trí | Kết luận |
|---|---|---|---|
| Không có phần cứng | Camera sensor không tồn tại | Không có GPS receiver; vẫn có thể có vị trí qua mạng | Cần phương án khác |
| Có phần cứng nhưng không có quyền | CameraX cần `CAMERA` chưa cấp | `ACCESS_COARSE_LOCATION`/`ACCESS_FINE_LOCATION` chưa cấp | Không được truy cập; xin đúng lúc nếu có ý định |
| Dịch vụ/công tắc tắt | Camera bị privacy toggle/thiết bị vô hiệu | Location services đang Off | Không cố vượt cài đặt |
| Thiếu ứng dụng xử lý | Không có camera app nhận `ACTION_IMAGE_CAPTURE` | Dịch vụ location provider/app phụ thuộc không cài | Intent/API có thể thất bại dù có hardware |
| API chạy nhưng không trả kết quả | Camera bị app khác giữ, không ghi ảnh | Timeout, fused trả `null`, fix quá cũ | Cho đường fallback |
| Người dùng không muốn dùng | Không chọn ảnh | Không muốn chia sẻ vị trí | Không xin quyền/vận hành sensor |

### 2.2. Capability ≠ permission ≠ successful result

~~~text
CÓ CAMERA HARDWARE
    ≠ CÓ CAMERA APP
    ≠ CAMERA ĐANG RẢNH
    ≠ CAMERA ĐÃ ĐƯỢC CẤP QUYỀN CHO APP DÙNG TRỰC TIẾP
    ≠ CHỤP ẢNH VÀ LƯU FILE THÀNH CÔNG

CÓ GPS
    ≠ LOCATION SERVICES ĐANG BẬT
    ≠ NGƯỜI DÙNG ĐÃ CHO QUYỀN VỊ TRÍ
    ≠ CÓ CURRENT FIX
    ≠ TỌA ĐỘ ĐỦ MỚI VÀ ĐỦ CHÍNH XÁC
~~~

Kiểm tra `hasSystemFeature(FEATURE_CAMERA_ANY)` là một **tín hiệu về hardware**, không phải lệnh cam kết rằng `TakePicture` luôn hoạt động.

Kiểm tra `hasSystemFeature(FEATURE_LOCATION_GPS)==false` cũng **không đủ để kết luận không thể có location**: thiết bị có thể dùng network-based location hoặc các nguồn khác. Và trên một thiết bị có GPS, người dùng vẫn có thể tắt Location hoặc cấp vị trí gần đúng.

### 2.3. Chọn thứ tự phản hồi phù hợp

~~~mermaid
flowchart TD
    Optional[Người dùng chọn thao tác bổ sung] --> Can{Có phương án phù hợp?}
    Can -->|Có| Attempt[Thử thao tác với quyền/UX hợp lệ]
    Can -->|Không| Fallback[Đề nghị chọn ảnh/nhập địa điểm/bỏ qua]
    Attempt --> Result{Có kết quả sử dụng được?}
    Result -->|Có| Validate[Kiểm tra nguồn, nội dung và gắn draft]
    Result -->|Không| Fallback
    Validate --> Save[Save Note vẫn hoạt động]
    Fallback --> Save
~~~

**Không** thiết kế một màn hình trắng hoặc hộp thoại “thiết bị không hỗ trợ, thoát ứng dụng” chỉ vì hai tính năng tùy chọn không khả dụng.

---

## 3. AndroidManifest: khai báo tính năng là tùy chọn

### 3.1. `uses-feature` và bộ lọc thiết bị trên Play

Nếu manifest (hoặc dependency manifest được merge) khai báo camera/GPS là **bắt buộc**, Google Play có thể lọc thiết bị không hỗ trợ khỏi danh sách tương thích. Ứng dụng Sổ tay dùng camera/location **chỉ như enhancement**, do đó khai báo rõ `required="false"`.

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <!-- Vị trí chỉ dùng khi người học chủ động muốn gắn. -->
    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <!-- Camera dùng qua app camera bên ngoài/Photo Picker
         trong ví dụ; không yêu cầu CAMERA trực tiếp. -->

    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.camera.autofocus"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.location"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.location.gps"
        android:required="false" />

    <uses-feature
        android:name="android.hardware.location.network"
        android:required="false" />

    <application ...>
        <!-- Activity, FileProvider, ... -->
    </application>
</manifest>
~~~

**Các lưu ý quan trọng:**

- `<uses-feature android:required="false">` giúp mô tả rằng phần cứng không bắt buộc. App phải **thực sự chạy đúng** khi feature không có.
- Các `<uses-permission>` về vị trí không tự động cấp quyền runtime trên Android 6+. Chỉ xin khi người học chọn gắn vị trí.
- Đối với ví dụ `TakePicture` giao ảnh cho **ứng dụng camera khác** qua Intent và `FileProvider`, **không khai báo `CAMERA` nếu app không tự sử dụng Camera API**. Nếu app dùng CameraX/Camera2 trực tiếp, xem phần riêng về `CAMERA` permission.
- Nhiều dependency có thể khai manifest riêng; cần kiểm tra **merged manifest** của cấu hình build và phần khai báo permission/feature được suy diễn, không chỉ một tệp manifest nguồn.
- Với Google Play, `uses-permission` có thể khiến Play suy ra hardware feature tương ứng trong một số trường hợp; khai báo optional rõ và kiểm tra `Device catalog` khi phát hành.
- Không khai `android.hardware.camera` required=true khi máy tính bảng không camera vẫn phải ghi chú được.
- Mã XML trên là phần **mẫu cần ghép vào manifest của project**. Không thêm nguyên hai thẻ root manifest vào một project có manifest sẵn.

### 3.2. Không nên yêu cầu vị trí nền chỉ để gắn note

Nếu người học bấm **“Gắn vị trí hiện tại”** khi màn hình soạn ghi chú đang mở, app chỉ cần **foreground location**. Không xin `ACCESS_BACKGROUND_LOCATION` để có một tọa độ gắn note. Đây là nguyên tắc tối thiểu hóa quyền và giảm rủi ro bị từ chối khi phát hành Play.

### 3.3. Trường hợp CameraX trực tiếp

Khi app sở hữu viewfinder bằng CameraX/Camera2, thường cần:

~~~xml
<uses-permission
    android:name="android.permission.CAMERA" />

<uses-feature
    android:name="android.hardware.camera.any"
    android:required="false" />
~~~

Đặt `CAMERA` vào manifest **chỉ khi code thật sự cần**. Phải kiểm tra runtime permission trước khi bind/use camera; device không có camera vẫn phải cho phép nhập ghi chú/chọn ảnh. Khai `CAMERA` sai trong app chỉ gọi external camera Intent có thể làm luồng capture phức tạp không cần thiết, đặc biệt khi quyền chưa cấp.

### 3.4. Phân biệt yêu cầu tính năng với chính sách Play

| Hình thức triển khai | Camera hardware bắt buộc? | Quyền CAMERA cho app? | Fallback |
|---|---|---|---|
| Sổ tay chỉ gõ chữ | Không | Không | Không cần |
| Mở camera app qua `TakePicture` + `FileProvider` | Không | Thường **không cần** khi app không trực tiếp dùng Camera API | Chọn ảnh / không ảnh |
| Embedded CameraX preview | Không đối với core note; tùy chọn module camera | **Có**, xin runtime khi cần | Photo Picker |
| Chọn ảnh qua `PickVisualMedia` | Không | Không cần `CAMERA` | SAF / không ảnh |
| Gắn location bằng foreground API | Không | Không cần CAMERA; cần permission location nếu truy cập vị trí | Nhập địa điểm thủ công |

**Từ “camera feature optional” không tự nghĩa “mọi thiết bị đều có thể mở UI chụp”.** UI chỉ hứa chức năng mà có đường hoạt động hoặc fallback.

---

## 4. Kiểm tra khả năng thiết bị nhưng không biến feature flag thành nguồn sự thật tuyệt đối

### 4.1. Lớp capabilities dành cho UX

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager

data class DeviceCapabilities(
    val declaresAnyCamera: Boolean,
    val declaresGpsLocation: Boolean,
    val declaresNetworkLocation: Boolean
) {
    val hasSomeLocationHardwareHint: Boolean
        get() = declaresGpsLocation ||
            declaresNetworkLocation
}

fun readDeviceCapabilities(
    context: Context
): DeviceCapabilities {
    val pm = context.packageManager

    return DeviceCapabilities(
        declaresAnyCamera = pm.hasSystemFeature(
            PackageManager.FEATURE_CAMERA_ANY
        ),
        declaresGpsLocation = pm.hasSystemFeature(
            PackageManager.FEATURE_LOCATION_GPS
        ),
        declaresNetworkLocation = pm.hasSystemFeature(
            PackageManager.FEATURE_LOCATION_NETWORK
        )
    )
}
~~~

`DeviceCapabilities` là **snapshot tín hiệu phần cứng** cho UI/telemetry, không phải “phán quyết trước” rằng người dùng chắc chắn chụp được ảnh hay lấy được tọa độ. Không phải mọi provider location đều tương đương GPS/network hardware. Nguồn vị trí có thể phụ thuộc cài đặt hệ thống, phần mềm hoặc dịch vụ ngoài.

### 4.2. Tách kết quả thao tác khỏi capabilities

~~~kotlin
sealed interface OptionalActionResult<out T> {
    data class Success<T>(
        val value: T
    ) : OptionalActionResult<T>

    data object Unavailable :
        OptionalActionResult<Nothing>

    data object PermissionMissing :
        OptionalActionResult<Nothing>

    data object UserCancelled :
        OptionalActionResult<Nothing>

    data object NoUsableResult :
        OptionalActionResult<Nothing>

    data class TemporaryError(
        val reasonCode: String
    ) : OptionalActionResult<Nothing>
}
~~~

**Các trạng thái khác nhau dẫn tới cách nói khác nhau:**

- `Unavailable`: không có giải pháp capture/location hiện tại → gợi ý lựa chọn khác.
- `PermissionMissing`: nếu người dùng đang chủ động dùng tính năng, giải thích và có thể cho request quyền; nếu từ chối vẫn lưu note.
- `UserCancelled`: không biến thành error đỏ/toast đe dọa.
- `NoUsableResult`: đã thử nhưng không có ảnh hoặc location fix trong thời hạn.
- `TemporaryError`: camera đang bận, provider ném I/O error, mất Google Play services — có thể thử lại hoặc dùng fallback.
- `Success`: vẫn cần **validation** dữ liệu và account scope trước khi thêm vào draft.

### 4.3. Vì sao `resolveActivity` không phải tuyệt đối?

Nếu sử dụng camera intent trực tiếp, app có thể muốn tìm một app xử lý. Trên Android 11+ (API 30+) có **package visibility**: phép query để liệt kê/resolving package có thể bị giới hạn khi app không khai báo query phù hợp. Vì vậy:

1. Không suy chắc `resolveActivity()==null` nghĩa **không có camera/hardware**.
2. Có thể dùng Activity Result Contract và xử lý lỗi start `ActivityNotFoundException` / `SecurityException`.
3. Nếu cần query trước, chỉ khai báo `<queries>` cần thiết trong manifest và vẫn xử lý lỗi khi launch.
4. Camera app có thể bị vô hiệu/thiếu/quá tải ngay cả khi query trả kết quả.
5. Photo Picker được ưu tiên làm một đường bổ sung không lệ thuộc camera phần cứng.

### 4.4. Tài khoản và trạng thái máy là hai trục riêng

Đổi account giữa khi camera/location đang mở không được làm nội dung kết quả **tự gắn vào ghi chú của tài khoản mới**. ViewModel lưu `draftId` và `accountEpoch` gốc; callback nhận kết quả kiểm tra scope trước khi commit, hoặc yêu cầu người dùng xác nhận lại destination.

---

## 5. Camera không có: vẫn chụp nếu được, nhưng luôn có đường chọn ảnh

### 5.1. UX không biến “không có camera” thành “không có ảnh”

Trong màn hình tạo ghi chú, dùng ba hành động độc lập:

~~~text
Thêm ảnh (tùy chọn)
  ├─ [Chụp ảnh]            → camera app/CameraX nếu khả dụng
  ├─ [Chọn ảnh trên máy]   → Android Photo Picker
  └─ [Để sau, lưu ghi chú] → vẫn gọi repository.saveDraft(...)
~~~

Khi camera feature không có hoặc không mở được camera app:

- Không hiển thị lỗi khiến người dùng mất text đã gõ.
- Có thể **ẩn/disable có giải thích** nút Chụp ảnh nếu kiểm tra thấy rõ không có hardware; nhưng luôn giữ nút **Chọn ảnh trên máy**.
- Nếu `hasSystemFeature` trả true mà camera Intent thất bại, mở fallback bằng thông báo ngắn và giữ draft.
- Không tự động kích hoạt photo picker khi người dùng chưa chọn cách khác; cho họ quyết định.
- Không ngầm giả rằng mọi máy không camera đều có ảnh lưu sẵn.

### 5.2. Dùng camera app bên ngoài bằng Activity Result

`ActivityResultContracts.TakePicture()` yêu cầu URI đầu ra mà camera app có thể ghi và trả về `Boolean`. Nó không trực tiếp cung cấp một bitmap bền vững để app lưu qua process death; **ứng dụng phải quản lý file đích**.

Tại màn hình dùng Compose, nút **Chụp ảnh** có thể gọi contract. Với đường này, nếu **app không tự dùng Camera API**, thường **không cần** runtime permission `CAMERA`. Camera app nhận Intent sẽ tự thực hiện việc truy cập cảm biến theo quyền/cơ chế của nó; app nhận file thông qua URI cấp quyền.

### 5.3. Khai báo FileProvider với đúng phạm vi

Trong `AndroidManifest.xml`, bên trong `<application>`:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">

    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/capture_file_paths" />
</provider>
~~~

Tệp cấu hình tương ứng của project (ví dụ `res/xml/capture_file_paths.xml`):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path
        name="captured_images"
        path="captures/" />
</paths>
~~~

Ở đây file được tạo trong `context.cacheDir/captures/`; `FileProvider` chỉ chia sẻ những file nằm trong phạm vi đã định, không mở toàn bộ filesystem. **Không** dùng `Uri.fromFile(file)` hay `file://` với app camera khác; Android có giới hạn chia sẻ file URI và đó còn là thiết kế quyền kém.

`android:grantUriPermissions="true"` cho phép grant tạm thời với content URI; `exported="false"` giữ provider không trở thành endpoint public mở bừa. Với camera Intent tự xây `ACTION_IMAGE_CAPTURE`, cần gắn `MediaStore.EXTRA_OUTPUT` cùng flags `FLAG_GRANT_WRITE_URI_PERMISSION` và ClipData thích hợp. `TakePicture` của AndroidX xử lý Intent output theo contract; kiểm tra phiên bản Activity dependency và thiết bị thực tế.

**Lưu ý cú pháp:** `${applicationId}` trong manifest được Gradle manifest placeholder thay bằng applicationId của biến thể. Đây là đoạn cấu hình sẽ thêm vào **project Android thực**, không phải tệp cần tạo ở bước soạn bài kiến thức hiện tại.

### 5.4. Tạo file ảnh tạm có tên ứng dụng tự sinh

~~~kotlin
import android.content.Context
import androidx.core.content.FileProvider
import android.net.Uri
import java.io.File

data class PendingCapture(
    val file: File,
    val uri: Uri
)

fun createPendingCapture(
    context: Context
): PendingCapture {
    val dir = File(context.cacheDir, "captures")
    if (!dir.isDirectory && !dir.mkdirs()) {
        throw IllegalStateException(
            "Cannot create capture directory"
        )
    }

    val file = File.createTempFile(
        "capture_",
        ".jpg",
        dir
    )

    val uri = FileProvider.getUriForFile(
        context,
        "${context.packageName}.fileprovider",
        file
    )

    return PendingCapture(file, uri)
}
~~~

Tên file sinh ngẫu nhiên và ở vùng riêng tư, không lấy trực tiếp từ input app ngoài. Đuôi `.jpg` chỉ là **gợi ý cho camera app**; sau khi nhận, phải kiểm tra file thật và kích thước, không tự tin là JPEG chỉ nhờ tên file.

### 5.5. Nút Chụp ảnh trong Compose có fallback

Ví dụ độc lập, rút gọn để thấy rõ xử lý launch và kết quả:

~~~kotlin
import android.content.ActivityNotFoundException
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import java.io.File

@Composable
fun CameraEnhancement(
    onCaptured: (File) -> Unit,
    onCaptureUnavailable: () -> Unit,
    onCaptureNotCompleted: () -> Unit
) {
    val context = LocalContext.current
    var pendingPath by rememberSaveable {
        mutableStateOf<String?>(null)
    }

    val camera = rememberLauncherForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { succeeded: Boolean ->
        val path = pendingPath
        pendingPath = null

        if (path == null) {
            // Callback không còn file đích; không ghi ảnh
            // không rõ nguồn vào ghi chú.
            onCaptureUnavailable()
        } else {
            val file = File(path)
            if (succeeded && file.isFile &&
                file.length() > 0L
            ) {
                // Repository còn phải validate byte/size.
                onCaptured(file)
            } else {
                file.delete()
                onCaptureNotCompleted()
            }
        }
    }

    Column {
        Button(
            onClick = {
                val target = try {
                    createPendingCapture(context)
                } catch (error: Exception) {
                    onCaptureUnavailable()
                    return@Button
                }

                pendingPath = target.file.absolutePath

                try {
                    camera.launch(target.uri)
                } catch (missing: ActivityNotFoundException) {
                    target.file.delete()
                    pendingPath = null
                    onCaptureUnavailable()
                } catch (denied: SecurityException) {
                    target.file.delete()
                    pendingPath = null
                    onCaptureUnavailable()
                }
            }
        ) {
            Text("Chụp ảnh")
        }
    }
}
~~~

**Giới hạn và cách nâng cấp của mẫu:**

- `onCaptureUnavailable` có thể hiện “Không thể mở camera. Bạn có thể chọn ảnh có sẵn hoặc lưu ghi chú không ảnh”, **không** xóa text.
- `onCaptureNotCompleted` nên hiện thông điệp trung tính hoặc không hiện cảnh báo: `TakePicture` trả false có thể do người dùng hủy **hoặc** camera không tạo được ảnh, không chứng minh máy không có camera.
- `succeeded=true` **chưa** chứng minh file đúng MIME, là ảnh hợp lệ hay kích thước an toàn. Repository phải validate trước khi gắn draft/đồng bộ.
- Nếu người dùng cancel, file tạm phải được dọn; giữ note đang soạn.
- `pendingPath` được giữ qua configuration recreation bằng `rememberSaveable`, nhưng không đủ để bảo đảm khôi phục an toàn sau mọi process death hoặc multi-window. Ứng dụng thật nên giữ **pending capture record** trong `SavedStateHandle`/persistent state, kiểm tra file còn tồn tại và có cleanup orphan; không dùng path từ Intent bên ngoài.
- Gọi hai lần launch cùng lúc hoặc tạo nhiều capture ở các màn hình khác nhau cần cơ chế điều phối một pending request/draft; không cho callback ảnh cũ ghi vào draft mới.
- Có thể có lỗi camera app khác ngoài hai exception trong ví dụ; tầng UI cần một handler lỗi có kiểm soát mà không nuốt `CancellationException`.
- `File.createTempFile` không được dùng `FilesDir` công khai; file trong cache có thể bị hệ thống xóa. **Khi người dùng chọn lưu ảnh**, chuyển/copy file đã kiểm tra sang app-private managed storage trước khi ghi Room reference bền vững.
- Callback đến khi user đã đổi tài khoản: kiểm tra `draftId`/`sessionEpoch` trước khi lưu ảnh.

### 5.6. Lựa chọn phổ biến hơn: Photo Picker không cần camera

Để chọn ảnh đã có, dùng AndroidX Activity Result `PickVisualMedia`:

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ExistingPhotoButton(
    onPhotoSelected: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { selected: Uri? ->
        if (selected != null) {
            onPhotoSelected(selected)
        }
        // null là hủy/không chọn; không chặn Save Note.
    }

    Button(
        onClick = {
            picker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia
                        .ImageOnly
                )
            )
        }
    ) {
        Text("Chọn ảnh trên thiết bị")
    }
}
~~~

**Ý nghĩa:**

- Photo Picker không cần **camera hardware** và thường không cần app xin quyền đọc toàn bộ thư viện ảnh để người dùng chọn vài ảnh.
- AndroidX contract dùng Photo Picker khả dụng hoặc đường fallback như SAF tùy thiết bị/library; cần test mức API/minSdk và provider.
- URI được chọn là dữ liệu từ bên ngoài app; không giữ nguyên URI làm đường dẫn upload dài hạn nếu grant có thể hết hạn. **Đọc/copy stream có giới hạn vào app-private storage**, xác minh MIME/kích thước/pixel, rồi mới gắn vào note.
- Nếu picker không có ảnh hoặc người dùng nhấn Back, ghi chú vẫn lưu dưới dạng text-only.
- Với ảnh có EXIF GPS, cân nhắc lọc metadata nhạy cảm khi lưu/upload nếu sản phẩm không cần; đừng mặc định ảnh người dùng chọn đồng nghĩa họ đồng ý tiết lộ vị trí.
- Một số thiết bị không có đầy đủ media picker/provider, vì vậy nên có thêm lựa chọn chọn tệp qua SAF hoặc nút bỏ qua.

### 5.7. Một đường bổ sung: chọn tài liệu qua SAF

Nếu người dùng muốn đính tệp thay cho ảnh chụp, có thể dùng `ActivityResultContracts.OpenDocument()` với MIME allowlist:

~~~kotlin
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ChooseDocumentButton(
    onChosen: (Uri) -> Unit
) {
    val openDocument = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        uri?.let(onChosen)
    }

    Button(
        onClick = {
            openDocument.launch(
                arrayOf(
                    "image/jpeg",
                    "image/png",
                    "application/pdf"
                )
            )
        }
    ) {
        Text("Chọn ảnh hoặc PDF có sẵn")
    }
}
~~~

SAF có cơ chế quyền URI khác Photo Picker và camera contract. Nếu cần dùng lâu dài, chỉ `takePersistableUriPermission()` khi **đúng action/grant cho phép**; không giả định mọi `content://` đều có persistable grant. Chiến lược đơn giản cho Sổ tay offline-first là **copy stream có hard limit ngay khi grant còn hiệu lực** rồi giữ app-private file bền vững.

### 5.8. “Ảnh đã chọn” vẫn là đầu vào không đáng tin

Cần kiểm tra:

| Kiểm tra | Vì sao |
|---|---|
| `ContentResolver.openInputStream` đọc được | URI có thể mất quyền/provider lỗi |
| Tổng byte đọc thực ≤ hạn (ví dụ 10 MiB) | Metadata `SIZE` có thể thiếu/sai |
| Magic bytes và decoder khớp PNG/JPEG | MIME/đuôi file có thể giả |
| Kích thước ảnh, ví dụ ≤25 triệu pixel | Tránh giải nén chiếm RAM quá lớn |
| Đường dẫn private random | Tránh tên do sender gán gây traversal/collision |
| Người dùng xác nhận attachment | Không tự upload chỉ vì picker trả URI |
| Account/draft hiện hành | Không gắn ảnh A vào note B sau callback muộn |

Không dùng `readBytes()` cho stream chưa biết kích thước; dùng buffer nhỏ và giới hạn ngay khi copy.

---

## 6. Giới hạn ảnh và lưu tệp tạm an toàn

### 6.1. Đọc stream theo ngân sách byte

Ví dụ ứng dụng chọn **10 MiB/ảnh**; con số chỉ minh họa cho chính sách sản phẩm.

~~~kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.io.IOException

private const val MAX_IMAGE_BYTES = 10L * 1024L * 1024L

suspend fun copySelectedImage(
    context: Context,
    uri: Uri
): File = withContext(Dispatchers.IO) {
    require(uri.scheme == "content") {
        "Only content URIs are supported"
    }

    val dir = File(
        context.noBackupFilesDir,
        "pending_images"
    )
    if (!dir.isDirectory && !dir.mkdirs()) {
        throw IOException("Cannot create attachment inbox")
    }

    val privateFile = File.createTempFile(
        "pending_",
        ".image",
        dir
    )

    try {
        val stream = context.contentResolver
            .openInputStream(uri)
            ?: throw IOException("Unable to open image")

        var total = 0L
        var zeroReads = 0
        stream.use { source ->
            FileOutputStream(privateFile).use { target ->
                val buffer = ByteArray(8 * 1024)

                while (true) {
                    currentCoroutineContext().ensureActive()
                    val count = source.read(buffer)

                    if (count < 0) break
                    if (count == 0) {
                        zeroReads++
                        if (zeroReads >= 16) {
                            throw IOException(
                                "Image stream made no progress"
                            )
                        }
                        continue
                    }
                    zeroReads = 0

                    if (
                        count.toLong() > MAX_IMAGE_BYTES - total
                    ) {
                        throw IOException(
                            "Image exceeds 10 MiB limit"
                        )
                    }

                    target.write(buffer, 0, count)
                    total += count.toLong()
                }
            }
        }

        if (total == 0L) {
            throw IOException("Empty image file")
        }

        privateFile
    } catch (error: Throwable) {
        privateFile.delete()
        throw error
    }
}
~~~

**Tại sao đọc theo buffer?**

- `OpenableColumns.SIZE` có thể là null, -1 hoặc thông tin không chính xác; giới hạn **thật** nằm trong vòng đọc byte.
- Khi vượt hạn, xóa file tạm và trả thông báo nhẹ; không xóa note.
- `ensureActive()` kiểm tra coroutine cancellation giữa các lần đọc. Với ContentProvider chậm, một lần `read()` có thể chặn; cần theo dõi elapsed time/timeout và có phương án cancel ở tầng API phù hợp.
- Với provider liên tục trả `read()==0`, mã giới hạn số vòng không có tiến triển để tránh quay vòng CPU vô hạn.
- Nếu OS giết process, `catch/finally` có thể không chạy. Khi app mở lại, cần dọn file `pending_` không còn được Room/pending import tham chiếu.
- Với `FileProvider` capture, file đã ở private cache; không cần đi lại qua ContentResolver rồi giữ URI tạm vô hạn. Tuy vậy vẫn validate file thật, chuyển sang managed storage và dọn file capture khi lỗi.

### 6.2. Kiểm tra ảnh mà không decode đầy đủ vào RAM

~~~kotlin
import android.graphics.BitmapFactory
import java.io.File
import java.io.IOException

fun validateImageDimensions(file: File) {
    val options = BitmapFactory.Options().apply {
        inJustDecodeBounds = true
    }

    BitmapFactory.decodeFile(
        file.absolutePath,
        options
    )

    val width = options.outWidth
    val height = options.outHeight
    val isAllowedMime =
        options.outMimeType == "image/jpeg" ||
            options.outMimeType == "image/png"

    val validBounds =
        width in 1..8_000 &&
            height in 1..8_000 &&
            width.toLong() * height <= 25_000_000L

    if (
        !isAllowedMime ||
        !validBounds ||
        file.length() !in 1L..MAX_IMAGE_BYTES
    ) {
        throw IOException("Invalid or oversized image")
    }
}
~~~

`inJustDecodeBounds` chỉ lấy kích thước và MIME nhận diện, không tạo bitmap full-resolution. Một file **8 MiB** vẫn có thể khai **20.000×15.000 px** và gây tiêu tốn RAM lớn nếu giải mã; vì vậy phải kiểm tra **cả byte và pixel**.

**Đừng coi decoder/bounds check là antivirus.** File ảnh có thể chứa metadata nhạy cảm, ảnh hỏng chỉ phát hiện ở bước decode sâu hoặc những payload gây lỗi codec. Khi cần upload, cần thiết kế thêm validation/sanitization theo backend và threat model.

### 6.3. Quy tắc ownership và cleanup

~~~text
CHỤP/CHỌN:
    file pending chưa được người học xác nhận
       ↓
VALIDATE:
    định dạng, byte, kích thước pixel
       ↓
PREVIEW:
    xem ảnh trước khi gắn vào note
       ↓
CONFIRM:
    chuyển file vào managed private directory
    Room transaction lưu attachment metadata
       ↓
SYNC:
    WorkManager dùng path/ID app-private từ Room
~~~

Nếu người dùng **Hủy ảnh**, xóa pending file. Nếu họ **Lưu note không ảnh**, chỉ save text và dọn pending. Nếu Room commit xong nhưng process chết trước WorkManager enqueue, recovery quét outbox bền vững.

**File system và Room không cùng một transaction**: nên có metadata `PENDING/CONFIRMED` và reconciliation để tránh record chỉ tới file bị mất hoặc xóa file đã confirm nhưng chưa đồng bộ.

### 6.4. Nếu dùng CameraX trực tiếp

CameraX tạo trải nghiệm viewfinder trong app, nhưng tăng độ phức tạp:

1. Kiểm tra `FEATURE_CAMERA_ANY` như hint, không xem là guarantee.
2. Yêu cầu runtime `CAMERA` **chỉ khi người dùng bấm Chụp ảnh** hoặc mở đúng tính năng.
3. Sau khi granted, kiểm tra `ProcessCameraProvider` và camera selector khả dụng; quá trình bind use cases vẫn có thể thất bại.
4. Theo dõi lifecycle camera, giải phóng resource khi UI không còn hiển thị.
5. Nếu privacy toggle/system policy hoặc camera busy, show Photo Picker/manual fallback.
6. Không hiển thị một camera preview trống chặn `Save Note`.
7. Không coi vị trí GPS là dependency của camera trừ khi sản phẩm có lý do rõ ràng, và không tự ghi EXIF location.

Bài này dùng external camera contract để minh họa graceful degradation; CameraX cần một lớp riêng chuyên quản lý permission, lifecycle và lỗi hardware.

---

## 7. Thiếu định vị: ưu tiên nhập thủ công và quyền tối thiểu

### 7.1. Người học có thể ghi lại nơi học mà không có tọa độ

Trong Sổ tay, câu hỏi nghiệp vụ là **“Bạn muốn ghi nơi đã học ở đâu?”**, không nhất thiết là “Máy đo được latitude/longitude nào?”.

~~~text
[Địa điểm học] (không bắt buộc)

  [Gắn vị trí hiện tại]
  [Nhập tên địa điểm]
  [Không gắn địa điểm]

Nếu chọn nhập:
  "Thư viện Quận 3"   → lưu placeLabel
  latitude, longitude → null

Nếu chọn không:
  placeLabel = null
  latitude = null
  longitude = null

Cả hai vẫn cho phép [Lưu ghi chú].
~~~

**Điểm cốt lõi:** không có GPS không cản trở lưu `placeLabel`; location là metadata bổ sung, không phải điều kiện hợp lệ của note.

### 7.2. Ba khái niệm định vị dễ nhầm

- **GPS hardware:** một loại cảm biến/receiver để lấy vị trí. Máy tính bảng Wi-Fi có thể không có GPS.
- **Location provider/service:** hệ thống có thể cung cấp vị trí từ mạng, GPS hoặc kết hợp nhiều nguồn, tùy thiết bị/cấu hình.
- **Fused Location Provider:** API từ Google Play services có thể tối ưu hóa nguồn dữ liệu, nhưng **không phải mọi thiết bị Android đều có Play services**. App không nên phụ thuộc tuyệt đối dịch vụ này để làm việc cốt lõi.

Ngay cả khi `FEATURE_LOCATION_GPS=false`, network-based location có thể khả dụng. Ngược lại, `FEATURE_LOCATION_GPS=true` không bảo đảm một fix hiện tại.

### 7.3. Không dùng fallback bằng tọa độ giả

Sai:

~~~kotlin
val latitude = location?.latitude ?: 0.0
val longitude = location?.longitude ?: 0.0
saveNote(latitude, longitude)
~~~

`0.0,0.0` là một tọa độ địa lý thật. Nếu không có fix, dùng **null** và mô tả nguồn dữ liệu.

~~~kotlin
enum class NotePlaceSource {
    MANUAL_LABEL,
    DEVICE_LOCATION
}

data class OptionalNotePlace(
    val label: String?,
    val latitude: Double?,
    val longitude: Double?,
    val source: NotePlaceSource?,
    val accuracyMeters: Float? = null,
    val observedAtMillis: Long? = null
) {
    init {
        require(
            (latitude == null) == (longitude == null)
        ) {
            "Latitude and longitude must be both set or both null"
        }

        if (latitude != null) {
            val confirmedLongitude = requireNotNull(longitude)
            require(
                latitude.isFinite() &&
                    confirmedLongitude.isFinite() &&
                    latitude in -90.0..90.0 &&
                    confirmedLongitude in -180.0..180.0
            )
        }
    }
}
~~~

Ví dụ `source=MANUAL_LABEL` có thể có label nhưng **không có tọa độ**. `source=DEVICE_LOCATION` có thể có tọa độ và accuracy, nhưng giá trị vẫn được xem như **ước tính**. App nên xác định rõ thời gian, độ chính xác và ý định chia sẻ trước khi sync lên server.

---

## 8. Xin quyền location đúng lúc, không ép người dùng

### 8.1. Kiểm tra quyền foreground trên Android

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

data class ForegroundLocationPermission(
    val coarseGranted: Boolean,
    val fineGranted: Boolean
) {
    val anyForegroundLocationGranted: Boolean
        get() = coarseGranted || fineGranted
}

fun readForegroundLocationPermission(
    context: Context
): ForegroundLocationPermission =
    ForegroundLocationPermission(
        coarseGranted =
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.ACCESS_COARSE_LOCATION
            ) == PackageManager.PERMISSION_GRANTED,

        fineGranted =
            ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.ACCESS_FINE_LOCATION
            ) == PackageManager.PERMISSION_GRANTED
    )
~~~

Trên Android 6+ (`API 23+`), `ACCESS_COARSE_LOCATION` và `ACCESS_FINE_LOCATION` là quyền runtime. Không đọc một biến `permissionGranted` đã lưu từ tuần trước vì người dùng có thể thu hồi quyền qua Settings hoặc Android tự reset permission của app ít dùng.

### 8.2. Mặc định chỉ xin vị trí gần đúng nếu đã đủ

Sổ tay ghi `“Gần trường đại học”` thường không cần vị trí đến từng mét. Với nhu cầu này, chỉ xin **`ACCESS_COARSE_LOCATION`** khi người học bấm **“Gắn vị trí hiện tại”**; nếu cần độ chính xác cao phục vụ một tính năng thực sự có lý do, hãy thiết kế luồng xin precise riêng.

Trên Android 12+ (API 31+), người dùng có thể chọn **vị trí gần đúng (approximate)** ngay cả khi ứng dụng đề nghị precise. Khi cần xin `ACCESS_FINE_LOCATION`, Android khuyến nghị yêu cầu cùng `ACCESS_COARSE_LOCATION`, không chỉ yêu cầu FINE riêng. Không từ chối một ghi chú chỉ vì người dùng chỉ cho COARSE.

### 8.3. Compose permission request gắn với nút “Gắn vị trí”

~~~kotlin
import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun AttachCurrentLocationButton(
    onUseCurrentLocation: () -> Unit,
    onLocationNotPermitted: () -> Unit
) {
    val context = LocalContext.current

    val permissionLauncher =
        rememberLauncherForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                onUseCurrentLocation()
            } else {
                onLocationNotPermitted()
            }
        }

    Button(
        onClick = {
            val access =
                readForegroundLocationPermission(context)

            if (access.anyForegroundLocationGranted) {
                onUseCurrentLocation()
            } else {
                // User đã chủ động chọn gắn vị trí.
                permissionLauncher.launch(
                    Manifest.permission.ACCESS_COARSE_LOCATION
                )
            }
        }
    ) {
        Text("Gắn vị trí hiện tại")
    }
}
~~~

**Điểm cần giữ:**

- `rememberLauncherForActivityResult` chỉ `launch()` trong `onClick`; không khởi động permission dialog trong thân Composable hoặc `LaunchedEffect(Unit)`.
- `onLocationNotPermitted` hiển thị lựa chọn nhập địa điểm hoặc bỏ qua, **không tự mở lại dialog**.
- Có permission chưa nghĩa location services bật hoặc có fix; `onUseCurrentLocation()` vẫn có thể trả `Unavailable`/`NoFix`.
- Nếu màn hình không muốn gắn địa điểm, **không cần xin permission**.
- Khi muốn precise (thật sự cần), dùng `RequestMultiplePermissions` cho cả COARSE/FINE, xem kết quả thực tế và hỗ trợ approximate; không giả định cả hai luôn được granted.

### 8.4. Tình huống denied/rationale

| Tình huống | Trạng thái UI phù hợp |
|---|---|
| Chưa xin quyền, user không bấm gắn location | Không popup; note vẫn lưu |
| User bấm, hệ thống cho COARSE | Tiếp tục lấy fix gần đúng |
| User chỉ cho approximate khi app đề nghị precise | Chấp nhận nếu đủ nhu cầu, hoặc giải thích trước yêu cầu precise tùy chọn |
| User từ chối permission | “Bạn có thể nhập tên địa điểm hoặc bỏ qua” |
| User chọn “Chỉ lần này” (One-time permission) | Dùng khi đang được cấp, recheck lần sau |
| Quyền bị thu hồi khi app background | Dừng thao tác và hiển thị fallback |
| `shouldShowRequestPermissionRationale()==false` | **Không** tự kết luận vĩnh viễn bị từ chối |
| Người dùng tắt Location trong Settings | Gợi ý bật lại khi họ muốn, không ép |
| Device không hỗ trợ location | Nhập thủ công hoặc bỏ qua, không yêu cầu quyền vô ích |

**Không** xin background location (`ACCESS_BACKGROUND_LOCATION`) cho thao tác “gắn vị trí hiện tại” lúc người học đang soạn note. Không tự thu thập vị trí khi app mở chỉ để tăng chất lượng metadata.

---

## 9. Kiểm tra location services và kết quả thực tế

### 9.1. Location services không phải permission

Trên API 28+, `LocationManager.isLocationEnabled` cho biết công tắc vị trí của hệ thống đang bật hay không. Với API thấp hơn, có thể kiểm tra provider được bật.

~~~kotlin
import android.content.Context
import android.location.LocationManager
import android.os.Build

fun areLocationServicesEnabled(
    context: Context
): Boolean {
    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager

    return if (Build.VERSION.SDK_INT >= 28) {
        manager.isLocationEnabled
    } else {
        manager.isProviderEnabled(
            LocationManager.GPS_PROVIDER
        ) || manager.isProviderEnabled(
            LocationManager.NETWORK_PROVIDER
        )
    }
}
~~~

Đọc `isLocationEnabled==true` **không bảo đảm** vị trí có thể lấy ngay. GPS có thể ở trong nhà; network có thể không có kết nối; provider bị vô hiệu; quyền không đủ. App cần timeout và xử lý `null`. Nếu Settings tắt, thay vì tự bật, hiển thị lựa chọn:

~~~text
Không thể dùng vị trí thiết bị lúc này.

[Bật vị trí trong Cài đặt]  [Nhập tên địa điểm]  [Bỏ qua]
~~~

**Không** đưa user tới Settings nếu họ không chủ động muốn gắn vị trí; một ghi chú chỉ gõ chữ không cần location.

### 9.2. Kết quả có ý nghĩa hơn Boolean “đã có GPS”

~~~kotlin
sealed interface PlaceLookupResult {
    data class Found(
        val place: OptionalNotePlace
    ) : PlaceLookupResult

    data object NoPermission : PlaceLookupResult
    data object LocationDisabled : PlaceLookupResult
    data object ProviderUnavailable : PlaceLookupResult
    data object NoRecentFix : PlaceLookupResult

    data class TemporaryFailure(
        val reasonCode: String
    ) : PlaceLookupResult
}
~~~

Tách các trạng thái giúp ViewModel hiện thông điệp đúng. Ví dụ `NoRecentFix` là “máy chưa đo được trong khoảng thời gian phù hợp”, không chứng minh thiếu GPS; không hiển thị “thiết bị không hỗ trợ” khi nó chỉ đang ở trong nhà.

### 9.3. Một vị trí usable cần cả tọa độ, thời điểm, accuracy

~~~kotlin
import android.location.Location
import android.os.SystemClock

fun isUsableLocation(
    location: Location,
    maxAgeMillis: Long = 120_000L,
    maxAccuracyMeters: Float = 5_000f
): Boolean {
    val lat = location.latitude
    val lon = location.longitude

    if (
        !lat.isFinite() || !lon.isFinite() ||
        lat !in -90.0..90.0 ||
        lon !in -180.0..180.0
    ) {
        return false
    }

    if (!location.hasAccuracy()) return false
    if (location.accuracy > maxAccuracyMeters) {
        return false
    }

    val nowElapsedNanos =
        SystemClock.elapsedRealtimeNanos()

    val fixElapsedNanos =
        location.elapsedRealtimeNanos

    val ageMillis =
        (nowElapsedNanos - fixElapsedNanos) /
            1_000_000L

    return ageMillis in 0..maxAgeMillis
}
~~~

Các con số `120 giây` và `5.000 m` là **giới hạn ví dụ**, không phải chuẩn Android:

- Với ứng dụng hỏi “bạn đang ở đâu?”, fix 2 giờ trước không được coi là vị trí hiện tại.
- Với coarse permission, accuracy có thể khá thô, nhất là trong điều kiện mạng kém. Nếu quá thô, hiển thị “Không đủ chính xác” và cho nhập tên địa điểm; không cứ thử lấy precise khi user không cho.
- Dùng `elapsedRealtimeNanos` để so tuổi fix **trong cùng lần khởi động**, tránh lệch đồng hồ hệ thống. Nếu giá trị bất thường, từ chối.
- Nếu muốn gắn vị trí chính xác theo bài toán khác, phải thảo luận riêng quyền riêng tư và policy độ chính xác.

### 9.4. Không tự chuyển tọa độ thành địa chỉ mà chưa cân nhắc

Geocoding/reverse geocoding có thể phụ thuộc provider, network, backend và điều khoản bảo mật. Vì bài này chỉ cần **gắn vị trí tùy chọn**, một tọa độ có thể được hiển thị dạng `"Vị trí gần đúng"` hoặc người dùng nhập `placeLabel`. Không tự gửi tọa độ sang dịch vụ geocoding bên thứ ba khi chưa rõ consent/chính sách dữ liệu.

### 9.5. Không sử dụng location trong mọi lifecycle callback

Sai:

~~~kotlin
// SAI: app khởi động / Compose recompose là tự lấy vị trí.
LaunchedEffect(Unit) {
    locationRepository.readCurrentLocation()
}
~~~

Đúng: hành động người dùng → kiểm tra quyền/dịch vụ → thử một fix với timeout → cập nhật draft, **không tự retry vô hạn** khi thất bại.

---

## 10. Nguồn vị trí: Google fused nếu có, nhưng không phụ thuộc tuyệt đối

### 10.1. Fused Location Provider là lựa chọn có điều kiện

Trong nhiều thiết bị có Google Play services, `FusedLocationProviderClient` giúp yêu cầu vị trí hiện tại với chính sách tiết kiệm pin. Nhưng một số máy AOSP, thiết bị doanh nghiệp hoặc emulator không có Google Play services; app không được làm crash màn hình ghi chú vì thiếu dịch vụ này.

**Flow:**

~~~mermaid
flowchart TD
    User[User chọn gắn vị trí] --> Perm{Có foreground permission?}
    Perm -->|Không| Manual[Nhập địa điểm thủ công / bỏ qua]
    Perm -->|Có| Switch{Location services bật?}
    Switch -->|Không| Manual
    Switch -->|Có| Service{Google Play services sẵn sàng?}
    Service -->|Có| Fused[Thử fused current location với timeout]
    Service -->|Không| Framework[Tuỳ chọn dùng LocationManager framework]
    Fused --> Fix{Location đủ mới/độ chính xác?}
    Framework --> Fix
    Fix -->|Có| Attach[Gắn tọa độ vào draft]
    Fix -->|Không| Manual
    Attach --> Save[Lưu ghi chú qua Room]
    Manual --> Save
~~~

Không cần bổ sung dependency Google Play services chỉ để ghi text note; nếu muốn dùng fused, hãy giới hạn nó trong adapter riêng, bao quanh bằng kiểm tra service và exception handling. **Không** catch lỗi toàn bộ app rồi hiện màn hình trống.

### 10.2. Một adapter fused dùng suspend/timeout

Đoạn minh họa dưới đây yêu cầu dependencies `play-services-location` và `kotlinx-coroutines-play-services`, cùng foreground location permission đã cấp. Tên package/class có thể khác theo phiên bản thư viện mà dự án thực tế chốt.

~~~kotlin
import android.Manifest
import android.annotation.SuppressLint
import android.content.Context
import android.content.pm.PackageManager
import android.os.SystemClock
import androidx.core.content.ContextCompat
import com.google.android.gms.common.ConnectionResult
import com.google.android.gms.common.GoogleApiAvailability
import com.google.android.gms.location.CurrentLocationRequest
import com.google.android.gms.location.LocationServices
import com.google.android.gms.location.Priority
import com.google.android.gms.tasks.CancellationTokenSource
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.tasks.await
import kotlinx.coroutines.withTimeout
import java.io.IOException

class FusedPlaceSource(
    private val context: Context
) {
    @SuppressLint("MissingPermission")
    suspend fun getOnce(): PlaceLookupResult {
        if (!readForegroundLocationPermission(
                context
            ).anyForegroundLocationGranted
        ) {
            return PlaceLookupResult.NoPermission
        }

        if (!areLocationServicesEnabled(context)) {
            return PlaceLookupResult.LocationDisabled
        }

        val available =
            GoogleApiAvailability.getInstance()
                .isGooglePlayServicesAvailable(context)

        if (available != ConnectionResult.SUCCESS) {
            return PlaceLookupResult.ProviderUnavailable
        }

        val client = LocationServices
            .getFusedLocationProviderClient(context)

        val tokenSource = CancellationTokenSource()

        return try {
            val request = CurrentLocationRequest.Builder()
                .setPriority(
                    Priority.PRIORITY_BALANCED_POWER_ACCURACY
                )
                .setMaxUpdateAgeMillis(0L)
                .setDurationMillis(8_000L)
                .build()

            val fix = withTimeout(10_000L) {
                client.getCurrentLocation(
                    request,
                    tokenSource.token
                ).await()
            }

            if (fix == null || !isUsableLocation(fix)) {
                PlaceLookupResult.NoRecentFix
            } else {
                PlaceLookupResult.Found(
                    OptionalNotePlace(
                        label = null,
                        latitude = fix.latitude,
                        longitude = fix.longitude,
                        source = NotePlaceSource.DEVICE_LOCATION,
                        accuracyMeters = fix.accuracy,
                        observedAtMillis = fix.time
                    )
                )
            }
        } catch (timeout: TimeoutCancellationException) {
            PlaceLookupResult.NoRecentFix
        } catch (security: SecurityException) {
            PlaceLookupResult.NoPermission
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            // Status của Play services/network có thể đổi
            // giữa bước kiểm tra và request.
            PlaceLookupResult.TemporaryFailure(
                "LOCATION_PROVIDER_ERROR"
            )
        } finally {
            tokenSource.cancel()
        }
    }
}
~~~

**Đọc kỹ:**

- `FusedPlaceSource` chỉ được gọi sau **hành động user**.
- Runtime permission và Location settings được kiểm tra trước; vẫn bắt `SecurityException` vì permission có thể bị thu hồi giữa check và API.
- Kiểm tra Google Play services chỉ là preflight, không có nghĩa lời gọi sau chắc chắn thành công.
- `setPriority(Priority.PRIORITY_BALANCED_POWER_ACCURACY)` ưu tiên mức tiêu thụ phù hợp nhu cầu gắn địa điểm, không đòi vị trí chính xác đến từng mét.
- `setMaxUpdateAgeMillis(0L)` thể hiện mong muốn một fix mới, nhưng API có thể không trả kết quả; ứng dụng phải chấp nhận `null`/timeout.
- `withTimeout(10_000L)` giới hạn thời gian chờ coroutine. `tokenSource.cancel()` giúp báo hủy cho service; các lớp provider vẫn có chính sách thực thi riêng, không hứa nguồn vị trí hủy tức thì trong mọi trường hợp.
- `Location.time` được dùng như metadata thời gian đo. Tuổi fix được đánh giá bằng clock monotonic trước khi ghi.
- `ProviderUnavailable`/`NoRecentFix` không dẫn tới xóa note hay block Save.
- Ứng dụng không có Google services có thể **thử nguồn framework** nếu hỗ trợ và cần, hoặc dùng **nhập thủ công**; không ép cài Play services.
- Với `ACCESS_COARSE_LOCATION`, kết quả thường **gần đúng**; hiển thị cho người dùng bản chất này, không hứa chính xác tuyệt đối.

### 10.3. Nếu không dùng Google Play services

Android framework có `LocationManager`. Từ API 30, có API `getCurrentLocation(provider, cancellationSignal, executor, consumer)` với permission phù hợp. Với API thấp hơn, có cơ chế request update/single update tùy version; lựa chọn phải có lifecycle và cancellation rõ. **Không giả định GPS provider tồn tại** khi chọn provider.

Phác thảo adapter framework:

~~~kotlin
import android.content.Context
import android.location.LocationManager

fun availableEnabledProviders(
    context: Context
): List<String> {
    val manager = context.getSystemService(
        Context.LOCATION_SERVICE
    ) as LocationManager

    // Chỉ trả tên provider đang bật.
    // Không bảo đảm provider có fix hoặc user đã cấp quyền.
    return manager.getProviders(true)
}
~~~

Khi danh sách rỗng, hoặc không có provider được hỗ trợ/permission thiếu, **kết thúc nhanh với `ProviderUnavailable`/`LocationDisabled`** và cho nhập địa điểm thủ công. Nếu triển khai framework API `getCurrentLocation`, phải sử dụng executor/cancellation, timeout và kiểm tra permission, accuracy, freshness như fused adapter.

**Không cần triển khai mọi provider chỉ để đạt yêu cầu bài học**: tính năng cốt lõi lưu note phải chạy được kể cả khi cả fused và framework location đều không dùng được.

---

## 11. Thiết kế dữ liệu Room: ảnh và vị trí phải là nullable enhancement

### 11.1. Đừng viết schema yêu cầu dữ liệu phần cứng

Sai:

~~~kotlin
// SAI về hợp đồng nghiệp vụ của Sổ tay:
data class RequiredDeviceNote(
    val title: String,
    val body: String,
    val cameraPhoto: File,
    val latitude: Double,
    val longitude: Double
)
~~~

Schema này khiến `Save Note` bất khả thi nếu ảnh hoặc location bị thiếu, dù người học đã nhập nội dung hợp lệ. Thay vào đó, lưu **core note độc lập**:

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "notes",
    primaryKeys = ["accountId", "noteId"]
)
data class NoteEntity(
    val accountId: String,
    val noteId: String,
    val title: String,
    val body: String,
    val attachmentId: String?,
    val placeLabel: String?,
    val latitude: Double?,
    val longitude: Double?,
    val placeSource: String?,
    val updatedAtMillis: Long,
    val localRevision: Long
)
~~~

Từ code này, một ghi chú vẫn hợp lệ với:

~~~text
accountId = A
noteId = note-42
title = "Ôn Kotlin"
body = "Ghi chú về coroutine"
attachmentId = null
placeLabel = null
latitude = null
longitude = null
placeSource = null
localRevision = 1
~~~

Không nên dùng `""` hoặc `0.0` làm “không có ảnh/vị trí”, bởi chúng có nghĩa khác với null.

### 11.2. DAO và truy vấn theo tài khoản

~~~kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        """
        SELECT * FROM notes
        WHERE accountId = :accountId
        ORDER BY updatedAtMillis DESC
        """
    )
    fun observeNotes(
        accountId: String
    ): Flow<List<NoteEntity>>
}
~~~

Với nhiều account, truy vấn luôn ràng buộc `accountId`; không lấy ghi chú của tài khoản A rồi hiển thị dưới B. Việc một callback camera/location đến muộn khi user đã chuyển account phải được xử lý ở repository bằng **accountId + session epoch** đã chụp từ hành động gốc.

### 11.3. Room outbox không phụ thuộc sensor

~~~kotlin
import androidx.room.Entity

@Entity(
    tableName = "sync_outbox",
    primaryKeys = ["accountId", "operationId"]
)
data class NoteOutboxEntity(
    val accountId: String,
    val operationId: String,
    val noteId: String,
    val revision: Long,
    val operationType: String,
    val createdAtMillis: Long
)
~~~

Khi user tạo text-only note và không có mạng, Room transaction có thể lưu cả `NoteEntity` và `NoteOutboxEntity`. Không cần chụp ảnh hoặc tìm location trước khi transaction commit. Worker chỉ đồng bộ metadata/attachment được xác nhận, không khởi tạo thao tác với camera/GPS trên nền.

### 11.4. Repository lưu local trước rồi mới lập lịch

~~~kotlin
import androidx.room.withTransaction
import java.util.UUID

data class ExpectedSessionScope(
    val accountId: String,
    val epoch: Long
)

interface SessionScopeProvider {
    suspend fun isCurrent(
        expected: ExpectedSessionScope
    ): Boolean
}

interface NoteSyncScheduler {
    fun enqueueForAccount(accountId: String)
}

// AppDatabase là RoomDatabase của dự án,
// expose noteDao(), outboxDao().
// Đây là ví dụ kiến trúc, không phải tệp compile độc lập.
class NoteEditorRepository(
    private val database: AppDatabase,
    private val sessionScopes: SessionScopeProvider,
    private val scheduler: NoteSyncScheduler
) {
    suspend fun saveNote(
        expectedSession: ExpectedSessionScope,
        noteId: String,
        title: String,
        body: String,
        attachmentId: String?,
        place: OptionalNotePlace?
    ): Boolean {
        val cleanTitle = title.trim()
        if (cleanTitle.isBlank()) return false

        // Bắt buộc kiểm tra session cả tại thời điểm
        // người dùng bấm Save. Với account switching race
        // mạnh, phải fence tiếp tại chính transaction/DAO.
        if (!sessionScopes.isCurrent(expectedSession)) {
            return false
        }

        val now = System.currentTimeMillis()
        val operationId = UUID.randomUUID().toString()

        database.withTransaction {
            // Production: đọc revision hiện hành và tăng
            // trong transaction, không hardcode 1 cho edit.
            database.noteDao().upsert(
                NoteEntity(
                    accountId = expectedSession.accountId,
                    noteId = noteId,
                    title = cleanTitle,
                    body = body,
                    attachmentId = attachmentId,
                    placeLabel = place?.label,
                    latitude = place?.latitude,
                    longitude = place?.longitude,
                    placeSource = place?.source?.name,
                    updatedAtMillis = now,
                    localRevision = 1L
                )
            )

            database.outboxDao().insert(
                NoteOutboxEntity(
                    accountId = expectedSession.accountId,
                    operationId = operationId,
                    noteId = noteId,
                    revision = 1L,
                    operationType = "UPSERT_NOTE",
                    createdAtMillis = now
                )
            )
        }

        // Không làm mất kết quả lưu Room chỉ vì
        // WorkManager enqueue không thành công.
        try {
            scheduler.enqueueForAccount(
                expectedSession.accountId
            )
        } catch (scheduleError: RuntimeException) {
            // Báo telemetry an toàn và startup re-arm.
            // Không throw kiểu như note chưa được lưu.
        }

        return true
    }
}
~~~

**Những điều ví dụ nhấn mạnh:**

- `attachmentId=null` và `place=null` hoàn toàn hợp lệ.
- Save chờ **Room transaction**, không chờ hardware. Hỏng camera/location không làm mất text.
- Outbox được ghi **trong cùng transaction** để phục hồi công việc sync sau crash.
- `scheduler.enqueueForAccount` là best-effort. Khi enqueue lỗi sau commit, cần quét outbox và **re-arm** ở lần app/Worker initialization phù hợp.
- `localRevision = 1L` chỉ minh họa **tạo note mới**; khi sửa note phải lấy revision trước đó và tăng nguyên tử để ngăn stale update.
- `SessionScopeProvider.isCurrent` kiểm tra trước transaction chưa đủ để chống race logout/login xảy ra **trong** transaction dài. Production cần cơ chế account epoch fencing tại điểm commit hoặc quy tắc bảo toàn ghi chú theo scope; không được ghi response của account A dưới B.
- Database `AppDatabase` và `outboxDao().insert` là những interface dự án cần cung cấp; ví dụ không phải lớp chạy độc lập nếu chưa khai báo RoomDatabase/DAO.
- Không catch lỗi Room rồi báo “đã lưu”: **chỉ sau Room commit** mới được hiển thị thành công.

### 11.5. Bản nháp text-only có thể đồng bộ trước khi thêm metadata

Ví dụ người học đang offline:

~~~text
10:00  Tạo ghi chú text-only -> Room commit + outbox op-1
10:05  Thử chụp ảnh, máy không có camera -> không thay đổi note
10:07  Nhập địa điểm "Thư viện" -> Room cập nhật revision 2 + op-2
10:30  Có Wi-Fi -> WorkManager gửi dữ liệu theo thứ tự/revision
~~~

Không cần đợi camera/định vị mới cho phép op-1. Với nhiều thao tác offline, server/backend cần xử lý idempotency và revision của outbox. Worker không tự gọi camera hay location để “điền” những trường còn thiếu.

---

## 12. ViewModel và Compose: hiển thị fallback nhưng không khóa lưu

### 12.1. State của tính năng cốt lõi và enrichment là hai trục

~~~kotlin
sealed interface EnrichmentUiState {
    data object Idle : EnrichmentUiState
    data object Working : EnrichmentUiState

    data class Available(
        val label: String
    ) : EnrichmentUiState

    data class NotAvailable(
        val message: String
    ) : EnrichmentUiState
}

data class NoteEditorUiState(
    val title: String = "",
    val body: String = "",
    val photo: EnrichmentUiState =
        EnrichmentUiState.Idle,
    val location: EnrichmentUiState =
        EnrichmentUiState.Idle,
    val placeLabel: String = "",
    val saving: Boolean = false,
    val saveError: String? = null
) {
    val canSaveText: Boolean
        get() = title.trim().isNotEmpty() && !saving
}
~~~

Một lỗi `photo = NotAvailable` **không làm `canSaveText=false`**. Tương tự lỗi location không khiến ghi chú đã gõ biến mất.

### 12.2. ViewModel điều phối các lựa chọn

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class NoteEditorViewModel(
    private val repository: NoteEditorRepository,
    private val scopeProvider: SessionScopeProvider
) : ViewModel() {

    private val _state = MutableStateFlow(
        NoteEditorUiState()
    )
    val state: StateFlow<NoteEditorUiState> =
        _state.asStateFlow()

    fun updateTitle(newTitle: String) {
        _state.update { it.copy(title = newTitle) }
    }

    fun updateBody(newBody: String) {
        _state.update { it.copy(body = newBody) }
    }

    fun onCameraUnavailable() {
        _state.update {
            it.copy(
                photo = EnrichmentUiState.NotAvailable(
                    "Không thể chụp lúc này. " +
                        "Bạn vẫn có thể chọn ảnh có sẵn " +
                        "hoặc lưu ghi chú không ảnh."
                )
            )
        }
    }

    fun onLocationUnavailable() {
        _state.update {
            it.copy(
                location = EnrichmentUiState.NotAvailable(
                    "Chưa thể lấy vị trí. " +
                        "Hãy nhập tên địa điểm hoặc bỏ qua."
                )
            )
        }
    }

    fun updateManualPlace(label: String) {
        _state.update {
            it.copy(
                placeLabel = label,
                location = EnrichmentUiState.Idle
            )
        }
    }

    // Ví dụ nhận event Save; thực tế cần expectedSession,
    // noteId, attachmentId, location snapshot do route cung cấp.
    fun save(
        expectedSession: ExpectedSessionScope,
        noteId: String
    ) {
        val snapshot = state.value
        if (!snapshot.canSaveText) return

        _state.update {
            it.copy(saving = true, saveError = null)
        }

        viewModelScope.launch {
            try {
                val manualPlace =
                    snapshot.placeLabel.trim()
                        .takeIf { it.isNotEmpty() }
                        ?.let {
                            OptionalNotePlace(
                                label = it,
                                latitude = null,
                                longitude = null,
                                source =
                                    NotePlaceSource.MANUAL_LABEL
                            )
                        }

                val saved = repository.saveNote(
                    expectedSession = expectedSession,
                    noteId = noteId,
                    title = snapshot.title,
                    body = snapshot.body,
                    attachmentId = null,
                    place = manualPlace
                )

                _state.update {
                    it.copy(
                        saving = false,
                        saveError = if (saved) null
                            else "Phiên đã thay đổi hoặc tiêu đề trống"
                    )
                }
                // Production: phát event Saved để route navigate.
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _state.update {
                    it.copy(
                        saving = false,
                        saveError =
                            "Không thể lưu ghi chú trên máy"
                    )
                }
            }
        }
    }
}
~~~

**Mục đích của ví dụ:** minh họa rõ đường **text-only save**; khi triển khai ảnh và tọa độ, thay `attachmentId=null`/`place=manualPlace` bằng **metadata đã được người dùng xác nhận và validator chấp nhận**. Không mặc định file pending hay vị trí lookup mới bắt đầu là đã hợp lệ.

**Những điểm production cần hoàn thiện:** giữ chính sách không swallow `CancellationException` (như code), quản lý pending capture/URI, giữ state qua process death, fence session tại transaction và phát one-shot event khi save thành công. Đây là trách nhiệm kiến trúc, không phải lý do chặn note khi thiếu hardware.

### 12.3. Compose màn hình editor cho thiết bị không sensor

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun CoreNoteEditor(
    state: NoteEditorUiState,
    cameraHintAvailable: Boolean,
    onTitleChange: (String) -> Unit,
    onBodyChange: (String) -> Unit,
    onCaptureClick: () -> Unit,
    onPickPhotoClick: () -> Unit,
    onUseCurrentLocation: () -> Unit,
    onManualPlaceClick: () -> Unit,
    onPlaceTextChange: (String) -> Unit,
    onSaveClick: () -> Unit
) {
    Column {
        OutlinedTextField(
            value = state.title,
            onValueChange = onTitleChange,
            label = { Text("Tiêu đề ghi chú") }
        )

        OutlinedTextField(
            value = state.body,
            onValueChange = onBodyChange,
            label = { Text("Nội dung") }
        )

        Spacer(Modifier.height(12.dp))
        Text("Ảnh đính kèm (tùy chọn)")

        if (cameraHintAvailable) {
            OutlinedButton(onClick = onCaptureClick) {
                Text("Chụp ảnh")
            }
        } else {
            Text(
                "Thiết bị không khai báo camera. " +
                    "Bạn vẫn có thể chọn ảnh có sẵn."
            )
        }

        OutlinedButton(onClick = onPickPhotoClick) {
            Text("Chọn ảnh trên máy")
        }

        if (state.photo is EnrichmentUiState.NotAvailable) {
            Text(state.photo.message)
        }

        Spacer(Modifier.height(12.dp))
        Text("Địa điểm học (tùy chọn)")

        OutlinedButton(onClick = onUseCurrentLocation) {
            Text("Gắn vị trí hiện tại")
        }

        OutlinedButton(onClick = onManualPlaceClick) {
            Text("Nhập địa điểm thủ công")
        }

        OutlinedTextField(
            value = state.placeLabel,
            onValueChange = onPlaceTextChange,
            label = { Text("Tên địa điểm (nếu có)") }
        )

        if (
            state.location is
                EnrichmentUiState.NotAvailable
        ) {
            Text(state.location.message)
        }

        Spacer(Modifier.height(12.dp))
        Button(
            onClick = onSaveClick,
            enabled = state.canSaveText
        ) {
            Text(
                if (state.saving) "Đang lưu..."
                else "Lưu ghi chú"
            )
        }

        state.saveError?.let { Text(it) }
    }
}
~~~

**Đọc UI theo nghĩa nghiệp vụ:**

- Không camera → nút Chụp có thể ẩn, nhưng chọn ảnh và lưu note vẫn hiện.
- Không location → nút hiện tại có thể dẫn tới fallback, nhập label và Save vẫn hoạt động.
- `canSaveText` chỉ phụ thuộc title/saving, **không** phụ thuộc `cameraHintAvailable`, photo hoặc location.
- `onManualPlaceClick` là callback riêng để mở focus/field phù hợp; không phải nút giả không thực hiện việc gì.
- Các nút có text label hữu ích cho TalkBack; phần hoàn thiện nên hỗ trợ font scale, field focus, error semantics và màn hình lớn.
- Không triển khai lời gọi camera/location trong body Composable hay trên mỗi lần recomposition; callbacks do route/ViewModel/Activity Result điều phối.

### 12.4. Khi tùy chọn thất bại, giữ nội dung đang soạn

~~~text
UiState trước:
  title = "Ôn Compose"
  body = "State hoisting..."
  camera = Working

Camera launch fails:
  title/body GIỮ NGUYÊN
  camera = NotAvailable("Chọn ảnh có sẵn...")
  canSaveText = true

Location timeout:
  title/body GIỮ NGUYÊN
  location = NotAvailable("Nhập địa điểm...")
  canSaveText = true
~~~

Đừng gọi `navigateBack()` hoặc reset `NoteEditorUiState()` chỉ vì camera/location task lỗi. Đây là tiêu chí UX trực tiếp có thể kiểm tra tự động.

---

## 13. Sync với WorkManager: sensor không phải dependency của đồng bộ

### 13.1. WorkManager chỉ xử lý dữ liệu đã được lưu

~~~mermaid
flowchart LR
    Note[Text note] --> Local[(Room)]
    Optional[Ảnh/vị trí đã xác nhận] -.-> Local
    Local --> Outbox[(Outbox)]
    Outbox --> Worker[CoroutineWorker]
    Worker --> Check{Mạng + session hợp lệ?}
    Check -->|Không| Retry[Giữ outbox, backoff]
    Check -->|Có| Api[Remote API]
    Api --> Ack[ACK theo operationId/revision]
~~~

Worker không được tự mở camera, tự xin vị trí hoặc tự kích permission dialog để “điền thông tin thiếu” cho một note. Với text-only note, payload sync có thể **không có field ảnh và tọa độ**; backend contract phải cho phép nullable/omitted optional fields.

### 13.2. Phân biệt thiếu mạng và thiếu sensor

| Điều kiện | Camera/location | Sync |
|---|---|---|
| Không camera, có mạng | Chọn ảnh có sẵn/không ảnh | Gửi text note bình thường |
| Không GPS, có mạng | Nhập label/không vị trí | Gửi note bình thường |
| Không camera và không GPS, offline | Không enrichment bắt buộc | Room giữ note/outbox; WorkManager chờ mạng |
| Camera có nhưng người dùng từ chối | Không capture | Sync text bình thường |
| Location denied | Không lấy tọa độ | Sync text/manual label bình thường |
| File attachment chưa confirm | Không gửi | Sync phần note theo contract hoặc chờ riêng attachment stage |
| Đổi account A→B khi Worker đang chạy | Sensor không liên quan | Không dùng session B cho outbox A |

**Không** gắn network connectivity và permission checks làm điều kiện của nút `Save Note`. Local save thành công có thể hiển thị “Đã lưu trên thiết bị, sẽ đồng bộ khi có mạng”.

### 13.3. Cơ chế retry hợp lệ

WorkManager có thể áp constraints như `NetworkType.CONNECTED` cho công việc đồng bộ. Nếu mạng lỗi hoặc API tạm không khả dụng, giữ outbox và retry/backoff theo chính sách.

Ngược lại, **không có camera/location** là trạng thái bình thường, không phải lỗi tạm buộc Worker `Result.retry()`. Không enqueue hàng nghìn job “chờ GPS” trong khi user chưa yêu cầu vị trí.

### 13.4. Attachments cần quản lý file đã sở hữu

Photo Picker URI hoặc camera content URI tạm có vòng đời cấp quyền riêng. Trước khi Worker upload ảnh về sau:

1. Kiểm tra người dùng đã xác nhận file.
2. Copy/move vào app-private managed storage.
3. Room lưu `attachmentId` và metadata cần thiết (byte size, type, account).
4. Worker tải file theo record managed, không dùng raw URI bên ngoài.
5. Nếu file bị xóa hoặc không còn khớp metadata, báo lỗi file, **không coi note text đã mất**.
6. Logout/account switch phải fence scope, không tải ảnh A bằng token B.

---

## 14. An toàn dữ liệu và quyền riêng tư khi fallback

### 14.1. Quyền chỉ phục vụ hành động cụ thể

- Người dùng gõ note: không cần permission CAMERA, COARSE, FINE.
- Người dùng chọn ảnh có sẵn: dùng Photo Picker/SAF; không xin quyền đọc toàn bộ thư viện nếu contract đã cung cấp URI access.
- Người dùng chọn chụp qua external camera app: không xin CAMERA nếu app không dùng camera trực tiếp.
- Người dùng dùng embedded CameraX: mới cần CAMERA runtime khi sử dụng.
- Người dùng muốn gắn vị trí: xin foreground COARSE theo nhu cầu; nếu cần precise, giải thích và hỗ trợ approximate.
- Người dùng chỉ nhập tên địa điểm: **không xin location permission**.

Nguyên tắc giảm quyền giúp ứng dụng hoạt động trên nhiều thiết bị, giảm rủi ro bảo mật và tránh xin thông tin nhạy cảm khi không cần thiết.

### 14.2. Dữ liệu vị trí có thể nhạy cảm dù dùng coarse

Vị trí học thường phản ánh nhà, trường, nơi làm việc hoặc thói quen. Vì vậy:

1. Không tự truy cập location trong background cho một thao tác note.
2. Hiển thị vị trí người dùng sắp gắn trước khi lưu và có nút **Xóa vị trí**.
3. Không tự upload tọa độ khi người dùng chỉ muốn lưu text.
4. Khi đã gắn tọa độ, đảm bảo Room/backend thuộc đúng tài khoản và có chính sách retention.
5. Không log latitude/longitude hay placeLabel vào telemetry theo mặc định.
6. Khi user xóa vị trí khỏi note, sync outbox phải phản ánh việc xóa.
7. Nếu người dùng chỉ cho approximate, UI không hiển thị giả độ chính xác quá cao.

### 14.3. Camera/ảnh có dữ liệu EXIF

Ảnh chụp hoặc ảnh được chọn có thể chứa timestamp, model thiết bị và EXIF location (nếu nguồn đã có). Nếu sản phẩm không cần metadata này, cân nhắc loại bỏ khi xử lý/công bố ảnh. Không tự thêm tọa độ vào EXIF chỉ vì app có location permission. Đối với ảnh người dùng chọn, việc đọc file không hàm ý đồng ý tiết lộ metadata cho người khác.

### 14.4. Đừng xem nhánh fallback như lỗi của người dùng

Tránh:

~~~text
"Thiết bị bạn không đáp ứng yêu cầu. Không thể dùng Sổ tay."
"Bạn phải cấp vị trí chính xác để lưu note."
"Từ chối Camera? Hãy bật quyền để tiếp tục."
~~~

Nên dùng:

~~~text
"Chưa thể mở camera. Bạn có thể chọn ảnh có sẵn."
"Chưa thể xác định vị trí. Nhập địa điểm hoặc bỏ qua."
"Ghi chú đã được lưu trên thiết bị, không có ảnh/vị trí."
~~~

Câu chữ mô tả **khả năng hiện tại**, không quy trách nhiệm người dùng khi không có hardware hoặc họ chủ động từ chối chia sẻ dữ liệu.

---

## 15. Kiểm thử kiến trúc: không có hardware vẫn lưu ghi chú

### 15.1. Viết một hàm thuần để định nghĩa điều kiện lưu

Bộ test đầu tiên không cần emulator: **quy tắc nghiệp vụ** không phụ thuộc phần cứng.

~~~kotlin
fun canSaveCoreNote(
    title: String,
    saving: Boolean,
    cameraResult: OptionalActionResult<*>?,
    locationResult: OptionalActionResult<*>?
): Boolean {
    // Các trạng thái enrichment KHÔNG là điều kiện
    // của một ghi chú text-only.
    return title.trim().isNotEmpty() && !saving
}
~~~

Các tham số `cameraResult`/`locationResult` được đưa vào để cho thấy **cố ý không sử dụng chúng** làm điều kiện lưu. Trong project thật, có thể đơn giản chỉ nhận `title` và `saving`. Sự độc lập này phải được test để ngăn một refactor vô tình thêm yêu cầu bắt buộc camera/GPS.

### 15.2. JUnit: thiếu cả camera và location vẫn cho Save

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class CoreNoteFallbackTest {

    @Test
    fun noCameraAndNoLocation_stillAllowsTextSave() {
        val camera =
            OptionalActionResult.Unavailable
        val location =
            OptionalActionResult.NoUsableResult

        assertTrue(
            canSaveCoreNote(
                title = "Ôn Kotlin",
                saving = false,
                cameraResult = camera,
                locationResult = location
            )
        )
    }

    @Test
    fun locationPermissionDenied_doesNotBlockSave() {
        assertTrue(
            canSaveCoreNote(
                title = "Room và Flow",
                saving = false,
                cameraResult =
                    OptionalActionResult.UserCancelled,
                locationResult =
                    OptionalActionResult.PermissionMissing
            )
        )
    }

    @Test
    fun titleBlank_isStillRejected() {
        assertFalse(
            canSaveCoreNote(
                title = "   ",
                saving = false,
                cameraResult = OptionalActionResult.Unavailable,
                locationResult = OptionalActionResult.Unavailable
            )
        )
    }
}
~~~

**Ý nghĩa:** test thứ ba ngăn cách rõ “không yêu cầu camera/GPS” với “bỏ hết validation nghiệp vụ”. Note không có title hợp lệ vẫn phải có báo lỗi, nhưng note thiếu camera/location không bị từ chối.

### 15.3. Test domain không phụ thuộc API phần cứng bằng fake

Tạo một interface cố ý tách các phần phụ ra khỏi `save()`:

~~~kotlin
interface CameraEnhancementGateway {
    suspend fun captureOptionalPhoto():
        OptionalActionResult<String>
}

interface LocationEnhancementGateway {
    suspend fun currentOptionalPlace():
        OptionalActionResult<OptionalNotePlace>
}

interface CoreNoteSaver {
    suspend fun saveText(
        title: String,
        body: String
    ): Boolean
}

class TextOnlyNoteAction(
    private val coreSaver: CoreNoteSaver
) {
    suspend fun save(
        title: String,
        body: String
    ): Boolean = coreSaver.saveText(title, body)
}
~~~

Tách ra như vậy cho phép assert rằng đường `saveText()` **không hề gọi** `CameraEnhancementGateway` hoặc `LocationEnhancementGateway`. Nếu repository mới tự gọi sensor khi Save, test architectural boundary cần thất bại. Ví dụ test:

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TextOnlyNoteActionTest {
    @Test
    fun saveTextDoesNotNeedSensors() = runTest {
        var saveCalls = 0

        val saver = object : CoreNoteSaver {
            override suspend fun saveText(
                title: String,
                body: String
            ): Boolean {
                saveCalls++
                return title.isNotBlank()
            }
        }

        val action = TextOnlyNoteAction(saver)

        assertTrue(
            action.save(
                title = "Ghi nhớ ViewModel",
                body = "Phân biệt state và event"
            )
        )
        assertEquals(1, saveCalls)
    }
}
~~~

Test này chứng minh orchestration của chức năng cốt lõi, **không thay thế Room integration test**. Cần kết hợp test DAO/transaction và UI.

### 15.4. Test Location Result và quyền bị từ chối

Với `LocationEnhancementGateway` fake:

~~~text
Gateway returns PermissionMissing
    → ViewModel hiện "Nhập địa điểm hoặc bỏ qua".
    → Note draft title/body giữ nguyên.
    → Không có latitude=0.0 hoặc longitude=0.0.
    → Save vẫn gọi repository.saveNote(..., place=null).

Gateway returns NoUsableResult
    → Không tự request quyền lại.
    → Không retry vô hạn.
    → Cho phép label "Thư viện trường".

Gateway returns Success(latitude=...)
    → Validate bounds, freshness, accuracy.
    → Chỉ gắn nếu người dùng vẫn ở đúng draft/account.
~~~

Tách **permission denial** khỏi **no fix** vì lời giải thích và next action khác nhau. Cả hai đều không phá đường lưu ghi chú.

### 15.5. Test Camera Result

~~~text
Capture returns UserCancelled
    → Không gắn ảnh, không hiện lỗi nghiêm trọng.
    → Giữ title/body và Save enabled.

Capture launch throws ActivityNotFoundException
    → Hướng dẫn Photo Picker hoặc Save text-only.

Capture callback succeeded=true nhưng file 0 byte
    → Không gắn ảnh; xóa file pending.
    → Giữ nội dung text đang soạn.

Photo Picker returns null
    → Không gắn ảnh, Save vẫn enabled.

Photo Picker returns URI nhưng provider denies access
    → Thông báo import ảnh thất bại, không xóa note.

Photo Picker returns valid PNG 2 MiB, dimensions 4000x3000
    → Copy private, validate, preview trước confirm.
~~~

**Đừng chỉ kiểm tra `hasSystemFeature(FEATURE_CAMERA_ANY)`**: test thất bại lúc launch/callback/file validation mới tìm được lỗi trong đường fallback.

---

## 16. Kiểm thử trên emulator và thiết bị thật

### 16.1. Tạo môi trường không có camera

Một số Android Virtual Devices cho phép đặt camera front/back thành **None** hoặc dùng profile không khai camera. Với thiết bị thật không có camera, `PackageManager.FEATURE_CAMERA_ANY` thường là false.

Các bước thử:

1. Chọn emulator/profile không có camera phần cứng nếu công cụ hỗ trợ.
2. Cài app có manifest `required=false`; đảm bảo app **vẫn cài và mở được**.
3. Vào editor, nhập title/body.
4. Xác minh nút Chụp không chặn đường text; Photo Picker và Save vẫn dùng được.
5. Chọn ảnh có sẵn nếu môi trường có media hợp lệ.
6. Không chọn ảnh, bấm Lưu: Room phải có `attachmentId=null` và outbox entry.
7. Mở lại note và chỉnh sửa: không có lời gọi camera ở startup.

**Đừng giả lập “không có camera” chỉ bằng việc từ chối permission CAMERA**: đó là tình huống **có hardware nhưng app không có quyền**, khác kết quả `hasSystemFeature`.

### 16.2. Camera app không khả dụng nhưng camera hardware có

Test dùng fake launcher hoặc device policy/emulator làm Intent capture không được xử lý. Không cần gỡ ứng dụng hệ thống trên máy thật để tạo test nguy hiểm. Đo:

- `ActivityNotFoundException` hoặc kết quả lỗi được xử lý.
- Đường **Chọn ảnh trên máy** còn dùng được.
- Không tự mở vô hạn hộp thoại permission.
- Ghi chú không bị reset.
- File `capture_*.jpg` tạm được xóa nếu không dùng.

### 16.3. Device không GPS nhưng có network location

Một máy tính bảng không có `FEATURE_LOCATION_GPS` có thể vẫn nhận location qua provider khác. Test:

1. Xác nhận capability snapshot `declaresGpsLocation=false`.
2. Người dùng chủ động bấm Gắn vị trí, có foreground permission.
3. Nếu location services còn bật và provider trả fix có thể chấp nhận, cho gắn.
4. Nếu không có fix sau timeout, cho **Nhập địa điểm**, không báo “Thiết bị không có GPS nên phải thoát”.
5. Không yêu cầu FINE chỉ vì muốn bypass thiếu GPS.

### 16.4. AOSP emulator không có Google Play services

Nếu dùng emulator image không có Play services, `GoogleApiAvailability` có thể không trả `SUCCESS`. Kỳ vọng:

- Fused adapter trả `ProviderUnavailable` hoặc đường lỗi có kiểm soát.
- App vẫn có thể dùng LocationManager framework nếu được triển khai.
- Dù không có provider nào dùng được, nhập thủ công và Save text hoạt động.
- Không tự yêu cầu người học cài Google Play services để lưu note.
- Không crash vì class/method/service không có; đóng gói dependency và xử lý initialization phù hợp.

### 16.5. Tắt Location trong Settings

Khi user bấm gắn vị trí nhưng system Location đang Off:

- Giao diện hiển thị lý do/tuỳ chọn bật lại **nếu user muốn**.
- Không tự bật công tắc, không ghi tọa độ 0/0.
- Không có dialog permission liên tục mỗi lần Compose recompose.
- Người dùng nhập label thủ công hoặc bỏ qua, Save vẫn thành công.

### 16.6. Approximate và one-time permissions

Trên Android 12+ có luồng chọn vị trí gần đúng/chính xác. Trên Android mới, có thể có `Only this time`. Test:

- Chỉ `ACCESS_COARSE_LOCATION` granted → app có thể lấy vị trí gần đúng hoặc fallback nếu không có fix.
- Người dùng chỉ cấp one-time → khi lần sau hết quyền, app recheck, không dùng cache boolean stale.
- Permission thu hồi trong khi fused request đang chạy → bắt `SecurityException`, không reset editor.
- Không tự xin background location.
- Không block offline note khi user từ chối.

### 16.7. Không có mạng và không có sensor

Kịch bản quan trọng nhất của chương:

~~~text
Emulator không camera, location không khả dụng, Wi-Fi tắt.

User nhập:
  title = "Ôn coroutine"
  body = "Structured concurrency"
  photo = null
  location = null

Tap Save:
  Room transaction commit thành công
  Outbox tạo operationId độc nhất
  UI: "Đã lưu trên thiết bị"
  Không chờ camera/location/API server

Sau khi Wi-Fi bật:
  WorkManager gửi text note
  Không tự bật camera/location
  Server nhận payload optional fields null/omitted
~~~

Nếu test này fail chỉ vì thiết bị không camera/location, kiến trúc đang đặt dependency sai vào chức năng cốt lõi.

### 16.8. Lifecycle và state restoration

- Xoay màn hình giữa lúc chụp: pending URI/path được quản lý, không gọi camera lại nếu user chưa bấm lần nữa.
- Hệ thống kill process khi camera app đang mở: kiểm tra file/pending record sau restart; không tự gắn file rác.
- Photo Picker trả URI sau khi editor đổi draft: không gắn nhầm ảnh vào draft mới.
- Fused location trả fix sau logout A/login B: không gắn tọa độ A vào note B mà không có xác nhận.
- ViewModel state khôi phục từ SavedStateHandle/Room đúng phạm vi; không coi camera callback cũ là bằng chứng rằng user vẫn muốn thêm ảnh.
- Khi notification/Sync WorkManager kết thúc muộn, không làm mất bản nháp mới hơn.

### 16.9. Kiểm thử accessibility

- Khi không có camera, TalkBack phải nghe lời giải thích và có nút **Chọn ảnh**, **Lưu ghi chú**.
- Khi location tắt, thông báo không chỉ là màu đỏ; có text về nhập địa điểm/bỏ qua.
- Font scale lớn không làm mất nút Save.
- Các nút có vùng chạm phù hợp, focus không bị kẹt trong dialog bị lỗi.
- Status loading location có thể huỷ và không chặn cả editor.
- Một tính năng thiếu sensor không được khiến cả màn hình không thể dùng keyboard/switch access.

---

## 17. Ma trận nghiệm thu

| Mã | Tình huống | Kỳ vọng |
|---|---|---|
| PD-01 | Máy không camera, app có text editor | Save note vào Room |
| PD-02 | Máy không camera, có ảnh trong Photo Picker | Chọn ảnh độc lập camera |
| PD-03 | Máy không camera, Photo Picker trống | Save text-only |
| PD-04 | Có camera hardware nhưng không camera app | Fallback chọn ảnh |
| PD-05 | Camera app bị vô hiệu/camera busy | Không crash/reset draft |
| PD-06 | Camera user cancel | Dọn pending, text giữ nguyên |
| PD-07 | TakePicture true nhưng file rỗng | Reject ảnh, vẫn save note |
| PD-08 | Chọn ảnh URI không đọc được | Báo lỗi ảnh, không xóa note |
| PD-09 | Ảnh trên 10 MiB | Reject attachment, giữ text |
| PD-10 | Ảnh nhỏ trên disk nhưng pixel quá lớn | Reject attachment |
| PD-11 | GIF/PDF giả image/jpeg | Reject mismatch |
| PD-12 | Camera dùng CameraX, permission denied | Photo Picker/text fallback |
| PD-13 | External camera Intent không yêu cầu app CAMERA | Không có prompt camera vô cớ |
| PD-14 | Merged manifest có camera required | Sửa optional; test thiết bị không camera |
| PD-15 | Không GPS nhưng có network location | Có thể gắn fix nếu usable |
| PD-16 | Không GPS và không network provider | Manual label/không vị trí |
| PD-17 | Có GPS nhưng location services Off | Fallback, không tự bật Settings |
| PD-18 | Có location hardware, chưa permission | Request khi user chủ động |
| PD-19 | Permission bị từ chối | Không chặn Save |
| PD-20 | Chỉ COARSE granted | Chấp nhận approximate nếu đạt policy |
| PD-21 | User cấp one-time rồi quyền bị thu hồi | Recheck, không sử dụng quyền stale |
| PD-22 | Fused trả null | Manual/skip, không tọa độ 0/0 |
| PD-23 | Fused timeout 10 giây | Không block editor lâu vô hạn |
| PD-24 | Location fix 2 giờ cũ | Không ghi như “current” |
| PD-25 | Accuracy 10 km, policy tối đa 5 km | Manual/skip |
| PD-26 | AOSP emulator không Play services | Không crash; manual/framework fallback |
| PD-27 | Latitude/longitude ngoài miền hợp lệ | Reject invalid |
| PD-28 | Người dùng nhập placeLabel | Lưu label dù coordinate null |
| PD-29 | Không có camera/location và offline | Room + outbox vẫn commit |
| PD-30 | Sync worker chạy sau lưu text-only | Không phụ thuộc sensor |
| PD-31 | Chuyển account A→B khi callback ảnh đến | Không gắn ảnh A sang B |
| PD-32 | Chuyển account A→B khi location fix về | Không ghi tọa độ A sang B |
| PD-33 | Photo URI hết grant trước Worker | Worker dùng managed private file |
| PD-34 | Process chết giữa capture | Cleanup/reconcile pending |
| PD-35 | Process chết sau Room commit trước enqueue | Startup re-arm outbox |
| PD-36 | Người học không muốn dùng sensor | Không tự xin quyền |
| PD-37 | Place label chứa thông tin nhạy cảm | Không log/upload trước consent |
| PD-38 | Ảnh EXIF có vị trí | Policy riêng về metadata |
| PD-39 | Save Title blank | Vẫn validate core note đúng |
| PD-40 | Save title hợp lệ, optional failed | Luôn cho lưu core |
| PD-41 | Camera feature hint true nhưng launch fail | Fallback theo kết quả thực |
| PD-42 | App widget/notification chạy độc lập | Không gọi camera/location không cần thiết |
| PD-43 | Màn hình lớn/không có camera | Không có khoảng trống vô dụng chặn Save |
| PD-44 | TalkBack/font scale lớn, no sensor | Fallback controls truy cập được |
| PD-45 | Server nhận note thiếu optional fields | API contract nullable hoạt động |

**Tiêu chí PASS:** cả đường core và đường enrichment có kiểm thử riêng. Một bài test chỉ xác minh PackageManager có feature không đủ; phải kiểm thử **kết quả thực tế** và đảm bảo failure không làm mất dữ liệu.

---

## 18. Bài thực hành: Sổ tay trên bốn thiết bị khác nhau

### 18.1. Chính sách ứng dụng dùng trong bài tập

Ứng dụng Sổ tay có các quy tắc:

~~~text
Core note:
  - title.trim() phải khác rỗng.
  - body có thể là một đoạn văn bản.
  - attachment và location là optional.
  - Save = Room transaction + outbox entry.
  - Không đợi network/camera/location để commit.

Ảnh:
  - tối đa 10 MiB/ảnh.
  - cho phép JPEG hoặc PNG có decoder hợp lệ.
  - mỗi chiều tối đa 8.000 px;
    tổng tối đa 25.000.000 pixel.
  - phải copy vào app-private trước khi WorkManager dùng.

Vị trí:
  - có latitude và longitude cùng nhau, hoặc cả hai null.
  - location hiện tại tối đa 120 giây tuổi.
  - accuracy <= 5.000 m (giới hạn minh họa).
  - nếu không usable: nhập placeLabel hoặc bỏ qua.
  - chỉ thử khi user chủ động bấm "Gắn vị trí".
~~~

**Mỗi thiết bị dưới đây là một kịch bản độc lập.** Không cộng số note/outbox, số request, dung lượng hoặc số lần retry giữa các thiết bị.

### 18.2. Dữ kiện của thiết bị A: tablet không có camera và định vị

~~~text
Thiết bị A:
  Android tablet
  FEATURE_CAMERA_ANY = false
  FEATURE_LOCATION_GPS = false
  FEATURE_LOCATION_NETWORK = false
  Google Play services = không có
  Wi-Fi = tắt ở thời điểm lưu

Người học:
  title = "Ôn Jetpack Compose"
  body = "State hoisting và ViewModel"
  Đã thử mở camera nhưng app chuyển sang lựa chọn khác
  Photo Picker trả PNG hợp lệ:
    actual file size = 2 MiB
    dimensions = 1.600 × 1.200 px
  Không muốn dùng current location
  placeLabel tự nhập = "Thư viện"
  Nhấn Save khi offline

09:00: Room commit local.
09:10: Wi-Fi được bật lại.
~~~

### 18.3. Dữ kiện của thiết bị B: có sensor nhưng không dùng được

~~~text
Thiết bị B:
  FEATURE_CAMERA_ANY = true
  Ứng dụng camera xử lý TakePicture không có/không mở được
  FEATURE_LOCATION_GPS = true
  Location services của hệ thống = OFF
  Kết nối mạng = có

Người học:
  title = "Ôn Room"
  body = "Transaction và Flow"
  Chọn "Chụp ảnh" → launch thất bại
  Không chọn Photo Picker
  Chọn "Gắn vị trí hiện tại" → Location disabled
  Nhập thủ công "Phòng học nhóm"
  Nhấn Save
~~~

### 18.4. Dữ kiện của thiết bị C: không GPS nhưng có vị trí gần đúng

~~~text
Thiết bị C:
  FEATURE_CAMERA_ANY = false
  FEATURE_LOCATION_GPS = false
  FEATURE_LOCATION_NETWORK = true
  Location services = ON
  ACCESS_COARSE_LOCATION = GRANTED
  Google Play services = khả dụng trong giả định này

Người học:
  title = "Ôn Kotlin Flow"
  body = "combine và stateIn"
  Không muốn thêm ảnh
  Bấm "Gắn vị trí hiện tại"
  Provider trả:
    latitude = 10.78
    longitude = 106.69
    accuracy = 1.200 m
    tuổi fix = 15 giây
  Nhấn Save
~~~

### 18.5. Dữ kiện của thiết bị D: từ chối quyền và mất mạng

~~~text
Thiết bị D:
  Có camera nhưng người học không chọn ảnh
  Location services = ON
  User từ chối ACCESS_COARSE_LOCATION
  Không có mạng

Người học:
  title = "Ôn WorkManager"
  body = "Unique work và retry"
  Bấm gắn current location → permission denied
  Không nhập label
  Nhấn Save
  Process bị hủy sau khi Room commit nhưng trước enqueue.
~~~

### 18.6. Câu hỏi tự giải

1. Trong thiết bị A, app có được chặn `Save Note` chỉ vì không có camera/location/GMS không?
2. PNG của thiết bị A có vượt giới hạn 10 MiB hoặc 25 triệu pixel không? Tính số pixel.
3. Với thiết bị A, app có cần xin runtime `CAMERA` để dùng Photo Picker không? Có cần xin `ACCESS_COARSE_LOCATION` nếu người dùng chỉ gõ `"Thư viện"` không?
4. Ở 09:00, có thể hiển thị `"Đã lưu trên thiết bị"` dù Wi-Fi tắt không? Sau 09:10 WorkManager có chắc chạy tức thì không?
5. Thiết bị B có `FEATURE_CAMERA_ANY=true`; vì sao `TakePicture` vẫn có thể thất bại?
6. Khi thiết bị B không mở camera được, ảnh phải là `null` hay nên ghi một URI không hợp lệ để “đánh dấu lỗi”?
7. Location services của thiết bị B tắt. App có được tự bật công tắc vị trí hoặc tự tạo tọa độ `(0.0, 0.0)` không?
8. Thiết bị C không có GPS nhưng có network location. Có được thử lấy current location sau khi user chủ động yêu cầu không?
9. Vị trí thiết bị C có đạt chính sách freshness và accuracy không? Có cần `ACCESS_FINE_LOCATION` bắt buộc không?
10. Khi thiết bị C lưu, note có thể có ảnh null nhưng lat/lon hợp lệ không?
11. Với thiết bị D, user từ chối COARSE; có phải lỗi lưu Room không?
12. Thiết bị D đã Room commit nhưng process chết trước enqueue. Sau restart phải làm gì để đồng bộ?
13. Nếu người dùng A logout rồi login B giữa lúc Photo Picker đang mở, callback ảnh có được gắn vào note B tự động không?
14. Nếu ảnh thiết bị A trả callback thành công nhưng file sau copy vượt 10 MiB thay vì 2 MiB, note text phải xử lý ra sao?
15. Nêu năm ca test tối thiểu để chứng minh tính năng cốt lõi vẫn hoạt động trên thiết bị không có camera hoặc định vị.

### 18.7. Đáp án và lập luận theo thiết bị

| Thiết bị | Ảnh trong note | Vị trí trong note | Kết quả Save |
|---|---|---|---|
| A | PNG 2 MiB sau validate và xác nhận; hoặc null nếu bỏ chọn | `placeLabel="Thư viện"`, tọa độ null | **Room commit dù offline**, outbox chờ sync |
| B | `null` vì không capture/chọn ảnh | `placeLabel="Phòng học nhóm"`, tọa độ null | **Lưu thành công** theo core validation |
| C | `null` vì người học không muốn ảnh | `lat=10.78`, `lon=106.69`, accuracy=1.200 m, age=15 s | **Lưu thành công** nếu user xác nhận vị trí |
| D | `null` | `null` do user deny và không nhập label | **Room commit**, startup re-arm outbox sau crash |

**Đáp án 1:** không. A có thể tạo note hoàn chỉnh bằng text, chọn PNG qua Photo Picker nếu picker hoạt động, nhập label bằng bàn phím và lưu Room ngoại tuyến.

**Đáp án 2:** PNG kích thước `1.600 × 1.200 = 1.920.000 pixel`, nhỏ hơn 25.000.000. File `2 MiB = 2 × 1.048.576 = 2.097.152 byte`, nhỏ hơn 10 MiB. Nó vượt qua **giới hạn size/pixel**, còn phải đảm bảo decoder/MIME hợp lệ như đề đã cho.

**Đáp án 3:** **không** cần `CAMERA` để app chỉ chọn ảnh bằng Photo Picker. Không cần permission location cho một `placeLabel` người dùng tự nhập. App chỉ cần quyền thích hợp khi thực sự truy cập sensor/API location.

**Đáp án 4:** có, sau Room commit có thể báo **đã lưu trên thiết bị**. Sau khi có mạng, WorkManager có thể chạy theo constraints/scheduler nhưng **không hứa chạy tức thì 09:10**; dữ liệu ở outbox phải còn cho tới khi server ACK.

**Đáp án 5:** hardware hiện diện không bảo đảm có app xử lý Intent, camera đang rảnh, provider URI ghi được, hoặc callback báo thành công. Phải xử lý lỗi thực, không coi feature flag là bảo đảm.

**Đáp án 6:** nếu người dùng không thêm ảnh, `attachmentId=null`. URI hỏng không phải metadata hợp lệ của note; không ghi “fake attachment” để ghi nhận lỗi hardware.

**Đáp án 7:** **không** tự bật cài đặt location và **không** dùng `(0.0,0.0)`. Người dùng có thể nhập label hoặc bỏ qua.

**Đáp án 8:** **có thể**. GPS không phải nguồn vị trí duy nhất. Tuy nhiên vẫn cần permission phù hợp, location services bật, provider trả fix usable và người dùng chủ động yêu cầu.

**Đáp án 9:** `15 giây ≤120 giây`; `1.200 m ≤5.000 m`; tọa độ nằm trong miền hợp lệ. Với nhu cầu lấy location gần đúng, **COARSE đã granted** là đủ để thử. Không ép FINE.

**Đáp án 10:** **có**. Attachment và location độc lập: ảnh null nhưng lat/lon hợp lệ là một note hợp lệ. Tương tự ảnh có thể có mà vị trí null.

**Đáp án 11:** **không**. Location permission denied chỉ từ chối enhancement; title/body hợp lệ vẫn được lưu Room.

**Đáp án 12:** outbox được ghi cùng Room transaction, nên sau restart coordinator quét các operation pending và **re-arm WorkManager**. Không đánh dấu sync thành công trước khi server ACK.

**Đáp án 13:** **không**. Pending callback phải bị ràng buộc với draft/account/epoch ban đầu; user phải chủ động chọn lại đích nếu session thay đổi.

**Đáp án 14:** copy theo hard cap rồi reject ảnh, cleanup file pending; note text vẫn có thể được lưu với `attachmentId=null`. Không làm `readBytes()` vô hạn rồi crash trước khi lưu văn bản.

**Đáp án 15:** năm ca tối thiểu:

1. Emulator/tablet không có camera/location → nhập title/body → Room commit.
2. Camera hardware có nhưng `TakePicture` launch fail → Photo Picker/Save không bị chặn.
3. Location disabled/permission denied → manual label hoặc null, Save vẫn hoạt động.
4. Không Google Play services hoặc fused trả null/timeout → editor không crash; fallback.
5. Offline/no sensor + process death sau Room commit → outbox vẫn tồn tại và được re-arm khi khởi động lại.

### 18.8. Biến thể độc lập 1: ảnh 12 MiB

Giữ thiết bị A và note text, nhưng đổi file PNG thành **12 MiB**. Decoder/pixel vẫn hợp lệ.

~~~text
MAX_IMAGE_BYTES = 10 MiB
Actual image size = 12 MiB
Excess = 2 MiB
~~~

**Đáp án:** reject attachment khi bounded copy vượt 10 MiB. Không ghi file ảnh chưa hợp lệ; **không xóa note text** và vẫn có thể bấm Save text-only.

### 18.9. Biến thể độc lập 2: location fix quá cũ

Giữ thiết bị C, nhưng source trả vị trí age **10 phút** (600 giây), accuracy 500 m.

**Đáp án:** tuổi fix `600 s > 120 s` nên không được coi là current usable; dù accuracy đẹp, UI đề xuất thử lại hoặc nhập thủ công. Không dùng cache vị trí cũ như một “vị trí hiện tại” chắc chắn.

### 18.10. Biến thể độc lập 3: user chọn approximate

Thiết bị có GPS, nhưng khi xin precise, người dùng chỉ cấp vị trí **gần đúng**. Nghiệp vụ chỉ cần biết khu vực học, không cần chỉ số đến từng mét.

**Đáp án:** nên chấp nhận COARSE nếu provider trả fix phù hợp; không chặn Save hoặc ép user cấp FINE. Nếu một feature thật sự yêu cầu precise, phải giải thích tính năng cụ thể và có fallback; không biến yêu cầu đó thành điều kiện của note text.

### 18.11. Biến thể độc lập 4: account switch giữa camera và Save

Người học khởi chạy camera dưới A/epoch7, nhận file ảnh sau khi chuyển sang B/epoch8.

**Đáp án:** không tự gắn ảnh đó vào draft/account B, dù file đã được tạo trên máy. Cần kiểm tra session epoch trước confirm/commit và cho user lựa chọn rõ; lưu nháp text trước đó phải theo policy account của nó. File pending orphan được dọn khi không còn được dùng.

---

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Khai camera/GPS required=true cho note app | Play lọc máy không có hardware | `uses-feature required=false` |
| Tin `hasSystemFeature` là bảo đảm API thành công | Camera app/fix vẫn có thể fail | Kiểm tra result + fallback |
| Không có GPS = không có vị trí | Bỏ qua network/fused khả dụng | Xét provider và kết quả thực tế |
| Không có camera = không thể chọn ảnh | Giảm tính năng vô cớ | Photo Picker/SAF |
| Save Note bắt buộc ảnh/vị trí | Core app bị khóa | Nullable enrichment |
| Tự xin CAMERA khi app chỉ dùng Photo Picker | Xin quyền không cần thiết | Dùng picker không cần CAMERA |
| Tự request location khi mở màn hình | Xâm phạm quyền riêng tư | Chỉ sau user action |
| Người dùng deny thì hiện dialog lặp | Quấy rối user | Manual/skip và Settings tự nguyện |
| Chỉ xin FINE, không hỗ trợ approximate | UX hỏng khi chỉ COARSE | Xin tối thiểu, hỗ trợ COARSE |
| Dùng last location cũ như current | Vị trí sai thời điểm | Check monotonic age/accuracy |
| Dùng 0,0 thay cho missing location | Ghi tọa độ thật sai | `null` |
| Gọi fused API như thể luôn có GMS | App crash trên AOSP | Availability + adapter/fallback |
| Không timeout location | Editor đợi vô hạn | Timeout/cancel + fallback |
| Ghi lat/lon vào logs | Lộ dữ liệu nhạy cảm | Không log dữ liệu vị trí |
| Lấy ảnh URI rồi chuyển thẳng Worker | URI grant có thể hết | Copy private, validate |
| Tin đuôi .jpg/MIME hoặc SIZE của provider | File giả/oversized | Sniff byte, decoder, hard cap |
| Bỏ qua pixel count | Ảnh nén nhỏ, bitmap quá lớn | Check dimensions |
| Ảnh camera lỗi làm reset title/body | Mất bản nháp | Giữ editor state |
| Camera callback sau logout ghi vào B | Lẫn dữ liệu account | Draft/account/epoch fencing |
| Worker tự lấy location khi sync | Vượt ý định user | Chỉ sync metadata đã confirm |
| Room commit rồi enqueue fail thì báo mất note | Sai trạng thái local | Re-arm outbox |
| Offline là disable Save | Mất mục tiêu offline-first | Room local first |
| Test chỉ trên điện thoại đầy đủ sensor | Không phát hiện phụ thuộc sai | Emulator không hardware + fake |
| Không test device catalog Play | Thiết bị không thấy app | Inspect merged manifest/filtering |

---

## 20. Checklist hoàn thành

- [ ] Đã phân định core Save/View/Edit note với camera/location là tùy chọn.
- [ ] `NoteDraft` và Room schema cho phép `attachmentId=null`, location nullable.
- [ ] Validation title/body không dựa vào phần cứng.
- [ ] Camera/GPS/network location features khai `required=false` khi không bắt buộc.
- [ ] Đã kiểm tra merged manifest và phạm vi thiết bị trong Google Play Device catalog.
- [ ] Không khai/xin CAMERA nếu app chỉ chọn ảnh qua Photo Picker hoặc mở camera app ngoài.
- [ ] Nếu dùng CameraX, request CAMERA khi user dùng capture và có fallback.
- [ ] `PackageManager.hasSystemFeature` chỉ là hint, không thay success/error handling.
- [ ] Khi camera app launch fail, UI giữ text và cho chọn ảnh/không ảnh.
- [ ] `TakePicture` dùng FileProvider URI private, không dùng `file://`.
- [ ] Xử lý camera canceled/file rỗng/file sai MIME và dọn pending.
- [ ] Photo Picker hoặc SAF hoạt động độc lập camera hardware.
- [ ] Ảnh ngoài được copy stream có byte cap, check MIME/decoder/pixel.
- [ ] File attachment được quản lý trong app-private storage trước WorkManager.
- [ ] Vị trí là metadata tùy chọn; có manual label và nút Bỏ qua.
- [ ] Không tự gọi location trong screen startup/recomposition.
- [ ] Request COARSE khi đủ nhu cầu; hỗ trợ approximate trên Android 12+.
- [ ] Nếu cần FINE, UX giải thích và yêu cầu cùng COARSE theo API phù hợp.
- [ ] Không xin ACCESS_BACKGROUND_LOCATION chỉ để gắn vị trí khi edit.
- [ ] Check permission lúc dùng, không cache granted boolean vĩnh viễn.
- [ ] Check location services, nguồn location và kết quả actual, không chỉ GPS feature.
- [ ] Khi Google Play services vắng, dùng framework adapter hoặc manual/skip.
- [ ] Location lookup có timeout/cancellation và xử lý null/errors.
- [ ] Tọa độ có bounds hợp lệ; check age và accuracy theo policy.
- [ ] Không dùng `0.0,0.0` như giá trị “unknown”; null cả hai.
- [ ] Không tự geocode/gửi tọa độ ngoài khi chưa có chính sách/consent.
- [ ] ViewModel giữ nguyên title/body khi optional feature fail.
- [ ] Nút Save phụ thuộc validation core, không phụ thuộc camera/location status.
- [ ] Room note + outbox commit local trước mạng; enqueue lỗi có startup re-arm.
- [ ] WorkManager không tự chụp ảnh/xin quyền location.
- [ ] Dữ liệu A không gắn vào note B do callback đến muộn.
- [ ] Đã test no camera/no GPS/no GMS/offline, vẫn Save + Room + outbox.
- [ ] Đã test capture app unavailable, picker cancel, URI không đọc được, ảnh vượt byte/pixel cap.
- [ ] Đã test permission denied, approximate granted, location disabled/timeout/stale.
- [ ] Đã test recreation/process death, cleanup pending và WorkManager recovery.
- [ ] Accessibility: TalkBack, nút fallback, font scale và thông điệp không đổ lỗi.

**Kết luận:** ứng dụng Android được thiết kế tốt không lấy sự hiện diện của camera/GPS làm điều kiện cho chức năng mà người dùng thật sự cần. Với Sổ tay, luồng **nhập nội dung → lưu Room → đồng bộ khi có mạng** phải hoạt động độc lập; camera và vị trí chỉ là **nhánh cải thiện có quyền lựa chọn và đường fallback**. Kết hợp `uses-feature required=false`, runtime permission đúng lúc, xử lý kết quả API thực, Photo Picker/nhập địa điểm thủ công, ViewModel state bền vững và test trên thiết bị thiếu sensor giúp sản phẩm chạy được trên nhiều cấu hình mà không giảm quyền riêng tư.

---

## Tài liệu tham khảo chính thức

- [Android Developers — App manifest: uses-feature](https://developer.android.com/guide/topics/manifest/uses-feature-element)
- [Android Developers — Device compatibility: feature declarations](https://developer.android.com/guide/practices/compatibility)
- [Android Developers — PackageManager.hasSystemFeature](https://developer.android.com/reference/android/content/pm/PackageManager#hasSystemFeature(java.lang.String))
- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting)
- [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions)
- [Android Developers — Approximate location](https://developer.android.com/develop/sensors-and-location/location/permissions#approximate-request)
- [Android Developers — Get the last known location](https://developer.android.com/develop/sensors-and-location/location/retrieve-current)
- [Android Developers — LocationManager](https://developer.android.com/reference/android/location/LocationManager)
- [Google Play services — Fused Location Provider](https://developers.google.com/android/reference/com/google/android/gms/location/FusedLocationProviderClient)
- [Google Play services — CurrentLocationRequest](https://developers.google.com/android/reference/com/google/android/gms/location/CurrentLocationRequest)
- [Android Developers — CameraX overview](https://developer.android.com/media/camera/camerax)
- [Android Developers — Camera permissions](https://developer.android.com/media/camera/camera-permissions)
- [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker)
- [Android Developers — Storage Access Framework](https://developer.android.com/training/data-storage/shared/documents-files)
- [Android Developers — Secure file sharing with FileProvider](https://developer.android.com/training/secure-file-sharing/setup-sharing)
- [Android Developers — Manage app-specific files](https://developer.android.com/training/data-storage/app-specific)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Offline-first apps](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Test Compose](https://developer.android.com/develop/ui/compose/testing)
- [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
