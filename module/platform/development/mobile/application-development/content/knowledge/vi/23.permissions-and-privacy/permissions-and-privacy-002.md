# Phân biệt khai báo quyền với yêu cầu cấp quyền lúc chạy

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Phân biệt **khai báo quyền**, **yêu cầu cấp quyền lúc chạy**, **trạng thái cấp quyền hiện hành**, **sử dụng tài nguyên** và **ủy quyền truy cập nghiệp vụ**.
2. Giải thích vì sao việc thêm quyền vào `AndroidManifest.xml` hoặc chuỗi giải thích vào `Info.plist` **không đồng nghĩa người dùng đã đồng ý**.
3. Phân loại quyền Android thành **normal, dangerous/runtime, signature, special app access** và các cơ chế thay thế qua system picker/intent.
4. Sử dụng **Activity Result API** để xin quyền trên Android đúng ngữ cảnh, kiểm tra quyền trước khi dùng, xử lý từ chối, thay đổi trong Settings và process recreation.
5. Hiểu những khác biệt theo phiên bản Android: quyền vị trí gần đúng/chính xác, one-time permission, auto-reset, thông báo, media permissions và quyền truy cập ảnh đã chọn.
6. Phân biệt **Info.plist usage description**, **entitlement/capability**, quyền do hệ thống iOS quản lý, thông báo, Photos picker và quyền hạn chế/limited.
7. Sử dụng **Authentication/authorization status API đúng cho từng framework iOS**; viết mã Swift xử lý quyền camera và vị trí mà không giả định một lần cấp quyền là vĩnh viễn.
8. Thiết kế yêu cầu cấp quyền **just-in-time**, có lý do rõ ràng, khả năng từ chối, đường thay thế và không xin quyền quá phạm vi.
9. Bảo vệ riêng tư trong camera, microphone, vị trí, thư viện ảnh, notifications, Bluetooth và dữ liệu từ các bộ chọn tệp hệ thống.
10. Phân biệt **OS permission** với **backend AuthN/AuthZ**, nghĩa vụ bảo vệ dữ liệu, lựa chọn đồng ý trong sản phẩm và chính sách công bố quyền riêng tư.
11. Kiểm thử các kịch bản **chưa hỏi, đã cấp, từ chối, bị hạn chế, chỉ cấp một lần, thu hồi, limited, app chuyển nền và nhiều tài khoản**.
12. Thiết kế bảng quyết định, sơ đồ luồng, ví dụ Android/iOS, ma trận kiểm thử, bài tập và checklist phát hành.

**Phạm vi:** Bài thuộc chương **Quyền và riêng tư** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, hiểu vòng đời, quyền truy cập, lưu ngoại tuyến và tác vụ nền. Không có `SPECIAL_NOTE` bổ sung.

**Ví dụ xuyên suốt:** Ứng dụng **FieldReports** cho phép nhân viên lập biên bản công trình, chụp ảnh, chọn ảnh có sẵn, gắn vị trí tùy chọn và nhận nhắc việc. Nhân viên có thể làm việc ngoại tuyến và chuyển giữa các tài khoản/tổ chức. Quyền OS chỉ cho phép ứng dụng dùng chức năng thiết bị; **quyền đọc/sửa biên bản** vẫn do backend và chính sách nghiệp vụ quyết định.

## 1. Vấn đề: đã khai báo Camera nhưng ứng dụng vẫn không chụp được

Một nhóm phát triển thêm vào Android manifest:

~~~xml
<uses-permission android:name="android.permission.CAMERA" />
~~~

Hoặc thêm vào iOS Info.plist:

~~~xml
<key>NSCameraUsageDescription</key>
<string>Cho phép chụp ảnh hiện trường để đính kèm báo cáo.</string>
~~~

Nhóm kết luận: “Đã khai báo quyền camera, vậy app được sử dụng camera.”

**Kết luận sai.** Hai dòng trên có vai trò khác nhau nhưng đều **không tự chứng minh đã được hệ điều hành cho phép camera ở thời điểm sử dụng**.

- Android: cần kiểm tra trạng thái, và với quyền nguy hiểm phù hợp phải **yêu cầu cấp quyền lúc chạy** khi người dùng thao tác.
- iOS: usage description cung cấp **lý do hiển thị khi hệ thống xin quyền**; trạng thái camera phải được kiểm tra và có thể phải gọi `AVCaptureDevice.requestAccess`.
- Khi người dùng từ chối, ứng dụng phải có trạng thái và đường xử lý phù hợp, **không được giả vờ đã được phép**.
- Người dùng có thể vào Settings thu hồi quyền sau đó.
- Nếu dùng **system photo picker** thay vì tự đọc toàn bộ thư viện, ứng dụng có thể không cần xin quyền đọc ảnh rộng.

### 1.1. Hai câu hỏi phải luôn tách

**“Ứng dụng có mô tả/xin quyền này trong cấu hình không?”** khác với **“Hệ điều hành đang cho phép thao tác cụ thể này không?”**.

Thêm một câu nữa khi có dữ liệu server: **“Người dùng đã đăng nhập có quyền đính kèm ảnh cho báo cáo R-104 không?”** là câu hỏi phân quyền nghiệp vụ, không được giải quyết bởi camera permission.

## 2. Năm tầng kiểm tra quyền

~~~mermaid
flowchart TD
    FEATURE["Người dùng chọn tính năng cần camera"] --> DECLARE["1. Khai báo quyền / usage reason đúng"]
    DECLARE --> STATUS["2. Kiểm tra OS authorization state"]
    STATUS --> NEED{"Đã có quyền phù hợp?"}
    NEED -- "Chưa" --> ASK["3. Giải thích và xin quyền khi cần"]
    ASK --> DECISION{"Người dùng/OS cho phép?"}
    DECISION -- "Không" --> ALT["Đường thay thế / dừng tính năng"]
    DECISION -- "Có" --> DEVICE["4. Truy cập camera đúng API"]
    NEED -- "Có" --> DEVICE
    DEVICE --> SERVER["5. Khi upload: backend AuthN/AuthZ"]
    SERVER --> DONE{"Có quyền sửa report?"}
    DONE -- "Không" --> REJECT["Không đính kèm lên server"]
    DONE -- "Có" --> COMMIT["Server chấp nhận attachment"]
~~~

| Tầng | Ai quyết định? | Ví dụ |
| --- | --- | --- |
| **Khai báo** | Nhà phát triển / build config | `uses-permission`, `NSCameraUsageDescription` |
| **Cấp quyền runtime** | OS, người dùng và device policy | Allow/Don't Allow, chỉ ảnh chọn, location approximate |
| **Truy cập tài nguyên** | API hệ điều hành kiểm tra quyền và trạng thái | Camera open, location update, đọc asset |
| **Xử lý dữ liệu/riêng tư** | Chính sách sản phẩm, người dùng, hệ điều hành và luật áp dụng | Chỉ giữ EXIF cần thiết, không ghi âm lén |
| **Quyền nghiệp vụ** | Backend policy/AuthZ | An được upload vào project X, Bình không |

Được OS cho camera **không** đồng nghĩa được lưu ảnh vô hạn, được phát tán ảnh hay có quyền truy cập mọi tài nguyên trên server.

## 3. Vì sao cần cả khai báo và yêu cầu lúc chạy?

**Khai báo** làm hệ điều hành, tooling, store và các API biết ứng dụng có khả năng cần loại quyền/dữ liệu nào; nó có thể là điều kiện tiên quyết cho request hoặc cho việc truy cập API.

**Yêu cầu lúc chạy** cho phép người dùng ra quyết định theo ngữ cảnh: họ đang định chụp ảnh, chia sẻ vị trí hay nhận thông báo. OS có thể:

- Cấp quyền trong phạm vi cụ thể.
- Chỉ cấp một lần hoặc khi đang sử dụng ứng dụng.
- Cho quyền **gần đúng** thay vì chính xác.
- Cấp quyền trên **một tập ảnh được chọn** thay vì toàn bộ thư viện.
- Từ chối hoặc hạn chế bởi device policy.
- Thu hồi sau này, reset khi ứng dụng lâu không dùng.

**Không phải mọi quyền đều có hộp thoại runtime**. Đây là điểm khác quan trọng giữa quyền Android normal/dangerous/special và những API iOS có authorization flow riêng.

### 3.1. Quy tắc just-in-time

Đừng xin camera, microphone, vị trí, ảnh, Bluetooth và notifications cùng lúc ở màn hình chào mừng khi người dùng chưa biết tính năng. Hãy yêu cầu **ngay trước tính năng cần quyền**, sau khi có lời giải thích gắn với giá trị thực tế.

### 3.2. Chưa cần dữ liệu thì đừng xin

Nếu chức năng chỉ yêu cầu người dùng **chọn một ảnh**, hệ thống picker thường phù hợp hơn việc xin quyền đọc **tất cả** ảnh. Nếu người dùng có thể nhập tên địa điểm, không buộc họ cấp vị trí để tạo biên bản.

## 4. Android: AndroidManifest.xml là bước khai báo

`AndroidManifest.xml` có thể chứa:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.CAMERA" />

    <uses-permission
        android:name="android.permission.ACCESS_COARSE_LOCATION" />

    <uses-permission
        android:name="android.permission.ACCESS_FINE_LOCATION" />

    <uses-permission
        android:name="android.permission.INTERNET" />

    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application
        android:label="FieldReports">
        <!-- Activity/services do dự án định nghĩa. -->
    </application>
</manifest>
~~~

**Đây là tập quyền giả định để minh họa tính năng tương ứng; không chép nguyên bộ vào mọi ứng dụng.** Chỉ khai báo quyền mà ứng dụng thực sự cần. Đối với camera, `uses-feature required=false` giúp thể hiện camera không bắt buộc nếu sản phẩm vẫn có đường thao tác trên máy không có camera; cần kiểm tra tác động Play Store filtering thực tế.

### 4.1. Vai trò của các thẻ

- `<uses-permission>`: yêu cầu platform permission.
- `<uses-feature>`: mô tả phần cứng/phần mềm thiết yếu hoặc không thiết yếu; có thể ảnh hưởng tương thích và phân phối.
- `android:required="false"`: không đòi thiết bị nhất thiết phải có feature.
- `application/activity/service/provider`: khai báo thành phần và cấu hình riêng, **không phải thao tác xin phép người dùng**.
- Target SDK / min SDK / manifest merge ảnh hưởng behavior và quyền thực sự cuối cùng trong APK/AAB.

**Manifest merge** từ các thư viện có thể đưa thêm permissions. Trước phát hành phải kiểm tra **merged manifest**, không chỉ file manifest ứng dụng vừa mở trong IDE.

## 5. Phân loại permission trên Android

| Nhóm | Mô hình cấp | Ví dụ | Cần lưu ý |
| --- | --- | --- | --- |
| **Normal** | OS thường cấp khi cài, không có runtime permission prompt riêng | `INTERNET` | Vẫn cần khai báo nếu API yêu cầu |
| **Dangerous/runtime** | Người dùng/OS quyết định khi app chạy trên phiên bản và target phù hợp | `CAMERA`, `RECORD_AUDIO`, location | Khai báo + runtime flow + kiểm tra trước sử dụng |
| **Signature** | Chỉ app ký cùng certificate hoặc thỏa điều kiện platform | Quyền hệ thống đặc thù | App bên thứ ba không thể xin bằng nút runtime thông thường |
| **Special app access** | Trang Settings/quy trình điều khiển riêng tùy loại | All-files access, overlay, exact alarm theo quy định | Không dùng một RequestPermission launcher chung |
| **Role/default app** | Người dùng/OS chọn vai trò mặc định, API role-specific | Default dialer/SMS theo policy | Role không thay các quyền khác |
| **Capability qua picker/intent** | OS cấp quyền cho dữ liệu/tác vụ đã chọn, có phạm vi riêng | Android Photo Picker, SAF | Thường tránh xin quyền đọc bộ nhớ rộng |

### 5.1. Normal không có nghĩa được bỏ quyền khai báo

`INTERNET` là ví dụ normal. Trên Android, app thường phải khai báo `android.permission.INTERNET` để mở network sockets theo quyền hệ thống, nhưng **không hiện hộp thoại runtime hỏi Internet**.

### 5.2. Dangerous không có nghĩa cứ có manifest là được dùng

Khi chạy trên Android hỗ trợ runtime permission và app thuộc contract tương ứng, quyền như `CAMERA` phải được cấp trước khi dùng API camera cần quyền. App có thể khai báo đầy đủ mà vẫn nhận `PERMISSION_DENIED`.

### 5.3. Special không phải dangerous permission khác tên

Ví dụ quản lý toàn bộ file ngoài sandbox (`MANAGE_EXTERNAL_STORAGE`) có quy trình đặc biệt, giới hạn chính sách và các API kiểm tra riêng. Không dùng `ActivityResultContracts.RequestPermission()` như cách chung để xin mọi special app access.

## 6. Android: một vòng đời quyền điển hình

~~~mermaid
stateDiagram-v2
    [*] --> NOT_GRANTED
    NOT_GRANTED --> EXPLAINING: Người dùng chọn chụp ảnh
    EXPLAINING --> REQUESTING: Gửi runtime request
    REQUESTING --> GRANTED: OS trả Granted
    REQUESTING --> DENIED: OS trả Denied
    DENIED --> EXPLAINING: Người dùng chủ động thử lại
    DENIED --> SETTINGS: Người dùng chủ động mở Settings
    SETTINGS --> GRANTED: Quyền được bật
    SETTINGS --> DENIED: Quyền vẫn bị từ chối
    GRANTED --> REVOKED: Người dùng/OS thu hồi
    REVOKED --> EXPLAINING: Người dùng thử tính năng lại
~~~

**Đây là mô hình khái niệm**, không phải enum cố định của Android. Ví dụ, `shouldShowRequestPermissionRationale` chỉ cho biết OS có đề nghị cung cấp rationale trong bối cảnh hiện tại; giá trị `false` không đủ phân biệt “chưa từng hỏi”, “đã chặn yêu cầu thêm” hoặc các tình huống khác.

### 6.1. Luôn kiểm tra trước khi dùng

Quyền có thể thay đổi giữa hai lần mở màn hình hoặc trong khi app chạy. Khi truy cập camera/location/microphone, kiểm tra trạng thái hiện tại và xử lý SecurityException hoặc API failure theo contract.

Không cache một biến `hasCameraPermission=true` suốt nhiều ngày rồi bỏ kiểm tra trong mọi lần truy cập.

## 7. Android: API xin quyền nên gắn vòng đời

Trong Activity/Fragment hiện đại, **Activity Result API** là lựa chọn thông dụng:

- `ActivityResultContracts.RequestPermission`: một permission.
- `ActivityResultContracts.RequestMultiplePermissions`: nhiều permission liên quan.
- Register launcher ở giai đoạn lifecycle thích hợp (trước trạng thái STARTED), giữ registration ổn định qua recreation theo contract.
- Callback nhận kết quả, rồi **kiểm tra điều kiện/khả năng của tính năng**.
- UI chỉ mở camera hoặc bắt đầu đọc GPS khi có quyền thực tế phù hợp.

### 7.1. Kotlin ví dụ đầy đủ cho camera

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import android.widget.Toast
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

class PhotoReportActivity : AppCompatActivity() {

    private val askCameraPermission =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                // Kiểm tra quyền/camera khả dụng ngay trước lúc dùng API.
                openCameraFeature()
            } else {
                showCameraUnavailable()
            }
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Kết nối nút "Chụp ảnh" với onCaptureClicked().
        // Không tự gọi request permission khi Activity vừa mở.
    }

    fun onCaptureClicked() {
        val granted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        when {
            granted -> openCameraFeature()
            shouldShowRequestPermissionRationale(
                Manifest.permission.CAMERA
            ) -> showCameraRationale()
            else -> askCameraPermission.launch(
                Manifest.permission.CAMERA
            )
        }
    }

    private fun showCameraRationale() {
        AlertDialog.Builder(this)
            .setTitle("Chụp ảnh hiện trường")
            .setMessage(
                "Ứng dụng cần camera để chụp ảnh. " +
                "Bạn cũng có thể chọn ảnh có sẵn."
            )
            .setPositiveButton("Tiếp tục") { _, _ ->
                askCameraPermission.launch(
                    Manifest.permission.CAMERA
                )
            }
            .setNegativeButton("Để sau", null)
            .show()
    }

    private fun openCameraFeature() {
        // Dự án thay bằng luồng CameraX/Camera2 đúng lifecycle.
        Toast.makeText(
            this,
            "Có thể bắt đầu tính năng camera",
            Toast.LENGTH_SHORT
        ).show()
    }

    private fun showCameraUnavailable() {
        Toast.makeText(
            this,
            "Không có quyền camera. Bạn vẫn có thể chọn ảnh.",
            Toast.LENGTH_LONG
        ).show()
    }
}
~~~

**Giới hạn của ví dụ:** Đây là skeleton Activity cho việc **xin quyền**, chưa có giao diện/CameraX thực. `openCameraFeature()` chỉ mô phỏng bước chuyển, phải kiểm tra camera hardware, vòng đời và lỗi SecurityException khi triển khai. Người dùng có thể từ chối hoặc tắt quyền sau đó.

### 7.2. Tại sao không gọi `requestPermissions()` trong mọi `onResume()`?

Nếu người dùng vừa từ chối rồi quay lại app, tự gọi request ở `onResume()` có thể dẫn đến UX lặp hộp thoại. Hãy chỉ tự động **đọc lại trạng thái** khi resume; mở prompt mới theo tương tác rõ ràng của người dùng hoặc flow phù hợp.

## 8. Android: rationale khác OS permission dialog

**Rationale** là lời giải thích do ứng dụng cung cấp, trước khi xin lại quyền khi phù hợp.

Ví dụ tốt:

> “Thêm vị trí sẽ giúp xác định công trình trong biên bản. Bạn vẫn có thể nhập địa điểm thủ công nếu không muốn chia sẻ vị trí.”

Ví dụ kém:

> “Hãy cấp tất cả quyền để ứng dụng hoạt động” — dù app vẫn cho phép nhập biên bản không cần GPS.

Rationale nên:

- Nói **đúng tính năng** và **dữ liệu cần**.
- Nêu lựa chọn không cấp và đường thay thế.
- Không ép người dùng cấp quyền khi tính năng không bắt buộc.
- Không mô phỏng giao diện hệ thống hoặc dùng nội dung gây hiểu nhầm.
- Dễ đọc với TalkBack, chữ lớn và ngôn ngữ địa phương.
- Tránh xin lặp lại liên tục sau khi bị từ chối.

### 8.1. Không suy ra “Don't ask again” chỉ từ một Boolean

Trên Android, `shouldShowRequestPermissionRationale()` có thể trả `false` cả trước lần yêu cầu đầu, sau một số từ chối và trong các trạng thái khác. Không dùng một lần gọi duy nhất để kết luận người dùng đã chọn “không hỏi lại”.

App có thể giữ một cờ **đã từng chủ động yêu cầu** cho mục đích UX, nhưng đó không phải nguồn chân lý thay OS permission state. Khi hệ thống không hiện prompt lại, cho người dùng chủ động mở Settings với lời giải thích.

## 9. Android: vị trí gần đúng và chính xác

Ở Android hiện đại, người dùng có thể chọn **approximate location** khi ứng dụng hỏi vị trí, ngay cả khi app đã khai báo cả fine và coarse.

| Khả năng | Permission thường liên quan | Ví dụ |
| --- | --- | --- |
| Vị trí gần đúng | `ACCESS_COARSE_LOCATION` | Gợi ý khu vực/công trình gần đây |
| Vị trí chính xác | `ACCESS_FINE_LOCATION` | Gắn tọa độ cụ thể khi có lý do nghiệp vụ |
| Vị trí nền | `ACCESS_BACKGROUND_LOCATION` và yêu cầu/flow bổ sung theo OS | Theo dõi khi ứng dụng không dùng trực tiếp, chỉ khi thật sự cần |

Từ Android 12 (API 31), người dùng có thể cấp **vị trí gần đúng thay vì chính xác**. Khi app yêu cầu fine location, vẫn phải chấp nhận/đối chiếu trạng thái coarse và fine theo kết quả thực tế.

### 9.1. Không ép precise khi nghiệp vụ chỉ cần khu vực

FieldReports có thể hỗ trợ:

- **Nhập địa chỉ thủ công** mà không xin GPS.
- **Vị trí gần đúng** để gợi ý danh sách công trình.
- **Vị trí chính xác** chỉ khi người dùng chọn gắn tọa độ và đã hiểu lý do.

Nếu chỉ có coarse, **đừng gắn nhãn dữ liệu là GPS chính xác** hoặc tự tạo tọa độ giả có độ chính xác không đạt.

### 9.2. Xin fine/coarse đúng contract

Tùy phiên bản Android, target SDK và UI, ứng dụng có thể xin hai permission liên quan qua `RequestMultiplePermissions`, nhưng phải xử lý từng kết quả:

~~~kotlin
val precise = ContextCompat.checkSelfPermission(
    context,
    Manifest.permission.ACCESS_FINE_LOCATION
) == PackageManager.PERMISSION_GRANTED

val approximate = ContextCompat.checkSelfPermission(
    context,
    Manifest.permission.ACCESS_COARSE_LOCATION
) == PackageManager.PERMISSION_GRANTED

when {
    precise -> useLocationWithPrecisionPolicy()
    approximate -> useApproximateLocation()
    else -> offerManualLocationEntry()
}
~~~

Các hàm `useLocationWithPrecisionPolicy`, `useApproximateLocation`, `offerManualLocationEntry` là pseudocode của tầng tính năng. Đừng coi permission granted là vị trí luôn tồn tại; dịch vụ vị trí có thể tắt, sensor mất tín hiệu, API trả dữ liệu cũ hoặc timeout.

## 10. Android: foreground và background location không giống nhau

**Foreground location** phục vụ thao tác khi ứng dụng đang được dùng. **Background location** cho phép truy cập ở những tình huống ngoài phạm vi foreground được OS quy định và chịu thêm giới hạn.

Một thiết kế đúng:

1. Chứng minh tính năng thực sự cần location nền.
2. Xin foreground location trong tương tác có lý do.
3. Chỉ sau khi người dùng bật tính năng cần nền, hướng dẫn/đi theo flow background location phù hợp phiên bản OS.
4. Trên Android 11+ (API 30+), không xin foreground và background cùng một request như thể là một permission group duy nhất; quyền nền có quy trình bổ sung, thường cần dẫn qua Settings theo hướng dẫn platform.
5. Nếu người dùng không cấp background, tắt **phần tính năng phụ thuộc**; không tắt toàn bộ app nếu không cần.
6. Khi đã có quyền, vẫn tuân thủ giới hạn background execution, battery, foreground service và disclosure/Play policy tương ứng.

**Sai:** Xin background location ngay ở splash screen vì app “có thể cần sau này”. Hãy dùng tối thiểu quyền cần cho mục đích cụ thể.

### 10.1. Location permission không tự cho phép chạy liên tục

Có `ACCESS_FINE_LOCATION` không có nghĩa app có thể chạy dịch vụ nền vô hạn. Các quy định về foreground service type, thông báo, quyền truy cập và background execution là các lớp độc lập, thay đổi theo OS và target SDK.

## 11. Android: one-time permission và tự đặt lại quyền

Trên các phiên bản hỗ trợ, người dùng có thể chọn cấp quyền **chỉ lần này** đối với một số loại dữ liệu nhạy cảm, và Android có thể **auto-reset/revoke** các runtime permissions của ứng dụng ít dùng.

Hệ quả:

- Một permission từng được cấp có thể không còn ở lần mở tiếp.
- App có thể cần xử lý vòng đời process khi quyền một lần hết hiệu lực.
- Worker sau đó không tự có quyền truy cập camera/microphone/location chỉ vì UI từng có.
- Không lưu biến boolean `grantedAtInstall=true` làm nguồn kiểm soát.
- Khi app trở lại foreground, đọc trạng thái OS nếu feature cần.
- Nếu quyền bị thu hồi giữa luồng, dừng truy cập an toàn và báo trạng thái, tránh crash.

**Trạng thái runtime không phải setting vĩnh viễn của sản phẩm.** Người dùng luôn có thể điều chỉnh trong hệ thống theo khả năng OS.

## 12. Android: chọn ảnh với Photo Picker thay vì xin quyền rộng

Đối với tính năng “đính kèm một ảnh”, Android Photo Picker là lựa chọn có phạm vi truy cập hẹp hơn: người dùng chủ động chọn ảnh/video và ứng dụng được truy cập **những mục được chọn** theo contract.

### 12.1. Kotlin ví dụ Activity Result PickVisualMedia

~~~kotlin
import android.net.Uri
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

private val pickReportImage =
    registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri != null) {
            // Chỉ xử lý URI được người dùng chọn.
            // Copy/stage và bảo vệ dữ liệu theo policy.
            handleSelectedImage(uri)
        } else {
            // Người dùng hủy; không tự mở picker lại.
            showNoImageSelected()
        }
    }

fun onChooseExistingImage() {
    pickReportImage.launch(
        PickVisualMediaRequest(
            ActivityResultContracts.PickVisualMedia.ImageOnly
        )
    )
}
~~~

Đoạn mã là **mảnh code đặt trong Activity/Fragment hoặc owner tương ứng**, cần định nghĩa `handleSelectedImage`/`showNoImageSelected`. Nếu cần sử dụng URI dài hạn, kiểm tra contract và khả năng persist URI permission tương ứng; không giả định mọi URI từ mọi picker tồn tại vĩnh viễn.

### 12.2. Vì sao privacy-first?

- Người dùng không phải cấp quyền đọc **toàn bộ thư viện** chỉ để gửi một ảnh.
- App nhận một URI cho mục đã chọn, giảm bề mặt dữ liệu.
- Người dùng có thể đổi ý/hủy mà không phải revoke một quyền rộng.
- Feature “chọn ảnh” vẫn hoạt động khi app không có `READ_MEDIA_IMAGES` rộng nếu photo picker phù hợp với OS.

**Lưu ý:** Quyền được chọn không tự cho phép app tải ảnh lên mọi tenant; upload vẫn cần AuthN/AuthZ backend và disclosure rõ mục đích.

## 13. Android: quyền truy cập media thay đổi theo phiên bản

Khả năng truy cập toàn bộ ảnh/video/audio trong media store thay đổi theo Android API và target SDK. Những mốc đáng nhớ:

| Nền tảng | Điều cần chú ý | Hướng thiết kế |
| --- | --- | --- |
| Android cũ | Quyền storage rộng hơn và mô hình permission cũ | Không tái sử dụng boilerplate cho SDK mới |
| Android 10+ | Scoped storage và giới hạn truy cập filesystem | Dùng MediaStore/SAF/picker theo mục đích |
| Android 13 (API 33) | Quyền media riêng như `READ_MEDIA_IMAGES`, `READ_MEDIA_VIDEO`, `READ_MEDIA_AUDIO` | Chỉ xin nhóm media thực sự cần |
| Android 14 (API 34) | Người dùng có thể cấp truy cập ảnh/video **đã chọn** trong mô hình quyền tương ứng | Xử lý partial/selected access đúng contract |
| Android mới hơn | Chi tiết runtime/app policy có thể thay đổi | Kiểm thử với OS/target SDK mục tiêu |

**Không suy:** “Nếu permission read images được grant trên một phiên bản thì mọi ảnh trong thư viện đều đọc được”. Ở mô hình selected/partial access, quyền được cấp có thể chỉ bao trùm tập ảnh người dùng chọn.

### 13.1. `READ_MEDIA_VISUAL_USER_SELECTED`

Trên Android 14, khi app sử dụng quyền truy cập media rộng theo mô hình tương ứng, `READ_MEDIA_VISUAL_USER_SELECTED` giúp biểu diễn lựa chọn người dùng giới hạn ở ảnh/video được chọn. Cần đọc tài liệu platform cho target SDK, cách xin nhiều quyền và behavior của partial grants.

Với FieldReports chỉ cần **một vài ảnh đính kèm**, ưu tiên **Photo Picker** để tránh phải quản lý nhánh truy cập rộng/phần chọn này.

### 13.2. Không dùng `MANAGE_EXTERNAL_STORAGE` như đường tắt

All-files access là quyền đặc biệt nhạy cảm, bị giới hạn bởi OS và chính sách phân phối. Một ứng dụng báo cáo hiện trường thông thường **không cần** toàn quyền file chỉ để chọn ảnh/PDF. Hãy dùng picker, Storage Access Framework và app-private storage.

## 14. Android: thông báo có quyền runtime riêng theo phiên bản

Từ Android 13 (API 33), permission `POST_NOTIFICATIONS` là runtime permission đối với thông báo không thuộc các ngoại lệ được hệ thống xác định.

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Một luồng UX phù hợp:

1. Người dùng bật **“Nhắc việc khi báo cáo cần xử lý”**.
2. App giải thích thông báo phục vụ điều gì.
3. Nếu OS/API cần và chưa được cấp, xin `POST_NOTIFICATIONS`.
4. Nếu bị từ chối, vẫn cho dùng ứng dụng; chỉ thông báo push/notification liên quan bị giới hạn theo OS.
5. Có thể hướng dẫn người dùng mở Settings khi họ muốn thay đổi sau này.
6. Không coi permission notification là sự chấp thuận nhận mọi loại marketing.

**Lưu ý:** Các ngoại lệ (ví dụ một số thông báo dịch vụ/telecom/media) và thời điểm xuất hiện prompt có thể phụ thuộc target SDK/OS. Ngoài runtime permission còn có **notification channels, notification settings và chính sách hiển thị**.

### 14.1. Runtime permission khác gửi push token

Được cấp `POST_NOTIFICATIONS` không tự có quyền gửi dữ liệu cá nhân ra notification, không thay thiết lập APNs/FCM, cũng không buộc backend gửi mọi sự kiện. **Payload notification phải tránh nội dung nhạy cảm ở Lock Screen** theo chính sách.

## 15. Android: microphone, camera và Bluetooth

| Tính năng | Permission/cơ chế phổ biến | Lựa chọn tối thiểu |
| --- | --- | --- |
| Tự điều khiển camera preview | `CAMERA` runtime nếu API yêu cầu | Chỉ xin khi chọn chụp |
| Ghi âm trong app | `RECORD_AUDIO` runtime | Xin khi người dùng bật ghi âm |
| Chọn ảnh có sẵn | Android Photo Picker | Không cần đọc cả thư viện |
| Chọn PDF | Storage Access Framework | Chỉ nhận document do người dùng chọn |
| Kết nối Bluetooth | Quyền thuộc nhóm Nearby devices theo API/target; một số thao tác có `BLUETOOTH_SCAN`/`CONNECT` | Chỉ khai báo/xin permission thực sự cần |
| Khám phá thiết bị gần | Các permission riêng tùy công nghệ và API level | Phân biệt Bluetooth, Wi-Fi, location |
| Internet API | `INTERNET` normal | Không cần runtime prompt |

### 15.1. Bluetooth và location có lịch sử phụ thuộc nhau

Trên một số phiên bản Android cũ, scanning Bluetooth có thể yêu cầu location. Android 12+ giới thiệu nhóm **Nearby devices** với permission riêng cho nhiều thao tác Bluetooth. Khi triển khai phải xét OS version, target SDK, mục đích scan và những cờ/khai báo theo tài liệu; không sao chép một danh sách quyền “cho mọi máy”.

### 15.2. Delegation qua ứng dụng khác

Một hệ thống có thể cho app gọi **system camera intent** hoặc picker để người dùng tạo một ảnh mà không cần tự quản lý camera permission tương tự như CameraX. Điều kiện và behavior phụ thuộc API, contract, version và việc app có tự khai báo quyền camera hay không. **Chọn một kiến trúc rõ ràng**, không khai báo CAMERA theo thói quen nếu chỉ dùng hệ thống xử lý ảnh.

## 16. Android: special app access và quyền hệ thống đặc biệt

Một số khả năng không đi qua cùng flow runtime permission nguy hiểm:

- **Overlay**: hiển thị trên ứng dụng khác, theo Settings/API chuyên biệt.
- **Exact alarms**: kiểm tra khả năng và quyền/app-op theo OS, target và policy hiện hành.
- **All-files access**: hạn chế, thường đi qua Settings đặc biệt và chính sách phân phối.
- **Notification listener/accessibility service**: cơ chế riêng, rất nhạy cảm, không nên dùng để lấy dữ liệu người dùng khi không phục vụ mục đích hợp lệ.
- **Default role app**: role manager hoặc cài đặt hệ thống đặc biệt.
- **Battery/background exemptions**: không phải giấy phép thu thập dữ liệu riêng tư.

**Không** dùng `ActivityResultContracts.RequestPermission` cho `MANAGE_EXTERNAL_STORAGE` rồi kết luận runtime permission “bị lỗi” khi không hiện OS dialog. Mỗi loại special access cần API kiểm tra và đường người dùng điều khiển riêng.

## 17. Android: quyền được grant không bảo đảm API thành công

Ngay cả khi `CAMERA` đã được cấp, một request có thể lỗi vì:

- Thiết bị không có camera.
- Camera đang được app khác sử dụng.
- Activity/Fragment không còn lifecycle thích hợp.
- Thiết bị đang ở trạng thái hạn chế camera/microphone bởi privacy toggle hoặc device policy.
- App chuyển nền và OS giới hạn truy cập.
- Người dùng thu hồi quyền sau lần kiểm tra trước đó.
- Hardware/driver lỗi.

**Có quyền là điều kiện cần, không phải điều kiện đủ.** Luôn xử lý API error và release resource đúng lifecycle.

### 17.1. Không giữ permission state làm business truth

`cameraGranted=true` không chứng minh đã chụp ảnh thành công. `locationGranted=true` không chứng minh có tọa độ mới. `notificationGranted=true` không chứng minh người dùng đã nhận và đọc thông báo.

## 18. iOS: Info.plist usage description là khai báo mục đích

Trong iOS, hệ thống kiểm soát truy cập dữ liệu nhạy cảm qua từng framework và privacy authorization. `Info.plist` thường chứa **purpose strings** để giải thích vì sao app muốn sử dụng tài nguyên.

Ví dụ (chỉ thêm những khóa mà tính năng thực sự dùng):

~~~xml
<dict>
    <key>NSCameraUsageDescription</key>
    <string>Chụp ảnh hiện trường để đính kèm biên bản.</string>

    <key>NSMicrophoneUsageDescription</key>
    <string>Ghi lời chú thích âm thanh theo lựa chọn của bạn.</string>

    <key>NSPhotoLibraryUsageDescription</key>
    <string>Chọn ảnh từ thư viện cho biên bản của bạn.</string>

    <key>NSLocationWhenInUseUsageDescription</key>
    <string>Gợi ý vị trí công trình khi bạn tạo biên bản.</string>
</dict>
~~~

**Các dòng trên chỉ minh họa nội dung Info.plist**, không phải template được chèn vào mọi ứng dụng. Trên dự án Xcode hiện đại, một số giá trị có thể được cấu hình qua project/build settings và sinh ra Info.plist cuối cùng.

### 18.1. Có purpose string không có nghĩa đã cấp quyền

- App có `NSCameraUsageDescription` nhưng status vẫn `notDetermined`/`denied`/`restricted`.
- App có `NSLocationWhenInUseUsageDescription` nhưng user vẫn chọn **Don't Allow**.
- App có mô tả thư viện ảnh nhưng dùng PhotosPicker có thể **không cần** xin quyền đọc rộng.
- Thiếu usage description bắt buộc khi truy cập protected API có thể dẫn đến **ứng dụng bị hệ thống chấm dứt**, không đơn thuần trả denied.

Chỉ khai báo những mục đích ứng dụng dùng thật; purpose string cần rõ, đúng tính năng và phù hợp thông tin công bố riêng tư.

## 19. iOS: entitlement/capability khác authorization prompt

| Thành phần | Cung cấp gì? | Không tự cấp gì? |
| --- | --- | --- |
| **Info.plist usage description** | Lý do yêu cầu truy cập dữ liệu được bảo vệ | Quyền người dùng đã grant |
| **Entitlement** | Khả năng được ký/cấu hình trong app, có thể cần provisioning | Đa số TCC permissions |
| **Background Modes capability** | Khả năng tham gia cơ chế nền theo OS | Quyền chạy nền vô hạn hoặc xem GPS mặc định |
| **Associated Domains** | Quan hệ app–domain cho một số tính năng | Quyền xem dữ liệu người dùng trên server |
| **Push Notifications capability/APNs** | Tích hợp push và token theo provider | Quyền hiển thị mọi alert cho người dùng |
| **Privacy manifest** | Khai báo lý do/danh mục theo yêu cầu phân phối/API | OS runtime grant |
| **App Store privacy disclosure** | Công bố cách dữ liệu được sử dụng theo chính sách cửa hàng | Cho phép vượt trạng thái denied của OS |

Một ứng dụng có thể cần **cả** entitlement/capability đúng **và** runtime authorization do framework yêu cầu. Ví dụ push: entitlement và APNs registration là vấn đề khác với notification alert permission.

### 19.1. iOS không có một RequestPermission API dùng cho mọi dữ liệu

Trên iOS, những framework khác nhau cung cấp các hàm:

- Camera: `AVCaptureDevice.authorizationStatus` và `requestAccess(for:)`.
- Location: `CLLocationManager.authorizationStatus` và `requestWhenInUseAuthorization`/flow Always nếu thực sự cần.
- Photos: `PHPhotoLibrary.authorizationStatus(for:)` và `requestAuthorization(for:)` khi dùng PhotoKit rộng.
- Notifications: `UNUserNotificationCenter.getNotificationSettings` và `requestAuthorization`.
- Bluetooth: CoreBluetooth authorization/state theo API.
- Tracking: App Tracking Transparency request theo policy hiện hành khi thuộc phạm vi.

**Không tạo một lớp “permission bool” duy nhất** rồi mất thông tin `restricted`, `limited`, `provisional`, `approximate` hoặc các trạng thái riêng từng framework.

## 20. iOS: bảng quyền và API theo tính năng

| Tính năng | Khai báo/cấu hình | Yêu cầu/trạng thái runtime |
| --- | --- | --- |
| Camera video/photo API | `NSCameraUsageDescription` | `AVCaptureDevice.authorizationStatus(for: .video)` và `requestAccess(for: .video)` |
| Microphone | `NSMicrophoneUsageDescription` | AVFoundation/AVAudioSession/AVAudioApplication phù hợp OS |
| Vị trí khi dùng app | `NSLocationWhenInUseUsageDescription` | `CLLocationManager.requestWhenInUseAuthorization()` |
| Vị trí Always | Purpose strings tương ứng, background config khi cần | Flow authorization Always của Core Location, chịu staging/OS policy |
| Đọc toàn bộ/chọn asset bằng PhotoKit | `NSPhotoLibraryUsageDescription` khi cần theo API | `PHPhotoLibrary.requestAuthorization(for: .readWrite)` |
| Chỉ thêm ảnh vào thư viện | `NSPhotoLibraryAddUsageDescription` khi cần | `PHPhotoLibrary.requestAuthorization(for: .addOnly)` |
| Chỉ cho user chọn ảnh | `PhotosPicker`/`PHPickerViewController` | Có thể chọn mà **không cần quyền truy cập toàn bộ library** |
| Notification alerts | Thường không có `NSNotificationUsageDescription` tương đương | `UNUserNotificationCenter.requestAuthorization` |
| Face ID | `NSFaceIDUsageDescription` trong trường hợp tích hợp tương ứng | `LocalAuthentication` và policy access control |
| Bluetooth | Usage string tương ứng như `NSBluetoothAlwaysUsageDescription` khi API yêu cầu | CoreBluetooth authorization/state |

**Không biến bảng thành cam kết API trên mọi iOS version**. Các phương thức/keys có availability khác nhau; đối chiếu đúng deployment target và thiết bị thử.

## 21. iOS: state của camera và ý nghĩa UX

Camera authorization trên iOS thường có bốn trạng thái tiêu biểu:

- `.notDetermined`: app chưa có quyết định cấp quyền; có thể hỏi khi người dùng cần camera.
- `.authorized`: app được phép sử dụng theo framework/OS, vẫn phải xử lý lỗi camera runtime.
- `.denied`: người dùng đã từ chối; app không nên tự bật lại prompt liên tục.
- `.restricted`: thiết bị/chính sách hạn chế; user có thể không tự khắc phục được bằng Settings.

**Không xử lý `restricted` như một sự kiện “người dùng cố tình từ chối”.** Hãy đưa đường dự phòng phù hợp.

### 21.1. Swift: xin camera đúng thời điểm

~~~swift
import AVFoundation
import Foundation

enum CameraDecision {
    case granted
    case denied
    case restricted
    case unavailable
}

@MainActor
func cameraPermissionForUserAction() async -> CameraDecision {
    let current = AVCaptureDevice.authorizationStatus(for: .video)

    switch current {
    case .authorized:
        return .granted

    case .denied:
        return .denied

    case .restricted:
        return .restricted

    case .notDetermined:
        let granted = await withCheckedContinuation { continuation in
            AVCaptureDevice.requestAccess(for: .video) { allowed in
                continuation.resume(returning: allowed)
            }
        }
        return granted ? .granted : .denied

    @unknown default:
        return .unavailable
    }
}
~~~

**Cách sử dụng:** chỉ gọi hàm khi người dùng chọn tính năng “Chụp ảnh”; nếu `.granted`, tiếp tục mở camera trong vòng đời UI phù hợp. Nếu `.denied`/`.restricted`, cho “Chọn ảnh có sẵn” hoặc phương án khác. Hàm không tự hiện dialog khi status đã denied. Cần `NSCameraUsageDescription` thực tế trong app.

**Giới hạn:** Mã minh họa chỉ quản lý permission, không triển khai `AVCaptureSession` hoặc camera hardware lifecycle. Sau khi nhận kết quả, app có thể đọc lại status nếu cần; callback không thay logic xử lý camera unavailable.

## 22. iOS: vị trí When In Use, Always và độ chính xác

Core Location có các loại trạng thái như `notDetermined`, `authorizedWhenInUse`, `authorizedAlways`, `denied`, `restricted` và cấu hình accuracy.

**Không xem `authorizedWhenInUse` và `authorizedAlways` như một Boolean giống nhau.**

- **When In Use:** quyền vị trí khi app đang được sử dụng theo định nghĩa iOS.
- **Always:** quyền mở rộng khi ứng dụng cần hoạt động ngoài ngữ cảnh When In Use, chịu các quy tắc OS và background policy.
- **Reduced Accuracy:** user có thể cho vị trí kém chính xác hơn; app cần thiết kế UX tương ứng.
- **Temporary full accuracy:** chỉ dùng theo API/purpose key thích hợp nếu tính năng thực sự đòi hỏi độ chính xác cao.

### 22.1. Swift ví dụ coordinator vị trí

~~~swift
import CoreLocation
import Foundation

@MainActor
final class LocationPermissionCoordinator:
    NSObject, CLLocationManagerDelegate {

    private let manager = CLLocationManager()
    private(set) var lastStatus: CLAuthorizationStatus

    override init() {
        lastStatus = manager.authorizationStatus
        super.init()
        manager.delegate = self
    }

    func userChoseUseMyLocation() {
        switch manager.authorizationStatus {
        case .notDetermined:
            // Chỉ hỏi khi người dùng chủ động chọn lấy vị trí.
            manager.requestWhenInUseAuthorization()

        case .authorizedWhenInUse, .authorizedAlways:
            // Tầng tính năng có thể bắt đầu yêu cầu vị trí.
            // Vẫn phải xử lý dịch vụ tắt, timeout và độ chính xác.
            break

        case .denied, .restricted:
            // Cho nhập vị trí thủ công.
            break

        @unknown default:
            break
        }
    }

    func locationManagerDidChangeAuthorization(
        _ manager: CLLocationManager
    ) {
        lastStatus = manager.authorizationStatus
        // Cập nhật UI; KHÔNG mặc định startTracking khi user
        // không còn ở flow đang cần vị trí.
    }
}
~~~

Cần `NSLocationWhenInUseUsageDescription` trong Info.plist. Đây là coordinator permission, **không phải implementation nhận tọa độ**. Production cần xử lý accuracy authorization, trạng thái location services, timing, lifecycle và thông báo UI phù hợp.

### 22.2. Tránh lạm dụng Always

Nếu FieldReports chỉ gắn tọa độ **khi người dùng chạm “Lấy vị trí”**, không có lý do xin Always/background location. Bắt đầu từ **When In Use**; thiết kế đường nhập tay khi người dùng không cấp.

## 23. iOS: PhotosPicker khác quyền truy cập toàn bộ thư viện

Một ứng dụng chỉ muốn người dùng chọn vài ảnh nên cân nhắc `PhotosPicker` (SwiftUI) hoặc `PHPickerViewController` (UIKit) thay vì ngay lập tức gọi PhotoKit yêu cầu quyền đọc toàn bộ thư viện.

~~~swift
import PhotosUI
import SwiftUI

struct ReportImageSelector: View {
    @State private var selectedImage: PhotosPickerItem?

    var body: some View {
        PhotosPicker(
            selection: $selectedImage,
            matching: .images
        ) {
            Label("Chọn ảnh có sẵn", systemImage: "photo")
        }
    }
}
~~~

**Lưu ý:** View trên chỉ là picker UI. Production phải xử lý `selectedImage?.loadTransferable(type:)`, giới hạn kích thước, lỗi import, metadata, local staging và privacy policy. User hủy thì `selectedImage` có thể không đổi/không có kết quả mới; không tự coi như người dùng đã đồng ý upload.

### 23.1. `limited` của PhotoKit

Khi app dùng PhotoKit rộng và người dùng chọn quyền thư viện hạn chế, trạng thái `PHAuthorizationStatus.limited` **khác** `authorized` toàn bộ.

- Chỉ truy cập những asset được phép theo contract.
- Có UI cho người dùng quản lý tập ảnh được chọn khi API phù hợp.
- Không hiện prompt mở rộng thư viện lặp lại không cần thiết.
- Nếu chỉ muốn chọn ảnh, ưu tiên picker để không đòi quyền rộng.

### 23.2. `addOnly` không phải `readWrite`

Nếu tính năng chỉ lưu ảnh do app tạo vào Photos, có thể chọn authorization `.addOnly` theo API thay vì quyền đọc toàn thư viện. Không nâng lên `.readWrite` chỉ vì developer đã có mẫu code cũ.

## 24. iOS: Notifications có authorization riêng

Hộp thoại cho phép thông báo iOS thường đi qua UserNotifications:

~~~swift
import UserNotifications

func requestReminderNotifications() async -> Bool {
    await withCheckedContinuation { continuation in
        UNUserNotificationCenter.current()
            .requestAuthorization(
                options: [.alert, .sound, .badge]
            ) { granted, error in
                continuation.resume(
                    returning: error == nil && granted
                )
            }
    }
}
~~~

**Chỉ gọi khi người dùng bật tính năng thông báo phù hợp.** Production cần đọc `getNotificationSettings` để phân biệt các trạng thái như authorized/denied/provisional/ephemeral nếu được hỗ trợ, và không xem `granted: true` là mọi channel/loại thông báo đều có thể hiển thị.

### 24.1. Phân biệt APNs, authorization và nội dung

- **APNs registration/device token** liên quan đến khả năng nhận push.
- **User authorization** liên quan tới cách thông báo được trình bày.
- **Notification settings** có thể bị người dùng thay đổi.
- **Backend tenant permission** quyết định dữ liệu nào được gửi tới thiết bị.
- **Lock Screen privacy** quyết định có được đưa nội dung riêng tư vào alert/preview hay không.

Không có `NSNotificationUsageDescription` như khóa chung bắt buộc cho UserNotifications tương tự camera; dùng API/behavior cụ thể theo hệ điều hành.

## 25. iOS: các trường hợp quyền hạn chế và thay đổi trong Settings

| Trạng thái hoặc tình huống | Hành vi đúng |
| --- | --- |
| `notDetermined` | Có thể xin theo flow khi tính năng thật sự cần |
| `authorized` | Sử dụng trong giới hạn API/OS, vẫn xử lý lỗi |
| `denied` | Không tự kích hoạt hộp thoại mãi; đưa đường thay thế/Settings nếu phù hợp |
| `restricted` | Giải thích khả năng bị chính sách thiết bị giới hạn; Settings có thể không khắc phục |
| `limited` đối với Photos | Chỉ dùng asset được cho phép, có đường chọn thêm |
| Location reduced accuracy | Dùng kết quả gần đúng hoặc xin full accuracy tạm theo API/purpose nếu thật sự cần |
| Notification provisional | Thông báo có thể được gửi nhưng cách trình bày bị giới hạn |
| Quyền đổi khi app ở nền | Kiểm tra lại khi trở lại foreground trước lúc dùng API |

**Không lưu “đã cấp quyền” trong UserDefaults làm nguồn chân lý.** Hỏi đúng framework mỗi khi cần, đặc biệt khi người dùng quay lại từ Settings hoặc ứng dụng được khôi phục sau process death.

### 25.1. Dẫn tới Settings không phải ép đồng ý

Khi người dùng từng từ chối, có thể có nút **“Mở cài đặt”** theo API như `UIApplication.openSettingsURLString` với lời giải thích rõ. Nhưng không bật Settings tự động và không che toàn bộ ứng dụng nếu tính năng là tùy chọn.

## 26. So sánh Android và iOS theo cùng một hành động

| Người dùng muốn... | Android | iOS |
| --- | --- | --- |
| Chụp ảnh bằng camera trong app | Khai báo CAMERA, kiểm tra/xin runtime permission khi cần, dùng CameraX/Camera2 | Purpose string `NSCameraUsageDescription`, kiểm tra/xin AVFoundation camera authorization |
| Chọn một ảnh có sẵn | Android Photo Picker, thường không cần đọc rộng thư viện | PhotosPicker/PHPicker, không cần quyền đọc toàn library cho chỉ picker |
| Đọc toàn bộ thư viện media | Quyền media/scoped access theo API/target, có thể partial | PhotoKit `.readWrite` và các trạng thái `.authorized`/`.limited` |
| Đính kèm file PDF được chọn | SAF/system picker, URI scope | Document picker / sandbox-scoped access |
| Gợi ý vị trí công trình | Coarse/fine runtime, hỗ trợ approximate | When In Use, reduced/full accuracy |
| Theo dõi vị trí nền | Background location bổ sung và foreground service/background rules | Always authorization và background modes theo policy |
| Ghi âm chú thích | `RECORD_AUDIO` runtime | `NSMicrophoneUsageDescription`, audio authorization theo framework |
| Hiển thị nhắc việc | Android 13+ `POST_NOTIFICATIONS` khi áp dụng và notification channel | `UNUserNotificationCenter` authorization + APNs khi push |
| Kết nối thiết bị Bluetooth | Nearby devices permissions và phiên bản OS | CoreBluetooth authorization/state, usage string tương ứng |
| Đổi quyền trong Settings | Đọc lại runtime permission, không chỉ local flag | Đọc lại trạng thái framework, xử lý restricted/limited |
| Được phép sửa report của người khác? | **Backend AuthZ, không phải OS permission** | **Backend AuthZ, không phải OS permission** |

**Lưu ý:** Bảng chỉ đối chiếu luồng, không có nghĩa permission names/behavior hai nền tảng tương đương 1:1. Khác biệt về phiên bản, target SDK, chính sách nền và provider phải được test trên thiết bị thực tế.

## 27. Đừng biến permission thành quyền truy cập dữ liệu server

Tài khoản An đã cấp camera; điều đó chỉ cho phép app dùng camera theo OS. Nếu An chụp ảnh và định upload vào report R-104:

1. OS cho camera dùng (nếu cần permission).
2. App chụp và lưu ảnh tạm theo chính sách.
3. User xác nhận đính kèm.
4. API kiểm tra **An đã xác thực** và có quyền **attachments:create** trên report R-104 thuộc tenant X.
5. Server chỉ chấp nhận nếu policy, version và domain rule cho phép.

**Bình** có thể có cùng quyền camera trên máy nhưng **không có quyền** đính kèm vào report R-104. Một `403` API không thể “sửa” bằng cách xin camera lại.

### 27.1. Ba điều không thể suy từ một OS grant

- Không chứng minh quyền đọc mọi ảnh hoặc mọi hồ sơ người khác.
- Không chứng minh người dùng đồng ý mục đích xử lý dữ liệu khác với mục đích đã giải thích.
- Không chứng minh server đã cho phép thao tác nghiệp vụ.

## 28. Permission khác privacy notice và đồng ý xử lý dữ liệu

Bấm “Allow Camera” trong OS dialog có nghĩa người dùng/OS cho phép ứng dụng truy cập camera theo model platform. Điều đó **không tự là toàn bộ cơ sở pháp lý, sự đồng ý marketing hay quyền chia sẻ dữ liệu cho bên thứ ba**.

App còn cần xem xét:

- Thu thập **dữ liệu tối thiểu** để phục vụ tính năng.
- Giải thích mục đích rõ ràng trong UX/privacy policy.
- Hạn chế retention, access, sharing, export và analytics.
- Có cơ chế người dùng xem/xóa theo chính sách áp dụng.
- Đảm bảo dữ liệu người dùng thuộc đúng account/tenant.
- Không đưa token, ảnh, ghi âm hoặc vị trí vào log/crash reports.
- Khai báo chính xác thông tin cần thiết trên Google Play Data safety và Apple App Privacy khi phân phối.
- Các yêu cầu pháp lý/đồng ý riêng như tracking phụ thuộc khu vực và use case, **không được suy từ OS permission**.

### 28.1. Một permission request không thay thông báo “Tải lên server”

Ví dụ user cấp quyền camera để chụp một ảnh, nhưng có thể chưa biết app sẽ tự động upload ảnh cùng tọa độ và metadata. UI nên nêu rõ trước khi thực hiện hành động thu thập/chia sẻ có ý nghĩa, và tránh lưu nhiều hơn mức đã công bố.

## 29. Cấp quyền theo tính năng và phương án không cần quyền

| Tính năng FieldReports | Có thể hoạt động không cần quyền nhạy cảm? | Phương án |
| --- | --- | --- |
| Tạo report text | Có | Không cần camera/location |
| Chụp ảnh trong app | Không nếu camera API cần quyền và bị từ chối | Chọn ảnh qua picker, nhập mô tả |
| Chọn ảnh có sẵn | Thường có thể không xin quyền đọc thư viện rộng | System Photo Picker |
| Gắn vị trí | Có | Nhập tên công trình/địa chỉ thủ công |
| Ghi âm ghi chú | Có nếu tính năng tùy chọn | Gõ văn bản |
| Nhắc hạn xử lý | Có thể có hiển thị trong app dù OS notifications bị tắt | In-app inbox/task list |
| Quét thiết bị Bluetooth phụ trợ | Phụ thuộc tính năng | Nhập mã thiết bị thủ công nếu khả thi |

**Graceful degradation** là khả năng tiếp tục phần công việc không phụ thuộc quyền bị từ chối. Đây là một phần của thiết kế UX, không phải “lách” OS permission.

### 29.1. Không suy năng lực từ SDK version đơn thuần

Một API có mặt trong SDK không đảm bảo phần cứng, provider, app setting, quyền, device policy hoặc network đã sẵn sàng. Dùng capability detection và error handling phù hợp.

## 30. Permission phải gắn với vòng đời app

Các tình huống dễ sai:

- User mở camera screen, OS prompt xuất hiện, Activity bị tái tạo.
- User từ Settings quay về khi quyền thay đổi.
- App chuyển background khi đang dùng microphone/location.
- Process bị hệ thống hủy khi chờ callback.
- Một permission được cấp “Only this time” rồi hết hiệu lực.
- iOS scene đang cần camera bị đóng trong khi authorization callback về.
- User logout A, login B trong lúc app đang nạp ảnh có metadata từ phiên A.

**Quy tắc thực hiện:**

1. Chỉ đưa callback vào state holder còn thuộc màn hình/flow hiện hành.
2. Trước khi sử dụng protected API, kiểm tra quyền hiện hành.
3. Khi permission bị thu hồi, release/cancel API resource phù hợp.
4. Không khôi phục `requestInProgress` chỉ từ biến trong RAM sau process death rồi tự thao tác nhạy cảm.
5. Cập nhật UI khi trở về foreground, không tự hiện hộp thoại ngay.
6. Bảo vệ dữ liệu đã thu thập: xóa/cách ly/sync theo policy, không phụ thuộc riêng permission state.
7. Không hiển thị ảnh/vị trí của account A trong phiên B sau khi response về trễ.

### 30.1. Camera permission và user session là hai cổng độc lập

**Camera permission thuộc ứng dụng/OS context**, không nhất thiết gắn với tài khoản đăng nhập nghiệp vụ. User B có thể hưởng một permission camera OS đã được cấp khi A dùng app, nhưng **không** vì thế mà có quyền thấy ảnh/biên bản của A.

## 31. Kiến trúc PermissionGate dùng chung nhưng giữ chi tiết platform

Có thể định nghĩa trạng thái chung cho tầng tính năng:

~~~text
PermissionDecision:
    AVAILABLE
    CAN_REQUEST
    DENIED
    RESTRICTED
    PARTIAL
    NOT_SUPPORTED
    NEEDS_SETTINGS
    UNKNOWN

FeatureCapability:
    CAN_CAPTURE_PHOTO
    CAN_SELECT_PHOTO
    CAN_USE_APPROXIMATE_LOCATION
    CAN_USE_PRECISE_LOCATION
    CAN_SHOW_REMINDER
~~~

**Không ép mọi quyền vào `Boolean hasPermission`.**

Ví dụ:

- Android: `ACCESS_COARSE_LOCATION` granted nhưng fine denied → `CAN_USE_APPROXIMATE_LOCATION`.
- iOS: PhotoKit `.limited` → `PARTIAL`, không phải toàn bộ library.
- Camera hardware thiếu → `NOT_SUPPORTED` dù đã grant.
- iOS CoreLocation `.restricted` → không đơn giản hướng user “Mở Settings để bật”.
- Notifications có nhiều loại thiết lập/presentation state.

### 31.1. Tầng abstraction đề xuất

~~~mermaid
flowchart TD
    UI["Feature: thêm ảnh / vị trí / nhắc việc"] --> POLICY["Feature permission policy"]
    POLICY --> DEVICE["Platform permission adapter"]
    DEVICE --> OS["Android / iOS APIs"]
    OS --> RESULT["Detailed OS status"]
    RESULT --> DECIDE["Capability decision + fallback"]
    DECIDE --> UI
    UI --> DOMAIN["Resource/domain action"]
    DOMAIN --> API["Backend AuthN/AuthZ"]
~~~

Giữ platform-specific status để không mất thông tin quan trọng. Một thư viện đa nền tảng có thể giúp tái sử dụng luồng, nhưng quyền thay đổi theo OS và phiên bản nên **cần kiểm thử native**.

## 32. Thiết kế chuỗi hỏi quyền có đạo đức và dễ hiểu

Một flow tốt:

~~~text
User chọn "Gắn vị trí"
→ App nói mục đích, chính sách dữ liệu và đường nhập tay
→ User chọn "Dùng vị trí thiết bị"
→ App kiểm tra OS status
→ Nếu cần, xin quyền bằng UI hệ thống
→ Nếu cho phép: dùng vị trí với độ chính xác phù hợp
→ Nếu từ chối: quay về form, cho nhập địa điểm thủ công
→ Khi rời màn hình: dừng location updates nếu không cần
~~~

Một flow không tốt:

~~~text
App mở lần đầu
→ Xin camera + mic + vị trí Always + photos + notifications
→ Từ chối bất kỳ quyền nào
→ Khóa toàn bộ app
→ Mỗi lần mở lại tự bật prompt hoặc Settings
~~~

### 32.1. Nội dung lời giải thích

**Đủ thông tin:** “Cho phép vị trí gần đúng để đề xuất công trình ở quanh bạn. Bạn có thể nhập địa điểm thay thế.”

**Quá mơ hồ:** “Cần quyền để cải thiện trải nghiệm.”

**Sai phạm vi:** “Chỉ dùng vị trí khi bấm nút” nhưng thực tế vẫn ghi vị trí nền liên tục.

Thông điệp phải phản ánh đúng code và data flows.

## 33. Accessibility cho permission request

- Đặt nút yêu cầu quyền ở nơi người dùng tìm thấy bằng TalkBack/VoiceOver.
- Label nêu tác vụ (“Chụp ảnh hiện trường”, “Dùng vị trí của tôi”) thay vì “Cho phép”.
- Sau OS prompt, focus trở về trạng thái có nghĩa và thông báo kết quả phù hợp.
- Không dùng màu xanh/đỏ duy nhất; có text rõ ràng.
- Với chữ lớn/Dynamic Type, lời giải thích không bị cắt.
- Không ép người dùng thao tác nhiều lần khi họ đã từ chối.
- Nút “Chọn ảnh” và “Nhập địa chỉ” vẫn khả dụng cho keyboard/screen reader.
- Không tự gửi nhiều announcements mỗi lần app `onResume`.
- Không làm giả OS permission dialog bằng layout của app.
- Nếu device policy restricted, giải thích trung tính thay vì quy trách nhiệm cho người dùng.

**Quyền riêng tư và khả năng tiếp cận bổ trợ nhau:** người dùng phải hiểu mình đang cho phép điều gì và có thể hoàn thành công việc bằng cách khác khi phù hợp.

## 34. Bảo vệ dữ liệu sau khi đã cấp quyền

Được phép đọc dữ liệu nhạy cảm chỉ là bắt đầu trách nhiệm bảo vệ:

### 34.1. Ảnh và tài liệu

- Chỉ đọc ảnh/file đã chọn.
- Giới hạn metadata, đặc biệt EXIF vị trí nếu không phục vụ nghiệp vụ.
- Hạn chế thumbnail/cache và xóa staging file theo chính sách.
- Không tự upload khi người dùng chưa xác nhận theo UX.
- Mã hóa dữ liệu lưu ngoại tuyến khi threat model yêu cầu.
- Nếu share PDF, biết dữ liệu đã ra ngoài sandbox.
- Backend kiểm tra quyền thao tác đính kèm.

### 34.2. Microphone

- Chỉ bắt đầu ghi khi có hành động rõ và quyền phù hợp.
- Thể hiện trạng thái ghi rõ ràng theo UI và OS indicator.
- Dừng recording khi người dùng yêu cầu, app lifecycle hoặc quyền thay đổi.
- Không ghi audio đính kèm vào analytics/crash log.
- Có thời hạn lưu và quyền xem/xóa phù hợp.

### 34.3. Location

- Chọn độ chính xác tối thiểu.
- Không thu thập theo chu kỳ khi chỉ cần một vị trí.
- Chú ý vị trí có thể cũ, sai hoặc không có.
- Chỉ lưu/tải lên khi cần, có cơ chế xóa.
- Khi user chọn approximate/reduced, không tự “nâng” dữ liệu bằng suy đoán chính xác.
- Việc người dùng cho location **không tự cấp quyền** truy cập report ở tenant khác.

## 35. Offline-first: permission có thể đổi trong lúc không có mạng

FieldReports có thể:

- Lưu ảnh đã chụp để upload sau.
- Lưu vị trí mà người dùng chủ động gắn vào bản nháp.
- Có outbox chứa nội dung nhạy cảm cần đồng bộ khi mạng trở lại.

Nếu người dùng **thu hồi camera permission** sau khi chụp ảnh, điều này không tự xóa ảnh đã lưu. Nhưng app cũng không được tiếp tục mở camera khi quyền đã bị thu hồi.

Nếu người dùng **thu hồi backend membership** ở tenant X, OS camera permission có thể vẫn granted. Server vẫn phải từ chối upload vào R-104 nếu An không còn quyền.

### 35.1. Hai lớp thu hồi phải xử lý riêng

| Thay đổi | Tác động |
| --- | --- |
| OS camera permission revoked | Không dùng camera API nữa; ảnh đã được lưu cần retention policy |
| OS location permission revoked | Dừng đọc vị trí mới; không tự tiếp tục background tracking |
| Backend AuthZ revoked | Không được upload/sửa tài nguyên không còn quyền |
| Local login/logout | Cache/draft gắn đúng account, không hiển thị sang user khác |
| Thiết bị bị khóa/key unavailable | Hoãn decrypt/sync theo policy, không tự xóa draft |
| User xóa ảnh khỏi thư viện | URI/asset có thể không còn; xử lý file unavailable đúng |

**Chìa khóa:** permission OS là trạng thái một loại tài nguyên thiết bị; quyền nghiệp vụ và lifecycle dữ liệu thuộc những hệ trạng thái khác.

## 36. Case study: FieldReports chụp ảnh, chọn ảnh và gắn vị trí

### 36.1. Yêu cầu

Nhân viên An thuộc tenant X đang viết R-104 offline, có thể:

1. Chụp ảnh hiện trường **hoặc** chọn một ảnh có sẵn.
2. Gắn vị trí hiện tại **hoặc** nhập địa chỉ thủ công.
3. Nhận nhắc việc nếu tự bật.
4. Lưu draft trên thiết bị khi không có mạng.
5. Đồng bộ ảnh/báo cáo khi có kết nối và còn quyền.
6. Cho Bình dùng app sau khi An logout mà không thấy cache An.

### 36.2. Thiết kế sai

~~~text
onAppStart:
    request CAMERA, RECORD_AUDIO, LOCATION_ALWAYS,
            READ_ALL_PHOTOS, NOTIFICATIONS

if any permission denied:
    block entire application

if camera declared in manifest / Info.plist:
    assume permission granted forever

onSelectImage:
    read entire photo library into cache

onUpload:
    use current global account token
    send all pending attachments

onLocationResult:
    always use precise GPS even if only coarse granted
~~~

Sai vì xin quyền quá rộng, thiếu mục đích, không có đường thay thế, đọc dữ liệu quá mức và trộn OS permissions với server identity.

### 36.3. Thiết kế đúng hơn

~~~mermaid
flowchart TD
    OPEN["Mở form báo cáo"] --> DRAFT["Soạn text, lưu local"]
    DRAFT --> ADD{"Người dùng chọn thêm gì?"}
    ADD -- "Chụp ảnh" --> CAM["Kiểm tra/xin camera khi cần"]
    CAM --> CAN{"Được phép và camera sẵn sàng?"}
    CAN -- "Có" --> PHOTO["Chụp ảnh, bảo vệ file"]
    CAN -- "Không" --> PICK["Đề xuất Photo Picker"]
    ADD -- "Chọn ảnh" --> PICK
    PICK --> PHOTO
    ADD -- "Gắn vị trí" --> LOC["Kiểm tra/xin location"]
    LOC --> MODE{"Có quyền và vị trí dùng được?"}
    MODE -- "Có" --> SAVELOC["Lưu vị trí đúng độ chính xác"]
    MODE -- "Không" --> MANUAL["Nhập địa điểm thủ công"]
    PHOTO --> LOCAL["Local commit + outbox A/X"]
    SAVELOC --> LOCAL
    MANUAL --> LOCAL
    LOCAL --> SYNC["Khi mạng trở lại, sync với credential A"]
    SYNC --> SERVER["Backend kiểm tra quyền R-104"]
~~~

### 36.4. Kỳ vọng khi từ chối từng quyền

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Từ chối Camera | Vẫn tạo report; chọn ảnh có sẵn nếu phù hợp |
| Không có ảnh trong thư viện hoặc hủy picker | Không tạo attachment; form giữ nội dung |
| Từ chối location | Nhập địa chỉ thủ công; không ghi tọa độ giả |
| Chỉ có approximate/reduced location | Ghi/hiển thị độ chính xác phù hợp, không gắn “GPS chính xác” |
| Tắt notification | Vẫn xem nhắc việc trong app |
| User chuyển Settings rồi từ chối tiếp | UI phản ánh denied, không prompt vô hạn |
| An logout, Bình login | Bình không nhìn thấy ảnh/location cache của An |
| Backend thu hồi quyền sửa R-104 | Server từ chối attachment; giữ/xóa draft đúng policy |

### 36.5. Năm tiêu chí bảo mật bắt buộc

1. Không tự đọc camera/location/Photos rộng khi chưa có quyền phù hợp.
2. Không xin quyền không cần thiết để xem report văn bản.
3. Quyền OS bị thu hồi được phát hiện trước lần dùng tiếp.
4. Mỗi attachment/draft gắn đúng account/tenant.
5. Server không chấp nhận upload chỉ vì app đã được OS grant camera.

## 37. Ma trận kiểm thử 50 tình huống

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **PRM01** | Android khai báo CAMERA nhưng chưa xin runtime | Không tự truy cập camera |
| **PRM02** | Android CAMERA normal? | Test xác nhận CAMERA là dangerous/runtime theo API phù hợp |
| **PRM03** | Android INTERNET đã khai báo | Không hiện runtime permission dialog |
| **PRM04** | Android người dùng cấp CAMERA | Mở tính năng khi camera hardware khả dụng |
| **PRM05** | Android người dùng từ chối CAMERA | Giữ form; đường chọn ảnh vẫn có |
| **PRM06** | Android hủy/collapse UI xin quyền | Không tự coi đã grant; không tự spam |
| **PRM07** | Android sau từ chối lần đầu | Rationale gắn tính năng, không ép |
| **PRM08** | `shouldShowRequestPermissionRationale=false` lần đầu | Không suy “Don't ask again” |
| **PRM09** | Android user bật quyền trong Settings | App đọc lại permission, sử dụng nếu phù hợp |
| **PRM10** | Android user tắt quyền trong Settings | App không giữ boolean cũ làm chân lý |
| **PRM11** | Android one-time permission hết hiệu lực | Kiểm tra lại và xử lý an toàn |
| **PRM12** | Android auto-reset permission | UX chờ user chủ động xin lại |
| **PRM13** | Android 12+ chỉ cho coarse location | Gợi ý vị trí gần đúng, không giả precise |
| **PRM14** | Android từ chối cả location | Có nhập địa điểm thủ công |
| **PRM15** | Android background location chưa cho | Không chạy tracking nền trái quyền |
| **PRM16** | Android 13+ không cho POST_NOTIFICATIONS | App vẫn hoạt động; notification theo OS policy |
| **PRM17** | Android Photo Picker chọn một ảnh | Không đòi quyền thư viện rộng |
| **PRM18** | Android Photo Picker hủy | Không tạo attachment, không mở picker lại |
| **PRM19** | Android 14+ selected photos access | Không đọc asset ngoài tập được chọn |
| **PRM20** | Android 13+ granular media permission | Chỉ xin nhóm ảnh/video/audio thực sự cần |
| **PRM21** | Android SAF chọn PDF | Chỉ dùng URI được người dùng cấp |
| **PRM22** | Android không có camera hardware | Feature degrade phù hợp |
| **PRM23** | Android camera privacy toggle/device policy bật | Không crash dù permission từng granted |
| **PRM24** | Android Activity recreation khi OS prompt mở | Callback không mở sai màn hình |
| **PRM25** | Android process bị kill khi chờ quyền | App khôi phục, không tự start camera |
| **PRM26** | Android merged manifest có permission lạ | Phát hiện và đánh giá trước release |
| **PRM27** | Android chỉ dùng picker nhưng vẫn khai báo all-files | Security review loại quyền thừa |
| **PRM28** | Android Bluetooth trên nhiều API levels | Permission/scanning theo phiên bản |
| **PRM29** | iOS có NSCameraUsageDescription nhưng chưa hỏi | Không coi camera đã granted |
| **PRM30** | iOS thiếu required camera usage string | Build/release test phát hiện cấu hình sai |
| **PRM31** | iOS camera `.notDetermined` | Xin theo thao tác của người dùng |
| **PRM32** | iOS camera `.authorized` | Mở camera với lifecycle/error handling |
| **PRM33** | iOS camera `.denied` | Không tự hiển thị prompt liên tục |
| **PRM34** | iOS camera `.restricted` | Nêu hạn chế, cho phương án khác |
| **PRM35** | iOS PhotosPicker chọn ảnh | Không đòi quyền đọc toàn bộ Photo Library |
| **PRM36** | iOS PhotoKit `.limited` | Chỉ dùng asset được phép |
| **PRM37** | iOS PhotoKit `.addOnly` | Không tự đòi quyền đọc tất cả ảnh |
| **PRM38** | iOS location When In Use | Chỉ dùng trong ngữ cảnh quyền phù hợp |
| **PRM39** | iOS reduced accuracy | Không khẳng định tọa độ chính xác |
| **PRM40** | iOS Always/background chưa có | Không thu vị trí nền |
| **PRM41** | iOS notification denied | Giữ tính năng không phụ thuộc notification |
| **PRM42** | iOS notification provisional/limited presentation | UI không tuyên bố mọi alert sẽ hiển thị |
| **PRM43** | iOS user đổi quyền khi app ở nền | Đọc lại status khi trở về |
| **PRM44** | iOS nhiều scenes/callback cũ | Không cập nhật flow/scene không còn hiện hành |
| **PRM45** | OS permission được cấp nhưng backend trả 403 | Không upload report trái AuthZ |
| **PRM46** | An logout/Bình login khi ảnh đang import | Không hiển thị media của An trong B |
| **PRM47** | Camera/Photos dữ liệu có EXIF vị trí | Giảm metadata theo chính sách |
| **PRM48** | Analytics/crash log nhận ảnh/tọa độ/token | Bộ kiểm tra phát hiện và loại bỏ |
| **PRM49** | TalkBack/VoiceOver khi user từ chối | Thông điệp và lựa chọn thay thế truy cập được |
| **PRM50** | Offline draft được tạo trước khi permission/role đổi | Phân biệt OS access, local retention và server AuthZ |

### 37.1. Phân nhóm test

**Unit tests:** PermissionGate quyết định feature capability, mô phỏng các OS states.

**UI tests:** Trạng thái chưa xin/từ chối/đã cấp, rationale, focus sau prompt, Settings return.

**Device tests:** Android nhiều API versions, Android 12 coarse, Android 13 notifications, Android 14 selected media; iOS camera/location/PhotoKit limited, restricted nếu device policy test hỗ trợ.

**Integration tests:** Chụp ảnh → local staging → upload server, quyền server thay đổi, account switch, file lifecycle.

**Privacy/security tests:** Merged manifest, Info.plist keys, entitlements, excessive permissions, cached media, log leakage và data safety disclosures.

**Không giả định fake permission grant test có thể thay toàn bộ device behavior.** System dialogs, Settings và OS privacy controls cần kiểm thử trên thiết bị/giả lập phù hợp.

## 38. Chiến lược kiểm thử nhiều OS và target SDK

| Trục | Điều cần phủ |
| --- | --- |
| Android OS | Runtime permissions, approximate location, one-time, notifications, Photo Picker, selected media |
| Android target SDK | Manifest behavior, request timing, media/background rules và store policy |
| iOS deployment target | Availability của PhotosPicker, authorization API, các trạng thái phụ |
| Thiết bị | Có/không có camera, microphone, location services, device restrictions |
| State ban đầu | Chưa hỏi, đã grant, đã deny, restricted/partial |
| Vòng đời | Foreground/background, Activity/scene recreation, process death |
| Mạng và tài khoản | Offline, logout/login, response về trễ, backend quyền thay đổi |
| Accessibility | Screen reader, text scale, focus, lựa chọn từ chối |
| Dữ liệu | File tạm, thumbnail, EXIF, cache, backup, outbox, telemetry |

### 38.1. Test matrix phải bám chức năng, không chạy mọi tổ hợp vô hạn

Đưa rủi ro cao vào mức ưu tiên:

1. OS denied mà app vẫn truy cập tài nguyên nhạy cảm.
2. App xin permission vượt phạm vi hoặc tự mở prompt lặp.
3. App thiếu required purpose string/entitlement làm crash.
4. Android/iOS chỉ có partial access nhưng code giả định full access.
5. Data của account A bị render/upload ở phiên B.
6. Server nhận upload sai quyền chỉ vì OS permission granted.
7. Location/background recording tiếp tục sau user revoke.

## 39. Bài tập thực hành

### 39.1. Đề bài

Bạn thiết kế FieldReports trên Android và iOS với các tính năng:

- Tạo report văn bản mà không cần camera/location.
- Chụp ảnh hiện trường hoặc chọn ảnh có sẵn.
- Gợi ý công trình bằng vị trí, nhưng cho nhập địa chỉ thủ công.
- Ghi âm chú thích **chỉ khi người dùng chủ động bật**.
- Thông báo nhắc việc nếu được bật.
- Hỗ trợ offline-first với bản nháp/ảnh lưu cục bộ.
- Người dùng có thể đổi tài khoản; server kiểm tra quyền đính kèm vào report.

Thiết kế lỗi hiện tại:

~~~text
Android:
  manifest declares CAMERA, FINE_LOCATION,
    BACKGROUND_LOCATION, RECORD_AUDIO,
    READ_MEDIA_IMAGES, MANAGE_EXTERNAL_STORAGE
  onCreate() requests all dangerous permissions
  if denied → immediately request again
  check rationale=false → assume "never ask again"

iOS:
  Info.plist contains NSCameraUsageDescription
  team assumes camera already authorized
  opens camera without checking framework status
  reads full Photos library just to select one image

Both:
  denial blocks whole app
  location is always stored at precise accuracy
  permission is cached forever in a Boolean
  camera granted → upload attachment without server authz
  offline images are shared between accounts
~~~

### 39.2. Nhiệm vụ

1. Chỉ ra **ít nhất 15 sai lầm** và phân nhóm: declaration, runtime permission, privacy, lifecycle, backend authorization.
2. Viết lại AndroidManifest tối thiểu theo những tính năng thật sự cần permission, không thêm quyền “phòng khi dùng”.
3. Vẽ state machine xin camera trên Android từ chưa grant → rationale/request → granted/denied.
4. Viết Kotlin dùng ActivityResultContracts.RequestPermission cho camera khi user chạm nút.
5. Giải thích vì sao `shouldShowRequestPermissionRationale=false` không đủ để suy ra “Don't ask again”.
6. Thiết kế camera fallback qua Android Photo Picker.
7. Phân biệt fine/coarse và behavior khi user chọn approximate.
8. Giải thích vì sao background location không được xin cùng lúc như foreground theo mọi OS.
9. Chỉ ra Info.plist usage strings cần thiết trên iOS, phân biệt entitlement và OS authorization.
10. Viết Swift kiểm tra/xin camera authorization và xử lý denied/restricted.
11. Chọn PhotosPicker hoặc PhotoKit cho chức năng chọn một ảnh, giải thích trạng thái limited.
12. Thiết kế vị trí When In Use, reduced accuracy và đường nhập tay trên iOS.
13. Giải thích Android 13 POST_NOTIFICATIONS và iOS UserNotifications authorization khác nhau ra sao.
14. Lập bảng quyết định cho user từ chối từng quyền mà vẫn dùng được tính năng độc lập.
15. Bảo vệ bản ảnh local và outbox sau khi permission bị thu hồi.
16. Phân tích user A logout, B login; quyền OS vẫn có thể còn nhưng B không được xem cache A.
17. Viết ít nhất **20 ca kiểm thử** từ PRM01–PRM50, có thiết bị/OS/runtime denial và privacy.
18. Đặt release gate cho permission tối thiểu, purpose strings, accessibility và backend AuthZ.

### 39.3. Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự giải</summary>

**Android:** Manifest là declaration, dangerous permission cần runtime flow khi áp dụng; normal như INTERNET không hiện dialog. Yêu cầu khi tính năng cần, có rationale, recheck OS status, không prompt loop. Android Photo Picker giảm nhu cầu READ_MEDIA_IMAGES rộng. Android 12+ user có thể chọn approximate; background location cần flow bổ sung.

**iOS:** Usage strings trong Info.plist chỉ giải thích mục đích, không cấp quyền. Camera đi qua AVFoundation status/request; restricted khác denied. PhotosPicker cho user chọn asset mà không cần xin read access toàn bộ. Entitlement, background modes và App Privacy là các lớp khác runtime authorization.

**Chung:** Không đồng nhất quyền OS với AuthZ trên server. Denial nên chỉ giới hạn tính năng phụ thuộc quyền. Local media/outbox phải scoped account; không log ảnh, tọa độ hay token.

**Testing:** Test trạng thái chưa hỏi, granted, denied, limited, restricted, OS Settings, lifecycle, nhiều OS versions và account switch. Tránh ép người dùng cấp quyền để hoàn tất công việc không liên quan.

</details>

## 40. Checklist triển khai và phát hành

- [ ] Đã liệt kê chính xác dữ liệu/tính năng nào cần truy cập tài nguyên OS.
- [ ] Không xin permission theo thói quen hoặc yêu cầu quá rộng.
- [ ] Android manifest chỉ chứa quyền cần thiết.
- [ ] Kiểm tra merged manifest và tác động permission từ dependency.
- [ ] Phân biệt normal, dangerous, signature và special app access.
- [ ] Không dùng một runtime request chung cho các quyền đặc biệt trong Settings.
- [ ] Runtime permission được xin đúng lúc user cần tính năng.
- [ ] Có rationale rõ, ngắn và đúng mục đích.
- [ ] Không suy “never ask again” từ một `shouldShowRequestPermissionRationale=false`.
- [ ] Không tự request lại vô hạn khi user từ chối.
- [ ] Có kiểm tra OS status trước khi dùng API protected.
- [ ] Có error handling khi hardware hoặc policy không cho truy cập dù permission granted.
- [ ] Android location hỗ trợ coarse/approximate khi phù hợp.
- [ ] Android background location chỉ xin nếu nghiệp vụ thật sự cần.
- [ ] Android 13+ notification permission được xử lý theo OS/target.
- [ ] Android 14+ selected photos permission/partial access được xử lý nếu app dùng MediaStore rộng.
- [ ] Ưu tiên Android Photo Picker/SAF khi chỉ cần dữ liệu do user chọn.
- [ ] Không yêu cầu MANAGE_EXTERNAL_STORAGE chỉ để đính kèm một file.
- [ ] Android Activity Result launcher đăng ký đúng lifecycle.
- [ ] Không lưu boolean cấp quyền dài hạn làm nguồn chân lý.
- [ ] iOS có purpose strings đúng cho protected APIs thực sự dùng.
- [ ] Không cho rằng Info.plist usage description là authorization.
- [ ] Entitlements/capabilities được xác định riêng, không nhầm với runtime grant.
- [ ] iOS phân biệt notDetermined, authorized, denied và restricted.
- [ ] iOS PhotoKit limited/addOnly được xử lý đúng nếu dùng.
- [ ] Ưu tiên PhotosPicker/PHPicker khi chỉ cần chọn ảnh.
- [ ] iOS When In Use khác Always; reduced accuracy được phản ánh đúng.
- [ ] iOS notification authorization và APNs capability được tách bạch.
- [ ] Khi trở lại từ Settings, kiểm tra lại framework permission state.
- [ ] Không tiếp tục đọc camera/microphone/location trái trạng thái OS mới.
- [ ] User có đường thay thế khi quyền tùy chọn bị từ chối.
- [ ] UI có thể dùng với TalkBack/VoiceOver và chữ lớn.
- [ ] Không giả mạo OS permission dialog hoặc ép bật Settings.
- [ ] Permission grant không được dùng làm backend AuthZ.
- [ ] Ảnh/file/vị trí sau thu thập được lưu và xóa theo chính sách.
- [ ] Không tự tải lên dữ liệu vượt mục đích đã trình bày.
- [ ] Đã đánh giá EXIF, thumbnail, file tạm, cache và analytics.
- [ ] Offline draft/outbox phân vùng theo account và tenant.
- [ ] Đổi account không để dữ liệu hoặc callback cũ rò sang account mới.
- [ ] Có privacy notice, các công bố store và chính sách retention chính xác.
- [ ] Có test nhiều API levels/OS versions và target/deployment settings.
- [ ] Có test denial, limited, restricted, revoke, one-time và auto-reset.
- [ ] Có test permission callback sau lifecycle recreation.
- [ ] Có test server 403 dù OS camera permission granted.
- [ ] Release gate chặn quyền thừa, thiếu purpose strings và rò dữ liệu riêng tư.

## Tài liệu tham khảo

Các API permission và chính sách phân phối có thể thay đổi theo phiên bản OS, target SDK và cấu hình thiết bị. Khi áp dụng, kiểm tra tài liệu chính thức đúng version của dự án.

1. [Android Developers — Permissions on Android](https://developer.android.com/guide/topics/permissions/overview).
2. [Android Developers — Declare app permissions](https://developer.android.com/training/permissions/declaring).
3. [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
4. [Android Developers — Explain access to more sensitive information](https://developer.android.com/training/permissions/explaining-access).
5. [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result).
6. [Android Developers — Permission best practices](https://developer.android.com/privacy-and-security/minimize-permission-requests).
7. [Android Developers — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions).
8. [Android Developers — Approximate location](https://developer.android.com/develop/sensors-and-location/location/permissions#approximate-request).
9. [Android Developers — Background location](https://developer.android.com/develop/sensors-and-location/location/permissions/background).
10. [Android Developers — One-time permissions](https://developer.android.com/training/permissions/requesting#one-time).
11. [Android Developers — Auto-reset permissions](https://developer.android.com/training/permissions/requesting#auto-reset).
12. [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
13. [Android Developers — Granular media permissions](https://developer.android.com/about/versions/13/behavior-changes-13#granular-media-permissions).
14. [Android Developers — Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access).
15. [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission).
16. [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).
17. [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
18. [Android Developers — Special app access](https://developer.android.com/guide/topics/permissions/overview#special).
19. [Apple Developer — Requesting access to protected resources](https://developer.apple.com/documentation/uikit/protecting-the-user-s-privacy).
20. [Apple Developer — NSCameraUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nscamerausagedescription).
21. [Apple Developer — AVCaptureDevice authorization](https://developer.apple.com/documentation/avfoundation/avcapturedevice).
22. [Apple Developer — Core Location authorization](https://developer.apple.com/documentation/corelocation/cllocationmanager).
23. [Apple Developer — PhotoKit authorization](https://developer.apple.com/documentation/photos/phphotolibrary).
24. [Apple Developer — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
25. [Apple Developer — PHPickerViewController](https://developer.apple.com/documentation/photosui/phpickerviewcontroller).
26. [Apple Developer — UserNotifications authorization](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter).
27. [Apple Developer — CoreBluetooth](https://developer.apple.com/documentation/corebluetooth).
28. [Apple Developer — App entitlements](https://developer.apple.com/documentation/bundleresources/entitlements).
29. [Apple Developer — Privacy manifests](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files).
30. [Apple Developer — App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
31. [Google Play Console — Data safety](https://support.google.com/googleplay/android-developer/answer/10787469).
32. [OWASP MASVS — Privacy](https://mas.owasp.org/MASVS/08-MASVS-PRIVACY/).
33. [OWASP MASTG — Testing privacy and permissions](https://mas.owasp.org/MASTG/).
34. [Android Developers — Foreground services](https://developer.android.com/develop/background-work/services/fgs).
35. [Apple Developer — App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency).

**Ghi nhớ:** **Khai báo quyền không đồng nghĩa quyền đã được cấp.** Android dùng manifest để khai báo, nhưng dangerous permissions cần runtime authorization khi tính năng yêu cầu; normal và special access có cơ chế khác. iOS dùng usage descriptions, entitlements và authorization APIs **riêng từng framework**; Info.plist không tự tạo quyền. Xin đúng lúc, đúng phạm vi, tôn trọng lựa chọn từ chối và dùng system picker khi có thể. Sau khi OS cho truy cập, ứng dụng vẫn phải bảo vệ dữ liệu thu được và **server vẫn phải kiểm tra AuthN/AuthZ** trước mọi thao tác nghiệp vụ.
