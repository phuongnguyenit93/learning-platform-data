# Tái sử dụng schema, response và cơ chế bảo mật trong đặc tả

Một nền tảng đặt hàng cung cấp `GET /v1/orders/{orderId}`, `POST /v1/orders`, `GET /v1/customers/{customerId}` và `GET /v1/inventory`. Bốn endpoint có các đối tượng dùng chung như tiền tệ, thông tin phân trang, lỗi xác thực và cách gửi bearer token. Nếu tác giả sao chép nguyên schema `Money`, mã lỗi `401` và mô tả `Authorization` vào từng operation, tài liệu có thể nhanh chóng **lệch nhau**: một endpoint xem `amount` là số, endpoint khác xem là chuỗi; một nơi trả Problem Details, nơi khác trả `{"error": "..."}`; cùng một token nhưng tài liệu mô tả hai cách gửi khác nhau.

OpenAPI cho phép khai báo các thành phần có thể tái sử dụng trong `components`, rồi **tham chiếu** đến chúng bằng `$ref`. Ba nhóm đặc biệt quan trọng cho một hợp đồng tích hợp nhất quán là:

- **Schema**: hình dạng, kiểu, ràng buộc và ngữ nghĩa của dữ liệu trao đổi.
- **Response**: hợp đồng của một HTTP response theo status, gồm mô tả, headers, media type và schema body.
- **Security scheme**: cách caller trình credential hoặc xin quyền; được operation lựa chọn bằng **security requirement**.

Điểm quan trọng: **tái sử dụng mô tả không tự bảo đảm runtime tuân thủ**. Server vẫn phải validate dữ liệu, áp authorization theo tài nguyên và trả đúng lỗi; client vẫn phải đọc response và quản lý credential an toàn.

Bài thuộc chương **Đặc tả và tài liệu phục vụ tích hợp** của module **INTEGRATION_API_FUNDAMENTALS**. Module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Ở đây, chúng ta học cách biến các cam kết lặp lại thành **một nguồn định nghĩa rõ ràng**, nhưng vẫn giữ chỗ cho những khác biệt nghiệp vụ cần thiết.

Các endpoint, token, scope, quota, URL và ID trong bài là **ví dụ minh họa**. Cú pháp chủ yếu dùng **OpenAPI 3.1** với Schema Object tương thích JSON Schema 2020-12 theo dialect mặc định của OpenAPI 3.1. Không được suy rằng các lựa chọn minh họa là cấu hình bảo mật hoặc giới hạn chuẩn cho mọi API.

## 1. Lặp lại hợp đồng gây lỗi như thế nào?

Giả sử đội Order API viết riêng schema `total` trong ba endpoint:

```yaml
# GET /v1/orders/{id}
total:
  type: object
  required: [amount, currency]
  properties:
    amount: {type: string}
    currency: {type: string}

# POST /v1/orders
total:
  type: object
  properties:
    amount: {type: number}
    currency: {type: string, enum: [VND]}

# GET /v1/orders
total:
  type: string
```

Các mô tả này không thống nhất, dù ba operation định nói về **cùng một khái niệm tiền**. Người viết client SDK phải đoán kiểu nào đúng; request validation và code generation có thể cho kết quả khác nhau.

Tương tự, nếu mỗi endpoint chép `401`/`403` khác nhau, consumer có thể nhầm **thiếu xác thực** với **không có quyền**. Nếu token được mô tả bằng prose riêng từng trang, một đội có thể bỏ quên ràng buộc TLS hoặc cách xử lý token hết hạn.

### 1.1. Ba lớp tái sử dụng khác nhau

| Lớp | Tái sử dụng gì? | Nơi thường khai báo |
| --- | --- | --- |
| **Cấu trúc dữ liệu** | `Money`, `Order`, `PageInfo`, `Problem` | `components.schemas` |
| **Hợp đồng HTTP** | `Unauthorized`, `Forbidden`, `RateLimited`, `OrderRead` | `components.responses` |
| **Mô hình xác thực** | `bearerAuth`, `apiKeyAuth`, `oauth2` | `components.securitySchemes` |

Còn có `components.parameters`, `requestBodies`, `headers`, `examples`, `links`, `callbacks` và `pathItems` tùy phiên bản, đều có thể hỗ trợ giảm lặp. Bài tập trung vào ba lớp chính nhưng sẽ chỉ cách kết hợp các thành phần còn lại khi phù hợp.

### 1.2. Tái sử dụng quá mức cũng có hại

Không phải mọi object trông giống nhau đều có cùng contract:

- `CreateOrderRequest` và `OrderResponse` có thể khác các trường server tự cấp như `id`, `createdAt` và `status`.
- `CustomerPublic` và `CustomerInternal` có quyền hiển thị khác nhau.
- `Money` có thể dùng lại khi cùng đơn vị, độ chính xác và semantics, nhưng không nên “dùng chung” nếu một API lưu **đồng** còn API khác lưu **xu**.
- `201 Created` của POST có `Location`, còn `200 OK` của GET có thể không cần; dùng chung một response sẽ che mất điều đó.

**Chỉ gom chung khi các thành phần thực sự cùng nghĩa và cùng chính sách phát triển.** Tái sử dụng là phương tiện giữ hợp đồng nhất quán, không phải mục tiêu giảm số dòng YAML bằng mọi giá.

## 2. Cấu trúc `components` và cách `$ref` hoạt động

Một tài liệu tối thiểu có thể tổ chức như sau:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: "1.0.0"
servers:
  - url: https://api.orders.example
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          $ref: "#/components/responses/OrderRead"
        "401":
          $ref: "#/components/responses/Unauthorized"
components:
  schemas:
    Order:
      type: object
      required: [id]
      properties:
        id: {type: string}
  responses:
    OrderRead:
      description: Đã đọc đơn hàng
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
    Unauthorized:
      description: Chưa có thông tin xác thực hợp lệ
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
security:
  - bearerAuth: []
```

**`components` tự nó không tạo route, response hoặc ràng buộc đang hoạt động.** Một component chỉ được áp dụng tại nơi operation hoặc schema thực sự **tham chiếu hoặc sử dụng** nó. Ví dụ khai báo `bearerAuth` chưa có nghĩa API đã yêu cầu bearer token, nếu không có `security` tương ứng.

### 2.1. `$ref` là tham chiếu, không phải sao chép thủ công

```yaml
schema:
  $ref: "#/components/schemas/Order"
```

Giá trị `#/components/schemas/Order` là **JSON Pointer nội bộ** (fragment trỏ từ gốc tài liệu đến component). Nó giúp công cụ resolve đúng định nghĩa `Order`.

Các ví dụ khác:

```yaml
responses:
  "401":
    $ref: "#/components/responses/Unauthorized"
  "403":
    $ref: "#/components/responses/Forbidden"
```

Không tham chiếu `#/components/schemas/Unauthorized` thay cho một **Response Object** nếu mục tiêu là tái sử dụng toàn bộ response. **Schema Object** và **Response Object** có vai trò/shape khác nhau.

### 2.2. Tên component và JSON Pointer

Đặt tên dễ hiểu, có chủ sở hữu và phân biệt rõ:

```text
components.schemas.Order
components.schemas.Money
components.schemas.Problem
components.responses.OrderRead
components.responses.Unauthorized
components.securitySchemes.bearerAuth
```

Tên component là **khóa tham chiếu**, không tự là tên class trong mọi ngôn ngữ. Tool codegen có thể dùng nó để đặt tên model, nên đổi tên component dù wire JSON không đổi có thể **ảnh hưởng mã nguồn SDK được sinh**, một dạng compatibility của tooling.

Nếu một JSON Pointer token chứa ký tự `~` hoặc `/`, phải escape theo quy tắc JSON Pointer (ví dụ `~0` cho dấu ngã, `~1` cho dấu gạch chéo). Thực tế nên dùng tên component đơn giản, ổn định để dễ đọc và ít gặp lỗi parser.

### 2.3. `$ref` nội bộ và tham chiếu ngoài file

Một đặc tả nhiều nhóm có thể tách `schemas/order.yaml`, `responses/errors.yaml` hoặc thư mục common. Về mặt kỹ thuật, tham chiếu có thể dùng URI tương đối, ví dụ:

```yaml
schema:
  $ref: "./schemas/order.yaml"
```

Nhưng khi triển khai cần kiểm:

- Đường dẫn được resolve **tương đối với nơi chứa document hiện tại** theo quy tắc resolve URI.
- Tool lint/codegen/bundling có hỗ trợ tham chiếu ngoài file và đúng phiên bản OpenAPI/JSON Schema không?
- Bộ tài liệu publish có mang đủ các dependency, không tạo link tới file nội bộ không truy cập được?
- Tất cả reference đều resolve được trong CI/offline, và version của common schema có được cố định?
- Không để consumer vô tình tải URI bên ngoài không tin cậy khi chỉ định parse/bundle đặc tả.

Ví dụ ngoài file chỉ trình bày cú pháp; bài này **không tạo hoặc yêu cầu đọc tệp khác**. Với một tài liệu độc lập, `#/components/...` thường dễ thử nghiệm hơn.

### 2.4. Đừng dùng `$ref` để “kế thừa” bừa

Phải phân biệt:

- **Reference Object** trong những vị trí như response/parameter có quy tắc về các field kèm `$ref`; không được tự ý thêm mọi property rồi kỳ vọng chúng override target.
- **Schema Object của OpenAPI 3.1** tuân khả năng của JSON Schema, trong đó `$ref` có thể kết hợp keyword schema khác theo dialect.

Để tránh sự khác nhau giữa tool, một thói quen rõ ràng là **tham chiếu Response Object nguyên vẹn ở status cần tái sử dụng**, còn nếu muốn đổi mô tả, headers hoặc body thì tạo component/operation response riêng thay vì dựa vào override không được hỗ trợ. Với Schema Object, chỉ ghép keyword khi đúng ý nghĩa JSON Schema và đã test validator/codegen.

### 2.5. Một tài liệu có thể hợp cú pháp nhưng `$ref` trỏ sai

Ví dụ:

```yaml
schema:
  $ref: "#/components/schema/Order"
```

Sai vì đường dẫn chuẩn là `components/schemas` (số nhiều). Lỗi tương tự là tham chiếu `OrderDetail` chưa khai báo, hoặc vòng tham chiếu làm một số tool sinh SDK không xử lý được. Vì thế **lint và reference resolution** là điều kiện trước khi publish đặc tả, không phải bước tùy ý.

## 3. Tái sử dụng `components.schemas`: chọn đúng ranh giới dữ liệu

Schema dùng để mô tả **kiểu, hình dạng và ràng buộc** của request/response body, parameter, event payload hoặc cấu trúc lồng nhau. Một schema tốt nên có **nghĩa ổn định**, phù hợp nhiều chỗ cần dùng lại.

### 3.1. Ví dụ `Money` làm schema chia sẻ

```yaml
components:
  schemas:
    Money:
      type: object
      description: >
        Giá trị tiền theo đơn vị tiền tệ chỉ định.
        amount là decimal string, không phải số floating-point.
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^(0|[1-9][0-9]*)(\.[0-9]{1,2})?$'
          examples: ["299000.00"]
        currency:
          type: string
          enum: [VND]
      additionalProperties: false
```

Trong module minh họa, chỉ hỗ trợ `VND`, scale tối đa hai chữ số cho representation và có chính sách rounding/units được mô tả riêng trong contract. Một regex **không thay thế business validation**: cần quy định số tiền âm, giới hạn độ lớn và đơn vị tiền. Không sửa `Money` toàn cục để hỗ trợ ngoại tệ trước khi các endpoint sử dụng nó sẵn sàng với semantics mới.

`Money` có thể được tham chiếu trong nhiều schema:

```yaml
components:
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity, unitPrice]
      properties:
        sku: {type: string}
        quantity: {type: integer, minimum: 1}
        unitPrice:
          $ref: "#/components/schemas/Money"
    Order:
      type: object
      required: [id, total, items]
      properties:
        id: {type: string}
        total:
          $ref: "#/components/schemas/Money"
        items:
          type: array
          items:
            $ref: "#/components/schemas/OrderItem"
```

Đoạn thứ hai minh họa cách đặt `$ref` bên trong property và `array.items`, **giả sử** các schema đã khai báo trong cùng tài liệu. Nó không phải hai block `components` độc lập có thể nối nguyên văn thành một YAML file nếu không hợp nhất các khóa.

### 3.2. Phân biệt request model và response model

Không nên mặc định `Order` có thể dùng nguyên xi cho cả tạo và đọc:

```yaml
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId: {type: string}
        items:
          type: array
          minItems: 1
          items: {$ref: "#/components/schemas/OrderItemInput"}
    OrderResponse:
      type: object
      required: [id, status, createdAt, total]
      properties:
        id: {type: string}
        status: {type: string, enum: [created, confirmed, cancelled]}
        createdAt: {type: string, format: date-time}
        total: {$ref: "#/components/schemas/Money"}
```

`CreateOrderRequest` không cho caller tự chọn `id`/`status`/`createdAt`. `OrderResponse` phải mô tả những trường server cam kết cung cấp. Tách schema giúp giảm **mass-assignment** và bảo vệ business state.

Nếu hai schema có nhiều phần giống nhau, có thể dùng shared component nhỏ như `OrderItemInput`/`Money` hoặc composition có kiểm soát. **Đừng hy sinh độ rõ nghĩa của write model/read model** để dùng một class cho tất cả.

### 3.3. `required` là sự hiện diện, `null` là một giá trị

```yaml
type: object
required: [id, note]
properties:
  id: {type: string}
  note:
    type: [string, "null"]
```

Trong OpenAPI 3.1/JSON Schema, `required` yêu cầu **property tồn tại**, còn `type: [string, "null"]` cho phép **giá trị null**. Request `{"id":"ord_1042"}` không hợp schema trên, trong khi `{"id":"ord_1042","note":null}` hợp.

Nếu `note` là optional, bỏ nó khỏi danh sách `required`; không dùng `nullable: true` kiểu OpenAPI 3.0 một cách máy móc trong tài liệu 3.1. Không dùng `default` như bằng chứng server sẽ tự chèn giá trị vì JSON Schema `default` không buộc validator thực hiện biến đổi.

### 3.4. Schema được dùng chung có phạm vi ảnh hưởng lớn

Nếu đổi `Money.amount` từ `string` sang `number`, tất cả request/response tham chiếu `Money` đều có thể bị ảnh hưởng. Một thay đổi nhỏ trong `components.schemas` có thể lan tới hàng chục operation.

Vì vậy khi thay shared schema:

1. Liệt kê **tất cả nơi tham chiếu** trực tiếp và gián tiếp.
2. Phân loại tác động theo chiều request/response.
3. So contract cũ/mới và điều kiện tương thích của consumer.
4. Chạy fixture trên endpoint dùng schema; đo cả lỗi và hành vi nghiệp vụ.
5. Version hoặc tạo component mới như `MoneyV2` nếu không thể giữ semantics cũ.

Đổi tên `Money` trong đặc tả mà wire shape không đổi cũng có thể làm tên class SDK thay đổi; cần xem tác động **developer experience/codegen**.

## 4. Tổ hợp schema với `allOf`, `oneOf`, `anyOf`

Tái sử dụng không phải chỉ có `$ref` trực tiếp. JSON Schema hỗ trợ composition, nhưng **ý nghĩa của các keyword khác nhau**, không phải phép “extends class” tự động.

### 4.1. `allOf`: phải thỏa mọi schema

```yaml
components:
  schemas:
    Identified:
      type: object
      required: [id]
      properties:
        id: {type: string}
    Timestamped:
      type: object
      required: [createdAt]
      properties:
        createdAt: {type: string, format: date-time}
    OrderMetadata:
      allOf:
        - $ref: "#/components/schemas/Identified"
        - $ref: "#/components/schemas/Timestamped"
```

Một object `{"id":"ord_1042","createdAt":"2026-11-27T10:00:00Z"}` thỏa cả hai schema. Nhưng `allOf` **không merge** definitions theo kiểu copy rồi override property cùng tên; các ràng buộc áp **đồng thời**. Nếu một schema yêu cầu `status` là string và schema kia yêu cầu `status` là integer, giao của chúng có thể **không có giá trị hợp lệ**.

**Cẩn thận với `additionalProperties: false`** đặt trong schema con: nó có thể không “nhìn thấy” properties được khai báo ở nhánh `allOf` khác. JSON Schema 2020-12 có cơ chế `unevaluatedProperties` cho một số bài toán này, nhưng việc kết hợp cần validation test cụ thể và kiểm khả năng hỗ trợ của tool. Không nên giả định inheritance tự hoạt động như trong ngôn ngữ OOP.

### 4.2. `oneOf`: đúng một nhánh

```yaml
components:
  schemas:
    PaymentMethod:
      oneOf:
        - $ref: "#/components/schemas/CardPayment"
        - $ref: "#/components/schemas/BankTransfer"
```

Chỉ hợp lệ nếu dữ liệu thỏa **đúng một** schema con. Nếu hai nhánh quá giống nhau và cùng match, validation có thể fail. Khi dùng union có discriminator, cần định nghĩa trường phân biệt, mapping và cấu trúc schema phù hợp; không nên cho consumer đoán variant từ field ngẫu nhiên.

### 4.3. `anyOf`: ít nhất một nhánh

`anyOf` cho phép object hợp **một hoặc nhiều** nhánh. Không dùng `anyOf` khi business requirement cần **chỉ một variant**, và không dùng `oneOf` khi các nhánh dự kiến chồng lấn. Chọn keyword theo tập giá trị chấp nhận được, không theo sở thích codegen.

### 4.4. Phần nào nên tái sử dụng, phần nào nên viết riêng?

| Trường hợp | Hướng thiết kế thường tốt |
| --- | --- |
| Tiền tệ/timestamp/ID có cùng semantics ở nhiều nơi | Shared Schema Object |
| Request tạo và response đọc có required fields khác nhau | Schema riêng, dùng shared sub-schema |
| `200` của hai endpoint có body hoàn toàn khác | Response Object riêng |
| Nhiều endpoint có cùng `401` với cùng header/body | Shared Response Object |
| Endpoint GET dùng bearer nhưng webhook callback dùng HMAC riêng | Security scheme/profile riêng |
| Hai loại event có field chung nhưng event type khác | Event envelope dùng chung + data schema theo loại |

**Đơn vị tái sử dụng lý tưởng là thành phần có nghĩa riêng và owner rõ**, không phải mọi đoạn YAML trùng text.

## 5. Tái sử dụng response: hơn một schema của body

Một `Response Object` không chỉ là JSON schema. Nó gồm mô tả bắt buộc và có thể gồm **headers, content, links**; khi đặt vào `components.responses`, nó đại diện cho **một phản hồi HTTP hoàn chỉnh** có thể tham chiếu theo mã status.

### 5.1. Mẫu `200` với body

```yaml
components:
  responses:
    OrderRead:
      description: Đã đọc đơn hàng thuộc phạm vi được phép
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
```

Sử dụng:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      responses:
        "200":
          $ref: "#/components/responses/OrderRead"
```

**Mã `200` nằm ở operation.responses**, không phải thuộc tính cố định bên trong component tên `OrderRead`. Một Response Object có thể được đặt dưới nhiều status theo cú pháp, nhưng **không nên** tái sử dụng nếu semantics HTTP khác nhau.

### 5.2. `201 Created` có thể cần `Location`

```yaml
components:
  responses:
    OrderCreated:
      description: Tạo đơn hàng thành công
      headers:
        Location:
          description: URI tài nguyên đơn hàng vừa tạo
          schema: {type: string, format: uri-reference}
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
```

Không dùng `OrderRead` thay `OrderCreated` nếu cần mô tả rõ `Location` hoặc chỉ ra hành vi tạo resource. Ngược lại, không ép `Location` bắt buộc cho mọi `200 OK` chỉ vì cùng trả schema `Order`.

### 5.3. Response không có body

```yaml
components:
  responses:
    NoContent:
      description: Thao tác thành công, không có representation trong body
```

`204 No Content` không chứa message content. Nếu response của `DELETE` dùng `204`, component nên **không khai báo `content`** chỉ để tái sử dụng schema lỗi hay JSON.

Một response dùng lại được không có nghĩa **mọi status đều có body**. Những response như `304 Not Modified` cũng có semantics đặc biệt; không thêm body JSON chỉ vì đang dùng một template chung.

### 5.4. Common errors bằng Problem Details

```yaml
components:
  schemas:
    Problem:
      type: object
      description: Problem Details theo RFC 9457 cùng extension code ổn định
      properties:
        type: {type: string, format: uri}
        title: {type: string}
        status: {type: integer, minimum: 100, maximum: 599}
        detail: {type: string}
        instance: {type: string, format: uri-reference}
        code: {type: string}
      additionalProperties: true
  responses:
    Unauthorized:
      description: Thiếu hoặc không có thông tin xác thực hợp lệ
      headers:
        WWW-Authenticate:
          description: HTTP authentication challenge phù hợp scheme
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Forbidden:
      description: Caller đã được xác thực nhưng không đủ quyền
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    RateLimited:
      description: Vượt giới hạn request theo chính sách
      headers:
        Retry-After:
          description: Khoảng chờ hoặc thời điểm theo cú pháp HTTP
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
```

**`Problem` trong ví dụ là schema rút gọn**, không yêu cầu tất cả fields phải xuất hiện trên mỗi response: RFC 9457 quy định semantics riêng, trong đó `code` là extension ứng dụng. Trong thực tế, nên dùng `type`/`code` cụ thể, quy tắc tránh lộ dữ liệu nội bộ và examples cho từng lỗi; chỉ tái sử dụng schema gốc **không đủ** để phân biệt `INVALID_TOKEN` với `INSUFFICIENT_SCOPE`.

### 5.5. Dùng response lỗi chung ở operation

```yaml
responses:
  "200":
    $ref: "#/components/responses/OrderRead"
  "401":
    $ref: "#/components/responses/Unauthorized"
  "403":
    $ref: "#/components/responses/Forbidden"
  "429":
    $ref: "#/components/responses/RateLimited"
```

Đây là fragment của `operation.responses`. Nó không có nghĩa mọi endpoint đều **phải** liệt kê mọi status, hay rằng `401` và `403` luôn được trả theo cùng cách bất kể chính sách ẩn tài nguyên. Endpoint thực tế cần mô tả **lỗi nó có thể phát ra**.

### 5.6. Khi response cần mô tả riêng theo operation

Một response `409 Conflict` có thể là:

- Order đang ở trạng thái không cho xác nhận.
- Idempotency key đang được xử lý.
- Business uniqueness bị vi phạm.

Ba lỗi đều có thể dùng `Problem` schema nhưng **không nhất thiết cùng Response Object** nếu cần description, headers hoặc examples riêng. Có thể tạo `OrderConflict`, `IdempotencyInProgress` hoặc viết response trực tiếp ở operation, dùng lại `Problem` qua `$ref`.

**Reuse schema nếu body cùng shape; reuse response nếu cả HTTP response contract cùng nghĩa.**

## 6. Bảo mật trong OpenAPI: khai báo scheme khác yêu cầu sử dụng

OpenAPI tách hai khái niệm:

1. **Security Scheme Object** ở `components.securitySchemes` mô tả **loại cơ chế credential**: HTTP bearer, API key, OAuth 2.0, OpenID Connect hoặc mutual TLS theo phiên bản OpenAPI hỗ trợ.
2. **Security Requirement Object** trong mảng `security` cho biết **operation yêu cầu scheme nào và những scope nào**. `security` có thể được đặt ở cấp tài liệu để làm mặc định, hoặc ở từng operation để override.

Đây là ranh giới quan trọng nhất khi tái sử dụng bảo mật. Tạo component `bearerAuth` **chưa bảo vệ route** nếu operation không áp dụng nó, và khai báo `security` **không thay middleware xác thực/phân quyền** của server.

### 6.1. HTTP bearer token

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: >
        Gửi access token trong header Authorization: Bearer <token>.
        Chỉ qua HTTPS; token được xác minh theo issuer, audience,
        thời hạn, chữ ký và chính sách quyền của API.
security:
  - bearerAuth: []
```

Ở đây:

- `type: http` và `scheme: bearer` mô tả cơ chế HTTP bearer authentication.
- `bearerFormat: JWT` là **gợi ý cho công cụ/tài liệu**, không phải quy tắc OpenAPI tự kiểm chữ ký JWT, và bearer token không nhất thiết phải luôn là JWT.
- `bearerAuth: []` là **Security Requirement Object** trỏ tới tên scheme; mảng rỗng ở đây **không có nghĩa endpoint công khai**. Nó là danh sách scopes rỗng cho loại scheme không dùng OAuth scopes.
- Dùng `Authorization: Bearer <token>` và TLS phù hợp. Không truyền token qua URL query, log hoặc ví dụ tài liệu bằng token thật.

**Authentication** xác minh token/principal; **authorization** quyết định principal có được đọc `ord_1042` hay tạo đơn trong tenant này không. Schema chỉ thể hiện phần **mô tả**, không thay kiểm tra object-level authorization.

### 6.2. API key trong header

```yaml
components:
  securitySchemes:
    partnerApiKey:
      type: apiKey
      in: header
      name: X-Partner-API-Key
      description: >
        Khóa tích hợp do hệ thống cấp cho đối tác. Phải quản lý
        vòng đời, xoay khóa, giới hạn quyền và bảo vệ bằng HTTPS.
security:
  - partnerApiKey: []
```

Với `type: apiKey`, `in` xác định vị trí key: `query`, `header` hoặc `cookie`. Bài dùng **header** để tránh key lộ trong URL, browser history và nhiều hệ thống log. Các quy tắc cấp phát, giới hạn quyền, rotation, revocation và rate limit phải có hợp đồng/implementation riêng.

Đừng nhầm `components.parameters` khai báo một header tùy ý với **security scheme**: parameter header thường mô tả dữ liệu giao thức, còn security scheme giúp công cụ hiểu **đây là credential** và hỗ trợ luồng xác thực tương ứng.

### 6.3. OAuth 2.0 client credentials và scopes

```yaml
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.orders.example/oauth2/token
          scopes:
            orders:read: Đọc đơn hàng trong phạm vi được phép
            orders:write: Tạo và cập nhật đơn hàng được phép
            inventory:read: Đọc tồn kho trong phạm vi được phép
```

Ví dụ dùng **client credentials** cho tích hợp server-to-server. Quyết định dùng flow nào phụ thuộc loại caller và mô hình OAuth thực tế; ứng dụng web/mobile thay mặt người dùng thường cần flow phù hợp như authorization code với PKCE, không thay bằng client secret được nhúng trong ứng dụng public.

Các chuỗi `orders:read` và `orders:write` là **scope names do authorization server/API ví dụ định nghĩa**. Từ `scope` không có nghĩa token tự động có quyền trên mọi order: server vẫn phải kiểm tenant, resource ownership, business role và trạng thái tài nguyên.

### 6.4. OpenID Connect và mutual TLS

OpenAPI 3.1 cũng mô tả các loại scheme khác. Ví dụ:

```yaml
components:
  securitySchemes:
    oidc:
      type: openIdConnect
      openIdConnectUrl: https://identity.example/.well-known/openid-configuration
    clientCertificate:
      type: mutualTLS
```

Đây là **định nghĩa scheme**, không phải cấu hình TLS hay hướng dẫn dùng ID token thay access token. Với OIDC cần phân biệt **đăng nhập/xác minh danh tính** và **ủy quyền gọi API**; token nào được API chấp nhận phải theo hợp đồng. Với mutual TLS, server/gateway phải thật sự yêu cầu, xác minh và ràng buộc certificate với principal phù hợp; việc có `type: mutualTLS` trong YAML không tự bật yêu cầu client certificate.

### 6.5. Không hardcode credential vào examples

Sai:

```http
Authorization: Bearer eyJhbGciOi...<real-token-copied-from-production>
X-Partner-API-Key: live-secret-value
```

Đúng hơn:

```http
Authorization: Bearer <access-token>
X-Partner-API-Key: <redacted-api-key>
```

Dùng placeholder rõ ràng, môi trường sandbox và data giả. Nếu credential thật từng lọt vào docs/git, cần **thu hồi/xoay khóa**, không chỉ xóa dòng khỏi file mới.

## 7. Logic `security`: OR, AND, kế thừa và endpoint công khai

`security` là **mảng các Security Requirement Object**. Trong OpenAPI:

- **Các phần tử khác nhau của mảng = các phương án thay thế (OR)**.
- **Nhiều scheme keys trong cùng một object = yêu cầu đồng thời (AND)**.

Nên đọc đúng semantics, vì chỉ một dấu gạch đầu dòng YAML cũng có thể đổi cách hiểu.

### 7.1. OR: chấp nhận bearer hoặc API key

```yaml
security:
  - bearerAuth: []
  - partnerApiKey: []
```

Nghĩa là **một trong hai phương án** có thể đáp ứng yêu cầu bảo mật của operation. Không có nghĩa caller phải gửi cả token và key. Dùng OR chỉ khi hệ thống thực sự hỗ trợ hai hình thức tương đương theo chính sách quyền/nhóm caller; không giả định credential này tự được cấp cùng quyền credential kia.

### 7.2. AND: yêu cầu bearer và API key đồng thời

```yaml
security:
  - bearerAuth: []
    partnerApiKey: []
```

Hai scheme trong cùng một object nghĩa là **cùng phải được đáp ứng**. Nếu gateway chỉ kiểm `X-Partner-API-Key` mà backend kiểm bearer, cần có ranh giới tin cậy và chuyển tiếp identity rõ; đừng coi khai báo AND tự tạo ra two-factor security.

### 7.3. OAuth 2.0 scopes trong requirement

```yaml
security:
  - ordersOAuth: [orders:read]
```

Client cần credential đáp ứng yêu cầu scheme `ordersOAuth` với scope `orders:read`. Nếu khai báo:

```yaml
security:
  - ordersOAuth: [orders:read, inventory:read]
```

thì đây là **một phương án yêu cầu đủ cả hai scope**, không phải chọn một trong hai. Nếu business cho phép **hoặc** scope `orders:read` **hoặc** scope `orders:admin`, cần hai requirement objects:

```yaml
security:
  - ordersOAuth: [orders:read]
  - ordersOAuth: [orders:admin]
```

Đồng thời phải khai báo `orders:admin` trong danh mục scopes của scheme (nếu đó là scope được provider hỗ trợ) và runtime phải hiểu quan hệ quyền. Trong API thực, scope names không nên được nghĩ ra riêng trong operation mà không có authorization-server policy.

### 7.4. Kế thừa và override

Một đặc tả có thể đặt mặc định:

```yaml
security:
  - bearerAuth: []
```

Operation không khai báo `security` riêng sẽ **dùng mặc định này**. Nếu operation khai báo `security` ở cấp operation, nó **override toàn bộ** yêu cầu ở cấp root, không tự merge hoặc cộng thêm.

Ví dụ:

```yaml
paths:
  /v1/orders:
    get:
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200": {description: Đọc được danh sách đơn theo quyền}
```

Operation GET trên **chỉ áp `ordersOAuth` theo requirement của nó**, không tự đồng thời yêu cầu bearerAuth từ root. Muốn **AND** hoặc **OR**, phải khai báo tường minh trong operation.

### 7.5. `security: []` và `security: [{}]`

Hai dạng thường gây nhầm:

```yaml
# Operation không đặt yêu cầu bảo mật theo OpenAPI
security: []
```

Mảng rỗng **loại bỏ yêu cầu security cấp root** cho operation; dùng khi endpoint thật sự không đòi credential theo đặc tả, ví dụ health check công khai đã được phê duyệt.

```yaml
# Một phương án không yêu cầu credential, có thể cùng tồn tại phương án khác
security:
  - {}
  - bearerAuth: []
```

Object rỗng là **phương án truy cập ẩn danh**; mảng có thể chứa phương án đó và phương án bearer. Có nghĩa **authentication tùy chọn** theo hợp đồng, không phải chỉ cho user đã đăng nhập.

Ngược lại:

```yaml
security:
  - bearerAuth: []
```

là **yêu cầu bearer authentication**, mặc dù list scope của scheme rỗng. Không được thấy dấu `[]` rồi tưởng endpoint public.

### 7.6. Đừng dùng security scheme thay quyền dữ liệu

Ví dụ:

```text
GET /v1/orders/ord_1042
Authorization: Bearer <valid-token>
```

Token hợp lệ không có nghĩa caller được đọc `ord_1042`. Server còn phải kiểm **tenant/principal/resource/role**, có thể trả `403` hoặc `404` theo chính sách tránh lộ sự tồn tại. Cơ chế `security` của OpenAPI diễn tả yêu cầu credential/scopes ở mức operation; **không tự mô hình hóa mọi object-level authorization**.

## 8. Response bảo mật được tái sử dụng phải khớp runtime

Một component `Unauthorized` mô tả `401` có `WWW-Authenticate`; nhưng có hai câu hỏi độc lập:

1. **Runtime có trả `401` và challenge phù hợp** khi request thiếu/không hợp lệ theo HTTP auth scheme không?
2. **OpenAPI có mô tả đúng** status/header/body ấy không?

Nếu một operation `security: []` là công khai, đừng máy móc chèn `401` vào mọi response như thể endpoint đó luôn yêu cầu token. Nếu endpoint cho phép caller ẩn danh nhưng thay đổi nội dung theo quyền, tài liệu phải nêu behavior cụ thể.

### 8.1. `401` và `403`

| Status | Ý nghĩa thường dùng | Gợi ý contract |
| --- | --- | --- |
| `401 Unauthorized` | Thiếu hoặc không có credential hợp lệ cho tài nguyên yêu cầu xác thực | Authentication challenge `WWW-Authenticate` phù hợp và error body an toàn |
| `403 Forbidden` | Server hiểu request nhưng từ chối quyền truy cập | Không khuyến khích tự retry với token y nguyên; tránh lộ tenant/resource |
| `404 Not Found` | Resource không được tìm thấy hoặc được che theo policy | Không tiết lộ existence khi không được phép |
| `429 Too Many Requests` | Vượt giới hạn request | Có thể có `Retry-After`, quota scope rõ |

Không giả định **mọi `401` luôn có cùng JSON code**, hoặc dùng `403` cho lỗi chữ ký token chưa hợp lệ mà không giải thích. Cần phối hợp authentication middleware, gateway, authorization service và API schema.

### 8.2. Ví dụ `401` với Problem Details

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.orders.example/problems/unauthorized",
  "title": "Chưa có thông tin xác thực hợp lệ",
  "status": 401,
  "code": "UNAUTHORIZED"
}
```

Đây là một response minh họa. Trong triển khai phải xử lý token expired/invalid/audience/scope theo chính sách, không phát thông tin chi tiết có lợi cho attacker và không ghi token vào logs.

### 8.3. Không dùng shared response để giấu khác biệt nghiệp vụ

Nếu một endpoint dùng `403` vì thiếu `orders:write`, còn endpoint khác dùng `403` vì một user không thuộc tenant sở hữu đơn, có thể cùng schema `Problem` nhưng nên có **error types/codes và mô tả** phù hợp, giúp consumer biết hành vi được phép. Tái sử dụng mức **schema** rộng hơn tái sử dụng mức **full response**.

## 9. Tái sử dụng thêm `parameters`, `requestBodies`, `headers` và `examples`

Hai endpoint có cùng pagination contract không nên copy thủ công các ràng buộc `limit`/`cursor` nhiều lần:

```yaml
components:
  parameters:
    PageLimit:
      name: limit
      in: query
      description: Số bản ghi tối đa trên một trang
      schema: {type: integer, minimum: 1, maximum: 100, default: 20}
    PageCursor:
      name: cursor
      in: query
      description: Opaque cursor do server cấp
      schema: {type: string}
```

Sử dụng:

```yaml
parameters:
  - $ref: "#/components/parameters/PageLimit"
  - $ref: "#/components/parameters/PageCursor"
```

**Parameter Object** có cả `name` và `in`: hai parameter cùng tên nhưng khác vị trí không phải cùng một parameter. Parameter ở path level có thể áp cho nhiều operations; parameter ở operation level có thể override theo cặp `name`/`in` trong phạm vi quy định. Không dùng `$ref` của parameter để thay schema body tùy tiện.

### 9.1. Reusable request body

```yaml
components:
  requestBodies:
    CreateOrder:
      required: true
      description: Dữ liệu yêu cầu tạo một đơn hàng
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/CreateOrderRequest"
```

Sử dụng:

```yaml
requestBody:
  $ref: "#/components/requestBodies/CreateOrder"
```

Chú ý: component request body có `required: true` nghĩa là **request body** phải hiện diện, khác với `required` của các **properties bên trong JSON schema**. Và việc request có body không có nghĩa mọi field của body bắt buộc có.

### 9.2. Header response dùng chung

```yaml
components:
  headers:
    RequestId:
      description: ID để đối chiếu request qua các hệ thống
      schema: {type: string}
```

Tái sử dụng dưới response:

```yaml
headers:
  X-Request-Id:
    $ref: "#/components/headers/RequestId"
```

Header Object ở `components.headers` không tự mang tên header vì tên nằm ở key khi gắn vào `Response Object.headers`. Nếu thay đổi tên `X-Request-Id` sang một tên khác, đó là một quyết định contract riêng.

### 9.3. Example và schema phải khớp

```yaml
content:
  application/json:
    schema:
      $ref: "#/components/schemas/Order"
    examples:
      confirmed:
        summary: Đơn hàng đã xác nhận
        value:
          id: ord_1042
          status: confirmed
          total:
            amount: "299000.00"
            currency: VND
```

Example giúp người tích hợp hiểu shape, nhưng **ví dụ đẹp không thay schema**. Trong CI nên kiểm example phù hợp với schema và logic field permissions. Tránh đưa email, token, đơn hàng hoặc ID thật của khách hàng vào tài liệu công khai.

## 10. Ví dụ OpenAPI 3.1 đầy đủ: reuse schema, response, security

Ví dụ sau mô tả API có hai operation: đọc một đơn hàng và tạo đơn hàng. Đây là một **tài liệu minh họa đủ cấu trúc OpenAPI**, nhưng chưa là triển khai server. Mọi path, token URL, status/limit là lựa chọn để học.

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: "1.0.0"
  description: >
    API minh họa việc tái sử dụng schemas, responses,
    parameters, requestBodies và securitySchemes.
servers:
  - url: https://api.orders.example

security:
  - ordersOAuth: [orders:read]

paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Đọc một đơn hàng theo quyền
      parameters:
        - $ref: "#/components/parameters/OrderId"
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200":
          $ref: "#/components/responses/OrderRead"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
        "429":
          $ref: "#/components/responses/RateLimited"

  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo một đơn hàng
      parameters:
        - $ref: "#/components/parameters/IdempotencyKey"
      requestBody:
        $ref: "#/components/requestBodies/CreateOrder"
      security:
        - ordersOAuth: [orders:write]
      responses:
        "201":
          $ref: "#/components/responses/OrderCreated"
        "400":
          $ref: "#/components/responses/BadRequest"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "409":
          $ref: "#/components/responses/OrderConflict"
        "422":
          $ref: "#/components/responses/UnprocessableOrder"
        "429":
          $ref: "#/components/responses/RateLimited"

components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.orders.example/oauth2/token
          scopes:
            orders:read: Đọc đơn hàng được phép
            orders:write: Tạo đơn hàng được phép

  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      description: ID opaque của đơn hàng
      schema: {type: string, minLength: 1}
    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Một key ổn định cho một logical create operation;
        namespace, fingerprint và retention theo hợp đồng API.
      schema: {type: string, minLength: 1, maxLength: 128}

  requestBodies:
    CreateOrder:
      required: true
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/CreateOrderRequest"
          examples:
            simple:
              value:
                externalOrderId: ext_1042
                customerId: cus_203
                items:
                  - sku: SKU-101
                    quantity: 3

  schemas:
    Money:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^(0|[1-9][0-9]*)(\.[0-9]{1,2})?$'
        currency:
          type: string
          enum: [VND]
      additionalProperties: false

    OrderItemInput:
      type: object
      required: [sku, quantity]
      properties:
        sku: {type: string, minLength: 1}
        quantity: {type: integer, minimum: 1}
      additionalProperties: false

    CreateOrderRequest:
      type: object
      required: [externalOrderId, customerId, items]
      properties:
        externalOrderId: {type: string, minLength: 1, maxLength: 64}
        customerId: {type: string, minLength: 1}
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: "#/components/schemas/OrderItemInput"
      additionalProperties: false

    Order:
      type: object
      required: [id, status, total, createdAt]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [created, confirmed, cancelled]
        total:
          $ref: "#/components/schemas/Money"
        createdAt: {type: string, format: date-time}
      additionalProperties: false

    Problem:
      type: object
      properties:
        type: {type: string, format: uri}
        title: {type: string}
        status: {type: integer, minimum: 100, maximum: 599}
        detail: {type: string}
        code: {type: string}
      additionalProperties: true

  responses:
    OrderRead:
      description: Đã đọc đơn hàng
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
    OrderCreated:
      description: Tạo đơn hàng thành công
      headers:
        Location:
          description: URI của đơn hàng mới
          schema: {type: string, format: uri-reference}
      content:
        application/json:
          schema:
            $ref: "#/components/schemas/Order"
    BadRequest:
      description: Request sai cú pháp
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Unauthorized:
      description: Chưa có credential hợp lệ
      headers:
        WWW-Authenticate:
          description: Challenge theo scheme đang được áp dụng
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    Forbidden:
      description: Không đủ quyền với thao tác/tài nguyên
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    NotFound:
      description: Không tìm thấy tài nguyên được phép xem
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    OrderConflict:
      description: Xung đột trạng thái hoặc business uniqueness
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    UnprocessableOrder:
      description: Dữ liệu hợp cú pháp nhưng không đáp ứng quy tắc
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
    RateLimited:
      description: Vượt hạn mức request
      headers:
        Retry-After:
          description: Delta-seconds hoặc HTTP-date
          schema: {type: string}
      content:
        application/problem+json:
          schema:
            $ref: "#/components/schemas/Problem"
```

### 10.1. Đọc ví dụ theo chuỗi phụ thuộc

```mermaid
flowchart TD
    G["GET /v1/orders/{orderId}"]
    P["POST /v1/orders"]
    R1["components.responses.OrderRead"]
    R2["components.responses.OrderCreated"]
    R3["Common error responses"]
    O["components.schemas.Order"]
    M["components.schemas.Money"]
    CR["components.requestBodies.CreateOrder"]
    S["components.schemas.CreateOrderRequest"]
    A["components.securitySchemes.ordersOAuth"]
    G --> R1 --> O --> M
    P --> R2 --> O
    G --> R3
    P --> R3
    P --> CR --> S
    G -->|"security requirement: orders:read"| A
    P -->|"security requirement: orders:write"| A
```

Một thay đổi trong `Money` tác động gián tiếp đến cả `OrderRead` và `OrderCreated`. Một thay đổi trong `ordersOAuth` hoặc scopes ảnh hưởng mọi operation tham chiếu nó. Đây là **lý do tái sử dụng phải đi kèm phân tích phạm vi tác động**.

### 10.2. Những điều ví dụ chưa bảo đảm

Đặc tả trên không mô tả đầy đủ:

- Business rules tính tổng tiền từ items, thuế, chiết khấu hoặc tồn kho.
- Cách kiểm tenant/ownership của `orderId` và `customerId`.
- Mã lỗi ứng dụng cụ thể và mọi tình huống retry/idempotency.
- Cấu hình TLS, OAuth authorization server, key rotation và policy phát token.
- TTL của idempotency key, rate quotas, pagination và operational SLO.
- Security challenge chi tiết khi bearer token/insufficient scopes.
- Runtime validator, implementation hay bộ test thực tế.

**Một file OpenAPI có cấu trúc tốt vẫn chỉ là đặc tả**. Để biến nó thành hợp đồng có thể tin, phải nối schema với server behavior, tests và tài liệu vận hành.

## 11. Tái sử dụng và quản lý thay đổi hợp đồng

Một thành phần dùng chung giống một **API công khai bên trong file đặc tả**: sửa nó có thể thay đổi nhiều endpoint cùng lúc. Bởi vậy mỗi component cần **phạm vi sở hữu, semantics, phiên bản và mức ổn định**.

### 11.1. Khi nào sửa component, khi nào tạo component mới?

| Thay đổi | Phương án thường phù hợp | Lý do |
| --- | --- | --- |
| Sửa typo mô tả không ảnh hưởng nghĩa | Sửa shared component | Giữ nhất quán |
| Bổ sung ví dụ hợp lệ, không đổi schema | Sửa shared component + test examples | Cải thiện tài liệu |
| Thay `Money.amount` string thành number | Tạo `MoneyV2`/version nếu không thể giữ contract cũ | Có thể phá mọi consumer |
| Thêm `required` vào một shared schema request | Review mọi endpoint/consumer; có thể tạo schema riêng | Request cũ từng hợp lệ bị reject |
| Tách `403` cho nghiệp vụ đặc thù | Giữ `Problem` chung, tạo response cụ thể | Không ép các lỗi có nghĩa khác vào một response |
| Thay bearer bằng OAuth scopes | Phân tích security requirements/rollout, có thể hỗ trợ song song theo policy | Client hiện hữu có thể mất khả năng gọi |
| Thêm response header bắt buộc cho riêng một operation | Component response riêng hoặc khai báo trực tiếp | Tránh áp header không đúng chỗ |

### 11.2. Cẩn thận “thay một chỗ, đổi hàng chục route”

Ví dụ `Money.amount` ban đầu cho phép chuỗi decimal với hai chữ số lẻ, bây giờ nhóm khác muốn bắt `minimum` cho giá trị. Nếu tự sửa shared component mà không phân biệt **schema response** và **schema request**, hệ quả có thể là:

- Một endpoint `GET` trả dữ liệu lịch sử không qua validation mới.
- Một endpoint `POST` từ chối số tiền trước đây hợp lệ.
- SDK code generation đổi type hoặc annotation.
- Contract test đã ký với đối tác không còn tương thích.

Giải pháp: lập **dependency map từ `$ref`**, kiểm tác động theo request/response, contract diff và phân loại breaking changes trước khi merge.

### 11.3. Tính nhất quán không đồng nghĩa mọi nơi giống nhau

Không nên tạo một `Generic200Response` với `schema: {type: object}` rồi ép mọi endpoint dùng, vì:

- SDK không sinh model hữu ích.
- API docs không nói được các trường bắt buộc.
- Validation không bắt được lỗi shape.
- Một lỗi nghiệp vụ có thể bị lẫn vào body `200`.

**Tái sử dụng một base `Problem` hoặc `Money` ổn định, nhưng để các endpoint giữ response đúng semantics** thường tốt hơn một “siêu component” chung chung.

## 12. Viết security contract mà người tích hợp thực sự dùng được

Một Security Scheme Object có thể đúng cú pháp nhưng chưa đủ hướng dẫn cho người triển khai. Tài liệu tích hợp cần giải thích:

| Câu hỏi của consumer | Điều tài liệu cần nói rõ |
| --- | --- |
| Lấy credential ở đâu? | Authorization server / onboarding / client registration, chỉ dùng URL môi trường hợp lệ |
| Scheme nào dùng cho route? | Bearer/API key/OAuth2/mTLS và điều kiện OR/AND của operation |
| Credential mang phạm vi gì? | Scopes, audience, tenant, resource permissions theo policy |
| Truyền credential ở đâu? | Header và cú pháp HTTP thực tế; không đặt secret vào URL/log |
| Khi credential hết hạn? | Quy trình refresh/reissue và retry có giới hạn |
| Khi thiếu scope? | `403`/error code phù hợp, không tự đổi identity để lách quyền |
| Khi token bị từ chối? | `401`/challenge, không retry vô hạn với cùng token |
| Khi xoay khóa/thu hồi? | Window, cách cập nhật, dấu hiệu lỗi và runbook |
| Có cần TLS client certificate? | Cấu hình ngoài OpenAPI và trust/certificate rotation |
| Có sandbox/test account? | Cách dùng dữ liệu giả, quota thử nghiệm và reset môi trường |

**Không đưa client secret, private key hay token thật vào OpenAPI.** Những giá trị ấy thuộc hệ thống quản lý bí mật; đặc tả chỉ mô tả **giao thức và cấu hình công khai** cần thiết để kết nối.

### 12.1. Nhầm ID token với access token

Một tích hợp đăng nhập qua OpenID Connect có thể nhận cả ID token lẫn access token. ID token chứng minh thông tin về phiên xác thực **cho relying party**, không mặc nhiên là credential được phép gọi Orders API. API cần quy định **đúng loại token, issuer, audience và scopes/claims** được chấp nhận.

Không ghi:

```text
Bearer token nào cũng được, miễn là JWT hợp lệ.
```

Vì một JWT có chữ ký hợp lệ nhưng **audience sai** hoặc issuer không được tin cậy vẫn không được phép dùng để truy cập resource.

### 12.2. API key không thay object-level authorization

Một API key thuộc partner X không nên đọc đơn hàng của partner Y chỉ vì key hợp lệ. Dù đặc tả có:

```yaml
security:
  - partnerApiKey: []
```

backend vẫn phải kiểm `partnerId`/`tenantId` đã được xác minh và quyền theo resource, không tin tên tenant trong query/body như nguồn xác thực.

### 12.3. Tái sử dụng scheme không có nghĩa dùng chung mọi policy

Hai endpoint có thể cùng dùng `ordersOAuth` nhưng khác scopes:

```yaml
# Đọc đơn
security:
  - ordersOAuth: [orders:read]

# Tạo đơn
security:
  - ordersOAuth: [orders:write]
```

Cơ chế cấp token giống nhau, **quyền yêu cầu khác nhau**. Thực tế authorization server/API có thể có chính sách scope hierarchy, nhưng OpenAPI không tự hiểu `orders:write` bao hàm `orders:read` nếu không được mô hình/triển khai rõ.

### 12.4. Kiểm endpoint bị vô tình public khi refactor

Một lỗi dễ xảy ra:

```yaml
# Ở cấp root:
security:
  - bearerAuth: []

# Ở một operation sau khi copy từ health check:
security: []
```

Operation thứ hai **bỏ yêu cầu auth mặc định**. Nếu người viết tưởng `[]` là “dùng kế thừa”, tài liệu báo endpoint không yêu cầu credential trong khi server vẫn bảo vệ — hoặc nguy hiểm hơn, code generator/gateway dùng đặc tả để sinh policy và route thật vô tình mở.

Thiết lập **lint rule** phát hiện `security: []` hoặc `security: [{}]` ở route không nằm trong public allowlist; vẫn phải review thực tế trước khi chặn vì có endpoint công khai chính đáng.

## 13. Từ copy-paste sang components: một ca refactor có kiểm soát

Giả sử đặc tả đang có ba endpoint:

```text
GET /v1/orders/{id}
GET /v1/orders
POST /v1/orders
```

Mỗi endpoint tự khai `401`, `403`, `Problem` và cách bảo mật. Ta muốn giảm lặp nhưng không thay nghĩa.

### 13.1. Trước refactor: mô tả lỗi khác nhau

```yaml
# Fragment ở GET /v1/orders/{id}
responses:
  "401":
    description: Thiếu token
    content:
      application/json:
        schema:
          type: object
          properties:
            message: {type: string}

# Fragment ở GET /v1/orders
responses:
  "401":
    description: Unauthorized
    content:
      application/problem+json:
        schema:
          type: object
          properties:
            code: {type: string}
```

Đây có thể là **lỗi mô tả**, nhưng cũng có thể là **hai runtime contracts thực sự khác nhau**. Không nên “chuẩn hóa” đặc tả bằng cách thay tất cả thành Problem Details nếu server cũ vẫn trả `{"message":"..."}`.

### 13.2. Refactor đúng thứ tự

1. **Quan sát và xác nhận runtime**: status, headers, media type, body của từng endpoint.
2. Nếu runtime khác nhau, quyết định **migration backend** hoặc giữ component riêng; không xóa khác biệt chỉ trên docs.
3. Chọn shared schema `Problem` khi body có contract tương đương.
4. Chọn shared Response Object `Unauthorized` khi status-specific semantics, headers và content thực sự giống nhau.
5. Đặt `securitySchemes` dùng chung, rồi gán requirement theo operation và scope chính xác.
6. Thay copy-paste bằng `$ref`; **so contract resolved trước/sau** thay vì chỉ so text YAML.
7. Chạy provider/consumer tests và xem generated SDK có đổi không.

### 13.3. Sơ đồ quy trình chuẩn hóa

```mermaid
flowchart TD
    A["Các operation đang copy-paste"]
    B["Kiểm runtime contract hiện tại"]
    C{"Thật sự cùng semantics?"}
    D["Định nghĩa shared schema / response / scheme"]
    E["Giữ component riêng hoặc migrate API có kế hoạch"]
    F["Thay $ref + khai báo security requirements"]
    G["Resolve refs + lint + contract tests"]
    H{"Consumer/server behavior còn đúng?"}
    I["Publish đặc tả có version"]
    J["Sửa mapping/docs hoặc rollback"]
    A --> B --> C
    C -->|"Có"| D --> F
    C -->|"Không"| E --> G
    F --> G --> H
    H -->|"Có"| I
    H -->|"Không"| J --> B
```

### 13.4. Kiểm tính tương đương của refactor

Nếu mục tiêu **chỉ là tổ chức lại đặc tả**, output sau resolve nên diễn đạt **cùng API contract như trước**: cùng request/response shapes, status codes, headers, security requirements, examples và descriptions quan trọng. Việc đổi `security: []` thành bearer required trong cùng một refactor **không phải thay đổi “cosmetic”** dù người viết mong tăng bảo mật; đó là thay đổi contract cần review và rollout.

## 14. Kiểm tra tĩnh OpenAPI: lint, bundle và resolve reference

Sau khi tách components, lỗi thường gặp nhất là **tham chiếu sai**, **trùng định nghĩa không khớp** hoặc **scheme được khai báo nhưng không được áp đúng**.

### 14.1. Những bước nên có trong CI

| Bước | Mục tiêu | Tình huống lỗi mẫu |
| --- | --- | --- |
| Parse YAML/JSON | File đúng cú pháp | Sai indentation, trùng key bị parser xử lý im lặng |
| Validate OpenAPI structure | Object đặt đúng vị trí, field hợp version | `components.schema` thay vì `components.schemas` |
| Resolve `$ref` | Mọi reference trỏ tới target tồn tại đúng loại | `#/components/responses/Missing` |
| Bundle nếu đa file | Đóng gói dependency, kiểm version | `./schemas/common.yaml` bị thiếu khi publish |
| Schema validation | Required/types/composition hợp JSON Schema dialect | `allOf` mâu thuẫn làm không có instance hợp lệ |
| Lint conventions | Tên, `operationId`, errors, descriptions, security policy | Route public ngoài allowlist |
| Validate examples | Ví dụ khớp schema và media type | `amount` minh họa số trong khi schema là string |
| Check generated SDK | Model/operation names và type changes | Đổi component name làm đổi SDK type |
| Semantic/contract tests | Runtime tuân hợp đồng | API vẫn trả JSON lỗi cũ dù docs chuyển Problem |
| Security review | Authorization và secret handling | `security: []` làm endpoint được mô tả public sai |

Một linter không biết tất cả business semantics. Việc công cụ báo “valid OpenAPI” chỉ xác nhận **đặc tả có cấu trúc hợp lệ theo những rule đã kiểm**, không xác nhận endpoint đúng, hiệu năng đạt SLO hay dữ liệu có quyền.

### 14.2. Quy tắc lint có thể tự đặt cho dự án

Ví dụ yêu cầu trong CI:

```text
LINT-01: Mọi operation có operationId duy nhất, ổn định.
LINT-02: Mọi $ref resolve được và target đúng loại.
LINT-03: Không có response 204 với content body.
LINT-04: Mọi operation có policy security rõ (root hoặc override).
LINT-05: security: [] chỉ hợp lệ trên public allowlist.
LINT-06: Không có credential thật trong examples.
LINT-07: Mọi response lỗi có description.
LINT-08: Các Problem responses dùng media type application/problem+json đúng.
LINT-09: Shared components có owner/version hoặc policy thay đổi.
LINT-10: Không có duplicate/conflicting component names sau bundle.
```

Đây là **bộ rule gợi ý**, không phải cú pháp config bắt buộc của một linter cụ thể. Nhiều công cụ chỉ phát hiện được một phần; cần test bổ sung. Ví dụ kiểm secret bằng pattern có thể bỏ sót token thật hoặc báo false positive, nên vẫn cần quy trình bảo mật.

### 14.3. Validate example theo schema và semantics

Ví dụ `Money` có `amount` là string:

```json
{"amount":"299000.00","currency":"VND"}
```

là cùng kiểu với schema minh họa, còn:

```json
{"amount":299000,"currency":"VND"}
```

không khớp **kiểu** `amount`. Một ví dụ sai có thể khiến consumer copy vào code và tưởng API chấp nhận number; schema và examples cần được kiểm cùng nhau.

### 14.4. Không chỉ kiểm file, phải kiểm response thật

Một API có thể mô tả `401` với `application/problem+json` nhưng gateway trả HTML `401`; hoặc API có `201` và `Location` trong docs nhưng runtime quên header. Cần smoke/contract tests qua đúng gateway/proxy, không chỉ unit test trong service.

## 15. Tái sử dụng giữa nhiều API và nhiều nhóm

Khi một tổ chức có nhiều API, có thể có thư viện `Problem`, `Money`, `PageInfo` và security scheme chung. Nhưng chia sẻ **một file mutable trên main branch** có thể gây thay đổi dây chuyền.

### 15.1. Chọn thành phần có nghĩa thật sự dùng chung

Nên xem xét chia sẻ:

- Primitive có semantics thống nhất: `Money` theo policy tiền tệ, `ErrorCode` namespace chung.
- Envelope quy ước: `Problem` và pagination metadata khi các API thật sự dùng cùng contract.
- Security scheme tích hợp với một identity provider có contract và scopes rõ.
- Header trace/request ID/ratelimit được định nghĩa nhất quán.

Không nên dùng chung chỉ vì tên giống:

- `Customer` nội bộ của CRM và `Customer` công khai của Billing.
- `status` của payment với `status` của order.
- Error `CONFLICT` có cách retry khác nhau.
- Schema `User` chứa PII trong endpoint chỉ cần hiển thị tên.

### 15.2. Pin version của shared components

Khi resolve `$ref` ngoài file hoặc dùng package sinh schema:

- Gắn **version hoặc immutable artifact** của shared contracts.
- Kiểm release notes và diff trước khi nâng dependency.
- Không để publish hôm nay resolve cùng URI nhưng nhận schema khác ngày mai không kiểm soát.
- Đảm bảo codegen và documentation portal dùng **cùng bộ version**.
- Xác định owner duyệt breaking changes.

Version của **shared schema package** và **API public version** là hai khái niệm khác nhau; nâng package nội bộ không được ngầm thay wire contract đã cam kết với consumer.

### 15.3. Đừng tạo “component thư viện” không ai hiểu

Một `CommonObject` có 60 field optional và được nhúng vào mọi endpoint thường làm tài liệu **kém chính xác**:

- Không biết field nào thật sự trả.
- Consumer/SDK phải xử lý quá nhiều null.
- Security review khó phân loại field nhạy cảm.
- Schema diff không nhận diện rõ thay đổi ở từng operation.

Tốt hơn: component nhỏ có ngữ nghĩa rõ, composition vừa đủ, và **schema endpoint-specific** thể hiện đúng data contract.

## 16. Bảo mật của chính tài liệu và công cụ xử lý đặc tả

Tệp OpenAPI có thể được đưa vào documentation portal, code generator, mock server và CI. Nó trở thành **dữ liệu đầu vào của nhiều công cụ**, nên cũng cần quản trị rủi ro.

### 16.1. Không nhúng secret hoặc dữ liệu nhạy cảm thật

Đặc tả thường chứa:

- `servers.url` của môi trường nội bộ.
- `tokenUrl`/OIDC discovery URL.
- Examples có body dữ liệu khách hàng.
- Mô tả lỗi có thể lộ topology hạ tầng.
- External `$ref` tới các URI riêng.

Không phải mọi thông tin này đều là secret, nhưng **quyền xem tài liệu phải phù hợp môi trường**. Public docs nên dùng hostname/documentation đã được duyệt, fake data và tránh public hóa endpoint nội bộ chưa được phép.

### 16.2. External references phải được xử lý có giới hạn tin cậy

Khi build pipeline nhận một đặc tả do bên thứ ba gửi, không để công cụ tự do resolve mọi `$ref` qua mạng hoặc đọc mọi file cục bộ mà không có sandbox/policy. Cần giới hạn scheme/host/path, kiểm quyền network, giới hạn dung lượng/độ sâu để chống SSRF, file disclosure hoặc DoS qua reference graph.

Đây là **rủi ro xử lý tài liệu**, độc lập với `securitySchemes` dùng để bảo vệ API runtime.

### 16.3. Từ đặc tả đến gateway policy cần review

Một số hệ thống có thể sinh gateway rules, mock responses hoặc client SDK từ OpenAPI. Nếu người viết đổi:

```yaml
security:
  - bearerAuth: []
```

thành:

```yaml
security: []
```

ở operation, các hệ thống **tự động hóa dựa trên đặc tả** có thể thay đổi cấu hình bảo vệ route. Không nên xem OpenAPI như file chỉ để đọc: mỗi change có thể cần security review, approval và test access ngoài tài liệu.

## 17. Thay đổi phiên bản OpenAPI và khả năng tương thích của tooling

OpenAPI 3.0 và 3.1 có nhiều điểm gần nhau nhưng không hoàn toàn tương đương. Khi một tổ chức đang có tool dùng 3.0, không nên chỉ đổi dòng `openapi: 3.0.3` thành `openapi: 3.1.0` rồi kỳ vọng mọi validator/codegen hoạt động giống nhau.

### 17.1. Một số khác biệt cần biết

| Chủ đề | OpenAPI 3.0.x | OpenAPI 3.1 |
| --- | --- | --- |
| Schema Object | Bộ keyword dựa trên tập con/biến thể JSON Schema, có khác biệt | Theo JSON Schema 2020-12 với dialect OAS mặc định và khả năng tương thích rộng hơn |
| Nullable | `nullable: true` khi phối hợp type phù hợp | Dùng JSON Schema union, ví dụ `type: [string, "null"]` |
| Schema Object `$ref` | Các pattern sibling có thể bị bỏ qua tùy ngữ cảnh/tool | Semantics JSON Schema hiện đại cho Schema Object |
| Security Schemes | HTTP/OAuth2/API key/OpenID Connect | Các loại tương tự và có hỗ trợ `mutualTLS` |
| `webhooks` cấp root | Không có keyword cấp root tương ứng theo cấu trúc 3.0 | Có thể mô tả webhook paths trong OpenAPI 3.1 |

**Không suy rằng tool chấp nhận OpenAPI 3.1 thì tự hiểu mọi đặc điểm JSON Schema 2020-12**. Cần test thực tế với `type` union, `unevaluatedProperties`, `oneOf`, external references và cách sinh SDK.

### 17.2. Đặt `$ref` ở đúng loại object

Khi `$ref` nằm trong Schema Object của OpenAPI 3.1, validator nên xử lý theo JSON Schema dialect đã chọn. Khi `$ref` là **Reference Object** thay thế Response Object, Parameter Object hoặc Request Body Object, chỉ có những field sibling được đặc tả Reference Object cho phép có nghĩa; đừng kỳ vọng thêm `content` để override một response đã tham chiếu.

Sai kỳ vọng:

```yaml
responses:
  "200":
    $ref: "#/components/responses/OrderRead"
    content:
      application/xml:
        schema: {type: object}
```

Người viết có thể nghĩ `content` override component `OrderRead`, nhưng đó **không phải cách override response bằng Reference Object**. Nếu cần XML, định nghĩa Response Object hỗ trợ cả media type, tạo component mới hoặc viết response trực tiếp; không dựa vào một sibling `content` bị bỏ qua.

### 17.3. Shared error response không được làm sai status/body

Một base `Problem` có thể được sử dụng cho `400`, `401`, `403`, `409`, `422` và `429`, nhưng:

- `status` bên trong Problem Details khi được gửi phải nhất quán với HTTP status thực tế theo semantics tương ứng.
- Error `type` và `code` nên diễn tả lỗi cụ thể.
- HTTP headers như `WWW-Authenticate` hoặc `Retry-After` cần được đặt ở response phù hợp.
- `204` và `304` không nên được gắn body lỗi chung.

Không viết một `ErrorResponse` rồi tham chiếu nó vào mọi `4xx` mà không phân tích behavior.

### 17.4. Công bố “một nguồn định nghĩa” không đồng nghĩa chỉ một file

Có thể chia nhiều source files và bundle thành một OpenAPI document dùng cho release. Điều quan trọng:

```text
Sources đã review + versions được pin
    -> resolve $ref
    -> validate/schema lint/examples
    -> generate SDK/docs/tests
    -> publish immutable contract artifact
```

Nếu docs portal dùng một bundle, còn codegen của đối tác dùng bản source cũ hoặc resolve dependency mới hơn, **tính nhất quán đã mất**. Nên công bố một version artifact có checksum/identifier rõ và lịch sử thay đổi.

## 18. Quy trình thực hành để chọn mức tái sử dụng phù hợp

Khi nhìn thấy hai đoạn YAML giống nhau, không nên tạo component ngay. Hãy đi qua quy trình:

1. **Xác định semantics:** hai thành phần có nghĩa gì, được dùng ở request hay response, có cùng ownership không?
2. **So behavior runtime:** hai endpoint thực sự trả cùng status, headers, media type, schema và error code không?
3. **Đánh giá ranh giới bảo mật:** có cùng scope và field visibility không? Nếu không, tách.
4. **Chọn mức trừu tượng:** tái sử dụng primitive/schema, response, parameter hay scheme phù hợp thay vì copy mọi thứ.
5. **Đặt tên ổn định:** phản ánh nghĩa, ví dụ `OrderRead` chứ không phải `Response200`.
6. **Thêm reference:** khai báo một component ở `components` và dùng `$ref` đúng loại object; với security, dùng requirement thay vì `$ref`.
7. **Kiểm thay đổi mở rộng:** tăng/giảm ràng buộc ở component sẽ ảnh hưởng bao nhiêu operations?
8. **Lint và test:** resolve refs, kiểm example, SDK, auth runtime và consumer contracts.
9. **Publish/version:** bảo đảm docs, codegen và mock server dùng cùng contract artifact.
10. **Theo dõi drift:** khi runtime hoặc schema thay đổi, chạy lại kiểm chứng thay vì chỉnh riêng một trang docs.

### 18.1. Sơ đồ quyết định nhanh

```mermaid
flowchart TD
    A["Hai đoạn định nghĩa giống nhau"]
    B{"Cùng semantics và chủ sở hữu?"}
    C{"Cùng HTTP response<br/>status/header/body?"}
    D["Tái sử dụng schema/primitive"]
    E["Tái sử dụng Response Object"]
    F["Giữ riêng hoặc migrate có version"]
    G{"Security scheme giống<br/>nhưng scopes khác?"}
    H["Shared securityScheme<br/>requirement riêng từng operation"]
    I["Security profile riêng"]
    A --> B
    B -->|"Không"| F
    B -->|"Có"| C
    C -->|"Có"| E
    C -->|"Không"| D
    D --> G
    E --> G
    G -->|"Có"| H
    G -->|"Không"| I
```

Sơ đồ là gợi ý phân tích, không có nghĩa mọi shared schema bắt buộc có shared security scheme. Có những API chỉ tái sử dụng data schema, và những API chỉ tái sử dụng security scheme mà response nghiệp vụ hoàn toàn khác nhau.

### 18.2. Ví dụ chuỗi kiểm tra trước publish

Một pipeline theo tư duy:

```text
parse(source)
  -> validateOpenApiVersionAndStructure()
  -> resolveAllReferences()
  -> verifyComponentNamesAndTypes()
  -> checkSecurityPolicyPerOperation()
  -> validateExamplesAgainstSchemas()
  -> compareResolvedContractToPreviousRelease()
  -> executeProviderAndConsumerContractTests()
  -> securityReviewForCredential/permissionChanges()
  -> publishVersionedArtifact()
```

Đây là **pseudocode kiểm soát chất lượng** chứ không phải CLI của một công cụ cụ thể. Trong code thực tế, thường dùng kết hợp validator/linter, contract tests và security checks riêng.

### 18.3. Không để `security` của docs khác policy thực

Có ba trường hợp cần theo dõi:

| Tài liệu | Runtime | Rủi ro |
| --- | --- | --- |
| Yêu cầu bearer | Runtime công khai | **Lỗ hổng**: docs không bảo vệ được endpoint |
| Công khai `security: []` | Runtime yêu cầu bearer | **Đứt tích hợp**: client không biết phải gửi token |
| Yêu cầu `orders:read` | Runtime chỉ cần token bất kỳ | **Lỗ hổng phân quyền**: scope không được enforce |

Vì thế nên có **integration tests xác thực thực** cho từng route: thiếu token, token sai, thiếu scope, sai tenant và token đủ quyền. OpenAPI giúp định nghĩa kỳ vọng; test bảo đảm thực thi.

## 19. Ma trận kiểm thử tái sử dụng components và bảo mật

Khi viết test, cố định **OpenAPI release artifact**, mock/real server có quyền và token thử nghiệm, schema validator cùng phiên bản. Những test mang ID bên dưới là **đề xuất hợp đồng**, không phải kết quả đã chạy.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| REUSE-01 | `OrderRead` tham chiếu `Order` | Reference resolve đúng Schema Object |
| REUSE-02 | `Order` có property `total` tham chiếu `Money` | Property dùng chính xác kiểu/ràng buộc chung |
| REUSE-03 | `OrderItem` dùng `array.items.$ref` | Mỗi item được validate theo schema đích |
| REUSE-04 | `$ref` sai `components/schema` thay vì `schemas` | CI báo unresolved reference |
| REUSE-05 | `$ref` trỏ component không tồn tại | Build/lint bị chặn |
| REUSE-06 | `Response Object` bị nhầm thành `Schema Object` | CI báo sai loại target hoặc structure |
| REUSE-07 | External `$ref` bị thiếu file trong bundle | Publish thất bại, không tạo artifact thiếu dependency |
| REUSE-08 | External `$ref` trỏ URI ngoài allowlist | Build sandbox/policy không tải nguồn không tin cậy |
| REUSE-09 | Một shared `Money` đổi type amount | Schema diff liệt kê mọi endpoint bị ảnh hưởng |
| REUSE-10 | Đổi component name `Money` | Đánh giá impact codegen/SDK, không tự xem là cosmetic |
| REUSE-11 | `CreateOrderRequest` không có server-owned `id` | Caller không được mass-assign id qua request |
| REUSE-12 | `OrderResponse` có `id,status,createdAt` required | Runtime response đủ trường, đúng type |
| REUSE-13 | `note` required nhưng nullable | Missing bị từ chối, `null` được chấp nhận theo schema |
| REUSE-14 | Schema `allOf` có constraint mâu thuẫn | Test phát hiện instance không thể thỏa hoặc output sai |
| REUSE-15 | Dùng `oneOf` với hai nhánh cùng match | Validator phát hiện ambiguity/invalid instance |
| REUSE-16 | Dùng `additionalProperties: false` trong `allOf` | Test thấy đúng/hỏng theo JSON Schema semantics, không suy từ OOP |
| REUSE-17 | `201` tham chiếu `OrderCreated` | Có mô tả `Location` và body `Order` |
| REUSE-18 | `200` tham chiếu `OrderRead` | Body đúng schema mà không tự yêu cầu `Location` |
| REUSE-19 | `204` dùng `NoContent` | Không gửi representation body |
| REUSE-20 | `304` conditional request | Không nhét body JSON chỉ vì có shared response |
| REUSE-21 | `401` dùng `Unauthorized` | Body Problem Details và `WWW-Authenticate` theo policy |
| REUSE-22 | `403` dùng `Forbidden` | Không bị mô tả nhầm là chỉ thiếu token |
| REUSE-23 | `429` dùng `RateLimited` | `Retry-After` đúng dạng nếu server phát theo contract |
| REUSE-24 | Error Problem Details có `code` extension | Client xử lý code ổn định, không parse title |
| REUSE-25 | Operation có `security` áp dụng OAuth read scope | Thiếu scope bị từ chối ở runtime |
| REUSE-26 | `bearerAuth` được khai báo nhưng không có requirement | Lint phát hiện chỗ tưởng đã bảo vệ nhưng thực ra chưa áp |
| REUSE-27 | `security: [{bearerAuth: []}]` | Endpoint đòi bearer, không phải public |
| REUSE-28 | `security: []` ở operation | Override root; kiểm endpoint thuộc public allowlist |
| REUSE-29 | `security: [{}]` | Phương án không credential được hiểu đúng, không là bearer-only |
| REUSE-30 | Security array chứa hai requirement objects | Logic OR được hiểu đúng |
| REUSE-31 | Một requirement object có hai scheme keys | Logic AND được hiểu đúng |
| REUSE-32 | `ordersOAuth: [orders:read, inventory:read]` | Cần cả hai scopes nếu chọn requirement này |
| REUSE-33 | Two requirements có `orders:read` hoặc `orders:admin` | Các lựa chọn OR được khai báo và hỗ trợ bởi auth server |
| REUSE-34 | Root security bearer, operation security OAuth | Operation **override**, không tự cộng hai yêu cầu |
| REUSE-35 | Client gửi bearer token sai audience | Runtime từ chối dù chữ ký token hợp lệ |
| REUSE-36 | API key của tenant A đọc order tenant B | Bị chặn bởi object-level authorization |
| REUSE-37 | API key đưa vào query dù scheme định nghĩa header | Không coi query value là credential hợp lệ |
| REUSE-38 | `bearerFormat: JWT` trên docs | Không thay việc kiểm chữ ký, issuer, audience và thời hạn |
| REUSE-39 | OpenID Connect dùng ID token sai mục đích cho API | Chỉ token được contract cho phép mới được chấp nhận |
| REUSE-40 | `type: mutualTLS` nhưng gateway không xác minh certificate | Security test phát hiện thiếu enforcement |
| REUSE-41 | Response `application/problem+json` thực tế thành HTML ở gateway | Contract test qua gateway phát hiện drift |
| REUSE-42 | Example amount là số nhưng Money schema yêu cầu string | Example validation thất bại |
| REUSE-43 | RequestBody `required: true` nhưng JSON thiếu field required | Test phân biệt hai tầng required |
| REUSE-44 | Parameter `PageLimit` được reuse trên hai routes | Cùng giới hạn min/max/default được mô tả đúng |
| REUSE-45 | `$ref` ở response kèm sibling `content` để override | Lint/review phát hiện pattern không hợp semantics |
| REUSE-46 | Dữ liệu nhạy cảm xuất hiện trong example/URI | Security scan/review xử lý, không publish secret |
| REUSE-47 | Shared component nâng version nhưng API vẫn dùng cũ | Pipeline pin artifact, không tự thay contract |
| REUSE-48 | `OpenAPI 3.0` tool parse schema `type: [string,"null"]` của 3.1 | Compatibility test phát hiện không được hỗ trợ nếu tool cũ không hiểu |
| REUSE-49 | Backend trả `201` nhưng thiếu `Location` mà docs đã hứa | Provider contract test phát hiện |
| REUSE-50 | Lint báo “valid OpenAPI” nhưng route không kiểm tenant | Security test bắt lỗi; lint không được xem là đủ |
| REUSE-51 | Đổi API security requirement từ bearer sang API key | Diff/phê duyệt ghi nhận thay đổi ảnh hưởng client |
| REUSE-52 | Một response error dùng chung nhưng code khác theo nghiệp vụ | Body/error code thực khớp mô tả từng operation |
| REUSE-53 | Security op-level bị xóa vô ý khi refactor | Test xác minh effective security policy không đổi |
| REUSE-54 | Cache biến thể JSON/protobuf hoặc quyền khác nhau | Không trả nhầm representation hoặc tenant |
| REUSE-55 | Schema source và published bundle khác version | CI kiểm checksum/version, chặn publish không nhất quán |

### 19.1. Acceptance criteria dạng Given–When–Then

```text
AC-REUSE-01: Shared schema được resolve nhất quán
Given Money được khai báo tại components.schemas.Money
And   Order.total và OrderCreated body tham chiếu tới Order/Money
When  công cụ resolve toàn bộ $ref trong OpenAPI
Then  mọi reference trỏ đúng target tồn tại
And   Order.total.amount có kiểu string theo shared Money schema
And   ví dụ response dùng amount dạng string

AC-REUSE-02: Response Object có đúng semantics
Given GET order dùng OrderRead và POST create dùng OrderCreated
When  server thực thi các operation thành công
Then  GET có 200 với body Order theo schema
And   POST có 201 với Location và body Order theo contract
And   không áp nhầm header/semantics tạo resource lên GET

AC-REUSE-03: Security requirement OR và AND
Given hai Security Requirement Objects được khai báo trong một mảng
When  công cụ/consumer đọc security
Then  các object được hiểu là lựa chọn OR
And   nhiều schemes trong cùng một object được hiểu là AND
And   runtime phải thực thi policy tương ứng

AC-REUSE-04: Operation override không làm lộ endpoint
Given root security yêu cầu bearerAuth
And   POST /v1/orders yêu cầu ordersOAuth với orders:write
When  operation áp dụng security riêng
Then  effective requirement là ordersOAuth: [orders:write]
And   không tự cộng bearerAuth từ root
And   test thiếu/thiếu scope/sai tenant đều đúng policy

AC-REUSE-05: Không cho public do copy-paste
Given một endpoint có dữ liệu đơn hàng nhạy cảm
When  người sửa đặc tả vô tình đặt security: []
Then  lint/security review phát hiện endpoint ngoài public allowlist
And   release không được phê duyệt nếu runtime/policy không cho phép public

AC-REUSE-06: Hợp đồng lỗi chung nhưng vẫn đúng tình huống
Given API có shared Problem schema và Unauthorized response
When  client gửi request thiếu credential hợp lệ
Then  server trả 401 với WWW-Authenticate phù hợp
And   body ứng với application/problem+json đúng schema
And   không lộ token, secret hay chi tiết nội bộ

AC-REUSE-07: Refactor không đổi hợp đồng ngoài ý muốn
Given ba operation trước đây có schema/response/security riêng
When  đội phát triển chuyển sang components và $ref
Then  resolved contract trước/sau giữ cùng behavior dự kiến
And   provider và consumer contract tests vẫn đạt
And   mọi thay đổi security/error khác biệt được review riêng

AC-REUSE-08: Component thay đổi phải xét toàn bộ consumers
Given Money được 15 operation tham chiếu trực tiếp/gián tiếp
When  tác giả đổi Money.amount từ string sang number
Then  dependency analysis xác định đầy đủ operations bị ảnh hưởng
And   schema diff báo breaking candidates
And   release yêu cầu migration/versioning hoặc giữ contract cũ

AC-REUSE-09: Public docs không chứa credential thật
Given OpenAPI có securitySchemes và request examples
When  tài liệu được đưa qua CI và review trước publish
Then  examples chỉ chứa placeholder hoặc credential sandbox được phê duyệt
And   token/private key/PII thực không được công bố
And   credential lộ nếu có phải được thu hồi theo quy trình

AC-REUSE-10: Đặc tả phát hành là một artifact nhất quán
Given nguồn OpenAPI dùng nhiều shared schema files
When  CI bundle và publish version 1.0.0
Then  mọi external reference đã được resolve theo dependency version cố định
And   docs và SDK generation dùng cùng artifact
And   thay đổi nguồn sau publish không sửa ngầm version đã phát hành
```

### 19.2. Nên quan sát gì ở contract tests?

Test **không chỉ kiểm câu văn của OpenAPI**. Cần thu được:

- HTTP method/path/status, response headers, media type và body thực tế.
- Schema validation của request và response, gồm biên `required/null/enum/number`.
- Scope thực sự được yêu cầu và quyền với object/tenant.
- Đường đi lỗi qua gateway/load balancer: `401`, `403`, `404`, `429`.
- Codegen output và behavior của SDK/consumer cũ.
- Kết quả khi gọi nhiều lần/đồng thời và vấn đề idempotency, nếu operation có side effect.
- Khả năng resolve reference và phát hành bundle độc lập.

Một test chỉ assert `HTTP 200` không chứng minh response có đủ field, không lộ dữ liệu và được bảo vệ đúng scheme.

## 20. Tình huống thực hành và hướng giải

### Tình huống A — “Có bearerAuth trong components nên mọi route đã an toàn”

Nhóm tài liệu định nghĩa:

```yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
```

nhưng không đặt `security` ở root hoặc operation. Nhóm tin rằng generator sẽ tự yêu cầu token.

**Hướng giải:** Scheme chỉ khai báo cơ chế. Cần `security: [{bearerAuth: []}]` ở nơi muốn áp; sau đó kiểm runtime xác thực/ủy quyền. Đừng tự suy security từ việc component tồn tại.

### Tình huống B — “Hai dấu gạch đầu dòng nghĩa là cần cả hai token”

Một endpoint có:

```yaml
security:
  - bearerAuth: []
  - partnerApiKey: []
```

Tác giả nghĩ consumer phải gửi cả bearer token và API key.

**Hướng giải:** Hai phần tử của mảng là **OR**. Nếu thực sự cần đồng thời, viết một requirement object chứa cả hai keys; xác minh policy như vậy là chủ ý và runtime thực thi đúng.

### Tình huống C — “Rỗng trong bearerAuth nghĩa là public”

Một người review thấy `bearerAuth: []` và muốn xóa authentication middleware vì “scope list rỗng”.

**Hướng giải:** Mảng rỗng ở đây là danh sách scope, không có nghĩa không cần bearer credential. Public override là `security: []`; đừng nhập nhằng chúng, đặc biệt nếu có tự động hóa gateway.

### Tình huống D — “Thêm security ở operation để bổ sung root”

Root yêu cầu bearer, còn một operation thêm `ordersOAuth: [orders:write]`; tác giả kỳ vọng server yêu cầu **cả hai**.

**Hướng giải:** Operation-level `security` **override** root. Nếu cần AND, khai báo cả schemes trong cùng một requirement object. Nếu chỉ muốn OAuth write, giữ requirement override như vậy và bảo đảm docs/runtime thống nhất.

### Tình huống E — “Gom mọi response 200 thành một component”

`GET /orders` trả danh sách, `GET /orders/{id}` trả một object, `GET /health` trả thông tin sức khỏe. Team định tạo `Generic200` có `type: object` cho tất cả.

**Hướng giải:** Khác response schema và semantics. Dùng `OrderList`/`OrderRead`/`HealthRead` riêng; tái sử dụng `Problem`, `PageInfo` hoặc `Money` khi có nghĩa thực sự chung. Một schema quá rộng làm mất giá trị validation/codegen.

### Tình huống F — “Dùng chung Response 401 nhưng gateway trả HTML”

OpenAPI mô tả `application/problem+json`, còn gateway khi thiếu token trả trang HTML.

**Hướng giải:** Tài liệu và runtime drift. Test qua gateway thật; chuẩn hóa lỗi gateway hoặc cập nhật contract có chủ đích. Không nghĩ việc chuyển sang `$ref` đã sửa behavior.

### Tình huống G — “Thay Money.amount ở một nơi rồi tất cả endpoint đổi”

Một đội chuyển `Money.amount` từ `string` sang `number` để tiện tính toán. Hai chục operation đang tham chiếu nó.

**Hướng giải:** Đây là thay đổi kiểu có khả năng breaking lan rộng. Lập dependency graph, test consumer/precision, giữ `Money` cũ và tạo `MoneyV2`/contract version khi cần; không làm toàn bộ consumer parse lại chỉ vì một nhóm muốn đơn giản hóa code.

### Tình huống H — “Dùng allOf như class extends có override”

Schema con có `additionalProperties: false`, nhưng các property mới được thêm ở nhánh `allOf` khác và validation thất bại.

**Hướng giải:** `allOf` là giao ràng buộc, không tự merge như OOP inheritance. Kiểm JSON Schema semantics, thiết kế composition khác hoặc dùng `unevaluatedProperties` nếu tool hỗ trợ và đã test. Không chữa bằng cách bỏ mọi giới hạn unknown fields tùy tiện.

### Tình huống I — “Phân biệt 401 và 403 không rõ”

Một client không có token nhận `403`, còn client có token thiếu scope nhận `401`; docs dùng một component `AuthError` chung không phân biệt.

**Hướng giải:** Định nghĩa rõ authentication challenge và quyền bị từ chối, tái sử dụng base `Problem` nếu body cùng shape, nhưng response/status/error codes phải phản ánh thực tế và chính sách thông tin. Client không nên retry vô hạn hoặc đổi credential để vượt quyền.

### Tình huống J — “Cùng API key nhưng khác tenant vẫn đọc được đơn”

OpenAPI dùng `partnerApiKey` chuẩn, nhưng backend chỉ kiểm key còn hiệu lực mà không kiểm tenant sở hữu `orderId`.

**Hướng giải:** Đây là lỗi object-level authorization. Security scheme không thể thay kiểm tra resource-level. Kiểm caller identity, tenant và quyền tại mọi operation; bổ sung test chéo tenant.

### Tình huống K — “Dùng chung một schema cho request và response”

`Order` có `id,status,createdAt,total`. Team dùng cùng schema cho `POST` tạo đơn khiến caller có thể gửi `status=confirmed`.

**Hướng giải:** Tách `CreateOrderRequest` và `OrderResponse`. Chỉ tái sử dụng sub-schemas thật sự chung, đặc biệt field đọc/ghi và permissions có thể khác.

### Tình huống L — “External $ref chạy trên máy dev nhưng docs portal lỗi”

Đặc tả tham chiếu `./schemas/order.yaml` nhưng khi xuất chỉ upload file OpenAPI chính.

**Hướng giải:** Resolve/bundle references trước publish, pin dependency versions, kiểm standalone artifact và link docs. Không dựa vào cấu trúc thư mục riêng của tác giả tài liệu.

### Tình huống M — “Thêm field XML vào bên cạnh $ref response”

Operation có `$ref` tới `OrderRead` rồi thêm sibling `content` để override và kỳ vọng có XML.

**Hướng giải:** Không override Response Object bằng cách ấy. Định nghĩa Response Object cụ thể hỗ trợ XML hoặc tạo component mới; validator/linter cần phát hiện pattern sai trước publish.

### Tình huống N — “Ví dụ dùng tiền thật và access token thật”

Một người copy request production vào trang OpenAPI public cho dễ thử.

**Hướng giải:** Dùng dữ liệu/credential giả, không giữ token/PII trong spec. Nếu đã phát hành secret, thu hồi/xoay khóa và xử lý sự cố theo policy; chỉ xóa commit mới không đủ.

### Tình huống O — “Sửa component chung tưởng là thay đổi không ảnh hưởng”

`Problem` vốn cho phép `code` optional, giờ đổi thành required trong response của mọi endpoint, nhưng một số gateway lỗi sớm vẫn chưa có code.

**Hướng giải:** Kiểm mọi producer và consumer của shared schema, xem request/response thực, thêm adapter hoặc version; không siết validation chỉ trong docs khiến runtime response vi phạm.

## 21. Checklist thiết kế components và tái sử dụng hợp đồng

1. **Ngữ nghĩa chung:** hai phần định nghĩa có thực sự cùng nghĩa và cùng owner không?
2. **Đúng loại:** cần Schema Object, Response Object, Parameter, Request Body hay Security Scheme?
3. **Tên ổn định:** tên component phản ánh nghiệp vụ, không chỉ tên status/codegen?
4. **`$ref` chính xác:** URI/JSON Pointer resolve được và target đúng loại?
5. **External references:** dependency paths, host allowlist và versions được pin?
6. **Schema shape:** `required`, null, default, enums, numbers, precision và formats được mô tả rõ?
7. **Request/response separation:** input không cho phép mass-assign field server-owned?
8. **Composition:** `allOf`/`oneOf`/`anyOf` được chọn theo semantics và đã test?
9. **Closed schema:** `additionalProperties`/`unevaluatedProperties` có hành vi mong muốn?
10. **Response body:** `200`/`201`/`202`/`204`/`304` có semantics và body phù hợp?
11. **Headers:** `Location`, `WWW-Authenticate`, `Retry-After`, `ETag` được khai báo đúng nơi?
12. **Problem Details:** lỗi chung có type/code ổn định, không che sự khác biệt nghiệp vụ?
13. **Security schemes:** bearer/API key/OAuth2/OIDC/mTLS được dùng đúng loại và credential location?
14. **Security requirements:** OR giữa objects, AND trong một object và scopes được hiểu đúng?
15. **Override:** operation `security` thay root policy có được review đầy đủ?
16. **Public endpoints:** `security: []`/`[{}]` chỉ dùng khi đã phê duyệt truy cập không credential?
17. **Authn/authz:** runtime kiểm token, scopes, object ownership và tenant ở mọi request?
18. **Credential hygiene:** không có secret/PII thật trong examples, logs, docs hoặc bundled specs?
19. **Compatibility:** thay component có dependency map và schema diff request/response?
20. **Tooling:** OpenAPI version, JSON Schema dialect, generator, linter và bundler tương thích?
21. **Examples:** ví dụ đúng schema, syntax, status và dữ liệu giả?
22. **Runtime contract:** provider/gateway thật trả đúng media type, headers, body và error code?
23. **Consumer tests:** SDK cũ/mới, parser strict, unknown fields và error handling đã được kiểm?
24. **Release artifact:** docs/codegen/mock/tests dùng cùng version OpenAPI được publish?
25. **Theo dõi drift:** có owner, CI gates, security review và lộ trình deprecation cho shared components?

## Ghi nhớ

**Tái sử dụng trong OpenAPI là tái sử dụng *ý nghĩa của hợp đồng*, không chỉ tái sử dụng YAML.** `components.schemas` giúp các endpoint dùng chung dữ liệu có shape và ràng buộc nhất quán; `components.responses` dùng lại những HTTP response thật sự có cùng status-specific semantics, headers và media type; `components.securitySchemes` định nghĩa cơ chế credential, còn `security` quyết định nơi áp dụng và logic OR/AND/scopes.

Hãy dùng `$ref` đúng loại object, tách request và response khi quyền/field khác nhau, tránh ép mọi operation vào một generic schema. Khi shared component thay đổi, cần xác định **toàn bộ tác động lan truyền**, kiểm OpenAPI/JSON Schema version, validate examples, thử provider/consumer contracts và đối chiếu runtime authorization qua gateway. Một đặc tả tốt phải giúp người tích hợp biết **gửi dữ liệu gì, nhận response nào, cần credential/quyền gì và lỗi nào có thể xảy ra** — đồng thời vẫn cho phép API tiến hóa có kiểm soát **mà không vô tình đổi nghĩa dữ liệu hoặc mở lỗ hổng bảo mật**.
