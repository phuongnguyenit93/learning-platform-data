# Không đưa input vào Set-Cookie hoặc Location tùy ý

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Header và cookie**. Nội dung hướng dẫn xử lý dữ liệu không tin cậy khi ứng dụng tạo response header `Set-Cookie` và `Location`. Đây là hai header có thể ảnh hưởng trực tiếp tới trạng thái trình duyệt, phiên đăng nhập, phạm vi gửi cookie và đích điều hướng. Ghép raw input vào các header này có thể dẫn tới header injection, response splitting, cookie attribute manipulation, open redirect hoặc rò rỉ dữ liệu.

Nguyên tắc cốt lõi là coi giá trị header như dữ liệu có cấu trúc. Hãy dùng API/framework để tạo cookie và URL, xác định rõ thành phần nào do ứng dụng kiểm soát, kiểm tra giá trị theo allowlist và để thư viện thực hiện serialization đúng chuẩn. Không để dữ liệu người dùng quyết định tùy ý tên cookie, thuộc tính cookie, scheme, host hoặc đích redirect.

## 1. Vì sao Set-Cookie và Location cần được bảo vệ?

HTTP response header được gửi trước phần body. Browser và intermediary đọc header để quyết định cách xử lý response. Một giá trị do người dùng kiểm soát nếu được ghép trực tiếp vào header có thể làm thay đổi cấu trúc response.

Hai trường hợp phổ biến:

- `Set-Cookie` tạo hoặc cập nhật cookie. Cookie có thể lưu session identifier, preference hoặc dữ liệu trạng thái. Các thuộc tính như `Domain`, `Path`, `Expires`, `Max-Age`, `Secure`, `HttpOnly` và `SameSite` quyết định cách browser lưu và gửi cookie.
- `Location` chỉ định đích mà browser sẽ điều hướng khi response dùng status redirect phù hợp. Nếu đích được lấy tùy ý từ query, form, storage hoặc dữ liệu bên ngoài, ứng dụng có thể trở thành open redirect.

Các rủi ro không chỉ là XSS. Header injection có thể thêm header khác, làm sai nội dung response, thay đổi cache behavior, tạo cookie ngoài dự kiến hoặc chuyển người dùng tới website lừa đảo. Khi có proxy, gateway hoặc nhiều lớp HTTP parser, cách diễn giải không nhất quán còn có thể tạo response splitting hoặc request/response desynchronization trong một số kiến trúc.

## 2. Header injection và CRLF

HTTP header được phân tách bằng ký tự xuống dòng theo giao thức. CRLF là cặp carriage return và line feed. Nếu ứng dụng cho phép dữ liệu không tin cậy chứa ký tự điều khiển này đi vào giá trị header, attacker có thể tìm cách kết thúc header hiện tại và tạo thêm header hoặc làm thay đổi ranh giới giữa header và body.

Ví dụ minh họa lỗi ghép header:

~~~js
const displayName = request.query.name;
response.setHeader("X-Display-Name", displayName);
~~~

Đây là một header tùy chỉnh, nhưng cùng nguyên tắc áp dụng cho `Set-Cookie` và `Location`. Nếu API không từ chối CR/LF hoặc ứng dụng tự xây dựng raw response, input có thể ảnh hưởng cấu trúc header. Một số framework hiện đại tự từ chối newline trong header value; không nên coi hành vi đó là lớp kiểm soát duy nhất.

Dạng dữ liệu cần được coi là nguy hiểm gồm:

- CR (`\r`) và LF (`\n`) trực tiếp.
- CR/LF được percent-encode hoặc biểu diễn qua nhiều tầng decode.
- Ký tự điều khiển và chuỗi có thể được thư viện decode trước khi đặt vào header.
- Giá trị bị cắt, nối hoặc chuẩn hóa khác nhau giữa gateway, framework và upstream server.

Không dùng regex để xóa vài ký tự rồi tiếp tục tin raw input. Hãy xác định dữ liệu được phép ở từng thành phần, parse theo đúng định dạng và tạo header bằng API có cấu trúc. Nếu một trường chỉ được phép là mã định danh hoặc enum, dùng allowlist ký tự và giá trị cụ thể.

### Header splitting khác gì open redirect?

| Vấn đề | Nguyên nhân | Tác động |
|---|---|---|
| Header injection/response splitting | Input có thể thay đổi ranh giới hoặc nội dung header. | Thêm/sửa header, gây sai response, cookie bất thường hoặc cache/security behavior ngoài ý muốn. |
| Open redirect | Ứng dụng chấp nhận một đích điều hướng không được kiểm soát. | Phishing, chuyển tiếp người dùng tới site giả mạo, lạm dụng trust vào domain hợp pháp. |
| Cookie attribute manipulation | Input có thể thay đổi phần value hoặc thuộc tính cookie. | Cookie bị ghi đè, sai phạm vi, giảm bảo vệ hoặc ảnh hưởng session. |

Một ứng dụng có thể mắc open redirect dù không có CRLF. Ngược lại, một header injection có thể xảy ra ở header khác dù không có redirect. Cần kiểm soát cả cấu trúc header lẫn ý nghĩa của giá trị.

## 3. Không ghép raw input vào Set-Cookie

Cookie header có cú pháp riêng. Một `Set-Cookie` response header chứa cookie name/value cùng các attribute tùy chọn. Dùng chuỗi nối thủ công khiến ứng dụng phải tự xử lý delimiter, encoding, quoting, ngày tháng, phạm vi cookie và các quy tắc đặc thù của browser.

Ví dụ không an toàn:

~~~js
const name = request.query.name;
const value = request.query.value;

response.setHeader(
  "Set-Cookie",
  name + "=" + value + "; Path=/; SameSite=None"
);
~~~

Ở đây cả tên và giá trị đều do request quyết định. Dữ liệu có thể làm thay đổi cách phân tách cookie hoặc thuộc tính nếu không được serialize đúng. Một lỗi khác là để người dùng điều khiển trực tiếp `Domain`, `Path`, `Expires`, `Max-Age` hay `SameSite`, từ đó làm cookie được gửi tới host/path ngoài dự kiến hoặc làm suy yếu chính sách.

Dùng cookie API của framework:

~~~js
response.cookie("theme", validatedTheme, {
  path: "/",
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  maxAge: 60 * 60 * 1000
});
~~~

Trong ví dụ, tên cookie và thuộc tính là hằng số do ứng dụng kiểm soát; `validatedTheme` được giới hạn theo tập giá trị sản phẩm, ví dụ `light` hoặc `dark`. Framework chịu trách nhiệm serialize cookie theo quy tắc của nó. Cần kiểm tra tài liệu và hành vi của framework đang dùng, đặc biệt khi đặt nhiều cookie trong một response.

## 4. Cookie name và cookie value

Cookie name nên là hằng số hoặc được chọn từ allowlist nội bộ. Không lấy cookie name từ query parameter, form field hoặc message. Tên cookie có thể ảnh hưởng tới cookie khác cùng domain/path và có thể bị dùng để giả mạo hoặc ghi đè trạng thái.

Cookie value phải được encode theo quy tắc cookie, không được xem như một chuỗi tùy ý. Đặc biệt:

- Không đưa CR, LF hoặc ký tự điều khiển vào cookie value.
- Không tự nối `;`, `,` hoặc các đoạn attribute vào raw value.
- Dùng API cookie/serializer phù hợp để encode value.
- Validate kiểu, độ dài và miền giá trị trước khi serialize.
- Không lưu HTML hoặc template source vào cookie rồi render trực tiếp.
- Không đặt secret trong cookie không có cơ chế bảo vệ phù hợp.

Nếu cần lưu object, serialize thành JSON trước, giới hạn kích thước, sau đó dùng cơ chế cookie serializer có hỗ trợ encoding an toàn. Khi đọc cookie, parse và validate lại. Cookie đến từ browser vẫn là input không tin cậy; người dùng có thể sửa giá trị, replay cookie hoặc gửi giá trị không do ứng dụng tạo.

Không coi Base64, URL encoding hay JSON serialization là encryption hoặc integrity protection. Nếu cookie mang dữ liệu nhạy cảm hoặc quyết định trạng thái xác thực, dùng session identifier ngẫu nhiên do server quản lý hoặc cookie được ký/mã hóa bằng thư viện đã được kiểm chứng. Chữ ký giúp phát hiện sửa đổi nhưng không che giấu nội dung; mã hóa cũng cần quản lý khóa và nonce đúng cách.

## 5. Thuộc tính cookie phải do ứng dụng quyết định

Các attribute của cookie là policy, không phải input tự do.

| Attribute | Ý nghĩa | Chính sách khuyến nghị |
|---|---|---|
| `Domain` | Xác định domain cookie có thể áp dụng. | Bỏ qua nếu không cần chia sẻ subdomain; không lấy từ request. |
| `Path` | Giới hạn path mà browser gửi cookie. | Chọn path cố định theo chức năng; không coi Path là ranh giới authorization. |
| `Expires` | Thời điểm hết hạn tuyệt đối. | Tính ở server từ cấu hình hoặc nghiệp vụ đã xác thực. |
| `Max-Age` | Thời gian tồn tại tương đối. | Đặt giới hạn hợp lý; không để input tùy ý tạo cookie tồn tại vô hạn. |
| `Secure` | Chỉ gửi cookie qua kênh bảo mật. | Bật trong production qua HTTPS. |
| `HttpOnly` | Ngăn JavaScript đọc cookie qua `document.cookie`. | Bật cho session/authentication cookie khi không cần truy cập từ JS. |
| `SameSite` | Kiểm soát cookie trong một số ngữ cảnh cross-site. | Chọn `Lax`, `Strict` hoặc `None` theo luồng nghiệp vụ; `None` cần `Secure`. |
| `Priority` | Gợi ý mức ưu tiên lưu cookie trên browser hỗ trợ. | Không dùng như biện pháp bảo mật hoặc quyền truy cập. |

Không để người dùng gửi `secure=false`, `httpOnly=false` hoặc `sameSite=none` rồi áp dụng trực tiếp. Cấu hình cookie phải đến từ policy server. Khi có nhiều môi trường, cấu hình HTTPS và domain phải được quản lý theo môi trường triển khai, tránh lấy Host header hoặc forwarded host không tin cậy để dựng cookie domain.

### Cookie prefix

Một số browser hỗ trợ prefix như `__Host-` và `__Secure-` với các ràng buộc nhất định. Ví dụ cookie có tên bắt đầu `__Host-` yêu cầu Secure, Path `/` và không có Domain attribute trong các browser tuân thủ quy tắc. Prefix có thể giúp browser áp dụng ràng buộc chặt hơn, nhưng cần kiểm tra hỗ trợ và cấu hình tương thích. Không tự đặt prefix rồi giả định cookie đã được bảo vệ; phải đáp ứng đầy đủ điều kiện của prefix.

## 6. Nhiều Set-Cookie header phải được xử lý đúng

Một response có thể cần đặt nhiều cookie. `Set-Cookie` có semantics đặc biệt: mỗi cookie thường được gửi bằng một header field riêng. Không ghép nhiều cookie thành một chuỗi phân tách bằng dấu phẩy như cách một số header list thông thường được xử lý, vì thuộc tính `Expires` cũng có thể chứa dấu phẩy và cách gộp có thể làm browser parse sai.

Dùng API framework hỗ trợ nhiều cookie:

~~~js
response.cookie("session_id", sessionId, sessionCookieOptions);
response.cookie("csrf_token", csrfToken, csrfCookieOptions);
~~~

Hoặc API append header đúng cách theo framework. Không ghi đè cookie trước đó bằng một lần `setHeader` tiếp theo nếu API không hỗ trợ nhiều giá trị. Xác minh response thực tế có các header `Set-Cookie` riêng biệt. Khi đọc header ở phía server hoặc test client, dùng API multi-value thay vì giả định một chuỗi đơn.

Không ghi toàn bộ cookie header vào log. Cookie có thể chứa session ID, CSRF token hoặc dữ liệu cá nhân. Nếu cần điều tra, log tên cookie, policy version và trạng thái thành công/thất bại; redact value.

## 7. Không đưa input vào Location tùy ý

`Location` thường được dùng với status redirect như 301, 302, 303, 307 hoặc 308. Giá trị thường là URI-reference: URL tuyệt đối hoặc đường dẫn tương đối. Nếu ứng dụng lấy giá trị từ `next`, `returnUrl`, `redirect`, `continue` hoặc field tương tự rồi đặt trực tiếp vào Location, nó có thể trở thành open redirect.

Ví dụ không an toàn:

~~~js
const next = request.query.next;
response.redirect(next);
~~~

Input có thể là URL tới website ngoài, scheme không phù hợp hoặc đích không thuộc flow mà người dùng mong đợi. Kể cả khi framework chặn CRLF, open redirect vẫn còn nếu nó cho phép một URL hợp lệ nhưng không được phép.

Nếu chỉ điều hướng tới các trang nội bộ, ưu tiên route key allowlist:

~~~js
const redirectTargets = {
  dashboard: "/dashboard",
  orders: "/account/orders",
  support: "/support"
};

function redirectToTarget(request, response) {
  const key = request.query.destination;
  const path = redirectTargets[key] || redirectTargets.dashboard;

  response.redirect(303, path);
}
~~~

Client chỉ gửi một key nghiệp vụ; server tự chọn đường dẫn cố định. Không để client quyết định host hoặc scheme.

## 8. Parse và validate URL trước khi dùng làm Location

Nếu sản phẩm thực sự cần nhận URL, hãy parse bằng URL parser và áp dụng policy cụ thể. Không xác thực bằng regex đơn giản hoặc kiểm tra chuỗi prefix như `startsWith("https://trusted.example")`. Các chuỗi có hostname gần giống, userinfo, port, subdomain hoặc dấu chấm ở vị trí khác có thể đánh lừa kiểm tra chuỗi.

Ví dụ chỉ cho phép một số origin đã định:

~~~js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://accounts.example.test"
]);

function approvedRedirect(rawValue) {
  if (typeof rawValue !== "string" || rawValue.length > 2048) {
    return null;
  }

  let target;
  try {
    target = new URL(rawValue, "https://app.example.test");
  } catch {
    return null;
  }

  if (target.protocol !== "https:") return null;
  if (!allowedOrigins.has(target.origin)) return null;
  if (target.username || target.password) return null;

  return target;
}

const target = approvedRedirect(request.query.next || "");

if (target) {
  response.redirect(303, target.href);
} else {
  response.redirect(303, "/dashboard");
}
~~~

Đây chỉ là ví dụ policy. Hãy xác định origin được phép từ cấu hình server đáng tin cậy, không từ Host hoặc X-Forwarded-Host do client có thể giả mạo nếu proxy chưa cấu hình trust boundary. Nếu chỉ cần một vài đường dẫn, allowlist path/route còn chặt hơn allowlist toàn origin.

Cần xem xét:

- Scheme: thường chỉ cho phép HTTPS cho đích ngoài.
- Origin: so sánh chính xác scheme, host và port sau khi parse.
- Hostname: không dùng kiểm tra substring; xử lý IDN và canonicalization nhất quán.
- Userinfo: từ chối URL có username/password nếu không có use case rõ ràng.
- Port: chỉ cho phép port dự kiến.
- Path: nếu cần, giới hạn vào route cụ thể.
- Fragment/query: loại bỏ hoặc giữ theo nhu cầu; không mang secret ngoài ý muốn.
- Relative URL: quyết định rõ có cho phép hay chỉ nhận route key.
- Redirect chain: tránh redirect qua một endpoint nội bộ khác có thể chuyển tiếp tới host ngoài.

Không tự decode URL nhiều lần trước khi parse. Một tầng có thể decode `%2f`, `%5c` hoặc ký tự điều khiển trong khi tầng khác parse khác cách. Hãy quy định một điểm parse/canonicalize, rồi validate trên đối tượng URL đã parse.

## 9. Relative URL cũng cần policy

Relative URL như `/account` thường phù hợp khi redirect nội bộ, nhưng cần cẩn thận với các dạng bắt đầu bằng `//`, backslash, path có thể được normalize hoặc URL chứa scheme. Một relative reference có thể được browser resolve thành URL tuyệt đối theo base hiện tại.

Nếu dùng route key, không cần nhận relative URL từ user. Nếu nhận path, parse với base origin cố định, xác minh origin không đổi và path thuộc tập được phép. Tránh cho phép path có thể chuyển qua một redirect endpoint khác mà không kiểm tra đích cuối cùng.

Một cách đơn giản hơn là lưu destination đã được server xác định trong session state gắn với một nonce hoặc key ngẫu nhiên. Khi user hoàn tất đăng nhập, server tra key và redirect tới đích đã được xác minh trước đó. Không tin `returnUrl` được gửi lại từ browser chỉ vì nó xuất hiện trong một flow đăng nhập hợp lệ.

## 10. Kết hợp redirect với xác thực và CSRF

Các tham số `returnTo`, `continue` hoặc `next` thường xuất hiện trong login, logout, password reset, OAuth callback và luồng thanh toán. Chúng có thể bị lạm dụng để dẫn người dùng ra khỏi domain tin cậy sau khi họ vừa thực hiện thao tác nhạy cảm.

Các kiểm soát:

- Chỉ redirect tới route/origin nằm trong allowlist.
- Không đưa access token, authorization code hoặc secret vào URL đích không được kiểm soát.
- Với OAuth/OIDC, kiểm tra redirect URI theo cấu hình client đã đăng ký và dùng state/nonce theo giao thức.
- Kiểm tra CSRF và quyền của thao tác độc lập với việc redirect.
- Không xem redirect target là nơi lưu kết quả xác thực hoặc bằng chứng giao dịch.
- Dùng status redirect phù hợp với semantics của request; sau POST, 303 thường được dùng để chuyển sang GET.
- Với redirect tạm thời, cân nhắc 302/303/307 theo phương thức và hành vi mong muốn; không chọn status chỉ theo thói quen.

Open redirect trên domain hợp pháp có thể bị dùng trong email phishing hoặc chuỗi redirect qua nhiều domain. Vì vậy, allowlist cần được kiểm tra ở server tại endpoint cuối cùng tạo response Location.

## 11. Kiểm soát framework và reverse proxy

Các framework web thường có API cookie và redirect riêng. Hãy dùng API cấp cao thay vì tự xây raw response. Tuy nhiên, framework khác nhau về cách validate, encode, xử lý multi-value header và cấu hình proxy.

Khi triển khai:

- Xác định API chính thức để tạo cookie và redirect.
- Đọc tài liệu của phiên bản framework/runtime thực tế.
- Bật xử lý lỗi nếu header value chứa CR/LF hoặc ký tự không hợp lệ.
- Không bắt exception rồi fallback sang raw header construction.
- Kiểm tra cấu hình trusted proxy trước khi dùng forwarded host/proto.
- Đảm bảo reverse proxy và application server thống nhất cách parse header.
- Không để middleware ghi đè `Set-Cookie` hoặc `Location` do handler đã tạo.
- Test response sau khi đi qua proxy/gateway, không chỉ test object response trong unit test.

Một số framework từ chối CR/LF trong header API; một số có thể serialize hoặc normalize theo cách riêng. Kiểm tra hành vi thực tế và pin phiên bản đã được kiểm thử. Việc framework bảo vệ CRLF không tự giải quyết cookie policy hoặc open redirect.

## 12. Ví dụ triển khai cookie và redirect có policy

Một handler có thể giữ tên cookie, thuộc tính và route do server quyết định:

~~~js
const allowedThemes = new Set(["light", "dark", "system"]);
const redirectTargets = {
  dashboard: "/dashboard",
  orders: "/account/orders"
};

function updatePreferences(request, response) {
  const requestedTheme = request.body.theme;
  const theme = allowedThemes.has(requestedTheme)
    ? requestedTheme
    : "system";

  response.cookie("ui_theme", theme, {
    path: "/",
    secure: true,
    httpOnly: true,
    sameSite: "lax",
    maxAge: 30 * 24 * 60 * 60 * 1000
  });

  const destinationKey = request.body.destination;
  const destination = redirectTargets[destinationKey] || redirectTargets.dashboard;

  response.redirect(303, destination);
}
~~~

Ví dụ này minh họa policy cơ bản. Nếu cookie chỉ lưu preference cần JavaScript đọc, có thể không bật HttpOnly cho cookie đó; nhưng cookie xác thực/session nên được thiết kế riêng và thường bật HttpOnly. Không dùng chung policy cho mọi cookie chỉ vì API có một cấu hình mẫu.

Tên cookie `ui_theme`, path, Secure, HttpOnly, SameSite và thời hạn đều do server định nghĩa. Người dùng chỉ chọn giá trị theme trong allowlist và destination key. Nếu dữ liệu đầu vào không hợp lệ, ứng dụng dùng giá trị mặc định hoặc từ chối request theo hợp đồng.

## 13. Kiểm thử Set-Cookie

Test cần kiểm tra cả giá trị được serialize lẫn header cuối cùng mà client nhận.

### Test input và cấu trúc

- Cookie value rỗng, đúng giới hạn và vượt giới hạn.
- CR, LF, CRLF trực tiếp và dạng percent-encoded.
- Dấu chấm phẩy, dấu phẩy, dấu cách, dấu nháy và ký tự Unicode.
- Cookie name không hợp lệ hoặc không nằm trong allowlist.
- Giá trị được encode đúng một lần và được decode/parse nhất quán.
- Không thể thêm hoặc thay đổi `Domain`, `Path`, `Expires`, `Max-Age`, `Secure`, `HttpOnly` hay `SameSite` qua input.
- Một response đặt nhiều cookie vẫn tạo nhiều Set-Cookie field riêng.
- Cookie value không xuất hiện trong log.

### Test policy và browser behavior

- Session cookie có Secure, HttpOnly và SameSite theo policy.
- Cookie preference chỉ có quyền cần thiết và không dùng làm quyền server.
- Prefix `__Host-`/`__Secure-` đáp ứng điều kiện của browser hỗ trợ.
- Cookie domain/path không mở rộng ngoài phạm vi dự kiến.
- Cookie hết hạn hoặc bị xóa bằng cùng tên, path và domain policy phù hợp.
- Proxy/gateway không gộp hoặc ghi đè nhiều Set-Cookie field.

Dùng HTTP integration test để kiểm tra raw response headers. Không chỉ kiểm tra object options trước khi framework serialize. Có thể dùng browser automation trong môi trường test để xác nhận cookie được lưu và gửi theo đúng thuộc tính.

## 14. Kiểm thử Location và open redirect

Các trường hợp cần kiểm tra:

- Tham số đích vắng mặt, rỗng, quá dài hoặc lặp.
- Route key hợp lệ và không hợp lệ.
- URL tuyệt đối cùng origin, origin ngoài allowlist và scheme không được phép.
- Relative path, protocol-relative URL và path có dấu phân cách bất thường.
- Hostname giả mạo có chứa chuỗi tên miền được tin cậy nhưng không cùng origin.
- URL có userinfo, port khác, IDN hoặc fragment.
- CR/LF trực tiếp, percent-encoded và sau một/two decoding stage.
- Redirect chain qua endpoint nội bộ khác.
- POST redirect với status 303/307 theo đúng semantics.
- Kiểm tra Location header cuối cùng sau reverse proxy.

Một test tốt xác minh cả response status, Location đã parse và hành vi browser. Không chỉ kiểm tra rằng hàm redirect được gọi. Hãy xác nhận đích cuối cùng thuộc policy và không có header ngoài dự kiến.

## 15. Logging, monitoring và xử lý lỗi

Không ghi raw `Set-Cookie` vì có thể làm lộ session identifier, token hoặc dữ liệu cá nhân. Không ghi raw `Location` nếu URL có query chứa authorization code, email, reset token hoặc secret.

Nên ghi:

- Request/correlation ID.
- Mã policy hoặc route key được chọn.
- Kết quả validation và lý do từ chối ở dạng mã.
- Cookie name đã được allowlist, không kèm value.
- Redirect category hoặc destination ID, không nhất thiết ghi toàn URL.
- Framework/runtime version và kết quả response serialization khi cần điều tra.

Nếu header value không hợp lệ, từ chối thao tác hoặc dùng giá trị mặc định theo nghiệp vụ. Không bỏ qua lỗi rồi gửi response một phần không rõ trạng thái. Tránh trả exception, stack trace hoặc cấu hình nội bộ cho client.

Theo dõi số lượng redirect bị từ chối, cookie policy violations và lỗi serialize header. Tăng đột biến có thể cho thấy client bị lỗi, bot đang dò endpoint hoặc một thay đổi framework gây không tương thích. Metric không nên chứa URL raw hoặc cookie value làm label.

## 16. Những sai lầm thường gặp

- **Nối chuỗi để tạo Set-Cookie:** dễ tạo sai cú pháp hoặc cho input thay đổi cookie attribute.
- **Chỉ xóa CRLF:** không ngăn open redirect, cookie scope manipulation hoặc giá trị sai định dạng.
- **Để client chọn Domain/Path/SameSite:** làm mất quyền kiểm soát policy cookie của server.
- **Tự encode cookie value:** có thể encode sai quy tắc hoặc encode hai lần; dùng serializer phù hợp.
- **Gộp nhiều Set-Cookie bằng dấu phẩy:** có thể làm browser parse sai thuộc tính.
- **Tin rằng framework chặn mọi rủi ro:** CRLF protection không đồng nghĩa redirect target và cookie policy an toàn.
- **Dùng prefix string để xác minh host:** có thể chấp nhận domain giả mạo hoặc userinfo gây nhầm lẫn.
- **Chỉ validate redirect ở client:** client có thể bị bỏ qua; server phải enforce.
- **Dùng Host header không tin cậy để dựng URL:** có thể tạo redirect hoặc cookie domain sai.
- **Log cookie/URL đầy đủ:** dễ làm lộ session, reset token hoặc authorization code.
- **Không test qua proxy:** middleware hoặc gateway có thể thay đổi header sau khi unit test đã pass.

## 17. Checklist triển khai

- [ ] Không nối raw input vào `Set-Cookie` hoặc `Location`.
- [ ] Cookie name và cookie attributes do server quyết định hoặc chọn từ allowlist.
- [ ] Cookie value được validate kiểu/độ dài và serialize bằng API phù hợp.
- [ ] CR, LF và ký tự điều khiển bị từ chối ở ranh giới header.
- [ ] Session cookie có Secure, HttpOnly và SameSite theo threat model.
- [ ] Domain, Path, Expires và Max-Age được cấu hình có chủ đích.
- [ ] Nhiều cookie được gửi bằng các Set-Cookie field riêng.
- [ ] Không log cookie value hoặc URL có secret.
- [ ] Redirect dùng route key hoặc URL parser và allowlist origin/path.
- [ ] Scheme, hostname, port, userinfo và relative URL được xử lý theo policy.
- [ ] Server enforce redirect policy; không dựa vào client validation.
- [ ] Host/forwarded headers chỉ được tin khi proxy trust configuration hợp lệ.
- [ ] OAuth/login/reset flows kiểm tra redirect URI, state/nonce và không làm lộ token.
- [ ] Test CRLF, encoding, duplicate parameters, open redirect và cookie attributes.
- [ ] Integration test xác minh raw response sau framework và reverse proxy.
- [ ] Lỗi validation không fallback sang raw header hoặc trả thông tin nội bộ.

## 18. Kết luận

`Set-Cookie` và `Location` là response header có cấu trúc và ảnh hưởng trực tiếp tới browser. Giữ tên cookie, attribute và route dưới quyền kiểm soát của server; validate giá trị theo schema/allowlist; dùng cookie serializer và URL parser của framework; từ chối CRLF và kiểm tra response cuối cùng qua proxy. Cookie policy cần bảo vệ session và phạm vi gửi cookie. Redirect policy cần chống open redirect và giữ đích trong tập được phép. Validation ở client không thay thế kiểm soát tại server.
