# Lựa chọn chụp ảnh trực tiếp hoặc dùng trình chọn nội dung hệ thống

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. So sánh ba đường nhận ảnh trên mobile: **camera tích hợp trong app**, **giao diện chụp ảnh do hệ thống cung cấp** và **trình chọn ảnh/video/tệp của hệ thống**.
2. Chọn giải pháp theo trải nghiệm người dùng, quyền riêng tư, độ phức tạp, chất lượng ảnh, yêu cầu chỉnh sửa và khả năng ngoại tuyến.
3. Phân biệt **quyền CAMERA**, **quyền đọc thư viện**, **quyền truy cập URI do picker cấp**, **iOS Photos authorization** và **quyền upload trên backend**.
4. Thiết kế luồng Android với **CameraX** khi cần camera trong ứng dụng, `ActivityResultContracts.TakePicture` khi giao việc chụp cho camera hệ thống và **Android Photo Picker** khi chọn nội dung có sẵn.
5. Sử dụng `ContentResolver`, `content://` URI, FileProvider và Storage Access Framework đúng mục đích, không giả định mọi URI là đường dẫn tệp thật.
6. Thiết kế luồng iOS với **AVFoundation** cho custom camera, **UIImagePickerController** cho camera UI hệ thống, **PhotosPicker/PHPickerViewController** cho thư viện và **fileImporter/UIDocumentPicker** cho tệp.
7. Xử lý lifecycle, hủy thao tác, quyền bị từ chối, app vào nền, process recreation, iCloud asset chưa tải về và các khả năng phần cứng.
8. Bảo vệ ảnh/video qua **validation, định hướng EXIF, metadata, kích thước, bộ nhớ, mã hóa, file tạm và retention**.
9. Lưu ảnh vào **app-private staging + local transaction/outbox**, sau đó đồng bộ với đúng tài khoản và chỉ báo đã lên server khi có ACK.
10. Phân biệt dữ liệu đã được người dùng **chọn** với hành động **đồng ý upload**; không âm thầm mở rộng mục đích xử lý.
11. Viết ví dụ Kotlin/Swift, xây dựng sơ đồ tương tác, ma trận kiểm thử, bài tập và checklist phát hành.

**Phạm vi:** Bài thuộc chương **Camera và đa phương tiện** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, tập trung thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, quản lý vòng đời, quyền, lưu ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Không có ghi chú đặc biệt bổ sung.

**Ví dụ xuyên suốt — FieldReports:** Nhân viên công trình An tạo biên bản **R-104**, muốn thêm ảnh hiện trường. An có thể chụp tại chỗ, chọn một ảnh trong thư viện, hoặc đính kèm PDF. Ứng dụng có thể offline, ảnh phải thuộc tài khoản **A**, tổ chức **X**, và chỉ được đồng bộ nếu backend chấp nhận. Các mã report, account và tên tệp là ví dụ giả định.

**Nguyên tắc trung tâm:** Chọn đường lấy ảnh **ít quyền và ít dữ liệu nhất** đáp ứng đúng chức năng. **Chụp/chọn thành công** chỉ chứng minh có một nguồn nội dung, **không** chứng minh tệp đã lưu bền vững, đã được phép upload hoặc server đã tiếp nhận.

## 1. Tình huống: chỉ cần một ảnh nhưng app xin quyền cả thư viện

FieldReports hiển thị nút “Thêm ảnh”. Người dùng chạm vào và app lập tức yêu cầu toàn quyền đọc ảnh/video của thiết bị. Nếu từ chối, form báo cáo không thể hoàn thành.

Trong khi đó, nhu cầu thực là **chọn một ảnh đã có**; một system photo picker có thể cho người dùng chọn đúng ảnh ấy mà không yêu cầu quyền đọc thư viện rộng. Nếu người dùng muốn **chụp mới**, ứng dụng lại có ba mức tùy biến: camera UI hệ thống, camera custom đơn giản hoặc pipeline camera chuyên nghiệp.

Bài toán vì thế không chỉ là “dùng Camera API nào”, mà còn gồm:

- Ai điều khiển giao diện chụp?
- Ứng dụng truy cập **một ảnh** hay **toàn bộ thư viện**?
- Tệp được lưu tạm ở đâu?
- Chụp/chọn bị hủy thì làm gì?
- Ảnh có mang EXIF vị trí hoặc dữ liệu riêng tư không?
- Ứng dụng bị kill trước lúc upload thì nội dung còn không?
- Quyền đọc ảnh trên máy khác quyền sửa R-104 trên server như thế nào?

Một thiết kế tốt xử lý từng câu hỏi trước khi chọn API.

## 2. Ba chiến lược chính và một chiến lược bổ sung

| Lựa chọn | Ai điều khiển camera/thư viện? | Dùng khi | Chi phí |
| --- | --- | --- | --- |
| **A. In-app camera** | Ứng dụng dựng preview và luồng capture từ camera framework | Overlay, quét mã, kiểm soát focus/exposure, chụp liên tục, quy trình đo chuyên biệt | Cao: quyền, lifecycle, thiết bị, hiệu năng, xử lý lỗi |
| **B. System camera UI** | Hệ thống/ứng dụng camera được gọi theo API tương ứng | Chụp ảnh đơn giản, ít tùy biến, không cần tự quản preview | Thấp/trung bình: giao nhận kết quả, URI/file, ứng dụng camera khác nhau |
| **C. System Photo Picker** | UI hệ thống cho người dùng chọn nội dung đã có | Chọn một/vài ảnh, video từ thư viện, tôn trọng nguyên tắc tối thiểu quyền | Thấp: import, stream, giới hạn truy cập asset |
| **D. System Document Picker** | UI hệ thống chọn tệp từ document providers | PDF, bản vẽ, tệp không thuộc thư viện ảnh hoặc cần tài liệu lưu lâu | Thấp/trung bình: URI, security-scoped access và tệp cloud |

**A và B đều có thể tạo ảnh mới nhưng khác trách nhiệm triển khai.** C và D nhận nội dung có sẵn và là lựa chọn ưu tiên khi người dùng chỉ muốn chọn một tài nguyên.

### 2.1. Không đồng nhất system camera với system photo picker

**System camera** yêu cầu thiết bị tạo **ảnh mới**.

**System photo picker** giúp người dùng **chọn ảnh/video có sẵn**. Nó không chụp ảnh dù cùng xuất hiện trong một nút “Thêm ảnh”.

### 2.2. Không phải chỉ có một đường chính

Một ứng dụng có thể hiển thị action sheet:

~~~text
Thêm minh chứng
    [Chụp ảnh mới]
    [Chọn ảnh hoặc video có sẵn]
    [Chọn tệp PDF]
    [Hủy]
~~~

Mỗi hành động có API, permission và fallback tương ứng. Đừng trói toàn bộ biểu mẫu với một quyền camera.

## 3. Ma trận chọn giải pháp nhanh

| Yêu cầu sản phẩm | Camera custom | System camera | Photo Picker | Document Picker |
| --- | --- | --- | --- | --- |
| Chụp một ảnh đơn giản | Có thể, nhưng thường quá mức | **Phù hợp** | Không | Không |
| Chụp 20 ảnh liên tục kèm overlay cố định | **Phù hợp** | Có thể không linh hoạt | Không | Không |
| Chọn một ảnh sẵn có | Không | Không | **Phù hợp** | Có thể nhưng kém chuyên biệt |
| Chọn video sẵn có | Không | Không | **Phù hợp** | Có thể |
| Chọn bản vẽ PDF | Không | Không | Không | **Phù hợp** |
| Phải vẽ khung căn chỉnh trên preview | **Phù hợp** | Không kiểm soát đầy đủ | Không | Không |
| Chỉ xin quyền tối thiểu | Cần camera authorization | Tùy API/OS | **Thường không cần quyền đọc thư viện rộng** | Quyền giới hạn theo tệp chọn |
| Thiết bị không có camera | Không hoạt động | Không hoạt động | Vẫn có thể dùng | Vẫn có thể dùng |
| Thiết kế nhanh, dễ bảo trì | Phức tạp | Thường đơn giản | Đơn giản | Đơn giản |
| Ứng dụng phải làm offline | Có thể | Có thể | Có thể với asset local; cloud item có thể cần mạng | Provider cloud có thể cần mạng |

**Đề xuất cho FieldReports:** Nút **Chụp ảnh** dùng system camera nếu quy trình chỉ cần một tấm; dùng CameraX/AVFoundation custom khi cần khung lấy mẫu, overlay hoặc ảnh hàng loạt. Nút **Chọn ảnh** dùng Android Photo Picker/iOS PhotosPicker. Nút **Chọn PDF** dùng document picker. Không yêu cầu quyền đọc cả thư viện nếu không có tính năng thực sự cần nó.

## 4. Tách bốn trạng thái từ lấy nội dung đến server

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CAPTURING: Chụp ảnh
    IDLE --> SELECTING: Mở picker
    CAPTURING --> RECEIVED: Có ảnh hợp lệ
    SELECTING --> RECEIVED: Chọn asset
    CAPTURING --> CANCELLED: Hủy / không có camera
    SELECTING --> CANCELLED: User hủy
    RECEIVED --> VALIDATING: Kiểm tra loại/size/dimensions
    VALIDATING --> INVALID: Tệp không phù hợp
    VALIDATING --> STAGING: Import vào storage riêng
    STAGING --> LOCAL_SAVED: Local transaction thành công
    STAGING --> LOCAL_FAILED: Lỗi dung lượng/đọc/ghi
    LOCAL_SAVED --> PENDING_UPLOAD: Outbox được lưu
    PENDING_UPLOAD --> UPLOADING: Có mạng và đúng account
    UPLOADING --> CONFIRMED: Server ACK + AuthZ
    UPLOADING --> REJECTED: Server từ chối chắc chắn
    UPLOADING --> REMOTE_UNKNOWN: Mất response
    REMOTE_UNKNOWN --> RECONCILING: Query/retry cùng operation
~~~

**Phân biệt:** `RECEIVED` không phải `LOCAL_SAVED`, `LOCAL_SAVED` không phải `CONFIRMED`. UI nên hiển thị “Ảnh đã thêm vào bản nháp trên máy” trước khi nói “Đã đồng bộ”.

### 4.1. Hai luồng độc lập

- **Media acquisition**: lấy một nội dung từ camera/picker.
- **Business upload**: chuyển nội dung đã xác minh vào report của đúng tài khoản, qua server AuthN/AuthZ.

Nếu mạng offline, media acquisition vẫn có thể hoàn tất, nhưng upload ở trạng thái chờ. Không giữ toàn bộ tệp chỉ trong `Bitmap`/`UIImage` RAM.

## 5. Quyền riêng tư bắt đầu từ việc chọn API

| Tác vụ | Android | iOS |
| --- | --- | --- |
| Camera preview custom | `CAMERA` runtime khi áp dụng | `NSCameraUsageDescription`, AVFoundation authorization |
| System camera chụp một ảnh | `ACTION_IMAGE_CAPTURE` qua `TakePicture`; quyền của caller phụ thuộc việc có khai báo CAMERA và OS/contract | `UIImagePickerController` `.camera`, cần camera usage string/OS authorization |
| Chọn ảnh qua system picker | Android Photo Picker, thường không cần quyền đọc cả MediaStore | PhotosPicker/PHPicker, thường không cần quyền đọc cả Photo Library |
| Quét toàn bộ thư viện bằng API trực tiếp | MediaStore permissions theo OS/target, có partial access | PhotoKit `.readWrite`, trạng thái `.limited` |
| Chỉ lưu ảnh vào thư viện | MediaStore hoặc API tương ứng, theo scoped storage | PhotoKit `.addOnly` nếu dùng API cần authorization |
| Chọn PDF/document | SAF `ACTION_OPEN_DOCUMENT`/`GetContent` | `UIDocumentPickerViewController`/SwiftUI `fileImporter` |
| Upload ảnh lên report | Backend AuthN/AuthZ, độc lập quyền camera | Backend AuthN/AuthZ, độc lập quyền Photos |

**Không lạm dụng quyền:** Thao tác system picker không phải cái cớ để khai báo `MANAGE_EXTERNAL_STORAGE` hoặc xin `READ_MEDIA_IMAGES` toàn bộ theo thói quen.

## 6. Android: cấu hình tối thiểu cho camera custom

Nếu dùng CameraX/Camera2, ứng dụng thường khai báo:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission
        android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application
        android:label="FieldReports">
        <!-- Activity, FileProvider nếu dùng system camera,
             cùng các thành phần khác của ứng dụng. -->
    </application>
</manifest>
~~~

`android:required="false"` phù hợp nếu FieldReports **vẫn có thể hoạt động** trên thiết bị không có camera, nhờ cách nhập ghi chú hoặc chọn ảnh sẵn có. Kiểm tra package manager/hardware capability trước khi hiển thị chức năng.

### 6.1. `CAMERA` là quyền nguy hiểm trên Android

Thêm `<uses-permission>` **không tự cấp quyền camera**. Trước khi dùng CameraX/Camera2, kiểm tra và xin quyền runtime ở thời điểm người dùng chọn chụp.

Khi chỉ dùng **system camera intent**, Android có thể cho phép caller chụp ảnh **không cần xin CAMERA**, miễn app không tự thao tác camera API; tuy nhiên nếu app **đã khai báo** CAMERA mà chưa được cấp, một số camera-intent flows có thể dẫn tới `SecurityException` theo contract. Đừng khai báo quyền camera vô cớ cho app chỉ giao chụp cho ứng dụng camera khác. Kiểm thử trên OS và camera providers mục tiêu.

### 6.2. Không khai báo quyền media rộng nếu chỉ dùng Photo Picker

Nếu app không đọc trực tiếp toàn thư viện qua MediaStore, Photo Picker giúp tránh xin quyền rộng. Android 13 có nhóm `READ_MEDIA_IMAGES`/`READ_MEDIA_VIDEO` cho trường hợp truy cập media tương ứng; Android 14 có mô hình selected photo access. Những quyền này **không cần thiết cho mỗi thao tác PickVisualMedia thông thường**.

## 7. Android: hỏi camera permission bằng Activity Result API

Ví dụ Fragment chỉ gọi permission request khi người dùng bấm **Chụp ảnh trong app**:

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

private val askCamera =
    registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            startCustomCameraIfViewActive()
        } else {
            showCameraDeniedAndOfferPicker()
        }
    }

fun onCustomCaptureClicked() {
    val permitted = ContextCompat.checkSelfPermission(
        requireContext(),
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED

    if (permitted) {
        startCustomCameraIfViewActive()
    } else {
        // Hiển thị rationale khi framework/UI yêu cầu,
        // rồi chỉ launch sau hành động của người dùng.
        askCamera.launch(Manifest.permission.CAMERA)
    }
}
~~~

Đây là **mảnh code đặt trong Fragment**, không phải file Kotlin độc lập. `startCustomCameraIfViewActive` và `showCameraDeniedAndOfferPicker` là hàm ứng dụng cần triển khai.

### 7.1. Khi người dùng từ chối

- Không tự lặp request khi `onResume()`.
- Giữ report draft còn nguyên.
- Cho chọn ảnh qua picker hoặc chỉ nhập mô tả.
- Có thể nêu cách mở Settings nếu user chủ động muốn bật lại.
- Không suy từ `shouldShowRequestPermissionRationale() == false` rằng user chắc chắn chưa từng hỏi hoặc đã chọn “không hỏi lại”; nhiều trạng thái cùng trả false.

### 7.2. Khi người dùng bật lại quyền trong Settings

Đọc lại OS permission state khi user quay lại, nhưng **không tự mở camera hoặc upload** nếu họ không còn ở luồng thao tác tương ứng.

## 8. Android CameraX: khi nào đáng tự dựng camera?

**CameraX** hỗ trợ các use cases như `Preview`, `ImageCapture`, `ImageAnalysis`, `VideoCapture` và gắn vào lifecycle owner. Nó phù hợp khi cần:

- Preview bên trong màn hình report.
- Overlay khung công trình, mã QR, hướng dẫn căn ảnh.
- Chụp liên tiếp và áp preset nhất quán.
- Kết hợp OCR/scan theo pipeline do app kiểm soát.
- Kiểm soát flash/torch, hướng ống kính, focus/exposure trong khả năng hỗ trợ.
- Đồng nhất hành vi một cách có kiểm thử hơn so với gọi nhiều ứng dụng camera bên ngoài.

**Chi phí:** tự quản quyền, preview, camera resource, xoay màn hình, luồng background, callback, hardware heterogeneity và performance. Nếu chỉ chụp một ảnh hiếm khi dùng, system camera UI có thể đơn giản hơn.

### 8.1. Ba use cases hay nhầm

| CameraX use case | Vai trò |
| --- | --- |
| `Preview` | Hiển thị luồng xem trước |
| `ImageCapture` | Chụp ảnh và lưu file/in-memory output |
| `ImageAnalysis` | Nhận từng frame để phân tích; phải đóng `ImageProxy` đúng hạn |

**Đừng để ImageAnalysis giữ frame không đóng**: analyzer có thể tắc, preview/capture chậm và tăng memory pressure. Nếu không cần phân tích realtime, không gắn `ImageAnalysis` chỉ để lấy thumbnail.

## 9. Android: CameraX Preview và ImageCapture

Ví dụ Fragment dùng một layout giả định có `PreviewView` với ID `previewView`; dự án cần dependencies CameraX tương ứng:

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import android.view.View
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.fragment.app.Fragment
import java.io.File

class CaptureFragment : Fragment(R.layout.fragment_capture) {

    private var imageCapture: ImageCapture? = null
    private var previewView: PreviewView? = null

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)
        previewView = view.findViewById(R.id.previewView)
        // Chỉ bind khi CAMERA đã được cấp và user đang chụp.
        if (hasCameraPermission()) bindCameraUseCases()
    }

    private fun hasCameraPermission(): Boolean =
        ContextCompat.checkSelfPermission(
            requireContext(),
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

    private fun bindCameraUseCases() {
        val context = requireContext()
        val future = ProcessCameraProvider.getInstance(context)

        future.addListener({
            if (view == null ||
                !viewLifecycleOwner.lifecycle.currentState
                    .isAtLeast(
                        androidx.lifecycle.Lifecycle.State.STARTED
                    )
            ) {
                return@addListener
            }
            if (!hasCameraPermission()) return@addListener

            try {
                val provider = future.get()
                val preview = Preview.Builder().build()
                val capture = ImageCapture.Builder()
                    .setCaptureMode(
                        ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY
                    )
                    .build()

                val target = previewView ?: return@addListener
                preview.setSurfaceProvider(target.surfaceProvider)

                // Chỉ unbindAll nếu coordinator độc quyền quản lý
                // use cases này, tránh ngắt camera module khác.
                provider.unbindAll()
                provider.bindToLifecycle(
                    viewLifecycleOwner,
                    CameraSelector.DEFAULT_BACK_CAMERA,
                    preview,
                    capture
                )
                imageCapture = capture
            } catch (error: Exception) {
                showCameraError(error)
            }
        }, ContextCompat.getMainExecutor(context))
    }

    fun captureToPrivateTemp() {
        val capture = imageCapture ?: return
        if (!hasCameraPermission()) return

        val file = File(
            requireContext().cacheDir,
            "capture-" + java.util.UUID.randomUUID() + ".jpg"
        )
        val options =
            ImageCapture.OutputFileOptions.Builder(file).build()

        capture.takePicture(
            options,
            ContextCompat.getMainExecutor(requireContext()),
            object : ImageCapture.OnImageSavedCallback {
                override fun onImageSaved(
                    output: ImageCapture.OutputFileResults
                ) {
                    importCapturedFile(file)
                }

                override fun onError(
                    exception:
                        androidx.camera.core.ImageCaptureException
                ) {
                    file.delete()
                    showCameraError(exception)
                }
            }
        )
    }

    override fun onDestroyView() {
        imageCapture = null
        previewView = null
        super.onDestroyView()
    }

    private fun importCapturedFile(file: File) {
        // Verify -> copy/move into durable app-private staging
        // -> local transaction + report outbox.
    }

    private fun showCameraError(error: Throwable) {
        // UI error state + picker fallback.
    }
}
~~~

**Đây là skeleton giảng dạy**, cần layout/ID, dependency, điều phối permission và ViewModel thực. Một số chi tiết listener/cleanup phải thích nghi với Fragment lifecycle của dự án. Khi callback lưu ảnh đến sau khi màn hình bị destroy, **không** gọi UI cũ vô điều kiện; nên giao import file cho repository bền vững. `cacheDir` có thể bị OS dọn, nên **không được xem là lưu trữ cuối cùng của bản nháp**.

### 9.1. Tránh gọi `unbindAll()` tùy tiện

Nếu nhiều màn hình/module cùng dùng ProcessCameraProvider, `unbindAll()` có thể ảnh hưởng use case khác. Nên có một camera coordinator độc quyền trong flow hoặc unbind đúng use cases thuộc owner.

### 9.2. Không coi callback lưu file là upload thành công

`onImageSaved` chứng minh CameraX đã ghi output theo API; app vẫn phải:

1. Kiểm tra file tồn tại, length/dimensions/format.
2. Import vào staging bền vững gắn owner.
3. Tạo attachment record và outbox transaction.
4. Hiển thị “Đã lưu trên thiết bị”.
5. Khi có mạng và đúng account, upload/finalize; chỉ sau ACK mới “Đã đồng bộ”.

## 10. CameraX: lifecycle, rotation và tài nguyên

Camera resource khan hiếm. Hệ thống có thể ngắt camera khi app vào nền hoặc ứng dụng khác cần camera.

- Bind CameraX vào `LifecycleOwner` phù hợp màn hình hoặc use case.
- Đừng giữ `Activity` cũ trong singleton camera.
- Tạm dừng/đóng capture theo lifecycle; tránh start camera khi màn hình không hiện.
- Xử lý camera permission revoke trong Settings, privacy toggle và `SecurityException`/camera unavailable.
- Khi thiết bị xoay, không tự tạo nhiều provider/binding cùng lúc.
- `targetRotation` của ImageCapture và preview transform có thể cần cập nhật theo display/sensor orientation.
- Với CameraX PreviewView, `ScaleType` có thể **crop** preview; file capture có thể có khung hình khác preview.
- Flash/torch không bảo đảm có trên mọi camera, cần capability check.
- Chụp khi camera chưa bound hoặc đang đóng phải trả UI trạng thái rõ.
- Nếu app chụp trong chuyến công tác không có mạng, capture vẫn nên hoạt động; chỉ server sync phải chờ.

### 10.1. Backpressure và ImageAnalysis

Nếu thêm OCR realtime:

~~~text
Camera frame → analyzer
    → parse/infer
    → publish state
    → imageProxy.close()
~~~

Analyzer phải giới hạn CPU/memory, xử lý frame drop, cancellation và không giữ raw images không cần thiết. Nếu dùng `STRATEGY_KEEP_ONLY_LATEST`, frame cũ có thể bị bỏ, không nên dùng để đảm bảo ghi lại **mọi frame**.

## 11. Android: system camera thông qua TakePicture

`ActivityResultContracts.TakePicture` giúp ứng dụng **cung cấp URI đích** và nhờ camera activity tạo ảnh rồi trả Boolean kết quả. Nó khác `TakePicturePreview` trả thumbnail Bitmap không phù hợp để lưu ảnh độ phân giải đầy đủ.

~~~mermaid
sequenceDiagram
    actor U as User
    participant APP as FieldReports
    participant FP as FileProvider
    participant CAMERA as Camera app
    participant DB as Local repository
    U->>APP: Chọn "Chụp bằng camera hệ thống"
    APP->>FP: Chuẩn bị app-private file + content Uri
    APP->>CAMERA: ActivityResult TakePicture(uri)
    CAMERA->>FP: Ghi ảnh vào Uri được cấp
    CAMERA-->>APP: result=true / false
    alt success và file hợp lệ
        APP->>DB: Verify, import + attachment/outbox
        DB-->>APP: Local commit OK
    else cancel/error/file invalid
        APP->>APP: Dọn file tạm, giữ form
    end
~~~

**Điều kiện:** App phải chuẩn bị URI mà camera có quyền ghi theo hợp đồng; không truyền file path private trực tiếp cho app khác. `FileProvider` cần manifest provider + XML paths cấu hình trong dự án.

### 11.1. `content://` và FileProvider

Một `FileProvider` ví dụ:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="${applicationId}.fileprovider"
    android:exported="false"
    android:grantUriPermissions="true">

    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/camera_file_paths" />
</provider>
~~~

XML `camera_file_paths.xml` phải khai báo **đúng thư mục output được dùng**, có phạm vi tối thiểu; ví dụ:

~~~xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path name="capture" path="camera_capture/" />
</paths>
~~~

Đường dẫn là mẫu kiến trúc trong tài liệu, không yêu cầu tạo file XML này trong repo bài học. Trong ứng dụng thực, chỉ cho camera provider ghi URI cụ thể cần thiết; không mở toàn bộ thư mục riêng ra ngoài.

## 12. Kotlin: TakePicture với URI an toàn

Ví dụ Fragment dùng `FileProvider`, lưu state URI đủ để xử lý kết quả:

~~~kotlin
import android.net.Uri
import android.os.Bundle
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import androidx.fragment.app.Fragment
import java.io.File
import java.util.UUID

class SystemCaptureFragment :
    Fragment(R.layout.fragment_system_capture) {

    private var pendingPhotoUri: Uri? = null
    private var pendingPhotoPath: String? = null

    private val takePicture = registerForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success ->
        val uri = pendingPhotoUri
        val path = pendingPhotoPath
        pendingPhotoUri = null
        pendingPhotoPath = null

        if (uri != null && path != null && success) {
            // Kiểm tra bytes, dimensions, MIME;
            // nhập ảnh vào staging của đúng report/account.
            importCapturedUri(uri, File(path))
        } else {
            path?.let { File(it).delete() }
            showCaptureCancelled()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pendingPhotoUri =
            savedInstanceState?.getParcelable("captureUri")
        pendingPhotoPath =
            savedInstanceState?.getString("capturePath")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putParcelable("captureUri", pendingPhotoUri)
        outState.putString("capturePath", pendingPhotoPath)
        super.onSaveInstanceState(outState)
    }

    fun onCaptureClicked() {
        val dir = File(requireContext().cacheDir, "camera_capture")
        check(dir.exists() || dir.mkdirs())

        val output = File(dir, "photo-" + UUID.randomUUID() + ".jpg")
        val uri = FileProvider.getUriForFile(
            requireContext(),
            requireContext().packageName + ".fileprovider",
            output
        )

        pendingPhotoUri = uri
        pendingPhotoPath = output.absolutePath
        takePicture.launch(uri)
    }

    private fun importCapturedUri(uri: Uri, file: File) {
        // Đây mới là bước có bytes, chưa phải server ACK.
    }

    private fun showCaptureCancelled() {
        // Không xóa report draft, không tự mở camera lại.
    }
}
~~~

**Cần hoàn thiện trong production:**

- Một số behavior lưu/khôi phục URI khác giữa camera apps; lưu pending intent trong `SavedStateHandle` hoặc durable pending-capture record nếu cần chống process death.
- `onSaveInstanceState` chỉ hỗ trợ một phần lifecycle; OS kill và camera app chạy ngoài process có thể đòi recovery path riêng.
- Dọn orphaned temp files có kiểm soát; không xóa file nếu vẫn đang được camera ghi.
- `FileProvider` và XML path phải khớp.
- Kiểm tra thiết bị có camera activity phù hợp; xử lý `ActivityNotFoundException`/`SecurityException` và lỗi output.
- Không xem Boolean `true` là file chắc chắn hợp lệ: phải validate dung lượng, MIME và decode.
- Nếu camera app không đáp ứng contract trên thiết bị mục tiêu, cung cấp fallback.

### 12.1. Vì sao không dùng TakePicturePreview để lưu nguyên ảnh?

`TakePicturePreview` thường trả một **thumbnail Bitmap**; độ phân giải thấp, có thể không chứa chất lượng đủ để kiểm chứng chi tiết công trình. Khi cần ảnh đầy đủ, cung cấp output URI qua `TakePicture`.

## 13. System camera: những giới hạn giao diện cần chấp nhận

Khi giao camera cho một activity/ứng dụng khác:

- UI, màn hình chụp và một phần behavior thuộc camera provider.
- Không kiểm soát đầy đủ flash, exposure, aspect ratio, camera switching và màn hình xác nhận.
- Kết quả có thể bị cancel, không có provider hoặc provider lỗi.
- URI đã cấp có thể chỉ có quyền theo intent; đừng dựa vào quyền truy cập vô hạn của bên thứ ba.
- Camera app có thể tạo ảnh khác định dạng/metadata mong đợi.
- Android system camera có thể nằm ngoài task/process; app phải xử lý recreation.
- Không nên dùng đường này cho yêu cầu chụp realtime liên tục và xử lý từng frame.

**Khi cần bảo đảm UX nhất quán** hoặc chụp nhiều ảnh với cùng overlay, CameraX thường phù hợp hơn dù tốn nhiều công phát triển hơn.

## 14. Android Photo Picker: chọn ảnh có sẵn với quyền hẹp

Android Photo Picker được thiết kế để người dùng chọn ảnh/video mà không cần cấp cho app quyền đọc toàn thư viện. API Jetpack Activity Result giúp xử lý các cấu hình OS/provider được hỗ trợ.

~~~kotlin
import android.net.Uri
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

private val pickExistingImage =
    registerForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        if (uri == null) {
            onUserCancelledSelection()
        } else {
            importPickedUri(uri)
        }
    }

fun onChooseExistingPhoto() {
    pickExistingImage.launch(
        PickVisualMediaRequest(
            ActivityResultContracts.PickVisualMedia.ImageOnly
        )
    )
}
~~~

Các hàm `importPickedUri` và `onUserCancelledSelection` là thành phần ứng dụng. **Đừng hỏi `READ_MEDIA_IMAGES` ngay trước picker chỉ vì đó là ảnh**.

### 14.1. Photo Picker và fallback

Activity Result contract có thể dùng hệ thống photo picker hoặc fallback theo phiên bản Android/Jetpack/phần mềm có sẵn. Không giả định mọi thiết bị đều có cùng một UI hoặc chính sách URI. Dùng AndroidX Activity API tương thích, kiểm thử trên OS/thiết bị mục tiêu và xử lý trường hợp provider không có kết quả.

### 14.2. Quyền chọn ảnh không tự là upload consent

Người dùng chọn ảnh để xem trước; ứng dụng không nên âm thầm gửi lên server trước khi form xác nhận theo luồng sản phẩm và privacy notice.

## 15. Android: chọn nhiều ảnh/video và giới hạn số lượng

Nếu người dùng cần chọn nhiều ảnh, có thể dùng `PickMultipleVisualMedia` với giới hạn theo UI:

~~~kotlin
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

private val pickSeveral =
    registerForActivityResult(
        ActivityResultContracts.PickMultipleVisualMedia(5)
    ) { uris ->
        // Validate từng URI. Có thể nhận ít hơn 5
        // hoặc danh sách rỗng khi user hủy.
        if (uris.isNotEmpty()) {
            importSelectedItems(uris)
        }
    }

fun onAddUpToFiveImages() {
    pickSeveral.launch(
        PickVisualMediaRequest(
            ActivityResultContracts.PickVisualMedia.ImageOnly
        )
    )
}
~~~

**Lưu ý:** Giới hạn hiển thị và behavior có thể phụ thuộc picker/fallback. App vẫn phải xác minh số lượng, kích thước, loại và tổng dung lượng ở **tầng import** và **backend**.

### 15.1. Khi người dùng chọn video

- Không dùng decoder ảnh để xử lý video.
- Cần giới hạn duration/file size và codec hỗ trợ.
- Tạo thumbnail có giới hạn tài nguyên.
- Tránh load toàn bộ video vào RAM.
- Nếu upload lớn, xem cơ chế background transfer/resumable upload với đúng quyền và state.
- Hiển thị rõ video đang tải/chờ đồng bộ; không đánh dấu hoàn thành khi mới có file local.

## 16. Android: URI không đồng nghĩa đường dẫn ổ đĩa

Các URI từ Photo Picker/Storage Access Framework thường có dạng:

~~~text
content://some.authority/media/...
content://documents.provider/document/...
~~~

Đừng cố:

~~~text
uri.path → File(path) → đọc trực tiếp
~~~

và cho rằng sẽ đúng. URI có thể đại diện nội dung do provider bên ngoài cung cấp, cloud-backed asset hoặc dữ liệu cấp quyền tạm.

**Đúng:** Mở qua `ContentResolver`, đọc stream/file descriptor theo API được cấp và copy vào app-private staging nếu cần xử lý sau khi quyền URI hết hạn.

### 16.1. Mẫu import theo streaming

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.io.IOException

@Throws(IOException::class)
fun copyContentUriToPrivateFile(
    resolver: ContentResolver,
    source: Uri,
    target: File,
    maxBytes: Long
): Long {
    var total = 0L
    val input = resolver.openInputStream(source)
        ?: throw IOException("Cannot open selected content")

    try {
        input.use { from ->
            target.outputStream().use { to ->
                val buffer = ByteArray(64 * 1024)

                while (true) {
                    val n = from.read(buffer)
                    if (n < 0) break

                    total += n
                    if (total > maxBytes) {
                        throw IOException("Selected content exceeds limit")
                    }
                    to.write(buffer, 0, n)
                }
            }
        }
        return total
    } catch (error: Exception) {
        target.delete()
        throw error
    }
}
~~~

Đây là **streaming copy có giới hạn tổng số bytes**, không phải pipeline validation hoàn chỉnh. Sau import cần xác minh magic bytes, MIME, kích thước ảnh, metadata, account scope và transaction. Target nên là file tạm có ID ngẫu nhiên, đặt trong app-private directory. Không đặt `maxBytes` quá lớn rồi mở decoding vô hạn.

### 16.2. `ContentResolver.getType(uri)` chỉ là gợi ý

Provider có thể trả MIME không đúng hoặc null; một file có đuôi `.jpg` vẫn có thể chứa dữ liệu khác. Server và client phải kiểm tra nội dung thực trước khi xử lý an toàn.

### 16.3. Quyền URI dài hạn

Một số URI từ `ACTION_OPEN_DOCUMENT` có thể hỗ trợ **persistable URI permission** khi app nhận đúng grant flags và gọi `takePersistableUriPermission`. Đối với Photo Picker, khả năng/quy trình giữ quyền dài hạn tùy contract phiên bản picker/API. **Không gọi `takePersistableUriPermission` mù cho mọi URI**; một số provider không hỗ trợ và sẽ ném `SecurityException`.

Nếu cần sử dụng ảnh sau app restart hoặc vài ngày offline, cách bền vững thường là **copy nội dung đã chọn vào private storage ngay khi còn quyền** và lưu attachment metadata trong DB.

## 17. Android: Photo Picker khác SAF và MediaStore

| Cơ chế | Mục đích | Trách nhiệm chính |
| --- | --- | --- |
| **Photo Picker** | Chọn ảnh/video có sẵn | URI của mục được chọn, import vào staging |
| **ACTION_GET_CONTENT** | Chọn nội dung từ providers phù hợp | Quyền tạm, xử lý URI theo provider |
| **ACTION_OPEN_DOCUMENT** | Chọn document và có khả năng giữ URI quyền dài hạn theo contract | Persistable permissions nếu được hỗ trợ |
| **ACTION_CREATE_DOCUMENT** | Tạo tài liệu/tệp ở vị trí người dùng chọn | Ghi qua URI đích, không tự mở thư viện |
| **MediaStore** | Liệt kê/truy cập/lưu media theo API và permission model | Scoped storage, media permission, content URI |
| **App-private storage** | Lưu file nội bộ ứng dụng | Backup, encryption, retention, disk quota |

Nếu FieldReports chỉ cần **thêm 3 ảnh vào một báo cáo**, Photo Picker là lựa chọn tự nhiên. Nếu cần **đồng bộ toàn bộ ảnh trong album**, đó là use case truy cập thư viện rộng, cần xem quyền riêng tư/OS/target và các giới hạn partial access.

### 17.1. Android 13/14 trở lên

- Android 13 giới thiệu các quyền media granular như `READ_MEDIA_IMAGES`.
- Android 14 hỗ trợ Selected Photos Access với điều kiện và flow tương ứng.
- Photo Picker giúp giảm nhu cầu quản lý các quyền thư viện rộng khi chỉ cần mục người dùng chọn.
- Cần đối chiếu `targetSdkVersion`, phiên bản AndroidX và thiết bị, không chép permission boilerplate từ ứng dụng cũ.

## 18. Chọn nơi lưu ảnh: cache, private files hay MediaStore?

| Nơi lưu | Nên dùng cho | Điều cần nhớ |
| --- | --- | --- |
| `cacheDir`/temporary | Output trung gian, ảnh preview tạm | Có thể bị OS dọn, không phải bảo đảm giữ offline draft |
| App-private `filesDir` | Attachment staging bền vững của ứng dụng | Có quota, backup và encryption policy |
| Encrypted private storage | Ảnh nhạy cảm của report | Quản lý khóa, khóa thiết bị, backup/restore |
| MediaStore/shared library | Ảnh người dùng muốn lưu vào thư viện hệ thống | Không mặc định nhân bản mọi ảnh nhạy cảm |
| Cloud provider URI | Nội dung chọn từ Documents/Photos provider | Có thể cần mạng để đọc, grant có thể hết |

**Quy tắc:** Sau khi lấy ảnh từ camera/picker, **import vào app-private staging** của đúng report và account. Chỉ ghi vào thư viện chung nếu sản phẩm có chức năng **“Lưu vào ảnh của tôi”** và người dùng thực sự muốn.

### 18.1. Storage quota và orphan cleanup

Chụp 50 ảnh 12 MP có thể tạo hàng trăm MB. Cần:

- Giới hạn số ảnh/kích thước trước và sau encode.
- Kiểm tra bộ nhớ trống, write errors.
- Dọn file tạm **không còn operation/draft tham chiếu**.
- Không xóa file đang upload hoặc còn cần retry.
- Tách file staging chưa upload với file server đã xác nhận.
- Có chính sách retention theo tài khoản/tenant.

## 19. iOS: ba con đường tương ứng

| Nhu cầu | API iOS | Đặc điểm |
| --- | --- | --- |
| Custom camera trong app | `AVCaptureSession`, `AVCapturePhotoOutput`, preview layer | Toàn quyền thiết kế luồng, trách nhiệm lifecycle và quyền camera |
| Giao diện camera do hệ thống cung cấp | `UIImagePickerController(sourceType: .camera)` | Đơn giản hơn custom, còn API/lifecycle của UIKit |
| Chọn ảnh/video có sẵn | `PhotosPicker` (SwiftUI), `PHPickerViewController` (UIKit) | Cho chọn asset mà không yêu cầu đọc toàn thư viện |
| Chọn PDF/document | `fileImporter`/`UIDocumentPickerViewController` | Dữ liệu document provider, security-scoped URL |
| PhotoKit truy vấn thư viện | `PHPhotoLibrary`, `PHAsset` | Cần đúng authorization, xử lý limited/addOnly |

**Đừng nhầm** `UIImagePickerController` camera UI với `PhotosPicker`: cái đầu tạo ảnh mới từ camera; cái sau mở thư viện đã có.

### 19.1. Availability

- SwiftUI `PhotosPicker` có trên iOS 16+.
- UIKit `PHPickerViewController` có từ iOS 14+.
- Custom AVFoundation và `UIImagePickerController` có availability/giới hạn riêng.
- Khi hỗ trợ iOS cũ hoặc đa nền tảng, cần nhánh capability/availability chính xác thay vì tự giả định mọi thiết bị dùng API mới nhất.

## 20. iOS: Info.plist và các quyền nên khai báo

Nếu app **mở camera** trực tiếp hoặc qua UIImagePickerController camera, cần purpose string:

~~~xml
<key>NSCameraUsageDescription</key>
<string>Chụp ảnh hiện trường để đính kèm biên bản bạn tạo.</string>
~~~

Nếu ghi video **có âm thanh**, microphone cũng cần purpose string và authorization tương ứng:

~~~xml
<key>NSMicrophoneUsageDescription</key>
<string>Ghi âm thanh khi bạn chủ động quay video hiện trường.</string>
~~~

**Không tự khai báo `NSPhotoLibraryUsageDescription` chỉ để sử dụng PhotosPicker/PHPicker** nếu ứng dụng không truy cập PhotoKit rộng hay API khác yêu cầu mô tả. Khi trực tiếp dùng PhotoKit để đọc thư viện, `NSPhotoLibraryUsageDescription` và trạng thái authorization thích hợp có thể bắt buộc. Với write-only/add-only API, xem `NSPhotoLibraryAddUsageDescription`.

### 20.1. Purpose string không phải authorization

Có key trong Info.plist không có nghĩa user đã cấp camera; muốn dùng AVFoundation, cần đọc `AVCaptureDevice.authorizationStatus(for: .video)` và xin quyền nếu `.notDetermined`.

### 20.2. Trạng thái bị hạn chế

iOS camera có thể `.notDetermined`, `.authorized`, `.denied`, `.restricted`. `restricted` có thể do policy/device controls; không hướng người dùng “bật trong Settings” như thể chắc chắn làm được.

## 21. Swift: xin quyền camera có kiểm tra trạng thái

~~~swift
import AVFoundation
import Foundation

enum CameraAccess: Sendable {
    case allowed
    case denied
    case restricted
    case unavailable
}

@MainActor
func requestCameraForUserCapture() async -> CameraAccess {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .allowed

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
        return granted ? .allowed : .denied

    @unknown default:
        return .unavailable
    }
}
~~~

**Chỉ gọi** khi người dùng chủ động bấm “Chụp ảnh” và UI đang cần camera. Với `.denied`/`.restricted`, cho chọn ảnh có sẵn hoặc bỏ qua ảnh. Hàm chưa mở camera, chưa kiểm tra hardware và không quản lý `AVCaptureSession`.

### 21.1. Không để permission callback tự chụp ảnh sau khi màn hình đóng

Sau `await`, cần kiểm tra flow/scene/report binding còn hợp lệ. Nếu người dùng đổi report hoặc logout trong lúc OS prompt, không được tự mở camera để lưu vào report cũ hoặc report của người khác.

## 22. iOS PhotosPicker: chọn ảnh bằng SwiftUI

Ví dụ cho **iOS 16+**, chỉ chọn một ảnh, tải bytes cho ảnh tương đối nhỏ để minh họa:

~~~swift
import PhotosUI
import SwiftUI

struct ReportPhotoPicker: View {
    @State private var selected: PhotosPickerItem?
    @State private var status = "Chưa chọn ảnh"

    var body: some View {
        VStack {
            PhotosPicker(
                selection: $selected,
                matching: .images
            ) {
                Label(
                    "Chọn ảnh có sẵn",
                    systemImage: "photo.on.rectangle"
                )
            }

            Text(status)
                .accessibilityLabel(status)
        }
        .task(id: selected) {
            guard let item = selected else { return }

            do {
                guard let data = try await item.loadTransferable(
                    type: Data.self
                ) else {
                    status = "Không đọc được ảnh đã chọn"
                    return
                }

                // Với ảnh lớn, dùng file-backed Transferable
                // hoặc pipeline streaming để tránh Data khổng lồ.
                try await importSelectedImageData(data)
                status = "Đã lưu ảnh trên thiết bị"
            } catch is CancellationError {
                // View/report đổi; không commit vào phiên đã đóng.
            } catch {
                status = "Không nhập được ảnh. Hãy thử lại."
            }
        }
    }

    private func importSelectedImageData(
        _ data: Data
    ) async throws {
        // Validate length/format/dimensions.
        // Copy into app-private durable storage.
        // DB transaction: attachment + outbox + account scope.
    }
}
~~~

**Giới hạn quan trọng:**

- `Data` có thể tiêu thụ nhiều bộ nhớ; với ảnh lớn/video cần file-backed representation hoặc streaming.
- `.task(id:)` gắn với UI lifecycle; một tác vụ đã kết thúc/suspend cần được quản lý ở repository theo nhu cầu. Đừng dùng view task làm nơi duy nhất giữ bản nháp.
- `loadTransferable` có thể cần tải asset từ iCloud, lỗi/timeout hoặc user hủy.
- Mặc dù code minh họa gọi import async, production phải kiểm tra account/report generation **ngay trước local commit**, không dùng current account sau khi người dùng đổi phiên.
- Không log nội dung `Data` hoặc ảnh người dùng chọn.
- Tính năng system picker không tự là chấp thuận gửi ảnh lên server.

## 23. UIKit PHPickerViewController cho ứng dụng không dùng SwiftUI

`PHPickerViewController` cho phép user chọn assets trong thư viện với UI hệ thống mà ứng dụng không cần quyền đọc toàn bộ PhotoKit chỉ để nhận những mục đã chọn.

Ví dụ triển khai tối giản:

~~~swift
import PhotosUI
import UIKit

final class PhotoSelectController:
    UIViewController,
    PHPickerViewControllerDelegate {

    func presentPicker() {
        var config = PHPickerConfiguration()
        config.filter = .images
        config.selectionLimit = 3  // Tối đa ba ảnh.

        let picker = PHPickerViewController(
            configuration: config
        )
        picker.delegate = self
        present(picker, animated: true)
    }

    func picker(
        _ picker: PHPickerViewController,
        didFinishPicking results: [PHPickerResult]
    ) {
        picker.dismiss(animated: true)

        guard !results.isEmpty else {
            return // User hủy hoặc không chọn.
        }

        for result in results {
            let provider = result.itemProvider
            guard provider.canLoadObject(
                ofClass: UIImage.self
            ) else {
                continue
            }

            // Ví dụ minh họa cho ảnh nhỏ.
            // Production ưu tiên file representations,
            // bounded concurrency và account generation checks.
            provider.loadObject(ofClass: UIImage.self) {
                [weak self] object, error in
                guard let image = object as? UIImage,
                      error == nil else { return }

                DispatchQueue.main.async {
                    self?.displayTemporaryPreview(image)
                }
            }
        }
    }

    private func displayTemporaryPreview(_ image: UIImage) {
        // Preview chỉ trong UI, không phải durable staging.
    }
}
~~~

**Lưu ý:** `PHPickerConfiguration()` không nhất thiết mở cùng thư viện/configuration như khi truyền một `PHPhotoLibrary`; chọn config theo nhu cầu. Dùng `NSItemProvider` file representation phù hợp khi cần lưu media lớn hoặc giữ metadata định dạng gốc. Mẫu chỉ minh họa UI, **chưa** hoàn chỉnh local import/outbox và kiểm soát callback sau dismiss.

### 23.1. Không nhầm `NSItemProvider` với file path vĩnh viễn

Item provider có thể trả file URL tạm, chỉ hợp lệ trong thời gian callback/cấp quyền. Nếu cần dùng sau, **copy vào app-owned storage trong thời hạn còn quyền**. Đừng lưu một URL tạm vào SQLite rồi kỳ vọng vài ngày sau còn đọc được.

## 24. iOS: camera do hệ thống cung cấp qua UIImagePickerController

Nếu sản phẩm chỉ cần UI camera phổ thông và không cần custom preview, UIKit cung cấp `UIImagePickerController` với `sourceType = .camera` trên thiết bị hỗ trợ.

~~~swift
import UIKit

final class SystemCameraController:
    UIViewController,
    UIImagePickerControllerDelegate,
    UINavigationControllerDelegate {

    func openSystemCameraUI() {
        guard UIImagePickerController.isSourceTypeAvailable(
            .camera
        ) else {
            showCameraUnavailable()
            return
        }

        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.mediaTypes = ["public.image"]
        picker.delegate = self
        present(picker, animated: true)
    }

    func imagePickerController(
        _ picker: UIImagePickerController,
        didFinishPickingMediaWithInfo info:
            [UIImagePickerController.InfoKey: Any]
    ) {
        picker.dismiss(animated: true)

        guard let image =
            info[.originalImage] as? UIImage else {
            return
        }

        // Preview/encode/validate/import to app-private staging.
        // Không lưu UIImage RAM làm bản nháp bền vững.
        importCapturedImage(image)
    }

    func imagePickerControllerDidCancel(
        _ picker: UIImagePickerController
    ) {
        picker.dismiss(animated: true)
    }

    private func importCapturedImage(_ image: UIImage) {
        // Tối ưu encoding/metadata/size trong repository.
    }

    private func showCameraUnavailable() {
        // Đề xuất PhotosPicker hoặc nhập mô tả.
    }
}
~~~

**Đây là UIKit camera UI do hệ thống cung cấp, không phải AVFoundation custom camera và không phải trình chọn thư viện.** Cần `NSCameraUsageDescription`, OS authorization behavior phù hợp và xử lý khi thiết bị không có camera. Không dựa vào UIImagePickerController `.photoLibrary` như lựa chọn mới khi PhotosPicker/PHPicker có mô hình privacy tốt hơn.

### 24.1. Nếu chỉ cần chụp một ảnh

UIImagePickerController thường tiết kiệm thời gian so với dựng `AVCaptureSession` riêng. Nhưng khi muốn khung căn chỉnh, camera analysis hoặc điều chỉnh pipeline, hệ thống UI này khó đáp ứng.

## 25. iOS AVFoundation: khi nào dùng custom camera?

Với camera riêng, các thành phần cốt lõi gồm:

- `AVCaptureDevice`: chọn thiết bị camera và kiểm tra khả năng.
- `AVCaptureDeviceInput`: đưa camera vào session.
- `AVCaptureSession`: kết nối input/output.
- `AVCaptureVideoPreviewLayer`: hiển thị preview trong một layer UI.
- `AVCapturePhotoOutput`: chụp ảnh và nhận callback.
- `AVCapturePhotoCaptureDelegate`: nhận ảnh, lỗi, metadata.
- Serial session queue: cấu hình và `startRunning()`/`stopRunning()` ngoài main thread theo quy tắc AVFoundation.

~~~mermaid
flowchart LR
    AUTH["Camera authorization"] --> DEVICE["AVCaptureDevice"]
    DEVICE --> INPUT["AVCaptureDeviceInput"]
    INPUT --> SESSION["AVCaptureSession"]
    SESSION --> PREVIEW["AVCaptureVideoPreviewLayer"]
    SESSION --> PHOTO["AVCapturePhotoOutput"]
    PHOTO --> DELEGATE["AVCapturePhotoCaptureDelegate"]
    DELEGATE --> VALIDATE["Validate + app-private staging"]
    VALIDATE --> OUTBOX["Attachment DB + offline outbox"]
~~~

### 25.1. Swift: skeleton AVFoundation

~~~swift
import AVFoundation
import Foundation

final class CustomCameraEngine:
    NSObject, AVCapturePhotoCaptureDelegate {

    let session = AVCaptureSession()
    private let photoOutput = AVCapturePhotoOutput()
    private let sessionQueue = DispatchQueue(
        label: "org.example.fieldreports.camera.session"
    )

    func configureAfterPermissionGranted(
        onCompletion: @escaping (Bool) -> Void
    ) {
        sessionQueue.async {
            guard let device =
                AVCaptureDevice.default(
                    .builtInWideAngleCamera,
                    for: .video,
                    position: .back
                ),
                let input =
                    try? AVCaptureDeviceInput(device: device)
            else {
                DispatchQueue.main.async {
                    onCompletion(false)
                }
                return
            }

            self.session.beginConfiguration()
            let canUse =
                self.session.canAddInput(input) &&
                self.session.canAddOutput(self.photoOutput)

            if canUse {
                self.session.addInput(input)
                self.session.addOutput(self.photoOutput)
            }
            self.session.commitConfiguration()

            DispatchQueue.main.async {
                onCompletion(canUse)
            }
        }
    }

    func start() {
        sessionQueue.async {
            if !self.session.isRunning {
                self.session.startRunning()
            }
        }
    }

    func stop() {
        sessionQueue.async {
            if self.session.isRunning {
                self.session.stopRunning()
            }
        }
    }

    func capture() {
        sessionQueue.async {
            guard self.session.isRunning else { return }
            let settings = AVCapturePhotoSettings()
            self.photoOutput.capturePhoto(
                with: settings,
                delegate: self
            )
        }
    }

    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishProcessingPhoto photo: AVCapturePhoto,
        error: Error?
    ) {
        guard error == nil,
              let data = photo.fileDataRepresentation()
        else { return }

        // Gửi data đến repository chuyên trách,
        // không đẩy bytes sang analytics/log.
        _ = data
    }
}
~~~

**Ví dụ không phải engine production**: thiếu preview view/layer, session interruptions, device orientation, photo output options, cấu hình khi dùng lại engine, lifecycle, completion/errors và serial hóa camera access giữa nhiều màn hình. `fileDataRepresentation()` có thể tạo lượng Data lớn; triển khai thực cần xử lý trên queue phù hợp và giải phóng bộ nhớ sớm. Hạn chế setup/start/stop race trong app có nhiều scenes hoặc concurrent requests.

### 25.2. Camera interruption

iOS có thể ngắt capture khi cuộc gọi, chuyển app, nhiệt độ/áp lực tài nguyên hoặc camera được chiếm dụng. Theo dõi notifications/callbacks về interruption/runtime error và phản ánh UI; đừng giữ nút chụp ở trạng thái sẵn sàng khi session không chạy.

## 26. iOS PhotoKit authorization khác PhotosPicker

Đối với các app **truy vấn toàn thư viện trực tiếp** qua `PHAsset`/PhotoKit:

- `PHPhotoLibrary.requestAuthorization(for: .readWrite)` có trạng thái `authorized`, `limited`, `denied`, `restricted`, `notDetermined`.
- `.limited` không tương đương toàn quyền; app chỉ có quyền trên những mục thuộc tập cho phép theo API.
- `.addOnly` dùng cho những flow chỉ thêm nội dung vào Photos, không cần đọc toàn thư viện.
- Purpose strings trong Info.plist phải tương ứng với API thực dùng.

Đối với **PhotosPicker/PHPicker** chỉ chọn mục:

- Không cần PhotoKit full-library access chỉ để nhận những ảnh người dùng chọn.
- Có thể không cần `NSPhotoLibraryUsageDescription` cho chính picker.
- Những ảnh chọn vẫn có thể cần tải từ iCloud/provider, đọc thất bại hoặc chỉ cấp quyền tạm.
- Mọi ảnh chọn phải được import/validate đúng mục đích.

### 26.1. Không xin `.readWrite` để “sửa” lỗi loadTransferable

Nếu PhotosPicker load thất bại do iCloud asset offline hoặc định dạng không hỗ trợ, **xin toàn quyền Photos không mặc định giải quyết được**. Cần thông báo lỗi đúng, thử lại có kiểm soát hoặc chọn nội dung khác.

## 27. iOS: chọn PDF/video bằng document picker

SwiftUI có `fileImporter`, giúp user chọn tệp từ Files/iCloud Drive hoặc document providers.

~~~swift
import SwiftUI
import UniformTypeIdentifiers

struct ReportDocumentSelector: View {
    @State private var showImporter = false

    var body: some View {
        Button("Chọn PDF") {
            showImporter = true
        }
        .fileImporter(
            isPresented: $showImporter,
            allowedContentTypes: [.pdf],
            allowsMultipleSelection: false
        ) { result in
            switch result {
            case .success(let urls):
                guard let url = urls.first else { return }

                let acquired =
                    url.startAccessingSecurityScopedResource()
                defer {
                    if acquired {
                        url.stopAccessingSecurityScopedResource()
                    }
                }

                // Import nội dung đã chọn vào private staging
                // TRONG phạm vi truy cập này; không chỉ lưu URL.
                importSelectedDocument(url)

            case .failure:
                // Hủy hoặc lỗi được xử lý theo UI.
                break
            }
        }
    }

    private func importSelectedDocument(_ url: URL) {
        // Đọc/copy file an toàn; production cần
        // xử lý iCloud, type, size và coordination.
    }
}
~~~

**Chú ý concurrency:** Code minh họa import đồng bộ trong callback. Nếu `importSelectedDocument` chuyển nội dung sang Task async rồi return, security-scoped access có thể kết thúc **trước khi Task đọc file**. Trong production, giữ scope cho tới khi copy hoàn tất, dùng file coordination phù hợp provider hoặc quản lý security-scoped bookmark theo hợp đồng. Không giữ URL trỏ provider như đường dẫn local luôn tồn tại.

## 28. Quy tắc xử lý dữ liệu ảnh sau chụp/chọn

Một ảnh là **dữ liệu không tin cậy hoàn toàn**, ngay cả khi đến từ camera/picker. Nó có thể:

- Bị cắt ngắn hoặc hỏng.
- Mang extension/MIME sai.
- Có dimensions rất lớn gây hết bộ nhớ khi decode.
- Có định dạng HEIC/JPEG/PNG/WebP không được backend hỗ trợ như dự tính.
- Có metadata EXIF GPS, thời gian, model thiết bị.
- Có định hướng rotation/mirror chưa được xử lý.
- Bị provider thay đổi hoặc file URI hết quyền.
- Là Live Photo hoặc media có nhiều representations.
- Có timestamp cũ, không đại diện ảnh chụp mới.

**Pipeline khuyến nghị:**

~~~text
Acquire from Camera/Picker
→ Validate source type, size và MIME thật
→ Stream/copy bounded vào private staging
→ Decode metadata an toàn và lấy dimensions
→ Nếu cần, downsample/re-encode/normalize orientation
→ Áp privacy policy cho EXIF (đặc biệt GPS)
→ Tạo preview thumbnail riêng có giới hạn
→ Local transaction: attachment + report binding + outbox
→ Upload/finalize server theo AuthN/AuthZ
→ Retention / dọn file tạm đúng thời điểm
~~~

Không dồn việc decode ảnh gốc vào main/UI thread.

## 29. Orientation, aspect ratio và crop

Camera sensor orientation, display rotation và EXIF `Orientation` có thể khác nhau. Ví dụ:

- File JPEG lưu pixels landscape nhưng EXIF yêu cầu xoay 90°.
- Preview `PreviewView` crop để lấp đầy màn hình, trong khi ImageCapture lưu khung rộng hơn.
- Ảnh từ camera trước có thể mirror ở preview nhưng file kết quả không mirror cùng cách.
- Image library của server có thể bỏ qua EXIF orientation, khiến ảnh hiển thị xoay sai.

**Lựa chọn pipeline:**

1. Giữ pixel gốc + EXIF orientation nếu tất cả consumers hỗ trợ.
2. Hoặc normalize pixels theo orientation rồi cập nhật/loại metadata rotation nhất quán.
3. Không vừa xoay pixels vừa giữ EXIF rotation cũ (dẫn đến xoay hai lần).
4. Xác định aspect ratio cho ảnh minh chứng; đừng crop mất chi tiết quan trọng.
5. Với ảnh có overlay tọa độ, lưu transform metadata phù hợp nếu cần truy xuất lại điểm.

### 29.1. Preview không phải dữ liệu chứng cứ

Ảnh hiển thị trên màn hình có thể là thumbnail đã resize/crop. Khi người dùng xác nhận ảnh bằng chứng, nên cho họ xem gần đúng **file sẽ upload**; không dùng một preview khác nội dung khiến mất phần biên bản.

## 30. Bộ nhớ và kích thước: vì sao ảnh 10 MB vẫn có thể làm app crash?

Ảnh nén JPEG 4000 × 3000 có thể chỉ vài MB trên ổ đĩa, nhưng khi decode thành RGBA 4 byte/pixel:

\[
4000 \times 3000 \times 4 = 48{,}000{,}000\text{ byte}\approx45.8\text{ MiB}.
\]

Hai ảnh cùng lúc, preview, thumbnail, transform và upload buffers có thể làm bộ nhớ tăng đáng kể. Với ảnh 48 MP, rủi ro còn lớn hơn.

**Kỹ thuật:**

- Lấy dimensions trước khi full decode.
- Downsample cho UI thumbnail.
- Chỉ giữ full-resolution khi nghiệp vụ thật sự cần.
- Dùng stream/file descriptors cho import và upload.
- Giới hạn concurrency decode/encode.
- Recycle/release references sau khi dùng; đóng streams/file descriptors.
- Có max input bytes và max pixel count.
- Dừng xử lý nếu dữ liệu vượt quota; không để OS giết app mà người dùng không biết.
- Server lặp lại validation, không tin kết quả client.

### 30.1. Đừng chọn ngưỡng chỉ theo dung lượng tệp nén

Một ảnh nén nhỏ nhưng dimensions khổng lồ có thể gây **decompression bomb**. Kiểm tra cả bytes, dimensions, frame count nếu định dạng hỗ trợ animation và định dạng decode được phép.

## 31. Định dạng ảnh: JPEG, HEIC, PNG, WebP

| Định dạng | Ưu điểm | Điều cần lưu ý |
| --- | --- | --- |
| JPEG | Phổ biến, hỗ trợ rộng | Lossy, EXIF GPS/orientation, chất lượng ảnh chữ nhỏ |
| HEIC/HEIF | Nén hiệu quả trên hệ sinh thái hỗ trợ | Backend/browser/device compatibility, metadata |
| PNG | Lossless, tốt cho biểu đồ/screenshot | Tệp ảnh chụp lớn |
| WebP | Nén tốt, hỗ trợ nhiều môi trường | Kiểm tra encoder/decoder trên backend |
| RAW/DNG | Dữ liệu sensor cho workflow chuyên sâu | Dung lượng lớn, không phù hợp upload mặc định |
| Video container | Có audio/frames/timing metadata | Codec, duration, filesize, background transfer |

**Không re-encode mọi ảnh sang JPEG chất lượng rất thấp** khi mục tiêu là đọc biển số thiết bị, vết nứt hoặc văn bản nhỏ. Ngược lại, không giữ ảnh 48 MP nếu mục tiêu chỉ là thumbnail thông tin. Quyết định qua yêu cầu nghiệp vụ và thử nghiệm chất lượng.

### 31.1. Tách ba phiên bản ảnh nếu thật sự cần

- **Original**: chỉ giữ khi nghiệp vụ và chính sách retention cần.
- **Upload derivative**: file đáp ứng kích thước/format server.
- **UI thumbnail**: nhỏ, có thể tạo lại, không thay bản gốc.

Không mặc định tạo cả ba phiên bản cho mọi use case. Mỗi bản sao là thêm dung lượng, bề mặt dữ liệu và trách nhiệm xóa.

## 32. EXIF, GPS và dữ liệu nhạy cảm

EXIF có thể chứa:

- Thời điểm chụp.
- Hãng/model camera.
- Camera/lens/exposure details.
- Định hướng.
- GPS coordinates và các trường vị trí liên quan nếu được ghi.
- Tên phần mềm và một số thông tin cá nhân tùy nguồn.

FieldReports có thể cần tọa độ công trình **như một trường nghiệp vụ có xác nhận**, nhưng điều đó không có nghĩa app được âm thầm trích GPS từ mọi ảnh chọn.

### 32.1. Quy trình privacy-first

1. Xác định metadata nào thật sự cần cho biên bản.
2. Thông báo rõ mục đích nếu đọc/sử dụng GPS.
3. Chỉ trích các trường được cho phép, không log toàn EXIF.
4. Nếu re-encode để strip metadata, vẫn giữ orientation đúng.
5. Không cho preview/public thumbnail vô tình chứa GPS nhạy cảm.
6. Không lấy ảnh người dùng chọn từ album cá nhân rồi suy vị trí công trình trái kỳ vọng.
7. Kiểm tra server có giữ metadata của ảnh upload hay không.

### 32.2. Đừng lầm ảnh “đã chọn” là ảnh “chụp tại công trình”

Người dùng có thể chọn ảnh được chụp năm trước, tải từ web hoặc nhận qua tin nhắn. Nguồn ảnh và timestamp không đủ để xác thực nội dung. Nếu cần bằng chứng thời gian, địa điểm hoặc nguồn gốc, phải thiết kế quy trình chứng thực/kiểm tra riêng; không mặc định tin EXIF.

## 33. Staging ảnh và transaction offline-first

Một attachment có thể lưu như sau:

~~~text
Attachment:
    localAttachmentId
    ownerAccountId
    tenantId
    reportId
    sourceKind: CUSTOM_CAMERA | SYSTEM_CAMERA | PHOTO_PICKER | DOCUMENT_PICKER
    privateFileRef
    mimeTypeVerified
    byteLength
    pixelWidth / pixelHeight
    createdAt
    state: IMPORTING | LOCAL_SAVED | UPLOADING |
           UPLOAD_UNKNOWN | SYNCED | REJECTED
    privacyMetadataPolicyVersion
    uploadOperationId
    serverAttachmentId? (sau ACK)
~~~

**Thứ tự an toàn:**

1. Người dùng chọn/chụp.
2. Nhập file vào private staging ở trạng thái `IMPORTING`.
3. Validate và chuẩn hóa nếu cần.
4. Trong local DB transaction, lưu `Attachment` cùng operation/upload outbox gắn **account A / tenant X / R-104**.
5. Chỉ sau khi commit, UI báo **“Đã lưu trên thiết bị”**.
6. Worker upload khi có mạng, credential đúng account và server cho phép.
7. Server finalize/ACK thành công → `SYNCED`.
8. Nếu user xóa attachment chưa gửi → hủy outbox/file theo dependency và retention.
9. Nếu server từ chối → giữ bản nháp theo chính sách, không báo đã đồng bộ.

### 33.1. Vì sao cần operation ID ổn định?

Server có thể đã lưu ảnh nhưng response mất; nếu retry với một upload operation ID mới, app có thể tạo hai attachments. Dùng idempotency/reconciliation theo API contract, không khẳng định lỗi mạng nghĩa server chưa xử lý.

### 33.2. “Upload progress 100%” không đồng nghĩa “finalized”

Một multi-part/resumable upload có thể chuyển bytes xong nhưng server chưa scan, chưa kiểm tra quyền hoặc chưa gắn vào report. `SYNCED` chỉ sau **canonical backend acknowledgement** theo contract.

## 34. Android Kotlin: import và lưu attachment theo account

Ví dụ repository giả định dùng DB/DAOs do dự án định nghĩa:

~~~kotlin
import android.content.ContentResolver
import android.net.Uri
import java.io.File
import java.util.UUID

class ReportAttachmentRepository(
    private val resolver: ContentResolver,
    private val db: AppDatabase,
    private val attachmentDao: AttachmentDao,
    private val outboxDao: OutboxDao,
    private val privateDirectory: File
) {
    suspend fun importSelectedPhoto(
        source: Uri,
        accountId: String,
        tenantId: String,
        reportId: String
    ): String {
        val localId = UUID.randomUUID().toString()
        val temp = File(privateDirectory, "$localId.partial")
        val permanent = File(privateDirectory, "$localId.media")

        // Trong production: Dispatchers.IO + bounded quotas,
        // verified owner context và malware/image validation.
        copyContentUriToPrivateFile(
            resolver,
            source,
            temp,
            maxBytes = 25L * 1024L * 1024L
        )
        validatePhotoFile(temp)
        if (!temp.renameTo(permanent)) {
            temp.delete()
            throw IllegalStateException("Cannot finalize local file")
        }

        // Transaction: metadata + stable outbox operation.
        // File system rename và SQLite transaction KHÔNG atomic
        // cùng nhau; cần orphan cleanup/recovery journal.
        db.withTransaction {
            attachmentDao.insertLocal(
                localId, accountId, tenantId, reportId,
                permanent.absolutePath
            )
            outboxDao.insertUpload(
                operationId = UUID.randomUUID().toString(),
                accountId = accountId,
                tenantId = tenantId,
                reportId = reportId,
                localAttachmentId = localId
            )
        }
        return localId
    }
}
~~~

**Các lớp/hàm `AppDatabase`, DAOs, `validatePhotoFile`, `copyContentUriToPrivateFile` là các thành phần minh họa**, cần import `androidx.room.withTransaction` và triển khai thật. Đoạn này chưa xử lý rollback khi DB transaction fail sau rename, account switching trong lúc import và lifecycle cleanup; production phải có **staging journal/orphan reconciler**.

### 34.1. DB transaction không bao trùm hệ thống tệp

Không thể tuyên bố thao tác `File.renameTo()` và Room `withTransaction` là một transaction nguyên tử duy nhất. Có thể xảy ra:

~~~text
copy thành công → rename thành công
→ process bị kill trước DB commit
→ file mồ côi không có attachment record
~~~

Giải pháp là dùng trạng thái staging bền vững, recovery scan có kiểm soát, write-ahead metadata hoặc cleanup theo ID; không xóa nhầm file đang được operation khác tham chiếu.

## 35. iOS: app-private URL và lưu bền vững

Khi `PhotosPickerItem.loadTransferable` hoặc `NSItemProvider` cung cấp media:

1. Chọn đích trong app container, ví dụ **Application Support** hoặc Documents tùy dữ liệu và chính sách.
2. Tạo tên file random, **không dùng original filename làm đường dẫn tin cậy**.
3. Copy nội dung khi security-scoped/provider access còn hợp lệ.
4. Kiểm tra file size, type, dimensions và metadata.
5. Đặt file protection/encryption đúng threat model.
6. Ghi metadata/outbox theo account/tenant trong persistent store.
7. Khi import lỗi, xóa tệp đang tạo dở, giữ form và cho retry.
8. Nếu backup không phù hợp, cấu hình excluded-from-backup theo policy.
9. Khi logout, giữ/ẩn/xóa attachments theo retention; không để người dùng kế tiếp thấy cache.

### 35.1. Swift: ví dụ private staging URL

~~~swift
import Foundation

func makePrivatePhotoDestination() throws -> URL {
    let fm = FileManager.default
    let support = try fm.url(
        for: .applicationSupportDirectory,
        in: .userDomainMask,
        appropriateFor: nil,
        create: true
    )

    let directory = support.appendingPathComponent(
        "ReportAttachments",
        isDirectory: true
    )
    try fm.createDirectory(
        at: directory,
        withIntermediateDirectories: true
    )

    return directory.appendingPathComponent(
        UUID().uuidString + ".media",
        isDirectory: false
    )
}
~~~

Đây chỉ là tạo URL. Production còn cần file protection, quota, account-scoped directory/DB mapping, validation, atomic replacement/recovery và xử lý file import từ iCloud. Không tự gắn `.jpg` nếu chưa xác minh file thuộc định dạng JPEG.

## 36. Vòng đời: quyền và kết quả về muộn

Ba tình huống điển hình:

**A. Android Fragment bị recreate khi picker đang mở.** Activity Result callback có thể tới sau recreation; state holder phải nhớ **report/operation context** chính xác, không lấy report ngẫu nhiên đang active.

**B. iOS SwiftUI View bị dismiss khi đang tải ảnh iCloud.** `.task` có thể bị cancel hoặc callback trả về muộn; repository phải kiểm tra binding generation trước khi commit, không cập nhật View đã biến mất.

**C. User An logout, Bình login.** OS permission Camera hoặc Photo Picker có thể vẫn tồn tại vì đó là permission trong phạm vi app/OS, nhưng **ảnh/bản nháp của An không được gán vào Bình**.

### 36.1. Guard theo context cố định

~~~text
ImportContext:
    importOperationId
    accountId
    tenantId
    reportId
    uiSessionGeneration
    sourceKind
    intendedMimeType

Before local commit:
    context must still be authorized by app policy
    staging record must still belong to context.owner
    file content must pass validation

Before render:
    current UI session must match owner/generation

Before server upload:
    credentials must match operation account/tenant
    backend must authorize resource/action
~~~

**Không dựng `ImportContext` từ `currentAccount` ngay khi callback về**, vì tài khoản có thể đã đổi. Chụp context tại thời điểm user bắt đầu flow, mang nó qua picker, import và transaction.

### 36.2. User hủy không phải lỗi backend

Khi người dùng nhấn Hủy trên picker/camera:

- Không tự động retry/hỏi quyền lại.
- Không xóa bản nháp báo cáo đang mở.
- Dọn tệp tạm nếu có thể an toàn.
- Không ghi “Upload thất bại” vì chưa có thao tác upload.
- Không sinh một attachment record giả.
- Có thể giữ UI focus ở nút Thêm ảnh.

## 37. Background upload và thiết bị khóa

Ảnh/video có thể cần upload lâu hơn thời gian màn hình đang mở.

**Android:**

- WorkManager thích hợp với upload có thể trì hoãn và có trạng thái bền vững.
- Với transfer dài hạn do người dùng khởi tạo, cân nhắc foreground service/user-initiated data transfer job theo OS/target và policy tương ứng.
- Doze/standby/battery/network constraints ảnh hưởng thời điểm chạy.
- Không giữ URI picker tạm quá lâu nếu chưa copy sang private storage.
- Nếu app bị kill sau server commit nhưng trước ACK, retry dùng cùng operation identity và reconcile.

**iOS:**

- Background `URLSession` dành cho những transfer được hỗ trợ; các upload tasks nền thường cần **file-backed request body** thay vì upload từ Data RAM.
- Giữ mapping task ID ↔ localAttachmentId ↔ account/tenant/operation ID.
- Background transfer completion khác finalization/authorization của server.
- File Protection/Keychain accessibility khi thiết bị khóa có thể khiến không đọc được token/file; phải hoãn theo chính sách, không âm thầm hạ cấp bảo mật.
- BGTaskScheduler không bảo đảm chạy đúng giờ hoặc giữ camera liên tục.

**Ranh giới:** Camera capture/picker là tương tác người dùng và thường diễn ra foreground; background upload là một **workflow khác** dựa trên file đã được lưu bền vững.

## 38. Bảo mật: không đưa nội dung người dùng vào sai phạm vi

Các rủi ro cụ thể của ứng dụng báo cáo hiện trường:

- Ảnh công trình nhạy cảm bị lưu trong thư viện chung dù chỉ cần lưu riêng.
- Ảnh chứa biển số/nhân viên/vị trí EXIF bị gửi đến analytics/crash SDK.
- Cached thumbnail An hiển thị ở phiên Bình.
- URI/FileProvider grant cấp quá rộng cho app ngoài.
- App tin file `.jpg` nhưng nội dung là payload khác, dẫn tới lỗ hổng decode ở backend.
- Original filename có `../` hoặc ký tự đặc biệt được dùng làm path.
- Một upload worker dùng token account hiện tại thay vì owner operation.
- Mẫu thumbnail full-resolution tồn tại sau khi xóa report.
- File tạm nằm trong backup không kiểm soát.
- Exif GPS được tải lên dù người dùng chỉ chọn ảnh mà không chọn chia sẻ vị trí.

**Kiểm soát:**

1. Private storage với giới hạn và encryption phù hợp.
2. MIME/magic-byte/dimensions validation trên cả client và backend.
3. Tên/đường dẫn nội bộ do app tự sinh.
4. FileProvider grants có phạm vi tối thiểu và lifecycle.
5. Không lưu/ghi log raw ảnh hoặc token.
6. Tách account/tenant/report ở DB, cache, path và upload queue.
7. Thực thi AuthN/AuthZ và scan/validation ở server.
8. Có retention, delete/cancel và orphan cleanup an toàn.

### 38.1. OS permission khác quyền server

Camera granted không nghĩa account Bình được chỉnh R-104. PhotosPicker trả URI không nghĩa user đồng ý chia sẻ ảnh tới mọi backend/vendor. Server vẫn kiểm tra **report ownership, tenant membership và attachment action**.

## 39. UX và khả năng tiếp cận

Nhãn nên mô tả **hành động**, không chỉ mô tả API:

- “Chụp ảnh mới”
- “Chọn ảnh có sẵn”
- “Chọn tệp PDF”
- “Đã lưu ảnh trên thiết bị”
- “Ảnh đang chờ đồng bộ”
- “Không đọc được ảnh từ nhà cung cấp. Hãy thử lại hoặc chọn ảnh khác.”

Khi người dùng từ chối quyền camera:

> “Bạn chưa cấp quyền camera. Bạn vẫn có thể chọn ảnh có sẵn hoặc tiếp tục báo cáo không có ảnh.”

Khi ảnh ở iCloud chưa tải về:

> “Ảnh này chưa có sẵn trên thiết bị. Hãy kết nối mạng để tải ảnh, hoặc chọn ảnh khác.”

### 39.1. TalkBack/VoiceOver

- Mỗi lựa chọn có label mô tả rõ.
- Khi picker đóng, focus trở về nút/ngữ cảnh phù hợp.
- Không thông báo “Đã đồng bộ” trước ACK.
- Thumbnail có mô tả nếu nội dung cần thiết cho thao tác; nút Xóa có label gắn tên/số thứ tự ảnh.
- Không chỉ dùng màu trạng thái.
- Giới hạn text clipping với font lớn/Dynamic Type.
- Nếu ảnh cần mô tả văn bản thay thế, cho user nhập/cập nhật.
- Không phát accessibility announcement lặp mỗi tiến độ upload 1%.
- Có đường từ chối camera và vẫn hoàn thành tính năng không phụ thuộc camera.

## 40. Kiến trúc đề xuất: MediaAcquisitionCoordinator

~~~mermaid
flowchart TD
    UI["Report UI / ViewModel"] --> ACTION{"Nguồn media?"}
    ACTION -- "Camera custom" --> CAMERA["CameraX / AVFoundation"]
    ACTION -- "System camera" --> SYS["TakePicture / UIImagePickerController"]
    ACTION -- "Photo picker" --> PICK["PickVisualMedia / PhotosPicker / PHPicker"]
    ACTION -- "File picker" --> FILE["SAF / UIDocumentPicker"]
    CAMERA --> ACQUIRE["AcquiredMedia context + URI/file/data"]
    SYS --> ACQUIRE
    PICK --> ACQUIRE
    FILE --> ACQUIRE
    ACQUIRE --> VALIDATE["Validator, metadata/privacy policy"]
    VALIDATE --> STORE["Private staging + local DB transaction"]
    STORE --> OUTBOX["Account-scoped upload outbox"]
    OUTBOX --> WORKER["Background uploader"]
    WORKER --> API["Backend AuthN/AuthZ + idempotency"]
    STORE --> STATE["Flow / observable attachment state"]
    STATE --> UI
    API --> STATE
~~~

**Separation of concerns:**

- **UI** chọn nguồn và hiển thị kết quả.
- **Platform media adapter** chỉ giao nội dung được user chọn/chụp.
- **Validator** kiểm tra bytes, type, dimensions và metadata.
- **Repository** lưu file/attachment/outbox bền vững.
- **Uploader** gửi đúng operation/account khi điều kiện cho phép.
- **Backend** kiểm tra quyền, file type, malware/quota, lưu canonical attachment.
- **Policy layer** quyết định retention, EXIF và phạm vi chia sẻ.

### 40.1. Khi dùng Flutter/React Native/Kotlin Multiplatform

Có thể chia sẻ domain state machine, data validation policy, operation IDs, upload logic và tests. Nhưng camera lifecycle, permission, picker URI, background transfer và orientation cần native integration. Một plugin đa nền tảng không loại bỏ trách nhiệm kiểm thử Android/iOS; phải kiểm tra source code và phiên bản SDK plugin.

## 41. Tình huống FieldReports: hai ảnh, một PDF và mất mạng

### 41.1. Dữ kiện

- An đăng nhập account A, tenant X, đang tạo báo cáo R-104.
- Công trình không có Internet.
- An cần chụp ảnh biển thiết bị mới, chọn một ảnh sự cố cũ và đính kèm PDF hướng dẫn.
- Điện thoại Android và iPhone đều cần hỗ trợ cùng use case, nhưng API native khác.
- Một ảnh có EXIF GPS; theo chính sách FieldReports, **không upload EXIF GPS trừ khi người dùng chủ động gắn vị trí**.
- Khi báo cáo chưa sync, An có thể logout và Bình login trên cùng thiết bị.
- Server chỉ cho tài khoản có quyền trên R-104 upload attachment.

### 41.2. Thiết kế kém

~~~text
Mở form báo cáo:
    yêu cầu CAMERA + quyền đọc toàn bộ Photos

Chụp hoặc chọn:
    giữ ảnh trong RAM, tạo preview
    lưu content Uri hoặc temp URL vào report

Nhấn Lưu:
    báo "Đã đồng bộ" dù offline

Sau app restart:
    URI không còn đọc được, file ảnh biến mất

Bình login:
    load tất cả thumbnails từ global cache
    worker upload bằng token Bình

Backend:
    tin MIME/filename do client gửi và không kiểm tra AuthZ
~~~

**Hậu quả:** quyền thừa, mất ảnh sau restart, lộ dữ liệu account, trạng thái không trung thực và nguy cơ file không an toàn.

### 41.3. Thiết kế đề xuất

~~~mermaid
sequenceDiagram
    actor A as An
    participant UI as FieldReports
    participant PICK as Camera / Picker
    participant REPO as Attachment Repository
    participant DB as Private storage + DB
    participant API as Backend
    A->>UI: Chọn "Chụp ảnh"
    UI->>PICK: System camera hoặc custom camera
    PICK-->>UI: Ảnh mới
    UI->>REPO: Import A/X/R-104
    REPO->>DB: Validate, strip GPS, stage + transaction
    DB-->>UI: Local saved
    A->>UI: Chọn ảnh có sẵn / PDF
    UI->>PICK: Photo/Document picker
    PICK-->>UI: URI/URL được user chọn
    UI->>REPO: Stream import theo quyền provider
    REPO->>DB: Local saved + outbox A/X
    Note over API: Chưa có mạng, không sync
    A->>UI: Logout
    Note over UI: UI của account khác không thấy ảnh A
    Note over API: Mạng trở lại và A re-auth
    DB->>API: Upload với operation ID/token A
    API->>API: AuthZ R-104 + file validation
    API-->>DB: Canonical attachment ACK
    DB-->>UI: Synced cho đúng account
~~~

### 41.4. Kết quả kỳ vọng từng nhánh

| Tác vụ | Đầu vào | Kết quả |
| --- | --- | --- |
| Chụp ảnh mới | Camera available, permission phù hợp | File private được validate và local commit |
| Chụp bị hủy | User cancel hoặc camera app không trả file | Không sinh attachment, form vẫn còn |
| Chọn ảnh sẵn có | Picker trả URI hợp lệ | Stream import, không xin toàn thư viện |
| Ảnh ở cloud chưa tải | Provider cần mạng | Báo rõ, chọn ảnh khác hoặc retry sau |
| PDF quá lớn | File vượt quota | Dừng import, dọn `.partial`, giữ form |
| Ảnh có GPS | EXIF GPS không cần cho nghiệp vụ | Strip theo chính sách trước upload |
| Mất mạng | Local saved, outbox pending | Không hiển thị server synced |
| Logout A, login B | B không sở hữu R-104 | B không thấy/sync ảnh A |
| Backend 403 | A không còn quyền sửa report | Không upload thành công; giữ/xóa draft theo policy |
| Server commit, response lost | Upload outcome unknown | Reconcile với stable operation ID |

### 41.5. Tiêu chí nghiệm thu

1. Form văn bản hoạt động dù không có quyền camera.
2. Chọn một ảnh không cần quyền đọc toàn thư viện.
3. File nằm trong app-private staging trước khi báo “Đã lưu”.
4. Validation đủ loại/byte/dimensions/metadata.
5. Có recovery sau process death và orphan cleanup.
6. EXIF GPS được xử lý đúng chính sách.
7. Hủy picker không làm mất report draft.
8. Thumbnails không rò giữa accounts.
9. Upload giữ đúng owner/operation ID.
10. `SYNCED` chỉ sau server canonical ACK.

## 42. Ma trận 56 ca kiểm thử

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **CAM01** | Chỉ tạo report text, không chọn ảnh | Không xin camera/photos permission |
| **CAM02** | User chọn camera custom Android, quyền chưa cấp | Có runtime flow đúng ngữ cảnh |
| **CAM03** | Android CameraX đã khai báo CAMERA nhưng bị deny | Không mở camera, có picker fallback |
| **CAM04** | Android user bật CAMERA trong Settings | App đọc lại trạng thái, không tự chụp |
| **CAM05** | Android device không có camera | Không crash, feature degrade |
| **CAM06** | Android camera busy bởi app khác | Hiển thị lỗi, không mất report |
| **CAM07** | Android CameraX Preview và Capture chưa bound | Không nhận capture request mù |
| **CAM08** | Android CameraX chụp thành công | Verify/import file, local commit trước UI saved |
| **CAM09** | Android CameraX callback đến sau Fragment destroy | Không dùng view cũ/commit sai account |
| **CAM10** | Android xoay màn hình khi preview mở | Không tạo hai camera sessions |
| **CAM11** | CameraX ImageAnalysis giữ ImageProxy không đóng | Test phát hiện stall/resource leak |
| **CAM12** | Android `TakePicture` callback true nhưng output rỗng | Báo invalid, không tạo attachment |
| **CAM13** | Android `TakePicture` user cancel | Xóa output tạm, không xóa draft |
| **CAM14** | Android không có camera activity phù hợp | Có fallback/giải thích |
| **CAM15** | Android FileProvider authority/path không khớp | Test phát hiện SecurityException |
| **CAM16** | Android camera app trả ảnh khác format mong đợi | Validate MIME/magic/dimensions |
| **CAM17** | Android Photo Picker chọn một ảnh | Không xin `READ_MEDIA_IMAGES` toàn thư viện |
| **CAM18** | Android Photo Picker bị hủy | Không tạo record giả, không tự mở lại |
| **CAM19** | Android chọn 5 ảnh qua multi picker | Giới hạn/verify từng tệp |
| **CAM20** | Android picker trả URI cloud-backed | Xử lý lỗi đọc/offline rõ ràng |
| **CAM21** | Android URI không phải filesystem path | Dùng ContentResolver |
| **CAM22** | Android provider báo MIME sai | Kiểm tra magic bytes trước decode |
| **CAM23** | Android URI grant hết sau process death | Dữ liệu đã import bền vững, không dựa URI tạm |
| **CAM24** | Android gọi persistable grant không hợp lệ | Không crash/không tự suy permission |
| **CAM25** | Android 14 selected media access | Không đọc ngoài phạm vi được chọn |
| **CAM26** | Android chỉ chọn PDF bằng SAF | Không yêu cầu all-files access |
| **CAM27** | iOS camera notDetermined | Xin khi user chọn chụp, có purpose string |
| **CAM28** | iOS camera denied | Cho PhotosPicker/draft fallback |
| **CAM29** | iOS camera restricted | Giải thích giới hạn, không ép Settings |
| **CAM30** | iOS thiếu NSCameraUsageDescription khi dùng camera | Release configuration test fail |
| **CAM31** | iOS UIImagePickerController camera unavailable | Không present, fallback |
| **CAM32** | iOS system camera hủy | Không tạo attachment giả |
| **CAM33** | iOS AVFoundation session bị interrupt | Dừng/restore theo lifecycle |
| **CAM34** | iOS AVFoundation `startRunning()` trên main thread | Performance test phát hiện blocking |
| **CAM35** | iOS PhotosPicker chọn ảnh | Không đòi toàn PhotoKit library |
| **CAM36** | iOS PhotosPicker chọn iCloud asset chưa tải | Báo need network/try again |
| **CAM37** | iOS PhotosPicker loadTransferable fail | Không mất draft, không giữ stale loading state |
| **CAM38** | iOS PHPicker itemProvider file URL tạm | Copy trong thời gian còn quyền |
| **CAM39** | iOS PhotoKit `.limited` | Không coi như full-library grant |
| **CAM40** | iOS `fileImporter` security scope kết thúc sớm | Import hoàn tất trước khi stop access |
| **CAM41** | iOS SwiftUI View đóng khi import async | Không commit sai UI generation |
| **CAM42** | Ảnh chụp xoay 90° theo EXIF | Preview/upload orientation nhất quán |
| **CAM43** | File pixel đã rotate nhưng vẫn còn EXIF rotation | Test phát hiện double rotation |
| **CAM44** | Ảnh 48 MP có compressed bytes nhỏ | Guard pixel count/downsample để không OOM |
| **CAM45** | JPEG bị truncate, MIME vẫn image/jpeg | Validation fail an toàn |
| **CAM46** | Ảnh có EXIF GPS | Xử lý theo privacy policy, không tự chia sẻ |
| **CAM47** | HEIC từ iOS, backend chỉ hỗ trợ JPEG | Chuyển đổi có kiểm soát hoặc báo format |
| **CAM48** | Video lớn hơn quota | Import/transfer từ chối an toàn, cleanup temp |
| **CAM49** | Disk full giữa streaming copy | Xóa `.partial`, giữ form |
| **CAM50** | Process kill giữa file rename và DB transaction | Recovery/orphan cleanup, không mất record hợp lệ |
| **CAM51** | Android/iOS offline khi import | Local saved; upload chờ |
| **CAM52** | Upload bytes xong nhưng server chưa finalize | Không nói đã sync |
| **CAM53** | Upload commit rồi response mất | Stable operation ID, reconciliation |
| **CAM54** | Account A logout/B login khi callback ảnh về | Không gán ảnh A vào B |
| **CAM55** | Server trả 403 với attachment | Giữ draft theo policy, không vượt quyền |
| **CAM56** | TalkBack/VoiceOver khi user từ chối camera | Tính năng thay thế truy cập được |

### 42.1. Phân nhóm test thực tế

**Unit:** quyết định nguồn ảnh, type/size/dimensions validation, EXIF policy, owner generation, state reducer.

**Integration:** CameraX adapter, Android Photo Picker/SAF URI, PhotoKit/PhotosPicker, persistent staging, DB transaction/outbox.

**Device:** nhiều model Android, camera apps khác nhau, iPhone/iPad, xoay màn hình, camera busy, hệ thống thu hồi quyền và file providers.

**Privacy/security:** EXIF GPS, file path traversal, MIME spoofing, account isolation, FileProvider grants, server AuthZ, analytics logs.

**Fault injection:** Hủy picker, mất Internet, iCloud fetch fail, disk full, OOM simulation, process death giữa staging và DB commit, late callback sau logout.

**Không chỉ dùng giả lập:** Camera hardware, Android OEM camera providers, HEIC/iCloud và một số hành vi lifecycle cần kiểm thử trên thiết bị thực tế.

## 43. Bài tập thực hành

### 43.1. Đề bài

Bạn xây dựng nút “Thêm minh chứng” cho FieldReports, chạy trên Android và iOS:

- Người dùng cần **chụp ảnh mới**, **chọn ảnh/video sẵn có** hoặc **chọn PDF**.
- Mỗi báo cáo có tối đa 5 ảnh và 1 PDF, dữ liệu phải lưu offline trước khi upload.
- Ảnh có thể HEIC/JPEG/PNG, video và PDF có giới hạn dung lượng khác nhau.
- Metadata GPS chỉ được tải lên khi người dùng chọn gắn vị trí.
- Người dùng có thể logout/change tenant trong khi picker hoặc cloud import chưa hoàn tất.
- Backend phải kiểm tra quyền đính kèm file vào report.
- OS có thể kill app giữa camera activity, copy, transaction hoặc upload.

Thiết kế lỗi hiện tại:

~~~text
onOpenReport:
    request CAMERA + full photo library access

onAddPhoto:
    if cameraPermissionDenied:
        block whole report screen

onPickerResult:
    uriString = uri.toString()
    report.attachments.add(uriString)
    ui.show("Đã đồng bộ")

onUpload:
    file = File(Uri.parse(uriString).path)
    send(file, currentSession.token)

onLogout:
    keep all cached previews visible

onFailure:
    retry upload with new operationId
~~~

### 43.2. Nhiệm vụ

1. Chỉ ra **ít nhất 15 lỗi** trong thiết kế cũ, phân loại permission, URI/file, lifecycle, privacy, account scope, sync.
2. Vẽ cây quyết định chọn custom camera, system camera, Photo Picker và Document Picker.
3. Viết bảng so sánh CameraX với `TakePicture`, và AVFoundation với UIImagePickerController.
4. Thiết kế Android manifest tối thiểu theo chức năng thật sự được dùng.
5. Viết Kotlin `PickVisualMedia` và `TakePicture` với FileProvider URI đúng.
6. Giải thích vì sao `content://` không phải đường dẫn file.
7. Thiết kế streaming import có max bytes, magic-byte validation và pixel-count cap.
8. Viết SwiftUI PhotosPicker, nêu hạn chế `Data` và phương án file-backed.
9. Trình bày UIKit PHPicker và iOS fileImporter khi cần PDF.
10. Giải thích các purpose strings/camera statuses cần cho iOS camera.
11. Thiết kế policy orientation và EXIF GPS.
12. Tính RAM giải nén ảnh 4000 × 3000 RGBA và giải thích nguy cơ OOM.
13. Thiết kế DB schema + app-private file staging + outbox gắn account A/X/R-104.
14. Xử lý process death giữa file copy, rename và database transaction.
15. Phân tích A logout/B login khi picker callback về muộn.
16. Thiết kế trạng thái “đã lưu máy”, “đang tải”, “chờ sync” và “đã xác nhận”.
17. Chọn ít nhất **25 ca** từ CAM01–CAM56, gồm Android/iOS, permission denial, offline, privacy và lifecycle.
18. Đặt release gate cho store permissions, backend validation, metadata/retention và accessibility.

### 43.3. Mẫu kết quả nộp

~~~text
A. Decision matrix:
   purpose, preferred API, fallback, required permission,
   supported OS/SDK, privacy rationale

B. Acquisition state machine:
   IDLE → CAPTURING/SELECTING → RECEIVED →
   VALIDATING → LOCAL_SAVED → PENDING_UPLOAD → CONFIRMED

C. Test matrix:
   caseId, platform, setup, trigger,
   expected state, observed state, verdict

D. Security/privacy:
   allowed types, max bytes/pixels,
   EXIF GPS policy, account scope,
   local retention and server AuthZ
~~~

### 43.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở sau khi tự giải</summary>

**Chọn API:** Chụp một ảnh đơn giản có thể dùng system camera; custom CameraX/AVFoundation phù hợp khi cần preview/overlay/capture pipeline. Chọn ảnh có sẵn ưu tiên Photo Picker/PHPicker; chọn PDF dùng document picker.

**Android:** Custom CameraX cần CAMERA runtime theo contract. `TakePicture` nhận URI đích qua FileProvider; Boolean true vẫn cần validate file. Photo Picker không đòi quyền đọc cả MediaStore chỉ vì chọn một ảnh. `content://` phải đọc qua ContentResolver.

**iOS:** `NSCameraUsageDescription` chỉ là purpose string, AVFoundation có runtime camera authorization. PhotosPicker/PHPicker khác PhotoKit full-library request. Cloud asset và temporary provider URL cần import đúng lifecycle.

**Offline:** Local file staging và DB/outbox phải cùng có recovery; không coi callback capture thành server sync. Owner account/tenant không tự đổi khi người khác login.

**Privacy:** EXIF GPS, thumbnails và file temp có retention; backend vẫn AuthZ. Tối thiểu quyền, không log dữ liệu nhạy cảm, luôn có fallback nếu camera bị từ chối.

</details>

## 44. Checklist triển khai và phát hành

- [ ] Đã xác định yêu cầu nghiệp vụ: chụp mới, chọn media hay chọn document.
- [ ] Không tự dựng custom camera nếu system camera đáp ứng đủ.
- [ ] Chỉ xin quyền camera khi cần tính năng thật.
- [ ] Không yêu cầu full-library permission khi chỉ dùng Photo Picker.
- [ ] Có đường thay thế nếu người dùng từ chối CAMERA.
- [ ] Android manifest/merged manifest không có quyền thừa.
- [ ] iOS Info.plist purpose strings khớp các protected APIs dùng thật.
- [ ] CameraX Preview/ImageCapture bind đúng lifecycle.
- [ ] CameraX analyzer đóng ImageProxy và có backpressure.
- [ ] Không giữ CameraX/AVFoundation resource trong UI đã bị destroy.
- [ ] Android `TakePicture` dùng URI đích an toàn, FileProvider đúng config.
- [ ] Không tin Boolean capture success mà bỏ qua file validation.
- [ ] User hủy picker/camera không làm mất report draft.
- [ ] Android Photo Picker dùng AndroidX API phù hợp target.
- [ ] Với multi pick, kiểm tra số lượng thực nhận và quota.
- [ ] Không chuyển `content://` URI thành File path tùy tiện.
- [ ] Dùng ContentResolver/NSItemProvider/security-scoped access đúng contract.
- [ ] Không giữ URI/URL tạm như dữ liệu bền vững.
- [ ] iOS PhotosPicker/PHPicker được ưu tiên cho chọn ảnh.
- [ ] iOS PhotoKit limited/addOnly chỉ dùng khi thực sự cần.
- [ ] iOS AVFoundation cấu hình/startRunning ngoài main thread khi phù hợp.
- [ ] iOS capture interruptions và view/scene lifecycle được xử lý.
- [ ] Có validation MIME, magic bytes, bytes, dimensions và format.
- [ ] Có guard ảnh giải nén quá lớn và bounded concurrency.
- [ ] Có chính sách orientation/crop/EXIF nhất quán.
- [ ] EXIF GPS chỉ được dùng/chia sẻ theo mục đích đã công bố.
- [ ] File staging nằm ở app-private storage, có quota/retention.
- [ ] File cache/temp không bị coi là bản nháp bền vững.
- [ ] Metadata + upload operation commit đúng account/tenant/report.
- [ ] Có reconciliation orphan files giữa FS và DB.
- [ ] Không log ảnh, token, raw metadata hay file contents riêng tư.
- [ ] User A logout/B login không lộ preview hoặc attachment A.
- [ ] Mọi late callback có generation/owner guards.
- [ ] Upload giữ stable operation ID và payload theo API contract.
- [ ] Server có authorization, type/size validation và malware controls.
- [ ] Không hiển thị `SYNCED` khi chỉ chụp/chọn/copy thành công.
- [ ] Background upload có policy và file-backed transfer khi cần.
- [ ] Có retry/backoff/reconciliation cho unknown network outcome.
- [ ] Có thông báo rõ khi ảnh iCloud/provider chưa sẵn sàng.
- [ ] Có test camera unavailable, permission denied, hủy picker.
- [ ] Có test Android OEM camera app và iOS custom camera interruption.
- [ ] Có test orientation, HEIC, metadata GPS, large image/OOM.
- [ ] Có test disk full/process death và file orphan recovery.
- [ ] Có test backend 403/account switching.
- [ ] Có test TalkBack/VoiceOver và font scale.
- [ ] Release gate chặn quyền thừa, false sync ACK và rò dữ liệu.

## Tài liệu tham khảo

Các tài liệu dưới đây giúp đối chiếu API chính thức. Hãy kiểm tra phiên bản AndroidX CameraX/Activity, Android target SDK, iOS deployment target và backend contract thực tế trước khi dùng code trong sản phẩm.

1. [Android Developers — CameraX overview](https://developer.android.com/media/camera/camerax).
2. [Android Developers — CameraX architecture](https://developer.android.com/media/camera/camerax/architecture).
3. [Android Developers — CameraX Preview](https://developer.android.com/media/camera/camerax/preview).
4. [Android Developers — CameraX ImageCapture](https://developer.android.com/media/camera/camerax/take-photo).
5. [Android Developers — CameraX ImageAnalysis](https://developer.android.com/media/camera/camerax/analyze).
6. [Android Developers — Camera permissions](https://developer.android.com/media/camera/camera-deprecated).
7. [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
8. [Android Developers — Activity Result APIs](https://developer.android.com/training/basics/intents/result).
9. [Android Developers — ActivityResultContracts.TakePicture](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.TakePicture).
10. [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker).
11. [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider).
12. [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
13. [Android Developers — Shared media storage](https://developer.android.com/training/data-storage/shared/media).
14. [Android Developers — Android 13 granular media permissions](https://developer.android.com/about/versions/13/behavior-changes-13#granular-media-permissions).
15. [Android Developers — Android 14 partial photo/video access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access).
16. [Android Developers — ExifInterface](https://developer.android.com/reference/androidx/exifinterface/media/ExifInterface).
17. [Android Developers — Loading large bitmaps efficiently](https://developer.android.com/topic/performance/graphics/load-bitmap).
18. [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
19. [Apple Developer — AVFoundation capture](https://developer.apple.com/documentation/avfoundation/capture_setup).
20. [Apple Developer — AVCaptureSession](https://developer.apple.com/documentation/avfoundation/avcapturesession).
21. [Apple Developer — AVCapturePhotoOutput](https://developer.apple.com/documentation/avfoundation/avcapturephotooutput).
22. [Apple Developer — AVCaptureDevice authorization](https://developer.apple.com/documentation/avfoundation/avcapturedevice).
23. [Apple Developer — UIImagePickerController](https://developer.apple.com/documentation/uikit/uiimagepickercontroller).
24. [Apple Developer — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
25. [Apple Developer — PHPickerViewController](https://developer.apple.com/documentation/photosui/phpickerviewcontroller).
26. [Apple Developer — PhotosPickerItem](https://developer.apple.com/documentation/photosui/photospickeritem).
27. [Apple Developer — Transferable](https://developer.apple.com/documentation/coretransferable/transferable).
28. [Apple Developer — NSItemProvider](https://developer.apple.com/documentation/foundation/nsitemprovider).
29. [Apple Developer — PHPhotoLibrary authorization](https://developer.apple.com/documentation/photos/phphotolibrary).
30. [Apple Developer — FileImporter](https://developer.apple.com/documentation/swiftui/view/fileimporter(ispresented:allowedcontenttypes:allowsmultipleselection:oncompletion:)).
31. [Apple Developer — UIDocumentPickerViewController](https://developer.apple.com/documentation/uikit/uidocumentpickerviewcontroller).
32. [Apple Developer — FileManager](https://developer.apple.com/documentation/foundation/filemanager).
33. [Apple Developer — Image I/O](https://developer.apple.com/documentation/imageio).
34. [Apple Developer — URLSession background transfers](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
35. [Apple Developer — Protecting the user's privacy](https://developer.apple.com/documentation/uikit/protecting-the-user-s-privacy).
36. [Android Developers — Security and privacy best practices](https://developer.android.com/privacy-and-security).
37. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
38. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
39. [OWASP MASTG — Testing mobile apps](https://mas.owasp.org/MASTG/).

**Ghi nhớ:** Khi chỉ cần một ảnh có sẵn, **system Photo Picker** thường cho trải nghiệm tốt với quyền truy cập hẹp hơn đọc cả thư viện. Khi cần chụp một ảnh, cân nhắc **system camera UI** trước khi tự dựng CameraX/AVFoundation; chỉ chọn custom camera nếu có nhu cầu rõ về preview, overlay, phân tích hoặc kiểm soát capture. Dù chọn đường nào, ảnh vẫn phải được **validate, xử lý metadata, import vào storage bền vững đúng account/report** và chỉ chuyển sang **đã đồng bộ** sau khi server chấp nhận. Sự khác biệt giữa *camera permission, quyền đọc asset của picker và backend authorization* là điều không được đánh đồng.
