# Xử lý người dùng rời ứng dụng rồi quay lại từ task khác

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **task**, **back stack**, **Activity**, **process** và **vòng đời** trong Android; hiểu vì sao chuyển ứng dụng không tương đương với đóng Activity.
2. Giải thích các callback **onPause, onStop, onRestart, onStart, onResume, onSaveInstanceState, onDestroy** và **onNewIntent** khi người dùng rời ứng dụng rồi quay lại.
3. Chọn nơi lưu thích hợp cho **trạng thái giao diện**, **bản nháp nghiệp vụ**, **quyền truy cập**, **phiên đăng nhập** và **tác vụ đồng bộ đang chờ**.
4. Xử lý các luồng quay về từ **trình chọn ảnh/tệp**, **Settings**, **trình duyệt đăng nhập**, **thông báo**, **App Link/deep link** và **Recents**.
5. Sử dụng **Activity Result APIs**, **SavedStateHandle**, **lifecycle-aware Flow**, kho dữ liệu local và WorkManager ở các ranh giới phù hợp.
6. Kiểm thử **task switching, Activity recreation, system process death, multi-window, offline, quyền và session** có thể tái hiện.

**Bối cảnh:** Một ứng dụng Android cho nhân viên bảo trì có tính năng viết biên bản, chọn ảnh, đăng nhập qua trình duyệt và lưu ngoại tuyến. Khi đang làm dở, người dùng có thể chuyển sang ứng dụng nhắn tin, mở Settings, dùng trình chọn tài liệu hoặc nhấn một notification. Khi quay lại từ task khác, ứng dụng phải hiển thị đúng nội dung đang làm, không lặp thao tác ghi, không lộ dữ liệu của người dùng trước và không dựa trên giả định process vẫn sống.

## 1. Hiểu đúng task, Activity và process

Một tình huống dễ nhầm: người dùng đang ở **ReportEditorActivity** thuộc ứng dụng A; sau đó nhấn Home, mở ứng dụng B, rồi chọn lại A trong Recents. Không có quy tắc nào nói Activity A phải được tạo lại mỗi lần quay về.

| Khái niệm | Vai trò | Điều không nên giả định |
| --- | --- | --- |
| **Activity** | Thành phần cung cấp màn hình và điểm tương tác với người dùng | Mỗi lần hiển thị lại đều tạo instance Activity mới |
| **Task** | Tập hợp Activity gắn với một công việc người dùng; được tổ chức theo back stack | Task luôn chỉ có Activity thuộc một package |
| **Back stack** | Lịch sử các Activity trong task, phục vụ điều hướng Back | Bấm Home tự xóa lịch sử điều hướng |
| **Process** | Tiến trình Android chứa đối tượng, bộ nhớ và mã đang thực thi | App ở nền chắc chắn còn process |
| **Intent** | Yêu cầu mở/chuyển dữ liệu tới thành phần Android | Mọi Intent đều đi vào onNewIntent thay vì onCreate |
| **Launcher và Recents** | Điểm để người dùng khởi chạy/đưa task cũ lên trước | Chọn trong Recents có nghĩa app nhận kết quả từ Activity khác |
| **Lifecycle state** | Trạng thái hiện tại của Activity và các callback tương ứng | Một callback tự chứng minh thao tác lưu đã được commit |

**Task** là đơn vị điều hướng; **process** là đơn vị thực thi hệ điều hành có thể dừng để lấy lại tài nguyên; **Activity** có lifecycle riêng. Có thể còn task trong Recents trong khi process ứng dụng đã bị hệ thống kết thúc.

### 1.1. Hai con đường trở về cùng một màn hình

~~~mermaid
flowchart TD
    E["Task A: Editor đang mở"] --> H["Người dùng mở Task B"]
    H --> Q{"Process A còn sống?"}
    Q -- "Có" --> R["Activity được đưa lại foreground<br/>tùy state: onStart/onResume"]
    Q -- "Không" --> N["Android khởi tạo lại process<br/>và Activity trong task nếu có thể"]
    N --> S["Nhận saved state / Intent<br/>và đọc kho dữ liệu bền vững"]
    R --> C["Đối chiếu permission, session<br/>và dữ liệu cần làm mới"]
    S --> C
    C --> U["Hiển thị công việc và trạng thái thật"]
~~~

Sơ đồ chỉ diễn tả các trường hợp thường gặp. Hoạt động nhiều cửa sổ, mở Activity khác đè một phần màn hình và cách khởi chạy Intent có thể tạo những chuỗi callback khác.

### 1.2. Back, Home và Recents không đồng nghĩa

- **Home** đưa task đang dùng về nền; thông thường back stack vẫn còn nếu hệ thống chưa loại bỏ.
- **Back** là hành động điều hướng; có thể pop màn hình, về Activity trước hoặc rời ứng dụng tùy ngữ cảnh.
- **Up** là điều hướng phân cấp của ứng dụng; không phải lúc nào tương đương hệ thống Back.
- **Recents** hiển thị và chuyển giữa các task; không phải một API trả dữ liệu nghiệp vụ.
- **Deep link/notification** có thể tạo một đường mở task mới hoặc đưa Intent tới Activity hiện có, phụ thuộc cấu hình.

Ứng dụng phải thiết kế **task stack có ý nghĩa** và **trạng thái có thể phục hồi**, thay vì ép mọi đường về vào một hàm khởi tạo màn hình rỗng.

## 2. Các callback vòng đời liên quan

| Callback | Khi nào thường xuất hiện | Việc phù hợp | Việc nên tránh |
| --- | --- | --- | --- |
| **onCreate** | Activity được tạo/tạo lại | Khởi tạo UI, lấy ID, thiết lập observer, đọc saved state | Luôn reset form dù đã có draftId |
| **onStart** | Activity trở thành visible | Bắt đầu quan sát khi màn hình hiển thị | Tạo giao dịch ghi mới mỗi lần start |
| **onResume** | Activity đạt trạng thái resumed | Kiểm tra lại quyền/điều kiện tương tác, khôi phục thao tác cần foreground | Tự gửi lại API POST hoặc xóa dữ liệu nhập |
| **onPause** | Activity mất trạng thái resumed | Tạm dừng tương tác/tài nguyên cần foreground | Chặn main thread bằng I/O dài hoặc dựa vào đây để lưu duy nhất |
| **onStop** | Activity không còn visible | Ngừng tài nguyên chỉ cần khi hiển thị, điều chỉnh quan sát | Cho rằng onStop bảo đảm luôn xảy ra trước process death |
| **onRestart** | Activity đã Stopped sắp được Start lại | Quan sát quá trình trở lại nếu cần | Giả định mọi lần người dùng trở lại đều qua callback này |
| **onSaveInstanceState** | Hệ thống muốn lưu state hỗ trợ recreation | Lưu thông tin UI nhỏ, ID và input phù hợp | Lưu ảnh lớn/secret và coi Bundle là kho bền vững |
| **onDestroy** | Activity bị hủy theo một số đường đi | Giải phóng tài nguyên gắn instance | Đợi onDestroy để commit bản nháp |
| **onNewIntent** | Activity đang tồn tại được giao một Intent mới khi quy tắc launch cho phép | Nhận route/auth callback mới | Giả định mọi deep link hoặc notification đều vào đây |

### 2.1. Các hành trình minh họa

**Người dùng Home → Task B → Recents trở lại A, Activity đã dừng nhưng process còn sống:**

~~~text
ReportEditor: RESUMED
    -> onPause()
    -> onStop()
    ... người dùng sử dụng Task B ...
    -> onRestart()
    -> onStart()
    -> onResume()
~~~

**Mở hộp thoại/Activity đè một phần màn hình hoặc trong multi-window:**

~~~text
ReportEditor: RESUMED
    -> onPause()
    ... Activity có thể còn visible ...
    -> onResume()
~~~

**Process bị hệ thống kết thúc khi ứng dụng ở nền:**

~~~text
Activity không còn foreground
    -> OS có thể kết thúc process
       (không có bảo đảm onDestroy sẽ chạy)
    ... người dùng quay lại ...
    -> tạo process / Activity khi cần
    -> onCreate(saved state có thể khả dụng)
    -> onStart()
    -> onResume()
    -> tải lại dữ liệu bền vững và đối chiếu quyền
~~~

Đây không phải cam kết mọi callback đều được gọi theo thứ tự trên trong mọi trường hợp. Ví dụ trong multi-window, Activity Paused có thể vẫn được nhìn thấy; process death không bắt buộc phát callback “đóng app” cho phép lưu dữ liệu.

### 2.2. Tài nguyên nên gắn với trạng thái thích hợp

- **STARTED:** thường thích hợp để thu thập dữ liệu cho UI khi màn hình còn hiển thị.
- **RESUMED:** phù hợp cho hành vi tương tác ưu tiên foreground hoặc tài nguyên yêu cầu người dùng đang thao tác.
- **STOPPED:** có thể giảm quan sát UI, dừng tài nguyên không cần thiết.
- **Process/app scope:** chỉ dùng cho việc có lý do tồn tại lâu hơn một Activity; đừng biến singleton trong RAM thành kho dữ liệu bền vững.

Việc chọn scope phải theo nhu cầu thực tế, không đơn giản lấy một callback duy nhất áp cho mọi API camera, mạng và đồng bộ.

## 3. Phân loại trạng thái trước khi thiết kế phục hồi

Khi người dùng rời ứng dụng rồi quay lại, câu hỏi quan trọng nhất không phải “callback nào chạy?”, mà là **“trạng thái nào phải tồn tại trong trường hợp nào?”**

| Nhóm state | Ví dụ | Nơi lưu phù hợp | Giới hạn |
| --- | --- | --- | --- |
| **UI state tạm thời** | Tab đang mở, vùng cuộn, dialog | remember, rememberSaveable, SavedStateHandle hoặc state saver phù hợp | Có thể mất khi task bị loại hoặc khi không có saved state |
| **Input đang soạn** | Tiêu đề, đoạn văn chưa nhấn Lưu | UI state nhỏ; auto-save vào local nếu yêu cầu bảo vệ nội dung | Bundle không thích hợp chứa dữ liệu lớn hoặc bí mật |
| **Dữ liệu nghiệp vụ bền vững** | Biên bản, ghi chú, metadata ảnh, outbox | Room/SQLite và tệp quản lý bởi ứng dụng | Cần transaction, migration, account isolation |
| **Tùy chọn nhỏ** | Chủ đề giao diện, một số cài đặt | DataStore hoặc cơ chế tương đương | Không phải chỗ lưu blob ảnh |
| **Phiên và thông tin nhạy cảm** | Thông tin xác thực, tài khoản hiện tại | Secure/session store, OS-backed security thích hợp | Không đưa token vào saved instance state |
| **Trạng thái do OS quản lý** | Quyền camera, vị trí, thông báo | Kiểm tra lại từ API hệ điều hành | Trạng thái đã cache có thể sai |
| **Dữ liệu server** | Quyền truy cập vào biên bản, trạng thái đã phê duyệt | Backend là nguồn thẩm quyền | Cache không được tự cấp quyền |
| **Công việc cần chạy sau** | Lệnh đồng bộ một bản ghi, upload ảnh | Outbox bền vững và scheduler phù hợp | Scheduler không bảo đảm thời điểm chính xác |

**ViewModel** được giữ qua nhiều thay đổi cấu hình nhưng **không sống qua process death**. SavedStateHandle và rememberSaveable hỗ trợ phục hồi trong những điều kiện Android có saved state; **không phải sao lưu vĩnh viễn**. Nếu một bản nháp đã được cam kết lưu, phải đọc lại được từ storage thực sau khi process được tạo mới.

### 3.1. Khi nào được báo “Đã lưu”?

Hãy tách:

1. **Chưa lưu:** nội dung mới nằm trong form hoặc cache UI.
2. **Đã lưu local:** ghi bền vững thành công; chưa có xác nhận server.
3. **Chờ đồng bộ:** bản ghi đã lưu local, có yêu cầu outbox còn chờ.
4. **Đã đồng bộ:** máy chủ xác nhận hợp lệ và client cập nhật trạng thái.

Không được báo **“Đã lưu”** chỉ vì người dùng nhấn nút hoặc một coroutine đã bắt đầu. Chỉ báo sau khi thao tác lưu đáp ứng hợp đồng đã thành công. Nếu mất mạng sau local commit, UI vẫn có thể báo **“Đã lưu trên thiết bị – Chờ đồng bộ”**, nhưng không báo đã gửi máy chủ.

## 4. Bản đồ các cách rời ứng dụng và trở về

| Hành động | Đường trở về phổ biến | Có dữ liệu kết quả? | Việc cần thực hiện |
| --- | --- | --- | --- |
| Chuyển sang app khác qua Home/Recents | Lifecycle | Không nhất thiết | Khôi phục UI, đối chiếu các state có thể thay đổi |
| Mở trình chọn tài liệu | Activity Result callback | URI hoặc null nếu hủy | Xử lý URI, quyền truy cập và metadata |
| Mở Settings | Lifecycle hoặc callback không có hợp đồng kết quả quyền | Không nên mặc định | Kiểm tra permission thực tế |
| Mở trình duyệt xác thực | App Link/deep link hoặc callback SDK | Authorization response cần xác minh | State/PKCE, session, chống xử lý trùng |
| Chạm notification | Intent hoặc router tùy cấu hình | ID/action từ notification | Phân quyền và back stack |
| Chạm App Link từ ứng dụng khác | Intent | URL được chuyển đến app | Xác minh URL, đối tượng, session |
| Thay đổi cấu hình | Activity recreation | Saved state, ID | Tải lại UI đúng nhưng không lặp giao dịch |
| OS kill process khi task ở nền | Activity/process recreation | Có thể có saved state | Đọc kho bền vững, không dựa vào singleton |

Một quy trình chung:

~~~mermaid
flowchart TD
    A["Người dùng bắt đầu một thao tác"] --> P["Lưu dữ liệu/ID cần bền vững<br/>nếu nghiệp vụ yêu cầu"]
    P --> X["Mở app/task ngoài hoặc chuyển nền"]
    X --> RE["Trở lại hoặc tạo lại Activity"]
    RE --> Q{"Có result hay Intent mới?"}
    Q -- "Có" --> V["Xác thực dữ liệu, session,<br/>mã thao tác và chống xử lý trùng"]
    Q -- "Không" --> C["Đối chiếu trạng thái hiện tại"]
    V --> C
    C --> L["Đọc repository, permission,<br/>session và state UI thích hợp"]
    L --> U["Vẽ lại UI trung thực<br/>không tự sinh lệnh ghi"]
~~~

## 5. Activity Result APIs: nhận kết quả từ bên ngoài

Một lỗi thiết kế phổ biến là **mở picker rồi đợi onResume tự chứa URI vừa chọn**. Lifecycle nói Activity đang ở trạng thái gì; **kết quả** cần đọc theo hợp đồng API nhận kết quả.

AndroidX cung cấp **Activity Result APIs**, gồm launcher và các contract. Những contract khác nhau có ý nghĩa khác nhau đối với dữ liệu và quyền tệp: **GetContent**, **OpenDocument**, Photo Picker và những contract riêng.

### 5.1. Ví dụ Kotlin với OpenDocument

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.content.ActivityNotFoundException
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts

class ReportEditorActivity : ComponentActivity() {

    private val openDocument = registerForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri == null) {
            // Người dùng hủy thao tác: không phải lỗi hệ thống.
            return@registerForActivityResult
        }

        try {
            contentResolver.takePersistableUriPermission(
                uri,
                Intent.FLAG_GRANT_READ_URI_PERMISSION
            )
            handleSelectedDocument(uri)
        } catch (e: SecurityException) {
            showAccessError()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Thiết lập UI, model và restore state theo dự án.
    }

    fun selectDocument() {
        try {
            openDocument.launch(arrayOf("image/*", "application/pdf"))
        } catch (e: ActivityNotFoundException) {
            showNoPickerAvailable()
        }
    }

    private fun handleSelectedDocument(uri: Uri) {
        // Kiểm tra loại tệp, kích thước và quyền.
        // Lưu metadata bền vững theo draftId, nếu cần.
    }

    private fun showAccessError() { /* Hiển thị lỗi */ }
    private fun showNoPickerAvailable() { /* Hướng xử lý */ }
}
~~~

**Đây là ví dụ kỹ thuật, chưa phải màn hình hoàn chỉnh.** Dự án thực tế cần kiểm tra MIME type, dung lượng, bảo mật tệp, trạng thái UI và lưu metadata. OpenDocument sử dụng cơ chế hệ thống có thể cấp quyền URI persistable; **quyền phụ thuộc URI và flags được cấp**. Nếu tài liệu bị xóa/di chuyển hoặc quyền không hợp lệ, thao tác đọc vẫn có thể thất bại.

Với tệp cần upload sau nhiều giờ hoặc sau khi app đã bị kết thúc, cân nhắc **sao chép vào vùng lưu do ứng dụng quản lý** trước khi xác nhận tệp sẵn sàng cho việc gửi sau; cân nhắc cả dung lượng thiết bị, quyền và thời gian lưu. Không giả định mọi URI từ mọi picker đều cho phép gọi **takePersistableUriPermission**.

### 5.2. Đăng ký launcher ổn định

Các launcher phải được **đăng ký vô điều kiện theo thứ tự ổn định** mỗi khi Activity/Fragment được tạo lại, để Android có thể giao lại kết quả cho đúng callback. Không đăng ký launcher chỉ bên trong nút **Chọn ảnh** hoặc nhánh chỉ chạy sau login.

Với Compose, **rememberLauncherForActivityResult** có cùng mục đích thích hợp trong composable có lifecycle và identity ổn định. Hãy xử lý cả:

- Người dùng chọn tệp;
- Người dùng hủy, trả null;
- Activity được tạo lại trong lúc ở picker;
- URI không còn quyền truy cập;
- Form vẫn giữ đúng nội dung sau khi quay lại.

### 5.3. “Đã quay lại” không nhất thiết “đã hoàn tất”

Nếu người dùng bấm Home để mở tin nhắn, **onResume** không mang nghĩa chọn ảnh thành công. Nếu họ hủy picker, callback có thể trả null; không được hiện thông báo **“Không thể lưu báo cáo”** khi họ chưa yêu cầu lưu.

## 6. Mở Settings: kiểm tra lại quyền thay vì suy đoán

Người dùng rời ứng dụng để mở Settings và có thể **cấp**, **từ chối**, hoặc **không thay đổi** quyền truy cập. Sau khi quay lại, app phải đọc trạng thái hiện tại từ hệ điều hành.

Ví dụ hàm kiểm tra quyền camera:

~~~kotlin
import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.ComponentActivity
import androidx.core.content.ContextCompat

fun hasCameraPermission(activity: ComponentActivity): Boolean =
    ContextCompat.checkSelfPermission(
        activity,
        Manifest.permission.CAMERA
    ) == PackageManager.PERMISSION_GRANTED
~~~

Màn hình có thể kiểm tra lại trong **onResume** để cập nhật nút camera hoặc mô tả chức năng. Tuy nhiên, khi chuẩn bị thực sự mở camera, vẫn phải kiểm tra và xử lý tình huống quyền thay đổi. Quyền camera, ảnh, vị trí, thông báo có quy tắc khác nhau theo Android version, loại tác vụ và API được dùng.

**Luồng UX hợp lý:**

1. Người dùng chọn thao tác cần quyền.
2. Ứng dụng giải thích lý do/phương án thay thế.
3. Nếu thích hợp, người dùng chọn mở Settings.
4. Khi quay lại, ứng dụng **chỉ đọc trạng thái** rồi cập nhật UI.
5. Nếu chưa cấp quyền, UI không nói “Đã bật” và không bắt buộc mở Settings lại ngay.

Đừng đặt yêu cầu quyền mới trong mọi lần **onResume**. Điều đó dễ tạo vòng lặp và đi ngược lựa chọn của người dùng.

## 7. OAuth qua browser, App Link và deep link

Một luồng đăng nhập hiện đại có thể mở **trình duyệt hệ thống** thay vì WebView nhúng, rồi identity provider redirect về app bằng App Link/custom scheme hoặc SDK callback.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant APP as Android app
    participant BR as Browser / Identity Provider
    participant OS as Android
    participant AUTH as Auth SDK / Backend

    U->>APP: Bấm Đăng nhập
    APP->>APP: Khởi tạo state + PKCE<br/>và lưu pending auth phù hợp
    APP->>BR: Mở authorization request
    U->>BR: Xác thực
    BR->>OS: Redirect tới app
    OS->>APP: onCreate hoặc onNewIntent<br/>tùy task và launch mode
    APP->>APP: Kiểm tra callback, state,<br/>session và chống trùng
    APP->>AUTH: Trao đổi authorization code<br/>theo SDK/giao thức
    AUTH-->>APP: Phiên được xác minh
    APP-->>U: Khôi phục đúng màn hình và tài khoản
~~~

**Không coi callback URI là bằng chứng người dùng đã đăng nhập.** App phải kiểm tra nguồn URI, state, PKCE, issuer/nonce khi giao thức yêu cầu và kết quả trả về. Ưu tiên thư viện xác thực được duy trì, làm theo SDK chính thức, không tự dựng một giao thức bảo mật thiếu bước.

### 7.1. Nhận callback ở onCreate và onNewIntent

Tùy launch mode/Intent flags, Android có thể tạo Activity mới hoặc giao Intent tới instance hiện có.

~~~kotlin
import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity

class AuthCallbackActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        routeIncomingIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        routeIncomingIntent(intent)
    }

    private fun routeIncomingIntent(incoming: Intent?) {
        val uri = incoming?.data ?: return

        // Chỉ chuyển URI sang auth coordinator.
        // Coordinator phải xác minh callback với SDK,
        // pending state, phiên và kiểm tra xử lý trùng.
    }
}
~~~

Đoạn mã là **điểm tiếp nhận minh họa**; chưa có logic xác thực, manifest/app link hay authorization exchange hoàn chỉnh. Với SDK thực tế, dùng cấu hình Activity và callback handler mà thư viện hướng dẫn.

### 7.2. Trạng thái nào cần sống qua app switch?

- **Mã phiên auth tạm và state/PKCE** theo cơ chế an toàn do SDK hỗ trợ;
- **draftId hoặc điểm điều hướng** cần mở lại sau xác thực;
- Nội dung công việc đang làm nếu UX yêu cầu không mất;
- **Mã thao tác** để chống xử lý lại callback;
- Trạng thái phiên cuối cùng phải được kiểm tra lại từ nguồn có thẩm quyền.

Không đặt access token hoặc secret vào Intent, saved instance state hoặc log. Một callback cũ của tài khoản A không được dùng để thao tác với dữ liệu của tài khoản B nếu phiên thay đổi trong lúc người dùng ở browser.

## 8. Notification, Recents và task/back stack

Tình huống: người dùng mở biên bản từ notification trong khi app đang có task hiển thị một form khác. App cần biết **nên mở một Activity mới hay tái sử dụng đường điều hướng hiện có**.

### 8.1. onCreate/onNewIntent tùy launch configuration

Các cơ chế như **standard, singleTop, singleTask**, Intent flags **NEW_TASK, CLEAR_TOP, CLEAR_TASK** và NavController deep links ảnh hưởng tới instance Activity được dùng, back stack và đường Back sau đó.

Không dùng **singleTask** hoặc **CLEAR_TASK** cho mọi lệnh mở notification chỉ vì muốn tránh callback lặp: các cấu hình đó có thể xóa màn hình đang soạn hoặc làm Back quay về nơi sai.

Thiết kế mong muốn:

- Mở notification của reportId hợp lệ đến màn hình báo cáo phù hợp;
- Nếu cần, dựng lại navigation stack có ý nghĩa;
- Khi Back, quay về danh sách hoặc màn hình đúng theo UX;
- Không mở dữ liệu cũ nếu người dùng đã đổi tài khoản;
- Không thực hiện hai lệnh ghi khi cùng notification được giao lại.

### 8.2. Intent là đầu vào cần xác minh

ID từ deep link/notification là **đầu vào**, không phải quyền truy cập. Khi nhận:

1. Kiểm tra loại hành động và thông tin định tuyến.
2. Xác định session hiện tại.
3. Hỏi repository/backend theo thẩm quyền dữ liệu.
4. Nếu không có quyền, hiển thị trạng thái an toàn.
5. Chỉ điều hướng khi đã xử lý xong những điều kiện cần thiết.

**PendingIntent** gửi từ notification có yêu cầu bảo mật và mutability. Chọn explicit intent và **immutable PendingIntent** khi phù hợp; chỉ dùng mutable khi API thật sự yêu cầu. Không đính kèm token hoặc nội dung riêng tư vào extras.

### 8.3. Predictive Back và điều hướng hiện đại

Trên các phiên bản Android hỗ trợ predictive back, app nên dùng API điều hướng Back phù hợp thay vì tự bắt mọi key event. Với form chưa lưu, việc Back phải hỏi xác nhận hoặc lưu theo quy tắc UX; với form đã lưu, Back không nên làm gửi lại request.

Đường điều hướng và **hành vi ghi dữ liệu** phải được tách rời.

## 9. ViewModel và SavedStateHandle

SavedStateHandle hỗ trợ lưu/khôi phục state nhỏ giữa những lần Activity/fragment được tạo lại trong các điều kiện Android cung cấp saved state.

~~~kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.StateFlow

class ReportEditorViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    val title: StateFlow<String> =
        savedStateHandle.getStateFlow("reportTitle", "")

    val draftId: StateFlow<String?> =
        savedStateHandle.getStateFlow("draftId", null)

    fun updateTitle(value: String) {
        savedStateHandle["reportTitle"] = value
    }

    fun setDraftId(value: String) {
        savedStateHandle["draftId"] = value
    }
}
~~~

**Phân định trách nhiệm:**

- Title nhỏ có thể nằm trong SavedStateHandle để giảm mất state khi recreation.
- DraftId có thể chỉ tới bản nháp bền vững trong Room/SQLite.
- **Nội dung dài, ảnh và dữ liệu nghiệp vụ cần bảo đảm** phải được lưu theo chính sách vào database/tệp, không đẩy vào Bundle.
- SavedStateHandle **không phải backup** sau mọi kiểu task removal/force-stop/gỡ ứng dụng.
- ViewModel **không tồn tại qua system process death**; trạng thái lưu được phải phục hồi bằng SavedStateHandle hoặc đọc repository.

### 9.1. Luồng tốt khi ứng dụng quay lại

~~~text
Activity onCreate/onResume hoặc đường vào Intent
    → Xác định reportId/draftId hiện tại
    → Khôi phục UI state nhỏ khi có
    → Đọc bản nháp từ local repository
    → Kiểm tra phiên và quyền khi cần
    → Hiển thị trạng thái chính xác
    → Không tự tạo một report mới chỉ vì Activity resumed
~~~

Khi người dùng **chủ động nhấn Lưu**, ViewModel gọi use case/repository; khi thao tác hoàn tất mới hiện kết quả. Khi người dùng chỉ quay lại từ task khác, UI đọc lại dữ liệu thay vì lặp lệnh ghi.

## 10. Flow, Compose và lifecycle-aware collection

Đối với Android native với Kotlin, UI có thể quan sát dữ liệu từ **Flow/StateFlow**. Việc thu thập phải đi theo lifecycle; không để một Activity đã stop tiếp tục vô hạn công việc chỉ cần để hiển thị.

Ví dụ với **repeatOnLifecycle**:

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

// Bên trong Activity đã có viewModel và renderTitle:
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.title.collect { current ->
            renderTitle(current)
        }
    }
}
~~~

**Ý nghĩa:** Khi lifecycle đạt STARTED, khối collection được chạy; khi xuống thấp hơn STARTED, collection bị hủy; khi quay lại, nó được khởi động lại. Đây **không phải dấu hiệu để tự động tạo đơn hàng/biên bản mới**. Side effect nghiệp vụ phải có điểm kích hoạt rõ.

Với Jetpack Compose, có các API phù hợp như **collectAsStateWithLifecycle** và **rememberSaveable**. Nguyên tắc vẫn vậy:

- State UI nhỏ cần hỗ trợ recreation;
- Repository là nguồn chân lý cho dữ liệu nghiệp vụ;
- Không tạo network write trong một hiệu ứng sẽ chạy lại chỉ vì composable vào lại composition;
- Quản lý Task/coroutine scope và cancellation theo trách nhiệm của chủ sở hữu.

## 11. Lưu ngoại tuyến và đồng bộ sau khi người dùng rời app

Một trường hợp thực tế: người dùng lưu biên bản khi không có mạng, rồi chuyển sang một app khác. Hệ thống có thể kết thúc process. Khi quay lại, bản ghi vẫn cần hiển thị và được đồng bộ khi có điều kiện.

### 11.1. Ghi local và outbox cùng transaction

~~~text
BEGIN LOCAL TRANSACTION
    INSERT/UPDATE reports:
        report_id = ID ổn định
        sync_state = PENDING

    INSERT outbox:
        request_id = ID ổn định của yêu cầu
        operation = CREATE_OR_UPDATE_REPORT
COMMIT

Chỉ trả về SavedLocally khi COMMIT thành công.
~~~

Đây là **giả mã** chứ không phải SQL chạy trực tiếp. Khi hai bản ghi được commit cùng giao dịch, ứng dụng tránh tình trạng ghi biên bản xong nhưng process chết trước khi ghi yêu cầu cần đồng bộ.

### 11.2. Retry có tính an toàn

Giả sử backend đã xử lý yêu cầu nhưng điện thoại rời app hoặc mất kết nối trước khi nhận phản hồi. Khi retry, nếu client gửi một ID yêu cầu mới, backend có thể tạo bản ghi trùng.

Cần:

- **request_id ổn định** cho cùng một thao tác;
- Backend hỗ trợ **idempotency/deduplication** hoặc một hợp đồng tương đương;
- Phân loại lỗi: timeout/5xx có thể retry có kiểm soát; 403 hoặc validation thường không nên retry vô hạn;
- Chỉ chuyển **PENDING → SYNCED** khi nhận xác nhận có thẩm quyền và cập nhật local tương ứng;
- Sau khi người dùng đổi tài khoản, không gửi outbox của A bằng token của B.

### 11.3. WorkManager không phải timer chính xác

**Task UI/back stack** khác với **background work**. WorkManager có ích cho công việc có thể trì hoãn, có constraints và retry, nhưng không giữ Activity đang hiển thị và không cam kết chạy ngay sau khi user chuyển task.

Công việc định kỳ qua **PeriodicWorkRequest** có khoảng lặp tối thiểu theo hướng dẫn (thông thường 15 phút) và thời điểm chạy còn tùy Doze, App Standby, pin, mạng và giới hạn khác. Không hứa **“cứ đúng 5 phút đồng bộ khi app đóng”**.

Thay vào đó, sản phẩm có thể yêu cầu:

- Dữ liệu local đã lưu không bị mất vì Activity bị hủy;
- Hàng đợi đồng bộ tồn tại sau process death;
- Đồng bộ khi foreground hoặc khi OS cho phép;
- Có trạng thái PENDING/SYNCED/FAILED/CONFLICT rõ;
- Có khả năng thử lại và hướng xử lý thất bại.

## 12. Session, quyền và dữ liệu khi chuyển task

Khi user đang ở trình duyệt/Settings, state ngoài ứng dụng có thể thay đổi. Trước khi thực hiện thao tác nhạy cảm:

- **Quyền camera/ảnh/vị trí:** kiểm tra lại từ OS.
- **Phiên tài khoản:** đọc từ session store được bảo vệ, đánh giá hết hạn hoặc thay đổi người dùng.
- **Quyền đọc biên bản:** kiểm tra từ nguồn có thẩm quyền; cache không tự cấp quyền.
- **Dữ liệu local:** bảo đảm tách/cô lập theo tài khoản hoặc tổ chức và áp dụng chính sách xóa khi đăng xuất.
- **Attachment URI:** kiểm tra quyền truy cập còn hợp lệ; đừng nghĩ process sống lại làm URI vẫn đọc được.
- **Deep link/notification cũ:** không mở dữ liệu của A khi người dùng hiện tại là B.

**Quy tắc:** Đừng lưu một boolean “đã có quyền” hoặc “đã xác thực” từ phiên trước rồi dùng nó làm cơ sở cho mọi lần quay lại. Những state có thẩm quyền bên ngoài app cần được đối chiếu tại điểm sử dụng.

## 13. Kiểm thử các cách quay lại

### 13.1. Ma trận tối thiểu theo đường rời ứng dụng

| ID | Điều kiện | Thao tác | Kết quả mong đợi |
| --- | --- | --- | --- |
| **L01** | Form đang nhập, process sống | Home → Task B → Recents về A | Không mất form; không tạo report mới |
| **L02** | Báo cáo đã local commit | App vào nền, OS kết thúc process, quay lại | Đọc lại report; trạng thái PENDING đúng |
| **L03** | Đang chọn tệp | Mở OpenDocument, chọn rồi quay lại | Nhận URI, lưu quyền/tệp đúng, giữ form |
| **L04** | Đang chọn tệp | Mở picker, nhấn Hủy | Không hiện lỗi lưu hệ thống, không xóa form |
| **L05** | Camera chưa có quyền | Mở Settings không cấp quyền, quay lại | UI vẫn báo chưa cấp; không prompt vô hạn |
| **L06** | Auth request đang chờ | Mở browser, app bị tạo lại, redirect | Callback được xác minh đúng một lần |
| **L07** | App task đang tồn tại | Chạm notification về một report khác | Mở đúng report, Back hợp lý |
| **L08** | Notification thuộc A; đang đăng nhập B | Chạm notification cũ | Không lộ report A |
| **L09** | Đang nhập, thay đổi cấu hình | Rotate/resize/multi-window | State và navigation đúng |
| **L10** | Server đã xử lý, mất response | App vào nền rồi retry | Không tạo dữ liệu trùng |
| **L11** | Thiết bị ít RAM | Chuyển qua nhiều app và trở lại | Dữ liệu đã commit còn sau process death |
| **L12** | Ảnh từ picker cần upload sau | App đóng rồi worker đọc ảnh | File/quyền được bảo quản đúng |
| **L13** | UI quan sát Flow | Stop/resume nhiều lần | Không có collector/event xử lý trùng không kiểm soát |
| **L14** | WorkManager bị OS trì hoãn | Quay lại sau thời gian dài | Dữ liệu còn, không báo SYNCED giả |

### 13.2. ADB hỗ trợ điều tra

~~~bash
# Xem các thiết bị đã kết nối.
adb devices

# Android API level hiện tại.
adb shell getprop ro.build.version.sdk

# Mô phỏng người dùng về Home.
adb shell input keyevent KEYCODE_HOME

# Quan sát log để tìm callback và lỗi.
adb logcat

# Xem cấu trúc activity/task đang được hệ thống quản lý.
adb shell dumpsys activity activities
~~~

Để kiểm thử **system process death**, cần phương pháp có thể tái hiện đúng điều kiện đó. Lệnh **adb shell am kill <package>** trên process ở trạng thái được phép bị kill có thể hỗ trợ trong một số trường hợp, nhưng cần xác minh process thực sự đã bị kết thúc.

Đừng xem những thao tác này là tương đương tuyệt đối:

- **Force-stop** qua Settings hoặc ADB có ngữ nghĩa đặc biệt và có thể ảnh hưởng lịch/các thành phần khác.
- **Don't keep activities** tác động đến Activity recreation; không mô phỏng đầy đủ process death.
- **Vuốt task khỏi Recents** có thể khác theo Android/OEM và không bảo đảm callback/process giống nhau.
- **onDestroy được gọi** không chứng minh data đã được lưu; **onDestroy không được gọi** không chứng minh đó là lỗi hệ thống.

### 13.3. Given/When/Then cho dữ liệu quan trọng

**Ca A — Lưu trước khi rời app**

- **Given:** report local chưa commit.
- **When:** người dùng bấm Lưu rồi chuyển task.
- **Then:** nếu commit thành công, report tồn tại và có trạng thái đã lưu local; nếu commit lỗi, UI không được báo đã lưu.

**Ca B — System process death**

- **Given:** đã commit report và outbox PENDING.
- **When:** OS kill process khi app ở nền, người dùng mở task lại.
- **Then:** repository đọc được report và outbox; UI không phụ thuộc ViewModel trước đó.

**Ca C — Kết quả tệp**

- **Given:** form đang có dữ liệu.
- **When:** người dùng chọn tài liệu, Activity bị tạo lại trong quá trình chọn.
- **Then:** callback nhận URI đúng (nếu hệ thống cung cấp), metadata/quyền phù hợp, form không mất.

**Ca D — OAuth callback**

- **Given:** auth state đang chờ được lưu theo SDK.
- **When:** browser redirect về app qua Intent sau khi process bị tạo lại.
- **Then:** callback được kiểm chứng, không chạy hai lần, điều hướng theo tài khoản hiện hành.

**Ca E — Task khác thay đổi session**

- **Given:** thông báo cũ liên quan report của A.
- **When:** user B đang đăng nhập và chạm notification.
- **Then:** app không mở thông tin A, hiển thị hướng xử lý hợp lý.

## 14. Chẩn đoán lỗi “quay lại thì mất dữ liệu”

Một báo cáo **“quay lại app là mất ghi chú”** có thể do nhiều nguyên nhân khác nhau:

1. **onCreate** reset form sau recreation.
2. Nội dung chỉ nằm trong ViewModel; process chết rồi không còn state.
3. Có SavedStateHandle nhưng không tải lại bản nháp từ repository.
4. Launcher Activity Result được đăng ký không ổn định.
5. URI từ picker không còn quyền truy cập khi upload sau.
6. Một callback từ tài khoản trước sửa state của tài khoản mới.
7. **onResume** tạo một báo cáo rỗng rồi ghi đè ID đang dùng.
8. Backend đã xử lý nhưng app retry tạo bản ghi mới.
9. Người dùng **Back** xóa draft theo UX khác với Home/Recents.
10. Một task được tạo mới thay vì mở task cũ vì launch flags.

Để phân biệt, ghi lại **phiên bản app, targetSdk, Android runtime, thiết bị/OEM, đường rời app, task/activity đã tồn tại hay chưa, tình trạng process, trạng thái local commit, phiên và permission**, cùng các bước tái hiện.

~~~text
Báo cáo lỗi: AND-LIFE-###
App/build/targetSdk: ...
Android runtime/API/OEM: ...
Cách rời app: Home/Recents/Picker/Settings/Browser/Notification
Cách quay lại: Task cũ/Intent/deep link/cold start
Process có bị hủy? Bằng chứng: ...
Activity được tạo lại hay tiếp tục? ...
draftId/reportId và local commit state: ...
Account/session/permission tại lúc quay lại: ...
Kết quả kỳ vọng: ...
Kết quả quan sát: ...
Log đã lọc dữ liệu nhạy cảm: ...
~~~

Không log token, authorization code, nội dung biên bản riêng tư hoặc URI nhạy cảm. Có thể ghi **request/correlation ID** theo chính sách để nối các mốc xảy ra lỗi.

## 15. Framework đa nền tảng vẫn phải tôn trọng Android task

| Công nghệ | State/điều hướng | Điều Android vẫn chi phối |
| --- | --- | --- |
| **Kotlin/Java native** | Activity, ViewModel, Compose/Views, Navigation | Back stack, Intent, Activity Result, process death, OS permissions |
| **Kotlin Multiplatform** | Domain/repository có thể dùng chung, UI có thể native hoặc đa nền tảng | Android host lifecycle, intents, storage, WorkManager |
| **Flutter** | Widget state, router, Flutter plugins | Host Activity, permissions, platform channel, Android process |
| **React Native** | JS/TS state, navigation, AppState/Linking | Native Activity, deep link, callback, runtime process |
| **.NET MAUI** | App/page lifecycle, state và platform adapters | Android back stack, permission, background constraints |

**Mã UI dùng chung không khiến Android giữ process lâu hơn.** Các plugin ảnh/camera, browser auth, local storage và background task vẫn có ranh giới phụ thuộc OS. Khi nâng SDK hoặc plugin, kiểm tra cả trường hợp app bị dừng rồi quay lại; đừng chỉ chạy luồng khi app luôn foreground.

## 16. Bài tập tự thực hành

### 16.1. Tình huống

Ứng dụng **FieldReports** sử dụng Kotlin và Jetpack Compose. Yêu cầu:

- Người dùng viết báo cáo dài, có ảnh hoặc PDF đính kèm.
- Có thể nhấn **Lưu ngoại tuyến**, đóng ứng dụng hoặc chuyển task rồi mở lại.
- Người dùng mở Settings để cấp quyền camera và browser để đăng nhập lại.
- Công việc đồng bộ có thể thực hiện sau khi app ở nền khi hệ thống cho phép.
- Chạm notification phải mở đúng báo cáo, kể cả khi app đang tắt.
- Khi đổi tài khoản, không được lộ hoặc gửi lại dữ liệu của tài khoản trước.

Một thành viên đề xuất:

~~~text
onPause() -> cất tất cả bản nháp/ảnh vào Bundle
onResume() -> gọi API POST tạo báo cáo mới
onNewIntent() -> có redirect URI thì coi là login thành công
Notification click -> mở reportId bất kể session
WorkManager -> chạy chính xác 5 phút/lần khi app đóng
~~~

**Câu hỏi:**

1. Chỉ ra ít nhất **sáu lỗi thiết kế** hoặc giả định không đúng trong đề xuất.
2. Phân loại dữ liệu cần để trong **SavedStateHandle**, **Room/SQLite**, **file storage**, **secure session store** và backend.
3. Vẽ luồng **Save → local transaction → outbox → WorkManager → server confirmation**; nêu thời điểm trả kết quả SavedLocally và Synced.
4. Thiết kế đường nhận OAuth callback ở cold start và warm start; nêu kiểm tra cần có.
5. Xác định cách mở picker và giữ quyền tệp khi người dùng rời app.
6. Soạn ít nhất **bảy ca kiểm thử** gồm Home/Recents, process death, Settings, picker, OAuth, notification của tài khoản khác, retry sau timeout.
7. Viết tiêu chí nghiệm thu có thể kiểm chứng thay cho yêu cầu “đồng bộ đúng 5 phút/lần”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Sai sót:** Bundle không phù hợp cho toàn bộ report/ảnh; onPause không bảo đảm commit; onResume có thể chạy nhiều lần và không đại diện thao tác ghi; URI không chứng minh login; thiếu state/PKCE và xử lý cold start; notification chưa kiểm tra quyền; WorkManager không bảo đảm thời điểm chính xác; process death làm mất singleton/instance state chưa lưu.

**Nguồn dữ liệu:** SavedStateHandle cho ID/tab/form state nhỏ; Room/SQLite cho report/outbox và metadata; file storage cho attachment theo quyền phù hợp; secure store cho thông tin phiên; backend giữ quyền dữ liệu và kết quả đồng bộ cuối cùng.

**Đường lưu:** nhấn Lưu → use case kiểm tra → repository commit report và outbox cùng transaction → trả SavedLocally; worker có thể chạy khi OS cho phép → gửi cùng requestId ổn định → server xác nhận/idempotent → cập nhật SYNCED.

**Đường quay lại:** Activity Result callback nhận URI; browser callback được xử lý ở onCreate hoặc onNewIntent tùy launch mode với xác thực state/PKCE; Settings phải đọc lại permission; notification phải kiểm tra session và report access.

**Kiểm thử:** cấu hình/rotation, Home/Recents process sống, process death, Hủy picker, Settings không cấp quyền, login qua browser, mở notification của A khi B đăng nhập, timeout sau server commit, OS trì hoãn worker.

</details>

## 17. Checklist triển khai

- [ ] Đã phân biệt **task, back stack, Activity và process**.
- [ ] Hiểu sự khác biệt giữa **Home, Back, Recents, deep link và notification**.
- [ ] Không phụ thuộc vào onStop/onDestroy để lưu dữ liệu bền vững.
- [ ] onResume không reset form hoặc phát lặp thao tác ghi.
- [ ] Phân loại state theo độ bền: UI nhỏ, draft, attachment, session, backend, outbox.
- [ ] SavedStateHandle chỉ chứa state phù hợp; dữ liệu nghiệp vụ quan trọng có storage bền vững.
- [ ] Activity Result launcher đăng ký ổn định, kết quả được xử lý đúng kể cả Hủy/recreation.
- [ ] URI quyền truy cập được xử lý theo contract picker, lưu tệp phù hợp nếu cần upload sau.
- [ ] Trở về từ Settings luôn đọc lại quyền hiện tại.
- [ ] Auth callback được kiểm tra ở cold/warm start, state/PKCE và xử lý trùng.
- [ ] Notification/deep link không bỏ qua session và phân quyền dữ liệu.
- [ ] Local commit thành công mới báo SavedLocally; server xác nhận mới báo Synced.
- [ ] Hàng đợi outbox bền vững và retry có idempotency nếu API hỗ trợ.
- [ ] Công việc nền tuân theo chính sách OS, không hứa thời điểm chính xác.
- [ ] Flow/coroutine/Compose collection gắn lifecycle thích hợp.
- [ ] Đã kiểm thử task switching, multi-window, configuration recreation, process death riêng.
- [ ] Test trên thiết bị ít RAM, mạng yếu và nhóm phiên bản Android mục tiêu.
- [ ] Báo cáo lỗi đủ môi trường tái hiện nhưng không làm lộ dữ liệu nhạy cảm.

## Tài liệu tham khảo chính thức

1. [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack).
2. [Android Developers — The activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
3. [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
4. [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result).
5. [Android Developers — Android App Links](https://developer.android.com/training/app-links).
6. [Android Developers — ViewModel SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate).
7. [Android Developers — Lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle).
8. [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow).
9. [Android Developers — Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving).
10. [Android Developers — Background work with WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent).
11. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
12. [Android Developers — Permissions overview](https://developer.android.com/guide/topics/permissions/overview).
13. [Android Developers — Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
14. [IETF — OAuth 2.0 for Native Apps (RFC 8252)](https://www.rfc-editor.org/rfc/rfc8252).

**Ghi nhớ:** Xử lý người dùng **rời ứng dụng rồi quay lại từ task khác** không chỉ là thuộc lòng callback. Cần phối hợp đúng **task/back stack, dữ liệu bền vững, điểm nhận kết quả ngoài app, kiểm chứng quyền/phiên và cơ chế phục hồi state** để dù Android tái sử dụng hay tạo lại Activity, người dùng vẫn thấy công việc và kết quả thật.
