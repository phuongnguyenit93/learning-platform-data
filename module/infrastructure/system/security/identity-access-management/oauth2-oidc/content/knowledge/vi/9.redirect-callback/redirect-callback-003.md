# Query, fragment và form_post theo response mode

Trong OAuth 2.0 và OpenID Connect (OIDC), Authorization Server trả kết quả của yêu cầu ủy quyền về `redirect_uri` mà client đã đăng ký. Kết quả có thể chứa authorization code, thông tin lỗi, `state` và các tham số khác tùy luồng. **Response mode** quyết định những tham số phản hồi được chuyển về client bằng cách nào: trong query string, trong fragment của URL hay trong phần thân của một HTTP POST.

Ba response mode thường gặp là:

- **`query`:** tham số phản hồi nằm trong phần query của URL callback. Trình duyệt gửi URL này đến callback bằng HTTP GET.
- **`fragment`:** tham số phản hồi nằm sau dấu `#`. Trình duyệt không gửi fragment trong HTTP request đến máy chủ; ứng dụng phía trình duyệt hoặc ứng dụng nhận deep link phải đọc nó.
- **`form_post`:** Authorization Server trả một HTML form được gửi tự động bằng HTTP POST đến callback; tham số nằm trong phần thân form theo kiểu `application/x-www-form-urlencoded`.

Response mode ảnh hưởng cách client nhận phản hồi và những nơi dữ liệu có thể xuất hiện. Nó không thay đổi mục đích của OAuth 2.0/OIDC, không tự cấp thêm scope và không thay thế PKCE, `state`, `nonce` hay việc xác minh token. Khi thiết kế đăng nhập, cần chọn response mode phù hợp với loại client, đồng thời kiểm soát nơi authorization code và các tham số xác thực có thể bị lộ.

## 1. Phân biệt response_type và response_mode

Hai tham số thường xuất hiện cùng nhau nhưng trả lời hai câu hỏi khác nhau:

| Tham số | Câu hỏi | Ví dụ |
|---|---|---|
| `response_type` | Client muốn nhận loại kết quả ủy quyền nào? | `code`, `token`, `id_token`, hoặc tổ hợp được giao thức hỗ trợ. |
| `response_mode` | Các tham số kết quả được chuyển về callback bằng cách nào? | `query`, `fragment`, `form_post`. |

Với Authorization Code Flow, client thường gửi `response_type=code`. Authorization Server trả authorization code về callback. Client sau đó đổi code tại token endpoint để nhận access token và, khi dùng OIDC, có thể nhận ID token. Response mode chỉ quyết định cách code và các tham số liên quan quay về callback.

Ví dụ:

```text
response_type=code&response_mode=query
```

hoặc:

```text
response_type=code&response_mode=form_post
```

Hai yêu cầu trên đều dùng Authorization Code Flow; khác biệt là phản hồi được gửi qua query string hay HTTP POST. Response mode không phải grant type và cũng không quyết định client có được phép dùng một grant hay không.

Trong OIDC, response mode mặc định phụ thuộc `response_type` và quy tắc của OIDC. Với `response_type=code`, cách trả về phổ biến là `query`. Các luồng implicit hoặc hybrid từng dùng `fragment` để trả token hoặc một phần kết quả qua user agent. Client cần kiểm tra khả năng nhà cung cấp công bố trong metadata, chẳng hạn `response_modes_supported`, thay vì giả định mọi OP đều hỗ trợ mọi mode.

## 2. Response mode query

Với `response_mode=query`, Authorization Server chuyển trình duyệt đến callback bằng HTTP GET và đặt các tham số phản hồi trong query string. Một phản hồi Authorization Code có thể trông như sau:

```http
GET /oidc/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj HTTP/1.1
Host: app.example.net
```

Client đọc `code` và `state` từ query string, kiểm tra state rồi gửi code cùng `code_verifier` đến token endpoint. Nếu Authorization Server trả lỗi, callback có thể nhận các tham số như `error`, `error_description`, `error_uri` và `state` thay cho code.

### Ưu điểm và giới hạn

- Phù hợp với callback GET của backend web và được hỗ trợ rộng rãi.
- Dễ xử lý bằng router hoặc web framework thông thường.
- Các tham số nằm trong URL nên có thể xuất hiện trong browser history, access log của web server, reverse proxy, hệ thống analytics, báo cáo lỗi hoặc header `Referer` khi trang callback tải tài nguyên bên ngoài.
- TLS bảo vệ dữ liệu trên đường truyền, nhưng không tự ngăn URL bị lưu ở các hệ thống kết thúc TLS hoặc trong trình duyệt.

Authorization code là thông tin nhạy cảm dù có thời hạn ngắn và chỉ dùng một lần. Nếu code bị lộ, kẻ tấn công có thể thử đổi nó tại token endpoint. PKCE làm giảm đáng kể rủi ro này vì bên đổi code phải có verifier gắn với giao dịch. Client vẫn cần giữ code khỏi log và tránh chuyển tiếp URL callback cho bên thứ ba.

### Kiểm soát khi dùng query

1. Dùng HTTPS và redirect URI đã đăng ký chính xác.
2. Kiểm tra `state` trước khi xử lý code hoặc lỗi; state phải gắn với đúng phiên và giao dịch.
3. Dùng Authorization Code với PKCE S256; không dựa vào việc code khó đoán hoặc chỉ có thời hạn ngắn.
4. Không ghi query string của callback vào log ứng dụng, proxy, analytics hoặc trace nếu trong đó có code/state.
5. Sau khi đọc và xử lý tham số, xóa query nhạy cảm khỏi thanh địa chỉ bằng cơ chế điều hướng lịch sử phù hợp; chỉ làm sau khi đã lưu dữ liệu cần thiết.
6. Trả trang callback tối giản, không tải script, ảnh hoặc nội dung bên thứ ba trước khi làm sạch URL; đặt chính sách `Referrer-Policy` chặt, thường là `no-referrer` cho callback.

Việc xóa URL khỏi thanh địa chỉ không thể xóa các bản ghi đã được tạo trước đó ở proxy, server hoặc trình duyệt. Vì vậy, cần giảm rò rỉ từ đầu tại mọi tầng ghi log.

## 3. Response mode fragment

Với `response_mode=fragment`, tham số phản hồi nằm sau dấu `#` trong URL. Ví dụ:

```text
https://app.example.net/oidc/callback#code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

Trình duyệt không gửi phần fragment trong HTTP request đến máy chủ. Máy chủ nhận request đến `/oidc/callback` nhưng không nhận `code` hay `state` nằm sau dấu `#`. Ứng dụng chạy trong user agent hoặc ứng dụng native nhận deep link phải đọc fragment ở phía client.

### Fragment không được gửi lên server, nhưng không có nghĩa là bí mật tuyệt đối

Không xuất hiện trong access log của server theo cách query string xuất hiện là một khác biệt hữu ích. Tuy nhiên, fragment vẫn có thể bị đọc bởi JavaScript chạy trên trang, tiện ích trình duyệt, mã phân tích, mã độc trên thiết bị hoặc các thành phần có quyền quan sát URL. XSS trên callback page có thể đọc fragment và lấy authorization code hoặc token nếu phản hồi chứa chúng.

Trong các luồng implicit cũ, access token thường được trả trực tiếp trong fragment. Điều này đặt bearer token vào front channel và tăng nguy cơ bị script hoặc thành phần trong trình duyệt lấy cắp. OAuth 2.0 Security Best Current Practice khuyến nghị tránh implicit grant và các kiểu trả access token trực tiếp qua authorization response. Với ứng dụng mới, nên ưu tiên Authorization Code Flow với PKCE; token được lấy qua token endpoint thay vì đưa trực tiếp vào URL.

Fragment cũng có giới hạn kiến trúc: backend callback không thể đọc dữ liệu trong fragment vì trình duyệt không gửi nó. Nếu ứng dụng cần callback xử lý hoàn toàn ở backend, query hoặc form_post thường phù hợp hơn. Nếu dùng fragment cho code trong một client phía trình duyệt, client phải có cơ chế nhận phản hồi và giữ verifier/state an toàn.

### Kiểm soát khi dùng fragment

- Chỉ dùng khi response mode được OP hỗ trợ và kiến trúc client có thể xử lý fragment an toàn.
- Không dùng fragment để nhận access token trực tiếp trong ứng dụng mới; ưu tiên Authorization Code + PKCE.
- Tạo callback page tối giản, tránh script bên thứ ba và phòng vệ XSS nghiêm ngặt.
- Đọc state và đối chiếu với giao dịch đang chờ trước khi xử lý code.
- Làm sạch fragment khỏi URL sau khi đã xử lý; không gửi URL đầy đủ đến analytics hoặc hệ thống báo lỗi.
- Không giả định fragment không thể bị lộ chỉ vì nó không đi vào HTTP request.

## 4. Response mode form_post

Với `response_mode=form_post`, Authorization Server trả một trang HTML chứa form. Trình duyệt tự động gửi form bằng HTTP POST đến callback của client. Các tham số phản hồi nằm trong request body dưới dạng `application/x-www-form-urlencoded`, ví dụ:

```http
POST /oidc/callback HTTP/1.1
Host: app.example.net
Content-Type: application/x-www-form-urlencoded

code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

Đối với OIDC, form post response mode được mô tả trong đặc tả OpenID Connect Form Post Response Mode. Client phải đăng ký và triển khai callback có khả năng nhận POST; một endpoint chỉ xử lý GET sẽ không xử lý được phản hồi này.

### Ưu điểm và giới hạn

- Code và state không nằm trong query string của URL callback, nên giảm khả năng bị ghi vào browser history hoặc access log URL.
- Backend có thể nhận trực tiếp tham số trong body mà không cần JavaScript đọc fragment.
- Request body vẫn có thể bị ghi lại bởi reverse proxy, WAF, middleware, APM hoặc log ứng dụng nếu cấu hình ghi body.
- Callback phải chấp nhận POST đúng định dạng và xử lý form body an toàn.
- Cookie có `SameSite=Lax` thường không được gửi trong điều hướng POST cross-site. Nếu ứng dụng phụ thuộc cookie phiên để tìm giao dịch state, cần thiết kế tương quan giao dịch phù hợp và cấu hình cookie có chủ đích.

### Kiểm soát khi dùng form_post

1. Callback chỉ nhận POST cho response mode này và kiểm tra `Content-Type` dự kiến.
2. Giới hạn kích thước body, số trường và độ dài tham số; từ chối dữ liệu bất thường.
3. Không ghi body callback vào log, trace hoặc công cụ giám sát vì body chứa authorization code và state.
4. Kiểm tra state với giao dịch đã khởi tạo. Nếu cookie phiên không được gửi do SameSite, dùng kho giao dịch phía server hoặc cơ chế correlation an toàn khác; không bỏ kiểm tra state.
5. Dùng PKCE và kiểm tra redirect URI; form_post không thay thế các biện pháp này.
6. Xử lý callback POST như endpoint giao thức riêng; không tắt toàn bộ bảo vệ CSRF của ứng dụng chỉ vì callback nhận POST. Chỉ áp dụng ngoại lệ hẹp khi cần và dựa trên kiểm tra state/PKCE cùng các ràng buộc giao thức.

Form_post giảm rò rỉ qua URL, nhưng không tự chống CSRF, không xác minh token và không bảo vệ code nếu body bị ghi lại hoặc callback bị xâm nhập.

## 5. So sánh ba response mode

| Tiêu chí | `query` | `fragment` | `form_post` |
|---|---|---|---|
| Cách gửi | HTTP GET, tham số trong query URL. | Fragment sau `#`, không gửi trong HTTP request. | HTTP POST, tham số trong form body. |
| Backend nhận trực tiếp tham số? | Có. | Không. | Có, qua body POST. |
| Có thể xuất hiện trong browser history? | Có thể. | Có thể. | Không nằm trong URL callback, nhưng trình duyệt có thể giữ trạng thái trang/điều hướng theo hành vi riêng. |
| Có thể xuất hiện trong access log URL? | Có, nếu query được ghi. | Không qua request URL vì fragment không được gửi. | Không trong URL, nhưng body có thể bị log. |
| Rủi ro chính | Rò rỉ URL qua log, history, Referer và telemetry. | JavaScript/XSS hoặc thành phần trên thiết bị đọc fragment. | Log request body, xử lý POST và ràng buộc cookie/state. |
| Callback phù hợp | Backend web, callback GET; SPA có thể xử lý route query. | Client phía trình duyệt hoặc deep-link handler biết đọc fragment. | Backend web có endpoint POST và quản lý correlation phù hợp. |
| Khi cân nhắc | Lựa chọn phổ biến, đơn giản cho code flow. | Chỉ khi có nhu cầu và hỗ trợ rõ ràng; tránh trả token front-channel. | Khi muốn tránh đưa response parameters vào URL và callback có thể xử lý POST. |

Không có mode nào loại bỏ mọi rủi ro. `query` thuận tiện nhưng cần kiểm soát URL; `fragment` tránh gửi tham số lên server nhưng đặt chúng trong môi trường user agent; `form_post` tránh URL nhưng cần bảo vệ request body và xử lý cookie/state đúng cách.

## 6. Chọn response mode theo response_type và kiến trúc

Với ứng dụng mới, nền tảng khuyến nghị là Authorization Code Flow với PKCE. Trong luồng này, response mode thường chỉ mang authorization code và state về callback; access token được lấy sau đó qua token endpoint.

| Trường hợp | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Web app có backend | `query` hoặc `form_post` | Backend có thể nhận GET hoặc POST; chọn form_post nếu cần tránh tham số trong URL và có kiểm soát body/cookie phù hợp. |
| SPA dùng Authorization Code + PKCE | Thường `query` theo hỗ trợ của OP; có thể dùng mode khác nếu client và provider hỗ trợ rõ. | SPA có thể đọc callback route và đổi code; cần làm sạch URL, chống XSS và giữ verifier/state. |
| Ứng dụng mobile | Thường dùng callback URI/claimed HTTPS link với Authorization Code + PKCE; query hoặc mode được nền tảng/provider hỗ trợ. | Hệ điều hành chuyển callback về ứng dụng; cần bảo vệ deep link và verifier. |
| Ứng dụng desktop | Authorization Code + PKCE, callback loopback hoặc URI đã đăng ký; query thường dễ xử lý. | Client cần xác minh callback đúng phiên và đúng giao dịch. |
| Service-to-service không có người dùng | Không dùng response mode redirect. | Client Credentials hoặc workload identity không có authorization response qua trình duyệt. |

Không chọn `fragment` chỉ để tránh access log nếu client không có cách nhận fragment an toàn. Cũng không chọn `form_post` chỉ vì nghĩ POST luôn bí mật: body có thể bị log và cookie SameSite có thể ảnh hưởng việc liên kết callback với phiên. Hãy chọn mode mà cả OP và callback client đều hỗ trợ, sau đó đánh giá nơi tham số sẽ đi qua và được lưu lại.

## 7. Xử lý callback an toàn cho mọi response mode

Dù dùng query, fragment hay form_post, client vẫn cần xử lý callback như một ranh giới tin cậy. Các bước cơ bản:

1. **Khớp redirect URI.** Chỉ dùng redirect URI đã đăng ký chính xác; tránh wildcard rộng, open redirect và chuyển tiếp đến URL do người dùng kiểm soát.
2. **Tìm đúng giao dịch đang chờ.** Dùng state ngẫu nhiên để liên kết phản hồi với giao dịch đã khởi tạo; mỗi giao dịch có state riêng và dùng một lần.
3. **Kiểm tra lỗi trước khi tiếp tục.** Nếu response có `error`, xử lý an toàn và vẫn xác minh state; không coi mọi callback có tham số là thành công.
4. **Đổi authorization code.** Gửi code đến token endpoint cùng verifier PKCE và xác thực confidential client nếu áp dụng.
5. **Xác minh OIDC response.** Nếu nhận ID token, kiểm tra chữ ký, issuer, audience, thời hạn và nonce theo OIDC trước khi tạo phiên đăng nhập.
6. **Dọn dữ liệu tạm.** Xóa state, nonce và verifier sau khi giao dịch hoàn tất; không để code hoặc token trong log, URL hoặc telemetry.
7. **Tạo phiên ứng dụng an toàn.** Xoay session ID sau đăng nhập, dùng cookie `Secure`, `HttpOnly` và `SameSite` phù hợp; bảo vệ các thao tác thay đổi trạng thái khỏi CSRF.

Nếu Authorization Server hỗ trợ tham số phản hồi `iss` theo RFC 9207, client nên kiểm tra giá trị này với issuer đang thực hiện giao dịch để giảm nguy cơ authorization server mix-up. Metadata và cấu hình issuer phải đến từ nguồn tin cậy.

### Không xử lý callback như một URL điều hướng thông thường

Callback không nên nhận URL đích tùy ý rồi chuyển tiếp người dùng sau đăng nhập. Nếu ứng dụng cần đưa người dùng về trang ban đầu, hãy lưu một route nội bộ đã được kiểm tra hoặc mã tham chiếu trong giao dịch state. Không đưa URL ngoài vào state rồi chuyển hướng mà không kiểm tra, vì điều đó có thể tạo open redirect và làm lộ code.

Callback cũng không nên tải nội dung bên thứ ba trước khi làm sạch tham số. Script phân tích, pixel theo dõi hoặc widget ngoài có thể quan sát URL, fragment hoặc dữ liệu trên trang. Hãy giữ callback nhỏ, xử lý tham số ngay và chuyển người dùng sang trang sạch sau khi giao dịch hoàn tất.

## 8. Các kiểu response mode và lỗi bảo mật thường gặp

| Lỗi | Tác động | Phòng vệ |
|---|---|---|
| Ghi query callback vào access log | Authorization code/state có thể bị lộ trong log. | Redact query, tắt log URL nhạy cảm trên callback và dùng PKCE. |
| Tải script bên thứ ba trước khi xử lý fragment | Script có thể đọc code/token từ fragment. | Callback tối giản, CSP phù hợp, không có script ngoài và tránh front-channel token. |
| Coi form_post là bí mật tuyệt đối | Request body có thể bị ghi trong proxy, WAF hoặc APM. | Redact body callback và giới hạn quyền truy cập log. |
| Không xử lý POST callback | Đăng nhập thất bại hoặc middleware xử lý sai phản hồi. | Tạo endpoint POST riêng, xác thực content type và giới hạn body. |
| SameSite cookie làm mất correlation | Callback POST không có cookie phiên nên client không tìm được giao dịch. | Dùng server-side transaction store hoặc cấu hình cookie/correlation phù hợp; luôn xác minh state. |
| Bỏ state vì dùng PKCE | Phản hồi có thể bị ghép sai giao dịch trong các mô hình tấn công khác. | Tạo và xác minh state; dùng PKCE như lớp bảo vệ bổ sung. |
| Dùng implicit để nhận token trong fragment | Access token đi qua front channel và dễ bị lộ trong môi trường trình duyệt. | Dùng Authorization Code + PKCE và lấy token qua token endpoint. |
| Không xác minh issuer/nonce của OIDC | Phản hồi hoặc ID token từ giao dịch/issuer khác có thể bị chấp nhận. | Kiểm tra issuer, audience, nonce và tham số `iss` nếu hỗ trợ. |
| Callback cho phép redirect tiếp đến URL tùy ý | Có thể trở thành open redirect và làm rò rỉ code. | Chỉ chuyển hướng đến route nội bộ đã được xác minh. |
| Dùng một callback cho nhiều issuer mà không phân biệt giao dịch | Có thể nhầm phản hồi giữa các Authorization Server. | Gắn issuer dự kiến với state và kiểm tra `iss` theo cấu hình. |

## 9. Ví dụ: cùng một Authorization Code Flow với ba mode

Giả sử ứng dụng web có backend yêu cầu scope `openid profile tasks.read`. Client tạo state, nonce và PKCE verifier/challenge rồi gửi authorization request với `response_type=code`.

**Nếu dùng query**, trình duyệt gọi:

```text
GET https://app.example.net/oidc/callback?code=...&state=...
```

Backend đọc code/state từ query, kiểm tra state, đổi code cùng verifier tại token endpoint và xác minh ID token. Backend cần tránh ghi query vào access log và làm sạch URL sau xử lý.

**Nếu dùng fragment**, trình duyệt điều hướng đến:

```text
https://app.example.net/oidc/callback#code=...&state=...
```

Backend chỉ nhận request đến `/oidc/callback`; fragment được ứng dụng phía trình duyệt đọc. Nếu kiến trúc cần backend đổi code, SPA phải gửi code về backend qua một kênh bảo vệ phù hợp hoặc chọn response mode mà backend nhận trực tiếp. Không để JavaScript bên thứ ba đọc fragment.

**Nếu dùng form_post**, trình duyệt gửi form POST đến `/oidc/callback` với `code` và `state` trong body. Backend đọc form, tìm giao dịch tương ứng, xác minh state rồi đổi code cùng verifier. Backend cần bảo đảm middleware không log body và cơ chế cookie/correlation vẫn hoạt động với cross-site POST.

Trong cả ba trường hợp, client vẫn dùng Authorization Code Flow với PKCE. Khác biệt chỉ nằm ở cách callback nhận code và state. Sau khi đổi code, client xác minh ID token theo OIDC, tạo phiên và loại bỏ dữ liệu giao dịch tạm thời.

## 10. Kiểm thử callback và response mode

Khi kiểm thử tích hợp, cần bao gồm cả đường đi thành công và các phản hồi lỗi:

- `query`: callback GET đọc đúng code/state; query bị ghi log phải được che; state sai hoặc thiếu phải bị từ chối.
- `fragment`: server không nhận fragment; client parse đúng tham số; URL được làm sạch; script ngoài không thể đọc dữ liệu nhạy cảm.
- `form_post`: callback POST đọc form body; GET không được xử lý như form_post; content type và kích thước body được kiểm tra; log không lưu body.
- Tất cả mode: redirect URI sai bị từ chối; code dùng một lần; PKCE verifier sai bị từ chối; state không khớp bị từ chối; lỗi `access_denied` được xử lý an toàn.
- OIDC: nonce không khớp, issuer sai, audience sai, chữ ký sai hoặc ID token hết hạn đều phải bị từ chối.
- Giao dịch đồng thời: hai tab hoặc hai lần đăng nhập không được dùng chung state/verifier và không được ghép callback của giao dịch này với giao dịch kia.

Nên kiểm tra cấu hình logging ở reverse proxy, WAF, load balancer, web server, application middleware và APM. Chỉ kiểm tra code callback mà bỏ qua các tầng này vẫn có thể để lộ code hoặc token.

## 11. Nguyên tắc cần ghi nhớ

1. `response_type` xác định loại kết quả; `response_mode` xác định cách kết quả được chuyển về callback.
2. `query` gửi tham số qua HTTP GET trong URL; `fragment` nằm sau `#` và không được gửi trong HTTP request; `form_post` gửi tham số trong body POST.
3. Query dễ tích hợp backend nhưng cần kiểm soát URL/log/history/Referer; fragment phù hợp với client đọc ở user agent nhưng phải phòng XSS; form_post cần callback POST và bảo vệ body/correlation.
4. Ưu tiên Authorization Code Flow với PKCE S256; tránh implicit grant và việc trả access token trực tiếp qua front channel.
5. Kiểm tra state cho mọi response mode; kiểm tra nonce và các claim ID token khi dùng OIDC.
6. Dùng redirect URI chính xác, TLS, issuer validation và PKCE; response mode không thay thế bất kỳ kiểm soát nào trong số đó.
7. Không log code, state, token hoặc form body callback; giữ callback tối giản và làm sạch URL sau khi xử lý.
8. Chọn mode dựa trên khả năng của OP, loại client, cách callback được triển khai và nơi tham số có thể bị lưu hoặc quan sát.

Khi lựa chọn response mode, hãy theo dõi đường đi thực tế của `code`, `state` và các tham số OIDC từ Authorization Server qua trình duyệt đến callback. Chọn cách truyền mà client có thể xử lý an toàn, rồi xác minh đầy đủ giao dịch trước khi đổi code và tạo phiên đăng nhập.
