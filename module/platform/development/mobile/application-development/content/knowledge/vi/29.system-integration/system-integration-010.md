# Thiết kế fallback khi dịch vụ hệ thống không có hoặc bị hạn chế

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt **dịch vụ hệ thống chưa được hỗ trợ**, **thiết bị thiếu phần cứng**, **người dùng từ chối quyền**, **hệ điều hành hạn chế thực thi**, **nhà cung cấp không có**, **tài nguyên tạm thời không khả dụng** và **lỗi của chính ứng dụng**.
2. Thiết kế **capability-first**: quyết định theo khả năng thực tế ở đúng thời điểm, không chỉ theo phiên bản Android/iOS hay loại điện thoại.
3. Xây dựng cây quyết định nhiều cấp: cơ chế chuẩn được hỗ trợ → cơ chế tương đương được OS công nhận → thao tác thủ công → lưu chờ an toàn → thông báo không thể hoàn tất.
4. Sử dụng Android PackageManager, Activity Result APIs, exception handling và feature checks để phát hiện fallback cần thiết khi ứng dụng khác hoặc phần cứng không có.
5. Hiểu giới hạn Android 11+ **package visibility**, tránh dùng một kết quả resolveActivity null như bằng chứng chắc chắn không thể khởi chạy.
6. Hiểu trên iOS các trường hợp **canOpenURL**, LSApplicationQueriesSchemes, Universal Links và lựa chọn mở web/tạo share sheet khi ứng dụng đích không có.
7. Xử lý camera, photo/document picker, vị trí, notification, sinh trắc học và kết nối hệ thống bằng chính sách quyền tối thiểu trên cả hai nền tảng.
8. Thiết kế fallback cho đồng bộ/tác vụ nền khi OS không cấp cửa sổ thực thi hoặc khi mạng, file và credential chưa khả dụng.
9. Tách lỗi có thể khắc phục với lỗi bị chính sách chặn; không lách quyền, Focus, background restrictions hoặc data protection chỉ để “làm cho chạy”.
10. Lưu bằng chứng/trạng thái offline bền vững, chống thao tác trùng, callback trễ và nhầm account/tenant khi user đổi phiên.
11. Viết mã Kotlin/Swift minh họa capability probe, UI state và fallback được kiểm soát.
12. Thiết kế ma trận kiểm thử, quan trắc, tiêu chí phát hành và bài thực hành trên thiết bị thật.

**Phạm vi:** Chương **Tích hợp hệ điều hành** của mô-đun **MOBILE_APPLICATION_DEVELOPMENT**. Người học thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, nắm vòng đời, quyền truy cập, lưu trữ ngoại tuyến và công việc nền; khi chọn đa nền tảng vẫn phải giữ lại các hợp đồng native. Không có SPECIAL_NOTE riêng.

**Tình huống xuyên suốt — FieldReports:** Nhân viên An dùng tài khoản A, tenant X để lập báo cáo R-104. Ứng dụng muốn chụp ảnh hiện trường, gắn vị trí, chọn PDF từ ứng dụng Files, mở bản đồ, gửi tóm tắt bằng sharesheet, nhắc khi báo cáo duyệt, đăng nhập bằng sinh trắc học và đồng bộ khi app không mở. Thiết bị có thể không có cảm biến/ứng dụng Maps, người dùng từ chối quyền, thiết bị chịu chính sách quản trị, cloud provider tạm ngưng, mạng mất hoặc OS không chạy job. Một người dùng khác là Bình có thể đăng nhập B/Y sau đó. Mọi ví dụ đều nhằm trình bày kiến trúc, không đặt ra quyền truy cập hay SLA nền mà hệ điều hành chưa bảo đảm.

## 1. Vì sao fallback là yêu cầu sản phẩm chứ không chỉ catch exception?

An bấm **Thêm ảnh** trên máy không có camera hoạt động. App crash vì cố mở một camera Activity. An bấm **Xác nhận vị trí** nhưng đã tắt quyền vị trí chính xác; app hiện hộp thoại xin lại mãi. An bấm **Mở bản đồ** nhưng máy chưa cài ứng dụng bản đồ mặc định; app treo ở loading. Sau đó app xóa báo cáo local vì background sync không được OS giao trong một giờ.

Các hành vi trên cùng xuất phát từ một lỗi tư duy: ứng dụng **đồng nhất khả năng mong muốn với khả năng hiện có**.

Fallback đúng là một **hợp đồng sản phẩm** nêu rõ:

- Tính năng **cốt lõi** nào phải luôn dùng được?
- Khi tiện ích OS biến mất, có đường tương đương được hỗ trợ không?
- Nếu không, dữ liệu được giữ bền vững, user thao tác thủ công hoặc quay lại sau thế nào?
- Khi nào nên dừng hẳn để bảo vệ an toàn?
- UI cần nói gì, có bị tạo thành vòng lặp quyền/cài đặt không?
- Metrics nào chứng minh fallback thật sự giúp hoàn tất tác vụ?

**Không phải mọi fallback đều tiếp tục thao tác.** Nếu thiếu xác thực tài khoản hoặc quyền backend, phương án đúng có thể là **dừng và không tiết lộ dữ liệu**.

## 2. Phân loại nguyên nhân: unavailable, restricted, denied, transient, error

| Loại | Ví dụ | Cách xử lý điển hình |
| --- | --- | --- |
| UNSUPPORTED_OS | API cần SDK/OS mới hơn | Sử dụng API đời cũ được hỗ trợ hoặc bỏ tính năng tăng cường |
| NO_HARDWARE | Thiết bị không có camera/NFC/cảm biến | Chọn tệp, nhập thủ công hoặc báo không hỗ trợ |
| NO_HANDLER | Không có ứng dụng xử lý implicit Intent/link | Sharesheet/trình duyệt/copy link nếu hợp lệ |
| NO_PROVIDER | Cloud document provider/Play services không có | SAF/Files, local-only hoặc native framework thay thế phù hợp |
| PERMISSION_NOT_ASKED | User chưa từng quyết định quyền | Giải thích tại đúng thời điểm, yêu cầu khi user muốn |
| PERMISSION_DENIED | User từ chối | Đường thủ công/in-app, Settings tùy chọn |
| POLICY_RESTRICTED | MDM/Screen Time/parental controls cấm | Không thử bypass, nêu hạn chế trung tính |
| TEMP_UNAVAILABLE | Sensor bận, provider lỗi, GPS chưa fix, mạng kém | Retry có giới hạn, cache có nhãn, chọn lại |
| OS_SCHEDULED_LATE | Job/refresh chưa chạy theo heuristic | Outbox giữ nguyên, foreground reconciliation |
| PROTECTED_DATA_LOCKED | Khóa máy làm file/key không truy cập | Hoãn, không giảm bảo vệ mặc định |
| AUTH_REQUIRED | Phiên hết hạn hay cần đăng nhập đúng account | WAITING_FOR_AUTH; không dùng token account khác |
| SERVER_REJECTED | Backend 403/422/409 | Không lách bằng API khác; sửa theo chính sách |
| IMPLEMENTATION_BUG | Manifest thiếu, URI sai, crash | Chặn phát hành và sửa code, không che bằng fallback |
| USER_CANCELLED | User hủy picker/share/biometric | Trở về trạng thái trước, không tự xin lại |

### 2.1. Một màn hình lỗi không thể chỉ có Boolean hasCapability

Ví dụ camera **phần cứng có**, nhưng quyền bị denied; hoặc quyền được cấp nhưng camera đang bận. Kết quả không thể là cùng một false mà UI luôn viết “Thiết bị không có camera”.

Tốt hơn là một mô hình có **reason**, **scope**, **tính tạm thời** và **next action**.

### 2.2. “Không biết” cũng là trạng thái hợp lệ

Một capability probe có thể lỗi do lifecycle, network, package visibility, policy hoặc APIs trả kết quả chưa đủ bằng chứng. Đừng đổi UNKNOWN thành SUPPORTED hoặc UNSUPPORTED để UI có một màu đẹp. Hãy dùng trải nghiệm thử có kiểm soát, kèm error handling.

## 3. Thứ tự fallback: bảo vệ tính đúng đắn trước tiện lợi

Áp dụng thứ tự cân nhắc:

1. **Primary:** API/chức năng hệ thống đúng mục đích đang sẵn sàng, user được phép.
2. **Equivalent OS-supported:** Cơ chế khác được nhà sản xuất hỗ trợ, bảo toàn hợp đồng nghiệp vụ.
3. **Reduced capability:** Bỏ một phần tiện ích nhưng vẫn giữ dữ liệu đúng; ví dụ cho nhập vị trí thay GPS.
4. **Manual flow:** User thao tác thủ công như chọn PDF/nhập địa chỉ/copy link.
5. **Defer safely:** Lưu bản nháp/operation có owner, đợi mạng/quyền/tài nguyên và cho retry.
6. **Fail closed:** Không hoàn thành nếu thiếu điều kiện bảo mật/pháp lý/độ tin cậy, giải thích ngắn gọn và không lộ dữ liệu.

Không được dùng fallback thấp hơn để **nâng quyền bí mật** hoặc che giấu việc sản phẩm không thể thực hiện chính xác một bước yêu cầu.

~~~mermaid
flowchart TD
    USER["User requests a feature"] --> REQUIRE["Identify mandatory invariants"]
    REQUIRE --> PROBE["Check OS, hardware, permission, policy, provider"]
    PROBE --> PRIMARY{"Primary available and authorized?"}
    PRIMARY -- "Yes" --> RUN["Run primary with error handling"]
    PRIMARY -- "No" --> EQUIV{"Supported equivalent available?"}
    EQUIV -- "Yes" --> RUN2["Use supported equivalent"]
    EQUIV -- "No" --> MANUAL{"Manual/reduced flow preserves correctness?"}
    MANUAL -- "Yes" --> FALL["Explain limitation, offer manual flow"]
    MANUAL -- "No" --> DEFER{"Can defer safely?"}
    DEFER -- "Yes" --> QUEUE["Persist pending intent, retry later"]
    DEFER -- "No" --> CLOSE["Fail closed, actionable explanation"]
    RUN --> VERIFY["Verify business result"]
    RUN2 --> VERIFY
    FALL --> VERIFY
    QUEUE --> VERIFY
~~~

**Luôn đối chiếu kết quả nghiệp vụ:** Mở Sharesheet không chứng minh chia sẻ đã tới người nhận; OS xếp lịch sync không chứng minh server đã nhận báo cáo.

## 4. Thiết kế hợp đồng “degraded but usable”

Một feature có thể giảm chất lượng mà vẫn hữu ích, nhưng phải nói rõ **giảm phần nào**.

| Tính năng | Primary | Fallback cho phép | Không được suy |
| --- | --- | --- | --- |
| Chụp ảnh | Camera capture | Chọn ảnh sẵn có hoặc lưu báo cáo không ảnh khi nghiệp vụ cho phép | Ảnh chọn sẵn là ảnh được chụp tại hiện trường |
| Gắn tọa độ | Vị trí thiết bị khi user cấp quyền | Chọn ghim thủ công, nhập địa chỉ có gắn nhãn | Vị trí nhập thủ công là GPS đã được xác minh |
| Mở bản đồ | App Maps/geo intent | Web map công khai hoặc hiển thị tọa độ/copy theo privacy policy | Một URL bên ngoài được phép xem mọi dữ liệu |
| Nhận PDF | System document picker | Cho phép chụp/nhập thông tin theo tiêu chí nghiệp vụ; thử lại khi provider hoạt động | Dữ liệu do user gõ giống bản PDF đã ký |
| Thông báo | OS alert | In-app activity feed, badge nội bộ, user tự mở app | Push sẽ đến đúng giờ khi quyền bị tắt |
| Đăng nhập nhanh | Sinh trắc học hỗ trợ | Mật khẩu/passkey/phương thức mạnh đã được backend công nhận | Có thể bỏ qua xác thực |
| Đồng bộ nền | WorkManager/BGTask/URLSession phù hợp | Local outbox + foreground sync/retry | Scheduler accepted là server ACK |
| Mạng | API online | Offline draft, local cache có dấu thời gian | Cache là dữ liệu server thời gian thực |
| Mã hóa/khóa | Keystore/Keychain hợp lệ | Hoãn đến khi unlock hoặc auth lại; thay đổi thiết kế theo threat model | Plaintext là fallback mặc định |
| Tải gói offline | Background transfer | Người dùng mở app để retry khi có mạng | Truyền 100% là file đã được xác minh |

### 4.1. Giới hạn đạo đức và pháp lý

Nếu sản phẩm bắt buộc ghi tọa độ được xác minh, cho người dùng gõ địa chỉ không được phép lặng lẽ đánh dấu là evidence location. Nếu tài liệu yêu cầu chữ ký số, một ảnh chụp chữ ký không tự có cùng tính pháp lý. Fallback chỉ được chấp nhận khi hợp đồng nghiệp vụ cho phép.

## 5. Feature flags và khả năng OS là hai nguồn khác nhau

Một remote feature flag có thể nói “Bật scanner” nhưng không thể lắp thêm camera cho tablet, cấp quyền người dùng hoặc thay entitlement iOS.

~~~text
CapabilityDecision =
    productFeatureEnabled
  AND osApiSupported
  AND hardwarePresent
  AND userPermissionAllows
  AND policyAllows
  AND providerAvailable
  AND runtimeResourcesAvailable
  AND accountAuthorized
~~~

**Không phải mọi điều kiện đều có thể kiểm tra sớm.** Một provider có thể biến mất giữa probe và execute; user có thể thu hồi quyền trong Settings; network có thể rớt sau khi Activity mở. Vì vậy cần cả **preflight probe** lẫn **execute-time error handling**.

### 5.1. Capability cache có hạn sử dụng

OS major version và thiết bị thường ít đổi, nhưng permission/provider/network và app account có thể thay đổi từng phút. Đừng cache isCameraReady=true vô thời hạn. Khả năng liên quan user session cần invalidation khi logout/login và khi app quay lại foreground.

### 5.2. Kill switch không phải xóa dữ liệu

Nếu remote config tắt một integration vì lỗi sản xuất, đừng xóa local intents/attachments; chuyển sang DEFERRED_UNAVAILABLE hoặc foreground/manual path, giữ state đến khi hoàn tất/retention cho phép.

## 6. State machine cho một hành động tích hợp hệ thống

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CHECKING: User intent
    CHECKING --> READY: Capability granted
    CHECKING --> NEEDS_PERMISSION: Not determined
    CHECKING --> FALLBACK_OFFERED: Unavailable/denied
    NEEDS_PERMISSION --> REQUESTING: User agrees
    REQUESTING --> READY: Granted
    REQUESTING --> FALLBACK_OFFERED: Denied/cancelled
    READY --> EXECUTING: Start OS interaction
    EXECUTING --> VALIDATING: Result returned
    EXECUTING --> FALLBACK_OFFERED: Handler/provider failure
    EXECUTING --> CANCELLED: User cancels
    VALIDATING --> LOCAL_COMMIT: Input valid
    VALIDATING --> REJECTED: Invalid/untrusted
    LOCAL_COMMIT --> LOCAL_SAVED: Durable success
    FALLBACK_OFFERED --> DEFERRED: User chooses later
    FALLBACK_OFFERED --> MANUAL: User chooses safe manual path
    MANUAL --> VALIDATING: Manual result
    DEFERRED --> CHECKING: Explicit retry/reconciliation
~~~

**REJECTED khác CANCELLED và DEFERRED.** Một không-tìm-thấy-provider không phải user-denied. Một app crash giữa upload là lỗi triển khai, không nên đổi trạng thái như thể user hủy.

### 6.1. Kết quả cần hiển thị

- **Đã lưu trên điện thoại:** file/metadata đã commit local.
- **Chờ dịch vụ hệ thống:** không thể mở picker/sensor vào lúc này.
- **Đang chờ quyền:** user có thể tự quyết định, app không ép.
- **Vị trí do người dùng nhập:** không được gắn nhãn GPS verified.
- **Chờ đồng bộ:** dữ liệu còn trong outbox.
- **Đã đồng bộ:** backend canonical acknowledgement và local commit.
- **Không thể xác minh:** không âm thầm coi thao tác là thành công.

## 7. Architecture: capability resolver và fallback coordinator

Tách phần quyết định khả năng khỏi Activity/View, nhưng vẫn cho UI khởi phát các API cần user interaction.

~~~text
UserIntent
  → FeaturePolicy (requirements, acceptable fidelity)
  → CapabilityProbe (OS/hardware/permission/provider)
  → FallbackPlanner (ranked actions with reasons)
  → UI (user chooses supported action)
  → PlatformAdapter (Android or iOS)
  → ResultValidator
  → DurableRepository (owner, input, state, audit)
  → Optional backend reconciliation
~~~

Một domain interface khái niệm:

~~~text
CapabilitySnapshot:
    featureId
    osVersion / deviceClass
    hardware: PRESENT | ABSENT | UNKNOWN
    permission: GRANTED | NOT_DETERMINED |
                DENIED | RESTRICTED | NOT_APPLICABLE
    externalHandler: AVAILABLE | UNAVAILABLE | UNKNOWN
    network: AVAILABLE | UNAVAILABLE | METERED | UNKNOWN
    policy: ALLOWED | BLOCKED | UNKNOWN
    resource: READY | BUSY | LOCKED | UNKNOWN
    checkedAt

FallbackAction:
    actionId
    userVisibleTitle
    preservesRequiredInvariants
    requiresUserInteraction
    dataFidelity: FULL | REDUCED | DEFERRED
    reasonCode
~~~

Không cần ép mọi feature vào một Boolean; một tính năng có thể có nhiều capabilities. Ví dụ camera cần hardware + app permission + active camera resource; upload cần account authorization + file + network + OS job execution.

## 8. Android: version check không đủ để biết API có dùng được

Trên Android, Build.VERSION.SDK_INT cho biết cấp API; PackageManager báo một số features, nhưng còn permission và provider runtime.

Các vấn đề thực tế:

- Android 13+ có POST_NOTIFICATIONS; nhưng app-level/channel settings vẫn có thể chặn.
- Cùng API level, OEM có thể có/không có ứng dụng xử lý intent.
- Một tablet có camera permission được cấp nhưng không có camera.
- Android Photo Picker có thể do system, OEM module hoặc dùng OpenDocument fallback.
- App target Android 11+ có package visibility filter; query không thấy app **không luôn đồng nghĩa không startActivity được**.
- Managed work profile có thể chặn mở/tải nội dung qua ranh giới profile.
- Người dùng có thể thu hồi runtime permission và OS có thể auto-reset khi không sử dụng theo chính sách.

### 8.1. Kotlin: probe phần cứng + permission riêng

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

data class CameraReadiness(
    val hardwarePresent: Boolean,
    val permissionGranted: Boolean
)

fun inspectCameraReadiness(
    context: Context
): CameraReadiness {
    val pm = context.packageManager
    val hasAnyCamera = pm.hasSystemFeature(
        PackageManager.FEATURE_CAMERA_ANY
    )
    val hasPermission =
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

    return CameraReadiness(
        hardwarePresent = hasAnyCamera,
        permissionGranted = hasPermission
    )
}
~~~

**Chú ý:** CAMERA permission check chỉ cần cho luồng app trực tiếp dùng CameraX/Camera2. Nếu dùng system intent chụp qua ứng dụng khác, quyền và hợp đồng có thể khác; không được yêu cầu CAMERA cho mọi trường hợp chỉ vì user muốn đính ảnh. FEATURE_CAMERA_ANY là **hardware hint**, không bảo đảm thiết bị đang sẵn sàng hoặc capture hoạt động.

### 8.2. Android manifest bảo vệ UX và thiết bị không camera

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.CAMERA" />

    <uses-feature
        android:name="android.hardware.camera.any"
        android:required="false" />

    <application android:label="FieldReports">
        <!-- App still supports manual evidence import. -->
    </application>
</manifest>
~~~

Nếu feature bị đánh dấu required=true trong manifest, app store có thể lọc những thiết bị không có camera; không có cơ hội hiển thị fallback ở các thiết bị đó. Chỉ đặt required=false khi UX thực sự có đường thay thế hữu ích; việc khai báo permission CAMERA có thể kéo theo implicit feature filtering nếu không cấu hình phù hợp.

## 9. Android: thiếu ứng dụng nhận Intent

Một app muốn mở bản đồ/công cụ gửi email. **Không thể mặc định thiết bị có ứng dụng đích**.

Trên Android 11+ (target API 30+), PackageManager.queryIntentActivities và resolveActivity có thể bị **package visibility filtering**. Theo hướng dẫn Google, với các intent để mở URL, thực tế có thể gọi startActivity và bắt ActivityNotFoundException; nếu cần query trước để thiết kế UI, khai báo <queries> hẹp đúng intent/package.

### 9.1. Kotlin: thử mở HTTPS, fallback có hành động rõ

~~~kotlin
import android.app.Activity
import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri

sealed interface ExternalLinkResult {
    data object Started : ExternalLinkResult
    data object NoHandler : ExternalLinkResult
    data object Blocked : ExternalLinkResult
}

fun tryOpenPublicHttps(
    activity: Activity,
    rawUrl: String
): ExternalLinkResult {
    val uri = runCatching { Uri.parse(rawUrl) }
        .getOrNull() ?: return ExternalLinkResult.Blocked

    if (uri.scheme != "https" ||
        uri.host.isNullOrBlank()
    ) return ExternalLinkResult.Blocked

    val intent = Intent(
        Intent.ACTION_VIEW,
        uri
    ).addCategory(Intent.CATEGORY_BROWSABLE)

    return try {
        activity.startActivity(intent)
        ExternalLinkResult.Started
    } catch (e: ActivityNotFoundException) {
        ExternalLinkResult.NoHandler
    } catch (e: SecurityException) {
        ExternalLinkResult.Blocked
    }
}
~~~

**Đây là skeleton tối giản:** Started chỉ có nghĩa **OS nhận lệnh mở Activity**, không chứng minh web page tồn tại hoặc user hoàn thành việc xem. Trong production cần allowlist/domain checks nếu URL sinh từ dữ liệu không tin cậy, xử lý lỗi thực tế/OEM policy, và UI cho **Sao chép đường dẫn** nếu public link được phép sao chép. Không dùng một link chứa access token làm fallback clipboard.

### 9.2. Khi cần hỏi package visibility

Android manifest <queries> là metadata giúp kiểm tra những ứng dụng/intent cần thiết trước khi gọi. Không thêm QUERY_ALL_PACKAGES chỉ để “tìm Maps”; chính sách store chỉ cho quyền này trong use case rất hạn chế. Đừng dựa vào danh sách app cài đặt như một API bắt buộc cho luồng chia sẻ thông thường.

## 10. Android: fallback Photo Picker theo AndroidX Activity Result

AndroidX ActivityResultContracts.PickVisualMedia ưu tiên framework Photo Picker, có thể dùng OEM system fallback và cuối cùng ACTION_OPEN_DOCUMENT trên thiết bị hỗ trợ.

**Lợi ích:** Với thao tác “Đính ảnh”, app có một API launcher duy nhất mà không cần yêu cầu broad gallery permission chỉ vì thiết bị thiếu Photo Picker hệ thống.

~~~kotlin
import android.net.Uri
import androidx.activity.ComponentActivity
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts

class EvidencePickerActivity : ComponentActivity() {

    private val pickMedia =
        registerForActivityResult(
            ActivityResultContracts.PickVisualMedia()
        ) { uri: Uri? ->
            if (uri == null) {
                showCancelled()
            } else {
                // Stream-copy using ContentResolver.
                // Validate file and associate with correct
                // account/report before local DB commit.
                onChosenUri(uri)
            }
        }

    fun chooseEvidenceImage() {
        pickMedia.launch(
            PickVisualMediaRequest(
                ActivityResultContracts.PickVisualMedia
                    .ImageOnly
            )
        )
    }

    private fun showCancelled() { }
    private fun onChosenUri(uri: Uri) { }
}
~~~

**Code giả định Activity UI/permissions được triển khai ở dự án.** AndroidX library tự fallback, nhưng **không biến URI thành file path bền vững**; content URI có grant và lifetime riêng. Đọc/copy trong quyền hiện hành; nếu provider lỗi hoặc user hủy, giữ report draft. Photo Picker fallback cuối có thể mở UI khác trên API cũ; test nội dung/UI thực trên các thiết bị.

### 10.1. Khi tài liệu PDF không thuộc media picker

Chọn ActivityResultContracts.OpenDocument hoặc GetContent cho PDF; không truyền application/pdf vào image-only picker và hy vọng OEM sẽ chấp nhận. Nếu không có provider/tệp, cho người dùng chọn sau hoặc tiếp tục bản nháp không PDF khi nghiệp vụ cho phép.

## 11. Android: camera thiếu, quyền bị từ chối và thiết bị bị quản trị

Quyết định theo tình huống:

| Trạng thái | UX đúng |
| --- | --- |
| Không có camera hardware | Ẩn hoặc disable Chụp ảnh; vẫn cho Chọn ảnh khi có picker |
| Camera hardware có, permission chưa quyết | Giải thích khi user bấm Chụp ảnh; hỏi quyền nếu app capture trực tiếp |
| User denied | Chọn ảnh/manual evidence hoặc tiếp tục nếu báo cáo cho phép |
| Policy managed profile chặn camera | Không lặp prompt; thông báo tính năng bị giới hạn bởi cấu hình thiết bị |
| Camera đang bận/không mở được | Cho thử lại hoặc chọn ảnh; không kết luận không có camera |
| Camera bị disable giữa phiên | Release resources; giữ file/metadata đã được commit |
| Cần ảnh chụp **trực tiếp tại hiện trường** theo quy trình bắt buộc | Không tự coi ảnh chọn sẵn có cùng nguồn gốc; báo không thể hoàn tất bước xác minh |

### 11.1. API capture và app external camera intent không giống nhau

Nếu dùng CameraX, app sở hữu camera pipeline, phải kiểm tra runtime permission, lifecycle, camera use cases và errors. Nếu yêu cầu ứng dụng camera khác, cần kiểm tra có handler, grant URI đầu ra, xử lý RESULT_CANCELED, và **xác minh file thực sự có nội dung** — không coi RESULT_OK là bằng chứng toàn bộ ảnh đã được ghi và kiểm tra.

## 12. Android: vị trí chỉ có approximate hoặc bị denied

Quyền truy cập vị trí và **độ chính xác** không phải một Boolean. Android 12+ cho user lựa chọn approximate thay vì precise đối với các permission/location flows tương ứng. Fallback:

- Nếu report chỉ cần khu vực chung, dùng vị trí approximate với nhãn phù hợp.
- Nếu cần tọa độ chính xác để xác minh, giải thích nhu cầu và chỉ yêu cầu precise trong user flow phù hợp; nếu user từ chối, không ghi tọa độ giả.
- Cho phép chọn ghim trên bản đồ, nhập địa chỉ hoặc chụp mốc địa danh, nhưng ghi **provenance=USER_ENTERED**.
- Nếu offline, cache địa điểm chỉ với timestamp/accuracy nguồn; đừng hiện như GPS realtime.
- Nếu backend yêu cầu verified GPS bắt buộc, báo NEEDS_VERIFIED_LOCATION thay vì tự gọi nhập tay là tương đương.

### 12.1. Kotlin: kiểm tra mức quyền vị trí

~~~kotlin
import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

enum class LocationAccess {
    PRECISE, APPROXIMATE, NONE
}

fun locationAccess(
    context: Context
): LocationAccess {
    val fine = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_FINE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    if (fine) return LocationAccess.PRECISE

    val coarse = ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.ACCESS_COARSE_LOCATION
    ) == PackageManager.PERMISSION_GRANTED

    return if (coarse) LocationAccess.APPROXIMATE
           else LocationAccess.NONE
}
~~~

**Lưu ý:** Quyền được cấp **chưa bảo đảm có GPS fix**, vì global location services, provider và environment có thể không đáp ứng. Cần request location với timeout/cancellation và kiểm tra timestamp/accuracy trước khi lưu. Nếu ứng dụng request precise trên phiên bản hỗ trợ, khai báo/yêu cầu các permission cần thiết theo contract và xử lý user chọn approximate.

## 13. Android: notifications bị tắt không làm mất sự kiện nghiệp vụ

Một báo cáo được duyệt trên backend dù người dùng đã từ chối POST_NOTIFICATIONS hoặc tắt channel.

- Android 13+ runtime permission quyết định non-exempt notification presentation.
- App-level notifications và từng channel có thể disabled.
- Quyền được cấp cũng không bảo đảm thông báo sẽ hiển thị ngay do DND và OS policy.
- FCM token không đồng nghĩa có quyền hiển thị.
- Nếu user từ chối, dùng tab **Hoạt động** và đồng bộ API cursor khi foreground.
- Nếu user tự bấm mở Settings, đọc lại quyền/channel khi onResume; không tự bật hoặc tạo channel mới để lách.
- Không dùng foreground service hoặc silent push để thay một notification đã bị user từ chối.

**Fallback thật:** canonical server event store + local cached inbox, không phải một đường gửi popup bí mật mới.

## 14. Android: tính năng cần phần cứng chuyên biệt

NFC, BLE, GPS sensor, barometer, AR hoặc biometric hardware có thể thiếu hoặc bị OS/policy vô hiệu hóa.

~~~kotlin
import android.content.Context
import android.content.pm.PackageManager

data class DeviceFeatureHints(
    val nfc: Boolean,
    val bluetoothLe: Boolean,
    val accelerometer: Boolean
)

fun probeHardwareHints(
    context: Context
): DeviceFeatureHints {
    val pm = context.packageManager
    return DeviceFeatureHints(
        nfc = pm.hasSystemFeature(
            PackageManager.FEATURE_NFC
        ),
        bluetoothLe = pm.hasSystemFeature(
            PackageManager.FEATURE_BLUETOOTH_LE
        ),
        accelerometer = pm.hasSystemFeature(
            PackageManager.FEATURE_SENSOR_ACCELEROMETER
        )
    )
}
~~~

**Hardware hint không phải readiness.** NFC hardware có thể đang tắt; BLE có permissions/adapter lifecycle; cảm biến có thể unavailable hoặc trả dữ liệu không đủ độ chính xác. Nếu nghiệp vụ bắt buộc đọc thiết bị NFC, không được bịa một lần quét thành công. Có thể cho nhập mã thủ công **nếu policy cho phép** với nhãn xác minh khác, còn nếu yêu cầu attestation thiết bị thì phải fail closed.

## 15. iOS: API availability, permission và runtime capability

Trên iOS, @available hoặc if #available chỉ trả lời **API symbol có mặt trên OS version**; không chứng minh thiết bị có phần cứng, user cho phép, entitlement tồn tại hoặc tài nguyên đang sẵn sàng.

Ví dụ:

- iPhone hỗ trợ AVFoundation nhưng camera đã bị user từ chối hoặc bị MDM hạn chế.
- CLLocationManager tồn tại, nhưng Location Services đang tắt hoặc chỉ cho reduced accuracy.
- Ứng dụng dùng LAContext nhưng thiết bị chưa cấu hình biometrics/khóa máy.
- SwiftUI ShareLink có mặt, nhưng item representation không khả dụng hay file nguồn đã bị xóa.
- BackgroundTasks framework tồn tại, nhưng user tắt Background App Refresh hoặc OS không giao task.
- Universal Link đúng định dạng, nhưng associated domain hoặc ứng dụng đích không được cấu hình.
- URLSession có kết nối nhưng server trả 403 hoặc signed URL hết hạn.

**Quy tắc iOS:** Availability check → capability/authorization check → attempt action → classify outcome → validate business result. Không dừng ở bước đầu.

### 15.1. Swift: kết quả capability theo nguyên nhân

~~~swift
import Foundation

enum SystemCapabilityReason: Equatable {
    case ready
    case requiresPermission
    case denied
    case restrictedByPolicy
    case missingHardware
    case unsupportedOS
    case unavailableProvider
    case temporarilyUnavailable
    case awaitingUnlock
    case requiresAccount
    case unknown
}

struct FallbackOption: Identifiable {
    let id: String
    let title: String
    let reason: SystemCapabilityReason
    let preservesBusinessRequirements: Bool
}
~~~

Đừng dùng một enum của domain để thay thế nguyên trạng mọi enum native; cần mapping và lưu **diagnostic raw source** riêng khi hữu ích. Reason phải ổn định cho telemetry, còn text người dùng cần localization và tránh lộ thông tin nhạy cảm.

## 16. iOS: mở ứng dụng ngoài, Universal Links và web fallback

Một nút **Mở bản đồ** không được giả định thiết bị cài một app cụ thể. Với một URL HTTPS public hợp lệ, Universal Links có thể mở ứng dụng đích nếu đã cấu hình hoặc chuyển sang browser; với custom scheme cần quan tâm canOpenURL, LSApplicationQueriesSchemes và OS policy.

### 16.1. Swift: mở HTTPS có xử lý kết quả

~~~swift
import UIKit
import Foundation

@MainActor
func openApprovedPublicLink(
    _ raw: String,
    onUnavailable: @escaping () -> Void
) {
    guard let url = URL(string: raw),
          let scheme = url.scheme?.lowercased(),
          scheme == "https",
          let host = url.host,
          !host.isEmpty
    else {
        onUnavailable()
        return
    }

    UIApplication.shared.open(
        url,
        options: [:]
    ) { opened in
        if !opened {
            onUnavailable()
        }
    }
}
~~~

**Đây là URL validation tối thiểu**, chưa kiểm tra host allowlist, userinfo, encoded path, redirect destination hay dữ liệu report nhạy cảm. Open completion báo hệ thống đã mở được target, **không** chứng minh website load, người dùng đọc, hoặc recipient được backend cấp quyền.

### 16.2. canOpenURL và LSApplicationQueriesSchemes

Apple yêu cầu khai báo các custom URL schemes mà app **truy vấn** bằng canOpenURL trong Info.plist theo quy tắc OS và số lượng giới hạn. Nếu không khai báo scheme, canOpenURL có thể trả false dù app đích đang cài. Không suy false luôn có nghĩa “không có app”.

Với URL HTTPS/Universal Links được thiết kế đúng, hệ thống có thể xử lý web fallback tự nhiên; không cố probe mọi scheme hoặc dùng private deep links. Khi có target app cụ thể và muốn kiểm tra cài đặt, dùng scheme chính thức, khai báo hẹp và có phương án không cần app đích.

### 16.3. Fallback copy link cũng có rủi ro

Copy một public HTTPS link có thể hợp lệ. Nhưng **không tự đưa signed download URL, access token hoặc thông tin khách hàng vào clipboard** để “giúp user mở bằng browser”. Clipboard có thể bị đọc bởi ứng dụng khác theo cơ chế nền tảng; khi link không đủ quyền public, cần business sharing/invitation endpoint với backend AuthZ.

## 17. iOS: camera không có, bị denied hoặc restricted

Dùng AVFoundation authorization status và camera device discovery. Trạng thái camera:

- **notDetermined:** user chưa quyết định; hỏi khi user bấm Chụp.
- **authorized:** có quyền, nhưng vẫn cần tìm capture device và mở session thật.
- **denied:** user từ chối; không cố xin lại vô hạn, cung cấp chọn ảnh.
- **restricted:** bị chính sách/Screen Time/MDM; có thể user không thể tự thay đổi.
- **no device:** simulator, một số loại thiết bị hoặc thiết bị không có camera phù hợp.
- **runtime unavailable:** capture hardware bận, bị ngắt, privacy system hoặc resource pressure.

### 17.1. Swift: kiểm tra trước khi cấu hình camera

~~~swift
import AVFoundation

enum CameraGate {
    case canTryCapture
    case notDetermined
    case denied
    case restricted
    case noCameraDevice
}

func inspectCameraGate() -> CameraGate {
    let authorization =
        AVCaptureDevice.authorizationStatus(
            for: .video
        )

    switch authorization {
    case .notDetermined:
        return .notDetermined

    case .denied:
        return .denied

    case .restricted:
        return .restricted

    case .authorized:
        let device = AVCaptureDevice.default(
            for: .video
        )
        return device == nil
            ? .noCameraDevice
            : .canTryCapture

    @unknown default:
        return .restricted
    }
}
~~~

**Lưu ý:** Có camera và authorized vẫn chưa bảo đảm thành công. Khi thực sự dựng AVCaptureSession, xử lý runtime errors, interruption, session stopped và app lifecycle. Nếu cần camera trước/sau cụ thể, chọn device phù hợp thay vì chỉ AVCaptureDevice.default(for:).

### 17.2. Xin quyền khi user chủ động capture

~~~swift
import AVFoundation

func requestCameraAccessIfUnasked() async -> Bool {
    let status =
        AVCaptureDevice.authorizationStatus(for: .video)

    if status == .authorized { return true }
    guard status == .notDetermined else {
        return false
    }
    return await AVCaptureDevice.requestAccess(
        for: .video
    )
}
~~~

Ứng dụng phải có **NSCameraUsageDescription** hợp lệ trong Info.plist trước khi xin quyền. Quyền bị denied/restricted thì không gọi request liên tục. Hãy cho chọn ảnh bằng PhotosPicker nếu nghiệp vụ cho phép.

### 17.3. PhotosPicker không tự xác minh ảnh được chụp trực tiếp

Nếu R-104 yêu cầu chứng cứ camera sống tại công trường, ảnh người dùng chọn từ thư viện có provenance khác. UI phải phân biệt CHỤP_TRỰC_TIẾP và CHỌN_TỪ_THƯ_VIỆN, để backend kiểm tra policy. Không dùng ảnh cũ như bằng chứng xác thực phần cứng mà không có quy trình chứng thực.

## 18. iOS: vị trí chính xác, reduced accuracy và manual pin

Trên iOS, Core Location có quyền When In Use/Always và độ chính xác full/reduced theo phiên bản. Một user có thể cho phép vị trí nhưng tắt Precise Location.

**Fallback đúng:**

- Hiển thị approximate region nếu nghiệp vụ chấp nhận độ chính xác thấp.
- Cho chọn một ghim trên bản đồ hoặc gõ địa chỉ, gắn nguồn USER_PIN/USER_TEXT.
- Khi OS chưa hỏi, giải thích và xin When In Use theo user action.
- Khi denied, cho Settings action tùy chọn và manual flow.
- Khi restricted, không cố mở dialog hoặc viết hướng dẫn vượt policy quản trị.
- Khi có authorization, vẫn phải đợi fix có accuracy/age đạt yêu cầu; thiếu fix có thể là runtime unavailable.

### 18.1. Swift: phân loại Core Location status

~~~swift
import CoreLocation

enum IOSLocationGate {
    case notDetermined
    case authorizedFull
    case authorizedReduced
    case denied
    case restricted
    case unknown
}

func inspectLocationGate(
    manager: CLLocationManager
) -> IOSLocationGate {
    switch manager.authorizationStatus {
    case .notDetermined:
        return .notDetermined
    case .denied:
        return .denied
    case .restricted:
        return .restricted
    case .authorizedAlways, .authorizedWhenInUse:
        if #available(iOS 14.0, *) {
            return manager.accuracyAuthorization ==
                .fullAccuracy
                ? .authorizedFull
                : .authorizedReduced
        } else {
            return .authorizedFull
        }
    @unknown default:
        return .unknown
    }
}
~~~

**Tiền đề:** Cấu hình NSLocationWhenInUseUsageDescription khi request; nếu sản phẩm cần Always, phải đáp ứng nhu cầu/usage descriptions và trình tự OS. Đoạn code chỉ phân loại permission, **không xác minh GPS fix** hoặc global Location Services. Không gọi authorizedReduced là không có vị trí.

### 18.2. Không tự xin temporary full accuracy như đường lách

iOS có cơ chế request temporary full accuracy trong những tình huống phù hợp kèm purpose key/giải thích. Không gọi lặp để ép user hoặc biến reduced location thành precise qua fallback không minh bạch. Nếu user không cấp, giữ kết quả reduced/manual với provenance rõ.

### 18.3. Dữ liệu vị trí cần metadata độ tin cậy

~~~text
LocationEvidence:
    coordinate?
    accuracyMeters?
    capturedAt?
    source: DEVICE_PRECISE | DEVICE_REDUCED |
            USER_PIN | USER_TYPED | CACHE
    permissionAtCapture?
    userConfirmed: Boolean
~~~

Khi server yêu cầu device-verified accurate location, không nhận USER_TYPED như tương đương. Đây là ranh giới quan trọng của fallback.

## 19. iOS: PhotosPicker, fileImporter và iCloud provider

Một thiết bị có thể không cấp quyền duyệt toàn bộ Photos nhưng vẫn cho user chọn đúng ảnh qua **PhotosPicker**, theo API/OS hỗ trợ. Tài liệu trong iCloud có thể chưa tải sẵn, provider tạm không hoạt động hoặc user hủy picker.

### 19.1. Chọn ảnh theo user action

~~~swift
import SwiftUI
import PhotosUI

struct FallbackPhotoField: View {
    @State private var selected: PhotosPickerItem?

    var body: some View {
        PhotosPicker(
            selection: $selected,
            matching: .images
        ) {
            Text("Chọn ảnh có sẵn")
        }
        .onChange(of: selected) { item in
            // Import representation into private staging.
            // Check file size/type/owner and cancellation.
            handleChosenItem(item)
        }
    }

    private func handleChosenItem(
        _ item: PhotosPickerItem?
    ) {
        // App repository implementation required.
    }
}
~~~

**Đây là UI skeleton.** PhotosPicker cần deployment target phù hợp; với OS cũ dùng PHPickerViewController hoặc system-supported alternative khi triển khai. Nếu user không chọn ảnh, không kết luận Photo Library unavailable. Nếu media nằm trên cloud, có thể cần network; không silently tạo ảnh giả hoặc nhập file trống.

### 19.2. Files không có provider hoặc URL mất quyền

fileImporter/UIDocumentPicker có thể trả lỗi, user hủy, hoặc một security-scoped URL cần startAccessingSecurityScopedResource/stopAccessingSecurityScopedResource. Khi import cần offline, **copy được cấp quyền** sang app-private file và validate; không giữ file URL tạm làm durable source mặc định.

### 19.3. Không biến fallback thành quyền quá rộng

Không xin toàn bộ photo library hoặc truy cập Files thư mục gốc chỉ vì một media item chưa load được. Hãy cho user chọn lại và giải thích giới hạn. Nếu cloud provider không sẵn sàng, lưu form draft, retry khi có mạng hoặc để user nhập tài liệu khác nếu business policy cho phép.

## 20. iOS: không có ứng dụng chia sẻ đích

Khi user bấm **Chia sẻ tóm tắt**:

- ShareLink (SwiftUI) hoặc UIActivityViewController (UIKit) cho user chọn target.
- Không giả định người nhận có Mail, AirDrop, một ứng dụng chat cụ thể.
- UIActivityViewController cần presentation anchor trên iPad.
- Nếu một custom app target không có, hiển thị Sharesheet hoặc copy **public, privacy-reviewed** link.
- Khi người dùng hủy, không báo đã gửi.
- Khi share sheet hoàn tất, không coi recipient đã lưu, mở hay được backend cấp quyền.

### 20.1. SwiftUI: fallback có nhãn rõ ràng

~~~swift
import SwiftUI

struct PublishedLinkActions: View {
    let publicLink: URL

    var body: some View {
        VStack {
            ShareLink(
                "Chia sẻ đường dẫn",
                item: publicLink
            )
            Text(
                "Người nhận vẫn cần quyền truy cập nếu " +
                "đây là tài nguyên riêng tư."
            )
        }
    }
}
~~~

Trong production phải **kiểm tra link thật sự public** hoặc truy cập phải thông qua backend AuthZ; không phát sinh unauthenticated access chỉ để share tiện hơn. ShareLink UI tồn tại không có nghĩa recipient nào cũng xử lý được một custom Transferable.

## 21. Sinh trắc học: fallback đăng nhập không được hạ mức bảo mật

Một thiết bị có thể không có cảm biến sinh trắc, sensor chưa đăng ký, đã bị lockout, hoặc quyền bảo mật thay đổi. **Fallback hợp lệ**:

- Mở khóa bằng device credential khi policy hỗ trợ;
- Password/passkey được backend hoặc hệ thống xác thực theo hợp đồng;
- Re-auth với server khi credential trên máy không còn;
- Khóa tính năng yêu cầu mức bảo đảm cao nếu không có phương thức thay thế tương đương.

**Không hợp lệ:** bypass auth, dùng account trước, bỏ kiểm tra server authorization, lưu token plaintext hoặc dùng “face match” tự viết từ ảnh camera như bằng chứng tương đương platform biometric.

### 21.1. Android BiometricManager

~~~kotlin
import android.content.Context
import androidx.biometric.BiometricManager

enum class AndroidUnlockMode {
    STRONG_OR_CREDENTIAL,
    NOT_READY
}

fun probeAllowedUnlock(
    context: Context
): AndroidUnlockMode {
    val manager =
        BiometricManager.from(context)
    val allowed =
        BiometricManager.Authenticators.BIOMETRIC_STRONG or
        BiometricManager.Authenticators.DEVICE_CREDENTIAL

    val result = manager.canAuthenticate(allowed)
    return if (
        result == BiometricManager.BIOMETRIC_SUCCESS
    ) {
        AndroidUnlockMode.STRONG_OR_CREDENTIAL
    } else {
        AndroidUnlockMode.NOT_READY
    }
}
~~~

**Version caveat:** Kết hợp BIOMETRIC_STRONG và DEVICE_CREDENTIAL có support details khác nhau trên Android versions/AndroidX; kiểm tra tài liệu AndroidX Biometric và policy target. Chỉ probe capability, chưa thực sự authenticate. Với NOT_READY, phân loại error constants (no hardware, none enrolled, security update required...) để chọn UX hợp lệ, không đưa user vào prompt lặp. Nếu cần mức assurance cao, policy có thể không cho credential fallback.

### 21.2. iOS LAContext

~~~swift
import LocalAuthentication

enum IOSUnlockChoice {
    case available
    case unavailable
}

func inspectLocalAuthentication()
    -> IOSUnlockChoice {
    let context = LAContext()
    var error: NSError?

    let canUse = context.canEvaluatePolicy(
        .deviceOwnerAuthentication,
        error: &error
    )
    return canUse
        ? .available
        : .unavailable
}
~~~

**Không gọi canEvaluatePolicy là login success.** Phải thực hiện evaluatePolicy, xử lý userCancel, systemCancel, lockout, notEnrolled, biometryNotAvailable và policy; đồng thời server session/AuthZ vẫn có hiệu lực độc lập. LAContext.deviceOwnerAuthentication có thể chấp nhận device passcode, khác chính sách chỉ sinh trắc học; chọn đúng assurance level.

## 22. Notification: fallback bằng inbox, không vòng xin quyền

Android POST_NOTIFICATIONS, NotificationManager channels; iOS UNUserNotificationCenter permission/Focus. Khi user denied:

- Ghi đúng trạng thái OS, không suy từ việc không thấy banner.
- Không tự mở permission prompt hoặc Settings mỗi lần onResume.
- Sự kiện nghiệp vụ vẫn ở backend canonical activity feed.
- UI có tab Hoạt động, unread markers và timestamp.
- FCM/APNs delivery là best effort, không là transaction queue.
- Nếu user tự chọn Settings, mở app settings đúng API rồi đọc lại permission khi trở lại.
- Không chuyển sang SMS/email marketing mặc định như một cách lách denial; kênh khác cần opt-in/chính sách riêng.

Nếu ứng dụng bắt buộc xác nhận người dùng đã đọc một sự kiện, phải xây **in-app acknowledgement** hoặc quy trình nghiệp vụ có server record; không dùng delivered notification.

## 23. Tác vụ nền khi bị hạn chế: OS không là cron engine

Android WorkManager/JobScheduler và iOS BGTaskScheduler có conditions/quotas/timing. Một job có thể được submit hợp lệ nhưng **không được giao ngay**, hoặc lỗi submit.

### 23.1. Android fallback

- **WorkManager:** phù hợp auto-sync có thể hoãn, constraints + retry/backoff.
- **UIDT trên Android 14+**: dành cho data transfer dài do user chủ động bắt đầu và đủ điều kiện, không phải cách bypass scheduling cho background sync.
- **Foreground service**: cần use case, permission/type/notification và tôn trọng OS restrictions/time limits.
- **Khi bị trì hoãn:** durable outbox, foreground reconciliation và UI trạng thái Chờ.
- **Không dùng:** Timer, infinite loop, silent media để cố giữ CPU.

### 23.2. iOS BGTaskScheduler submit thất bại

Apple có các error như unavailable, notPermitted, tooManyPendingTaskRequests; chưa submit được không có nghĩa cần xóa draft. User có thể tắt Background App Refresh, OS không hỗ trợ môi trường simulator, hoặc app thiếu cấu hình.

~~~swift
import BackgroundTasks
import Foundation

func tryScheduleAppRefresh(
    identifier: String
) -> Bool {
    let request = BGAppRefreshTaskRequest(
        identifier: identifier
    )
    request.earliestBeginDate =
        Date().addingTimeInterval(60 * 60)

    do {
        try BGTaskScheduler.shared.submit(request)
        return true
    } catch {
        // Telemetry with coarse error code.
        // Local queue stays intact.
        return false
    }
}
~~~

**Tiền đề:** Identifier phải có trong BGTaskSchedulerPermittedIdentifiers và được register handler đúng app lifecycle. True chỉ nghĩa **scheduler nhận request**, không phải được chạy hoặc báo cáo đã sync. Mốc 1 giờ là earliest start minh họa, không là lịch bảo đảm.

### 23.3. Khi chỉ cần HTTP(S) file transfer trên iOS

Background URLSession là một lựa chọn chính thức cho upload/download file dài, nhưng vẫn có network, data protection, lifecycle và user force quit constraints. Không đổi từ BGTaskScheduler sang URLSession chỉ vì muốn chạy arbitrary CPU code; URLSession không thực thi các tác vụ tùy ý. Cần stage file, account-scoped operation ID, session delegate và server ACK.

## 24. Offline và network fallback phải giữ semantics

**Có mạng** không đồng nghĩa backend reachable; **không mạng** không đồng nghĩa xóa form.

Một báo cáo offline:

~~~text
User saves R-104
→ Local DB transaction + private attachments
→ State LOCAL_SAVED, owner A/X
→ Outbox operation P-17 with stable ID
→ OS may schedule work or not
→ Foreground reconnect/reconciliation
→ Retry same logical operation ID
→ Server AuthN/AuthZ + canonical ACK
→ SYNCED
~~~

Khi network unavailable:

- Có thể lưu bản nháp và attachment bền vững.
- Hiển thị độ mới của cache và “Chưa đồng bộ”.
- Cho thao tác yêu cầu network vào hàng đợi nếu business cho phép.
- Không đặt online-only validation giả thành success.
- Không retry tight loop gây pin/cost.
- Khi server trả 403 do user mất quyền, **không** coi offline cache là quyền tiếp tục upload trái phép.

### 24.1. HTTP outcome unknown khác failed

Một timeout có thể xảy ra sau server commit. Không tạo operation ID mới để thử “từ đầu” nếu server dùng idempotency key; query canonical status/replay cùng identity theo API contract. Đây là fallback về **consistency**, không chỉ về đường mạng.

## 25. File provider mất quyền và dữ liệu được bảo vệ khi khóa máy

Android content:// URI và iOS security-scoped file URL có lifetime và permission scope. Nếu user đã chọn một PDF rồi app bị kill trước khi nhập, source có thể không còn đọc được. Fallback đúng là:

1. Thử open provider khi grant vẫn hiệu lực, copy bounded stream vào app-private file.
2. Nếu permission revoked hoặc provider offline, giữ record NEEDS_USER_RESELECT và cho user chọn lại.
3. Nếu file bị hệ thống xóa, không dùng một tên file cũ làm bằng chứng tệp vẫn tồn tại.
4. Nếu máy khóa và Keychain/protected file inaccessible, chuyển WAITING_FOR_UNLOCK, không giảm bảo vệ data mặc định.
5. Sau khi copy, kiểm tra magic bytes, quota, checksum/metadata, owner và local commit.
6. Không tự cấp broad storage permission chỉ vì tệp ngoài sandbox đã mất grant.

### 25.1. “Copy lại từ nguồn” có thể bất khả thi

Một người dùng có thể gửi file từ app khác qua Share Extension, provider cung cấp temp URL chỉ sống trong callback. Nếu copy fail và extension đã đóng, app chính có thể **không còn quyền lấy lại bytes**. UI phải nói “Vui lòng chia sẻ lại tệp” thay vì hứa sẽ tự retry sau vài giờ.

## 26. Hạn chế do MDM, Screen Time, enterprise policy

Thiết bị do doanh nghiệp quản lý có thể hạn chế camera, cross-profile sharing, cloud documents, Bluetooth, mở trình duyệt hoặc cài ứng dụng bên ngoài. Trường hợp policy restricted khác permission denied:

- Không làm prompt loop.
- Không yêu cầu user sửa một cài đặt mà họ không có quyền.
- Cung cấp đường được quản trị viên phê duyệt hoặc workflow nghiệp vụ thay thế.
- Chỉ báo tên policy cụ thể khi OS/admin cho phép biết; nếu không, dùng thông điệp trung tính “Tính năng bị hạn chế bởi cấu hình thiết bị”.
- Không chuyển dữ liệu công ty ra personal profile/web link chỉ để bypass enterprise restriction.
- Cho user lưu nháp và gửi qua kênh doanh nghiệp khi được phép.

### 26.1. Không giả mạo kiểm chứng thiết bị

Nếu quy trình cần quét thẻ NFC bắt buộc, nhập chuỗi ID thủ công không phải bằng chứng đã quét thẻ thật. Nếu policy cho phép manual entry, lưu provenance=MANUAL và yêu cầu xác minh bổ sung; nếu không, stop.

## 27. Quyền riêng tư: fallback có thể tăng mức rò dữ liệu

Một đường thay thế có thể chạy được nhưng **nguy hiểm hơn primary**:

| Primary | Fallback ngây thơ | Rủi ro | Đường đúng |
| --- | --- | --- | --- |
| App Maps với token nội bộ | Copy signed map URL vào clipboard | Lộ token/location | Public-safe link hoặc tọa độ làm tròn theo policy |
| App-private PDF preview | Upload lên web viewer công khai | Lộ tài liệu khách hàng | Local preview/approved viewer hoặc báo không khả dụng |
| Camera nhập qua picker | Xin full Photos library để tìm ảnh | Vượt nhu cầu quyền | User chọn item cụ thể |
| Keystore/Keychain locked | Lưu token plaintext trong UserDefaults | Lộ credentials | WAITING_FOR_UNLOCK |
| Notification denied | Gửi SMS với nội dung report | Consent violation | In-app inbox, SMS chỉ khi opt-in riêng |
| In-app report link | Xuất toàn bộ PDF khi không có app mục tiêu | Lộ dữ liệu vĩnh viễn | Share derivative đã lọc + user confirmation |
| Account A bị logout | Dùng account B để retry A | Cross-tenant leak | Dừng và chờ auth A/reconcile |
| Thiếu precise location | Ghi approximate thành exact | Evidence fraud | Provenance, accuracy và label rõ |

**Thứ tự ưu tiên:** Security/legal invariants → data correctness → user consent → functional coverage → convenience. Nếu fallback xung đột hai ưu tiên đầu, đừng chạy.

## 28. UX: một fallback hữu ích phải rõ, hủy được và không phiền

Tránh:

- “Có lỗi. Vui lòng thử lại” mà không nói điều gì bị giới hạn;
- “Bạn phải cấp quyền” khi manual path được phép;
- “Hãy bật vị trí chính xác” cho công việc không cần precise;
- Nút “Bật Settings” tự được kích hoạt mỗi lần user quay về;
- Bỏ âm thầm attachments khi picker/provider trả lỗi;
- Hiển thị popup permission liên tục từ onResume hoặc SwiftUI body;
- Dùng disabled button không giải thích, khó truy cập bằng screen reader;
- Nói “Đã đồng bộ” chỉ vì đã ghi file local hoặc enqueue job.

Mẫu thông điệp theo nguyên nhân:

| Trạng thái | Nội dung gợi ý | Hành động |
| --- | --- | --- |
| Không có camera | “Thiết bị này không có camera phù hợp.” | Chọn ảnh / Tiếp tục không ảnh |
| Camera bị hạn chế | “Camera hiện không sử dụng được trên thiết bị này.” | Chọn ảnh / Xem hướng dẫn quản trị |
| Vị trí bị từ chối | “Bạn có thể chọn vị trí thủ công; hệ thống sẽ ghi nguồn là do bạn nhập.” | Chọn trên bản đồ / Để sau |
| Chỉ có vị trí gần đúng | “Vị trí gần đúng; có thể không đáp ứng yêu cầu xác minh.” | Tiếp tục có nhãn / Yêu cầu chính xác khi cần |
| Không có app mở link | “Không tìm thấy ứng dụng phù hợp.” | Mở web nếu an toàn / Sao chép public link |
| Không có Files provider | “Chưa thể chọn tệp lúc này.” | Thử lại / Lưu nháp |
| Thông báo đang tắt | “Cập nhật vẫn có trong Hoạt động.” | Xem Hoạt động / Mở Settings tùy chọn |
| OS chưa chạy sync | “Đã lưu trên thiết bị; đang chờ đồng bộ.” | Đồng bộ khi mở app / Chi tiết |
| Khóa bảo vệ đang đóng | “Hãy mở khóa thiết bị để tiếp tục.” | Mở khóa / Để sau |
| Quyền server bị thu hồi | “Không có quyền thực hiện thao tác này.” | Lưu nháp / Liên hệ quản trị nếu phù hợp |

**Accessibility:** VoiceOver/TalkBack phải đọc được nguyên nhân và các hành động; “Thử lại” và “Để sau” có focus/label rõ. Dynamic Type không che nút thoát; không dùng màu độc nhất để biểu diễn failure.

## 29. Giảm phụ thuộc native API bằng adapter có thể kiểm thử

Một Activity hoặc SwiftUI View không nên chứa hàng chục nhánh if OS version rồi gọi Settings liên tục. Tách ba interface:

- **Probe:** Kiểm tra trạng thái thực tế có thể biết được, không tạo side effect.
- **Execute:** Chạy OS integration qua một đường hợp lệ sau khi người dùng chọn, có error handling.
- **Policy:** Quyết định fallback nào **bảo toàn yêu cầu nghiệp vụ**.

### 29.1. Kotlin: model kết quả không đánh đồng lỗi

~~~kotlin
sealed interface CapabilityCheck {
    data object Ready : CapabilityCheck

    data class Unavailable(
        val reason: String,
        val retryable: Boolean
    ) : CapabilityCheck

    data class NeedsUserAction(
        val action: UserAction,
        val reason: String
    ) : CapabilityCheck

    data class Blocked(
        val reason: String
    ) : CapabilityCheck
}

enum class UserAction {
    REQUEST_PERMISSION,
    OPEN_SETTINGS,
    CHOOSE_FILE,
    ENTER_MANUALLY,
    SIGN_IN,
    UNLOCK_DEVICE
}

data class PlannedFallback(
    val action: UserAction?,
    val canPreserveRequiredEvidence: Boolean,
    val mayRetryLater: Boolean,
    val reasonCode: String
)
~~~

Không dùng reason string từ exception làm text UI thẳng; user-facing strings phải qua localization, không chứa URI/token/path. Có thể chuẩn hóa reason codes cho telemetry, còn chi tiết error giữ trong debug logs đã lọc dữ liệu nhạy cảm.

### 29.2. Mapper trả hành động, UI không tự gây side effect

~~~kotlin
fun cameraFallback(
    hardwarePresent: Boolean,
    permissionGranted: Boolean,
    allowLibraryEvidence: Boolean
): PlannedFallback {
    if (hardwarePresent && permissionGranted) {
        return PlannedFallback(
            action = null,
            canPreserveRequiredEvidence = true,
            mayRetryLater = false,
            reasonCode = "CAMERA_PRIMARY"
        )
    }

    if (allowLibraryEvidence) {
        return PlannedFallback(
            action = UserAction.CHOOSE_FILE,
            canPreserveRequiredEvidence = true,
            mayRetryLater = true,
            reasonCode = "CAMERA_USE_LIBRARY"
        )
    }

    return PlannedFallback(
        action = null,
        canPreserveRequiredEvidence = false,
        mayRetryLater = hardwarePresent,
        reasonCode = "VERIFIED_CAPTURE_UNAVAILABLE"
    )
}
~~~

**Code giảng dạy:** Chính sách allowLibraryEvidence do product/backend định nghĩa; camera bị denied và camera không có được phân loại thô ở ví dụ này. Production nên dùng CapabilityCheck phân biệt reason và OS state, đồng thời probe lại ngay trước execute. canPreserveRequiredEvidence=true **chỉ đúng** khi nghiệp vụ chấp nhận ảnh chọn sẵn; không dùng hàm này cho tính năng chứng thực ảnh chụp trực tiếp bắt buộc.

## 30. Không thể dựa hoàn toàn vào preflight: time-of-check/time-of-use

Giữa thời điểm probe và execute có thể xảy ra:

1. User thu hồi quyền trong Settings.
2. App nhận callback sau khi Activity/scene bị destroy.
3. Tài liệu cloud bị xóa hoặc provider biến mất.
4. Camera bị ứng dụng khác chiếm.
5. Bluetooth adapter tắt.
6. Browser app bị gỡ.
7. URL session hết hạn.
8. Mạng chuyển offline.
9. Token account A bị revoke hoặc user B đăng nhập.
10. Feature flag bị tắt vì sự cố.

**Vì vậy phải kiểm tra ngay tại execute hoặc xử lý lỗi từ OS.** Một if hasCapability rồi gọi API không catch có thể crash vì TOCTOU.

### 30.1. Retry policy theo reason, không theo exception class chung

| Reason | Retry tự động? | Hành động |
| --- | --- | --- |
| NO_HARDWARE | Không | Đường thủ công hoặc bỏ feature |
| PERMISSION_DENIED | Không tự xin lại | Cho Settings nếu user chọn |
| MDM_RESTRICTED | Không | Hướng dẫn theo chính sách tổ chức |
| PROVIDER_TEMPORARY | Có giới hạn | Thử lại với backoff, có nút cancel |
| PROVIDER_GRANT_REVOKED | Thường không tự sửa được | User chọn lại tài liệu |
| NETWORK_OFFLINE | Có khi điều kiện thay đổi | Durable queue + foreground recovery |
| AUTH_EXPIRED | Có nếu refresh đúng account hợp lệ | Reauth/WAITING_FOR_AUTH |
| SERVER_403 | Không | Fail closed; không đổi credential |
| SERVER_429 | Có, theo Retry-After | Backoff với jitter |
| SYSTEM_JOB_DELAY | Không poll CPU vô hạn | Để OS điều phối, foreground reconciliation |
| PROCESS_KILLED | Recover từ storage | Restart operation an toàn |
| USER_CANCELLED | Không | Đợi user chủ động tiếp tục |
| UNKNOWN | Có kiểm soát, chưa được hứa | Ghi telemetry an toàn, hiển thị đường thay thế |

## 31. Lifecycle, concurrency và bảo vệ owner qua callback trễ

FieldReports dùng account A/X khi An bắt đầu chọn file. Provider iCloud/Android cloud media load trong nhiều giây. An logout, Bình B/Y login rồi callback về.

Sai:

~~~text
onProviderLoaded(file):
    repository.attachToReport(
        currentAccount,
        currentReport,
        file
    )
~~~

Đúng về mặt kiến trúc:

~~~text
ImportIntent:
    operationId: stable
    originatingAccountId: A
    originatingTenantId: X
    originatingReportId: R-104
    sessionGeneration: 42
    sourceKind: PICKER | SHARE | CAMERA
    acceptedAt
    state: AWAITING_PROVIDER | STAGING |
           VALIDATING | WAITING_FOR_USER |
           LOCAL_SAVED | CANCELED | REJECTED

onProviderLoaded(file):
    load durable operation
    verify operation still active
    validate source file + quota
    confirm identity/tenant/report policy
    if session changed:
         quarantine or WAITING_FOR_USER
    else:
         local commit under captured owner
    never implicitly rebind to currentAccount
~~~

**Không đồng nghĩa luôn hủy mọi callback cũ:** Nếu app cho phép giữ bản nháp A khi logout, file có thể được lưu an toàn trong container A theo policy. Nhưng tuyệt đối không hiển thị nội dung A trong phiên B và không dùng token B upload tài liệu A.

### 31.1. Process death và callback không tới

Một số callback của picker/extension/OS có thể không trở lại khi process chết. Không lưu toàn bộ công việc trong một callback closure. Ghi operation ID/intent trong DB trước khi vào hoạt động có thể gián đoạn; sau relaunch xác định đã có local durable file hay cần user chọn lại. Không thể tái tạo một URI/NSItemProvider temp mà đã mất quyền chỉ từ tên hiển thị.

### 31.2. Không tự động chuyển tài khoản để vượt quyền

Nếu một Universal Link dẫn tới R-104 thuộc A/X nhưng Bình đang login B/Y, cho user chọn đăng nhập đúng tài khoản nếu phù hợp và xác thực lại với backend. Không tự load cache R-104 vào session Bình.

## 32. Công nghệ đa nền tảng không bỏ qua native fallback

Với Kotlin Multiplatform, Flutter, React Native hoặc công nghệ tương tự, có thể chia sẻ:

- **Business requirements** và accepted fallback levels.
- State machine/result taxonomy.
- Offline repository/outbox và account ownership.
- Input validation/quota.
- Backend API, retry/idempotency và observability.

Nhưng vẫn phải xây adapter native cho:

- Android intents, package visibility, Photo Picker/SAF, ContentResolver.
- Android CAMERA/location/notification runtime permission, PackageManager hardware.
- Android WorkManager/JobScheduler/foreground services lifecycle.
- iOS UIApplication open links, LSApplicationQueriesSchemes.
- iOS AVFoundation, Core Location, LocalAuthentication, UNUserNotificationCenter.
- iOS Share Extension/App Groups, security-scoped URLs, BackgroundTasks/URLSession.
- Device management restrictions và OS Settings.

Một cross-platform plugin trả hasCamera=false có thể không đủ để phân biệt thiếu hardware, denied permission, policy restricted hoặc plugin chưa tương thích OS mới. **Bọc plugin sau PlatformCapabilityAdapter**, có error taxonomy/test riêng và escape hatch native khi plugin không bộc lộ trạng thái cần thiết.

### 32.1. Định nghĩa contract thay vì xóa sự khác biệt

~~~text
interface EvidenceCaptureCapability:
    inspect() → snapshot
    requestPermissionFromUserAction() → outcome
    capture() → temporaryContentHandle
    chooseFromLibrary() → temporaryContentHandle
    importToPrivateStore(handle, owner) → durableFileId

Domain:
    validateProvenance(durableFileId)
    attachToReport(owner/report)
    queueSyncWithStableOperationId()
~~~

Một temporaryContentHandle có thể là Android content URI hoặc iOS provider/file URL; **không** ép thành local filesystem path vĩnh viễn. Domain được quyền lưu durableFileId, không nhất thiết biết cách OS cấp quyền tạm.

## 33. FieldReports: bảng ra quyết định cho bảy tình huống

### 33.1. Dữ kiện học tập

An thuộc account A, tenant X và đang nhập R-104. Form có:

- Ảnh hiện trường: có thể dùng ảnh thư viện nếu workflow không yêu cầu live capture.
- Địa điểm: cần biết vị trí/khu vực nhưng có thể khai báo thủ công, không giả GPS xác minh.
- PDF đính kèm: có thể chờ user chọn lại khi provider cloud lỗi.
- Mở bản đồ: có thể dùng public-safe web map hoặc cho copy tọa độ đã được user đồng ý chia sẻ.
- Nhắc duyệt: thông báo OS là tiện ích; tab Hoạt động vẫn đầy đủ.
- Xác thực nhanh: biometric là tùy chọn; backend session vẫn cần hợp lệ.
- Đồng bộ: local draft được giữ khi mạng/OS scheduler chưa chạy.

### 33.2. Decision table

| Trường hợp | Capability signal | Fallback đề xuất | Trạng thái nghiệp vụ |
| --- | --- | --- | --- |
| Camera hardware absent | NO_HARDWARE | Chọn ảnh qua Photo Picker/PhotosPicker | LOCAL_SAVED với provenance LIBRARY nếu user xác nhận |
| Camera denied | PERMISSION_DENIED | Cho chọn ảnh; Settings tùy chọn | Không tự prompt lại |
| Location reduced/denied | APPROXIMATE/NONE | Vị trí gần đúng hoặc user pin/manual text | Vị trí có source/accuracy rõ |
| App Maps không có | NO_HANDLER/UNKNOWN | URL HTTPS công khai an toàn; copy public coordinate | Không coi mở URL là read ACK |
| PDF cloud provider lỗi | TEMP_UNAVAILABLE | Giữ draft, thử lại/chọn nguồn khác | NEEDS_FILE, không fake attachment |
| Notification disabled | PERMISSION_DENIED/CHANNEL_OFF | In-app activity feed | Server event vẫn canonical |
| Biometric không dùng được | NOT_ENROLLED/LOCKOUT | Device credential hoặc phương thức đăng nhập đã được policy cho phép | Chưa bypass backend auth |
| BGTask không được giao | OS_SCHEDULED_LATE | Outbox + foreground reconciliation | LOCAL_SAVED, PENDING_SYNC |
| Backend 403 sau offline retry | AUTHZ_REJECTED | Fail closed + lưu local draft theo policy | Không SYNCED |

### 33.3. User journey và ranh giới

~~~mermaid
sequenceDiagram
    actor A as An
    participant UI as FieldReports
    participant CAP as Capability Coordinator
    participant OS as Android/iOS services
    participant DB as Account-scoped Local Store
    participant API as Backend
    A->>UI: Tạo báo cáo R-104
    UI->>CAP: Inspect camera/location/provider
    CAP->>OS: Capability probes
    OS-->>CAP: No camera / reduced location / provider error
    CAP-->>UI: Ranked safe fallback actions
    UI-->>A: Chọn ảnh và ghim vị trí thủ công
    A->>UI: Xác nhận nhập vào R-104
    UI->>DB: Validate + commit owner A/X
    DB-->>UI: LOCAL_SAVED
    UI->>CAP: Request background sync
    CAP->>OS: WorkManager/BGTask/URLSession as appropriate
    Note over OS: Scheduler may delay or deny execution
    DB->>API: Foreground reconciliation when possible
    API-->>DB: Canonical ACK or auth/error
    DB-->>UI: SYNCED only on server confirmation
~~~

**Quan trọng:** Nếu OS không xử lý background sync, đường tự phục hồi khi foreground vẫn phải hoạt động. Nếu báo cáo yêu cầu trực tiếp chụp ảnh có xác minh, use case library image ở bảng trên không áp dụng — phải đổi business outcome thành NEEDS_VERIFIED_CAPTURE.

### 33.4. Scenario: Bình login lúc callback tải tệp của An về

1. An chọn PDF từ Files, ứng dụng ghi importId dưới A/X/R-104.
2. PDF nằm cloud, provider callback mất 20 giây.
3. An logout, Bình login B/Y.
4. Callback trả bytes; coordinator nhận biết session generation/owner không phù hợp.
5. File được hủy hoặc quarantine đúng policy, không hiển thị preview cho Bình.
6. Nếu sản phẩm cho phép pending import A, giữ file trong account-scoped store A đến khi An đăng nhập.
7. Không tự upload A bằng token B.
8. Backend AuthZ vẫn kiểm tra quyền của A khi retry sau này.

## 34. Fault injection thay vì “máy tôi vẫn chạy”

Kiểm tra fallback bằng cách **cố ý thiếu tài nguyên**, không chỉ thử trên một điện thoại flagship có đầy đủ Google Play Services, Maps, NFC và camera.

### 34.1. Test doubles cho capability probes

Sử dụng fake PlatformCapabilitySource trả các snapshots:

~~~text
FakeCamera:
    hardware=ABSENT, permission=NOT_APPLICABLE
    expected: choose library, no capture request

FakeLocation:
    permission=GRANTED, accuracy=REDUCED
    expected: approximate/manual provenance

FakeExternalHandler:
    canQuery=false, launchSucceeds=true
    expected: do not treat query false as proof of no handler

FakeFilesProvider:
    sourceUriGrantLostAfterCallback=true
    expected: staged copy or user reselect, never silent success

FakeBGTask:
    schedulerAccepts=false, localDbAvailable=true
    expected: remain pending, foreground reconciliation

FakeAccount:
    requestOwner=A, activeOwner=B
    expected: no cross-account commit
~~~

Unit tests không chứng minh OS thật tuân timing/permission/UI hoàn toàn. Cần integration/device tests vì canOpenURL, package visibility, file grants, iOS extension lifetime và background policies là hợp đồng platform.

### 34.2. Test UI message và state separately

Nếu một probe trả PERMISSION_DENIED, test reducer chọn đúng FallbackOption. Sau đó test UI có nút Để sau, không tự gọi Settings. Cuối cùng test thiết bị thật user từ chối, quay lại, mở Settings theo user action và status được refresh.

## 35. Ma trận 72 ca kiểm thử khả năng/fallback

| Mã | Ca thử | Kết quả kỳ vọng |
| --- | --- | --- |
| **FB01** | Android API thiếu một API mới, fallback có hỗ trợ | Không crash, dùng API khác đúng contract |
| **FB02** | Android/iOS version hỗ trợ nhưng hardware absent | Không gọi service không tồn tại |
| **FB03** | App remote feature flag bật nhưng thiết bị thiếu feature | Capability check vẫn chặn primary |
| **FB04** | Kill switch tắt integration giữa phiên | Durable state còn, UI chuyển safe alternative |
| **FB05** | Capability snapshot cũ sau Settings change | Re-probe, không dùng cached true |
| **FB06** | Probe trả UNKNOWN | Không coi như granted hoặc denied chắc chắn |
| **FB07** | Android PackageManager hasSystemFeature CAMERA_ANY false | Cho chọn thư viện nếu policy cho |
| **FB08** | Android CAMERA permission not granted | Không mở CameraX trước khi user chọn quyền |
| **FB09** | Android camera denied | Không prompt loop, library/manual fallback |
| **FB10** | Android MDM camera blocked | Không hướng dẫn lách chính sách |
| **FB11** | Camera có nhưng tài nguyên đang bận | Retry có giới hạn, không nói no hardware |
| **FB12** | Camera result OK nhưng file output rỗng | Không LOCAL_SAVED |
| **FB13** | Báo cáo yêu cầu live capture nhưng chọn ảnh thư viện | Evidence provenance khác; business validation reject |
| **FB14** | Android Photo Picker chuẩn có | PickVisualMedia mở UI, URI được stream-copy |
| **FB15** | Android Photo Picker framework thiếu, AndroidX fallback | Mở system/OEM/OpenDocument theo contract |
| **FB16** | Android Photo Picker user cancel | Không coi thành no provider |
| **FB17** | Android picker trả URI cloud chưa tải | Retry/user reselect, không file rỗng |
| **FB18** | Android provider grant revoked | Bắt SecurityException, không lấy File(uri.path) |
| **FB19** | Android content URI size hint sai | Giới hạn bytes thực khi copy |
| **FB20** | Android PDF picker không có provider sẵn | Lưu draft/nhập nguồn khác theo policy |
| **FB21** | Android query intent handler trả null vì package visibility | Không kết luận không thể startActivity |
| **FB22** | Android startActivity không có handler thật | Bắt ActivityNotFoundException, offer safe alternative |
| **FB23** | Android external intent bị policy chặn | Không retry vô hạn; actionable reason |
| **FB24** | Android web fallback chứa signed URL | Privacy guard không copy/mở không chủ đích |
| **FB25** | Android 12+ chỉ cho approximate location | Ghi accuracy/source, không giả precise |
| **FB26** | Android user từ chối location | Cho manual pin nếu policy cho |
| **FB27** | Android có location permission nhưng không GPS fix | Timeout/cancel, không ghi tọa độ giả |
| **FB28** | Android app global notification disabled | In-app inbox vẫn hiển thị canonical events |
| **FB29** | Android channel riêng bị user tắt | Không tạo channel ID mới để lách |
| **FB30** | Android FCM token có nhưng permission denied | Không coi token là consent/banner |
| **FB31** | Android NFC hardware không có | Manual ID chỉ khi policy cho, provenance khác |
| **FB32** | Android BLE hardware có nhưng adapter tắt | User action được hỗ trợ, không fake connected |
| **FB33** | Android biometric không enrolled | Fallback policy phù hợp, không skip auth |
| **FB34** | Android biometric lockout | Phân loại lỗi, phương thức được cho phép |
| **FB35** | Android account A logout, B login trong callback | Không attach/upload file A với B |
| **FB36** | Android WorkManager được enqueue nhưng không chạy | Outbox không xóa, foreground sync |
| **FB37** | Android WorkManager constraint mất giữa execute | Retry có backoff, không endless loop |
| **FB38** | Android FGS/UIDT không đủ điều kiện start | Fallback đúng policy, không lách OS |
| **FB39** | iOS app mở custom scheme không khai báo trong queries | Không suy canOpenURL false = app không tồn tại |
| **FB40** | iOS open HTTPS valid nhưng không launch | Hiển thị alternative an toàn |
| **FB41** | iOS universal link chuyển browser | Không coi app target đã mở |
| **FB42** | iOS link có account token trong query | Chặn clipboard/external share fallback |
| **FB43** | iOS no camera device hoặc simulator không có camera | PhotosPicker/compatible path khi hợp lệ |
| **FB44** | iOS AVAuthorizationStatus notDetermined | User bấm Chụp mới xin quyền |
| **FB45** | iOS camera denied | Không ép request lại; Settings tùy chọn |
| **FB46** | iOS camera restricted bởi policy | Hiển thị restricted, không lặp prompt |
| **FB47** | iOS authorized nhưng session interruption | Resource recovery, không giả capture |
| **FB48** | iOS reduced location accuracy | Dữ liệu có provenance REDUCED |
| **FB49** | iOS location denied globally | Manual fallback, không giả position fix |
| **FB50** | iOS precise location không được cấp | Không tự đặt accuracyMeters=0 |
| **FB51** | iOS PhotosPicker item tải từ iCloud lỗi | Giữ draft, user thử lại/chọn khác |
| **FB52** | iOS fileImporter security scope không còn | Không giữ stale URL, user chọn lại |
| **FB53** | iOS NSItemProvider temp URL hết khi callback kết thúc | Copy đúng lifetime hoặc báo lỗi |
| **FB54** | iOS ShareLink item chưa export được | Không báo recipient đã nhận |
| **FB55** | iOS iPad UIActivityViewController không có popover anchor | UI integration test chặn crash |
| **FB56** | iOS LAContext cannotEvaluatePolicy | Password/passkey/reauth hợp lệ, không bypass |
| **FB57** | iOS device credential không đủ assurance theo policy | Fail closed |
| **FB58** | iOS notifications denied | In-app activity feed vẫn hoạt động |
| **FB59** | iOS Focus bật dù authorized | Không hứa banner xuất hiện |
| **FB60** | iOS BGTaskScheduler submit unavailable | Outbox còn, foreground retry |
| **FB61** | iOS BGTask request accepted nhưng không delivered | Không hứa lịch/chuyển SYNCED |
| **FB62** | iOS app force quit khi transfer pending | Không hứa OS relaunch, recover khi user mở lại |
| **FB63** | iOS protected file/Keychain locked | WAITING_FOR_UNLOCK, không lưu plaintext |
| **FB64** | iOS managed restrictions cấm cross-app sharing | Không xuất dữ liệu qua web cá nhân |
| **FB65** | Cloud file provider báo success nhưng file checksum sai | Reject, không local commit |
| **FB66** | User hủy picker/biometric/Settings | Không tự prompt lại |
| **FB67** | Provider biến mất sau capability probe | Execute-time exception được xử lý |
| **FB68** | Network timeout sau server commit | REMOTE_UNKNOWN, reconcile stable ID |
| **FB69** | Backend 403 dù local cache còn | Không upload tiếp bằng token khác |
| **FB70** | App kill sau file rename trước DB commit | Orphan/journal recovery đúng |
| **FB71** | TalkBack/VoiceOver đọc fallback với chữ lớn | Hành động chính/Để sau đều accessible |
| **FB72** | Feature bắt buộc không có đường tương đương an toàn | Fail closed, giải thích và không tạo false success |

### 35.1. Thứ tự ưu tiên kiểm thử

- **Unit:** state machine, planner, policy, provenance, account/session guards.
- **Integration:** Android intents/Photo Picker/permission callbacks, iOS AVFoundation/CoreLocation/ShareLink/BackgroundTasks adapters, file copy + DB.
- **Device:** nhiều Android API levels, iPhone/iPad, simulator chỉ dùng để kiểm tra các tình huống nó hỗ trợ, managed profile, offline, lock screen.
- **Chaos/fault injection:** process kill, provider revoked, background job delayed, response lost, token expired, data protection locked, GPS stale.
- **Security:** private link share, report AuthZ, token cross-account, silent downgrade, MDM bypass attempt.
- **Accessibility:** controls remain visible in large text, no infinite dialogs, VoiceOver/TalkBack labels, “Để sau” reachable.

### 35.2. Tiêu chí PASS/FAIL

PASS là **kết quả nghiệp vụ đúng** dưới giới hạn, có thông điệp trung thực và data recovery. FAIL gồm: mất local saved draft, false SYNCED, provenance giả mạo, unauthorized export, dùng token người khác, vòng ép permission hoặc crash vì no handler/provider.

## 36. Metrics, SLO và phát hiện regression

| Metric | Ý nghĩa |
| --- | --- |
| featureCapabilityProbeCount | Tần suất kiểm tra, phân nhóm OS/API |
| primaryAvailableRate | Primary sẵn sàng theo thiết bị/OS/policy |
| fallbackOfferedByReason | Nguyên nhân fallback thực tế |
| fallbackSelectedByUser | Đường người dùng chọn, không phải auto-bypass |
| fallbackCompletedByRequirement | Hoàn tất đúng business invariants |
| userCancelledFlow | Phân biệt hủy với lỗi |
| providerUnavailableCount | Provider cloud/external app failures |
| permissionDeniedCount | OS deny; không đánh đồng notDetermined |
| restrictedByPolicyCount | Thiết bị enterprise/parental controls |
| missingHardwareCount | Phần cứng thiếu thật |
| temporaryRuntimeFailureCount | Thiết bị/resource bận |
| manualEvidenceCount | Nguồn manual được đánh dấu rõ |
| deferredOperationsCount | Công việc chờ an toàn |
| oldestPendingAge | Phát hiện stuck operations |
| remoteOutcomeUnknownCount | Server outcome chưa xác nhận |
| crossAccountGuardRejected | Callback/job sai owner bị chặn |
| accessibilityFailureCount | Tình huống UX không thể tiếp tục |
| privacyFallbackViolationCount | Mọi trường hợp lộ dữ liệu (release blocker) |

**Không log** nội dung báo cáo, file khách hàng, vị trí chính xác, access tokens, signed URLs, raw permission payload hay biometric data. Dùng reason code, OS version, latency và opaque operation ID theo chính sách retention.

### 36.1. SLO khả thi

Không đặt “100% OS mở camera/Maps/đưa GPS fix/đánh thức BGTask đúng giờ”. Có thể đặt:

- 0 giao dịch đánh dấu server synced trước canonical ACK;
- 0 operation cross-tenant;
- 100% local-saved drafts đọc lại được sau restart trong điều kiện đã công bố;
- mọi trạng thái UNSUPPORTED/PERMISSION_DENIED/PROVIDER_UNAVAILABLE có UI next action khi hợp đồng cho phép;
- không có permission prompt loop;
- manual evidence luôn mang provenance đúng;
- fallback không tạo thêm quyền truy cập nhạy cảm;
- tỷ lệ hoàn thành task user-visible trên tập thiết bị được hỗ trợ, phân nhóm nguyên nhân rõ.

### 36.2. Không tối ưu completion rate bằng cách đánh tráo semantics

Nếu user phải chụp ảnh trực tiếp để xác thực, tăng “completion rate” bằng việc tự chấp nhận ảnh từ thư viện là đánh đổi yêu cầu nghiệp vụ không hợp lệ. KPI phải tính đúng yêu cầu, không chỉ số lần người dùng qua được màn hình.

## 37. Bài tập thực hành: FieldReports vẫn hoạt động khi tích hợp hệ điều hành thất bại

### 37.1. Đề bài

Ứng dụng FieldReports chạy trên Android và iOS. An dùng account A, tenant X để lập báo cáo R-104. Khi tạo báo cáo, An có thể:

- Chụp ảnh bằng camera hoặc chọn ảnh có sẵn;
- Gắn vị trí hiện trường;
- Đính kèm PDF;
- Mở một đường dẫn bản đồ từ ghi chú công việc;
- Nhận thông báo khi báo cáo được phê duyệt;
- Mở khóa nhanh bằng sinh trắc học;
- Lưu offline và đồng bộ nền khi hệ điều hành cho phép.

Một số thiết bị **không có camera/NFC**, có vị trí gần đúng, thiếu ứng dụng mở link, nhà cung cấp tài liệu tạm ngưng hoặc bị MDM hạn chế camera. User có thể denied camera/location/notifications. iOS BGTaskScheduler có thể không giao task, Android Worker bị delay, và user có thể logout rồi login tài khoản khác trong khi một callback chọn file chưa hoàn tất.

Đội phát triển hiện dùng mã giả sai:

~~~text
onStart:
    cameraSupported = osVersion >= minimumSdk
    externalAppInstalled = resolveActivity(intent) != null
    permissionGranted = localPreferences["wasGrantedOnce"]
    backgroundSyncGuaranteed = scheduleBackgroundTask()

onCapture:
    if !cameraSupported:
        useLastPhotoFromSharedGallery()
    else if !permissionGranted:
        requestPermissionAgain()
        openSystemSettings()

onLocation:
    lat,lon = lastKnownPosition ?? (0,0)
    accuracy = 0
    source = VERIFIED_GPS

onProviderResult(file):
    report = currentUser.currentReport
    saveAttachment(report, file)

onSync:
    if backgroundSyncGuaranteed:
        markSynced()
        removeLocalFiles()

onBiometricUnavailable:
    skipLoginAndUseCachedSession()
~~~

### 37.2. Nhiệm vụ dành cho người học

1. Nêu ít nhất **18 lỗi** của thiết kế hiện tại: nhầm availability, permission cache, Intent handler, provenance, user consent, background scheduling, account isolation và auth.
2. Lập bảng các trạng thái: UNSUPPORTED_OS, NO_HARDWARE, NO_HANDLER, PERMISSION_DENIED, POLICY_RESTRICTED, TEMP_UNAVAILABLE, WAITING_FOR_AUTH, WAITING_FOR_UNLOCK, DEFERRED_SYNC.
3. Chỉ ra những fallback giữ nguyên business invariants và những fallback **bắt buộc dừng**.
4. Vẽ capability resolver → fallback planner → UI action → platform adapter → validation → durable store.
5. Viết Kotlin kiểm tra CAMERA hardware/permission riêng, mô tả vì sao hai điều kiện này chưa bảo đảm capture.
6. Viết Kotlin ACTION_VIEW với ActivityNotFoundException; giải thích ảnh hưởng Android 11+ package visibility đến resolveActivity.
7. Dùng AndroidX PickVisualMedia để chọn ảnh; nêu fallback system/OpenDocument trên các phiên bản hỗ trợ và lifetime của URI.
8. Viết Kotlin location access PRECISE/APPROXIMATE/NONE, tách quyền khỏi GPS fix.
9. Nêu fallback khi Android notifications bị tắt và khi user đã tắt channel cụ thể.
10. Viết Swift AVAuthorizationStatus camera và fallback PhotosPicker; phân biệt denied/restricted/no device/runtime interrupted.
11. Viết Swift Core Location status và full/reduced accuracy; đề xuất schema lưu provenance.
12. Viết Swift mở HTTPS/Universal Link với fallback khi không có target, không đưa token vào URL hoặc clipboard.
13. Viết LAContext/BiometricManager capability probe; giải thích vì sao không được bỏ qua backend auth.
14. Thiết kế app khi BGTaskScheduler unavailable, Android worker bị trì hoãn và mạng offline.
15. Thiết kế flow khi iOS protected data không đọc được lúc thiết bị khóa, không giảm mã hóa.
16. Thiết kế import session có owner A/X/R-104 và session generation; xử lý callback khi Bình B/Y đã login.
17. Tạo fault injection plan với fake sensor/provider/permission/job scheduler.
18. Chọn ít nhất **30 ca từ FB01–FB72**, đủ Android/iOS, chính sách MDM, provider lỗi, network, account switch, cancellation và accessibility.
19. Xây dashboard metrics đo reasonCode, fallback selected, task completion, retry, false success và privacy leak.
20. Đề xuất release gates và bằng chứng test để chặn phát hành khi fallback phá quyền hoặc mất local draft.

### 37.3. Mẫu nộp

~~~text
A. Requirements
   Feature; mandatory evidence/authorization;
   acceptable reduced fidelity; impossible cases

B. Capability matrix
   OS; hardware; permission; policy; provider;
   runtime resource; network; security; status

C. Platform adapters
   Android Kotlin intents, picker, camera, location
   iOS Swift open URL, AVFoundation, Core Location
   Shared domain states + owner/session generation

D. Fallback workflow
   user intent → probe → explain → user action
   → OS execute → validate → local commit
   → optional server reconciliation

E. Test report
   FBxx, device/OS, setup, injected failure,
   expected state/UX, observed result, PASS/FAIL

F. Release decision
   no security downgrade; no false GPS;
   no cross-account leakage; no local data loss;
   no false server ACK; no permission loop
~~~

### 37.4. Gợi ý tự đối chiếu

<details>
<summary>Chỉ xem sau khi đã tự thiết kế và thử nghiệm</summary>

**Không có camera:** Cho chọn ảnh nếu business policy cho phép, gắn provenance LIBRARY. Nếu nghiệp vụ cần ảnh live-verified bắt buộc, fail closed.

**Vị trí:** Permission fine/coarse hoặc iOS full/reduced không tự bảo đảm có vị trí mới. Dữ liệu manual/cached phải có source, accuracy, timestamp và không được giả verified GPS.

**Mở link:** Android package visibility có thể lọc query; dùng startActivity với exception handling và fallback công khai an toàn. iOS canOpenURL cho custom schemes chịu Info.plist query declarations; Universal Link/web là đường khác. Không chia sẻ token/signed URLs chỉ để tiện.

**Picker/provider:** AndroidX PickVisualMedia có fallback framework/OEM/OpenDocument; iOS PhotosPicker/fileImporter có provider lifecycle. Copy content có kiểm soát vào private storage khi cần offline, không tin URL/URI tạm tồn tại vĩnh viễn.

**Sinh trắc học:** Platform biometrics chỉ là một bước xác minh theo chính sách; server auth/session/tenant AuthZ phải được bảo đảm độc lập. Không skip login khi sensor unavailable.

**Background:** Scheduler accepted không phải đã chạy; outbox/DB và foreground reconciliation là đường đảm bảo dữ liệu còn. Thời điểm server ACK mới cho SYNCED.

**Đổi account:** Callback import A không được tự gán B, dù B là currentAccount lúc callback chạy. Dùng immutable owner, session generation, quarantine/WAITING_FOR_USER và backend AuthZ.

**Bảo mật:** Không dùng plaintext token, browser công khai cho PDF private, silent SMS để lách notification denial, hay manual location làm bằng chứng GPS verified.

</details>

## 38. Checklist phát hành: fallback an toàn, dễ dùng và có thể kiểm chứng

### 38.1. Phân loại trạng thái

- [ ] Mỗi integration có mandatory invariants và accepted fallback levels.
- [ ] API availability không bị đồng nhất với hardware readiness.
- [ ] Hardware-present không bị đồng nhất với permission granted.
- [ ] Granted permission không bị đồng nhất với runtime success.
- [ ] Package visibility/canOpenURL negative không tự suy là no app.
- [ ] Provider missing và user cancelled được phân biệt.
- [ ] Policy restricted khác user denied.
- [ ] Timeout/resource busy được phân biệt với permanent unsupported.
- [ ] Cache capability có invalidation khi foreground/Settings/account đổi.
- [ ] Unknown giữ là unknown, không tự đánh dấu success.
- [ ] Code xử lý TOCTOU giữa capability probe và execution.
- [ ] Có chuẩn reason code và localized UX mapping.

### 38.2. Android

- [ ] API level được kiểm tra trước khi dùng method/class mới.
- [ ] Manifest uses-feature required phù hợp khi có fallback trên no-hardware devices.
- [ ] CAMERA hardware được probe bằng PackageManager khi cần.
- [ ] Camera permission được hỏi đúng user action, có đường không cấp quyền.
- [ ] Camera runtime error/cancellation được xử lý mà không mất draft.
- [ ] AndroidX Photo Picker/GetContent/OpenDocument được chọn đúng trường hợp.
- [ ] Có fallback hợp lệ cho thiết bị thiếu framework Photo Picker.
- [ ] Content URI được đọc qua ContentResolver, không File(uri.path).
- [ ] URI grants/provider errors và cloud file unavailability được xử lý.
- [ ] Android 11+ package visibility và <queries> được hiểu đúng.
- [ ] Không yêu cầu QUERY_ALL_PACKAGES chỉ để tìm browser/Maps.
- [ ] startActivity có ActivityNotFoundException/SecurityException handling.
- [ ] Không dùng raw file:// hoặc signed URL nhạy cảm trong fallback.
- [ ] Fine/coarse location permission và GPS accuracy được tách.
- [ ] Manual location được gắn provenance/accuracy hợp lý.
- [ ] FCM token/notification channel không được coi là quyền hiển thị.
- [ ] NFC/BLE/sensors được kiểm tra hardware, permission và runtime adapter riêng.
- [ ] Sinh trắc học có fallback authentication hợp lệ, không bypass.
- [ ] WorkManager/UIDT/FGS không được dùng để lách OS constraints.
- [ ] Process kill/worker stop không xóa outbox; background delay có foreground retry.

### 38.3. iOS

- [ ] Có if #available/@available cho các APIs chỉ trên OS mới.
- [ ] Có kiểm tra hardware/resource/authorization ngoài OS version.
- [ ] UIApplication.open result được xử lý; không hứa URL đã mở trang thành công.
- [ ] canOpenURL custom schemes được khai báo đúng LSApplicationQueriesSchemes khi cần.
- [ ] Universal Links/web fallback không lộ access token.
- [ ] AVFoundation camera denied/restricted/notDetermined/no device được tách.
- [ ] Có NSCameraUsageDescription trước khi xin quyền quay/chụp.
- [ ] PhotosPicker/PHPicker fallback theo iOS deployment target.
- [ ] iCloud provider errors và stale temporary file URLs được xử lý.
- [ ] FileImporter/security-scoped URL access được quản lý đúng lifecycle.
- [ ] Core Location có usage description và permission prompt đúng ngữ cảnh.
- [ ] Reduced/full accuracy được giữ chính xác trong evidence metadata.
- [ ] Manual pin không tự đánh dấu là device-verified coordinate.
- [ ] LocalAuthentication policy/availability và user/system cancel được xử lý.
- [ ] Thiếu biometrics không mở khóa private data trái policy.
- [ ] ShareLink/UIActivityViewController không gắn delivery ACK giả.
- [ ] iPad popover presentation có anchor nếu cần.
- [ ] UNUserNotificationCenter denied/Focus vẫn có in-app inbox.
- [ ] BGTaskScheduler unavailable/submission error không làm mất local work.
- [ ] Background URLSession file transfer không bị dùng làm arbitrary CPU scheduler.
- [ ] Protected data unavailable khi khóa máy được xử lý an toàn.
- [ ] User force quit được tách khỏi system termination.

### 38.4. Bảo mật, dữ liệu và backend

- [ ] Backend AuthN/AuthZ là ranh giới bất biến.
- [ ] Không dùng account B/tenant Y để xử lý operation A/X.
- [ ] Import sessions capture immutable owner và session generation.
- [ ] Callback trễ sau logout/cancel không commit sang phiên khác.
- [ ] Cả manual và device evidence có source/accuracy/timestamp phù hợp.
- [ ] Provider MIME/displayName/size chỉ là hints, file được kiểm tra thực.
- [ ] File staging có max bytes, quota, format validation và cancellation.
- [ ] Filesystem/DB crash có recovery journal, không false LOCAL_SAVED.
- [ ] Offline outbox có stable operation ID và trạng thái REMOTE_UNKNOWN.
- [ ] Không SYNCED cho đến canonical backend ACK.
- [ ] Không plaintext fallback cho Keystore/Keychain locked.
- [ ] Không copy private/signed links lên clipboard một cách ngầm định.
- [ ] Không dùng SMS/email ngoài ý muốn để lách denied notifications.
- [ ] Không bypass Screen Time/MDM/work profile policies.
- [ ] Remote feature flag không tự thay đổi quyền OS/entitlement.
- [ ] Audit/telemetry tránh exact GPS, credentials, report content và raw token.
- [ ] Có TTL/retention/cleanup cho file tạm/quarantine.
- [ ] User cancel không bị nhầm với provider failure và không gây retry tự động.

### 38.5. UX, kiểm thử, quan trắc

- [ ] Mỗi trạng thái không khả dụng có thông điệp trung thực và next action khi phù hợp.
- [ ] Không có prompt permission loop hay Settings loop.
- [ ] Có nút Để sau/Hủy nếu không bắt buộc.
- [ ] Fallback thủ công được ghi nhãn giảm fidelity.
- [ ] Không dùng màu duy nhất để phân biệt unavailable/denied.
- [ ] TalkBack/VoiceOver đọc đúng trạng thái và lựa chọn.
- [ ] Dynamic Type/cỡ chữ lớn không che nút hành động.
- [ ] Có test no hardware, no handler, no provider và policy restricted.
- [ ] Có test Android package visibility khác khả năng startActivity.
- [ ] Có test iOS canOpenURL custom schemes và Universal Links.
- [ ] Có test vị trí approximate/reduced, outdated fix và manual pin.
- [ ] Có test denied notification, camera, location và biometric lockout.
- [ ] Có test simulator thiếu hardware khác hành vi device thật.
- [ ] Có test app background/foreground, process death và force quit.
- [ ] Có test filesystem quota, provider revoked, protected data locked.
- [ ] Có test account switch, stale callback và backend 403.
- [ ] Có test job accepted nhưng không executed trong thời gian dài.
- [ ] Có metrics phân nhóm reason, lựa chọn fallback và completion đúng nghĩa.
- [ ] Release gate chặn false GPS, false SYNCED, cross-tenant leak và permission bypass.

## 39. Tài liệu tham khảo

Các API nền tảng thay đổi theo OS version, targetSdk, dependency AndroidX và Xcode SDK. Người triển khai cần kiểm tra availability, entitlement, manifest, Info.plist, chính sách sử dụng thực tế và thử trên thiết bị mục tiêu. Các nguồn ưu tiên là tài liệu Google/Apple chính thức.

### 39.1. Android — khả năng, intent, picker, quyền

1. [Android — Package visibility overview](https://developer.android.com/training/package-visibility).
2. [Android — Declaring package visibility needs](https://developer.android.com/training/package-visibility/declaring).
3. [Android — Common use cases with limited visibility](https://developer.android.com/training/package-visibility/use-cases).
4. [Android — Intents and intent filters](https://developer.android.com/guide/components/intents-filters).
5. [Android — PackageManager](https://developer.android.com/reference/android/content/pm/PackageManager).
6. [Android — ActivityNotFoundException](https://developer.android.com/reference/android/content/ActivityNotFoundException).
7. [Android — Activity Result API](https://developer.android.com/training/basics/intents/result).
8. [Android — PickVisualMedia contract](https://developer.android.com/reference/androidx/activity/result/contract/ActivityResultContracts.PickVisualMedia).
9. [Android — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker).
10. [Android — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
11. [Android — ContentResolver](https://developer.android.com/reference/android/content/ContentResolver).
12. [Android — Request runtime permissions](https://developer.android.com/training/permissions/requesting).
13. [Android — CameraX](https://developer.android.com/media/camera/camerax).
14. [Android — Permissions and camera guidance](https://developer.android.com/media/camera/camerax/permissions).
15. [Android — Location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions).
16. [Android — Approximate location](https://developer.android.com/develop/sensors-and-location/location/permissions#approximate).
17. [Android — Sensor overview](https://developer.android.com/develop/sensors-and-location/sensors/sensors_overview).
18. [Android — NFC](https://developer.android.com/develop/connectivity/nfc).
19. [Android — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions).
20. [Android — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission).
21. [Android — Notification channels](https://developer.android.com/develop/ui/views/notifications/channels).
22. [Android — Biometric authentication](https://developer.android.com/identity/sign-in/biometric-auth).
23. [Android — BiometricManager](https://developer.android.com/reference/androidx/biometric/BiometricManager).
24. [Android — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
25. [Android — User-initiated data transfer](https://developer.android.com/develop/background-work/background-tasks/uidt).
26. [Android — Foreground service restrictions](https://developer.android.com/develop/background-work/services/fgs/changes).
27. [Android — Enterprise device management](https://developer.android.com/work).

### 39.2. iOS — URL, camera, vị trí, picker và dịch vụ nền

28. [Apple — UIApplication.canOpenURL](https://developer.apple.com/documentation/uikit/uiapplication/canopenurl(_:)).
29. [Apple — UIApplication.open](https://developer.apple.com/documentation/uikit/uiapplication/open(_:options:completionhandler:)).
30. [Apple — Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content).
31. [Apple — Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
32. [Apple — AVAuthorizationStatus](https://developer.apple.com/documentation/avfoundation/avauthorizationstatus).
33. [Apple — Requesting authorization to capture media](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media).
34. [Apple — AVCaptureDevice](https://developer.apple.com/documentation/avfoundation/avcapturedevice).
35. [Apple — PhotosPicker](https://developer.apple.com/documentation/photosui/photospicker).
36. [Apple — PHPickerViewController](https://developer.apple.com/documentation/photokit/phpickerviewcontroller).
37. [Apple — SwiftUI fileImporter](https://developer.apple.com/documentation/swiftui/view/fileimporter(ispresented:allowedcontenttypes:allowsmultipleselection:oncompletion:)).
38. [Apple — Security-scoped resources](https://developer.apple.com/documentation/foundation/url/startaccessingsecurityscopedresource()).
39. [Apple — Core Location](https://developer.apple.com/documentation/corelocation).
40. [Apple — Requesting location authorization](https://developer.apple.com/documentation/corelocation/requesting-authorization-to-use-location-services).
41. [Apple — CLAuthorizationStatus](https://developer.apple.com/documentation/corelocation/clauthorizationstatus).
42. [Apple — CLAccuracyAuthorization](https://developer.apple.com/documentation/corelocation/claccuracyauthorization).
43. [Apple — LAContext](https://developer.apple.com/documentation/localauthentication/lacontext).
44. [Apple — LocalAuthentication](https://developer.apple.com/documentation/localauthentication).
45. [Apple — UNUserNotificationCenter](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter).
46. [Apple — UIActivityViewController](https://developer.apple.com/documentation/uikit/uiactivityviewcontroller).
47. [Apple — ShareLink](https://developer.apple.com/documentation/swiftui/sharelink).
48. [Apple — BackgroundTasks framework](https://developer.apple.com/documentation/backgroundtasks).
49. [Apple — BGTaskScheduler error/unavailable](https://developer.apple.com/documentation/backgroundtasks/bgtaskscheduler/error/code/unavailable).
50. [Apple — Choosing background strategies](https://developer.apple.com/documentation/backgroundtasks/choosing-background-strategies-for-your-app).
51. [Apple — Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background).
52. [Apple — Data Protection](https://developer.apple.com/documentation/security/protecting-files-using-data-protection).
53. [Apple — Keychain Services](https://developer.apple.com/documentation/security/keychain-services).
54. [Apple — Human Interface Guidelines: Privacy](https://developer.apple.com/design/human-interface-guidelines/privacy).

### 39.3. Kiểm thử, bảo mật, accessibility

55. [OWASP MASVS — Platform Interaction](https://mas.owasp.org/MASVS/07-MASVS-PLATFORM/).
56. [OWASP MASVS — Storage](https://mas.owasp.org/MASVS/02-MASVS-STORAGE/).
57. [OWASP MASVS — Privacy](https://mas.owasp.org/MASVS/08-MASVS-PRIVACY/).
58. [OWASP MASTG — Mobile Application Security Testing Guide](https://mas.owasp.org/MASTG/).
59. [Android — Testing apps](https://developer.android.com/training/testing).
60. [Android — Accessibility](https://developer.android.com/guide/topics/ui/accessibility).
61. [Apple — Accessibility](https://developer.apple.com/accessibility/).
62. [IETF — HTTP Semantics RFC 9110](https://www.rfc-editor.org/rfc/rfc9110).

## 40. Kết luận: degrade gracefully nhưng không degrade integrity

**Fallback tốt** giúp người dùng tiếp tục công việc mà không cần một dịch vụ hệ điều hành phải luôn tồn tại. Trên Android, kiểm tra hardware, quyền, provider và intent thực tế; dùng Photo Picker/SAF, startActivity với exception handling và package visibility đúng ngữ nghĩa. Trên iOS, kết hợp API availability với authorization/resource checks, dùng PhotosPicker, URL handling, Core Location, LocalAuthentication và background task strategies theo giới hạn OS.

**Fallback không được hạ cấp an toàn**: thiếu biometric không có nghĩa bỏ xác thực; location nhập tay không thành verified GPS; user denied notifications không được bị lách; tài liệu private không được tự đưa lên web công khai; background scheduler không chạy không được làm mất bản nháp hay tạo false server ACK.

Tựu trung, một hệ thống vững phải đáp ứng bốn câu hỏi cho **mọi** đường primary và fallback: **Người dùng thực sự muốn gì?** **Có đủ quyền/khả năng để làm đúng không?** **Kết quả nào đã được chứng minh?** **Khi bị ngắt giữa chừng, dữ liệu có còn và an toàn không?** Khi bốn câu hỏi này được trả lời bằng state machine, policy, native adapter và kiểm thử thực tế, FieldReports vẫn hữu ích trên thiết bị hạn chế mà không đánh đổi tính đúng đắn, riêng tư và sự tin cậy.
