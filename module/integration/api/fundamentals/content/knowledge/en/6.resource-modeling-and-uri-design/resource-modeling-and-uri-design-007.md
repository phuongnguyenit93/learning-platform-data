# Cân nhắc độ sâu của URI và vòng đời độc lập của tài nguyên

## 1. Vấn đề: một URI nên lồng bao nhiêu cấp?

Giả sử hệ thống bán hàng cần tích hợp với dịch vụ vận chuyển. Đội phát triển đề xuất địa chỉ:

~~~text
/v1/customers/{customerId}/orders/{orderId}/shipments/{shipmentId}/events/{eventId}
~~~

URI này diễn đạt sự kiện theo dõi nằm trong vận đơn, vận đơn liên quan đơn hàng và đơn hàng thuộc khách hàng. Nhưng khi tài khoản khách hàng được hợp nhất, đơn hàng bị hủy còn vận đơn vẫn đang vận chuyển, hoặc đối tác chỉ biết mã vận đơn, URI đó có còn thuận tiện không?

Hai câu hỏi cần giải quyết là:

1. **Độ sâu URI (URI nesting depth):** có nên thể hiện mọi cấp quan hệ cha–con trong đường dẫn?
2. **Vòng đời độc lập:** tài nguyên con có định danh, trạng thái, quyền và nhu cầu truy cập riêng đến mức nào?

Trong **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. URI là một phần của hợp đồng: client có thể lưu URI, đưa vào webhook, dùng để cache hoặc điều hướng. Vì vậy quyết định về URI liên quan đến **request–response, dữ liệu, HTTP, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích**.

Mục tiêu bài học là biết lúc nào nên dùng **đường dẫn lồng**, **URI phẳng**, hoặc **tập hợp lọc theo quan hệ**; từ đó thiết kế định danh ổn định mà không áp đặt cấu trúc dữ liệu nội bộ lên client.

## 2. Phân biệt tài nguyên, representation và quan hệ

**Tài nguyên (resource)** là một thực thể hoặc khái niệm mà API nhận diện được: đơn hàng, dòng hàng, vận đơn, yêu cầu hoàn tiền hoặc sự kiện theo dõi. **URI** nhận diện tài nguyên hoặc tập hợp tài nguyên. **Representation** là dữ liệu được trả về mô tả tài nguyên ấy tại một thời điểm.

Ví dụ:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-501",
  "customerId": "cus-42",
  "status": "CONFIRMED"
}
~~~

`/v1/orders/ord-501` định danh **đơn hàng**. Trường `customerId` mô tả **quan hệ**; không bắt buộc phải biến quan hệ đó thành tiền tố `/customers/cus-42` của URI.

Các kiểu thiết kế thường gặp:

| Kiểu URI | Ví dụ | Mục đích |
| --- | --- | --- |
| **URI phẳng** | `/v1/orders/ord-501` | Nhận diện đơn hàng bằng ID đủ duy nhất |
| **URI lồng** | `/v1/orders/ord-501/items/item-2` | Nhận diện dòng hàng trong phạm vi một đơn |
| **Tập hợp con** | `/v1/orders/ord-501/shipments` | Liệt kê vận đơn liên quan đến một đơn |
| **Tập hợp có bộ lọc** | `/v1/shipments?orderId=ord-501` | Tìm vận đơn theo quan hệ và điều kiện |
| **URI phẳng của con** | `/v1/shipments/shp-900` | Tra cứu trực tiếp vận đơn có ID độc lập |

Quan hệ cha–con trong **cơ sở dữ liệu** không quyết định bắt buộc cấu trúc URI. Một tài nguyên có thể thuộc tài nguyên khác theo nghiệp vụ mà vẫn có danh tính truy cập độc lập.

## 3. Độ sâu URI: lợi ích và chi phí

Độ sâu thường được hình dung qua số cấp tài nguyên trong path:

~~~text
/v1/orders
/v1/orders/ord-501
/v1/orders/ord-501/items
/v1/orders/ord-501/items/item-2
/v1/customers/cus-42/orders/ord-501/items/item-2
~~~

Không có một con số tối đa được HTTP hoặc REST áp đặt cho số cấp URI. Các gợi ý “không quá hai” hoặc “không quá ba cấp” chỉ là **quy ước thực hành**, không phải quy tắc giao thức.

**Lợi ích của URI lồng phù hợp:**

- Diễn đạt rõ quan hệ hoặc **phạm vi định danh**: `item-2` là dòng hàng trong đơn `ord-501`.
- Làm rõ ngữ cảnh khi thao tác trên collection con: `POST /orders/ord-501/items`.
- Hữu ích nếu con **không có danh tính riêng** hoặc chỉ sống trong cha.
- Giúp client điều hướng từ một tài nguyên đã biết sang tập hợp con.

**Chi phí khi lồng quá sâu:**

- Client phải biết nhiều ID tổ tiên ngay cả khi đã có ID con.
- Mỗi thay đổi cấu trúc quan hệ có thể kéo theo thay đổi path mà client đang lưu.
- API phải xử lý thêm trường hợp ID cha và con **không khớp**.
- Nhiều đường dẫn cùng trỏ một đối tượng có thể làm phức tạp cache, quyền và hướng dẫn phiên bản.
- Khi tài nguyên đổi chủ sở hữu hoặc di chuyển cha, URI gắn chuỗi tổ tiên dễ mất ổn định.

Đường dẫn sâu **không tự làm request chậm**; tốc độ phụ thuộc truy vấn dữ liệu, xác minh quan hệ, cache, lưu lượng và cách hiện thực. Tương tự, một URI nhiều đoạn không tự vi phạm REST.

**Nguyên tắc lựa chọn:** chỉ đưa một cấp cha vào URI khi cấp đó có **ý nghĩa thật sự đối với việc nhận diện hoặc tổ chức tương tác**. Nếu tài nguyên đã có danh tính bền vững và thường được truy cập trực tiếp, nên cân nhắc URI độc lập.

## 4. Vòng đời tài nguyên quyết định cách nhận diện

Vòng đời là chuỗi các hoạt động và trạng thái: tạo, cập nhật, xử lý, chuyển chủ sở hữu, lưu trữ, đóng hoặc xóa. Một vật thể được hiển thị “bên trong” vật thể khác trên giao diện chưa chắc phụ thuộc toàn bộ vòng đời vào vật thể đó.

Trước khi chọn URI, hãy trả lời:

| Câu hỏi | Nghiêng về lồng | Nghiêng về độc lập |
| --- | --- | --- |
| ID của con có duy nhất trên toàn hệ thống không? | Không, chỉ duy nhất trong cha | Có, đủ để nhận diện riêng |
| Con có thể tồn tại sau khi cha đóng/hủy không? | Không | Có |
| Con có thể chuyển sang cha khác mà vẫn là cùng thực thể không? | Không | Có |
| Ai sở hữu trạng thái và quy tắc chuyển trạng thái? | Cha quyết định toàn bộ | Con có quy trình và quyền riêng |
| Client thường có ID nào? | Luôn biết ID cha | Có thể chỉ biết ID con từ callback/webhook |
| Có cần tra cứu con từ nhiều đường đi không? | Ít khi | Có, từ nhiều hệ thống |
| Xóa cha có kéo theo xóa con không? | Thường có, theo nghiệp vụ | Có thể phải giữ lịch sử hoặc thực thể con |

Các câu hỏi này là **dấu hiệu thiết kế**, không phải một bài kiểm tra cho kết quả tuyệt đối. Ví dụ, vận đơn phải gắn với một đơn hàng nhưng vẫn cần tồn tại để đối tác tra cứu trong lúc đơn đã đóng.

### 4.1. Phụ thuộc định danh khác phụ thuộc nghiệp vụ

Dòng hàng `item-2` chỉ duy nhất trong đơn `ord-501`: cần kết hợp `orderId` và `itemId` để nhận diện. Đó là **phụ thuộc định danh**.

Một vận đơn `shp-900` có ID toàn cục, nhưng chỉ được tạo khi đơn hàng đã xác nhận. Nó **phụ thuộc điều kiện nghiệp vụ** vào đơn, song **không phụ thuộc định danh** vào đơn. Trộn hai ý nghĩa này dễ dẫn đến URI lồng sâu không cần thiết.

### 4.2. “Vòng đời độc lập” không có nghĩa không có ràng buộc

Vận đơn độc lập vẫn phải tuân theo quyền truy cập, trạng thái đơn, chính sách hủy, dữ liệu người nhận và quy tắc vận chuyển. Lựa chọn URI phẳng không xóa bỏ các quan hệ ấy; chúng vẫn được kiểm tra trong tầng nghiệp vụ.

## 5. Ví dụ URI lồng hợp lý: dòng hàng phụ thuộc đơn

Giả sử mỗi dòng hàng được đánh số cục bộ, chỉ tồn tại bên trong đơn và không thể chuyển sang đơn khác. Một mô hình phù hợp:

~~~text
GET    /v1/orders/ord-501/items
POST   /v1/orders/ord-501/items
GET    /v1/orders/ord-501/items/item-2
PATCH  /v1/orders/ord-501/items/item-2
DELETE /v1/orders/ord-501/items/item-2
~~~

Ở đây `item-2` không đủ để phân biệt dòng hàng thuộc đơn nào; chuỗi `ord-501/items/item-2` tạo định danh trong **phạm vi của cha**.

Ví dụ tạo dòng hàng:

~~~http
POST /v1/orders/ord-501/items HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord-501/items/item-2
Content-Type: application/json

{
  "id": "item-2",
  "orderId": "ord-501",
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

Server phải kiểm tra **quyền sửa đơn**, định dạng dữ liệu và **trạng thái đơn có cho phép thêm dòng hay không**. Nếu đơn đã thanh toán và bị khóa sửa, có thể trả `409 Conflict` cùng mã lỗi nghiệp vụ được công bố.

Nếu ID dòng hàng được thay bằng ID toàn cục bền vững, ví dụ `line-9f3a`, API **có thể** dùng `/v1/order-lines/line-9f3a`. Nhưng thay đổi mô hình chỉ đáng làm khi có nhu cầu tra cứu, tham chiếu hoặc quản lý độc lập; không phải mọi item đều cần endpoint riêng.

### 5.1. Trường hợp cha bị xóa

Nếu đơn bị xóa mềm, các dòng hàng có thể vẫn tồn tại trong lịch sử kế toán. Khi đó hợp đồng phải nêu việc URI lồng còn truy cập được không, mức quyền xem lịch sử, response khi bị ẩn và thời hạn lưu dữ liệu. Không tự động suy ra “xóa cha thì xóa mọi con” từ hình thức URI.

## 6. Ví dụ URI độc lập: vận đơn có vòng đời riêng

Một vận đơn (`shipment`) sau khi sinh ra có thể chuyển trạng thái:

~~~text
CREATED -> PICKED_UP -> IN_TRANSIT -> DELIVERED
                               \-> FAILED_DELIVERY
~~~

Nó có mã vận chuyển, lịch sử, quyền truy cập và quy trình riêng. Đối tác vận chuyển có thể chỉ nhận `shipmentId` từ một webhook. Vì thế URI chuẩn nên cân nhắc:

~~~text
GET /v1/shipments/shp-900
~~~

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "shp-900",
  "orderId": "ord-501",
  "status": "IN_TRANSIT",
  "trackingNumber": "TRK-900",
  "links": {
    "self": "/v1/shipments/shp-900",
    "order": "/v1/orders/ord-501",
    "events": "/v1/shipments/shp-900/events"
  }
}
~~~

`links` là **cấu trúc minh họa do API quy định**. API thực tế phải công bố quan hệ liên kết và quyền truy cập; không phải mọi HTTP API đều dùng cùng định dạng.

Ở đây, `shipmentId` đủ nhận diện thực thể ngay cả khi quan hệ tới khách hàng hay đơn hàng bị sắp xếp lại. Vận đơn vẫn gắn với `orderId`, chỉ là quan hệ được lưu ở **dữ liệu/hypermedia** thay vì phải có trong **URI chuẩn**.

Một số nghiệp vụ chỉ cho hủy vận đơn trước khi `PICKED_UP`; quy tắc đó nằm ở **hợp đồng thao tác**, không thể suy ra từ path.

## 7. Dùng URI chuẩn và endpoint theo quan hệ cùng lúc

Không nhất thiết chọn duy nhất một hình thức. Một API có thể quy định:

- **URI chuẩn cho vận đơn:** `/v1/shipments/{shipmentId}`.
- **Tập hợp trong ngữ cảnh đơn:** `/v1/orders/{orderId}/shipments`.
- **Tìm kiếm trong tập hợp chính:** `/v1/shipments?orderId={orderId}`.

Ví dụ liệt kê vận đơn của một đơn:

~~~http
GET /v1/orders/ord-501/shipments HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "id": "shp-900",
      "status": "IN_TRANSIT",
      "href": "/v1/shipments/shp-900"
    }
  ],
  "nextCursor": null
}
~~~

Endpoint lồng thực hiện **liệt kê theo quan hệ**, còn `href` trỏ đến **URI chuẩn** của từng vận đơn. Client đã biết ID con không phải giữ thêm ID cha để truy cập trực tiếp.

### 7.1. Khi nào chọn nested collection, khi nào dùng bộ lọc?

| Lựa chọn | Tốt khi | Cần chú ý |
| --- | --- | --- |
| `/orders/{id}/shipments` | Bên gọi đang làm việc trong ngữ cảnh một đơn | Kiểm tra quyền xem đơn và các vận đơn |
| `/shipments?orderId={id}` | Client cần tìm kiếm theo nhiều tiêu chí, chẳng hạn trạng thái hoặc thời gian | Mô tả bộ lọc, phân trang và quyền trên kết quả |
| `/shipments/{shipmentId}` | Client biết ID con và cần lấy/cập nhật trực tiếp | Kiểm tra quyền theo đối tượng; ID không tự tạo quyền |

Không cần cung cấp đồng thời cả ba nếu chúng không tạo giá trị tương xứng. Các cách truy cập trùng lặp dễ khiến logic lọc, cache hoặc quyền không nhất quán nếu triển khai riêng rẽ.

### 7.2. Tạo tài nguyên con tại URI nào?

Có thể chọn `POST /v1/orders/ord-501/shipments` nếu việc tạo luôn khởi đầu từ đơn hàng. Sau khi tạo, response có thể dùng:

~~~http
HTTP/1.1 201 Created
Location: /v1/shipments/shp-900
Content-Type: application/json

{
  "id": "shp-900",
  "orderId": "ord-501",
  "status": "CREATED"
}
~~~

Cũng có thể chọn `POST /v1/shipments` kèm `orderId` trong body nếu dịch vụ vận chuyển quản lý riêng và chấp nhận nhiều nguồn tạo.

**Điểm cốt lõi:** công bố **một cách tạo chính thức** hoặc mô tả rõ các cách tương đương, rồi trả về **URI chuẩn** để client có thể tra cứu về sau. Nếu hai đường tạo cùng tồn tại, phải đồng nhất kiểm tra quyền, lỗi và chống trùng.

## 8. Dùng sự thay đổi quan hệ để thử độ bền của URI

So sánh:

~~~text
A. /v1/customers/cus-42/orders/ord-501/shipments/shp-900
B. /v1/shipments/shp-900
~~~

Khi khách hàng chuyển tài khoản, bộ phận bán hàng thay đổi hoặc hệ thống nguồn được tái tổ chức, đường A phụ thuộc cả chuỗi tổ tiên. Đường B giữ nguyên nếu vận đơn vẫn là cùng một thực thể.

**Không nên dùng thuộc tính dễ thay đổi trong URI chuẩn** nếu định danh phải bền vững:

- Tên hiển thị, email, số điện thoại của người dùng.
- Tên phòng ban, nhãn vùng kinh doanh hoặc trạng thái nghiệp vụ.
- Vị trí trong danh sách khi thứ tự có thể đổi.
- Mã cha tạm thời chỉ phục vụ một bước quy trình.

Cần phân biệt **chuyển cha của cùng tài nguyên** với **tạo tài nguyên mới**. Nếu chuyển cha khiến bản chất nghiệp vụ thay đổi, việc sinh ID mới có thể đúng; đó là quyết định miền, không phải quy tắc URI.

### 8.1. Định danh chuẩn cần được công bố nhất quán

Nếu có nhiều URI cùng truy cập một đối tượng, hãy quyết định:

1. URI nào được trả trong `Location` sau khi tạo?
2. URI nào được gắn trong webhook, export, liên kết và tài liệu?
3. Cách truy cập còn lại là **collection theo ngữ cảnh**, **alias đọc** hay một điểm cập nhật chính thức?
4. Cache, ETag và quyền có nhất quán giữa các đường dẫn?
5. Nếu quan hệ đổi, URI cũ sẽ trả gì?

Nếu đổi URI đã công bố, cần kế hoạch **tương thích ngược**, cập nhật ví dụ và tài liệu, xác định thời gian duy trì alias. Redirect HTTP như `308 Permanent Redirect` có thể bảo toàn method, nhưng **không nên giả định mọi client tích hợp tự theo redirect cho thao tác ghi**. Với POST/PATCH/DELETE, phải kiểm thử hành vi client và an toàn credential trước khi áp dụng.

## 9. Đường dẫn không phải cơ chế phân quyền

Một path có `tenantId` không tự bảo đảm người gọi thuộc tenant đó.

~~~http
GET /v1/tenants/tenant-b/orders/ord-501 HTTP/1.1
Authorization: Bearer <token-cua-tenant-a>
~~~

Server phải xác minh danh tính từ credential đáng tin cậy, kiểm tra quyền xem tài nguyên và quan hệ tenant thật trong dữ liệu. Không tin `tenant-b` chỉ vì client đưa vào URL.

Với path `/orders/ord-501/items/item-2`, server cũng phải xác minh **`item-2` thuộc `ord-501`**. Nếu chỉ kiểm tra quyền với đơn `ord-501` nhưng tìm item theo ID toàn cục không ràng buộc cha, client có thể ghép ID item thuộc đơn khác để lấy dữ liệu trái phép.

Các nguyên tắc cần giữ:

- Xác thực người gọi và phân quyền theo **thao tác, tài nguyên và tenant**.
- Kiểm tra **quan hệ cha–con thật**, không chỉ kiểm tra cú pháp ID.
- Không đưa dữ liệu nhạy cảm như mật khẩu, token, số điện thoại, email cá nhân vào URL vì URI có thể xuất hiện trong log và lịch sử.
- Có thể trả **404** thay cho 403 khi cần che giấu sự tồn tại tài nguyên theo chính sách bảo mật.
- Đường dẫn ngắn không kém an toàn chỉ vì có ít cấp; bảo mật đến từ triển khai kiểm soát truy cập.

## 10. HTTP và xử lý lỗi khi cha–con thay đổi

Một API cần mô tả điều gì xảy ra khi cha bị xóa, con bị xóa, quan hệ thay đổi hoặc client dùng đường dẫn không còn hợp lệ.

| Trường hợp | Hành vi cần công bố |
| --- | --- |
| Cha không tồn tại hoặc không được tiết lộ | Thường `404 Not Found` hoặc kết quả phù hợp chính sách bảo mật |
| Con không tồn tại | Thường `404 Not Found` |
| Cha và con đều tồn tại nhưng **không có quan hệ** như URI mô tả | Không trả nhầm con; thường 404 đối với URI lồng đó |
| Cha bị đóng, con vẫn hoạt động | URI chuẩn của con có được giữ và tiếp tục cập nhật không? |
| Con được chuyển sang cha khác | URI lồng cũ bị vô hiệu, chuyển hướng hay trả thông tin tương thích? |
| Con bị xóa mềm nhưng còn lịch sử | 404, 410, hoặc representation lưu trữ theo chính sách đã công bố |
| Cập nhật xung đột trạng thái | Có thể trả `409 Conflict` với mã lỗi ứng dụng ổn định |

`410 Gone` có thể được dùng khi server biết tài nguyên không còn và muốn công bố tình trạng đó; không bắt buộc mọi tài nguyên bị xóa đều phải trả 410.

### 10.1. URI chuẩn, cache và phiên bản tài nguyên

Hai URI thường tạo **hai cache key HTTP khác nhau** dù cùng trỏ đến một thực thể:

~~~text
/v1/orders/ord-501/shipments/shp-900
/v1/shipments/shp-900
~~~

Nếu cả hai đều là điểm đọc/ghi chính thức, một thay đổi qua URI này có thể khiến cache của URI kia cũ. Hợp đồng cần xác định URI chuẩn, chính sách `Cache-Control`, ETag và cách làm mới biểu diễn.

Ví dụ cập nhật có điều kiện trên URI chuẩn:

~~~http
PATCH /v1/shipments/shp-900 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "shipment-900-v4"

{
  "deliveryNote": "Giao sau 17 giờ"
}
~~~

Khi tài nguyên đã đổi, server có thể trả **412 Precondition Failed** để tránh ghi đè. Đây là lựa chọn minh họa: API phải công bố hỗ trợ PATCH và media type đó. URI phẳng hay sâu **không tự giải quyết** xung đột đồng thời.

### 10.2. Retry tạo con

Một `POST /orders/ord-501/shipments` có thể tạo vận đơn thành công nhưng response bị mất. Client retry có nguy cơ tạo trùng. API cần hỗ trợ khóa idempotency hoặc một định danh nghiệp vụ duy nhất, cùng cách tra cứu kết quả sau timeout.

**Lồng URI không làm POST tự động idempotent.** Tính an toàn khi retry đến từ hợp đồng thao tác và triển khai trên server.

## 11. Hiệu năng: đánh giá theo thực thi, không đếm dấu gạch chéo

URI sâu không mặc nhiên khiến API chậm, nhưng thiết kế lồng nhiều quan hệ có thể kéo theo thêm các bước xác minh. Cần đo thực tế những điểm sau:

| Vấn đề | Câu hỏi |
| --- | --- |
| **Truy vấn dữ liệu** | API có phải lần lượt tra customer → order → shipment → event không? |
| **Phân quyền** | Có cần kiểm tra tenant và phạm vi từng quan hệ? |
| **Phân trang** | Collection có `limit`/`cursor`, sắp xếp ổn định và giới hạn trang không? |
| **Bộ lọc** | Client có thể cần tìm trên nhiều đơn hoặc nhiều trạng thái cùng lúc không? |
| **Cache** | Dữ liệu có phân chia theo người dùng, tenant và điều kiện truy vấn không? |
| **Thời gian chờ** | Có nhiều dịch vụ phụ thuộc phải gọi tuần tự không? |
| **Lưu lượng** | Có rate limit, xử lý 429 và retry an toàn không? |

Để lấy tất cả vận đơn `IN_TRANSIT` của một đối tác, client không nên bị buộc lặp qua từng URI đơn hàng nếu API có thể cung cấp tập hợp tìm kiếm với phân quyền phù hợp. Ngược lại, việc liệt kê dòng hàng của **một đơn** thường hợp lý với endpoint lồng theo đơn.

Không nên tối ưu chỉ để URL trông ngắn: mục tiêu là **mô hình truy cập rõ ràng, ổn định và có khả năng vận hành**.

## 12. Tình huống thực hành: tích hợp đơn hàng với theo dõi giao nhận

Hệ thống A quản lý đơn bán hàng; B xử lý vận chuyển; C theo dõi sự kiện giao nhận. Ban đầu nhóm đề xuất:

~~~text
GET /v1/customers/{customerId}/orders/{orderId}/shipments/{shipmentId}/events
~~~

Sau khi phân tích nhu cầu, nhóm nhận thấy B và C thường chỉ biết `shipmentId`, vận đơn có vòng đời dài hơn đơn bán hàng và nhiều sự kiện lịch sử cần giữ dù khách hàng đổi thông tin.

### 12.1. Thiết kế đề xuất

| Nhu cầu | Endpoint minh họa | Lý do |
| --- | --- | --- |
| Xem đơn | `GET /v1/orders/{orderId}` | Đơn có định danh riêng |
| Liệt kê vận đơn theo đơn | `GET /v1/orders/{orderId}/shipments` | Truy cập theo ngữ cảnh quan hệ |
| Xem vận đơn | `GET /v1/shipments/{shipmentId}` | Vận đơn có định danh và vòng đời riêng |
| Xem lịch sử vận đơn | `GET /v1/shipments/{shipmentId}/events` | Collection sự kiện nằm trong phạm vi vận đơn |
| Xem một sự kiện | `GET /v1/shipments/{shipmentId}/events/{eventId}` nếu ID event cục bộ | Event được định danh theo vận đơn |
| Tìm vận đơn | `GET /v1/shipments?orderId={orderId}&status=IN_TRANSIT` | Cần tìm theo nhiều điều kiện |

### 12.2. Sơ đồ quan hệ và đường truy cập

~~~mermaid
flowchart TD
    O["Order ord-501"]
    S["Shipment shp-900"]
    E1["Event evt-1"]
    E2["Event evt-2"]
    O -->|"liên quan; có endpoint liệt kê"| S
    S -->|"sở hữu lịch sử"| E1
    S -->|"sở hữu lịch sử"| E2
~~~

Sơ đồ thể hiện **quan hệ nghiệp vụ**. Không cần chuyển mọi mũi tên thành cấp URI. Nếu event thực tế có ID toàn cục và cần tra cứu riêng từ nhiều hệ thống, có thể tiếp tục cân nhắc URI độc lập cho event.

### 12.3. Đưa liên kết vào response

~~~http
GET /v1/shipments/shp-900 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "shipment-900-v4"

{
  "id": "shp-900",
  "orderId": "ord-501",
  "status": "IN_TRANSIT",
  "links": {
    "self": "/v1/shipments/shp-900",
    "order": "/v1/orders/ord-501",
    "events": "/v1/shipments/shp-900/events"
  }
}
~~~

Định dạng `links` ở đây chỉ là ví dụ. Nếu API muốn client điều hướng thông qua liên kết, cần tài liệu hóa các quan hệ, media type và hành vi khi không có quyền đối với tài nguyên liên quan.

### 12.4. Tiêu chí nghiệm thu

- Response tạo vận đơn trả `Location` trỏ tới URI chuẩn đã công bố.
- Client có `shipmentId` và credential phù hợp có thể xem vận đơn mà không cần `customerId`.
- Danh sách vận đơn theo `orderId` không chứa vận đơn thuộc đơn khác hoặc vượt quyền người gọi.
- Đóng đơn bán hàng không làm mất URI vận đơn nếu vận đơn vẫn cần được theo dõi.
- Truy cập event bằng `shipmentId` sai không làm lộ event của vận đơn khác.
- Cơ chế chống tạo trùng, cache và thay đổi URI được kiểm thử theo hợp đồng.

Các endpoint, ID, trạng thái và quy tắc trong tình huống này **chỉ là minh họa**, cần được chủ sở hữu nghiệp vụ và kỹ thuật xác nhận trong dự án thực tế.

## 13. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| “Có khóa ngoại thì phải lồng URI.” | Quan hệ dữ liệu có thể thể hiện bằng ID, link hoặc filter |
| “URI càng sâu càng RESTful.” | REST/HTTP không chấm điểm dựa trên số cấp path |
| “URI phẳng làm mất quan hệ.” | Quan hệ vẫn tồn tại trong schema và logic nghiệp vụ |
| “Có tenant trong path thì tự có quyền.” | Server phải kiểm tra quyền theo credential và tài nguyên |
| “Con sinh từ cha nên luôn bị xóa cùng cha.” | Cần xác định vòng đời, lưu lịch sử và ràng buộc miền |
| “Hai URI cho một đối tượng không có chi phí gì.” | Có thể phát sinh cache khác nhau, nhiều đường cập nhật và khó bảo trì |
| “URI ngắn chắc chắn nhanh.” | Hiệu năng phụ thuộc dữ liệu, xử lý và tải |
| “ID con đã đủ thì không cần xác minh cha.” | Với URI lồng, phải kiểm tra cặp cha–con khớp |
| “Thay path không phá vỡ tích hợp.” | Client có thể lưu URI, dùng trong webhook hoặc tự xây URL |
| “URI phẳng nghĩa là không cần quản lý vòng đời.” | Quy tắc trạng thái, quyền, xóa và lưu trữ vẫn cần thiết |

## 14. Bài tập tự kiểm tra

**Câu 1:** Hai đơn đều có dòng hàng `item-1`. Muốn định danh dòng hàng, nên chọn URI nào?

**Trả lời:** `/orders/{orderId}/items/{itemId}` phù hợp vì `itemId` chỉ duy nhất trong cha. Nếu muốn URI phẳng, phải tạo ID đủ duy nhất.

**Câu 2:** Webhook của đối tác chỉ mang `shipmentId`; vận đơn còn hoạt động sau khi đơn đã đóng. Có bắt đối tác luôn truyền cả `customerId` và `orderId` không?

**Trả lời:** Thường không cần. URI `/shipments/{shipmentId}` phù hợp khi ID đủ duy nhất và vòng đời vận đơn độc lập; vẫn có thể cung cấp danh sách vận đơn theo đơn.

**Câu 3:** Server kiểm tra quyền của `orderId` nhưng không kiểm tra `itemId` thuộc đơn đó. Rủi ro là gì?

**Trả lời:** Có thể trả dữ liệu của đơn khác khi client ghép ID cha và ID con không khớp. Cần xác minh quan hệ và quyền trên thực thể được trả về.

**Câu 4:** Một vận đơn có hai đường dẫn đọc và sửa. Điều gì phải được chốt trước khi công bố?

**Trả lời:** URI chuẩn, phạm vi các alias, quy tắc cập nhật, cache, ETag, quyền và cách xử lý khi quan hệ thay đổi.

**Câu 5:** Đường dẫn sâu bốn cấp có bắt buộc chuyển về URI phẳng?

**Trả lời:** Không. Cần xem ID cục bộ hay toàn cục, vòng đời, khả năng chuyển cha, nhu cầu client và chi phí tương thích. Độ sâu chỉ là dấu hiệu để đặt câu hỏi.

## 15. Checklist thiết kế URI và vòng đời

- [ ] Đã xác định tài nguyên và **ID đủ duy nhất** trong phạm vi nào?
- [ ] Con có thể **tồn tại, chuyển trạng thái hoặc được đọc** sau khi cha đóng/hủy không?
- [ ] Con có thể chuyển sang cha khác mà vẫn giữ danh tính không?
- [ ] Các client có thể chỉ biết **ID con** qua webhook hoặc log không?
- [ ] URI lồng biểu đạt **phụ thuộc định danh thật**, hay chỉ sao chép cấu trúc bảng?
- [ ] Có quy định **URI chuẩn** và vai trò của mọi endpoint liệt kê, filter hoặc alias không?
- [ ] Server kiểm tra quyền và **quan hệ cha–con** với dữ liệu đáng tin cậy không?
- [ ] Xóa mềm, xóa cứng, chuyển cha và lưu lịch sử có phản hồi HTTP rõ ràng không?
- [ ] Collection có phân trang, lọc, giới hạn tải và thứ tự ổn định khi cần không?
- [ ] `Location`, `404`, `409`, `410`, `412` được dùng phù hợp chính sách không?
- [ ] Cache, ETag và retry/idempotency có xét tới nhiều URI của cùng tài nguyên không?
- [ ] Có kế hoạch tương thích khi đổi URI, quan hệ, ID hoặc chính sách vòng đời không?

## 16. Ghi nhớ

**Độ sâu URI không phải mục tiêu tự thân.** URI lồng hợp lý khi tài nguyên con được định danh trong phạm vi cha hoặc vòng đời phụ thuộc chặt vào cha. URI độc lập hợp lý khi con có danh tính bền vững, trạng thái riêng, cần truy cập trực tiếp hoặc có thể tồn tại/chuyển cha mà vẫn là cùng thực thể. Một collection lồng có thể bổ sung cho URI chuẩn bằng cách cung cấp hướng liệt kê theo quan hệ.

Một hợp đồng tích hợp tốt phải làm rõ **định danh, quyền truy cập, vòng đời, cách trả lỗi, cache, retry, hiệu năng và quy tắc đổi URI**. Khi những điều đó ổn định, hai hệ thống có thể phối hợp dù mô hình dữ liệu và cách triển khai phía sau thay đổi.

**Tài liệu tham khảo định hướng:** RFC 3986 (*Uniform Resource Identifier: Generic Syntax*); RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*); Roy T. Fielding, *Architectural Styles and the Design of Network-based Software Architectures* (Chương 5). Ví dụ endpoint, trạng thái và chính sách trong bài phục vụ học tập, không phải những giới hạn bắt buộc của các tiêu chuẩn này.
