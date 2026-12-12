# Cookie attribute HttpOnly, Secure và SameSite

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Header và cookie**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Cookie thường được dùng để duy trì session, lưu trạng thái đăng nhập hoặc mang một mã định danh do server cấp. Vì cookie được browser tự động gửi trong những request phù hợp với domain, path, scheme và chính sách cookie, cấu hình sai có thể làm tăng nguy cơ đánh cắp session, lạm dụng request cross-site hoặc gửi cookie qua kết nối không an toàn.

Ba thuộc tính bảo mật cần hiểu rõ là:

- **HttpOnly:** ngăn JavaScript đọc cookie qua các API như document.cookie.
- **Secure:** giới hạn việc gửi cookie vào các kết nối an toàn, thông thường là HTTPS.
- **SameSite:** kiểm soát việc browser gửi cookie trong các request có nguồn gốc site khác, giúp giảm một số dạng Cross-Site Request Forgery (CSRF).

Ba thuộc tính giải quyết các rủi ro khác nhau và nên được cấu hình tường minh cho session cookie. Chúng bổ sung cho việc bảo vệ session ở server, CSRF token, kiểm tra Origin và phòng chống XSS; không thuộc tính nào tự nó bảo đảm session an toàn.

## 1. Cookie được gửi và nhận như thế nào?

Server tạo cookie bằng header Set-Cookie trong response. Browser lưu cookie theo các thuộc tính và chính sách của nó, sau đó tự gửi cookie trong những request phù hợp bằng header Cookie.

Ví dụ:

~~~http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Trong ví dụ này:

- __Host-session là tên cookie có prefix __Host-.
- opaque-session-id là giá trị session không mang thông tin bí mật có thể suy đoán; server tra cứu session tương ứng.
- Path=/ cho phép cookie được gửi tới các path trong host.
- Secure yêu cầu gửi cookie qua kết nối an toàn.
- HttpOnly ngăn JavaScript đọc giá trị cookie.
- SameSite=Lax giới hạn việc gửi cookie trong phần lớn request cross-site, đồng thời cho phép một số điều hướng cấp cao an toàn.

Browser chỉ gửi giá trị cookie trong request; các thuộc tính như HttpOnly, Secure và SameSite là metadata được browser áp dụng, không được gửi lại như một phần của header Cookie. Server phải thiết lập thuộc tính qua Set-Cookie và kiểm tra response thực tế để xác nhận browser nhận đúng cấu hình.

Không lưu mật khẩu, access token dài hạn hoặc dữ liệu nhạy cảm trực tiếp trong cookie nếu không có thiết kế bảo vệ phù hợp. Cookie thường nên chứa một session identifier ngẫu nhiên, khó đoán, có thể thu hồi và được kiểm tra ở server.

## 2. HttpOnly: hạn chế JavaScript đọc cookie

Khi cookie có thuộc tính HttpOnly, browser không cho JavaScript truy cập giá trị cookie qua document.cookie. Điều này đặc biệt hữu ích với cookie session vì một lỗ hổng XSS thường cho phép mã JavaScript chạy trong origin của ứng dụng.

Ví dụ cookie không có HttpOnly:

~~~http
Set-Cookie: session=abc123; Path=/; Secure; SameSite=Lax
~~~

JavaScript chạy trong trang có thể đọc cookie không có HttpOnly:

~~~js
const visibleCookies = document.cookie;
~~~

Cookie session có HttpOnly:

~~~http
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Với cấu hình này, document.cookie không trả về cookie session. Browser vẫn tự gửi cookie đó trong các request phù hợp; HttpOnly không ngăn browser đính kèm cookie vào request fetch/XHR hoặc điều hướng.

### HttpOnly giúp gì và không giúp gì?

HttpOnly làm giảm khả năng script phía client đọc và lấy cắp trực tiếp giá trị cookie. Tuy nhiên:

- XSS vẫn có thể thực hiện hành động dưới quyền người dùng bằng cách gửi request cùng origin; browser vẫn tự đính kèm cookie.
- XSS có thể đọc hoặc thay đổi nội dung trang, thao tác biểu mẫu và lấy dữ liệu mà người dùng hiện tại được phép xem.
- Cookie không có HttpOnly, token trong local storage hoặc dữ liệu khác vẫn có thể bị script đọc.
- HttpOnly không ngăn CSRF, không xác thực người dùng và không bảo vệ session nếu server bị lộ.
- HttpOnly không mã hóa cookie và không ngăn người dùng hoặc công cụ của họ quản lý cookie.

Vì vậy, đặt HttpOnly cho cookie session và cookie xác thực nhạy cảm, đồng thời tiếp tục phòng chống XSS bằng output encoding theo context, template auto-escaping, DOM API an toàn và sanitizer cho rich HTML.

## 3. Secure: chỉ gửi cookie qua kết nối an toàn

Thuộc tính Secure yêu cầu browser chỉ gửi cookie qua kết nối an toàn, thông thường là HTTPS. Điều này giảm nguy cơ cookie bị lộ khi request đi qua kết nối HTTP không mã hóa.

Ví dụ:

~~~http
Set-Cookie: session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Nếu cookie session không có Secure, một cấu hình hoặc đường dẫn HTTP không an toàn có thể khiến cookie bị gửi qua kết nối không được mã hóa. Kẻ có khả năng quan sát hoặc can thiệp lưu lượng có thể thu thập cookie và chiếm session.

### Secure không thay thế HTTPS toàn hệ thống

Secure là thuộc tính ở phía browser cho cookie cụ thể. Ứng dụng vẫn cần:

- Chuyển hướng HTTP sang HTTPS và tránh phục vụ trang đăng nhập qua HTTP.
- Dùng TLS hợp lệ, cấu hình certificate và cipher suite phù hợp.
- Cân nhắc HTTP Strict Transport Security (HSTS) để browser ưu tiên HTTPS cho host.
- Tránh mixed content và endpoint API không an toàn.
- Bảo đảm reverse proxy truyền đúng thông tin scheme tới ứng dụng khi ứng dụng tạo cookie.

Secure không mã hóa dữ liệu cookie trong database, không bảo vệ khỏi XSS và không ngăn cookie bị sử dụng nếu session identifier đã bị lộ qua log, URL hoặc hệ thống khác. Với môi trường localhost, browser có một số xử lý đặc biệt cho secure context; không lấy ngoại lệ phát triển local làm lý do bỏ Secure trên production.

## 4. SameSite: kiểm soát cookie trong request cross-site

SameSite là thuộc tính cho biết browser có gửi cookie trong request được khởi tạo từ một site khác hay không. Nó giúp giảm CSRF vì nhiều request giả mạo từ trang bên ngoài sẽ không mang cookie session như trong request cùng site.

Ba giá trị phổ biến:

| Giá trị | Hành vi khái quát | Trường hợp sử dụng |
|---|---|---|
| Strict | Không gửi cookie trong phần lớn ngữ cảnh request cross-site | Ứng dụng cần chính sách chặt và không phụ thuộc cookie khi người dùng đi từ liên kết ngoài vào |
| Lax | Cho phép cookie trong một số điều hướng top-level an toàn từ site khác; chặn phần lớn request cross-site khác | Baseline phù hợp cho nhiều session cookie web |
| None | Cho phép cookie trong request cross-site, subject to các chính sách browser khác | Tích hợp cần cookie trong iframe hoặc luồng cross-site thực sự |

Các chi tiết gửi cookie phụ thuộc loại request, browser và chính sách hiện hành. Không xem bảng trên là thay thế cho kiểm thử tích hợp trên các browser mục tiêu.

### SameSite=Strict

Strict hạn chế cookie trong ngữ cảnh cross-site chặt hơn. Khi người dùng nhấp một liên kết từ site bên ngoài để mở ứng dụng, cookie Strict có thể không được gửi trong request điều hướng ban đầu. Điều này có thể khiến ứng dụng không nhận ra session ở lần tải đầu, ảnh hưởng trải nghiệm deep link hoặc luồng đăng nhập từ bên ngoài.

Chọn Strict khi chính sách ứng dụng ưu tiên giảm tối đa việc gửi cookie cross-site và đã kiểm tra các luồng điều hướng, liên kết ngoài, SSO và callback.

### SameSite=Lax

Lax thường là lựa chọn cân bằng cho cookie session của ứng dụng web. Browser có thể gửi cookie trong một số điều hướng top-level an toàn, thường là GET, nhưng hạn chế cookie trong các request cross-site như form POST hoặc subresource request.

Không dùng GET để thay đổi trạng thái chỉ vì SameSite=Lax thường cho phép một số điều hướng GET cross-site. GET nên an toàn và không có side effect nghiệp vụ. Các hành động thay đổi dữ liệu cần dùng phương thức phù hợp, CSRF protection và authorization.

### SameSite=None

None cho phép cookie được gửi trong ngữ cảnh cross-site nếu các điều kiện khác cho phép. Các browser hiện đại yêu cầu cookie SameSite=None phải đồng thời có Secure; ví dụ:

~~~http
Set-Cookie: embedded-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=None
~~~

Chỉ dùng None khi chức năng thực sự cần cookie cross-site, chẳng hạn một số tích hợp iframe hoặc dịch vụ nhúng. Cần đánh giá thêm chính sách chặn third-party cookies, partitioning và khác biệt giữa browser; SameSite=None không bảo đảm cookie bên thứ ba luôn được lưu hoặc gửi.

Khi dùng None, tăng cường CSRF token, kiểm tra Origin/Referer khi phù hợp, xác thực request ở server và giới hạn quyền của session. Không đặt None chỉ để sửa lỗi đăng nhập mà chưa hiểu request nào cần cookie cross-site.

## 5. SameSite không đồng nghĩa với same-origin

Origin và site là hai khái niệm khác nhau:

- **Origin** gồm scheme, hostname và port.
- **Site** trong mô hình SameSite dựa trên scheme và registrable domain (cách tính schemeful site); port không tạo ra site mới.

Hai subdomain có thể là khác origin nhưng cùng site. Ví dụ https://app.example.com và https://files.example.com là hai origin khác nhau, nhưng thường được xem là cùng site theo mô hình schemeful site. Vì vậy, SameSite không phải cơ chế cô lập giữa các subdomain của cùng một site.

Nếu một subdomain bị chiếm quyền hoặc có ứng dụng kém tin cậy, request từ subdomain đó có thể được xem là same-site và mang cookie tùy các thuộc tính khác. Cần kiểm soát subdomain, tránh cấp cookie Domain quá rộng và dùng kiểm tra Origin/CSRF token cho hành động nhạy cảm.

SameSite cũng không thay thế Same-Origin Policy, CORS hoặc authorization. CORS điều khiển việc script từ origin khác có thể đọc response theo chính sách nào; SameSite ảnh hưởng việc browser gửi cookie; authorization quyết định request đã xác thực có được phép thực hiện hành động hay không.

## 6. Cấu hình session cookie an toàn

Với session cookie cho ứng dụng web thông thường, baseline thường là:

~~~http
Set-Cookie: __Host-session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Các lựa chọn cần được quyết định theo kiến trúc:

- Secure: bật trong production khi ứng dụng dùng HTTPS.
- HttpOnly: bật cho session identifier và cookie xác thực nhạy cảm.
- SameSite=Lax: lựa chọn khởi đầu phổ biến; chuyển Strict nếu luồng sản phẩm cho phép, hoặc None khi có nhu cầu cross-site đã được đánh giá.
- Path=/: đặt phạm vi gửi cookie trên toàn ứng dụng nếu cần.
- Bỏ thuộc tính Domain nếu không cần chia sẻ cookie cho subdomain; cookie khi đó là host-only.
- Đặt Max-Age hoặc Expires phù hợp với vòng đời session; session nhạy cảm nên có thời hạn và cơ chế thu hồi ở server.

Ví dụ Express:

~~~js
res.cookie("session", sessionId, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  maxAge: 30 * 60 * 1000
});
~~~

Trong Express, maxAge được tính bằng milliseconds. Tùy framework, tên option và đơn vị có thể khác; đọc tài liệu của phiên bản đang dùng và xác minh header Set-Cookie cuối cùng. Không giả định cấu hình mặc định của framework phù hợp với mọi môi trường.

## 7. Cookie prefixes __Host- và __Secure-

Browser hiện đại hỗ trợ một số cookie name prefix với điều kiện bắt buộc:

- __Secure-: cookie phải được đặt từ secure origin và có thuộc tính Secure.
- __Host-: cookie phải được đặt từ secure origin, có Secure, có Path=/ và không có thuộc tính Domain.

Ví dụ:

~~~http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Prefix __Host- giúp ràng buộc cookie với host cụ thể, tránh một subdomain đặt cookie cùng tên với phạm vi Domain rộng để ghi đè trong những trường hợp browser hỗ trợ và thực thi prefix. Không thêm Domain=.example.com vào cookie __Host-; điều đó vi phạm điều kiện prefix và browser phải từ chối cookie.

Prefix là lớp bảo vệ bổ sung phụ thuộc browser hỗ trợ. Vẫn phải đặt thuộc tính rõ ràng, kiểm tra host/path/domain và không dùng prefix như sự thay thế cho session management.

## 8. Domain và Path: giới hạn phạm vi cookie

Cookie có thể có thuộc tính Domain và Path, quyết định những host/path nào phù hợp để browser gửi cookie.

- Nếu bỏ Domain, cookie là host-only và chỉ được gửi tới host đã đặt nó.
- Nếu đặt Domain=example.com, cookie có thể được gửi tới domain đó và các subdomain phù hợp.
- Path=/account giới hạn cookie cho các path bắt đầu bằng phạm vi phù hợp; Path không phải ranh giới bảo mật đáng tin để cô lập ứng dụng.

Không đặt Domain rộng hơn nhu cầu. Chia sẻ cookie giữa nhiều subdomain làm tăng số thành phần có thể ảnh hưởng tới cookie và có thể tạo rủi ro cookie tossing hoặc xung đột tên. Ưu tiên host-only cookie; nếu cần chia sẻ, đánh giá tất cả subdomain và quyền kiểm soát DNS/hosting.

Path chủ yếu là cơ chế chọn request, không thay thế SameSite, authorization hoặc origin isolation. Ứng dụng trên cùng host không nên dựa vào Path để bảo vệ session khỏi ứng dụng khác có thể chạy dưới cùng origin.

## 9. CSRF: SameSite là một lớp, không phải toàn bộ giải pháp

CSRF xảy ra khi browser gửi request mang thông tin xác thực của người dùng tới ứng dụng mà người dùng không chủ ý thực hiện hành động đó. Cookie được browser tự động đính kèm là một phần của bề mặt rủi ro.

SameSite giảm một số request cross-site có cookie, nhưng không loại bỏ mọi trường hợp:

- Request same-site từ subdomain khác có thể vẫn mang cookie.
- Một số điều hướng top-level an toàn vẫn được Lax cho phép.
- Ứng dụng có thể có endpoint thay đổi trạng thái qua GET.
- Browser hoặc tích hợp cũ có thể có hành vi khác.
- Request từ môi trường đã bị compromise hoặc XSS cùng site có thể không bị SameSite chặn.

Với hành động thay đổi trạng thái, kết hợp:

1. CSRF token không thể đoán, gắn với session hoặc request theo thiết kế.
2. Kiểm tra Origin và/hoặc Referer cho các request phù hợp.
3. Chỉ dùng GET/HEAD cho thao tác không thay đổi trạng thái.
4. Xác thực và authorization ở server cho từng hành động.
5. SameSite phù hợp với luồng sản phẩm.
6. Xác nhận bổ sung cho hành động nhạy cảm như thay đổi email, mật khẩu hoặc phương thức thanh toán.

Không xem việc một request có SameSite cookie là bằng chứng người dùng chủ ý thực hiện hành động.

## 10. Xóa và xoay vòng cookie đúng cách

Khi đăng xuất hoặc thu hồi session, server cần vô hiệu hóa session ở phía server và gửi cookie hết hạn với phạm vi phù hợp. Để xóa cookie, Path và Domain phải khớp với cookie cần xóa; nếu trước đó cookie có các phạm vi khác nhau, cần xử lý từng cookie tương ứng.

Ví dụ:

~~~http
Set-Cookie: __Host-session=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

Xóa cookie phía browser mà không thu hồi session ở server có thể không đủ nếu giá trị cookie đã bị sao chép ở nơi khác. Ngược lại, thu hồi session ở server khiến cookie cũ không còn giá trị ngay cả khi browser vẫn giữ nó. Sau đăng nhập, nâng quyền hoặc thay đổi thông tin xác thực, cân nhắc rotate session identifier để giảm session fixation và giới hạn tác động của session cũ.

Không ghi giá trị session cookie vào log, URL, analytics hoặc thông báo lỗi. Khi cần điều tra, dùng session ID đã băm hoặc correlation ID không thể dùng để xác thực.

## 11. Sai lầm thường gặp

| Sai lầm | Vì sao không an toàn hoặc không đúng | Cách xử lý |
|---|---|---|
| Không bật HttpOnly cho session cookie | XSS có thể đọc trực tiếp giá trị cookie qua JavaScript | Bật HttpOnly cho cookie xác thực nhạy cảm |
| Cho rằng HttpOnly chặn XSS | Script vẫn có thể gửi request dưới quyền session của người dùng | Phòng chống XSS và giảm quyền session |
| Không bật Secure | Cookie có thể bị gửi qua kết nối không an toàn | Dùng HTTPS và Secure trong production |
| Cho rằng Secure mã hóa cookie ở mọi nơi | Secure chỉ điều khiển việc browser gửi cookie qua kênh an toàn | Bảo vệ log, storage và session server riêng |
| Dùng SameSite=None mà thiếu Secure | Browser hiện đại thường từ chối cookie | Ghép None với Secure và kiểm thử browser |
| Dùng Strict mà không kiểm tra SSO/deep link | Cookie có thể không được gửi ở điều hướng đầu từ site ngoài | Chọn chính sách dựa trên luồng thực tế |
| Dùng Lax rồi cho GET thay đổi trạng thái | Điều hướng GET cross-site có thể vẫn mang cookie | GET không có side effect; CSRF token cho hành động thay đổi |
| Tin SameSite ngăn mọi CSRF | Same-site subdomain, XSS và một số luồng vẫn có thể gửi cookie | Kết hợp CSRF token, Origin check và authorization |
| Đặt Domain rộng cho mọi subdomain | Mở rộng phạm vi cookie và tăng rủi ro từ subdomain | Ưu tiên host-only cookie |
| Chỉ xóa cookie ở browser | Session phía server có thể vẫn còn hiệu lực | Thu hồi session ở server và xóa cookie đúng scope |

## 12. Kiểm thử cookie attributes

Kiểm thử cần xem header Set-Cookie từ response thực tế và hành vi browser, không chỉ kiểm tra cấu hình trong source. Bao phủ đăng nhập, refresh, SSO, iframe, logout, hết hạn và các môi trường HTTP/HTTPS.

Ma trận kiểm thử:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Đăng nhập thành công | Session cookie có HttpOnly, Secure và SameSite theo chính sách |
| JavaScript đọc document.cookie | Không thấy session cookie có HttpOnly |
| Request qua HTTPS | Browser gửi cookie phù hợp với domain/path/SameSite |
| Request qua HTTP | Cookie Secure không được gửi theo hành vi browser thông thường |
| Request cross-site POST | Cookie Lax/Strict không được gửi theo chính sách tương ứng |
| Điều hướng top-level cross-site GET | Kiểm tra hành vi Lax và trải nghiệm đăng nhập/deep link |
| Cookie SameSite=None | Có Secure và kiểm tra chính sách third-party cookie của browser |
| Iframe hoặc SSO | Luồng hoạt động đúng với SameSite được chọn; có CSRF protection |
| Subdomain khác | Cookie host-only không được gửi sang subdomain không thuộc host |
| Logout | Session bị thu hồi ở server và cookie được xóa đúng Path/Domain |
| Session rotation | Identifier cũ bị vô hiệu hóa sau đăng nhập hoặc thay đổi quyền |
| Proxy/TLS termination | Response cuối cùng vẫn có Secure và các thuộc tính cần thiết |

Trong browser DevTools, xem tab Application/Storage để kiểm tra cookie flags và tab Network để kiểm tra Set-Cookie cùng request Cookie. Tự động hóa test với browser mục tiêu để xác nhận hành vi cross-site; không chỉ dựa vào unit test của hàm tạo cookie.

## 13. Checklist review

- [ ] Session identifier là giá trị ngẫu nhiên, không chứa dữ liệu nhạy cảm và có thể thu hồi ở server.
- [ ] Cookie xác thực nhạy cảm có HttpOnly.
- [ ] Cookie production có Secure và ứng dụng dùng HTTPS.
- [ ] SameSite được đặt tường minh theo yêu cầu; Lax là baseline phổ biến, Strict/None có lý do rõ ràng.
- [ ] SameSite=None luôn đi cùng Secure và được kiểm thử trên browser mục tiêu.
- [ ] Không coi SameSite là biện pháp CSRF duy nhất; hành động thay đổi trạng thái có CSRF token/Origin check phù hợp.
- [ ] GET/HEAD không thực hiện thay đổi trạng thái nghiệp vụ.
- [ ] Ưu tiên host-only cookie; Domain và Path chỉ mở rộng khi có yêu cầu.
- [ ] Cân nhắc prefix __Host- cho session cookie nếu kiến trúc hỗ trợ.
- [ ] Max-Age/Expires phù hợp với vòng đời session và chính sách thu hồi.
- [ ] Logout thu hồi session ở server và xóa cookie đúng Path/Domain.
- [ ] Session identifier được rotate sau đăng nhập hoặc thay đổi quyền phù hợp.
- [ ] Không ghi cookie/session ID vào log, URL hoặc analytics.
- [ ] Kiểm thử header Set-Cookie và hành vi thực tế qua proxy/CDN, HTTPS, SSO và iframe.

## Kết luận

HttpOnly, Secure và SameSite bảo vệ ba khía cạnh khác nhau của cookie. HttpOnly ngăn JavaScript đọc trực tiếp session cookie nhưng không chặn XSS thực hiện request dưới quyền người dùng. Secure giới hạn việc browser gửi cookie qua kết nối an toàn nhưng không thay thế HTTPS hoặc bảo vệ cookie ở nơi lưu trữ. SameSite giảm một số request cross-site có cookie nhưng không thay thế CSRF token, kiểm tra Origin và authorization. Hãy đặt các thuộc tính tường minh cho cookie xác thực, ưu tiên host-only và prefix __Host- khi phù hợp, quản lý vòng đời session ở server và kiểm thử hành vi browser trên các luồng đăng nhập, SSO, iframe, logout và request cross-site.
