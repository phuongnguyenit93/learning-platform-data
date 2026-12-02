# REST như một phong cách kiến trúc và giới hạn của nhãn RESTful

## 1. Vì sao cần hiểu REST trước khi thiết kế API?

Trong các dự án tích hợp, ta thường nghe câu “Hệ thống có REST API rồi, chỉ cần gọi URL và gửi JSON”. Cách mô tả này giúp hình dung một giao diện HTTP quen thuộc nhưng **chưa đủ để hiểu kiến trúc, cách sử dụng hay mức độ tương thích** của API. Hai dịch vụ đều được gọi là “RESTful” vẫn có thể khác nhau đáng kể: một dịch vụ tận dụng mã HTTP, cache và liên kết điều hướng; dịch vụ khác dùng một endpoint `POST /api` với body chứa tên hàm cần gọi.

**REST** (*Representational State Transfer*) là một **phong cách kiến trúc** được Roy Fielding mô tả trong luận án năm 2000. REST xác định các **ràng buộc kiến trúc** đối với cách các thành phần của hệ thống phân tán tương tác. Mục tiêu là đạt những đặc tính như khả năng mở rộng, tính độc lập giữa các thành phần, khả năng quan sát và khả năng tiến hóa. REST **không phải** là giao thức mới, thư viện lập trình, định dạng JSON hay bộ quy tắc bắt buộc mọi URL phải dùng danh từ.

Trong module **INTEGRATION_API_FUNDAMENTALS**, điều quan trọng là nhìn API như **hợp đồng giao tiếp giữa các hệ thống**: request–response, dữ liệu, HTTP, lỗi, bảo mật, độ tin cậy, hiệu năng và tương thích phải cùng được thiết kế. REST có thể giúp xây hợp đồng đó, nhưng chỉ gắn nhãn “RESTful” không chứng minh rằng các cam kết này đã rõ ràng.

Sau bài học, bạn sẽ có thể:

1. Trình bày các ràng buộc chính tạo nên phong cách REST.
2. Phân biệt **resource**, **representation** và **thao tác HTTP**.
3. Giải thích vì sao **uniform interface**, đặc biệt **hypermedia**, là trọng tâm thường bị bỏ qua khi gọi một API là RESTful.
4. Nhận diện giới hạn của nhãn “RESTful”, đánh giá một thiết kế HTTP API theo nhu cầu tích hợp thực tế.

## 2. REST là tập hợp các ràng buộc kiến trúc

REST được hình thành bằng cách kết hợp các ràng buộc dưới đây. Mỗi ràng buộc ảnh hưởng đến mức độ kết nối lỏng lẻo giữa client, server và các thành phần trung gian.

| Ràng buộc | Ý nghĩa | Lợi ích mong muốn và điều cần lưu ý |
| --- | --- | --- |
| **Client–server** | Tách trách nhiệm giao diện/phía gọi khỏi nơi quản lý dữ liệu và xử lý nghiệp vụ | Hai bên phát triển tương đối độc lập; vẫn cần hợp đồng ổn định |
| **Stateless** | Mỗi request chứa đủ ngữ cảnh cần thiết để server hiểu và xử lý; server không dựa vào trạng thái phiên tương tác của client từ request trước | Dễ mở rộng nhiều máy xử lý; client phải truyền ngữ cảnh xác thực, tham số... khi cần |
| **Cache** | Phản hồi phải cho biết có thể được lưu và tái sử dụng hay không theo ngữ nghĩa cache | Giảm độ trễ và tải; cần kiểm soát tính mới và dữ liệu nhạy cảm |
| **Uniform interface** | Các thành phần giao tiếp qua một giao diện nhất quán với những ràng buộc con | Tăng khả năng hiểu và thay thế thành phần, giảm phụ thuộc vào triển khai nội bộ |
| **Layered system** | Client tương tác qua các lớp mà không cần biết mọi lớp ở phía sau | Có thể thêm gateway, proxy, cache hoặc lớp bảo mật |
| **Code-on-demand** *(tùy chọn)* | Server có thể cung cấp mã để client thực thi khi phù hợp | Có thể mở rộng hành vi client; không bắt buộc với REST API |

**Điểm cần phân biệt:** một hệ thống dùng HTTP và JSON vẫn có thể chỉ áp dụng một phần các ràng buộc trên. Việc đánh giá theo ràng buộc cụ thể sẽ chính xác hơn khẳng định “có REST” hay “không REST” chỉ dựa vào URL.

### 2.1. Client–server: chia rõ trách nhiệm

Ví dụ, dịch vụ đơn hàng sở hữu quy tắc tạo và chuyển trạng thái đơn; ứng dụng bán hàng quyết định cách trình bày dữ liệu cho người dùng. Bên gọi biết **hợp đồng bên ngoài**, không cần biết server dùng SQL, NoSQL hay gọi tiếp những dịch vụ nào.

Tách trách nhiệm giúp hai đội triển khai độc lập, nhưng **không** có nghĩa bên cung cấp được phép thay đổi tùy ý tên trường, ý nghĩa trạng thái, mã lỗi hoặc chính sách bảo mật. Chính những thứ đó là ranh giới hợp đồng cần giữ ổn định.

### 2.2. Stateless: server vẫn có dữ liệu và trạng thái nghiệp vụ

Một ngộ nhận thường gặp là “REST phải không có trạng thái”. Thực tế, **stateless nói về trạng thái của phiên tương tác giữa client và server**: request hiện tại không được phụ thuộc vào việc server nhớ một bước tương tác riêng của client từ request trước.

Ví dụ không phù hợp với tinh thần stateless:

~~~text
Request 1: POST /start-checkout   -> server lưu "giỏ đang chọn" chỉ trong phiên
Request 2: POST /confirm         -> server phải nhớ request 1 của đúng phiên đó
~~~

Một phương án dễ phân tán hơn:

~~~text
POST /checkouts
  -> Tạo tài nguyên checkout, trả về /checkouts/chk-51

POST /checkouts/chk-51/confirmations
  -> Request chỉ rõ tài nguyên cần xử lý và mang thông tin truy cập cần thiết
~~~

Server **vẫn có thể lưu** đơn hàng, checkout, token hoặc dữ liệu nghiệp vụ lâu dài. Ràng buộc stateless không cấm lưu dữ liệu, không buộc mọi ứng dụng dùng JWT và cũng không có nghĩa người dùng phải đăng nhập lại ở mọi thao tác. Điều cốt lõi là server có thể hiểu từng request từ chính thông tin của nó và trạng thái tài nguyên được quản lý, thay vì một hội thoại ẩn phụ thuộc vào máy chủ xử lý request trước.

### 2.3. Cache: phản hồi phải có ngữ nghĩa lưu trữ rõ ràng

HTTP có cơ chế cache cho những response thích hợp, nhưng REST **không có nghĩa mọi GET được lưu vô hạn**. Server cần công bố quy tắc qua header như `Cache-Control`, `ETag`, `Last-Modified` và client hoặc cache trung gian phải áp dụng đúng ngữ nghĩa HTTP.

Ví dụ một tài nguyên công khai có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-catalog-v8"

{
  "version": 8,
  "products": [
    { "id": "p-1", "name": "Sổ tay" }
  ]
}
~~~

`public, max-age=60` cho phép các cache phù hợp tái sử dụng response trong 60 giây theo điều kiện áp dụng. Với dữ liệu cá nhân hoặc kết quả theo quyền truy cập, cần quyết định rõ `private` hay `no-store`; không dùng cấu hình cho dữ liệu công khai một cách máy móc. Response có `Authorization` cũng chịu các quy tắc hạn chế riêng đối với shared cache.

Cache cải thiện hiệu năng và khả năng chịu tải, nhưng nếu chính sách không xét tính nhất quán và quyền truy cập thì có thể trả dữ liệu cũ hoặc làm lộ thông tin.

### 2.4. Layered system và code-on-demand

Một request có thể đi qua **CDN → API gateway → dịch vụ đơn hàng → dịch vụ kho**. Bên gọi dùng hợp đồng API công bố mà không cần biết các lớp cụ thể. Tuy nhiên, mỗi lớp có thể ảnh hưởng đến authentication, timeout, header, cache và cách trả lỗi; cần thống nhất hành vi có thể quan sát từ bên ngoài.

REST cho phép **code-on-demand** như một ràng buộc **tùy chọn**, ví dụ gửi mã thực thi cho trình duyệt. Với API tích hợp giữa hệ thống doanh nghiệp, khả năng này thường không phải tiêu chí quan trọng. Không có code-on-demand không khiến thiết kế tự động bị loại khỏi REST.

## 3. Uniform interface: phần cốt lõi thường bị giản lược

Một đóng góp nổi bật của REST là **uniform interface**: thay vì xây bộ lệnh riêng cho từng dịch vụ, các thành phần dùng một mô hình tương tác chung. Trong cách mô tả gốc, giao diện đồng nhất có **bốn ràng buộc con**:

1. **Định danh tài nguyên (identification of resources):** nhận diện tài nguyên thông qua URI hoặc cơ chế định danh phù hợp.
2. **Thao tác tài nguyên qua biểu diễn (manipulation through representations):** client nhận/gửi representation để hiểu hoặc yêu cầu thay đổi trạng thái tài nguyên.
3. **Thông điệp tự mô tả (self-descriptive messages):** mỗi thông điệp chứa đủ thông tin để các thành phần hiểu cách xử lý theo ngữ nghĩa của giao diện và media type.
4. **Hypermedia as the engine of application state (HATEOAS):** trạng thái ứng dụng của client được dẫn dắt bằng các điều khiển và liên kết trong representation mà server trả về.

Một API dùng đúng `GET`/`POST` và trả JSON có thể đã tận dụng tốt HTTP, nhưng điều đó **chưa chứng minh** đã đáp ứng đầy đủ uniform interface theo REST, nhất là khi client phải tự ghép tất cả URL và quy trình từ tài liệu tĩnh.

### 3.1. Tài nguyên khác biểu diễn của tài nguyên

**Resource** là một khái niệm được nhận diện: đơn hàng `ord-501`, danh sách đơn hàng, yêu cầu hoàn tiền hay trạng thái xử lý tác vụ. **Representation** là dữ liệu mô tả trạng thái của resource ở một thời điểm, thường là JSON, XML, HTML hoặc một media type khác.

Ví dụ:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v3"
Cache-Control: private, no-store

{
  "id": "ord-501",
  "status": "CONFIRMED",
  "total": {
    "amount": 250000,
    "currency": "VND"
  }
}
~~~

URI nhận diện **đơn hàng**; JSON là **một biểu diễn** của đơn hàng. Dữ liệu trong body không nhất thiết bao gồm mọi thuộc tính đang được lưu ở server. API có thể cung cấp biểu diễn khác theo content negotiation, miễn hợp đồng giải thích ngữ nghĩa của từng biểu diễn.

**Content-Type** cho biết định dạng của nội dung thực tế; **Accept** cho biết những định dạng client sẵn sàng nhận. Các trường nghiệp vụ như `status` và `amount` vẫn phải có schema và định nghĩa rõ: chỉ trả JSON hợp lệ chưa đảm bảo client hiểu cùng ngữ nghĩa.

### 3.2. URI nhận diện tài nguyên, không nhất thiết phải giống bảng dữ liệu

Thiết kế có thể dùng:

| URI minh họa | Tài nguyên hoặc tập hợp được nhận diện |
| --- | --- |
| `/v1/orders` | Tập hợp đơn hàng |
| `/v1/orders/ord-501` | Đơn hàng `ord-501` |
| `/v1/orders/ord-501/items` | Các dòng hàng của đơn |
| `/v1/orders?status=CONFIRMED` | Biểu diễn tập hợp đơn theo điều kiện lọc |
| `/v1/orders/ord-501/cancellation-requests` | Tập hợp các yêu cầu hủy đối với đơn, nếu nghiệp vụ cần mô hình này |

Một resource có thể là kết quả tính toán hoặc quy trình, không buộc ánh xạ một-một sang bảng cơ sở dữ liệu. Query parameter có thể mô tả điều kiện lọc hoặc cách biểu diễn tập hợp; cần công bố quy ước. Chọn tên URI rõ ràng hữu ích, nhưng **URI đẹp là một quy tắc thiết kế thực tiễn, không phải toàn bộ định nghĩa REST**.

### 3.3. HTTP method thể hiện ngữ nghĩa thao tác

Nếu dùng REST trên HTTP, nên tận dụng ngữ nghĩa đã có của HTTP thay vì tự định nghĩa lại mọi thao tác bằng body JSON:

| Method | Ý nghĩa thông dụng | Safe / idempotent theo HTTP |
| --- | --- | --- |
| `GET` | Lấy biểu diễn tài nguyên | Safe, idempotent |
| `HEAD` | Lấy metadata tương ứng với GET, không có response body | Safe, idempotent |
| `POST` | Gửi nội dung cho tài nguyên xử lý theo ngữ nghĩa của nó | Không mặc nhiên idempotent |
| `PUT` | Tạo hoặc thay thế trạng thái của tài nguyên đích theo representation | Idempotent |
| `PATCH` | Áp dụng một tập thay đổi một phần | Không mặc nhiên idempotent |
| `DELETE` | Yêu cầu loại bỏ liên kết giữa tài nguyên và chức năng hiện tại | Idempotent |

**Safe** nghĩa là client không yêu cầu thay đổi trạng thái có ý nghĩa nghiệp vụ bằng thao tác đó; việc server ghi log hoặc thống kê không nhất thiết vi phạm. **Idempotent** nói về **hiệu ứng dự kiến** của nhiều request giống nhau, không bắt buộc response cuối phải cùng status hoặc body.

Ví dụ, gọi `DELETE /v1/orders/ord-501/draft` lần đầu có thể trả 204; lần sau có thể trả 404. Nếu trạng thái mục tiêu vẫn là “bản nháp không còn tồn tại”, thao tác có thể giữ tính idempotent. Ngược lại, `POST /v1/payments` có thể tạo thêm một giao dịch ở mỗi lần gọi, trừ khi API cung cấp cơ chế chống trùng theo hợp đồng.

### 3.4. Thông điệp tự mô tả không chỉ có body JSON

Một HTTP message còn có:

- **Method, target và status:** kết quả giao tiếp ở tầng HTTP.
- **Media type:** `Content-Type` để diễn giải representation; `Accept` hỗ trợ content negotiation.
- **Cache/điều kiện:** `Cache-Control`, `ETag`, `If-None-Match`, `If-Match`.
- **Thông tin truy cập và kiểm soát lỗi:** `Authorization`, `WWW-Authenticate`, `Retry-After`, `Allow` khi thích hợp.
- **Liên kết/điều khiển hypermedia** trong media type hoặc header `Link` với quan hệ được định nghĩa.

Một message có `Content-Type: application/json` chỉ mô tả cú pháp JSON; client vẫn cần hợp đồng về cấu trúc và ý nghĩa trường. Với media type chuyên biệt hoặc hồ sơ (*profile*) được định nghĩa rõ, client có thể hiểu thêm các điều khiển mà representation cung cấp. Vì vậy “self-descriptive” không đồng nghĩa “mọi JSON tự nó nói lên toàn bộ nghiệp vụ”.

## 4. HATEOAS: server hướng dẫn bước tương tác tiếp theo

**HATEOAS** (*Hypermedia as the Engine of Application State*) thường là phần bị bỏ qua nhất của REST. Ý tưởng là client nhận **liên kết và điều khiển** từ response để biết những bước hợp lệ hoặc có ý nghĩa tiếp theo, thay vì tự cố định toàn bộ quy trình và ghép URL trong mã nguồn.

Ví dụ, server trả thông tin đơn `CONFIRMED` kèm các khả năng hiện tại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order+json

{
  "id": "ord-501",
  "status": "CONFIRMED",
  "links": [
    {
      "rel": "self",
      "href": "/v1/orders/ord-501",
      "method": "GET"
    },
    {
      "rel": "request-cancellation",
      "href": "/v1/orders/ord-501/cancellation-requests",
      "method": "POST",
      "contentType": "application/json"
    }
  ]
}
~~~

**Đây là quy ước hypermedia tự định nghĩa để minh họa**, không phải cấu trúc `links` hay thuộc tính `method` bắt buộc của mọi REST API. Để client xử lý được, API phải công bố media type/đặc tả cho `rel`, `href`, `method` và biểu diễn request của từng thao tác. Có thể dùng một chuẩn hypermedia đã công bố hoặc profile phù hợp thay vì tự tạo định dạng.

Nếu đơn chuyển sang trạng thái `SHIPPED` và chính sách không cho hủy nữa, server có thể **không đưa điều khiển `request-cancellation` vào representation**. Client được hướng dẫn theo trạng thái hiện tại; điều này giúp tránh suy diễn thao tác từ tên URL cố định.

Tuy nhiên, **không có link không thay thế kiểm tra quyền**. Một client có thể tự gửi request trực tiếp đến URL; server vẫn phải kiểm tra authentication, authorization và quy tắc nghiệp vụ.

### 4.1. Hypermedia mang lại gì, và có giới hạn nào?

Hypermedia hữu ích khi:

- Quy trình nghiệp vụ thay đổi tùy trạng thái: thanh toán, hủy đơn, phê duyệt, hoàn trả.
- Client muốn khám phá bước kế tiếp từ response thay vì hard-code nhiều URL.
- Hệ thống muốn thay đổi vị trí tài nguyên mà giữ ổn định **quan hệ liên kết** và ngữ nghĩa đã công bố.

Để hoạt động, cả server lẫn client phải hiểu **media type**, **link relation**, loại dữ liệu request và ý nghĩa của hành động. Hypermedia không có phép màu biến một client không biết nghiệp vụ thành client hiểu mọi quy trình. Những thay đổi phá vỡ ngữ nghĩa quan hệ hoặc chính sách cũng có thể làm hỏng client.

### 4.2. Có JSON và dùng GET/POST đã là HATEOAS chưa?

Chưa. Response sau đây chỉ trả dữ liệu:

~~~json
{
  "id": "ord-501",
  "status": "CONFIRMED"
}
~~~

Client có thể dựa vào tài liệu để tự ghép `/v1/orders/ord-501/cancel`; cách làm đó vẫn có thể rất thực dụng và dễ vận hành, nhưng **không minh họa đặc tính hypermedia dẫn dắt trạng thái ứng dụng**. Nếu cần mô tả chính xác kiến trúc, hãy nói “HTTP JSON API theo hướng tài nguyên” hoặc “API theo nhiều quy ước REST” khi các điều kiện REST chưa được đáp ứng.

## 5. Cache và yêu cầu có điều kiện trong một API theo tài nguyên

REST hưởng lợi từ cơ chế cache và request có điều kiện của HTTP, nhất là khi đọc tài nguyên lặp lại. Cần hiểu hai mục đích khác nhau:

1. **Tránh tải lại dữ liệu chưa đổi** với `If-None-Match`.
2. **Tránh ghi đè thay đổi mới của người khác** với `If-Match`.

### 5.1. Conditional GET để tiết kiệm dữ liệu

Lần đọc đầu server trả một `ETag`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v3"
Cache-Control: private, max-age=30

{
  "id": "ord-501",
  "status": "CONFIRMED"
}
~~~

Khi cần kiểm tra dữ liệu có đổi hay không, client có thể gửi:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
If-None-Match: "order-501-v3"
~~~

Nếu representation hiện tại vẫn khớp điều kiện, server có thể trả **304 Not Modified** và **không kèm response body**. Client tái sử dụng bản biểu diễn đã lưu theo quy tắc cache. Nếu dữ liệu thay đổi, server trả representation mới và `ETag` tương ứng.

Header `Cache-Control: private, max-age=30` là một **ví dụ chính sách**, chỉ nên dùng khi phù hợp yêu cầu riêng tư. Với nội dung đặc biệt nhạy cảm, có thể cần `no-store` thay vì lưu tạm trên client.

### 5.2. Conditional write để tránh mất cập nhật

Giả sử hai nhân viên cùng đọc đơn ở phiên bản `"order-501-v3"`. Người thứ nhất sửa thành công, ETag đổi sang `"order-501-v4"`. Người thứ hai vẫn gửi cập nhật dựa trên phiên bản cũ:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v3"

{
  "deliveryNote": "Giao trong giờ hành chính"
}
~~~

Server có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/precondition-failed",
  "title": "Resource version has changed",
  "status": 412,
  "detail": "Đơn hàng đã được cập nhật. Vui lòng tải phiên bản mới trước khi sửa."
}
~~~

`If-Match` thường dùng **strong ETag** để bảo vệ cập nhật. Ví dụ sử dụng `application/merge-patch+json` và thuộc tính `deliveryNote` chỉ có hiệu lực nếu API công bố hỗ trợ loại PATCH đó và kiểm tra quyền sửa trường tương ứng. PATCH **không được coi là idempotent theo mặc định**, dù một phép gán giá trị cụ thể có thể không đổi hiệu ứng khi lặp.

Kiểm tra phiên bản như vậy giúp tránh **lost update** trong hệ thống tích hợp nhiều người/ứng dụng, nhưng không thay thế transaction, kiểm tra nghiệp vụ và quản lý xung đột dữ liệu ở server.

## 6. HTTP status và lỗi cũng thuộc hợp đồng

Một API theo phong cách REST thường tận dụng HTTP status để mô tả kết quả; tuy nhiên chỉ trả đúng status chưa đủ để gọi là đáp ứng đầy đủ REST. Các trường hợp thường gặp:

| Tình huống | Status phù hợp thường gặp | Ý nghĩa cho client |
| --- | --- | --- |
| Đọc tài nguyên thành công | **200 OK** | Có representation trong response |
| Tạo tài nguyên thành công | **201 Created** | Có thể kèm `Location` chỉ tài nguyên mới |
| Tiếp nhận để xử lý sau | **202 Accepted** | Chưa bảo đảm xử lý nghiệp vụ hoàn tất; cần cách theo dõi |
| Thao tác thành công không trả body | **204 No Content** | Không được cố parse JSON body |
| Request hỏng cú pháp | **400 Bad Request** | Sửa request |
| Thiếu hoặc sai thông tin xác thực | **401 Unauthorized** | Xác thực qua cơ chế hợp lệ; HTTP authentication cần challenge thích hợp |
| Thiếu quyền đối với tài nguyên/thao tác | **403 Forbidden** | Không đủ quyền; có thể dùng 404 để ẩn sự tồn tại tài nguyên |
| Không tìm thấy tài nguyên | **404 Not Found** | Kiểm tra ID, trạng thái hoặc quyền |
| Trạng thái nghiệp vụ xung đột | **409 Conflict** | Cập nhật trạng thái, đổi thao tác hoặc thông tin |
| Dữ liệu đúng cú pháp nhưng không hợp lệ về nghĩa | **422 Unprocessable Content** | Sửa ràng buộc dữ liệu theo hợp đồng |
| Điều kiện `If-Match` không còn đúng | **412 Precondition Failed** | Đọc lại representation trước khi cập nhật |
| Vượt hạn mức | **429 Too Many Requests** | Giảm tốc; tôn trọng `Retry-After` nếu có |
| Dịch vụ tạm không sẵn sàng | **503 Service Unavailable** | Cân nhắc retry an toàn và có giới hạn |

Lỗi có thể được biểu diễn bằng **Problem Details** theo RFC 9457 với `Content-Type: application/problem+json`, `type`, `title`, `status`, `detail` và các trường mở rộng như `code`/ `requestId` theo hợp đồng. Đội tích hợp cần biết **lỗi nào do request**, **lỗi nào do quyền**, **lỗi nào do trạng thái nghiệp vụ** và **lỗi nào do hệ thống**, đồng thời hiểu cách hành động.

Không nên mặc định mọi thao tác thất bại đều nhận body JSON chuẩn: một lỗi ở gateway hoặc kết nối có thể không cung cấp đúng định dạng dự kiến. Client cần xử lý cả tầng transport.

## 7. Nhãn “RESTful” giúp gì, và vì sao có giới hạn?

Trong thực tế, “RESTful API” thường được dùng khá rộng để chỉ **API qua HTTP, định hướng tài nguyên, sử dụng method và status có ý nghĩa**. Cách gọi đó tiện giao tiếp, nhưng **không phải một chứng nhận tuân thủ có thể suy ra từ tên dự án**.

Một dịch vụ có thể được gọi là RESTful dù:

- Trả JSON nhưng không hỗ trợ **hypermedia** hay quan hệ điều hướng.
- Dùng `POST` cho mọi thao tác và truyền `action` trong body.
- Sử dụng method đúng nhưng coi mọi lỗi là 200 hoặc 500.
- Duy trì trạng thái phiên ngầm ở server, buộc request sau phụ thuộc request trước.
- Không công bố quy tắc cache, validation, bảo mật, retry hoặc phiên bản.

Không nên kết luận “không có HATEOAS thì API vô dụng”. Một API HTTP không triển khai đầy đủ REST vẫn có thể **phù hợp với mục tiêu tích hợp** nếu hợp đồng rõ ràng, hành vi nhất quán, bảo mật tốt và chi phí vận hành chấp nhận được. Vấn đề là dùng nhãn “RESTful” như **bằng chứng thay cho đánh giá kỹ thuật**.

### 7.1. Richardson Maturity Model là công cụ tham khảo, không phải tiêu chuẩn REST

Một sơ đồ thảo luận quen thuộc là **Richardson Maturity Model** với các mức:

| Mức | Đặc trưng mô tả | Ví dụ minh họa |
| --- | --- | --- |
| **Level 0 – The Swamp of POX** | Dùng HTTP như ống truyền cho một điểm gọi chung | `POST /api` kèm `{"action":"getOrder"}` |
| **Level 1 – Resources** | Nhận diện các tài nguyên riêng | `/orders/501`, `/customers/18` |
| **Level 2 – HTTP Verbs** | Tận dụng method và mã phản hồi theo ngữ nghĩa HTTP | `GET /orders/501`, `DELETE /drafts/9` |
| **Level 3 – Hypermedia Controls** | Response cung cấp liên kết và điều khiển cho bước tiếp theo | Representation có các quan hệ `self`, `next`, `cancel` phù hợp |

Đây là **mô hình khái quát giúp nói chuyện về mức độ sử dụng web**, không phải bảng chứng nhận của REST và cũng không thay thế việc xem xét các ràng buộc như stateless, cache hay layered system. Không thể chỉ nhìn một con số “Level 2” rồi suy ra API đáp ứng hoặc không đáp ứng mọi yêu cầu kiến trúc.

### 7.2. Những dấu hiệu cần đánh giá thực chất hơn nhãn gọi

Khi một nhà cung cấp nói “chúng tôi có REST API”, hãy hỏi:

1. **Hợp đồng thao tác:** có endpoint, method, schema request/response và tình huống lỗi rõ ràng không?
2. **Định danh tài nguyên:** tài nguyên tồn tại và thay đổi trạng thái ra sao, URI có ổn định không?
3. **Ngữ nghĩa HTTP:** GET có thực sự an toàn, PUT/DELETE có được thiết kế idempotent đúng nghĩa không?
4. **Stateless/cache:** request có mang đủ ngữ cảnh, có quy tắc cache và invalidation phù hợp không?
5. **Khám phá luồng:** client nhận được link/điều khiển hay phải dựa hoàn toàn vào URL xây cứng?
6. **Bảo mật và độ tin cậy:** quyền theo đối tượng, hạn mức, timeout, idempotency, truy vết lỗi thế nào?
7. **Tương thích:** khi thay đổi URI, schema, status hoặc cách chuyển trạng thái, client hiện tại bị ảnh hưởng gì?

Những câu hỏi đó tạo ra bằng chứng kỹ thuật hữu ích hơn việc tranh luận API “RESTful 100%” theo một bộ quy tắc tên đường dẫn.

## 8. REST, HTTP RPC và GraphQL: chọn theo bài toán

Mỗi kiểu API có thể phù hợp với một tập nhu cầu. Không nên coi mọi API dùng HTTP đều là REST, cũng không cần ép một chức năng thành CRUD nếu miền nghiệp vụ tự nhiên diễn đạt bằng hành động.

| Tiêu chí | HTTP API theo phong cách tài nguyên/REST | HTTP RPC (thao tác theo lệnh) | GraphQL |
| --- | --- | --- | --- |
| **Trọng tâm giao tiếp** | Resource, representation, ngữ nghĩa method và điều khiển | Gọi một thao tác được đặt tên | Chọn dữ liệu theo schema và operation |
| **Ví dụ thường gặp** | `GET /orders/501`, `POST /orders` | `POST /calculateShipping` | `query { order(id: "501") { status } }` |
| **Ưu điểm tiềm năng** | Tận dụng ngữ nghĩa web, cache, proxy và tài nguyên ổn định | Đơn giản khi miền bài toán gồm lệnh nghiệp vụ rõ | Client chọn tập trường, dữ liệu lồng nhau |
| **Cân nhắc** | Mô hình resource và hypermedia đòi hỏi thiết kế nhất quán | Hợp đồng method/status và khả năng cache dễ bị giản lược | Resolver, query cost, quyền mức trường, lỗi `data` một phần |
| **Khi phù hợp** | Tích hợp có tài nguyên rõ, nhiều client và cần khả năng tiến hóa | Tích hợp cần một số thao tác ổn định, cụ thể | Nhiều client cần những tập trường khác nhau trên cùng dữ liệu |

Trong một hệ thống lớn, các kiểu có thể cùng tồn tại. Chọn kiểu dựa trên **nghiệp vụ, khả năng của đối tác, yêu cầu hiệu năng, độ tin cậy, bảo mật và chi phí phát triển/duy trì**. Đặt tên `POST /orders/501/cancel` không tự làm API “sai” về chức năng, nhưng nếu muốn tổ chức theo tài nguyên, có thể mô hình hóa **yêu cầu hủy** như một resource: `POST /orders/501/cancellation-requests`. Lựa chọn cần nhất quán và được tài liệu hóa.

## 9. Tình huống thiết kế: API tích hợp đơn hàng

Giả sử hệ thống đối tác cần **xem đơn, tạo đơn và yêu cầu hủy đơn**. Ta muốn thiết kế giao diện phù hợp nhu cầu thực tế và biết giới hạn của việc gọi nó là RESTful.

### 9.1. Danh mục resource và hành vi dự kiến

| Nhu cầu | Thiết kế minh họa | Điều hợp đồng cần làm rõ |
| --- | --- | --- |
| Xem đơn | `GET /v1/orders/{id}` | Quyền theo đối tác, schema, `ETag`, 404/403 |
| Lọc và phân trang | `GET /v1/orders?status=CONFIRMED&cursor=...` | Bộ lọc, thứ tự, giới hạn trang, link/cursor kế tiếp |
| Tạo đơn | `POST /v1/orders` | Schema, idempotency, kết quả 201/202 theo xử lý thực tế |
| Chỉnh thông tin cho phép | `PATCH /v1/orders/{id}` | Media type patch, quyền sửa, điều kiện `If-Match` |
| Gửi yêu cầu hủy | `POST /v1/orders/{id}/cancellation-requests` | Trạng thái cho phép, xử lý bất đồng bộ, lỗi 409 |
| Theo dõi yêu cầu hủy | `GET /v1/orders/{id}/cancellation-requests/{requestId}` | Các trạng thái và thời hạn lưu kết quả |

**Đây là mô hình ví dụ**, không có endpoint, giới hạn hay phương thức nào được tự động áp đặt lên mọi hệ thống bán hàng. Nếu hủy đơn được thực thi ngay và không phải một resource riêng, có thể chọn mô hình khác khi hợp đồng nhất quán.

### 9.2. Thiết kế trường hợp tạo mới và retry

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: partner-a-order-981

{
  "externalOrderId": "order-981",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

Nếu server tạo đơn thành công:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-501
Content-Type: application/json

{
  "id": "ord-501",
  "status": "PENDING"
}
~~~

Nếu client timeout sau khi server đã ghi đơn, việc **gửi lại POST có thể tạo trùng**. `Idempotency-Key` chỉ có ý nghĩa khi server định nghĩa và triển khai phạm vi khóa, thời gian lưu và cách xử lý request có cùng khóa nhưng payload khác nhau. REST không mặc nhiên biến POST thành idempotent.

Khi hệ thống chỉ **tiếp nhận yêu cầu** để xử lý sau, một thiết kế khác có thể trả **202 Accepted** kèm URI theo dõi tác vụ. Client cần được hướng dẫn rằng 202 chưa khẳng định nghiệp vụ đã hoàn tất.

### 9.3. Luồng trạng thái và hypermedia

Với đơn `PENDING`, API có thể cung cấp điều khiển cho thanh toán hoặc hủy; với đơn `SHIPPED`, API có thể chỉ cung cấp thao tác xem/tra cứu. Nếu dùng hypermedia, client đọc quan hệ hành động do server cung cấp, thay vì giả định mọi trạng thái luôn hỗ trợ cùng một URL hủy.

Trong thực tế, việc đổi luồng này còn cần:

- **Kiểm tra quyền** trước khi cung cấp và khi thực thi thao tác.
- **Quy tắc xung đột** với status và error code công bố, ví dụ 409 khi đơn đã giao.
- **Kiểm soát race condition** khi trạng thái đổi giữa lần đọc và lần ghi, chẳng hạn dùng `If-Match`.
- **Kế hoạch tương thích** khi thay đổi link relation, schema response hoặc tập trạng thái.

### 9.4. Kiểm thử hợp đồng thay vì chỉ thử đường dẫn

Một bộ kiểm thử phù hợp nên kiểm tra:

| Tình huống | Điều phải được xác nhận |
| --- | --- |
| `GET` đơn thuộc quyền | Status, schema, Content-Type và link/ETag đúng hợp đồng |
| `GET` đơn khác tenant | Không lộ dữ liệu, status nhất quán với chính sách quyền |
| `POST` tạo đơn | 201 hoặc 202 phù hợp hành vi, có cơ chế tra cứu kết quả |
| Thử lại sau timeout | Không tạo giao dịch trùng khi sử dụng đúng chính sách idempotency |
| `PATCH` với ETag cũ | 412 và không ghi đè cập nhật mới |
| Đơn đã giao nhận yêu cầu hủy | Phản hồi theo quy tắc nghiệp vụ, ví dụ 409 |
| Đổi biểu diễn/phiên bản | Client hiện tại vẫn xử lý được các trường và quan hệ đã công bố |
| Rate limit/gián đoạn | 429/503 cùng hướng retry phù hợp; không khiến client gọi dồn dập |

Kiểm thử như vậy đo **khả năng tích hợp thực tế**: request–response, dữ liệu, HTTP, lỗi, bảo mật, độ tin cậy và tương thích được vận hành đúng như hợp đồng.

## 10. Tiến hóa API: REST không xóa bỏ bài toán tương thích

Ngay cả khi client có thể khám phá tài nguyên bằng hypermedia, những thay đổi sau vẫn có thể phá vỡ tích hợp:

- Xóa hoặc đổi ý nghĩa trường `status` mà client đang dùng.
- Thay `amount` từ đơn vị VND sang đơn vị khác nhưng giữ nguyên kiểu số.
- Đổi chính sách từ 201 (đã tạo) sang 202 (tiếp nhận xử lý) mà không cập nhật workflow client.
- Xóa một link relation hoặc đổi điều kiện được phép thực hiện thao tác.
- Đổi 409 sang 500 cho cùng một xung đột khiến client chuyển từ “sửa yêu cầu” sang “retry”.
- Chuyển từ `public` sang `private` hay ngược lại mà không xét ảnh hưởng cache và quyền.

Một URI có `/v1` là một **chiến lược phiên bản hóa**, không phải phần bắt buộc của REST. Có API dùng đường dẫn phiên bản, có API dùng media type hoặc cơ chế phát hành schema. Dù chọn cách nào, cần:

1. Định nghĩa những thay đổi được xem là tương thích.
2. Kiểm thử client cũ, bao gồm các lỗi và trạng thái ngoại lệ.
3. Công bố lịch deprecation, thời gian chuyển đổi và tài liệu phiên bản phù hợp.
4. Giữ ổn định nghĩa của phương thức, resource, header, media type, relation và error code đang được dùng.

Việc thêm một trường response thường ít rủi ro với client bỏ qua trường lạ, nhưng không có gì bảo đảm tuyệt đối: client dùng parser nghiêm ngặt có thể lỗi. Cần xem xét hành vi client thực tế.

## 11. Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng hơn |
| --- | --- |
| **“REST = HTTP + JSON.”** | REST là phong cách kiến trúc với các ràng buộc; HTTP và JSON chỉ là lựa chọn công nghệ phù hợp |
| **“Đặt danh từ trong URL là đủ RESTful.”** | Tên tài nguyên rõ ràng hữu ích, nhưng không thể thay thế uniform interface, stateless, cache và hypermedia |
| **“REST bắt buộc CRUD cho mọi thao tác.”** | Mô hình hóa resource theo miền nghiệp vụ; không phải mọi hoạt động đều là CRUD trực tiếp |
| **“REST server không lưu trạng thái.”** | Server lưu trạng thái resource; stateless yêu cầu request độc lập về ngữ cảnh tương tác của client |
| **“GET lúc nào cũng được cache.”** | Cache phụ thuộc status, header, chính sách và bảo mật; nhiều dữ liệu cần `no-store` |
| **“POST luôn có thể gọi lại.”** | POST không mặc nhiên idempotent; cần thiết kế chống trùng khi có tác dụng phụ |
| **“HATEOAS là trả danh sách URL bất kỳ.”** | Cần quan hệ/điều khiển có ngữ nghĩa được mô tả, gắn với trạng thái và media type |
| **“Có mã HTTP đúng là tự động REST.”** | HTTP semantics là điều cần quan tâm, nhưng chưa đủ mọi ràng buộc REST |
| **“Không đầy đủ REST thì API thiết kế kém.”** | Chất lượng phải xét nhu cầu, rủi ro, tính nhất quán, chi phí và khả năng tích hợp thực tế |
| **“REST không cần versioning hay hợp đồng lỗi.”** | Tương thích và xử lý lỗi vẫn là phần thiết yếu khi hai hệ thống tiến hóa độc lập |

## 12. Câu hỏi tự kiểm tra

**Câu 1:** Một API dùng `GET /orders/501`, trả JSON và mã 200. Có thể khẳng định API này đáp ứng đầy đủ REST không?

**Trả lời:** Chưa. Ta mới biết một phần thiết kế giao thức. Cần xem xét các ràng buộc như stateless, cache, uniform interface và đặc biệt hypermedia, cùng cách client tương tác theo trạng thái.

**Câu 2:** Stateless có nghĩa mỗi request phải dùng JWT và server không được lưu đơn hàng?

**Trả lời:** Không. Stateless là ràng buộc về ngữ cảnh phiên tương tác; server vẫn lưu dữ liệu tài nguyên. Cơ chế xác thực có thể khác nhau nếu request chứa thông tin cần thiết và không phụ thuộc hội thoại ẩn trên một server.

**Câu 3:** `DELETE` gọi lần đầu trả 204, lần sau 404. Như vậy có phải không idempotent?

**Trả lời:** Không nhất thiết. Idempotent xét hiệu ứng dự kiến trên trạng thái tài nguyên, không yêu cầu response của các lần gọi giống nhau.

**Câu 4:** Server trả response kèm link `cancel`, nhưng API không kiểm tra quyền khi client gọi link đó. Có an toàn không?

**Trả lời:** Không. Hypermedia hướng dẫn luồng tương tác nhưng **không phải cơ chế phân quyền**. Server vẫn phải kiểm tra quyền và trạng thái tại thời điểm nhận hành động.

**Câu 5:** Tại sao một API “RESTful” vẫn cần kiểm thử timeout và idempotency?

**Trả lời:** Phong cách kiến trúc không tự bảo đảm mạng luôn tin cậy hoặc request ghi an toàn khi gửi lại. Hợp đồng phải mô tả và kiểm thử cơ chế tránh trùng, trạng thái sau timeout và chính sách retry.

## 13. Checklist đánh giá một API được gọi là RESTful

- [ ] Có danh mục tài nguyên, định danh rõ và schema representation được công bố.
- [ ] Method, status và header HTTP được dùng đúng ngữ nghĩa, nhất quán giữa các endpoint.
- [ ] Request chứa đủ thông tin để server xử lý, không phụ thuộc trạng thái phiên tương tác ẩn.
- [ ] Cache có chính sách phù hợp với độ mới dữ liệu, quyền truy cập và bảo mật.
- [ ] API có mô tả media type và quan hệ/điều khiển hypermedia khi định hướng REST đầy đủ.
- [ ] Các thao tác ghi có quy tắc xử lý xung đột, điều kiện cập nhật và retry an toàn.
- [ ] Xác thực và phân quyền được thực thi trên từng tài nguyên/thao tác, không chỉ ở gateway hoặc giao diện.
- [ ] Giới hạn lưu lượng, phân trang, timeout và cách quan sát sự cố được công bố khi cần.
- [ ] Mã lỗi, định dạng lỗi và hướng hành động cho client được tài liệu hóa.
- [ ] Có chính sách phiên bản và kiểm thử khả năng tương thích khi schema/hành vi thay đổi.
- [ ] Đánh giá lợi ích kiến trúc theo bài toán thực tế thay vì chỉ dựa trên nhãn “RESTful”.

## 14. Ghi nhớ

**REST là phong cách kiến trúc với các ràng buộc phối hợp**, không đồng nhất với việc dùng HTTP, JSON hoặc URL theo danh từ. **Uniform interface** có bốn phần, trong đó **hypermedia điều khiển trạng thái ứng dụng** là phần hay bị bỏ qua. Nhãn “RESTful” trong thực tế thường mô tả một phổ các API HTTP áp dụng những quy ước REST ở mức khác nhau; bản thân nhãn không chứng minh mức độ tuân thủ hoặc chất lượng tích hợp.

Khi thiết kế API như hợp đồng giữa các hệ thống, điều có giá trị là mô tả **resource và representation, method/status/header, quyền, lỗi, cache, timeout, retry, hiệu năng và khả năng tương thích** một cách chính xác. REST cung cấp các nguyên tắc kiến trúc hữu ích, còn lựa chọn cuối cùng phải phục vụ nhu cầu nghiệp vụ và điều kiện vận hành cụ thể.

**Tài liệu tham khảo:** Roy T. Fielding, *Architectural Styles and the Design of Network-based Software Architectures* (2000), Chương 5; RFC 9110 (HTTP Semantics); RFC 9111 (HTTP Caching); RFC 5789 (PATCH Method for HTTP); RFC 9457 (Problem Details for HTTP APIs); Richardson Maturity Model (mô hình tham khảo, không phải tiêu chuẩn tuân thủ REST).
