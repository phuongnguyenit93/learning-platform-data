# Tích hợp camera bằng API phù hợp từng nền tảng

## 1. Bắt đầu từ nhu cầu chụp ảnh, không bắt đầu từ API camera

Ứng dụng di động thường cần camera để chụp chứng từ giao hàng, quét mã QR, nhận diện tài liệu hoặc quay video ngắn. Nhưng **“có tính năng camera”** không đồng nghĩa ứng dụng phải tự mở và điều khiển camera: đôi khi chỉ cần giao việc chụp cho giao diện camera hệ thống; ở trường hợp khác mới cần preview tùy biến, xử lý khung hình thời gian thực và điều khiển focus/zoom/torch.

Bài **“Tích hợp camera bằng API phù hợp từng nền tảng”** thuộc chương **Camera và đa phương tiện**, module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi học là thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; có xét vòng đời, quyền thiết bị, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng khi thích hợp. Tập trung của bài là **chọn, tích hợp và kiểm thử camera API đúng mức**; không biến nội dung thành khóa học riêng về thị giác máy tính hoặc xử lý âm thanh chuyên sâu.

### 1.1. Tình huống xuyên suốt: Delivery

Trong ví dụ giả định, nhân viên **A** được backend cho phép cập nhật đơn **73** thuộc `org-1`. A cần chụp một ảnh chứng từ, xem lại, lưu vào thiết bị nếu đang offline và gửi khi có mạng. Nhân viên **B** chỉ được phép xử lý đơn **91**. Hai tài khoản có thể đăng nhập lần lượt trên cùng thiết bị.

Các nhánh nghiệp vụ:

- **Chụp nhanh:** người dùng bấm “Chụp chứng từ”, chấp nhận giao diện camera hệ thống, chụp một ảnh rồi quay lại ứng dụng.
- **Camera trong ứng dụng:** sản phẩm yêu cầu một khung hướng dẫn căn chứng từ, nút chụp, chuyển camera trước/sau và preview.
- **Quét mã trên preview:** mỗi khung hình được phân tích để phát hiện mã đơn, không cần lưu toàn bộ video.
- **Offline:** sau khi chụp, phải giữ file bền vững và đúng tài khoản trong app-private storage; thành công của camera **không phải** biên nhận server.
- **Gián đoạn:** user từ chối quyền, bấm Cancel, ứng dụng vào nền, camera bị app khác chiếm hoặc process chết trước khi file được commit.
- **Phân quyền:** callback chụp của A không được chèn ảnh vào màn của B nếu B trở thành tài khoản active.

Mọi tên, đơn hàng, giới hạn và thời điểm trong bài là **dữ liệu thực hành giả định**; các ví dụ code được ghi rõ mức production-readiness.

### 1.2. Mục tiêu học tập

Sau bài, người học có thể:

1. Chọn giữa **system camera flow**, **Android CameraX** (Controller/Provider) và **iOS AVFoundation** hoặc UIKit camera UI theo yêu cầu.
2. Phân biệt camera capture với **chọn ảnh đã có** qua Photo Picker/PhotosPicker.
3. Xin đúng quyền Camera/Microphone, xử lý Denied/Restricted/Unavailable mà không xin quyền thư viện ảnh không cần thiết.
4. Gắn preview và capture với lifecycle, chọn lens/focus/zoom/flash đúng khả năng thiết bị.
5. Hiểu output ảnh/video, hướng xoay, EXIF, mirroring, crop, kích thước, memory và file staging.
6. Đóng/giải phóng analyzer buffer, quản lý backpressure và không dùng preview như bản ảnh được server xác nhận.
7. Tổ chức camera → file staging → local DB/outbox → backend đúng owner/account.
8. Kiểm thử bằng fake adapter, Android instrumentation, iOS XCTest và thiết bị thật; phân biệt giả lập camera với hardware behavior.

## 2. Bản đồ API: ít trách nhiệm trước, nhiều kiểm soát sau

| Use case | Android | iOS | Ưu tiên khi nào |
| --- | --- | --- | --- |
| Chụp một ảnh với giao diện chụp sẵn | `ActivityResultContracts.TakePicture` + app-owned `content://` URI, camera app hỗ trợ | `UIImagePickerController` với `sourceType = .camera` khi phù hợp | Không cần preview/điều khiển riêng |
| Chọn ảnh **đã tồn tại** | Android Photo Picker `PickVisualMedia` | SwiftUI `PhotosPicker` / UIKit `PHPickerViewController` | **Không phải chụp ảnh mới** |
| Preview và chụp trong app | **CameraX** `LifecycleCameraController`/`PreviewView`/`ImageCapture` | **AVFoundation** `AVCaptureSession`/`AVCapturePhotoOutput`/`AVCaptureVideoPreviewLayer` | Overlay, capture UX riêng |
| Phân tích từng khung để quét QR | CameraX `ImageAnalysis` + decoder, hoặc system scan API có sẵn | AVFoundation metadata/video output hoặc API scan hệ thống tùy OS | Nhận dạng liên tục |
| Quay video với UX riêng | CameraX `VideoCapture`/`Recorder` | `AVCaptureMovieFileOutput`/AVFoundation camera pipeline | Cần file video và kiểm soát ghi |
| Điều khiển camera sâu, thiết bị chuyên biệt | Camera2 khi CameraX không đáp ứng | AVFoundation thiết lập input, outputs, device controls | Đặc tính thấp tầng có kiểm chứng |
| Chỉ lưu/chia sẻ ảnh sau chụp | App-private file, `MediaStore`/SAF/FileProvider nếu cần | App sandbox, Photos add-only hoặc share sheet | Tách capture khỏi publication |

**Quy tắc chọn:** nếu hệ thống đã cung cấp một tác vụ hoàn chỉnh, **đừng mở camera pipeline tùy biến chỉ để lấy một JPEG**. Nếu UX yêu cầu realtime preview, overlay/analysis, điều khiển liên tục và đồng bộ khung hình, system camera Intent/Picker không cung cấp hợp đồng đầy đủ; nên dùng API camera trong ứng dụng.

### 2.1. Câu hỏi ra quyết định

- App có cần hiển thị preview dưới một overlay tự thiết kế không?
- Người dùng có cần chọn lens, torch, focus, zoom, shutter riêng, hay chỉ chụp xong trả file?
- Có cần phân tích từng frame, quay video, kết hợp microphone, thu đa camera?
- Có chấp nhận người dùng rời app sang giao diện camera khác và có thể Cancel không?
- File cần được lưu ở app-private storage, MediaStore/Photos hoặc location người dùng chọn?
- Khi app vào nền, **có phải dừng camera không**, và có contract hệ điều hành cho background capture không?
- Camera có thể thiếu, bị chiếm dụng, bị user từ chối quyền hoặc bị OS chặn; fallback là gì?
- Ảnh cần phục hồi sau cold start, cần upload offline và scope theo tài khoản không?

**Độ phức tạp tăng theo mức kiểm soát.** CameraX/AVFoundation đòi quản lý vòng đời, permission, threading, resources, tính tương thích thiết bị và kiểm thử thực tế. “Làm nhiều hơn” không tự đồng nghĩa UX tốt hơn.

## 3. Chọn API dựa trên năng lực cần, không dựa vào ngôn ngữ UI

~~~mermaid
flowchart TD
    A["Người dùng yêu cầu ảnh/video"] --> B{"Ảnh đã có hay chụp mới?"}
    B -->|Đã có| P["Photo Picker / PhotosPicker"]
    B -->|Chụp mới| C{"Cần preview/overlay/analysis riêng?"}
    C -->|Không| D["System camera activity / UIImagePickerController"]
    C -->|Có| E{"Nền tảng?"}
    E -->|Android| F["CameraX Controller hoặc Provider"]
    E -->|iOS| G["AVCaptureSession + Photo/Video/Metadata outputs"]
    F --> H["App-owned file / validated media"]
    G --> H
    D --> H
    P --> H
    H --> I["Local DB/outbox theo owner"]
    I --> J["Backend nhận file và xác minh quyền"]
~~~

**Giới hạn:** một tính năng scan barcode có thể có system scanner chuyên dụng do OS hoặc dịch vụ cung cấp, nên không phải lúc nào cũng cần tự mở `ImageAnalysis`. Tương tự, iOS một số phiên bản cung cấp trải nghiệm scan document/code bằng controller hệ thống; chọn theo khả năng OS và requirement, không cố ép một API cho mọi đời máy.

## 4. Các khái niệm thiết yếu của pipeline camera

| Khái niệm | Vai trò | Lỗi hay gặp |
| --- | --- | --- |
| Camera device/input | Nguồn hình từ camera trước/sau | Giả thiết mọi máy có camera sau |
| Preview surface/layer | Vẽ những gì cảm biến đang thấy | Preview crop khác output nhưng không được xử lý |
| Image capture | Tạo ảnh still có metadata/rotation | Lấy screenshot preview thay ảnh chất lượng cao |
| Frame analysis | Đọc từng frame để nhận dạng | Không đóng buffer → pipeline kẹt |
| Video recording | Ghi chuỗi hình và có thể âm thanh | Xin/mở micro ngoài nhu cầu |
| Lifecycle owner/session | Quyết định khi nào pipeline hoạt động | Camera vẫn chạy sau rời màn |
| Capture callback/delegate | Báo thành công/lỗi **của thiết bị** | Coi callback là server ACK |
| File staging/manifest | Giữ kết quả bền vững và phân quyền nội bộ | Lưu file public hoặc giữ bitmap trong RAM |
| Permission/usage description | OS cho phép app dùng camera/micro | Xin quyền Photos/Storage để được chụp |
| Camera capabilities | Lens/flash/focus/range/format hỗ trợ | Ép tính năng không có trên phần cứng |

Một ảnh đi từ **sensor → image pipeline → encoded bytes/file → importer → repository → backend**. Từng bước có lỗi và trạng thái riêng. Không dùng một Boolean `isSuccess` cho “camera đã mở”, “ảnh đã chụp”, “file đã lưu” và “server đã nhận”.

## 5. Quyền và khai báo: Camera khác Photos và Microphone

### 5.1. Android

Camera trong app qua CameraX/Camera2 cần permission `android.permission.CAMERA` theo quy định Android. Luồng tốt:

1. Người dùng mở tính năng chụp.
2. App kiểm tra camera có sẵn và permission hiện tại.
3. Nếu chưa cấp, hiển thị lời giải thích ngắn theo ngữ cảnh rồi yêu cầu `CAMERA` qua Activity Result.
4. Nếu Denied, vẫn cho phép chọn ảnh đã có hoặc nhập chứng từ theo đường khác.
5. Sau khi được cấp, mới bind camera use cases.
6. Nếu permission bị đổi qua Settings khi app rời màn, kiểm tra lại trước khi resume/bind; không giữ trạng thái Granted giả.

**Chỉ chụp ảnh và lưu vào app-private storage thường không đòi quyền đọc toàn thư viện hoặc all-files access.** Muốn xuất ảnh ra MediaStore/album dùng API tương ứng, với hành vi quyền theo Android version. Khi quay video **có âm thanh**, cần `RECORD_AUDIO` nếu app tự thu mic; quay video **không tiếng** không nên xin microphone.

### 5.2. Camera app hệ thống qua Intent

Nếu **ủy quyền tác vụ chụp cho camera app khác** bằng `ACTION_IMAGE_CAPTURE`/`TakePicture`, Android có cơ chế cho phép app giao việc mà không tự thao tác camera device. Tuy nhiên **nếu app có khai báo `CAMERA` nhưng quyền đó đang bị từ chối**, một số luồng/phiên bản có thể phát lỗi khi mở Intent chụp. Hãy kiểm tra manifest và quy định OS thay vì khẳng định “system camera luôn bỏ qua mọi quyền”.

### 5.3. iOS

Tự capture qua AVFoundation phải khai báo `NSCameraUsageDescription` trong `Info.plist`. Kiểm tra `AVCaptureDevice.authorizationStatus(for: .video)` trước khi cấu hình và sử dụng, `requestAccess(for: .video)` khi chưa quyết định. Hệ thống có thể trả:

- `.notDetermined`: chưa hỏi; yêu cầu đúng lúc user cần tính năng.
- `.authorized`: được cấp; vẫn kiểm tra phần cứng/camera availability.
- `.denied`: user từ chối; hướng dẫn mở Settings nếu cần.
- `.restricted`: giới hạn theo OS/chính sách quản trị; không tự liên tục xin lại.

Nếu **thu âm** cần xin quyền micro và `NSMicrophoneUsageDescription` theo loại API; đừng khai báo và xin microphone chỉ để chụp still photo. Chụp vào **sandbox ứng dụng** không tự yêu cầu quyền toàn bộ Photo Library; muốn **ghi ảnh vào thư viện Photos** cần API/usage description/quyền phù hợp (cân nhắc add-only khi nhu cầu chỉ ghi).

### 5.4. Ma trận quyền tối thiểu

| Tác vụ | Camera | Microphone | Đọc Photos/Media rộng |
| --- | --- | --- | --- |
| Chọn ảnh đã chụp qua picker | Không nhất thiết | Không | Không, nếu picker đáp ứng |
| CameraX preview/chụp ảnh | **Có** | Không | Không để lưu app-private |
| Android system camera action | Phụ thuộc đường khai báo/OS; app có thể không tự xin | Không cho still | Không để nhận đúng output URI |
| AVFoundation chụp ảnh | **Có** + purpose string | Không | Không để lưu sandbox |
| Tự quay video có tiếng | **Có** | **Có** | Không nếu chỉ ghi file nội bộ |
| Tự quay video không tiếng | **Có** | Không | Không nếu chỉ ghi nội bộ |
| Chia sẻ file đã lưu | Không cần camera mới | Không | Không nếu chỉ share đúng file |

**Permission của OS không thay backend authorization.** Nhân viên B có thể được cấp CAMERA trên thiết bị nhưng không có quyền upload ảnh cho đơn 73.

## 6. Android: chụp nhanh bằng Activity Result TakePicture

Nếu chỉ cần ảnh chứng từ, có thể giao cho camera app của hệ thống qua `ActivityResultContracts.TakePicture`. Contract nhận **`content://` URI đích**, camera app ghi ảnh ở đó, callback báo thành công/thất bại theo contract. App phải tạo nơi ghi trước khi gọi camera và quản lý URI sao cho app nhận được file sau khi camera app kết thúc.

### 6.1. Chuẩn bị FileProvider

Khi dùng file trong app-private storage, cần khai báo `androidx.core.content.FileProvider` với `android:exported="false"`, `android:grantUriPermissions="true"` và `meta-data` trỏ tới `@xml/file_paths` chứa **chỉ thư mục được phép chia sẻ**. Authority trong manifest và code phải khớp, ví dụ `com.example.delivery.fileprovider`. Đừng khai báo `<root-path>` bao phủ toàn bộ filesystem chỉ để nhận một ảnh.

Ví dụ cấu hình minh họa (điều chỉnh `authorities` theo applicationId thực khi tích hợp):

~~~xml
<application>
    <provider
        android:name="androidx.core.content.FileProvider"
        android:authorities="com.example.delivery.fileprovider"
        android:exported="false"
        android:grantUriPermissions="true">
        <meta-data
            android:name="android.support.FILE_PROVIDER_PATHS"
            android:resource="@xml/camera_paths" />
    </provider>
</application>
~~~

Tệp `res/xml/camera_paths.xml` tương ứng:

~~~xml
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="proof_camera"
        path="camera-staging/" />
</paths>
~~~

Chỉ file dưới `filesDir/camera-staging/` được URI tương ứng; tránh chia sẻ các thư mục chứa token/outbox DB. Nếu applicationId khác ví dụ, phải cấu hình động authority qua manifest placeholder hoặc đồng bộ code/manifest theo build variant.

### 6.2. Kotlin: dùng URI output rõ ràng

~~~kotlin
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.FileProvider
import java.io.File

class TakePictureActivity : ComponentActivity() {
    private var pendingFile: File? = null
    private var pendingUri: Uri? = null

    private val takePicture = registerForActivityResult(
        ActivityResultContracts.TakePicture()
    ) { success ->
        val file = pendingFile
        if (success && file != null &&
            file.isFile && file.length() > 0L
        ) {
            // Chuyển sang repository để validate loại/size/hash,
            // gắn đúng account + order và commit local state.
            onCapturedFile(file)
        } else {
            file?.delete() // Dọn file tạm, không tạo proof giả.
            onCameraCancelledOrFailed()
        }
        pendingFile = null
        pendingUri = null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Ví dụ tối giản: UI gọi openSystemCamera().
        // Production phải persist pending capture manifest
        // trước khi launch để recover khi process chết.
    }

    fun openSystemCamera() {
        val folder = File(filesDir, "camera-staging")
        if (!folder.exists() && !folder.mkdirs()) {
            onCameraCancelledOrFailed()
            return
        }

        val file = File.createTempFile(
            "capture-", ".jpg", folder
        )
        val uri = FileProvider.getUriForFile(
            this,
            "com.example.delivery.fileprovider",
            file
        )
        pendingFile = file
        pendingUri = uri
        takePicture.launch(uri)
    }

    private fun onCapturedFile(file: File) {
        // Demo hook: import + DB transaction + outbox.
    }

    private fun onCameraCancelledOrFailed() {
        // Demo hook: hiển thị Cancel/Error khác nhau nếu cần.
    }
}
~~~

**Giới hạn quan trọng:** ví dụ giữ `pendingFile` trong RAM để minh họa luồng; khi camera app được mở, Android có thể kill process chủ. Để production-ready, **persist capture request ID, owner, URI/path app-owned và trạng thái Pending trước khi launch**, khôi phục trong `onCreate`/repository và kiểm tra kết quả file; dùng `SavedStateHandle`/saved state cho phần UI ngắn hạn nhưng không coi nó thay manifest bền vững xuyên force-stop/reboot. Một số camera app không tôn trọng mọi định dạng/flag; kiểm tra nội dung file sau callback và timeout/cancel theo policy.

### 6.3. Tại sao không dùng bitmap thumbnail từ Intent data?

Nếu dùng luồng `ACTION_IMAGE_CAPTURE` cũ mà không cung cấp URI output, nhiều camera app chỉ trả thumbnail nhỏ qua `data.extras["data"]`. Thumbnail không đủ làm chứng từ chất lượng cao. Với `TakePicture(uri)`, app chủ động xác định nơi nhận file đầy đủ; **không** lấy `File(uri.path)` vì content URI của FileProvider không phải raw filesystem path cho app khác.

### 6.4. Xử lý camera app bị thiếu hoặc không mở được

App có thể không có activity xử lý camera, có camera device bị vô hiệu bởi policy, hoặc implementation camera app lỗi. Không coi callback `false` luôn nghĩa user chủ động Cancel; có thể là lỗi capture/thiếu quyền/file không ghi được. Hãy cung cấp fallback “Chọn ảnh có sẵn” hoặc hướng dẫn rõ và không báo “Đã chụp” nếu file chưa được kiểm tra.

## 7. Android CameraX: khi ứng dụng cần preview và shutter riêng

**CameraX** là lựa chọn mặc định phù hợp cho nhiều camera use case Android hiện đại, quản lý phần lớn khác biệt Camera2/vòng đời thiết bị. Hai hướng tích hợp:

- **`LifecycleCameraController`:** API cấp cao phù hợp luồng cơ bản, đi kèm `PreviewView`, xử lý preview, takePicture, focus/zoom và chuyển use cases.
- **`ProcessCameraProvider`:** tự cấu hình `Preview`, `ImageCapture`, `ImageAnalysis`, `VideoCapture`, `CameraSelector` và bind vào LifecycleOwner; linh hoạt hơn cho use case đồng thời hoặc xử lý riêng.
- **Camera2:** API mức thấp dành cho nhu cầu không được CameraX hỗ trợ/đáp ứng, đòi tự quản nhiều chi tiết camera device/session/request và tương thích phần cứng.

Theo kiến trúc CameraX, **`Preview` hiển thị**, **`ImageCapture` lưu ảnh**, **`ImageAnalysis` cung cấp CPU-accessible frames**, **`VideoCapture` xử lý video**. Không nên render frame analyzer lên UI như ảnh full resolution nếu không có nhu cầu.

### 7.1. Các thành phần cần có

~~~mermaid
flowchart LR
    P["LifecycleOwner (Activity/Fragment)"] --> CTRL["LifecycleCameraController"]
    CTRL --> PV["PreviewView"]
    CTRL --> IC["ImageCapture → output file"]
    CTRL --> IA["ImageAnalysis → frame decoder"]
    PERM["CAMERA granted"] --> CTRL
    IC --> STORE["App-private staging → DB/outbox"]
    IA --> UI["QR result / UI model"]
~~~

Với `CameraProvider`, thay Controller bằng provider + các use cases được bind; **không** khởi tạo cả hai pipeline tranh camera trên cùng màn.

### 7.2. Chọn dependency và phiên bản đúng project

Một app dùng Controller thường có các artifact CameraX tương ứng: `androidx.camera:camera-core`, `camera-camera2`, `camera-lifecycle`, `camera-view` và các artifact/video phụ nếu cần. **Các module phải dùng bộ phiên bản CameraX tương thích**, và AndroidX Activity/Fragment/Compose lifecycle cần được kiểm tra cùng nhau. Bài không đóng đinh version Gradle; đối chiếu release notes/official guides khi triển khai.

## 8. CameraX Controller: preview gắn lifecycle, không gắn vòng đời recomposition

Ví dụ Kotlin tạo `PreviewView` và Controller trong Activity. UI có thể gọi `onCapturePressed` khi user bấm nút đã được xây ở layout/Compose wrapper. Chỉ bind sau khi đã được cấp CAMERA.

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.view.CameraController
import androidx.camera.view.LifecycleCameraController
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat

class ProofCameraXActivity : ComponentActivity() {
    private lateinit var previewView: PreviewView
    private var controller: LifecycleCameraController? = null

    private val requestCamera = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) bindCamera()
        else showPermissionDenied()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        previewView = PreviewView(this)
        setContentView(previewView) // Demo: thêm shutter UI riêng.
        ensureCameraPermission()
    }

    private fun ensureCameraPermission() {
        if (ContextCompat.checkSelfPermission(
                this, Manifest.permission.CAMERA
            ) == PackageManager.PERMISSION_GRANTED
        ) {
            bindCamera()
        } else {
            requestCamera.launch(Manifest.permission.CAMERA)
        }
    }

    private fun bindCamera() {
        if (controller != null) return
        val camera = LifecycleCameraController(this)
        camera.cameraSelector = CameraSelector.DEFAULT_BACK_CAMERA
        camera.setEnabledUseCases(CameraController.IMAGE_CAPTURE)
        previewView.controller = camera
        camera.bindToLifecycle(this)
        controller = camera
    }

    private fun showPermissionDenied() {
        // Cho phép chọn ảnh đã có / mở Settings / thử lại.
    }
}
~~~

**Điều kiện còn thiếu ở demo:** khai báo `CAMERA` trong manifest, camera availability, lens hỗ trợ, handling exception từ bind, permission thay đổi khi app từ Settings trở lại, UI shutter, output file, lỗi camera và test trên API/thiết bị thật. `LifecycleCameraController` cho phép LifecycleOwner quyết định stream, nhưng không có nghĩa app có thể mở camera trong background bất cứ lúc nào.

### 8.1. Vì sao không tạo Controller trong mỗi Composable?

Compose có thể recomposition rất nhiều lần; khởi tạo `LifecycleCameraController` trong `@Composable` mà không `remember`/owner đúng dễ gây duplicate binding, giật preview và camera contention. Nếu dùng Compose, có thể host `PreviewView` trong `AndroidView` và **giữ camera controller** ở một owner phù hợp với vòng đời màn, kết hợp permission state, không coi recomposition như user event “mở lại camera”.

### 8.2. Khi chuyển camera trước/sau

Trước khi chọn `CameraSelector.DEFAULT_FRONT_CAMERA` hoặc rear, kiểm tra phần cứng đang có camera tương ứng. Một số device/tablet/emulator thiếu camera trước hoặc sau, hoặc lens bị admin vô hiệu. Chuyển lens có thể mất preview tạm thời; UI hiển thị Loading và quản lý các capture đang chạy. Đừng để callback ảnh từ lens cũ ghi đè ảnh mới sau camera switch nếu user đã bắt đầu capture mới.

## 9. CameraX ImageCapture: ghi ảnh ra file, sau đó kiểm tra bền vững

Camera preview là chuỗi frame để ngắm, còn ảnh chứng từ cần `ImageCapture` với output file/app-specific path. Với `LifecycleCameraController`, API takePicture có thể nhận `ImageCapture.OutputFileOptions` và callback.

~~~kotlin
import android.content.Context
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.view.LifecycleCameraController
import androidx.core.content.ContextCompat
import java.io.File

fun captureProofToAppFile(
    context: Context,
    controller: LifecycleCameraController,
    outputFile: File,
    onReady: (File) -> Unit,
    onError: (String) -> Unit
) {
    // outputFile được sinh bởi repository trong thư mục
    // app-private; callback này chưa có DB/server ACK.
    val options = ImageCapture.OutputFileOptions.Builder(
        outputFile
    ).build()

    controller.takePicture(
        options,
        ContextCompat.getMainExecutor(context),
        object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(
                output: ImageCapture.OutputFileResults
            ) {
                if (!outputFile.isFile ||
                    outputFile.length() <= 0L
                ) {
                    outputFile.delete()
                    onError("Camera không ghi được ảnh hợp lệ")
                    return
                }
                onReady(outputFile) // Validate/stage/commit tiếp.
            }

            override fun onError(
                exception: ImageCaptureException
            ) {
                outputFile.delete()
                onError("Chụp ảnh thất bại")
            }
        }
    )
}
~~~

**Không đủ cho production nếu chỉ kiểm tra `length > 0`:** cần giới hạn size, kiểm tra format/signature/decoder, metadata orientation, quyền ghi, storage quota, hash, app-private owner và transaction file reference + outbox. Nếu app cần giữ EXIF/hình gốc có độ phân giải cao, tránh decode/nén lại nhiều lần tùy tiện. Trong một lần capture, **chặn double-tap** hoặc gán request ID duy nhất để không ghi đè file cùng tên.

### 9.1. Lựa chọn giữa latency và chất lượng

`ImageCapture` có chế độ ưu tiên độ trễ hoặc chất lượng. Một ứng dụng xác nhận giao hàng có thể ưu tiên thao tác nhanh nhưng chứng từ cần đọc rõ, đặc biệt ánh sáng yếu. Đừng quyết định chỉ theo tên chế độ: đo ảnh thực trên vài thiết bị, kiểm tra blur, glare, độ phân giải, kích thước, lưu offline và thời gian tới lúc UI có preview chụp xong.

### 9.2. Ảnh trong RAM hay file?

- **File output:** hợp lý cho ảnh chứng từ cần lưu lâu, upload offline và khôi phục sau process death.
- **In-memory image buffer:** hợp lý cho xử lý tức thời; phải đóng buffer, giới hạn RAM, không giữ full-res bitmap trong ViewModel/SavedState.
- **Image analysis stream:** thích hợp QR/ML realtime; không tự lưu từng frame thành ảnh chứng từ nếu người dùng chưa bấm shutter.

## 10. CameraX CameraProvider: khi cần phối hợp use cases hoặc tùy biến mạnh

`ProcessCameraProvider` cho phép tự bind các use cases. Ví dụ một màn đọc mã QR có preview và analyzer, đồng thời chụp chứng từ khi user xác nhận.

~~~kotlin
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageCapture
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.lifecycle.LifecycleOwner
import java.util.concurrent.Executor

fun configureCameraUseCases(
    provider: ProcessCameraProvider,
    owner: LifecycleOwner,
    viewfinder: PreviewView,
    analysisExecutor: Executor,
    imageAnalyzer: ImageAnalysis.Analyzer
): ImageCapture {
    val preview = Preview.Builder().build().apply {
        setSurfaceProvider(viewfinder.surfaceProvider)
    }
    val capture = ImageCapture.Builder().build()

    val analysis = ImageAnalysis.Builder()
        .setBackpressureStrategy(
            ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST
        )
        .build().apply {
            setAnalyzer(analysisExecutor, imageAnalyzer)
        }

    // Demo assumes this owner owns all these bound use cases.
    // Production tránh unbindAll() nếu pipeline khác dùng provider.
    provider.bindToLifecycle(
        owner,
        CameraSelector.DEFAULT_BACK_CAMERA,
        preview,
        capture,
        analysis
    )
    return capture
}
~~~

Đây là **mã khung minh họa phần bind**, chưa có phần lấy provider bất đồng bộ qua `ProcessCameraProvider.getInstance(context)`, permission, xử lý camera không có, bind conflicts, chọn resolution/rotation và teardown. `bindToLifecycle` có thể thất bại nếu tổ hợp use cases/capability không được hỗ trợ. Giới hạn cùng lúc Preview + ImageCapture + ImageAnalysis khác nhau tùy camera, cấu hình và độ phân giải; không khẳng định mọi máy hỗ trợ mọi tổ hợp.

### 10.1. Không dùng `unbindAll()` tùy tiện

Một số sample gọi `provider.unbindAll()` trước khi bind lại. Trong app lớn có thể có các use cases khác đang dùng cùng provider: thao tác này có thể gây gián đoạn ngoài ý muốn. Cần một owner riêng quản lý use cases, quản lý session, và unbind đúng nhóm khi cần cấu hình lại; bảo đảm không có hai màn camera cùng tranh quyền mà không được kiểm soát.

## 11. Android ImageAnalysis: mọi ImageProxy phải được đóng

`ImageAnalysis` cấp `ImageProxy` từ camera pipeline. Analyzer dùng frame để đọc QR/barcode, OCR hoặc tính đặc trưng. **Đây là tài nguyên mượn tạm**, không phải bản sao ảnh dài hạn.

~~~kotlin
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy

class QuickFrameAnalyzer(
    private val onFrameInfo: (
        width: Int,
        height: Int,
        rotationDegrees: Int
    ) -> Unit
) : ImageAnalysis.Analyzer {

    override fun analyze(image: ImageProxy) {
        try {
            onFrameInfo(
                image.width,
                image.height,
                image.imageInfo.rotationDegrees
            )
            // Nếu decode frame đồng bộ, làm trong try.
            // Nếu decoder bất đồng bộ, xem hướng dẫn bên dưới.
        } finally {
            image.close() // Bắt buộc trả buffer.
        }
    }
}
~~~

**Lỗi kinh điển:** nếu quên `image.close()`, camera sẽ bị nghẽn hoặc ngừng cấp frame tiếp theo. Nếu dùng ML Kit/decoder **bất đồng bộ**, **không** đóng `ImageProxy` ngay sau khi khởi động task khi decoder vẫn đang đọc các planes; chuyển việc đóng vào callback hoàn tất cả success/failure/cancellation (hoặc copy nội dung cần thiết trước), và đảm bảo đóng đúng một lần.

### 11.1. Backpressure là quyết định nghiệp vụ

| Strategy | Hành vi | Phù hợp |
| --- | --- | --- |
| `STRATEGY_KEEP_ONLY_LATEST` | Bỏ frame cũ nếu analyzer chậm | QR scanner UI chỉ cần frame gần nhất |
| `STRATEGY_BLOCK_PRODUCER` | Có thể làm chậm pipeline khi queue đầy | Thuật toán thật sự cần dãy frame và có khả năng theo kịp |

Không giả định `KEEP_ONLY_LATEST` phù hợp cho đếm vật thể theo tất cả frame hoặc phân tích motion chính xác theo thời gian. Với QR, thường nên **throttle scan và de-duplicate kết quả**, tránh mở màn chi tiết 5 lần khi cùng một mã hiện trong nhiều frame.

### 11.2. Rotation và tọa độ trong analyzer

`image.imageInfo.rotationDegrees` mô tả phép xoay cần thiết để biểu diễn dữ liệu đúng hướng theo target rotation. `ImageProxy` còn có width/height/planes/cropRect; bounding box decoder ở hệ tọa độ frame phải được **map sang PreviewView** đã scale/crop/rotate. Nếu không, hình chữ nhật overlay QR có thể lệch khi chuyển portrait/landscape. Không “sửa” bằng hardcode 90° cho mọi camera.

### 11.3. Chạy analyzer ngoài UI thread

Các phép decode QR/OCR/ML có thể đắt CPU. Dùng executor phù hợp, giới hạn tần số, đo latency và tránh gửi bitmap full frame vào main thread. Khi navigation away hoặc permission revoke, clear analyzer/unbind để không còn callback vào ViewModel đã hủy; nếu task bất đồng bộ trả muộn, kiểm tra request generation/lifecycle trước khi cập nhật UI.

## 12. Android Camera2: dùng khi CameraX chưa đủ

Camera2 cho phép cấu hình chi tiết hơn về capture requests, output surfaces, camera characteristics và một số khả năng nâng cao. Cái giá là nhiều trạng thái hơn:

- Mở thiết bị camera bất đồng bộ, handle `onOpened`/`onDisconnected`/`onError`.
- Quản lý capture session, surfaces và output formats.
- Quản lý request repeating cho preview, still capture, focus/exposure/flash.
- Xử lý permissions, threads, race open/close và lỗi khi thiết bị khác chiếm camera.
- Tự kiểm tra capability như manual sensor control, RAW/DNG, logical/physical multi-camera, stream combination.
- Xử lý orientation và metadata/crop, vốn CameraX giải quyết phần lớn cho use case thông thường.

**Quy tắc:** dùng CameraX nếu đáp ứng yêu cầu, chỉ chuyển Camera2 khi có feature thật sự thiếu và đội có khả năng kiểm thử trên nhiều phần cứng/API levels. Camera2 không đồng nghĩa “ảnh luôn đẹp hơn” hoặc “không cần Camera permission”.

## 13. Video capture khác photo capture: đặc biệt là microphone

CameraX có `VideoCapture`/`Recorder` và AVFoundation có `AVCaptureMovieFileOutput`/pipeline ghi video. Khi sản phẩm yêu cầu biên bản video, cần bổ sung:

| Vấn đề | Ảnh still | Video |
| --- | --- | --- |
| Input | Camera | Camera, có thể microphone |
| Kích thước | Thường KB/MB | Có thể hàng trăm MB/phút |
| Độ trễ | Một capture | Duration và file finalize |
| Storage | File image + EXIF | Container/codec, duration, orientation, metadata |
| Lỗi | Capture fail/saved file lỗi | Stop giữa chừng, finalize, disk full, thermal |
| Permissions | CAMERA/NSCameraUsageDescription | CAMERA; thêm microphone nếu record audio |
| Background | Chụp lúc foreground | Background recording chịu OS policy đặc thù |
| UX | Shutter, retake | Start/Stop/Pause nếu API hỗ trợ, elapsed time |
| Upload | Có thể một file | Cần resumable/chunking nếu backend hỗ trợ |

**Quan trọng:** video record callback “Finalize” là **thành công của pipeline ghi**, chưa phải server ACK. Khi đang ghi video, không tự chuyển vào background và hứa camera/mic tiếp tục nếu app không có capability và policy OS phù hợp. Hạn chế camera/micro khi user không chủ động ghi; hiển thị indicator rõ ràng.

### 13.1. Không xin microphone để “phòng khi cần”

Nếu sản phẩm chỉ quay video **không âm thanh**, không bật track audio hoặc permission micro. Nếu cho phép bật âm thanh, yêu cầu quyền vào đúng lúc, giải thích rõ, và có hành vi rõ khi Denied: quay không tiếng hoặc không ghi, tùy contract. File không có audio track **khác** file có audio bị mute; backend và UX không nên giả định chúng giống nhau.

## 14. iOS: khi nào dùng camera UI hệ thống, khi nào dùng AVFoundation?

Trên iOS, **`UIImagePickerController`** có thể mở giao diện camera sẵn cho tác vụ đơn giản (`sourceType = .camera`). Nó **không** cung cấp pipeline preview/điều khiển chuyên sâu như AVFoundation. **`PhotosPicker`/`PHPicker`** dành cho **chọn nội dung đã có**, không thay thế việc tạo ảnh mới bằng camera device.

| Yêu cầu | Phù hợp hơn |
| --- | --- |
| Chụp một ảnh, chấp nhận camera UI sẵn | `UIImagePickerController` khi camera source khả dụng |
| Preview tùy biến, overlay, thay lens/flash/focus | `AVCaptureSession` và UI riêng |
| Quét QR trực tiếp liên tục | AVFoundation metadata/video output hoặc scanner UI hệ thống có hỗ trợ |
| Chọn ảnh từ thư viện | `PhotosPicker`/`PHPicker`, không xin quyền camera |
| Chụp video có audio riêng | AVFoundation video/micro pipeline và quyền riêng |
| Lưu ảnh đã chụp vào sandbox | FileManager/data file |
| Xuất ảnh vào Photos | PhotoKit/add-only flow phù hợp quyền, không nhầm với CAMERA |

Đừng tự tạo `AVCaptureSession` trong mỗi lần SwiftUI `body` được tính lại. Một capture engine có tuổi thọ tương ứng camera screen/scene, hoạt động trên serial session queue và giao trạng thái cho UI actor.

## 15. iOS UIImagePickerController: đơn giản nhưng phải quản lý kết quả

Ví dụ UIKit sử dụng camera sẵn có. Class delegate giữ callback xử lý ảnh; với dữ liệu lớn, tránh dùng `UIImage`/`jpegData` như cách lưu duy nhất.

~~~swift
import UIKit

final class SimplePhotoCamera: NSObject,
    UIImagePickerControllerDelegate,
    UINavigationControllerDelegate {

    var onImage: ((UIImage) -> Void)?
    var onCancel: (() -> Void)?

    func present(from parent: UIViewController) {
        guard UIImagePickerController.isSourceTypeAvailable(
            .camera
        ) else {
            onCancel?() // Có thể hiển thị No Camera.
            return
        }

        let picker = UIImagePickerController()
        picker.sourceType = .camera
        picker.mediaTypes = ["public.image"]
        picker.delegate = self
        parent.present(picker, animated: true)
    }

    func imagePickerController(
        _ picker: UIImagePickerController,
        didFinishPickingMediaWithInfo info:
            [UIImagePickerController.InfoKey: Any]
    ) {
        picker.dismiss(animated: true)
        if let image = info[.originalImage] as? UIImage {
            onImage?(image)
        } else {
            onCancel?()
        }
    }

    func imagePickerControllerDidCancel(
        _ picker: UIImagePickerController
    ) {
        picker.dismiss(animated: true)
        onCancel?()
    }
}
~~~

**Yêu cầu:** có `NSCameraUsageDescription` khi chụp qua camera; camera source có thể không khả dụng trên simulator, thiết bị không camera hoặc theo chính sách. Với AVFoundation/Camera UI, phải kiểm tra quyền Camera và hướng dẫn khi bị từ chối. `UIImagePickerController` cung cấp ảnh trong memory cho ví dụ; production cần **encode/stage có giới hạn, giữ metadata/hướng hợp lý, không giữ nguyên full-res UIImage trong SwiftUI state lâu dài**.

### 15.1. Tại sao không chọn UIImagePickerController cho mọi luồng?

- Không cung cấp camera pipeline riêng để vẽ overlay gắn đúng crop/scale.
- Không phải framework phân tích frame realtime.
- Không thích hợp nếu cần kiểm soát camera sâu hoặc phức hợp video/analysis.
- Không có lời hứa ảnh đầu ra luôn cùng encoding/metadata nếu app chỉ lấy `UIImage`.
- Khi yêu cầu chọn media đã có, hệ thống có những picker hiện đại, quyền hẹp hơn.

Nếu camera UI hệ thống đủ chức năng, đây vẫn là một phương án giảm công phát triển; chọn dựa trên trải nghiệm/availability cần thiết, không dựa vào định kiến “cũ là không dùng được”.

## 16. iOS AVFoundation: capture session là chủ sở hữu camera pipeline

Khi cần preview tùy biến, overlay quét mã hoặc điều khiển lens/flash/focus trong ứng dụng, iOS cung cấp **AVFoundation**. Những thành phần cốt lõi:

| Thành phần | Trách nhiệm | Ghi chú |
| --- | --- | --- |
| `AVCaptureDevice` | Thiết bị camera/micro cụ thể | Kiểm tra availability và position |
| `AVCaptureDeviceInput` | Đưa camera vào capture session | Khởi tạo có thể ném lỗi |
| `AVCaptureSession` | Kết nối inputs/outputs và quản lý luồng capture | Configure + start/stop trên session queue |
| `AVCaptureVideoPreviewLayer` | Hiển thị live preview lên UIKit/Core Animation | Preview không phải file ảnh |
| `AVCapturePhotoOutput` | Chụp still photo qua photo settings/delegate | Xử lý encoded data và metadata |
| `AVCaptureMovieFileOutput` | Quay file video theo contract | Cần kiểm tra âm thanh và interruption |
| `AVCaptureVideoDataOutput` | Cấp từng sample buffer cho custom analysis | Giữ buffer ngắn, tránh nghẽn pipeline |
| `AVCaptureMetadataOutput` | Nhận QR/barcode metadata từ camera | Kiểm tra loại mã hỗ trợ |
| `AVCaptureConnection` | Kết nối rotation/mirroring, orientation giữa input/output | Kiểm tra phiên bản OS/camera mode |
| `AVCapturePhotoSettings` | Cài đặt chụp ảnh của một lần capture | Không bật tính năng unsupported |

Một session có thể có nhiều outputs nhưng **không phải mọi tổ hợp đều được phép** hoặc chạy ổn định trên mọi thiết bị. Camera trước/sau, wide/ultra-wide/telephoto, RAW/HEIF/JPEG, Live Photos và đa camera có ràng buộc theo hardware, session preset, output settings và OS. Chỉ bật các feature có thực sự yêu cầu, kiểm tra `canAddInput`/`canAddOutput` trước khi thêm.

### 16.1. Luồng cấu hình và chạy

~~~mermaid
sequenceDiagram
    participant UI as SwiftUI/UIKit
    participant Auth as Camera authorization
    participant Q as Serial session queue
    participant Session as AVCaptureSession
    participant File as Staging repository

    UI->>Auth: User opens proof camera
    Auth-->>UI: authorized/denied
    UI->>Q: Configure if authorized
    Q->>Session: beginConfiguration
    Q->>Session: add device input + photo output
    Q->>Session: commitConfiguration
    Q->>Session: startRunning
    Session-->>UI: AVCaptureVideoPreviewLayer renders
    UI->>Q: User taps shutter
    Q->>Session: capturePhoto(settings, delegate)
    Session-->>Q: didFinishProcessingPhoto / error
    Q->>File: Stage + validate encoded photo
    File-->>UI: Local draft saved (not server ACK)
~~~

**Không chạy `startRunning()` đồng bộ trên UI main thread**; thiết lập và start camera có thể block. Một **serial session queue** giúp tránh race giữa thay lens, cấu hình, start/stop và capture. Với Swift Concurrency/Swift 6, cần tuân thủ actor isolation/Sendable theo phiên bản SDK; các snippet dưới đây mô tả integration cơ bản, không thay audit concurrency của bản phát hành.

### 16.2. Đọc chính xác authorization

~~~swift
import AVFoundation

func requestCameraAccess(
    onResult: @escaping (Bool) -> Void
) {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        onResult(true)

    case .notDetermined:
        AVCaptureDevice.requestAccess(for: .video) { granted in
            onResult(granted)
        }

    case .denied, .restricted:
        onResult(false)

    @unknown default:
        onResult(false)
    }
}
~~~

**Chú ý:** callback `requestAccess` không được bảo đảm trên main thread. Người gọi phải chuyển cập nhật UI về MainActor/main queue. Nếu từ chối, không tạo input hoặc gọi session.startRunning bất chấp policy. Đối với micro, kiểm tra quyền `.audio`/AVAudioSession theo use case; khai báo `NSMicrophoneUsageDescription` khi dùng. Xin Camera permission **lúc người dùng mở camera**, không tự bật camera khi onboarding của một ứng dụng giao nhận.

## 17. Swift: cấu hình session chụp ảnh bằng camera sau

Mã dưới đây là một **engine minh họa** cho still capture. Nó không gắn trực tiếp vào SwiftUI View; view sẽ sở hữu engine trong lifecycle phù hợp và dùng một wrapper cho preview. Session chạy trên serial queue; kết quả ảnh được truyền tới repository để stage, không gửi full-res bytes vào UI state.

~~~swift
import AVFoundation
import Foundation

final class ProofPhotoEngine: NSObject, AVCapturePhotoCaptureDelegate {
    let session = AVCaptureSession()

    private let sessionQueue = DispatchQueue(
        label: "delivery.camera.session"
    )
    private let photoOutput = AVCapturePhotoOutput()
    private var configured = false

    // Callback từ capture queue/delegate: caller đưa UI lên MainActor.
    var onEncodedPhoto: ((Data) -> Void)?
    var onFailure: ((String) -> Void)?

    func configureAndStart() {
        sessionQueue.async { [weak self] in
            guard let self else { return }

            if !self.configured {
                guard let device = AVCaptureDevice.default(
                    .builtInWideAngleCamera,
                    for: .video,
                    position: .back
                ) else {
                    self.onFailure?("Không có camera sau")
                    return
                }

                do {
                    let input = try AVCaptureDeviceInput(
                        device: device
                    )
                    self.session.beginConfiguration()
                    self.session.sessionPreset = .photo

                    guard self.session.canAddInput(input),
                          self.session.canAddOutput(
                            self.photoOutput
                          ) else {
                        self.session.commitConfiguration()
                        self.onFailure?("Cấu hình camera không hỗ trợ")
                        return
                    }

                    self.session.addInput(input)
                    self.session.addOutput(self.photoOutput)
                    self.session.commitConfiguration()
                    self.configured = true
                } catch {
                    self.onFailure?("Không mở được camera")
                    return
                }
            }

            if !self.session.isRunning {
                self.session.startRunning()
            }
        }
    }

    func capture() {
        sessionQueue.async { [weak self] in
            guard let self else { return }
            guard self.configured && self.session.isRunning else {
                self.onFailure?("Camera chưa sẵn sàng")
                return
            }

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
              let encoded = photo.fileDataRepresentation()
        else {
            onFailure?("Không xử lý được ảnh vừa chụp")
            return
        }

        onEncodedPhoto?(encoded)
    }

    func stop() {
        sessionQueue.async { [weak self] in
            guard let self else { return }
            if self.session.isRunning {
                self.session.stopRunning()
            }
        }
    }
}
~~~

### 17.1. Những điều còn phải triển khai trước khi dùng production

- **Chỉ gọi `configureAndStart` sau permission Authorized.** Trong ví dụ engine không tự xin quyền; caller dùng hàm mục 16.
- **Kiểm tra interruption/error của session:** có thể không start được khi camera bị app khác chiếm, thiết bị quá nóng hoặc đa nhiệm.
- **Lifecycle và thread:** không giữ engine chạy sau khi camera screen đóng; callback cập nhật UI phải chuyển về MainActor; `onEncodedPhoto` cần stage/validate ở tầng background, không decode/ghi file lớn trên main.
- **Không gọi capture liên tiếp khi chưa sẵn sàng:** chống double tap và quản lý request IDs. Khi có nhiều capture concurrent, cần ánh xạ `AVCaptureResolvedPhotoSettings.uniqueID`/settings của từng request tới đúng metadata/owner.
- **Giữ session configuration nhất quán:** trong bản nâng cao có thể cần thay input khi switch camera, kiểm tra hỗ trợ flash/zoom, chỉnh connection rotation và session presets.
- **Không chắc chắn định dạng là JPEG:** `fileDataRepresentation()` trả encoded data theo cài đặt và khả năng output; dùng model `EncodedPhoto` có UTType/metadata và xác minh encoding khi stage, không đặt tên `.jpg` bừa bãi.
- **Swift 6 strict concurrency:** isolation của properties/closures và các AVFoundation API có thể yêu cầu adapter actor/serial executor riêng; snippet không cam kết build nguyên xi cho mọi Xcode/iOS deployment target.

### 17.2. Capture callback chưa đồng nghĩa bền vững

`didFinishProcessingPhoto` có thể trả dữ liệu hợp lệ, nhưng app vẫn có thể chết trước khi file stage/DB commit. Một pipeline đúng cần:

1. Xác định `captureRequestId`, owner A/tenant/order 73 **trước shutter**.
2. Nhận encoded bytes từ delegate.
3. Kiểm tra dung lượng/format/kích thước, ghi vào file app-private (có thể dùng file staging).
4. Commit metadata file và draft/outbox trong persistent store.
5. Chỉ lúc đó UI báo **“Đã lưu trên thiết bị”**.
6. Sau khi server chấp nhận và trả receipt, mới báo **“Đã gửi”**.

**Không lưu `Data` lớn chỉ vào `@State`/`ObservableObject`** vì nó không bền qua process death và có thể làm UI chiếm bộ nhớ lớn.

## 18. Hiển thị preview AVFoundation trong SwiftUI: bridge một UIView có layer riêng

`AVCaptureVideoPreviewLayer` vẽ live video của capture session. SwiftUI có thể dùng `UIViewRepresentable` để host một `UIView` có layer class này, thay vì liên tục dựng lại session khi View update.

~~~swift
import AVFoundation
import SwiftUI
import UIKit

final class CameraPreviewSurface: UIView {
    override class var layerClass: AnyClass {
        AVCaptureVideoPreviewLayer.self
    }

    var previewLayer: AVCaptureVideoPreviewLayer {
        layer as! AVCaptureVideoPreviewLayer
    }
}

struct PhotoCameraPreview: UIViewRepresentable {
    let session: AVCaptureSession

    func makeUIView(context: Context) -> CameraPreviewSurface {
        let view = CameraPreviewSurface()
        view.previewLayer.session = session
        view.previewLayer.videoGravity = .resizeAspectFill
        return view
    }

    func updateUIView(
        _ uiView: CameraPreviewSurface,
        context: Context
    ) {
        if uiView.previewLayer.session !== session {
            uiView.previewLayer.session = session
        }
    }
}
~~~

**Tách biệt:** SwiftUI chịu trách nhiệm bố cục, nút chụp, accessibility và phản ánh trạng thái; engine `ProofPhotoEngine` sở hữu session và xử lý capture. `.resizeAspectFill` **cắt (crop)** một phần hình xem trước để lấp đầy view; nếu cần overlay khớp vùng ảnh, phải ánh xạ tọa độ crop/rotation/mirroring, không cho rằng screenshot preview bằng output photo.

### 18.1. Camera preview có thể đen mà không phải lỗi layout

- Chưa cấp Camera permission hoặc bị Denied/Restricted.
- Session chưa cấu hình/start xong.
- Camera bị hệ thống/app khác chiếm hoặc có interruption.
- App background/scene inactive, OS dừng capture.
- Thiết bị không có camera/simulator không có nguồn ảnh thật.
- Session bị kết nối sai input/output/layer.
- Preview layer che bởi view khác hoặc kích thước là 0.

UI nên có trạng thái **RequestingPermission, Starting, PreviewReady, Capturing, Interrupted, Failed, Unavailable**; không kết luận “camera đã chạy” chỉ vì layer đã có trên màn.

## 19. iOS điều khiển lens, flash, focus và rotation đúng khả năng

### 19.1. Chọn camera trước/sau và mirror

`AVCaptureDevice.default(_:for:position:)` tìm thiết bị theo loại/lens/position đã yêu cầu; có thể trả `nil`. Chuyển camera thường là **thay input trong session configuration**, kiểm tra `canAddInput` và tránh config trong khi capture đang diễn ra. Camera trước có thể cần hiển thị preview dạng gương, còn file output có metadata/flags khác — không mặc định preview mirror và ảnh lưu giống hệt nhau.

### 19.2. Flash không đồng nghĩa torch

- **Flash** thường là đèn chớp dành cho một ảnh still; kiểm tra camera/output hỗ trợ.
- **Torch** là đèn sáng liên tục khi preview/video, có thể không khả dụng trên lens/thiết bị hiện tại.
- Không buộc torch bật khi user rời màn; xử lý thermal/battery và trạng thái switch lens.
- UI cần chế độ Off/Auto/On nếu API và thiết bị hỗ trợ; đừng hiển thị nút Flash hoạt động trên camera không flash.

### 19.3. Focus, exposure và zoom

- Android CameraX Controller có sẵn hành vi tap-to-focus/pinch-to-zoom trong cấu hình cơ bản, nhưng vẫn phải xử lý trạng thái Unsupported/CameraBusy.
- Với AVFoundation, các thao tác như `focusPointOfInterest`, `exposurePointOfInterest`, `videoZoomFactor` cần kiểm tra `isFocusPointOfInterestSupported`, range, lock configuration đúng API; không đặt mọi thiết bị vào cùng zoom 10x.
- Tọa độ chạm màn hình phải map qua preview crop/rotation/mirror sang vùng normalized của camera; nếu không, chạm vào góc trên trái có thể focus ở sai chỗ.
- Các chức năng manual ISO/shutter/RAW/đa camera không được coi khả dụng chỉ vì API có tên.

### 19.4. Xoay preview khác xoay file được mã hóa

`UIWindowScene.interfaceOrientation`/layout hiện tại là trạng thái giao diện; `AVCaptureConnection`/rotation APIs liên quan output là vấn đề khác. Trên iOS hiện đại, một số API hỗ trợ **rotation coordinator** và `videoRotationAngle`; ở OS cũ API có thể khác và một số thuộc tính cũ bị deprecated. Cần kiểm tra SDK target/available API, chụp ảnh qua cả portrait/landscape và xem **orientation metadata**. Không lấy `UIDevice.current.orientation` như một góc luôn hợp lệ vì có `faceUp`, `faceDown`, `unknown`.

## 20. Quét QR và phân tích frame: phân biệt preview, metadata và image analysis

Nhận dạng mã QR thường cần một trong ba cách:

1. Dùng **system scanner** có sẵn và đáp ứng UX, để giảm code camera tùy biến.
2. Android CameraX `ImageAnalysis` cung cấp `ImageProxy` cho ML Kit hoặc decoder độc lập, còn iOS AVFoundation `AVCaptureMetadataOutput` phát metadata codes khi đủ khả năng.
3. Dùng video pixel buffers (`AVCaptureVideoDataOutput` hoặc ImageAnalysis) nếu cần thuật toán CV riêng, nhiều loại detection hoặc pipeline ML sâu hơn.

Đường metadata trên iOS có thể đáp ứng mã QR mà **không cần tự decode từng pixel**.

### 20.1. iOS AVCaptureMetadataOutput dạng khung tích hợp

~~~swift
import AVFoundation
import Foundation

func addQRCodeOutput(
    to session: AVCaptureSession,
    delegate: any AVCaptureMetadataOutputObjectsDelegate,
    callbackQueue: DispatchQueue
) -> Bool {
    let metadataOutput = AVCaptureMetadataOutput()

    // Caller cần gọi từ serial session queue và đảm bảo
    // session đang ở chế độ configuration phù hợp.
    guard session.canAddOutput(metadataOutput) else {
        return false
    }

    session.addOutput(metadataOutput)
    metadataOutput.setMetadataObjectsDelegate(
        delegate,
        queue: callbackQueue
    )

    if metadataOutput.availableMetadataObjectTypes
        .contains(.qr) {
        metadataOutput.metadataObjectTypes = [.qr]
        return true
    }
    // Production: gỡ output/hiện unsupported theo policy.
    return false
}
~~~

**Giới hạn:** helper giả định caller đang quản lý `beginConfiguration()/commitConfiguration()`, đã add camera input và đảm bảo session/output có owner bền vững. `AVCaptureMetadataOutput` và delegate phải còn sống, không tạo output rồi để reference bị giải phóng tùy tiện. Dữ liệu QR cần validate định dạng/nguồn và chống **duplicate scan**; một mã đơn không phải token chứng minh user có quyền xem đơn đó.

### 20.2. Đường tích hợp barcode cần giảm tải

- Dùng kích thước/resolution đủ cho decode, không ép 4K mọi frame nếu chỉ scan mã.
- Giới hạn kết quả lặp của cùng QR bằng cooldown/event ID.
- Ngừng analyzer/metadata output khi đã có kết quả hợp lệ hoặc user rời màn.
- Frame OCR/QR có thể chứa PII: không lưu/screenshot toàn bộ frame vào analytics.
- Nếu decoder chạy bất đồng bộ, giữ/dọn buffer đúng lifetime của API.
- Đối với UI overlay, dùng phép chuyển tọa độ theo preview layer, crop và rotation; QR box không có cùng pixel coordinates với view sau `resizeAspectFill`.
- Decode QR thành ID chỉ là **đầu vào chưa tin cậy**; repository/backend phải kiểm tra account/tenant/authorization trước khi mở dữ liệu đơn hàng.

## 21. Orientation, EXIF, preview crop và chất lượng ảnh

Một ảnh chứng từ có thể nhìn “đúng” trong camera app nhưng hiển thị nghiêng hoặc bị cắt trong ứng dụng/backend. Có ít nhất bốn hệ khác nhau:

| Khái niệm | Ý nghĩa | Cần kiểm thử |
| --- | --- | --- |
| Sensor orientation | Hướng tự nhiên của camera sensor trên thiết bị | Điện thoại/tablet/camera trước |
| Display/interface rotation | Giao diện portrait/landscape do OS/window quyết định | Rotation lock, multiwindow |
| Preview transform | Scale/crop/rotate/mirror vào view | Overlay và vùng nhìn thấy |
| Encoded photo orientation | Pixel buffer và/hoặc EXIF orientation tag | Viewer có đọc EXIF đúng không |
| Front camera mirror | Preview giống gương có thể khác saved output | Text/biển số trong ảnh |
| Image crop and viewport | Output có thể crop theo PreviewView hoặc capture use case | Mất góc chứng từ không |
| Aspect ratio | 4:3/16:9 hoặc ratio động theo use case | Không ép kéo dãn ảnh |
| Color/HDR/HEIF/JPEG | Encoding và khả năng decoder | File hợp lệ trên backend |
| Timestamp/EXIF GPS | Metadata có thể nhạy | Chỉ giữ nếu cần và được phép |

**Không sửa orientation bằng cách xoay JPEG 90° sau chụp trên mọi thiết bị.** Một ảnh có pixel đã xoay đúng nhưng EXIF orientation vẫn báo xoay có thể bị **double rotation**. Quy tắc xử lý là đọc metadata, hiểu output API và quyết định **giữ metadata hoặc normalize pixels + reset metadata**; test cả camera trước và sau.

### 21.1. PreviewView/VideoPreviewLayer không phải bản ảnh cuối

CameraX `PreviewView` có thể scale/crop để khớp view, còn `ImageCapture` có cấu hình độ phân giải và crop khác. `AVCaptureVideoPreviewLayer.videoGravity = .resizeAspectFill` cũng cắt vùng không vừa tỉ lệ. Một khung hướng dẫn chứng từ hiển thị đẹp trên preview chưa chắc toàn bộ vùng cần thiết xuất hiện trong file; cần test trên nhiều aspect ratio và xác nhận **output pixels**.

### 21.2. Kích thước lớn, OOM và decode an toàn

Ảnh `4000×3000` có **12 triệu pixel**. Nếu decode thành bitmap RGBA 4 byte/pixel, bộ nhớ thô khoảng:

\[
4000\times3000\times4=48\,000\,000\ \text{byte}
\approx45{,}8\ \text{MiB}.
\]

Đây **chỉ là bộ nhớ của một buffer không nén**, chưa tính nhiều bản copy, GPU texture, view, encoder và các channel khác. Nếu giữ 5 ảnh như vậy cùng lúc, memory có thể tăng rất mạnh dù file JPEG mỗi ảnh chỉ vài MiB.

- Tạo thumbnail riêng cho UI, giữ file full-res ngoài state UI.
- Downsample khi render preview sau chụp, không decode full-res mỗi recomposition.
- Với YUV/ImageProxy, chú ý row stride/pixel stride/cropRect; không suy bừa contiguous bytes.
- Với iOS `CMSampleBuffer`/`CVPixelBuffer`, quản lý lifetime và queue; không giữ buffer vượt callback nếu không retain/copy đúng API.
- Test file corrupted, unsupported HEIF/codec, zero-byte, EXIF lạ và ảnh “bom giải nén”/pixel dimensions quá lớn.
- Server cần xác nhận MIME/codec/pixel dimensions/size độc lập, không chỉ tin header do app gửi.

## 22. Lưu kết quả camera cho offline: capture là bước 1, không phải ACK

Trong Delivery, ảnh chụp cho đơn 73 cần còn tồn tại khi user rời màn hoặc thiết bị mất mạng. Luồng nên tách thành các transaction/nguồn trạng thái rõ ràng:

~~~mermaid
flowchart LR
    PHOTO["Camera capture callback"] --> VALID["Validate encoded file, size, metadata"]
    VALID --> STAGE["Stage file under account owner"]
    STAGE --> DB["DB transaction: draft + outbox"]
    DB --> UI["UI: saved locally"]
    DB --> JOB["OS scheduler / authorized upload"]
    JOB --> BACKEND["Backend permission + receipt"]
    BACKEND --> CONF["DB: server confirmed"]
    CONF --> UI
~~~

**Các trạng thái khác nhau:**

| Trạng thái | Ý nghĩa | UI nên nói |
| --- | --- | --- |
| RequestingPermission | Chưa có quyền camera | “Cần quyền camera để chụp” |
| OpeningCamera | Đang mở thiết bị/session | “Đang mở camera…” |
| Preview | Có luồng hình/ready shutter | “Sẵn sàng chụp” |
| Capturing | Đang ghi ảnh | “Đang chụp…” |
| CapturedTemporary | Có output nhưng chưa commit local | “Đang lưu ảnh…” |
| SavedOffline | File + DB draft/outbox đã commit | “Đã lưu trên thiết bị” |
| WaitingForNetwork | Chưa có thể gửi | “Chờ kết nối để đồng bộ” |
| Uploading | Đang thử upload | “Đang gửi…” |
| Confirmed | Backend trả receipt hợp lệ đã lưu DB | “Đã gửi” |
| Failed/NeedsRetake | Chụp/copy/validation thất bại | “Chụp lại hoặc chọn ảnh khác” |
| Denied/Unavailable | Không có quyền/phần cứng hoặc OS hạn chế | Fallback + hướng dẫn |

**Không báo “Đã gửi” chỉ vì `onImageSaved`/`didFinishProcessingPhoto` được gọi.** Tương tự, khi callback camera thành công nhưng disk full trước DB commit, app chưa có ảnh offline bền vững.

### 22.1. File staging và outbox transaction

Một thiết kế tối thiểu:

~~~text
camera_capture_requests(
  accountKey, orderId, captureId,
  pendingFileId, cameraKind, sessionGeneration, state
)

proof_media(
  accountKey, proofId, orderId,
  fileId, mediaType, byteLength, sha256, state
)

outbox(
  accountKey, operationId, proofId,
  state, serverReceipt, nextEligibleAt
)

UNIQUE(accountKey, operationId)
~~~

- `captureId` tạo khi user bấm shutter, không dùng một tên file chung `proof.jpg`.
- File tạm nằm dưới app-private namespace, được copy/verify và gắn account/order.
- `proof_media` và `outbox` được commit **trong cùng DB transaction** khi nghiệp vụ cần upload.
- File system và Room/Core Data không có transaction nguyên tử chung: cần cơ chế cleanup file mồ côi và phát hiện DB reference trỏ file mất.
- Nếu user chụp lại, không ghi đè tệp đang được một outbox operation upload; tạo bản mới hoặc quản lý payload revision với server idempotency contract.
- Khi server ACK, chỉ xóa staged file theo retention/backup policy và khi không còn pending operation khác cần dùng nó.
- Không đưa encoded image bytes vào Worker input Data, SavedStateHandle, Intents hoặc analytics.

### 22.2. Quản lý FileProvider, MediaStore và Photos khác nhau

| Vị trí/đường xuất | Android | iOS | Mục đích |
| --- | --- | --- | --- |
| File riêng của app | `filesDir`/app-specific files | Application Support/Documents theo policy | Chứng từ và outbox offline |
| Chia sẻ cho app khác | `FileProvider` + URI grant | `UIActivityViewController` | Share có chủ đích |
| Xuất vào thư viện người dùng | `MediaStore` theo Android version | PhotoKit/add-only authorization nếu phù hợp | Người dùng muốn giữ trong album |
| Chọn ảnh đã có | Photo Picker | PhotosPicker/PHPicker | Không cần tự mở camera |
| Lưu lên backend | App-owned file → HTTP | App-owned file → URLSession | Credential/authorization riêng |

**Giữ ảnh trong sandbox không có nghĩa app được quyền lưu vô hạn.** Camera có thể ghi hình người khác, biển số/địa chỉ, chứng từ có PII. Cần retention, privacy disclosure, mã hóa/file protection theo threat model và user deletion flow. Nếu cần backend chỉ đọc đúng ảnh, không lấy media library broad permission.

## 23. Ranh giới A/B: camera permission cấp cho ứng dụng, dữ liệu cấp theo tài khoản

OS cấp `CAMERA` cho ứng dụng, không tự tách camera permission giữa **A** và **B** đăng nhập trong cùng app. Callback camera của A có thể về sau khi B đã active; repository phải giữ chủ sở hữu bất biến.

### 23.1. Timeline đổi account

- **T0:** A mở camera, app lưu `CaptureRequest(account=A, order=73, captureId=cap-73, epoch=5)`.
- **T1:** A bấm shutter; output capture đang ghi.
- **T2:** User chuyển sang B trước khi callback lưu ảnh hoàn tất.
- **T3:** Callback `cap-73` trở lại. Nếu policy cho phép, repository có thể hoàn tất lưu dưới **A** với credential/owner hợp lệ; **không** cập nhật màn B hoặc gán ảnh cho đơn 91.
- **T4:** Nếu A logout, request/server upload của A cần chờ reauth hoặc cleanup theo retention; **không dùng token B**.
- **Nhánh độc lập:** B cố mở ảnh A qua deep link phải được phép theo account/server, không suy ra quyền từ app có file trong sandbox.

### 23.2. Những guard phải có

| Điểm chạm | Guard |
| --- | --- |
| Camera screen | UI session epoch + current screen identity |
| Capture request | Immutable accountKey, tenantKey, orderId, captureId |
| File staging | Account-owned filename/manifest, không trùng A/B |
| DB repository | Query/primary key có account scope |
| Worker/background upload | Token provider theo owner của outbox |
| Media preview cache | Key theo account/file revision, clear khi logout |
| Analytics/logs | Không log full image/PII/credential |
| Server | Check principal/tenant/order authorization, MIME/file validity |
| Share/export | Kiểm tra lại file owner và user intent tại thời điểm share |

**Không dùng “Camera permission granted” làm bằng chứng nhân viên được upload mọi đơn.** Camera kiểm tra phần cứng, backend kiểm tra nghiệp vụ.

## 24. Lifecycle, camera contention, interruptions và privacy indicator

Camera là tài nguyên dùng chung theo giới hạn của OS. App không được giả định `startRunning()`/`bindToLifecycle()` luôn thành công.

| Tình huống | Android CameraX/system camera | iOS AVFoundation/UIImagePicker | Hành vi đúng |
| --- | --- | --- | --- |
| User rời màn | CameraX lifecycle ngừng use cases; external camera có kết quả/cancel | Stop session/dismiss picker khi phù hợp | Không giữ camera chạy khi không dùng |
| App chuyển nền | Camera bị giới hạn theo OS | Capture session có thể bị interruption/suspend | UI trạng thái paused, giải phóng tài nguyên |
| Rotation/config change | PreviewView/target rotation/config được cập nhật | Connection/video rotation/scene orientation theo API | Không nhân đôi session hoặc xoay ảnh sai |
| App khác mở camera | Bind có thể lỗi/disconnect | Session bị interrupted/device unavailable | Không loop mở camera liên tục |
| Permission bị thu hồi trong Settings | Không tiếp tục camera khi chưa có quyền | `.denied/.restricted`, session không hợp lệ | Chuyển state denied và fallback |
| Không có lens phù hợp | `hasCamera`/camera selector có thể fail | `AVCaptureDevice.default` nil | Cho lựa chọn camera khác/chọn ảnh |
| Nhiệt độ cao/tiết kiệm pin | Giảm hiệu năng/camera unavailable | Session interruption/thermal pressure | Giảm use cases, giữ UI tương tác |
| Process death sau capture nhưng trước DB | RAM mất, file có thể còn | RAM engine/delegate mất, staging có thể còn | Recovery manifest/file thay vì giữ callback |
| Simulator/emulator | Camera emulated, behavior khác thiết bị thật | Camera có thể không khả dụng | Test fake và thiết bị thật |
| Thiết bị khóa | Capture foreground bị ngắt/hạn chế | Background/locked protection constraints | Không hứa chụp camera khi khóa |

### 24.1. iOS interruption notifications

AVFoundation cung cấp các notification như `AVCaptureSession.wasInterruptedNotification`, `interruptionEndedNotification` và `runtimeErrorNotification`. Đăng ký/huỷ observer đúng vòng đời; xem lý do interruption, cập nhật UI và quyết định restart theo policy. Không cứ nhận interruption là tạo một session thứ hai hoặc lặp `startRunning()` không giới hạn. Đối với app đa scene/iPad, camera có thể bị hệ thống hạn chế theo cách khác so với một màn iPhone foreground.

### 24.2. Android camera app và ActivityResult khác CameraX lifecycle

- System camera là **activity bên ngoài**; khi quay lại, callback của Activity Result hoặc việc reconcile file/manifest quyết định kết quả.
- CameraX là **camera pipeline của chính app**; `LifecycleOwner` giúp bind/unbind khi màn thay đổi.
- Activity recreation **không đồng nghĩa** OS process death; test riêng config change, background kill, force-stop.
- Camera permission có thể bị revoke/auto-reset hoặc bị policy quản lý, nên kiểm tra trạng thái mỗi lần mở camera, không giữ Boolean vĩnh viễn.
- User Cancel và capture error phải là hai đường UI có thể phân biệt được khi API/harness cung cấp evidence; file zero-byte không được báo “đã lưu”.

### 24.3. Pin và hiệu năng

Không bật ImageAnalysis mặc định ở tốc độ cao nếu user chỉ cần chụp một ảnh. Với Controller có thể tắt các use cases không dùng; với CameraProvider chỉ bind những thành phần cần thiết. Đo fps, analyzer latency, dropped frames, CPU, thermal và battery. Giảm độ phân giải nếu QR vẫn đọc được; đừng cố chạy preview + OCR + video encode + RAW đồng thời trên mọi máy rồi coi crash là lỗi user.

## 25. Tách lớp để unit test không phải mở camera thật

Một kiến trúc gọn:

~~~text
ProofCameraScreen
  ├── Permission/CameraAvailability state
  ├── PlatformCameraAdapter (Android/iOS)
  │     └── capture(cameraRequest) -> CameraCaptureResult
  ├── MediaImportUseCase
  │     ├── validate size/format/orientation
  │     ├── stage app-owned file
  │     └── persist proof + outbox transaction
  └── UI state owner
        └── idle, preview, capturing, localSaved,
            needsRetake, waitingForNetwork, confirmed

Backend upload use case:
  account-bound credential + fileId/operationId -> receipt
~~~

**Không để UI trực tiếp gọi backend trong `onImageSaved`/`AVCapturePhotoCaptureDelegate` rồi chỉ giữ file trong RAM.** Nếu user offline, app cần giữ bản nháp; nếu process chết, server ACK và local state cần reconciliation. MediaImportUseCase cũng không nên biết `PreviewView` hay `UIViewRepresentable`.

### 25.1. Contract theo nền tảng

~~~text
CaptureRequest {
  accountKey: opaque
  tenantKey: opaque
  orderId: opaque
  captureId: unique immutable
  kind: photo | video
  audioEnabled: bool
}

CameraCaptureResult =
  CapturedTemporary(fileHandle, mime?, metadata?)
  | Cancelled
  | PermissionDenied
  | CameraUnavailable
  | Interrupted
  | Failed(errorCategory)

Repository commit:
  StageAndValidateResult =
    SavedLocal(proofId, fileId)
    | NeedsRetake
    | OutOfSpace
    | AccountChanged
    | UnsupportedFormat
~~~

**Mỗi kết quả có cùng ý nghĩa trên hai nền tảng**, nhưng source-specific error/lifecycle vẫn phải được giữ để debug. `CapturedTemporary` chưa là `SavedLocal`, `SavedLocal` chưa là `ServerConfirmed`. Ở lớp domain có thể tách request giữ owner khỏi callback UI để chống stale completion.

### 25.2. Khi nào kiến trúc đa nền tảng phù hợp?

Nếu sản phẩm dùng Kotlin Multiplatform/Flutter/React Native, có thể chia sẻ policy kích thước, cách đặt file IDs, outbox, state machine và test cases. **Camera adapter vẫn là native integration**: Android CameraX/backpressure/URI grants khác AVFoundation/capture delegate/preview rotation. Chọn plugin có hỗ trợ lifecycle, permission, front-camera mirroring, interrupted session, large file output và iOS/Android versions thật. Không đánh giá plugin chỉ vì demo chụp ảnh trên một simulator.

## 26. Kotlin: kiểm thử state policy mà không cần camera thiết bị

Ví dụ một hàm thuần để quyết định có mở camera hay phải fallback. Dùng trong ViewModel trước khi gọi platform adapter; kết quả camera thực vẫn có thể thất bại sau đó.

~~~kotlin
enum class PermissionState {
    NOT_ASKED, GRANTED, DENIED
}

sealed interface CameraLaunchDecision {
    data object RequestPermission : CameraLaunchDecision
    data object OpenCamera : CameraLaunchDecision
    data object ShowNoCamera : CameraLaunchDecision
    data object OfferAlternative : CameraLaunchDecision
}

fun chooseCameraLaunch(
    hasCamera: Boolean,
    permission: PermissionState
): CameraLaunchDecision {
    if (!hasCamera) {
        return CameraLaunchDecision.ShowNoCamera
    }
    return when (permission) {
        PermissionState.NOT_ASKED ->
            CameraLaunchDecision.RequestPermission
        PermissionState.GRANTED ->
            CameraLaunchDecision.OpenCamera
        PermissionState.DENIED ->
            CameraLaunchDecision.OfferAlternative
    }
}
~~~

Unit test JUnit:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class CameraLaunchPolicyTest {
    @Test
    fun absentCameraIsNotTreatedAsDeniedPermission() {
        assertEquals(
            CameraLaunchDecision.ShowNoCamera,
            chooseCameraLaunch(
                hasCamera = false,
                permission = PermissionState.GRANTED
            )
        )
    }

    @Test
    fun userDenialOffersAlternative() {
        assertEquals(
            CameraLaunchDecision.OfferAlternative,
            chooseCameraLaunch(
                hasCamera = true,
                permission = PermissionState.DENIED
            )
        )
    }

    @Test
    fun permissionMustBeRequestedJustInTime() {
        assertEquals(
            CameraLaunchDecision.RequestPermission,
            chooseCameraLaunch(
                hasCamera = true,
                permission = PermissionState.NOT_ASKED
            )
        )
    }

    @Test
    fun availableAuthorizedCameraCanBeOpened() {
        assertEquals(
            CameraLaunchDecision.OpenCamera,
            chooseCameraLaunch(
                hasCamera = true,
                permission = PermissionState.GRANTED
            )
        )
    }
}
~~~

**Giới hạn:** test trên không kiểm tra CameraX bind, hardware, camera bị app khác chiếm, permission bị revoke giữa chừng hoặc file output. Bổ sung repository integration test với fake camera adapter trả các outcome cố ý và device/instrumentation test với CameraX thật.

### 26.1. Test callback trả muộn và file phải đúng owner

Một scenario tự động có thể:

~~~text
Setup:
  account A/order 73 active, capture request cap-73
  fake camera holds callback in barrier
Action:
  switch active account to B/order 91
  release callback CapturedTemporary(fileA)
Expected:
  repository lưu dưới A nếu còn đủ quyền/policy,
  hoặc quarantine nếu A đã logout;
  UI B không cập nhật preview/file của A;
  server không bao giờ nhận fileA bằng credential B.
~~~

Nếu code dùng `currentAccount` lúc callback thay vì owner đã chụp, test sẽ phát hiện khi file bị gắn nhầm B. Cần kiểm tra tại **UI state owner** và **DB transaction**; một UI filter không thay được bảo vệ lưu trữ.

## 27. Swift: XCTest cho quyết định mở camera và callback không có server ACK

Tạo logic thuần Swift để kiểm thử trạng thái quyền/phần cứng. Trạng thái `restricted` tách với `denied` vì cách khắc phục có thể khác.

~~~swift
import Foundation

enum CameraPermission: Equatable {
    case notDetermined
    case authorized
    case denied
    case restricted
}

enum CameraAction: Equatable {
    case requestAccess
    case startCaptureSession
    case unavailable
    case offerAlternative
}

func decideCameraAction(
    hasCamera: Bool,
    permission: CameraPermission
) -> CameraAction {
    guard hasCamera else { return .unavailable }

    switch permission {
    case .notDetermined:
        return .requestAccess
    case .authorized:
        return .startCaptureSession
    case .denied, .restricted:
        return .offerAlternative
    }
}
~~~

~~~swift
import XCTest

final class CameraActionTests: XCTestCase {
    func testMissingCameraGetsFallback() {
        XCTAssertEqual(
            decideCameraAction(
                hasCamera: false,
                permission: .authorized
            ),
            .unavailable
        )
    }

    func testPermissionDeniedIsNotCameraSuccess() {
        XCTAssertEqual(
            decideCameraAction(
                hasCamera: true,
                permission: .denied
            ),
            .offerAlternative
        )
    }

    func testRequestOnlyWhenNotDetermined() {
        XCTAssertEqual(
            decideCameraAction(
                hasCamera: true,
                permission: .notDetermined
            ),
            .requestAccess
        )
    }

    func testAuthorizedCameraCanStart() {
        XCTAssertEqual(
            decideCameraAction(
                hasCamera: true,
                permission: .authorized
            ),
            .startCaptureSession
        )
    }
}
~~~

### 27.1. Cần thêm những test thực sự chạm AVFoundation

- Camera permission prompt/Settings, `.restricted` và usage description.
- `AVCaptureSession` configure/start/stop trên session queue; không block main.
- Photo output delegate success/error, encoded file có orientation/size/format hợp lệ.
- `AVCaptureSession.wasInterruptedNotification` và runtime error, restart có kiểm soát.
- SwiftUI preview bridge không tạo nhiều engine khi recomposition/scene changes.
- Chuyển camera trước/sau và mirrored preview/output; camera thiếu không crash.
- Audio record path xin Microphone permission đúng lúc và không bật audio nếu Denied.
- Background URLSession file upload từ sandbox sau khi ảnh đã được commit, **không** dựa vào camera session tiếp tục chạy khi app background.
- Account A/B callback guard, file privacy, backend 403, cold start/recovery.

**Unit XCTest policy không chứng minh camera thực chạy trên hardware hoặc có quyền.** Với iOS Simulator có thể thiếu camera, dùng fake adapter test phần nghiệp vụ và thiết bị iPhone/iPad thật test luồng capture.

## 28. Ma trận 40 ca kiểm thử camera Android/iOS

Mọi ca là **độc lập** trừ khi ghi rõ chuỗi bước. Fixture Delivery: A được phép cập nhật đơn 73, B chỉ đơn 91; ảnh minh họa giới hạn **12 MiB = 12.582.912 byte**; các case về video/QR là nhánh tính năng riêng.

| ID | Điều kiện hoặc thao tác | Kỳ vọng có thể xác minh |
| --- | --- | --- |
| CM-01 | User muốn ảnh **đã có** | Photo Picker/PhotosPicker, không mở camera vô cớ |
| CM-02 | User chỉ cần một ảnh chụp mới, UI đơn giản | Xem xét system camera trước khi xây full pipeline |
| CM-03 | Android TakePicture callback success + file có dữ liệu | Đưa file tới validation/staging; chưa báo server ACK |
| CM-04 | Android camera app Cancel | Không tạo proof/outbox Confirmed |
| CM-05 | System camera không khả dụng/URI không mở được | Lỗi rõ, chọn ảnh có sẵn/manual fallback |
| CM-06 | FileProvider authority không khớp manifest | Test phát hiện, không dùng `file://` raw path |
| CM-07 | Android CameraX CAMERA notGranted | Không bind camera; prompt/fallback đúng lúc |
| CM-08 | Android CAMERA bị revoke qua Settings | Khi resume kiểm tra lại, không tiếp tục session giả |
| CM-09 | CameraX default rear lens không tồn tại | Show unavailable/chọn lens khác nếu có |
| CM-10 | CameraX Controller bind theo LifecycleOwner | Camera ngừng khi màn không còn active |
| CM-11 | Compose recomposition 20 lần | Không tạo 20 Controller/session |
| CM-12 | Double tap shutter | Chỉ capture theo policy, mỗi request có captureId riêng |
| CM-13 | CameraX ImageCapture callback lỗi | Temp cleanup, UI cho retry |
| CM-14 | Output file zero-byte/corrupt | Không commit proof thành công |
| CM-15 | Preview crop 16:9 nhưng photo output 4:3 | Không vẽ overlay sai/để mất nội dung |
| CM-16 | Back/front camera với mirrored preview | Ảnh và overlay đúng orientation/mirroring |
| CM-17 | Android ImageAnalysis decoder đồng bộ | `ImageProxy.close()` trên mọi nhánh |
| CM-18 | Async QR decoder giữ frame | Close khi decoder hoàn tất, không close sớm |
| CM-19 | Analyzer chậm hơn producer | Backpressure/dropped frames theo policy, preview không kẹt |
| CM-20 | Quét một mã QR trong nhiều frames | Một event điều hướng, không nhân 5 màn |
| CM-21 | CameraX combine 3 use cases không được hỗ trợ | Giảm cấu hình/hiển thị lỗi, không crash |
| CM-22 | Android app background khi camera đang mở | Không giữ camera vô hạn ngoài policy |
| CM-23 | Android process chết khi camera app bên ngoài đang hoạt động | Recovery pending URI/manifest, không mất/nhầm file |
| CM-24 | iOS không có camera source/simulator | Fallback, không gọi session giả thành công |
| CM-25 | iOS CAMERA `.notDetermined` | RequestAccess lúc user mở camera |
| CM-26 | iOS CAMERA `.denied`/`.restricted` | Không start session, có alternative/Settings phù hợp |
| CM-27 | iOS `NSCameraUsageDescription` thiếu | Release review/test phát hiện lỗi cấu hình |
| CM-28 | AVFoundation `startRunning` trên serial queue | UI không bị block, session state rõ |
| CM-29 | `AVCapturePhotoOutput` delegate trả encoded data | Stage/validate + account owner, chưa là backend ACK |
| CM-30 | iOS capture session bị interruption | State Interrupted, restart đúng policy |
| CM-31 | iOS scene inactive/khóa màn | Stop/pause camera hợp lệ, không rò callback |
| CM-32 | iOS video quay có audio và user từ chối mic | Không âm thầm thu âm; silent/fallback theo contract |
| CM-33 | iOS preview `resizeAspectFill` crop | Overlay map đúng tọa độ và output |
| CM-34 | 4000×3000 preview full RGBA | Không giữ nhiều bitmap 45,8 MiB trong UI |
| CM-35 | Ảnh thực 14 MiB khi giới hạn 12 MiB | Reject/cleanup; không commit SavedOffline |
| CM-36 | Capture file 8 MiB, máy offline | Stage+DB/outbox, UI “Đã lưu trên thiết bị” |
| CM-37 | A → B khi callback cap-73 đang chờ | UI B không thấy ảnh A, storage owner A |
| CM-38 | B dùng token của mình upload ảnh cho đơn 73 | Backend 403, không xin thêm CAMERA để chữa |
| CM-39 | Server đã nhận ảnh nhưng response ACK mất | Reconcile idempotent operation; không tạo duplicate |
| CM-40 | TalkBack/VoiceOver, Reduce Motion, font lớn | Nút chụp/retake/fallback và trạng thái được công bố |

### 28.1. Evidence tối thiểu cho mỗi ca

- OS version/API/target SDK và device model/emulator.
- Camera route: system capture/CameraX Controller/CameraProvider/AVFoundation.
- Permission state và camera/micro availability.
- Capture request ID, immutable account/tenant/order owner; token redact.
- Preview crop/orientation/mirror, file MIME/size/pixel dimensions/hash.
- Session lifecycle/interruptions, analyzer frames/dropped frames.
- File staging và local DB state trước/sau, server receipt nếu có.
- UI state/accessibility labels và kết quả test PASS/FAIL/BLOCKED/NOT_APPLICABLE có lý do.

Đừng upload ảnh khách hàng thật/địa chỉ/metadata EXIF nhạy vào artifact CI. Nếu kiểm thử một thiết bị không có camera, **BLOCKED/NOT_APPLICABLE không đồng nghĩa PASS** cho yêu cầu hardware camera.

## 29. Bài thực hành: chụp chứng từ Delivery bằng hai đường camera

### 29.1. Dữ kiện chung giả định

App Delivery hỗ trợ Android Kotlin/CameraX và iOS Swift/AVFoundation. A được phép gửi chứng từ đơn **73**, B được phép đơn **91** và không có quyền đơn 73. App cần **chụp một ảnh chứng từ** và hỗ trợ **offline**; yêu cầu bổ sung ở một nhánh là overlay giúp căn khung và ở nhánh khác là quét QR.

**Quy tắc của bài tập:**

- Ảnh tối đa **12 MiB = 12.582.912 byte**. Một ảnh 8 MiB hợp lệ; ảnh 14 MiB phải bị từ chối.
- `captureId = cap-73` được tạo trước shutter, account/tenant/order A/`org-1`/73 bất biến trong request.
- Khi ảnh hợp lệ và local DB/outbox đã commit, UI báo **“Đã lưu trên thiết bị”**.
- Khi network trở lại, backend kiểm tra A có quyền với đơn 73, file hợp lệ và trả **receipt `BB-73`** mới báo **“Đã gửi”**.
- Nếu request đã đến server nhưng response ACK mất, client dùng **operationId `op-73` ổn định** để reconcile, không tạo nghiệp vụ mới.
- Với đường system camera Android, URI output có owner dưới `filesDir/camera-staging` và provider authority được cấu hình khớp manifest.
- Với đường in-app, Android chọn **CameraX Controller** nếu chỉ preview+still, **CameraProvider + ImageAnalysis** nếu thêm QR; iOS chọn `AVCaptureSession` + `AVCapturePhotoOutput`, thêm `AVCaptureMetadataOutput` nếu scan mã.
- Khi chụp ảnh, không yêu cầu microphone; muốn video có tiếng là **nhánh nghiệp vụ riêng**.
- Cần phương án **Chọn ảnh đã có** nếu user Denied Camera hoặc thiết bị không có camera.
- **Không dùng định dạng JPEG làm giả định bất biến** cho mọi output iOS; kiểm tra encoding thực.

### 29.2. Các nhánh độc lập

- **Nhánh P1 — System flow:** Android gọi TakePicture, chụp 8 MiB, camera app trả success; app cần validate và stage, sau đó commit.
- **Nhánh P2 — Custom preview:** Android CameraX hoặc iOS AVFoundation tạo preview và shutter; camera trước/sau hoặc xoay màn không làm ảnh ngược.
- **Nhánh P3 — QR analyzer:** decoder chậm, cùng mã đơn 73 xuất hiện trên 8 frame; yêu cầu một navigation event và đóng mọi buffer.
- **Nhánh P4 — Denied/Unavailable:** user từ chối Camera hoặc thiết bị không có lens; app phải có fallback chọn ảnh.
- **Nhánh P5 — Oversize:** camera output thực **14 MiB**, vượt giới hạn 12 MiB.
- **Nhánh P6 — Offline:** file 8 MiB đã commit local, thiết bị mất mạng khi gửi; có outbox Pending.
- **Nhánh P7 — Callback cũ:** A chụp ảnh, B active trước `onImageSaved`/photo delegate.
- **Nhánh P8 — Backend denial:** B cố upload cho đơn 73, server trả 403.
- **Nhánh P9 — ACK lost:** server tạo receipt `BB-73`, response mất trước khi client commit local.
- **Nhánh P10 — Interruption:** camera bị app khác chiếm hoặc app chuyển nền trước khi chụp xong.
- **Nhánh P11 — Process death:** app chết sau khi stage file, trước khi commit DB; có thể còn file mồ côi nhưng chưa có proof.
- **Nhánh P12 — Video:** user yêu cầu video có tiếng; micro permission bị từ chối và cần xử lý theo policy riêng.

Các nhánh **không cộng dồn** vào một timeline; không suy luận “ảnh 14 MiB” của P5 cũng là ảnh 8 MiB của P1/P6. Mọi mã/tệp/biên nhận là fixture, không phải SDK thật tự sinh.

### 29.3. Nhiệm vụ người học

1. Lập bảng các use case chụp đơn giản, preview tùy biến, QR, video có tiếng, chọn ảnh có sẵn và chọn API trên Android/iOS kèm lý do.
2. Thiết kế flow permission, phân biệt CAMERA với quyền chọn thư viện Photos và RECORD_AUDIO.
3. Viết Android TakePicture + FileProvider URI output, mô tả cách persist pending request nếu process chết khi external camera mở.
4. Viết Android CameraX Controller preview + ImageCapture, kiểm tra lens availability và lifecycle.
5. Thêm `ImageAnalysis` cho P3: lựa chọn backpressure, đóng `ImageProxy`, chống duplicate QR events.
6. Viết UIKit `UIImagePickerController` cho chụp đơn giản, xử lý Cancel/Unavailable; giải thích hạn chế so với AVFoundation.
7. Xây iOS `AVCaptureSession`/`AVCapturePhotoOutput` chạy serial queue, dùng preview bridge SwiftUI; kiểm tra permission và interruption.
8. Lập bảng rotation/crop/EXIF/mirror trên cả hai nền tảng; thử camera trước/sau và landscape.
9. Tính memory RGBA của 4000×3000, đề xuất thumbnail/downsampling để không OOM.
10. Với P5, nêu thời điểm validate maxBytes và cách cleanup nếu output lớn hơn 12 MiB; backend phải kiểm tra lại điều gì?
11. Vẽ pipeline output → staged file → DB transaction → outbox → backend receipt cho P6/P9.
12. Với P7, xác định UI epoch guard và persistent owner guard, ngăn A/B trộn file.
13. Với P10/P11, thiết kế recovery app background, OS process death và file mồ côi, phân biệt với user Cancel.
14. Viết Kotlin JUnit và Swift XCTest cho policy Granted/Denied/Unavailable, cùng fake adapter test ảnh trả muộn.
15. Chọn **ít nhất 20 ca CM-01…CM-40** để lập test plan: unit, integration, backend, device/OS, accessibility, đưa expected/evidence cho từng ca.

### 29.4. Đáp án định hướng

| Tình huống | Kết quả |
| --- | --- |
| Chọn ảnh đã có | Photo Picker/PhotosPicker, không tự mở camera |
| Chụp ảnh đơn giản | Android TakePicture, iOS camera UI khi đủ chức năng |
| Preview riêng | CameraX/AVFoundation |
| QR | ImageAnalysis/MetadataOutput hoặc system scanner phù hợp |
| Camera permission denied | Không start capture, fallback chọn ảnh |
| File 8 MiB | Dưới 12 MiB, **chỉ hợp lệ khi format/owner/DB commit cũng đúng** |
| File 14 MiB | Vượt 12 MiB, reject/cleanup, không SavedOffline |
| Camera callback success | Chưa phải server ACK |
| Local file+outbox commit | “Đã lưu trên thiết bị” |
| Server trả `BB-73` | Commit receipt rồi mới “Đã gửi” |
| ACK mất sau server commit | Reconcile cùng `op-73`, không tạo duplicate |
| Process death sau staging trước DB | Cleanup/recovery file mồ côi, không proof giả |
| Account A → B | UI B không hiển thị ảnh A, worker A không dùng token B |
| Video có tiếng | Đòi quyền micro đúng use case; denied xử lý riêng |
| 4000×3000 RGBA | 48.000.000 byte ≈45,8 MiB cho **một** buffer |
| Camera unavailable | Chọn ảnh có sẵn/manual route |
| Camera interrupted | State rõ + stop/recover có điều kiện |

Một bài làm **chưa đạt** nếu lưu ảnh chứng từ chỉ trong một `Bitmap`/`UIImage` ở UI, dùng cùng tên file cho A/B, quên đóng ImageProxy, xin quyền thư viện ảnh để sửa backend 403, hoặc coi một callback camera thành công là server đã nhận biên bản.

## 30. Checklist phát hành, câu hỏi tự kiểm tra và nguồn tham khảo

### 30.1. Checklist kiến trúc và API

- [ ] Đã phân biệt chụp ảnh mới và chọn ảnh có sẵn; chỉ xây camera custom khi có lý do.
- [ ] Android system-camera flow dùng `TakePicture` và URI output/`FileProvider` khai báo đúng phạm vi.
- [ ] Android CameraX chọn Controller/Provider đúng nhu cầu; use cases được bind vào đúng LifecycleOwner.
- [ ] Android CameraX output file, ImageAnalysis close/backpressure và camera selector có kiểm thử.
- [ ] iOS dùng camera UI sẵn hoặc AVFoundation theo nhu cầu; `UIImagePickerController` không thay pipeline CV tùy biến.
- [ ] iOS `AVCaptureSession` configure/start/stop trên serial queue, photo output delegate xử lý success/failure.
- [ ] SwiftUI preview host `AVCaptureVideoPreviewLayer`, không tạo session mỗi lần render.
- [ ] Camera trước/sau, flash/torch/focus/zoom đều kiểm tra capability.
- [ ] Preview crop/rotation/mirroring và encoded EXIF orientation được kiểm tra trên nhiều thiết bị.
- [ ] Camera/Microphone/Photos permission được xin và khai báo đúng tác vụ; không yêu cầu rộng nếu không cần.
- [ ] Denied/Restricted/Unavailable/Interrupted có UI và fallback rõ ràng.
- [ ] Lifecycle app/scene/background/process death không để camera chạy hoặc callback sai màn.
- [ ] ImageProxy/sample buffers và outputs được release/close đúng thời hạn, tránh memory leak.
- [ ] Chỉ bind analysis/video khi cần, tối ưu sample rate, resolution, thermal/battery.
- [ ] Ảnh encoded được validate loại/size/pixel dimensions, stage vào app-owned storage.
- [ ] File và outbox có owner/account/tenant/order/captureId, không dùng file chung A/B.
- [ ] Camera callback/encoded file/local commit/server receipt có các UI states khác nhau.
- [ ] Backend kiểm tra authorization, content type, kích thước và idempotency operation.
- [ ] Không lưu toàn bộ ảnh/EXIF/PII vào log, analytics, Intent hoặc UI saved state.
- [ ] Test file lớn/corrupt, disk full, camera error/Cancel và loss of permission.
- [ ] Test simulator/fake và hardware thật, camera trước/sau, rotation lock, multiwindow.
- [ ] Test account switch/logout, QR duplicate, iOS interruption, Android process death.
- [ ] Xác minh các plugin đa nền tảng vẫn thực hiện camera lifecycle/permission/metadata native đúng.

### 30.2. Câu hỏi tự kiểm tra

1. Khi user chỉ cần chụp một ảnh với UI chụp mặc định, vì sao không nhất thiết cần camera custom?
2. Photo Picker và camera capture khác nhau ở điều gì?
3. Vì sao Android TakePicture cần URI output phù hợp và không nên dùng `file://`?
4. Nếu app của bạn khai báo CAMERA permission nhưng user từ chối, system camera Intent có luôn hoạt động không?
5. CameraX Controller khác CameraProvider ở mức kiểm soát nào?
6. Vì sao CameraX ImageAnalysis cần `ImageProxy.close()` trên mọi code path?
7. Khi decoder bất đồng bộ, có thể close ImageProxy ngay sau khi gọi decode không?
8. Vì sao preview và ảnh được chụp có thể khác vùng crop hoặc mirroring?
9. Khi nào phải dùng AVFoundation thay vì UIImagePickerController?
10. Vì sao `AVCaptureSession.startRunning` không nên gọi đồng bộ trên main thread?
11. Callback `didFinishProcessingPhoto` chứng minh điều gì, và chưa chứng minh điều gì?
12. Nếu app chỉ chụp ảnh still, có phải xin microphone không?
13. Với file JPEG 4 MiB nhưng ảnh 4000×3000, vì sao decode UI có thể chiếm ~45,8 MiB?
14. Nếu A bắt đầu chụp rồi B active, camera permission có bảo vệ file A khỏi B tự động không?
15. Khi server trả 403 cho đơn 73, xin thêm Photo Library permission có giải quyết được không?
16. Sau khi camera callback success nhưng app crash trước DB commit, UI có được khẳng định “Đã lưu offline” không?
17. Nếu một barcode xuất hiện ở 8 frames, tại sao chỉ nên điều hướng một lần?
18. Khi iOS camera session bị interrupted, có nên lặp `startRunning` liên tục không?

**Đáp án định hướng:** (1) system camera đã làm việc đủ; (2) chọn ảnh đã có khác tạo ảnh mới; (3) chia sẻ quyền ghi vào đúng đích qua content URI; (4) không bảo đảm, xét manifest/OS; (5) Controller đơn giản, Provider linh hoạt use cases; (6) tránh giữ/khóa pipeline buffers; (7) chỉ đóng khi decoder không còn dùng hoặc đã copy; (8) preview transform khác file output; (9) cần preview/controls/analysis riêng; (10) session có thể block; (11) có encoded photo, chưa có DB/server ACK; (12) không; (13) ảnh decode RGBA cần nhiều byte/pixel; (14) không, app phải scope account; (15) không, đó là backend authorization; (16) không; (17) de-duplicate/cooldown; (18) không, cần kiểm tra nguyên nhân và recovery policy.

### 30.3. Nguồn tài liệu chính thức

- Android — [CameraX architecture](https://developer.android.com/media/camera/camerax/architecture): Controller vs Provider, lifecycle và use cases.
- Android — [CameraX image capture](https://developer.android.com/media/camera/camerax/take-photo): `ImageCapture` và cách ghi file/nhận callback.
- Android — [CameraX image analysis](https://developer.android.com/media/camera/camerax/analyze): `ImageProxy`, analyzer và backpressure.
- Android — [CameraX camera-view reference](https://developer.android.com/reference/androidx/camera/view/CameraController): Controller, preview, tap focus, capture.
- Android — [CameraX overview](https://developer.android.com/media/camera/camerax): tích hợp camera hiện đại.
- Android — [Capture photos with a camera intent](https://developer.android.com/media/camera/camera-deprecated/photobasics): luồng giao việc chụp ảnh qua camera app, FileProvider.
- Android — [FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): chia sẻ URI giới hạn.
- Android — [Permissions best practices](https://developer.android.com/training/permissions/usage-notes): permission đúng thời điểm/nhu cầu.
- Android — [Activity Result APIs](https://developer.android.com/training/basics/intents/result): cách đăng ký/nhận kết quả Activity Result.
- Apple — [Setting up a capture session](https://developer.apple.com/documentation/avfoundation/setting-up-a-capture-session): device input/output, preview, configuration và startRunning.
- Apple — [Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media): camera/micro/Photos permission.
- Apple — [AVCapturePhotoOutput](https://developer.apple.com/documentation/avfoundation/avcapturephotooutput): chụp still ảnh với delegate/settings.
- Apple — [AVCaptureVideoPreviewLayer](https://developer.apple.com/documentation/avfoundation/avcapturevideopreviewlayer): live preview và transforms.
- Apple — [AVCaptureMetadataOutput](https://developer.apple.com/documentation/avfoundation/avcapturemetadataoutput): QR/barcode metadata.
- Apple — [AVCaptureSession](https://developer.apple.com/documentation/avfoundation/avcapturesession): lifecycle, interruptions và runtime errors.
- Apple — [UIImagePickerController](https://developer.apple.com/documentation/uikit/uiimagepickercontroller): camera UI hệ thống UIKit.
- Apple — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker): chọn ảnh đã có bằng quyền hẹp.
- Apple — [PhotoKit](https://developer.apple.com/documentation/photokit): quản lý ảnh trong Photos khi có yêu cầu thực tế.
- Apple — [Background transfer with URLSession](https://developer.apple.com/documentation/foundation/urlsessionconfiguration/background%28withidentifier%3A%29): upload file trong nền sau khi đã stage, không thay quyền camera.

**Kết luận:** tích hợp camera tốt bắt đầu từ **chọn mức API phù hợp**. Khi chỉ chụp một ảnh, luồng camera hệ thống giảm trách nhiệm; khi cần preview, shutter riêng, QR hoặc điều khiển sâu, Android CameraX và iOS AVFoundation phù hợp hơn. Trong mọi trường hợp, camera permission, lifecycle, output encoding/rotation, buffer lifetime, file staging, owner A/B và server ACK là **những hợp đồng độc lập** cần được kiểm tra. Chỉ khi phân định rõ chúng, ứng dụng mới vừa chụp được ảnh trên thiết bị thật, vừa bảo vệ dữ liệu người dùng và phục hồi tốt khi offline hay bị gián đoạn.

