# Lưu đệm cho phản hồi lỗi, chuyển hướng và yêu cầu có xác thực

Một cache HTTP không chỉ lưu phản hồi `200 OK`. Tùy **method, status code, request header, response header và trạng thái của cache**, nó có thể lưu và dùng lại một số phản hồi lỗi, chuyển hướng, hoặc phản hồi từ request có thông tin xác thực. Nếu cấu hình sai, người dùng có thể tiếp tục thấy “không tìm thấy” dù dữ liệu đã được tạo, bị chuyển hướng đến địa chỉ cũ, hoặc nghiêm trọng hơn là nhận nội dung của người dùng khác.

Bài thuộc chương **Bộ nhớ đệm** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong hành trình HTTP request-response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, bài này tập trung vào cách đọc các thông điệp cache liên quan đến **phản hồi lỗi (negative caching)**, **redirect** và **yêu cầu có xác thực** để client, proxy/CDN và origin server giao tiếp đúng ngữ nghĩa.

Sau bài học, bạn cần phân biệt được **“có thể lưu”**, **“được dùng lại ngay”** và **“an toàn để chia sẻ”**; thiết kế chính sách cache cho lỗi, redirect và nội dung cá nhân; đồng thời đọc một chuỗi request-response để giải thích vì sao người dùng nhận dữ liệu như hiện tại.

## 1. Cache có thể lưu những gì?

Xét request:

~~~http
GET /catalog/items/42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

Tùy trạng thái tài nguyên và chính sách của server, response có thể là `200`, `404`, `301`, `302` hoặc một mã khác. Việc một status **khác 200** không tự động cấm cache lưu response.

Tuy nhiên, cần phân biệt ba quyết định liên tiếp:

1. **Có được phép lưu không?** Xét method, status, các chỉ thị như `no-store`, `private`, thông tin xác thực và những điều kiện chuẩn HTTP khác.
2. **Có bản lưu phù hợp với request hiện tại không?** Xét URI, method và các yếu tố chọn representation, đặc biệt các header được liệt kê trong `Vary`.
3. **Có được dùng lại bản lưu bây giờ không?** Xét freshness lifetime, tuổi response, yêu cầu revalidation và các chỉ thị hạn chế dùng dữ liệu đã cũ.

Ví dụ, một cache có thể **được phép lưu** response `404` trong 30 giây nhưng phải kiểm tra lại hoặc tìm response mới sau khi thời hạn đó hết. Một redirect `301` có thể được lưu, nhưng điều đó **không** có nghĩa response ở URL đích cũng tự động được lưu. Một response cá nhân có thể được lưu trong **private cache** của trình duyệt nhưng không phù hợp để lưu ở **shared cache**.

| Loại cache | Ví dụ | Ai có thể dùng lại? |
|---|---|---|
| **Private cache** | Bộ nhớ đệm riêng của trình duyệt | Một người dùng hoặc ngữ cảnh client mà cache đó phục vụ |
| **Shared cache** | Proxy cache, CDN, reverse proxy dùng chung | Nhiều client, nhưng chỉ với response thỏa điều kiện chia sẻ |
| **Origin server** | Server chứa tài nguyên gốc | Quyết định nội dung, status và chính sách cache trả về |

Quy tắc HTTP caching là lớp nền chung. Một CDN còn có thể có chính sách tùy chỉnh (ví dụ không cache lỗi 5xx), vì vậy luôn kiểm tra cả header lẫn cấu hình thực tế của hệ thống.

## 2. Lưu phản hồi lỗi: negative caching

**Negative caching** là việc lưu phản hồi thể hiện rằng một tài nguyên không tồn tại, không còn tồn tại hoặc một thao tác không thể hoàn thành ở thời điểm nhận response. Nó giúp tránh hỏi origin lặp đi lặp lại với những URL vô ích; nhưng nếu giữ quá lâu, nó có thể che mất thay đổi mới.

### 2.1. Những mã lỗi nào có thể được cache theo cơ chế mặc định?

Một số status được HTTP định nghĩa là **heuristically cacheable**: nếu các điều kiện lưu trữ khác được đáp ứng và không có chính sách freshness tường minh, cache *có thể* xác định thời gian còn mới bằng heuristic phù hợp.

| Status | Ngữ nghĩa cơ bản | Heuristic cacheability | Hệ quả cần nhớ |
|---|---|---|---|
| `404 Not Found` | Không tìm thấy representation hiện tại cho URL | Có | URL vừa được tạo có thể vẫn bị trả `404` từ cache cũ |
| `410 Gone` | Tài nguyên được thông báo đã không còn | Có | Thích hợp cho nội dung đã gỡ ổn định, nhưng vẫn cần xét TTL |
| `405 Method Not Allowed` | Method không được hỗ trợ với tài nguyên đó | Có | Thông tin method có thể thay đổi khi hệ thống được cập nhật |
| `414 URI Too Long` | URI vượt giới hạn xử lý | Có | Có thể tránh lặp request không hợp lệ |
| `501 Not Implemented` | Server không hỗ trợ chức năng cần thiết | Có | Sau nâng cấp server, cache cũ có thể che khả năng mới |
| `400 Bad Request` / `401 Unauthorized` / `403 Forbidden` | Request sai, chưa được xác thực hoặc không được phép | Không mặc định theo cơ chế heuristic | Không coi các status này là “tự động cache được” |
| `500` / `502` / `503` / `504` | Lỗi phía server/gateway | Không mặc định theo cơ chế heuristic | Tránh lưu lâu những sự cố tạm thời |
| `429 Too Many Requests` | Rate limit | **Không được lưu theo quy định của status này** | `Retry-After` không phải giấy phép cache response `429` |

**“Heuristically cacheable” không đồng nghĩa “luôn được cache”.** Cache vẫn phải xét điều kiện của request, `Cache-Control`, các ràng buộc Authorization, chính sách của cache và thời hạn sử dụng. Với response không thuộc nhóm heuristic, việc lưu chỉ có thể thực hiện khi có chỉ dẫn tường minh cho phép và không bị quy tắc khác cấm.

`404` không khẳng định tài nguyên sẽ vĩnh viễn không tồn tại. `410` có hàm ý việc biến mất có khả năng mang tính lâu dài hơn, nhưng **cả hai** đều có thể gây phản hồi lỗi cũ nếu bị cache quá lâu.

### 2.2. Ví dụ: cache 404 ngắn hạn

Giả sử API tra cứu một sản phẩm sắp được thêm vào hệ thống:

~~~http
GET /catalog/items/42 HTTP/1.1
Host: api.example.test
Accept: application/json
~~~

Origin trả:

~~~http
HTTP/1.1 404 Not Found
Date: Sun, 29 Nov 2026 10:00:00 GMT
Cache-Control: public, max-age=20
Content-Type: application/problem+json

{"title":"Item not found","status":404}
~~~

Giả sử đây là URL công khai, không chứa dữ liệu nhạy cảm và response đáp ứng các điều kiện caching. Shared cache có thể giữ bản `404` trong thời gian response còn fresh. Khi người khác yêu cầu cùng URL ngay sau đó, cache có thể trả lại `404` mà **không cần hỏi origin**.

Tại 10:00:05, người quản trị tạo item `42`. Một request khác ở 10:00:10 vẫn **có thể nhận `404` từ cache**: việc tạo dữ liệu ở origin không tự động làm mọi cache biết thay đổi.

Sau khi bản lưu hết fresh, cache phải xử lý yêu cầu mới theo chính sách revalidation hoặc lấy response mới. Nếu origin lúc đó trả `200 OK`, cache có thể thay bằng response thành công.

**Ý nghĩa của `max-age=20`:** response được phép coi là fresh trong khoảng thời gian lifetime đó, theo cách HTTP tính tuổi phản hồi. Nó không phải lịch hẹn origin sẽ cập nhật dữ liệu sau 20 giây. Header `Age` (nếu có) giúp biết response đã được giữ bao lâu trong chuỗi cache.

Nếu item mới cần xuất hiện ngay lập tức, hệ thống có thể giảm TTL, dùng `Cache-Control: no-cache` để bắt buộc kiểm tra lại trước khi dùng hoặc chủ động vô hiệu hóa (purge/invalidate) đối tượng cache khi dữ liệu thay đổi. Việc purge phụ thuộc khả năng của cache/CDN cụ thể.

### 2.3. Lỗi tạm thời và phản hồi không nên giữ lâu

Với lỗi quá tải hoặc lỗi backend, nên cân nhắc ngữ nghĩa khác với `404`. Chẳng hạn:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 30
Cache-Control: no-store
Content-Type: application/problem+json

{"title":"Service temporarily unavailable","status":503}
~~~

Ở đây:

- `503` diễn tả dịch vụ tạm thời không sẵn sàng.
- `Retry-After: 30` gợi ý thời gian trước khi client thử lại; **không phải** độ tươi của cache.
- `Cache-Control: no-store` chỉ thị cache không lưu response này.

Một số status 5xx có thể được lưu khi đủ điều kiện và được cấp cache policy tường minh, nhưng đó thường là quyết định cần cân nhắc kỹ. Không dùng “cache tất cả phản hồi” như quy tắc chung cho lỗi, đặc biệt với thông tin nhạy cảm hoặc hệ thống thay đổi nhanh.

**Phân biệt caching một response lỗi với phục vụ bản thành công cũ khi origin lỗi.** Đây là hai cơ chế khác nhau:

- Cache trả lại **bản `503` đã lưu** nếu chính sách thực sự cho phép.
- Cache trả **bản `200` đã lưu nhưng stale** khi origin gặp lỗi, nếu có cơ chế như `stale-if-error` và điều kiện dùng stale được thỏa mãn.

Ví dụ chính sách cho response thành công:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=30, stale-if-error=120
Content-Type: application/json

{"service":"catalog","items":128}
~~~

Khi response đã stale và server lỗi, cache **có hỗ trợ** chỉ thị đó có thể dùng response thành công cũ trong cửa sổ được cho phép, với điều kiện không bị chỉ thị khác hoặc quy tắc HTTP ngăn cản. Không được hiểu `stale-if-error=120` là cho phép giữ `503` trong 120 giây.

## 3. Lưu redirect: cache địa chỉ chuyển hướng

HTTP redirect thường dùng status 3xx và header `Location`:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /docs/getting-started
Cache-Control: public, max-age=86400

~~~

Khi request đến URL cũ, cache có thể lưu **response redirect của URL nguồn**. Lần sau, cache có thể trả lại redirect mà không cần origin của URL cũ phản hồi lần nữa. Trình duyệt tiếp tục yêu cầu URL đích nếu đang tự theo redirect.

**Cache redirect không đồng nghĩa cache nội dung URL đích.** URL đích có request-response và cache policy riêng. Chẳng hạn `/docs/intro` → `/docs/getting-started` có thể là redirect đã được lưu, còn response HTML tại URL đích vẫn phải kiểm tra freshness độc lập.

### 3.1. Status redirect ảnh hưởng đến khả năng cache

| Status | Chuyển hướng có ý nghĩa gì? | Khả năng cache của redirect |
|---|---|---|
| `300 Multiple Choices` | Có nhiều lựa chọn cho tài nguyên | Có thể dùng heuristic nếu đủ điều kiện |
| `301 Moved Permanently` | Tài nguyên đã chuyển lâu dài; user agent có thể chuyển tham chiếu sang URL mới | Có thể dùng heuristic nếu đủ điều kiện |
| `308 Permanent Redirect` | Chuyển lâu dài, giữ method và body của request khi chuyển tiếp | Có thể dùng heuristic nếu đủ điều kiện |
| `302 Found` | Tạm thời dùng URL khác | Thông thường cần freshness tường minh để lưu |
| `307 Temporary Redirect` | Chuyển tạm thời, giữ method và body khi chuyển tiếp | Thông thường cần freshness tường minh để lưu |
| `303 See Other` | Hướng client đến tài nguyên khác để lấy kết quả, thường dùng `GET` | Không mặc định; chỉ lưu khi method và chỉ dẫn cache tường minh cho phép |
| `304 Not Modified` | Báo điều kiện của request GET/HEAD cho phép dùng lại response đã lưu | **Không phải redirect đến `Location`**; dùng để cập nhật response có sẵn |

Với `301` và `308`, **“permanent” là ý nghĩa của chuyển hướng**, không phải cam kết mọi cache lưu vô thời hạn. Header `Cache-Control`, chính sách browser/CDN và việc kiểm tra lại vẫn ảnh hưởng đến thời gian tái sử dụng.

### 3.2. Ví dụ: redirect vĩnh viễn được lưu

Request lần đầu:

~~~http
GET /docs/intro HTTP/1.1
Host: docs.example.test
~~~

Response:

~~~http
HTTP/1.1 301 Moved Permanently
Date: Sun, 29 Nov 2026 10:00:00 GMT
Location: /docs/getting-started
Cache-Control: public, max-age=86400
Content-Length: 0

~~~

Client có thể tiếp tục bằng request:

~~~http
GET /docs/getting-started HTTP/1.1
Host: docs.example.test
~~~

Origin cho URL đích trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: text/html

<!doctype html><title>Getting started</title><h1>Welcome</h1>
~~~

Hai response tạo thành **hai bản ghi cache khác nhau**:

- Tại `/docs/intro`: response `301` kèm `Location`, có lifetime 86400 giây.
- Tại `/docs/getting-started`: response `200` và nội dung HTML, có lifetime 300 giây.

Nếu đổi `Location` của `/docs/intro` chỉ sau một phút, một cache vẫn còn response `301` fresh có thể tiếp tục hướng client đến đích cũ. Vì thế, trước khi triển khai permanent redirect, cần chắc chắn mapping tương đối ổn định; nếu có thể đổi nhanh, hãy đặt thời gian cache phù hợp và có kế hoạch invalidate.

### 3.3. Ví dụ: redirect tạm thời

Một trang chương trình khuyến mại dẫn đến bài giới thiệu hiện tại:

~~~http
GET /promotions/current HTTP/1.1
Host: shop.example.test
~~~

~~~http
HTTP/1.1 302 Found
Location: /promotions/november
Cache-Control: public, max-age=30
Content-Length: 0

~~~

Response `302` có **freshness tường minh**, nên một cache phù hợp có thể dùng lại redirect trong thời gian ngắn. Nếu tháng sau URL đích thay đổi, thời hạn ngắn giúp giảm thời gian người dùng bị đưa đến chương trình cũ.

Nếu server không chỉ rõ freshness cho `302`, đừng giả định rằng mọi cache đều được phép áp dụng heuristic giống `301`. Tương tự, với `307`, hãy cấp chính sách rõ ràng nếu có chủ đích cache redirect.

**Liên hệ method:** `307` và `308` không cho phép user agent đổi method tùy ý khi chuyển hướng; `301`/`302` có quy tắc lịch sử cho phép một số client đổi `POST` sang `GET`. Cách method được giữ hoặc đổi khi đi theo redirect là một vấn đề **khác** với việc bản redirect có được lưu cache hay không.

### 3.4. Redirect theo phiên đăng nhập có thể gây sai trạng thái

Giả sử endpoint `/account` chuyển hướng người chưa đăng nhập sang `/login`:

~~~http
HTTP/1.1 302 Found
Location: /login
Cache-Control: private, no-store
Content-Length: 0

~~~

Redirect này phụ thuộc trạng thái đăng nhập và có thể thay đổi ngay khi người dùng đăng nhập. Không nên gắn chính sách công khai hoặc TTL dài cho response như vậy. Nếu lưu và dùng lại sai cách, trình duyệt hoặc proxy có thể đưa người đã đăng nhập trở lại trang login hoặc làm lộ hành vi truy cập.

## 4. Request có Authorization: quy tắc riêng cho shared cache

Xét request chứa credential:

~~~http
GET /account/profile HTTP/1.1
Host: api.example.test
Authorization: Bearer example-token
Accept: application/json
~~~

Header `Authorization` có ý nghĩa đặc biệt với **shared cache**. Theo quy tắc HTTP caching, shared cache **không được dùng lại response đã lưu cho request có `Authorization`**, trừ khi response có chỉ thị cho phép dùng trong shared cache và cache tuân thủ điều kiện của chỉ thị đó.

Các response directive có thể mở đường cho shared cache trong trường hợp này gồm:

- `public`;
- `s-maxage`;
- `must-revalidate`.

Việc có một trong các chỉ thị này **không** đồng nghĩa response cá nhân an toàn để chia sẻ cho mọi người. Server và hạ tầng vẫn phải thiết kế đúng phạm vi dữ liệu, cache key, variant selection và những ràng buộc khác. Đặc biệt, `must-revalidate` yêu cầu kiểm tra thành công trước khi dùng lại bản stale; nó không phải nhãn “dữ liệu công khai”.

### 4.1. Phản hồi cá nhân: dùng private hoặc no-store

Với hồ sơ chứa thông tin riêng, lựa chọn dễ kiểm soát là:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"displayName":"An","email":"an@example.test"}
~~~

- `private` chỉ thị shared cache không được lưu response này; private cache có thể lưu nếu không có ràng buộc khác.
- `no-store` chỉ thị **không lưu** request/response ở cache tuân thủ HTTP.
- Ghép cả hai làm mục đích hạn chế lưu trữ rõ ràng, dù `no-store` đã là chỉ thị chính để ngăn lưu.

Nếu một trang cá nhân ít nhạy cảm có chủ đích cho phép trình duyệt lưu trong thời gian rất ngắn, server có thể cân nhắc `Cache-Control: private, max-age=30`. Khi đó private cache có thể dùng lại trong khoảng thời gian còn fresh, nhưng shared cache không được lưu.

**Cần chọn chính sách theo mức độ nhạy cảm**. Dữ liệu thanh toán, hồ sơ định danh, token hoặc thông tin quyền truy cập thường nên tránh lưu bằng `no-store`. Đây là kiểm soát cache, không thay thế HTTPS, xác thực và phân quyền.

### 4.2. Response của request có Authorization vẫn có thể là tài nguyên công khai

Không phải mọi request mang token đều yêu cầu body riêng theo từng tài khoản. Một endpoint công khai có thể nhận Authorization nhưng trả nội dung giống nhau cho mọi người:

~~~http
GET /public/manuals/http HTTP/1.1
Host: api.example.test
Authorization: Bearer example-token
~~~

Nếu server thật sự đảm bảo response độc lập với danh tính người gọi và không chứa metadata cá nhân, nó có thể **chủ động** cho shared cache lưu:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=600
Content-Type: text/plain

HTTP manual - public edition
~~~

Ở đây `public` là chỉ thị tường minh có thể cho phép shared cache dùng lại response dù request gốc chứa `Authorization`, miễn các điều kiện cache khác được đáp ứng. Tuy nhiên, cần kiểm tra kỹ: nội dung, status, redirect và response header có thực sự giống nhau cho mọi người không? Nếu không chắc chắn, đừng biến response thành `public`.

Trong những thiết kế có xác thực nhưng muốn cache chung dữ liệu công khai, thường dễ vận hành hơn nếu **tách endpoint tài nguyên công khai** khỏi endpoint trả dữ liệu theo người dùng.

## 5. Session qua Cookie và Set-Cookie

Không phải mọi hệ thống đăng nhập đều dùng header `Authorization`. Nhiều website gửi session bằng cookie:

~~~http
GET /account/profile HTTP/1.1
Host: web.example.test
Cookie: session=example-session
~~~

Điểm dễ nhầm là **`Cookie` trong request hoặc `Set-Cookie` trong response không tự động có cùng quy tắc hạn chế shared cache như `Authorization`**. Chỉ nhìn thấy hai header này chưa đủ để khẳng định response không thể được cache theo chuẩn HTTP.

Do đó, nếu response thay đổi theo phiên người dùng, origin phải cấp chính sách phù hợp:

~~~http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: text/html
Set-Cookie: session=renewed-example; Secure; HttpOnly; SameSite=Lax

<!doctype html><title>My account</title><h1>Welcome back</h1>
~~~

`Set-Cookie` không thay thế `Cache-Control`. Và `Vary: Cookie` chỉ bổ sung điều kiện lựa chọn variant, **không phải hàng rào bảo mật đầy đủ**: nó không tự động cấm shared cache lưu response, và cache theo toàn bộ Cookie thường làm giảm hiệu quả, tăng phức tạp và rủi ro vận hành.

Nếu một request dựa trên Cookie chỉ trả nội dung công khai, có thể cân nhắc tách riêng route, loại bỏ cá nhân hóa và đặt chính sách `public` có kiểm soát. Với HTML hay JSON thực sự khác nhau theo người dùng, `private` hoặc `no-store` rõ ràng hơn.

## 6. Phối hợp Cache-Control, Vary và validator

Các chỉ thị cache nên được đọc **cùng nhau**, không tách riêng một header rồi kết luận.

| Header / chỉ thị | Tác dụng trực tiếp | Lỗi hiểu nhầm thường gặp |
|---|---|---|
| `Cache-Control: max-age=60` | Đặt freshness lifetime của response | Cho rằng cache phải liên hệ origin trước mỗi request |
| `Cache-Control: s-maxage=60` | Đặt freshness cho shared cache, đồng thời là một chỉ thị có thể cho phép shared cache dùng response của request có Authorization | Dùng nó cho dữ liệu cá nhân chỉ vì muốn CDN nhanh |
| `Cache-Control: public` | Cho phép shared cache lưu trong những trường hợp mà thông thường cần chỉ thị tường minh, nếu các điều kiện khác đáp ứng | Cho rằng `public` tự tạo TTL hoặc làm dữ liệu cá nhân trở thành an toàn |
| `Cache-Control: private` | Hạn chế lưu response ở private cache | Cho rằng `private` đồng nghĩa “không được lưu ở đâu” |
| `Cache-Control: no-store` | Chỉ thị không lưu request/response | Nhầm với `no-cache` |
| `Cache-Control: no-cache` | Có thể lưu nhưng phải revalidate thành công trước khi dùng lại | Nhầm là cấm lưu tuyệt đối |
| `Cache-Control: must-revalidate` | Không dùng lại response stale nếu chưa xác thực thành công; còn có hiệu ứng đặc biệt với request Authorization | Cho rằng nó cho phép dùng bất kỳ dữ liệu cũ nào khi mất kết nối |
| `Vary: Accept-Language` | Phân biệt bản lưu theo header chọn ngôn ngữ | Cho rằng một URL chỉ có đúng một response cho tất cả client |
| `ETag` / `Last-Modified` | Validator dùng cho request có điều kiện khi cần kiểm tra lại | Cho rằng chỉ cần có validator là response luôn được cache hoặc luôn còn fresh |
| `Retry-After` | Đưa hướng dẫn về thời điểm thử lại hoặc chuyển hướng tiếp theo, tùy status | Nhầm với TTL/freshness của cache |

### Cache key và biến thể theo người dùng

Hai request cùng URL chưa chắc có thể dùng cùng response đã lưu. Ví dụ `GET /help` trả nội dung theo `Accept-Language`, server nên thể hiện biến thể bằng `Vary` tương ứng. Ngược lại, nếu nội dung phụ thuộc user ID, quyền truy cập hoặc Cookie, chỉ dựa vào một cache key chung theo URL có thể gây lộ dữ liệu.

**Quy tắc thiết kế:** Hãy xác định trước response có phụ thuộc danh tính, phiên, locale hay quyền truy cập hay không. Sau đó mới chọn phạm vi cache, cache key/`Vary`, TTL và validator. Validator chỉ xác định phiên bản của representation phù hợp; nó không giải quyết vấn đề phân quyền.

## 7. Ba hành trình request-response cần hiểu

### 7.1. Một bản 404 được lưu rồi trở nên lỗi thời

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Shared cache
    participant O as Origin
    C->>K: GET /catalog/items/42
    K->>O: GET /catalog/items/42
    O-->>K: 404 + Cache-Control: public, max-age=20
    K-->>C: 404
    Note over O: Item 42 được tạo sau đó
    C->>K: GET /catalog/items/42 khi 404 còn fresh
    K-->>C: 404 từ cache
    Note over K: Hết freshness lifetime
    C->>K: GET /catalog/items/42
    K->>O: GET /catalog/items/42
    O-->>K: 200 OK + body mới
    K-->>C: 200 OK
~~~

Mấu chốt: origin đổi dữ liệu **không tự động** vô hiệu hóa negative cache trên mọi tầng.

### 7.2. Một redirect có tuổi đời khác trang đích

~~~mermaid
sequenceDiagram
    participant C as Client
    participant K as Cache
    participant O as Origin
    C->>K: GET /docs/intro
    K->>O: GET /docs/intro
    O-->>K: 301 Location: /docs/start; max-age=86400
    K-->>C: 301
    C->>K: GET /docs/start
    K->>O: GET /docs/start
    O-->>K: 200 + HTML; max-age=300
    K-->>C: 200 + HTML
    Note over K: Redirect và HTML là hai bản lưu riêng
~~~

Mấu chốt: thời gian cache của redirect không quyết định thời gian cache của URL đích.

### 7.3. Một response cá nhân qua shared cache

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant K as Shared cache
    participant O as Origin
    A->>K: GET /account/profile + Authorization
    K->>O: GET /account/profile + Authorization
    O-->>K: 200 + dữ liệu cá nhân + private, no-store
    K-->>A: 200 + dữ liệu cá nhân
    Note over K: Không lưu response này
~~~

Mấu chốt: khi nội dung mang tính cá nhân, tốc độ phục vụ không được đánh đổi bằng khả năng client khác nhận lại body hoặc metadata của người trước.

## 8. Hướng dẫn kiểm tra khi vận hành

Khi gặp “sao vẫn `404`?”, “sao vẫn redirect về URL cũ?” hoặc “sao CDN trả sai nội dung?”, hãy kiểm tra theo trình tự:

1. **Request thực tế:** Ghi URI, method, `Authorization`, `Cookie` và các header chọn representation (tránh ghi lộ token/session thật vào log chia sẻ).
2. **Status và response header:** Xác định `Cache-Control`, `Expires`, `Age`, `Vary`, `Location`, `ETag` và `Last-Modified` nếu có.
3. **Tầng trả response:** Phân biệt trình duyệt, service worker, reverse proxy, CDN và origin. Dựa vào log và thông tin quan sát được của từng hạ tầng; không suy đoán một header tùy biến là chuẩn chung.
4. **Freshness và revalidation:** Response còn fresh không? Có phải `no-cache`/`must-revalidate` buộc kiểm tra lại? Có request nào thực sự đến origin không?
5. **Phạm vi chia sẻ:** Response có dữ liệu theo người dùng không? Shared cache có được phép lưu và dùng lại không? Các biến thể theo `Vary`/cache key đã đúng chưa?
6. **Thay đổi hệ thống:** Nếu origin vừa tạo tài nguyên hoặc sửa `Location`, cache nào có thể đang giữ `404`/`301` cũ, và cache đó có cơ chế invalidate hay không?

Ví dụ lệnh thử một endpoint minh họa:

~~~bash
curl -i https://api.example.test/catalog/items/42
curl -i -H 'Cache-Control: no-cache' https://api.example.test/catalog/items/42
curl -i -L https://docs.example.test/docs/intro
~~~

- `-i` hiển thị response header cùng body.
- `-L` khiến curl đi theo redirect; để xem từng bước redirect, quan sát các nhóm status/header trong output.
- Header request `Cache-Control: no-cache` yêu cầu cache thực hiện xác thực lại theo ngữ nghĩa HTTP trước khi dùng response đã lưu.

**Lưu ý về công cụ:** Curl thông thường không tự duy trì HTTP response cache như trình duyệt. Hai lệnh curl giống nhau chỉ chứng minh hành vi cache nếu đường truyền đi qua một tầng cache thực sự. Địa chỉ `example.test` ở trên chỉ là ví dụ, không phải máy chủ cần truy cập thật.

### Ma trận tình huống để tự phân tích

| Tình huống | Kết luận hợp lý |
|---|---|
| `GET /missing` nhận `404` và `Cache-Control: public, max-age=30` | Shared cache có thể lưu và dùng lại bản `404` trong thời gian fresh nếu đủ điều kiện |
| `GET /old` nhận `301` không có freshness tường minh | Có thể cache theo heuristic nếu các điều kiện khác thỏa |
| `GET /offer` nhận `302` không có freshness tường minh | Không mặc nhiên cache theo heuristic như `301` |
| `GET /account` với `Authorization`, response `Cache-Control: private, no-store` | Không lưu response này trong cache tuân thủ HTTP |
| `GET /public/manual` có `Authorization`, response `Cache-Control: public, max-age=600` | Shared cache *có thể* dùng nếu body thực sự công khai và các quy tắc khác được đáp ứng |
| `GET /account` có Cookie, response có `Set-Cookie` nhưng thiếu chính sách hạn chế | Không được giả định Cookie/Set-Cookie đã tự cấm shared cache |
| `503 Retry-After: 30` | Retry-After không đồng nghĩa “cache 503 trong 30 giây” |
| `429 Retry-After: 60` | Không được lưu phản hồi `429`, dù có Retry-After |

## 9. Tự kiểm tra

**Câu 1.** API trả `404` với `Cache-Control: max-age=300`. Hai phút sau, bản ghi được tạo ở origin nhưng client vẫn thấy `404`. Có nhất thiết là lỗi ứng dụng?

**Gợi ý:** Chưa chắc. Cache có thể còn một response `404` fresh. Cần xác định tầng cache, thời hạn và chiến lược invalidation.

**Câu 2.** Một browser đã lưu `301 /old → /new` trong một ngày, còn HTML tại `/new` có `max-age=60`. Sau hai phút, HTML mới có thể được tải lại nhưng redirect vẫn lấy từ cache không?

**Đáp án:** Có. Hai response ở hai URL có chính sách cache riêng.

**Câu 3.** API có `Authorization` trả dữ liệu người dùng A, muốn CDN phục vụ cho tất cả request để nhanh hơn. Chỉ thêm `Cache-Control: public` đã đủ an toàn chưa?

**Đáp án:** Không. Chỉ thị đó có thể mở khả năng dùng response ở shared cache, gây lộ dữ liệu nếu representation phụ thuộc người dùng. Cần giữ private/no-store hoặc thiết kế lại thành tài nguyên thực sự công khai.

**Câu 4.** Một server trả `503` kèm `Retry-After: 60`. CDN có nên hiểu đó là `Cache-Control: max-age=60` không?

**Đáp án:** Không. Retry-After nói về thời điểm thử lại; nó không thay thế chỉ thị lưu cache.

**Câu 5.** `Vary: Cookie` có đảm bảo một trang chứa dữ liệu tài khoản không bao giờ rò rỉ qua shared cache không?

**Đáp án:** Không. `Vary` giúp phân biệt variant, không phải lệnh cấm cache hoặc bằng chứng của việc phân quyền an toàn. Dùng cache policy đúng và kiểm tra cache key theo thực tế.

## 10. Ghi nhớ và tài liệu chuẩn

- Response lỗi như `404`/`410` **có thể được cache**, nên tránh TTL quá dài nếu tài nguyên có thể xuất hiện hoặc thay đổi nhanh.
- Redirect `301`/`308` có thể được lưu theo heuristic; `302`/`307` thường cần freshness tường minh. **Redirect response và response URL đích là hai đối tượng cache khác nhau.**
- Shared cache phải xử lý riêng response của request có `Authorization`. Một số directive có thể cho phép lưu, nhưng server phải bảo đảm response thực sự phù hợp để chia sẻ.
- `Cookie`/`Set-Cookie` **không tự thay thế** `private` hoặc `no-store`. Với dữ liệu cá nhân nhạy cảm, chính sách không lưu là lựa chọn dễ kiểm soát.
- `Retry-After` không phải TTL, và phục vụ bản `200` cũ bằng `stale-if-error` khác với cache một response `503`.

Tài liệu chuẩn để tra cứu: [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (status code, redirect, conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (cacheability, heuristic freshness, Authorization, shared/private cache); [RFC 6585](https://www.rfc-editor.org/rfc/rfc6585) (status `429 Too Many Requests` và quy tắc không lưu response).
