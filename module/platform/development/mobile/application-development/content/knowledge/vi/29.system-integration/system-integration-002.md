# Deep link, app link, universal link và xác minh nguồn đầu vào

## Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt **deep link**, **custom URL scheme**, **Android App Links đã xác minh**, **iOS Universal Links**, web link và đường dẫn điều hướng nội bộ.
- Hiểu cơ chế xác minh mối liên kết **website ↔ ứng dụng** trên Android bằng `assetlinks.json` và trên iOS bằng `apple-app-site-association` cùng **Associated Domains**.
- Cấu hình Android `ACTION_VIEW`, `BROWSABLE`, `DEFAULT`, `android:autoVerify` và iOS Associated Domains/SwiftUI link entry points đúng phạm vi.
- Phân biệt **xác minh quyền xử lý URL của ứng dụng** với **xác thực người dùng** và **ủy quyền xem/sửa một tài nguyên**.
- Thiết kế **URI allowlist, parser thuần, canonicalization, giới hạn tham số, chống open redirect/intent injection/path traversal** trước khi điều hướng.
- Điều phối link đến từ browser, email, QR, notification, widget hoặc ứng dụng bên ngoài qua một **đầu mối xử lý duy nhất**, kể cả cold start, resume và đổi tài khoản.
- Xử lý link trỏ tới phiếu đã xóa, người dùng chưa đăng nhập, dữ liệu offline, phiên hết hạn và request cũ trả về muộn.
- Biết cách kiểm tra **App Links/Universal Links verification**, signing, AASA/DAL hosting và hành vi fallback web trên thiết bị thật.
- Thiết kế ma trận test, log tối thiểu và tiêu chí phát hành cho một tính năng liên kết ngoài an toàn.

## 1. Tình huống xuyên suốt: mở phiếu kiểm tra từ liên kết

Ứng dụng **MOBILE_APPLICATION_DEVELOPMENT** trong bài này là sản phẩm giả định **Field Inspection**, viết native Android và iOS. Kỹ thuật viên quản lý phiếu kiểm tra, ảnh hiện trường, địa điểm thiết bị và bản nháp offline. Một người quản lý gửi đường link từ trang web nội bộ hoặc email để kỹ thuật viên mở đúng phiếu.

Các domain, IDs, tài khoản và thời gian trong bài đều là **dữ kiện học tập giả định**, không phải dịch vụ hay vị trí thật. Domain mẫu thuộc vùng `example.com` được dành cho ví dụ tài liệu; cần thay bằng domain thực mà đội phát triển sở hữu khi triển khai.

| Liên kết | Ý định người dùng | Điều kiện |
| --- | --- | --- |
| `https://field.example.com/inspections/INSP-204` | Xem phiếu INSP-204 | Đăng nhập, đúng tenant và có quyền đọc |
| `https://field.example.com/equipment/EQ-710` | Xem thiết bị EQ-710 | Được phân quyền xem thiết bị |
| `https://field.example.com/inspections/INSP-204?tab=photos` | Mở thẻ ảnh của phiếu | Chỉ mở ảnh sau khi quyền và trạng thái được kiểm |
| `https://field.example.com/inspections/INSP-204?tab=map` | Mở vị trí liên quan | Không tự xin GPS user |
| `fieldinspect://inspection/INSP-204` | Deep link dạng custom scheme đời cũ | Chỉ hỗ trợ với policy riêng, không dùng làm nguồn tin cậy |
| `https://field.example.com/inspections/INSP-999` | Phiếu không còn tồn tại | Hiện NotFound, không tạo phiếu giả |

### 1.1. Đầu ra cần đạt

Khi kỹ thuật viên nhấn link tới INSP-204:

1. Nếu hệ điều hành xác minh domain–app và người dùng chọn mở trong ứng dụng, app nhận URL.
2. App **kiểm URL ngay tại biên**, chỉ chấp nhận scheme, host, path và query đã định nghĩa.
3. App chuyển URL thành **ý định mở phiếu có cấu trúc**: `OpenInspection(id=INSP-204, tab=...)`.
4. Nếu chưa có phiên đăng nhập, lưu **pending target tối thiểu** rồi chuyển tới login.
5. Sau login, app kiểm **tenant/user/session**, fetch phiếu hiện hành từ repository/backend.
6. Nếu được phép, mở đúng màn chi tiết; nếu không, hiển thị Forbidden/NotFound phù hợp.
7. Nếu link đến hai lần hoặc từ nhiều callback, app không mở hai màn trùng hoặc thực thi lệnh hai lần.
8. Nếu không có ứng dụng hoặc association không hoạt động, **trang web HTTPS** vẫn cho người dùng xem/đăng nhập theo quyền hoặc có thông điệp hợp lý.

### 1.2. Một liên kết không phải một lệnh đã được ủy quyền

Người gửi có thể tạo chuỗi:

~~~text
https://field.example.com/inspections/INSP-204
~~~

Nhưng **biết URL/ID không cấp quyền xem phiếu**. Tài nguyên vẫn phải được backend kiểm quyền như khi user tìm phiếu trong app. Link chỉ là **đường dẫn điều hướng có điều kiện**, không phải proof-of-authorization.

### 1.3. Tiêu chí nghiệm thu cơ bản

- Không bấm nhầm link mà bị **xóa, duyệt hay gửi phiếu**.
- URL độc hại có host giống mắt người, port bất thường, path mã hóa hoặc query thừa **không vượt parser**.
- Cold start, warm start, app foreground và link từ notification đều mở **đúng một đích**.
- Link bị hết quyền/đổi tenant không hiển thị cache riêng tư của tài khoản trước.
- Verification file được phân phối qua **HTTPS, đúng tên, đúng domain, đúng app signing**.
- Link mở browser thay vì app trong những trường hợp do OS/user kiểm soát **không bị coi mặc nhiên là lỗi nghiệp vụ**.
- Có bài test trên **bản app đã ký** và trên thiết bị/OS thực mục tiêu, không chỉ unit parser.

## 2. Bốn loại liên kết và ba tầng tin cậy

### 2.1. Phân biệt thuật ngữ

| Thuật ngữ | Cấu trúc | Ai quyết định app mở? | Độ tin cậy |
| --- | --- | --- | --- |
| Web URL | `https://field.example.com/inspections/INSP-204` | Browser/OS/user | URL công khai, không tự xác thực user |
| Generic deep link | Bất cứ link dẫn vào màn trong app | Ứng dụng và cơ chế điều hướng | Khái niệm hành vi, không phải cơ chế bảo mật |
| Custom scheme | `fieldinspect://inspection/INSP-204` | OS handler registration/user | Scheme không ràng buộc sở hữu domain |
| Android App Link | HTTPS + Intent filter + Digital Asset Links verification | Android domain verification/user preferences | Xác minh mối liên kết website–package/signature |
| iOS Universal Link | HTTPS + Associated Domains + AASA | iOS domain association/user/browser context | Xác minh mối liên kết website–TeamID.BundleID |

**Deep link** là thuật ngữ rộng: nó mô tả ý định mở sâu vào một nội dung, không tự chỉ rõ URL đã được verified. Android App Link và iOS Universal Link là **hai cơ chế web-to-app association** có bảo vệ tốt hơn custom scheme.

### 2.2. Ba câu hỏi bảo mật tách biệt

1. **OS routing:** Website có liên kết với app đã ký/bundle đúng không? App có nhận URL không?
2. **Input validation:** Chuỗi URL có đúng contract, không chứa tham số độc hại/không mơ hồ không?
3. **Business authorization:** Người đang đăng nhập có quyền truy cập/tương tác với tài nguyên này không?

Pass câu (1) **không** bỏ qua câu (2) và (3). User có thể click link độc hại trên một trang khác tới một domain thật; app nhận được link verified với tham số chưa hợp lệ. Cần kiểm nguồn và giá trị như **dữ liệu từ biên không tin cậy**.

### 2.3. Sơ đồ từ URL đến domain

~~~mermaid
flowchart TB
    SOURCE["Browser / email / QR / notification / app khác"] --> OS{"OS app association / user choice"}
    OS -->|App receives| ENTRY["Untrusted URI entry point"]
    OS -->|Browser| WEB["HTTPS web fallback"]
    ENTRY --> PARSER["Strict URL parser + allowlist"]
    PARSER -->|Invalid| REJECT["Reject safely; no side effects"]
    PARSER -->|Valid| TARGET["Structured pending navigation target"]
    TARGET --> AUTH["Current session + tenant check"]
    AUTH --> REPO["Fetch current resource + server authZ"]
    REPO -->|Allowed| ROUTE["Open route once"]
    REPO -->|No access / missing| FALLBACK["Forbidden / NotFound / Login"]
~~~

### 2.4. Custom scheme: ích lợi và rủi ro

Custom scheme đơn giản để mở app từ một ứng dụng khác:

~~~text
fieldinspect://inspection/INSP-204
~~~

Nhưng:

- Scheme name không phải chứng minh quyền sở hữu website.
- Ứng dụng khác có thể đăng ký cùng scheme; hành vi OS/ưu tiên có thể khác.
- Dễ bị truyền tham số tùy ý từ nguồn ngoài app.
- Không có web fallback tự nhiên như URL HTTPS.
- Không nên truyền access token/session secret qua query.

**Ưu tiên liên kết HTTPS đã xác minh cho link chia sẻ từ email, web và QR**. Giữ custom scheme nếu có integration legacy/SDK callback thực sự cần, với parser/authorization tách biệt và policy giảm dần.

### 2.5. Kể cả link verified cũng có thể bị chia sẻ cho người sai

~~~text
Manager sends INSP-204 link to U7.
U7 forwards link to U8.
U8 opens app with verified URL.
~~~

Nếu U8 không được phân công/quyền đọc, **backend trả Forbidden/NotFound theo policy**, không hiển thị title/images trong cache. Domain verification chỉ chứng minh app có mối liên kết hợp lệ với domain, không chứng minh người đã bấm là U7.

### 2.6. Các nguồn đầu vào cần cùng tiêu chuẩn

| Nguồn | Đường vào | Tin cậy mặc định? |
| --- | --- | --- |
| Email/chat/QR | HTTPS URL mở qua OS | Không |
| Browser website | Web link/Universal Link/App Link | Không cho quyền truy cập tài nguyên |
| Android external Intent | `ACTION_VIEW` + `data` | Không |
| iOS scene/user activity | `NSUserActivity.webpageURL` | Không |
| Push notification | Payload `targetUrl` hoặc `entityId` | Không |
| Share extension/widget | Shared URL/context | Không |
| Internal navigation | App-created typed route | Tin hơn về cấu trúc, nhưng vẫn kiểm authZ khi fetch |

Đừng bỏ parser chỉ vì nguồn vào là **push của backend**: payload có thể cũ, bị duplicate, chứa path không đúng version hoặc đến khi user đã chuyển tài khoản.

## 3. Thiết kế URL contract trước khi viết manifest hay entitlement

### 3.1. URL contract cho Field Inspection

| Pattern được hỗ trợ | Ý nghĩa | Query hợp lệ |
| --- | --- | --- |
| `/inspections/{id}` | Mở chi tiết phiếu | `tab=overview/photos/map` (tùy chọn) |
| `/equipment/{id}` | Mở thiết bị | Không query trong phiên bản này |
| `/invites/{token}` | Mở invitation flow riêng | Không đi qua parser của phiếu; token có quy tắc bảo mật riêng |
| `/help` | Web-only trong ví dụ | Không bắt app mở |
| `/admin/*` | Web-only trong ví dụ | Không route mobile |

Để đơn giản, các ID học tập tuân:

~~~text
Inspection ID: ^INSP-[0-9]{1,8}$
Equipment ID:  ^EQ-[0-9]{1,8}$
~~~

Đây là **giả định của bài**, không phải chuẩn toàn cầu. Nếu production dùng UUID/ULID hay mã có chữ cái, phải cập nhật contract và test tương ứng.

### 3.2. Thông tin được phép đưa vào URL

Nên đưa **reference có thể tra cứu sau xác thực**:

~~~text
https://field.example.com/inspections/INSP-204?tab=photos
~~~

Không đưa:

~~~text
https://field.example.com/inspections/INSP-204
  ?sessionToken=supersecret
  &customerFullName=...
  &gps=10.123456,106.123456
~~~

URL có thể nằm trong lịch sử browser, logs, email forwarding, analytics, previews, screenshots và referer theo chính sách. **Không đưa bí mật hoặc dữ liệu nhạy cảm vào query** nếu không có thiết kế token bảo mật riêng.

### 3.3. Mở màn hình khác với thực thi lệnh

Contract đúng:

~~~text
GET-like navigation intent:
  /inspections/INSP-204
  /equipment/EQ-710
~~~

Không dùng:

~~~text
https://field.example.com/inspections/INSP-204?action=delete
https://field.example.com/inspections/INSP-204?action=approve
~~~

để thực thi thay đổi chỉ bằng việc mở URL. Việc click/preview/prefetch hoặc link scanner có thể kích hoạt truy cập mà không có user intent làm thay đổi dữ liệu. Với thay đổi quan trọng, mở màn hình xác nhận có kiểm quyền, sau đó dùng API command riêng có CSRF/authorization/idempotency/expected version tùy mô hình.

### 3.4. Version và backward compatibility

Một URL được gửi trong email có thể tồn tại nhiều năm. Nếu app đổi cấu trúc route:

~~~text
Legacy: /inspection?id=INSP-204
Current: /inspections/INSP-204
~~~

Phải xác định:

- Có redirect web có kiểm soát sang link mới không?
- Android/iOS có cùng path patterns đã association không?
- Khi API parser hỗ trợ legacy, có giới hạn và migration không?
- Khi link không còn hỗ trợ, có trang fallback với hướng dẫn hợp lý không?

**Không tự mở rộng allowlist vô hạn để tương thích mọi chuỗi từng xuất hiện**; các route cũ cũng cần validation và authZ.

### 3.5. Xác thực nguồn đầu vào thực chất là gì?

Khi bài này nói **“xác minh nguồn đầu vào”**, cần phân biệt:

1. **Nguồn website đã được xác minh với hệ điều hành** (Android assetlinks/AASA).
2. **Nguồn URI do component nào gửi tới app**: có thể là bất kỳ app/browser/QR, không tự chứng thực bên gửi.
3. **Nguồn dữ liệu/đích tài nguyên thật**: backend được xác thực, dữ liệu có quyền và không stale.

Không dựa vào `Referer`, Android calling package hay chỉ `NSUserActivityTypeBrowsingWeb` làm **bằng chứng ủy quyền**. Đó là metadata/hành vi routing, không phải lời xác nhận user có quyền mở nội dung.

## 4. Android: cơ chế Intent và App Links đã xác minh

### 4.1. ACTION_VIEW là cổng vào hệ điều hành

Trên Android, một đường link web có thể được biểu diễn thành `Intent` với:

~~~text
action = android.intent.action.VIEW
data   = https://field.example.com/inspections/INSP-204
categories include BROWSABLE in matching intent filter
~~~

Hệ thống giải quyết Intent theo **filters, verified domains, lựa chọn mặc định của user, trạng thái cài đặt và phiên bản Android**. App có thể được mở trực tiếp, hiện lựa chọn, hoặc browser xử lý. Đừng coi “có intent filter” là bằng chứng App Link đã được verified.

### 4.2. AndroidManifest.xml minh họa

Trong Activity phụ trách điều hướng ngoài app:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true"
    android:launchMode="singleTop">

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />

        <data
            android:scheme="https"
            android:host="field.example.com"
            android:pathPrefix="/inspections/" />

        <data
            android:scheme="https"
            android:host="field.example.com"
            android:pathPrefix="/equipment/" />
    </intent-filter>
</activity>
~~~

Đây là phần trích **manifest minh họa**, không phải manifest đầy đủ; `MainActivity` phải tồn tại. `android:exported="true"` là cần thiết để Activity nhận đường vào từ app bên ngoài. **Một Activity exported là biên không tin cậy**: phải parse URI và kiểm quyền trước khi chuyển vào app.

Trong một `intent-filter` có nhiều thẻ `data`, Android có quy tắc kết hợp các thuộc tính; tránh trộn **nhiều host, scheme và path không cùng ý nghĩa** một cách tùy tiện vì có thể tạo tập URL rộng hơn dự tính. Nếu cần host với security policy khác, thường dễ kiểm soát hơn khi tách filters thích hợp và dùng allowlist trong code.

### 4.3. Vai trò từng khai báo

| Thành phần | Mục đích |
| --- | --- |
| `ACTION_VIEW` | Đường vào dùng để xem một tài nguyên |
| `DEFAULT` | Cho phép resolver chọn Activity trong các trường hợp thông thường |
| `BROWSABLE` | Cho phép đường vào từ browser/ngữ cảnh web |
| `android:autoVerify="true"` | Yêu cầu OS thực hiện domain verification cho web links |
| `https + host` | Website được liên kết |
| `pathPrefix` | Giới hạn đường được Activity ứng viên nhận theo manifest |
| `android:exported="true"` | Cho phép component được gọi từ bên ngoài |

**`autoVerify` không tự bảo đảm verification thành công.** Website phải phục vụ một file Digital Asset Links hợp lệ và package/signature phải khớp.

### 4.4. Không khai tất cả URL nếu app chỉ hỗ trợ hai route

Nếu app chỉ biết `/inspections/{id}` và `/equipment/{id}`, intent filter rộng toàn domain có thể làm app nhận cả `/help`, `/reset-password`, `/admin`. Có thể có lý do dùng filter rộng để hỗ trợ Android 15+ Dynamic App Links, nhưng phải xét **fallback trên Android 14 trở xuống** và kiểm parser. Không tự chọn filter rộng chỉ để “bắt được mọi link”.

### 4.5. App Links không phải custom scheme

Một custom scheme Android cũng có thể khai `VIEW` + `BROWSABLE`:

~~~xml
<intent-filter>
    <action android:name="android.intent.action.VIEW" />
    <category android:name="android.intent.category.DEFAULT" />
    <category android:name="android.intent.category.BROWSABLE" />
    <data
        android:scheme="fieldinspect"
        android:host="inspection" />
</intent-filter>
~~~

Đây **không phải verified Android App Link**: không có liên kết domain HTTPS/assetlinks đối với custom scheme. Nếu hỗ trợ legacy, đặt **parser legacy riêng**, không tự chuyển một scheme không verified thành trusted domain request.

### 4.6. Android 12+ và việc người dùng chọn app mặc định

Trên nhiều bản Android hiện đại, web intent chưa verified thường được xử lý bởi browser theo default behavior thay vì tự mở app ngay. User có thể thay đổi “Open supported links”, hoặc thiết bị có phiên bản/quy trình verification khác. **Phải test cả kết quả system resolver lẫn parser trong app**, không chỉ thử launch Activity bằng lệnh cưỡng ép package.

## 5. Android: assetlinks.json chứng minh website cho phép app xử lý link

### 5.1. Vị trí lưu file bắt buộc

Với host `field.example.com`, website cần phục vụ:

~~~text
https://field.example.com/.well-known/assetlinks.json
~~~

Điều kiện quan trọng:

- HTTPS với chứng chỉ TLS hợp lệ.
- File công khai, không yêu cầu đăng nhập/cookie/VPN với thiết bị người dùng.
- Không trả 301/302 redirect sang host hoặc path khác.
- Đúng response type `application/json` và JSON hợp lệ.
- Mỗi host được khai phải có cấu hình verification phù hợp; `field.example.com` không tự thay `www.field.example.com`.
- Kiểm hoạt động từ mạng/thiết bị ngoài môi trường dev.

### 5.2. JSON Digital Asset Links

~~~json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldinspection",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99"
      ]
    }
  }
]
~~~

Đây là **fingerprint 32 byte giả định** để minh họa định dạng, **không phải khóa/chứng thư thật**. Trong hệ thống thực:

1. `package_name` phải khớp **applicationId được cài đặt**, không tự dùng namespace của source nếu khác.
2. SHA-256 certificate fingerprint phải lấy từ **chứng thư thực ký binary trên thiết bị người dùng**.
3. Nếu dùng **Google Play App Signing**, signing certificate phân phối bởi Google Play có thể khác **upload key** hoặc debug key.
4. Nếu nhiều build variants/signing khác nhau cùng dùng domain, cần policy riêng, không để debug/production lẫn nhau ngoài nhu cầu có kiểm soát.

### 5.3. Những kiểu lỗi xác minh thường gặp

| Hiện tượng | Nguyên nhân cần kiểm |
| --- | --- |
| App debug mở link, bản release không | SHA-256/debug và Play app signing khác |
| HTTP 200 trong browser nhưng verification fail | JSON malformed, redirect, MIME, TLS, public access |
| `field.example.com` được verified, `www.field.example.com` không | Host khác, thiếu file/entry |
| Android 12+ link vẫn vào browser | Domain chưa verified, user preference, filter sai hoặc web context |
| Một app khác mở cùng link | Domain association/conflict/user choice/candidate app khác |
| Đổi file mà device vẫn dùng rule cũ | Caching/verification refresh chưa chạy |

### 5.4. Chứng thư ký, upload và phân phối

~~~text
Local debug build:
  package = com.example.fieldinspection.debug
  signature = debug certificate

Play-distributed release:
  package = com.example.fieldinspection
  signature = Play App Signing certificate
~~~

Nếu manifest `host=field.example.com` nhưng assetlinks chỉ có release package, debug app khác ID chưa chắc được verified. Đội phát triển có thể dùng `dev.field.example.com` cho build nội bộ và `field.example.com` cho production, với file và credentials tương ứng.

### 5.5. Tại sao HTTPS verification mạnh hơn custom scheme?

Digital Asset Links tạo **tuyên bố từ phía website rằng app package/signature cụ thể được phép mở các URL liên quan**. Người dùng có thêm cơ chế OS routing ít mơ hồ hơn. Nhưng nó vẫn không chứng minh:

- URL chắc do người quản lý tạo.
- Link là “an toàn” về tham số.
- Người dùng đã đăng nhập đúng tài khoản.
- Resource INSP-204 chưa bị xóa/hết hạn.
- Người đang giữ link có quyền mở phiếu.

### 5.6. Không để API verification file thành nguồn quyền ứng dụng

`assetlinks.json` phải công khai và chủ yếu chứa metadata liên kết ứng dụng; không đặt token, private API keys, thông tin khách hàng hoặc danh sách người dùng vào file. Không dùng việc app đã verified domain để bỏ qua Backend Access Control trên `GET /inspections/{id}`.

## 6. Android 15+ Dynamic App Links và ranh giới tương thích

### 6.1. Điều gì thay đổi?

Trên **Android 15 (API 35)+ với Google services có hỗ trợ**, Android có thể đọc **dynamic_app_link_components** từ `assetlinks.json` và kết hợp với phạm vi khai báo tĩnh trong manifest. Server có thể **tinh chỉnh** đường dẫn, query/fragment và các điều kiện exclude mà app xử lý, trong phạm vi filter đã khai báo.

Không được hiểu rằng cập nhật JSON sẽ lập tức thay cấu hình mọi thiết bị: việc refresh có độ trễ, phụ thuộc version/Google services, và **Android 14 trở xuống không hỗ trợ các dynamic matching rules này**.

### 6.2. Ví dụ dynamic rules khái niệm

~~~json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.fieldinspection",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99"
      ]
    },
    "relation_extensions": {
      "delegate_permission/common.handle_all_urls": {
        "dynamic_app_link_components": [
          {"/": "/inspections/*"},
          {"/": "/equipment/*"},
          {"/": "*", "exclude": true}
        ]
      }
    }
  }
]
~~~

Ví dụ thể hiện nguyên lý **cho phép hai nhóm path và loại các path khác**. Bộ rule thật cần được kiểm với manifest tương thích, Android/Google services version và tài liệu Digital Asset Links hiện hành. **Không dùng ví dụ này như cấu hình deploy sẵn**, vì fingerprint và domain giả, và manifest có thể đang giới hạn phạm vi khác.

### 6.3. Dynamic rules không thể mở rộng vượt manifest

Nếu manifest chỉ cho `/inspections/*`, rule server thêm `/equipment/*` **không tự biến đường ngoài phạm vi tĩnh thành hợp lệ**. Phần rộng nhất của intent filter tĩnh đặt **giới hạn tối đa**; rules dynamic chỉ tinh chỉnh trong giới hạn đó.

### 6.4. Bẫy Android 14 trở xuống

Nếu manifest chỉ khai scheme + host và app hy vọng `assetlinks.json` dynamic lọc đường:

~~~text
Manifest: https://field.example.com/*
Dynamic rules: only /inspections/*
~~~

Android 15+ hỗ trợ rule dynamic theo điều kiện, nhưng Android 14 trở xuống có thể nhận mọi path thuộc host nếu không có path restriction tĩnh. Vì vậy sản phẩm hỗ trợ Android cũ cần:

- Giữ **static path restrictions** phù hợp cho các routes thực cần mở.
- Hoặc dùng hướng dẫn backward compatibility chính thức khi chuyển sang dynamic-only và chấp nhận hành vi fallback đã được thiết kế.
- Luôn có **in-app parser strict** để từ chối `/admin` hoặc `/reset-password` dù Activity được OS mở.

### 6.5. Không dựa duy nhất vào dynamic excludes cho security

Một rule server-side có thể chưa được thiết bị refresh hoặc bị fallback khi sai cấu trúc. Security **phải kiểm lại ở parser/backend**. Exclude rule phục vụ **routing UX**, không phải authorization boundary.

### 6.6. Khi nào dùng Dynamic App Links?

Phù hợp khi website cần mở/đóng một số landing paths mà không phát hành app mới, và có ma trận compatibility. Không cần dùng cho ứng dụng chỉ có hai routes ổn định từ nhiều năm, nơi manifest tĩnh/assetlinks đơn giản dễ bảo trì hơn.

### 6.7. Thay rule phải có rollback/test

Một thay đổi sai trong `assetlinks.json` có thể làm link không vào app hoặc bắt quá rộng. Cần:

1. Review JSON/schema/domain/manifest scope.
2. Test với Android 14, Android 15+ và thiết bị Google services tương ứng.
3. Theo dõi verification/dynamic rules và UX fallback.
4. Giữ khả năng rollback file website.
5. Không giả rollback trên server là **tức thời** trên mọi thiết bị do caching.

## 7. Android: tiếp nhận Intent ở cold start và khi app đang chạy

### 7.1. Những entry points phải quản lý

| Trạng thái app | Điểm tiếp nhận thường gặp | Lưu ý |
| --- | --- | --- |
| Chưa có process | `Activity.onCreate(intent)` | Chờ app/session/NavHost sẵn sàng |
| Activity đã tồn tại, nhận intent mới | `onNewIntent(intent)` tùy launchMode/flags | Không xử lý hai lần |
| Sau rotation/recreation | Saved state/Activity recreation | Không phát lại navigation đã consume |
| Process chết khi login | Pending target được khôi phục theo policy | Không tin snapshot phiên trước |
| Notification content tap | Activity PendingIntent/typed route | Dùng cùng parser/pipeline |

Không dùng một boolean toàn cục `fromDeepLink=true` để quyết định màn mở: nếu hai links đến gần nhau, boolean không chứa được **link nào và thứ tự nào**.

### 7.2. Activity tiếp nhận và tách parser

~~~kotlin
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Setup application state / Compose content ở dự án thật.
        if (savedInstanceState == null) {
            acceptExternalIntent(intent)
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        acceptExternalIntent(intent)
    }

    private fun acceptExternalIntent(source: Intent?) {
        if (source?.action != Intent.ACTION_VIEW) return
        val uri: Uri = source.data ?: return
        val target = InspectionLinkParser.parse(uri) ?: return
        // Chuyển target vào DeepLinkCoordinator có owner/lifecycle rõ.
        // Không navigate ngay khi NavHost/session chưa sẵn.
    }
}
~~~

Đây là **khung nhận Intent**, không phải Activity hoàn chỉnh. `InspectionLinkParser` được định nghĩa ở mục 8. Việc dùng `savedInstanceState == null` là ví dụ để tránh xử lý initial Intent lặp khi Activity được recreate; một ứng dụng thật phải giải quyết **pending target chưa xử lý** khi process death và app state restoration, không chỉ bỏ qua URI khi có saved state.

### 7.3. Vì sao `onNewIntent` quan trọng?

Khi app mở và user nhấn một App Link khác, Android có thể chuyển Intent tới instance hiện có **tùy launchMode/flags/stack**. Nếu chỉ đọc `intent.data` trong `onCreate`, app có thể mở nội dung cũ hoặc không phản ứng. Ngược lại, xử lý cả `onNewIntent` và lifecycle observer không có dedup sẽ mở hai màn.

### 7.4. Không làm network ngay trong lifecycle callback

Sai:

~~~kotlin
override fun onNewIntent(intent: Intent) {
    super.onNewIntent(intent)
    // SAI: gọi API đồng bộ, chặn main thread,
    // rồi tự đổi màn trước khi session init.
}
~~~

Đúng hơn:

~~~text
Android Intent
  -> parse strict thành Target
  -> coordinator queue target
  -> auth initialized?
       no: store pending target + show Login
       yes: fetch current entity + authZ
  -> navigate once on main thread
~~~

Navigation action là một intent ứng dụng, không nên khiến Activity lifecycle tự mang toàn bộ domain repository hoặc database code.

### 7.5. Nhiều intents đến gần nhau

~~~text
t0: link tới INSP-204
t1: đang login
t2: link tới EQ-710
t3: login xong
~~~

Sản phẩm phải chọn policy:

- **Last explicit user intent wins:** mở EQ-710, bỏ target cũ.
- **Queue theo thứ tự:** mở trước INSP-204 rồi EQ-710, nhưng cần tránh spam điều hướng.
- **Hỏi người dùng:** nếu cả hai liên kết đều quan trọng và chưa xử lý.

Đối với màn đọc phiếu từ một link user vừa nhấn, **last-intent-wins** thường đơn giản; tuy nhiên phải có design decision. Không âm thầm mở INSP-204 sau khi user đã chọn EQ-710.

### 7.6. Tách Activity launch intents khỏi action khác

Ứng dụng có thể nhận cả:

~~~text
ACTION_VIEW -> deep link URI
ACTION_SEND -> chia sẻ nội dung (một use case khác)
Notification typed extras -> internal route reference
OAuth callback -> auth flow riêng
~~~

Không gom mọi `intent.data`/`EXTRA_TEXT` thành một URL rồi chuyển cho cùng code. Mỗi source có format, quyền và rủi ro riêng. **OAuth authorization response** đặc biệt cần `state/PKCE`, không đi vào parser hiển thị phiếu thông thường.

## 8. Android: xây parser URL allowlist để biến dữ liệu thô thành route

### 8.1. Parser phải là hàm không có side effects

Một parser lý tưởng:

~~~text
Input: Android Uri
Output: OpenInspection(id,tab) | OpenEquipment(id) | Reject
No database access.
No network request.
No permission request.
No navigation performed.
~~~

Khả năng kiểm thử độc lập giúp phát hiện `evil.example.com`, `field.example.com.evil.test`, encoded slash, duplicate params hoặc ID quá dài mà không cần chạy map hay UI.

### 8.2. Kotlin: kiểu route có cấu trúc

~~~kotlin
sealed interface ExternalTarget {
    data class Inspection(
        val id: String,
        val tab: InspectionTab
    ) : ExternalTarget

    data class Equipment(
        val id: String
    ) : ExternalTarget
}

enum class InspectionTab {
    Overview, Photos, Map
}
~~~

Một target như `Inspection("INSP-204", Photos)` **không chứa URL tùy ý**, không có `action=delete`, không cấp quyền truy cập. ViewModel dùng target này để truy vấn repository.

### 8.3. Kotlin: parser nghiêm ngặt cho contract giả định

~~~kotlin
import android.net.Uri

object InspectionLinkParser {
    private const val HOST = "field.example.com"

    private val inspectionPath =
        Regex("^/inspections/(INSP-[0-9]{1,8})$")
    private val equipmentPath =
        Regex("^/equipment/(EQ-[0-9]{1,8})$")

    fun parse(uri: Uri): ExternalTarget? {
        if (!uri.scheme.equals("https", ignoreCase = true)) {
            return null
        }
        if (!uri.host.equals(HOST, ignoreCase = true)) {
            return null
        }
        // Contract này không cho phép userinfo hoặc explicit port.
        if (uri.encodedAuthority?.contains('@') == true ||
            uri.port != -1
        ) return null
        if (uri.encodedFragment != null) return null

        val rawPath = uri.encodedPath ?: return null
        // Paths chỉ hỗ trợ ASCII chữ số, dấu / và -;
        // cấm percent-encoding để tránh %2F, %252F, dot segments.
        if (rawPath.contains('%') || rawPath.contains('\\')) {
            return null
        }

        inspectionPath.matchEntire(rawPath)?.let { match ->
            val tab = when (uri.encodedQuery) {
                null, "", "tab=overview" -> InspectionTab.Overview
                "tab=photos" -> InspectionTab.Photos
                "tab=map" -> InspectionTab.Map
                else -> return null
            }
            return ExternalTarget.Inspection(
                id = match.groupValues[1],
                tab = tab
            )
        }

        equipmentPath.matchEntire(rawPath)?.let { match ->
            if (uri.encodedQuery != null) return null
            return ExternalTarget.Equipment(
                id = match.groupValues[1]
            )
        }

        return null
    }
}
~~~

Code này **cố ý từ chối mọi path/query percent-encoded** vì ID và tab của ví dụ hoàn toàn ASCII. Trong sản phẩm có Unicode/encoded IDs thật, không nên cấm `%` một cách máy móc; phải định nghĩa grammar rõ, dùng parser chuẩn, **canonicalize và validate một lần nhất quán**, tránh double-decode. Với query khác, phải chống duplicate keys và ambiguous decoding.

### 8.4. Những input parser phải loại

~~~text
http://field.example.com/inspections/INSP-204
https://field.example.com.evil.test/inspections/INSP-204
https://field.example.com@evil.test/inspections/INSP-204
https://field.example.com:8443/inspections/INSP-204
https://field.example.com/admin
https://field.example.com/inspections/../../admin
https://field.example.com/inspections/INSP-204%2Fdelete
https://field.example.com/inspections/INSP-204?tab=photos&tab=map
https://field.example.com/inspections/INSP-204?action=delete
https://field.example.com/inspections/INSP-204#javascript:...
~~~

Một vài URL có thể bị URL parser/browser normalize từ trước. **Test tại mức raw input và normalized Uri nhận được trên từng nền tảng**, không mặc định string gốc còn nguyên. Contract strict giúp không có hai cách diễn đạt khác nhau vô tình trỏ vào cùng command.

### 8.5. Allowlist khác blacklist

Sai:

~~~kotlin
// SAI: chấp nhận mọi host có chuỗi "field.example.com"
val trusted = uri.toString().contains("field.example.com")
~~~

Đúng theo contract: kiểm **`scheme` và `host` đã parse**, port, path grammar và query grammar. Không dựa vào substring, `startsWith("https://field.example.com")`, hoặc chỉ `endsWith("example.com")` khi có host phụ không kiểm soát.

### 8.6. Reject không có nghĩa làm crash

Nếu link không thuộc allowlist:

- Không navigate tới một route mơ hồ.
- Không gọi API đọc phiếu, không xin permission.
- Không tự mở một URL khác dựa vào query `redirect`.
- Có thể hiển thị màn “Liên kết không hỗ trợ” hoặc web fallback **đã xác minh** theo product contract.
- Log một **reason code** không chứa nguyên URL nhạy cảm.

Không tự mở web browser tới URL bị parser reject nếu không kiểm lại destination (tránh biến app thành **open redirect/URL launcher**).

## 9. Android: kiểm tra domain verification và lỗi triển khai

### 9.1. Hai phép kiểm khác nhau

1. **OS verification test:** domain có trạng thái verified, và user setting cho phép app mở link không?
2. **Intent routing/parser test:** khi Activity nhận một URI, app có parse/navigate an toàn không?

Một lệnh test chỉ định thẳng package có thể **bỏ qua một số lựa chọn resolver** và không chứng minh domain đã verified. Không trộn kết quả.

### 9.2. ADB kiểm verification (minh họa lệnh để chạy trên môi trường test)

~~~bash
adb shell pm verify-app-links --re-verify com.example.fieldinspection
adb shell pm get-app-links com.example.fieldinspection
adb shell pm get-app-links --user cur com.example.fieldinspection
~~~

Kết quả cần đọc **trạng thái domain và user selection**, không chỉ xem app có mở được bằng một intent cưỡng ép. Việc verification có thể bất đồng bộ; cho thiết bị thời gian hoàn tất và kiểm mạng/website.

### 9.3. ADB gửi VIEW Intent

~~~bash
adb shell am start \
  -a android.intent.action.VIEW \
  -c android.intent.category.BROWSABLE \
  -d "https://field.example.com/inspections/INSP-204"
~~~

Trong môi trường Windows PowerShell, ký tự xuống dòng của shell khác Bash; có thể viết lệnh một dòng thay vì dùng `\\` continuation. Kiểm Activity resolver có chọn đúng app không, rồi kiểm app mở đúng phiếu khi user có quyền.

### 9.4. Kiểm cả browser fallback

Test:

- App **chưa cài**: link web hiển thị được bằng HTTPS, không auto mất nội dung.
- App cài nhưng domain **unverified**: kiểm browser/user prompt theo OS.
- App đã verified nhưng user **tắt Open supported links**: tôn trọng lựa chọn.
- Link tới `/admin`: web xử lý, app không cố navigate.
- User có nhiều app variant cùng khai host: test conflict, không đoán package nào thắng.

### 9.5. Kiểm signed release thật

Chữ ký debug và Play App Signing có thể khác. Một bản debug mở App Link tốt chưa chứng minh bản người dùng cài từ store đã được verified. Tập kiểm thử cần:

~~~text
Package/applicationId
Signing certificate SHA-256
Install source / release track
Android OS version
Host and exact link
System domain verification state
User Open supported links settings
Observed target / error / web fallback
~~~

### 9.6. Diagnostic từ website

Nếu thiết bị báo verification fail:

1. Kiểm HTTPS response trực tiếp tại `/.well-known/assetlinks.json`.
2. Kiểm redirect, cert chain, content type, JSON schema.
3. Kiểm package ID và **signing fingerprint của binary phân phối**.
4. Kiểm host declaration trong merged manifest.
5. Re-verify và kiểm trạng thái OS.
6. Nếu dùng Android 15+ dynamic rules, kiểm syntax và static maximum scope.

Không sửa parser để “cho qua mọi URL” chỉ vì verification đang hỏng. Đó là hai lỗi độc lập.

## 10. iOS: Universal Links hoạt động như thế nào?

### 10.1. Một HTTPS URL dùng cho web và app

Universal Link là một URL HTTPS bình thường:

~~~text
https://field.example.com/inspections/INSP-204
~~~

Khi người dùng nhấn link trong ngữ cảnh iOS hỗ trợ và hệ điều hành đã xác minh website–app, app có thể được mở trực tiếp và nhận một `NSUserActivity` hoặc callback tương ứng. Nếu app không cài hoặc không được OS chọn, URL vẫn là địa chỉ web hoạt động.

**Không gửi user tới custom scheme như lựa chọn duy nhất** nếu mục đích là chia sẻ link trong email/web: `https` có fallback tự nhiên và có bảo vệ associated domains.

### 10.2. Hai nửa của liên kết

| Nửa website | Nửa ứng dụng iOS |
| --- | --- |
| Domain có HTTPS certificate đúng | App được ký và có Team ID/Bundle ID đúng |
| `apple-app-site-association` (AASA) công khai | Associated Domains entitlement |
| `applinks.details` khai appIDs/components | `applinks:field.example.com` |
| Path patterns website cho phép | App xử lý `NSUserActivity.webpageURL` an toàn |

Hệ điều hành kiểm **mối liên kết của domain với app**. Nó không kiểm business role của kỹ thuật viên khi xem INSP-204; backend vẫn phải làm việc đó.

### 10.3. Đường đến AASA

Với domain ví dụ:

~~~text
https://field.example.com/.well-known/apple-app-site-association
~~~

Tên file **không có đuôi `.json`**. Cấu hình cần:

- HTTPS và chứng chỉ hợp lệ.
- Không redirect cho endpoint verification.
- File JSON hợp lệ với cấu trúc `applinks` và app identifiers.
- Có thể truy cập công khai theo quy tắc Apple, không bị WAF/VPN yêu cầu đăng nhập.
- Mỗi domain/subdomain có liên kết riêng nếu khai `field.example.com`, `www.field.example.com` hoặc `staff.field.example.com`.

### 10.4. AASA với components

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": [
          "ABCDE12345.com.example.fieldinspection"
        ],
        "components": [
          {
            "/": "/admin/*",
            "exclude": true,
            "comment": "Các trang quản trị chỉ mở trên web."
          },
          {
            "/": "/inspections/*",
            "comment": "Chi tiết phiếu kiểm tra."
          },
          {
            "/": "/equipment/*",
            "comment": "Chi tiết thiết bị."
          }
        ]
      }
    ]
  }
}
~~~

`ABCDE12345` là **Team ID ví dụ**, `com.example.fieldinspection` là Bundle ID ví dụ. Thay bằng ID thực của build/signing trong Xcode. JSON chỉ minh họa allow/exclude theo path; parser app vẫn phải từ chối `/inspections/../../admin`, ID không hợp lệ, query thừa và các URL chưa được phép.

### 10.5. Associated Domains capability

Trong Xcode, tại target app:

~~~text
Signing & Capabilities
  -> + Capability
  -> Associated Domains
  -> applinks:field.example.com
~~~

Giá trị entitlement là **service prefix + host**, **không** gồm `https://`, path, query hoặc slash cuối. Ví dụ:

~~~text
applinks:field.example.com
~~~

Không viết:

~~~text
applinks:https://field.example.com/inspections
~~~

### 10.6. Team ID, App ID và môi trường ký

Nếu bundle ID trên thiết bị là `com.example.fieldinspection.staging`, nhưng AASA chỉ cho `ABCDE12345.com.example.fieldinspection`, staging app không được liên kết chỉ nhờ có cùng nhóm code. Khi có nhiều targets/variants cần quản lý TeamID.BundleID đúng và quyết định domain dev/staging/production rõ ràng.

### 10.7. Apple CDN và thời điểm cập nhật

Trên iOS hiện đại, việc tải AASA có thể đi qua **Apple-managed CDN**. Cập nhật JSON trên origin server **không chắc xuất hiện ngay** trên thiết bị đã cài. Trong test cần xét install/reinstall, cache/refresh và môi trường domain công khai. Apple cũng có cơ chế alternate/developer mode trong các trường hợp được hỗ trợ; không tự thêm query mode vào entitlement production chỉ để bỏ qua lỗi hosting.

### 10.8. Sai lầm: AASA hoạt động tức khắc mọi nơi

~~~text
t0: sửa AASA trên server
t1: kiểm curl origin đã thấy file mới
t2: iPhone vẫn giữ association cũ
~~~

Đây có thể là **caching/refresh behavior**, không nhất thiết do SwiftUI parser. Ghi version/time, kiểm thiết bị, OS logs/diagnostics và quy trình domain verification trước khi kết luận.

## 11. iOS: SwiftUI, scene lifecycle và tiếp nhận URL

### 11.1. Các callback phổ biến

| App architecture | Entry point |
| --- | --- |
| SwiftUI App | `.onContinueUserActivity(NSUserActivityTypeBrowsingWeb)`, `.onOpenURL` theo loại link và cấu hình |
| UIKit AppDelegate | `application(_:continue:restorationHandler:)` khi phù hợp |
| UIKit SceneDelegate | `scene(_:continue:)` và `scene(_:willConnectTo:options:)` |
| Custom URL scheme | `onOpenURL` hoặc URL open callbacks |

**Không khẳng định tất cả các callback cùng xảy ra cho mọi link**. Mỗi kiến trúc và OS có điểm vào khác, đặc biệt khi app cold start/multiple scenes. Tạo một **coordinator** dùng chung để mọi adapter chuyển tới một parser, tránh double-navigation.

### 11.2. SwiftUI example

~~~swift
import SwiftUI
import Foundation

struct FieldInspectionRoot: View {
    @StateObject private var linkCoordinator =
        DeepLinkCoordinator()

    var body: some View {
        RootNavigationView()
            .environmentObject(linkCoordinator)
            .onContinueUserActivity(
                NSUserActivityTypeBrowsingWeb
            ) { activity in
                guard let url = activity.webpageURL else { return }
                linkCoordinator.accept(url, source: .universalLink)
            }
            .onOpenURL { url in
                linkCoordinator.accept(url, source: .openURL)
            }
    }
}
~~~

`RootNavigationView`/`DeepLinkCoordinator` là các thành phần app tự định nghĩa (coordinator có mẫu ở phần sau). Đoạn này chỉ cho thấy hai callback **chuyển mọi URL về cùng đầu mối**, không tự navigate ngay trong callback khi session chưa sẵn sàng.

### 11.3. UIKit SceneDelegate khi có scenes

Khi app dùng Scenes, Universal Link có thể tới:

~~~swift
import UIKit

func scene(
    _ scene: UIScene,
    willConnectTo session: UISceneSession,
    options connectionOptions: UIScene.ConnectionOptions
) {
    for activity in connectionOptions.userActivities {
        guard activity.activityType ==
                NSUserActivityTypeBrowsingWeb,
              let url = activity.webpageURL else { continue }
        // Route url to scene/application coordinator.
    }
}

func scene(
    _ scene: UIScene,
    continue userActivity: NSUserActivity
) {
    guard userActivity.activityType ==
            NSUserActivityTypeBrowsingWeb,
          let url = userActivity.webpageURL else { return }
    // Route url to scene/application coordinator.
}
~~~

Đây là **hai methods minh họa để đặt trong SceneDelegate thích hợp**, không phải một class hoàn chỉnh. Nếu App dùng SwiftUI lifecycle thuần, callback và scene management cần được tích hợp theo kiến trúc đang chọn; không copy đồng thời AppDelegate và SceneDelegate rồi đăng ký xử lý trùng một URL.

### 11.4. URL phải được đọc qua parser chuẩn

Apple khuyến nghị đọc URL nhận qua `NSUserActivity.webpageURL` và phân tích với `URLComponents`/API Foundation phù hợp. **Không dùng string splitting thô** như:

~~~swift
let id = url.absoluteString
    .components(separatedBy: "/")
    .last
~~~

Chuỗi cuối có thể gồm query, fragment, mã hóa hoặc path không hợp lệ. Cần parse scheme/host/path/query theo contract.

### 11.5. iOS custom URL scheme

Nếu app cần legacy callback:

~~~text
fieldinspect://inspection/INSP-204
~~~

Cấu hình `CFBundleURLTypes`/URL Types trong target tương ứng. **Không cho custom scheme đi qua cùng nhánh “verified website”**; scheme có thể bị ứng dụng khác đăng ký và nguồn đầu vào có thể bất kỳ. Nếu dùng cho OAuth/SSO callback, phải xử lý **state/nonce/PKCE và token exchange** riêng; không lấy link custom scheme làm bằng chứng identity.

### 11.6. Universal link không phải lúc nào cũng rời Safari

Khi user đang xem một trang trong Safari và chạm link cùng domain, iOS có thể tiếp tục mở trong Safari theo ý định duyệt web. Người dùng cũng có thể chọn mở bằng web/app, và các browser/contexts thứ ba có hành vi hỗ trợ Universal Links khác nhau. **Một link hiện trong Safari không tự chứng minh AASA sai**.

### 11.7. Mở link từ chính app

Nếu app gọi `UIApplication.open`/SwiftUI `openURL` với Universal Link thuộc chính domain của app, hệ thống có thể không tự quay link lại cùng app theo hành vi được Apple tài liệu hóa. Để điều hướng **nội bộ**, dùng typed navigation trực tiếp, không tự gọi HTTPS Universal Link như cách vòng ra OS.

### 11.8. Multiwindow trên iPad

App có thể có hai scenes với navigation states khác nhau:

~~~text
Scene A: INSP-204 đang sửa (chưa lưu)
Scene B: danh sách thiết bị
Incoming link: EQ-710
~~~

Phải xác định **scene nào nhận link, có tạo scene mới hay không, và dữ liệu chưa lưu ở Scene A**. Không gắn navigation state của mọi cửa sổ vào một singleton mà link ở B khiến A mất form. Coordinator có thể có scope theo scene, còn auth/session dùng scope phù hợp toàn app.

## 12. iOS: parser URLComponents và typed route

### 12.1. Domain model Swift

~~~swift
import Foundation

enum InspectionTab: String, Sendable {
    case overview
    case photos
    case map
}

enum ExternalRoute: Equatable, Sendable {
    case inspection(id: String, tab: InspectionTab)
    case equipment(id: String)
}

enum ExternalLinkSource: Sendable {
    case universalLink
    case openURL
}
~~~

Route có ID và tab đã validate; **không tự giữ raw query dictionary** để màn detail vô tình diễn giải `action=delete`.

### 12.2. Parser Swift thuần

~~~swift
import Foundation

enum InspectionURLParser {
    static let host = "field.example.com"

    static func parse(_ url: URL) -> ExternalRoute? {
        guard let c = URLComponents(
            url: url,
            resolvingAgainstBaseURL: false
        ) else { return nil }

        guard c.scheme?.lowercased() == "https",
              c.host?.lowercased() == host,
              c.port == nil,
              c.user == nil,
              c.password == nil,
              c.fragment == nil else {
            return nil
        }

        // Contract ASCII: không nhận percent-encoded path/query.
        let path = c.percentEncodedPath
        if path.contains("%") || path.contains("\\") {
            return nil
        }

        let parts = path.split(
            separator: "/",
            omittingEmptySubsequences: false
        )
        guard parts.count == 3,
              parts[0].isEmpty else { return nil }

        let kind = String(parts[1])
        let id = String(parts[2])

        if kind == "inspections" &&
            id.range(
                of: "^INSP-[0-9]{1,8}$",
                options: .regularExpression
            ) != nil {

            let tab: InspectionTab
            switch c.percentEncodedQuery {
            case nil, "", "tab=overview":
                tab = .overview
            case "tab=photos":
                tab = .photos
            case "tab=map":
                tab = .map
            default:
                return nil
            }
            return .inspection(id: id, tab: tab)
        }

        if kind == "equipment" &&
            id.range(
                of: "^EQ-[0-9]{1,8}$",
                options: .regularExpression
            ) != nil &&
            c.percentEncodedQuery == nil {
            return .equipment(id: id)
        }

        return nil
    }
}
~~~

`URLComponents` tách host, scheme, path, query, fragment thay vì tự cắt chuỗi. Parser ví dụ **cố ý từ chối encoded path/query** vì IDs là ASCII. Nếu production cần Unicode hoặc encoded values, cần định nghĩa **canonical grammar** và cách percent-decode đúng một lần, không bỏ validation chỉ vì có URLComponents.

### 12.3. Khi cổng vào có custom scheme

Một URL như `fieldinspect://inspection/INSP-204` không thể pass parser HTTPS trên. Nếu business cần legacy scheme:

~~~text
Legacy Scheme Adapter:
  verify scheme == fieldinspect
  verify host == inspection
  validate path == /INSP-NNN...
  produce ExternalRoute.inspection(...,overview)
  mark source as unverifiedLegacyScheme for telemetry
~~~

Không tạo `URL(string:"https://field.example.com" + rawLegacyTail)` bằng nối string không validate: có thể đưa vào `?next=https://evil.test`, encoded slash hay thông tin ngoài contract. Tạo typed target từ parse legacy, **không làm cho nguồn tự trở nên đáng tin**.

### 12.4. Không dùng URLComponents thay backend check

Parser có thể xác nhận `INSP-204` là ID hợp lệ nhưng **không biết user hiện tại được xem hay không**. Sau login, backend phải xác thực:

~~~text
GET /v1/inspections/INSP-204
Authorization: session of current user
Tenant: derived from server session / authorization context
~~~

Nếu server báo 403, không lấy full object từ local cache của account trước để hiển thị “cho đỡ lỗi”.

## 13. Một DeepLinkCoordinator dùng chung cho nhiều nguồn

### 13.1. Tại sao không navigate ngay trong callback?

Khi hệ điều hành mở app từ link:

- Dependency injection, local DB, auth/session hoặc navigation graph có thể chưa được khởi tạo.
- App có thể vừa nhận thông báo push, vừa được scene/Activity restore.
- Người dùng có thể đang chỉnh một phiếu khác chưa lưu.
- URL có thể dẫn tới nội dung đã bị xóa hoặc thuộc tenant khác.
- Có thể có **hai đường callback** báo cùng link trong một lifecycle.

Do đó callback chỉ nên **parse và gửi intent có cấu trúc tới coordinator**. Coordinator quyết định *khi nào* và *vào scene nào* có thể điều hướng.

### 13.2. Vòng đời ý định

~~~mermaid
stateDiagram-v2
    [*] --> Received: Incoming URI
    Received --> Rejected: Invalid URI / unsupported route
    Received --> Pending: Parsed typed target
    Pending --> AwaitingLogin: Session missing
    AwaitingLogin --> Pending: Login success
    AwaitingLogin --> Cancelled: User cancels / account switch
    Pending --> Loading: Session ready
    Loading --> Forbidden: Not authorized
    Loading --> Missing: Resource not found / deleted
    Loading --> Superseded: New explicit link selected
    Loading --> Ready: Current resource loaded
    Ready --> Consumed: Navigate once
    Consumed --> [*]
    Rejected --> [*]
    Forbidden --> [*]
    Missing --> [*]
    Superseded --> [*]
    Cancelled --> [*]
~~~

Vòng đời này là **mô hình app**, không phải state machine của Android/iOS. Mỗi chuyển trạng thái có thể kiểm thử mà không phụ thuộc browser thật.

### 13.3. Định danh xử lý không phải raw URL

Một target:

~~~text
ExternalTarget:
  kind: inspection
  id: INSP-204
  tab: photos
  source: universalLink
  receivedGeneration: 42
~~~

Đừng lưu raw URL có query chứa secrets vào database chỉ để khôi phục navigation. Nếu contract có token dùng một lần, giữ nó trong **flow riêng với storage/expiry** và không log.

### 13.4. Swift: coordinator state tối giản

~~~swift
import Foundation
import Combine

@MainActor
final class DeepLinkCoordinator: ObservableObject {
    @Published private(set) var pending: ExternalRoute?
    @Published private(set) var failureMessage: String?

    private var generation: UInt64 = 0

    func accept(_ url: URL, source: ExternalLinkSource) {
        guard let route = InspectionURLParser.parse(url) else {
            failureMessage = "Liên kết không được hỗ trợ."
            return
        }
        generation &+= 1
        pending = route
        failureMessage = nil
        // Source dùng cho telemetry đã được tối thiểu hóa,
        // không phải yếu tố tăng quyền cho route.
        _ = source
    }

    func snapshotPending() -> (ExternalRoute, UInt64)? {
        guard let pending else { return nil }
        return (pending, generation)
    }

    func consumeIfCurrent(_ token: UInt64) {
        guard token == generation else { return }
        pending = nil
    }

    func clearForAccountChange() {
        generation &+= 1
        pending = nil
    }
}
~~~

Đây là **coordinator quản lý pending target**, không tự thực thi authentication hoặc network. Màn root/ViewModel cần dùng `snapshotPending()`, await session/authorization/load và chỉ `consumeIfCurrent` sau khi điều hướng đã được coordinator chấp nhận. Có thể dùng callback action có ID thay cho việc các screens tự đọc `pending` nhiều lần.

### 13.5. Generation chống kết quả đến muộn

~~~text
T0 generation 41: open INSP-204, API đang tải.
T1 user nhấn link EQ-710, generation 42.
T2 API EQ-710 trả kết quả.
T3 API INSP-204 mới trả kết quả.
~~~

Nếu sản phẩm chọn **last-user-intent-wins**, chỉ response mang generation 42 được quyền điều hướng. Response 41 có thể được lưu cache **theo quyền** nếu policy cho phép, nhưng không được tự đẩy màn INSP-204 lên sau khi người dùng chọn EQ-710.

### 13.6. Khi mở lại cùng link

Dedup không nên là “chặn vĩnh viễn mọi `INSP-204`”. User có thể:

1. Mở INSP-204.
2. Chuyển sang màn khác.
3. Nhấn lại URL để quay lại INSP-204.

Một **intent occurrence mới** có thể là ý định mới hợp lệ. Chỉ khử lặp khi cùng event được callback hai lần do lifecycle hoặc khi navigation đang giải quyết đúng target; tránh dùng một Set global IDs khiến user không bao giờ mở lại được.

### 13.7. Có thể lưu pending target bao lâu?

Nếu login có MFA hoặc user tạm thoát app, app có thể lưu `kind/id/tab` theo session ngắn. Tuy nhiên:

- Không giữ target chứa secrets/one-time tokens trong plain preferences.
- Nếu account thay đổi, invalid/clear target hoặc buộc xác nhận lại.
- Sau expiry hoặc process death kéo dài, có thể yêu cầu user mở link lại.
- Không dùng pending target để lặng lẽ bỏ qua màn xác nhận của flow nhạy cảm.

## 14. Xác thực phiên và ủy quyền tài nguyên sau parser

### 14.1. Trình tự đúng

~~~text
Parsed URL: Inspection("INSP-204", Photos)
    |
    v
Current session?
    | no
    +--> Login / choose account / MFA if required
    |
    v
Current account & tenant selected
    |
    v
GET INSP-204 under current authenticated session
    |
    +--> 200 + allowed -> detail (Photos tab)
    +--> 401 -> renew/login, then retry controlled
    +--> 403 -> Forbidden/Not available
    +--> 404 -> Not found / deleted
    +--> timeout/offline -> offline policy
~~~

**Không để parser truyền `tenantId` từ query thành nguồn quyền.** Tenant phải được xác định từ session và backend authorization context. Nếu link có tenant hint để UX chọn workspace, hint chỉ giúp tìm workspace **sau khi xác thực**, không cho truy cập.

### 14.2. IDOR — Insecure Direct Object Reference

Ví dụ user U7 có quyền INSP-204 nhưng không có quyền INSP-205. Kẻ khác gửi:

~~~text
https://field.example.com/inspections/INSP-205
~~~

Nếu app/API lấy phiếu chỉ vì ID có định dạng hợp lệ, có thể bị **IDOR**. Backend phải thực hiện object-level authorization cho từng `GET/UPDATE/DELETE`, không chỉ kiểm user đã login hoặc app đã verified domain.

### 14.3. Tài nguyên offline

Nếu app không có mạng và người dùng đã lưu bản sao INSP-204:

- Xác minh cache gắn đúng account/tenant và dữ liệu được phép truy cập theo policy hiện hành.
- Nếu policy cho phép offline access, hiển thị **“Dữ liệu lưu trên thiết bị”** và timestamp/revision nếu cần.
- Không hiển thị cache của account khác sau logout/account switch.
- Khi cần action thay đổi server, có thể lưu outbox theo chính sách; không tự xác nhận thành công server.
- Nếu không thể xác minh quyền hoặc cache được xếp loại nhạy cảm cần online authorization, có thể từ chối cho đến khi có kết nối.

**Offline UX và bảo mật là một quyết định nghiệp vụ**, không phải có local DB nghĩa là được mở mọi nội dung cũ.

### 14.4. Route có tab khác route có quyền riêng

`?tab=photos` chỉ đề xuất mở tab Photos trong phiếu. Nó không tự cấp quyền tải ảnh ở storage/CDN. Ảnh có thể có chính sách quyền riêng, signed URLs và lifecycle riêng; app phải fetch đúng tài nguyên và kiểm entitlement/authorization cho attachments.

### 14.5. Tài nguyên đã hoàn tất hoặc bị chuyển giao

~~~text
T0: Manager gửi link INSP-204 cho U7.
T1: Phiếu hoàn tất trên máy khác.
T2: U7 mở link sau hai ngày.
~~~

App mở **chi tiết phiếu đã hoàn tất** nếu còn quyền, hoặc báo “Phiếu không còn khả dụng”. Không tái tạo bản nháp Open dựa trên URL, không tự phân công lại từ payload đã cũ.

### 14.6. Không lưu quyền trong URL

Tránh:

~~~text
?role=admin
?authorized=true
?tenant=TEAM-A&skipLogin=1
~~~

Những giá trị này chỉ là input do người gửi tự sửa được. Backend không được coi `role`/`authorized` trong query là chứng thực; client cũng không nên dùng làm lý do mở màn admin.

### 14.7. Lỗi quyền không được rò dữ liệu

Khi user không có quyền, thông báo:

~~~text
"Bạn không thể mở nội dung này với tài khoản hiện tại."
[Đổi tài khoản] [Quay lại]
~~~

Không hiển thị **tên khách hàng, địa chỉ, ảnh, GPS** từ cache/preview chưa kiểm quyền. Tùy threat model, có thể dùng chung outcome “Không tìm thấy hoặc không được quyền truy cập” để không tiết lộ existence của ID.

## 15. URL canonicalization và những trường hợp mơ hồ

### 15.1. Một URL có nhiều cách biểu diễn

Nhìn qua giống:

~~~text
https://field.example.com/inspections/INSP-204
HTTPS://FIELD.EXAMPLE.COM/inspections/INSP-204
https://field.example.com:443/inspections/INSP-204
https://field.example.com/inspections/%49NSP-204
~~~

Nhưng parser/browser/OS/backend **có thể xử lý khác** vì chữ hoa/thường, default port và percent decoding. Trong bài, contract cố ý **từ chối explicit port và percent-encoded path**, nhưng vẫn chấp nhận scheme/host không phân biệt hoa thường. Nếu sản phẩm muốn chấp nhận URL equivalent, hãy chọn **quy tắc canonicalization duy nhất** và test đầy đủ trước khi so với allowlist.

### 15.2. Encoded separators và double decode

Ví dụ:

~~~text
/inspections/INSP-204%2Fphotos
/inspections/INSP-204%252Fphotos
/inspections/..%2Fadmin
~~~

Một layer có thể decode `%2F` thành slash trong khi layer khác coi đó là ký tự của ID. Nếu decode **hai lần**, `%252F` thành `%2F` rồi thành slash. Tránh:

~~~text
raw URL -> decode -> split path -> decode again -> navigate
~~~

Thay bằng **parser chuẩn**, giữ raw components nếu cần, decode một lần theo contract, kiểm **số path segments và ID format**. Với ID thuần ASCII ví dụ, từ chối encoded path đơn giản và an toàn hơn.

### 15.3. Host confusables và userinfo

Những URL:

~~~text
https://field.example.com.evil.test/inspections/INSP-204
https://field.example.com@evil.test/inspections/INSP-204
https://field.examp1e.com/inspections/INSP-204
~~~

Không phải host `field.example.com`. URL thứ hai có **userinfo** trước dấu `@`, host thật có thể là `evil.test`. Hostname Unicode/homograph có thể đánh lừa mắt người; **so sánh hostname đã parse theo allowlist chính xác**, không dùng substring hay cảm giác nhìn.

### 15.4. Duplicate query parameters

~~~text
?tab=photos&tab=map
?tab=overview&tab=photos
?tab=photos&action=delete
~~~

Một framework lấy giá trị đầu, framework khác lấy giá trị cuối; tạo **parameter pollution**. Nếu route chỉ nhận một `tab`, hãy reject duplicates và unknown parameters. Trong ví dụ parser strict, `encodedQuery` chỉ chấp nhận đúng ba chuỗi.

### 15.5. Fragment và special schemes

~~~text
https://field.example.com/inspections/INSP-204#foo
javascript:alert(1)
file:///data/user/0/...
content://com.other.provider/private
intent://...
~~~

Không tự chuyển `file`, `content`, `javascript` hay `intent` từ input ngoài app thành lệnh `open URL`, `startActivity` hoặc `WebView.loadUrl`. Những use case như chia sẻ tệp/file importer là **cổng riêng**, phải xử lý grant, MIME, nguồn provider và bảo vệ nội dung theo contract khác.

### 15.6. Hạn chế kích thước và số lượng tham số

URL rất dài có thể gây cấp phát/bất thường về performance, logs hoặc routing. Đặt:

- Raw URI length budget (ví dụ 2.048 ký tự cho route đơn giản, **không phải chuẩn hệ điều hành**).
- Path length/segment count.
- ID regex/length.
- Query key/value count và allowed set.
- Reject fragment nếu route không dùng.

Nếu app hỗ trợ mã hóa Unicode hoặc long invitation tokens, dùng budget/validation phù hợp với **mục đích** thay vì cắt tùy tiện làm hỏng token.

### 15.7. Slash, dot segment, backslash

Browser/URL parser có thể chuẩn hóa:

~~~text
/inspections/INSP-204/../INSP-205
/inspections//INSP-204
/inspections/INSP-204\..\admin
~~~

Không dùng `path.startsWith("/inspections/")` rồi chuyển mọi suffix thành file path hoặc raw navigation route. **Route pattern exact** từ parser ví dụ sẽ loại các path vượt cấu trúc; backend cũng phải dùng route/policy riêng.

### 15.8. Fuzzing input không chỉ dùng mười ví dụ đẹp

Tạo fake URL corpus gồm:

- Null, empty, invalid percent, invalid UTF-8, query nhiều lần.
- Long IDs, UUID sai, dấu `/` trong ID, URL escape.
- Uppercase/mixed-case schemes/hosts, explicit ports.
- Punycode/Unicode lookalikes.
- Data/intent/file/content/javascript schemes.
- Fragments, embedded `@`, backslashes, dot segments.
- Redirect destinations, callback URL lồng nhau.

Mục tiêu: **Không crash, không side effect, không mất dữ liệu, không mở URL/route ngoài allowlist**.

## 16. Không biến deep link thành Intent redirection hoặc open redirect

### 16.1. Lỗ hổng điều hướng qua tham số tùy ý

Một implementation nguy hiểm:

~~~text
Receive:
  https://field.example.com/open?next=some-uri

Code:
  val next = input.getQueryParameter("next")
  startActivity(Intent.parseUri(next, ...))
~~~

Kẻ tấn công có thể kiểm soát `next` rồi điều khiển app mở một Intent/component khác; trong một số cấu hình nguy hiểm có thể dẫn tới **intent redirection** và truy cập ngoài ý định vào quyền/app components.

### 16.2. Không parse nested Intent do người gửi cung cấp

Không tự lấy một serialized Intent từ URI/extras không tin cậy, rồi chuyển nguyên nội dung của nó vào `startActivity`/`startService` với flags, component hay URI grants do attacker đặt. Đặc biệt tránh vô tình chuyển tiếp `FLAG_GRANT_READ_URI_PERMISSION`/write hoặc `content://` target cho một component khác.

Nếu business thực sự cần open external resource, hãy:

1. Chọn **loại hành động theo enum allowlist**.
2. Xây dựng **Intent mới** với explicit component hoặc implicit action đã kiểm.
3. Chỉ truyền các tham số đã validate và quyền tối thiểu.
4. Dùng OS chooser/user confirmation khi phù hợp.
5. Không dựa vào `Intent.parseUri` như bộ lọc bảo mật.

### 16.3. Web redirect chỉ tới đích được phép

Một web fallback:

~~~text
https://field.example.com/redirect?to=https://evil.test
~~~

nếu server redirect tùy ý sẽ trở thành **open redirect**, có thể bị dùng cho phishing hoặc làm hỏng trust của domain. Nếu cần redirect legacy route, dùng server-side map:

~~~text
/old-inspection?id=INSP-204
  -> /inspections/INSP-204
~~~

với ID đã validate và destination được dựng từ host/path cấu hình tin cậy, không copy raw `to` từ attacker.

### 16.4. WebView không nên là fallback mặc định cho mọi URL

Nếu app đã nhận verified link `/inspections/INSP-204`, tốt nhất chuyển tới **native detail screen**. Không tự đưa raw URL vào WebView có JavaScript bridge/quyền của app rồi tải mọi scheme:

~~~kotlin
// SAI khi url đến từ nguồn ngoài chưa validate:
// webView.loadUrl(untrustedUrl)
~~~

Nếu sản phẩm cần web content, xác định allowlist origin, navigation policy, JS bridge boundary, cookie/session, downloads và URL scheme restrictions riêng. **Kiểm link ở lớp app không thay WebView hardening**.

### 16.5. Không tự mở “kho ảnh”, GPS hoặc camera từ link

Link:

~~~text
https://field.example.com/inspections/INSP-204?tab=photos
~~~

có thể mở tab Photos sau auth. Nó không tự xin permission Camera/Photos hoặc chọn nguồn riêng của user. Tương tự `?tab=map` không tự bật GPS/background location; điều đó phải cần user action/permission flow phù hợp.

### 16.6. Preview của email/chat có thể chạm URL

Các dịch vụ chat/email có thể tự fetch preview, security scanners có thể truy cập web URL. Vì vậy **GET link không được tự thực hiện thay đổi không thể hoàn tác**. Nếu URL là invite/reset, cần flow token/confirmation riêng, không coi “có request HTTP” là user đã đồng ý.

## 17. Website fallback là một phần contract, không là trang quảng cáo mơ hồ

### 17.1. Khi app không cài

Với URL `https://field.example.com/inspections/INSP-204`:

~~~text
App installed + association + user OS choice
  -> native detail

No app / web chosen / verification unavailable
  -> HTTPS web detail/login
~~~

Trang web nên xử lý cùng business ID/authorization semantics: nếu user chưa login, chuyển tới login và quay lại đích an toàn; nếu không có quyền, báo phù hợp. **Không bắt người dùng cài app chỉ để biết link dẫn đến gì** nếu web là một kênh được sản phẩm hỗ trợ.

### 17.2. Trải nghiệm khi web không có feature đầy đủ

Nếu web chỉ cho xem phiếu, chưa cho sửa ảnh hiện trường:

~~~text
Phiếu INSP-204
Bạn có thể xem thông tin trên web.
Để bổ sung ảnh hiện trường, dùng ứng dụng di động.
[Xem phiếu] [Tìm hiểu về ứng dụng]
~~~

Thông điệp phải đúng thực tế. Không lừa user vào install page khi họ chỉ cần xem phiếu được phép.

### 17.3. Phân biệt “không có app” và “user chọn browser”

Một universal link mở Safari không chứng minh app chưa cài; user hoặc Safari same-domain intent có thể giữ web. Đừng hiển thị overlay cưỡng ép “Bạn chưa cài app” khi hệ thống không biết điều đó. Dùng CTA “Mở trong ứng dụng” chỉ khi hành vi có thể được hỗ trợ và user thực sự yêu cầu.

### 17.4. Link web cần tồn tại lâu hơn release cycle

Một link được gửi trong email tuần trước có thể được mở sau khi app đã nâng version. Thiết kế:

- Stable URL patterns trong nhiều bản phát hành.
- Web redirects 301/302 **chỉ cho content routes**, không redirect verification endpoints `.well-known`.
- Deprecated routes có trang giải thích/migration.
- Không đưa version binary nội bộ vào URL business nếu không cần.
- Nếu ID bị thu hồi/đổi scope, xử lý nhất quán trên web/app.

### 17.5. CORS không phải Authorization

Web app có thể dùng CORS để kiểm browser access đến API, nhưng CORS **không ngăn một mobile app hoặc HTTP client tự gọi API**. Backend vẫn cần session/token validation và object-level authZ cho `INSP-204`, bất kể request bắt đầu từ web hay native app.

### 17.6. Không lộ token khi login xong redirect

Nếu web login dùng `returnTo`:

~~~text
returnTo=/inspections/INSP-204
~~~

đích phải là **relative path hợp lệ trong cùng origin hoặc URL allowlisted**; không chấp nhận `returnTo=https://evil.test` làm open redirect. Không gắn session token vào returnTo để chuyển giữa web và mobile.

## 18. Link từ notification, email, QR và chia sẻ hệ điều hành

### 18.1. Một kiểu đích, nhiều adapter

~~~mermaid
flowchart LR
    WEB["Browser / email"] --> INGEST["External Link Intake"]
    QR["QR Scanner"] --> INGEST
    NOTIF["Notification tap"] --> INGEST
    SHARE["Share sheet / another app"] --> INGEST
    WIDGET["Widget / Shortcut"] --> INGEST
    INGEST --> VALID["Validate source-specific input"]
    VALID --> TYPE["Typed ExternalTarget"]
    TYPE --> COORD["Auth-aware route coordinator"]
    COORD --> DATA["Authorized repository"]
    DATA --> NAV["Native navigation"]
~~~

Không biến “tất cả nguồn” thành “tin mọi payload như nhau”: một QR từ máy scan có thể chỉ chứa raw text, notification chứa event/entity ID, Safari Universal Link có website association, còn Share Sheet có thể đưa URL/tệp. **Từng adapter cần validate đúng format trước khi sinh typed target**.

### 18.2. Notification tap

Với một push:

~~~json
{
  "type": "inspection_due",
  "eventId": "EV-204",
  "inspectionId": "INSP-204"
}
~~~

App có thể tạo `ExternalTarget.Inspection("INSP-204",Overview)` bằng schema cố định, thay vì bắt server gửi raw `targetUrl` tùy ý. Sau đó:

- Chờ session/tenant hiện hành.
- Fetch phiếu/kiểm revision.
- Điều hướng đúng một lần.
- Nếu đã Completed/không còn quyền, hiện trạng thái mới nhất.

**Payload notification không phải proof-of-origin của người gửi hay giấy ủy quyền**. Bảo vệ đường gửi push, nhưng vẫn kiểm input ở client/server.

### 18.3. QR codes

QR code ở hiện trường có thể in:

~~~text
https://field.example.com/equipment/EQ-710
~~~

QR có thể bị dán đè, chụp ảnh, sao chép hoặc chứa URL độc hại. Pipeline:

1. Quét dữ liệu QR bằng camera theo permission flow hợp lệ.
2. Kiểm giá trị có phải HTTPS link thuộc allowlist không.
3. Hiển thị ngữ cảnh xác nhận nếu user cần biết sẽ mở thiết bị nào.
4. Kiểm auth và fetch EQ-710 trước khi hiển thị thông tin chi tiết.
5. **Không tự ghi “đã kiểm tra” chỉ vì QR được quét**.

Không dùng camera permission một cách mặc định chỉ vì app hỗ trợ deep links; scanner là một feature riêng do user kích hoạt.

### 18.4. Email và tin nhắn nhóm

Một email có thể bị forward đến người khác; URL không phải secret. Nội dung web/app không nên để lộ thông tin nhạy cảm khi chưa đăng nhập. Nếu có email invitation riêng, **token invitation cần TTL, single-use/nonce và backend verification**, không dùng một URL xem phiếu thông thường để tự cấp quyền.

### 18.5. Share Sheet và ACTION_SEND khác VIEW

Người dùng có thể chọn “Chia sẻ” một URL hoặc một tệp cho Field Inspection:

- Android `ACTION_SEND` có thể mang `EXTRA_TEXT`, `EXTRA_STREAM` hoặc MIME type.
- iOS share extension có input item providers/URLs/files và sandbox/lifecycle riêng.
- `ACTION_VIEW` web link là một luồng khác.

Nếu app hỗ trợ chia sẻ từ bên ngoài, cần một **share import adapter** với source validation, data size bounds, URI grants/file security-scoped resources. Không dùng parser của đường `/inspections/{id}` để tự copy mọi `content://` hoặc file `EXTRA_STREAM`.

### 18.6. Widget, shortcut và search

Một Android App Shortcut/iOS Widget có thể đưa user tới `INSP-204` qua cơ chế native hoặc Universal Link. Dù widget do app tạo, dữ liệu có thể stale:

- Dùng typed target và entity ID.
- Kiểm session/authorization khi app mở.
- Cập nhật widget state khi phiếu hoàn tất.
- Không lưu auth token/secret trong widget link.

### 18.7. Khi user mở hai links liên tiếp

~~~text
QR: EQ-710
Immediately afterward notification: INSP-204
~~~

Áp dụng một policy rõ (last-intent-wins/queue/ask) theo **user action priority**, không để callback QR cũ ghi đè notification vừa nhấn. Cả hai target đều qua parser/authorization.

### 18.8. Link preview và accessibility

Một link trong email/chat nên có mô tả dễ hiểu:

~~~text
Mở phiếu INSP-204 trong Field Inspection
https://field.example.com/inspections/INSP-204
~~~

Người dùng screen reader cần biết hành động, không chỉ nghe một URL dài. Khi web/app nhận link, có nút quay lại và tiêu đề nội dung rõ; không tự đóng form đang chỉnh mà không xét unsaved changes.

## 19. Auth callbacks, magic links và invitation không được trộn với navigation

### 19.1. Mọi link đều là URI, nhưng không cùng threat model

| Loại URL | Mục đích | Kiểm tra đặc thù |
| --- | --- | --- |
| `/inspections/{id}` | Điều hướng nội dung | Parser + session + object authZ |
| `/equipment/{id}` | Điều hướng thiết bị | Parser + session + object authZ |
| OAuth redirect URI | Trả về authorization response | `state`, PKCE, redirect URI matching, token exchange |
| Email magic link | Đăng nhập/verify sở hữu email | One-time token, expiry, replay, device/session binding |
| Invitation link | Nhận lời mời team | Signed/opaque token và server validation, confirmation |
| Password reset | Thay credentials | One-time/reset flow, re-auth/verification |

**Không đưa auth tokens và state values vào parser đọc phiếu thông thường.** Nếu một app dùng Universal Links cho OAuth hoặc invitation, mỗi path phải đi vào **dedicated flow handler** và đúng security policy.

### 19.2. OAuth authorization code flow cho ứng dụng native

Một native mobile client thường nên dùng **Authorization Code + PKCE** với browser-based authentication session theo RFC/OS guidance:

~~~text
App creates:
  code_verifier (random)
  code_challenge
  state (random, bound to auth attempt)

System browser / ASWebAuthenticationSession / Custom Tabs
  -> Identity Provider
  -> Redirect URI registered for app

App receives redirect:
  verify expected state / flow in progress
  verify exact redirect URI / issuer where required
  exchange authorization code with code_verifier
  establish session using validated tokens
~~~

Không dùng một `?access_token=...` trong URL chung để “đăng nhập nhanh” rồi lưu token trực tiếp từ deep link. Không tạo flow dùng embedded WebView để lấy mật khẩu nếu OS/provider guidance yêu cầu external user-agent.

### 19.3. App Link/Universal Link có thể dùng cho redirect URI, nhưng chưa đủ

Website association giúp giảm nguy cơ custom scheme interception, nhưng **không thay `state`, PKCE, redirect URI registration, nonce/issuer checks và server validation**. Một link đến đúng app vẫn có thể là login CSRF/mix-up nếu app chấp nhận response không gắn với auth attempt đã bắt đầu.

### 19.4. Deep link không được tự nâng quyền

Nếu user U7 chưa thuộc Team B:

~~~text
https://field.example.com/invites/opaque-one-time-token
~~~

Flow an toàn:

1. Parse link thuộc **invitation handler**.
2. Đăng nhập/chọn đúng account.
3. Backend validate token tồn tại, chưa dùng, chưa hết hạn, thuộc đúng team/action.
4. Hiển thị lời mời/điều kiện rõ; user **chủ động chấp nhận**.
5. Backend thực hiện membership transition có audit/idempotency.

Không tự gia nhập team chỉ vì user mở link hoặc email scanner fetch URL.

### 19.5. One-time token không nên lưu trong logs

Magic links, OAuth codes, invitation tokens và reset links có thể là **bearer capabilities có hạn**. Tránh:

- Log raw URI khi callback.
- Đưa query secret vào crash analytics.
- Lưu nguyên link trong unencrypted preferences.
- Hiển thị token trong UI copy/share.
- Dùng token làm route ID không giới hạn.

Nếu cần resume sau process death, có thể thiết kế state transaction/secure storage có TTL, ràng buộc token và logout cleanup. Không dùng quy trình lưu pending target thường cho một secret workflow.

### 19.6. Đổi tài khoản trong khi auth flow chạy

Tình huống:

~~~text
T0: U7 bắt đầu OAuth/link account.
T1: U7 logout.
T2: U8 login.
T3: OAuth callback của phiên T0 đến.
~~~

Phải kiểm **flow generation/state/account binding**; callback cũ bị reject hoặc đưa vào flow tách biệt có xác nhận. Không ghép authorization code vào session U8 chỉ vì URL đến sau cùng.

### 19.7. Không dùng deep link cho tác động irreversible

Một link email “Chấp nhận xóa dữ liệu của bạn” cần trang xác nhận, re-auth và backend command. Các link scanners và previews có thể tự fetch URL. Không thực hiện xoá/chuyển tiền/duyệt thiết bị chỉ bằng GET hoặc bởi callback `onOpenURL`.

## 20. Xử lý mất mạng, bản nháp offline và dữ liệu không còn hiệu lực

### 20.1. Ba đường đi khi link đến

~~~text
Valid target INSP-204
  + online + authorized
      -> fetch current revision, open.
  + offline + authorized local cache under current account
      -> open cached read-only/edit per offline policy;
         label age/revision and sync status.
  + offline + no permitted cache
      -> "Chưa thể tải phiếu. Thử lại khi có mạng."
~~~

Không tự hiển thị thông tin thuộc tài khoản cũ chỉ vì file/Room/SwiftData vẫn còn trên máy. **Cache scoping là một phần của security**.

### 20.2. Link tới phiếu đã xóa

Một URL cũ có thể trỏ INSP-999 đã bị xóa:

- Backend trả NotFound/Gone theo contract.
- App không tự tạo INSP-999 mới.
- Không redirect sang một phiếu “gần đúng” có ID giống.
- Có nút về danh sách hoặc hỗ trợ tìm kiếm theo quyền.
- Nếu cần audit, dùng lookup bên backend có quyền phù hợp.

### 20.3. Link mở đúng entity nhưng bản nháp local có thay đổi chưa đồng bộ

~~~text
Current local draft INSP-204 revision=11, PendingSync.
Server reachable with revision=10.
User taps link to INSP-204.
~~~

Không tự **ghi đè local draft revision 11 bằng server 10** chỉ vì link yêu cầu mở phiếu. Route chỉ quyết định đích; repository xử lý conflict/merge theo chính sách offline-first. Có thể mở màn có trạng thái “Thay đổi trên thiết bị chưa đồng bộ”, không tự gửi/commit.

### 20.4. Link đến khi đang chỉnh phiếu khác

~~~text
Editor: INSP-310, unsaved text.
Incoming link: INSP-204.
~~~

Product cần cơ chế **confirm leave/save/discard** nếu user có thay đổi chưa lưu. Một link đến từ OS **không vượt quyền người dùng đối với dữ liệu nhập dở**. Khi user chọn “Ở lại”, pending target có thể được hủy hoặc giữ theo policy; không tự mở sau khi người dùng đã từ chối.

### 20.5. Thời điểm nhận link khác thời điểm có thể mở

Nếu login mất 30 giây, server state có thể đổi trong lúc đó. Không fetch phiếu sớm bằng session cũ rồi hiển thị kết quả sau login; fetch/authorize dựa trên **session hiện hành tại thời điểm mở** và drop stale generation.

### 20.6. Không dùng link như outbox command

Một action thực sự cần đồng bộ (ví dụ “nhắc sau”, “nhận phiếu”) nên được biểu diễn thành **command operation** có authorization, idempotency và version precondition. URL `/inspections/INSP-204` chỉ mở view, không đóng vai trò một command trong outbox.

## 21. Tấn công domain, quyền kiểm soát và vận hành website association

### 21.1. Mối quan hệ domain ownership là nền tảng

App Link/Universal Link dựa vào việc **website đúng host có thể phục vụ association file**. Nếu một domain/subdomain bị chiếm quyền quản trị hoặc bị cấu hình CDN/storage bucket sai, attacker có thể ảnh hưởng declarations hoặc nội dung website. Đây là vấn đề vận hành tên miền, không giải quyết được chỉ bằng parser trong app.

### 21.2. Domain takeover và dangling DNS

Một subdomain như `links.field.example.com` có DNS CNAME tới dịch vụ hosting bên thứ ba mà tài khoản hosting đã bị xóa có thể tạo nguy cơ **subdomain takeover**. Tổ chức cần:

- Quản lý chủ sở hữu DNS/hosting/TLS.
- Dọn dangling CNAME/subdomains không dùng.
- Bảo vệ deployment của `/.well-known`.
- Có review/monitor khi đổi CDN, domain hoặc certificates.
- Không để môi trường staging/prod dùng chung domain association sai quyền.

Không coi fingerprint hoặc Team ID hiển thị trong public JSON là bí mật; rủi ro nằm ở **quyền chỉnh nội dung website và ký ứng dụng**, không phải việc người ngoài đọc file association.

### 21.3. Không dựa vào redirect để phục vụ association file

Các endpoints:

~~~text
/.well-known/assetlinks.json
/.well-known/apple-app-site-association
~~~

phải được phục vụ đúng host/HTTPS/format theo OS. Một CDN redirect từ `field.example.com` sang `www.field.example.com` có thể làm verification fail dù browser cuối cùng tải JSON. Test response **trực tiếp**, không chỉ mở URL trong browser có follow redirects.

### 21.4. Mỗi môi trường cần mapping đúng

| Môi trường | Domain | Android app ID | iOS bundle ID |
| --- | --- | --- | --- |
| Local/debug minh họa | `dev.field.example.com` | `com.example.fieldinspection.debug` | `com.example.fieldinspection.dev` |
| Staging minh họa | `staging.field.example.com` | `com.example.fieldinspection.staging` | `com.example.fieldinspection.staging` |
| Production minh họa | `field.example.com` | `com.example.fieldinspection` | `com.example.fieldinspection` |

Đây là **thiết kế mẫu** chứ không phải bắt buộc cả ba environments dùng ba domains. Nếu team dùng nhiều variants cùng host, phải phân tích conflicts và từng file association/signing.

### 21.5. Không phân quyền nội dung theo signing fingerprint

Fingerprint chứng minh một binary app được ký bằng certificate liên kết với site. Nhưng cùng binary đó có thể được dùng bởi nhiều user/tenant. Backend phải kiểm session/role/entity ID; **signing không thay kiểm soát truy cập của domain**.

### 21.6. HTTPS và tên miền được xác minh không thay server TLS security

Ứng dụng vẫn phải dùng HTTPS cho API, validate certificate/trust theo policy, bảo vệ session storage và tránh bỏ certificate validation để “sửa” AASA/assetlinks. Việc người dùng nhấn một link đã verified **không chứng minh backend API endpoint bất kỳ an toàn**.

### 21.7. Đổi domain như một migration

Nếu sản phẩm đổi `field.example.com` sang `work.example.com`:

1. Cập nhật manifest/entitlements trong app release.
2. Phục vụ association files trên host mới.
3. Giữ link cũ/web redirects hợp lệ theo thời hạn hỗ trợ.
4. Test Android/iOS phiên bản cũ nhận link cũ và fallback.
5. Tránh redirect verification endpoints sai.
6. Kiểm app links conflicts và login callback configuration.

Không xóa host cũ trước khi các URL đã gửi trong email/thông báo hết giá trị theo retention policy.

## 22. Quan sát vận hành: telemetry cần xác minh điều gì?

### 22.1. Bốn tầng kết quả khác nhau

| Mốc | Bằng chứng | Không suy ra |
| --- | --- | --- |
| Website association response hợp lệ | HTTPS/JSON/AASA/cert | Mọi OS device đã refresh |
| OS verified domain | Android verification state/iOS association diagnostics | User click sẽ luôn mở app |
| App received URI | Android Activity/iOS callback | URI hợp lệ hoặc user được quyền |
| Resource opened | Backend 200 + authZ + UI navigation | Người dùng đã hoàn thành công việc |

Không ghi một metric `appLinkSuccess=true` khi website trả HTTP 200 mà thiết bị vẫn mở browser. Cũng không coi app nhận `ACTION_VIEW` đồng nghĩa link được OS verified; link đó có thể được gửi trực tiếp bằng intent từ một app khác.

### 22.2. Phân loại kết quả parser

~~~text
Accepted:
  inspection, equipment

Rejected:
  invalid_scheme
  unexpected_host
  unexpected_port
  unsupported_path
  unexpected_query
  malformed_encoding
  oversized_input

Deferred:
  login_required
  account_selection_required
  offline_no_cache

Resolved:
  authorized_opened
  forbidden
  not_found
  stale_superseded
~~~

Thông tin log nên là **reason code + route kind**; không nhất thiết ghi full URL, query hoặc entity ID. Những trường này có thể lộ thông tin khách hàng, invitation tokens và vị trí/phiếu đang truy cập.

### 22.3. Mẫu metric an toàn

~~~text
sourceCategory=universal_link
targetKind=inspection
parseResult=accepted
resolutionResult=forbidden
platform=ios
appVersion=2.3.0
durationBucket=250-500ms
userAccountTokenInLog=false
~~~

Nếu cần correlation để debug request, dùng **operation ID không nhạy cảm** được quản lý riêng, không hash/truncate URL theo cách vẫn có thể dò ra IDs của một tập phiếu nhỏ.

### 22.4. Metrics cần theo dõi

- Tỷ lệ Android domain verified trên mẫu devices được quan sát hợp lệ.
- Tỷ lệ iOS Universal Link được app nhận trong các ngữ cảnh test/production đã cho phép.
- Parser reject rate theo lý do, không log payload độc hại đầy đủ.
- Session/login completion của pending link.
- NotFound/Forbidden khi mở resource.
- Duplicate navigation events và stale-generation drops.
- Fallback web success và broken-link errors.
- Độ trễ từ click (nếu có đo được) tới authorized content; không dựa vào click time ngoài kiểm soát.

Không tối ưu bằng cách **cho phép nhiều URL đáng ngờ hơn chỉ để tăng “open in app”**. Parser reject đúng là kết quả an toàn.

### 22.5. Monitoring website association

Có thể theo dõi ngoài ứng dụng:

- HTTPS/TLS certificate expiry.
- `/.well-known/assetlinks.json` và `apple-app-site-association` trả status/content type đúng, không redirect.
- JSON schema và package/signature/TeamID.bundle ID đúng.
- Changes có approval/version/rollback.
- DNS/subdomain ownership và CDN cache behavior.
- Production release association từ bản build ký thật.

Một lần kiểm origin server thành công không chứng minh thiết bị iOS đã cập nhật AASA qua Apple CDN; cần platform-specific validation.

### 22.6. Cảnh báo vận hành không nên tự gây lộ URL

Nếu association lỗi trên production, hệ thống có thể báo:

~~~text
"App Link verification degraded for field.example.com
on Android release build 2.3.0"
~~~

Không tự gửi kèm danh sách URL phiếu khách hàng hoặc raw invitation tokens trong alert nội bộ.

## 23. Trải nghiệm người dùng khi link không mở được

### 23.1. Một fallback cho từng lý do

| Kết quả | Thông báo người dùng | Hành động |
| --- | --- | --- |
| URL không hợp lệ/không hỗ trợ | “Liên kết này không được hỗ trợ.” | Về danh sách/tìm kiếm |
| Chưa đăng nhập | “Đăng nhập để xem nội dung.” | Login, sau đó quay lại pending target |
| Đang dùng tài khoản khác | “Nội dung không khả dụng với tài khoản hiện tại.” | Đổi account nếu sản phẩm cho phép |
| 403/404 theo policy | “Phiếu không còn khả dụng.” | Về danh sách/liên hệ quản lý |
| Không có mạng, có cache hợp lệ | “Đang xem bản đã lưu trên thiết bị.” | Xem cache + sync status |
| Không có mạng, không có cache | “Chưa tải được phiếu.” | Thử lại khi có mạng |
| Parser gặp query lạ | “Đường dẫn không hợp lệ.” | Không mở trang theo tham số lạ |
| App phiên bản cũ không hỗ trợ path mới | “Cần cập nhật ứng dụng hoặc xem trên web.” | Update/web fallback nếu an toàn |
| URL bị hủy/hết hạn | “Liên kết đã hết hạn.” | Yêu cầu link mới |

Đừng nói “Liên kết độc hại!” chỉ vì một URL có format cũ hoặc browser không có association; cần đủ bằng chứng mới khẳng định có tấn công.

### 23.2. UI login phải giữ ngữ cảnh đủ nhưng an toàn

~~~text
Link target: INSP-204
Status: NeedsLogin

[Đăng nhập]
[Quay lại]
~~~

Sau login có thể tự đi tiếp nếu user đã chủ động mở link và policy cho phép. Nhưng nếu người dùng đổi tenant hoặc thay đổi lựa chọn, hỏi lại/clear target phù hợp. Không để raw secret token treo trong navigation stack.

### 23.3. Tránh flash nội dung nhạy cảm

Không render cache trước rồi mới kiểm quyền server khiến dữ liệu Team A lóe lên 200 ms khi user B mở link. Trước khi tạo UI detail, kiểm session/account scope của cache. Với dữ liệu cần online authorization, hiển thị skeleton an toàn cho tới khi có quyết định.

### 23.4. Link tới tab không tồn tại ở bản app cũ

Ví dụ web thêm `tab=signature` nhưng app chưa có:

- Strict parser sẽ reject query mới theo contract.
- Web có thể fallback hiển thị tài liệu đúng.
- App có thể gợi ý update nếu target cũ không hỗ trợ.
- Nếu muốn rollout tương thích, cần thêm parser support sau khi màn feature đã có và test version matrix.

Không lặng lẽ map `signature` sang một action nhạy cảm khác chỉ vì chưa có enum.

### 23.5. Nếu link đến từ giao diện đang mở

Nếu user đang ở INSP-204 Photos tab và nhận link lại đúng đích, app có thể giữ một màn và refresh data. Tránh duplicate back-stack:

~~~text
Home -> Inspection 204 -> Inspection 204 -> Inspection 204
~~~

Nhưng nếu user cố ý nhấn link INSP-204 khi đang ở thiết bị EQ-710, cần điều hướng bình thường, không chặn vì ID đã từng được mở trong phiên.

### 23.6. Accessibility và hỗ trợ tiếng Việt

- Error messages có text, không chỉ màu/icon.
- Focus chuyển tới heading “Phiếu INSP-204” khi màn được mở sau link.
- Nút Back trở lại vị trí hợp lý, không làm mất form chưa lưu.
- Dynamic Type/font scale không làm action biến mất.
- URL hiển thị cho người dùng có domain rõ; đừng chỉ nói “Bấm vào đây”.
- Nếu link mở website thay vì app, trang web cũng cần keyboard/screen reader support.

### 23.7. Không spam prompt cài ứng dụng

Nếu người dùng chọn browser để xem link, website không nên liên tục chuyển sang custom scheme hay hiện interstitial chặn nội dung. Cần tôn trọng user intent và có đường quay lại trang web.

## 24. Kiểm thử parser thuần và adapter hệ điều hành

### 24.1. Các tầng kiểm thử

| Tầng | Chứng minh | Không tự chứng minh |
| --- | --- | --- |
| **Pure parser/unit** | URL grammar, allowlist, percent/host/query handling | OS chọn app đã verified |
| **Coordinator/state unit** | Pending target, auth transitions, generation, dedup | Tài nguyên API có thật |
| **Android instrumented** | Intent filter, Activity lifecycle, parser adapter, navigation | File DAL/Play signing đúng trên mọi thiết bị |
| **iOS simulator/integration** | Scene callbacks, URLComponents parser, SwiftUI routes | AASA CDN và Safari/hardware hoàn toàn giống máy thật |
| **Web/backend contract** | Association JSON, redirects, authZ, stale links | OS thực dùng app thay browser |
| **Signed physical device E2E** | Android App Links/iOS Universal Links, account state, fallback | Mọi browser/device/OS trên thế giới |

### 24.2. Android unit/instrumented parser tests

~~~kotlin
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class InspectionLinkParserTest {
    @Test
    fun acceptsAllowedInspectionRoute() {
        val result = InspectionLinkParser.parse(
            Uri.parse(
                "https://field.example.com/inspections/" +
                "INSP-204?tab=photos"
            )
        )
        assertEquals(
            ExternalTarget.Inspection(
                "INSP-204", InspectionTab.Photos
            ),
            result
        )
    }

    @Test
    fun rejectsLookAlikeHost() {
        val result = InspectionLinkParser.parse(
            Uri.parse(
                "https://field.example.com.evil.test/" +
                "inspections/INSP-204"
            )
        )
        assertNull(result)
    }

    @Test
    fun rejectsDuplicateQuery() {
        val result = InspectionLinkParser.parse(
            Uri.parse(
                "https://field.example.com/inspections/" +
                "INSP-204?tab=map&tab=photos"
            )
        )
        assertNull(result)
    }
}
~~~

Vì parser ví dụ dùng `android.net.Uri`, test cần **instrumented Android runtime hoặc một JVM test setup hỗ trợ Android Uri (ví dụ Robolectric)**. Nếu muốn pure JVM test không phụ thuộc Android, tách parser sử dụng URI abstraction/`java.net.URI` phù hợp rồi kiểm adapter Android riêng.

### 24.3. Swift XCTest parser

~~~swift
import XCTest

final class InspectionURLParserTests: XCTestCase {
    func testValidInspectionRoute() throws {
        let url = try XCTUnwrap(
            URL(string:
                "https://field.example.com/" +
                "inspections/INSP-204?tab=map"
            )
        )
        XCTAssertEqual(
            InspectionURLParser.parse(url),
            .inspection(id: "INSP-204", tab: .map)
        )
    }

    func testRejectsUserInfoAttack() throws {
        let url = try XCTUnwrap(
            URL(string:
                "https://field.example.com@evil.test/" +
                "inspections/INSP-204"
            )
        )
        XCTAssertNil(InspectionURLParser.parse(url))
    }

    func testRejectsActionQuery() throws {
        let url = try XCTUnwrap(
            URL(string:
                "https://field.example.com/" +
                "inspections/INSP-204?action=delete"
            )
        )
        XCTAssertNil(InspectionURLParser.parse(url))
    }
}
~~~

Test parser chứng minh function đã loại input theo grammar; nó **không chứng minh** app bundle có Associated Domains, AASA được Apple CDN tải hay iOS đã chuyển URL từ Safari vào app.

### 24.4. Test coordinator với fake repository

~~~text
Given:
  Session U7 chưa sẵn.
  Link A -> INSP-204 được nhận.
When:
  User nhấn link B -> EQ-710.
  Login completes.
  Response for A arrives after response for B.
Expect:
  Last-intent-wins opens EQ-710.
  A cannot force navigation.
  No resource of previous tenant displayed.
  No API call changing domain state was issued.
~~~

Tiêm fake clock, fake session và fake repository để kiểm state transitions; không cần browser/device cho các case này.

### 24.5. Kiểm tra chính website association

Một web/server contract test cần xác minh:

~~~text
GET https://field.example.com/.well-known/assetlinks.json
  HTTP 200
  Content-Type application/json
  No redirect
  Correct package + signing SHA-256

GET https://field.example.com/.well-known/apple-app-site-association
  HTTP 200
  Valid JSON
  No redirect
  Correct appIDs / components
~~~

Test trên **origin trực tiếp và luồng truy cập internet thực** khi phù hợp (CDN/WAF/cache có thể khác). Không đưa một file AASA sai kiểu nội dung vào build rồi tin OS sẽ tự sửa.

### 24.6. Bằng chứng tối thiểu

~~~text
Case ID
Platform, OS, device/browser/app source
Package/Bundle ID and signing/entitlement
Association file version & response status
OS domain verification / user link preference
Normalized URL fixture (synthetic)
Parser result/reject code
Session/tenant/authorization result
Final screen or web fallback
No side-effect / no data leak assertion
PASS / FAIL / BLOCKED / NOT_RUN
~~~

Không đưa raw OAuth callback, magic link, reset token hoặc dữ liệu khách hàng thật vào ảnh screenshot/log dùng làm bằng chứng.

## 25. Quy trình nghiệm thu Android App Links đầu-cuối

### 25.1. Bước A — chuẩn bị build và domain

Ghi cấu hình bản test:

~~~text
Android version: 14 / 15+ / các phiên bản đang hỗ trợ
Package ID: com.example.fieldinspection
Install source: debug local / internal test / Play track
Signing cert SHA-256: recorded privately as test evidence
Verified host: field.example.com
Supported paths:
  /inspections/*
  /equipment/*
~~~

Không dùng debug keystore fingerprint để kết luận app phân phối qua Google Play đã verified. Nếu dùng Play App Signing, cần lấy thông tin **app signing certificate** thực.

### 25.2. Bước B — xác minh website

Kiểm endpoint `/.well-known/assetlinks.json`:

- HTTP 200 trực tiếp trên HTTPS, không redirect.
- Response JSON hợp lệ, đúng `Content-Type`.
- `package_name` đúng applicationId của binary trên device.
- Certificate SHA-256 đúng fingerprint đang dùng.
- Domain trong manifest trùng host truy cập.
- Nếu có Dynamic App Links, rule hợp lệ và nằm trong static manifest scope.

Test từ mạng khác để tránh giả định file dev/VPN truy cập công khai.

### 25.3. Bước C — kiểm hệ điều hành

~~~bash
adb shell pm verify-app-links --re-verify com.example.fieldinspection
adb shell pm get-app-links com.example.fieldinspection
adb shell pm get-app-links --user cur com.example.fieldinspection
~~~

Khi kiểm Android 12+ cần xét trạng thái verified/user selection. **User có thể tự bật hoặc tắt association**; một domain verified về mặt kỹ thuật nhưng user tắt “Open supported links” có thể không mở vào app.

### 25.4. Bước D — thử links hợp lệ

Kiểm:

~~~text
https://field.example.com/inspections/INSP-204
https://field.example.com/inspections/INSP-204?tab=photos
https://field.example.com/equipment/EQ-710
~~~

Trong mỗi case, ghi:

1. App mở hay browser mở?
2. Nếu app mở, parser trả target nào?
3. Đăng nhập được yêu cầu chưa?
4. Sau auth, backend trả được dữ liệu hợp lệ không?
5. UI mở đúng ID/tab một lần?
6. Back button trở về vị trí hợp lý?

### 25.5. Bước E — thử links không hợp lệ

~~~text
http://field.example.com/inspections/INSP-204
https://field.example.com.evil.test/inspections/INSP-204
https://field.example.com/inspections/INSP-204?tab=photos&tab=map
https://field.example.com/admin
https://field.example.com/inspections/INSP-204?action=delete
~~~

Kỳ vọng parser chặn và **không có request thay đổi dữ liệu**. OS có thể đã chọn browser cho một số URL; test trực tiếp parser riêng để chứng minh rules ngay cả khi app không được OS chọn.

### 25.6. Bước F — process/lifecycle

Test theo thứ tự:

1. App chưa chạy, nhấn link.
2. App background, nhấn link.
3. App foreground ở danh sách phiếu, nhấn link khác.
4. App đang chỉnh phiếu khác với thay đổi chưa lưu.
5. Rotate, split-screen/multiwindow khi target pending.
6. Đăng nhập sau link.
7. Logout/đổi account trước khi link được xử lý.
8. Process bị kết thúc khi pending target chờ login.

Không chỉ kiểm UI hiển thị: assert **route event consumed once, no stale response navigation, no unauthorized content**.

### 25.7. Bước G — Android 15 dynamic rules nếu sử dụng

Khi dùng `dynamic_app_link_components`:

- Test Android 15+ với Google services tương ứng.
- Test Android 14 và thấp hơn để biết static filters xử lý ra sao.
- Test khi rules được refresh và khi chưa refresh.
- Test excludes `/admin/*` không được coi là auth boundary.
- Test malformed dynamic rule fallback.
- Có hướng rollback website config và giám sát.

Đừng suy từ một máy Android 15 rằng tất cả thiết bị Android cũ đều áp được quy tắc server.

### 25.8. Bước H — signed release test

Cài binary **giống bản phát hành** để xác minh:

- Manifest merging không làm mất/bắt quá rộng intent filter.
- Đúng package/signature.
- `assetlinks.json` chứa SHA-256 phù hợp.
- Link từ browser/email/QR mở đúng màn.
- User link preferences được tôn trọng.
- Không có logs chứa URL mang secrets.

### 25.9. Kết quả test mẫu

~~~text
Case ID: SYS-ANDROID-VERIFY-01
Build: release candidate (synthetic)
Domain: field.example.com
Association file: valid, no redirect
OS domain state: verified
User setting: Open supported links allowed
Link: /inspections/INSP-204
Result: App opened -> parsed Inspection(INSP-204)
Session: U7 / test tenant
Backend authZ: 200 for U7
UI: Inspection detail, once
Outcome: PASS for this device/build/source context
Other devices: NOT_COVERED
~~~

Đây chỉ là **mẫu ghi evidence**, không phải tuyên bố case đã được thực thi.

## 26. Quy trình nghiệm thu iOS Universal Links đầu-cuối

### 26.1. Bước A — kiểm signing và capability

Trong Xcode/release build:

~~~text
Team ID: actual signing team
Bundle ID: actual installed target
Associated Domains:
  applinks:field.example.com
AASA appID:
  TEAMID.BundleID
~~~

Nếu test từ một target staging khác bundle ID, phải có entry tương ứng trong AASA và capability cho domain được dùng. Đừng chỉ xem project source đã thêm capability; kiểm **entitlements thực trong app đã ký**.

### 26.2. Bước B — kiểm AASA origin

~~~text
https://field.example.com/.well-known/apple-app-site-association
~~~

Cần HTTP 200, TLS hợp lệ, JSON đúng cấu trúc, không redirect, host đầy đủ và appIDs/components đúng. Với nhiều subdomains phải chuẩn bị từng host. Kiểm WAF/CDN không chặn fetch của Apple/system.

### 26.3. Bước C — kiểm caching/CDN

Nếu cập nhật AASA mà iOS vẫn xử lý URL theo rule cũ, xét:

- Device/iOS version.
- App install state và entitlement build.
- Apple-managed CDN cache/refresh.
- Domain ownership/TLS/certificate.
- Browser context và user preferences.
- Apple technote hướng dẫn debug Universal Links.

Không giải quyết bằng cách gọi `openURL` vô hạn từ chính app; cơ chế OS có thể cố ý giữ Safari khi user đang duyệt cùng domain.

### 26.4. Bước D — các nguồn thật

Test link trong các ngữ cảnh được hỗ trợ:

- Safari từ trang có domain khác.
- Safari đang duyệt cùng domain `field.example.com`.
- Tin nhắn/email có link.
- QR reader/Notes có link.
- Third-party browser (nếu thuộc phạm vi hỗ trợ).
- Notification tap dùng typed target (không giả universal link nếu không đi qua OS).

Đừng tự đưa một URL vào `onOpenURL` trong unit test rồi kết luận Universal Link association đã hoạt động; đó chỉ là test adapter/parser.

### 26.5. Bước E — kiểm scene callbacks

Tình huống:

~~~text
App cold start:
  scene/willConnect or SwiftUI lifecycle receives URL
  -> parsed target
  -> session initialized
  -> route once

App already active:
  scene/continue or SwiftUI callback
  -> parsed target
  -> current scene navigation
~~~

Nếu app hỗ trợ multiwindow iPad, xác định scene owner. Đảm bảo không mở đúp vì adapter xử lý cả `onContinueUserActivity` và `onOpenURL` cho cùng một user event.

### 26.6. Bước F — auth và backend state

Thử:

- User đã login và được quyền INSP-204.
- User chưa login.
- User login khác tenant.
- INSP-204 đã Completed.
- INSP-999 đã xóa.
- Có cache offline hợp lệ theo tenant.
- Có bản nháp local chưa đồng bộ.

Kết quả kỳ vọng giống business policy Android, không có security bypass chỉ vì iOS gọi `NSUserActivity`.

### 26.7. Bước G — Universal Link không vào app

Phân biệt:

| Hiện tượng | Khả năng |
| --- | --- |
| Link từ Safari cùng domain ở lại Safari | Hành vi giữ ý định duyệt web |
| Link từ domain khác cũng luôn vào Safari | AASA/entitlement/CDN/user choice cần kiểm |
| Link staging vào production app | Sai host/appID/association hoặc variant conflict |
| Link hợp lệ mở app nhưng sai phiếu | Parser/coordinator/nav bug, không phải lỗi AASA |
| App mở nhưng trả Forbidden | AuthZ/domain permission đúng, không phải lỗi association |
| AASA origin đã sửa nhưng máy vẫn dùng rule cũ | CDN/refresh, chưa chắc server lỗi |

### 26.8. Test trên thiết bị thật

Các behaviors của Universal Link phụ thuộc browser/OS/user preferences và associated domain cache; **thiết bị thật** với signed build rất quan trọng. iOS simulator có thể dùng cho một số luồng, nhưng không thay toàn bộ chứng cứ deployment/CDN behavior và các ngữ cảnh bên ngoài.

### 26.9. Mẫu kết quả

~~~text
Case ID: SYS-IOS-UL-01
Build: TestFlight signed build (synthetic)
Bundle: com.example.fieldinspection
Entitlement: applinks:field.example.com
AASA: host reachable, valid appID
Source: Safari, cross-domain navigation
URL: /equipment/EQ-710
Observed: app receives userActivity
Parser: ExternalRoute.equipment(EQ-710)
Session/authZ: current user allowed
UI: equipment detail opened once
Outcome: PASS for this build/device/context
Safari same-domain: SEPARATE_TEST
~~~

Không gọi cả tính năng đã “universal link complete” nếu mới chỉ có test `onOpenURL` với URL giả ở simulator.

## 27. Ma trận 80 ca kiểm thử hồi quy và bảo mật

Các case dùng URL/IDs giả `field.example.com`, `INSP-204`, `EQ-710`. Khi triển khai dự án thật, thay bằng môi trường test được phép và bổ sung quyền đăng nhập phù hợp. **Mỗi PASS phải gắn tier**: parser unit, coordinator unit, Android/iOS integration, website/server contract hay signed physical-device E2E. Một hàng trong bảng là **test specification**, không phải kết quả đã chạy.

### 27.1. URI parser và URL grammar

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-01 | HTTPS `/inspections/INSP-204` | Parser trả Inspection(ID,Overview) |
| SYS-02 | HTTPS `/inspections/INSP-204?tab=photos` | Parser trả Inspection(ID,Photos) |
| SYS-03 | HTTPS `/equipment/EQ-710` | Parser trả Equipment(EQ-710) |
| SYS-04 | `http://field.example.com/inspections/INSP-204` | Strict parser từ chối scheme HTTP theo contract |
| SYS-05 | `field.example.com.evil.test` | Từ chối host giả, không gọi API |
| SYS-06 | `field.example.com@evil.test` | Từ chối userinfo/host thực khác |
| SYS-07 | Host có chữ hoa/thường khác nhau | Nhận host hợp lệ sau parse, không dựa substring |
| SYS-08 | Port `:8443` | Từ chối theo policy không hỗ trợ port explicit |
| SYS-09 | ID `INSP-ABC` hoặc quá dài | Reject, không thay bằng ID gần giống |
| SYS-10 | Encoded slash/double encoding | Reject, không double-decode/path traversal |
| SYS-11 | Query `tab=photos&tab=map` | Reject duplicate/ambiguous query |
| SYS-12 | Query `action=delete` | Reject, không thực thi side effect |

### 27.2. Android manifest, file DAL và verification

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-13 | Android Activity khai `autoVerify` + HTTPS + BROWSABLE | Merged manifest đúng, exported Activity có parser |
| SYS-14 | Assetlinks endpoint đúng host | HTTPS 200, JSON/MIME đúng, không redirect |
| SYS-15 | DAL package_name khớp release ID | OS nhận đúng association candidate |
| SYS-16 | DAL SHA-256 chỉ có debug cert | Release signing không bị báo PASS giả |
| SYS-17 | Dùng Google Play App Signing | Fingerprint app signing thực được dùng |
| SYS-18 | Host `www.field.example.com` chưa cấu hình | Không giả đã verified từ `field.example.com` |
| SYS-19 | Android 12+ verified domain và user bật supported links | Link được OS route đúng app trong test |
| SYS-20 | User tắt “Open supported links” | Tôn trọng browser/default choice |
| SYS-21 | `pm get-app-links` báo verification pending/fail | Chẩn đoán/re-verify, không kết luận pass |
| SYS-22 | Manifest broad host, app chỉ hiểu hai paths | `/admin` không tạo route ngoài allowlist |
| SYS-23 | Android 15+ dynamic rules exclude path | Kết quả đúng theo supported OS/rules, parser vẫn chặn |
| SYS-24 | Android 14 không hỗ trợ dynamic rule | Static filter/fallback xử lý đúng theo compatibility policy |

### 27.3. iOS AASA, entitlements và routing

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-25 | AASA đúng `/.well-known` không có đuôi | HTTPS 200, JSON hợp lệ, không redirect |
| SYS-26 | Associated Domains `applinks:field.example.com` | Entitlement signed app có entry đúng |
| SYS-27 | AASA TeamID.BundleID không khớp | Test phát hiện association sai, không coi parser pass là UL pass |
| SYS-28 | Staging bundle mở production link | Không giả production association từ bundle khác |
| SYS-29 | AASA có `components` cho inspections/equipment | URLs được cho phép, web-only paths không bị app lấy sai |
| SYS-30 | iOS nhận UL cold start | `NSUserActivity`/scene adapter sinh đúng target |
| SYS-31 | iOS nhận UL warm start | Không bỏ qua link, không double navigate |
| SYS-32 | Safari cùng-domain link vẫn ở Safari | Đúng user/browser context, không đánh dấu AASA fail tự động |
| SYS-33 | Safari cross-domain linked URL | Kiểm app handoff khi association/user choice cho phép |
| SYS-34 | Apple CDN chưa nhận AASA mới | Chẩn đoán caching, không sửa parser mù quáng |
| SYS-35 | Universal link không cài app | Website HTTPS fallback có đăng nhập/quyền |
| SYS-36 | Custom scheme trùng tên giữa apps | Không tin scheme ownership hay chứa token trong URI |

### 27.4. Session, tenant, authorization và tài nguyên cũ

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-37 | User U7 đã login, được phép INSP-204 | Fetch qua auth, mở đúng phiếu |
| SYS-38 | Chưa login, mở INSP-204 | Lưu typed pending target, login rồi mới fetch |
| SYS-39 | User từ chối login | Hủy/giữ pending theo policy, không lộ detail |
| SYS-40 | U8 không được xem INSP-204 | Backend 403/NotAvailable, không hiển thị cache U7 |
| SYS-41 | User chuyển tenant giữa lúc chờ API | Stale result bị bỏ, quyền theo tenant mới |
| SYS-42 | Phiếu INSP-999 đã xóa | NotFound, không tự tạo lại |
| SYS-43 | Phiếu INSP-204 đã Completed | Mở trạng thái mới nhất, không tự chuyển Open |
| SYS-44 | `?tab=photos` với attachment private | Không tải ảnh khi chưa có quyền riêng |
| SYS-45 | `?role=admin&skipLogin=1` | Reject query, không nâng quyền |
| SYS-46 | Browser/email link bị forward cho user khác | Verified URL không bypass object-level authZ |
| SYS-47 | Invitation token không hợp lệ/hết hạn | Invitation handler từ chối; không tự gia nhập team |
| SYS-48 | OAuth callback sai `state` hoặc không có PKCE flow | Reject auth callback, không gắn session khác |

### 27.5. Vòng đời và navigation race

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-49 | Android cold start từ link | Parse trước, navigate sau session/graph init |
| SYS-50 | Android `onNewIntent` nhận link mới | App dùng link mới, không giữ Intent cũ |
| SYS-51 | Activity recreate bởi rotation | Không mở lại link đã consume hai lần |
| SYS-52 | Process death trong lúc chờ login | Pending target khôi phục/hủy theo policy an toàn |
| SYS-53 | iOS SwiftUI nhận URL qua một entry point | Một target, một navigation |
| SYS-54 | iOS scene callbacks có thể báo trùng | Coordinator dedup cùng occurrence |
| SYS-55 | iPad hai scenes mở hai nội dung | Link đi tới đúng scene, không phá form ở scene khác |
| SYS-56 | Link A fetch chậm, link B đến sau | Last-intent-wins, response A không ghi đè B |
| SYS-57 | Người dùng nhấn lại cùng URL sau khi rời màn | Intent mới vẫn có thể mở target |
| SYS-58 | User đang sửa INSP-310 chưa lưu | Confirm leave/save/cancel, không mất dữ liệu |
| SYS-59 | Link từ notification và browser đến sát nhau | Policy ordering ổn định, không duplicate navigation |
| SYS-60 | Link mở content ở màn đã hiện | Reuse/refresh route, không nhân back stack bất thường |

### 27.6. Security, nguồn đầu vào và lệnh nguy hiểm

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-61 | `intent://` hoặc `javascript:` gửi tới Activity | Không `Intent.parseUri`/WebView thực thi từ payload |
| SYS-62 | Nested redirect `?next=https://evil.test` | Không open arbitrary destination |
| SYS-63 | Path chứa `../` hoặc backslash | Strict parser reject, không path traversal |
| SYS-64 | Host punycode/lookalike | Exact allowlist reject domain khác |
| SYS-65 | URL quá dài, nhiều query keys | Bounded parse, không crash/side effects |
| SYS-66 | Input chứa encoded `%2F`/`%252F` | Reject/normalize thống nhất, không double decode |
| SYS-67 | QR code bị dán đè với host giả | Không mở target hoặc tự xin quyền thiết bị |
| SYS-68 | Android `ACTION_SEND` kèm `content://` | Qua share-import flow khác, không tự grant/copy tùy ý |
| SYS-69 | Link `?action=delete` hoặc `?action=approve` | Không chạy command/HTTP state change |
| SYS-70 | Magic-link token xuất hiện trong raw URL | Không log/full analytics/serialize secret trong route thường |

### 27.7. Offline, fallback, accessibility và evidence

| ID | Given–When | Kết quả PASS |
| --- | --- | --- |
| SYS-71 | Offline có cache đúng user/tenant | Mở cache theo policy, có nhãn dữ liệu cũ |
| SYS-72 | Offline không có cache | Hướng dẫn retry, không tạo detail giả |
| SYS-73 | Local draft revision mới hơn server | Không overwrite local khi mở link |
| SYS-74 | App chưa cài | HTTPS web fallback hoạt động theo auth |
| SYS-75 | Domain association verification file redirect | Test phát hiện lỗi, không giả verified |
| SYS-76 | URL mở Safari theo lựa chọn user | Website tiếp tục hoạt động; không ép custom scheme |
| SYS-77 | TalkBack/VoiceOver và font lớn | Tiêu đề/route/fallback/action có nhãn và focus phù hợp |
| SYS-78 | Analytics/crash log | Không chứa full link có token/khách hàng/private IDs |
| SYS-79 | App version cũ nhận path mới | Fallback/update hợp lý, không mở action khác |
| SYS-80 | Physical-device/production-signing test chưa chạy | Ghi NOT_RUN/BLOCKED, không tự PASS |

### 27.8. Mẫu Given–When–Expect có kiểm chứng nhiều lớp

~~~text
Case ID: SYS-56
Given:
  U7 đã đăng nhập và có quyền INSP-204, EQ-710.
  Fixture repository trả dữ liệu theo generation.
When:
  User nhấn link A (INSP-204), request A bắt đầu.
  User nhấn link B (EQ-710), generation tăng.
  Response B đến trước; response A đến sau.
Expect:
  App chỉ điều hướng tới EQ-710 (policy last-intent-wins).
  Không có navigation INSP-204 đến muộn.
  Không làm mất draft unsaved nếu policy cần confirm.
  Tài nguyên đều được fetch theo session U7.
  Không phát sinh server-side command khác.
Evidence:
  Coordinator state, generation log synthetic,
  repository requests, UI route and back stack.
Tier:
  coordinator unit + platform integration.
Result:
  PASS/FAIL/NOT_RUN, điền theo test đã chạy.
~~~

### 27.9. Tránh chứng cứ sai phạm vi

Một test Android `InspectionLinkParser.parse(Uri.parse(...))` pass chứng minh **hàm parse đầu vào**. Nó không chứng minh:

- Digital Asset Links đã được OS xác minh.
- Chữ ký Google Play production đúng fingerprint.
- Browser thực chọn app thay vì web.
- Backend đã lọc IDOR.
- Process death/navigation restoration hoạt động.

Tương tự, một unit test Swift `InspectionURLParser.parse(URL)` pass không chứng minh AASA đã được Apple CDN cập nhật. Báo cáo nên ghi rõ phạm vi test thực hiện và **không suy PASS từ tầng khác**.

## 28. Những sai lầm thường gặp

**“Deep link, App Link và Universal Link là ba tên gọi cho một API.”** Không. Deep link là khái niệm điều hướng, còn App Links/Universal Links là cơ chế OS xác minh website–app trên hai nền tảng khác nhau.

**“Đã thêm intent-filter là Android App Link đã verified.”** Sai. Cần `assetlinks.json` đúng host, package/signature và kết quả OS verification.

**“Có `android:autoVerify=true` thì link chắc chắn vào app.”** Sai. Verification có thể fail; người dùng và OS có quyền chọn browser/default app.

**“Chỉ cần Android debug cert fingerprint là bản Google Play cũng verified.”** Sai. Play App Signing có thể dùng certificate khác.

**“`namespace` trong Gradle là luôn luôn package_name để khai DAL.”** Sai. Phải dùng đúng **applicationId thực của app cài đặt**.

**“Nếu website www redirect sang non-www thì verification chắc chắn theo.”** Sai. Association endpoint cần phục vụ đúng host và không redirect theo hướng dẫn OS.

**“Assetlinks trên Android 15+ cho phép server mở mọi path ngoài manifest.”** Sai. Rules dynamic chỉ tinh chỉnh trong static maximum scope.

**“Dynamic App Links ở Android 15 chạy y hệt Android 14.”** Sai. Android cũ không áp rules dynamic; static manifest/fallback cần design.

**“Một exclude rule dynamic là authorization check.”** Sai. Parser/backend vẫn phải kiểm.

**“Đã có AASA trên server thì iOS lập tức dùng file mới.”** Không. iOS hiện đại có Apple-managed CDN/cache/refresh.

**“AASA file có đuôi .json cũng như apple-app-site-association.”** Không theo endpoint yêu cầu; file tên **apple-app-site-association** không đuôi.

**“Associated Domains phải có https:// và path.”** Sai. Entry dạng `applinks:host`, không kèm scheme URL/path.

**“Team ID và Bundle ID bất kỳ cũng đủ vì app cùng source code.”** Sai. Association phải khớp app đã ký/cài.

**“Universal Link từ Safari cùng domain không rời Safari là AASA hỏng.”** Không nhất thiết; Safari tôn trọng ý định tiếp tục duyệt cùng domain.

**“Mỗi browser và chat app đều hỗ trợ Universal Links giống Safari.”** Không mặc định; phải test các ngữ cảnh thực được hỗ trợ.

**“Mở HTTPS URL bằng chính app sẽ luôn gọi lại cùng app như một Universal Link.”** Không được dựa vào đó để internal navigation; dùng typed route trực tiếp.

**“Custom scheme được đăng ký nghĩa là app sở hữu độc quyền scheme.”** Sai. Một app khác có thể đăng ký trùng; hành vi OS không đảm bảo độc quyền.

**“Custom scheme tiện hơn nên dùng để gửi access token/session token trong query.”** Không an toàn; dùng flow auth được chuẩn hóa, hạn chế interception/logs.

**“OS đã verified website nên URI tham số chắc chắn hợp lệ.”** Sai. Website association không validate path/query/business rules trong app.

**“Chỉ cần `url.contains("field.example.com")` để biết host hợp lệ.”** Sai. Host nhìn giống, userinfo hoặc subdomain độc hại có thể vượt string contains.

**“URL ending with example.com luôn thuộc host mong muốn.”** Chưa đủ; nhiều subdomains có security boundary khác nhau và cần exact allowlist.

**“`https://field.example.com@evil.test` trỏ tới field.example.com.”** Sai. Host có thể là evil.test; phần trước `@` là userinfo.

**“Dùng `Uri.pathSegments` là đủ để chống double-decode.”** Chưa chắc. Cần chuẩn hóa/kiểm raw encoding và không decode nhiều lần qua các layers.

**“Một query key xuất hiện hai lần thì framework nào cũng lấy cùng value.”** Không. Hành vi khác nhau; nên reject hoặc có contract chặt.

**“Một route có ID format đúng là đủ để user đọc được phiếu.”** Sai. Backend phải kiểm object-level authZ (IDOR protection).

**“Link được manager gửi cho U7 thì khi forward cho U8 vẫn có quyền.”** Không. Link không phải bearer authorization trừ khi business có token grant flow riêng.

**“Thêm `role=admin` trong URL thì app có thể mở admin screen.”** Sai. Role từ backend session/policy, không từ query.

**“`?tab=photos` cũng cấp quyền truy cập ảnh khách hàng.”** Sai. Tab chỉ là navigation hint; files/attachments cần quyền riêng.

**“Đã login một lần trước khi link được nhận thì sau account switch không cần kiểm nữa.”** Sai. Session/tenant có thể thay trong khi pending request chạy.

**“Kết quả API của link cũ trả muộn vẫn nên navigate vì request đã thành công.”** Sai khi policy chọn last-intent-wins; cần generation/request identity.

**“Chỉ cần một boolean isDeepLink để giữ nhiều pending links.”** Không đủ lưu target, occurrence, thứ tự hoặc account ownership.

**“Hủy một lần mở INSP-204 thì mọi link INSP-204 trong tương lai phải bị dedup.”** Sai. User có thể chủ động mở lại cùng nội dung.

**“Link có action=delete là cách tiện để xóa nhanh.”** Nguy hiểm. Deep link/GET không tự thực thi destructive command.

**“Email link preview hoặc scanner không bao giờ truy cập URL.”** Không đúng. Có các hệ thống preview/security scanning; không đặt side effect vào GET.

**“Lấy `next` rồi gọi `Intent.parseUri` là cách an toàn để mở màn.”** Sai. Có thể tạo intent redirection; build typed intent mới từ allowlist.

**“Mọi `content://` từ Share Sheet đều có quyền truy cập vĩnh viễn.”** Sai. URI grants/file access có lifecycle riêng, phải xử lý trong share import flow.

**“Nhấn QR thiết bị nghĩa là đã chụp ảnh/xác nhận kiểm tra.”** Sai. Link chỉ mở ngữ cảnh, command nghiệp vụ cần user intent/validation.

**“OAuth callback là một link mở màn nên có thể dùng parser phiếu.”** Sai. Auth callback phải kiểm `state`/PKCE/redirect URI và flow binding.

**“HTTPS association thay PKCE cho OAuth code flow.”** Sai. Hai cơ chế giải quyết hai mối đe dọa khác nhau.

**“Invitation token trong URL có thể log thoải mái vì đã HTTPS.”** Sai. URL vẫn có thể lộ trong logs, history, analytics, screenshots.

**“Lỗi 403 có thể show cache của account trước để người dùng không thấy màn trống.”** Sai. Có thể rò dữ liệu khác tenant.

**“Link đến phiếu sẽ luôn làm server trở nên mới hơn local draft.”** Không. Local draft chưa đồng bộ có thể chứa chỉnh sửa mới và phải có conflict policy.

**“Web fallback chỉ cần landing page cài app.”** Không đủ nếu product có web view/đăng nhập và user chọn browser; cần đường tới nội dung có quyền.

**“Một XCTest parser thành công chứng minh iOS Universal Link hoạt động thật.”** Không. Chưa kiểm AASA/entitlement/CDN/browser behavior.

**“ADB cưỡng ép mở đúng Activity chứng minh App Link verified.”** Không. Phải kiểm OS verification và user link policy riêng.

**“Parser reject nhiều URL là lỗi UX, nên bỏ allowlist cho dễ mở.”** Sai. Reject input không hợp lệ là lớp bảo vệ cần thiết; UX nên có fallback an toàn.

**“OS verified link nghĩa là nội dung có tính toàn vẹn nghiệp vụ.”** Không. Data còn cần TLS/API validation, revision, authZ, freshness.

**“Đã có link thì được tự bật camera/GPS dù chưa xin quyền.”** Sai. Quyền camera/vị trí phải theo feature flow và user intent.

**“Chụp một screenshot có app mở là đủ nghiệm thu.”** Sai. Cần kiểm route ID, auth, state, chữ ký, association, lifecycle, các URL xấu và browser fallback.

## 29. Checklist triển khai và phát hành

### 29.1. Quy trình 20 bước

1. **Định nghĩa URL contract** cho web và app; chọn HTTPS là hình thức chia sẻ chính.
2. **Phân loại nguồn vào** (web, notification, QR, share, OAuth) theo threat model.
3. **Tạo typed routes**: Inspection(ID,Tab), Equipment(ID); không đưa command nhạy cảm vào route.
4. **Xây parser allowlist** cho scheme/host/port/path/query/fragment.
5. **Viết unit corpus** cho host giả, encoding, duplicate query, long IDs và unknown paths.
6. **Thiết kế DeepLinkCoordinator** xử lý pending, login, generation, scene owner, duplicate events.
7. **Định nghĩa API authZ** cho từng phiếu/thiết bị; không dùng URL làm giấy cấp quyền.
8. **Thiết kế cache/offline behavior** theo account/tenant, stale data và draft conflicts.
9. **Cấu hình Android Intent filter** với ACTION_VIEW, BROWSABLE, DEFAULT, HTTPS/host/path và exported.
10. **Phục vụ assetlinks.json** với package/signing SHA-256 thực, HTTPS/JSON/no redirect.
11. **Xem xét Android 15+ dynamic rules** và backward compatibility Android 14 trở xuống nếu cần.
12. **Cấu hình iOS Associated Domains** và AASA theo TeamID.BundleID/components.
13. **Tích hợp SwiftUI/Scene/UIKit callbacks** về một coordinator thay vì xử lý phân tán.
14. **Xây web fallback và login return path** có allowlist, không open redirect.
15. **Tách auth callbacks/invitations** với state/PKCE/expiry/token validation riêng.
16. **Tích hợp notification/QR/widget/share** với adapters riêng và business checks.
17. **Kiểm permission và side effects**: link không tự cấp camera/GPS hay destructive commands.
18. **Test OS verification trên signed builds**, browser contexts và user link settings.
19. **Kiểm telemetry/privacy** không log URLs có secret/tenant/location.
20. **Chốt release evidence và rollback plan** cho association website, DNS, app versions.

### 29.2. Checklist URL/security

- [ ] Host được so sánh từ parsed URI chính xác, không dùng substring.
- [ ] `https` và port/path/query/fragment chỉ theo contract.
- [ ] ID được validate length/grammar; không dùng raw URL làm navigation route.
- [ ] Duplicate/unknown query params bị từ chối hoặc xử lý nhất quán.
- [ ] Encoded separators, double decode, dot segments và userinfo đã test.
- [ ] Không nhận `javascript:`, `intent:`, `file:`, `content:` trong parser web.
- [ ] Không biến `redirect/next` thành open redirect/intent redirection.
- [ ] Deep link chỉ điều hướng; destructive actions có xác nhận/authorization riêng.
- [ ] Backend kiểm object-level authZ; không tin role/tenant từ URL.
- [ ] Payload và logs không chứa tokens/secrets/private customer data.

### 29.3. Checklist Android

- [ ] Intent filter có `VIEW/DEFAULT/BROWSABLE` và HTTPS host đúng.
- [ ] `android:exported` đáp ứng external entry và code xử lý input không tin cậy.
- [ ] `autoVerify` được dùng khi có App Links và website association.
- [ ] Assetlinks HTTPS/JSON/no redirects, package ID/signing SHA-256 khớp.
- [ ] Play App Signing certificate đã được kiểm trên release thực.
- [ ] Merged manifest/filters không bắt quá rộng ngoài dự kiến.
- [ ] Android 14 vs 15+ dynamic rules có test compatibility nếu dùng.
- [ ] `onCreate/onNewIntent` được xử lý đúng; không duplicate navigation.
- [ ] `pm get-app-links` và user settings được kiểm trên device.
- [ ] Custom schemes legacy không được tin như verified URL.

### 29.4. Checklist iOS

- [ ] AASA đúng tên không đuôi, JSON/HTTPS/no redirects.
- [ ] AppID trong AASA khớp TeamID.BundleID của signed target.
- [ ] Associated Domains `applinks:host` không có path/https prefix.
- [ ] Staging/prod domains và entitlements không lẫn.
- [ ] iOS/Apple CDN refresh behavior đã được xét.
- [ ] SwiftUI/Scene/UserActivity callbacks chuyển về một coordinator.
- [ ] Universal Link từ Safari cùng/khác domain đã test đúng ngữ cảnh.
- [ ] Custom URL scheme xử lý riêng, không chứa auth secrets.
- [ ] Multi-scene/iPad state không làm mất form chưa lưu.
- [ ] TestFlight/release-like build đã được kiểm trên iPhone/iPad mục tiêu.

### 29.5. Checklist dữ liệu, UX, vận hành

- [ ] Pending target không mở khi account/tenant không còn phù hợp.
- [ ] 401/403/404/offline/stale được xử lý bằng UI rõ.
- [ ] Cache theo user/tenant và không flash dữ liệu account cũ.
- [ ] Local drafts chưa sync không bị URL navigation ghi đè.
- [ ] Browser fallback hoạt động khi app không cài hoặc web được chọn.
- [ ] Không redirect `/.well-known` verification endpoints.
- [ ] Có hỗ trợ a11y, text tiếng Việt, Back và unsaved changes.
- [ ] Monitoring domain, certificates, signing, association file changes.
- [ ] Test tiers được phân biệt; NOT_RUN không biến thành PASS.
- [ ] Tài liệu migration/rollback khi domain, path hoặc app bundle thay đổi.

### 29.6. Tiêu chí đầu-cuối

~~~text
Website:
  HTTPS association files correct and reachable.

OS:
  Verified domains + user choices respected.

Input:
  Strict parser yields only typed route allowlist.

Session:
  Current user/tenant authenticated; backend object authZ enforced.

Navigation:
  Cold/warm start, state restoration, scene owner,
  no duplicate/stale route, unsaved drafts protected.

Fallback:
  Web, login, forbidden, not found and offline paths clear.

Security:
  No open redirect, intent injection, side-effect GET or token leaks.

Evidence:
  Unit + integration + signed physical devices + web contract.
~~~

## 30. Bài tập thực hành

Mỗi bài là **một tình huống độc lập** trong ứng dụng Field Inspection giả định. Mã, domain, tài khoản, phiên bản và trạng thái không được tự cộng dồn từ bài trước. Người học nên ghi **Given–When–Expect** và lý do bảo mật, không chỉ nói “link hoạt động”.

### Bài tập 1 — Phân loại đúng cơ chế

Cho năm đầu vào:

~~~text
A. https://field.example.com/inspections/INSP-204
B. fieldinspect://inspection/INSP-204
C. Android ACTION_VIEW HTTPS + verified assetlinks.json
D. iOS HTTPS + Associated Domains + AASA
E. navController.navigate("inspection/INSP-204") bên trong app
~~~

Hãy phân biệt **generic deep link, custom scheme, Android App Link, iOS Universal Link và internal route**. Trong những trường hợp nào có web fallback tự nhiên? “Đã verified” có chứng minh U7 được quyền xem INSP-204 không?

### Bài tập 2 — Android manifest

App có applicationId `com.example.fieldinspection`, muốn mở:

~~~text
https://field.example.com/inspections/INSP-204
https://field.example.com/equipment/EQ-710
~~~

nhưng không mở `/admin`. Hãy viết một intent filter `ACTION_VIEW/DEFAULT/BROWSABLE`, HTTPS host/path, `android:autoVerify` và giải thích tại sao Activity phải exported nhưng luôn validate input. Nếu cần hai hosts có ownership khác nhau, nên cẩn thận điều gì khi dùng nhiều thẻ `data`?

### Bài tập 3 — Debug và Play App Signing

Giả sử:

~~~text
Debug app ID: com.example.fieldinspection.debug
Debug signing SHA256: DDD... (minh họa)
Play release app ID: com.example.fieldinspection
Play app-signing SHA256: RRR... (minh họa)
assetlinks.json chỉ có debug package + fingerprint DDD...
~~~

Vì sao debug test PASS không bảo đảm bản Play release PASS? Hãy xác định field nào cần sửa trong DAL và cách kiểm signed binary trên thiết bị. Có được đưa signing private key vào assetlinks không?

### Bài tập 4 — Android 15 Dynamic App Links và Android 14

Backend muốn chỉ mở `/inspections/*`, không cho app bắt `/admin/*`. Developer khai:

~~~text
Manifest: https://field.example.com (không path restriction)
Dynamic assetlinks rule: allow /inspections/*, exclude /*
~~~

Hãy phân tích hành vi mong đợi trên Android 15+ có Google services hỗ trợ và trên Android 14. Tại sao parser app vẫn phải reject `/admin`? Dynamic rules có được mở `/equipment/*` nếu manifest chỉ khai static `/inspections/*` không?

### Bài tập 5 — iOS AASA và entitlement

Target iOS được ký bằng:

~~~text
Team ID: ABCDE12345
Bundle ID: com.example.fieldinspection
Domain: field.example.com
Paths: /inspections/* and /equipment/*
~~~

Hãy viết phần AASA `applinks.details` tối thiểu và Associated Domains entitlement. Nêu tên tệp, đường HTTPS và chính sách không redirect. Nếu Bundle ID staging khác thì cần thay gì?

### Bài tập 6 — iOS Safari cùng domain

Tình huống:

~~~text
App đã cài, Associated Domains/AASA hợp lệ.
User đang xem https://field.example.com/home trong Safari.
User tap https://field.example.com/inspections/INSP-204.
Safari vẫn hiển thị website.
~~~

Đây chắc chắn là AASA lỗi không? Hãy đề xuất cách phân biệt hành vi Safari same-domain với association fail và cách test bằng link từ domain khác/tin nhắn. Có nên ép `fieldinspect://` tự mở app không?

### Bài tập 7 — Custom scheme bị trùng

Hai ứng dụng cùng đăng ký scheme:

~~~text
fieldinspect://inspection/INSP-204
~~~

Tại sao không nên gửi bearer access token trong custom scheme? Hãy đề xuất lựa chọn tốt hơn khi link chia sẻ từ email và mô tả parser/authorization vẫn cần làm.

### Bài tập 8 — Kiểm host giả

Cho URLs:

~~~text
A. https://field.example.com/inspections/INSP-204
B. https://field.example.com.evil.test/inspections/INSP-204
C. https://field.example.com@evil.test/inspections/INSP-204
D. https://field.examp1e.com/inspections/INSP-204
E. https://FIELD.EXAMPLE.COM/inspections/INSP-204
~~~

Theo contract cho phép host `field.example.com` không phân biệt hoa/thường, URL nào được phép? Vì sao `url.contains("field.example.com")` không đủ? Phải kiểm gì khi URI có userinfo hoặc port?

### Bài tập 9 — Encoded path và double decode

Cho các đường:

~~~text
/inspections/INSP-204
/inspections/INSP-204%2Fdelete
/inspections/INSP-204%252Fdelete
/inspections/..%2Fadmin
~~~

Hãy giải thích phép biến đổi của `%2F` và `%252F` nếu decode một lần/hai lần, rồi đề xuất parser policy phù hợp với ID chỉ gồm `INSP-` và chữ số. Có được dùng raw suffix làm file path không?

### Bài tập 10 — Query parameter pollution

User nhận:

~~~text
https://field.example.com/inspections/INSP-204
  ?tab=photos&tab=map&action=delete
~~~

Theo contract chỉ cho một `tab=overview/photos/map`, parser phải trả gì? Vì sao không dùng `getQueryParameter("tab")` rồi bỏ qua tất cả params khác? Có được tự thực thi `action=delete` không?

### Bài tập 11 — ID hợp lệ nhưng không có quyền

User U7 có quyền xem INSP-204 nhưng không được phép xem INSP-205. Người khác gửi:

~~~text
https://field.example.com/inspections/INSP-205
~~~

Parser chấp nhận pattern. Hãy mô tả API request sau auth, điều kiện backend cần kiểm, UX khi 403 và cách tránh dùng cache cũ để lộ nội dung. Đây là loại lỗi bảo mật gì nếu backend trả chi tiết cho U7?

### Bài tập 12 — Link đến khi chưa login

~~~text
T0 app terminated.
T1 user mở link INSP-204?tab=photos.
T2 app khởi động, auth state chưa sẵn.
T3 user đăng nhập U7, được phép INSP-204.
~~~

Hãy thiết kế pending target, cách không navigate trước khi session init, cách consume một lần và điều gì xảy ra khi user Cancel Login hoặc chọn account không được quyền.

### Bài tập 13 — Hai links tới gần nhau

~~~text
t0: link A -> INSP-204, fetch chưa xong.
t1: link B -> EQ-710, user vừa nhấn.
t2: response B đến.
t3: response A đến.
Policy: last explicit user intent wins.
~~~

Hãy ghi state/generation cho từng request và điều kiện accept result. Nếu user cố ý mở lại A sau đó thì có bị chặn vĩnh viễn vì ID A đã từng mở không?

### Bài tập 14 — Local draft chưa đồng bộ

Thiết bị đang có bản nháp INSP-204 revision local 11 (PendingSync), server hiện trả revision 10. User nhấn một App Link tới INSP-204.

Hãy đề xuất việc mở UI, cảnh báo offline/conflict và điều **không được làm** với local draft. Deep link có phải một lệnh đồng bộ/ghi đè dữ liệu không?

### Bài tập 15 — QR dán đè

Kỹ thuật viên quét QR trên thiết bị vật lý. Nội dung:

~~~text
https://field.example.com.evil.test/equipment/EQ-710
~~~

Hãy mô tả màn scanner cần làm gì với input này, quyền camera liên quan và vì sao không coi QR trên nhãn có vẻ hợp lệ là nguồn dữ liệu có thẩm quyền. Nếu QR đúng domain nhưng trỏ EQ-999 user không được phép thì sao?

### Bài tập 16 — Notification có route và action

Push gửi:

~~~json
{
  "type": "inspection_due",
  "eventId": "EV-204",
  "inspectionId": "INSP-204",
  "action": "open"
}
~~~

Hãy thiết kế adapter biến event thành typed route, kiểm auth và current revision. Có được để server gửi URL `intent://...` rồi app parse và gọi `startActivity` không? Nếu event đã cũ hoặc phiếu Completed, UI nên thế nào?

### Bài tập 17 — OAuth callback không thuộc parser phiếu

App bắt đầu Authorization Code + PKCE. Sau khi user chọn một tài khoản khác và khởi động auth attempt thứ hai, callback của attempt thứ nhất tới muộn:

~~~text
attempt1 state=S1, verifier=V1
attempt2 state=S2, verifier=V2
callback state=S1, code=C1
current pending attempt=S2
~~~

App có được exchange C1 với V2 không? Những xác thực nào khác ngoài domain association cần kiểm? Vì sao không lưu full callback URL vào analytics?

### Bài tập 18 — Web fallback và open redirect

Web nhận:

~~~text
https://field.example.com/login
  ?returnTo=https://evil.test/collect
~~~

Hãy thiết kế allowlist cho `returnTo` và xử lý khi app không cài. Phân biệt “app không cài” với “user chủ động ở lại Safari” và nêu cách tránh ép custom scheme.

### Bài tập 19 — Test association thực

App Android debug mở `https://field.example.com/inspections/INSP-204` bằng `adb am start -n com.example.../.MainActivity`, còn app iOS unit test gọi `onOpenURL` trực tiếp thành công.

Hãy xác định:

1. Chúng đã chứng minh điều gì?
2. Chúng **chưa** chứng minh điều gì về Android App Links và iOS Universal Links?
3. Cần kiểm file website, signing/entitlement và browser/OS settings ra sao?
4. Khi lỗi, phải lưu những evidence gì mà không lộ dữ liệu riêng tư?

### Bài tập 20 — Kế hoạch nghiệm thu đầu-cuối

Lập ít nhất **12 ca Given–When–Expect** cho Field Inspection, bao phủ:

- HTTPS web fallback khi không có app.
- Android `assetlinks.json`, signing và Android 14/15 compatibility.
- iOS AASA/Associated Domains và Safari same-domain behavior.
- Custom scheme legacy.
- Host fake, encoded separators, duplicate query và open redirect.
- Logged-out/cross-tenant/IDOR.
- Cold/warm start, onNewIntent/Scene callbacks.
- Two links race và unsaved draft.
- Offline cache và resource đã Completed/Deleted.
- Notification/QR/share source adapters.
- OAuth/magic link flow riêng.
- A11y, telemetry privacy và signed physical-device release tests.

Với mỗi ca, ghi **test tier, fixture, app/OS/browser version, website association status, expected route/permission, actual evidence, FAIL/BLOCKED/NOT_RUN**. Không ghi test giả lập là proof của production-signing domain verification.

## 31. Gợi ý đáp án và điểm cần tự kiểm

<details>
<summary>Mở gợi ý tự đối chiếu 20 bài tập</summary>

**Bài 1 — Phân loại:**

- A là web HTTPS URL **có thể** trở thành verified Android App Link/iOS Universal Link nếu OS association đã cấu hình/được kiểm; URL tự nó chưa chứng minh verified.
- B là custom scheme deep link.
- C là Android verified App Link dựa DAL.
- D là iOS Universal Link dựa Associated Domains/AASA.
- E là internal typed navigation, không qua OS web intent resolver.
- HTTPS A/C/D có **web fallback tự nhiên** khi app không được chọn/cài, trong khi B không mặc nhiên có. Không trường hợp nào tự chứng minh U7 có quyền xem phiếu.

**Bài 2 — Manifest:**

~~~xml
<intent-filter android:autoVerify="true">
    <action android:name="android.intent.action.VIEW" />
    <category android:name="android.intent.category.DEFAULT" />
    <category android:name="android.intent.category.BROWSABLE" />
    <data
        android:scheme="https"
        android:host="field.example.com"
        android:pathPrefix="/inspections/" />
    <data
        android:scheme="https"
        android:host="field.example.com"
        android:pathPrefix="/equipment/" />
</intent-filter>
~~~

Đặt trong Activity external `android:exported="true"`, dùng parser allowlist để reject query/path không được hỗ trợ. Nhiều `data` cùng filter có quy tắc kết hợp; tránh trộn schemes/hosts/path từ các policy độc lập dẫn tới bắt quá rộng, kiểm merged manifest và test từng host.

**Bài 3 — Signing:** `assetlinks.json` cần statement cho `com.example.fieldinspection` và **SHA-256 certificate ký app phát qua Google Play**, không chỉ debug. Một file có thể khai nhiều app statements khi thực sự có lý do. Kiểm binary/signing trên release track và `pm get-app-links`. File DAL công khai chứa fingerprint, **không bao giờ chứa signing private key**.

**Bài 4 — Dynamic rules:** Với manifest khai toàn host, Android 15+ có Google services hỗ trợ có thể tinh chỉnh theo rule server sau refresh; Android 14 chỉ dựa static scope và có thể bắt cả `/admin`. Parser app vẫn phải reject `/admin` vì dynamic rules không phải security boundary và có thể chưa refresh. Dynamic rules **không mở rộng** vượt static maximum scope, nên nếu manifest chỉ khai `/inspections/*` thì rule `/equipment/*` không tự mở đường đó.

**Bài 5 — AASA/entitlement:**

~~~json
{
  "applinks": {
    "details": [
      {
        "appIDs": ["ABCDE12345.com.example.fieldinspection"],
        "components": [
          {"/": "/inspections/*"},
          {"/": "/equipment/*"}
        ]
      }
    ]
  }
}
~~~

File `https://field.example.com/.well-known/apple-app-site-association` **không có đuôi**, không redirect, JSON hợp lệ. Entitlement `applinks:field.example.com` trên signed app; staging Bundle ID cần entry/capability tương ứng. AASA chỉ điều khiển routing, parser/backend vẫn bắt buộc.

**Bài 6 — Safari:** Safari cùng-domain link **có thể ở lại browser theo user intent**, không nhất thiết AASA fail. Test URL từ domain khác, Messages/email, checked AASA origin, Associated Domains entitlement, Apple CDN refresh, bundle ID và iOS device. Không ép một custom scheme từ trang web chỉ để vượt user choice.

**Bài 7 — Custom scheme:** Scheme không có quyền sở hữu độc quyền, ứng dụng khác có thể đăng ký giống. Một bearer token trong URL có thể bị interception/logged. Dùng HTTPS verified App/Universal Links cho link chia sẻ, và nếu auth redirect thì **PKCE/state/nonce/redirect matching** riêng. Parser source chưa verified vẫn phải validate ID/path/query và backend authZ.

**Bài 8 — Host giả:** Chỉ **A và E** được phép theo contract, vì scheme/host hợp lệ không phân biệt hoa/thường. B host khác, C có userinfo trước `@` và host `evil.test`, D typo/homograph. `contains`/`startsWith` không phân biệt host thực; dùng URL parser exact host, scheme, port policy và userinfo validation.

**Bài 9 — Encoding:** `%2F` decode thành `/`; `%252F` decode một lần thành `%2F`, hai lần thành `/`. Với ID giả chỉ có `INSP-[0-9]{1,8}`, từ chối percent-encoded path và chỉ nhận exact grammar. Không dùng suffix từ URI làm filesystem path hoặc lệnh.

**Bài 10 — Query:** Parser phải **reject toàn bộ URL** vì có hai giá trị `tab` và `action` ngoài allowlist. Chỉ lấy một `tab` rồi bỏ phần khác có thể gây parser inconsistencies/parameter pollution. `action=delete` không được chạy; destructive command cần user intent, authZ, confirmation/expected revision.

**Bài 11 — IDOR:** Parser chỉ xác nhận ID format đúng. Backend cần nhận request dưới session U7, kiểm **object-level permission** và trả 403 hoặc NotAvailable/404 theo policy. Không show cached detail INSP-205 của user khác. Nếu server trả nội dung INSP-205 cho U7 không có quyền, đó là **Insecure Direct Object Reference / Broken Object Level Authorization (BOLA)**.

**Bài 12 — Chờ login:** `Inspection("INSP-204",Photos)` được lưu như typed pending target (generation/owner/session context), không chứa raw token. Sau login U7, fetch INSP-204 và authZ rồi navigate một lần, consume target. Cancel login → clear hoặc giữ theo policy an toàn; user khác account → kiểm lại quyền, không tự hiển thị cached detail.

**Bài 13 — Race:** Gán generation 41 cho A, 42 cho B; chỉ apply response nếu `responseGeneration == currentGeneration`, đúng user/tenant, và target còn pending. Response A đến muộn bị bỏ khỏi navigation; có thể cache nếu hợp lệ theo policy. Một lần nhấn A sau đó là **intent occurrence mới**, không bị chặn vĩnh viễn.

**Bài 14 — Offline draft:** Route chỉ chọn INSP-204; repository phát hiện local revision 11 PendingSync so với server revision 10, hiển thị nội dung local theo policy và cảnh báo chưa đồng bộ. Không ghi đè bản nháp 11, không tự gửi/sửa phiếu vì người dùng chỉ nhấn một URL. Sync/conflict resolution có logic và version riêng.

**Bài 15 — QR:** Parser reject host `field.example.com.evil.test`, không navigate hoặc mở web bất kỳ từ raw QR. Camera permission chỉ được xin trong scanner flow khi user chọn quét. QR đúng domain nhưng EQ-999 user không được quyền: fetch dưới current session và báo NotAvailable/Forbidden, không lộ device detail.

**Bài 16 — Notification:** Dùng typed schema `inspectionId=INSP-204`, `eventId=EV-204`; validate format và chuyển sang coordinator. Không dùng raw `intent://...` để gọi `Intent.parseUri/startActivity`. Fetch current revision/rights; nếu Completed có thể mở detail read-only hoặc báo trạng thái đã hoàn thành. Notification payload không là nguồn sự thật.

**Bài 17 — OAuth:** Callback S1 đến khi pending flow S2 **phải bị reject/handled as stale**, không exchange C1 bằng V2. Cần verify `state` matching active auth attempt, redirect URI, PKCE verifier/challenge, issuer/nonce where applicable, code single-use và account/session context. Raw callback URL có authorization code/state có thể bị leak nếu đưa vào analytics.

**Bài 18 — Fallback:** `returnTo` chỉ nhận relative allowlisted path như `/inspections/INSP-204` hoặc verified same-origin destination; không redirect tới `https://evil.test/collect`. HTTPS link tự mở web khi app chưa cài hoặc web được chọn. Safari same-domain cũng có thể giữ website dù app đã cài; không ép custom scheme liên tục.

**Bài 19 — Phạm vi test:** Android `am start -n` chứng minh Activity/URI adapter nếu Intent đã được chuyển tới nó; không chứng minh OS domain verification vì force component. iOS gọi `onOpenURL` trực tiếp chứng minh parser/coordinator entry, không chứng minh AASA/entitlement/browser handoff. Cần test DAL/AASA hosting, package SHA-256/TeamID.BundleID, OS verified state, iOS CDN và click từ browser/email trên **signed build**. Lưu app version/OS/source/host/decision/state/reason, không log full URL có token.

**Bài 20 — Kế hoạch:** Mỗi case có Given (device/build/association/session), When (URL/source/lifecycle), Expect (route parse, authorization, no side effects, UI/fallback), tier và actual evidence. Bộ test đủ nên gồm parser hostile URL, Android signing+OS verification, iOS AASA/Safari, custom scheme, OAuth callback, cross-account IDOR, cold/warm scenes, pending login/race, offline/draft, notification/QR, a11y/log privacy và website fallback. **Unit pass không thay signed physical-device App/Universal Link verification**.

</details>

## 32. Tài liệu chính thức và đối chiếu theo phiên bản

Các cơ chế app association, domain verification và API navigation có thể thay đổi theo **Android version/target SDK/Google services, iOS/Xcode version, browser context, ký ứng dụng và cấu hình website**. Những đường dẫn sau giúp kiểm lại yêu cầu cụ thể cho phiên bản đang triển khai. Bài này không thay thế tài liệu vendor hay security review.

### 32.1. Android App Links và Intent

1. **About App Links:** https://developer.android.com/training/app-links/about
2. **Add Intent filters for App Links:** https://developer.android.com/training/app-links/add-applinks
3. **Configure website associations and dynamic rules:** https://developer.android.com/training/app-links/configure-assetlinks
4. **Verify App Links:** https://developer.android.com/training/app-links/verify-applinks
5. **Test App Links:** https://developer.android.com/training/app-links/test-applinks
6. **Troubleshoot App Links:** https://developer.android.com/training/app-links/troubleshoot
7. **App Links FAQ and backward compatibility:** https://developer.android.com/training/app-links/faq
8. **Android Uri reference:** https://developer.android.com/reference/android/net/Uri
9. **Android Intent and Intent filters:** https://developer.android.com/guide/components/intents-filters
10. **Android App Links/Jetpack Navigation:** https://developer.android.com/guide/navigation/design/deep-link

### 32.2. Android bảo mật deep links và Intents

1. **Unsafe use of deep links:** https://developer.android.com/privacy-and-security/risks/unsafe-use-of-deeplinks
2. **Intent redirection:** https://developer.android.com/privacy-and-security/risks/intent-redirection
3. **Android exported component security:** https://developer.android.com/privacy-and-security/risks/android-exported
4. **Android Digital Asset Links statement format:** https://developers.google.com/digital-asset-links/v1/getting-started

Đặc biệt, tài liệu Android về **unsafe use of deep links** khuyến nghị validation đầu vào và kiểm authentication/authorization; `autoVerify` không tự biến mọi URI thành lệnh an toàn.

### 32.3. Apple Universal Links và custom schemes

1. **Allowing apps and websites to link to your content:** https://developer.apple.com/documentation/xcode/allowing-apps-and-websites-to-link-to-your-content
2. **Supporting associated domains:** https://developer.apple.com/documentation/xcode/supporting-associated-domains
3. **Supporting universal links in your app:** https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app
4. **Associated Domains Entitlement:** https://developer.apple.com/documentation/bundleresources/entitlements/com.apple.developer.associated-domains
5. **TN3155: Debugging universal links:** https://developer.apple.com/documentation/technotes/tn3155-debugging-universal-links
6. **Defining a custom URL scheme:** https://developer.apple.com/documentation/xcode/defining-a-custom-url-scheme-for-your-app
7. **NSUserActivity:** https://developer.apple.com/documentation/foundation/nsuseractivity
8. **SwiftUI onOpenURL:** https://developer.apple.com/documentation/swiftui/view/onopenurl(perform:)
9. **URLComponents:** https://developer.apple.com/documentation/foundation/urlcomponents

Apple cảnh báo **Universal Links và custom URL schemes đều là cổng vào tiềm ẩn rủi ro nếu xử lý tham số không an toàn**. AASA và entitlement bảo vệ quan hệ domain/app, không thay parser và business authorization.

### 32.4. Authentication/OAuth và mobile security

1. **RFC 8252 — OAuth 2.0 for Native Apps:** https://www.rfc-editor.org/rfc/rfc8252
2. **RFC 7636 — Proof Key for Code Exchange (PKCE):** https://www.rfc-editor.org/rfc/rfc7636
3. **OAuth 2.0 Security Best Current Practice (RFC 9700):** https://www.rfc-editor.org/rfc/rfc9700
4. **OWASP MASVS — Platform Interaction:** https://mas.owasp.org/MASVS/controls/MASVS-PLATFORM/
5. **OWASP Mobile Security Testing Guide:** https://mas.owasp.org/MASTG/

Các tài liệu này đặc biệt hữu ích nếu sản phẩm có **invitation, magic link, login callback, deep-link hijacking hoặc định tuyến tới tác vụ nhạy cảm**. Không áp một parser đọc phiếu cho mọi authentication callback.

### 32.5. Những điều phải kiểm khi nâng phiên bản

| Hạng mục | Cần xác minh |
| --- | --- |
| Android target SDK | Intent filters/`exported`/domain verification/behavior user selection |
| Android 15+ Dynamic Links | Server rules/Android 14 fallback/Google services/update delay |
| Android signing | Play App Signing SHA-256 khác upload/debug key |
| iOS signing | TeamID.BundleID, entitlements trong binary đã ký |
| Apple CDN | AASA refresh/caching và Safari browser context |
| URL contract | Legacy paths, query params, Unicode/percent encoding policy |
| OAuth/security | PKCE/state/redirect exact match, account binding |
| User data | Login, tenant permissions, offline cache, GDPR/retention tùy khu vực |
| Monitoring | Association endpoint uptime, parser reject reason, no sensitive URL logs |

### 32.6. Câu hỏi review kiến trúc

1. Những URL nào **thực sự cần mở app**, và những URL nào web-only?
2. Domain association trên Android/iOS đã được kiểm bằng **binary đã ký** chưa?
3. Link tới phiếu khi app chưa login sẽ được giữ/hủy thế nào?
4. Có kiểm backend object-level authorization cho **mọi ID từ link** không?
5. Parser có từ chối userinfo, host giả, encoded separators, duplicate query không?
6. Có route nào tự thực hiện cập nhật/xóa khi chỉ mở URL không?
7. Có cơ chế chống stale response và duplicate navigation qua lifecycle không?
8. Với hai scenes, một link từ bên ngoài thuộc scene nào?
9. Nếu server offline hoặc phiếu đã bị thu hồi quyền, có UI an toàn không?
10. Khi đổi domain, signing, app bundle hoặc OAuth redirect, ai sở hữu migration và rollback?

## Tổng kết

**Deep link là ý định mở một nội dung trong ứng dụng; Android App Link và iOS Universal Link là hai cơ chế xác minh website–ứng dụng đối với URL HTTPS.** Trên Android cần khai `ACTION_VIEW`, `BROWSABLE`, `DEFAULT`, `android:autoVerify` và phục vụ `/.well-known/assetlinks.json` với **applicationId/signing SHA-256 đúng**. Trên iOS cần **Associated Domains** và `apple-app-site-association` với **TeamID.BundleID** cùng paths đã khai; Apple CDN và browser context có thể ảnh hưởng thời điểm/hành vi mở. Android 15+ có Dynamic App Links nhưng quy tắc server chỉ tinh chỉnh trong phạm vi manifest và không thay kiểm bảo mật của app.

**Xác minh domain không phải xác thực người gửi hay ủy quyền xem dữ liệu.** Dù URL đến từ browser, email, QR, notification, custom scheme hoặc Universal Link, ứng dụng vẫn phải dùng **URI/URLComponents parser với allowlist chặt**, kiểm scheme/host/port/path/query và tránh encoded-path ambiguity, double decode, intent redirection, open redirect. Sau khi có typed route, **session hiện hành, tenant và backend object-level authorization** quyết định INSP-204/EQ-710 có được xem không. Link có thể stale, được forward hoặc được click khi user đã chuyển account; không được dùng payload làm giấy phép.

Một triển khai bền vững cần **DeepLinkCoordinator** giữ pending target qua login và lifecycle theo policy, chống **kết quả request cũ ghi đè link mới**, tránh duplicate navigation và bảo vệ **bản nháp chưa lưu/offline**. OAuth/magic link/invitation phải là flow riêng với `state`/PKCE/token expiry/confirmation tương ứng. Khi app không nhận link, **web HTTPS fallback** vẫn cần an toàn và có quyền. Nghiệm thu phải bao gồm **unit parser, backend authZ, website association, signed-device OS verification và UX**, không chỉ thử mở Activity hoặc gọi SwiftUI callback bằng URL giả. **Một liên kết tích hợp hệ điều hành tốt mở đúng nội dung, đúng tài khoản, đúng thời điểm—và không làm thêm bất kỳ thao tác nào mà người dùng chưa cho phép.**
