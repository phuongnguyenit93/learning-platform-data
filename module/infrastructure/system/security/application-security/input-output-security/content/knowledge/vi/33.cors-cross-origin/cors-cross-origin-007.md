# Không dùng CORS để thay thế authorization

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **CORS và cross-origin output**. Nội dung phân biệt chính sách chia sẻ tài nguyên giữa các origin (Cross-Origin Resource Sharing - CORS) với xác thực danh tính (authentication) và kiểm tra quyền (authorization). CORS là cơ chế browser dùng để quyết định JavaScript từ một origin có được đọc response của origin khác hay không. Nó không xác minh người gọi là ai, không quyết định người gọi được phép xem hoặc sửa tài nguyên nào, và không thay thế kiểm soát truy cập ở server.

Một API vẫn phải xác thực và authorize từng request, kể cả khi request đến từ origin được CORS cho phép. Ngược lại, request từ origin không được CORS cho phép vẫn có thể đến server trong nhiều trường hợp; browser chỉ hạn chế script đọc response. Nếu nhầm CORS với authorization, ứng dụng có thể để lộ dữ liệu cho client không phải browser, cho request được gửi bằng form hoặc cho người dùng đã đăng nhập nhưng không có quyền trên tài nguyên.

## 1. Origin và same-origin policy

Một origin được xác định bởi bộ ba:

- Scheme, ví dụ `https`.
- Hostname, ví dụ `app.example.test`.
- Port, ví dụ `443`.

Hai URL chỉ cùng origin khi cả ba thành phần này trùng nhau theo quy tắc của browser. Ví dụ `https://app.example.test` và `https://api.example.test` là hai origin khác nhau; `http://app.example.test` và `https://app.example.test` cũng khác origin.

Same-Origin Policy (SOP) là cơ chế nền tảng của browser để giới hạn cách một document hoặc script tương tác với tài nguyên ở origin khác. CORS là cơ chế opt-in để server cho phép browser chia sẻ một số response cross-origin với script gọi request.

CORS thường áp dụng cho các API browser như Fetch và XMLHttpRequest. Nó không phải firewall, không phải bộ lọc request tổng quát và không tự bảo vệ endpoint trước `curl`, ứng dụng mobile, backend service hoặc client HTTP tùy chỉnh.

## 2. CORS thực sự kiểm soát điều gì?

CORS cho browser biết origin nào được phép đọc response cross-origin, với method, request header và credential policy nào. Server thể hiện policy qua các response header như:

- `Access-Control-Allow-Origin`
- `Access-Control-Allow-Methods`
- `Access-Control-Allow-Headers`
- `Access-Control-Allow-Credentials`
- `Access-Control-Expose-Headers`
- `Access-Control-Max-Age`

Khi browser nhận response, nó kiểm tra các header này theo request context. Nếu policy không phù hợp, JavaScript thường không được phép truy cập response; developer tools có thể hiển thị CORS error.

Điều này không có nghĩa server đã từ chối request hoặc bảo vệ dữ liệu. Trong nhiều tình huống, server đã nhận và xử lý request trước khi browser quyết định không cho script đọc response.

| Cơ chế | Câu hỏi nó trả lời | Nơi thực thi chính |
|---|---|---|
| CORS | Script từ origin nào được browser đọc response này? | Browser kiểm tra response header do server gửi. |
| Authentication | Request thuộc về danh tính nào? | Server hoặc identity provider xác minh credential. |
| Authorization | Danh tính này được phép làm hành động nào trên tài nguyên nào? | Server/service kiểm tra policy và resource. |
| CSRF protection | Request dùng credential tự động của browser có thực sự được người dùng/ứng dụng dự định gửi không? | Server và các cơ chế browser như SameSite, token, Origin/Fetch Metadata. |
| Network access control | Hệ thống nào có thể kết nối tới service? | Firewall, gateway, network policy và service mesh. |

Các cơ chế này giải quyết các vấn đề khác nhau. Một hệ thống an toàn thường cần phối hợp chúng.

## 3. Vì sao CORS không phải authorization?

Giả sử API có endpoint:

~~~http
GET /api/accounts/42/statements
~~~

Browser có thể gửi request từ `https://portal.example.test` và server trả:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
~~~

Header đó chỉ nói browser được phép cho script từ origin trên đọc response. Nó không chứng minh người gọi là chủ tài khoản 42. Nếu endpoint không kiểm tra session/token và quyền sở hữu tài khoản, một người dùng khác có thể truy cập dữ liệu bằng cách thay ID, gọi từ backend hoặc dùng HTTP client không áp dụng CORS.

Tương tự, nếu server cho phép origin `https://portal.example.test`, mọi người dùng có thể mở portal đó. Origin không đại diện cho một user cụ thể, role cụ thể hoặc tenant cụ thể. Người dùng đã đăng nhập vào portal vẫn có thể không được quyền đọc mọi tài khoản.

Server cần xác minh:

1. Request có credential hợp lệ không?
2. Danh tính đã xác thực là user/service nào?
3. Tài nguyên thuộc user hoặc tenant nào?
4. Hành động được yêu cầu có được policy cho phép không?
5. Trạng thái hiện tại của tài nguyên có cho phép hành động không?

CORS không trả lời những câu hỏi này.

## 4. Request có thể được gửi dù response không đọc được

Một nhầm lẫn thường gặp là cho rằng CORS chặn mọi request từ origin khác. Thực tế cần phân biệt request đơn giản và request cần preflight.

Với một số request cross-origin đơn giản, browser có thể gửi request tới server rồi mới kiểm tra response header. Nếu CORS không cho phép, script không đọc được response, nhưng request đã có thể được xử lý.

Ví dụ form HTML có thể gửi một POST cross-origin với content type được browser hỗ trợ cho form. Server vẫn nhận request. Nếu endpoint thực hiện chuyển tiền, đổi email hoặc xóa tài nguyên chỉ dựa trên cookie session mà không có CSRF protection, CORS không đủ để ngăn hành động đó.

Với request không đơn giản, browser thường gửi preflight `OPTIONS` trước. Nếu preflight không được chấp nhận, browser không gửi request thực tế theo flow đó. Tuy nhiên, không được dựa vào điều này làm authorization vì:

- Client không phải browser có thể bỏ qua preflight.
- Request đơn giản vẫn có thể được gửi.
- Preflight chỉ kiểm tra policy cross-origin của browser, không xác minh user hoặc quyền tài nguyên.
- Một endpoint có thể được gọi từ mạng nội bộ hoặc một service khác không chịu CORS.

Cách hiểu an toàn là: CORS giới hạn quyền đọc response trong browser; server vẫn phải xử lý request như một yêu cầu không tin cậy.

## 5. Preflight không phải kiểm tra quyền

Preflight là request `OPTIONS` mà browser gửi khi request cross-origin cần kiểm tra trước, thường do method hoặc request header không thuộc nhóm đơn giản.

Ví dụ:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://portal.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Server có thể trả:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Response này chỉ cho browser biết request có thể tiếp tục theo CORS policy. Nó không có nghĩa user đã đăng nhập, có quyền PATCH profile hoặc có quyền sửa profile của account bất kỳ.

Request `OPTIONS` preflight thường không mang credential của request thực tế. Vì vậy, đừng thiết kế preflight như thao tác nghiệp vụ yêu cầu session cookie. Hãy trả policy CORS phù hợp, rồi xác thực và authorize request thực tế khi nó đến. `OPTIONS` cũng không được gây side effect như cập nhật dữ liệu hoặc thay đổi trạng thái.

Server vẫn phải enforce method trên route thực tế. Việc liệt kê `PATCH` trong `Access-Control-Allow-Methods` không tự bật hoặc bảo vệ endpoint PATCH.

## 6. Authentication phải được kiểm tra ở server

Authentication xác minh credential theo cơ chế của ứng dụng, ví dụ session cookie, bearer token, mutual TLS hoặc service identity. CORS không xác thực credential và không biến một origin được allow thành một principal.

Ví dụ API dùng bearer token:

~~~http
GET /api/me HTTP/1.1
Authorization: Bearer <access-token>
Origin: https://portal.example.test
~~~

Server cần kiểm tra chữ ký/issuer/audience/expiry hoặc introspection theo loại token, sau đó tạo principal đã xác thực. Nếu token thiếu, hết hạn hoặc sai audience, server từ chối request bất kể origin có nằm trong allowlist CORS hay không.

Nếu API dùng cookie session, server vẫn phải xác minh session và trạng thái đăng nhập. Cấu hình CORS cho phép credential chỉ quyết định browser có thể chia sẻ credential cross-origin và đọc response trong điều kiện phù hợp; nó không xác minh session có quyền truy cập tài nguyên được yêu cầu.

Không coi các header như `Origin`, `Referer`, `User-Agent` hoặc `X-Requested-With` là bằng chứng authentication. Chúng không thay thế session/token đã được xác minh.

## 7. Authorization phải kiểm tra từng tài nguyên và hành động

Sau authentication, server phải kiểm tra authorization theo resource và action. Không chỉ kiểm tra user có role chung như `user` hoặc `admin`; cần kiểm tra quyền trên tài khoản, tenant, hồ sơ hoặc object cụ thể.

Ví dụ pseudocode:

~~~ts
async function getStatement(request, response) {
  const principal = await authenticate(request);
  if (!principal) {
    return response.status(401).json({ code: "UNAUTHENTICATED" });
  }

  const accountId = parseAccountId(request.params.accountId);
  if (!accountId) {
    return response.status(400).json({ code: "INVALID_ACCOUNT_ID" });
  }

  const allowed = await authorization.can(
    principal,
    "account.statement.read",
    { accountId }
  );

  if (!allowed) {
    return response.status(403).json({ code: "FORBIDDEN" });
  }

  const statement = await statements.getForAccount(accountId);
  return response.json(statement);
}
~~~

CORS middleware có thể chạy trước hoặc sau một số middleware khác tùy framework, nhưng authorization phải nằm trên đường xử lý thực tế của endpoint. Không được bỏ qua authorization chỉ vì request có `Origin` nằm trong CORS allowlist.

Nếu API là multi-tenant, kiểm tra tenant từ principal đã xác thực và đối chiếu resource thuộc tenant đó. Không tin `tenantId`, `userId`, `role` hoặc `isAdmin` do client gửi trong query/body.

## 8. CORS với credential và cookie session

Khi browser gửi credential cross-origin, request thường cần `credentials: "include"` ở Fetch hoặc `withCredentials = true` ở XMLHttpRequest. Server cần trả origin cụ thể và `Access-Control-Allow-Credentials: true` nếu muốn browser cho script đọc response có credential.

Ví dụ response:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Không dùng `Access-Control-Allow-Origin: *` cùng credential mode. Với request có credential, wildcard không phải cách cho phép mọi origin đọc response; browser sẽ từ chối chia sẻ response theo CORS.

Cookie còn chịu các thuộc tính như `SameSite`, `Secure`, `HttpOnly`, `Domain` và `Path`. CORS không bỏ qua chính sách cookie của browser. Ngay cả khi CORS policy đúng, cookie có thể không được gửi do SameSite, third-party cookie restrictions hoặc cấu hình domain/path.

Nếu endpoint dùng cookie session và chấp nhận request thay đổi trạng thái, cần CSRF protection độc lập. Không xem `Access-Control-Allow-Credentials` là CSRF protection.

## 9. CORS không thay thế CSRF protection

CSRF xảy ra khi browser tự động gửi credential (thường là cookie) tới một site, trong khi người dùng bị dụ thực hiện request ngoài ý muốn. Attacker có thể không đọc được response nhưng vẫn có thể khiến browser gửi request.

Một số request đơn giản hoặc form submission có thể được gửi cross-origin mà không cần JavaScript đọc response. Vì vậy, CORS không đủ để ngăn CSRF.

Các biện pháp thường phối hợp:

- Cookie `SameSite=Lax` hoặc `Strict` khi phù hợp; nếu cần `None`, phải có `Secure` và đánh giá kỹ cross-site flow.
- CSRF token gắn với session hoặc request context, được xác minh server-side.
- Kiểm tra `Origin`/`Referer` như tín hiệu bổ sung cho request thay đổi trạng thái, với fallback policy rõ ràng.
- Fetch Metadata headers như `Sec-Fetch-Site` để hỗ trợ phát hiện cross-site request trong browser.
- Không dùng GET cho thao tác thay đổi trạng thái.
- Re-authentication hoặc confirmation cho hành động rủi ro cao.

CORS và CSRF có liên quan trong thiết kế browser security nhưng không thể thay thế nhau. CSRF token không nên được phát hành hoặc xác minh chỉ dựa trên việc origin được CORS cho phép.

## 10. Origin không phải danh tính đáng tin cậy

Header `Origin` giúp browser cho server biết request xuất phát từ origin nào trong các tình huống được quy định. Nó hữu ích để áp dụng CORS và một số kiểm tra CSRF, nhưng không phải credential.

Client không phải browser có thể tự tạo header `Origin`. Một service, script hoặc công cụ HTTP có thể gửi giá trị tùy ý. Server không được dùng Origin để xác định user, role hoặc tenant.

Cũng cần chú ý các trường hợp origin đặc biệt:

- `Origin: null` có thể xuất hiện với sandboxed document, file URL hoặc opaque origin.
- Subdomain có thể do bên thứ ba hoặc người dùng kiểm soát.
- Một origin được tin cậy hôm nay có thể bị chiếm quyền hoặc cấu hình DNS sai sau này.
- `https://trusted.example.test.attacker.test` không phải origin `trusted.example.test`.
- Scheme và port cũng là thành phần của origin; chỉ so hostname là chưa đủ.

Không allow `null` một cách tổng quát. Nếu có use case cần hỗ trợ opaque origin, thiết kế một luồng riêng với dữ liệu không nhạy cảm và kiểm soát bổ sung.

## 11. Tránh phản chiếu Origin tùy ý

Một lỗi CORS phổ biến là lấy bất kỳ giá trị `Origin` nào từ request rồi phản chiếu vào `Access-Control-Allow-Origin`. Nếu đồng thời cho phép credential, website attacker có thể khiến browser gửi request với cookie của người dùng và đọc response nếu các điều kiện cookie/CORS khác thỏa mãn.

Không dùng:

~~~js
response.setHeader("Access-Control-Allow-Origin", request.headers.origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Hãy so sánh origin với allowlist chính xác:

~~~js
const allowedOrigins = new Set([
  "https://portal.example.test",
  "https://admin.example.test"
]);

function applyCors(request, response) {
  const origin = request.headers.origin;

  if (typeof origin === "string" && allowedOrigins.has(origin)) {
    response.setHeader("Access-Control-Allow-Origin", origin);
    response.setHeader("Vary", "Origin");
    response.setHeader("Access-Control-Allow-Credentials", "true");
  }
}
~~~

Ví dụ chỉ minh họa phần chọn origin. Cần thêm method/header policy theo endpoint và xử lý `Vary` đúng cách khi response có thể được cache. Nếu origin không nằm trong allowlist, không gửi `Access-Control-Allow-Origin` cho origin đó. Server vẫn phải xác thực và authorize request; việc thiếu CORS header chỉ khiến browser không chia sẻ response.

## 12. Allowlist origin cần so khớp chính xác

Không dùng kiểm tra substring hoặc suffix không có ranh giới hostname:

~~~js
origin.includes("example.test")
origin.endsWith("example.test")
~~~

Các phép kiểm tra này có thể chấp nhận hostname giả mạo, chẳng hạn `example.test.attacker.test`, hoặc hostname gần giống. Nếu cho phép subdomain có kiểm soát, parse origin bằng URL parser và kiểm tra hostname theo ranh giới domain, scheme, port và chính sách ownership.

Ưu tiên danh sách origin đầy đủ như `https://portal.example.test`. Nếu cần wildcard subdomain, chỉ dùng khi tổ chức kiểm soát mọi subdomain trong phạm vi đó và không cho tenant/user tự tạo subdomain có thể bị takeover. Không suy ra origin tin cậy từ `Host` hoặc `X-Forwarded-Host` không được proxy tin cậy xác thực.

Cấu hình allowlist nên nằm ở server config hoặc policy được quản lý, không lấy từ request body hoặc query parameter. Review danh sách khi domain thay đổi, môi trường staging/preview được thêm hoặc subdomain được chuyển giao.

## 13. Giới hạn method và request header theo endpoint

`Access-Control-Allow-Methods` và `Access-Control-Allow-Headers` mô tả những method/request header mà browser có thể dùng trong cross-origin request theo policy. Chỉ liệt kê những gì ứng dụng cần.

Ví dụ endpoint chỉ đọc hồ sơ có thể cần `GET` và `Authorization`; endpoint cập nhật có thể cần `PATCH` và `Content-Type`. Không cho phép `*` hoặc mọi header theo thói quen nếu không có yêu cầu.

Lưu ý:

- `Access-Control-Allow-Methods` không phải method authorization.
- `Access-Control-Allow-Headers` không xác minh giá trị header hoặc token.
- `Access-Control-Expose-Headers` chỉ quyết định response header nào script được phép đọc.
- `Access-Control-Max-Age` cache kết quả preflight trong giới hạn browser; nó không cache quyền user.
- Server phải tự kiểm tra method, content type, schema và quyền trên request thực tế.

Không để preflight policy tự động mở rộng khi route mới được thêm. CORS policy có thể được cấu hình theo nhóm endpoint nhưng cần tránh vô tình áp dụng quyền đọc quá rộng cho response nhạy cảm.

## 14. Cache và Vary: Origin

Nếu server phản chiếu một origin đã allow vào response, nội dung response header phụ thuộc request `Origin`. Cache trung gian cần biết representation khác nhau theo origin. Dùng `Vary: Origin` khi response CORS được tạo động theo Origin, đồng thời kiểm tra cấu hình CDN/reverse proxy để cache không phục vụ response với allow-origin của request khác.

Ví dụ:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Vary: Origin
~~~

Nếu response luôn dùng một origin cố định hoặc policy không phụ thuộc request header, yêu cầu cache có thể khác; đánh giá theo cấu hình thực tế. Không bỏ `Vary` khi phản chiếu origin động. Cũng không cache response chứa dữ liệu cá nhân dùng chung giữa người dùng khác nhau chỉ vì CORS header đã đúng.

CORS không phải cache authorization. Cache key, `Cache-Control`, `private`/`no-store` và phân vùng theo user/tenant cần được thiết kế riêng cho dữ liệu nhạy cảm.

## 15. Public API, private API và service-to-service

Một API public có thể cho phép CORS rộng để browser đọc dữ liệu công khai. Điều đó không có nghĩa API private cũng nên dùng cùng policy.

Phân biệt:

- **Public read-only data:** có thể dùng `Access-Control-Allow-Origin: *` nếu dữ liệu thật sự công khai, không dùng credential và không có dữ liệu cá nhân.
- **User-specific API:** cần authentication, authorization và CORS origin phù hợp với frontend được hỗ trợ.
- **Admin API:** cần xác thực mạnh, authorization chi tiết, audit và CORS hạn chế nếu được gọi từ browser.
- **Service-to-service API:** không dựa vào CORS; dùng service identity, mTLS, workload identity hoặc token phù hợp và authorization giữa service.

CORS không bảo vệ API khỏi client bên ngoài browser. Nếu một endpoint chỉ dự kiến được gọi từ frontend, vẫn phải giả định attacker có thể gọi trực tiếp từ script, server hoặc công cụ HTTP.

## 16. Ví dụ thiết kế hoàn chỉnh ở API boundary

Một endpoint browser-facing có thể áp dụng các bước độc lập:

~~~ts
async function updateProfile(request, response) {
  // CORS middleware đã xử lý policy browser cho origin.
  // Đây không phải kết quả authentication/authorization.

  const principal = await authenticateSessionOrToken(request);
  if (!principal) {
    return response.status(401).json({ code: "UNAUTHENTICATED" });
  }

  const input = validateProfileInput(request.body);
  if (!input.ok) {
    return response.status(400).json({ code: "INVALID_PROFILE" });
  }

  const allowed = await authorization.can(
    principal,
    "profile.update",
    { profileId: principal.profileId }
  );

  if (!allowed) {
    return response.status(403).json({ code: "FORBIDDEN" });
  }

  // Với cookie session, CSRF token/origin policy cũng phải
  // được kiểm tra trước khi thực hiện thay đổi trạng thái.
  await profileService.update(principal.profileId, input.value);

  return response.status(204).end();
}
~~~

Thứ tự thực tế có thể thay đổi theo framework và kiến trúc, nhưng không được bỏ bước. CORS middleware có thể trả preflight response mà không chạy business handler; request thực tế vẫn phải qua authentication, input validation, CSRF protection khi áp dụng và authorization.

Không đưa kiểm tra `allowedOrigins.has(origin)` vào thay thế `authorization.can(...)`. Hai policy có đầu vào, mục tiêu và chủ thể khác nhau.

## 17. Xử lý lỗi và response nhạy cảm

Nếu request đến từ origin không được CORS cho phép, browser có thể không cho script đọc response. Điều đó không đảm bảo body response không chứa dữ liệu nhạy cảm hoặc client khác không thể đọc.

Server nên:

- Chỉ trả dữ liệu sau authentication và authorization.
- Trả mã lỗi ổn định như `UNAUTHENTICATED`, `FORBIDDEN` hoặc `INVALID_REQUEST`.
- Không trả stack trace, SQL, path nội bộ hoặc secret.
- Không dùng CORS error làm cơ chế báo lỗi quyền.
- Không phân biệt quá chi tiết tài nguyên tồn tại/không tồn tại nếu có nguy cơ enumeration.
- Đảm bảo error handler, proxy và cache áp dụng cùng policy dữ liệu.

Một client không phải browser có thể đọc response bất kể CORS header. Vì vậy, mọi response nhạy cảm phải được bảo vệ trước khi gửi qua network, không chỉ dựa vào browser che response.

## 18. Kiểm thử CORS và authorization riêng biệt

Test CORS và test authorization cần có mục tiêu khác nhau. Một test chỉ xác nhận browser báo CORS error không chứng minh API đã từ chối truy cập.

| Test case | Kiểm tra CORS | Kiểm tra server authorization |
|---|---|---|
| Origin được phép, user hợp lệ, có quyền | Browser được đọc response theo policy | Request thành công. |
| Origin được phép, không có token/session | CORS có thể vẫn cho browser đọc response lỗi | Server trả 401. |
| Origin được phép, user không sở hữu resource | Browser có thể đọc response lỗi | Server trả 403 hoặc policy 404. |
| Origin không được phép, user hợp lệ | Browser không được đọc response theo policy | Server vẫn áp dụng authz; không lộ dữ liệu cho client khác. |
| Client curl hoặc backend gọi API | CORS không được áp dụng như browser | Authentication/authorization vẫn bắt buộc. |
| Simple cross-origin form request | Request có thể tới server dù script không đọc response | CSRF và authorization ngăn thay đổi trái phép. |
| Preflight OPTIONS | Browser nhận policy method/header phù hợp | Preflight không thực hiện business action; request thực tế vẫn được authorize. |
| Credentialed request | Origin cụ thể, credentials policy và cookie behavior đúng | Session được xác minh; CSRF được kiểm tra khi cần. |
| Origin giả mạo/suffix | Không phản chiếu origin ngoài allowlist | Server không dùng Origin làm danh tính. |
| Cache nhiều origin | Vary: Origin và cache behavior đúng | Không rò response user/tenant giữa cache key. |

Dùng browser automation để kiểm tra hành vi CORS thực tế. Dùng integration test/API client để xác minh authentication và authorization độc lập. `curl` hữu ích để xem response header nhưng không mô phỏng browser CORS enforcement.

## 19. Những sai lầm thường gặp

- **Cho rằng origin được allow là user đáng tin:** origin chỉ là vị trí web, không phải danh tính.
- **Bỏ authorization vì CORS đã allow frontend:** mọi endpoint nhạy cảm vẫn cần kiểm tra quyền ở server.
- **Tin CORS chặn request:** simple request có thể được gửi và xử lý dù response không đọc được.
- **Dùng preflight làm access control:** client không phải browser có thể gọi endpoint trực tiếp.
- **Phản chiếu mọi Origin:** có thể cho website attacker đọc response trong browser.
- **Allow null hoặc wildcard subdomain tùy tiện:** có thể mở quyền đọc cho context ngoài dự kiến.
- **Dùng Access-Control-Allow-Credentials như CSRF protection:** cookie request vẫn cần CSRF defense.
- **Chỉ test bằng browser:** bỏ sót client HTTP, mobile app, service hoặc request trực tiếp.
- **Dựa vào Origin để xác thực:** header này không phải credential.
- **Quên Vary: Origin:** cache có thể dùng nhầm response CORS giữa origin.
- **Cho phép mọi method/header:** làm policy rộng hơn yêu cầu thực tế.
- **Trả dữ liệu nhạy cảm rồi trông chờ browser chặn:** non-browser client vẫn có thể đọc response.

## 20. Checklist triển khai

- [ ] CORS được xem là policy chia sẻ response trong browser, không phải authentication hoặc authorization.
- [ ] Mọi endpoint nhạy cảm xác thực credential ở server.
- [ ] Authorization kiểm tra principal, resource, tenant và action cho từng request.
- [ ] Không dùng Origin, Referer hoặc CORS allowlist làm danh tính.
- [ ] Simple request và request không preflight được đánh giá trong threat model.
- [ ] Preflight OPTIONS không thực hiện business action; request thực tế vẫn được bảo vệ.
- [ ] Origin allowlist so khớp chính xác scheme, hostname và port.
- [ ] Không phản chiếu Origin tùy ý; không allow null hoặc wildcard thiếu kiểm soát.
- [ ] Credentialed CORS dùng origin cụ thể và Access-Control-Allow-Credentials theo nhu cầu.
- [ ] Cookie session có SameSite/Secure/HttpOnly phù hợp và CSRF protection độc lập.
- [ ] Methods, request headers và exposed response headers được giới hạn theo use case.
- [ ] Response động theo Origin có Vary: Origin và cache policy phù hợp.
- [ ] Public API chỉ dùng wildcard khi dữ liệu thực sự công khai và không dùng credential.
- [ ] Service-to-service dùng service identity và authorization riêng, không dựa vào CORS.
- [ ] Error response không chứa dữ liệu nhạy cảm dù browser có thể chặn đọc.
- [ ] Có test browser CORS, test API authorization, CSRF, non-browser client và cache behavior.

## 21. Kết luận

CORS quyết định browser có cho JavaScript từ một origin đọc response cross-origin hay không. Nó không xác thực người gọi và không cấp quyền truy cập tài nguyên. Request có thể đến server dù script không đọc được response, còn client không phải browser có thể bỏ qua hoàn toàn CORS. Vì vậy, hãy xác thực credential và authorize principal trên từng tài nguyên/hành động ở server; bảo vệ cookie session bằng CSRF controls khi cần; giới hạn CORS origin, method, header và credential theo nhu cầu; đồng thời kiểm thử browser behavior tách biệt với kiểm thử authorization.
