# Thiết kế object, array và cấu trúc lồng dễ sử dụng

## 1. Từ dữ liệu JSON đến hợp đồng giữa các hệ thống

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, một API là **hợp đồng giao tiếp giữa các hệ thống**, không chỉ là nơi truyền JSON. Hợp đồng cần giúp cả bên cung cấp lẫn bên gọi hiểu được **cấu trúc dữ liệu, ý nghĩa trường, các ràng buộc, cách diễn giải khi thiếu dữ liệu và khả năng thay đổi trong tương lai**.

Giả sử một nền tảng thương mại điện tử kết nối dịch vụ đặt hàng, kho, thanh toán và vận chuyển. Những thông tin trao đổi có thể gồm:

- Một **đơn hàng**, có mã đơn, khách hàng, thời điểm tạo và trạng thái.
- Nhiều **dòng hàng** trong đơn, mỗi dòng có sản phẩm, số lượng và giá.
- Một **địa chỉ giao hàng**, gồm các thuộc tính liên quan với nhau.
- Các **trạng thái hoặc sự kiện**, có thể thay đổi theo thời gian.
- Một **danh sách đơn hàng**, phải có phân trang nếu dữ liệu lớn.

Tất cả có thể được biểu diễn bằng JSON, nhưng cùng một dữ liệu cũng có thể có nhiều cách tổ chức. Cấu trúc tốt là cấu trúc mà client **dễ đọc, dễ kiểm tra, khó hiểu nhầm, không phải suy đoán trường nào tương ứng với trường nào và có thể dùng ổn định qua nhiều phiên bản**.

Bài học tập trung vào ba cấu trúc:

| Cấu trúc JSON | Dùng để biểu diễn | Ví dụ |
| --- | --- | --- |
| **Object** | Một thực thể/nhóm thông tin có các thuộc tính được đặt tên | `{"id":"ORD-42","status":"confirmed"}` |
| **Array** | Tập hợp có thứ tự các phần tử; có thể rỗng | `[{"sku":"BK-01"},{"sku":"BK-02"}]` |
| **Cấu trúc lồng (nested structure)** | Thông tin thuộc về nhau, object chứa object/array hoặc array chứa object | `{"shippingAddress":{"city":"Hanoi"}}` |

**Mục tiêu không phải là lồng càng nhiều càng tốt.** Mục tiêu là mô hình hóa đúng quan hệ nghiệp vụ, đồng thời giữ cho hợp đồng dễ sử dụng, kiểm thử, bảo mật và tiến hóa.

## 2. Object: biểu diễn một thực thể hoặc nhóm thuộc tính

Trong JSON, **object** là tập các cặp tên–giá trị. Tên thuộc tính là chuỗi, còn giá trị có thể là string, number, boolean, null, object hoặc array.

Ví dụ một đơn hàng:

~~~json
{
  "id": "ORD-42",
  "customerId": "CUS-81",
  "status": "confirmed",
  "createdAt": "2026-11-27T08:20:00Z",
  "totalMinor": 425000,
  "currency": "VND"
}
~~~

Các trường có vai trò khác nhau:

- `id` và `customerId` là **định danh**; nên dùng kiểu string nếu có ký tự chữ, dấu gạch hoặc có thể thay đổi hình thức định danh.
- `status` là **trạng thái nghiệp vụ**; cần công bố tập giá trị được hỗ trợ và ý nghĩa của từng giá trị.
- `createdAt` là **thời điểm**; dùng định dạng nhất quán, có timezone/offset rõ ràng.
- `totalMinor` là số tiền theo **đơn vị nhỏ nhất** đã được hợp đồng quy định; không nên giả định mọi tiền tệ có cùng số chữ số thập phân.
- `currency` giúp client diễn giải số tiền, không suy đoán chỉ từ khu vực người dùng.

### 2.1. Object tốt cần có ý nghĩa rõ

Nên dùng object khi các trường **cùng mô tả một thực thể** hoặc một nhóm thông tin có ý nghĩa chung.

Ví dụ địa chỉ giao hàng:

~~~json
{
  "shippingAddress": {
    "recipientName": "Nguyen An",
    "line1": "12 Example Street",
    "city": "Hanoi",
    "countryCode": "VN"
  }
}
~~~

Ở đây, `recipientName`, `line1`, `city` và `countryCode` đều thuộc nhóm `shippingAddress`. Client có thể xây dựng một model địa chỉ thay vì phải tìm các trường rời rạc như `shipping_city`, `shipping_country` khắp response.

Nhưng không nên gộp dữ liệu **không có quan hệ trực tiếp** vào cùng object lớn mang tên chung như `data` hoặc `details` mà không có schema:

~~~json
{
  "data": {
    "customerName": "Nguyen An",
    "warehouseCode": "WH-01",
    "paymentRetries": 3,
    "serverDebugMode": false
  }
}
~~~

Cấu trúc trên trộn dữ liệu khách hàng, kho, thanh toán và cấu hình nội bộ. Việc đặt tên, phân quyền và thay đổi từng nhóm dữ liệu trở nên khó hơn.

### 2.2. Không phụ thuộc thứ tự các thuộc tính

JSON object **không phải danh sách có thứ tự để client dựa vào**. Hai object dưới đây truyền cùng các cặp thuộc tính:

~~~json
{"id":"ORD-42","status":"confirmed"}
~~~

~~~json
{"status":"confirmed","id":"ORD-42"}
~~~

Client phải đọc theo **tên trường**, không viết logic dựa trên “trường đầu tiên”, “trường thứ hai”. Nếu thứ tự có ý nghĩa nghiệp vụ, hãy dùng **array với quy tắc sắp xếp được định nghĩa**.

Tên thuộc tính nên **duy nhất trong cùng object**. JSON có object chứa tên trùng nhưng hành vi parser đối với tên trùng có thể khác nhau; API không nên sinh payload như `{"status":"new","status":"paid"}`.

## 3. Array: biểu diễn tập hợp nhiều phần tử

**Array** là danh sách có thứ tự các giá trị. Với API, array thường biểu diễn các dòng hàng, các quyền, các trạng thái lịch sử, các kết quả truy vấn hoặc các lỗi validation.

Ví dụ một đơn có nhiều dòng hàng:

~~~json
{
  "id": "ORD-42",
  "items": [
    {"lineId": "LINE-1", "sku": "BK-01", "quantity": 2},
    {"lineId": "LINE-2", "sku": "PEN-09", "quantity": 3}
  ]
}
~~~

### 3.1. Khi nào dùng array?

Dùng array khi:

- Một thuộc tính có thể có **0, 1 hoặc nhiều phần tử**.
- Mỗi phần tử có cùng vai trò và thường cùng schema.
- Có nhu cầu duyệt, hiển thị, lọc hoặc tổng hợp danh sách.
- Thứ tự phần tử có hoặc không có ý nghĩa, nhưng **quy tắc phải được công bố** nếu client cần dựa vào thứ tự.

Ví dụ:

| Trường | Kiểu phù hợp | Lý do |
| --- | --- | --- |
| `items` của đơn hàng | Array các object dòng hàng | Một đơn có nhiều dòng, mỗi dòng mang nhiều thuộc tính |
| `tags` của sản phẩm | Array string hoặc object tag | Tập nhãn có thể rỗng |
| `statusHistory` | Array object sự kiện | Có nhiều mốc thời gian, có thể cần thứ tự thời gian |
| `errors` | Array object lỗi | Một request có thể vi phạm nhiều quy tắc |
| `shippingAddress` | Object | Một địa chỉ hiện hành có các trường cố định, không phải danh sách |
| `customerId` | String | Một định danh đơn lẻ, không cần array |

### 3.2. Ưu tiên phần tử có cùng hình dạng

API khó sử dụng nếu trộn nhiều kiểu không có quy tắc:

~~~json
{
  "items": [
    "BK-01",
    {"sku":"PEN-09","quantity":3},
    42
  ]
}
~~~

Client phải đoán từng phần tử thuộc loại gì. Thiết kế nhất quán hơn:

~~~json
{
  "items": [
    {"sku":"BK-01","quantity":2},
    {"sku":"PEN-09","quantity":3}
  ]
}
~~~

Nếu nghiệp vụ thực sự cần nhiều loại phần tử, có thể định nghĩa **discriminator** như `type` cùng schema cụ thể cho từng loại:

~~~json
{
  "events": [
    {"type":"PAYMENT_CAPTURED","paymentId":"PAY-19","amountMinor":425000},
    {"type":"SHIPMENT_CREATED","shipmentId":"SHP-81","carrier":"example"}
  ]
}
~~~

Trong trường hợp đó, client phải được hướng dẫn **cách xử lý type chưa biết** và điều kiện tương thích khi thêm sự kiện mới.

### 3.3. Array rỗng là dữ liệu hợp lệ

Ví dụ chưa có tag:

~~~json
{"productId":"P-81","tags":[]}
~~~

`[]` cho biết **danh sách tồn tại và có 0 phần tử**. Không nên tự động biến nó thành `null` hoặc bỏ trường nếu hợp đồng quy định `tags` luôn là array.

Phân biệt quan trọng:

~~~json
{"tags":[]}
~~~

~~~json
{"tags":null}
~~~

~~~json
{}
~~~

Ba giá trị tương ứng với **tập rỗng**, **giá trị null** và **thuộc tính vắng mặt**. Ý nghĩa nghiệp vụ phải được mô tả; chúng không mặc nhiên tương đương.

## 4. Cấu trúc lồng: đặt dữ liệu gần ngữ cảnh sử dụng

**Nested object/array** giúp nhóm thông tin tự nhiên. Một response đơn hàng có thể là:

~~~json
{
  "id": "ORD-42",
  "status": "confirmed",
  "customer": {
    "id": "CUS-81",
    "displayName": "Nguyen An"
  },
  "shipping": {
    "address": {
      "line1": "12 Example Street",
      "city": "Hanoi",
      "countryCode": "VN"
    },
    "method": "standard"
  },
  "items": [
    {
      "lineId": "LINE-1",
      "sku": "BK-01",
      "quantity": 2,
      "unitPrice": {
        "amountMinor": 125000,
        "currency": "VND"
      }
    }
  ]
}
~~~

Ở đây:

- `customer` là object thể hiện thông tin khách hàng được nhúng vào đơn.
- `shipping` nhóm thông tin giao hàng; `address` nằm bên trong vì thuộc ngữ cảnh giao hàng.
- `items` là array vì có nhiều dòng hàng; mỗi dòng là một object.
- `unitPrice` là object để giữ amount và currency đi cùng nhau.

**Cấu trúc lồng nên làm rõ ngữ nghĩa**, không chỉ mô phỏng quan hệ khóa ngoại của database hoặc toàn bộ cây object nội bộ của server.

### 4.1. Khi nào nên lồng?

Nên lồng khi:

1. Dữ liệu **thuộc thành phần** của đối tượng cha và thường được sử dụng cùng nhau.
2. Số lượng phần tử vừa phải, có giới hạn hoặc được thiết kế cho trường hợp đọc cụ thể.
3. Đối tượng con không cần URI/vòng đời độc lập trong hợp đồng hiện tại.
4. Cấu trúc giúp client nhận biết nhóm trường và tránh xung đột tên.

Ví dụ `shipping.address.city` có ý nghĩa rõ hơn hai trường `billingCity` và `shippingCity` bị đặt rải rác nếu API hỗ trợ nhiều loại địa chỉ.

### 4.2. Khi nào không nên lồng toàn bộ?

Giả sử một khách hàng có hàng chục nghìn đơn, mỗi đơn có hàng trăm dòng hàng. API không nên trả toàn bộ cây khách hàng → đơn hàng → dòng hàng → sản phẩm → tồn kho → lịch sử chỉ với một GET:

~~~text
customer
  orders[]
    items[]
      product
        warehouses[]
          stockMovements[]
            auditEvents[]
~~~

Nhược điểm:

- Payload lớn, response chậm, chi phí truyền và parse tăng.
- Server phải gọi nhiều nguồn phụ trợ, dễ gặp **N+1 queries**.
- Các nhóm dữ liệu có **độ mới và quyền truy cập khác nhau**.
- Client chỉ cần một phần nhỏ nhưng vẫn phải tải mọi thứ.
- Thay đổi một schema sâu có thể ảnh hưởng nhiều consumer.
- Khó phân trang một mảng nằm sâu trong tài nguyên cha.

Thay vào đó, trả **tóm tắt + ID/URI tham chiếu** và cho phép truy vấn riêng khi cần.

## 5. Lồng object hay trả liên kết tới tài nguyên khác?

Một tiêu chí hữu ích là **vòng đời và độ độc lập** của dữ liệu.

| Dữ liệu con | Nên cân nhắc | Vì sao |
| --- | --- | --- |
| Địa chỉ giao hàng đã chụp tại thời điểm đặt đơn | Object lồng trong order | Là một phần của thông tin đơn hàng tại thời điểm đó |
| Dòng hàng của một đơn nhỏ | Array lồng trong order | Dùng cùng đơn và có quan hệ sở hữu rõ |
| Hồ sơ khách hàng đầy đủ | ID/URI khách hàng, có thể kèm summary | Có vòng đời và quyền truy cập riêng |
| Lịch sử giao dịch thanh toán dài | Endpoint liên quan được phân trang | Nhiều phần tử, nhạy cảm, cập nhật riêng |
| Lịch sử thay đổi tồn kho | Endpoint riêng có filter/cursor | Dữ liệu lớn và có nhu cầu truy vấn chuyên biệt |
| Thông tin sản phẩm tại thời điểm mua | Snapshot tối thiểu trong dòng hàng | Giá/tên tại thời điểm mua có thể khác sản phẩm hiện tại |

Ví dụ tách chi tiết khách hàng:

~~~json
{
  "id": "ORD-42",
  "customer": {
    "id": "CUS-81",
    "displayName": "Nguyen An"
  },
  "links": {
    "customer": "/v1/customers/CUS-81",
    "payments": "/v1/orders/ORD-42/payments"
  }
}
~~~

`links` là quy ước của API trong ví dụ, không phải field bắt buộc của JSON. Nếu công bố các liên kết, hợp đồng phải nói rõ URI tương đối, xác thực, quy tắc truy cập và cách chuyển phiên bản.

### 5.1. Snapshot và dữ liệu hiện hành không giống nhau

Trong một đơn hàng, `unitPrice` cần phản ánh **giá được xác nhận khi đặt đơn**, không nhất thiết là giá hiện tại ở Product Service. Trường nhúng có thể là **snapshot nghiệp vụ**, còn endpoint `/products/{id}` trả **trạng thái hiện hành**.

Nếu không mô tả sự khác biệt, client có thể truy xuất giá mới rồi tính lại tổng đơn cũ sai. Với dữ liệu nhúng, nên ghi rõ là **snapshot**, **summary** hay **live representation**.

### 5.2. Không lạm dụng trường mở rộng không có giới hạn

Một API có thể cho phép `include=customer` hoặc `expand=items.product` để chọn lượng dữ liệu cần nhận. Tuy nhiên, cần giới hạn:

- Những đường mở rộng được hỗ trợ.
- Độ sâu tối đa.
- Kích thước response và số bản ghi lồng.
- Quyền truy cập của thông tin mở rộng.
- Tác động tới cache, latency và quota.

Không nên cho client yêu cầu mở rộng tùy ý qua toàn bộ đồ thị database.

## 6. Cardinality: một, không hoặc nhiều phần tử

**Cardinality** trả lời mỗi trường/quan hệ có bao nhiêu giá trị và có bắt buộc tồn tại không.

| Tình huống | Kiểu/điều kiện | Ví dụ |
| --- | --- | --- |
| Đơn luôn có một ID | Required string | `"id":"ORD-42"` |
| Đơn có ít nhất một dòng hàng khi tạo | Required array, `minItems: 1` | `"items":[{"sku":"BK-01","quantity":2}]` |
| Sản phẩm có thể chưa có tag | Required hoặc optional array theo hợp đồng; `[]` nếu không có tag | `"tags":[]` |
| Đơn có thể chưa có shipment | Optional object hoặc nullable, theo ngữ nghĩa đã chốt | Vắng `shipment` hoặc `"shipment":null` |
| Một đơn có nhiều sự kiện audit | Array phân trang hoặc endpoint riêng | `/orders/ORD-42/events` |

**Một object không nên bỗng đổi thành array khi có nhiều kết quả**, và ngược lại:

~~~json
{"orders":{"id":"ORD-42"}}
~~~

~~~json
{"orders":[{"id":"ORD-42"},{"id":"ORD-43"}]}
~~~

Nếu `orders` là danh sách, schema nên dùng **array ổn định kể cả khi có đúng một phần tử**:

~~~json
{"orders":[{"id":"ORD-42"}]}
~~~

Điều này giúp client không phải rẽ nhánh kiểu dữ liệu dựa trên số kết quả.

## 7. Required, optional, null và trường không có: bốn khái niệm phải rõ

JSON và JSON Schema cho phép phân biệt:

- **Required:** tên thuộc tính bắt buộc xuất hiện trong object.
- **Optional:** tên thuộc tính có thể không xuất hiện.
- **Nullable:** giá trị của thuộc tính có thể là `null` theo schema và ngữ nghĩa.
- **Vắng mặt:** thuộc tính không có trong object.

**Required không có nghĩa non-null.** Trong JSON Schema, một thuộc tính có thể nằm trong `required` nhưng vẫn nhận `null` nếu kiểu/validation cho phép.

### Ví dụ khác nhau về ý nghĩa

~~~json
{"trackingNumber":"TRK-81"}
~~~

~~~json
{"trackingNumber":null}
~~~

~~~json
{}
~~~

Một hợp đồng có thể quy định:

| Hình thức | Ý nghĩa nghiệp vụ được **đề xuất** |
| --- | --- |
| Có string | Đã có mã theo dõi |
| Có `null` | Đã xác định chưa có mã theo dõi |
| Không có field | Thông tin không được trả ở representation này hoặc chưa được yêu cầu |

Đó chỉ là một cách chọn. **JSON không tự gán nghĩa nghiệp vụ** cho null và vắng mặt. Nếu không có lý do phân biệt, nên giảm số trạng thái mà client phải xử lý.

### 7.1. Quy ước thực hành

- Với **collection đã được trả đầy đủ**, ưu tiên `[]` cho danh sách không có phần tử nếu hợp đồng yêu cầu trường đó.
- Với một object chưa tồn tại, chọn **vắng mặt** hoặc **null** và dùng nhất quán.
- Đừng dùng chuỗi rỗng `""` thay cho null hay missing nếu chuỗi rỗng không phải một giá trị hợp lệ.
- Không ép ngày chưa biết thành `"1970-01-01"` hoặc số chưa biết thành `0` nếu dễ bị hiểu là dữ liệu thật.
- Mô tả rõ sự khác nhau giữa **không có dữ liệu**, **không có quyền xem** và **không áp dụng**.

### 7.2. Đặc biệt chú ý PATCH

Ý nghĩa của null trong **request cập nhật** còn phụ thuộc `Content-Type`:

- Với **JSON Merge Patch** (`application/merge-patch+json`, RFC 7396), `null` trong object patch thường có ý nghĩa **loại bỏ thành viên tương ứng** khỏi object đích, không đơn giản là “gán JSON null”.
- Với **JSON Patch** (`application/json-patch+json`, RFC 6902), thao tác được ghi rõ bằng `op`/`path`/`value`; `replace` với `value: null` có thể mang nghĩa gán null.
- Với một API PATCH sử dụng schema tùy chỉnh khác, cần đọc **hợp đồng riêng**, không tự suy từ JSON thuần.

Ví dụ JSON Merge Patch:

~~~http
PATCH /v1/customers/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{"nickname":null}
~~~

Trong ngữ nghĩa Merge Patch, đoạn này yêu cầu **xóa thành viên nickname** trong representation đích. Nếu nghiệp vụ cần phân biệt rõ “đặt nickname = null” với “xóa nickname”, phải chọn representation và cơ chế patch hỗ trợ sự phân biệt đó.

## 8. Thiết kế array dễ dùng: định danh, thứ tự và phân trang

### 8.1. Đừng dùng vị trí phần tử làm định danh bền vững

Ví dụ ban đầu:

~~~json
{
  "items":[
    {"sku":"BK-01","quantity":2},
    {"sku":"PEN-09","quantity":3}
  ]
}
~~~

Client không nên hiểu phần tử index 0 luôn là `BK-01`. Nếu người dùng thêm dòng hàng khác hoặc server đổi thứ tự, vị trí thay đổi. Với dòng hàng có vòng đời cần cập nhật/xóa riêng, hãy cấp một ID:

~~~json
{
  "items":[
    {"lineId":"LINE-1","sku":"BK-01","quantity":2},
    {"lineId":"LINE-2","sku":"PEN-09","quantity":3}
  ]
}
~~~

**ID là danh tính**, vị trí trong array là thứ tự hiển thị hoặc thứ tự do hợp đồng quy định. Không nên trộn hai khái niệm.

### 8.2. Thứ tự có thể có hoặc không có nghĩa

- Với `statusHistory`, hợp đồng có thể quy định sắp xếp **theo thời gian tăng dần** hoặc giảm dần.
- Với `order.items`, thứ tự có thể là thứ tự người mua thêm vào giỏ, nhưng không nên tự giả định nếu tài liệu chưa nói.
- Với `tags`, thứ tự thường không quan trọng; client không nên dùng vị trí để suy ra mức ưu tiên.

Nếu thứ tự có ý nghĩa, cần nêu **khóa sắp xếp**, chiều sắp xếp và cách xử lý khi hai phần tử có cùng giá trị khóa. Đối với dữ liệu đổi liên tục, thứ tự ổn định thường cần thêm khóa phụ như ID.

### 8.3. Danh sách lớn phải có giới hạn

Một response danh sách nên được thiết kế sẵn để tránh tăng vô hạn:

~~~http
GET /v1/orders?limit=2 HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id":"ORD-42","status":"confirmed"},
    {"id":"ORD-43","status":"paid"}
  ],
  "page": {
    "limit": 2,
    "nextCursor": "eyJvcmRlcklkIjoiT1JELTQzIn0",
    "hasMore": true
  }
}
~~~

Client tiếp tục bằng một request như `GET /v1/orders?limit=2&cursor=...` theo hợp đồng. Cursor trong ví dụ là **opaque token**: client phải xem nó như chuỗi do server phát, không tự giải mã hoặc dựng lại. Nếu cursor có thể được sửa đổi, server cần kiểm tra tính hợp lệ và gắn với bộ lọc/tenant.

Hợp đồng phân trang cần mô tả:

- `limit` mặc định và tối đa.
- Thứ tự sắp xếp ổn định.
- Cách dùng `nextCursor` khi hết trang: vắng mặt, null hay chuỗi rỗng; chọn một quy tắc.
- Khi bộ lọc hoặc quyền thay đổi, cursor còn hợp lệ không.
- Khi danh sách thay đổi giữa hai lần gọi, có thể xuất hiện **bỏ sót/trùng phần tử** không; nếu cần snapshot ổn định phải thiết kế bổ sung.

Không nên dùng một nested array không giới hạn bên trong mọi tài nguyên cha nếu client thường chỉ cần một trang nhỏ của danh sách đó.

## 9. Tránh “parallel arrays” và key động khó kiểm soát

### 9.1. Parallel arrays dễ gây lệch dữ liệu

Một ví dụ không nên dùng:

~~~json
{
  "skus": ["BK-01", "PEN-09"],
  "quantities": [2, 3],
  "unitPricesMinor": [125000, 15000]
}
~~~

Client phải dựa vào **vị trí giống nhau ở ba array**. Chỉ cần một danh sách bị lọc, thêm phần tử hoặc sắp xếp khác là dữ liệu bị lệch.

Nên dùng array các object:

~~~json
{
  "items": [
    {"sku":"BK-01","quantity":2,"unitPriceMinor":125000},
    {"sku":"PEN-09","quantity":3,"unitPriceMinor":15000}
  ]
}
~~~

Mỗi phần tử tự mang đủ thông tin liên quan, dễ thêm trường và dễ kiểm tra schema.

### 9.2. Object có key động không phải lúc nào cũng sai

Một số API dùng map:

~~~json
{
  "stockBySku": {
    "BK-01": 12,
    "PEN-09": 5
  }
}
~~~

Thiết kế này có thể tiện khi **tra cứu nhanh theo khóa** và tất cả giá trị có schema đồng nhất. Tuy nhiên, cần cân nhắc:

- Key `SKU` là dữ liệu nghiệp vụ, không phải tên trường có ý nghĩa cố định trong schema.
- Khó diễn đạt thứ tự, metadata riêng của từng dòng và lỗi theo từng phần tử.
- Nếu mã key chứa ký tự đặc biệt, client dùng JSON Pointer/path cần escape đúng.
- Không phù hợp khi một SKU cần nhiều bản ghi theo kho, thời gian hoặc phân loại.

Nếu mỗi mục có nhiều thuộc tính, array object thường rõ hơn:

~~~json
{
  "stock": [
    {"sku":"BK-01","warehouseId":"WH-01","available":12},
    {"sku":"PEN-09","warehouseId":"WH-01","available":5}
  ]
}
~~~

**Chọn object map khi khóa thực sự là chỉ số truy cập và schema giá trị nhất quán; chọn array khi mỗi mục là một bản ghi cần metadata, thứ tự, lọc hoặc phân trang.**

## 10. Kiểu dữ liệu nhất quán quan trọng hơn vẻ gọn gàng

Một schema dễ dùng phải ổn định về **kiểu và đơn vị**, không chỉ hình dạng object/array.

| Dữ liệu | Cách biểu diễn nên cân nhắc | Điều cần làm rõ |
| --- | --- | --- |
| Định danh | String | Có phân biệt chữ hoa/thường? Có thể bắt đầu bằng 0 không? |
| Số lượng | Integer | Có nhận 0 hoặc số âm? Giới hạn tối đa? |
| Giá tiền | Integer đơn vị nhỏ nhất hoặc decimal string theo hợp đồng | Currency, độ chính xác, quy tắc làm tròn |
| Thời điểm | String theo RFC 3339/ISO 8601 có offset | Timezone, độ chính xác, ý nghĩa thời điểm |
| Cờ trạng thái | Boolean | `false` khác missing/null thế nào? |
| Trạng thái nghiệp vụ | String enum có định nghĩa | Cách client xử lý giá trị mới |
| Tập hợp | Array với item schema | Thứ tự, giới hạn, khả năng rỗng |
| Thông tin có cấu trúc | Object với trường được đặt tên | Required/optional, null, ràng buộc lồng |

### Tránh thay đổi kiểu theo tình huống

Thiết kế không ổn định:

~~~json
{"totalMinor":"425000"}
~~~

ở một endpoint nhưng lại:

~~~json
{"totalMinor":425000}
~~~

ở endpoint khác. Client phải xử lý cả hai kiểu dù cùng một khái niệm. Nếu số tiền lớn có nguy cơ vượt giới hạn chính xác số nguyên của runtime tiêu thụ JSON (ví dụ JavaScript Number), có thể cân nhắc **decimal string hoặc kiểu tiền tệ được quy định riêng**. Quyết định phải nhất quán và được mô tả trong schema.

Với ngày giờ, đừng trộn `"2026-11-27"` (ngày) với `"2026-11-27T08:20:00Z"` (thời điểm). Hai kiểu này mang ý nghĩa khác nhau.

## 11. Định nghĩa hợp đồng bằng JSON Schema

JSON Schema cho phép mô tả object, array, kiểu dữ liệu và ràng buộc để máy có thể kiểm tra. Bên dưới là ví dụ **request tạo đơn hàng** dùng JSON Schema Draft 2020-12.

### 11.1. Request hợp lệ

~~~json
{
  "customerId": "CUS-81",
  "items": [
    {"sku":"BK-01","quantity":2},
    {"sku":"PEN-09","quantity":3}
  ],
  "shippingAddress": {
    "line1": "12 Example Street",
    "city": "Hanoi",
    "countryCode": "VN"
  },
  "note": "Giao trong giờ hành chính"
}
~~~

### 11.2. Schema tương ứng

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://api.example.com/schemas/create-order-request.json",
  "type": "object",
  "required": ["customerId", "items", "shippingAddress"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 1
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 100,
      "items": {"$ref": "#/$defs/orderItem"}
    },
    "shippingAddress": {
      "$ref": "#/$defs/address"
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  },
  "additionalProperties": false,
  "$defs": {
    "orderItem": {
      "type": "object",
      "required": ["sku", "quantity"],
      "properties": {
        "sku": {"type": "string", "minLength": 1},
        "quantity": {"type": "integer", "minimum": 1}
      },
      "additionalProperties": false
    },
    "address": {
      "type": "object",
      "required": ["line1", "city", "countryCode"],
      "properties": {
        "line1": {"type": "string", "minLength": 1},
        "city": {"type": "string", "minLength": 1},
        "countryCode": {
          "type": "string",
          "pattern": "^[A-Z]{2}$"
        }
      },
      "additionalProperties": false
    }
  }
}
~~~

Giải thích:

| Từ khóa | Ý nghĩa trong ví dụ |
| --- | --- |
| `type: object` | Request gốc và các thành phần liên quan phải là object |
| `required` | Tên trường bắt buộc có mặt |
| `properties` | Khai báo schema cho những trường đã biết |
| `type: array` | `items` phải là array |
| `minItems` / `maxItems` | Giới hạn số dòng hàng, tránh request rỗng/quá lớn |
| `items` | Mọi phần tử phải tuân theo schema `orderItem` |
| `minimum: 1` | Số lượng ít nhất là 1 |
| `$defs` và `$ref` | Tái sử dụng schema con, tránh định nghĩa lặp |
| `additionalProperties: false` | Trong schema request minh họa, từ chối trường ngoài danh sách cho phép |

**Các giới hạn trong ví dụ là giả định để minh họa**, phải được xác nhận theo nghiệp vụ và công suất hệ thống. Kiểm tra JSON Schema không tự kiểm tra được mọi điều kiện như SKU có tồn tại, khách hàng có quyền sử dụng địa chỉ hoặc đủ tồn kho.

### 11.3. Tách validation cú pháp, schema và nghiệp vụ

| Cấp | Ví dụ lỗi | Hành vi API |
| --- | --- | --- |
| **Cú pháp JSON** | Thiếu dấu ngoặc, dấu phẩy sai | Từ chối body không parse được |
| **Schema** | `items` là string thay vì array; `quantity = 0` | Báo trường và ràng buộc không hợp lệ |
| **Nghiệp vụ** | SKU không tồn tại, đơn vượt hạn mức, không đủ tồn | Trả lỗi nghiệp vụ phù hợp và không tạo đơn sai |
| **Phân quyền** | Người gọi đặt hàng cho khách không thuộc tenant mình | Kiểm tra quyền tại server, không chỉ dựa vào schema |

JSON Schema giúp kiểm tra cấu trúc, nhưng **không thay thế validation nghiệp vụ và security**.

## 12. Schema của request và response không nhất thiết giống nhau

Một lỗi phổ biến là tái sử dụng **một schema duy nhất cho tạo, cập nhật và đọc**, dù mỗi operation có những quyền và trạng thái khác nhau.

Ví dụ request tạo đơn:

~~~json
{
  "customerId": "CUS-81",
  "items": [
    {"sku":"BK-01","quantity":2}
  ],
  "shippingAddress": {
    "line1":"12 Example Street",
    "city":"Hanoi",
    "countryCode":"VN"
  }
}
~~~

Response đọc đơn:

~~~json
{
  "id": "ORD-42",
  "status": "confirmed",
  "customerId": "CUS-81",
  "items": [
    {
      "lineId": "LINE-1",
      "sku": "BK-01",
      "quantity": 2,
      "unitPriceMinor": 125000
    }
  ],
  "shippingAddress": {
    "line1":"12 Example Street",
    "city":"Hanoi",
    "countryCode":"VN"
  },
  "createdAt": "2026-11-27T08:20:00Z",
  "totalMinor": 250000,
  "currency": "VND"
}
~~~

Server tạo `id`, `status`, `lineId`, thời điểm và giá tiền được chốt. Client **không nên được phép tự đặt** các trường này chỉ vì chúng có trong response.

Trong hợp đồng:

- `CreateOrderRequest` mô tả dữ liệu **client được gửi**.
- `OrderResponse` mô tả dữ liệu **server trả về**.
- `UpdateOrderRequest` hoặc patch schema giới hạn những thuộc tính **được sửa**.

Điều này giúp tránh **mass assignment**: nếu server trực tiếp ánh xạ mọi field của JSON đầu vào vào model database, client có thể gửi thêm `status: "paid"` hoặc `isAdmin: true` để ghi giá trị không có quyền.

### 12.1. Đóng/mở schema đúng nơi

`additionalProperties: false` trong **request** có thể giúp bắt lỗi đánh máy và từ chối field không được phép; nhưng có thể làm client mới khó gửi trường mới tới server cũ. Quyết định cần gắn với chính sách versioning.

Với **response**, client nên được thiết kế để **không vỡ khi server bổ sung trường không bắt buộc**, nếu hợp đồng cam kết tiến hóa theo hướng đó. Một parser client cấu hình từ chối mọi trường lạ có thể tự tạo breaking change dù server chỉ thêm metadata.

Không áp dụng cùng một quy tắc “đóng chặt mọi object” cho cả request và response mà không xét chiến lược tương thích.

## 13. Đưa schema vào hợp đồng HTTP/OpenAPI

Hình dạng object/array còn phải gắn với **method, content type, status code và lỗi**. Ví dụ một API tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json

{
  "customerId": "CUS-81",
  "items": [{"sku":"BK-01","quantity":2}],
  "shippingAddress": {
    "line1":"12 Example Street",
    "city":"Hanoi",
    "countryCode":"VN"
  }
}

HTTP/1.1 201 Created
Location: /v1/orders/ORD-42
Content-Type: application/json

{
  "id":"ORD-42",
  "status":"confirmed",
  "items":[
    {"lineId":"LINE-1","sku":"BK-01","quantity":2}
  ]
}
~~~

Trong tài liệu OpenAPI, mỗi operation nên mô tả `requestBody.content.application/json.schema` và `responses` tương ứng. Ví dụ ngắn:

~~~yaml
paths:
  /v1/orders:
    post:
      summary: Create an order
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderResponse'
        '422':
          description: Validation failed
~~~

Đoạn trên chỉ minh họa phần operation; khi triển khai cần định nghĩa đủ các component schema và response lỗi. Nếu API dùng OpenAPI 3.0, một số quy tắc biểu diễn nullable và dialect schema khác với OpenAPI 3.1/JSON Schema 2020-12; cần sử dụng **đúng phiên bản đặc tả của dự án**.

## 14. Lỗi cấu trúc nên được trả ở dạng có thể xử lý

Một client cần biết **trường nào sai**, **ràng buộc nào bị vi phạm** và **cách sửa**, không chỉ thông báo “Invalid payload”.

Ví dụ request:

~~~json
{
  "customerId": "CUS-81",
  "items": [
    {"sku":"BK-01","quantity":0}
  ],
  "shippingAddress": {
    "line1":"12 Example Street",
    "countryCode":"VN"
  }
}
~~~

Response lỗi có thể dùng Problem Details với trường mở rộng do API tự định nghĩa:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/validation-failed",
  "title":"Validation failed",
  "status":422,
  "errors":[
    {
      "path":"/items/0/quantity",
      "code":"MIN_VALUE",
      "message":"Quantity must be at least 1."
    },
    {
      "path":"/shippingAddress/city",
      "code":"REQUIRED",
      "message":"City is required."
    }
  ]
}
~~~

`errors`, `path` và `code` trong ví dụ là **trường mở rộng riêng của API**, không phải một danh sách bắt buộc của chuẩn Problem Details. Đường dẫn dạng JSON Pointer giúp client gắn lỗi với vị trí dữ liệu, nhưng phải công bố cách escape các key đặc biệt và bảo vệ thông tin nhạy cảm.

Đừng trả stack trace, SQL statement hoặc các giá trị bí mật vào body lỗi. Phải giới hạn tổng số lỗi/độ dài thông điệp để tránh response quá lớn.

## 15. Khả năng tương thích khi thay đổi cấu trúc

Khi hợp đồng đã được nhiều consumer dùng, mọi thay đổi object/array cần được xem xét dưới góc nhìn **client cũ và server mới**, **client mới và server cũ**.

| Thay đổi | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Thêm field optional vào response object | Client kiểm tra schema quá chặt có thể từ chối field lạ | Công bố chính sách cho phép ignore unknown response fields |
| Thêm required field vào request | Client cũ không gửi field sẽ bị từ chối | Tránh thay đổi trực tiếp hoặc tạo version mới |
| Đổi `customerId` string thành object `customer` | Client cũ parse sai kiểu | Cân nhắc field mới và chuyển đổi có lộ trình |
| Đổi `items` từ array thành object key theo SKU | Phá vỡ toàn bộ code duyệt danh sách | Giữ schema cũ hoặc version mới |
| Đổi `items: []` thành `items: null` | Client có thể crash hoặc xử lý khác | Giữ cardinality và ngữ nghĩa null ổn định |
| Đổi `totalMinor` từ integer thành string | Phá vỡ xử lý kiểu | Có field/version mới nếu cần đổi độ chính xác |
| Đổi ý nghĩa trường giữ nguyên tên | Dễ gây lỗi âm thầm hơn đổi kiểu | Quản lý như breaking change ngữ nghĩa |
| Thêm giá trị `status` mới | Client dùng switch không có default có thể xử lý sai | Công bố cơ chế xử lý unknown status hoặc version |
| Đổi thứ tự array mà client đang dựa vào | Client biểu diễn dữ liệu sai | Định nghĩa và duy trì quy tắc sắp xếp |
| Thêm object lồng rất lớn | Tăng băng thông/parse latency | Cân nhắc summary, link hoặc opt-in expansion |

**Tương thích không chỉ là JSON vẫn parse được.** Hai phiên bản có thể cùng hợp lệ về cú pháp nhưng khác ý nghĩa tiền tệ, thời điểm, quyền hiển thị hoặc thứ tự phần tử, khiến hệ thống tích hợp xử lý sai.

### 15.1. Chiến lược tiến hóa

1. Đặt tên field ổn định, cụ thể, tránh viết tắt dễ hiểu nhầm.
2. Tách schema request/response theo ý định operation.
3. Ưu tiên bổ sung field optional cho nhu cầu mới, với ngữ nghĩa rõ.
4. Không thay đổi kiểu của một field đã công bố mà không có kế hoạch chuyển đổi.
5. Không tận dụng field cũ để truyền một ý nghĩa hoàn toàn mới.
6. Sử dụng versioning khi thay đổi hình dạng hoặc ngữ nghĩa không tương thích.
7. Kiểm thử cả consumer cũ và mới, không chỉ endpoint mới.

## 16. Bảo mật và hiệu năng của cấu trúc lồng

### 16.1. Không trả toàn bộ object nội bộ

Một object khách hàng trong database có thể chứa:

~~~text
customer_id
display_name
email
password_hash
internal_risk_score
kyc_documents
created_at
~~~

Không nên serialize toàn bộ object này để đưa vào `customer` của Order API. Schema response phải **chủ động chọn trường được phép hiển thị**. Đặc biệt với array lồng nhiều cấp, kiểm tra quyền **cho từng tài nguyên con**; được xem đơn hàng không có nghĩa được xem mọi tài liệu KYC hoặc dữ liệu thanh toán của khách hàng.

### 16.2. Giới hạn độ sâu, số phần tử và độ lớn body

Một request lồng quá sâu hoặc chứa array hàng triệu phần tử có thể làm server tiêu tốn CPU, RAM hoặc stack khi parse/validation.

Nên giới hạn:

- **Kích thước request body**.
- **Độ sâu tối đa** của cấu trúc lồng khi parser/validator hỗ trợ.
- **Số phần tử array** như `maxItems`.
- **Độ dài string** như `maxLength`.
- Số object và số trường động nếu schema cho phép.
- Số record trả trong danh sách và độ sâu expansion.

Response lớn khiến latency, chi phí băng thông, thời gian parse và áp lực bộ nhớ tăng. Phân trang, chọn trường và tách endpoint chuyên biệt có thể làm hợp đồng dễ dùng hơn.

### 16.3. Tránh dữ liệu không đáng tin trong key động

Nếu key của object được tạo từ dữ liệu người dùng, cần tránh các trường gây vấn đề cho code xử lý object/map, nhất là khi client chuyển JSON sang object có prototype hoặc dùng các path động. Dùng parser và kiểu map an toàn; không thực thi key như mã lệnh hoặc dùng trực tiếp để truy cập tài nguyên vượt quyền.

## 17. Quy trình thiết kế object/array từ một yêu cầu nghiệp vụ

Một quy trình thực hành:

1. **Xác định tác vụ consumer**: màn hình, workflow hoặc dịch vụ cần đọc/ghi thông tin gì?
2. **Liệt kê thực thể và quan hệ**: Order, OrderItem, Customer, Address, Shipment.
3. **Chọn tài nguyên gốc**: URI và response đang đại diện cho đối tượng nào?
4. **Xác định cardinality**: trường đơn lẻ là string/object hay tập hợp là array?
5. **Quyết định lồng hay tham chiếu**: dựa vào vòng đời, kích thước, quyền và tần suất sử dụng.
6. **Đặt tên và kiểu dữ liệu**: ID, giá, ngày giờ, trạng thái, units.
7. **Chốt required, optional, null, missing** cho từng operation.
8. **Định nghĩa schema và validation**: JSON Schema/OpenAPI, giới hạn và lỗi.
9. **Đánh giá bảo mật và hiệu năng**: field filtering, độ sâu, pagination, quota.
10. **Kiểm tra tương thích**: thay đổi nào sẽ ảnh hưởng client hiện tại?

### Ví dụ quyết định cho một response Order

| Câu hỏi | Quyết định mẫu | Lý do |
| --- | --- | --- |
| Có nhiều dòng hàng? | `items` là array object | Cần quantity và SKU cho mỗi dòng |
| Mỗi dòng có ID? | Có `lineId` | Dễ tham chiếu, không phụ thuộc vị trí |
| Địa chỉ giao hàng? | Object lồng `shippingAddress` | Dữ liệu thuộc đơn tại thời điểm đặt |
| Khách hàng? | `customerId` và tùy chọn summary/link | Có tài nguyên độc lập và quyền truy cập riêng |
| Thanh toán? | URI liên quan hoặc summary tối thiểu | Nhạy cảm, có nhiều giao dịch/trạng thái |
| Lịch sử trạng thái lớn? | Endpoint phân trang | Tránh response Order phình vô hạn |
| Không có tag? | `tags: []` nếu schema công bố luôn trả | Client xử lý nhất quán |
| Client sửa trạng thái đơn? | Operation riêng, không cho sửa tự do | Trạng thái phụ thuộc nghiệp vụ và quyền |

## 18. Bài tập tự kiểm tra

### Bài 1 — Một phần tử hay một array?

Endpoint trả `"items":{"sku":"BK-01"}` khi đơn có một dòng, và `"items":[...]` khi đơn có từ hai dòng. Vấn đề là gì?

**Gợi ý:** Client phải xử lý hai kiểu; hãy dùng **array ổn định**, kể cả có một phần tử.

### Bài 2 — Null, rỗng hay thiếu?

Response `{"tags":[]}` khác gì `{"tags":null}` và `{}`? Có thể tự coi tương đương không?

**Gợi ý:** Không tự coi tương đương. Schema và nghiệp vụ phải mô tả sự khác nhau giữa danh sách rỗng, null và không có thuộc tính.

### Bài 3 — Lồng quá sâu

GET một customer trả mọi order, mọi payment và mọi audit event trong cùng body. Nêu ba rủi ro và một thiết kế thay thế.

**Gợi ý:** Payload lớn, latency/CPU cao, rò quyền và khó phân trang; trả summary, URI liên kết và endpoint phân trang.

### Bài 4 — Required và null

Schema khai báo `required: ["note"]` nhưng `note` có `type: ["string","null"]`. `{"note":null}` có hợp lệ không?

**Gợi ý:** Có, xét theo ràng buộc đã nêu; `required` chỉ kiểm tra field tồn tại, còn type cho phép null.

### Bài 5 — Parallel arrays

API trả danh sách SKU và quantity trong hai array riêng. Vì sao thiết kế này mong manh?

**Gợi ý:** Hai array có thể bị lọc/sắp xếp lệch; nên dùng array các object, mỗi object chứa cả SKU và quantity.

### Bài 6 — Tương thích phiên bản

Server thêm field `riskLevel` vào response, client cũ cấu hình parser không chấp nhận field ngoài schema. Vấn đề nằm ở đâu?

**Gợi ý:** Chính sách tiến hóa và khả năng xử lý field lạ cần được thống nhất. Thêm field có thể là thay đổi an toàn với client linh hoạt, nhưng lại phá client strict.

### Bài 7 — PATCH với null

Client gửi `{"nickname":null}` với Content-Type `application/merge-patch+json`. Có phải đang gán một giá trị nullable bình thường?

**Gợi ý:** Không mặc định. Theo JSON Merge Patch, null trong object patch thường có ý nghĩa **xóa thuộc tính**.

### Bài 8 — Schema có đủ bảo đảm an toàn không?

Request tạo đơn hợp lệ theo JSON Schema nhưng chứa `customerId` của tenant khác. Có thể chấp nhận vì schema hợp lệ không?

**Gợi ý:** Không. Server phải kiểm tra authorization và quy tắc nghiệp vụ độc lập với validation hình dạng JSON.

## 19. Checklist trước khi công bố schema API

- [ ] **Object** đại diện cho thực thể/nhóm thông tin có ý nghĩa, tên field rõ ràng và duy nhất.
- [ ] **Array** được sử dụng nhất quán cho tập hợp; không đổi thành object khi chỉ có một phần tử.
- [ ] Đã xác định **số phần tử tối thiểu/tối đa, thứ tự và ID ổn định** cho phần tử cần tham chiếu.
- [ ] Không dùng parallel arrays nếu mỗi phần tử có nhiều thuộc tính liên quan.
- [ ] Nested structure có độ sâu hợp lý, không phản ánh máy móc toàn bộ mô hình database.
- [ ] Tài nguyên con có vòng đời/quyền/truy vấn riêng được cân nhắc **tham chiếu bằng ID/URI**.
- [ ] Đã phân biệt **snapshot, summary và dữ liệu hiện hành** khi lồng tài nguyên khác.
- [ ] Mỗi field có kiểu, đơn vị, định dạng và ý nghĩa được công bố; tránh đổi kiểu khi giá trị rỗng.
- [ ] **Required, optional, null, missing, empty object/array** có ngữ nghĩa nhất quán.
- [ ] Request tạo/cập nhật và response có schema phù hợp quyền ghi/đọc, tránh mass assignment.
- [ ] JSON Schema/OpenAPI kiểm tra được object, array, item schema và các giới hạn quan trọng.
- [ ] Lỗi schema có vị trí trường và mã lỗi hữu ích, không làm lộ thông tin nhạy cảm.
- [ ] Danh sách lớn có **pagination, max limit và quy tắc sắp xếp ổn định**.
- [ ] Giới hạn payload, độ sâu, array size và expansion được kiểm thử dưới tải thực tế.
- [ ] Các thay đổi cấu trúc có kế hoạch **tương thích phiên bản** và contract test với client cũ.
- [ ] Đã kiểm tra **object-level authorization**, field filtering và không serialize dữ liệu nội bộ ngoài hợp đồng.

---

**Ghi nhớ:** **Object** phù hợp với thực thể và nhóm thuộc tính có tên; **array** phù hợp với tập hợp nhiều phần tử có cấu trúc nhất quán; **cấu trúc lồng** nên dùng khi dữ liệu gắn chặt với ngữ cảnh cha và có kích thước hợp lý. Một hợp đồng API dễ sử dụng phải làm rõ **kiểu, cardinality, required/optional/null, thứ tự, ID, giới hạn, validation và khả năng tương thích**, để client tích hợp an toàn, xử lý đơn giản và không bị bất ngờ khi dữ liệu hoặc hệ thống phát triển.
