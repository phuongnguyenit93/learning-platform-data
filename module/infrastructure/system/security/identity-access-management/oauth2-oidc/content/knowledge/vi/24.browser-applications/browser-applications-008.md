# Giới hạn third-party cookie và đăng nhập im lặng

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Ứng dụng trình duyệt**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Nhiều ứng dụng web từng dùng hidden iframe để gọi OpenID Provider (OP) với `prompt=none`, kiểm tra cookie SSO rồi lấy kết quả đăng nhập mà không hiển thị trang đăng nhập. Cách này phụ thuộc vào việc browser gửi cookie của OP trong ngữ cảnh iframe bên trong một website khác. Cookie đó thường là **third-party cookie**.

Các browser hiện đại có thể chặn, giới hạn hoặc phân vùng cookie bên thứ ba vì lý do quyền riêng tư. Vì vậy, iframe có thể không gửi được cookie SSO của OP dù người dùng vẫn đang đăng nhập tại OP khi mở trực tiếp trang của nhà cung cấp. Kết quả là silent authentication thất bại, thường với `login_required`, hoặc không thể xác định phiên như ứng dụng kỳ vọng.

`SameSite=None; Secure` là thuộc tính cần thiết để cookie được phép gửi trong một số ngữ cảnh cross-site, nhưng không buộc browser phải cho phép third-party cookie. Ứng dụng cần thiết kế luồng đăng nhập không phụ thuộc hoàn toàn vào cookie bên thứ ba.

Sau bài học, người học có thể:

- Giải thích vì sao silent authentication qua iframe phụ thuộc third-party cookie.
- Phân biệt cookie cross-site, `SameSite`, chặn cookie và partitioned storage.
- Nhận diện tác động đến `prompt=none`, session check và front-channel logout.
- Dùng top-level redirect với Authorization Code Flow và PKCE làm phương án tương thích rộng.
- Đánh giá Backend for Frontend (BFF), FedCM và Storage Access API theo khả năng browser.
- Xử lý lỗi silent authentication an toàn, tránh redirect loop và không hạ cấp bảo mật.

## First-party và third-party context

Cookie được gắn với domain/path và các thuộc tính bảo mật. Khi browser gửi cookie, ngữ cảnh điều hướng cũng có ý nghĩa:

- **First-party context**: người dùng đang truy cập trực tiếp website của domain sở hữu cookie. Ví dụ mở `https://identity.example` trong tab chính.
- **Third-party context**: nội dung từ một site được nhúng bên trong site khác, ví dụ `https://identity.example` chạy trong iframe của `https://app.example`.
- **Cross-site request**: request đi qua ranh giới site theo quy tắc browser. Khái niệm site không hoàn toàn giống origin; scheme và registrable domain có ảnh hưởng đến cách browser đánh giá.

Ví dụ, người dùng đăng nhập vào `identity.example`. OP lưu cookie phiên trên domain của mình. Khi người dùng mở `app.example`, ứng dụng nhúng iframe trỏ về OP để kiểm tra SSO. Trong iframe, cookie của `identity.example` được dùng trong third-party context. Browser có thể chặn hoặc phân vùng cookie đó.

Điều này khác với việc người dùng điều hướng top-level từ `app.example` sang `identity.example`: khi OP là trang đang được mở trực tiếp, cookie OP thường ở first-party context và có thể được gửi theo chính sách cookie của browser.

### Third-party cookie không đồng nghĩa với CORS

Hai cơ chế giải quyết hai vấn đề khác nhau:

| Cơ chế | Kiểm soát điều gì? | Không giải quyết điều gì? |
|---|---|---|
| Third-party cookie policy | Browser có gửi/lưu cookie trong ngữ cảnh nhúng cross-site hay không | Không quyết định JavaScript có được đọc response theo CORS hay không. |
| CORS | Browser có cho script ở origin này đọc response từ origin khác theo response header hay không | Không buộc browser gửi third-party cookie nếu privacy policy chặn cookie. |
| `SameSite` | Cookie có được gửi trong một số ngữ cảnh same-site/cross-site hay không | Không ghi đè chính sách chặn hoặc partitioning cookie của browser. |

Thêm `Access-Control-Allow-Origin` không khắc phục việc cookie bị chặn. Tương tự, thêm `SameSite=None` không tự giải quyết lỗi CORS.

## Silent authentication qua iframe hoạt động thế nào?

Trong OIDC, RP có thể gửi authorization request với `prompt=none` để OP không hiển thị giao diện. Nếu OP có thể xác định người dùng từ phiên hiện tại và các điều kiện khác đã đáp ứng, OP có thể trả kết quả mà không cần tương tác. Nếu cần đăng nhập, consent hoặc chọn tài khoản, OP phải trả lỗi thay vì hiển thị màn hình khi `prompt=none` được yêu cầu.

Một cách triển khai cũ là tải authorization request trong hidden iframe:

```mermaid
sequenceDiagram
    participant U as Browser / User
    participant RP as RP app.example
    participant OP as OP identity.example
    U->>RP: Mở ứng dụng
    RP->>U: Tạo hidden iframe
    U->>OP: iframe tải /authorize?prompt=none
    Note over U,OP: OP cần nhận cookie SSO trong third-party context
    OP->>OP: Đọc phiên OP và xử lý request
    OP-->>U: Redirect response trong iframe
    U-->>RP: Trả kết quả qua callback/postMessage
    RP->>RP: Kiểm tra state, issuer và kết quả OIDC
```

Nếu browser chặn cookie của OP trong iframe, OP có thể không nhận diện được phiên đang tồn tại. Request `prompt=none` có thể trả `login_required`, dù người dùng đã đăng nhập OP khi mở trực tiếp. Một số browser còn partition storage theo top-level site; iframe của OP trong hai RP khác nhau có thể nhìn thấy hai vùng cookie/storage khác nhau.

### Những tính năng khác cũng có thể bị ảnh hưởng

Third-party cookie và iframe storage có thể được dùng bởi:

- Silent authentication hoặc silent token renewal.
- OIDC session management, ví dụ session status iframe.
- Front-channel logout khi OP cần tải trang/iframe của RP.
- Widget đăng nhập, nội dung nhúng hoặc trang consent được hiển thị trong iframe.

Vì thế, việc kiểm tra một lần đăng nhập thành công không đủ để kết luận session check hoặc logout liên ứng dụng sẽ hoạt động trong mọi browser.

## `SameSite` giúp gì và không giúp gì?

Cookie có thuộc tính `SameSite` để điều khiển khi nào browser gửi cookie theo ngữ cảnh site:

| Giá trị | Hành vi khái quát | Ví dụ sử dụng |
|---|---|---|
| `Strict` | Hạn chế gửi cookie trong các điều hướng cross-site | Phiên nhạy cảm khi có thể chấp nhận việc điều hướng ngoài site không mang cookie. |
| `Lax` | Cho phép cookie trong một số điều hướng top-level an toàn, nhưng hạn chế trong iframe/subresource cross-site | Cookie phiên web thông thường cần hoạt động với top-level navigation. |
| `None` | Cho phép gửi cookie trong ngữ cảnh cross-site theo quy tắc cookie | Cookie OP cần dùng trong iframe cross-site, thường phải đi cùng `Secure`. |

Ví dụ header:

```http
Set-Cookie: op_session=...; Path=/; Secure; HttpOnly; SameSite=None
```

`SameSite=None; Secure` chỉ nói rằng cookie có thể được gửi trong cross-site context theo thuộc tính cookie. Browser vẫn có thể chặn third-party cookie, giới hạn storage hoặc áp dụng chính sách chống tracking khác. Do đó, không xem thay đổi `SameSite` là giải pháp chắc chắn cho silent login.

Với cookie phiên của chính ứng dụng RP, thường nên dùng `Secure`, `HttpOnly` và `SameSite=Lax` hoặc `Strict` tùy luồng điều hướng. Nếu cần cookie cross-site cho một thiết kế cụ thể, phải đánh giá thêm CSRF, browser privacy controls và rủi ro lộ phiên.

## Cookie partitioning và CHIPS

Một số browser có thể phân vùng cookie/storage theo top-level site. Cookie của `identity.example` được nhúng trong `app-a.example` có thể nằm trong partition khác với cookie cùng domain được nhúng trong `app-b.example`.

Partitioning giảm khả năng theo dõi người dùng giữa các website, nhưng thay đổi giả định về SSO chia sẻ qua iframe. Một phiên OP trong partition của RP A không nhất thiết có thể được đọc trong iframe thuộc RP B.

CHIPS (Cookies Having Independent Partitioned State) cho phép một số cookie được đánh dấu `Partitioned` để hoạt động trong partition riêng theo top-level site, thường kết hợp `Secure`:

```http
Set-Cookie: embedded_state=...; Secure; HttpOnly; SameSite=None; Partitioned
```

Cookie partitioned hữu ích cho trạng thái nhúng cần cô lập theo site cha. Nó **không phải** cách khôi phục một cookie SSO toàn cục dùng chung giữa mọi RP: mỗi top-level site có partition riêng theo thiết kế. Khả năng hỗ trợ và chi tiết triển khai tùy browser/version.

Không chuyển cookie đăng nhập OP hoặc refresh token vào cookie partitioned một cách máy móc. Cần xác định rõ cookie đại diện cho trạng thái nào, ai được dùng và có cần chia sẻ giữa các RP hay không.

## Phương án ổn định hơn: top-level redirect

Thay vì dựa vào hidden iframe để đọc cookie OP trong third-party context, RP có thể điều hướng browser top-level đến Authorization Endpoint. Khi OP trở thành trang đang được mở, cookie OP thường được xử lý trong first-party context.

Luồng phổ biến cho browser app là Authorization Code Flow với PKCE:

```mermaid
sequenceDiagram
    participant U as Browser
    participant RP as RP app.example
    participant OP as OP identity.example
    U->>RP: Truy cập ứng dụng
    RP->>RP: Tạo state, nonce, code_verifier
    RP->>U: Top-level redirect đến OP với code_challenge
    U->>OP: Mở Authorization Endpoint
    Note over U,OP: OP ở first-party context; browser có thể gửi OP cookie
    OP->>OP: Kiểm tra SSO session
    alt Phiên OP còn hợp lệ và policy cho phép
        OP-->>U: Redirect về callback với authorization code
    else Cần tương tác hoặc consent
        OP->>U: Hiển thị login/consent
        U->>OP: Hoàn tất tương tác
        OP-->>U: Redirect về callback với authorization code
    end
    U->>RP: Gửi authorization code và state
    RP->>RP: Kiểm tra state và browser transaction
    RP->>OP: Đổi code bằng code_verifier
    OP-->>RP: Token response
    RP->>RP: Xác minh ID Token và tạo phiên
```

Nếu OP có phiên SSO và policy cho phép, người dùng có thể quay lại RP mà không cần nhập lại mật khẩu. Nếu phiên không tồn tại hoặc OP yêu cầu consent/reauthentication, OP hiển thị tương tác theo policy.

### Bảo vệ redirect flow

- Dùng Authorization Code Flow, không đưa access token hoặc ID Token trực tiếp qua front-channel.
- Dùng PKCE với `S256`; giữ `code_verifier` gắn với transaction và chỉ dùng một lần.
- Tạo `state` ngẫu nhiên, ràng buộc với browser session và xác minh ở callback.
- Với OIDC, tạo `nonce` ngẫu nhiên và kiểm tra trong ID Token.
- Đăng ký redirect URI chính xác; không dùng wildcard rộng hoặc open redirect.
- Kiểm tra issuer khi hỗ trợ nhiều OP để ngăn authorization server mix-up.
- Authorization code phải được đổi ở back-channel và không ghi code/verifier/token vào log.
- Xác minh chữ ký, issuer, audience, thời hạn và claim OIDC trước khi tạo phiên RP.

Top-level redirect có thể tạo một lần chuyển trang nhìn thấy được, nhưng tương thích với mô hình cookie first-party tốt hơn và không phụ thuộc hidden iframe. Ứng dụng có thể giữ trạng thái điều hướng để đưa người dùng trở lại đúng trang sau callback.

## Xử lý lỗi `prompt=none`

`prompt=none` yêu cầu OP không hiển thị giao diện. Nếu OP cần tương tác, request không thể hoàn tất silent authentication.

Các lỗi OIDC có thể gặp:

| Lỗi | Ý nghĩa khái quát | Hành vi RP nên thực hiện |
|---|---|---|
| `login_required` | Không có phiên người dùng phù hợp hoặc OP cần đăng nhập | Chuyển sang top-level interactive authorization request. |
| `interaction_required` | Cần tương tác người dùng để hoàn tất request | Bỏ chế độ silent và giải thích bước tiếp theo. |
| `consent_required` | Cần consent mới hoặc consent hiện tại không đáp ứng request | Chuyển sang luồng consent tương tác. |
| `account_selection_required` | Cần người dùng chọn tài khoản | Mở luồng tương tác cho phép chọn account. |

RP không nên lặp lại cùng một hidden iframe `prompt=none` vô hạn. Nếu cookie bị chặn, lặp request không làm browser tự gửi cookie. Hãy kết thúc transaction silent, kiểm tra `state`/correlation phù hợp và chuyển sang top-level flow.

Nếu người dùng hủy hoặc từ chối đăng nhập/consent, RP giữ trạng thái chưa xác thực và không thực hiện hành động yêu cầu đăng nhập. Không dùng phiên RP cũ hoặc dữ liệu client-side làm bằng chứng thay thế cho xác thực mới.

## Backend for Frontend (BFF)

Với SPA, một lựa chọn là Backend for Frontend. Browser chỉ tương tác với backend cùng site bằng cookie phiên; BFF giữ access token/refresh token và thực hiện các request OAuth/OIDC ở server side.

```mermaid
flowchart LR
    B[Browser / SPA] -->|First-party session cookie| F[BFF]
    F -->|Authorization Code + PKCE; client auth nếu confidential| OP[OP / Authorization Server]
    OP -->|Tokens| F
    F -->|Access token| API[Resource API]
    API --> F
    F --> B
```

Ưu điểm:

- Refresh token và client credential không cần lưu trong JavaScript/browser storage.
- Browser có thể dùng cookie phiên first-party của ứng dụng.
- BFF quản lý refresh, rotation, logout và token revocation tập trung.
- Giảm nguy cơ token bị lấy trực tiếp qua XSS so với lưu token lâu dài trong `localStorage`.

BFF không loại bỏ mọi rủi ro browser. Cookie tự động được gửi theo request nên cần CSRF protection, kiểm tra `Origin`/`Referer` theo policy, `SameSite`, anti-CSRF token khi phù hợp, CORS chặt chẽ và session rotation. BFF cũng trở thành thành phần cần bảo vệ cao vì giữ token và credential.

Nếu không dùng BFF, SPA là public client: dùng Authorization Code + PKCE, không nhúng client secret. Hạn chế lưu token lâu dài trong nơi JavaScript đọc được; ưu tiên giữ token trong memory khi kiến trúc cho phép, áp dụng CSP, chống XSS và dùng refresh token rotation/sender-constraining khi OP hỗ trợ và policy yêu cầu.

## FedCM và Storage Access API

Browser và hệ sinh thái web đang cung cấp các API nhằm hỗ trợ identity federation và quyền truy cập storage trong bối cảnh privacy controls.

### Federated Credential Management (FedCM)

FedCM là một API do browser điều phối để hỗ trợ luồng đăng nhập liên kết giữa RP và IdP. Browser có thể hiển thị giao diện chọn tài khoản/consent theo thiết kế, giảm việc dựa vào third-party cookie hoặc điều hướng ngầm.

FedCM cần sự hỗ trợ từ browser, IdP và RP; API, chính sách quyền riêng tư và mức hỗ trợ có thể khác theo browser/version. Không giả định mọi OP đều triển khai FedCM hoặc mọi browser đều hỗ trợ giống nhau. Đây là một phương án cần đánh giá theo hệ sinh thái thực tế, không phải fallback phổ quát thay thế mọi OIDC flow.

### Storage Access API

Storage Access API cho phép nội dung nhúng yêu cầu browser cấp quyền truy cập storage/cookie first-party trong một số third-party context. Browser có thể yêu cầu user gesture, điều kiện tương tác trước đó hoặc prompt người dùng; quyết định cuối cùng phụ thuộc browser policy.

API này có thể hỗ trợ một số trải nghiệm embedded login, nhưng không nên là điều kiện duy nhất để ứng dụng đăng nhập hoạt động. Nếu quyền bị từ chối hoặc API không được hỗ trợ, ứng dụng vẫn cần top-level redirect flow.

### Chọn giải pháp

| Phương án | Điểm mạnh | Giới hạn |
|---|---|---|
| Top-level redirect + Authorization Code/PKCE | Tương thích rộng với mô hình browser; OP cookie ở first-party context | Có điều hướng trang; người dùng có thể phải tương tác lại. |
| BFF | Token được giữ phía server; browser dùng first-party session | Cần backend, CSRF protection và vận hành session an toàn. |
| FedCM | Browser-mediated federation, giảm phụ thuộc third-party cookie trong flow được hỗ trợ | Cần hỗ trợ từ browser/IdP; khả năng tương thích chưa đồng nhất. |
| Storage Access API | Có thể cho embedded content xin quyền truy cập storage | Có thể cần user gesture/permission; không được bảo đảm và không phải giải pháp chung. |
| Hidden iframe `prompt=none` | Trải nghiệm không điều hướng khi cookie/session sẵn có | Phụ thuộc third-party cookie/storage và dễ thất bại theo privacy settings. |

## Logout và session management trong browser

Third-party cookie restrictions có thể làm các cơ chế logout dựa trên iframe hoặc trang nhúng kém tin cậy hơn. Ví dụ, OP có thể khó đọc cookie trong iframe khi kiểm tra session, hoặc browser chặn iframe của RP trong front-channel logout.

Ứng dụng cần phân biệt:

- **RP logout**: kết thúc phiên tại ứng dụng, xóa cookie/session và token lưu cục bộ.
- **OP logout**: kết thúc phiên SSO tại OP theo OIDC logout protocol khi hỗ trợ.
- **Token revocation**: thu hồi refresh/access token hoặc grant tại Authorization Server.

Không giả định một thao tác luôn thực hiện đủ cả ba. RP cần kết thúc phiên cục bộ kể cả khi front-channel logout không đến được do browser policy. Với BFF, backend nên xóa token server-side và invalidate session. Với SPA, xóa token khỏi memory/storage phù hợp và kết thúc phiên RP.

Nếu dùng Back-Channel Logout, OP gọi trực tiếp endpoint backend của RP theo cấu hình; nó không dựa vào browser gửi third-party cookie. RP vẫn cần xác minh logout token theo OIDC Back-Channel Logout và xử lý `sid`/`sub` đúng cách. Khả năng triển khai phụ thuộc OP và RP.

## Các lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Dựa hoàn toàn vào hidden iframe `prompt=none` | Silent login thất bại khi cookie OP bị chặn/partitioned | Dùng top-level redirect làm fallback chính; không lặp iframe vô hạn. |
| Nghĩ `SameSite=None; Secure` buộc browser gửi cookie | Browser privacy controls vẫn có thể chặn third-party cookie | Kiểm thử theo browser/privacy settings; thiết kế không phụ thuộc cookie bên thứ ba. |
| Nhầm third-party cookie với CORS | Thay CORS header nhưng lỗi cookie vẫn còn | Phân tích riêng cookie policy và cross-origin response policy. |
| Dùng CHIPS để mong có SSO dùng chung mọi RP | Cookie bị phân vùng theo top-level site | Hiểu partitioning là cô lập theo site cha; dùng top-level OP flow cho SSO. |
| Retry `prompt=none` liên tục sau `login_required` | Redirect/iframe loop, tăng tải và trải nghiệm xấu | Kết thúc silent transaction, chuyển sang interactive flow. |
| Tin `postMessage` từ mọi origin | Kẻ tấn công có thể giả callback hoặc dữ liệu đăng nhập | Kiểm tra `event.origin`, `event.source`, state và transaction; chỉ cho phép origin chính xác. |
| Lưu refresh token trong `localStorage` không kiểm soát | XSS có thể lấy credential dài hạn | Ưu tiên BFF; nếu SPA giữ token, giới hạn thời gian và bảo vệ runtime/storage. |
| Coi logout iframe thất bại là phiên đã kết thúc | Phiên OP hoặc RP khác có thể còn tồn tại | Phân biệt RP/OP logout và token revocation; dùng back-channel khi hỗ trợ. |
| Dùng Storage Access API như điều kiện bắt buộc | Người dùng/browser từ chối khiến đăng nhập bị kẹt | Cung cấp top-level redirect fallback. |

## Ví dụ tổng hợp

Một ứng dụng quản lý dự án `app.example` dùng OP `identity.example`. Người dùng đã đăng nhập OP và quay lại ứng dụng. Ứng dụng cũ tạo hidden iframe để gửi `prompt=none` mỗi khi cần kiểm tra session.

1. Browser chặn third-party cookie trong iframe của `identity.example`.
2. OP không đọc được cookie SSO, nên trả `login_required` hoặc không thể xác nhận phiên như ứng dụng kỳ vọng.
3. RP kết thúc transaction silent hiện tại, không lặp lại iframe và không coi người dùng đã được xác thực mới.
4. RP tạo authorization transaction mới với `state`, `nonce`, PKCE verifier và top-level redirect đến OP.
5. OP được mở trực tiếp trong browser; nếu cookie SSO còn hợp lệ và policy cho phép, OP có thể trả authorization code mà không cần nhập lại mật khẩu. Nếu không, OP hiển thị đăng nhập/consent.
6. RP nhận callback, kiểm tra state, đổi code ở back-channel bằng PKCE verifier và xác minh ID Token.
7. RP tạo hoặc cập nhật phiên ứng dụng. Nếu dùng BFF, token được lưu phía backend và browser chỉ giữ cookie phiên `HttpOnly`.
8. Khi người dùng logout, RP kết thúc phiên cục bộ và thực hiện OP logout/token revocation theo policy; không phụ thuộc hoàn toàn vào hidden iframe/front-channel.

Nếu hệ sinh thái browser/OP hỗ trợ FedCM, RP có thể đánh giá tích hợp như một lựa chọn federation bổ sung. Nếu thử Storage Access API cho embedded flow, vẫn phải giữ top-level redirect làm đường dự phòng.

## Kiểm thử tương thích browser

Không chỉ kiểm tra một browser trên máy phát triển. Cần lập ma trận test với browser/version, chế độ riêng tư và cấu hình privacy khác nhau.

Các ca kiểm thử nên gồm:

- Third-party cookie được cho phép, bị chặn và bị partition.
- Người dùng có phiên OP, không có phiên OP và phiên OP hết hạn.
- `prompt=none` thành công, trả `login_required`, `consent_required` hoặc `interaction_required`.
- Top-level redirect khi cookie OP còn và khi cookie OP bị xóa.
- Người dùng hủy hoặc từ chối consent.
- Callback mở trong tab khác hoặc transaction state đã hết hạn.
- Refresh token rotation, logout và revocation khi browser đóng/mở lại.
- BFF cookie với `Secure`, `HttpOnly`, `SameSite` và CSRF protection.
- FedCM/Storage Access API không hỗ trợ hoặc bị người dùng từ chối.
- Front-channel logout bị chặn và back-channel logout hoạt động.

Đo tỷ lệ silent auth thành công, tỷ lệ chuyển sang interactive login, thời gian hoàn tất đăng nhập, lỗi callback và logout propagation. Không ghi cookie, authorization code, access token hoặc refresh token vào telemetry.

## Nguyên tắc ghi nhớ

- Silent authentication qua iframe thường cần OP cookie trong third-party context; browser có thể chặn hoặc partition cookie đó.
- `SameSite=None; Secure` cho phép cookie cross-site theo thuộc tính nhưng không ghi đè privacy controls của browser.
- Third-party cookie policy khác CORS; sửa CORS không khắc phục cookie bị chặn.
- Partitioned cookie/CHIPS cô lập trạng thái theo top-level site; không tạo một phiên SSO dùng chung xuyên mọi RP.
- Top-level redirect với Authorization Code Flow và PKCE là fallback tương thích rộng; kiểm tra state, nonce, issuer và redirect URI.
- `prompt=none` không được hiển thị tương tác; khi nhận `login_required` hoặc lỗi tương tự, chuyển sang luồng tương tác thay vì retry vô hạn.
- BFF giúp giữ token/credential phía server và dùng cookie phiên first-party, nhưng vẫn cần CSRF, session và XSS protections.
- FedCM và Storage Access API có thể hỗ trợ một số browser/IdP, nhưng phải kiểm tra khả năng thực tế và luôn có fallback.
- RP logout, OP logout và token revocation là các hành động khác nhau; thiết kế logout không phụ thuộc hoàn toàn vào iframe/front-channel.
