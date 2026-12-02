# CORS setting

CORS (Cross-Origin Resource Sharing) là cơ chế cho phép máy chủ khai báo những web origin nào được trình duyệt chấp nhận chia sẻ response. CORS mở rộng có kiểm soát chính sách same-origin của trình duyệt cho request cross-origin, chẳng hạn trang web tại https://portal.example.com gọi API ở https://api.example.net. Máy chủ trả các HTTP response header để trình duyệt quyết định JavaScript của trang gọi có được đọc response hay không.

Trong configuration surface, CORS setting là cấu hình bảo mật tại ranh giới giữa browser client và web resource. Cấu hình sai có thể cho phép một website không đáng tin đọc dữ liệu mà người dùng đang đăng nhập, hoặc làm ứng dụng hoạt động sai do preflight, cache và proxy xử lý không nhất quán. CORS không xác thực người dùng, không cấp quyền truy cập API và không thay thế kiểm soát truy cập phía máy chủ. Một request có thể vẫn được gửi tới server dù trình duyệt không cho JavaScript đọc response.

Bảo vệ CORS cần xác định origin hợp lệ theo từng môi trường, chỉ cho phép method và header cần thiết, xử lý credential có chủ đích, áp dụng chính sách ở một lớp có thẩm quyền, kiểm soát cache và kiểm thử bằng trình duyệt thực. Cần đánh giá cả API, webhook, gateway, CDN, subdomain và các response lỗi, không chỉ request thành công từ trang frontend chính thức.

## 1. Origin và ranh giới same-origin

Một origin được xác định bởi ba thành phần: scheme, host và port. Ví dụ, https://app.example.com:443 và https://api.example.com là hai origin khác nhau dù cùng thuộc một domain tổ chức. http://app.example.com cũng khác https://app.example.com vì scheme khác nhau. Port khác nhau cũng tạo origin khác nhau.

Path không thuộc origin. Hai URL có path khác nhau nhưng cùng scheme, host và port vẫn có cùng origin. Browser so sánh origin theo quy tắc chuẩn hóa của URL, vì vậy cấu hình nên dùng origin chuẩn, không tự tách chuỗi bằng dấu hai chấm hoặc kiểm tra prefix.

Một số khái niệm cần phân biệt:

- **Same-origin:** scheme, host và port giống nhau.
- **Cross-origin:** có ít nhất một thành phần origin khác nhau.
- **Same-site:** khái niệm liên quan tới site và cookie; có thể khác origin nhưng vẫn same-site.
- **Origin null:** có thể xuất hiện từ một số ngữ cảnh opaque như sandboxed document hoặc một số URL đặc biệt.

Không đồng nhất same-site với same-origin. Ví dụ, https://app.example.com và https://api.example.com là cross-origin nhưng thường same-site. CORS được đánh giá theo origin, còn cookie SameSite dùng khái niệm site và có quy tắc riêng.

## 2. CORS giải quyết vấn đề gì

Same-origin policy hạn chế script của một origin đọc dữ liệu từ origin khác. CORS cho phép server đích tuyên bố response nào có thể được chia sẻ với origin gọi.

Một luồng cơ bản:

1. Trang web chạy JavaScript và tạo request tới một origin khác.
2. Browser xác định request có cần preflight hay không.
3. Nếu cần, browser gửi request OPTIONS để hỏi server về method và header dự kiến.
4. Server trả CORS response header.
5. Browser kiểm tra policy và quyết định có gửi actual request hoặc cho JavaScript đọc response theo loại request.
6. Với actual response, browser tiếp tục kiểm tra CORS header trước khi expose response cho script.

CORS là cơ chế do browser thực thi. Một HTTP client như curl, service backend hoặc script chạy ngoài browser không tự động bị same-origin policy ràng buộc. Vì vậy, CORS không phải firewall, không phải API authentication và không phải authorization.

## 3. Request đơn giản và preflight

Một số request cross-origin được browser gửi mà không cần preflight. Những request này thường được gọi là simple request theo tiêu chí của Fetch/CORS, gồm các method và header thuộc nhóm safelisted cùng một số giới hạn về Content-Type.

Các request dùng method như PUT, PATCH hoặc DELETE, dùng header tùy chỉnh, hoặc Content-Type ngoài nhóm safelisted thường cần preflight. Browser gửi OPTIONS với các header như:

~~~http
OPTIONS /v1/profile HTTP/1.1
Origin: https://portal.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Server trả lời để xác nhận origin, method và header được phép. Sau khi preflight thành công, browser mới gửi actual request theo flow tương ứng.

Điểm quan trọng: simple request có thể được gửi tới server ngay cả khi JavaScript cuối cùng không được đọc response. Do đó, CORS không ngăn mọi cross-site request và không tự bảo vệ endpoint có side effect khỏi CSRF.

## 4. Các CORS response header chính

| Header | Ý nghĩa | Lưu ý cấu hình |
|---|---|---|
| Access-Control-Allow-Origin | Origin được phép đọc response | Một origin cụ thể hoặc *; không phải danh sách phân tách bằng dấu phẩy |
| Access-Control-Allow-Credentials | Cho phép browser chia sẻ response của request có credential | Giá trị hợp lệ là true; cần origin cụ thể |
| Access-Control-Allow-Methods | Method được phép trong preflight | Chỉ khai báo method cần thiết |
| Access-Control-Allow-Headers | Request header được phép trong preflight | Liệt kê rõ header tùy chỉnh cần dùng |
| Access-Control-Expose-Headers | Response header được JavaScript đọc thêm | Chỉ expose header cần thiết |
| Access-Control-Max-Age | Thời gian browser có thể cache kết quả preflight | Browser có thể áp dụng giới hạn riêng |
| Vary: Origin | Báo cache rằng response phụ thuộc vào Origin | Quan trọng khi server trả ACAO động theo request |

Ví dụ response cho một frontend được phép:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
~~~

Đây là ví dụ minh họa. Chỉ bật Access-Control-Allow-Credentials khi ứng dụng thực sự cần browser gửi credential cross-origin. Không sao chép nguyên danh sách method và header nếu API không sử dụng chúng.

## 5. Xây dựng allowlist origin

Với API có dữ liệu hoặc chức năng dành cho frontend xác định, nên quản lý allowlist origin cụ thể theo môi trường. Một allowlist nên ghi rõ origin, chủ sở hữu, mục đích, môi trường, ngày review và trạng thái.

Ví dụ:

| Environment | Origin được phép | Mục đích |
|---|---|---|
| Production | https://portal.example.com | Web portal chính thức |
| Production | https://admin.example.com | Admin UI được quản lý riêng |
| Staging | https://portal.staging.example.com | Kiểm thử trước phát hành |
| Development | http://localhost:3000 | Local frontend của developer |

Không đưa localhost hoặc staging vào production allowlist chỉ để tiện debug. Nếu một origin không còn được sử dụng, cần gỡ bỏ và kiểm tra cache/CDN liên quan.

Allowlist cần được quản lý như cấu hình có chủ sở hữu. Mỗi lần thêm origin cần có lý do nghiệp vụ, xác nhận domain thuộc quyền kiểm soát của tổ chức và review tác động tới dữ liệu mà origin đó có thể đọc.

## 6. So khớp origin chính xác

Không dùng phép kiểm tra chuỗi đơn giản như origin.includes("example.com") hoặc origin.endsWith("example.com") mà không kiểm tra ranh giới hostname. Các cách này có thể chấp nhận tên như attacker-example.com hoặc example.com.attacker.test.

Cách xử lý phù hợp:

1. Parse giá trị origin bằng URL parser chuẩn.
2. Từ chối URL không hợp lệ hoặc có thành phần ngoài định dạng origin.
3. Chuẩn hóa scheme, hostname và port theo quy tắc URL.
4. So sánh serialized origin với allowlist đã chuẩn hóa.
5. Chỉ phản hồi ACAO bằng origin đã được xác minh.
6. Ghi nhận lý do từ chối mà không log dữ liệu nhạy cảm.

Origin chuẩn không chứa path, query hoặc fragment. Không nên tự cắt bỏ những thành phần này rồi chấp nhận vì có thể che giấu input sai định dạng.

Cần xem xét hostname Unicode/IDN, punycode, chữ hoa/thường, port mặc định, dấu chấm cuối hostname và IPv6 literal. Dùng URL parser và so sánh giá trị chuẩn hóa thay vì tự viết parser hoặc regex rộng.

## 7. Wildcard và origin phản chiếu

Access-Control-Allow-Origin: * cho phép mọi origin đọc response trong trường hợp phù hợp với quy tắc CORS. Cấu hình này có thể hợp lý cho tài nguyên thực sự công khai, không phụ thuộc cookie hoặc credential của người dùng.

Với dữ liệu riêng tư hoặc API có credential, không dùng wildcard. Browser không chấp nhận kết hợp Access-Control-Allow-Origin: * với Access-Control-Allow-Credentials: true.

Một lỗi thường gặp là phản chiếu mọi giá trị Origin nhận được vào Access-Control-Allow-Origin. Nếu server cũng cho phép credential, website do attacker kiểm soát có thể đọc response gắn với phiên đăng nhập của người dùng. Chỉ phản chiếu origin sau khi đã so khớp chính xác với allowlist.

Không trả nhiều origin trong một giá trị ACAO phân tách bằng dấu phẩy. Nếu cần hỗ trợ nhiều origin, server phải chọn một origin hợp lệ cho từng request và cấu hình cache phù hợp.

## 8. Xử lý Origin null

Một số ngữ cảnh browser có thể gửi Origin: null, ví dụ tài liệu có opaque origin hoặc một số chế độ sandbox. Không tự động cho phép null để khắc phục lỗi tích hợp.

Nếu có use case cần hỗ trợ, cần xác định chính xác nguồn tạo request, dữ liệu được phép đọc và các giới hạn bổ sung. Origin null không định danh một website cụ thể nên thường không phù hợp làm căn cứ tin cậy cho API chứa dữ liệu người dùng.

Mặc định nên từ chối null với API riêng tư. Không dùng chuỗi null như một origin đáng tin chỉ vì request đến từ browser.

## 9. Credentialed request và cookie

Credentialed CORS cho phép browser gửi credential phù hợp và chia sẻ response cho script nếu server cho phép. Trong Fetch API, client thường cần đặt credentials: "include" để gửi cookie cross-origin; với XMLHttpRequest, cơ chế tương ứng là withCredentials.

Ví dụ:

~~~javascript
fetch("https://api.example.com/v1/profile", {
  method: "GET",
  credentials: "include"
});
~~~

Server phải trả origin cụ thể đã được xác minh và:

~~~http
Access-Control-Allow-Origin: https://portal.example.com
Access-Control-Allow-Credentials: true
~~~

Không dùng wildcard cho ACAO trong request có credential. Header Access-Control-Allow-Credentials có giá trị true chính xác; nếu không cần credential, không bật header này.

Việc gửi cookie còn phụ thuộc cookie attributes như SameSite, Secure, domain/path và chính sách cookie bên thứ ba của browser. CORS cho phép chia sẻ response theo policy, nhưng không ghi đè mọi quy tắc cookie. Kiểm thử trên browser mục tiêu vì hành vi cookie cross-site có thể khác nhau.

## 10. Preflight và xác thực

Preflight OPTIONS thường được browser gửi trước actual request và không mang credential của actual request. Vì vậy, server không nên yêu cầu cookie hoặc session authentication theo cách khiến preflight hợp lệ bị từ chối trước khi trả CORS policy.

Tuy nhiên, preflight vẫn phải kiểm tra các yếu tố CORS cần thiết:

- Origin có trong allowlist không?
- Requested method có được phép không?
- Requested headers có được phép không?
- Endpoint có hỗ trợ CORS không?
- Policy có cho phép credentialed actual request không?

Preflight thành công không cấp quyền truy cập dữ liệu. Actual request vẫn phải qua authentication và authorization thông thường. Không dùng việc OPTIONS trả 204 làm bằng chứng user có quyền đọc hoặc sửa tài nguyên.

## 11. Allow methods và allow headers

Chỉ khai báo method mà frontend thực sự cần. Ví dụ một màn hình chỉ đọc dữ liệu có thể chỉ cần GET; nếu cần cập nhật, thêm PATCH hoặc PUT theo API contract.

Với header, hãy liệt kê chính xác các header cần thiết như Authorization, Content-Type hoặc X-Request-ID. Header Authorization không thuộc nhóm request header safelisted và thường cần được nêu rõ trong Access-Control-Allow-Headers khi preflight được thực hiện.

Không mở rộng toàn bộ method hoặc header chỉ để tránh lỗi preflight. Cần phân biệt method của actual request với method OPTIONS dùng để hỏi preflight. Access-Control-Allow-Methods mô tả method actual request được phép.

Tránh dựa vào wildcard cho methods hoặc headers khi request dùng credential. Khai báo tường minh giúp policy dễ review và ít phụ thuộc vào khác biệt triển khai của browser.

## 12. Expose response header

Theo mặc định, JavaScript chỉ đọc được một tập response header safelisted. Nếu frontend cần đọc thêm header như request ID, pagination metadata hoặc rate-limit information, server có thể khai báo Access-Control-Expose-Headers.

Chỉ expose header cần thiết. Không đưa thông tin nội bộ, debug metadata, topology, secret hoặc header vận hành nhạy cảm vào danh sách.

Một số response header bị browser bảo vệ và không thể được expose theo cách thông thường, trong đó có Set-Cookie. Không thiết kế frontend dựa trên việc JavaScript đọc trực tiếp cookie qua response header. Dùng cookie attributes và cơ chế session phù hợp.

## 13. CORS và CSRF là hai kiểm soát khác nhau

CORS kiểm soát việc browser có chia sẻ response với JavaScript của origin gọi hay không. CSRF liên quan tới việc website khác có thể khiến browser gửi request mang credential của người dùng để thực hiện hành động ngoài ý muốn.

Với simple request, browser có thể gửi request cross-origin trước khi chặn JavaScript đọc response. Vì vậy, một endpoint thay đổi trạng thái không thể chỉ dựa vào CORS để chống CSRF.

Cần kết hợp các biện pháp phù hợp:

- CSRF token hoặc cơ chế request binding cho thao tác thay đổi trạng thái.
- Cookie SameSite phù hợp với luồng đăng nhập và tích hợp.
- Kiểm tra Origin/Referer như một tín hiệu bổ sung theo threat model.
- Authentication và authorization ở server.
- Không dùng GET cho thao tác thay đổi trạng thái.
- Kiểm tra content type và cấu trúc request theo API contract.
- Re-authentication hoặc confirmation cho hành động nhạy cảm.

Không coi việc browser báo CORS error là bằng chứng request không tới server. Với thao tác nhạy cảm, server phải tự bảo vệ trước request giả mạo.

## 14. Authentication và authorization vẫn phải ở server

CORS không thay thế API authentication, authorization hoặc tenant isolation. Client ngoài browser có thể gọi API mà không bị browser CORS policy ràng buộc. Attacker cũng có thể gửi request trực tiếp bằng công cụ HTTP.

Mỗi endpoint cần tự xác minh:

- Identity và session/token.
- Quyền trên resource và operation.
- Tenant hoặc account scope.
- Trạng thái nghiệp vụ và điều kiện chuyển trạng thái.
- CSRF protection nếu dùng cookie credential.
- Rate limit và abuse control.
- Validation của input và output.

Không dùng Origin như bằng chứng danh tính. Header Origin thường do browser quản lý trong browser request, nhưng client không phải browser có thể tự đặt header này. Một request có Origin nằm trong allowlist vẫn cần xác thực và phân quyền.

## 15. Redirect và error response

CORS policy cần nhất quán cho response thành công và response lỗi. Nếu API trả CORS header chỉ trên status 200, frontend có thể không đọc được lỗi 401, 403, 404 hoặc 500 để xử lý đúng.

Cần kiểm tra:

- OPTIONS không bị redirect sang trang login hoặc hostname khác.
- Error handler thêm CORS header theo cùng policy đã xác minh.
- Redirect không chuyển credential hoặc dữ liệu sang origin không được duyệt.
- Response lỗi không tiết lộ stack trace, secret hoặc thông tin nội bộ.
- CORS header không bị mất ở reverse proxy hoặc CDN.
- Preflight không bị route nhầm vào handler nghiệp vụ.
- Browser xử lý redirect theo đúng behavior được hỗ trợ.

Một số browser có khác biệt về xử lý redirect sau preflight. Thiết kế đơn giản hơn là để endpoint preflight trả response trực tiếp, không redirect, và dùng URL API canonical ngay từ đầu.

## 16. Cache và Vary: Origin

Nếu server trả Access-Control-Allow-Origin động theo Origin request, response có thể khác nhau theo header Origin. Khi đó cần gửi Vary: Origin để cache HTTP biết response phụ thuộc vào giá trị Origin.

Ví dụ:

~~~http
Access-Control-Allow-Origin: https://portal.example.com
Vary: Origin
~~~

Nếu CDN hoặc reverse proxy cache response mà không phân biệt Origin, response đã tạo cho một origin có thể được phát lại cho origin khác. Cần kiểm tra cache key, cache policy và cách CDN xử lý Vary.

Preflight response cũng có thể được cache theo các yếu tố liên quan tới Origin, requested method và requested headers. Với cache trung gian, xem xét Vary tương ứng theo cách nền tảng xử lý OPTIONS. Access-Control-Max-Age điều khiển cache preflight của browser trong giới hạn do browser đặt; nó không phải thời hạn hiệu lực của authorization.

Khi thay đổi allowlist, cân nhắc purge hoặc chờ hết cache phù hợp để policy mới có hiệu lực nhất quán.

## 17. CORS tại API gateway, reverse proxy và ứng dụng

CORS header có thể được tạo ở frontend server, API gateway, ingress controller, reverse proxy, CDN hoặc application middleware. Nếu nhiều lớp cùng thêm header, response có thể chứa giá trị trùng hoặc mâu thuẫn.

Cần:

- Chọn một lớp có thẩm quyền chính để quản lý policy.
- Ghi rõ lớp nào chịu trách nhiệm với từng route.
- Tránh thêm ACAO ở cả gateway và application nếu không có thiết kế rõ.
- Kiểm tra response cuối cùng sau mọi proxy và CDN.
- Đảm bảo OPTIONS được route đúng và không bị chặn bởi auth middleware không phù hợp.
- Đồng bộ policy giữa success, error và redirect path.
- Audit cấu hình CORS khi thay đổi gateway, ingress hoặc deployment.
- Kiểm tra header trùng, header bị ghi đè và cache behavior.

Không chỉ kiểm tra cấu hình source. Browser nhận response cuối cùng sau khi mọi middleware và proxy đã xử lý; đó mới là policy thực tế.

## 18. Subdomain và domain bên thứ ba

Các subdomain khác nhau là các origin khác nhau. Cho phép wildcard subdomain như *.example.com có thể thuận tiện nhưng đồng nghĩa tin mọi subdomain khớp pattern, kể cả subdomain do team khác quản lý, môi trường cũ hoặc hostname có thể bị takeover.

Trước khi cho phép wildcard subdomain, xác minh:

- Tất cả subdomain trong phạm vi có owner.
- Không có subdomain abandoned hoặc DNS record trỏ tới dịch vụ không còn sở hữu.
- Quy trình tạo và xóa subdomain có kiểm soát.
- Mỗi ứng dụng có security posture tương đương mức dữ liệu API có thể trả.
- Không có tenant-controlled subdomain hoặc user content host trong phạm vi wildcard.

Ưu tiên origin cụ thể. Nếu cần cho phép một nhóm subdomain, parse hostname và kiểm tra boundary domain chính xác; không dùng regex hoặc suffix check dễ chấp nhận hostname giả mạo.

## 19. CORS theo môi trường và quản lý thay đổi

Development, staging và production thường có frontend origin khác nhau. Cấu hình CORS cần tách biệt theo environment, được quản lý trong source/configuration management và có quy trình review.

Nên:

- Dùng allowlist riêng cho từng environment.
- Không copy wildcard từ local development sang production.
- Không cho phép localhost trong production nếu không có use case được phê duyệt.
- Gắn owner và lý do cho mỗi origin.
- Review khi thêm frontend, domain, partner hoặc region.
- Kiểm tra domain ownership trước khi cấp quyền.
- Version hóa policy và audit thay đổi.
- Có rollback khi policy mới làm hỏng tích hợp.
- Loại bỏ origin cũ khi ứng dụng ngừng hoạt động.
- Kiểm thử policy trong deployment pipeline.

Nếu dùng environment variable hoặc config file, cần validate định dạng origin khi khởi động. Cấu hình sai nên làm service báo lỗi rõ ràng thay vì tự chuyển sang * hoặc cho phép mọi origin.

## 20. CORS và tài nguyên nội bộ

Một số trình duyệt đang phát triển hoặc áp dụng các biện pháp bổ sung cho request từ website public tới địa chỉ mạng riêng, bao gồm các cơ chế liên quan tới Private Network Access. Hành vi và mức hỗ trợ có thể thay đổi theo browser và phiên bản.

Không dựa vào CORS để bảo vệ mạng nội bộ. API nội bộ cần authentication, authorization, network segmentation, ingress policy và xác minh caller phù hợp. Không cho phép website public truy cập service quản trị chỉ vì preflight hoặc CORS header được cấu hình rộng.

Kiểm tra browser mục tiêu và tài liệu nền tảng khi triển khai yêu cầu Private Network Access. Dù có cơ chế preflight bổ sung, nó vẫn không thay thế bảo vệ network và identity ở server.

## 21. Phân biệt CORS với các response policy khác

CORS là một phần của mô hình bảo vệ cross-origin nhưng không thay thế các header hoặc policy khác.

| Cơ chế | Mục đích chính |
|---|---|
| CORS | Cho phép browser chia sẻ response với origin cụ thể |
| CSP | Giới hạn nguồn script, resource và hành vi nội dung của document |
| CORP | Cho phép/chặn việc nhúng một số resource cross-origin theo policy |
| COEP | Yêu cầu điều kiện cho tài nguyên được nhúng trong document |
| COOP | Tách browsing context group theo policy |
| CSRF token/SameSite | Giảm request giả mạo mang credential |
| API authorization | Quyết định principal được phép làm gì trên resource |

Chọn cơ chế theo threat model. Thêm CORS header không làm ứng dụng an toàn khỏi XSS; CSP cũng không thay thế authorization cho API.

## 22. Logging, monitoring và audit

CORS log giúp phát hiện origin lạ, cấu hình sai hoặc thay đổi tích hợp. Tuy nhiên, không nên ghi token, cookie hoặc payload nhạy cảm chỉ để debug CORS.

Có thể ghi:

- Origin đã chuẩn hóa hoặc trạng thái invalid.
- Route và environment.
- Requested method và requested headers.
- Kết quả allow/deny và policy version.
- Request ID, timestamp và lớp xử lý policy.
- Tỷ lệ preflight, lỗi và response status.
- Thay đổi allowlist, wildcard, credential flag và cache setting.

Theo dõi các dấu hiệu:

- Origin mới xuất hiện với tần suất cao.
- Request từ origin không được duyệt tới endpoint nhạy cảm.
- CORS policy đột ngột chuyển sang wildcard hoặc credentials.
- Nhiều preflight failure sau deployment.
- Response chứa ACAO trùng hoặc origin không đúng allowlist.
- CDN trả response khác nhau so với application origin.
- Subdomain được cho phép nhưng không còn owner.
- Thay đổi CORS ngoài quy trình review.

Log CORS không chứng minh ai đã đọc response thành công. Kết hợp với authentication, API audit, browser telemetry và incident evidence khi cần điều tra.

## 23. Kiểm thử bảo mật CORS

Kiểm thử cần chạy trên browser thực vì curl và HTTP client không thực thi same-origin policy. Có thể dùng curl để xem header hoặc kiểm tra server response, nhưng không thể dùng kết quả curl để kết luận JavaScript browser được hoặc không được đọc response.

Các nhóm kiểm tra:

1. **Allowed origin:** origin chính thức đọc được response cần thiết.
2. **Unapproved origin:** origin ngoài allowlist không nhận ACAO hợp lệ.
3. **Wildcard:** tài nguyên public dùng wildcard có chủ đích và không bật credential.
4. **Credentialed request:** cookie chỉ được gửi và response chỉ được chia sẻ theo cấu hình chính xác.
5. **Origin reflection:** origin tùy ý không được phản chiếu.
6. **Origin null:** bị từ chối trừ khi có use case được phê duyệt.
7. **Preflight:** method và header hợp lệ được cho phép; giá trị khác bị từ chối.
8. **Authorization header:** header cần thiết được khai báo tường minh.
9. **Error response:** 401/403/404/500 có CORS behavior nhất quán nhưng không rò rỉ nội dung.
10. **CSRF:** thao tác thay đổi trạng thái vẫn được bảo vệ khi request cross-site được gửi.
11. **Cache:** response không bị dùng chéo origin khi CDN/proxy cache.
12. **Redirect:** OPTIONS và actual request không chuyển tới host ngoài dự kiến.
13. **Subdomain:** origin ở subdomain không được quản lý hoặc giả mạo bị từ chối.
14. **Environment:** staging/local origin không được phép ở production.
15. **Duplicate headers:** response cuối không có ACAO mâu thuẫn hoặc trùng.
16. **Policy change:** thay đổi allowlist có hiệu lực đúng sau cache và deployment.

Dùng tài khoản test và dữ liệu giả. Kiểm tra cả request thành công, lỗi, preflight, cookie và response header trong DevTools hoặc browser automation. Lưu browser/version, origin, route, policy version và bằng chứng kết quả.

## 24. Xử lý sự cố cấu hình CORS

Khi phát hiện CORS bị mở rộng ngoài ý muốn hoặc frontend không gọi được API, cần xác định response thực tế và lớp tạo header.

Quy trình tham khảo:

1. Xác định route, environment, browser, request Origin và thời điểm.
2. Thu thập request/response header, status, redirect và cache metadata.
3. Xác định policy được tạo ở application, gateway, proxy hay CDN.
4. So sánh origin với allowlist đã phê duyệt.
5. Kiểm tra wildcard, credential flag, method/header và Vary.
6. Nếu origin trái phép được cấp quyền, thu hẹp allowlist và purge cache liên quan.
7. Kiểm tra API audit để đánh giá request và dữ liệu có thể đã bị truy cập.
8. Xem xét session/cookie, CSRF và quyền API nếu dữ liệu nhạy cảm có nguy cơ bị đọc.
9. Kiểm tra subdomain ownership và các origin cũ.
10. Triển khai policy sửa đổi, kiểm thử trên browser và lưu evidence.
11. Ghi nhận root cause, owner và hành động phòng ngừa.

CORS error có thể do server thiếu header, preflight bị chặn, redirect, cache hoặc header trùng. Không khắc phục bằng cách bật * trên mọi route. Trước hết xác định request nào cần cross-origin access và dữ liệu nào response có thể tiết lộ.

## 25. Chỉ số quản lý CORS setting

Có thể theo dõi:

- **Tỷ lệ API có owner và CORS inventory:** đo phạm vi quản lý.
- **Tỷ lệ route dùng allowlist origin cụ thể:** giảm policy quá rộng.
- **Số route bật credentialed CORS:** xác định phạm vi cần review sâu.
- **Số wildcard origin trên endpoint có dữ liệu nhạy cảm:** phát hiện cấu hình sai.
- **Tỷ lệ origin được review và xác minh ownership:** giảm origin tồn dư.
- **Tỷ lệ preflight thành công theo route/method:** theo dõi tính ổn định.
- **Số request từ origin ngoài allowlist:** phát hiện tích hợp hoặc hành vi bất thường.
- **Tỷ lệ response có Vary: Origin khi ACAO được chọn động:** giảm cache mix-up.
- **Số endpoint có CORS header trùng hoặc mâu thuẫn:** phát hiện nhiều lớp cấu hình.
- **Tỷ lệ test browser CORS đạt:** đo chất lượng kiểm thử thực tế.
- **Thời gian thu hẹp policy sau phát hiện misconfiguration:** đo khả năng phản ứng.

Không tối ưu chỉ số bằng cách chặn mọi cross-origin request. Mục tiêu là policy đúng với nhu cầu sản phẩm và mức dữ liệu, có thể giải thích, kiểm thử và review.

## 26. Sai lầm thường gặp

- **Cho phép mọi origin theo thói quen:** mở rộng website có thể đọc response.
- **Phản chiếu mọi Origin:** có thể cho website attacker đọc dữ liệu của phiên đăng nhập.
- **Kết hợp wildcard với credential:** browser không chấp nhận và policy sai mục tiêu.
- **Coi CORS là authentication:** client ngoài browser không bị CORS ràng buộc.
- **Coi CORS là CSRF protection:** simple request vẫn có thể được gửi.
- **Dùng regex/suffix check cho domain:** có thể chấp nhận hostname giả mạo.
- **Cho phép Origin null:** tin cậy ngữ cảnh opaque không xác định.
- **Mở toàn bộ method/header:** tăng phạm vi tích hợp không cần thiết.
- **Không xử lý preflight:** OPTIONS bị auth middleware hoặc proxy chặn.
- **Chỉ thêm CORS vào response 200:** frontend không đọc được lỗi để xử lý đúng.
- **Không cấu hình Vary:** cache có thể phát response theo origin sai.
- **Đặt CORS ở nhiều lớp:** tạo header trùng hoặc mâu thuẫn.
- **Cho phép toàn bộ subdomain:** tin cả subdomain abandoned hoặc tenant-controlled.
- **Dùng wildcard production để sửa local development:** vô tình mở policy production.
- **Dùng curl để kết luận browser behavior:** bỏ qua việc browser thực thi CORS.
- **Không audit allowlist:** origin cũ tiếp tục được tin sau khi ứng dụng ngừng hoạt động.

## 27. Checklist thực hành

Khi thiết kế hoặc rà soát CORS setting, hãy kiểm tra:

- [ ] Đã xác định frontend origin, API origin và data flow cho từng environment chưa?
- [ ] Origin được so khớp theo scheme, host và port bằng URL parser chuẩn chưa?
- [ ] Allowlist có owner, mục đích và thời điểm review không?
- [ ] Origin không hợp lệ, null và origin ngoài allowlist bị từ chối không?
- [ ] Không phản chiếu Origin tùy ý vào Access-Control-Allow-Origin chứ?
- [ ] Wildcard chỉ dùng cho tài nguyên thực sự public và không cần credential chứ?
- [ ] Credentialed request dùng origin cụ thể và Access-Control-Allow-Credentials: true chỉ khi cần chứ?
- [ ] Cookie SameSite, Secure, session và browser third-party policy đã được xem xét chưa?
- [ ] Method và request header được allowlist tối thiểu không?
- [ ] Authorization và custom header cần thiết được khai báo rõ trong preflight không?
- [ ] OPTIONS được route đúng và không bị yêu cầu session theo cách làm hỏng preflight không?
- [ ] Actual request vẫn được authentication, authorization và CSRF protection không?
- [ ] Error response và redirect có CORS behavior nhất quán không?
- [ ] Response header expose chỉ gồm thông tin frontend thực sự cần không?
- [ ] Dynamic ACAO có Vary: Origin và CDN cache key phù hợp không?
- [ ] CORS policy chỉ có một lớp có thẩm quyền hoặc các lớp được phối hợp rõ ràng không?
- [ ] Subdomain được cho phép có owner và không có nguy cơ takeover không?
- [ ] Localhost/staging origin không bị đưa vào production ngoài phê duyệt không?
- [ ] Có kiểm thử browser cho origin hợp lệ, không hợp lệ, credential, preflight và error không?
- [ ] Có kiểm thử cache, redirect, duplicate header và thay đổi policy không?
- [ ] Có log/audit cho policy decision và thay đổi allowlist mà không ghi secret không?
- [ ] Có quy trình thu hẹp policy, purge cache và điều tra khi phát hiện misconfiguration không?

CORS setting là một phần của ranh giới bảo mật giữa website và API. Khi origin được xác minh chính xác, credential chỉ được bật theo nhu cầu, method/header được giới hạn, preflight và cache được xử lý nhất quán, còn authentication, authorization và CSRF protection vẫn được thực thi độc lập ở server, tổ chức có thể cho phép tích hợp browser cần thiết mà không mở rộng quyền đọc dữ liệu ngoài phạm vi dự kiến.
