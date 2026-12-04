# Chống ghi code vào analytics, referrer và access log

Trong Authorization Code Flow, Authorization Server thường chuyển trình duyệt về callback với `code` và `state` trong URL. Authorization code có thời hạn ngắn, chỉ được đổi một lần và được ràng buộc với client, redirect URI; PKCE còn yêu cầu đúng `code_verifier` khi đổi code. Tuy vậy, code vẫn là dữ liệu nhạy cảm trong thời gian giao dịch đang diễn ra. Nếu URL callback bị ghi vào analytics, gửi trong HTTP `Referer` hoặc lưu nguyên query string trong access log, nhiều hệ thống và người vận hành có thể nhìn thấy thông tin của giao dịch đăng nhập.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Vì sao URL callback cần được bảo vệ?

Một authorization response có thể trông như sau:

```text
https://planner.example.test/oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj
```

Các thành phần cần chú ý:

- `code` là authorization code dùng để đổi token. Kẻ có code có thể tìm cách đổi nó nếu đồng thời đáp ứng các ràng buộc của client, chẳng hạn PKCE verifier hoặc xác thực confidential client.
- `state` liên kết callback với authorization request đã khởi tạo và giúp chống CSRF. Đây không phải access token, nhưng vẫn nên được bảo vệ vì có thể tiết lộ liên kết giữa các giao dịch hoặc hỗ trợ tương quan hoạt động.
- Các tham số khác như `error_description`, `session_state` hoặc `iss` có thể chứa thông tin chẩn đoán hay ngữ cảnh xác thực. Không nên ghi toàn bộ query string chỉ vì một số trường không phải credential.

URL thường được sao chép qua nhiều lớp trước khi request đến ứng dụng: trình duyệt, CDN, load balancer, reverse proxy, WAF, web server, middleware, ứng dụng, APM, error tracker và công cụ analytics. Một nơi ghi log đầy đủ request URL có thể lưu `code` ngay cả khi ứng dụng không chủ ý ghi nó.

Authorization code thường ngắn hạn và chỉ dùng một lần, nhưng điều đó không cho phép xem nhẹ việc bảo vệ. Nếu code bị lộ trước khi client đổi, một bên khác có thể thử khai thác code. PKCE giảm đáng kể khả năng đổi code bị đánh cắp nếu kẻ tấn công không có verifier; tuy nhiên, PKCE không ngăn URL bị thu thập, không xóa dữ liệu đã ghi vào log và không thay thế việc bảo vệ callback.

## 2. Ba đường rò rỉ thường gặp

| Nguồn rò rỉ | Dữ liệu có thể bị thu thập | Ví dụ |
|---|---|---|
| Analytics và công cụ theo dõi | URL đầy đủ, query string, page location, event properties, session replay và breadcrumbs | Script analytics chạy trên trang callback gửi URL có `code` lên nền tảng bên ngoài. |
| HTTP `Referer` | URL nguồn hoặc một phần URL tùy Referrer Policy và ngữ cảnh điều hướng | Callback tải ảnh, script hoặc pixel bên thứ ba; trình duyệt có thể gửi URL callback trong header `Referer`. |
| Access log và telemetry | Request target, query string, request body, header, trace/span attributes và lỗi | CDN hoặc reverse proxy ghi `$request`/URL đầy đủ; APM tự động thu thập HTTP request. |

Ba nguồn này độc lập. Tắt analytics ở trang callback không ngăn proxy ghi query string. Cấu hình access log không ghi query cũng không ngăn trình duyệt gửi URL trong `Referer`. Cần xử lý từng lớp trong toàn bộ đường đi của callback.

## 3. Không đưa analytics và script bên thứ ba vào callback

Callback nên là endpoint tối giản chỉ thực hiện các bước cần thiết để hoàn tất giao dịch OAuth/OIDC. Tránh khởi tạo analytics, tag manager, quảng cáo, session replay, widget hỗ trợ hoặc script bên thứ ba trước khi xử lý xong phản hồi.

Các biện pháp nên áp dụng:

1. **Loại callback khỏi tracking:** không gửi page view hoặc event chứa URL callback nguyên vẹn.
2. **Không tải script bên thứ ba:** callback không cần pixel, font, ảnh, iframe hay script từ domain khác để đổi code.
3. **Tắt session replay:** không ghi hình DOM, URL, thao tác hoặc nội dung trang callback và các trang xác thực nhạy cảm.
4. **Dùng tên route thay URL:** nếu cần thống kê, gửi một tên route cố định như `oauth_callback` cùng kết quả tổng quát; không gửi query, fragment hoặc token.
5. **Lọc tại nơi thu thập:** cấu hình analytics collector, tag manager và backend ingestion để loại bỏ query nhạy cảm trước khi lưu. Chỉ xóa tham số ở giao diện client là chưa đủ nếu request đã được thu thập trước đó.
6. **Không đưa dữ liệu xác thực vào event:** không thêm `code`, `state`, `id_token`, `access_token`, `refresh_token`, `code_verifier`, cookie hoặc header Authorization vào event properties.

Ví dụ event analytics an toàn hơn:

```json
{
  "event": "oauth_callback_processed",
  "route": "oauth_callback",
  "result": "success",
  "request_id": "req-8f31c2"
}
```

Event trên chỉ ghi tên sự kiện, route đã chuẩn hóa, kết quả và mã tương quan nội bộ. Không ghi URL đầy đủ, authorization code, state hay token. Nếu cần phân tích lỗi, có thể ghi một mã lỗi nội bộ đã chuẩn hóa thay vì `error_description` nguyên văn từ callback.

### Làm sạch URL phía trình duyệt

Với ứng dụng chạy trong trình duyệt, sau khi đọc các tham số cần thiết, ứng dụng có thể dùng `history.replaceState` để thay URL hiện tại bằng đường dẫn sạch:

```javascript
// Chỉ là ví dụ minh họa; phải đọc và xác minh callback trước khi xóa tham số.
const cleanUrl = window.location.pathname;
window.history.replaceState({}, document.title, cleanUrl);
```

Thao tác này giúp giảm khả năng code còn nằm trong URL hiển thị và lịch sử điều hướng hiện tại. Tuy nhiên, nó **không xóa** request URL đã được gửi đến server, access log đã tạo, analytics đã thu thập, browser extension đã đọc hoặc tài nguyên bên thứ ba đã được tải trước đó. Vì vậy, phải kết hợp với xử lý callback tối giản, header phù hợp và lọc log từ đầu.

## 4. Kiểm soát HTTP `Referer`

Khi trình duyệt tải tài nguyên hoặc điều hướng sang một trang khác, nó có thể gửi header `Referer` cho biết URL của trang nguồn. Tùy Referrer Policy và ngữ cảnh điều hướng, URL nguồn có thể bao gồm path hoặc query string. Nếu callback URL chứa authorization code, việc tải một tài nguyên ngoài trước khi làm sạch URL có thể làm lộ dữ liệu giao dịch.

### Đặt Referrer Policy nghiêm ngặt

Với endpoint callback, lựa chọn bảo vệ mạnh là gửi header:

```http
Referrer-Policy: no-referrer
```

Header này yêu cầu trình duyệt không gửi `Referer` khi request được tạo từ tài liệu áp dụng chính sách. Nên đặt header từ server trên phản hồi callback và các trang xác thực nhạy cảm, trước khi có nội dung hoặc tài nguyên nào được tải. Thẻ meta có thể là lớp bổ sung cho tài liệu HTML, nhưng response header là lựa chọn rõ ràng hơn khi kiểm soát được server.

Một số Referrer Policy khác như `strict-origin-when-cross-origin` có thể chỉ gửi origin khi điều hướng cross-origin, nhưng có thể vẫn gửi URL đầy đủ trong một số request cùng origin. Với callback có authorization code trong query, `no-referrer` giúp tránh phải dựa vào sự khác nhau giữa same-origin và cross-origin.

### Tránh tài nguyên ngoài trên callback

Không tải ảnh, font, script, iframe, pixel hoặc stylesheet từ bên thứ ba trên trang đang chứa code. Nếu cần điều hướng sau đăng nhập, hãy xử lý callback rồi chuyển đến trang nội bộ sạch. Có thể bổ sung Content Security Policy giới hạn nguồn tài nguyên, nhưng CSP không thay thế việc không đưa script theo dõi vào callback.

### `noreferrer` cho liên kết

Thuộc tính `rel="noreferrer"` trên liên kết có thể ngăn gửi referrer khi người dùng bấm liên kết đó. Đây chỉ là biện pháp cho liên kết cụ thể; nó không thay thế Referrer Policy cấp tài liệu và không bảo vệ mọi request do script, ảnh hoặc iframe tạo ra.

## 5. Ngăn access log lưu query string nhạy cảm

Access log thường hữu ích để chẩn đoán lỗi và điều tra sự cố, nhưng cấu hình mặc định có thể ghi request target đầy đủ, bao gồm path và query. Ví dụ log sau làm lộ authorization code:

```text
203.0.113.8 - - "GET /oauth/callback?code=SplxlOBeZQQYbYS6WxSbIA&state=af0ifjsldkj HTTP/1.1" 302 0
```

Không nên ghi toàn bộ URL hoặc request line cho callback. Thay vào đó, log route đã chuẩn hóa và các trường cần cho vận hành:

```json
{
  "timestamp": "2026-12-04T10:15:30Z",
  "event": "http_request",
  "route": "/oauth/callback",
  "method": "GET",
  "status": 302,
  "request_id": "req-8f31c2",
  "duration_ms": 42
}
```

### Áp dụng ở mọi lớp hạ tầng

Rà soát và cấu hình các thành phần có thể ghi request URL:

- CDN và edge proxy.
- Load balancer và reverse proxy.
- Web Application Firewall (WAF) và API gateway.
- Web server và HTTP access logger.
- Ứng dụng, middleware và exception handler.
- APM, distributed tracing, error reporting và session replay.
- Hệ thống tập trung log, SIEM và nơi lưu trữ bản sao log.

Không chỉ kiểm tra log của ứng dụng. Nếu CDN đã lưu URL đầy đủ trước khi request đến ứng dụng, việc sửa logger trong ứng dụng không xóa bản ghi tại CDN.

### Ưu tiên allowlist thay vì blacklist

Thiết kế log theo danh sách trường được phép (allowlist): route template, method, status, duration, request ID và mã lỗi đã chuẩn hóa. Tránh ghi raw URL, raw query string, request body hoặc toàn bộ header.

Nếu hệ thống bắt buộc ghi một số query parameter để chẩn đoán, phải có cơ chế redaction trước khi dữ liệu được ghi xuống đĩa hoặc gửi đến hệ thống tập trung. Các tên trường cần loại bỏ thường bao gồm:

- `code`, `state`, `access_token`, `id_token`, `refresh_token`.
- `code_verifier`, `client_secret`, `client_assertion`.
- `session_state`, `error_description` và các tham số xác thực khác theo profile.
- Cookie phiên và header `Authorization`.

Không chỉ che một số tên tham số đã biết rồi ghi mọi trường còn lại. Allowlist an toàn hơn vì giao thức hoặc nhà cung cấp có thể bổ sung tham số mới trong tương lai.

### Không quên log request body

Nếu sử dụng `response_mode=form_post`, các tham số phản hồi có thể nằm trong HTTP request body thay vì query string. Cách này giảm khả năng code xuất hiện trong URL và referrer, nhưng body vẫn có thể bị ghi bởi proxy, WAF, APM hoặc middleware. Callback POST cũng cần lọc `code`, `state` và trường nhạy cảm trước khi logging. Không bật body capture toàn phần cho endpoint callback.

## 6. Quy trình callback an toàn

Một callback được thiết kế tốt nên thực hiện các bước theo thứ tự:

1. Nhận request tại endpoint chuyên biệt qua HTTPS.
2. Không khởi tạo analytics, session replay hoặc tài nguyên bên thứ ba.
3. Xác định giao dịch đang chờ và xác minh `state`; kiểm tra issuer/authorization response theo profile nếu có nhiều issuer.
4. Đổi authorization code tại token endpoint tin cậy qua TLS, gửi `code_verifier` và xác thực client nếu cần.
5. Với OIDC, xác minh ID token trước khi chấp nhận kết quả xác thực; với OAuth thuần, không suy ra danh tính người dùng chỉ từ việc đổi code thành công.
6. Tạo phiên ứng dụng hoặc cập nhật trạng thái kết nối theo đúng kết quả đã xác minh.
7. Xóa dữ liệu giao dịch dùng một lần khỏi bộ nhớ/kho trạng thái theo chính sách.
8. Trả redirect đến một đường dẫn nội bộ đã cho phép, không phản chiếu URL đích do người dùng cung cấp.
9. Đảm bảo response có header chống cache và referrer phù hợp; trang đích không nhận code hoặc state trong URL.
10. Ghi log sự kiện đã chuẩn hóa, không ghi tham số callback hoặc token.

Ví dụ phản hồi sau khi xử lý thành công:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
```

`Location` nên là đường dẫn nội bộ đã được xác minh. Không lấy một URL tuyệt đối tùy ý từ tham số `next`, `return_to` hoặc tương tự rồi chuyển hướng đến đó. Redirect đến trang sạch giúp trình duyệt tiếp tục mà không mang code trong URL đích.

Với SPA, có thể dùng `history.replaceState` sau khi callback được xử lý. Tuy nhiên, nếu callback được xử lý ở backend, mô hình redirect 303 đến trang sạch thường giúp URL nhạy cảm không tiếp tục tồn tại trong giao diện người dùng. Trong cả hai trường hợp, server và proxy vẫn phải tránh ghi URL gốc.

## 7. Query mode và form_post: giảm rò rỉ nhưng không thay thế kiểm soát log

Với `response_mode=query`, code thường xuất hiện trong query string. Đây là cách phổ biến của Authorization Code Flow và cần được bảo vệ bằng các biện pháp ở bài học này.

Với `response_mode=form_post`, code được gửi trong phần thân HTTP POST. Cách này tránh đặt code trong URL và giảm một số đường rò rỉ qua browser history hoặc `Referer`, nhưng có các giới hạn:

- Request body có thể bị ghi bởi WAF, reverse proxy, APM hoặc công cụ debug.
- Callback POST có thể tương tác khác với cookie `SameSite` và cơ chế chống CSRF của ứng dụng.
- Client vẫn phải kiểm tra `state`, PKCE và đổi code đúng giao dịch.
- Không được bật body logging toàn phần cho callback.

Do đó, form_post là một lựa chọn response mode khi provider và client hỗ trợ, không phải biện pháp thay thế việc lọc analytics, referrer và log.

## 8. Các dữ liệu không nên ghi trong telemetry

| Dữ liệu | Vì sao cần bảo vệ | Cách ghi nhận thay thế |
|---|---|---|
| Authorization code (`code`) | Có thể bị thử đổi trong thời gian còn hiệu lực. | Ghi kết quả xử lý, không ghi giá trị code. |
| `state` | Liên kết giao dịch và có thể hỗ trợ tương quan callback. | Ghi request ID nội bộ riêng, không ghi state thô. |
| Access token / ID token | Là thông tin xác thực hoặc dữ liệu danh tính. | Ghi token type, issuer đã cấu hình hoặc kết quả xác minh nếu thực sự cần. |
| Refresh token | Có thể duy trì quyền truy cập lâu hơn access token. | Ghi sự kiện rotation/refresh thành công hoặc thất bại, không ghi token. |
| PKCE `code_verifier` | Bí mật dùng để đổi authorization code. | Chỉ ghi kết quả PKCE validation nếu có thể quan sát an toàn. |
| Client secret/private key assertion | Credential xác thực client. | Ghi phương thức xác thực và kết quả, không ghi credential. |
| Cookie phiên và header Authorization | Có thể cho phép tiếp tục phiên hoặc gọi API. | Ghi mã phiên nội bộ đã được bảo vệ hoặc request ID, không ghi giá trị cookie/header. |
| `error_description` nguyên văn | Có thể chứa chi tiết nội bộ hoặc thông tin người dùng. | Ánh xạ sang mã lỗi nội bộ và lưu thông tin chẩn đoán đã lọc. |

Không dùng hash đơn giản của authorization code hoặc token làm mã tương quan mặc định. Hash vẫn tạo ra một dấu vết liên kết ổn định và có thể cho phép đối chiếu giữa các hệ thống. Ưu tiên request ID ngẫu nhiên do ứng dụng tạo, không suy ra từ credential.

## 9. Kiểm thử các đường rò rỉ

Sau khi cấu hình, cần kiểm thử trên môi trường staging bằng một giao dịch đăng nhập thử nghiệm và xác nhận dữ liệu nhạy cảm không xuất hiện ở bất kỳ lớp quan sát nào.

| Vị trí kiểm tra | Cách xác minh | Kết quả mong đợi |
|---|---|---|
| Analytics dashboard | Kiểm tra page location, event properties, breadcrumbs và session replay | Không có code, state, token hoặc URL callback đầy đủ. |
| Browser Network panel | Quan sát request do callback tạo ra | Không có request tài nguyên bên thứ ba trước khi URL được làm sạch. |
| HTTP `Referer` | Kiểm tra request đến tài nguyên cùng origin và cross-origin trong thử nghiệm | Không gửi URL callback có query nhạy cảm. |
| CDN/proxy access log | Tìm request callback trong log của từng lớp | Chỉ có route đã chuẩn hóa, không có query string. |
| WAF/API gateway | Kiểm tra log request và body capture | Không ghi tham số callback hoặc body có code. |
| Application log | Kiểm tra success, error và exception path | Không ghi code, state, token, verifier hoặc raw callback URL. |
| APM/distributed trace | Kiểm tra span attributes, URL và header capture | Không có raw query, Authorization header hoặc cookie. |
| Error reporting | Tạo callback lỗi trong môi trường thử nghiệm | Stack trace/breadcrumb không chứa tham số nhạy cảm. |
| Trang đích sau callback | Kiểm tra URL, cache và referrer | URL sạch; response không cache dữ liệu xác thực; không phát tán referrer. |

Nên kiểm thử cả callback thành công và callback lỗi, bao gồm `access_denied`, state không khớp, code hết hạn và token exchange thất bại. Lỗi thường làm ứng dụng ghi toàn bộ URL hoặc request object để chẩn đoán; đây là thời điểm dễ phát sinh rò rỉ nhất.

## 10. Xử lý khi code đã xuất hiện trong log hoặc analytics

Nếu phát hiện authorization code hoặc dữ liệu xác thực đã bị ghi vào nơi không phù hợp:

1. Xác định lớp đã lưu dữ liệu, khoảng thời gian, hệ thống nhận bản sao và nhóm người có quyền truy cập.
2. Giới hạn quyền truy cập log/analytics bị ảnh hưởng; tạm dừng việc chuyển tiếp dữ liệu nếu cần.
3. Đánh giá code còn hiệu lực hay đã được đổi. Authorization code thường ngắn hạn và dùng một lần, nhưng cần dựa trên thời điểm, trạng thái giao dịch và log token endpoint.
4. Nếu có dấu hiệu code bị sử dụng trái phép, xử lý token/grant được phát hành từ giao dịch đó: thu hồi refresh token hoặc grant theo khả năng, kết thúc phiên liên quan và điều tra request API bất thường.
5. Xóa hoặc rút ngắn thời gian lưu bản ghi chứa dữ liệu nhạy cảm theo chính sách lưu trữ và yêu cầu pháp lý; không tạo thêm bản sao khi điều tra.
6. Sửa cấu hình tại nguồn: analytics, Referrer Policy, CDN, proxy, application logger, APM và error reporting.
7. Tạo giao dịch thử nghiệm mới để xác nhận dữ liệu không còn bị ghi trước khi đóng sự cố.

Không giả định xóa log ở một nơi sẽ xóa mọi bản sao. Dữ liệu có thể đã được chuyển đến SIEM, kho lưu trữ lạnh, hệ thống sao lưu hoặc nhà cung cấp telemetry. Cần xác định toàn bộ nơi nhận và áp dụng quy trình xử lý dữ liệu nhạy cảm của tổ chức.

## 11. Những lỗi triển khai thường gặp

- **Chỉ xóa query bằng JavaScript:** server, CDN hoặc proxy đã có thể ghi URL trước khi script chạy.
- **Chỉ tắt analytics nhưng vẫn ghi access log:** các lớp hạ tầng vẫn có thể lưu authorization code.
- **Dùng Referrer Policy mặc định:** URL callback có thể được gửi trong một số request do tài liệu tạo ra; callback nên có `no-referrer`.
- **Cho phép script bên thứ ba trên callback:** script có thể đọc URL, DOM hoặc gửi telemetry trước khi URL được làm sạch.
- **Ghi `$request` hoặc URL đầy đủ:** query string chứa code và state được lưu nguyên vẹn.
- **Chỉ lọc tên tham số đã biết:** tham số mới hoặc tên khác theo provider có thể lọt qua; ưu tiên allowlist trường log.
- **Dùng form_post rồi bật body logging:** code chỉ chuyển từ URL sang request body và vẫn bị ghi lại.
- **Chỉ kiểm tra luồng thành công:** nhánh lỗi thường ghi raw request để chẩn đoán.
- **Cho rằng PKCE làm code không còn nhạy cảm:** PKCE giảm khả năng sử dụng code bị đánh cắp, nhưng không ngăn rò rỉ hoặc bảo vệ các dữ liệu liên quan khác.
- **Chuyển hướng đến URL do người dùng nhập:** có thể tạo open redirect và làm lộ thông tin sau callback.

## 12. Checklist bảo vệ callback

- [ ] Callback là endpoint chuyên biệt, tối giản và chỉ dùng HTTPS trong môi trường web production.
- [ ] Không tải analytics, tag manager, pixel, session replay hoặc script bên thứ ba trên callback.
- [ ] Analytics chỉ nhận route và kết quả đã chuẩn hóa, không nhận URL/query/fragment.
- [ ] Callback và trang xác thực nhạy cảm trả `Referrer-Policy: no-referrer`.
- [ ] Callback trả `Cache-Control: no-store` và không lưu nội dung xác thực vào cache.
- [ ] CDN, proxy, WAF, web server, ứng dụng và APM không ghi query/body nhạy cảm.
- [ ] Logging dùng allowlist trường; không ghi raw URL, raw request body, Authorization header hoặc cookie.
- [ ] Có redaction trước khi dữ liệu được lưu hoặc chuyển đến hệ thống tập trung.
- [ ] Callback xác minh `state`, issuer theo profile và PKCE; code chỉ được đổi một lần.
- [ ] Sau khi xử lý, ứng dụng chuyển đến URL nội bộ sạch và không phản chiếu đích ngoài.
- [ ] Kiểm thử cả callback thành công và lỗi trên mọi lớp log/telemetry.
- [ ] Có quy trình ứng phó khi dữ liệu callback đã bị ghi hoặc chia sẻ ngoài ý muốn.

## 13. Ghi nhớ

Authorization code và state có thể rò rỉ qua URL callback nếu analytics thu thập page location, trình duyệt gửi `Referer` đến tài nguyên khác hoặc hạ tầng ghi đầy đủ request URL. Bảo vệ phải được triển khai ở cả ba lớp: không chạy analytics/script bên thứ ba trên callback và chỉ gửi event đã chuẩn hóa; đặt `Referrer-Policy: no-referrer` và chuyển hướng sớm đến URL sạch; cấu hình CDN, proxy, WAF, application logger và APM dùng allowlist, loại bỏ query/body/header nhạy cảm trước khi lưu. `history.replaceState` và `form_post` có thể giảm một số đường rò rỉ nhưng không thay thế việc lọc log ở server. PKCE bảo vệ việc đổi code nhưng không làm code hoặc dữ liệu giao dịch trở thành thông tin có thể ghi công khai. Hãy kiểm thử cả luồng thành công và lỗi, đồng thời có quy trình xử lý nếu dữ liệu đã xuất hiện trong log hoặc analytics.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Authorization Code Grant và Redirection Endpoint.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, bảo vệ authorization response và credential.
- RFC 6750 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*, lưu ý bảo vệ bearer token.
- W3C — *Referrer Policy*, định nghĩa header `Referrer-Policy` và cách trình duyệt gửi referrer.
