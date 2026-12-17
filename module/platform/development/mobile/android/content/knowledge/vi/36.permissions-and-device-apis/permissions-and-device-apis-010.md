# Kiểm tra luồng cấp quyền qua đổi cấu hình và mở lại ứng dụng

Một người học đang dùng ứng dụng ghi chú Android có chức năng **chụp ảnh bảng viết để đính kèm ghi chú**, **chọn vị trí gần đúng để gắn địa điểm cho ghi chú** và **nhận thông báo nhắc học**. Họ nhấn “Chụp ảnh”, Android hiển thị hộp thoại cấp quyền camera, rồi người học xoay điện thoại. Một lần khác, họ chọn **“Chỉ lần này”**, đưa ứng dụng xuống nền, mở lại vào hôm sau; lần thứ ba, họ vào **Settings** và thu hồi quyền trong khi ứng dụng đang dùng.

Nếu ứng dụng chỉ lưu `permissionGranted=true` trong `rememberSaveable` hoặc `SavedStateHandle`, giao diện có thể tiếp tục hiển thị “Đã cấp quyền” dù Android đã thu hồi quyền. Ngược lại, nếu đặt lệnh xin quyền trong thân Composable, mỗi lần recomposition hoặc Activity recreation có thể tạo lời nhắc không đúng ý người dùng. Kiểm thử luồng cấp quyền phải xác nhận **giao diện, kết quả thực từ hệ điều hành, hành động tiếp theo và khả năng khôi phục** — không chỉ kiểm tra dialog xuất hiện một lần.

Bài thuộc chương **Quyền và tích hợp thiết bị** của dịch vụ **ANDROID_APPLICATION_DEVELOPMENT**. Mạch ví dụ sử dụng **Kotlin, Jetpack Compose, ViewModel/StateFlow, Room**, và nêu rõ ranh giới với **WorkManager** trong ứng dụng học tập offline-first có kiểm thử trên thiết bị và phát hành Google Play.

> **Nguyên tắc:** Quyền Android là trạng thái được **hệ điều hành quyết định tại thời điểm sử dụng API**, có thể thay đổi ngoài ứng dụng. Trạng thái UI và ý định “đang muốn mở camera” có thể cần khôi phục, nhưng chúng **không thay thế** `ContextCompat.checkSelfPermission()`, cũng không phải bằng chứng quyền sẽ còn mãi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quyền khai báo trong Manifest, quyền runtime, quyền theo URI và trạng thái nội bộ của UI khác nhau thế nào.
2. Chọn quyền tối thiểu cho camera, vị trí, microphone, thông báo và chọn ảnh/tài liệu.
3. Thực hiện luồng **kiểm tra → giải thích → xin quyền → xác minh lại → dùng API** với `ActivityResultContracts.RequestPermission`.
4. Dùng `rememberLauncherForActivityResult` trong Compose và hiểu callback của Activity Result API qua Activity recreation.
5. Phân biệt `remember`, `rememberSaveable`, `SavedStateHandle`, ViewModel và **trạng thái quyền Android**.
6. Thiết kế permission UI không xin lại quyền chỉ vì recomposition, xoay màn hình hoặc mở lại Activity.
7. Kiểm tra quyền khi app quay lại foreground từ Settings bằng lifecycle `ON_RESUME`.
8. Xử lý **Allow**, **Deny**, **Don’t ask again / không hiện prompt nữa**, **Only this time**, **Approximate location**, và **auto-reset** theo chính sách Android.
9. Không suy “bị từ chối vĩnh viễn” chỉ từ `shouldShowRequestPermissionRationale() == false`.
10. Bảo vệ lời gọi camera/location/microphone nếu quyền bị thu hồi sau khi UI vừa kiểm tra.
11. Tách **ý định người dùng** khỏi **permission grant** và chỉ tiếp tục hành động khi đủ điều kiện.
12. Đánh giá yêu cầu API level: Android 11 quyền một lần, Android 12 vị trí gần đúng, Android 13 quyền thông báo, Android 14 phạm vi ảnh được chọn.
13. Viết unit tests cho state machine và instrumented/device tests cho Activity Result, rotation, process death và Settings.
14. Tránh tự mở permission dialog trong `WorkManager`, tránh mất bản nháp Room khi thiết bị không cấp quyền.
15. Chuẩn bị checklist QA, bài thực hành và nguồn Android chính thức.

## 2. Dữ kiện dùng xuyên suốt

**Ứng dụng giả định:** một ứng dụng ghi chú học tập Android, triển khai màn bằng Jetpack Compose và lưu ghi chú trong Room. Người học A có ghi chú `A/N42`, muốn thêm ảnh bảng viết bằng **camera preview trong app** dùng CameraX. Chỉ khi họ chủ động nhấn nút **“Mở camera”**, app mới xin quyền `CAMERA` nếu chưa được cấp.

| Trường | Dữ kiện ví dụ |
|---|---|
| Màn đang xem | Ghi chú A/N42 |
| Chức năng | Mở camera trong ứng dụng để chụp ảnh |
| Quyền chính | `android.permission.CAMERA` |
| UI toolkit | Jetpack Compose |
| Kết quả ảnh | Lưu bản nháp/attachment dưới app-private storage, metadata Room |
| Vòng đời | Xoay màn hình, Activity recreation, app nền, process death, mở lại |
| Thao tác ngoài app | User có thể cấp/thu hồi quyền trong Settings |
| Tác vụ nền | WorkManager đồng bộ ảnh đã lưu khi đủ điều kiện và phiên hợp lệ |

Các ca thực hành trong bài **độc lập**, trừ khi có đoạn mô tả rõ một chuỗi kiểm thử. “Chụp bằng camera preview trong app” khác với “yêu cầu ứng dụng máy ảnh bên ngoài chụp hộ”; các API ngoài app có thể không đòi ứng dụng gọi phải có `CAMERA`. Đây là khác biệt quan trọng khi xác định quyền tối thiểu.

## 3. Ba loại trạng thái dễ bị nhầm

| Loại | Ví dụ | Ai quyết định? | Có thể dùng làm bằng chứng permission không? |
|---|---|---|---|
| **Quyền hệ điều hành** | CAMERA hiện được cấp | Android PackageManager/AppOps và chính sách hệ thống | **Có, cần kiểm tra khi sử dụng** |
| **Ý định/luồng UI** | Người học vừa nhấn “Mở camera” | Ứng dụng/người dùng | Không |
| **Dữ liệu nghiệp vụ** | Note A/N42 đã có ảnh hoặc pending upload | Room/Repository/backend | Không |

Một lỗi điển hình:

~~~kotlin
// SAI: chỉ phản ánh kết quả ở quá khứ.
dataStore.updateData { old ->
    old.copy(cameraGranted = true)
}

// Hôm sau:
if (saved.cameraGranted) {
    openCameraWithoutCheckingAndroid()
}
~~~

Người dùng có thể thu hồi CAMERA trong Settings, quyền một lần có thể kết thúc, hoặc Android auto-reset quyền của ứng dụng lâu không dùng. Boolean được lưu không thể tự cập nhật theo hệ điều hành.

### 3.1. “Đang muốn chụp” có thể cần khôi phục

Nếu người học mở dialog rồi xoay máy, ứng dụng có thể cần giữ thông tin *“hành động sau khi quyền được cấp là mở camera cho note A/N42”*. Đây là **ý định nghiệp vụ/UI**; có thể lưu ID note hoặc pending action trong `SavedStateHandle` nếu phù hợp.

### 3.2. Grant cần được tính lại

Sau bất kỳ recreation hoặc khi trở lại foreground:

~~~kotlin
fun isCameraGranted(context: Context): Boolean =
    ContextCompat.checkSelfPermission(
        context,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED
~~~

Không gọi hàm này để thay toàn bộ chính sách an toàn của CameraX: quyền có thể thay đổi sau khi check và trước khi mở tài nguyên, nên vẫn phải xử lý lỗi do hệ thống/API từ chối.

### 3.3. Được cấp không đồng nghĩa phần cứng luôn sẵn sàng

Ngay cả khi CAMERA đã được cấp, thiết bị có thể không có camera phù hợp, camera đang bị app khác sử dụng, bị policy thiết bị hạn chế hoặc CameraX bind thất bại. **Permission gate** là một điều kiện cần cho API yêu cầu quyền, không phải bảo đảm tính năng chắc chắn thành công.

## 4. Phân biệt các kiểu cấp quyền

### 4.1. Normal, dangerous và special access

- **Normal permissions:** khai báo trong Manifest, hệ thống thường tự cấp khi cài đặt; không phải mọi quyền đều bật runtime dialog.
- **Dangerous/runtime permissions:** một số quyền như CAMERA, RECORD_AUDIO, vị trí và thông báo trên phiên bản Android thích hợp cần kiểm tra/xin lúc chạy.
- **Special access:** chẳng hạn “All files access”, truy cập vị trí nền, exact alarms hoặc overlay có luồng/chính sách riêng; không thay bằng một lời gọi RequestPermission thông thường nếu API đó không áp dụng.

### 4.2. URI grant không phải runtime storage permission

Người học chọn PDF qua `ACTION_OPEN_DOCUMENT` hoặc ảnh qua **Photo Picker** có thể được cấp quyền tới **URI được chọn**, không cần xin quyền quét toàn bộ bộ nhớ chỉ để đọc một tài liệu. Kiểm thử URI grant riêng với runtime `READ_MEDIA_*`; không dùng một biến `storageGranted` cho mọi trường hợp.

### 4.3. Một API có thể có phương án không cần permission

Ví dụ:

| Mục tiêu | Cơ chế được ưu tiên tùy use case | Cần xem xét quyền |
|---|---|---|
| Chụp bằng preview CameraX trong app | CameraX | `CAMERA` |
| Nhờ ứng dụng camera chụp ảnh qua activity contract | `TakePicture` với URI do app cấp | **Không mặc định** bắt app caller xin CAMERA; phụ thuộc triển khai |
| Chọn một ảnh có sẵn | Android Photo Picker | Không cần quyền đọc toàn bộ ảnh cho nội dung chọn |
| Chọn PDF | SAF `OpenDocument` | URI grant cho tài liệu |
| Lấy vị trí của người học | Location API phù hợp | Foreground location, mức chính xác tương ứng |
| Đăng thông báo thông thường trên Android 13+ | NotificationManager | `POST_NOTIFICATIONS`, trừ ngoại lệ theo Android |

Đừng xin quyền chỉ vì chức năng liên quan tới camera/ảnh/vị trí; hãy xác định **API thực tế** sẽ được dùng và quyền Android version cần.

## 5. Khai báo Manifest và phạm vi quyền

Nếu app thực sự dùng preview camera trong app:

~~~xml
<uses-permission
    android:name="android.permission.CAMERA" />
~~~

Có thể khai báo feature nếu ứng dụng hoạt động không cần camera:

~~~xml
<uses-feature
    android:name="android.hardware.camera"
    android:required="false" />
~~~

Điều này giúp không loại các thiết bị thiếu camera khỏi khả năng cài đặt khi camera chỉ là tính năng phụ. Cần đánh giá những camera features thực sự yêu cầu; không thêm permission/uses-feature “cho chắc” vì có thể làm tăng phạm vi quyền và ảnh hưởng Play/device filtering.

### 5.1. Manifest không phải lời đồng ý của người học

Khai báo CAMERA không chứng minh runtime permission đã được cấp. Từ Android 6.0 (API 23), app theo mô hình runtime permissions phải xin những quyền dangerous phù hợp khi chạy; quyền có thể bị đổi sau khi app đã dùng nhiều lần.

### 5.2. Kiểm tra hành vi theo phiên bản Android

Quy tắc quyền phụ thuộc **device API level**, **target SDK**, permission cụ thể và đôi khi phiên bản thành phần hỗ trợ. Không viết một if `Build.VERSION.SDK_INT >= 23` rồi mặc định tất cả quyền hiện đại có cùng dialog và semantics.

### 5.3. Không xin quyền sớm ở Splash

Nếu người học chưa nhấn “Mở camera”, hiển thị dialog CAMERA ngay lúc app start có thể gây khó hiểu. Nên đặt request gần thời điểm user cần tính năng, cho một đường tiếp tục không cần quyền và một thông điệp ngắn giải thích lợi ích.

## 6. State machine cho permission flow

Tách **kết quả hệ điều hành** và **trạng thái trình bày** để tránh các Boolean chồng chéo:

~~~kotlin
sealed interface CameraPermissionUiState {
    data object Checking : CameraPermissionUiState
    data object Ready : CameraPermissionUiState

    data class NeedsPermission(
        val showExplanation: Boolean
    ) : CameraPermissionUiState

    data object RequestInProgress : CameraPermissionUiState
    data object OpenSettingsHelp : CameraPermissionUiState
}

sealed interface CameraAction {
    data class OpenForNote(
        val accountId: String,
        val noteId: String
    ) : CameraAction
}
~~~

Đây là state dành cho UI; `Ready` nghĩa **lần kiểm tra gần nhất cho thấy quyền đang được cấp**, không phải giấy phép vĩnh viễn. `OpenSettingsHelp` là **quyết định UX** sau khi quan sát lịch sử request và trạng thái thực tế, không thể suy chắc chắn chỉ bằng một Boolean `shouldShowRequestPermissionRationale()`.

### 6.1. Sơ đồ trạng thái

~~~mermaid
flowchart TD
    Start["Mở màn / onResume"] --> Check["Kiểm tra quyền Android"]
    Check -->|Granted| Ready["Ready: cho mở camera"]
    Check -->|Denied| Need["NeedsPermission"]
    Need -->|User nhấn Mở camera| Explain{"Có cần giải thích?"}
    Explain -->|Có| Rationale["UI giải thích + Cho phép/Bỏ qua"]
    Explain -->|Không| Launch["RequestPermission.launch"]
    Rationale -->|Người học đồng ý| Launch
    Rationale -->|Bỏ qua| Need
    Launch --> Callback["Nhận callback"]
    Callback --> Recheck["Kiểm tra lại Android permission"]
    Recheck -->|Granted| Ready
    Recheck -->|Denied| Need
    Need -->|User chọn Settings| Settings["Mở trang cài đặt của app"]
    Settings -->|App quay lại ON_RESUME| Check
    Ready -->|Trước API call| Check
~~~

Không vẽ một cạnh “xoay màn hình → tự launch lại permission dialog”. Khi Activity được tạo lại, app đăng ký callback đúng cách và **đọc trạng thái quyền**, không tự khởi tạo một request mới vì UI vẽ lại.

### 6.2. Những trạng thái không nên lưu như sự thật lâu dài

`hasPermission=true`, `requestInProgress=true` hay `permanentlyDenied=true` lưu trong Room/DataStore rồi không kiểm Android lại đều nguy hiểm. Có thể lưu **đã từng yêu cầu quyền theo UX** để biết nên giải thích, nhưng không dùng lịch sử đó thay kết quả hiện tại.

## 7. Compose: request permission từ thao tác người dùng

Ví dụ cấp quyền CAMERA cho preview trong app:

~~~kotlin
@Composable
fun CameraPermissionGate(
    onOpenCamera: () -> Unit
) {
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current

    var granted by remember {
        mutableStateOf(isCameraGranted(context))
    }

    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { _ ->
        // Callback Boolean là kết quả lượt yêu cầu;
        // kiểm lại Android để tránh dùng state stale.
        granted = isCameraGranted(context)
        if (granted) {
            onOpenCamera()
        }
    }

    DisposableEffect(owner, context) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                granted = isCameraGranted(context)
            }
        }
        owner.lifecycle.addObserver(observer)
        onDispose {
            owner.lifecycle.removeObserver(observer)
        }
    }

    if (granted) {
        Button(
            onClick = {
                if (isCameraGranted(context)) {
                    onOpenCamera()
                } else {
                    granted = false
                }
            }
        ) {
            Text("Mở camera")
        }
    } else {
        Column {
            Text("Cho phép dùng camera để chụp bảng viết.")
            Button(
                onClick = {
                    launcher.launch(Manifest.permission.CAMERA)
                }
            ) {
                Text("Cấp quyền camera")
            }
        }
    }
}
~~~

Các imports cần thiết gồm Compose Material3, runtime `remember`/`mutableStateOf`/`DisposableEffect`, Activity Compose Result APIs, `LocalLifecycleOwner`, `LifecycleEventObserver` và `Lifecycle`. `onOpenCamera` là callback từ màn cha; ở tầng CameraX vẫn phải xử lý thất bại khi permission hoặc camera availability thay đổi.

### 7.1. Tại sao không đặt launcher.launch trong thân Composable?

~~~kotlin
@Composable
fun WrongPermissionScreen() {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* ... */ }

    launcher.launch(Manifest.permission.CAMERA) // SAI
}
~~~

Composable có thể được gọi lại nhiều lần. Code trên là side effect không kiểm soát, dễ xin quyền lặp, thậm chí launch khi lifecycle chưa phù hợp. Hãy launch **sau thao tác chủ động** hoặc trong một effect được thiết kế có ID/điều kiện ổn định khi nghiệp vụ thật sự cần; không dựa vào mỗi lần render.

### 7.2. Vì sao trên callback vẫn checkSelfPermission?

Callback `RequestPermission` cho `Boolean` phản ánh kết quả request. Nhưng quyền có thể bị thay đổi sau đó và chính UI cần xác nhận trước khi vào tính năng. Kiểm lại bằng `checkSelfPermission` giúp nhất quán với hành vi khi trở về Settings và vòng đời.

### 7.3. Không tự mở camera chỉ vì onResume thấy Granted

Ví dụ trên **chỉ tự mở camera trong callback của yêu cầu vừa được người dùng chủ động thực hiện**, còn `onResume` chỉ refresh trạng thái hiển thị. Nếu user đã cấp quyền trong Settings rồi quay lại app, họ có thể chọn nhấn “Mở camera” thay vì bị tự điều hướng bất ngờ. Nếu UX muốn tiếp tục hành động đang chờ, cần một **pending-action ID** rõ và bảo đảm hành động vẫn thuộc đúng account/note.

## 8. Đổi cấu hình: cái gì được giữ, cái gì tính lại?

Xoay điện thoại, đổi ngôn ngữ hệ thống, thay đổi kích cỡ chữ, dark mode hoặc đa cửa sổ có thể gây thay đổi cấu hình và tạo lại Activity tùy thiết lập.

| Thành phần | Hành vi cần thiết |
|---|---|
| Quyền Android thực tế | Không suy từ Activity cũ; kiểm lại |
| `remember` | Có thể mất khi Composable bị tạo lại |
| `rememberSaveable` | Có thể khôi phục UI state nhỏ khi saved-state khả dụng |
| ViewModel cùng scope | Thường tồn tại qua Activity configuration recreation, không qua process death |
| `SavedStateHandle` | Hỗ trợ lưu một phần state nhỏ để phục hồi, không là kho quyền |
| Activity Result registration | Phải đăng ký ổn định để kết quả đang chờ được chuyển đúng callback |
| Camera preview/session | Cần bind/unbind theo lifecycle CameraX; không giữ camera object ở Bundle |
| Room | Dữ liệu đã commit còn trên đĩa, độc lập với Activity |
| WorkManager | Công việc bền vững với chính sách hệ thống, không yêu cầu Activity tồn tại |

### 8.1. Ví dụ đổi cấu hình khi dialog đang hiển thị

~~~text
T0 User nhấn "Cấp quyền camera".
T1 App launch RequestPermission; Android đang hiện dialog.
T2 Người học xoay màn hình, Activity có thể recreate.
T3 Activity/Composition mới đăng ký launcher cùng contract.
T4 User chọn Allow/Deny; callback được chuyển đúng nơi.
T5 App kiểm lại checkSelfPermission, cập nhật UI.
~~~

Activity Result APIs được thiết kế để callback có thể được khôi phục sau recreation nếu đăng ký đúng vòng đời. Với `registerForActivityResult` ở Activity/Fragment, hướng dẫn Android yêu cầu **đăng ký vô điều kiện mỗi lần được tạo**, giữ cùng thứ tự nếu có nhiều launchers; Compose `rememberLauncherForActivityResult` quản lý registry gắn với composition. Không coi bản thân callback là một sự kiện được bảo đảm trong mọi trường hợp force-stop/task removal.

### 8.2. Đổi cấu hình không phải người dùng nhấn lại

Không tăng số lượt xin quyền chỉ vì rotation. Một state `requestCount` phục vụ UX/test phải tăng khi **user thực sự bấm xin quyền**, không tăng trong `onCreate()`/`LaunchedEffect(Unit)` vô điều kiện.

### 8.3. Giữ ý định nhưng xác minh owner

Nếu pending action là `OpenForNote(A,N42)` và người dùng đã chuyển sang tài khoản B trong lúc dialog/Activity recreation, không được mở camera và gắn ảnh vào B/N42 hoặc tự chuyển về A. Kiểm `accountId`/session epoch trước khi tiếp tục.

## 9. Đăng ký Activity Result API đúng lifecycle

Trong ComponentActivity truyền thống:

~~~kotlin
class CameraActivity : ComponentActivity() {

    private val cameraLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            // Recheck quyền và cập nhật state ở đây.
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Gắn button/Compose UI; không launch vô điều kiện.
    }

    private fun requestCamera() {
        cameraLauncher.launch(Manifest.permission.CAMERA)
    }
}
~~~

`registerForActivityResult()` cần được đăng ký **vô điều kiện** và nhất quán khi Activity được tạo lại. Không đặt đăng ký launcher trong nhánh `if (userSelectedTab)` mà thứ tự thay đổi mỗi lần recreate; một kết quả đang chờ có thể được chuyển nhầm callback nếu registration order thay đổi.

### 9.1. Nếu có nhiều launchers

Ví dụ camera, notifications và location, tất cả registrations nên ổn định về số lượng và thứ tự. Với Compose, đặt `rememberLauncherForActivityResult` tại một phần composition có đời sống đủ ổn định cho request đang chạy; tránh dựng/hủy launcher theo điều kiện có thể đổi khi dialog mở.

### 9.2. Không nhầm đăng ký với launch

`registerForActivityResult()` chỉ tạo launcher và callback. `launch()` mới bắt đầu yêu cầu. Có thể đăng ký ở Activity initialization, nhưng chỉ launch khi lifecycle thích hợp và sau hành động của người dùng.

### 9.3. Process death và kết quả

Android có cơ chế lưu/khôi phục một số ActivityResultRegistry state nếu hệ thống recreation đúng đường và launcher được đăng ký nhất quán. **Không bảo đảm callback đến trong mọi cách ứng dụng bị đóng/force-stop**, và không nên phụ thuộc callback để duy trì tính đúng đắn. Khi mở lại, luôn **recheck quyền và khôi phục ý định từ nguồn có chính sách rõ**.

## 10. Rationale: giải thích trong ngữ cảnh, không ép người học

Hàm:

~~~kotlin
ActivityCompat.shouldShowRequestPermissionRationale(
    activity,
    Manifest.permission.CAMERA
)
~~~

có thể giúp quyết định lúc nào nên hiển thị lời giải thích. Nhưng giá trị `false` **không có nghĩa duy nhất** “bị từ chối vĩnh viễn”. Nó cũng có thể là **chưa từng hỏi**, hoặc trạng thái hạn chế bởi policy/hệ điều hành và nhiều tình huống khác.

### 10.1. Bốn trạng thái cần phân biệt

| `checkSelfPermission` | `shouldShow...` | Diễn giải được phép |
|---|---|---|
| GRANTED | bất kỳ | Quyền hiện được cấp |
| DENIED | true | Hệ thống gợi ý app nên giải thích trước khi xin lại |
| DENIED | false, chưa từng hỏi | Có thể xin lần đầu theo flow phù hợp |
| DENIED | false, đã hỏi trước | Có thể không hiện dialog nữa, nhưng **không suy chắc 100% chỉ từ Boolean này** |

Một lịch sử `hasAskedBefore` có thể lưu như **UX metadata** để hiển thị hướng dẫn Settings sau những lần từ chối. Nhưng nó cũng có thể stale sau restore/update và không thay thế việc thực hiện thao tác có kiểm soát hoặc kiểm tra quyền thật.

### 10.2. Rationale là UI của ứng dụng

Bạn có thể viết:

> “Ứng dụng cần camera để chụp ảnh bảng viết và lưu vào ghi chú. Bạn vẫn có thể nhập ảnh từ Photo Picker nếu không cấp quyền.”

Màn giải thích nên có hai lựa chọn **Tiếp tục** và **Không phải lúc này**. Không dùng pattern bấm liên tục xin lại quyền, che nút từ chối, hoặc cảnh báo gây áp lực.

### 10.3. Không gắn nhãn “Vĩnh viễn” thiếu bằng chứng

Các nút và trạng thái hệ thống khác nhau theo phiên bản Android, lịch sử denial, target SDK hoặc device policies. Dùng thông điệp trung tính “Quyền hiện chưa được cấp; bạn có thể thay đổi trong Cài đặt ứng dụng”, thay vì chắc chắn “Bạn đã từ chối vĩnh viễn” dựa trên một lần gọi `shouldShowRequestPermissionRationale`.

## 11. Mở Settings đúng cách và kiểm lại khi trở về

Khi hệ thống không còn hiển thị request dialog như kỳ vọng hoặc user muốn tự chỉnh quyền, có thể cung cấp đường tới màn App Settings:

~~~kotlin
fun openAppSettings(context: Context) {
    val intent = Intent(
        Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
        Uri.fromParts(
            "package", context.packageName, null
        )
    ).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)

    context.startActivity(intent)
}
~~~

Đoạn code cần imports `Settings`, `Uri`, `Intent`; khi gọi từ Activity, `NEW_TASK` có thể không cần nhưng hợp lệ cho Context không phải Activity. Xử lý `ActivityNotFoundException` khi giao diện Settings trên thiết bị không hỗ trợ intent dự kiến.

### 11.1. Quay lại app không có callback “đã cấp quyền”

Mở Settings không tương đương gọi `RequestPermission`. Khi user bấm Back từ Settings, `RequestPermission` callback **không nhất thiết được gọi lại**. Vì vậy sử dụng `Lifecycle.Event.ON_RESUME` và kiểm:

~~~kotlin
ContextCompat.checkSelfPermission(
    context, Manifest.permission.CAMERA
)
~~~

Thay đổi `granted` trong UI; đừng chỉ dựa vào Boolean callback từ request trước đó.

### 11.2. Không tự mở Settings vì permission DENIED

Đừng lập tức đưa user sang Settings ngay khi họ bấm Deny; đó là việc ép vượt lựa chọn. Nên giữ tính năng có phương án thay thế và cung cấp nút **Mở cài đặt** khi họ chủ động muốn thay đổi.

### 11.3. Khi quay lại, không tự vào tính năng nhạy cảm vô điều kiện

Trong ví dụ CameraPermissionGate, `onResume` chỉ cập nhật màn. Nếu cần tự tiếp tục một thao tác chờ sau Settings, phải có pending action được tạo từ **thao tác chủ động trước đó**, kiểm lại account/session/note và permission tại thời điểm dùng API.

## 12. Mở lại ứng dụng không phải lúc nào giống rotation

| Sự kiện | Khác biệt quan trọng |
|---|---|
| Xoay màn hình | Thường Activity recreate; ViewModel cùng scope có thể còn |
| Chuyển app ra nền rồi mở lại | Activity/process có thể còn hoặc đã bị dừng |
| Process death do hệ thống | RAM state mất; persistence/SavedState đi theo đường khôi phục được hệ thống hỗ trợ |
| Force stop từ Settings | Hệ thống dừng app; callback và work không được giả định đã chạy |
| Swipe khỏi Recents | Hành vi khác nhau theo phiên bản/thiết bị; không đồng nghĩa mọi lần force stop |
| Khởi động lại thiết bị | Process không còn; permission có thể giữ/đổi theo loại/quy tắc |
| User đổi quyền trong Settings | Quyền có thể bị thu hồi ngay; Android có thể kết thúc process |
| Android auto-reset unused app permissions | Quyền runtime đã cấp trước đó có thể trở lại denied |

Mỗi lần vào lại luồng camera, **recheck quyền**, không hồi sinh một old `granted=true`. Nếu permission bị thu hồi khi app không dùng, người học có thể cần xin lại theo thao tác có ý nghĩa.

### 12.1. Không giả định process death luôn phát callback

Một thao tác “đợi người dùng chọn Allow” có thể bị gián đoạn. Khi app được mở lại, không thể giả định sẽ nhận Boolean callback cũ rồi tiếp tục chụp. Đánh giá state Android mới là bước an toàn.

### 12.2. Xóa UI state khi logout/đổi account

Nếu pending action là chụp ảnh cho `A/N42` và app được mở lại khi tài khoản B active, không dùng dữ liệu từ SavedStateHandle/Intent để gắn ảnh vào B/N42. Pending target cần owner/session epoch và quyền nghiệp vụ, không chỉ CAMERA grant.

### 12.3. Không đồng nhất runtime grant với việc được phép dùng dữ liệu backend

CAMERA được cấp cho Android package, không cấp quyền truy cập note A/N42 của server. Repository và backend phải xác minh account/note riêng; quyền hệ điều hành và quyền nghiệp vụ là hai lớp khác nhau.

## 13. Quyền “Chỉ lần này” và tự động đặt lại

Từ Android 11 (API 30), các yêu cầu truy cập **vị trí, microphone hoặc camera** có thể cho người dùng lựa chọn **Only this time / Chỉ lần này**. Quyền này **có thời gian và điều kiện sử dụng hạn chế**, không tương đương với “Allow forever”.

### 13.1. Ví dụ quyền một lần

~~~text
T0: Người học nhấn Mở camera trên màn A/N42.
T1: Android hiện permission dialog.
T2: Người học chọn Chỉ lần này.
T3: App có thể dùng camera trong phạm vi cho phép.
T4: Người học rời app, hệ thống sau đó kết thúc grant theo quy tắc.
T5: Người học mở lại hôm sau.
T6: checkSelfPermission(CAMERA) có thể trả DENIED.
T7: App hiển thị luồng xin lại khi user chủ động mở camera.
~~~

**Không được cố định một mốc 30 giây/5 phút** cho thời gian quyền một lần còn hợp lệ; Android phụ thuộc hành vi app, trạng thái foreground và các quy tắc hệ thống. Trên các điều kiện nhất định, ứng dụng có thể tiếp tục dùng grant trong một thời gian ngắn ở nền; không dựa vào đó để thiết kế quyền truy cập bền vững.

### 13.2. Android có thể kết thúc process khi permission bị thu hồi

Khi người dùng thu hồi quyền một lần hoặc Android loại bỏ quyền, app có thể bị hệ thống kết thúc process để bảo đảm thành phần đang dùng dữ liệu không tiếp tục truy cập. **Không mong chờ callback “onPermissionRevoked” luôn được gửi tới ViewModel đang sống**. Hãy xây luồng khởi động lại có thể phục hồi từ Room và kiểm quyền lại.

### 13.3. Auto-reset cho ứng dụng ít dùng

Hệ điều hành có cơ chế tự đặt lại một số runtime permissions của ứng dụng không dùng trong thời gian dài, tùy API level/target và chính sách. Khi người học mở lại, quyền có thể trở về Denied dù lần trước họ đã chọn Allow.

Test một app đã dùng lâu không thể chỉ dựa vào state trong DataStore. Cần `checkSelfPermission` khi quay lại tính năng; việc auto-reset không đồng nghĩa người dùng vừa nhấn Deny trong dialog.

### 13.4. Khác biệt giữa “Only this time” và “Deny”

“Only this time” cho phép thao tác trong **một phạm vi thời gian/hành vi**, rồi có thể bị thu hồi; “Deny” không cấp quyền tại thời điểm đó. Với UI app, cả hai có thể dẫn đến `Denied` khi người học mở lại, nhưng lịch sử và kỳ vọng UX khác nhau. Không tự ghi “người dùng đã từ chối” chỉ vì lần sau kiểm được Denied.

## 14. Vị trí gần đúng so với chính xác: test cả mức grant

Trên Android 12 (API 31)+, khi app yêu cầu vị trí foreground, người dùng có thể chọn **Approximate / Gần đúng** thay vì **Precise / Chính xác**. Yêu cầu `ACCESS_FINE_LOCATION` không bảo đảm được cấp độ chính xác cao.

Nếu cần mức chính xác tối đa trên API phù hợp, Android yêu cầu ứng dụng **yêu cầu `ACCESS_COARSE_LOCATION` cùng với `ACCESS_FINE_LOCATION`** thay vì chỉ gửi FINE riêng trên các thiết bị hiện đại.

~~~xml
<uses-permission
    android:name="android.permission.ACCESS_COARSE_LOCATION" />
<uses-permission
    android:name="android.permission.ACCESS_FINE_LOCATION" />
~~~

Compose dùng `RequestMultiplePermissions`:

~~~kotlin
@Composable
fun LocationPermissionButton(
    onCapabilityChanged: (Boolean, Boolean) -> Unit
) {
    val context = LocalContext.current

    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestMultiplePermissions()
    ) { _ ->
        val coarse = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_COARSE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        val fine = ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.ACCESS_FINE_LOCATION
        ) == PackageManager.PERMISSION_GRANTED

        onCapabilityChanged(coarse, fine)
    }

    Button(
        onClick = {
            launcher.launch(
                arrayOf(
                    Manifest.permission.ACCESS_COARSE_LOCATION,
                    Manifest.permission.ACCESS_FINE_LOCATION
                )
            )
        }
    ) {
        Text("Chọn quyền vị trí")
    }
}
~~~

Đây là snippet cho Android version hỗ trợ mô hình trên; cần policy phù hợp cho thiết bị cũ và nên **check quyền hiện có trước khi launch** trong ứng dụng thực, thay vì luôn xin lại khi nhấn. Callback của RequestMultiplePermissions còn cung cấp map grant kết quả; ở đây ta chủ động kiểm lại hệ thống. `coarse=true, fine=false` là một trạng thái hợp lệ cần hỗ trợ, không phải lỗi.

### 14.1. Ma trận vị trí

| COARSE | FINE | Cách ứng dụng nên hiểu |
|---|---|---|
| False | False | Chưa có quyền vị trí phù hợp |
| True | False | Chỉ có mức gần đúng; có thể dùng API/UX không cần chính xác |
| True | True | Có quyền mức chính xác hơn, nhưng tọa độ thực vẫn phụ thuộc thiết bị/môi trường |
| False | True | Không nên dựa vào tổ hợp này như trạng thái UI tiêu chuẩn; đọc quyền thật và contract Android |

Nếu ghi chú chỉ cần gắn tên khu vực, **coarse** có thể đủ. Không ép precise vì một tính năng không thật sự cần.

### 14.2. Đổi mức chính xác có thể tạo lại tiến trình

Khi người dùng chuyển từ Precise sang Approximate trong Settings, ứng dụng cần đọc lại cả hai quyền và xử lý quy tắc Android có thể kết thúc process khi mức truy cập thay đổi. Không chỉ cập nhật `accuracy=HIGH` từ ViewModel cũ.

### 14.3. Background location là luồng khác

`ACCESS_BACKGROUND_LOCATION` có chính sách đặc biệt và trên các API mới không nên gộp yêu cầu foreground/background tùy tiện vào một lần xin. Bài này tập trung vào foreground; nếu ứng dụng ghi chú chỉ gắn vị trí khi user nhấn, thường **không cần** background location.

## 15. Android 13+ POST_NOTIFICATIONS: quyền không đồng nghĩa channel

Trên Android 13 (API 33)+, ứng dụng có thể cần runtime permission `POST_NOTIFICATIONS` để đăng nhiều loại thông báo thông thường (có ngoại lệ được Android quy định). Manifest:

~~~xml
<uses-permission
    android:name="android.permission.POST_NOTIFICATIONS" />
~~~

Trước khi post, kiểm:

~~~kotlin
fun mayPostNoteNotifications(
    context: Context
): Boolean {
    val runtimeAllowed =
        Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) == PackageManager.PERMISSION_GRANTED

    return runtimeAllowed &&
        NotificationManagerCompat
            .from(context)
            .areNotificationsEnabled()
}
~~~

Hàm này **chưa kiểm riêng trạng thái một notification channel cụ thể**. Trên Android 8.0+, channel cần được tạo và người dùng có thể tắt riêng channel dù app permission vẫn có. Không dùng Boolean `notificationPermissionGranted` như bảo đảm notification chắc chắn sẽ hiển thị.

### 15.1. Permission notification cũng có thể đổi qua Settings

Người dùng có thể từ chối dialog hoặc tắt thông báo. Khi quay lại app, kiểm lại permission và trạng thái notification manager. Không tự xin POST_NOTIFICATIONS ở mọi lần mở app; giải thích theo ngữ cảnh khi người học bật tính năng nhắc học.

### 15.2. Từ chối notification không được phá ghi chú Room

Nếu người học từ chối quyền thông báo, họ vẫn có quyền lưu/sửa ghi chú và đồng bộ bình thường. WorkManager vẫn xử lý nghiệp vụ theo điều kiện hợp lệ; app có thể dùng in-app inbox hoặc màn lịch nhắc. Không coi “không có notification trên status bar” đồng nghĩa sync thất bại.

### 15.3. Không kiểm permission để đo chính xác số thông báo đã được hiển thị

Android có thể lọc, gom hoặc không hiển thị thông báo do channel/user settings/quiet modes. Kết quả `notify()` không phải ACK người học đã nhìn thấy. Nếu sự kiện cần xử lý, hãy lưu nghiệp vụ ở Room/server, không gửi một notification như nguồn sự thật duy nhất.

## 16. Android 14+ ảnh được chọn và Photo Picker

Với ứng dụng ghi chú cần **chọn một ảnh từ thư viện**, Android Photo Picker thường là lựa chọn có quyền tối thiểu hơn so với xin toàn bộ quyền đọc ảnh.

~~~kotlin
@Composable
fun PickPhotoButton(
    onPicked: (Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.PickVisualMedia()
    ) { uri ->
        if (uri != null) onPicked(uri)
    }

    Button(
        onClick = {
            launcher.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia.ImageOnly
                )
            )
        }
    ) {
        Text("Chọn ảnh có sẵn")
    }
}
~~~

Dự án cần các imports `Uri`, Activity Result contracts/Compose và dependencies thích hợp. **Photo Picker URI grant** không phải quyền mở toàn bộ kho ảnh, và không đồng nghĩa luôn có đường dẫn File; ứng dụng đọc qua `ContentResolver` và sao chép khi muốn sử dụng offline lâu dài.

### 16.1. Selected Photos Access trên Android 14

Với app **tự dùng media permissions** để truy cập thư viện, Android 14 hỗ trợ cơ chế chọn ảnh/video cụ thể, liên quan `READ_MEDIA_VISUAL_USER_SELECTED` và trạng thái chỉ truy cập một tập con. Việc triển khai phụ thuộc `targetSdkVersion` và luồng permission của app.

Không coi `READ_MEDIA_IMAGES` không được cấp toàn bộ là “từ chối hết ảnh” nếu hệ thống/user chỉ cho một tập chọn. Cũng đừng bắt app chọn đúng một ảnh phải xin quyền rộng khi Photo Picker giải quyết tốt hơn.

### 16.2. Tại sao phần này liên quan rotation/reopen?

Ảnh được chọn có thể đi qua Activity Result API, và URI grant cũng có vòng đời riêng. Sau Activity recreation, callback/URI cần được quản lý đúng; sau reboot nếu muốn dùng ảnh đã nhập dài hạn, ứng dụng phải kiểm quyền URI hoặc **copy bản ảnh vào app-private storage** lúc còn quyền. Đó là **quyền theo URI**, không đồng nhất với runtime CAMERA permission.

### 16.3. Tránh test sai nhu cầu

Nếu người học chọn Photo Picker và app **không sử dụng CameraX**, một test “CAMERA denied thì không được chọn ảnh” là sai. Một tính năng tốt có thể tiếp tục hoạt động mà không cần CAMERA. Bài kiểm thử nên dựa trên **API và quyền cần thiết thực tế**, không dựa tên chức năng “ảnh”.

## 17. Microphone, Bluetooth và các quyền thiết bị khác

Nguyên tắc khôi phục có thể áp dụng cho thiết bị khác, nhưng **mỗi permission có semantics riêng**:

| Tính năng | Permission/API điển hình | Kiểm thử đặc biệt |
|---|---|---|
| Ghi âm qua microphone | `RECORD_AUDIO` | Only this time; privacy toggles, app background |
| Quét thiết bị Bluetooth trên Android 12+ | `BLUETOOTH_SCAN` | Nearby devices permission, thiết bị hỗ trợ Bluetooth |
| Kết nối Bluetooth trên Android 12+ | `BLUETOOTH_CONNECT` | Permission và thiết bị thực sự đang bật |
| CameraX preview | `CAMERA` | Grant, one-time, resource đang bận |
| Vị trí foreground | COARSE/FINE | Approximate vs Precise |
| Nhắc học bằng notification | `POST_NOTIFICATIONS` từ API 33 trong trường hợp áp dụng | App permission, channel, user settings |

Ví dụ một app có permission microphone được cấp nhưng toggle riêng tư của hệ điều hành đang chặn microphone: kiểm tra permission chưa đủ để bảo đảm dữ liệu âm thanh có thể thu được. Mỗi API thiết bị cần xử lý **availability** và **operation failure** ngoài bước grant.

### 17.1. Bluetooth permission thay đổi theo API level

Các quyền Bluetooth thời Android 12+ khác phiên bản cũ; không xin `ACCESS_FINE_LOCATION` một cách máy móc cho mọi app Bluetooth mới. Xác định scan/advertise/connect, API level, target SDK và mục đích sử dụng trước khi khai báo. Tách kiểm thử “permission granted” khỏi “Bluetooth adapter đang bật”.

### 17.2. Không khởi động service khi quyền không còn

Nếu chức năng ghi âm hoặc camera đang chạy, rồi permission bị thu hồi, app phải xử lý tài nguyên đóng/dừng theo lifecycle và lỗi hệ thống. Không coi quyền được cấp hôm qua là giấy phép để Worker/background service bật camera/mic khi người dùng không tương tác; các giới hạn Android về background và foreground services vẫn áp dụng.

## 18. ViewModel, Room và WorkManager phối hợp thế nào?

### 18.1. Phân chia trách nhiệm

~~~mermaid
flowchart TD
    UI["Compose: user nhấn Mở camera"] --> Check["Android permission gateway"]
    Check -->|Denied| Rationale["Màn giải thích / launcher"]
    Rationale --> Dialog["Permission dialog do hệ thống quản lý"]
    Dialog --> Recheck["checkSelfPermission lần nữa"]
    Check -->|Granted| Session["Kiểm account + note trong repository"]
    Recheck -->|Granted| Session
    Recheck -->|Denied| Denied["Fallback: chọn ảnh / ghi chú văn bản"]
    Session -->|Valid| Camera["CameraX + lifecycle"]
    Camera --> File["Lưu attachment app-private"]
    File --> Room["Room metadata theo account + note"]
    Room --> Worker["WorkManager upload khi được phép"]
    Room --> UIState["StateFlow của ViewModel"]
    UIState --> UI
~~~

**Compose** hiển thị trạng thái và launch yêu cầu từ thao tác người dùng. **Permission gateway** đọc quyền thật từ hệ thống. **SessionRepository** quyết định tài khoản và note người học được phép thao tác. **Room** giữ bản nháp/file metadata. **WorkManager** đồng bộ dữ liệu đã được lưu khi đủ điều kiện và quyền online phù hợp.

### 18.2. ViewModel nên giữ những gì?

Có thể giữ:

~~~kotlin
data class PendingCapture(
    val accountId: String,
    val noteId: String,
    val sessionEpoch: Long
)

data class CaptureUiState(
    val pending: PendingCapture? = null,
    val isSaving: Boolean = false,
    val errorMessage: String? = null
)
~~~

Không lưu raw `Camera`, `LifecycleOwner`, `Activity` hoặc token trong ViewModel/SavedStateHandle. Không dùng `CaptureUiState.isGranted` được lưu bền vững để gọi API; nếu UI muốn hiển thị grant, hãy lấy snapshot permission từ gateway và refresh theo lifecycle.

### 18.3. Room lưu bản nháp độc lập với permission

Người học không cấp camera vẫn có thể nhập văn bản hoặc chọn ảnh qua picker theo policy. Nếu CAMERA bị từ chối giữa chừng, **không xóa note A/N42 hay đính kèm đã lưu**. Permission flow chỉ kiểm soát lời gọi API thiết bị; nghiệp vụ Room phải được bảo vệ bằng transaction/owner đúng.

### 18.4. WorkManager không thể xin runtime permission tương tác

Worker thường chạy khi không có Activity foreground. **Không launch permission dialog từ Worker.** Với tác vụ cần camera/microphone do user khởi động, xin quyền ở màn tương tác và thực thi theo lifecycle/quy tắc background phù hợp; nếu đến lúc Worker chạy mà quyền thiếu, Worker phải xử lý trạng thái thiếu quyền theo nghiệp vụ (ví dụ WAITING_PERMISSION hoặc chờ người dùng mở app), không tự tạo dialog nền.

Một thiết kế tốt thường không cần camera trong Worker: ảnh đã được chụp, lưu app-private; Worker chỉ upload bytes file đã lưu. Việc upload **không yêu cầu CAMERA permission** chỉ vì nguồn ảnh ban đầu từ camera.

### 18.5. Tách quyền thiết bị và quyền backend

CAMERA được Android cấp cho package, không cho phép dùng account B để gắn ảnh vào ghi chú A/N42. Khi user logout A, callback camera tới muộn phải kiểm session epoch trước khi ghi attachment. Khi upload, Worker dùng credential đúng owner và idempotency key/command ID theo contract server.

## 19. Kiểm lại quyền ngay trước API call và xử lý race

Một app có thể:

~~~text
T0: checkSelfPermission(CAMERA) -> GRANTED.
T1: Người dùng vào Settings/Android thu hồi quyền.
T2: App gọi API camera dựa trên snapshot T0.
T3: API ném SecurityException hoặc kết thúc stream/camera session.
~~~

Đây là loại **time-of-check/time-of-use race (TOCTOU)**. Không có Boolean hay callback nào loại bỏ hoàn toàn khả năng trạng thái đổi giữa hai mốc. Cần:

1. Check permission khi bắt đầu thao tác.
2. Giới hạn thời gian giữa check và use.
3. Xử lý permission loss và lỗi CameraX/provider đúng cách.
4. Dừng/đóng tài nguyên khi lifecycle không còn phù hợp.
5. Recheck khi quay lại foreground thay vì tin cache.

### 19.1. Ví dụ guard tại boundary dùng API

~~~kotlin
sealed interface CameraOpenResult {
    data object Started : CameraOpenResult
    data object PermissionRequired : CameraOpenResult
    data class Unavailable(val reason: String) : CameraOpenResult
}

suspend fun startCameraWhenAllowed(
    context: Context,
    session: SessionRepository,
    camera: CameraController,
    pending: PendingCapture
): CameraOpenResult {
    if (!isCameraGranted(context)) {
        return CameraOpenResult.PermissionRequired
    }
    if (!session.isCurrentOwner(
            pending.accountId,
            pending.sessionEpoch
        )
    ) {
        return CameraOpenResult.Unavailable("Phiên đã thay đổi")
    }

    return try {
        camera.startForNote(pending.noteId)
        CameraOpenResult.Started
    } catch (_: SecurityException) {
        CameraOpenResult.PermissionRequired
    } catch (_: CameraAccessException) {
        CameraOpenResult.Unavailable("Camera chưa sẵn sàng")
    }
}
~~~

Đây là **pseudocode Kotlin kiến trúc**: `SessionRepository` và `CameraController` là interface do ứng dụng định nghĩa; CameraX có các kiểu lỗi/callback riêng và không nhất thiết ném `CameraAccessException` theo cách Camera2. Khi triển khai, map lỗi theo API camera thực tế, kể cả error callback/async errors, và giải phóng resource. Hàm nhằm minh họa **hai lớp guard: Android permission + account/note owner**.

### 19.2. Không dùng check ở tầng UI làm điều kiện duy nhất

Nếu Composable từng đọc `granted=true` rồi user đổi app Settings, tầng CameraRepository/CameraX vẫn phải kiểm ở lúc thao tác. UI state chỉ để trình bày và cho user chọn hành động, không làm cơ chế kiểm soát cuối cùng.

### 19.3. Khi quyền bị thu hồi, app có thể không kịp catch

Một số trường hợp Android kết thúc process khi revoke. Đừng viết test chỉ chờ exception rồi cho rằng mọi thiết bị sẽ ném; test cả **mở lại process mới** và kiểm trạng thái Denied. Hành vi nào xảy ra phụ thuộc API level và cách thu hồi quyền.

## 20. Không xin quyền lặp bởi recomposition hay hai thao tác đồng thời

Một người học nhấn nút xin quyền rồi xoay màn ngay lập tức. Nếu UI tự launch trong `LaunchedEffect(granted)` mỗi lần thấy denied, có thể kích hoạt request lặp ngay sau Deny.

### 20.1. Anti-pattern

~~~kotlin
@Composable
fun WrongGate(granted: Boolean) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission()
    ) { /* ... */ }

    LaunchedEffect(granted) {
        if (!granted) {
            launcher.launch(Manifest.permission.CAMERA)
        }
    }
}
~~~

Nếu user từ chối, `granted=false` vẫn còn; Activity recreation có thể khiến effect chạy lại. Đây là một UX khó chịu và có thể gây thêm hạn chế request.

### 20.2. In-flight request nên được điều phối

Với UI phức tạp, có thể đặt một coordinator theo quyền:

~~~kotlin
data class PermissionRequestState(
    val requestedByUser: Boolean = false,
    val requestInProgress: Boolean = false,
    val requestedActionId: Long? = null
)
~~~

Trước khi gọi `launcher.launch()`, kiểm request không đang chạy. Khi callback đến, xác minh permission thật và cập nhật state; khi lifecycle phục hồi mà callback bị mất, không giữ `requestInProgress=true` vô hạn. **Không dùng flag này để tái launch vô điều kiện.** Đây là cơ chế chống duplicate UX, không phải bằng chứng grant hay guarantee callback.

### 20.3. Nhiều tính năng cùng cần một quyền

Ví dụ cả chụp ảnh ghi chú và quét tài liệu đều cần CAMERA. Nếu hai màn cùng có launcher hoạt động, phải có quy tắc tác vụ nào đang được user chủ động chọn, và không để callback của “Quét mã QR” thực thi “Chụp ảnh N42”. Một permission coordinator có thể giữ pending action ID/owner; đừng dùng một Boolean global “permission granted → chạy mọi hành động đang chờ”.

## 21. Lịch sử xin quyền và màn Settings không tự đồng bộ

Có thể lưu một chút metadata UX:

~~~kotlin
data class PermissionPromptHistory(
    val cameraAskedBefore: Boolean = false,
    val cameraLastRationaleShown: Boolean = false
)
~~~

Nhưng trạng thái này có thể stale nếu app được restore, dữ liệu bị clear hoặc người dùng đổi permission ngoài app. Khi user quay lại từ Settings:

~~~text
onResume
  -> checkSelfPermission()
  -> cập nhật UI Ready/NeedsPermission
  -> không tự giả định callback RequestPermission đã tới
  -> người dùng tiếp tục hành động khi chọn
~~~

### 21.1. “Don't ask again” không có API phân biệt tuyệt đối

Android không cho một Boolean công khai đơn giản “đã từ chối vĩnh viễn” cho mọi permission/phiên bản. Kết hợp permission hiện tại, lịch sử UX và `shouldShowRequestPermissionRationale` để chọn thông điệp; thử request chỉ khi thích hợp và cho đường Settings dễ hiểu, không liên tục ép.

### 21.2. Permission changed ngoài app không cần dữ liệu đám mây

Đây là trạng thái cục bộ của Android. Không gọi backend để xác định CAMERA đã cấp hay chưa. Ngược lại, một token backend vẫn hợp lệ không làm Camera permission thành Granted. Mỗi tầng có nguồn sự thật riêng.

### 21.3. App mở lại sau nhiều tháng

Một app offline-first có thể còn dữ liệu Room và pending WorkManager, nhưng permission runtime đã auto-reset. App vẫn hiển thị ghi chú đã lưu, không tự xin lại CAMERA khi cold start; khi user chủ động mở camera, hệ thống có thể hỏi lại theo API và policy hiện tại.

## 22. Thiết kế kiểm thử theo ba tầng

Một permission dialog là thành phần **do Android hiển thị**, không phải Composable của ứng dụng. Vì vậy, một test gọi trực tiếp callback `granted=true` không chứng minh người dùng thật sẽ thấy cùng kết quả sau xoay màn hình hoặc khởi động lại.

| Tầng | Công cụ phù hợp | Kiểm được gì? | Không nên kết luận |
|---|---|---|---|
| **Unit test** | JUnit, coroutine test, fake PermissionGateway | State machine, dữ liệu pending, nhánh từ chối/fallback | Dialog hệ thống thật có xuất hiện/hoạt động ra sao |
| **Instrumented UI test** | AndroidX Test, ActivityScenario, Compose UI Test, UiAutomator khi cần | Activity recreation, UI sau grant/deny, app + system surfaces | Mọi thiết bị/hãng đều có cùng text hoặc timing |
| **Device/QA test** | Emulator + thiết bị thật, Settings, thay đổi quyền, reboot | One-time, auto-reset mô phỏng, process restart, quyền đặc biệt | Một lần chạy chứng minh mọi API/nhà sản xuất giống nhau |

### 22.1. Định nghĩa “PASS” trước khi test

Một test permission **không** đạt chỉ vì dialog xuất hiện. Kết quả cần bao gồm:

- Request chỉ xuất hiện khi có thao tác chủ động đúng chức năng.
- Callback hoặc lần `onResume` tiếp theo khiến UI đọc trạng thái quyền thật.
- Khi Denied, không gọi CameraX và có fallback.
- Khi Granted, tính năng được gọi nếu account/note đang hợp lệ.
- Rotation không tạo thêm request không mong muốn.
- Mở lại app không tin grant cũ từ DataStore/ViewModel.
- Process bị kill hoặc permission bị revoke không làm mất bản nháp Room.
- Không dùng token/backend permission để giả mạo runtime permission.

### 22.2. Một fixture không thể kiểm mọi trạng thái hệ thống

Các trường hợp **Never asked**, **Denied once**, **Denied repeatedly**, **Granted**, **One-time expired**, **revoked in Settings**, **auto-reset**, **precise/coarse** cần fixture tương ứng. Đừng cố tuần tự thực hiện hết trong một test duy nhất rồi đoán state cuối, bởi thao tác trước có thể thay đổi lịch sử permission dialog.

### 22.3. Test trên API levels dự án hỗ trợ

Ít nhất nên có một API mức thấp nhất ứng dụng hỗ trợ, một phiên bản Android hiện đại và các mốc thay đổi quyền phù hợp tính năng. Không cần test mọi API trong cùng một test run nếu môi trường giới hạn, nhưng phải ghi rõ device API, target SDK và feature tested.

## 23. Unit test reducer: không phụ thuộc dialog hệ thống

Tách quyết định UI thành hàm thuần để test nhanh. Ví dụ state model:

~~~kotlin
data class CameraGateModel(
    val granted: Boolean = false,
    val requestInFlight: Boolean = false,
    val pendingActionId: Long? = null
)

sealed interface CameraGateEvent {
    data class PermissionObserved(
        val granted: Boolean
    ) : CameraGateEvent

    data class RequestStarted(
        val actionId: Long
    ) : CameraGateEvent

    data class RequestFinished(
        val observedGranted: Boolean
    ) : CameraGateEvent

    data object ActionCancelled : CameraGateEvent
}

fun reduceCameraGate(
    current: CameraGateModel,
    event: CameraGateEvent
): CameraGateModel = when (event) {
    is CameraGateEvent.PermissionObserved ->
        current.copy(granted = event.granted)

    is CameraGateEvent.RequestStarted ->
        current.copy(
            requestInFlight = true,
            pendingActionId = event.actionId
        )

    is CameraGateEvent.RequestFinished ->
        current.copy(
            granted = event.observedGranted,
            requestInFlight = false
        )

    CameraGateEvent.ActionCancelled ->
        current.copy(
            requestInFlight = false,
            pendingActionId = null
        )
}
~~~

Đây là hàm minh họa **trạng thái UI**, không tự gọi Android và không tự mở camera. Tầng controller quyết định khi nào xóa pendingActionId sau khi dùng thành công hoặc người dùng hủy. Nếu app không nhận callback vì process death, bootstrap/onResume phải đọc permission rồi xử lý trạng thái “requestInFlight” cũ, không giữ vĩnh viễn.

### 23.1. Test grant rồi revoke sau khi UI đã hiển thị Ready

~~~kotlin
@Test
fun observedRevocationOverridesOldGrantedState() {
    val previous = CameraGateModel(granted = true)

    val current = reduceCameraGate(
        previous,
        CameraGateEvent.PermissionObserved(false)
    )

    assertFalse(current.granted)
}
~~~

Điều cần test là **bằng chứng mới từ Android ghi đè snapshot UI cũ**, không phải bool đã lưu trong DataStore vẫn là true.

### 23.2. Test xoay màn không tự khởi tạo request mới

~~~kotlin
@Test
fun permissionObservationDoesNotStartRequest() {
    val previous = CameraGateModel(
        granted = false,
        requestInFlight = false
    )

    val current = reduceCameraGate(
        previous,
        CameraGateEvent.PermissionObserved(false)
    )

    assertFalse(current.requestInFlight)
    assertNull(current.pendingActionId)
}
~~~

`PermissionObserved` tương ứng màn được tạo lại/onResume. Yêu cầu permission mới chỉ bắt đầu khi user bấm nút, không do một lần re-observation.

### 23.3. Test denied giữ dữ liệu nghiệp vụ

~~~text
Given:
  Room chứa note A/N42 và một bản nháp đã lưu.
  Fake PermissionGateway báo Denied.

When:
  User thử mở camera.

Then:
  Không gọi CameraController.start().
  UI cho chọn Photo Picker hoặc tiếp tục gõ văn bản.
  Room không bị xóa hay sửa note không liên quan.
~~~

Với một fake repository, có thể assert số lần gọi CameraController bằng 0. Không cần dựng permission dialog thật cho test logic này.

### 23.4. Kiểm tra account trước khi tiếp tục sau grant

~~~text
T0: User A yêu cầu camera cho A/N42 ở sessionEpoch=5.
T1: Trong lúc dialog, session đổi sang B/epoch=6.
T2: Callback PermissionGranted đến.
Expected:
  Không mở camera rồi gắn ảnh vào B/N42.
  Không tự chuyển session về A.
  Cho user chọn lại hành động theo account hiện tại.
~~~

CAMERA grant thuộc Android package; **không** phải grant truy cập note A/N42. Đây là một unit/integration test quan trọng với app đa tài khoản.

## 24. Instrumented tests: Activity recreation và permission thực

Một test với quyền đã được cấp sẵn có thể dùng `GrantPermissionRule`:

~~~kotlin
@get:Rule
val permissionRule: GrantPermissionRule =
    GrantPermissionRule.grant(
        Manifest.permission.CAMERA
    )

@get:Rule
val composeRule =
    createAndroidComposeRule<MainActivity>()

@Test
fun cameraActionRemainsAvailableAfterActivityRecreation() {
    composeRule.onNodeWithText("Mở camera")
        .assertExists()

    composeRule.activityRule.scenario.recreate()

    composeRule.onNodeWithText("Mở camera")
        .assertExists()
}
~~~

Đây là **khung instrumented test**, yêu cầu Activity UI/semantics có text phù hợp, `MainActivity` được khởi động tại màn camera gate và imports AndroidX Test/Compose/JUnit đúng. `GrantPermissionRule` cấp quyền cho test; nó không chứng minh system dialog grant/deny đã hoạt động, và không nên dùng rule đó trong test muốn bắt đầu ở trạng thái Denied.

### 24.1. ActivityScenario.recreate không phải process death

`scenario.recreate()` tái tạo Activity để kiểm tra configuration-like recreation và state handling. Nó **không** mô phỏng đầy đủ process death hay permission auto-reset. Để test điều kiện này, cần môi trường instrumented/device phù hợp và kiểm tra persistence/process mới.

### 24.2. Đừng phụ thuộc text hệ thống cho mọi thiết bị

Permission dialog do Android và nhà sản xuất render; chữ “While using the app”, “Only this time”, “Allow” có thể khác theo ngôn ngữ/API. **UiAutomator** có thể điều khiển system UI khi cần end-to-end test, nhưng selector dựa nguyên văn text dễ flaky. Ưu tiên quan sát kết quả permission và thao tác nghiệp vụ, dùng resource ID/khả năng test ổn định khi có.

### 24.3. Test rotate khi dialog đang hiển thị

Quy trình instrumented/device:

1. Reset permission về Denied trong fixture.
2. Mở màn có nút `Cấp quyền camera`.
3. User/test nhấn đúng một lần; xác nhận dialog xuất hiện.
4. Đổi orientation trong lúc dialog hiện (nếu thiết bị/OS cho phép).
5. Chọn Allow hoặc Deny.
6. Xác minh app chỉ thực hiện một hành động tương ứng, không có prompt thứ hai do recomposition.
7. Thử tiếp một lần sau Activity recreation; kết quả từ `checkSelfPermission` phải khớp trạng thái thật.

Trên một số thiết bị, hệ thống có thể giữ/đóng/biến đổi dialog khi orientation thay đổi. Test **invariant ứng dụng** thay vì khẳng định animation/layout của dialog giống hệt mọi phiên bản Android.

### 24.4. Test quyền đang bị Denied

Nếu test cần Denied, tạo fixture cài đặt/clear app data hoặc thu hồi quyền trước test và tránh GrantPermissionRule. Nếu `pm revoke` được dùng trong khi app đang chạy, Android có thể kết thúc process; công cụ test cần chuẩn bị khởi động lại và không giả định cùng ActivityScenario tiếp tục tồn tại.

### 24.5. Test sau mở Settings

1. Từ màn permission-denied, người học chọn **Mở cài đặt**.
2. Trong trang app permission, cho phép CAMERA.
3. Quay lại app.
4. `ON_RESUME` gọi `checkSelfPermission`, UI chuyển sang Ready.
5. Không tự mở camera nếu app không có pending action có chủ đích.
6. Vào Settings lần nữa, từ chối CAMERA, quay lại; UI không còn Ready.
7. Không đòi callback `RequestPermission` phải chạy sau bước 6.

Một thiết bị có thể kill app khi revoke; trong trường hợp đó, mở lại phải khởi tạo process mới và vẫn phản ánh Denied.

## 25. Kiểm thử process death, force-stop và quyền một lần

Đây là những ca cần kiểm ngoài ActivityScenario.recreate().

### 25.1. Process chết khi request đang chờ

~~~text
1. User A/N42 yêu cầu quyền CAMERA.
2. Permission dialog đang hiển thị hoặc thao tác bị gián đoạn.
3. Process bị hệ điều hành kết thúc theo một đường test hợp lệ.
4. Người học mở lại ứng dụng.
5. App đọc session/account/note từ persistence/owner đúng.
6. App recheck CAMERA permission.
7. Nếu permission đã cấp và pending action còn hợp lệ:
   chỉ tiếp tục theo UX policy.
8. Nếu quyền chưa cấp hoặc pending action không còn:
   quay về màn an toàn, không tự mở camera.
~~~

**Không giả định** mọi cách kết thúc process vẫn gửi callback cũ. Đặc biệt, `am force-stop` là hành vi người dùng/ADB buộc dừng, khác process death do hệ thống: không dùng nó như bằng chứng tương đương cho khôi phục saved state.

### 25.2. ADB mô phỏng thay đổi quyền (môi trường test riêng)

Ví dụ lệnh dưới đây chỉ để **minh họa thao tác QA**, không chạy trong môi trường production của người dùng:

~~~bash
adb shell pm revoke \
  com.example.learningnotes \
  android.permission.CAMERA

adb shell pm grant \
  com.example.learningnotes \
  android.permission.CAMERA
~~~

Package name `com.example.learningnotes` là giả định; thiết bị phải cài app có khai báo permission và cho phép thao tác qua shell phù hợp. `pm grant/revoke` không mô phỏng hoàn toàn UX của dialog **Only this time**, rationale, hệ thống reset tự động hoặc policy của từng hãng.

### 25.3. Force stop không phải background bình thường

~~~bash
adb shell am force-stop com.example.learningnotes
~~~

Lệnh force-stop có thể ảnh hưởng WorkManager/scheduled jobs và vòng đời task, khác người học chỉ bấm Home. Đừng dùng một kết quả force-stop để tuyên bố ứng dụng sẽ có cùng callback và cùng trạng thái khi Android tự thu hồi RAM.

### 25.4. Ca Only this time

Với API 30+ hỗ trợ:

- Người học chọn **Only this time** cho CAMERA.
- Mở camera và hoàn thành một lần chụp khi còn quyền.
- Rời app, đợi hệ thống kết thúc quyền theo điều kiện thiết bị.
- Mở lại app, xác minh thực tế có thể chuyển về Denied.
- Nhấn camera mới yêu cầu lại theo luồng thích hợp.
- Không có frame nào app tiếp tục dùng camera chỉ vì savedState `granted=true`.

Không dùng bộ đếm giây cố định để suy chính xác khi nào quyền một lần hết hiệu lực.

### 25.5. Ca app không dùng trong thời gian dài

Auto-reset có thể khiến các quyền dangerous đã cấp bị đặt lại khi app không dùng trong thời gian dài. Trong QA, có thể dùng các công cụ mô phỏng/settings thích hợp theo API level hoặc mô phỏng trạng thái Denied sau khi khởi động lại. Quan trọng nhất là app **không sụp đổ và không gọi API khi quyền không còn**.

## 26. Ma trận kiểm thử permission flow

| Ca | Fixture/điều kiện | Kết quả mong đợi |
|---|---|---|
| 1 | Chưa từng xin CAMERA | Không tự mở dialog ở splash |
| 2 | Người học nhấn Mở camera khi Denied | Xin quyền đúng thao tác |
| 3 | Allow | Recheck và chỉ mở camera khi account/note hợp lệ |
| 4 | Deny | Không gọi CameraX; có fallback |
| 5 | Deny nhiều lần | Không spam dialog, có UX Settings phù hợp |
| 6 | shouldShowRationale=false trước lần đầu | Không kết luận “permanent denial” |
| 7 | shouldShowRationale=true | Có rationale giải thích và nút bỏ qua |
| 8 | Xoay màn khi dialog hiện | Không tạo hai request ngoài ý muốn |
| 9 | Xoay sau khi Granted | UI kiểm quyền thật, không mất bản nháp |
| 10 | Xoay sau khi Denied | Không tự launch lại |
| 11 | Đổi dark mode/locale/font size | State và launcher nhất quán |
| 12 | onResume sau mở Settings, cấp quyền | UI phản ánh Granted |
| 13 | onResume sau mở Settings, từ chối | UI phản ánh Denied |
| 14 | Thu hồi quyền khi app active | Xử lý lỗi hoặc process restart |
| 15 | Android 11+ Only this time | Không giả định quyền vĩnh viễn |
| 16 | Mở lại sau one-time grant kết thúc | Recheck, xin lại theo thao tác |
| 17 | Auto-reset unused app permission | Không dùng cờ granted cũ |
| 18 | Force-stop rồi mở lại | Không mong callback cũ; recheck |
| 19 | Process death khi request pending | Không treo RequestInProgress mãi |
| 20 | Mở lại với account B, pending của A | Không gắn ảnh A vào note B |
| 21 | Permission Granted, camera bị app khác chiếm | Xử lý unavailable, không crash |
| 22 | Thiết bị không có camera | Có fallback phù hợp |
| 23 | CameraX operation lỗi sau permission check | Bắt/quan sát lỗi, giải phóng resource |
| 24 | Location COARSE=true, FINE=false | Chấp nhận approximate theo policy |
| 25 | Location denied cả hai | Không dùng location APIs trái quyền |
| 26 | Android 12+ user đổi Precise → Approximate | Recheck cả hai permission |
| 27 | Android 13+ POST_NOTIFICATIONS denied | Ghi chú vẫn sửa/sync được |
| 28 | Notifications permission granted nhưng channel tắt | Tôn trọng channel |
| 29 | Photo Picker chọn ảnh khi CAMERA denied | Vẫn chọn được ảnh nếu API cho phép |
| 30 | Android 14 selected photos scope | Không coi access subset như full library |
| 31 | SAF URI grant không tồn tại | Không mở file bằng guessed path |
| 32 | RECORD_AUDIO one-time hết hạn | Không tiếp tục ghi âm trái quyền |
| 33 | Bluetooth permission granted nhưng adapter off | Báo device unavailable |
| 34 | WorkManager chạy lúc CAMERA denied | Không tự mở runtime permission dialog |
| 35 | Room có bản nháp và permission bị revoke | Không xóa nội dung draft |
| 36 | User hủy rationale | Không tiếp tục xin quyền hoặc chặn toàn app |
| 37 | Callback grant tới sau account switch | Kiểm owner/epoch trước capture |
| 38 | Hệ thống kill app khi revoke | Cold start không render trạng thái stale |
| 39 | System dialog có bản dịch/UX khác | Test kết quả chức năng, không chỉ text |
| 40 | Nhiều permission requests cùng lúc | Có coordinator, không dùng callback sai tính năng |

### 26.1. Không cộng dồn các ca độc lập

Ví dụ “Denied nhiều lần”, “Only this time”, “Grant trong Settings” và “auto-reset” cần **reset fixture**. Nếu chạy tất cả liên tiếp không làm sạch lịch sử dialog và state hệ điều hành, test có thể đo sai nguyên nhân.

### 26.2. Kiểm tra UX chứ không chỉ Boolean

Ngoài `checkSelfPermission`, test nên xác nhận:

- Một màn giải thích không che nội dung ghi chú đang sửa.
- Người học có nút từ chối/hủy và vẫn dùng được chức năng không cần quyền.
- Camera không tự mở lại sau khi quay từ Settings nếu chưa có ý định hợp lệ.
- TalkBack đọc được nút “Cấp quyền camera” và trạng thái “Chưa cấp quyền”.
- Trong lúc app vừa foreground trở lại, UI không chớp “Đã cấp” dựa trên dữ liệu lưu cũ rồi mới sửa thành Denied.

## 27. Bài thực hành: kiểm thử camera qua xoay màn và mở lại ứng dụng

**Bối cảnh giả định:** ứng dụng Android tên `LearningNotes` sử dụng Kotlin, Jetpack Compose, ViewModel và Room. Người học A đang xem ghi chú `A/N42`, muốn chụp ảnh bảng bằng CameraX. Quyền CAMERA được yêu cầu khi người học nhấn nút; nếu không có quyền, họ vẫn có thể nhập ghi chú văn bản hoặc chọn một ảnh bằng Photo Picker.

### Dữ liệu dùng chung

| Thuộc tính | Giá trị |
|---|---|
| Tài khoản | A, ghi chú `A/N42` |
| Tính năng cần quyền | CameraX preview/chụp ảnh trong app |
| Permission | `android.permission.CAMERA` |
| UI | Compose với `rememberLauncherForActivityResult` |
| Nguồn quyền | `checkSelfPermission(CAMERA)` |
| Màn hình | `CameraPermissionGate` |
| Dữ liệu bản nháp | Room `A/N42` có nội dung đang lưu |
| Cơ chế khôi phục | ViewModel/pending action nhỏ, Room cho dữ liệu bền |
| Tác vụ nền | WorkManager upload file ảnh **sau khi chụp và lưu** |

Năm ca dưới đây là **độc lập**, mỗi ca reset fixture quyền và app state:

**Ca A — Xin quyền lần đầu:** CAMERA bắt đầu Denied; người học bấm nút, chọn Allow.

**Ca B — Xoay khi dialog hiển thị:** CAMERA Denied; người học yêu cầu rồi xoay màn trước khi chọn Allow/Deny.

**Ca C — Trở lại từ Settings:** Người học từ chối trước đó, đi tới App Settings, cấp quyền rồi quay lại.

**Ca D — Quyền một lần:** Trên thiết bị API 30+ hỗ trợ, người học chọn Only this time, rời app và sau đó mở lại khi grant không còn.

**Ca E — Thu hồi và đổi tài khoản:** Permission bị thu hồi, app có thể bị kill; khi mở lại active account là B, pending action cũ thuộc A/N42.

### Phần A — Mô hình UI

1. Viết hàm `isCameraGranted(context)`.
2. Viết state Checking, Ready, NeedsPermission và RequestInProgress.
3. Phân biệt pendingActionId với CAMERA grant.
4. Viết Composable xin quyền **từ button click**, không từ body recomposition.
5. Đặt observer ON_RESUME kiểm quyền thật khi trở lại Settings.
6. Thiết kế nút “Không phải lúc này” và fallback chọn ảnh.

### Phần B — Xử lý lifecycle

1. Ca B: vì sao xoay màn không được tạo request mới?
2. Ca C: vì sao callback `RequestPermission` không phải nguồn đảm bảo thông báo cấp quyền từ Settings?
3. Ca D: `rememberSaveable(granted=true)` có phải đủ không?
4. Ca E: nếu Android kết thúc process khi revoke, màn nên khôi phục bằng nguồn nào?
5. Giải thích vì sao `ActivityScenario.recreate()` không thay thế test process death thật.

### Phần C — Owner/Room/WorkManager

1. Nếu sau dialog người dùng đã chuyển A sang B, có được gắn ảnh mới vào B/N42 không?
2. Nếu CAMERA bị Denied, bản nháp A/N42 trong Room có bị xóa không?
3. Sau khi đã chụp và lưu file app-private, Worker upload có còn cần CAMERA không?
4. Nếu server không cho account B cập nhật A/N42, repository phải xử lý gì?
5. Tại sao một token backend hợp lệ không làm CAMERA permission thành Granted?

### Phần D — Kiểm thử

1. Unit test giả lập permission recheck → Denied dù state cũ là Granted.
2. Instrumented test Activity recreation khi permission đã Granted.
3. Device test rotation khi system dialog đang hiển thị.
4. Test onResume sau Settings grant và sau Settings revoke.
5. Test Only this time và reopen trên Android 11+.
6. Test account switch trong lúc dialog đang mở.
7. Test camera hardware unavailable dù quyền đã Granted.
8. Test denied vẫn dùng Photo Picker hoặc editor văn bản.

### Đáp án/gợi ý tự đối chiếu

| Ca | Kết quả mong đợi |
|---|---|
| A | Android grant được xác minh lại; mở camera đúng yêu cầu A/N42 |
| B | Không request trùng do rotation; sau dialog UI phản ánh trạng thái Android |
| C | ON_RESUME recheck; UI Ready nếu Android đã cấp, không cần callback cũ |
| D | Khi one-time permission kết thúc, reopen phải recheck và không tự mở camera |
| E | UI không tin grant cũ, không dùng pending action A để ghi dữ liệu B |

Chuỗi thao tác tiêu chuẩn:

~~~text
User action
  -> checkSelfPermission
  -> (nếu cần) hiển thị rationale
  -> RequestPermission.launch
  -> callback hoặc lifecycle recheck
  -> xác minh account/session/note
  -> kiểm tra quyền lần nữa trước camera API
  -> lưu attachment/Room
  -> WorkManager xử lý file đã lưu
~~~

**Tiêu chí đạt:** người học phải chứng minh app không xin quyền lặp do recreation, không dùng grant stale sau reopen, không làm mất note trong Room khi Denied và không trộn account A/B khi callback đến muộn.

## 28. Checklist QA trước khi phát hành

- [ ] Chỉ khai báo permission Android cần cho API thật.
- [ ] CameraX preview khác intent nhờ app camera bên ngoài chụp hộ.
- [ ] Photo Picker/SAF được ưu tiên khi chỉ cần chọn file do user quyết định.
- [ ] Không xin quyền ở Splash hoặc mọi lần Compose recomposition.
- [ ] Launcher được đăng ký đúng lifecycle, ổn định khi Activity recreate.
- [ ] Lời gọi launch xảy ra từ thao tác người dùng/intent hợp lệ có điều phối.
- [ ] Grant được đọc từ checkSelfPermission, không từ DataStore Boolean cũ.
- [ ] Callback RequestPermission được xác minh lại trước API call.
- [ ] ON_RESUME kiểm lại quyền sau Settings.
- [ ] Không coi shouldShowRationale=false là permanent denial chắc chắn.
- [ ] Có rationale hữu ích, nút từ chối và fallback không cần quyền.
- [ ] Không tự mở Settings ngay sau mỗi Deny.
- [ ] Có chính sách cho requestInFlight khi callback không trở lại.
- [ ] Có owner/session epoch cho pending camera action.
- [ ] Không giữ Camera/Activity object trong SavedStateHandle/ViewModel.
- [ ] Hoạt động khi rotation/dark mode/locale/font scale khiến UI recreate.
- [ ] Hoạt động sau process death và mở lại từ launcher.
- [ ] Không đồng nhất force stop với Activity recreation.
- [ ] Android 11+ Only this time được kiểm lại ở lần sử dụng tiếp theo.
- [ ] Android auto-reset không làm app dùng quyền stale.
- [ ] Android 12+ Approximate/Precise được hỗ trợ theo use case.
- [ ] Android 13+ POST_NOTIFICATIONS và notification channel được kiểm đúng.
- [ ] Android 14 selected photos không bị nhầm với full media grant.
- [ ] Camera/microphone/Bluetooth có kiểm tra device availability.
- [ ] Xử lý quyền bị thu hồi giữa check và use, kể cả process restart.
- [ ] WorkManager không cố launch runtime dialog ở nền.
- [ ] Room giữ bản nháp độc lập với kết quả permission.
- [ ] Permission thiết bị không thay authorization tài khoản/server.
- [ ] Test unit, instrumented, system UI, device API levels và accessibility.
- [ ] Manifest/permission UX phù hợp chính sách phát hành Google Play hiện hành.

## 29. Tài liệu tham khảo chính thức

- [Android Developers — Request runtime permissions](https://developer.android.com/training/permissions/requesting): kiểm quyền, rationale, request, quyền một lần và auto-reset.
- [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result): `registerForActivityResult`, registration order và xử lý recreation.
- [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview): normal/dangerous permissions và nguyên tắc cấp quyền.
- [Android Developers — App permissions best practices](https://developer.android.com/training/permissions/usage-notes): xin quyền tối thiểu, trong ngữ cảnh.
- [Android Developers — Android 11 permissions updates](https://developer.android.com/about/versions/11/privacy/permissions): One-time permission và unused-app permission reset.
- [Android Developers — Android 12 privacy permissions](https://developer.android.com/about/versions/12/behavior-changes-12): thay đổi cấp quyền và hành vi hệ thống trên Android 12.
- [Android Developers — Request location permissions](https://developer.android.com/develop/sensors-and-location/location/permissions): coarse/fine và cấp quyền vị trí.
- [Android Developers — Approximate location](https://developer.android.com/develop/sensors-and-location/location/permissions#approximate): vị trí gần đúng/chính xác.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/views/notifications/notification-permission): POST_NOTIFICATIONS trên Android 13+.
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photopicker): chọn ảnh/video không cần quyền media rộng.
- [Android Developers — Selected Photos Access](https://developer.android.com/about/versions/14/changes/partial-photo-video-access): quyền truy cập tập ảnh/video được chọn.
- [Android Developers — Bluetooth permissions](https://developer.android.com/develop/connectivity/bluetooth/bt-permissions): Nearby devices và thay đổi từ Android 12.
- [Android Developers — Jetpack Compose Side-effects](https://developer.android.com/develop/ui/compose/side-effects): quản lý hiệu ứng ngoài composable render.
- [Android Developers — Saving UI State](https://developer.android.com/topic/libraries/architecture/saving-states): rememberSaveable, SavedStateHandle và process recreation.
- [Android Developers — Lifecycle-aware Compose](https://developer.android.com/develop/ui/compose/lifecycle): lifecycle và quan sát trạng thái khi UI hiện hoạt.
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): Compose UI tests và assertions.
- [Android Developers — UI Automator](https://developer.android.com/training/testing/other-components/ui-automator): thao tác với system UI trong thiết bị test.
- [Android Developers — ActivityScenario](https://developer.android.com/reference/androidx/test/core/app/ActivityScenario): kiểm thử lifecycle/recreate.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): lưu bản nháp và trạng thái bền vững.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền độc lập vòng đời Activity.
- [Android Developers — CameraX](https://developer.android.com/media/camera/camerax): camera APIs gắn với lifecycle.
- [Google Play — User Data policy](https://support.google.com/googleplay/android-developer/answer/10144311): disclosure, quyền riêng tư và xử lý dữ liệu khi phát hành.

**Ghi nhớ:** luồng cấp quyền phải **được kiểm tra lại sau đổi cấu hình và sau khi mở ứng dụng**, bởi người dùng/hệ thống có thể đổi quyền ở bất kỳ thời điểm nào. `rememberSaveable` hay `SavedStateHandle` có thể giữ **ý định đang chụp A/N42**, nhưng không được giữ quyền CAMERA như một sự thật vĩnh viễn. Dùng `ActivityResultContracts.RequestPermission` và đăng ký callback đúng lifecycle, hỏi trong ngữ cảnh người dùng cần, recheck ở callback/`ON_RESUME` và ngay trước API thiết bị; xử lý Deny/Only this time/Settings/revoke mà không mất bản nháp Room hoặc trộn tài khoản. Kiểm thử cả Activity recreation **và** process restart thật, thay vì coi xoay màn hình là đại diện cho mọi loại mở lại ứng dụng.


