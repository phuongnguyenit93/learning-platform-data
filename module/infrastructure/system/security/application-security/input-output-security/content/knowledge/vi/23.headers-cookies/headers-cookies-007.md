# Kiểm thử proxy và browser behavior

Header và cookie không chỉ là dữ liệu mà ứng dụng tạo ra. Chúng đi qua reverse proxy, load balancer, CDN, web server và trình duyệt; mỗi tầng có thể thêm, loại bỏ, chuẩn hóa hoặc diễn giải chúng theo quy tắc riêng. Một cấu hình đúng khi gọi trực tiếp backend vẫn có thể hoạt động sai khi đi qua proxy hoặc trên browser thực tế.

Kiểm thử proxy và browser behavior nghĩa là xác minh request/response trên toàn bộ đường đi mà người dùng thật sử dụng. Cần quan sát cả header do ứng dụng phát ra, header sau khi proxy biến đổi và hành vi cuối cùng của browser: cookie có được lưu và gửi lại không, redirect có giữ đúng origin không, cache có trả nhầm nội dung không, và security header có thực sự được trình duyệt áp dụng không.

Không nên kết luận an toàn chỉ từ unit test của handler hoặc response nhìn thấy ở backend. Hãy kiểm thử theo topology production, dùng browser thực, dữ liệu giả và các tài khoản/tenant thử nghiệm.

## Kết quả học tập

Sau bài này, bạn có thể:

- Mô tả đường đi request/response qua browser, proxy, gateway, CDN và backend.
- Phát hiện khác biệt giữa header ở ingress, backend và response cuối cùng.
- Kiểm tra Host, Forwarded, X-Forwarded-* và TLS termination theo ranh giới proxy tin cậy.
- Xác minh cookie được browser lưu, gửi, giới hạn phạm vi và xóa đúng policy.
- Kiểm tra SameSite, CORS, redirect, HSTS, CSP và cache trong browser thực tế.
- Nhận diện header lặp, cookie trùng tên và khác biệt parser giữa các tầng.
- Xây dựng ma trận kiểm thử tích hợp cho proxy, browser, HTTP version và cấu hình triển khai.

## 1. Vì sao phải kiểm thử qua toàn bộ đường đi

Một request thường đi qua nhiều tầng:

~~~text
Browser
   |
   | HTTPS request
   v
CDN / WAF (nếu có)
   |
   v
Load balancer / reverse proxy
   |
   | internal request
   v
Web server / application gateway
   |
   v
Application
   |
   | response headers + body
   v
Reverse proxy / CDN
   |
   | final response
   v
Browser
~~~

Mỗi tầng có thể tác động tới:

- Host và scheme mà ứng dụng nhìn thấy.
- Forwarded metadata về client IP, host và protocol.
- Path prefix, slash, percent-encoding và query.
- Header trùng, header bị gộp hoặc bị ghi đè.
- Set-Cookie, Location, Cache-Control và security headers.
- Nén, cache, redirect, TLS và connection protocol.

Browser tiếp tục áp dụng quy tắc riêng đối với cookie, CORS, HSTS, CSP, MIME, redirect, cache và URL. Một HTTP client đơn giản có thể cho thấy response header nhưng không mô phỏng đầy đủ hành vi bảo mật của browser.

### Ba điểm cần quan sát

| Điểm quan sát | Câu hỏi cần trả lời |
|---|---|
| Ingress/edge | Client gửi gì? Proxy đã xóa hoặc ghi đè header nào? |
| Backend/application | Ứng dụng nhận host, scheme, path và client metadata nào? |
| Egress/browser | Browser cuối cùng nhận header gì, lưu cookie gì và thực hiện hành vi nào? |

Không cần ghi lại bí mật để trả lời các câu hỏi này. Dùng request ID, trace ID và log có cấu trúc; che session cookie, Authorization và token.

## 2. Chuẩn bị môi trường kiểm thử giống production

Một bộ test đáng tin cần mô phỏng topology thật ở mức cần thiết:

- Cùng loại reverse proxy hoặc ingress controller.
- Cùng cách TLS termination và chuyển tiếp protocol.
- Cùng quy tắc rewrite host/path và forwarded header.
- Cùng cache layer hoặc CDN behavior nếu hệ thống sử dụng.
- Cùng policy cookie, CORS và security header.
- Một hoặc nhiều browser được hỗ trợ chính thức.
- Domain test có HTTPS hợp lệ nếu cần kiểm tra Secure cookie, HSTS hoặc SameSite.

Không dùng session, tài khoản, token hoặc dữ liệu khách hàng thật. Tạo tài khoản thử nghiệm với quyền khác nhau, tenant riêng và dữ liệu không nhạy cảm.

### Mô hình test tối thiểu

Có thể tổ chức ba môi trường:

1. **Backend direct:** truy cập ứng dụng trực tiếp trong mạng test để biết response do ứng dụng tạo.
2. **Through proxy:** truy cập qua đúng reverse proxy/gateway như production.
3. **Browser end-to-end:** mở URL công khai của môi trường test bằng browser và thực hiện luồng người dùng thực tế.

So sánh kết quả ở ba môi trường giúp tìm tầng đã làm thay đổi hành vi. Không nhất thiết phải mở backend trực tiếp cho người dùng hoặc expose backend production; chỉ dùng đường kiểm thử được kiểm soát.

## 3. Xác minh Host và forwarded metadata

Reverse proxy thường kết thúc kết nối TLS rồi gửi request nội bộ tới backend. Backend có thể nhận kết nối HTTP nội bộ dù browser dùng HTTPS. Proxy có thể cung cấp thông tin bên ngoài qua Host, Forwarded hoặc X-Forwarded-*.

Các field thường gặp:

- Host: authority của request HTTP/1.1.
- :authority: pseudo-header authority trong HTTP/2 và HTTP/3.
- Forwarded: metadata chuẩn hóa về for, host, proto.
- X-Forwarded-For: chuỗi địa chỉ client/proxy.
- X-Forwarded-Host: host bên ngoài theo proxy khai báo.
- X-Forwarded-Proto: scheme bên ngoài.
- X-Forwarded-Port: port bên ngoài trong một số triển khai.

Các header X-Forwarded-* không tự động đáng tin. Client có thể gửi chúng nếu edge không xóa hoặc ghi đè. Ứng dụng chỉ nên tin metadata từ proxy đã được cấu hình rõ và chỉ parse số hop/chuỗi proxy theo topology thực tế.

### Kiểm thử giả mạo forwarded header

Trong môi trường test, gửi request có giá trị giả:

~~~http
GET /account HTTP/1.1
Host: app.test.example
X-Forwarded-Host: attacker.invalid
X-Forwarded-Proto: http
X-Forwarded-For: 203.0.113.77
~~~

Kỳ vọng:

- Edge xóa hoặc ghi đè forwarded header do client tự gửi.
- Backend chỉ nhận metadata do proxy tin cậy tạo.
- Ứng dụng không tạo absolute URL, redirect hoặc cookie Domain dựa trên giá trị giả.
- Audit/log không xem địa chỉ do client khai báo là địa chỉ client đã xác minh.
- Request với Host không được phép bị từ chối hoặc ánh xạ theo host allowlist đã định nghĩa.

Địa chỉ trong ví dụ thuộc dải tài liệu; không dùng làm địa chỉ thật. Test phải xác nhận cả request backend nhận được và response browser nhìn thấy.

### Kiểm tra host injection và tenant routing

Nếu ứng dụng chọn tenant theo hostname, thử:

- Host hợp lệ của tenant A.
- Host hợp lệ của tenant B.
- Host lạ không nằm trong allowlist.
- Host chứa port khác.
- Host giả mạo qua X-Forwarded-Host.
- Host có chữ hoa/thường hoặc dấu chấm cuối theo policy.
- Request trực tiếp tới backend với Host không hợp lệ.

Ứng dụng không được dùng Host tùy ý để tạo link xác thực, reset password URL, cookie Domain hoặc xác định tenant nếu request chưa đi qua ranh giới tin cậy. Tenant mapping cần được kiểm tra server-side.

## 4. Kiểm thử TLS termination và scheme

Khi proxy kết thúc TLS, browser kết nối HTTPS tới proxy nhưng proxy có thể gọi backend bằng HTTP trên mạng nội bộ. Nếu backend không biết scheme bên ngoài là HTTPS, một số lỗi có thể xuất hiện:

- Redirect tạo ra URL http:// thay vì https://.
- Cookie Secure không được đặt hoặc middleware nghĩ request không an toàn.
- URL tuyệt đối trong email/response dùng sai scheme.
- HSTS không được gửi hoặc gửi sai host.
- Ứng dụng tin X-Forwarded-Proto từ client thay vì proxy.

### Ma trận kiểm thử

| Browser tới edge | Proxy tới backend | Kỳ vọng |
|---|---|---|
| HTTPS | HTTP nội bộ được bảo vệ | Ứng dụng nhận external scheme HTTPS từ proxy tin cậy |
| HTTPS | HTTPS nội bộ | External scheme vẫn là HTTPS; không nhầm scheme nội bộ |
| HTTP | HTTP | Redirect sang HTTPS nếu policy yêu cầu; không phát session cookie qua HTTP |
| HTTP | HTTPS | Không mặc định coi backend TLS là bằng chứng browser đã dùng HTTPS |

Kiểm thử các luồng đăng nhập, redirect sau đăng nhập, logout, callback và tải file. Quan sát Location, Set-Cookie, HSTS và URL được sinh trong body.

Chỉ bật chế độ trusted proxy cho địa chỉ hoặc network proxy xác định. Nếu bật trust quá rộng, client có thể tự khai báo X-Forwarded-Proto: https hoặc host tùy ý để ảnh hưởng hành vi bảo mật.

## 5. Kiểm thử cookie trong browser

Cookie có thể được server gửi đúng cú pháp nhưng browser không lưu hoặc không gửi lại vì domain, path, Secure, SameSite, expiry hoặc policy của browser.

Các thuộc tính cần kiểm tra:

| Thuộc tính | Điều cần xác minh |
|---|---|
| Secure | Cookie chỉ được gửi qua kết nối an toàn theo quy tắc browser |
| HttpOnly | JavaScript không đọc được cookie qua document.cookie |
| SameSite | Cookie được gửi đúng trong same-site/cross-site navigation và request |
| Domain | Cookie chỉ có phạm vi host/subdomain cần thiết; bỏ Domain để dùng host-only khi phù hợp |
| Path | Cookie chỉ được gửi cho path phù hợp; không coi Path là ranh giới authorization |
| Expires / Max-Age | Cookie hết hạn theo policy; Max-Age có ưu tiên khi cùng được đặt |
| Prefix __Host- | Browser yêu cầu Secure, Path=/ và không có Domain |
| Prefix __Secure- | Browser yêu cầu Secure khi chấp nhận cookie |

Không dựa vào mặc định của browser cho cookie nhạy cảm. Đặt thuộc tính tường minh theo yêu cầu ứng dụng và kiểm thử trên các browser được hỗ trợ.

### Kiểm tra cookie được lưu và gửi lại

Trong browser test:

1. Mở luồng đăng nhập qua HTTPS.
2. Quan sát response Set-Cookie trong Network panel.
3. Kiểm tra cookie xuất hiện trong cookie storage của đúng host.
4. Xác minh HttpOnly, Secure, SameSite, Domain/host-only, Path và expiry.
5. Gửi request tiếp theo tới endpoint cùng origin và xác nhận browser gửi cookie phù hợp.
6. Thử request cross-site và điều hướng top-level theo các kịch bản SameSite.
7. Đăng xuất, xác minh cookie bị xóa với cùng phạm vi Domain/Path và server-side session bị revoke.

Một cookie có thể bị browser từ chối dù header vẫn xuất hiện trong Network response. Hãy kiểm tra lý do blocked/excluded trong DevTools thay vì chỉ xem response text.

### Cookie trùng tên

Browser có thể lưu nhiều cookie cùng tên với Path hoặc Domain khác nhau. Khi gửi request, Cookie header có thể chứa nhiều cặp cùng tên; server/framework có thể chọn hoặc parse theo cách khác nhau.

Kiểm thử:

- Cookie cùng tên với Path khác nhau.
- Cookie cùng tên host-only và Domain-scoped.
- Cookie cũ còn tồn tại sau khi đổi Path/Domain.
- Logout xóa đúng các biến thể đã từng được đặt.
- Framework xử lý cookie trùng tên theo một quy tắc duy nhất và không để attacker tạo ambiguity.

Không dùng thứ tự cookie để quyết định quyền hoặc session. Tránh đặt nhiều cookie xác thực trùng tên trên các phạm vi khác nhau.

## 6. SameSite, CORS và browser credentials

SameSite và CORS giải quyết những vấn đề khác nhau:

- SameSite là quy tắc browser về việc gửi cookie trong một số ngữ cảnh site.
- CORS điều khiển việc JavaScript từ origin khác có thể đọc response hay không.
- credentials trong Fetch API điều khiển việc request cross-origin có dùng credential theo policy hay không.
- CSRF protection xác minh request có thuộc luồng ứng dụng mong đợi hay không.

Không suy ra CORS hoạt động đúng chỉ vì cookie có SameSite, hoặc ngược lại.

### Kiểm thử Fetch với credential

Với request same-origin, browser thường gửi credential theo mặc định. Với cross-origin, cần cấu hình credentials: "include" và server phải trả CORS headers hợp lệ cho origin cụ thể, đồng thời cấu hình credential phù hợp.

Ví dụ test trong browser:

~~~javascript
const response = await fetch("https://api.test.example/profile", {
  method: "GET",
  credentials: "include"
});
~~~

Server không được phản chiếu Origin tùy ý khi bật Access-Control-Allow-Credentials. Kiểm tra:

- Origin được allowlist chính xác.
- Access-Control-Allow-Origin không dùng wildcard với credential.
- Access-Control-Allow-Credentials chỉ bật khi cần.
- Vary: Origin được merge đúng nếu response thay đổi theo Origin.
- Preflight OPTIONS có method/header allowlist.
- Browser thực sự cho phép JavaScript đọc response, không chỉ server trả status 200.

CORS không phải authorization. Endpoint vẫn phải xác thực actor và kiểm tra quyền đối với dữ liệu.

### SameSite test matrix

Thử tối thiểu:

- Điều hướng top-level từ site khác.
- Form POST cross-site.
- Fetch/XHR cross-origin.
- Iframe hoặc embedded context nếu sản phẩm hỗ trợ.
- Subdomain cùng site nhưng khác origin.
- Cookie SameSite=Lax, Strict và None; Secure theo policy.

Kết quả phụ thuộc schemeful site, browser version và loại navigation. Ghi lại browser/version và top-level site của test. Không giả định mọi request từ subdomain đều là same-origin; origin còn phụ thuộc scheme và host/port.

## 7. Redirect và path rewrite qua proxy

Proxy có thể thêm hoặc bỏ path prefix, chuẩn hóa slash hoặc viết lại Location trong response. Ví dụ, public URL có prefix /app, còn backend nhận path /. Nếu middleware tạo redirect dựa trên path backend, browser có thể bị đưa tới URL thiếu prefix hoặc sang route khác.

Kiểm thử:

- Public path prefix và backend path sau rewrite.
- Slash cuối và slash lặp.
- Percent-encoded slash (%2F) và dot segment.
- Query parameter lặp và thứ tự query.
- Redirect tương đối và tuyệt đối.
- Redirect sau login, logout và session timeout.
- Host/scheme trong Location khi TLS kết thúc ở proxy.

Ứng dụng và proxy phải thống nhất quy tắc canonicalization. Không để một tầng kiểm tra path đã decode còn tầng khác route trên path chưa decode. Authorization cần áp dụng trên resource cuối cùng mà handler sử dụng.

### Redirect không được tin từ forwarded host

Nếu ứng dụng tạo absolute redirect, dùng public origin từ cấu hình hoặc metadata do trusted proxy xác minh. Không nối X-Forwarded-Host từ request vào Location mà không kiểm tra. Test bằng Host giả và forwarded header giả để chắc chắn response không chuyển sang domain ngoài.

## 8. Header bị thêm, xóa, gộp hoặc ghi đè

Proxy có thể thêm security headers, xóa header nội bộ hoặc thay giá trị header theo cấu hình. Middleware ở ứng dụng cũng có thể đặt header trước/sau handler. Kết quả cuối cùng mới là thứ browser áp dụng.

Các field nên kiểm tra:

- Content-Security-Policy
- Strict-Transport-Security
- X-Content-Type-Options
- Referrer-Policy
- Permissions-Policy
- Cache-Control
- Vary
- Location
- Set-Cookie
- Access-Control-Allow-Origin

### Header lặp

Một số header có thể xuất hiện nhiều lần hoặc có list semantics; một số field có quy tắc riêng và không thể gộp bằng dấu phẩy một cách tùy tiện. Set-Cookie đặc biệt cần được giữ thành các field riêng theo API/protocol; không gộp thành một dòng comma-separated vì thuộc tính Expires có dấu phẩy và semantics cookie không phải generic list.

Kiểm thử bằng cách:

- Xem header ở backend và ở edge response.
- Kiểm tra middleware không thêm duplicate CSP hoặc CORS policy mâu thuẫn.
- Xác minh nhiều Set-Cookie vẫn được browser nhận riêng.
- Xác minh Vary được merge thay vì ghi đè các token khác.
- Xác minh cache/security header không bị một tầng sau ghi đè.

### HTTP/1.1 so với HTTP/2 và HTTP/3

HTTP/2 và HTTP/3 biểu diễn header khác HTTP/1.1; tên header được truyền ở dạng chữ thường và các connection-specific header của HTTP/1.1 không được chuyển tiếp như cũ. Proxy có thể chuyển đổi giữa các protocol. Kiểm thử ít nhất protocol mà edge thực sự phục vụ và đảm bảo không có khác biệt về header semantics, cookie hoặc redirect.

Không tự tạo raw HTTP header block để thử trong production. Dùng test harness hoặc công cụ kiểm thử có kiểm soát và quan sát response cuối cùng.

## 9. Cache và dữ liệu cá nhân

Một response đúng ở backend có thể bị cache sai ở CDN hoặc reverse proxy. Rủi ro tăng khi response phụ thuộc cookie, Authorization, Origin, Host hoặc tenant.

Kiểm thử:

- Response cá nhân có Cache-Control phù hợp, ví dụ private hoặc no-store theo yêu cầu.
- Shared cache không lưu response xác thực rồi trả cho user khác.
- Vary bao gồm các request header thực sự làm thay đổi representation, chẳng hạn Origin khi dùng CORS reflection allowlist.
- Cache key không bỏ qua query parameter ảnh hưởng nội dung.
- Redirect và response lỗi không bị cache ngoài ý muốn.
- Set-Cookie response không bị chia sẻ qua cache theo cấu hình sai.
- Purge/invalidation hoạt động khi quyền hoặc dữ liệu thay đổi.

Thực hiện test với hai tài khoản và hai tenant riêng. Gửi request theo thứ tự A rồi B, B rồi A; so sánh body, header, cache status và request ID. Không dùng cùng một browser profile nếu cần tách cookie; dùng context/profile riêng.

Không mặc định mọi CDN đều bỏ qua cache khi có Cookie hoặc Authorization. Hành vi phụ thuộc cấu hình cache rule và provider; cần kiểm thử cấu hình thực tế.

## 10. HSTS và security header trong browser

Security header phải được đánh giá ở browser vì browser mới là nơi thực thi policy.

### HSTS

Strict-Transport-Security yêu cầu browser ghi nhớ policy HTTPS cho host trong thời hạn max-age. Nếu có includeSubDomains, policy áp dụng tới subdomain theo quy tắc HSTS. Chỉ gửi HSTS qua HTTPS; browser bỏ qua header HSTS nhận qua HTTP trong điều kiện chuẩn.

Kiểm thử:

- Header xuất hiện trên HTTPS response của đúng hostname.
- max-age và includeSubDomains khớp policy triển khai.
- Subdomain có thể phục vụ HTTPS trước khi bật includeSubDomains.
- Redirect HTTP sang HTTPS không tạo vòng lặp khi proxy/backend có TLS termination.
- Browser test sử dụng profile sạch hoặc xóa HSTS state phù hợp; HSTS được lưu nên test lặp trên profile cũ có thể cho kết quả khác.

Không bật includeSubDomains hoặc preload chỉ để làm test pass; đây là quyết định triển khai ảnh hưởng toàn bộ domain/subdomain.

### CSP và các header khác

Trong browser, kiểm tra CSP thực sự chặn nguồn script/style ngoài policy và báo cáo violation theo cấu hình. Kiểm tra X-Content-Type-Options: nosniff với tài nguyên có MIME type đúng. Kiểm tra Referrer-Policy bằng request tới origin khác trong môi trường test. Kiểm tra Permissions-Policy theo tính năng browser mà sản phẩm sử dụng.

Đọc header cuối cùng trong DevTools và kiểm tra browser console. Một header xuất hiện không chứng minh directive được cấu hình đúng hoặc browser hỗ trợ mọi tính năng.

## 11. Browser automation và quan sát thực tế

Unit test có thể xác minh hàm tạo header. Integration test có thể xác minh response qua proxy. Browser automation xác minh cookie, redirect, CORS và policy thực tế.

Một kịch bản Playwright minh họa:

~~~javascript
const context = await browser.newContext({
  ignoreHTTPSErrors: false
});

const page = await context.newPage();

const response = await page.goto("https://app.test.example/login");

if (!response || !response.ok()) {
  throw new Error("Login page did not load");
}

const cookies = await context.cookies("https://app.test.example");

const sessionCookie = cookies.find(
  (cookie) => cookie.name === "__Host-session"
);

if (!sessionCookie || !sessionCookie.httpOnly || !sessionCookie.secure) {
  throw new Error("Session cookie flags are incorrect");
}
~~~

Đây là ví dụ cấu trúc test; đăng nhập và kiểm tra SameSite/expiry cần bổ sung theo flow thực tế. Không tắt xác minh TLS trong test bình thường để tránh che lỗi certificate hoặc proxy.

### Quan sát bằng DevTools

Network panel giúp xem:

- Request URL, method và protocol.
- Request Cookie và response Set-Cookie.
- Status, Location và redirect chain.
- CORS preflight và response headers.
- Cache status, transfer size và timing.
- Blocked cookies cùng lý do browser từ chối.
- Security headers ở response cuối cùng.

Application/Storage panel giúp kiểm tra cookie đang được lưu với Domain, Path, expiry, Secure, HttpOnly và SameSite. Console giúp phát hiện CSP violation, mixed content, CORS error và lỗi cookie policy.

Không chia sẻ HAR hoặc screenshot chứa cookie, Authorization, query token hay dữ liệu cá nhân. Trước khi đính kèm artifact test, phải sanitize các header và URL nhạy cảm.

## 12. Ma trận kiểm thử proxy/browser

Một ma trận cơ bản:

| Nhóm | Biến thể | Kỳ vọng |
|---|---|---|
| Đường đi | Backend direct / through proxy / CDN | Header và routing theo policy nhất quán |
| TLS | HTTPS edge / HTTP backend / HTTPS backend | External scheme được nhận đúng; Secure cookie không bị mất |
| Host | Host hợp lệ / host lạ / forwarded host giả | Chỉ host được phép tạo tenant/link |
| Path | Prefix rewrite / slash / encoded slash / dot segment | Router và authorization nhất quán |
| Header | Header lặp / bị proxy ghi đè / middleware thêm | Không có duplicate hoặc policy mâu thuẫn |
| Cookie | Host-only / Domain / Path / Secure / HttpOnly / SameSite | Browser lưu và gửi đúng phạm vi |
| Cookie lifecycle | Login / rotation / logout / expiry | Session cũ không còn hợp lệ theo policy |
| CORS | Allowed / denied origin / preflight / credentials | Browser chỉ cho đọc response theo allowlist |
| Redirect | Relative / absolute / external / malformed | Chỉ đích được policy cho phép |
| Cache | User A / user B / tenant A / tenant B | Không có dữ liệu cá nhân bị dùng chung |
| Security headers | CSP / HSTS / nosniff / Referrer-Policy | Browser thực thi đúng policy |
| Protocol | HTTP/1.1 / HTTP/2 / HTTP/3 nếu hỗ trợ | Semantics không thay đổi ngoài ý muốn |
| Browser | Các browser/version được hỗ trợ | Kết quả nằm trong behavior matrix đã công bố |

Mỗi test nên ghi lại browser/version, proxy build/config version, protocol, hostname, route, account role và kết quả kỳ vọng. Không ghi giá trị cookie hoặc token.

## 13. Quy trình điều tra khi test khác nhau

Khi direct backend pass nhưng browser qua proxy fail, khoanh vùng theo thứ tự:

1. **Xác nhận request:** Browser thực sự gửi host, scheme, path, query, cookie và origin nào?
2. **Kiểm tra edge:** Proxy nhận request gì, xóa/ghi đè forwarded header nào, route tới backend nào?
3. **Kiểm tra backend:** Ứng dụng nhìn thấy scheme, host, path và trusted proxy metadata nào?
4. **Kiểm tra response backend:** Handler và middleware tạo status/header nào?
5. **Kiểm tra response edge:** Proxy/CDN có rewrite Location, Set-Cookie, CSP, Cache-Control hoặc Vary không?
6. **Kiểm tra browser:** Cookie bị block vì lý do gì, redirect đi đâu, CSP/CORS có lỗi gì, cache có hit không?
7. **So sánh protocol:** Hành vi có khác giữa HTTP/1.1 và HTTP/2/3 không?
8. **Tạo regression test:** Lưu request/response đã sanitize và test lại sau khi thay đổi cấu hình.

Dùng request ID xuyên suốt các tầng. Nếu proxy và backend tạo ID riêng, ghi mapping trong trace. Tránh debug bằng cách bật log raw Cookie hoặc Authorization.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Chỉ test backend trực tiếp | Bỏ qua rewrite và header của proxy | Test qua topology giống production |
| Tin mọi X-Forwarded-* | Client có thể giả metadata | Edge xóa/ghi đè; backend chỉ tin proxy xác định |
| Cho backend tự đoán external scheme | TLS termination có thể làm sai redirect/cookie | Cấu hình trusted proxy metadata và test HTTPS flow |
| Chỉ xem Set-Cookie trong response | Browser có thể từ chối cookie | Kiểm tra cookie storage và blocked reason |
| Dựa vào SameSite mặc định | Browser/version có thể khác nhau | Đặt rõ thuộc tính và test các context |
| Gộp nhiều Set-Cookie thành một | Cookie semantics và Expires có dấu phẩy | Dùng API giữ từng Set-Cookie field |
| Chỉ kiểm tra CORS bằng curl | Curl không thực thi CORS như browser | Dùng browser automation và kiểm tra JavaScript đọc response |
| Không test cache với hai user | Có thể rò response cá nhân | Test hai tài khoản/tenant và thứ tự request khác nhau |
| Thấy CSP header là kết luận an toàn | Directive có thể sai hoặc bị ghi đè | Kiểm tra browser console và hành vi chặn thực tế |
| Test HSTS trên profile cũ | Browser đã lưu policy trước đó | Dùng profile sạch và kiểm tra state HSTS |
| Bỏ qua protocol chuyển đổi | Proxy có thể thay semantics header | Test HTTP version được edge hỗ trợ |
| Ghi raw header để debug | Có thể lộ cookie/token hoặc control character | Log metadata đã sanitize và correlation ID |

## 15. Checklist kiểm thử và release

- [ ] Topology test bao gồm proxy/gateway/CDN giống production ở mức cần thiết.
- [ ] Backend direct và đường qua proxy được so sánh.
- [ ] Edge xóa/ghi đè forwarded header từ client; backend chỉ tin proxy đã cấu hình.
- [ ] Host, external scheme, port và tenant routing được kiểm tra bằng test hợp lệ và giả mạo.
- [ ] TLS termination không làm sai redirect, cookie Secure hoặc absolute URL.
- [ ] Path prefix, encoded slash, dot segment và query duplicate có behavior thống nhất.
- [ ] Header cuối cùng sau proxy không có duplicate hoặc policy mâu thuẫn.
- [ ] Nhiều Set-Cookie được giữ riêng và browser lưu đúng thuộc tính.
- [ ] Cookie host-only/Domain, Path, Secure, HttpOnly, SameSite và prefix được xác minh trong browser.
- [ ] Login, rotation, logout, expiry và revoke được test end-to-end.
- [ ] CORS allowlist, credentials và preflight được test bằng browser thật.
- [ ] Redirect cùng origin/đối tác và host giả được test qua edge.
- [ ] Cache được test với hai user/tenant; response cá nhân không bị chia sẻ.
- [ ] HSTS, CSP, nosniff, Referrer-Policy và Permissions-Policy được kiểm tra ở browser.
- [ ] HTTP/1.1, HTTP/2 và HTTP/3 được test nếu edge hỗ trợ.
- [ ] Browser/version được ghi nhận; cookie blocked reason và console violation được kiểm tra.
- [ ] HAR, screenshot và log không chứa cookie, token hoặc dữ liệu nhạy cảm.
- [ ] Regression test được chạy sau thay đổi proxy, framework, CDN hoặc browser support.

## Kết luận

Proxy và browser là một phần của ranh giới bảo mật HTTP. Ứng dụng có thể tạo header đúng nhưng proxy vẫn rewrite hoặc gộp sai; server có thể gửi Set-Cookie nhưng browser vẫn từ chối; CORS có thể trả status thành công nhưng JavaScript vẫn không được đọc response. Hãy kiểm thử từ edge tới browser, xác minh forwarded metadata chỉ đến từ proxy tin cậy, kiểm tra cookie trong storage và request thực tế, và thử redirect, CORS, cache cùng security header trên browser được hỗ trợ. Ghi nhận phiên bản và topology, dùng dữ liệu giả, che bí mật trong log, rồi giữ các kịch bản này thành regression tests cho mọi thay đổi proxy hoặc cấu hình HTTP.
