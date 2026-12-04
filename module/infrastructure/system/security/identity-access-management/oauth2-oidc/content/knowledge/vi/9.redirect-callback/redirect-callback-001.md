# Đăng ký và so khớp redirect URI theo quy tắc áp dụng

`redirect_uri` xác định địa chỉ mà Authorization Server chuyển trình duyệt hoặc user-agent trở lại sau khi xử lý authorization request. Trong Authorization Code Flow, phản hồi chuyển hướng thường mang authorization code và `state`; vì vậy redirect URI là một ranh giới bảo mật quan trọng. Client phải đăng ký trước các địa chỉ callback được phép, còn Authorization Server phải kiểm tra địa chỉ trong từng yêu cầu theo quy tắc của giao thức và loại ứng dụng. Một callback sai có thể khiến authorization code hoặc thông tin phản hồi bị gửi đến hệ thống do kẻ tấn công kiểm soát.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Redirect URI là gì?

Redirect URI (còn gọi là redirection URI hoặc callback URI) là URI của client dùng để nhận phản hồi từ Authorization Server. Client đăng ký URI này trong client registration. Khi khởi tạo authorization request, client gửi tham số `redirect_uri`; Authorization Server xác minh nó thuộc tập URI đã đăng ký trước khi chuyển trình duyệt về địa chỉ đó.

Ví dụ, một ứng dụng web đăng ký callback:

```text
https://planner.example.test/oauth/callback
```

Khi người dùng chấp thuận quyền, Authorization Server có thể chuyển trình duyệt đến:

```text
https://planner.example.test/oauth/callback?code=<authorization_code>&state=<state_value>
```

URI đăng ký là địa chỉ callback cơ sở. Các tham số phản hồi như `code`, `state` hoặc `error` được thêm theo response mode; chúng không phải là URI callback mới cần đăng ký riêng cho từng giao dịch.

Redirect URI trả lời câu hỏi “phản hồi được gửi về đâu?”. Nó không chứng minh người dùng là ai, không cấp quyền truy cập API và không thay thế các biện pháp kiểm tra callback. Client vẫn phải kiểm tra `state`, dùng PKCE cho Authorization Code và xác minh phản hồi theo profile OAuth/OIDC.

## 2. Vì sao phải đăng ký trước và so khớp chặt chẽ?

Authorization code là mã ngắn hạn được dùng để đổi lấy token. Nếu Authorization Server chuyển code đến một URI do kẻ tấn công kiểm soát, kẻ tấn công có thể tìm cách đổi code hoặc lợi dụng nó trong một giao dịch khác. PKCE làm cho việc đánh cắp riêng authorization code khó bị khai thác hơn, nhưng không biến việc chuyển code đến sai đích thành an toàn.

Đăng ký trước redirect URI giúp Authorization Server giới hạn điểm nhận phản hồi vào các địa chỉ đã được chủ sở hữu client xác nhận. So khớp chặt chẽ giúp ngăn client tự ý cung cấp một địa chỉ tùy ý tại thời điểm yêu cầu.

Một số kiểu tấn công liên quan gồm:

- **Open redirector:** callback hoặc một endpoint chuyển tiếp chấp nhận URL đích tùy ý rồi chuyển trình duyệt đến website khác.
- **Redirect URI manipulation:** kẻ tấn công thay hostname, scheme, port hoặc path để đưa phản hồi đến máy chủ của mình.
- **Authorization code leakage:** code xuất hiện trong URL, lịch sử trình duyệt, log, analytics, header Referer hoặc trang có tài nguyên bên thứ ba.
- **Client mix-up:** phản hồi từ một Authorization Server bị nhầm là phản hồi của issuer khác khi client không ràng buộc đúng giao dịch và issuer.
- **Callback confusion:** nhiều ứng dụng hoặc môi trường dùng chung callback khiến phản hồi bị xử lý nhầm ngữ cảnh.

## 3. Quy tắc so khớp redirect URI

### So khớp chính xác là nguyên tắc chung

RFC 6749 yêu cầu Authorization Server so sánh `redirect_uri` trong authorization request với URI đã đăng ký bằng phép so sánh chuỗi đơn giản khi URI đã được đăng ký đầy đủ. RFC 9700 tiếp tục khuyến nghị so khớp chính xác. OpenID Connect Core cũng yêu cầu giá trị `redirect_uri` trong Authentication Request khớp với URI đã đăng ký theo quy tắc của OIDC.

Trong thực tế, nên coi URI đã đăng ký là một giá trị hoàn chỉnh và chỉ chấp nhận đúng giá trị đó. Ví dụ:

| URI đã đăng ký | URI trong request | Kết quả theo so khớp chính xác |
|---|---|---|
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/oauth/callback` | Chấp nhận. |
| `https://planner.example.test/oauth/callback` | `http://planner.example.test/oauth/callback` | Từ chối: scheme khác. |
| `https://planner.example.test/oauth/callback` | `https://evil.example.test/oauth/callback` | Từ chối: hostname khác. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test:8443/oauth/callback` | Từ chối: port khác. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/oauth/other` | Từ chối: path khác. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/oauth/callback/` | Từ chối: dấu `/` cuối khác. |
| `https://planner.example.test/oauth/callback` | `https://planner.example.test/OAuth/callback` | Từ chối: path khác chữ hoa/thường. |

Đừng tự chuẩn hóa URI theo suy đoán trước khi so sánh, chẳng hạn tự bỏ dấu `/` cuối, đổi scheme, giải mã phần trăm hoặc coi các hostname có vẻ tương đương là cùng một địa chỉ. Quy tắc so khớp phải tuân theo giao thức và chính sách cụ thể của Authorization Server. Với cấu hình đăng ký thông thường, dùng đúng chuỗi URI đã được phê duyệt trong request.

### Không dùng wildcard tùy tiện

Tránh đăng ký những mẫu rộng như:

```text
https://*.example.test/*
https://planner.example.test/*
https://planner.example.test/callback?next=*
```

Wildcard có thể cho phép một subdomain, path hoặc tham số ngoài dự kiến nhận authorization response. Nếu một nhà cung cấp có cơ chế pattern riêng, chỉ sử dụng khi đặc tả của nhà cung cấp nêu rõ quy tắc, ràng buộc quyền sở hữu và cách chống open redirect. Thiết kế mặc định nên là danh sách URI đầy đủ, cụ thể, có thể kiểm tra và kiểm toán.

### Fragment không được dùng trong redirect URI

RFC 6749 quy định redirect URI không được chứa URI fragment. Ví dụ sau không phù hợp:

```text
https://planner.example.test/oauth/callback#token-handler
```

Fragment không được gửi đến máy chủ trong HTTP request như path/query thông thường và có thể gây hành vi xử lý khác nhau giữa trình duyệt, router và client. Không dùng fragment để chọn callback hoặc truyền thông tin xác thực trong redirect URI.

### Query component tĩnh

Redirect URI có thể có query component tĩnh nếu Authorization Server và profile triển khai hỗ trợ, nhưng nó phải được đăng ký và so khớp đúng theo quy tắc. Không dùng tham số query để biến callback thành một open redirect, ví dụ `?next=https://destination.example`. Phản hồi authorization có thể bổ sung tham số giao thức; client phải xử lý đúng cách mà không làm mất hoặc ghi đè tham số đã đăng ký ngoài dự kiến.

## 4. Ngoại lệ dành cho ứng dụng native

Ứng dụng native (mobile hoặc desktop) có một số cách nhận callback khác ứng dụng web. RFC 8252 định nghĩa các loại redirect URI phù hợp và một ngoại lệ quan trọng cho loopback redirect.

### Loopback IP redirect

Ứng dụng native có thể mở một HTTP listener tạm thời trên loopback interface của chính thiết bị, sau đó mở trình duyệt hệ thống để thực hiện Authorization Code Flow. Redirect URI thường dùng địa chỉ IP loopback như:

```text
http://127.0.0.1:51004/oauth/callback
http://[::1]:51004/oauth/callback
```

Vì ứng dụng có thể chọn port trống tại thời điểm chạy, RFC 8252 yêu cầu Authorization Server cho phép port thay đổi đối với loopback IP redirect URI theo quy tắc của đặc tả. Ngoại lệ này chỉ áp dụng cho port của loopback IP URI; không mở rộng thành wildcard port cho hostname công khai hoặc cho ứng dụng web thông thường.

Các điểm cần giữ:

- Dùng IP literal loopback `127.0.0.1` hoặc `[::1]` theo profile, thay vì dựa vào hostname `localhost` có thể được phân giải khác nhau.
- Listener chỉ bind vào loopback interface, không lắng nghe trên địa chỉ mạng LAN hoặc interface công khai.
- Dùng port ngẫu nhiên/động phù hợp, chỉ nhận phản hồi trong giao dịch đang chờ và tắt listener sau khi hoàn tất.
- Dùng PKCE và `state`; việc callback về loopback không tự bảo vệ authorization code.
- Không áp dụng ngoại lệ port động cho hostname bên ngoài hoặc redirect URI của ứng dụng web.

### Private-use URI scheme

Ứng dụng native có thể dùng custom URI scheme riêng, thường dựa trên tên miền ngược do tổ chức kiểm soát, ví dụ:

```text
com.example.planner:/oauth2redirect
```

Hệ điều hành định tuyến URI đến ứng dụng đã đăng ký scheme. Tuy nhiên, custom scheme có thể bị ứng dụng khác đăng ký trùng hoặc chiếm quyền xử lý trên một số nền tảng. Do đó, cần dùng scheme có namespace riêng, tránh tên chung như `myapp`, và kết hợp PKCE để giảm rủi ro ứng dụng khác chặn authorization code.

### Claimed HTTPS URI

Native app cũng có thể dùng HTTPS URI đã được liên kết/claim với ứng dụng qua cơ chế xác minh domain của nền tảng, chẳng hạn Universal Links hoặc Android App Links. Ví dụ:

```text
https://login.example.test/mobile/callback
```

Hệ điều hành chỉ chuyển URI đến ứng dụng khi quan hệ giữa domain và ứng dụng được xác minh theo nền tảng. Cần duy trì domain, association file và cấu hình ứng dụng chính xác. Nếu liên kết không được xác minh, URI có thể mở trong trình duyệt hoặc được xử lý theo cách khác; ứng dụng phải xử lý fallback an toàn.

## 5. Đăng ký redirect URI theo loại client

| Loại client | Ví dụ redirect URI | Quy tắc cần chú ý |
|---|---|---|
| Web có backend | `https://app.example.test/oidc/callback` | HTTPS, hostname do tổ chức kiểm soát, path cụ thể, so khớp chính xác. |
| Ứng dụng trình duyệt | Callback HTTPS hoặc mô hình callback do nền tảng hỗ trợ | Public client; dùng Authorization Code + PKCE, bảo vệ state và xử lý callback trong đúng origin. |
| Mobile native với claimed HTTPS | `https://app.example.test/mobile/callback` | Xác minh liên kết domain-app theo hệ điều hành và dùng PKCE. |
| Mobile/desktop với custom scheme | `com.example.app:/oauth2redirect` | Scheme riêng, tránh scheme chung, dùng PKCE để chống interception. |
| Native app với loopback | `http://127.0.0.1:{port}/callback` | Ngoại lệ port động theo RFC 8252; bind loopback, listener tạm thời và PKCE. |

Không dùng HTTP callback công khai cho web production. Ngoại lệ loopback của ứng dụng native là một trường hợp riêng được đặc tả; nó không cho phép callback đến bất kỳ hostname HTTP nào.

## 6. Quy trình đăng ký redirect URI

Khi tạo client registration, chủ sở hữu ứng dụng cần cung cấp callback URI cụ thể cho từng môi trường và loại client. Người quản trị hoặc quy trình tự động cần xác minh:

1. **Chủ sở hữu:** tổ chức hoặc nhóm yêu cầu có kiểm soát domain, ứng dụng hoặc URI scheme tương ứng.
2. **Mục đích:** URI thực sự là endpoint nhận authorization response, không phải URL chuyển tiếp tùy ý.
3. **Scheme:** dùng HTTPS cho web và claimed HTTPS khi phù hợp; chỉ dùng ngoại lệ loopback/custom scheme theo profile native app.
4. **Hostname/domain:** xác minh quyền kiểm soát, tránh subdomain do bên thứ ba hoặc người dùng tự tạo có thể chiếm.
5. **Path:** dùng endpoint callback chuyên biệt; không trỏ đến trang tổng quát có chức năng redirect hoặc xử lý dữ liệu không liên quan.
6. **Port:** cố định cho web; chỉ cho phép thay đổi port trong trường hợp loopback native theo RFC 8252.
7. **Query và fragment:** tránh query động; không chứa fragment; kiểm tra cách provider so khớp URI có query tĩnh.
8. **Môi trường:** đăng ký riêng cho development, staging và production; không để callback thử nghiệm trong client sản xuất nếu không cần.
9. **Kiểm toán:** lưu người yêu cầu, người phê duyệt, thời điểm, lý do và lịch sử thay đổi.

Ví dụ một client web có hai môi trường:

```json
{
  "client_id": "planner-web-prod",
  "redirect_uris": [
    "https://planner.example.test/oauth/callback"
  ]
}
```

```json
{
  "client_id": "planner-web-staging",
  "redirect_uris": [
    "https://planner-staging.example.test/oauth/callback"
  ]
}
```

Tách client theo môi trường giúp giới hạn tác động khi cấu hình hoặc credential của staging bị lộ. Không nên đưa cả callback production và staging vào cùng client nếu không có lý do kiến trúc và kiểm soát rõ ràng.

## 7. So khớp trong authorization request và token request

Trong Authorization Code Flow, client gửi `redirect_uri` tại authorization endpoint. Authorization Server xác minh URI thuộc tập đã đăng ký và gắn code với client cùng redirect URI đã dùng.

Khi client đổi authorization code tại token endpoint, nếu `redirect_uri` đã được gửi trong authorization request thì client phải gửi lại giá trị tương ứng và giá trị này phải giống với URI đã dùng trong request ban đầu. Đây là một phần ràng buộc code với giao dịch ban đầu; không được đổi callback sang một URI khác khi đổi code.

Ví dụ:

```http
GET /authorize?response_type=code&client_id=planner-web&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foauth%2Fcallback&scope=openid%20profile&state=<state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: login.example.test
```

Sau khi nhận code, client gửi token request qua HTTPS:

```http
POST /token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization_code>&redirect_uri=https%3A%2F%2Fplanner.example.test%2Foauth%2Fcallback&client_id=planner-web&code_verifier=<code_verifier>
```

Ví dụ đã rút gọn để dễ đọc. Confidential client còn phải xác thực client bằng phương thức đã đăng ký. Không đưa code verifier, authorization code hoặc client credential vào log hay URL công khai.

## 8. Callback cần xác minh những gì?

So khớp redirect URI tại Authorization Server bảo vệ nơi phản hồi được gửi đến. Khi nhận callback, client vẫn phải xác minh phản hồi thuộc giao dịch mà chính nó đã khởi tạo.

### `state`

Client tạo giá trị `state` khó đoán cho mỗi authorization request, lưu liên kết với giao dịch đang chờ và so khớp giá trị trả về. Nếu `state` thiếu khi client đã yêu cầu, hoặc không khớp, client phải từ chối callback. `state` giúp chống CSRF và liên kết phản hồi với giao dịch; nó không thay thế PKCE hoặc redirect URI validation.

### PKCE

Client tạo `code_verifier` bí mật cho giao dịch và gửi `code_challenge` trong authorization request. Khi đổi code, client gửi verifier. Authorization Server kiểm tra verifier tương ứng với challenge đã nhận. PKCE bảo vệ code nếu nó bị chặn hoặc ứng dụng khác cố nhận callback.

### Issuer và mix-up defense

Nếu client có thể làm việc với nhiều Authorization Server, cần xác định phản hồi đến từ issuer nào. Có thể dùng authorization response issuer parameter theo RFC 9207 khi provider hỗ trợ, hoặc dùng redirect URI riêng cho từng issuer theo hướng dẫn bảo mật. Không chọn token endpoint để đổi code chỉ dựa trên tham số không được tin cậy trong callback.

### OIDC `nonce`

Trong OIDC, client có thể gửi `nonce` để liên kết ID token với authentication request. Khi đã gửi, client phải kiểm tra claim `nonce` trong ID token khớp với giao dịch đang chờ. `nonce` bảo vệ liên kết token với yêu cầu xác thực; nó không thay thế `state`.

### Kiểm tra lỗi và xử lý một lần

Callback có thể mang `error` thay vì `code`. Client vẫn cần kiểm tra `state` và giao dịch trước khi xử lý lỗi. Authorization code chỉ được sử dụng một lần và có thời hạn ngắn. Sau khi xử lý callback, xóa trạng thái giao dịch đã dùng, không xử lý lại code và chuyển người dùng đến URL nội bộ sạch.

## 9. Phòng chống open redirector và rò rỉ authorization response

Một callback có thể được đăng ký chính xác nhưng vẫn không an toàn nếu endpoint đó tự chuyển tiếp người dùng đến URL do request cung cấp. Ví dụ:

```text
https://planner.example.test/oauth/callback?next=https://attacker.example
```

Nếu callback xử lý `next` mà không kiểm tra, Authorization Server đã gửi code đến domain hợp lệ nhưng ứng dụng có thể tiếp tục chuyển trình duyệt đến một domain khác, làm lộ dữ liệu hoặc tạo chuỗi tấn công. Hãy dùng danh sách đích nội bộ cho redirect sau đăng nhập, hoặc chỉ cho phép đường dẫn tương đối đã được xác minh; không dùng URL tuyệt đối do người dùng tự nhập.

Callback nên được thiết kế tối giản:

- Chỉ xử lý phản hồi OAuth/OIDC và chuyển giao dịch đến phần xử lý nội bộ.
- Không tải analytics, quảng cáo, ảnh hoặc script của bên thứ ba trên trang đang chứa authorization code trong URL.
- Tránh ghi toàn bộ query string vào access log, application log, error tracking hoặc hệ thống giám sát.
- Thiết lập chính sách `Referrer-Policy` phù hợp, thường là `no-referrer`, và tránh điều hướng đến trang ngoài trước khi loại bỏ code khỏi URL.
- Dùng `Cache-Control: no-store` cho phản hồi chứa dữ liệu nhạy cảm.
- Sau khi xử lý, chuyển hướng đến URL nội bộ sạch không chứa code, state hoặc lỗi chi tiết.
- Không để callback nhận token qua query string trong các luồng không được thiết kế cho response mode đó.

## 10. Thay đổi và thu hồi redirect URI

Redirect URI có thể thay đổi khi ứng dụng đổi domain, cấu trúc đường dẫn, nhà cung cấp hosting hoặc nền tảng. Đây là thay đổi bảo mật vì nó thay đổi nơi nhận authorization response.

Quy trình thay đổi có kiểm soát:

1. Xác nhận chủ sở hữu kiểm soát domain hoặc URI scheme mới.
2. Kiểm tra callback mới có endpoint xử lý an toàn và không phải open redirector.
3. Đưa URI mới vào registration theo quy trình phê duyệt.
4. Triển khai ứng dụng và kiểm tra authorization request, callback, `state`, PKCE và token exchange ở môi trường phù hợp.
5. Chuyển lưu lượng sang URI mới.
6. Gỡ URI cũ sau khi xác nhận không còn phiên bản ứng dụng hợp lệ sử dụng nó.
7. Ghi audit log và cập nhật hồ sơ chủ sở hữu.

Nếu URI cũ bị chiếm quyền hoặc domain hết quyền kiểm soát, cần gỡ/khóa URI ngay, xem xét authorization code có thể đã bị chuyển hướng, thu hồi grant/token liên quan theo khả năng và điều tra log. Không duy trì URI cũ chỉ để tương thích nếu tổ chức không còn kiểm soát điểm nhận đó.

## 11. Ma trận kiểm thử redirect URI

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| URI trùng chính xác giá trị đăng ký | Authorization Server chấp nhận nếu các điều kiện khác hợp lệ. |
| Khác scheme `https`/`http` | Từ chối, trừ ngoại lệ native loopback được đặc tả. |
| Khác hostname hoặc domain con | Từ chối nếu URI đó chưa được đăng ký riêng. |
| Khác port trên web callback | Từ chối. |
| Port thay đổi trên loopback IP native | Chấp nhận theo ngoại lệ RFC 8252 khi các điều kiện khác phù hợp. |
| Khác path hoặc dấu `/` cuối | Từ chối theo so khớp chính xác. |
| URI chứa fragment | Từ chối. |
| Wildcard không được chính sách cho phép | Từ chối đăng ký hoặc request. |
| Callback chứa `next` trỏ ra ngoài | Callback không chuyển tiếp đến URL ngoài; yêu cầu bị từ chối hoặc chỉ dùng đích nội bộ đã cho phép. |
| Token request dùng redirect URI khác authorization request | Token endpoint từ chối code exchange. |
| Callback có `state` sai | Client từ chối phản hồi và không đổi code. |
| Callback đến từ issuer không mong đợi | Client từ chối hoặc áp dụng mix-up defense đã cấu hình. |
| Callback bị phát lại với cùng code | Code không được dùng lần thứ hai; client không tạo phiên mới. |

## 12. Những lỗi thường gặp

- **Đăng ký wildcard cho tiện:** làm rộng tập điểm nhận code và tăng nguy cơ callback bị chiếm.
- **Cho phép callback HTTP công khai:** làm lộ phản hồi trên mạng; chỉ dùng ngoại lệ loopback native theo RFC 8252.
- **Dùng `localhost` tùy tiện cho native app:** cách phân giải có thể khác; ưu tiên loopback IP literal theo profile.
- **Dùng custom URI scheme chung:** ứng dụng khác có thể đăng ký trùng; dùng namespace riêng và PKCE.
- **Dùng callback làm open redirector:** kẻ tấn công lợi dụng endpoint hợp lệ để chuyển tiếp người dùng đến website ngoài.
- **Không gửi lại redirect URI khi đổi code:** code không được ràng buộc đúng URI ban đầu hoặc token endpoint từ chối request.
- **Cho rằng PKCE thay thế redirect URI validation:** PKCE bảo vệ code verifier; redirect URI vẫn phải được đăng ký và so khớp.
- **Bỏ kiểm tra `state` vì đã có PKCE:** hai cơ chế giải quyết các rủi ro khác nhau và nên được dùng đồng thời.
- **Ghi callback URL đầy đủ vào log:** query string có thể chứa authorization code và state.
- **Dùng chung callback cho mọi issuer mà không phân biệt:** có thể dẫn đến issuer mix-up nếu phản hồi không được ràng buộc rõ.

## 13. Ghi nhớ

Redirect URI là địa chỉ nhận authorization response và phải được đăng ký trước. Quy tắc chung là so khớp chính xác giá trị `redirect_uri` với URI đã đăng ký; không dùng wildcard, open redirector hoặc fragment. Ngoại lệ quan trọng là loopback IP redirect của native app theo RFC 8252, cho phép port động trong phạm vi được đặc tả. Web callback production nên dùng HTTPS; native app có thể dùng claimed HTTPS, private-use URI scheme hoặc loopback theo profile. Khi đổi authorization code, client phải gửi lại redirect URI tương ứng với giao dịch ban đầu. Sau callback, client còn phải kiểm tra `state`, PKCE, issuer và `nonce` khi áp dụng, xử lý code một lần, tránh rò code qua log/referrer và chỉ điều hướng đến đích nội bộ đã kiểm soát.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 3.1.2 về Redirection Endpoint.
- RFC 8252 — *OAuth 2.0 for Native Apps*, các loại redirect URI và loopback redirect.
- RFC 9207 — *OAuth 2.0 Authorization Server Issuer Identification*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, bảo vệ redirect URI và authorization response.
- OpenID Connect Core 1.0 — Authentication Request và redirect URI validation.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
