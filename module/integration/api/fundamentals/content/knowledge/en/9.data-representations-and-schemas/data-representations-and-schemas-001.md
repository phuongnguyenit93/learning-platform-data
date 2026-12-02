# Phân biệt tài nguyên, mô hình miền và biểu diễn trao đổi qua API

Khi tích hợp hai hệ thống, một đối tượng quen thuộc như **đơn hàng** có thể xuất hiện dưới ba hình thức khác nhau: tài nguyên mà bên ngoài truy cập được, đối tượng nghiệp vụ mà hệ thống xử lý, và thông điệp JSON mà hai bên truyền cho nhau. Ba hình thức có liên quan nhưng **không đồng nhất**. Nhầm chúng với nhau khiến API phụ thuộc vào cấu trúc code hoặc cơ sở dữ liệu, vô tình lộ thông tin nội bộ và khó thay đổi mà không làm hỏng hệ thống tích hợp.

Bài học này thuộc chương **Biểu diễn dữ liệu và hợp đồng schema**, trong nền tảng thiết kế API như một hợp đồng giao tiếp giữa các hệ thống. Mục tiêu là hiểu:

- **Tài nguyên (resource):** thứ mà API cho phép client nhận diện và tương tác.
- **Mô hình miền (domain model):** khái niệm, trạng thái và quy tắc nghiệp vụ mà hệ thống sở hữu.
- **Biểu diễn trao đổi (representation):** dạng dữ liệu cụ thể được gửi hoặc nhận qua API, thường được mô tả bằng schema.
- Cách ánh xạ giữa ba lớp để giữ API nhất quán, bảo mật và có thể phát triển độc lập với hệ thống nội bộ.

## 1. Ba câu hỏi cho cùng một đơn hàng

Giả sử ứng dụng bán hàng cung cấp chức năng xem đơn:

| Góc nhìn | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tài nguyên API | Client đang truy cập **thứ gì**, bằng định danh và thao tác nào? | `GET /v1/orders/ord_2048` |
| Mô hình miền | Hệ thống phải hiểu và thực thi **quy tắc nghiệp vụ** nào? | Một `Order` có các dòng hàng, tổng tiền và quy tắc hủy đơn |
| Biểu diễn trao đổi | Client nhìn thấy hoặc gửi **những trường dữ liệu nào** dưới định dạng gì? | JSON gồm `id`, `status`, `total`, `items` |

Có thể hình dung quan hệ theo luồng:

```mermaid
flowchart LR
    A["Client gọi tài nguyên<br/>GET /v1/orders/{id}"] --> B["API định tuyến và phân quyền"]
    B --> C["Ứng dụng / mô hình miền<br/>đọc trạng thái, áp dụng quy tắc"]
    C --> D["Ánh xạ sang biểu diễn<br/>OrderResponse"]
    D --> E["HTTP response<br/>JSON + status + headers"]
```

**Điểm then chốt:** tài nguyên là hợp đồng tương tác công khai; mô hình miền là cách hệ thống nắm giữ ý nghĩa nghiệp vụ; biểu diễn là một cách truyền tải trạng thái hoặc kết quả của tài nguyên. Một tài nguyên có thể có nhiều biểu diễn, một biểu diễn có thể tổng hợp dữ liệu từ nhiều mô hình miền, và không phải đối tượng miền nào cũng cần trở thành tài nguyên công khai.

## 2. Tài nguyên API: danh tính và hành vi được công bố

Trong thiết kế API theo hướng tài nguyên, *tài nguyên* là một khái niệm mà client có thể nhận diện, truy vấn hoặc tác động thông qua giao diện đã công bố. Với HTTP, tài nguyên thường được định danh bởi URI, còn phương thức HTTP diễn đạt loại tương tác.

Ví dụ:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

Ở đây, `/v1/orders/ord_2048` định danh tài nguyên “đơn hàng ord_2048” trong hợp đồng của API. Nó **không cho biết** đơn được lưu tại bảng nào, đang được xử lý bởi class nào, hoặc phía sau có bao nhiêu microservice.

Một API bán hàng có thể công bố:

| Tài nguyên hoặc tập tài nguyên | URI minh họa | Ý nghĩa với client |
|---|---|---|
| Tập đơn hàng | `/v1/orders` | Tạo hoặc liệt kê đơn theo quyền truy cập |
| Một đơn hàng | `/v1/orders/ord_2048` | Xem trạng thái và thông tin của đơn |
| Lịch sử trạng thái của đơn | `/v1/orders/ord_2048/events` | Xem các mốc thay đổi được phép công bố |
| Yêu cầu hủy đơn | `/v1/orders/ord_2048/cancellations` | Gửi và theo dõi yêu cầu hủy nếu nghiệp vụ hỗ trợ |

Không có quy tắc rằng “mỗi bảng dữ liệu phải có một endpoint” hay “mỗi class phải là một tài nguyên”. Lịch sử trạng thái có thể được tổng hợp từ nhiều nguồn; yêu cầu hủy có thể là một tài nguyên riêng dù không tồn tại một bảng tên `cancellations`.

Một số đặc điểm quan trọng của tài nguyên:

1. **Danh tính ổn định theo hợp đồng:** `ord_2048` nên là định danh bên ngoài ổn định; tránh buộc client phụ thuộc vào khóa hoặc cấu trúc lưu trữ nội bộ có thể đổi.
2. **Có ngữ nghĩa tương tác:** `GET` dùng để đọc, `POST` thường tạo hoặc gửi yêu cầu xử lý, `PUT` thay thế trạng thái được phép cập nhật, `PATCH` thay đổi một phần theo quy tắc đã định, `DELETE` yêu cầu xóa nếu tài nguyên hỗ trợ. Không phải tài nguyên nào cũng phải hỗ trợ đủ các phương thức.
3. **Có ranh giới truy cập:** cùng một URI có thể trả `403 Forbidden` khi client thiếu quyền; hoặc `404 Not Found` khi không thể tìm thấy tài nguyên theo chính sách API.
4. **Có vòng đời nghiệp vụ:** đơn có thể chuyển từ `pending_payment` sang `confirmed`, rồi `fulfilled`; URI không nhất thiết thay đổi theo từng trạng thái.

**Lưu ý:** CRUD là một cách tổ chức tương tác, không phải định nghĩa của nghiệp vụ. Nếu hủy đơn có điều kiện như “đơn đã bàn giao vận chuyển thì không được hủy”, việc cho client tùy ý `PATCH {"status":"cancelled"}` sẽ làm mất ý nghĩa của thao tác nghiệp vụ. Có thể công bố một yêu cầu hủy riêng, rồi để miền quyết định yêu cầu có hợp lệ hay không.

## 3. Mô hình miền: nơi lưu giữ ý nghĩa và bất biến nghiệp vụ

Mô hình miền là tập hợp các khái niệm và quy tắc mô tả hoạt động của hệ thống, chẳng hạn `Order`, `OrderLine`, `Money`, `Customer` và chính sách hủy đơn. Nó có thể được hiện thực bằng class, hàm, cấu trúc dữ liệu hay dịch vụ; **domain model không đồng nghĩa với ORM entity hoặc bảng SQL**.

Ví dụ mã giả:

```typescript
class Order {
  id: OrderId;
  lines: OrderLine[];
  total: Money;
  status: OrderStatus;
  fraudRiskScore: number; // Chỉ phục vụ xử lý nội bộ

  cancel(now: Date): void {
    if (this.status === "fulfilled") {
      throw new DomainRuleViolation("Đơn đã hoàn tất");
    }
    if (!this.isWithinCancellationWindow(now)) {
      throw new DomainRuleViolation("Đã hết thời hạn hủy");
    }
    this.status = "cancelled";
  }
}
```

Đoạn trên minh họa một ý tưởng: **không phải mọi trường hay phương thức của miền đều thuộc hợp đồng API**. `fraudRiskScore` có thể nhạy cảm; `isWithinCancellationWindow` là chi tiết thực thi; `Money` có thể là value object với nhiều thao tác nội bộ nhưng API chỉ cần công bố số tiền và đơn vị tiền tệ.

Mô hình miền giải quyết những điều mà kiểm tra cấu trúc JSON không thể quyết định đầy đủ:

- Đơn có được hủy ở trạng thái hiện tại không?
- Giá và khuyến mãi nào có hiệu lực tại thời điểm tạo đơn?
- Có đủ tồn kho để xác nhận số lượng đặt mua không?
- Người đang yêu cầu thao tác có quyền hành động trên đơn này không? Quyền truy cập thường được kiểm tra ở lớp ứng dụng/chính sách bảo mật, phối hợp với quy tắc miền khi cần.

Schema có thể kiểm tra `quantity` là số nguyên dương, nhưng **không chứng minh được** sản phẩm còn đủ hàng; việc đó cần trạng thái và quy tắc của hệ thống.

Một mô hình miền cũng có thể phục vụ nhiều use case: tạo đơn, thanh toán, hoàn tiền, lập báo cáo. Vì vậy, ép toàn bộ mô hình miền vào một cấu trúc JSON duy nhất thường tạo ra một hợp đồng khó dùng và khó bảo trì.

## 4. Biểu diễn trao đổi: dữ liệu mà client thực sự thấy

*Representation* là dữ liệu cụ thể được gửi để mô tả trạng thái, một phần trạng thái, hoặc kết quả thao tác với tài nguyên. Với HTTP API, nó thường gồm **nội dung thông điệp** (ví dụ JSON) và metadata như `Content-Type`, status code, `Location`, `ETag`.

Ví dụ biểu diễn của tài nguyên đơn hàng:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-2048-rev-7"
```

```json
{
  "id": "ord_2048",
  "status": "pending_payment",
  "items": [
    {
      "productId": "sku_51",
      "quantity": 2
    }
  ],
  "total": {
    "amount": 250000,
    "currency": "VND"
  },
  "createdAt": "2026-11-20T08:30:00Z"
}
```

Đây là một **biểu diễn đọc** (`OrderResponse`), không phải ảnh chụp tự động của toàn bộ `Order` bên trong. Số tiền ở ví dụ được biểu diễn bằng số nguyên theo đơn vị VND, không dùng số thực để tính tiền.

Cũng tài nguyên đó có thể được biểu diễn khác nhau tùy nhu cầu và hợp đồng:

- Danh sách đơn `GET /v1/orders` có thể chỉ chứa `id`, `status`, `total` và `createdAt` để giảm dữ liệu truyền đi.
- Trang chi tiết đơn có thể bổ sung các dòng hàng, địa chỉ giao hàng đã được lọc theo quyền.
- Một client tích hợp kho có thể nhận trạng thái giao vận và mã sản phẩm, nhưng không có thông tin thanh toán riêng tư.
- Nếu có hỗ trợ thương lượng nội dung (content negotiation), cùng tài nguyên có thể được biểu diễn ở các media type khác nhau; JSON là lựa chọn thường gặp, không phải bản chất của tài nguyên.

Không nên suy luận rằng “có trường trong domain thì phải có trường trong JSON”, hoặc “hai response có hình dạng khác nhau thì chắc chắn là hai tài nguyên khác nhau”.

### Dữ liệu gửi vào khác dữ liệu trả ra

Khi client tạo đơn, đầu vào là **ý định yêu cầu**, chưa phải đơn hàng hợp lệ đã được miền chấp nhận:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
```

```json
{
  "items": [
    { "productId": "sku_51", "quantity": 2 }
  ],
  "shippingAddressId": "addr_32"
}
```

Client không tự quyết định `status`, `total`, `fraudRiskScore` hay `createdAt`. Server xác thực danh tính, kiểm tra quyền, lấy giá từ nguồn đáng tin cậy, áp dụng quy tắc miền, lưu đơn, rồi trả một biểu diễn phù hợp:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json
```

Nội dung phản hồi có thể theo cấu trúc `OrderResponse` ở trên. `201 Created` và `Location` báo cho client biết tài nguyên mới đã được tạo và cách định danh nó. Ví dụ này minh họa xử lý đồng bộ; quy trình tạo đơn bất đồng bộ có thể dùng hợp đồng phản hồi khác, chẳng hạn `202 Accepted` kèm tài nguyên theo dõi tác vụ.

## 5. So sánh ranh giới của ba khái niệm

| Tiêu chí | Tài nguyên API | Mô hình miền | Biểu diễn trao đổi |
|---|---|---|---|
| Trả lời câu hỏi | Client thao tác với đối tượng/khái niệm nào? | Nghiệp vụ hoạt động theo quy tắc nào? | Các bên gửi/nhận dữ liệu gì? |
| Phạm vi | Giao diện công khai của hệ thống | Nội bộ nghiệp vụ, có thể qua nhiều lớp | Payload và metadata của từng giao tiếp |
| Định danh điển hình | URI, resource ID | Domain identity, value object, aggregate | Trường `id` khi cần, cùng cấu trúc dữ liệu |
| Hình thức | Endpoint, phương thức HTTP, chính sách truy cập | Entity, value object, quy tắc, sự kiện miền | JSON/XML/... và schema hợp đồng |
| Thay đổi cần lưu ý | URI/ngữ nghĩa thao tác có thể ảnh hưởng client | Có thể tái cấu trúc nếu giữ hành vi công bố | Tên trường, kiểu, tính bắt buộc và ý nghĩa dữ liệu ảnh hưởng client |
| Ví dụ về đơn hàng | `/v1/orders/ord_2048` | `Order.cancel()` kiểm tra điều kiện hủy | `{"id":"ord_2048","status":"pending_payment"}` |

Điểm phân biệt quan trọng là **ranh giới thay đổi**. Có thể đổi tên class `OrderEntity`, tách bảng đơn hàng hoặc chuyển từ SQL sang một cơ chế lưu trữ khác mà client không cần biết. Ngược lại, đổi `status` từ chuỗi sang số trong JSON thường là thay đổi hợp đồng, dù logic miền bên trong vẫn như cũ.

## 6. Ánh xạ giữa request, mô hình miền và response

Thông thường, API định nghĩa các mô hình truyền dữ liệu riêng (*DTO*, request/response models). Lớp ứng dụng tiếp nhận yêu cầu, gọi xử lý nghiệp vụ và chuyển kết quả thành biểu diễn được công bố:

```mermaid
flowchart TD
    A["HTTP request + JSON"] --> B["Parse và kiểm tra schema"]
    B --> C["Xác thực, phân quyền<br/>và điều phối use case"]
    C --> D["Mô hình miền<br/>bất biến và chuyển trạng thái"]
    D --> E["Tải/lưu dữ liệu qua repository"]
    E --> D
    D --> F["Mapper sang response DTO"]
    F --> G["HTTP status + headers + JSON"]
```

Ở chiều vào, mapper tạo một lệnh hoặc dữ liệu đầu vào phù hợp cho use case; ở chiều ra, mapper chọn trường và chuyển kiểu theo hợp đồng công bố. Ví dụ TypeScript minh họa chiều ra:

```typescript
type OrderResponse = {
  id: string;
  status: "pending_payment" | "confirmed" | "fulfilled" | "cancelled";
  items: Array<{ productId: string; quantity: number }>;
  total: { amount: number; currency: string };
  createdAt: string;
};

function toOrderResponse(order: Order): OrderResponse {
  return {
    id: order.id.toString(),
    status: order.status,
    items: order.lines.map(line => ({
      productId: line.productId.toString(),
      quantity: line.quantity
    })),
    total: {
      amount: order.total.amountInVnd,
      currency: "VND"
    },
    createdAt: order.createdAt.toISOString()
  };
}
```

Ví dụ trên giả định miền có `lines`, `createdAt` và các kiểu `OrderId`, `Money` thích hợp; đây là mã minh họa kiến trúc, không phải một class hoàn chỉnh có thể chạy độc lập. Phép ánh xạ chủ động **không trả** `fraudRiskScore`, và chuyển `Date` nội bộ thành chuỗi thời gian UTC theo ISO 8601.

Ánh xạ rõ ràng giúp:

- Giữ cơ chế lưu trữ, tính toán và dữ liệu nhạy cảm bên trong ranh giới hệ thống.
- Thay đổi tổ chức code, kiểu miền hoặc nhiều nguồn dữ liệu mà ít ảnh hưởng client.
- Tối ưu response cho từng tác vụ, tránh trả dư trường và tài nguyên mạng.
- Kiểm soát kiểu, tên trường, giá trị `null`, trường tùy chọn và thông tin tương thích phiên bản.

Không phải mọi endpoint đều cần một class mapper riêng. Với API nhỏ có thể dùng hàm thuần hoặc cách chuyển đổi đơn giản; điều bắt buộc là **ranh giới hợp đồng phải được kiểm soát**, tránh tuần tự hóa tùy ý đối tượng miền/ORM.

## 7. Schema mô tả cấu trúc trao đổi, không thay thế quy tắc miền

Schema quy định những dữ liệu nào hợp lệ trên giao diện tích hợp: tên trường, kiểu, ràng buộc, trường bắt buộc và một số định dạng. Chẳng hạn, biểu diễn đọc đơn hàng có thể được mô tả bằng JSON Schema:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderResponse",
  "type": "object",
  "required": ["id", "status", "items", "total", "createdAt"],
  "properties": {
    "id": { "type": "string", "minLength": 1 },
    "status": {
      "type": "string",
      "enum": ["pending_payment", "confirmed", "fulfilled", "cancelled"]
    },
    "items": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["productId", "quantity"],
        "properties": {
          "productId": { "type": "string" },
          "quantity": { "type": "integer", "minimum": 1 }
        }
      }
    },
    "total": {
      "type": "object",
      "required": ["amount", "currency"],
      "properties": {
        "amount": { "type": "integer", "minimum": 0 },
        "currency": { "type": "string", "const": "VND" }
      }
    },
    "createdAt": { "type": "string", "format": "date-time" }
  }
}
```

Đây là schema **cho phản hồi**, vì vậy các trường được đánh dấu bắt buộc dựa trên những gì server cam kết trả. Schema của `CreateOrderRequest` cần được định nghĩa riêng vì client chỉ cung cấp `items` và `shippingAddressId`, không được cung cấp các trường do server quản lý. Trong hệ sinh thái HTTP API, OpenAPI 3.1 có thể mô tả phương thức, đường dẫn, phản hồi và schema dựa trên JSON Schema.

Phân biệt ba mức kiểm tra:

| Lớp kiểm tra | Ví dụ | Trách nhiệm |
|---|---|---|
| Cú pháp và định dạng | JSON có phân tích cú pháp được không? | Parser, `Content-Type` |
| Cấu trúc theo hợp đồng | `quantity` là số nguyên ≥ 1? `status` có thuộc tập giá trị công bố? | Schema/validation |
| Ngữ nghĩa nghiệp vụ | Sản phẩm còn hàng? Đơn được phép hủy? | Use case, chính sách và mô hình miền |

Một payload **đúng schema vẫn có thể bị từ chối** vì vi phạm quy tắc nghiệp vụ. API cần trả mã HTTP và lỗi có cấu trúc rõ ràng; ví dụ `400 Bad Request` cho đầu vào sai cú pháp/cấu trúc theo hợp đồng, `409 Conflict` cho xung đột với trạng thái hiện tại nếu thích hợp với ngữ nghĩa lỗi, và `403 Forbidden` khi không đủ quyền. Không cần cố ép tất cả lỗi nghiệp vụ vào JSON Schema.

Khi xây dựng schema, hãy quy định cả những trường hợp dễ gây bất đồng giữa hệ thống: phân biệt **không gửi trường** với **gửi `null`**, kiểu số và đơn vị tiền, múi giờ, ý nghĩa enum, định dạng identifier và quy tắc làm tròn. Chỉ tên trường giống nhau chưa đủ để hai hệ thống hiểu giống nhau.

## 8. Ảnh hưởng đến phiên bản, bảo mật và hiệu năng

Phân biệt ba lớp giúp đánh giá đúng một thay đổi:

**Thay đổi nội bộ miền:** thay `Order` bằng nhiều aggregate, tối ưu tính tiền hoặc tách dữ liệu sang dịch vụ mới có thể không đòi hỏi phiên bản API mới nếu tài nguyên, hành vi công bố và biểu diễn vẫn giữ hợp đồng.

**Thay đổi biểu diễn:** thêm trường tùy chọn ở response thường có thể triển khai tương thích nếu client được thiết kế để bỏ qua trường chưa biết và hợp đồng không cấm chúng. Đổi tên trường, xóa trường bắt buộc, đổi kiểu dữ liệu, thay đổi ý nghĩa `status` hoặc yêu cầu thêm trường bắt buộc ở request có nguy cơ làm hỏng client. Cần đánh giá khả năng tương thích theo từng thay đổi thực tế; chỉ thêm phiên bản vào URL không tự giải quyết vấn đề.

**Thay đổi ý nghĩa tài nguyên:** chuyển `DELETE /orders/{id}` từ “yêu cầu hủy” sang “xóa vĩnh viễn” làm thay đổi ngữ nghĩa công bố, dù JSON không đổi. Các tình huống này cũng là thay đổi hợp đồng và cần được quản trị.

**Bảo mật:** không để serialization tự động lộ `fraudRiskScore`, khóa truy cập, giá vốn hoặc dữ liệu cá nhân không cần thiết. Kiểm tra quyền trên cả thao tác tài nguyên và dữ liệu được chọn đưa vào representation. Schema công bố không tự động bảo đảm phân quyền; trình ánh xạ và lớp ứng dụng phải thực thi chính sách phù hợp.

**Hiệu năng và độ tin cậy:** biểu diễn ngắn cho danh sách có thể giảm băng thông; phân trang giúp giới hạn tải; `ETag` và yêu cầu có điều kiện như `If-None-Match` có thể hỗ trợ xác thực bộ nhớ đệm khi được thiết kế đúng. Đối với cập nhật đồng thời, `If-Match` kết hợp phiên bản/ETag có thể hỗ trợ chống ghi đè, nhưng vẫn phải kiểm tra điều kiện nghiệp vụ trong miền. Những cơ chế này tác động đến cách trao đổi với tài nguyên chứ không bắt buộc mô hình miền mang mọi chi tiết HTTP.

## 9. Những cách thiết kế dễ mắc lỗi

| Cách làm dễ lỗi | Vì sao nguy hiểm | Hướng xử lý |
|---|---|---|
| Trả nguyên ORM entity dưới dạng JSON | Lộ cột nội bộ, quan hệ vòng, lỗi lazy loading; schema thay đổi theo DB | Tạo response DTO và ánh xạ các trường được phép công bố |
| API cho client gán trực tiếp `status` hoặc `total` | Bỏ qua chuyển trạng thái, định giá và kiểm tra quyền | Dùng request biểu thị ý định; server tính và xác nhận trạng thái |
| Mỗi bảng DB ứng với một endpoint CRUD | Buộc tích hợp phụ thuộc mô hình lưu trữ, làm mờ thao tác nghiệp vụ | Thiết kế tài nguyên từ nhu cầu và hành vi của client |
| Dùng một schema cho cả tạo, cập nhật và đọc | Client được mời gửi trường chỉ server mới có quyền quản lý | Tách request và response theo từng use case |
| Đổi enum, kiểu hoặc ý nghĩa trường mà không đánh giá client | Phát sinh lỗi tương thích dù URI không đổi | Xem schema và ngữ nghĩa như hợp đồng; thử nghiệm consumer |
| Cho rằng payload hợp schema là nghiệp vụ hợp lệ | Không kiểm tra được tồn kho, trạng thái hiện tại và quyền | Áp dụng schema validation rồi kiểm tra use case/miền |

## 10. Bài tập nhận diện ba lớp

Với hệ thống thư viện, xét các phát biểu sau:

1. `GET /v1/loans/loan_87` cho người dùng xem một lượt mượn sách.
2. `Loan.canRenew(today)` xác định lượt mượn có được gia hạn hay không.
3. Response JSON có `{"id":"loan_87","dueAt":"2026-12-15T00:00:00Z"}`.
4. Database được đổi từ bảng `loans` sang hai bảng `loan_headers` và `loan_events`.
5. Client gửi `POST /v1/loans/loan_87/renewals` để yêu cầu gia hạn, server kiểm tra giới hạn số lần gia hạn.

**Đáp án và diễn giải:**

- (1) mô tả **tài nguyên API** và cách tương tác với nó.
- (2) thuộc **mô hình miền** vì quyết định quy tắc gia hạn.
- (3) là **biểu diễn trao đổi** của một tài nguyên, cần schema mô tả `id`, `dueAt` cùng ngữ nghĩa thời gian.
- (4) là **thay đổi lưu trữ nội bộ**; client không phải thay đổi nếu hợp đồng tài nguyên và biểu diễn vẫn giữ nguyên.
- (5) kết hợp cả ba: URI công bố **tài nguyên/yêu cầu gia hạn**; request/response là **biểu diễn**; quyết định có gia hạn được là **quy tắc miền**.

Khi thiết kế một endpoint mới, hãy tự kiểm tra bằng ba câu: **Client cần tương tác với tài nguyên nào? Miền phải bảo vệ những quy tắc gì? Client thật sự cần gửi và nhận những dữ liệu nào?** Trả lời riêng từng câu, rồi định nghĩa phép ánh xạ và schema giữa các lớp, sẽ giúp API giữ được giá trị như một hợp đồng tích hợp ổn định khi nghiệp vụ và hệ thống bên trong tiếp tục thay đổi.
