# Nhận diện các thiết kế URI khiến bên gọi phụ thuộc cấu trúc nội bộ

## 1. Vì sao một đường dẫn API có thể trở thành gánh nặng lâu dài?

Giả sử một hệ thống bán hàng công bố API:

```http
GET /api/mysql/order_tbl/5831?join=order_item_tbl HTTP/1.1
Host: sales.example.test
Accept: application/json
```

Ban đầu endpoint này hoạt động. Nhưng sau đó đội cung cấp đổi tên bảng `order_tbl` thành `orders`, tách dòng hàng sang dịch vụ khác hoặc thay MySQL bằng một hệ quản trị khác. **Có cần bắt tất cả ứng dụng đối tác đổi URL không?** Nếu có, hợp đồng API đã vô tình biến một quyết định triển khai nội bộ thành điều mà bên gọi phải hiểu và duy trì.

Thiết kế có thể bền vững hơn là:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: sales.example.test
Accept: application/json
```

Ở đây API công bố **tài nguyên đơn hàng** và định danh nghiệp vụ ổn định. Máy chủ có thể tự quyết định đọc một bảng, nhiều bảng, gọi nhiều dịch vụ hoặc lấy dữ liệu tổng hợp. Bên gọi chỉ dựa vào hợp đồng quan sát được: phương thức, URI, cách nhận diện đơn, schema, ngữ nghĩa và lỗi.

Đó là vấn đề trọng tâm của chương **Mô hình tài nguyên và thiết kế URI**: **phân biệt cấu trúc công khai mang ý nghĩa nghiệp vụ với chi tiết nội bộ không nên trở thành phụ thuộc của client**.

### 1.1. Phụ thuộc cấu trúc nội bộ nghĩa là gì?

Một thiết kế URI tạo **rò rỉ trừu tượng** (*leaky abstraction*) khi để client phải biết hoặc giả định về một chi tiết mà bên cung cấp muốn có quyền thay đổi độc lập. Ví dụ:

- Tên bảng, khóa chính, tên cột hoặc tên stored procedure.
- Tên class/controller, phương thức trong code, package hoặc framework.
- Tên microservice, pod, host triển khai, shard hoặc cluster cơ sở dữ liệu.
- Cách sắp xếp thư mục, đường dẫn tệp vật lý hoặc phiên bản ứng dụng nội bộ.
- Một quan hệ cha–con chỉ đúng với mô hình lưu trữ hôm nay, không phải ngữ nghĩa nghiệp vụ ổn định.
- Thứ tự bản ghi trong kho lưu trữ hoặc offset kỹ thuật bị client xem như định danh lâu dài.

Không phải URI chứa từ `internal` hoặc có nhiều cấp là chắc chắn sai. Câu hỏi quan trọng hơn là:

> **Nếu đội cung cấp thay đổi một chi tiết triển khai nhưng giữ nguyên khả năng nghiệp vụ, client có buộc phải thay đổi URI hoặc cách hiểu URI không?**

Nếu câu trả lời thường xuyên là “có”, cần kiểm tra mức độ ràng buộc giữa hợp đồng và cấu trúc nội bộ.

## 2. Hợp đồng công khai khác mô hình triển khai

Một API hướng tài nguyên thường công bố **danh tính**, **quan hệ**, **biểu diễn** và **thao tác được hỗ trợ**. Tất cả cần tương ứng với ngôn ngữ mà người tiêu thụ API có thể hiểu, không nhất thiết tương ứng với bảng hoặc hàm nào trong backend.

| Nội dung | Có thể là phần hợp đồng công khai | Nên là quyền lựa chọn nội bộ |
| --- | --- | --- |
| Đối tượng | Đơn hàng `/orders/{orderId}` | Đơn lưu trong mấy bảng hoặc mấy dịch vụ |
| Danh tính | `orderId` là mã ổn định được công bố | Khóa chính database, thứ tự insert, shard chứa dữ liệu |
| Quan hệ | Một đơn có các kiện giao `/orders/{id}/shipments` | Cách join bảng hoặc tổ chức event stream |
| Trạng thái | `CONFIRMED`, `CANCELLED` và ý nghĩa rõ | Tên enum trong code, cột trạng thái, class xử lý |
| Giao tiếp | HTTPS, HTTP method, schema, mã lỗi | Framework route/controller, server/process nhận request |
| Quyền | Client chỉ đọc đơn của tài khoản được phép | Phân vùng database hoặc cache nội bộ |
| Hiệu năng đã cam kết | Phân trang, giới hạn, độ trễ khi có thỏa thuận | Index, query plan, batch, cache implementation |

Một URI “đẹp” chưa bảo đảm tách biệt hoàn toàn: nếu `/orders/5831` ổn định nhưng `5831` là ID vật lý được cấp lại khi di trú dữ liệu, client vẫn phụ thuộc cách lưu trữ. Ngược lại, một mã kỹ thuật có thể được công bố an toàn nếu bên cung cấp cam kết **giữ nguyên tính ổn định và không gian định danh** của nó qua thay đổi nội bộ.

### 2.1. Tên nghiệp vụ không đồng nghĩa hình dạng URL duy nhất

Những cách sau có thể là lựa chọn API hợp lệ tùy hợp đồng:

```text
GET /v1/orders/ORD-5831
GET /v1/orders?externalOrderId=SHOP-5831
GET /v1/accounts/ACC-42/orders
```

Endpoint đầu nhận diện một đơn; endpoint thứ hai tra cứu theo thuộc tính; endpoint thứ ba liệt kê các đơn thuộc tài khoản theo **ngữ cảnh nghiệp vụ**. Không cần ép toàn bộ API về một loại URL. Vấn đề là client có được bảo đảm về **định danh, bộ lọc, quyền và quan hệ** hay chỉ đang học cách backend truy vấn dữ liệu.

## 3. Những dấu hiệu URI đang làm lộ cấu trúc lưu trữ

### 3.1. Đưa tên bảng, cột và thao tác SQL vào path

Ví dụ có rủi ro:

```text
GET /api/tables/order_header/5831
GET /api/order_header/5831/join/order_details
GET /api/sql/select?table=orders&where=customer_id:91
POST /api/stored-procedures/sp_create_order
```

Bên gọi phải biết bảng nào chứa dữ liệu, tên bảng nào là “bảng chính” và cách liên kết dữ liệu. Khi cơ sở dữ liệu được chuẩn hóa lại, đổi tên cột hoặc chuyển một phần dữ liệu sang dịch vụ khác, bề mặt API cũng có xu hướng đổi theo.

Một cách mô hình hóa theo hợp đồng:

```text
GET  /v1/orders/ORD-5831
GET  /v1/orders/ORD-5831/items
POST /v1/orders
```

Client quan tâm một đơn và các dòng hàng của đơn; **không có nghĩa server phải lưu chúng chung một database**. Hợp đồng riêng vẫn cần nêu cách tạo, liệt kê, kiểm tra quyền, xử lý lỗi và schema.

**Lưu ý:** API quản trị cơ sở dữ liệu, dịch vụ query chuyên biệt hoặc công cụ dành cho DBA *có thể* cố ý công bố bảng và SQL vì đó chính là nghiệp vụ của API. Rủi ro xuất hiện khi chi tiết này bị đưa vào **API tích hợp đơn hàng** mà consumer không cần biết.

### 3.2. Đưa khóa chính database thành định danh không được bảo đảm

Ví dụ:

```text
GET /v1/orders/5831
```

Không thể kết luận URI này sai chỉ vì ID là số. Vấn đề là **con số 5831 có ý nghĩa gì trong hợp đồng**. Nếu đây là khóa chính của bảng, bị cấp lại sau khi di trú hoặc có thể trùng giữa hai tenant, client lưu đường dẫn lâu dài sẽ bị lỗi hoặc trỏ nhầm.

Thiết kế cần công bố những quy tắc như:

- `orderId` là định danh duy nhất trong phạm vi nào: toàn API, từng tenant hay từng đối tác?
- ID có ổn định trong vòng đời tài nguyên và sau khi đổi hệ thống lưu trữ không?
- ID có thể được sử dụng lại sau khi xóa tài nguyên không?
- Nếu client có mã riêng `clientOrderId`, API đối chiếu nó với ID server thế nào?
- URI cũ có còn truy cập được nếu tài nguyên chuyển vùng, chuyển dịch vụ hoặc đổi khóa nội bộ không?

Có thể dùng mã công khai `ORD-5831`, UUID, ULID hoặc một định danh opaque khác; **không có yêu cầu phổ quát rằng mọi URI phải dùng UUID**. Chọn kiểu nào cần giải thích ngữ nghĩa, độ ổn định và khả năng tương thích.

### 3.3. Dùng URI như đường dẫn tới tệp vật lý

Ví dụ:

```text
GET /api/files/var/data/archive/2026/11/ORD-5831.json
GET /uploads/s3-bucket-prod-a/tenant91/invoices/883.pdf
```

Nếu một đối tượng được công bố để tra cứu lâu dài, cách đặt này có thể buộc client biết cấu trúc folder hoặc tên bucket. Khi tài liệu được chuyển kho lưu trữ, đường dẫn dễ hỏng.

Đối với một **tài nguyên hóa đơn**, cân nhắc:

```text
GET /v1/invoices/INV-883
GET /v1/invoices/INV-883/document
```

Dịch vụ có thể trả nội dung tệp hoặc phát hành URL tải xuống có thời hạn, tùy yêu cầu và quyền. **Signed URL** tới object storage là trường hợp hợp lý khi mục đích của nó là **quyền tải tạm thời**, không phải URI định danh ổn định. Cần phân biệt rõ URL có thời hạn với link chính thức của hóa đơn.

## 4. Dấu hiệu URI làm lộ cấu trúc code và triển khai

### 4.1. Tên controller, class, method hoặc framework

Ví dụ:

```text
POST /api/OrderController/ConfirmOrderAction
GET  /api/com.company.orders.OrderService/getOrderById
POST /api/v2/OrderManagementBean/doCancel
```

Nếu bên cung cấp đổi framework, rename class, thay kiến trúc controller hoặc chia method thành nhiều bước, client không có lý do nghiệp vụ để phải biết thay đổi đó.

Có thể công bố:

```text
GET  /v1/orders/{orderId}
POST /v1/orders/{orderId}:confirm
POST /v1/orders/{orderId}:cancel
```

Những URI có động từ **không mặc nhiên là lỗi thiết kế**. Một hành động nghiệp vụ như “xác nhận đơn” có thể cần hợp đồng riêng về tiền điều kiện, tác dụng phụ và retry. Điều cần tránh là **lộ tên hàm triển khai** như `doConfirmV3Internal` thay vì đặt tên năng lực nghiệp vụ ổn định.

### 4.2. Tên microservice, pod, host hoặc số phiên bản triển khai

Ví dụ có rủi ro:

```text
https://orders-service-v4-pod-07.internal.example.test/order/5831
https://cluster-b-east.example.test/shard-12/orders/5831
/api/services/orders-service-2026-11-27/orders/5831
```

Đưa client phụ thuộc trực tiếp vào tên pod, shard hoặc vị trí container khiến vận hành khó mở rộng hoặc chuyển vùng. Khi scale, failover hoặc thay kiến trúc, backend buộc phải giữ đường dẫn kỹ thuật cũ hoặc cập nhật mọi consumer.

Một giao diện công khai có thể dùng:

```text
https://api.example.test/v1/orders/ORD-5831
```

Phía sau là gateway, bộ định tuyến hoặc lớp dịch vụ tự điều phối:

```mermaid
flowchart LR
    C["Consumer"] -->|"GET /v1/orders/ORD-5831"| A["API công khai"]
    A --> R["Bộ định tuyến nội bộ"]
    R --> S1["Orders Service"]
    R --> S2["Orders Service khác"]
    S1 --> DB1[("Kho dữ liệu A")]
    S2 --> DB2[("Kho dữ liệu B")]
    Note["Client không cần biết shard / pod / cluster"]
    R -.-> Note
```

**Không phải mọi ranh giới triển khai đều phải bị che tuyệt đối.** Một API có yêu cầu đặt dữ liệu tại khu vực pháp lý cụ thể có thể phải công bố endpoint theo vùng. Khi “vùng” là **cam kết dữ liệu/độ trễ/quyền cư trú dữ liệu** chứ không chỉ là nơi đặt máy chủ hôm nay, công bố vùng có thể có ý nghĩa nghiệp vụ. Hãy phân biệt `region` công khai trong hợp đồng với `shard-12` kỹ thuật.

### 4.3. Nhúng biến thể nội bộ vào URI thay vì version hợp đồng

Ví dụ:

```text
/api/orders/new-implementation-2/5831
/api/orders/blue-deployment/5831
/api/orders/java17/5831
```

Những đường dẫn trên bộc lộ cơ chế rollout hoặc nền tảng thực thi. Nếu `blue-deployment` biến mất sau một lần phát hành, consumer lưu đường dẫn sẽ bị hỏng.

Phiên bản công khai như `/v1/orders/{id}` có thể hợp lý nếu tổ chức chọn **versioning trong path**. Nhưng `v1` phải đại diện cho **cam kết tương thích của API**, không phải số phiên bản service, class hay container.

## 5. Dấu hiệu lồng đường dẫn phản ánh cây nội bộ thay vì quan hệ nghiệp vụ

Đường dẫn lồng nhau không sai. Nó hữu ích khi tài nguyên con chỉ có ý nghĩa trong phạm vi tài nguyên cha:

```text
/v1/orders/ORD-5831/items/ITEM-2
```

Một dòng hàng thường nằm trong đúng một đơn; `orderId` tạo ngữ cảnh có ý nghĩa, còn `itemId` có thể chỉ duy nhất trong đơn.

Nhưng hãy xem:

```text
/v1/customers/CUS-91/accounts/ACC-42/orders/ORD-5831/warehouses/WH-1/shipments/SHP-77
```

Đường dẫn này có thể đang chép **cấu trúc join hoặc chuỗi service**. Nếu đơn chuyển tài khoản sở hữu, đơn hàng được gộp, hoặc kiện chuyển kho, URL của **cùng một kiện** có phải đổi không? Nếu tài nguyên vẫn là `SHP-77` nhưng URI buộc thay theo nơi lưu trữ hoặc một quan hệ có thể đổi, nó sẽ khó được dùng như định danh ổn định.

Có thể tách:

```text
GET /v1/shipments/SHP-77
GET /v1/orders/ORD-5831/shipments
GET /v1/warehouses/WH-1/shipments
```

Ở đây:

- `/shipments/SHP-77` là **URI chính thức** của kiện có danh tính riêng.
- `/orders/ORD-5831/shipments` là **collection theo quan hệ** với đơn.
- `/warehouses/WH-1/shipments` là **collection theo ngữ cảnh kho**, nếu nghiệp vụ cần và quyền cho phép.

Không cần công bố cả ba nếu client không có nhu cầu. Mục tiêu là tách **danh tính bền vững của kiện** khỏi những mối quan hệ có thể thay đổi.

### 5.1. Câu hỏi kiểm tra một URI lồng

1. Nếu bỏ cấp cha, tài nguyên con còn có danh tính và vòng đời độc lập không?
2. Quan hệ cha–con có **luôn đúng trong nghiệp vụ** hay chỉ đúng vì đang lưu cùng bảng/dịch vụ?
3. Nếu cha đổi tên, chuyển quyền quản lý hoặc phân vùng, URI con có buộc đổi không?
4. Bên gọi có cần cung cấp từng cấp cha để kiểm tra quyền hoặc xác định tài nguyên không?
5. Có một URI chính thức cho tài nguyên con không, hay vô tình tồn tại nhiều URL cùng định danh mà không có quy ước?
6. Quyền đọc collection theo cha có giống quyền đọc từng tài nguyên con không?

Nếu tài nguyên con thực sự phụ thuộc vào cha, nested URI có thể là lựa chọn phù hợp. Nếu chỉ có quan hệ tham chiếu, cân nhắc giữ tài nguyên độc lập và công bố endpoint liệt kê theo ngữ cảnh.

## 6. Trường hợp cần phân biệt: ngữ cảnh nghiệp vụ và chi tiết hạ tầng

Một số thông tin trông như cấu trúc nội bộ nhưng là **một phần thật của miền nghiệp vụ**.

| Thành phần trong URI | Khi có thể là hợp đồng hợp lý | Khi có thể là rò rỉ nội bộ |
| --- | --- | --- |
| `tenantId` | Tenant là phạm vi danh tính/ủy quyền được công bố, ID duy nhất trong tenant | Tenant chỉ được gắn với tên database hoặc shard mà client không nên biết |
| `region` | Dữ liệu phải ở khu vực được chọn theo yêu cầu tuân thủ hoặc mức phục vụ | “Region” chỉ là cluster đặt tạm; có thể đổi mà không ảnh hưởng nghiệp vụ |
| `accountId` | Account là đối tượng nghiệp vụ mà client có quyền thao tác | Account ID thực chất là tên schema DB |
| `version` | `v1` là hợp đồng được hỗ trợ có chính sách tương thích | `v1` trùng với build hoặc release nội bộ được tăng hằng tuần |
| `warehouseId` | Bên gọi cần chọn kho thực tế để giữ/giao hàng | Kho chỉ dùng để định tuyến nội bộ mà bên gọi không có lý do lựa chọn |
| `itemId` trong `/orders/{id}/items/{itemId}` | Item chỉ định danh được trong phạm vi đơn | Item có ID toàn cục, nhưng API ép đi qua chuỗi quan hệ có thể thay đổi |

**Đặt tên theo ngôn ngữ nghiệp vụ** là gợi ý mạnh, không phải phép thử tuyệt đối. Cần xác nhận với bên tiêu thụ API: họ thật sự hiểu và sử dụng khái niệm này như một phần hợp đồng hay chỉ được đội backend hướng dẫn điền cho chạy được?

## 7. Chuyển từ URI phụ thuộc nội bộ sang URI ổn định

Giả sử dịch vụ kho từng công bố:

```text
GET /api/inventory-db/stock_rows/928731?warehouse_table=wh_east
```

Client phải biết `stock_rows`, `wh_east` và khóa của bảng. Trong khi đó, nhu cầu thực là **xem tồn khả dụng của SKU tại một kho nghiệp vụ cụ thể**.

### 7.1. Xác định khái niệm công khai trước khi đổi URL

Bên cung cấp và tiêu thụ cần làm rõ:

- Client muốn hỏi **tồn khả dụng**, **tồn vật lý** hay **tồn có thể cam kết**? Các số này có thể khác nhau.
- `sku` và `warehouseId` là định danh nghiệp vụ có ý nghĩa đối với client hay chỉ là khóa lưu trữ?
- API đọc một snapshot tại thời điểm nào, độ tươi dữ liệu có được cam kết không?
- Việc đọc tồn có cấp quyền giữ hàng không? **Không**, trừ khi hợp đồng thiết kế như vậy.
- Nếu SKU không tồn tại, kho không tồn tại hoặc bên gọi không được xem kho, HTTP response và mã lỗi nào được công bố?

Một thiết kế theo ngữ nghĩa công khai có thể là:

```http
GET /v1/warehouses/WH-HCM-01/inventory/SKU-1024 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-1024",
  "warehouseId": "WH-HCM-01",
  "availableQuantity": 18,
  "unit": "item",
  "asOf": "2026-11-27T09:30:00Z"
}
```

Ở đây `WH-HCM-01` là **kho nghiệp vụ** mà consumer có thể nhận diện và được phép truy cập. Nếu ứng dụng chỉ cần xem tổng tồn mà không quan tâm kho nào xử lý, việc bắt client chọn `warehouseId` có thể vẫn là chi tiết nội bộ không cần thiết. Khi đó một URI khác có thể phù hợp hơn:

```text
GET /v1/products/SKU-1024/availability
```

**Không có một URI duy nhất tối ưu trong mọi tình huống**. Hợp đồng phải bắt đầu từ câu hỏi nghiệp vụ, không từ bảng dữ liệu đang có.

### 7.2. Tách lớp API công khai khỏi logic định tuyến và dữ liệu

```mermaid
flowchart TD
    A["Client: GET /v1/products/{sku}/availability"] --> B["API/contract boundary"]
    B --> C["Xác thực + quyền + quy tắc nghiệp vụ"]
    C --> D{"Chọn nguồn dữ liệu nội bộ"}
    D --> E["Kho dữ liệu / shard A"]
    D --> F["Kho dữ liệu / shard B"]
    D --> G["Inventory service khác"]
    E --> H["Chuẩn hóa kết quả theo hợp đồng"]
    F --> H
    G --> H
    H --> I["Response ổn định: availableQuantity, unit, asOf"]
```

Đây là một dạng **lớp chống rò rỉ mô hình nội bộ**. Bên cung cấp chịu trách nhiệm dịch giữa định danh/ngữ nghĩa công khai và các khóa hoặc cấu trúc bên trong. Client không cần biết dữ liệu từ shard nào; đổi index, database hay thuật toán chọn nguồn không tự khiến URL hoặc schema phải đổi.

Tách này có chi phí: cần chuyển đổi ID, định tuyến, quan sát lỗi và kiểm soát hiệu năng. Không phải mọi hệ thống cần một gateway riêng; lớp hợp đồng có thể nằm trong chính dịch vụ nếu đảm bảo giữ được ranh giới.

### 7.3. Làm rõ các cam kết không phải cấu trúc URI

URL không thể truyền tải toàn bộ hợp đồng. API vẫn cần công bố:

| Nội dung | Ví dụ cam kết cần mô tả |
| --- | --- |
| Danh tính | `sku` và `warehouseId` ổn định, phạm vi duy nhất, không được client tự giải mã ID |
| Dữ liệu | `availableQuantity` là số sản phẩm khả dụng, không phải số thùng |
| HTTP | `GET` chỉ đọc; mã `404`, `403`, `429`, `503` theo trường hợp |
| Bảo mật | Token hợp lệ và quyền đọc tồn tại kho liên quan |
| Độ tin cậy | Timeout không làm thay đổi dữ liệu; lỗi hạ tầng được phân biệt với “hết hàng” |
| Hiệu năng | Phân trang nếu liệt kê nhiều SKU, giới hạn tốc độ và độ tươi dữ liệu khi có cam kết |
| Tương thích | Chính sách hỗ trợ URI cũ, thay đổi schema và phiên bản |

Một URI mới có tên nghiệp vụ tốt nhưng response đổi nghĩa `availableQuantity` vẫn phá vỡ hợp đồng. Việc giảm phụ thuộc nội bộ phải đi cùng **ổn định cú pháp, ngữ nghĩa và hành vi**.

## 8. Nhận diện phụ thuộc qua hành vi của client

Không phải mọi phụ thuộc xuất hiện trong cấu trúc URI. Có những giả định client tự suy ra từ URL hoặc mã trả về:

| Giả định của consumer | Vì sao nguy hiểm | Hướng hợp đồng phù hợp |
| --- | --- | --- |
| `/orders/1001` thì order `1002` chắc tồn tại | ID tăng dần là chi tiết cấp phát, không có ý nghĩa danh sách | Dùng API collection/filter/pagination |
| `/shard-5/...` phản ánh dữ liệu luôn ở shard 5 | Hệ thống có thể re-shard | Giữ URI công khai, định tuyến nội bộ |
| `/customers/{id}/orders/{id}` là đường dẫn duy nhất tới đơn | Quan hệ ownership có thể thay đổi, có thể có canonical URI riêng | Công bố URI chính thức và endpoint quan hệ |
| Sau khi gọi `/api/v2/...` response luôn nhanh hơn `/v1` | Version giao diện không là một cam kết hiệu năng | Công bố SLO nếu có, đo và kiểm chứng |
| Mọi link từ server đều cùng origin, an toàn chuyển bearer token | Link có thể trỏ sang origin khác | Kiểm tra origin, chính sách follow-link, không gửi bí mật bừa bãi |
| ID có 4 ký tự tiền tố là mã trung tâm dữ liệu | Mã cấu trúc nội bộ có thể đổi | Xem ID như chuỗi opaque; cần field ngữ nghĩa riêng nếu region là nghiệp vụ |
| Hệ thống đổi `status` thì phải đổi URI | URI không nhất thiết bao gồm trạng thái | Dùng ID bền vững và trường `status` được công bố |

### 8.1. URI có chứa trạng thái hoặc vị trí có thể thay đổi

Ví dụ:

```text
/v1/orders/pending/ORD-5831
/v1/orders/completed/ORD-5831
```

Nếu cùng một đơn đổi trạng thái từ `pending` sang `completed`, URI có thể đổi theo. Đây chưa chắc sai nếu hai URI đại diện cho **hai collection theo trạng thái**, nhưng dễ rủi ro khi client lưu chúng như danh tính duy nhất của đơn.

Một mô hình rõ hơn:

```text
GET /v1/orders/ORD-5831
GET /v1/orders?status=PENDING
GET /v1/orders?status=COMPLETED
```

URI chính thức của đơn không đổi theo status; các collection và bộ lọc đại diện cho tập kết quả **thay đổi theo thời điểm**. Client không nên lấy `nextCursor` hoặc thứ tự danh sách làm ID của đơn.

### 8.2. URI chứa thông tin môi trường phải có mục đích công khai

Địa chỉ `https://api.staging.example.test` và `https://api.example.test` dùng cho **hai môi trường tích hợp khác nhau** là điều bình thường. Tuy nhiên, đường dẫn công khai như `/api/deployment-20261127/...` không nên đổi theo mỗi lần deploy nếu consumer cần URL ổn định.

Client nên nhận base URL môi trường qua cấu hình, chứ không cần đọc tên pod hoặc host nội bộ từ response. Nếu API trả absolute link, cần bảo đảm link tương ứng môi trường và chính sách bảo mật, không vô tình trả tên host nội bộ cho đối tác.

## 9. Phân quyền và bảo mật: che chi tiết không thay thế kiểm tra quyền

Một URI chứa khóa database không tự động gây lỗ hổng; một URI có UUID khó đoán cũng không tự động an toàn. Vấn đề bảo mật chính là **server có kiểm tra bên gọi được phép đọc/sửa đúng tài nguyên không**.

Ví dụ request:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: sales.example.test
Authorization: Bearer <access-token>
```

Server phải xác minh danh tính, quyền đọc đơn và quan hệ của bên gọi với `ORD-5831`. Không cho phép đọc chỉ vì token hợp lệ hoặc vì ID đúng cú pháp. Những API lồng như `/accounts/ACC-42/orders/ORD-5831` còn phải xác minh **đơn thực sự thuộc tài khoản được chỉ định**; chỉ dùng ID con để truy vấn rồi bỏ qua ID cha có thể tạo lỗi BOLA/IDOR.

Một số rủi ro liên quan trực tiếp đến rò rỉ nội bộ:

- Endpoint công bố tên bảng, query hoặc cột có thể vô tình cho phép consumer suy ra hoặc điều khiển cấu trúc truy vấn.
- ID encode `tenantId`/`shard` có thể lộ thông tin kiến trúc; không nên coi format ID là bí mật bảo vệ hệ thống.
- Error response không nên tiết lộ raw SQL, tên DB, đường dẫn file hay stack trace để “giải thích URL sai”.
- URI chứa bí mật, token truy cập hoặc thông tin cá nhân có nguy cơ xuất hiện ở log, lịch sử truy cập và nơi chia sẻ link; **HTTPS bảo vệ trên đường truyền nhưng không che chúng tại endpoint**.
- Các absolute link do một bên khác cung cấp cần chính sách kiểm tra đích để tránh SSRF hoặc gửi credential qua domain không được phép.

**An toàn không đến từ việc làm URI khó đoán**, mà đến từ ranh giới truy cập rõ ràng, xác thực, phân quyền, validation, hạn chế dữ liệu và kiểm soát vận hành.

## 10. Tác động tới hiệu năng và độ tin cậy của tích hợp

Tách URI khỏi backend không có nghĩa bỏ qua chi phí xử lý. Một endpoint công khai như `/v1/orders/{id}` có thể tổng hợp từ nhiều dịch vụ; điều này làm tăng nguy cơ timeout và lỗi phụ thuộc nếu thiết kế thiếu kiểm soát.

### 10.1. Tránh để client tự gọi theo sơ đồ join nội bộ

Ví dụ thiết kế cũ buộc client:

1. Gọi `/api/order_tbl/5831` để lấy `customer_pk`.
2. Gọi `/api/customer_tbl/91` để lấy tên khách.
3. Gọi `/api/order_item_tbl?order_pk=5831` để lấy các dòng hàng.
4. Gọi `/api/warehouse_tbl?item_pk=...` để suy ra trạng thái giao.

Client phải hiểu sơ đồ join và thực hiện nhiều request. Khi backend đổi mô hình dữ liệu, client phải cập nhật luồng gọi.

Hợp đồng rõ ràng hơn có thể cung cấp `GET /v1/orders/{id}` với **biểu diễn tóm tắt phù hợp**, kèm link tới collection liên quan. Tuy nhiên, không nên nhúng mọi dữ liệu không giới hạn: cần phân trang, tùy chọn trường/`include` có giới hạn và xác định độ tươi dữ liệu.

### 10.2. API công khai ổn định cần xử lý lỗi hạ tầng

Nếu kho dữ liệu chuyển shard và dịch vụ tạm lỗi, client cần nhận lỗi theo **hợp đồng API** (ví dụ mã HTTP thích hợp và mã lỗi ổn định), không phải thông báo `shard-12-not-found` hoặc stack trace. Bên cung cấp chịu trách nhiệm định tuyến lại, giám sát và bảo vệ quyền.

Với thao tác ghi, rủi ro càng lớn: client timeout khi `POST /orders` không chứng minh đơn chưa tạo. URI ổn định không giải quyết được retry. Cần thiết kế idempotency key hoặc cơ chế tra cứu kết quả, timeout, backoff và quy tắc nhất quán. **Tách abstraction của URI** và **cam kết hành vi** là hai phần bổ sung của một API tin cậy.

### 10.3. Cân nhắc cache khi có nhiều đường dẫn tới cùng tài nguyên

Nếu một đơn có cả:

```text
/v1/orders/ORD-5831
/v1/customers/CUS-91/orders/ORD-5831
```

client và proxy có thể xem đây là **hai URI khác nhau** để cache. Nếu chúng là hai cách truy cập cùng một đối tượng, bên cung cấp cần công bố quan hệ giữa các URI và chiến lược cache/invalidation hoặc redirect phù hợp. Có thể chọn một **canonical URI** cho danh tính đơn và dùng collection theo khách hàng để liệt kê các tham chiếu, thay vì tạo nhiều endpoint chi tiết không cần thiết.

ETag, `Cache-Control`, điều kiện `If-Match` và cách cập nhật dữ liệu liên quan phải được đánh giá theo từng tài nguyên. Không nên mặc định một ETag của đơn bảo vệ tự động mọi biểu diễn của khách hàng, kiện và dòng hàng.

## 11. Thay URI là thay hợp đồng: chiến lược chuyển đổi an toàn

Nếu một API đã công bố `/api/order_tbl/{id}`, dù hình dạng không tốt, **client có thể đang dựa vào nó**. Không được tự ý đổi tên endpoint vì nghĩ thiết kế mới sạch hơn. Cần quản lý như một thay đổi có thể phá vỡ tương thích.

### 11.1. Trước khi thay đổi

1. **Lập bản đồ consumer:** ai đang gọi endpoint cũ, tần suất và có những ứng dụng ít được cập nhật không? Tránh chỉ dựa vào log nếu log không ghi đủ mọi bên dùng.
2. **Chốt nghĩa nghiệp vụ:** ID cũ ánh xạ sang ID mới thế nào, trường dữ liệu nào giữ/đổi nghĩa, tài nguyên nào đã chuyển hoặc gộp?
3. **Xác định quyền và giới hạn:** endpoint mới có khác về token, scope, rate limit, timeout, độ tươi dữ liệu không?
4. **Công bố phương án di trú:** song song endpoint cũ và mới, ngày bắt đầu/ngừng hỗ trợ, cách chuyển đổi ID hoặc cách client khám phá link mới.
5. **Kiểm thử tương thích:** chạy thử các consumer quan trọng với endpoint mới; xác minh cả lỗi, retry, cache và thao tác ghi.

### 11.2. Redirect không phải phép màu

Với `GET` đọc tài nguyên, một số mã redirect như `301` hoặc `308` có thể hữu ích khi di chuyển URI, tùy client, cache và cách xác thực. Tuy nhiên:

- Client có thể không tự theo redirect hoặc có quy tắc giới hạn số lần redirect.
- Redirect tới **origin khác** cần đặc biệt cẩn thận với `Authorization` và cookie; không tự gửi credential tới một nơi chưa tin cậy.
- `301`/`302` trong thực tế có lịch sử client đổi `POST` thành `GET` trong một số tình huống; `307`/`308` có ngữ nghĩa bảo toàn method khi tự động chuyển hướng, nhưng vẫn cần kiểm tra hành vi và an toàn khi gửi lại body.
- Với request tạo đơn/đổi trạng thái, việc client tự phát lại ở điểm mới có thể tạo tác dụng phụ trùng nếu không có bảo đảm idempotency.
- Chuyển URI không chỉ liên quan redirect; kiểu dữ liệu, ý nghĩa ID, quyền và mã lỗi cũng phải còn phù hợp.

Một chiến lược thường an toàn hơn cho API đang được sử dụng rộng rãi là **duy trì compatibility adapter** tại endpoint cũ trong một giai đoạn, trong khi cung cấp endpoint mới và hướng dẫn chuyển đổi. Sau đó rút đường dẫn cũ theo chính sách đã thông báo và kiểm chứng.

### 11.3. Cần kiểm tra cả những phụ thuộc “ngầm”

Thậm chí khi endpoint mới trả JSON giống hệt, client có thể đang:

- Tự cắt path lấy `order_pk` hoặc tên shard.
- Xây URL theo quy tắc `basePath + tableName + primaryKey`.
- Lưu absolute URL để truy cập lại về sau.
- Bỏ qua link từ server và tự ghép đường dẫn cha–con.
- Chỉ cho phép request tới một hostname cũ trong firewall, proxy hoặc cấu hình CORS.
- Giả định thứ tự ID và phân trang giống cách query database cũ.

Khi phát hiện các giả định đó, nên ghi chúng vào **ma trận ảnh hưởng di trú**, cùng giải pháp thay thế: ID công khai, link relation, endpoint collection, bản đồ ID cũ–mới hoặc hướng dẫn cấu hình host.

## 12. Danh sách rà soát URI trước khi công bố

Có thể đánh giá từng URI qua các câu hỏi sau:

| Câu hỏi kiểm tra | Dấu hiệu cảnh báo | Hành động gợi ý |
| --- | --- | --- |
| Người dùng API có hiểu danh từ trong URI bằng nghiệp vụ không? | `tbl`, `bean`, `stored-proc`, `shard` | Đặt tên theo tài nguyên/năng lực công khai |
| Đổi database có buộc đổi URI không? | Tên bảng, khóa vật lý là path | Tách ID và định tuyến nội bộ |
| Scale/chuyển pod/vùng triển khai có buộc client đổi host/path không? | Host gắn pod, cluster, shard | Công bố endpoint ổn định; định tuyến phía server |
| Đổi trạng thái hoặc quan hệ có khiến cùng tài nguyên đổi URI không? | `/orders/pending/{id}` được dùng làm ID | Cân nhắc canonical URI và collection filter |
| ID có phạm vi duy nhất, ổn định và không bị diễn giải ngoài hợp đồng không? | Client lấy ID làm timestamp, shard hoặc thứ tự | Công bố ID opaque và field ngữ nghĩa riêng |
| Nested path có mô tả quan hệ nghiệp vụ lâu dài không? | Cấp cha chỉ là bảng join hoặc topology | Tách tài nguyên độc lập và endpoint quan hệ |
| Client cần tự đoán link từ tên route không? | Ghép URL theo convention không công bố | Công bố link hoặc quy tắc route ổn định |
| Có kiểm tra quyền từng tài nguyên và quan hệ cha–con không? | Chỉ kiểm tra token hoặc ID con | Kiểm tra object-level authorization |
| Có thể mở rộng API mà không buộc client học kiến trúc mới không? | Thêm microservice = thêm route vật lý | Giữ contract boundary, quản lý version |
| Có cách đo và chuyển đổi consumer cũ không? | Đổi đường dẫn âm thầm | Versioning, thông báo, thử nghiệm và thời hạn hỗ trợ |

**Quy tắc thực hành:** không hỏi “URI có ngắn không?” trước, mà hỏi “URI này có đại diện cho một **khái niệm công khai bền vững** và để lại quyền thay đổi nội bộ cho bên cung cấp hay không?”.

## 13. Bài tập: phát hiện rò rỉ và thiết kế lại

### Tình huống A: API thanh toán

Một công ty công bố:

```text
POST /api/payment-service/PaymentV2Bean/insertTransaction
GET  /api/payment-db/transaction_row/{rowId}
```

Hãy xác định:

1. Những từ nào tiết lộ class, service hoặc cấu trúc bảng?
2. Bên gọi thực sự cần năng lực **tạo yêu cầu thanh toán** và **tra cứu trạng thái thanh toán** hay cần biết `PaymentV2Bean`?
3. Có thể thiết kế `POST /v1/payments` và `GET /v1/payments/{paymentId}` không? Khi nào nên dùng thêm một **payment attempt** hoặc **payment operation** có ID riêng?
4. Phải công bố điều gì về retry/idempotency, quyền và trạng thái bất đồng bộ khi thay URI?

Gợi ý: thay tên `insertTransaction` bằng nghiệp vụ **tạo/thực hiện thanh toán**, nhưng không coi `201` hoặc `202` là “tiền đã được thu” nếu hợp đồng chỉ xác nhận đã tiếp nhận xử lý.

### Tình huống B: API học trực tuyến

API hiện tại:

```text
GET /api/courses-db/course_tbl/71/lesson_tbl/9
GET /api/courses-db/course_tbl/71/lesson_tbl/9/content_file_3
```

Hãy phân biệt:

- `lessonId = 9` có chỉ duy nhất trong khóa `71` hay đã duy nhất toàn hệ thống?
- Một bài học có thể được đưa sang khóa khác không?
- `content_file_3` là bản nội dung chính thức được version hóa hay chỉ là file vật lý trong storage?

Nếu bài chỉ có nghĩa trong khóa, `/v1/courses/{courseId}/lessons/{lessonId}` có thể là URI phù hợp. Nếu bài có danh tính độc lập và được dùng lại ở nhiều khóa, cân nhắc `/v1/lessons/{lessonId}` làm URI chính thức và `/v1/courses/{courseId}/lessons` làm collection theo quan hệ. Nội dung có thể được truy cập qua `/lessons/{lessonId}/content` mà không lộ storage.

### Tình huống C: API giao vận đa vùng

API cũ:

```text
GET https://cluster-hcm-3.example.test/shard-8/shipments/SHP-9027
```

Đối tác lưu URL này trong cơ sở dữ liệu. Đội vận hành dự kiến re-shard và chuyển container.

Hãy đề xuất:

1. URI/hostname công khai độc lập với cluster, pod, shard.
2. Cách đối tác phân biệt **vùng dữ liệu có ý nghĩa pháp lý** với **vùng triển khai kỹ thuật** nếu cần.
3. Phương án cho URL cũ đã được lưu: compatibility routing, link mới, kế hoạch thông báo và rút hỗ trợ.
4. Kiểm thử về quyền, lỗi, độ trễ, redirect và khả năng truy cập sau khi chuyển vùng.

Không có giải pháp một dòng duy nhất: phương án cần phù hợp mức độ ổn định cam kết, số consumer, dữ liệu nhạy cảm và hạ tầng hiện có. Điều quan trọng là **đừng để lịch phát hành hoặc thay đổi topology của nhà cung cấp trở thành thay đổi bắt buộc của hợp đồng nếu nghiệp vụ không đổi**.

## 14. Tổng kết

Một URI có thể khiến client phụ thuộc cấu trúc nội bộ khi nó phơi bày tên bảng, khóa vật lý không ổn định, tên controller, phương thức triển khai, cluster, shard, file lưu trữ hoặc những quan hệ chỉ tồn tại vì thiết kế dữ liệu hiện tại. Dấu hiệu đáng tin cậy không nằm ở việc URI dài hay có động từ, mà ở **phụ thuộc thay đổi**: thay đổi backend nhưng giữ nguyên nghiệp vụ có buộc client sửa cách gọi không?

Thiết kế bền vững hướng đến **tài nguyên và năng lực nghiệp vụ có danh tính, ngữ nghĩa và vòng đời rõ ràng**; dùng nested URI khi có quan hệ thật, dùng ID công khai ổn định khi cần tham chiếu, và dùng link/collection khi client cần khám phá hoặc liệt kê quan hệ. Những lựa chọn đó phải đồng hành với hợp đồng HTTP, phân quyền, xử lý lỗi, hiệu năng, retry và chính sách tương thích.

**Mục tiêu không phải che mọi chi tiết kỹ thuật bằng mọi giá**, mà là giữ ranh giới hợp đồng để bên cung cấp có thể cải tiến triển khai mà bên tiêu thụ vẫn tích hợp đúng và an toàn.
