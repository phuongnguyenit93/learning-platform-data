# Chuyển khái niệm nghiệp vụ thành tài nguyên có danh tính

Trong một hệ thống tích hợp, đội bán hàng nói về **khách hàng** và **đơn hàng**, đội kho nói về **lô xuất kho** và **kiện giao hàng**, còn hệ thống kế toán quan tâm đến **hóa đơn**. Để các hệ thống trao đổi nhất quán qua API, trước tiên cần xác định khái niệm nào được công bố thành **tài nguyên (resource)**, mỗi tài nguyên được nhận diện ra sao và các quan hệ nghiệp vụ được thể hiện như thế nào.

Thiết kế tài nguyên tốt là nền tảng của hợp đồng API: bên sử dụng có thể gọi đến cùng một đối tượng qua thời gian, hiểu dữ liệu trả về, phát hiện lỗi và thích ứng khi hệ thống thay đổi. Đường dẫn URI là phần nhìn thấy được của quyết định mô hình hóa này; nó không nên được xây dựng chỉ bằng cách đổi tên bảng cơ sở dữ liệu hoặc hàm xử lý thành endpoint.

## 1. Từ ngôn ngữ nghiệp vụ đến tài nguyên

**Tài nguyên** là một đối tượng hoặc khái niệm mà API cho phép phía sử dụng nhận diện và tương tác với trạng thái hoặc biểu diễn của nó. Tài nguyên có thể là thực thể lưu trữ lâu dài, tập hợp các thực thể, kết quả tính toán, hoặc một yêu cầu nghiệp vụ có vòng đời riêng. **Biểu diễn (representation)** là dữ liệu JSON hoặc định dạng khác mô tả tài nguyên tại một thời điểm; biểu diễn có thể thay đổi trong khi danh tính tài nguyên vẫn giữ nguyên.

Ví dụ, đơn hàng `ord_8f32` có thể chuyển từ `draft` sang `confirmed` rồi `shipped`, nhưng vẫn là một đơn hàng. URI `/v1/orders/ord_8f32` tiếp tục định danh chính đơn hàng đó dù trường `status` và thông tin giao hàng thay đổi.

Không phải mọi danh từ hoặc động từ trong quy trình nghiệp vụ đều cần thành tài nguyên độc lập. Hãy phân loại trước khi đặt đường dẫn:

| Khái niệm trong nghiệp vụ | Cách mô hình hóa thường hợp lý | Lý do |
| --- | --- | --- |
| Khách hàng | Tài nguyên `customer` | Có danh tính và thuộc tính riêng, được nhiều quy trình tham chiếu. |
| Đơn hàng | Tài nguyên `order` | Có vòng đời, trạng thái, quyền truy cập và thao tác riêng. |
| Dòng hàng trong đơn | Tài nguyên con `order item` hoặc phần tử nhúng | Chỉ cần URI riêng khi phía sử dụng cần truy xuất hoặc cập nhật từng dòng. |
| Trạng thái đơn hàng | Thuộc tính `status` của đơn hàng | Là trạng thái thay đổi của cùng đối tượng, thường không phải một đối tượng mới. |
| Xác nhận đơn hàng | Chuyển trạng thái có kiểm soát | Là hành vi nghiệp vụ; có thể dùng cập nhật trạng thái hoặc tài nguyên yêu cầu nếu cần lưu lịch sử và xử lý bất đồng bộ. |
| Yêu cầu hủy đơn | Tài nguyên `cancellation` nếu có quy trình phê duyệt, lý do và kết quả riêng | Bản thân yêu cầu có danh tính và vòng đời, khác với trạng thái đơn hàng. |
| Danh sách đơn hàng của khách | Biểu diễn được lọc của tập hợp `orders` | Là cách truy vấn quan hệ; không làm mỗi đơn hàng có thêm một danh tính mới. |

Để quyết định một khái niệm có nên thành tài nguyên, trả lời lần lượt:

1. **Có thể phân biệt từng đối tượng không?** Ví dụ, hai đơn có cùng khách hàng và cùng tổng tiền vẫn là hai đơn khác nhau.
2. **Đối tượng có vòng đời hoặc trạng thái riêng không?** Nó được tạo, thay đổi, tra cứu, hoàn tất hoặc hủy độc lập đến mức nào?
3. **Bên tích hợp có cần tham chiếu trực tiếp đến nó không?** Họ có cần lưu ID, mở lại đối tượng hoặc nhận sự kiện liên quan đến đối tượng đó không?
4. **Quyền truy cập và quy tắc nghiệp vụ đặt ở đâu?** Một vận đơn có thể do bộ phận kho quản lý khác với đơn hàng.
5. **Nó có tồn tại ngoài cấu trúc lưu trữ nội bộ không?** Một bảng nối hoặc một trường kỹ thuật trong database không đương nhiên là tài nguyên công khai.

Nếu một khái niệm chỉ là giá trị không có danh tính riêng (số lượng, giá tiền, trạng thái), thường biểu diễn nó bằng thuộc tính. Nếu một tập phần tử được quản lý theo ngữ cảnh cha (các dòng hàng của một đơn), hãy cân nhắc tài nguyên con. Nếu nó có danh tính và vòng đời độc lập (vận đơn có thể được theo dõi bởi nhiều hệ thống), tài nguyên cấp cao nhất thường ổn định hơn.

## 2. Xác định danh tính trước khi thiết kế URI

Một **định danh tài nguyên (resource identifier)** giúp phân biệt một đối tượng với các đối tượng khác trong phạm vi đã công bố. **URI** là địa chỉ định danh mà phía sử dụng dùng trong hợp đồng HTTP. Trong thiết kế API, cần quyết định đồng thời hai điều: ID nào ổn định và URI chuẩn (canonical URI) nào chứa ID đó.

Ví dụ:

| Cấp độ | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Tập hợp | `/v1/orders` | Tập các đơn hàng mà bên gọi được phép xem hoặc tạo. |
| Tài nguyên cụ thể | `/v1/orders/ord_8f32` | Chính đơn hàng có ID `ord_8f32`. |
| Tập tài nguyên con | `/v1/orders/ord_8f32/items` | Các dòng hàng thuộc đơn này. |
| Một tài nguyên con | `/v1/orders/ord_8f32/items/itm_02` | Dòng hàng có ID `itm_02` trong phạm vi đơn `ord_8f32`. |
| Truy vấn tập hợp | `/v1/orders?status=confirmed` | Một cách lọc danh sách đơn hàng; không tạo danh tính mới cho từng đơn. |

### Danh tính ổn định có những tính chất nào?

- **Duy nhất trong phạm vi quy định:** nếu ID đơn hàng là duy nhất toàn hệ thống, `/orders/{orderId}` có thể định danh trực tiếp; nếu ID dòng hàng chỉ duy nhất trong một đơn, cần cả `orderId` và `itemId`.
- **Không đổi khi thuộc tính nghiệp vụ đổi:** email, số điện thoại, tên hiển thị, trạng thái hay người phụ trách thường không nên là khóa URI.
- **Không tái sử dụng:** ID của đối tượng đã xóa hoặc ngừng hoạt động không được cấp lại cho đối tượng khác nếu các hệ thống còn lưu tham chiếu cũ.
- **Có quy tắc cấp phát rõ:** biết bên nào tạo ID, khi nào ID xuất hiện, ID có được giữ nguyên khi đồng bộ sang hệ thống khác không.
- **Đủ lâu bền cho tích hợp:** việc thay nhà cung cấp, tách database hoặc đổi quy tắc lưu trữ không nên bắt phía sử dụng sửa hàng loạt URI đã lưu.

ID có thể là UUID, ULID, chuỗi opaque do máy chủ cấp hoặc mã nghiệp vụ nếu mã đó thật sự bất biến và duy nhất theo hợp đồng. Không có một định dạng ID đúng cho mọi hệ thống. Dù dùng ID khó đoán, API vẫn **phải kiểm tra quyền trên từng tài nguyên**; không thể coi ID không tuần tự là cơ chế phân quyền.

**Không dùng dữ liệu cá nhân hoặc dữ liệu thường xuyên thay đổi làm ID công khai.** Chẳng hạn, URI `/customers/linh@example.com` làm lộ địa chỉ email trong log, lịch sử truy cập và liên kết; khi email đổi, danh tính cũng bị tác động. `/customers/cus_42` với `email` là thuộc tính thường an toàn và bền vững hơn.

### ID nội bộ, mã nghiệp vụ và ID của hệ thống ngoài

Trong tích hợp, cùng một đơn hàng có thể mang nhiều mã: ID do API cấp, số đơn hiển thị cho khách và ID của hệ thống ERP. Các mã này **không mặc nhiên tương đương**.

~~~json
{
  "id": "ord_8f32",
  "orderNumber": "SO-2026-1048",
  "externalReferences": [
    {
      "system": "erp",
      "externalId": "ERP-75910"
    }
  ]
}
~~~

Ở đây, `id` là khóa dùng trong URI chuẩn; `orderNumber` là số đơn phục vụ nghiệp vụ; `externalReferences` là khóa ánh xạ khi đồng bộ. Cần có quy tắc cho các trường hợp hai hệ thống cùng gửi một đơn, hệ thống ngoài đổi mã hoặc một bản ghi chưa được đồng bộ. Nếu hỗ trợ tìm bằng mã ngoài, dùng truy vấn được định nghĩa rõ (ví dụ `GET /v1/orders?sourceSystem=erp&externalId=ERP-75910`) thay vì tự động thay thế ID chuẩn bằng mọi loại mã ngoài.

## 3. Ví dụ xuyên suốt: tích hợp bán hàng, kho và giao vận

Giả sử hệ thống bán hàng tạo đơn; hệ thống kho cần đọc các dòng hàng để chuẩn bị xuất; đối tác giao vận cần tham chiếu đơn khi tạo vận đơn. Các hệ thống cần một ngôn ngữ chung nhưng có thể sở hữu dữ liệu khác nhau.

~~~mermaid
flowchart LR
    C["Khách hàng<br/>customerId"] -->|"đặt"| O["Đơn hàng<br/>orderId"]
    O -->|"gồm"| I["Dòng hàng<br/>orderId + itemId"]
    O -->|"được thực hiện bởi"| S["Vận đơn<br/>shipmentId"]
    S -->|"có"| T["Theo dõi giao hàng<br/>trạng thái / sự kiện"]
~~~

Từ mô hình nghiệp vụ này, có thể lập bảng quyết định:

| Tài nguyên | URI chuẩn đề xuất | Danh tính và ranh giới |
| --- | --- | --- |
| Khách hàng | `/v1/customers/{customerId}` | Khách hàng có ID riêng; không phụ thuộc email. |
| Đơn hàng | `/v1/orders/{orderId}` | Đơn có ID riêng, được tham chiếu bởi kho và giao vận. |
| Dòng hàng | `/v1/orders/{orderId}/items/{itemId}` | ID dòng chỉ có nghĩa trong đơn; tồn tại cùng đơn. |
| Vận đơn | `/v1/shipments/{shipmentId}` | Vận đơn có hành trình và trạng thái riêng; chứa `orderId` để liên kết. |
| Danh sách đơn của khách | `/v1/orders?customerId={customerId}` | Truy vấn tập hợp; có thể bổ sung `/customers/{customerId}/orders` như lối truy cập thuận tiện. |

Vận đơn được đặt ở `/shipments/{shipmentId}` vì nó có thể được tra cứu bằng mã vận đơn, cập nhật theo giao vận và không nhất thiết được quản lý như một phần tử nội bộ của đơn hàng. Ngược lại, một dòng hàng thường mất ý nghĩa độc lập khi tách khỏi đơn của nó. Đây là lựa chọn dựa trên **vòng đời và cách tham chiếu**, không chỉ dựa trên quan hệ một-nhiều trong database.

Trong trường hợp có cả `/customers/{customerId}/orders/{orderId}` và `/orders/{orderId}`, cần công bố rõ URI nào là chuẩn. Nếu `orderId` là duy nhất toàn cục và đơn hàng có thể đổi khách hàng phụ trách theo quy tắc nghiệp vụ, URI độc lập `/orders/{orderId}` thường tránh phải thay địa chỉ khi quan hệ đổi.

### Biểu diễn một đơn hàng

Ví dụ một phản hồi đọc đơn hàng, ở đó `links.self` giúp bên gọi biết địa chỉ chuẩn và các ID quan hệ được thể hiện tường minh:

~~~http
GET /v1/orders/ord_8f32 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

~~~json
{
  "id": "ord_8f32",
  "orderNumber": "SO-2026-1048",
  "customerId": "cus_42",
  "status": "confirmed",
  "currency": "VND",
  "totalAmount": 250000,
  "items": [
    {
      "id": "itm_01",
      "sku": "SKU-RED-01",
      "quantity": 2,
      "unitPrice": 125000
    }
  ],
  "links": {
    "self": "/v1/orders/ord_8f32",
    "customer": "/v1/customers/cus_42"
  }
}
~~~

JSON trên chỉ là **một biểu diễn**. Sau khi giao hàng, `status` có thể thành `shipped`; URI của đơn vẫn là `/v1/orders/ord_8f32`. Dòng hàng có thể được nhúng trong đơn để giảm số lần gọi; chỉ cần công bố URI `/items/{itemId}` nếu có nhu cầu thao tác hoặc truy xuất từng dòng theo hợp đồng.

### Tạo mới và lấy lại bằng danh tính

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "cus_42",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_8f32
Content-Type: application/json

{
  "id": "ord_8f32",
  "status": "draft",
  "links": { "self": "/v1/orders/ord_8f32" }
}
~~~

Máy chủ cấp `orderId`, phản hồi `201 Created` và chỉ ra URI tài nguyên mới trong `Location`. Sau đó, hệ thống kho có thể `GET /v1/orders/ord_8f32`; hệ thống giao vận gắn cùng `orderId` vào vận đơn. Các hệ thống cùng tham chiếu một đối tượng mà không phải suy đoán từ số thứ tự hoặc thông tin khách hàng.

Đối với tích hợp có cơ chế gửi lại khi mất kết nối, cần xác định riêng **quy tắc chống tạo trùng**: khóa yêu cầu (idempotency key), mã yêu cầu từ hệ thống nguồn hoặc quy tắc phát hiện trùng theo nghiệp vụ. Khóa chống gửi trùng giúp nhận diện *một lần tạo*; nó không nhất thiết là ID lâu dài của đơn hàng. Đừng mặc định hai lần `POST` giống nhau sẽ tạo cùng một tài nguyên nếu hợp đồng chưa quy định.

## 4. Thiết kế URI bộc lộ ý nghĩa tài nguyên

Sau khi có mô hình và ID, đặt URI sao cho bên tích hợp đoán được đối tượng đang truy cập:

| Nguyên tắc | Ví dụ phù hợp | Cách dễ gây vấn đề |
| --- | --- | --- |
| Dùng danh từ cho tài nguyên, thường là dạng số nhiều | `/orders`, `/orders/{orderId}` | `/getOrder`, `/createNewOrder` |
| Dùng path cho danh tính và phân cấp thật sự | `/orders/{orderId}/items/{itemId}` | `/orderItem?id=itm_02` khi ID chỉ duy nhất theo đơn nhưng thiếu `orderId` |
| Dùng query cho lọc, sắp xếp, phân trang | `/orders?status=confirmed&limit=20` | `/orders/confirmed/page/1` nếu `confirmed` chỉ là trạng thái lọc |
| Ưu tiên tên ổn định theo nghiệp vụ | `/shipments/{shipmentId}` | `/tbl_delivery_records/{primaryKey}` |
| Tránh nhét trạng thái biến động vào URI định danh | `/orders/{orderId}` với `status` trong JSON | `/orders/confirmed/{orderId}` |
| Giữ cách viết và quy ước nhất quán | `/order-items` nếu cần tập tài nguyên cấp cao nhất | Trộn `/orderItems`, `/Order_Item`, `/orders-items` |

Các quy ước số nhiều, chữ thường và dấu gạch nối giúp API dễ đọc nhưng không phải quy định của giao thức HTTP. Điều quan trọng hơn là **tính nhất quán trong hợp đồng đã công bố**. Thành phần `/v1` trong các ví dụ là một cách quản lý phiên bản; API cũng có thể dùng cách phiên bản hóa khác. Chọn một chiến lược nhất quán để tránh đổi URI ngoài dự kiến khi mở rộng hợp đồng.

Không nên lồng URI quá sâu chỉ để phản ánh toàn bộ sơ đồ tổ chức. Chẳng hạn:

~~~text
/companies/{companyId}/regions/{regionId}/warehouses/{warehouseId}/orders/{orderId}/shipments/{shipmentId}
~~~

Nếu vận đơn được xác định bằng `shipmentId` và có thể chuyển kho, địa chỉ `/shipments/{shipmentId}` là lựa chọn bền hơn. Thông tin kho, vùng và công ty được trả về dưới dạng thuộc tính hoặc liên kết có kiểm soát quyền. Ngược lại, cấu trúc cha-con vẫn hữu ích khi định danh con thực sự phụ thuộc cha, như `/orders/{orderId}/items/{itemId}`.

Với quan hệ nhiều-nhiều hoặc dữ liệu xem theo nhiều góc độ, phân biệt **URI chuẩn của tài nguyên** với **đường dẫn thuận tiện để duyệt**. Có thể hỗ trợ `GET /customers/cus_42/orders` để liệt kê đơn của khách, song từng đơn vẫn trả về `links.self` là `/orders/{orderId}`. Cách này tránh tạo ra nhiều danh tính mơ hồ cho cùng một đối tượng.

## 5. Khi hành vi nghiệp vụ có thể thành tài nguyên

Một lỗi thường gặp là coi mọi thao tác là endpoint động từ (`/cancelOrder`, `/approveOrder`). Trước khi quyết định, hỏi: hành vi có tạo ra **kết quả cần theo dõi riêng** không?

**Trường hợp A — cập nhật trạng thái của chính tài nguyên.** Nếu hợp đồng cho phép thay đổi thuộc tính và máy chủ kiểm tra chuyển trạng thái hợp lệ, có thể dùng:

~~~http
PATCH /v1/orders/ord_8f32 HTTP/1.1
Content-Type: application/merge-patch+json

{ "status": "confirmed" }
~~~

Máy chủ vẫn phải xác thực quyền, quy tắc chuyển `draft → confirmed`, tính hợp lệ của mặt hàng và các điều kiện khác. Việc có trường `status` trong JSON **không** có nghĩa bên gọi được tự do gán mọi giá trị.

**Trường hợp B — yêu cầu nghiệp vụ có vòng đời riêng.** Nếu hủy đơn cần lý do, người phê duyệt và xử lý bất đồng bộ, có thể mô hình hóa yêu cầu hủy thành tài nguyên:

~~~http
POST /v1/orders/ord_8f32/cancellations HTTP/1.1
Content-Type: application/json

{ "reason": "customer_request" }
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /v1/orders/ord_8f32/cancellations/can_91
Content-Type: application/json

{
  "id": "can_91",
  "orderId": "ord_8f32",
  "status": "pending"
}
~~~

Ở ví dụ này, `cancellation` có ID và trạng thái `pending`, sau đó có thể là `approved` hoặc `rejected`. Phản hồi `202 Accepted` nghĩa là máy chủ đã chấp nhận **yêu cầu xử lý**, chưa khẳng định đơn đã được hủy. Khi dùng mô hình này, hợp đồng cần chỉ rõ cách đọc kết quả, trường hợp yêu cầu trùng và tác động đến đơn hàng. Không nên tạo tài nguyên "yêu cầu" chỉ để thay tên một hàm khi bên gọi không có nhu cầu theo dõi nó.

## 6. Danh tính gắn với phân quyền, lỗi và khả năng tương thích

**Danh tính là điều kiện để tham chiếu; quyền truy cập là điều kiện để thao tác.** Khi nhận `GET /v1/orders/ord_8f32`, máy chủ cần xác định người gọi có quyền xem *chính* đơn này trong tổ chức hoặc tenant phù hợp không. Một ID hợp lệ không trao quyền. Quy tắc này đặc biệt quan trọng ở API nhiều khách hàng doanh nghiệp, nơi hai tenant có thể cùng sử dụng dịch vụ.

Một số nguyên tắc trực tiếp ảnh hưởng đến hợp đồng:

- Không tin `tenantId`, `customerId` hay `orderId` do client đưa vào để tự suy ra quyền; luôn kiểm tra dựa trên danh tính người gọi và quan hệ được cấp phép.
- Tránh dùng email, số giấy tờ, token hoặc dữ liệu bí mật trong path/query; URI thường xuất hiện trong log, công cụ giám sát và lịch sử yêu cầu.
- Quy định phản hồi khi tài nguyên không tồn tại hoặc không được phép truy cập. `404 Not Found` có thể được dùng để tránh tiết lộ sự tồn tại của đối tượng; `403 Forbidden` phù hợp khi chính sách cho phép báo rõ việc thiếu quyền.
- `400 Bad Request` thường dành cho yêu cầu sai cú pháp; `404` cho tài nguyên không tìm thấy; `409 Conflict` cho xung đột trạng thái hoặc quy tắc tạo trùng; `422 Unprocessable Content` có thể dùng khi dữ liệu hợp cú pháp nhưng không đạt quy tắc nghiệp vụ. Cần công bố cách dùng nhất quán và mã lỗi máy đọc được.
- Đổi tên trường JSON, thêm trường tùy chọn hay thêm bộ lọc có thể là thay đổi tương thích; đổi ý nghĩa `id`, đổi định dạng URI chuẩn hoặc tái sử dụng ID có thể phá vỡ các tham chiếu và hệ thống tích hợp cũ.

Khi cần chuyển URI do tái thiết kế hệ thống, xác định chính sách tương thích và lộ trình di chuyển: thời hạn hỗ trợ đường dẫn cũ, liên kết URI chuẩn trong phản hồi, phương án ánh xạ ID và cách xử lý client đã lưu bookmark. Không nên yêu cầu các hệ thống bên ngoài tự đoán đường dẫn mới từ cấu trúc database mới.

## 7. Quy trình áp dụng cho một bài toán mới

Giả sử nghiệp vụ nói: *“Nhà cung cấp gửi yêu cầu nhập hàng; kho ghi nhận từng kiện; kế toán thanh toán cho từng đợt giao.”* Trước khi viết endpoint, có thể làm theo sáu bước:

1. **Thu thập tình huống sử dụng.** Ai cần tạo, tra cứu, cập nhật và đối chiếu dữ liệu? Hệ thống nào là nguồn đáng tin cậy của từng thuộc tính?
2. **Tách danh từ, hành vi và thuộc tính.** Ứng viên tài nguyên có thể là `purchaseOrder`, `package`, `delivery`, `payment`; `quantity` và `status` thường là thuộc tính; `approve` là hành vi.
3. **Định nghĩa ID và vòng đời.** Yêu cầu nhập hàng có ID do hệ thống mua hàng cấp; kiện hàng có mã riêng hay chỉ có số thứ tự trong đợt giao? Một lần thanh toán có thể tồn tại độc lập với đơn không?
4. **Chọn URI chuẩn và thể hiện quan hệ.** Quyết định `/purchase-orders/{id}`, `/deliveries/{id}`, `/payments/{id}` hoặc tài nguyên con khi ID bị giới hạn theo cha; quy định trường liên kết giữa chúng.
5. **Thiết kế tương tác và lỗi.** Xác định cách tạo, đọc, cập nhật, liệt kê; phản hồi khi tài nguyên chưa tồn tại, trạng thái không cho phép hành động, dữ liệu bị gửi trùng hoặc phía gọi thiếu quyền.
6. **Kiểm tra khả năng thay đổi.** Nếu đổi tên kho, đổi nhà cung cấp hoặc chuyển database, ID và URI đã công bố có còn đúng không? Nếu nhiều hệ thống cùng nhìn một tài nguyên, chúng có đồng ý về danh tính không?

### Bảng kiểm trước khi chốt hợp đồng

- [ ] Mỗi tài nguyên được mô tả bằng một khái niệm nghiệp vụ và có lý do cần truy cập riêng.
- [ ] Đã xác định phạm vi duy nhất, bên cấp phát, tính bất biến và khả năng tái sử dụng của từng ID.
- [ ] URI chuẩn của mỗi tài nguyên là rõ ràng; các đường dẫn truy vấn/quan hệ không gây nhập nhằng danh tính.
- [ ] Trạng thái, thuộc tính và hành động đã được phân biệt với tài nguyên có vòng đời riêng.
- [ ] Quan hệ cha-con dựa trên vòng đời và phạm vi ID, không chỉ dựa trên khóa ngoại.
- [ ] Cách tạo mới, đọc lại, xử lý gửi trùng, lỗi nghiệp vụ và kiểm tra quyền đã được xác định.
- [ ] Thay đổi dữ liệu hay kiến trúc nội bộ không buộc các bên tích hợp đổi danh tính đã lưu.

## 8. Tự kiểm tra cách mô hình hóa

**Tình huống 1.** Một khách hàng thay số điện thoại. Nếu API dùng `/customers/{phoneNumber}`, điều gì xảy ra với các hệ thống đã lưu địa chỉ cũ? Cách giải quyết là cấp `customerId` ổn định và giữ số điện thoại thành thuộc tính có thể sửa.

**Tình huống 2.** Một đơn hàng chuyển từ `confirmed` sang `shipped`. Có cần đổi `/orders/confirmed/{id}` thành `/orders/shipped/{id}` không? Không: trạng thái thay đổi, đối tượng vẫn giữ danh tính `/orders/{id}`. Các danh sách theo trạng thái nên dùng tham số lọc.

**Tình huống 3.** Mỗi hệ thống nguồn dùng số đơn `12345` cho những đơn khác nhau. Có thể dùng thẳng `/orders/12345` không? Không, trừ khi hợp đồng bổ sung phạm vi duy nhất (ví dụ theo hệ thống nguồn) hoặc máy chủ cấp ID riêng. Cần phân biệt rõ ID công khai của API và mã ở hệ thống ngoài.

**Tình huống 4.** Yêu cầu hủy đơn có thể phải chờ duyệt hai ngày. Nên trả ngay “đã hủy” khi nhận yêu cầu không? Không. Một tài nguyên yêu cầu hủy có ID, trạng thái và URI tra cứu giúp phản ánh chính xác quá trình xử lý.

**Điểm cốt lõi:** mô hình hóa tài nguyên bắt đầu bằng việc xác định **đối tượng nào tồn tại, ai cần tham chiếu đến nó và điều gì làm nó vẫn là cùng một đối tượng qua thời gian**. Khi các quyết định về danh tính, vòng đời và quan hệ được làm rõ, URI, JSON, HTTP và cơ chế tương thích sẽ trở thành một hợp đồng tích hợp có thể tin cậy.
