# Deep link, app link và universal link

## 1. Một liên kết web có thể đi đến đúng màn hình trong ứng dụng

Hãy hình dung ứng dụng **Sổ tay công việc** được phát triển cho Android và iOS. Người dùng gửi cho đồng nghiệp đường dẫn:

~~~text
https://notes.example.org/notes/N-101
~~~

Khi mở đường dẫn, người nhận cần đến **ghi chú N-101**, thay vì chỉ vào trang chủ của ứng dụng. Nếu chưa cài ứng dụng, website vẫn phải trình bày nội dung hoặc hướng dẫn phù hợp. Nếu chưa đăng nhập, ứng dụng phải yêu cầu xác thực rồi tiếp tục đến ghi chú, thay vì quên mục tiêu ban đầu.

Đó là bài toán **deep linking**. Nhưng một URL mở được màn hình chưa chắc là **Android App Link đã xác minh** hoặc **iOS Universal Link**. Còn một vấn đề nghiêm trọng hơn: URL có thể bị bất cứ người nào gửi đến ứng dụng, vì thế phải coi nội dung URL là **đầu vào không đáng tin cậy**.

Trong phạm vi module `MOBILE_APPLICATION_DEVELOPMENT`, bài học liên kết **điều hướng**, **trạng thái màn hình**, **vòng đời ứng dụng**, **xác thực**, **dữ liệu ngoại tuyến**, **SDK gốc Android/iOS** và **kiểm thử phát hành**.

### Sau bài học, bạn có thể

1. Phân biệt deep link nói chung, custom URL scheme, Android App Links và iOS Universal Links.
2. Thiết kế hợp đồng URL ổn định có thể dùng cho website, Android và iOS.
3. Cấu hình Android Manifest và Digital Asset Links (`assetlinks.json`), hiểu ảnh hưởng của chữ ký phát hành.
4. Cấu hình iOS Associated Domains và tệp `apple-app-site-association` (AASA).
5. Nhận và xử lý URL khi app **chưa chạy**, **đang chạy**, **đang ở nền** hoặc có nhiều cửa sổ/scene.
6. Đưa người dùng qua đăng nhập, quyền truy cập, tải dữ liệu và fallback mà không làm mất mục tiêu điều hướng.
7. Ngăn open redirect, giả mạo hành động, xử lý token không an toàn và điều hướng lặp; xây ma trận test trên thiết bị thực.

## 2. Ba thuật ngữ dễ nhầm lẫn

| Cơ chế | Ví dụ URL | Sự xác minh với website | Khi chưa cài ứng dụng | Ghi chú |
|---|---|---|---|---|
| **Deep link** (khái niệm chung) | URL trỏ đến nội dung/luồng cụ thể. | Tùy kỹ thuật triển khai. | Tùy loại URL và fallback. | Không phải tên của một cơ chế xác minh duy nhất. |
| **Custom URL scheme** | `fieldnotes://note/N-101` | Không có chứng thực quyền sở hữu domain HTTPS tương đương App Links/Universal Links. | Có thể không có ứng dụng xử lý scheme; trình duyệt/hệ điều hành sẽ phản ứng tùy môi trường. | Dễ xung đột giữa các app đăng ký cùng scheme; không xem scheme là danh tính tin cậy. |
| **Android App Links** | `https://notes.example.org/notes/N-101` | Android xác minh domain với app qua `assetlinks.json` và chữ ký chứng thư. | Link HTTPS vẫn có thể mở website. | Cần Manifest intent filter và cấu hình máy chủ chính xác. |
| **iOS Universal Links** | `https://notes.example.org/notes/N-101` | iOS liên kết ứng dụng với website bằng Associated Domains entitlement và AASA. | Link HTTPS có thể mở website. | Hành vi thực tế phụ thuộc website, app, hệ điều hành và lựa chọn người dùng. |

**Deep link** nói về **đích điều hướng sâu**, còn **App Links/Universal Links** nói thêm về **quan hệ được xác minh giữa website và ứng dụng**. Một ứng dụng có thể hỗ trợ deep link nhưng chưa có xác minh domain; như vậy không nên quảng bá nó là Android App Links hoặc Universal Links hoàn chỉnh.

Custom scheme vẫn hữu ích cho một số SDK tích hợp cũ hoặc luồng ứng dụng nội bộ, nhưng với **liên kết nội dung công khai và chia sẻ giữa nền tảng**, URL HTTPS có web fallback thường là thiết kế bền vững hơn.

### 2.1. “Associated” không đồng nghĩa “được ủy quyền”

Xác minh website xác nhận rằng **chủ sở hữu domain cho phép app xử lý các URL tương ứng**, không chứng minh người mở link có quyền truy cập ghi chú hoặc được phép thực hiện giao dịch. Server vẫn phải kiểm tra **authentication và authorization** cho mọi tài nguyên được yêu cầu.

~~~mermaid
flowchart LR
    Link[URL HTTPS được chia sẻ] --> OS[Hệ điều hành]
    OS -->|Liên kết domain được chấp nhận| App[Ứng dụng mobile]
    OS -->|Không có app / không route| Web[Website]
    App --> Parse[Parse + validate URL]
    Parse --> Auth[Đăng nhập + kiểm tra quyền]
    Auth --> Fetch[Repository / API / local data]
    Fetch --> Screen[Màn hình đúng nội dung]
~~~

Trên cả Android lẫn iOS, **sự lựa chọn của người dùng**, browser/app nguồn của link, tình trạng xác minh/caching và phiên bản OS có thể ảnh hưởng việc URL mở trong app hay browser. Không thiết kế sản phẩm dựa trên cam kết “100% lần bấm link sẽ vào app”.

## 3. Thiết kế hợp đồng URL dùng chung

Trước khi viết Manifest hoặc entitlement, đội mobile, web và backend cần thống nhất **URL là một giao diện công khai**. Thay đổi đường dẫn có thể phá email, QR code, link đã chia sẻ và bookmark đã tồn tại.

### 3.1. Một hợp đồng URL có thể kiểm thử

Ví dụ minh họa với domain tài liệu dành cho ví dụ:

| URL | Ý nghĩa | Chính sách nếu mở trong app |
|---|---|---|
| `https://notes.example.org/notes/N-101` | Mở một ghi chú. | Parse ID, kiểm tra phiên, kiểm tra quyền, tải rồi hiển thị. |
| `https://notes.example.org/projects/P-20` | Mở một dự án. | Tải dự án, kiểm tra quyền, chọn màn hình chi tiết. |
| `https://notes.example.org/notes/N-101?view=activity` | Chọn tab hoạt động của ghi chú. | Chỉ chấp nhận giá trị query `view` nằm trong danh sách cho phép. |
| `https://notes.example.org/help/offline` | Tài liệu trợ giúp. | Có thể giữ trên web nếu không có màn hình tương ứng trong app. |
| `fieldnotes://note/N-101` | Custom scheme dành cho luồng tích hợp có kiểm soát. | Parse theo hợp đồng riêng; không cho scheme chứng minh quyền sở hữu domain. |

Ở app production, thay `notes.example.org` và các ID mẫu bằng **domain/ID thực do dự án quản lý**. Domain ví dụ không được coi là máy chủ đã triển khai.

### 3.2. Quy ước cho URL bền vững

- **Dùng HTTPS** cho các link công khai; ưu tiên một domain canonical và redirect web phù hợp khi cần.
- **Dùng ID ổn định** của tài liệu, không dùng vị trí hàng trong list, index path hoặc đường dẫn phụ thuộc cấu trúc UI hiện tại.
- **Công bố phiên bản hoặc alias đường dẫn có chủ đích:** khi đổi route, giữ redirect/fallback cho link cũ theo chính sách sản phẩm.
- **Không đưa credential vào URL**: access token, refresh token, mật khẩu, khóa API hoặc nội dung nhạy cảm không nên nằm trong đường dẫn/query.
- **Không lấy quyền từ URL**: tham số `isAdmin=true`, `userId=...` hoặc `role=...` không có giá trị ủy quyền.
- **Query chỉ là tham số giao diện** khi thích hợp, ví dụ `view=activity`; chỉ cho phép giá trị đã biết.
- **Không phản chiếu URL bất kỳ thành redirect:** tránh cho tham số `next` tự điều hướng đến website hoặc scheme tùy ý.
- **Phân biệt route và hành động ghi dữ liệu:** mở ghi chú là hành động đọc, không thể tự xóa, thanh toán hay chấp nhận lời mời chỉ vì một link được nhấn.

Một **link mở màn hình** nên là thao tác idempotent ở mức điều hướng: nhận cùng URL hai lần không vô ý tạo hai giao dịch, hai bản ghi hoặc hai màn hình trùng vô hạn.

### 3.3. Bản đồ route không phụ thuộc UIKit hay Android Views

Có thể mô tả route dưới dạng domain object:

~~~text
LinkDestination =
  NoteDetails(noteId, optionalTab)
  ProjectDetails(projectId)
  HelpArticle(articleId)
  Unsupported
~~~

Router chuyển URL thành một trong các **đích đã cho phép**. Sau đó **navigation coordinator** quyết định mở màn hình hiện có, push một destination, thay back stack hoặc đưa người dùng đến luồng đăng nhập. Như vậy, code parse URL không cần biết `NavController`, `UINavigationController` hoặc `NavigationStack`.

## 4. Luồng thực tế: URL không phải là lệnh mở màn hình ngay lập tức

Một đường link có thể được nhận khi app chưa đăng nhập, vừa được tạo lại sau process death, chưa tải xong database hoặc đang hiển thị onboarding. Nếu router trực tiếp gọi `navigate()` ngay tại callback nền tảng, nó có thể chạy **trước khi navigation host sẵn sàng**.

Một thiết kế tốt gồm các giai đoạn:

1. **Receive:** Android nhận `Intent`, iOS nhận `URL`/user activity theo app/scene lifecycle.
2. **Normalize:** kiểm tra scheme, hostname, path, encoding, query và các ngưỡng kích thước.
3. **Match:** ánh xạ đến route type được cho phép; URL lạ có fallback rõ.
4. **Gate:** kiểm tra app đang khởi tạo, onboarding, đăng nhập, tenant và quyền truy cập.
5. **Resolve:** lấy bản ghi từ repository/cache/backend, phân biệt offline, không tồn tại và không có quyền.
6. **Navigate:** điều hướng trên **đúng owner/màn hình/scene**, tránh duplicate.
7. **Acknowledge:** đánh dấu pending route đã xử lý thành công hoặc đã được giải quyết; không lặp khi UI khôi phục.

~~~mermaid
flowchart TD
    R[Nhận URL] --> V{URL hợp lệ và đã biết?}
    V -->|Không| X[Fallback an toàn / website / lỗi]
    V -->|Có| P[Pending destination theo ID]
    P --> Ready{App và navigation host sẵn sàng?}
    Ready -->|Chưa| Wait[Giữ pending route]
    Wait --> Ready
    Ready -->|Rồi| Login{Đã xác thực?}
    Login -->|Chưa| SignIn[Đăng nhập, lưu pending route tối thiểu]
    SignIn --> Login
    Login -->|Rồi| Access{Có quyền với tài nguyên?}
    Access -->|Không| Deny[403 / yêu cầu quyền / lời giải thích]
    Access -->|Có| Data{Lấy dữ liệu thành công?}
    Data -->|Có| Nav[Điều hướng tới đích]
    Data -->|Offline| Offline[Cache hợp lệ hoặc trạng thái chưa tải được]
    Data -->|Không có| Missing[404 / đã xóa]
~~~

Sơ đồ là **trạng thái logic**, không khuyên dùng một vòng lặp chờ bận trên main thread. Trong code thật, dùng state/event bất đồng bộ, callback khi dependency sẵn sàng hoặc coroutine được điều phối theo lifecycle.

### 4.1. Một số trạng thái routing cần phân biệt

| Trạng thái | Ví dụ | Hành vi UI |
|---|---|---|
| `Pending` | Link đến N-101 khi Splash/onboarding chưa xong. | Chờ trong hàng đợi nhỏ theo policy, không push màn hình trắng. |
| `RequiresSignIn` | Chưa có phiên đăng nhập. | Đi qua login rồi tiếp tục URL **đã được parse/validate**. |
| `Loading` | Đang lấy ghi chú. | Progress/cancellation và thông báo nếu trễ. |
| `Ready` | Có dữ liệu và quyền. | Điều hướng đúng destination. |
| `NotFound` | ID không tồn tại hoặc đã xóa. | Màn hình lỗi có đường quay lại an toàn. |
| `Forbidden` | Server từ chối quyền. | Không tiết lộ nội dung/metadata nhạy cảm, không bypass bằng cache không được ủy quyền. |
| `OfflineAvailable` | Có bản ghi local thuộc tài khoản hiện hành. | Hiển thị trạng thái offline hợp lệ; không giả định đã đồng bộ. |
| `OfflineUnavailable` | Không có bản sao local và không gọi mạng được. | Báo chưa tải được, tùy chọn thử lại. |
| `Rejected` | URL sai/host lạ/query nguy hiểm. | Từ chối, không thực thi side effect. |

**Không lưu URL đầy đủ không giới hạn vào `SavedStateHandle` hoặc UserDefaults**, nhất là khi có token/PII. Nếu cần khôi phục pending route sau tạo lại UI, chỉ lưu **đích đã xác thực cú pháp và dữ liệu tối thiểu** theo chính sách, không sao chép URL gốc bừa bãi.

## 5. Android: ba lớp cần có cho App Links

Một App Link HTTPS thực sự được Android xác minh đòi hỏi sự phối hợp **trong APK**, **trên website** và **trong runtime navigation**:

| Lớp | Trách nhiệm | Nếu thiếu |
|---|---|---|
| **AndroidManifest.xml** | Khai báo Activity có thể xử lý `ACTION_VIEW` với scheme/host/path phù hợp và `autoVerify`. | Android không biết route của app hoặc không thử xác minh như mong muốn. |
| **`assetlinks.json` trên website** | Domain công khai quan hệ với package name và chứng thư ký. | Domain có thể không được xác minh; HTTP(S) URL mở trình duyệt/chooser. |
| **Route handler trong app** | Parse Intent, xác thực, kiểm tra quyền, khôi phục state và điều hướng. | App mở rồi đứng ở home, sai màn hình hoặc tạo lỗ hổng truy cập. |

Tài liệu gốc: [Android Developers — About App Links](https://developer.android.com/training/app-links/about), [Add Intent filters](https://developer.android.com/training/app-links/add-applinks).

### 5.1. AndroidManifest.xml: một Activity nhận link

Ví dụ ứng dụng `com.example.fieldnotes` sử dụng `MainActivity` làm một cửa vào duy nhất:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />

        <data android:scheme="http" />
        <data android:scheme="https" />
        <data android:host="notes.example.org" />
        <data android:pathPrefix="/notes/" />
    </intent-filter>

</activity>
~~~

Đoạn trên là **phần bên trong AndroidManifest.xml**, chưa phải manifest đầy đủ. Ví dụ khai báo cả `http` và `https` theo hướng dẫn App Links; URL nên được phát hành/chia sẻ ở dạng HTTPS, còn việc xử lý link HTTP phải được định nghĩa an toàn (ví dụ chỉ rút ID, mọi API request vẫn dùng HTTPS, hoặc đưa người dùng đến HTTPS canonical).

Chú ý:

- `android:exported="true"` cho phép thành phần nhận intent từ bên ngoài; vì vậy **mọi input phải được kiểm tra**.
- `VIEW`, `DEFAULT` và `BROWSABLE` là các khai báo quan trọng cho URL đến từ môi trường bên ngoài.
- `autoVerify="true"` **yêu cầu hệ thống thử xác minh**, không phải bằng chứng đã xác minh thành công.
- `pathPrefix="/notes/"` giới hạn pattern trong manifest; nếu còn route `/projects/`, cần khai báo đúng phạm vi hỗ trợ ở filter tương ứng.
- Các `<data>` trong **cùng một intent filter** có thể hợp nhất thuộc tính tạo nhiều tổ hợp match; nếu cần host/path khác nhau, tách filter để tránh match không chủ ý.
- Nếu **nhiều Activity** cùng khai báo nhận một App Link, kết quả chọn Activity có thể khó dự đoán; nên chọn một entry point và chuyển cho router.

**Đặc biệt với Android 15+:** tài liệu Android mô tả **Dynamic App Links** cho phép tinh chỉnh path/query/fragment qua khai báo ở `assetlinks.json` trên các thiết bị hỗ trợ. Quy tắc server **không thể mở rộng vượt phạm vi intent filter trong manifest**; Android 14 trở xuống không áp dụng đầy đủ dynamic rules. Vì thế, **trước khi nới rộng manifest để phục vụ dynamic rules phải thiết kế backward compatibility** và kiểm thử Android cũ để tránh app chiếm cả những path web không mong muốn. <https://developer.android.com/training/app-links/add-applinks>

### 5.2. Custom URL scheme trên Android

Nếu cần tích hợp cũ:

~~~xml
<intent-filter>
    <action android:name="android.intent.action.VIEW" />
    <category android:name="android.intent.category.DEFAULT" />
    <category android:name="android.intent.category.BROWSABLE" />
    <data
        android:scheme="fieldnotes"
        android:host="note" />
</intent-filter>
~~~

Ví dụ tương ứng `fieldnotes://note/N-101`. Vì **scheme tùy biến có thể bị app khác đăng ký trùng**, không xem tên scheme là bằng chứng người gửi đáng tin, cũng không chuyển credential trong URL này. Nếu một SDK bắt buộc dùng scheme, đánh giá threat model, callback verification và luồng fallback riêng.

## 6. Android: xác minh domain bằng Digital Asset Links

Máy chủ có domain `notes.example.org` phải cung cấp tài liệu JSON qua địa chỉ công khai:

~~~text
https://notes.example.org/.well-known/assetlinks.json
~~~

Một khai báo cơ bản:

~~~json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldnotes",
      "sha256_cert_fingerprints": [
        "<THAY_BANG_DAU_VAN_TAY_SHA256_CHUNG_THU_KY_THUC_TE>"
      ]
    }
  }
]
~~~

**Dòng placeholder không phải fingerprint hợp lệ để triển khai.** Trong môi trường thực, thay bằng **SHA-256 certificate fingerprint** đúng định dạng gồm các byte hex ngăn bởi dấu hai chấm, lấy từ chứng thư **thực sự ký app mà người dùng cài đặt**.

### 6.1. Vì sao chữ ký thường gây lỗi?

Nếu ứng dụng được phát hành qua **Google Play App Signing**, chứng thư **app signing key** phân phối cho người dùng có thể khác chứng thư `upload key` bạn dùng khi tải bản phát hành lên Play. Tệp `assetlinks.json` phải chứa fingerprint của chứng thư ký đúng với **bản app trên thiết bị**. Debug build, bản QA ký riêng và bản release có thể cần fingerprint khác nhau; chỉ công bố những fingerprint bạn chủ ý tin cậy trên domain tương ứng.

**Không chia sẻ private signing key lên website.** Digital Asset Links chỉ cần **fingerprint của chứng thư công khai** và package identity. Private key phải được bảo vệ theo quy trình ký/phát hành, không nhúng trong JSON.

### 6.2. Quy tắc máy chủ

- Tệp phải được truy cập công khai qua **HTTPS hợp lệ**, đường dẫn chính xác `/.well-known/assetlinks.json`.
- Không đặt tệp sau đăng nhập, CAPTCHA hoặc cơ chế chặn bot/địa lý khiến trình xác minh Android không tải được.
- Tránh redirect ở endpoint association; đảm bảo response/JSON đúng và host khớp Manifest.
- `notes.example.org` và `www.notes.example.org` là **hai host khác nhau**; cần liên kết và kiểm tra host thực sự dùng.
- Nếu app đổi package name hoặc signing certificate, cần quy trình cập nhật association và kiểm thử vòng đời phát hành/rotation.
- App và website có thể cùng dùng nhiều host, nhưng không nên đưa host không cần thiết vào một filter khiến verification của bản Android cũ thất bại.

### 6.3. Xác minh thành công chưa chắc là đã mở đúng route

Android có thể báo domain `verified` trong khi app vẫn không mở đúng `/notes/N-101` vì:

- Manifest path không match.
- Hệ thống/browsers/user settings không chuyển URL vào app như kỳ vọng.
- Router parse sai ID hoặc không chờ navigation graph sẵn sàng.
- App đang đăng nhập tài khoản không có quyền.
- URL đến bằng `onNewIntent` nhưng app chỉ xử lý `onCreate`.

Do đó **test domain verification** và **test in-app routing** là **hai phép thử khác nhau**.

## 7. Android: nhận URL ở cold start và khi Activity đang chạy

### 7.1. Hai cửa vào cần được xử lý

Trên Android Views hoặc Jetpack Compose, Activity có thể được khởi tạo khi URL đến (**cold start**) hoặc nhận Intent mới khi đang tồn tại theo launch mode và task state (**warm/hot handling**). Với một cấu hình cho phép nhận Intent mới, cần xử lý cả `onCreate` và `onNewIntent`; không giả định mọi link luôn đi qua cùng một callback.

Ví dụ Kotlin tối giản (các import/class liên quan do dự án cung cấp):

~~~kotlin
class MainActivity : ComponentActivity() {
    private val router: IncomingLinkRouter by lazy {
        (application as NotesApplication).incomingLinkRouter
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Dựng navigation host/state holder của app trước hoặc
        // giữ link ở hàng đợi cho đến khi host sẵn sàng.
        intent?.data?.let(router::receive)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent) // Chỉ khi code khác cần Activity.intent mới nhất.
        intent.data?.let(router::receive)
    }
}
~~~

**Không giả định `onNewIntent` luôn được gọi:** kết quả phụ thuộc launch mode, task/Activity state và cách app thiết lập điều hướng. Nếu dùng Navigation Component, hãy kiểm tra cơ chế deep-link chính thức của graph và thời điểm `NavController.handleDeepLink` khi cần, tránh hai router cùng xử lý một Intent gây double navigation.

**Lưu ý về khôi phục:** nếu Activity được hệ thống tạo lại với `savedInstanceState`, đọc lại `intent.data` có thể mở lại cùng URL dù navigation state đã được khôi phục. Cần cơ chế **pending/consumed event** hoặc chính sách khôi phục theo route identity, không suy ra cứ `onCreate` chạy là phải push một destination mới.

### 7.2. Parser URL chỉ nhận những route được cho phép

~~~kotlin
sealed interface LinkDestination {
    data class Note(val id: String) : LinkDestination
    data class Project(val id: String) : LinkDestination
}

object LinkParser {
    private val validId = Regex("[A-Za-z0-9_-]{1,64}")
    private const val allowedHost = "notes.example.org"

    fun parse(uri: Uri): LinkDestination? {
        val scheme = uri.scheme?.lowercase()
        val host = uri.host?.lowercase()
        if (scheme !in setOf("https", "http")) return null
        if (host != allowedHost || uri.port != -1) return null

        val parts = uri.pathSegments
        if (parts.size != 2) return null
        val id = parts[1]
        if (!validId.matches(id)) return null

        return when (parts[0]) {
            "notes" -> LinkDestination.Note(id)
            "projects" -> LinkDestination.Project(id)
            else -> null
        }
    }
}
~~~

Parser chỉ minh họa kiểm tra **scheme + host + path + định dạng ID**. Nó chấp nhận URL HTTP từ filter để rút ID nhưng **mọi request dữ liệu phải dùng HTTPS và auth riêng**. Nếu sản phẩm muốn từ chối hoàn toàn link HTTP, cần cấu hình và fallback có chủ đích trên cả hệ thống, không để người dùng bấm URL rồi app mở ra màn hình trống.

Trong production, còn cần kiểm tra và áp dụng chính sách cho query, fragment, path encoding, độ dài URL, ký tự Unicode/normalization, port, và không ghi log toàn bộ URL. **Không tự decode nhiều lần**: chuỗi percent-encoded có thể tạo đường dẫn bất ngờ nếu một lớp parse giải mã rồi lớp khác tiếp tục giải mã. Dùng parser URI chuẩn và một quy tắc canonicalization thống nhất.

### 7.3. Không điều hướng trực tiếp từ lớp parse

`LinkParser.parse` chỉ trả về đích đã nhận diện. `IncomingLinkRouter.receive` có thể:

1. Chuẩn hóa URL rồi parse.
2. So pending route đã có để tránh nhận trùng cùng một event trong quá trình khôi phục.
3. Chờ app khởi tạo xong user session và navigation host.
4. Kiểm tra quyền truy cập với backend/repository.
5. Chọn back stack phù hợp, đưa route đến NavController hoặc state holder màn hình.

Router không nên giữ reference Activity/Fragment cũ lâu hơn vòng đời của chúng. Có thể đặt pending state trong một ViewModel/coordinator có owner rõ; nếu yêu cầu bền vững qua process death, lưu dạng tối thiểu và có validation/TTL.

## 8. Android: back stack, Navigation Component và trạng thái

Một link đến ghi chú N-101 không chỉ cần mở `NoteDetail`; app còn phải quyết định người dùng sẽ về đâu khi nhấn **Back**.

### 8.1. Ba tình huống điều hướng

| Tình huống | Một chính sách UX hợp lý | Điều cần kiểm tra |
|---|---|---|
| App chưa chạy, link mở ghi chú. | Tạo một task/back stack cho phép Back trở về danh sách hoặc rời app theo thiết kế. | Không tạo hai `MainActivity` hoặc hai `NoteDetail` không cần thiết. |
| App đang ở danh sách ghi chú. | Điều hướng đến chi tiết, giữ trạng thái danh sách theo nhu cầu. | Back trở lại bộ lọc/vị trí cuộn hiện có. |
| App đã ở chi tiết N-101, nhận lại cùng URL. | Tái sử dụng destination hoặc làm mới nội dung, không push bản trùng. | Không có “Back → N-101 → N-101” bất ngờ. |

**Không tồn tại một quy tắc back stack duy nhất cho mọi sản phẩm.** Với link từ bên ngoài app, người dùng có thể kỳ vọng Back quay lại **ứng dụng nguồn**, không nhất thiết vào màn hình home của app hiện tại. Android Navigation có các cách xây back stack từ deep link; hãy quyết định và test theo trải nghiệm đã chọn.

### 8.2. Navigation Component

Nếu ứng dụng dùng **Navigation Component**, có thể định nghĩa deep link trên destination và để NavController parse route phù hợp:

~~~xml
<fragment
    android:id="@+id/noteDetailFragment"
    android:name="com.example.fieldnotes.NoteDetailFragment">
    <argument
        android:name="noteId"
        app:argType="string" />
    <deepLink
        app:uri="https://notes.example.org/notes/{noteId}" />
</fragment>
~~~

Ví dụ là **một phần navigation graph**, dùng namespace `app` do XML project khai báo; cần host Activity/NavHostFragment và graph đầy đủ. Navigation có thể tích hợp deep link từ manifest theo hướng dẫn tương ứng, nhưng vẫn cần kiểm tra **domain association, auth và quyền** của tài liệu.

Nếu dùng route matcher thủ công ở `MainActivity`, đừng đồng thời để một handler khác của Navigation tự động xử lý cùng URL rồi lại gọi `navigate()` lần nữa. Chọn **một nơi điều phối** và kiểm tra cold/warm start.

### 8.3. Navigation Compose

Với Compose, có thể đặt destination trong NavHost và định nghĩa deep link theo API Navigation đang dùng. Ví dụ mang tính định hướng với mô hình route truyền thống:

~~~kotlin
composable(
    route = "notes/{noteId}",
    arguments = listOf(
        navArgument("noteId") { type = NavType.StringType }
    ),
    deepLinks = listOf(
        navDeepLink {
            uriPattern = "https://notes.example.org/notes/{noteId}"
        }
    )
) { entry ->
    val noteId = entry.arguments?.getString("noteId").orEmpty()
    NoteRoute(noteId = noteId)
}
~~~

Đoạn code chỉ minh họa API graph theo phiên bản Navigation phù hợp, **không phải NavHost hoàn chỉnh**. Dữ liệu được chuyển qua route chủ yếu là **ID**, không truyền object Room lớn hoặc token. `NoteRoute`/ViewModel có trách nhiệm kiểm tra ID, account, permission và tải dữ liệu.

### 8.4. SavedStateHandle và deep link

Một `SavedStateHandle` có thể giữ route ID hoặc trạng thái màn hình nhỏ để hỗ trợ tái tạo ViewModel trong những trường hợp Android cho phép saved state. Không dùng nó làm cơ sở dữ liệu hoặc hàng đợi công việc lâu dài. Sau process recreation, app phải đọc lại tài liệu từ repository, kiểm tra quyền và xử lý ID đã bị xóa.

Đối với một route đến từ URL công khai, **không coi việc ID đã nằm trong SavedStateHandle là bằng chứng người dùng vẫn có quyền**; quyền có thể bị thu hồi hoặc tài khoản có thể thay đổi trong thời gian app không chạy.

## 9. Android 15+: Dynamic App Links và tương thích ngược

Khi sản phẩm phát triển, nhóm muốn thêm route mới mà không phải xuất bản phiên bản app chỉ để thay một số quy tắc match path. Android 15 (API 35) trở lên hỗ trợ **Dynamic App Links** trong điều kiện nền tảng/dịch vụ tương thích, cho phép khai báo thêm quy tắc URL động trong `assetlinks.json` và kết hợp với quy tắc tĩnh trong Manifest.

### 9.1. Hai lớp phạm vi

~~~text
Manifest scope: domain + scheme + static/path rules
           ∩
Server-side dynamic rules: các matchers của assetlinks.json
           ↓
URLs hệ thống có thể chuyển tới app
~~~

**Dynamic rules chỉ có thể tinh chỉnh trong phạm vi Manifest, không thể mở rộng ra ngoài phạm vi tĩnh**. Nếu Manifest chỉ khai báo `/notes/` mà server muốn thêm `/projects/` nằm ngoài, quy tắc động không thể tự bổ sung phạm vi cho app.

Tuy nhiên, nếu Manifest quá rộng (chỉ host, không hạn chế path), các thiết bị **Android 14 trở xuống** không áp dụng đầy đủ các quy tắc động của Android 15, nên có nguy cơ app nhận nhiều đường dẫn web hơn dự định. Tài liệu Android có hướng dẫn backward compatibility và dùng `<uri-relative-filter-group>` cho cấu hình mới; cần lập kế hoạch theo **minSdk, targetSdk, thị phần OS và fallback**.

### 9.2. Không dùng dynamic rules thay authorization

Ngay cả khi hệ thống chỉ chuyển URL `/notes/*` đã được cấu hình ở server, người dùng vẫn có thể **tự tạo Intent** hoặc sử dụng link đến tài liệu không có quyền. Parser và backend phải tiếp tục validation/authorization; các quy tắc matching chỉ điều khiển **định tuyến**, không phải chứng chỉ truy cập dữ liệu.

Khi quy tắc động mới không hoạt động, kiểm tra:

1. Domain có `assetlinks.json` đúng và được hệ thống tải lại không?
2. Manifest có đủ phạm vi cho path mới không?
3. Thiết bị có thuộc phiên bản/hệ thống hỗ trợ Dynamic App Links không?
4. Bản Android cũ có đang capture path web ngoài dự định không?
5. Người dùng có tùy chỉnh open-by-default làm thay đổi hành vi không?

Tài liệu Android: [About App Links](https://developer.android.com/training/app-links/about), [Add Intent filters and backward compatibility](https://developer.android.com/training/app-links/add-applinks), [Configure Digital Asset Links](https://developer.android.com/training/app-links/configure-assetlinks).

## 10. iOS: Universal Links gồm website, entitlement và handler

Đối với iOS/iPadOS, liên kết `https://notes.example.org/notes/N-101` có thể trở thành **Universal Link** khi website và ứng dụng được liên kết đúng bằng **Associated Domains**.

Ba phần cần phối hợp:

| Lớp | Trách nhiệm | Điều không được nhầm |
|---|---|---|
| **Website (AASA)** | Công bố app identifier và đường dẫn được mở bằng app. | Không phải một trang HTML hoặc file có đuôi `.json` bất kỳ. |
| **App signing entitlement** | Công bố những domain mà app muốn được liên kết, ví dụ `applinks:notes.example.org`. | Chỉ thêm entitlement không tự biến tất cả URL thành Universal Link. |
| **SwiftUI/UIKit link handler** | Nhận URL hoặc `NSUserActivity`, validate, kiểm tra quyền và route đến màn hình. | Không mặc định Universal Link luôn đến AppDelegate khi app dùng scenes. |

### 10.1. Tệp apple-app-site-association (AASA)

Website công khai tệp **không có đuôi mở rộng**:

~~~text
https://notes.example.org/.well-known/apple-app-site-association
~~~

Apple cũng mô tả phương án đặt tại root domain theo các điều kiện tương ứng; cấu hình ở `.well-known` thường rõ ràng và dễ quản lý. AASA phải là JSON hợp lệ, được phục vụ đúng qua HTTPS, không yêu cầu đăng nhập hoặc redirect bất ngờ.

Ví dụ:

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": [
          "ABCDE12345.com.example.fieldnotes"
        ],
        "components": [
          { "/": "/notes/*" },
          { "/": "/projects/*" }
        ]
      }
    ]
  }
}
~~~

`ABCDE12345` là **Application Identifier Prefix/Team ID ví dụ**, `com.example.fieldnotes` là bundle identifier ví dụ. Để triển khai, **phải thay bằng định danh app thực thuộc đội phát hành**. `components` quyết định những path áp dụng; tệp này không cấp quyền đọc ghi chú trên server.

Một AASA có thể dùng `appID`, `appIDs`, `components` hoặc cú pháp legacy `paths` theo hợp đồng Apple. **Đừng trộn ngẫu nhiên ví dụ từ tài liệu quá cũ với định dạng mới** mà không kiểm tra parser và OS đang hỗ trợ. Nếu cần loại trừ route, tài liệu Apple cho phép các component rule `exclude`, song vẫn phải có validation trong app.

Tài liệu: [Apple — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains), [Apple — applinks](https://developer.apple.com/documentation/bundleresources/applinks).

### 10.2. Entitlement trong Xcode

Trong Xcode, bật capability **Associated Domains** cho target có ký phù hợp và thêm:

~~~text
applinks:notes.example.org
~~~

Trong thực tế, project cần provisioning profile/signing và entitlement được cấp đúng. Mỗi host chính được dùng như `www.notes.example.org` hoặc `support.notes.example.org` cần được xem như một domain riêng khi cấu hình associated domains và AASA, theo yêu cầu Apple.

**Đừng gắn protocol `https://` hoặc đường dẫn `/notes/*` vào entitlement**. Entitlement là một khai báo dịch vụ + hostname; pattern URL nằm ở AASA/router. Nếu thêm environment staging, cân nhắc domain riêng, bundle identifier riêng và quy trình kiểm thử phù hợp để không khiến app production tự mở link staging.

### 10.3. Tính bất đồng bộ và cache của hệ điều hành

iOS kiểm tra association theo cơ chế hệ thống khi ứng dụng được cài/cập nhật hoặc trong các tình huống thích hợp. Vì vậy:

- Vừa đổi AASA trên server **không có nghĩa mọi thiết bị lập tức thấy rule mới**.
- Máy chủ/CDN, cache, chứng thư HTTPS và khả năng truy cập AASA có thể ảnh hưởng verification.
- Trình duyệt, nguồn link và lựa chọn người dùng có thể làm URL mở web thay vì app ngay cả khi association đã đúng.
- Thử nghiệm nên bao gồm gỡ/cài lại app hoặc quy trình làm mới association theo hướng dẫn debug trên phiên bản iOS đang dùng, không chỉ refresh Safari.

Apple có hướng dẫn [TN3155: Debugging Universal Links](https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links), nên dùng khi cần phân biệt lỗi **server/AASA/entitlement** với lỗi **router trong app**.

## 11. iOS: nhận Universal Link trong SwiftUI

Trong SwiftUI App lifecycle, modifier **`onOpenURL`** cung cấp `URL` cho scene/view đang xử lý, bao gồm Universal Link và custom URL theo hợp đồng Apple.

### 11.1. Một parser Swift không gắn trực tiếp với navigation

~~~swift
import Foundation

enum LinkDestination: Hashable {
    case note(id: String)
    case project(id: String)
}

enum LinkParser {
    static func parse(_ url: URL) -> LinkDestination? {
        guard let parts = URLComponents(
            url: url,
            resolvingAgainstBaseURL: false
        ) else { return nil }

        guard parts.scheme?.lowercased() == "https",
              parts.host?.lowercased() == "notes.example.org",
              parts.port == nil,
              parts.user == nil,
              parts.password == nil
        else { return nil }

        let segments = parts.path.split(
            separator: "/",
            omittingEmptySubsequences: true
        )
        guard segments.count == 2 else { return nil }

        let id = String(segments[1])
        let pattern = "^[A-Za-z0-9_-]{1,64}$"
        guard id.range(
            of: pattern,
            options: .regularExpression
        ) != nil else { return nil }

        switch segments[0] {
        case "notes": return .note(id: id)
        case "projects": return .project(id: id)
        default: return nil
        }
    }
}
~~~

Parser trên chỉ cho phép **HTTPS đúng host**, không nhận custom scheme hay HTTP vì đó là chính sách minh họa của iOS. Với nhiều loại link, tạo parser/hợp đồng riêng; đừng cố dùng một regex xử lý toàn bộ URL. Trong production, còn cần định nghĩa query/fragment allowlist, giới hạn input, percent encoding và normalization, cũng như loại bỏ redirect URL không đáng tin.

### 11.2. Giữ pending route ở đúng scene

~~~swift
import SwiftUI

struct NotesSceneRoot: View {
    @State private var pending: LinkDestination?

    var body: some View {
        NavigationStack {
            VStack(spacing: 12) {
                Text("Sổ tay công việc")
                if let pending {
                    Text("Đang xử lý liên kết: \(String(describing: pending))")
                }
            }
        }
        .onOpenURL { url in
            pending = LinkParser.parse(url)
            // Production: chuyển pending tới auth/route coordinator
            // theo scene, tải dữ liệu và chỉ navigation khi sẵn sàng.
        }
    }
}

@main
struct FieldNotesApp: App {
    var body: some Scene {
        WindowGroup {
            NotesSceneRoot()
        }
    }
}
~~~

Đây là **khung minh họa nhận URL**, chưa bao gồm mở ghi chú thật, navigation destination, đăng nhập, authorization hay repository. `@State` bên trong root của từng `WindowGroup` tạo một trạng thái **theo cửa sổ**, thay vì một `globalPendingURL` làm hai cửa sổ iPad điều hướng theo nhau.

**Không hiển thị nguyên URL nhạy cảm lên UI/log như ví dụ debug ở môi trường production.** Ví dụ trên in enum đã parse để làm rõ flow, không hiển thị query gốc.

### 11.3. Một link có thể được giao cho scene nào?

SwiftUI quyết định scene nào nhận URL dựa trên cấu trúc ứng dụng, các scene đang hoạt động và những khai báo phù hợp. Khi sản phẩm hỗ trợ nhiều cửa sổ trên iPad, router cần quyết định **dùng cửa sổ đang mở hay mở một cửa sổ mới** và không mặc định mọi link đều chỉ về scene đầu tiên.

Với tài liệu có định danh, có thể có quy tắc: “nếu cửa sổ của ghi chú N-101 đã mở, kích hoạt cửa sổ đó; nếu không, dùng cửa sổ hiện tại hoặc tạo scene mới khi OS hỗ trợ”. Cơ chế `openWindow`/scene targeting phụ thuộc API/availability và thiết kế app; không dùng một singleton `selectedNoteId` để triển khai đa cửa sổ.

### 11.4. Khác biệt giữa Universal Link và Handoff activity

Apple phân biệt **URL mở nội dung web** với những hoạt động tiếp tục công việc (`NSUserActivity`) khác. Trong SwiftUI, `onOpenURL` dành cho URL được app nhận, bao gồm Universal Links; `onContinueUserActivity` được dùng cho các activity kiểu khác như Handoff khi thích hợp. Đừng mặc định tất cả Universal Links sẽ đi vào `onContinueUserActivity` trong một app SwiftUI.

Tài liệu: [onOpenURL — Apple](https://developer.apple.com/documentation/swiftui/view/onopenurl%28perform%3A%29), [onContinueUserActivity — Apple](https://developer.apple.com/documentation/swiftui/view/oncontinueuseractivity%28_%3Aperform%3A%29).

## 12. iOS: UIKit SceneDelegate, AppDelegate và trạng thái khởi động

Trong ứng dụng UIKit dùng scene lifecycle, một Universal Link có thể được chuyển tới **scene đang kết nối** qua `NSUserActivity` hoặc được đưa đến khi một scene mới bắt đầu kết nối. Cần xem cả **kịch bản cold start và warm start**.

### 12.1. Nhận link khi scene vừa kết nối

~~~swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private let router = NotesSceneRouter()

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        guard let windowScene = scene as? UIWindowScene else {
            return
        }

        let newWindow = UIWindow(windowScene: windowScene)
        newWindow.rootViewController =
            UINavigationController(
                rootViewController: NotesHomeViewController()
            )
        window = newWindow
        newWindow.makeKeyAndVisible()

        // Khi cold start, URL có thể nằm trong connection options.
        for activity in connectionOptions.userActivities {
            accept(activity: activity)
        }
        for context in connectionOptions.urlContexts {
            router.receive(url: context.url)
        }
    }

    func scene(
        _ scene: UIScene,
        continue userActivity: NSUserActivity
    ) {
        accept(activity: userActivity)
    }

    func scene(
        _ scene: UIScene,
        openURLContexts contexts: Set<UIOpenURLContext>
    ) {
        for context in contexts {
            router.receive(url: context.url)
        }
    }

    private func accept(activity: NSUserActivity) {
        guard activity.activityType ==
                NSUserActivityTypeBrowsingWeb,
              let url = activity.webpageURL else {
            return
        }
        router.receive(url: url)
    }
}
~~~

`NotesSceneRouter` và `NotesHomeViewController` là **lớp do dự án định nghĩa**, chưa được khai báo trong đoạn mẫu; code chỉ thể hiện nơi nhận input theo lifecycle. Router cần xử lý việc điều hướng **sau khi root UI và dependency đã sẵn sàng**, có thể bằng một pending state. Nếu cold start cung cấp nhiều loại input, thiết kế **thứ tự ưu tiên và deduplication** thay vì gọi lặp tất cả callback.

Trong UIKit với scene lifecycle, **không chỉ cài `application(_:continue:restorationHandler:)` ở AppDelegate** rồi coi rằng mọi URL đến app đều được xử lý. Tùy cách cấu hình scene và phiên bản OS, sự kiện liên quan UI có thể tới SceneDelegate hoặc connection options.

### 12.2. Custom scheme trên iOS

Đăng ký custom scheme thường thông qua **URL Types / CFBundleURLTypes** của app trong Info.plist, ví dụ scheme `fieldnotes`. Khi dùng scenes, URL scheme có thể được nhận qua `scene(_:openURLContexts:)`; SwiftUI sử dụng `onOpenURL`.

**Custom scheme không xác minh domain sở hữu**, nên ứng dụng khác có thể đăng ký trùng và người dùng có thể bị chuyển qua app không mong muốn. Nếu dùng cho OAuth callback hoặc tích hợp bên thứ ba, cần PKCE/state, xác minh request và threat model tương ứng, không tin chỉ vì tên scheme “trông đúng”.

### 12.3. Universal Link không phải hành vi giống Safari address bar

Apple nêu rõ một số trường hợp **Safari tiếp tục ở web** để tôn trọng ý định người dùng, chẳng hạn khi người dùng đang duyệt một trang và nhấn link cùng domain. Người dùng nhập/paste URL vào thanh địa chỉ cũng không phải phép thử tương đương việc chạm một hyperlink từ ứng dụng nguồn. Một số browser nhúng, SDK chat hoặc redirect chain có hành vi khác.

Do đó, để test Universal Links, dùng **một link có thể chạm từ Notes/Messages/email hoặc một nguồn web phù hợp**, đồng thời kiểm tra chính sách của browser nguồn; không kết luận cấu hình sai chỉ vì “paste URL vào Safari không nhảy sang app”.

Nguồn: [Apple — Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content), [TN3155](https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links).

## 13. Deep link là một bề mặt tấn công: kiểm tra từ bên ngoài vào

Bất cứ người nào có thể gửi một URL đến ứng dụng nếu họ biết route công khai. Vì thế, **một deep link là đầu vào có thể bị kiểm soát bởi người khác**, không phải lời gọi nội bộ đáng tin. Cần có ít nhất ba lớp bảo vệ: **URL parser**, **trạng thái ứng dụng/authorization** và **backend**.

### 13.1. Threat model thực tế

| Kiểu đầu vào/tấn công | Kịch bản | Biện pháp |
|---|---|---|
| **Host giả mạo hoặc look-alike** | `https://notes.example.org.evil.test/notes/N-101`. | So sánh hostname đã chuẩn hóa bằng **exact match**, không dùng `contains("notes.example.org")`. |
| **Scheme sai** | `javascript:...`, `file:...` hoặc `content:...` được truyền như web URL. | Chỉ nhận scheme đúng allowlist; không chuyển URL tùy ý vào WebView/browser. |
| **Đường dẫn giải mã nhiều lần** | Đường dẫn percent-encoded gây sai route, dấu slash hoặc ký tự điều khiển sau decoding. | Dùng parser chuẩn, một quy tắc decode/canonicalize, giới hạn path và không double-decode. |
| **ID không hợp lệ/rất dài** | `/notes/` kèm hàng nghìn ký tự hoặc ký tự ngoài hợp đồng. | Giới hạn độ dài, định dạng ID và số lượng query param. |
| **Tham số giả mạo quyền** | `?userId=123&isAdmin=true`. | Bỏ qua quyền trong URL, kiểm tra server bằng session hiện hành. |
| **Open redirect** | `?next=https://evil.test` hoặc custom scheme khác. | Chỉ cho phép destination nội bộ có tên/ID, hoặc allowlist host/scheme khi bắt buộc mở URL ngoài. |
| **Hành động thay đổi dữ liệu** | Link `/delete/N-101` gọi ngay lệnh xóa. | Route chỉ đến màn hình xác nhận; thao tác ghi đòi hành động rõ, auth/CSRF policy/idempotency theo loại nghiệp vụ. |
| **Token/PII lộ qua URL** | Link chứa access token, reset token, địa chỉ nhạy cảm rồi được log/analytics. | Không đặt bearer credential trong link; nếu bắt buộc có capability token một lần, giới hạn phạm vi/thời hạn và giảm lộ qua log/referrer. |
| **Custom scheme bị app khác đăng ký** | `fieldnotes://...` được xử lý bởi app ngoài dự định. | Ưu tiên verified HTTPS links, PKCE/state khi dùng callback OAuth, không gửi secret dựa vào scheme. |
| **Double handling** | Link được xử lý cả lúc cold start lẫn khi navigation host restore. | Event identity/deduplication, một router điều phối, không tự động thực thi nghiệp vụ lặp. |
| **Lỗi multi-account** | Link thuộc tài khoản A mở khi app đang dùng tài khoản B. | Kiểm tra account, tenant, quyền và tránh dữ liệu cache của tài khoản khác. |
| **Untrusted WebView navigation** | Router tải URL ngoài allowlist trong `WKWebView`/`WebView` có JS bridge. | Kiểm tra domain, path, scheme, chính sách WebView và nguồn dữ liệu; không chuyển raw URL tới bridge đặc quyền. |

**Xác minh App Links/Universal Links làm giảm nguy cơ app khác chiếm URL web của domain**, nhưng **không thay thế kiểm tra input và quyền**. Người dùng có thể khởi tạo một Intent/URL do chính họ tạo; app vẫn phải an toàn.

### 13.2. Đừng kiểm tra hostname bằng phép chứa chuỗi

Sai:

~~~kotlin
if (uri.toString().contains("notes.example.org")) {
    // Có thể chấp nhận host giả mạo hoặc query chứa chuỗi này.
}
~~~

Đúng hơn:

~~~kotlin
val trustedHost = uri.host?.lowercase() == "notes.example.org"
val trustedScheme = uri.scheme?.lowercase() == "https"
if (!trustedHost || !trustedScheme || uri.port != -1) {
    return
}
~~~

Đoạn trên là **một phần validation**, chưa đủ cho route phức tạp. Cần parse path và query theo hợp đồng, kiểm tra decoded ID, chống URL quá dài, và tránh các mánh khóe normalization. So sánh host nên dựa vào API URI chuẩn; khi app phải hỗ trợ IDN, port hoặc hostname Unicode, định nghĩa thêm canonicalization rõ ràng.

### 13.3. Điều hướng không được trực tiếp thực hiện lệnh ghi

Với đường dẫn `/projects/P-20/invitations/INV-9`, app nên mở màn hình **xem lời mời**, yêu cầu đăng nhập nếu cần và hiển thị tên nhóm cùng quyền được đề nghị. Chỉ khi người dùng **xác nhận tham gia** thì gọi use case/backend, nơi xác minh lời mời còn hiệu lực.

Nếu vì nghiệp vụ phải dùng link có mã mời một lần, hãy xem nó là **capability credential với rủi ro lộ thông tin**, không gọi nó là “ID vô hại”. Giới hạn TTL, số lần sử dụng, audience/tenant, giới hạn mục đích; giảm log, analytics, referrer và thông báo không cần thiết. Không dùng một link có mã mời như access token vĩnh viễn của tài khoản.

### 13.4. Không suy ra “mã nguồn gọi parser” là đủ an toàn

Một app có thể có parser chuẩn nhưng vẫn:

- Gọi API dữ liệu trước khi kiểm tra account hiện hành.
- Dùng cache của user cũ sau logout.
- Cho `noteId` trỏ đến file path trên thiết bị và thực hiện path traversal.
- Khởi chạy một Activity được exported không có route validation tương đương.
- Gọi WebView với URL raw sau khi parser trả `Unsupported`.

Security review cần xem **toàn bộ luồng từ external entry point đến domain/use case/backend**, không chỉ đoạn regex trong parser.

## 14. Đăng nhập, OAuth và trạng thái điều hướng chờ

### 14.1. Deep link đến nội dung riêng tư khi chưa đăng nhập

Ví dụ người dùng mở:

~~~text
https://notes.example.org/notes/N-101
~~~

App chưa có session. Một state machine hợp lý:

~~~mermaid
sequenceDiagram
    participant OS as Android / iOS
    participant Router as Link Router
    participant Auth as Auth Session
    participant API as Backend
    participant Nav as Navigation
    OS->>Router: URL /notes/N-101
    Router->>Router: Validate + parse thành Note(N-101)
    Router->>Auth: Có session hợp lệ?
    Auth-->>Router: Chưa
    Router->>Nav: Mở Sign In và giữ pending Note(N-101)
    Nav->>Auth: Đăng nhập hoàn tất
    Auth-->>Router: Session mới
    Router->>API: GET N-101 với auth, kiểm tra quyền
    API-->>Router: 200 / 403 / 404
    Router->>Nav: Detail hoặc màn hình lỗi tương ứng
~~~

Trong quy trình trên, pending route có thể được giữ trong coordinator theo session hoặc saved state nhỏ có giới hạn. Sau login, **không mặc định người dùng mới có quyền với link cũ**; phải kiểm tra lại tài nguyên bằng phiên được cấp.

### 14.2. Nếu người dùng hủy đăng nhập?

Khi login thất bại, bị hủy hoặc user logout giữa chừng:

- Không tự tải nội dung riêng tư của N-101 từ cache của phiên khác.
- Giữ hoặc xóa pending route theo một policy được công bố rõ: thường có timeout/TTL và đường quay về an toàn.
- Không lặp một màn hình login vô hạn khi auth lỗi.
- Khi người dùng đổi account, xác minh lại cả **tenant/workspace**.
- Đảm bảo route được khôi phục từ nguồn có thể tin cậy cú pháp, không lấy trực tiếp URL raw chưa validate từ Bundle/UserDefaults.

### 14.3. OAuth redirect URI là một bài toán bảo mật riêng

Nếu app dùng **OAuth 2.0 / OpenID Connect** để đăng nhập, callback URL có thể sử dụng **claimed HTTPS scheme** (App Links/Universal Links) hoặc custom scheme tùy provider và cơ chế đăng ký cho native app. Việc chọn callback phải theo yêu cầu của identity provider và chuẩn áp dụng, không tự thiết kế vì “deep link đã chạy”.

Các điểm tối thiểu:

1. Sử dụng **Authorization Code Flow với PKCE** cho ứng dụng public client khi provider hỗ trợ/khuyến nghị, không đưa client secret cố định vào APK/IPA.
2. Tạo `state` ngẫu nhiên theo phiên yêu cầu và **xác minh state ở callback**, chống request giả/mix-up.
3. Lưu `code_verifier` theo vòng đời của phiên đăng nhập và bảo vệ khỏi rò rỉ; không chuyển qua link được chia sẻ.
4. Xác minh `redirect_uri` chính xác với provider và kiểm tra scheme/host/path callback trong app.
5. Không coi việc callback chứa `code` là user đã đăng nhập; phải thực hiện trao đổi token theo protocol và kiểm tra ID token/nonce khi áp dụng.
6. Không đưa authorization code, state, token hoặc refresh token vào analytics, crash log và thông báo debug.

**Không nhầm URL dùng để mở một ghi chú với callback OAuth.** Chúng có thể đi vào cùng hệ thống nhận URL nhưng phải qua **router và chính sách bảo mật tách biệt**, tránh một route tùy ý tự điền token hoặc chuyển thẳng sang màn hình người dùng đã xác thực.

## 15. URL từ thông báo, QR code, email và web có gì khác?

Cùng một đường dẫn canonical có thể được đưa đến người dùng qua nhiều kênh. Nhưng **kênh mở link và mức độ tin cậy** không đồng nhất.

| Kênh | Đường đưa URL đến app | Rủi ro/điểm cần test |
|---|---|---|
| **Email** | Người dùng nhấn HTTPS link. | Mail client mở browser nhúng/ngoài, URL qua dịch vụ tracking, user chưa đăng nhập. |
| **Tin nhắn/chat** | Nhấn preview/link. | Một số app giữ link trong WebView hoặc qua redirect; có thể không kích hoạt verified association. |
| **QR code** | Camera/QR scanner nhận URL. | URL giả mạo, ID dài, scanner hiển thị/cho phép kiểm tra domain trước khi mở. |
| **Push notification** | App nhận payload và khi user nhấn, route đến tài liệu. | Không tự xử lý như một lần click URL công khai; payload có ID phải validate/auth, có thể bị nhận khi app cold start. |
| **Website** | HTTPS link đến nội dung cụ thể. | Safari cùng domain có thể tiếp tục ở web; app browser khác nhau. |
| **Custom scheme của SDK** | SDK/browser gửi URI đến handler. | Scheme collision, input từ app khác, callback auth cần PKCE/state. |
| **Short link / marketing link** | HTTP redirect hoặc dịch vụ attribution. | Chuỗi redirect có thể ảnh hưởng OS routing; link hết hạn, privacy/tracking, mất tham số. |

### 15.1. Notification nên mang dữ liệu tối thiểu

Ví dụ push payload có thể chứa `type=note` và `noteId=N-101`; sau khi người dùng chạm, app tạo `LinkDestination.Note` và đi qua **cùng policy auth/authorization/repository** như URL công khai. Đừng tạo một nhánh notification “đi thẳng vào nội dung” bỏ qua kiểm tra quyền chỉ vì payload đến từ dịch vụ push.

Một notification có thể đến **hai lần**, hoặc user bấm nhiều lần. Tùy nghiệp vụ, giữ một event ID hoặc policy điều hướng để tránh push cùng màn hình liên tiếp; với thao tác ghi, backend phải hỗ trợ idempotency.

### 15.2. Deferred deep linking không tự động xuất hiện

**Deferred deep linking** là mong muốn người dùng bấm link, cài app rồi vẫn mở đúng nội dung sau khi cài. Điều này **không được bảo đảm chỉ bằng việc khai báo App Links hoặc Universal Links**.

Khi chưa cài app, HTTPS link có thể mở website hoặc dẫn tới App Store/Play Store theo flow sản phẩm. Để tiếp tục nội dung sau cài đặt, cần thiết kế cơ chế hợp lệ: ví dụ người dùng đăng nhập rồi server ghi nhận một ý định mở nội dung có TTL và yêu cầu xác nhận, hoặc giải pháp attribution/deferred link được nhà cung cấp và chính sách quyền riêng tư hiện tại hỗ trợ.

**Không mặc định copy/paste token qua clipboard, fingerprint thiết bị hoặc quảng cáo là một deferred-link mechanism an toàn.** Các cách đó có giới hạn privacy, permission, tracking và độ tin cậy. Đối chiếu chính sách App Store/Google Play và SDK thực đang dùng trước khi cam kết sản phẩm.

### 15.3. Chia sẻ link là hành động khác với nhận link

Khi người dùng nhấn Chia sẻ ghi chú, ứng dụng nên tạo **HTTPS canonical URL** mà người khác có thể mở qua web:

~~~text
https://notes.example.org/notes/N-101
~~~

Link này **không tự cấp quyền đọc** cho người nhận. Nếu ghi chú riêng tư, người nhận phải có quyền tương ứng hoặc yêu cầu cấp quyền. Với chế độ “chia sẻ bằng link”, backend phải có cơ chế share permission rõ ràng và thu hồi được; không dựa vào client che một nút “Không cho xem”.

## 16. Deep link khi offline, khi đổi phiên và khi có nhiều cửa sổ

### 16.1. Trường hợp mất mạng

Người dùng mở `/notes/N-101` khi không có kết nối:

| Tình huống dữ liệu | Hành vi hợp lý |
|---|---|
| Ghi chú N-101 đã lưu cục bộ thuộc tài khoản đang đăng nhập và quyền offline còn hợp lệ theo policy. | Mở bản cục bộ, hiển thị “Ngoại tuyến / chưa được làm mới”. |
| Ghi chú chưa từng được tải xuống. | Hiển thị chưa thể tải và tùy chọn thử lại; không tạo một ghi chú trắng trùng ID. |
| Người dùng đã logout hoặc đổi tài khoản. | Không đọc cache riêng tư của tài khoản cũ; yêu cầu đăng nhập/kiểm tra lại quyền. |
| Link đến ghi chú đã bị xóa trên server nhưng local chưa đồng bộ. | Áp dụng policy về dữ liệu stale, ghi rõ lần làm mới, không đảm bảo ghi chú còn hợp lệ trên server. |
| User mở link rồi chuyển app trước khi mạng có lại. | Lưu pending route tối thiểu nếu cần; không coi coroutine của một màn hình là hàng đợi nền bền vững. |

**Dữ liệu offline và quyền truy cập** phải được thiết kế đồng thời. Đừng bỏ qua auth chỉ vì Room/Core Data đang có một bản ghi trước đó. Một ứng dụng nhạy cảm có thể yêu cầu khóa session hoặc xóa cache khi logout, có chính sách hết hạn quyền offline rõ ràng.

### 16.2. Android Activity recreation

Activity có thể được tạo lại khi thay đổi cấu hình, bị hệ điều hành loại bỏ tiến trình hoặc navigation state được khôi phục. Khi nhận `intent.data` trong `onCreate`, router phải phân biệt **URL mới được giao** với **state điều hướng đã khôi phục**, tránh mở chồng chi tiết N-101.

Không lưu toàn bộ URL và hàng nghìn tham số vào `SavedStateHandle`. Nếu cần khôi phục, lưu một destination nhỏ đã được validate và trạng thái xử lý hợp lý; dữ liệu nghiệp vụ trong repository.

### 16.3. iOS nhiều scene và cửa sổ iPad

Trên iPad, app có thể có hai window scenes. Một Universal Link mở N-101 nên được định tuyến theo một chính sách được thống nhất:

- Nếu đã có một cửa sổ của N-101, có thể kích hoạt cửa sổ đó khi API hỗ trợ và UX mong muốn.
- Nếu chưa có, có thể điều hướng trong cửa sổ hiện tại hoặc mở cửa sổ mới khi platform hỗ trợ.
- Không tự động đổi `selectedNoteId` của **tất cả cửa sổ** vì một link đến trong một scene.
- Khi hai cửa sổ cùng sửa N-101, repository cần version/conflict policy; link không cấp quyền “ghi đè ưu tiên”.
- Khi scene bị đóng, pending route và event UI của scene đó phải được cleanup đúng phạm vi; database và auth shared không bị hủy bừa bãi.

### 16.4. Đường link không phải một tác vụ nền

Nhận URL `/notes/N-101` chỉ là **yêu cầu chuyển đến nội dung**. Nó không cấp thời gian chạy nền, không được hiểu là trigger cho một worker upload vô hạn, và không thay thế Android WorkManager hoặc iOS BackgroundTasks/URLSession.

Nếu cần đồng bộ dữ liệu, repository ghi trạng thái pending bền vững, sau đó hệ thống xử lý khi điều kiện phù hợp. Khi app/screen hoạt động lại, UI đọc state hiện hành và thể hiện kết quả, thay vì tìm lại callback của link cũ.

### 16.5. Trường hợp app phiên bản cũ không nhận route mới

Website có thể phát hành `/projects/P-20/activity` khi một số thiết bị vẫn cài app cũ chỉ hiểu `/projects/P-20`. Cần có **compatibility policy**: web fallback, hiển thị “cần cập nhật ứng dụng”, hoặc một route tương thích. Đừng dùng deep link mới để ép app cũ vào một màn hình không tồn tại rồi crash.

Trên Android, một số phạm vi URL nằm trong Manifest nên việc thêm route mới có thể cần bản app mới nếu scope tĩnh không bao phủ. Trên iOS, AASA có thể match path nhưng bản app cũ vẫn thiếu màn hình; router phải từ chối/fallback an toàn. **Domain association không thay thế version compatibility.**

## 17. Kiểm thử deep link theo các lớp độc lập

Chỉ bấm thử một link trên điện thoại đã đăng nhập **không đủ** để kết luận tính năng hoạt động đúng. Cần tách **xác minh liên kết domain**, **URL parser**, **điều hướng**, **quyền truy cập** và **lifecycle**.

### 17.1. Ma trận kiểm thử liên nền tảng

| Nhóm | Case cần thử | Kết quả mong muốn |
|---|---|---|
| **Cài app** | Chưa cài, link HTTPS được nhấn. | Website có nội dung/fallback hợp lệ; không xuất hiện custom-scheme lỗi. |
| **Domain association** | App ký đúng, host đúng, association file hợp lệ. | Android/iOS nhận liên kết theo điều kiện hệ thống hỗ trợ. |
| **Chữ ký/entitlement sai** | Android fingerprint khác chứng thư release; iOS app ID hoặc Associated Domains sai. | Verification thất bại có thể chẩn đoán, browser fallback an toàn. |
| **Cold start** | App bị đóng/chưa chạy, nhấn N-101. | App khởi tạo rồi điều hướng đúng N-101, không bỏ mất route. |
| **Warm start** | App đang ở danh sách, nhấn N-101 từ nguồn ngoài. | Đúng detail, không tạo Activity/scene trùng. |
| **Đã ở cùng destination** | Nhấn N-101 thêm lần nữa. | Không push vô hạn cùng một màn hình, hoặc chỉ refresh theo policy. |
| **Process restoration** | App được hệ thống khôi phục state có note đang mở. | Không xử lý link cũ hai lần, vẫn tải dữ liệu đúng. |
| **Chưa đăng nhập** | Nhấn N-101 khi session rỗng. | Login → giữ pending route → kiểm tra quyền → đúng màn hình. |
| **Hủy đăng nhập** | User rời login giữa chừng. | Không bypass auth, không lặp login vô hạn; có fallback. |
| **Đổi tài khoản** | Link của workspace A mở khi user dùng B. | Không lộ cache A; backend từ chối hoặc yêu cầu chuyển account. |
| **URL không hợp lệ** | Host giả, scheme lạ, ID rỗng/rất dài, double encoding. | Reject an toàn, không crash/redirect ra domain lạ. |
| **Không có quyền** | Link đến note private của user khác. | Xử lý `403`/giới hạn thông báo phù hợp; không tiết lộ nội dung. |
| **Không tồn tại** | Link đến N-999 đã xóa. | Thông báo not found, cho quay về vị trí hợp lý. |
| **Offline có cache** | N-101 thuộc user hiện hành đã cache. | Mở bản offline có nhãn rõ; không báo “đã đồng bộ” nếu chưa xác nhận. |
| **Offline chưa cache** | Link N-201 chưa từng được tải. | Có trạng thái offline/try again, không tạo dữ liệu giả. |
| **QR/email/browser** | Mở qua camera, Gmail/Mail, chat, Safari/Chrome. | Hành vi phù hợp nguồn link; web fallback nếu không được OS route. |
| **Redirect chain** | Marketing link → URL canonical. | Không phụ thuộc một cơ chế redirect mà OS/browser không hỗ trợ; vẫn có fallback. |
| **Android nhiều OS** | Android 11, 12/14, 15+ theo support matrix. | Verification và path matching không chiếm URL ngoài ý muốn. |
| **iOS nhiều scene** | Hai cửa sổ iPad, link đến tài liệu đang mở. | Đúng scene theo policy, không đổi selection của cửa sổ còn lại. |
| **Push notification** | Nhấn thông báo khi app cold/warm. | Đi chung auth/router, không tạo hai lần side effect. |
| **Ứng dụng cũ** | Link route mới mở trong bản app cũ. | Fallback/version message, không crash hoặc mở sai tài liệu. |

### 17.2. Android: kiểm tra association trước khi test UI

Các lệnh ADB sau chỉ là **hướng dẫn để chạy trên thiết bị kiểm thử có quyền điều khiển**, không tự chứng minh app đã đúng về authorization:

~~~bash
# Kiểm tra domain verification status
adb shell pm get-app-links com.example.fieldnotes

# Yêu cầu hệ thống xác minh lại trên Android hỗ trợ
adb shell pm verify-app-links --re-verify com.example.fieldnotes

# Mở một đường link bằng intent ACTION_VIEW từ bên ngoài
adb shell am start -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://notes.example.org/notes/N-101"
~~~

Trên môi trường Windows PowerShell, câu lệnh nhiều dòng với dấu `\` của shell kiểu Unix không thể sao chép nguyên dạng; hãy đặt lệnh `adb shell am start ...` trên **một dòng** hoặc dùng cú pháp xuống dòng của PowerShell. Đừng thực hiện `pm set-app-links` thay đổi default trên máy người dùng thật nếu không hiểu phạm vi; dùng thiết bị test.

**Phân biệt hai thứ:**

- `pm get-app-links` giúp xem trạng thái domain verification/user selection theo thiết bị/phiên bản.
- `adb shell am start ...` giúp gửi Intent để kiểm tra **routing**. Nếu ép package/component ở lệnh test, app có thể nhận link **kể cả khi domain chưa verified**; đừng dùng kết quả đó làm chứng cứ association đã thành công.

Quy trình chẩn đoán khi verification có vẻ lỗi:

1. Kiểm tra domain trong Manifest có đúng host và cặp HTTP/HTTPS, path/filter.
2. Tải trực tiếp `https://notes.example.org/.well-known/assetlinks.json` từ một môi trường ngoài, xác nhận HTTP status và JSON.
3. Đối chiếu package name và SHA-256 signing certificate của **bản app cài trên thiết bị**, nhất là bản Play App Signing.
4. Gỡ cài/đặt lại hoặc yêu cầu re-verify theo tài liệu Android phù hợp; chờ verification bất đồng bộ hoàn tất.
5. Kiểm tra trạng thái open supported links/user defaults của OS.
6. Thử các path `/notes/` và path ngoài phạm vi, đặc biệt trên Android cũ nếu sử dụng Dynamic App Links.
7. Nếu domain verified mà màn hình vẫn sai, chuyển sang điều tra parser, `onCreate`/`onNewIntent` và Navigation graph, **không sửa fingerprint vô cớ**.

Nguồn: [Android — Verify App Links](https://developer.android.com/training/app-links/verify-applinks), [Android — Troubleshoot App Links](https://developer.android.com/training/app-links/troubleshoot).

### 17.3. Apple: kiểm tra AASA, entitlement và nguồn nhấn link

Trên iPhone/iPad, cần kiểm tra:

- AASA được phục vụ ở hostname chính xác, đường dẫn và định dạng đúng, không có đuôi `.json`, không chặn truy cập công khai.
- `appIDs` khớp **Application Identifier Prefix + Bundle ID** của bản app được ký.
- Associated Domains capability và provisioning/signing entitlement của **bản app đang test** đúng.
- `components` bao phủ đúng path, không vô tình exclude.
- Kiểm tra các URL chạm được từ **Notes, Messages, email hoặc nguồn thích hợp**; không chỉ paste URL vào Safari address bar.
- Trường hợp Safari tiếp tục ở website cùng domain có thể là hành vi được thiết kế; so sánh với một nguồn link khác.
- Gỡ/cài lại hoặc áp dụng các bước diagnostic theo TN3155 để xét cache/association, không trông chờ sửa AASA trên server có hiệu lực tức khắc.
- Test SwiftUI `onOpenURL` hoặc UIKit `scene(_:continue:)`/connection options theo lifecycle app đang dùng.

Không đánh đồng “đã mở app qua URL scheme `fieldnotes://`” với “Universal Link `https://...` đã xác minh”. Chúng là **hai đường xử lý khác nhau**.

### 17.4. Unit test cho parser

Một parser có thể test độc lập navigation. Ví dụ XCTest dùng `LinkParser` Swift ở phần 11:

~~~swift
import XCTest
import Foundation

final class DeepLinkParserTests: XCTestCase {
    func testValidNoteLink() {
        let url = URL(
            string: "https://notes.example.org/notes/N-101"
        )!
        XCTAssertEqual(
            LinkParser.parse(url),
            .note(id: "N-101")
        )
    }

    func testRejectsLookalikeHost() {
        let url = URL(
            string:
                "https://notes.example.org.evil.test/notes/N-101"
        )!
        XCTAssertNil(LinkParser.parse(url))
    }

    func testRejectsUnexpectedScheme() {
        let url = URL(
            string: "file:///notes/N-101"
        )!
        XCTAssertNil(LinkParser.parse(url))
    }

    func testRejectsMissingID() {
        let url = URL(
            string: "https://notes.example.org/notes/"
        )!
        XCTAssertNil(LinkParser.parse(url))
    }
}
~~~

Test này kiểm tra **cú pháp/host/route**, không chứng minh AASA đã verified, không thử scene routing, không thực hiện HTTP authorization và không kiểm tra dữ liệu offline. Các lớp kia cần test riêng.

Với Kotlin, có thể tạo test parser tương tự bằng input `Uri`; nếu chạy unit test JVM thuần và `android.net.Uri` không có implementation Android, cần dùng Robolectric hoặc instrumented test, hoặc tách parser dùng một thư viện URI thuần JVM theo thiết kế của dự án.

## 18. Khi link không hoạt động: chẩn đoán theo dấu hiệu

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| **Android mở browser thay app** | App chưa verified, fingerprint sai, assetlinks không truy cập được, user preference, Manifest không match. | `pm get-app-links`, endpoint assetlinks, cert signing, path filter. |
| **Android verified nhưng sai màn hình** | Router hoặc Navigation graph không nhận link, ID parse sai, nhận Intent mới chưa xử lý. | Log route *không nhạy cảm*, test cold/warm, onNewIntent/handleDeepLink. |
| **Android cũ bắt cả đường link trợ giúp** | Manifest quá rộng, Dynamic App Links server rules không được OS cũ áp dụng. | Kiểm tra scope trên Android 14 trở xuống và backward-compat configuration. |
| **iOS chỉ mở website** | AASA/entitlement sai, cache chưa cập nhật, Safari same-domain, browser nguồn. | TN3155, AASA HTTPS, provisioning, thử từ Notes/Messages. |
| **iOS mở app nhưng luôn vào home** | `onOpenURL`/SceneDelegate chưa xử lý, route nhận trước navigation state. | Ghi trạng thái pending, xử lý sau UI ready, test cold start. |
| **Sau login link bị quên** | Pending route bị xóa khi thay root graph hoặc account. | State machine và resume route sau sign-in, kiểm tra quyền. |
| **Mở link hai lần có hai màn hình giống nhau** | Double dispatch khi restore/notification/callback, không có dedupe. | Một router/route ID, event consumption/ack và navigation policy. |
| **403 dù ghi chú đã cache** | Tài khoản hiện tại không có quyền hoặc chính sách offline khác. | Auth/tenant và cache partition; không bypass server policy. |
| **Chỉ lỗi trên bản release** | Package/signature/entitlement/host khác debug. | So sánh build variant, signing certificate, domain và deployed association. |
| **QR link mở browser nhúng rồi đứng lại** | Scanner/browser không route verified link trong flow đó, redirect chain. | Thử URL HTTPS trực tiếp, web fallback, không ép custom scheme mù quáng. |
| **Link sau cài app không đến ghi chú cũ** | Nhầm Universal/App Link với deferred deep link. | Thiết kế cơ chế tiếp tục có chủ đích, không hứa native auto-deferred. |
| **Link có ký tự đặc biệt bị trỏ nhầm** | Decode/normalize khác nhau giữa web, Android, iOS. | Chuẩn hóa URL contract, parser test với percent encoding/query/fragment. |

### 18.1. Phân tích hệ thống trước, app sau

Để tiết kiệm thời gian, nên theo thứ tự:

~~~text
URL có thực sự là URL canonical đúng?
   ↓
Website association file có công khai, đúng host, đúng ID app?
   ↓
OS domain verification/Associated Domains đã chấp nhận?
   ↓
OS có chuyển URL đến app không? (tùy nguồn/user preference)
   ↓
App đã nhận URL ở cold/warm/scene callback?
   ↓
Parser match route chưa?
   ↓
Auth và authorization có cho phép?
   ↓
Navigation host/state đã sẵn sàng?
   ↓
Đúng màn hình, dữ liệu và back stack?
~~~

Không bắt đầu bằng việc thêm `intent-filter` thứ hai hoặc bật thêm entitlement khi chưa biết hệ thống có chuyển URL vào app không: có thể gây xung đột route và làm lỗi khó theo dõi hơn.

### 18.2. Log vừa đủ để debug, không lộ bí mật

Ghi nhận các trường ít nhạy cảm như:

~~~text
event=deep_link_received
source=android_activity_on_new_intent
scheme=https
host=notes.example.org
route_type=note
parse_result=accepted
navigation_result=requires_sign_in
~~~

Nếu ghi ID thực có thể làm lộ dữ liệu khách hàng, cần xem xét hashing/pseudonymization và chính sách retention. Không log **URL gốc đầy đủ**, query chứa token, cookies, auth codes, private note title, email hoặc JWT.

**Analytics cũng là một điểm có thể rò dữ liệu**: không đưa toàn bộ URL vào tên event hoặc dashboard; không gửi ID tài liệu nhạy cảm cho SDK thứ ba nếu chưa có căn cứ và kiểm soát privacy.

## 19. Quy trình phát hành và vận hành liên kết

Một thay đổi deep link không chỉ là thay code ở client; nó liên quan **website, DNS/CDN, app signing, certificate rotation, versioning và support**.

### 19.1. Checklist theo giai đoạn

| Giai đoạn | Android | iOS | Web/backend |
|---|---|---|---|
| **Thiết kế** | Manifest scope và route owner. | AASA patterns, entitlement, scene policy. | Canonical URL, web fallback, auth/authorization. |
| **Development** | Debug cert/host, parser tests. | Dev bundle ID/entitlement, simulator + thiết bị. | HTTPS endpoint association không chặn truy cập. |
| **Staging** | Signature đúng build staging, OS matrix. | Staging app ID/domain, link từ app nguồn. | Dữ liệu test, redirect chain, TTL association cache. |
| **Release** | Play App Signing fingerprint, verified status. | Distribution signing/profile, Associated Domains thực. | Deploy assetlinks/AASA trước khi phát hành app cần chúng. |
| **Vận hành** | Theo dõi verification failures, lỗi routing. | Theo dõi lỗi route/scene và thay đổi OS. | Duy trì URL cũ, chuyển hướng tương thích, 403/404 an toàn. |
| **Rotation/rollback** | Cập nhật fingerprint khi thay cert theo quy trình. | Cập nhật app IDs/AASA khi đổi bundle/team theo chính sách. | Không cắt association path cũ trước khi đánh giá lượng app cũ. |

### 19.2. URL là hợp đồng công khai, không chỉ một route trong code

Một người dùng có thể chia sẻ link và mở nó sau **hai năm**, khi app đã đổi cấu trúc màn hình. Cần:

- Có **chủ sở hữu URL schema** giữa nhóm web/mobile/backend.
- Viết test contract cho các route `/notes/:id`, `/projects/:id` và fallback.
- Giữ redirect/alias cho đường cũ khi phù hợp, cân nhắc cache và SEO website.
- Phát hành AASA/assetlinks trước hoặc cùng thời điểm app biết route; tránh khoảng trống mà hệ thống chưa xác minh.
- Kiểm tra ảnh hưởng của **đổi domain/subdomain, chữ ký, bundle ID, đường dẫn** đến link đã được chia sẻ.
- Cung cấp web fallback hữu ích nếu user không cài app hoặc OS không mở Universal/App Link.

### 19.3. Kiểm soát phiên bản route

Nếu bổ sung một trường mới như `view=activity`, app cũ có thể bỏ qua trường này và vẫn mở ghi chú, nếu sản phẩm cho phép. Nhưng nếu route mới thay đổi ý nghĩa quyền hoặc thực hiện hành động khác, không nên âm thầm diễn giải theo route cũ.

Với thay đổi không tương thích, cân nhắc:

1. URL/version prefix có chủ đích hoặc route alias mới.
2. Fallback web cập nhật đúng nội dung.
3. Màn hình “Ứng dụng cần cập nhật” cho bản cũ thay vì crash.
4. Test khi app mới/cũ cùng tồn tại trong quá trình rollout.

**Không xem AASA hoặc assetlinks là nơi duy nhất kiểm soát compatibility.** Association quyết định khả năng OS chuyển URL; router trong mỗi bản app quyết định hiểu URL thế nào.

## 20. Bài thực hành: mở đúng ghi chú sau khi nhận link

### 20.1. Bối cảnh

Nhóm phát triển **Sổ tay công việc** cho Android và iOS, có website tại `https://notes.example.org`. App có ba màn hình chính:

- **Danh sách ghi chú**, hiển thị ghi chú đã cache, trạng thái chờ sync và thao tác tạo mới.
- **Chi tiết ghi chú**, lấy dữ liệu theo `noteId`, cho phép đọc nội dung đã được cấp quyền.
- **Đăng nhập**, trả về trạng thái phiên của người dùng và cho phép tiếp tục điều hướng sau login.

Hai nền tảng thống nhất URL canonical:

~~~text
https://notes.example.org/notes/{noteId}
~~~

Backend mô phỏng có các bản ghi:

| ID | Trạng thái | Ai được đọc? |
|---|---|---|
| `N-101` | Còn tồn tại, đã cache trên thiết bị của người dùng U1. | U1 và thành viên được chia sẻ. |
| `N-202` | Còn tồn tại, chưa cache trên thiết bị U1. | U1. |
| `N-303` | Còn tồn tại, riêng tư của người dùng U2. | Chỉ U2. |
| `N-404` | Đã xóa. | Không ai qua endpoint hiện hành. |

Các trạng thái ẩn khác như token hết hạn, mạng offline và app chưa cài được kiểm tra ở các ca riêng. **Không có token hoặc tên ghi chú nhạy cảm trong URL**.

### 20.2. Nhiệm vụ

1. Xây hợp đồng URL parser cho `/notes/{noteId}`, giới hạn định dạng ID theo quy tắc rõ. Từ chối host khác, path lạ và ID không hợp lệ.
2. Viết Manifest Android cho `MainActivity` nhận HTTP(S) của host đúng và path `/notes/`, có `autoVerify`. Xác định `assetlinks.json` dùng package name và fingerprint nào cho bản release.
3. Viết AASA iOS cho `/notes/*` và cấu hình Associated Domains trong Xcode cho đúng app ID.
4. Xây một `LinkDestination.Note(noteId)` chung về **ý nghĩa**, không buộc Kotlin/Swift dùng cùng class hoặc giao diện framework.
5. Thiết kế `PendingRoute`/router không điều hướng trước khi auth và navigation host sẵn sàng.
6. Đăng nhập bằng U1 rồi mở N-101 khi offline: dùng cache hợp lệ và hiện nhãn dữ liệu có thể chưa được đồng bộ/làm mới.
7. Đăng nhập bằng U1 rồi mở N-202 khi offline: không tạo bản ghi trắng N-202; báo chưa tải được và cung cấp retry.
8. Đăng nhập bằng U1 rồi mở N-303: backend trả không đủ quyền; app không hiển thị cache của U2.
9. Mở N-404: hiển thị not found có đường về danh sách an toàn.
10. Test link được nhận khi Android `onCreate`/`onNewIntent` và iOS scene vừa được kết nối/đang hoạt động.
11. Mở cùng URL hai lần liên tiếp: route được deduplicate theo policy, không nhân đôi navigation hoặc thao tác ghi.
12. Thử từ email, QR, browser, app không cài và hai cửa sổ iPad; ghi lại đường fallback khi OS không chuyển vào app.

### 20.3. Bộ ca đầu vào và đầu ra mong muốn

| Input | Session/network | Kết quả kỳ vọng |
|---|---|---|
| `https://notes.example.org/notes/N-101` | U1, online. | Xác nhận quyền, mở chi tiết N-101; giữ back stack đúng. |
| `https://notes.example.org/notes/N-101` | Chưa đăng nhập. | Mở login, giữ pending Note(N-101), sau login kiểm tra quyền rồi tiếp tục. |
| `https://notes.example.org/notes/N-101` | U1, offline, có cache. | Mở bản local theo policy, hiển thị trạng thái offline. |
| `https://notes.example.org/notes/N-202` | U1, offline, chưa cache. | Màn hình chưa tải được + thử lại, không giả dữ liệu. |
| `https://notes.example.org/notes/N-303` | U1, online. | Không có quyền, không rò dữ liệu của U2. |
| `https://notes.example.org/notes/N-404` | U1, online. | Trạng thái đã xóa/không tìm thấy. |
| `https://notes.example.org.evil.test/notes/N-101` | Bất kỳ. | Parser từ chối host giả. |
| `https://notes.example.org/notes/` | Bất kỳ. | Parser từ chối thiếu ID. |
| `https://notes.example.org/help/offline` | Bất kỳ. | App dùng fallback web, nếu route này chưa được hỗ trợ. |
| `fieldnotes://note/N-101` | Có custom scheme. | Đi qua parser/policy scheme riêng, không coi là verified HTTPS link. |

### 20.4. Tiêu chí nghiệm thu

**Android**

- Manifest chỉ nhận host/path đã quyết định; bản cài thực được kiểm tra domain verification bằng `pm get-app-links`.
- `assetlinks.json` công khai qua HTTPS với package name và SHA-256 signing certificate thực.
- Cold/warm link không tạo màn hình trùng hoặc quên pending route.
- App không nhận định quyền truy cập chỉ từ một Intent.

**iOS**

- AASA đúng tên không phần mở rộng, `appIDs` và `components` hợp lệ; entitlement đúng host/bundle identity.
- Một link có thể chạm từ nguồn phù hợp mở app hoặc có fallback web theo điều kiện hệ thống.
- SwiftUI `onOpenURL` hoặc UIKit scene callbacks nhận route đúng khi app cold/warm.
- Trên iPad multiwindow, route không đổi state lựa chọn của mọi cửa sổ ngoài ý muốn.

**Nghiệp vụ và bảo mật**

- Mọi route xử lý account, quyền, 403/404, offline và loading riêng biệt.
- Không log URL nguyên gốc, token, chi tiết ghi chú riêng tư hoặc private API key.
- URL giả, route bị lỗi encoding, query nguy hiểm và ID dài đều được từ chối an toàn.
- Người dùng chưa cài app có web fallback, không phải một scheme link chết.

### 20.5. Gợi ý tổ chức lớp

~~~mermaid
flowchart TB
    Input[Android Intent / SwiftUI URL / UIKit Activity] --> Parser[CanonicalLinkParser]
    Parser -->|Valid LinkDestination| Gate[LinkCoordinator / PendingRoute]
    Parser -->|Unsupported| Fallback[Web / trang lỗi an toàn]
    Gate --> Auth[AuthSession]
    Auth --> Permission[AccessCheck use case]
    Permission --> Repo[NotesRepository]
    Repo --> Cache[Local cache]
    Repo --> Server[Backend]
    Repo --> State[NoteUiState]
    State --> Nav[Navigation owner hiện tại]
~~~

Sơ đồ có thể hiện thực bằng các class/func khác nhau trên Kotlin và Swift; phần cần nhất quán là **quy tắc parse, quyền và trạng thái**. Tách URL parser thành thành phần có unit test; tách router khỏi ViewController/Activity khi phù hợp; đặt authorization ở backend/data layer để các đường vào đều tuân theo.

### 20.6. Một lời giải tham khảo

Một hướng giải là giữ một `LinkCoordinator` nhận `LinkDestination.Note("N-101")` sau parsing. Coordinator chờ app sẵn sàng; nếu chưa đăng nhập, nó lưu pending destination có giới hạn và chuyển sang login. Khi login hoàn tất, nó yêu cầu repository tải N-101 bằng phiên hiện hành. Nếu backend trả `200`, UI mở chi tiết; `403` đi tới thông báo không đủ quyền; `404` đến màn hình không tồn tại. Khi offline, nếu repository có bản cache hợp lệ của đúng account, app mở bản cục bộ và gắn nhãn offline; nếu không có, nó hiển thị retry.

Trên Android, `MainActivity` hoặc Navigation host chuyển URL tới coordinator; iOS SwiftUI nhận qua `onOpenURL` tại scene đúng, UIKit nhận qua `SceneDelegate` phù hợp. Khi cùng URL tới hai lần, coordinator so với destination/event state đang xử lý rồi quyết định **reuse, refresh hoặc thay thế** theo policy. Không sử dụng `noteId` để tự động xóa, cập nhật hoặc cấp quyền.

## 21. Câu hỏi vận dụng

**Câu 1.** Giải thích vì sao `fieldnotes://note/N-101` là deep link nhưng không thể tự được gọi là Android App Link đã xác minh hay iOS Universal Link.

**Câu 2.** Android Manifest đã có `android:autoVerify="true"`, nhưng `assetlinks.json` chứa fingerprint của upload key thay vì app signing key trên Play. Hậu quả gì có thể xảy ra và cần kiểm tra ở đâu?

**Câu 3.** App iOS có AASA và Associated Domains đúng, nhưng khi người dùng đang duyệt một trang Safari và nhấn link cùng domain, link tiếp tục mở Safari. Có thể kết luận cấu hình Universal Links sai không?

**Câu 4.** App mới cold start vì link đến N-101, sau đó bị tạo lại do xoay máy. `onCreate` đọc lại `intent.data`. Làm thế nào tránh tạo hai `NoteDetail`?

**Câu 5.** Người dùng chưa đăng nhập nhấn link private. Vì sao router nên giữ pending destination theo ID rồi thực hiện auth/authorization thay vì đưa trực tiếp note ID vào màn hình chi tiết với dữ liệu từ cache?

**Câu 6.** Một app kiểm tra `uri.toString().contains("notes.example.org")`. Hãy đưa một host giả có thể qua phép kiểm tra này và cách sửa.

**Câu 7.** Khi nào nên dùng `onOpenURL` và khi nào `onContinueUserActivity` trong SwiftUI? Với ứng dụng UIKit dùng scene lifecycle, cold start có thể đưa link qua đâu?

**Câu 8.** Android 15+ có Dynamic App Links. Tại sao quy tắc ở `assetlinks.json` không thể mở một path hoàn toàn nằm ngoài phạm vi Manifest? Vì sao còn phải test Android 14 trở xuống?

**Câu 9.** Một khách hàng mở link N-202 khi offline nhưng chưa cache. Điều gì không được làm? UI nên thể hiện trạng thái ra sao?

**Câu 10.** Công ty yêu cầu link mở ghi chú hoạt động ngay sau khi user cài app từ cửa hàng. Vì sao không thể chỉ triển khai App Links/Universal Links rồi tuyên bố đã có deferred deep linking?

**Câu 11.** Link mời tham gia dự án chứa một mã một lần. Tại sao phải có TTL, scope, kiểm soát log và xác nhận người dùng, dù link đã dùng HTTPS?

**Câu 12.** Khi iPad mở hai cửa sổ cùng app, Universal Link đến N-101 nên làm gì để không thay đổi selection của cửa sổ còn lại?

**Câu 13.** Một đội QA dùng `adb shell am start` với tham số ép package và thấy app mở đúng màn hình. Điều này đã chứng minh domain verified chưa?

**Câu 14.** Tại sao website cần giữ route `/notes/N-101` ổn định ngay cả khi app đổi cách tổ chức màn hình sang nhiều navigation graph?

### Gợi ý tự đối chiếu

1. Deep link là đường vào nội dung sâu; custom scheme không có chứng thực website bằng Digital Asset Links/AASA và dễ bị app khác đăng ký cùng tên.
2. Verification có thể thất bại dù app vẫn xử lý URL bằng Intent thủ công. Đối chiếu chứng thư **bản cài phát hành**, Play Console App Signing và `assetlinks.json`, sau đó kiểm tra `pm get-app-links`.
3. Không. Safari có thể giữ điều hướng cùng domain trong browser theo ý định người dùng. Thử link có thể chạm từ nguồn khác và làm theo TN3155.
4. Tách nhận Intent khỏi điều hướng bằng pending/consumed state và quy tắc reuse destination/back stack; không xử lý lại vô điều kiện link cũ khi khôi phục.
5. User mới hoặc account hiện hành chưa chắc có quyền. Parser → pending route → login → backend authorization rồi mới tải/hiển thị dữ liệu riêng tư; cache phải được phân vùng theo account.
6. Ví dụ `notes.example.org.evil.test` hoặc query ở host khác chứa chuỗi đó; dùng `uri.host` exact match và scheme/path validation.
7. `onOpenURL` xử lý URL/Universal Link trong scene SwiftUI; `onContinueUserActivity` cho activity phù hợp khác, như Handoff. UIKit scene có thể nhận qua `connectionOptions.userActivities`/`scene(_:continue:)` và scheme qua `urlContexts`.
8. Dynamic rules chỉ tinh chỉnh trong scope tĩnh. Android 14 trở xuống không áp dụng đầy đủ dynamic rules, có thể match URL quá rộng nếu Manifest mở toàn host.
9. Không tạo ghi chú giả, không báo đã đồng bộ. Hiển thị “Chưa thể tải khi offline”, cho retry và giữ đích nhỏ nếu cần.
10. Universal/App Links chủ yếu xử lý URL với app đã cài và liên kết được OS chấp nhận; sau cài đặt cần thiết kế cơ chế tiếp tục riêng có privacy/authorization/fallback.
11. Mã mời là một loại capability credential; HTTPS chỉ bảo vệ vận chuyển, không ngăn link bị chia sẻ/chụp màn hình/ghi log. Cần TTL, dùng một lần, permission và policy.
12. Route theo **đúng scene** hoặc quy tắc activate/create window; state selection/navigation là per-scene, còn repository/dữ liệu có thể shared.
13. Chưa. Ép package có thể chuyển Intent trực tiếp dù verification chưa thành công. Kiểm tra domain status và hành vi OS khi mở link bình thường.
14. URL là hợp đồng chia sẻ với web/email/QR, độc lập cấu trúc nội bộ app. Thay đổi màn hình không nên phá những link đã tồn tại; cần redirect/alias hoặc fallback.

## 22. Tài liệu kỹ thuật, ghi chú phiên bản và kết luận

Các tài liệu chính thức hữu ích khi tích hợp trên phiên bản SDK đang dùng:

### Android

- [Android Developers — About App Links](https://developer.android.com/training/app-links/about)
- [Android Developers — Add Intent filters for App Links](https://developer.android.com/training/app-links/add-applinks)
- [Android Developers — Configure website associations and dynamic rules](https://developer.android.com/training/app-links/configure-assetlinks)
- [Android Developers — Verify App Links](https://developer.android.com/training/app-links/verify-applinks)
- [Android Developers — Troubleshoot App Links](https://developer.android.com/training/app-links/troubleshoot)
- [Android Developers — Create deep links to app content](https://developer.android.com/training/app-links/deep-linking)
- [Android Developers — Navigation Component](https://developer.android.com/guide/navigation)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)

### Apple

- [Apple Developer — Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [Apple Developer — Supporting associated domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Apple Developer — applinks object](https://developer.apple.com/documentation/bundleresources/applinks)
- [Apple Developer — Supporting universal links in your app](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app)
- [Apple Developer — TN3155: Debugging universal links](https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links)
- [Apple Developer — SwiftUI onOpenURL](https://developer.apple.com/documentation/swiftui/view/onopenurl%28perform%3A%29)
- [Apple Developer — SwiftUI onContinueUserActivity](https://developer.apple.com/documentation/swiftui/view/oncontinueuseractivity%28_%3Aperform%3A%29)
- [Apple Developer — UIWindowScene](https://developer.apple.com/documentation/uikit/uiwindowscene)
- [Apple Developer — UIScene.ConnectionOptions](https://developer.apple.com/documentation/uikit/uiscene/connectionoptions)

### Đối chiếu phiên bản và ví dụ

- **Android 15 (API 35)+** có cơ chế Dynamic App Links với các điều kiện hỗ trợ; **Android 14 trở xuống** có quy tắc đối chiếu path/host khác nhau. Khi dùng tính năng động, hãy kiểm tra tài liệu Google mới nhất cho manifest, server rules và compatibility.
- **iOS/iPadOS** có cơ chế Associated Domains và cache/OS routing; Apple có thể thay đổi chi tiết phân phối URL theo scene, browser và phiên bản SDK. Kiểm tra API availability và dự án sử dụng **SwiftUI App lifecycle hay UIKit SceneDelegate**.
- Những host, package ID, app ID, SHA-256 fingerprint và ID ghi chú trong bài là **giả định đào tạo**. Tệp `assetlinks.json` chứa placeholder fingerprint chưa đủ để xác minh; cần thay bằng giá trị thực của môi trường.
- Code Kotlin/Swift là **mẫu học tập**, lược bỏ nhiều import, build configuration, DI, trạng thái UI và error handling. Khi triển khai, kiểm thử bản release và thiết bị thật; không suy ra một code block riêng lẻ là giải pháp production hoàn chỉnh.

**Kết luận:** một liên kết đi sâu vào ứng dụng phải đồng thời thỏa ba yêu cầu: **website và hệ điều hành có cơ chế liên kết đúng**, **app phân tích và điều hướng URL có kiểm soát**, và **nghiệp vụ bảo vệ dữ liệu theo tài khoản/quyền/vòng đời**. Android App Links dùng Manifest và Digital Asset Links; iOS Universal Links dùng AASA và Associated Domains; custom scheme có công dụng riêng nhưng không mang cùng mức xác minh domain. Thiết kế URL canonical có web fallback, xử lý cold/warm start, login pending route, state ngoại tuyến và test các URL độc hại sẽ giúp tính năng chia sẻ nội dung hoạt động ổn định mà không làm lộ dữ liệu hay tạo hành động ngoài ý muốn.
