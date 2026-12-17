# Tích hợp camera hoặc vị trí có xử lý đầy đủ trạng thái quyền

Quyền truy cập không phải một biến `true/false` được đọc một lần lúc mở ứng dụng. Người dùng có thể chưa trả lời, từ chối, chỉ cho dùng trong một khoảng thời gian, đổi quyền trong Settings hoặc bị giới hạn bởi chính sách thiết bị. Ngay cả khi được cấp quyền, camera vẫn có thể không tồn tại, đang bận hoặc bị gián đoạn. Một tính năng đáng tin cậy phải giữ nội dung người dùng đang làm và cung cấp đường tiếp tục trong tất cả những trường hợp đó.

Dự án này chọn **nhánh camera ảnh tĩnh** của đề “camera hoặc vị trí”. Người học xây FieldLog Photo: thêm một ảnh minh chứng vào ghi chú trên Android và iOS bằng SDK gốc, có kiểm tra quyền, giải thích, yêu cầu đúng ngữ cảnh, xử lý Settings return, vòng đời phiên camera và lưu ảnh an toàn. Phần cuối chỉ ra cách chuyển mô hình sang vị trí; không yêu cầu xây đồng thời hai capability.

Bài thuộc chương **Dự án thực hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Đề bài trực tiếp là **“Tích hợp camera hoặc vị trí có xử lý đầy đủ trạng thái quyền”**.

Tài khoản, ghi chú, ảnh, số lần test và trace trong bài là fixture tổng hợp. Code Kotlin/Swift là khung triển khai có chủ ý, chưa build hoặc chạy trên thiết bị trong repository. Không có fixture nghiệp vụ bổ sung và SPECIAL_NOTE rỗng. Không có kết quả PASS thực nghiệm nào được giả định.

## 1. Đề dự án và sản phẩm phải nộp

### 1.1. Luồng người dùng

Nhân viên mở ghi chú `NOTE-CAM-07` thuộc `ACCOUNT-A`, nhập mô tả rồi chọn **Thêm ảnh → Chụp ảnh**. Ứng dụng chỉ bắt đầu kiểm tra/yêu cầu camera khi có hành động này.

Nếu được phép và camera sẵn sàng, app mở preview, chụp một ảnh, cho xem lại và chỉ gắn ảnh khi người dùng chọn **Dùng ảnh này**. Nếu người dùng từ chối quyền, hủy giải thích, đóng camera hoặc không có camera phù hợp, ghi chú vẫn còn và có thể tiếp tục **không có ảnh**.

### 1.2. Dữ liệu ban đầu

| Field | Giá trị fixture |
| --- | --- |
| Account | ACCOUNT-A |
| Note | NOTE-CAM-07 |
| Title | Kiểm tra tủ điện phía đông |
| Body | Cần ảnh minh chứng phần vỏ bị nứt. |
| Local revision | 4 |
| Attachments | Rỗng |
| Upload | Ngoài phạm vi lab chính |

Ảnh test chụp một tờ giấy ghi `CAM-07`, không chụp người, tài liệu thật hoặc vị trí nhạy cảm. Một lần chụp có capture request ID; một ảnh được xác nhận có asset ID riêng. Không dùng filename hiển thị như khóa duy nhất.

### 1.3. Yêu cầu bắt buộc

1. Không yêu cầu camera ngay khi app launch.
2. Phân biệt quyền, khả năng thiết bị và trạng thái session.
3. Có UI giải thích và đường hủy không mất ghi chú.
4. Không mở camera trước khi có quyền hiện tại.
5. Không tự lặp system prompt sau một lần từ chối.
6. Có hướng dẫn Settings phù hợp khi app không thể hỏi lại bằng flow bình thường.
7. Đọc lại quyền khi trở về từ Settings/foreground.
8. Xử lý hardware unavailable, camera busy, interruption và capture error.
9. Không gắn ảnh từ callback của note/account/feature scope cũ.
10. Preview/capture dừng theo lifecycle; ảnh đã xác nhận được lưu local.
11. Cancel/retake không tạo attachment rỗng hoặc duplicate.
12. Có test evidence riêng Android và iOS, gồm các nhánh không cấp quyền.

### 1.4. Ngoài phạm vi

Lab không xây database migrations, navigation restoration tổng quát, backend sync hoặc upload background. App dùng repository ghi chú hiện có; bài chỉ định contract cần có khi gắn ảnh. Không triển khai video/audio nên không xin microphone. Không tự lưu vào thư viện ảnh chung nên không xin quyền thư viện chỉ để ghi file trong sandbox.

Một lựa chọn dùng system camera app/picker có thể giảm nhu cầu tự quản camera trên một số nền tảng, nhưng lab chọn in-app camera để thực hành permission/session đầy đủ. Không suy rằng mọi use case chụp ảnh đều bắt buộc cùng permission flow.

## 2. Mục tiêu học tập và bằng chứng

Sau dự án, người học có thể giải thích và chứng minh:

- Vì sao `permission granted` chưa có nghĩa `camera ready`.
- Vì sao Android `shouldShowRequestPermissionRationale=false` không đủ xác định “chưa hỏi” hay “không hỏi lại”.
- Vì sao iOS denied và restricted cần UX khác nhau.
- Cách yêu cầu quyền trong ngữ cảnh và tôn trọng lựa chọn từ chối.
- Cách recheck trước start/capture và sau foreground/Settings.
- Cách gắn lifecycle owner với CameraX và executor với AVFoundation.
- Cách xử lý callback muộn, capture double tap và ảnh chưa được user xác nhận.
- Cách giữ permission state ngoài database nghiệp vụ và không tin cache cũ.
- Cách kiểm file/attachment consistency đúng boundary của tính năng.
- Cách đánh giá adapter đa nền tảng mà không mất native semantics.

Bộ nộp gồm state model, permission decision table, Android/iOS prototype, test matrix, trace, defect ledger và demo. Screenshot permission prompt hỗ trợ evidence nhưng không chứng minh camera chưa được truy cập trước prompt; cần trace/counter ở adapter để đối chiếu.

## 3. Bốn trục trạng thái thay cho một Boolean

### 3.1. Authorization

Authorization trả lời app có được OS cho phép dùng capability hiện tại không. Nó có thể là not determined, authorized, denied, restricted hoặc trạng thái adapter không xác định. Android cung cấp các tín hiệu khác cách iOS expose enum, nên model chung phải giữ evidence native khi cần.

Không persist `cameraGranted=true` làm nguồn chuẩn. OS mới là authority. App có thể lưu metadata đã từng mở flow xin quyền hoặc đã từng giải thích để tổ chức UX; metadata đó không cấp quyền và có thể không còn phản ánh lịch sử sau backup/reinstall/policy change.

### 3.2. Availability

Availability trả lời có camera phù hợp và có thể mở session hay không: không có hardware, không có lens đã yêu cầu, camera đang bận, policy/service không cho dùng, hoặc có lỗi cấu hình.

Quyền vẫn authorized khi camera bị ứng dụng khác sử dụng hoặc session interruption. Không map mọi lỗi start sang “Bạn đã từ chối quyền”, vì người dùng không sửa được bằng cách cấp lại một quyền đã có.

### 3.3. Session

Session mô tả vòng đời runtime: idle, configuring, previewing, capturing, reviewing, interrupted, stopping, closed hoặc failed. Một session có owner và generation. Nó không được serialize thành object sống lại sau process death.

Preview được hiển thị không có nghĩa đã chụp hoặc đã lưu ảnh. Capture callback thành công chưa có nghĩa ảnh đã được gắn vào note. Mỗi phase cần feedback đúng ý nghĩa.

### 3.4. Artifact

Artifact state mô tả ảnh: chưa có, temporary/staging, đang verify, chờ review, accepted/attached, discarded hoặc save failed. Trạng thái này tách khỏi session để user vẫn xem lại ảnh sau khi camera đã dừng.

```text
Authorization: authorized
Availability: usable
Session: closed
Artifact: reviewing temporary image
```

Tổ hợp trên hợp lệ: app đã đóng camera để tiết kiệm resource, nhưng vẫn cho người dùng xem ảnh vừa chụp. Một enum khổng lồ trộn tất cả trục sẽ khó kiểm đầy đủ và dễ cho phép tổ hợp vô lý.

### 3.5. Model domain minh họa

```kotlin
enum class Authorization {
    UNKNOWN, NOT_DETERMINED, AUTHORIZED, DENIED, RESTRICTED
}

enum class CameraAvailability {
    UNKNOWN, USABLE, NO_DEVICE, BUSY, INTERRUPTED, FAILED
}

enum class CameraPhase {
    IDLE, CHECKING, EXPLAINING, REQUESTING,
    CONFIGURING, PREVIEWING, CAPTURING,
    REVIEWING, STOPPING, CLOSED, FAILED
}

data class CameraUiState(
    val authorization: Authorization,
    val availability: CameraAvailability,
    val phase: CameraPhase,
    val canRequestFromApp: Boolean,
    val settingsSuggested: Boolean,
    val messageCode: String?,
    val previewAssetId: String?
)
```

`canRequestFromApp` và `settingsSuggested` là quyết định UX từ evidence native, không là sự thật bảo mật độc lập. Trên Android có trạng thái không thể phân biệt chính xác; UI cần nói đúng mức “Có thể cần thay đổi trong Cài đặt”, không khẳng định vĩnh viễn.

## 4. Hợp đồng quyền và nguyên tắc tương tác

### 4.1. Xin đúng lúc, đúng phần cần dùng

Đối với nhánh camera, user đã chọn Chụp ảnh thì mới khởi động flow. Nếu họ chỉ đọc/sửa note, app không truy cập camera và không tạo session để “chuẩn bị sẵn”. Android khuyến nghị hỏi trong ngữ cảnh và vẫn cho dùng app khi bị từ chối. [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting).

Nội dung giải thích phải gắn lợi ích với thao tác: “Dùng camera để chụp ảnh minh chứng cho ghi chú này. Bạn vẫn có thể tiếp tục không có ảnh.” Không nói quyền bắt buộc cho toàn bộ app nếu nghiệp vụ cho phép note không ảnh.

### 4.2. Rationale không phải system prompt giả

Rationale là UI của app giải thích lý do, có Tiếp tục và Để sau. Nó không được giả giao diện OS hoặc khiến người dùng nghĩ đã bấm đồng ý trong rationale là OS đã cấp quyền.

Sau Tiếp tục, platform permission gateway mới mở request đúng API. Sau Để sau, quay về note nguyên vẹn. Không mở Settings hoặc system prompt tự động khi người dùng vừa chọn hủy giải thích.

### 4.3. Từ chối là một kết quả hợp lệ

Khi quyền không được cấp, app dừng đường camera, hiển thị lý do đủ hiểu và cho lựa chọn tiếp tục không ảnh. Không dùng alert lặp mỗi lần render; không khóa nút Lưu note nếu ảnh không phải requirement bắt buộc.

Nếu product thật bắt buộc ảnh cho một loại báo cáo, vẫn cần giữ draft và giải thích bước chưa hoàn tất. Requirement đó không cho app vượt quyền OS hoặc ép user vào vòng prompt không lối ra.

### 4.4. Settings là hành động chủ động

Nút Mở Cài đặt chỉ xuất hiện trong bối cảnh phù hợp và do user bấm. Mở Settings không có nghĩa quyền đã thay đổi. Khi quay lại, app đọc snapshot mới, cập nhật UI và chỉ tiếp tục intent camera còn hợp lệ theo policy.

Lab chọn policy: nếu user vẫn ở flow thêm ảnh và cùng note/account, có thể resume tới trạng thái sẵn sàng sau recheck; **không tự chụp ảnh**. Nếu họ đã rời flow hoặc đổi scope, kết quả quyền mới chỉ cập nhật khả năng dùng lần sau.

### 4.5. Không hỏi quyền không liên quan

Camera ảnh tĩnh trong app sandbox không cần audio trong lab. Không thêm quyền vị trí để “đính GPS cho tiện”, không xin photo library toàn bộ để lưu một file private. Mỗi capability mới cần user intent, purpose và test riêng.

Manifest/Info.plist là khai báo, không phải grant. Thiếu usage description/permission declaration có thể làm flow fail ở mức hệ thống; kiểm build artifact thực, không chỉ file source trong IDE.

## 5. Android: đọc evidence và quyết định bước tiếp

### 5.1. Manifest của app lab

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />
    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />
    <application ... />
</manifest>
```

Camera là optional vì note vẫn dùng được không ảnh. Kiểm merged manifest và device filtering theo cấu hình phát hành thật; không vô tình để một khai báo khác khiến app yêu cầu hardware camera bắt buộc. Lab không thêm READ_MEDIA_IMAGES, READ_EXTERNAL_STORAGE hay RECORD_AUDIO cho đường camera-file-private này.

### 5.2. Snapshot native

```kotlin
data class AndroidCameraPermissionSnapshot(
    val granted: Boolean,
    val shouldExplain: Boolean,
    val hasLaunchedRequest: Boolean
)

fun readCameraPermission(
    activity: Activity,
    hasLaunchedRequest: Boolean
): AndroidCameraPermissionSnapshot = AndroidCameraPermissionSnapshot(
    granted = ContextCompat.checkSelfPermission(
        activity,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED,
    shouldExplain = ActivityCompat.shouldShowRequestPermissionRationale(
        activity,
        Manifest.permission.CAMERA
    ),
    hasLaunchedRequest = hasLaunchedRequest
)
```

`hasLaunchedRequest` chỉ nói app đã ghi nhận từng launch flow, không chứng minh user đã nhìn thấy/chọn một nút trên system dialog. Lần yêu cầu có thể bị gián đoạn; dữ liệu app có thể được restore. Không dùng nó để quyết định access, chỉ hỗ trợ UX.

### 5.3. Decision table có độ bất định

| Granted | Should explain | App history | Hành động lab |
| --- | --- | --- | --- |
| true | Bất kỳ | Bất kỳ | Kiểm capability/lifecycle rồi configure |
| false | true | Bất kỳ | Hiện rationale; user đồng ý mới request |
| false | false | Chưa launch | Cho request đầu theo user intent |
| false | false | Đã launch | Không auto loop; gợi ý Settings/tiếp tục không ảnh |

Hàng cuối là **policy bảo thủ**, không phải một API xác nhận “permanently denied”. `shouldShow...=false` còn có thể xuất hiện ở lần đầu, restriction/policy hoặc lịch sử khác. Android có one-time grant, auto-reset và những hành vi prompt khác theo OS/target; luôn đọc quyền hiện tại. [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting).

Nếu product muốn cho thử request lại trong một trường hợp mơ hồ, nó phải là hành động user có chủ ý, có giới hạn/UX rõ và được test; không tự request mỗi lần ON_RESUME. Nút Settings là đường phục hồi, không là bằng chứng app có thể đổi quyền thay user.

### 5.4. Chức năng quyết định thuần

```kotlin
sealed interface PermissionNextStep {
    data object OpenCamera : PermissionNextStep
    data object Explain : PermissionNextStep
    data object LaunchSystemRequest : PermissionNextStep
    data object OfferSettingsOrSkip : PermissionNextStep
}

fun nextStep(
    snapshot: AndroidCameraPermissionSnapshot
): PermissionNextStep = when {
    snapshot.granted -> PermissionNextStep.OpenCamera
    snapshot.shouldExplain -> PermissionNextStep.Explain
    !snapshot.hasLaunchedRequest -> PermissionNextStep.LaunchSystemRequest
    else -> PermissionNextStep.OfferSettingsOrSkip
}
```

Function này dễ test từng tổ hợp. Nó không được gọi `bindToLifecycle` trực tiếp vì OpenCamera còn phải kiểm feature owner active, window visible và camera hardware/capability. Quyết định quyền và mở tài nguyên là hai boundary khác nhau.

### 5.5. Activity Result registration

```kotlin
class CameraHostActivity : ComponentActivity() {
    private val viewModel: CameraFlowViewModel by viewModels()

    private val permissionLauncher = registerForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { grantedFromCallback ->
        viewModel.onPermissionRequestReturned(grantedFromCallback)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            CameraFeatureScreen(
                state = viewModel.uiState,
                onTakePhotoRequested = viewModel::onTakePhotoRequested,
                onContinueWithoutPhoto = viewModel::onSkipPhoto
            )
        }
        collectUiEffects()
    }

    private fun collectUiEffects() {
        lifecycleScope.launch {
            repeatOnLifecycle(Lifecycle.State.STARTED) {
                viewModel.effects.collect { effect ->
                    when (effect) {
                        is CameraEffect.AskPermission -> {
                            if (viewModel.isCurrent(effect.token)) {
                                viewModel.recordRequestLaunch(effect.token)
                                permissionLauncher.launch(Manifest.permission.CAMERA)
                            }
                        }
                        is CameraEffect.OpenSettings -> openAppSettings()
                    }
                }
            }
        }
    }

    private fun openAppSettings() {
        val intent = Intent(
            Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
            Uri.parse("package:$packageName")
        )
        startActivity(intent)
    }
}
```

Đây là wiring skeleton; `CameraFlowViewModel`, effects và UI helpers cần hiện thực theo state contract của bài. Đăng ký launcher ổn định trong lifecycle, không tạo launcher mới mỗi click hoặc gọi launch từ thân composable mỗi lần recompose.

Effects cần semantics một lần và pending-request state rõ. Nếu collector dừng/restart do rotation, không replay AskPermission đã được launch như một command mới. Activity Result hỗ trợ delivery theo lifecycle, nhưng app vẫn phải giữ correlation tới feature intent, không chỉ biết callback Boolean.

### 5.6. Callback không phải nguồn grant vĩnh viễn

Callback có Boolean thuận tiện, nhưng sau khi callback tới app có thể đã rời flow, window chưa active hoặc permission đã thay đổi tiếp. Handler cập nhật pending request, đọc lại native snapshot khi host phù hợp rồi kiểm scope trước start session.

```text
permission callback received
  -> correlate with pending permission action
  -> mark that action returned
  -> read current permission when host is active
  -> reject continuation if feature token is stale
  -> render denied/rationale/settings or configure camera
```

Không lưu Boolean vào ViewModel rồi bỏ qua `checkSelfPermission` ở các lần capture sau. Một-time permission không được biến thành “luôn được cấp” trong domain cache.

### 5.7. Recheck lúc resume

Khi app trở về từ Settings/foreground, thực hiện **refresh snapshot**, không tự phát request. Nếu quyền mất trong lúc preview đang mở, coordinator dừng/cấm capture và hiển thị trạng thái mới.

```kotlin
fun onHostResumed(activity: Activity) {
    val snapshot = readCameraPermission(
        activity,
        permissionHistory.hasLaunchedCameraRequest()
    )
    viewModel.onPermissionSnapshot(snapshot)
}
```

Trong app thật, đặt adapter đọc Activity ở UI layer, không để ViewModel giữ Activity. Callback resume có thể xuất hiện sau system permission sheet; pending action cần tránh tạo hai start session cạnh tranh.

## 6. Android CameraX: từ quyền tới preview và ảnh

### 6.1. Chọn use cases nhỏ

Lab dùng Preview và ImageCapture, camera sau nếu có. Pin các dependency CameraX cùng version tương thích và kiểm min/target API thật. Không thêm ImageAnalysis/VideoCapture nếu chúng không phục vụ yêu cầu.

CameraX hỗ trợ preview gắn lifecycle và ImageCapture lưu file/callback async. API/configuration thay theo version; snippet dưới dùng cách bind use cases phổ biến để minh họa ownership, không khẳng định một DSL mới nhất cho mọi project. [Android — Implement a preview](https://developer.android.com/media/camera/camerax/preview), [Capture an image](https://developer.android.com/media/camera/camerax/take-photo).

### 6.2. Chỉ bind khi điều kiện còn hợp lệ

```kotlin
class AndroidCameraSession(
    private val provider: ProcessCameraProvider,
    private val owner: LifecycleOwner,
    private val previewView: PreviewView,
    private val currentPermissionGranted: () -> Boolean,
    private val ownerStillActive: () -> Boolean
) : AutoCloseable {
    private var preview: Preview? = null
    private var imageCapture: ImageCapture? = null
    private var closed = false

    @MainThread
    fun start() {
        check(!closed)
        if (!currentPermissionGranted() || !ownerStillActive()) return
        if (preview != null) return
        if (!provider.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)) {
            throw CameraUnavailableForLab()
        }

        val newPreview = Preview.Builder().build()
        val newCapture = ImageCapture.Builder().build()
        newPreview.setSurfaceProvider(previewView.surfaceProvider)
        try {
            provider.bindToLifecycle(
                owner,
                CameraSelector.DEFAULT_BACK_CAMERA,
                newPreview,
                newCapture
            )
            preview = newPreview
            imageCapture = newCapture
        } catch (error: Exception) {
            provider.unbind(newPreview, newCapture)
            throw error
        }
    }

    @MainThread
    override fun close() {
        if (closed) return
        closed = true
        val owned = listOfNotNull(preview, imageCapture)
        if (owned.isNotEmpty()) provider.unbind(*owned.toTypedArray())
        preview = null
        imageCapture = null
    }
}
```

`CameraUnavailableForLab` là typed error app cần định nghĩa/map. Exception không được đưa raw vào UI; classify permission/hardware/configuration/runtime failure theo snapshot và native code an toàn. `unbind` chỉ các use cases session này sở hữu, tránh `unbindAll()` phá camera feature khác trong app.

Không giữ session này trong singleton chứa PreviewView/Activity. Nó gắn feature/view lifecycle phù hợp. Nếu sử dụng Fragment, viewLifecycleOwner là boundary quan trọng vì Fragment object có thể còn trong khi view đã bị hủy.

### 6.3. Async provider retrieval và stale start

`ProcessCameraProvider.getInstance()` trả future. Khi future xong, feature có thể đã đóng. Vì vậy listener kiểm generation/token và permission trước bind, không chỉ kiểm chúng trước khi gọi getInstance.

```text
user intent token G7
request provider future
user closes camera -> invalidate G7
provider ready for G7
guard token/owner -> reject stale start, do not bind
```

Không block UI bằng `future.get()` trước khi future hoàn tất. Dùng listener/executor hoặc suspend adapter được quản lý, theo API version đang pin.

### 6.4. Chụp vào staging file

```kotlin
fun captureToStaging(
    imageCapture: ImageCapture,
    stagingFile: File,
    callbackExecutor: Executor,
    token: CaptureToken,
    onSaved: (CaptureToken, File) -> Unit,
    onFailed: (CaptureToken, String) -> Unit
) {
    val output = ImageCapture.OutputFileOptions.Builder(stagingFile).build()
    imageCapture.takePicture(
        output,
        callbackExecutor,
        object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(result: ImageCapture.OutputFileResults) {
                onSaved(token, stagingFile)
            }
            override fun onError(error: ImageCaptureException) {
                onFailed(token, "CAMERA_CAPTURE_${error.imageCaptureError}")
            }
        }
    )
}
```

Đây là adapter call, chưa bao gồm gate cho double tap, permission recheck và cleanup. Coordinator cấp file do app quản lý trước call; callback success chuyển sang verify/review, không tự attach note.

Callback executor có thể không là UI thread. Chuyển event immutable về reducer/UI executor; file verification/IO ở worker phù hợp. Không decode ảnh full-resolution trên main thread chỉ để hiển thị thumbnail.

### 6.5. Orientation và lens

PreviewView hỗ trợ surface/layout concerns, nhưng output ảnh và UI review vẫn cần test orientation/mirroring theo target rotation, lens và API version. Giữ thông tin orientation cần thiết hoặc normalize ảnh có chủ ý; không sửa bằng việc xoay mọi ảnh 90 độ trên một thiết bị.

Nếu camera sau không có nhưng camera trước có, lab có thể offer lens thay thế sau khi UX đã chốt, hoặc trả NoDevice cho cấu hình “camera sau”. Không nói “không có camera nào” khi chỉ selector đang chọn không tìm thấy. Ghi selector trong evidence.

### 6.6. Privacy toggle và feed trống

Trên thiết bị Android hỗ trợ, camera privacy toggle có thể làm feed trống dù permission vẫn granted. Không kết luận denied chỉ từ ảnh đen; một cảnh tối thật cũng có thể đen. UI cho người dùng kiểm quyền/camera access hệ thống, thử lại hoặc tiếp tục không ảnh. [Android — Explain access to sensitive information](https://developer.android.com/training/permissions/explaining-access).

Test toggle là nhánh capability/runtime riêng. Không sửa hệ thống hoặc cố truy cập bằng API khác để vượt lựa chọn privacy của người dùng. Capture output và session error phải đi theo contract native thực tế, có fallback an toàn.

## 7. iOS: authorization có enum rõ nhưng vẫn cần capability check

### 7.1. Usage description

```xml
<key>NSCameraUsageDescription</key>
<string>Dùng camera để chụp ảnh minh chứng cho ghi chú bạn đang tạo.</string>
```

Kiểm key trong target/bundle thật và localize purpose text theo ngôn ngữ app. Đường ảnh tĩnh không dùng microphone và không ghi Photos library nên không thêm hai permission đó như điều kiện mở camera. Nếu mở rộng chức năng, cấu hình mới phải theo capability thực sự sử dụng.

AVFoundation yêu cầu usage description phù hợp trước khi xin/truy cập camera; app kiểm authorization trước session setup và chỉ request ở thời điểm phù hợp. [Apple — Requesting authorization to capture and save media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media).

### 7.2. Đọc snapshot

```swift
import AVFoundation

enum CameraAuthorization: Equatable {
    case notDetermined
    case authorized
    case denied
    case restricted
    case unknown
}

func readCameraAuthorization() -> CameraAuthorization {
    switch AVCaptureDevice.authorizationStatus(for: .video) {
    case .notDetermined: return .notDetermined
    case .authorized: return .authorized
    case .denied: return .denied
    case .restricted: return .restricted
    @unknown default: return .unknown
    }
}
```

`.video` là media type cho camera image input, kể cả app chụp ảnh tĩnh; không có nghĩa lab đang ghi video. `.authorized` vẫn cần kiểm có device, session config và owner active.

### 7.3. Decision table iOS

| Authorization | Hành động |
| --- | --- |
| notDetermined | User intent còn hợp lệ → requestAccess |
| authorized | Kiểm device/foreground → configure |
| denied | Giải thích và offer Settings/không ảnh |
| restricted | Giải thích có thể do chính sách/giới hạn, fallback |
| unknown | Không mở camera, diagnostic và fallback |

Denied không tự trở lại notDetermined bằng một lần gọi requestAccess nữa. Restricted không được hứa “bật trong Settings sẽ sửa được”, vì người dùng có thể không có quyền thay restriction đó.

### 7.4. Request adapter không làm mất scope

```swift
import AVFoundation

@MainActor
final class CameraPermissionController {
    private var generation: Int64 = 0
    private var requestPending = false

    var onAuthorizationChanged: ((CameraAuthorization) -> Void)?

    func beginRequestForCurrentIntent() {
        guard !requestPending else { return }
        guard readCameraAuthorization() == .notDetermined else {
            onAuthorizationChanged?(readCameraAuthorization())
            return
        }

        requestPending = true
        let requestedGeneration = generation
        AVCaptureDevice.requestAccess(for: .video) { [weak self] _ in
            Task { @MainActor [weak self] in
                guard let self else { return }
                self.requestPending = false
                guard requestedGeneration == self.generation else { return }
                self.onAuthorizationChanged?(readCameraAuthorization())
            }
        }
    }

    func invalidateIntent() {
        generation += 1
    }

    func refreshAfterActivation() {
        onAuthorizationChanged?(readCameraAuthorization())
    }
}
```

Đây là controller quyền tối giản. App thật cần đưa captured account/note/feature token vào coordinator; generation trong class chỉ fence intent instance này. Request OS đã mở không nhất thiết có API cancel; invalidate ngăn continuation cũ mở camera khi feature đã đóng.

Không khởi tạo controller mới cho mỗi lần SwiftUI body tính lại. Giữ owner ổn định theo feature. Callback `[weak self]` tránh giữ owner ngoài ý muốn, nhưng vẫn cần lifecycle/session coordinator kiểm token trước side effect.

### 7.5. Từ Settings trở về

```swift
import UIKit

@MainActor
func openApplicationSettings() {
    guard let url = URL(string: UIApplication.openSettingsURLString) else {
        return
    }
    UIApplication.shared.open(url)
}
```

Method mở app Settings theo API được cung cấp; app không tự đổi grant. Khi scene active trở lại, đọc authorization và kiểm flow còn mở. Không giả completion của open URL nghĩa user đã cấp quyền.

Nếu chưa đổi gì, UI vẫn cho tiếp tục không ảnh và có lời giải thích phù hợp. Không auto mở Settings lần nữa hoặc lại hiện một pre-prompt vô hạn khi scene activated.

## 8. AVFoundation session và photo delegate

### 8.1. Kiến trúc session

```text
Feature coordinator
  -> permission adapter
  -> capture session owner (serial executor)
       -> AVCaptureDeviceInput
       -> AVCapturePhotoOutput
       -> AVCaptureVideoPreviewLayer attached by view
  -> artifact repository
  -> note attachment repository
```

Session quản lý input/output; preview layer chỉ hiển thị feed. App cần configure input/output trước start và quản lý configuration transaction đúng API. [Apple — Setting up a capture session](https://developer.apple.com/documentation/avfoundation/setting-up-a-capture-session).

### 8.2. Tạo session chưa chạy

```swift
import AVFoundation

enum CameraSetupError: Error {
    case noDevice
    case cannotAddInput
    case cannotAddOutput
}

func makePhotoSession() throws -> (
    session: AVCaptureSession,
    output: AVCapturePhotoOutput
) {
    guard let device = AVCaptureDevice.default(
        .builtInWideAngleCamera,
        for: .video,
        position: .back
    ) else {
        throw CameraSetupError.noDevice
    }

    let session = AVCaptureSession()
    let input = try AVCaptureDeviceInput(device: device)
    let output = AVCapturePhotoOutput()

    session.beginConfiguration()
    defer { session.commitConfiguration() }
    session.sessionPreset = .photo
    guard session.canAddInput(input) else {
        throw CameraSetupError.cannotAddInput
    }
    session.addInput(input)
    guard session.canAddOutput(output) else {
        session.removeInput(input)
        throw CameraSetupError.cannotAddOutput
    }
    session.addOutput(output)
    return (session, output)
}
```

Factory chỉ được gọi sau permission gate còn hợp lệ và trên executor quản lý session. Không có force unwrap device. Session mới chưa được publish cho UI nếu factory fail, nên partial construction không biến thành một session “ready” thiếu output.

### 8.3. Serialize configure/start/stop

`startRunning()`/`stopRunning()` và thay cấu hình cần được điều phối để không chạy cạnh tranh hoặc block UI. Chọn dedicated serial queue/actor executor phù hợp với SDK và Swift concurrency mode đang dùng; preview-layer layout vẫn ở main thread.

```text
on serial capture executor:
  verify current token and permission
  build/configure session
  publish session reference to preview integration safely
  startRunning only after configuration commit

on leave/background policy:
  invalidate active capture intent
  stopRunning on same executor
  detach observers/delegates owned by feature
  release reference after in-flight result is handled or fenced
```

Đây là executor contract, không phải lời mời dùng unstructured Task bất kỳ cho mỗi method. Trong Swift 6 strict concurrency, AVFoundation objects/callback captures cần isolation design rõ; không thêm `@unchecked Sendable` chỉ để hết warning khi chưa chứng minh thread safety.

### 8.4. Photo delegate giữ một request

```swift
import AVFoundation

final class PhotoRequestDelegate: NSObject, AVCapturePhotoCaptureDelegate {
    let requestID: String
    private var photoData: Data?
    private var processingError: Error?
    private let onFinished: (String, Result<Data, Error>) -> Void

    init(
        requestID: String,
        onFinished: @escaping (String, Result<Data, Error>) -> Void
    ) {
        self.requestID = requestID
        self.onFinished = onFinished
    }

    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishProcessingPhoto photo: AVCapturePhoto,
        error: Error?
    ) {
        processingError = error
        if error == nil { photoData = photo.fileDataRepresentation() }
    }

    func photoOutput(
        _ output: AVCapturePhotoOutput,
        didFinishCaptureFor resolvedSettings: AVCaptureResolvedPhotoSettings,
        error: Error?
    ) {
        if let failure = error ?? processingError {
            onFinished(requestID, .failure(failure))
        } else if let data = photoData {
            onFinished(requestID, .success(data))
        } else {
            onFinished(requestID, .failure(PhotoDataError.missingData))
        }
    }
}

enum PhotoDataError: Error { case missingData }
```

Delegate là sketch cho một ảnh, cần kiểm callback ordering/isolation theo SDK và configuration thực. Session owner giữ delegate mạnh theo request ID tới terminal callback, sau đó remove. Nếu callback terminal lặp hoặc owner đã invalid, coordinator settle một lần rồi bỏ/cleanup kết quả stale.

Không gửi Data lớn qua nhiều lớp UI không cần thiết. Adapter ghi staging trên IO executor phù hợp rồi chuyển opaque artifact ID; ví dụ giữ Data ở delegate chỉ thể hiện điểm lấy dữ liệu, không là kiến trúc lưu ảnh tối ưu.

### 8.5. Đăng ký và giải phóng delegate

```text
capture(token):
  ensure phase PREVIEWING, permission authorized, owner active
  set phase CAPTURING and disable shutter
  create settings + request ID
  create delegate carrying immutable token
  retain delegate in pending map
  call capturePhoto

terminal callback:
  lookup pending request
  settle at most once
  remove delegate from pending map
  if token still valid -> verify/stage/review
  else -> discard temporary data under cleanup policy
```

Không dựa ARC tự giải phóng khi pending map vẫn giữ delegate. Không giữ callback closure capture feature mạnh vô thời hạn. User cancel trong lúc capture không nhất thiết abort native work ngay; token quyết định kết quả có được đưa vào flow nữa không.

### 8.6. Runtime interruption và error

Theo dõi session interruption/end và runtime error notifications phù hợp. Khi interrupted, UI ngừng cho chụp, giữ note và nói camera tạm không dùng được. Khi interruption kết thúc, kiểm authorization/device/feature active trước resume.

Media-services reset hoặc runtime error không phải user denial. Có thể cần cấu hình lại session theo policy; retry có giới hạn và user feedback rõ. Không loop startRunning liên tục mỗi notification.

## 9. Coordinator: giữ một ý định xuyên các callback

### 9.1. Token bất biến

```kotlin
data class FeatureScope(
    val accountId: String,
    val noteId: String,
    val sessionGeneration: Long,
    val featureGeneration: Long
)

data class CaptureToken(
    val scope: FeatureScope,
    val requestId: String
)
```

Token giữ note/account lúc user bắt đầu. Callback không được đọc account hiện tại rồi gán ảnh cũ sang đó. Token là cơ chế correlation/fencing ở client; repository/backend vẫn có authorization/ownership riêng.

### 9.2. State transitions chính

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Checking: user chooses camera
    Checking --> Explaining: rationale needed
    Explaining --> Idle: user defers
    Explaining --> Requesting: user continues
    Checking --> Requesting: first valid request
    Requesting --> Checking: OS result, recheck
    Checking --> Blocked: denied/restricted/unavailable
    Blocked --> Checking: return from Settings or retry
    Checking --> Configuring: authorized and active
    Configuring --> Previewing: session ready
    Configuring --> Failed: setup/runtime error
    Previewing --> Capturing: shutter
    Capturing --> Reviewing: valid image staged
    Capturing --> Failed: capture/IO error
    Reviewing --> Previewing: retake with recheck
    Reviewing --> Attached: confirm + local commit
    Reviewing --> Idle: discard
    Previewing --> Idle: user closes
    Attached --> [*]
```

Background/interruption có thể dẫn session sang paused/closed và giữ artifact review độc lập; sơ đồ rút gọn không liệt kê mọi tổ hợp orthogonal. Reducer phải cấm shutter ngoài Previewing và cấm attach trước confirm/commit.

### 9.3. Effect và event tách nhau

```kotlin
sealed interface CameraEvent {
    data object UserRequestedCamera : CameraEvent
    data object UserAcceptedRationale : CameraEvent
    data object UserSkippedPhoto : CameraEvent
    data class PermissionRefreshed(val snapshot: PermissionEvidence) : CameraEvent
    data class SessionReady(val scope: FeatureScope) : CameraEvent
    data class CaptureSucceeded(val token: CaptureToken, val assetId: String) : CameraEvent
    data class CaptureFailed(val token: CaptureToken, val code: String) : CameraEvent
    data object HostBecameInactive : CameraEvent
    data object HostBecameActive : CameraEvent
    data class ScopeChanged(val scope: FeatureScope) : CameraEvent
}

sealed interface CameraEffect {
    data class AskPermission(val token: FeatureScope) : CameraEffect
    data class OpenSettings(val token: FeatureScope) : CameraEffect
    data class StartSession(val token: FeatureScope) : CameraEffect
    data class StopSession(val token: FeatureScope) : CameraEffect
}
```

`PermissionEvidence` là adapter DTO cần định nghĩa theo platform. Events là sự việc đã xảy ra, effects là việc cần làm. Recomposition/render không phát effect mới nếu không có state transition tương ứng.

### 9.4. Guard trước side effect

```text
may_start_session(token):
  token == current feature/account/note scope
  foreground/visible policy satisfied
  current permission authorized
  no active session being configured/stopped
  selected device available

may_attach(token, asset):
  token scope still owns note
  request settled successfully once
  user explicitly confirmed this artifact
  file verified and local transaction allowed
```

Một check đầu flow không bảo vệ mọi callback sau đó. Guard được thực thi tại boundary trước bind/start, trước shutter và trước attachment commit. Những checks liên quan account transition phải serialize với repository commit/fence, tránh check-then-write race.

## 10. Ảnh tạm, review và attachment commit

### 10.1. Capture success chưa phải attachment success

Ảnh đi qua các phase riêng:

```text
native capture callback
  -> staging artifact
  -> validate readable image/size/metadata
  -> review UI
  -> user confirms
  -> promote durable file + persist attachment relation
  -> UI reports attached locally
```

Không ghi attachment row khi user chỉ mở preview. Không ghi “Đã lưu ảnh” trước khi file và metadata cần thiết đã an toàn theo contract. Đường filesystem/database không có transaction chung; lab yêu cầu một protocol staging/reconciliation nhỏ, không triển khai lại lịch sử schema migration.

### 10.2. Artifact record

```kotlin
data class PhotoArtifact(
    val assetId: String,
    val accountId: String,
    val noteId: String,
    val relativeFileKey: String,
    val mediaType: String,
    val byteCount: Long,
    val state: ArtifactState,
    val captureRequestId: String
)

enum class ArtifactState {
    STAGING, REVIEWING, ACCEPTING, ATTACHED, DISCARDED, FAILED
}
```

Không lưu absolute sandbox path làm identity dài hạn. Resolver xây path dưới trusted app root; asset ID không cho phép caller đọc/xóa file tùy ý. State STAGING/REVIEWING chưa có nghĩa note đã có một attachment được xác nhận.

### 10.3. Validation vừa đủ

Kiểm file tồn tại, byte count trong giới hạn sản phẩm, decode được loại ảnh hỗ trợ và không rỗng. Kiểm orientation/thumbnail bằng image pipeline phù hợp. Không coi extension `.jpg` là bằng chứng content là JPEG hợp lệ.

Lab không tự nhận diện chất lượng/độ sáng bằng cách reject mọi ảnh đen. Permission/privacy toggle và ảnh cảnh tối là hai nguyên nhân khác nhau. Nếu sản phẩm cần kiểm chất lượng ảnh, đó là validation UX riêng có policy và quyền user xem lại, không thay authorization check.

### 10.4. Accept có idempotency local

User có thể double tap Dùng ảnh này hoặc callback UI lặp. Transaction attachment cần unique constraint hoặc operation record theo capture request/asset để một ảnh không gắn hai lần vào cùng note.

```text
accept(assetId, captured scope):
  validate current scope and review selection
  mark ACCEPTING, disable confirm
  ensure file promoted/verified according to storage protocol
  transactionally attach same asset once to same note
  mark ATTACHED and return canonical local attachment
```

Nếu file promotion xong mà DB commit fail, giữ recoverable artifact hoặc cleanup theo journal/reference check. Nếu DB row tồn tại mà file thiếu, UI không báo attached hợp lệ. Không xóa mọi staging khi app launch mà chưa kiểm artifact đang được một action khác sở hữu.

### 10.5. Retake và discard

Retake chỉ bỏ ảnh review sau policy rõ rồi recheck permission/capability trước mở camera lần nữa. Permission có thể đã bị đổi khi user ra Settings trong lúc review.

Discard xóa file tạm thuộc action này khi không còn consumer/transaction dùng, cập nhật artifact state và giữ note/body. Nếu cleanup fail, ghi diagnostic và retry/reconcile có giới hạn; không cho UI tưởng note bị xóa vì chỉ muốn bỏ ảnh.

### 10.6. File protection và backup

Ảnh nằm trong storage app sở hữu với protection/backup policy được chốt. Không gửi ảnh vào analytics/log hoặc thư viện chung tự động. Trên iOS, file protection có thể ảnh hưởng lúc thiết bị khóa; trên Android, storage pressure có thể làm write fail.

Trong lab, ảnh accepted cần đọc lại sau app relaunch. Dữ liệu tạm có thể được dọn theo retention riêng, nhưng accepted file không được đặt ở cache dễ bị hệ thống dọn rồi giả nó bền vững mãi. Report ghi directory class và expected lifetime.

## 11. Kịch bản gián đoạn phải xử lý

### 11.1. User từ chối lần đầu

User bấm Chụp ảnh rồi Deny/Không cho phép. App trở về note với body nguyên vẹn, không session start và không attachment rỗng. UI có Tiếp tục không ảnh; hành động thử lại theo platform policy chỉ xuất phát từ user.

Android có thể cho rationale ở lần sau, iOS denied dẫn tới Settings path. Không yêu cầu hai OS có cùng số system prompt. Điều cần giống là không truy cập trái quyền và không mất công việc.

### 11.2. Hủy rationale

Rationale có nút Để sau. Sau hủy, permission request count không tăng, camera session count không tăng, note/body giữ nguyên. Nếu render lại rationale do rotation, không tự coi đó là user đã tiếp tục.

Test count của gateway giúp phát hiện một lỗi không nhìn thấy qua screenshot: rationale đóng nhưng app vẫn launch permission vì hai click handler chạy song song.

### 11.3. Đổi quyền trong Settings

```text
T0: permission granted, preview active
T1: user leaves app, opens Settings
T2: camera permission revoked
T3: app resumes or restarts
T4: snapshot read -> not authorized
T5: capture disabled, session not started, fallback shown
```

Việc revoke có thể khiến app/process behavior khác theo OS. Test ghi thực tế process còn hay đã tạo lại. Không chờ một notification permission-change giống nhau trên cả hai platform; foreground recheck và lỗi API vẫn cần xử lý.

### 11.4. Cấp lại trong Settings

Từ denied, user chọn Mở Cài đặt và cấp lại. Khi quay lại cùng feature scope, app refresh rồi cho mở preview theo intent còn hợp lệ. Không chụp ngay và không tự attach ảnh cũ.

Nếu user đã đóng flow hoặc chuyển sang NOTE-OTHER, quyền mới được ghi nhận cho lần dùng sau; callback/activation không quay lại NOTE-CAM-07 một cách bất ngờ.

### 11.5. Background hoặc khóa màn hình khi preview

Lab chọn policy stop/pause camera khi feature không active theo nền tảng, giữ note và close/park session an toàn. Khi active lại, recheck rồi configure/resume nếu user vẫn ở flow, không giả handle cũ luôn dùng được.

Không giữ camera chạy nền chỉ để quay lại nhanh hơn. Nếu sản phẩm khác có use case đặc thù, nó cần API/policy/consent riêng, nằm ngoài ảnh tĩnh của lab.

### 11.6. Background khi capture đang chạy

Kết quả native có thể vẫn tới sau khi UI không active. Coordinator không update view đã đóng; nó lưu tạm/cleanup theo token và policy. Lab chọn không tự attach nếu user chưa confirm, dù native capture thành công.

Nếu feature vẫn tồn tại và ảnh staging hợp lệ, có thể cho review khi user quay lại. Nếu account/note scope đã đổi, không hiện ảnh trong scope mới. Việc giữ hay discard temporary artifact phải được ghi rõ trong test expected.

### 11.7. Incoming interruption hoặc camera busy

Interruption không phải denial. UI nói camera tạm không sẵn sàng, có Thử lại và Tiếp tục không ảnh. Thử lại phải qua permission/capability gate; không tạo session mới trong khi session cũ còn STOPPING.

Nếu camera bận do owner khác trong app, coordinator giải quyết ownership thay vì spam start. Nếu native báo service/device error, giữ safe diagnostic code để triage theo platform/OS/device.

### 11.8. Rotation khi system prompt mở

Permission prompt do OS quản lý. App giữ một pending action correlation và không launch prompt lần hai sau Activity/view recreation. Kết quả trở về chỉ tiếp tục nếu captured feature scope còn đúng.

Không cần lưu toàn bộ camera session trong saved state. Chỉ lưu identifier/context nhỏ cần thiết theo kiến trúc app; permission snapshot đọc lại và session được dựng lại khi hợp lệ. Việc khôi phục editor tổng quát đã có contract persistence riêng, không phải lý do để ảnh/callback dùng ID mơ hồ.

### 11.9. Logout hoặc đổi note khi callback còn chờ

```text
scope S1 = ACCOUNT-A / NOTE-CAM-07 / generation 8
capture C1 begins under S1
user switches to ACCOUNT-B / NOTE-CAM-22 / generation 9
C1 returns success with temporary file
scope comparison fails
file is isolated/discarded under S1 policy; no attach to B
```

Cancel native operation là best effort, không đủ thay fence. Repository attach phải kiểm scope ở transaction boundary. Nếu user chỉ đổi note trong cùng account, vẫn không gắn ảnh vào note hiện tại bằng cách đọc mutable selectedNoteId khi callback tới.

### 11.10. Process death

Process death làm mất session/request runtime. Sau relaunch, app đọc note/accepted attachments từ store và recheck permission, không tự restore “capturing” rồi mở camera khi user chưa có intent mới.

Ảnh staging có journal có thể được đưa vào recovery review hoặc dọn theo policy, nhưng không tự gọi accepted chỉ vì file tồn tại. Test harness relaunch kiểm persistence; system termination exploratory cần ghi đúng loại và NOT_REPRODUCED nếu điều kiện không xảy ra.

## 12. UI state và nội dung phản hồi

### 12.1. Bảng nội dung tối thiểu

| Tình trạng | Nội dung gợi ý | Hành động |
| --- | --- | --- |
| Chưa hỏi | Camera dùng để thêm ảnh vào ghi chú này | Tiếp tục / Không ảnh |
| Cần rationale | Vì sao thao tác cần camera | Cho phép hỏi / Để sau |
| Denied có đường hỏi lại | Chưa có quyền dùng camera | Thử lại theo policy / Không ảnh |
| Settings suggested | Có thể cần đổi quyền trong Cài đặt | Mở Cài đặt / Không ảnh |
| Restricted | Quyền camera đang bị giới hạn trên thiết bị | Không ảnh / Hướng dẫn phù hợp |
| No hardware | Không tìm thấy camera phù hợp | Không ảnh hoặc lens thay thế |
| Busy/interrupted | Camera tạm thời chưa dùng được | Thử lại / Không ảnh |
| Capture failed | Chưa chụp/lưu được ảnh | Thử lại / Hủy |
| Reviewing | Xem lại ảnh trước khi gắn | Dùng ảnh / Chụp lại / Bỏ ảnh |
| Save failed | Ảnh chưa được gắn an toàn | Thử lưu lại / Bỏ theo policy |

Nội dung gợi ý cần localize và review UX. Không đưa raw exception, package name, native status integer hoặc đường dẫn file vào message người dùng.

### 12.2. Compose UI sketch

```kotlin
@Composable
fun CameraPermissionPanel(
    state: CameraUiState,
    onContinue: () -> Unit,
    onSettings: () -> Unit,
    onSkip: () -> Unit
) {
    Column {
        Text(text = messageFor(state.messageCode))
        if (state.canRequestFromApp) {
            Button(onClick = onContinue) {
                Text("Tiếp tục dùng camera")
            }
        }
        if (state.settingsSuggested) {
            Button(onClick = onSettings) {
                Text("Mở Cài đặt")
            }
        }
        OutlinedButton(onClick = onSkip) {
            Text("Tiếp tục không có ảnh")
        }
    }
}
```

`messageFor` là mapping localization cần triển khai. UI render state; không gọi permission launcher ngay trong `if` hoặc composable body. Click phát event, reducer tạo effect nếu transition hợp lệ.

### 12.3. SwiftUI UI sketch

```swift
struct CameraPermissionPanel: View {
    let message: String
    let canAsk: Bool
    let settingsSuggested: Bool
    let onContinue: () -> Void
    let onSettings: () -> Void
    let onSkip: () -> Void

    var body: some View {
        VStack(spacing: 12) {
            Text(message)
            if canAsk {
                Button("Tiếp tục dùng camera", action: onContinue)
            }
            if settingsSuggested {
                Button("Mở Cài đặt", action: onSettings)
            }
            Button("Tiếp tục không có ảnh", action: onSkip)
        }
    }
}
```

Không gọi requestAccess mỗi lần `.onAppear` của panel. View có thể xuất hiện lại do layout/navigation; user intent và requestPending thuộc owner ổn định.

### 12.4. Accessibility

- Nút shutter có label “Chụp ảnh”, không chỉ icon.
- Hành động Bỏ ảnh khác Đóng camera được đọc rõ.
- Status denied/busy/save failed được thông báo đủ, không announce lặp mỗi frame.
- Focus không rơi vào preview không có thao tác trong khi panel quyền đang mở.
- Rationale có đường hủy dùng được với TalkBack/VoiceOver.
- Font lớn/landscape vẫn thấy Settings và Tiếp tục không ảnh.
- Review có mô tả ảnh/ID fixture phù hợp cho test, không dựa màu viền duy nhất.

System prompt accessibility do OS cung cấp, nhưng UI trước/sau prompt thuộc trách nhiệm app. Không kết luận accessibility PASS chỉ vì native dialog đọc được.

## 13. Kiểm thử reducer và gateway bằng fake

### 13.1. Những gì fake chứng minh được

Fake permission gateway cho phép đặt snapshot và điều khiển callback: grant/deny, pending, trả muộn, trả lặp hoặc owner đã đóng. Fake camera cho phép fail setup, busy, interruption và ảnh staging giả. Chúng kiểm state machine/correlation, không chứng minh system prompt hoặc hardware thật.

```kotlin
interface CameraPermissionGateway {
    fun snapshot(): PermissionEvidence
    fun request(token: FeatureScope, callback: (FeatureScope) -> Unit)
}

interface PhotoCaptureGateway {
    fun start(scope: FeatureScope)
    fun capture(token: CaptureToken)
    fun stop(scope: FeatureScope)
}

interface PhotoAttachmentRepository {
    suspend fun acceptOnce(scope: FeatureScope, assetId: String): String
    suspend fun discardTemporary(scope: FeatureScope, assetId: String)
}
```

Interfaces là contract lab, không tên API framework. Implementation thật cần error/result/cancellation threading đầy đủ. Callback quyền trả token rồi coordinator đọc snapshot mới, tránh dùng Boolean cũ như authority vĩnh viễn.

### 13.2. Android decision test

```kotlin
@Test
fun deniedFirstObservationCanOfferInitialRequest() {
    val observed = AndroidCameraPermissionSnapshot(
        granted = false,
        shouldExplain = false,
        hasLaunchedRequest = false
    )
    assertEquals(
        PermissionNextStep.LaunchSystemRequest,
        nextStep(observed)
    )
}

@Test
fun deniedWithoutRationaleAfterLaunchDoesNotAutoLoop() {
    val observed = AndroidCameraPermissionSnapshot(
        granted = false,
        shouldExplain = false,
        hasLaunchedRequest = true
    )
    assertEquals(
        PermissionNextStep.OfferSettingsOrSkip,
        nextStep(observed)
    )
}
```

Test tên mô tả policy, không gọi hàng thứ hai “permanent denial detection”. Thêm cases granted và rationale=true; kiểm user cancel rationale không phát effect AskPermission.

### 13.3. Fake có barrier cho permission callback

```kotlin
class ControlledPermissionFake : CameraPermissionGateway {
    var current: PermissionEvidence = PermissionEvidence.NotGranted
    var requestCount = 0
        private set
    private var pending: Pair<FeatureScope, (FeatureScope) -> Unit>? = null

    override fun snapshot(): PermissionEvidence = current

    override fun request(
        token: FeatureScope,
        callback: (FeatureScope) -> Unit
    ) {
        check(pending == null)
        requestCount++
        pending = token to callback
    }

    fun returnFromSystem(newEvidence: PermissionEvidence) {
        current = newEvidence
        val delivery = checkNotNull(pending)
        pending = null
        delivery.second(delivery.first)
    }
}
```

`PermissionEvidence.NotGranted` là fixture type cần mở rộng thành evidence thực của mỗi platform. Fake một pending request giúp phát hiện double launch thay vì overwrite callback cũ âm thầm.

### 13.4. Test callback sau feature close

```kotlin
@Test
fun lateGrantDoesNotOpenClosedCameraFeature() {
    val permission = ControlledPermissionFake()
    val camera = RecordingCameraFake()
    val flow = makeCameraFlow(permission, camera)

    flow.userRequestedCamera(scopeA())
    flow.userContinuedPermissionFlow()
    assertEquals(1, permission.requestCount)

    flow.userClosedFeature()
    permission.returnFromSystem(PermissionEvidence.Granted)

    assertEquals(0, camera.startCount)
    assertEquals(0, flow.attachedPhotoCount)
}
```

Helpers/flow methods là skeleton cần hiện thực. Assertion quan trọng là không start session sau owner đã đóng, dù grant thay đổi hợp lệ cho lần dùng sau. Không chỉ kiểm UI không visible vì native camera vẫn có thể đã bị mở ẩn.

### 13.5. Test double shutter và duplicate terminal

Một scenario điều khiển:

```text
Previewing -> user taps shutter twice
Expect one capture request token
Deliver native success twice for same token
Expect one artifact transition to Reviewing
User confirms twice
Expect one attachment relation and one canonical result
```

Guard ở UI giúp UX, nhưng repository unique/idempotency bảo vệ commit nếu event lặp. Test unit kiểm effect count, repository integration kiểm relation count. Không dùng debounce trên nút làm cơ chế duy nhất chống duplicate.

### 13.6. Swift authorization policy test

```swift
func testDeniedOffersSettingsWithoutRequestingAgain() {
    let policy = CameraPermissionPolicy()
    let decision = policy.decide(
        authorization: .denied,
        userIntentIsActive: true
    )
    XCTAssertEqual(decision, .offerSettingsOrSkip)
}

func testRestrictedDoesNotPromiseSettingsCanGrantAccess() {
    let policy = CameraPermissionPolicy()
    let decision = policy.decide(
        authorization: .restricted,
        userIntentIsActive: true
    )
    XCTAssertEqual(decision, .explainRestrictionOrSkip)
}
```

`CameraPermissionPolicy` là pure policy người học hiện thực từ decision table, không phải type của AVFoundation. Device test vẫn phải xác minh adapter đọc `.denied/.restricted` đúng; không ép restricted thật bằng cách thay user settings ngoài quyền của nhóm test.

## 14. Device execution và ma trận 40 ca

### 14.1. Environment record

```text
PROJECT: FieldLog Photo
APP BUILD / COMMIT:
PLATFORM / OS / DEVICE:
CAMERA SDK / FRAMEWORK VERSIONS:
SELECTED LENS / HARDWARE:
INITIAL PERMISSION STATE:
REQUEST HISTORY METADATA:
PRIVACY TOGGLE / RESTRICTION IF APPLICABLE:
FOREGROUND / SCENE / ACTIVITY STATE:
ACCOUNT / NOTE FIXTURE:
STORAGE FREE SPACE / ARTIFACT ROOT CLASS:
SCREEN READER / FONT SCALE / ORIENTATION:
```

Không ghi serial/account cá nhân hoặc ảnh thật. Reset permission/test app data chỉ trong môi trường test được kiểm soát; ghi exact reset action vì reinstall/clear data/Settings revoke không luôn có cùng lịch sử.

### 14.2. Quyền và UX (CAM-01…CAM-10)

| Mã | Tình huống | Expected |
| --- | --- | --- |
| CAM-01 | Launch app, chỉ đọc note | Không prompt/session camera |
| CAM-02 | Chọn Chụp ảnh khi chưa hỏi | Một request đúng ngữ cảnh |
| CAM-03 | Grant | Recheck rồi configure nếu owner active |
| CAM-04 | Deny | Note giữ, không session start, có không-ảnh |
| CAM-05 | Hủy rationale | Không tăng system request count |
| CAM-06 | Android rationale=true | Explain trước request do user tiếp tục |
| CAM-07 | Android rationale=false sau history | Không auto loop; Settings/skip theo policy |
| CAM-08 | iOS denied | Không giả prompt mới, Settings/skip |
| CAM-09 | iOS restricted | Giải thích restriction, không hứa cấp được |
| CAM-10 | Unknown authorization | Không truy cập, diagnostic/fallback |

### 14.3. Settings và capability (CAM-11…CAM-20)

| Mã | Tình huống | Expected |
| --- | --- | --- |
| CAM-11 | Mở Settings rồi không đổi | Recheck, state không giả granted |
| CAM-12 | Cấp lại trong Settings | Có thể mở preview theo intent, không tự chụp |
| CAM-13 | Revoke khi app background | Resume/restart không dùng snapshot cũ |
| CAM-14 | One-time grant hết hiệu lực | Recheck, không coi grant bền vững |
| CAM-15 | Auto-reset/restriction policy thay đổi | Degrade an toàn theo evidence hiện tại |
| CAM-16 | Không camera/lens phù hợp | NoDevice đúng selector, fallback |
| CAM-17 | Camera đang bận | Busy/error, note giữ, retry có kiểm soát |
| CAM-18 | Android privacy toggle | Không map ảnh đen thành denial mù |
| CAM-19 | Setup input/output fail | Không session half-ready, cleanup |
| CAM-20 | Device-specific capture error | Safe code, retry/skip, không crash giả |

### 14.4. Capture và artifact (CAM-21…CAM-30)

| Mã | Tình huống | Expected |
| --- | --- | --- |
| CAM-21 | Chụp ảnh fixture | Staging/review đúng note/request |
| CAM-22 | Double shutter | Một request active |
| CAM-23 | Duplicate success callback | Một terminal/review artifact |
| CAM-24 | User retake | Artifact cũ bỏ theo policy, gate lại |
| CAM-25 | User discard | Không attachment rỗng, note giữ |
| CAM-26 | Confirm hai lần | Một relation local |
| CAM-27 | Disk full/write fail | Không false saved/attached |
| CAM-28 | File invalid/zero-byte | Verify fail, không attach |
| CAM-29 | Orientation/lens change | Preview/output/review đúng policy |
| CAM-30 | Relaunch sau accepted | File/metadata đọc lại được |

### 14.5. Lifecycle, scope và accessibility (CAM-31…CAM-40)

| Mã | Tình huống | Expected |
| --- | --- | --- |
| CAM-31 | Rotation khi prompt pending | Không launch lần hai, correlation đúng |
| CAM-32 | Đóng feature trước grant callback | Không late start camera |
| CAM-33 | Background/lock khi preview | Stop/pause theo policy, không capture nền |
| CAM-34 | Background khi capture | Kết quả được fence/stage đúng, chưa auto attach |
| CAM-35 | Interruption/end | Disabled/recheck/resume đúng, không denial giả |
| CAM-36 | Đổi note trước ảnh trả về | Không gắn vào note mới |
| CAM-37 | Đổi account trước ảnh trả về | Không cross-account attach/view |
| CAM-38 | Process termination/relaunch | Không restore native handle/capture tự động |
| CAM-39 | TalkBack/VoiceOver + font lớn | Rationale/skip/settings/review thao tác được |
| CAM-40 | Repeated open/close | Session/listener/delegate không tích lũy |

Các ca **CAM-01…CAM-40** là thiết kế, mặc định NOT_RUN. Một số như restricted, auto-reset hoặc system termination có thể cần test setup/exploratory; nếu điều kiện không xảy ra thì NOT_REPRODUCED, nếu thiếu môi trường thì BLOCKED. Không gọi fake result là DEVICE PASS.

### 14.6. Bằng chứng cho một ca

```text
TEST ID / RUN ID:
INITIAL NATIVE AUTHORIZATION EVIDENCE:
EXACT USER / HARNESS ACTION:
FEATURE / CAPTURE TOKEN (SYNTHETIC):
REQUEST / SESSION START COUNT:
NATIVE RESULT / ERROR CATEGORY:
NOTE ID / REVISION BEFORE-AFTER:
ARTIFACT / ATTACHMENT COUNT:
PERMISSION RECHECK RESULT:
OBSERVED UI / ACCESSIBILITY:
RESOURCE COUNT AFTER CLOSE:
RESULT: PASS / FAIL / NOT_RUN / BLOCKED / NOT_REPRODUCED
EVIDENCE LINKS / LIMITATION:
```

Một screenshot Denied không chứng minh note/body giữ hay session count bằng 0. Dùng store assertion, adapter trace và UI evidence đúng claim. Trạng thái PASS chỉ sau execution thật, không điền từ expected trong tài liệu.

## 15. Bài tập A–H trước khi xem phần tự đối chiếu

Các nhánh độc lập, dùng dữ liệu tổng hợp. Với mỗi nhánh, nộp snapshot/evidence hiện tại, quyết định UI, side effect bị cấm và test assertion. Không cộng số lần request hoặc generation giữa các nhánh.

### 15.1. Bài A — Rationale false có hai nghĩa

Thiết bị Android báo CAMERA denied, shouldShowRationale=false. App chưa có metadata request history đáng tin. Một developer kết luận user đã chọn “không hỏi lại” rồi ẩn hoàn toàn nút camera. Hãy chỉ ra thông tin còn thiếu, policy phù hợp và cách kiểm initial-request case.

### 15.2. Bài B — Cấp quyền nhưng không có camera sau

Permission granted; `DEFAULT_BACK_CAMERA`/device lookup camera sau không có, nhưng máy có camera trước. UI hiện “Bạn đã từ chối quyền”. Thiết kế lại authorization/availability và quyết định lens fallback. Nếu sản phẩm bắt buộc camera sau, thông báo nào phù hợp?

### 15.3. Bài C — Late grant sau khi đóng

User mở flow ảnh cho NOTE-CAM-07, system prompt còn pending. User rời flow theo transition được app/hệ thống cho phép; sau đó callback grant trả về. Code callback gọi start camera ngay và giữ indicator dù không còn preview. Thiết kế token/guard và expected session count.

### 15.4. Bài D — Settings return không đổi quyền

iOS denied, user bấm Mở Cài đặt rồi quay lại không đổi gì. App thấy callback open URL thành công và tự mở camera. Hãy phân biệt URL-open result với authorization và viết thứ tự recheck/UX.

### 15.5. Bài E — Capture thành công, DB fail

Ảnh đã ghi vào app staging và user chọn Dùng ảnh này. File được promote nhưng attachment transaction fail do disk I/O. UI vẫn báo “Đã gắn ảnh”. Nêu state đúng, recovery/cleanup cần thiết và evidence để không xóa nhầm accepted file khác.

### 15.6. Bài F — Double callback và account switch

Capture C1 thuộc ACCOUNT-A/NOTE-CAM-07 generation 8. User login ACCOUNT-B generation 9, C1 trả success hai lần. Callback đọc currentAccount=B và attach file vào note đang mở. Chỉ ra hai invariant fail và vị trí đặt guard/idempotency.

### 15.7. Bài G — Feed đen trên Android

Permission vẫn granted, preview đen sau khi camera privacy toggle tắt. Nhóm muốn kiểm mọi pixel đen rồi đổi authorization thành denied. Phân tích lỗi suy luận và UX/test đúng cho nhánh này.

### 15.8. Bài H — Chuyển nhánh sang vị trí

Product chỉ cần điền vị trí hiện tại gần đúng khi user bấm một lần, không tracking nền. Một implementation xin fine + background location ngay launch và không cho lưu note nếu user chọn approximate. Thiết kế scope quyền nhỏ hơn, state cần tách và fallback.

## 16. Phần tự đối chiếu

### 16.1. Bài A

False không đủ phân biệt lần đầu và những trạng thái không hiện rationale khác. Đọc grant hiện tại, dùng request-history metadata chỉ hỗ trợ UX và không khẳng định permanent denial. Initial user intent có thể launch request đầu; sau đó không auto loop, có Settings/skip theo policy.

Test ít nhất hai tổ hợp cùng denied/false nhưng history khác, và một case history được restore/không đáng tin. Side effect bị cấm là start camera trước grant hoặc vô hiệu hóa toàn app chỉ vì một tín hiệu mơ hồ.

### 16.2. Bài B

Authorization là granted, availability là không có lens đã chọn. Nếu UX cho phép, offer camera trước và nói rõ thay đổi; nếu bắt buộc camera sau, thông báo không có camera phù hợp và tiếp tục không ảnh/draft theo policy.

Không gợi người dùng cấp lại quyền đã có. Test selector/hardware matrix và message code, không chỉ Boolean permission. Báo “không có camera nào” cũng sai nếu mới kiểm một selector.

### 16.3. Bài C

Invalidate feature generation khi đóng; callback chỉ cập nhật permission knowledge và không tiếp tục intent stale. Trước bind/start kiểm token, owner active và grant mới. Expected late-start count bằng 0, attachment count bằng 0, note còn nguyên.

Không cần giả prompt OS có API cancel để đạt điều này. Cancel best effort và scope fence là hai cơ chế khác nhau; preview biến mất không tự chứng minh native session chưa bị mở.

### 16.4. Bài D

Open URL chỉ nói yêu cầu mở Settings được xử lý, không nói camera authorized. Khi scene active, đọc `authorizationStatus(for:.video)` rồi kiểm scope/intent. Nếu vẫn denied, giữ Settings/skip UI, không request loop và không configure.

Test open-settings return unchanged, grant-after-settings và feature-closed-before-return riêng. Expected không có auto capture trong cả ba nhánh.

### 16.5. Bài E

Artifact đang ACCEPTING/FAILED hoặc recoverable state được chốt, chưa ATTACHED. Không báo thành công local trước transaction/reference hoàn tất. Journal/reconciliation xác định file đã promote thuộc action nào, có row/reference nào tồn tại và còn được dùng không.

Giữ đường thử lưu lại idempotent hoặc discard có xác nhận/policy. Không dọn bằng cách xóa cả thư mục ảnh khi một metadata commit fail. Evidence gồm asset ID, request ID, scope, file existence/verify và relation count.

### 16.6. Bài F

Fail account/note scope isolation và at-most-once terminal/attachment. Callback mang immutable C1 token, kiểm generation/account/note trước review/attach; repository serialize fence với commit và unique relation theo asset/capture identity.

Duplicate callback bị settle/ignore sau lần đầu theo state machine. File cũ được isolate/discard theo scope A policy, không xuất hiện trong B. Client token không thay backend authorization nếu ảnh được upload sau này.

### 16.7. Bài G

Một cảnh tối thật có thể đen; feed không cung cấp quyền authority. Giữ grant theo OS snapshot, phân loại runtime/capability và hướng dẫn kiểm camera access/privacy toggle, thử lại hoặc không ảnh.

Device test toggle có evidence OS/device, permission snapshot và session output. Không dùng pixel heuristic để tự thay state denied hoặc cố đổi API nhằm vượt toggle.

### 16.8. Bài H

Chỉ xin foreground location theo capability cần thiết sau user action. Approximate có thể đủ nếu requirement chấp nhận; background không thuộc use case một lần. Tách authorization, service enabled, accuracy, data freshness và fix availability.

Fallback nhập địa điểm thủ công hoặc bỏ vị trí theo policy, giữ note. Không khóa toàn bộ app vì user không cho precise khi nghiệp vụ không cần. Nhánh vị trí cần native tests riêng, không được coi camera tests đã chứng minh location.

## 17. Nếu chọn nhánh vị trí thay cho camera

Đề cho phép camera **hoặc** vị trí. Nhánh chính đã hoàn thành thiết kế camera; bảng sau giúp người học đổi project có chủ ý, không copy permission enum rồi cho rằng location chỉ đổi tên API.

| Trục | Camera ảnh tĩnh | Vị trí một lần |
| --- | --- | --- |
| User intent | Thêm ảnh minh chứng | Điền vị trí hiện tại |
| Authorization | Camera access | Foreground/when-in-use, accuracy policy |
| Availability | Hardware/lens/session | Location services/provider/fix |
| Runtime state | Preview/capture/review | Requesting fix/received/timeout |
| Data quality | File decode/orientation | Accuracy radius, age, source phù hợp |
| Fallback | Note không ảnh/picker nếu mở rộng | Nhập địa điểm thủ công/không vị trí |
| Background | Không camera nền | Không tracking nền trong scope một lần |

Trên Android, coarse/approximate và fine/precise phải được xét theo requirement và OS/target. Trên iOS, authorization when-in-use/always và reduced/full accuracy là những chiều khác nhau. Location services tắt không đồng nghĩa app bị denied; cached location cũ không tự là fix hiện tại.

Nếu triển khai nhánh này, chốt accuracy/freshness threshold có đơn vị và lý do sản phẩm, timeout, cancellation và one-shot unsubscribe. Không giữ location stream chạy sau khi đã điền note. Việc cần precise hoặc temporary full accuracy phải được giải thích theo native contract hiện hành; không xin Always/background để phòng tương lai.

Bài camera không cung cấp code location hoàn chỉnh. Người học chọn location cần thay adapter/test matrix tương ứng, đọc đúng SDK docs của version mục tiêu và báo rõ phạm vi. Một nhóm không thể nộp camera demo rồi ghi mọi trạng thái location đã PASS.

## 18. Sai lầm thường gặp và chẩn đoán

| Sai lầm | Dấu hiệu | Sửa đúng boundary |
| --- | --- | --- |
| Hỏi quyền lúc launch | User đọc note vẫn bị prompt | User intent just-in-time |
| Cache granted vĩnh viễn | Revoke xong vẫn mở camera | Native recheck mỗi operation/resume |
| False rationale = permanent deny | Lần đầu bị đưa Settings | Evidence + policy có uncertainty |
| Denied = hardware fail | Message yêu cầu quyền dù granted | Tách auth/availability/session |
| Auto request ở recomposition | Prompt/effect lặp | Reducer + one-shot effect/pending state |
| Settings callback = grant | Quay lại chưa đổi vẫn start | Recheck khi active |
| Restricted hứa user sửa được | UX đi vào ngõ cụt | Giải thích restriction/fallback |
| Mọi capture error thành denial | Người dùng cấp lại vô ích | Error taxonomy/native diagnostics |
| Activity/View giữ trong singleton | Leak/late preview | Feature owner, dispose đúng |
| UnbindAll tùy tiện | Camera feature khác bị dừng | Chỉ release use cases sở hữu |
| startRunning trên UI thread | UI treo khi mở camera | Serialized capture executor |
| Không retain photo delegate | Request không hoàn tất ổn định | Pending map theo ID, terminal cleanup |
| Capture success tự attach | User cancel vẫn có ảnh | Review + explicit confirm |
| Double tap chống bằng UI thôi | Duplicate relation vẫn có | Coordinator guard + repository unique |
| Callback đọc current note | Ảnh gắn nhầm note/account | Immutable token + transactional fence |
| File trong cache coi là durable | Relaunch ảnh mất | Storage lifetime/protocol rõ |
| Pixel đen = permission denied | Cảnh tối bị chặn sai | Native authority, runtime UX |
| Chỉ test fake permission | Chưa thấy OS prompt/lifecycle | Adapter/device evidence |
| Chỉ test granted happy path | Denial/settings/race fail | Matrix đủ nhánh |
| Test chưa chạy ghi PASS | Không có build/device evidence | NOT_RUN/BLOCKED đúng trạng thái |

Khi triage, bắt đầu với token, native snapshot, session count và note/attachment count trước-sau. Screenshot giúp UX review, nhưng một preview đã đóng không chứng minh delegate/session đã release; một label “Đã lưu” không chứng minh file/DB commit.

## 19. Milestones, deliverables và tiêu chí hoàn thành

### 19.1. Các mốc triển khai

| Mốc | Đầu ra review được | Exit condition |
| --- | --- | --- |
| M0 | Scope camera, permission/capability table | Không quyền thừa, fallback rõ |
| M1 | Pure reducer và fake gateways | Deny/cancel/late callback tests đúng |
| M2 | Android permission + CameraX | Device prompt/preview/capture/failure evidence |
| M3 | iOS authorization + AVFoundation | Device authorization/session/delegate evidence |
| M4 | Artifact review/accept/discard | File/reference/idempotency đúng |
| M5 | Lifecycle/Settings/scope races | Không late access/cross-scope attach |
| M6 | Accessibility/device matrix | Task hoàn tất trên targets đã chốt |
| M7 | Report/demo/limits | Expected và observed tách rõ |

### 19.2. Bộ nộp

1. Brief và state inventory bốn trục.
2. Android/iOS permission decision tables, gồm các trạng thái không cấp quyền.
3. Code native adapters, coordinator và token contract.
4. Artifact review/attach protocol và local assertions.
5. Ma trận CAM-01…CAM-40 có execution status mỗi target.
6. Trace permission request/session/capture/attachment counts.
7. Evidence Settings unchanged/grant/revoke, cancel và late result.
8. Accessibility/device environment record.
9. Defect ledger và known limitations.
10. Demo note vẫn dùng được khi camera không được phép.

### 19.3. Rubric

| Tiêu chí | Trọng số | Evidence |
| --- | ---: | --- |
| Permission modeling và UX | 25% | Native evidence, rationale/settings/skip |
| Native camera/session integration | 25% | CameraX/AVFoundation, interruption/cleanup |
| Artifact và scope correctness | 20% | Review/commit/token/idempotency |
| Testing và device coverage | 20% | Matrix, fault scripts, observed results |
| Documentation/demo | 10% | Decision tables, limits, reproducibility |

Hard gates: không truy cập camera khi chưa có quyền hiện tại; không mất note vì denial/cancel; không tự attach chưa confirm; không ảnh/callback vượt note/account scope; không false attached khi file/reference chưa an toàn; có fallback thao tác được. Điểm tổng không bù một hard gate fail.

### 19.4. Demo đề xuất

Demo lần đầu deny và tiếp tục không ảnh; lần sau cho thấy rationale/Settings theo platform thật; cấp quyền, chụp tờ giấy CAM-07, retake rồi accept một ảnh; đóng/mở lại đọc attachment; cuối cùng chạy controlled late callback sau scope change. Ghi rõ phần nào DEVICE, phần nào SIMULATED.

Các snippets, **40 ca CAM** và **8 bài tập A–H** là thiết kế học tập chưa thực thi. Người học cần pin SDK/toolchain, hoàn thiện helper/error isolation, build Android/iOS và lưu evidence trước khi tuyên bố prototype hoàn thành. Content QA chuyên môn thuộc bước tiếp theo của quy trình.

Một tích hợp camera đạt yêu cầu khi quyền được hỏi đúng lúc, lựa chọn từ chối được tôn trọng, session chỉ sống trong scope cho phép và ảnh chỉ trở thành dữ liệu nghiệp vụ sau quyết định/lưu local rõ ràng. Chính các nhánh denied, Settings return, interruption và callback muộn mới cho thấy tính năng đã xử lý quyền đầy đủ đến đâu.
