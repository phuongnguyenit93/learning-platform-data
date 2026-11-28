# RPC và gRPC ở mức khái niệm về thao tác và hợp đồng

## 1. Bối cảnh: API có thể được tổ chức quanh thao tác

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**: bên cung cấp công bố những khả năng mà bên gọi có thể sử dụng, cùng quy tắc về dữ liệu, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

Một cách thiết kế API quen thuộc là tổ chức quanh **tài nguyên**: chẳng hạn truy xuất đơn hàng bằng `GET /orders/123` hoặc tạo đơn hàng bằng `POST /orders`. Một cách khác là tổ chức quanh **thao tác (operation)**: chẳng hạn `GetOrder`, `ReserveStock`, `CalculateShippingFee` hoặc `ApproveInvoice`. Cách thứ hai dẫn tới tư duy **Remote Procedure Call (RPC)**.

Với RPC, bên gọi sử dụng một thao tác do hệ thống khác cung cấp, gần giống như gọi một hàm:

~~~text
Kết quả = DịchVụ.ThaoTác(ThamSố)

Ví dụ:
stock = InventoryService.GetStock({ sku: "BOOK-42" })
reservation = InventoryService.ReserveStock({
  sku: "BOOK-42",
  quantity: 2,
  requestId: "checkout-9281"
})
~~~

Đây là **cách diễn đạt khái niệm**, không phải cú pháp RPC bắt buộc. Lệnh thực tế đi qua mạng, được tuần tự hóa, có thể gặp timeout, lỗi xác thực hoặc tình trạng dịch vụ không khả dụng. Lời gọi từ xa **không có cùng đặc tính** với gọi hàm trong cùng tiến trình.

**gRPC** là một framework RPC cụ thể: nó chuẩn hóa cách mô tả dịch vụ, lời gọi, dữ liệu, kết nối và kết quả. Trong trường hợp thông dụng, gRPC dùng **Protocol Buffers (Protobuf)** để định nghĩa hợp đồng và mã hóa message, chạy trên **HTTP/2**, đồng thời hỗ trợ sinh mã client/server từ một định nghĩa chung.

Hai khái niệm cần tách rõ:

| Khái niệm | Bản chất | Câu hỏi chính |
| --- | --- | --- |
| **RPC** | Phong cách tương tác, gọi một thao tác của dịch vụ từ xa | “Hệ thống kia cung cấp thao tác gì, nhận gì và trả gì?” |
| **gRPC** | Framework và giao thức thực hiện RPC với hợp đồng dịch vụ rõ ràng | “Mô tả, gọi, truyền, xử lý và tiến hóa các thao tác ấy bằng cách nào?” |

Không phải mọi RPC đều dùng gRPC. Chẳng hạn, **JSON-RPC** là một phương thức thực hiện RPC khác. Ngược lại, gRPC không đồng nghĩa với mọi API chạy trên HTTP/2: gRPC còn có cơ chế message, metadata, trạng thái và quy tắc giao tiếp riêng.

## 2. Mô hình tư duy của RPC: service, method, request, response

Một hợp đồng RPC thường định nghĩa các thành phần:

1. **Service**: tập hợp khả năng liên quan đến một miền nghiệp vụ, chẳng hạn `InventoryService`.
2. **Method/operation**: thao tác được công bố, chẳng hạn `GetStock` hoặc `ReserveStock`.
3. **Request message**: dữ liệu đầu vào, kiểu trường, ý nghĩa và quy tắc hợp lệ.
4. **Response message**: kết quả trả về và các bảo đảm của thao tác.
5. **Error contract**: lỗi có thể xảy ra, mã lỗi và cách client phản ứng.
6. **Interaction pattern**: một request–một response hay luồng message nhiều lần.
7. **Operational contract**: xác thực, quyền, deadline, retry, idempotency, giới hạn lưu lượng và tương thích phiên bản.

Ví dụ nghiệp vụ: hệ thống đặt hàng gọi WMS để **giữ hai cuốn sách**. Hợp đồng phải làm rõ:

> `ReserveStock(sku, quantity, requestId)` yêu cầu hệ thống kho dành ra số lượng hàng. Nếu thành công, kết quả trả về có mã giữ hàng; nếu không đủ hàng, client nhận một lỗi nghiệp vụ được quy định. Nếu client không nhận được phản hồi, việc thử lại phải tránh tạo hai lượt giữ hàng.

Câu mô tả này quan trọng hơn việc chỉ thấy tên method `ReserveStock`. Chữ ký của thao tác cho biết **hình dạng** lời gọi; hợp đồng đầy đủ còn cho biết **ý nghĩa và hậu quả** của lời gọi.

### RPC không biến mạng thành lời gọi hàm nội bộ

Một hàm trong cùng tiến trình thường có đầu vào và kết quả ngay trong bộ nhớ. RPC cần bổ sung các tình huống:

- **Trễ mạng**: request và response tốn thời gian truyền, có thể bị chậm hoặc mất kết nối.
- **Lỗi từng phần**: client hoạt động bình thường trong khi server hoặc gateway lỗi.
- **Kết quả không chắc chắn**: server có thể đã thực thi thao tác nhưng response bị mất, khiến client không biết thao tác đã thành công hay chưa.
- **Khác biệt phiên bản**: client và server có thể đang triển khai các phiên bản hợp đồng không đồng thời.
- **Ranh giới bảo mật**: request phải xác thực và kiểm tra quyền ở hệ thống nhận.

Vì vậy, thiết kế RPC tốt đòi hỏi cân nhắc ngữ nghĩa nghiệp vụ và độ tin cậy, không chỉ sinh mã gọi method.

## 3. gRPC mô tả hợp đồng bằng file `.proto`

Một đặc trưng nổi bật của gRPC là **interface definition language (IDL)**. Với Protobuf, nhóm cung cấp định nghĩa một file `.proto` mô tả service, method và cấu trúc dữ liệu. Công cụ có thể dựa vào file này để tạo các **stub** ở client và **khung triển khai (skeleton/base)** ở server cho nhiều ngôn ngữ lập trình.

### Ví dụ hợp đồng dịch vụ tồn kho

~~~proto
syntax = "proto3";

package warehouse.v1;

service InventoryService {
  // Đọc tồn kho: một request, một response.
  rpc GetStock(GetStockRequest) returns (GetStockResponse);

  // Giữ hàng: thao tác có tác dụng phụ.
  rpc ReserveStock(ReserveStockRequest) returns (ReserveStockResponse);

  // Theo dõi thay đổi: một request, nhiều response.
  rpc WatchStock(WatchStockRequest) returns (stream StockUpdate);
}

message GetStockRequest {
  string sku = 1;
}

message GetStockResponse {
  string sku = 1;
  int64 available_quantity = 2;
  string version = 3;
}

message ReserveStockRequest {
  string sku = 1;
  int64 quantity = 2;
  string request_id = 3;
}

message ReserveStockResponse {
  string reservation_id = 1;
  string status = 2;
}

message WatchStockRequest {
  string warehouse_id = 1;
}

message StockUpdate {
  string sku = 1;
  int64 available_quantity = 2;
  string version = 3;
}
~~~

Đây là ví dụ hợp lệ để minh họa cấu trúc `proto3`, chưa bao gồm mọi quy tắc nghiệp vụ, xác thực hoặc mô hình lỗi. Các trường `request_id`, `status` và `version` được đưa vào để thảo luận thiết kế; bản thân Protobuf **không tự bảo đảm** chống trùng request hay đúng thứ tự cập nhật.

Đọc hợp đồng theo hai tầng:

| Tầng | Thành phần trong ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Tầng thao tác** | `service InventoryService` | Nhóm khả năng được công bố |
| | `rpc GetStock(...)` | Tên operation và kiểu request/response |
| | `returns (stream StockUpdate)` | Server gửi một luồng thông điệp thay vì một response duy nhất |
| **Tầng dữ liệu** | `message GetStockRequest` | Kiểu dữ liệu đầu vào |
| | `string sku = 1;` | Trường `sku` có kiểu string, số hiệu trường là **1** |
| | `int64 available_quantity = 2;` | Trường số nguyên 64 bit, số hiệu trường là **2** |
| **Tầng tổ chức** | `package warehouse.v1` | Không gian tên, có thể hỗ trợ tổ chức phiên bản hợp đồng |

Trong Protobuf, các số `= 1`, `= 2` là **field numbers/tag numbers**, có vai trò quan trọng trong mã hóa nhị phân và khả năng tương thích. Chúng **không** phải giá trị mặc định. Không được tùy tiện đổi hoặc tái sử dụng số hiệu trường cho một ý nghĩa khác sau khi hợp đồng đã được phát hành.

### Stub và luồng thực thi

Ở phía client, mã được sinh ra giúp gọi một method như một hàm có kiểu dữ liệu rõ. Ở phía server, nhóm triển khai phải cung cấp logic cho method đó.

~~~mermaid
sequenceDiagram
    participant C as Dịch vụ đặt hàng
    participant CS as gRPC client stub
    participant S as gRPC server
    participant W as Logic kho
    C->>CS: ReserveStock(request)
    CS->>S: Message đã mã hóa qua mạng
    S->>W: Kiểm tra và thực thi giữ hàng
    W-->>S: Kết quả hoặc lỗi
    S-->>CS: Response + trạng thái RPC
    CS-->>C: Kết quả hoặc lỗi lời gọi
~~~

Lập trình viên làm việc với kiểu `ReserveStockRequest` và `ReserveStockResponse` do hợp đồng quy định; phần mã hóa/giải mã và gọi qua transport thường được thư viện gRPC đảm nhiệm. Tuy nhiên, **validation, phân quyền, xử lý nghiệp vụ, timeout và logic phục hồi** vẫn cần được thiết kế và triển khai.

## 4. Bốn mô hình tương tác của gRPC

gRPC hỗ trợ bốn dạng lời gọi, phân biệt theo **số lượng message request và response**. Đây là ưu điểm quan trọng khi quyết định giữa lời gọi ngắn và trao đổi dữ liệu liên tục.

| Kiểu | Request | Response | Phù hợp khi |
| --- | --- | --- | --- |
| **Unary RPC** | Một message | Một message | Tra cứu đơn hàng, tính phí, giữ hàng |
| **Server streaming RPC** | Một message | Một luồng message | Theo dõi thay đổi, tải kết quả lớn thành từng phần |
| **Client streaming RPC** | Một luồng message | Một message | Gửi chuỗi phép đo hoặc các khối dữ liệu rồi nhận kết quả tổng hợp |
| **Bidirectional streaming RPC** | Một luồng message | Một luồng message | Trao đổi liên tục hai chiều, đồng bộ sự kiện hoặc thiết bị |

### 4.1. Unary: một request, một response

~~~proto
rpc GetStock(GetStockRequest) returns (GetStockResponse);
~~~

Client gửi một `GetStockRequest` và nhận một `GetStockResponse` nếu thao tác thành công. Đây là kiểu dễ liên hệ nhất với mô hình **request–response** của API HTTP truyền thống.

~~~text
Client                         Server
  | ---- GetStockRequest ---->   |
  | <--- GetStockResponse ----   |
~~~

Phù hợp với thao tác ngắn và có kết quả xác định. Nếu thao tác có thể mất vài phút, cần xem lại thiết kế deadline hoặc mô hình công việc bất đồng bộ.

### 4.2. Server streaming: một request, nhiều response

~~~proto
rpc WatchStock(WatchStockRequest) returns (stream StockUpdate);
~~~

Client đăng ký theo dõi một kho; server gửi nhiều `StockUpdate` theo thời gian.

~~~text
Client                         Server
  | ---- WatchStockRequest -->   |
  | <------ StockUpdate #1 --    |
  | <------ StockUpdate #2 --    |
  | <------ StockUpdate #3 --    |
  | <------ kết thúc stream -    |
~~~

Hợp đồng phải nói rõ stream kết thúc khi nào, có giới hạn thời gian không, cách xử lý mất kết nối, thứ tự cập nhật và cách **đồng bộ lại nếu bỏ lỡ sự kiện**. Streaming không tự động bảo đảm lịch sử sự kiện còn nguyên sau khi client reconnect.

### 4.3. Client streaming: nhiều request, một response

~~~proto
service TelemetryService {
  rpc UploadMeasurements(stream Measurement) returns (UploadSummary);
}

message Measurement {
  string device_id = 1;
  int64 measured_at_unix_ms = 2;
  double value = 3;
}

message UploadSummary {
  int64 accepted_count = 1;
}
~~~

Client gửi nhiều measurement trong một cuộc gọi, sau đó **kết thúc luồng gửi** để server tổng hợp kết quả. Hợp đồng cần xác định xử lý toàn bộ hay từng phần, giới hạn khối lượng và điều gì xảy ra khi stream bị ngắt giữa chừng.

### 4.4. Bidirectional streaming: hai luồng độc lập

~~~proto
service SyncService {
  rpc SyncChanges(stream SyncRequest) returns (stream SyncResponse);
}

message SyncRequest {
  string event_id = 1;
  bytes payload = 2;
}

message SyncResponse {
  string event_id = 1;
  bool accepted = 2;
}
~~~

Client và server có thể gửi message theo tiến trình riêng của mỗi bên trên cùng một RPC. Không có yêu cầu chung rằng **mỗi message từ client phải lập tức nhận đúng một message từ server**. Nếu nghiệp vụ cần quan hệ 1–1 hoặc thứ tự xác nhận, phải mô tả trong hợp đồng.

**Lưu ý về thứ tự:** gRPC bảo toàn thứ tự message trong từng hướng của một stream, nhưng không tự biến mọi sự kiện ở nhiều kết nối, nhiều producer hoặc nhiều stream thành một thứ tự nghiệp vụ duy nhất. Điều này cần thiết kế bổ sung với **sequence/version**, định danh sự kiện và cơ chế xử lý lặp.

## 5. Hợp đồng RPC cần mô tả cả ý nghĩa của thao tác

Tên method và kiểu message cho biết *gọi như thế nào*; người tích hợp còn cần biết *gọi để làm gì và kết quả có ý nghĩa gì*.

### 5.1. Phân biệt truy vấn và thao tác có tác dụng phụ

| Method | Ý nghĩa hợp đồng | Các câu hỏi bắt buộc |
| --- | --- | --- |
| `GetStock` | Đọc tồn kho của một SKU | Dữ liệu có mới không? Nguồn nào có thẩm quyền? Có cache không? |
| `ReserveStock` | Yêu cầu giữ số lượng hàng nhất định | Có thể giữ trùng không? Khi thiếu hàng trả lỗi gì? Có hết hạn giữ hàng không? |
| `ReleaseReservation` | Giải phóng một lượt giữ hàng | Gọi lặp có an toàn không? Khi mã giữ hàng không tồn tại xử lý thế nào? |
| `WatchStock` | Nhận cập nhật theo luồng | Có phát snapshot ban đầu không? Nếu client ngắt kết nối có thể resume không? |

**Tên method** nên dùng động từ thể hiện hành động và đối tượng, tránh tên quá mơ hồ như `Process`, `Execute` hoặc `HandleData`. Đồng thời không nhất thiết biến mọi bước nghiệp vụ nhỏ thành một RPC: mỗi lời gọi qua mạng đều có chi phí và khả năng thất bại.

### 5.2. Quy tắc dữ liệu không nằm hết trong kiểu Protobuf

Ví dụ, `quantity` là `int64` nhưng type system **không tự chứng minh** giá trị phải lớn hơn 0. Tương tự, `sku` là string nhưng có thể rỗng.

Hợp đồng `ReserveStock` nên ghi rõ:

- `sku`: bắt buộc, phải là mã sản phẩm hợp lệ; yêu cầu chuẩn hóa chữ hoa/thường nếu có.
- `quantity`: số nguyên dương; định nghĩa giới hạn tối đa.
- `request_id`: định danh duy nhất của ý định giữ hàng do client cấp; giải thích thời gian giữ khóa chống trùng.
- `reservation_id`: định danh lượt giữ hàng được tạo khi thành công.
- `status`: tập giá trị hợp lệ, ý nghĩa từng trạng thái và khả năng thay đổi về sau.

Với `proto3`, cần lưu ý giá trị mặc định cho nhiều trường scalar và **khái niệm field presence**. Khi một trường không được truyền, getter ở một số kiểu có thể trả giá trị mặc định như chuỗi rỗng hoặc số 0. Nếu nghiệp vụ cần phân biệt **“không gửi”** với **“gửi giá trị 0”**, phải thiết kế presence rõ ràng (ví dụ dùng `optional` phù hợp) thay vì chỉ kiểm tra giá trị getter.

### 5.3. Tính nguyên tử và trạng thái công việc

Giả sử `ReserveStock` hoàn tất đồng bộ. Nếu server trả success, điều gì đã được bảo đảm?

- Số lượng đã được giữ trong cơ sở dữ liệu có thẩm quyền?
- Lượt giữ hàng có thời điểm hết hạn?
- Một sự kiện “reservation created” đã được phát thành công chưa?
- Nếu dịch vụ thanh toán thất bại sau đó, ai giải phóng lượt giữ hàng?

Đó là các phần của **ngữ nghĩa giao dịch**, cần tài liệu hóa. Nếu `ReserveStock` chỉ tiếp nhận yêu cầu để xử lý trong hàng đợi, tên method và response nên thể hiện rõ trạng thái `accepted/queued`, cách tra cứu kết quả và khả năng thất bại về sau. **Unary RPC** chỉ mô tả số message, không nhất thiết khẳng định toàn bộ quy trình nghiệp vụ đã hoàn tất.

## 6. gRPC xử lý lỗi và metadata như thế nào?

Khi một RPC hoàn tất, gRPC cung cấp **mã trạng thái RPC** riêng, chẳng hạn `OK`, `INVALID_ARGUMENT` hoặc `UNAVAILABLE`. Đây là một điểm khác quan trọng so với việc đọc HTTP status trong API REST/JSON.

### 6.1. Các mã trạng thái gRPC thường gặp

| Mã gRPC | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **OK** | RPC hoàn tất thành công | `GetStock` trả tồn kho |
| **INVALID_ARGUMENT** | Đầu vào không hợp lệ, không phụ thuộc trạng thái hiện tại | `quantity = -3` |
| **UNAUTHENTICATED** | Thiếu hoặc sai thông tin xác thực | Token không hợp lệ |
| **PERMISSION_DENIED** | Bên gọi không có quyền cho thao tác | Consumer không được xem kho này |
| **NOT_FOUND** | Không thấy đối tượng được yêu cầu | Không tìm thấy SKU/mã giữ hàng |
| **ALREADY_EXISTS** | Đối tượng tạo mới đã tồn tại | Tạo mã định danh đã có |
| **FAILED_PRECONDITION** | Trạng thái hiện tại chưa đáp ứng điều kiện thực hiện | Đơn đã đóng không thể sửa tiếp |
| **ABORTED** | Thao tác bị hủy do xung đột, thường liên quan đồng thời/giao dịch | Xung đột cập nhật cần thử lại toàn bộ giao dịch |
| **RESOURCE_EXHAUSTED** | Vượt quota hoặc hết tài nguyên | Đã vượt hạn mức request |
| **DEADLINE_EXCEEDED** | Deadline của lời gọi bị vượt | Chờ upstream quá lâu |
| **UNAVAILABLE** | Dịch vụ hiện không sẵn sàng, thường là tình trạng tạm thời | Mất kết nối đến instance |
| **INTERNAL** | Lỗi nội bộ hoặc bất biến hệ thống bị vi phạm | Lỗi server không mong đợi |
| **UNIMPLEMENTED** | Method/operation không được hỗ trợ | Gọi RPC chưa được triển khai |
| **CANCELLED** | Lời gọi bị hủy | Client hủy request đang xử lý |

Đây không phải toàn bộ danh sách mã gRPC. Việc chọn mã cần bám đúng tình huống, và **mã lỗi kỹ thuật chưa thay thế mô tả lỗi nghiệp vụ**. Ví dụ thiếu hàng có thể được mô tả bằng `FAILED_PRECONDITION` với thông điệp/chi tiết phù hợp nếu quy ước nghiệp vụ cho phép; các bên phải thống nhất để client xử lý ổn định.

### 6.2. Không suy kết quả gRPC chỉ từ HTTP status

gRPC thông thường chạy trên HTTP/2, nhưng **trạng thái nghiệp vụ của RPC** được truyền theo cơ chế gRPC, thường qua metadata cuối luồng (**trailers**) như `grpc-status` và `grpc-message`.

Ví dụ mô tả khái niệm:

~~~text
HTTP/2 :status = 200
content-type = application/grpc
... phần thân phản hồi gRPC ...
grpc-status = 3
grpc-message = quantity%20must%20be%20positive
~~~

Trong ví dụ trên, `grpc-status = 3` tương ứng **INVALID_ARGUMENT**. HTTP **200** ở đây không có nghĩa method gRPC đã thành công. Một số trường hợp gRPC có thể trả trạng thái ngay trong headers ở phản hồi không có message body (trailers-only); cấu trúc trên chỉ nhằm minh họa sự phân biệt.

**Client phải dùng kết quả do thư viện gRPC cung cấp**, bao gồm status, message và thông tin lỗi, thay vì tự suy đoán “HTTP 200 = RPC OK”.

### 6.3. Metadata, deadline và quyền truy cập

Ngoài request/response message, gRPC có **metadata** là các cặp khóa–giá trị đi kèm lời gọi. Metadata thường phục vụ thông tin vận hành:

- Xác thực, ví dụ `authorization` mang token qua kết nối an toàn.
- Tracing/correlation ID để theo dõi lời gọi qua nhiều dịch vụ.
- Thông tin về deadline hoặc ngữ cảnh request.
- Metadata/trailers trả về cho client khi hoàn tất hoặc xảy ra lỗi.

Không nên nhét payload nghiệp vụ lớn vào metadata. Không đưa token hoặc dữ liệu nhạy cảm vào log, trace hay thông điệp lỗi. Cần xác thực và **phân quyền ở server**, kể cả khi client stub đã được sinh từ hợp đồng.

**Deadline** là thời điểm lời gọi phải hoàn tất hoặc bị coi là hết hạn. Client nên đặt deadline phù hợp với nhu cầu nghiệp vụ; việc hủy hoặc hết hạn từ phía client có thể được truyền tới server, nhưng server có thể đã thực hiện một phần hoặc toàn bộ thao tác trước đó. Vì vậy deadline không thay thế cơ chế idempotency.

## 7. RPC, gRPC và REST khác nhau ở đâu?

RPC và REST là hai cách đặt trọng tâm trong thiết kế giao diện, không phải tiêu chí phân loại “cái nào luôn nhanh hơn”. gRPC là một framework cụ thể cho RPC; API REST thường dùng HTTP với tài nguyên và các method chuẩn, thường trao đổi JSON.

| Tiêu chí | API theo hướng RPC/gRPC | API theo hướng tài nguyên/HTTP |
| --- | --- | --- |
| **Trọng tâm hợp đồng** | Service và method biểu diễn thao tác: `ReserveStock` | Tài nguyên, URI và HTTP method: `POST /reservations` |
| **Định nghĩa schema** | Thường dùng `.proto`, message có kiểu, hỗ trợ sinh mã | Thường dùng OpenAPI/JSON Schema và mã HTTP |
| **Cách gọi** | Stub gọi method từ xa; trạng thái theo gRPC | Client HTTP gửi method, URL, headers, body; trạng thái HTTP |
| **Dữ liệu** | Protobuf nhị phân là lựa chọn mặc định phổ biến | JSON thường được dùng; HTTP không giới hạn JSON |
| **Streaming** | Hỗ trợ sẵn các kiểu client/server/bidirectional stream | HTTP có thể streaming bằng nhiều cơ chế, tùy công nghệ |
| **Trình duyệt và đối tác bên ngoài** | Native gRPC trên trình duyệt gặp hạn chế; thường cần **gRPC-Web** và proxy/gateway hoặc lớp chuyển đổi | HTTP/JSON thường dễ gọi và kiểm tra bằng công cụ phổ biến |
| **Khả năng tương thích** | Phụ thuộc quy tắc tiến hóa `.proto`, method và message | Phụ thuộc URI, method, schema, mã HTTP và versioning |
| **Phù hợp thường gặp** | Nội bộ giữa dịch vụ, hợp đồng có kiểu, streaming, lưu lượng cao | Public API, tích hợp đa nền tảng, tài nguyên và cache HTTP |

### Cùng một nghiệp vụ, hai biểu diễn hợp đồng

**Hướng RPC:**

~~~text
InventoryService.ReserveStock({
  sku: "BOOK-42",
  quantity: 2,
  requestId: "checkout-9281"
})
~~~

**Hướng HTTP tài nguyên:**

~~~http
POST /v1/reservations HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "sku": "BOOK-42",
  "quantity": 2,
  "requestId": "checkout-9281"
}
~~~

Hai cách đều có thể thiết kế tốt. Quyết định nằm ở nhu cầu consumer, quy trình quản trị hợp đồng, hỗ trợ client, streaming, vận hành, bảo mật và chi phí thay đổi. **Không phải API có động từ trong đường dẫn là gRPC**, và cũng không phải dùng HTTP thì đã thành REST đúng nghĩa.

### Sơ đồ tích hợp phối hợp hai kiểu giao diện

~~~mermaid
flowchart LR
    B["Website/mobile"] -->|"HTTP/JSON"| G["Public API Gateway"]
    P["Đối tác bên ngoài"] -->|"HTTP/JSON"| G
    G -->|"gRPC"| I["InventoryService"]
    G -->|"gRPC"| O["OrderService"]
    O -->|"gRPC"| I
~~~

Một tổ chức có thể cung cấp **HTTP/JSON cho consumer bên ngoài** và sử dụng **gRPC giữa dịch vụ nội bộ**. Gateway chuyển đổi request, response và lỗi giữa hai hợp đồng. Khi thực hiện cách này, phải quy định **mapping status**, timeout, bảo mật, schema và mức hỗ trợ streaming; mapping không phải lúc nào cũng 1–1.

## 8. Thiết kế để tương thích khi hợp đồng thay đổi

Một giá trị lớn của hợp đồng `.proto` là các kiểu message có thể phát triển có kiểm soát, nhưng **không phải sửa `.proto` nào cũng an toàn**. Hai nhóm rủi ro thường gặp là **tương thích mã hóa dữ liệu** và **tương thích ý nghĩa thao tác**.

### 8.1. Quy tắc với Protobuf

| Thay đổi | Đánh giá thường gặp | Lý do |
| --- | --- | --- |
| **Thêm một trường mới với số hiệu chưa dùng** | Thường tương thích ở mức wire, nếu client cũ không bắt buộc hiểu trường đó | Client cũ có thể bỏ qua trường chưa biết |
| **Đổi tên trường nhưng giữ số và kiểu tương thích** | Có thể giữ tương thích wire nhị phân nhưng có thể phá vỡ source code/JSON mapping | Tên trường có thể được dùng trong mã sinh và JSON |
| **Đổi số hiệu của trường cũ** | **Không an toàn** | Bên nhận sẽ hiểu tag khác với trước |
| **Tái sử dụng số hiệu trường đã xóa** | **Không an toàn** | Dữ liệu cũ có thể bị đọc theo nghĩa mới |
| **Đổi kiểu trường tùy ý** | Có thể phá vỡ tương thích | Quy tắc wire type và ngữ nghĩa giá trị có thể không khớp |
| **Xóa hoặc đổi tên service/method** | Có thể phá vỡ client đang gọi | Client có thể tìm không thấy operation |
| **Đổi unary sang streaming** | Thay đổi hợp đồng gọi có tính phá vỡ | Phía client phải dùng API gọi khác |
| **Thêm trạng thái/giá trị enum** | Cần kiểm tra client cũ có xử lý giá trị chưa biết | Vấn đề tương thích ngữ nghĩa khi triển khai lệch phiên bản |

Khi loại bỏ một trường, nên **đánh dấu số hiệu và tên đã xóa là `reserved`** để ngăn tái sử dụng vô tình:

~~~proto
message GetStockResponse {
  string sku = 1;
  int64 available_quantity = 2;
  reserved 3;
  reserved "legacy_inventory_label";
  string version = 4;
}
~~~

Trong ví dụ này, số **3** và tên **legacy_inventory_label** được dành riêng cho trường đã loại bỏ; không được gán lại. Đây là cách minh họa, không phải bản cập nhật tương thích trực tiếp với message ở ví dụ đầu: nếu trường `version` đã công bố ở tag **3**, không được chuyển nó sang tag **4** trong cùng hợp đồng đã triển khai.

### 8.2. Không phá vỡ ý nghĩa dù vẫn mã hóa được

Giả sử server đổi `ReserveStock` từ **giữ hàng ngay** sang **chỉ đưa vào queue**, trong khi request/response vẫn giữ cấu trúc cũ. Client cũ có thể diễn giải response thành công là “đã giữ hàng” và xác nhận đơn quá sớm. Đây là **breaking change về ngữ nghĩa**, dù Protobuf vẫn giải mã được.

Khi tiến hóa API, cần:

1. Chốt ý nghĩa method và trạng thái trả về.
2. Kiểm tra khả năng chạy song song **client cũ–server mới** và **client mới–server cũ**.
3. Bổ sung trường theo quy tắc tương thích, không tái sử dụng field number.
4. Nếu thay đổi lớn về hành vi, cân nhắc **method/service/package mới** (ví dụ `warehouse.v2`) và kế hoạch chuyển đổi.
5. Công bố thời điểm ngừng hỗ trợ, cách giám sát người sử dụng và phương án rollback.

**Phiên bản trong tên package** là một lựa chọn tổ chức hợp đồng, không tự động giải quyết tính tương thích. Bản chất vẫn nằm ở khả năng hai bên giao tiếp đúng khi triển khai khác thời điểm.

## 9. Độ tin cậy: timeout, retry và tác dụng phụ

RPC tạo cảm giác như lời gọi hàm, nhưng với thao tác từ xa, tình huống **response bị mất sau khi server đã thực thi** phải được dự liệu từ đầu.

### Ví dụ: giữ hàng bị timeout

~~~text
1. OrderService gọi ReserveStock(requestId = "checkout-9281").
2. InventoryService đã ghi lượt giữ hàng vào dữ liệu chính.
3. Kết nối bị ngắt trước khi response đến OrderService.
4. OrderService nhận DEADLINE_EXCEEDED/UNAVAILABLE.
5. OrderService không biết đã có lượt giữ hàng hay chưa.
~~~

Nếu OrderService gọi lại và server coi đó là một yêu cầu mới, hệ thống có thể **giữ hàng hai lần**.

Giải pháp ở mức hợp đồng có thể gồm:

- **Idempotency/request ID**: cùng một ý định nghiệp vụ có định danh ổn định; server tra cứu hoặc trả lại kết quả cũ thay vì thực hiện lặp.
- **Truy vấn kết quả**: có method `GetReservationByRequestId` hoặc cách đối chiếu tương đương.
- **Deadline nhất quán**: client đặt deadline, server kiểm tra và truyền ngân sách thời gian tới downstream khi phù hợp.
- **Retry có điều kiện**: chỉ thử lại những lỗi và operation phù hợp, giới hạn số lần, dùng backoff và jitter.
- **Phân biệt lỗi kết thúc chắc chắn với trạng thái không rõ kết quả**: validation fail thường không cần retry; kết nối rơi giữa chừng có thể cần tra cứu trạng thái trước.

**gRPC không tự động biến method tùy ý thành idempotent.** Khả năng retry do cấu hình thư viện và service policy điều khiển; ngay cả khi transport hỗ trợ retry, server vẫn cần thiết kế tính đúng đắn nghiệp vụ.

### Streaming cũng cần chính sách phục hồi

Với `WatchStock`, client có thể bị ngắt sau khi nhận update số 104 nhưng trước update số 105. Nếu muốn phục hồi không bỏ sót, hợp đồng cần đưa ra một cơ chế như **resume token/cursor**, **sequence/version**, snapshot và replay từ nguồn sự kiện bền vững. Streaming tự thân không phải hàng đợi lưu trữ bền vững và không bảo đảm exactly-once ở mức nghiệp vụ.

Hợp đồng cũng cần giới hạn tốc độ gửi, kích thước message, số stream hoạt động, quy tắc **backpressure/flow control**, hành vi hủy stream và timeout/keepalive. Đây là các yêu cầu liên quan trực tiếp tới hiệu năng và vận hành.

## 10. Bảo mật, hiệu năng và khả năng quan sát

### 10.1. Bảo mật

- **Mã hóa đường truyền** bằng TLS trong môi trường cần bảo vệ dữ liệu; nội bộ có thể cân nhắc **mTLS** để xác thực hai đầu.
- **Xác thực** bằng token/chứng chỉ theo kiến trúc, với metadata thích hợp.
- **Phân quyền theo service/method và dữ liệu**: quyền gọi `GetStock` không mặc nhiên cho phép `ReserveStock`.
- **Validation tại server**: Protobuf có kiểu dữ liệu không thay thế kiểm tra số lượng, tenant, quyền và quy tắc nghiệp vụ.
- **Giới hạn tài nguyên**: maximum message size, concurrency, timeout và quota giúp chống tiêu thụ quá mức.
- **Bảo vệ bí mật**: không log token, dữ liệu nhạy cảm hoặc chi tiết nội bộ qua lỗi gRPC.

### 10.2. Hiệu năng

Protobuf và HTTP/2 có thể đem lại lợi ích về kích thước dữ liệu, multiplexing và độ trễ trong một số workload; tuy nhiên **gRPC không mặc nhiên nhanh hơn mọi API HTTP/JSON trong mọi hoàn cảnh**. Hiệu năng thực tế còn tùy mức tải, kích thước message, số lần gọi phụ trợ, môi trường mạng, thư viện và chi phí xử lý nghiệp vụ.

Khi xác định yêu cầu, nên đo:

- **p50/p95/p99 latency** theo method và consumer.
- **RPS/QPS**, concurrency và thời lượng stream hoạt động.
- **Tỷ lệ lỗi theo gRPC status code**, deadline exceeded và cancel.
- **Message size**, băng thông, serialization và CPU.
- **Queue length/backpressure**, độ trễ nhận message và tốc độ xử lý stream.

Không nên tách một thao tác nghiệp vụ thành quá nhiều RPC nhỏ nếu việc truyền qua mạng khiến tổng độ trễ và số điểm có thể lỗi tăng cao.

### 10.3. Quan sát vận hành

Sử dụng tracing phân tán qua nhiều RPC, correlation ID và metrics theo service/method. Một thao tác qua nhiều service cần có dữ liệu đủ để phát hiện phần chậm, lỗi kết nối, truy cập bị từ chối và retry. Đồng thời tránh ghi payload nhạy cảm trong logs.

## 11. Khi nào nên cân nhắc gRPC?

Không nên lựa chọn gRPC chỉ vì sử dụng công nghệ mới; cần đặt trong phạm vi nhu cầu tích hợp đã thu thập.

### Trường hợp phù hợp

- Nhiều dịch vụ nội bộ gọi nhau thường xuyên, cần **hợp đồng có kiểu dữ liệu rõ** và sinh client/server từ một nguồn chung.
- Hệ thống cần **streaming hai chiều** hoặc streaming liên tục được thư viện hỗ trợ trực tiếp.
- Các đội phát triển đa ngôn ngữ muốn thống nhất **service contract** và quy tắc tương thích.
- Khối lượng trao đổi lớn, cần đo xem Protobuf/HTTP/2 có lợi về hiệu năng trong workload thực tế không.
- Có năng lực vận hành phù hợp với HTTP/2, load balancer, proxy, observability và chính sách deadline.

### Trường hợp cần cân nhắc thêm

- API công khai cho rất nhiều đối tác chưa sử dụng gRPC hoặc công cụ chỉ hỗ trợ HTTP/JSON.
- Client là **trình duyệt**: không thể giả định browser dùng native gRPC HTTP/2 như backend; có thể cần **gRPC-Web**, proxy hoặc gateway REST.
- Cần tích hợp đơn giản bằng công cụ phổ biến như curl, browser, webhook hoặc mô hình cache HTTP.
- Hạ tầng proxy/firewall, gateway hoặc việc debug chưa hỗ trợ tốt gRPC và streaming.
- Nghiệp vụ chủ yếu là thao tác tài nguyên đơn giản, không cần hợp đồng streaming hoặc code generation.

Thực tế, **gRPC và HTTP/JSON có thể cùng tồn tại**: mỗi giao diện phục vụ một nhóm consumer, còn hệ thống duy trì ánh xạ hành vi và lỗi nhất quán.

### Ma trận quyết định minh họa

| Nhu cầu | Hướng cân nhắc | Điều cần kiểm chứng |
| --- | --- | --- |
| Gọi nội bộ giữa OrderService và InventoryService | gRPC unary | Deadline, request ID chống trùng, lỗi nghiệp vụ, latency |
| Đồng bộ thay đổi kho liên tục | gRPC server stream hoặc event broker | Khôi phục sau ngắt kết nối, bảo đảm giao nhận, thứ tự |
| Public API cho nhiều đối tác không đồng nhất công nghệ | HTTP/JSON thường thuận tiện | SDK, rate limit, authentication, phiên bản |
| Web UI cần nhận cập nhật liên tục | gRPC-Web, SSE, WebSocket hoặc gateway phù hợp | Hỗ trợ browser, proxy, kết nối dài, bảo mật |
| Nhập hàng triệu bản ghi theo lô | Client stream hoặc batch API + job | Retry, partial failure, idempotency, giám sát tiến độ |

Các hàng trên là gợi ý kiến trúc, không phải lựa chọn cứng. Cần chốt tiêu chí bằng dữ liệu tải, yêu cầu consumer và mức độ phức tạp vận hành chấp nhận được.

## 12. Một mẫu hợp đồng RPC đủ dùng khi review

Khi mô tả một method, ngoài dòng `rpc ...` nên có văn bản ngắn theo mẫu:

| Mục | Ví dụ với `ReserveStock` |
| --- | --- |
| **Mục đích** | Giữ số lượng `quantity` của SKU trong một khoảng thời gian |
| **Consumer** | OrderService |
| **Đầu vào** | `sku` hợp lệ, `quantity > 0`, `request_id` ổn định cho cùng ý định |
| **Thành công** | Trả `reservation_id` khi lượt giữ hàng đã được ghi nhận theo ngữ nghĩa đã công bố |
| **Lỗi dự kiến** | `INVALID_ARGUMENT`, `NOT_FOUND`, `FAILED_PRECONDITION`, `UNAVAILABLE` |
| **Tác dụng phụ** | Thay đổi số lượng hàng khả dụng/ghi nhận lượt giữ hàng |
| **Idempotency** | Cùng `request_id` không tạo lượt giữ hàng trùng theo chính sách lưu khóa đã nêu |
| **Deadline** | Client truyền deadline; phương án khi quá hạn cần được mô tả |
| **Quyền** | Chỉ consumer được cấp quyền giữ hàng trên kho liên quan |
| **SLO/quan sát** | p95/p99 latency, tỉ lệ lỗi theo method, correlation ID |
| **Tiến hóa** | Giữ các field numbers và ngữ nghĩa đã công bố; có quy trình đổi version |

**Hợp đồng RPC tốt là hợp đồng mà client có thể triển khai mà không phải đoán hành vi server.** File Protobuf giúp xác định kiểu và phương thức, còn tài liệu nghiệp vụ/vận hành bổ sung ranh giới giao dịch, tính đúng đắn, lỗi và chính sách tích hợp.

## 13. Bài tập tự kiểm tra

**Câu 1.** Một dịch vụ cần trả một phép tính phí vận chuyển ngay sau request. Dạng gRPC nào đơn giản và phù hợp nhất?

**Câu 2.** Muốn một client nhận cập nhật tồn kho liên tục sau khi đăng ký một kho, nên xem xét kiểu streaming nào? Cần quan tâm gì nếu mạng ngắt?

**Câu 3.** Vì sao nhìn thấy `HTTP/2 :status = 200` chưa đủ để kết luận một lời gọi gRPC thành công?

**Câu 4.** Một nhóm xóa trường Protobuf có số hiệu 7 rồi gán số hiệu 7 cho trường mới, dù kiểu dữ liệu vẫn là `string`. Rủi ro là gì?

**Câu 5.** `ReserveStock` bị timeout, nhưng server có thể đã giữ hàng. Client có nên gửi lại vô điều kiện? Hợp đồng nên bổ sung thông tin nào?

**Câu 6.** Có nên dùng gRPC native trực tiếp từ trình duyệt chỉ vì backend đã dùng gRPC? Những yếu tố nào cần kiểm tra?

### Đáp án gợi ý

1. **Unary RPC**: một request và một response chứa kết quả tính phí.
2. **Server streaming**; cần xác định cách reconnect, resume/replay, phát hiện bản tin bị bỏ lỡ và thứ tự cập nhật.
3. Vì **trạng thái RPC gRPC** được biểu diễn riêng, thường qua `grpc-status` trong trailers; HTTP 200 có thể đi kèm lỗi gRPC.
4. Client cũ có thể hiểu dữ liệu của trường mới theo nghĩa trường cũ, gây lỗi không hiển thị ngay; phải **reserved** số hiệu và tên trường bị xóa khi thích hợp.
5. Không nên retry mù quáng; cần **request ID/idempotency**, cách tra cứu kết quả đã thực hiện và chính sách retry an toàn.
6. Phải kiểm tra khả năng hỗ trợ **gRPC-Web/gateway**, proxy, streaming, authentication, công cụ debug và nhu cầu consumer.

## 14. Checklist thiết kế giao diện RPC/gRPC

- [ ] Service được chia theo miền nghiệp vụ, tên method mô tả rõ thao tác và tác dụng phụ.
- [ ] Mỗi method có request/response message, validation, điều kiện thành công và lỗi dự kiến.
- [ ] Đã chọn đúng **unary**, **server streaming**, **client streaming** hoặc **bidirectional streaming**.
- [ ] Hợp đồng giải thích rõ thứ tự, khôi phục, tính toàn vẹn dữ liệu và hành vi khi stream bị hủy.
- [ ] Deadline, retry và idempotency được quy định cho thao tác có thể thay đổi trạng thái.
- [ ] Quyền gọi từng method, metadata xác thực và giới hạn tài nguyên được xác định.
- [ ] Các thay đổi `.proto` được xét theo **wire compatibility** và **semantic compatibility**.
- [ ] Có metrics/tracing theo service/method và chiến lược vận hành kết nối HTTP/2/gateway.
- [ ] Consumer thực tế có thể dùng gRPC/gRPC-Web hoặc có giao diện HTTP/JSON phù hợp.
- [ ] Tài liệu và kiểm thử xác minh cùng một hợp đồng trước khi tích hợp giữa các phiên bản.

---

**Ghi nhớ:** **RPC** tổ chức giao tiếp quanh các **thao tác từ xa**. **gRPC** cung cấp cách định nghĩa và thực thi các thao tác đó bằng hợp đồng service/method/message, thường dựa trên **Protobuf và HTTP/2**, với nhiều kiểu streaming. Thiết kế đúng không chỉ là khai báo kiểu dữ liệu, mà còn là làm rõ **hành vi, lỗi, timeout, idempotency, bảo mật và tương thích** để hai hệ thống phối hợp đáng tin cậy.
