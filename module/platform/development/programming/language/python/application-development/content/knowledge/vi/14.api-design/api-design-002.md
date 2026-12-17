# Chuẩn hóa request, response và cấu trúc lỗi

> **Trọng tâm bài học:** Thiết kế hợp đồng request, response và lỗi mà client có thể kiểm chứng, từ JSON đầu vào đến status, header và dữ liệu đầu ra. **Nguyên tắc cốt lõi:** Kiểm tra chặt tại biên, ánh xạ dữ liệu công khai có chủ đích và giữ mã lỗi ổn định thay vì để chi tiết của framework hoặc cơ sở dữ liệu trở thành hợp đồng.

## Mục tiêu học tập

- Thiết kế schema tạo đơn có kiểu, giới hạn, trường tùy chọn và quy tắc từ chối trường lạ rõ ràng.
- Phân biệt lỗi cú pháp, lỗi dữ liệu, lỗi quyền và xung đột trạng thái để chọn HTTP status phù hợp.
- Xây dựng DTO đầu vào và response thành công không làm lộ thuộc tính nội bộ.
- Chuẩn hóa Problem Details với mã lỗi, vị trí trường sai và request ID nhất quán.
- Kiểm chứng hợp đồng bằng ca thành công, ca biên và kiểm thử bảo toàn header giao thức.

Một API dễ tích hợp cần trả lời được ba câu hỏi: client được phép gửi gì, khi thành công nhận gì và khi thất bại phải xử lý thế nào. Nếu mỗi endpoint tự quyết định cách đặt tên, biểu diễn thời gian và trả lỗi, client phải viết nhiều nhánh xử lý dù các thao tác gần như giống nhau.

Trong phát triển ứng dụng Python, hợp đồng API là ranh giới giữa dữ liệu bên ngoài và logic ứng dụng. Nó áp dụng cho dịch vụ web chạy qua WSGI hoặc ASGI, cho ứng dụng dòng lệnh gọi dịch vụ đó và cho tác vụ nền nhận dữ liệu từ hàng đợi. Framework có thể hỗ trợ kiểm tra kiểu và sinh tài liệu, nhưng nhóm phát triển vẫn phải quyết định ý nghĩa của từng trường và từng lỗi.

Bài này xây dựng một bộ quy ước và lớp chuyển đổi dữ liệu cho API đơn hàng. Trọng tâm là hợp đồng HTTP/JSON, không phải triển khai toàn bộ hệ thống bán hàng, xác thực hay thanh toán.

## 1. Xem hợp đồng API là một phần của sản phẩm

Hợp đồng gồm nhiều hơn một mẫu JSON:

| Thành phần | Quyết định cần công bố |
| --- | --- |
| Method và đường dẫn | Thao tác nào được thực hiện trên tài nguyên nào |
| Path parameter | Cú pháp mã định danh, phạm vi được phép truy cập |
| Query parameter | Bộ lọc, sắp xếp, phân trang, giá trị mặc định |
| Header | Định dạng nội dung, xác thực, theo dõi request |
| Request body | Trường bắt buộc, trường tùy chọn, kiểu, giới hạn và quan hệ giữa các trường |
| Response | Status, header, schema thành công và schema lỗi |
| Hành vi | Tính lặp an toàn, thời điểm hoàn tất, điều kiện xung đột |

Một thay đổi vẫn có thể phá vỡ client dù JSON còn đọc được. Ví dụ, đổi `total_amount` từ số nguyên sang chuỗi, chuyển thời gian từ UTC sang giờ địa phương hoặc đổi `invalid_quantity` thành một đoạn thông báo tiếng Việt đều làm thay đổi hợp đồng máy đọc.

Nên tách ba mô hình:

```text
HTTP / JSON
    ↓ giải mã và kiểm tra hợp đồng
DTO đầu vào
    ↓ xác thực quyền và xử lý nghiệp vụ
Mô hình miền / cơ sở dữ liệu
    ↓ ánh xạ có chủ đích
DTO đầu ra
    ↓ tuần tự hóa
HTTP / JSON
```

DTO là đối tượng truyền dữ liệu ở biên ứng dụng. Không trả trực tiếp đối tượng ORM, `__dict__` hay toàn bộ bản ghi cơ sở dữ liệu. Các đối tượng đó có thể chứa giá vốn, mã nội bộ, trường quản trị, thuộc tính không tuần tự hóa được hoặc quan hệ gây truy vấn ngoài dự kiến.

## 2. Chốt quy ước chung trước khi viết endpoint

Dưới đây là **quy ước của API minh họa**, không phải mọi API HTTP đều bắt buộc dùng như vậy.

| Nội dung | Quy ước |
| --- | --- |
| Tên trường JSON | `snake_case` |
| Tên tập hợp | Danh từ số nhiều, ví dụ `items` |
| ID công khai | Chuỗi không mang ý nghĩa nghiệp vụ mà client phải giải mã |
| Thời gian | Chuỗi ngày giờ có múi giờ, phản hồi dùng UTC và hậu tố `Z` |
| Tiền | Số nguyên theo đơn vị tiền nhỏ nhất đã công bố, kèm `currency` |
| Thành công với một tài nguyên | Đối tượng tài nguyên trực tiếp |
| Thành công với danh sách | Đối tượng có `data`, `meta`, `links` |
| Thất bại | Problem Details, `Content-Type: application/problem+json` |
| Mã lỗi | Chuỗi ổn định, không phụ thuộc ngôn ngữ giao diện |
| Theo dõi request | Header `X-Request-ID` và trường `request_id` trong lỗi |

Không cần bọc mọi phản hồi bằng `{"success": true, "code": 200, "data": ...}`. HTTP đã có status, còn một lớp bọc như vậy dễ dẫn đến trường hợp HTTP trả `200` nhưng body lại nói thất bại. Nếu hệ thống chọn lớp bọc thành công, phải mô tả rõ và không dùng nó để che status lỗi.

Các ngoại lệ cần được công bố riêng: tải tệp, xuất CSV, luồng sự kiện và phản hồi không có body không nên bị ép vào một khuôn JSON.

### 2.1. Kiểu JSON không thay thế ý nghĩa nghiệp vụ

- Số điện thoại và mã bưu chính thường là chuỗi, không phải số để tính toán.
- Một số nguyên có thể quá lớn để client dùng JavaScript biểu diễn chính xác. ID số dài nên được công bố là chuỗi nếu cần bảo toàn toàn bộ chữ số.
- Giá trị tiền không nên đi qua `float`. Với VND trong ví dụ này, `250000` nghĩa là 250.000 đồng; với tiền có đơn vị nhỏ hơn, phải công bố rõ cách quy đổi.
- Ngày chỉ lịch như `2026-05-20` khác một thời điểm như `2026-05-20T08:30:00Z`. Không tự gắn múi giờ cho dữ liệu vốn chưa có múi giờ.
- Mảng rỗng là `[]`; không đổi thành `null` tùy số lượng phần tử.
- `null`, chuỗi rỗng, số `0` và trường bị thiếu có thể mang bốn ý nghĩa khác nhau.

Nếu cần chuẩn hóa Unicode, khoảng trắng hoặc chữ hoa/chữ thường, phải quy định theo từng trường. Tự động viết hoa toàn bộ chuỗi có thể hợp lý cho mã SKU nhưng sai với tên người hoặc nội dung ghi chú. Ví dụ dưới đây yêu cầu SKU đã đúng định dạng và giữ nguyên nội dung ghi chú.

## 3. Chuẩn hóa request

### 3.1. Phân biệt nguồn tham số

Ví dụ:

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json, application/problem+json

{
  "items": [
    {"sku": "BOOK-PY", "quantity": 2}
  ],
  "note": "Giao giờ hành chính"
}
```

- Path xác định tài nguyên hoặc thao tác, không chứa bí mật.
- Query dùng cho cách chọn và trình bày dữ liệu, không nên chứa token truy cập.
- Header mang metadata như định dạng và xác thực.
- Body mang dữ liệu cần tạo hoặc thay đổi.

Danh tính khách hàng phải lấy từ ngữ cảnh đã xác thực. Không tin `customer_id` do client gửi để quyết định chủ sở hữu đơn hàng nếu nghiệp vụ không cho phép hành vi đó.

Không trộn cùng một tham số ở nhiều nơi rồi tự chọn nơi thắng. Nếu `limit` chỉ được công bố trong query, body không nên âm thầm ghi đè nó. Với query lặp như `?limit=10&limit=100`, hoặc định nghĩa đó là một danh sách, hoặc từ chối; tránh để proxy và ứng dụng diễn giải khác nhau.

### 3.2. Công bố schema và giới hạn cụ thể

Request tạo đơn trong bài này có hợp đồng:

| Trường | Bắt buộc | Kiểu và quy tắc |
| --- | --- | --- |
| `items` | Có | Mảng có từ 1 đến 20 phần tử |
| `items[].sku` | Có | Chuỗi 1–40 ký tự, bắt đầu bằng `A`–`Z` hoặc chữ số, phần còn lại chỉ gồm `A`–`Z`, chữ số, `-`, `_` |
| `items[].quantity` | Có | Số nguyên JSON từ 1 đến 100; không nhận chuỗi, boolean hoặc số thập phân |
| `note` | Không | Chuỗi tối đa 500 ký tự hoặc `null`; bỏ qua trường tương đương `null` khi tạo mới |

Quy ước bổ sung:

- Body phải là đối tượng JSON, mã hóa UTF-8 không có BOM.
- Giới hạn body sau khi giải mã lớp truyền tải là 32 KiB trong ví dụ.
- Không chấp nhận trường ngoài schema, kể cả `price`, `status`, `customer_id`.
- Một SKU chỉ xuất hiện một lần; client phải cộng số lượng trước khi gửi.
- Giá bán và tổng tiền do máy chủ xác định; client không được tự quyết định.
- Giới hạn chuỗi trong ví dụ đếm theo số phần tử Unicode của chuỗi Python, không phải số byte hay số ký tự hiển thị có thể kết hợp từ nhiều mã Unicode.

Giới hạn phải xuất hiện ở tài liệu, bộ kiểm tra đầu vào và cấu hình phù hợp ở máy chủ/proxy. Chỉ kiểm tra `len(raw)` sau khi đã đọc vô hạn dữ liệu vào RAM thì không bảo vệ được bộ nhớ. Adapter HTTP phải đọc có giới hạn, kể cả khi không có `Content-Length`; nếu hỗ trợ nội dung nén, cần giới hạn cả kích thước sau giải nén.

### 3.3. Phân lớp kiểm tra

| Lớp | Câu hỏi | Ví dụ thất bại |
| --- | --- | --- |
| Giao thức và tài nguyên | Có thể tiếp nhận request không? | Body quá lớn, media type không hỗ trợ |
| Cú pháp | Có giải mã được JSON không? | Thiếu dấu ngoặc, UTF-8 không hợp lệ |
| Cấu trúc | Dữ liệu có đúng schema không? | Thiếu `items`, `quantity` là chuỗi |
| Ngữ nghĩa đầu vào | Giá trị có hợp lệ trong hợp đồng không? | Hai phần tử trùng SKU |
| Quyền truy cập | Chủ thể có quyền thực hiện không? | Không được đọc đơn của người khác |
| Nghiệp vụ và trạng thái | Có thể thực hiện ở trạng thái hiện tại không? | Hết hàng trong lúc tạo đơn |

Thứ tự xác thực và kiểm tra body còn tùy cổng vào, chính sách bảo mật và chi phí xử lý. Không hứa rằng mọi request sai đều luôn nhận cùng một lỗi đầu tiên. Điều cần nhất quán là schema lỗi và quy tắc ưu tiên đã chọn, đồng thời không tiết lộ tài nguyên cho người không được phép biết.

Kiểm tra trước khi ghi không thay thế ràng buộc cơ sở dữ liệu. Hai request đồng thời có thể cùng vượt qua bước kiểm tra tồn kho hoặc tính duy nhất. Việc chốt trạng thái phải nằm trong giao dịch và cơ chế đồng thời phù hợp; chỉ lỗi ràng buộc đã nhận diện đúng mới được chuyển thành lỗi nghiệp vụ công khai.

## 4. Thiết kế response thành công

### 4.1. Tài nguyên vừa được tạo

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_7f1a
X-Request-ID: 6bfbf992-f7dd-4608-b2c2-e3d84424b4da
Cache-Control: no-store

{
  "id": "ord_7f1a",
  "items": [
    {
      "sku": "BOOK-PY",
      "quantity": 2,
      "unit_price": 125000,
      "line_total": 250000
    }
  ],
  "total_amount": 250000,
  "currency": "VND",
  "note": "Giao giờ hành chính",
  "created_at": "2026-05-20T08:30:00Z"
}
```

Tổng tiền ở đây là dữ liệu minh họa do phía máy chủ tính. `Location` chỉ ra tài nguyên đã tạo. Giá đã chốt trong đơn không nên thay đổi khi danh mục sản phẩm thay giá sau đó.

Chỉ trả thành công sau khi giao dịch cần thiết đã hoàn tất. Nếu API mới tiếp nhận việc để chạy nền, dùng `202 Accepted` kèm tài nguyên theo dõi công việc, chẳng hạn `job_id` và URL kiểm tra trạng thái. Không trả `201` với đơn hàng tưởng như đã tạo trong khi thực tế mới gửi một thông điệp chưa được xử lý.

Nếu phản hồi là `204 No Content`, không gửi JSON `null`, `{}` hoặc lớp bọc rỗng. Client phải quyết định có đọc body dựa trên status và hợp đồng, không luôn gọi bộ giải mã JSON cho mọi phản hồi.

### 4.2. Danh sách và phân trang

```json
{
  "data": [
    {
      "id": "ord_7f1a",
      "total_amount": 250000,
      "currency": "VND",
      "created_at": "2026-05-20T08:30:00Z"
    }
  ],
  "meta": {
    "limit": 20,
    "next_cursor": "opaque_cursor_value"
  },
  "links": {
    "next": "/v1/orders?limit=20&cursor=opaque_cursor_value"
  }
}
```

Quy định cho endpoint danh sách có thể là `limit` mặc định 20, tối thiểu 1, tối đa 100; chỉ nhận chuỗi chữ số theo cú pháp đã định. Với giá trị vượt giới hạn, nên chọn rõ là từ chối hay thu nhỏ. Ví dụ này chọn từ chối để client biết mình đang dùng sai hợp đồng.

Các điểm cần thống nhất:

- Không có phần tử thì `data` vẫn là `[]`.
- Hết trang thì `next_cursor` và `links.next` là `null` theo schema đã công bố.
- Có thứ tự ổn định, chẳng hạn `created_at` rồi `id` để phân xử trường hợp bằng nhau.
- Cursor phải gắn đúng bộ lọc, thứ tự và phạm vi người dùng. Chuỗi Base64 không tự tạo tính bí mật hoặc chống sửa đổi; dùng chữ ký, trạng thái phía máy chủ hoặc cơ chế bảo vệ phù hợp.
- Không mặc định tính `total` cho mọi truy vấn nếu chi phí đếm lớn. Thêm trường đó khi sản phẩm thực sự cần và định nghĩa nó đếm trên phạm vi nào.
- Các giá trị sắp xếp phải ánh xạ vào danh sách cho phép, không ghép nguyên chuỗi từ query vào SQL.

`Cache-Control: no-store` trong ví dụ đơn hàng nhằm tránh lưu phản hồi riêng tư. API công khai có thể cần chính sách cache khác; không sao chép một cấu hình cho mọi endpoint.

## 5. Dùng HTTP status có ý nghĩa

| Status | Tình huống trong hợp đồng minh họa |
| --- | --- |
| `200 OK` | Đọc thành công hoặc cập nhật có trả representation |
| `201 Created` | Tài nguyên đã được tạo, có thể kèm `Location` |
| `202 Accepted` | Đã nhận công việc nhưng xử lý chưa hoàn tất |
| `204 No Content` | Thành công và không có body |
| `400 Bad Request` | JSON/UTF-8 không hợp lệ, khóa JSON bị lặp hoặc lỗi cú pháp tham số |
| `401 Unauthorized` | Chưa có thông tin xác thực hợp lệ; giữ header `WWW-Authenticate` phù hợp |
| `403 Forbidden` | Đã xác định chủ thể nhưng không cho phép thao tác |
| `404 Not Found` | Không tìm thấy tài nguyên trong phạm vi được công bố |
| `405 Method Not Allowed` | Đường dẫn tồn tại nhưng method không hỗ trợ; giữ header `Allow` |
| `409 Conflict` | Xung đột với trạng thái hiện tại, ví dụ không còn đủ tồn kho |
| `413 Content Too Large` | Body vượt giới hạn |
| `415 Unsupported Media Type` | Không hỗ trợ định dạng request |
| `422 Unprocessable Content` | JSON hợp lệ nhưng không thỏa schema hoặc quy tắc đầu vào |
| `429 Too Many Requests` | Vượt giới hạn tần suất; có thể kèm `Retry-After` |
| `500 Internal Server Error` | Lỗi bất ngờ của ứng dụng |
| `503 Service Unavailable` | Dịch vụ tạm không sẵn sàng; có thể kèm `Retry-After` nếu biết khoảng chờ |

Phân biệt `400` cho cú pháp và `422` cho dữ liệu không hợp lệ là lựa chọn của hợp đồng này. Một hệ thống khác có thể dùng `400` cho cả hai, nhưng không nên thay đổi tùy endpoint hoặc tùy framework.

Không chuyển mọi ngoại lệ thành `400`: lỗi truy vấn, lập trình hoặc cấu hình không phải lỗi client. Cũng không chuyển mọi lỗi cơ sở dữ liệu thành `409`; mất kết nối cơ sở dữ liệu không đồng nghĩa dữ liệu người dùng xung đột.

Nếu chính sách bảo mật dùng `404` để không tiết lộ sự tồn tại của tài nguyên không được phép truy cập, áp dụng chính sách đó nhất quán. Đừng trả lỗi chứa thông tin xác nhận sự tồn tại trong body.

## 6. Chuẩn hóa lỗi bằng Problem Details

Problem Details là một cách biểu diễn lỗi HTTP có các trường chuẩn như `type`, `title`, `status`, `detail`, `instance`. API có thể thêm trường mở rộng, miễn là mô tả rõ và giữ ý nghĩa các trường chuẩn. Không cần đưa toàn bộ lỗi Python lên giao diện.

Ví dụ lỗi kiểm tra đầu vào:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: 6bfbf992-f7dd-4608-b2c2-e3d84424b4da
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/validation_failed",
  "title": "Dữ liệu đầu vào không hợp lệ",
  "status": 422,
  "detail": "Kiểm tra các trường được liệt kê trong errors.",
  "instance": "urn:uuid:6bfbf992-f7dd-4608-b2c2-e3d84424b4da",
  "code": "validation_failed",
  "request_id": "6bfbf992-f7dd-4608-b2c2-e3d84424b4da",
  "errors": [
    {
      "location": "body",
      "pointer": "/items/0/quantity",
      "code": "invalid_quantity",
      "message": "Số lượng phải là số nguyên từ 1 đến 100."
    }
  ]
}
```

Các URI dùng miền `example.com` trong bài là minh họa. Ở sản phẩm thật, `type` nên định danh ổn định từng loại vấn đề và nên có tài liệu giải thích cách xử lý. `instance` định danh lần lỗi cụ thể; URI `urn:uuid:...` không hứa có một trang công khai để truy cập.

### 6.1. Vai trò của từng trường

| Trường | Vai trò |
| --- | --- |
| `type` | Định danh loại vấn đề |
| `title` | Mô tả ngắn loại vấn đề, có thể được bản địa hóa |
| `status` | Bản sao status HTTP trong representation; phải khớp status thật |
| `detail` | Thông tin an toàn cho lần lỗi hiện tại, giúp client hiểu và sửa |
| `instance` | Định danh lần xảy ra vấn đề |
| `code` | Mã ngắn để client phân nhánh, là mở rộng của API này |
| `request_id` | Liên kết phản hồi với log nội bộ |
| `errors` | Danh sách vấn đề cụ thể ở tham số hoặc trường dữ liệu, là mở rộng |

`errors`, `code`, `location`, `pointer` và `message` không tự nhiên trở thành trường chuẩn của Problem Details. Chúng là cấu trúc nhóm phát triển chọn và phải duy trì.

Client nên phân nhánh bằng status và `code` hoặc `type`, không so sánh `title`, `detail`, `message`. Ví dụ, bản dịch mới có thể sửa cách diễn đạt nhưng không được vô tình biến `invalid_quantity` thành một loại lỗi khác.

### 6.2. Xác định vị trí lỗi

Với JSON body, ví dụ dùng JSON Pointer:

- `""` chỉ toàn bộ tài liệu.
- `/items/0/quantity` chỉ trường `quantity` của phần tử đầu tiên.
- Khi tên khóa có `~`, biểu diễn nó bằng `~0`; với `/`, dùng `~1`.

Với query, path hoặc header, không giả vờ chúng là trường trong JSON body. Có thể quy định một cấu trúc cùng họ:

```json
{
  "location": "query",
  "parameter": "limit",
  "code": "out_of_range",
  "message": "limit phải nằm trong khoảng 1 đến 100."
}
```

Trong hợp đồng này, lỗi trường có `location: body` sử dụng `pointer`; lỗi tham số ngoài body sử dụng `parameter`. Không gửi cả hai với ý nghĩa mơ hồ. Thứ tự lỗi nên ổn định để giao diện và kiểm thử không phụ thuộc vào cấu trúc nội bộ của thư viện.

### 6.3. Giữ thông tin chẩn đoán ở đúng nơi

Phản hồi công khai không nên chứa stack trace, câu SQL, đường dẫn máy chủ, token, mật khẩu, chuỗi kết nối, toàn bộ request body hoặc thông báo nguyên bản của ngoại lệ không kiểm soát được.

Log nội bộ có thể ghi chi tiết hơn nhưng vẫn cần chính sách che dữ liệu nhạy cảm. Ghi `request_id`, route mẫu, status, mã lỗi, thời lượng và sự kiện nghiệp vụ cần thiết; không mặc định ghi cả body. Chẳng hạn `/v1/orders/{order_id}` thường phù hợp hơn việc đưa mọi URL đầy đủ thành nhãn metric có số lượng giá trị không giới hạn.

Ví dụ này để máy chủ sinh request ID. Nếu hạ tầng có ID từ proxy tin cậy, có thể truyền tiếp sau khi kiểm tra định dạng và ranh giới tin cậy. Không phản chiếu nguyên header tùy ý vào log hoặc response, và không dùng request ID làm bằng chứng xác thực.

## 7. Xây lớp hợp đồng bằng Python, độc lập framework

Đoạn mã sau tập trung vào giải mã, kiểm tra và tạo DTO. Nó dùng thư viện chuẩn, cú pháp Python 3.10 trở lên và có thể đặt trong `contract.py`. Đây chưa phải máy chủ HTTP; adapter WSGI/ASGI chịu trách nhiệm đọc body có giới hạn và ghi status/header/body ra kết nối.

### 7.1. Kiểu dữ liệu và lỗi công khai

```python
from dataclasses import dataclass
import json
import re

MAX_BODY_BYTES = 32 * 1024
MAX_ISSUES = 20
SKU_PATTERN = re.compile(r"[A-Z0-9][A-Z0-9_-]{0,39}")


@dataclass(frozen=True)
class OrderItemInput:
    sku: str
    quantity: int


@dataclass(frozen=True)
class OrderCreateInput:
    items: tuple[OrderItemInput, ...]
    note: str | None


class ApiError(Exception):
    def __init__(self, status, code, title, detail, errors=()):
        super().__init__(code)
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail
        self.errors = list(errors)


def validation_error(errors):
    return ApiError(
        422,
        "validation_failed",
        "Dữ liệu đầu vào không hợp lệ",
        "Kiểm tra các trường được liệt kê trong errors.",
        errors,
    )
```

DTO đầu vào không có `price` hay `customer_id`. Việc tạo một đối tượng miền từ DTO vẫn cần dịch vụ nghiệp vụ, chủ thể đã xác thực và giao dịch. Dùng kiểu bất biến giúp tránh một tầng sau âm thầm sửa dữ liệu đã được kiểm tra.

### 7.2. Giải mã JSON có chính sách rõ ràng

```python
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def reject_constant(value):
    # Bộ giải mã json của Python có thể nhận NaN/Infinity nếu không chặn.
    raise ValueError("non-standard JSON constant")


def decode_json(raw: bytes, content_type: str):
    if len(raw) > MAX_BODY_BYTES:
        raise ApiError(
            413,
            "payload_too_large",
            "Nội dung gửi lên quá lớn",
            "Body không được vượt quá 32 KiB.",
        )

    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type != "application/json":
        raise ApiError(
            415,
            "unsupported_media_type",
            "Định dạng không được hỗ trợ",
            "Endpoint này yêu cầu application/json và dữ liệu UTF-8.",
        )

    try:
        text = raw.decode("utf-8")
        return json.loads(
            text,
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise ApiError(
            400,
            "invalid_json",
            "JSON không hợp lệ",
            "Gửi một tài liệu JSON UTF-8 hợp lệ, không có khóa trùng lặp.",
        ) from exc
```

Mã này tách media type khỏi tham số của header; dữ liệu vẫn luôn được giải mã UTF-8 theo hợp đồng. Adapter phải quyết định riêng cách xử lý `Content-Encoding`, header lặp và các định dạng JSON có hậu tố `+json`; không mặc định coi mọi loại đó là được hỗ trợ.

Chặn khóa lặp tránh việc hai thành phần chọn hai giá trị khác nhau trong `{"quantity": 1, "quantity": 100}`. Lỗi trả ra không kèm phần body gây lỗi. Giới hạn kích thước và giới hạn ở máy chủ vẫn cần thiết; đây không phải bộ phân tích JSON chống mọi hình thức tiêu thụ tài nguyên.

### 7.3. Kiểm tra đầu vào mà không ép kiểu ngầm

```python
def pointer_token(value: str) -> str:
    return value.replace("~", "~0").replace("/", "~1")


def parse_order_create(payload) -> OrderCreateInput:
    errors = []

    def add(pointer, code, message):
        if len(errors) < MAX_ISSUES:
            errors.append({
                "location": "body",
                "pointer": pointer,
                "code": code,
                "message": message,
            })

    def check_unknown(obj, allowed, base):
        for key in sorted(set(obj) - allowed):
            add(
                base + "/" + pointer_token(key),
                "unknown_field",
                "Trường này không được phép gửi.",
            )

    if not isinstance(payload, dict):
        add("", "expected_object", "Body phải là một đối tượng JSON.")
        raise validation_error(errors)

    check_unknown(payload, {"items", "note"}, "")
    parsed_items = []
    seen_skus = set()

    if "items" not in payload:
        add("/items", "required", "Thiếu danh sách sản phẩm.")
    else:
        items = payload["items"]
        if not isinstance(items, list) or not 1 <= len(items) <= 20:
            add(
                "/items",
                "invalid_items",
                "items phải là mảng có từ 1 đến 20 phần tử.",
            )
        else:
            for index, item in enumerate(items):
                base = f"/items/{index}"
                if not isinstance(item, dict):
                    add(base, "expected_object", "Phần tử phải là đối tượng.")
                    continue

                check_unknown(item, {"sku", "quantity"}, base)
                sku = item.get("sku")
                quantity = item.get("quantity")

                valid_sku = (
                    isinstance(sku, str)
                    and SKU_PATTERN.fullmatch(sku) is not None
                )
                if not valid_sku:
                    add(
                        base + "/sku",
                        "invalid_sku",
                        "SKU thiếu hoặc không đúng định dạng đã công bố.",
                    )
                elif sku in seen_skus:
                    add(
                        base + "/sku",
                        "duplicate_sku",
                        "Mỗi SKU chỉ được xuất hiện một lần.",
                    )
                else:
                    seen_skus.add(sku)

                # bool là lớp con của int trong Python: phải kiểm tra kiểu chặt.
                valid_quantity = (
                    type(quantity) is int and 1 <= quantity <= 100
                )
                if not valid_quantity:
                    add(
                        base + "/quantity",
                        "invalid_quantity",
                        "Số lượng phải là số nguyên từ 1 đến 100.",
                    )

                if valid_sku and valid_quantity:
                    parsed_items.append(OrderItemInput(sku, quantity))

    note = payload.get("note")
    if note is not None and (
        not isinstance(note, str) or len(note) > 500
    ):
        add(
            "/note",
            "invalid_note",
            "Ghi chú phải là chuỗi tối đa 500 ký tự hoặc null.",
        )

    if errors:
        raise validation_error(errors)

    return OrderCreateInput(tuple(parsed_items), note)
```

Điểm quan trọng là `"2"`, `2.0` và `true` đều không phải số nguyên hợp lệ theo hợp đồng đã chọn. Không để sự thuận tiện của phép ép kiểu làm client hiểu nhầm rằng mọi biểu diễn đều được hỗ trợ.

Mã chỉ tạo DTO khi toàn bộ dữ liệu hợp lệ. Dù một phần tử trùng SKU tạm được đưa vào danh sách trung gian, sự tồn tại của lỗi luôn ngăn hàm trả DTO. Không xử lý một phần đơn hàng rồi mới thông báo rằng phần còn lại sai.

Danh sách lỗi bị giới hạn ở 20 mục, không hứa liệt kê mọi lỗi trong một request. Đây là giới hạn cần được công bố để client không suy luận rằng các trường chưa được liệt kê chắc chắn hợp lệ.

### 7.4. Tạo Problem Details tập trung

Phần tiếp theo có thể đặt cùng tệp `contract.py`:

```python
@dataclass(frozen=True)
class JsonResponse:
    status: int
    headers: dict[str, str]
    body: bytes


def json_response(status, payload, request_id, *, problem=False,
                  extra_headers=None):
    headers = {
        "Content-Type": (
            "application/problem+json" if problem
            else "application/json"
        ),
        "X-Request-ID": request_id,
        "Cache-Control": "no-store",
    }
    if extra_headers:
        headers.update(extra_headers)

    body = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return JsonResponse(status, headers, body)


def problem_response(error: ApiError, request_id: str) -> JsonResponse:
    payload = {
        "type": f"https://api.example.com/problems/{error.code}",
        "title": error.title,
        "status": error.status,
        "detail": error.detail,
        "instance": f"urn:uuid:{request_id}",
        "code": error.code,
        "request_id": request_id,
    }
    if error.errors:
        payload["errors"] = error.errors

    return json_response(
        error.status, payload, request_id, problem=True
    )
```

`extra_headers` chỉ nhận dữ liệu do ứng dụng tin cậy tạo, không phải một dictionary lấy nguyên từ client. Các mã trong `ApiError` cũng là hằng số do ứng dụng kiểm soát, không ghép từ đầu vào. Hàm trên dành cho phản hồi JSON có body, không được dùng để tạo body cho `204`.

Bộ chuyển đổi lỗi của framework phải bổ sung các header giao thức khi cần, chẳng hạn `WWW-Authenticate`, `Allow`, `Retry-After`. Không đánh mất chúng chỉ vì đang thay body mặc định bằng Problem Details.

Với phản hồi thành công, hãy tạo dictionary đầu ra rõ ràng và chuyển thời gian, tiền về kiểu JSON đã công bố trước khi gọi `json_response`. Không dùng `default=str` để làm mọi thứ tuần tự hóa được: cách đó có thể âm thầm đổi kiểu dữ liệu khi một đối tượng không mong muốn đi vào response.

Ví dụ chuyển một thời điểm sang chuỗi UTC:

```python
from datetime import datetime, timezone


def utc_timestamp(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must have a timezone")
    return (
        value.astimezone(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
```

Độ chính xác giây là lựa chọn của ví dụ. Nếu ứng dụng cần microsecond, phải duy trì lựa chọn đó trong schema và kiểm thử; không cắt dữ liệu thời gian chỉ để chuỗi ngắn hơn.

## 8. Nối lớp hợp đồng vào ứng dụng WSGI hoặc ASGI

Luồng xử lý cho endpoint tạo đơn:

```mermaid
flowchart TD
    A["Nhận request và sinh request_id"] --> B["Bảo vệ ở biên và xác thực theo chính sách"]
    B --> C["Đọc body có giới hạn"]
    C --> D["decode_json: giải mã JSON"]
    D --> E["parse_order_create: kiểm tra và tạo DTO"]
    E --> F["Dịch vụ tạo đơn và giao dịch"]
    F --> G["Ánh xạ DTO đầu ra sau khi chốt giao dịch"]
    G --> H["201 và Location"]
    B -->|"Lỗi quyền hoặc giao thức"| I["Ánh xạ lỗi tập trung và giữ header cần thiết"]
    C -->|"Body quá lớn"| I
    D -->|"JSON không hợp lệ"| I
    E -->|"Dữ liệu không hợp lệ"| I
    F -->|"Xung đột hoặc ngoại lệ"| I
    I --> J["Problem Details an toàn và request_id"]
```

Các nhánh lỗi nên hội tụ ở một lớp xử lý tập trung:

| Nguồn lỗi | Cách chuyển đổi |
| --- | --- |
| `ApiError` đã được ứng dụng kiểm soát | Giữ status, mã và mô tả công khai |
| Lỗi validation của thư viện | Chuyển vị trí và mã sang schema `errors` của API |
| Không tìm thấy tài nguyên miền | Chuyển thành `404` theo chính sách truy cập |
| Xung đột nghiệp vụ đã xác định | Chuyển thành `409` với mã cụ thể |
| Lỗi HTTP của router/framework | Giữ status và header giao thức, chuẩn hóa body khi phù hợp |
| Ngoại lệ bất ngờ | Ghi log nội bộ, trả `500` với thông báo an toàn |

Một lỗi `500` công khai có thể dùng `code: internal_error`, `title: Lỗi hệ thống` và `detail: Không thể xử lý yêu cầu. Dùng request_id khi liên hệ hỗ trợ.` Không nối `str(exc)` vào phần mô tả gửi client.

Khi dùng framework:

- Chọn một điểm ánh xạ lỗi trung tâm, tránh mỗi route có một `try/except Exception` riêng.
- Đồng bộ schema của framework với chính sách ép kiểu của API. Nếu hợp đồng không nhận chuỗi số, bộ kiểm tra tự chuyển `"2"` thành `2` là sai hợp đồng đó.
- Không trả nguyên cấu trúc lỗi validation của thư viện nếu nó chứa dữ liệu đầu vào hoặc chi tiết nội bộ. Chỉ ánh xạ những trường được phép công khai.
- Đặt phần sinh ID đủ sớm để cả lỗi parse và lỗi router cũng có ID, trong phạm vi ứng dụng xử lý được.
- Bảo toàn ngữ nghĩa `HEAD`, response không body, header và cơ chế hủy của môi trường chạy. Không bắt các tín hiệu điều khiển/hủy bằng cách bắt `BaseException`.
- Với ASGI, không chạy truy vấn đồng bộ nặng trực tiếp trên event loop. Việc chuẩn hóa JSON không giải quyết vấn đề chặn luồng xử lý.
- Nếu đã gửi header/body của luồng streaming, thường không thể đổi ngược thành một phản hồi Problem Details mới. Luồng đó cần hợp đồng lỗi và quan sát riêng.

Lỗi do reverse proxy, gateway hoặc máy chủ xảy ra trước ứng dụng có thể vẫn dùng định dạng khác. Nếu yêu cầu hợp đồng xuyên suốt, phải cấu hình các tầng đó hoặc ghi rõ phạm vi bảo đảm. Không tuyên bố mọi lỗi trên mạng đều có `request_id` do ứng dụng sinh.

Tác vụ nền nên lưu trạng thái thất bại bằng mã nghiệp vụ ổn định và ID theo dõi. Không tái sử dụng HTTP `500` như một trạng thái công việc nội bộ. Endpoint đọc trạng thái công việc ánh xạ dữ liệu đó thành response theo hợp đồng của nó.

## 9. Cẩn thận với cập nhật: thiếu trường khác `null`

Khi tạo đơn, bỏ qua `note` và gửi `"note": null` được định nghĩa là tương đương. Điều này không có nghĩa chúng tương đương trong mọi thao tác.

Giả sử một endpoint PATCH tùy chỉnh dùng `application/json` để cập nhật ghi chú:

| Body | Ý nghĩa đã chọn |
| --- | --- |
| `{}` | Không thay đổi ghi chú |
| `{"note": null}` | Xóa nội dung ghi chú, lưu trạng thái không có ghi chú |
| `{"note": ""}` | Ghi chú là chuỗi rỗng |
| `{"note": "Gọi trước"}` | Thay ghi chú bằng giá trị mới |

Một cách giữ được sự khác biệt trong Python:

```python
MISSING = object()


def updated_note(payload: dict, current_note: str | None):
    value = payload.get("note", MISSING)
    if value is MISSING:
        return current_note
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 500:
        raise validation_error([{
            "location": "body",
            "pointer": "/note",
            "code": "invalid_note",
            "message": "Ghi chú phải là chuỗi tối đa 500 ký tự hoặc null.",
        }])
    return value
```

Hàm này chỉ minh họa cách xử lý một trường; endpoint thật vẫn phải kiểm tra đối tượng gốc, trường lạ và quyền cập nhật. Không dùng mô hình tạo mới với mọi trường mặc định `None` cho PATCH rồi vô tình xóa các trường client không gửi.

Nếu dùng một định dạng chuẩn như JSON Merge Patch hoặc JSON Patch, cần dùng đúng media type và ngữ nghĩa của định dạng đó. Không gọi một cơ chế PATCH tự thiết kế là tương đương hoàn toàn với các định dạng đó.

## 10. Kiểm thử hợp đồng, không chỉ kiểm thử hàm nghiệp vụ

Một phép kiểm thử tạo đơn thành công chưa chứng minh API nhất quán. Cần kiểm tra cả response lỗi, header, thứ tự xử lý và dữ liệu không được phép xuất hiện.

### 10.1. Kiểm thử lớp kiểm tra đầu vào

Sau khi đặt các đoạn mã phần 7 vào `contract.py`, có thể tạo kiểm thử bằng thư viện chuẩn:

```python
import json
import unittest

from contract import (
    ApiError,
    decode_json,
    parse_order_create,
    problem_response,
)


class ContractTests(unittest.TestCase):
    def test_valid_request(self):
        raw = b'{"items":[{"sku":"BOOK-PY","quantity":2}]}'
        dto = parse_order_create(decode_json(raw, "application/json"))
        self.assertEqual(dto.items[0].quantity, 2)
        self.assertIsNone(dto.note)

    def test_quantity_rejects_coercion(self):
        for value in [True, "2", 2.0, None, 0, 101]:
            with self.subTest(value=value):
                with self.assertRaises(ApiError) as caught:
                    parse_order_create({
                        "items": [{"sku": "BOOK-PY", "quantity": value}]
                    })
                error = caught.exception
                self.assertEqual(error.status, 422)
                self.assertTrue(any(
                    item["pointer"] == "/items/0/quantity"
                    and item["code"] == "invalid_quantity"
                    for item in error.errors
                ))

    def test_duplicate_json_key_is_bad_request(self):
        raw = b'{"items":[],"items":[]}'
        with self.assertRaises(ApiError) as caught:
            decode_json(raw, "application/json")
        self.assertEqual(caught.exception.status, 400)

    def test_unknown_field_is_rejected(self):
        with self.assertRaises(ApiError) as caught:
            parse_order_create({
                "items": [{"sku": "BOOK-PY", "quantity": 1}],
                "price": 1,
            })
        self.assertTrue(any(
            item["pointer"] == "/price"
            and item["code"] == "unknown_field"
            for item in caught.exception.errors
        ))

    def test_problem_contract(self):
        request_id = "6bfbf992-f7dd-4608-b2c2-e3d84424b4da"
        error = ApiError(
            409,
            "insufficient_stock",
            "Không đủ tồn kho",
            "Điều chỉnh số lượng và thử lại.",
        )
        response = problem_response(error, request_id)
        body = json.loads(response.body)
        self.assertEqual(response.status, body["status"])
        self.assertEqual(
            response.headers["Content-Type"],
            "application/problem+json",
        )
        self.assertEqual(response.headers["X-Request-ID"], request_id)
        self.assertEqual(body["request_id"], request_id)
        self.assertEqual(body["code"], "insufficient_stock")


if __name__ == "__main__":
    unittest.main()
```

Kiểm thử trên chứng minh một số quy tắc ở mức hàm, chưa kiểm tra adapter HTTP hay giao dịch. Các trường hợp cần bổ sung gồm SKU trùng, ký tự đặc biệt trong pointer, ghi chú quá dài, body quá lớn, body không phải đối tượng, JSON rỗng, UTF-8 sai và hằng JSON không được hỗ trợ.

### 10.2. Kiểm thử qua biên HTTP

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Tạo hợp lệ | `201`, `Location`, schema đầu ra, chỉ tạo một đơn |
| Sai media type | `415` và body Problem Details trong phạm vi ứng dụng |
| JSON hỏng | `400`, không phản chiếu body gây lỗi |
| Sai dữ liệu | `422`, pointer và mã lỗi đúng |
| Chưa xác thực | `401`, header xác thực không bị mất |
| Method sai | `405`, header `Allow` phù hợp |
| Tài nguyên không tồn tại | `404`, không lộ dữ liệu ngoài phạm vi |
| Xung đột trạng thái | `409`, giao dịch không để lại thay đổi dở dang |
| Lỗi bất ngờ | `500`, không lộ stack trace hoặc thông tin kết nối |
| Không có nội dung | `204`, body thực sự rỗng |
| Danh sách rỗng | `data: []`, cấu trúc phân trang không đổi |

Không so sánh toàn bộ response chứa ID và thời gian ngẫu nhiên bằng một chuỗi JSON cố định. Nên kiểm tra schema, kiểu, quy tắc liên hệ giữa các trường và các trường cấm. Khi dùng snapshot, chuẩn hóa các trường động trước và vẫn kiểm tra nội dung quan trọng riêng.

## 11. Tài liệu hóa và phát triển hợp đồng an toàn

OpenAPI hoặc JSON Schema có thể mô tả phần lớn cấu trúc: trường bắt buộc, kiểu, miền giá trị, response theo status và ví dụ. Tài liệu cần phản ánh cả trường hợp lỗi, không chỉ response `200`.

Đối với ví dụ này, tài liệu nên thể hiện:

- `additionalProperties: false` cho các đối tượng request có chính sách từ chối trường lạ.
- `minItems`, `maxItems`, mẫu SKU, giới hạn số lượng và độ dài ghi chú.
- `note` vừa không bắt buộc vừa chấp nhận `null`, là hai thuộc tính độc lập.
- Schema riêng cho request tạo đơn, tài nguyên đơn hàng và Problem Details.
- Status `201`, `400`, `401`, `409`, `413`, `415`, `422`, `500` cùng các trường hợp khác thực sự có thể trả về.
- Header quan trọng như `Location`, `X-Request-ID` và header xác thực.

Schema không thay thế toàn bộ kiểm tra. Chẳng hạn `uniqueItems` cho cả đối tượng không tự diễn đạt yêu cầu “SKU không lặp” khi hai phần tử có cùng SKU nhưng khác số lượng. Quy tắc nghiệp vụ và điều kiện đồng thời vẫn cần diễn giải và kiểm thử riêng.

Đừng giả định client chỉ làm đúng ví dụ trong tài liệu. Hợp đồng phải nói rõ trường nào có thể thêm trong tương lai và client phải làm gì với trường response chưa biết. Một chính sách thực tế là server nghiêm với request còn client bỏ qua các trường response không dùng, nhưng phải kiểm tra các client hiện có có thật sự hoạt động như vậy không.

Các thay đổi dễ gây lỗi tích hợp:

- Đổi tên hoặc xóa trường, thay kiểu hay đổi đơn vị tiền.
- Biến trường tùy chọn thành bắt buộc hoặc siết giới hạn đang được sử dụng.
- Đổi ý nghĩa `null`, thứ tự mặc định hoặc cơ chế phân trang.
- Thêm giá trị enum trong khi client liệt kê đóng và không có nhánh dự phòng.
- Thay mã lỗi hoặc chuyển một lỗi từ `409` sang `422` mà không đánh giá client.
- Nâng thư viện validation làm thay đổi hành vi ép kiểu hoặc định dạng lỗi mặc định.

Trước khi phát hành, đối chiếu hợp đồng đã công bố với response thực tế và chạy kiểm thử hồi quy. Mã ánh xạ ở biên giúp giảm việc phiên bản thư viện rò rỉ thành một thay đổi API ngoài ý muốn.

## 12. Sản phẩm mẫu: từ request tạo đơn đến response và lỗi tồn kho

**Bối cảnh và đầu vào:** Client đã được adapter xác thực thành `customer_demo`, gửi một đơn gồm `BOOK-PY`, số lượng 2, không có ghi chú. Danh mục minh họa có giá 125.000 VND/cuốn và tồn kho 3 cuốn. Lần gửi đầu được chấp nhận; lần gửi tiếp theo cùng nội dung nhưng không có cơ chế chống trùng sẽ gặp xung đột vì chỉ còn 1 cuốn.

**Sản phẩm đầu ra:** Sau khi ghép các khối mã mục 7 vào `contract.py`, đặt mã dưới đây vào `demo_contract.py` và chạy `python demo_contract.py` bằng Python 3.10 trở lên. Ví dụ nối đầy đủ bytes đầu vào → DTO → dịch vụ bộ nhớ → JSON response; không cần cài thư viện ngoài. Đây là bộ minh họa lớp ứng dụng chạy tuần tự, **không phải máy chủ HTTP, hệ thống lưu trữ bền vững hay giao dịch an toàn cho nhiều worker**. Ngày giờ cố định là dữ liệu kiểm thử, không phải thời điểm chạy chương trình.

```python
import json
from datetime import datetime, timezone
from uuid import uuid4

from contract import (
    ApiError,
    decode_json,
    json_response,
    parse_order_create,
    problem_response,
    utc_timestamp,
)


class DemoOrderService:
    def __init__(self):
        self.catalog = {"BOOK-PY": {"price": 125000, "stock": 3}}
        self.orders = {}

    def create(self, dto, customer_id):
        # Kiểm tra toàn bộ trước khi thay đổi bất kỳ tồn kho nào.
        for item in dto.items:
            product = self.catalog.get(item.sku)
            if product is None or product["stock"] < item.quantity:
                raise ApiError(
                    409,
                    "insufficient_stock",
                    "Không đủ tồn kho",
                    "Điều chỉnh sản phẩm hoặc số lượng và thử lại.",
                )

        lines = [
            {
                "sku": item.sku,
                "quantity": item.quantity,
                "unit_price": self.catalog[item.sku]["price"],
                "line_total": self.catalog[item.sku]["price"] * item.quantity,
            }
            for item in dto.items
        ]
        order_id = "ord_" + uuid4().hex
        public_order = {
            "id": order_id,
            "items": lines,
            "total_amount": sum(line["line_total"] for line in lines),
            "currency": "VND",
            "note": dto.note,
            "created_at": utc_timestamp(
                datetime(2026, 5, 20, 8, 30, tzinfo=timezone.utc)
            ),
        }
        for item in dto.items:
            self.catalog[item.sku]["stock"] -= item.quantity
        self.orders[order_id] = {
            "customer_id": customer_id,
            "resource": public_order,
        }
        return public_order


def handle_demo_request(service, raw, content_type, customer_id):
    # customer_id do adapter tin cậy truyền vào, không lấy từ request body.
    request_id = str(uuid4())
    try:
        dto = parse_order_create(decode_json(raw, content_type))
        resource = service.create(dto, customer_id)
        return json_response(
            201,
            resource,
            request_id,
            extra_headers={"Location": "/v1/orders/" + resource["id"]},
        )
    except ApiError as error:
        return problem_response(error, request_id)


if __name__ == "__main__":
    service = DemoOrderService()
    raw = b'{"items":[{"sku":"BOOK-PY","quantity":2}]}'
    first = handle_demo_request(
        service, raw, "application/json", "customer_demo"
    )
    order = json.loads(first.body)
    assert first.status == 201 and order["total_amount"] == 250000
    assert order["note"] is None and "customer_id" not in order
    assert first.headers["Location"] == "/v1/orders/" + order["id"]

    second = handle_demo_request(
        service, raw, "application/json", "customer_demo"
    )
    problem = json.loads(second.body)
    assert second.status == problem["status"] == 409
    assert problem["code"] == "insufficient_stock"
    assert problem["request_id"] == second.headers["X-Request-ID"]
    assert len(service.orders) == 1
    assert service.catalog["BOOK-PY"]["stock"] == 1

    for response in (first, second):
        print(response.status, response.headers)
        print(response.body.decode("utf-8"))
```

**Kết quả cần thu được khi chạy:** Lần đầu trả `201`, `Content-Type: application/json`, `Location` trỏ đến ID vừa tạo, tổng tiền `250000`, `currency: VND`, `note: null` và thời gian `2026-05-20T08:30:00Z`. Lần hai trả `409`, `Content-Type: application/problem+json`, mã `insufficient_stock`; không có đơn thứ hai và tồn kho vẫn là 1. ID đơn và request ID thay đổi giữa các lần chạy nên không so sánh bằng chuỗi cố định.

**Phân tích thiết kế:**

1. DTO chỉ chứa ý định mua; giá được tra phía dịch vụ. Vì vậy client không thể thêm `price: 1` để đổi số tiền và trường lạ bị từ chối ngay trước nghiệp vụ.
2. Dịch vụ kiểm tra mọi dòng trước khi giảm tồn và chỉ trả tài nguyên sau khi ghi bộ nhớ. Với hệ thống thật, thay khối này bằng giao dịch cơ sở dữ liệu cùng khóa hoặc cập nhật có điều kiện, không coi kiểm tra trong Python là chống tranh chấp.
3. `customer_id` chỉ lưu trong bản ghi nội bộ; response được dựng tường minh. Cấu trúc lưu trữ có thể đổi mà không tự động lộ trường mới ra client.
4. `ApiError` đi qua một hàm tạo Problem Details chung. Status thực khớp body, request ID khớp header và thông báo xung đột không tiết lộ số tồn nội bộ.

**Nhánh ngoại lệ và giới hạn:** Đổi `quantity` thành `true` sẽ trả `422` tại `/items/0/quantity`, trước khi gọi dịch vụ; JSON hỏng trả `400`. Nhánh thiếu tồn trả `409` mà không giảm tồn một phần. Hai lần gửi giống nhau không mặc nhiên là cùng một thao tác: nếu ban đầu đủ tồn cho cả hai, ví dụ vẫn tạo hai đơn. Muốn retry thao tác ghi an toàn cần cơ chế chống trùng riêng. Adapter thực tế còn phải bổ sung xác thực, giới hạn khi đọc stream, xử lý lỗi bất ngờ an toàn và các header giao thức như mục 8.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `int(True)` hoặc `int("2")` được nhận làm số lượng | Ép kiểu ngầm làm schema và hành vi khác nhau; client tưởng boolean hay chuỗi đều hợp lệ | Sai: `int(value)` trước validation → Đúng: `type(value) is int` và kiểm tra `1 <= value <= 100`; thêm ca `true`, `"2"`, `2.0` |
| Lỗi luôn có HTTP `200` nhưng body chứa `success: false` | Proxy, giám sát và client không nhận ra request thất bại theo HTTP | Trả status phù hợp như `422` hoặc `409`, dùng `application/problem+json` và kiểm tra `body.status == response.status` |
| Trả `model.__dict__` hoặc dùng `default=str` cho mọi đối tượng | Lộ trường nội bộ và âm thầm đổi kiểu tiền, thời gian hoặc ID | Dựng DTO đầu ra chỉ gồm trường công khai; tiền là số nguyên, thời gian qua `utc_timestamp`, `allow_nan=False` |
| PATCH dùng `payload.get("note")` rồi luôn ghi giá trị nhận được | Thiếu trường bị hiểu thành `null`, vô tình xóa ghi chú hiện có | Dùng sentinel `MISSING`; kiểm thử riêng `{}`, `{"note": null}` và `{"note": ""}` theo hợp đồng cập nhật |
| Client phân nhánh bằng `message == "Không đủ tồn kho"` | Bản dịch hoặc sửa câu chữ làm hỏng xử lý phía client | Phân nhánh bằng HTTP status cùng `code` hoặc `type` ổn định; chỉ dùng message để hiển thị |
| Chuẩn hóa body lỗi nhưng bỏ `Allow` hoặc `WWW-Authenticate` | Bộ xử lý lỗi trung tâm làm mất thông tin giao thức cần cho client | Sao chép có chọn lọc header giao thức từ lỗi tin cậy của router/xác thực trước khi gửi Problem Details; kiểm thử riêng `405` và `401` |
| Đọc toàn bộ body vào RAM rồi mới kiểm tra 32 KiB | Bộ kiểm tra đúng về dữ liệu nhưng không ngăn cạn bộ nhớ ở biên | Giới hạn trong vòng đọc và tại proxy/server; dừng khi vượt ngưỡng, giới hạn sau giải nén nếu hỗ trợ nén |
| Gửi lại POST sau timeout chỉ vì đã có `request_id` | Request ID chỉ chẩn đoán; đơn có thể đã được tạo dù client không nhận response | Chỉ retry khi có ngữ nghĩa lặp an toàn hoặc hợp đồng idempotency đã triển khai; tra kết quả bằng cơ chế đó, không coi `500` hay timeout là bằng chứng chưa ghi |

## Bài thực hành

Các bài độc lập dưới đây dùng quy ước của bài học; mọi request được coi là đã đi đến tầng ứng dụng trừ khi đề nói khác.

1. **Chuẩn hóa query danh sách.** Thiết kế hợp đồng `GET /v1/orders` có `limit` mặc định 20, miền 1–100, chỉ nhận chữ số ASCII. Đầu vào cần xét: không có `limit`, `limit=10`, `limit=0`, `limit=101`, `limit=abc`, `limit=10&limit=100`. Đầu ra: bảng giá trị chuẩn hóa hoặc status/mã lỗi cho từng ca, cấu trúc vị trí lỗi query và một response danh sách rỗng ở trang cuối.
2. **Phân loại lỗi request tạo đơn.** Ca A đã xác thực, body `{"items":[{"sku":"BOOK-PY","quantity":true}]}`; ca B đã xác thực, body JSON bị cắt `{"items":`; ca C body hợp lệ nhưng không có thông tin xác thực, endpoint dùng Bearer token. Đầu ra: bảng status, media type, mã lỗi và header cần giữ; viết đầy đủ phần tử `errors` của ca A. Không giả định cả ba lỗi xảy ra trong cùng request.
3. **Bổ sung kiểm thử biên.** Các payload đều có một dòng `BOOK-PY`, số lượng 1, trừ ca SKU trùng có hai dòng cùng SKU với số lượng 1 và 2. Xét `note` dài 500, 501 ký tự, `note: null`, bỏ `note` và ca SKU trùng. Đầu ra: năm test hoặc bảng assertion tương đương, gồm kết quả DTO hay status/mã/pointer cần kiểm tra và xác nhận không trả DTO khi có lỗi.
4. **Thiết kế lỗi xung đột.** Một request hợp lệ mua 4 cuốn `BOOK-PY` trong khi giao dịch chỉ có thể bán 3. Số tồn thực tế là dữ liệu nội bộ. Đầu ra: status, header và body Problem Details đầy đủ cho lỗi; thêm điều kiện kiểm tra không tạo đơn và không thay đổi tồn nếu giao dịch bị từ chối.
5. **Lập bản đồ lỗi adapter.** Đầu vào độc lập: router trả method không được phép kèm `Allow: GET`; xác thực Bearer thất bại; validation sai số lượng; miền báo không tìm thấy đơn trong phạm vi được phép; miền báo thiếu tồn; lỗi kết nối cơ sở dữ liệu bất ngờ chưa được phân loại. Đầu ra: bảng ánh xạ status/mã công khai/header cần giữ cho sáu ca và quy tắc ghi log an toàn. Không quy mọi lỗi cơ sở dữ liệu thành xung đột.
6. **Tổng hợp cơ chế retry an toàn.** Client gửi tạo đơn với khóa `order-demo-001`, máy chủ đã ghi đơn nhưng response bị mất. Trong cửa sổ lưu khóa đã công bố là 24 giờ, client gửi lại cùng khóa/cùng payload, rồi gửi cùng khóa/payload khác; hai request cùng khóa cũng có thể đến đồng thời. Đầu ra: quy tắc phạm vi khóa, đối chiếu payload, lưu kết quả, xử lý tranh chấp và ba điều kiện nghiệm thu. Phân biệt vai trò khóa này với `request_id`; không tuyên bố chống trùng ngoài thời hạn đã cam kết.

<details>
<summary>Đáp án gợi ý cho 6 bài thực hành</summary>

1. **Query:** Không có tham số → 20; `10` → 10; `0` và `101` → `422/out_of_range`; `abc` → `400/invalid_parameter`; hai `limit` → `400/duplicate_parameter`. Đây là lựa chọn công bố cho endpoint, không phải ép buộc của HTTP. Kiểm tra trùng trước khi lấy một giá trị và kiểm tra cú pháp ASCII trước khi chuyển số để không diễn giải tùy thư viện. Lỗi có thể là `{"location":"query","parameter":"limit","code":"out_of_range","message":"limit phải nằm trong khoảng 1 đến 100."}`. Trang cuối rỗng: `{"data":[],"meta":{"limit":20,"next_cursor":null},"links":{"next":null}}`; giữ cấu trúc ổn định giúp client không cần nhánh `null` riêng cho danh sách.
2. **Request:** A → `422`, `application/problem+json`, mã cấp vấn đề `validation_failed`, `errors: [{"location":"body","pointer":"/items/0/quantity","code":"invalid_quantity","message":"Số lượng phải là số nguyên từ 1 đến 100."}]`. B → `400/invalid_json`, không phản chiếu body bị cắt. C → `401/unauthorized`, cùng `WWW-Authenticate: Bearer`; đây là mã mở rộng được chọn cho ca này. Cả ba có `X-Request-ID` và `request_id` trùng nhau trong phạm vi ứng dụng; A, B không cần header challenge. Boolean là sai dữ liệu dù là JSON hợp lệ; JSON bị cắt sai cú pháp, còn C thất bại ở xác thực nên không đánh đồng ba nguyên nhân.
3. **Biên:** Ghi chú 500 ký tự → DTO giữ nguyên chuỗi; 501 → `422`, `invalid_note`, pointer `/note`; `null` → DTO có `note is None`; bỏ `note` → cũng `None` theo quy tắc tạo mới; SKU trùng → `422`, `duplicate_sku`, pointer `/items/1/sku`. Với hai ca lỗi, bao lời gọi bằng `assertRaises(ApiError)`, kiểm tra mã và pointer trong `error.errors`, không nhận một DTO bán phần. Hai ca 500/501 chốt ranh giới bao hàm; hai ca null/thiếu xác nhận sự tương đương chỉ áp dụng cho tạo đơn.
4. **Xung đột:** Có thể trả hợp đồng sau. Số lượng yêu cầu không sai schema; trạng thái tồn hiện tại không đáp ứng được nên dùng `409`. Trong kiểm thử, chụp số đơn và tồn trước thao tác, rồi xác nhận cả hai không đổi sau lỗi để chứng minh giao dịch không để lại kết quả dở dang.

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-ID: 6bfbf992-f7dd-4608-b2c2-e3d84424b4da
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/insufficient_stock",
  "title": "Không đủ tồn kho",
  "status": 409,
  "detail": "Điều chỉnh số lượng và thử lại.",
  "instance": "urn:uuid:6bfbf992-f7dd-4608-b2c2-e3d84424b4da",
  "code": "insufficient_stock",
  "request_id": "6bfbf992-f7dd-4608-b2c2-e3d84424b4da"
}
```

5. **Adapter:** Router → `405/method_not_allowed`, giữ `Allow: GET`; xác thực → `401/unauthorized`, giữ challenge `WWW-Authenticate: Bearer`; validation → `422/validation_failed`, ánh xạ mã/pointer; không thấy đơn trong phạm vi → `404/order_not_found`; thiếu tồn → `409/insufficient_stock`; lỗi kết nối bất ngờ chưa phân loại → `500/internal_error`. Mỗi lỗi dùng Problem Details và request ID, không có header giao thức đặc thù bổ sung cho bốn ca cuối. Chỉ dùng `503` nếu hệ thống đã phân loại và công bố đó là tình trạng tạm không sẵn sàng, không suy từ mọi ngoại lệ. Log có request ID, route mẫu, status, mã và chi tiết đã che dữ liệu nhạy cảm; body công khai không chứa câu SQL, stack trace hay chuỗi kết nối vì client không cần chúng để sửa request.
6. **Retry:** Khóa nằm trong phạm vi chủ thể đã xác thực và thao tác tạo đơn, không dùng chung giữa người dùng. Lưu dấu vân tay payload chuẩn hóa theo hợp đồng và kết quả công khai cùng việc ghi đơn một cách nhất quán; ràng buộc duy nhất và giao dịch hoặc cơ chế tương đương phải ngăn hai request đồng thời cùng tạo. Cùng khóa/cùng payload trong 24 giờ trả lại kết quả nghiệp vụ đã lưu với cùng ID đơn; cùng khóa/khác payload trả `409/idempotency_conflict`, không tạo đơn mới. Nếu còn đang xử lý, công bố rõ cách báo đang chờ hoặc xung đột và cách truy vấn lại, không khởi tạo thao tác thứ hai. Ba điều kiện nghiệm thu: gửi lại sau mất response vẫn chỉ một đơn; payload khác bị từ chối; hai request đồng thời chỉ tạo một kết quả nghiệp vụ. `request_id` chẩn đoán từng lần thử và có thể khác nhau; khóa idempotency nhận diện một ý định nghiệp vụ. Sau khi hết 24 giờ và khóa bị loại bỏ, không còn bảo đảm chống trùng theo khóa cũ nên client phải đối soát trước khi tạo lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao số tiền và múi giờ là một phần của hợp đồng dù cả hai response vẫn là JSON hợp lệ?
2. Vì sao `isinstance(value, int)` chưa đủ để kiểm tra số lượng trong Python?
3. Những trường nào trong ví dụ Problem Details là trường chuẩn, những trường nào là mở rộng và client nên dùng gì để phân nhánh?
4. JSON Pointer cho khóa `a/b~c` ở gốc tài liệu được viết thế nào, và vì sao thứ tự thay thế ký tự quan trọng?
5. Response `204` có được gửi body `{}` không, và client luôn gọi giải mã JSON sẽ gặp vấn đề gì?
6. Vì sao kiểm thử hàm parse thành công không chứng minh lỗi `401` hoặc `405` qua HTTP đã đúng hợp đồng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. JSON chỉ bảo đảm cú pháp và kiểu biểu diễn cơ bản, không quy định đơn vị hay ý nghĩa. `100` đồng khác `100` đơn vị xu; giờ địa phương thiếu múi giờ không xác định duy nhất một thời điểm. Đổi đơn vị hoặc quy ước thời gian khiến client tính toán sai dù vẫn parse được.
2. `bool` là lớp con của `int`, nên `isinstance(True, int)` trả `True`. Hợp đồng chỉ nhận số nguyên JSON, không nhận boolean; `type(value) is int` cùng miền 1–100 giữ đúng sự phân biệt này, đồng thời không ép chuỗi hoặc số thập phân thành số nguyên.
3. Các thành viên chuẩn đang dùng là `type`, `title`, `status`, `detail`, `instance`; `code`, `request_id` và `errors` là mở rộng của hợp đồng này. Client dùng HTTP status kết hợp `code` hoặc `type` ổn định, không so sánh chuỗi thông báo có thể được dịch hoặc sửa câu chữ.
4. Pointer là `/a~1b~0c`: thay `~` thành `~0` trước, rồi `/` thành `~1`. Nếu thay `/` trước rồi lại thay mọi `~`, ký tự `~` vừa sinh có thể bị escape thêm và pointer trỏ sai khóa.
5. Không; `204` không có nội dung. `{}` vẫn là body nên không đúng ngữ nghĩa đó. Client giải mã JSON vô điều kiện sẽ cố parse dữ liệu rỗng và có thể báo lỗi dù thao tác thành công; cần xem status và hợp đồng trước khi đọc body.
6. Hàm parse không đi qua router, xác thực, middleware hay lớp ghi response. Adapter có thể làm mất `WWW-Authenticate`/`Allow`, trả sai media type hoặc sai status dù DTO đúng; cần kiểm thử tích hợp ở biên HTTP để phát hiện những lỗi này.

</details>

## Checklist trước khi xuất bản

- [ ] Tài liệu và bộ kiểm tra thống nhất nguồn tham số, quy tắc query lặp và chính sách trường lạ.
- [ ] Request tạo đơn chỉ nhận 1–20 dòng, SKU hợp lệ/không trùng và số lượng nguyên 1–100; có ca từ chối boolean, chuỗi và số thập phân.
- [ ] Giới hạn body 32 KiB được thực thi trong lúc đọc ở biên, không chỉ sau khi đã giữ toàn bộ body trong RAM.
- [ ] Ca JSON hỏng, UTF-8 sai và khóa lặp trả lỗi cú pháp an toàn; ca dữ liệu sai trả đúng mã và vị trí trường theo hợp đồng.
- [ ] Response thành công chỉ chứa trường công khai, dùng tiền nguyên kèm `currency` và timestamp UTC có múi giờ.
- [ ] `201` chỉ xuất hiện sau khi tạo hoàn tất, `Location` đúng; `202` không bị dùng thay bằng `201` khi còn xử lý nền.
- [ ] `204` có body rỗng; danh sách rỗng vẫn có `data: []` và quy tắc kết thúc phân trang đúng schema.
- [ ] Problem Details có HTTP status khớp `status`, media type đúng và request ID khớp header trong phạm vi ứng dụng xử lý.
- [ ] Kiểm thử `401` giữ `WWW-Authenticate`, `405` giữ `Allow`; lỗi bất ngờ không lộ stack trace, SQL, token hay dữ liệu kết nối.
- [ ] PATCH phân biệt trường bị thiếu, `null` và chuỗi rỗng; quy tắc đó xuất hiện trong tài liệu và kiểm thử.
- [ ] Giao dịch từ chối không tạo đơn hoặc giảm tồn một phần; chính sách retry không dùng request ID thay khóa chống trùng.
- [ ] Schema, ví dụ và kiểm thử hồi quy bao phủ thành công, validation, xung đột và các header quan trọng trước khi phát hành thay đổi.

## Kết luận

Chuẩn hóa API bắt đầu từ việc thống nhất ý nghĩa, không phải chọn một lớp bọc JSON. Request cần có nguồn tham số, kiểu và giới hạn rõ ràng. Response thành công cần biểu diễn đúng tài nguyên và trạng thái hoàn tất. Lỗi cần status có ý nghĩa, mã máy đọc ổn định, vị trí dữ liệu sai và thông tin chẩn đoán an toàn.

Trong ứng dụng Python, hãy giữ các quyết định đó ở lớp hợp đồng và bộ chuyển đổi HTTP, tách khỏi ORM, framework và xử lý nghiệp vụ. Khi cùng một quy ước xuất hiện trong mã, tài liệu và kiểm thử, client có thể tích hợp dự đoán được và nhóm phát triển có thể thay đổi phần bên trong ít rủi ro hơn.

## Tài liệu tham khảo

- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): Tra cứu ý nghĩa thành viên chuẩn, media type `application/problem+json`, trường mở rộng và lưu ý tránh lộ thông tin trong lỗi.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Đối chiếu ngữ nghĩa status, response không có nội dung và các header giao thức như `Location`, `Allow`, `WWW-Authenticate`.
- [RFC 6901 — JavaScript Object Notation (JSON) Pointer](https://www.rfc-editor.org/rfc/rfc6901): Tra cứu cú pháp pointer, chỉ số mảng và quy tắc escape `~0`/`~1` cho vị trí dữ liệu lỗi.
- [Python — json](https://docs.python.org/3/library/json.html): Tra cứu `object_pairs_hook`, `parse_constant`, `allow_nan` và khác biệt giữa bộ giải mã mặc định với chính sách JSON của API.
- [OpenAPI Specification](https://spec.openapis.org/): Tra cứu cách mô tả request, response theo status, schema, header và ví dụ để đồng bộ tài liệu với hợp đồng thực thi.
