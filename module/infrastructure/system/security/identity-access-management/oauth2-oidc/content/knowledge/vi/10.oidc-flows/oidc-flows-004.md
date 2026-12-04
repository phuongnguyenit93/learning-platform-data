# Response type, response mode và lựa chọn theo mô hình client

Trong OpenID Connect (OIDC), `response_type` cho biết client muốn nhận loại kết quả nào từ authorization endpoint, còn `response_mode` cho biết Authorization Server chuyển các tham số phản hồi về redirect URI bằng cách nào. Hai tham số này liên quan nhưng giải quyết hai vấn đề khác nhau. Chọn đúng response type giúp xác định luồng OIDC; chọn đúng response mode giúp xác định cách callback nhận phản hồi. Với ứng dụng mới, lựa chọn mặc định nên là Authorization Code Flow (`response_type=code`) kết hợp PKCE, còn response mode thường là `query` hoặc `form_post` theo khả năng và kiến trúc client.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OIDC dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Phân biệt response type và response mode

Một authorization request có thể chứa các tham số như `client_id`, `redirect_uri`, `scope`, `state`, `nonce`, PKCE challenge, `response_type` và `response_mode`.

- **Response type** (`response_type`) xác định loại kết quả giao thức mà client yêu cầu. Nó quyết định client nhận authorization code, ID token hoặc access token ở giai đoạn authorization response nào.
- **Response mode** (`response_mode`) xác định cách các tham số trong authorization response được gửi đến redirect URI, chẳng hạn trong query string, URI fragment hoặc HTTP form POST.

Ví dụ, hai yêu cầu có thể cùng dùng `response_type=code` nhưng chọn response mode khác nhau:

```text
response_type=code&response_mode=query
```

```text
response_type=code&response_mode=form_post
```

Cả hai vẫn là Authorization Code Flow. Khác biệt là callback nhận `code` và `state` qua query string trong trường hợp thứ nhất, hoặc qua phần thân của HTTP POST trong trường hợp thứ hai. `response_mode` không biến code flow thành implicit flow, không thay đổi audience của token và không tự cấp thêm scope.

## 2. Các response type trong OIDC

OIDC Core mô tả ba nhóm luồng chính: Authorization Code Flow, Implicit Flow và Hybrid Flow. Chúng được phân biệt bằng tập giá trị trong `response_type`.

| Nhóm luồng | `response_type` thường gặp | Dữ liệu nhận tại authorization endpoint | Token endpoint có được dùng? |
|---|---|---|---|
| Authorization Code Flow | `code` | Authorization code | Có. Client đổi code để nhận token, bao gồm ID token trong OIDC. |
| Implicit Flow | `id_token`; `id_token token` | ID token và có thể cả access token trực tiếp từ authorization endpoint | Không dùng code exchange cho các token được trả trực tiếp trong luồng này. |
| Hybrid Flow | `code id_token`; `code token`; `code id_token token` | Authorization code và một hoặc nhiều token theo tổ hợp yêu cầu | Có. Client đổi code tại token endpoint và xử lý các token đã nhận ở front channel theo quy tắc Hybrid Flow. |

Các giá trị trong `response_type` là danh sách phân tách bằng dấu cách theo quy tắc của đặc tả. Client chỉ được yêu cầu response type mà Authorization Server hỗ trợ và đã cho phép trong client registration. Không nên tự suy ra khả năng hỗ trợ chỉ từ việc một thư viện có thể tạo chuỗi tham số.

### Authorization Code Flow: `response_type=code`

Đây là lựa chọn phù hợp cho phần lớn ứng dụng mới. Authorization endpoint trả authorization code qua redirect URI. Client đổi code tại token endpoint, gửi `code_verifier` nếu dùng PKCE và xác thực client nếu thuộc loại confidential client. Token response có thể chứa ID token, access token và refresh token theo scope, grant và chính sách của Authorization Server.

Ưu điểm chính là access token không cần đi qua front channel của trình duyệt. Code có thời hạn ngắn, chỉ dùng một lần và được ràng buộc với client, redirect URI; PKCE ràng buộc việc đổi code với client đã khởi tạo giao dịch. Những đặc điểm này giảm nguy cơ lộ token qua URL, lịch sử trình duyệt hoặc các thành phần front channel.

### Implicit Flow: `response_type=id_token` hoặc `id_token token`

Trong Implicit Flow, ID token và có thể access token được trả trực tiếp từ authorization endpoint qua trình duyệt. Token đi qua front channel, làm tăng bề mặt rò rỉ qua lịch sử, extension, script, log, URL và các thành phần xử lý callback. Luồng này cũng khó áp dụng các biện pháp bảo vệ token như code exchange ở back channel.

Implicit Flow là mô hình cũ và không nên dùng cho ứng dụng mới. RFC 9700 khuyến nghị không sử dụng Implicit Grant trong các triển khai OAuth mới; ứng dụng trình duyệt và native app nên ưu tiên Authorization Code với PKCE. Nếu đang duy trì hệ thống cũ, cần lập kế hoạch chuyển đổi thay vì tiếp tục mở rộng luồng implicit.

### Hybrid Flow: `response_type` kết hợp code và token

Hybrid Flow trả authorization code cùng một hoặc nhiều token từ authorization endpoint. Client có thể nhận một ID token hoặc access token ở front channel, sau đó đổi code tại token endpoint để nhận token bổ sung. Trong các response type có ID token hoặc access token ở authorization response, OIDC quy định các claim kiểm tra liên kết như `c_hash` hoặc `at_hash` trong những trường hợp tương ứng.

Hybrid Flow có thể xuất hiện trong các kiến trúc OIDC cũ hoặc trường hợp tích hợp có yêu cầu cụ thể, nhưng tăng độ phức tạp: client phải xử lý token ở front channel, xác minh các hash liên kết, kiểm tra nonce, state và kết quả code exchange. Với ứng dụng mới, chỉ chọn Hybrid Flow khi có yêu cầu giao thức rõ ràng và Authorization Server cùng client đã được thiết kế, kiểm thử cho luồng đó. Không chọn chỉ vì muốn nhận ID token sớm hơn.

## 3. Response mode: tham số được chuyển về callback bằng cách nào?

Response mode xác định cách Authorization Server mã hóa và gửi các tham số phản hồi. Các mode thường gặp gồm:

| Response mode | Cách truyền | Đặc điểm |
|---|---|---|
| `query` | Tham số được đặt trong query string của redirect URI; trình duyệt thường thực hiện GET. | Phù hợp phổ biến với code flow; code có thể xuất hiện trong URL và cần xử lý rò rỉ. |
| `fragment` | Tham số được đặt sau dấu `#` trong URI fragment. | Trình duyệt không gửi fragment trong HTTP request đến server; ứng dụng phía trình duyệt có thể đọc fragment. Thường gắn với implicit/hybrid cũ. |
| `form_post` | Authorization Server trả một HTML form và trình duyệt POST các tham số đến redirect URI. | Tham số nằm trong request body thay vì URL; callback phải xử lý POST và cookie SameSite cần được xem xét. |

`query`, `fragment` và `form_post` không có mức an toàn giống nhau trong mọi kiến trúc. Response mode chỉ thay đổi cách vận chuyển tham số; client vẫn cần xác minh state, issuer, code, PKCE và token. Một response mode được hỗ trợ không làm cho response type cũ trở nên an toàn.

### `query`

Với `response_mode=query`, Authorization Server chuyển hướng đến callback với các tham số trong query string. Ví dụ:

```text
https://planner.example.test/oidc/callback?code=<authorization_code>&state=<state_value>
```

Đây là cách phổ biến cho Authorization Code Flow. Vì URL có thể được ghi vào access log, lịch sử trình duyệt, hệ thống phân tích hoặc gửi trong header Referer ở một số tình huống, callback cần xử lý code nhanh, tránh tải tài nguyên bên thứ ba và chuyển hướng đến URL nội bộ sạch sau khi hoàn tất. Authorization code vẫn cần thời hạn ngắn, dùng một lần và PKCE.

Không nên kết luận rằng `query` tự thân không an toàn. Với code flow, code không phải access token và được bảo vệ bởi các ràng buộc của authorization transaction. Rủi ro phát sinh khi code bị lộ và các biện pháp như PKCE, state, redirect URI validation hoặc xử lý callback bị cấu hình sai.

### `fragment`

Với `response_mode=fragment`, phản hồi được đặt sau dấu `#`, ví dụ:

```text
https://planner.example.test/oidc/callback#id_token=<id_token>&state=<state_value>
```

Trình duyệt không gửi fragment trong HTTP request đến web server. JavaScript phía trang có thể đọc fragment và xử lý token. Cách này từng được dùng trong ứng dụng trình duyệt với Implicit Flow, nhưng token vẫn hiện diện trong môi trường trình duyệt và có thể bị truy cập bởi script độc hại, extension hoặc mã bên thứ ba. Fragment không phải cơ chế bảo vệ token khỏi XSS.

Không chọn fragment chỉ vì nghĩ rằng nó không xuất hiện trong access log máy chủ. Nếu response type trả token trực tiếp qua front channel, token vẫn nằm trong vùng có nhiều thành phần có thể truy cập. Ứng dụng mới nên ưu tiên code flow với PKCE.

### `form_post`

OAuth 2.0 Form Post Response Mode cho phép Authorization Server trả một trang HTML có form tự gửi bằng HTTP POST đến redirect URI. Các tham số phản hồi, như `code` và `state`, được đặt trong phần thân form thay vì query string.

Ví dụ về callback request mà server nhận được:

```http
POST /oidc/callback HTTP/1.1
Host: planner.example.test
Content-Type: application/x-www-form-urlencoded

code=<authorization_code>&state=<state_value>
```

Mode này có thể giảm khả năng code xuất hiện trong URL và một số loại log URL, nhưng không loại bỏ rủi ro rò rỉ. Code vẫn đi qua trình duyệt, có thể xuất hiện trong body logging, công cụ giám sát hoặc bị xử lý sai tại callback. Backend cần tắt ghi log body nhạy cảm, kiểm tra `state`, đổi code qua TLS và bảo vệ callback.

Một điểm vận hành quan trọng là cookie phiên của ứng dụng có thể không được gửi trong cross-site POST tùy thuộc thuộc tính `SameSite` và hành vi trình duyệt. Nếu callback dựa vào cookie để tìm giao dịch đang chờ, cần thiết kế cơ chế tương quan phù hợp, chẳng hạn lưu state transaction độc lập và kiểm tra state một cách an toàn. Không nới lỏng cookie một cách tùy tiện chỉ để callback hoạt động.

## 4. Response mode mặc định và khả năng hỗ trợ

Nếu client không gửi `response_mode`, Authorization Server sử dụng mode mặc định theo response type và đặc tả/profile đang áp dụng. Với code flow thông thường, `query` là cách mặc định phổ biến; các luồng trả token trực tiếp qua front channel thường gắn với `fragment`. Tuy nhiên, không nên dựa vào suy đoán về mặc định của một nhà cung cấp. Hãy kiểm tra tài liệu và cấu hình của Authorization Server.

Client chỉ nên gửi `response_mode` mà Authorization Server hỗ trợ. Một số mode là phần mở rộng hoặc profile riêng; `form_post` cần được cả provider và callback endpoint hỗ trợ. Nếu provider không hỗ trợ mode được yêu cầu, request có thể bị từ chối hoặc xử lý theo quy tắc đặc tả. Không được tự thay đổi callback handler để chấp nhận một kiểu phản hồi không được dự kiến.

## 5. Lựa chọn theo mô hình client

### Ứng dụng web có backend

Web application có backend thường là confidential client. Backend có thể bảo vệ client credential, giữ PKCE verifier và xử lý callback tại máy chủ. Lựa chọn phổ biến:

- `response_type=code`.
- PKCE với `S256`, kể cả khi client là confidential client.
- `response_mode=query` cho callback GET, hoặc `form_post` nếu provider hỗ trợ và backend đã thiết kế callback POST an toàn.
- Đổi code tại token endpoint qua HTTPS, xác minh ID token rồi tạo phiên ứng dụng riêng.

Nếu dùng `form_post`, cần kiểm tra cookie `SameSite`, CSRF và cách lưu trạng thái giao dịch. Không nên chuyển sang form_post chỉ để né log URL nếu hệ thống lại ghi log toàn bộ request body.

### Single Page Application (SPA)

SPA chạy trong trình duyệt là public client và không thể giữ client secret cố định. Lựa chọn phù hợp là Authorization Code Flow với PKCE. Callback thường dùng `query`; SPA phải xử lý callback sớm, xóa tham số code khỏi URL và bảo vệ token khỏi XSS. Có thể cân nhắc mô hình Backend-for-Frontend (BFF) để backend giữ token và trình duyệt chỉ giữ session cookie.

Không dùng Implicit Flow chỉ vì SPA không có backend. Authorization Code + PKCE được thiết kế để hỗ trợ public client và là lựa chọn hiện đại cho ứng dụng trình duyệt.

### Ứng dụng native trên mobile hoặc desktop

Native app thường mở trình duyệt hệ thống để xác thực, sau đó nhận callback qua claimed HTTPS URI, private-use URI scheme hoặc loopback IP redirect theo RFC 8252. Lựa chọn phổ biến:

- `response_type=code`.
- PKCE bắt buộc trong thực hành bảo mật hiện đại.
- Thường dùng `response_mode=query` với redirect URI phù hợp.
- Chỉ dùng response mode khác khi hệ điều hành, thư viện và Authorization Server cùng hỗ trợ, đồng thời callback có thể xử lý an toàn.

Không nhúng client secret vào ứng dụng native. Không nên dùng fragment/implicit để tránh code exchange; PKCE và Authorization Code Flow phù hợp hơn với public client.

### Dịch vụ máy-với-máy

Service-to-service không có người dùng tương tác và thường không dùng authorization endpoint, redirect URI hay response mode. Dịch vụ có thể dùng Client Credentials hoặc workload identity để lấy access token tại token endpoint. Nếu dịch vụ cần hành động thay mặt người dùng, cần một luồng delegated phù hợp thay vì giả lập một callback người dùng.

## 6. Bảng quyết định nhanh

| Mô hình | Response type khuyến nghị | Response mode thường dùng | Ghi chú |
|---|---|---|---|
| Web backend | `code` | `query` hoặc `form_post` | Confidential client; xác thực client ở token endpoint và dùng PKCE. |
| SPA | `code` | `query` | Public client; PKCE, bảo vệ XSS/token hoặc cân nhắc BFF. |
| Mobile/desktop native | `code` | `query` | Public client; system browser, PKCE và redirect URI theo RFC 8252. |
| Service-to-service | Không dùng response type OIDC tương tác | Không dùng response mode | Thường dùng Client Credentials/workload identity. |
| Hệ thống OIDC cũ cần duy trì | Implicit/Hybrid chỉ khi thực sự cần | Theo profile hiện có | Lập kế hoạch chuyển sang code + PKCE; không mở rộng luồng cũ. |

Đây là định hướng kiến trúc chung. Một nhà cung cấp có thể giới hạn response type, response mode hoặc loại client. Luôn kiểm tra metadata, client registration và tài liệu của Authorization Server; không bật thêm response type chỉ để làm cho cấu hình tương thích rộng hơn.

## 7. Ví dụ authorization request

### Authorization Code Flow với query mode

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foidc%2Fcallback&scope=openid%20profile&state=<random_state>&nonce=<random_nonce>&code_challenge=<pkce_challenge>&code_challenge_method=S256&response_mode=query HTTP/1.1
Host: login.example.test
```

Authorization Server sẽ chuyển hướng trình duyệt về callback với `code` và `state` trong query string nếu yêu cầu hợp lệ.

### Authorization Code Flow với form_post mode

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foidc%2Fcallback&scope=openid%20profile&state=<random_state>&nonce=<random_nonce>&code_challenge=<pkce_challenge>&code_challenge_method=S256&response_mode=form_post HTTP/1.1
Host: login.example.test
```

Nếu provider hỗ trợ `form_post`, trình duyệt sẽ gửi phản hồi đến callback bằng HTTP POST. Client vẫn cần kiểm tra state và đổi code với verifier tại token endpoint.

Các giá trị trong ví dụ là placeholder. Ứng dụng cần tạo state, nonce và PKCE verifier ngẫu nhiên cho từng giao dịch, mã hóa tham số đúng quy tắc và dùng thư viện giao thức đã được kiểm chứng.

## 8. Những kiểm tra bảo mật không phụ thuộc response mode

Dù dùng query, fragment hay form_post, client cần giữ các kiểm tra cốt lõi:

1. **Redirect URI:** Authorization Server so khớp với URI đã đăng ký; client chỉ dùng callback đã cấu hình và kiểm soát.
2. **State:** tạo giá trị khó đoán, lưu theo giao dịch và từ chối callback nếu thiếu/sai state theo chính sách.
3. **PKCE:** tạo verifier mới cho từng giao dịch, dùng `S256` và gửi verifier khi đổi code.
4. **Issuer:** ràng buộc phản hồi với Authorization Server dự kiến; dùng issuer identification hoặc redirect URI riêng khi cần chống mix-up.
5. **Nonce OIDC:** khi request có nonce, kiểm tra nonce trong ID token tương ứng.
6. **Authorization code:** chỉ đổi một lần, không ghi log, không để lộ qua analytics hoặc tài nguyên bên thứ ba.
7. **Token validation:** xác minh ID token ở OIDC client và access token ở Resource Server theo đúng audience, issuer, thời hạn và quyền.
8. **Callback hardening:** tránh open redirector, loại bỏ tham số nhạy cảm khỏi URL sau khi xử lý và không cache nội dung nhạy cảm.
9. **Transport:** dùng HTTPS và xác minh chứng thư/hostname của endpoint.
10. **Error handling:** kiểm tra state cả khi callback trả `error`; không tạo phiên ứng dụng nếu xác thực OIDC chưa hoàn tất.

## 9. Lỗi triển khai thường gặp

- **Nhầm `response_type` với `response_mode`:** response type chọn luồng/dữ liệu; response mode chọn cách gửi tham số về callback.
- **Dùng implicit cho SPA vì nghĩ SPA không thể đổi code:** SPA có thể dùng Authorization Code + PKCE mà không cần client secret.
- **Chọn fragment để “giấu” token khỏi server:** fragment không được gửi trong HTTP request, nhưng vẫn có thể bị script và thành phần trong trình duyệt đọc.
- **Chọn form_post rồi bỏ kiểm tra CSRF/state:** form_post chỉ đổi cách vận chuyển; client vẫn phải xác minh giao dịch.
- **Cho rằng form_post không thể làm lộ code:** request body vẫn có thể bị ghi log hoặc thu thập ở proxy và công cụ giám sát.
- **Không kiểm tra SameSite khi callback POST:** cookie phiên có thể không được gửi trong cross-site POST, khiến việc tìm giao dịch đang chờ thất bại hoặc dẫn đến cách xử lý không an toàn.
- **Bật tất cả response type để tương thích:** làm tăng bề mặt tấn công và duy trì các luồng không cần thiết.
- **Dùng Hybrid Flow mà không kiểm tra `c_hash`/`at_hash`:** token/code nhận ở front channel không được liên kết và xác minh đầy đủ.
- **Cho rằng response mode thay thế PKCE hoặc state:** các cơ chế này giải quyết các rủi ro khác nhau và cần được áp dụng đúng mục đích.

## 10. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Code + query, state hợp lệ | Callback nhận code/state; client xác minh state rồi đổi code với PKCE. |
| Code + form_post, provider hỗ trợ | Callback nhận POST; state được xác minh và code được đổi an toàn. |
| Yêu cầu response mode không được hỗ trợ | Authorization Server từ chối theo giao thức; client xử lý lỗi rõ ràng. |
| Callback query bị ghi log | Log không lưu authorization code hoặc state thô. |
| Callback form_post bị ghi body | Hệ thống log loại bỏ code, state và dữ liệu nhạy cảm. |
| State không khớp ở bất kỳ mode nào | Client từ chối callback và không đổi code. |
| PKCE verifier sai | Token endpoint từ chối code exchange. |
| ID token trong implicit/hybrid không hợp lệ | Client từ chối theo quy tắc xác minh OIDC; không tạo phiên. |
| Hybrid response có hash claim sai | Client từ chối phản hồi theo OIDC Core. |
| SPA dùng code + PKCE | Không cần client secret; token được bảo vệ theo mô hình đe dọa trình duyệt. |
| Service-to-service không có người dùng | Không tạo redirect authorization request; dùng grant máy-với-máy phù hợp. |

## 11. Ghi nhớ

`response_type` chọn loại kết quả authorization và xác định luồng OIDC; `response_mode` chọn cách chuyển các tham số phản hồi về redirect URI. Authorization Code Flow dùng `response_type=code` và là lựa chọn phù hợp cho ứng dụng mới, kết hợp PKCE. Implicit Flow trả token trực tiếp qua front channel và không nên dùng cho triển khai mới; Hybrid Flow chỉ nên duy trì khi có yêu cầu cụ thể và kiểm tra đầy đủ các token/hash liên kết. `query`, `fragment` và `form_post` là các cách vận chuyển khác nhau, không thay thế state, PKCE, issuer validation hoặc token validation. Web backend, SPA và native app thường nên dùng code flow với PKCE; service-to-service không cần response type hay response mode tương tác. Lựa chọn cuối cùng phải phù hợp với loại client, khả năng Authorization Server, callback và chính sách bảo mật của hệ thống.

## Tài liệu chuẩn tham khảo

- OpenID Connect Core 1.0 — Authentication Request, Authorization Code Flow, Implicit Flow và Hybrid Flow.
- OAuth 2.0 Multiple Response Type Encoding Practices — cách biểu diễn nhiều giá trị trong `response_type` và response mode.
- OAuth 2.0 Form Post Response Mode — cơ chế `form_post`.
- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8252 — *OAuth 2.0 for Native Apps*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
