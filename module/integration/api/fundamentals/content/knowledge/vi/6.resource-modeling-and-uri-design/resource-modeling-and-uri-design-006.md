# Biểu diễn quan hệ bằng lồng đường dẫn, tham chiếu và liên kết

## 1. Vì sao quan hệ giữa các tài nguyên là một phần của hợp đồng API?

Một hệ thống bán hàng quản lý **đơn hàng**, **dòng hàng**, **khách hàng** và **kiện giao**. Ứng dụng đối tác có thể cần đọc một đơn cùng các dòng hàng, tra cứu khách hàng của đơn hoặc xem tất cả kiện đang được giao. Chỉ thiết kế `GET /orders/{id}` là chưa đủ: bên gọi còn cần biết **tài nguyên nào liên quan tới tài nguyên nào và cách đi từ đối tượng này sang đối tượng khác**.

Ví dụ một đơn hàng `ORD-5831` có ba dòng hàng và hai kiện giao, thuộc khách hàng `CUS-91`. Có thể biểu diễn các quan hệ đó qua:

1. **Lồng đường dẫn (nested URI):** đưa ngữ cảnh tài nguyên cha vào đường dẫn, chẳng hạn `/orders/ORD-5831/items`.
2. **Tham chiếu bằng định danh (ID reference):** phản hồi có `customerId: "CUS-91"` hoặc `orderId: "ORD-5831"` để bên gọi liên kết dữ liệu.
3. **Liên kết (link):** phản hồi công bố đường dẫn/URL với tên quan hệ, chẳng hạn `links.shipments` trỏ đến tập kiện giao của đơn.

Ba cách này **có thể kết hợp** trong cùng một API. Chúng là lựa chọn thiết kế phần giao diện công khai, không tự quy định dữ liệu được lưu bằng bảng nào hoặc dịch vụ nội bộ nào xử lý.

| Câu hỏi | Tác động đến thiết kế |
| --- | --- |
| Quan hệ là một–một, một–nhiều hay nhiều–nhiều? | Quyết định cần trường tham chiếu, tập hợp con hay tài nguyên quan hệ riêng |
| Đối tượng liên quan có danh tính và vòng đời độc lập không? | Giúp chọn URI chính thức và độ sâu lồng đường dẫn |
| Bên gọi cần chỉ **biết ID**, cần **đọc chi tiết**, hay cần **thay đổi quan hệ**? | Xác định schema, liên kết và endpoint cần công bố |
| Có thể có hàng nghìn đối tượng liên quan không? | Cần phân trang thay vì nhúng toàn bộ danh sách |
| Quyền truy cập đối tượng cha và con có giống nhau không? | Cần kiểm tra phân quyền ở từng tài nguyên, từng thao tác |
| Liên kết/quan hệ có thay đổi theo thời gian không? | Cần quy tắc cập nhật, lỗi, cache và tương thích |

Trong chương **Mô hình tài nguyên và thiết kế URI**, mục tiêu là biến các quan hệ nghiệp vụ thành **hợp đồng điều hướng và truy cập có ý nghĩa** cho người tiêu thụ API. Quyết định này cần cân nhắc cùng HTTP, tính nhất quán, bảo mật, độ tin cậy và hiệu năng của tích hợp.

## 2. Bắt đầu từ mô hình quan hệ nghiệp vụ

Trước khi chọn URL, cần xác định **tài nguyên là gì** và **quan hệ có ý nghĩa gì**. Không nên tự động biến mỗi bảng cơ sở dữ liệu hoặc mỗi khóa ngoại thành một endpoint.

Giả sử:

```mermaid
erDiagram
    CUSTOMER ||--o{ ORDER : "đặt"
    ORDER ||--|{ ORDER_ITEM : "gồm"
    ORDER ||--o{ SHIPMENT : "được giao qua"
    SHIPMENT ||--|{ SHIPMENT_ITEM : "chứa"
    ORDER_ITEM ||--o{ SHIPMENT_ITEM : "được phân bổ"
```

Sơ đồ minh họa:

- Một khách hàng có thể đặt nhiều đơn. Khách hàng có danh tính riêng, không biến mất chỉ vì một đơn bị hủy.
- Một dòng hàng `order item` thường chỉ có ý nghĩa trong **đúng một đơn**. Nó có thể dùng ID chỉ duy nhất trong phạm vi đơn.
- Một kiện giao `shipment` có ID, trạng thái và vòng đời riêng, có thể được hệ thống giao vận hoặc một dịch vụ khác sử dụng. Đơn và kiện có quan hệ, nhưng kiện không nhất thiết là “một trường con” đơn giản của bản ghi đơn.
- Một dòng hàng có thể được phân bổ lên nhiều kiện giao nếu đơn bị chia kiện; một kiện cũng có thể chứa nhiều dòng hàng. Quan hệ ở đây có thể cần **tài nguyên phân bổ** mang thuộc tính số lượng.

Sơ đồ mô tả miền nghiệp vụ, **không buộc API phải sử dụng SQL hoặc đúng năm bảng**. Mô hình API cần thể hiện những gì bên ngoài được phép xem và thao tác.

### 2.1. Phân biệt tài nguyên, quan hệ và biểu diễn

**Tài nguyên** có một danh tính mà client dùng để tham chiếu. **Quan hệ** mô tả cách tài nguyên này liên hệ với tài nguyên khác. **Biểu diễn** là dữ liệu mà API trả về tại một thời điểm, thường dưới dạng JSON.

Một đơn có thể có quan hệ “thuộc khách hàng CUS-91”, dù phản hồi `GET /orders/ORD-5831` chỉ chứa `customerId`. Việc không nhúng đầy đủ đối tượng khách hàng trong JSON **không có nghĩa quan hệ không tồn tại**. Ngược lại, việc response nhúng `customer` không nhất thiết biến khách hàng thành tài nguyên sống phụ thuộc vào đơn.

Các quan hệ nên được mô tả rõ:

| Loại quan hệ | Ví dụ | Câu hỏi bổ sung |
| --- | --- | --- |
| Một–một / tùy chọn | Một đơn có thể có một hóa đơn hiện hành | Hóa đơn chưa tồn tại biểu diễn là `null`, thiếu trường hay không có link? |
| Một–nhiều | Một đơn gồm nhiều dòng hàng | Dòng hàng có ID riêng không? Có thể phân trang hoặc sửa từng dòng không? |
| Nhiều–một | Nhiều đơn thuộc một khách hàng | Client cần ID khách hàng hay được phép truy cập hồ sơ? |
| Nhiều–nhiều | Nhiều người dùng thuộc nhiều dự án | Quan hệ thành viên có thêm `role`, `joinedAt` hay trạng thái không? |
| Theo ngữ cảnh hoặc thời điểm | Một kiện được phân cho đối tác giao vận tại từng thời điểm | Ai có quyền xem quan hệ cũ và mới, lúc nào quan hệ có hiệu lực? |

## 3. Lồng đường dẫn: khi quan hệ cung cấp ngữ cảnh rõ ràng

**Nested URI** đưa định danh của một tài nguyên có vai trò cha hoặc ngữ cảnh vào đường dẫn của tài nguyên liên quan.

```http
GET /v1/orders/ORD-5831/items HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Trong ví dụ, `/orders/ORD-5831/items` là tập hợp dòng hàng **thuộc đơn ORD-5831**, không phải toàn bộ dòng hàng của mọi đơn. Nếu muốn lấy một dòng hàng:

```http
GET /v1/orders/ORD-5831/items/ITEM-2 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Phản hồi minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ITEM-2",
  "orderId": "ORD-5831",
  "sku": "SKU-1024",
  "quantity": 3,
  "unitPrice": 150000,
  "currency": "VND"
}
```

Đường dẫn giúp client hiểu quan hệ “dòng hàng ITEM-2 trong đơn ORD-5831”. Nó cũng cho phép dịch vụ **kiểm tra ID cha–con có thực sự tương ứng không**, bên cạnh kiểm tra quyền truy cập.

### 3.1. Khi lồng đường dẫn phù hợp

Ưu tiên xem xét lồng đường dẫn khi:

- Tài nguyên con **không có ý nghĩa độc lập** hoặc danh tính của nó chỉ duy nhất trong phạm vi tài nguyên cha.
- Client thường bắt đầu từ tài nguyên cha, rồi muốn liệt kê hoặc thao tác trên những phần của nó.
- Quan hệ chứa đựng/ngữ cảnh là ổn định và tạo nên cách người sử dụng nhận diện đối tượng.
- Quy tắc nghiệp vụ gắn với tài nguyên cha: sửa dòng hàng của đơn đã `CONFIRMED` bị từ chối, dù dòng hàng có schema hợp lệ.

Ví dụ:

```text
GET    /v1/orders/{orderId}/items
GET    /v1/orders/{orderId}/items/{itemId}
POST   /v1/orders/{orderId}/items
PATCH  /v1/orders/{orderId}/items/{itemId}
DELETE /v1/orders/{orderId}/items/{itemId}
```

Các endpoint này **không mặc nhiên phải tồn tại** cùng nhau: API chỉ nên công bố thao tác phù hợp quyền và vòng đời đơn hàng. Ví dụ, khi đơn đã xác nhận, không cho sửa dòng hàng trực tiếp nếu nghiệp vụ yêu cầu tạo yêu cầu điều chỉnh riêng.

### 3.2. Khi đường dẫn lồng chỉ là “cửa sổ quan hệ”

Một kiện giao có thể có URI chính thức:

```text
GET /v1/shipments/SHP-9027
```

Nhưng bên gọi cũng cần liệt kê kiện theo đơn:

```text
GET /v1/orders/ORD-5831/shipments
```

Điều này **không bắt buộc** phải có URI chính thức thứ hai là `/orders/ORD-5831/shipments/SHP-9027`. Endpoint lồng `/orders/{id}/shipments` có thể là **một collection được lọc theo ngữ cảnh đơn**, còn từng kiện vẫn được định danh qua `/shipments/{id}`.

Nếu dịch vụ cũng công bố endpoint lồng cho từng kiện, cần xác định nó là **đường dẫn thay thế/alias** hay là một **tài nguyên quan hệ khác**. Hai đường dẫn trả cùng kiểu JSON không tự bảo đảm tương đương về quyền, cache hoặc phiên bản. Nên đặt quy ước URI chính thức để các bên không nhầm về danh tính.

### 3.3. Tránh lồng quá sâu

Đường dẫn sau thường gây phụ thuộc không cần thiết:

```text
/v1/customers/CUS-91/orders/ORD-5831/shipments/SHP-9027/events/EVT-8
```

Nó mang theo nhiều định danh trung gian, tăng độ phức tạp kiểm tra quan hệ và khiến client khó dùng sự kiện nếu cần tra cứu độc lập. Nếu `EVT-8` có ID toàn cục và vòng đời riêng, có thể cân nhắc:

```text
GET /v1/shipment-events/EVT-8
GET /v1/shipments/SHP-9027/events
```

Không có giới hạn “tối đa hai cấp” do HTTP bắt buộc. Nhưng **lồng càng sâu thì càng phải chứng minh các cấp thực sự cần thiết** cho danh tính, ngữ cảnh hoặc chính sách truy cập. Đường dẫn ngắn không tự động tốt hơn nếu làm mất một quan hệ quan trọng của hợp đồng.

## 4. Tham chiếu ID: thể hiện quan hệ bằng dữ liệu

**Tham chiếu bằng ID** giúp một tài nguyên chỉ ra đối tượng liên quan mà không cần nhúng đầy đủ biểu diễn của đối tượng đó.

Ví dụ đơn hàng:

```json
{
  "id": "ORD-5831",
  "customerId": "CUS-91",
  "status": "CONFIRMED",
  "itemCount": 3,
  "shipmentIds": ["SHP-9027", "SHP-9028"]
}
```

Các trường này mang ý nghĩa khác nhau:

- `customerId` là tham chiếu **nhiều–một** từ đơn đến khách hàng.
- `shipmentIds` là danh sách những kiện liên quan **theo thời điểm phản hồi**, nhưng với quan hệ có thể lớn hoặc thay đổi liên tục, không nên mặc định nhúng danh sách ID đầy đủ.
- `itemCount` là dữ liệu tổng hợp, **không thay thế** collection `/orders/{id}/items` nếu client cần từng dòng hàng.

Bên gọi biết ID chưa có nghĩa được phép đọc tài nguyên tương ứng. Nếu họ chỉ được xem đơn mà không được đọc hồ sơ khách hàng, API có thể chỉ trả một mã tham chiếu cần cho nghiệp vụ mà **không cung cấp quyền** gọi `GET /customers/CUS-91`.

### 4.1. Tính ổn định và phạm vi của ID

Một hợp đồng cần nêu ID được hiểu trong phạm vi nào:

| Kiểu định danh | Ví dụ | Hệ quả |
| --- | --- | --- |
| Duy nhất toàn API | `shipmentId = SHP-9027` | Có thể nhận diện kiện qua `/shipments/SHP-9027` |
| Chỉ duy nhất trong cha | `itemId = 2` trong `orderId = ORD-5831` | Cần **cặp** `(orderId, itemId)` để định danh dòng hàng |
| Do client tạo | `clientOrderId = SHOP-5831` | Cần quy tắc chống trùng, phạm vi danh tính và cách đối chiếu ID server |
| Do bên thứ ba cấp | `carrierTrackingId = CT-771` | Không tự xem là ID chính thức của tài nguyên nội bộ; định rõ không gian tên |

ID có thể là chuỗi, số hoặc kiểu khác tùy API. Định nghĩa nó là `string` giúp bảo toàn các tiền tố, số 0 đầu và tránh rủi ro chuyển đổi số lớn ở một số ngôn ngữ, nhưng **không có nghĩa mọi ID phải là chuỗi**. Quan trọng là ID ổn định và không bị tái sử dụng sai ý nghĩa theo hợp đồng.

Không nên để client dựa vào thứ tự tăng dần của ID để suy ra quyền, thời gian tạo hoặc số lượng đối tượng. ID khó đoán giúp giảm một số kiểu dò quét, nhưng **không thay thế phân quyền**.

### 4.2. Quy định thế nào khi quan hệ chưa tồn tại hoặc bị thay đổi

Ví dụ một đơn chưa được tạo kiện. Hợp đồng có thể quy định:

```json
{
  "id": "ORD-5831",
  "primaryShipmentId": null
}
```

`null` nghĩa là hiện **không có kiện chính**; nếu trường bị bỏ hẳn khỏi response, cần nói rõ đó là trường tùy chọn, dữ liệu bị ẩn do quyền, hay API phiên bản cũ không hỗ trợ. Không nên buộc client tự đoán `null`, mảng rỗng và trường không xuất hiện có cùng nghĩa.

Nếu đối tác giao vận thay đổi, `carrierId` có thể đổi trong response. Hợp đồng cần xác định quan hệ nào có thể thay đổi, điều kiện cập nhật, thời điểm có hiệu lực và cách client tránh dùng tham chiếu cũ để đưa ra quyết định nhạy cảm.

### 4.3. Hạn chế nhúng danh sách ID khổng lồ

Để trả mọi kiện liên quan, trường `shipmentIds` có thể tăng tới hàng nghìn phần tử; nó làm response đơn hàng phình to và có thể mất nhất quán so với lần tra cứu riêng. Nếu bên gọi chỉ cần biết có kiện hay không, `shipmentCount` có thể đủ. Nếu cần duyệt kiện, dùng collection có phân trang:

```http
GET /v1/orders/ORD-5831/shipments?limit=20 HTTP/1.1
Host: orders.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Một response minh họa:

```json
{
  "data": [
    {"id": "SHP-9027", "status": "IN_TRANSIT"},
    {"id": "SHP-9028", "status": "PREPARING"}
  ],
  "nextCursor": null
}
```

Với danh sách dài, `nextCursor` có thể là một giá trị opaque. Phải công bố thứ tự và điều kiện phân trang, tính ổn định khi dữ liệu thay đổi, quyền liệt kê và giới hạn trang. Ví dụ không có con trỏ tiếp theo nghĩa là không còn trang tiếp **theo kết quả truy vấn đang được thực hiện**, không mặc định quan hệ sẽ không thay đổi về sau.

## 5. Liên kết: trả cách điều hướng cùng với dữ liệu

Một **link** không chỉ nói “đối tượng nào có liên quan” mà còn cho biết **bên gọi có thể truy cập đâu để lấy biểu diễn hoặc thực hiện hành động được công bố**. API có thể dùng relative URI, absolute URL hoặc các kiểu biểu diễn liên kết có quy ước cụ thể.

Ví dụ phản hồi có liên kết:

```json
{
  "id": "ORD-5831",
  "status": "CONFIRMED",
  "customerId": "CUS-91",
  "links": {
    "self": "/v1/orders/ORD-5831",
    "items": "/v1/orders/ORD-5831/items",
    "shipments": "/v1/orders/ORD-5831/shipments",
    "customer": "/v1/customers/CUS-91"
  }
}
```

Trong hợp đồng minh họa:

- `self` trỏ đến **URI chính thức của đơn**.
- `items` và `shipments` trỏ đến **tập hợp liên quan**.
- `customer` chỉ cách yêu cầu hồ sơ khách hàng, **không chứng minh client có quyền xem hồ sơ đó**.

Tên khóa `links` và các quan hệ như `self`, `shipments` ở đây là **quy ước của API ví dụ**. Các chuẩn biểu diễn như HAL, JSON:API hoặc những media type hypermedia khác có cấu trúc và ngữ nghĩa link riêng. Nếu chọn một chuẩn cụ thể, phải tuân thủ chuẩn đó; không tự gọi mọi JSON có trường `links` là JSON:API hoặc HATEOAS đầy đủ.

### 5.1. ID reference và link khác nhau thế nào?

| Thành phần | ID reference | Link |
| --- | --- | --- |
| Đem lại thông tin chính | Định danh tài nguyên liên quan | Vị trí hoặc cách điều hướng đến quan hệ/tài nguyên |
| Client muốn gọi tiếp | Thường cần biết quy tắc tạo URL hoặc dùng lookup endpoint | Có thể sử dụng URI được công bố theo quy tắc hợp đồng |
| Khi đổi cấu trúc URI | ID có thể giữ nguyên; client ghép URL thủ công có thể hỏng | Server có thể trả link đích mới, nếu client thực sự đi theo link |
| Khi tài nguyên không được phép đọc | ID có thể vẫn được cung cấp cho mục đích đối chiếu | Có thể ẩn link hoặc vẫn trả link rồi từ chối truy cập tùy chính sách |
| Có tự bảo đảm quyền truy cập? | Không | Không, trừ khi link chứa cơ chế cấp quyền đặc biệt đã được thiết kế rõ |

Không nhất thiết phải chọn **một trong hai**. Một số client cần ID để lưu tham chiếu, một số cần link để điều hướng. Nhưng nếu dùng cả hai, phải làm rõ **nguồn chân lý của quan hệ** và bảo đảm chúng không mâu thuẫn, ví dụ `customerId` trỏ tới CUS-91 trong khi `links.customer` lại dẫn tới CUS-17.

### 5.2. Link relation có ngữ nghĩa, không chỉ là URL

Một phản hồi có thể mô tả quan hệ theo kiểu tường minh:

```json
{
  "id": "SHP-9027",
  "links": [
    {"rel": "self", "href": "/v1/shipments/SHP-9027"},
    {"rel": "order", "href": "/v1/orders/ORD-5831"},
    {"rel": "events", "href": "/v1/shipments/SHP-9027/events"}
  ]
}
```

`rel` cho biết **vì sao** URI này liên quan đến tài nguyên hiện tại. Cần công bố ý nghĩa, số lượng và khả năng xuất hiện của từng relation. Chẳng hạn `order` có thể trỏ tới đúng một đơn, còn `events` có thể là tập hợp cần phân trang.

Nếu API có các link hành động như `cancel` hoặc `confirm`, hợp đồng còn cần nêu **HTTP method, schema request, điều kiện hiển thị và hành vi**. Chỉ thấy link `confirm` trong response không đủ để tự suy ra có thể gọi bằng `GET` hay hành động sẽ luôn thành công: server vẫn có thể cần kiểm tra trạng thái và quyền tại thời điểm nhận lệnh.

### 5.3. URI tương đối, URL tuyệt đối và chính sách theo dõi link

Với `/v1/orders/ORD-5831`, đây là **absolute-path reference**, cần được client phân giải với scheme và authority của API theo quy tắc URI. Một URL tuyệt đối như `https://orders.example.test/v1/orders/ORD-5831` ghi rõ cả origin. Lựa chọn phụ thuộc client, kiến trúc gateway, tên miền và khả năng triển khai đa môi trường.

Không nên ghép thủ công các phần đường dẫn từ một ID mà không encode đúng; nếu ID có ký tự đặc biệt, client phải tạo path segment theo quy tắc URI và endpoint. Đồng thời, **không tự động gọi mọi URL do response hoặc dữ liệu người dùng cung cấp**: client server–server cần chính sách cho phép origin/đích truy cập để tránh gửi credential đến miền lạ hoặc tạo lỗ hổng SSRF. Đặc biệt không chuyển bearer token của API hiện tại sang một origin khác nếu không có thỏa thuận xác thực thích hợp.

### 5.4. Liên kết và HATEOAS

**Hypermedia as the Engine of Application State (HATEOAS)** là ý tưởng client có thể khám phá những tương tác tiếp theo từ các liên kết và điều khiển được trả trong biểu diễn, thay vì tự ghép mọi URI và đoán mọi thao tác. Một API có `links` là bước hướng tới điều hướng bằng liên kết; mức hỗ trợ hypermedia thực tế còn phụ thuộc media type, relation, method và cách mô tả hành động.

Không cần áp dụng HATEOAS đầy đủ cho mọi API tích hợp. Nếu đội client và server dùng OpenAPI hoặc một SDK được quản lý chung, tham chiếu ID và endpoint cố định vẫn có thể là một hợp đồng tốt. Điều quan trọng là **quy tắc nào được cam kết ổn định, client cần dựa vào ID hay link và việc thay đổi được thông báo như thế nào**.

## 6. Quan hệ nhiều–nhiều: đôi khi bản thân quan hệ là tài nguyên

Giả sử một nền tảng quản lý dự án có các tài nguyên:

```text
/v1/projects/PRJ-17
/v1/users/USR-42
```

Một người dùng có thể tham gia nhiều dự án, một dự án có nhiều người dùng. Bản thân quan hệ “người dùng tham gia dự án” còn chứa `role`, `joinedAt` và `status`. Nếu chỉ trả mảng `userIds`, API có thể không đủ thông tin để quản lý mối quan hệ.

Lúc này, **membership** có thể là một tài nguyên thuộc ngữ cảnh dự án:

```text
GET    /v1/projects/PRJ-17/members
GET    /v1/projects/PRJ-17/members/USR-42
PUT    /v1/projects/PRJ-17/members/USR-42
PATCH  /v1/projects/PRJ-17/members/USR-42
DELETE /v1/projects/PRJ-17/members/USR-42
```

Đường dẫn `members/USR-42` định danh **quan hệ thành viên của USR-42 trong PRJ-17**, không phải toàn bộ tài nguyên người dùng `/users/USR-42`. Xóa quan hệ không đồng nghĩa xóa tài khoản người dùng.

Phản hồi minh họa:

```json
{
  "projectId": "PRJ-17",
  "userId": "USR-42",
  "role": "REVIEWER",
  "joinedAt": "2026-11-27T08:30:00Z",
  "links": {
    "self": "/v1/projects/PRJ-17/members/USR-42",
    "project": "/v1/projects/PRJ-17",
    "user": "/v1/users/USR-42"
  }
}
```

### 6.1. Thêm, sửa và bỏ quan hệ với HTTP

Một hợp đồng ví dụ cho **thiết lập quan hệ thành viên tại URI đã biết**:

```http
PUT /v1/projects/PRJ-17/members/USR-42 HTTP/1.1
Host: projects.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"role": "REVIEWER"}
```

Nếu tạo quan hệ mới thành công, API có thể trả `201 Created` với `Location`; nếu thay thế biểu diễn quan hệ đã tồn tại, có thể trả `200 OK` hoặc `204 No Content` tùy hợp đồng. `PUT` là idempotent về **hiệu ứng dự kiến**: gửi lại cùng yêu cầu không được tạo thêm một quan hệ thứ hai. Điều đó **không** ngăn server ghi log mỗi lần gọi.

Nếu chỉ thay `role`, API có thể hỗ trợ `PATCH` và quy định định dạng patch cụ thể. Khi cần chống ghi đè thay đổi đồng thời, dùng một cơ chế như ETag/`If-Match`; `412 Precondition Failed` thường biểu thị phiên bản không còn khớp.

```http
DELETE /v1/projects/PRJ-17/members/USR-42 HTTP/1.1
Host: projects.example.test
Authorization: Bearer <access-token>
```

Đây là yêu cầu **xóa quan hệ**, không xóa `/users/USR-42`. Nếu quan hệ chưa tồn tại, API có thể trả `204` hoặc `404` theo chính sách đã công bố; `DELETE` vẫn mang tính idempotent về hiệu ứng mong muốn. Bên cung cấp phải kiểm tra quyền thay đổi thành viên, không chỉ quyền đọc dự án.

### 6.2. Khi quan hệ cần ID riêng

Nếu một người tham gia dự án nhiều lần với lịch sử gia nhập/rời khỏi, có thể cần tài nguyên `project-memberships/{membershipId}` độc lập. Ví dụ:

```text
GET /v1/project-memberships/MBR-7001
GET /v1/projects/PRJ-17/memberships
```

Một ID riêng giúp theo dõi mỗi lần tham gia, thời gian hiệu lực và audit. **Danh tính của quan hệ** phải dựa trên mô hình nghiệp vụ, không phải chỉ vì cơ sở dữ liệu có bảng nối nhiều–nhiều.

## 7. Lồng đường dẫn, tham chiếu, liên kết và nhúng dữ liệu: cách phối hợp

Ngoài ba cách biểu diễn trọng tâm, API còn có thể **nhúng (embed)** một phần biểu diễn của tài nguyên liên quan vào response để giảm số lần gọi mạng.

Ví dụ trả đơn với một số dữ liệu tổng hợp:

```json
{
  "id": "ORD-5831",
  "customer": {
    "id": "CUS-91",
    "displayName": "Khach hang 91"
  },
  "shipmentCount": 2,
  "links": {
    "self": "/v1/orders/ORD-5831",
    "shipments": "/v1/orders/ORD-5831/shipments"
  }
}
```

`customer` ở đây là một **biểu diễn rút gọn** phục vụ trang đơn hàng, không nhất thiết là toàn bộ hồ sơ. Bên gọi cần biết dữ liệu này có thể cũ đến mức nào và có được phép sử dụng như nguồn chuẩn cho thao tác khác không.

| Phương án | Khi hữu ích | Cái giá hoặc giới hạn |
| --- | --- | --- |
| Nested URI | Duyệt/tác động lên các đối tượng trong phạm vi cha | Dễ phụ thuộc cấu trúc cha nếu lồng quá sâu |
| ID reference | Đối chiếu, lưu quan hệ, đồng bộ dữ liệu giữa hệ thống | Client cần cách tra cứu hoặc hiểu ID, chưa có dữ liệu chi tiết |
| Link | Điều hướng, giảm việc client tự ghép URI | Cần quy ước relation, origin, quyền và khả năng thay đổi link |
| Nhúng biểu diễn | Tránh một số lần gọi phụ, hỗ trợ màn hình cần dữ liệu gọn | Response lớn, dữ liệu lặp hoặc cũ, cần kiểm soát quyền từng trường |

Đừng nhúng toàn bộ đồ thị `order → shipments → events → ...` vô hạn vì dễ sinh response rất lớn, vòng tham chiếu và lộ dữ liệu. Ngược lại, buộc client thực hiện hàng trăm lần gọi chỉ để vẽ một danh sách cũng gây vấn đề hiệu năng. Có thể dùng **biểu diễn tóm tắt**, **endpoint lấy theo lô**, **tùy chọn include được giới hạn**, hoặc collection riêng có phân trang theo nhu cầu thực tế.

### 7.1. Tránh N+1 request

Giả sử một trang hiển thị 50 đơn hàng. Nếu API trả 50 `customerId` và client gọi tiếp 50 lần `GET /customers/{id}`, tổng số request có thể thành 51; với nhiều tài nguyên liên quan, số lượng còn tăng nữa. Có thể cải thiện bằng cách:

- Trả trường tóm tắt `customerDisplayName` nếu được phép và có quy tắc độ tươi dữ liệu.
- Hỗ trợ endpoint tra cứu theo lô một tập ID với giới hạn kích thước, lỗi từng phần và phân quyền theo từng ID.
- Cho phép `include=customer` hoặc một cơ chế mở rộng có kiểm soát nếu nó thuộc hợp đồng.
- Phân trang collection và chỉ tải dữ liệu bổ sung khi người dùng thực sự mở chi tiết.

Đổi lại, một response có quá nhiều dữ liệu nhúng sẽ tiêu tốn băng thông, công xử lý và tăng nguy cơ lộ dữ liệu không cần thiết. Bên cung cấp nên thống nhất nhu cầu với consumer thay vì mở rộng vô giới hạn.

### 7.2. Cache và tính nhất quán giữa các biểu diễn

`GET /orders/ORD-5831` và `GET /orders/ORD-5831/shipments` có thể được cache độc lập. Khi phát sinh kiện mới, dữ liệu ở hai endpoint có thể khác nhau tạm thời nếu hệ thống có độ trễ đồng bộ/cache. Hợp đồng cần nêu mức độ tươi dữ liệu quan trọng, quy tắc ETag/cache hoặc phương án xác nhận tại thời điểm ra quyết định.

**ETag của đơn hàng không tự động đại diện cho phiên bản của cả tập shipment** nếu hai tài nguyên được quản lý riêng. Một thay đổi trong quan hệ có thể cần cập nhật bộ đếm `shipmentCount`, vô hiệu hóa cache hoặc phát hành sự kiện thay đổi. Cần tránh đưa ra lời hứa tính nhất quán tức thời mà phần triển khai không đáp ứng.

## 8. Bảo mật: đường dẫn và link không cấp quyền tự động

Trong tích hợp API, mô hình quan hệ ảnh hưởng trực tiếp tới **phân quyền cấp đối tượng**. Một URL có cả `orderId` và `itemId` không bảo đảm client được xem dòng hàng đó chỉ vì đã biết hai mã.

Ví dụ client gọi:

```http
GET /v1/orders/ORD-5831/items/ITEM-2 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

Server phải kiểm tra:

1. Token/danh tính gọi hợp lệ và có quyền thực hiện thao tác đọc.
2. Người gọi được phép truy cập đơn `ORD-5831`.
3. `ITEM-2` **thực sự thuộc** `ORD-5831`.
4. Các giới hạn dữ liệu áp dụng cho chính dòng hàng, chẳng hạn quyền xem giá vốn hay thông tin cá nhân.

Nếu `ITEM-2` thuộc đơn khác, API cần từ chối theo chính sách đã công bố, ví dụ `404` để không tiết lộ sự tồn tại hoặc `403` nếu phù hợp. **Không được trả dữ liệu chỉ vì tìm thấy `ITEM-2` bằng ID rồi bỏ qua ngữ cảnh `ORD-5831`**. Đây là một dạng rủi ro *Broken Object Level Authorization* (BOLA/IDOR).

### 8.1. Link chỉ là gợi ý điều hướng

Phản hồi có `links.customer` không có nghĩa client có quyền mở hồ sơ khách hàng. API có thể ẩn link không phù hợp quyền nhằm cải thiện trải nghiệm, nhưng endpoint đích **vẫn phải kiểm tra quyền mỗi lần nhận request**. Quyền có thể thay đổi sau khi response được tạo.

Với **signed URL** hoặc liên kết có token truy cập trong URL, chính link có thể trở thành một dạng credential; phải áp dụng thời hạn, phạm vi quyền, chính sách chia sẻ và bảo vệ log phù hợp. Không đối xử signed URL như một link công khai thông thường.

### 8.2. Định danh liên hệ giữa các tenant và đối tác

Một đối tác giao hàng có thể đọc `/orders/ORD-5831/shipments` nhưng chỉ được xem các kiện **được phân công cho họ**. Vì vậy, danh sách có thể là tập con của toàn bộ quan hệ nghiệp vụ. Hợp đồng cần làm rõ ý nghĩa của tập kết quả theo quyền để client không suy ra “không có kiện” đồng nghĩa “đơn chưa phát sinh kiện”.

Đối với hệ thống đa tenant, ID có thể trùng giữa tenant nếu phạm vi định danh khác nhau; lúc đó URI có thể cần tenant context hoặc danh tính tenant lấy từ credential. Không bao giờ chỉ tin `tenantId` do client điền để xác định quyền. Đường dẫn mô tả ngữ cảnh, còn danh tính và quan hệ phân quyền phải được xác minh bằng nguồn tin cậy.

## 9. Ảnh hưởng tới lỗi HTTP, thay đổi quan hệ và tương thích

Một hợp đồng quan hệ cần có hành vi rõ khi tài nguyên hoặc liên kết không tồn tại, không còn phù hợp hay bị thay đổi:

| Tình huống | Hành vi/mã HTTP thường gặp trong API minh họa | Điều client cần hiểu |
| --- | --- | --- |
| Không có đơn `ORD-5831` | `404 Not Found` | Đơn không tìm thấy hoặc bị che theo quyền |
| Dòng hàng không thuộc đơn được nêu trong nested URI | `404` hoặc `403` theo chính sách | Không được trả nhầm dòng của đơn khác |
| Người dùng đã xác thực nhưng không có quyền đọc relation | `403` hoặc `404` che giấu | Biết ID hoặc link không cấp quyền |
| Tạo thành viên mới thành công qua `PUT` | `201 Created` | Quan hệ mới đã được tạo, có URI định danh |
| Bỏ quan hệ thành viên thành công | `204 No Content` hoặc kết quả phù hợp hợp đồng | Tài nguyên người dùng vẫn tồn tại |
| Thay đổi quan hệ khi trạng thái nghiệp vụ không cho phép | Có thể `409 Conflict` | Thay đổi bị từ chối vì bất biến nghiệp vụ |
| `If-Match` không còn khớp khi cập nhật | `412 Precondition Failed` | Cần đọc phiên bản mới, đánh giá lại thay đổi |
| Danh sách quá lớn | Phân trang, giới hạn `limit` | Không mặc định sẽ nhận toàn bộ đối tượng cùng lúc |

Tương thích ngược cũng cần đánh giá ở cả ba cách biểu diễn:

- **Thay nested URI:** đổi `/orders/{id}/items` thành `/order-items?orderId=...` có thể khiến client đang gọi URL cũ hỏng, dù dữ liệu JSON giữ nguyên.
- **Thay ID reference:** đổi tên `customerId`, đổi kiểu hoặc thay phạm vi duy nhất của ID có thể phá vỡ phép đối chiếu của client.
- **Thay link:** đổi tên relation `shipments`, đổi quy tắc absolute/relative URI hoặc bỏ link đang được sử dụng có thể phá vỡ client theo link.
- **Thay ý nghĩa quan hệ:** chuyển `shipmentIds` từ “tất cả kiện” thành “kiện đang giao” là thay đổi ngữ nghĩa, dù JSON vẫn là mảng chuỗi.
- **Thay nhúng dữ liệu:** loại bỏ các trường tóm tắt mà client đang dựa vào hoặc tăng độ trễ dữ liệu ngoài cam kết có thể ảnh hưởng nghiệp vụ.

Nếu cần thay đổi không tương thích, cần công bố hợp đồng mới hoặc duy trì khả năng sử dụng đường dẫn/biểu diễn cũ trong thời gian chuyển đổi, kèm thông báo và kiểm thử. Một redirect có thể phù hợp cho một số trường hợp `GET`, nhưng **không nên coi redirect là giải pháp phổ quát cho mọi phương thức ghi**, vì hành vi giữ method/body và cơ chế xác thực phải được xét theo mã redirect và client.

## 10. Quy trình thiết kế quan hệ từng bước

Giả sử phải thiết kế API cho một nền tảng học trực tuyến gồm `courses`, `lessons`, `learners` và `enrollments`. Có thể tiến hành:

1. **Nêu nhu cầu consumer:** cần xem bài thuộc khóa học, xem học viên đã ghi danh, đổi trạng thái ghi danh hay lấy hồ sơ học viên?
2. **Xác định tài nguyên và vòng đời:** bài học có chỉ tồn tại trong một khóa không? Ghi danh có trạng thái, thời gian bắt đầu và ngày hết hạn riêng không?
3. **Xác định cardinality:** khóa học gồm nhiều bài; một học viên ghi danh nhiều khóa; một khóa có nhiều học viên.
4. **Chọn URI chính thức:** `/courses/{courseId}`, `/learners/{learnerId}`; `/courses/{courseId}/lessons/{lessonId}` phù hợp nếu bài chỉ có danh tính trong khóa; `/enrollments/{enrollmentId}` nếu ghi danh là tài nguyên độc lập.
5. **Chọn tham chiếu và link trong biểu diễn:** `courseId`, `learnerId`, `links.course`, `links.lessons` và `links.enrollment` tùy nhu cầu và quyền.
6. **Đặt quy tắc đọc/ghi quan hệ:** ai được tạo/hủy ghi danh, có thể chuyển khóa không, cập nhật có cần `If-Match` không, xóa quan hệ có xóa người học không?
7. **Đảm bảo bảo mật và hiệu năng:** phân quyền theo khóa, người học; giới hạn danh sách, phân trang, không lộ thông tin cá nhân của toàn bộ người học trong một lớp.
8. **Ghi hợp đồng và kiểm thử:** schema request/response, mã lỗi, danh tính canonical URI, ý nghĩa trường và relation, giới hạn tương thích.

### 10.1. Ví dụ biểu diễn quan hệ ghi danh

```json
{
  "id": "ENR-7001",
  "courseId": "CRS-101",
  "learnerId": "LRN-44",
  "status": "ACTIVE",
  "enrolledAt": "2026-11-27T08:00:00Z",
  "links": {
    "self": "/v1/enrollments/ENR-7001",
    "course": "/v1/courses/CRS-101",
    "learner": "/v1/learners/LRN-44"
  }
}
```

Mô hình này kết hợp ID cho đối chiếu và link cho điều hướng, đồng thời coi **ghi danh là một tài nguyên có trạng thái riêng**. Nếu consumer chỉ cần danh sách bài học của một khóa, `GET /courses/CRS-101/lessons` vẫn là một nested collection phù hợp. Các lựa chọn được đưa ra từ **nhu cầu và vòng đời tài nguyên**, không phải từ mong muốn làm URL “giống REST” theo hình thức.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
| --- | --- |
| “Có khóa ngoại trong DB thì phải tạo nested URI.” | Cấu trúc API dựa trên nhu cầu và ngữ nghĩa công khai, không bắt buộc phản chiếu schema DB. |
| “Đã dùng nested URI thì đối tượng con không thể có URI riêng.” | Một nested collection có thể dùng để liệt kê quan hệ, trong khi tài nguyên con có canonical URI độc lập. |
| “Đường dẫn càng lồng sâu càng đúng quan hệ.” | Lồng sâu tạo thêm ràng buộc; chỉ dùng khi ngữ cảnh đó cần thiết. |
| “Biết `customerId` là có quyền xem khách hàng.” | ID là tham chiếu, không phải quyền truy cập. |
| “Có `links.customer` thì chắc chắn gọi được.” | Liên kết điều hướng không bỏ qua xác thực và phân quyền tại endpoint đích. |
| “Thêm một trường liên kết luôn tương thích.” | Có thể tương thích về schema nhưng làm lộ thêm dữ liệu hoặc thay đổi cách client điều hướng. |
| “Xóa `/projects/{id}/members/{userId}` là xóa tài khoản người dùng.” | Endpoint quản lý **quan hệ thành viên**, không mặc định xóa tài nguyên người dùng. |
| “Nhúng tất cả quan hệ giúp client nhanh nhất.” | Có thể gây response lớn, vòng tham chiếu, dữ liệu cũ và rò rỉ trường nhạy cảm. |
| “ETag đơn hàng đại diện cho mọi dữ liệu liên quan.” | Quan hệ và tài nguyên liên quan có thể có phiên bản/cache riêng. |

## 12. Bài tập tình huống: thiết kế quan hệ mà không làm lộ quyền

Một API quản lý bệnh viện (ví dụ giả định) có `patients`, `appointments`, `doctors`. Một bác sĩ có nhiều lịch hẹn, một bệnh nhân có nhiều lịch hẹn; lịch hẹn có danh tính, thời gian, trạng thái và thuộc hai đối tượng. Hệ thống còn có một cổng đối tác chỉ được xem lịch hẹn đã được phân công cho đơn vị của họ.

Hãy phân tích:

1. Nếu muốn “xem lịch hẹn của bệnh nhân”, `GET /patients/{patientId}/appointments` mang ngữ nghĩa gì? Nó có tự cấp quyền xem toàn bộ lịch hẹn không?
2. Nếu lịch hẹn có ID độc lập `APT-9001`, có nên công bố `GET /appointments/APT-9001` làm URI chính thức không? Khi nào cần endpoint lồng để liệt kê theo bệnh nhân hoặc bác sĩ?
3. Trong một phản hồi lịch hẹn, nên trả `patientId`, `doctorId` hay cả `links.patient`, `links.doctor`? Bên gọi có được quyền truy cập các link đó không?
4. Nếu lịch hẹn có nhiều người tham gia và quan hệ tham gia mang `role`, có nên tạo tài nguyên `appointment-participants` không?
5. Phải kiểm thử gì khi một client biết `appointmentId` thuộc bệnh nhân của người khác? Nếu đổi bác sĩ phụ trách, cache và link cũ có cần được xử lý không?

Gợi ý: chọn **URI chính thức** cho lịch hẹn có ID độc lập; cung cấp các **collection được lọc theo ngữ cảnh** khi consumer cần liệt kê; chỉ trả tham chiếu/liên kết phù hợp mục đích và kiểm tra quyền trên từng lịch hẹn, bệnh nhân, bác sĩ. Với dữ liệu y tế nhạy cảm, cần đánh giá phân loại và chính sách chia sẻ theo môi trường áp dụng, không mặc định link chỉ là thông tin vô hại.

Khi biểu diễn quan hệ giữa tài nguyên, **lồng đường dẫn** giúp nêu rõ ngữ cảnh, **tham chiếu ID** cho phép đối chiếu dữ liệu và **liên kết** giúp client điều hướng theo hợp đồng. Những lựa chọn này phải dựa trên danh tính, vòng đời, quyền truy cập và nhu cầu tích hợp thực sự. Một API có mô hình URI tốt giúp các hệ thống nhận diện đúng đối tượng và thay đổi quan hệ có kiểm soát, đồng thời giới hạn tác động của thay đổi nội bộ lên các client đang sử dụng hợp đồng.
