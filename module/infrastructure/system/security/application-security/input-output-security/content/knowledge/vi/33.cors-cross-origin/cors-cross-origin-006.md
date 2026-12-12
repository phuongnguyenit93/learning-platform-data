# Phân biệt CORS với authentication và CSRF

CORS, authentication và CSRF protection giải quyết ba câu hỏi khác nhau trong một ứng dụng web. Authentication xác định request đang đại diện cho ai; authorization quyết định danh tính đó được phép làm gì; CSRF protection ngăn một website khác lợi dụng trình duyệt đã đăng nhập để gửi thao tác ngoài ý muốn; CORS quy định JavaScript chạy ở một origin có được phép đọc response từ origin khác hay không.

Nhầm lẫn ba cơ chế này dễ tạo ra lỗ hổng. CORS không xác thực người gọi và không thay thế authorization. CORS cũng không tự ngăn mọi cross-site request: một số request đơn giản có thể được gửi đi dù trình duyệt không cho JavaScript của trang gọi đọc response. Với endpoint dùng cookie hoặc thông tin xác thực tự động được trình duyệt đính kèm, ứng dụng vẫn cần CSRF protection.

Trong thiết kế kiểm soát dữ liệu vào/ra, hãy dùng CORS để giới hạn browser-based cross-origin access theo allowlist origin; dùng authentication và authorization ở server cho mọi request; và dùng CSRF token hoặc biện pháp tương đương cho thao tác dựa trên credential tự động như cookie. Các lớp này bổ sung cho nhau.

## 1. Same-origin policy và CORS

Trình duyệt áp dụng same-origin policy (SOP) để giới hạn cách một tài liệu hoặc script tương tác với tài nguyên ở origin khác. Origin được xác định bởi bộ ba scheme, host và port. Ví dụ `https://app.example.com` và `https://api.example.com` là hai origin khác nhau; `http://app.example.com` cũng khác `https://app.example.com`.

CORS (Cross-Origin Resource Sharing) là cơ chế dựa trên HTTP response headers cho phép server khai báo origin nào được trình duyệt cấp quyền đọc response. CORS không phải firewall ở server và không phải cơ chế xác thực request. Nó chủ yếu điều khiển quyền truy cập response của script trong browser.

Ví dụ frontend tại `https://app.example.com` gọi API tại `https://api.example.com`. API có thể trả:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

Trình duyệt kiểm tra header này với origin của trang gọi. Nếu response không đáp ứng CORS policy, JavaScript không được phép đọc response; request có thể đã được gửi và server có thể đã thực hiện tác động.

CORS chỉ được thực thi bởi user agent có áp dụng SOP, chủ yếu là trình duyệt. Một chương trình `curl`, backend service hoặc script chạy ngoài browser không tự bị CORS chặn. Vì vậy, không dùng CORS để bảo vệ API khỏi client không tin cậy.

## 2. Authentication: request thuộc về ai?

Authentication (xác thực) kiểm tra danh tính hoặc bằng chứng mà caller cung cấp. Tùy kiến trúc, bằng chứng có thể là:

- Session cookie do server cấp sau khi đăng nhập.
- Bearer access token trong `Authorization` header.
- API key gắn với service/client.
- Mutual TLS certificate hoặc workload identity.
- Chữ ký request hoặc cơ chế xác thực máy với máy.

Sau authentication, server phải thực hiện authorization: kiểm tra principal có quyền truy cập resource, tenant, record và hành động cụ thể hay không. Một request đã xác thực vẫn có thể không được phép đọc invoice của tenant khác hoặc xóa một đối tượng mà người dùng không sở hữu.

CORS không chứng minh danh tính. Header `Origin` do browser gửi trong một số context, nhưng không phải credential và có thể bị client ngoài browser giả mạo. Server không được xem một origin nằm trong allowlist là người dùng đã đăng nhập hoặc có quyền.

Một API cần authentication vẫn phải kiểm tra session/token và quyền trên từng request, kể cả khi request đến từ frontend được CORS cho phép. Ngược lại, request từ origin không nằm trong CORS allowlist vẫn có thể được gửi bằng công cụ ngoài browser; CORS không thay thế access control.

## 3. CSRF: trình duyệt có thể gửi credential tự động

Cross-Site Request Forgery (CSRF) xảy ra khi website do attacker kiểm soát khiến trình duyệt của nạn nhân gửi request đến ứng dụng mà nạn nhân đang đăng nhập. Nếu browser tự động đính kèm credential, server có thể hiểu request là hành động hợp lệ của người dùng.

Ví dụ, người dùng đang đăng nhập `bank.example` bằng session cookie. Họ mở một trang độc hại; trang đó có thể tạo form gửi POST đến endpoint chuyển tiền. Nếu cookie được browser đính kèm và server không kiểm tra CSRF, thao tác có thể được thực hiện dù nạn nhân không chủ động yêu cầu.

CSRF thường liên quan đến credential được browser gửi tự động, đặc biệt cookie session. Các biện pháp chính gồm:

- CSRF token khó đoán, gắn với session hoặc user và được kiểm tra ở server.
- Cookie `SameSite=Lax` hoặc `SameSite=Strict` phù hợp với luồng sản phẩm; `SameSite=None` phải đi cùng `Secure` và cần đánh giá rủi ro.
- Kiểm tra `Origin` và/hoặc `Referer` trên request thay đổi trạng thái như một lớp phòng vệ bổ sung.
- Không dùng GET cho thao tác thay đổi trạng thái.
- Xác nhận lại hoặc yêu cầu re-authentication cho hành động có tác động cao.

CSRF token cần được kiểm tra ở server và không được chấp nhận chỉ vì có mặt. Với synchronizer token, server so khớp token với session; với double-submit cookie, thiết kế phải có ràng buộc chống giả mạo phù hợp, thường dùng cookie được ký hoặc ràng buộc với session.

## 4. Vì sao CORS không thay thế CSRF?

Một nhầm lẫn phổ biến là nghĩ rằng nếu server không cho origin lạ đọc response thì request từ origin đó không thể gây tác động. Điều này sai với các request mà browser có thể gửi mà không cần preflight, ví dụ form submission với content type safelisted.

Một trang khác có thể gửi request đơn giản đến server. Browser có thể không cho script đọc response vì CORS, nhưng server vẫn nhận request và có thể xử lý nó. Nếu cookie session được gửi kèm và server không có CSRF protection, tác động nghiệp vụ vẫn có thể xảy ra.

Ví dụ về request form cross-site có thể được gửi:

~~~html
<form action="https://bank.example/transfer" method="POST">
  <input name="destination" value="attacker-controlled-account">
  <input name="amount" value="100">
  <button type="submit">Continue</button>
</form>
~~~

CORS có thể ngăn script của trang ngoài đọc response, nhưng không phải cơ chế bảo đảm form không được gửi. Server phải xác minh CSRF token/nguồn request và authorization trước khi thực hiện chuyển tiền.

Preflight cũng không phải CSRF token. Preflight có thể ngăn browser gửi một số request không đơn giản khi server không cho phép origin, method hoặc header đó. Tuy nhiên, request đơn giản vẫn có thể được gửi; và API có thể có endpoint hoặc content type khác vẫn nhận request. Không thiết kế CSRF defense dựa trên giả định mọi request độc hại đều sẽ preflight.

## 5. So sánh bốn cơ chế

| Cơ chế | Câu hỏi được trả lời | Thực thi ở đâu? | Không thay thế |
|---|---|---|---|
| Authentication | Caller là ai? | Server hoặc identity provider | Authorization, CSRF, CORS |
| Authorization | Caller được phép làm gì trên resource này? | Server/API/service | Authentication, CSRF, CORS |
| CSRF protection | Request có phải thao tác mà người dùng chủ động khởi tạo trong context đã xác thực không? | Server, kết hợp browser cookie policy | Authentication, authorization, CORS |
| CORS | Script từ origin nào được browser cho phép đọc response? | Browser dựa trên response headers | Authentication, authorization, CSRF |

Một hệ thống an toàn thường cần cả bốn. Ví dụ API dùng session cookie cần authentication, authorization cho từng resource, CSRF protection cho thao tác thay đổi trạng thái và CORS allowlist nếu frontend chạy ở origin khác.

## 6. Simple request và preflight

Browser có thể gửi một số cross-origin request đơn giản mà không gửi preflight trước. Nhóm request safelisted được xác định bởi method, header và một số giá trị `Content-Type` nhất định. Ví dụ thường gặp là GET, HEAD hoặc POST với `application/x-www-form-urlencoded`, `multipart/form-data` hay `text/plain` đáp ứng điều kiện của Fetch standard.

Với request không thuộc nhóm đơn giản, browser thường gửi preflight `OPTIONS` để hỏi server có cho phép origin, method và các header dự kiến hay không. Ví dụ JSON POST hoặc request có header `Authorization` thường cần preflight.

Ví dụ preflight:

~~~http
OPTIONS /api/orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, authorization
~~~

Response cho phép có thể gồm:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
Access-Control-Max-Age: 600
Vary: Origin
~~~

Preflight là cơ chế kiểm tra policy của browser trước khi gửi request thực tế thuộc nhóm cần preflight. Nó không xác thực người dùng và không chứng minh request thực tế có CSRF token. Server vẫn phải xác thực, phân quyền và kiểm tra CSRF cho request thực tế.

## 7. Credentialed CORS và cookie

Khi frontend cần gửi cookie hoặc credential browser-managed đến API cross-origin, client phải bật credentials và server phải cho phép chính xác origin đó:

~~~js
const response = await fetch('https://api.example.com/account', {
  method: 'GET',
  credentials: 'include'
});
~~~

Response tương ứng cần có:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Không thể dùng `Access-Control-Allow-Origin: *` cho response credentialed. Server phải trả origin cụ thể được cho phép; nếu origin được chọn động từ allowlist, thêm `Vary: Origin` để cache không dùng response CORS của một origin cho origin khác.

CORS credential permission không bảo đảm cookie chắc chắn được gửi. Cookie vẫn chịu các quy tắc `SameSite`, `Secure`, domain/path, expiry và chính sách third-party cookie của browser. `credentials: 'include'` chỉ yêu cầu fetch dùng credential theo policy; nó không bỏ qua cookie restrictions.

Nếu frontend và API thật sự cross-site, cookie thường cần `SameSite=None; Secure`, nhưng điều này mở rộng điều kiện browser có thể gửi cookie và làm CSRF defense càng quan trọng. Đánh giá hỗ trợ third-party cookie của browser và cân nhắc kiến trúc same-site/BFF nếu phù hợp.

## 8. Bearer token và CSRF

Một API dùng bearer token do frontend chủ động đặt trong `Authorization` header thường ít chịu kiểu CSRF dựa trên cookie tự động hơn, vì website ngoài không thể tự đọc token của origin khác và form HTML không thể tùy ý đặt header đó. Request có `Authorization` thường cần preflight khi cross-origin.

Tuy vậy, không kết luận rằng mọi API bearer-token đều miễn nhiễm CSRF. Nếu token được lưu trong cookie, browser vẫn có thể gửi tự động. Nếu ứng dụng tự động lấy token từ một nơi browser-managed rồi gắn vào request, cần phân tích cách token được cấp và sử dụng. XSS trên origin hợp lệ cũng có thể thực hiện request bằng token mà trang đang giữ.

Không lưu access token nhạy cảm trong nơi JavaScript không đáng tin có thể đọc nếu kiến trúc cho phép lựa chọn an toàn hơn. BFF hoặc session cookie HttpOnly có thể giảm việc lộ token cho JavaScript, nhưng khi dùng cookie thì vẫn cần CSRF protection. Mọi API vẫn cần authentication và authorization bất kể token được truyền theo cách nào.

## 9. Cấu hình CORS bằng allowlist chính xác

Origin gồm scheme, host và port; không có path. Hãy so khớp origin chính xác từ cấu hình, không dùng `includes`, `endsWith` thiếu ranh giới hoặc wildcard domain rộng.

Ví dụ cấu hình Express minh họa:

~~~js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

app.use('/api', (req, res, next) => {
  const origin = req.get('Origin');
  const allowed = origin && allowedOrigins.has(origin);
  const allowedMethods = new Set(['GET', 'POST', 'PUT', 'DELETE']);
  const allowedHeaders = new Set(['content-type', 'authorization', 'x-csrf-token']);

  if (origin) res.vary('Origin');
  if (allowed) {
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Access-Control-Allow-Credentials', 'true');
  }

  if (req.method === 'OPTIONS' && req.get('Access-Control-Request-Method')) {
    const requestedMethod = req.get('Access-Control-Request-Method').toUpperCase();
    const requestedHeaders = (req.get('Access-Control-Request-Headers') ?? '')
      .split(',')
      .map((header) => header.trim().toLowerCase())
      .filter(Boolean);

    if (!allowed || !allowedMethods.has(requestedMethod) ||
        requestedHeaders.some((header) => !allowedHeaders.has(header))) {
      return res.sendStatus(403);
    }

    res.setHeader('Access-Control-Allow-Methods', [...allowedMethods].join(', '));
    res.setHeader('Access-Control-Allow-Headers', [...allowedHeaders].join(', '));
    res.setHeader('Access-Control-Max-Age', '600');
    return res.sendStatus(204);
  }

  next();
});
~~~

Đây là ví dụ policy cho API cần credential từ hai frontend cụ thể. Trong triển khai thực tế, đặt middleware CORS trước authentication middleware để preflight `OPTIONS` không bị yêu cầu session/token như request nghiệp vụ; vẫn phải xác thực và authorization trên request thực tế. Nếu origin không được phép, response không có CORS permission; với request đơn giản, server vẫn cần CSRF protection vì request có thể đã tới handler.

Nếu chỉ phục vụ tài nguyên công khai không có credential, có thể dùng `Access-Control-Allow-Origin: *` theo chủ đích. Không kết hợp wildcard với `Access-Control-Allow-Credentials: true`. Chỉ cho phép method/header thực sự cần; không phản chiếu mọi giá trị `Access-Control-Request-Headers` từ client.

Origin `null` có thể xuất hiện từ sandboxed document, `file:` hoặc một số opaque origin. Không thêm `null` vào allowlist trừ khi có use case được đánh giá rõ; nhiều website không liên quan có thể tạo context có origin null.

## 10. CORS không phải server-side access control

CORS không chặn `curl`, mobile app, server-to-server client hoặc script chạy ngoài browser. Các client đó có thể gửi header `Origin` giả hoặc không gửi header này. Vì vậy:

- Không dùng CORS allowlist để quyết định user/tenant được phép truy cập dữ liệu.
- Không bỏ authentication vì request đến từ origin tin cậy.
- Không bỏ authorization vì browser đã cho phép JavaScript đọc response.
- Không coi request thiếu `Origin` là request nội bộ đáng tin.
- Không dùng CORS để kiểm soát truy cập filesystem, database hoặc service-to-service.

Nếu cần bảo vệ API nội bộ, dùng network policy, service identity, mTLS, token, authorization policy và rate limiting theo kiến trúc. CORS chỉ điều khiển browser cross-origin access.

## 11. CSRF token, SameSite và kiểm tra Origin

Với ứng dụng dùng cookie session, chọn một chiến lược CSRF phù hợp:

### Synchronizer token

Server tạo token gắn với session và cung cấp cho frontend qua HTML hoặc endpoint được bảo vệ. Frontend gửi token trong custom header hoặc field theo hợp đồng; server so khớp với token của session trước khi xử lý thao tác thay đổi trạng thái.

~~~js
await fetch('/api/profile/email', {
  method: 'POST',
  credentials: 'same-origin',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken
  },
  body: JSON.stringify({ email: newEmail })
});
~~~

Server phải kiểm tra token, session, quyền thay đổi email và validate email. CORS không thay thế bất kỳ bước nào trong số đó.

### SameSite cookie

`SameSite=Lax` thường giảm việc cookie được gửi trong một số cross-site subrequest; `Strict` chặt hơn nhưng có thể ảnh hưởng luồng điều hướng; `None` cho phép cross-site cookie trong điều kiện browser cho phép và phải đi cùng `Secure`. SameSite là defense-in-depth, không thay thế CSRF token trong mọi kiến trúc.

Cần phân biệt site với origin: hai subdomain có thể khác origin nhưng vẫn cùng site theo khái niệm schemeful site. Vì vậy SameSite không phải allowlist origin và không thay thế CORS.

### Origin/Referer validation

Với endpoint thay đổi trạng thái, server có thể kiểm tra `Origin` khớp chính xác với origin ứng dụng đã cấu hình; khi header không có, chính sách có thể kiểm tra `Referer` theo quy tắc được định nghĩa. Từ chối origin lạ là lớp bổ sung hữu ích, nhưng không dùng Origin làm authentication vì client ngoài browser có thể giả mạo header này.

## 12. GET không nên thay đổi trạng thái

GET, HEAD và các method được thiết kế an toàn không nên tạo thay đổi nghiệp vụ. Nếu một endpoint dùng GET để xóa record, đổi email, chuyển tiền hoặc đăng xuất, nó có thể bị kích hoạt bởi link, image, prefetch, crawler hoặc trang khác.

Dùng POST, PUT, PATCH hoặc DELETE cho thao tác thay đổi trạng thái theo semantics API; vẫn kiểm tra CSRF nếu credential được browser gửi tự động. Việc dùng method không phải GET tự nó không chống CSRF.

Không dùng CORS như lý do để cho phép GET thực hiện side effect với giả định script ngoài không đọc được response. Request vẫn có thể được gửi và server vẫn có thể thay đổi dữ liệu.

## 13. Expose headers và cache behavior

CORS có thể cho phép browser đọc một số response headers thông qua `Access-Control-Expose-Headers`. Chỉ expose header cần thiết, ví dụ `X-Request-Id` hoặc `Content-Disposition` khi frontend thật sự cần. Không expose session token, internal trace hoặc header chứa dữ liệu nhạy cảm.

Nếu response chọn `Access-Control-Allow-Origin` dựa trên request origin, thêm `Vary: Origin` để cache phân biệt response theo origin. Với response cá nhân hóa hoặc chứa credential, cấu hình `Cache-Control` phù hợp; CORS headers không tự ngăn shared cache lưu nội dung nhạy cảm.

Preflight cache qua `Access-Control-Max-Age` chỉ lưu kết quả policy trong browser theo giới hạn trình duyệt. Khi thay đổi allowlist, cân nhắc thời gian cache và hành vi client; không dùng preflight cache như cơ chế thu hồi authorization.

## 14. Lỗi cấu hình thường gặp

| Cách làm sai | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Nghĩ CORS là authentication | Origin được phép có thể vẫn là caller chưa xác thực | Xác thực token/session ở server |
| Nghĩ CORS ngăn mọi request cross-site | Simple request có thể gửi dù response bị browser chặn đọc | CSRF token, SameSite và Origin validation |
| Dùng CORS thay authorization | User đã đăng nhập có thể truy cập resource ngoài quyền | Kiểm tra quyền theo resource/tenant |
| Phản chiếu mọi Origin | Website bất kỳ có thể được browser cho đọc response | Exact origin allowlist |
| Dùng `*` cùng credentials | Browser không chấp nhận credentialed CORS response theo policy này | Trả origin cụ thể và `Access-Control-Allow-Credentials: true` |
| Dùng `includes('example.com')` | Host giả có thể vượt kiểm tra substring | Parse/so khớp origin chính xác |
| Cho phép `Origin: null` rộng rãi | Opaque origins không mong muốn được cấp quyền | Từ chối mặc định, chỉ mở ngoại lệ có đánh giá |
| Bỏ CSRF vì request JSON cần preflight | Endpoint khác hoặc request đơn giản vẫn có thể gây side effect | Bảo vệ mọi state-changing endpoint dựa trên cookie |
| Chỉ kiểm tra Origin như danh tính | Client ngoài browser có thể giả mạo header | Dùng authentication độc lập |
| Cho GET thay đổi dữ liệu | Link hoặc resource load có thể kích hoạt hành động | Dùng method phù hợp và CSRF protection |
| Quên `Vary: Origin` khi chọn origin động | Shared cache có thể phục vụ response với CORS header sai | Thêm `Vary: Origin` và cache policy phù hợp |

## 15. Kiểm thử CORS, authentication và CSRF

Kiểm thử từng cơ chế độc lập và theo các tổ hợp:

- Origin allowlist hợp lệ: browser đọc được response theo policy.
- Origin lạ: browser không đọc được response; server vẫn áp dụng authentication, authorization và CSRF theo endpoint.
- Request không có Origin: server không coi đó là danh tính tin cậy và vẫn kiểm tra credential.
- Preflight OPTIONS với method/header hợp lệ và không hợp lệ.
- Credentialed CORS với origin cụ thể; xác nhận wildcard không được dùng cùng credentials.
- Cookie SameSite, Secure, HttpOnly, domain/path và hành vi browser thực tế.
- Request thay đổi trạng thái thiếu CSRF token, token sai, token hết hạn và token thuộc session khác.
- Cross-site form POST với content type safelisted; xác nhận server từ chối khi thiếu CSRF.
- Bearer token thiếu, sai, hết hạn và principal không có quyền trên resource.
- Origin `null`, port khác, scheme khác, subdomain khác và hostname giả.
- Cache response theo nhiều origin và xác minh `Vary: Origin`.
- Client ngoài browser gửi Origin giả; xác nhận CORS không được dùng làm authorization.

Dùng browser integration test để quan sát CORS enforcement, nhưng cũng kiểm tra server-side log và state để xác nhận request không được phép không tạo side effect. Một lỗi CORS hiển thị trong console không chứng minh server chưa xử lý request.

## 16. Checklist triển khai

- [ ] Phân biệt rõ authentication, authorization, CSRF protection và CORS trong threat model.
- [ ] Xác thực session/token ở server cho mọi endpoint cần bảo vệ.
- [ ] Kiểm tra quyền theo resource, tenant và hành động; không dựa vào origin.
- [ ] Cấu hình CORS bằng exact origin allowlist gồm scheme, host và port.
- [ ] Không phản chiếu Origin tùy ý; từ chối `null` mặc định trừ use case đã đánh giá.
- [ ] Với credentialed CORS, trả origin cụ thể và `Access-Control-Allow-Credentials: true`; không dùng wildcard.
- [ ] Thêm `Vary: Origin` khi response chọn allow-origin động.
- [ ] Chỉ cho phép method/header cần thiết và xử lý preflight OPTIONS trước middleware yêu cầu session.
- [ ] Dùng CSRF token cho state-changing request dựa trên cookie; kết hợp SameSite và Origin/Referer validation.
- [ ] Không cho GET/HEAD thực hiện thay đổi trạng thái nghiệp vụ.
- [ ] Không xem preflight hoặc custom header là CSRF defense đầy đủ.
- [ ] Giới hạn exposed headers và cấu hình cache cho response cá nhân hóa.
- [ ] Kiểm thử simple request, preflight, credentialed CORS, CSRF token, browser cookie behavior và client ngoài browser.
- [ ] Xác minh server không tạo side effect khi CSRF/authentication/authorization thất bại.

CORS quyết định browser có cho script ở origin khác đọc response hay không; authentication xác định caller là ai; authorization xác định caller được phép làm gì; CSRF protection ngăn trình duyệt gửi thao tác ngoài ý muốn bằng credential tự động. Hãy triển khai từng cơ chế đúng ranh giới và kiểm thử độc lập. Không có CORS policy nào thay thế việc xác thực, phân quyền hoặc xác minh CSRF ở server.
