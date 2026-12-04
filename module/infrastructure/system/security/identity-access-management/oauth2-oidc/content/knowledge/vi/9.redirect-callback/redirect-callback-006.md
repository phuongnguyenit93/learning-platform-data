# Ràng buộc callback với giao dịch và phiên trình duyệt

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Redirect và callback**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực; tìm hiểu authorization code, PKCE, scope, access token và ID token; xác minh token, quản lý phiên, consent, refresh và thu hồi; phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Trong Authorization Code flow, authorization server chuyển user agent về **redirect URI** đã đăng ký sau khi xử lý yêu cầu. Điểm nhận phản hồi của client thường được gọi là callback endpoint. Callback có thể mang authorization code và state, hoặc thông tin lỗi. Vì dữ liệu đi qua trình duyệt, client phải xác định callback thuộc đúng giao dịch đã khởi tạo và đúng phiên trình duyệt đang tiếp tục giao dịch đó.

Ràng buộc này gồm nhiều lớp: redirect URI phải đúng địa chỉ đã đăng ký; callback phải tìm được transaction còn hiệu lực; transaction phải gắn với browser/session đã tạo yêu cầu; state phải khớp; issuer phải là provider đã chọn; và code chỉ được đổi bằng đúng client, redirect URI cùng PKCE verifier. Chỉ kiểm tra một tham số riêng lẻ không đủ để bảo vệ toàn bộ luồng.

Sau bài học, người học có thể:

- Phân biệt redirect URI đã đăng ký với callback endpoint và đường dẫn điều hướng sau đăng nhập.
- Giải thích cách ràng buộc callback với transaction và browser/session.
- Chọn response mode và cấu hình cookie phù hợp với luồng callback.
- Xử lý callback thành công, callback lỗi, nhiều tab, timeout và callback lặp lại.
- Nhận diện open redirect, login CSRF, session fixation, authorization server mix-up và rò rỉ code qua URL/log.
- Áp dụng các nguyên tắc callback cho web có backend, SPA, mobile và desktop.

## Redirect URI và callback endpoint

**Redirect URI** là địa chỉ client đăng ký với authorization server để nhận authorization response. Trong yêu cầu authorization, client gửi tham số `redirect_uri`; authorization server kiểm tra giá trị này theo client registration trước khi chuyển trình duyệt về. Endpoint ở địa chỉ đó nhận phản hồi và thực hiện callback handling.

Ba khái niệm cần tách biệt:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Redirect URI | Địa chỉ được đăng ký và dùng trong authorization request/response | `https://app.example/oidc/callback` |
| Callback endpoint | Thành phần ứng dụng tiếp nhận và xử lý authorization response tại redirect URI | Handler nhận `code`, `state` hoặc `error` |
| Post-login return path | Trang nội bộ mà người dùng muốn quay lại sau khi callback hoàn tất | `/projects/42` |

Post-login return path không phải redirect URI. Không dùng URL do người dùng gửi trong query string làm redirect URI tùy ý. Ứng dụng nên đăng ký URI cụ thể theo môi trường và chỉ điều hướng người dùng đến đường dẫn nội bộ đã kiểm tra sau khi xác minh callback thành công.

### So khớp redirect URI

Authorization server cần so khớp redirect URI theo quy tắc đăng ký của OAuth và chính sách provider. Client không nên dựa vào so khớp lỏng như cùng prefix, cùng domain hoặc wildcard rộng. Những khác biệt về scheme, host, port, path và query có thể thay đổi đích nhận authorization response.

Ví dụ, nếu client đăng ký:

```text
https://app.example/oidc/callback
```

thì các địa chỉ sau không nên được tự động xem là tương đương:

```text
http://app.example/oidc/callback
https://app.example.evil.test/oidc/callback
https://app.example/redirect?to=https://attacker.test
https://app.example/oidc/other
```

Client phải dùng URI đã cấu hình trong token request khi đổi authorization code, theo yêu cầu của giao thức và provider. Không tái tạo URI từ `Host`, `Forwarded`, query parameter hoặc dữ liệu callback không tin cậy. Nếu ứng dụng chạy sau reverse proxy, cấu hình public origin rõ ràng để tránh header do client giả mạo làm thay đổi redirect URI.

### Mỗi môi trường và client có cấu hình riêng

Development, staging và production nên có client registration hoặc cấu hình redirect URI tách biệt. Điều này giúp tránh việc callback thử nghiệm bị dùng trong môi trường thật, giảm nguy cơ code đi đến máy chủ không đáng tin và giới hạn ảnh hưởng khi một môi trường bị xâm phạm.

Không đăng ký `localhost`, wildcard hoặc custom URI scheme rộng cho web production nếu không có nhu cầu rõ ràng. Với native app, dùng redirect URI theo hướng dẫn của nền tảng/provider, ưu tiên Universal Links/App Links hoặc cơ chế liên kết HTTPS với ứng dụng khi hỗ trợ.

## Callback phải được ràng buộc với transaction

Trước khi redirect, client tạo một transaction record chứa những giá trị cần để kiểm tra phản hồi, chẳng hạn:

- `state` ngẫu nhiên cho lần authorization.
- `nonce` nếu là yêu cầu OIDC.
- `code_verifier` và phương thức PKCE nếu sử dụng PKCE.
- Issuer/provider đã chọn và token endpoint tin cậy tương ứng.
- Client ID, redirect URI, scope/resource được yêu cầu.
- Thời điểm tạo, thời điểm hết hạn và trạng thái `PENDING`.
- Tham chiếu đến browser/session đã khởi tạo giao dịch.
- Đường dẫn nội bộ cần mở sau đăng nhập, đã được kiểm tra.

Client phải lưu transaction thành công trước khi chuyển hướng. Khi callback quay về, nó tra cứu transaction bằng state trong đúng session/browser context, kiểm tra còn hạn và chưa được tiêu thụ. Sau đó transaction được chuyển sang trạng thái đã dùng một cách nguyên tử để callback lặp lại hoặc xử lý đồng thời không thể tái sử dụng.

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Client / Callback
    participant S as Transaction + Session Store
    participant OP as Authorization Server / OP
    B->>C: Bắt đầu đăng nhập
    C->>S: Lưu state, nonce, verifier, issuer, redirect URI và session ref
    S-->>C: Lưu thành công
    C->>B: Redirect đến authorization endpoint
    B->>OP: Authorization request
    OP->>B: Đăng nhập / consent
    OP->>B: Redirect callback với code và state
    B->>C: Gửi authorization response
    C->>S: Tra transaction theo state và browser session
    S-->>C: Transaction PENDING, đúng session, còn hạn
    C->>S: Consume transaction atomically
    C->>OP: Token request với code và PKCE verifier
    OP-->>C: Token response
    C->>C: Xác minh ID token và tạo phiên ứng dụng
    C->>B: Điều hướng đến return path nội bộ đã kiểm tra
```

Nếu không tìm thấy transaction, state không khớp, session không đúng, issuer không đúng, transaction hết hạn hoặc đã dùng, callback phải bị từ chối. Không được bỏ qua kiểm tra chỉ vì callback có một authorization code trông hợp lệ.

## Ràng buộc callback với browser/session

State liên kết authorization response với transaction. Session binding bổ sung bằng chứng rằng transaction được tạo trong browser/session đang gửi callback. Điều này giúp ngăn một giao dịch do kẻ tấn công khởi tạo trong phiên của họ bị đưa sang trình duyệt nạn nhân.

Với web có backend, backend lưu transaction phía server và gắn record với session cookie của browser. Khi callback về, cookie phiên phải trỏ đến đúng session đã tạo transaction. Không dùng IP address hoặc User-Agent làm yếu tố liên kết duy nhất vì chúng có thể thay đổi hoặc bị giả mạo.

Với SPA, transaction có thể được lưu theo tab trong `sessionStorage` hoặc bộ nhớ riêng cho từng lần đăng nhập. JavaScript cùng origin vẫn có thể đọc dữ liệu này nếu xảy ra XSS; cần giảm bề mặt XSS và cân nhắc BFF để giữ verifier/token ở phía server. Không dùng một biến toàn cục duy nhất cho state/verifier nếu người dùng có thể mở nhiều tab.

Với mobile và desktop, ứng dụng lưu transaction gắn với lần đăng nhập đang chờ. Khi hệ điều hành chuyển callback về ứng dụng, ứng dụng đối chiếu state với transaction đó, kiểm tra issuer và dùng đúng PKCE verifier. Không chấp nhận callback chỉ vì custom URI scheme trùng khớp; ứng dụng khác có thể đăng ký scheme tương tự.

## Cookie và response mode

Authorization response có thể được chuyển về client theo các response mode khác nhau. Với Authorization Code flow, mặc định thường là `query`, trong đó code và state được gửi trong query string của redirect URI. Một số provider hỗ trợ `form_post`, gửi các tham số trong body của HTTP POST đến callback.

| Response mode | Cách dữ liệu về callback | Điểm cần lưu ý |
|---|---|---|
| `query` | Trình duyệt điều hướng đến callback với `?code=...&state=...` | Cookie `SameSite=Lax` thường được gửi trong top-level cross-site GET; code/state có nguy cơ xuất hiện trong URL, browser history và access log. |
| `form_post` | Provider trả một HTML form tự submit bằng POST đến callback | Cookie `SameSite=Lax` thường không được gửi trong cross-site POST; có thể cần `SameSite=None; Secure` nếu kiến trúc yêu cầu cookie trong callback. Cần kiểm tra CSRF policy và hỗ trợ của provider. |

Cookie phiên ứng dụng nên được cấu hình với `Secure`, `HttpOnly`, phạm vi `Path`/`Domain` hẹp và `SameSite` phù hợp. Ưu tiên host-only cookie, không đặt `Domain` rộng nếu không cần chia sẻ giữa subdomain. `HttpOnly` hạn chế JavaScript đọc cookie; `Secure` yêu cầu truyền qua HTTPS; `SameSite` kiểm soát việc trình duyệt gửi cookie trong ngữ cảnh cross-site.

Không nên thay đổi `SameSite=None` cho mọi cookie chỉ để callback hoạt động. Chọn response mode và cookie policy dựa trên luồng thật, kiểm thử trên các trình duyệt được hỗ trợ và giữ các biện pháp kiểm tra state/session. Nếu dùng `form_post`, cần hiểu middleware CSRF của ứng dụng: callback từ provider là một POST cross-site hợp lệ theo giao thức, nhưng không nên tắt CSRF protection toàn ứng dụng. Chỉ cấu hình ngoại lệ hẹp cho callback đã được bảo vệ bằng transaction/state và các kiểm tra OIDC/OAuth tương ứng.

Sau khi xác thực callback thành công, ứng dụng nên xoay vòng session identifier trước khi tạo phiên đăng nhập để giảm nguy cơ session fixation. Cookie phiên mới chỉ được phát hành sau khi ID token đã được xác minh trong OIDC hoặc kết quả authorization phù hợp đã được xử lý.

## Xử lý callback theo trình tự

Callback handler nên thực hiện các bước theo thứ tự có chủ đích:

1. **Tiếp nhận tại endpoint cố định.** Chỉ xử lý response tại redirect URI đã đăng ký. Kiểm tra HTTP method và định dạng phù hợp với response mode đã chọn.
2. **Đọc state và session.** Tìm transaction đang chờ bằng state, trong browser/session đã khởi tạo yêu cầu.
3. **Kiểm tra tính hợp lệ.** Xác minh state chính xác, session binding, TTL, trạng thái chưa dùng và issuer đã lưu.
4. **Xử lý lỗi authorization.** Nếu response có `error`, chỉ xử lý sau khi state/session hợp lệ. Không hiển thị trực tiếp `error_description` chưa escape như HTML.
5. **Tiêu thụ transaction.** Chuyển trạng thái sang `CONSUMED` một cách nguyên tử để ngăn callback lặp lại hoặc hai instance cùng xử lý.
6. **Đổi authorization code.** Gửi code đến đúng token endpoint của issuer đã lưu, cùng redirect URI và PKCE verifier tương ứng. Confidential client xác thực theo phương thức đã đăng ký.
7. **Xác minh token.** Với OIDC, kiểm tra chữ ký, issuer, audience, thời hạn, nonce và các claim cần thiết trước khi tạo danh tính/phiên.
8. **Dọn dữ liệu và điều hướng.** Xóa transaction/verifier sau khi hoàn tất; điều hướng về return path nội bộ đã kiểm tra. Không để code/state trong URL tiếp tục được chia sẻ hoặc ghi log.

Nếu state thiếu hoặc không khớp, callback phải dừng. Nếu transaction hết hạn hoặc đã dùng, người dùng cần bắt đầu giao dịch mới. Không tự lấy issuer, token endpoint hoặc redirect URI từ callback rồi tin chúng.

## Giảm rò rỉ dữ liệu tại callback

Với response mode `query`, code và state nằm trong URL callback. Dù HTTPS bảo vệ đường truyền, các thành phần trong hệ thống vẫn có thể ghi URL đầy đủ. Cần:

- Cấu hình reverse proxy, web server, application log và tracing để loại bỏ hoặc redact `code`, `state`, `error` và dữ liệu nhạy cảm trong query/body.
- Không tải analytics, quảng cáo, ảnh hoặc script bên thứ ba không cần thiết trên callback page.
- Đặt `Referrer-Policy: no-referrer` hoặc chính sách chặt phù hợp để tránh URL callback bị gửi trong Referer khi điều hướng đến tài nguyên khác.
- Sau khi xử lý response, dùng redirect nội bộ (thường là 303 sau POST) đến URL sạch không còn code/state; không lưu nguyên callback URL trong lịch sử điều hướng của ứng dụng.
- Không ghi token response, PKCE verifier hoặc cookie phiên vào log, crash report hay telemetry.
- Giới hạn thời gian transaction và xử lý code ngay sau khi callback đã được xác minh.

Các biện pháp này giảm nguy cơ rò rỉ trong hệ thống client. Authorization code vẫn cần PKCE, redirect URI chính xác và quy tắc single-use ở authorization server.

## Open redirect và đường dẫn quay về

Một callback endpoint an toàn không nên trở thành điểm chuyển hướng mở. Lỗi thường gặp là nhận `return_url`, `next` hoặc `redirect` từ query string rồi chuyển người dùng đến địa chỉ đó sau khi đăng nhập.

Ví dụ không an toàn:

```text
https://app.example/login?return_url=https://attacker.example/fake-login
```

Nếu ứng dụng dùng trực tiếp `return_url`, kẻ tấn công có thể lợi dụng domain đáng tin cậy để đưa người dùng đến trang giả mạo. Thay vào đó:

- Chỉ lưu đường dẫn tương đối trong ứng dụng, ví dụ `/projects/42`.
- Từ chối URL tuyệt đối, scheme khác, host khác, đường dẫn `//...` hoặc dạng mã hóa vượt qua kiểm tra.
- Nếu cần chuyển đến host khác, dùng allowlist được cấu hình phía server.
- Chỉ áp dụng return path sau khi callback và transaction đã được xác minh.

Redirect URI là đích nhận authorization response; return path là đích điều hướng sau khi hoàn tất. Hai giá trị này cần được quản lý riêng.

## Nhiều provider và authorization server mix-up

Ứng dụng hỗ trợ nhiều issuer phải lưu issuer/provider được chọn trong transaction trước redirect. Callback không được quyết định token endpoint dựa trên tham số tùy ý do trình duyệt gửi về.

Khi response có issuer identification (`iss`) theo RFC 9207, client cần so sánh nó với issuer đã lưu. Nếu provider không hỗ trợ, client phải dùng cơ chế chống mix-up phù hợp với kiến trúc, ví dụ redirect URI riêng cho từng issuer hoặc ràng buộc endpoint theo transaction. State ngẫu nhiên không tự xác định được code đến từ authorization server nào.

Nếu issuer trong response không khớp transaction, từ chối callback và không gửi code đến token endpoint. Điều này ngăn code của một provider bị gửi nhầm đến token endpoint của provider khác.

## Áp dụng theo nền tảng

| Nền tảng | Redirect/callback thường dùng | Ràng buộc quan trọng |
|---|---|---|
| Web có backend | HTTPS callback trên backend | Session cookie liên kết transaction; redirect URI cố định; callback xử lý code ở back-channel; cookie `Secure`, `HttpOnly`, `SameSite` phù hợp. |
| SPA | HTTPS callback trong browser | State theo transaction/tab, PKCE `S256`, nonce cho OIDC; giảm script bên thứ ba và XSS; cân nhắc BFF để giữ token phía server. |
| Mobile/native | Universal Links/App Links hoặc custom URI scheme được đăng ký | Dùng system browser, PKCE, state gắn với lần đăng nhập đang chờ; không dựa riêng vào scheme để xác thực callback. |
| Desktop | Loopback redirect hoặc URI scheme được provider hỗ trợ | Dùng system browser, PKCE, state, giới hạn listener loopback và thời gian chờ; chỉ nhận callback cho giao dịch đang hoạt động. |
| Dịch vụ gọi dịch vụ | Thường không có browser redirect | Client Credentials/workload identity thường phù hợp; không tạo callback người dùng nếu không có tương tác người dùng. |

## Các lỗi thường gặp

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Redirect URI wildcard hoặc so khớp prefix | Authorization code có thể bị gửi đến endpoint do kẻ tấn công kiểm soát | Đăng ký URI cụ thể và so khớp theo quy tắc chặt. |
| Dùng callback làm open redirect | Người dùng bị chuyển đến website giả mạo sau đăng nhập | Tách return path, chỉ cho phép đường dẫn nội bộ/allowlist. |
| Không gắn transaction với session | Callback của giao dịch do kẻ tấn công tạo có thể được gắn vào phiên nạn nhân | Kiểm tra state cùng browser/session binding. |
| Cookie không được gửi trong `form_post` | Callback không tìm thấy session và có thể dẫn đến cách xử lý thiếu an toàn | Chọn response mode và SameSite phù hợp; kiểm tra transaction và CSRF policy. |
| Tắt CSRF protection toàn ứng dụng để callback POST hoạt động | Các endpoint khác bị mở rộng bề mặt CSRF | Chỉ cấu hình ngoại lệ callback hẹp, vẫn bắt buộc state/session validation. |
| Tin issuer hoặc token endpoint từ callback | Code có thể bị gửi đến authorization server sai | Lưu issuer/endpoint tin cậy trong transaction và xác minh response issuer khi hỗ trợ. |
| Không xóa code khỏi URL/log | Code và state có thể bị rò rỉ qua history, proxy, Referer hoặc analytics | Redact log, hạn chế tài nguyên bên thứ ba, dọn URL sau callback. |
| Không xoay session ID sau đăng nhập | Có nguy cơ session fixation | Tạo session ID mới sau khi xác thực thành công. |
| Xử lý callback nhiều lần hoặc đồng thời | Cùng transaction có thể bị sử dụng hơn một lần | Consume transaction nguyên tử, TTL ngắn và từ chối callback lặp. |

## Ví dụ tổng hợp

Một ứng dụng web có backend cho phép đăng nhập bằng OpenID Provider và quay lại trang dự án mà người dùng đang xem.

1. Người dùng mở `/projects/42` và chọn đăng nhập. Backend tạo state `S1`, nonce `N1`, PKCE verifier `V1`, challenge `C1`, đồng thời lưu issuer, redirect URI, session reference, thời hạn và return path `/projects/42` trong transaction store.
2. Backend lưu transaction thành công rồi chuyển trình duyệt đến authorization endpoint với `state=S1`, `nonce=N1` và `code_challenge=C1`.
3. Sau khi người dùng đăng nhập, OP chuyển trình duyệt về `https://app.example/oidc/callback` với code và state S1.
4. Trình duyệt gửi cookie phiên. Backend tra transaction S1, xác minh cookie trỏ đến đúng session, kiểm tra TTL, issuer và trạng thái `PENDING`.
5. Backend consume transaction một lần, đổi code tại token endpoint đã lưu với V1 và redirect URI chính xác.
6. Backend xác minh ID token, bao gồm chữ ký, issuer, audience, thời hạn và nonce N1. Sau đó backend xoay session ID, tạo phiên đăng nhập và xóa dữ liệu transaction.
7. Backend chuyển người dùng đến `/projects/42` từ return path đã kiểm tra. URL cuối không còn code hoặc state.

Nếu callback được gửi từ một browser khác, session binding không khớp nên backend từ chối. Nếu callback được gửi lại, transaction đã tiêu thụ nên lần tiếp theo bị từ chối. Nếu cookie không được gửi do SameSite/response mode không phù hợp, ứng dụng báo lỗi và yêu cầu bắt đầu lại thay vì bỏ qua session binding.

## Nguyên tắc ghi nhớ

- Redirect URI là callback đã đăng ký; return path là trang nội bộ sau đăng nhập. Không dùng URL tùy ý làm redirect URI hoặc return path.
- Callback phải khớp transaction đang chờ, state chính xác, browser/session, issuer và thời hạn; transaction chỉ được tiêu thụ một lần.
- Cookie `Secure`, `HttpOnly`, `SameSite` cần phù hợp với response mode. `query` top-level GET và `form_post` cross-site POST có hành vi gửi cookie khác nhau.
- Không tắt CSRF protection rộng để callback hoạt động; chỉ cấu hình ngoại lệ callback hẹp và vẫn xác minh state/session.
- Bảo vệ code/state khỏi log, history, Referer và analytics; dọn URL sau khi xử lý và xoay session ID sau đăng nhập.
- Với nhiều provider, lưu issuer trong transaction và kiểm tra issuer response khi hỗ trợ; state không tự ngăn authorization server mix-up.
