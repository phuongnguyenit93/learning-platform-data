# Thiết kế giao tiếp giữa component cùng ranh giới bảo mật

Trong Android, một ứng dụng không chỉ có màn hình. Nó có thể gồm **Activity**, **Service**, **BroadcastReceiver**, **ContentProvider**, các tầng nghiệp vụ và những tiến trình chạy độc lập. Các thành phần giao tiếp qua hàm gọi trực tiếp, `Intent`, `Binder`, `ContentResolver`, callback hoặc cơ chế lập lịch của hệ điều hành. Cùng một thao tác “mở phiếu khảo sát” có thể an toàn khi bắt đầu từ màn hình nội bộ nhưng nguy hiểm nếu bị một ứng dụng khác gọi tới một component đã export mà không kiểm tra quyền.

**Thiết kế giao tiếp giữa component cùng ranh giới bảo mật** nghĩa là chọn **kênh truyền phù hợp với quan hệ giữa các bên**, truyền tối thiểu dữ liệu, xác định ai có quyền gửi/yêu cầu thực thi, kiểm tra dữ liệu nhận và quản lý vòng đời đúng Android. Mục tiêu không phải “làm cho mọi component gọi được nhau”, mà là **chỉ mở những đường giao tiếp có chủ đích**.

Bài thuộc chương **Nền tảng Android** của lĩnh vực phát triển ứng dụng di động Android/iOS. Nội dung tập trung vào SDK Android gốc; các nguyên lý quyền truy cập tối thiểu, dữ liệu ngoại tuyến, tác vụ nền và kiểm tra dữ liệu không tin cậy cũng có ích khi ứng dụng chia sẻ logic với Flutter, React Native hoặc Kotlin Multiplatform.

## 1. Các loại ranh giới cần phân biệt

| Ranh giới | Các bên tham gia | Cơ chế thường dùng | Điều phải bảo đảm |
| --- | --- | --- | --- |
| **Cùng object / cùng process** | ViewModel ↔ use case ↔ repository | Gọi hàm, DI, Flow/StateFlow, callback | Ownership, thread safety, vòng đời, không làm UI chậm |
| **Giữa Android component của cùng ứng dụng** | Activity ↔ Activity; Activity ↔ Service | Explicit Intent, extras, Activity Result, bind Service | Contract rõ, dữ liệu hợp lệ, không dựa vào object RAM khi khôi phục |
| **Giữa các process trên thiết bị** | App process ↔ process riêng hoặc app khác | Binder, Messenger, AIDL, ContentProvider | Quyền truy cập, caller identity, IPC failure, serialization, concurrency |
| **Giữa các ứng dụng** | Ứng dụng khảo sát ↔ ứng dụng chụp/chia sẻ tệp | Implicit Intent, chooser, App Links, content URI, PendingIntent | Thành phần export có chủ đích, giới hạn quyền, không tin input từ bên ngoài |
| **Ứng dụng ↔ dịch vụ mạng** | App ↔ backend | HTTPS, API contract, auth | Xác thực/ủy quyền phía server, TLS, bảo vệ dữ liệu; không thay thế bằng permission Android |
| **Ứng dụng ↔ scheduler hệ điều hành** | UI/use case ↔ WorkManager/OS | Work request, job ID, constraint | Lưu yêu cầu bền vững, retry, idempotency, không giữ Activity trong job |

Một **component** là điểm vào do Android quản lý. Một lớp `Repository` thông thường **không** cần `Intent` để được ViewModel gọi nếu hai lớp đang ở cùng process. Ngược lại, một `Service` chạy process riêng dù thuộc cùng package cũng có các giới hạn IPC và cách phục hồi khi process bị kết thúc.

### 1.1. Android sandbox và chữ “tin cậy”

Android thường cô lập dữ liệu/quyền của ứng dụng theo **UID và sandbox**. Một app bên ngoài không thể đọc trực tiếp private database của app khác chỉ vì biết đường dẫn. Tuy nhiên, khi chính ứng dụng mở `Activity`, `Service` hoặc `ContentProvider` cho app khác dùng, **đường giao tiếp được export trở thành một phần bề mặt tấn công**.

Cần tách hai câu hỏi:

1. **Người gọi có thể tới điểm vào này không?** Android kiểm soát qua `android:exported`, permission và cơ chế IPC.
2. **Yêu cầu này có hợp lệ về nghiệp vụ không?** Component của chúng ta phải xác thực session, kiểm tra quyền tài khoản, scope dữ liệu và điều kiện hành động. Một Intent hợp lệ về mặt cú pháp chưa chứng minh người gửi được phép đọc phiếu nhạy cảm.

Ngay cả dữ liệu từ chính ứng dụng cũng phải kiểm tra khi xử lý lại từ lưu trữ/bộ nhớ đệm sau process death hoặc khi được tạo từ deep link/callback bên ngoài.

## 2. Chọn cơ chế giao tiếp trước khi viết code

Một sơ đồ quyết định tối giản:

~~~mermaid
flowchart TD
    START["Cần truyền thông tin/hành động"] --> SAME{"Cùng process và không cần Android entry point?"}
    SAME -->|"Có"| CALL["Gọi method / repository / Flow"]
    SAME -->|"Không"| OS{"Cần mở UI hoặc dùng chức năng app khác?"}
    OS -->|"Có"| INTENT["Explicit/implicit Intent + Activity Result"]
    OS -->|"Không"| DATA{"Chia sẻ dữ liệu hoặc tệp cho app khác?"}
    DATA -->|"Có"| URI["ContentProvider / FileProvider + URI grant"]
    DATA -->|"Không"| RPC{"Cần gọi dịch vụ qua process?"}
    RPC -->|"Có"| BINDER["Bound Service + Messenger/AIDL/Binder"]
    RPC -->|"Không"| EVENT{"Thông báo sự kiện hoặc công việc cần hoãn?"}
    EVENT -->|"Sự kiện"| RECEIVER["BroadcastReceiver được bảo vệ"]
    EVENT -->|"Công việc bền vững"| WORK["WorkManager + persistent storage"]
~~~

**Không chọn BroadcastReceiver để truyền trạng thái UI liên tục** hoặc để chuyển nhiều megabyte ảnh. **Không dùng Service chỉ để thay thế một lời gọi repository** nếu ứng dụng không có nhu cầu lifecycle/process hoặc background capability thực sự.

| Nhu cầu | Lựa chọn thường phù hợp | Không phù hợp nếu |
| --- | --- | --- |
| Mở màn hình chi tiết phiếu nội bộ | Explicit Intent hoặc Navigation trong ứng dụng | Đưa cả object DB khổng lồ vào extras |
| Cho người dùng chọn ảnh | Activity Result API + system picker/document picker phù hợp | Tự mở app ngoài với request không kiểm soát |
| Nhận tín hiệu hệ thống hoặc sự kiện broadcast cụ thể | BroadcastReceiver, đăng ký đúng lifecycle/export | Cần truyền luồng state UI tần suất cao |
| Chạy đồng bộ được hoãn và cần retry | WorkManager + database hàng đợi nghiệp vụ | Cần thực thi chính xác vào một giây cố định |
| Điều khiển service ở process khác | Bound Service + IPC contract | Chỉ là method call nội bộ cùng process |
| Gửi ảnh cho app email/chia sẻ | FileProvider/content URI + quyền đọc tạm thời | Chia sẻ raw file path hoặc public storage vô kiểm soát |
| Mở nội dung từ HTTPS link bên ngoài | Exported Activity + App Links và kiểm tra input | Đọc URL rồi tự coi người gọi đã được xác thực |

## 3. Intent: thông điệp mô tả hành động và dữ liệu

`Intent` có thể chứa:

- **component** đích được chỉ định trực tiếp;
- **action** diễn tả yêu cầu như `ACTION_VIEW`, `ACTION_SEND`;
- **data URI** và/hoặc MIME type;
- **categories**;
- **extras** chứa tham số nhỏ và có kiểu;
- **flags** ảnh hưởng routing/task/back stack hoặc việc cấp quyền truy cập URI.

**Explicit Intent** chỉ rõ component đích. **Implicit Intent** mô tả việc muốn làm để hệ thống tìm component phù hợp theo intent filter và điều kiện của hệ thống.

### 3.1. Explicit Intent cho màn hình nội bộ

Ví dụ trong app khảo sát hiện trường, Activity A mở màn hình phiếu theo ID:

~~~kotlin
private const val EXTRA_DRAFT_ID = "com.example.fieldnotes.extra.DRAFT_ID"

fun openDraft(context: Context, draftId: String) {
    require(draftId.isNotBlank())

    val intent = Intent(context, DraftActivity::class.java).apply {
        putExtra(EXTRA_DRAFT_ID, draftId)
    }
    context.startActivity(intent)
}
~~~

Đây là đoạn minh họa trong môi trường đã có `DraftActivity` và import Android tương ứng. Nếu `context` không phải Activity, việc mở Activity có thể cần cờ `FLAG_ACTIVITY_NEW_TASK` tùy ngữ cảnh. Với ứng dụng một Activity dùng Jetpack Navigation, có thể chọn điều hướng nội bộ thay vì tạo thêm Activity; quy tắc **truyền ID thay vì object dữ liệu lớn** vẫn tương tự.

Activity đích cần xử lý dữ liệu đầu vào:

~~~kotlin
class DraftActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val draftId = intent.getStringExtra(EXTRA_DRAFT_ID)
            ?.takeIf { it.isNotBlank() && it.length <= 64 }

        if (draftId == null) {
            finish()
            return
        }

        // Repository tải phiếu bằng ID và kiểm tra quyền của user hiện hành.
        // Không tin rằng ID hợp lệ đồng nghĩa người dùng được phép xem phiếu.
    }
}
~~~

Khi Activity được mở lần nữa qua `onNewIntent` với launch mode/flags tương ứng, cần **áp dụng lại các kiểm tra** giống lúc `onCreate` và cập nhật nguồn trạng thái đúng cách. Intent extras có thể đến từ một điểm vào khác nếu có thành phần được export; **không dùng sự hiện diện của ID làm bằng chứng quyền truy cập**.

**Không gửi access token, mật khẩu hoặc ảnh kích thước lớn qua extras.** Giá trị trong Intent có thể xuất hiện ở luồng IPC, logging không an toàn hoặc được chuyển tiếp ngoài ý muốn; dữ liệu lớn còn gặp giới hạn của Binder transaction.

### 3.2. Implicit Intent cho hành động do hệ thống chọn app

Ví dụ mở URL HTTPS qua ứng dụng phù hợp:

~~~kotlin
val website = Uri.parse("https://docs.example.invalid/help")
val viewIntent = Intent(Intent.ACTION_VIEW, website)

if (viewIntent.resolveActivity(packageManager) != null) {
    startActivity(viewIntent)
} else {
    // Hiển thị thông báo: không tìm được ứng dụng phù hợp.
}
~~~

Mã trên là minh họa; theo phiên bản Android và giới hạn package visibility, kết quả truy vấn `resolveActivity` có thể chịu ảnh hưởng phạm vi ứng dụng mà package manager cho thấy. Vẫn cần xử lý `ActivityNotFoundException` nếu việc gọi không thực hiện được. Không xây URL theo dữ liệu không tin cậy mà không kiểm tra scheme/host, và không đưa token/session vào query string.

Nếu chỉ định app đích cụ thể, dùng explicit component/package và kiểm tra app phù hợp; không giả định intent filter là tường lửa bảo mật. Một exported Activity có thể nhận **explicit Intent không khớp filter dự kiến**, nên tự kiểm tra input ở entry point.

### 3.3. Activity Result API cho hành động có phản hồi

Thay vì tự giữ request code giữa các thay đổi lifecycle, AndroidX cung cấp Activity Result API. Ví dụ cho người dùng chọn một tệp ảnh:

~~~kotlin
class PhotoActivity : AppCompatActivity() {
    private val pickImage = registerForActivityResult(
        ActivityResultContracts.GetContent()
    ) { uri: Uri? ->
        if (uri != null) {
            // ContentResolver.openInputStream(uri) rồi sao chép dữ liệu
            // vào nơi lưu của ứng dụng theo một coroutine phù hợp.
            // URI và quyền truy cập có thời hạn: không giữ URI vô thời hạn
            // nếu không có cơ chế cấp quyền dài hạn thích hợp.
        }
    }

    fun chooseImage() {
        pickImage.launch("image/*")
    }
}
~~~

Mã giả định dự án có dependency AndroidX Activity thích hợp và imports. Callback có lifecycle integration giúp nhận kết quả hợp lý khi Activity được tạo lại; **không bảo đảm dữ liệu đã chọn tự được lưu bền vững**. Nếu cần truy cập URI nhiều lần sau khi process chết, đánh giá `ACTION_OPEN_DOCUMENT`/`ActivityResultContracts.OpenDocument` và việc xin persisted URI permission trong điều kiện provider/contract hỗ trợ; không gọi `takePersistableUriPermission` tùy tiện với mọi URI.

## 4. AndroidManifest: ranh giới “exported” là quyết định bảo mật

`android:exported` cho biết component được mở cho ứng dụng khác tiếp cận theo quy định Android hay không. Cách đặt an toàn thường là **để thành phần chỉ phục vụ nội bộ không được export**, còn điểm vào công khai chỉ mở vì yêu cầu rõ ràng.

Ví dụ **đoạn bên trong `<application>`** trong AndroidManifest.xml:

~~~xml
<activity
    android:name=".editor.DraftActivity"
    android:exported="false" />

<service
    android:name=".sync.InternalSyncService"
    android:exported="false" />

<receiver
    android:name=".notifications.InternalActionReceiver"
    android:exported="false" />

<activity
    android:name=".links.OpenDraftLinkActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="links.example.invalid"
            android:pathPrefix="/draft/" />
    </intent-filter>
</activity>
~~~

`links.example.invalid` là host giả định, **không thể dùng để xác minh App Links thực tế**; dự án phải có tên miền HTTPS mà mình kiểm soát và công bố tệp Digital Asset Links thích hợp. App Links giúp liên kết website tới app đúng cách, nhưng **không xác thực người dùng**.

**Quy tắc phiên bản quan trọng:** với ứng dụng target Android 12 (API 31) trở lên, Activity/Service/BroadcastReceiver có `intent-filter` phải khai báo rõ `android:exported`; thiếu có thể khiến build/cài đặt thất bại. Activity có bộ lọc LAUNCHER để hệ thống mở ứng dụng thường cần `exported=true`; không được tự động đặt mọi component có filter là public.

Một vài điều dễ nhầm:

1. **`exported=false` giảm khả năng ứng dụng khác gọi component**, nhưng không thay thế kiểm tra nghiệp vụ và không làm private data tự động an toàn nếu ứng dụng có điểm vào khác lộ dữ liệu.
2. **`exported=true` không có nghĩa ai cũng được làm mọi thứ.** Component phải validate action/data, kiểm tra xác thực, phân quyền và phạm vi dữ liệu.
3. **Intent filter chủ yếu giúp định tuyến**, không phải bộ lọc ủy quyền. Một app bên ngoài có thể thử explicit Intent tới exported component.
4. **Manifest cuối cùng là kết quả merge.** Library/manifest placeholders/build variant có thể ảnh hưởng component; phải kiểm tra **Merged Manifest của release variant**, không chỉ tệp nguồn.

## 5. Deep link và App Links: điểm vào bên ngoài là dữ liệu không tin cậy

Giả sử app hỗ trợ link:

~~~text
https://links.example.invalid/draft/F-204
~~~

Khi app nhận link, cần:

- kiểm tra `action == Intent.ACTION_VIEW`, scheme là `https`, host thuộc allowlist và path đúng cấu trúc;
- giới hạn độ dài, bảng ký tự và định dạng ID; không ghép giá trị trực tiếp vào SQL hoặc đường dẫn file;
- nếu chưa đăng nhập, điều hướng tới luồng login rồi xử lý lại yêu cầu sau khi được phép;
- tải phiếu qua repository và **kiểm tra user hiện hành có quyền xem phiếu đó**;
- xử lý link hết hạn, không tồn tại, bị thu hồi hoặc trỏ sai tenant;
- không để parameter deep link kích hoạt trực tiếp hành động phá hủy như xóa/sửa/chi trả mà không có xác nhận/ủy quyền thích hợp.

Một kiểm tra Kotlin rút gọn:

~~~kotlin
fun parseDraftId(intent: Intent): String? {
    if (intent.action != Intent.ACTION_VIEW) return null

    val uri = intent.data ?: return null
    if (uri.scheme != "https") return null
    if (uri.host != "links.example.invalid") return null

    val segments = uri.pathSegments
    if (segments.size != 2 || segments[0] != "draft") return null

    val id = segments[1]
    return id.takeIf {
        it.length in 1..64 &&
            it.all { ch -> ch.isLetterOrDigit() || ch == '-' }
    }
}
~~~

Đây chỉ là **kiểm tra cú pháp của URL**, không phải kiểm tra quyền. Trong production, cần host thật, quy tắc ID cụ thể (ví dụ UUID/ULID), kiểm tra normalization/encoding theo contract và authorization tại repository/backend. Một Intent có `data` phù hợp không chứng minh nó được gửi từ website tin cậy: app khác có thể chủ động tạo cùng Intent.

### 5.1. Tránh intent redirection

Mẫu nguy hiểm:

~~~kotlin
// KHÔNG DÙNG với dữ liệu không tin cậy:
val target = intent.getParcelableExtra<Intent>("next")
if (target != null) startActivity(target)
~~~

Nếu exported Activity nhận nested Intent do app khác kiểm soát rồi chuyển tiếp như trên, attacker có thể dùng app làm trung gian để truy cập component hoặc chuyển tiếp quyền URI không phù hợp.

**Khắc phục:** tốt nhất chỉ chấp nhận action nghiệp vụ có cấu trúc rõ (`draftId`, `operation` thuộc enum allowlist), tự dựng explicit Intent mới đến component nội bộ. Nếu bắt buộc nhận nested Intent, dùng AndroidX `IntentSanitizer`/allowlist component, action, URI, extras và flags, đặc biệt các cờ `FLAG_GRANT_*_URI_PERMISSION`. Từ Android 16 có tăng cường mặc định nhằm giảm một số kiểu chuyển tiếp Intent nguy hiểm, nhưng **không được lấy biện pháp OS làm thay thế kiểm tra input và thiết kế tối thiểu quyền**.

## 6. BroadcastReceiver: sự kiện không phải lệnh đặc quyền mặc định

Broadcast có thể là thông báo về sự kiện của hệ thống hoặc ứng dụng. Một receiver có thể được khai báo trong manifest hoặc đăng ký động bằng `registerReceiver`. Cần xác định:

- Sender nào được phép gửi?
- Receiver nên nhận khi Activity đang hiển thị, hay ngay cả khi UI không tồn tại?
- Event chỉ thông báo “có thay đổi” hay thực sự yêu cầu tác vụ có tác động?
- Có cần chạy job dài, retry hay sống qua process death?

### 6.1. Receiver động chỉ dành cho phạm vi cần thiết

Ví dụ đăng ký receiver khi Activity bắt đầu và hủy khi dừng:

~~~kotlin
private const val ACTION_REFRESH =
    "com.example.fieldnotes.action.REFRESH"

private val refreshReceiver = object : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == ACTION_REFRESH) {
            // Yêu cầu reload nhẹ, không làm I/O dài trên main thread.
        }
    }
}

override fun onStart() {
    super.onStart()

    ContextCompat.registerReceiver(
        this,
        refreshReceiver,
        IntentFilter(ACTION_REFRESH),
        ContextCompat.RECEIVER_NOT_EXPORTED
    )
}

override fun onStop() {
    unregisterReceiver(refreshReceiver)
    super.onStop()
}
~~~

Đoạn trên minh họa phần method/field trong một Activity đã có imports Android/AndroidX Core tương ứng. Phải đảm bảo đăng ký–hủy cân bằng và xử lý ngoại lệ nếu code thực tế có nhiều nhánh lifecycle. `RECEIVER_NOT_EXPORTED` giúp hạn chế nguồn phát từ ứng dụng khác. Nếu receiver thật sự cần nhận broadcast từ ứng dụng ngoài hoặc một số thành phần hệ thống có UID đặc biệt, cần thiết kế lại phạm vi export và permission chứ không tùy tiện đổi flag.

**Lưu ý phiên bản:** app target Android 14 (API 34)+ khi đăng ký nhiều loại receiver động phải chỉ định `RECEIVER_EXPORTED` hoặc `RECEIVER_NOT_EXPORTED`; một ngoại lệ là receiver chỉ nhận system broadcasts theo contract Android. Có sự khác biệt giữa API nền tảng và AndroidX, nên chọn overload/flag được thư viện và minSdk hỗ trợ.

### 6.2. Receiver không được trở thành backend RPC không bảo vệ

Một receiver export `true` chấp nhận action `DELETE_ALL_DRAFTS` và xóa dữ liệu khi có broadcast là thiết kế nguy hiểm: app khác có thể gửi broadcast phù hợp. Nếu sự kiện có tác động nhạy cảm:

- ưu tiên API nội bộ/repository hoặc receiver `exported=false` nếu không có bên ngoài cần gọi;
- nếu cần cộng tác giữa các app, bảo vệ bằng permission phù hợp (ví dụ signature) và kiểm tra input, account/ủy quyền;
- không coi action string bí mật: tên action có thể bị quan sát/phân tích;
- không dựa vào `Binder.getCallingUid()` bên trong `BroadcastReceiver.onReceive` để xác định sender một cách tổng quát; hãy dùng cơ chế sender/permission được Android hỗ trợ theo phiên bản và use case;
- công việc dài phải chuyển sang scheduler như WorkManager thay vì chặn `onReceive`. `goAsync()` chỉ cho thêm một khoảng thời gian hữu hạn để hoàn tất, không biến receiver thành job nền vô thời hạn.

Với thông báo nội bộ thường xuyên giữa ViewModel/repository, `Flow`/`StateFlow` hoặc cơ chế quan sát dữ liệu thích hợp đơn giản và rõ owner hơn broadcast.

## 7. Service, bound Service và IPC qua Binder

`Service` là component Android cho một số tác vụ không có giao diện trực tiếp; **Service không tự sinh luồng nền** và không phải bảo đảm được chạy mãi. Chạy việc chặn trên main thread trong Service vẫn có thể gây ANR. Chọn WorkManager cho công việc có thể hoãn/bền vững khi phù hợp, không tạo Service chỉ để retry một HTTP request.

**Bound Service** cho phép client kết nối bằng `bindService` và giao tiếp qua `IBinder`. Phương thức thực hiện tùy hai bên cùng process hay khác process.

| Cách giao tiếp | Phù hợp | Giới hạn/điểm bảo mật |
| --- | --- | --- |
| **Local Binder** | Các component trong cùng process của cùng app | Trả object trực tiếp; không dùng object reference local để gọi từ remote process |
| **Messenger** | Gửi message giữa các process với xử lý theo hàng đợi | Dựa trên Binder; xử lý lần lượt qua Handler, chú ý gọi callback và caller validation |
| **AIDL** | Interface IPC có kiểu rõ, nhiều phương thức, có thể xử lý đồng thời | Serialization, transaction, exception, race/multithreading, permission/caller identity |
| **ContentProvider** | Truy vấn/chia sẻ dữ liệu hoặc tệp theo URI | Cần kiểm soát read/write, tránh truy vấn quá rộng; không thay RPC tùy tiện |

### 7.1. Local Binder: dùng khi thật sự cùng process

Một Service trong cùng process có thể cung cấp Binder trả về chính instance Service. Tuy nhiên nếu đặt `android:process=":remote"` hoặc chuyển component sang process khác, giả định local object reference sẽ sai. Ngoài ra, client cần quản lý bind/unbind theo lifecycle và xử lý kết nối mất (`onServiceDisconnected`).

### 7.2. Messenger và AIDL: ranh giới remote

Khi IPC qua Binder, object được marshal/unmarshal qua process và lời gọi có thể thất bại do process đích biến mất. Với AIDL, cần thiết kế:

- interface version và mã lỗi/ngoại lệ có thể xử lý;
- tham số nhỏ, kiểu dữ liệu/Parcelable tương thích;
- kiểm soát concurrency khi Binder gọi trên thread pool, không sửa shared state tùy tiện;
- không thực hiện RPC chặn lâu từ main thread;
- kiểm tra **caller UID/permission bên trong giao dịch phù hợp**, thay vì giả định vì client đã bind được nên mọi command đều được phép;
- xử lý `RemoteException` và việc service chết/khởi động lại.

**Phân biệt caller identity:** trong một AIDL Binder transaction, có thể dùng cơ chế như `Binder.getCallingUid()` để nhận danh tính UID của caller ở thời điểm giao dịch. Không gọi bừa ở callback không còn ngữ cảnh Binder rồi coi kết quả là sender thật; khi cần truy vấn package/signer, một UID có thể liên quan nhiều package và cần chính sách xác minh nhất quán.

### 7.3. Đừng truyền payload lớn qua Binder

Extras, Parcelables và IPC có giới hạn kích thước/tài nguyên; Binder transaction buffer thường cỡ **1 MB dùng chung giữa các giao dịch trong process**, không phải ngân sách 1 MB cố định cho mỗi Intent. Truyền bitmap, ảnh đính kèm hoặc danh sách quá lớn có thể gây `TransactionTooLargeException`, thất bại IPC hoặc làm app chậm.

Cách phù hợp hơn:

1. Ghi dữ liệu lớn vào file/storage hoặc database.
2. Truyền **ID nghiệp vụ** hoặc `content://` URI được cấp quyền tối thiểu.
3. Thành phần nhận tải nội dung theo luồng/DAO khi cần.
4. Xác nhận quyền truy cập, xóa bản tạm theo lifecycle và giới hạn kích thước/định dạng.

## 8. ContentProvider: ranh giới chia sẻ dữ liệu

`ContentProvider` biểu diễn dữ liệu theo **content URI**, để bên được phép dùng `ContentResolver` truy vấn/mở dữ liệu. Ví dụ:

~~~text
content://com.example.fieldnotes.data/drafts/F-204
~~~

Một URI là **địa chỉ tài nguyên**, không phải bằng chứng người sở hữu URI được phép truy cập. Android có thể kiểm soát bằng `android:exported`, `android:permission`, `readPermission`, `writePermission` và cơ chế **cấp quyền URI tạm thời**.

### 8.1. Provider nội bộ hay API chia sẻ công khai?

| Loại provider | Cấu hình khuyến nghị | Trách nhiệm ứng dụng |
| --- | --- | --- |
| Chỉ phục vụ chính app | `android:exported="false"`; thường không cần provider nếu DAO nội bộ đủ dùng | Không mở surface IPC không cần thiết |
| Chia sẻ dữ liệu cho app đối tác | Export chỉ khi thực sự cần và dùng permission phù hợp | Xác minh caller/authorization, ràng buộc query, lọc dữ liệu |
| Chia sẻ một file/URI ngắn hạn | `FileProvider` export false, `grantUriPermissions=true` và cấp quyền tạm thời theo URI | Scope đường dẫn an toàn, chỉ grant read/write cần thiết |
| Truy cập dữ liệu từ bên ngoài qua public provider | Contract URI/API chính thức | Phân quyền theo từng bản ghi, xử lý path traversal và projection/selection |

`ContentProvider` có thể vẫn phục vụ URI grant tạm thời **dù `exported=false`**, nếu cấu hình và Android cho phép cấp quyền. Không lấy `exported=false` làm lý do bỏ qua phạm vi file được phép chia sẻ.

### 8.2. Tránh SQL injection và lộ dữ liệu qua query

Khi triển khai `query()`, `insert()`, `update()`, `delete()` cho provider bên ngoài, không ghép `selection`/query input không tin cậy trực tiếp vào SQL string. Dùng parameter binding và danh sách cột/operation được phép. Kiểm tra URI path segments, projection, sort order và giới hạn số bản ghi; đừng để client yêu cầu “toàn bộ bảng người dùng” nếu chỉ được xem một phiếu.

Ví dụ kiểm tra quyền theo bản ghi:

~~~text
Incoming URI: /drafts/F-204
  → parse ID hợp lệ
  → xác nhận caller hoặc session/permission theo contract
  → kiểm tra F-204 thuộc dữ liệu được chia sẻ
  → trả chỉ cột cho phép; không trả token, metadata nhạy cảm
~~~

Android permission chỉ là một lớp. Nếu dữ liệu thuộc tài khoản người dùng và backend yêu cầu auth, provider phải tránh công bố dữ liệu của tài khoản khác dù caller có quyền mở provider.

## 9. FileProvider và chia sẻ URI an toàn

Ứng dụng khảo sát muốn cho nhân viên chia sẻ ảnh minh chứng của phiếu `F-204` với app khác. Gửi đường dẫn file private như `/data/user/0/.../photo.jpg` thường không dùng được và có thể khuyến khích cấu hình sai. `FileProvider` cho phép xuất một **content URI** và cấp quyền tạm thời để app nhận đọc được file nằm trong vùng đã cấu hình.

### 9.1. Khai báo provider

Đoạn manifest **bên trong `<application>`**:

~~~xml
<provider
    android:name="androidx.core.content.FileProvider"
    android:authorities="com.example.fieldnotes.files"
    android:exported="false"
    android:grantUriPermissions="true">
    <meta-data
        android:name="android.support.FILE_PROVIDER_PATHS"
        android:resource="@xml/file_paths" />
</provider>
~~~

`res/xml/file_paths.xml` (minh họa; chỉ cho phép file trong thư mục con cần thiết):

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <files-path
        name="exports"
        path="exports/" />
</paths>
~~~

**Lưu ý cấu hình:** `android:authorities` phải duy nhất theo application ID thực tế; với flavor dev/staging/prod nên dùng manifest placeholder tương ứng `applicationId` thay cho hardcode duy nhất production. Ví dụ trên chỉ mô tả một bản cài đặt. Không dùng root path quá rộng như `path="."` nếu chỉ cần cho phép một thư mục nhỏ.

### 9.2. Cho người dùng chọn app nhận file

Giả sử file đã được ghi an toàn vào `filesDir/exports/photo.jpg` và không chứa dữ liệu vượt quá phạm vi được phép chia sẻ:

~~~kotlin
val file = File(filesDir, "exports/photo.jpg")
val uri = FileProvider.getUriForFile(
    this,
    "com.example.fieldnotes.files",
    file
)

val share = Intent(Intent.ACTION_SEND).apply {
    type = "image/jpeg"
    putExtra(Intent.EXTRA_STREAM, uri)
    clipData = ClipData.newUri(contentResolver, "photo", uri)
    addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
}
startActivity(Intent.createChooser(share, "Chia sẻ ảnh"))
~~~

Mã giả định đã import Android/AndroidX, file thật sự nằm trong đường dẫn được provider cho phép và thiết bị có Activity phù hợp. Với variant khác nhau, lấy authority từ cấu hình đã build đúng app ID; không hardcode authority production vào staging. Có thể cần kiểm tra quyền và chính sách truy cập tài liệu trước khi đưa ra chooser.

Chọn `FLAG_GRANT_READ_URI_PERMISSION` khi bên nhận chỉ cần đọc. Không cấp quyền ghi nếu không cần. URI grant có vòng đời theo cơ chế Android, có thể bị thu hồi theo API; nếu người dùng thu hồi quyền/chia sẻ xong hoặc dữ liệu đã bị xóa, ứng dụng cần xử lý trường hợp URI không còn đọc được.

**Không cấp URI grant cho “toàn bộ dữ liệu trong provider” chỉ vì cần chia sẻ một ảnh.** Cấu hình `FileProvider` path scope và URI cụ thể quyết định phần dữ liệu bên nhận có cơ hội truy cập.

## 10. PendingIntent: trao quyền gọi hành động sau này

`PendingIntent` khác với `Intent` thông thường: nó là một đối tượng token cho phép hệ thống hoặc bên nhận **thực thi một Intent với quyền danh tính của ứng dụng đã tạo token** theo các ràng buộc Android. Vì vậy, PendingIntent là **khả năng được ủy quyền** (*capability*) và cần được xem như tài sản bảo mật.

Ví dụ dùng PendingIntent để mở màn hình trạng thái đồng bộ từ thông báo:

~~~kotlin
val openStatus = Intent(this, SyncStatusActivity::class.java).apply {
    putExtra("draftId", "F-204")
}

val pendingIntent = PendingIntent.getActivity(
    this,
    204, // requestCode phải được thiết kế tránh va chạm không mong muốn
    openStatus,
    PendingIntent.FLAG_UPDATE_CURRENT or
        PendingIntent.FLAG_IMMUTABLE
)
~~~

Ứng dụng còn cần tạo notification channel/notification và gắn token theo API tương ứng; đoạn trên tập trung vào vấn đề PendingIntent.

### 10.1. Vì sao ưu tiên FLAG_IMMUTABLE?

- `FLAG_IMMUTABLE` ngăn **bên nhận token** tùy ý điền/sửa những phần Intent theo cơ chế gửi của PendingIntent.
- `FLAG_MUTABLE` chỉ nên dùng khi tính năng thật sự cần bên nhận sửa dữ liệu trong Intent, ví dụ một số trường hợp inline reply. Nếu cần mutable, phải ràng buộc target rõ ràng và kiểm tra các trường có thể thay đổi.
- Từ Android 12 với app target API 31+, việc tạo PendingIntent cần khai báo rõ mutability. Với app target Android 14 (API 34)+, mutable PendingIntent có base Intent không chỉ định component hoặc package chịu hạn chế bổ sung.
- `FLAG_UPDATE_CURRENT` **vẫn cho phép chính ứng dụng tạo token cập nhật extras** dù PendingIntent immutable. “Immutable” không có nghĩa dữ liệu cũ không bao giờ được thay bởi creator.
- Khi PendingIntent được tạo nhiều lần, cách Android đối sánh identity không dựa vào extras đơn thuần; cần thiết kế requestCode, action/data hoặc cơ chế hủy/thay thế để không vô tình tái sử dụng token của phiếu khác.

Nếu chia sẻ PendingIntent cho app khác, chỉ cấp hành động tối thiểu mà app đó cần. Không tạo token dẫn trực tiếp đến Activity/exported action có thể xóa tất cả dữ liệu hoặc thực hiện thanh toán mà không qua kiểm tra nghiệp vụ; bất kỳ bên nào cầm token hợp lệ đều có thể cố sử dụng nó theo contract của token.

## 11. Custom permission và kiểm tra danh tính caller

Khi phải cung cấp dịch vụ cho **một ứng dụng đối tác được ký bằng chứng thư mà nhóm kiểm soát**, có thể dùng **permission với protectionLevel="signature"** như một lớp bảo vệ IPC.

Ví dụ manifest (đặt `<permission>` trực tiếp dưới `<manifest>`, không phải `<application>`):

~~~xml
<permission
    android:name="com.example.fieldnotes.permission.ACCESS_PARTNER_SYNC"
    android:protectionLevel="signature" />

<application>
    <service
        android:name=".partners.PartnerSyncService"
        android:exported="true"
        android:permission=
            "com.example.fieldnotes.permission.ACCESS_PARTNER_SYNC" />
</application>
~~~

Đây là **mẫu minh họa cấu trúc**; manifest thật phải có namespace và toàn bộ cấu hình app hợp lệ. App đối tác cần khai báo `uses-permission` phù hợp và thỏa điều kiện chữ ký do Android kiểm soát. Không phải đối tác bên ngoài nào cũng cùng chữ ký; nếu khác signer, cần hợp đồng xác thực khác, không chuyển permission sang mức `normal` chỉ để chạy được.

**Vẫn phải validate tham số và quyền nghiệp vụ.** Signature permission chứng minh quan hệ chữ ký ở lớp ứng dụng, không chứng minh người dùng hiện tại hoặc account đang có quyền sửa phiếu `F-204`.

Với Binder/AIDL, caller identity cần được đọc **trong giao dịch IPC đúng ngữ cảnh**, kèm kiểm tra UID/package signing nếu contract đòi hỏi. Không tin tên package dạng chuỗi được client gửi trong extras. Nếu một UID liên quan nhiều package hoặc ứng dụng sử dụng shared UID cũ, logic cần tuân theo policy xác minh cụ thể thay vì chỉ so sánh tên hiển thị.

## 12. Thiết kế quyền trên từng điểm vào: không chỉ dựa vào exported

Giả sử app có `DraftActivity` nội bộ, `OpenDraftLinkActivity` nhận HTTPS link từ bên ngoài và `PartnerSyncService` dành cho ứng dụng đồng hành. Mỗi entry point cần một **security contract**.

| Entry point | Ai được gọi | Input chấp nhận | Hành động và authorization | Khi sai phải làm gì |
| --- | --- | --- | --- | --- |
| `DraftActivity` | Nội bộ app | ID phiếu hợp lệ | Repository tải theo session hiện hành | Hiện lỗi/finish, không lộ dữ liệu |
| `OpenDraftLinkActivity` | App/browser bên ngoài | HTTPS host/path allowlist, ID | Login nếu cần, xác thực quyền xem trên backend | Từ chối link, không tự bypass login |
| `PartnerSyncService` | App đối tác đã được chứng thực | Lệnh và account/draft ID theo contract | Permission và kiểm tra caller/role trên từng thao tác | Trả mã lỗi quyền, không thực thi |
| `InternalActionReceiver` | Chính app theo cấu hình export/registration | Action được định nghĩa | Không nhận lệnh xóa dữ liệu từ app ngoài | Bỏ qua event lạ, log không chứa bí mật |
| `FileProvider` | Bên giữ URI grant hợp lệ | URI nằm trong exports directory | Chỉ đọc file được chọn/được grant | Bị Android từ chối hoặc provider trả lỗi |
| Notification PendingIntent | Người/ hệ thống giữ token hợp lệ | Action explicit và extras nhỏ | Mở UI; thao tác nhạy cảm vẫn kiểm tra session | Điều hướng login/nhắc quyền |

**Nguyên tắc nhất quán:** chỉ cấp khả năng truy cập đến **một đối tượng và một hành động cụ thể** khi có thể. Đừng biến một app partner được đọc một file thành app có quyền query toàn bộ database hay gọi Service tùy ý.

### 12.1. Threat model ngắn cho tính năng “mở phiếu từ link”

1. **Asset:** nội dung phiếu, ảnh, vị trí, danh tính nhân viên.
2. **Entry:** exported Activity nhận ACTION_VIEW HTTPS URI.
3. **Attacker có thể:** tự tạo Intent/deep link, thay ID/tenant, gửi path lạ, thử payload dài hoặc nested Intent.
4. **Ranh giới:** từ dữ liệu bên ngoài vào UI/router, từ router vào repository, từ repository đến backend.
5. **Kiểm soát:** allowlist scheme/host/path; giới hạn input; session authentication; authorization theo tài khoản/phiếu; không thực thi nested Intent; log tối thiểu.
6. **Test:** chưa đăng nhập, thiếu quyền, ID của user khác, path sai, URI encoded bất thường, app link chưa verified, app bị kill rồi mở lại.
7. **Hậu kiểm:** bảo đảm không ghi token/URI chứa PII vào log; xử lý lỗi rõ ràng cho người dùng.

## 13. Vòng đời, xử lý nền và độ bền dữ liệu

Một lời gọi Intent mở Activity **không đồng nghĩa object của Activity trước vẫn còn**. Android có thể tạo lại component khi cấu hình thay đổi hoặc process chết. Service có thể bị kết thúc theo giới hạn của OS. Receiver chỉ có thời gian hữu hạn để xử lý sự kiện.

**Tách luồng giao tiếp với trạng thái cần giữ:**

~~~mermaid
flowchart TD
    UI["DraftActivity: người dùng bấm Lưu"] --> UC["SaveDraftUseCase"]
    UC --> DB["Room/database: F-204 PENDING"]
    UC --> JOB["WorkManager enqueue job với draftId=F-204"]
    UI -->|"đóng hoặc process chết"| STOP["Object UI và callbacks trong RAM mất"]
    JOB --> WORK["Worker được OS cấp cơ hội thực thi"]
    WORK --> DB
    WORK --> AUTH["Kiểm tra session/quyền hiện hành"]
    AUTH --> API["API qua HTTPS + idempotency key"]
    API --> RESULT["Cập nhật trạng thái DB"]
    RESULT --> NEWUI["Màn hình mới observe DB"]
~~~

Trong trường hợp phiếu `F-204` cần đồng bộ khi mạng phục hồi:

1. UI gọi use case, ghi phiếu **trước** khi báo “Đã lưu ngoại tuyến”.
2. Use case ghi job descriptor (ID, constraint, chính sách retry) qua WorkManager.
3. Nếu process chết, mọi ViewModel, listener, in-memory singleton và coroutine cũ có thể mất.
4. Khi WorkManager chạy Worker mới, nó lấy repository qua graph hiện tại, đọc phiếu từ database, kiểm tra account và gửi.
5. Request có idempotency key để retry không tạo duplicate trên server.
6. UI quan sát database để cập nhật trạng thái, không phụ thuộc callback từ một Activity đã bị hủy.

**Không truyền Activity/Context của UI hoặc token vào `Data` của WorkManager.** Work request chỉ chứa thông số nhỏ có thể serialize, nên lưu đối tượng nghiệp vụ vào database và truyền ID.

WorkManager bảo đảm tốt hơn cho công việc deferrable cần persistence theo contract của hệ thống nhưng **không bảo đảm thực thi đúng giây**: việc chạy còn phụ thuộc constraint, pin, quota, OS policy và trạng thái ứng dụng. Android Service foreground là cơ chế khác với điều kiện/kế hoạch chạy riêng; không dùng foreground service tùy tiện để tránh scheduler.

### 13.1. Android Task không đồng nghĩa background task

Trong Android, **Task/back stack** là cách hệ thống tổ chức các Activity liên quan điều hướng; “tác vụ nền” ở tài liệu này là công việc như WorkManager/JobScheduler. Cờ Intent như `FLAG_ACTIVITY_NEW_TASK` ảnh hưởng cách mở Activity/task, **không phải** lệnh tạo worker nền.

### 13.2. Receiver và process death

Không dựa vào một receiver động đăng ký trong Activity để “luôn nhận mọi sự kiện” khi app đã chết. Nếu sự kiện cần xử lý ngay cả khi UI không tồn tại, phải xem xét broadcast nào Android cho phép khai báo receiver trong manifest, các giới hạn implicit broadcast và cơ chế nền phù hợp. Khi nhận event quan trọng, ghi trạng thái cần thiết vào storage và đặt lịch công việc bền vững thay vì giữ callback chờ lâu.

## 14. Dữ liệu không tin cậy: kiểm tra từ đầu vào đến hành động

Một input có thể có vẻ nhỏ nhưng gây vấn đề khi nó được biến thành authority, đường dẫn, query, URL hoặc lệnh:

| Nguồn dữ liệu | Lỗi dễ mắc | Kiểm soát |
| --- | --- | --- |
| `Intent.getStringExtra("draftId")` | ID rỗng, quá dài, ID người khác | Giới hạn định dạng/độ dài, kiểm tra quyền account |
| Deep link path/query | Host giả, path traversal, redirect URI lạ | Scheme/host/path allowlist, normalize và reject ký tự ngoài contract |
| Parcelable/Serializable từ app khác | ClassLoader/kiểu dữ liệu không hợp lệ, payload quá lớn | Chỉ nhận loại đã định nghĩa, xử lý bad parcel, không deserialize object tùy ý |
| Provider URI và query | Đọc/ghi ngoài phạm vi, injection vào SQL | URI routing, parameter binding, read/write permission và row authorization |
| AIDL message | Caller không tin cậy, command bất hợp lệ | Kiểm tra UID/signature/permission và business role trong transaction |
| Broadcast action | App ngoài giả mạo sự kiện | Non-exported/signature permission, không thực hiện lệnh đặc quyền qua broadcast mở |
| PendingIntent | Token bị tái sử dụng hoặc mutable sai | Explicit target, immutable mặc định, requestCode identity rõ |
| URI grant | Cho phép đọc cả directory hoặc cấp quyền write không cần | FileProvider paths nhỏ, read grant theo URI, revoke khi thích hợp |

Đừng nhầm **validation** với **authorization**: `draftId` đúng cấu trúc chỉ giúp xử lý dữ liệu an toàn; người dùng vẫn phải có quyền xem/sửa phiếu. Backend không được tin quyền do client tự khai báo. Khi dùng Android Keystore hoặc quyền runtime camera/vị trí, component cũng phải kiểm tra trạng thái thực tế của hệ điều hành thay vì dùng một boolean cũ.

**Tối thiểu dữ liệu:** chỉ truyền ID/URI và contract nhỏ qua boundary. Những giá trị như mật khẩu, key hoặc session token không nên được đưa vào Intent, broadcast, content URI hay log; dùng credential storage thích hợp và API xác thực tại nơi thực thi.

## 15. Tình huống thực hành: chia sẻ ảnh nhưng không lộ phiếu

### 15.1. Đề bài tình huống

Ứng dụng khảo sát `FieldNotes` trên Android lưu phiếu `F-204` cùng ảnh vào storage nội bộ. Người dùng được phép:

- mở phiếu từ link HTTPS đã xác minh;
- chia sẻ **một ảnh được chọn** sang ứng dụng email/chat;
- nhấn thông báo “Xem trạng thái đồng bộ”;
- tiếp tục đồng bộ offline qua WorkManager ngay cả khi Activity đóng.

Ứng dụng **không được** cho app khác truy cập toàn bộ phiếu, đọc database, dùng token nhân viên hoặc gọi hành động xóa phiếu chỉ nhờ biết URL.

### 15.2. Thiết kế đề xuất

| Nhu cầu | Component/API | Ranh giới bảo mật |
| --- | --- | --- |
| Mở phiếu bằng App Link | `OpenDraftLinkActivity` export true, kiểm tra URI rồi gọi repository | Caller ngoài không được bypass login/authorization |
| Chỉnh sửa phiếu | `DraftActivity` export false; UI nhận ID nội bộ | App ngoài không gọi trực tiếp màn hình chỉnh sửa |
| Chọn ảnh đính kèm | Picker/Activity Result và storage do app quản lý | Kiểm tra định dạng/kích thước, copy sang storage được phép |
| Chia sẻ ảnh | FileProvider export false + read-only URI grant | Chỉ ảnh nằm trong thư mục exports, không cấp DB/private token |
| Xem trạng thái từ notification | Explicit immutable PendingIntent | Token chỉ mở màn hình; thao tác nhạy cảm phải kiểm tra session |
| Đồng bộ khi có mạng | WorkManager với ID `F-204` | Worker đọc DB, auth, retry/idempotency; không giữ Activity |

### 15.3. Thử nghiệm phòng vệ

1. **Ứng dụng giả tấn công** cố mở `DraftActivity` trực tiếp: mong đợi Android từ chối vì không export; kiểm tra trên bản release đã merge manifest.
2. Gửi link với ID thuộc user khác đến `OpenDraftLinkActivity`: component nhận URL nhưng **không hiển thị dữ liệu**, repository/backend trả kết quả từ chối phù hợp.
3. Gửi nested Intent hoặc `draftId` cực dài: route phải từ chối/sanitize, không chuyển tiếp Intent không tin cậy và không crash.
4. Chia sẻ ảnh qua chooser, app nhận đọc được ảnh khi có grant hợp lệ nhưng không đọc được database/tệp ngoài đường dẫn cho phép.
5. Lặp lại một PendingIntent với các extras khác và cùng requestCode: kiểm tra không mở nhầm phiếu; điều chỉnh identity/replace policy nếu cần.
6. Đóng Activity khi WorkManager còn enqueued; job khi được chạy không cần UI và đọc được dữ liệu đã commit.
7. Đổi tài khoản từ A sang B: job cũ không gửi dữ liệu tài khoản A bằng credential B; có chính sách hủy/chặn/đổi scope.
8. Thu hồi permission camera/vị trí trong Settings: thành phần kiểm tra lại bằng OS API và cung cấp fallback phù hợp.

**Bằng chứng cần giữ:** bản manifest đã merge, log đã che PII, danh sách component exported, kết quả kiểm tra URI grant, trạng thái Worker và phản hồi quyền ở backend test. Không đưa credential thật hoặc toàn bộ ảnh nhạy cảm vào báo cáo.

## 16. Cách kiểm thử component bằng Android Studio, ADB và instrumented test

### 16.1. Kiểm tra Merged Manifest

Trước tiên mở **Merged Manifest** của đúng variant Android. Rà:

- Activity/Service/BroadcastReceiver/Provider nào là `exported=true`?
- Có intent filter nào xuất hiện do thư viện hoặc manifest merge?
- Permission nào bảo vệ component công khai? Có dùng signature permission khi phù hợp?
- FileProvider authority có đúng application ID của dev/staging/prod?
- Có debug component hoặc test receiver bị xuất hiện trong bản release không?

Không chỉ đọc một tệp `AndroidManifest.xml` ở `src/main`. Config từ Gradle/build type/flavor/library có thể thay đổi giá trị cuối cùng.

### 16.2. ADB với thiết bị thử

Trên thiết bị đã cho phép debugging, có thể dùng một số lệnh **kiểm tra đường tiếp nhận** (thay package/component/host bằng dữ liệu từ build test):

~~~bash
adb shell am start \
  -n com.example.fieldnotes/.links.OpenDraftLinkActivity \
  -a android.intent.action.VIEW \
  -d 'https://links.example.invalid/draft/F-204'

adb shell am start \
  -n com.example.fieldnotes/.editor.DraftActivity
~~~

Lệnh đầu thử explicit launch vào Activity nhận link; vì explicit launch có thể vượt qua logic lọc Intent của hệ thống, code phải **tự kiểm tra** action/URI và quyền. Lệnh hai nên bị từ chối với Activity không export khi gọi từ shell UID không được phép; kiểm thử với một **ứng dụng test độc lập** sẽ phản ánh đường tấn công liên ứng dụng tốt hơn. Tính khả dụng và nội dung log phụ thuộc build, phiên bản OS, quyền ADB và cấu hình app.

Có thể xem logcat để biết lỗi quyền, `SecurityException` hoặc logic từ chối; không sửa `exported=true` chỉ để làm một lệnh ADB đi qua.

### 16.3. Test contract và authorization

| Loại test | Điều kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Unit test parser | URL hợp lệ, sai scheme/host, ID rỗng/quá dài | Chỉ chấp nhận trường hợp đúng contract |
| Unit test repository | Account A yêu cầu ID của B | Trả kết quả không có quyền, không rò dữ liệu |
| Instrumented test Intent | Component nội bộ nhận đúng ID | Khởi tạo state, xử lý thiếu extras |
| Test exported component từ app khác | Gửi Intent không tin cậy tới entry point | Không bypass auth/không làm thao tác cấm |
| Test FileProvider | URI có read grant và URI ngoài root | Chỉ đọc file được phép, từ chối đường dẫn khác |
| Test PendingIntent | Reuse, mutable/immutable, intent flags | Không bị thay target hoặc mở nhầm bản ghi |
| Test lifecycle | Rotate, process death, WorkManager restore | Không mất bản nháp; job không cần instance UI |
| Test permission | Deny/revoke/grant lại quyền | Không crash, không dùng trạng thái cache sai |

Đo trên thiết bị thật đối với hành vi quyền, camera, power management và background scheduling. **Force-stop của người dùng/ADB không giống process bị hệ điều hành thu hồi**, nên ghi rõ cách tái hiện.

## 17. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Vì sao nguy hiểm | Sửa thế nào |
| --- | --- | --- |
| “Tất cả component export true để gọi cho tiện.” | Mở điểm vào cho app khác | Mặc định internal non-exported, chỉ mở entry point có contract |
| “Có intent-filter nên chỉ app đúng action mới gọi được.” | Explicit Intent có thể tới exported component không dựa vào filter | Validate input và authorization tại handler |
| “ID truyền qua Intent là đáng tin.” | Caller có thể tự chọn ID | Kiểm tra ID thuộc account và role hiện hành |
| “Ẩn action string là đủ bảo mật.” | Chuỗi có thể bị tìm thấy, giả mạo | Dùng permission/export rule và business auth |
| “BroadcastReceiver chạy background bao lâu cũng được.” | `onReceive` có thời gian hữu hạn | Chuyển việc bền vững sang WorkManager |
| “Service luôn chạy trong luồng nền.” | Service callback có thể chạy trên main thread | Thiết kế executor/coroutine phù hợp, không block UI |
| “Local Binder dùng được cho remote process.” | Object reference trực tiếp không thể tự đi qua process | Dùng Messenger/AIDL khi thật sự remote |
| “Gửi bitmap nguyên object cho Activity khác.” | Binder giới hạn transaction; RAM và IPC kém ổn định | Lưu ảnh và gửi URI/ID |
| “FileProvider export false nên không thể chia sẻ.” | URI grant tạm thời là cơ chế được thiết kế để chia sẻ | Cấp grant tối thiểu, scope path nhỏ |
| “Cho quyền write khi chia sẻ ảnh để khỏi lỗi.” | App nhận có thể sửa tài nguyên | Chỉ cấp read nếu chỉ cần đọc |
| “PendingIntent mutable giúp linh hoạt, không sao.” | Bên giữ token có thể ảnh hưởng trường được thay | Dùng immutable mặc định, explicit target khi cần mutable |
| “App Links verified là đã đăng nhập.” | Routing tên miền không chứng minh session | Login và authorization tại backend |
| “Việc đã enqueue nghĩa là đồng bộ xong.” | Work chưa được chạy hoặc mới chạy một phần | Theo dõi job/business state riêng |
| “App nằm cùng package thì luôn cùng process.” | Component có thể định nghĩa process riêng | Xác nhận process scope, xử lý IPC và process death |
| “Thấy exception là sửa bằng catch và bỏ qua.” | Che lỗi quyền/serialization hoặc rò dữ liệu | Phân loại lỗi, từ chối an toàn và báo trạng thái có thể xử lý |

## 18. Bài tập và tự đối chiếu

**Bài A — Chọn kênh giao tiếp.** Ứng dụng có một Activity, hai màn hình Compose, Room và WorkManager. Màn hình A muốn báo màn hình B dữ liệu đã thay đổi; cả hai dùng chung repository. Có cần BroadcastReceiver hay AIDL không? Vì sao?

**Bài B — Phân tích exported.** Một Activity có intent filter ACTION_VIEW và `android:exported="true"`; code chỉ kiểm tra `draftId != null` rồi hiển thị phiếu. Nêu ba đường tấn công và ba biện pháp phòng vệ quan trọng.

**Bài C — Chia sẻ một ảnh.** Người dùng muốn gửi ảnh từ vùng lưu private cho app email mà không cấp quyền đọc toàn bộ thư mục. Hãy nêu khai báo FileProvider, loại URI, cờ Intent, cơ chế thu hồi/giới hạn quyền và test phủ định cần thiết.

**Bài D — PendingIntent.** Nhóm tạo hai PendingIntent mở phiếu `F-204` và `F-205`, cùng target Activity, action và requestCode, chỉ khác extras. Phân tích nguy cơ identity collision; nêu cách thiết kế requestCode/data/flags.

**Bài E — IPC Service.** Một app đối tác khác process cần gọi dịch vụ đọc trạng thái đơn. Có thể trả về local Binder object và tin tên package do caller tự gửi không? Đề xuất contract và kiểm tra quyền phù hợp.

**Bài F — Vòng đời.** Người dùng lưu phiếu offline rồi hệ điều hành kết thúc process trước khi mạng trở lại. Vì sao một callback trong Activity không thể bảo đảm đồng bộ? Thiết kế đường đi của dữ liệu và job để phục hồi.

<details>
<summary>Gợi ý lời giải</summary>

- **A:** Không cần AIDL/broadcast. Repository phát dữ liệu qua Room Flow/StateFlow và UI observe theo lifecycle. Khi cần thông báo “có thay đổi”, một event trong cùng process cũng có thể dùng Flow/callback theo owner.
- **B:** App ngoài tạo explicit Intent; thử ID của tài khoản khác; gửi ID rất dài/malformed hoặc nested Intent nếu handler hỗ trợ. Giải pháp: validate URI/extras, authenticate + authorize theo account, không chuyển tiếp nested Intent hoặc hạn chế bằng allowlist.
- **C:** FileProvider export false + grantUriPermissions true; giới hạn `files-path` riêng; tạo `content://` URI và cấp `FLAG_GRANT_READ_URI_PERMISSION` cho app nhận, không cấp write. Kiểm thử URI ngoài path bị từ chối; tránh dữ liệu/tệp nhạy cảm ngoài ảnh được chọn.
- **D:** PendingIntent identity thường không tính extras như một phần phân biệt. Dùng requestCode riêng hoặc Intent data/action rõ từng bản ghi, cân nhắc `FLAG_UPDATE_CURRENT`/`FLAG_CANCEL_CURRENT` và `FLAG_IMMUTABLE`.
- **E:** Local Binder phù hợp cùng process, không phải remote. Dùng Messenger/AIDL theo mức phức tạp; bảo vệ exported Service bằng signature permission hoặc xác minh caller phù hợp, thêm authorization theo dữ liệu và xử lý process death/RemoteException.
- **F:** Callback/Activity trong RAM mất sau process death. Lưu bản nháp và trạng thái PENDING vào DB, enqueue WorkManager chứa draft ID, worker tái tạo repository và kiểm tra auth rồi retry/idempotency; UI mới đọc state từ DB.

</details>

## 19. Tóm tắt thiết kế

Trước khi cho hai component giao tiếp, hãy trả lời **năm câu hỏi**:

1. **Ai gọi ai?** Cùng process, khác component, khác process hay app bên ngoài?
2. **Đi qua kênh nào?** Method/Flow, explicit/implicit Intent, Activity Result, Binder, broadcast, ContentProvider hay scheduler?
3. **Ai được phép?** `android:exported`, permission, UID/signature, URI grant và authorization nghiệp vụ?
4. **Truyền gì?** ID/URI tối thiểu, dữ liệu đã validate; không gửi token, ảnh lớn hoặc object UI?
5. **Nếu bên nhận chết thì sao?** Lưu trữ bền vững, retry/cancellation, lỗi IPC và khôi phục đúng Android lifecycle?

**Quy tắc thực hành:** *giao tiếp nội bộ dùng contract đơn giản nhất; điểm vào từ bên ngoài coi input là không tin cậy; cấp quyền tối thiểu; bảo vệ dữ liệu theo bản ghi; và thiết kế sẵn cho process death.*

## Tài liệu tham khảo chính thức

- Android Developers — [Intents and intent filters](https://developer.android.com/guide/components/intents-filters).
- Android Developers — [Activity Result APIs](https://developer.android.com/training/basics/intents/result).
- Android Developers — [Behavior changes in Android 12: component exporting and PendingIntent mutability](https://developer.android.com/about/versions/12/behavior-changes-12).
- Android Developers — [Behavior changes in Android 14: implicit intents and dynamic receivers](https://developer.android.com/about/versions/14/behavior-changes-14).
- Android Developers — [Intent redirection risks and mitigations](https://developer.android.com/privacy-and-security/risks/intent-redirection).
- Android Developers — [Broadcasts overview](https://developer.android.com/develop/background-work/background-tasks/broadcasts).
- Android Developers — [Bound services overview](https://developer.android.com/develop/background-work/services/bound-services).
- Android Developers — [AIDL](https://developer.android.com/develop/background-work/services/aidl).
- Android Developers — [Content provider basics](https://developer.android.com/guide/topics/providers/content-provider-basics).
- Android Developers — [FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider).
- Android Developers — [PendingIntent API reference](https://developer.android.com/reference/android/app/PendingIntent).
- Android Developers — [App Links](https://developer.android.com/training/app-links).
- Android Developers — [WorkManager and persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [Android app security](https://developer.android.com/privacy-and-security/security).
