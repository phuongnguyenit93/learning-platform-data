# Kiểm tra liên kết ứng dụng với tên miền

## Mục tiêu bài học

Sau bài học, người học có thể giải thích cơ chế xác minh liên kết giữa ứng dụng di động và tên miền HTTPS; phân biệt Android App Links, iOS Universal Links và OAuth redirect URI; kiểm tra tệp Digital Asset Links và Apple App Site Association; xác định các giá trị package, signing certificate, application identifier và host phải khớp; đồng thời xử lý an toàn callback OAuth 2.0/OIDC trên thiết bị di động.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay Spring Security.

## Vì sao ứng dụng di động cần xác minh liên kết với tên miền?

Ứng dụng di động thường cần mở một đường dẫn HTTPS trong ứng dụng thay vì luôn mở trình duyệt. Ví dụ, người dùng chạm vào `https://login.example.com/mobile/callback` hoặc một liên kết đến nội dung trong ứng dụng. Hệ điều hành cần có căn cứ để biết tên miền đó cho phép ứng dụng cụ thể xử lý những đường dẫn nào.

**Domain association** là cơ chế để chủ sở hữu tên miền công bố mối liên hệ với một ứng dụng. Ứng dụng khai báo rằng nó muốn xử lý liên kết của một host; máy chủ của host cung cấp tệp association; hệ điều hành kiểm tra tệp này với danh tính ứng dụng đã cài đặt. Khi xác minh thành công, hệ điều hành có thể mở URL phù hợp trực tiếp trong ứng dụng.

Hai cơ chế phổ biến là:

- **Android App Links:** Android xác minh liên kết giữa website và ứng dụng thông qua Digital Asset Links, thường được công bố tại `/.well-known/assetlinks.json`.
- **iOS Universal Links:** iOS xác minh liên kết giữa website và ứng dụng thông qua Apple App Site Association (AASA), thường được công bố tại `/.well-known/apple-app-site-association` và entitlement Associated Domains trong ứng dụng.

Domain association giúp hệ điều hành phân biệt ứng dụng được website cho phép xử lý liên kết với một ứng dụng khác tự ý khai báo cùng URL. Điều này đặc biệt hữu ích cho OAuth redirect sử dụng HTTPS URL trên thiết bị di động, nhưng không thay thế các kiểm tra giao thức OAuth/OIDC.

## Phân biệt domain association, deep link và OAuth redirect URI

Các khái niệm liên quan nhưng giải quyết những vấn đề khác nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Deep link | URL nào mở một màn hình hoặc chức năng trong ứng dụng? | `https://links.example.com/orders/123`. |
| Domain association | Tên miền có xác nhận ứng dụng cụ thể được phép xử lý URL của nó không? | Website công bố AASA hoặc `assetlinks.json`. |
| OAuth redirect URI | Authorization server được phép trả authorization response về địa chỉ nào của client? | `https://login.example.com/mobile/callback`. |
| `state` | Callback có thuộc giao dịch đăng nhập do ứng dụng khởi tạo không? | Giá trị ngẫu nhiên gắn với authorization request. |
| PKCE | Authorization code có được đổi bởi client giữ đúng verifier không? | `code_challenge` và `code_verifier`. |
| OIDC `nonce` | ID token có được liên kết với authentication request tương ứng không? | Giá trị nonce được kiểm tra trong ID token. |

Domain association chứng minh mối liên hệ website–ứng dụng ở cấp nền tảng. OAuth redirect URI registration ràng buộc địa chỉ callback ở authorization server. `state`, PKCE và `nonce` bảo vệ giao dịch đăng nhập. Một triển khai an toàn cần các lớp này phối hợp đúng vai trò.

Không được kết luận rằng callback hợp lệ chỉ vì hệ điều hành mở ứng dụng. Ứng dụng vẫn phải kiểm tra `state`, xử lý authorization response đúng giao dịch, đổi code bằng PKCE và xác minh ID token nếu dùng OIDC.

## Mô hình tin cậy của domain association

Quy trình tổng quát gồm bốn thành phần:

1. **Ứng dụng:** khai báo host mà ứng dụng muốn xử lý và danh tính ứng dụng, ví dụ package name/certificate trên Android hoặc application identifier trên iOS.
2. **Tên miền:** phục vụ tệp association qua HTTPS tại vị trí well-known.
3. **Hệ điều hành:** tải và kiểm tra tệp, so khớp danh tính ứng dụng với ứng dụng đã cài.
4. **Ứng dụng khi nhận URL:** kiểm tra host, scheme, path và tham số trước khi điều hướng nội bộ hoặc xử lý callback.

```mermaid
sequenceDiagram
    participant App as Ứng dụng di động
    participant OS as Hệ điều hành
    participant Web as Máy chủ tên miền
    participant User as Người dùng
    App->>OS: Khai báo host cần liên kết
    OS->>Web: GET tệp association qua HTTPS
    Web-->>OS: assetlinks.json hoặc AASA
    OS->>OS: So khớp host và danh tính ứng dụng
    OS-->>App: Ghi nhận trạng thái liên kết
    User->>OS: Mở URL HTTPS thuộc host
    OS->>OS: Chọn ứng dụng được xác minh hoặc trình duyệt
    OS-->>App: Chuyển URL đến ứng dụng nếu phù hợp
    App->>App: Kiểm tra URL và giao dịch trước khi xử lý
```

Tệp association thường là dữ liệu công khai. Nó không chứa client secret, private key, access token hoặc refresh token. Bảo mật đến từ việc máy chủ tên miền được kiểm soát, TLS hợp lệ, nội dung association chính xác và hệ điều hành kiểm tra danh tính ứng dụng.

## Android App Links và Digital Asset Links

### Tệp `assetlinks.json`

Android App Links sử dụng Digital Asset Links để liên kết website với ứng dụng Android. Với host `links.example.com`, tệp thường được phục vụ tại:

```text
https://links.example.com/.well-known/assetlinks.json
```

Ví dụ nội dung:

```json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.mobile",
      "sha256_cert_fingerprints": [
        "12:34:56:78:90:AB:CD:EF:12:34:56:78:90:AB:CD:EF:12:34:56:78:90:AB:CD:EF:12:34:56:78:90:AB:CD:EF"
      ]
    }
  }
]
```

Các giá trị là placeholder minh họa. Tệp phải chứa package name và SHA-256 fingerprint của chứng thư thực sự ký ứng dụng phát hành. Quan hệ `delegate_permission/common.handle_all_urls` cho biết website ủy quyền cho ứng dụng xử lý các URL phù hợp trên host.

### Khai báo host trong ứng dụng Android

Ứng dụng khai báo intent filter cho URL HTTPS và bật xác minh tự động. Ví dụ cấu hình khái niệm:

```xml
<intent-filter android:autoVerify="true">
    <action android:name="android.intent.action.VIEW" />
    <category android:name="android.intent.category.DEFAULT" />
    <category android:name="android.intent.category.BROWSABLE" />
    <data
        android:scheme="https"
        android:host="links.example.com"
        android:pathPrefix="/mobile/" />
</intent-filter>
```

Host trong intent filter phải khớp host được website công bố. Path nên giới hạn theo nhu cầu, ví dụ `/mobile/` hoặc `/oauth/callback`, thay vì cho ứng dụng xử lý mọi đường dẫn nếu không cần.

### Kiểm tra package và signing certificate

Ba thông tin phải được đối chiếu:

- `package_name` trong `assetlinks.json` phải khớp application ID/package của bản ứng dụng cài trên thiết bị.
- `sha256_cert_fingerprints` phải khớp chứng thư ký APK được phân phối cho người dùng.
- Host trong intent filter phải khớp chính xác host phục vụ tệp association.

Nếu ứng dụng phát hành qua Google Play App Signing, chứng thư ký APK mà người dùng tải về có thể khác upload certificate mà đội phát triển dùng để tải bản build lên Play Console. Cần lấy fingerprint của app signing certificate thực tế cho bản phát hành. Nếu có nhiều chứng thư hợp lệ do quy trình ký hoặc rotation, chỉ khai báo những fingerprint thực sự cần hỗ trợ và còn được tin cậy.

Không đưa fingerprint debug vào cấu hình production chỉ để làm cho bản debug xác minh thành công. Có thể dùng cấu hình domain/test riêng cho môi trường phát triển. Nếu certificate thay đổi, cập nhật association file và kiểm tra quá trình phân phối/caching trước khi phát hành bản mới.

## iOS Universal Links và Apple App Site Association

### Tệp AASA

iOS Universal Links sử dụng Apple App Site Association để website khai báo ứng dụng được phép xử lý các URL. Với host `links.example.com`, tệp thường được phục vụ tại:

```text
https://links.example.com/.well-known/apple-app-site-association
```

Tệp không có phần mở rộng `.json`. Máy chủ cần phục vụ nội dung JSON qua HTTPS; không yêu cầu đăng nhập và tránh redirect sang host hoặc đường dẫn khác. Ví dụ:

```json
{
  "applinks": {
    "details": [
      {
        "appIDs": [
          "ABCDE12345.com.example.mobile"
        ],
        "components": [
          {
            "/": "/mobile/*",
            "comment": "Liên kết nội dung di động"
          },
          {
            "/": "/oauth/callback",
            "comment": "Callback đăng nhập di động"
          }
        ]
      }
    ]
  }
}
```

`ABCDE12345` là application identifier prefix minh họa (thường trùng Team ID trong cấu hình hiện đại); cần dùng đúng prefix gắn với ứng dụng và provisioning/signing configuration. Phần `com.example.mobile` phải khớp bundle identifier. Không sao chép placeholder vào production.

Một số cấu hình AASA cũ dùng trường `appID` và `paths`; cấu trúc `appIDs` cùng `components` là dạng hiện đại. Hãy dùng cấu trúc được hệ điều hành hỗ trợ và thống nhất với cấu hình ứng dụng.

### Associated Domains entitlement

Ứng dụng iOS khai báo entitlement Associated Domains, ví dụ:

```text
applinks:links.example.com
```

Host phải khớp với nơi AASA được phục vụ. Nếu ứng dụng cần nhiều host, mỗi host cần được khai báo và có association phù hợp. Không giả định khai báo `example.com` tự động xác minh tất cả subdomain như `login.example.com` hoặc `links.example.com`.

### Đối chiếu application identifier

Giá trị trong AASA phải khớp ứng dụng thực tế:

- Application identifier prefix phải đúng với prefix trong signing/provisioning profile.
- Bundle identifier phải khớp bundle ID của ứng dụng.
- Host trong Associated Domains phải khớp host cung cấp AASA.
- Các path/components chỉ nên cho phép những URL mà ứng dụng thực sự xử lý.

Nếu Team ID, prefix, bundle ID hoặc host không khớp, hệ điều hành có thể không xác minh liên kết. Không dùng AASA để khai báo secret; mọi người truy cập URL well-known đều có thể đọc nội dung.

## Kiểm tra tệp association trên máy chủ

Có thể kiểm tra endpoint bằng trình duyệt hoặc công cụ HTTP. Ví dụ:

```bash
curl -i https://links.example.com/.well-known/assetlinks.json
curl -i https://links.example.com/.well-known/apple-app-site-association
```

Khi kiểm tra, xác nhận:

1. Endpoint trả về HTTP `200` và nội dung đúng, không phải trang HTML lỗi hoặc trang đăng nhập.
2. TLS certificate hợp lệ, hostname khớp và chuỗi chứng thư được tin cậy.
3. Không có redirect không mong muốn; đặc biệt tránh redirect sang host khác hoặc yêu cầu xác thực.
4. Body là JSON hợp lệ và đúng cấu trúc của nền tảng.
5. `Content-Type` phù hợp với JSON; với AASA, cấu hình `application/json` là lựa chọn thông dụng.
6. CDN, WAF, reverse proxy và cache không trả phiên bản cũ hoặc nội dung khác nhau theo vùng.
7. Tệp không chứa package, fingerprint, application identifier hoặc path ngoài dự kiến.

Không kiểm tra endpoint bằng cách gửi client secret, access token hoặc cookie đăng nhập. Tệp association là tài nguyên công khai, không cần credential.

## Kiểm tra trạng thái xác minh trên thiết bị

HTTP 200 và JSON hợp lệ chỉ chứng minh tệp có thể được tải; chưa chứng minh hệ điều hành đã chấp nhận liên kết cho ứng dụng đang cài. Cần kiểm tra cả hai phía:

**Trên Android:**

- Kiểm tra manifest đã khai báo `https`, host và `android:autoVerify="true"` đúng chưa.
- Kiểm tra package name và signing certificate fingerprint của bản cài thực tế.
- Kiểm tra trạng thái domain verification bằng công cụ hệ thống phù hợp với phiên bản Android, ví dụ lệnh `pm get-app-links` trên thiết bị hỗ trợ.
- Thử mở URL từ một ứng dụng khác hoặc trình duyệt và xác nhận đúng ứng dụng được chọn.
- Kiểm tra cài đặt người dùng về việc mở liên kết được hỗ trợ; người dùng có thể thay đổi lựa chọn mở link trên một số phiên bản Android.

**Trên iOS:**

- Kiểm tra entitlement Associated Domains có trong bản build ký phát hành.
- Kiểm tra AASA có đúng application identifier và path/components.
- Cài bản ứng dụng được ký đúng và thử mở Universal Link từ ứng dụng khác, Mail hoặc Messages.
- Kiểm tra log hệ thống và công cụ chẩn đoán Universal Links khi cần; lưu ý hệ điều hành có thể cache kết quả association.
- Thử trên thiết bị thật và bản build phân phối, không chỉ dựa vào cấu hình simulator hoặc build debug.

Nếu liên kết mở trình duyệt thay vì ứng dụng, cần kiểm tra lần lượt host, path, tệp association, signing identity, entitlement/manifest, trạng thái xác minh và cache. Không khắc phục bằng cách mở rộng mọi path hoặc thêm mọi certificate mà không xác định nguyên nhân.

## Subdomain và nhiều môi trường

Domain association gắn với host cụ thể. Nếu ứng dụng dùng các host sau:

```text
login.example.com
links.example.com
staging.example.net
```

cần kiểm tra association cho từng host mà ứng dụng khai báo. Việc domain gốc có tệp hợp lệ không mặc nhiên chứng minh mọi subdomain được liên kết.

Nên tách rõ:

- Production host và production signing identity.
- Staging/test host và signing identity của môi trường test.
- Host chỉ phục vụ nội dung công khai và host nhận OAuth callback.

Không để domain staging cho phép một bản ứng dụng debug xử lý callback production. Không dùng chung cấu hình association quá rộng giữa các ứng dụng có ranh giới tin cậy khác nhau.

## Domain association trong OAuth 2.0/OIDC trên mobile

Với ứng dụng native, OAuth 2.0 khuyến nghị sử dụng external user-agent cho authorization request, thường là trình duyệt hệ thống hoặc phiên trình duyệt được hệ điều hành quản lý. Không thu thập mật khẩu người dùng trong WebView nhúng do ứng dụng tự kiểm soát.

Một luồng điển hình:

1. Ứng dụng tạo `state`, OIDC `nonce` nếu dùng OIDC, và PKCE `code_verifier`.
2. Ứng dụng mở authorization endpoint trong external user-agent với Authorization Code Flow và `code_challenge`.
3. Authorization server xác thực người dùng và chuyển hướng đến redirect URI HTTPS đã đăng ký.
4. Hệ điều hành dùng App Links/Universal Links đã xác minh để chuyển callback đến đúng ứng dụng nếu cấu hình và trạng thái thiết bị cho phép.
5. Ứng dụng kiểm tra `state`, lấy authorization code và gửi code cùng `code_verifier` đến token endpoint.
6. Nếu dùng OIDC, ứng dụng xác minh ID token, gồm chữ ký, issuer, audience, thời hạn và nonce.
7. Ứng dụng mới hoàn tất phiên đăng nhập cục bộ.

Ví dụ redirect URI:

```text
https://login.example.com/mobile/callback
```

Để luồng an toàn, cần đồng thời:

- Authorization server đăng ký chính xác redirect URI của client.
- Domain `login.example.com` công bố association cho đúng ứng dụng di động.
- Ứng dụng chỉ xử lý callback trên host/path đã định nghĩa.
- `state` được kiểm tra để chống callback giả mạo/CSRF.
- PKCE được dùng để ràng buộc authorization code với giao dịch do ứng dụng khởi tạo.
- OIDC `nonce` được kiểm tra trong ID token khi có gửi nonce.

Domain association không thay thế redirect URI allowlist tại authorization server. Redirect URI được đăng ký cũng không thay thế kiểm tra association trên thiết bị.

## Vì sao HTTPS claimed link tốt hơn custom URI scheme?

Custom URI scheme như `myapp://callback` có thể bị một ứng dụng khác trên thiết bị đăng ký cùng scheme. Khi có nhiều ứng dụng cùng khai báo scheme, hệ điều hành hoặc người dùng có thể chọn sai ứng dụng, tạo cơ hội chặn authorization response.

Claimed HTTPS redirect URI kết hợp App Links/Universal Links giúp gắn host với ứng dụng đã được website cho phép. Tuy vậy, ứng dụng vẫn cần PKCE và state vì domain association không chứng minh request callback hiện tại thuộc đúng giao dịch OAuth.

Nếu buộc phải dùng private-use URI scheme theo môi trường hoặc provider, hãy tuân theo hướng dẫn OAuth native app, dùng PKCE, xác minh state và không đặt secret trong ứng dụng. Không tự thiết kế scheme dễ đoán hoặc dùng một scheme chung có thể xung đột với ứng dụng khác.

## Kiểm tra callback trong ứng dụng

Sau khi hệ điều hành chuyển URL đến ứng dụng, ứng dụng cần kiểm tra URL trước khi dùng tham số:

- Scheme phải là `https` nếu redirect URI đã đăng ký là HTTPS.
- Host phải đúng host callback được cấu hình.
- Path phải khớp callback endpoint đã đăng ký.
- Không chấp nhận URL có userinfo, host gần giống, port hoặc path bất thường.
- Chỉ nhận các tham số OAuth/OIDC dự kiến; từ chối hoặc bỏ qua tham số không được định nghĩa theo chính sách.
- `state` phải khớp giao dịch còn hiệu lực và chỉ được dùng một lần.
- Authorization code chỉ được đổi tại token endpoint đúng issuer bằng PKCE verifier của giao dịch.
- Không đưa code, token hoặc verifier vào log, analytics hay crash report.

Không tự điều hướng đến URL tùy ý lấy từ tham số `return_to`, `continue` hoặc `redirect` trong callback. Nếu cần quay lại một màn hình trong ứng dụng, lưu một route nội bộ đã kiểm tra trước khi bắt đầu authorization flow và khôi phục route đó sau khi callback hợp lệ.

## Các tình huống lỗi và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| URL luôn mở trong trình duyệt | Association chưa được xác minh, host/path không khớp hoặc người dùng chọn mở bằng browser. | Kiểm tra tệp, cấu hình app và trạng thái domain verification trên thiết bị. |
| Android App Links không được xác minh | Package name hoặc fingerprint sai; endpoint lỗi/redirect; intent filter sai host. | Đối chiếu app signing certificate, `assetlinks.json`, manifest và kết quả hệ thống. |
| iOS Universal Links không hoạt động | AASA sai identifier/path, entitlement thiếu hoặc host chưa khai báo. | Kiểm tra AASA, application identifier, Associated Domains và log hệ thống. |
| Chỉ bản debug hoạt động | Association chỉ chứa debug certificate hoặc entitlement/identifier của debug khác release. | Kiểm tra bản ký phát hành và cấu hình production riêng. |
| Chỉ một subdomain hoạt động | Association được cấu hình trên host khác. | Kiểm tra từng host và entitlement/manifest tương ứng. |
| Callback mở đúng app nhưng login thất bại | `state`, PKCE verifier, redirect URI hoặc issuer không khớp. | Kiểm tra transaction state, code exchange và cấu hình client. |
| Liên kết từng hoạt động nhưng sau deploy bị lỗi | CDN/cache hoặc file association thay đổi, OS vẫn giữ kết quả cũ. | Kiểm tra response tại mọi edge, cache policy và trạng thái xác minh trên thiết bị. |
| App nhận URL ngoài dự kiến | Intent filter/components quá rộng hoặc app không kiểm tra URL. | Giới hạn host/path và xác thực URL trước khi xử lý. |

Không khắc phục lỗi bằng cách bỏ kiểm tra `state`, bỏ PKCE, chấp nhận mọi host hoặc tự động xử lý mọi URL HTTPS. Khi association thất bại, có thể để URL mở trên web theo fallback an toàn thay vì chuyển callback đăng nhập qua một ứng dụng chưa xác minh.

## Ví dụ kiểm tra liên kết trước khi phát hành

Một tổ chức phát hành ứng dụng `com.example.employee` trên Android và `com.example.employee` trên iOS. Cả hai dùng callback:

```text
https://login.example.com/mobile/callback
```

Nhóm phát hành thực hiện:

1. Đăng ký redirect URI chính xác này với authorization server cho mobile client.
2. Công bố `assetlinks.json` trên `login.example.com` với package name và fingerprint của Android app signing certificate production.
3. Khai báo intent filter HTTPS cho đúng host và `/mobile/callback` hoặc path prefix phù hợp.
4. Công bố AASA trên cùng host với application identifier chính xác và component `/mobile/callback`.
5. Thêm `applinks:login.example.com` vào Associated Domains entitlement của bản iOS ký phát hành.
6. Kiểm tra cả hai endpoint qua HTTPS từ mạng bên ngoài, xác nhận JSON và response không bị redirect/authentication.
7. Cài bản release lên thiết bị thật, kiểm tra trạng thái xác minh và thử mở callback URL.
8. Chạy Authorization Code Flow với PKCE; xác nhận ứng dụng kiểm tra state, đổi code bằng verifier và xác minh ID token.
9. Thử URL sai host/path và callback có state không hợp lệ; ứng dụng phải từ chối xử lý giao dịch.

Việc kiểm tra phải bao gồm cả máy chủ, cấu hình ứng dụng và hành vi trên thiết bị. Chỉ nhìn thấy file association trên web chưa đủ để kết luận luồng mobile OAuth an toàn.

## Những lỗi bảo mật thường gặp

| Lỗi | Rủi ro | Cách thiết kế đúng |
|---|---|---|
| Coi domain association là xác thực người dùng | Một liên kết đã xác minh không chứng minh người đang mở link là chủ tài khoản. | Vẫn chạy OIDC authentication và xác minh ID token. |
| Coi domain association thay cho redirect URI registration | Authorization server có thể chuyển code đến URI không được client cho phép nếu cấu hình sai. | Đăng ký exact redirect URI tại authorization server. |
| Không dùng PKCE vì đã có HTTPS App Link | Authorization code vẫn có thể bị lộ qua các đường khác. | Dùng Authorization Code Flow với PKCE cho native app. |
| Bỏ kiểm tra `state` vì OS đã xác minh app | Callback giả hoặc callback từ giao dịch khác vẫn có thể bị chấp nhận. | Kiểm tra state theo transaction và dùng một lần. |
| Dùng custom scheme không kiểm soát | Ứng dụng khác có thể đăng ký scheme và chặn callback. | Ưu tiên claimed HTTPS App Links/Universal Links. |
| Đưa debug certificate vào production association | Bản debug có thể được website production cho phép xử lý link. | Tách môi trường và chỉ công bố certificate phát hành cần thiết. |
| Khai báo mọi path/host không cần thiết | Ứng dụng có thể nhận URL ngoài phạm vi dự kiến. | Giới hạn host/path theo chức năng. |
| Tin mọi URL app nhận được | Deep link độc hại có thể kích hoạt route hoặc redirect không an toàn. | Kiểm tra scheme, host, path, tham số và trạng thái giao dịch. |
| Cho phép redirect tùy ý sau callback | Có thể tạo open redirect hoặc phishing. | Chỉ khôi phục route nội bộ đã được kiểm tra trước flow. |
| Để tệp association bị cache sai | Thiết bị có thể dùng quan hệ cũ hoặc xác minh không nhất quán. | Kiểm soát CDN/cache và kiểm tra sau mỗi lần thay đổi. |

## Checklist kiểm tra liên kết ứng dụng với tên miền

- Tên miền callback có thuộc quyền kiểm soát của tổ chức không?
- Endpoint association có được phục vụ qua HTTPS với chứng thư hợp lệ không?
- `assetlinks.json` có đúng package name và SHA-256 fingerprint của certificate ký bản phát hành không?
- AASA có đúng application identifier prefix, bundle ID và components/paths không?
- Android manifest có khai báo đúng host/path và `android:autoVerify` không?
- iOS build có Associated Domains entitlement cho từng host cần dùng không?
- Mỗi subdomain có association phù hợp riêng không?
- Tệp association có HTTP 200, JSON hợp lệ, không yêu cầu đăng nhập và không redirect không?
- CDN/WAF có phục vụ cùng nội dung chính xác ở các vùng không?
- Bản debug, staging và production có signing identity/host được tách rõ không?
- Trạng thái xác minh đã được kiểm tra trên thiết bị thật và bản release chưa?
- OAuth redirect URI có được đăng ký chính xác tại authorization server không?
- Native app có dùng external user-agent, Authorization Code Flow và PKCE không?
- Callback có kiểm tra host/path, `state`, PKCE và OIDC `nonce` khi phù hợp không?
- Token, code, verifier và secret có bị loại khỏi log/URL/telemetry không?

## Tự kiểm tra

1. Domain association giải quyết vấn đề gì khi ứng dụng mở URL HTTPS?
2. Android App Links sử dụng tệp nào, ở host path nào và cần những thông tin ứng dụng nào?
3. Vì sao fingerprint trong `assetlinks.json` phải khớp chứng thư ký bản phát hành thay vì chỉ upload certificate?
4. iOS Universal Links sử dụng AASA và Associated Domains entitlement như thế nào?
5. Vì sao phải xác minh từng subdomain được sử dụng?
6. Domain association khác OAuth redirect URI registration ở điểm nào?
7. Vì sao native app vẫn cần `state` và PKCE sau khi callback đã được chuyển đến đúng ứng dụng?
8. Những kiểm tra nào cần thực hiện khi URL mở trong browser thay vì app?
9. Vì sao không nên dùng custom URI scheme làm lựa chọn đầu tiên nếu có thể dùng claimed HTTPS link?
10. Tệp association có được phép chứa client secret hoặc token không? Vì sao?

Domain association tạo mối liên hệ có thể kiểm tra giữa tên miền và ứng dụng di động. Hãy xác minh đúng host, tệp association và signing identity trên từng nền tảng; giới hạn đường dẫn mà ứng dụng nhận; đồng thời giữ nguyên các lớp bảo vệ OAuth/OIDC như exact redirect URI, `state`, PKCE và xác minh ID token. Chỉ khi cả cấu hình website, ứng dụng, hệ điều hành và giao dịch authorization đều hợp lệ thì callback mobile mới được xử lý như một phần của phiên đăng nhập tin cậy.
