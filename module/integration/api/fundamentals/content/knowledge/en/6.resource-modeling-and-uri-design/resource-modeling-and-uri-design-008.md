# Phân biệt thuộc tính tài nguyên với tài nguyên con độc lập

## 1. Một quyết định nhỏ trên JSON có thể làm thay đổi cả hợp đồng API

Một ứng dụng thương mại điện tử cần quản lý địa chỉ nhận hàng và những sản phẩm trong giỏ. Nhìn từ giao diện, cả hai đều có thể được hiển thị bên trong thông tin của người mua hoặc giỏ hàng. Nhưng câu hỏi thiết kế API rất khác nhau: **nên để chúng là trường trong JSON của tài nguyên cha, hay công bố thành những tài nguyên con có URI và vòng đời riêng?**

Ví dụ, các phương án dưới đây có thể đều trả dữ liệu cho màn hình:

```http
GET /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```json
{
  "id": "c_17",
  "name": "Nguyễn An",
  "contactAddress": {
    "city": "Hà Nội",
    "country": "VN"
  }
}
```

Hoặc:

```http
GET /v1/customers/c_17/addresses/a_8 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Cả hai cách đều có thể phù hợp, tùy **ý nghĩa nghiệp vụ, quyền thay đổi và cách sử dụng**. Nếu `contactAddress` chỉ là một giá trị duy nhất được quản lý cùng hồ sơ khách hàng, nó thường phù hợp với một thuộc tính hoặc *value object* được nhúng. Nếu khách có nhiều địa chỉ đã lưu, mỗi địa chỉ có định danh, nhãn, quyền và quy trình riêng, một tập tài nguyên con `addresses` có thể phù hợp hơn.

Bài này thuộc chương **Mô hình tài nguyên và thiết kế URI**, trong module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, gắn quyết định mô hình tài nguyên với phương thức HTTP, cấu trúc dữ liệu, mã lỗi, quyền truy cập, độ tin cậy, hiệu năng, phiên bản và khả năng tương thích.

Sau khi học, bạn có thể:

- Nêu được sự khác nhau giữa **thuộc tính**, **đối tượng giá trị được nhúng**, **tài nguyên con** và **tài nguyên liên quan độc lập**.
- Sử dụng tiêu chí định danh, vòng đời, thao tác, phân quyền, nhất quán, cache và nhu cầu truy vấn để quyết định cách mô hình hóa.
- Chọn URI, method và representation nhất quán cho thao tác trên tài nguyên cha hoặc con.
- Phân biệt quan hệ URL dạng lồng nhau với **quyền sở hữu dữ liệu và trách nhiệm nghiệp vụ**.
- Nhận ra các bẫy như API quá vụn, client tự sửa trường tính toán, cập nhật thiếu điều kiện phiên bản và thay đổi hợp đồng làm gãy client.

## 2. Tài nguyên là gì, thuộc tính là gì?

### 2.1. Tài nguyên là một khái niệm được định danh

Trong cách tiếp cận lấy tài nguyên làm trung tâm, **tài nguyên** là đối tượng hoặc tập hợp mà dịch vụ cho phép client nhận diện và tương tác thông qua hợp đồng công khai. Tài nguyên có thể là đơn hàng, danh sách đơn hàng, giỏ hàng, một dòng giỏ hàng, một yêu cầu hoàn tiền hoặc bản báo cáo đã tạo.

URI xác định đích giao tiếp, ví dụ `/v1/carts/cart_44`. Nó **không bắt buộc tương ứng một bảng trong database** và không cho biết trực tiếp service được triển khai như monolith hay microservice.

Khi client gọi:

```http
GET /v1/carts/cart_44 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response chứa một **biểu diễn** (*representation*) của giỏ hàng ở thời điểm đọc. Không được đồng nhất tài nguyên với một JSON cụ thể: server có thể thay đổi biểu diễn theo phiên bản, media type, quyền của người xem hoặc trạng thái hiện hành.

### 2.2. Thuộc tính là dữ kiện trong biểu diễn hoặc mô hình nghiệp vụ

Một **thuộc tính** mô tả đặc điểm của tài nguyên, ví dụ `currency`, `createdAt`, `displayName` hoặc `status`. Thuộc tính có thể là giá trị đơn giản, mảng hay đối tượng lồng:

```json
{
  "id": "cart_44",
  "currency": "VND",
  "shippingAddress": {
    "recipient": "Nguyễn An",
    "city": "Hà Nội",
    "country": "VN"
  },
  "totalAmount": 350000
}
```

`shippingAddress` có nhiều trường nhưng vẫn có thể là **một đối tượng giá trị (value object)** thuộc trạng thái giỏ hàng. Việc nó là object trong JSON **không buộc** phải có `/shipping-address` độc lập. Ngược lại, `totalAmount` chỉ là số nhưng có thể cần quy tắc tính toán và kiểm soát ghi phức tạp. Độ phức tạp dữ liệu không tự quyết định ranh giới tài nguyên.

### 2.3. Tài nguyên con là đích có hợp đồng truy cập riêng

Giả sử từng dòng của giỏ hàng có `lineItemId`, số lượng, giá niêm yết tham chiếu và các quy tắc cập nhật:

```http
GET /v1/carts/cart_44/items/li_02 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Ở đây `li_02` là một **tài nguyên con** trong tập `/v1/carts/cart_44/items`. Client có thể truy cập và yêu cầu sửa dòng đó theo hợp đồng; nó có một danh tính riêng **trong ngữ cảnh giỏ hàng**. Điều này không bắt buộc dòng hàng được phép tồn tại khi giỏ hàng đã bị xóa, không bắt buộc nó có database riêng và cũng không có nghĩa người dùng được sửa mọi trường.

### 2.4. Tài nguyên con và tài nguyên liên quan không giống nhau

Một đơn hàng có thể **liên quan** đến thanh toán:

```text
/v1/orders/o_204
/v1/payments/pay_501
```

Payments có thể có vòng đời, quyền, số tham chiếu và hệ thống có thẩm quyền độc lập với Orders. Chỉ vì giao diện hiển thị thanh toán bên dưới đơn hàng **không có nghĩa** Payments là tài nguyên con do Orders API sở hữu. Orders có thể trả link đến payment, hoặc công bố một `paymentSummary` chỉ đọc, trong khi hành động thu/hoàn tiền thuộc Payments API.

## 3. Tiêu chí quyết định: thuộc tính hay tài nguyên con?

Không có quy tắc máy móc “object là tài nguyên, scalar là thuộc tính”. Hãy xem tổng thể các dấu hiệu:

| Tiêu chí | Nghiêng về **thuộc tính/đối tượng nhúng** | Nghiêng về **tài nguyên con** |
|---|---|---|
| **Định danh** | Không cần nhận diện riêng ngoài tài nguyên cha | Có ID/URI cần được client lưu, trỏ đến hoặc tham chiếu |
| **Vòng đời** | Tạo, thay đổi, xóa chủ yếu cùng tài nguyên cha | Có thể thêm, sửa, xóa, đóng hoặc theo dõi riêng |
| **Số lượng** | Thường một giá trị hoặc nhóm nhỏ đơn giản | Là một tập có thể tăng, có định danh từng phần tử |
| **Thao tác nghiệp vụ** | Thay giá trị là một phần cập nhật tài nguyên cha | Có hành động, quy tắc kiểm tra hoặc trạng thái riêng |
| **Quyền truy cập** | Chính sách thường đi cùng tài nguyên cha | Có khác biệt đáng kể về quyền xem/sửa từng phần tử |
| **Đồng thời** | Có thể dùng một phiên bản/ETag của tài nguyên cha | Muốn kiểm soát phiên bản hoặc xung đột riêng |
| **Cache, truy vấn** | Thường luôn đọc cùng tài nguyên cha | Cần đọc riêng, phân trang, lọc, cache riêng hoặc tải theo nhu cầu |
| **Kích thước** | Nhúng không làm response quá lớn | Danh sách dài hoặc nội dung nặng cần truy cập tách biệt |
| **Sở hữu nghiệp vụ** | Cùng một chủ thể chịu trách nhiệm về quy tắc của cha | Có ranh giới xử lý riêng; đôi khi là tài nguyên ở dịch vụ khác |
| **Ổn định hợp đồng** | Client chỉ cần giá trị để hiển thị/tính toán | Client cần bookmark, liên kết, audit hoặc tham chiếu lâu dài |

**Dấu hiệu là cơ sở để cân nhắc, không phải các điều kiện bắt buộc.** Một thuộc tính vẫn có thể được cập nhật một phần bằng PATCH. Một tài nguyên con vẫn có thể phụ thuộc hoàn toàn vào cha và phải kiểm tra cùng bất biến nghiệp vụ. Việc một thực thể cần phân trang không có nghĩa mọi thuộc tính của nó đều phải thành API riêng.

### Những câu hỏi nên hỏi đội nghiệp vụ

1. Phần dữ liệu này có ý nghĩa gì khi tách khỏi tài nguyên cha? Người dùng có gọi tên hoặc tham chiếu riêng không?
2. Ai có quyền tạo, sửa, xóa nó? Quyền này có khác quyền sửa tài nguyên cha không?
3. Khi tài nguyên cha thay đổi hoặc bị xóa, phần dữ liệu này có tiếp tục tồn tại không?
4. Cần cập nhật đồng thời với phần khác để bảo vệ bất biến nào?
5. Có cần đọc riêng, phân trang, theo dõi lịch sử hay điều khiển cache riêng không?
6. Nó thuộc quyền quyết định của cùng một miền nghiệp vụ hay miền khác?
7. Việc tách thành tài nguyên có làm tăng số request, điểm lỗi hoặc chi phí client quá mức lợi ích không?

## 4. Một sơ đồ hỗ trợ quyết định

```mermaid
flowchart TD
    A[Phân tích dữ kiện cần công bố] --> B{Có ý nghĩa và định danh riêng đối với client?}
    B -- Không --> C{Có vòng đời/thao tác riêng đáng kể?}
    B -- Có --> D{Có thuộc cùng ranh giới nghiệp vụ của cha?}
    C -- Không --> E[Ưu tiên thuộc tính hoặc value object]
    C -- Có --> D
    D -- Có --> F{Lợi ích truy cập riêng vượt chi phí API vụn?}
    D -- Không --> G[Tài nguyên liên quan ở hợp đồng của hệ thống sở hữu]
    F -- Có --> H[Công bố tài nguyên con với URI, method và quyền rõ ràng]
    F -- Không --> I[Giữ nhúng hoặc công bố view tổng hợp theo nhu cầu]
    E --> J[Kiểm tra quyền ghi, schema và bất biến]
    G --> J
    H --> J
    I --> J
```

Sơ đồ này là **công cụ review**, không phải thuật toán tự động tạo endpoint. Việc một ứng dụng ban đầu chỉ xem giá trị như thuộc tính không cản trở server bổ sung URI cho nó về sau; nhưng nếu client đã phụ thuộc vào cấu trúc cũ, thay đổi vẫn cần chiến lược tương thích.

## 5. Ví dụ địa chỉ: cùng hình dạng dữ liệu, ba ngữ nghĩa khác nhau

### 5.1. Địa chỉ liên hệ hiện tại là value object của khách hàng

Một hệ thống CRM chỉ lưu một địa chỉ liên hệ chính. Địa chỉ này không có ID riêng, không có quy trình riêng và được thay theo hồ sơ:

```json
{
  "id": "c_17",
  "name": "Nguyễn An",
  "contactAddress": {
    "street": "12 Phố Hoa",
    "city": "Hà Nội",
    "country": "VN"
  }
}
```

Một phương án phù hợp là cập nhật qua customer resource:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "customer-c_17-v8"

{
  "contactAddress": {
    "street": "18 Phố Hoa",
    "city": "Hà Nội",
    "country": "VN"
  }
}
```

Đây là **JSON Merge Patch** theo RFC 7396, trong đó object được merge theo quy tắc của media type và `null` có ý nghĩa loại bỏ trường. Nếu muốn **thay trọn đối tượng** mà không giữ các trường cũ không xuất hiện, API phải quy định cách thực hiện phù hợp: dùng PUT cho representation tài nguyên theo hợp đồng, JSON Patch (RFC 6902) hoặc ngữ nghĩa riêng được công bố. **Không dùng một JSON mẫu rồi mặc định mọi PATCH đều có cùng quy tắc.**

Nếu server đặt kiểm soát phiên bản bằng ETag và `If-Match`, request có ETag cũ có thể bị từ chối `412 Precondition Failed`; client đọc lại dữ liệu rồi quyết định cập nhật trên phiên bản mới.

### 5.2. Sổ địa chỉ gồm nhiều mục có định danh riêng

Khách hàng có thể lưu nhiều địa chỉ, đặt nhãn “Nhà”, “Công ty” và lựa chọn địa chỉ mặc định. Mỗi địa chỉ có ID, thời điểm tạo, có thể xóa riêng và được client liên kết tới:

```text
GET    /v1/customers/c_17/addresses
POST   /v1/customers/c_17/addresses
GET    /v1/customers/c_17/addresses/a_8
PATCH  /v1/customers/c_17/addresses/a_8
DELETE /v1/customers/c_17/addresses/a_8
```

Ví dụ tạo một mục mới:

```http
POST /v1/customers/c_17/addresses HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "label": "Công ty",
  "recipient": "Nguyễn An",
  "city": "Hồ Chí Minh",
  "country": "VN"
}
```

Phản hồi có thể là:

```http
HTTP/1.1 201 Created
Location: /v1/customers/c_17/addresses/a_8
Content-Type: application/json
ETag: "address-a_8-v1"

{
  "id": "a_8",
  "label": "Công ty",
  "recipient": "Nguyễn An",
  "city": "Hồ Chí Minh",
  "country": "VN",
  "isDefault": false
}
```

Dù `isDefault` hiển thị trong từng address, **bất biến “mỗi khách hàng tối đa một địa chỉ mặc định”** có thể cần được kiểm soát ở tập địa chỉ của khách, không chỉ trong một hàng. API phải công bố thao tác chọn mặc định và bảo vệ tính nhất quán khi hai client cập nhật đồng thời; không chỉ cho mọi client PATCH `isDefault: true` vào nhiều phần tử mà bỏ qua quy tắc.

### 5.3. Địa chỉ giao hàng của một đơn là snapshot

Đơn `o_204` có thể lưu `deliveryAddress` tại thời điểm đặt hàng:

```json
{
  "id": "o_204",
  "deliveryAddress": {
    "recipient": "Nguyễn An",
    "city": "Hà Nội",
    "country": "VN"
  },
  "status": "CONFIRMED"
}
```

Đây có thể là **snapshot thuộc đơn hàng**, khác `contactAddress` hiện tại trong CRM và khác bản ghi `addresses/a_8` trong sổ địa chỉ. Khi khách sửa địa chỉ mặc định, không tự động ghi đè địa chỉ trên đơn đã xác nhận. Nếu doanh nghiệp cho phép đổi địa chỉ giao hàng trước một mốc xử lý, có thể công bố **yêu cầu thay đổi** có vòng đời riêng:

```http
POST /v1/orders/o_204/delivery-address-change-requests HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access_token>

{
  "newAddress": {
    "recipient": "Nguyễn An",
    "city": "Hải Phòng",
    "country": "VN"
  }
}
```

Khi đó resource mới là **yêu cầu đổi địa chỉ**, không nhất thiết là chính địa chỉ snapshot. Dịch vụ đơn hàng áp dụng quy tắc: đã bàn giao cho hãng vận chuyển thì có thể từ chối. Ví dụ cho thấy mô hình tài nguyên cần dựa vào **hành vi nghiệp vụ**, không chỉ dựa vào trường JSON có cùng tên.

## 6. Ví dụ giỏ hàng: khi dòng hàng nên là tài nguyên con

Giỏ hàng là tài nguyên cha, còn từng dòng hàng có thể được thêm, điều chỉnh số lượng hoặc xóa trước khi chốt đơn. Tài nguyên `cart item` có định danh và thao tác riêng nên có thể phù hợp với URI con.

### 6.1. Biểu diễn giỏ hàng ở mức tổng quan

```http
GET /v1/carts/cart_44 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "cart-cart_44-v9"

{
  "id": "cart_44",
  "currency": "VND",
  "lineCount": 2,
  "totalAmount": 350000,
  "status": "OPEN",
  "_links": {
    "self": { "href": "/v1/carts/cart_44" },
    "items": { "href": "/v1/carts/cart_44/items" }
  }
}
```

Giỏ hàng công bố số dòng và tổng tiền, cùng link đến tập dòng hàng. Trường `_links` chỉ là ví dụ thiết kế riêng: client cần hợp đồng về cách diễn giải; không mặc định đây là một biểu diễn HAL hoàn chỉnh nếu media type chưa được công bố theo HAL.

### 6.2. Truy cập tập và từng phần tử

```http
GET /v1/carts/cart_44/items HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "items": [
    {
      "id": "li_01",
      "productId": "p_101",
      "quantity": 1,
      "unitPrice": 150000
    },
    {
      "id": "li_02",
      "productId": "p_204",
      "quantity": 2,
      "unitPrice": 100000
    }
  ]
}
```

Có thể dùng `GET /v1/carts/cart_44/items/li_02` để lấy riêng một dòng, nếu contract thực sự cần điều đó. Với giỏ hàng rất nhỏ và client luôn cần toàn bộ dòng, việc nhúng danh sách ngay trong GET giỏ hàng cũng hợp lý. **Tạo URI con không bắt buộc phải loại bỏ mọi biểu diễn nhúng hoặc summary.**

### 6.3. Cập nhật một dòng

```http
PATCH /v1/carts/cart_44/items/li_02 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "line-li_02-v4"

{"quantity":3}
```

Giả sử dòng hàng còn được phép chỉnh, server kiểm tra quyền với giỏ `cart_44`, ETag, giới hạn số lượng, khả dụng và quy tắc định giá. Phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "line-li_02-v5"
Cache-Control: private, no-store

{
  "id": "li_02",
  "productId": "p_204",
  "quantity": 3,
  "unitPrice": 100000
}
```

Tổng giỏ sau thay đổi cũng phải được cập nhật theo mô hình nghiệp vụ. **ETag của riêng dòng không tự bảo đảm bất biến toàn giỏ**, chẳng hạn tối đa 10 sản phẩm hoặc hạn mức ngân sách: server còn phải bảo vệ những quy tắc ở mức cha trong một giao dịch hoặc cơ chế nhất quán phù hợp. ETag của biểu diễn giỏ hàng cũng có thể cần thay đổi nếu tổng tiền hoặc số dòng thay đổi.

### 6.4. Khi nào không nên tách từng dòng?

Với một cấu hình nhỏ chỉ có hai thuộc tính `theme` và `locale`, tạo hai URI `/preferences/theme` và `/preferences/locale` có thể làm client phải gửi nhiều request để đọc một màn hình đơn giản, không tạo giá trị nghiệp vụ tương xứng. Một resource `/preferences` với JSON chứa cả hai trường có thể dễ dùng, dễ kiểm soát phiên bản và nhất quán hơn.

Ngược lại, nếu giỏ có hàng nghìn dòng, cần phân trang, tra cứu từng dòng hoặc các dòng có vòng đời riêng, tài nguyên con trở nên hữu ích. Tiêu chí là **nhu cầu thực và chi phí tích hợp**, không phải quy tắc “cứ có mảng là làm endpoint con”.

## 7. Thuộc tính chỉ đọc, dữ liệu tính toán và những hành động cần tài nguyên riêng

Một nhầm lẫn phổ biến: thấy trường trong response thì cho phép client cập nhật trường đó.

Ví dụ:

```json
{
  "id": "o_204",
  "status": "CONFIRMED",
  "totalAmount": 350000,
  "paymentSummary": {
    "status": "CAPTURED",
    "lastSyncedAt": "2026-11-26T08:00:00Z"
  }
}
```

Các dữ liệu cần phân biệt:

- `totalAmount` là **thuộc tính tính toán** của đơn hàng; có thể không được phép PATCH trực tiếp vì phụ thuộc dòng hàng, thuế và giảm giá.
- `status` có thể là thuộc tính của đơn nhưng thay đổi chỉ thông qua **command nghiệp vụ** (xác nhận, hủy, hoàn tất), với kiểm tra quy tắc.
- `paymentSummary` có thể là **bản tóm tắt chỉ đọc** lấy từ hệ thống thanh toán, không phải tài nguyên thanh toán do Orders sở hữu.
- Nếu cần hoàn tiền, API có thể công bố `POST /v1/refund-requests` ở miền chịu trách nhiệm thay vì sửa `paymentSummary.status` thành `REFUNDED`.

Một trường có thể là thuộc tính về **dữ liệu** nhưng không có quyền ghi; một thao tác thay đổi thuộc tính có thể xứng đáng được mô hình hóa bằng **tài nguyên yêu cầu** để lưu tiến trình, kết quả từ chối, lịch sử và cơ chế chống trùng. Đừng suy ra cách cập nhật chỉ từ hình dạng của response.

## 8. URI lồng nhau biểu thị quan hệ, không tự quyết định quyền sở hữu

### 8.1. Quan hệ chứa và định danh trong ngữ cảnh cha

`/v1/carts/cart_44/items/li_02` cho biết dòng `li_02` nằm trong ngữ cảnh giỏ `cart_44`. Cách viết này hữu ích vì client phải biết cha khi thao tác. Khi truy cập, server phải kiểm tra **dòng thực sự thuộc giỏ được chỉ định** và caller có quyền với cả giỏ/dòng cần thao tác. Không chỉ kiểm tra `li_02` tồn tại rồi trả dữ liệu bất kể `cart_44` có khớp hay không.

Một tài nguyên con có thể vẫn có ID toàn cục và URI khác, ví dụ `/v1/cart-items/li_02`; việc chọn một hay cả hai dạng cần dựa vào ngữ nghĩa truy cập, độ ổn định và cách bảo vệ tài nguyên. Không nên mở hai cách ghi không nhất quán cho cùng một đối tượng mà không xác định rõ canonical resource.

### 8.2. Tài nguyên được chuyển sang cha khác thì sao?

Nếu một tài nguyên có thể đổi cha (ví dụ một tài liệu được chuyển từ dự án A sang B), URI `/projects/A/documents/d_5` chứa thông tin quan hệ dễ thay đổi. Khi chuyển dự án, URL cũ có thể không còn chính xác; các liên kết client đã lưu có nguy cơ gãy.

Có thể chọn URI độc lập như `/v1/documents/d_5` làm định danh bền vững, rồi biểu diễn quan hệ `projectId` hoặc cung cấp link đến dự án. Nếu URI lồng là phần bắt buộc, hãy định nghĩa rõ hành vi khi di chuyển: có redirect thích hợp không, thời gian hỗ trợ URL cũ bao lâu, quyền truy cập thay đổi như thế nào. **Đừng coi mọi URI lồng nhau đều là định danh ổn định vĩnh viễn.**

### 8.3. Tránh lồng URI quá sâu

Một đường dẫn như:

```text
/v1/customers/c_17/orders/o_204/items/li_02/shipments/s_11/events/e_9
```

buộc client mang theo rất nhiều danh tính cha, trong khi `shipment` hoặc `event` có thể có nguồn quản lý, vòng đời và quyền riêng. Có thể dùng:

```text
/v1/orders/o_204
/v1/orders/o_204/items
/v1/shipments/s_11
/v1/shipments/s_11/events
```

và cung cấp các link/ID liên kết. Không có quy tắc cố định “được lồng tối đa hai mức”; mục tiêu là **đường dẫn rõ nghĩa, ổn định, dễ phân quyền và phù hợp ranh giới nghiệp vụ**.

### 8.4. Tên URI và cách dùng phương thức

Nên ưu tiên danh từ mô tả tài nguyên, tên tập hợp nhất quán (ví dụ `orders`, `items`, `addresses`). Đừng dùng GET để thực hiện hành động làm thay đổi nghiệp vụ chỉ vì dễ biểu diễn dưới dạng URL `/orders/{id}/cancel`.

Một API có thể đặt tài nguyên yêu cầu dưới cha, chẳng hạn `POST /orders/{id}/cancellation-requests`, rồi trả `Location` của yêu cầu. Điều này cho phép theo dõi vòng đời của **yêu cầu hủy** riêng với bản thân đơn hàng.

## 9. Hợp đồng HTTP khác nhau khi cập nhật thuộc tính và khi thao tác tài nguyên con

| Mục tiêu | Ví dụ API | Điều cần xác định rõ |
|---|---|---|
| Xem hồ sơ cùng địa chỉ liên hệ nhúng | `GET /v1/customers/c_17` | Representation, quyền, cache, fields có thể vắng mặt. |
| Sửa thuộc tính được phép của khách | `PATCH /v1/customers/c_17` | Patch media type, field được ghi, precondition, lỗi validation. |
| Xem sổ địa chỉ | `GET /v1/customers/c_17/addresses` | Bộ lọc, phân trang, giới hạn, quyền xem. |
| Tạo mục địa chỉ | `POST /v1/customers/c_17/addresses` | Quy tắc tạo, validation, `201` và `Location`. |
| Xem một địa chỉ | `GET /v1/customers/c_17/addresses/a_8` | Kiểm tra thuộc cha, ETag, cache. |
| Sửa một địa chỉ | `PATCH /v1/customers/c_17/addresses/a_8` | Quyền, ETag, ngữ nghĩa cập nhật một phần, bất biến liên quan. |
| Xóa một mục được phép | `DELETE /v1/customers/c_17/addresses/a_8` | Khi nào được xóa; xử lý địa chỉ mặc định/đang được dùng. |
| Yêu cầu đổi địa chỉ đơn hàng | `POST /v1/orders/o_204/delivery-address-change-requests` | Trạng thái, quy tắc từ chối, retry/idempotency, URI theo dõi. |
| Xem liên kết đến tài nguyên thanh toán | `GET /v1/orders/o_204` | Trả summary/link; nguồn có thẩm quyền là Payments. |

Một số quy tắc phản hồi thông dụng:

- `200 OK`: trả representation hiện tại hoặc sau cập nhật.
- `201 Created`: tài nguyên mới được tạo; `Location` có thể cung cấp URI mới, cần ổn định trong phạm vi hợp đồng.
- `202 Accepted`: yêu cầu được nhận để xử lý bất đồng bộ, **chưa bảo đảm thao tác nghiệp vụ đã thành công cuối cùng**.
- `204 No Content`: xử lý thành công và không gửi body; client dùng header/GET lại theo hợp đồng nếu cần dữ liệu mới.
- `400 Bad Request` hoặc `422 Unprocessable Content`: request có lỗi cú pháp hoặc không thể xử lý theo ngữ nghĩa đầu vào; phải mô tả rõ.
- `401 Unauthorized`, `403 Forbidden`, `404 Not Found`: xác thực, quyền và tình trạng tài nguyên; không coi URL lồng tự cấp quyền.
- `409 Conflict`: xung đột trạng thái/quy tắc nghiệp vụ; ví dụ không thể xóa địa chỉ mặc định đang được dùng.
- `412 Precondition Failed`: điều kiện như `If-Match` không còn đúng; phù hợp để giải quyết vấn đề lost update.
- `428 Precondition Required`: API có thể yêu cầu client gửi precondition khi cập nhật.

**Không được tự động xem `404` là bằng chứng chắc chắn tài nguyên đã bị xóa**: một số API cố tình che giấu sự tồn tại của tài nguyên mà caller không có quyền, và read model có thể đồng bộ trễ. Mọi trường hợp phải theo chính sách cụ thể của API.

## 10. Tính nhất quán và cập nhật đồng thời

### 10.1. Khi cập nhật thuộc tính cha, một ETag có thể bảo vệ nhiều trường

Nếu `shippingAddress` là thuộc tính của cart, cập nhật qua `PATCH /carts/cart_44` thường làm thay đổi version/ETag của cart. Hai người cùng sửa cart có thể phát sinh xung đột; `If-Match` với strong ETag giúp client tránh ghi đè thay đổi chưa thấy, nếu server thực thi đúng conditional requests.

### 10.2. Khi tách tài nguyên con, bảo vệ từng phần tử chưa phải bảo vệ toàn bộ tập

Hai client cùng muốn đặt địa chỉ mặc định:

- Client A cập nhật `a_8.isDefault = true`.
- Client B cập nhật `a_9.isDefault = true`.

Nếu mỗi địa chỉ có ETag riêng và backend chỉ kiểm tra ETag của từng mục, cả hai có thể cùng thành công, vi phạm bất biến chỉ có **một địa chỉ mặc định**. Server cần thực thi quy tắc tại aggregate/tập địa chỉ hoặc mô hình hóa một thao tác như `PUT /v1/customers/c_17/default-address` với input được định nghĩa rõ.

Tách URI để cập nhật riêng **không tách rời mọi quy tắc nhất quán nghiệp vụ**. Cần xác định ranh giới giao dịch và cách xử lý xung đột trên toàn bộ aggregate liên quan.

### 10.3. Nếu tài nguyên con thuộc miền khác, giao dịch càng cần rõ

Orders có thể giữ `paymentSummary`, còn Payments xác định trạng thái thu tiền. Khi Orders gửi lệnh và timeout, không được tự gán trạng thái `FAILED` chỉ vì không nhận response. Cần định danh ý định, idempotency, endpoint theo dõi kết quả và đối soát nếu kết quả chưa xác định. Mô hình URI và quyền sở hữu phải giúp người triển khai biết **nơi nào có thẩm quyền quyết định kết quả**.

## 11. Bảo mật và cache của tài nguyên con

### 11.1. Không suy ra quyền từ đường dẫn

Một client được phép gọi `GET /v1/customers/c_17` không mặc nhiên được phép chỉnh mọi địa chỉ hoặc xem dữ liệu nhạy cảm trong tất cả tài nguyên con. Khi gọi `/customers/c_17/addresses/a_8`, server cần kiểm tra:

1. Danh tính và phạm vi quyền của caller.
2. Quyền truy cập đối với khách `c_17` và địa chỉ `a_8`.
3. `a_8` thực sự thuộc `c_17` trong ngữ cảnh API.
4. Có được thực hiện **phương thức và hành động** đang yêu cầu không.
5. Việc trả schema/metadata có làm lộ thông tin không cần thiết không.

Một API lồng nhau dễ gặp lỗi kiểm soát quyền ở mức đối tượng (IDOR/BOLA) nếu backend chỉ lấy địa chỉ theo `a_8` rồi bỏ qua quan hệ với `c_17`. Kiểm thử với ID của người dùng khác là yêu cầu thực tế.

### 11.2. Cache theo đúng tài nguyên, biến thể và quyền

Nếu thông tin sản phẩm công khai thay đổi ít, `GET /v1/products/p_204` hoặc một tài nguyên con đọc riêng có thể dùng cache với `Cache-Control` và `ETag` phù hợp. Nhưng địa chỉ khách hàng và giỏ hàng thường là dữ liệu riêng tư: cân nhắc `Cache-Control: private` hoặc `no-store` theo yêu cầu bảo mật; shared cache không được trộn dữ liệu giữa tenant.

Tách tài nguyên con có thể giúp cache từng phần độc lập, nhưng cũng tăng số request/round-trip. Nếu server trả summary của tài nguyên con trong cha, cần định nghĩa **độ mới** của summary. Ví dụ `itemsCount` phải được làm mới nhất quán với việc tạo/xóa item theo cam kết của API; nếu là read model cuối cùng nhất quán, hợp đồng cần mô tả độ trễ.

### 11.3. Tránh đưa dữ liệu nhạy cảm vào URI

Không đặt mật khẩu, token hoặc thông tin cá nhân nhạy cảm vào path/query chỉ vì muốn một thuộc tính có URL riêng: URI có thể xuất hiện trong log, history, analytics và các hệ thống trung gian. Dùng định danh opaque, kiểm soát truy cập và truyền dữ liệu nhạy cảm qua kênh/representation được bảo vệ.

## 12. Cân nhắc hiệu năng và độ lớn hợp đồng

Một API tách quá nhiều tài nguyên thường gây **chatty interface**: để vẽ một màn hình phải gọi khách hàng, địa chỉ, từng dòng giỏ, từng cấu hình, từng ảnh, từng trạng thái. Ngược lại, nhúng mọi thứ trong một response khổng lồ có thể tăng băng thông, gây chậm và khó cache.

| Giải pháp | Khi có ích | Đánh đổi |
|---|---|---|
| Thuộc tính nhúng trong parent representation | Dữ liệu nhỏ, cùng quyền, luôn được đọc cùng cha | Có thể kéo theo thay đổi ETag lớn và tải nhiều dữ liệu không dùng. |
| Tài nguyên con với URI riêng | Có ID, vòng đời và thao tác riêng; cần phân trang hoặc cache tách | Tăng số endpoint và request; cần quản lý nhất quán giữa cha/con. |
| Parent summary + link đến subresource | Màn hình cần tổng quan trước, truy vấn chi tiết khi cần | Client phải xử lý độ mới, tải bổ sung và link không khả dụng. |
| Embedded projection theo tùy chọn | Client cần nội dung con nhưng muốn ít round-trip | Phải giới hạn độ sâu/kích thước; kiểm soát phân quyền và cache khó hơn. |
| Endpoint tổng hợp cho read model | Màn hình cần dữ liệu từ nhiều nguồn, ưu tiên trải nghiệm | Dễ phát sinh dữ liệu trễ; không biến gateway thành nơi sở hữu nghiệp vụ. |

Ví dụ:

```http
GET /v1/orders/o_204?include=items,deliverySummary HTTP/1.1
Host: api.example.test
Accept: application/json
```

Cú pháp `include` trên là **quy ước tự định nghĩa của ví dụ**, không phải tham số bắt buộc trong HTTP. Nếu áp dụng, cần mô tả trường hợp không hợp lệ, kích thước tối đa, quyền của dữ liệu mở rộng, cách cache theo query và mức bảo đảm về độ mới.

**Nguyên tắc:** chọn ranh giới tài nguyên dựa trên nghiệp vụ và quyền thao tác trước; chọn cách nhúng dữ liệu và tối ưu truy vấn như một quyết định về **biểu diễn** sau đó. Hai quyết định liên quan nhưng không đồng nhất.

## 13. Tiến hóa từ thuộc tính thành tài nguyên con mà không làm gãy client

API ban đầu có:

```json
{
  "id": "c_17",
  "contactAddress": {
    "city": "Hà Nội",
    "country": "VN"
  }
}
```

Sau này sản phẩm có sổ địa chỉ nhiều mục với API `/v2/customers/c_17/addresses`. Một cách chuyển tiếp có kiểm soát:

1. **Định nghĩa nghĩa mới trước:** `contactAddress` ban đầu là địa chỉ liên hệ; sổ địa chỉ mới là tập mục đã lưu hay địa chỉ giao hàng mặc định? Không âm thầm đổi nghĩa.
2. **Công bố tập tài nguyên và URI:** thêm `addresses`, `addressId`, link/quan hệ tương ứng và quy tắc thao tác.
3. **Duy trì biểu diễn cũ trong thời gian đã thỏa thuận:** có thể giữ `contactAddress` như projection hoặc alias chỉ đọc, nói rõ nó lấy từ mục nào.
4. **Quy định nguồn ghi chính thức:** tránh việc client cũ sửa `contactAddress` trong khi client mới PATCH một mục address tạo hai nguồn thay đổi xung đột; nếu hỗ trợ cả hai, phải đồng bộ về cùng một quy tắc.
5. **Kiểm thử hai thế hệ client:** đọc/ghi, idempotency, ETag, quyền, cache, danh sách rỗng, địa chỉ mặc định và thay đổi đồng thời.
6. **Thông báo deprecation/version:** chỉ bỏ trường/hành vi cũ theo chính sách đã công bố; không dựa vào “client sẽ tự thích ứng”.

Trong OpenAPI, có thể mô tả schema, operation, status, media type và liên kết như một phần tài liệu triển khai. Tuy vậy, OpenAPI **không tự quyết định ranh giới nghiệp vụ** và không thay thế thỏa thuận về ai có thẩm quyền ghi, tính nhất quán và chuyển đổi dữ liệu.

## 14. Những mẫu thiết kế dễ sai

| Anti-pattern | Vấn đề | Hướng xử lý |
|---|---|---|
| Mỗi trường JSON có một endpoint riêng | API quá vụn, nhiều round-trip và hợp đồng phức tạp | Nhóm thuộc tính có cùng vòng đời trong parent representation. |
| Một mảng lớn luôn nhúng toàn bộ vào parent | Body rất lớn, không phân trang, khó cập nhật phần tử | Cân nhắc collection con và URI từng phần tử. |
| Có object lồng là tự tạo nested resource | Phân chia máy móc theo cấu trúc JSON, không theo nghiệp vụ | Dựa vào định danh, hành vi, quyền và vòng đời. |
| Có ID trong database là tạo URI public | Lộ chi tiết lưu trữ, tạo hợp đồng không cần thiết | Chỉ công bố resource có ý nghĩa với client. |
| Client PATCH `totalAmount` hoặc `paymentStatus` trực tiếp | Vượt qua quy tắc tính tiền hoặc quyền của hệ thống sở hữu | Trả read-only field; thay đổi qua command hợp lệ. |
| Tên URL lồng là bằng chứng quyền truy cập | Dễ đọc/sửa đối tượng của tenant khác | Kiểm tra quyền và quan hệ thực sự cho từng request. |
| Mỗi subresource có ETag nên bỏ qua invariant của parent | Tạo trạng thái tổng thể không hợp lệ | Xác định aggregate boundary và điều kiện đồng thời ở đúng cấp. |
| Khi đổi địa chỉ CRM thì sửa snapshot mọi đơn | Mất ý nghĩa dữ liệu lịch sử, sai nghiệp vụ | Phân biệt địa chỉ hiện tại với địa chỉ tại thời điểm đặt đơn. |
| Dùng URI quá sâu cho đối tượng di chuyển được | Link dễ gãy, khó định tuyến | Chọn URI ổn định và biểu diễn quan hệ qua link/field. |
| Tách resource nhưng cho hai API cùng ghi không có chủ sở hữu | Xung đột, khó audit và đối soát | Quy định nguồn có thẩm quyền và điểm thực thi bất biến. |

## 15. Kiểm thử hợp đồng ở cả cấp thuộc tính và tài nguyên

Khi review một thiết kế mới, hãy kiểm tra các nhóm tình huống:

- **Định danh:** URI con `/customers/c_17/addresses/a_8` có thực sự trỏ đến đúng khách và đúng address không? Khi đổi cha hoặc xóa cha, URI cũ có ý nghĩa gì?
- **Schema và biểu diễn:** dữ liệu nhúng có nhất quán với endpoint đọc riêng không? Những trường tổng hợp như `itemsCount` có ý nghĩa rõ?
- **Phương thức:** GET an toàn; POST tạo mới có kết quả/`Location`; PATCH tuân đúng media type; DELETE xử lý điều kiện nghiệp vụ và mã lỗi.
- **Quyền:** caller được đọc cha nhưng không được chỉnh con; caller khác tenant không được đọc hoặc thay đổi address chỉ bằng đoán ID.
- **Đồng thời:** hai client sửa cùng address dùng ETag cũ; hai client đặt hai địa chỉ mặc định; server giữ đúng invariant.
- **Thất bại mạng:** POST tạo địa chỉ hoặc tạo yêu cầu đổi địa chỉ đã commit nhưng response bị mất; client có cơ chế nhận diện ý định khi retry.
- **Cache:** thay đổi item khiến parent summary/validator có cập nhật theo hợp đồng; dữ liệu riêng tư không được phát qua shared cache.
- **Hiệu năng:** khi tập con có hàng nghìn phần tử, API có giới hạn trang, thứ tự ổn định và thời gian đáp ứng phù hợp.
- **Tương thích:** client dùng schema cũ và client dùng URI con mới có thể cùng vận hành theo chính sách chuyển đổi.

Một contract test có giá trị nên kiểm tra **trạng thái nghiệp vụ thực sự** ngoài HTTP status. Ví dụ, sau hai PATCH đồng thời chọn địa chỉ mặc định, hệ thống không được có hai mục mặc định dù cả hai request có thể đã nhận những response khác nhau.

## 16. Bài tập tình huống: mô hình API cho nền tảng học trực tuyến

Một nền tảng học tập có các dữ kiện sau:

- `Course.title` và `Course.description` được cập nhật cùng nội dung khóa học.
- `Course.lessons` có thể gồm hàng trăm bài, mỗi bài có ID, video, trạng thái xuất bản và quyền chỉnh sửa riêng.
- `Enrollment.progressPercent` được tính từ tiến độ hoàn thành; ứng dụng học viên muốn sửa trực tiếp thành 100%.
- `Enrollment.certificate` chỉ xuất hiện sau khi đạt điều kiện, có số chứng nhận, ngày cấp và có thể tải PDF.
- `Course.tags` là tập nhỏ các nhãn không có danh tính riêng, luôn quản lý cùng khóa học.
- Dịch vụ thanh toán độc lập sở hữu `Invoice` cho việc mua khóa học.

**Câu hỏi:**

1. Dữ kiện nào nên là thuộc tính của course/enrollment, dữ kiện nào đáng cân nhắc tài nguyên con hay tài nguyên liên quan?
2. Đề xuất một nhóm URI cho khóa học, bài học, ghi danh và chứng nhận.
3. Học viên có nên được `PATCH /enrollments/{id}` với `{"progressPercent":100}` không? API thay thế cần dựa vào sự kiện/quy tắc nào?
4. Certificate có thể vẫn được biểu diễn dưới dạng link trong enrollment không, dù có URI riêng?
5. Nếu Invoice ở dịch vụ thanh toán, vì sao không nên cho Courses API trực tiếp sửa `invoice.status`?
6. Kịch bản kiểm thử bảo mật và cập nhật đồng thời nào quan trọng?

**Gợi ý giải quyết:**

- `Course.title`, `description` và `tags` phù hợp làm **thuộc tính/đối tượng giá trị** trong representation khóa học; quyền sửa được giới hạn cho người biên tập.
- `Lesson` có định danh, vòng đời, xuất bản và nội dung riêng nên phù hợp làm resource, ví dụ `/v1/courses/course_1/lessons` và `/v1/courses/course_1/lessons/lesson_9`. Nếu bài học cần dùng ở nhiều khóa, cân nhắc URI ổn định `/v1/lessons/lesson_9` và quan hệ liên kết.
- `progressPercent` là trường **dẫn xuất chỉ đọc**. Ghi tiến độ qua các thao tác được nghiệp vụ cho phép, chẳng hạn `POST /v1/enrollments/enr_7/lesson-completions` với `lessonId` và cơ chế chống trùng, rồi tính lại tiến độ.
- `Certificate` có số/ID, lịch sử và file để tải, nên có thể có URI `/v1/certificates/cert_15`; enrollment cung cấp `certificate` link khi đã cấp. Client không thể tự cấp chứng nhận bằng cách PATCH một cờ.
- Invoice là **tài nguyên liên quan thuộc Payments/Billing**; Courses có thể hiển thị `invoiceSummary` được đồng bộ hoặc link đến invoice, không sở hữu quy tắc ghi nhận thanh toán.
- Kiểm thử quyền học viên với chứng chỉ của người khác, ETag khi biên tập bài học, yêu cầu hoàn thành bài trùng và thay đổi nội dung khóa trong lúc đang có người học.

Bài tập mở rộng: viết một ma trận gồm **dữ kiện – nguồn sở hữu – URI hoặc property – quyền ghi – tính nhất quán – mã lỗi** cho sáu nhóm trên. Sau đó mô tả một thay đổi yêu cầu: khóa học cho phép chuyển bài học sang khóa khác; lựa chọn URI đã đề xuất có còn ổn định không?

## 17. Ghi nhớ

**Thuộc tính** là phần thông tin mô tả tài nguyên trong biểu diễn; **tài nguyên con** có ý nghĩa định danh và hợp đồng tương tác riêng trong ngữ cảnh cha. Một object trong JSON không tự động là resource, cũng như một resource không nhất thiết phải là bảng dữ liệu riêng. Ranh giới nên được quyết định theo **ngữ nghĩa nghiệp vụ, danh tính, vòng đời, quyền, bất biến, nhu cầu đọc và chi phí tích hợp**.

Tài nguyên con có thể dùng URI lồng để thể hiện quan hệ, nhưng **URI lồng không tự cấp quyền và không xác lập hệ thống sở hữu dữ liệu**. Hãy giữ đúng ngữ nghĩa HTTP khi đọc và thay đổi, kiểm soát cập nhật đồng thời, bảo vệ dữ liệu riêng tư, định nghĩa cache và xử lý tình huống mất response. Một hợp đồng API tốt cho phép client sử dụng mô hình đúng mà không cần biết cách server tổ chức database, đồng thời có chiến lược tiến hóa tránh làm gãy tích hợp hiện có.

**Tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (resource, representation, method, status, conditional requests); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (cấu trúc và tham chiếu URI); [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789); [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902); [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả contract HTTP).
