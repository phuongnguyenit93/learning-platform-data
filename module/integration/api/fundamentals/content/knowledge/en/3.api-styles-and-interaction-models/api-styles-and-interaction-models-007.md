# Các ràng buộc REST về client–server, stateless, cache và hệ thống phân lớp

## 1. REST là một phong cách kiến trúc, không phải một định dạng API

Một ứng dụng thương mại điện tử có giao diện web, ứng dụng di động, dịch vụ đơn hàng và dịch vụ thanh toán. Khi những hệ thống này giao tiếp qua mạng, chúng cần một hợp đồng đủ rõ để mỗi bên phát triển độc lập mà vẫn trao đổi dữ liệu chính xác. **REST** (*Representational State Transfer*) là phong cách kiến trúc cho hệ thống phân tán được Roy Fielding mô tả, trong đó các ràng buộc kiến trúc phối hợp để tạo ra những đặc tính như **khả năng mở rộng, tính đơn giản của giao diện, khả năng triển khai độc lập, khả năng quan sát và hiệu quả khi dùng bộ nhớ đệm**.

REST **không đồng nghĩa** với HTTP, JSON, URL có danh từ số nhiều hay một CRUD API. HTTP thường được dùng để triển khai API theo phong cách REST, nhưng chỉ dùng `GET /orders` và trả JSON chưa đủ chứng minh một hệ thống đáp ứng mọi ràng buộc của REST.

Các ràng buộc REST trong mô hình đầy đủ gồm:

| Ràng buộc | Câu hỏi đặt ra | Vai trò nổi bật |
| --- | --- | --- |
| **Client–server** | Bên nào chịu trách nhiệm giao diện, bên nào cung cấp tài nguyên/dịch vụ? | Phân tách mối quan tâm và khả năng tiến hóa độc lập. |
| **Stateless** | Mỗi request có đủ ngữ cảnh để được hiểu độc lập không? | Giảm lệ thuộc vào trạng thái phiên hội thoại lưu tại server. |
| **Cache** | Response nào được phép lưu và dùng lại, với điều kiện gì? | Giảm độ trễ, giảm tải, cải thiện hiệu năng. |
| **Uniform interface** | Các thành phần có dùng cùng một bộ quy tắc tương tác tổng quát không? | Giảm sự phụ thuộc giữa bên cung cấp và bên gọi. |
| **Layered system** | Client có thể tương tác qua các tầng trung gian mà không cần biết cấu trúc nội bộ không? | Đóng gói kiến trúc, hỗ trợ gateway, cache, cân bằng tải và chính sách bảo mật. |
| **Code-on-demand** *(tùy chọn)* | Server có thể gửi mã để mở rộng khả năng client khi phù hợp không? | Tăng khả năng mở rộng chức năng client; không bắt buộc. |

Bài này tập trung vào **client–server, stateless, cache và layered system**, đồng thời giải thích mối quan hệ của chúng với uniform interface. Đây là nội dung của chương **Các kiểu API và mô hình tương tác** trong module `INTEGRATION_API_FUNDAMENTALS`: học cách lựa chọn mô hình trao đổi như một **hợp đồng giao tiếp giữa các hệ thống**, có cân nhắc bảo mật, độ tin cậy, hiệu năng và tương thích.

### Tình huống xuyên suốt

Một ứng dụng mua hàng cần đọc danh sách sản phẩm, xem giỏ hàng và đặt đơn:

```text
GET  https://api.shop.example/v1/products?category=book
GET  https://api.shop.example/v1/carts/cart_1042
PUT  https://api.shop.example/v1/carts/cart_1042/items/SKU-01
POST https://api.shop.example/v1/orders
```

Các endpoint là **ví dụ hợp đồng giả định**. Ta sẽ xét bốn ràng buộc REST để giải thích vì sao request được xây như vậy, trạng thái được lưu ở đâu, phản hồi nào được cache và gateway tham gia như thế nào.

## 2. Client–server: tách người sử dụng khỏi người quản lý tài nguyên

Ràng buộc **client–server** tách những trách nhiệm có thể tiến hóa độc lập. Client chú trọng trình bày, điều hướng và tương tác người dùng; server cung cấp tài nguyên cùng các quy tắc truy cập, xác thực, phân quyền và nghiệp vụ.

```mermaid
flowchart LR
    W["Web Client"] -->|"Hợp đồng HTTP"| A["Orders / Catalog API"]
    M["Mobile Client"] -->|"Hợp đồng HTTP"| A
    P["Partner Integration"] -->|"Hợp đồng HTTP"| A
    A --> B["Business logic"]
    B --> DB[("Database / cache / storage")]
```

Ứng dụng web có thể dùng React, ứng dụng di động dùng Kotlin/Swift, còn API chạy Java hoặc Go. Miễn hai phía thực hiện **cùng hợp đồng đã công bố**, việc đổi công nghệ giao diện không bắt server đổi theo, và việc server đổi cơ sở dữ liệu không buộc client sửa code nghiệp vụ liên quan đến dữ liệu nội bộ.

### 2.1. Trách nhiệm của từng phía

| Client | Server |
| --- | --- |
| Tạo request theo URI, method, headers và schema. | Xác thực, phân quyền, kiểm tra request và thực thi quy tắc nghiệp vụ. |
| Giữ thông tin giao diện, dữ liệu nhập và luồng tương tác người dùng. | Quản lý tài nguyên và trạng thái nghiệp vụ bền vững. |
| Hiển thị dữ liệu, xử lý các trạng thái loading/error. | Trả status code, headers, representation và lỗi theo hợp đồng. |
| Gửi thông tin xác thực cần thiết trong từng request. | Kiểm tra quyền trên từng tài nguyên và bảo vệ dữ liệu. |
| Quản lý retry, cache phía client và timeout theo contract. | Đưa ra chính sách cache, giới hạn tốc độ và đảm bảo tương thích. |

Một server có thể đồng thời đóng vai **client** khi gọi sang dịch vụ khác. Tên gọi mô tả **vai trò trong một tương tác**, không cố định một máy là client hoặc server trong toàn kiến trúc.

### 2.2. Lợi ích và giới hạn

**Lợi ích:** các đội triển khai và phát hành độc lập hơn; dữ liệu nội bộ được che sau hợp đồng; một API có thể phục vụ web, mobile và đối tác. **Đánh đổi:** phải quản lý version, schema, lỗi mạng và quyền truy cập giữa các bên. Một giao diện API ổn định chỉ giúp giảm coupling khi nó không làm lộ tên bảng, class nội bộ hay những quy tắc mà client không nên biết.

Ví dụ không nên để mobile app tự tính giá sau giảm giá từ nhiều cột database nội bộ. Nên có representation nghiệp vụ rõ ràng như `totalPayable`, `currency` và quy tắc thuế/chiết khấu đã công bố. Đưa phép tính nhạy cảm sang client vừa làm rò quyết định triển khai vừa có thể tạo sai lệch hoặc rủi ro gian lận.

Client–server cũng không đòi hỏi mỗi bên nhất thiết chạy trên một máy hoặc một dịch vụ riêng. Nó là **sự phân tách trách nhiệm tại ranh giới tương tác**.

## 3. Stateless: mỗi request phải tự mang ngữ cảnh cần thiết

**Stateless** là ràng buộc rằng **mỗi request từ client đến server phải chứa đủ thông tin cần thiết để server hiểu và xử lý request đó**; server không phải dựa vào trạng thái *phiên hội thoại của client* được tích lũy từ request trước để giải nghĩa request hiện tại.

Giả sử một API được thiết kế kiểu phiên hội thoại:

```text
POST /login                -> server lưu session S với currentCustomer=42
POST /set-current-cart     -> server lưu session S với cart=cart_1042
POST /add-item             -> body {"sku":"SKU-01","quantity":1}
```

Endpoint cuối chỉ có thể hiểu đúng nếu server tìm lại `currentCustomer` và `cart` được cất trong phiên của hai request trước. Nếu phiên hết hạn, request sang một node khác hoặc worker bị khởi động lại, thao tác có thể thất bại dù JSON hợp lệ.

Theo hướng stateless, client chỉ rõ đích và ngữ cảnh cần thiết:

```http
PUT /v1/carts/cart_1042/items/SKU-01 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json

{"quantity":1}
```

Server xử lý dựa vào **request hiện tại**, thông tin xác thực được kiểm tra và dữ liệu tài nguyên hiện có. Không cần nhớ rằng request trước đã “chọn giỏ hàng nào”.

### 3.1. Stateless không đồng nghĩa server không lưu dữ liệu

Đây là nhầm lẫn quan trọng nhất:

| Loại trạng thái | Lưu ở đâu, theo cách nào? | Có mâu thuẫn với REST stateless không? |
| --- | --- | --- |
| **Resource state**: giỏ hàng, đơn hàng, số tồn kho | Provider lưu trong database hoặc nguồn dữ liệu có quyền sở hữu rõ. | **Không.** Server phải duy trì trạng thái tài nguyên và nghiệp vụ. |
| **Application/session state**: client đang ở bước nào, đã chọn giỏ nào ở lần gọi trước | Client nắm giữ và đưa ngữ cảnh cần thiết vào request tiếp theo. | **Phù hợp** với ràng buộc stateless. |
| **Hidden conversational session**: `currentCartId` chỉ có trong RAM/session server cho từng client | Phải nhớ chuỗi request trước để hiểu request mới. | **Xung đột** với ràng buộc stateless của REST. |
| **Metrics, log, rate-limit counters, cache, dữ liệu xác thực** | Server/hạ tầng duy trì vì vận hành hoặc bảo mật. | **Không tự động vi phạm.** Quan trọng là chúng không trở thành ngữ cảnh phiên hội thoại ẩn để diễn giải request. |

Thí dụ `POST /v1/orders` tạo đơn `ord_81a` và lưu đơn trong database. Lần sau `GET /v1/orders/ord_81a` vẫn đọc được đơn: hoàn toàn tương thích stateless vì đơn là **tài nguyên được định danh**, không phải tiến trình hội thoại giấu trong session.

### 3.2. Authentication vẫn cần trong mô hình stateless

Mỗi request có thể mang credential/context trong header `Authorization`, cookie hoặc cơ chế xác thực phù hợp. Server kiểm tra danh tính và quyền **trong ngữ cảnh request đó**. REST **không bắt buộc dùng JWT** và cũng không cấm dùng cookie. Một token tự chứa có thể giảm một số lần tra cứu nhưng gây đánh đổi về thu hồi token, thời hạn sống và rò thông tin; một opaque token được tra cứu cũng có thể phù hợp nếu server không phụ thuộc phiên hội thoại ứng dụng ẩn.

Đừng nhầm:

- **Xác thực:** request này do ai gửi?
- **Phân quyền:** người đó có được thao tác trên `cart_1042` không?
- **Trạng thái hội thoại:** bước trước người dùng đã chọn gì để request này có ý nghĩa?

Hai điều đầu luôn cần được giải quyết an toàn; điều cuối không nên chỉ tồn tại dưới dạng trạng thái riêng biệt do server nhớ theo từng client.

### 3.3. Lợi ích, đánh đổi và khi mạng không ổn định

**Đơn giản hóa việc scale:** nếu request đủ ngữ cảnh, load balancer có thể chuyển các request tiếp theo đến nhiều instance cùng thực hiện hợp đồng mà không cần “session affinity” chỉ để nhớ bước hội thoại. Điều này hỗ trợ thay node, retry và phục hồi.

**Đánh đổi:** client có thể phải gửi lặp metadata hoặc token; một số request lớn hơn; server phải xác thực, nạp tài nguyên và kiểm tra quyền lại. Stateless **không bảo đảm** hệ thống tự động mở rộng nếu mọi node cùng phụ thuộc vào database quá tải.

**Không đồng nghĩa không có giao dịch hoặc workflow.** Tạo đơn, thanh toán, giữ hàng có thể cần quy trình nhiều bước với trạng thái `pending/confirmed/failed` được lưu thành **resource state**. Client gửi `orderId` hoặc `operationId` vào các request tiếp theo, server tra cứu tài nguyên tương ứng.

## 4. Ví dụ thiết kế lại API “nhiều bước” theo stateless

Giả sử phía gọi nhập thông tin xuất báo cáo với ba bước: chọn kỳ, chọn trường, xác nhận.

**Thiết kế dễ phụ thuộc vào session:**

```text
POST /reports/set-month         {"month":"2026-10"}
POST /reports/set-fields        {"fields":["revenue","orders"]}
POST /reports/execute           {}
```

Lệnh `execute` không thể hiểu đầy đủ nếu không có phiên server đã tích lũy `month` và `fields`.

**Thiết kế request tự chứa:**

```http
POST /v1/report-jobs HTTP/1.1
Host: reports.example.org
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "month": "2026-10",
  "fields": ["revenue", "orders"]
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-817
Content-Type: application/json

{
  "jobId": "JOB-817",
  "status": "queued"
}
```

Client kiểm tra bằng `GET /v1/report-jobs/JOB-817`. `JOB-817` là **tài nguyên công việc bền vững**, và trạng thái `queued/processing/completed/failed` được lưu như trạng thái nghiệp vụ, nên không mâu thuẫn với stateless. `202 Accepted` chỉ xác nhận đã chấp nhận yêu cầu xử lý, **chưa cam kết công việc hoàn thành**.

Đây cũng là ví dụ REST-style HTTP vẫn có thể phục vụ **xử lý bất đồng bộ**. Ràng buộc stateless không đòi mọi request phải trả kết quả nghiệp vụ cuối cùng trong cùng một cuộc gọi.

## 5. Cache: response phải nêu điều kiện cho phép sử dụng lại

Ràng buộc **cache** trong REST yêu cầu dữ liệu trong response được biểu thị rõ, trực tiếp hoặc theo quy tắc có thể xác định, là **cacheable hay non-cacheable**. Nếu được cache, client hoặc intermediary có thể sử dụng lại bản phản hồi theo điều kiện cho phép để giảm số lần trao đổi và độ trễ.

Trong HTTP, công cụ chủ yếu gồm `Cache-Control`, `ETag`, `Last-Modified`, `Expires`, `Vary` và các quy tắc từ RFC 9110/9111. Không phải mọi response `200` đều nên cache, và **cache có dữ liệu không có nghĩa dữ liệu đó đang fresh**.

Ví dụ catalog ít thay đổi, không chứa dữ liệu riêng từng khách hàng:

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-SKU-01-v4"

{
  "sku": "SKU-01",
  "name": "Sách học lập trình",
  "price": 180000,
  "currency": "VND"
}
```

Với chính sách minh họa này, một cache phù hợp có thể tái sử dụng representation trong khoảng thời gian fresh theo luật cache, thay vì gọi server cho mỗi lần hiển thị. Nếu giá cần chính xác hơn 60 giây, contract phải chọn freshness phù hợp hoặc cơ chế truy vấn lại; **`max-age=60` không cam kết rằng giá sẽ không đổi trong 60 giây**.

### 5.1. Các chỉ thị Cache-Control quan trọng

| Chỉ thị | Ý nghĩa ngắn gọn | Khi cân nhắc dùng |
| --- | --- | --- |
| `max-age=60` | Freshness lifetime tối đa 60 giây theo cơ chế tính tuổi của HTTP cache. | Dữ liệu đọc chấp nhận trễ trong giới hạn phù hợp. |
| `public` | Cho phép shared cache lưu response trong những trường hợp HTTP quy định. | Dữ liệu công khai cho nhiều người dùng. |
| `private` | Response chỉ dành cho private cache; **shared cache không được lưu**. | Dữ liệu cá nhân hóa mà local/private cache được phép lưu. |
| `no-store` | Cache không được lưu phần nào của request/response chịu chỉ thị này. | Dữ liệu nhạy cảm không được lưu ở cache theo chính sách. |
| `no-cache` | Có thể lưu nhưng phải revalidate trước khi tái sử dụng theo quy tắc. | Muốn giảm payload bằng conditional GET nhưng kiểm tra với origin. |
| `must-revalidate` | Khi stale, phải revalidate thành công trước khi dùng lại theo quy tắc. | Không muốn cache trả bản cũ trong tình huống không hợp lệ. |

**Phân biệt `no-cache` và `no-store`:** `no-cache` không có nghĩa “cấm lưu”; nó yêu cầu kiểm tra lại trước khi sử dụng. `no-store` ngăn cache cố ý lưu theo chỉ thị. Chọn sai sẽ làm tốn tài nguyên hoặc rò dữ liệu.

### 5.2. Conditional GET với ETag và 304

Giả sử client đã có `ETag: "product-SKU-01-v4"` và muốn hỏi liệu representation đổi chưa:

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-SKU-01-v4"
```

Nếu validator còn khớp và điều kiện GET cho phép, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "product-SKU-01-v4"
Cache-Control: public, max-age=60
```

`304 Not Modified` **không mang body chứa sản phẩm mới**. Cache/client có thể tái sử dụng representation đã lưu và cập nhật metadata theo quy tắc HTTP. Khi tài nguyên thay đổi, server thường trả `200 OK` cùng representation và validator mới.

`ETag` là **opaque validator**, không bắt buộc có dạng version đọc được và client không nên tách chuỗi để suy ra thời điểm cập nhật. Strong và weak ETags có cơ chế so sánh khác nhau. Ngoài cache, strong ETag kết hợp `If-Match` còn có thể giúp cập nhật có kiểm soát version, tránh ghi đè ngoài ý muốn.

### 5.3. Vary, quyền truy cập và an toàn cache

Nếu response khác nhau theo `Accept-Language`, server có thể gửi:

```http
Vary: Accept-Language
```

Cache cần xét giá trị request field tương ứng khi chọn representation. Nếu API trả dữ liệu theo tenant, người dùng hoặc quyền truy cập, phải cẩn trọng hơn nhiều:

- Response có dữ liệu cá nhân và được phép cache cục bộ có thể dùng `Cache-Control: private` theo chính sách.
- Response chứa bí mật hoặc dữ liệu không được phép lưu có thể dùng `Cache-Control: no-store`.
- Không giả định URL giống nhau thì representation của hai người dùng luôn giống nhau.
- Với request chứa `Authorization`, shared cache có các quy tắc đặc biệt; không tự ý bật shared caching nếu chưa kiểm chứng chỉ thị response và phân tách quyền theo HTTP.
- Việc dùng cache **không thay thế phân quyền**: server vẫn phải xác định caller được xem tài nguyên nào.

Ví dụ `GET /v1/me/profile` trả thông tin mỗi người dùng. Đặt `Cache-Control: public, max-age=3600` thiếu xem xét sẽ tạo nguy cơ shared cache trả profile sai đối tượng. Trong API chứa dữ liệu cá nhân hoặc thông tin tài chính, lỗi cấu hình cache là **rủi ro bảo mật**, không chỉ lỗi hiệu năng.

### 5.4. Cache giúp gì và gây khó khăn gì?

| Lợi ích | Chi phí hoặc rủi ro |
| --- | --- |
| Giảm request đến origin, giảm latency và băng thông. | Dữ liệu có thể stale khi tài nguyên vừa cập nhật. |
| Giảm tải khi nhiều client đọc nội dung giống nhau. | Invalidation phức tạp với dữ liệu liên quan nhiều tài nguyên. |
| CDN và proxy cache giúp phân phối nội dung gần client. | Cấu hình `Vary` và shared cache sai có thể rò dữ liệu. |
| Conditional requests giảm payload với `304`. | Vẫn có thể phải đi mạng để revalidate; phải xử lý validator đúng. |

Thông thường các phản hồi **GET/HEAD** là ứng viên tự nhiên cho cache, tùy status, header và quy tắc HTTP. Cần đọc semantics cụ thể; không kết luận “mọi POST không bao giờ cache được” vì HTTP có các điều kiện riêng cho việc cache một số response của POST. Trong thiết kế API thực tế, hãy công bố **chính sách cache theo từng resource và operation**.

## 6. Hệ thống phân lớp: client không cần biết toàn bộ đường đi

Ràng buộc **layered system** cho phép một thành phần chỉ nhìn thấy và tương tác với lớp liền kề trong kiến trúc; client không nhất thiết biết mình đang giao tiếp trực tiếp với server cuối cùng hay qua trung gian. Các tầng có thể cung cấp cache, cân bằng tải, định tuyến, xác thực, giới hạn tốc độ hoặc tách dịch vụ bên trong.

```mermaid
flowchart LR
    C["Web / Mobile / Partner"] --> E["CDN / Edge"]
    E --> G["API Gateway"]
    G --> A["Application API"]
    A --> D[("Database")]
    G --> B["Other Services"]
```

Client gửi `GET https://api.shop.example/v1/products/SKU-01`. Theo chính sách, edge có thể trả bản cache hợp lệ; nếu không, gateway chuyển yêu cầu tới application service. Client vẫn nhận **một response HTTP theo hợp đồng**. Việc đổi máy chủ nội bộ, tăng số instance hoặc thay địa chỉ upstream không nên bắt client học lại topology.

### 6.1. Lợi ích của layer

- **Tách triển khai:** server ứng dụng có thể được phân nhóm, dịch chuyển hoặc thay thế phía sau gateway.
- **Quy định chính sách tập trung:** gateway có thể kiểm tra token, giới hạn tốc độ, áp dụng routing và ghi nhận telemetry.
- **Cải thiện hiệu năng:** CDN/cache xử lý các GET phù hợp, load balancer phân phối kết nối.
- **Giới hạn vùng tin cậy:** network policy, mTLS, ACL hoặc các kiểm tra khác có thể được đặt giữa các tầng.
- **Phân tích lỗi:** correlation ID/tracing giúp thấy request đi qua những lớp nào.

Layering **không có nghĩa** mọi API bắt buộc phải có CDN, gateway, service mesh và microservices. Một dịch vụ nhỏ có thể chỉ có client và server, vẫn áp dụng được ràng buộc cơ bản. Mức phân lớp được chọn theo yêu cầu thực tế.

### 6.2. Chi phí của các tầng trung gian

| Vấn đề | Hệ quả | Cách thiết kế hợp đồng và vận hành |
| --- | --- | --- |
| Thêm hop qua gateway/proxy | Tăng latency và điểm có thể lỗi. | Theo dõi p95/p99 theo từng chặng, giữ timeout/deadline hợp lý. |
| Header bị biến đổi | Sai `Host`, `Forwarded`, `Vary`, `Authorization`, tracing. | Thống nhất header policy và danh sách proxy tin cậy. |
| Cache không phù hợp | Trả dữ liệu stale hoặc dữ liệu sai tenant. | Xác định cache key, `Cache-Control`, `Vary`, quyền và invalidation. |
| Gateway thành điểm nghẽn | `429`, `502`, `503`, `504` hoặc hết pool. | Capacity planning, HA, bảo vệ downstream, retry có kiểm soát. |
| TLS kết thúc ở edge | Đường truyền tiếp theo có boundary bảo mật khác. | Công bố chính sách TLS/mTLS nội bộ và tin cậy từng hop. |
| Logging qua nhiều tầng | Trùng log, khó xác định nơi sinh lỗi. | Correlation/trace IDs và tránh ghi token hoặc body nhạy cảm. |

Ví dụ client nhận:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Upstream chưa phản hồi đúng hạn","status":504}
```

`504` có thể do gateway trả vì backend không phản hồi đúng hạn. Điều này **không chứng minh backend chưa xử lý thao tác**, đặc biệt khi client vừa gửi một POST tạo đơn hoặc thanh toán. Hợp đồng cần có idempotency key/operation ID hoặc cơ chế đối soát để client quyết định có thể retry hay không.

### 6.3. Gateway không được biến thành “nguồn tin cậy tuyệt đối”

Nếu gateway xác thực token rồi chuyển identity qua header nội bộ, backend chỉ nên tin header đó từ **proxy đã xác thực và được cấu hình tin cậy**. Đừng để một client bên ngoài tự gửi `X-User-ID: admin` để backend tin là quản trị viên. Tương tự, cần xử lý `Forwarded`/`X-Forwarded-For` đúng chuỗi trust và tránh tin một địa chỉ IP do client tự khai báo.

Layered system tăng khả năng áp dụng bảo mật theo lớp, nhưng **không miễn trách nhiệm phân quyền cấp tài nguyên** của ứng dụng. Gateway có thể kiểm tra token hợp lệ, còn server vẫn phải quyết định người dùng đó có quyền đọc đơn hàng cụ thể không.

## 7. Bốn ràng buộc phối hợp trong một luồng request

Xem request đọc sản phẩm có cache:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Cache
    participant S as Catalog API
    participant DB as Database
    C->>G: GET /v1/products/SKU-01
    alt Cache có response fresh phù hợp
        G-->>C: 200 + headers + representation đã lưu
    else Không có bản cache hợp lệ
        G->>S: GET /v1/products/SKU-01
        S->>DB: Đọc trạng thái tài nguyên
        DB-->>S: Thông tin sản phẩm
        S-->>G: 200 + Cache-Control + ETag + JSON
        G-->>C: Response HTTP
    end
```

Giải thích từng ràng buộc:

1. **Client–server:** client gửi hợp đồng `GET /products/{sku}`, server sở hữu dữ liệu catalog và cách tính giá.
2. **Stateless:** request tự định danh `SKU-01` và gửi ngữ cảnh cần thiết; backend không phải nhớ client vừa chọn sản phẩm nào ở request trước.
3. **Cache:** `Cache-Control`/`ETag` cho cache biết khi nào được dùng lại representation hoặc revalidate.
4. **Layered system:** client làm việc với URL công khai, có thể nhận response từ gateway/cache hoặc application server mà không cần biết cấu trúc triển khai.

Ví dụ trên minh họa một **luồng đọc**. Với `POST /orders`, quy tắc cache và retry sẽ khác; đặc biệt khi server đã commit nhưng response bị mất, client phải kiểm tra idempotency và kết quả nghiệp vụ. Không nên suy từ bốn ràng buộc rằng mọi thao tác HTTP có thể tự động retry vô hạn.

## 8. Uniform interface là mối liên hệ quan trọng với bốn ràng buộc

REST gắn với một **uniform interface**, không phải chỉ tách client–server rồi dùng GET/POST. Fielding mô tả các thành phần chính của ràng buộc này:

1. **Identification of resources:** tài nguyên được định danh, thường qua URI trong API HTTP.
2. **Manipulation of resources through representations:** client và server trao đổi representation của tài nguyên; thao tác được hiểu theo ngữ nghĩa method và media type.
3. **Self-descriptive messages:** các thông điệp có đủ thông tin và metadata cần thiết để được hiểu theo ngữ nghĩa chung, không chỉ dựa vào một giao thức riêng không được mô tả.
4. **Hypermedia as the engine of application state (HATEOAS):** các representation hoặc media type cung cấp các điều hướng/hành động hợp lệ để client có thể tiến triển qua trạng thái ứng dụng.

Ví dụ một response có liên kết điều hướng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=15

{
  "id": "ord_1042",
  "status": "created",
  "links": {
    "self": "/v1/orders/ord_1042",
    "cancel": "/v1/orders/ord_1042/cancellation"
  }
}
```

Các `links` trên là **quy ước riêng của API**. Để client thật sự theo các điều khiển hypermedia, contract còn phải chỉ ra ý nghĩa của quan hệ, phương thức tương ứng, media type, điều kiện sử dụng và khả năng liên kết thay đổi theo trạng thái. Chỉ thêm object `links` chưa tự động làm API đáp ứng đầy đủ HATEOAS.

Một API dùng HTTP, JSON và các URI tài nguyên nhưng buộc client hard-code toàn bộ luồng thao tác từ tài liệu ngoài băng thông có thể được gọi là **REST-style/REST-inspired HTTP API**. Trong cách hiểu nghiêm ngặt theo Fielding, thiếu hypermedia là thiếu một phần quan trọng của uniform interface. Điều này không tự phủ nhận giá trị thực tiễn của API; chỉ nên **mô tả mức tuân thủ kiến trúc chính xác**.

**Code-on-demand** là ràng buộc *tùy chọn* của REST: server có thể chuyển mã đến client để mở rộng chức năng khi phù hợp (ví dụ mã thực thi trong trình duyệt). Nó không bắt buộc với một API JSON phục vụ backend-to-backend và không liên quan đến việc backend “trả JavaScript thay JSON” như một tiêu chí REST duy nhất.

## 9. Các ngộ nhận thường gặp khi thiết kế API REST

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Dùng HTTP + JSON là REST.” | Đây là protocol và representation, chưa nói đủ ràng buộc kiến trúc. | Xem client–server, stateless, cache, uniform interface và layered system; code-on-demand là tùy chọn. |
| “Stateless nghĩa là server không có database.” | Nhầm resource state với trạng thái phiên hội thoại. | Server có thể lưu giỏ hàng, đơn hàng; request vẫn cần tự chứa ngữ cảnh cần thiết. |
| “REST bắt buộc dùng JWT, không được dùng cookie.” | REST không quy định một loại credential duy nhất. | Mỗi request phải được xác thực/hiểu độc lập; quản lý trạng thái phiên hội thoại mới là vấn đề cần xem. |
| “Bất kỳ GET nào cũng nên cache một giờ.” | Phụ thuộc dữ liệu, quyền, thay đổi và luật cache. | Công bố `Cache-Control`, validator và policy theo resource. |
| “`no-cache` có nghĩa không được lưu.” | Nhầm quy tắc sử dụng lại với lưu trữ. | `no-cache` thường cho phép lưu nhưng yêu cầu revalidation; `no-store` là chỉ thị không lưu. |
| “Có CDN nên backend không cần kiểm tra quyền.” | CDN/gateway không thay thế object-level authorization. | Xây trust boundary, xác thực và phân quyền qua từng lớp phù hợp. |
| “REST chỉ dùng request–response đồng bộ.” | Stateless và client–server không cấm job có trạng thái. | Dùng `202` và tài nguyên job, polling hoặc callback theo hợp đồng. |
| “Nhiều layer tự động tăng hiệu năng.” | Thêm hop và proxy cũng gây latency và lỗi. | Đo, chọn tầng phù hợp và quản lý cache, timeout, capacity. |
| “POST timeout thì server chưa tạo đơn.” | Response có thể mất sau khi transaction đã commit. | Công bố idempotency/operation ID và cơ chế tra cứu/đối soát. |
| “URI có ID khó đoán là đủ bảo mật.” | Không ngăn người dùng truy cập tài nguyên ngoài quyền khi có ID. | Kiểm tra quyền trên từng tài nguyên và theo tenant. |

## 10. REST trong thiết kế hợp đồng, độ tin cậy và tương thích

Một ràng buộc kiến trúc có thể giúp giảm phụ thuộc, nhưng **hợp đồng API** vẫn phải nói rõ các quyết định vận hành.

| Phía thiết kế | Câu hỏi cần trả lời |
| --- | --- |
| **Tài nguyên và URI** | URI có ổn định, xác định đúng resource, có thể đổi cách triển khai mà không đổi ID không? |
| **Method và ngữ nghĩa** | GET có an toàn (không có tác động được yêu cầu) không? PUT/DELETE có đáp ứng idempotency theo HTTP không? |
| **Stateless** | Mỗi request có đủ ID, credential, precondition và các tham số cần thiết không? |
| **Cacheability** | Resource nào được cache, bao lâu, riêng hay chung, revalidate bằng gì, cache key gồm các yếu tố nào? |
| **Layering** | Gateway, service mesh, CDN có giữ nguyên ngữ nghĩa method/status/headers không? Có trust boundary và kiểm tra quyền đúng không? |
| **Lỗi và phục hồi** | Khi timeout hoặc `502/504`, client có biết thao tác đã xảy ra không? Có retry an toàn không? |
| **Phiên bản và thay đổi** | Thêm/xóa trường, đổi trạng thái, cache policy, redirect hoặc schema ảnh hưởng consumer hiện tại ra sao? |
| **Quan sát hiệu năng** | Có đo latency đầu cuối, cache hit rate, error rate, p95/p99, upstream latency và retry count không? |

### 10.1. Stateless và idempotency không phải một

Một `POST /orders` có thể hoàn toàn **stateless** ở giao diện request: body chứa đủ chi tiết đơn và access token, server không cần nhớ hội thoại trước. Nhưng nếu cùng request được gửi hai lần, nó vẫn có thể tạo **hai đơn**. Stateless **không bảo đảm idempotent**.

Nếu việc tạo đơn cần retry an toàn:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Idempotency-Key: tenant-17-order-1042
Content-Type: application/json

{
  "externalOrderId": "WEB-1042",
  "items": [{"sku": "SKU-01", "quantity": 2}]
}
```

`Idempotency-Key` là **cơ chế theo hợp đồng ứng dụng**: provider phải định nghĩa scope, TTL, xử lý cùng key khác payload và kết quả khi retry. Việc server lưu khóa chống trùng là trạng thái vận hành/nghiệp vụ cần thiết, **không tự tạo phiên hội thoại ẩn** và không mặc nhiên phá stateless. Một request mới vẫn mang đủ dữ liệu để được giải nghĩa độc lập.

### 10.2. Một API có thể stateless mà vẫn bảo vệ việc ghi đồng thời

Client đọc tài nguyên và nhận `ETag`; khi sửa gửi `If-Match`:

```http
PATCH /v1/orders/ord_1042 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
If-Match: "order-v5"
Content-Type: application/merge-patch+json

{"note":"Giao buổi chiều"}
```

Nếu version đã thay đổi, server có thể trả `412 Precondition Failed` mà không ghi đè. Điều này phù hợp stateless: precondition nằm **trong request**, trạng thái bản ghi hiện tại nằm ở **tài nguyên server**, không phụ thuộc vào một session trước đó.

### 10.3. Compatibility khi thay cách cache hoặc phân lớp

Provider chuyển từ một backend sang gateway + CDN. Dù URL và JSON giữ nguyên, thay đổi `Cache-Control`, `Vary`, `ETag`, redirects, auth headers hoặc thời gian stale có thể khiến client hành xử khác. Vì vậy:

- Thử contract qua **đường đi thật** gồm gateway/cache, không chỉ test controller riêng lẻ.
- Kiểm tra cache key phân biệt query, representation và danh tính khi cần.
- Kiểm tra retry/idempotency khi response bị mất hoặc gateway timeout.
- Kiểm tra header mà client dựa vào (chẳng hạn `ETag`, `Location`, `Retry-After`) còn được chuyển đúng.
- Có kế hoạch version/deprecation và thông báo cho consumer nếu thay đổi ảnh hưởng hành vi công khai.

## 11. Một thiết kế API nhỏ áp dụng bốn ràng buộc

Giả sử cần công bố API danh mục và giỏ hàng. Một đề xuất cân bằng:

| Endpoint | Hành vi | Trạng thái và chính sách |
| --- | --- | --- |
| `GET /v1/products/{sku}` | Đọc sản phẩm công khai. | `200` + JSON, ETag và `public, max-age=60` nếu thông tin có thể chấp nhận trễ. |
| `GET /v1/carts/{cartId}` | Đọc giỏ của người có quyền. | `200` + JSON; `private` hoặc `no-store` tùy độ nhạy cảm. |
| `PUT /v1/carts/{cartId}/items/{sku}` | Thiết lập số lượng của một mục trong giỏ. | Request nêu đích, số lượng và credential; kiểm tra quyền và concurrency. |
| `POST /v1/orders` | Tạo đơn từ các dữ liệu đã quy định. | `201` + `Location` khi hoàn thành; hỗ trợ chống trùng theo hợp đồng nếu cần retry. |
| `GET /v1/orders/{orderId}` | Đọc trạng thái đơn. | `200`, `404` hoặc lỗi quyền; cache riêng/không lưu khi chứa dữ liệu nhạy cảm. |

Ví dụ thiết kế response cho giỏ hàng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "cart-1042-v7"

{
  "id": "cart_1042",
  "items": [
    {"sku": "SKU-01", "quantity": 2}
  ],
  "total": 360000,
  "currency": "VND"
}
```

Ở đây `no-store` là quyết định thận trọng khi giỏ mang dữ liệu riêng theo người dùng; kết hợp `private, no-store` phần lớn là dư về mặt chỉ thị lưu cache nhưng có thể giúp người đọc thấy ý định. `ETag` vẫn có thể phục vụ kiểm soát cập nhật nếu API hỗ trợ, dù response này không được cache lưu lại. Trên thực tế cần xem việc client có cần lưu validator tại chỗ cho điều kiện cập nhật hay không.

### 11.1. OpenAPI có thể ghi lại phần nào?

Một đoạn OpenAPI 3.1 minh họa các mã phản hồi và cache header cho `GET /products/{sku}`:

```yaml
openapi: 3.1.0
info:
  title: Shop Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /products/{sku}:
    get:
      summary: Đọc sản phẩm
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Sản phẩm công khai
          headers:
            Cache-Control:
              schema:
                type: string
              description: Chính sách cache của representation
            ETag:
              schema:
                type: string
              description: Validator nếu server cung cấp
          content:
            application/json:
              schema:
                type: object
                required: [sku, name, price, currency]
                properties:
                  sku:
                    type: string
                  name:
                    type: string
                  price:
                    type: integer
                    minimum: 0
                  currency:
                    type: string
        "304":
          description: Representation chưa thay đổi, không có body
        "404":
          description: Không tìm thấy sản phẩm
```

OpenAPI mô tả được URI, operation, parameters, response, schema và header; nhưng **không tự kiểm chứng** stateless, tính đúng của cache, cấu trúc layer hoặc HATEOAS. Cần thêm kiểm thử và xem xét kiến trúc thực tế.

## 12. Kiểm tra thực tế bốn ràng buộc

### 12.1. Kiểm tra stateless

1. Gửi một request có đủ URI, credential và body.
2. Gửi lại đúng loại request đó từ client mới không có lịch sử gọi trước (với dữ liệu/phiên bản thích hợp).
3. Đi qua các instance khác nhau hoặc khởi động lại một instance nếu môi trường kiểm thử cho phép.
4. Xem request có bị phụ thuộc vào “current customer”, “selected cart” hay tiến trình hội thoại cất riêng trong RAM một node không.

Mục đích là xác minh **khả năng diễn giải request độc lập**. Không dùng một POST có side effect làm phép thử gửi lặp nếu chưa có idempotency.

### 12.2. Kiểm tra caching

Thử GET và quan sát header:

```bash
curl -i https://api.example.org/v1/products/SKU-01
```

Nếu response có `ETag: "product-v4"`, thử conditional GET:

```bash
curl -i -H 'If-None-Match: "product-v4"' https://api.example.org/v1/products/SKU-01
```

Trong môi trường Windows PowerShell cần xem cách trích dẫn chuỗi và có thể dùng `curl.exe` để tránh alias. Kết quả `304` chỉ phù hợp khi validator còn khớp và server hỗ trợ điều kiện tương ứng. Kiểm tra thêm `Cache-Control`, `Vary`, `Age` khi có cache trung gian, và xác minh dữ liệu cá nhân **không xuất hiện trong shared cache**.

### 12.3. Kiểm tra layered system

Gửi các request hợp lệ/không hợp lệ **qua public endpoint** và đối chiếu gateway log, backend log bằng correlation ID. Kiểm tra:

- Gateway có giữ đúng method, path, query, headers thiết yếu và status/body không?
- `401/403` có bị biến thành `200` sai hoặc vô tình lộ dữ liệu giữa tenant không?
- Khi backend chậm, `502/504` được nhận diện và ghi log đúng nơi phát sinh không?
- TLS kết thúc ở đâu; forwarded identity và network policy có được kiểm soát không?
- Cache có thể trả nội dung sai quyền hoặc quá hạn so với contract không?

### 12.4. Kiểm tra tính phù hợp với client–server

Thay mô phỏng nguồn dữ liệu nội bộ mà giữ nguyên request/response contract; nếu client vẫn hoạt động thì API đã cách ly được một phần triển khai. Nếu đổi tên cột database khiến mobile phải cập nhật, có thể provider đang để lộ quá nhiều chi tiết nội bộ qua representation.

## 13. Bài tập vận dụng

**Bài 1 — Stateless hay stateful?** Hệ thống có ba endpoint:

```text
POST /session/select-customer  {"customerId":"C-1"}
POST /session/select-cart      {"cartId":"cart_1"}
POST /cart/add                 {"sku":"SKU-01","quantity":1}
```

Trong đó server lưu customer/cart hiện tại theo session ID. Hãy chỉ ra ràng buộc bị ảnh hưởng và đề xuất endpoint thay thế.

**Bài 2 — State của tài nguyên.** API `POST /orders` tạo order, ghi database và trả `201 Created`. Server lưu status `paid` và `shipped` để client đọc sau. Có vi phạm stateless không? Vì sao?

**Bài 3 — Cache nhạy cảm.** `GET /v1/me/profile` trả dữ liệu tài khoản và đang có `Cache-Control: public, max-age=3600`. Nêu rủi ro và cách điều chỉnh theo tính nhạy cảm.

**Bài 4 — Layered system.** Client nhận `504 Gateway Timeout` sau khi POST tạo đơn. Backend đã ghi đơn nhưng chưa trả kịp. Client có thể tự động gửi lại POST không? Hợp đồng cần thông tin gì để phục hồi?

**Bài 5 — Đánh giá nhận định.** Đúng hay sai: “API có JSON, `GET /products`, `POST /orders`, và dùng HTTPS thì chắc chắn tuân thủ đầy đủ REST”. Hãy nêu các ràng buộc còn cần xem.

**Bài 6 — Cache validation.** Client có bản sản phẩm với `ETag: "v12"`. Sau khi gửi `If-None-Match: "v12"`, server trả `304`. Client nên làm gì với body và bản representation đã lưu?

**Bài 7 — Scale và session affinity.** Một API chỉ xử lý được request thứ hai nếu đi đúng instance giữ `selectedProject` trong RAM. Vì sao điều này gây khó khăn khi tăng số instance? Thiết kế thay thế ra sao?

<details>
<summary>Gợi ý đáp án</summary>

1. Vi phạm stateless vì `/cart/add` thiếu ngữ cảnh giỏ hàng, dựa vào session server. Có thể dùng `PUT /v1/carts/{cartId}/items/{sku}` với body `{"quantity":1}`, đồng thời kiểm tra quyền trên cart và user từ credential của request.
2. Không. Status của order là **resource state** do server quản lý; request tiếp theo vẫn chỉ định `/orders/{orderId}` và có đủ thông tin cần thiết.
3. Shared cache có thể phục vụ profile sai người hoặc lưu dữ liệu riêng tư. Dùng `private` khi private cache được phép lưu, hoặc `no-store` nếu không được lưu; kiểm tra thêm `Vary`, `Authorization`, tính đúng của cache key và phân quyền.
4. Không thể kết luận backend chưa tạo đơn. Retry chỉ an toàn nếu hợp đồng hỗ trợ idempotency/khóa nghiệp vụ hoặc cơ chế tra cứu `operationId`; cần xử lý kết quả mơ hồ, deadline và backoff.
5. Sai. Cần kiểm tra client–server, stateless, cache, layered system và đặc biệt uniform interface/HATEOAS; code-on-demand là tùy chọn.
6. `304` không có body representation mới. Client/cache có thể dùng bản đã lưu sau khi revalidation thành công và cập nhật metadata theo quy tắc HTTP.
7. Instance affinity tạo phụ thuộc vào bộ nhớ phiên của một node, khó load balance và phục hồi khi node chết. Đưa `projectId` vào request và quản lý trạng thái project như tài nguyên truy vấn được, không giấu trong RAM của một instance.

</details>

## 14. Checklist quyết định kiến trúc

Trước khi gọi một API là RESTful hoặc áp dụng các ràng buộc REST, hãy trả lời:

1. **Client–server:** hai phía có thể thay đổi công nghệ/giao diện/triển khai độc lập theo một hợp đồng ổn định không?
2. **Stateless:** mỗi request có đủ ngữ cảnh? Có hidden session state khiến request phụ thuộc vào chuỗi trước đó không?
3. **Resource state:** server đang lưu trạng thái tài nguyên rõ URI, hay nhầm nó với session state?
4. **Cache:** từng response được định nghĩa cacheable/non-cacheable ra sao; header `Cache-Control`, `Vary`, `ETag` có đúng?
5. **Bảo mật cache:** representation theo người dùng/tenant có thể bị shared cache phục vụ sai người không?
6. **Layered system:** các tầng có giữ đúng ngữ nghĩa HTTP, phân quyền, header và trust boundary không?
7. **Uniform interface:** URI, method, representation, self-descriptive messages và hypermedia được áp dụng đến mức nào?
8. **Độ tin cậy:** timeout, retry, idempotency, trạng thái nghiệp vụ và lỗi từ gateway được quy định thế nào?
9. **Hiệu năng:** cache hit ratio, latency, p95/p99, tải origin, số hop và tỷ lệ timeout có phù hợp?
10. **Tương thích:** đổi cache policy, schema, gateway routing hoặc auth có làm consumer hiện tại sai hành vi không?

Không có ràng buộc nào tự giải quyết mọi khó khăn của hệ thống phân tán. Giá trị đến từ việc **thiết kế các ranh giới nhất quán** và kiểm chứng chúng trên đường đi thật.

## 15. Tài liệu tham khảo

- [Roy Thomas Fielding, *Architectural Styles and the Design of Network-based Software Architectures* (2000), Chương 5](https://ics.uci.edu/~fielding/pubs/dissertation/rest_arch_style.htm): nguồn gốc các ràng buộc client–server, stateless, cache, uniform interface, layered system và code-on-demand.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): phương thức, status code, định danh tài nguyên, conditional requests, validators và headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, `Cache-Control`, shared/private caches, `Vary` và cache validation.
- [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): định danh URI, URI reference và các thành phần URL.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): định dạng lỗi có cấu trúc cho các trường hợp HTTP phù hợp.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): đặc tả các endpoint, request, response, tham số và schema trong hợp đồng API.

**Điểm ghi nhớ:** client–server tách trách nhiệm; stateless khiến request tự chứa ngữ cảnh; cache chỉ ra khi nào response được dùng lại; layered system cho phép thêm trung gian mà không buộc client hiểu topology. Các ràng buộc này kết hợp với uniform interface để tạo một API có **hợp đồng giao tiếp rõ ràng, dễ mở rộng, bảo mật và thay đổi có kiểm soát**.
