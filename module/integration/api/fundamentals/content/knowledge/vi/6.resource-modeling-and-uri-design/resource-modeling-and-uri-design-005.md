# Thiết kế đường dẫn nhất quán theo danh từ và phạm vi nghiệp vụ

Đường dẫn API không chỉ giúp bộ định tuyến tìm đúng hàm xử lý. Đối với các hệ thống cần tích hợp lâu dài, đường dẫn còn thể hiện **API đang công bố những tài nguyên nghiệp vụ nào, mỗi tài nguyên được nhận diện trong phạm vi nào và các hệ thống có thể tham chiếu đến chúng ra sao**.

Giả sử hệ thống bán hàng quản lý đơn hàng, hệ thống kho quản lý lần xuất kho và đối tác giao vận theo dõi vận đơn. Một API có thể khởi đầu bằng những đường dẫn như `/createOrder`, `/getOrdersByCustomer`, `/warehouseShipOrder` và `/changeStatus`. Chúng hoạt động khi số lượng thao tác còn ít, nhưng dần khó dùng vì mỗi đường dẫn mang một cách đặt tên khác nhau, lẫn giữa hành động và đối tượng, đồng thời không rõ khái niệm nào thuộc miền nghiệp vụ nào.

Một thiết kế nhất quán thường bắt đầu từ các danh từ:

~~~text
/v1/orders
/v1/orders/{orderId}
/v1/orders/{orderId}/items
/v1/fulfillments/{fulfillmentId}
/v1/shipments/{shipmentId}
~~~

Mỗi tên nói lên **đối tượng**; phương thức HTTP nói lên **cách tương tác**. Quy tắc này dễ dự đoán hơn cho người dùng API, nhưng vẫn cần cân nhắc phạm vi nghiệp vụ, ID, quan hệ và chính sách tương thích trước khi chốt.

Mục tiêu của bài học:

1. Chuyển ngôn ngữ nghiệp vụ thành một hệ thống đường dẫn có quy ước rõ ràng.
2. Phân biệt đường dẫn của tập hợp, tài nguyên cụ thể, tài nguyên con và quan hệ.
3. Quyết định khi nào cần đưa tổ chức, dự án hoặc tài nguyên cha vào path.
4. Phân biệt thao tác HTTP thông thường với hành vi nghiệp vụ cần mô hình hóa riêng.
5. Duy trì một URI chuẩn ổn định qua thay đổi dữ liệu, tổ chức và kiến trúc hệ thống.

## 1. Đường dẫn là một phần của hợp đồng API

Trong request sau, URL xác định tài nguyên, còn phương thức nói lên ý định tương tác:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
~~~

`/v1/orders/ord_517` phải tiếp tục định danh **cùng một đơn hàng** dù đơn chuyển từ `draft` sang `confirmed` hoặc đổi nhân viên phụ trách. Nếu đường dẫn chứa những thuộc tính biến động, client lưu bookmark hoặc ID tham chiếu sẽ bị ảnh hưởng khi nghiệp vụ đổi trạng thái.

Đường dẫn không phải là tất cả hợp đồng. Một API tốt còn quy định JSON, header, lỗi, xác thực, phân quyền, thời gian chờ, retry, phiên bản và khả năng tương thích. Tuy nhiên, **đường dẫn là điểm tiếp xúc xuất hiện ở mọi request** và thường được nhúng trong code, log, dashboard, webhook hoặc dữ liệu đối chiếu giữa các hệ thống. Vì thế sai lầm ở URI có thể gây chi phí sửa rất lớn.

### Danh từ xác định “cái gì”, HTTP xác định “làm gì”

| Nhu cầu | Cách đặt tên gắn với hàm | Cách thiết kế theo tài nguyên |
| --- | --- | --- |
| Lấy một đơn hàng | `GET /getOrder?id=ord_517` | `GET /v1/orders/ord_517` |
| Liệt kê đơn hàng | `GET /listAllOrders` | `GET /v1/orders` |
| Tạo đơn hàng | `POST /createNewOrder` | `POST /v1/orders` |
| Sửa thông tin được phép | `POST /changeOrderData` | `PATCH /v1/orders/ord_517` |
| Liệt kê vận đơn | `GET /getShipmentList` | `GET /v1/shipments` |
| Đọc một vận đơn | `GET /readShipment?shipment=shp_82` | `GET /v1/shipments/shp_82` |

Các tên như `orders` và `shipments` là **tên tài nguyên**. `GET`, `POST` hoặc `PATCH` là **thao tác ở tầng HTTP**. Việc giữ hai vai trò tách biệt giúp dự đoán được đường dẫn mà không cần đặt tên riêng cho mọi tổ hợp động từ và danh từ.

Đây là định hướng thiết kế phổ biến cho API tài nguyên qua HTTP, **không phải một luật cứng rằng mọi HTTP API đều bị cấm dùng endpoint hành động**. Có những miền nghiệp vụ như chuyển tiền, ký chứng từ hoặc xác nhận danh tính cần một mô hình lệnh riêng. Khi đó, hãy thiết kế có chủ đích và nêu rõ ngữ nghĩa trong hợp đồng, thay vì để cách đặt tên phát triển tùy hứng.

## 2. Bắt đầu từ từ vựng nghiệp vụ, không từ tên bảng dữ liệu

Để đặt tên path, trước tiên cần một **bảng từ vựng dùng chung** giữa người nghiệp vụ và kỹ sư tích hợp. Trong ví dụ thương mại điện tử:

| Thuật ngữ nghiệp vụ | Ý nghĩa | Tên tài nguyên gợi ý |
| --- | --- | --- |
| Khách hàng | Chủ thể mua hàng, có danh tính độc lập | `customers` |
| Đơn hàng | Cam kết mua các mặt hàng, có vòng đời riêng | `orders` |
| Dòng hàng | Một mặt hàng và số lượng trong đơn | `items` trong ngữ cảnh đơn hàng |
| Yêu cầu xử lý xuất kho | Công việc chuẩn bị hàng để xuất | `fulfillments` hoặc tên domain đã thống nhất |
| Vận đơn | Đơn vị vận chuyển có mã và vòng đời riêng | `shipments` |
| Lần thanh toán | Một giao dịch thanh toán hoặc ý định thanh toán | `payments` |
| Hóa đơn | Chứng từ kế toán có quy tắc phát hành riêng | `invoices` |

Các tên ở bảng chỉ mang tính **minh họa**. Miền nghiệp vụ có thể gọi `fulfillment` là `dispatch` hoặc `warehouse-release`; điều quan trọng là mỗi tên được định nghĩa thống nhất và phân biệt với khái niệm liền kề.

### Ranh giới nghiệp vụ: tên giống nhau chưa chắc cùng nghĩa

Hệ thống bán hàng có “đơn hàng”; hệ thống mua hàng cũng có “đơn đặt hàng”. Nếu đưa cả hai vào `/orders` mà không phân biệt, client có thể nhầm mô hình và quy tắc truy cập.

Có thể cân nhắc:

~~~text
/v1/sales-orders/{salesOrderId}
/v1/purchase-orders/{purchaseOrderId}
~~~

hoặc phân chia bằng các API riêng theo miền:

~~~text
https://sales-api.example.com/v1/orders/{orderId}
https://procurement-api.example.com/v1/orders/{orderId}
~~~

Hai cách đều có thể hợp lý. Chọn theo **ai sở hữu nghiệp vụ, ai là người dùng API, dữ liệu nào có cùng vòng đời và chính sách quyền**, chứ không theo số lượng microservice trong backend.

Một “bounded context” trong mô hình miền giúp giải thích vì sao hai đơn hàng ở hai ngữ cảnh không nhất thiết dùng chung schema, ID hoặc trạng thái. Tuy nhiên, không cần bê nguyên mọi ranh giới triển khai nội bộ thành tiền tố path. Nếu client coi chúng là một hợp đồng thống nhất, việc lộ tên microservice như `/order-service-v2` hay `/db-order` có thể làm API khó ổn định khi tái cấu trúc.

### Phân biệt tài nguyên, thuộc tính và hành động

Ba câu hỏi hữu ích:

1. **Có một đối tượng cần được nhận diện lâu dài không?** Nếu có, cân nhắc tài nguyên riêng như `order`.
2. **Đây chỉ là dữ liệu mô tả đối tượng không?** Nếu có, giữ làm thuộc tính: `status`, `totalAmount`, `customerId`.
3. **Đây là hành động hay một yêu cầu có vòng đời riêng?** “Xác nhận đơn” có thể là chuyển trạng thái; “yêu cầu hủy cần duyệt” có thể thành tài nguyên `cancellation`.

Việc một database có bảng `order_status_history` không tự động có nghĩa cần công bố `/order-status-histories`. Ngược lại, nếu đối tác thực sự cần tra cứu lịch sử trạng thái từng sự kiện, một tập hợp `/orders/{orderId}/status-events` có thể phản ánh đúng nghiệp vụ.

## 3. Bộ quy ước tên đường dẫn nên được chốt sớm

Quy ước thống nhất giúp người dùng đoán được đường dẫn mới từ các đường dẫn đã biết.

| Vấn đề | Quy ước gợi ý | Ví dụ |
| --- | --- | --- |
| Tên tập hợp | Dùng danh từ số nhiều | `/orders`, `/shipments` |
| Tên tài nguyên cụ thể | Tập hợp theo sau bằng ID | `/orders/{orderId}` |
| Chữ thường | Ưu tiên lowercase cho phần path cố định | `/purchase-orders` |
| Danh từ nhiều từ | Dùng dấu gạch nối khi cần | `/order-items`, `/payment-methods` |
| Tên ID trong tài liệu | Dùng biến mô tả đúng loại | `{orderId}`, `{shipmentId}` |
| Ký tự gạch dưới | Tránh trộn không có lý do với dấu gạch nối | Đừng lúc `/order_items` lúc `/order-items` |
| Viết tắt | Chỉ dùng khi đã được thống nhất, dễ hiểu | `/skus` nếu SKU là thuật ngữ chung |
| Đường dẫn singleton | Danh từ cho một đối tượng duy nhất theo ngữ cảnh | `/users/{userId}/preferences` |
| API version | Một chiến lược nhất quán nếu chọn version ở path | `/v1/orders` |
| Dấu slash cuối | Quy định một dạng chuẩn | Thống nhất `/orders` thay vì xen kẽ `/orders/` |

**Số nhiều là quy ước dễ đọc, không phải thuộc tính bắt buộc của HTTP.** Điều cần bảo vệ là **tính dự đoán và tính tương thích của đường dẫn đã công bố**. Với khái niệm không đếm được hoặc singleton, có thể chọn cách viết khác và ghi rõ lý do.

### Nhất quán ở cấp toàn bộ hợp đồng

Ví dụ thiết kế thiếu nhất quán:

~~~text
/api/Order/create
/api/customer/getById/{id}
/v2/Shipment_List
/api/orders/{id}/deleteOrder
~~~

Người dùng không thể suy ra quy tắc chung về chữ hoa, số ít, từ viết tắt hay cách sử dụng động từ. Một bộ đường dẫn nhất quán hơn:

~~~text
/v1/customers/{customerId}
/v1/orders
/v1/orders/{orderId}
/v1/shipments
/v1/shipments/{shipmentId}
~~~

Hợp đồng cũng cần thống nhất **cách biểu diễn tên miền nghiệp vụ trong JSON**. Nếu path dùng `purchase-orders` nhưng body và tài liệu đôi khi gọi tài nguyên là `procurementTicket`, người dùng sẽ khó hiểu. Không bắt buộc path và tên trường JSON dùng cùng kiểu chữ, nhưng phải có một ánh xạ thuật ngữ rõ ràng.

### Tránh tên ràng buộc quá nhiều chi tiết thời điểm hiện tại

Các tên như `/new-orders`, `/old-customers`, `/completed-invoices` có thể trở nên sai khi trạng thái thay đổi. Nếu muốn liệt kê các đơn đã hoàn tất, thường dùng:

~~~http
GET /v1/orders?status=completed HTTP/1.1
~~~

Mỗi đơn vẫn giữ URI `/v1/orders/{orderId}`. Chỉ đưa “trạng thái” vào tên tài nguyên riêng nếu nó thật sự đại diện cho một khái niệm nghiệp vụ khác có danh tính và vòng đời riêng.

## 4. Phân biệt path của tập hợp, phần tử và truy vấn

Ba kiểu đường dẫn liên quan nhưng phục vụ mục đích khác nhau:

| Kiểu | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| Tập hợp | `/v1/orders` | Có những đơn hàng nào trong phạm vi API? |
| Một phần tử | `/v1/orders/ord_517` | Đây là đơn hàng nào? |
| Tập hợp có điều kiện | `/v1/orders?customerId=cus_104&status=confirmed` | Những đơn nào thỏa điều kiện? |

Một truy vấn có tham số **không tạo ID mới cho từng phần tử**; nó chỉ chọn một tập con hoặc góc nhìn của tập hợp.

~~~http
GET /v1/orders?status=confirmed&limit=2 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "ord_517",
      "status": "confirmed",
      "links": { "self": "/v1/orders/ord_517" }
    },
    {
      "id": "ord_518",
      "status": "confirmed",
      "links": { "self": "/v1/orders/ord_518" }
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "example-opaque-cursor"
  }
}
~~~

Client dùng `links.self` hoặc ID để lấy lại một đơn cụ thể. Bộ lọc `status=confirmed` không nên được lưu như “địa chỉ của đơn” vì trạng thái có thể đổi.

### Path, query và body dùng cho mục đích khác nhau

| Vị trí | Dùng để | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| Path | Nhận diện tài nguyên hoặc ngữ cảnh danh tính bắt buộc | `/orders/ord_517` | ID ổn định, không mang dữ liệu nhạy cảm không cần thiết |
| Query | Lọc, tìm kiếm, sắp xếp, phân trang hoặc tùy chọn biểu diễn | `/orders?status=confirmed&limit=20` | Quy ước mặc định và bộ lọc hợp lệ phải rõ |
| Body | Nội dung tạo/cập nhật hoặc dữ liệu phức tạp | JSON gồm `customerId`, `items` | Được xác thực theo schema và quy tắc nghiệp vụ |
| Header | Metadata của tương tác, xác thực, điều kiện, nội dung | `Authorization`, `If-Match` | Không đưa token vào query thay cho header xác thực |

Không có quy tắc kỹ thuật tuyệt đối rằng “dữ liệu dài luôn phải ở body” hay “mọi bộ lọc phải là query”: cần cân nhắc phương thức, khả năng cache, kích thước URL và cách hệ thống xử lý. Tuy nhiên, với API đọc tập hợp thông thường, **query parameter là lựa chọn rõ nghĩa cho lọc/phân trang**.

### ID có ý nghĩa theo phạm vi

Nếu `orderId` là duy nhất trên toàn API, `/orders/{orderId}` có thể trực tiếp xác định một đơn. Nếu `itemId` chỉ duy nhất **trong một đơn**, cần cả hai ID:

~~~text
/v1/orders/ord_517/items/itm_02
~~~

Như vậy, **phạm vi định danh** quyết định có cần đưa cha vào path hay không. Không tự thêm mọi khóa ngoại của database vào URI.

## 5. Phạm vi nghiệp vụ là gì và vì sao cần thể hiện có chủ đích?

Phạm vi nghiệp vụ trả lời: **“Danh tính, vòng đời và quyền truy cập của đối tượng có ý nghĩa trong ranh giới nào?”**

Ví dụ có thể tồn tại các phạm vi:

- **Toàn dịch vụ:** mã vận đơn `shp_82` là duy nhất trên toàn nền tảng.
- **Theo tổ chức:** số phiếu nội bộ `42` chỉ duy nhất trong tổ chức `org_a`.
- **Theo dự án:** mã công việc `T-17` chỉ duy nhất trong dự án `prj_9`.
- **Theo đối tượng cha:** `itm_02` chỉ duy nhất trong đơn `ord_517`.
- **Theo người dùng đang đăng nhập:** tập `/me/notifications` biểu diễn thông báo của chính người gọi, không cần thêm ID người dùng trong URI theo ngữ cảnh này.

URI nên phản ánh phạm vi **khi phạm vi đó là một phần của danh tính hoặc là mô hình truy cập ổn định**, thay vì chỉ để truyền một tham số thuận tiện.

### Ba kiểu định danh điển hình

**A. ID toàn cục trong API**

~~~text
GET /v1/shipments/shp_82
~~~

`shp_82` xác định vận đơn độc lập với khu vực, kho hoặc tổ chức. Nếu kho xử lý thay đổi, URI vẫn đúng. Thông tin tổ chức và kho được kiểm tra/hiển thị qua thuộc tính hoặc quan hệ.

**B. ID chỉ duy nhất trong tổ chức**

~~~text
GET /v1/organizations/org_a/documents/doc_42
~~~

Giả sử `doc_42` chỉ duy nhất trong `org_a`, cặp (`organizationId`, `documentId`) định danh tài liệu. Nếu có khả năng tài liệu được chuyển tổ chức nhưng cần giữ cùng danh tính, nên cân nhắc cấp **ID toàn cục** và dùng `/documents/{documentId}` làm URI chuẩn.

**C. ID con chỉ có nghĩa trong cha**

~~~text
GET /v1/orders/ord_517/items/itm_02
~~~

Dòng hàng được quản lý trong đơn; nếu có hai đơn đều chứa `itm_02`, không nhập nhằng vì phần `orderId` là một phần của danh tính.

Không có phương án “một ID cho tất cả API”. Điều cần công bố là **phạm vi duy nhất, bên cấp ID, khả năng thay đổi/tái sử dụng ID và URI chuẩn**.

### Chọn cách thể hiện tenant hoặc tổ chức

Hai lựa chọn thường thấy:

~~~text
/v1/organizations/{organizationId}/orders/{orderId}
/v1/orders/{orderId}
~~~

Lựa chọn thứ nhất giúp client quan sát rõ tổ chức trong đường dẫn và có thể phù hợp nếu ID đơn **chỉ duy nhất theo tổ chức** hoặc thao tác có ý nghĩa theo ngữ cảnh tổ chức được chọn. Lựa chọn thứ hai phù hợp nếu đơn có ID toàn cục và được nhiều hệ thống tham chiếu độc lập với tổ chức.

**Không đưa tenant vào path chỉ để thay thế phân quyền.** Dù URI là `/organizations/org_a/orders/ord_517`, server vẫn phải xác minh người gọi có quyền trong `org_a` và trên chính `ord_517`. Không được tin rằng người dùng chỉ gửi những `organizationId` mà họ được phép dùng.

Tương tự, nếu tenant được xác định từ token hoặc host, phải tránh trường hợp host, token và path cùng cung cấp tenant mâu thuẫn nhưng backend chọn một giá trị tùy tiện. Hợp đồng cần có quy tắc kiểm tra, từ chối sai phạm và ngăn truy cập chéo tenant.

## 6. Lồng đường dẫn theo quan hệ sở hữu và vòng đời, không lồng theo sơ đồ tổ chức

Một quan hệ cha-con thường hợp lý nếu:

1. ID của con chỉ duy nhất trong cha.
2. Con không có ý nghĩa hoặc không được truy cập độc lập ngoài cha.
3. Vòng đời của con gắn chặt với cha.
4. Người dùng API thường thao tác con trong ngữ cảnh cha.

Ví dụ:

~~~text
/v1/orders/{orderId}/items/{itemId}
/v1/projects/{projectId}/tasks/{taskId}
~~~

Trong hai ví dụ này, con nằm dưới cha theo một ranh giới nghiệp vụ có ý nghĩa. Ngược lại, chuỗi quá dài như:

~~~text
/v1/companies/{companyId}/regions/{regionId}/warehouses/{warehouseId}/orders/{orderId}/shipments/{shipmentId}
~~~

thường làm lộ quá nhiều quan hệ biến động. Vận đơn có thể chuyển kho hoặc thực hiện một phần của nhiều đơn; nếu chính vận đơn có ID và vòng đời độc lập, `/v1/shipments/{shipmentId}` sẽ bền hơn. Quan hệ tới kho/đơn được diễn tả bằng thuộc tính hoặc link.

### Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Khái niệm cần công bố thành API"] --> B{"Có danh tính và vòng đời độc lập?"}
    B -->|"Có"| C["Cân nhắc URI cấp cao nhất<br/>/shipments/{shipmentId}"]
    B -->|"Không, phụ thuộc cha"| D{"ID chỉ có nghĩa trong cha?"}
    D -->|"Có"| E["Tài nguyên con<br/>/orders/{orderId}/items/{itemId}"]
    D -->|"Không"| F["Cân nhắc nhúng trong biểu diễn<br/>hoặc URI độc lập"]
    C --> G["Biểu diễn quan hệ bằng ID/link"]
    E --> H["Kiểm tra quyền trên cha và con"]
    F --> G
~~~

Đây là hướng dẫn ra quyết định, không phải công thức bắt buộc. Một tài nguyên cấp cao nhất vẫn có thể hỗ trợ đường dẫn con như một **lối duyệt tiện lợi**, miễn URI chuẩn được định nghĩa rõ.

### Phân biệt “tập hợp con” và “tài nguyên thuộc quyền sở hữu”

~~~text
GET /v1/customers/cus_104/orders
GET /v1/orders?customerId=cus_104
~~~

Hai endpoint có thể cùng cung cấp “đơn hàng của khách” nhưng không nhất thiết chứng minh mỗi đơn có danh tính phụ thuộc khách. Nếu khách được gộp tài khoản hoặc chuyển quyền quản lý, `/orders/{orderId}` có thể vẫn là URI chuẩn của đơn. Bộ sưu tập con `/customers/{customerId}/orders` là một **góc nhìn quan hệ**, không nhất thiết là nơi tạo ra danh tính khác.

Khi dùng nhiều tuyến truy cập, nên trả cùng `links.self` cho cùng đơn, và quyết định rõ việc tạo qua `POST /customers/{customerId}/orders` có được hỗ trợ hay chỉ dùng `POST /orders`. Không tạo nhiều cách ghi có quy tắc nghiệp vụ khác nhau ngoài ý muốn.

## 7. Chọn URI chuẩn khi tài nguyên có nhiều cách truy cập

**URI chuẩn (canonical URI)** là URI được hợp đồng xác định như địa chỉ ổn định để tham chiếu một tài nguyên. API có thể có alias hoặc tập hợp theo ngữ cảnh, nhưng các client cần một điểm thống nhất để lưu ID, liên kết và đối soát.

Một API đơn hàng minh họa:

~~~http
GET /v1/customers/cus_104/orders HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "data": [
    {
      "id": "ord_517",
      "customerId": "cus_104",
      "links": {
        "self": "/v1/orders/ord_517"
      }
    }
  ]
}
~~~

Tập hợp theo khách vẫn dẫn về `/v1/orders/ord_517`. Nếu API hỗ trợ `GET /v1/customers/cus_104/orders/ord_517` như alias, cần định nghĩa liệu nó trả cùng biểu diễn, cách kiểm tra quan hệ khách-đơn và hành vi khi đơn không còn thuộc khách đó. Đừng để client phải tự suy đoán endpoint nào “thật”.

### Khi URI có thể đổi, phải có chính sách rõ

Nếu tài nguyên thật sự chuyển danh tính hay thay phạm vi, cần có quy trình di chuyển. Có thể bao gồm ánh xạ ID cũ, thông báo phiên bản, thay thế liên kết, hỗ trợ URI cũ trong giai đoạn chuyển tiếp và chính sách redirect khi thích hợp. **Không mặc định mọi client API đều tự xử lý redirect an toàn**, nhất là với method có body hoặc chữ ký request; hành vi redirect và method phải được kiểm thử theo client cụ thể.

Một giải pháp phòng ngừa thường hiệu quả hơn: **đừng đặt thuộc tính dễ đổi vào URI định danh**. Email, tên hiển thị, trạng thái xử lý, vị trí kho và đơn vị phụ trách thường thuộc về biểu diễn tài nguyên.

## 8. Động từ nghiệp vụ: khi nào dùng tài nguyên, khi nào cần thao tác riêng?

Danh từ trong path giúp thiết kế nhất quán, nhưng không có nghĩa mọi hành vi đều là phép cập nhật trường tự do.

Ví dụ xác nhận đơn hàng có thể được biểu diễn:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-3"

{ "status": "confirmed" }
~~~

Nếu hợp đồng cho phép cập nhật trạng thái theo cách này, server vẫn phải kiểm tra **ai được xác nhận, trạng thái trước có hợp lệ, tồn kho có đủ và các điều kiện nghiệp vụ**. Client không tự ý gán mọi giá trị `status` chỉ vì trường xuất hiện trong JSON.

### Hành động có vòng đời riêng: mô hình hóa yêu cầu thành tài nguyên

Nếu “yêu cầu hủy đơn” có lý do, người duyệt, thời điểm gửi, trạng thái xử lý và kết quả riêng, nó là ứng viên tốt cho một tài nguyên nghiệp vụ:

~~~http
POST /v1/orders/ord_517/cancellations HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "reason": "customer_request"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/orders/ord_517/cancellations/can_91

{
  "id": "can_91",
  "orderId": "ord_517",
  "status": "pending",
  "links": {
    "self": "/v1/orders/ord_517/cancellations/can_91"
  }
}
~~~

Ở đây `cancellation` có danh tính và vòng đời. `202 Accepted` nghĩa là server đã nhận yêu cầu xử lý, **không có nghĩa đơn đã bị hủy**. Client theo dõi `/cancellations/can_91` và chỉ cập nhật nghiệp vụ của mình theo trạng thái được công bố.

Tuy nhiên, **không phải mọi động từ đều nên biến thành một bảng tài nguyên “request” riêng**. Nếu chỉ là một chuyển đổi nhỏ, tức thời và không có nhu cầu theo dõi độc lập, quy tắc cập nhật trên tài nguyên chính có thể đủ. Nếu API dùng endpoint lệnh như `POST /orders/{id}:confirm` hoặc `POST /orders/{id}/confirm`, cần xem đó là một **lựa chọn thiết kế có chủ đích**, ghi rõ tác động, tính idempotent, lỗi và quy tắc tên; tránh trộn nhiều kiểu lệnh không thống nhất.

### Ngôn ngữ nghiệp vụ quan trọng hơn danh từ hình thức

Những tên như `/actions`, `/operations` hay `/do-tasks` có vẻ là danh từ nhưng **không đủ mô tả khái niệm nghiệp vụ**. Nếu việc thanh toán là một đối tượng có lịch sử, `/payments/{paymentId}` thường mang ý nghĩa rõ hơn `/actions/{actionId}`.

Tương tự, không nên dùng `/orders/{id}/status` như một “đối tượng con” chỉ để tạo thêm endpoint nếu `status` là thuộc tính đơn giản của đơn. Chỉ cần endpoint riêng khi có lý do về vòng đời, quyền, hiệu năng hoặc mô hình đọc/ghi được nêu trong hợp đồng.

## 9. Thiết kế đường dẫn cho quan hệ giữa các tài nguyên

Quan hệ có thể chỉ là thuộc tính tham chiếu hoặc là tài nguyên có vòng đời riêng.

Ví dụ một đơn tham chiếu khách:

~~~json
{
  "id": "ord_517",
  "customerId": "cus_104",
  "links": {
    "self": "/v1/orders/ord_517",
    "customer": "/v1/customers/cus_104"
  }
}
~~~

Không cần tạo `/order-customer-relationships/{id}` nếu quan hệ “đơn thuộc khách” chỉ là một thuộc tính tham chiếu.

Ngược lại, nếu một nhân viên tham gia dự án với vai trò, ngày hiệu lực, người phê duyệt và trạng thái riêng, **membership** có thể là tài nguyên:

~~~text
/v1/project-memberships/{membershipId}
/v1/project-memberships?projectId={projectId}
/v1/projects/{projectId}/members
~~~

`/project-memberships/{membershipId}` định danh một quan hệ tham gia cụ thể; `/projects/{projectId}/members` có thể là danh sách **người dùng** đang tham gia. Hai tập hợp này không nhất thiết có cùng kiểu phần tử. Cần nói rõ đối tượng nào được trả về và URI chuẩn của từng phần tử.

### Quan hệ nhiều-nhiều không đòi path lồng vô hạn

Một đơn có nhiều vận đơn; một vận đơn có thể gom sản phẩm từ nhiều đơn. Thiết kế:

~~~text
/v1/orders/{orderId}
/v1/shipments/{shipmentId}
/v1/shipments?orderId={orderId}
~~~

thường dễ quản lý hơn đường dẫn định danh vận đơn nằm sâu dưới đơn hàng. Có thể thêm `/orders/{orderId}/shipments` để duyệt nếu thực sự hữu ích, nhưng mỗi vận đơn vẫn có `/shipments/{shipmentId}` làm URI chuẩn khi ID của vận đơn là độc lập.

## 10. Ví dụ xuyên suốt: bán hàng, kho và giao vận

Một mô hình tích hợp có thể gồm:

~~~mermaid
flowchart LR
    C["Customer<br/>cus_104"] -->|"đặt"| O["Order<br/>ord_517"]
    O -->|"gồm"| I["Order Item<br/>itm_01"]
    O -->|"được thực hiện bởi"| F["Fulfillment<br/>ful_73"]
    F -->|"tạo ra"| S["Shipment<br/>shp_82"]
    O -->|"có giao dịch"| P["Payment<br/>pay_32"]
~~~

Một bộ đường dẫn đề xuất:

| Tài nguyên | URI chuẩn | Lý do chọn phạm vi |
| --- | --- | --- |
| Khách hàng | `/v1/customers/{customerId}` | Khách hàng có danh tính riêng |
| Đơn hàng | `/v1/orders/{orderId}` | ID toàn cục, độc lập trạng thái và người phụ trách |
| Dòng hàng | `/v1/orders/{orderId}/items/{itemId}` | Dòng hàng chỉ có ID trong đơn |
| Lần xử lý xuất kho | `/v1/fulfillments/{fulfillmentId}` | Có quy trình và ID riêng, có thể tham chiếu nhiều nơi |
| Vận đơn | `/v1/shipments/{shipmentId}` | Được theo dõi độc lập với đơn và kho |
| Giao dịch thanh toán | `/v1/payments/{paymentId}` | Có kết quả và vòng đời riêng |
| Đơn theo khách | `/v1/orders?customerId={customerId}` | Truy vấn tập hợp, không tạo URI đơn mới |
| Vận đơn theo đơn | `/v1/shipments?orderId={orderId}` | Góc nhìn quan hệ của tập vận đơn |

### Luồng tạo và tham chiếu đơn hàng

Hệ thống bán hàng tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: order-pos-20261127-157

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
  "customerId": "cus_104",
  "status": "draft",
  "links": {
    "self": "/v1/orders/ord_517"
  }
}
~~~

Hệ thống kho cần đọc đơn theo URI đã lưu:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_517",
  "status": "confirmed",
  "items": [
    {
      "id": "itm_01",
      "sku": "SKU-RED-01",
      "quantity": 2
    }
  ]
}
~~~

Sau đó tạo một lần xử lý kho:

~~~http
POST /v1/fulfillments HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>

{
  "orderId": "ord_517",
  "warehouseId": "wh_03"
}
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/fulfillments/ful_73
Content-Type: application/json

{
  "id": "ful_73",
  "orderId": "ord_517",
  "warehouseId": "wh_03",
  "status": "pending"
}
~~~

Về sau, khi xuất kho từ `wh_03` sang `wh_07` theo nghiệp vụ, **fulfillment vẫn là `ful_73`** nếu cùng một lần xử lý; nó không cần đổi URI chỉ vì trường `warehouseId` thay đổi. Nếu nghiệp vụ tạo một lần xử lý mới hoàn toàn, server cấp ID khác và quy tắc lịch sử phải rõ.

Header `Idempotency-Key` trong ví dụ là **quy ước của API minh họa**, cần định nghĩa phạm vi, thời hạn lưu và hành vi khi gửi cùng key với payload khác. Nó giúp client tránh tạo hai đơn khi mạng gián đoạn, nhưng không tự xuất hiện chỉ vì đã chọn đường dẫn theo danh từ.

## 11. Thiết kế tài nguyên theo phạm vi quyền và nhiều tenant

Path có thể chứa `organizationId`, `workspaceId` hoặc `projectId` nhưng **mục đích định danh và mục đích phân quyền phải được tách rõ**.

Ví dụ:

~~~text
GET /v1/organizations/org_a/projects/prj_9
~~~

Nếu `prj_9` là duy nhất trên toàn nền tảng, việc lồng dưới `org_a` có thể chỉ biểu thị ngữ cảnh. Khi dự án được chuyển tổ chức, URI có thể thay dù dự án vẫn là cùng đối tượng. Một URI chuẩn độc lập như `/projects/prj_9` có thể bền hơn.

Nếu `prj_9` chỉ duy nhất trong `org_a`, path có `organizationId` có thể là thành phần bắt buộc của danh tính. Cần công bố điều đó, nhất là khi tích hợp giữa nhiều tổ chức.

### Kiểm tra quyền phải dựa trên tài nguyên thực

Giả sử token của bên gọi chỉ có quyền đọc đơn của `org_a`. Client thử:

~~~http
GET /v1/organizations/org_b/orders/ord_901 HTTP/1.1
Authorization: Bearer <access-token>
~~~

Server không được coi `organizationId` trong URL là bằng chứng người gọi có quyền. Nó phải xác minh token, tổ chức thực sự sở hữu đơn, quan hệ các ID, vai trò và phạm vi được cấp. Việc client đoán được một ID không cho phép đọc đối tượng đó.

Tùy chính sách, API có thể trả `403 Forbidden` hoặc `404 Not Found` nhằm không tiết lộ sự tồn tại của tài nguyên. Quy tắc phải nhất quán và được ghi trong hợp đồng. Đây là cách tránh các lỗi **Broken Object Level Authorization (BOLA/IDOR)** thường gặp khi API dùng ID trong path.

### Các đường dẫn đặc biệt theo danh tính người gọi

`/v1/me/profile` hoặc `/v1/me/notifications` có thể thuận tiện nếu API có ngữ cảnh người dùng đã xác thực. Đây là **đường dẫn theo quan hệ với principal hiện tại**; người gọi không nên suy ra nó là URI chuẩn bền vững của profile để hệ thống khác lưu đối chiếu. Nếu cần liên kết lâu dài, hợp đồng có thể trả URI chuẩn như `/users/{userId}` khi chính sách bảo mật cho phép.

Không đưa email, số giấy tờ, token hoặc bí mật vào path/query nếu không cần: URI thường đi vào access log, lịch sử trình duyệt, metric, tracing và có thể đi qua nhiều proxy.

## 12. Ký tự đặc biệt và khả năng tương thích của đường dẫn

Một đường dẫn đẹp nhưng không quy định cách encode dữ liệu vẫn có thể gây lỗi.

Giả sử mã tài liệu nghiệp vụ là `A/B+2026`. Nếu đặt trực tiếp:

~~~text
/v1/documents/A/B+2026
~~~

router có thể hiểu thành hai path segment. Khi cần truyền một giá trị trong segment, client phải **percent-encode theo từng thành phần**:

~~~text
/v1/documents/A%2FB%2B2026
~~~

Tuy nhiên, một số gateway hoặc router từ chối `%2F` hoặc giải mã nó thành slash trước khi chuyển request. Vì vậy **giải pháp thiết kế bền vững** thường là cấp ID opaque như `doc_721` và giữ mã nghiệp vụ ở thuộc tính `documentCode`.

Các quy tắc nên thống nhất:

- Dùng **UTF-8** cho dữ liệu Unicode; percent-encode byte cần thiết trong thành phần URI.
- Không encode toàn bộ URL như một chuỗi dữ liệu, vì dấu `/`, `?`, `&` và `=` đang phục vụ cú pháp.
- Phân biệt `+` trong query form encoding (có thể nghĩa là khoảng trắng) với dấu cộng thật (`%2B`).
- Không giải mã lặp: `%252F` có thể trở thành `%2F` rồi `/` sau hai lần decode, gây thay đổi tuyến định tuyến.
- Tránh ID dựa trên tên hiển thị, đường dẫn tệp hoặc chuỗi chứa `.`/`..` nếu chưa có quy tắc chuẩn hóa/bảo mật thống nhất.
- Xác định path có phân biệt chữ hoa chữ thường hay không. Theo cú pháp URI, path có thể case-sensitive; **không tự đổi chữ hoa/thường của ID**.
- Thống nhất cách xử lý dấu slash cuối và URI được redirect, nếu có.

Ở góc nhìn hợp đồng, không nên dựa vào khả năng thư viện hoặc proxy “tự sửa” đường dẫn. Client tạo URI bằng serializer phù hợp; server có parser và validation thống nhất; gateway, router và ứng dụng phải được kiểm tra tương thích.

## 13. Phương thức HTTP, lỗi và giới hạn ảnh hưởng đến cách đặt path

Path rõ nghĩa giúp chọn method, nhưng **không thay thế việc mô tả hành vi HTTP**.

| Tương tác | Ví dụ | Phản hồi thường gặp |
| --- | --- | --- |
| Đọc một phần tử | `GET /v1/orders/ord_517` | `200 OK` với biểu diễn |
| Đọc tập hợp | `GET /v1/orders` | `200 OK`, danh sách và phân trang |
| Tạo phần tử | `POST /v1/orders` | `201 Created`, `Location` nếu tạo ngay |
| Thay thế theo hợp đồng | `PUT /v1/orders/ord_517` | `200 OK` hoặc `204 No Content` khi thành công |
| Cập nhật một phần | `PATCH /v1/orders/ord_517` | `200 OK` hoặc `204 No Content` |
| Xóa/gỡ theo hợp đồng | `DELETE /v1/orders/ord_517` | `204 No Content` hoặc status phù hợp |
| Chấp nhận yêu cầu xử lý dài | `POST /v1/orders/ord_517/cancellations` | `202 Accepted` và URI theo dõi |

Một API có thể **không hỗ trợ** `PUT` hoặc `DELETE` cho đơn hàng vì nghiệp vụ không cho phép. Bảng chỉ mô tả các tương tác thường dùng.

Khi đặt tên và phạm vi đường dẫn, cần quy định lỗi:

- `400 Bad Request` khi path parameter hoặc query không hợp lệ theo quy ước.
- `401 Unauthorized` khi không có xác thực hợp lệ; `403 Forbidden` khi không đủ quyền.
- `404 Not Found` khi không có tài nguyên hoặc che giấu theo chính sách.
- `409 Conflict` khi tạo trùng quan hệ hoặc thao tác xung đột với trạng thái hiện tại.
- `412 Precondition Failed` khi ETag và `If-Match` không còn đúng trong cơ chế cập nhật có điều kiện.
- `429 Too Many Requests` hoặc `503 Service Unavailable` khi cần điều tiết lưu lượng và xử lý gián đoạn.

Đối với tập hợp lớn, phải có lọc, sắp xếp, phân trang và giới hạn số phần tử. Một URI đẹp như `/orders` không có nghĩa nên trả toàn bộ hàng triệu đơn cho một lần gọi. Nếu query phức tạp và tính toán lâu, cân nhắc tài nguyên tác vụ tìm kiếm/báo cáo theo nhu cầu thật, thay vì tạo hàng chục path khác nhau cho từng bộ lọc.

## 14. Tính ổn định, phiên bản hóa và khả năng mở rộng

Đường dẫn là hợp đồng được client ghi vào mã nguồn và dữ liệu; thay nó có thể gây lỗi dù schema JSON không đổi.

Một số thay đổi thường **không cần đổi URI chuẩn**:

- Bổ sung trường phản hồi tùy chọn, khi client cũ được yêu cầu bỏ qua trường chưa biết.
- Bổ sung query parameter tùy chọn với giá trị mặc định giữ hành vi cũ.
- Đổi cấu trúc database, chuyển microservice hoặc tách hàng đợi nội bộ.
- Thêm đường dẫn đọc thuận tiện theo quan hệ, miễn URI chuẩn vẫn nguyên.
- Bổ sung tài nguyên mới như `/returns` và `/return-items` có hợp đồng rõ.

Các thay đổi **có thể phá vỡ hợp đồng**:

- Đổi `/orders/{orderId}` sang `/customer-orders/{orderId}` mà không có chiến lược chuyển đổi.
- Đổi định nghĩa `orderId` từ ID toàn cục thành ID chỉ duy nhất theo tenant.
- Đổi ý nghĩa của path `/members` từ danh sách người dùng sang danh sách membership có schema khác.
- Chuyển một tài nguyên độc lập thành tài nguyên con bắt buộc đi qua tổ chức, khiến client phải bổ sung ID khác.
- Thay quy tắc chữ hoa/thường, percent-encoding hoặc slash cuối làm URI cũ bị từ chối.

### Giữ phạm vi phiên bản nhất quán

Nếu API chọn phiên bản ở URI:

~~~text
/v1/orders/{orderId}
/v2/orders/{orderId}
~~~

hãy xác định khi nào cần phiên bản mới, khoảng thời gian hỗ trợ phiên bản cũ và cách chuyển đổi. Không cần tạo phiên bản mới chỉ vì đổi backend. Cũng không nên “âm thầm” biến ý nghĩa đường dẫn trong cùng phiên bản nếu client cũ dựa vào định nghĩa trước đó.

Phiên bản hóa còn có thể qua header/media type; đường dẫn `/v1` chỉ là **một chiến lược**. Đối với người dùng API, điều quan trọng là họ biết đường dẫn và ngữ nghĩa nào đang được hỗ trợ.

### Chống tạo alias không kiểm soát

Nếu cùng một tài nguyên có nhiều đường dẫn ghi:

~~~text
POST /v1/orders
POST /v1/customers/{customerId}/orders
POST /v1/organizations/{organizationId}/orders
~~~

cần kiểm tra chúng dùng **cùng một quy tắc tạo đơn, chống trùng, phân quyền và cấp ID** hay khác nhau do mục đích nghiệp vụ. Nếu không có nhu cầu rõ, có thể chỉ công bố một đường dẫn tạo chuẩn và dùng query/tập hợp theo ngữ cảnh cho nhu cầu liệt kê.

## 15. Quy trình thực hành để xây bộ đường dẫn từ đề bài nghiệp vụ

Giả sử yêu cầu: “Nhân viên bán hàng tạo đơn cho khách; kho xuất hàng từng lần; một đơn có nhiều vận đơn; khách có thể yêu cầu trả từng mặt hàng.”

**Bước 1 — Chốt thuật ngữ và vòng đời.** Xác định `order`, `order-item`, `fulfillment`, `shipment`, `return-request`. Phân biệt yêu cầu trả hàng với phiếu hoàn tiền hoặc sự kiện hoàn trả.

**Bước 2 — Xác định phạm vi ID.** `orderId`, `shipmentId` có thể độc lập; `itemId` chỉ duy nhất trong đơn. Nếu `returnRequestId` là duy nhất toàn hệ thống, không nhất thiết đặt nó dưới đơn cho URI chuẩn.

**Bước 3 — Đặt tập hợp và phần tử.**

~~~text
/v1/orders
/v1/orders/{orderId}
/v1/orders/{orderId}/items
/v1/orders/{orderId}/items/{itemId}
/v1/fulfillments
/v1/fulfillments/{fulfillmentId}
/v1/shipments
/v1/shipments/{shipmentId}
/v1/return-requests
/v1/return-requests/{returnRequestId}
~~~

**Bước 4 — Xác định liên kết.** Trong `shipment` có thể có `orderIds` hoặc những liên kết thích hợp; `return-request` tham chiếu đến `orderId` và `itemIds`. Nếu không có quan hệ sở hữu độc quyền, dùng ID/link thay cho đường dẫn lồng sâu.

**Bước 5 — Bổ sung cách duyệt và lọc.**

~~~text
GET /v1/orders?customerId=cus_104&status=confirmed
GET /v1/shipments?orderId=ord_517
GET /v1/return-requests?orderId=ord_517
~~~

**Bước 6 — Định nghĩa tương tác và lỗi.** Với từng endpoint, ghi rõ method, request/response, status code, quyền, tính idempotent, validation và điều kiện cập nhật.

**Bước 7 — Đánh giá thay đổi giả định.** Nếu đơn đổi kho, khách đổi tên, đơn được tách vận đơn hoặc tổ chức tái cấu trúc, URI chuẩn nào còn đúng? Nếu một đường dẫn chỉ đúng khi thuộc tính biến động không đổi, cần xem lại.

**Bước 8 — Kiểm thử cùng bên tích hợp.** Yêu cầu kỹ sư chưa thiết kế API thử suy ra URI cho thao tác phổ biến; nếu họ liên tục phải đoán xem `/delivery`, `/shipping` hay `/shipment` mới đúng, từ vựng và quy ước chưa đủ rõ.

### Bảng ánh xạ từ API ban đầu sang hợp đồng ổn định hơn

| Đường dẫn ban đầu | Vấn đề | Phương án xem xét |
| --- | --- | --- |
| `GET /getOrdersOfUser?email=...` | Động từ trong path, email dễ đổi và có thể nhạy cảm | `GET /orders?customerId=...` |
| `POST /newSalesOrder` | Không theo quy tắc tập hợp tài nguyên | `POST /orders` |
| `GET /orders/confirmed/{id}` | Trạng thái biến động nằm trong URI định danh | `GET /orders/{id}` |
| `GET /orderItems/{itemId}` | ID dòng hàng chỉ duy nhất theo đơn | `GET /orders/{orderId}/items/{itemId}` |
| `GET /warehouses/{warehouseId}/shipments/{shipmentId}` | Vận đơn có thể chuyển kho; ID toàn cục | `GET /shipments/{shipmentId}` |
| `POST /cancelOrderNow` | Không mô tả quy trình hủy có duyệt | `POST /orders/{orderId}/cancellations` nếu yêu cầu hủy có vòng đời |
| `GET /data/all` | Không rõ tài nguyên, phạm vi, tải dữ liệu | Tập hợp theo miền, có lọc/phân trang |

Các đề xuất phải được kiểm chứng với yêu cầu nghiệp vụ. Không thay đổi mọi endpoint cũ một cách cơ học, vì những đường dẫn đã công bố có thể cần duy trì tương thích trong giai đoạn di chuyển.

## 16. Những nhầm lẫn dễ mắc

| Nhầm lẫn | Rủi ro | Cách xử lý |
| --- | --- | --- |
| “Path lúc nào cũng phải chứa toàn bộ chuỗi cha-con” | Đường dẫn dài và thay khi tổ chức/quan hệ đổi | Chỉ lồng khi danh tính/vòng đời con phụ thuộc cha |
| “Dùng số nhiều cho mọi segment là đủ RESTful” | Tên đẹp nhưng ý nghĩa và quyền vẫn mơ hồ | Mô tả tài nguyên, method, schema, lỗi và trạng thái |
| “Tenant có trong URI thì khỏi cần kiểm tra quyền” | BOLA/IDOR và truy cập chéo tenant | Phân quyền theo token, tài nguyên và quan hệ ID |
| “Mỗi cách lọc cần một endpoint riêng” | Bùng nổ đường dẫn và khó bảo trì | Dùng query có cấu trúc và giới hạn |
| “Mọi hành động phải là `/verb`” | URI trộn danh từ và động từ khó dự đoán | Dùng method hoặc tài nguyên yêu cầu có vòng đời |
| “Mọi hành động đều phải tạo một tài nguyên request mới” | Mô hình thừa và tăng độ phức tạp | Chỉ tạo tài nguyên riêng khi cần ID/lịch sử/theo dõi |
| “Dòng dữ liệu có khóa ngoại thì phải lồng dưới cha” | Phản ánh database thay vì giao ước nghiệp vụ | Đánh giá vòng đời, ID và cách tham chiếu |
| “Cùng ID có thể dùng nhiều URI ngang nhau mà không sao” | Khó cache, ký, đối soát và lưu bookmark | Chọn URI chuẩn và quy định alias |
| “Đổi tên microservice thì đổi path cũng được” | Làm hỏng client bên ngoài không liên quan nội bộ | Giữ biên API ổn định qua tái cấu trúc |
| “Tên khách, trạng thái, email là ID dễ đọc” | Đổi thuộc tính làm đổi địa chỉ hoặc lộ dữ liệu | Dùng ID ổn định và để thuộc tính ở biểu diễn |
| “Encoded slash luôn chạy qua mọi proxy” | Route sai hoặc bị chặn | Dùng ID opaque, kiểm tra parser/gateway |
| “GET tập hợp không có dữ liệu phải trả 404” | Client khó phân biệt tập rỗng và URI sai | Thường trả `200 OK` với mảng rỗng theo hợp đồng |

## 17. Checklist đánh giá đường dẫn trước khi công bố

- [ ] Mỗi tập hợp mang tên **khái niệm nghiệp vụ** rõ ràng, không phụ thuộc hàm hoặc bảng dữ liệu.
- [ ] Quy tắc chữ thường, danh từ số nhiều, dấu gạch nối, biến ID và slash cuối được áp dụng nhất quán.
- [ ] Phân biệt URI tập hợp, URI phần tử và query lọc/phân trang.
- [ ] Đã xác định phạm vi duy nhất và tính bất biến của từng ID.
- [ ] Tài nguyên con được lồng theo phạm vi/vòng đời có lý do, không theo mọi khóa ngoại hoặc tầng tổ chức.
- [ ] Một tài nguyên có URI chuẩn; các đường dẫn thuận tiện theo quan hệ không tạo danh tính mâu thuẫn.
- [ ] Trạng thái biến động, email, tên hiển thị và vị trí kho không nằm trong URI định danh nếu không thực sự là khóa ổn định.
- [ ] Các hành động nghiệp vụ được mô hình hóa nhất quán; yêu cầu bất đồng bộ có URI và trạng thái theo dõi khi cần.
- [ ] Phân quyền được kiểm tra trên từng tài nguyên và tenant, độc lập với việc người gọi biết ID.
- [ ] Dữ liệu path/query được mã hóa đúng thành phần; xử lý Unicode, slash và percent-encoding nhất quán qua gateway.
- [ ] Mỗi endpoint có method, schema, mã lỗi, quy tắc chống trùng và điều kiện cập nhật phù hợp.
- [ ] Chính sách phiên bản, alias/redirect, thay đổi ID và di chuyển client được công bố.
- [ ] Bộ lọc, phân trang, cache và giới hạn tải đáp ứng nhu cầu tích hợp thực tế.

## 18. Tự luyện theo tình huống

**Tình huống 1.** Một dự án có ID `prj_9` duy nhất toàn hệ thống. Dự án có thể chuyển từ tổ chức `org_a` sang `org_b`. Nên chọn URI chuẩn nào?

A. `/organizations/org_a/projects/prj_9`  
B. `/projects/prj_9`  
C. `/organizations/org_b/projects/prj_9`

**Gợi ý:** B thường bền hơn vì ID dự án độc lập với quan hệ tổ chức. Nếu cần liệt kê dự án của tổ chức, dùng `GET /projects?organizationId=org_a` hoặc một tập hợp theo ngữ cảnh, rồi bảo đảm kiểm tra quyền theo tenant/tổ chức.

**Tình huống 2.** Mỗi hóa đơn có số `0015` chỉ duy nhất trong từng chi nhánh, và số đó được bảo đảm không thay đổi. Có thể dùng `/invoices/0015` làm URI không?

**Gợi ý:** Không thể coi nó là duy nhất trên toàn API nếu nhiều chi nhánh dùng cùng số. Có thể thêm `branchId` như một phần phạm vi danh tính hoặc cấp ID hóa đơn toàn cục và giữ số chi nhánh thành thuộc tính.

**Tình huống 3.** Một client muốn xem mọi vận đơn của đơn hàng `ord_517`. Có nhất thiết đưa `orderId` vào URI chuẩn của từng vận đơn?

**Gợi ý:** Không. Có thể dùng `GET /shipments?orderId=ord_517` cho truy vấn và `GET /shipments/{shipmentId}` cho một vận đơn độc lập; đường dẫn con tùy chọn chỉ là lối duyệt.

**Tình huống 4.** Nhân viên yêu cầu hủy đơn, có thể cần hai ngày phê duyệt và có mã hồ sơ. Nên đặt `POST /cancelOrder` hay tạo một loại tài nguyên?

**Gợi ý:** Tài nguyên yêu cầu hủy như `/orders/{orderId}/cancellations` có lý do nghiệp vụ rõ: mỗi yêu cầu có ID, trạng thái và URI theo dõi. Tránh trả “đã hủy” ngay khi mới chấp nhận xử lý.

**Tình huống 5.** Một hệ thống quản lý dự án dùng `GET /projects/prj_9/tasks?status=open`, sau đó người quản lý đổi task từ `open` sang `closed`. URI nào nên được lưu để tham chiếu task?

**Gợi ý:** URI chuẩn của chính task, ví dụ `/projects/prj_9/tasks/t_17` nếu ID task chỉ duy nhất trong dự án, hoặc `/tasks/t_17` nếu ID toàn cục. Không dùng URI danh sách lọc theo trạng thái.

## Ghi nhớ

Một đường dẫn API tốt trả lời được **“đây là tài nguyên nghiệp vụ nào?”**, **“ID có nghĩa trong phạm vi nào?”** và **“URI có còn đúng khi trạng thái hoặc quan hệ thay đổi không?”**. Dùng **danh từ nhất quán** cho tài nguyên, **HTTP method** cho tương tác, **query** cho lọc và **path lồng** khi phạm vi danh tính hoặc vòng đời thật sự cần đến đối tượng cha. Khi kết hợp với URI chuẩn, kiểm tra quyền, quy tắc mã hóa, xử lý lỗi và chính sách tương thích, hệ thống đường dẫn trở thành phần ổn định của hợp đồng tích hợp giữa các hệ thống độc lập.
