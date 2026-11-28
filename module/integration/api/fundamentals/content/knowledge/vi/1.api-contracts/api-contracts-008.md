# Các yếu tố tạo nên một API dễ hiểu, dễ dùng và dễ thay đổi

Một API không chỉ là tập hợp các URL trả JSON. Đối với hai hệ thống cần tích hợp, API là **hợp đồng giao tiếp**: phía cung cấp cam kết những yêu cầu nào được chấp nhận, phản hồi có ý nghĩa gì, lỗi được diễn đạt ra sao và điều gì vẫn giữ nguyên khi hệ thống bên trong thay đổi. Phía sử dụng dựa vào hợp đồng đó để viết ứng dụng, lưu tham chiếu và vận hành tự động.

Một API chất lượng cần đạt đồng thời ba mục tiêu:

- **Dễ hiểu:** người sử dụng nhận biết được tài nguyên, dữ liệu, trạng thái và quy tắc nghiệp vụ mà không phải đoán từ cách đặt tên.
- **Dễ dùng:** các thao tác phổ biến rõ ràng, ví dụ chạy được, lỗi giúp sửa yêu cầu, bảo mật và cơ chế phân trang/giới hạn có thể tích hợp được.
- **Dễ thay đổi:** hệ thống có thể bổ sung tính năng, cải tiến triển khai và phát hành phiên bản mới mà không làm hỏng các client đang hoạt động ngoài ý muốn.

Ba mục tiêu liên hệ với nhau. Ví dụ, định nghĩa chính xác ý nghĩa của `status` giúp người lập trình hiểu dữ liệu; mô hình lỗi nhất quán giúp họ xử lý trường hợp sai; cam kết không đổi ý nghĩa trường `status` giúp tích hợp tiếp tục hoạt động sau khi triển khai phiên bản mới.

Bài này sử dụng ví dụ **API quản lý đơn hàng** mà ứng dụng bán hàng, kho và đối tác vận chuyển cùng sử dụng. Trọng tâm là cách thiết kế một hợp đồng có thể triển khai và vận hành lâu dài, không phụ thuộc ngôn ngữ lập trình hay công nghệ cơ sở dữ liệu.

## 1. Hợp đồng API phải trả lời những câu hỏi nào?

Trước khi chọn URL hoặc định dạng JSON, hãy xác định người dùng API cần làm gì. Với nghiệp vụ đơn hàng, câu hỏi có thể là:

- Hệ thống bán hàng tạo đơn mới như thế nào và làm sao biết đơn đã được tạo?
- Hệ thống kho dùng ID nào để lấy lại đơn và đọc các dòng hàng?
- Ứng dụng đối tác phân biệt đơn chưa tồn tại, không có quyền xem, bị xung đột trạng thái hoặc hệ thống đang quá tải bằng cách nào?
- Nếu gọi lại yêu cầu tạo đơn vì mạng gián đoạn, có vô tình tạo hai đơn không?
- Nếu API thêm một trường mới hoặc thay đổi hệ thống lưu trữ, bên tích hợp cũ có phải sửa mã nguồn không?

Một hợp đồng đủ rõ thường bao gồm các lớp sau:

| Thành phần | Câu hỏi mà hợp đồng phải trả lời | Dấu hiệu chưa đủ rõ |
| --- | --- | --- |
| Phạm vi và nghiệp vụ | API phục vụ ai, thực hiện các trường hợp sử dụng nào? | Chỉ có danh sách endpoint, thiếu ý nghĩa thao tác |
| Tài nguyên và URI | Đối tượng nào có danh tính? URI chuẩn là gì? | Một đối tượng có nhiều địa chỉ không rõ quan hệ |
| HTTP | Dùng method, header, status code nào và trong tình huống nào? | Mọi trường hợp đều trả `200 OK` |
| Schema dữ liệu | Trường nào bắt buộc, kiểu dữ liệu, đơn vị và ý nghĩa là gì? | `amount` không rõ tiền tệ hoặc cách làm tròn |
| Quy tắc nghiệp vụ | Những trạng thái và chuyển trạng thái nào hợp lệ? | Client tự suy đoán từ tên trạng thái |
| Lỗi | Client phân loại và phục hồi từ lỗi ra sao? | Chỉ trả thông báo lỗi tự do |
| Danh tính và phân quyền | Ai được đọc/sửa đối tượng nào? | Chỉ kiểm tra token mà bỏ qua quyền trên tài nguyên |
| Độ tin cậy/hiệu năng | Retry, timeout, phân trang, giới hạn và xử lý dài hạn như thế nào? | Tạo trùng đơn khi gửi lại hoặc truy vấn không giới hạn |
| Thay đổi và vận hành | Quy tắc tương thích, phiên bản, thời hạn thông báo và theo dõi lỗi? | Thay tên trường mà không báo client |

**Hợp đồng không đồng nghĩa triển khai nội bộ.** Bên cung cấp có thể thay ngôn ngữ backend, chia tách microservice hoặc chuyển database miễn các hành vi đã cam kết với client vẫn nhất quán.

## 2. Dễ hiểu bắt đầu bằng mô hình và tên gọi nhất quán

Một tên tốt phản ánh khái niệm nghiệp vụ. Ví dụ:

| Nhu cầu | Hợp đồng gợi ý | Ý nghĩa |
| --- | --- | --- |
| Xem một đơn | `GET /v1/orders/{orderId}` | Một tài nguyên đơn hàng xác định |
| Liệt kê các đơn | `GET /v1/orders` | Một tập hợp có lọc/phân trang |
| Tạo đơn | `POST /v1/orders` | Đề nghị tạo một tài nguyên mới |
| Cập nhật trường được cho phép | `PATCH /v1/orders/{orderId}` | Thay đổi có kiểm soát trên đơn |
| Xem dòng hàng | `GET /v1/orders/{orderId}/items` | Tập dòng hàng trong ngữ cảnh đơn |

Những cách đặt tên như `/getOrderDetail`, `/doCreateOrder` và `/updateOrderStatusNow` làm URI bị gắn với tên hàm xử lý. Danh từ và HTTP method thường giúp bên sử dụng đoán được công dụng, nhưng **quy ước viết tên chỉ có giá trị khi được áp dụng nhất quán và ghi thành hợp đồng**.

### Tài nguyên có danh tính ổn định

Một đơn hàng `ord_517` vẫn là cùng một đơn khi trạng thái chuyển từ `draft` sang `confirmed`. Vì thế URI nên giữ là `/v1/orders/ord_517`. Tránh dùng giá trị dễ đổi như tên khách, địa chỉ email, trạng thái hoặc vị trí kho trong URI định danh.

Nếu đơn hàng cũng có số hiển thị `SO-2026-0157` và mã bên ERP, cần chỉ rõ mã nào là **ID chuẩn**, mã nào là khóa đối chiếu. Tên trường phải có nghĩa ổn định; đừng âm thầm đổi `id` từ “ID hệ thống bán hàng” thành “mã ERP” sau một lần chuyển kiến trúc.

### Từ vựng và trạng thái

Hợp đồng cần định nghĩa từ ngữ nghiệp vụ thay vì chỉ liệt kê giá trị. Chẳng hạn:

| Giá trị `status` | Ý nghĩa | Khả năng chuyển tiếp ví dụ |
| --- | --- | --- |
| `draft` | Đơn đã được ghi nhận nhưng chưa xác nhận | Có thể chuyển sang `confirmed` hoặc `cancelled` |
| `confirmed` | Đơn đã được xác nhận và sẵn sàng xử lý | Có thể chuyển sang `fulfilled` hoặc `cancelled` theo điều kiện |
| `fulfilled` | Việc thực hiện đơn đã hoàn tất theo quy tắc nghiệp vụ | Không tự động có nghĩa khách đã thanh toán |
| `cancelled` | Đơn đã bị hủy theo quy trình | Thường là trạng thái cuối |

Đây chỉ là **mô hình minh họa**; từng miền nghiệp vụ cần tự quy định ý nghĩa, người có quyền chuyển trạng thái và điều kiện đi kèm. Client không nên suy ra rằng vì một trạng thái xuất hiện trong JSON thì họ được tự gán trạng thái đó.

## 3. Dữ liệu trao đổi phải có ý nghĩa chính xác

Schema JSON là một phần cốt lõi của hợp đồng. Ngoài tên và kiểu dữ liệu, hãy mô tả **đơn vị, tính bắt buộc, tính rỗng, giới hạn và cách diễn giải**.

Ví dụ biểu diễn một đơn hàng:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-8"

{
  "id": "ord_517",
  "orderNumber": "SO-2026-0157",
  "customerId": "cus_104",
  "status": "confirmed",
  "currency": "VND",
  "totalAmountMinor": 350000,
  "createdAt": "2026-11-27T08:15:30Z",
  "items": [
    {
      "id": "itm_01",
      "sku": "SKU-RED-01",
      "quantity": 2,
      "unitPriceMinor": 175000
    }
  ],
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

Trong ví dụ này, cần mô tả ít nhất:

- `id`: chuỗi do máy chủ cấp, bất biến và duy nhất trong phạm vi API; client xem như **opaque identifier**, không tự bóc tách cấu trúc.
- `orderNumber`: số đơn hiển thị phục vụ nghiệp vụ; không được mặc định là khóa định danh chuẩn.
- `customerId`: tham chiếu đến khách; máy chủ phải kiểm tra quyền truy cập của người gọi với khách và đơn.
- `status`: một trong các giá trị đã công bố; quy tắc chuyển trạng thái cũng cần tài liệu hóa.
- `currency`: mã tiền tệ theo quy ước công bố, ví dụ `VND`.
- `totalAmountMinor` và `unitPriceMinor`: số nguyên biểu diễn **đơn vị tiền tệ nhỏ nhất** theo tiền tệ đã nêu; với VND trong ví dụ, `350000` là 350.000 VND. Phải quy định chính xác cách làm tròn, thuế và phí; tránh dùng số dấu phẩy động khi có yêu cầu đối soát tài chính.
- `createdAt`: thời điểm theo ISO 8601 với múi giờ rõ ràng; ký hiệu `Z` nghĩa là UTC.
- `items`: một mảng; thứ tự phần tử có ý nghĩa hay không phải được mô tả; mặc định không nên suy đoán.
- `links.self`: địa chỉ tài nguyên chuẩn; client có thể dùng để mở lại đơn.

### Thiếu trường, `null` và giá trị rỗng là ba trường hợp khác nhau

Với một trường `deliveryNote`:

~~~json
{} 
~~~

có thể mang nghĩa “không gửi trường này” trong yêu cầu cập nhật; còn:

~~~json
{ "deliveryNote": null }
~~~

có thể được hiểu là “xóa ghi chú”; và:

~~~json
{ "deliveryNote": "" }
~~~

có thể là “ghi chú rỗng”. **Không tự gán ý nghĩa chung cho cả ba**. Đặc biệt với `PATCH`, phải chỉ rõ dùng JSON Merge Patch, JSON Patch hay quy tắc cập nhật riêng, vì ngữ nghĩa của `null` và mảng khác nhau tùy định dạng.

Tài liệu cần phân biệt trường **bắt buộc khi tạo**, **bắt buộc khi trả về**, **chỉ đọc**, **có thể cập nhật** và **có thể null**. Một trường có mặt trong phản hồi không nhất thiết được phép xuất hiện trong yêu cầu tạo hoặc sửa.

### Giữ cấu trúc có thể tiến hóa

Ưu tiên tên trường đầy đủ, mô hình ổn định và kiểu nhất quán giữa các endpoint. Không tùy tiện đổi `customerId` thành `customer` ở một endpoint khác nếu cả hai đang cùng chứa một ID. Cẩn trọng với enum: client cần biết phải làm gì khi gặp giá trị tương lai mà phiên bản cũ chưa biết. Nếu hợp đồng cho phép thêm giá trị mới, hãy khuyến nghị client xử lý giá trị không nhận diện một cách an toàn; nếu client bắt buộc liệt kê hết enum, thêm giá trị có thể là thay đổi phá vỡ tương thích.

## 4. HTTP cần được dùng theo ý nghĩa mà client có thể dự đoán

HTTP cung cấp phương thức, mã trạng thái, header và cơ chế cache/điều kiện. Sử dụng chúng đúng mục đích giúp thư viện HTTP, proxy và hệ thống giám sát hoạt động ổn định.

| Method | Ý nghĩa phổ biến | Thuộc tính cần nhớ |
| --- | --- | --- |
| `GET` | Đọc biểu diễn tài nguyên hoặc tập hợp | An toàn về ý nghĩa yêu cầu và idempotent; không dùng để tạo đơn |
| `HEAD` | Lấy metadata phản hồi không có body | Hữu ích khi API hỗ trợ kiểm tra tài nguyên/cache |
| `POST` | Yêu cầu xử lý, thường tạo tài nguyên trong tập hợp | Mặc định **không idempotent** |
| `PUT` | Tạo/thay thế trạng thái tại URI đích theo hợp đồng | Idempotent theo ngữ nghĩa HTTP |
| `PATCH` | Áp dụng một tập thay đổi lên tài nguyên | Không mặc định idempotent; tùy dạng patch |
| `DELETE` | Yêu cầu gỡ/xóa tài nguyên | Idempotent theo hiệu ứng mong muốn; phản hồi các lần gọi có thể khác nhau |

“Idempotent” nghĩa là thực hiện cùng yêu cầu nhiều lần có **hiệu ứng dự kiến lên trạng thái máy chủ** như thực hiện một lần; không bắt buộc mọi phản hồi hoặc log phải giống nhau.

Các status code thường gặp:

| Status | Khi nào phù hợp |
| --- | --- |
| `200 OK` | Đọc thành công hoặc thao tác thành công có body |
| `201 Created` | Tạo tài nguyên thành công; `Location` chỉ URI mới khi thích hợp |
| `202 Accepted` | Chấp nhận yêu cầu để xử lý tiếp, chưa khẳng định hoàn tất |
| `204 No Content` | Thành công không có response body |
| `400 Bad Request` | Yêu cầu không hợp lệ theo quy ước API, ví dụ JSON lỗi cú pháp |
| `401 Unauthorized` | Chưa có hoặc có thông tin xác thực không hợp lệ |
| `403 Forbidden` | Đã nhận diện nhưng không đủ quyền theo chính sách |
| `404 Not Found` | Không tìm thấy tài nguyên, hoặc che giấu sự tồn tại theo chính sách bảo mật |
| `409 Conflict` | Xung đột trạng thái hoặc ràng buộc nghiệp vụ |
| `412 Precondition Failed` | Điều kiện như `If-Match` không được thỏa mãn |
| `422 Unprocessable Content` | Nội dung hợp cú pháp nhưng không xử lý được theo quy tắc đã công bố |
| `429 Too Many Requests` | Vượt giới hạn yêu cầu |
| `500 Internal Server Error` / `503 Service Unavailable` | Lỗi hệ thống hoặc tạm không cung cấp được dịch vụ |

Chọn cách phân loại nhất quán. Ví dụ có API dùng `400` cho mọi lỗi kiểm tra dữ liệu, có API tách `422` cho lỗi ngữ nghĩa; phía sử dụng cần một quy tắc rõ hơn là “bắt buộc phải dùng một mã duy nhất cho mọi hệ thống”.

## 5. Một luồng tích hợp mẫu từ tạo đến đọc và cập nhật

Giả sử ứng dụng bán hàng tạo đơn và chuyển ID cho hệ thống kho. Hợp đồng mẫu dưới đây minh họa các thành phần cần công bố.

### Bước 1: Tạo đơn có cơ chế chống gửi trùng

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: create-order-pos-20261127-000157

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_517

{
  "id": "ord_517",
  "status": "draft",
  "customerId": "cus_104",
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

Máy chủ tính giá và cấp ID; client không tự gán `id` hoặc `totalAmountMinor` nếu hợp đồng không cho phép. Header `Idempotency-Key` là **quy ước ứng dụng trong ví dụ**, không phải một bảo đảm tự động từ phương thức `POST`. Hợp đồng cần nói rõ:

- Phạm vi duy nhất của khóa (theo client, tài khoản hay endpoint), thời gian lưu kết quả và giới hạn độ dài.
- Gửi lại **cùng khóa, cùng nội dung hợp lệ** thì nhận lại kết quả tương ứng thay vì tạo đơn thứ hai.
- Dùng cùng khóa cho **nội dung khác** thì trả một lỗi xung đột được mô tả.
- Nếu client không biết lần đầu đã thành công hay chưa, cách tra cứu kết quả bằng khóa hoặc mã tham chiếu ngoài.
- Nếu không hỗ trợ idempotency key, client phải biết chiến lược đối soát hoặc cách phát hiện trùng khác.

### Bước 2: Truy xuất một tài nguyên bằng danh tính đã được cấp

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-8"

{
  "id": "ord_517",
  "customerId": "cus_104",
  "status": "confirmed",
  "currency": "VND",
  "totalAmountMinor": 350000,
  "items": [
    { "id": "itm_01", "sku": "SKU-RED-01", "quantity": 2, "unitPriceMinor": 175000 }
  ]
}
~~~

Ví dụ này cho thấy biểu diễn hiện tại có thể khác phản hồi ngay khi tạo: đơn được xác nhận sau khi phát sinh. Nhưng `ord_517` vẫn chỉ cùng một đơn. Hệ thống kho lưu **ID ổn định** và lấy lại trạng thái mới mà không cần hiểu dữ liệu lưu trữ nội bộ.

### Bước 3: Tránh ghi đè thay đổi của hệ thống khác

Khi nhiều client cùng cập nhật một đơn, dùng cơ chế cập nhật có điều kiện nếu API hỗ trợ:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote": "Giao trong giờ hành chính"
}
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-9"

{
  "id": "ord_517",
  "status": "confirmed",
  "deliveryNote": "Giao trong giờ hành chính"
}
~~~

Nếu một phía khác đã sửa đơn và phiên bản không còn là `"order-8"`, server có thể trả `412 Precondition Failed` để client đọc lại và giải quyết xung đột. `If-Match` giúp kiểm tra **phiên bản biểu diễn**, không thay thế quy tắc nghiệp vụ về việc ai có quyền sửa `deliveryNote` hoặc chuyển trạng thái.

### Bước 4: Liệt kê theo điều kiện với phân trang

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    { "id": "ord_517", "status": "confirmed" },
    { "id": "ord_518", "status": "confirmed" }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-cursor-value"
  }
}
~~~

Hợp đồng phải nêu giới hạn tối đa cho `limit`, cách truyền `cursor` vào lần gọi tiếp theo, thứ tự sắp xếp ổn định và điều gì xảy ra khi danh sách thay đổi trong quá trình duyệt. Token con trỏ là dữ liệu opaque do máy chủ cấp; phía gọi không nên sửa hoặc suy diễn từ nó.

## 6. Lỗi tốt là một phần của trải nghiệm sử dụng API

Client cần quyết định khi lỗi xảy ra: sửa dữ liệu đầu vào, yêu cầu người dùng đăng nhập lại, ngừng retry, chờ trước khi thử lại hay báo vận hành. Vì thế lỗi phải **có cấu trúc ổn định** ngoài mã HTTP.

Một mẫu dùng `application/problem+json`:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req_92c

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Chỉ đơn ở trạng thái draft mới được xác nhận.",
  "instance": "/v1/orders/ord_517",
  "code": "ORDER_STATE_CONFLICT",
  "requestId": "req_92c"
}
~~~

Trong mẫu này, `type` là định danh **loại lỗi** (liên kết chỉ có tính minh họa), `title` là tóm tắt, `detail` diễn giải cho người vận hành, `code` là trường mở rộng cho ứng dụng xử lý theo chương trình và `requestId` giúp tra cứu log. Hợp đồng cần nêu các mã lỗi được hỗ trợ và ý nghĩa của chúng. Client nên xử lý theo **status code và mã ổn định**, không phân nhánh bằng cách so khớp nguyên văn `detail` vì thông báo có thể đổi hoặc được bản địa hóa.

Tránh hai mẫu gây khó khăn:

- Trả `200 OK` cùng `{"success": false}` cho mọi lỗi khiến thư viện HTTP và hệ thống giám sát khó phân biệt thành công/thất bại.
- Trả stack trace, câu lệnh SQL hoặc thông tin nhạy cảm cho client. Cung cấp thông điệp an toàn kèm `requestId`; chi tiết nội bộ chỉ nên ở hệ thống log được bảo vệ.

Với lỗi theo trường, có thể công bố danh sách `violations` gồm tên trường và mã vi phạm, ví dụ `{"field":"items[0].quantity","code":"MUST_BE_POSITIVE"}`. Cần chuẩn hóa cách chỉ đường dẫn trường và bảo đảm không tiết lộ thông tin mà người gọi không có quyền xem.

## 7. Dễ dùng còn là dự đoán được khi mạng và hệ thống gặp sự cố

Trong môi trường tích hợp, mạng có thể ngắt sau khi server đã xử lý nhưng trước khi client nhận được phản hồi. Đây là lý do thiết kế API phải nói rõ cách **retry** và **đối soát kết quả**.

Một client nên phân biệt:

| Tình huống | Hướng xử lý thường phù hợp |
| --- | --- |
| `400` hoặc lỗi dữ liệu không hợp lệ | Sửa yêu cầu, không tự retry nguyên trạng |
| `401` | Làm mới thông tin xác thực khi quy trình cho phép |
| `403` | Kiểm tra quyền, không retry lặp vô hạn |
| `409` hoặc `412` | Đọc lại trạng thái hoặc phiên bản rồi áp dụng quy tắc giải quyết xung đột |
| `429` | Giảm tốc độ; tôn trọng `Retry-After` nếu được cung cấp |
| `503` hoặc timeout | Retry có giới hạn, giãn cách tăng dần và thêm độ lệch ngẫu nhiên; xem xét an toàn khi gửi lại |
| Timeout sau `POST` tạo mới | Tra cứu kết quả hoặc gửi lại với cơ chế chống trùng đã cam kết |

API cần công bố giới hạn tốc độ, timeout liên quan, kích thước request tối đa, thời hạn token và thời gian dữ liệu có thể xuất hiện sau khi ghi. Với xử lý dài, ví dụ yêu cầu xuất báo cáo hàng triệu đơn, việc giữ một kết nối HTTP mở rất lâu thường kém ổn định. Có thể dùng tài nguyên tác vụ:

~~~http
POST /v1/export-jobs HTTP/1.1
Content-Type: application/json

{ "reportType": "orders", "fromDate": "2026-11-01", "toDate": "2026-11-26" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_73
Content-Type: application/json

{ "id": "job_73", "status": "pending" }
~~~

Client đọc `GET /v1/export-jobs/job_73` để biết `pending`, `running`, `completed` hoặc `failed`; khi hoàn tất mới truy cập kết quả theo quyền được cấp. **`202 Accepted` chỉ khẳng định đã nhận yêu cầu xử lý**, không có nghĩa tác vụ đã hoàn thành. Nếu API dùng webhook để thông báo, cần công bố cách xác thực chữ ký, phát lại sự kiện, sắp xếp thứ tự và khả năng nhận trùng.

### Tính nhất quán của dữ liệu

Không phải hệ thống nào cũng nhìn thấy thay đổi tức thời. Nếu hệ thống kho đọc một đơn từ bản sao dữ liệu sau khi hệ thống bán hàng xác nhận, có thể có độ trễ. API nên nói rõ mô hình nhất quán mà phía sử dụng có thể kỳ vọng, ví dụ đọc lại sau ghi có thấy ngay dữ liệu mới không, chỉ số phiên bản nào cho biết cập nhật, và có cần chờ sự kiện đồng bộ không. Sự mơ hồ này tạo lỗi tích hợp dù URI và JSON đều đúng.

## 8. Bảo mật phải hiện diện trong thiết kế hợp đồng

API thường là điểm giao tiếp vượt ranh giới hệ thống và tổ chức. Hợp đồng cần nêu cả **xác thực** lẫn **phân quyền**:

- **Xác thực (authentication):** xác định ai hoặc ứng dụng nào đang gọi; ví dụ dùng bearer access token qua HTTPS. Không ghi token thực trong tài liệu ví dụ hoặc log.
- **Phân quyền (authorization):** kiểm tra phía gọi có được thực hiện thao tác trên **đúng tài nguyên cụ thể** hay không. Có token hợp lệ không có nghĩa được xem mọi đơn hàng.
- **Phạm vi dữ liệu:** với API đa tenant, mỗi truy vấn danh sách và mỗi ID phải được kiểm tra theo tenant/tổ chức và quyền của người gọi.
- **Quyền tối thiểu:** chỉ cấp scope cần thiết, ví dụ quyền đọc đơn khác với quyền sửa hoặc hủy; kiểm tra cả ở máy chủ.
- **Bảo vệ thông tin:** tránh đưa thông tin cá nhân, token, mã bí mật vào path/query dễ xuất hiện trong log; giới hạn dữ liệu nhạy cảm trong JSON.
- **Giới hạn đầu vào:** xác thực schema, độ dài chuỗi, số phần tử, quyền sở hữu đối tượng tham chiếu và kích thước payload để ngăn lạm dụng.

Ví dụ, hệ thống giao vận biết `orderId` nhưng không được phép đọc thông tin thanh toán của khách thì phản hồi chỉ nên chứa dữ liệu giao vận cần thiết. Cách phân quyền ở mức trường hoặc biểu diễn theo mục đích nên được thiết kế cùng mô hình dữ liệu, tránh thêm vội sau khi nhiều client đã dựa vào một JSON chứa quá nhiều thông tin.

## 9. Hiệu năng được thiết kế vào API từ đầu

Một API “dễ dùng” không thể buộc client thực hiện hàng trăm lần gọi để hiển thị một màn hình hoặc phải tải toàn bộ dữ liệu mới lấy được 20 đơn. Các quyết định về hiệu năng nên có trong hợp đồng:

| Nhu cầu | Quy tắc nên công bố | Lợi ích |
| --- | --- | --- |
| Danh sách lớn | Phân trang `limit`/`cursor`, giới hạn trang tối đa | Kiểm soát tải và bộ nhớ |
| Tìm kiếm | Bộ lọc được hỗ trợ, giới hạn giá trị, thứ tự mặc định | Tránh truy vấn mơ hồ hoặc rất nặng |
| Giảm tải dữ liệu | Trả trường cần thiết hoặc hỗ trợ chọn trường khi thật sự có nhu cầu | Giảm băng thông và thời gian xử lý |
| Truy vấn nhiều quan hệ | Phản hồi tổng hợp phù hợp hoặc mở rộng có giới hạn | Tránh mô hình N+1 request |
| Dữ liệu ít đổi | `ETag`, `If-None-Match`, chính sách cache hợp lý | Giảm truyền lại biểu diễn |
| Hệ thống quá tải | `429`, `503`, `Retry-After` và giới hạn đồng thời nếu có | Bảo vệ dịch vụ và hỗ trợ client tự điều tiết |

Ví dụ, client có thể gửi:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
If-None-Match: "order-8"
Authorization: Bearer <access-token>
~~~

Nếu biểu diễn vẫn phù hợp với điều kiện cache và quyền truy cập, server có thể trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-8"
~~~

`304` không có response body; client sử dụng biểu diễn đã lưu theo quy tắc cache. Cần cẩn trọng với cache cho dữ liệu người dùng: không mặc định cho phép cache chia sẻ tài nguyên riêng tư, và phải thiết kế cache header tương ứng.

Hiệu năng còn là **khả năng đo lường**. Nhà cung cấp nên xác định mục tiêu độ trễ, tỷ lệ lỗi và giới hạn tải theo những hành vi quan trọng; theo dõi lỗi theo endpoint và mã lỗi, truyền `requestId` để truy vết. Không nên cam kết con số latency hoặc khả năng chịu tải nếu hệ thống chưa được kiểm chứng.

## 10. Dễ thay đổi là giữ cam kết tương thích

API luôn thay đổi: thêm phương thức thanh toán, bộ lọc danh sách, thuộc tính của đơn hoặc quy tắc xử lý. Vấn đề không phải có thay đổi hay không, mà là **client cũ có còn hoạt động đúng với những gì đã được hứa không**.

Một thay đổi được xem là tương thích khi client tuân thủ hợp đồng cũ vẫn xử lý hợp lệ và giữ được ý nghĩa nghiệp vụ. Điều này phụ thuộc vào những điều hợp đồng đã công bố, không chỉ phụ thuộc việc JSON vẫn parse được.

| Thay đổi dự kiến | Đánh giá thường gặp | Lý do/cách triển khai |
| --- | --- | --- |
| Thêm trường phản hồi tùy chọn | Thường tương thích nếu client được yêu cầu bỏ qua trường chưa biết | Không bắt client cũ phải hiểu dữ liệu mới |
| Thêm bộ lọc truy vấn tùy chọn | Thường tương thích | Hành vi cũ khi không gửi bộ lọc vẫn giữ nguyên |
| Thêm trường bắt buộc vào request tạo đơn | Thường phá vỡ tương thích | Client cũ không thể gửi trường chưa biết |
| Đổi `totalAmountMinor` từ số nguyên sang chuỗi | Có nguy cơ phá vỡ | Thay kiểu dữ liệu và cách tính toán của client |
| Đổi ý nghĩa `confirmed` thành “đã thanh toán” | Phá vỡ về mặt ngữ nghĩa | Client cũ xử lý sai quy trình |
| Đổi mã lỗi `409` sang `200` cho xung đột | Có thể phá vỡ | Logic xử lý lỗi và giám sát thay đổi |
| Thêm giá trị enum `on_hold` | Tùy hợp đồng | Có thể phá vỡ client xử lý enum kiểu đóng |
| Đổi URI hoặc ID chuẩn | Thường phá vỡ | Các liên kết/bookmark và dữ liệu đối chiếu mất hiệu lực |
| Thêm một endpoint mới | Thường tương thích | Client cũ không bị buộc sử dụng |

### Phiên bản hóa và vòng đời thay đổi

Dùng `/v1` trong URI là một chiến lược phiên bản hóa dễ nhìn, nhưng còn các cách khác như thông qua media type hoặc header. Dù chọn cách nào, cần trả lời:

1. Thế nào được xem là thay đổi cần tạo phiên bản mới?
2. Một phiên bản được hỗ trợ trong bao lâu và client được thông báo trước như thế nào?
3. Có cho phép hai phiên bản cùng chạy trong giai đoạn di chuyển không?
4. Khi ngừng hỗ trợ, tài liệu hướng dẫn chuyển đổi ID, endpoint, schema và lỗi ở đâu?
5. Có kiểm tra tự động client cũ với hợp đồng mới trước khi phát hành không?

Tránh phát hành phiên bản mới cho mọi trường tùy chọn; cũng đừng đổi hành vi đã cam kết dưới cùng phiên bản chỉ vì cấu trúc triển khai đổi. Có thể đánh dấu trường/endpoint là **deprecated** trước, công bố thời hạn sử dụng cuối và kế hoạch thay thế, đồng thời duy trì tài liệu của phiên bản cũ trong giai đoạn chuyển đổi.

Đặc biệt với tích hợp nhiều tổ chức, đừng giả định mọi client sẽ cập nhật cùng ngày. Khả năng tương thích cần được quản lý như một cam kết vận hành có thời gian.

## 11. Tài liệu và công cụ biến hợp đồng thành thứ có thể sử dụng

Một hợp đồng chỉ tồn tại trong đầu người thiết kế sẽ nhanh chóng bị hiểu khác nhau. Tài liệu tốt cần đủ thông tin để một kỹ sư chưa tham gia phát triển API tự tích hợp được:

- Mục đích, người dùng, phạm vi hệ thống và thuật ngữ nghiệp vụ.
- Cách xác thực, quyền/scope cần thiết và môi trường thử nghiệm.
- Endpoint, method, header, query, schema request/response, ví dụ thành công và lỗi.
- Quy tắc bắt buộc, giá trị mặc định, tính rỗng, đơn vị, thời gian và trạng thái.
- Giới hạn, phân trang, idempotency, concurrency, retry và timeout.
- Chính sách tương thích, thông báo thay đổi, phiên bản và hỗ trợ vận hành.

**OpenAPI** là một cách mô tả hợp đồng HTTP có cấu trúc để sinh tài liệu và hỗ trợ kiểm tra; tuy nhiên một file OpenAPI đúng cú pháp vẫn chưa bảo đảm các **quy tắc nghiệp vụ** đã rõ. Ví dụ schema có thể định nghĩa `status` là string với vài giá trị hợp lệ, nhưng client còn cần biết trạng thái nào được phép chuyển tiếp và ai được quyền thực hiện.

Một đoạn OpenAPI tối giản cho thao tác đọc đơn:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      summary: Lấy một đơn hàng theo ID
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
          description: ID ổn định của đơn do hệ thống cấp
      responses:
        '200':
          description: Đọc đơn hàng thành công
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
                    enum: [draft, confirmed, fulfilled, cancelled]
        '404':
          description: Không tìm thấy đơn hoặc tài nguyên bị ẩn theo chính sách quyền
~~~

Đây chỉ là **trích đoạn mô tả một thao tác**, chưa phải đặc tả API hoàn chỉnh: các trường khác, security scheme, các trạng thái lỗi và ví dụ cần được bổ sung. Nên duy trì tài liệu và phiên bản OpenAPI cùng mã triển khai, đồng thời có kiểm tra phát hiện khác biệt giữa hợp đồng công bố và phản hồi thực tế.

### Kiểm tra hợp đồng từ góc nhìn client

Không chỉ kiểm tra server “trả 200”, hãy xây dựng các kịch bản chứng minh lời hứa với client:

1. Gửi request hợp lệ tạo đơn, lấy `Location` và `GET` lại đúng ID.
2. Gửi request thiếu trường bắt buộc; nhận mã HTTP và mã lỗi có cấu trúc, dễ sửa.
3. Gửi lại yêu cầu tạo với cùng idempotency key; không tạo hai tài nguyên ngoài ý muốn.
4. Dùng phiên bản ETag cũ để cập nhật; nhận lỗi điều kiện phù hợp, không ghi đè dữ liệu mới.
5. Truy cập đơn của tenant khác; không thấy dữ liệu hoặc thông tin nhạy cảm.
6. Duyệt nhiều trang danh sách; giữ nguyên ý nghĩa bộ lọc và không phải suy ra cấu trúc cursor.
7. Cho client dùng hợp đồng trước đây chạy với phiên bản server mới; phát hiện các thay đổi phá vỡ tương thích.

Các kiểm tra này có thể tự động hóa ở mức contract test, integration test hoặc kiểm tra trong pipeline triển khai. Phía tiêu thụ cũng nên có thử nghiệm thích ứng khi nhận thêm trường phản hồi hoặc khi xảy ra lỗi tạm thời.

## 12. Những dấu hiệu cho thấy API đang khó dùng

| Dấu hiệu | Hậu quả cho bên tích hợp | Cách sửa từ hợp đồng |
| --- | --- | --- |
| Cùng một đối tượng có nhiều tên và URI | Không rõ nơi lưu tham chiếu | Chọn ID/URI chuẩn, công bố alias nếu có |
| Field có tên mơ hồ như `data1`, `value`, `time` | Dễ hiểu sai nghiệp vụ | Đặt tên có nghĩa, mô tả đơn vị và múi giờ |
| Mọi lỗi đều là `500` hoặc `200` | Không xác định được lỗi do client hay server | Chuẩn hóa status và mã lỗi |
| Tạo đơn trùng khi retry | Mất đối soát dữ liệu, phát sinh chi phí | Quy định idempotency hoặc truy vấn đối soát |
| Danh sách trả hết dữ liệu không giới hạn | Truy vấn chậm, timeout | Phân trang, lọc và giới hạn payload |
| Client phải sửa mã khi có thêm trường JSON | Hệ thống khó tiến hóa | Quy tắc xử lý trường chưa biết và thay đổi tương thích |
| Không có chỉ dẫn phân quyền trên tài nguyên | Lộ dữ liệu hoặc lỗi `403` khó chẩn đoán | Mô tả phạm vi, scope và điều kiện truy cập |
| Không có ví dụ request/response hoàn chỉnh | Mỗi đối tác tự suy đoán | Công bố ví dụ có thể thực hiện và lỗi điển hình |

### Bảng kiểm trước khi công bố một endpoint

- [ ] Người sử dụng hiểu rõ mục đích, danh tính tài nguyên và các quy tắc nghiệp vụ liên quan.
- [ ] URI, HTTP method, header và status code tuân thủ quy ước chung.
- [ ] Schema mô tả rõ trường bắt buộc, trường chỉ đọc, `null`, kiểu dữ liệu, đơn vị và timestamp.
- [ ] Ít nhất một ví dụ thành công và các trường hợp lỗi quan trọng đã được kiểm tra.
- [ ] Có quy tắc xác thực, phân quyền theo tài nguyên và bảo vệ thông tin nhạy cảm.
- [ ] Tạo mới và cập nhật có chiến lược xử lý gửi trùng, xung đột và timeout.
- [ ] Danh sách lớn có phân trang/giới hạn; truy vấn thường dùng có thiết kế hiệu năng phù hợp.
- [ ] Có quy tắc quản lý phiên bản, trường chưa biết, enum mới và thông báo thay đổi.
- [ ] Tài liệu, đặc tả và hành vi thực tế được kiểm tra đồng bộ.
- [ ] Có cách tra cứu sự cố bằng `requestId` và kênh hỗ trợ cho bên tích hợp.

## 13. Tự áp dụng: đánh giá một API mới

Giả sử một đối tác đề xuất API tạo phiếu xuất kho:

~~~http
POST /api/doExport HTTP/1.1
Content-Type: application/json

{ "order": "SO-157", "value": 1200 }
~~~

và luôn trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{ "success": false, "message": "Error" }
~~~

Hãy thử trả lời:

1. `order` là ID chuẩn hay số đơn hiển thị? Có duy nhất giữa các hệ thống không?
2. `value` mang đơn vị gì và là số lượng, giá trị tiền hay trọng lượng?
3. Client làm sao phân biệt request sai, hết quyền, tồn kho thiếu, xung đột trạng thái và sự cố tạm thời?
4. Nếu server đã xuất kho nhưng mạng đứt trước phản hồi, gửi lại có tạo thêm phiếu xuất kho không?
5. Nếu tác vụ xuất kho cần vài phút, khi nào client biết tác vụ thực sự hoàn tất?
6. Làm thế nào để thêm thuộc tính `warehouseId` mà các client cũ vẫn hoạt động?

**Hướng cải tiến:** thiết kế tài nguyên `/v1/warehouse-exports` hoặc `/v1/shipments` theo đúng thuật ngữ nghiệp vụ; phân biệt ID đơn chuẩn với mã tham chiếu; đặt tên trường và đơn vị rõ; dùng status code/mã lỗi có cấu trúc; công bố cơ chế idempotency và trạng thái xử lý; định nghĩa phiên bản và cách mở rộng schema. Sau đó kiểm tra lại bằng một kịch bản tích hợp end-to-end và các tình huống lỗi thực tế.

## Ghi nhớ

Một API dễ hiểu có **tài nguyên, dữ liệu và trạng thái được định nghĩa rõ**. Một API dễ dùng có **hành vi HTTP nhất quán, lỗi hữu ích, ví dụ đủ chạy và cơ chế bảo mật/độ tin cậy/hiệu năng phù hợp**. Một API dễ thay đổi có **danh tính ổn định, quy tắc tương thích, tài liệu cập nhật và kiểm tra hợp đồng trước phát hành**. Các yếu tố này kết hợp mới giúp API giữ được vai trò hợp đồng giao tiếp đáng tin cậy giữa những hệ thống có thể phát triển độc lập.
