# API hướng tài nguyên và API hướng thao tác

## 1. Hai cách đặt câu hỏi khi thiết kế giao diện API

Giả sử một hệ thống bán hàng muốn cho ứng dụng đối tác thực hiện ba việc: xem đơn hàng, cập nhật địa chỉ giao hàng và yêu cầu xác nhận đơn. Có ít nhất hai cách tổ chức API:

- **Hướng tài nguyên** (*resource-oriented API*): mô hình hóa những đối tượng có danh tính, trạng thái và vòng đời như `orders`, `shipments`, `reservations`; các thao tác giao tiếp xoay quanh chúng.
- **Hướng thao tác** (*operation-oriented API*): mô hình hóa những **hành động hoặc năng lực nghiệp vụ** mà hệ thống cung cấp, chẳng hạn `calculateShippingFee`, `confirmOrder` hoặc `reserveInventory`; bên gọi yêu cầu hệ thống thực hiện một hành động có tên rõ ràng.

Hai kiểu này giúp diễn đạt **hợp đồng giao tiếp giữa các hệ thống**, nhưng đặt trọng tâm vào những điều khác nhau. Chúng cũng không phải hai giao thức truyền thông riêng biệt: cả hai đều có thể dùng HTTP và JSON. Một API thực tế có thể kết hợp hai kiểu nếu quy tắc đặt tên, hành vi và lỗi được nhất quán.

| Câu hỏi thiết kế | Hướng tài nguyên | Hướng thao tác |
| --- | --- | --- |
| Đơn vị trung tâm là gì? | Tài nguyên có danh tính và trạng thái | Lệnh hoặc hành động nghiệp vụ |
| Bên gọi nghĩ theo cách nào? | “Tôi cần đọc/tạo/sửa/xóa tài nguyên nào?” | “Tôi muốn hệ thống làm việc gì?” |
| Hình thức HTTP thường gặp | `GET /orders/{id}`, `PATCH /orders/{id}`, `POST /orders` | `POST /orders/{id}:confirm`, `POST /operations/calculate-shipping` |
| Điểm cần mô tả rõ | Định danh, biểu diễn, quan hệ, vòng đời | Điều kiện thực hiện, tham số, hiệu ứng, kết quả |
| Rủi ro thiết kế | Ép quy trình nghiệp vụ phức tạp thành sửa một trường | Tạo quá nhiều endpoint hành động, khó thống nhất quy ước |

Không nên kết luận “hướng tài nguyên luôn tốt hơn” hoặc “hướng thao tác là API sai”. **Mô hình phù hợp phụ thuộc vào bản chất nghiệp vụ, cách bên tiêu thụ dùng hệ thống và những bảo đảm cần đưa vào hợp đồng.**

## 2. API hướng tài nguyên: biểu diễn những đối tượng ổn định

**Tài nguyên** là một khái niệm được API định danh để người dùng có thể tham chiếu và tương tác. Ví dụ: đơn hàng, mặt hàng, kiện giao, hồ sơ khách hàng hoặc yêu cầu hoàn tiền. Tài nguyên không nhất thiết tương ứng với một hàng trong cơ sở dữ liệu. Một tài nguyên có thể là kết quả tổng hợp từ nhiều bảng, nhiều dịch vụ hoặc một phép tính theo thời điểm.

Chẳng hạn, dịch vụ bán hàng công bố:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Một phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-5831-rev-7"

{
  "id": "ORD-5831",
  "status": "DRAFT",
  "items": [
    {"sku": "SKU-1024", "quantity": 2, "unitPrice": 150000}
  ],
  "currency": "VND",
  "shippingAddress": {
    "city": "Ho Chi Minh City",
    "country": "VN"
  },
  "revision": 7
}
```

Tài nguyên `/v1/orders/ORD-5831` có danh tính `ORD-5831`; biểu diễn JSON cho biết trạng thái hiện tại và dữ liệu mà bên gọi được phép thấy. Trong thực tế, API phải công bố rõ tiền tệ, đơn vị tiền, cách tính giá, trạng thái và quy tắc phân quyền. Những giá trị và đường dẫn ở đây chỉ nhằm minh họa.

### 2.1. Danh từ trong URI, ý nghĩa trong phương thức HTTP

Với API tài nguyên trên HTTP, cách tổ chức quen thuộc là URI đặt tên tài nguyên, còn **HTTP method thể hiện thao tác chung**:

| Phương thức | Ví dụ | Ý nghĩa thường dùng | Thuộc tính HTTP |
| --- | --- | --- | --- |
| `GET` | `GET /v1/orders/ORD-5831` | Đọc biểu diễn đơn hàng | Safe và idempotent |
| `POST` | `POST /v1/orders` | Gửi dữ liệu để tập hợp tài nguyên xử lý, thường dùng tạo đơn | Không mặc nhiên safe hoặc idempotent |
| `PUT` | `PUT /v1/orders/ORD-5831` | Tạo/thay thế trạng thái biểu diễn của tài nguyên đích theo hợp đồng | Idempotent về hiệu ứng dự kiến |
| `PATCH` | `PATCH /v1/orders/ORD-5831` | Áp dụng một tập thay đổi lên tài nguyên | Không mặc nhiên idempotent; phụ thuộc phép sửa |
| `DELETE` | `DELETE /v1/orders/ORD-5831` | Yêu cầu loại bỏ liên kết tài nguyên đích theo ngữ nghĩa dịch vụ | Idempotent về hiệu ứng dự kiến |

**Safe** nghĩa là bên gọi không yêu cầu một thay đổi trạng thái như hiệu ứng chủ đích của thao tác; server vẫn có thể ghi log hoặc thống kê. **Idempotent** nghĩa là tác động dự kiến của nhiều yêu cầu giống hệt nhau tương đương một yêu cầu, không có nghĩa HTTP status hoặc response luôn giống nhau. Ví dụ gọi `DELETE` lần đầu có thể trả `204` và lần sau `404`, trong khi tài nguyên vẫn đã bị loại bỏ như mong muốn.

Không nên dùng `GET /orders/ORD-5831/delete` để xóa đơn hoặc `GET /orders/ORD-5831/confirm` để xác nhận đơn. Các thao tác `GET` có thể được gọi lại bởi trình duyệt, cache hay hệ thống kiểm tra liên kết; dùng chúng để gây tác dụng phụ nghiệp vụ sẽ vi phạm ngữ nghĩa HTTP và tạo rủi ro.

### 2.2. Tập hợp, tài nguyên đơn và tài nguyên con

Một mô hình minh họa:

```text
/v1/orders                     - tập hợp đơn hàng
/v1/orders/ORD-5831            - một đơn hàng
/v1/orders/ORD-5831/items      - các dòng hàng của đơn
/v1/orders/ORD-5831/shipments  - các kiện giao liên quan
/v1/shipments/SHP-9027         - một kiện giao có danh tính riêng
```

Khi quan hệ sở hữu hữu ích cho bên gọi, URI lồng nhau có thể dễ hiểu. Tuy vậy, không nên lồng vô hạn kiểu `/customers/{id}/orders/{id}/items/{id}/...` nếu tài nguyên con đã có danh tính độc lập và có thể truy cập qua URI ngắn hơn. **URI mô tả cách bên ngoài tham chiếu dữ liệu**, không buộc phải phản chiếu cấu trúc bảng hoặc toàn bộ cây đối tượng bên trong.

Với `GET /v1/orders`, hợp đồng cần nêu cách lọc, sắp xếp, phân trang, giới hạn dữ liệu và quyền xem danh sách. Ví dụ:

```http
GET /v1/orders?status=DRAFT&limit=20&cursor=eyJpZCI6... HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

`cursor` là một giá trị opaque do server tạo; client không nên tự suy diễn cấu trúc hay thay đổi nội dung. Không được mặc định tất cả người có quyền đọc một đơn cũng có quyền liệt kê mọi đơn hàng.

### 2.3. Tạo và cập nhật tài nguyên

Ví dụ tạo đơn hàng:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: create-ORD-5831

{
  "clientOrderId": "SHOP-5831",
  "items": [{"sku": "SKU-1024", "quantity": 2}]
}
```

Một phản hồi phù hợp khi tạo thành công:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-5831
Content-Type: application/json

{
  "id": "ORD-5831",
  "status": "DRAFT"
}
```

`201 Created` cùng `Location` giúp bên gọi nhận diện tài nguyên mới. Header `Idempotency-Key` trong ví dụ là **cơ chế ứng dụng tự quy định**, không phải thuộc tính tự động của mọi request `POST`. Cần công bố phạm vi, thời hạn lưu khóa, xử lý payload khác nhau và cách trả lại kết quả khi retry.

Ví dụ thay đổi địa chỉ của đơn còn ở `DRAFT`:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-5831-rev-7"

{
  "shippingAddress": {
    "city": "Da Nang",
    "country": "VN"
  }
}
```

Ở đây `application/merge-patch+json` diễn tả JSON Merge Patch theo RFC 7396. Với Merge Patch, **các thuộc tính không xuất hiện trong patch được giữ nguyên**; giá trị `null` trong patch yêu cầu xóa thuộc tính tương ứng. Trong ví dụ, `city` được đổi thành `Da Nang` và `country` được đặt thành `VN`, còn các trường khác của `shippingAddress` (nếu có) vẫn giữ nguyên. Thiết kế thực tế cần công bố trường nào có thể sửa hoặc xóa và cách kiểm tra các trường bắt buộc để tránh thay đổi dữ liệu ngoài ý muốn.

`If-Match` buộc server chỉ áp dụng thay đổi nếu phiên bản tài nguyên còn khớp với ETag mà client đã đọc; nếu không khớp, server thông thường trả `412 Precondition Failed`. Đây là cách giảm nguy cơ một ứng dụng ghi đè thay đổi của ứng dụng khác. Để cơ chế này hữu ích, server phải thực thi điều kiện một cách nguyên tử tại điểm thay đổi trạng thái.

## 3. API hướng thao tác: diễn đạt trực tiếp năng lực nghiệp vụ

**API hướng thao tác** tổ chức giao diện quanh các hành động có tên như `confirmOrder`, `calculateShippingFee`, `issueRefund`, `reserveStock`. Cách mô hình này gần với ý tưởng **RPC (Remote Procedure Call)**: client gọi một thao tác có tham số và nhận kết quả, dù cách truyền tải có thể khác nhau. API hướng thao tác có thể dùng HTTP/JSON, gRPC hoặc giao thức khác; RPC là khái niệm về cách gọi, không đồng nghĩa với riêng một thư viện hay một đường dẫn.

Ví dụ một thao tác xác nhận đơn:

```http
POST /v1/order-operations/confirm HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: confirm-ORD-5831-once

{
  "orderId": "ORD-5831",
  "expectedRevision": 7
}
```

Phản hồi thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "revision": 8,
  "confirmedAt": "2026-11-27T09:30:00Z"
}
```

Thay vì nói “hãy sửa trường `status` thành `CONFIRMED`”, bên tiêu thụ nói rõ “hãy **xác nhận đơn**”. Phía cung cấp có thể kiểm tra quyền, địa chỉ, tình trạng hàng, hạn thanh toán và các bất biến nghiệp vụ trước khi thay đổi trạng thái. Hợp đồng cần làm rõ kết quả khi đơn đã xác nhận, bị hủy, không đủ hàng hoặc có request xác nhận đến đồng thời.

### 3.1. Đặt tên thao tác rõ mục đích

Một số cách biểu diễn thường gặp:

| Hình thức | Ví dụ | Ghi chú |
| --- | --- | --- |
| Thao tác đặt trong đường dẫn | `POST /v1/orders/ORD-5831:confirm` | Nhấn mạnh hành động trên đơn cụ thể; `:confirm` chỉ là quy ước URI của API, không phải cú pháp đặc biệt được HTTP định nghĩa |
| Endpoint hành động độc lập | `POST /v1/order-operations/confirm` | Tham số `orderId` nằm trong body; phù hợp giao diện RPC qua HTTP |
| Tài nguyên thể hiện yêu cầu thực hiện | `POST /v1/order-confirmations` | Một lựa chọn hướng tài nguyên nếu “lượt xác nhận” có danh tính, trạng thái hoặc cần theo dõi riêng |

Ba cách có thể phục vụ cùng một nhu cầu nhưng làm nổi bật những đối tượng khác nhau. Tránh tạo nhiều cách tương đương mà không có lý do, vì bên tiêu thụ khó biết phương thức nào là hợp đồng chính thức.

### 3.2. Hợp đồng của một hành động cần gì?

Đối với `confirmOrder`, một hợp đồng đủ dùng cần mô tả:

- **Đầu vào:** mã đơn, kỳ vọng phiên bản, thông tin xác thực và khóa chống trùng nếu có.
- **Tiền điều kiện:** đơn tồn tại và thuộc phạm vi quyền gọi; trạng thái cho phép xác nhận; dữ liệu đơn đầy đủ; những điều kiện thanh toán/tồn kho được đáp ứng.
- **Hiệu ứng khi thành công:** đơn chuyển sang trạng thái đã xác nhận, thời điểm và revision được ghi nhận; việc gửi sự kiện hay kích hoạt nghiệp vụ phụ thuộc phải có quy tắc rõ.
- **Khi thất bại:** hệ thống có tạo một phần tác dụng phụ hay không, mã lỗi và khả năng thử lại; nếu cần bù trừ, cơ chế nào được công bố.
- **Khi gọi lặp:** thao tác có idempotent về nghiệp vụ không; khóa chống trùng được dùng thế nào, trong bao lâu; phản hồi khi đơn đã xác nhận là gì.
- **Hiệu năng và độ tin cậy:** timeout, giới hạn tần suất, xử lý đồng bộ hay bất đồng bộ, cách quan sát tiến độ.

Các điểm này là **hợp đồng hành vi**. Một endpoint hành động mang tên rõ nhưng thiếu quy tắc về kết quả và retry vẫn rất khó tích hợp an toàn.

### 3.3. Thao tác chỉ tính toán và thao tác làm thay đổi trạng thái

Không phải mọi hành động đều tạo tác dụng phụ. Ví dụ `calculateShippingFee` có thể chỉ tính báo giá vận chuyển mà không đặt dịch vụ hay phát sinh thanh toán. Vì đầu vào phức tạp, một API có thể biểu diễn thao tác tính toán bằng `POST /v1/shipping-operations/calculate-fee`, body chứa địa chỉ và danh sách kiện.

Tuy nhiên, **HTTP `POST` không mặc nhiên có tính safe hay idempotent**, kể cả khi một thao tác nghiệp vụ được thiết kế để chỉ tính toán. Nếu hợp đồng cam kết không làm thay đổi trạng thái nghiệp vụ và trả kết quả có thể tính lại an toàn, cần ghi rõ. Dùng `POST` cho truy vấn cũng có hệ quả về cách dùng cache HTTP và công cụ trung gian; không nên giả định nó được cache tự động như `GET`.

Nếu kết quả tính toán có thể tham chiếu và được sử dụng về sau, có thể xem báo giá như một tài nguyên `/v1/shipping-quotes/{id}`. Việc chuyển từ thao tác thuần sang tài nguyên có danh tính nên dựa trên nhu cầu nghiệp vụ, không chỉ để tuân theo một kiểu đặt URL.

## 4. Cùng một nghiệp vụ dưới hai góc nhìn

Xét chuỗi “tạo đơn → xác nhận đơn → theo dõi giao hàng”.

```mermaid
flowchart LR
    subgraph R["Cách hướng tài nguyên"]
        R1["POST /orders"] --> R2["GET /orders/{id}"]
        R2 --> R3["POST /order-confirmations"]
        R3 --> R4["GET /shipments/{id}"]
    end
    subgraph O["Cách hướng thao tác"]
        O1["POST /operations/create-order"] --> O2["POST /operations/get-order"]
        O2 --> O3["POST /operations/confirm-order"]
        O3 --> O4["POST /operations/track-shipment"]
    end
```

Hai luồng là **sơ đồ đối chiếu hình thức**, không hàm ý mọi RPC HTTP bắt buộc dùng `POST` cho thao tác đọc, hoặc mọi API tài nguyên phải tạo thêm tài nguyên xác nhận. Một thiết kế thực tế có thể đọc đơn bằng `GET`, nhưng dùng hành động `POST /orders/{id}:confirm` khi xác nhận cần kiểm tra nhiều điều kiện nghiệp vụ.

### 4.1. Khi nào “cập nhật trạng thái” chưa đủ?

Giả sử một ứng dụng gửi:

```http
PATCH /v1/orders/ORD-5831 HTTP/1.1
Content-Type: application/merge-patch+json

{"status": "CONFIRMED"}
```

Hình thức này **có thể hợp lệ** nếu hợp đồng cho phép client yêu cầu chuyển trạng thái và server kiểm tra đầy đủ điều kiện nghiệp vụ. Nhưng nó dễ gợi nhầm rằng `status` chỉ là một trường có thể sửa tự do. Khi xác nhận đơn làm phát sinh hàng loạt cam kết (giữ tồn, tính phí, kích hoạt giao hàng), một hành động có tên thường giúp diễn tả **ý định** tốt hơn.

Vì vậy, lựa chọn không chỉ nằm ở “URI có danh từ hay động từ”, mà ở **client được phép yêu cầu trạng thái đích hay yêu cầu một năng lực nghiệp vụ có điều kiện**. Bên cung cấp vẫn phải bảo vệ bất biến trong cả hai cách.

### 4.2. Nếu xác nhận kéo dài, mô hình hóa kết quả ra sao?

Giả sử việc xác nhận đòi hỏi liên lạc với hệ thống thanh toán và kho, có thể mất nhiều thời gian. Có hai lựa chọn hợp đồng thường gặp:

1. **Đồng bộ:** API chỉ trả thành công sau khi kết quả xác nhận đã rõ. Bên gọi phải có timeout phù hợp; timeout không chứng minh giao dịch chưa xảy ra.
2. **Bất đồng bộ:** API tiếp nhận một yêu cầu và trả `202 Accepted`, kèm URI tài nguyên tiến độ để client tra cứu. `202` chỉ khẳng định đã tiếp nhận xử lý, **chưa cam kết nghiệp vụ đã hoàn tất**.

Ví dụ cho mô hình bất đồng bộ:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-7781
Content-Type: application/json

{
  "operationId": "OP-7781",
  "status": "PENDING"
}
```

Sau đó client có thể gọi `GET /v1/operations/OP-7781`. Endpoint yêu cầu hành động và endpoint đọc tiến độ là hai khái niệm khác nhau; **hoàn toàn có thể kết hợp hướng thao tác để khởi chạy công việc và hướng tài nguyên để theo dõi nó**. Cần công bố quy tắc hết hạn, trạng thái lỗi, retry, phân quyền, thời hạn lưu kết quả và liệu công việc có thể hủy hay không.

## 5. So sánh cách xử lý HTTP, lỗi và khả năng tương thích

### 5.1. Sự khác biệt về HTTP method có tác động thật

| Nhu cầu | Hướng tài nguyên phổ biến | Hướng thao tác phổ biến | Điều cần kiểm tra |
| --- | --- | --- | --- |
| Đọc dữ liệu | `GET /products/{id}` | `POST /operations/get-product` hoặc RPC read | `GET` có ngữ nghĩa safe/idempotent và cách hỗ trợ cache chuẩn hơn |
| Tạo đối tượng | `POST /orders` | `POST /operations/create-order` | Thông báo ID và cách đối chiếu khi mất phản hồi |
| Thay đổi một phần | `PATCH /orders/{id}` | `POST /operations/update-shipping-address` | Kiểu patch, tiền điều kiện, xung đột đồng thời |
| Kích hoạt nghiệp vụ | `POST /order-confirmations` | `POST /orders/{id}:confirm` | Kết quả nghiệp vụ, idempotency, tác dụng phụ |
| Công việc chạy lâu | `POST /jobs` rồi `GET /jobs/{id}` | `POST /operations/rebuild-index` rồi tra cứu operation | Phân biệt đã nhận yêu cầu với đã hoàn tất |
| Thao tác hàng loạt | `POST /batch-jobs` hoặc tài nguyên lô | `POST /operations/approve-orders` | Kết quả một phần, giới hạn lô, retry, idempotency |

Khi dùng HTTP, **đừng bỏ qua ngữ nghĩa HTTP chỉ vì API hướng thao tác**. Một endpoint lệnh có thể dùng `POST`, nhưng vẫn nên dùng mã trạng thái có ý nghĩa, `Content-Type`, kiểm soát xác thực và quy tắc về tính nhất quán.

### 5.2. Phân biệt lỗi hình dạng với lỗi nghiệp vụ

Một hợp đồng ví dụ cho `confirmOrder`:

| Tình huống | HTTP gợi ý | Ý nghĩa |
| --- | --- | --- |
| JSON sai, trường bắt buộc thiếu | `400 Bad Request` | Yêu cầu không hợp lệ |
| Thiếu hoặc sai credential | `401 Unauthorized` | Chưa có xác thực hợp lệ |
| Client không có quyền xác nhận đơn này | `403 Forbidden` | Không được thực hiện thao tác |
| Đơn không tồn tại theo chính sách truy cập | `404 Not Found` | Không tìm thấy hoặc cố ý không tiết lộ tài nguyên |
| Đơn đã bị hủy, không thể xác nhận | `409 Conflict` | Trạng thái hiện tại mâu thuẫn với lệnh |
| `If-Match` không khớp ETag | `412 Precondition Failed` | Dữ liệu đã thay đổi kể từ lúc đọc |
| Quá giới hạn yêu cầu | `429 Too Many Requests` | Phải tuân thủ chính sách chờ/thử lại |
| Dịch vụ phụ thuộc tạm không khả dụng | `503 Service Unavailable` | Có thể cân nhắc thử lại an toàn |

Mã lỗi có cấu trúc nên giúp consumer phân biệt trường hợp, ví dụ `ORDER_CANCELLED` và `INSUFFICIENT_STOCK` có thể cùng thuộc nhóm lỗi trạng thái nhưng dẫn tới xử lý khác nhau. Không nên gắn tất cả lỗi nghiệp vụ vào `200` rồi yêu cầu phía gọi tự đoán từ một chuỗi `message`; nếu thiết kế như vậy, hợp đồng phải cực kỳ rõ ràng và chấp nhận những hệ quả về giám sát và trung gian HTTP.

### 5.3. Sự thay đổi được xem là phá vỡ hợp đồng ở cả hai kiểu

API hướng tài nguyên có thể bị phá vỡ khi xóa trường bắt buộc, đổi đơn vị tiền, thay cấu trúc URI, đổi ý nghĩa `PATCH` hoặc thay quy tắc cache. API hướng thao tác có thể bị phá vỡ khi đổi tên operation, thêm tham số bắt buộc, đổi ý nghĩa “thành công”, loại bỏ trạng thái hoặc thay quy tắc retry.

Hai bên cần thống nhất khả năng bỏ qua trường response chưa biết, cách mở rộng enum, quy tắc versioning và lịch ngừng phiên bản cũ. **Thêm `/v2` hoặc tên operation mới không tự bảo đảm tương thích**; phải xác định consumer nào bị ảnh hưởng và cách di trú.

## 6. Cách lựa chọn kiểu API theo nhu cầu tích hợp

Thay vì tranh luận chung “REST hay RPC”, hãy khảo sát cách hệ thống được sử dụng. Các câu hỏi sau đưa đến những quyết định có thể kiểm chứng:

| Dấu hiệu nhu cầu | Nghiêng về | Lý do |
| --- | --- | --- |
| Có đối tượng có danh tính, vòng đời và nhiều client cần đọc/cập nhật | Hướng tài nguyên | URI, biểu diễn, tìm kiếm, liên kết và HTTP method dễ chuẩn hóa |
| Client cần duyệt danh sách, lọc, phân trang hoặc cache kết quả | Hướng tài nguyên | Thích hợp thiết kế các collection và đọc bằng `GET` |
| Nghiệp vụ là một lệnh nhiều bước có điều kiện và tác dụng phụ đặc thù | Hướng thao tác hoặc tài nguyên yêu cầu lệnh | Nêu ý định và tiền/hậu điều kiện rõ hơn |
| Kết quả là một thực thể cần tra cứu, kiểm toán hoặc có trạng thái lâu dài | Tài nguyên, kể cả khi được tạo bằng lệnh | ID và trạng thái độc lập giúp quản lý vòng đời |
| Giao tiếp chủ yếu là các phép tính/gọi hàm với tham số rõ | Hướng thao tác | Đơn giản nếu không có thực thể cần quản lý |
| Có nhiều hệ thống sử dụng API lâu dài | Chọn kiểu nào cũng cần chuẩn hợp đồng | Versioning, schema, lỗi, bảo mật và giám sát quan trọng hơn hình dạng URL |

### 6.1. Chọn theo một chuỗi quyết định

```mermaid
flowchart TD
    A["Nhu cầu tích hợp mới"] --> B{"Có đối tượng có ID và vòng đời mà client cần tham chiếu?"}
    B -->|Có| C["Thiết kế tài nguyên và biểu diễn của nó"]
    B -->|Không| D["Mô tả thao tác và đầu vào/đầu ra"]
    C --> E{"Thao tác có nghiệp vụ phức tạp hoặc chạy lâu?"}
    E -->|Không| F["Dùng các method HTTP phù hợp và kiểm tra bất biến"]
    E -->|Có| G["Cân nhắc hành động có tên hoặc tài nguyên job/command"]
    D --> G
    F --> H["Công bố hợp đồng lỗi, quyền, retry và phiên bản"]
    G --> H
```

Sơ đồ là công cụ định hướng, không phải thuật toán bắt buộc. Một đơn hàng là tài nguyên, nhưng nghiệp vụ “xác nhận đơn” vẫn có thể được mô tả như một lệnh; một phép tính báo giá có thể thành tài nguyên báo giá nếu cần lưu vết.

### 6.2. Ba phương án cho một tình huống thực tế

Nhu cầu: người mua yêu cầu hoàn tiền.

**Phương án A – thay trạng thái đơn**: `PATCH /orders/{id}` với `status: REFUNDED`. Cách này dễ dẫn tới hiểu nhầm rằng client được quyền tuyên bố hoàn tiền hoàn tất, trong khi thanh toán có thể mất thời gian hoặc bị từ chối. Cần kiểm soát nghiêm ngặt nếu vẫn sử dụng.

**Phương án B – gọi hành động**: `POST /orders/{id}:request-refund`, body có số tiền, lý do, khóa chống trùng. Cách này nói rõ client chỉ **yêu cầu** xử lý, nhưng phải công bố cách biết tiến độ và kết quả.

**Phương án C – tạo tài nguyên yêu cầu hoàn tiền**: `POST /refund-requests`, response `201` hoặc `202` tùy hợp đồng, trả về `refundRequestId` để tra cứu trạng thái. Cách này đặc biệt hữu ích nếu quy trình hoàn tiền nhiều bước, cần audit, khiếu nại hoặc xử lý bất đồng bộ.

Lựa chọn dựa trên việc bên gọi cần **đổi trạng thái của một đối tượng đã có**, **kích hoạt một năng lực**, hay **theo dõi một yêu cầu mới có vòng đời riêng**. Trong hệ thống lớn, phương án B và C cũng có thể kết hợp: lệnh tạo tài nguyên yêu cầu xử lý và phản hồi bằng ID.

## 7. Những điểm chung bắt buộc để API đáng tin cậy

### 7.1. Bảo mật và quyền truy cập

Với API đọc tài nguyên, biết `orderId` không đồng nghĩa có quyền xem đơn; cần kiểm tra quyền **trên chính tài nguyên**. Với API hành động, có quyền đọc đơn không có nghĩa được xác nhận, hủy hoặc hoàn tiền. Server phải kiểm tra cả **danh tính, quyền đối với tài nguyên và quyền thực hiện hành động**.

Ví dụ một token có scope `orders:read` chỉ đủ xem những đơn được phép. Thao tác xác nhận có thể cần `orders:confirm` và điều kiện đơn thuộc đơn vị của người gọi. Dù API theo kiểu nào, cần hạn chế dữ liệu nhạy cảm trong response, dùng TLS cho đường truyền, tránh đưa token vào log và thông báo lỗi.

### 7.2. Retry, concurrency và tính nhất quán

Một request `POST` tạo đơn hoặc thực hiện lệnh có thể đã được server xử lý dù client không nhận phản hồi. Hợp đồng cần quy định **idempotency key** hoặc cơ chế tra cứu/đối chiếu kết quả trước khi retry để tránh tạo đơn hoặc hoàn tiền trùng.

Với tài nguyên bị nhiều bên chỉnh sửa, ETag/`If-Match` hoặc một cơ chế optimistic concurrency khác giúp tránh cập nhật chồng nhau. Với thao tác nghiệp vụ nhiều bước, cần nêu rõ trạng thái trung gian, khi nào được xem hoàn tất và cách xử lý sai lệch. Không nên hiểu HTTP `200` tự động bảo đảm mọi dịch vụ phụ thuộc đều đã hoàn thành nếu hợp đồng có mô hình xử lý bất đồng bộ.

### 7.3. Hiệu năng và khả năng vận hành

API đọc tài nguyên có thể tận dụng cache và phân trang khi dữ liệu phù hợp. API thao tác thường yêu cầu giới hạn thời gian xử lý, quota và cách theo dõi việc chạy lâu. Hai loại đều cần kiểm soát payload, độ trễ, rate limit, tracing và mã lỗi ổn định. Một giao diện URL đẹp không tự giải quyết vấn đề hiệu năng nếu backend phải gọi nhiều dịch vụ và có thể thất bại một phần.

## 8. Lỗi thiết kế dễ gặp

| Lỗi | Vì sao gây khó tích hợp | Hướng cải thiện |
| --- | --- | --- |
| `GET /orders/{id}/cancel` có tác dụng hủy đơn | Vi phạm ngữ nghĩa safe của `GET`, dễ xảy ra tác dụng phụ ngoài ý muốn | Dùng thao tác làm thay đổi trạng thái bằng method phù hợp và công bố kết quả |
| Mọi endpoint đều có dạng `POST /execute` với body `{"action":"..."}` | Khó biết thao tác nào được hỗ trợ, quyền và schema không rõ | Đặt tên operation/tài nguyên rõ ràng, công bố riêng hợp đồng |
| Dùng `PATCH` thay mọi hành động nghiệp vụ | Client có thể tưởng được sửa tùy ý các trạng thái có điều kiện | Phân biệt thuộc tính có thể sửa với lệnh nghiệp vụ cần kiểm tra |
| Dùng tên tài nguyên trùng một bảng cơ sở dữ liệu nội bộ | Client vô tình phụ thuộc chi tiết triển khai | Mô hình hóa tài nguyên theo nhu cầu ngoài hệ thống |
| Lệnh tạo đơn/hoàn tiền không có cơ chế retry an toàn | Timeout dễ tạo thao tác trùng | Thiết kế idempotency, tra cứu kết quả và ghi rõ thời hạn |
| Lệnh chạy lâu chỉ trả `200` với “đang xử lý” mơ hồ | Không rõ đã xong hay chưa, khó điều tra lỗi | Trả mã phù hợp, ID operation/job và mô hình trạng thái |
| Không kiểm tra quyền theo order/operation | Bên gọi có thể truy cập đơn của người khác hoặc thực hiện hành động vượt quyền | Kiểm tra quyền theo đối tượng và loại hành động |

## 9. Bài tập thiết kế

Một nền tảng đặt phòng có các nhu cầu: xem phòng trống, đặt phòng, đổi ngày nhận phòng trước hạn quy định và yêu cầu hoàn tiền khi hủy.

**Yêu cầu 1: Xem phòng trống theo ngày.** Hãy thử thiết kế `GET /rooms/availability?from=...&to=...` hoặc một endpoint truy vấn báo giá. Cần làm rõ khoảng thời gian, múi giờ, số lượng khách, tính tươi dữ liệu và liệu thông tin còn trống có tạo ra một cam kết giữ chỗ hay không.

**Yêu cầu 2: Tạo đặt phòng.** Có thể thiết kế `POST /reservations` trả ID mới. Hợp đồng phải có ngữ nghĩa giá, điều kiện tạo thành công, lỗi hết phòng và xử lý khi bên gọi timeout.

**Yêu cầu 3: Đổi ngày nhận phòng.** Có thể dùng `PATCH /reservations/{id}` nếu chỉ thay dữ liệu theo quy tắc; hoặc `POST /reservations/{id}:reschedule` nếu cần kiểm tra lại tồn phòng, giá và điều kiện đổi. Cả hai phải công bố tiền điều kiện, kết quả và xử lý đồng thời.

**Yêu cầu 4: Hoàn tiền.** Có thể chọn `POST /refund-requests` để tạo yêu cầu có trạng thái theo dõi, hoặc lệnh yêu cầu hoàn tiền với endpoint tra cứu kết quả. Không nên trực tiếp cho client ghi `paymentStatus: REFUNDED` khi phía thanh toán chưa xác nhận.

Tự kiểm tra thiết kế của mình bằng bốn câu hỏi: **bên gọi đang tham chiếu tài nguyên hay kích hoạt nghiệp vụ; kết quả được xem là hoàn tất khi nào; thử lại có an toàn không; danh tính này có quyền trên đúng đối tượng và hành động không?**

## 10. Danh sách kiểm tra trước khi công bố

1. **Ranh giới nghiệp vụ:** đặt tên được đối tượng hoặc hành động mà API thực sự cung cấp; không để bên gọi phụ thuộc cấu trúc cơ sở dữ liệu nội bộ.
2. **Giao diện:** URI, method, schema, HTTP status, định dạng lỗi và những ví dụ thành công/thất bại thống nhất với kiểu đã chọn.
3. **Ngữ nghĩa:** ý nghĩa trường, trạng thái, đơn vị đo, quy tắc tính và điều kiện thành công được mô tả rõ.
4. **Hành vi:** nêu tác dụng phụ, đồng bộ/bất đồng bộ, retry, idempotency và điều kiện xử lý request trùng hoặc đồng thời.
5. **Bảo mật:** xác thực, quyền trên tài nguyên, quyền thao tác và phạm vi dữ liệu trao đổi được kiểm tra ở phía server.
6. **Độ tin cậy và hiệu năng:** timeout, giới hạn tải, phân trang/cache nếu phù hợp, quan sát sự cố và cách đối chiếu trạng thái.
7. **Phiên bản và tương thích:** quy tắc mở rộng schema, thay đổi ý nghĩa hành vi và kế hoạch chuyển đổi được công bố cho bên tiêu thụ.

**API hướng tài nguyên** đặc biệt hữu ích khi hệ thống muốn công bố các đối tượng có danh tính, biểu diễn và vòng đời để nhiều bên sử dụng. **API hướng thao tác** hữu ích khi bên gọi cần yêu cầu một năng lực nghiệp vụ có ý nghĩa và điều kiện riêng. Một thiết kế tích hợp tốt có thể kết hợp cả hai, miễn là phía gọi biết chính xác **cần gửi gì, điều gì sẽ xảy ra, kết quả có ý nghĩa gì và điều kiện nào mình được phép dựa vào**.
