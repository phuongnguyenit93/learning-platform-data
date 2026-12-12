# Không trả dữ liệu nhạy cảm cho origin không tin cậy

Ứng dụng web thường có nhiều origin: trang chính, trang quản trị, cổng đối tác, ứng dụng di động chạy trong WebView và các dịch vụ tích hợp. Một trang ở origin khác có thể gửi request tới API của ứng dụng. Chính sách same-origin của trình duyệt hạn chế cách JavaScript đọc dữ liệu cross-origin; CORS cho phép server công bố những origin nào được phép đọc response. Nếu cấu hình CORS quá rộng, đặc biệt khi cho phép credentials hoặc phản chiếu origin tùy ý, dữ liệu riêng tư có thể bị đọc bởi một website không đáng tin cậy.

CORS không phải cơ chế xác thực hoặc phân quyền. Nó không ngăn mọi request được gửi tới server, không bảo vệ API khỏi HTTP client ngoài trình duyệt và không thay thế kiểm tra quyền trên từng tài nguyên. Vì vậy, bảo vệ dữ liệu cross-origin cần kết hợp allowlist origin chính xác, response DTO tối thiểu, authentication, authorization, kiểm soát cookie/CSRF và chính sách cache phù hợp.

Bài học này thuộc phạm vi CORS và cross-origin output. Trọng tâm là quyết định origin nào được phép đọc dữ liệu, tránh trả thông tin nhạy cảm cho origin không tin cậy và kiểm thử cả response thành công lẫn lỗi trong các luồng có và không có credentials.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Giải thích origin gồm scheme, host và port.
- Phân biệt same-origin policy, CORS, authentication, authorization và CSRF protection.
- Thiết kế allowlist origin theo môi trường và mục đích.
- Tránh wildcard hoặc phản chiếu origin tùy ý trong response có dữ liệu nhạy cảm.
- Hiểu tác động của Access-Control-Allow-Credentials và cookie.
- Xử lý preflight OPTIONS và các header CORS chính xác.
- Áp dụng response DTO và field-level authorization trước khi trả dữ liệu.
- Kiểm soát origin null, subdomain, redirect và cache variation.
- Kiểm thử browser behavior, API authorization và CORS headers trên production-like environment.

## 1. Origin và same-origin policy

Origin của một URL được xác định bởi ba thành phần:

- Scheme: ví dụ http hoặc https.
- Host: hostname hoặc địa chỉ IP.
- Port: cổng hiệu lực của kết nối.

Ba URL sau có origin khác nhau:

~~~text
https://app.example.test
https://api.example.test
http://app.example.test
~~~

URL đầu và URL thứ hai khác host. URL thứ nhất và URL thứ ba khác scheme. Hai URL cùng scheme và host nhưng dùng port khác nhau cũng là hai origin khác nhau.

Same-origin policy là một nhóm quy tắc của trình duyệt giới hạn cách tài liệu hoặc script từ một origin tương tác với tài nguyên ở origin khác. CORS là cơ chế để server chỉ rõ một số response cross-origin có thể được JavaScript của origin được phép đọc.

### 1.1 CORS kiểm soát điều gì?

CORS chủ yếu quyết định trình duyệt có cho JavaScript ở origin gọi request đọc response hay không. Nó không phải firewall và không đảm bảo request không tới server.

Ví dụ:

1. Một trang không tin cậy gửi request tới API.
2. Server có thể nhận và xử lý request.
3. Server trả response kèm hoặc không kèm CORS headers.
4. Trình duyệt quyết định JavaScript ở trang đó có được phép đọc response hay không.

Nếu CORS không cho phép origin, trình duyệt thường chặn JavaScript đọc response. Nhưng request đơn giản có thể đã được gửi và có thể đã gây side effect. Do đó, không dựa vào CORS để ngăn thao tác ghi hoặc thay đổi trạng thái.

### 1.2 CORS không thay authentication và authorization

Một API phải tự xác thực caller và kiểm tra quyền trên từng tài nguyên, bất kể request đến từ browser, mobile app, server-to-server hay công cụ dòng lệnh.

Không dùng kiểm tra Origin làm bằng chứng danh tính. Header Origin có thể không có trong một số request và không phải credential. Client ngoài trình duyệt có thể tự đặt header này.

Quy tắc:

- Authentication xác định caller là ai.
- Authorization quyết định caller được làm gì và đọc tài nguyên nào.
- CORS điều khiển browser có cho script từ origin khác đọc response hay không.
- CSRF protection giảm nguy cơ browser tự gửi request có credentials ngoài ý muốn.
- Response filtering quyết định field nào được gửi ra.

Các lớp này bổ sung cho nhau và không thể thay thế lẫn nhau.

## 2. Không trả dữ liệu nhạy cảm cho origin không tin cậy

Một response nhạy cảm có thể chứa:

- Thông tin cá nhân, email, số điện thoại hoặc địa chỉ.
- Hồ sơ, hóa đơn, đơn hàng hoặc dữ liệu tài chính.
- Session state, account status hoặc thông tin bảo mật.
- Internal note, risk score, moderation state hoặc metadata quản trị.
- Tenant identifier và dữ liệu thuộc tổ chức khác.
- Access token, refresh token, API key hoặc secret.
- Dữ liệu nghiệp vụ mà caller không có quyền xem.

Nếu origin không nằm trong allowlist cho use case đó, server không nên công bố CORS permission cho origin ấy. Nhưng ngay cả origin được allow cũng chỉ nên nhận các field mà caller được phép đọc.

### 2.1 Hai câu hỏi phải được trả lời riêng

**Origin này có được phép đọc response từ browser không?**

Được quyết định bởi CORS policy của endpoint và loại request.

**Caller này có được phép xem object và từng field không?**

Được quyết định bởi authentication, authorization, tenant scope và response DTO.

Ví dụ, một portal đối tác có thể được phép đọc trạng thái giao hàng của đơn hàng được chia sẻ, nhưng không được đọc email khách hàng, giá vốn hoặc internal note. CORS allowlist của portal không tự cấp quyền xem mọi field của đơn hàng.

### 2.2 Giảm thiểu dữ liệu trước khi serialize

Tạo response DTO bằng allowlist:

~~~ts
type SharedOrderResponse = {
  orderId: string;
  status: string;
  estimatedDelivery: string | null;
};

function toSharedOrderResponse(order: Order, viewer: Viewer): SharedOrderResponse {
  assertCanReadSharedOrder(viewer, order);

  return {
    orderId: order.publicId,
    status: order.publicStatus,
    estimatedDelivery: order.estimatedDelivery
  };
}
~~~

Không serialize toàn bộ entity rồi trông chờ CORS bảo vệ field. CORS chỉ ảnh hưởng khả năng browser script đọc response; dữ liệu vẫn được gửi từ server và có thể bị ghi ở proxy, log hoặc client khác.

## 3. Thiết kế allowlist origin

Allowlist nên chứa origin chính xác đã được phê duyệt cho một mục đích cụ thể. Không dùng kiểm tra chuỗi lỏng lẻo như contains hoặc endsWith mà không phân tích hostname.

Ví dụ danh sách:

~~~ts
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://partner.example.test"
]);
~~~

Đọc Origin từ request, parse và so sánh origin chuẩn hóa với danh sách:

~~~ts
function isAllowedOrigin(rawOrigin: string | undefined): boolean {
  if (!rawOrigin || rawOrigin === "null") {
    return false;
  }

  try {
    const parsed = new URL(rawOrigin);

    if (parsed.origin !== rawOrigin) {
      return false;
    }

    return allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
~~~

Đoạn code minh họa policy origin chính xác. Hãy kiểm tra hành vi parser và chuẩn hóa theo framework đang dùng; không tự ghép scheme, host và port từ chuỗi chưa được parse.

### 3.1 Tránh suffix matching sai

Kiểm tra như sau là không an toàn:

~~~ts
if (origin.endsWith("example.test")) {
  allow();
}
~~~

Nó có thể chấp nhận hostname giả có suffix giống domain hợp lệ, chẳng hạn attacker-example.test. Ngay cả khi kiểm tra ranh giới dấu chấm, wildcard toàn bộ subdomain vẫn có thể mở rộng quyền cho môi trường hoặc tenant không đáng tin.

Nếu thực sự cần subdomain, parse URL rồi kiểm tra hostname theo ranh giới DNS và policy rõ ràng. Cân nhắc chỉ cho phép một tập subdomain cụ thể. Không chấp nhận hostname do người dùng đăng ký hoặc tenant tự cấu hình nếu chưa có quy trình xác minh quyền sở hữu.

### 3.2 Origin là tuple, không phải URL tùy ý

Origin không bao gồm path, query hoặc fragment. So sánh origin đã parse, không so sánh một URL đầy đủ với danh sách origin.

Ví dụ hai URL sau cùng origin:

~~~text
https://app.example.test/home
https://app.example.test/settings?tab=security
~~~

Không đưa path vào allowlist CORS. Nếu một phần API cần policy khác nhau, áp dụng policy theo route/resource ở server.

### 3.3 Phân biệt môi trường

Không dùng chung allowlist development và production một cách vô điều kiện.

- Development có thể dùng localhost origin cụ thể.
- Staging nên có origin riêng và dữ liệu thử nghiệm.
- Production chỉ chứa origin đã được phê duyệt.
- Preview deployment cần thời hạn và phạm vi rõ ràng.
- Origin thử nghiệm không nên được phép đọc dữ liệu production.

Không thêm wildcard để tiện cho preview. Quản lý origin qua cấu hình có kiểm soát, review thay đổi và audit.

## 4. Wildcard và phản chiếu origin

Header sau cho phép mọi origin đọc response không credentialed trong những điều kiện CORS tương ứng:

~~~http
Access-Control-Allow-Origin: *
~~~

Không dùng wildcard cho response chứa dữ liệu nhạy cảm hoặc endpoint dựa vào credentials. Trình duyệt không cho phép kết hợp wildcard origin với Access-Control-Allow-Credentials: true theo quy tắc CORS; cấu hình như vậy không cấp quyền credentialed read.

Một lỗi nguy hiểm khác là phản chiếu bất kỳ Origin nào:

~~~ts
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Nếu không kiểm tra allowlist, server có thể cho một website do attacker kiểm soát đọc response bằng session cookie của người dùng.

### 4.1 Phản chiếu chỉ sau allowlist

Nếu cần phản hồi origin cụ thể, chỉ đặt Access-Control-Allow-Origin sau khi xác nhận origin chính xác nằm trong allowlist:

~~~ts
const origin = req.headers.origin;

if (origin && isAllowedOrigin(origin)) {
  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Vary", "Origin");
}
~~~

Không phản chiếu origin chỉ vì request có header Origin. Không dùng regex lỏng hoặc danh sách suffix không có ranh giới hostname.

### 4.2 Không kết hợp wildcard với credentials

Đối với request có credentials, response cần chỉ rõ origin được phép, không dùng wildcard:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Chỉ bật credentials nếu use case cần cookie hoặc HTTP authentication và origin đã được phê duyệt. Không bật credentials toàn cục cho mọi route.

## 5. Credentialed request và cookie

Browser fetch/XHR có thể gửi credentials cross-origin theo cấu hình của client và chính sách cookie. Với Fetch API, mode credentials thường được đặt rõ bằng include khi cần gửi cookie cross-origin.

Ví dụ:

~~~js
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
~~~

Để JavaScript đọc response credentialed, server phải cho phép origin cụ thể và khai báo Access-Control-Allow-Credentials: true. Client cũng phải dùng cấu hình credentials phù hợp.

### 5.1 Cookie SameSite

Cookie có thuộc tính SameSite ảnh hưởng việc browser gửi cookie trong ngữ cảnh cross-site:

- Strict hạn chế gửi cookie trong phần lớn ngữ cảnh cross-site.
- Lax cho phép một số điều hướng top-level an toàn theo quy tắc browser.
- None cho phép gửi trong ngữ cảnh cross-site khi các điều kiện browser yêu cầu, thường phải kèm Secure.

SameSite là một lớp giảm CSRF, không thay thế CSRF token hoặc authorization. Khái niệm site khác origin: hai subdomain có thể khác origin nhưng cùng site theo cách browser xác định. Vì vậy, SameSite không phải công cụ thay CORS.

### 5.2 CORS không ngăn CSRF

Một form cross-site hoặc request đơn giản có thể được gửi tới server dù script không đọc được response. Nếu endpoint dùng cookie tự động gửi và thực hiện side effect, attacker có thể tìm cách kích hoạt hành động.

Với thao tác thay đổi trạng thái:

- Dùng CSRF token hoặc cơ chế chống CSRF phù hợp.
- Kiểm tra Origin/Referer như tín hiệu bổ sung theo threat model.
- Dùng SameSite cookie phù hợp.
- Không dùng GET cho thao tác ghi.
- Kiểm tra authentication và authorization.
- Không cho CORS preflight thành điều kiện duy nhất để cho phép side effect.

## 6. Preflight và các header CORS

Trước một số cross-origin request, browser gửi preflight OPTIONS để hỏi server có cho phép method và request headers hay không. Preflight thường xuất hiện khi request dùng method hoặc header không thuộc nhóm simple request, hoặc có content type không thuộc nhóm được xem là safelisted.

Ví dụ request preflight:

~~~http
OPTIONS /api/account HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Response minh họa:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
~~~

Preflight không mang nghĩa server đã xác thực user hoặc xác nhận user có quyền truy cập object. Nó chỉ là bước kiểm tra browser có thể gửi request cross-origin theo policy hay không.

### 6.1 Các header thường dùng

| Header | Ý nghĩa |
|---|---|
| Access-Control-Allow-Origin | Origin được phép đọc response |
| Access-Control-Allow-Credentials | Cho phép browser expose response của request có credentials theo policy |
| Access-Control-Allow-Methods | Các method được phép cho request cross-origin |
| Access-Control-Allow-Headers | Các request header không safelisted được phép |
| Access-Control-Expose-Headers | Response header mà JavaScript được phép đọc |
| Access-Control-Max-Age | Thời gian browser có thể cache kết quả preflight |
| Access-Control-Request-Method | Method mà browser muốn dùng trong request thật |
| Access-Control-Request-Headers | Các request header mà browser muốn gửi |

Không nhầm request headers với response headers. Server trả Allow-Methods và Allow-Headers trong preflight response; browser gửi Request-Method và Request-Headers trong preflight request.

### 6.2 Không cho phép mọi method/header theo thói quen

Chỉ cho phép method và request headers mà client cần. Nếu endpoint chỉ hỗ trợ GET, không cần công bố DELETE hoặc PATCH.

Không đưa header nội bộ hoặc header quản trị vào allowlist toàn cục. Header Authorization thường cần được cho phép khi client gửi bearer token, nhưng điều đó không có nghĩa mọi origin được phép dùng token đó hoặc đọc dữ liệu trả về.

### 6.3 OPTIONS không được bỏ qua các lớp bảo vệ

Preflight thường không mang credentials theo cùng cách request thực tế. Server có thể xử lý OPTIONS trước authentication để trả policy CORS, nhưng không được xem preflight thành authorization cho request sau đó.

Request thật vẫn phải xác thực token/cookie, kiểm tra quyền, validate input và áp dụng rate limit. Không tạo một route OPTIONS tổng quát làm lộ cấu hình nội bộ hoặc cho phép method không được hỗ trợ.

## 7. Không công bố response header nhạy cảm

Ngay cả khi response body đã được lọc, response headers cũng có thể chứa metadata nhạy cảm.

Xem xét:

- X-Internal-User hoặc header debug tùy chỉnh.
- Header chứa tenant, account hoặc environment.
- Location URL chứa token hoặc mã truy cập.
- Content-Disposition chứa tên file cá nhân hoặc path.
- ETag được tạo từ dữ liệu nhạy cảm.
- Header Server hoặc X-Powered-By tiết lộ version.
- Header response tùy chỉnh có chứa internal ID.

CORS chỉ cho JavaScript đọc một số response headers theo mặc định. Header khác cần được công bố qua Access-Control-Expose-Headers. Không expose toàn bộ header tùy tiện.

Ví dụ:

~~~http
Access-Control-Expose-Headers: Content-Disposition, X-Request-Id
~~~

Chỉ expose header mà client cần. Trước khi expose, xác nhận giá trị không chứa token, path nội bộ hoặc thông tin cá nhân không cần thiết.

## 8. Origin null và các ngữ cảnh đặc biệt

Một số ngữ cảnh có thể gửi Origin: null, ví dụ tài liệu sandboxed hoặc một số URL scheme opaque origin. Không coi null là origin đáng tin cậy.

Không thêm chuỗi null vào allowlist để “sửa” lỗi tích hợp mà không hiểu nguồn request. Nếu sản phẩm có use case file/local sandbox, thiết kế một cơ chế trao đổi dữ liệu riêng, có token ngắn hạn và quyền tối thiểu.

Cẩn thận với:

- file:// URL.
- sandboxed iframe.
- data: URL và opaque origin.
- Browser extension origin.
- WebView và embedded browser.
- Local development origin.
- Redirect giữa các origin.

Không dùng Access-Control-Allow-Origin: null cho API trả dữ liệu nhạy cảm.

## 9. CORS và subdomain

Hai subdomain khác nhau là hai origin khác nhau, dù có thể cùng site. Một cấu hình cho phép mọi subdomain có thể vô tình tin cậy:

- Subdomain staging cũ.
- Subdomain preview do người dùng tạo.
- CNAME trỏ tới dịch vụ bên thứ ba.
- Subdomain chưa được sử dụng nhưng còn DNS record.
- Tenant vanity domain không được xác minh.
- Hệ thống marketing hoặc blog có CMS dễ bị chiếm quyền nội dung.

Không giả định mọi subdomain thuộc cùng tổ chức đều có mức độ tin cậy như nhau.

Nếu cần wildcard subdomain, cần quy trình xác minh ownership, kiểm soát DNS/CNAME, quản lý vòng đời và đánh giá khả năng takeover. Với dữ liệu nhạy cảm, allowlist origin cụ thể thường dễ kiểm soát hơn.

## 10. Redirect và CORS

Redirect có thể làm request đi qua origin khác. Browser áp dụng quy tắc CORS theo request/redirect chain và có thể chặn một số trường hợp khi header hoặc credential policy không phù hợp.

Không dùng redirect làm cách cấp quyền đọc dữ liệu. Endpoint trả dữ liệu nhạy cảm cần kiểm tra quyền trước khi redirect hoặc trả body. Không đưa token vào URL redirect nếu không có thiết kế an toàn.

Kiểm thử:

- Redirect cùng origin.
- Redirect sang origin khác.
- Redirect tới domain ngoài allowlist.
- Redirect có query chứa token hoặc thông tin cá nhân.
- Response lỗi sau redirect.
- Header CORS trên response cuối và các bước redirect theo browser behavior.

Không dựa vào việc browser chặn một redirect cụ thể để thay authorization hoặc ngăn server thực hiện side effect.

## 11. CORS và cache: Vary: Origin

Nếu server trả Access-Control-Allow-Origin khác nhau theo request Origin, response cần được cache đúng cách. Header Vary: Origin thông báo cho cache rằng representation có thể thay đổi theo Origin.

Ví dụ:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

Nếu không có Vary phù hợp, CDN hoặc proxy có thể cache response được tạo cho một origin rồi phục vụ cho origin khác. Hậu quả có thể là origin không được phép nhận header cho phép đọc response.

### 11.1 Cache response nhạy cảm

Vary: Origin không thay thế cache policy cho dữ liệu cá nhân. Với response phụ thuộc user/session:

- Dùng Cache-Control private hoặc no-store theo yêu cầu.
- Không đưa response cá nhân vào shared cache nếu cache key không phân tách an toàn.
- Không dựa vào Origin để phân biệt người dùng.
- Xem xét cookie, authorization và tenant context.
- Kiểm tra ETag/304 không tiết lộ dữ liệu cũ sau khi quyền thay đổi.
- Kiểm thử CDN và reverse proxy với nhiều origin và user khác nhau.

Không cho rằng CORS headers tự bảo vệ dữ liệu trong cache. Cache có thể phục vụ bytes response ngay cả khi browser script không được phép đọc một request mới.

## 12. CORS policy theo endpoint

Không nhất thiết mọi API dùng chung một CORS policy. Endpoint công khai, endpoint tài khoản, endpoint quản trị và endpoint tích hợp có thể cần chính sách khác nhau.

Ví dụ phân loại:

| Endpoint | Origin policy | Credentials | Dữ liệu |
|---|---|---|---|
| Public catalog | Có thể công khai rộng nếu dữ liệu thực sự công khai | Không cần | Dữ liệu công khai |
| User profile | Origin ứng dụng đã duyệt | Có thể cần cookie/token | DTO theo owner và permission |
| Admin API | Admin portal origin cụ thể | Theo thiết kế auth | Field quản trị theo quyền |
| Partner API | Partner origin được phê duyệt | Thường dùng cơ chế xác thực riêng | DTO giới hạn theo hợp đồng |
| Export/download | Có thể không cần browser CORS nếu tải cùng origin hoặc qua signed URL | Theo cơ chế tải | File đã kiểm tra quyền |

Nếu API không cần được gọi từ browser origin khác, không cấp CORS permission cho nó. CORS không phải tính năng bắt buộc phải bật cho mọi endpoint.

## 13. Cấu hình middleware an toàn

Cấu hình CORS nên tập trung, dễ review và có test. Tránh tự viết nhiều middleware khác nhau với allowlist không đồng bộ.

Ví dụ Express-style:

~~~ts
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://partner.example.test"
]);

function corsForApi(req, res, next) {
  const origin = req.headers.origin;

  if (origin && allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Vary", "Origin");
    res.setHeader("Access-Control-Allow-Credentials", "true");
    res.setHeader(
      "Access-Control-Allow-Methods",
      "GET, POST, PATCH"
    );
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Authorization, Content-Type, X-Request-Id"
    );
    res.setHeader(
      "Access-Control-Expose-Headers",
      "X-Request-Id"
    );
  }

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  next();
}
~~~

Ví dụ chỉ minh họa cấu trúc. Trong production:

- Xác thực Origin bằng parser và allowlist đầy đủ.
- Xử lý OPTIONS theo route/method thực sự được hỗ trợ.
- Không trả Allow-Methods/Headers quá rộng.
- Không bật credentials nếu endpoint không cần.
- Không để OPTIONS handler vô tình cho phép request thật.
- Đảm bảo response cho origin không được phép không chứa CORS permission.
- Cân nhắc Vary: Origin cả khi không match nếu cache behavior phụ thuộc request origin.
- Kiểm tra middleware order và error handler.

Dùng thư viện CORS được duy trì nếu framework có lựa chọn phù hợp, nhưng vẫn phải review cấu hình. Thư viện không thể tự biết origin nào đáng tin hoặc field nào nhạy cảm.

## 14. Authentication, token và CORS

Một số SPA dùng bearer token trong Authorization header; một số ứng dụng dùng cookie session. Hai mô hình có khác biệt:

- Bearer token cần client giữ và gửi rõ; nếu token bị đánh cắp, attacker có thể sử dụng ngoài browser.
- Cookie thường được browser tự gửi theo cookie policy; điều này làm CSRF trở thành mối quan tâm.
- CORS không bảo vệ token lưu trong localStorage khỏi XSS.
- CORS không ngăn một client ngoài browser gửi token hợp lệ.
- Allow-Headers Authorization chỉ cho phép browser gửi header đó; nó không xác minh token.
- Allow-Credentials liên quan browser credentials mode và không tự xác thực user.

Không chuyển token hoặc secret qua query string chỉ để tránh preflight. URL có thể xuất hiện trong history, logs, analytics và referrer.

## 15. Không tin origin thay cho danh tính client

Origin là thông tin do browser gửi trong một số request context. Server-to-server client có thể không gửi Origin hoặc có thể tự đặt header này. Một ứng dụng desktop/mobile cũng không nhất thiết chịu same-origin policy giống browser.

Vì vậy:

- Không dùng Origin để xác định user.
- Không dùng Referer làm credential.
- Không cấp quyền tài nguyên dựa trên domain gọi API.
- Không bỏ authentication vì origin nằm trong allowlist.
- Không bỏ authorization vì preflight đã thành công.
- Không coi CORS failure là bằng chứng request không được xử lý.

Origin allowlist là policy về browser read access, không phải client identity.

## 16. Kiểm thử CORS và dữ liệu nhạy cảm

Kiểm thử phải xác nhận cả header và nội dung response. Chỉ nhìn console error ở browser là chưa đủ.

### 16.1 Ma trận origin

| Origin gửi request | Có credentials | Kết quả mong đợi |
|---|---|---|
| Origin ứng dụng được duyệt | Không | CORS cho phép nếu endpoint hỗ trợ |
| Origin ứng dụng được duyệt | Có | Chỉ cho phép nếu endpoint cần credentials và policy cụ thể |
| Partner origin được duyệt | Có/không theo hợp đồng | Chỉ đọc DTO được cấp |
| Origin không nằm trong allowlist | Không | Không có ACAO cho phép đọc |
| Origin không nằm trong allowlist | Có | Không có ACAO/credentials permission |
| Origin null | Bất kỳ | Từ chối nếu không có use case được đánh giá riêng |
| Origin giả có suffix giống domain | Bất kỳ | Từ chối |
| Subdomain preview chưa duyệt | Bất kỳ | Từ chối |

### 16.2 Kiểm tra preflight

- OPTIONS với method được phép.
- OPTIONS với method không được phép.
- Request header nằm trong allowlist.
- Request header ngoài allowlist.
- Origin hợp lệ và origin không hợp lệ.
- Preflight cache hết hạn.
- Credentials mode phù hợp.
- Server trả status và CORS headers chính xác.

Không chỉ test preflight. Gửi request thật và xác nhận server vẫn thực hiện authentication/authorization.

### 16.3 Kiểm tra response body và headers

Dùng sentinel secret trong fixture, ví dụ INTERNAL_SENTINEL_7F3A, rồi xác nhận:

- Origin không tin cậy không nhận response CORS cho phép đọc.
- Origin được duyệt chỉ nhận field theo DTO.
- Không có password hash, reset token hoặc internal note.
- Response header không expose path hoặc internal ID.
- Access-Control-Expose-Headers chỉ liệt kê header cần thiết.
- Error response cũng tuân theo policy.
- Redirect và download không làm lộ token.
- Cache không trả response của user/origin khác.

### 16.4 Kiểm thử ngoài browser và trong browser

HTTP client như curl có thể xem response headers và body nhưng không thực thi same-origin policy của browser. Vì vậy cần hai loại test:

- API integration test để xác nhận server auth, authorization, response DTO và headers.
- Browser automation test để xác nhận JavaScript ở origin được phép hoặc không được phép đọc response đúng như policy.

Không kết luận API an toàn chỉ vì curl nhận response hoặc browser console báo CORS error. Cần xác nhận side effect, dữ liệu và quyền ở server.

## 17. Các lỗi triển khai thường gặp

- **Phản chiếu mọi Origin:** website attacker có thể được cấp quyền đọc response.
- **Dùng wildcard cho dữ liệu nhạy cảm:** mở quyền đọc rộng và không phù hợp credentialed CORS.
- **Bật credentials toàn cục:** cookie response có thể được expose cho origin ngoài dự kiến.
- **Dùng CORS thay authentication:** client ngoài browser vẫn gọi API.
- **Dùng CORS thay CSRF protection:** request có side effect vẫn có thể được gửi.
- **Cho rằng preflight thành công là đã có quyền:** request thật vẫn cần authorization.
- **Allow mọi subdomain:** subdomain staging hoặc tenant có thể không đáng tin.
- **Dùng endsWith hoặc contains:** có thể chấp nhận hostname giả.
- **Cho phép Origin null:** mở quyền cho opaque origin không được đánh giá.
- **Expose mọi response header:** có thể lộ metadata nội bộ.
- **Quên Vary: Origin:** cache có thể phục vụ header CORS sai origin.
- **Chỉ kiểm thử trên curl:** không kiểm tra browser enforcement.
- **Chỉ kiểm tra CORS console error:** không xác nhận server không thực hiện side effect.
- **Dùng response DTO chung cho mọi origin:** origin hợp lệ vẫn có thể nhận quá nhiều dữ liệu.
- **Cho phép origin test đọc production data:** mở đường rò rỉ từ preview/staging.

## 18. Checklist trước khi phát hành

- [ ] Origin được parse và so sánh chính xác theo scheme, host và port.
- [ ] Allowlist chỉ chứa origin được phê duyệt cho use case cụ thể.
- [ ] Không phản chiếu Origin tùy ý.
- [ ] Không dùng suffix matching hoặc regex hostname lỏng.
- [ ] Không dùng wildcard cho response nhạy cảm.
- [ ] Credentials chỉ bật trên endpoint thực sự cần và với origin cụ thể.
- [ ] Origin null bị từ chối trừ use case riêng được đánh giá.
- [ ] Allow-Methods và Allow-Headers chỉ chứa giá trị cần thiết.
- [ ] Preflight không được xem là authentication hoặc authorization.
- [ ] Request thật luôn kiểm tra identity, permission và tenant scope.
- [ ] CSRF protection được áp dụng cho thao tác dùng cookie credentials.
- [ ] Response DTO dùng allowlist và field-level authorization.
- [ ] Không serialize entity hoặc secret vào response rồi trông chờ CORS.
- [ ] Response headers nhạy cảm không được expose tùy tiện.
- [ ] Vary: Origin và Cache-Control phù hợp với cache behavior.
- [ ] CDN/proxy được test với nhiều origin, user và credential context.
- [ ] Redirect, error, GraphQL, download và response phụ tuân theo policy.
- [ ] Origin development/staging/preview không có quyền production ngoài policy.
- [ ] Có API integration test và browser automation test.
- [ ] Có test sentinel xác nhận field nhạy cảm không xuất hiện.
- [ ] CORS config được review và audit khi allowlist thay đổi.

## Kết luận

Không trả dữ liệu nhạy cảm cho origin không tin cậy bằng cách kết hợp CORS allowlist chính xác với authentication, authorization và response filtering. CORS chỉ điều khiển browser script nào được đọc response; nó không ngăn mọi request, không xác thực caller và không thay CSRF protection. Không phản chiếu Origin tùy ý, không dùng wildcard cho dữ liệu nhạy cảm và chỉ bật credentials cho origin cụ thể có nhu cầu. Lọc field trước serialization, giới hạn response headers, cấu hình Vary/cache đúng và kiểm thử cả browser lẫn API. Origin được phép đọc vẫn chỉ nên nhận đúng dữ liệu mà caller có quyền xem.
