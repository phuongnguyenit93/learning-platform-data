# Các thành phần của một request và một response

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Để thiết kế và sử dụng hợp đồng này đúng cách, trước tiên cần đọc được một HTTP request và HTTP response: bên gọi đang yêu cầu thao tác gì, gửi dữ liệu nào, bên nhận trả kết quả ra sao, và khi có sự cố thì thông tin nào thực sự đến được bên gọi. Đây cũng là nền tảng để bàn tiếp về lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng trong tích hợp.

Giả sử **hệ thống bán hàng** cần tạo đơn xuất kho trong **hệ thống kho**. Bên bán hàng đóng vai trò *client* gửi request; API kho là *server* nhận, xử lý và gửi response. Mọi ví dụ bên dưới đều sử dụng tình huống này.

## 1. Request và response là hai nửa của một cuộc trao đổi

Một HTTP request mô tả **hành động mà client muốn server thực hiện**. Một HTTP response mô tả **kết quả xử lý yêu cầu ở tầng HTTP**, có thể kèm dữ liệu hoặc thông tin lỗi. HTTP hoạt động theo mô hình request–response; một lần gọi có thể đi qua nhiều thành phần trung gian trước khi có response cuối cùng.

```text
Hệ thống bán hàng (client)                   API hệ thống kho (server)
         |                                             |
         |  Request: POST /v1/orders + JSON           |
         | ------------------------------------------> |
         |                                             | Xác thực, kiểm tra,
         |                                             | xử lý và lưu đơn
         |  Response: 201 Created + JSON              |
         | <------------------------------------------ |
         |                                             |
```

**Phân biệt hai cấp độ kết quả:** HTTP cho biết yêu cầu được tiếp nhận và xử lý như thế nào; nghiệp vụ cho biết đơn hàng đang ở trạng thái nào. Chẳng hạn, `201 Created` có thể nghĩa là bản ghi đơn đã được tạo, trong khi trường `status: "received"` cho biết kho **chưa chắc đã hoàn tất xuất hàng**. Hai thông tin này không thay thế cho nhau.

## 2. Các thành phần của một HTTP request

Ở dạng HTTP/1.1 để dễ đọc, một request thường được trình bày như sau:

```http
POST /v1/orders?source=pos HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-POS-2026-00128
X-Request-Id: req-7f2a

{
  "externalOrderId": "POS-2026-00128",
  "items": [
    { "sku": "SKU-101", "quantity": 2 },
    { "sku": "SKU-205", "quantity": 1 }
  ]
}
```

Đây là biểu diễn minh họa: thư viện HTTP sẽ tự bổ sung một số thông tin đóng khung thông điệp, chẳng hạn `Content-Length` khi cần. Các tên miền, mã đơn và token trong ví dụ đều là dữ liệu giả định.

| Thành phần | Xuất hiện ở đâu | Vai trò trong hợp đồng API |
| --- | --- | --- |
| **Method** | `POST` ở đầu request | Cho biết ý định thao tác với tài nguyên. |
| **Request target** | `/v1/orders?source=pos` | Chỉ tài nguyên cần thao tác và tham số truy vấn. |
| **HTTP version** | `HTTP/1.1` | Xác định cách biểu diễn thông điệp ở ví dụ này. |
| **Headers** | Các dòng `Tên: giá trị` | Truyền thông tin điều khiển, định dạng, xác thực và theo dõi. |
| **Dòng trống** | Giữa headers và body | Đánh dấu kết thúc phần headers trong cách biểu diễn HTTP/1.1. |
| **Body** | Khối JSON cuối request | Chứa dữ liệu nghiệp vụ được gửi để server xử lý, nếu thao tác cần. |

### 2.1. Method: client muốn làm gì?

Method mang ý nghĩa HTTP; endpoint và tài liệu API phải nói rõ hành vi cụ thể.

| Method | Cách dùng điển hình | Tính chất cần nhớ |
| --- | --- | --- |
| `GET` | Đọc chi tiết hoặc danh sách đơn | *Safe* (không chủ đích thay đổi trạng thái nghiệp vụ) và *idempotent*. |
| `POST` | Tạo đơn hoặc khởi tạo một thao tác | Không mặc nhiên *idempotent*: gửi hai lần có thể tạo hai kết quả. |
| `PUT` | Đặt/thay thế biểu diễn tài nguyên tại URI xác định | *Idempotent* về tác động mong muốn lên tài nguyên. |
| `PATCH` | Cập nhật một phần tài nguyên | Có thể *idempotent* hoặc không, tùy phép cập nhật và hợp đồng. |
| `DELETE` | Yêu cầu xóa tài nguyên | *Idempotent* về trạng thái đích; hai lần gọi có thể trả status khác nhau. |
| `HEAD` | Lấy metadata như `GET` nhưng không nhận response body | *Safe*, *idempotent*. |
| `OPTIONS` | Hỏi các tùy chọn giao tiếp được hỗ trợ | *Safe*, *idempotent*; thường xuất hiện trong trao đổi CORS. |

*Safe* nghĩa là client không yêu cầu thay đổi trạng thái; server vẫn có thể ghi log hoặc thống kê. *Idempotent* nghĩa là **lặp lại cùng yêu cầu có tác động dự kiến giống một lần**, không có nghĩa response bắt buộc giống nhau. Ví dụ, `DELETE /v1/orders/123` có thể trả `204` ở lần đầu và `404` ở lần sau nếu đơn đã mất; trạng thái cuối vẫn là không còn đơn đó.

### 2.2. URI: yêu cầu nhắm tới tài nguyên nào?

Một URL đầy đủ có dạng:

```text
https://api.warehouse.example/v1/orders/ord_123?include=items
\____/   \___________________/\________________/ \___________/
scheme           host                path              query
```

- **Scheme** `https`: chỉ cách truy cập, với HTTP được bảo vệ bằng TLS.
- **Host** `api.warehouse.example`: máy chủ/dịch vụ đích; trong HTTP/1.1 thường xuất hiện ở header `Host`.
- **Path** `/v1/orders/ord_123`: định danh tài nguyên; `ord_123` có thể là một *path parameter*.
- **Query** `include=items`: điều chỉnh việc lấy dữ liệu, lọc, phân trang, sắp xếp... tùy hợp đồng API.

**Fragment** trong URL, chẳng hạn `#details`, thuộc xử lý phía client và **không được gửi như một phần request target HTTP**. Query string thường xuất hiện trong lịch sử, log và hệ thống trung gian, vì vậy không đặt mật khẩu, access token hoặc bí mật vào URL. Cũng không nên mặc định query dùng để mang toàn bộ dữ liệu cần tạo mới; với ví dụ tạo đơn, JSON nằm trong body rõ nghĩa hơn.

### 2.3. Headers: thông tin để hai bên hiểu và kiểm soát cuộc gọi

| Header request | Ý nghĩa | Điểm cần tránh nhầm |
| --- | --- | --- |
| `Host` | Xác định host đích trong HTTP/1.1. | Không phải mã định danh người dùng. |
| `Authorization: Bearer ...` | Mang thông tin chứng thực theo cơ chế API công bố. | Có token chưa đồng nghĩa đủ quyền. Không ghi token nguyên văn vào log. |
| `Content-Type: application/json` | Kiểu dữ liệu của **body đang gửi**. | Không nói server phải trả về JSON. |
| `Accept: application/json` | Kiểu representation mà client mong muốn **nhận về**. | Không mô tả định dạng body request. |
| `Idempotency-Key` | Khóa để server có thể nhận diện lần gửi lại cùng thao tác, nếu API hỗ trợ. | Không phải header tự động khiến mọi server chống trùng. |
| `X-Request-Id` hoặc `traceparent` | Hỗ trợ liên kết log/tracing giữa các hệ thống. | Quy ước và cơ chế lan truyền phải được hai bên thống nhất. |
| `If-Match` | Chỉ thực hiện cập nhật khi phiên bản tài nguyên khớp ETag. | Giúp tránh ghi đè thay đổi đồng thời. |

Headers có tên không phân biệt chữ hoa/chữ thường theo HTTP; ví dụ `Content-Type` và `content-type` cùng chỉ một trường. Server có thể yêu cầu headers khác tùy chính sách xác thực, giới hạn truy cập hoặc định dạng trao đổi. Header tự đặt như `X-Request-Id` hay `Idempotency-Key` cần được ghi rõ trong hợp đồng và không nên mặc định rằng mọi API đều hiểu.

### 2.4. Body: dữ liệu cần trao đổi

Với `POST /v1/orders`, body là đối tượng JSON có hai trường:

- `externalOrderId`: mã đơn từ hệ thống bán hàng để đối chiếu nghiệp vụ.
- `items`: mảng dòng hàng gồm `sku` (mã hàng) và `quantity` (số lượng).

Body của HTTP là một dãy byte; JSON chỉ là một cách mã hóa phổ biến. API cũng có thể nhận biểu diễn khác như form, multipart hoặc dữ liệu nhị phân. Hợp đồng cần định nghĩa **kiểu dữ liệu, trường bắt buộc, ràng buộc, đơn vị và cách xử lý trường không nhận diện**. Ví dụ, `quantity` phải là số nguyên dương; tên `externalOrderId` không tự nói rõ mã có duy nhất theo cửa hàng hay theo toàn hệ thống, nên tài liệu phải quy định.

`GET` thường mang bộ lọc ở URI và không dùng request body; body của `GET` không có ý nghĩa chung được đảm bảo trong HTTP và có thể bị bên trung gian từ chối. Đừng dựa vào nó để triển khai API tích hợp phổ thông.

## 3. Các thành phần của một HTTP response

Sau khi kiểm tra và tạo đơn thành công, API kho có thể trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json; charset=utf-8
Location: /v1/orders/ord_8472
Cache-Control: no-store
X-Request-Id: req-7f2a

{
  "id": "ord_8472",
  "externalOrderId": "POS-2026-00128",
  "status": "received",
  "items": [
    { "sku": "SKU-101", "quantity": 2 },
    { "sku": "SKU-205", "quantity": 1 }
  ]
}
```

| Thành phần | Trong ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| **HTTP version** | `HTTP/1.1` | Thông điệp được trình bày theo phiên bản giao thức nào? |
| **Status code** | `201` | Yêu cầu đã được xử lý ở mức HTTP như thế nào? |
| **Reason phrase** | `Created` | Mô tả dễ đọc của status trong HTTP/1.1; chương trình nên dựa vào mã số. |
| **Response headers** | `Content-Type`, `Location`... | Dữ liệu trả về có kiểu gì, tài nguyên mới ở đâu, lưu cache ra sao? |
| **Response body** | JSON chứa `id`, `status`... | Client nhận được dữ liệu gì để tiếp tục luồng nghiệp vụ? |

Header `Location` trỏ đến tài nguyên vừa tạo; `id` là mã nội bộ của kho, còn `externalOrderId` là mã phía bán hàng. Trường `status: "received"` là **trạng thái nghiệp vụ** do API định nghĩa, không phải HTTP status code. Đối với `201`, server có thể trả `Location` là URI tuyệt đối hoặc tương đối hợp lệ.

### 3.1. Status code: kết quả của lần gọi ở tầng HTTP

| Nhóm/mã thường gặp | Diễn giải trong tích hợp |
| --- | --- |
| `2xx` | Yêu cầu đã được xử lý thành công theo ngữ nghĩa của từng mã. |
| `200 OK` | Thành công, thường trả tài nguyên hoặc kết quả. |
| `201 Created` | Đã tạo một hoặc nhiều tài nguyên. |
| `202 Accepted` | Đã nhận để xử lý, **chưa cam kết hoàn tất nghiệp vụ**; cần cơ chế xem tiến độ/webhook nếu có. |
| `204 No Content` | Thành công và **không có response body**. |
| `3xx` | Chuyển hướng hoặc liên quan đến lựa chọn representation/cache. |
| `400 Bad Request` | Request không hợp lệ ở mức cú pháp hoặc điều kiện đầu vào theo hợp đồng. |
| `401 Unauthorized` | Thiếu hoặc không hợp lệ thông tin xác thực theo cơ chế áp dụng. |
| `403 Forbidden` | Đã hiểu yêu cầu nhưng từ chối cấp quyền. |
| `404 Not Found` | Không tìm thấy tài nguyên, hoặc server không muốn tiết lộ nó. |
| `409 Conflict` | Yêu cầu xung đột với trạng thái hiện tại, ví dụ trùng mã đơn theo quy tắc. |
| `412 Precondition Failed` | Điều kiện như `If-Match` không còn đúng. |
| `422 Unprocessable Content` | Cú pháp được hiểu nhưng nội dung không thể xử lý theo quy tắc; cách phân biệt với `400` do hợp đồng quy định. |
| `429 Too Many Requests` | Vượt giới hạn tốc độ; có thể kèm `Retry-After`. |
| `500 Internal Server Error` | Server gặp lỗi không mong đợi. |
| `502 Bad Gateway` / `503 Service Unavailable` / `504 Gateway Timeout` | Thành phần trung gian gặp vấn đề với upstream, dịch vụ tạm không sẵn sàng, hoặc gateway hết thời gian chờ. |

**Không đánh đồng `2xx` với thành công nghiệp vụ cuối cùng.** Ví dụ `202 Accepted` chỉ báo đã tiếp nhận tác vụ. Ngược lại, một response lỗi HTTP cũng là **response hợp lệ của giao thức**; nó khác với mất kết nối khiến client không nhận được response nào.

### 3.2. Response headers và body

Các response headers thường hữu ích:

| Header | Công dụng |
| --- | --- |
| `Content-Type` | Giúp client giải mã body; JSON thường là `application/json`, lỗi theo Problem Details có thể là `application/problem+json`. |
| `Location` | URI được tạo hoặc URI chuyển hướng tùy status code. |
| `ETag` | Mã định danh phiên bản representation, hỗ trợ kiểm tra cập nhật và cache có điều kiện. |
| `Cache-Control` | Khai báo chính sách cache, ví dụ `no-store` với dữ liệu không nên lưu ở cache. |
| `Retry-After` | Gợi ý thời gian chờ trước khi gọi lại trong một số response như `429` hoặc `503`. |
| `X-Request-Id` | Giúp đối chiếu request với log server khi xử lý sự cố, nếu hai bên sử dụng cùng quy ước. |

Response body có thể là một tài nguyên, danh sách tài nguyên, kết quả thao tác hoặc biểu diễn lỗi. **Body có thể không tồn tại**: một response `204` không được kèm nội dung, còn response của `HEAD` không mang body. Client nên xử lý mã trạng thái và `Content-Type` trước khi cố đọc body thành JSON, tránh lỗi khi response hợp lệ nhưng trống hoặc mang định dạng khác.

### 3.3. Body lỗi nên có cấu trúc ổn định

Chỉ trả `500` không đủ để client biết nên sửa dữ liệu hay thử lại. Một cách mô tả lỗi có cấu trúc là **Problem Details for HTTP APIs (RFC 9457)**:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7f2a

{
  "type": "https://api.warehouse.example/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "detail": "externalOrderId already belongs to another order",
  "instance": "/v1/orders",
  "requestId": "req-7f2a"
}
```

Trong đó `type` định danh loại lỗi, `title` mô tả ngắn, `status` lặp lại HTTP status để hỗ trợ xử lý, `detail` giải thích tình huống cụ thể, `instance` tham chiếu lần xảy ra lỗi và `requestId` là trường mở rộng theo thỏa thuận. **Problem Details là một lựa chọn thiết kế, không mặc nhiên là định dạng mọi API sử dụng**. Dù chọn cấu trúc nào, nên giữ schema lỗi nhất quán, không đưa stack trace, token hoặc dữ liệu cá nhân nhạy cảm vào phản hồi.

## 4. Một request đi qua những đâu trước khi có response?

Trong thực tế, server ứng dụng thường không phải điểm mạng đầu tiên mà client gặp. Một đường đi khả dĩ:

```text
Client bán hàng
   |
   | 1. Chuẩn bị URI, method, headers, body
   v
Mạng / kết nối bảo mật (DNS nếu cần, TCP + TLS hoặc QUIC + TLS)
   |
   v
Gateway / proxy / bộ cân bằng tải (nếu có)
   |
   | 2. Định tuyến, giới hạn tốc độ, chính sách truy cập
   v
Ứng dụng API kho
   | 3. Đọc và giải mã request
   | 4. Xác thực, phân quyền, kiểm tra dữ liệu
   | 5. Thực thi nghiệp vụ và truy cập cơ sở dữ liệu
   | 6. Tạo HTTP status, headers, body
   v
Gateway / mạng ---------------> Client nhận và phân tích response
```

Với HTTP/1.1 và HTTP/2, HTTP thường chạy trên TCP; HTTPS dùng TLS. HTTP/3 sử dụng QUIC và cũng được bảo vệ bằng TLS. DNS hoặc bắt tay kết nối có thể được bỏ qua ở lần gọi cụ thể do cache/kết nối tái sử dụng. HTTP/2 và HTTP/3 có thể truyền nhiều request đồng thời trên cùng một kết nối; sơ đồ trên mô tả **luồng logic của một lần gọi**.

Ở mỗi chặng, sự cố có cách biểu hiện khác nhau:

| Vị trí sự cố | Client có thể quan sát | Điều có thể kết luận |
| --- | --- | --- |
| Không phân giải được tên miền, không kết nối được hoặc lỗi TLS trước khi gửi request | Lỗi DNS, kết nối, chứng chỉ; không có HTTP response | Chưa có bằng chứng rằng request đã đến ứng dụng. |
| Gateway từ chối do xác thực, quota hoặc giới hạn tốc độ | Nhận `401`, `403` hoặc `429` cùng headers/body nếu gateway cung cấp | Đã nhận một HTTP response; ứng dụng phía sau có thể chưa chạy. |
| Ứng dụng nhận JSON sai hoặc vi phạm quy tắc | Thường nhận `400`/`422` kèm chi tiết lỗi | Request đã đến một thành phần có khả năng kiểm tra đầu vào. |
| Gateway không lấy được phản hồi phù hợp từ upstream | Có thể nhận `502` hoặc `504` | Không thể tự suy ra upstream đã xử lý nghiệp vụ hay chưa. |
| Client hết thời gian chờ sau khi gửi request | Ngoại lệ timeout, có thể không có HTTP status | **Trạng thái xử lý ở server là chưa biết**; response có thể đã bị mất. |

Ví dụ khó nhất là **response bị mất sau khi server đã tạo đơn**:

1. Client gửi `POST /v1/orders` với mã đơn và `Idempotency-Key`.
2. Kho lưu đơn thành công rồi gửi `201 Created`, nhưng kết nối hỏng trước khi client nhận được.
3. Client báo timeout. Nếu gửi lại `POST` một cách mù quáng, một API không chống trùng có thể tạo đơn thứ hai.
4. Nếu API **có hỗ trợ khóa idempotency**, client gửi lại **cùng khóa và cùng payload**, và server xử lý theo chính sách chống lặp đã công bố (chẳng hạn trả kết quả của lần đầu). Client cũng có thể tra cứu bằng `externalOrderId` nếu API thiết kế cơ chế đối chiếu đó.

Do vậy, **timeout là kết quả quan sát từ phía client, không phải bằng chứng server đã hủy thao tác**. Việc có thể retry hay không phụ thuộc method, tính chất thao tác, khóa idempotency và hợp đồng với server. Cần xác định cả thời gian chờ kết nối, thời gian đọc response và giới hạn thời gian tổng thể để tránh các request bị treo vô hạn.

## 5. Cách phối hợp các thành phần để thiết kế API đáng tin cậy

Một API tốt tạo quan hệ rõ ràng giữa **yêu cầu**, **kết quả HTTP** và **trạng thái nghiệp vụ**.

| Nhu cầu thiết kế | Thành phần liên quan | Cách áp dụng |
| --- | --- | --- |
| Xác định tài nguyên và hành động | Method, path, query | Dùng `GET /v1/orders/{id}` để đọc đơn; `POST /v1/orders` để tạo đơn; tài liệu hóa ý nghĩa tham số. |
| Tránh hiểu nhầm dữ liệu | `Content-Type`, `Accept`, schema body | Quy định JSON fields, kiểu, trường bắt buộc, đơn vị, cách biểu diễn ngày giờ và mã lỗi validation. |
| Bảo vệ truy cập | HTTPS, `Authorization`, kiểm tra quyền | Xác thực và phân quyền ở server; chỉ trả dữ liệu thuộc phạm vi được phép. |
| Chịu lỗi mạng | Timeout, status, `Retry-After`, `Idempotency-Key` | Retry có giới hạn, giãn cách phù hợp; bảo vệ thao tác có tác dụng phụ trước khi cho phép gửi lại. |
| Tránh ghi đè khi hai hệ thống cùng sửa | `ETag` và request header `If-Match` | Chỉ cập nhật khi phiên bản đang có khớp; xử lý `412` bằng cách tải lại và giải quyết xung đột. |
| Chẩn đoán lỗi | Mã HTTP, body lỗi, request ID | Trả mã phù hợp, cấu trúc lỗi nhất quán, đối chiếu log bằng mã request; không làm lộ bí mật. |
| Giữ hiệu năng | Query phân trang, cache headers, nén | Giới hạn kích thước trang, tránh body quá lớn, chọn cache theo tính chất dữ liệu. |
| Duy trì tương thích | URI `/v1`, schema request/response, OpenAPI | Mô tả hợp đồng rõ ràng; đánh giá tác động trước khi đổi tên/xóa field, đổi kiểu hay thay ý nghĩa status. |

Ví dụ kiểm soát cập nhật đồng thời: client đọc đơn và nhận `ETag: "v3"`; khi sửa, nó gửi `If-Match: "v3"`. Nếu tài nguyên đã chuyển thành `"v4"`, server có thể trả `412 Precondition Failed` để client không âm thầm ghi đè dữ liệu mới. Cần phân biệt **version của API** trong `/v1` với **version của một tài nguyên** biểu thị qua ETag: hai khái niệm giải quyết hai vấn đề khác nhau.

Khi thay đổi API, việc bổ sung trường response có thể tương thích với client vốn bỏ qua trường lạ, nhưng không nên mặc định tất cả client đều như vậy. Các thay đổi như đổi tên field, đổi kiểu `quantity`, khiến trường tùy chọn thành bắt buộc hoặc thay ý nghĩa status có thể phá vỡ bên tích hợp. Hợp đồng nên chỉ rõ kỳ vọng client khi gặp trường chưa biết và quy trình phát hành phiên bản.

## 6. Thực hành đọc thông điệp

Xem request:

```http
GET /v1/orders/ord_8472?include=items HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Accept: application/json
```

Và response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v3"

{
  "id": "ord_8472",
  "status": "picking",
  "items": [
    { "sku": "SKU-101", "quantity": 2 },
    { "sku": "SKU-205", "quantity": 1 }
  ]
}
```

Thử tự trả lời trước khi xem phần giải thích:

1. **Method, path và query là gì?** — Method là `GET`; path là `/v1/orders/ord_8472`; query là `include=items`. `ord_8472` định danh đơn cụ thể.
2. **Request có gửi JSON không?** — Không. `Accept: application/json` nói client mong **nhận** JSON; request không có body trong ví dụ này.
3. **`200` và `"picking"` có cùng nghĩa không?** — Không. `200` là status HTTP của lần đọc thành công; `"picking"` là trạng thái xử lý đơn do kho định nghĩa.
4. **Dùng gì để cập nhật mà không ghi đè phiên bản mới?** — Nếu server hỗ trợ, gửi `If-Match: "v3"` trong request cập nhật và xử lý tình huống nhận `412`.
5. **Nếu client gọi `POST` tạo đơn rồi timeout, có kết luận đơn chưa tạo không?** — Không. Phải kiểm tra trạng thái hoặc retry theo cơ chế idempotency đã được API cam kết.

## Ghi nhớ

**Request = method + đích tài nguyên + headers + body (nếu có). Response = status code + headers + body (nếu có).** Cả hai cùng tạo thành hợp đồng giao tiếp, nhưng mạng có thể đứt ở bất kỳ điểm nào. Khi thiết kế tích hợp, hãy xác định rõ dữ liệu gửi/nhận, ý nghĩa từng status, cách nhận diện một lần gọi, và hành vi khi không nhận được response. Chính các chi tiết đó quyết định hệ thống có thể phối hợp an toàn và tin cậy hay không.
