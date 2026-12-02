# CORS response

CORS response là phần phản hồi HTTP mà máy chủ gửi để cho trình duyệt biết một trang web từ origin khác có được phép đọc response hay không. CORS (Cross-Origin Resource Sharing) là cơ chế chia sẻ tài nguyên khác origin, được xây dựng trên nền same-origin policy của trình duyệt. Cơ chế này sử dụng request header như Origin và các response header như Access-Control-Allow-Origin, Access-Control-Allow-Methods, Access-Control-Allow-Headers và Access-Control-Allow-Credentials.

Trong output và browser attack surface, cấu hình CORS quyết định những origin nào có thể đọc dữ liệu qua JavaScript bằng Fetch hoặc XMLHttpRequest. Nếu máy chủ cho phép origin không đáng tin cậy, phản chiếu Origin tùy ý hoặc bật credential không đúng cách, một website do attacker kiểm soát có thể đọc response chứa dữ liệu của người dùng đang đăng nhập.

CORS không phải cơ chế xác thực hoặc phân quyền API. Nó chủ yếu điều khiển việc trình duyệt cho phép JavaScript đọc response cross-origin. Server vẫn phải xác thực caller, kiểm tra quyền trên tài nguyên và bảo vệ thao tác thay đổi trạng thái bằng các biện pháp phù hợp. Thiết kế đúng cần kết hợp allowlist origin, xử lý preflight, cookie và token, cache, CSRF defense, logging và kiểm thử trên trình duyệt.

## 1. Origin và same-origin policy

Origin được xác định bởi bộ ba scheme, host và port. Ví dụ, https://app.example.test và https://api.example.test là hai origin khác nhau vì hostname khác nhau. http://app.example.test và https://app.example.test cũng khác origin vì scheme khác nhau; hai URL dùng port khác nhau cũng là hai origin riêng biệt.

Same-origin policy (SOP) giới hạn cách một tài liệu hoặc script từ origin này tương tác với tài nguyên của origin khác. CORS cung cấp một cách có kiểm soát để server cho phép một số origin đọc response cross-origin.

Cần phân biệt:

- **Same-origin:** scheme, host và port khớp nhau.
- **Cross-origin:** có ít nhất một thành phần trong bộ ba khác nhau.
- **Site:** khái niệm khác origin, thường được dùng trong SameSite cookie và một số chính sách trình duyệt.
- **Origin opaque:** một số ngữ cảnh như tài liệu sandbox hoặc URL đặc biệt có thể tạo origin được biểu diễn là null.

CORS so sánh origin, không chỉ domain gốc hoặc tên tổ chức. Allowlist cần lưu đúng origin được phép, bao gồm scheme và port khi cần. Không nên coi mọi subdomain của một domain là đáng tin cậy nếu chúng có mức kiểm soát, owner hoặc nội dung khác nhau.

## 2. CORS giải quyết điều gì và không giải quyết điều gì?

CORS cho phép server công bố những origin nào được phép đọc response trong các ngữ cảnh browser hỗ trợ CORS. Nó thường áp dụng cho Fetch, XMLHttpRequest và một số loại tài nguyên khác theo quy tắc tương ứng.

CORS không:

- Xác thực người dùng hoặc ứng dụng gọi API.
- Cấp quyền truy cập tài nguyên ở phía server.
- Ngăn mọi request cross-origin được gửi đi.
- Thay thế CSRF token hoặc kiểm soát SameSite cookie.
- Bảo vệ API khỏi client không phải trình duyệt như curl hoặc chương trình backend.
- Ngăn một website khác nhúng mọi loại tài nguyên; mỗi loại tải tài nguyên có quy tắc riêng.
- Bảo đảm response không bị lộ qua endpoint, log, cache hoặc kênh khác.

Một request đơn giản có thể được trình duyệt gửi tới server dù JavaScript của origin gọi không được phép đọc response. Đây là lý do CORS không thể thay thế CSRF defense. Server phải giả định rằng request có thể đến từ nhiều nguồn và tự xác minh danh tính, quyền cũng như tính hợp lệ của hành động.

## 3. Cách trình duyệt xử lý CORS

Ở mức khái quát, trình duyệt gửi request cross-origin kèm Origin để chỉ ra origin của trang khởi tạo. Server trả response với các CORS header. Trình duyệt kiểm tra các header đó trước khi cho JavaScript truy cập response.

Có hai nhóm request thường gặp:

- **Simple request:** đáp ứng các điều kiện đơn giản về method, header và content type. Trình duyệt có thể gửi request trực tiếp rồi kiểm tra response.
- **Preflighted request:** trước request thực tế, trình duyệt gửi một OPTIONS request để hỏi server xem method và request header dự kiến có được phép hay không.

Nếu response không đáp ứng CORS, trình duyệt chặn JavaScript đọc response. Server vẫn có thể đã xử lý request. Vì vậy, log server có thể cho thấy thao tác đã xảy ra dù phía trình duyệt báo lỗi CORS.

CORS là kiểm soát do browser thực thi. Một client tự viết có thể bỏ qua các giới hạn browser, nên server không được dùng CORS như ranh giới phân quyền duy nhất.

## 4. Các CORS response header chính

| Response header | Vai trò | Điểm cần kiểm soát |
|---|---|---|
| Access-Control-Allow-Origin | Chỉ định origin được phép đọc response | Dùng origin cụ thể hoặc wildcard trong trường hợp phù hợp; không phản chiếu tùy ý |
| Access-Control-Allow-Credentials | Cho phép request cross-origin sử dụng credential theo chế độ credentials của browser | Giá trị hợp lệ là true; không kết hợp với wildcard origin |
| Access-Control-Allow-Methods | Liệt kê method được phép trong preflight | Chỉ khai báo method thực sự cần thiết |
| Access-Control-Allow-Headers | Liệt kê request header không thuộc nhóm safelisted được phép | Dùng allowlist header cụ thể |
| Access-Control-Expose-Headers | Cho phép JavaScript đọc thêm response header | Chỉ expose header cần thiết |
| Access-Control-Max-Age | Thời gian browser có thể cache kết quả preflight | Chọn thời hạn phù hợp với tốc độ thay đổi policy |
| Vary: Origin | Báo cache rằng response có thể khác theo Origin | Cần khi Access-Control-Allow-Origin được tạo động theo request |

Access-Control-Allow-Origin không phải danh sách nhiều origin phân cách bằng dấu phẩy. Với một response, server thường trả một origin cụ thể hoặc wildcard theo quy tắc. Nếu cần hỗ trợ nhiều origin, server kiểm tra Origin với allowlist rồi trả đúng origin đã được chấp thuận.

Không nên trả các header CORS mâu thuẫn hoặc trùng lặp. Proxy, CDN và application server cần có một nguồn cấu hình có thẩm quyền để tránh tạo nhiều giá trị Access-Control-Allow-Origin hoặc ghi đè policy ngoài dự kiến.

## 5. Access-Control-Allow-Origin và allowlist origin

Access-Control-Allow-Origin là quyết định trung tâm của CORS. Server có thể cho phép một origin cụ thể, hoặc dùng wildcard trong trường hợp tài nguyên công khai không cần credential.

Ví dụ response chỉ cho phép ứng dụng frontend đã xác định:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

Nếu API cần hỗ trợ nhiều origin, server có thể:

1. Đọc Origin từ request.
2. Parse và chuẩn hóa theo quy tắc origin.
3. So sánh với allowlist cấu hình phía server.
4. Nếu khớp, trả chính xác origin đã được cho phép.
5. Nếu không khớp, không phát hành Access-Control-Allow-Origin cho origin đó.
6. Ghi nhận quyết định ở mức metadata để giám sát.

Không nên phản chiếu mọi giá trị Origin nhận được. Cách triển khai kiểu “nếu có Origin thì trả lại nguyên văn Origin” tương đương cho phép mọi website đọc response trong các điều kiện phù hợp.

Tránh kiểm tra bằng chuỗi con hoặc biểu thức quá rộng, chẳng hạn chỉ kiểm tra URL có chứa example.test. Một hostname giả có thể chứa chuỗi đó trong phần không phải host. Hãy parse origin thành scheme, hostname và port, rồi so khớp với các entry đã cấu hình. Nếu cho phép subdomain, xác định rõ quy tắc ranh giới hostname và các subdomain nào được quản lý.

## 6. Credentialed request và Access-Control-Allow-Credentials

Credentialed request là request cross-origin được gửi với chế độ credentials phù hợp, có thể bao gồm cookie, HTTP authentication hoặc client certificate tùy nền tảng. Với Fetch, client cần cấu hình credentials phù hợp, chẳng hạn include, để browser gửi credential cross-origin theo chính sách cookie và browser.

Khi server muốn cho phép JavaScript đọc response của credentialed request, cần trả origin cụ thể cùng Access-Control-Allow-Credentials: true.

Ví dụ:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Không dùng Access-Control-Allow-Origin: * cùng Access-Control-Allow-Credentials: true. Browser không chấp nhận tổ hợp này cho credentialed response. Ngoài ra, khi credentials được bật, không nên dùng wildcard cho các danh sách method hoặc request header; hãy liệt kê rõ giá trị được phép.

Chỉ bật credential khi có nhu cầu thực tế. Nếu API dùng bearer token do client chủ động gửi, cần xác định rõ mô hình credential và header được phép; không bật cookie credential một cách rộng rãi chỉ vì frontend yêu cầu CORS. Access-Control-Allow-Credentials không tự xác minh cookie hoặc token, cũng không tạo ra authorization.

## 7. Preflight request và OPTIONS response

Browser gửi preflight khi request không thuộc nhóm simple request, ví dụ dùng method như PUT hoặc DELETE, dùng Content-Type không safelisted hoặc gửi request header tùy chỉnh như Authorization. Preflight là OPTIONS request mô tả method và header mà request thực tế dự định sử dụng.

Ví dụ preflight request:

~~~http
OPTIONS /api/orders/123 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Response thành công có thể là:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Server cần xác minh origin, method và header yêu cầu theo policy. OPTIONS không nên được xử lý như một lối tắt bỏ qua kiểm tra routing hoặc tạo ra quyền truy cập dữ liệu. Preflight chỉ cho browser biết request thực tế có thể được gửi theo CORS; request thực tế vẫn phải xác thực và phân quyền bình thường.

Preflight request thường không mang credential của request thực tế. Vì vậy, server không nên yêu cầu cookie phiên của người dùng để trả lời preflight. Nếu request thực tế dùng credential, response preflight vẫn cần thể hiện chính sách phù hợp, và response thực tế cần có các CORS header cần thiết để browser cho phép đọc.

## 8. Allow methods, allow headers và expose headers

Access-Control-Allow-Methods xác định các HTTP method được chấp nhận trong preflight. Danh sách nên phản ánh method cần cho API và không nên bao gồm method quản trị hoặc thay đổi trạng thái nếu client không cần.

Access-Control-Allow-Headers xác định những request header mà browser được phép gửi trong request thực tế sau preflight. Ví dụ có thể gồm Authorization, Content-Type, X-Request-ID hoặc header ứng dụng đã được phê duyệt. Header nhạy cảm hoặc header nội bộ không nên được cho phép chỉ để tránh lỗi frontend.

Access-Control-Expose-Headers kiểm soát những response header bổ sung mà JavaScript có thể đọc. Theo mặc định, JavaScript chỉ đọc được một nhóm response header safelisted. Nếu frontend cần đọc request ID, pagination metadata hoặc rate-limit metadata, expose đúng header đó.

Ví dụ:

~~~http
Access-Control-Expose-Headers: X-Request-ID, Link, RateLimit-Remaining
~~~

Không expose Set-Cookie cho JavaScript; browser không cho script đọc header này theo cách thông thường. Không expose toàn bộ header một cách không cần thiết. Việc cho phép đọc một header cũng không đồng nghĩa với việc nội dung header đó an toàn để tiết lộ.

## 9. CORS và cookie SameSite

CORS và SameSite là hai cơ chế khác nhau. CORS quyết định JavaScript cross-origin có được đọc response hay không; SameSite cookie ảnh hưởng việc browser gửi cookie trong các ngữ cảnh cross-site.

Một request có thể được CORS cho phép nhưng cookie vẫn không được gửi do chính sách SameSite hoặc chính sách cookie bên thứ ba của browser. Ngược lại, cookie có thể được gửi trong một request mà JavaScript không được phép đọc response.

Khi ứng dụng dùng cookie session cross-site, cần đánh giá:

- Cookie có cần SameSite=None; Secure hay không.
- Browser và chính sách third-party cookie có cho phép cookie trong ngữ cảnh đó không.
- Domain và Path của cookie có rộng hơn nhu cầu không.
- Có Secure và HttpOnly phù hợp không.
- CSRF token hoặc cơ chế xác minh nguồn request được áp dụng ra sao.
- CORS allowlist có chính xác với frontend được tin cậy không.

Không nên thay đổi SameSite thành None chỉ để sửa lỗi CORS mà không đánh giá luồng xác thực và CSRF. Cũng không nên giả định rằng CORS cho phép thì cookie chắc chắn sẽ được gửi.

## 10. CORS không thay thế CSRF defense

Cross-Site Request Forgery (CSRF) xảy ra khi browser gửi request mang credential của người dùng tới một website mà người dùng đã đăng nhập, trong khi người dùng không chủ ý thực hiện hành động đó. CORS chủ yếu kiểm soát việc script đọc response; một số request cross-origin vẫn có thể được gửi mà không cần preflight.

Vì vậy, API dùng cookie session cần có biện pháp CSRF phù hợp, chẳng hạn:

- CSRF token gắn với phiên và được xác minh phía server.
- Kiểm tra Origin hoặc Referer theo policy phù hợp cho thao tác nhạy cảm.
- SameSite cookie như một lớp phòng vệ bổ sung.
- Yêu cầu custom header đối với API chỉ dành cho browser, kết hợp kiểm tra preflight đúng cách.
- Không thực hiện thay đổi trạng thái bằng GET.
- Xác minh quyền và trạng thái nghiệp vụ cho từng thao tác.

Origin header có thể hỗ trợ CSRF defense nhưng không nên là yếu tố duy nhất trong mọi kiến trúc. Các client không phải browser có thể không gửi Origin; một số ngữ cảnh browser có thể gửi Origin null. Cần xác định hành vi dự kiến và chính sách fallback rõ ràng.

## 11. Origin null và các ngữ cảnh đặc biệt

Một số tài liệu có origin opaque được biểu diễn thành Origin: null. Điều này có thể xuất hiện trong iframe sandbox, tài liệu dùng scheme đặc biệt hoặc một số ngữ cảnh file và data URL.

Không nên cho phép null một cách tổng quát chỉ để hỗ trợ một trường hợp tích hợp. Nếu một use case cần origin opaque, hãy xác định chính xác loại caller, cách xác thực và dữ liệu được phép đọc. Trong phần lớn API chứa dữ liệu nhạy cảm, từ chối origin null là lựa chọn an toàn hơn.

Không dùng null như một alias cho “không có Origin”. Request không có Origin và request có Origin: null là hai tình huống khác nhau. Server cần phân biệt và xử lý theo hợp đồng API.

## 12. CORS, redirect và nhiều lớp proxy

Redirect có thể làm phức tạp việc kiểm tra CORS. Browser có thể thực hiện thêm request tới URL đích, và quy tắc CORS cần được đáp ứng theo response cuối cùng cũng như chuỗi điều hướng liên quan. Không nên dựa vào redirect để chuyển một request nhạy cảm sang origin khác mà không đánh giá lại quyền và dữ liệu.

Trong kiến trúc có CDN, WAF, load balancer, API gateway và backend, CORS header có thể được tạo ở nhiều lớp. Nếu mỗi lớp thêm một policy khác nhau, response có thể chứa header trùng lặp, wildcard không mong muốn hoặc policy không nhất quán.

Nên xác định một thành phần có thẩm quyền chịu trách nhiệm CORS cho từng API. Các lớp còn lại cần giữ nguyên hoặc loại bỏ header theo cấu hình rõ ràng. Kiểm thử cả đường đi trực tiếp và đường đi qua proxy nếu cả hai tồn tại; tốt nhất backend không thể bị truy cập ngoài đường đã được thiết kế.

## 13. Cache, CDN và Vary: Origin

Nếu server phản hồi Access-Control-Allow-Origin khác nhau tùy Origin request, cache cần biết response phụ thuộc vào Origin. Header Vary: Origin báo cho cache rằng representation có thể khác theo giá trị Origin.

Nếu thiếu Vary: Origin, CDN hoặc proxy có thể lưu response cho origin A rồi trả lại response đó cho origin B. Điều này có thể gây lỗi CORS hoặc làm lộ nội dung nếu cache policy và nội dung cá nhân hóa không được thiết kế đúng.

Cần rà soát:

- Cache key có bao gồm Origin khi response phụ thuộc Origin không?
- CDN có giữ Vary header hay có quy tắc cache riêng ghi đè không?
- Response có phụ thuộc Cookie, Authorization hoặc tenant không?
- Nội dung riêng tư có dùng Cache-Control phù hợp, chẳng hạn private hoặc no-store, không?
- Preflight response có thời hạn cache phù hợp với tốc độ thay đổi policy không?
- Cache có phân biệt các hostname, path và query ảnh hưởng nội dung không?

Không dựa vào Vary: Origin để cách ly response cá nhân hóa. Nếu response chứa dữ liệu theo user hoặc tenant, cần cache policy và cache key phù hợp với danh tính hoặc tránh cache ở lớp chia sẻ.

## 14. Lỗi cấu hình CORS thường gặp

| Lỗi | Tác động | Cách khắc phục |
|---|---|---|
| Phản chiếu mọi Origin | Website bất kỳ có thể được cho phép đọc response | Dùng allowlist origin được quản lý |
| Wildcard cùng credential | Browser từ chối cấu hình credentialed CORS; đội vận hành có thể tìm cách nới policy sai | Dùng origin cụ thể khi cần credential |
| Regex domain quá rộng | Có thể chấp nhận hostname giả hoặc subdomain không tin cậy | Parse origin và so khớp chính xác |
| Cho phép null không giới hạn | Cho phép ngữ cảnh opaque ngoài dự kiến | Từ chối hoặc giới hạn use case đặc biệt |
| Allow methods/headers quá rộng | Mở rộng bề mặt request không cần thiết | Liệt kê method và header tối thiểu |
| Expose toàn bộ response header | Tiết lộ metadata hoặc thông tin nhạy cảm | Chỉ expose header frontend cần |
| Thiếu Vary: Origin | Cache có thể trả response với policy sai | Thêm Vary và cấu hình cache key |
| Coi CORS là authorization | Client không phải browser vẫn gọi được API; quyền server không được bảo vệ | Xác thực và phân quyền ở backend |
| Coi preflight là CSRF defense | Simple request vẫn có thể được gửi | Dùng CSRF defense riêng |
| CORS policy khác nhau giữa gateway và backend | Header trùng hoặc policy không nhất quán | Chỉ định một điểm quản lý policy |
| Cho phép mọi subdomain | Subdomain bị chiếm hoặc nội dung không tin cậy có thể đọc API | Chỉ cho phép subdomain có owner và nhu cầu cụ thể |

## 15. Thiết kế CORS policy theo loại API

Không phải API nào cũng cần cùng một chính sách. Có thể phân nhóm:

- **API công khai, dữ liệu không nhạy cảm:** có thể dùng wildcard nếu tài nguyên thực sự công khai, không cần credential và không có dữ liệu theo người dùng.
- **API dành cho một frontend cụ thể:** allowlist chính xác origin, chỉ bật credential nếu cần và chỉ cho phép header/method cần thiết.
- **API đa tenant:** xác định origin được phép theo tenant từ cấu hình tin cậy, nhưng vẫn kiểm tra tenant và quyền ở backend.
- **API quản trị:** giới hạn origin rất chặt, yêu cầu authentication mạnh, authorization theo vai trò và các kiểm soát truy cập bổ sung.
- **API đối tác:** quản lý origin, owner, hợp đồng, thời hạn và quy trình thu hồi tích hợp.
- **API nội bộ:** không mặc định an toàn chỉ vì không public; giới hạn mạng, danh tính workload và CORS theo kiến trúc thực tế.

Origin allowlist nên là cấu hình được quản lý và review như một phần của inventory. Mỗi entry cần có mục đích, owner, môi trường, ngày rà soát và cách thu hồi khi frontend hoặc đối tác ngừng hoạt động.

## 16. Ví dụ cấu hình CORS an toàn

Giả sử frontend https://app.example.test cần đọc API và gửi Authorization cùng Content-Type. API không dùng cookie cross-site. Server có thể trả response preflight như sau:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Response thực tế cần có Access-Control-Allow-Origin tương ứng. Nếu frontend dùng cookie credential, server cần bật Access-Control-Allow-Credentials: true và giữ origin cụ thể; đồng thời phải triển khai CSRF defense.

Ví dụ logic server ở mức khái niệm:

~~~text
allowedOrigins = {
  "https://app.example.test",
  "https://admin.example.test"
}

origin = parseOrigin(request.header["Origin"])

if origin is in allowedOrigins:
    response.header["Access-Control-Allow-Origin"] = serialize(origin)
    response.header["Vary"] = mergeVary(response.header["Vary"], "Origin")
else:
    do not add Access-Control-Allow-Origin

if request is preflight:
    validate requested method and headers against explicit allowlists
    return an appropriate OPTIONS response
~~~

Đây là pseudo-code để minh họa luồng quyết định. Implementation cần dùng parser header và origin chuẩn của framework, xử lý header không hợp lệ, bảo đảm không phản chiếu giá trị tùy ý và không ghi đè Vary hiện có.

## 17. Logging và giám sát CORS

CORS event có thể giúp phát hiện cấu hình sai, origin không mong muốn hoặc thay đổi bất thường trong client. Log nên ghi metadata, không cần lưu toàn bộ nội dung request hoặc credential.

Các trường hữu ích:

- Endpoint và HTTP method.
- Origin đã parse hoặc trạng thái origin thiếu/null/không hợp lệ.
- Quyết định allow hoặc deny cùng rule ID.
- Preflight hay request thực tế.
- Requested method và danh sách requested header ở dạng đã chuẩn hóa.
- Kết quả xác thực và phân quyền ở mức metadata.
- Thành phần tạo CORS response header.
- Cache status và request ID nếu cần điều tra.

Không log Authorization, Cookie, access token, session ID hoặc payload nhạy cảm. Cần bảo vệ log vì danh sách origin, endpoint và quyết định truy cập có thể tiết lộ kiến trúc ứng dụng.

Các tín hiệu nên theo dõi:

- Origin ngoài allowlist gửi request tới endpoint nhạy cảm.
- Tăng đột biến preflight hoặc request bị từ chối.
- Một origin mới xuất hiện sau thay đổi DNS hoặc frontend deployment.
- CORS header trùng lặp hoặc bị thêm từ nhiều lớp.
- Origin null tới endpoint có dữ liệu riêng tư.
- Cấu hình wildcard hoặc credential thay đổi ngoài quy trình.
- Response cache có CORS header không khớp Origin hiện tại.

## 18. Kiểm thử CORS response

Kiểm thử nên được thực hiện trong môi trường và phạm vi được phép, bằng browser thật hoặc automation có kiểm soát. Chỉ dùng curl để xem header là chưa đủ vì curl không thực thi same-origin policy hoặc CORS enforcement như browser.

Các nhóm kiểm tra:

1. **Allowed origin:** origin hợp lệ đọc được response theo policy.
2. **Disallowed origin:** JavaScript từ origin ngoài allowlist không đọc được response.
3. **Credentialed request:** cookie hoặc credential chỉ được gửi/đọc khi policy và cookie attributes cho phép.
4. **Wildcard:** xác minh wildcard không xuất hiện trên response cần credential.
5. **Preflight:** method và request header hợp lệ được chấp nhận; giá trị ngoài allowlist bị từ chối.
6. **Duplicate Origin:** request có Origin lặp hoặc malformed được xử lý an toàn.
7. **Null origin:** được từ chối hoặc xử lý theo use case được phê duyệt.
8. **Cache:** kiểm tra Vary: Origin và CDN không trộn response giữa các origin.
9. **Error response:** response lỗi có CORS header phù hợp để frontend xử lý mà không làm lộ chi tiết nội bộ.
10. **CSRF:** thao tác thay đổi trạng thái được bảo vệ độc lập với CORS.
11. **Redirect:** chuỗi redirect không làm lộ dữ liệu hoặc chuyển sang origin ngoài dự kiến.
12. **Proxy parity:** gateway, CDN và backend không tạo policy mâu thuẫn.
13. **Non-browser client:** API vẫn xác thực và phân quyền đúng dù client không tuân theo CORS.

Mỗi test cần ghi origin, endpoint, method, credential mode, request header, response header và kết quả browser quan sát được. Kiểm tra cả success và error response; không kết luận API được bảo vệ chỉ vì browser console hiển thị lỗi CORS.

## 19. Ví dụ rà soát API hồ sơ người dùng

Một frontend tại https://portal.example.test gọi API hồ sơ. API dùng cookie session và trả dữ liệu cá nhân. Cấu hình ban đầu phản chiếu mọi Origin và bật Access-Control-Allow-Credentials.

Một trang độc hại có thể gửi request từ browser của người dùng đang đăng nhập. Nếu cookie được gửi theo chính sách browser và response được cho phép đọc, script ở trang độc hại có thể đọc dữ liệu hồ sơ.

Nhóm xử lý:

1. Xác định API và dữ liệu nhạy cảm trong response.
2. Thay phản chiếu Origin bằng allowlist chính xác gồm portal origin đã được phê duyệt.
3. Giữ Access-Control-Allow-Credentials chỉ khi luồng cookie thực sự cần.
4. Thêm Vary: Origin nếu response policy được chọn động.
5. Kiểm tra SameSite, Secure và HttpOnly của cookie.
6. Áp dụng CSRF token hoặc biện pháp xác minh nguồn request cho thao tác thay đổi trạng thái.
7. Giới hạn method, request header và expose header theo nhu cầu.
8. Kiểm thử từ origin hợp lệ, origin không hợp lệ và ngữ cảnh không có credential.
9. Rà soát CDN và proxy để bảo đảm không có response cache dùng chung sai.
10. Ghi lại owner, policy, bằng chứng và quy trình thu hồi origin khi frontend ngừng.

CORS allowlist ngăn website ngoài danh sách đọc response qua browser; backend vẫn phải kiểm tra session, quyền của người dùng và phạm vi hồ sơ được truy cập.

## 20. Chỉ số theo dõi CORS policy

Có thể dùng các chỉ số sau:

- **Tỷ lệ API có owner và CORS policy:** số API có policy được ghi nhận và người chịu trách nhiệm.
- **Tỷ lệ origin allowlist được xác nhận:** số entry có mục đích, owner và lần rà soát gần nhất.
- **Số API phản chiếu Origin:** endpoint có hành vi phản chiếu mà không kiểm tra allowlist.
- **Số API bật credential:** phân loại theo mức nhạy cảm và nhu cầu thực tế.
- **Tỷ lệ preflight được kiểm tra:** số endpoint có test method/header và origin.
- **Số response thiếu Vary: Origin:** với endpoint tạo ACAO động.
- **Số origin không còn owner:** entry cần xác minh hoặc thu hồi.
- **Số finding CORS quá hạn:** phát hiện cấu hình sai chưa được xử lý.
- **Tỷ lệ API có CSRF defense phù hợp:** áp dụng cho API dùng cookie hoặc credential tự động gửi.
- **Tỷ lệ kiểm thử browser thành công:** kiểm tra cả allowed, denied, credential và cache.

Không nên đánh giá chỉ bằng số lượng origin được phép. Một allowlist ngắn vẫn có thể sai nếu chứa origin bị chiếm quyền; một allowlist dài có thể hợp lệ nếu có nhiều frontend được quản lý. Chất lượng phụ thuộc owner, mục đích, mức tin cậy và khả năng thu hồi.

## 21. Sai lầm thường gặp

- **Phản chiếu Origin tùy ý:** cho phép website không tin cậy đọc response.
- **Dùng wildcard với credential:** tạo cấu hình không hợp lệ hoặc dẫn tới workaround nới lỏng.
- **Chỉ kiểm tra tên miền bằng substring:** chấp nhận hostname giả.
- **Cho phép mọi subdomain:** bỏ qua rủi ro takeover hoặc nội dung không tin cậy ở subdomain.
- **Coi CORS là authentication:** API vẫn có thể bị gọi từ non-browser client.
- **Coi preflight là CSRF defense:** simple request vẫn có thể được gửi.
- **Bật credential không cần thiết:** tăng nguy cơ lộ dữ liệu phiên.
- **Không thêm Vary: Origin:** cache có thể trả response policy không đúng.
- **Expose mọi response header:** tiết lộ metadata không cần thiết.
- **Cho phép Origin null rộng rãi:** mở rộng trust tới ngữ cảnh opaque.
- **Cấu hình CORS ở nhiều lớp:** tạo header trùng hoặc mâu thuẫn.
- **Chỉ kiểm thử bằng curl:** bỏ qua hành vi thực thi policy của browser.
- **Không kiểm tra response lỗi:** frontend có thể không xử lý được lỗi hoặc policy bị áp dụng thiếu nhất quán.

## 22. Checklist thực hành

Khi thiết kế hoặc rà soát CORS response, hãy kiểm tra:

- [ ] Đã xác định chính xác origin được phép theo scheme, host và port chưa?
- [ ] Mỗi origin allowlist có owner, mục đích và môi trường rõ ràng không?
- [ ] Server có parse và so khớp origin bằng allowlist thay vì phản chiếu tùy ý không?
- [ ] Origin null và request thiếu Origin có được phân biệt và xử lý theo policy không?
- [ ] Access-Control-Allow-Origin có một giá trị hợp lệ và không xung đột không?
- [ ] Credential chỉ bật khi cần và luôn dùng origin cụ thể không?
- [ ] Allow methods và allow headers có giới hạn theo nhu cầu endpoint không?
- [ ] Expose headers chỉ gồm các header frontend cần đọc không?
- [ ] Preflight OPTIONS được xử lý mà không bỏ qua xác thực/phân quyền của request thực tế không?
- [ ] Vary: Origin được thêm khi response thay đổi theo Origin không?
- [ ] CDN và proxy có giữ đúng cache key và không trộn response giữa người dùng/tenant không?
- [ ] Cookie SameSite, Secure và HttpOnly phù hợp với mô hình đăng nhập không?
- [ ] API dùng cookie có CSRF defense độc lập không?
- [ ] Backend vẫn xác thực và phân quyền cho client không phải browser không?
- [ ] Redirect, response lỗi và các lớp proxy được kiểm thử nhất quán không?
- [ ] Log có ghi quyết định CORS nhưng tránh credential và dữ liệu nhạy cảm không?
- [ ] Có test browser cho origin hợp lệ, origin bị từ chối, credential, preflight, cache và CSRF không?
- [ ] Origin cũ hoặc không còn owner có quy trình rà soát và thu hồi không?

CORS response là một phần của output và browser attack surface vì nó quyết định website nào có thể đọc dữ liệu từ API qua trình duyệt. Khi origin được quản lý bằng allowlist chính xác, credential chỉ bật khi cần, preflight và response header được giới hạn, cache được cấu hình đúng và CSRF được bảo vệ độc lập, tổ chức có thể chia sẻ dữ liệu cross-origin cho ứng dụng hợp lệ mà không mở rộng quyền đọc response ngoài dự kiến.
