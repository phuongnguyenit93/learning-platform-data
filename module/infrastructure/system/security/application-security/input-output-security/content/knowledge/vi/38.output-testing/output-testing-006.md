# Test CORS, CSP và browser rendering

Một ứng dụng có thể có unit test cho validator và kiểm tra header bằng HTTP client nhưng vẫn gặp lỗi bảo mật khi chạy trong trình duyệt. Browser áp dụng same-origin policy, CORS, Content Security Policy, cookie rules, HTML parsing, URL handling và các cơ chế DOM riêng. Vì vậy, kiểm thử output security cần chạy qua browser thật hoặc browser automation, quan sát cả response headers, DOM cuối cùng, network request, console và side effect ở server.

CORS quyết định JavaScript từ origin khác có được đọc response theo policy của trình duyệt hay không. CSP giới hạn những nguồn và hành vi mà trang được phép tải hoặc thực thi. Browser rendering xác định dữ liệu đầu ra được diễn giải như text, HTML, attribute, URL, CSS hay JavaScript. Ba mảng này liên quan nhưng không thay thế nhau: một response có CORS đúng vẫn có thể chứa XSS; CSP chặt vẫn không sửa response DTO trả quá nhiều dữ liệu; và CORS error trong console không chứng minh server đã từ chối request.

Bài học này thuộc phạm vi kiểm thử output của ứng dụng. Trọng tâm là thiết kế test matrix cho CORS, CSP và rendering; kiểm tra browser enforcement thay vì chỉ đọc header; xác nhận dữ liệu không tin cậy không trở thành markup hoặc mã; và bảo đảm lỗi cấu hình không tạo side effect hoặc làm lộ dữ liệu.

## Kết quả cần đạt

Sau bài học, người phát triển có thể:

- Phân biệt kiểm thử CORS, CSP và browser rendering.
- Tạo môi trường test có nhiều origin và xác định đúng scheme/host/port.
- Kiểm tra CORS allowlist, wildcard, credentials, preflight và cache variation.
- Xác nhận request có hoặc không có side effect khi browser không được phép đọc response.
- Kiểm thử CSP enforcement, report-only, nonce, hash và directive theo loại tài nguyên.
- Xác minh browser chặn script, frame, object hoặc resource ngoài policy.
- Kiểm thử dữ liệu ở text, HTML, attribute, URL, CSS và JavaScript context.
- Quan sát DOM, network, console, CSP violation và response headers.
- Kiểm tra browser matrix, cookie behavior, iframe và redirect.
- Tạo regression test tự động và lưu bằng chứng kiểm thử có thể tái hiện.

## 1. Vì sao phải kiểm thử trên browser?

HTTP client như curl hoặc một integration test gọi trực tiếp server có thể xác nhận status, body và header. Nhưng chúng không tự thực thi same-origin policy, CORS enforcement, CSP, HTML parsing hoặc cookie policy như browser.

Một test bằng curl có thể nhận response từ origin không được CORS cho phép. Điều đó không có nghĩa JavaScript trên origin đó đọc được response. Ngược lại, browser console có thể báo CORS error dù server đã xử lý request và ghi dữ liệu.

Kiểm thử đầy đủ cần xác nhận:

- Server nhận request nào.
- Browser gửi request thật hay chỉ preflight.
- JavaScript có đọc được response không.
- Cookie hoặc Authorization header có được gửi theo cấu hình không.
- Response body có chứa field vượt quyền không.
- CSP có chặn resource hoặc hành vi dự kiến không.
- DOM cuối cùng chứa text hay node HTML.
- Không có script, event handler hoặc navigation ngoài ý muốn.
- Cache, redirect và error response giữ đúng policy.

### 1.1 Ba lớp kiểm thử

| Lớp | Kiểm tra chính | Công cụ phù hợp |
|---|---|---|
| Server/API | Status, CORS/CSP headers, authorization, DTO, side effect | Integration test, HTTP client |
| Browser | Same-origin, CORS, CSP, cookie, rendering, navigation | Playwright, WebDriver hoặc browser automation |
| Build/release | Header proxy, source map, asset, CSP config, dependency | Deployment smoke test, artifact scan |

Không dùng một lớp để thay thế hai lớp còn lại. Server integration test cần chứng minh API bảo vệ dữ liệu; browser test chứng minh browser thực thi policy; release test chứng minh cấu hình triển khai thực tế đúng.

## 2. Chuẩn bị môi trường kiểm thử nhiều origin

Để test CORS, cần ít nhất hai origin khác nhau. Có thể chạy các server test trên hai port hoặc hai hostname:

~~~text
https://app.test.local
https://api.test.local
https://evil.test.local
~~~

Nếu dùng cùng hostname nhưng port khác, đó vẫn là origin khác. Môi trường test nên dùng HTTPS khi kiểm thử cookie Secure, SameSite=None, HSTS và các hành vi phụ thuộc secure context.

### 2.1 Tạo các origin có vai trò rõ

- App origin: trang frontend được phép gọi API.
- API origin: server chứa endpoint cần kiểm thử.
- Untrusted origin: trang kiểm thử không được phép đọc response.
- Optional partner origin: origin thứ hai được phép theo hợp đồng.
- Optional preview origin: mô phỏng môi trường preview hoặc subdomain chưa được duyệt.

Không dùng website công cộng ngẫu nhiên làm origin test. Một origin test chuyên dụng giúp tái hiện, ghi log và kiểm soát dữ liệu.

### 2.2 Kiểm tra origin tuple

Origin gồm scheme, host và port. Test phải phân biệt:

- HTTP và HTTPS.
- Host khác nhau.
- Port khác nhau.
- Subdomain khác nhau.
- Hostname gần giống.
- Origin null trong sandbox/opaque context.

Không dùng so sánh substring để xác định origin hợp lệ. Test cả hostname giả có suffix giống domain hợp lệ và subdomain ngoài allowlist.

### 2.3 Cô lập dữ liệu test

Dùng fixture giả và sentinel value, ví dụ:

~~~text
CORS_PRIVATE_SENTINEL_81A2
INTERNAL_FIELD_SENTINEL_42B7
~~~

Không dùng dữ liệu cá nhân hoặc token thật trong test. Sentinel giúp phát hiện nội dung nhạy cảm xuất hiện trong body, log, DOM hoặc cache.

## 3. Test CORS allowlist

CORS test cần xác nhận origin được duyệt nhận đúng headers, origin không được duyệt không nhận quyền đọc response và server vẫn áp dụng authentication/authorization độc lập.

Ma trận cơ bản:

| Request Origin | Kết quả CORS mong đợi |
|---|---|
| Origin ứng dụng được duyệt | Có Access-Control-Allow-Origin đúng |
| Partner origin được duyệt | Có ACAO nếu endpoint cho phép partner |
| Origin không được duyệt | Không có ACAO cho phép đọc |
| Origin giả có suffix giống domain | Không được chấp nhận |
| Origin dùng scheme khác | Không được chấp nhận nếu không có trong allowlist |
| Origin dùng port khác | Không được chấp nhận nếu không có trong allowlist |
| Origin null | Từ chối trừ use case đã được phê duyệt riêng |
| Không có Origin | Xử lý theo API contract; không suy ra danh tính caller |

### 3.1 Kiểm tra exact origin matching

Với origin được duyệt, assert:

- Access-Control-Allow-Origin khớp chính xác origin request.
- Không có path, query hoặc fragment trong giá trị.
- Scheme, host và port đúng.
- Vary: Origin được đặt khi response thay đổi theo Origin.
- Không có duplicate hoặc conflicting CORS headers.

Với origin không được duyệt, assert server không trả header cho phép browser đọc response. Không chỉ kiểm tra chuỗi ACAO; hãy kiểm tra browser JavaScript thực sự bị từ chối.

### 3.2 Test phản chiếu Origin

Tạo request từ origin không được duyệt và quan sát response. Nếu server phản chiếu nguyên Origin vào Access-Control-Allow-Origin, test phải fail.

Không chỉ thử một origin lạ. Thử:

- Hostname có suffix hợp lệ nhưng không phải domain được duyệt.
- Subdomain preview.
- Origin với port khác.
- Scheme không an toàn.
- Origin null.
- Header Origin sai format.
- Origin có giá trị trùng lặp nếu stack cho phép gửi nhiều header.

Test phải xác nhận không có đường code nào phản chiếu Origin trước khi allowlist check.

### 3.3 Wildcard và dữ liệu nhạy cảm

Với endpoint công khai, wildcard có thể phù hợp nếu dữ liệu thực sự công khai và không phụ thuộc credentials. Với endpoint chứa dữ liệu riêng tư, wildcard không phải lựa chọn an toàn.

Test cần xác nhận:

- Endpoint public chỉ trả DTO công khai.
- Endpoint private không dùng Access-Control-Allow-Origin: *.
- Response credentialed dùng origin cụ thể.
- Không có CORS header ở response lỗi cho origin không được phép.
- Không có endpoint khác vô tình áp dụng middleware CORS rộng hơn.

## 4. Test credentialed requests và cookie

Request cross-origin có thể gửi cookie khi client chọn credentials mode phù hợp và cookie policy cho phép. Browser Fetch API thường cần credentials: include để gửi cookie cross-origin.

Test nên có các trường hợp:

- Request không credentials.
- Request có cookie session.
- Request có Authorization header.
- Cookie SameSite=Lax.
- Cookie SameSite=Strict.
- Cookie SameSite=None; Secure.
- Cookie hết hạn hoặc bị thu hồi.
- Third-party cookie bị browser chặn theo cấu hình.
- Origin được duyệt và không được duyệt.

### 4.1 Access-Control-Allow-Credentials

Nếu JavaScript cần đọc response của credentialed request, server phải trả origin cụ thể và Access-Control-Allow-Credentials: true theo quy tắc CORS.

Không kết hợp wildcard origin với credentialed CORS. Browser không cho phép wildcard ACAO cấp quyền đọc response có credentials.

Test:

- Origin cụ thể + credentials mode include + ACA-Credentials true: đọc được nếu mọi điều kiện khác hợp lệ.
- Origin không được duyệt + credentials: không đọc được response.
- Wildcard ACAO + credentials: browser từ chối expose response.
- ACA-Credentials thiếu hoặc sai giá trị: browser không expose credentialed response.
- Cookie không được gửi do SameSite/third-party policy: server không được coi request là authenticated.

### 4.2 Kiểm tra server-side authorization

CORS không thay authentication và authorization. Dù browser không cho JavaScript đọc response, request đơn giản có thể đã tới server. Một request không qua preflight cũng có thể gây side effect.

Test phải kiểm tra server state:

1. Origin không tin cậy gửi request đơn giản tới endpoint có side effect.
2. Browser có thể không cho script đọc response.
3. Test đọc database/event/audit state để xác nhận server đã hoặc chưa thực hiện hành động theo authorization và CSRF policy.
4. Kết quả phải đúng với chính sách server, không phụ thuộc CORS error.

Không kết luận request bị chặn chỉ vì fetch reject hoặc console hiển thị CORS error.

## 5. Test preflight OPTIONS

Browser gửi preflight cho một số request cross-origin trước request thật. Preflight hỏi server có cho phép origin, method và request headers dự kiến không.

Ví dụ:

~~~http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.test.local
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Response cần được kiểm tra theo policy:

- Access-Control-Allow-Origin.
- Access-Control-Allow-Methods.
- Access-Control-Allow-Headers.
- Access-Control-Allow-Credentials nếu cần.
- Access-Control-Max-Age.
- Vary: Origin khi policy thay đổi theo origin.
- Status code và body phù hợp.

### 5.1 Ma trận preflight

| Trường hợp | Kết quả mong đợi |
|---|---|
| Origin được duyệt, method được phép | Preflight thành công |
| Origin được duyệt, method không được phép | Browser không gửi request thật |
| Header nằm trong allowlist | Preflight thành công nếu các điều kiện khác đúng |
| Header ngoài allowlist | Browser không gửi request thật |
| Origin không được duyệt | Không có permission hợp lệ |
| OPTIONS tới route không hỗ trợ | Không mở rộng method ngoài policy |
| Credentials cần thiết nhưng policy thiếu | Browser không expose response credentialed |

Cần kiểm tra cả browser network log và server request log để biết request thật có được gửi sau preflight hay không.

### 5.2 Không nhầm preflight với authorization

Preflight thường không xác thực người dùng theo cách request thật xác thực. Server có thể xử lý OPTIONS trước authentication để công bố policy CORS, nhưng request thật vẫn phải kiểm tra token/cookie, quyền object, tenant và CSRF.

Test cần chứng minh preflight thành công không làm request PATCH/DELETE tự động được phép nếu caller không có quyền.

### 5.3 Preflight cache

Access-Control-Max-Age cho phép browser cache kết quả preflight trong một khoảng thời gian. Khi policy thay đổi, browser có thể còn dùng kết quả cũ đến khi cache hết hạn theo quy tắc của nó.

Test:

- Thay đổi allowlist trong môi trường test.
- Gửi request trước và sau khi preflight cache hết hạn.
- Xác nhận request thật vẫn bị server authorization kiểm soát.
- Không dựa vào preflight cache để bảo vệ dữ liệu hoặc side effect.

## 6. Test Vary và cache isolation

Nếu Access-Control-Allow-Origin thay đổi theo request Origin, response cần được cache theo Origin hoặc có policy không cache phù hợp.

Test qua CDN/reverse proxy:

1. Gọi cùng URL từ origin được duyệt A.
2. Gọi cùng URL từ origin không được duyệt B.
3. Đảo thứ tự request.
4. Gọi bằng hai user/session khác nhau.
5. Kiểm tra ACAO, body, ETag và cache status.

Kết quả phải không phụ thuộc request nào đã làm ấm cache trước đó.

Với response cá nhân, kiểm tra Cache-Control private/no-store theo policy. Vary: Origin không phân tách user hoặc tenant. Không dùng Origin như cache key thay cho identity.

### 6.1 Kiểm tra ETag và conditional request

Test If-None-Match và response 304:

- User A nhận representation có field được phép.
- Quyền của A thay đổi hoặc request được gửi bởi user B.
- Browser/proxy không trả representation cũ ngoài quyền.
- ETag không làm lộ dữ liệu qua giá trị nhạy cảm.
- 304 không khiến client tái sử dụng body cũ khi policy yêu cầu revalidation hoặc no-store.

## 7. Test CSP enforcement và report-only

Content Security Policy là cơ chế browser thực thi các hạn chế về nguồn tài nguyên và hành vi. CSP có thể giảm tác động của XSS, nhưng không thay thế output encoding hoặc sanitizer.

Hai chế độ cần phân biệt:

- Content-Security-Policy: browser thực thi policy.
- Content-Security-Policy-Report-Only: browser ghi nhận vi phạm nhưng không chặn theo policy đó.

Test report-only chỉ xác nhận hệ thống quan sát vi phạm. Không coi report-only là enforcement.

### 7.1 Kiểm tra header thực tế

Đọc response header từ trang production-like, không chỉ kiểm tra file cấu hình. Kiểm tra:

- CSP được gửi trên mọi HTML document cần bảo vệ.
- Không có duplicate CSP header mâu thuẫn.
- Reverse proxy không ghi đè hoặc xóa policy.
- Policy không vô tình có unsafe-inline hoặc unsafe-eval.
- Nonce/hash đúng với HTML response.
- Directive áp dụng đúng resource type.
- Error page và alternate route có policy phù hợp.

Nếu ứng dụng dùng CSP meta tag, kiểm tra giới hạn của meta-delivered policy. Các directive như frame-ancestors không được áp dụng từ meta như response header; ưu tiên header HTTP.

### 7.2 Test script-src

Test các nguồn script:

- Script cùng origin được phép.
- Script ngoài origin không được phép.
- Inline script không có nonce/hash hợp lệ.
- Inline script có nonce hợp lệ.
- Nonce sai hoặc nonce cũ.
- Handler attribute như onclick nếu policy không cho phép inline handler.
- eval hoặc Function nếu unsafe-eval không được phép.
- Script động được tạo từ nguồn không được phép.

Quan sát browser console, network request và CSP violation. Test phải xác nhận hành vi thực tế chứ không chỉ assert chuỗi header có chứa script-src.

### 7.3 Nonce phải được tạo đúng

Nếu CSP dùng nonce:

- Nonce phải khó đoán và được tạo mới theo response theo thiết kế.
- Giá trị trong CSP header khớp thuộc tính nonce trên script được phép.
- Nonce không được tái sử dụng ngoài policy.
- Cache không làm header và HTML nonce lệch nhau.
- Nonce không được đưa vào log hoặc telemetry không cần thiết.

Test nhiều request và xác nhận nonce thay đổi theo policy. Không dùng nonce cố định trong production để làm test dễ hơn.

### 7.4 Hash-based CSP

Nếu dùng hash, test:

- Hash khớp chính xác bytes của inline script/style theo quy tắc CSP.
- Thay đổi whitespace hoặc nội dung làm hash không còn hợp lệ.
- Build pipeline tạo hash từ artifact cuối.
- CDN/minifier không thay đổi nội dung sau khi hash được tạo.
- Script ngoài hash vẫn bị chặn.

Hash và nonce có semantics khác nhau. Không tạo hash từ source khác với bytes browser thực thi.

## 8. Test các directive CSP quan trọng

| Directive | Hành vi cần kiểm thử |
|---|---|
| default-src | Fallback cho nhóm resource chưa có directive riêng |
| script-src | Script nguồn, inline, nonce/hash, eval |
| style-src | Stylesheet, inline style, nonce/hash |
| img-src | Ảnh từ nguồn được phép và không được phép |
| connect-src | fetch, XHR, WebSocket, EventSource |
| font-src | Font resource |
| media-src | Audio/video |
| object-src | Plugin/object; thường nên none |
| base-uri | Chặn thay đổi base URL ngoài policy |
| frame-ancestors | Kiểm soát ai được nhúng trang |
| form-action | Giới hạn nơi form được submit |
| upgrade-insecure-requests | Hành vi nâng cấp request insecure nếu được bật |
| trusted-types | Policy name được phép tạo |
| require-trusted-types-for | Enforcement Trusted Types cho sink được hỗ trợ |

Test từng directive bằng resource hoặc hành vi tương ứng. Một CSP có script-src chặt nhưng connect-src quá rộng vẫn có thể cho trang gửi dữ liệu tới endpoint ngoài ý muốn.

### 8.1 frame-ancestors và clickjacking

Dùng browser test để thử nhúng trang trong iframe từ:

- Origin cùng site được phép.
- Origin được phép cụ thể nếu có.
- Origin không được phép.
- Origin ngoài hoàn toàn.

Khi frame-ancestors không cho phép, browser phải chặn render trong frame theo policy. Không chỉ dựa vào X-Frame-Options nếu CSP frame-ancestors là policy chính.

### 8.2 form-action và base-uri

Kiểm thử form submit tới origin được phép và không được phép. Kiểm thử thẻ base được chèn hoặc thay đổi để xác nhận base-uri ngăn thay đổi base URL ngoài policy.

CSP không sửa một form action sai trong code; nó chỉ giới hạn browser theo policy. Vẫn phải xác minh URL và business behavior ở ứng dụng.

## 9. Test browser rendering theo context

Cùng một input có thể được diễn giải khác nhau tùy vị trí output. Test cần xác nhận dữ liệu được giữ ở đúng context và không tạo cấu trúc hoặc hành vi ngoài ý muốn.

| Context | Ví dụ API/sink | Kiểm tra chính |
|---|---|---|
| HTML text | text node, textContent | Dữ liệu hiển thị như text |
| HTML attribute | setAttribute hoặc template attribute | Không thoát khỏi attribute |
| URL | href, src, redirect | Scheme/host theo allowlist |
| JavaScript | script data hoặc inline state | Không nối string vào code |
| CSS | style value | Property/value theo allowlist |
| DOM HTML sink | innerHTML, insertAdjacentHTML | Sanitizer/Trusted Types khi cần |

### 9.1 HTML text

Dùng input sentinel có ký tự markup, ví dụ:

~~~text
<render-test>VALUE</render-test>
~~~

Khi endpoint định hiển thị text, browser DOM phải chứa text node với đúng nội dung đã encode. Không được xuất hiện element render-test do input tạo ra.

Test:

- QuerySelector tìm element sentinel phải không thấy node do input tạo.
- TextContent chứa nội dung mong đợi.
- Không có script hoặc event handler mới.
- Không có network request ngoài ý muốn.
- Screenshot hoặc DOM snapshot xác nhận rendering đúng.

### 9.2 HTML attribute

Kiểm tra input được đưa vào attribute như title, alt hoặc data-*:

- Giá trị vẫn nằm trong attribute dự kiến.
- Không tạo thêm attribute.
- Không tạo event handler.
- Không thay đổi href/src ngoài allowlist.
- Không bị cắt hoặc decode sai.

Ưu tiên DOM API như setAttribute cho attribute phù hợp và tránh dùng attribute event handler với dữ liệu. Một số attribute như href, src, style có semantics đặc biệt; setAttribute không tự xác minh URL scheme hoặc CSS value.

### 9.3 URL context

Test các URL:

- HTTPS host được phép.
- HTTP nếu không được phép.
- javascript: hoặc data: nếu không được phép.
- URL có userinfo.
- Host giả có suffix giống domain hợp lệ.
- Protocol-relative URL.
- URL chứa control character hoặc whitespace.
- Redirect tới origin khác.
- Encoded scheme hoặc separator.

Kiểm tra URL sau parse bằng URL API và allowlist scheme/host. Browser rendering test phải xác nhận click/navigation không đưa người dùng tới destination ngoài policy.

### 9.4 JavaScript context

Không nối dữ liệu người dùng vào JavaScript source. Ưu tiên truyền dữ liệu qua JSON response hoặc DOM API. Nếu ứng dụng cần serialize state vào HTML, dùng cơ chế script-safe serialization của framework và test chuỗi có dấu nháy, dấu đóng script, backslash, newline và Unicode separator.

Kiểm tra:

- Payload không tạo thêm script node.
- Không có event handler được thực thi.
- Không có request hoặc navigation ngoài ý muốn.
- Giá trị được khôi phục đúng trong ứng dụng.
- CSP không bị nới lỏng để cho test pass.

### 9.5 CSS context

Không đưa raw user input vào style string hoặc CSS source. Nếu cần cho phép màu sắc, kích thước hoặc class, dùng enum/allowlist và DOM style API với property cố định.

Test giá trị hợp lệ, invalid token, URL-like value và chuỗi có delimiter. Kiểm tra computed style và network request. CSP style-src là lớp bổ sung, không thay validation CSS value.

## 10. Test DOM-based XSS và sink

Một browser test cần theo dõi DOM sink và hành vi runtime. Một input nguy hiểm có thể không xuất hiện trong HTML response ban đầu nhưng được JavaScript đọc từ query string, fragment, local storage hoặc message rồi đưa vào sink.

Test các source phổ biến:

- URL query và fragment.
- window.name.
- postMessage.
- localStorage/sessionStorage.
- API response.
- WebSocket message.
- Client-side route parameter.
- Data attribute hoặc DOM node.
- Third-party widget data.

Test các sink:

- innerHTML và outerHTML.
- insertAdjacentHTML.
- document.write.
- eval và Function.
- setTimeout/setInterval với string.
- Script src từ dữ liệu động.
- Framework raw HTML APIs.

### 10.1 Quan sát execution thay vì chỉ tìm chuỗi

Dùng marker an toàn trong test để phát hiện thực thi, ví dụ một callback test-only tăng counter hoặc ghi marker vào DOM. Không dùng payload phá hoại hoặc gửi dữ liệu ra ngoài.

Assertions nên xác nhận:

- Marker execution không xảy ra.
- Không tạo node ngoài allowlist.
- Không có event listener/attribute nguy hiểm.
- Console không có CSP bypass hoặc exception bất ngờ.
- Network log không có request tới host không được phép.
- DOM hiển thị text hoặc sanitized markup đúng hợp đồng.

Test phải chạy trong browser context cô lập, với fixture và origin riêng.

## 11. Test Trusted Types khi ứng dụng bật

Nếu ứng dụng sử dụng Trusted Types, test:

- CSP có require-trusted-types-for 'script'.
- Policy name nằm trong trusted-types allowlist.
- String thường gán vào sink được bảo vệ bị chặn trong browser hỗ trợ.
- TrustedHTML từ policy hợp lệ được chấp nhận.
- Policy dùng sanitizer thật, không phải identity.
- TrustedScriptURL chỉ đến từ manifest/allowlist.
- Không có default policy pass-through.
- Browser không hỗ trợ vẫn dùng sanitizer và DOM API an toàn.

Không chỉ assert API trustedTypes tồn tại. Cần kiểm tra sink thực tế và callback policy. Một policy yếu có thể làm test enforcement pass nhưng vẫn để XSS.

## 12. Browser automation: ví dụ Playwright

Ví dụ dưới đây mô tả một test CORS trong browser. Page được mở ở app origin và gọi API origin. API test server cần có route trả CORS policy tương ứng.

~~~ts
import { test, expect } from "@playwright/test";

test("allowed origin can read the API response", async ({ page }) => {
  await page.goto("https://app.test.local");

  const result = await page.evaluate(async () => {
    const response = await fetch(
      "https://api.test.local/public-profile",
      { credentials: "omit" }
    );

    return {
      status: response.status,
      body: await response.json()
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.displayName).toBe("Test User");
  expect(result.body).not.toHaveProperty("internalNote");
});
~~~

Test cho origin không được phép nên mở page từ untrusted origin và xác nhận fetch không expose response cho script:

~~~ts
test("untrusted origin cannot read the private response", async ({ page }) => {
  await page.goto("https://evil.test.local");

  const result = await page.evaluate(async () => {
    try {
      const response = await fetch(
        "https://api.test.local/private-profile",
        { credentials: "include" }
      );

      return { readable: true, status: response.status };
    } catch {
      return { readable: false };
    }
  });

  expect(result.readable).toBe(false);
});
~~~

Không dừng ở assertion readable=false. Hãy kiểm tra server-side state để xác định request có được xử lý hay không và xác nhận authorization/CSRF đã ngăn side effect theo yêu cầu.

### 12.1 Quan sát network và console

Playwright/WebDriver có thể theo dõi:

- Request/response.
- Status và headers.
- Failed request.
- Console error.
- Page error.
- Frame navigation.
- DOM snapshot.
- Download.
- Cookie state.

Thu thập đủ bằng chứng để phân biệt browser chặn đọc response, preflight thất bại, network error và server trả lỗi thực sự.

## 13. Test CSP bằng browser

Một test CSP nên xác nhận cả resource được phép và resource bị chặn.

Ví dụ kịch bản:

1. Trang tải script cùng origin được cho phép.
2. Trang thử tải script từ origin không được phép.
3. Trang chứa inline script không có nonce/hash hợp lệ.
4. Trang chứa inline script có nonce hợp lệ.
5. Trang mở WebSocket/fetch tới host ngoài allowlist.
6. Trang được nhúng trong iframe từ origin không được phép.
7. Browser ghi CSP violation theo policy.

Assertions cần kiểm tra hành vi, không chỉ console string. Một số browser version có thông điệp console khác nhau; dùng request event, DOM marker và report endpoint để xác nhận.

### 13.1 Report-only test

Trong report-only:

- Violation report được gửi theo cấu hình.
- Resource vẫn có thể được tải/thực thi vì policy chưa enforce.
- Test không được assert rằng hành vi bị chặn.
- Không gửi raw payload hoặc dữ liệu cá nhân trong report.
- Report endpoint cần giới hạn kích thước và chống spam.

Khi chuyển sang enforce, chạy lại test và xác nhận hành vi bị chặn thực sự.

### 13.2 CSP report endpoint

Nếu dùng report-uri hoặc report-to theo policy/browser support:

- Endpoint chỉ nhận report theo schema dự kiến.
- Giới hạn request size và rate.
- Không phản chiếu report vào HTML.
- Escape dữ liệu khi hiển thị dashboard.
- Redact URL/query chứa token.
- Không coi report do browser gửi là dữ liệu đáng tin tuyệt đối.
- Lưu report với retention và access policy phù hợp.

CSP report là telemetry từ client; nó có thể thiếu, trễ hoặc bị giả mạo. Không dùng nó làm bằng chứng duy nhất rằng ứng dụng không có XSS.

## 14. Test iframe, sandbox và cross-origin embedding

Browser rendering còn phụ thuộc frame context. Kiểm tra:

- frame-ancestors cho phép hoặc chặn origin đúng.
- iframe sandbox hạn chế script, navigation và form submission theo nhu cầu.
- allow-scripts/allow-same-origin không kết hợp tạo quyền rộng ngoài dự kiến.
- postMessage kiểm tra event.origin và message schema.
- Child frame không được gửi message làm parent thực thi HTML/script.
- Parent chỉ gửi dữ liệu tối thiểu cho child.
- Không dùng target origin wildcard khi message chứa dữ liệu nhạy cảm.

Với postMessage, test message từ origin được duyệt và không được duyệt, origin null và message có cấu trúc sai. Kiểm tra cả sender và receiver. Không chỉ xác minh event.origin; validate payload và quyền của hành động.

## 15. Test cookie, CSRF và browser privacy behavior

CORS test nên bao gồm cookie vì behavior thay đổi theo browser và privacy setting.

- Cookie Secure chỉ gửi qua secure transport.
- SameSite ảnh hưởng cross-site request.
- SameSite=None thường yêu cầu Secure.
- Third-party cookie policy có thể chặn cookie dù CORS cho phép.
- Partitioned cookie hoặc storage partitioning có thể thay đổi behavior.
- Browser privacy mode có thể khác profile mặc định.

Test trong browser version và cấu hình mà sản phẩm hỗ trợ. Không giả định cookie đã được gửi chỉ vì request dùng credentials: include. Quan sát request headers và server-side session identity.

CSRF test phải xác nhận thao tác ghi không thể được thực hiện chỉ bằng việc browser tự gửi cookie. CORS success không phải bằng chứng request hợp lệ; CORS failure cũng không phải biện pháp CSRF.

## 16. Test redirect và navigation

CORS và CSP có thể tương tác với redirect và navigation.

Test:

- Fetch cross-origin không redirect.
- Redirect cùng origin.
- Redirect tới origin được duyệt.
- Redirect tới origin không được duyệt.
- Navigation qua link.
- Form submit.
- Script/image/frame redirect.
- Redirect có token hoặc dữ liệu nhạy cảm trong query.
- Redirect loop hoặc chain dài.

Kiểm tra response cuối, network chain, referrer behavior và side effect server. Không đưa secret vào URL chỉ vì browser hỗ trợ redirect.

CSP directive phù hợp với loại request; connect-src, img-src, script-src, frame-src, form-action và các directive khác không thể hoán đổi cho nhau. Test đúng directive theo request thực tế.

## 17. Test response filtering cùng CORS

Một origin được phép không có nghĩa mọi field đều được phép trả. Cần kết hợp CORS test với response DTO/authorization test.

Với từng vai trò và origin:

- Public origin nhận public DTO.
- App origin của user nhận field theo quyền user.
- Partner origin chỉ nhận field trong hợp đồng tích hợp.
- Admin origin chỉ nhận field quản trị theo permission.
- Origin không được duyệt không được browser đọc response.
- User khác tenant không nhận dữ liệu dù origin được duyệt.

Dùng sentinel field trong fixture và assert không xuất hiện trong response body, nested object, error response hoặc header.

Không dùng CORS allowlist làm cơ chế field-level authorization. Server phải lọc dữ liệu trước khi serialize.

## 18. Test headers và deployment thực tế

Cấu hình ở application có thể bị reverse proxy, CDN hoặc ingress thay đổi. Smoke test cần gọi URL public của môi trường test/staging:

- Content-Security-Policy.
- Access-Control-Allow-Origin.
- Access-Control-Allow-Credentials.
- Access-Control-Allow-Methods.
- Access-Control-Allow-Headers.
- Access-Control-Expose-Headers.
- Vary.
- Cache-Control.
- X-Content-Type-Options.
- Referrer-Policy.
- Strict-Transport-Security.
- X-Frame-Options nếu còn dùng theo policy.
- Permissions-Policy nếu ứng dụng có cấu hình.

Kiểm tra duplicate header, header bị proxy xóa, CSP report-only thay vì enforce, ACAO bị phản chiếu và cache response không đúng. Không chỉ đọc cấu hình source code.

### 18.1 Header trên response lỗi

Test status 400, 401, 403, 404, 429, 500 và lỗi dependency. Error response cũng cần policy phù hợp. Không để error page mặc định bỏ CSP hoặc lộ framework version.

CORS error response cần được xem xét theo contract: browser có thể cần CORS header để đọc error code từ origin được duyệt, nhưng origin không được duyệt không được nhận permission. Không thêm CORS header rộng cho mọi lỗi để tiện debug.

## 19. Ma trận browser và thiết bị

Behavior có thể khác theo browser engine và phiên bản. Xác định browser support matrix:

- Chromium-based desktop.
- Firefox.
- Safari/WebKit.
- Mobile Safari.
- Chrome Android.
- Embedded WebView nếu sản phẩm hỗ trợ.
- Browser enterprise được tổ chức quản lý.

Không cần chạy mọi test trên mọi browser mỗi commit. Có thể phân tầng:

- Smoke test quan trọng trên mọi browser hỗ trợ.
- Full security suite trên browser đại diện mỗi engine.
- Regression test cho bug từng xảy ra trên browser cụ thể.
- Release test trên thiết bị hoặc WebView thực tế nếu ứng dụng phụ thuộc.

Ghi rõ browser version, OS, viewport, cookie/privacy setting và CSP policy khi lưu bằng chứng. Nếu test chỉ chạy trên Chromium, không tuyên bố đã xác nhận Safari/Firefox.

## 20. Phân tích kết quả và lỗi thường gặp

Một CORS error có thể do nhiều nguyên nhân:

- ACAO thiếu hoặc không khớp origin.
- Preflight method/header không được cho phép.
- Credentials policy sai.
- Redirect chain không hợp lệ.
- TLS/network error.
- Server trả response nhưng browser không expose.
- Extension hoặc privacy setting ảnh hưởng request.

Một CSP violation có thể do:

- Directive không có nguồn cần thiết.
- Nonce/hash không khớp.
- Inline handler bị chặn.
- Script động hoặc eval không được phép.
- CDN/proxy thay đổi HTML hoặc header.
- Browser không hỗ trợ một directive theo cách dự kiến.

Một rendering bug có thể do:

- Dữ liệu bị encode sai context.
- Sanitizer cấu hình quá rộng hoặc quá hẹp.
- Framework raw HTML API.
- Client-side route đưa query vào sink.
- DOM update sau hydration.
- Browser parser sửa markup malformed theo cách khác.

Không sửa bằng cách nới wildcard, thêm unsafe-inline/unsafe-eval hoặc cho phép mọi origin trước khi xác định nguyên nhân.

## 21. Ví dụ pipeline kiểm thử

~~~mermaid
flowchart TD
    A["Build test fixture và sentinel data"] --> B["API integration: auth, DTO, CORS/CSP headers"]
    B --> C["Browser test từ allowed origin"]
    C --> D["Browser test từ untrusted origin"]
    D --> E["Preflight, credentials, redirect và cache"]
    E --> F["CSP enforcement và violation reports"]
    F --> G["Render input trong HTML, URL, JS và CSS context"]
    G --> H["Quan sát DOM, network, console và server side effect"]
    H --> I["Lưu evidence và tạo regression case"]
~~~

Mỗi bước cần có assertion rõ. Ví dụ browser không đọc được response phải đi kèm assertion về server state; CSP chặn script phải đi kèm kiểm tra marker không chạy; rendering an toàn phải xác nhận input vẫn là text hoặc sanitized markup đúng hợp đồng.

## 22. Các lỗi triển khai thường gặp

- **Chỉ test CORS bằng curl:** không kiểm tra browser enforcement.
- **Coi CORS error là request bị chặn:** request đơn giản có thể đã tới server.
- **Không kiểm tra server side effect:** bỏ sót CSRF hoặc authorization bug.
- **Test chỉ origin hợp lệ:** bỏ sót wildcard, suffix matching và origin null.
- **Bỏ qua credentials:** không phát hiện cookie exposure.
- **Không test preflight:** method/header ngoài policy có thể được mở rộng.
- **Không test cache:** CDN có thể phục vụ CORS response sai origin.
- **Chỉ assert CSP header string:** policy có thể không thực thi như mong đợi.
- **Dùng report-only rồi kết luận đã chặn:** report-only không enforce.
- **Không kiểm tra nonce/hash:** CSP có thể chặn cả script hợp lệ hoặc cho phép script sai.
- **Chỉ test HTML response ban đầu:** DOM sink có thể phát sinh sau hydration hoặc route change.
- **Chỉ kiểm tra chuỗi payload:** không quan sát DOM và execution.
- **Nới CSP để test pass:** làm yếu policy thay vì sửa code.
- **Dùng một browser:** bỏ sót khác biệt engine và cookie policy.
- **Không kiểm tra error response:** lỗi có thể lộ stack trace hoặc thiếu headers.
- **Không kiểm tra response DTO:** origin được duyệt vẫn có thể nhận field nhạy cảm.

## 23. Checklist trước khi phát hành

- [ ] Test environment có ít nhất một allowed và một untrusted origin.
- [ ] Origin được so sánh chính xác theo scheme, host và port.
- [ ] Test origin giả, subdomain, port khác và origin null.
- [ ] Không phản chiếu origin tùy ý.
- [ ] Wildcard không được dùng cho dữ liệu nhạy cảm hoặc credentialed response.
- [ ] Credentialed request được test với cookie/SameSite và Authorization.
- [ ] Preflight method/header allowlist được test.
- [ ] Request thật vẫn kiểm tra authentication, authorization và CSRF.
- [ ] Server-side side effect được kiểm tra khi browser báo CORS failure.
- [ ] Vary: Origin, Cache-Control, ETag và CDN behavior được test.
- [ ] CSP enforcement được test trên browser; report-only không bị coi là block.
- [ ] Nonce/hash được xác minh trên HTML bytes thực tế.
- [ ] Các directive script-src, connect-src, frame-ancestors, form-action và base-uri được test theo use case.
- [ ] Browser chặn resource và navigation ngoài policy.
- [ ] Text, HTML, attribute, URL, JavaScript và CSS context có test riêng.
- [ ] DOM sink và client-side route được kiểm thử sau hydration.
- [ ] Không có marker execution, node ngoài allowlist hoặc network request ngoài ý muốn.
- [ ] Trusted Types được test nếu ứng dụng bật enforcement.
- [ ] Response DTO và field-level authorization được test theo role/tenant/origin.
- [ ] Error response và response headers tuân theo policy.
- [ ] Browser matrix bao phủ engine và thiết bị được hỗ trợ.
- [ ] Smoke test chạy qua public ingress/CDN của môi trường triển khai.
- [ ] Evidence lưu browser version, headers, DOM, network và server state.
- [ ] Mỗi lỗi bảo mật đã sửa có regression test tương ứng.

## Kết luận

Test CORS, CSP và browser rendering phải xác minh hành vi thực tế của browser cùng với quyết định bảo mật ở server. CORS test kiểm tra origin, credentials, preflight, cache và khả năng đọc response; CSP test kiểm tra resource/script/frame bị chặn đúng policy; rendering test xác nhận dữ liệu vẫn là text hoặc markup đã được sanitize trong đúng context. Luôn kiểm tra server-side authorization và side effect vì CORS error không chứng minh request chưa được xử lý. Kết hợp browser automation, API integration, deployment smoke test và sentinel data để phát hiện rò rỉ qua body, header, DOM, log và cache. Không nới policy để làm test pass; hãy sửa nguồn dữ liệu, response contract hoặc cấu hình sai rồi giữ regression test.
