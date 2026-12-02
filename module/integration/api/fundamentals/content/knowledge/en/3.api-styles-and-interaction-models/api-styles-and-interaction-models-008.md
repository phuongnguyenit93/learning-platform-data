# Giao diện thống nhất, biểu diễn tài nguyên và vai trò của liên kết hypermedia

## 1. Nhìn API như một hợp đồng tương tác

Giả sử ứng dụng chăm sóc khách hàng cần theo dõi một đơn hàng. Khi đơn mới được tạo, người dùng có thể xem chi tiết, thanh toán hoặc hủy trong thời hạn cho phép. Sau khi đơn được giao cho hãng vận chuyển, lựa chọn hủy có thể biến mất; khi đơn hoàn tất, người dùng có thể yêu cầu hỗ trợ sau bán hàng. Nếu ứng dụng tự ghép URL và tự quyết định thao tác chỉ từ một trường `status`, hai bên dễ lệch nhau khi quy trình thay đổi.

**Giao diện thống nhất (uniform interface)** là một ràng buộc kiến trúc quan trọng của REST: các thành phần giao tiếp qua những quy ước nhất quán về tài nguyên, biểu diễn, thông điệp và khả năng chuyển trạng thái. **Hypermedia** cho phép phản hồi chứa các liên kết hoặc mô tả hành động để client khám phá các bước hợp lệ trong ngữ cảnh hiện tại.

Bài học thuộc chương **Các kiểu API và mô hình tương tác** của `INTEGRATION_API_FUNDAMENTALS`. Trong thiết kế API như hợp đồng giao tiếp giữa các hệ thống, cần xác định không chỉ hình dạng JSON mà còn cách truy cập tài nguyên, ý nghĩa phương thức HTTP, lỗi, bảo mật, cache, phiên bản và mức độ phụ thuộc giữa các hệ thống.

Sau bài này, người học có thể:

- Giải thích bốn thành phần của ràng buộc *uniform interface* trong REST.
- Phân biệt **tài nguyên**, **trạng thái tài nguyên**, **biểu diễn** và **trạng thái ứng dụng**.
- Thiết kế phản hồi có các liên kết và điều khiển hypermedia thể hiện bước tiếp theo.
- Đánh giá liên kết hypermedia theo khả năng tương thích, hiệu năng, bảo mật và độ tin cậy.
- Biết khi nào API HTTP dùng tài nguyên và phương thức phù hợp nhưng chưa thực hiện đầy đủ cách điều hướng hypermedia của REST.

## 2. Bốn thành phần của giao diện thống nhất

Trong mô hình REST được Roy Fielding mô tả, *uniform interface* bao gồm bốn ràng buộc con. Chúng bổ trợ nhau; một API chỉ dùng JSON và các URL mang danh từ chưa đủ để kết luận đã thỏa mọi ràng buộc REST.

| Ràng buộc con | Ý nghĩa thiết kế | Câu hỏi khi đánh giá API |
|---|---|---|
| **Định danh tài nguyên trong yêu cầu** (*identification of resources*) | Client dùng định danh tài nguyên, thường là URI, để chỉ rõ đối tượng cần tương tác. | URL xác định rõ tài nguyên nào, khác với tên của một hàm nội bộ ra sao? |
| **Thao tác tài nguyên thông qua biểu diễn** (*manipulation through representations*) | Client nhận biểu diễn có đủ thông tin theo hợp đồng để hiểu và đề xuất thay đổi trạng thái tài nguyên khi được phép. | Biểu diễn, trường và điều kiện thay đổi có được mô tả rõ ràng không? |
| **Thông điệp tự mô tả** (*self-descriptive messages*) | Thông điệp mang đủ ngữ nghĩa giao thức và metadata cần thiết để thành phần nhận diễn giải theo hợp đồng. | Phương thức, status, media type, cache, điều kiện và kiểu quan hệ được hiểu thế nào? |
| **Hypermedia là động lực của trạng thái ứng dụng** (*HATEOAS*) | Trạng thái tương tác tiếp theo được hướng dẫn bởi các liên kết/hành động trong biểu diễn hiện tại. | Client biết bước tiếp theo từ phản hồi hay phải tự ghép mọi URL theo quy trình viết sẵn? |

REST còn có các ràng buộc kiến trúc khác như client–server, stateless, cacheable, layered system và *code on demand* tùy chọn. Bài này tập trung vào uniform interface và vai trò của biểu diễn/hypermedia; sử dụng HTTP không tự động bảo đảm mọi ràng buộc khác.

### 2.1. Định danh tài nguyên: nói về “cái gì”

Một tài nguyên là khái niệm được dịch vụ công bố và có thể được định danh: sản phẩm, đơn hàng, tập đơn hàng, yêu cầu hủy đơn hoặc một báo cáo. Tài nguyên không bắt buộc ánh xạ một–một với bảng hoặc hàng trong cơ sở dữ liệu.

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

`/v1/orders/o_204` định danh một đơn hàng. `GET` yêu cầu biểu diễn của đơn; `POST` đến `/v1/orders/o_204/cancellation-requests` có thể biểu thị việc tạo **một yêu cầu hủy đơn**. Phương thức HTTP cung cấp ngữ nghĩa thao tác, còn URI nêu đích mà thao tác áp dụng.

Tên đường dẫn không phải tiêu chuẩn duy nhất quyết định thiết kế đúng. Tuy vậy, sử dụng các tài nguyên có ý nghĩa ổn định thường giúp tránh những endpoint HTTP kiểu `GET /runCancelOrder?id=204` gây tác động ghi dù GET được định nghĩa là safe.

### 2.2. Thao tác qua biểu diễn: trao đổi nội dung có ngữ nghĩa

Client không cần biết OMS lưu đơn hàng trong bảng nào. Nó nhận biểu diễn và dùng hợp đồng công khai để yêu cầu thay đổi:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "currency": "VND"
}
```

Biểu diễn cho client biết trạng thái và giá trị tại thời điểm đọc. Nếu muốn yêu cầu thay đổi hợp lệ, client dùng phương thức, đường dẫn và cấu trúc payload được hợp đồng cho phép. **Không được hiểu việc một trường xuất hiện trong JSON là client có quyền sửa nó.** Ví dụ `totalAmount` thường do hệ thống đơn hàng tính và bảo vệ bằng quy tắc nghiệp vụ.

### 2.3. Thông điệp tự mô tả: hiểu được ý nghĩa truyền thông

Ví dụ phản hồi có `HTTP/1.1 200 OK`, `Content-Type: application/json`, `ETag`, `Cache-Control` và dữ liệu JSON. Status, media type và header cho bên nhận biết cách diễn giải, kiểm tra lại hoặc lưu biểu diễn. Khi một hành động bị từ chối, status và schema lỗi cũng là phần hợp đồng.

Một thông điệp chỉ có JSON hợp lệ nhưng không có quy ước rõ về kiểu trường, ý nghĩa `status` hay liên kết hành động thì vẫn thiếu thông tin cho việc tích hợp bền vững. Tính tự mô tả phụ thuộc vào ngữ nghĩa của HTTP, media type, kiểu quan hệ và những định nghĩa được công bố; không phải mọi quy tắc nghiệp vụ đều tự xuất hiện một cách kỳ diệu từ tên khóa JSON.

### 2.4. Hypermedia hướng dẫn trạng thái ứng dụng

Client nhận biểu diễn cùng **các điều khiển có thể thực hiện** (*hypermedia controls*): liên kết để xem tài nguyên liên quan, liên kết phân trang, hoặc mô tả hành động gửi yêu cầu thay đổi. Chúng là một phần của những lựa chọn điều hướng ở thời điểm hiện tại, giúp server cung cấp đường đi thay vì buộc client tự đoán mọi địa chỉ.

Ví dụ đơn hàng còn trong giai đoạn cho phép hủy có thể công bố hành động yêu cầu hủy. Khi đơn đã giao, server không còn công bố hành động đó. Dù vậy, **server phải kiểm tra quyền và điều kiện nghiệp vụ mỗi khi nhận lệnh**: việc có liên kết trong phản hồi không thay thế kiểm soát bảo mật, vì trạng thái có thể thay đổi giữa hai request.

## 3. Tài nguyên, biểu diễn và trạng thái: ba khái niệm khác nhau

### 3.1. Một tài nguyên có thể có nhiều biểu diễn

**Tài nguyên** là đối tượng khái niệm mà API định danh. **Biểu diễn (representation)** là nội dung và metadata được truyền để mô tả trạng thái hiện tại hoặc dự định của tài nguyên trong một ngữ cảnh cụ thể. JSON, XML, HTML hoặc một định dạng tài liệu có thể là những biểu diễn khác nhau của cùng một tài nguyên.

Ví dụ cùng `/v1/products/p_204`:

```http
GET /v1/products/p_204 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":"p_204","name":"Bình giữ nhiệt","price":249000}
```

Một client khác có thể yêu cầu `Accept: text/html`; nếu API hỗ trợ, server trả HTML cho **cùng tài nguyên**. Khi server không hỗ trợ biểu diễn mà khách yêu cầu, API có thể phản hồi `406 Not Acceptable` tùy cách triển khai thương lượng nội dung.

`Accept` cho biết kiểu biểu diễn mong muốn; `Content-Type` cho biết kiểu dữ liệu được gửi; `Vary: Accept` giúp cache phân biệt các phản hồi theo cách khách lựa chọn biểu diễn. Không nhầm URI với chính bytes JSON: tài nguyên vẫn có thể tồn tại khi JSON và HTML khác nhau hoặc phiên bản biểu diễn thay đổi.

### 3.2. Trạng thái tài nguyên khác trạng thái ứng dụng

**Trạng thái tài nguyên** là những dữ kiện do server quản lý, như `order.status = CONFIRMED`. **Trạng thái ứng dụng** là thông tin mà client dùng để biết mình đang ở bước nào của hành trình tương tác: đang xem đơn, có thể tiếp tục thanh toán, xem vận chuyển, gửi yêu cầu hủy hoặc nhận kết quả đã xử lý.

```mermaid
flowchart LR
    A[Client đang xem danh sách đơn] -->|Liên kết order| B[Client đang xem đơn o_204]
    B -->|Liên kết payment| C[Client xem thông tin thanh toán]
    B -->|Hành động request-cancellation| D[Client theo dõi yêu cầu hủy]
    D -->|Liên kết order| B
```

Client không bắt buộc giữ toàn bộ sơ đồ URL trong mã nguồn: biểu diễn trả về có thể cho nó biết tài nguyên liên quan và các bước hợp lệ. Điều đó không có nghĩa server nắm hoàn toàn trạng thái UI, và cũng không có nghĩa ứng dụng có thể hành động mà không hiểu ý nghĩa kinh doanh. Client vẫn cần biết cách hiển thị, lựa chọn bước nào và xác nhận ý định người dùng.

### 3.3. Định danh ổn định và biểu diễn thay đổi theo thời gian

Một URI ổn định như `/v1/orders/o_204` có thể hôm nay trả `CONFIRMED`, ngày mai trả `SHIPPED`. Client nên hiểu phiên bản dữ liệu có thể đổi dù URI không đổi. Nếu hệ thống công bố `ETag`, khách có thể dùng `If-None-Match` để kiểm tra biểu diễn đã thay đổi hay chưa theo HTTP.

Các trường như `id`, `status`, `createdAt`, `updatedAt` phải được định nghĩa rõ kiểu, múi giờ, đơn vị và khả năng vắng mặt. Khi mở rộng schema, thêm trường tùy chọn thường dễ tương thích hơn đổi ý nghĩa trường cũ; nhưng thay đổi **quan hệ hoặc quy trình nghiệp vụ** cũng có thể ảnh hưởng client dù JSON schema không đổi.

## 4. Hypermedia: liên kết, quan hệ và hành động

Để một phản hồi hướng dẫn được tương tác, client cần biết không chỉ URL đích mà còn **quan hệ của đích với tài nguyên hiện tại**, và khi cần thay đổi trạng thái, cách gửi hành động.

### 4.1. Link là đường đến tài nguyên liên quan

Ví dụ một danh sách đơn có thể cung cấp các liên kết `self`, `next`, `prev` và liên kết đến từng đơn. Với HTTP, quan hệ liên kết (*link relation*) cũng có thể được cung cấp qua header `Link` theo RFC 8288:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?cursor=c_2>; rel="next"
Link: </v1/orders>; rel="self"

{
  "items": [
    {"id": "o_204", "status": "CONFIRMED"},
    {"id": "o_205", "status": "SHIPPED"}
  ]
}
```

`rel="next"` chỉ trang tiếp theo trong ngữ cảnh tập kết quả. Client sử dụng URL đã được cung cấp, tránh suy luận cursor bằng cách tự cộng số. Các quan hệ phổ biến như `self`, `next`, `prev` có ngữ nghĩa được chuẩn hóa; với quan hệ nghiệp vụ riêng, nên định nghĩa quan hệ rõ ràng, chẳng hạn URI mô tả quan hệ thay vì dùng chuỗi mơ hồ `doIt`.

Liên kết cũng có thể nằm trong JSON, tùy media type hoặc profile API đã công bố. Ví dụ, [HAL](https://stateless.group/hal_specification.html) dùng `_links` để biểu diễn quan hệ và `_embedded` cho tài nguyên liên quan. Một định dạng hypermedia thường có quy tắc chính thức về cách hiểu links; **tự thêm khóa `links` vào JSON thông thường chưa tự tạo khả năng tương tác chung giữa mọi client** nếu không tài liệu hóa ý nghĩa các quan hệ.

### 4.2. Hành động là lời mời thực hiện thao tác theo hợp đồng

Chỉ một URL đến tài nguyên chưa đủ diễn đạt việc phải gửi POST, PATCH hay DELETE, kiểu payload nào và những trường nào bắt buộc. Một số định dạng hypermedia có mô tả hành động (*actions/forms*) gồm tên, phương thức, đích gửi, media type và các trường nhập liệu.

Để minh họa, dưới đây là **schema JSON do ví dụ tự định nghĩa**, không phải cú pháp mặc định của HAL, Siren hoặc một chuẩn JSON chung. API sản xuất cần công bố hợp đồng chi tiết hoặc chọn media type hỗ trợ cấu trúc tương tự:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=0, must-revalidate
ETag: "order-o_204-v4"

{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "currency": "VND",
  "_links": {
    "self": {"href": "/v1/orders/o_204"},
    "items": {"href": "/v1/orders/o_204/items"},
    "payment": {"href": "/v1/orders/o_204/payment-summary"}
  },
  "_actions": [
    {
      "name": "request-cancellation",
      "href": "/v1/orders/o_204/cancellation-requests",
      "method": "POST",
      "contentType": "application/json",
      "fields": [
        {"name": "reason", "type": "string", "required": true}
      ]
    }
  ]
}
```

Client có thể dùng `_links.items.href` để xem các mục của đơn, hoặc khi người dùng chọn hủy, dùng mô tả `_actions` để gửi yêu cầu. Định dạng và ngữ nghĩa của `request-cancellation`, `reason` cùng các lỗi từ chối phải được mô tả trong hợp đồng. Server không nên gửi hành động không có ý nghĩa đối với trạng thái hiện tại; nhưng **ẩn hành động không đủ để phân quyền**. Mọi POST thực tế vẫn phải xác thực, kiểm tra quyền, tính hợp lệ và xử lý trùng.

### 4.3. Thay đổi trạng thái làm thay đổi tập điều khiển

Với đơn `CONFIRMED`, server cung cấp `request-cancellation`. Khi đơn chuyển `SHIPPED` theo chính sách không cho phép hủy, phản hồi GET kế tiếp có thể chỉ còn `_links.self`, `_links.items`, `_links.delivery` và không còn `_actions` cho hủy. Một hợp đồng tốt diễn giải được rằng tập điều khiển phụ thuộc **trạng thái và quyền của người gọi**.

Giả sử client đã nhận action hủy nhưng đơn bị chuyển sang `SHIPPED` trước khi POST được gửi. Server phải kiểm tra lại khi xử lý, có thể trả `409 Conflict` hoặc lỗi nghiệp vụ phù hợp. Hypermedia giúp hướng dẫn lựa chọn ở thời điểm đọc; nó không bảo đảm điều kiện không đổi cho tới lúc thực thi.

## 5. Một luồng tương tác đầy đủ: xem đơn và yêu cầu hủy

Xét tiến trình sau với hợp đồng minh họa ở mục 4:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client chăm sóc khách hàng
    participant O as Orders API
    U->>C: Mở đơn o_204
    C->>O: GET /v1/orders/o_204
    O-->>C: 200 + order + _links + _actions
    C-->>U: Hiển thị đơn và thao tác được phép
    U->>C: Chọn yêu cầu hủy
    C->>O: POST href của request-cancellation
    O-->>C: 202 Accepted + Location của yêu cầu
    C->>O: GET Location
    O-->>C: 200 + trạng thái yêu cầu hủy
    C-->>U: Thông báo kết quả xử lý
```

Yêu cầu tạo hủy có thể trông như sau:

```http
POST /v1/orders/o_204/cancellation-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: cancel-o_204-req_42

{"reason":"CUSTOMER_REQUEST"}
```

Nếu xử lý bất đồng bộ, server có thể trả:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/o_204/cancellation-requests/cr_42

{
  "requestId": "cr_42",
  "status": "PENDING",
  "_links": {
    "self": {"href": "/v1/orders/o_204/cancellation-requests/cr_42"},
    "order": {"href": "/v1/orders/o_204"}
  }
}
```

`202 Accepted` **không có nghĩa đơn đã bị hủy**. Client theo đường dẫn trong `Location` hoặc `_links.self` để kiểm tra trạng thái yêu cầu, rồi đọc lại đơn qua quan hệ `order` khi cần. `Idempotency-Key` ở đây là ví dụ hợp đồng ứng dụng để chống tạo trùng khi retry thao tác POST; HTTP không tự định nghĩa mọi API POST đều hỗ trợ header này. Server cần mô tả phạm vi, thời gian sống của khóa và cách xử lý khi cùng khóa nhưng payload khác nhau.

So với thiết kế chỉ trả `{ "status": "CONFIRMED" }`, phiên bản có hypermedia cho client biết **những đích có liên quan và bước tương tác tiếp theo** trong ngữ cảnh. Nó giảm nhu cầu hard-code đường dẫn và một phần logic điều hướng, nhưng client vẫn phải hiểu ý nghĩa thao tác hủy, yêu cầu người dùng xác nhận và xử lý lỗi.

## 6. Hypermedia liên quan thế nào đến mức phụ thuộc giữa các hệ thống?

Một API có thể để client tự ghép `/v1/orders/${id}/cancel` và gắn nút hủy cho mọi đơn; khi server thay đổi URL hoặc điều kiện được phép hủy, cần sửa mã client. Khi server công bố link và action với quan hệ được định nghĩa, client biết **đích cần gọi từ phản hồi** và chỉ hiển thị những thao tác được công bố trong phạm vi hợp đồng.

Tuy vậy, hypermedia **không xóa mọi phụ thuộc**. Client vẫn cần hiểu media type, quan hệ liên kết, kiểu dữ liệu trường, phương thức, chính sách bảo mật và ngữ nghĩa trạng thái. Nếu server đổi nghĩa `request-cancellation` thành “hủy ngay lập tức” mà không thay hợp đồng, nó vẫn phá vỡ tương thích dù giữ nguyên link. Một client phổ thông không thể tự suy ra toàn bộ quy tắc nghiệp vụ từ các từ khóa tùy ý trong JSON.

Đánh đổi thường gặp:

| Thiết kế | Điểm mạnh | Giới hạn |
|---|---|---|
| Client ghép URL theo tài liệu tĩnh | Dễ triển khai, phù hợp tập endpoint nhỏ và ổn định | Phụ thuộc vào cấu trúc URI; thường lặp logic điều hướng ở client. |
| Server trả link quan hệ (`self`, `next`, `items`) | Giảm hard-code đường đi; hỗ trợ phân trang, tài nguyên liên quan | Client phải hiểu quan hệ và media type, vẫn cần hợp đồng schema. |
| Server trả cả link và mô tả action/form | Có thể thể hiện thao tác được phép tại thời điểm đọc; hỗ trợ quy trình linh hoạt | Phức tạp hơn khi thiết kế, tài liệu hóa, kiểm thử và sinh client. |
| API HTTP tổ chức theo hành động như RPC | Thường trực quan với lệnh nghiệp vụ cụ thể | Nếu muốn các lợi ích của uniform interface, cần cân nhắc lại ngữ nghĩa tài nguyên và giao thức. |

REST là một kiểu kiến trúc, không phải thang chấm duy nhất cho mọi nhu cầu tích hợp. Trong hệ thống có quy trình ngắn, client chuyên dụng và hợp đồng ổn định, API HTTP dùng tài nguyên/method rõ ràng nhưng ít hypermedia có thể là lựa chọn thực dụng. Cần gọi đúng đặc tính và giới hạn của thiết kế, thay vì mặc định mọi HTTP JSON API đều thực hiện HATEOAS.

## 7. Media type, link relation và cách client diễn giải điều khiển

Hypermedia cần **từ vựng chung**. Chuỗi URL không tự nói nó là link sang chi tiết, trang kế tiếp, trạng thái xử lý hay hành động tạo hủy. Ít nhất, hợp đồng phải nêu quan hệ, kiểu dữ liệu, cách xử lý, quyền truy cập và hành vi khi trường vắng mặt.

### 7.1. Những cách thể hiện thường gặp

| Cách thể hiện | Ví dụ đặc trưng | Lưu ý |
|---|---|---|
| HTTP `Link` header | `Link: </v1/orders?cursor=c_2>; rel="next"` | Theo chuẩn Web Linking RFC 8288; client cần hiểu quan hệ `next`. |
| HAL | `application/hal+json`, trường `_links`/`_embedded` | Hữu ích cho tài nguyên và liên kết; HAL cơ bản không tự mô tả đầy đủ form POST/PATCH. |
| Siren | `application/vnd.siren+json`, `links`, `actions` | Có thể mô tả action với phương thức, đích, trường và kiểu nội dung. |
| JSON:API | `application/vnd.api+json`, `links`, `relationships`, `data` | Có quy ước tài nguyên và quan hệ; tuân theo hợp đồng của JSON:API, không trộn tùy ý với định dạng khác. |
| Profile riêng trên JSON | `_links`, `_actions` của bài học | Phải tài liệu hóa để client khác có thể hiểu; tên khóa tự chế chưa phải chuẩn liên thông. |

Không nên ghép ngẫu nhiên các trường từ HAL, Siren và JSON:API rồi tuyên bố tuân thủ cả ba. Mỗi media type mang theo quy tắc về cấu trúc và ngữ nghĩa. Nếu chọn một chuẩn, kiểm thử response theo chính chuẩn đó; nếu chọn profile riêng, công bố mô tả đủ chính xác để các team triển khai độc lập.

### 7.2. Quan hệ liên kết ổn định hơn tên đường dẫn

Một client cần tìm trang tiếp theo có thể tìm quan hệ `next`, sau đó sử dụng URI được cung cấp. Nó không cần biết đó là `?cursor=abc`, `/pages/2` hay một URL tới gateway khác. Điều quan trọng là ý nghĩa `next` giữ ổn định và target được truy cập theo chính sách bảo mật.

Với quan hệ nghiệp vụ riêng, có thể dùng URI quan hệ, ví dụ `https://api.example.test/rels/cancellation-request` trong tài liệu hợp đồng. URL định nghĩa quan hệ không nhất thiết là endpoint thực thi; client cần phân biệt **relation identifier** với **target href**. Quan hệ nên có ý nghĩa lâu dài, được mô tả rõ input/output và không đổi nghĩa âm thầm.

### 7.3. URI templates và base URL

Server có thể trả liên kết thực như `/v1/orders/o_204/items` hoặc URI template như `/v1/orders{?status,cursor}` tùy định dạng đã thống nhất. Client chỉ được mở rộng template theo quy tắc của định dạng/hợp đồng, không tự nối chuỗi tùy tiện gây sai encoding. Nếu server chuyển sang URL tuyệt đối hoặc sang một host khác, client cần có chính sách cho các host được phép trước khi đính kèm credential hay thực hiện action.

## 8. Tính tự mô tả phải đi cùng ngữ nghĩa HTTP

Hypermedia hoạt động dựa trên giao thức. Phương thức và status phải thể hiện đúng điều xảy ra; một action có tên rõ ràng không thể sửa sai việc sử dụng HTTP phương thức không phù hợp.

### 8.1. Phương thức có ý nghĩa khác nhau

| Phương thức | Ý nghĩa điển hình trong HTTP | Liên hệ với hypermedia |
|---|---|---|
| GET | Lấy biểu diễn, safe và idempotent | Link đọc tài nguyên, danh sách, trạng thái tác vụ. |
| HEAD | Metadata tương tự GET nhưng không có response body | Kiểm tra validator, kích thước, kiểu biểu diễn khi được hỗ trợ. |
| POST | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa của chính tài nguyên | Form/action tạo yêu cầu hoặc thực thi tác vụ nghiệp vụ; cần hợp đồng về lặp. |
| PUT | Tạo/thay thế trạng thái tài nguyên đích theo ngữ nghĩa PUT; idempotent | Action cập nhật toàn bộ biểu diễn khi được API hỗ trợ. |
| PATCH | Yêu cầu sửa đổi một phần theo patch document đã định nghĩa | Action cập nhật một phần; không được HTTP bảo đảm idempotent mặc định. |
| DELETE | Yêu cầu xóa liên kết tài nguyên đích với chức năng hiện tại; idempotent | Action xóa khi điều kiện và quyền nghiệp vụ cho phép. |

Không dùng `GET /orders/o_204/cancel` để thực hiện hủy chỉ vì URL dễ tạo thành một link. GET là safe, có thể được prefetch, cache kiểm tra, crawler hoặc công cụ giám sát gọi. Nếu hành động thay đổi trạng thái, cần dùng phương thức/đích thích hợp và quy tắc nghiệp vụ tương ứng.

### 8.2. Status và header là một phần của hợp đồng

Một API nên quy định mã trạng thái và hành vi lỗi theo ngữ cảnh:

- `200 OK` khi trả biểu diễn thành công; `201 Created` khi tạo tài nguyên và có thể cung cấp `Location`.
- `202 Accepted` khi yêu cầu đã được nhận nhưng chưa hoàn tất, kèm cách theo dõi trạng thái.
- `304 Not Modified` khi một yêu cầu có điều kiện phù hợp và biểu diễn chưa đổi; không mang representation body.
- `400 Bad Request` với đầu vào sai; `401 Unauthorized` khi thiếu/không hợp lệ xác thực; `403 Forbidden` khi không được phép.
- `404 Not Found` khi không tìm thấy hoặc API chọn che giấu sự tồn tại; `409 Conflict` khi trạng thái hiện tại không cho phép một thao tác.
- `429 Too Many Requests` khi bị giới hạn; `503 Service Unavailable` khi dịch vụ chưa sẵn sàng, có thể cùng `Retry-After` nếu thích hợp.

Với lỗi có body, có thể dùng `application/problem+json` theo RFC 9457:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-not-cancellable",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order o_204 is already shipped"
}
```

Thông báo và kiểu lỗi phải ổn định, không chứa thông tin nhạy cảm không cần thiết. Nếu client nhận `409`, nó có thể GET lại tài nguyên để cập nhật tập action thay vì cứ gửi lại lệnh hủy. Việc retry `POST` sau timeout cần quy tắc idempotency riêng; **không có action URL nào tự bảo đảm “chỉ xử lý một lần”**.

## 9. Cache, bảo mật và tính nhất quán của liên kết

### 9.1. Điều khiển hypermedia có thể thay đổi theo thời điểm

Nếu biểu diễn đơn hàng được cache trong vài phút nhưng trong thời gian đó trạng thái chuyển sang `SHIPPED`, client vẫn có thể nhìn thấy action hủy trong response cũ. Vì vậy, API cần chọn chính sách cache theo mức độ nhạy và tốc độ thay đổi của dữ liệu: `Cache-Control: private, max-age=0, must-revalidate` là một ví dụ khi muốn cache riêng phải kiểm tra lại; `no-store` thích hợp khi không muốn lưu phản hồi nhạy cảm.

`ETag` và conditional GET (`If-None-Match`) hỗ trợ kiểm tra lại biểu diễn; `Vary` giúp phân biệt các biến thể dựa trên header khi phù hợp. Dù có kiểm soát cache, client phải chấp nhận **thay đổi giữa lúc đọc và lúc ghi**. Server kiểm tra lại điều kiện tại thời điểm hành động, có thể từ chối với status được hợp đồng định nghĩa.

### 9.2. Link có thể tiết lộ thông tin và dẫn tới đích không mong muốn

Các đường dẫn `payment`, `refund` hoặc `review` có thể cho biết tài nguyên tồn tại hoặc quy trình hỗ trợ nào đang được mở. Server chỉ nên công bố liên kết/metadata theo quyền truy cập và mục đích sử dụng. Tuy nhiên, **không thấy link không phải bằng chứng người dùng không có quyền; thấy link cũng không cấp quyền**. Mọi endpoint đích phải xác thực và phân quyền độc lập.

Client tích hợp không nên thực thi mù quáng mọi action server gửi. Đặc biệt với link tới hostname khác, cần xác thực đích, chỉ gửi token đến các origin cho phép, tránh dùng link tùy ý để truy xuất địa chỉ nội bộ hoặc chuyển tiếp credential. Chỉ thực hiện hành động thay đổi nghiệp vụ sau khi có ý định hợp lệ của người dùng hoặc hệ thống được ủy quyền.

### 9.3. Hypermedia không thay thế hợp đồng độ tin cậy

Khi mạng timeout, client có thể không biết POST đã tạo một yêu cầu hủy hay chưa. Bước theo dõi thông qua `Location`/`self` giúp kiểm tra trạng thái, nhưng phải kèm định danh ổn định và cơ chế xử lý trùng. Một hệ thống tích hợp tốt còn có timeout, backoff/jitter, rate limiting, log/tracing có correlation ID và quy tắc lỗi có thể retry.

Nếu read model được đồng bộ từ các miền khác, phản hồi cần công bố độ mới thích hợp khi nghiệp vụ phụ thuộc vào nó. Link `payment-summary` không bảo đảm bản tổng hợp luôn đồng bộ tức thời với Payments; API phải định nghĩa khi nào cần hỏi nguồn thanh toán có thẩm quyền.

## 10. Phiên bản và khả năng tương thích khi API tiến hóa

Hypermedia giúp tách client khỏi **hình thức URL cụ thể**, nhưng vẫn để lại các hợp đồng cần giữ ổn định:

1. **Ngữ nghĩa quan hệ:** `next` vẫn là trang tiếp; `request-cancellation` vẫn biểu thị yêu cầu hủy theo chính sách đã công bố.
2. **Media type và cấu trúc điều khiển:** không tự đổi `_actions` từ mảng thành object nếu client đang phụ thuộc vào schema cũ.
3. **Phương thức và payload:** POST tạo yêu cầu hủy không thể âm thầm trở thành DELETE tài nguyên đơn hàng mà không quản lý tương thích.
4. **Trạng thái và lỗi:** chuẩn hóa hành vi khi action không còn hợp lệ; công bố thêm trường và giá trị enum theo chính sách tương thích.
5. **Quyền truy cập:** nếu link chuyển sang dịch vụ khác, cơ chế ủy quyền và chính sách chia sẻ token phải được thiết kế an toàn.

Một API có thể dùng `/v1` trong URI, media type theo phiên bản hoặc chiến lược quản lý hợp đồng khác. Không nên đổi URI chỉ để đổi một trường nhỏ nếu có cách tiến hóa tương thích; ngược lại, giữ URI nhưng đổi ý nghĩa quan hệ là thay đổi có thể phá vỡ client.

Khi bổ sung tính năng, server có thể thêm link/action mới mà client cũ bỏ qua nếu hợp đồng cho phép mở rộng. **Khả năng bỏ qua trường không nhận biết** cần được nêu rõ; client không nên giả định mọi action mới đều tự động an toàn để gọi. Cần có thử nghiệm hợp đồng giữa producer–consumer, đặc biệt đối với các trạng thái không có action, lỗi xung đột, phân trang và thay đổi quyền truy cập.

## 11. Cách chọn mức sử dụng hypermedia cho API tích hợp

Nhóm thiết kế có thể đưa ra lựa chọn theo nhu cầu thật thay vì chỉ theo nhãn “RESTful”.

| Tình huống | Cách tiếp cận hợp lý | Lý do |
|---|---|---|
| Danh sách lớn có phân trang cursor | Trả `next`/`prev` dưới dạng link | Tránh client tự tạo cursor và phụ thuộc vào quy tắc phân trang nội bộ. |
| Quy trình đơn hàng nhiều trạng thái | Cân nhắc actions theo trạng thái/quyền | Client biết bước được công bố mà không sao chép quá nhiều logic điều hướng. |
| Ứng dụng nội bộ ít endpoint, phiên bản triển khai cùng nhau | Endpoint HTTP và schema cố định có thể đủ | Chi phí vận hành hypermedia có thể cao hơn lợi ích nếu quy trình rất ổn định. |
| API công khai cho nhiều client độc lập | Cân nhắc media type và quan hệ link chuẩn hóa | Giảm lệ thuộc vào URL, tạo hợp đồng giao tiếp mở rộng được. |
| Thao tác cần giao dịch mạnh giữa nhiều miền | Command có ngữ nghĩa rõ và cơ chế trạng thái, idempotency, đối soát | Hypermedia chỉ hướng dẫn tương tác; nó không giải quyết toàn bộ tính nhất quán phân tán. |
| Giao thức sự kiện hoặc streaming | Hợp đồng event/stream riêng, có thể kết hợp link đến API đọc | Event và hypermedia HTTP giải quyết các kiểu tương tác khác nhau. |

Với các tương tác đơn giản, việc thêm `self` và `next` cũng mang lại giá trị. Khi cần hướng dẫn quy trình phức tạp, hành động có cấu trúc sẽ hữu ích hơn, nhưng đòi hỏi quy chuẩn media type và tooling tương ứng. Nếu client vẫn phải mã hóa toàn bộ quy tắc theo status vì action không đủ thông tin, cần đánh giá xem mức đầu tư vào hypermedia có đem lại lợi ích mong muốn hay chưa.

### Checklist khi review hợp đồng

- **Tài nguyên:** Các URI có ý nghĩa ổn định và không lộ cấu trúc database nội bộ như một phần bắt buộc của hợp đồng không?
- **Biểu diễn:** JSON/schema, đơn vị đo, kiểu dữ liệu, trường bắt buộc và content negotiation có rõ ràng không?
- **Thông điệp:** Method, status, media type, cache, ETag, mã lỗi và `Location` có được dùng đúng ngữ nghĩa HTTP không?
- **Điều hướng:** Quan hệ `self`, `next`, liên kết tài nguyên liên quan và các action có được định nghĩa rõ không?
- **Quyền:** Link/action có theo ngữ cảnh quyền nhưng endpoint đích vẫn kiểm tra độc lập không?
- **Thay đổi:** Client xử lý link vắng mặt, action lỗi thời, phiên bản mới và schema được mở rộng như thế nào?
- **Vận hành:** Timeout, retry, idempotency, độ mới dữ liệu và quan sát hệ thống có được quy định phù hợp không?

## 12. Bài tập tình huống: API quản lý yêu cầu hoàn tiền

Một nhóm tích hợp thiết kế ba endpoint:

```text
GET  /v1/refunds/r_501
GET  /v1/refunds/r_501/approve
GET  /v1/refunds?page=3
```

Phản hồi đọc yêu cầu hoàn tiền dự kiến là:

```json
{
  "id": "r_501",
  "status": "PENDING_REVIEW",
  "amount": 150000,
  "currency": "VND"
}
```

**Yêu cầu:** Người duyệt được phép phê duyệt khi trạng thái là `PENDING_REVIEW`; người xem thường chỉ được đọc. Danh sách sử dụng cursor do server cấp, và quy trình phê duyệt có thể thay đổi trong tương lai.

**Câu hỏi:**

1. Endpoint `GET /v1/refunds/r_501/approve` có vấn đề gì? Đề xuất hợp đồng thay thế.
2. Response cần bổ sung điều khiển hypermedia nào để người duyệt và người xem được hướng dẫn đúng?
3. Với danh sách dùng cursor, thiết kế `next` như thế nào để client không tự đoán trang kế tiếp?
4. Nếu người duyệt đã thấy nút “Phê duyệt” nhưng một người khác phê duyệt trước, server xử lý ra sao?
5. Phản hồi có `application/json` và các trường `_links`, `_actions` tự định nghĩa đã tự động tuân thủ HAL hay Siren chưa?

**Gợi ý trả lời:**

- **(1)** Phê duyệt làm thay đổi nghiệp vụ nên không dùng GET. Có thể mô hình hóa `POST /v1/refunds/r_501/approval-requests` hoặc action POST khác được công bố; hợp đồng xác định quyền, kết quả và khả năng idempotency. Chính sách nghiệp vụ mới quyết định lệnh phê duyệt có cần thao tác bổ sung hoặc xác nhận hai cấp.
- **(2)** Với người xem, trả `self` và các link đọc được phép; với người duyệt trong trạng thái hợp lệ, thêm action `request-approval` có `href`, method POST và yêu cầu payload. Server vẫn kiểm tra quyền và trạng thái khi POST.
- **(3)** Trả quan hệ `next` với URL do server cung cấp, ví dụ `/v1/refunds?cursor=c_abc`; client theo link được cung cấp thay vì tự tính `page=4`.
- **(4)** Trả lỗi xung đột hoặc kết quả nghiệp vụ phù hợp (`409 Conflict` là một lựa chọn), có thể cho client GET lại để đọc trạng thái mới; nếu dùng điều kiện phiên bản, định nghĩa validator/precondition thích hợp.
- **(5)** Chưa. Trường tự đặt cần schema và ngữ nghĩa được tài liệu hóa; muốn dùng HAL hoặc Siren phải tuân thủ đúng media type và quy tắc của định dạng đó.

Bài tập mở rộng: thử viết một JSON response khác cho `status = APPROVED`, bỏ action phê duyệt, thêm liên kết đến biên nhận và chỉ ra trường nào phải được bảo vệ theo quyền người dùng. Sau đó viết bảng kiểm thử cho client khi link biến mất, khi phiên bản biểu diễn thay đổi và khi endpoint POST bị gọi lặp.

## 13. Ghi nhớ

**Uniform interface** giúp các thành phần giao tiếp qua những quy ước chung về định danh tài nguyên, thao tác bằng biểu diễn, thông điệp tự mô tả và hypermedia. **Tài nguyên** là khái niệm có thể định danh; **biểu diễn** là nội dung/metadata được trao đổi; **hypermedia** là các liên kết và điều khiển cho phép client khám phá đường tương tác hợp lệ từ trạng thái hiện tại.

Hypermedia có thể giảm phụ thuộc vào cấu trúc URL và quy trình điều hướng cố định, nhưng không thay thế ngữ nghĩa nghiệp vụ, xác thực, phân quyền, kiểm tra tính hợp lệ, cache, retry hoặc kiểm soát phiên bản. Khi thiết kế API phục vụ tích hợp, cần chọn mức sử dụng hypermedia phù hợp, công bố media type/quan hệ/hành động đủ rõ và kiểm thử cả thay đổi trạng thái lẫn tình huống thất bại.

**Tài liệu tham khảo:** Roy T. Fielding, [*Architectural Styles and the Design of Network-based Software Architectures*, Chương 5](https://www.ics.uci.edu/~fielding/pubs/dissertation/rest_arch_style.htm) (các ràng buộc REST); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (method, status, representation); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (liên kết/quan hệ); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [IANA Link Relation Types](https://www.iana.org/assignments/link-relations/link-relations.xhtml).
