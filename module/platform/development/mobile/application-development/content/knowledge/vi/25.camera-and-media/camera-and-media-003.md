# Xử lý quyền, orientation và vòng đời phiên camera

Khi người dùng mở màn hình quét QR hoặc chụp ảnh bằng chứng, một app di động phải phối hợp **quyền truy cập camera**, **hướng hiển thị/ảnh thực tế** và **vòng đời tài nguyên camera**. Ba vấn đề liên quan nhưng không đồng nhất: đã có quyền không bảo đảm sensor mở được; preview đúng chiều không bảo đảm file ảnh hoặc khung nhận diện đúng chiều; màn hình biến mất không có nghĩa mọi callback camera đã kết thúc.

Ví dụ xuyên suốt là ứng dụng khảo sát hiện trường **FieldNotes**. Người dùng `test-A` mở phiếu `F-204`, chụp ảnh một vết nứt và có thể quét mã QR thiết bị. Ứng dụng phải hoạt động khi offline, không làm mất draft nếu người dùng từ chối camera, chụp ảnh theo hướng đúng khi xoay máy, giải phóng camera khi rời màn hình, và không ghi ảnh của tài khoản A vào phiên đăng nhập B.

Bài thuộc chương **Camera và đa phương tiện**, dịch vụ **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, quản lý vòng đời ứng dụng, quyền, lưu trữ ngoại tuyến và tác vụ nền. Hai nền tảng minh họa là **Android Kotlin/CameraX** và **iOS Swift/AVFoundation**; trường hợp đơn giản chỉ cần ảnh từ thư viện được so sánh với **Android Photo Picker / iOS PhotosPicker** để tránh mở camera hoặc xin quyền không cần thiết.

> **Nguyên tắc:** Chỉ bắt đầu phiên camera khi người dùng muốn dùng tính năng, quyền và phần cứng cho phép, màn hình/owner đủ điều kiện; chỉ lưu ảnh sau khi xác định đúng orientation và dữ liệu; và luôn có đường dừng, phục hồi lỗi, hủy callback cũ theo một phiên camera duy nhất.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **camera capability**, runtime permission/authorization, phần cứng đang bận, quyền lưu ảnh và quyền truy cập phiếu nghiệp vụ.
2. Lập state machine cho yêu cầu quyền, mở camera, xem preview, chụp ảnh, dừng và xử lý interruption.
3. Xin quyền đúng thời điểm trên Android với `ActivityResultContracts.RequestPermission`, trên iOS với `AVCaptureDevice.authorizationStatus/requestAccess`.
4. Lựa chọn CameraX `Preview`, `ImageCapture`, `ImageAnalysis` và `LifecycleOwner` phù hợp; không mở nhiều phiên chỉ vì Compose tái dựng UI.
5. Phân biệt **sensor orientation**, **physical device orientation**, **display rotation**, **targetRotation**, **ImageProxy.rotationDegrees**, EXIF và mirroring.
6. Sử dụng `AVCaptureSession`/`AVCaptureVideoPreviewLayer`/`AVCapturePhotoOutput` và `AVCaptureDevice.RotationCoordinator` để quản lý preview/capture trên iOS.
7. Xử lý camera bị chiếm dụng, permission bị thu hồi, background, chuyển ứng dụng, nhiều cửa sổ, quá nhiệt và khởi tạo thất bại.
8. Bảo vệ ảnh/file tạm, giải phóng camera và các callback theo `captureId`/`sessionEpoch`, không để dữ liệu tài khoản A lọt sang B.
9. Thiết kế kiểm thử quyền, xoay máy, EXIF, ảnh trước/sau crop, camera trước/sau và các race conditions theo lifecycle.
10. Tạo checklist phát hành và giải thích khi nào chỉ dùng picker/hệ thống camera app thay vì tự sở hữu phiên camera.

## 2. Ba ranh giới cần xử lý cùng nhau

~~~mermaid
flowchart TD
    USER["User chọn Chụp ảnh F-204"] --> POLICY["Feature/scope/authorization check"]
    POLICY --> AVAILABLE{"Camera có sẵn?"}
    AVAILABLE -->|"Không"| FALLBACK["Photo Picker / ghi chú / nhập mã"]
    AVAILABLE -->|"Có"| PERMISSION{"OS camera permission?"}
    PERMISSION -->|"Granted"| OPEN["Bind/configure camera session"]
    PERMISSION -->|"Denied/restricted"| FALLBACK
    PERMISSION -->|"Not determined"| REQUEST["Giải thích rồi request in context"]
    REQUEST --> PERMISSION
    OPEN --> PREVIEW["Preview với rotation/crop/mirror"]
    PREVIEW --> ACTION{"Capture hoặc Scan?"}
    ACTION -->|"Capture"| FILE["Ảnh + orientation metadata"]
    ACTION -->|"Scan"| ANALYZE["Image frames + transforms"]
    FILE --> VERIFY["Verify file/EXIF/quality/account"]
    ANALYZE --> VERIFY
    VERIFY --> LOCAL["Commit app-private attachment/draft"]
    LOCAL --> SYNC["Offline outbox, upload khi authorized"]
    OPEN --> LIFECYCLE["Background/close/interrupt/revoke"]
    LIFECYCLE --> RELEASE["Stop/unbind, close frames, invalidate callback"]
~~~

Một màn hình camera có ít nhất ba loại điều kiện độc lập:

| Điều kiện | Ví dụ | Không được suy từ |
| --- | --- | --- |
| **Quyền OS** | User cho app dùng camera | Nút “Chụp” hiện trên UI |
| **Tài nguyên khả dụng** | Có camera sau, camera không bị chiếm, pipeline hỗ trợ use cases | Permission `GRANTED` |
| **Quyền nghiệp vụ và mục đích** | `test-A` được ghi attachment vào `F-204` | App có quyền Camera |

Thêm một điều kiện thứ tư là **owner còn sống**: Activity/scene còn muốn sử dụng camera không? Một response của request quyền/capture về muộn sau logout hoặc navigation phải được bỏ qua theo session/capture token.

## 3. Chọn API với ít quyền và trách nhiệm nhất

| Nhu cầu thật | Android | iOS | Ai sở hữu camera? |
| --- | --- | --- | --- |
| Chọn một ảnh có sẵn | Android Photo Picker | SwiftUI PhotosPicker | Ứng dụng **không mở camera** |
| Chụp ảnh bằng camera app hệ thống | `TakePicture`/camera intent với `FileProvider` khi phù hợp | `UIImagePickerController` camera hoặc API hệ thống phù hợp | Chủ yếu camera app/system UI |
| Preview có overlay quét QR liên tục | CameraX `Preview` + `ImageAnalysis` | AVFoundation `AVCaptureSession` + `AVCaptureVideoDataOutput` | App sở hữu camera |
| Chụp ảnh có UI/focus/flash riêng | CameraX `ImageCapture` | `AVCapturePhotoOutput` | App sở hữu camera |
| Ghi video có âm thanh | CameraX VideoCapture + audio config | `AVCaptureMovieFileOutput`/video+audio inputs | App sở hữu camera và microphone |
| Nhận diện mã QR bằng scanner cấp cao khi khả dụng | Scanner SDK/system service theo điều kiện | AVFoundation metadata scanner / API phù hợp | Tùy framework/OS |
| Đính kèm PDF | Storage Access Framework | `fileImporter`/document picker | Không dùng camera |

**Đừng xin `CAMERA` chỉ để chọn ảnh từ thư viện.** Ngược lại, app chủ động mở camera bằng CameraX/AVFoundation cần quyền video capture tương ứng. Việc dùng intent của camera app bên ngoài có hành vi quyền/URI riêng theo Android version và cách cấu hình, nên kiểm đúng contract thay vì khái quát rằng mọi camera flow đều cùng một dialog.

### 3.1. Camera và microphone là hai quyền khác nhau

Chụp **ảnh tĩnh** thông thường chỉ cần camera; video **có âm thanh** có thể cần cả camera và microphone. Camera grant không tự cho ghi âm. Nếu user từ chối microphone, product có thể cho phép quay **video không tiếng**, nếu API/configuration và mục đích hỗ trợ. Không tự thu audio hoặc phát video clip im lặng rồi tuyên bố đã ghi lời nói thành công.

### 3.2. Thư viện ảnh và lưu file không cùng permission

Ảnh chụp có thể lưu vào **app-private storage** và đồng bộ qua HTTPS mà không cần xin quyền **đọc toàn thư viện ảnh**. Nếu user yêu cầu lưu vào Photos/MediaStore công khai, đó là luồng xuất ảnh khác, với API/quy tắc phù hợp OS. Gắn một ảnh vào phiếu ngoại tuyến không đồng nghĩa phải lưu bản đó vào thư viện ảnh của thiết bị.

## 4. Mô hình trạng thái phiên camera

Một boolean `isCameraOpen` không diễn tả đủ trạng thái. Đề xuất state machine:

~~~text
UNAVAILABLE
  hardware missing / blocked by policy

IDLE
  user chưa yêu cầu camera; không giữ tài nguyên

NEEDS_PERMISSION
  chưa được cấp hoặc cần giải thích

REQUESTING_PERMISSION
  đang chờ OS callback

CONFIGURING
  tạo device input / use cases / preview surface

RUNNING
  preview/capture hợp lệ

CAPTURING
  đang chụp ảnh, cần chờ result theo captureId

INTERRUPTED
  OS thu hồi camera hoặc chuyển background/thermal

STOPPING
  ngừng nhận frame, hủy callbacks, đóng session

ERROR_RECOVERABLE
  session configure/start lỗi nhưng có thể retry

TERMINAL
  feature đóng hoặc account/capture context không còn hợp lệ
~~~

### 4.1. Những chuyển trạng thái cần kiểm

| Sự kiện | Trước | Sau | Hành động |
| --- | --- | --- | --- |
| Mở editor nhưng chưa bấm camera | IDLE | IDLE | Không khởi tạo sensor |
| User bấm Chụp | IDLE | NEEDS_PERMISSION hoặc CONFIGURING | Kiểm availability/current permission |
| User chấp thuận | REQUESTING_PERMISSION | CONFIGURING | Kiểm lại owner/account trước mở |
| User từ chối | REQUESTING_PERMISSION | IDLE/fallback | Giữ draft, cho picker/ghi chú |
| Preview sẵn | CONFIGURING | RUNNING | Hiện shutter |
| Bấm shutter | RUNNING | CAPTURING | Cấp captureId, snapshot metadata |
| File được lưu đúng | CAPTURING | RUNNING/REVIEW | Kiểm file, output rotation, account |
| Phone lock/app background | RUNNING | STOPPING/INTERRUPTED | Release theo OS/lifecycle |
| Camera dùng bởi app khác | CONFIGURING/RUNNING | INTERRUPTED/ERROR | Thông báo/cho thử lại |
| Logout A, login B | Bất kỳ | TERMINAL | Invalidate generation, partition data |
| Return từ Settings | IDLE | Đánh giá lại | Không tin booleans permission đã lưu |

### 4.2. Serial ownership và phiên cũ

Dùng **sessionGeneration** (mỗi lần tạo camera owner) và **captureId** (mỗi yêu cầu chụp). Khi callback của capture A trở về sau khi người dùng đã đóng màn hình/đăng nhập tài khoản B, callback không có quyền tự cập nhật state của capture B. Đừng nhầm `LifecycleOwner` với `account authorization owner`: OS có thể giữ camera hợp lệ trong lúc account nghiệp vụ đã hết hiệu lực.

## 5. Android: khai báo quyền và kiểm phần cứng

Ví dụ giả định FieldNotes tự điều khiển **CameraX** và camera chỉ là tính năng **tùy chọn**:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.CAMERA" />

    <!-- Chỉ khi upload qua Internet thực sự được dùng. -->
    <uses-permission
        android:name="android.permission.INTERNET" />

    <!-- Camera không là điều kiện để cài và viết phiếu. -->
    <uses-feature
        android:name="android.hardware.camera"
        android:required="false" />

    <application android:label="FieldNotes">
        <!-- Activities/provider/services do dự án định nghĩa. -->
    </application>
</manifest>
~~~

Không thêm `RECORD_AUDIO` nếu không ghi âm; không thêm `READ_MEDIA_IMAGES` nếu chỉ chụp bằng CameraX và lưu app-private file. **Kiểm merged Release manifest** vì thư viện phụ thuộc có thể thêm permission/feature. Việc khai báo camera trong manifest không bảo đảm điện thoại có **camera trước/sau cụ thể**, bộ camera trước/sau không bị bận hoặc tổ hợp use cases được hỗ trợ.

### 5.1. API level và quyền

- Android 6.0+ dùng runtime permission cho `CAMERA` theo target/OS rules, thay vì tin mỗi manifest.
- User có thể từ chối, chọn cơ chế cấp quyền tạm thời theo OS, đổi trong Settings hoặc policy doanh nghiệp có thể giới hạn.
- Trạng thái current permission phải được kiểm lại **khi sử dụng camera**, không lưu `cameraGranted=true` mãi trong preferences.
- Rationale có thể được hiển thị đúng ngữ cảnh khi `shouldShowRequestPermissionRationale` trả phù hợp; không tự viết dialog giả làm OS prompt.
- Không dùng `MANAGE_EXTERNAL_STORAGE`/full media read chỉ để đính kèm một ảnh.

## 6. Android: yêu cầu quyền khi user bấm chụp

Sườn dùng `ActivityResultContracts.RequestPermission` trong một `ComponentActivity`. Đăng ký launcher như thuộc tính thành viên/ở lifecycle phù hợp, không tạo launcher lại trong callback tùy ý.

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.content.ContextCompat

class PhotoEvidenceActivity : ComponentActivity() {
    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { granted ->
        if (granted) {
            if (isCurrentPhotoRequestValid()) {
                openCameraUi()
            }
        } else {
            offerPickerOrText()
        }
    }

    fun onCapturePhotoPressed() {
        val alreadyGranted = ContextCompat.checkSelfPermission(
            this,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (alreadyGranted) {
            openCameraUi()
            return
        }

        // UI rationale có thể hiện khi thích hợp, sau đó
        // mới thực hiện request theo hành động user.
        permissionLauncher.launch(Manifest.permission.CAMERA)
    }

    private fun isCurrentPhotoRequestValid(): Boolean {
        // Project-specific: screen visible, request generation,
        // account, draft and session still valid.
        return !isFinishing
    }

    private fun openCameraUi() {
        // Navigate to CameraX UI / bind use cases
        // ONLY after checking current owner.
    }

    private fun offerPickerOrText() {
        // Phương án nhập tay hoặc chọn ảnh có sẵn.
    }
}
~~~

`isCurrentPhotoRequestValid()` chỉ kiểm `isFinishing` trong mã minh họa, **không đủ cho production**. Cần bảo vệ toàn bộ `accountId/draftId/sessionEpoch/requestGeneration`. Một callback permission đến sau khi user rời màn hình phải không tự mở camera hoặc quay về route cũ.

### 6.1. Không spam permission prompt

Nếu user từ chối, vẫn cho lưu phiếu. Khi quyền bị từ chối lâu dài hoặc restricted, có thể giải thích người dùng mở Settings thủ công; **không tạo vòng lặp request**. Trạng thái `shouldShowRequestPermissionRationale=false` không luôn phân biệt được “chưa từng hỏi” với “không hỏi lại được”, vì semantics phụ thuộc OS và lịch sử; quản lý UX đúng thay vì suy đoán tuyệt đối.

### 6.2. Compose dùng launcher ở owner phù hợp

Trong Compose có `rememberLauncherForActivityResult` để xin quyền, nhưng chỉ gọi `launch` sau user action, giữ state theo lifecycle. Không xin permission ở thân `@Composable`, không thực hiện camera bind trong mỗi lần recomposition. Có thể chọn camera screen chỉ được navigate sau khi có quyền, hoặc màn hình camera có state `NEEDS_PERMISSION` rồi tự xử lý; chọn một flow nhất quán.

## 7. Android CameraX: kiến trúc phiên camera theo use cases

~~~mermaid
flowchart TD
    OWNER["LifecycleOwner: Activity/Fragment/Camera screen"] --> PROVIDER["ProcessCameraProvider"]
    PROVIDER --> CAMERA["Selected Camera (back/front)"]
    CAMERA --> PREVIEW["Preview -> PreviewView"]
    CAMERA --> PHOTO["ImageCapture -> File/OutputStream"]
    CAMERA --> ANALYSIS["ImageAnalysis -> ImageProxy -> analyzer"]
    CAMERA --> VIDEO["VideoCapture when needed"]
    PHOTO --> REPO["Validate + app-private storage"]
    ANALYSIS --> SCANNER["Decode QR/ML, close ImageProxy"]
    REPO --> OUTBOX["Account-scoped offline outbox"]
~~~

CameraX trừu tượng camera device qua các **use cases**. Với ảnh bằng chứng:

- `Preview` cho giao diện xem camera; `PreviewView` quản lý nhiều chi tiết biến đổi/hệ thống surface.
- `ImageCapture` cho chụp ảnh tĩnh, trả `ImageProxy` hoặc lưu file qua `OutputFileOptions`.
- `ImageAnalysis` chỉ khi cần xử lý frames (quét QR, nhận diện); cần đóng `ImageProxy`.
- `VideoCapture` chỉ khi ghi video; audio có điều kiện quyền riêng.
- `ProcessCameraProvider.bindToLifecycle` liên kết tài nguyên với owner, giúp CameraX mở/dừng theo lifecycle thay vì app phải tự gọi mọi bước mở camera thủ công. Xem [CameraX architecture](https://developer.android.com/media/camera/camerax/architecture).

### 7.1. Chọn chủ sở hữu phiên

Đơn giản nhất là bind vào lifecycle của **camera screen Fragment/Activity**. Nếu Activity chứa nhiều tab và chỉ tab Camera cần camera, bind toàn bộ camera vào Activity có thể khiến camera vẫn hoạt động khi user chuyển sang tab khác trong cùng Activity vẫn RESUMED. Khi đó nên dùng lifecycle của Fragment/component camera phù hợp hoặc bind/unbind khi route active theo owner rõ.

Không tạo `ProcessCameraProvider`/`LifecycleCameraController` cho mỗi recomposition hoặc mỗi lần callback từ UI. Camera là tài nguyên độc quyền, cần có **một owner có thể xác định**.

### 7.2. Chỉ bind các use cases cần thiết

Kết hợp quá nhiều streams/resolutions có thể vượt giới hạn hardware hoặc dẫn tới latency. Một màn hình chụp ảnh có thể chỉ dùng `Preview + ImageCapture`. Một màn hình quét QR có thể dùng `Preview + ImageAnalysis`. Thêm video/ảnh/analysis đồng thời chỉ khi tổ hợp đó hỗ trợ và đã test.

## 8. Android CameraX: tạo preview và ImageCapture

Ví dụ dùng Kotlin và `ProcessCameraProvider`, giả định app đã có runtime camera grant. `PreviewView` được tạo trong UI layout/Compose AndroidView và có một `LifecycleOwner` tương ứng.

~~~kotlin
import android.content.Context
import android.view.Surface
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageCapture
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner

class PhotoCameraBinder(
    private val context: Context,
    private val lifecycleOwner: LifecycleOwner,
    private val previewView: PreviewView
) {
    private var provider: ProcessCameraProvider? = null
    private var boundPreview: Preview? = null
    private var boundCapture: ImageCapture? = null
    private var generation = 0L
    var imageCapture: ImageCapture? = null
        private set

    fun bind(
        onReady: () -> Unit,
        onFailure: (Throwable) -> Unit
    ) {
        val requestGeneration = ++generation
        val future = ProcessCameraProvider.getInstance(context)
        future.addListener({
            try {
                if (requestGeneration != generation ||
                    !lifecycleOwner.lifecycle.currentState.isAtLeast(
                        Lifecycle.State.STARTED
                    )) return@addListener
                val cameraProvider = future.get()
                val target = previewView.display?.rotation
                    ?: Surface.ROTATION_0

                val preview = Preview.Builder()
                    .setTargetRotation(target)
                    .build()

                val capture = ImageCapture.Builder()
                    .setTargetRotation(target)
                    .setCaptureMode(
                        ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY
                    )
                    .build()

                preview.surfaceProvider =
                    previewView.surfaceProvider

                // This owner must own the selected use cases.
                // Do not call unbindAll() globally from
                // unrelated camera screens/owners.
                boundPreview?.let { cameraProvider.unbind(it) }
                boundCapture?.let { cameraProvider.unbind(it) }
                cameraProvider.bindToLifecycle(
                    lifecycleOwner,
                    CameraSelector.DEFAULT_BACK_CAMERA,
                    preview,
                    capture
                )

                provider = cameraProvider
                boundPreview = preview
                boundCapture = capture
                imageCapture = capture
                onReady()
            } catch (error: Throwable) {
                onFailure(error)
            }
        }, ContextCompat.getMainExecutor(context))
    }

    fun unbind() {
        generation++ // invalidate pending provider callbacks
        provider?.let { cameraProvider ->
            boundPreview?.let { cameraProvider.unbind(it) }
            boundCapture?.let { cameraProvider.unbind(it) }
        }
        boundPreview = null
        boundCapture = null
        provider = null
        imageCapture = null
    }
}
~~~

**Giới hạn của sườn:** nó minh họa `bindToLifecycle`, kiểm generation và unbind **đúng các use cases owner đã bind**. Các thao tác bind/unbind trong mẫu được gọi trên **main executor**, và production vẫn cần điều phối nhiều camera owners, quyền bị thu hồi, lỗi thiết bị và lệnh capture đang chạy. Nếu user đổi lens, cần rebind có kiểm soát, không cho stale provider callback bind lại camera. Dùng `CameraController` nếu muốn CameraX tự quản lý nhiều cấu hình phổ biến; `CameraProvider` cho mức tùy chỉnh sâu hơn.

## 9. Android: chụp và lưu ảnh theo một captureId

Trong app offline-first, lưu ảnh vào **file riêng của app** thường hợp lý hơn tự đưa ngay vào gallery công khai. Khi chụp xong, phải xác nhận file thực sự tồn tại, có kích thước hợp lý và context phiên chụp còn hợp lệ.

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.core.content.ContextCompat
import java.io.File

fun captureToPrivateStaging(
    context: Context,
    imageCapture: ImageCapture,
    captureId: String,
    onSuccess: (String, File, Uri?) -> Unit,
    onFailure: (String, Throwable) -> Unit
) {
    // File temp only. Real app validates IDs and quotas.
    val staged = File.createTempFile(
        "fieldnotes-", ".jpg", context.cacheDir
    )
    val options = ImageCapture.OutputFileOptions
        .Builder(staged)
        .build()

    imageCapture.takePicture(
        options,
        ContextCompat.getMainExecutor(context),
        object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(
                result: ImageCapture.OutputFileResults
            ) {
                if (!staged.isFile || staged.length() == 0L) {
                    staged.delete()
                    onFailure(
                        captureId,
                        IllegalStateException("Empty capture")
                    )
                    return
                }
                onSuccess(captureId, staged, result.savedUri)
            }

            override fun onError(
                exception: ImageCaptureException
            ) {
                staged.delete()
                onFailure(captureId, exception)
            }
        }
    )
}
~~~

Đây là **bước capture-to-staging**, không phải pipeline hoàn chỉnh. `onSuccess` chưa đồng nghĩa attachment cho F-204 đã được commit: cần parse/validate output, orientation, size/dimensions và privacy metadata; chuyển file sang app-private **durable** storage trước khi outbox phụ thuộc vào nó; liên kết account/draft/captureId trong transaction; dọn temp khi thành công hoặc hủy. `cacheDir` có thể được hệ thống dọn, không được là nguồn duy nhất của một pending offline attachment nhiều ngày.

### 9.1. Callback cũ không được gắn ảnh vào phiên mới

~~~text
t0: A bấm shutter, captureId=CAP-A, account=test-A
t1: A rời editor và logout
t2: B login, mở phiếu khác
t3: Callback CAP-A báo file đã lưu
Sai: thêm file vào "currentDraft" của B
Đúng: kiểm captureId, account, draftId và sessionEpoch;
      giữ/xóa CAP-A theo policy của A.
~~~

Callbacks có thể về sau `onStop` hoặc giữa configuration change. Đừng lưu bằng biến global `currentDraftId` không có owner; bất cứ đường callback success/error đều phải xác định yêu cầu gốc còn sống không.

### 9.2. Dùng file an toàn thay vì tin đuôi .jpg

Trong production cần giới hạn bytes, kiểm MIME/bytes thực, kích thước pixel và khả năng decode, EXIF/mirroring, chống path traversal và tránh log tên file/URI nhạy cảm. Khi đồng bộ server, backend cũng phải kiểm ownership, content type và policy xử lý media. Không gửi ảnh chụp thẳng cho analytics/crash SDK.

## 10. Android orientation: năm khái niệm không đồng nhất

| Khái niệm | Là gì? | Lỗi điển hình |
| --- | --- | --- |
| **Sensor orientation** | Cảm biến gắn lệch một góc cố định so với thân máy | Coi sensor mặc định cùng hướng UI |
| **Physical orientation** | Hướng thiết bị hiện đang được cầm | Máy nằm phẳng khiến orientation khó xác định |
| **Display rotation** | `Surface.ROTATION_0/90/180/270` của display | Coi rotation UI là hướng vật lý bất biến |
| **Target rotation** | Hướng đích mà use case cần biểu diễn | Chỉ set lúc khởi tạo trong app khóa portrait |
| **Image/EXIF rotation** | Metadata/pixels quy định ảnh hiển thị upright | Xoay hai lần hoặc bỏ qua EXIF |

Một màn hình có thể khóa portrait trong khi người dùng xoay điện thoại ngang để chụp. Preview, ảnh lưu và thuật toán nhận diện có thể nhận **các phép biến đổi khác nhau** và phải được kiểm độc lập.

### 10.1. CameraX xử lý xoay buffer và/hoặc metadata

- `ImageAnalysis` trả `ImageProxy.imageInfo.rotationDegrees`: số độ cần xoay **theo chiều kim đồng hồ** để khớp target rotation.
- `ImageCapture` có thể xoay buffer, ghi EXIF hoặc cả hai tùy HAL/định dạng.
- `PreviewView` hiển thị thông qua transform; không có nghĩa pixel buffer của `ImageAnalysis` đã cùng tọa độ UI.
- `ImageCapture.targetRotation` và `ImageAnalysis.targetRotation` có thể được cập nhật trong lifecycle đang chạy.

Ví dụ: JPEG có raw pixel width=4032, height=3024 và EXIF orientation biểu thị cần xoay 90°. Viewer tôn trọng EXIF sẽ hiển thị portrait; thư viện đọc raw pixel bỏ qua EXIF lại thấy landscape. Nếu app áp EXIF rồi vẫn xoay thêm 90°, ảnh sẽ sai hướng.

Nguồn: [CameraX use case rotations](https://developer.android.com/media/camera/camerax/orientation-rotation), [CameraX configuration](https://developer.android.com/media/camera/camerax/configuration).

### 10.2. Device orientation khác display rotation bị khóa

Một app khóa portrait có thể không phát display rotation mới khi người dùng xoay thân máy ngang. CameraX hướng dẫn `OrientationEventListener` để cập nhật target rotation theo hướng vật lý khi cần:

~~~kotlin
import android.content.Context
import android.view.OrientationEventListener
import android.view.Surface
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageCapture

fun watchCaptureRotation(
    context: Context,
    capture: ImageCapture,
    analysis: ImageAnalysis?
): OrientationEventListener {
    val listener = object : OrientationEventListener(context) {
        override fun onOrientationChanged(degrees: Int) {
            if (degrees == ORIENTATION_UNKNOWN) return

            val target = when (degrees) {
                in 45..134 -> Surface.ROTATION_270
                in 135..224 -> Surface.ROTATION_180
                in 225..314 -> Surface.ROTATION_90
                else -> Surface.ROTATION_0
            }
            capture.targetRotation = target
            analysis?.targetRotation = target
        }
    }
    if (listener.canDetectOrientation()) listener.enable()
    return listener
}
~~~

Mapping là **ví dụ chuẩn theo tài liệu CameraX**; cần test theo thiết bị, natural orientation, camera facing, display nhiều màn hình và yêu cầu hỗ trợ reverse portrait/landscape. Giữ reference để `listener.disable()` khi camera rời foreground; tránh leak nhiều listeners. Khi cảm biến dao động quanh ngưỡng 45°/135°, có thể áp hysteresis/tính ổn định để không đổi hướng liên tục.

### 10.3. Không xoay ảnh hai lần

Một frame có `rotationDegrees=90` có hai cách xử lý:

1. Giữ pixel nguyên và truyền rotation=90 cho thư viện scan/ML hỗ trợ metadata.
2. Tự xoay pixel rồi báo rotation=0 cho downstream.

Không áp cả hai. Với JPEG/EXIF phải thống nhất viewer/thumbnail/backend để **metadata được áp đúng một lần**. Raw buffer và encoded image không luôn biểu diễn orientation giống nhau.

## 11. Preview crop, mirroring và tọa độ overlay

Camera preview hiển thị trên view 16:9 có thể phải crop ảnh sensor 4:3. Bounding box từ QR detector nằm trong tọa độ raw `ImageProxy` thường **không tự trùng** với tọa độ `PreviewView`.

~~~mermaid
flowchart LR
    SENSOR["Sensor/image buffer"] --> ROT["Rotation to target frame"]
    ROT --> CROP["Scale and crop to PreviewView"]
    CROP --> MIRROR["Optional front-camera preview mirror"]
    MIRROR --> OVERLAY["Overlay box/screen coordinates"]
    SENSOR --> FILE["Separate capture/EXIF path"]
~~~

### 11.1. Chỉ nhân tỷ lệ width/height thường sai

~~~text
Sai nếu có crop/rotation/mirror:
screenX = detectedX * viewWidth / imageWidth
screenY = detectedY * viewHeight / imageHeight
~~~

Hãy dùng các CameraX transformation APIs phù hợp với `PreviewView`, hoặc phép biến đổi matrix đã được test trên mọi camera/orientation/scaleType. Việc xử lý QR có thể cần map vùng cảm ứng/tap-to-focus từ UI sang sensor theo chiều ngược.

### 11.2. Camera trước và mirroring

Preview selfie có thể mirror để người dùng nhìn như gương, nhưng ảnh đã lưu, video và ảnh đem đi đọc mã QR có thể dùng policy khác. Mirror là phép phản xạ, không phải xoay 180°.

| Thành phần | Có thể mirror? | Việc cần quyết định |
| --- | --- | --- |
| Selfie preview | Thường có | Người dùng cần preview kiểu gương không? |
| Captured selfie | Tùy UX | Có lưu đúng như preview hay không? |
| QR detector | Thường cần ảnh không bị nhầm hướng | Điểm ảnh/rotation input của thư viện |
| Overlay bounds | Phụ thuộc view transform | Không vẽ box đối xứng sai |
| Export/server | Theo contract | Preview và output có nhất quán không? |

### 11.3. Preview và file capture có thể khác crop

CameraX `ViewPort`/`UseCaseGroup` giúp căn vùng crop các use cases khi khả dụng. Nhưng resolution, sensor mode, zoom và implementation khác nhau vẫn cần test. Đặt vật sát mép preview để kiểm “what you see is what you get”, không chỉ test ảnh chụp chính giữa.

## 12. Android ImageAnalysis: đóng ImageProxy đúng lúc

Quét QR cần `ImageAnalysis`, nhưng analyzer **phải đóng tất cả ImageProxy** để pipeline trả buffers. Nếu quên, preview có thể đứng hình và capture bị chậm.

~~~kotlin
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import java.util.concurrent.ExecutorService

fun buildSynchronousAnalysis(
    executor: ExecutorService,
    inspectFrame: (ImageProxy, Int) -> Unit
): ImageAnalysis {
    val analysis = ImageAnalysis.Builder()
        .setBackpressureStrategy(
            ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST
        )
        .build()

    analysis.setAnalyzer(executor) { frame ->
        try {
            val rotation = frame.imageInfo.rotationDegrees
            // This callback MUST finish synchronously.
            inspectFrame(frame, rotation)
        } finally {
            frame.close()
        }
    }
    return analysis
}
~~~

**Nếu thư viện nhận diện chạy async**, ví dụ ML API trả Task/Future còn tham chiếu `ImageProxy`, **không được** đóng trong `finally` trước khi tác vụ kết thúc. Đóng trong completion/failure/cancellation path tương ứng, có timeout/ownership rõ. Ngược lại, đừng quên đóng frame khi exception hoặc user rời camera.

`STRATEGY_KEEP_ONLY_LATEST` phù hợp scanner realtime muốn giảm backlog, không phù hợp logic cần giữ **mọi frame** để phân tích đầy đủ. Analyzer không được gọi network/ghi database/cập nhật Compose cho từng frame.

## 13. Android lifecycle: route đóng khác Activity dừng

Android Activity/Fragment có thể qua:

~~~text
onCreate -> onStart -> onResume
         -> onPause -> onStop -> onDestroy
~~~

Bind `CameraX` vào lifecycle phù hợp thường giúp mở/dừng camera theo lifecycle; nhưng một **camera route** ở trong Activity vẫn RESUMED có thể đã không còn hiển thị khi user chuyển tab. Nếu bind vào Activity chung, camera có thể tiếp tục chạy.

### 13.1. Compose Navigation và owner đúng

- Bind vào **camera-specific lifecycle owner** hoặc unbind đúng các use cases khi route camera rời foreground.
- `DisposableEffect` có thể gắn việc attach/detach với vòng đời của camera composable.
- Không bind trong thân `@Composable` mỗi lần recomposition.
- ViewModel có thể giữ state/session, nhưng không giữ cứng Activity/PreviewView cũ qua recreation và phải giải phóng khi owner không còn.
- Nếu dùng CameraController, vẫn phải ràng buộc lifecycle và unbind/close khi camera feature không còn active.

### 13.2. Dùng unbind theo nhóm có chủ sở hữu

`cameraProvider.unbindAll()` có thể tháo **mọi** use case trên provider của process, ảnh hưởng màn camera khác. Ưu tiên `cameraProvider.unbind(preview, imageCapture, imageAnalysis)` cho **các instance thực sự đã bind** hoặc có camera coordinator chịu trách nhiệm toàn bộ. Trong `PhotoCameraBinder` ở mục 8, ví dụ đã giữ `boundPreview`/`boundCapture` và tăng `generation` để bỏ provider callback cũ; khi tích hợp phải gọi `unbind()` đúng lifecycle và giữ mọi thao tác provider trên main executor.

### 13.3. Future hoàn thành khi màn hình đã rời

~~~text
t0: ProcessCameraProvider.getInstance() đang pending
t1: User đóng Camera screen
t2: Callback getInstance() về
Sai: bind camera cho owner không còn active
Đúng: kiểm owner state, requestGeneration,
      quyền và account trước bind; nếu invalid thì bỏ.
~~~

## 14. Android camera unavailable, chuyển camera và multi-window

| Tình huống | Kết quả nên có |
| --- | --- |
| Thiết bị không có camera sau | Kiểm camera availability; cho picker/manual |
| Chỉ có camera trước | Cung cấp front camera khi use case phù hợp; test mirror |
| User switch trước/sau | Rebind theo selector với generation/owner guard |
| Camera bận bởi app khác | Thông báo “Camera đang bận”, retry có giới hạn |
| Preview+Capture+Analysis vượt stream combination | Giảm tổ hợp/resolution, không cố mở |
| User vào Settings rút quyền | Khi resume kiểm lại, xử lý lỗi SecurityException |
| Activity rotate | Không nhân đôi binds/preview surfaces |
| Split-screen/multi-window | Hiển thị fallback khi tài nguyên bị giới hạn |
| Lock screen/app background | Dừng/interrupt phù hợp OS/lifecycle |
| Thiết bị policy cấm camera | State RESTRICTED/UNAVAILABLE và fallback |
| Quá nhiệt/hardware service error | Error/recovery, không loop retry vô hạn |

Không tự giả định điện thoại nào cũng có camera front/back, flash, autofocus, 4K, HDR, depth và mọi use case đồng thời. Kiểm hardware capabilities và lựa chọn đường tối thiểu.

## 15. Video và microphone: một phiên khác ảnh tĩnh

Đổi từ ảnh sang video nghĩa là phải quản lý cả recorder/file finalization:

- Camera permission và **microphone permission** là hai quyết định riêng nếu video có âm thanh.
- Recorder có lifecycle start/recording/pausing/finalizing/failed; “bấm Stop” chưa chứng minh file usable.
- Video có thể lưu rotation ở **track transform/metadata**, không nhất thiết buffer pixels luôn upright.
- Một sự kiện interruption/call/thermal/storage full có thể khiến video chưa finalize; phải giữ đúng trạng thái và recovery.
- Camera FPS/video encoding cadence khác sampling của các cảm biến chuyển động, không dùng chung cấu hình.
- Không upload raw video hoặc âm thanh cho vendor ngoài mục đích đã duyệt.

Các mẫu `ImageCapture` trong bài **không phải** hướng dẫn hoàn chỉnh cho video có audio. Chỉ thêm `RECORD_AUDIO` và video session khi sản phẩm có yêu cầu thật.

## 16. iOS: AVFoundation permission, phần cứng và Info.plist

Một ứng dụng sở hữu camera bằng AVFoundation cần mô tả lý do sử dụng camera qua `NSCameraUsageDescription` và xác định authorization bằng `AVCaptureDevice.authorizationStatus(for: .video)`. Nếu ghi âm, còn có `NSMicrophoneUsageDescription` và quyền media type `.audio`. **Usage description không tự cấp quyền.**

~~~xml
<!-- Info.plist: chỉ khai báo những protected resources app dùng. -->
<key>NSCameraUsageDescription</key>
<string>FieldNotes sử dụng camera khi bạn chọn Chụp ảnh
để bổ sung bằng chứng vào phiếu khảo sát.</string>

<!-- Chỉ thêm nếu app có chức năng ghi âm thực tế. -->
<key>NSMicrophoneUsageDescription</key>
<string>FieldNotes sử dụng micro khi bạn chọn Quay video có tiếng.</string>
~~~

Ví dụ xin quyền thông qua API async, **chỉ sau user action**:

~~~swift
import AVFoundation

enum CameraPermissionResult {
    case granted
    case denied
    case restricted
}

func requestCameraIfNeeded() async -> CameraPermissionResult {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .authorized:
        return .granted

    case .notDetermined:
        let granted = await AVCaptureDevice.requestAccess(
            for: .video
        )
        return granted ? .granted : .denied

    case .denied:
        return .denied

    case .restricted:
        return .restricted

    @unknown default:
        return .restricted
    }
}
~~~

Trước khi mở camera, vẫn phải kiểm **thiết bị có camera đúng position/type**, user còn trong flow, app/scene active và account/draft hợp lệ. Nếu user chọn từ chối, giữ phiếu và cho PhotosPicker hoặc nhập ghi chú. User có thể đổi authorization trong Settings, nên **đừng persist `authorized=true` làm nguồn sự thật**.

Tài liệu: [Apple — Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media).

### 16.1. Save vào app-private file khác Save vào Photos

`AVCapturePhotoOutput` trả dữ liệu ảnh mà app có thể lưu trong container riêng để gắn vào F-204, không cần tự thêm read access vào toàn bộ thư viện Photos. Nếu user **chủ động xuất ảnh sang Photos**, áp dụng PhotoKit/add-only/read-write authorization tương ứng với API thực tế và `Info.plist` key phù hợp. **Không xin Photos full-library permission chỉ để chụp ảnh trong camera app của mình**.

### 16.2. Không phải iPad/Mac/simulator nào cũng có camera phù hợp

`AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .back)` có thể trả nil. iOS Simulator có thể không cung cấp real camera; không ép các camera hardware tests chạy trên simulator. Nếu product hỗ trợ nhiều Apple devices, hãy kiểm actual video device selection và authorization chứ không giả định front/back luôn tồn tại.

## 17. iOS AVCaptureSession: cấu hình và start/stop trên serial queue

Core AVFoundation gồm:

~~~mermaid
flowchart TD
    OWNER["CameraOwner: session generation + UI intent"] --> QUEUE["Serial sessionQueue"]
    QUEUE --> SESSION["AVCaptureSession"]
    INPUT["AVCaptureDeviceInput: camera"] --> SESSION
    SESSION --> PREVIEW["AVCaptureVideoPreviewLayer"]
    SESSION --> PHOTO["AVCapturePhotoOutput"]
    PHOTO --> DELEGATE["Photo capture delegate (retained per capture)"]
    DELEGATE --> FILE["File data + metadata"]
    FILE --> STORAGE["App-private attachment + outbox"]
    SESSION --> INTERRUPT["Runtime/interrupt notifications"]
    INTERRUPT --> OWNER
~~~

`AVCaptureSession.startRunning()` là **lời gọi đồng bộ và có thể chặn**, nên Apple khuyến nghị chạy trên **serial queue không phải main**. Thay đổi inputs/outputs qua `beginConfiguration()`/`commitConfiguration()`; **không gọi `startRunning()` giữa một cặp begin/commit**. Session còn phải xử lý interrupted/runtime error riêng.

### 17.1. Sườn Swift tạo session và photo output

~~~swift
import AVFoundation
import Foundation

enum CameraSetupError: Error {
    case noBackCamera
    case cannotAddInput
    case cannotAddOutput
}

final class PhotoSessionOwner {
    let session = AVCaptureSession()
    let photoOutput = AVCapturePhotoOutput()

    // All session mutations stay on this serial queue.
    private let sessionQueue = DispatchQueue(
        label: "fieldnotes.camera.session"
    )
    private var configured = false

    func configureAndStart(
        onResult: @escaping (Result<Void, Error>) -> Void
    ) {
        sessionQueue.async { [weak self] in
            guard let self else { return }

            do {
                if !self.configured {
                    guard let device =
                        AVCaptureDevice.default(
                            .builtInWideAngleCamera,
                            for: .video,
                            position: .back
                        ) else {
                        throw CameraSetupError.noBackCamera
                    }

                    let input = try AVCaptureDeviceInput(
                        device: device
                    )

                    self.session.beginConfiguration()
                    defer {
                        self.session.commitConfiguration()
                    }

                    self.session.sessionPreset = .photo

                    guard self.session.canAddInput(input) else {
                        throw CameraSetupError.cannotAddInput
                    }
                    self.session.addInput(input)

                    guard self.session.canAddOutput(
                        self.photoOutput
                    ) else {
                        self.session.removeInput(input)
                        throw CameraSetupError.cannotAddOutput
                    }
                    self.session.addOutput(self.photoOutput)
                    self.configured = true
                }

                // See note below: startRunning must occur AFTER
                // commitConfiguration, not inside its scope.
                if !self.session.isRunning {
                    self.session.startRunning()
                }
                DispatchQueue.main.async {
                    onResult(.success(()))
                }
            } catch {
                DispatchQueue.main.async {
                    onResult(.failure(error))
                }
            }
        }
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

**Quan trọng — sườn ở trên cần chỉnh thứ tự trước khi đưa vào code thật:** `defer { commitConfiguration() }` bên trong nhánh cấu hình chỉ chạy **khi scope hiện tại thoát**; vì `startRunning()` ở phần còn lại của scope outer, `defer` của nhánh `if` đã chạy xong trước khi `startRunning()` được gọi. Tuy nhiên cách viết này khó audit và dễ bị sửa sai. Khuyến nghị tách rõ **configureSessionOnQueue() → commitConfiguration → startRunning()** thành các bước riêng (xem mục 17.2) và thêm phiên bản/generation guard.

Các lỗi thiết lập không được coi là “camera permission denied”: có thể do phần cứng, resource busy, session preset không được hỗ trợ hoặc concurrent use. **Đừng catch lỗi rồi tiếp tục `startRunning()` với graph đã cấu hình dở.**

### 17.2. Ranh giới chính xác của configure và start

~~~text
sessionQueue:
    verify session generation + scene active
    if not configured:
        session.beginConfiguration()
        add authorized input(s)
        add output(s)
        session.commitConfiguration()
    verify still requested to run
    session.startRunning()  // may block, outside configuration
    observe didStartRunning/runtimeError/interruptions
~~~

Trên Swift 6 strict concurrency, cần xử lý **actor isolation/Sendable** phù hợp deployment toolchain. Một class dùng `DispatchQueue` đơn giản như trên minh họa resource serialization nhưng **không phải cam kết compiler strict-concurrency sẽ tự chấp nhận mọi capture**. Dùng owner được cô lập và các callbacks gửi UI qua `MainActor`; nếu triển khai actor với AVFoundation, không được tạo race giữa `startRunning` và `beginConfiguration`. Tham khảo mẫu chính thức [AVCam: Building a camera app](https://developer.apple.com/documentation/avfoundation/avcam-building-a-camera-app).

### 17.3. Preview/session cleanup

Một lần `stopRunning()` chỉ ngừng flow; app vẫn giữ objects/session graph để mở lại nếu policy cho phép. Khi camera screen thực sự đóng và owner bị hủy, release observers/delegates, layer links và resources theo lifecycle. Đừng tạo một `AVCaptureSession` mỗi lần SwiftUI `body` recompute.

## 18. iOS: SwiftUI preview với AVCaptureVideoPreviewLayer

Một `AVCaptureVideoPreviewLayer` hiển thị camera frames khi session chạy. Trong SwiftUI, dùng một `UIViewRepresentable` để gói một `UIView` có preview layer; giữ owner/session tại ViewModel/coordinator có lifetime rõ.

~~~swift
import SwiftUI
import AVFoundation

final class CameraPreviewView: UIView {
    override class var layerClass: AnyClass {
        AVCaptureVideoPreviewLayer.self
    }

    var previewLayer: AVCaptureVideoPreviewLayer {
        layer as! AVCaptureVideoPreviewLayer
    }
}

struct CameraPreview: UIViewRepresentable {
    let session: AVCaptureSession

    func makeUIView(context: Context) -> CameraPreviewView {
        let view = CameraPreviewView()
        view.previewLayer.videoGravity = .resizeAspectFill
        view.previewLayer.session = session
        return view
    }

    func updateUIView(
        _ view: CameraPreviewView,
        context: Context
    ) {
        // Update layer layout/owner explicitly if needed.
        // Don't call startRunning on the main thread here.
    }
}
~~~

`UIViewRepresentable` trên iOS gắn với main/UI thread. **Không gọi `startRunning()` trong `makeUIView/updateUIView`**. SwiftUI có thể cập nhật view nhiều lần; camera session được tạo/configure/start/stop bởi owner khác, nối vào preview layer sau khi bảo đảm lifecycle/authorization phù hợp.

### 18.1. Aspect fill có crop

`videoGravity = .resizeAspectFill` giúp preview kín view nhưng crop một phần khung sensor. Vì vậy bounding box từ `AVCaptureVideoDataOutput`/Vision cần map qua layer transforms với orientation/mirror đúng; phép nhân hai tỷ lệ width/height thô có thể lệch.

### 18.2. Camera scene không đồng nhất toàn app

iPad có thể có nhiều windows/scenes. Khi một scene camera rời active, owner cần xem session còn được phép chạy hay nên dừng. Camera ownership phải được điều phối, không để hai scenes vừa tự tạo camera graph vừa giả định tài nguyên camera luôn rảnh.

## 19. iOS orientation: RotationCoordinator và AVCaptureConnection

Trên iOS hỗ trợ API mới, `AVCaptureDevice.RotationCoordinator` theo dõi hướng vật lý camera và cung cấp **hai giá trị góc khác nhau**:

- `videoRotationAngleForHorizonLevelPreview` dành cho preview.
- `videoRotationAngleForHorizonLevelCapture` dành cho ảnh/video được capture.

Áp vào connection phù hợp, và **kiểm `isVideoRotationAngleSupported(angle)` trước khi gán `videoRotationAngle`**. Giá trị rotation hợp lệ theo API connection thường thuộc các góc bội 90°; việc gán góc không được hỗ trợ có thể ném exception.

### 19.1. Sườn áp góc cho preview và photo output

~~~swift
import AVFoundation

// Called when the AVCaptureSession is configured,
// preview layer and chosen camera device both exist.
// Synchronize connection mutation with camera owner.
func applyCameraRotation(
    device: AVCaptureDevice,
    previewLayer: AVCaptureVideoPreviewLayer,
    photoOutput: AVCapturePhotoOutput
) -> AVCaptureDevice.RotationCoordinator {
    let coordinator = AVCaptureDevice.RotationCoordinator(
        device: device,
        previewLayer: previewLayer
    )

    let previewAngle =
        coordinator.videoRotationAngleForHorizonLevelPreview

    if let connection = previewLayer.connection,
       connection.isVideoRotationAngleSupported(
           previewAngle
       ) {
        connection.videoRotationAngle = previewAngle
    }

    let captureAngle =
        coordinator.videoRotationAngleForHorizonLevelCapture

    if let connection = photoOutput.connection(
        with: .video
    ), connection.isVideoRotationAngleSupported(
        captureAngle
    ) {
        connection.videoRotationAngle = captureAngle
    }

    return coordinator
}
~~~

**Đây là snapshot ban đầu của hai góc, chưa đủ cho mọi lúc.** Phải **giữ coordinator sống** và quan sát các góc khi thiết bị xoay (KVO/callback theo phiên bản API), cập nhật preview connection và capture connection ở hàng đợi/actor thích hợp. Preview rotation và capture rotation **không nhất thiết giống nhau**; không copy một góc từ preview sang file chụp.

Các API `RotationCoordinator`/`videoRotationAngle` hiện đại cần **availability guard** khi deployment target cũ; nếu app hỗ trợ iOS cũ, dùng cơ chế orientation trước đó phù hợp SDK, test và không bỏ qua compiler availability. Xem [Apple RotationCoordinator](https://developer.apple.com/documentation/avfoundation/avcapturedevice/rotationcoordinator), [AVCaptureConnection.videoRotationAngle](https://developer.apple.com/documentation/avfoundation/avcaptureconnection/videorotationangle).

### 19.2. Rotation metadata không đồng nghĩa xoay pixel vật lý

Apple nêu rằng connection đến `AVCapturePhotoOutput` có thể biểu diễn rotation qua **EXIF**, `AVCaptureMovieFileOutput` qua **QuickTime track matrix**; trong khi `AVCaptureVideoDataOutput` có thể trả buffer đã xoay, làm tăng xử lý per frame. Không xoay buffer thêm nếu connection đã làm, không áp EXIF hai lần. Với custom recording qua `AVAssetWriter`, cân nhắc track transform thay xoay mọi frame khi thiết kế phù hợp.

### 19.3. Mirroring là cấu hình riêng

Front-camera preview có thể được mirror qua `AVCaptureConnection` (khi supported); captured photo có thể giữ hoặc bỏ mirror theo UX. Kiểm `isVideoMirroringSupported` và `automaticallyAdjustsVideoMirroring` nếu dùng; không mặc định mirror preview = mirror output. Test ảnh có chữ/QR ở cả camera trước và sau.

## 20. iOS chụp ảnh: AVCapturePhotoOutput và delegate lifetime

Mỗi `capturePhoto(with:delegate:)` cần `AVCapturePhotoSettings` phù hợp; delegate xử lý kết quả và cần được giữ đủ lâu để nhận callbacks. `AVCapturePhoto.fileDataRepresentation()` tạo dữ liệu ảnh/metadata theo output config; sau đó app import lưu vào private durable file và gắn với draft theo đúng account.

~~~swift
import AVFoundation
import Foundation

final class PhotoRequestHandler: NSObject,
    AVCapturePhotoCaptureDelegate {

    let captureId: String
    let onPhoto: (String, Result<Data, Error>) -> Void

    init(
        captureId: String,
        onPhoto: @escaping (
            String, Result<Data, Error>
        ) -> Void
    ) {
        self.captureId = captureId
        self.onPhoto = onPhoto
    }

    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishProcessingPhoto photo: AVCapturePhoto,
        error: Error?
    ) {
        if let error {
            onPhoto(captureId, .failure(error))
            return
        }

        guard let data = photo.fileDataRepresentation()
        else {
            onPhoto(
                captureId,
                .failure(
                    NSError(
                        domain: "FieldNotesCamera",
                        code: 1
                    )
                )
            )
            return
        }

        onPhoto(captureId, .success(data))
    }
}
~~~

**Sườn này chưa xử lý đầy đủ RAW/Live Photo/bracketed capture** (một capture request có thể phát nhiều kết quả). Trong production:

- Lưu một **strong reference** tới handler theo captureId trong owner trước khi gọi `capturePhoto`.
- Chỉ bỏ handler khi `didFinishCaptureFor`/terminal completion phù hợp báo toàn bộ request kết thúc, không thả ngay sau callback xử lý ảnh đầu tiên.
- Kiểm captureId, accountId/draftId/sessionEpoch, quyền ứng dụng, lifecycle ở thời điểm kết quả đến; **callback về muộn không tự động được gắn vào draft đang mở**.
- Dùng file/stream/bounded encoding và kiểm memory vì `Data` ảnh độ phân giải lớn có thể gây memory pressure. Chỉ lưu `fileDataRepresentation()` sau khi xem xét EXIF/metadata/policy.
- Kết quả saved file phải được verify rồi commit metadata/outbox vào persistent store; không đồng nhất `AVCapturePhoto` callback với server ack.

### 20.1. Không dùng UIImage để vô tình làm mất metadata khi cần

Chuyển `AVCapturePhoto` qua `UIImage` rồi encode lại có thể làm thay đổi format/metadata, loại RAW/depth/live-photo attachments hoặc làm mất orientation theo một đường không được kiểm soát. Nếu cần giữ ảnh gốc có orientation/provenance, sử dụng `fileDataRepresentation` và parser/encoder thích hợp. Nếu chủ đích xóa GPS/EXIF nhạy cảm, làm có kiểm chứng và cập nhật data inventory/quality requirements.

### 20.2. Lưu vào Photos chỉ khi user muốn

Xuất sang Photos bằng PhotoKit là **feature riêng**. Đừng tự xin full photo library read authorization trong lúc user chỉ muốn đính ảnh vào phiếu app. Khi xuất, chọn add-only hoặc read/write scope phù hợp API và chính sách, cấu hình usage description chính xác. Tài liệu: [Apple — Saving captured photos](https://developer.apple.com/documentation/avfoundation/saving-captured-photos).

## 21. iOS: interruption, runtime errors và scene lifecycle

Một phiên camera có thể bị ngắt bởi:

- App chuyển background hoặc device lock.
- Camera dùng bởi app khác/capture session khác.
- iPad multi-window (Slide Over/Split View) hoặc cấu hình không cho camera.
- System pressure/thermal duress.
- Camera disconnect/hardware switch.
- AVFoundation runtime error.
- User revoke permission hoặc policy thay đổi.

Các notification quan trọng:

~~~swift
import AVFoundation
import Foundation

func observeCameraSession(
    _ session: AVCaptureSession,
    notificationCenter: NotificationCenter = .default,
    onInterrupt: @escaping (Notification) -> Void,
    onResume: @escaping () -> Void,
    onRuntimeError: @escaping (Notification) -> Void
) -> [NSObjectProtocol] {
    let interrupted = notificationCenter.addObserver(
        forName: AVCaptureSession.wasInterruptedNotification,
        object: session,
        queue: .main,
        using: onInterrupt
    )

    let ended = notificationCenter.addObserver(
        forName: AVCaptureSession.interruptionEndedNotification,
        object: session,
        queue: .main
    ) { _ in onResume() }

    let failed = notificationCenter.addObserver(
        forName: AVCaptureSession.runtimeErrorNotification,
        object: session,
        queue: .main,
        using: onRuntimeError
    )

    return [interrupted, ended, failed]
}
~~~

Giữ observer tokens trong camera owner; **xóa chúng khi owner kết thúc** qua `removeObserver`. Trong callbacks, update UI state trên main và chuyển mọi thay đổi session sang **serial session queue**. Không start/stop/reconfigure trực tiếp từ notification callback rồi gây race. Với runtime error, đọc `AVCaptureSessionErrorKey`/error category để quyết định có retry hay không; không phải mọi lỗi đều recoverable.

### 21.1. Không tự resume vì interruption vừa kết thúc

`interruptionEndedNotification` chỉ báo điều kiện ngắt có thể đã hết. Vẫn phải kiểm:

- User còn đang ở camera route?
- Scene còn active? Auth/camera permission còn hiệu lực?
- Account/draft/captureId ban đầu còn hợp lệ?
- Session chưa được user explicit stop?
- Device/camera selection còn hỗ trợ?

Nếu user đã rời camera sang màn hình khác, **không tự mở preview trở lại chỉ vì OS trả camera**. Khi permission bị thu hồi, đưa state `NEEDS_PERMISSION/RESTRICTED` chứ không retry vô hạn.

### 21.2. Thermal và system pressure

Cùng một camera session có thể bị gián đoạn vì quá nhiệt, system pressure hoặc thiếu tài nguyên camera trên iPad. UX cần hiển thị thông báo có thể hiểu và fallback, đồng thời giảm cấu hình phù hợp sau khi điều kiện ổn định; không loop mở/đóng camera với tốc độ cao khiến thiết bị càng nóng.

## 22. So sánh vòng đời camera trên Android và iOS

| Đặc điểm | Android CameraX | iOS AVFoundation |
| --- | --- | --- |
| Quyền | `CAMERA` Manifest + runtime request | `NSCameraUsageDescription` + video authorization |
| Phiên | CameraX use cases + camera provider | `AVCaptureSession` + inputs/outputs |
| Vòng đời | `bindToLifecycle` giúp tự quản | App quản lý `startRunning/stopRunning` |
| Chặn UI | Provider async/callback, tránh heavy main work | `startRunning` synchronous, chạy serial queue |
| Preview | `Preview` + `PreviewView` | `AVCaptureVideoPreviewLayer` |
| Photo | `ImageCapture` | `AVCapturePhotoOutput` |
| Analysis | `ImageAnalysis` + `ImageProxy` | `AVCaptureVideoDataOutput`/Vision |
| Rotate | `targetRotation`, `rotationDegrees`, EXIF | RotationCoordinator/connection, EXIF |
| Front mirror | Preview/capture transforms theo config | `AVCaptureConnection.isVideoMirrored` khi supported |
| Interruption | Camera state/lifecycle, camera-in-use errors | `wasInterrupted`, `runtimeError` notifications |
| Background | Không giả định sensor camera được phép chạy liên tục | Camera background bị hạn chế theo OS |
| Logout/account | Domain session/generation guard riêng | Domain session/generation guard riêng |
| Test | Instrumentation + device matrix | XCTest/UI test + physical device |

**Đừng dùng chung một bool `cameraReady` qua hai nền tảng** mà bỏ trạng thái khác nhau: thiết bị thiếu camera, OS permission, session configuration, preview rendering và media file commit đều cần xác minh riêng.

## 23. Kiến trúc CameraOwner: một phiên và một tuyến điều phối

~~~mermaid
flowchart TD
    UI["Camera Screen: Compose / SwiftUI"] --> ACTION["Open, shutter, switch, close"]
    ACTION --> OWNER["CameraOwner: permission, lifecycle, generation"]
    OWNER --> NATIVE["CameraX / AVFoundation adapter"]
    NATIVE --> PREVIEW["Preview with rotation + crop"]
    NATIVE --> CALLBACK["Captured image callback + captureId"]
    CALLBACK --> GUARD{"Account, draft, generation still valid?"}
    GUARD -->|"No"| CLEAN["Safe cleanup / account-scoped recovery"]
    GUARD -->|"Yes"| VERIFY["Verify file, size, type, orientation"]
    VERIFY --> STORE["Durable private file + attachment metadata"]
    STORE --> OUTBOX["Account-scoped outbox"]
    OUTBOX --> API["Backend authorizes upload"]
~~~

Domain owner cần lưu context:

~~~text
CameraSessionContext {
    sessionId: "CAM-41"
    generation: 41
    accountId: "test-A"
    draftId: "F-204"
    lensFacing: "back"
    state: "RUNNING"
    permissionEpoch: 12
}
CaptureContext {
    captureId: "CAP-75"
    cameraSessionId: "CAM-41"
    accountId: "test-A"
    draftId: "F-204"
}
~~~

Đây là **domain state**, không phải field có sẵn của Android CameraX/Apple AVFoundation. Mọi callback capture phải khớp các ID đã ghi trước khi sửa repository/UI. **Quyền hệ điều hành cấp camera không thay quyền backend để ghi F-204.**

### 23.1. Camera lifecycle và file lifecycle là hai công việc riêng

Camera có thể dừng sau khi tạo ảnh mà **không làm mất** attachment đã commit. Việc import file và upload outbox có thể tiếp tục khi phù hợp, nhưng không cần giữ camera mở cho tới lúc mạng online. Ngược lại, hủy camera screen không tự xóa draft/outbox đã cam kết.

Khi process death, `RUNNING` không thể restore như trạng thái camera còn mở. Chỉ restore dữ liệu bền vững và trạng thái nghiệp vụ rồi kiểm quyền/thiết bị/scene khi user mở camera lần sau.

### 23.2. Một owner cho nhiều cửa sổ hoặc tabs

Nếu hai camera screens cùng cố mở sensor, cần một **camera coordinator** hoặc policy “một chủ sở hữu tại một thời điểm”. Không tự tạo một session per-tab rồi mong camera resource chia sẻ tự động. Khi đổi owner, generation tăng, camera cũ dừng, callbacks cũ được bỏ hoặc xử lý theo account recovery.

## 24. Lưu ảnh ngoại tuyến: file và database không chung transaction

~~~text
1. User captures image with captureId X.
2. Camera writes staging file or returns encoded bytes.
3. Validate X/session/account/draft still valid.
4. Parse image dimensions, type, EXIF/orientation and size.
5. Remove metadata not needed by approved purpose.
6. Copy/move into durable app-private storage, verify.
7. Commit attachment metadata + outbox operation in DB.
8. Show "Đã lưu trên máy", not "Đã upload".
9. Authorized worker uploads under original account.
10. Server ACK is matched to operation/revision.
11. Clean staging/cache according to retention policy.
~~~

**Filesystem và Room/Core Data không có một transaction chung.** Nếu file copy xong mà DB chưa commit, file có thể thành **orphan**; nếu DB commit trước khi file copy xong, record có thể trỏ vào tệp chưa tồn tại. Sử dụng staging, checksum/size validation, atomic rename theo đảm bảo filesystem khi phù hợp, commit DB theo thứ tự và **reconciliation sau crash**. Không xóa ảnh duy nhất còn lại trước khi bản đích đã xác minh.

### 24.1. Ảnh có metadata riêng tư

EXIF có thể chứa GPS, thời gian, thông tin thiết bị; ảnh chọn qua thư viện cũng có thể mang metadata từ thiết bị khác. Chỉ giữ trường cần thiết và có chính sách đúng. **Không tự khẳng định không có GPS EXIF chỉ vì app không xin quyền vị trí.** Backend cũng phải validate account/tenant, content type và hạn chế media.

### 24.2. Thumbnail phải cùng orientation policy

Thumbnail có thể nhìn sai chiều dù ảnh gốc đúng do encoder bỏ EXIF. Chọn một chính sách: hoặc bake pixels upright và chuẩn hóa EXIF, hoặc giữ EXIF và bảo đảm mọi consumer tôn trọng. Test thumbnail, export, upload và viewer khác nhau. Khi account A logout, cache/thumbnails A không được hiển thị ở B.

### 24.3. Chụp xong mà mất dung lượng

Nếu không thể lưu durable file hoặc metadata, giữ draft nguyên vẹn, báo `ATTACHMENT_FAILED` và cho user thử lại. Không tạo attachment rỗng hoặc mark SYNCED. `cacheDir`/temporary folder chỉ là staging, không phải bản sao đảm bảo tồn tại lâu dài cho offline outbox.

## 25. Hiệu năng: camera là pipeline nặng

| Chi phí | Dấu hiệu | Biện pháp |
| --- | --- | --- |
| Camera startup chậm | Preview đen lâu | Loading state, request in context |
| Rebind khi UI recomposes | Flicker, chiếm CPU | Owner ổn định, bind đúng lifecycle |
| Chụp ảnh độ phân giải lớn | OOM/đơ | Bounded decode, file-based processing |
| ImageAnalysis nặng | Preview đứng | Close ImageProxy, throttling, latest-frame strategy |
| Nhiều use cases đồng thời | Bind failed/latency | Chỉ tổ hợp cần thiết, thiết bị hỗ trợ |
| Xoay pixel cho mỗi frame | CPU/GPU cao | Metadata/transform khi pipeline cho phép |
| Camera không dừng khi rời route | Nóng máy/pin | Route-specific owner và unbind |
| Ghi EXIF/re-encode nhiều lần | Sai orientation/chất lượng | Một pipeline chuẩn |
| Loop retry camera busy | Resource thrash | Retry có giới hạn |

Đo **time-to-first-preview**, shutter-to-file latency, memory/thermal và độ trễ frame analysis trên thiết bị đại diện. Android provider callbacks có thể về main executor nhưng **không xử lý ảnh lớn/ghi DB/HTTP** trên main. iOS `startRunning` phải ở serial session queue.

## 26. Ma trận kiểm thử quyền, hướng xoay và lifecycle

| Case | Android | iOS | Kỳ vọng |
| --- | --- | --- | --- |
| Chưa cấp quyền | RequestPermission khi user bấm | `requestAccess` khi user bấm | Không xin quyền ở splash |
| Denied/restricted | Không bind | Không start session | Fallback, draft còn |
| Quyền bị thu hồi | Recheck khi resume | Check authorization lại | Không dùng status cũ |
| Không camera sau | hasCamera/selector | `AVCaptureDevice.default` trả nil | Unavailable/fallback |
| Camera bận | CameraX error/state | Session interruption | Retry giới hạn |
| Portrait/landscape/reverse | targetRotation/EXIF | RotationCoordinator/connection | Ảnh và preview đúng |
| Khóa UI portrait, xoay máy thật | Orientation listener | Physical orientation coordinator | Capture theo policy |
| Camera trước | Preview/output mirroring | isVideoMirrored | Không ngược chữ/QR |
| Preview crop | PreviewView transform | resizeAspectFill | Overlay QR đúng vị trí |
| JPEG reader bỏ EXIF | File metadata inspection | FileDataRepresentation | Viewer nhất quán |
| Rời camera tab nhưng Activity còn | Unbind route owner | Scene-specific stop | Không giữ sensor ngầm |
| Process/activity recreate | Lifecycle rebind | Scene/reconnect | Không double session |
| Rapid open-close-open | Future/owner generation | Serial queue/owner generation | Không zombie callbacks |
| Background/camera interruption | Lifecycle/error state | Interrupted notification | Cleanup/fallback |
| App quá nóng | Runtime error | System pressure | Không retry liên tục |
| Logout A/login B trong capture | CaptureId guard | Photo delegate guard | Không gắn A file vào B |
| Ảnh đã chụp, file save fail | Temp/private file recovery | File import recovery | Không báo đã lưu |
| Offline nhiều giờ | Durable file + Room outbox | App-private + Core Data | Pending hợp lệ |
| Video không có mic grant | Audio recording disabled | Audio permission denied | Không thu âm |
| QA trên thiết bị không camera | Simulator/emulator | iOS simulator | Không đòi sensor thật để unit test |

### 26.1. Test orientation phải kiểm file, không chỉ property

Với một tấm ảnh giả có chữ và mũi tên (không PII), chụp ở những góc được hỗ trợ. Đọc **raw pixel dimensions + EXIF**, rồi hiển thị trong viewer tôn trọng EXIF, tạo thumbnail, upload và xem lại. Xác nhận không bị xoay hai lần. Kiểm cả front mirror và overlay QR ở các góc khung, không chỉ đối tượng nằm giữa.

## 27. Android unit tests và callback race

Tách state từ native API để test pure logic:

~~~kotlin
sealed interface CameraEntry {
    data object NeedsPermission : CameraEntry
    data object Configuring : CameraEntry
    data object Unavailable : CameraEntry
}

fun decideEntry(
    hasCamera: Boolean,
    granted: Boolean
): CameraEntry = when {
    !hasCamera -> CameraEntry.Unavailable
    !granted -> CameraEntry.NeedsPermission
    else -> CameraEntry.Configuring
}
~~~

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class CameraEntryTest {
    @Test
    fun deniedDoesNotOpenCamera() {
        assertEquals(
            CameraEntry.NeedsPermission,
            decideEntry(hasCamera = true, granted = false)
        )
    }

    @Test
    fun absentHardwareDoesNotRequestPermission() {
        assertEquals(
            CameraEntry.Unavailable,
            decideEntry(hasCamera = false, granted = true)
        )
    }
}
~~~

Đây là **unit test của quyết định**, không chứng minh hardware hay permissions system. Device tests phải kiểm manifest, preview, file/EXIF, permission revoke, foreground/background và `ImageProxy.close()`.

### 27.1. Kiểm callback ảnh cũ

~~~text
Capture CAP-A for account A/F-204 is pending.
Logout A; move to account B/editor F-300.
Inject success callback CAP-A.
Expect:
    B/F-300 has no A attachment.
    CAP-A remains account-scoped or is cleaned by A policy.
    Outbox has no operation that sends CAP-A with B token.
~~~

Chỉ assert “app không crash” là chưa đủ; phải kiểm DB/outbox.

## 28. iOS unit tests và notification injection

Có thể abstract permission check/session owner để test mà không cần camera thật:

~~~swift
enum CameraAuthorizationState: Equatable {
    case notDetermined
    case authorized
    case denied
    case restricted
}

enum CameraAction: Equatable {
    case requestPermission
    case configure
    case offerAlternative
}

func nextAction(
    _ state: CameraAuthorizationState
) -> CameraAction {
    switch state {
    case .notDetermined: return .requestPermission
    case .authorized: return .configure
    case .denied, .restricted: return .offerAlternative
    }
}
~~~

~~~swift
import XCTest

final class CameraDecisionTests: XCTestCase {
    func testDeniedUsesFallback() {
        XCTAssertEqual(
            nextAction(.denied),
            .offerAlternative
        )
    }

    func testAuthorizedConfigures() {
        XCTAssertEqual(
            nextAction(.authorized),
            .configure
        )
    }
}
~~~

Thêm tests bằng fake NotificationCenter/session adapter để chứng minh:

- `wasInterrupted` đưa UI vào `INTERRUPTED`, không để shutter hoạt động giả.
- `interruptionEnded` không tự resume nếu owner đã đóng.
- `runtimeError` không loop retry vĩnh viễn.
- Photo delegate được giữ đủ lâu, kết quả ảnh nhiều exposures không gây duplicated attachments.
- Swift strict-concurrency/Sendable/actor isolation được giữ đúng theo toolchain đang dùng.

Simulator không thay device tests về camera hardware và actual rotation.

## 29. Case Study: FieldNotes chụp ảnh F-204 khi offline

### 29.1. Giả định

~~~text
Account: test-A
Draft: F-204
Network: offline
Camera: back if available; optional feature
User action: "Chụp ảnh vết nứt"
Capture: JPEG/HEIF, orientation verified
Storage: private durable attachment + pending outbox
Session: foreground camera route only
Microphone: not required
Fallback: picker photo or typed note
~~~

### 29.2. Dòng thời gian và kết quả đúng

| Mốc | Điều kiện | Kết quả |
| --- | --- | --- |
| Mở editor | Chưa bấm Camera | Không gọi camera sensor |
| Bấm Chụp | Quyền chưa được hỏi | Rationale/prompt đúng ngữ cảnh |
| User grant | Screen còn active | Configure một session |
| Xoay thân máy khi UI khóa portrait | Rotation thay đổi | Preview và capture target theo chính sách |
| Bấm shutter | Session đang RUNNING | Cấp `captureId` và snapshot owner |
| File được lưu | Có EXIF orientation | Validate trước khi gắn DB |
| Rời camera route | Activity/scene có thể vẫn chạy | Camera unbind/stop |
| File import thành công | Offline | Lưu file durable + outbox A |
| Logout A, login B | A chưa upload | Không upload ảnh A bằng token B |
| Mạng trở lại | A có auth hợp lệ | Upload operation đúng account và nhận ACK |

### 29.3. Nếu ảnh trông bị xoay 90°

JPEG có raw pixel size 4032×3024 và EXIF yêu cầu xoay 90°. Nếu thumbnail bỏ EXIF, sẽ trông ngang; nếu app xoay pixel rồi vẫn giữ metadata orientation 90°, viewer có thể xoay hai lần. Chọn **bake rotation vào pixels và metadata upright**, hoặc **giữ pixels+EXIF và bắt mọi consumer hiểu EXIF**. Kiểm thumbnail/backend và external viewer.

### 29.4. Nếu camera bị ngắt ngay sau shutter

- Chưa có output hợp lệ: state INTERRUPTED, không tạo attachment rỗng.
- File đã đủ nhưng callback muộn: validate captureId/account/session, import theo policy nếu còn hợp lệ.
- Camera busy/thermal: có thông báo và retry có giới hạn.
- Trên iOS không gọi `startRunning()` ở main hoặc giữa begin/commit configuration.
- Trên Android không gọi `unbindAll()` từ callback không sở hữu các use cases khác.

### 29.5. Acceptance criteria

| ID | Tiêu chí |
| --- | --- |
| AC-01 | Chưa bấm Chụp không xin quyền camera |
| AC-02 | Deny/restricted vẫn lưu được phiếu và dùng fallback |
| AC-03 | Thiết bị thiếu camera không crash |
| AC-04 | Một owner không mở trùng sessions khi UI rebuild |
| AC-05 | Rotation 0/90/180/270 đúng theo hỗ trợ |
| AC-06 | Preview và file chụp nhất quán về hướng/crop |
| AC-07 | Camera trước không làm ngược chữ/QR ngoài policy |
| AC-08 | Android ImageProxy không leak |
| AC-09 | iOS photo delegate và serial session queue đúng |
| AC-10 | Background/interrupt dừng camera đúng UX |
| AC-11 | Logout A không gắn file vào B |
| AC-12 | File/outbox vẫn có sau offline process restart |
| AC-13 | EXIF/metadata privacy được kiểm |
| AC-14 | Không tự xin mic/photos library full access |
| AC-15 | Camera error không làm mất draft |

## 30. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Hướng sửa |
| --- | --- | --- |
| Xin quyền camera/mic ngay khi mở app | Không rõ mục đích, user từ chối | Request in context khi có hành động |
| Chọn ảnh mà xin đọc toàn thư viện | Thu quá mức, tăng rủi ro privacy | Photo Picker/PhotosPicker |
| Ghi `cameraGranted=true` vào preferences và tin mãi | Lỗi khi user revoke quyền | Recheck current OS authorization |
| Coi permission granted nghĩa camera chắc chắn mở | Crash khi camera bận/không có | Availability + error states |
| Coi quyền camera là quyền ghi F-204 | Cross-account leak | Server authorization + session epoch |
| Tạo camera session trong Compose/SwiftUI body | Nhiều sessions khi render | Stable owner + lifecycle |
| Bind CameraX vào Activity chung dù tab đã rời | Giữ camera chạy ngầm | Route-specific owner/unbind |
| Gọi `unbindAll()` từ feature nhỏ | Ngắt camera của feature khác | Unbind chính xác các use cases sở hữu |
| Không kiểm callback provider Future đến muộn | Zombie session sau navigation | Generation/lifecycle validation |
| Android bỏ quên `ImageProxy.close()` | Hết buffer, preview đứng | Close ở sync finally/async completion |
| Đóng frame trước khi ML async dùng xong | Access disposed buffer/race | Close ở terminal callback của ML |
| Đọc file JPEG nhưng bỏ EXIF | Ảnh hiển thị ngang | Respect metadata hoặc normalize pixels |
| Xoay pixels rồi giữ EXIF rotation cũ | Double-rotation | Chỉ một rotation normalization policy |
| Dùng display rotation thay orientation thật trong app khóa portrait | File chụp sai chiều | Theo physical rotation khi yêu cầu |
| Không test reverse portrait hoặc front mirroring | Ảnh/QR/text ngược | Device matrix và output verification |
| Map detection x/y chỉ bằng tỉ lệ width/height | Overlay lệch vì crop/mirror | CoordinateTransform/matrix chuẩn |
| Preview đúng nên giả định file cũng đúng | Sai orientation trong ảnh export | Test encoded file + EXIF |
| iOS gọi `startRunning()` trên main | UI freeze | Serial sessionQueue |
| iOS gọi start giữa begin/commit | Race/configuration exception | Queue serial, commit trước start |
| Không giữ photo capture delegate | Không nhận đủ callbacks | Retain tới didFinishCapture |
| Coi callback ảnh đầu là capture đã hoàn tất | Mất RAW/Live/bracketed outputs | Terminal capture completion |
| Đổi hướng preview/capture bằng cùng một góc bất kể API | Ảnh/preview không đồng nhất | RotationCoordinator angles riêng |
| Không kiểm `isVideoRotationAngleSupported` | Exception góc không hợp lệ | Validate trước gán connection |
| Không xử lý AVCaptureSession interruption | Shutter giả hoạt động, UI đen | Observe runtime/interruptions |
| Interruption ended thì auto-open dù user đã rời | Camera chạy ngoài ý muốn | Revalidate owner/scene/auth |
| Không dọn session observers | Memory/leak và callback trùng | Remove tokens/delegates on cleanup |
| Chụp file ở cache rồi dùng làm pending attachment lâu dài | OS có thể dọn, offline mất ảnh | Move durable + DB/outbox commit |
| Ghi DB metadata trước khi file thật tồn tại | Orphan record, upload fail | Staging + validation + reconciliation |
| Upload ảnh thẳng trong callback camera | Lỗi mạng chặn UX, owner race | Local-first outbox |
| Không gắn captureId/accountId vào callback | File A vào phiếu B | Immutable request context |
| Không kiểm EXIF GPS và thumbnail | Lộ vị trí/metadata | Data inventory + verified transformations |
| Dùng emulator/simulator để kết luận mọi camera hardware đúng | Không phát hiện device-specific bug | Device test đại diện |
| Thêm quyền mic dù chỉ chụp ảnh | Quyền dư/phát hành khó | Remove unused permission |
| Không đo startup/shutter latency hoặc thermal | Thiết bị đơ khi chụp | Profile/budget/device matrix |

## 31. Bài tập thực hành

**Bài A — Chọn API.** App chỉ muốn cho user đính kèm một ảnh từ thư viện và lưu phiếu offline. Có nên mở CameraX/AVFoundation và yêu cầu camera permission không? Hãy đề xuất Android/iOS API hẹp hơn và cách duy trì URI/file cho outbox.

**Bài B — Phân biệt quyền.** Người dùng đã cấp camera nhưng thiết bị không có camera sau; backend cũng từ chối ghi vào F-204. Hãy chỉ ra ba nguyên nhân khác nhau và UI cần làm gì.

**Bài C — Android permission.** Viết luồng `IDLE → NEEDS_PERMISSION → CONFIGURING` khi user bấm shutter lần đầu. Nếu user bấm Back trong lúc OS prompt hiển thị, callback grant về sau có được tự mở camera không? Vì sao?

**Bài D — CameraX lifecycle.** Một Activity có tab Camera và tab Báo cáo. Use cases bind vào Activity; người dùng chuyển sang tab Báo cáo nhưng Activity vẫn RESUMED. Sensor có tự giải phóng không? Hãy thiết kế owner/unbind phù hợp.

**Bài E — Camera provider Future.** `getInstance()` mất thời gian. User rời screen trước khi Future hoàn tất. Viết guard cần kiểm trước `bindToLifecycle`.

**Bài F — EXIF 90°.** File JPEG raw pixels 4032×3024, EXIF biểu thị xoay 90°. Thư viện A tôn trọng EXIF, thư viện B không. Vì sao hai nơi hiển thị khác nhau? Hãy nêu hai chiến lược normalization hợp lệ.

**Bài G — Camera trước.** Front preview được mirror nhưng QR detector trả bbox không mirror. Hãy mô tả phép biến đổi cần làm trước khi vẽ overlay; vì sao rotate 180° không thay được mirror?

**Bài H — Aspect fill crop.** Input frame 4:3 trên view 16:9 dùng centerCrop. Tọa độ nhận diện QR được nhân tỷ lệ x/y đơn giản. Vì sao bbox sai? Nêu API hoặc ma trận cần áp.

**Bài I — ImageAnalysis.** ML Kit nhận image bất đồng bộ; analyzer đóng `ImageProxy` trong `finally` ngay sau khi khởi chạy Task. Điều gì có thể xảy ra? Sửa ownership khi success/error/cancel.

**Bài J — Android front/back.** User bấm chuyển lens 3 lần liên tiếp khi các bind callbacks đang chờ. Thiết kế session generation để chỉ lần chuyển lens mới nhất trở thành owner.

**Bài K — iOS permission.** Khi nào `NSCameraUsageDescription` cần có? Quyền microphone khác gì? User từ chối camera trong Settings thì `AVCaptureDevice.requestAccess` có thể được gọi lại để ép OS dialog không?

**Bài L — iOS serial queue.** Developer gọi `startRunning()` trong `SwiftUI.updateUIView` trên main, đồng thời một Task gọi `beginConfiguration()` trên queue khác. Nêu hai lỗi và cách sửa.

**Bài M — RotationCoordinator.** Hai properties `videoRotationAngleForHorizonLevelPreview` và `videoRotationAngleForHorizonLevelCapture` có thể được dùng thế nào? Tại sao cần `isVideoRotationAngleSupported`, và cần lắng nghe thay đổi góc ở đâu?

**Bài N — Photo delegate.** App tạo `PhotoRequestHandler` dạng local variable rồi bỏ tham chiếu ngay sau `capturePhoto`. Với RAW+processed hoặc burst/bracketing, phải bảo toàn delegate và completion thế nào?

**Bài O — iOS interruption.** User đang chụp thì app bị đưa background; sau đó `interruptionEndedNotification` đến khi user đã chuyển sang màn Báo cáo. Có nên auto resume camera không? Điều kiện nào phải kiểm?

**Bài P — Offline file transaction.** File staging đã copy xong nhưng process bị kill trước khi Room/Core Data commit metadata. Hãy nêu cách phát hiện orphan và tránh mất ảnh duy nhất.

**Bài Q — Đổi tài khoản.** A/F-204 capture thành công, A logout trước khi callback đến, B login. Làm thế nào xử lý callback để không gắn ảnh vào B và không làm mất bản nháp A nếu policy còn giữ?

**Bài R — Ma trận thiết bị.** Hãy chọn ít nhất 12 ca test bao trùm camera permission, không có camera, front/back, display rotation/physical rotation, EXIF, preview crop, background, thermal, process death và file commit failure.

**Bài S — Video mở rộng.** Feature quay video có audio phải bổ sung những quyền, tài nguyên, file finalization state và thiết kế background nào so với ảnh tĩnh?

**Bài T — Năng lượng và riêng tư.** App chỉ cần ảnh bằng chứng theo thao tác user nhưng vẫn giữ camera preview chạy ở tab khác và gửi mọi frame cho SDK analytics. Đề xuất cách giảm sensor ownership, network/data collection và kiểm chứng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Chọn Android Photo Picker và iOS PhotosPicker. Import file đã chọn vào app-private durable location/URI grant có hỗ trợ, gắn outbox đúng account; không cần camera session.
- **B:** OS grant là quyền, camera sau không tồn tại là availability, backend từ chối là authorization. Fallback và giải thích riêng, không tạo ảnh giả.
- **C:** OS callback cần kiểm screen/route still active, account, request generation; nếu user đã rời, không tự mở camera.
- **D:** Activity còn active nên CameraX vẫn có thể giữ camera. Bind vào owner của route hoặc unbind đúng use cases khi tab Camera rời.
- **E:** Check lifecycle, sessionGeneration, permission current và account/draft owner trước bind; không bind Future cũ.
- **F:** Viewer A áp EXIF, B chỉ đọc raw pixel. Giữ EXIF nhất quán ở mọi consumer hoặc bake pixel upright và chuẩn hóa metadata.
- **G:** Mirror là phản xạ ngang qua trục view (sau khi cân nhắc rotation/crop), không phải phép xoay; phải dùng transform tổng hợp.
- **H:** Center-crop tạo offset và scale khác theo trục; dùng CameraX output transform/coordinate matrix hoặc equivalent đã test.
- **I:** ImageProxy có thể bị đóng khi ML còn đọc. Chuyển close sang terminal completion, bảo đảm ở cả error/cancel/timeout.
- **J:** Giữ generation number; callback của requests cũ không bind; unbind owned use cases trước hoặc sau theo camera coordinator.
- **K:** Info.plist key trước khi truy cập camera; mic riêng khi ghi audio. Khi denied, hướng Settings và fallback, không spam prompt.
- **L:** startRunning chặn main và có thể race với configuration. Serialize cả config/start/stop trên session queue, commit trước start, UI chỉ nhận state.
- **M:** Preview/capture dùng góc riêng, validate supported angle trước set; giữ coordinator và observe changes theo lifecycle/API.
- **N:** Delegate giữ mạnh tới didFinishCaptureFor hoặc terminal request, nhiều outputs/exposures có thể gọi didFinishProcessing nhiều lần; không commit trùng.
- **O:** Không auto resume khi owner inactive. Recheck scene, user intent, auth permission, session epoch, hardware.
- **P:** Staging/rename/verify rồi DB commit, reconciliation orphan sau crash, không xóa nguồn trước khi xác nhận.
- **Q:** Callback gắn captureId/account A; nếu context không hợp lệ cho B thì không cập nhật B; giữ/dọn theo A policy.
- **R:** Ma trận phải kiểm ảnh lưu thật cùng EXIF và bbox overlay, không chỉ property đã set hoặc simulator snapshot.
- **S:** Mic permission, audio input/recording state, file finalize, interruption, size/retention/metadata và audio fallback riêng.
- **T:** Camera chỉ mở ở route/feature cần, không upload frames cho analytics, kiểm merged manifest/SDK network traces và energy.

</details>

## 32. Checklist trước khi phát hành

**Mục đích và quyền**

- [ ] Camera là capability thực sự cần; Photo Picker/PhotosPicker không bị thay bằng quyền rộng.
- [ ] Runtime permission/AVCaptureDevice authorization chỉ được xin trong ngữ cảnh.
- [ ] Có rationale/purpose string đúng hành động người dùng.
- [ ] Denied/restricted/revoked có fallback, giữ draft còn sử dụng được.
- [ ] Thiết bị thiếu camera trước/sau được xử lý; không fake output.
- [ ] Camera permission và backend authorization tách biệt.
- [ ] Không khai báo mic/Photos library quyền không dùng.

**Orientation và output**

- [ ] Đã phân biệt sensor orientation, display rotation, physical orientation và targetRotation.
- [ ] Android ImageCapture và ImageAnalysis cập nhật target khi cần.
- [ ] iOS preview/capture connection có rotation values đúng và guard supported.
- [ ] EXIF được tôn trọng một lần hoặc pixel được normalize có kiểm chứng.
- [ ] Preview crop/scale/mirror chuyển bbox và touch coordinates đúng.
- [ ] Front camera mirrored preview/output được định nghĩa, test với chữ/QR.
- [ ] Thumbnail, export, upload và external viewer đều hiển thị ảnh đúng chiều.
- [ ] Ảnh chụp ngoài portrait vẫn đúng trên thiết bị/OS hỗ trợ.

**Session và vòng đời**

- [ ] Một camera owner per active feature/scene, không bind trong UI render.
- [ ] CameraX use cases bind vào đúng LifecycleOwner và unbind khi route rời.
- [ ] Không dùng unbindAll bừa bãi; chỉ gỡ resource thuộc owner.
- [ ] Android ImageProxy được đóng đúng lúc ở success/error/async task.
- [ ] iOS startRunning/stopRunning/configure được serialize ngoài main queue.
- [ ] iOS observers/interruption/runtime errors được xử lý và cleanup.
- [ ] Runtime permission được kiểm khi resume từ Settings.
- [ ] Rapid open-close-open, tab switch, background và multi-window có tests.
- [ ] Camera resource không chạy sau logout/route inactive ngoài policy.

**Ảnh, dữ liệu và riêng tư**

- [ ] CaptureId, accountId, draftId và generation được gắn tại lúc shutter.
- [ ] Callback cũ không ghi vào phiếu của tài khoản mới.
- [ ] File được verify loại nội dung, size, orientation, metadata.
- [ ] App-private durable file/outbox không chỉ trỏ vào temp cache.
- [ ] Có reconciliation cho file/DB khi crash/disk full.
- [ ] Không log URI/token/EXIF/ảnh đầy đủ trái mục đích.
- [ ] Không đồng nhất “đã lưu trên máy” với “server đã nhận”.
- [ ] Background upload chạy theo auth của đúng account, không cần giữ camera mở.
- [ ] Retention/delete và SDK analytics/crash được kiểm toán.

**Kiểm thử**

- [ ] Unit tests state machine/permission/reducer đủ các nhánh.
- [ ] Device tests CameraX/AVFoundation quyền và phần cứng thực.
- [ ] Orientation 0/90/180/270, locked UI, front mirror, preview crop.
- [ ] File output, EXIF, thumbnails, QR overlay và upload verified.
- [ ] Lifecycle interruption và callbacks về muộn được giả lập.
- [ ] Test account switch + offline outbox với DB/file thật.
- [ ] Đo startup, shutter latency, memory, thermal trên thiết bị đại diện.

## 33. Tổng kết

- **Camera permission không phải camera availability, cũng không phải quyền ghi dữ liệu nghiệp vụ.** Cần kiểm cả phần cứng, trạng thái OS, user intent và account authorization.
- **Xin quyền đúng ngữ cảnh**, có fallback. Một feature tùy chọn không được phá hỏng form offline khi user từ chối camera.
- **CameraX** giúp quản lý tài nguyên qua `bindToLifecycle`, nhưng owner phải đúng camera route, không mặc định Activity chung là đủ.
- **AVFoundation** đòi session queue rõ; `startRunning()` có thể chặn và phải được serialize ngoài main với quá trình cấu hình.
- **Orientation gồm nhiều hệ quy chiếu**: hướng thân máy, display, sensor, preview transform, EXIF và mirroring. Preview đúng không tự bảo đảm file hoặc khung QR đúng.
- **CameraX `rotationDegrees` và iOS RotationCoordinator** là metadata/điều khiển cho các pipeline tương ứng, không phải lệnh “xoay thêm một lần” ở mọi nơi.
- **ImageProxy và photo capture delegate cần lifetime đúng** để tránh hết buffers, mất callbacks và lưu trùng kết quả.
- **Background/interruption là state được thiết kế**, không phải exception phải retry vô hạn. Chỉ resume khi owner/user intent/permission vẫn còn hợp lệ.
- **File image và DB/outbox không transaction chung**; cần staging, validation, durable commit, reconciliation.
- **Callbacks phải có captureId và account context bất biến** để tránh ảnh của account A đi sang B.
- **Kiểm thử trên file thật và thiết bị thật**, không chỉ unit test giá trị orientation hoặc simulator preview.

Một phiên camera được thiết kế tốt không chỉ mở được preview, mà còn **mở đúng lúc, chụp đúng hướng, lưu đúng chủ sở hữu và giải phóng đúng tài nguyên** khi người dùng đổi hướng, đổi màn hình hay mất kết nối.

## Tài liệu tham khảo chính thức

- Android Developers — [CameraX architecture](https://developer.android.com/media/camera/camerax/architecture).
- Android Developers — [CameraX configuration](https://developer.android.com/media/camera/camerax/configuration).
- Android Developers — [CameraX use case rotations](https://developer.android.com/media/camera/camerax/orientation-rotation).
- Android Developers — [CameraX image capture](https://developer.android.com/media/camera/camerax/take-photo).
- Android Developers — [CameraX image analysis](https://developer.android.com/media/camera/camerax/analyze).
- Android Developers — [CameraX preview](https://developer.android.com/media/camera/camerax/preview).
- Android Developers — [CameraX video capture](https://developer.android.com/media/camera/camerax/video-capture).
- Android Developers — [Request app permissions](https://developer.android.com/training/permissions/requesting).
- Android Developers — [Minimize permission requests](https://developer.android.com/privacy-and-security/minimize-permission-requests).
- Android Developers — [Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
- Android Developers — [FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider).
- Android Developers — [Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- Android Developers — [Offline-first app architecture](https://developer.android.com/topic/architecture/data-layer/offline-first).
- Apple Developer — [Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media).
- Apple Developer — [AVCaptureDevice](https://developer.apple.com/documentation/avfoundation/avcapturedevice).
- Apple Developer — [AVCaptureSession](https://developer.apple.com/documentation/avfoundation/avcapturesession).
- Apple Developer — [Setting up a capture session](https://developer.apple.com/documentation/avfoundation/setting-up-a-capture-session).
- Apple Developer — [AVCam: Building a camera app](https://developer.apple.com/documentation/avfoundation/avcam-building-a-camera-app).
- Apple Developer — [AVCaptureVideoPreviewLayer](https://developer.apple.com/documentation/avfoundation/avcapturevideopreviewlayer).
- Apple Developer — [AVCaptureDevice RotationCoordinator](https://developer.apple.com/documentation/avfoundation/avcapturedevice/rotationcoordinator).
- Apple Developer — [AVCaptureConnection.videoRotationAngle](https://developer.apple.com/documentation/avfoundation/avcaptureconnection/videorotationangle).
- Apple Developer — [AVCapturePhotoOutput](https://developer.apple.com/documentation/avfoundation/avcapturephotooutput).
- Apple Developer — [AVCapturePhotoCaptureDelegate](https://developer.apple.com/documentation/avfoundation/avcapturephotocapturedelegate).
- Apple Developer — [Tracking photo capture progress](https://developer.apple.com/documentation/avfoundation/tracking-photo-capture-progress).
- Apple Developer — [Saving captured photos](https://developer.apple.com/documentation/avfoundation/saving-captured-photos).
- Apple Developer — [AVCaptureSession interruptions](https://developer.apple.com/documentation/avfoundation/avcapturesession/isinterrupted).
- Apple Developer — [AVCaptureSession runtime errors](https://developer.apple.com/documentation/avfoundation/avcapturesession/runtimeerrornotification).
- Apple Developer — [PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
- Apple Developer — [XCTest](https://developer.apple.com/documentation/xctest).
- Apple Developer — [App privacy details](https://developer.apple.com/app-store/app-privacy-details/).
