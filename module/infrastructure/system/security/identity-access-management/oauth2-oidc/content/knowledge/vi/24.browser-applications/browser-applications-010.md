# Không nhúng secret hoặc token vào mã frontend

Mã JavaScript, HTML, CSS và các tài nguyên được tải xuống trình duyệt đều nằm trong môi trường mà người dùng có thể quan sát, sao chép và phân tích. Vì vậy, browser application là **public client**: không thể giữ bí mật một `client_secret`, private key hoặc credential được đóng gói trong frontend. Biến môi trường dùng lúc build, file cấu hình, source map và bundle minify cũng không tạo ra ranh giới bảo mật; nếu giá trị được gửi đến trình duyệt, người dùng có thể trích xuất nó.

Trong OAuth 2.0 và OpenID Connect, frontend có thể cần nhận access token trong một số kiến trúc SPA, nhưng token đó phải được xem là credential có thể bị lộ nếu JavaScript bị xâm nhập. Không nhúng sẵn access token, refresh token, ID token hoặc secret vào source/bundle. Ưu tiên Backend-for-Frontend (BFF) để giữ token phía server; nếu SPA trực tiếp làm OAuth client, dùng Authorization Code + PKCE, giảm thời gian và phạm vi tồn tại của token, hạn chế lưu trữ bền vững và bảo vệ ứng dụng trước XSS.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Vì sao frontend không thể giữ secret?

Khi người dùng mở một ứng dụng trình duyệt, browser phải tải mã và dữ liệu cần thiết để thực thi ứng dụng. Người dùng có thể:

- Xem HTML, JavaScript, CSS, JSON và các request trong Developer Tools.
- Tải bundle về máy rồi tìm kiếm chuỗi credential.
- Đọc source map nếu được công khai hoặc vô tình phát hành.
- Quan sát biến runtime, network request, browser storage và memory của trang.
- Cài extension có quyền đọc hoặc thay đổi nội dung trang.
- Phân tích file cấu hình được phục vụ cùng frontend hoặc được nhúng vào bundle.

Minify, obfuscation, mã hóa chuỗi trong JavaScript hoặc đặt tên biến khó hiểu chỉ làm việc phân tích bất tiện hơn; chúng không tạo bí mật. Nếu frontend có đủ thông tin để giải mã một secret thì người dùng cũng có thể lấy được thông tin đó.

### Build-time environment variable không phải secret store

Nhiều công cụ build thay thế biến môi trường ngay trong bundle. Ví dụ:

```javascript
const clientSecret = "${PUBLIC_CLIENT_SECRET}";
```

Hoặc cấu hình:

```text
VITE_CLIENT_SECRET=super-secret-value
REACT_APP_API_TOKEN=long-lived-token-value
NEXT_PUBLIC_PRIVATE_KEY=...
```

Các biến có tiền tố public hoặc được tham chiếu trong mã frontend có thể được chèn vào output build. Dù tên biến không xuất hiện nguyên vẹn, giá trị vẫn có thể nằm trong JavaScript được phát hành. Quy tắc an toàn: mọi giá trị được gửi tới browser phải được xem là công khai.

## 2. Phân biệt public client và confidential client

OAuth phân biệt client dựa trên khả năng giữ credential bí mật:

| Loại client | Có thể giữ secret an toàn? | Ví dụ | Phương thức phù hợp |
|---|---|---|---|
| Public client | Không thể bảo đảm | SPA chạy trực tiếp trong browser, ứng dụng native phân phối cho người dùng, CLI không có môi trường bảo mật riêng | Authorization Code + PKCE; không dùng client secret tĩnh. |
| Confidential client | Có thể giữ credential trong môi trường server được kiểm soát | Backend web, BFF, service-to-service | Client authentication như private key JWT, mTLS hoặc secret được bảo vệ theo policy. |

Một SPA không trở thành confidential client chỉ vì source code được minify hoặc vì client secret được lấy từ CI/CD. Khi bundle đến browser, mọi người dùng có thể trích xuất giá trị. `client_id` thường là định danh công khai của client và không cần được giữ bí mật; `client_secret`, private key và credential xác thực client mới là dữ liệu phải bảo vệ.

Không nhúng private key để ký `private_key_jwt` vào frontend. Kẻ tấn công có thể lấy khóa từ bundle hoặc runtime rồi mạo danh client. Nếu cần phương thức xác thực confidential client, hãy thực hiện ở backend/BFF hoặc workload có kho khóa phù hợp.

## 3. Không nhúng token tĩnh vào source hoặc bundle

Không đặt các giá trị sau trong mã nguồn, HTML, JavaScript bundle, file cấu hình public, test fixture hoặc artifact phát hành:

- Access token có sẵn, kể cả token “chỉ dùng thử” nhưng còn hiệu lực ở môi trường thật.
- Refresh token hoặc token family được cấp cho tài khoản dùng chung.
- ID token của người dùng hoặc tài khoản dịch vụ.
- Client secret, client assertion, private key hoặc mật khẩu.
- API key có quyền truy cập dữ liệu thật hoặc có thể gọi API tính phí.
- Cookie phiên, session ID hoặc bearer credential.

Ví dụ không an toàn:

```javascript
// Không làm như sau: mọi người tải bundle đều có thể lấy token.
const accessToken = "eyJhbGciOi...production-token...";
const refreshToken = "0.Abc123...long-lived-refresh-token...";

fetch("https://api.example.test/v1/profile", {
  headers: { Authorization: `Bearer ${accessToken}` }
});
```

Ngay cả khi token có thời hạn ngắn, nhúng tĩnh vẫn tạo rủi ro: token có thể được dùng bởi bất kỳ ai tải bundle trong thời gian còn hiệu lực, và artifact có thể được cache hoặc lưu trong CDN, registry, source control hay backup lâu hơn dự kiến.

### Public identifier không đồng nghĩa secret

Frontend có thể cần `client_id`, issuer URL, authorization endpoint, token endpoint, redirect URI hoặc tên scope. Đây thường là metadata công khai để khởi tạo giao dịch OAuth/OIDC. Tuy vậy, phải bảo đảm endpoint và issuer được cấu hình tin cậy; không lấy chúng từ input không tin cậy để gửi credential đến domain do kẻ tấn công kiểm soát.

## 4. Kiến trúc ưu tiên: Backend-for-Frontend (BFF)

BFF đặt một backend chuyên phục vụ frontend giữa browser và Authorization Server/API. Backend là confidential client và giữ access token/refresh token ở phía server. Trình duyệt chỉ nhận cookie phiên ứng dụng, không nhận refresh token.

Luồng khái quát:

1. Browser truy cập BFF và nhận cookie phiên có `Secure`, `HttpOnly` và `SameSite` phù hợp.
2. Khi cần đăng nhập, BFF khởi tạo Authorization Code Flow, lưu `state`, PKCE verifier và dữ liệu giao dịch ở server.
3. Browser được chuyển hướng đến Authorization Server; người dùng đăng nhập và consent.
4. Authorization Server chuyển browser về callback của BFF với authorization code.
5. BFF đổi code tại token endpoint, xác thực client theo phương thức đã đăng ký và xác minh kết quả OIDC nếu có.
6. BFF lưu token phía server trong session/token store được bảo vệ.
7. Browser gọi BFF bằng cookie phiên; BFF gọi API downstream bằng access token phù hợp.
8. Refresh token chỉ được BFF gửi đến token endpoint; API nghiệp vụ chỉ nhận access token.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Resource Server
    U->>B: Mở ứng dụng
    B->>F: Request + session cookie
    F-->>B: Redirect đến authorization endpoint
    B->>AS: Authorization Code request
    AS-->>B: Redirect callback với code/state
    B->>F: Callback
    F->>AS: Đổi code + PKCE verifier + client authentication
    AS-->>F: Access token + refresh token (+ ID token nếu OIDC)
    F->>F: Lưu token ở server-side store
    F-->>B: Session cookie HttpOnly/Secure
    B->>F: API request qua BFF + session cookie
    F->>API: Request + access token
    API-->>F: API response
    F-->>B: Response dữ liệu cần thiết
```

Ưu điểm của BFF:

- Refresh token và client credential không đi vào browser.
- Backend kiểm soát refresh, rotation, revocation và token storage.
- Browser không phải tự quản lý access token cho từng API.
- Có thể áp dụng allowlist API, lọc response và kiểm tra quyền ở server.

BFF không loại bỏ mọi rủi ro. XSS vẫn có thể thực hiện hành động trong phiên browser nếu trang bị xâm nhập, dù JavaScript không đọc được cookie `HttpOnly`. BFF cũng cần chống CSRF, session fixation, open redirect, SSRF và kiểm soát quyền trên từng request.

## 5. Cookie phiên của BFF phải được cấu hình an toàn

Với BFF, browser thường chỉ giữ session cookie ngẫu nhiên. Cookie nên có:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: JavaScript không đọc được giá trị cookie.
- `SameSite=Lax` hoặc `Strict` nếu luồng điều hướng cho phép; `None` chỉ khi thật sự cần cross-site và phải đi cùng `Secure`.
- `Path` và `Domain` giới hạn ở phạm vi cần thiết; ưu tiên host-only cookie.
- Thời hạn phù hợp với phiên ứng dụng và policy logout.

Ví dụ:

```http
Set-Cookie: __Host-app_session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Prefix `__Host-` có các yêu cầu cookie tương ứng như `Secure`, `Path=/` và không có `Domain`. Server cần đổi session ID sau khi đăng nhập hoặc nâng quyền để chống session fixation. Session ID phải ngẫu nhiên, đủ entropy và không chứa token hoặc dữ liệu người dùng có thể giải mã.

`HttpOnly` ngăn JavaScript đọc cookie nhưng không tự ngăn CSRF. Với cookie tự động được browser gửi, BFF cần CSRF token, kiểm tra `Origin`/`Referer` theo policy, SameSite phù hợp và các biện pháp bổ sung cho thao tác thay đổi trạng thái.

## 6. Nếu SPA trực tiếp là OAuth public client

Một số kiến trúc SPA gọi trực tiếp Authorization Server và Resource Server mà không có BFF. Khi đó browser là public client. SPA không dùng client secret; nên dùng Authorization Code Flow + PKCE với `S256`.

Luồng cơ bản:

1. SPA tạo `code_verifier` ngẫu nhiên bằng CSPRNG và giữ trong runtime cho giao dịch hiện tại.
2. SPA tính `code_challenge` theo `S256` và chuyển browser đến authorization endpoint.
3. Authorization Server xác thực người dùng và chuyển về redirect URI với authorization code.
4. SPA xác minh `state`, lấy `code_verifier` tương ứng và đổi code tại token endpoint.
5. SPA nhận access token; nếu OIDC được yêu cầu, nhận và xác minh ID token theo thư viện/profile phù hợp.
6. SPA gửi access token đến API có audience tương ứng.

```mermaid
sequenceDiagram
    participant SPA as SPA trong Browser
    participant AS as Authorization Server
    participant API as Resource Server
    SPA->>SPA: Tạo code_verifier và code_challenge S256
    SPA->>AS: Authorization request + code_challenge + state + nonce
    AS-->>SPA: Callback với authorization code
    SPA->>SPA: Xác minh state
    SPA->>AS: Token request + code_verifier
    AS->>AS: So khớp PKCE challenge
    AS-->>SPA: Access token (+ ID token nếu OIDC)
    SPA->>API: API request + access token
    API-->>SPA: API response
```

PKCE bảo vệ authorization code khỏi bị đổi bởi bên không có verifier. PKCE không mã hóa access token, không bảo vệ token khỏi XSS và không biến SPA thành confidential client. Nếu script độc hại chạy trong origin của SPA, nó có thể quan sát dữ liệu trong runtime hoặc thay mặt người dùng gọi API.

## 7. Quản lý access token trong SPA

Nếu SPA trực tiếp giữ access token, phải coi token có thể bị đọc bởi JavaScript đang chạy trong origin. Không có browser storage nào biến token thành bí mật trước XSS.

Thực hành giảm rủi ro:

- Giữ access token trong memory của ứng dụng khi có thể, thay vì lưu lâu dài vào `localStorage`.
- Tránh `localStorage`, `sessionStorage`, IndexedDB hoặc Cache Storage cho refresh token và credential dài hạn; các vùng này có thể bị JavaScript cùng origin đọc.
- Giữ thời hạn access token ngắn phù hợp với UX và policy; không dùng token có quyền rộng hơn cần thiết.
- Không đưa token vào URL, query string, fragment, browser history, DOM, data attribute hoặc analytics event.
- Chỉ gửi access token đến API có audience/resource phù hợp qua HTTPS.
- Không ghi token vào console, error message, crash report, telemetry hoặc source map.
- Xóa token khỏi state khi logout, đổi tài khoản hoặc phiên hết hạn; lưu ý xóa phía client không thay thế revocation phía Authorization Server.
- Tránh chia sẻ token qua `postMessage`; nếu bắt buộc, kiểm tra chính xác `origin`, `source` và schema message, không dùng wildcard `*` cho dữ liệu nhạy cảm.

Giữ token trong memory giảm khả năng token tồn tại sau khi đóng tab hoặc reload, nhưng không chống được script độc hại đang chạy trong phiên. XSS có thể đọc memory, chặn hàm fetch hoặc gửi request API thay người dùng. Cần kết hợp với phòng chống XSS và cân nhắc BFF nếu dữ liệu/quyền có độ nhạy cảm cao.

## 8. Refresh token trong browser: cần đánh giá rất thận trọng

Refresh token có thể cấp access token mới và thường có thời hạn/rotation riêng. Đưa refresh token vào browser làm tăng tác động nếu XSS hoặc extension độc hại lấy được credential.

Ưu tiên BFF để refresh token chỉ tồn tại ở server. Nếu SPA phải dùng refresh token trực tiếp, chỉ triển khai khi Authorization Server hỗ trợ public client theo policy hiện hành và có các biện pháp như:

- Refresh token rotation, hoặc sender-constrained token nếu browser/client profile hỗ trợ phù hợp.
- Phát hiện reuse token cũ và thu hồi token family theo policy.
- Absolute lifetime và inactivity lifetime hữu hạn.
- Scope tối thiểu và audience giới hạn.
- Lưu trữ tối thiểu, không đưa token vào localStorage nếu có lựa chọn an toàn hơn.
- Kiểm soát refresh đồng thời giữa tab và xử lý crash/timeout đúng provider contract.
- Thu hồi grant khi logout/disconnect và có quy trình xử lý token bị lộ.

Rotation không làm browser chống XSS. Script độc hại có thể lấy token mới hoặc dùng token trong lúc phiên còn hoạt động. Không tự giả định mọi Authorization Server cho phép SPA nhận refresh token; phải kiểm tra tài liệu, metadata và policy của provider.

## 9. Không dùng ID token làm access token

OIDC ID token mô tả kết quả xác thực dành cho client, có audience thường là `client_id`. Access token dành cho Resource Server và có audience/resource phù hợp với API. Hai token không thay thế cho nhau.

- Không gửi ID token đến API để truy cập dữ liệu.
- Không dùng access token như bằng chứng đăng nhập UI nếu không có profile phù hợp.
- Không nhúng ID token tĩnh trong bundle hoặc fixture.
- Không đặt ID token trong URL hoặc analytics.
- Xác minh ID token theo OIDC trước khi dùng claim danh tính.

Nếu SPA nhận ID token trong runtime, token vẫn có thể bị đọc bởi JavaScript cùng origin. Không nên coi ID token là bí mật có thể cất trong frontend. BFF có thể xác minh ID token phía server và chỉ tạo session cookie cho browser.

## 10. Vì sao các cách “giấu secret” không hiệu quả?

| Cách làm | Vì sao không bảo vệ được |
|---|---|
| Minify hoặc obfuscate bundle | Người dùng vẫn tải được bundle và có thể tìm chuỗi hoặc quan sát runtime. |
| Mã hóa secret rồi giải mã trong JavaScript | Khóa giải mã hoặc dữ liệu đủ để giải mã cũng nằm trong browser. |
| Đặt secret trong `.env` trước build | Giá trị được bundle tham chiếu có thể xuất hiện trong artifact. |
| Đặt secret trong file JSON public | Browser tải file nên người dùng đọc được. |
| Chỉ ẩn nút trong UI | Người dùng có thể gọi API trực tiếp bằng request tùy chỉnh. |
| Dùng CORS để giấu API credential | CORS kiểm soát browser đọc response giữa origin; nó không biến secret trong bundle thành bí mật và không thay authorization ở API. |
| Dùng `Referer` hoặc User-Agent làm xác thực client | Các header này có thể giả mạo và không chứng minh client identity. |
| Đặt token trong JavaScript closure | XSS vẫn có thể gọi hàm hoặc đọc dữ liệu qua runtime tùy cách ứng dụng triển khai. |
| Dùng localStorage vì có cùng origin | JavaScript bị XSS cùng origin có thể đọc localStorage. |
| Đưa token vào URL fragment | Fragment có thể xuất hiện trong browser state, script và lịch sử; không phải kho bí mật. |

## 11. XSS là rủi ro trọng yếu khi token ở frontend

Cross-Site Scripting (XSS) cho phép script không tin cậy chạy trong origin của ứng dụng. Khi đó, script có thể:

- Đọc token trong localStorage/sessionStorage/IndexedDB.
- Đọc biến hoặc dữ liệu token trong runtime nếu tìm được đường truy cập.
- Gọi API bằng quyền của người dùng và đọc response mà ứng dụng được phép đọc.
- Thay đổi nội dung trang để lừa người dùng consent hoặc xác nhận giao dịch.
- Gửi dữ liệu ra ngoài qua network request.

Các biện pháp giảm XSS:

1. Tránh chèn HTML không tin cậy; dùng text rendering an toàn và encode theo context.
2. Sanitize HTML khi thật sự cần hiển thị nội dung do người dùng cung cấp.
3. Dùng Content Security Policy nghiêm ngặt, ưu tiên nonce/hash và hạn chế `unsafe-inline`/`unsafe-eval`.
4. Cân nhắc Trusted Types ở browser hỗ trợ để giảm DOM XSS.
5. Kiểm soát dependency, lockfile, package provenance và quy trình cập nhật thư viện.
6. Dùng Subresource Integrity khi phù hợp với tài nguyên bên ngoài cố định.
7. Tránh script bên thứ ba không cần thiết trên trang đăng nhập/callback.
8. Không cho phép script tùy ý từ CMS/tag manager trong vùng có quyền truy cập token.
9. Kiểm thử XSS theo DOM, reflected và stored paths.

CSP và Trusted Types là defense-in-depth, không phải bảo đảm ứng dụng không thể bị XSS. Nếu frontend có quyền truy cập token, mọi script cùng origin cần được xem là một phần của trusted computing base.

## 12. Kiểm soát dependency, source map và pipeline phát hành

Secret có thể lọt vào artifact ngoài ý muốn qua build pipeline:

- Biến môi trường production được đưa vào bundle.
- File `.env.production`, JSON config hoặc test fixture bị đóng gói.
- Source map công khai chứa source hoặc chuỗi credential.
- Log build hoặc artifact registry giữ giá trị nhạy cảm.
- CI cache hoặc static hosting giữ bản build cũ có token đã bị lộ.
- Package dependency độc hại đọc runtime state hoặc network request.

Biện pháp:

- Tách biến public và secret ở cấp pipeline; chỉ secret phía server mới được lấy từ secret manager.
- Không truyền secret server vào bước build frontend nếu không cần thiết.
- Quét secret trong repository, artifact và source map trước khi phát hành.
- Kiểm soát quyền truy cập source map; chỉ upload vào error monitoring có kiểm soát, không phục vụ công khai nếu không cần.
- Pin và rà soát dependency, giảm script bên thứ ba và giới hạn quyền tag manager.
- Nếu secret đã xuất hiện trong artifact, rotate/revoke credential tại nguồn; xóa artifact cũ không làm credential đã lộ trở nên an toàn.
- Kiểm tra CDN/cache để loại bỏ artifact chứa credential bị lộ theo quy trình incident response.

## 13. API vẫn phải xác minh quyền độc lập

Không nhúng secret vào frontend không có nghĩa API có thể tin mọi request từ browser. `client_id`, origin hoặc CORS không chứng minh người dùng được quyền truy cập dữ liệu.

Resource Server cần:

1. Chỉ chấp nhận access token được phát hành cho đúng issuer và audience/resource.
2. Xác minh chữ ký hoặc introspection, thời hạn, loại token và claim bắt buộc.
3. Kiểm tra scope/delegated permission hoặc app permission theo token profile.
4. Xác định subject/workload và tenant từ dữ liệu đã xác minh.
5. Kiểm tra quyền trên từng object và action, không dựa vào việc UI ẩn nút.
6. Áp dụng rate limit, abuse detection và audit logging phù hợp.

Không đưa API key có quyền cao vào browser để “xác thực ứng dụng”. Nếu API cần một credential bí mật để gọi dịch vụ khác, credential phải được giữ ở backend và backend thực hiện lời gọi thay mặt frontend theo policy.

## 14. CORS không phải cơ chế giữ bí mật

Cross-Origin Resource Sharing (CORS) quyết định browser có cho JavaScript ở origin này đọc response từ origin khác hay không. CORS không:

- Giấu source code hoặc bundle khỏi người dùng.
- Ngăn người dùng gọi API bằng curl, Postman hoặc chương trình riêng.
- Làm client secret trong frontend trở thành bí mật.
- Thay thế xác minh access token hoặc kiểm tra object-level authorization.
- Ngăn mọi request cross-site được gửi; một số request vẫn có thể được gửi nhưng response không được đọc.

API vẫn phải xác thực và phân quyền độc lập. Cấu hình CORS cần giới hạn origin, method và header phù hợp, không phản chiếu origin tùy ý kèm credentials. Với cookie-based BFF, phải kết hợp CORS/Origin policy với CSRF protection và cookie attributes.

## 15. Không để token đi qua URL, referrer hoặc analytics

Không đặt access token, refresh token hoặc ID token trong query string hay fragment. URL có thể bị ghi trong:

- Browser history và bookmark.
- Referer header khi trang tải tài nguyên hoặc điều hướng.
- CDN, reverse proxy, web server access log.
- Analytics, tag manager, session replay và error reporting.
- Screenshot, copy/paste hoặc support ticket.

Token nên được truyền trong header Authorization khi gọi API qua HTTPS. Với callback OAuth, dùng Authorization Code Flow và làm sạch URL sau khi xử lý; không tải script analytics hoặc tài nguyên bên thứ ba trước khi callback được xử lý. Đặt Referrer Policy phù hợp như `no-referrer` trên trang nhạy cảm và lọc query string ở mọi lớp logging.

## 16. Logout, token cleanup và revocation

Khi người dùng logout:

- BFF hủy session server-side, xóa cookie phiên và thu hồi refresh token/grant theo khả năng provider.
- SPA xóa token khỏi memory và mọi storage mà ứng dụng đã dùng; nếu có refresh token, gọi revocation endpoint theo provider policy.
- Xóa dữ liệu người dùng khỏi state/cache phía client khi chuyển tài khoản.
- Không ghi token vào log khi thực hiện revocation.
- Không giả định xóa token ở browser sẽ thu hồi token phía Authorization Server.

Nếu access token là JWT tự chứa, nó có thể còn hiệu lực đến `exp` dù refresh token đã bị thu hồi, trừ khi Resource Server có cơ chế kiểm tra trạng thái hoặc denylist. Vì vậy, token lifetime, session lifetime và revocation semantics cần được thiết kế cùng nhau.

## 17. Kiểm tra repository và artifact trước khi phát hành

Checklist rà soát:

- [ ] Không có `client_secret`, private key, client assertion hoặc mật khẩu trong frontend source.
- [ ] Không có access token, refresh token, ID token hoặc session cookie tĩnh trong bundle.
- [ ] Không có secret trong `.env`/config được public hoặc được build vào artifact.
- [ ] `client_id` được xem là identifier công khai, không bị nhầm với secret.
- [ ] Source map, build log và artifact registry không làm lộ credential.
- [ ] Không có token trong URL, query, fragment, HTML attribute, analytics hoặc console log.
- [ ] SPA dùng Authorization Code + PKCE; không dùng implicit flow cho ứng dụng mới.
- [ ] Nếu dùng BFF, refresh token và client credential chỉ tồn tại phía server.
- [ ] Nếu SPA giữ access token runtime, thời hạn và scope được giới hạn; không lưu token dài hạn nếu có lựa chọn tốt hơn.
- [ ] Nếu browser nhận refresh token, provider hỗ trợ public client theo policy và có rotation/sender constraint phù hợp.
- [ ] Cookie BFF có Secure, HttpOnly, SameSite phù hợp; có CSRF protection và session rotation.
- [ ] API xác minh access token, audience, scope và object authorization độc lập.
- [ ] Có CSP, kiểm soát dependency và kiểm thử XSS.
- [ ] Có quy trình rotate/revoke credential nếu phát hiện secret hoặc token trong artifact.

## 18. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Tìm kiếm `client_secret` trong frontend bundle | Không tìm thấy secret dùng thật. |
| Kiểm tra source map và file config public | Không có private key, secret hoặc token. |
| Đọc biến môi trường public trong browser | Chỉ có metadata công khai như client ID/issuer; không có credential bí mật. |
| Người dùng tải bundle và phân tích | Không thể trích xuất client secret hoặc token tĩnh. |
| SPA thực hiện Authorization Code + PKCE | Không cần client secret; code được đổi bằng verifier đúng. |
| Thử dùng code bị đánh cắp không có verifier | Token endpoint từ chối theo PKCE. |
| XSS thử đọc localStorage | Không có refresh token/credential dài hạn trong đó nếu kiến trúc đã chọn BFF hoặc memory strategy. |
| XSS thử gọi API trong phiên SPA | Rủi ro được nhận diện; API vẫn giới hạn quyền và có thể phát hiện hành vi bất thường. |
| Browser gửi cookie BFF cross-site | CSRF/Origin/SameSite policy ngăn request thay đổi trạng thái không hợp lệ. |
| Request API thiếu hoặc sai access token | API từ chối; không có secret frontend dùng thay thế. |
| Request dùng ID token làm bearer access token | API từ chối sai token profile/audience. |
| Token xuất hiện trong URL hoặc analytics | Kiểm thử thất bại; telemetry phải được lọc. |
| Logout BFF | Server-side session bị hủy, cookie hết hiệu lực và refresh grant được xử lý theo policy. |
| Credential bị phát hiện trong artifact cũ | Credential được rotate/revoke; artifact cũ bị loại khỏi phân phối và cache theo quy trình. |

## 19. Những lỗi triển khai thường gặp

- **Đặt client secret trong biến môi trường frontend:** build tool có thể chèn giá trị vào bundle.
- **Minify để giấu secret:** người dùng vẫn có thể tải và phân tích mã.
- **Nhúng access token tĩnh:** mọi người tải ứng dụng có thể dùng token trong thời hạn hiệu lực.
- **Lưu refresh token trong localStorage:** XSS có thể đọc và lấy credential dài hạn.
- **Cho rằng PKCE chống XSS:** PKCE bảo vệ authorization code exchange, không bảo vệ token sau khi vào browser runtime.
- **Cho rằng HttpOnly ngăn mọi hành động XSS:** script độc hại vẫn có thể gửi request trong phiên dù không đọc cookie.
- **Dùng CORS làm authorization:** client khác vẫn có thể gọi API ngoài browser; API phải tự xác minh token/quyền.
- **Dùng ID token gọi API:** sai audience và sai mục đích token.
- **Gửi token qua URL:** tăng nguy cơ rò rỉ qua history, referrer, log và analytics.
- **Dùng chung client credential cho nhiều frontend:** credential bị lộ sẽ ảnh hưởng toàn bộ ứng dụng và khó thu hồi riêng.
- **Không rotate credential đã lộ:** xóa khỏi source không vô hiệu hóa bản sao đã phát hành.

## 20. Ghi nhớ

Frontend chạy trong browser là public client và không thể giữ `client_secret`, private key hoặc token tĩnh. Mọi giá trị được gửi xuống browser, kể cả biến môi trường build-time, bundle minify, source map và file config public, đều có thể bị trích xuất. Ưu tiên BFF để giữ access token, refresh token và client credential phía server; browser chỉ giữ session cookie `Secure`, `HttpOnly`, `SameSite` phù hợp cùng CSRF protection. Nếu SPA trực tiếp thực hiện OAuth, dùng Authorization Code + PKCE, không dùng client secret, giữ access token runtime ở mức tối thiểu và tránh lưu credential dài hạn trong browser storage. PKCE không chống XSS; CSP, Trusted Types, dependency control và API authorization là các lớp bổ sung. Không gửi token qua URL, analytics hoặc log; API luôn xác minh access token và quyền độc lập. Khi credential bị lộ, phải rotate/revoke ở Authorization Server và kiểm tra artifact/cache đã phát hành.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 2.1 Client Types và 2.3 Client Authentication.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8252 — *OAuth 2.0 for Native Apps* (các nguyên tắc public client và external user-agent có liên quan).
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, bảo vệ public clients và refresh tokens.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- OWASP Cheat Sheet Series — Cross Site Scripting Prevention, Content Security Policy và HTML5 Security.
- W3C — Content Security Policy và Trusted Types.
