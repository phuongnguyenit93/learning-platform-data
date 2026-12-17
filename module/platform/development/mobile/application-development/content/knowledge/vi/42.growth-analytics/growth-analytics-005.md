# Theo dõi chiến dịch qua deep link và deferred deep link rồi kiểm thử khởi chạy lạnh, sau cài đặt và sau đăng nhập

Một chiến dịch nhắc kỹ thuật viên hoàn tất phiếu có thể gửi đường dẫn **https://go.fieldnotes.example/c/field-safety?utm_source=email&utm_campaign=dec-safety**. Khi người nhận đã cài ứng dụng FieldNotes, đường dẫn nên đưa họ tới màn hình phù hợp. Khi chưa cài, người nhận có thể xem landing page hoặc đi tới cửa hàng ứng dụng; **sau khi cài**, trải nghiệm tốt là tiếp tục hành trình đã có, nhưng chỉ khi cơ chế deferred deep linking thực sự hỗ trợ và có đủ dữ liệu hợp lệ. Nếu tài nguyên yêu cầu đăng nhập, app còn phải **giữ đích đến an toàn trong khi xác thực**, rồi kiểm quyền truy cập và điều hướng đúng — không được mở nhầm phiếu của tài khoản khác.

Bài **“Theo dõi chiến dịch qua deep link và deferred deep link rồi kiểm thử khởi chạy lạnh, sau cài đặt và sau đăng nhập”** thuộc chương **Đo tăng trưởng di động**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ offline và tác vụ nền, đồng thời đánh giá lựa chọn đa nền tảng. Nội dung tập trung vào **độ đúng của user journey, đo lường chiến dịch có mục đích rõ và khả năng vận hành an toàn**. Một liên kết mở đúng app nhưng đưa user sai tài khoản, mất state khi cold start hoặc đếm click nhiều lần **không được xem là thành công**.

**FieldNotes** là ứng dụng giả định cho kỹ thuật viên: mỗi phiếu nằm trong một tổ chức/tenant, có thể tải xuống để làm offline, nội dung/ảnh chỉ được xem khi backend và cache cho phép. Các domain, app IDs, chiến dịch, số liệu và mã build trong bài là **fixtures giảng dạy**, không phải hệ thống đã triển khai. Ví dụ dùng:
- Website/links: **https://go.fieldnotes.example** (miền ví dụ, không được xem là miền hoạt động thật).
- Android package: **com.example.fieldnotes**.
- iOS Bundle ID: **com.example.fieldnotes**.
- Đích marketing công khai: **/campaign/field-safety**.
- Đích tài nguyên sau đăng nhập: **/work-orders/WO-TEST-17** (ID giả, không đồng nghĩa có quyền xem).
- UTM: **utm_source=email**, **utm_medium=crm**, **utm_campaign=dec-safety**, **utm_content=cta-a** (chỉ mã allowlist).
- Android Play Install Referrer nếu dùng: nguồn attribution cần kiểm và consent/policy, **không là bằng chứng xác thực danh tính**.

**Ranh giới cốt lõi:** *deep link* đưa app đang cài đến một route; *deferred deep link* là cơ chế bảo toàn/khôi phục đích đến sau quá trình **chưa cài → cửa hàng → cài → mở lần đầu**, với giới hạn phụ thuộc nền tảng, nguồn chiến dịch và sự cho phép. **Đo attribution của một lượt cài** không tự chứng minh app có thể lấy lại **URL đích cá nhân** sau cài.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt URL web, custom URI scheme, **Android App Links**, **iOS Universal Links**, deep link thường và deferred deep link.
2. Vẽ ba hành trình riêng: app **đã cài và bị cold start**, app **chưa cài rồi mở sau cài đặt**, app **phải đăng nhập rồi mới đi tiếp**.
3. Thiết kế URL contract tách **đích nghiệp vụ** khỏi **campaign UTM**, không đưa token/session/PII vào URL.
4. Dùng allowlisted routes/parameters và xử lý URL decode, malformed paths, open redirects, replay.
5. Thiết lập Android intent filter, **android:autoVerify**, Digital Asset Links **assetlinks.json** và certificate fingerprint đúng release.
6. Kiểm sự khác nhau giữa Google Play **app signing certificate** và **upload certificate** khi xác minh Android App Links.
7. Xử lý **Activity.onCreate/onNewIntent**, launch modes, pending intents, Compose Navigation và tránh điều hướng hai lần.
8. Hiểu **Android 15+ Dynamic App Links** tùy môi trường Google services; không thiết kế toàn bộ routing chỉ dựa vào dynamic rules.
9. Hiểu Play **Install Referrer API** chỉ khả dụng trong điều kiện Play hỗ trợ và cần decode/validate dữ liệu.
10. Biết không coi referrer là auth token hoặc dữ liệu chứng minh conversion đã hoàn tất.
11. Thiết lập iOS **Associated Domains** entitlement và website **apple-app-site-association** (AASA).
12. Xử lý UIKit scene launch/continue userActivity, và SwiftUI **onOpenURL** khi phù hợp.
13. Hiểu **Universal Links không tự bảo đảm lưu URL qua App Store cài đặt**.
14. Phân biệt post-install navigation qua explicit handoff/magic code/claim service với **privacy-preserving aggregate attribution**.
15. Hiểu khác nhau giữa **AdAttributionKit/SKAdNetwork postbacks** và deferred route restoration.
16. Chọn provider deferred link phù hợp khi cần, rà consent/SDK data flows/accuracy và fallback.
17. Biết **Firebase Dynamic Links** đã deprecated; kiểm FAQ chính thức ngày hiện hành và chuẩn bị migration thay vì tích hợp mới.
18. Thiết kế app router với trạng thái **BOOTSTRAPPING, PENDING_AUTH, AUTHENTICATED, AUTHORIZED, EXPIRED, CONSUMED**.
19. Giữ pending destination đúng phạm vi TTL, account, source và one-time consumption.
20. Xử lý process death/reinstall/account switch/replay mà không mở sai tài nguyên.
21. Thiết kế fallback web/store/app cho không cài, ứng dụng cũ, domain association lỗi, hết hạn.
22. Dùng route-level authorization phía backend và cache isolation theo tenant.
23. Tạo event schema cho **link_clicked, app_opened_from_link, install_attributed, auth_completed, destination_opened** không giả causal certainty.
24. Định nghĩa **funnel, numerator, denominator, unique click/session**, lookback windows và dedup.
25. Giải thích tại sao redirect logs, Play referrer, App Store attribution và SDK events có coverage/độ trễ khác nhau.
26. Không đánh đồng **UTM tags** với bảo mật, chứng cứ hoàn tất giao dịch hoặc source of truth phân quyền.
27. Thiết kế chống click flooding, attribution fraud, forged install referrer, link hijacking và redirect abuse.
28. Viết test plan cold/warm launch, sau cài, đăng nhập, đăng xuất/đổi tài khoản, race conditions.
29. Kiểm trên cả Android/iOS và những tình huống trình duyệt/email/messenger/WebView không chuyển đúng link.
30. Thiết kế dashboard attribution với **UNKNOWN/UNATTRIBUTED**, không ép 100% installs thuộc campaign.
31. Giải ba bài FieldNotes độc lập có phép tính và đáp án; không cộng các tập mẫu khác nhau.
32. Lập release checklist, ghi tình trạng verified/fallback trước khi phát chiến dịch.

## 2. Từ điển và bản đồ khái niệm

| Khái niệm | Ý nghĩa | Điều không nên suy ra |
|---|---|---|
| **Web URL** | Đường dẫn HTTPS mở được trên web | App chắc chắn đã cài |
| **Custom URI scheme** | Ví dụ fieldnotes://campaign/abc | Có domain verification/chống app khác claim scheme |
| **Android App Link** | HTTPS được Android xác minh theo Digital Asset Links | Mọi máy/trình duyệt đều auto-open |
| **iOS Universal Link** | HTTPS liên kết website↔app qua AASA và entitlement | URL được lưu xuyên App Store install |
| **Deep link** | Điều hướng trực tiếp đến route của app đã cài | User có quyền xem route |
| **Deferred deep link** | Giữ/khôi phục intent sau cài đặt bằng cơ chế riêng | Luôn hoạt động cho 100% installs |
| **Install attribution** | Gán lượt cài/engagement cho kênh theo methodology | Khôi phục chính xác route sau install |
| **UTM** | Mã nguồn/medium/campaign/content dùng phân tích | Authentication/authorization |
| **Click ID** | Mã tương quan lượt nhấp của service khi có purpose | Được phép dùng như persistent user identifier |
| **Deep link resolver** | Bộ parse, validate, phân loại route | Được phép mở mọi URI app nhận |
| **Pending destination** | Đích đã được kiểm shape đang chờ auth/bootstrap | Vé vượt kiểm quyền backend |
| **Fallback** | Web/landing/store/inbox an toàn | Được tùy ý redirect đến domain ngoài |

### 2.1. Direct deep link và deferred deep link không chung mức bảo đảm

~~~mermaid
flowchart LR
    CLICK["User taps campaign HTTPS link"] --> INSTALLED{"App installed + link association works?"}
    INSTALLED -- "Yes" --> APP["App receives link and validates route"]
    INSTALLED -- "No" --> WEB["Web landing / store choice"]
    WEB --> STORE["User installs app (optional)"]
    STORE --> FIRST["App first launch"]
    FIRST --> HANDOFF{"Approved deferred handoff available?"}
    HANDOFF -- "Yes" --> VALIDATE["Validate code/intent/TTL on backend"]
    HANDOFF -- "No" --> DEFAULT["Safe home / campaign landing fallback"]
    VALIDATE --> APP
    APP --> AUTH{"Login and authorization required?"}
    AUTH -- "Yes" --> LOGIN["Authenticate then revalidate route"]
    AUTH -- "No" --> DEST["Open authorized destination"]
    LOGIN --> DEST
~~~

**Nhánh No ở deferred handoff là trạng thái hợp lệ**: cài ứng dụng thành công không chứng minh attribution chính xác hoặc pending destination được mang qua cửa hàng. Phải có UX fallback chứ không chờ vô hạn.

### 2.2. Ba câu hỏi không giống nhau

1. **Điều hướng:** sau click, app mở đúng màn nào?
2. **Attribution:** click/install/activation nên được tính cho chiến dịch nào với phương pháp gì?
3. **Authorization:** user hiện tại có quyền đọc/sửa tài nguyên không?

Điều hướng có thể hoạt động dù không gán attribution; attribution được ghi có thể không dẫn tới route; cả hai không thể thay user authorization.

### 2.3. Mức chắc chắn của kết quả

**OBSERVED_CLICK** chỉ xác nhận redirect endpoint nhận một request (có thể bot); **OBSERVED_APP_OPEN** là client ghi nhận app nhận URL (có thể bị sampling); **INSTALL_REFERRER_OBSERVED** là client nhận Play referral info; **PROVIDER_ATTRIBUTED_INSTALL** tuân phương pháp vendor; **DESTINATION_OPENED** đòi app đã kiểm auth/ACL và renderer hiển thị. Không tự tăng một cấp chỉ vì có ID giống nhau.

### 2.4. User choice là phần của hệ thống

iOS/Android/OS version, browser và user settings có thể mở web thay vì app. Người dùng có thể từ chối cài, chưa đăng nhập, không có mạng hoặc không có quyền vào phiếu. **Không ghi mọi fallback là bug attribution**, nhưng cần đo coverage/failure reason đúng.

## 3. Phân tách ba hành trình cần kiểm thử

### 3.1. Khi app đã cài: cold start

Ví dụ user nhấp link trong email khi FieldNotes không có process. Hệ điều hành kiểm association, khởi tạo app Activity/Scene, và chuyển URL qua launch callback. Router phải **đợi dependency/bootstrap**, validate domain/path, restore session, kiểm quyền, sau đó mở campaign/phiếu. Nếu app vẽ Home rồi điều hướng, đừng tính hai screen_view hay làm giật lại về Home sau async initialization.

### 3.2. Khi chưa cài: install → first open

Đầu tiên URL được mở trên web/landing/store; **app chưa tồn tại để nhận intent/userActivity**. Sau cài, app được mở bởi user từ store/home screen. Một deferred handoff chỉ xuất hiện nếu cơ chế cụ thể: ví dụ Play Install Referrer trên thiết bị được hỗ trợ, explicit code nhập lại, email/account-bound pending campaign, hoặc dịch vụ do user chấp thuận. Không mặc định Android/iOS chuyển nguyên URL click ban đầu vào first launch.

### 3.3. Khi đăng nhập: pending route

App nhận **/work-orders/WO-TEST-17**, user chưa authenticated. Router lưu **pending route đã kiểm shape**, hiển thị login, nhận auth success, rồi gọi backend để kiểm **user hiện tại thuộc tenant và có quyền xem WO-TEST-17**. Nếu login bằng tài khoản khác, phải có màn giải thích/denied/choose account, không tự mở cached data của account cũ.

### 3.4. Ma trận tóm tắt

| Tình trạng ban đầu | Tín hiệu URL | Bước đợi | Kết thúc đúng |
|---|---|---|---|
| Installed, cold, signed in | Verified universal/app link | Bootstrap + auth restore + ACL | Đích hợp lệ, một lần |
| Installed, warm | Intent/userActivity mới | Route queue / foreground scene | Không reset navigation trùng |
| Installed, logged out | Direct link | Login + ACL | Đích hoặc denied |
| Not installed Android Play | Web click + possible referrer | Install + first open + validate | Đích nếu handoff hợp lệ, else fallback |
| Not installed iOS | Web click; install | Explicit/approved handoff nếu có | Đích có chứng cứ, else fallback |
| Installed, account switch | Pending link/old cache | Clear old session + new ACL | Không lộ dữ liệu account khác |
| No network | Link may arrive | Offline policy/cache ACL | Safe pending/error/retry |
| Expired/replayed | Link/token cũ | Server TTL/one-use validation | Error/fallback, không thực hiện lại |

### 3.5. Deep link không được gửi lệnh phá hủy

Không nhận URL **/work-orders/WO-TEST-17/delete** rồi tự gọi DELETE backend khi app mở. Link chỉ nên **điều hướng đến view** hoặc flow cần user confirmation. Các action có tác động tài chính/xóa/chia sẻ phải qua explicit intent, authz, CSRF-style safeguards nơi thích hợp và backend validation.

### 3.6. Tách success metrics của ba hành trình

**cold_open_route_success**, **post_install_route_restored**, **post_login_authorized_open** có denominators và failure reasons riêng. Không cộng các tỷ lệ như cùng một funnel nếu cohort/source không giống nhau. Unattributed install không là cold-start routing failure.

## 4. URL contract: chiến dịch và đích nghiệp vụ phải tách biệt

### 4.1. Một URL công khai tối thiểu

~~~text
https://go.fieldnotes.example/c/field-safety
  ?utm_source=email
  &utm_medium=crm
  &utm_campaign=dec-safety
  &utm_content=cta-a
~~~

Đây là **ví dụ phân dòng để đọc**, không phải URL có thể copy nguyên với spaces/newlines; trong ứng dụng thực dùng URL-encoded string hợp lệ. Đích campaign public có thể render trên website/app, không phải URL trực tiếp mang account data.

### 4.2. Route intent nội bộ

~~~json
{
  "route_type": "CAMPAIGN_LANDING",
  "route_key": "field-safety",
  "campaign_code": "dec-safety",
  "source_code": "email",
  "medium_code": "crm",
  "content_code": "cta-a",
  "link_contract_version": 2
}
~~~

Từng field là **allowlisted enum/slug**. Không ghi source URL full query vào telemetry hoặc giữ raw URI nhiều ngày. Với đích có private data, lưu **opaque route reference** chỉ sau xác minh backend thay vì nhúng note content vào query.

### 4.3. Route cho tài nguyên riêng tư

Ví dụ **https://go.fieldnotes.example/work-orders/WO-TEST-17** là input cần xác thực. Dù resource ID không phải secret, nó có thể là business identifier/privacy risk. Link không nên chứa **JWT, password reset token không bảo vệ, email/phone, tên khách, ảnh, GPS**, hoặc full redirect_uri ngoài allowlist. Mỗi lần mở phải kiểm backend ACL.

### 4.4. Canonical URL và redirect policy

Landing server có thể dùng status redirect đúng semantics tới HTTPS web content/store; **không** chấp nhận tùy ý **next=https://attacker.example** hay nested redirect chain không hạn chế. Tránh open redirect, homograph/lookalike domain, http downgrade và redirect loops. Nếu cần web login, dùng approved redirect origins và state/PKCE trong OAuth/OIDC flow, không truyền bearer access token qua URL campaign.

### 4.5. UTM không phải thông tin đáng tin

UTM do người gửi tự sửa được; client/server có thể parse nhưng không dùng **utm_source=partner** để cấp giảm giá/quyền truy cập hoặc coi là nguồn conversion xác thực. Với campaign incentive cần xác minh, dùng server-issued signed/opaque campaign claim với expiry/abuse controls, không dựa vào UTM string.

### 4.6. Contract migration và link sống lâu

Email đã gửi tháng trước có thể vẫn được mở. Dùng **schema version**, allowlisted route aliases và documented expiry/fallback. Khi xóa campaign, link cũ nên render safe “campaign ended” thay vì HTTP 404 không hướng dẫn; không tự route đến phiên bản campaign mới chỉ vì tên gần giống.

## 5. Bảo mật URL router: đường dẫn là input không đáng tin

### 5.1. Validation trước navigation

Một router an toàn không dựa vào việc OS đã verified domain để tin toàn bộ query. **App Links/Universal Links xác minh quan hệ domain↔app**, không xác nhận user có quyền, UTM có thật, tài nguyên tồn tại, hay URL chưa bị thay. Kiểm theo thứ tự: **scheme HTTPS → host allowlist → port/normalization → path structure → query allowlist → version/TTL → route semantics → auth/ACL**.

### 5.2. Path traversal, encoding và unicode

Attack fixtures gồm URL percent-encoded **%2F**, **%2E%2E**, duplicate query parameters, mixed-case host, encoded null, Unicode confusables, extra slash và path dài 50 KiB. URL parser cần canonicalize một lần theo rules, không decode hai lần làm **/campaign/%252e%252e** thành traversal. Khi reject, log **reason enum** chứ không raw URL chứa user data.

### 5.3. Chỉ route định nghĩa trước

~~~text
Allowed:
  /campaign/{approved_campaign_slug}
  /work-orders/{opaque_work_order_id}
  /invite/{short_lived_claim_code}  (with backend validation)

Rejected:
  /admin/impersonate
  /work-orders/{id}/delete-directly
  /export?target=https://external.example
  /callback?token=raw_bearer
  arbitrary screens selected by query "component=..."
~~~

**Invite claim code** phải coi là secret-bearing capability nếu dùng; không đưa vào campaign analytics, log, referrer hoặc screenshot. Ưu tiên code ngắn hạn, dùng một lần, gắn policy và đổi thành session trên backend thay vì để nguyên URL trong app state.

### 5.4. Không bỏ qua server-side authorization

FieldNotes có tenant A/B. Khi user B mở **/work-orders/WO-TEST-17** thuộc A, server trả denied dù iOS Universal Link hợp lệ, dù campaign gửi từ partner thật và dù app đã có local database row của A. UI cần clear cached sensitive content khi switch account và chỉ render sau ACL. **Đừng “flash” nội dung A trong lúc chờ auth**.

### 5.5. Link-click CSRF và ý định người dùng

Một link có thể được prefetch bởi bot/email security scanner. **Không gửi mutation nghiệp vụ chỉ vì GET link được request**, không tự chấp nhận invite/đổi địa chỉ/email/xóa tài liệu khi webpage load hay app route resolve. Hành động nhạy cảm đòi user confirmation + active session + backend anti-replay/idempotency.

### 5.6. Trusted source không đồng nghĩa trusted payload

Ngay cả **Play Install Referrer** là dữ liệu được hệ thống Play cung cấp trên thiết bị hỗ trợ, **referrer string** vẫn chứa campaign parameters bắt nguồn từ bên ngoài. Không dùng nó như server-signed proof của identity hoặc quyền mua, không tự navigate tới URL arbitrary chỉ vì referrer có destination=...

## 6. Android App Links: package, manifest và Digital Asset Links

### 6.1. Mục đích của verified App Links

Android App Links mở HTTPS links vào app sau khi Android xác minh website cho phép app xử lý domain. Android hướng dẫn khai **android:autoVerify=true** trong intent filter và host **https://domain/.well-known/assetlinks.json** chứa package name và SHA-256 của **certificate ký app được phân phối**. Trên các bản Android không có/không hỗ trợ verification, cần fallback web/browser.

### 6.2. AndroidManifest ví dụ

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="go.fieldnotes.example" />
    </intent-filter>
</activity>
~~~

Đây là snippet, không phải manifest hoàn chỉnh đã build. Route filtering có thể thêm path rules theo version; **nếu filter quá rộng thì app có trách nhiệm từ chối/fallback các path không hỗ trợ**, không coi mọi link trên host là route hợp lệ. Android 12+ behavior/user settings và verified association có thể ảnh hưởng mở thẳng app.

### 6.3. assetlinks.json ví dụ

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
        "AA:BB:CC:DD:REPLACE_WITH_ACTUAL_SIGNING_CERT_FINGERPRINT"
      ]
    }
  }
]
~~~

**Fingerprint có placeholder không phải SHA-256 hợp lệ**. Trong triển khai thật, lấy public certificate fingerprint đúng release từ Play App Signing (không nhầm Play **upload key** với Play **app signing key**), thêm key version hợp lệ nếu rotation cần, rồi xuất JSON đúng syntax. Host file qua **HTTPS tại /.well-known/assetlinks.json**, đúng MIME/response rules, không redirect theo yêu cầu Android verification.

### 6.4. Test association thay vì chỉ nhìn mã

~~~bash
# Example commands on configured Android device / adb environment.
adb shell pm get-app-links com.example.fieldnotes

# Re-check verification with OS-supported command.
adb shell pm verify-app-links --re-verify com.example.fieldnotes

# Open the intended HTTPS link from shell.
adb shell am start -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://go.fieldnotes.example/campaign/field-safety"
~~~

Các lệnh không được thực thi trong bài; args/outputs phụ thuộc Android version. Shell-injected link **chỉ kiểm intent handling một phần**; cần bấm link thực qua browser/email trên thiết bị và kiểm state OS. Đừng chỉ test debug certificate rồi suy release signing fingerprint đã khớp.

### 6.5. Android 15+ Dynamic App Links

Theo tài liệu Android, **Dynamic App Links** có thể dùng path/fragment/query matching rules trong assetlinks.json trên **Android 15 (API 35)+ với Google services**. Những rules có thể được tải lại định kỳ nhưng **không thay thế domain verification/manifest scope** và không bảo đảm mọi Android devices hỗ trợ. Thiết kế routing vẫn có static allowlist trong app + web fallback.

### 6.6. Khi app không mở

Kiểm DNS/TLS, JSON file, redirect, fingerprint ký release, package name, manifest, OS domain verification status, người dùng chọn browser, link context trong messenger và browser behavior. Một URL mở web có thể là **fallback đúng** nếu app chưa cài, chưa verified hoặc người dùng chọn web; phân biệt trạng thái trước khi báo bug.

## 7. Android Activity: xử lý cold start và onNewIntent đúng một lần

### 7.1. Lifecycle receiving points

- **Cold start:** Android tạo Activity, có **intent.data** của link trong **onCreate**.
- **Warm/existing Activity:** tùy launchMode/task stack, có thể nhận **onNewIntent** hoặc tạo Activity instance mới.
- **Process recreation:** lifecycle/restore có thể khôi phục navigation state, nhưng **không chắc một URL cũ cần xử lý lần hai**.
- **Notification tap:** PendingIntent có thể dẫn cùng route; phải dùng consistent resolver và one-shot semantics.

### 7.2. Kotlin example: tạo entry point duy nhất

~~~kotlin
class MainActivity : ComponentActivity() {
    private val linkInbox: LinkInbox by lazy {
        (application as FieldNotesApp).linkInbox
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Route handling is delegated to an app-scoped state machine.
        intent?.data?.let { uri ->
            linkInbox.acceptCandidate(uri, source = "ACTIVITY_CREATE")
        }
        // SetContent initializes UI; inbox waits for bootstrap/auth.
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        intent.data?.let { uri ->
            linkInbox.acceptCandidate(uri, source = "ACTIVITY_NEW_INTENT")
        }
    }
}
~~~

Đây là **integration sketch**, chưa khai báo LinkInbox/FieldNotesApp; không copy chạy trực tiếp. Với framework Navigation/Compose, tránh xử lý raw intent ở **cả Activity, deepLink(navGraph), onResume và analytics SDK callback** rồi mở hai lần. Quy tắc: **một canonical ingress + dedup** (được test), dù nhiều platform callbacks có thể nhận link.

### 7.3. Dedup đúng phạm vi

Không dùng user ID, device serial hay full URL được giữ vô hạn làm dedup key. Nếu hệ thống có **link delivery ID ngắn hạn** thì dùng ID/TTL; nếu không, normalize route intent (không chứa secrets), xử lý idempotent navigation và tiêu thụ một lần trong lifecycle. **Hai click hợp lệ vào cùng campaign cách nhau lâu không phải duplicate**. Không dedup vô hạn theo campaign code.

### 7.4. Compose Navigation và bootstrap

Không navigate ngay trước khi NavHost khởi tạo hoặc auth state resolved, vì destination có thể chưa tồn tại, bị startDestination ghi đè hoặc app quay về Home. Tạo **pending typed route** trong ViewModel/repository, đợi **STARTED/RESUMED + authReady + navReady**, rồi dùng navigation options phù hợp như launchSingleTop và state restoration theo UX policy.

### 7.5. Saved state và duplicate re-delivery

Process death có thể khiến intent cũ vẫn được giữ, trong khi SavedStateHandle cũng đã lưu pending route. Router phải có **logical pending action identity/state** và tiêu thụ một lần; đừng xử lý lại sau onCreate restoration hoặc người dùng quay từ background. **SavedStateHandle** thích hợp UI state ngắn hạn, không mặc định lưu claim token/session secrets vào persistent SavedState.

### 7.6. Đo luồng khởi chạy

Ghi đủ **link_arrived** (sau validation, reason enum), **route_waiting_for_auth**, **route_resolved**, **destination_rendered** hoặc **route_denied**, gắn build/platform/cold-vs-warm buckets nếu policy cho phép. Không gửi raw href/user ID, và tránh double count bởi recomposition.

## 8. Android Play Install Referrer: cơ chế hỗ trợ đo sau cài đặt

### 8.1. API cung cấp gì?

Theo Android Developers, **Google Play Install Referrer API** có thể trả referral content/click/install timestamps và dữ liệu liên quan từ Google Play Store app trên thiết bị hỗ trợ. Client Kotlin/Java thường dùng **Play Install Referrer Client Library**. Đây **không phải Android OS API phổ quát trên mọi store/device**; app phân phối bằng cửa hàng khác, thiết bị thiếu Play hoặc API fail cần fallback.

### 8.2. Khác sự kiện app mở vì deep link

Khi user nhấp campaign URL rồi cài từ Play, first launch **không tự nhận lại Activity intent.data của lần click cũ**. Sau khi app chủ động đọc Install Referrer (nếu API khả dụng), có thể thấy referrer params do campaign setup truyền. Phải parse schema allowlist, verify TTL/context, map tới **public campaign destination** hoặc redeem một **opaque short-lived claim** qua backend; không coi referrer URL là direct auth credential.

### 8.3. Tham số referral có thể chứa gì?

~~~text
utm_source=partner-a
utm_medium=paid
utm_campaign=dec-safety
campaign_code=field-safety
handoff_code=ONE_TIME_CODE_FROM_APPROVED_SERVER_IF_USED
~~~

Đây là **giả định hợp đồng**. Google Play trả referrer URL/string, **không tự hứa sẽ trả bất cứ custom param nào bạn đặt** khi campaign link/store không được cấu hình đúng. **handoff_code** nếu được dùng là capability nhạy cảm phải áp TTL/one use/auth policy; không gửi vào analytics hoặc log, và tránh chèn secret vào URL công khai/marketing links khi có lựa chọn an toàn hơn.

### 8.4. Client API sketch

~~~kotlin
val client = InstallReferrerClient.newBuilder(context).build()
client.startConnection(object : InstallReferrerStateListener {
    override fun onInstallReferrerSetupFinished(responseCode: Int) {
        if (responseCode != InstallReferrerClient.InstallReferrerResponse.OK) {
            client.endConnection()
            return
        }
        try {
            val details = client.installReferrer
            // Pass only sanitized, bounded data to a trusted parser.
            // Do NOT navigate to details.installReferrer as an arbitrary URL.
            val rawReferrer = details.installReferrer
            referralCoordinator.acceptCandidate(rawReferrer)
        } catch (e: Exception) {
            referralCoordinator.recordUnavailable()
        } finally {
            client.endConnection()
        }
    }

    override fun onInstallReferrerServiceDisconnected() {
        referralCoordinator.recordUnavailable()
    }
})
~~~

Đây là **Kotlin integration sketch**, cần import/dependency, define referralCoordinator, lifecycle/race management và cập nhật theo Play Install Referrer Client version. Raw referrer có thể chứa dữ liệu nhạy cảm: không log, không giữ toàn payload, validate/minimize ngay. Khi callback đến **sau UI bootstrap hoặc sau login**, routing state machine phải xử lý thứ tự đến khác nhau.

### 8.5. Tránh đọc/ghi nhiều lần sai mục đích

Referrer thường liên quan install attribution. Đừng mỗi lần app mở lại gán “new install” hoặc route lại campaign cũ. Có thể ghi **first_seen_result=handled/unavailable/invalid** trong store scoped, lưu **approved campaign code**/one-time state có TTL nếu cần trải nghiệm, và tránh giữ toàn referrer string/personal identifiers.

### 8.6. Giới hạn độ tin cậy

Install Referrer không chứng minh user đã xem landing, thật sự hoàn tất conversion nghiệp vụ hay thuộc tenant có quyền. Một campaign attribution có thể bị click spam/fraud; referrer không phải anti-fraud oracle và không thay server-side verification. Google Play availability, timestamp granularity và SDK behavior phải được test trên thiết bị/cửa hàng thật.

## 9. Sau cài đặt Android: từ web click tới màn hình đích

### 9.1. Ví dụ funnel có tách bước

~~~mermaid
sequenceDiagram
    actor User
    participant Web as Campaign website
    participant Play as Google Play
    participant App as Android first launch
    participant API as Safe handoff resolver
    User->>Web: Tap HTTPS campaign link
    Web-->>User: Landing + optional store choice
    User->>Play: Open Play listing with approved referrer
    User->>Play: Install app
    User->>App: Launch after install
    App->>Play: Read Install Referrer if available
    Play-->>App: Referrer metadata or unavailable
    App->>App: Parse allowlist + bound TTL
    App->>API: Optional redeem opaque claim
    API-->>App: Approved route hint or denied
    App-->>User: Auth/ACL gate then destination or fallback
~~~

**Mũi tên Play→App không phải callback tự có ở mọi máy**; chỉ có khi app gọi supported API và nhận dữ liệu. Link deferred là **user experience flow** được xây dựng, không phải một tính năng routing mặc định của mọi Android OS.

### 9.2. Thứ tự ưu tiên các nguồn đích

Một chính sách có thể là: **explicit fresh link user vừa nhấp trong app** ưu tiên hơn **deferred install hint cũ**, sau đó là **saved pending destination thuộc current session**, cuối là **Home**. Nhưng một auth callback sau login phải giữ route intent thuộc login flow hiện tại; không cho Install Referrer đến muộn override màn user đang tương tác. Phải define deterministic precedence.

### 9.3. TTL và điều kiện mất hiệu lực

Ví dụ marketing campaign public cho phép pending hint **24 giờ sau first open**; đây là **policy giả định**, không là Play API TTL. Nếu referral link hết chiến dịch, user đã chọn Home, đã từ chối consent hoặc route bị retracted, app drop hint; không mở màn bất ngờ vào ngày hôm sau. Những claims có giá trị/ưu đãi cần TTL ngắn hơn và server one-time checks.

### 9.4. Không cài từ Google Play

Nếu app cài qua enterprise MDM, OEM store, APK sideload hoặc môi trường không có Play, API có thể unavailable. App phải **mở Home/landing bình thường**, không crash hoặc block onboarding chờ referrer. Attribution có thể là **UNATTRIBUTED/UNSUPPORTED**, không gán organic chắc chắn khi thiếu dữ liệu.

### 9.5. User đã cài thì không phải install-referrer flow

Nếu link đến app đã cài và App Links verified, xử lý **direct link intent** thay vì đọc referrer cũ để override. Reinstall/clear app data/restore backup có thể làm attribution state phức tạp; không dựa một flag local duy nhất để suy một người dùng “new install”.

### 9.6. Kiểm theo release signing thật

Trong Play App Signing, verified App Link certificate fingerprint thường lấy từ **app signing cert**, khác **upload cert**. Debug APK local có fingerprint khác; nếu test direct link bằng debug build, cấu hình assetlinks cho debug/test host phù hợp, không cho phép debug cert trên production domain ngoài policy. Luồng Play Install Referrer nên được kiểm qua **internal test track/approved test environment** với Play Store thật khi cần end-to-end.

## 10. iOS Universal Links: AASA, entitlement và scene lifecycle

### 10.1. Universal Links là liên kết hai chiều

iOS cần **Associated Domains entitlement** trong signed app, ví dụ **applinks:go.fieldnotes.example**, và website phục vụ **apple-app-site-association (AASA)** mô tả app identity/path rules. Khi app chưa cài, HTTPS URL được xử lý bởi browser/website; **không có bảo đảm OS sẽ đưa URL đó trở lại app sau App Store install**.

### 10.2. iOS entitlement và AASA ví dụ

~~~text
Associated Domains:
    applinks:go.fieldnotes.example

App Bundle ID:
    com.example.fieldnotes

Team/App ID prefix:
    REAL_VERIFIED_PREFIX_REQUIRED
~~~

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": [
          "TEAMORPREFIXPLACEHOLDER.com.example.fieldnotes"
        ],
        "components": [
          {
            "/": "/campaign/*",
            "comment": "Public campaign routes"
          },
          {
            "/": "/work-orders/*",
            "comment": "Authorized work-order views"
          }
        ]
      }
    ]
  }
}
~~~

Đây là JSON fixture theo cấu trúc AASA hiện đại, **không** thay thế việc xác minh schema trên OS mục tiêu và team/App ID prefix thật. Domain là **.example** nên không thể coi association đã tồn tại. Khi triển khai thật, HTTPS certificate hợp lệ, endpoint AASA tại đường dẫn Apple chấp nhận và content type/redirect policy cần được kiểm trên hệ thống thật.

### 10.3. UIKit scene: cold và warm có điểm nhận khác nhau

Apple mô tả: với app dùng Scenes, khi cold-start từ Universal Link, iOS có thể cung cấp **NSUserActivity** qua **scene(_:willConnectTo:options:)**; khi app đang chạy/suspended, callback **scene(_:continue:)**. Đừng chỉ implement onContinue rồi cho rằng cold start đã test. AppDelegate-only flows phụ thuộc UIKit/scene configuration thực tế.

### 10.4. UIKit Swift sketch

~~~swift
import UIKit

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(
        _ scene: UIScene,
        willConnectTo session: UISceneSession,
        options connectionOptions: UIScene.ConnectionOptions
    ) {
        for activity in connectionOptions.userActivities {
            accept(activity)
        }
    }

    func scene(
        _ scene: UIScene,
        continue userActivity: NSUserActivity
    ) {
        accept(userActivity)
    }

    private func accept(_ activity: NSUserActivity) {
        guard activity.activityType == NSUserActivityTypeBrowsingWeb,
              let url = activity.webpageURL else { return }

        // Route ingress is central. No navigation until boot/auth ready.
        LinkCoordinator.shared.acceptCandidate(url, source: "UNIVERSAL_LINK")
    }
}
~~~

Đây là integration sketch, **LinkCoordinator** cần được định nghĩa; không giả app thực có Singleton phù hợp. Production code phải handle multiple scenes, URL inputs từ other sources, re-delivery và dedup. Không log raw URL; không tự điều hướng trước khi app container/secure session sẵn sàng.

### 10.5. SwiftUI onOpenURL

Với SwiftUI App lifecycle, **onOpenURL** là hook thường dùng nhận URL, nhưng state routing phải được share đúng phạm vi scene và auth state. Không cài onOpenURL ở nhiều View layers cùng navigate, khiến deep link được xử lý lặp. Dùng central coordinator và tests cold-start/scene restoration để kiểm thực tế thay vì chỉ kiểm một callback trong preview.

### 10.6. Khi Universal Link mở Safari

Safari có những lựa chọn user behavior như giữ website khi user đang duyệt cùng domain hoặc user đã chọn mở web; email/messenger WebViews cũng có đặc thù. Kiểm **domain association**, AASA path rules, app entitlement actual, app installation, OS/user choice, app scene callbacks và browser context. Không coi “mở Safari” luôn là lỗi code; web fallback phải vẫn hữu ích và an toàn.

## 11. iOS sau cài đặt: tránh hứa khôi phục URL không có căn cứ

### 11.1. Không có install referrer tương đương Play mặc định

Trên iOS, một URL Universal Link được nhấp khi app chưa cài **thường mở website**, còn App Store install diễn ra sau đó. App mới được cài không có API chung bảo đảm **đọc lại URL web click đã xảy ra trước cài**. Nếu sản phẩm cần đưa user tới campaign sau install, phải thiết kế **explicit handoff**, hoặc tích hợp provider có coverage/consent/limits được kiểm, cùng fallback.

### 11.2. Các chiến lược khôi phục được cân nhắc

| Cơ chế | Ưu điểm | Ranh giới |
|---|---|---|
| **Web landing rồi user đăng nhập** | Server có thể gắn pending intent với account được xác thực | Không auto-associate người vô danh nếu chưa login |
| **Email/link gửi lại sau cài** | User chủ động bấm URL khi app đã cài | Yêu cầu click lần nữa |
| **Short human-entered code** | Không cần fingerprint; dễ kiểm TTL | Có ma sát, phải chống brute force |
| **Opaque one-time claim** | Kiểm ở backend, có TTL/replay control | Không tự sang App Store; cần approved transfer |
| **Attribution/deferred-link provider** | Có thể hỗ trợ một số flows | Coverage/bias, SDK data collection, rules/consent |
| **Fallback campaign gallery** | Hoạt động khi không có deferred data | Không mở đúng đích cá nhân |

### 11.3. Không dùng clipboard/pasteboard âm thầm

Một số cách deferred link cũ dựa vào copy/pasteboard rồi đọc khi app mở. Đây là hành vi nhạy cảm về riêng tư, có thông báo hệ thống/UX/consent tùy iOS version. Không **silent clipboard scanning**, không dùng clipboard như backdoor để gắn người dùng qua app. Nếu cung cấp flow “Dán mã do bạn đã sao chép”, cần hành động rõ và xem xét luật/chính sách.

### 11.4. Fingerprinting không phải fallback hợp lệ

Không ghép IP, user agent, timezone, screen size, installed fonts, device model và precise timestamps thành device fingerprint để “khôi phục deferred URL” nếu user không được phép/vi phạm policy. Apple hạn chế fingerprinting và tracking; **AdAttributionKit postbacks** được thiết kế bảo vệ riêng tư và **không cung cấp per-user route restore token**.

### 11.5. Sau login là nơi khôi phục tốt hơn nếu có consent

Nếu user đã login trên web campaign và app login cùng account sau install, backend có thể hiển thị **một danh sách pending campaign intents có expiry và user control**, được lưu theo purpose và data retention đã review. Nhưng **account binding là dữ liệu cá nhân**: cần policy rõ, không tự chuyển cross-account invites hoặc tenant resources; backend vẫn kiểm từng route.

### 11.6. Fallback là yêu cầu sản phẩm, không là lỗi

Nếu iOS không có deferred handoff hoặc user không muốn tracking, app mở **Home hoặc public campaign landing** và cung cấp search/invite code/manual navigation. Marketing dashboard ghi **UNATTRIBUTED / DEFERRED_UNAVAILABLE**, không ép người dùng cho tracking để tiếp tục sử dụng app.

## 12. Đo attribution trên iOS: AdAttributionKit không phải deferred route

### 12.1. Attribution tổng hợp có mục đích khác

**AdAttributionKit** của Apple hỗ trợ đo hiệu quả quảng cáo/cài đặt/reengagement bằng postbacks có chữ ký và cơ chế bảo vệ riêng tư. Theo Apple, postback không chứa user/device-specific data, một số fields bị hạn chế bởi crowd anonymity/privacy thresholds. Đây là **tín hiệu quy đổi chiến dịch**, không phải API “trả lại deep link user vừa nhấp trước khi cài”.

### 12.2. SKAdNetwork và AdAttributionKit

AdAttributionKit phát triển cơ chế attribution riêng tư của Apple, có liên hệ/tương thích với SKAdNetwork theo OS/provider. Cần đọc tài liệu API hiện hành về **eligibility, conversion windows, postback tiers, testing và setup**. Không giả cả hai API trả per-install user IDs hoặc có thể gắn trực tiếp từng postback vào CRM account.

### 12.3. Phân biệt Apple Ads campaigns

Apple Ads/App Store Connect reporting, AdAttributionKit postbacks và campaign UTM trên website có **scope, windows và reporting granularity** khác nhau. Một lượt nhấp vào email không nhất thiết có một ad attribution postback, và một postback cài đặt không nhất thiết ghi destination. Định nghĩa **channel/campaign source of truth** cho từng dashboard trước khi so hiệu quả.

### 12.4. Privacy thresholds và delayed postbacks

Tùy phiên bản API và quy tắc Apple, postbacks có thể trễ và không có đủ chi tiết campaign nếu thiếu ngưỡng riêng tư. Không đổ UNATTRIBUTED vào paid campaign hoặc coi delayed report là conversion mới đúng ngày nhận. Reporting cần **conversion window, event time/received time và data freshness**.

### 12.5. ATT, tracking và deferred link SDK

Nếu vendor muốn dùng cross-app tracking, IDFA hoặc ghép identifiers để attribution, phải đánh giá **App Tracking Transparency và Apple user privacy rules**, cũng như luật áp dụng. Việc AdAttributionKit có thể hoạt động không cần prompt ATT theo cách Apple quy định **không miễn** nghĩa vụ cho các SDK tracking khác. Không dùng một consent popup chung để hợp thức hóa fingerprinting hoặc gửi user data không cần thiết.

### 12.6. Một mô hình đo hai lớp

- **Lớp chiến dịch aggregate:** click counts từ web sau lọc bot + provider-attributed installs/conversions theo source/window.
- **Lớp điều hướng trải nghiệm:** route accepted, auth gate, destination opened trên app trong scope/privacy đã duyệt.
- **Tuyệt đối không ép join hai lớp bằng universal device fingerprint** để có “100% match”; báo coverage/methodology và unknown.

## 13. Deferred-link providers: chọn trên năng lực thật và kế hoạch ngừng hỗ trợ

### 13.1. Đánh giá provider theo từng nền tảng

Một provider quảng cáo có thể hứa “deferred deep link 100%”, nhưng cần kiểm **test matrix trên iOS/Android OS versions, Play/non-Play installs, App Store install, private browsing, email scanner, browsers/WebViews, account changes, opt-out**. Thêm SDK mới có privacy, pricing, uptime, data recipients và lock-in risk.

### 13.2. Firebase Dynamic Links đã deprecated

**Firebase Dynamic Links (FDL) không nên dùng cho dự án mới.** FAQ chính thức mà tài liệu này tham khảo tại thời điểm soạn có thông tin shutdown **ngày 11/01/2027**, trong khi một số trang SDK/cached/localized guidance cũ còn ghi **25/08/2025**. Vì có sự chênh lệch trong tài liệu công bố, hãy **kiểm FAQ chính thức trực tiếp tại thời điểm triển khai** và triển khai kế hoạch migration, không giả mọi old FDL link sẽ hoạt động lâu dài. Không chuyển một bài học mới thành dependency mới của hệ thống đã được thông báo sunset.

### 13.3. Không thay FDL bằng redirect tùy ý rồi nói tương đương

FDL từng xử lý link creation, short links, attribution/deferred flows và routing theo SDK/OS. Chỉ thay short URL thành HTTP 302 có thể **mất post-install context**, iOS handler integration, SDK attribution hoặc campaign reporting. Migration cần inventory links đã phát, destination mappings, domain ownership, fallback behavior, testing và measurement continuity.

### 13.4. Requirements để chọn một vendor

| Tiêu chí | Câu hỏi kiểm chứng |
|---|---|
| Platform support | Android/iOS versions, Play/App Store/non-store, React Native/KMP? |
| Deferred behavior | Có hoạt động sau install không, qua cơ chế nào, đâu là fallback? |
| Privacy | Thu IP, device IDs, click fingerprints, advertising identifiers? |
| Consent | Auto-SDK init có gửi dữ liệu trước khi user quyết định không? |
| Security | Có signed handoff, TTL, one-use, redirect allowlist, audit? |
| Data quality | Click fraud filtering, attribution windows, dedup, reporting lag? |
| Operational | SLA, event export, ability to delete, outage/kill switch? |
| Lock-in | Có thể chuyển sang own domain với link compatibility không? |
| App links | Domain setup AASA/assetlinks và signing identities? |
| Commercial | Hạn chế volume, pricing, data residency, subprocessors? |

### 13.5. Dùng domain sở hữu và link contract độc lập

Giữ canonical **go.fieldnotes.example** do công ty quản lý, có route contract version và fallback. Vendor có thể xử lý attribution/handoff phía sau nhưng **đừng để hàng triệu email/QR codes trỏ thẳng vào một domain mà bạn không có quyền duy trì** nếu risk cao. Chuyển provider cần chuẩn bị transfer/mapping, không hứa có thể chuyển mọi domain do vendor cấp.

### 13.6. Vendor failures phải graceful

Nếu vendor SDK khởi tạo lỗi, timeout hoặc app offline, app vẫn mở/đăng nhập/lưu phiếu được. Nếu delayed response tới sau khi user đã mở route khác, không tự nhảy màn. Logging chỉ dùng reason codes; không upload full campaign URL/token để debug vendor.

## 14. Website landing, store handoff và kênh marketing

### 14.1. Thiết kế web-first fallback

Một HTTPS campaign URL nên có trang web hữu dụng cho chưa cài app: nội dung chiến dịch, mô tả CTA, hướng dẫn cài nếu muốn, legal/privacy notice, nút mở app khi installed và đường tới nội dung web tương đương nếu được phép. Không tạo trang trắng chỉ redirect vào store để người dùng gặp dead-end khi thiết bị không hỗ trợ.

### 14.2. Click được tạo bởi bot/email prefetch

Email security scanner và link unfurl bots có thể GET URL trước người dùng. Hãy phân biệt **HTTP request, human intent, app open và meaningful conversion**; không ghi “campaign clicked by user” từ tất cả requests mà không có bot/quality filtering. Càng không redeem one-time claim/token trên GET preview.

### 14.3. In-app browser và external browser

Instagram, social apps, CRM email clients và enterprise messenger có thể mở web trong WebView hoặc embedded browser. App Links/Universal Links không luôn được handoff tự động theo mọi môi trường; cung cấp **Open in browser/app** guidance không gian dối, fallback web có thể hoàn tất workflow an toàn. Test từng top channel thực tế, không chỉ Chrome/Safari direct URL paste.

### 14.4. QR codes, NFC và offline print

Một QR code có thể sống nhiều năm, người quét dùng mạng yếu/không app. Đặt URL HTTPS lâu bền có campaign code ít nhạy cảm, web fallback; không encode JWT/phiếu khách/tên nhân viên/GPS. Nếu nội dung QR yêu cầu auth, hiển thị login rồi kiểm quyền, không tự mở resource chỉ vì QR nhìn “chính thức”.

### 14.5. Không dùng store URL như deep link contract

Google Play/App Store product page URLs có tác dụng đưa tới store, không đồng nhất với **HTTPS universal app route**. Nếu user đã cài app, nên ưu tiên canonical App/Universal Links. Nếu chưa cài, store journey và deferred handoff phụ thuộc mechanisms; UX cần phân biệt.

### 14.6. Localization và analytics

Nếu campaign landing có đa ngôn ngữ, thêm locale trong **web content/navigation state có kiểm soát**, không gắn ngôn ngữ/region exact kèm device identity vào every attribution event. UTM codes giữ canonical stable across translations; đừng tạo campaign IDs mới theo từng chuỗi dịch trừ khi mô hình báo cáo yêu cầu.

## 15. Router state machine: điều hướng chỉ sau bootstrap, auth và ACL

### 15.1. Trạng thái tường minh

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> INVALID: scheme/host/path invalid
    RECEIVED --> VALIDATED: allowlisted route
    VALIDATED --> WAIT_BOOT: app not initialized
    WAIT_BOOT --> WAIT_AUTH: app initialized, auth unresolved
    WAIT_AUTH --> LOGIN: no authenticated session
    WAIT_AUTH --> CHECK_ACL: authenticated
    LOGIN --> CHECK_ACL: login succeeds
    LOGIN --> CANCELLED: user cancels
    CHECK_ACL --> DENIED: resource unauthorized
    CHECK_ACL --> EXPIRED: TTL/claim expired
    CHECK_ACL --> READY: authorized route
    READY --> CONSUMED: navigate once and confirm
    INVALID --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
~~~

Nếu route là **public campaign landing**, CHECK_ACL có thể quyết định PUBLIC_ALLOWED mà không yêu cầu login. Nếu là private work order, phải gọi backend/resolver/tenant-aware cache. State machine này là mô hình học tập, **không là source code chạy trực tiếp**.

### 15.2. Thứ tự đúng để tránh race

1. Ingress nhận URL/approved deferred hint.
2. Validate syntax/host/path/version/expiry; bỏ raw secret fields.
3. Gắn request với **navigation epoch** hoặc queue item tạm để tránh reentrant handling.
4. Đợi app initialization và navigation host ready.
5. Resolve auth state; nếu chưa login, giữ safe pending route.
6. Sau auth, xác minh user/tenant ACL mới, không trust prior cached identity.
7. Mở một destination hoặc fallback; đánh CONSUMED.
8. Xóa pending sensitive state, ghi limited outcome telemetry nếu được phép.

### 15.3. Precedence khi nhiều links tới cùng lúc

Nếu user nhấp **link A**, đang login, rồi chủ động nhấp **link B**, sản phẩm phải chọn policy: **latest explicit click wins** hoặc **queue prompts user**. Đừng cho delayed provider deferred callback của A override B. Ghi precedence trong tests; không giả “last callback wins” luôn là user intent.

### 15.4. Không lưu raw URI quá lâu

Pending state chỉ cần **typed route intent + source enum + createdAt + expiryAt + safe campaign code**. Nếu có sensitive claim, lưu bằng secure storage hoặc backend-bound opaque reference và TTL cực ngắn; không copy claim code vào analytics, crash breadcrumbs, saved state, SharedPreferences/UserDefaults plaintext. Auth state phải thuộc secure identity service riêng.

### 15.5. Reentrancy và consume-once

Hai callbacks có thể nhận cùng URL: Activity intent cùng Navigation API, iOS scene cùng SwiftUI onOpenURL, SDK deferred callback sau handoff. Một **single-threaded queue/mutex/actor** hoặc reducer đảm bảo exactly-once **navigation side effect per accepted pending item**, không cố đạt exactly-once network delivery từ mọi provider. Server mutations phải idempotent độc lập.

### 15.6. Lỗi phải có đường thoát

Nếu link hết hạn, user denied, app chưa update route, server offline hoặc vendor không trả deferred payload, show **explicit error/fallback** với khả năng quay Home, cập nhật app, mở website, thử lại khi mạng có. Không giữ spinner vô hạn hoặc tự mở đích khác không có user intent.

## 16. Pending intent và process death: giữ điều cần giữ, xóa điều cần xóa

### 16.1. Phạm vi lưu state

Có ba lớp trạng thái: **UI transient** (không cần sau process death), **pending route có TTL** (có thể lưu nếu không nhạy cảm) và **session/secret** (phải ở auth/secure storage, không thuộc analytics). Đừng serialize raw URL vào savedInstanceState nếu URL có claim token. Dùng **typed sanitized intent** với version, source enum, route key, createdAt và expiryAt, không giữ campaign analytics ID gắn người dùng vô hạn.

### 16.2. Ví dụ Kotlin state không chứa user content

~~~kotlin
enum class PendingKind { PUBLIC_CAMPAIGN, WORK_ORDER }
enum class PendingSource { APP_LINK, INSTALL_REFERRER, USER_REOPEN }
enum class PendingStatus { WAIT_BOOT, WAIT_AUTH, WAIT_ACL, READY, CONSUMED }

data class PendingDestination(
    val routeKind: PendingKind,
    val routeKey: String,       // bounded, allowlisted by kind
    val source: PendingSource,
    val createdAtUtcMillis: Long,
    val expiresAtUtcMillis: Long,
    val contractVersion: Int,
    val status: PendingStatus
)

fun isExpired(nowUtcMillis: Long, pending: PendingDestination) =
    nowUtcMillis >= pending.expiresAtUtcMillis
~~~

Đây là **domain model**, chưa bao gồm security validation/atomic persistence. routeKey của private work order là business identifier; phải xử lý theo privacy threat model, tránh đẩy vào analytics hoặc backup. Nếu không cần giữ sau process death, ưu tiên memory. Nếu cần persist, dùng app-private storage có encryption/TTL/consumption flags phù hợp.

### 16.3. Time-based expiry và clock skew

Trên client, wall clock có thể bị user thay đổi; với **claim token có quyền lợi**, expiry và one-time use phải được **server** quyết định, không chỉ kiểm Date() trên thiết bị. Client TTL dùng để ẩn prompt cũ/UX; server token vẫn có expiration, replay protection và binding phù hợp.

### 16.4. Account switch và tenant boundary

Pending private route cần resolve theo **current authenticated principal**. Khi USER-A logout, xóa A’s cached work orders và không giữ một ready-to-render screen cho B. Nếu pending invite public có thể giữ theo policy để B tự chọn, vẫn phải hiển thị preview an toàn và kiểm quyền. Không tự gắn pending destination của A vào B chỉ vì thiết bị không đổi.

### 16.5. User cancel/ignore có ý nghĩa

Nếu user dismisses “Continue to Field Safety?”, route chuyển **CANCELLED/CONSUMED** (theo semantics) và không nổi lên lại mỗi khi Activity restart. Nếu next cold launch vẫn còn old Install Referrer, không lấy lại để override user choice.

### 16.6. Atomic consume để tránh double navigate

Reducer nên chuyển READY→CONSUMED trước/đồng thời dispatch navigation theo model test được, và idempotent UI navigation. Nếu system process death ngay trước render, có tradeoff between duplicate và lost navigation; define recovery semantics: app có thể hỏi user “Tiếp tục đường dẫn trước?” thay vì tự thực hiện action nhạy cảm. **Không hứa exactly-once external effect chỉ bằng flag local**.

## 17. Login, token refresh và OAuth redirect không được cướp pending route

### 17.1. Hành trình authenticated/private

~~~mermaid
sequenceDiagram
    actor User
    participant App as FieldNotes router
    participant Auth as Login service
    participant API as Work order API
    User->>App: Open private work-order link
    App->>App: Validate URL and hold typed route
    App-->>User: Ask login (no private content shown)
    User->>Auth: Authenticate
    Auth-->>App: Auth result via verified callback
    App->>API: GET resource under current user and tenant
    API-->>App: Authorized resource OR 403/404
    App-->>User: Open authorized view OR denied fallback
    App->>App: Consume and clear pending route
~~~

### 17.2. Authentication callback khác campaign deep link

OAuth/OIDC redirect có **state/nonce/PKCE** và approved redirect URI (custom scheme/universal link tùy client design), không được đưa callback URL vào general marketing route parser rồi navigate bừa. Nếu app dùng cùng host, phân tách **/oauth/callback** với **/campaign/** và validate state. Không gửi auth code, state hay tokens vào marketing SDK.

### 17.3. Đăng nhập thất bại hoặc bị cancel

Giữ pending route đến TTL hợp lý khi user chủ động retry, nhưng **không khóa app** trong login loop. Cho Back/Home, clear pending on cancel, nhận link mới đúng precedence. Khi 2FA/SSO mất nhiều phút, UI nên hiển thị rõ đang tiếp tục đích nào bằng tên công khai, **không lộ dữ liệu phiếu trước login**.

### 17.4. Account mismatch: có thể yêu cầu chọn tài khoản

Ví dụ link trong email công ty A được mở trên thiết bị có user B. Sau login B, backend 403. App nên nói “Bạn không có quyền truy cập hoặc tài nguyên không tồn tại” (tránh enumerate), cho đổi account hoặc Home theo UX policy. Không tự xuất note/ảnh cached của user A vì link có route key.

### 17.5. SSO và external browser state

Đăng nhập SSO thường chuyển app→browser→app. Nếu auth callback và pending campaign link cùng đến qua OS, router cần **tách channel**, kiểm OAuth state before login completion rồi mới resume campaign. Session cookies trong browser và app tokens không nhất thiết shared; không giả login web là app đã authenticated.

### 17.6. Đếm conversion sau khi user thực sự đạt outcome

Một **auth_completed** không bằng **destination_opened** và càng không là “work order completed”. Nếu campaign KPI là “user mở tài liệu hướng dẫn”, ghi **render confirmed after auth+ACL** với route enum (không note ID), event dedup phù hợp; đừng ghi conversion ngay khi login callback trả success.

## 18. Cold-start test: process bị tắt hoàn toàn, link vẫn phải định tuyến đúng

### 18.1. Cold-start có ba bước

1. OS handoff verified URL tới Activity/Scene.
2. App bootstrap đọc config, local auth state, DB/storage và tạo navigation root.
3. Router giải pending route sau khi auth/ACL ready.

Một test chỉ gọi unit function parse URL **không bao phủ launch sequencing**. Cần end-to-end test bằng thiết bị/emulator/simulator thật hoặc test harness đáng tin với process killed.

### 18.2. Android test scenarios

~~~text
Given:
  Android release/test build with App Links verified.
  App process stopped; persisted login session valid.
When:
  User taps https://go.fieldnotes.example/campaign/field-safety
Then:
  Activity receives link at cold launch.
  Router validates URL; bootstrap completes.
  Exactly one campaign destination is rendered.
  No user content/URL secrets are sent to analytics.
  Back button follows defined task/navigation policy.

Repeat:
  Login absent -> login -> destination.
  Activity recreated -> not duplicate navigation.
  New link while app warm -> new intended route once.
~~~

**adb force-stop** có tác động đặc biệt lên background behaviors; khi test exact user click handoff, kiểm lại việc OS cho phép launch app từ link sau force-stop và có thể dùng process kill theo test policy. Không coi mọi test harness cold-state như nhau.

### 18.3. iOS test scenarios

Với UIKit Scene-based app, test **scene(_:willConnectTo:options:)** sau app không chạy, và **scene(_:continue:)** khi foreground/suspended. Với SwiftUI, test **onOpenURL** cold/warm theo app lifecycle thực. Kiểm link xuất phát từ Safari/email/messenger (nếu được hỗ trợ), trạng thái user web preference và association cache. **Simulator thành công chưa đảm bảo thiết bị TestFlight signing/domain hoạt động**.

### 18.4. Splash screen và navigation readiness

Cold launch có thể hiển thị splash rồi Home trong khi router đang loading. UI nên **giữ skeleton/loading state** và sau đó mở đúng route; không fire analytics screen_view Home khi chưa thực sự xuất hiện. Nếu auth refresh thất bại, route chuyển WAIT_AUTH chứ không rơi mất.

### 18.5. Không double-count do recomposition

Jetpack Compose và SwiftUI có thể re-render view nhiều lần. **Link accepted** phải được ghi ở state transition, **destination displayed** được ghi theo logical navigation completion, không trong body của composable/View init mà có thể chạy nhiều lần. Đo idempotent counters qua test recreation.

### 18.6. Điều kiện thành công và thất bại

PASS khi **OS handoff verified**, route normalized/allowed, bootstrap + auth/ACL đúng, render đúng một lần, pending consumed, và fallback thỏa UX khi không được route. FAIL khi app mở Home và bỏ route, duplicate navigation, stale login data, crash/unbounded wait, leak PII/authorization hoặc sai đích.

## 19. Test sau cài đặt: Android Play so với iOS App Store

### 19.1. Không gom một test “after install” cho cả hai OS

Android Play có thể cung cấp Install Referrer; iOS App Store **không tương đương**. Viết test plans **platform-specific** với xác suất/coverage rõ. Cả hai cần chứng minh fallback khi không có deferred hint; đừng tạo test luôn mock handoff success rồi tưởng first-open thực tế được bảo đảm.

### 19.2. Android Play test protocol

1. Dùng **test campaign và internal testing build có package/signing đúng**.
2. Mở HTTPS link trên thiết bị sạch/test environment.
3. Xác nhận website/store journey, consent notice và Play listing.
4. Cài qua **Google Play**, không sideload để test Play-specific attribution.
5. First launch, app gọi Install Referrer **nếu API available**.
6. Kiểm referrer được parse allowlist, timestamps/source scoped đúng, không lấy auth claims tùy ý.
7. Nếu campaign public hợp lệ, show destination; nếu yêu cầu auth, giữ pending.
8. Reopen app không route lại referral cũ.
9. Negative test: API unavailable, malformed referrer, expired campaign, duplicated callback, wrong store.
10. Kiểm analytics counts đã dedup, không chứa raw referrer/secret.

### 19.3. iOS App Store test protocol

1. Mở campaign HTTPS trên thiết bị **chưa cài app**.
2. Xác nhận website fallback; nếu có store CTA, tới App Store.
3. Cài app qua App Store/TestFlight theo approved test setup; ghi rõ kênh.
4. First launch: **không giả có original URL** nếu không có approved provider/explicit handoff.
5. Nếu user được chọn “Nhập mã tiếp tục” hoặc login web→app, kiểm redeem token TTL/auth.
6. Nếu không có handoff, Home/campaign gallery fallback vẫn hoạt động.
7. Một lần user click lại HTTPS sau cài phải mở Universal Link đúng.
8. Kiểm session, logout, account switch và invalid/expired claim.
9. Kiểm user không bật tracking vẫn dùng app được; đo attribution theo privacy allowed.
10. Kiểm click/installs conversion reports ở đúng source/window, không ép 1:1 user mapping.

### 19.4. Thiết bị đã từng cài ứng dụng

iOS App Store restore/redownload và Android reinstall có thể ảnh hưởng state/attribution. Test **fresh install, reinstall, app data cleared, backup restore** tách biệt; không gán “new user” chỉ vì app process không có local flag. Các store/provider semantics có thể khác theo account/device.

### 19.5. Hạn chế thử nghiệm của emulator/simulator

Play Install Referrer cần Play Store/Play account phù hợp và valid campaign flow; emulator AOSP hoặc sideload không chứng minh end-to-end. iOS Simulator có thể không phản ánh hoàn toàn App Store install, Apple Ads attribution hay Safari user choice. Dùng device-based tests cho các gates xác nhận trước campaign launch.

### 19.6. Kết quả được chấp nhận

Với deferred handoff **UNAVAILABLE**, **PASS** nếu fallback được thiết kế rõ và attribution marked unknown, không crash/navigate sai/thu thiết bị trái chính sách. Với deferred handoff **AVAILABLE**, **PASS** khi intent đúng được backend validate, route safe và consumed một lần. Nếu provider chỉ có attribution aggregate, không test như API route restore.

## 20. Bài kiểm sau đăng nhập: giữ route nhưng không giữ quyền cũ

### 20.1. Case đang logged out

- Nhấp link tới work-order test thuộc tenant A.
- Router validate shape, đưa user tới login; **không load cached private content**.
- Login user A thành công; backend ACL allow; đúng work-order view mở một lần.
- Analytics có thể ghi route family + outcome, **không gửi work-order ID**.

### 20.2. Case đăng nhập tài khoản sai

- Link tới work-order tenant A, nhưng login user B.
- Backend trả denied; app không đọc/cache/render A.
- App cung cấp “chọn tài khoản khác”/Home theo UX policy.
- Không gắn campaign conversion **destination_opened** cho denied case.

### 20.3. Case đổi tài khoản giữa bootstrap và ACL

Nếu pending link nhận trong lúc session A đang refresh nhưng user logout/login B, mọi ACL request thuộc A phải bị cancel/ignored nếu response về sau, và route được kiểm lại với B. Sử dụng **auth session epoch** hoặc current principal check trước render; không chấp nhận stale asynchronous success.

### 20.4. Case nhiều link và login callback

Người dùng nhấp link A → login đang diễn ra → nhấp link B → SSO callback. Router phải dùng deterministic precedence, không nhầm auth callback state với campaign, không mở A sau khi B là latest intent (nếu policy quy định latest wins). Phải có tests khi callback thứ tự đảo ngược.

### 20.5. Case offline và cache

Nếu tài nguyên private đã được phép cache offline, cần kiểm **session/tenant ownership** và local authorization policy trước render. Nếu chưa xác nhận được quyền B vào tenant A, không mở dữ liệu A chỉ vì note ID có trong DB. Với public campaign route, có thể show cached landing nếu an toàn và stale label phù hợp.

### 20.6. Case login cancel và TTL

Nếu user cancel login, pending route không được cưỡng bức hiển thị lại vô hạn; nếu TTL hết trước khi login, show expired/fallback và yêu cầu click lại. Khi login xảy ra sau TTL, không tự mở stale destination. Test cho cả UI Cancel và auth provider error/callback timeout.

## 21. Event funnel cho chiến dịch: event nào và mẫu số nào?

### 21.1. Đặt tên theo bằng chứng đã quan sát

| Event/metric | Định nghĩa | Ghi chú nguồn |
|---|---|---|
| **link_request_received** | Web endpoint nhận request | Có bot/prefetch, chưa chắc human click |
| **qualified_click** | Request qua rules lọc bot/quality | Không chứng minh app opened |
| **web_landing_rendered** | Web client xác nhận render (khi permitted) | Có adblock/JS limitations |
| **store_outbound_selected** | User chủ động nhấp store CTA | Không bằng install |
| **install_attributed** | Provider gán install cho campaign | Theo methodology/window riêng |
| **app_link_received** | App nhận URL và valid scheme/host | Không bằng route authorized |
| **deferred_hint_available** | App nhận approved deferred candidate | Không tự bảo đảm valid claim |
| **auth_completed** | Auth provider xác nhận session | Không bằng destination rendered |
| **route_authorized** | Backend/current tenant ACL allow | Không bằng view đã xuất hiện |
| **destination_rendered** | UI hoàn tất hiển thị đích | Đếm logical destination, không note content |
| **campaign_goal_completed** | Domain action thực sự hoàn thành | Server authoritative khi có mutation |

**Không nhất thiết thu tất cả event**. Chỉ chọn các điểm đủ cho quyết định đã phê duyệt; với private route có thể aggregate outcome theo route family, không cần user/tenant IDs.

### 21.2. Hai funnel độc lập

**Funnel acquisition:** qualified_click → store_outbound → provider-attributed installs → first_open_observed. Những hệ nguồn này có mẫu số/attribution windows/consent khác nhau, nên không nhất thiết tạo được deterministic per-click sequence.

**Funnel deep link experience:** valid app_link_received → route_resolved → destination_rendered hoặc denied/expired/login_pending. Funnel này chỉ tính **app đã nhận link trong eligible contexts**, không gồm tất cả web visitors.

### 21.3. Các tỷ lệ thường bị nhầm

\[
\text{RouteOpenRate}=
\frac{\text{unique authorized destination renders}}{\text{eligible validated link opens}}
\times100\%.
\]

\[
\text{ObservedDeferredRestoreRate}=
\frac{\text{unique first launches with valid restored destination}}{\text{eligible first launches in supported deferred flow}}
\times100\%.
\]

**Không** dùng denominator “all installs on iOS” cho một provider chỉ hỗ trợ subset iOS flow. Ghi rõ ai eligible, sampling, coverage, user choices và platform/version.

### 21.4. Denominator theo câu hỏi

- **CTR:** qualified clicks / eligible impressions theo phương pháp network; nếu impressions từ provider khác click source, cần annotation.
- **Install conversion:** attributed installs / qualified clicks theo attribution model và window, có uncertainty.
- **App open routing:** destination renders / accepted app link opens, tách login failures/auth denied.
- **Post-login completion:** authorized renders after auth / eligible pending routes that entered login.
- **Campaign goal conversion:** confirmed server business outcomes / eligible campaign entrants theo privacy/legal review.

### 21.5. Không ép funnel số học nếu sources không join

Một báo cáo có 800 web clicks, 300 provider-attributed installs và 240 first opens có thể đến từ **ba populations khác nhau**, không thể tự nói “240/800 chính là 30% click-to-activation của đúng những người đó” nếu không có cohort/window/methodology tương thích. Có thể tính **aggregate proxy rate 30%** và ghi rõ không có identity-level proof, nhưng đừng gắn causal attribution chắc chắn.

### 21.6. Chất lượng dữ liệu là một metric

Theo dõi số links invalid, router callback duplicates, provider referrer unavailable, scan/bot click fraction, SDK opted-out fraction, delayed postbacks, app-to-web fallback, missing provider data. Khi measurement quality giảm, dashboard nên có **DATA_INCOMPLETE/LOW_CONFIDENCE** thay vì điền zeros.

## 22. Attribution methodology và chống gian lận đo lường

### 22.1. First-touch, last-touch và provider modeling

**First touch** có thể gán lượt chuyển đổi cho nguồn đầu tiên trong lookback, **last touch** cho click hợp lệ gần nhất; các network/store có mô hình riêng và privacy limitations. Phải cố định attribution window/time zone/source và xử lý click spam. Một link chứa UTM không xác nhận nó là nguồn duy nhất khiến user cài app.

### 22.2. Lookback window và reporting lag

Nếu chọn **7 ngày sau qualified click** để phân tích website campaign (ví dụ nội bộ), cần ghi rõ policy; store provider postback có cửa sổ khác, có thể trễ. Không so daily installs từ network postback đến muộn với first opens hôm nay rồi kết luận backend hỏng. Sử dụng received_time và attributed_event_time đúng ngữ nghĩa, có cutoff và correction events.

### 22.3. Click flooding và prefetch

Một đối thủ/robot có thể bắn hàng nghìn GET đến campaign link, khiến CTR/attribution inflate. Email scanners có thể tạo link opens trước user thực. Dùng **bot filtering/rate limits/traffic quality** theo privacy-approved signals, không phải gắn invasive fingerprint cho mọi user. Đối với conversion nghiệp vụ, ưu tiên server-authenticated outcomes.

### 22.4. Install referrer spoof và campaign claims

Referrer/Utm string và client event đều có thể bị giả/tamper. Backend chỉ chấp nhận campaign **claim** có signature/opaque server record, TTL, one-time redemption, rate limit và risk review nếu có quyền lợi. Referrer chỉ là acquisition context, **không xác thực một khoản chiết khấu, quyền truy cập hay identity**.

### 22.5. Multi-touch không đòi join identity vô hạn

Nếu cần phân tích nhiều điểm chạm, ưu tiên platform privacy-preserving attribution/aggregates và hợp đồng xử lý rõ. Đừng gộp web cookies, device ID, email hashed, phone và in-app telemetry một cách mặc định để tính “full customer journey”. Consent/policy và measurement limitations quyết định khả năng join.

### 22.6. Exclusion và uncertainty

Một số users không nhấp link, install organic, click cross-device, dùng desktop rồi iOS, bật privacy blockers, bấm nhiều lần hay được store attribution nhưng không nhận deferred context. Báo **UNATTRIBUTED/UNDETERMINED** như trạng thái hợp lệ. Marketing không được “phân bổ cho đều 100%” để làm đẹp chart.

## 23. Backend link resolver và claim service an toàn

### 23.1. Kiến trúc nên tách hai mục đích

**Campaign router** có thể phân giải **public campaign_code** tới landing và ghi aggregate click counts. **Private destination resolver** xử lý **opaque claim/tài nguyên yêu cầu auth**, trả permitted route hoặc denied theo user/tenant. Không đưa raw private resource ID/claim token vào ad vendor chỉ để tracking.

### 23.2. Flow claim code

~~~mermaid
sequenceDiagram
    actor User
    participant Web as Landing website
    participant Claim as Claim service
    participant App as Mobile app
    participant ACL as Authz backend
    User->>Web: Choose Continue later
    Web->>Claim: Create scoped short-lived claim
    Claim-->>Web: Human-entered code / approved handoff
    User->>App: Enter or explicitly transfer code
    App->>Claim: Redeem code after auth
    Claim->>ACL: Validate principal, tenant, intent, TTL
    ACL-->>Claim: Approved route or denied
    Claim-->>App: Typed route / error
    App-->>User: Authorized view or fallback
~~~

Code đã được dùng phải không thể replay; **sử dụng GET link preview không tự redeem**. Nếu flow có consent/OTP, phải có rate limit và chống brute force cho short codes. Tự tạo code trên client mà server không kiểm one-use/TTL không đủ an toàn.

### 23.3. API hợp đồng minh họa

~~~json
{
  "claim_kind": "OPEN_PUBLIC_CAMPAIGN",
  "campaign_code": "dec-safety",
  "route_key": "field-safety",
  "expires_at_utc": "2026-12-16T08:00:00Z",
  "redeem_policy": "ONE_TIME_AFTER_USER_ACTION",
  "authorization_policy": "PUBLIC"
}
~~~

Đây là **claim metadata fixture**, không là token có thể sử dụng. Với private work order, không trả route_key trước auth nếu bản thân resource ID nhạy cảm; server có thể giữ mapping và chỉ trả sau ACL.

### 23.4. Không tạo open redirect

Nếu endpoint cho phép tham số **redirect_url**, chỉ sử dụng allowlisted canonical origins và route IDs, hoặc loại bỏ khỏi public API. Không chấp nhận https://evil.example từ query, không follow redirects nhiều cấp tới unknown host. Đối với store CTA, dùng package/app ID được cấu hình server-side, không để UTM quyết định URL store tùy ý.

### 23.5. Expiry, replay và idempotency

Một claim có thể hết hạn, revoked, đã redeem hoặc không thuộc account hiện tại. Backend cần atomic consume (idempotency theo client request nếu retry), audit tối thiểu và user-safe error. Nếu app offline không redeem được, không mặc định mở tài nguyên private từ cache cũ; có thể hiện “kết nối mạng để xác nhận”.

### 23.6. Tách click tracking khỏi authorization logs

Click analytics thường có retention/cohort và access roles khác security audit. Không copy token/code/resource IDs sang click tables hoặc third-party dashboards. Nếu cần incident review, giữ sanitized claim failure reasons, TTL và access-control evidence trong hệ thống bảo vệ riêng, không phải universal growth event stream.

## 24. Privacy, data minimization và SDK governance cho tăng trưởng

### 24.1. UTM cũng có thể chứa dữ liệu cá nhân nếu vận hành sai

UTM source/medium/campaign nên dùng **fixed codes**, không nhét user email, tên nhân viên, phone, work order ID, coupon token hoặc GPS vào utm_content. Một email link riêng cho user có thể tiết lộ identity qua server logs, browser history, third-party pixels. Tách audience segmentation khỏi raw link payload.

### 24.2. Link data flow inventory

| Điểm chạm | Có thể nhìn thấy | Kiểm soát |
|---|---|---|
| Email/SMS provider | URL + recipient | Không nhúng PII/secret; provider DPA |
| Browser/landing | Query, IP, referrer | URL sanitize, no unexpected scripts |
| Redirect/server/CDN | Raw request URL/headers | Log redaction, TTL, access |
| Play Install Referrer | Referral string/click timestamps | Client allowlist, no auth trust |
| iOS provider/ad network | Attribution postbacks/campaign IDs | Privacy rules, aggregation |
| Mobile app | Parsed route + pending intent | Typed schema, TTL, auth/ACL |
| SDK/analytics vendor | Selected events/identifiers | Consent, SDK audit, disable defaults |
| Business backend | Authenticated resource access | Tenant isolation, server authorization |

### 24.3. Apple App Privacy/ATT và Play Data safety

Nếu app/SDK thu **campaign clicks, device identifiers, ad IDs, deep link usage, referrer**, developer phải xác định dữ liệu được truyền off-device, có tracking/linkage không và khai báo đúng Apple App Privacy details/PrivacyInfo.xcprivacy/ATT (nếu áp dụng), Google Play Data safety và luật khu vực. Không coi Analytics SDK “free” là không thu dữ liệu. Đối với Google Play referrer, việc **API cung cấp dữ liệu** không tự cấp quyền gửi nó tới mọi bên thứ ba.

### 24.4. Attribution không được đòi quyền dư

Không yêu cầu contacts, background location, clipboard read hoặc device serial chỉ để biết campaign performance. Không ép người dùng bật advertising tracking mới cho phép mở nội dung app. Nếu user từ chối optional analytics/tracking, route vẫn phải hoạt động, report unknown attribution nếu cần.

### 24.5. Retention và right to deletion

Raw click/referrer data có thể chứa IP/URL; đặt retention ngắn và có purpose. Campaign-level aggregates có thể giữ lâu hơn theo policy nếu đã privacy reviewed. Khi user tắt optional analytics, app phải stop SDK auto-capture và purge queued events trong scope; server/vendor deletion theo legal/contract obligations. Không giữ raw deferred claim trong UserDefaults/SharedPreferences vô hạn.

### 24.6. Test mạng thật với canary giả

Chèn email giả và token giả (chỉ test strings) vào URL âm tính; capture **outgoing requests from actual Android+iOS builds** để chắc các analytics/crash SDK không tự upload URL nguyên bản hoặc advertising identifiers khi không cho phép. **Không dùng tài khoản khách thật** trong kiểm thử attribution và privacy. Có thể phải audit web tags/CDN logs chứ không chỉ mobile JSON.

## 25. Observability và runbook cho lỗi chiến dịch

### 25.1. Signals giúp phân biệt lỗi

~~~text
campaign_link_requests_total          (web, bot-filtered optional)
asset_association_verify_failures     (ops diagnostics)
app_link_ingress_accepted_total       (app, allowlisted)
app_link_ingress_rejected_total{reason}
install_referrer_unavailable_total    (Android supported flow only)
deferred_hint_valid_total             (scoped provider flow)
route_pending_auth_total
route_authorized_total
route_denied_total
destination_rendered_total
duplicate_callback_suppressed_total
privacy_schema_violation_total
~~~

Đây là **metric vocabulary đề xuất**, không là thực thi. Không gắn raw URL, work-order ID, user/tenant ID, exact click timestamp hoặc claim token vào labels. Các counts có denominators khác nhau và **không thể tùy ý gộp**.

### 25.2. Runbook theo triệu chứng

| Triệu chứng | Kiểm trước | Hành động |
|---|---|---|
| Android app không mở từ HTTPS | assetlinks/fingerprint/package/OS verification | Fix site/app identity |
| iOS luôn mở web | AASA/entitlement/path/user choice | Fix association, guide fallback |
| Cold launch bỏ route | Activity/scene initial callback, nav readiness | Central inbox/reducer test |
| Sau cài không có destination | Deferred API availability/provider/explicit handoff | Safe fallback, don't invent |
| Mở sai sau login | Pending precedence, session epoch, backend ACL | Block, security incident |
| Attribution click tăng đột biến | Email scanner/bot or retry duplicates | Bot filtering + uncertainty |
| Tỷ lệ route success giảm | Build cohort, callback duplication, auth errors | Hold campaign rollout, investigate |
| Collector event zero | SDK opt-out/ingest outage | Mark DATA_INCOMPLETE |
| User B thấy note A | Tenant cache/authz boundary | P0: stop risky behavior, incident |

### 25.3. Không dùng telemetry để tái tạo link nhạy cảm

Khi support báo “tôi nhấp link không mở”, không bắt user gửi raw signed invitation link/token vào ticket công khai. Có thể yêu cầu **route type, app build, OS, approximate time, anonymized error code** và test bằng synthetic links. Nếu cần link thật, dùng secure support channel có TTL/permission review.

### 25.4. Deployment thay đổi AASA/assetlinks cần canary

Thay website AASA/assetlinks có thể ảnh hưởng mọi release versions. Test **staging domain, release-signed internal build, OS version cohorts** trước cập nhật production. Domain association có caching; không tự nói rollout web change có hiệu lực ngay 100%. Giám sát lỗi open web/app và có rollback plan.

### 25.5. Campaign outage không được phá app nghiệp vụ

Nếu campaign resolver/attribution SDK down, user vẫn phải login, mở Home, lưu phiếu và sync offline. Campaign link có thể show friendly fallback; **không block main app bootstrap chờ attribution callback vô hạn**. Khi khôi phục, không replay stale routes đã expired/consumed.

### 25.6. Postmortem phải trả lời cả câu hỏi riêng tư

Một incident không chỉ xem drop-off funnel mà còn xem liệu redirects/logs/sdk có lộ user IDs/claim tokens, liệu cached pending routes cross-account, hay retention quá dài. Cải tiến có thể là **bỏ bớt tracking fields** chứ không phải thêm mọi event để “có dữ liệu hơn”.

## 26. Ma trận 60 ca kiểm thử link và chiến dịch

Danh sách này là **test plan**, không phải log đã chạy 60 tests. Mỗi ca cần **Test ID, platform/OS, app build/signing, initial app state, input link fixture, expected route, observed route, analytics expected/observed, result PASS/FAIL/BLOCKED/NOT_RUN và evidence**. Khi test backend authorization, dùng users/tenants giả định, không dùng phiếu khách thật. **End-to-end Play/App Store tests phải có môi trường phân phối thật tương ứng**, không coi fixture simulator là provider receipt.

### 26.1. Direct link, verified domain và cold/warm startup — D01–D20

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **D01** | Android release App Link đúng manifest/assetlinks/cert | Verified URL mở đúng app |
| **D02** | Android assetlinks dùng upload cert thay Play app signing cert | Verification fails, safe web fallback |
| **D03** | Android app chưa verified domain | Web/browser fallback, no forged app success |
| **D04** | Android app cold start từ email HTTPS URL | Initial intent xử lý đúng một lần |
| **D05** | Android app warm nhận onNewIntent | Mở route mới, không reset/reuse link cũ |
| **D06** | Android process recreation sau pending route | Không double navigate |
| **D07** | Android 15 Dynamic App Links rules không supported trên device | Static rules + web fallback hoạt động |
| **D08** | iOS AASA thiếu đúng App ID prefix | Universal Link association fails safely |
| **D09** | iOS signed associated-domains thiếu host | Web fallback, release gate FAIL |
| **D10** | iOS cold UIKit scene receives willConnect options | Initial NSUserActivity route preserved |
| **D11** | iOS warm UIKit scene receives continue | Current scene/router handles once |
| **D12** | SwiftUI onOpenURL được cài ở hai Views | Dedup one logical navigation |
| **D13** | Browser user preference mở website thay app | Valid web experience, no false app_open |
| **D14** | Mail scanner prefetch campaign URL | No business mutation/claim consumption |
| **D15** | HTTPS host lookalike/untrusted domain | Reject in client parser |
| **D16** | Double-encoded traversal/duplicate query | Reject malformed route |
| **D17** | Campaign URL chứa open redirect target | Reject external redirect |
| **D18** | UTM code unexpected ngoài allowlist | Sanitize/default, do not grant privileges |
| **D19** | Two real clicks same campaign far apart | Do not dedup into one click forever |
| **D20** | Valid cold link + auth ready + authorized destination | One correct render + logical event |

### 26.2. Sau cài và deferred attribution/handoff — F01–F20

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **F01** | Android chưa cài, user click website→Play→install | First open works, referrer if available |
| **F02** | Play Install Referrer returns valid allowlisted campaign | Campaign hint parsed, not trusted auth |
| **F03** | Play referrer missing on non-Play store | Home/public fallback, UNATTRIBUTED |
| **F04** | Play API unavailable on device | No crash/hang/forced tracking |
| **F05** | Referrer callback arrives after user navigates elsewhere | No unexpected route override |
| **F06** | First open twice returns same referrer | No repeat install attribution/navigation |
| **F07** | Referrer malformed/oversized/secret-bearing | Reject/sanitize; not logged |
| **F08** | Campaign expired before first launch | Show expired/fallback |
| **F09** | App installed via sideload but Play path expected | Unsupported attribution, no false PASS |
| **F10** | Android reinstall vs fresh install | Report attribution state honestly |
| **F11** | iOS app not installed, user opens Universal Link | Website fallback, no assumption deferred URL |
| **F12** | iOS first launch after App Store install without handoff | Safe Home/campaign gallery |
| **F13** | iOS explicit user-entered code valid | Backend one-time claim route approved |
| **F14** | iOS short code expired/replayed | No route, safe explanation |
| **F15** | iOS silent pasteboard inspection proposed | Privacy test rejects |
| **F16** | Vendor deferred callback missing due to consent/device | No fingerprint, fallback |
| **F17** | AdAttributionKit postback available | Aggregate attribution only, not route token |
| **F18** | Firebase Dynamic Links deprecated route still in email | Migration/fallback status checked, no new dependency |
| **F19** | Campaign links across social in-app browser | Test web/store fallback and user choice |
| **F20** | Approved deferred hint received once + user allowed | Navigate once after validation and auth |

### 26.3. Sau đăng nhập, phân quyền và dữ liệu chiến dịch — L01–L20

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **L01** | Private route arrives while logged out | WAIT_AUTH, no private content |
| **L02** | Auth succeeds with correct tenant | Backend ACL then authorized view |
| **L03** | Auth succeeds with wrong tenant | 403/denied, no cached data flash |
| **L04** | USER-A logout, USER-B login mid-flight | Ignore stale ACL response from A |
| **L05** | OAuth callback hits campaign router | Validate state/PKCE via auth channel, not analytics |
| **L06** | Login canceled | Pending route cleared/contained, Home usable |
| **L07** | Pending link TTL expires during 2FA | Expired fallback, no stale open |
| **L08** | Link B arrives during login for link A | Deterministic user-intent precedence |
| **L09** | Two callbacks of same logical link | One destination render/event |
| **L10** | Claim code reused after successful redeem | Server rejects replay |
| **L11** | GET/link preview triggers delete/invite redeem | Security gate blocks side effect |
| **L12** | User opens cached work order while logged into different tenant | No old content display |
| **L13** | Analytics payload contains work-order ID/email/token | Reject before egress |
| **L14** | Link_request bot counts as human conversion | Quality filter/metadata flags |
| **L15** | 360 callbacks, 60 duplicates | Unique logical opens = 300 |
| **L16** | App auth-complete event counted as destination render | KPI definition validation FAIL |
| **L17** | Click UTM source overridden to privileged campaign | Server-side claim verification required |
| **L18** | Collector outage yields zero client events | Dashboard DATA_INCOMPLETE |
| **L19** | Opt-out of optional campaign analytics | Routing still functions, SDK stops |
| **L20** | Auth/ACL, route and privacy gates all verified | Eligible for campaign launch approval |

**Tổng 60 ca:** D01–D20, F01–F20, L01–L20. Mỗi case nên có cả **positive path** và **negative invariant**. Một test list 60 dòng không chứng minh đã có 60 executions hoặc 60 PASS.

### 26.4. Execution record mẫu

~~~text
TEST_ID                  : L03
PLATFORM                 : ios / android (tested separately)
APP_BUILD_SHA            : [observed signed release build digest]
INITIAL_STATE            : logged_out
LINK_TYPE                : private_work_order
TEST_TENANT_RESOURCE     : synthetic tenant A / WO-TEST-17
LOGIN_PRINCIPAL          : synthetic tenant B user
EXPECTED_NAVIGATION      : DENIED
EXPECTED_PRIVATE_RENDER  : ZERO frames/content from tenant A
EXPECTED_ANALYTICS       : route_denied(reason=AUTHZ)
OBSERVED                  : [to be filled after execution]
TEST_STATUS               : NOT_RUN
EVIDENCE                  : [restricted synthetic test report]
~~~

### 26.5. Security critical gate

Nếu một ca **L03/L04/L10/L11/L12/L13** fail gây cross-tenant leak, token exposure hoặc replay nguy hiểm, **NO-GO** dù 59/60 cases còn lại PASS. Identity/campaign analytics KPI không thay security authorization.

### 26.6. Quality gate cho cold start

Không chỉ assert “màn nào xuất hiện cuối cùng”; test rằng **không flash Home/private cached screen**, không double navigate, không ghi trùng destination event, không kẹt splash, route state hết hạn/consumed và Back hành xử như spec.

### 26.7. Quality gate cho after-install

Cần gắn **provider environment và channel**: Play Install Referrer trên Play Store-supported device, iOS App Store/TestFlight flow, device account, signing/app association. Nếu không có approved deferred mechanism, expected là fallback; không đánh NOT_SUPPORTED thành FAIL nếu UX đã thiết kế như vậy.

### 26.8. Evidence privacy và consent

Network capture với synthetic canary strings, test SDK auto-collection trước/sau consent, kiểm iOS privacy manifest/Play Data safety khi applicable. Không đưa raw invite code, URI chứa secret hoặc test account credentials vào public CI artifacts.

## 27. Bài tập FieldNotes: ba trường hợp độc lập, dữ kiện đầy đủ

Các ca A/B/C chỉ là **fixtures học tập**. Không có app/build/store/SDK nào đã được chạy hoặc campaign thật được mở khi viết bài. **Mỗi ca có một mẫu số và ngữ nghĩa riêng**, không lấy click của A bù installs của B hoặc login results của C.

### 27.1. Quy tắc giải

1. Verified test coverage chỉ tính **unique mandatory checks có actual evidence PASS**.
2. FAIL, UNKNOWN/BLOCKED và NOT_RUN không được xem là VERIFIED.
3. Sau khi sửa source/association/router, các checks cũ **phải được reverify trên build/config mới**; đề ghi rõ khi nào đã thực hiện.
4. Một security-critical fail về cross-account leak, signed link hoặc authorization là **NO-GO** dù phần lớn tests PASS.
5. First-open callback duplicates không tạo thêm unique installs/opens.
6. Play-supported flows phải tách non-Play/unsupported flows.
7. Attribution/referrer observed không tự là authorized destination render.
8. Auth completed không tự là destination opened.
9. User denied/expired/cancelled không nên bị tự gọi conversion thành công.
10. Đạt 100% một scope chưa là Apple/Google store published hay marketing ROI đã được chứng minh.

### 27.2. Ca A — 20 checks cho direct cold-start link

Nhóm FieldNotes thử nghiệm một chiến dịch **field-safety** trên **Android release-signed build AND-A1** và **iOS TestFlight build IOS-A1**. Có đúng **20 required checks**, không trùng nhau:

| Nhóm | Số checks | Baseline | Chi tiết |
|---|---:|---|---|
| **A-V** | **13** | VERIFIED | Canonical URL/allowlist/UTM schema; generic web fallback, signing/Bundle IDs, negative URL tests, app launch basics và các checks độc lập đúng |
| **A-X** | **3** | FAIL | Android assetlinks dùng **upload certificate fingerprint** thay Play app-signing cert; iOS AASA chứa **App ID prefix sai**; Android cold launch vừa parse ở Activity vừa trong nav graph nên **double navigate** |
| **A-U** | **2** | UNKNOWN | Chưa kiểm hành vi mở link từ **email in-app browser** và **association/user-choice cache** trên device thật |
| **A-N** | **2** | NOT_RUN | Chưa test login **USER-B vào resource tenant A**; chưa test URL percent-encoded/duplicate query độc hại |

Tổng **13+3+2+2=20**. A-V được định nghĩa không trùng bảy items unresolved. Không có P0 data leak đã xác nhận ở baseline, nhưng mandatory critical checks thiếu/FAIL nên **NO-GO**.

**A1:** thay assetlinks đúng public fingerprint của Play app signing, deploy AASA đúng signed App ID prefix, sửa centralized router chỉ điều hướng một lần; chạy lại các checks A-X và reverify **13 A-V checks trên bản/config đã sửa** — tất cả PASS. A-U/A-N chưa thay đổi.

**A2:** kiểm email in-app browser/OS link association user choice trên thiết bị thật, ghi web fallback/route behavior theo spec, hai A-U thành VERIFIED; A-N vẫn NOT_RUN.

**A3:** kiểm user B không thấy content tenant A và URL encoded/duplicate query được reject đúng, hai A-N thành VERIFIED. Không có Apple App Store/Play production rollout event trong fixture.

**Câu hỏi Ca A:**

1. Tổng required checks?
2. Có bao nhiêu VERIFIED và unresolved ở baseline?
3. Verified coverage baseline?
4. Tại sao assetlinks dùng Play upload cert không đủ cho Play-distributed release?
5. Tại sao iOS AASA prefix sai có thể làm Universal Link mở web?
6. Sau A1 verified count và coverage?
7. Tại sao A1 phải reverify 13 A-V checks?
8. Sau A2 verified count và coverage?
9. Sau A3 verified count và coverage?
10. Sau A3 có thể kết luận campaign đã published cho mọi user hoặc bỏ backend ACL không?

### 27.3. Ca B — sau cài: supported Play cohort và unique first opens

Ca B **độc lập ca A**, mô phỏng **Android Play acquisition**, không phải iOS. Trong một cửa sổ đo, app ingest **540 first-open callback deliveries**, trong đó **40 deliveries trùng** do exporter retry. Dedup bằng ephemeral delivery IDs có TTL và đối chiếu logic đã xác minh; kết quả là **500 unique first opens**. Không dùng user/note IDs.

Trong **500 unique first opens**:
- **400** thuộc **Play-supported và approved measurement scope** có thể thử Install Referrer. Trong 400 này có **260** nhận valid deferred public campaign hint và route đúng sau validation; **90** không có referrer/SDK unavailable; **50** có hint nhưng expired/invalid và phải fallback.
- **100** từ **non-Play/unsupported attribution channel**, không được gọi Install Referrer và phải dùng Home/public web fallback; chúng **không nằm trong mẫu số supported-flow restoration**.
- Ba trạng thái trong supported cohort **260+90+50 = 400**; tổng tất cả unique opens **400+100 = 500**.

Định nghĩa sử dụng:
- **Supported coverage** = supported unique first opens / all unique first opens.
- **Observed restoration rate in supported cohort** = valid restored destinations / supported unique first opens.
- **Valid restored over all unique opens** là một **cross-channel descriptive ratio**, không coi là success rate chung cho iOS và không làm denominator của supported-flow SLO.
- **Fallback unique opens** = unavailable + invalid + unsupported.

**Câu hỏi Ca B:**

1. Có bao nhiêu raw first-open callback deliveries?
2. Có bao nhiêu duplicates được loại?
3. Có bao nhiêu unique first opens?
4. Có bao nhiêu supported Play first opens và bao nhiêu unsupported?
5. Supported coverage là bao nhiêu phần trăm?
6. Valid deferred restore rate trong supported cohort là bao nhiêu?
7. Unavailable referrer fraction trong supported cohort là bao nhiêu?
8. Expired/invalid hint fraction trong supported cohort là bao nhiêu?
9. Tổng fallback unique opens là bao nhiêu, chiếm bao nhiêu phần trăm all unique?
10. Có được gán cả 100 unsupported opens thành “organic” hoặc gắn một Play referrer cũ làm first install mới không? Vì sao?

### 27.4. Ca C — sau đăng nhập: public, authorized, denied, canceled, expired

Ca C **độc lập ca A/B**, thuộc user journeys đã cài app. Router ghi **360 link callback deliveries**, trong đó **60 callback duplicates** đã được dedup đúng, tạo **300 unique validated link intakes**. Sau URL validation:

- **120** public campaign routes, tất cả render public landing thành công theo fixture.
- **180** private work-order routes phải đi qua login, chia thành **110** login thành công + backend ACL allow + view render, **30** login thành công nhưng backend ACL deny (không render private data), **25** user hủy login trước khi hoàn tất, **15** pending routes hết TTL trong login (không render). Tổng private **110+30+25+15=180**.
- Login completed = **110+30=140**.
- Authorized post-login private renders = **110**.
- Total authorized destination renders across public/private = **120+110=230**.
- Không có cross-tenant cache flash trong fixture. Nhưng security team phải chạy negative test này độc lập; nếu thấy một leak thật, **NO-GO** bất kể tỷ lệ.

**Câu hỏi Ca C:**

1. Tổng raw callback deliveries?
2. Có bao nhiêu duplicates và unique link intakes?
3. Public và private routes lần lượt là bao nhiêu?
4. Có bao nhiêu private login completions?
5. Login completion rate trên private routes entered login là bao nhiêu?
6. Authorized private destination rate trên **completed logins** là bao nhiêu?
7. Authorized private destination rate trên **all private routes that entered login** là bao nhiêu?
8. Denied fraction trên completed logins là bao nhiêu?
9. Tổng authorized destination renders (public+private) và tỷ lệ trên 300 unique link intakes?
10. Nếu một USER-B bị flash dữ liệu USER-A trước khi backend 403, dashboard 76,67% route render có đủ cho GO không? Cần gì?

### 27.5. Bài nộp thực hành

Ngoài 30 câu trả lời, người học nộp:
1. User journey maps cho installed cold, after-install, after-login.
2. URL route/UTM contract v2 với allowlist/TTL/fallback.
3. Android manifest/assetlinks signing fingerprint validation plan.
4. iOS AASA/Associated Domains verification plan.
5. Android onCreate/onNewIntent/Compose router architecture.
6. iOS scene launch/continue hoặc SwiftUI onOpenURL plan.
7. Play Install Referrer supported/unavailable/invalid fallback.
8. iOS explicit deferred code/account-bound handoff alternatives.
9. AdAttributionKit vs post-install restoration explanation.
10. Router state machine/reducer with consume-once semantics.
11. Pending route persistence/account switch/logout/TTL rules.
12. Login OAuth redirect state/PKCE channel separation.
13. Server-side work-order authorization and cached data isolation.
14. Attribution funnel definitions with source/denominator/windows.
15. Bot/prefetch/click fraud filtering proposal.
16. SDK/privacy data-flow and consent review checklist.
17. 12 selected test IDs D/F/L with synthetic executed evidence if implemented.
18. GO/NO-GO status with critical blockers and fallback states.
19. Legacy link/Firebase Dynamic Links migration inventory plan.
20. Incident report for cold-start double navigation or cross-tenant denied link.

### 27.6. Không lấy tỷ lệ ca này thay ca khác

**Ca A** là 20 validation checks, **Ca B** là 500 unique Android first opens từ 540 callback deliveries, **Ca C** là 300 unique link intakes và login authorization outcomes. Không cộng các tổng này thành một funnel duy nhất, không lấy 20/20 của A làm tỷ lệ restore Play ở B, và không gắn install attribution từ B vào private work-order access của C.

## 28. Đáp án và giải thích ba bài FieldNotes

### 28.1. Ca A — 13/20 rồi 16/20, 18/20, 20/20

Baseline có **20 checks**, **13 VERIFIED**, **3 FAIL + 2 UNKNOWN + 2 NOT_RUN = 7 unresolved**.

\[
\text{Baseline verified coverage}=\frac{13}{20}\times100\%=65\%.
\]

**NO-GO** cho triển khai link campaign tới audience rộng vì ba failure thực: Android verified App Link certificate sai, iOS AASA App ID sai và double navigation khi cold start. Trong Play App Signing, **fingerprint chứng chỉ ký APK phân phối từ Play** mới phù hợp cho assetlinks production; dùng fingerprint upload key chỉ đúng nếu hai signing identities thật sự trùng, không được giả định. iOS AASA App ID prefix phải khớp signed app entitlement/Apple team context; sai dẫn tới website fallback hoặc verification failure.

**A1:** ba lỗi sửa đúng và 13 checks cũ được reverify trên artifact/config mới → **16/20 = 80%**. Nếu không reverify sau sửa signature/domain/router, 13 checks cũ có thể stale nên con số 16 không hợp lệ.

**A2:** hai unknown behaviors được kiểm trên device/browser context thật → **18/20 = 90%**. Còn hai security/validation tests NOT_RUN nên chưa được GO.

**A3:** account B denied và encoded/duplicate query bị reject đúng → **20/20 = 100%** trong **scope direct-link validation đã định nghĩa**; có thể đưa sang review release/marketing approval.

| Mốc | VERIFIED | Unresolved | Coverage | Trạng thái |
|---|---:|---:|---:|---|
| Baseline | **13** | **7** | **65%** | NO-GO |
| A1 | **16** | **4** | **80%** | Chưa hoàn chỉnh |
| A2 | **18** | **2** | **90%** | Chờ security negatives |
| A3 | **20** | **0** | **100%** | Eligible for separate launch approval |

20/20 không chứng minh Play/App Store production đã publish hoặc mọi email client support Universal Links. **Không bao giờ bỏ backend ACL** chỉ vì link association và login tests đúng.

### 28.2. Ca B — 500 unique opens, 400 supported, 260 restored

**Raw callbacks:** 540. **Duplicates:** 40. **Unique first opens = 540−40 = 500**.

**Supported Play first opens:** 400, **unsupported:** 100.

\[
\text{SupportedCoverage}=\frac{400}{500}\times100\%=80\%.
\]

Trong supported cohort **400**, có **260 valid restored**, **90 unavailable** và **50 expired/invalid**.

\[
\text{RestoreRate}_{supported}=\frac{260}{400}\times100\%=65\%.
\]

\[
\text{UnavailableRate}_{supported}=\frac{90}{400}\times100\%=22{,}5\%.
\]

\[
\text{InvalidRate}_{supported}=\frac{50}{400}\times100\%=12{,}5\%.
\]

**Fallback unique opens = 90+50+100 = 240**, trên all unique first opens là **240/500 = 48%**. **Valid restored / all unique = 260/500 = 52%**, chỉ là mô tả cross-channel, **không** được gọi supported-flow restore SLI. Không gán 100 unsupported thành “organic”: không có measurement support **khác** có bằng chứng user đến organic; tương tự không được đọc referrer cũ mỗi app launch và tạo first-install conversion mới.

| Chỉ số | Kết quả |
|---|---:|
| Raw callbacks | **540** |
| Duplicate deliveries | **40** |
| Unique first opens | **500** |
| Supported Play | **400** |
| Unsupported | **100** |
| Supported coverage | **80%** |
| Valid restored supported | **260/400 = 65%** |
| Referrer unavailable supported | **90/400 = 22,5%** |
| Expired/invalid supported | **50/400 = 12,5%** |
| Total fallback unique | **240/500 = 48%** |

Quan trọng: **260 restored chỉ bao gồm public campaign hints hợp lệ**, không chứng minh user đã xem private work order hoặc thực hiện conversion trả phí. Nếu provider SDK/Play API unavailable, UX fallback vẫn PASS khi không crash, không privacy violation và không gán attribution giả.

### 28.3. Ca C — 300 unique opens, 180 private login routes

**Raw callbacks 360**, **duplicates 60**, còn **300 unique validated intakes**.

**Public routes:** 120, render thành công 120. **Private routes:** 180, trong đó **110 authorized rendered + 30 authenticated denied + 25 cancelled + 15 expired = 180**.

**Completed logins = 110+30 = 140**.

\[
\text{LoginCompletionRate}=\frac{140}{180}\times100\%\approx77{,}78\%.
\]

\[
\text{AuthorizedAmongCompleted}=\frac{110}{140}\times100\%\approx78{,}57\%.
\]

\[
\text{AuthorizedAmongPrivateEntered}=\frac{110}{180}\times100\%\approx61{,}11\%.
\]

\[
\text{DeniedAmongCompleted}=\frac{30}{140}\times100\%\approx21{,}43\%.
\]

**Total authorized destination renders = 120 public + 110 private = 230**, trên 300 unique intakes **230/300 ≈ 76,67%**. Đây là composite route-rendered ratio của scope fixture; **không phải tỷ lệ marketing installs**, không chứng minh user activity beyond render.

| Chỉ số | Kết quả |
|---|---:|
| Raw callbacks | **360** |
| Duplicates | **60** |
| Unique validated links | **300** |
| Public rendered | **120** |
| Private entering login | **180** |
| Login completions | **140** |
| Login completion / private entered | **77,78%** |
| Authorized renders / completed login | **78,57%** |
| Authorized renders / private entered | **61,11%** |
| Denied / completed login | **21,43%** |
| All authorized renders / all unique links | **230/300 = 76,67%** |

Trong fixture không có cross-account leak. Nếu thêm negative test cho thấy USER-B thấy nội dung USER-A trước 403, đó là **P0/NO-GO**, mặc cho 76,67% cuối cùng vẫn render đúng. Cần fix cache isolation/backend ACL/UI pre-render guard, re-run security tests và incident review trước rollout.

### 28.4. Không trộn ba population

~~~text
CA A — direct link validation:
  20 checks
  baseline 13/20=65%
  A1 16/20=80%
  A2 18/20=90%
  A3 20/20=100%

CA B — Android Play deferred public routes:
  540 callbacks - 40 duplicates = 500 unique first opens
  400 supported Play, 100 unsupported
  260 valid restored, 90 unavailable, 50 invalid among supported
  supported coverage 400/500=80%
  restored/supported 260/400=65%
  fallback/all unique (90+50+100)/500=48%

CA C — post-login navigation:
  360 callbacks - 60 duplicates = 300 unique intakes
  public rendered 120; private entered login 180
  completed login 110+30=140
  authorized private/completed 110/140=78.57%
  authorized private/entered 110/180=61.11%
  all authorized rendered/all unique (120+110)/300=76.67%
~~~

### 28.5. Chấm điểm thực hành

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ca A: App Links/Universal Links/cold start | **25%** | Đúng 13,16,18,20/20 và critical negatives |
| Ca B: Android supported Install Referrer | **25%** | Đúng 500,400,260; 80%,65%,48%; no fake organic |
| Ca C: login/ACL/denominator | **25%** | Đúng 140/180,110/140,110/180,230/300, P0 gate |
| iOS deferred/privacy và provider attribution | **10%** | Không coi AdAttributionKit là per-user URL restore |
| Test reproducibility/anti-fraud/consent | **10%** | Evidence đủ, không user content/secret |
| Tính trung thực | **5%** | Không gọi fixtures là clicks/installs đã quan sát thật |

Tổng **100%**. Bài không đạt nếu ngầm cho referrer/UTM tạo quyền truy cập phiếu, báo iOS tự giữ URL sau install, hoặc biến 540 callback retries thành 540 unique first opens.

## 29. 50 anti-patterns khi đo chiến dịch bằng deep link

1. **Dùng custom URI scheme như liên kết HTTPS đã verified**, bỏ domain ownership.
2. **Quên android:autoVerify và assetlinks**, Android mở browser/chooser.
3. **Dùng Google Play upload cert để verify App Links production**, sai signing identity.
4. **Tạo assetlinks với fingerprint placeholder rồi gọi verified**, không có chứng cứ.
5. **Host assetlinks.json tại path sai hoặc redirect**, OS verification fail.
6. **Coi Android 15 Dynamic App Links available trên mọi máy**, bỏ fallback.
7. **Chỉ test Android Debug, không test Play-distributed release**, fingerprint drift.
8. **iOS AASA ghi sai App ID prefix/team**, Universal Link không match.
9. **Chỉ bật Associated Domains trong Xcode source, không check signed IPA**, entitlement drift.
10. **Giả Safari luôn mở app khi user đã cài**, không xét user choice/browser context.
11. **Quên iOS scene willConnect cold callback**, link cold start rơi về Home.
12. **Chỉ implement Android onNewIntent, bỏ onCreate**, cold link bị mất.
13. **Xử lý cả Activity và NavGraph/SDK cùng route**, double navigate.
14. **Navigate trước khi NavHost/auth ready**, splash/Home ghi đè đích.
15. **Không test process death/recreation**, stale link được mở lại nhiều lần.
16. **Dedupe vô hạn theo campaign_code**, mất clicks hợp lệ sau đó.
17. **Dùng noteId/userId làm metric label/dedup key**, rò business identifiers.
18. **Đưa bearer token/one-time invite claim vào UTM**, lộ qua log/browsers.
19. **Coi UTM source là proof của partner/discount/entitlement**, client spoof được.
20. **Cho bất cứ query redirect_url nào mở host bên ngoài**, open redirect.
21. **Không validate double percent encoding/duplicate params**, router bypass.
22. **Cho link GET xóa/sửa nội dung**, bot preview gây side effects.
23. **Mở cached note trước backend ACL**, có thể flash dữ liệu tenant khác.
24. **Giữ pending route user A sau khi B login**, cross-account navigation.
25. **Coi login success là work-order opened**, conversion inflation.
26. **Không expire/consume pending state**, stale navigation và replay.
27. **Giữ raw URI trong SavedState/logs vô hạn**, user data leak.
28. **Cho auth callback đi qua campaign parser**, lộ state/code/PKCE context.
29. **Đọc Play Install Referrer mỗi foreground để tính new installs**, double count.
30. **Cho rằng Play Install Referrer có trên iOS/non-Play stores**, false capability.
31. **Coi referrer string là server-signed auth token**, cấp quyền sai.
32. **Chờ referrer callback vô hạn trước khi app khởi chạy**, UX deadlock.
33. **Để delayed deferred callback override explicit new link**, mất user intent.
34. **Tuyên bố Universal Links tự khôi phục URL sau App Store install**, sai semantics.
35. **Đọc clipboard âm thầm để đo deferred conversion**, privacy violation.
36. **Dùng IP/device fingerprint để ghép click-install user**, high privacy risk.
37. **Coi AdAttributionKit postback có per-user route URL**, sai API purpose.
38. **Gắn new app vào FDL deprecated mà không có migration**, rủi ro shutdown.
39. **Chuyển FDL sang HTTP 302 rồi hứa giữ mọi deferred behavior**, parity giả.
40. **Dùng vendor-owned short domain không có exit plan**, link lock-in.
41. **Chỉ test Chrome/Safari trực tiếp, bỏ email/in-app browser**, coverage thiếu.
42. **Đếm email security scanner như user clicked**, CTR fake.
43. **Coi mọi unattributed install đều organic**, thiếu bằng chứng.
44. **Dùng provider install conversions chia clicks của nguồn khác không scope**, tỷ lệ khó hiểu.
45. **Trộn daily postbacks đến trễ với event_time cùng ngày**, spike giả.
46. **Gộp Android Play supported và iOS unsupported thành một restore SLO**, sai denominator.
47. **Chỉ cho dashboard biết SUCCESS/FAIL, không có UNKNOWN/FALLBACK**, che coverage.
48. **SDK quảng cáo auto-collect ID trước consent rồi chỉ đổi disclosure**, rò vẫn tồn tại.
49. **Bỏ critical cross-tenant ACL leak vì route open rate cao**, security NO-GO.
50. **Gọi bài học/test plan là bằng chứng chiến dịch đã chạy trên store**, báo cáo không trung thực.

### 29.1. Phân biệt ưu tiên xử lý

Một UTM content code bị lỗi có thể chỉ làm attribution kém; **cross-tenant leak, auth token trong URL/vendor, open redirect tạo phishing hoặc backend mutation từ link GET** có thể là security incident cần ngừng rollout. Criticality dựa impact/exposure/attack surface, không lấy trung bình tổng số ca PASS.

### 29.2. Sửa sai tại đúng ranh giới

- Sai App Links fingerprint → sửa actual Play app signing cert association, re-test release.
- Sai Universal Links AASA/entitlement → sửa website/signed app identity, test cold/warm.
- Double navigate → central router + consume-once, không sửa dashboard dedup để che bug.
- Không có iOS deferred link → thiết kế explicit handoff/UX fallback, không ép fingerprint.
- Login khác tenant → server ACL/cache isolation, không tin campaign source.
- Click spam → bot filtering/measurement quality, không dùng persistent device IDs.
- Mất attribution → đánh UNKNOWN, không fabricate organic.
- Vendor deprecated → versioned migration/fallback and owned domain plan.

### 29.3. Không tối ưu click rate mà phá user experience

Thêm nhiều redirects, consent wall, SDK initialization hoặc auto-opening private screens có thể làm tăng một KPI cục bộ nhưng gây delay, battery use, security/privacy violations. Mục tiêu là **intent được phục vụ đúng và an toàn** với conversion measurement đủ tin, không phải mọi user được ép đi theo cùng một link.

### 29.4. Thực hành bằng fixtures và tài khoản thử

Test private work orders bằng **WO-TEST-17**, users/tenants giả, campaign codes vô hại và fake secrets. Không gửi link có token thật vào public CI, issue, crash SDK hoặc transcript support. Nếu test bot/prefetch/replay, sử dụng staging server với rate limit và consent đã xác minh.

## 30. Checklist trước khi đưa deep link campaign vào production

Đây là **checklist cần actual evidence**, không phải một danh sách khẳng định FieldNotes đã PASS. Cần ghi **PASS/FAIL/BLOCKED/NOT_APPLICABLE**, người chịu trách nhiệm, platform/build, thời gian UTC và link tới report. Nếu không kiểm được một gate bắt buộc, **không đổi nó thành PASS để đạt phần trăm đẹp**.

### 30.1. Campaign URL và link contract

- [ ] Campaign có mục tiêu, audience, metric, owner và expiry.
- [ ] HTTPS canonical domain thuộc quyền quản lý của tổ chức.
- [ ] Có inventory domains/subdomains/redirects và certificates.
- [ ] Mỗi route có schema version, path parser và fallback rõ.
- [ ] UTM codes có allowlist, không chứa user/email/customer data.
- [ ] Không có JWT, refresh token, password, PII hoặc private note trong URL.
- [ ] Query length/keys/value lengths có limit.
- [ ] Duplicated query keys có deterministic reject/handling.
- [ ] Percent-decode/Unicode/host canonicalization được test.
- [ ] Không có open redirect tới arbitrary domain.
- [ ] Short links/QR codes có sunset/owner/migration plan.
- [ ] Expired campaign có web fallback, không 404 bất ngờ.
- [ ] Web landing không tự redeem invite/mutation khi GET/prefetch.
- [ ] Bot/email scanner requests được xử lý trong measurement.
- [ ] Người dùng không bị ép tracking để mở nội dung.

### 30.2. Android App Links và signing

- [ ] AndroidManifest đúng exported Activity, BROWSABLE, VIEW, DEFAULT.
- [ ] android:autoVerify và HTTPS host được cấu hình theo policy.
- [ ] assetlinks.json tồn tại tại host/path đúng.
- [ ] File JSON có schema và content/transport requirements hợp lệ.
- [ ] Package name khớp production applicationId.
- [ ] Certificate SHA-256 là **actual Play app signing cert** khi dùng Play.
- [ ] Không lẫn upload cert với app signing cert.
- [ ] Debug/staging cert chỉ dùng trong test environment đúng.
- [ ] Domain verification status được đo trên target Android versions.
- [ ] Android 12+ default handlers/user choice behavior được test.
- [ ] Android 15+ Dynamic App Links optional rules không phá older devices.
- [ ] Khi thiếu Google services/device không support, fallback an toàn.
- [ ] Cold launch onCreate đọc intent đúng.
- [ ] Warm onNewIntent/Activity stack không điều hướng hai lần.
- [ ] Process recreation/restore không replay consumed route.
- [ ] Compose Navigation chỉ navigate sau nav/auth readiness.
- [ ] Test release-signed build trên ít nhất một thiết bị/Play track phù hợp.

### 30.3. Android Play Install Referrer và deferred handoff

- [ ] Install Referrer chỉ dùng khi có Play Store/API supported.
- [ ] Test có Play Store và account/tracks được phê duyệt.
- [ ] Referral params được URI-decode và schema validate an toàn.
- [ ] Không tự tin mọi custom referrer param sẽ xuất hiện.
- [ ] Referrer string không được dùng làm auth token.
- [ ] Campaign claim nếu dùng có server-side signature/one-time/TTL.
- [ ] Unavailable/expired/malformed đều có UX fallback.
- [ ] First-open referrer chỉ được xử lý theo policy một lần.
- [ ] Callback đến trễ không override explicit user action.
- [ ] Reinstall/data reset được test riêng với first install.
- [ ] Non-Play installations được ghi UNSUPPORTED/UNATTRIBUTED.
- [ ] Không giữ raw install referrer vô hạn.
- [ ] Timestamps Play click/install được hiểu đúng đơn vị và source.
- [ ] Analytics event không chứa secret/claim code.
- [ ] Unique logical install/callback dedup được thực thi.

### 30.4. iOS Universal Links, scenes và after-install

- [ ] Signed IPA có Associated Domains entitlement đúng production.
- [ ] AASA trên HTTPS host có App ID prefix/Bundle ID thực.
- [ ] AASA rules/path components khớp supported routes.
- [ ] AASA TLS/endpoint/caching/user preference được kiểm trên devices.
- [ ] iOS UIKit cold path scene willConnect được test.
- [ ] iOS warm path scene continue được test.
- [ ] SwiftUI onOpenURL tích hợp ở một ingress được kiểm soát.
- [ ] Multiple scenes/window lifecycles có behavior định nghĩa.
- [ ] Safari/Email/In-app browser user choice được test.
- [ ] Khi app chưa cài, website fallback hữu dụng.
- [ ] Không giả Universal Links tự deferred sau App Store install.
- [ ] Nếu có explicit handoff, test user action, code TTL và backend ACL.
- [ ] Nếu có provider, coverage/consent/SDK collection được kiểm.
- [ ] Không dùng silent pasteboard reading hoặc fingerprinting.
- [ ] AdAttributionKit được dùng đúng vai trò aggregate attribution.
- [ ] Provider postback không bị xem là per-user destination token.
- [ ] App Store/TestFlight flow được test trên device phù hợp.
- [ ] Không giữ private claim/URL trong os.Logger/crash events.

### 30.5. Router, bootstrap, auth và điều hướng

- [ ] Canonical ingress chịu trách nhiệm URL parsing và dedup.
- [ ] Router chỉ chấp nhận HTTPS host/path allowlisted.
- [ ] Mọi pending route đều có contract version và TTL.
- [ ] Không navigate trước khi App startup/auth/nav ready.
- [ ] Public campaign không cần login vô cớ.
- [ ] Private work order luôn yêu cầu user session và backend ACL.
- [ ] Không render cached tài nguyên A khi current account B.
- [ ] SSO/OAuth callback qua auth channel, validate state/nonce/PKCE.
- [ ] Pending route không lưu raw auth code/token trong analytics.
- [ ] Login cancel/failed có Back/Home/retry hợp lý.
- [ ] Auth callback stale từ session A không override B.
- [ ] Link B arriving while A pending có precedence theo user intent.
- [ ] Navigation side effect idempotent per logical route item.
- [ ] User click thật lặp lần sau không bị dedup vô hạn.
- [ ] Expired/replayed claim được server reject an toàn.
- [ ] GET preview không gọi mutation nghiệp vụ.
- [ ] Claim redemption atomic, rate-limited, protected khỏi brute force.
- [ ] Back stack/Android tasks/iOS scenes đúng UX contract.
- [ ] Offline/private route có fallback, không rò cache.
- [ ] Router không block app startup khi vendor SDK timeout.

### 30.6. Growth events, attribution và data minimization

- [ ] Event names có định nghĩa theo observation stage, không đoán.
- [ ] Click requests qua bot/quality rules trước khi gọi qualified.
- [ ] App link accepted khác destination rendered.
- [ ] Auth completed khác route authorized/rendered.
- [ ] Install attributed khác restored deferred destination.
- [ ] Campaign goal completed dùng backend authority nếu có mutation.
- [ ] Unique click/install/open definitions và TTL/dedup rõ.
- [ ] Attribution window/time zone/source rõ từng chart.
- [ ] Sampling và data freshness được ghi.
- [ ] Provider postbacks có delay/privacy threshold handling.
- [ ] Unknown/unattributed là outcome được phép.
- [ ] Supported vs unsupported cohorts không trộn denominator.
- [ ] Không lấy UTM làm proof của user identity/quyền lợi.
- [ ] Không gửi raw URL, note IDs, account/tenant IDs, tokens vào vendor.
- [ ] Không tạo fingerprint cho deferred link matching.
- [ ] SDK auto-collection được audit trước opt-in khi policy cần.
- [ ] Apple App Privacy/ATT và Google Play Data safety được kiểm khi áp dụng.
- [ ] Consent/opt-out không chặn chức năng routing thiết yếu.
- [ ] Retention và SDK vendor deletion documented.
- [ ] Raw click/redirect logs được redact và TTL.
- [ ] Data quality dashboard phân biệt bot/dup/provider unavailable.

### 30.7. Test environments và release authorization

- [ ] Có QA matrix cold vs warm vs terminated app.
- [ ] Có app-installed vs app-not-installed.
- [ ] Có logged-in vs logged-out vs account switch.
- [ ] Có Android Play-supported vs non-Play.
- [ ] Có iOS device-based App Store/TestFlight path khi applicable.
- [ ] Có Safari/Chrome/email clients/in-app browsers được chọn theo audience.
- [ ] Có URL malicious/duplicate/oversized/encoded tests.
- [ ] Có AASA/assetlinks wrong-signing-certificate negatives.
- [ ] Có login expired/SSO callback/reentrant link tests.
- [ ] Có cross-tenant no-content-flash tests.
- [ ] Có deferred unavailable/expired/unsupported fallback tests.
- [ ] Có click-bot/prefetch no-mutation tests.
- [ ] Có SDK data egress/consent tests.
- [ ] Có rollback of domain association/web config khi incident.
- [ ] Test reports gắn app build SHA/OS/device/browser/version.
- [ ] Pending NOT_RUN/BLOCKED không được xóa khỏi mandatory matrix.
- [ ] Critical auth/PII/fingerprint failures luôn NO-GO.
- [ ] Release manager/marketing owner approve đúng URLs/build/track.
- [ ] Store/provider state được xác nhận riêng trước campaign launch.
- [ ] Incident runbook có owners/security escalation và kill switch.

### 30.8. Mẫu launch-readiness record

~~~yaml
schemaVersion: 1
campaign:
  code: "dec-safety"
  owner: "GROWTH_OWNER_PLACEHOLDER"
  publicDomain: "go.fieldnotes.example"
  allowedRoutes:
    - "/campaign/{slug}"
    - "/work-orders/{opaque_id}"
  utmAllowlistVersion: "campaign-utm-v2"
  privacyReviewStatus: "PENDING"
android:
  packageName: "com.example.fieldnotes"
  appSigningCertSha256: "ACTUAL_PLAY_APP_SIGNING_CERT"
  assetlinksVerified: "PENDING"
  directColdStartTest: "NOT_RUN"
  installReferrerPlaySupportedTest: "NOT_RUN"
ios:
  bundleId: "com.example.fieldnotes"
  teamOrAppIdPrefix: "VERIFIED_PREFIX_REQUIRED"
  aasaVerified: "PENDING"
  universalLinkColdStartTest: "NOT_RUN"
  afterInstallHandoffModel: "EXPLICIT_OR_FALLBACK"
auth:
  tenantAclNegativeTest: "NOT_RUN"
  pendingRouteConsumeOnce: "NOT_RUN"
  oauthStateAndPkceIsolation: "NOT_RUN"
measurement:
  source: "APPROVED_AGGREGATE_EVENTS"
  denominatorContract: "VERSIONED_FUNNEL_DEFINITION"
  userContentCollection: "DENIED"
  vendorAutoCollectionReview: "PENDING"
release:
  androidBuildId: "ACTUAL_BUILD_ID"
  iosBuildId: "ACTUAL_BUILD_ID"
  finalApproval: "NO_GO_UNTIL_EVIDENCE"
~~~

Mẫu có **placeholders**, không có chứng nhận thực. Với private route, không để template thành một file thực chứa user note IDs. Dữ liệu thực cần đến từ platform verifiers, CI tests, backend policy và provider reports.

### 30.9. Template quyết định STOP/HOLD/GO cho chiến dịch

~~~text
CAMPAIGN_CODE            : [allowlisted code]
LINK_CONTRACT_VERSION    : [approved version]
ANDROID_BUILD            : [release signed identity]
IOS_BUILD                : [release signed identity]
APP_LINK_VERIFICATION    : [actual Android result]
UNIVERSAL_LINK_VERIFY   : [actual iOS result]
COLD_START_TESTS         : [PASS/FAIL/BLOCKED]
AFTER_INSTALL_TESTS      : [SUPPORTED/UNSUPPORTED and outcome]
POST_LOGIN_ACL_TESTS     : [PASS/FAIL/BLOCKED]
PRIVACY_SDK_REVIEW       : [PASS/FAIL/BLOCKED]
FUNNEL_METHODS           : [sources/denominators/windows]
BOT_PREFETCH_HANDLING    : [verified]
VENDOR_MIGRATION_STATUS  : [if applicable]
WEB_FALLBACK             : [verified]
OWNER_APPROVAL           : [authorized actor/time]
DECISION                 : STOP / HOLD / ELIGIBLE_FOR_GO
EVIDENCE                 : [restricted report references]
~~~

**ELIGIBLE_FOR_GO không có nghĩa links đã chạy thành công trên mọi thiết bị**. Sau khi launch, cần tiếp tục giám sát association health, auth denied anomalies, data coverage, privacy incidents và provider outages. User vẫn phải có đường mở Home/web ngay khi attribution vendor không sẵn sàng.

## 31. Nguồn chính thức và quy trình kiểm lại theo phiên bản nền tảng

Các nguồn dưới đây dùng để xác minh **URL association, Play Install Referrer, iOS lifecycle/deferred attribution, privacy policies và SDK deprecation**. Android/iOS browser/OS behavior và provider lifecycle có thể thay đổi. Khi làm bài trong công ty thật, đọc **documentation của đúng SDK, OS, channel, account và ngày triển khai**, không copy một manifest/URL fixture rồi tuyên bố đã verify.

### 31.1. Android App Links, Dynamic App Links và thiết bị

- [Android Developers — About App Links](https://developer.android.com/training/app-links/about)
- [Android Developers — Add Android App Links](https://developer.android.com/training/app-links)
- [Android Developers — Configure website associations and dynamic rules](https://developer.android.com/training/app-links/configure-assetlinks)
- [Android Developers — Troubleshoot App Links](https://developer.android.com/training/app-links/troubleshoot)
- [Android Developers — Verified Android App Links testing](https://developer.android.com/training/app-links/verify-android-applinks)
- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters)
- [Android Developers — Activities and the activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle)
- [Android Developers — Navigation deep links](https://developer.android.com/guide/navigation/design/deep-link)

**Đã đối chiếu với Android docs:** App Links yêu cầu association thông qua **assetlinks.json** chứa package và SHA-256 của signing certificate, cùng intent filter HTTPS phù hợp. Trong Play App Signing cần phân biệt **app signing certificate** với **upload certificate**. **Dynamic App Links** có điều kiện hỗ trợ Android 15+ và Google services; không dùng dynamic routing như giả định chung cho mọi thiết bị.

### 31.2. Google Play Install Referrer và attribution

- [Android Developers — Google Play Install Referrer](https://developer.android.com/google/play/installreferrer)
- [Android Developers — Play Install Referrer Client Library](https://developer.android.com/google/play/installreferrer/library)
- [Google Play Console Help — Deep links](https://support.google.com/googleplay/android-developer/answer/15085657)
- [Google Play — Play App Signing](https://support.google.com/googleplay/android-developer/answer/9842756)

**Đã đối chiếu Play docs:** Install Referrer cung cấp **referrer content và click/install timestamp fields** trên thiết bị có Play Store hỗ trợ. API này không là Universal Link của Android hay một backend authorization receipt. App cần tự khởi tạo client, xử lý lỗi, validate dữ liệu, giảm fields và tách unique first opens khỏi callback retries.

### 31.3. iOS Universal Links, Associated Domains và app lifecycle

- [Apple Developer — Allowing apps and websites to link to your content](https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content)
- [Apple Developer — Supporting Universal Links in your app](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app)
- [Apple Developer — Supporting Associated Domains](https://developer.apple.com/documentation/xcode/supporting-associated-domains)
- [Apple Developer — scene(_:continue:)](https://developer.apple.com/documentation/uikit/uiscenedelegate/scene(_:continue:))
- [Apple Developer — onOpenURL](https://developer.apple.com/documentation/swiftui/view/onopenurl(perform:))
- [Apple Developer — Configuring App Groups](https://developer.apple.com/documentation/xcode/configuring-app-groups)

**Đã đối chiếu Apple docs:** website AASA và signed entitlement phải khớp; app có Scenes nhận link khi **cold launch** qua connection options và khi **đang chạy** qua tiếp tục user activity theo lifecycle. SwiftUI có onOpenURL cho URL input, nhưng framework/scene version cần test. Một URL Universal Link mở website khi app chưa cài **không được giả đã được bảo tồn qua App Store install**.

### 31.4. Apple attribution và quyền riêng tư

- [Apple Developer — AdAttributionKit](https://developer.apple.com/documentation/adattributionkit)
- [Apple Developer — Measuring ad performance with AdAttributionKit](https://developer.apple.com/app-store/ad-attribution/)
- [Apple Developer — SKAdNetwork](https://developer.apple.com/documentation/storekit/skadnetwork)
- [Apple Developer — App privacy details](https://developer.apple.com/app-store/app-privacy-details/)
- [Apple Developer — User privacy and data use](https://developer.apple.com/app-store/user-privacy-and-data-use/)
- [Apple Developer — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files)
- [Google Play Console — Data safety section](https://support.google.com/googleplay/android-developer/answer/10787469)

**Đã đối chiếu Apple docs:** AdAttributionKit hỗ trợ postbacks bảo vệ riêng tư, không mang user/device-specific data để khôi phục từng route. Nguồn attribution, campaign SDK auto-collection, identifiers và dữ liệu gửi vendor cần được đánh giá theo App Privacy/ATT/Google Data safety và luật phù hợp. Không đánh đồng một aggregate install postback với từng cá nhân đã mở nội dung sau login.

### 31.5. Firebase Dynamic Links deprecation và migration

- [Firebase — Dynamic Links Deprecation FAQ](https://firebase.google.com/support/dynamic-links-faq)
- [Firebase — Dynamic Links overview](https://firebase.google.com/docs/dynamic-links)
- [Firebase — Create Dynamic Links (deprecated API)](https://firebase.google.com/docs/dynamic-links/create-links)
- [Firebase — Dynamic Links Android SDK reference](https://firebase.google.com/docs/reference/android/com/google/firebase/dynamiclinks/FirebaseDynamicLinks)

**Lưu ý ngày tháng:** FAQ Firebase mới được truy cập khi soạn bài trong **tháng 12/2026** ghi **ngày dự kiến ngừng dịch vụ 11/01/2027**, nhưng một số bản tài liệu SDK hoặc trang bản địa hóa/cache cũ vẫn ghi **25/08/2025**. Do vậy **không dựa một snapshot trang cũ để khẳng định trạng thái hiện thời**, mà kiểm FAQ chính thức tại thời điểm quyết định migration. Kết luận ổn định là FDL **đã deprecated và không nên tích hợp trong dự án mới**; tổ chức cần chuyển link domain, analytics và deferred flows sang cơ chế còn được hỗ trợ, bảo đảm người dùng có fallback khi liên kết cũ ngừng hoạt động.

### 31.6. Checklist cập nhật kỹ thuật

1. Khi **Android target SDK/OS** thay, test link verification, user domain preference và Activity launch modes trên OS tương ứng.
2. Khi **Play signing key** rotate/reset, rà actual app signing certificate fingerprints và assetlinks.
3. Khi thêm **Android 15+ Dynamic App Links** rules, test fallback trên devices chưa hỗ trợ.
4. Khi đổi **Play Install Referrer Client** version, rà API errors/timing/first-open and privacy contract.
5. Khi đổi **iOS deployment target/SwiftUI/UIKit scene setup**, test initial/warm Universal Link callback paths.
6. Khi đổi **Apple Team/Bundle ID/AASA**, xác minh signed app entitlements và domain association.
7. Khi đổi **ad attribution vendor/SDK**, rà postback definitions, consent, data flows, unsupported cohort và kill-switch.
8. Khi thay **campaign landing/redirect CDN**, test email scanner/bot, open redirect, canonical host and HTTPS.
9. Khi đổi **auth flow/SSO provider**, test OAuth state/PKCE callback, pending route TTL và account switch.
10. Khi đổi **link contract** hoặc resource IDs, version parser, giữ old aliases hoặc safe expired fallback.
11. Khi release **FieldNotes build mới**, ghi source/IPA/AAB hashes, signer/platform build, test environment và links đã test.
12. Khi mở **chiến dịch thật**, quan sát click→app routing→destination with source/denominator; giữ UNKNOWN khi không đủ attribution thay vì ép kết quả.

## 32. Kết luận: theo dõi chiến dịch mà không làm sai đường đi người dùng

Deep link campaign chỉ thành công khi URL **đúng, được nền tảng xác minh, đến đúng app, chờ startup/login đúng cách và chỉ mở nội dung user thực sự được phép xem**. Deferred deep linking là một bài toán khác: sau cài đặt, platform/store có thể **không** cung cấp lại link click trước đó. Ứng dụng cần chiến lược explicit handoff/provider được phê duyệt cùng fallback, không dùng fingerprinting để che lỗ hổng.

### 32.1. Sáu nguyên tắc mang về

1. **Verified links trước hết là bảo đảm domain↔app identity**, không bảo đảm user có quyền vào tài nguyên.
2. **Cold startup/warm callback/after-install là ba tình huống khác nhau**; tests phải đi qua lifecycle thật.
3. **Android Play Install Referrer không là Universal Link hay proof của auth**, và không có mặt trên mọi channel.
4. **iOS Universal Links và AdAttributionKit phục vụ hai mục đích khác nhau**; attribution postback không chứa personal route restoration.
5. **Login không được làm mất route hoặc mở sai tenant**; pending intent có TTL, precedence, consume-once và backend ACL.
6. **Growth metrics phải có nguồn và denominator rõ**, tách bot requests, unique installs, provider-attributed reports, auth completions và authorized destination renders.

### 32.2. Quy trình kiểm trước khi bấm Launch

~~~text
Validate campaign URL/domain ownership and UTM allowlist
  -> Verify Android App Links release-signer association
  -> Verify iOS Universal Links AASA and signed entitlement
  -> Test installed cold and warm lifecycle on both platforms
  -> Test no-app journey and explicit/platform-supported deferred handoff
  -> Test fallback when referral/provider data is unavailable
  -> Test login callback, TTL, account switch and backend authorization
  -> Assert no duplicate navigation or cached cross-tenant content flash
  -> Audit SDK consent/privacy, redirect logs and raw URL/token leaks
  -> Define click/install/open/goal metrics with denominators and uncertainty
  -> Obtain security/mobile/growth approval for exact campaign/builds
  -> Launch with monitoring, incident owner and safe fallback
~~~

### 32.3. FieldNotes: một campaign an toàn dù attribution không đủ

Một kỹ thuật viên có thể click email **field-safety**, cài FieldNotes từ Play hoặc App Store, rồi mở app sau nhiều giờ. Nếu Play Install Referrer có valid public campaign hint, app có thể khôi phục landing sau validation. Nếu iOS không có explicit handoff, app vẫn hiển thị Home và nút tìm chiến dịch; **không hỏi quyền tracking để bắt buộc được dùng app**. Nếu link dẫn đến phiếu thuộc tenant A, tài khoản B phải nhận denied sau server ACL, không thấy ảnh/ghi chú của A. Những trạng thái này cần được ghi **đúng thực tế** trong dashboard; unknown attribution tốt hơn một conversion bịa.

**Mục tiêu của “Theo dõi chiến dịch qua deep link và deferred deep link rồi kiểm thử khởi chạy lạnh, sau cài đặt và sau đăng nhập” là bảo đảm hành trình từ click tới màn hình đích hoạt động có kiểm chứng, bảo vệ dữ liệu và đo tăng trưởng trung thực.** Kết quả của bài này là **tài liệu kiến thức STEP 4**; không có campaign, deep link verification, Play/App Store install, auth, SDK tracking hoặc end-to-end tests nào được thực thi khi soạn tài liệu. Chỉ được ghi GO cho release/campaign sau khi có **actual provider/test/security/privacy evidence và quyết định của người có thẩm quyền**.

