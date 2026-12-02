# Cookie, CORS, CSRF và lưu trữ token theo mô hình đe dọa

## Mục tiêu và bối cảnh

Khi tích hợp ứng dụng với Keycloak, câu hỏi “lưu token ở đâu?” thường kéo theo cookie, CORS và CSRF. Tuy nhiên, đây là các cơ chế giải quyết những phần khác nhau của bài toán. Chuyển token từ localStorage sang cookie có thể giảm khả năng JavaScript đọc trực tiếp credential, nhưng đồng thời cần xem xét việc trình duyệt tự gửi cookie trên request.

Mô hình đe dọa giúp lựa chọn kiến trúc bằng cách xác định tài sản cần bảo vệ, tác nhân có thể tấn công, đường đi của credential và hậu quả còn lại sau mỗi biện pháp.

Sau bài học, người học có thể:

- Phân biệt origin với site và nhận ra tác động của subdomain.
- Chọn cách dùng token/cookie cho SPA, web server hoặc BFF.
- Giải thích CORS kiểm soát điều gì và vì sao không thay thế xác thực hoặc phòng vệ CSRF.
- Cấu hình cookie và luồng request theo rủi ro cụ thể.
- Kiểm chứng tích hợp với Keycloak mà không mở rộng origin hoặc giảm validation để sửa lỗi trình duyệt.

Các ví dụ áp dụng chung cho ứng dụng web và API, không phụ thuộc ngôn ngữ hay framework.

## 1. Vẽ đường đi của credential trước khi chọn storage

Ví dụ hệ thống:

```text
Frontend: https://app.example.test
API: https://api.example.test
Keycloak: https://id.identity.test
```

Có hai mô hình phổ biến:

| Mô hình | Browser gửi gì khi gọi chức năng? | Ai giữ OAuth token? |
|---|---|---|
| SPA gọi API trực tiếp | Access token trong Authorization header | Runtime trình duyệt |
| Frontend gọi BFF/web server | Cookie phiên ứng dụng | Server giữ access/refresh token và gọi API |

Bên cạnh đó, Keycloak có cookie SSO của chính nó. Cookie này phục vụ phiên ở Keycloak; không nên sao chép hoặc chia sẻ rộng nó thành cookie xác thực của mọi ứng dụng.

Một bản mô hình đe dọa tối thiểu cần trả lời:

1. Nếu có XSS hoặc script bên thứ ba bị thay mã, script có thể đọc credential nào?
2. Nếu người dùng mở trang độc hại khác origin, trang đó có thể khiến browser tự gửi request nào?
3. Nếu một subdomain bị chiếm quyền, những cookie và chính sách same-site nào còn bảo vệ được ứng dụng?
4. Nếu token bị lấy khỏi browser hoặc log, kẻ tấn công có thể dùng ở đâu và trong bao lâu?
5. Nếu BFF hoặc kho phiên bị xâm nhập, phạm vi token bị ảnh hưởng là gì?
6. Ai chịu trách nhiệm refresh, thu hồi và kết thúc phiên?

Chỉ sau khi trả lời các câu hỏi này mới quyết định cần backend giữ token, browser memory hay một cơ chế lưu trữ khác theo ràng buộc thực tế.

## 2. Origin và site là hai ranh giới khác nhau

**Origin** thường được xác định bởi scheme, host và port. **Site**, trong cách xử lý same-site hiện đại, dựa trên scheme và miền đăng ký, không tách theo origin một cách hoàn toàn.

| Cặp URL | Cùng origin? | Cùng site trong ví dụ? |
|---|---|---|
| `https://app.example.test/a` và `https://app.example.test/b` | Có | Có |
| `https://app.example.test` và `https://api.example.test` | Không | Có |
| `https://app.example.test` và `https://app.example.test:8443` | Không | Có |
| `https://app.example.test` và `https://id.identity.test` | Không | Không |

Hệ quả thực tế:

- Gọi từ frontend tới API khác subdomain có thể cần CORS dù hai bên cùng site.
- SameSite cookie không tự ngăn mọi request đến từ subdomain khác cùng site.
- localStorage được phân tách theo origin, không theo từng đường dẫn ứng dụng.
- Cookie không có cơ chế cô lập theo port giống origin; không nên dùng khác port làm ranh giới bảo vệ cookie giữa những ứng dụng không tin cậy nhau.

Vì vậy, `SameSite=Strict` không đồng nghĩa “chỉ script từ đúng origin được dùng phiên”. Nếu tổ chức cho người dùng hoặc bên thứ ba điều khiển một subdomain cùng miền đăng ký, hãy tính subdomain đó vào mô hình đe dọa.

## 3. Nhìn từng lựa chọn lưu trữ qua các đường tấn công

| Cách giữ credential | JavaScript cùng origin có thể đọc? | Browser tự gắn vào request? | Rủi ro cần xử lý |
|---|---|---|---|
| Biến trong memory của SPA | Có thể bị mã độc đang chạy trong ứng dụng tiếp cận hoặc lợi dụng | Không tự như cookie; ứng dụng thêm header | XSS, vòng đời trang, refresh và rò rỉ qua mã ứng dụng |
| localStorage | Có | Không tự thêm Authorization header | XSS, lưu bền, script cùng origin và máy người dùng |
| sessionStorage | Có | Không tự thêm Authorization header | XSS vẫn đọc được; phạm vi phiên/tab không phải ranh giới chống mã độc |
| Cookie không HttpOnly chứa credential | Có qua API cookie theo phạm vi | Có khi đủ điều kiện cookie/request | Kết hợp rủi ro đọc credential và CSRF |
| Cookie HttpOnly chứa mã phiên opaque, token ở server | Không đọc trực tiếp cookie bằng JavaScript | Có khi đủ điều kiện | CSRF, XSS sử dụng phiên, bảo vệ server và kho phiên |

OWASP khuyến nghị tránh lưu thông tin nhạy cảm hoặc mã phiên trong localStorage và nhấn mạnh rằng XSS có thể đọc cả localStorage lẫn sessionStorage. Xem [HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).

### 3.1. Memory giảm lưu bền, không làm XSS biến mất

Một token chỉ giữ trong memory không tồn tại trong localStorage sau khi đóng hoặc tải lại trang. Nhưng script độc hại đang chạy trong ứng dụng vẫn có thể sử dụng chức năng gọi API, chặn luồng xử lý hoặc lấy dữ liệu trả về.

Việc chuyển sang IndexedDB cũng không tự tạo một kho bí mật chống mọi JavaScript cùng origin. Lựa chọn lưu trữ cần xét toàn bộ cơ chế truy cập, không chỉ tên API lưu dữ liệu.

### 3.2. HttpOnly giảm khả năng đọc cookie, không ngăn mọi hành động trái phép

Nếu có XSS trên chính ứng dụng, mã độc có thể gọi endpoint cùng origin và browser vẫn gửi cookie phiên. Kẻ tấn công có thể thực hiện thao tác hoặc đọc dữ liệu mà không cần biết giá trị cookie.

Do đó, mô hình BFF giúp đưa OAuth token khỏi frontend, nhưng vẫn cần phòng vệ XSS, CSRF, phân quyền và kiểm soát thao tác nhạy cảm. Đổi storage không thay thế sửa lỗ hổng chèn mã.

### 3.3. Token ở server tạo trách nhiệm bảo vệ tập trung

BFF giữ refresh token của nhiều người dùng. Kho phiên, backup, quyền service và log trở thành tài sản quan trọng. Phải giới hạn truy cập, bảo vệ kết nối và dữ liệu lưu trữ, quản lý khóa/secret và có quy trình thu hồi.

Mô hình kiến trúc BFF và các giới hạn trước mã JavaScript độc hại được phân tích trong [RFC 10017](https://www.ietf.org/ietf-ftp/rfc/rfc10017.html).

## 4. Cookie cần được thiết kế theo đúng mục đích

Ví dụ cookie phiên ứng dụng:

```http
Set-Cookie: __Host-app-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Strict
```

Các thuộc tính chính:

| Thuộc tính | Tác dụng | Điều không nên suy ra |
|---|---|---|
| Secure | Giới hạn gửi cookie qua HTTPS | Không ngăn XSS hoặc CSRF theo mọi đường |
| HttpOnly | Không cho JavaScript đọc trực tiếp qua API cookie | Không ngăn browser gửi cookie khi script gọi endpoint |
| SameSite | Kiểm soát việc gửi cookie trong ngữ cảnh khác site | Không tương đương kiểm tra origin của nghiệp vụ |
| Không có Domain | Cookie host-only | Không phải lý do để bỏ kiểm tra CSRF |
| Tiền tố `__Host-` | Yêu cầu Secure, Path=/, không có Domain | Không xác thực người dùng hoặc cấp quyền tài nguyên |

`SameSite=Lax` cho phép một số điều hướng cấp cao dùng phương thức an toàn từ site khác; `Strict` hạn chế hơn và có thể ảnh hưởng luồng điều hướng. `None` cho phép ngữ cảnh cross-site và cần `Secure` trên browser hiện đại. Xem [tài liệu Set-Cookie của MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Chọn giá trị theo luồng thật, không theo thói quen:

- Cookie phiên ứng dụng nên có phạm vi hẹp nhất đáp ứng nhu cầu.
- Cookie tương quan cho callback OIDC/SAML có thể có vòng đời và yêu cầu khác cookie phiên chính.
- Callback qua top-level GET và qua form POST có thể chịu hành vi SameSite khác nhau.
- Khi dùng Strict, cần kiểm chứng giao dịch login/callback và các redirect trung gian.
- Không đổi toàn bộ cookie sang None chỉ vì một tính năng silent SSO bị browser giới hạn.

Không mở `Domain=.example.test` để “mọi ứng dụng cùng đăng nhập”. SSO nên diễn ra qua Keycloak và giao thức đã thiết kế; chia sẻ cookie ứng dụng rộng sẽ mở thêm bề mặt tin cậy giữa các subdomain.

Thời hạn cookie cũng không tự thay thế thời hạn phiên server. Phiên cần idle timeout, absolute timeout, thay mã sau xác thực và cơ chế kết thúc/thu hồi phù hợp.

## 5. CORS kiểm soát tương tác cross-origin của browser, không phải quyền API

Khi JavaScript từ `https://app.example.test` gọi `https://api.example.test`, browser áp dụng các quy tắc CORS. Server có thể trả header chỉ rõ origin, method và header được phép.

Một chính sách CORS không chứng minh request đến từ người dùng được cấp quyền. Client ngoài browser có thể tự gửi request mà không bị cơ chế CORS của trình duyệt ràng buộc; API vẫn phải xác thực và phân quyền.

Một form POST hoặc request thuộc nhóm không cần preflight có thể đã được gửi tới server dù JavaScript ở origin tấn công không đọc được response. Vì vậy, chặn đọc response không đồng nghĩa chặn tác dụng phụ nghiệp vụ. Xem [OWASP CORS Security](https://cheatsheetseries.owasp.org/cheatsheets/CORS_Security_Cheat_Sheet.html).

### 5.1. Chỉ cho phép đúng origin cần thiết

Ví dụ policy cho SPA gửi bearer access token tới API:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
```

Đây là minh họa header phản hồi, không phải cấu hình cho mọi endpoint. Server phải đối chiếu origin với danh sách cho phép trước khi phản hồi; không phản chiếu mọi giá trị Origin rồi xem như đã kiểm soát.

Không kiểm tra origin bằng chuỗi con như “có chứa example.test”. Cần khớp scheme, host và port theo cấu hình. Origin không bao gồm path của ứng dụng.

### 5.2. Với cookie cross-origin, cần kiểm soát credential rõ ràng

Nếu kiến trúc thật sự yêu cầu frontend khác origin gọi endpoint bằng cookie, fetch thường cần `credentials: 'include'`; server phải cấu hình origin cụ thể và `Access-Control-Allow-Credentials: true` theo hợp đồng.

Không kết hợp credentialed CORS với `Access-Control-Allow-Origin: *` rồi kỳ vọng browser cho đọc response. Quy tắc này được mô tả trong [MDN CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).

`Access-Control-Allow-Credentials: true` cũng không buộc browser gửi một cookie bị SameSite hoặc chính sách cookie bên thứ ba chặn. Các lớp kiểm soát phải cùng đáp ứng điều kiện.

### 5.3. Preflight là thương lượng, không phải một lượt đăng nhập

Request có Authorization header hoặc một số content type thường dẫn tới OPTIONS preflight. Tầng CORS cần xử lý OPTIONS đúng policy; không nên chuyển preflight thành redirect tới trang đăng nhập Keycloak.

Cho phép preflight không có nghĩa cho phép request nghiệp vụ. Request thật vẫn phải qua xác thực, CSRF nếu cần và phân quyền. Đừng sửa lỗi CORS bằng cách bỏ toàn bộ middleware bảo vệ API hoặc mở mọi method/header.

## 6. CSRF xuất hiện khi browser tự mang credential cho thao tác

Ví dụ một website độc hại khiến browser của người đã đăng nhập gửi POST tới API dùng cookie. Nếu server chỉ thấy cookie hợp lệ rồi thực hiện thao tác, request có thể thành công dù người dùng không chủ động yêu cầu nó.

```mermaid
sequenceDiagram
    actor User as Người dùng đã đăng nhập
    participant Evil as Trang khác do kẻ tấn công điều khiển
    participant Browser as Browser
    participant App as Ứng dụng dùng cookie
    User->>Evil: Mở trang độc hại
    Evil->>Browser: Gây gửi request tới ứng dụng
    Browser->>App: Request + cookie nếu đủ điều kiện
    Note over App: Chỉ kiểm tra cookie thì chưa xác định được ý định hợp lệ
    App-->>Browser: Có thể đã tạo tác dụng phụ dù response không đọc được
```

Một cơ chế phù hợp cho ứng dụng có session server là synchronizer CSRF token: server tạo token gắn với phiên; frontend gửi token đó theo cách framework quy định; server kiểm tra trước thao tác thay đổi trạng thái.

Các lựa chọn khác như signed double-submit cookie, custom header kết hợp policy cross-origin chặt chẽ hoặc Fetch Metadata cần được dùng đúng điều kiện. Không tự làm một cơ chế double-submit chỉ so sánh hai giá trị mà chưa xét việc cookie có thể bị ghi từ subdomain khác.

OWASP trình bày các cơ chế này và giới hạn của SameSite trong [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Các nguyên tắc ứng dụng:

- Bảo vệ mọi thao tác thay đổi trạng thái, gồm thay mật khẩu, tạo đơn, đổi email và logout cục bộ theo hợp đồng.
- Không thực hiện thay đổi dữ liệu bằng GET chỉ để “dễ gọi”.
- Kiểm tra Origin/Referer hoặc Fetch Metadata theo chính sách phù hợp, với hành vi thiếu header đã được định nghĩa.
- Xác minh content type thực tế; không coi một chuỗi JSON trong `text/plain` tự nhiên là request JSON hợp lệ.
- Không để một tham số URL tùy ý khiến frontend tự gọi thao tác nhạy cảm dù có CSRF token.

State/nonce trong OIDC bảo vệ các phần của giao dịch đăng nhập; chúng không tự trở thành CSRF token cho mọi request nghiệp vụ sau đăng nhập. PKCE cũng không thay phòng vệ CSRF của một API dùng cookie.

## 7. Hai mẫu tích hợp cần các kiểm soát khác nhau

### 7.1. SPA giữ token trong memory, gọi API bằng header

```javascript
const response = await fetch('https://api.example.test/orders', {
  method: 'GET',
  credentials: 'omit',
  headers: {
    'Authorization': `Bearer ${accessTokenForOrdersApi}`,
    'Accept': 'application/json'
  }
});
```

Ví dụ chủ ý không dùng cookie để xác thực API. Access token phải đúng audience và còn hiệu lực; API vẫn xác thực token, scope/role và quyền dữ liệu.

Nếu API chỉ chấp nhận bearer token do script chủ động gắn, trang ngoài origin thông thường không tự có token đó để gọi thay. Nhưng rủi ro XSS và đánh cắp token vẫn tồn tại, và thay đổi API sang chấp nhận cookie fallback có thể làm xuất hiện đường CSRF mới.

Tài liệu `keycloak-js` mô tả access token và refresh token được giữ trong memory và khuyến cáo không tự lưu bền các token đó. Xem [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

Cần thiết kế refresh thất bại, tải lại trang và SSO theo khả năng browser. Không thêm localStorage chỉ để tránh xử lý lại trạng thái đăng nhập mà chưa đánh giá rủi ro lưu bền credential.

### 7.2. BFF giữ token tại server, browser gửi cookie và CSRF token

```javascript
await fetch('/bff/orders', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfTokenForCurrentSession
  },
  body: JSON.stringify({ productId: 'p-101', quantity: 1 })
});
```

BFF xác thực phiên, kiểm tra CSRF và dữ liệu request, lấy access token của đúng phiên rồi gọi API được cấu hình. Frontend không được nhận refresh token qua một endpoint phụ để “tự xử lý khi cần”.

Mô hình same-origin frontend/BFF có thể giảm số luồng cần CORS, nhưng không làm mất CSRF hoặc XSS. BFF còn phải giới hạn đích proxy để không gửi token tới URL do caller tùy ý chỉ định.

Các ví dụ mã chỉ mô tả hình dạng request, chưa phải triển khai hoàn chỉnh. Không sử dụng một chuỗi giả định `csrfTokenForCurrentSession` nếu server chưa có cơ chế phát hành, ràng buộc và xác minh tương ứng.

## 8. Phân biệt cấu hình ở Keycloak, ứng dụng và API

| Nơi cấu hình | Trách nhiệm chính |
|---|---|
| Keycloak client | Redirect URI, Web Origins liên quan client, luồng OIDC và client authentication |
| Keycloak server/realm | Phiên SSO, chính sách cookie/giao thức do server quản lý, timeout |
| Web app/BFF | Cookie phiên ứng dụng, CSRF, callback correlation, kho token và session |
| API | CORS của API, xác thực access token, scope/role, phân quyền tài nguyên |
| Reverse proxy/CDN | HTTPS, host/forwarded headers, cache và không sửa sai các header bảo mật |

Thêm origin vào Keycloak không tự cấu hình CORS của API do đội ứng dụng vận hành. Tương tự, thêm URL callback vào Valid Redirect URIs không có nghĩa origin đó được phép gọi mọi API.

Top-level navigation tới trang đăng nhập không vận hành giống fetch cross-origin. Nếu một request API bị redirect sang HTML đăng nhập và browser báo CORS, cần xem lại hợp đồng API/session; không mở wildcard để cố cho fetch tải cả màn hình Keycloak.

Các tính năng silent `check-sso` hoặc Session Status iframe có thể bị giới hạn khi browser chặn cookie bên thứ ba. Hãy có hành vi fallback và kiểm chứng trên browser mục tiêu; không coi việc chia sẻ rộng cookie hay tắt bảo vệ browser là giải pháp tích hợp.

## 9. Chọn kiến trúc theo tài sản và rủi ro còn lại

| Ưu tiên/ràng buộc | Hướng xem xét | Phần vẫn phải bảo vệ |
|---|---|---|
| Giảm tiếp xúc OAuth token với JavaScript | BFF/server giữ token, browser có mã phiên opaque | CSRF, XSS sử dụng phiên, kho token và proxy |
| Ứng dụng thuần browser, không có backend phù hợp | Public client, Code + PKCE, token memory theo thư viện | XSS, refresh, CORS và API validation |
| Cần nhiều subdomain không cùng mức tin cậy | Tách origin/site và phạm vi cookie có chủ đích | Same-site request, cookie injection, CORS allowlist |
| Nghiệp vụ rất nhạy cảm | Thêm tái xác thực/phê duyệt, scope hẹp và kiểm soát tài nguyên | Không chỉ dựa vào nơi lưu token |
| Người dùng trên máy dùng chung | Hạn chế lưu bền, logout và timeout rõ ràng | Dữ liệu cache, phiên browser và quyền người dùng trên thiết bị |

Không có một dòng “cookie an toàn, localStorage không an toàn” đủ để mô tả cả hệ thống. Tuy nhiên, sự đơn giản về triển khai không phải lý do để bỏ qua khuyến cáo của thư viện về lưu token hoặc mở rộng phạm vi credential.

Một quyết định có thể ghi rõ:

```text
Tài sản: refresh token và dữ liệu đơn hàng.
Đe dọa chính: script độc hại, request từ site khác, subdomain không tin cậy.
Kiến trúc: BFF cùng origin với frontend.
Credential browser: cookie host-only HttpOnly chứa mã phiên.
CSRF: cơ chế framework gắn với phiên + kiểm tra nguồn request.
OAuth token: kho server được bảo vệ, không trả cho frontend.
Rủi ro còn lại: XSS vẫn có thể sử dụng phiên; server cần bảo vệ tập trung.
```

Đây là mẫu tài liệu thiết kế, không phải bộ thiết lập mặc định của Keycloak.

## 10. Kiểm chứng bằng browser và request thực tế

Bảng sau là tiêu chí kiểm chứng đề xuất; bài học chưa chạy kiểm thử một deployment cụ thể.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Origin được phép gọi API | CORS phản hồi đúng và API tiếp tục xác thực/phân quyền |
| Origin không được phép | Không được browser đọc response theo policy; server vẫn không thực hiện thao tác trái phép |
| Form POST từ site khác tới endpoint cookie | Bị phòng vệ CSRF chặn nếu không phải yêu cầu hợp lệ |
| Subdomain cùng site nhưng khác origin | Không tự được coi là frontend tin cậy |
| Request credentialed với origin wildcard | Không được coi là cấu hình chấp nhận cho luồng cookie |
| OPTIONS preflight | Được xử lý theo CORS policy, không tạo phiên hoặc bỏ bảo vệ request thật |
| Cookie phiên bị JavaScript đọc | HttpOnly không lộ cookie phiên trực tiếp |
| XSS giả lập trong môi trường kiểm thử | Nhận ra khả năng dùng phiên còn lại, không kết luận HttpOnly đã giải quyết XSS |
| Callback OIDC/SAML qua các kiểu redirect cần hỗ trợ | Tương quan giao dịch đúng, không giảm kiểm tra để chạy được |
| Browser chặn third-party cookies | Có hành vi giới hạn/fallback đã thiết kế |
| Logout rồi dùng mã phiên cũ | Phiên server không còn dùng được theo chính sách |
| Token sai audience hoặc ID token gửi vào API | Bị từ chối dù CORS cho phép origin |

Khi điều tra lỗi, xác định tầng đưa ra quyết định: cookie có được browser lưu/gửi không, preflight có đạt không, response có được đọc không, credential có hợp lệ không và nghiệp vụ có đủ quyền không. Thông báo CORS ở console không chứng minh server chưa nhận request; cũng không chứng minh credential đã hợp lệ.

Mô hình đe dọa hữu ích khi nó nối được mỗi lựa chọn với một đường tấn công cụ thể. Cookie xác định cách browser mang phiên, CORS giới hạn tương tác cross-origin của script, CSRF bảo vệ ý định thao tác trong luồng dùng credential tự động, còn kiến trúc lưu token quyết định credential tiếp xúc với browser và server ra sao. Các lớp đó cần phối hợp cùng xác thực và phân quyền tại API để bảo vệ dữ liệu thực tế.