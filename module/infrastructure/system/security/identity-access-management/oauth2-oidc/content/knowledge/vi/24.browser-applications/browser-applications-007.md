# CORS khác kiểm soát ủy quyền và khác CSRF

Ứng dụng trình duyệt thường gọi API ở một origin khác với origin phục vụ giao diện. Ví dụ, trang web chạy tại `https://app.example.com` cần đọc dữ liệu từ `https://api.example.com`. Trình duyệt áp dụng Same-Origin Policy và cơ chế Cross-Origin Resource Sharing (CORS) để kiểm soát việc mã JavaScript của một origin có được đọc phản hồi từ origin khác hay không.

CORS thường bị nhầm với xác thực, phân quyền hoặc phòng chống Cross-Site Request Forgery (CSRF). Ba cơ chế giải quyết ba câu hỏi khác nhau:

- **CORS:** Trình duyệt có cho phép mã JavaScript ở origin gọi đọc phản hồi cross-origin hay không?
- **Authorization:** Máy chủ có cho phép chủ thể thực hiện hành động trên tài nguyên cụ thể hay không?
- **CSRF protection:** Máy chủ có đủ cơ sở tin rằng yêu cầu dùng thông tin xác thực tự động được trình duyệt gửi kèm thực sự xuất phát từ ý định hợp lệ của người dùng hay không?

Hiểu đúng ranh giới này giúp thiết kế API an toàn cho ứng dụng web sử dụng OAuth 2.0 và OpenID Connect (OIDC), đồng thời tránh dựa vào CORS như một lớp bảo vệ quyền truy cập.

Sau bài học, người học có thể:

- Giải thích Same-Origin Policy và vai trò của CORS trong trình duyệt.
- Mô tả simple request, preflight request và các header CORS thường gặp.
- Phân biệt CORS với xác thực và authorization ở phía máy chủ.
- Giải thích vì sao CORS không tự ngăn CSRF.
- Chọn biện pháp phù hợp cho API dùng cookie phiên hoặc bearer access token.
- Nhận diện cấu hình CORS quá rộng và các lỗi triển khai thường gặp.

## 1. Origin và Same-Origin Policy

Một **origin** được xác định bởi bộ ba:

1. Scheme, ví dụ `https`.
2. Host, ví dụ `app.example.com`.
3. Port, ví dụ `443`.

Hai URL có cùng origin khi cả ba thành phần này giống nhau. Vì vậy:

| URL thứ nhất | URL thứ hai | Cùng origin? | Lý do |
|---|---|---:|---|
| `https://app.example.com/home` | `https://app.example.com/api` | Có | Khác path nhưng cùng scheme, host, port |
| `https://app.example.com` | `http://app.example.com` | Không | Khác scheme |
| `https://app.example.com` | `https://api.example.com` | Không | Khác host |
| `https://app.example.com` | `https://app.example.com:8443` | Không | Khác port |

Same-Origin Policy (SOP) là nhóm quy tắc của trình duyệt giới hạn cách tài liệu hoặc script từ một origin tương tác với tài nguyên ở origin khác. Với các yêu cầu fetch hoặc XMLHttpRequest, SOP thường ngăn script đọc phản hồi cross-origin nếu máy chủ đích không cho phép thông qua CORS.

SOP không có nghĩa là trình duyệt không bao giờ gửi yêu cầu cross-origin. Trình duyệt vẫn có thể gửi một số loại yêu cầu, tải tài nguyên hoặc điều hướng theo các quy tắc tương ứng. Điểm quan trọng là quyền gửi yêu cầu và quyền đọc phản hồi là hai việc khác nhau.

CORS là cơ chế máy chủ đích dùng các HTTP response header để nói với trình duyệt origin nào được phép đọc phản hồi. Trình duyệt kiểm tra các header đó và quyết định có cung cấp phản hồi cho JavaScript hay không.

CORS không phải tường lửa mạng và cũng không phải cơ chế xác minh danh tính. Một chương trình chạy ngoài trình duyệt như curl, ứng dụng di động hoặc dịch vụ backend có thể gửi HTTP request mà không thực thi chính sách CORS của trình duyệt. Vì thế, API luôn phải tự xác thực và phân quyền mọi yêu cầu cần bảo vệ.

## 2. CORS hoạt động như thế nào?

Trình duyệt thêm header `Origin` vào yêu cầu cross-origin thuộc phạm vi CORS. Ví dụ:

~~~http
GET /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json
~~~

Máy chủ có thể trả về:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Content-Type: application/json
Vary: Origin

{"displayName":"An"}
~~~

Trình duyệt thấy origin trong `Access-Control-Allow-Origin` khớp với origin của trang gọi API nên cho phép JavaScript đọc phản hồi. Nếu header bị thiếu hoặc không hợp lệ, trình duyệt chặn việc cung cấp phản hồi cho script và hiển thị lỗi CORS trong công cụ phát triển.

Phản hồi HTTP vẫn có thể đã được máy chủ tạo ra. Lỗi CORS ở phía trình duyệt không chứng minh rằng request chưa tới máy chủ hoặc chưa gây ra thay đổi dữ liệu.

### 2.1. Simple request

Một số request cross-origin có thể được gửi mà không cần preflight. Nhóm thường được gọi là **simple request** trong cách diễn giải phổ biến về CORS. Các điều kiện liên quan gồm phương thức GET, HEAD hoặc POST và tập header, giá trị Content-Type được phép theo quy tắc CORS.

Ví dụ, một form HTML gửi POST với Content-Type `application/x-www-form-urlencoded` có thể tạo yêu cầu cross-origin mà không cần preflight. Một request fetch dùng POST với Content-Type `application/json` thường không thuộc nhóm đơn giản vì media type này không nằm trong danh sách safelisted.

Với simple request, trình duyệt gửi request trước. Sau đó nó kiểm tra response header CORS để quyết định script có được đọc phản hồi hay không. Nếu response không đạt yêu cầu, script không đọc được nội dung nhưng máy chủ vẫn có thể đã xử lý request.

### 2.2. Preflight request

Nếu request dùng phương thức hoặc header không thuộc danh sách được cho phép đơn giản, trình duyệt thường gửi một request kiểm tra trước gọi là **preflight**. Preflight dùng phương thức OPTIONS và mô tả phương thức, header mà request thật dự định sử dụng.

Ví dụ, trang web muốn gửi PUT kèm Authorization và Content-Type application/json:

~~~http
OPTIONS /orders/42 HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: authorization, content-type
~~~

Máy chủ có thể cho phép:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Khi preflight thành công, trình duyệt mới gửi request PUT thật. Nếu preflight thất bại, trình duyệt không gửi request thật đó. Điều này áp dụng cho request cần preflight; nó không biến CORS thành biện pháp CSRF tổng quát, vì simple request vẫn có thể được gửi.

Preflight thường không mang cookie xác thực của request thật. Vì vậy, endpoint OPTIONS cần được xử lý sao cho trình duyệt có thể nhận được câu trả lời CORS mà không buộc phải có phiên đăng nhập như request nghiệp vụ. Việc cho phép preflight không có nghĩa là cho phép thao tác PUT thực tế; request thật vẫn phải được xác thực và phân quyền.

### 2.3. Các header CORS thường gặp

| Header | Vai trò |
|---|---|
| `Origin` | Origin của trang khởi tạo request, do trình duyệt gửi |
| `Access-Control-Allow-Origin` | Origin được phép đọc phản hồi, hoặc dấu * trong trường hợp phù hợp |
| `Access-Control-Allow-Methods` | Các phương thức được phép trong CORS, đặc biệt dùng để trả lời preflight |
| `Access-Control-Allow-Headers` | Các request header mà trình duyệt được phép gửi trong request cần preflight |
| `Access-Control-Expose-Headers` | Các response header bổ sung mà JavaScript được phép đọc |
| `Access-Control-Allow-Credentials` | Cho phép request CORS có credentials theo quy tắc của trình duyệt |
| `Access-Control-Max-Age` | Thời gian trình duyệt có thể cache kết quả preflight |
| `Vary: Origin` | Báo cho cache rằng phản hồi có thể thay đổi theo Origin |

Một số header response như Content-Type có thể được JavaScript đọc theo mặc định. Header tùy chỉnh, chẳng hạn X-Request-Id, thường cần được nêu trong `Access-Control-Expose-Headers` nếu script cần đọc giá trị.

Header `Authorization` là request header cần được cho phép rõ ràng trong `Access-Control-Allow-Headers` khi request đi qua preflight. Không dựa vào wildcard để ngầm cho phép header nhạy cảm này.

## 3. CORS không phải authorization

Authorization là quyết định bảo mật ở phía máy chủ. Máy chủ cần xác định chủ thể, quyền được cấp và phạm vi tài nguyên mà chủ thể được phép thao tác.

Ví dụ, một API quản lý đơn hàng có thể nhận access token hợp lệ. Sau khi xác minh token, API vẫn phải kiểm tra:

- Token có được phát hành bởi issuer đáng tin cậy và dành cho API này không?
- Token có scope cần thiết, ví dụ `orders:read`, không?
- Chủ thể có quyền truy cập đơn hàng cụ thể không?
- Đơn hàng có thuộc tenant mà chủ thể được phép truy cập không?
- Trạng thái tài khoản, membership hoặc quyền hiện tại có cho phép thao tác không?

CORS không trả lời bất kỳ câu hỏi phân quyền nghiệp vụ nào. Nó chỉ điều khiển trình duyệt có cung cấp response cho script cross-origin hay không.

### 3.1. Hai kiểm tra độc lập

Một request có thể:

- Được CORS cho phép nhưng bị API từ chối với 401 vì thiếu hoặc sai access token.
- Được CORS cho phép nhưng bị API từ chối với 403 vì token không có quyền.
- Có token và quyền hợp lệ nhưng vẫn không đọc được response từ JavaScript nếu cấu hình CORS không cho phép origin.
- Được gửi tới API và gây thay đổi dữ liệu, trong khi JavaScript ở origin gọi không đọc được response.

Do đó, response header CORS không thể thay thế middleware xác thực, chính sách authorization hoặc kiểm tra quyền trên từng đối tượng.

### 3.2. Cấu hình CORS theo nguyên tắc tối thiểu

Một cấu hình hợp lý thường có các đặc điểm:

- Chỉ cho phép origin thực sự cần gọi API, theo danh sách rõ ràng.
- Chỉ cho phép phương thức cần thiết cho từng nhóm endpoint.
- Chỉ cho phép request header cần thiết, ví dụ Content-Type và Authorization nếu ứng dụng sử dụng bearer token.
- Chỉ expose các response header mà client thực sự cần đọc.
- Chỉ bật credentials cho origin được tin cậy và có nhu cầu sử dụng cookie hoặc thông tin xác thực tự động.
- Tránh phản chiếu mọi giá trị Origin mà không kiểm tra.
- Khi response thay đổi theo Origin, phát `Vary: Origin` để cache không dùng nhầm phản hồi giữa các origin.

Không nên dùng `Access-Control-Allow-Origin: *` cho endpoint trả dữ liệu riêng tư dựa trên cookie phiên. Wildcard không hợp lệ cho phản hồi CORS có credentials. Với request có credentials, máy chủ phải trả origin cụ thể và `Access-Control-Allow-Credentials: true`.

Nếu máy chủ cho phép origin động từ allowlist, hãy so khớp origin theo giá trị chuẩn hóa gồm scheme, host và port. Không dùng phép kiểm tra chuỗi con kiểu “domain có chứa example.com”, vì các tên miền giả có thể được tạo để vượt qua kiểm tra ngây thơ.

## 4. CORS không tự ngăn CSRF

CSRF xảy ra khi trình duyệt của người dùng gửi một request tới ứng dụng mà người dùng đã đăng nhập, đồng thời tự động đính kèm thông tin xác thực như cookie phiên. Kẻ tấn công dụ người dùng mở một trang khác, từ đó trang này khởi tạo request tới ứng dụng mục tiêu.

Ví dụ, người dùng đang đăng nhập vào `bank.example`. Trình duyệt lưu cookie phiên. Một trang độc hại có thể tạo form gửi yêu cầu chuyển tiền tới bank.example. Nếu cookie được tự động gửi và máy chủ không có biện pháp chống CSRF, máy chủ có thể xử lý hành động đó.

SOP và CORS thường ngăn trang độc hại đọc phản hồi nhạy cảm. Nhưng chúng không nhất thiết ngăn form gửi request. Nếu endpoint thực hiện thay đổi trạng thái chỉ dựa vào cookie phiên, request có thể được xử lý dù script tấn công không đọc được response.

Đó là lý do CORS và CSRF giải quyết hai vấn đề khác nhau:

- CORS điều khiển quyền đọc phản hồi cross-origin của JavaScript.
- CSRF protection xác minh nguồn gốc hoặc ý định của request trước khi chấp nhận hành động dựa trên thông tin xác thực tự động.

### 4.1. Ví dụ về một request CSRF

Giả sử ứng dụng có endpoint thay đổi email:

~~~html
<form action="https://account.example/change-email" method="POST">
  <input name="email" value="attacker@example.net">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

Nếu người dùng đang có cookie phiên hợp lệ và cookie được gửi kèm request, endpoint có thể nhận request này. Trang tấn công không cần đọc response để tạo ra tác động.

Việc thêm CORS header để chỉ cho phép `https://app.example.com` đọc response không tự ngăn form ở trang độc hại gửi request POST đơn giản. Máy chủ cần kiểm tra CSRF và quyền của phiên trước khi thay đổi email.

### 4.2. Những biện pháp chống CSRF

**CSRF token:** Máy chủ tạo token khó đoán, gắn với phiên hoặc ngữ cảnh bảo mật và yêu cầu client gửi lại trong request thay đổi trạng thái. Máy chủ xác minh token trước khi xử lý. Kẻ tấn công ở origin khác thường không đọc được token từ trang hợp lệ do SOP.

**SameSite cookie:** Thuộc tính SameSite giới hạn việc trình duyệt gửi cookie trong một số ngữ cảnh cross-site. `Strict` hạn chế mạnh hơn; `Lax` cho phép một số điều hướng cấp cao; `None` cho phép gửi cross-site và yêu cầu `Secure`. SameSite là lớp phòng vệ hữu ích, nhưng cần hiểu hành vi trình duyệt và luồng đăng nhập/điều hướng của ứng dụng. Không nên coi nó là biện pháp duy nhất cho mọi hệ thống.

**Kiểm tra Origin hoặc Referer:** Với request thay đổi trạng thái, máy chủ có thể xác minh Origin hoặc Referer thuộc origin hợp lệ. Chính sách cần xử lý rõ trường hợp header bị thiếu và các proxy trung gian; không chấp nhận giá trị do client tự khai báo trong một header tùy chỉnh thay cho Origin do trình duyệt quản lý.

**Fetch Metadata:** Các header như `Sec-Fetch-Site`, `Sec-Fetch-Mode` và `Sec-Fetch-Dest` cung cấp tín hiệu về ngữ cảnh request do trình duyệt gửi. Máy chủ có thể dùng chúng để từ chối các request cross-site không mong đợi, kết hợp với CSRF token và kiểm tra Origin.

**Kiểm soát phương thức và nội dung:** Không thực hiện thay đổi trạng thái bằng GET. Với endpoint nhạy cảm, chỉ nhận các phương thức và kiểu nội dung đã quy định. Việc yêu cầu custom header có thể khiến trình duyệt gửi preflight, nhưng đây chỉ là lớp bổ sung và phải kết hợp kiểm tra server-side.

Các biện pháp nên được kết hợp theo mô hình xác thực và mức độ rủi ro. CSRF token vẫn là lựa chọn phổ biến cho ứng dụng dùng cookie phiên; SameSite, kiểm tra Origin và Fetch Metadata giúp tăng thêm khả năng phòng vệ.

## 5. Cookie phiên và bearer token trong ứng dụng trình duyệt

Cách ứng dụng mang thông tin xác thực ảnh hưởng trực tiếp tới nguy cơ CSRF.

### 5.1. Xác thực bằng cookie phiên

Trình duyệt tự động gửi cookie phù hợp với domain, path, thuộc tính Secure, SameSite và các điều kiện khác. Vì cookie có thể được gửi tự động trong request cross-site, ứng dụng dùng cookie phiên cần thiết kế CSRF protection cho các hành động thay đổi trạng thái.

Cookie phiên nên được cấu hình an toàn, thường gồm:

- `Secure` để chỉ gửi qua kết nối HTTPS.
- `HttpOnly` để JavaScript không đọc trực tiếp cookie phiên.
- `SameSite` theo nhu cầu của luồng ứng dụng.
- `Path` và `Domain` đủ hẹp cho phạm vi sử dụng.

Các thuộc tính này giảm một số nguy cơ nhưng không thay thế kiểm tra quyền trên máy chủ. HttpOnly cũng không ngăn mã JavaScript bị XSS thực hiện request thay người dùng trong cùng origin.

### 5.2. Gửi bearer access token trong Authorization header

Một SPA có thể gửi access token trong header:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Origin: https://app.example.com
~~~

Header Authorization do JavaScript chủ động đặt thường khiến request cần preflight. Trình duyệt không tự thêm bearer token được lưu trong biến JavaScript vào một form cross-site thông thường như cách nó tự gửi cookie phiên. Điều này làm giảm nguy cơ CSRF theo mô hình bearer token thuần.

Tuy nhiên, mô hình này vẫn có rủi ro khác:

- Nếu token được lưu trong nơi JavaScript có thể đọc, XSS có thể đánh cắp token.
- Nếu CORS cho phép origin không tin cậy đọc phản hồi có chứa dữ liệu nhạy cảm, origin đó có thể khai thác phiên hoặc token theo luồng ứng dụng.
- Nếu hệ thống đồng thời dùng cookie để xác thực, các endpoint dựa trên cookie vẫn có nguy cơ CSRF.
- API vẫn phải xác minh access token, audience, scope và quyền trên tài nguyên.

CORS không bảo vệ token khỏi XSS và không thay thế authorization. Với OIDC, ID token dành cho client xác nhận phiên đăng nhập; API tài nguyên nên nhận access token phù hợp với audience của API.

### 5.3. Mô hình backend-for-frontend

Một kiến trúc backend-for-frontend (BFF) có thể giữ access token ở phía máy chủ và cung cấp cookie phiên an toàn cho trình duyệt. Trình duyệt gọi BFF bằng cookie phiên; BFF gọi API phía sau bằng access token.

Mô hình này giảm việc đưa access token vào JavaScript, nhưng vì trình duyệt vẫn gửi cookie phiên tự động, các endpoint BFF thay đổi trạng thái cần chống CSRF. CORS cũng có thể không cần thiết giữa trình duyệt và BFF nếu giao diện và BFF cùng origin; nếu khác origin, cần cấu hình CORS phù hợp.

Không có một mô hình duy nhất phù hợp với mọi ứng dụng. Quyết định cần xét cách quản lý phiên, nơi lưu token, ranh giới origin, khả năng XSS, CSRF và yêu cầu triển khai.

## 6. Ví dụ luồng gọi API an toàn

Giả sử:

- Giao diện: `https://app.example.com`.
- API: `https://api.example.com`.
- API dùng access token và chỉ cho phép giao diện trên gọi đọc dữ liệu đơn hàng.
- API chỉ cho phép scope `orders:read` và kiểm tra quyền trên từng đơn hàng.

Luồng request có thể diễn ra như sau:

~~~mermaid
sequenceDiagram
    participant B as Browser app.example.com
    participant A as API api.example.com
    B->>A: OPTIONS + Origin + Access-Control-Request-Method/Headers
    A-->>B: Allow-Origin + Allow-Methods + Allow-Headers
    B->>A: GET + Authorization: Bearer access_token
    A->>A: Verify token, issuer, audience and expiry
    A->>A: Check scope and resource authorization
    A-->>B: 200 JSON + Access-Control-Allow-Origin
    B->>B: Browser checks CORS, then exposes response to script
~~~

Ở request thật, API thực hiện các kiểm tra theo thứ tự hợp lý:

1. Xác minh access token theo issuer, audience, chữ ký hoặc introspection và thời hạn.
2. Tạo ngữ cảnh chủ thể từ claim đã xác minh.
3. Kiểm tra scope cần thiết.
4. Kiểm tra tenant, quyền sở hữu hoặc chính sách truy cập đối với đơn hàng cụ thể.
5. Trả dữ liệu nếu được phép, kèm response header CORS cho origin hợp lệ.

Nếu token không hợp lệ, API trả 401. Nếu token hợp lệ nhưng thiếu quyền, API trả 403. Nếu CORS không cho phép origin, trình duyệt có thể không cung cấp response cho JavaScript; điều đó không thay đổi yêu cầu API phải tự quyết định authorization.

Nếu API dùng cookie phiên thay vì Authorization header, cần bổ sung CSRF protection cho các thao tác thay đổi trạng thái. Không suy luận rằng preflight hoặc việc chỉ cho phép một origin đã giải quyết được CSRF.

## 7. Cấu hình CORS an toàn và các lỗi thường gặp

### Cho phép mọi origin bằng cách phản chiếu Origin

**Lỗi:** Máy chủ đọc bất kỳ giá trị Origin nào rồi trả nguyên giá trị đó trong `Access-Control-Allow-Origin`.

**Rủi ro:** Nếu endpoint dùng credentials hoặc trả dữ liệu nhạy cảm, origin độc hại có thể được cấp quyền đọc response.

**Cách sửa:** Dùng allowlist cụ thể. So khớp origin đầy đủ, gồm scheme, host và port. Không tự động tin mọi subdomain nếu không có quy trình quản lý subdomain đáng tin cậy.

### Dùng wildcard cùng credentials

**Lỗi:** Máy chủ trả:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

**Cách sửa:** Với request CORS có credentials, trả origin cụ thể đã được cho phép và `Access-Control-Allow-Credentials: true`. Không dùng wildcard cho trường hợp này.

### Coi CORS là kiểm soát truy cập API

**Lỗi:** API cho rằng chỉ cần cấu hình CORS là người ngoài không thể gọi endpoint.

**Rủi ro:** curl, ứng dụng native và server khác không bị ràng buộc bởi cơ chế CORS của trình duyệt. Người gọi vẫn có thể gửi HTTP request trực tiếp.

**Cách sửa:** Xác thực và authorization ở mọi endpoint cần bảo vệ. CORS chỉ là chính sách chia sẻ response với mã chạy trong trình duyệt.

### Chỉ kiểm tra CORS để chống CSRF

**Lỗi:** Ứng dụng dùng cookie phiên và cho rằng request cross-site sẽ bị CORS chặn trước khi tới server.

**Rủi ro:** Simple request có thể được gửi và xử lý; trình duyệt chỉ có thể chặn script đọc response.

**Cách sửa:** Dùng CSRF token, SameSite cookie, kiểm tra Origin/Referer hoặc Fetch Metadata phù hợp. Không cho phép GET làm thay đổi trạng thái.

### Cho phép phương thức nhưng quên request header

**Lỗi:** Preflight yêu cầu `Authorization` và `Content-Type`, nhưng response chỉ cho phép PUT.

**Cách sửa:** Kiểm tra cả `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`. Chỉ cho phép header thực sự cần thiết, trong đó Authorization phải được nêu rõ khi dùng.

### Preflight bị lớp xác thực chặn

**Lỗi:** Gateway yêu cầu access token cho OPTIONS preflight dù trình duyệt thường không gửi thông tin xác thực của request thật trong preflight.

**Cách sửa:** Cho phép xử lý OPTIONS theo chính sách CORS để trình duyệt nhận được câu trả lời preflight. Request thật vẫn phải đi qua xác thực và authorization bình thường.

### Cache response theo Origin không chính xác

**Lỗi:** Máy chủ trả origin động nhưng cache không phân biệt các giá trị Origin.

**Rủi ro:** Phản hồi đã tạo cho một origin có thể bị tái sử dụng cho origin khác.

**Cách sửa:** Khi response phụ thuộc Origin, phát `Vary: Origin` và cấu hình CDN/reverse proxy để cache tuân thủ header này.

### Tin rằng CORS bảo vệ khỏi XSS

**Lỗi:** Ứng dụng cho rằng chỉ cần giới hạn origin trong CORS là script độc hại không thể thao tác dữ liệu.

**Rủi ro:** XSS chạy trong origin được tin cậy có thể thực hiện request bằng quyền của trang và đọc response mà CORS cho phép.

**Cách sửa:** Ngăn XSS bằng mã hóa đầu ra, xử lý đầu vào phù hợp, Content Security Policy và quản lý dependency. CORS không thay thế các biện pháp bảo vệ mã chạy trong origin.

## 8. Checklist thiết kế

Khi thiết kế một ứng dụng trình duyệt gọi API, hãy trả lời các câu hỏi sau:

| Câu hỏi | Quyết định cần có |
|---|---|
| Giao diện và API có cùng origin không? | Nếu khác origin, xác định nhu cầu CORS cho từng môi trường. |
| Origin nào được phép đọc response? | Duy trì allowlist rõ ràng; không phản chiếu Origin tùy ý. |
| API dùng cookie phiên hay bearer token? | Xác định nguy cơ CSRF, XSS và cách lưu thông tin xác thực. |
| Request có dùng method hoặc header cần preflight không? | Cấu hình OPTIONS, methods và headers cần thiết. |
| API xác thực và phân quyền ở đâu? | Thực hiện ở server hoặc lớp gateway tin cậy, áp dụng cho mọi request. |
| Endpoint nào thay đổi trạng thái bằng cookie? | Áp dụng CSRF token và các lớp bảo vệ phù hợp. |
| Response có phụ thuộc Origin không? | Dùng Vary: Origin và cấu hình cache nhất quán. |
| Có trả dữ liệu nhạy cảm hoặc dùng credentials không? | Không dùng wildcard; giới hạn origin và credentials theo nhu cầu. |

Các bài kiểm thử nên xác nhận cả ba lớp:

- **CORS:** Origin hợp lệ được đọc response; origin ngoài allowlist không đọc được; preflight chỉ cho phép method và header đã cấu hình; credentials tuân thủ quy tắc wildcard.
- **Authorization:** Token thiếu, sai audience, thiếu scope hoặc không có quyền trên tài nguyên đều bị từ chối; gọi API ngoài trình duyệt vẫn phải qua kiểm tra.
- **CSRF:** Request thay đổi trạng thái thiếu CSRF token hoặc có Origin không hợp lệ bị từ chối; cookie SameSite hoạt động theo chính sách; GET không gây thay đổi dữ liệu.

## 9. Tình huống thực tế

Một công ty có SPA ở `https://portal.example.com` và API ở `https://api.example.com`. Ban đầu, nhóm phát triển gặp lỗi CORS khi gửi request JSON có header Authorization. Họ cấu hình API cho phép origin của portal, phương thức GET/POST và các header Authorization, Content-Type. Preflight hoạt động, request thật được gửi.

Sau đó, một người dùng có access token hợp lệ nhưng chỉ có scope `orders:read` gọi endpoint xóa đơn hàng. CORS cho phép portal đọc response, nhưng API phải từ chối thao tác vì token không có scope xóa và chính sách tài nguyên không cho phép. Đây là quyết định authorization.

Một ứng dụng quản trị khác dùng cookie phiên. Nhóm phát triển cho rằng CORS chỉ cho phép portal nên form từ website bên ngoài không thể gửi yêu cầu xóa tài khoản. Tuy nhiên, request form đơn giản vẫn có thể được trình duyệt gửi kèm cookie nếu các thuộc tính cookie cho phép. Nhóm bổ sung CSRF token và kiểm tra Origin cho các thao tác thay đổi trạng thái, đồng thời cấu hình SameSite phù hợp.

Ba lớp sau đó có vai trò rõ ràng: CORS điều khiển việc JavaScript ở origin nào đọc response; authorization quyết định người dùng được thao tác gì; CSRF protection kiểm tra request dựa trên cookie phiên có thực sự xuất phát từ luồng hợp lệ hay không.

## 10. Tự kiểm tra

**Tình huống 1:** Trình duyệt báo lỗi CORS sau khi gửi POST tạo đơn hàng. Có thể kết luận máy chủ chưa nhận request không?

Không. Nếu đó là simple request, request có thể đã được gửi và xử lý; trình duyệt chỉ chặn JavaScript đọc response. Cần kiểm tra log và trạng thái nghiệp vụ ở máy chủ để xác định tác động.

**Tình huống 2:** API cho phép `https://app.example.com` qua CORS. Điều đó có nghĩa mọi người dùng của ứng dụng này được đọc mọi đơn hàng không?

Không. CORS chỉ cho phép script từ origin đó đọc response nếu các điều kiện CORS thỏa mãn. API vẫn phải xác thực người gọi và kiểm tra quyền trên từng đơn hàng.

**Tình huống 3:** Một API dùng cookie phiên và chỉ cho phép CORS từ origin chính thức. Có thể bỏ CSRF token không?

Không nên. Một số request cross-origin đơn giản vẫn có thể được gửi kèm cookie và được máy chủ xử lý. Cần CSRF protection cho các thao tác thay đổi trạng thái dựa trên cookie.

**Tình huống 4:** SPA gửi access token trong Authorization header. CORS cho phép header này. API có thể bỏ kiểm tra chữ ký và scope vì chỉ frontend chính thức mới gửi được không?

Không. Client có thể bị giả mạo hoặc request có thể được gửi ngoài trình duyệt. API phải xác minh access token và kiểm tra authorization trên mọi request.

**Tình huống 5:** Preflight OPTIONS thành công. Điều đó có nghĩa request PUT thật chắc chắn được phép không?

Không. Preflight chỉ xác nhận trình duyệt được phép gửi request theo chính sách CORS. Request thật vẫn có thể bị từ chối do token không hợp lệ, thiếu quyền hoặc vi phạm quy tắc nghiệp vụ.

## 11. Nguyên tắc cần ghi nhớ

- CORS là cơ chế trình duyệt kiểm soát việc JavaScript đọc response cross-origin.
- Simple request có thể được gửi trước khi trình duyệt kiểm tra quyền đọc response; preflight chỉ áp dụng cho những request cần kiểm tra trước.
- CORS không xác thực người dùng và không quyết định quyền trên tài nguyên.
- Authorization luôn phải được thực hiện ở phía máy chủ.
- CORS không tự ngăn CSRF; ứng dụng dùng cookie phiên cần biện pháp chống CSRF cho thao tác thay đổi trạng thái.
- Bearer token trong Authorization header giảm một số nguy cơ CSRF theo mô hình cookie tự động, nhưng vẫn cần bảo vệ token khỏi XSS và xác minh token ở API.
- Giới hạn origin, method, header và credentials theo nhu cầu thực tế; không phản chiếu Origin tùy ý.

