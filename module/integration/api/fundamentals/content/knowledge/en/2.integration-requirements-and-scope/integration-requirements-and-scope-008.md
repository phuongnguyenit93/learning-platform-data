# Chọn mức độ chi tiết của API theo tác vụ thực tế của bên gọi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **mức độ chi tiết (granularity)** của API và vì sao số lượng endpoint, số lần gọi mạng và phạm vi dữ liệu trả về ảnh hưởng đến trải nghiệm tích hợp.
- Phân biệt API **quá nhỏ**, **quá lớn** và API được thiết kế theo một **tác vụ có ý nghĩa đối với bên gọi**.
- Từ một hành trình sử dụng thực tế, xác định dữ liệu cần thiết, ranh giới thao tác, độ trễ, tính nhất quán và phân quyền trước khi quyết định thiết kế endpoint.
- Cân nhắc giữa API theo tài nguyên, API theo tác vụ, tổng hợp dữ liệu, batch, phân trang và xử lý bất đồng bộ.
- Đánh giá thiết kế theo khả năng mở rộng, bảo mật, độ tin cậy, thay đổi hợp đồng và chi phí vận hành.

## 1. Mức độ chi tiết của API là gì?

Trong thiết kế tích hợp, **mức độ chi tiết của API** là cách chia các khả năng nghiệp vụ và dữ liệu thành những đơn vị tương tác mà bên gọi sử dụng. Mỗi đơn vị có thể là một request–response, một phương thức RPC, hoặc một thao tác gửi công việc rồi nhận kết quả về sau. Một API quá chi tiết khiến bên gọi phải ghép nhiều lời gọi nhỏ; một API quá thô gom nhiều trách nhiệm hoặc trả dữ liệu dư thừa.

Ví dụ, khách hàng mở màn hình **chi tiết đơn hàng**. Màn hình cần mã đơn, trạng thái, các mặt hàng, tổng tiền và thông tin giao hàng. Người dùng không quan tâm các trường này nằm trong bao nhiêu bảng dữ liệu hoặc bao nhiêu dịch vụ. Nếu API bắt client gọi riêng `getOrderStatus()`, `getOrderItems()`, `getShippingAddress()`, `getShipmentState()` và `getOrderTotals()` rồi tự ghép, chính sách ranh giới dữ liệu của server đã bị đẩy sang client.

Ở chiều ngược lại, nếu `GET /v1/customers/{id}/everything` luôn trả toàn bộ đơn hàng, mọi giao dịch, lịch sử truy cập, hồ sơ rủi ro và thông tin kho, màn hình đơn hàng phải tải nhiều dữ liệu không cần thiết và có nguy cơ lộ thông tin. API phù hợp có thể là **một phản hồi chi tiết đơn hàng với những trường cần cho tác vụ**, còn dữ liệu bổ sung truy cập qua các tài nguyên hoặc thao tác riêng.

### 1.1. Hợp đồng API phải bắt đầu từ nhu cầu bên gọi

Một **hợp đồng giao tiếp** tốt trả lời được:

1. **Ai gọi?** Ứng dụng nội bộ, đối tác, ứng dụng di động hay dịch vụ khác? Người gọi có những quyền nào?
2. **Họ muốn hoàn thành việc gì?** Xem danh sách, tra cứu chi tiết, xác nhận thanh toán, giữ tồn kho hay gửi yêu cầu xử lý?
3. **Kết quả nào là đủ?** Những trường nào bắt buộc ngay, những trường nào chỉ để mở rộng?
4. **Khi nào cần kết quả?** Có deadline tương tác không? Có thể cho phép công việc hoàn tất sau không?
5. **Nếu một phần thất bại thì sao?** Có chấp nhận dữ liệu một phần hoặc dữ liệu cache không? Có cần tính nguyên tử của thao tác?
6. **Quyền sở hữu dữ liệu ở đâu?** Nguồn dữ liệu nào có thẩm quyền xác nhận sự thật nghiệp vụ?

Mức độ chi tiết là quyết định **về ranh giới hợp đồng**, không đơn thuần là đặt một URL dài hay ngắn. Hai API có cùng số lượng endpoint vẫn có thể rất khác nhau về số request cần để hoàn thành tác vụ.

## 2. Ba mức độ chi tiết nhìn qua cùng một tác vụ

Giả sử ứng dụng chăm sóc khách hàng phải mở hồ sơ đơn hàng `ord_2048`, hiển thị trạng thái, tổng tiền, sản phẩm đã mua và thời gian giao dự kiến.

### 2.1. API quá chi tiết: nhiều lời gọi cho một tác vụ

```http
GET /v1/orders/ord_2048/status
GET /v1/orders/ord_2048/total
GET /v1/orders/ord_2048/items
GET /v1/orders/ord_2048/shipment
GET /v1/orders/ord_2048/customer
```

Điều bất tiện có thể xảy ra:

- Client phải điều phối nhiều request; nếu gọi tuần tự, độ trễ cộng dồn.
- Client phải tự ghép thông tin và xử lý khi vài request thất bại.
- Hai lần đọc diễn ra tại những thời điểm khác nhau có thể nhìn thấy các trạng thái không đồng nhất, ví dụ trạng thái đơn đã cập nhật nhưng dữ liệu giao hàng còn cũ.
- Việc thay đổi sơ đồ lưu trữ bên trong có thể buộc nhiều client phải sửa logic ghép dữ liệu.

**Không phải mọi API nhỏ đều sai.** Endpoint nhỏ hữu ích khi nó đáp ứng một tác vụ độc lập, dùng lại được hoặc có quyền truy cập, tần suất thay đổi và chính sách cache khác nhau. Vấn đề nằm ở **chi phí để hoàn thành tác vụ thực tế**.

### 2.2. API phù hợp tác vụ: đủ dữ liệu và đúng phạm vi

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_2048",
  "status": "shipped",
  "total": {"amount": 425000, "currency": "VND"},
  "items": [
    {"sku": "BOOK-01", "name": "Sach API", "quantity": 1,
     "lineTotal": {"amount": 425000, "currency": "VND"}}
  ],
  "shipment": {
    "status": "in_transit",
    "estimatedDeliveryDate": "2026-12-02"
  }
}
```

Đây là **ví dụ minh họa**. API cung cấp đủ thông tin để client hoàn thành một màn hình thông dụng trong một lần gọi, đồng thời không tiết lộ các trường nội bộ như giá vốn, điểm đánh giá rủi ro hoặc token của nhà vận chuyển. Độ lớn response, số mặt hàng tối đa và dữ liệu giao hàng cần được giới hạn bằng hợp đồng rõ ràng.

### 2.3. API quá thô: “lấy mọi thứ” hoặc “làm mọi việc”

Ví dụ một `GET /v1/customers/{id}/full-history` luôn trả hàng nghìn đơn và toàn bộ chi tiết liên quan để phục vụ một màn hình chỉ cần đơn mới nhất. Cách này dẫn đến payload lớn, lãng phí băng thông, khó phân trang, khó phân quyền theo trường và làm response phụ thuộc vào nhiều hệ thống.

Một dạng khác là endpoint “siêu thao tác” vừa thay đổi đơn hàng, trừ kho, thanh toán, đặt vận chuyển và gửi email, nhưng không công bố rõ ranh giới giao dịch hoặc trạng thái khi một bước lỗi. Gom các thao tác không đồng nghĩa với việc tất cả đều **thành công nguyên tử**.

| Góc nhìn | Quá chi tiết | Phù hợp tác vụ | Quá thô |
| --- | --- | --- | --- |
| **Số request cho một việc** | Có thể rất nhiều | Đủ ít để hoàn thành công việc | Ít, nhưng một request có thể làm nhiều việc không cần thiết |
| **Payload** | Nhỏ từng request, tổng chi phí header/kết nối cao | Những trường cần thiết, có giới hạn | Dễ chứa dữ liệu dư thừa hoặc nhạy cảm |
| **Bên gọi** | Phải tự ghép trạng thái và nghiệp vụ | Sử dụng hợp đồng có ý nghĩa | Bị buộc phụ thuộc vào nhiều trường/trách nhiệm |
| **Tiến hóa hợp đồng** | Nhiều điểm tích hợp nhỏ | Ranh giới ổn định theo nhu cầu | Một thay đổi có thể tác động nhiều consumer |
| **Lỗi và độ tin cậy** | Nhiều chỗ có thể lỗi khi ghép | Phạm vi lỗi có thể giải thích | Dễ bị ảnh hưởng bởi mọi phụ thuộc mà request bao gồm |

## 3. Thu thập nhu cầu trước khi chọn endpoint

Để thiết kế mức độ chi tiết, hãy bắt đầu bằng **hành trình bên gọi (consumer journey)**. Một màn hình hoặc một quy trình nghiệp vụ có thể là điểm khởi đầu tốt, nhưng không nhất thiết mỗi màn hình phải có một endpoint riêng: cần tìm những tác vụ **ổn định và dùng chung**.

### 3.1. Lập bảng tác vụ và dữ liệu

Ví dụ một hệ thống bán hàng có các nhu cầu:

| Consumer và tác vụ | Dữ liệu cần ngay | Dữ liệu có thể trì hoãn | Ràng buộc |
| --- | --- | --- | --- |
| **Mobile:** mở danh sách 20 đơn gần nhất | Mã, thời gian, tổng tiền, trạng thái mỗi đơn | Chi tiết mặt hàng, lịch sử vận chuyển | Một trang dữ liệu nhỏ; quyền chỉ xem đơn của chủ tài khoản |
| **Mobile:** mở một đơn | Mặt hàng, giá, tổng tiền, trạng thái, tóm tắt giao hàng | Toàn bộ sự kiện quét vận đơn | Đọc dữ liệu đúng quyền; phản hồi nhanh |
| **Nhân viên CSKH:** tra cứu lịch sử giao hàng | Sự kiện vận chuyển theo thời gian | Dữ liệu hóa đơn và thanh toán | Có quyền nghiệp vụ; phân trang nếu nhiều sự kiện |
| **Dịch vụ kho:** giữ hàng cho đơn | Mã đơn, SKU, số lượng; kết quả giữ hàng | Thông tin giao diện/khách hàng | Xử lý cạnh tranh, idempotency và hết hạn giữ hàng |
| **Đối tác vận chuyển:** cập nhật trạng thái | Mã lô hàng được gán và trạng thái mới | Giá vốn, điểm rủi ro đơn hàng | Phân quyền đối tác; xác thực webhook/callback nếu có |

Từ bảng có thể suy ra các **hình dạng hợp đồng** khác nhau: danh sách trả bản tóm tắt, chi tiết một đơn trả các trường cần cho tác vụ, lịch sử sự kiện là tài nguyên có phân trang, còn giữ hàng là thao tác có tác dụng phụ được kiểm soát.

### 3.2. Bổ sung ràng buộc định lượng và nghiệp vụ

Trước khi gom hoặc tách request, cần xác định:

- **Cardinality:** một đơn tối đa bao nhiêu dòng hàng; một khách có thể có bao nhiêu đơn; một batch được phép chứa bao nhiêu mã?
- **Mức sử dụng:** tần suất request, số consumer, kích thước payload, tải cao điểm và phân phối độ trễ p50/p95/p99.
- **Độ mới dữ liệu:** có thể dùng cache 30 giây hay phải đọc trạng thái giữ hàng chính xác tại lúc quyết định?
- **Tính nhất quán:** trường nào phải phản ánh cùng một trạng thái nghiệp vụ? Có cần snapshot hoặc transaction ở một nguồn dữ liệu?
- **Ranh giới quyền:** trường nào chỉ dành cho nhân viên, đối tác hay chủ tài khoản?
- **Phụ thuộc:** thao tác sử dụng dữ liệu thuộc hệ thống nào? Có thể trả kết quả một phần khi phụ thuộc đó không sẵn sàng không?
- **Khả năng tiến hóa:** consumer nào phải triển khai theo lịch riêng; thay đổi nào cần thông báo trước?

Hợp đồng API là **cam kết về ý nghĩa dữ liệu và hành vi**, không phải bản sao bảng database. Những câu hỏi trên giúp tránh cả việc phơi cấu trúc lưu trữ lẫn việc gom quá mức.

## 4. Thiết kế read API: tóm tắt, chi tiết, dữ liệu mở rộng

Một mẫu hữu ích cho nhiều hệ thống là phân biệt **danh sách tóm tắt**, **chi tiết một tài nguyên** và **dữ liệu mở rộng có nhu cầu riêng**.

### 4.1. Danh sách: chỉ trả đủ trường để chọn mục

```http
GET /v1/orders?status=shipped&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "items": [
    {
      "id": "ord_2048",
      "createdAt": "2026-11-26T08:15:00Z",
      "status": "shipped",
      "total": {"amount": 425000, "currency": "VND"}
    },
    {
      "id": "ord_2047",
      "createdAt": "2026-11-25T09:00:00Z",
      "status": "shipped",
      "total": {"amount": 99000, "currency": "VND"}
    }
  ],
  "nextCursor": "cursor_example_2"
}
```

Đây là trang dữ liệu **minh họa**. Server phải xác định danh sách đơn theo **danh tính và quyền của caller**, kiểm tra `status`, giới hạn `limit`, áp dụng thứ tự sắp xếp ổn định và định nghĩa cách dùng `nextCursor`. Cursor nên được xử lý như dữ liệu opaque: client không suy đoán cấu trúc hay tự sửa cursor. Với dữ liệu có thay đổi đồng thời, hợp đồng cần nêu hành vi phân trang và tính nhất quán.

Nếu response danh sách đã có trạng thái và tổng tiền, client không cần gọi thêm 20 endpoint `/orders/{id}/total` để vẽ một trang. Đây là cách tránh kiểu **N+1 network requests** ở tầng tích hợp.

### 4.2. Chi tiết: bổ sung trường khi người dùng thực sự mở mục

`GET /v1/orders/{orderId}` có thể trả dòng hàng, tổng tiền và thông tin giao hàng cần thiết. Những phần **ít được dùng và có tập dữ liệu lớn**, như lịch sử quét hàng nghìn sự kiện, có thể là `GET /v1/orders/{orderId}/shipment-events?limit=50`.

Chọn tách riêng khi dữ liệu có tần suất đọc thấp, phạm vi quyền khác, kích thước không bị chặn hoặc cơ chế cập nhật/cache khác. Tránh một cơ chế `include=everything` không giới hạn khiến client tùy ý yêu cầu tải toàn bộ đồ thị dữ liệu liên quan.

Nếu hỗ trợ tham số `fields` hoặc `include`, cần công bố tập giá trị hợp lệ, giới hạn độ sâu và chi phí truy vấn, kiểm tra phân quyền **từng trường và từng tài nguyên**, đồng thời thiết kế cache key hợp lý.

### 4.3. Phân biệt aggregate response với aggregate giao dịch

Server có thể **tổng hợp thông tin đọc** từ đơn hàng, sản phẩm và giao hàng để giảm số lần gọi của client. Nhưng một response được tổng hợp qua ba hệ thống **không tự bảo đảm ảnh chụp nhất quán cùng một thời điểm**.

Nếu trạng thái đơn bắt buộc đi cùng chính xác trạng thái giữ hàng để quyết định “được phép xác nhận”, cần thiết kế nguồn sự thật nghiệp vụ, giao thức kiểm tra nhất quán hoặc một thao tác xác nhận có thẩm quyền. Không được suy luận “mọi trường nằm trong một JSON” tức là có transaction phân tán.

## 5. Thiết kế write API theo ý định nghiệp vụ

Đối với thao tác thay đổi dữ liệu, mức độ chi tiết phải phản ánh **đơn vị công việc có ý nghĩa và các bất biến nghiệp vụ**.

### 5.1. CRUD thuần túy chưa chắc đủ

Ví dụ giao diện có hành động **hủy đơn hàng**. Một thiết kế dựa hoàn toàn vào bảng dữ liệu có thể cho client gọi:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json

{"status":"cancelled"}
```

Nếu hợp đồng cho phép caller tự đặt trạng thái bất kỳ, client vô tình quyết định nghiệp vụ vốn thuộc server: đơn đã giao có được hủy không, khi nào phải hoàn tiền, liệu hàng đã giữ có được giải phóng, có cần thông báo cho đối tác không?

Một hợp đồng theo **tác vụ hủy đơn** có thể minh bạch hơn:

```http
POST /v1/orders/ord_2048/cancellations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-2048-request-01

{"reason":"customer_requested"}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_2048/cancellations/can_15

{
  "cancellationId": "can_15",
  "orderId": "ord_2048",
  "status": "accepted"
}
```

Các endpoint, body và status ở đây là một **lựa chọn thiết kế ví dụ**, không phải cách duy nhất đúng. `201` phù hợp khi tài nguyên yêu cầu hủy được tạo; `accepted` ở body chỉ khẳng định yêu cầu hủy đã được tiếp nhận theo hợp đồng, **không có nghĩa đơn hàng chắc chắn đã hoàn tất hủy**. Nếu tác vụ cần xử lý về sau, API cũng có thể chọn `202 Accepted` và trả URI theo dõi. Nếu hủy hoàn tất ngay, hợp đồng có thể trả trạng thái đơn đã hủy với mã thành công phù hợp.

Server phải quyết định quyền hủy, trạng thái hợp lệ, xử lý cạnh tranh, hoàn tiền và khả năng retry. `Idempotency-Key` có giá trị khi server thực thi cơ chế phát hiện trùng, lưu kết quả và kiểm tra cùng payload; header này không tự chống trùng nếu chỉ được gửi lên mà không xử lý.

### 5.2. Chọn ranh giới giao dịch

Một lệnh nghiệp vụ nên bao trọn những cập nhật **phải được kiểm soát cùng nhau**. Ví dụ “giữ hai sản phẩm cho đơn” thường là **một ý định giữ hàng với nhiều dòng**, không phải client gọi từng SKU rồi tự sửa nếu giữa chừng một dòng thất bại.

Tuy vậy, nếu logic cần phối hợp kho, thanh toán và vận chuyển ở các hệ thống độc lập, một HTTP request duy nhất không biến quá trình thành **ACID transaction** xuyên mọi hệ thống. Phải định nghĩa trạng thái trung gian, xử lý lỗi từng bước, khả năng bù trừ, đối soát và thời hạn giữ tài nguyên.

| Loại tác vụ | Mức độ thường phù hợp | Cần đặc biệt lưu ý |
| --- | --- | --- |
| Đổi tên hiển thị của tài khoản | `PATCH` tài nguyên hoặc một trường được phép cập nhật | Quyền, kiểm tra dữ liệu, cập nhật đồng thời |
| Hủy đơn hàng | Thao tác nghiệp vụ hoặc tài nguyên yêu cầu hủy | Quy tắc trạng thái, hoàn tiền, idempotency, kết quả không chắc chắn |
| Giữ nhiều dòng hàng cho một đơn | Một lệnh giữ hàng theo đơn, có danh sách dòng | Tính nguyên tử trong phạm vi kho, cạnh tranh, hết hạn giữ |
| Xuất báo cáo mất vài phút | Tạo job rồi tra cứu trạng thái | Deadline, trạng thái, retry, quyền tải kết quả |

### 5.3. Khi nào dùng batch?

Nếu client cần kiểm tra khả dụng của 50 SKU trong một tác vụ, một endpoint **batch** có thể giảm 50 lời gọi thành một:

```http
POST /v1/inventory/availability:batchGet HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"skus":["SKU-01","SKU-02","SKU-03"]}
```

```json
{
  "results": [
    {"sku":"SKU-01","available":true},
    {"sku":"SKU-02","available":false},
    {"sku":"SKU-03","available":true}
  ]
}
```

`POST` ở đây có thể được chọn để truyền danh sách mã trong body khi số lượng lớn hoặc cần điều kiện lọc phức tạp; tên `:batchGet` là một quy ước **mang phong cách RPC**, không phải yêu cầu bắt buộc của HTTP/REST. Nếu truy vấn nhỏ và đơn giản, `GET` với tham số lọc cũng có thể phù hợp.

Hợp đồng batch cần xác định **kích thước tối đa**, cách xử lý mã trùng/không tồn tại, bảo toàn thứ tự hay trả theo khóa, lỗi từng phần, timeout, quyền theo từng SKU và cách giới hạn tải. Một batch đọc nhiều kết quả **không đồng nghĩa tất cả được chụp ở cùng một thời điểm**. Với batch ghi có tác dụng phụ, phải công bố rõ tính nguyên tử và xử lý retry từng phần.

## 6. Đánh đổi về hiệu năng, tin cậy và chi phí vận hành

### 6.1. Số lần gọi mạng và độ trễ

Giả sử một màn hình cần 20 bản tóm tắt đơn. Thiết kế A lấy danh sách ID rồi lần lượt gọi 20 endpoint chi tiết; thiết kế B trả dữ liệu tóm tắt ngay trong một trang.

Để minh họa tác động, giả sử **mỗi round trip có 35 ms độ trễ**, chưa tính thời gian xử lý server:

- Nếu 20 lời gọi phát sinh **tuần tự**, phần round trip đã khoảng `20 × 35 = 700 ms` (chưa tính lời gọi lấy danh sách ID).
- Nếu 20 lời gọi thực hiện **song song** và đủ tài nguyên, thời gian tường có thể thấp hơn nhiều; nhưng tổng số request, kích thước header, tải gateway và nguy cơ hạn mức vẫn tăng.
- Nếu một request danh sách trả đủ 20 bản tóm tắt, số round trip client nhìn thấy có thể chỉ là **một**. Server vẫn có thể phải gọi nhiều hệ thống phía sau; lợi ích thực tế phụ thuộc cách thực thi và đo tải.

Các số trên chỉ là **giả định học thuật**, không phải benchmark hay bảo đảm tốc độ. Không thể lấy trung bình từng lời gọi để suy ra p95/p99 đầu cuối. Cần đo trải nghiệm end-to-end, số request theo tác vụ, payload và độ trễ từng phụ thuộc trong môi trường thật.

### 6.2. Gom request có thể làm tăng phạm vi lỗi

Một API “tổng hợp tất cả” nếu đồng bộ gọi 5 hệ thống bắt buộc có thể bị timeout chỉ vì một hệ thống ít quan trọng chậm. Khi thiết kế response, hãy xác định dữ liệu nào:

- **Bắt buộc** để kết quả có ý nghĩa; thiếu thì phải trả lỗi hoặc trạng thái rõ.
- **Có thể vắng mặt có kiểm soát**; khi thiếu phải biểu thị `null`, trường trạng thái phụ hoặc một cấu trúc `warnings` đã được định nghĩa, tránh làm client lầm là “không có dữ liệu”.
- **Có thể dùng bản cache cũ** trong giới hạn đã công bố; không được dùng cache cũ để xác nhận số dư tiền hoặc quyền giữ hàng nếu nghiệp vụ yêu cầu dữ liệu hiện tại.

Một endpoint tổng hợp có thể cung cấp trạng thái riêng của từng phần, nhưng không nên gọi response là “hoàn tất” khi một phần bắt buộc còn chưa xong.

### 6.3. Payload, phân trang và giới hạn chi phí

Trả nhiều dữ liệu hơn không luôn tốt hơn. Payload lớn có thể tăng băng thông, thời gian parse JSON, bộ nhớ và chi phí cache. Vì vậy:

- Danh sách có **giới hạn số phần tử** và phân trang.
- Tài nguyên có mảng con không giới hạn nên được tách thành tập con phân trang hoặc truy vấn rõ điều kiện.
- Bản tổng hợp chỉ gồm trường mà nhóm consumer được quyền đọc; việc cho phép chọn trường không được bỏ qua phân quyền.
- Tránh thao tác có độ phức tạp tăng vô hạn theo tham số `include`, `depth` hoặc `limit`; đặt trần và giám sát.

### 6.4. Ranh giới quyền và bảo mật

Nếu nhân viên nội bộ được xem ghi chú xử lý rủi ro nhưng khách hàng không được xem, **không thể** tạo một response hợp nhất rồi trông chờ giao diện khách hàng ẩn trường đó. Dữ liệu đã rời server vẫn có thể bị đọc từ network tab hoặc SDK.

Có thể dùng DTO hoặc tài nguyên/endpoint dành cho từng nhóm người gọi, kèm kiểm tra **authorization tại server** theo vai trò, chủ sở hữu và tenant. Khi một batch có nhiều đối tượng, server phải kiểm tra quyền **từng đối tượng**, không chỉ quyền gọi endpoint. Token hợp lệ không có nghĩa mọi tài nguyên cùng loại đều được phép đọc.

## 7. Kết hợp API theo tài nguyên và API theo tác vụ

Không cần lựa chọn cứng giữa “chỉ CRUD” và “mỗi nút bấm một RPC”. Một hợp đồng tốt thường kết hợp:

- **Tài nguyên đọc ổn định:** `GET /v1/orders`, `GET /v1/orders/{id}` để client tìm và đọc trạng thái.
- **Thao tác nghiệp vụ có quy tắc riêng:** `POST /v1/orders/{id}/cancellations` hoặc `POST /v1/inventory/reservations`.
- **Bề mặt tổng hợp cho một nhóm consumer:** một lớp BFF (*Backend for Frontend*) hoặc API composition khi web/mobile cần tập trường và độ trễ khác các consumer tích hợp.
- **Batch có giới hạn:** gộp những truy vấn cùng loại có thể xử lý hiệu quả và rõ ngữ nghĩa lỗi từng phần.
- **Công việc bất đồng bộ:** với tác vụ mất thời gian dài, trả xác nhận tiếp nhận, mã công việc và cơ chế tra cứu thay vì giữ kết nối đợi nhiều phút.

```mermaid
flowchart TB
  M[Ứng dụng mobile] --> B[BFF: dữ liệu phục vụ hành trình mobile]
  P[Đối tác vận chuyển] --> A[API đối tác: hợp đồng giao hàng]
  B --> O[Order API]
  B --> S[Shipping API]
  A --> S
  O --> I[Inventory API]
  O --> D[(Dữ liệu đơn hàng)]
```

Sơ đồ là cách nhìn **logic**, không bắt buộc mỗi hộp là một tiến trình. BFF có thể giảm số lần gọi của client và ánh xạ response theo giao diện, nhưng bản thân nó cũng phải quản lý timeout, cache, quota, phân quyền và phụ thuộc qua mạng. Không nên đưa quy tắc nghiệp vụ hoặc quyền sở hữu dữ liệu cốt lõi của dịch vụ đơn hàng sang BFF chỉ vì client cần một màn hình mới.

### 7.1. Ranh giới API không nhất thiết trùng ranh giới cơ sở dữ liệu

Một dịch vụ có thể lưu đơn hàng trong nhiều bảng và vẫn công bố **một tài nguyên đơn hàng** có ý nghĩa. Ngược lại, hai hệ thống sở hữu những dữ liệu khác nhau không nên chia sẻ quyền ghi vào cùng bảng chỉ để giảm request. Hợp đồng phải che giấu chi tiết lưu trữ nhưng thể hiện **ai sở hữu sự thật và thao tác**.

### 7.2. Tần suất thay đổi ảnh hưởng đến mức độ gom

Nếu trạng thái giao hàng cập nhật mỗi vài giây trong khi thông tin mặt hàng hầu như không đổi, client có thể cần một endpoint cập nhật trạng thái riêng hoặc cơ chế push phù hợp. Luôn tải lại toàn bộ chi tiết đơn có thể tốn chi phí và làm cache khó thiết kế. Ngược lại, tách riêng tất cả trường chỉ để chúng “có thể thay đổi” cũng tạo quá nhiều request.

Hãy đánh giá **mẫu sử dụng thật**: bộ trường nào được yêu cầu cùng nhau, dữ liệu nào thay đổi độc lập, tải ở đâu, cache có hợp lệ không, tác vụ có quyền riêng không.

## 8. Quy trình ra quyết định có thể áp dụng

Một quy trình nhất quán giúp nhóm thiết kế giải thích vì sao chọn một mức độ chi tiết:

| Bước | Việc cần làm | Đầu ra cụ thể |
| --- | --- | --- |
| **1. Liệt kê tác vụ** | Quan sát kịch bản end-to-end của từng nhóm consumer | Danh sách tác vụ, actor và trạng thái hoàn tất |
| **2. Vẽ dữ liệu và quyền** | Xác định trường bắt buộc, tùy chọn, nguồn sở hữu, tenant, độ nhạy cảm | Bản đồ dữ liệu cho mỗi tác vụ |
| **3. Đặt yêu cầu phi chức năng** | Xác định deadline, độ mới dữ liệu, tải, kích thước, khả năng xử lý lỗi | Ngân sách độ trễ, consistency và quota |
| **4. Đề xuất ranh giới API** | Chọn tài nguyên đọc, lệnh nghiệp vụ, tổng hợp, phân trang hoặc batch | Request/response mẫu và mã lỗi |
| **5. Phân tích đường gọi** | Đếm round trip, xem phụ thuộc tuần tự/song song, tải và khả năng fallback | Dự kiến số request, phụ thuộc và điểm lỗi |
| **6. Kiểm tra tương thích** | Duyệt quyền theo từng trường/tài nguyên, schema, retry và phiên bản | Hợp đồng có thể triển khai và kiểm thử |
| **7. Đo và điều chỉnh** | Thử hành trình trên tải đại diện và đo metrics đầu cuối | Bằng chứng chọn/tách/gom endpoint |

### 8.1. Câu hỏi quyết định: gộp hay tách?

**Nên cân nhắc gộp** khi các dữ liệu/tác vụ nhỏ thường được dùng cùng nhau, có quyền truy cập và thời hạn xử lý tương thích, hoặc việc ghép tại client dẫn đến quá nhiều round trip và logic lặp lại.

**Nên cân nhắc tách** khi một phần dữ liệu rất lớn, cập nhật độc lập, cần phân trang hoặc có quyền truy cập khác; khi một phụ thuộc tùy chọn làm chậm tác vụ chính; hoặc khi một chức năng có vòng đời và quy tắc nghiệp vụ riêng.

**Nên cân nhắc batch** khi client cần nhiều thao tác **cùng loại** với tập ID/đầu vào biết trước. **Nên cân nhắc job bất đồng bộ** nếu kết quả cần xử lý lâu và người dùng không cần chờ hoàn tất trong request ban đầu.

Không có một ngưỡng cố định như “quá ba endpoint là sai”. Granularity hợp lý được xác định bằng **ngữ nghĩa tác vụ và số đo thực tế**, kèm ranh giới trách nhiệm và dữ liệu.

## 9. Tình huống thiết kế: màn hình giỏ hàng

**Bối cảnh:** Người mua mở giỏ hàng có 12 sản phẩm. Màn hình cần tên, ảnh, giá hiện tại, số lượng, tình trạng bán được, tổng tiền ước tính. Khi nhấn “Thanh toán”, hệ thống phải xác nhận giá và khả năng giữ hàng theo quy tắc nghiệp vụ mới nhất.

Một thiết kế quá chi tiết yêu cầu client gọi từng sản phẩm để lấy tên, gọi từng SKU để lấy giá, gọi từng SKU để kiểm tra tồn và tự cộng tổng tiền. Một thiết kế quá thô có thể tải cả lịch sử mua, thông tin thanh toán lưu trước đó và toàn bộ biến thể của mỗi sản phẩm chỉ để hiển thị giỏ.

**Thiết kế tham khảo:** cung cấp một read API cho **giỏ hàng hiện tại** có các trường cần để hiển thị, ví dụ:

```http
GET /v1/carts/current HTTP/1.1
Host: shop.example.test
Authorization: Bearer <user-access-token>
Accept: application/json
```

```json
{
  "cartId": "cart_91",
  "items": [
    {
      "sku": "SKU-01",
      "name": "But chi",
      "quantity": 2,
      "unitPrice": {"amount": 15000, "currency": "VND"},
      "availability": "available"
    },
    {
      "sku": "SKU-02",
      "name": "So tay",
      "quantity": 1,
      "unitPrice": {"amount": 45000, "currency": "VND"},
      "availability": "available"
    }
  ],
  "estimatedTotal": {"amount": 75000, "currency": "VND"},
  "quoteExpiresAt": "2026-11-27T10:15:00Z"
}
```

Ví dụ chỉ hiển thị 2 trong 12 mặt hàng để dễ đọc. Nếu hợp đồng cho phép giỏ hàng rất lớn, cần quy định ngưỡng phần tử, phân trang hoặc cách tra cứu theo lô. `estimatedTotal` và `availability` là thông tin **tham khảo tại thời điểm định giá**, không cam kết chắc chắn giá và tồn luôn giữ nguyên đến khi checkout; `quoteExpiresAt` chỉ có ý nghĩa nếu được server bảo đảm theo hợp đồng.

Tại bước thanh toán, server nhận một **ý định checkout** (ví dụ `POST /v1/checkouts` kèm idempotency key), xác minh lại giá, quyền và điều kiện giữ hàng, sau đó trả kết quả đã được xác nhận hoặc trạng thái đang xử lý có thể tra cứu. Không nên để client gửi lại `estimatedTotal` rồi tự xác nhận đã thanh toán vì đó là dữ liệu do bên gọi có thể sửa.

**Lợi ích:** màn hình giỏ hàng có đủ thông tin trong một hợp đồng đọc, còn các quy tắc có tác dụng tài chính/tồn kho nằm ở thao tác có thẩm quyền. Việc gom read API không buộc hệ thống gom mọi thao tác ghi thành một request không thể giám sát.

## 10. Bài tập vận dụng và đáp án gợi ý

**Bài tập 1 — Thiết kế danh sách:** Ứng dụng cần hiển thị danh sách 30 đơn với mã, trạng thái và tổng tiền. API hiện tại trả 30 ID và yêu cầu thêm 30 request lấy chi tiết. Hãy đề xuất một hợp đồng khác và hai chỉ số đo lợi ích.

**Gợi ý:** `GET /v1/orders?limit=30` trả mảng bản tóm tắt và cursor; `GET /v1/orders/{id}` chỉ dùng khi mở chi tiết. Đo số round trip trên một lần mở màn hình, độ trễ p95 đầu cuối, tổng byte truyền hoặc tải gateway. Không suy luận rằng số request giảm thì chắc chắn server nhanh hơn: cần đo việc tổng hợp bên trong.

**Bài tập 2 — Đặt hàng:** Client phải thực hiện `reserveSku(A)`, `reserveSku(B)`, `reserveSku(C)` rồi nếu một bước thất bại phải tự hoàn tác hai bước trước. Bạn sẽ thay đổi ranh giới API ra sao?

**Gợi ý:** Thiết kế một thao tác giữ hàng theo **đơn và tập dòng** do dịch vụ kho quản lý, quy định kết quả toàn phần/một phần, cạnh tranh, thời hạn giữ, idempotency và cách đối soát. Nếu nghiệp vụ bắt buộc đủ cả ba SKU, nên nỗ lực bảo đảm tính nguyên tử trong **phạm vi kiểm soát của dịch vụ kho**. Nếu dữ liệu trải qua nhiều hệ thống độc lập, phải giải thích giới hạn transaction và kế hoạch bù trừ.

**Bài tập 3 — Tách dữ liệu:** Màn hình chi tiết đơn luôn tải 5.000 sự kiện vận chuyển, nhưng 95% người dùng không mở phần lịch sử. Bạn sẽ thay đổi điều gì?

**Gợi ý:** Giữ trạng thái giao hàng tổng quát ở response chi tiết đơn, tách `/shipment-events` có phân trang và điều kiện lọc. Chỉ gọi khi người dùng mở lịch sử, phân quyền theo đơn và đo chi phí tải. Có thể cache hoặc dùng cơ chế cập nhật trạng thái riêng nếu yêu cầu độ mới cho phép.

**Bài tập 4 — Quyền dữ liệu:** Một API `GET /v1/orders/{id}?include=finance,shipping` phục vụ cả khách hàng lẫn nhân viên. Khách hàng thay `include=shipping` thành `include=finance`. Hệ thống nên xử lý thế nào?

**Gợi ý:** Server phải kiểm tra danh tính, quyền trên `orderId` và quyền đọc **từng phần dữ liệu**. Nếu `finance` không được phép, từ chối hoặc loại bỏ theo hợp đồng đã công bố; không dựa vào việc giao diện không hiển thị tùy chọn. Có thể tách hợp đồng riêng cho nhân viên nếu nội dung/chu kỳ thay đổi khác biệt đáng kể.

## 11. Checklist khi rà soát mức độ chi tiết

- Có mô tả **tác vụ end-to-end của từng consumer** trước khi định nghĩa endpoint không?
- Một tác vụ thông dụng cần bao nhiêu **request**, bao nhiêu byte và bao nhiêu thời gian **đầu cuối**?
- Response có trường thừa, mảng không giới hạn hoặc dữ liệu nhạy cảm không cần thiết không?
- Bên gọi có phải tự ghép logic nghiệp vụ hoặc tự xử lý giao dịch mà server nên sở hữu không?
- Lệnh ghi có nêu rõ **ý định, kiểm tra trạng thái, tính nguyên tử và khả năng retry/idempotency** không?
- Những phần dữ liệu có tần suất đọc, quyền hoặc chính sách cache khác nhau có cần tách không?
- Với batch, có định nghĩa **giới hạn, lỗi từng phần, thứ tự kết quả và quyền từng phần tử** không?
- Với phản hồi tổng hợp, có chỉ rõ **độ mới, mức nhất quán và phụ thuộc bắt buộc/tùy chọn** không?
- Có hợp đồng lỗi, timeout, phân trang, phiên bản và kiểm thử tương thích cho các consumer hiện hữu không?
- Quyết định gom/tách đã được kiểm chứng bằng **quan sát và đo tải** thay vì cảm giác chưa?

## Tổng kết

Mức độ chi tiết của API nên xuất phát từ **tác vụ thực tế và trách nhiệm nghiệp vụ của bên gọi**. API quá nhỏ tạo nhiều request, tăng logic điều phối và khó đồng bộ dữ liệu ở client; API quá lớn tạo payload dư thừa, phụ thuộc chéo và ranh giới quyền khó kiểm soát. Một thiết kế phù hợp thường kết hợp danh sách tóm tắt, chi tiết có giới hạn, thao tác nghiệp vụ rõ ràng, batch khi cần và job bất đồng bộ cho công việc dài.

Trong thiết kế API như **hợp đồng tích hợp giữa các hệ thống**, hãy bảo đảm mỗi thao tác có ý nghĩa ổn định, quyền dữ liệu rõ, hành vi lỗi có thể dự đoán và thời gian đáp ứng phù hợp. Quyết định cuối cùng cần dựa trên **hành trình consumer, nguồn sở hữu dữ liệu, tính nhất quán, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích** qua các phiên bản.
