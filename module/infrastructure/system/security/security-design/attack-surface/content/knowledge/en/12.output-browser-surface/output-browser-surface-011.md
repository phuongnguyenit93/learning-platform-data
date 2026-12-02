# CSP policy: chính sách bảo mật nội dung cho trình duyệt

**Content Security Policy (CSP)** là cơ chế bảo mật do trình duyệt thực thi theo chính sách mà website gửi kèm response HTTP. CSP cho phép ứng dụng khai báo những nguồn được phép cung cấp script, style, hình ảnh, font, kết nối mạng, frame và các tài nguyên khác. Chính sách phù hợp có thể giảm tác động của một số lỗi injection phía trình duyệt, đặc biệt là cross-site scripting (XSS), đồng thời hạn chế việc tải nội dung từ nguồn ngoài dự kiến.

Trong quản lý bề mặt tấn công, CSP là một phần của output và browser surface. Trang web có thể nhận dữ liệu không tin cậy, dựng HTML, tải script của bên thứ ba, gọi API, mở frame hoặc khởi chạy worker. Mỗi nguồn và khả năng đó tạo thêm một đường thực thi hoặc trao đổi dữ liệu trong trình duyệt. CSP giúp thu hẹp những đường được phép, nhưng không thay thế output encoding, kiểm soát DOM, xác thực, phân quyền hoặc bảo vệ API.

Một policy có giá trị cần phản ánh tài nguyên mà ứng dụng thực sự sử dụng, được triển khai nhất quán trên các trang và môi trường, có cơ chế báo cáo vi phạm và được kiểm tra sau mỗi thay đổi frontend. Policy quá rộng có thể tạo cảm giác an toàn nhưng ít hạn chế được mã độc; policy quá chặt có thể chặn chức năng hợp lệ. Cần xây dựng từ inventory tài nguyên, thử ở chế độ báo cáo, xử lý vi phạm rồi mới thực thi.

## CSP hoạt động như thế nào?

Server gửi CSP trong HTTP response header. Trình duyệt đọc policy và áp dụng các quy tắc khi trang tải tài nguyên hoặc thực hiện một số hành động. Ví dụ, directive `script-src` xác định nguồn script được phép; `img-src` xác định nguồn hình ảnh; `connect-src` giới hạn các kết nối như fetch, XMLHttpRequest, WebSocket và EventSource.

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{RANDOM_VALUE}'; style-src 'self' 'nonce-{RANDOM_VALUE}'; img-src 'self' data:; connect-src 'self' https://api.example.com
~~~

Giá trị `{RANDOM_VALUE}` chỉ là placeholder minh họa. Ứng dụng dùng nonce phải tạo giá trị ngẫu nhiên khó đoán cho từng response và đặt cùng giá trị vào CSP header lẫn các thẻ script/style inline được phép của response đó.

Khi trình duyệt gặp tài nguyên hoặc hành động không phù hợp policy, nó có thể chặn và tạo báo cáo vi phạm nếu cấu hình reporting tương ứng. CSP không phải một bộ lọc nội dung chạy ở server: trình duyệt mới là nơi áp dụng phần lớn quy tắc. Client không hỗ trợ CSP hoặc môi trường ngoài trình duyệt có thể không thực thi policy; backend vẫn phải bảo vệ dữ liệu và thao tác.

### Header và meta element

Nên gửi CSP qua HTTP response header vì đây là cách triển khai đầy đủ và áp dụng sớm trong quá trình xử lý tài liệu. Có thể dùng phần tử meta trong HTML cho một số directive, nhưng nó có giới hạn: ví dụ `frame-ancestors`, `sandbox` và chế độ report-only không được triển khai đầy đủ qua meta. Meta CSP cũng không bảo vệ nội dung đã được xử lý trước khi trình duyệt gặp phần tử đó.

Không nên dựa vào meta CSP làm cơ chế chính cho ứng dụng web. Hãy cấu hình header tại web server, reverse proxy, CDN hoặc lớp ứng dụng chịu trách nhiệm trả response, rồi xác minh header thực tế trên từng loại trang.

## CSP giảm rủi ro nào?

CSP hữu ích nhất như một lớp phòng vệ bổ sung cho những tình huống mà nội dung không mong muốn có thể xuất hiện trong trang:

- Hạn chế nguồn script mà trình duyệt được phép tải và thực thi.
- Chặn inline script và event handler không được policy cho phép; nonce/hash có thể cấp quyền cho inline script cụ thể, còn event-handler attribute nên được loại bỏ hoặc xử lý bằng cơ chế hash được cấu hình riêng.
- Hạn chế việc dùng `eval()` và các cơ chế chuyển chuỗi thành mã nếu không cho phép `unsafe-eval`.
- Chặn plugin content cũ thông qua `object-src 'none'`.
- Giới hạn nơi trang có thể gửi dữ liệu bằng `connect-src`.
- Hạn chế website khác nhúng trang bằng `frame-ancestors`, hỗ trợ phòng chống clickjacking.
- Giới hạn đích gửi form và URL nền của tài liệu qua `form-action` và `base-uri`.
- Yêu cầu nâng cấp một số URL tài nguyên HTTP lên HTTPS qua `upgrade-insecure-requests`.

CSP có thể giảm tác động của một số lỗi XSS nhưng không chứng minh trang không có XSS. Nếu ứng dụng cho phép script độc hại chạy từ một origin đã nằm trong allowlist, hoặc có script được cấp nonce nhưng xử lý dữ liệu không an toàn, CSP vẫn có thể không ngăn được hành vi nguy hiểm. Cần tiếp tục dùng output encoding theo ngữ cảnh, tránh DOM injection, làm sạch HTML khi thật sự cần cho phép HTML do người dùng tạo và kiểm soát dependency.

## Các directive thường dùng

Directive xác định loại tài nguyên hoặc hành động được kiểm soát. Giá trị nguồn có thể là keyword đặc biệt, scheme, hostname, URL hoặc nonce/hash theo cú pháp CSP.

| Directive | Phạm vi | Ví dụ mục đích |
|---|---|---|
| `default-src` | Nguồn mặc định cho một số directive tải tài nguyên khi directive cụ thể không được khai báo | Dùng `'self'` làm mặc định ban đầu |
| `script-src` | Script và một số cơ chế thực thi script | Chỉ cho phép script cùng origin, nonce hoặc hash được phê duyệt |
| `script-src-elem` | Phần tử script | Quy tắc riêng cho thẻ script |
| `script-src-attr` | Thuộc tính sự kiện inline như `onclick` | Thường đặt `'none'` để loại bỏ event handler inline |
| `style-src` | Stylesheet và style | Giới hạn CSS ngoài và style inline được cấp phép |
| `style-src-elem` / `style-src-attr` | Thẻ style/link và thuộc tính style | Tách kiểm soát stylesheet với style attribute |
| `img-src` | Hình ảnh | Chỉ cho phép origin ứng dụng và CDN hình ảnh cần thiết |
| `font-src` | Font | Giới hạn nguồn font |
| `connect-src` | fetch, XHR, WebSocket, EventSource, sendBeacon và một số API kết nối | Chỉ cho phép API và telemetry endpoint đã xác minh; khai báo scheme/host WebSocket như `wss:` khi ứng dụng cần |
| `frame-src` | Nguồn nội dung được nhúng trong frame của trang | Chỉ cho phép IdP hoặc nội dung nhúng cần thiết |
| `frame-ancestors` | Những trang được phép nhúng trang hiện tại | Dùng `'none'` hoặc allowlist trang cha |
| `object-src` | Plugin content như object/embed | Thường dùng `'none'` |
| `base-uri` | URL cơ sở do phần tử base thiết lập | Dùng `'self'` hoặc `'none'` |
| `form-action` | Đích nhận dữ liệu của form | Giới hạn form submission vào origin được phép |
| `worker-src` | Web Worker, Shared Worker và Service Worker | Giới hạn nguồn script worker |
| `manifest-src` | Web app manifest | Giới hạn nguồn manifest |
| `media-src` | Audio và video | Giới hạn nguồn media |
| `child-src` | Một số ngữ cảnh con và worker trong mô hình tương thích cũ | Chỉ dùng khi cần hỗ trợ hành vi cũ; ưu tiên directive cụ thể |
| `upgrade-insecure-requests` | Yêu cầu trình duyệt nâng cấp một số request HTTP của tài liệu lên HTTPS | Hỗ trợ chuyển đổi tài nguyên cũ sang HTTPS |
| `sandbox` | Áp dụng một số giới hạn kiểu sandbox cho tài liệu | Chỉ dùng sau khi đánh giá ảnh hưởng chức năng |
| `report-to` | Nhóm endpoint nhận báo cáo vi phạm | Kết hợp với cấu hình Reporting-Endpoints |
| `report-uri` | URI nhận báo cáo theo cơ chế cũ | Có thể duy trì để tương thích với client chưa hỗ trợ report-to |

`default-src` không phải directive bao trùm mọi quy tắc CSP. Một số directive như `base-uri`, `form-action`, `frame-ancestors` và `sandbox` cần được khai báo riêng. Không nên cho rằng đặt `default-src 'self'` đã tự động khóa mọi hành động của trang.

### Source expression

Một số giá trị nguồn thường gặp:

- `'self'`: cùng origin với tài liệu.
- `'none'`: không cho phép nguồn nào trong phạm vi directive đó.
- `https:`: cho phép nguồn HTTPS theo scheme; phạm vi rộng hơn việc chỉ cho phép một hostname cụ thể.
- `https://static.example.com`: cho phép host được chỉ định theo scheme.
- `*.example.com`: cho phép nhiều subdomain và cần đánh giá kỹ phạm vi tin cậy.
- `'nonce-...'`: cho phép script/style có nonce khớp với giá trị trong policy.
- `'sha256-...'`, `'sha384-...'` hoặc `'sha512-...'`: cho phép nội dung inline có hash khớp chính xác.

Tránh dùng wildcard rộng, scheme source như `https:` hoặc allowlist nhiều domain không rõ chủ sở hữu nếu không có lý do cụ thể. Mỗi origin được cho phép có thể trở thành một phần của ranh giới tin cậy cho nội dung trang.

## Nonce, hash và strict-dynamic cho script

Script là một trong những khả năng có tác động lớn nhất trong browser surface. Nếu policy cho phép mọi inline script hoặc mọi script từ nhiều host, một lỗi injection có thể dễ dàng chuyển thành thực thi mã trong origin ứng dụng. CSP hiện đại thường hướng tới script nonce hoặc hash, hạn chế inline script tùy ý và kiểm soát cách script động được nạp.

### Nonce

Nonce là một giá trị ngẫu nhiên được tạo ở server cho response. CSP header chứa source expression như `'nonce-<giá-trị>'`; thẻ script hợp lệ mang thuộc tính `nonce` với cùng giá trị.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'nonce-abc123-random' 'strict-dynamic' 'self'; object-src 'none'; base-uri 'self'
~~~

~~~html
<script nonce="abc123-random">
  initializeApplication();
</script>
~~~

Giá trị trong ví dụ chỉ minh họa hình thức; không dùng nonce cố định như trên trong môi trường thực tế. Nonce cần:

- Được sinh bằng nguồn ngẫu nhiên mật mã đủ mạnh.
- Được tạo mới cho từng response HTML phù hợp.
- Không thể đoán trước hoặc tái sử dụng giữa các response.
- Được đưa vào header và đúng các thẻ script/style được tin cậy.
- Không bị lộ qua log, analytics hoặc cache sai cách.

Nếu HTML chứa nonce được cache dùng chung trong thời gian dài, nonce có thể bị tái sử dụng hoặc không còn khớp với response. Cần thiết kế cache và cách tạo response phối hợp với cơ chế nonce; không giải quyết bằng cách đặt một nonce tĩnh trong template.

### Hash

Hash cho phép một đoạn script hoặc style inline cụ thể dựa trên nội dung chính xác. Server tính hash theo thuật toán CSP hỗ trợ và đưa giá trị vào policy. Khi nội dung script thay đổi, hash cũng phải được cập nhật. Hash phù hợp với đoạn inline ổn định, nhưng cần quy trình build và phát hành để tránh sai lệch.

Hash kiểm soát nội dung chính xác, không tự bảo vệ dữ liệu mà script xử lý. Nếu script được cho phép có lỗi DOM XSS, nguồn dữ liệu không tin cậy vẫn có thể làm phát sinh hành vi nguy hiểm.

### strict-dynamic

`'strict-dynamic'` cho phép trình duyệt hỗ trợ CSP hiện đại mở rộng niềm tin từ script được cấp nonce hoặc hash sang script mà script đáng tin cậy đó tải động. Cơ chế này có thể giảm phụ thuộc vào danh sách host cho phép script, nhưng cũng có nghĩa script gốc phải được viết cẩn thận: nếu nó lấy URL script từ dữ liệu không tin cậy, có thể vô tình tải mã ngoài dự kiến.

Khi dùng strict-dynamic:

- Chỉ cấp nonce/hash cho script bootstrap hoặc script thực sự được tin cậy.
- Kiểm tra mọi logic tải script động và dữ liệu quyết định URL script.
- Hiểu hành vi fallback trên trình duyệt cũ; source như `'self'` có thể được giữ để tương thích nhưng không nên dựa vào nó như cơ chế chính trong trình duyệt hiểu strict-dynamic.
- Kiểm thử trên các trình duyệt mà ứng dụng hỗ trợ.

Không dùng `'unsafe-inline'` hoặc `'unsafe-eval'` chỉ để làm policy dễ triển khai. Nếu một thư viện cũ yêu cầu chúng, cần xác định thành phần, mức ảnh hưởng và kế hoạch thay thế hoặc giới hạn phạm vi.

## Inline script, event handler và eval

Inline script, thuộc tính sự kiện như `onclick`, và các API đánh giá chuỗi như `eval()` làm khó việc phân biệt mã được tin cậy với dữ liệu. CSP nghiêm ngặt thường chặn các cách thực thi này trừ khi có nonce/hash hoặc ngoại lệ cụ thể.

Nên:

- Chuyển logic sự kiện từ thuộc tính HTML sang JavaScript module hoặc listener được quản lý.
- Tách script khỏi nội dung do người dùng tạo.
- Tránh dựng mã JavaScript từ chuỗi.
- Không dùng `eval()`, `new Function()` hoặc các thư viện phụ thuộc vào chúng nếu có lựa chọn khác.
- Dùng template engine có auto-escaping và output encoding đúng ngữ cảnh.
- Rà soát các widget, tag manager và thư viện bên thứ ba có thể chèn script.

Nếu phải dùng inline script cố định, ưu tiên nonce hoặc hash thay vì bật `'unsafe-inline'` cho toàn bộ trang. Với event handler attribute, hash cần cấu hình phù hợp và có giới hạn; phương án tốt hơn thường là loại bỏ inline handler.

## Kiểm soát frame, form, object và base URL

Các directive này bảo vệ hành vi trình duyệt khác nhau:

- `frame-ancestors` kiểm soát website nào được nhúng trang hiện tại. Dùng `'none'` khi không cần nhúng, hoặc chỉ định chính xác origin được phép. Đây là một lớp chống clickjacking.
- `frame-src` kiểm soát nguồn mà trang hiện tại được phép nhúng trong iframe. Nó không có cùng ý nghĩa với frame-ancestors.
- `form-action` giới hạn nơi form của trang có thể gửi dữ liệu; nên chỉ cho phép origin cần thiết.
- `object-src 'none'` chặn plugin content cũ không cần thiết.
- `base-uri` giới hạn URL cơ sở mà phần tử base có thể đặt, giúp giảm khả năng thay đổi cách phân giải URL tương đối.

Không dùng `frame-src` thay cho `frame-ancestors`. Một trang có thể cấm nhúng trang khác nhưng vẫn bị nhúng bởi website khác nếu không thiết lập frame-ancestors hoặc biện pháp tương đương.

## Kết nối, tài nguyên ngoài và bên thứ ba

Trang web hiện đại có thể tải tài nguyên từ CDN, gọi API, kết nối analytics, mở WebSocket, tải font, ảnh, video hoặc nhúng dịch vụ xác thực. Mỗi origin được thêm vào CSP là một phần của bề mặt tin cậy.

Nên lập inventory các nguồn theo chức năng:

| Nguồn | Directive thường liên quan | Điều cần xác minh |
|---|---|---|
| API nghiệp vụ | `connect-src` | Host, giao thức, môi trường và dữ liệu được gửi |
| CDN JavaScript | `script-src` | Chủ sở hữu, phiên bản, tính toàn vẹn và cơ chế cập nhật |
| CDN CSS/font | `style-src`, `font-src` | Nguồn thật sự cần thiết và phạm vi domain |
| Hình ảnh upload | `img-src` | Host lưu trữ, URL do người dùng kiểm soát và nguy cơ lộ dữ liệu |
| Identity provider | `frame-src`, `connect-src`, `form-action` tùy flow | Callback, iframe, endpoint và response mode |
| Analytics/telemetry | `connect-src`, đôi khi `script-src` | Dữ liệu thu thập, quyền truy cập và endpoint nhận |
| Web Worker | `worker-src` | Script worker, blob URL nếu có và cách worker xử lý dữ liệu |
| Media | `media-src` | Nguồn stream, CDN và chính sách cross-origin |

Không thêm toàn bộ domain của nhà cung cấp nếu chỉ cần một host cụ thể. Nhiều nền tảng bên thứ ba có nhiều subdomain với mục đích khác nhau; allowlist rộng có thể cho phép nội dung từ khu vực không cần thiết. Với script bên thứ ba, cân nhắc Subresource Integrity (SRI) khi phù hợp, pin phiên bản và quy trình đánh giá thay đổi.

## Chế độ Report-Only và thu thập báo cáo

Trước khi thực thi một policy mới, có thể gửi header `Content-Security-Policy-Report-Only`. Trình duyệt đánh giá policy và phát báo cáo vi phạm nhưng không chặn tài nguyên chỉ vì vi phạm policy report-only. Cách này giúp phát hiện những nguồn hợp lệ mà inventory chưa ghi nhận.

Ví dụ:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-{RANDOM_VALUE}'; object-src 'none'; base-uri 'self'; report-uri /csp-report
~~~

Trong môi trường hỗ trợ Reporting API, có thể khai báo endpoint bằng header `Reporting-Endpoints` và dùng directive `report-to` trong CSP. Ví dụ minh họa:

~~~http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; report-to csp-endpoint; report-uri /csp-report
~~~

`report-uri` là cơ chế cũ nhưng vẫn có thể hữu ích để tương thích với một số client; `report-to` dựa trên Reporting API. Cần xác minh hỗ trợ thực tế của trình duyệt và nền tảng nhận báo cáo.

Báo cáo CSP có thể chứa URL, directive, vị trí tài liệu và một số ngữ cảnh request. Cần:

- Giới hạn kích thước và tần suất nhận báo cáo.
- Lọc dữ liệu nhạy cảm trong URL hoặc query string.
- Không coi báo cáo là bằng chứng chắc chắn của tấn công; extension, trình duyệt và lỗi cấu hình cũng có thể tạo noise.
- Theo dõi các nhóm vi phạm lặp lại và liên kết với phiên bản ứng dụng.
- Bảo vệ endpoint báo cáo khỏi spam và không trả nội dung nội bộ.
- Không đưa report endpoint vào allowlist script chỉ để báo cáo hoạt động.

Report-only không chứng minh policy đã có hiệu lực ngăn chặn. Sau khi xử lý các vi phạm hợp lệ, cần chuyển sang header thực thi và tiếp tục giám sát.

## Xây dựng policy theo nguyên tắc tối thiểu

Không có một CSP duy nhất phù hợp mọi ứng dụng. Policy cần được tạo từ inventory tài nguyên và luồng thực tế. Có thể dùng mẫu khởi đầu sau cho một website đơn giản, rồi điều chỉnh theo yêu cầu đã xác minh:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; style-src 'self' 'nonce-{PER_RESPONSE_NONCE}'; img-src 'self' data:; font-src 'self'; connect-src 'self' https://api.example.com; frame-src https://login.example-idp.com; worker-src 'self'; manifest-src 'self'; upgrade-insecure-requests
~~~

Đây là ví dụ cấu trúc, không phải cấu hình có thể áp dụng nguyên trạng cho mọi website. Nếu ứng dụng không dùng data URL cho ảnh, bỏ `data:`; nếu không nhúng IdP trong frame, không cần frame-src tương ứng; nếu có CDN, thêm đúng host và directive. Nonce phải được tạo động cho mỗi response và khớp với các thẻ hợp lệ. Nếu không dùng inline script/style, có thể không cần nonce cho các directive đó.

Một số nguyên tắc khi tạo policy:

1. Bắt đầu với `default-src 'self'` và khai báo rõ các directive quan trọng thay vì dựa vào fallback cho mọi thứ.
2. Đặt `object-src 'none'` và `base-uri` cụ thể.
3. Dùng `frame-ancestors` để xác định ai được nhúng trang.
4. Dùng nonce/hash cho inline script hợp lệ và tránh `'unsafe-inline'`.
5. Tránh `'unsafe-eval'`; thay thư viện hoặc cấu hình yêu cầu eval nếu có thể.
6. Giới hạn script, connect, image, font, frame và worker vào nguồn thực sự cần thiết.
7. Rà soát wildcard, scheme source và subdomain bên thứ ba.
8. Bổ sung báo cáo, thử report-only và xử lý false positive trước khi enforce.

## Các lỗi triển khai CSP thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
|---|---|---|
| `default-src *` hoặc wildcard rộng | Cho phép nhiều nguồn không cần thiết | Dùng allowlist theo directive và host cụ thể |
| `script-src 'unsafe-inline'` | Cho phép nhiều inline script, giảm khả năng ngăn XSS | Dùng nonce/hash và loại bỏ inline handler |
| `script-src 'unsafe-eval'` | Cho phép cơ chế đánh giá chuỗi thành mã | Thay thư viện hoặc cấu hình phụ thuộc eval |
| Chỉ đặt `default-src` | Bỏ sót directive không có fallback từ default-src | Khai báo rõ base-uri, form-action, frame-ancestors và các directive cần thiết |
| Dùng `frame-src` nhưng quên `frame-ancestors` | Không kiểm soát ai có thể nhúng trang hiện tại | Khai báo frame-ancestors hoặc chính sách chống nhúng tương ứng |
| Nonce tĩnh hoặc tái sử dụng | Giá trị có thể bị biết trước hoặc tái phát lại | Sinh nonce mới cho mỗi response |
| Cache HTML có nonce sai cách | Nonce bị dùng lại hoặc header không khớp nội dung | Thiết kế cache-aware nonce hoặc không cache HTML theo cách làm tái sử dụng nonce |
| Allowlist domain bên thứ ba quá rộng | Tin cậy cả nội dung không cần thiết từ domain | Chọn host cụ thể, pin phiên bản và đánh giá nhà cung cấp |
| Chỉ dùng report-only mãi mãi | Policy không thực sự chặn tài nguyên vi phạm | Có tiêu chí và kế hoạch chuyển sang enforce |
| Không giám sát báo cáo | Vi phạm và drift không được phát hiện | Thu thập, phân nhóm, cảnh báo và gắn với release |
| Có nhiều CSP header không chủ ý | Các policy được áp dụng đồng thời và có thể chặn nội dung hợp lệ | Kiểm tra header từ app, proxy và CDN; hợp nhất cấu hình |
| Cho rằng CSP thay output encoding | Dữ liệu không tin cậy vẫn có thể gây XSS ở các đường chưa được CSP chặn | Tiếp tục encoding, sanitization và kiểm soát DOM |

Nếu response có nhiều CSP policy, trình duyệt áp dụng tất cả các policy; policy bổ sung có thể làm giới hạn chặt hơn chứ không đơn giản ghi đè policy trước. Vì vậy, cần kiểm tra header cuối cùng sau mọi lớp proxy/CDN và tránh để nhiều thành phần thêm policy độc lập mà không phối hợp.

## Trusted Types và giảm DOM XSS

Trusted Types là một cơ chế bổ sung trên một số trình duyệt, giúp kiểm soát việc đưa chuỗi vào các DOM injection sink nhạy cảm. CSP có thể yêu cầu Trusted Types cho script bằng directive:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

Ứng dụng cần tạo policy Trusted Types có kiểm soát và sửa các vị trí DOM sink để không dùng chuỗi tùy ý. Trusted Types không thay thế output encoding hoặc sanitization; nó giúp phát hiện và hạn chế các đường đưa dữ liệu không tin cậy vào API DOM nguy hiểm. Cần kiểm tra hỗ trợ trình duyệt và tương thích thư viện trước khi enforce trên toàn bộ người dùng.

## Thiết kế CSP inventory

Mỗi ứng dụng hoặc nhóm trang nên có bản ghi CSP để biết policy nào đang được phát hành và những nguồn nào được tin cậy.

| Trường | Nội dung cần ghi |
|---|---|
| CSP policy ID | Định danh chính sách |
| Application / environment | Ứng dụng, hostname và môi trường |
| Delivery method | HTTP response header, CDN, reverse proxy hoặc framework |
| Policy mode | Enforce hoặc Report-Only |
| Directives | Các directive và giá trị nguồn đang áp dụng |
| Script strategy | Nonce, hash, strict-dynamic, external allowlist và lý do |
| Third-party origins | Host, chức năng, owner và dependency |
| Frame policy | frame-src và frame-ancestors |
| Reporting | Endpoint, report-to/report-uri, retention và người nhận |
| Browser support | Các trình duyệt/phiên bản mục tiêu và giới hạn tương thích |
| Exceptions | Ngoại lệ, lý do, phạm vi và ngày hết hạn xem xét |
| Owner | Nhóm frontend, platform và security chịu trách nhiệm |
| Evidence | Response header, test, report và ngày xác minh |

Không đưa dữ liệu nhạy cảm, token hoặc URL chứa thông tin cá nhân vào inventory. Với mỗi nguồn bên thứ ba, ghi mục đích và người chịu trách nhiệm để có thể loại bỏ khi không còn nhu cầu.

## Quy trình triển khai và xác minh CSP

### 1. Xác định phạm vi trang và môi trường

Liệt kê hostname, ứng dụng, nhóm trang, môi trường và loại client cần áp dụng. Xác định trang công khai, trang đăng nhập, trang quản trị, trang nhúng, ứng dụng SPA và các route có nội dung động. Kiểm tra xem header được phát hành từ ứng dụng, web server, proxy hay CDN.

### 2. Kiểm kê tài nguyên và luồng trình duyệt

Thu thập script, style, image, font, frame, worker, API connection, media, manifest và nguồn bên thứ ba. Dùng cấu hình build, mã nguồn, browser developer tools, log và kiểm thử chức năng để xác minh nguồn thực tế. Phân biệt tài nguyên cần thiết với tài nguyên cũ hoặc không còn sử dụng.

### 3. Xây dựng policy tối thiểu

Đặt directive rõ ràng theo từng loại tài nguyên. Chọn nonce/hash cho inline script hợp lệ, giới hạn host bên ngoài và cấu hình frame, form, base URL. Không thêm nguồn rộng chỉ để làm mất cảnh báo mà chưa xác định chức năng cần thiết.

### 4. Bật Report-Only

Phát hành policy thử nghiệm dưới dạng Content-Security-Policy-Report-Only. Thu thập báo cáo trên các luồng chính, trình duyệt được hỗ trợ và môi trường đại diện. Ghi nhận các vi phạm do chức năng hợp lệ, lỗi cấu hình và dấu hiệu bất thường.

### 5. Phân tích và xử lý vi phạm

Liên kết báo cáo với trang, release, directive và nguồn. Xác minh chủ sở hữu từng origin. Sửa ứng dụng hoặc policy theo nguyên tắc tối thiểu; không vội thêm wildcard hoặc unsafe-inline. Loại bỏ script và dependency không cần thiết.

### 6. Chuyển sang enforce theo giai đoạn

Bắt đầu với nhóm trang hoặc môi trường có độ tin cậy cao, theo dõi lỗi frontend và chức năng đăng nhập, thanh toán, upload, frame và API. Sau đó mở rộng phạm vi. Có kế hoạch rollback nếu policy chặn chức năng quan trọng, nhưng mọi ngoại lệ cần có owner và thời hạn.

### 7. Kiểm thử và giám sát liên tục

Kiểm tra response header thực tế, script inline, tải tài nguyên, frame, form, API connection và báo cáo vi phạm. Theo dõi thay đổi nguồn tài nguyên qua mỗi release. Kiểm tra cả trang lỗi, redirect, trang đăng nhập và response do CDN hoặc proxy tạo ra.

### 8. Cập nhật inventory và quản lý ngoại lệ

Ghi policy đang enforce, nguồn được cho phép, ngoại lệ, owner, bằng chứng và ngày xác minh. Khi thay CDN, IdP, analytics, frontend framework hoặc script vendor, review CSP cùng thay đổi đó. Xóa nguồn không còn dùng và đóng ngoại lệ hết hạn.

## Ví dụ: CSP cho cổng khách hàng

Một cổng khách hàng có ứng dụng frontend cùng origin, API tại api.example.com, IdP bên ngoài, CDN font và một trang trợ giúp được nhúng trong iframe. Nhóm lập inventory rồi xác định:

| Tài nguyên | Nguồn cần thiết | Directive |
|---|---|---|
| HTML, script và style ứng dụng | Cùng origin; một số inline bootstrap có nonce | default-src, script-src, style-src |
| API nghiệp vụ | https://api.example.com | connect-src |
| Đăng nhập IdP | Host IdP đã xác minh | frame-src, connect-src hoặc form-action tùy flow |
| Font CDN | Host font cụ thể | font-src |
| Trang trợ giúp được nhúng | Host trợ giúp đã phê duyệt | frame-src |
| Website khác nhúng cổng khách hàng | Không được phép | frame-ancestors 'none' |
| Plugin object cũ | Không cần | object-src 'none' |

Nhóm triển khai policy ở Report-Only, quan sát các trang chính và phát hiện một thư viện cũ tải script từ một host không còn dùng. Thay thư viện và loại bỏ nguồn đó khỏi policy. Sau khi kiểm tra đăng nhập, API, font, frame và các luồng nghiệp vụ, nhóm chuyển policy sang enforce rồi tiếp tục theo dõi báo cáo.

Ví dụ này cho thấy CSP nên xuất phát từ nguồn tài nguyên đã xác minh. Không nên thêm toàn bộ domain của IdP hoặc CDN nếu chỉ một số host cụ thể được sử dụng.

## Kiểm thử CSP trong phạm vi được phép

Kiểm thử cần thực hiện trên ứng dụng và môi trường được phê duyệt, dùng tài khoản thử nghiệm và dữ liệu không nhạy cảm. Các trường hợp có thể xác minh:

- Response HTML có header CSP đúng trên các route chính, trang đăng nhập, redirect và trang lỗi.
- Policy không vô tình chứa wildcard rộng, `'unsafe-inline'` hoặc `'unsafe-eval'` không có lý do.
- Nonce thay đổi theo response và khớp với thẻ script/style được cấp phép.
- Script/style inline không được cấp nonce/hash bị trình duyệt chặn khi enforce.
- Script bên ngoài chỉ tải từ nguồn đã phê duyệt.
- `connect-src` cho phép API cần thiết và chặn kết nối ngoài danh sách.
- `frame-ancestors` phản ánh chính sách nhúng; `frame-src` phản ánh nguồn frame mà trang được phép tải.
- `form-action` và `base-uri` được giới hạn đúng.
- Worker, image, font, media và manifest tải được từ nguồn dự kiến.
- Báo cáo vi phạm được nhận, phân loại và không làm lộ dữ liệu nhạy cảm.
- Không có CSP header mâu thuẫn được thêm từ proxy, CDN hoặc framework.
- Chức năng chính vẫn hoạt động trên các trình duyệt mục tiêu.

Không thử nghiệm bằng cách đưa script độc hại vào môi trường production hoặc dữ liệu người dùng. Có thể dùng trang thử nghiệm, fixture và test automation để xác minh trình duyệt chặn tài nguyên không được phép.

## Theo dõi thay đổi CSP và browser surface

Browser surface thay đổi khi frontend thêm thư viện, tích hợp analytics, thay CDN, thêm iframe, mở kết nối API hoặc chuyển cách tải script. Cần review CSP khi:

- Thêm hoặc bỏ script, stylesheet, font, image, frame hoặc worker.
- Thay host API, WebSocket, telemetry hoặc endpoint upload.
- Thêm IdP, payment widget, analytics hoặc công cụ hỗ trợ bên thứ ba.
- Chuyển từ script tĩnh sang script tải động hoặc thay bundler.
- Thay cơ chế nonce/hash, cache, reverse proxy hoặc CDN.
- Thay domain, subdomain, môi trường hoặc chính sách nhúng.
- Phát hiện vi phạm CSP mới, nguồn lạ hoặc thay đổi bất thường trong báo cáo.

Nên đưa CSP review vào code review và release checklist. Theo dõi số origin được cho phép, số nguồn script bên thứ ba, số vi phạm theo directive, số ngoại lệ quá hạn, tỷ lệ trang có CSP enforce và thời gian xử lý nguồn không rõ owner. Chỉ số cần được diễn giải theo loại trang và thay đổi release; số lượng báo cáo cao có thể do policy mới hoặc browser extension chứ không nhất thiết là tấn công.

## Những nhầm lẫn thường gặp

- **CSP loại bỏ hoàn toàn XSS.** CSP là lớp phòng vệ bổ sung; output encoding, sanitization và kiểm soát DOM vẫn cần thiết.
- **default-src áp dụng cho mọi directive.** Một số directive như frame-ancestors, base-uri và form-action cần khai báo riêng.
- **frame-src và frame-ancestors giống nhau.** Một directive kiểm soát nguồn frame trang tải; directive kia kiểm soát website được phép nhúng trang hiện tại.
- **Có nonce nghĩa là script luôn an toàn.** Nonce chỉ cấp quyền cho script cụ thể; script được cấp nonce vẫn có thể có lỗi injection.
- **Nonce có thể dùng cố định để đơn giản hóa cache.** Nonce cần khó đoán và được tạo mới theo response; cache phải được thiết kế phù hợp.
- **Allowlist host là đủ cho script.** Host được phép có thể chứa script động, JSONP hoặc nội dung có thể thay đổi; cần đánh giá nguồn và cách tải.
- **Report-Only đã bảo vệ người dùng.** Chế độ này chỉ báo cáo, không chặn vi phạm.
- **Có thể thêm một CSP header mới để ghi đè policy cũ.** Nhiều policy được áp dụng đồng thời và có thể làm giới hạn chặt hơn.
- **CSP thay thế SRI và dependency review.** CSP giới hạn nguồn; SRI kiểm tra nội dung tài nguyên cụ thể; quản lý dependency vẫn cần thiết.
- **CSP trong meta tương đương response header.** Meta có giới hạn directive và thời điểm áp dụng; response header là phương thức chính.
- **Báo cáo CSP luôn là dấu hiệu tấn công.** Vi phạm có thể do chức năng hợp lệ, extension hoặc cấu hình sai; cần phân loại trước khi kết luận.

## Tự kiểm tra

1. CSP được trình duyệt thực thi như thế nào và vì sao nên gửi bằng HTTP response header?
2. Phân biệt default-src, script-src, connect-src, frame-src và frame-ancestors.
3. Nonce và hash khác nhau thế nào? Khi nào cần tạo nonce mới?
4. strict-dynamic thay đổi cách trình duyệt đánh giá nguồn script ra sao?
5. Vì sao Report-Only hữu ích trước khi enforce và giới hạn của nó là gì?
6. CSP có thể giảm rủi ro XSS nhưng không thay thế những kiểm soát nào?
7. Vì sao cần kiểm kê nguồn bên thứ ba và kiểm tra CSP sau mỗi release?

## Kết luận

CSP policy giới hạn nguồn tài nguyên và một số hành động mà trình duyệt được phép thực hiện, qua đó giảm một phần bề mặt tấn công phía client và hạn chế tác động của một số lỗi injection. Policy hiệu quả cần khai báo directive rõ ràng, dùng nonce/hash cho script phù hợp, giới hạn origin bên ngoài, bảo vệ frame/form/base URL và thu thập báo cáo. Triển khai theo giai đoạn từ Report-Only sang enforce giúp phát hiện nguồn hợp lệ và giảm gián đoạn chức năng. CSP vẫn phải đi cùng output encoding, kiểm soát DOM, quản lý dependency và kiểm tra quyền phía server; inventory và review theo release giúp chính sách luôn khớp với browser surface thực tế.
