# Frame embedding và clickjacking liên quan đến output

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Browser output security**. Nội dung giải thích cách kiểm soát việc một trang web có được nhúng trong frame của website khác hay không, vì sao clickjacking có thể khiến người dùng thao tác trên giao diện bị che phủ hoặc đánh lừa, và cách cấu hình response header để giới hạn frame embedding.

Khi server trả HTML, browser có thể hiển thị trang đó trong cửa sổ độc lập hoặc bên trong `iframe`, `frame` hay một ngữ cảnh nhúng tương tự. Nếu một trang nhạy cảm cho phép website không tin cậy nhúng nó, attacker có thể đặt trang thật dưới các lớp giao diện đánh lạc hướng để người dùng vô tình bấm vào nút, liên kết hoặc vùng thao tác của trang thật. Đây là vấn đề bảo vệ output và giao diện browser; cần kiểm soát ở response của trang được nhúng, đồng thời bảo vệ các hành động nhạy cảm bằng authorization, CSRF protection và xác nhận nghiệp vụ phù hợp.

## 1. Frame embedding là gì?

Frame embedding là cách browser hiển thị một tài liệu HTML bên trong một tài liệu khác. Các cơ chế phổ biến gồm:

- `iframe`: nhúng một trang độc lập bên trong trang hiện tại.
- `frame` và `frameset`: cơ chế cũ, ít dùng trong ứng dụng hiện đại.
- `object` hoặc `embed`: có thể tải nội dung tài liệu hoặc tài nguyên có khả năng hiển thị.
- Các component/portal của nền tảng có thể tạo ngữ cảnh nhúng tương tự.

Trang nằm trong frame thường được gọi là framed document hoặc child document; trang chứa frame là parent/embedding document. Một trang có thể nằm trong nhiều tầng frame, ví dụ trang ứng dụng nằm trong frame của portal, và portal lại nằm trong frame của một trang tổng hợp.

Việc nhúng có use case hợp lệ:

- Portal doanh nghiệp hiển thị dashboard của một ứng dụng khác.
- Nhà cung cấp thanh toán nhúng checkout vào cửa hàng.
- Ứng dụng hỗ trợ hiển thị tài liệu hoặc báo cáo.
- Sản phẩm cung cấp widget được đối tác nhúng.
- Trang đăng nhập hoặc consent được tích hợp vào một luồng sản phẩm đã thiết kế.

Tuy nhiên, một trang không cần hỗ trợ embedding nên từ chối bị nhúng. Đối với trang chứa dữ liệu cá nhân, session, chức năng quản trị hoặc thao tác thay đổi trạng thái, policy framing cần được xác định rõ theo use case.

## 2. Clickjacking là gì?

Clickjacking (UI redressing) là kỹ thuật đánh lừa người dùng tương tác với một giao diện khác với giao diện mà họ nghĩ mình đang thao tác. Một trang độc hại có thể hiển thị nội dung dụ người dùng bấm, trong khi một frame chứa trang mục tiêu được đặt chồng hoặc căn chỉnh để nhận thao tác thực tế.

Người dùng có thể tưởng rằng mình đang:

- Bấm nút phát video nhưng thực tế bấm nút xác nhận trên trang tài khoản.
- Đóng một quảng cáo nhưng thực tế kích hoạt thao tác trên ứng dụng được nhúng.
- Chọn một phần tử trong trò chơi nhưng thực tế bấm nút cấp quyền hoặc thay đổi cài đặt.
- Bấm vào một vùng giao diện tưởng vô hại nhưng thực tế tương tác với chức năng nhạy cảm.

Clickjacking không nhất thiết cần đọc DOM hoặc response của trang mục tiêu. Browser vẫn có thể hiển thị một trang cross-origin trong frame và chuyển thao tác chuột/bàn phím tới trang đó, dù Same-Origin Policy ngăn parent script đọc nội dung bên trong frame.

Vì vậy, việc JavaScript của trang cha không thể đọc DOM cross-origin không đồng nghĩa người dùng không thể bị lừa bấm vào giao diện được nhúng.

## 3. Vì sao clickjacking liên quan đến output?

Server tạo HTML và response header; browser dùng chúng để quyết định tài liệu có được hiển thị trong frame hay không. Nếu trang nhạy cảm không đặt framing policy, browser có thể cho một origin không mong muốn nhúng trang đó.

Khi đó, attacker có thể kiểm soát lớp giao diện bên ngoài, bố cục, nội dung dụ người dùng và vị trí frame. Nội dung của trang mục tiêu vẫn được browser render theo session của người dùng đang đăng nhập. Điều này tạo rủi ro khi trang có nút hoặc control thực hiện hành động dựa trên session hiện tại.

Bảo vệ framing là một kiểm soát ở đầu ra HTML. Nó bổ sung cho các kiểm soát khác:

- Authentication xác minh người dùng.
- Authorization kiểm tra người dùng có quyền thực hiện hành động.
- CSRF protection kiểm tra request dùng credential tự động của browser có hợp lệ.
- Output encoding ngăn dữ liệu không tin cậy trở thành HTML/script.
- Framing policy ngăn trang bị nhúng trong ngữ cảnh không được phép.

Không có một header nào thay thế được toàn bộ các kiểm soát này.

## 4. Same-Origin Policy không tự ngăn clickjacking

Same-Origin Policy giới hạn khả năng một script đọc hoặc thao tác trực tiếp với dữ liệu của origin khác. Tuy nhiên, browser có thể cho phép trang A nhúng trang B trong `iframe` mà không cho JavaScript của A đọc DOM của B.

Ví dụ:

- `https://attacker.example` nhúng `https://bank.example` trong frame.
- Browser tải trang ngân hàng theo cookie/session hiện có nếu chính sách cookie cho phép.
- Parent page không đọc được DOM của ngân hàng.
- Người dùng vẫn có thể nhìn thấy một phần giao diện và thao tác lên frame.

CORS cũng không phải biện pháp chống clickjacking. CORS điều khiển việc script có được đọc response cross-origin qua một số API hay không; nó không quyết định trang có được phép xuất hiện trong frame.

Cần dùng chính sách frame embedding như CSP `frame-ancestors` hoặc `X-Frame-Options` để kiểm soát ai được phép nhúng trang.

## 5. Content-Security-Policy frame-ancestors

CSP directive `frame-ancestors` chỉ định origin nào được phép làm ancestor của tài liệu hiện tại. Nó kiểm soát việc trang có thể được nhúng trong frame hay không.

Ví dụ từ chối mọi embedding:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Chỉ cho phép cùng origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

Cho phép cùng origin và một portal đối tác đã được xác định:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example
~~~

Ý nghĩa:

- `'none'`: không cho phép bất kỳ ancestor nào nhúng tài liệu.
- `'self'`: chỉ cho phép ancestor cùng origin với tài liệu.
- Danh sách origin: cho phép các origin được khai báo theo source expression.
- Không có `frame-ancestors`: policy CSP đó không đặt giới hạn framing bằng directive này.

`frame-ancestors` cần được gửi trong HTTP response header của tài liệu cần bảo vệ. Không thể dựa vào thẻ `<meta http-equiv="Content-Security-Policy">` để áp dụng directive này; browser không xử lý `frame-ancestors` từ meta policy như một biện pháp framing enforcement.

## 6. frame-ancestors khác frame-src

Hai directive có tên gần nhau nhưng kiểm soát hai chiều khác nhau:

| Directive | Kiểm soát | Ví dụ |
|---|---|---|
| `frame-ancestors` | Ai được phép nhúng trang hiện tại? | Trang ngân hàng chỉ cho phép portal nội bộ làm ancestor. |
| `frame-src` | Trang hiện tại được phép tải frame từ đâu? | Portal chỉ nhúng widget từ `https://widget.example`. |

Ví dụ:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://widget.example; frame-ancestors 'self'
~~~

Ở đây trang hiện tại có thể nhúng frame từ `widget.example`, nhưng bản thân nó chỉ được nhúng bởi ancestor cùng origin. `frame-src` không thay thế `frame-ancestors`, và `default-src` không phải fallback cho `frame-ancestors`.

Khi rà soát CSP, không được kết luận đã chống clickjacking chỉ vì policy có `frame-src 'none'`. Directive đó giới hạn frame mà trang tải vào; nó không giới hạn website khác nhúng trang hiện tại.

## 7. X-Frame-Options cho tương thích

`X-Frame-Options` là response header cũ được thiết kế để kiểm soát framing. Hai giá trị thường dùng:

~~~http
X-Frame-Options: DENY
~~~

Từ chối hiển thị trang trong frame ở mọi origin.

~~~http
X-Frame-Options: SAMEORIGIN
~~~

Chỉ cho phép frame từ cùng origin theo cách browser hỗ trợ.

`ALLOW-FROM` từng được đề xuất để cho phép một origin cụ thể nhưng không được hỗ trợ nhất quán và đã lỗi thời. Không dùng nó làm cơ chế allowlist đối tác.

Với browser hiện đại, ưu tiên CSP `frame-ancestors` vì hỗ trợ danh sách source linh hoạt và là cơ chế hiện đại. Có thể gửi thêm `X-Frame-Options: DENY` hoặc `SAMEORIGIN` để hỗ trợ browser cũ, nhưng phải bảo đảm hai policy không mâu thuẫn với yêu cầu embedding.

Ví dụ trang không cho phép embedding:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

Ví dụ trang chỉ cho cùng origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

Không gửi nhiều giá trị `X-Frame-Options` khác nhau hoặc để proxy thêm header xung đột. Kiểm tra response thực tế sau tất cả middleware, reverse proxy và CDN.

## 8. Cho phép đối tác nhúng: allowlist phải hẹp

Một số sản phẩm có yêu cầu embedding hợp lệ. Khi đó, xác định chính xác origin của từng parent được phép và chỉ mở cho các trang cần thiết.

Ví dụ:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.partner.example https://reports.partner.example
~~~

Cần lưu ý:

- Scheme, hostname và port phải khớp policy dự kiến.
- Chỉ thêm origin đối tác có owner và use case cụ thể.
- Không dùng wildcard rộng như `https:` hoặc `*` cho trang nhạy cảm.
- Không cho phép toàn bộ subdomain nếu có subdomain do tenant hoặc người dùng tự tạo.
- Kiểm tra mọi ancestor trong chuỗi frame, không chỉ frame cha gần nhất.
- Review allowlist khi domain đối tác thay đổi hoặc hợp đồng tích hợp kết thúc.

Nếu một đối tác nhúng qua nhiều lớp frame, mỗi ancestor trong chain phải thỏa điều kiện `frame-ancestors`. Chỉ allow origin của frame trực tiếp có thể không đủ nếu một ancestor phía trên không nằm trong danh sách cho phép.

Không xây dựng header bằng cách phản chiếu `Origin` hoặc `Referer` tùy ý. Framing policy là cấu hình server-side; client không được tự chọn parent origin bằng request header.

## 9. Không dùng JavaScript frame-busting làm lớp bảo vệ chính

Các đoạn JavaScript kiểu kiểm tra `window.top !== window.self` rồi cố điều hướng trang ra khỏi frame thường được gọi là frame-busting. Đây không phải biện pháp đáng tin cậy để thay thế response header.

Lý do:

- Script có thể bị vô hiệu hóa hoặc không chạy trước khi người dùng tương tác.
- Sandbox của iframe có thể hạn chế điều hướng top-level.
- Hành vi khác nhau giữa browser và các ngữ cảnh nhúng.
- Script có thể bị lỗi do navigation, redirect hoặc race condition.
- Attacker có thể điều chỉnh cách nhúng để làm logic frame-busting không hoạt động như dự kiến.

Có thể dùng JavaScript như tín hiệu UX bổ sung trong trường hợp đặc thù, nhưng policy bảo vệ phải được thực thi bởi browser từ response header. Đừng dựa vào một đoạn script trong body để thay thế `frame-ancestors` hoặc `X-Frame-Options`.

## 10. iframe sandbox không thay thế framing policy

Thuộc tính `sandbox` trên iframe giới hạn một số khả năng của tài liệu được nhúng, ví dụ script, form submission, popup, navigation hoặc quyền truy cập origin tùy token được cấp.

Ví dụ:

~~~html
<iframe
  src="https://widget.example/embed"
  sandbox="allow-scripts"
  title="Widget báo cáo">
</iframe>
~~~

Sandbox hữu ích khi ứng dụng của bạn nhúng nội dung bên ngoài và muốn giới hạn quyền của nội dung đó. Nhưng nó không phải biện pháp để ngăn website khác nhúng trang của bạn. Quyền framing của tài liệu vẫn cần được kiểm soát bằng CSP `frame-ancestors` hoặc `X-Frame-Options`.

Cẩn thận khi kết hợp `allow-scripts` và `allow-same-origin` cho nội dung cùng origin với parent; tùy cấu trúc, sự kết hợp này có thể làm giảm đáng kể lợi ích sandbox. Đối với nội dung không tin cậy, cân nhắc origin riêng biệt và chỉ cấp token sandbox tối thiểu.

## 11. Thiết kế trang cần được nhúng an toàn

Nếu sản phẩm chủ động cung cấp chức năng nhúng, không nên mở toàn bộ ứng dụng cho mọi origin. Tạo một route hoặc view embedding riêng, chỉ chứa nội dung cần thiết.

Một embedding endpoint an toàn nên:

- Có mục đích và dữ liệu giới hạn.
- Không hiển thị thanh điều hướng, trang quản trị hoặc thông tin ngoài use case.
- Kiểm tra authentication/authorization theo mô hình tích hợp.
- Không dựa vào parent origin như bằng chứng danh tính.
- Dùng `frame-ancestors` allowlist cụ thể.
- Có token/handshake riêng nếu cần liên kết với parent, nhưng token vẫn phải được xác minh server-side.
- Không chứa hành động nhạy cảm nếu không có xác nhận và kiểm soát bổ sung.
- Được test khi nhúng qua đúng domain và browser mục tiêu.

Có thể dùng `postMessage` để trao đổi dữ liệu giữa parent và child frame. Khi nhận message, luôn kiểm tra `event.origin`, `event.source` và schema payload; chỉ phản hồi tới target origin chính xác. `postMessage` không tự ngăn clickjacking và không thay thế framing policy.

## 12. Bảo vệ hành động nhạy cảm ngay cả khi framing đã bị chặn

Framing protection là một lớp phòng thủ. Các hành động nhạy cảm vẫn cần xác minh quyền và ý định của người dùng.

Đối với thao tác như chuyển tiền, đổi email, thêm phương thức thanh toán, cấp quyền, xóa tài khoản hoặc thay đổi MFA:

- Kiểm tra authentication và authorization ở server.
- Áp dụng CSRF protection cho request dùng cookie.
- Yêu cầu xác nhận rõ ràng, re-authentication hoặc step-up authentication khi phù hợp.
- Hiển thị thông tin giao dịch quan trọng trong bước xác nhận.
- Không thực hiện thay đổi trạng thái qua GET.
- Dùng idempotency key hoặc chống replay cho thao tác phù hợp.
- Ghi audit event có correlation ID.

Nếu có lỗi cấu hình header hoặc một browser cũ không thực thi policy như dự kiến, các kiểm soát này vẫn giúp giảm tác động.

## 13. Cookie và session trong trang được nhúng

Khi một trang được nhúng cross-site, cookie session có thể chịu chính sách `SameSite` và hạn chế third-party cookie của browser. Một trang có thể bị từ chối gửi cookie trong iframe dù CORS hoặc framing header cho phép.

Không nên cố hạ thấp chính sách cookie chỉ để làm embedding hoạt động. Đánh giá mô hình đăng nhập:

- Có thể dùng luồng top-level redirect để người dùng xác thực trước khi mở view nhúng.
- Có thể dùng token ngắn hạn, audience và scope giới hạn cho widget.
- Không đưa access token dài hạn vào query string hoặc fragment rồi để lộ qua log/referrer.
- Không coi việc cookie không được gửi là authorization.
- Nếu dùng cookie cross-site, đánh giá `SameSite=None; Secure`, third-party cookie restrictions và CSRF risk.

CORS, cookie policy và `frame-ancestors` là ba cơ chế riêng. Cấu hình đúng một cơ chế không đảm bảo hai cơ chế còn lại phù hợp.

## 14. Áp dụng policy cho mọi response liên quan

Cần xác định những trang nào không được nhúng và bảo đảm header xuất hiện trên mọi response tương ứng.

Các vị trí thường bị bỏ sót:

- Trang đăng nhập, logout và reset password.
- Trang quản trị và trang cấu hình tài khoản.
- Trang lỗi hoặc exception handler.
- Trang xác nhận thao tác nhạy cảm.
- SPA fallback trả `index.html`.
- Trang tải tài liệu hoặc preview.
- Redirect tới trang HTML khác.
- Route được phục vụ qua CDN hoặc reverse proxy.
- Các hostname hoặc subdomain phụ.

Không chỉ thêm header vào một controller rồi giả định toàn bộ ứng dụng được bảo vệ. Middleware, web server hoặc gateway có thể là nơi phù hợp để đặt policy chung, nhưng phải có ngoại lệ rõ ràng cho route embedding hợp lệ.

Nếu một trang cần được nhúng, policy của route đó phải cụ thể. Tránh nới lỏng policy toàn site chỉ để phục vụ một widget.

## 15. CSP Report-Only và rollout

Khi triển khai CSP trên hệ thống đang có nhiều tích hợp, có thể bắt đầu bằng chế độ report-only để quan sát vi phạm trước khi enforce. Ví dụ:

~~~http
Content-Security-Policy-Report-Only: frame-ancestors 'self'; report-to csp-endpoint
~~~

Report-Only giúp thu thập báo cáo mà không chặn framing. Nó không phải lớp bảo vệ đang được thực thi. Sau khi xác minh các use case hợp lệ và điều chỉnh allowlist, chuyển policy sang `Content-Security-Policy`.

Quy trình rollout:

1. Liệt kê route có nhu cầu embedding thực tế.
2. Xác định origin parent hợp lệ từ hợp đồng và owner tích hợp.
3. Gửi Report-Only trong giai đoạn quan sát nếu phù hợp.
4. Kiểm tra report, log và các luồng tích hợp.
5. Áp dụng enforce policy theo route hoặc nhóm route.
6. Test trên browser được hỗ trợ và môi trường production-like.
7. Theo dõi lỗi embedding sau rollout và xử lý bằng thay đổi policy có review.

Không để Report-Only tồn tại vô thời hạn rồi coi ứng dụng đã được bảo vệ. Cũng không đưa thông tin nhạy cảm vào endpoint nhận CSP reports; report có thể chứa URL và metadata request.

## 16. Các header và cơ chế liên quan

Một số response header có thể bổ sung cho bảo vệ browser, nhưng mục đích của chúng khác nhau:

| Header/cơ chế | Mục tiêu | Có thay thế frame-ancestors không? |
|---|---|---|
| `Content-Security-Policy: frame-ancestors` | Kiểm soát ancestor được phép nhúng tài liệu. | Đây là cơ chế chính hiện đại. |
| `X-Frame-Options` | Kiểm soát framing theo cơ chế cũ. | Hữu ích cho tương thích, nhưng ít linh hoạt hơn. |
| `Content-Security-Policy: frame-src` | Kiểm soát frame mà trang hiện tại được tải vào. | Không. |
| `X-Content-Type-Options: nosniff` | Giảm browser MIME sniffing trong các trường hợp áp dụng. | Không. |
| `Referrer-Policy` | Kiểm soát thông tin referrer gửi đi. | Không. |
| CORS | Kiểm soát script browser có thể đọc response cross-origin. | Không. |
| `SameSite` cookie | Hạn chế một số ngữ cảnh gửi cookie cross-site. | Không. |

Không nên gộp các header thành một khái niệm "browser security header" rồi cho rằng bật một nhóm header mặc định là đã chống clickjacking. Cần biết chính xác header nào kiểm soát framing.

## 17. Kiểm thử frame embedding và clickjacking

Kiểm thử phải xác minh response header thực tế và hành vi browser, không chỉ kiểm tra cấu hình trong source code.

### Kiểm tra response

- Trang không cho phép framing có `Content-Security-Policy: frame-ancestors 'none'`.
- Trang chỉ cho same-origin có `frame-ancestors 'self'`.
- Trang đối tác chỉ cho đúng các origin đã duyệt.
- `X-Frame-Options` có giá trị phù hợp với policy và browser cũ cần hỗ trợ.
- Header được gửi trên response HTML sau middleware, proxy và CDN.
- Không có duplicate hoặc policy header xung đột.
- Không dùng meta tag làm cách duy nhất để cấu hình `frame-ancestors`.

### Kiểm tra browser

- Nhúng trang từ origin được phép.
- Nhúng từ origin không được phép.
- Nhúng qua nhiều ancestor lồng nhau.
- Thử các origin giả mạo gần giống và scheme/port khác.
- Kiểm tra login, error page, redirect và SPA fallback.
- Kiểm tra cookie/session behavior trong iframe.
- Kiểm tra widget hợp lệ vẫn hoạt động sau khi enforce policy.
- Xem console/network để xác nhận browser chặn frame vì policy mong đợi.

### Kiểm tra hành động nhạy cảm

- Không thể thực hiện hành động trái phép chỉ bằng thao tác trong frame.
- Authorization và CSRF vẫn được thực thi khi request được gửi trực tiếp.
- Re-authentication/confirmation hoạt động đúng.
- `postMessage` chỉ chấp nhận đúng origin/source và schema.
- Không để route đặc quyền bị mở embedding chỉ vì một route widget cần được nhúng.

Có thể dùng browser automation với hai origin test riêng: một trang đóng vai parent được phép và một trang parent không được phép. Dùng fixture và tài khoản test; không thực hiện click test trên tài khoản hoặc giao dịch thật.

## 18. Những sai lầm thường gặp

- **Chỉ dựa vào Same-Origin Policy:** SOP không ngăn browser render một trang cross-origin trong iframe.
- **Dùng CORS để chống clickjacking:** CORS không kiểm soát quyền framing.
- **Dùng `frame-src` thay cho `frame-ancestors`:** hai directive kiểm soát hướng nhúng khác nhau.
- **Đặt `frame-ancestors` trong meta tag:** directive này cần HTTP response header.
- **Dùng JavaScript frame-busting làm lớp chính:** script có thể bị sandbox hoặc browser behavior làm vô hiệu.
- **Allow mọi subdomain:** subdomain có thể bị takeover hoặc do tenant kiểm soát.
- **Chỉ kiểm tra frame cha trực tiếp:** ancestor chain nhiều tầng cũng phải được policy cho phép.
- **Mở framing toàn ứng dụng cho một widget:** tạo bề mặt embedding rộng hơn nhu cầu.
- **Cho rằng `X-Frame-Options: ALLOW-FROM` phổ biến:** giá trị này lỗi thời và không được hỗ trợ nhất quán.
- **Coi sandbox iframe là biện pháp chặn người khác nhúng trang:** sandbox giới hạn nội dung được nhúng, không phải policy của trang đích.
- **Bỏ qua authorization và CSRF:** framing header không bảo vệ endpoint khi request được gọi bằng cách khác.
- **Không test sau proxy/CDN:** header có thể bị xóa, ghi đè hoặc nhân đôi.

## 19. Checklist triển khai

- [ ] Xác định trang nào cần được nhúng và trang nào phải từ chối framing.
- [ ] Dùng CSP `frame-ancestors 'none'` cho trang không có nhu cầu embedding.
- [ ] Dùng CSP `frame-ancestors 'self'` nếu chỉ cần same-origin embedding.
- [ ] Với đối tác, allowlist origin chính xác và có owner/use case rõ ràng.
- [ ] Không phản chiếu Origin/Referer hoặc dùng wildcard rộng để quyết định ancestor.
- [ ] Gửi `frame-ancestors` bằng HTTP response header, không dựa vào meta tag.
- [ ] Phân biệt `frame-ancestors` với `frame-src`.
- [ ] Cân nhắc `X-Frame-Options: DENY` hoặc `SAMEORIGIN` cho tương thích cần thiết.
- [ ] Kiểm tra toàn bộ ancestor chain và tránh duplicate/conflicting headers.
- [ ] Áp dụng policy trên login, admin, error, redirect, SPA fallback và route nhạy cảm.
- [ ] Không dựa vào JavaScript frame-busting hoặc iframe sandbox làm lớp chính.
- [ ] Bảo vệ hành động nhạy cảm bằng authentication, authorization, CSRF và confirmation.
- [ ] Kiểm tra cookie/session và third-party cookie behavior trong use case embedding.
- [ ] Kiểm tra `postMessage` bằng exact origin, source và schema.
- [ ] Dùng Report-Only để quan sát khi rollout, sau đó chuyển sang enforce.
- [ ] Có browser integration tests cho allowed/denied origins, nested frames và response sau proxy/CDN.

## 20. Kết luận

Frame embedding là tính năng browser có thể cần cho portal, widget và tích hợp đối tác, nhưng cũng tạo bề mặt cho clickjacking nếu trang nhạy cảm bị nhúng ngoài dự kiến. Dùng CSP `frame-ancestors` để xác định chính xác ancestor được phép; dùng `X-Frame-Options` khi cần tương thích browser cũ; phân biệt hai directive này với `frame-src`, CORS và iframe sandbox. Giữ allowlist hẹp, áp dụng header trên mọi response HTML liên quan và kiểm thử cả chuỗi frame. Các thao tác nhạy cảm vẫn phải được bảo vệ bằng authentication, authorization, CSRF và xác nhận nghiệp vụ phù hợp.
