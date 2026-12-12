# Không dùng cookie làm nơi lưu JSON tùy ý

Cookie là cơ chế HTTP nhỏ để trình duyệt gửi lại một số trạng thái cho website trong các request tiếp theo. Cookie phù hợp với session identifier, một số tùy chọn ngắn và dữ liệu có vòng đời rõ ràng. Cookie không phải kho lưu trữ object tổng quát, không phải request body và cũng không phải nơi an toàn để đặt tùy ý một JSON document.

Lưu JSON tùy ý trong cookie làm tăng kích thước header trên nhiều request, tạo thêm bước serialize/encode/parse, dễ gặp giới hạn của browser và proxy, làm phức tạp việc versioning, và có thể khiến ứng dụng tin nhầm dữ liệu do client kiểm soát. Cookie cũng được gửi tự động theo domain, path và các thuộc tính phù hợp; dữ liệu không cần thiết có thể bị gửi tới nhiều endpoint hơn dự định.

Thiết kế nên giữ cookie nhỏ, có mục đích cụ thể và được bảo vệ phù hợp. Thông thường, cookie chỉ nên chứa một session identifier ngẫu nhiên, khó đoán; trạng thái phiên được lưu ở server. Nếu thực sự cần session stateless ở client, dùng cơ chế cookie session được framework hỗ trợ, với payload tối thiểu, chữ ký hoặc mã hóa được thiết kế đúng, thời hạn ngắn và schema cố định. Không tự biến mọi object trong ứng dụng thành JSON cookie.

## 1. Cookie là một phần của HTTP header

Server gửi cookie cho trình duyệt qua header **Set-Cookie**. Trình duyệt lưu cookie theo các thuộc tính như domain, path, expiry, Secure, HttpOnly và SameSite. Khi request tiếp theo khớp phạm vi cookie, trình duyệt gửi các cặp name-value trong header **Cookie**.

Ví dụ:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=RANDOM_OPAQUE_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json
~~~

Request sau có thể chứa:

~~~http
GET /account HTTP/1.1
Host: app.example.test
Cookie: session_id=RANDOM_OPAQUE_VALUE
~~~

Có một khác biệt quan trọng: các thuộc tính như **Path**, **Secure**, **HttpOnly**, **SameSite** và **Expires** được trình duyệt dùng để quản lý cookie; chúng không được gửi lại trong header Cookie. Server nhận tên và giá trị, sau đó phải áp dụng chính sách xác thực và tra cứu tương ứng.

Cookie không phải một object có kiểu. Giá trị cookie là chuỗi theo quy tắc cookie của HTTP. Nếu ứng dụng đặt JSON vào đó, nó phải serialize JSON thành chuỗi, encode các ký tự không phù hợp, rồi parse lại khi nhận. Các bước này tạo thêm logic và lỗi mà một session identifier nhỏ không cần có.

## 2. Vì sao không lưu JSON tùy ý trong cookie?

Một JSON document có thể chứa nhiều field, array, nested object, Unicode, dấu nháy, backslash và dữ liệu do người dùng kiểm soát. Cookie được gửi trong request header; nó không được thiết kế để truyền các object lớn hoặc thay đổi liên tục.

Các vấn đề chính:

| Vấn đề | Hệ quả |
|---|---|
| Kích thước cookie | Browser, proxy, gateway hoặc server có giới hạn; cookie lớn có thể bị từ chối, loại bỏ hoặc làm request thất bại |
| Header overhead | Cookie được gửi lặp lại trên các request khớp phạm vi, kể cả request không cần dữ liệu đó |
| Encoding/decoding | JSON phải được serialize và encode đúng; parse có thể thất bại hoặc tạo khác biệt giữa các tầng |
| Dữ liệu do client kiểm soát | Người dùng có thể sửa giá trị cookie; JSON hợp lệ không có nghĩa là đáng tin |
| Bảo mật và riêng tư | Cookie không tự mã hóa hoặc ký; dữ liệu có thể bị đọc hoặc sửa nếu không có biện pháp riêng |
| Duplicate cookie names | Có thể xuất hiện nhiều cookie trùng tên theo domain/path; parser hoặc framework có thể chọn giá trị khác nhau |
| Versioning | Thay đổi schema có thể làm client giữ cookie cũ, gây lỗi parse hoặc tương thích |
| Cache và log | Cookie header có thể xuất hiện trong log hoặc telemetry nếu cấu hình sai |
| Phạm vi gửi tự động | Cookie được đính kèm theo quy tắc browser, có thể tới endpoint không cần toàn bộ JSON |

Cookie lớn còn làm tăng chi phí trên toàn bộ đường đi: browser, CDN, WAF, load balancer, reverse proxy, application server và logging pipeline. Một request có thể bị từ chối trước khi vào ứng dụng nếu tổng header vượt giới hạn của một hop.

Cookie cũng không thích hợp để lưu dữ liệu biến động cao. Mỗi lần cập nhật JSON, server phải gửi lại toàn bộ giá trị qua **Set-Cookie**; browser phải lưu lại, và các request tiếp theo lại gửi toàn bộ nội dung. Một API body hoặc server-side store phù hợp hơn cho trạng thái phức tạp.

## 3. Giới hạn kích thước và chi phí header

Các browser và hạ tầng không có một giới hạn cookie tổng quát duy nhất áp dụng cho mọi môi trường. User agent thường có giới hạn theo từng cookie và theo tổng số cookie của một site; proxy và server cũng đặt giới hạn request header riêng. Giới hạn thực tế phụ thuộc browser, cấu hình và các hop trung gian.

Do đó:

- Giữ cookie càng nhỏ càng tốt; không thiết kế dựa trên giả định có thể lưu một JSON document lớn.
- Đừng coi giới hạn của một browser thử nghiệm là hợp đồng cho tất cả client.
- Tính tổng kích thước của toàn bộ header, không chỉ một cookie.
- Kiểm tra giới hạn tại CDN, WAF, proxy, gateway và application server.
- Theo dõi lỗi header quá lớn như HTTP 431 khi thành phần hỗ trợ trả status đó.
- Không chia một JSON lớn thành nhiều cookie để né giới hạn; cách này làm tăng overhead, phức tạp parser và nguy cơ mất đồng bộ.

Ví dụ, nếu một cookie chứa 3 KB dữ liệu và browser gửi nó trên hàng chục request cùng domain/path, cùng lượng dữ liệu sẽ lặp lại nhiều lần. Một object được lưu trong local state hoặc server-side session không cần được gửi đi ở mọi request.

Nên đặt ngân sách cookie cho từng ứng dụng: số cookie, kích thước mục tiêu, tên cookie và phạm vi gửi. Kiểm thử cả request thông thường, upload và endpoint có nhiều header khác để phát hiện tổng header vượt giới hạn.

## 4. Cookie không tự bảo vệ tính toàn vẹn hoặc bí mật

Người dùng có thể xem và sửa cookie thông qua browser tools, extension, thiết bị đã kiểm soát hoặc client HTTP tùy chỉnh. **HttpOnly** ngăn JavaScript thông thường đọc cookie qua **document.cookie**, nhưng không ngăn chủ thiết bị hoặc client tự gửi một giá trị khác. **Secure** yêu cầu browser chỉ gửi cookie qua kết nối bảo mật; nó không mã hóa giá trị ở phía server hay xác minh nội dung. **SameSite** kiểm soát một phần việc gửi cookie trong ngữ cảnh cross-site; nó không xác thực dữ liệu.

Vì vậy, JSON cookie không được tin cậy chỉ vì:

- Nó parse được bằng JSON.parse.
- Nó có các field đúng tên.
- Nó được browser tạo ra trong lần truy cập trước.
- Nó đã được gửi bởi cùng một trình duyệt.
- Nó được đặt trong cookie có HttpOnly hoặc Secure.

Một client có thể tạo cookie tùy ý và gửi trực tiếp tới server. Server phải kiểm tra tính xác thực, quyền truy cập, schema, version và thời hạn theo thiết kế. Không dùng field trong cookie để quyết định vai trò quản trị, giá trị thanh toán, quyền sở hữu hoặc quyền truy cập mà không có xác minh server-side.

## 5. Lựa chọn mặc định: cookie chỉ chứa session identifier

Mô hình thông dụng và dễ kiểm soát là lưu một identifier ngẫu nhiên trong cookie, còn dữ liệu phiên nằm ở server:

~~~text
Browser
  |
  | Cookie: session_id = random opaque value
  v
Application
  |
  | Validate session identifier
  v
Session store
  |
  +--> user identity
  +--> authentication state
  +--> expiry and revocation state
  +--> minimal server-side session data
~~~

Session identifier nên được tạo bằng cryptographically secure random generator, có đủ entropy, không chứa thông tin người dùng hoặc quyền hạn có thể suy ra. Server tra cứu session, kiểm tra trạng thái, expiry, revocation và quyền hiện tại.

Ví dụ cookie:

~~~http
Set-Cookie: __Host-session=OPAQUE_RANDOM_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Prefix **__Host-** được browser hỗ trợ yêu cầu cookie phải có **Secure**, **Path=/** và không có **Domain**. Điều này giúp cookie bị giới hạn host hiện tại thay vì chia sẻ cho subdomain. Cần xác minh browser mục tiêu hỗ trợ prefix và không cấu hình thuộc tính mâu thuẫn.

Ưu điểm của session identifier:

- Cookie nhỏ, ít overhead.
- Dữ liệu nhạy cảm ở server, không phải gửi qua mỗi request.
- Có thể thu hồi session ngay ở server.
- Thay đổi schema session không cần giữ JSON cookie cũ ở browser.
- Có thể áp dụng quyền và trạng thái mới tại mỗi request.
- Giảm rủi ro client sửa field trong session.

Identifier vẫn là bearer credential: ai có được giá trị hợp lệ có thể thử sử dụng nó. Vì vậy cần bảo vệ cookie bằng TLS, Secure, HttpOnly, SameSite, expiry phù hợp, rotation khi đăng nhập hoặc thay đổi quyền và biện pháp chống session fixation.

## 6. Nếu cần stateless cookie, dùng cơ chế chuyên dụng

Có trường hợp kiến trúc cần lưu một lượng nhỏ state phía client để giảm lookup server-side. Khi đó, dùng cookie session hoặc token format được framework/thư viện hỗ trợ và thiết kế cho mục đích này. Không tự serialize mọi object thành cookie.

Một cơ chế stateless cookie đúng cần xác định:

- Schema cố định, chỉ gồm field tối thiểu.
- Version để quản lý thay đổi định dạng.
- Chữ ký hoặc authenticated encryption để bảo vệ nội dung.
- Thời hạn ngắn và kiểm tra expiry.
- Issuer, audience hoặc application binding nếu định dạng hỗ trợ.
- Key rotation và cách xử lý cookie được ký bằng key cũ.
- Cách thu hồi hoặc vô hiệu hóa cookie trước expiry khi cần.
- Giới hạn kích thước payload.
- Kiểm tra schema sau khi xác minh mật mã.
- Quy tắc xử lý replay và dữ liệu cũ.

Chữ ký bảo vệ tính toàn vẹn và nguồn gốc theo key; nó không che giấu nội dung. Người có cookie vẫn có thể đọc payload nếu chỉ ký. Nếu dữ liệu cần bí mật, cần authenticated encryption được triển khai bằng thư viện phù hợp, quản lý nonce/key đúng cách và tránh tự thiết kế thuật toán.

Mã hóa cũng không giải quyết mọi vấn đề. Cookie đã mã hóa vẫn được gửi tự động, vẫn chiếm header, vẫn có thể bị replay cho tới khi hết hạn hoặc bị thu hồi, và vẫn cần kiểm tra schema/authorization sau khi giải mã.

Không đặt mật khẩu, API key, refresh token không cần thiết, dữ liệu thanh toán, thông tin định danh nhạy cảm hoặc quyền quản trị trong JSON cookie chỉ vì cookie được ký hay mã hóa. Hãy cân nhắc session server-side hoặc cơ chế credential chuyên dụng.

## 7. Chữ ký, mã hóa và xác thực không giống nhau

Các thuật ngữ này thường bị nhầm lẫn:

| Cơ chế | Bảo vệ điều gì | Không tự giải quyết |
|---|---|---|
| Encoding (URL/base64) | Biểu diễn byte hoặc ký tự trong định dạng truyền | Không bảo vệ bí mật hoặc chống sửa đổi |
| HMAC/signature | Phát hiện thay đổi và xác minh dữ liệu được tạo bởi bên giữ key | Không che nội dung, không ngăn replay |
| Authenticated encryption (AEAD) | Bí mật và toàn vẹn trong cùng một cơ chế | Không tự cấp quyền, không thu hồi token cũ, không giới hạn replay |
| HttpOnly | Ngăn JavaScript thông thường đọc cookie | Không chống CSRF, không chống client tự sửa request |
| Secure | Hạn chế gửi cookie qua kết nối không bảo mật | Không xác minh payload |
| SameSite | Hạn chế một số request cross-site mang cookie | Không thay thế mọi CSRF defense hoặc authorization |

Base64 hoặc base64url chỉ là encoding. Không dùng nó như encryption. Một payload JSON base64 có thể dễ dàng được giải mã bởi người nhận cookie.

Một chữ ký hợp lệ chỉ cho biết payload không bị sửa kể từ lúc được ký bằng key tin cậy. Nó không chứng minh rằng người dùng hiện tại còn được phép thực hiện hành động. Server vẫn cần kiểm tra trạng thái tài khoản, quyền và các điều kiện nghiệp vụ có thể thay đổi.

## 8. Cookie attributes và phạm vi gửi

Các thuộc tính cookie kiểm soát browser lưu và gửi cookie. Chúng cần được đặt theo mục đích của từng cookie:

| Attribute | Mục đích | Lưu ý |
|---|---|---|
| Secure | Chỉ gửi qua HTTPS | Dùng cho cookie session và dữ liệu xác thực |
| HttpOnly | Không cho JavaScript thông thường đọc cookie | Giảm khả năng đánh cắp qua một số XSS path; không ngăn request tự động mang cookie |
| SameSite | Kiểm soát gửi cookie trong một số ngữ cảnh cross-site | Chọn Lax, Strict hoặc None theo flow; None cần Secure |
| Path | Giới hạn URL path mà browser gửi cookie | Không phải ranh giới bảo mật giữa ứng dụng cùng origin |
| Domain | Mở rộng cookie tới domain và subdomain phù hợp | Không đặt nếu không cần chia sẻ subdomain |
| Expires / Max-Age | Thời hạn lưu cookie | Chọn lifetime ngắn và xóa khi logout/thu hồi |
| Priority | Gợi ý browser khi phải loại cookie do quota | Không dùng thay quản lý số lượng/kích thước |
| Partitioned | Cookie được phân vùng theo top-level site trong môi trường hỗ trợ | Chỉ dùng khi sản phẩm cần third-party embedded state và đã đánh giá tương thích |

Không đặt Domain rộng như .example.test chỉ để tiện dùng chung giữa mọi subdomain. Subdomain có thể có mức tin cậy khác nhau; chia sẻ cookie mở rộng phạm vi credential. Path cũng không nên được xem là sandbox bảo mật cho các ứng dụng khác nhau cùng host.

SameSite cần được lựa chọn dựa trên luồng đăng nhập, callback và tích hợp cross-site. Nếu cookie cần SameSite=None, phải dùng Secure và có CSRF defense phù hợp. Không mặc định rằng SameSite một mình đủ bảo vệ mọi endpoint.

## 9. Cookie và CSRF

Browser tự động gửi cookie phù hợp với request. Hành vi này làm cookie thuận tiện cho session, nhưng cũng tạo rủi ro Cross-Site Request Forgery (CSRF): một trang khác có thể khiến browser của người dùng gửi request tới website đích kèm cookie, tùy method, SameSite và browser policy.

Biện pháp thường dùng:

- Đặt SameSite phù hợp, thường Lax hoặc Strict nếu flow cho phép.
- Dùng CSRF token cho thao tác thay đổi trạng thái khi cần.
- Kiểm tra Origin hoặc Referer theo chính sách đáng tin cậy khi phù hợp.
- Không dùng GET cho hành động thay đổi dữ liệu.
- Kiểm tra authorization ở server cho mọi thao tác.
- Không coi HttpOnly là CSRF defense; nó kiểm soát quyền đọc cookie từ script.

Nếu cookie chứa JSON với một field như isAdmin hoặc transferApproved, CSRF và tampering trở thành vấn đề nghiêm trọng hơn. Không đưa quyết định quyền hạn vào payload client-side rồi tin nó chỉ vì đã parse hoặc encode.

## 10. Cookie, XSS và lưu trữ phía client khác

HttpOnly giúp bảo vệ cookie khỏi việc đọc trực tiếp qua JavaScript, nhưng XSS vẫn có thể thực hiện hành động dưới quyền phiên hiện tại bằng cách gửi request từ trang đã bị kiểm soát. Vì vậy, HttpOnly không làm cho mọi dữ liệu trong cookie trở nên an toàn hoặc loại bỏ nhu cầu ngăn XSS.

So sánh các nơi lưu state:

| Nơi lưu | Phù hợp | Rủi ro/chú ý |
|---|---|---|
| Cookie nhỏ | Session identifier, preference ngắn cần gửi tự động | Gửi theo domain/path; cần Secure/HttpOnly/SameSite và giới hạn size |
| Server-side session store | Session state, quyền và dữ liệu nhạy cảm cần thu hồi | Cần storage, expiry, scaling và invalidation |
| localStorage | Preference phía client không cần gửi tự động | JavaScript cùng origin có thể đọc; XSS có thể lấy dữ liệu |
| sessionStorage | State giao diện theo tab/session | JavaScript có thể đọc; không dùng làm secret store |
| IndexedDB | Dữ liệu client-side có cấu trúc và dung lượng lớn hơn | Không tự an toàn trước XSS hoặc thiết bị bị kiểm soát |
| API request body | JSON document hoặc state phức tạp gửi khi cần | Cần authentication, authorization, validation và size limit |

Không chuyển JSON lớn từ cookie sang localStorage rồi mặc định an toàn. Hãy chọn nơi lưu theo mục đích, độ nhạy cảm, vòng đời và việc dữ liệu có cần được gửi tới server tự động hay không.

## 11. Nếu chỉ cần preference nhỏ

Một số preference nhỏ như ngôn ngữ giao diện hoặc chế độ hiển thị có thể được lưu ở client. Nếu dùng cookie, ưu tiên giá trị đơn giản và có allowlist thay vì một object JSON mở rộng.

Ví dụ:

~~~http
Set-Cookie: ui_lang=vi; Path=/; Secure; SameSite=Lax; Max-Age=2592000
~~~

Server vẫn phải kiểm tra giá trị với tập ngôn ngữ được hỗ trợ. Không sử dụng preference cookie để quyết định quyền truy cập, giá trị giao dịch hoặc cấu hình bảo mật.

Nếu preference không cần gửi tự động trong mọi request, localStorage hoặc IndexedDB có thể phù hợp hơn, nhưng dữ liệu đó có thể bị JavaScript cùng origin đọc và sửa. Không lưu secret hoặc session credential trong các kho này. Với preference không quan trọng, coi mọi giá trị client-side là input không tin cậy và validate trước khi sử dụng.

Nếu nhiều preference cần gửi cùng lúc, cân nhắc API profile/preferences với JSON body và lưu server-side. Khi đó, ứng dụng có thể kiểm tra schema, quyền sở hữu, version và audit thay đổi mà không tăng header cho mọi request.

## 12. Đọc và parse cookie an toàn

Server không nên tự parse header Cookie bằng cách split chuỗi một cách tùy tiện nếu framework đã có parser được duy trì. Cookie syntax có quy tắc riêng và nhiều cookie có thể xuất hiện trong cùng header.

Những điều cần kiểm soát:

- Xác định rõ cookie name được ứng dụng sử dụng.
- Xử lý trường hợp cookie không có hoặc giá trị rỗng.
- Không giả định cookie xuất hiện đúng một lần; xử lý duplicate name theo chính sách rõ ràng.
- Không ghép các cookie cùng tên từ path/domain khác nhau thành một JSON object.
- Không decode URL/base64 nhiều lần hoặc theo thứ tự không xác định.
- Giới hạn chiều dài trước khi parse.
- Nếu payload có chữ ký, xác minh chữ ký trước khi tin hoặc sử dụng field.
- Sau khi xác minh, vẫn parse theo schema cố định và validate từng field.
- Không log nguyên cookie header, session ID hoặc token.

Nếu hệ thống nhận hai cookie cùng tên nhưng khác path, các thành phần có thể chọn giá trị khác nhau. Tránh để reverse proxy, framework và ứng dụng tự diễn giải theo cách không thống nhất. Dùng tên cookie riêng cho từng mục đích và cấu hình Domain/Path rõ ràng.

Không dùng JSON.parse trên cookie thô trước khi kiểm tra giới hạn kích thước và encoding. Nếu cookie không parse được, xử lý như dữ liệu không hợp lệ: bỏ qua hoặc yêu cầu tạo session mới theo chính sách, không fallback sang tin payload một phần.

## 13. Schema evolution và cookie cũ

Cookie có thể tồn tại sau khi người dùng đóng tab hoặc khởi động lại browser, tùy expiry. Khi ứng dụng đổi schema, cookie cũ vẫn có thể được gửi tới server mới.

Nếu dùng một cơ chế stateless cookie được framework quản lý:

- Có field version rõ ràng.
- Chỉ hỗ trợ một số version cần thiết.
- Có expiry và key rotation.
- Từ chối payload thiếu field bắt buộc hoặc có kiểu sai.
- Có chiến lược vô hiệu hóa cookie cũ.
- Không tự động map field cũ sang quyền mới nếu chưa review.
- Giữ payload nhỏ và không chứa dữ liệu nhạy cảm không cần thiết.

Với server-side session, có thể lưu version hoặc migrate session record ở server. Khi deploy schema mới, cân nhắc xóa hoặc tái tạo session nếu không thể migrate an toàn.

Không kéo dài thời hạn cookie chỉ để tránh người dùng phải đăng nhập lại khi payload đã lỗi thời. Quyết định expiry phải cân bằng trải nghiệm với rủi ro credential bị mất hoặc đánh cắp.

## 14. Kiểm thử cookie và request header

Bộ test nên xác nhận browser và server xử lý cookie theo hợp đồng.

| Nhóm test | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| Cookie size | Giá trị ở dưới và vượt ngưỡng ứng dụng/hạ tầng | Cookie vượt giới hạn bị từ chối có kiểm soát; không làm hỏng request khác |
| Header budget | Nhiều cookie cùng các header khác | Tổng request header nằm trong giới hạn từng hop |
| Tampering | Sửa field trong cookie stateless | Chữ ký/AEAD thất bại; server không tin dữ liệu |
| Expiry | Cookie hết hạn hoặc session bị revoke | Request không được xác thực bằng session cũ |
| Duplicate name | Hai cookie cùng tên khác scope | Hành vi được xử lý rõ, không chọn ngẫu nhiên |
| Schema version | Cookie version cũ, field thiếu hoặc kiểu sai | Migration/từ chối theo chính sách |
| Attributes | Set-Cookie có Secure, HttpOnly, SameSite và scope | Browser lưu/gửi theo cấu hình mong đợi |
| CSRF | Request cross-site với cookie | CSRF defense thực thi đúng |
| XSS exposure | Script thử đọc document.cookie | Cookie HttpOnly không xuất hiện trong document.cookie |
| Logging | Request có session cookie | Log không chứa giá trị cookie hoặc token |
| Revocation | Logout hoặc thu hồi session | Session identifier cũ không còn được chấp nhận |
| Cross-browser | Browser mục tiêu | Attributes và giới hạn được xác minh theo ma trận hỗ trợ |

Có thể kiểm tra header response:

~~~javascript
const setCookie = response.headers.get("set-cookie");

assert(setCookie.includes("Secure"));
assert(setCookie.includes("HttpOnly"));
assert(setCookie.includes("SameSite=Lax"));
~~~

Trong browser automation, một số API không cho phép đọc **Set-Cookie** từ JavaScript do đây là forbidden response header. Kiểm tra cookie bằng browser context/cookie store hoặc qua response inspection ở tầng automation phù hợp, không viết test phụ thuộc vào fetch client-side đọc được header này.

### Kiểm tra cookie không bị gửi tới nơi không cần thiết

Dùng browser automation để kiểm tra request headers của các endpoint:

- Cookie session được gửi tới host/path dự kiến.
- Cookie không bị chia sẻ sang subdomain ngoài phạm vi.
- Cookie có Secure không được gửi qua HTTP.
- Cookie HttpOnly không xuất hiện qua document.cookie.
- Cookie preference không cần thiết không bị gửi tới endpoint tài nguyên tĩnh nếu có thể thu hẹp Path/Domain hoặc dùng storage phía client.

Kiểm thử bằng browser thật hoặc browser automation để xác nhận behavior; chỉ kiểm tra chuỗi Set-Cookie không đủ chứng minh browser đã lưu và gửi cookie như mong đợi.

## 15. Logging, privacy và xử lý sự cố

Cookie có thể chứa session credential hoặc dữ liệu liên kết người dùng. Ghi nguyên header Cookie hoặc Set-Cookie vào access log, error log, tracing span hay analytics có thể làm lộ phiên đăng nhập.

Thực hành phù hợp:

- Redact cookie header ở reverse proxy, application logger và tracing agent.
- Không ghi session ID, token hoặc JSON cookie nguyên vẹn.
- Nếu cần correlation, dùng request ID hoặc một identifier nội bộ không phải bearer credential.
- Giới hạn quyền truy cập và retention của log.
- Khi nghi ngờ lộ cookie session, thu hồi session, rotate credential/key phù hợp và điều tra phạm vi.
- Không gửi cookie qua URL query string; URL có thể bị lưu trong history, referrer, analytics và log.

Nếu cookie JSON chứa thông tin cá nhân, việc gửi tự động trên nhiều request còn làm tăng số nơi dữ liệu được xử lý. Giảm thiểu dữ liệu trong cookie giúp giảm rủi ro privacy và đơn giản hóa kiểm soát log.

## 16. Lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Lưu toàn bộ user object thành JSON cookie | Header lớn, lộ field nội bộ và khó thu hồi | Dùng session ID opaque; giữ state ở server |
| Base64 JSON rồi coi là bí mật | Bất kỳ ai có cookie đều có thể decode | Không lưu secret; nếu cần bí mật dùng AEAD/framework |
| Ký cookie nhưng không kiểm tra expiry | Cookie cũ có thể replay | Expiry ngắn, revocation/version và replay policy |
| Chỉ dùng HttpOnly để chống CSRF | Browser vẫn tự gửi cookie | SameSite, CSRF token và kiểm tra Origin theo flow |
| Dùng Domain rộng cho mọi subdomain | Mở rộng phạm vi credential | Bỏ Domain nếu không cần; dùng host-only cookie |
| Cookie quá lớn rồi chia nhiều cookie | Tăng header overhead và phức tạp đồng bộ | Dùng API body hoặc server-side store |
| Parse JSON trước khi giới hạn size | Tốn CPU/memory với cookie bất thường | Giới hạn length và validate encoding trước |
| Tin cookie vì nó đến từ browser | Client có thể tự tạo request/cookie | Xác thực integrity và authorization server-side |
| Log toàn bộ Cookie header | Rò rỉ session credential | Redact tại mọi tầng |
| Dùng cookie cho dữ liệu giao dịch | Replay/tampering và trạng thái cũ | Lưu server-side, xác minh nghiệp vụ tại thời điểm thao tác |

## 17. Quy trình thiết kế và checklist

Quy trình đề xuất:

1. Liệt kê dữ liệu cần duy trì giữa các request và xác định dữ liệu nào thực sự cần gửi tự động.
2. Chọn cookie nhỏ cho session identifier hoặc preference ngắn; không serialize object tùy ý.
3. Lưu session state, quyền và dữ liệu nhạy cảm ở server-side store.
4. Nếu stateless cookie là yêu cầu kiến trúc, dùng framework/library chuyên dụng với schema tối thiểu, integrity/confidentiality phù hợp, expiry và key rotation.
5. Đặt Secure, HttpOnly, SameSite, Path, Domain và expiry theo threat model.
6. Kiểm tra CSRF, XSS, session fixation, replay và revocation.
7. Giới hạn kích thước cookie và tổng request headers qua mọi hop.
8. Parse cookie bằng thư viện/framework, xử lý duplicate names và version rõ ràng.
9. Redact cookie khỏi log, tracing và analytics.
10. Kiểm thử browser lưu/gửi cookie, tampering, expiry, scope, header size và logout/revocation.

Checklist:

- [ ] Cookie chỉ chứa session identifier hoặc state ngắn có mục đích rõ ràng.
- [ ] Không lưu JSON tùy ý hoặc toàn bộ user/session object trong cookie.
- [ ] Không coi URL encoding hoặc base64 là mã hóa/bảo vệ toàn vẹn.
- [ ] Session ID được tạo ngẫu nhiên bằng CSPRNG và không chứa thông tin nhạy cảm.
- [ ] Session state và quyền quan trọng được xác minh ở server.
- [ ] Stateless cookie dùng cơ chế framework/library được duy trì, schema tối thiểu và version rõ.
- [ ] Chữ ký được hiểu là integrity, không phải confidentiality; AEAD được dùng nếu cần bí mật.
- [ ] Có expiry, key rotation và cách thu hồi hoặc vô hiệu hóa dữ liệu cũ.
- [ ] Cookie có Secure, HttpOnly, SameSite và scope phù hợp.
- [ ] Domain không được mở rộng tới subdomain nếu không cần.
- [ ] Có CSRF defense phù hợp; HttpOnly không bị nhầm là CSRF protection.
- [ ] Kích thước từng cookie và tổng request headers nằm trong ngân sách.
- [ ] Duplicate cookie names và schema cũ được xử lý nhất quán.
- [ ] Cookie/token không xuất hiện trong log, trace hoặc URL.
- [ ] Có browser tests cho scope, attributes, tampering, expiry, revocation và header limits.

Cookie được thiết kế để mang một lượng nhỏ trạng thái theo request, không phải để vận chuyển JSON tùy ý. Dùng session identifier ngẫu nhiên và lưu state quan trọng ở server là lựa chọn mặc định dễ thu hồi, giảm overhead và giữ quyền kiểm soát. Chỉ dùng stateless cookie khi có yêu cầu rõ ràng, payload tối thiểu và cơ chế framework bảo vệ integrity hoặc confidentiality; dù vậy vẫn phải validate, giới hạn kích thước, chống CSRF và kiểm thử hành vi browser.
