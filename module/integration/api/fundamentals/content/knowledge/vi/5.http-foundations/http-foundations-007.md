# Nguyên tắc stateless của HTTP và trạng thái ở tầng ứng dụng

## 1. Tại sao một API “không lưu trạng thái” vẫn quản lý đơn hàng?

Giả sử một hệ thống bán hàng gọi API để tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

Server tiếp nhận yêu cầu, kiểm tra quyền, tạo đơn hàng, rồi trả về mã đơn:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-781
Content-Type: application/json

{
  "id": "ord-781",
  "status": "PENDING"
}
~~~

Vài phút sau, hệ thống bán hàng gọi `GET /v1/orders/ord-781` để kiểm tra trạng thái. Server vẫn biết đơn hàng `ord-781` tồn tại và đang `PENDING`. Vậy tại sao ta nói **HTTP là stateless**?

Vì **stateless không có nghĩa server không được lưu dữ liệu**. HTTP không tự bắt server duy trì một cuộc hội thoại ẩn giữa các request để hiểu thao tác tiếp theo. Trạng thái đơn hàng là **trạng thái tài nguyên/nghiệp vụ** có thể được lưu bền vững. Request mới cung cấp **định danh tài nguyên, thông tin xác thực và các dữ liệu cần thiết** để xử lý trong ngữ cảnh phù hợp.

Trong module **INTEGRATION_API_FUNDAMENTALS**, việc phân biệt các loại trạng thái này giúp thiết kế hợp đồng request–response giữa các hệ thống: cùng một URL có thể được nhiều client và nhiều máy chủ sử dụng, trong khi dữ liệu, xác thực, lỗi, retry, hiệu năng và tính tương thích vẫn phải rõ ràng.

**Sau bài học**, bạn có thể giải thích HTTP stateless là gì, phân biệt trạng thái request/phiên/tài nguyên/kết nối, thiết kế luồng nhiều bước có thể phục hồi, và đánh giá các lựa chọn session, token, cache, retry và lưu trữ.

## 2. “Stateless” trong HTTP thực sự có nghĩa gì?

Ở tầng ứng dụng, HTTP vận hành theo **các thông điệp request và response**. Mỗi request truyền phương thức, đích yêu cầu, metadata qua header và có thể có body. HTTP **không định nghĩa mặc định một phiên nghiệp vụ liên tục** mà server phải nhớ để diễn giải request tiếp theo.

Điều này có ba hệ quả quan trọng:

1. **Một request phải được diễn giải dựa trên thông tin có trong request và các tài nguyên/quy tắc đã công bố**, thay vì mặc định rằng nó là “bước thứ hai” sau một thông điệp nào đó.
2. **Các request riêng biệt không tự được nối thành một giao dịch nghiệp vụ**. Nếu muốn tạo đơn, xác nhận rồi thanh toán, API phải định nghĩa cách nhận diện đúng đơn và điều kiện chuyển trạng thái.
3. **Một ứng dụng vẫn có thể xây cơ chế phiên có trạng thái trên HTTP**, chẳng hạn dùng cookie phiên và bảng session trên server. Khi đó HTTP vẫn là giao thức truyền tải, còn ứng dụng đã bổ sung cơ chế quản lý trạng thái hội thoại.

Không nên đồng nhất ba câu sau:

| Phát biểu | Đánh giá |
| --- | --- |
| “HTTP không tự quản lý phiên nghiệp vụ giữa các request.” | **Đúng** theo cách hiểu stateless ở tầng giao thức ứng dụng |
| “Một HTTP server không thể nhớ bất kỳ điều gì.” | **Sai**: server có thể lưu tài nguyên, tài khoản, đơn hàng, cache, rate limit và session |
| “Một API chạy trên HTTP chắc chắn tuân thủ ràng buộc stateless của REST.” | **Sai**: ứng dụng có thể dựa vào session ẩn giữa các lời gọi |

### 2.1. Phân biệt HTTP stateless và ràng buộc REST stateless

**HTTP** mô tả cú pháp và ngữ nghĩa giao tiếp. **REST** là phong cách kiến trúc có ràng buộc riêng: trong một tương tác theo REST, **mỗi request từ client tới server phải chứa thông tin cần thiết để server hiểu và xử lý; server không lưu ngữ cảnh phiên tương tác của client để phụ thuộc vào request trước**. Server vẫn duy trì **trạng thái tài nguyên**.

Vì vậy, HTTP có thể **chuyển** một ứng dụng phụ thuộc session lưu ở server, nhưng thiết kế đó không thực hiện trọn vẹn ràng buộc stateless của REST. Ngược lại, một API dùng bearer token trong mỗi request và định danh tài nguyên rõ ràng có thể dễ đáp ứng ràng buộc này hơn, dù vẫn cần kiểm tra toàn bộ các ràng buộc khác nếu muốn đánh giá REST.

### 2.2. Kết nối lâu dài không làm HTTP thành stateful về nghiệp vụ

HTTP/1.1 có thể **tái sử dụng kết nối TCP**, HTTP/2 có thể **multiplex nhiều stream** trên một kết nối, còn HTTP/3 dùng cơ chế truyền tải QUIC. Các kết nối có trạng thái kỹ thuật như bắt tay bảo mật, điều khiển luồng hoặc thông số phiên truyền tải. Chúng không tự tạo ra một **phiên mua hàng** hoặc cam kết rằng request sau sẽ đến đúng máy đã xử lý request trước.

Không nên thiết kế giao dịch dựa vào giả định “hai request dùng cùng kết nối nên server sẽ nhớ giỏ hàng của tôi”. Kết nối có thể bị ngắt, được thay thế hoặc đi qua gateway và load balancer.

## 3. Năm loại trạng thái dễ bị nhầm lẫn

Từ “state” xuất hiện ở nhiều tầng khác nhau. Bảng sau giúp tách chúng khi đánh giá một API.

| Loại trạng thái | Ví dụ | Thường nằm ở đâu? | Có mâu thuẫn với HTTP stateless không? |
| --- | --- | --- | --- |
| **Trạng thái thông điệp/request** | Method, `orderId`, body, `Authorization`, `If-Match` | Trong request đang xử lý | Không; đây là thông tin client gửi |
| **Trạng thái truyền tải/kết nối** | TCP/TLS, stream HTTP/2, điều khiển luồng QUIC | Trong stack mạng, proxy, server | Không; đây là cơ chế truyền tải |
| **Trạng thái tài nguyên/nghiệp vụ** | Đơn `ord-781` đang `PAID`, tồn kho còn 12 | Database, dịch vụ nghiệp vụ | Không; HTTP không cấm lưu dữ liệu |
| **Trạng thái phiên tương tác** | “Người dùng này đang ở bước 2”, giỏ chỉ lưu theo session ID | Cookie/client, kho session phía server hoặc cả hai | HTTP cho phép ứng dụng tạo phiên; nhưng session ẩn ở server làm khó thỏa ràng buộc REST stateless |
| **Trạng thái vận hành/hỗ trợ** | Hạn mức theo tài khoản, khóa idempotency, cache, log, tiến trình job | Cache, kho dữ liệu, hệ thống quan sát | Không tự mâu thuẫn; cần xét request có phụ thuộc ngữ cảnh phiên ẩn không |

**Điểm phân biệt cốt lõi:** server lưu **đơn hàng `ord-781`** là lưu trạng thái của một **đối tượng nghiệp vụ có định danh**. Server nhớ “client vừa chọn đơn nào ở request trước” nhưng request hiện tại không nêu ID là lưu **ngữ cảnh hội thoại ẩn**.

Để kiểm tra một thiết kế, hãy hỏi: **Nếu request hiện tại được chuyển đến một máy chủ khác chưa từng gặp client, máy đó có đủ ngữ cảnh từ request, dữ liệu chia sẻ và hợp đồng để xử lý đúng không?** Nếu câu trả lời là “phải chạy request trước trên đúng máy này”, thiết kế đang phụ thuộc vào trạng thái phiên cục bộ.

## 4. Ví dụ luồng hai bước: phiên ẩn và tài nguyên rõ ràng

### 4.1. Luồng dựa vào trí nhớ ngầm của server

Hãy xem một API giả định:

~~~http
POST /v1/checkout/select-order HTTP/1.1
Cookie: sid=sess-123
Content-Type: application/json

{ "orderId": "ord-781" }
~~~

Sau đó:

~~~http
POST /v1/checkout/confirm HTTP/1.1
Cookie: sid=sess-123
~~~

Trong ví dụ này, `confirm` không chỉ ra đơn nào được xác nhận. Server phải đọc **trạng thái phiên** gắn với `sid` và tin rằng trước đó đã có bước chọn đơn. Luồng vẫn có thể chạy trên HTTP, nhưng phát sinh các câu hỏi khó:

- Request `confirm` đến trước `select-order` sẽ ra sao?
- Hai tab trình duyệt cùng session chọn hai đơn khác nhau thì đơn nào được xác nhận?
- Nếu session nằm trong RAM một máy và request kế tiếp tới máy khác thì sao?
- Nếu session hết hạn ngay trước bước xác nhận, client có biết cách phục hồi không?
- Sau lỗi timeout, client có thể xác định thao tác nào đã hoàn tất không?

Một hệ thống có thể quyết định sử dụng server-side session vì lý do phù hợp, nhưng phải công bố vòng đời và xử lý các trường hợp trên. Đây không phải lỗi cú pháp HTTP; đây là **lựa chọn thiết kế trạng thái ứng dụng**.

### 4.2. Mô hình hóa quy trình bằng tài nguyên có định danh

Một phương án khác là tạo **checkout resource**:

~~~http
POST /v1/checkouts HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "orderId": "ord-781" }
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/checkouts/chk-51
Content-Type: application/json

{
  "id": "chk-51",
  "orderId": "ord-781",
  "status": "READY"
}
~~~

Bước xác nhận mang định danh rõ:

~~~http
POST /v1/checkouts/chk-51/confirmations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-confirm-chk-51

{ "acceptedTermsVersion": "2026-11" }
~~~

Server xử lý request dựa trên quyền người gọi, nội dung request và trạng thái **checkout `chk-51`** được lưu như tài nguyên. Client có thể dùng `GET /v1/checkouts/chk-51` để xem tiến trình; máy chủ bất kỳ có quyền truy cập dữ liệu liên quan đều có thể xử lý theo cùng hợp đồng.

Đường dẫn `confirmations`, trường `acceptedTermsVersion` và `Idempotency-Key` ở đây chỉ là **thiết kế minh họa**. Một API thực tế phải quy định schema, khả năng lặp thao tác, xung đột trạng thái, quyền và thời gian lưu tài nguyên. Chỉ thêm một header tên `Idempotency-Key` chưa làm server tự động chống trùng.

### 4.3. Stateless không loại bỏ workflow nhiều bước

Hệ thống vẫn có thể có các trạng thái `READY → CONFIRMED → COMPLETED`, kiểm tra chuyển trạng thái và lưu lịch sử. Sự khác biệt là **workflow được biểu diễn và nhận diện tường minh**, thay vì dựa vào một ngữ cảnh vô hình chỉ tồn tại trong một phiên kết nối.

~~~text
Client                       API/nguồn dữ liệu
   |                                 |
   |-- POST /checkouts ------------->| tạo tài nguyên chk-51
   |<-- 201 + Location --------------|
   |                                 |
   |-- GET /checkouts/chk-51 ------->| đọc trạng thái READY
   |<-- 200 + trạng thái ------------|
   |                                 |
   |-- POST /checkouts/chk-51/confirmations -->
   |<-- 2xx hoặc lỗi nghiệp vụ theo hợp đồng
   |                                 |
   |-- GET /checkouts/chk-51 ------->| đọc trạng thái mới
   |<-- 200 + trạng thái ------------|
~~~

## 5. Xác thực: cookie, server session và token

Một API phải xác định **ai đang gọi và có quyền làm gì**. Stateless không đồng nghĩa “không cần đăng nhập”, “phải dùng JWT” hay “không được dùng cookie”.

### 5.1. Cookie và phiên ở server

Một ứng dụng web có thể đăng nhập rồi nhận:

~~~http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-session-id; Secure; HttpOnly; SameSite=Lax; Path=/
Content-Type: application/json

{ "signedIn": true }
~~~

Ở các request sau, trình duyệt gửi cookie phù hợp:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.com
Cookie: sid=opaque-session-id
~~~

Server tra `sid` trong kho session để xác định danh tính, quyền và thời hạn phiên. Đây là **cơ chế stateful ở tầng ứng dụng** và hoàn toàn có thể triển khai trên HTTP. Nếu kho session chỉ nằm trên một máy, chuyển request giữa các máy có thể cần **session affinity** hoặc lưu session trong một kho dùng chung; mỗi lựa chọn có chi phí và điểm lỗi riêng.

Trong ví dụ cookie, `Secure` giúp cookie chỉ được gửi qua kết nối an toàn phù hợp; `HttpOnly` hạn chế truy cập từ JavaScript; `SameSite` hỗ trợ hạn chế một số ngữ cảnh cross-site. Các thuộc tính này **không thay thế** HTTPS, kiểm tra phân quyền và các biện pháp chống **CSRF** khi xác thực bằng cookie. Chế độ `SameSite` cần chọn theo ứng dụng và luồng đăng nhập.

### 5.2. Bearer token trong mỗi request

Một API tích hợp giữa hệ thống thường yêu cầu mỗi request gửi:

~~~http
GET /v1/orders/ord-781 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Server dùng token, cấu hình và dữ liệu liên quan để xác thực bên gọi rồi kiểm tra quyền với đơn `ord-781`. Token có thể là **chuỗi opaque** cần tra cứu hoặc **token có cấu trúc** như JWT đã ký, tùy kiến trúc xác thực.

**JWT không tự biến toàn hệ thống thành stateless tuyệt đối.** Một số xác minh JWT có thể làm cục bộ khi có khóa phù hợp, nhưng hệ thống có thể vẫn cần dữ liệu về quyền, thu hồi token, thay đổi tài khoản, khóa ký, tenant hoặc chính sách truy cập. JWT còn cần kiểm tra chữ ký, `iss`, `aud`, thời hạn và các ràng buộc liên quan; không chỉ giải mã payload rồi tin kết quả.

Ngược lại, **opaque token** cần tra cứu hoặc introspection vẫn có thể được gửi độc lập trong mỗi request. Việc cần kho xác thực dùng chung khác với việc server phải nhớ “client đang ở bước nào của hội thoại trước”.

### 5.3. Stateless và authentication có hai câu hỏi khác nhau

| Câu hỏi | Trọng tâm |
| --- | --- |
| Request hiện tại có đủ thông tin để được hiểu? | **Ngữ cảnh request / ràng buộc stateless** |
| Danh tính này có hợp lệ không? | **Authentication** |
| Danh tính có được xem đơn `ord-781` không? | **Authorization** |
| Có phải gửi credential hợp lệ ở các request sau không? | **Hợp đồng cơ chế xác thực** |

Nếu thiếu hoặc sai thông tin xác thực, API có thể trả **401 Unauthorized** và challenge `WWW-Authenticate` phù hợp với cơ chế HTTP authentication. Nếu danh tính hợp lệ nhưng không có quyền trên tài nguyên, thường trả **403 Forbidden**, hoặc 404 khi chính sách yêu cầu che giấu sự tồn tại tài nguyên.

Không đưa token vào URL/query string vì URL thường xuất hiện trong log, lịch sử và các thành phần trung gian. Không ghi bí mật vào response lỗi. Mỗi request phải kiểm tra quyền trên **đúng tài nguyên/tenant**, dù client đã được xác thực trước đó.

## 6. Trạng thái nghiệp vụ vẫn cần được lưu và kiểm soát nhất quán

HTTP stateless không bảo đảm dữ liệu trên server đúng hay an toàn trước cạnh tranh. Ví dụ, hai hệ thống cùng cập nhật địa chỉ giao hàng; nếu không kiểm tra phiên bản, thay đổi sau có thể vô tình ghi đè thay đổi trước.

Một API có thể dùng **ETag và If-Match** để thực hiện cập nhật có điều kiện:

~~~http
GET /v1/orders/ord-781 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "ord-781-v4"
Cache-Control: private, no-store

{
  "id": "ord-781",
  "status": "PENDING",
  "deliveryNote": "Giao giờ hành chính"
}
~~~

Client gửi cập nhật dựa trên phiên bản đã đọc:

~~~http
PATCH /v1/orders/ord-781 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "ord-781-v4"

{ "deliveryNote": "Giao sau 17 giờ" }
~~~

Nếu tài nguyên đã được người khác cập nhật lên phiên bản mới, server có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Resource version changed",
  "status": 412,
  "detail": "Dữ liệu đã đổi; cần tải phiên bản mới trước khi cập nhật.",
  "code": "RESOURCE_VERSION_CHANGED"
}
~~~

Trong ví dụ này, client **mang điều kiện phiên bản trong request hiện tại**. Server dùng **trạng thái bền vững của tài nguyên** để quyết định có cho cập nhật hay không. Điều đó vẫn phù hợp với cách thiết kế không phụ thuộc một phiên hội thoại ẩn.

**Lưu ý:** `If-Match` thường sử dụng strong ETag để kiểm tra điều kiện ghi. `PATCH` và media type `application/merge-patch+json` phải được API công bố là có hỗ trợ; không được tự suy ra từ đường dẫn. ETag không thay thế transaction, kiểm tra quyền và quy tắc nghiệp vụ.

### 6.1. Một request độc lập không có nghĩa các request không liên quan

Client có thể gửi ID đơn hàng, transaction ID hoặc `requestId` từ response trước để tham chiếu dữ liệu có thật. **Phụ thuộc dữ liệu được mô tả tường minh** khác với **phụ thuộc hội thoại ẩn**. Ví dụ, request thứ hai dùng ID đơn được tạo ở request thứ nhất là bình thường; vấn đề chỉ xuất hiện nếu server yêu cầu “phải gọi đúng request đầu trên đúng tiến trình” mà hợp đồng không cho biết.

### 6.2. Trạng thái ứng dụng không đồng nghĩa trạng thái chỉ nằm ở client

Có thể có **state trên client** như giỏ hàng tạm, lựa chọn màn hình hoặc token; có thể có **state trên server** như đơn hàng, giỏ hàng có định danh, tiến trình job hoặc quyết định nghiệp vụ. Nơi lưu tùy tính chất dữ liệu, bảo mật, nhất quán, khả năng phục hồi và nhu cầu phối hợp nhiều thiết bị.

Nếu client giữ giá bán, quyền truy cập hoặc kết quả thanh toán trong dữ liệu gửi lên, server vẫn phải xác minh những giá trị quan trọng. Stateless không có nghĩa “tin mọi trạng thái client gửi”.

## 7. Timeout và retry: request độc lập không có nghĩa thao tác chưa chạy

Một lỗi tư duy phổ biến là: “Tôi không nhận response, vậy server chưa làm gì và có thể gửi lại”. Thực tế:

~~~text
Client                     API                     Database
   |                        |                         |
   |-- POST /orders ------->|                         |
   |                        |-- INSERT order -------->|
   |                        |<-- COMMIT thành công ----|
   |     mất kết nối        |                         |
   X<-- 201 Created --------|                         |
   |                        |                         |
   |-- POST /orders lại --->|   Có thể tạo đơn thứ hai |
~~~

HTTP không tự bảo đảm **exactly-once execution** của hành động nghiệp vụ. Khi gặp timeout, có thể xảy ra ít nhất ba tình huống: server chưa nhận request; server nhận nhưng xử lý thất bại; hoặc server đã hoàn tất nhưng response bị mất. Client thường **không thể biết chắc** chỉ từ lỗi mạng.

### 7.1. Dùng idempotency theo hợp đồng

Một API có thể hỗ trợ header `Idempotency-Key` để nhận diện nhiều lần gửi lại của **cùng một ý định nghiệp vụ**:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-create-781

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "BOOK-01", "quantity": 2 }]
}
~~~

Khi triển khai cơ chế này, server cần quyết định rõ:

1. **Phạm vi duy nhất của khóa:** theo tài khoản/đối tác, operation hay toàn hệ thống?
2. **Thời hạn lưu khóa:** giữ kết quả bao lâu và client được retry trong khoảng nào?
3. **Khóa trùng nhưng payload khác:** từ chối bằng lỗi hợp đồng hay xử lý theo quy tắc nào?
4. **Request đang xử lý:** trả trạng thái nào và client tra cứu bằng cách nào?
5. **Tính nguyên tử:** ghi nhận khóa và tác dụng phụ phải được phối hợp để tránh xử lý trùng khi nhiều request đồng thời.

Đây là cơ chế **ở tầng ứng dụng**, có thể cần lưu trạng thái khóa trong database hoặc kho dùng chung. Nó **không mâu thuẫn** với HTTP stateless: request tự mang ID ý định, còn server tra cứu **trạng thái giao dịch được nhận diện**.

Một lựa chọn bổ sung là `externalOrderId` duy nhất theo đối tác, kết hợp API tra cứu đơn hàng. Không nên giả định chỉ vì một trường tên giống ID mà server đã có ràng buộc duy nhất.

### 7.2. Đặc tính safe và idempotent của phương thức

| Phương thức | Ngữ nghĩa thường dùng | Khả năng retry |
| --- | --- | --- |
| **GET** | Đọc tài nguyên, *safe* và idempotent theo HTTP | Thường có thể retry lỗi tạm thời nếu hợp đồng và tải cho phép |
| **PUT** | Thay thế/tạo trạng thái tài nguyên đích, idempotent theo hiệu ứng yêu cầu | Có thể an toàn hơn khi retry cùng request, nhưng vẫn cần xét điều kiện/race |
| **DELETE** | Yêu cầu xóa liên kết tài nguyên, idempotent theo hiệu ứng yêu cầu | Các lần gọi có thể trả status khác nhau nhưng hiệu ứng mục tiêu không đổi |
| **POST** | Gửi nội dung để tài nguyên xử lý; không mặc nhiên idempotent | Cần chính sách chống trùng hoặc tra cứu kết quả với thao tác ghi |
| **PATCH** | Thực hiện thay đổi một phần; không mặc nhiên idempotent | Phụ thuộc ngữ nghĩa phép thay đổi và điều kiện cập nhật |

**Idempotent** nghĩa là nhiều lần gửi cùng request có **hiệu ứng dự kiến** như một lần, không có nghĩa các response phải giống nhau hoặc không có log phát sinh. `POST` không tự trở thành idempotent chỉ vì chạy trên HTTP hay API được gắn nhãn RESTful.

Khi retry, client cần phân biệt lỗi yêu cầu cố định (validation, thiếu quyền) với sự cố tạm thời (503, timeout). Chính sách phải giới hạn số lần, tổng thời gian và áp dụng **exponential backoff + jitter** khi phù hợp để tránh khuếch đại tải.

## 8. Cache: một loại trạng thái hữu ích của HTTP

Stateless không đồng nghĩa “không được cache”. Cache lưu **biểu diễn đã nhận** theo quy tắc HTTP để giảm độ trễ và số lượt gọi về nguồn.

Ví dụ với danh mục công khai:

~~~http
GET /v1/catalog HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v8"

{
  "version": 8,
  "products": [
    { "id": "BOOK-01", "name": "Sổ tay" }
  ]
}
~~~

Nếu client đã có bản biểu diễn với ETag đó, nó có thể xác minh:

~~~http
GET /v1/catalog HTTP/1.1
If-None-Match: "catalog-v8"
~~~

Khi biểu diễn chưa đổi, server có thể trả **304 Not Modified** và không gửi lại body. Client tái sử dụng bản lưu. Khi dữ liệu đổi, server trả 200 cùng biểu diễn/ETag mới. Đây là **trạng thái cache**, không phải server nhớ “client đang ở bước mấy”.

Với dữ liệu người dùng hoặc thông tin nhạy cảm, cần dùng quy tắc cache phù hợp như `Cache-Control: private` hay `no-store` tùy mức bảo vệ và yêu cầu ứng dụng. Header `Authorization` và các quy tắc shared cache phải được cân nhắc theo HTTP; không công bố response cá nhân là `public` chỉ để tăng hiệu năng.

Ngoài cache HTTP, hệ thống có thể dùng cache nội bộ để lưu tra cứu quyền, dữ liệu thường đọc hoặc kết quả tính toán. Cache nội bộ phải có chính sách làm mới và cô lập tenant, nhưng sự tồn tại của cache không tự biến HTTP thành giao thức có session.

## 9. Stateless giúp mở rộng hệ thống, nhưng vẫn cần kiến trúc dữ liệu

Xét một API được chạy trên nhiều instance sau load balancer:

~~~text
                          +---------------------+
Client ---- HTTP -------->|    Load Balancer    |
                          +---+------+-----+----+
                              |      |     |
                              v      v     v
                            API A  API B  API C
                              |      |     |
                              +------+-----+
                                     |
                                     v
                           Database / kho dùng chung
~~~

Nếu request mang đủ thông tin và mỗi instance có thể truy cập các tài nguyên cần thiết, load balancer có thể điều phối tới nhiều máy mà **không cần nhớ client đã đi vào máy nào trước đó**. Đây là lợi ích kiến trúc thường gắn với stateless: dễ cân bằng tải, phục hồi instance và triển khai thay thế.

Tuy nhiên:

- **Dữ liệu nghiệp vụ vẫn cần nhất quán.** Hai instance cùng sửa một đơn có thể gặp race condition; cần giao dịch, version check hoặc phối hợp phù hợp.
- **Kho session dùng chung** có thể giúp ứng dụng stateful chạy trên nhiều máy, nhưng thêm phụ thuộc về khả năng sẵn sàng và độ trễ.
- **Sticky session/session affinity** có thể giảm việc chuyển instance trong một số mô hình, nhưng tạo phụ thuộc vào một máy và làm phục hồi sau sự cố phức tạp hơn.
- **Cache, rate limit và idempotency** có thể phải phối hợp trên nhiều instance; nếu chỉ giữ trong RAM mỗi instance, các giới hạn và bảo đảm chống trùng có thể không nhất quán.
- **Stateless không tự bảo đảm nhanh hoặc không lỗi.** Mỗi request có thể phải truy vấn database, xác thực token hoặc gọi service khác. Cần cân nhắc latency, tải, timeout, circuit breaker và khả năng quan sát.

Một API có thể stateless ở tầng xử lý request nhưng sử dụng những thành phần **có trạng thái bền vững** ở phía sau. Phần trạng thái này là thiết yếu cho nghiệp vụ và phải được thiết kế về khả năng chịu lỗi.

### 9.1. Request ID và tracing không phải session nghiệp vụ

Một gateway có thể thêm `X-Request-Id` hoặc trace context cho mỗi request. Các định danh này giúp nối log/tracing qua nhiều dịch vụ và điều tra 500/503; chúng **không chứng minh danh tính người dùng** và không nên được dùng làm credential. Có thể có nhiều request của cùng một quy trình nghiệp vụ nhưng mỗi request vẫn mang request ID riêng.

### 9.2. Rate limit cần trạng thái, nhưng không làm mất tính độc lập request

Để giới hạn “60 request/phút cho mỗi client”, server phải theo dõi số lượt gọi trong cửa sổ thời gian. Đây là **trạng thái vận hành**, không phải ngữ cảnh hội thoại ẩn kiểu “bước tiếp theo của giỏ hàng”. Khi vượt hạn mức, API có thể trả **429 Too Many Requests**, tùy hợp đồng có `Retry-After`. Trong môi trường nhiều instance, bộ đếm hạn mức cần có cơ chế phối hợp hoặc phân bổ phù hợp.

## 10. Tình huống: xử lý đơn hàng bất đồng bộ mà vẫn rõ trạng thái

Một thao tác dài như tạo vận đơn hoặc xuất báo cáo không nhất thiết phải hoàn tất trong cùng kết nối HTTP. API có thể nhận request rồi tạo **tài nguyên job**:

~~~http
POST /v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: report-partner-a-2026-11

{ "month": "2026-11" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-507
Content-Type: application/json

{
  "jobId": "job-507",
  "status": "QUEUED",
  "statusUrl": "/v1/report-jobs/job-507"
}
~~~

Client tra cứu ở một request khác:

~~~http
GET /v1/report-jobs/job-507 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response có thể cho biết job đang `RUNNING`, đã `SUCCEEDED` hoặc `FAILED`. Những giá trị này là **trạng thái nghiệp vụ của job**, được server lưu và công bố. Client không phải giữ kết nối mở để server nhớ request trước; chỉ cần biết ID job, quyền truy cập và quy tắc polling.

**202 Accepted** nghĩa là request đã được chấp nhận để xử lý; nó **không bảo đảm** job sẽ hoàn tất thành công. Hợp đồng cần mô tả các trạng thái cuối, thời hạn lưu kết quả, giới hạn polling, cách truy xuất báo cáo và xử lý khi job thất bại. Không biến `202` thành một thông báo giả “báo cáo đã tạo xong”.

## 11. Thiết kế lỗi và khả năng phục hồi theo ngữ cảnh request

Một client tích hợp cần phân biệt **request không hợp lệ**, **thiếu xác thực**, **thiếu quyền**, **xung đột trạng thái** và **sự cố hệ thống**. Điều đó không phụ thuộc API có dùng session hay không.

| Tình huống | HTTP status thường phù hợp | Hành động của client |
| --- | --- | --- |
| Thiếu/không hợp lệ thông tin xác thực | **401 Unauthorized** | Lấy credential hợp lệ theo luồng được phép |
| Có danh tính nhưng thiếu quyền với đơn | **403 Forbidden** hoặc 404 để ẩn tài nguyên | Kiểm tra quyền; không lặp vô hạn |
| Request thiếu ID hoặc có dữ liệu sai | **400 Bad Request** hoặc **422 Unprocessable Content** tùy hợp đồng | Sửa request |
| Đơn ở trạng thái không cho phép xác nhận | **409 Conflict** | Đọc lại trạng thái và điều chỉnh quy trình |
| `If-Match` không còn đúng | **412 Precondition Failed** | Tải phiên bản tài nguyên mới |
| Vượt hạn mức | **429 Too Many Requests** | Giảm tốc và tuân theo hướng chờ nếu có |
| Dịch vụ tạm không sẵn sàng | **503 Service Unavailable** | Cân nhắc retry có kiểm soát và an toàn |
| Gateway đợi upstream quá lâu | **504 Gateway Timeout** | Không kết luận được tác dụng phụ đã xảy ra hay chưa |

Một cấu trúc lỗi nhất quán như **Problem Details** (RFC 9457) có thể cung cấp `type`, `title`, `status`, `detail` và mã mở rộng `code` hoặc `requestId` do API quy định. Tránh dùng message hiển thị cho người dùng làm điều kiện phân nhánh chương trình, vì câu chữ có thể thay đổi hoặc được bản địa hóa.

Với request đã được xử lý một phần hoặc kết nối mất giữa chừng, **mã lỗi mạng/timeout không phản ánh chắc chắn trạng thái nghiệp vụ**. Cần cơ chế tra cứu và chống trùng theo hợp đồng.

## 12. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Stateless nghĩa là server không lưu được đơn hàng.” | Server vẫn lưu tài nguyên; stateless nói về ngữ cảnh phiên tương tác |
| “HTTP/2 giữ một kết nối nên HTTP trở thành stateful về nghiệp vụ.” | Kết nối/stream có trạng thái truyền tải, không tự tạo phiên nghiệp vụ |
| “Không thể dùng cookie trên HTTP stateless.” | Cookie là cơ chế bổ sung trạng thái ứng dụng; HTTP hỗ trợ truyền cookie |
| “Dùng cookie luôn đồng nghĩa server lưu session.” | Cookie có thể chứa giá trị tự mô tả hoặc ID trỏ vào kho session; tùy thiết kế |
| “Dùng JWT thì hệ thống hoàn toàn stateless và an toàn.” | Còn quyền, thu hồi token, key rotation, lưu trữ và kiểm tra claim |
| “Stateless nghĩa là không cần database hoặc cache.” | Dữ liệu bền vững và cache vẫn cần cho nghiệp vụ/hiệu năng |
| “Mỗi request độc lập nên có thể retry mọi POST.” | Request độc lập không bảo đảm thao tác idempotent hay chưa được xử lý |
| “Đã gọi bước 1 thì bước 2 không cần gửi ID.” | Nếu bước 2 phụ thuộc tài nguyên, phải nhận diện nó qua hợp đồng rõ ràng |
| “Một hệ thống stateless không có rate limit.” | Giới hạn tốc độ là trạng thái vận hành có thể lưu ngoài request handler |
| “HTTP stateless đồng nghĩa mọi API HTTP đều là RESTful.” | REST có ràng buộc kiến trúc riêng và nhiều điều kiện khác |

## 13. Bài tập tình huống

### Tình huống A: hai máy chủ xử lý hai request

Client gửi `POST /v1/checkouts` và nhận `chk-51` từ API A. Lần sau, load balancer chuyển `POST /v1/checkouts/chk-51/confirmations` sang API B. API B đọc được dữ liệu `chk-51` từ database dùng chung.

**Câu hỏi:** Việc API B chưa từng gặp client có nhất thiết gây lỗi không?

**Giải thích:** Không. Nếu request mang ID, credential và nội dung cần thiết, API B có thể xác thực, kiểm tra quyền và truy vấn trạng thái tài nguyên trong database. Cần kiểm soát tính nhất quán và tác dụng phụ, nhưng không phải “nhớ” client từ lần trước.

### Tình huống B: một request không gửi ID

Client lần đầu gọi `POST /select-order` để server lưu `ord-781` trong session. Lần sau gọi `POST /confirm` mà không nêu đơn nào. Trên server mới, session chỉ nằm trong RAM máy cũ.

**Câu hỏi:** Vấn đề nằm ở HTTP hay cách thiết kế ứng dụng?

**Giải thích:** Là **phụ thuộc trạng thái phiên cục bộ** do ứng dụng lựa chọn. HTTP vẫn truyền request hợp lệ, nhưng kiến trúc không thể xử lý độc lập trên máy khác nếu không có session affinity/kho dùng chung hoặc thay đổi hợp đồng để gửi ID tài nguyên rõ ràng.

### Tình huống C: retry sau timeout

Client dùng `POST /v1/orders` để tạo đơn. Server đã commit nhưng response bị mất. Client định gửi lại cùng body mà không có khóa chống trùng.

**Câu hỏi:** “HTTP stateless” có bảo đảm đơn không bị tạo hai lần?

**Giải thích:** Không. Stateless không phải cơ chế đảm bảo exactly-once. Cần idempotency theo hợp đồng hoặc API tra cứu kết quả bằng định danh nghiệp vụ duy nhất.

### Tình huống D: JWT và quyền thay đổi

Một token JWT chưa hết hạn được client gửi mỗi request, nhưng người dùng vừa bị thu hồi quyền xem đơn hàng.

**Câu hỏi:** Nếu xác thực chữ ký JWT thành công, có thể mặc định cho phép xem đơn không?

**Giải thích:** Không. Hệ thống phải áp dụng chính sách quyền đã thiết kế. Có thể cần kiểm tra quyền hiện hành, cách thu hồi token hoặc chấp nhận một cửa sổ hiệu lực được xác định rõ; chỉ xác minh chữ ký không trả lời đầy đủ câu hỏi phân quyền.

## 14. Checklist khi thiết kế HTTP API theo hướng stateless

- [ ] Mỗi request có đủ định danh tài nguyên, dữ liệu và ngữ cảnh xác thực cần thiết.
- [ ] Server phân biệt rõ **trạng thái tài nguyên** và **trạng thái phiên tương tác**.
- [ ] Quy trình nhiều bước có ID/trạng thái công bố và cách tiếp tục sau gián đoạn.
- [ ] Không phụ thuộc việc request tiếp theo đến đúng instance hoặc cùng kết nối, trừ khi đó là một ràng buộc có chủ ý được chấp thuận và tài liệu hóa.
- [ ] Nếu dùng cookie/session, có chính sách TTL, lưu trữ, bảo vệ cookie, CSRF và phục hồi khi session hết hạn.
- [ ] Nếu dùng bearer/JWT, có kiểm tra chữ ký/claim và phân quyền hiện hành phù hợp.
- [ ] Thao tác ghi có quy tắc chống trùng, kiểm tra điều kiện cập nhật và tra cứu kết quả sau timeout.
- [ ] Cache/ETag có chính sách đúng về độ mới, quyền truy cập và dữ liệu nhạy cảm.
- [ ] Rate limit, timeout, retry và cách xử lý 429/503/504 được công bố rõ.
- [ ] Mã HTTP và payload lỗi nhất quán để client quyết định hành động mà không suy diễn từ câu chữ.
- [ ] Log/tracing hỗ trợ theo dõi request mà không coi request ID là thông tin xác thực.
- [ ] Có kiểm thử load balancing, request sau timeout, race condition và thay đổi trạng thái nghiệp vụ.

## 15. Ghi nhớ

**HTTP stateless** nói rằng giao thức không tự duy trì một phiên nghiệp vụ giữa các request. **REST stateless** là ràng buộc kiến trúc chặt hơn về việc mỗi request mang đủ ngữ cảnh tương tác, trong khi server vẫn có thể lưu tài nguyên và dữ liệu nghiệp vụ. **Kết nối mạng, session đăng nhập, token, giỏ hàng, đơn hàng, cache, idempotency và bộ đếm giới hạn** là những loại trạng thái khác nhau cần được hiểu đúng theo tầng.

Thiết kế API tích hợp tốt không tìm cách “xóa hết trạng thái”, mà xác định **trạng thái nào tồn tại, ai sở hữu, được nhận diện bằng gì, sống bao lâu và phục hồi thế nào**. Khi các quy tắc đó rõ ràng, client và server có thể xử lý request–response, lỗi, retry, bảo mật, hiệu năng và thay đổi phiên bản một cách có thể dự đoán.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 6265 (*HTTP State Management Mechanism*, cookie); RFC 9457 (*Problem Details for HTTP APIs*); Roy T. Fielding, *Architectural Styles and the Design of Network-based Software Architectures*, Chương 5 (REST). Endpoint, chính sách và dữ liệu trong bài là ví dụ minh họa, cần xác nhận lại với hợp đồng API thực tế.
