# Allowlist origin thay vì phản chiếu tùy ý

Cross-Origin Resource Sharing (CORS) là cơ chế mà browser dùng để quyết định JavaScript từ một origin có được đọc response của request tới origin khác hay không. Server công bố policy bằng các response header như Access-Control-Allow-Origin, Access-Control-Allow-Methods và Access-Control-Allow-Headers. Vì các header này quyết định origin nào có thể đọc dữ liệu, ứng dụng phải chọn origin từ một allowlist được quản lý rõ ràng.

Một lỗi phổ biến là lấy nguyên giá trị Origin trong request rồi phản chiếu vào Access-Control-Allow-Origin. Nếu server chấp nhận mọi giá trị như vậy, website do attacker kiểm soát có thể được phép đọc response của API, đặc biệt nguy hiểm khi kết hợp với cookie hoặc credential của người dùng. Không dùng wildcard, regex suffix lỏng lẻo hoặc kiểm tra chuỗi con để thay thế allowlist origin chính xác.

Origin gồm scheme, host và port. So sánh phải dựa trên origin đã parse và canonicalize theo quy tắc thống nhất; không so sánh bằng prefix hoặc substring. Nếu origin không nằm trong danh sách cho phép, không gửi Access-Control-Allow-Origin cho origin đó. Với request có credential, chỉ phản hồi một origin cụ thể đã được xác minh và bật Access-Control-Allow-Credentials khi thực sự cần.

CORS là một policy đọc response ở browser. Nó không thay thế authentication, authorization hoặc CSRF protection. API vẫn phải xác thực actor, kiểm tra quyền trên resource và bảo vệ các thao tác thay đổi trạng thái.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích origin và phân biệt origin với site.
- Phân tích rủi ro khi phản chiếu tùy ý request Origin.
- Xây allowlist theo scheme, host và port chính xác.
- Parse và canonicalize origin trước khi so sánh, đồng thời từ chối giá trị null hoặc malformed theo policy.
- Cấu hình credentialed CORS mà không dùng wildcard.
- Xử lý preflight OPTIONS, method và request header allowlist.
- Dùng Vary: Origin đúng cách để cache không trộn response giữa các origin.
- Phân biệt CORS với authentication, authorization và CSRF.
- Kiểm thử CORS bằng browser thực tế và qua proxy/cache.

## 1. Origin là gì?

Origin là bộ ba gồm scheme, host và port. Ví dụ:

| URL | Origin |
|---|---|
| https://app.example.com/profile | https://app.example.com |
| https://app.example.com:443/api | https://app.example.com |
| http://app.example.com | http://app.example.com |
| https://api.example.com | https://api.example.com |
| https://app.example.com:8443 | https://app.example.com:8443 |

Path, query và fragment không thuộc origin. Scheme và port có ý nghĩa: http://app.example.com khác https://app.example.com; port 8443 khác port mặc định 443. Host subdomain cũng là một host khác: app.example.com và api.example.com là hai origin riêng biệt.

Hai URL cùng origin khi scheme, host và port hiệu lực trùng nhau sau khi được parser chuẩn hóa. Browser gửi request header Origin trong các ngữ cảnh cross-origin phù hợp; giá trị này thường là serialized origin, không phải full URL có path.

### Origin khác site

Origin và site là hai khái niệm khác nhau:

- Origin dùng scheme, host và port để áp dụng same-origin policy và CORS.
- Site thường được xác định từ scheme và registrable domain theo quy tắc browser, không bao gồm port.
- Hai subdomain có thể same-site nhưng vẫn cross-origin.
- Cookie SameSite và CORS vì vậy không có cùng phạm vi quyết định.

Ví dụ, portal.example.com và api.example.com có thể cùng site nhưng là hai origin khác nhau. Cookie SameSite có thể được gửi theo ngữ cảnh same-site, trong khi JavaScript vẫn cần CORS để đọc response cross-origin.

## 2. Vì sao phản chiếu Origin tùy ý nguy hiểm

Request có thể chứa:

~~~http
Origin: https://untrusted.example
~~~

Một triển khai không an toàn phản chiếu nguyên giá trị:

~~~javascript
// Không an toàn: mọi Origin đều được cho phép
response.setHeader(
  "Access-Control-Allow-Origin",
  request.headers.origin
);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Khi response chứa dữ liệu cá nhân và browser gửi cookie/session, website không tin cậy có thể chạy JavaScript để đọc response nếu server cho phép origin đó và các điều kiện credential phù hợp. Đây là lỗi cấu hình CORS, không cần attacker phá same-origin policy của browser.

Không nên cho rằng Origin là đáng tin chỉ vì browser thường tự gửi header này. Client không phải browser có thể tự đặt header; request có thể đi qua proxy hoặc service khác; và một số môi trường có Origin null. Origin là dữ liệu đầu vào để kiểm tra policy, không phải bằng chứng danh tính.

### Allowlist chính xác

Một allowlist nên chứa các origin đầy đủ đã được phê duyệt:

~~~text
https://portal.example.com
https://admin.example.com
https://partner.example.net:8443
~~~

Mỗi entry xác định scheme, host và port. Không cho phép mọi subdomain bằng cách so sánh hậu tố đơn giản. Nếu cần nhiều subdomain, liệt kê từng origin hoặc dùng một quy tắc domain được thiết kế và kiểm tra kỹ, với ranh giới domain đúng chuẩn.

## 3. Không dùng wildcard hoặc substring để cho phép origin

Các kiểu kiểm tra sau không an toàn:

~~~javascript
// Không an toàn: kiểm tra chuỗi con
if (origin.includes("example.com")) {
  allowOrigin(origin);
}

// Không an toàn: suffix match thiếu ranh giới hostname
if (origin.endsWith("example.com")) {
  allowOrigin(origin);
}

// Không an toàn: prefix match
if (origin.startsWith("https://portal.example.com")) {
  allowOrigin(origin);
}
~~~

Một origin như https://example.com.attacker.invalid có thể chứa chuỗi example.com nhưng host thực tế không phải example.com. Userinfo, port, scheme hoặc ký tự phân tách cũng có thể làm kiểm tra chuỗi sai lệch.

Không dùng regex chỉ để tìm tên domain ở bất kỳ vị trí nào trong URL. Nếu phải dùng pattern cho một nhóm host, parse URL trước, lấy hostname, rồi áp dụng quy tắc domain có ranh giới label rõ ràng; tuy nhiên, danh sách origin tường minh thường dễ review và an toàn hơn.

Wildcard Access-Control-Allow-Origin: * chỉ phù hợp với tài nguyên công khai không cần credential và được thiết kế để mọi origin đọc được. Không kết hợp wildcard với Access-Control-Allow-Credentials: true. Với API chứa dữ liệu người dùng, ưu tiên allowlist origin cụ thể.

## 4. Parse và canonicalize Origin trước khi so sánh

Không so sánh origin bằng chuỗi raw trước khi kiểm tra cú pháp. Hãy parse thành URL/origin, từ chối dạng không hợp lệ và so sánh giá trị canonical với allowlist đã chuẩn hóa lúc khởi động.

Ví dụ Node.js:

~~~javascript
function parseSerializedOrigin(value) {
  if (typeof value !== "string" || value === "null") {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    return null;
  }

  if (
    parsed.origin !== value ||
    parsed.username !== "" ||
    parsed.password !== "" ||
    parsed.pathname !== "/" ||
    parsed.search !== "" ||
    parsed.hash !== ""
  ) {
    return null;
  }

  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    return null;
  }

  return parsed.origin;
}
~~~

Ví dụ yêu cầu Origin phải đúng dạng serialized origin, không có userinfo, path khác root, query hoặc fragment. URL parser chuẩn hóa host và port mặc định; phép so sánh strict giúp từ chối giá trị không có dạng origin được mong đợi. Tùy framework, cần xử lý header thiếu, duplicate hoặc giá trị nhiều dòng theo API request header; không tự chọn một giá trị trong header mơ hồ.

### Canonicalize allowlist lúc cấu hình

Không parse lại cấu hình tùy tiện trên mỗi request. Khi khởi động, kiểm tra từng entry:

- Chỉ dùng scheme được policy cho phép, thường là HTTPS trong production.
- Host là hostname chính xác, không chứa wildcard nếu policy không hỗ trợ.
- Không có username/password.
- Không có path, query hoặc fragment.
- Port được xác định rõ; canonicalize port mặc định theo URL parser.
- Từ chối entry malformed thay vì âm thầm bỏ qua.
- Không lấy allowlist từ request, query parameter hoặc header.

Nếu cấu hình có origin không hợp lệ, nên fail startup hoặc báo lỗi cấu hình rõ ràng để tránh server chạy với policy yếu ngoài dự kiến.

### Xử lý Origin: null

Origin có thể có giá trị serialized là null trong một số ngữ cảnh opaque origin, ví dụ sandboxed document hoặc các scheme đặc biệt. Không coi null là origin hợp lệ chung và không phản chiếu nó. Chỉ cho phép nếu có một use case cụ thể, được threat-model, cách ly và kiểm tra riêng. Thông thường API xác thực nên từ chối hoặc không cấp CORS access cho Origin null.

Request không có Origin cũng không đồng nghĩa với một origin đã được allowlist. Có thể là same-origin, non-browser client hoặc request context khác. CORS middleware thường không thêm CORS response header khi Origin không tồn tại; authentication và authorization vẫn áp dụng bình thường.

## 5. CORS middleware dùng allowlist

Ví dụ middleware có policy rõ:

~~~javascript
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://admin.example.com"
]);

function corsMiddleware(request, response, next) {
  // This resource varies by Origin, including denied and absent origins.
  applyVary(response, ["Origin"]);

  const origin = parseSerializedOrigin(request.headers.origin);

  if (!origin || !allowedOrigins.has(origin)) {
    return next();
  }

  response.setHeader("Access-Control-Allow-Origin", origin);

  if (routeRequiresCookieCredentials(request)) {
    response.setHeader("Access-Control-Allow-Credentials", "true");
  }

  return next();
}
~~~

Đây là ví dụ rút gọn. Trong production, Vary phải được merge với giá trị Vary đã có thay vì ghi đè các token khác; middleware cũng cần áp dụng header phù hợp cho preflight, response lỗi và response cacheable. Hàm routeRequiresCookieCredentials phải dựa trên policy route do server định nghĩa, không dựa vào một cờ client gửi.

### Chỉ phản hồi origin đã được chấp nhận

Nếu Origin không hợp lệ hoặc không nằm trong allowlist:

- Không gửi Access-Control-Allow-Origin cho origin đó.
- Không gửi Access-Control-Allow-Credentials.
- Không phản chiếu Origin trong response.
- Không tự chuyển sang wildcard như fallback.
- Vẫn thực hiện authentication, authorization và CSRF controls của endpoint.

Browser sẽ không cho JavaScript từ origin không được phép đọc response theo CORS. Tuy nhiên request có thể đã được gửi và server vẫn có thể xử lý nó. Vì vậy, không dùng việc thiếu CORS header như biện pháp ngăn request thay đổi dữ liệu.

## 6. Credentialed CORS

Credential có thể gồm cookie, HTTP authentication hoặc TLS client certificate tùy cơ chế browser và request. Với Fetch API, cross-origin request cần cấu hình credentials phù hợp nếu muốn gửi cookie.

Ví dụ:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});
~~~

Để browser cho phép JavaScript đọc response có credential, server cần trả origin cụ thể đã được cho phép và:

~~~http
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Không dùng:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

Wildcard không hợp lệ cho response credentialed theo CORS. Không echo Origin tùy ý chỉ vì request có credentials: include.

### Cookie vẫn có policy riêng

CORS allowlist không đảm bảo browser sẽ gửi cookie. Cookie còn phụ thuộc:

- Secure và HTTPS.
- SameSite.
- Domain/host-only và Path.
- Expiry.
- Browser privacy settings và third-party cookie restrictions.
- Fetch credentials mode.
- Site context của navigation/request.

Đối với cross-site cookie, browser thường yêu cầu SameSite=None; Secure, nhưng chính sách third-party cookie có thể vẫn chặn. Không thiết kế bảo mật dựa vào giả định cookie chắc chắn được gửi. Test trên browser và cấu hình privacy mà sản phẩm hỗ trợ.

### Chỉ bật credential ở route cần thiết

Không bật Access-Control-Allow-Credentials toàn module nếu một số route chỉ phục vụ tài nguyên công khai. Tách policy:

- Public, non-sensitive resource: có thể cho phép wildcard nếu thật sự cần.
- Authenticated user API: origin allowlist cụ thể, credential chỉ khi cần.
- Admin API: allowlist hẹp hơn, authorization mạnh và có thể yêu cầu step-up.
- Webhook/server-to-server: dùng authentication riêng; CORS không phải cơ chế bảo vệ webhook.

## 7. Preflight request và OPTIONS

Browser gửi preflight OPTIONS khi request cross-origin không thuộc nhóm simple request, ví dụ dùng method PUT/DELETE, custom request header hoặc content type không simple. Preflight hỏi server có cho phép origin, method và header được yêu cầu hay không.

Ví dụ request:

~~~http
OPTIONS /profile HTTP/1.1
Origin: https://portal.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-request-id
~~~

Response hợp lệ có thể là:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Ví dụ minh họa. Vary phải phản ánh các request header mà response preflight thực sự phụ thuộc; merge với Vary đã tồn tại. Một số framework hoặc gateway quản lý preflight và Vary riêng, cần kiểm tra response cuối cùng.

### Không phản chiếu method và request header tùy ý

Không copy nguyên Access-Control-Request-Method thành Access-Control-Allow-Methods hoặc Access-Control-Request-Headers thành Access-Control-Allow-Headers. So sánh method với allowlist route:

~~~javascript
const allowedMethods = new Set(["GET", "PATCH"]);
const allowedRequestHeaders = new Map([
  ["content-type", "Content-Type"],
  ["x-request-id", "X-Request-Id"]
]);

function selectAllowedHeaders(requestedHeaderNames) {
  if (!requestedHeaderNames.trim()) {
    return [];
  }

  const rawNames = requestedHeaderNames.split(",");
  if (rawNames.some((name) => !name.trim())) {
    return null;
  }

  const requested = rawNames.map((name) => name.trim().toLowerCase());
  if (requested.some((name) => !/^[!#$%&'*+.^_`|~0-9a-z-]+$/.test(name))) {
    return null;
  }

  const selected = [];
  for (const name of new Set(requested)) {
    const canonicalName = allowedRequestHeaders.get(name);
    if (!canonicalName) {
      return null;
    }
    selected.push(canonicalName);
  }

  return [...new Set(selected)];
}
~~~

Trong triển khai thực tế, parse danh sách header theo grammar token của HTTP, từ chối token rỗng hoặc malformed, chuẩn hóa chữ hoa/thường và loại duplicate trước khi tra allowlist. Chỉ trả đúng subset được phép. Allowlist có thể khác theo route. Không cho client thêm Authorization hoặc custom header chỉ vì nó được yêu cầu trong preflight.

### Preflight và credential

Preflight request thường được gửi mà không có credential, dù request thực tế có thể dùng credential. Response preflight cần có CORS policy phù hợp để browser cho phép request tiếp theo. Khi actual request dùng credential, response actual cũng phải đáp ứng credentialed CORS. Không cho rằng preflight pass là đã xác thực người dùng.

## 8. Vary: Origin và cache

Khi server phản hồi Access-Control-Allow-Origin theo Origin request, response header thay đổi theo request header Origin. Shared cache cần biết response có nhiều variant để không trả header của origin này cho origin khác.

Dùng:

~~~http
Vary: Origin
~~~

Với preflight response phụ thuộc method và requested headers, Vary có thể cần thêm:

~~~http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Không ghi đè Vary hiện có từ compression, language negotiation hoặc middleware khác. Hãy merge token không phân biệt chữ hoa/thường, loại duplicate và giữ các token cần thiết.

### Rủi ro khi thiếu Vary

Giả sử request từ portal.example.com được cache cùng response có Access-Control-Allow-Origin tương ứng. Nếu cache dùng response đó cho request từ admin.example.com, browser có thể từ chối đọc response; trong cấu hình cache và nội dung sai nghiêm trọng hơn, cache có thể chia sẻ response không đúng user. Vary giúp tách variant theo Origin, nhưng không thay thế cache policy cho dữ liệu cá nhân.

Với response phụ thuộc session hoặc chứa dữ liệu riêng tư, đặt Cache-Control phù hợp, thường private hoặc no-store tùy use case. Không dựa vào Vary: Origin để bảo vệ response cá nhân khỏi shared cache.

### CDN và reverse proxy

Kiểm thử cache key và header forwarding ở toàn bộ stack:

- Proxy có chuyển Origin tới backend không?
- CDN có tôn trọng Vary: Origin không?
- Cache rule có bỏ qua Vary hoặc bỏ qua cookie/authorization không?
- Error response có mang CORS header nhất quán không?
- Response từ origin A có thể được phục vụ cho origin B không?
- Purge và invalidation có hoạt động sau khi policy thay đổi không?

Cấu hình CDN có thể override cache behavior. Xác minh response cuối cùng từ edge, không chỉ response ở backend.

## 9. CORS không phải authentication, authorization hay CSRF protection

CORS kiểm soát việc browser cho JavaScript đọc response cross-origin. Nó không phải cơ chế xác minh danh tính hoặc quyền của request.

| Cơ chế | Câu hỏi được trả lời |
|---|---|
| Authentication | Ai đang gửi request? |
| Authorization | Actor có quyền thực hiện action trên resource này không? |
| CORS | JavaScript từ origin này có được đọc response không? |
| CSRF protection | Request có được khởi tạo theo luồng hợp lệ của người dùng/ứng dụng không? |
| SameSite cookie | Browser có gửi cookie trong site context này không? |

Một request cross-origin có thể được gửi dù browser không cho JavaScript đọc response. Form submission và một số simple request có thể được gửi mà không cần preflight. Nếu endpoint thực hiện thay đổi trạng thái dựa trên cookie, phải có CSRF protection phù hợp: token, kiểm tra Origin/Referer theo policy, SameSite như lớp bổ sung và các biện pháp khác theo threat model.

Không dùng CORS allowlist làm bằng chứng rằng request đến từ người dùng tin cậy. Non-browser client có thể tự đặt Origin, và attacker có thể gửi request trực tiếp tới API.

### Authorization luôn ở server

Ngay cả khi request đến từ origin được allowlist, user có thể không có quyền xem resource. API phải xác thực session/token và kiểm tra actor, tenant, ownership, role và trạng thái resource ở server. Không cho phép chỉ vì origin nằm trong danh sách.

## 10. Xử lý nhiều môi trường và origin động

Ứng dụng thường có local, development, staging, production và tenant-specific domain. Không nên cho client tự đăng ký hoặc gửi một origin rồi được tin ngay.

### Cấu hình theo môi trường

- Dùng cấu hình deployment được review cho từng môi trường.
- Không đưa localhost, wildcard hoặc staging origin vào production nếu không có lý do.
- Tách allowlist của admin và user portal.
- Không dùng dữ liệu request để tự thêm origin.
- Kiểm tra config lúc startup và audit thay đổi.
- Giữ danh sách nhỏ, có owner và quy trình thu hồi origin cũ.

### Tenant custom domain

Nếu sản phẩm hỗ trợ custom domain, origin hợp lệ có thể đến từ registry tenant đã xác minh. Trước khi cho phép:

1. Xác minh quyền kiểm soát domain theo quy trình sản phẩm.
2. Canonicalize domain/host theo chuẩn.
3. Gắn domain với tenant và trạng thái đã xác minh.
4. Kiểm tra domain còn hoạt động và chưa bị thu hồi.
5. Chỉ cho phép scheme/port được hỗ trợ.
6. Cache registry có TTL và cơ chế invalidation.
7. Kiểm tra tenant scope trong authorization; CORS chỉ là policy browser.

Không chấp nhận bất kỳ subdomain nào chỉ vì nó kết thúc bằng tên miền công ty. Subdomain takeover hoặc DNS thay đổi có thể biến một host từng tin cậy thành nơi attacker kiểm soát.

## 11. Response lỗi và các endpoint đặc biệt

CORS middleware cần được áp dụng nhất quán cho response thành công, lỗi validation, lỗi authentication và lỗi server theo policy. Nếu browser gọi API hợp lệ nhưng response lỗi thiếu CORS header, JavaScript có thể chỉ thấy lỗi CORS chung thay vì mã lỗi API. Điều này gây khó chẩn đoán.

Tuy nhiên, không thêm CORS header cho origin không được phép chỉ để làm lỗi dễ đọc. Giữ policy giống nhau trên mọi status code.

Các trường hợp cần review riêng:

- Redirect 3xx: Location không được tạo từ Host/Origin không tin cậy.
- File download: response có Content-Disposition và CORS expose header chỉ khi cần.
- Streaming/SSE: header CORS phải được đặt trước khi stream bắt đầu.
- WebSocket: WebSocket handshake có Origin nhưng không sử dụng CORS response flow như Fetch; server cần kiểm tra Origin theo policy riêng và xác thực session.
- Webhook: CORS không bảo vệ endpoint server-to-server.
- Error tracker/debug endpoint: không mở CORS rộng cho dữ liệu nội bộ.

Nếu JavaScript cần đọc response header không nằm trong danh sách safelisted, cấu hình Access-Control-Expose-Headers với allowlist field cụ thể. Không expose toàn bộ header tùy tiện.

## 12. Ví dụ cấu hình hoàn chỉnh theo route

Ví dụ Node-style pseudocode cho một route user profile:

~~~javascript
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://admin.example.com"
]);

const allowedMethods = new Set(["GET", "PATCH"]);
const allowedRequestHeaders = new Map([
  ["content-type", "Content-Type"],
  ["x-request-id", "X-Request-Id"]
]);

function applyVary(response, additions) {
  const current = response.getHeader("Vary");
  const tokens = new Set(
    String(current || "")
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean)
      .map((value) => value.toLowerCase())
  );

  for (const value of additions) {
    tokens.add(value.toLowerCase());
  }

  if (tokens.has("*")) {
    response.setHeader("Vary", "*");
    return;
  }

  response.setHeader("Vary", [...tokens].join(", "));
}

function handleCors(request, response) {
  applyVary(response, ["Origin"]);
  if (request.method === "OPTIONS") {
    applyVary(response, [
      "Access-Control-Request-Method",
      "Access-Control-Request-Headers"
    ]);
  }

  const origin = parseSerializedOrigin(request.headers.origin);

  if (!origin || !allowedOrigins.has(origin)) {
    return { allowed: false };
  }

  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Allow-Credentials", "true");
  response.setHeader("Access-Control-Expose-Headers", "X-Request-Id");

  if (request.method !== "OPTIONS") {
    return { allowed: true };
  }

  const requestedMethod =
    String(request.headers["access-control-request-method"] || "").toUpperCase();

  if (!allowedMethods.has(requestedMethod)) {
    return { allowed: false };
  }

  const requestedHeaders = String(
    request.headers["access-control-request-headers"] || ""
  );

  const selectedHeaders = selectAllowedHeaders(requestedHeaders);

  if (selectedHeaders === null) {
    return { allowed: false };
  }

  response.setHeader(
    "Access-Control-Allow-Methods",
    [...allowedMethods].join(", ")
  );
  if (selectedHeaders.length > 0) {
    response.setHeader(
      "Access-Control-Allow-Headers",
      selectedHeaders.join(", ")
    );
  }
  response.setHeader("Access-Control-Max-Age", "600");

  return { allowed: true, preflight: true };
}
~~~

Đây là pseudocode để minh họa policy; cách framework kết thúc OPTIONS, xử lý header duplicate, merge Vary và gắn CORS vào error response phải được triển khai theo framework thực tế. Route public không dùng cookie có thể không cần Access-Control-Allow-Credentials. Với route nhạy cảm, authentication, authorization và CSRF protection vẫn chạy độc lập.

## 13. Kiểm thử CORS

Kiểm thử cần bao phủ cả response server tạo và quyết định cuối cùng của browser.

### Ma trận Origin

| Origin request | Kết quả mong đợi |
|---|---|
| Origin HTTPS chính xác trong allowlist | Trả đúng origin đó |
| Origin khác host | Không có Access-Control-Allow-Origin |
| Origin khác scheme | Không được phép |
| Origin khác port | Không được phép nếu port không nằm trong allowlist |
| Origin chứa domain tin cậy ở path/query | Không được phép |
| Origin chứa userinfo hoặc host giả | Không được phép |
| Origin null | Từ chối theo policy mặc định |
| Origin malformed hoặc duplicate | Từ chối/ xử lý lỗi theo policy rõ |
| Không có Origin | Không thêm CORS header; xử lý request theo auth/authz bình thường |

### Ma trận request

- Simple GET/POST.
- PUT/PATCH/DELETE cần preflight.
- Custom request header được phép và không được phép.
- Content-Type simple và non-simple.
- Credential include và omit.
- Preflight cache trước/sau khi allowlist thay đổi.
- Response 2xx, 4xx, 5xx và redirect.
- Request từ origin allowlisted nhưng user không có quyền.
- Request cross-site thử CSRF.
- Request qua CDN/reverse proxy và cache hit/miss.

### Kiểm tra bằng browser

Dùng browser automation hoặc DevTools để xác minh:

- JavaScript được đọc response chỉ khi CORS policy cho phép.
- Credential có được gửi theo Fetch mode, cookie flags và browser privacy policy.
- Preflight được browser gửi và cache đúng.
- Console/Network hiển thị response header thực tế.
- Origin bị từ chối không đọc được response.
- CORS header không bị proxy thêm hoặc ghi đè.
- Response cache không trộn origin hoặc user.

Curl hoặc HTTP client có thể kiểm tra header server trả về nhưng không thực thi same-origin policy/CORS như browser. Vì vậy, test bằng curl không thay thế browser test.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn hoặc sai behavior | Cách xử lý |
|---|---|---|
| Phản chiếu mọi Origin | Website tùy ý có thể được đọc response | Parse và so sánh với allowlist |
| Dùng includes/endsWith | Có thể match host giả hoặc domain không cùng ranh giới | So sánh origin đầy đủ |
| Dùng wildcard với credential | Không hợp lệ cho credentialed CORS và mở quyền quá rộng | Origin cụ thể; bật credentials có chọn lọc |
| Cho phép Origin null mặc định | Opaque origin có thể đến từ ngữ cảnh không mong muốn | Từ chối trừ use case đã review |
| Allowlist chỉ chứa hostname | Bỏ qua scheme và port | Lưu serialized origin đầy đủ |
| Regex domain lỏng | Có thể cho phép attacker subdomain hoặc suffix giả | Exact allowlist; nếu pattern thì parse host và kiểm tra label |
| Phản chiếu requested method/header | Client có thể yêu cầu method/header ngoài policy | Allowlist theo route |
| Quên Vary: Origin | Cache có thể dùng nhầm CORS response variant | Merge Vary và test qua CDN |
| Ghi đè Vary hiện có | Mất cache variation khác | Merge token không phân biệt hoa thường |
| Bật credentials cho mọi route | Tăng phạm vi đọc response có cookie | Policy route cụ thể |
| Nghĩ CORS ngăn request gửi đi | Simple request vẫn có thể được gửi | CSRF protection và authorization |
| Dùng CORS thay authorization | Origin allowlisted không chứng minh actor có quyền | Kiểm tra actor/resource ở server |
| Chỉ test bằng curl | Không mô phỏng browser enforcement | Browser automation và DevTools |
| Quên error response | Frontend không đọc được lỗi API hợp lệ | Áp dụng policy nhất quán cho status code |
| Tin CORS bảo vệ WebSocket/webhook | Các protocol/luồng này có cơ chế riêng | Kiểm tra Origin và xác thực riêng |

## 15. Checklist thiết kế và code review

- [ ] Allowlist chứa serialized origin chính xác gồm scheme, host và port.
- [ ] Cấu hình allowlist được validate/canonicalize lúc startup.
- [ ] Origin request được parse; không dùng substring, prefix hoặc suffix match lỏng lẻo.
- [ ] Origin null, malformed, duplicate hoặc thiếu được xử lý theo policy rõ.
- [ ] Origin không được phép không nhận Access-Control-Allow-Origin.
- [ ] Không phản chiếu Origin tùy ý và không fallback sang wildcard.
- [ ] Wildcard chỉ dùng cho tài nguyên công khai không credential khi có chủ đích.
- [ ] Credentialed CORS dùng origin cụ thể và Access-Control-Allow-Credentials chỉ bật ở route cần thiết.
- [ ] Cookie Secure, SameSite, Domain/Path và browser privacy được kiểm thử riêng.
- [ ] Preflight method và request header được chọn từ allowlist theo route.
- [ ] Không phản chiếu Access-Control-Request-Method hoặc Access-Control-Request-Headers tùy ý.
- [ ] Vary: Origin được merge; preflight Vary gồm các request header làm thay đổi response.
- [ ] Cache-Control và CDN cache key không làm lộ response cá nhân.
- [ ] CORS header nhất quán trên response thành công, lỗi và redirect theo policy.
- [ ] Authorization, authentication và CSRF protection vẫn được thực hiện độc lập.
- [ ] WebSocket, webhook, streaming và custom domain có policy riêng.
- [ ] Có browser test cho allowed/denied origin, credentials, preflight, cache và proxy.

## Kết luận

Allowlist origin chính xác là nền tảng của CORS an toàn. Parse Origin thành scheme, host và port; so sánh với danh sách đã canonicalize; từ chối origin không hợp lệ hoặc không được phép; không phản chiếu tùy ý và không dùng wildcard cho response có credential. Kiểm soát riêng preflight method/header, merge Vary: Origin và xác minh cache qua proxy/CDN. CORS chỉ quyết định browser có thể đọc response cross-origin; authentication, authorization và CSRF protection vẫn phải bảo vệ API.
