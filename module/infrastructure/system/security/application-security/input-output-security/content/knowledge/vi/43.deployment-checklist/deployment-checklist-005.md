# Checklist CORS, CSP, browser và error handling

Trước khi phát hành ứng dụng web, cần kiểm tra đồng thời chính sách chia sẻ tài nguyên giữa origin, chính sách thực thi nội dung trong trình duyệt, các header bảo vệ browser và cách ứng dụng xử lý lỗi. Những kiểm soát này bổ sung cho validation đầu vào, authorization và output encoding. Cấu hình sai có thể khiến một website không đáng tin đọc response, cho phép script ngoài dự kiến chạy, làm lộ thông tin qua trang lỗi hoặc khiến nhánh fallback bỏ qua kiểm tra bảo mật.

Checklist triển khai cần được áp dụng cho từng môi trường và từng điểm kết thúc thực tế: frontend, API, reverse proxy, CDN, gateway và dịch vụ phục vụ tệp. Không giả định cấu hình ở ứng dụng tự động được giữ nguyên sau khi đi qua proxy hoặc CDN. Cần kiểm tra response cuối cùng mà browser nhận được, bao gồm redirect, response lỗi, preflight và nội dung cache.

## 1. Chuẩn bị trước khi triển khai

Trước khi kiểm tra từng header, lập danh sách các origin, luồng dữ liệu và điểm xuất:

- Liệt kê origin của frontend, API, identity provider, dịch vụ upload, CDN và các hệ thống bên thứ ba được browser gọi trực tiếp.
- Phân biệt origin theo scheme, hostname và port. https://app.example.test và https://api.example.test là hai origin khác nhau; origin HTTP và HTTPS cũng khác nhau.
- Liệt kê endpoint dùng cookie/session, bearer token, dữ liệu cá nhân, upload, download và thao tác thay đổi trạng thái.
- Xác định endpoint nào cần browser gọi cross-origin và endpoint nào chỉ được gọi server-to-server.
- Ghi rõ môi trường development, staging, production và cách cấu hình allowlist riêng cho từng môi trường.
- Xác định thành phần nào phát header: ứng dụng, framework, ingress, reverse proxy, CDN hay API gateway.
- Xác định error handler, trang lỗi, logging pipeline, hệ thống telemetry và cơ chế fallback.
- Ghi lại các header hiện tại và hành vi browser thực tế trước khi thay đổi để có cơ sở so sánh.

Không dùng origin thử nghiệm, wildcard rộng hoặc credential production trong môi trường kiểm thử công khai. Cấu hình triển khai nên được quản lý bằng cấu hình có kiểm soát phiên bản, review và kiểm tra tự động.

## 2. Checklist CORS

Cross-Origin Resource Sharing (CORS) là cơ chế browser dùng để quyết định JavaScript từ một origin có được đọc response của một request cross-origin hay không. CORS không phải cơ chế xác thực, không cấp quyền truy cập tài nguyên và không thay thế authorization ở server. Một client không chạy trong browser hoặc một người dùng có thể gọi API trực tiếp vẫn có thể gửi request tới server; server phải tự xác thực và kiểm tra quyền.

### 2.1 Origin allowlist

- [ ] Chỉ cho phép origin đã được phê duyệt và có nhu cầu nghiệp vụ.
- [ ] So khớp origin chính xác theo scheme, hostname và port; không dùng kiểm tra chuỗi con như endsWith("example.com") nếu thiếu ranh giới hostname.
- [ ] Không phản chiếu tùy ý giá trị Origin của request vào Access-Control-Allow-Origin.
- [ ] Không dùng Access-Control-Allow-Origin: * cho response có credential.
- [ ] Không cho phép origin null trừ khi có trường hợp sử dụng được đánh giá và kiểm soát riêng.
- [ ] Không đưa Origin do người dùng cung cấp vào allowlist động hoặc cấu hình được cập nhật mà không có kiểm soát.
- [ ] Dùng HTTPS cho origin production và loại bỏ origin development khỏi cấu hình production.
- [ ] Xác định rõ hành vi với request không có Origin; không dùng CORS để quyết định request đó có được phép truy cập tài nguyên hay không.

Nếu ứng dụng phản hồi origin được phép một cách động, response nên có Vary: Origin để cache phân biệt response theo header Origin. Cần kiểm tra CDN và reverse proxy có giữ header Vary hay không và cache key có phù hợp không. Nếu không, một response đã được tạo cho origin này có thể bị phục vụ cho origin khác.

Ví dụ cấu hình theo allowlist:

~~~text
allowedOrigins = {
    "https://app.example.com",
    "https://admin.example.com"
}

if request.origin is in allowedOrigins:
    response.setHeader("Access-Control-Allow-Origin", request.origin)
    response.setHeader("Vary", "Origin")
else:
    do not grant cross-origin read access
~~~

Đây là pseudocode minh họa. So sánh origin phải dùng parser hoặc thư viện chuẩn; không tự tách chuỗi URL bằng regex.

### 2.2 Credential và cookie

- [ ] Chỉ bật Access-Control-Allow-Credentials: true cho origin được tin cậy và thực sự cần cookie hoặc credential browser.
- [ ] Khi bật credentials, trả về origin cụ thể đã allowlist; không dùng wildcard *.
- [ ] Cookie session dùng thuộc tính phù hợp: Secure, HttpOnly, SameSite, Path, Domain và thời hạn.
- [ ] Kiểm tra luồng cross-site thực tế với SameSite=None; Secure nếu có nhu cầu; đánh giá riêng rủi ro CSRF.
- [ ] Không coi CORS là CSRF protection. Với request thay đổi trạng thái dùng cookie, áp dụng biện pháp CSRF phù hợp như token, kiểm tra Origin/Referer theo chính sách và SameSite.
- [ ] Không trả credential hoặc token trong header response có thể được đọc bởi mọi origin.
- [ ] Không cho phép origin không tin cậy đọc dữ liệu chỉ vì request không gây preflight.

Access-Control-Allow-Credentials chỉ cho browser biết response có thể được chia sẻ trong request credentialed theo chính sách CORS. Nó không chứng minh người gọi có quyền trên tài nguyên. Authorization vẫn phải được kiểm tra theo principal và resource ở từng endpoint.

### 2.3 Method, header và preflight

- [ ] Chỉ khai báo các method cần thiết trong Access-Control-Allow-Methods.
- [ ] Chỉ cho phép các request header mà client thực sự cần trong Access-Control-Allow-Headers.
- [ ] Không dùng danh sách method/header quá rộng để thuận tiện triển khai.
- [ ] Xử lý OPTIONS preflight nhất quán tại đúng lớp chịu trách nhiệm; không yêu cầu đăng nhập theo cách làm preflight hợp lệ bị chặn nếu browser cần preflight trước request có credential.
- [ ] Không để preflight bypass kiểm tra cấu hình allowlist.
- [ ] Không thực hiện thao tác nghiệp vụ thay đổi trạng thái khi chỉ nhận preflight.
- [ ] Đặt Access-Control-Max-Age ở mức phù hợp với khả năng thay đổi chính sách; hiểu rằng browser có thể cache kết quả preflight.
- [ ] Kiểm tra header Access-Control-Request-Method và Access-Control-Request-Headers so với danh sách được phép.
- [ ] Không phản chiếu mọi requested header mà không kiểm tra.

Preflight thường là request OPTIONS mà browser gửi để hỏi server có cho phép method và header dự kiến hay không. Preflight không thay thế request thật và không phải bằng chứng rằng người dùng đã được xác thực. Cần kiểm tra cả response preflight lẫn response của request thực tế.

### 2.4 Header response và cache

- [ ] Access-Control-Allow-Origin chỉ có giá trị phù hợp với policy.
- [ ] Access-Control-Allow-Credentials chỉ được bật khi cần.
- [ ] Access-Control-Allow-Methods và Access-Control-Allow-Headers không vượt quá nhu cầu.
- [ ] Access-Control-Expose-Headers chỉ công khai các response header client cần đọc; không expose header nội bộ hoặc credential.
- [ ] Vary: Origin được áp dụng khi response thay đổi theo Origin.
- [ ] Cache CDN, proxy và browser không trộn response giữa origin, user hoặc tenant.
- [ ] Response lỗi cũng có CORS behavior được xác định; không vô tình để trang lỗi tiết lộ dữ liệu.
- [ ] Redirect cross-origin được đánh giá riêng; không dựa vào CORS của endpoint đầu để suy ra quyền đọc ở đích redirect.

## 3. Checklist Content Security Policy (CSP)

Content Security Policy giới hạn những nguồn mà browser được phép dùng để tải hoặc thực thi tài nguyên. CSP có thể giảm tác động của một số lỗi injection và XSS, nhưng không thay thế output encoding, sanitization, kiểm soát dependency hoặc sửa lỗi XSS gốc.

### 3.1 Xây dựng policy tối thiểu

- [ ] Bắt đầu từ default-src 'self' hoặc policy chặt tương ứng với kiến trúc.
- [ ] Đặt object-src 'none' nếu ứng dụng không cần plugin object/embed.
- [ ] Đặt base-uri 'self' hoặc 'none' theo nhu cầu để hạn chế thay đổi base URL.
- [ ] Đặt frame-ancestors để kiểm soát website nào được nhúng ứng dụng.
- [ ] Đặt form-action để giới hạn đích gửi form.
- [ ] Xác định script-src, style-src, img-src, font-src, connect-src, media-src, worker-src và frame-src theo tài nguyên thực tế.
- [ ] Hạn chế connect-src tới API, WebSocket và endpoint telemetry đã phê duyệt.
- [ ] Không thêm *, https: hoặc danh sách domain rộng chỉ để làm lỗi console biến mất.
- [ ] Chỉ cho phép data: hoặc blob: ở directive cần thiết và đánh giá tác động.
- [ ] Cân nhắc upgrade-insecure-requests khi toàn bộ tài nguyên cần được phục vụ qua HTTPS.

Ví dụ policy khởi đầu cho ứng dụng có asset cùng origin và API riêng:

~~~http
Content-Security-Policy:
  default-src 'self';
  base-uri 'self';
  object-src 'none';
  frame-ancestors 'none';
  form-action 'self';
  script-src 'self' 'nonce-{PER_RESPONSE_NONCE}';
  style-src 'self' 'nonce-{PER_RESPONSE_NONCE}';
  img-src 'self' data:;
  font-src 'self';
  connect-src 'self' https://api.example.com;
  frame-src 'none'
~~~

Đây chỉ là mẫu cần điều chỉnh. {PER_RESPONSE_NONCE} là placeholder, không phải giá trị cố định để copy nguyên vào production. Nonce phải được tạo bằng nguồn ngẫu nhiên an toàn cho từng response, gắn vào header CSP và các script/style hợp lệ tương ứng. Không tái sử dụng nonce giữa các response hoặc ghi nonce vào log công khai.

### 3.2 Script và style

- [ ] Loại bỏ inline script không cần thiết; chuyển mã sang file cùng origin hoặc dùng nonce/hash theo thiết kế.
- [ ] Tránh unsafe-inline trong script-src; nếu chưa thể bỏ, ghi nhận ngoại lệ, phạm vi và kế hoạch loại bỏ.
- [ ] Tránh unsafe-eval; xác minh build/runtime không phụ thuộc eval, new Function hoặc cơ chế tương tự.
- [ ] Dùng nonce ngẫu nhiên theo response hoặc hash chính xác cho nội dung inline cố định.
- [ ] Nếu dùng strict-dynamic, hiểu cách browser hỗ trợ và tác động tới trust propagation; kiểm tra tương thích với browser mục tiêu.
- [ ] Không cấp nonce cho script do người dùng hoặc upstream không tin cậy cung cấp.
- [ ] Không dùng nonce cố định trong HTML template được cache chung.
- [ ] Kiểm tra CSP trên các trang SSR, trang đăng nhập, trang lỗi, trang quản trị và route ít truy cập.
- [ ] Đánh giá style-src riêng; không nới script policy chỉ để sửa vấn đề style.

Nonce CSP không phải secret để phân quyền. Nó là giá trị ngẫu nhiên dùng để cho phép một số block script/style trong một response cụ thể. Nếu nonce bị tái sử dụng, dự đoán được hoặc được cấp cho nội dung không tin cậy, hiệu quả bảo vệ giảm đáng kể.

### 3.3 Report-Only và rollout

- [ ] Triển khai Content-Security-Policy-Report-Only trước khi enforce nếu ứng dụng có nhiều tài nguyên hoặc dependency chưa được kiểm kê.
- [ ] Thu thập violation report qua endpoint có giới hạn và bảo vệ khỏi spam.
- [ ] Phân loại violation thực sự cần thiết với script hoặc resource ngoài dự kiến.
- [ ] Không tự động allowlist domain chỉ vì nó xuất hiện trong report.
- [ ] Kiểm tra report có chứa URL, dữ liệu cá nhân hoặc thông tin nhạy cảm trước khi lưu.
- [ ] Theo dõi tỷ lệ lỗi frontend và hành vi người dùng trong giai đoạn thử nghiệm.
- [ ] Chuyển sang enforce sau khi policy đã được xác minh trên các luồng quan trọng.
- [ ] Giữ kế hoạch rollback rõ ràng nhưng không rollback về policy mở rộng không kiểm soát.

Report-Only chỉ báo cáo vi phạm, không chặn tài nguyên. Không được coi việc bật Report-Only là đã thực thi CSP. Sau khi policy ổn định, triển khai header enforce và kiểm tra response thực tế.

## 4. Checklist browser security headers

Các header sau bổ sung lớp bảo vệ cho browser. Cần kiểm tra tại response cuối cùng, bao gồm response 200, 3xx, 4xx, 5xx, file download và trang lỗi.

| Header | Mục đích | Kiểm tra triển khai |
|---|---|---|
| Strict-Transport-Security | Yêu cầu browser dùng HTTPS trong thời hạn đã công bố. | Chỉ bật trên domain đã phục vụ HTTPS ổn định; đánh giá includeSubDomains và preload trước khi áp dụng. |
| X-Content-Type-Options: nosniff | Ngăn browser suy đoán MIME type trong các trường hợp hỗ trợ. | Đặt Content-Type chính xác; kiểm tra upload/download và static asset. |
| Referrer-Policy | Giới hạn thông tin Referer được gửi sang đích khác. | Chọn policy phù hợp, thường cân nhắc strict-origin-when-cross-origin; tránh URL chứa secret. |
| Permissions-Policy | Hạn chế quyền truy cập một số browser feature. | Tắt feature không dùng hoặc giới hạn theo origin cần thiết. |
| frame-ancestors trong CSP | Kiểm soát trang có thể nhúng ứng dụng. | Dùng thay thế hiện đại cho X-Frame-Options khi có CSP; giữ tương thích nếu cần. |
| X-Frame-Options | Lớp tương thích cũ chống framing. | Dùng DENY hoặc SAMEORIGIN nếu phù hợp; không mâu thuẫn với policy framing đã chọn. |
| Cross-Origin-Opener-Policy | Cô lập browsing context ở mức phù hợp. | Đánh giá luồng popup, đăng nhập và tích hợp bên thứ ba trước khi chọn giá trị. |
| Cross-Origin-Resource-Policy | Giới hạn cách resource được tải cross-origin. | Chọn same-origin, same-site hoặc cross-origin theo mục đích tài nguyên. |
| Cross-Origin-Embedder-Policy | Áp dụng yêu cầu kiểm soát tài nguyên nhúng để đạt cross-origin isolation. | Chỉ bật khi ứng dụng cần và đã kiểm tra mọi tài nguyên bên thứ ba. |

Không bật includeSubDomains hoặc HSTS preload nếu còn subdomain cần HTTP hoặc chưa được quản lý. Cấu hình HSTS sai có thể làm browser không truy cập được các subdomain trong thời gian dài. Với COOP, COEP và CORP, kiểm tra các luồng OAuth popup, payment, media, font và resource từ bên thứ ba trước khi enforce.

## 5. Cookie, session và browser state

- [ ] Cookie session có Secure trong production.
- [ ] Cookie nhạy cảm có HttpOnly khi JavaScript không cần đọc.
- [ ] SameSite được chọn theo luồng same-site/cross-site thực tế và không bị xem là biện pháp CSRF duy nhất.
- [ ] Domain và Path không rộng hơn nhu cầu.
- [ ] Session có thời hạn hợp lý, xoay vòng sau xác thực hoặc thay đổi đặc quyền và có cơ chế thu hồi.
- [ ] Logout vô hiệu hóa session phía server và xóa cookie đúng thuộc tính.
- [ ] Token dài hạn, refresh token và server credential không được nhúng vào HTML, JavaScript bundle hoặc state.
- [ ] Client state chỉ chứa dữ liệu cần thiết và được phép công khai cho người dùng hiện tại.
- [ ] Không dựa vào cờ quyền ở client để quyết định quyền truy cập.
- [ ] API kiểm tra authentication và authorization ở server cho từng thao tác.
- [ ] CORS, SameSite và CSRF được kiểm tra như các lớp riêng biệt, không dùng một lớp thay cho lớp khác.

Nếu dùng BFF, browser có thể giữ session cookie trong khi server giữ access token và refresh token. Endpoint BFF vẫn cần validate input, kiểm tra quyền, giới hạn upstream, chống SSRF và lọc response. Việc giữ credential ở server không tự động làm endpoint an toàn.

## 6. Checklist input/output tại browser boundary

- [ ] Mọi input từ query, form, header, cookie, JSON, multipart và storage được coi là không tin cậy.
- [ ] Decode theo đúng giao thức và đúng một lần; từ chối encoding lỗi hoặc mơ hồ theo hợp đồng.
- [ ] Canonicalize trước validation khi trường dữ liệu yêu cầu dạng chuẩn.
- [ ] Authorization và thao tác tài nguyên dùng cùng giá trị đã kiểm tra.
- [ ] HTML text và attribute được encode theo đúng context.
- [ ] URL được parse và kiểm tra scheme/host trước khi đưa vào href hoặc src.
- [ ] JavaScript không nội suy chuỗi không tin cậy vào source code hoặc event handler.
- [ ] JSON được tạo bằng serializer và có Content-Type chính xác.
- [ ] Nội dung HTML do người dùng cung cấp chỉ được cho phép qua sanitizer allowlist được duy trì.
- [ ] File upload có giới hạn kích thước, kiểm tra định dạng/nội dung và lưu ngoài web root khi phù hợp.
- [ ] Tên file do client gửi không được dùng làm đường dẫn ghi trực tiếp.
- [ ] Log không ghi token, mật khẩu, cookie, private key hoặc dữ liệu cá nhân ngoài chính sách.
- [ ] CR/LF và ký tự điều khiển được xử lý để ngăn log injection.

CSP là defense-in-depth. Nếu một chuỗi được đưa vào sai ngữ cảnh, CSP có thể chặn một số payload nhưng không làm cho thao tác đó đúng. Cần sửa sink bằng output encoding, DOM API an toàn hoặc sanitizer chuyên dụng khi có yêu cầu HTML.

## 7. Checklist error handling và fallback

Error handling là một phần của bề mặt đầu ra. Trang lỗi, JSON error response, redirect và log đều có thể chứa dữ liệu không tin cậy hoặc thông tin nội bộ.

### 7.1 Response lỗi an toàn

- [ ] Client chỉ nhận mã lỗi ổn định, thông điệp phù hợp và correlation ID khi cần.
- [ ] Không trả stack trace, tên lớp nội bộ, đường dẫn filesystem, câu SQL, hostname private hoặc cấu hình.
- [ ] Không trả nguyên văn exception message từ upstream; thông điệp có thể chứa URL, input hoặc credential.
- [ ] Response lỗi dùng Content-Type đúng và serializer chuẩn.
- [ ] Trang HTML lỗi dùng template có auto-escape; không nối chuỗi từ request hoặc exception vào HTML.
- [ ] Error page không chứa secret trong hidden field, comment, inline script hoặc hydration payload.
- [ ] Redirect khi lỗi chỉ tới URL đã cấu hình hoặc allowlist; không tin redirect target từ client.
- [ ] Status code phản ánh đúng loại lỗi; không biến lỗi authentication/authorization thành response thành công có dữ liệu mặc định.
- [ ] CORS và security headers vẫn được áp dụng nhất quán cho response 4xx/5xx.

### 7.2 Phân loại lỗi và fallback

- [ ] Chỉ lỗi sẵn sàng đã được xác định, như timeout hoặc dịch vụ tạm thời không sẵn sàng, mới kích hoạt fallback theo chính sách.
- [ ] Input sai schema, lỗi validation, authentication hoặc authorization không được dùng làm lý do bỏ qua kiểm soát.
- [ ] Mọi candidate từ cache, replica hoặc giá trị mặc định vẫn được parse, validate, kiểm tra nguồn gốc, độ mới và quyền.
- [ ] Fallback không dùng quyền rộng hơn hoặc tài khoản mặc định khi identity provider lỗi.
- [ ] Nếu không xác minh được dữ liệu hoặc quyền, hệ thống từ chối an toàn hoặc trả trạng thái suy giảm không có dữ liệu nhạy cảm.
- [ ] Retry, timeout và circuit breaker có giới hạn; không tạo vòng lặp fallback hoặc cạn tài nguyên.
- [ ] Dữ liệu fallback đi qua cùng DTO filtering, serializer và output encoding như luồng chính.

Không bắt mọi exception rồi trả một object mặc định như thể request thành công. Cách làm đó có thể che lỗi lập trình, che dấu validation failure và làm sai quyết định nghiệp vụ. Phải giữ nguyên ranh giới tin cậy ở cả luồng chính và dự phòng.

### 7.3 Logging và telemetry

- [ ] Dùng structured logging với event type, status, source, duration và correlation ID.
- [ ] Che hoặc loại bỏ access token, refresh token, cookie, mật khẩu, API key, private key và dữ liệu cá nhân.
- [ ] Escape hoặc xử lý CR/LF theo định dạng log.
- [ ] Không log toàn bộ request/response body mặc định.
- [ ] Error tracking và session replay không thu thập form field, header hoặc state nhạy cảm.
- [ ] Log lỗi đủ để điều tra nhưng không làm lộ thông tin cho client hoặc người không có quyền.
- [ ] Cảnh báo khi tỷ lệ 4xx/5xx, CORS denial, CSP violation hoặc fallback tăng bất thường.
- [ ] Log và report endpoint có giới hạn kích thước, xác thực/kiểm soát truy cập và chống spam.

## 8. Kiểm thử trước khi phát hành

Không chỉ kiểm tra cấu hình file hoặc manifest. Hãy kiểm thử response thực tế qua đường đi production-like:

| Kịch bản | Điều cần xác minh |
|---|---|
| Origin hợp lệ | Browser đọc được response cần thiết; header đúng và cache phân biệt Origin. |
| Origin không hợp lệ | Không được cấp CORS read access; API vẫn thực hiện authentication/authorization độc lập. |
| Origin null | Bị từ chối trừ khi có ngoại lệ được phê duyệt. |
| Credentialed request | Origin cụ thể, credentials đúng policy, cookie attributes và CSRF controls hoạt động. |
| Preflight | OPTIONS không thực hiện nghiệp vụ; method/header được kiểm tra đúng. |
| CSP enforce | Script/style/resource hợp lệ hoạt động; inline hoặc external resource không được phép bị chặn. |
| CSP Report-Only | Violation report được thu thập có kiểm soát; không tự allowlist domain lạ. |
| Trang lỗi HTML | Không XSS, không secret, auto-escape hoạt động. |
| API lỗi JSON | Schema ổn định, không stack trace hoặc thông tin nội bộ. |
| Fallback/cache | Candidate được validate, authorize và encode như luồng chính. |
| Download/upload | MIME, nosniff, Content-Disposition, quyền và giới hạn file đúng. |
| CDN/shared cache | Không trả response riêng tư cho user, tenant hoặc origin khác. |
| Logout/đổi tài khoản | Session bị thu hồi, cookie và client state được xử lý theo chính sách. |
| Browser compatibility | Header và policy không phá luồng đăng nhập, popup, payment hoặc resource cần thiết. |

Có thể dùng browser DevTools Network/Security panels và kiểm thử tự động để xác minh header, DOM, console CSP violation, cookie và response body. Kiểm tra ít nhất response 200, redirect, 401, 403, 404, 429 và 500. Các lỗi ở ingress hoặc CDN cũng cần được kiểm tra vì chúng có thể không đi qua error handler của ứng dụng.

## 9. Kiểm tra cấu hình qua response thực tế

Ví dụ lệnh kiểm tra header:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/
curl -sS -D - -o /dev/null -H "Origin: https://app.example.com" https://api.example.com/profile
curl -sS -D - -o /dev/null -H "Origin: https://untrusted.example" https://api.example.com/profile
~~~

Các lệnh trên chỉ giúp xem header response; chúng không thay thế kiểm thử browser vì CORS được browser thực thi. Với preflight, gửi OPTIONS cùng Origin, Access-Control-Request-Method và Access-Control-Request-Headers, sau đó kiểm tra response có đúng policy hay không.

Kiểm tra CSP:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/
~~~

Đọc toàn bộ giá trị Content-Security-Policy hoặc Content-Security-Policy-Report-Only, không chỉ xác nhận header có tồn tại. Kiểm tra nonce có thay đổi giữa các response và script hợp lệ có nonce tương ứng. Không ghi nonce hoặc cookie production vào báo cáo công khai.

## 10. Rollout, giám sát và rollback

### Trước rollout

- [ ] Policy được review bởi người chịu trách nhiệm ứng dụng và bảo mật.
- [ ] Allowlist CORS và CSP có chủ sở hữu, lý do và thời hạn review.
- [ ] Các ngoại lệ được ghi nhận, giới hạn và có kế hoạch loại bỏ.
- [ ] Staging dùng cấu hình gần production nhưng không dùng credential thật.
- [ ] Có test tự động kiểm tra header và các luồng browser trọng yếu.
- [ ] Có dashboard cho CSP report, CORS denial, error rate và fallback rate.
- [ ] Có kế hoạch rollback từng header/policy mà không xóa các kiểm soát khác.

### Sau rollout

- [ ] Theo dõi CSP violation và xác định nguồn vi phạm trước khi thay policy.
- [ ] Theo dõi CORS denial để phát hiện origin hợp lệ bị thiếu hoặc request bất thường.
- [ ] Theo dõi response 4xx/5xx và lỗi frontend sau khi bật CSP hoặc browser headers.
- [ ] Kiểm tra CDN, proxy và ingress không ghi đè hoặc loại bỏ header.
- [ ] Kiểm tra cookie, session và cache trên browser thực tế.
- [ ] Review lại allowlist khi thêm domain, API, vendor hoặc môi trường mới.
- [ ] Xoay vòng credential nếu phát hiện secret trong response, bundle, log hoặc telemetry.

Nếu cần rollback, chỉ điều chỉnh policy gây sự cố theo phạm vi nhỏ nhất và ghi lại lý do. Không tắt toàn bộ CSP hoặc mở CORS wildcard chỉ để khôi phục một luồng mà chưa xác định nguyên nhân.

## 11. Checklist tổng hợp theo chủ đề

### CORS

- [ ] Origin allowlist chính xác; không phản chiếu Origin tùy ý.
- [ ] Không dùng wildcard cùng credential.
- [ ] Method, header, preflight và expose header tối thiểu.
- [ ] Vary: Origin và cache key đúng khi phản hồi động.
- [ ] CORS không thay authentication, authorization hoặc CSRF.

### CSP

- [ ] Có policy tối thiểu cho script, style, image, connect, frame và form.
- [ ] object-src, base-uri và frame-ancestors được cấu hình phù hợp.
- [ ] Không dùng unsafe-inline/unsafe-eval nếu không có ngoại lệ được review.
- [ ] Nonce được tạo an toàn cho từng response hoặc dùng hash phù hợp.
- [ ] Report-Only được dùng để quan sát trước khi enforce khi cần.

### Browser

- [ ] HTTPS và HSTS được triển khai có kiểm soát.
- [ ] nosniff, Referrer-Policy và Permissions-Policy phù hợp.
- [ ] COOP/COEP/CORP được đánh giá theo tích hợp thực tế.
- [ ] Cookie/session và client state không chứa secret không cần thiết.
- [ ] Output encoding, URL validation và sanitization đúng ngữ cảnh.

### Error handling

- [ ] Response lỗi không tiết lộ stack trace, secret hoặc cấu hình nội bộ.
- [ ] Error page và JSON response được serialize/encode đúng.
- [ ] Fallback không bỏ qua validation, authorization hoặc encoding.
- [ ] Log có cấu trúc, chống CR/LF injection và che dữ liệu nhạy cảm.
- [ ] Retry, timeout và fallback có giới hạn.

### Release evidence

- [ ] Header đã được kiểm tra qua response thực tế ở mọi lớp.
- [ ] Test CORS hợp lệ/không hợp lệ và preflight đã PASS.
- [ ] CSP enforce đã được kiểm thử trên các route chính.
- [ ] Error response và fallback đã được kiểm tra.
- [ ] Cache/CDN không làm rò rỉ response giữa user, tenant hoặc origin.
- [ ] Có giám sát, chủ sở hữu policy và lịch review.

## 12. Kết luận triển khai

CORS xác định browser có thể đọc response cross-origin theo policy nào; CSP giới hạn nguồn và hành vi nội dung browser được phép thực thi; browser security headers bổ sung các ràng buộc về transport, framing, MIME và quyền truy cập tính năng; error handling bảo đảm lỗi không làm lộ dữ liệu hoặc mở một đường xử lý ít an toàn hơn. Các cơ chế này chỉ hiệu quả khi được cấu hình đồng bộ ở ứng dụng, gateway, proxy và CDN, rồi kiểm tra trên response thực tế.

Trước khi phát hành, cần chứng minh rằng origin được cho phép là chính xác, CSP không mở rộng không cần thiết, cookie và browser state không làm lộ credential, response lỗi không tiết lộ thông tin nội bộ và fallback vẫn giữ validation, authorization cùng output encoding. Mọi ngoại lệ phải có lý do, chủ sở hữu và kế hoạch review.
