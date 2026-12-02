# Mô tả path, operation, parameter, request và response bằng OpenAPI

## 1. Từ một API đang chạy đến một hợp đồng có thể đọc và kiểm chứng

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, người học xây dựng tư duy **API là hợp đồng giao tiếp giữa các hệ thống**: từ request–response, dữ liệu và HTTP đến lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Để hợp đồng ấy không chỉ nằm trong code hoặc lời truyền miệng, cần mô tả nó ở dạng có cấu trúc.

**OpenAPI Specification (OAS)** là một cách tiêu chuẩn hóa bản mô tả giao diện HTTP API. Một tài liệu OpenAPI có thể cho người tích hợp biết:

- API có **đường dẫn (path)** nào và dùng phương thức HTTP nào?
- Một **operation** nhằm thực hiện việc gì, có tên định danh ra sao?
- Người gọi gửi **path/query/header/cookie parameters** ở vị trí và định dạng nào?
- Request có **body** không, nhận media type gì và phải đúng schema nào?
- Server có thể trả những **HTTP status**, response body, response headers nào?
- Endpoint nào cần xác thực và security scheme được mô tả thế nào?
- Các schema, parameters và responses nào có thể dùng lại qua **components**?

Ví dụ một API tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: order-ORD-81-create

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Một câu “POST /v1/orders tạo đơn” là chưa đủ. Consumer còn cần biết **customerId có bắt buộc không, quantity nhỏ nhất là mấy, đơn được tạo có ID nào, response 201 hay 202, Location trỏ về đâu, retry có tạo trùng không và lỗi trả ở định dạng nào**.

OpenAPI giúp đưa các câu trả lời **có thể máy đọc** vào tài liệu, nhưng **không tự bảo đảm server triển khai đúng**. Đặc tả phải được nối với kiểm thử, validation và quy trình đồng bộ tài liệu–runtime.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Nhận diện cây cấu trúc OpenAPI: `openapi`, `info`, `servers`, `paths`, `components`.
2. Mô tả **path template** và operation cho GET, POST, PUT, PATCH, DELETE.
3. Định nghĩa và phân biệt **path/query/header/cookie parameters**.
4. Viết `requestBody`, `content`, `schema` và các ví dụ hợp lệ.
5. Mô tả **response status, body, media type, response headers** và lỗi theo Problem Details.
6. Tái sử dụng models/parameters/responses qua `$ref` mà vẫn giữ semantics rõ.
7. Tài liệu hóa **authentication, pagination, concurrency, idempotency và async operation** đúng vị trí.
8. Kiểm tra đặc tả bằng validator, review hướng consumer và contract tests.

## 2. Bản đồ cấu trúc của một tài liệu OpenAPI

Một OpenAPI document có các khối chính:

~~~mermaid
flowchart TD
    A["OpenAPI document"] --> B["openapi / info"]
    A --> C["servers"]
    A --> D["paths"]
    A --> E["components"]
    A --> F["security / tags"]
    D --> G["Path Item"]
    G --> H["GET / POST / PUT / PATCH / DELETE..."]
    H --> I["parameters"]
    H --> J["requestBody"]
    H --> K["responses"]
    E --> L["schemas"]
    E --> M["parameters / responses"]
    E --> N["securitySchemes"]
~~~

### 2.1. Tài liệu tối thiểu

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths: {}
~~~

Đây là **skeleton hợp lệ về cấu trúc lõi** nhưng chưa mô tả endpoint nào. Một API sẵn sàng tích hợp cần nhiều thông tin hơn.

Ý nghĩa:

- `openapi`: phiên bản **OpenAPI Specification** mà document tuân theo.
- `info.title`: tên API cho người đọc.
- `info.version`: phiên bản **document/API được tác giả công bố**, không phải HTTP protocol version và không bắt buộc bằng `openapi`.
- `paths`: tập các đường dẫn và operations.

**`openapi: 3.1.0` khác `info.version: 1.0.0`.** Một mô tả API phiên bản v2 vẫn có thể dùng OpenAPI 3.1.

### 2.2. Các thành phần và câu hỏi chúng trả lời

| Khối | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `info` | API là gì, phiên bản nào? | `title: Orders API` |
| `servers` | Base URL ở đâu? | `https://api.example.com` |
| `paths` | Có tài nguyên và URI template nào? | `/v1/orders/{orderId}` |
| Operation | Dùng method gì, mục đích gì? | `get:`, `post:` |
| `parameters` | Giá trị nằm ở URI/query/header/cookie? | `orderId`, `limit` |
| `requestBody` | Body có cấu trúc gì? | JSON tạo đơn |
| `responses` | Trả status/header/body nào? | `200`, `201`, `400`, `404` |
| `components.schemas` | Models nào dùng lại? | `Order`, `CreateOrderRequest` |
| `components.securitySchemes` | Hình thức xác thực nào? | HTTP bearer |
| `security` | Operation cần cơ chế xác thực nào? | `bearerAuth: []` |

OpenAPI là **bản mô tả giao diện**, không phải file cấu hình để tự tạo database, triển khai API gateway hoặc cấp quyền thật.

### 2.3. Chọn OpenAPI 3.1 làm trục ví dụ

Bài này dùng **OpenAPI 3.1.x** để mô tả schema theo mô hình JSON Schema hiện đại, đặc biệt khi cần giá trị `null`:

~~~yaml
deliveryNote:
  type: [string, "null"]
~~~

Nếu nhóm đang dùng OpenAPI 3.0.x, cách thể hiện nullable và một số quy tắc schema khác; cần điều chỉnh theo **phiên bản OAS và toolchain** thật, không chỉ copy YAML.

## 3. Khai báo thông tin API và base server

### 3.1. `info` dành cho người tích hợp

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: >
    HTTP API phục vụ tạo, tra cứu và cập nhật đơn hàng.
    Các thao tác ghi cần tuân thủ authorization và quy tắc
    concurrency/idempotency đã được mô tả cho từng operation.
  contact:
    name: API Integration Team
    url: https://developer.example.com/support
  license:
    name: Example Documentation License
    url: https://developer.example.com/license
servers:
  - url: https://api.example.com
    description: Production API
  - url: https://sandbox-api.example.com
    description: Sandbox API
paths: {}
~~~

Các domain `example.com` trong bài chỉ là **địa chỉ minh họa**, không phải endpoint đang hoạt động.

### 3.2. Server URL và path ghép thế nào?

Với:

~~~yaml
servers:
  - url: https://api.example.com
paths:
  /v1/orders:
    get:
      responses:
        '200':
          description: Collection returned
~~~

Target URI là:

~~~text
https://api.example.com/v1/orders
~~~

Không đưa domain đầy đủ vào key của `paths` như:

~~~yaml
paths:
  https://api.example.com/v1/orders:  # Không phải cách mô tả thông thường
~~~

`paths` chứa **đường dẫn tương đối theo server URL**, bắt đầu bằng dấu `/`. Server URL có thể chứa base path; phải kiểm tra việc ghép để tránh `/v1/v1/...` hoặc thiếu slash.

### 3.3. Server ở nhiều cấp

OpenAPI cho phép khai báo `servers` ở cấp document, path và operation theo mô hình tương ứng. Điều này hữu ích khi một operation dùng host khác, nhưng:

- Không lạm dụng để trộn nhiều API domain không liên quan trong một document khó đọc.
- Khi code generation, kiểm tra tool hỗ trợ operation-level servers đầy đủ.
- Bảo đảm các URL được công bố đúng môi trường và không lộ private internal hosts không dành cho consumer.

Thông thường nên bắt đầu từ **một base server rõ ràng**, chỉ dùng override khi cần.

## 4. `paths` và URI template: đặt đúng tài nguyên đích

### 4.1. Path Item là gì?

Trong OpenAPI, một key như `/v1/orders/{orderId}` được gọi là **path template**. Object bên dưới là **Path Item**, nơi đặt operations và các parameters có thể dùng chung.

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      summary: Get an order
      responses:
        '200':
          description: Order found
        '404':
          description: Order not found
    delete:
      summary: Delete an order when permitted
      responses:
        '204':
          description: Order deleted or no longer linked
~~~

Đoạn này minh họa hình dạng Path Item; **chưa hoàn chỉnh** vì path template `{orderId}` phải có parameter tương ứng `in: path` với `required: true`.

### 4.2. Path template là một phần đường dẫn

Hợp lệ và phổ biến:

~~~text
/v1/orders
/v1/orders/{orderId}
/v1/orders/{orderId}/items
/v1/orders/{orderId}/items/{itemId}
~~~

Không dùng query string trong key `paths`:

~~~yaml
paths:
  /v1/orders?status=paid:  # Sai ý tưởng: query phải mô tả bằng parameters
~~~

Thay vào đó, dùng:

~~~yaml
paths:
  /v1/orders:
    get:
      parameters:
        - name: status
          in: query
          schema:
            type: string
      responses:
        '200':
          description: Matching orders returned
~~~

### 4.3. Path template phải ánh xạ sang parameter

~~~yaml
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        description: Stable identifier of the order
        schema:
          type: string
          minLength: 1
    get:
      responses:
        '200':
          description: Order found
~~~

Các dấu ngoặc nhọn trong path template không phải code. Chúng biểu thị **biến đường dẫn** cần được thay bằng giá trị thực khi gọi API.

### 4.4. Tên tham số phải khớp chính xác

Nếu URI là:

~~~text
/v1/orders/{orderId}
~~~

thì phải khai báo parameter `name: orderId`, không phải `orderID` hoặc `id`.

Với `in: path`:

- `required` **bắt buộc là `true`**.
- Giá trị phải được serialize/percent-encode phù hợp khi tạo URI.
- Không dựa trên URL text để suy người gọi có quyền trên tài nguyên.
- Nếu identifier có ký tự đặc biệt, cần nêu định dạng và chính sách encoding.

### 4.5. Nhiều path templates có thể nhập nhằng

Ví dụ:

~~~text
/v1/orders/{orderId}
/v1/orders/me
~~~

Một literal path như `/v1/orders/me` cần được phân biệt khỏi placeholder `{orderId}`. OpenAPI có quy tắc matching ưu tiên đường dẫn cụ thể, nhưng **API gateway/framework đang triển khai vẫn phải route đúng**.

Tránh hai template khác nhau nhưng cùng dạng:

~~~text
/v1/orders/{orderId}
/v1/orders/{id}
~~~

vì chúng không thể được phân biệt một cách rõ ràng chỉ dựa trên URL.

## 5. Operation: method HTTP gắn với một Path Item

Trong một Path Item, mỗi property method như `get`, `post`, `put`, `patch` hoặc `delete` mô tả một **operation** cụ thể.

### 5.1. Cùng path, nhiều operation

~~~yaml
paths:
  /v1/orders:
    get:
      summary: List orders
      operationId: listOrders
      responses:
        '200':
          description: Collection returned
    post:
      summary: Create a new order
      operationId: createOrder
      responses:
        '201':
          description: Order created
~~~

GET và POST **chia sẻ path nhưng không chia sẻ ngữ nghĩa**:

- GET `/v1/orders`: đọc danh sách theo quy tắc lọc/phân trang.
- POST `/v1/orders`: yêu cầu tạo đơn mới.

Không gộp mọi HTTP method vào một câu “endpoint /orders” mà bỏ qua **operation semantics**.

### 5.2. Method và request body

| Method | Ý định thường thấy | Nơi dữ liệu chính thường nằm |
| --- | --- | --- |
| GET | Đọc collection/resource | Path/query, request headers |
| HEAD | Đọc metadata response | Path/query, request headers |
| POST | Tạo resource hoặc gửi command | `requestBody` thường có |
| PUT | Đặt/thay thế trạng thái tại URI | `requestBody` thường có |
| PATCH | Cập nhật một phần theo patch format | `requestBody` thường có |
| DELETE | Loại bỏ liên kết/tài nguyên theo semantics API | Path/headers, body không nên mặc định |

Với GET/HEAD/DELETE, **không nên tự thiết kế request body để truyền filter hoặc business command như thể mọi client/proxy đều hiểu**. HTTP và OpenAPI có những hạn chế/semantics riêng đối với body của một số method; các API tích hợp thông thường nên dùng path/query cho GET và operation POST rõ ràng cho command cần body.

### 5.3. Mô tả hành vi thay vì chỉ đổi tên method

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      summary: Retrieve an order
      description: >
        Returns the order visible to the authenticated caller.
        The caller must be authorized for this order and tenant.
      responses:
        '200':
          description: Order representation returned
        '404':
          description: Order not found or not visible
~~~

`summary` giúp người đọc quét nhanh. `description` giải thích điều kiện và ý nghĩa mà chỉ riêng HTTP method không thể diễn tả.

## 6. `operationId`, `summary`, `description` và `tags`

### 6.1. `operationId` là định danh duy nhất của operation trong tài liệu

~~~yaml
get:
  operationId: getOrder
  summary: Get order by ID
  description: Returns one order if the caller is authorized to read it.
  tags:
    - Orders
  responses:
    '200':
      description: Order returned
~~~

`operationId` thường được dùng để:

- Sinh tên hàm trong SDK.
- Tìm operation trong documentation.
- Liên kết contract tests và code.
- So sánh thay đổi giữa các phiên bản đặc tả.

Nó cần **duy nhất trong toàn OpenAPI document**. Tránh:

~~~text
GET /v1/orders      -> operationId: orders
POST /v1/orders     -> operationId: orders
~~~

Vì code generator hoặc tooling có thể tạo tên hàm trùng.

### 6.2. Đổi operationId có thể ảnh hưởng SDK

Nếu server vẫn giữ cùng HTTP URI/method nhưng đổi `operationId: getOrder` thành `findOrderById`, HTTP callers tự viết có thể không bị ảnh hưởng. Nhưng người dùng **SDK sinh lại từ OpenAPI** có thể bị đổi tên hàm công khai.

Vì vậy nên xem `operationId` là một phần của **tooling contract** khi có khách hàng phụ thuộc generated clients.

### 6.3. `tags` nhóm operations để dễ tìm

~~~yaml
tags:
  - name: Orders
    description: Order creation and retrieval
  - name: Order Operations
    description: Long-running order workflow operations
paths:
  /v1/orders:
    get:
      tags: [Orders]
      operationId: listOrders
      responses:
        '200':
          description: OK
~~~

Tags phục vụ **tổ chức tài liệu và tooling**, không tự đại diện cho authorization scope.

## 7. Parameters: bốn vị trí có thể khai báo

OpenAPI `Parameter Object` dùng hai trường đặc biệt:

~~~yaml
name: limit
in: query
~~~

`in` cho biết **vị trí**:

| `in` | Vị trí trong HTTP request | Ví dụ |
| --- | --- | --- |
| `path` | URI path template | `/orders/{orderId}` |
| `query` | Query string | `?limit=20` |
| `header` | HTTP request header | `If-Match: "order-v8"` |
| `cookie` | Cookie trong request | `session=...` |

### 7.1. Parameter không phải request body

Sai ý tưởng:

~~~yaml
parameters:
  - name: customerId
    in: body
~~~

OpenAPI 3.x **không có `in: body`** trong Parameter Object. JSON body phải được mô tả bằng `requestBody.content`.

### 7.2. `required` và vị trí

- Path parameter: `required: true` là bắt buộc.
- Query/header/cookie parameters: `required` mặc định `false` nếu không đặt.
- Nếu một query parameter quan trọng thực sự bắt buộc, đặt `required: true`.
- Nếu server còn có default khi parameter thiếu, mô tả rõ **hành vi runtime**, không chỉ schema annotation.

### 7.3. Parameter schema khác parameter content

Một Parameter Object có thể dùng `schema` hoặc `content` để mô tả giá trị, theo các điều kiện của OAS; **không dùng cả hai đồng thời trong cùng parameter**.

Với đa số ID, limit, status filter hoặc If-Match, `schema` là cách rõ ràng và tương thích tooling.

### 7.4. Đặt parameter ở Path Item hay operation?

Khi hai operations chia sẻ `{orderId}`:

~~~yaml
paths:
  /v1/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      responses:
        '200':
          description: Found
    patch:
      responses:
        '200':
          description: Updated
~~~

Path-level parameters áp dụng cho các operations dưới Path Item. Operation-level parameters có thể **override** một parameter ở path-level cùng cặp `(name, in)` nhưng không “xóa” một path-level parameter đã khai báo.

Không khai báo trùng `name + in` trong cùng danh sách parameter; cần tránh ambiguity cho tools.

## 8. Path parameter: ID rõ ràng, bắt buộc và không phải bằng chứng quyền

### 8.1. Ví dụ đầy đủ

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          description: Opaque order identifier, not a user name
          schema:
            type: string
            minLength: 1
            maxLength: 128
          example: ORD-81
      responses:
        '200':
          description: Order found
        '404':
          description: Order not found or not visible
~~~

### 8.2. Không gắn ý nghĩa bảo mật vào tên ID

Một ID có format `ORD-81` vẫn là **input do client chỉ định**. Server phải kiểm tra:

- Resource có tồn tại hay không.
- Resource thuộc tenant nào.
- Caller có quyền thực hiện operation trên resource không.
- Có cần tránh tiết lộ sự tồn tại của resource bằng response 404 không.

OpenAPI mô tả `orderId` có kiểu string; nó **không thực thi BOLA/tenant isolation** cho server.

### 8.3. Path vs query

Hướng thiết kế điển hình:

~~~text
GET /v1/orders/ORD-81    -> một tài nguyên xác định
GET /v1/orders?status=paid&limit=20 -> truy vấn collection
~~~

Không có quy tắc máy móc rằng mọi identifier phải ở path, nhưng URI structure và contract nên phản ánh **resource identity** so với **filter/pagination của collection**.

## 9. Query parameter: lọc, sắp xếp và phân trang

### 9.1. Mô tả một collection query

~~~yaml
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: List orders visible to the caller
      parameters:
        - name: status
          in: query
          required: false
          description: Filter orders by known status values
          schema:
            type: string
            enum: [created, processing, completed, cancelled]
        - name: limit
          in: query
          required: false
          description: Maximum number of items per page
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: cursor
          in: query
          required: false
          description: Opaque cursor from the previous page
          schema:
            type: string
      responses:
        '200':
          description: Orders returned
~~~

Ví dụ request:

~~~http
GET /v1/orders?status=processing&limit=20&cursor=eyJwYWdlIjoyfQ HTTP/1.1
Host: api.example.com
~~~

Các giá trị cursor chỉ là minh họa. **Không được coi client có thể decode, chỉnh hoặc tự tạo cursor** nếu hợp đồng quy định opaque cursor.

### 9.2. Query optional và default của server

`limit` không nằm trong `required` và có `default: 20`. Nhưng default trong JSON Schema **không tự bắt buộc server áp 20**; ứng dụng phải triển khai và kiểm thử.

Một hợp đồng nên nói rõ:

> Nếu `limit` bị bỏ qua, server dùng 20; giá trị lớn hơn 100 bị từ chối.

Nếu server chọn **clamp về 100** thay vì từ chối, đó là một hành vi khác cần mô tả, không tự suy từ `maximum: 100`.

### 9.3. Query filter không thay thế authorization

~~~http
GET /v1/orders?tenantId=TENANT-B HTTP/1.1
Authorization: Bearer <redacted>
~~~

Ngay cả khi `tenantId` là query parameter được tài liệu hóa, server phải kiểm tra quyền truy cập tenant; không được coi một filter do caller gửi là bằng chứng thuộc tenant đó.

### 9.4. Query có giá trị lặp hoặc array

Ví dụ:

~~~http
GET /v1/orders?status=created&status=processing HTTP/1.1
~~~

Có thể mô tả serialization:

~~~yaml
- name: status
  in: query
  style: form
  explode: true
  schema:
    type: array
    items:
      type: string
      enum: [created, processing, completed, cancelled]
~~~

Với `style: form` và `explode: true`, một array query parameter có thể serialize thành **nhiều key cùng tên**. Tài liệu phải thống nhất với behavior của server/framework và SDK.

## 10. Header parameter: metadata của request

### 10.1. If-Match cho cập nhật có điều kiện

~~~yaml
paths:
  /v1/orders/{orderId}:
    patch:
      operationId: patchOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: If-Match
          in: header
          required: true
          description: Strong entity tag of the representation to update
          schema:
            type: string
          example: '"order-v8"'
      responses:
        '200':
          description: Order updated
        '412':
          description: Precondition failed
~~~

Request:

~~~http
PATCH /v1/orders/ORD-81 HTTP/1.1
If-Match: "order-v8"
Content-Type: application/merge-patch+json

{"deliveryNote":"Giao buổi sáng"}
~~~

Nếu representation đã thay đổi, server có thể trả `412 Precondition Failed`. Điều này giải quyết **lost update**, không phải cơ chế chống retry POST trùng nói chung.

### 10.2. Không mô tả Authorization như header parameter thông thường

Sai ý tưởng cho bearer auth:

~~~yaml
parameters:
  - name: Authorization
    in: header
    schema:
      type: string
~~~

Với OpenAPI, cơ chế bearer/OAuth2/API key nên được mô tả bằng **`components.securitySchemes` và `security`**, không dùng một Parameter Object `Authorization` thường thay thế cho mô hình xác thực.

Các header chuẩn như `Accept`, `Content-Type` và `Authorization` có cách mô tả riêng trong OAS; khai báo chúng như header parameters có thể bị bỏ qua theo semantics OpenAPI.

### 10.3. Header idempotency của ứng dụng

~~~yaml
- name: Idempotency-Key
  in: header
  required: true
  description: >
    Stable key for retries of the same logical create-order operation.
    The key is scoped to the authenticated client and order-creation operation.
  schema:
    type: string
    minLength: 8
    maxLength: 255
  example: order-create-ORD-81-a1
~~~

**Chỉ mô tả tên/kiểu header chưa đủ**. Cần ghi rõ scope, retention, cách xử lý cùng key–khác payload, kết quả retry khi operation còn đang xử lý và có cho tra cứu result qua ID không.

Không log token hoặc giá trị bí mật vào examples. `Idempotency-Key` **không phải credential**, nhưng vẫn có thể chứa định danh nghiệp vụ cần kiểm soát logging.

## 11. Cookie parameter và giới hạn khi dùng cookie

Một Cookie parameter có thể được mô tả:

~~~yaml
parameters:
  - name: localePreference
    in: cookie
    required: false
    description: User-selected language preference
    schema:
      type: string
      enum: [vi, en]
~~~

Request HTTP có thể chứa:

~~~http
GET /v1/catalog HTTP/1.1
Cookie: localePreference=vi
~~~

Nhưng:

- Cookie chứa **session/authentication** không nên được mô tả như một string parameter thông thường rồi coi như đã giải quyết xác thực.
- Nếu cookie là một credential, dùng **security scheme** phù hợp, ví dụ API key `in: cookie` khi đó là cách xác thực thực tế của API.
- Cookie dễ bị tự động gửi theo bối cảnh browser; API dùng cookie-based authentication cần xem xét **CSRF và chính sách SameSite/Origin** theo threat model.
- Không ghi giá trị cookie phiên vào OpenAPI examples, logs hoặc diagnostic response.

### 11.1. Khi không nên dùng cookie parameter

Đối với machine-to-machine integration, query/header và bearer/client credential schemes thường dễ minh bạch hơn một preference cookie phụ thuộc browser state. Tuy nhiên việc chọn cơ chế phải dựa trên hệ sinh thái, không chỉ vì OpenAPI cho phép `in: cookie`.

## 12. Serialization: `style`, `explode` và định dạng thực tế trên wire

Một schema `type: array` chưa đủ để biết client nên truyền array **như thế nào trong URI**.

### 12.1. Các kiểu thường gặp

| Vị trí | Style thường dùng | Ví dụ ý tưởng |
| --- | --- | --- |
| Path | `simple` | `/orders/ORD-81`; array có thể thành dấu phẩy theo quy tắc |
| Query | `form` | `?status=created&status=processing` hoặc `?status=created,processing` |
| Header | `simple` | Giá trị header có serialization tương ứng |
| Cookie | `form` | Cookie theo serialization phù hợp |

Với `style: form`, `explode` mặc định `true` theo quy tắc OAS; với nhiều style khác, mặc định `false`. Nên ghi tường minh ở những trường có nguy cơ tooling hiểu khác, nhất là array/object.

### 12.2. Ví dụ cùng một array, hai cách

~~~yaml
- name: status
  in: query
  style: form
  explode: true
  schema:
    type: array
    items: {type: string}
~~~

Request:

~~~http
GET /v1/orders?status=created&status=processing HTTP/1.1
~~~

Đổi thành:

~~~yaml
style: form
explode: false
~~~

Request:

~~~http
GET /v1/orders?status=created,processing HTTP/1.1
~~~

**Không sửa `explode` chỉ vì thích cách URL ngắn hơn** nếu server và các client cũ đang dùng định dạng còn lại. Serialization là một phần của contract.

### 12.3. Object query parameter và deepObject

Một số API biểu diễn filter object:

~~~text
?filter[status]=processing&filter[priority]=high
~~~

OpenAPI có `style: deepObject` cho query object trong phạm vi được đặc tả. Với object lồng nhiều cấp hoặc array của object phức tạp, các serialization có thể **không được mọi tool hỗ trợ nhất quán**; tốt hơn cân nhắc các query parameters phẳng, hoặc operation POST truy vấn nếu độ phức tạp thực sự cần body.

### 12.4. Percent-encoding và dữ liệu nhạy cảm

Không xây URL bằng nối string không encode. Query/path được ghi trong logs, lịch sử browser và có thể trong referrer theo chính sách. **Không đưa access token, secret, số thẻ hoặc PII không cần thiết vào query** chỉ vì khai báo query parameters dễ hơn.

## 13. `requestBody`: biểu diễn body của request

Trong OpenAPI 3.x, body được mô tả dưới `requestBody` của operation.

### 13.1. Tạo đơn bằng JSON

~~~yaml
paths:
  /v1/orders:
    post:
      operationId: createOrder
      requestBody:
        required: true
        description: Desired order creation input
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              properties:
                customerId:
                  type: string
                  minLength: 1
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                        minLength: 1
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Order created
~~~

**Hai cấp `required` mang nghĩa khác nhau**:

- `requestBody.required: true`: operation yêu cầu có request body.
- `schema.required: [customerId, items]`: trong object JSON body, phải có hai properties này.

Không nhầm hai cơ chế.

### 13.2. HTTP `Content-Type` và media type trong `content`

Với:

~~~yaml
requestBody:
  content:
    application/json:
      schema:
        type: object
~~~

server nói rằng request body được mô tả với media type `application/json`. Trên wire, client phải gửi `Content-Type: application/json` tương ứng.

Nếu endpoint hỗ trợ **nhiều media types**, mô tả từng loại. Không mặc định `application/json` có thể parse file binary hoặc form upload.

### 13.3. Body không phải một “parameter body”

Không thể đưa object JSON nhiều trường vào một `Parameter Object` `in: body`. Đây là một điểm khác biệt dễ mắc khi đọc các đặc tả API cũ hoặc thư viện nội bộ không theo OAS 3.x.

### 13.4. Request body optional nhưng operation vẫn có điều kiện

Một số operations không cần body. Khi mô tả body optional, phải giải thích **khi thiếu body thì operation làm gì**. Không dùng `requestBody.required: false` để che việc API thực tế yêu cầu một trường bắt buộc trong hầu hết tình huống.

## 14. Nhiều media types: JSON, Merge Patch và multipart

### 14.1. PATCH với JSON Merge Patch

~~~yaml
paths:
  /v1/orders/{orderId}:
    patch:
      operationId: patchOrder
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                deliveryNote:
                  type: [string, "null"]
            example:
              deliveryNote: Giao sau 18 giờ
      responses:
        '200':
          description: Updated representation
~~~

Với **JSON Merge Patch**, một property mang `null` có nghĩa **xóa member** trong target JSON object, chứ không phải luôn đặt literal null. Nếu có semantics nghiệp vụ đặc biệt, phải document rõ.

### 14.2. JSON Patch mô tả document khác

~~~yaml
requestBody:
  required: true
  content:
    application/json-patch+json:
      schema:
        type: array
        items:
          type: object
          required: [op, path]
          properties:
            op:
              type: string
              enum: [add, remove, replace, move, copy, test]
            path:
              type: string
            value: {}
      example:
        - op: replace
          path: /deliveryNote
          value: Giao sau 18 giờ
~~~

Đây là schema **rút gọn để minh họa**, chưa mã hóa các ràng buộc khác nhau của từng operation JSON Patch (ví dụ `from` bắt buộc với move/copy). Một đặc tả production nên dùng schema thích hợp hoặc mô tả constraints chính xác.

### 14.3. Upload bằng multipart/form-data

~~~yaml
requestBody:
  required: true
  content:
    multipart/form-data:
      schema:
        type: object
        required: [file]
        properties:
          file:
            type: string
            format: binary
          description:
            type: string
~~~

OpenAPI 3.1 và JSON Schema toolchains có thể diễn giải biểu diễn dữ liệu nhị phân khác nhau; cần xác minh hỗ trợ của parser/generator đang dùng. Đừng copy một schema upload mà chưa test request thực tế với client library.

### 14.4. Khác media type có thể khác semantics

Một `PATCH` với `application/merge-patch+json` không mặc nhiên tương đương `PATCH` với `application/json-patch+json`. Server cần chọn parser/validation theo `Content-Type`; lỗi không hỗ trợ media type có thể dùng `415 Unsupported Media Type` theo hợp đồng.

## 15. Schema của request: type, required, constraints và ý nghĩa

### 15.1. Mô hình input nên có ràng buộc đủ rõ

~~~yaml
type: object
required: [customerId, items]
properties:
  customerId:
    type: string
    minLength: 1
    maxLength: 128
  items:
    type: array
    minItems: 1
    maxItems: 100
    items:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 999
additionalProperties: false
~~~

Giới hạn giúp consumer biết **đầu vào hợp lệ**, giúp server tránh nhận payload quá lớn, nhưng:

- Schema validation không thay authorization.
- Giới hạn JSON không thay body size limit tại gateway.
- `maximum: 999` không thay ràng buộc tồn kho thực tế.
- `customerId` là input, phải kiểm tra quan hệ caller–customer.

### 15.2. Required và nullable là hai điều kiện riêng

Trong OpenAPI 3.1:

~~~yaml
type: object
required: [id, status]
properties:
  id:
    type: string
  status:
    type: string
  deliveryNote:
    type: [string, "null"]
~~~

Điều này cho phép `deliveryNote` **vắng mặt**, là string hoặc là `null`. Nếu cần field luôn hiện diện dù giá trị null, phải thêm `deliveryNote` vào `required`.

| Trạng thái schema | Missing | Null |
| --- | --- | --- |
| Optional, string | Hợp lệ | Không hợp lệ |
| Optional, string/null | Hợp lệ | Hợp lệ |
| Required, string | Không hợp lệ | Không hợp lệ |
| Required, string/null | Không hợp lệ | Hợp lệ |

### 15.3. `default` trong schema không bảo đảm server áp giá trị

~~~yaml
limit:
  type: integer
  default: 20
~~~

`default` là annotation theo JSON Schema, không bắt validator tự biến omitted value thành 20. Tài liệu nên diễn giải rõ runtime policy và kiểm thử server thật.

Tương tự, `example` giúp người đọc hình dung; nó không mặc nhiên là input để server chấp nhận mọi lúc.

### 15.4. Pattern, format và validation

~~~yaml
customerId:
  type: string
  pattern: '^CUS-[0-9]+$'
createdAt:
  type: string
  format: date-time
~~~

Trong JSON Schema, `format` có thể hoạt động như **annotation** hoặc được validator kiểm tra tùy dialect/config. Nếu server bắt buộc validate timestamp, phải xác minh runtime thật làm vậy, không chỉ có `format: date-time` trong mô tả.

Đừng dùng regex quá phức tạp khiến client và server khác engine hiểu khác nhau; ưu tiên ID contract rõ, dài tối đa hợp lý và validation thống nhất.

## 16. Tách request schema và response schema

Một resource có thể có các field:

~~~json
{
  "id":"ORD-81",
  "status":"created",
  "createdAt":"2026-11-27T09:00:00Z",
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Không nên cho client gửi cả `id`, `status` và `createdAt` như thể chúng có quyền tự tạo trạng thái/định danh. Thay vì dùng một schema cho mọi thứ:

~~~yaml
components:
  schemas:
    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderLine'

    Order:
      type: object
      required: [id, status, customerId, items]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [created, processing, completed, cancelled]
        customerId:
          type: string
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderLine'
        createdAt:
          type: string
          format: date-time

    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
        quantity:
          type: integer
          minimum: 1
~~~

Lợi ích:

- Request chỉ có field **caller được phép đặt**.
- Response thể hiện **trạng thái server quản lý**.
- Tránh mass assignment khi backend bind thẳng request vào entity database.
- Dễ tiến hóa output mà không vô tình mở thêm input.

Không mặc định một field có `readOnly` hoặc `writeOnly` trong schema là đủ thay thế **server-side authorization và validation**; các keyword ấy hỗ trợ mô tả, nhưng runtime vẫn phải thực thi.

## 17. Ví dụ ở ba cấp: schema, media type và parameter

### 17.1. Ví dụ là để minh họa hợp đồng, không thay validation

~~~yaml
properties:
  quantity:
    type: integer
    minimum: 1
    maximum: 999
    examples: [2, 5]
~~~

OpenAPI 3.1 dùng mô hình JSON Schema hiện đại, trong đó `examples` của **Schema Object** có thể là một array các giá trị minh họa. Nhưng validation vẫn dựa vào `type/minimum/maximum`, không dựa vào việc giá trị có xuất hiện trong examples hay không.

### 17.2. Ví dụ cho toàn body ở Media Type Object

~~~yaml
requestBody:
  required: true
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/CreateOrderRequest'
      examples:
        standardOrder:
          summary: Create a standard order
          value:
            customerId: CUS-81
            items:
              - sku: BOOK-42
                quantity: 2
        secondOrder:
          summary: Create another order
          value:
            customerId: CUS-91
            items:
              - sku: PEN-18
                quantity: 5
~~~

Ở đây `examples` là **map của Example Objects** theo OpenAPI Media Type Object, khác với mảng `examples` trong JSON Schema.

### 17.3. Ví dụ của parameter

~~~yaml
- name: orderId
  in: path
  required: true
  schema:
    type: string
  example: ORD-81
~~~

Với một parameter, `example` ở cấp Parameter Object giúp biểu thị giá trị trên wire. Không dùng nhiều chỗ khai báo examples mâu thuẫn nhau rồi mong công cụ tự hiểu ví dụ nào là chuẩn.

### 17.4. Ví dụ nên đại diện cho tình huống thực

Ví dụ chất lượng cần cho thấy:

- ID và enum có format hợp lệ.
- Giá trị số có đơn vị, ví dụ `amountMinor` và `currency`.
- Trường optional, nullable thể hiện đúng ngữ nghĩa.
- Request thành công và request bị từ chối theo chính sách.
- Response headers phù hợp status/body.
- Không đưa API key thật, access token, cookie phiên hoặc PII của người thật.

Đặc biệt, nếu document có JSON schema yêu cầu `quantity >= 1` mà example lại cho `quantity: 0`, client SDK và người đọc sẽ nhận thông tin mâu thuẫn.

## 18. `responses`: map mã HTTP sang hợp đồng kết quả

Trong mỗi operation, `responses` mô tả những response có thể xuất hiện.

~~~yaml
post:
  operationId: createOrder
  responses:
    '201':
      description: Order created successfully
    '400':
      description: Malformed request
    '401':
      description: Missing or invalid authentication
    '403':
      description: Caller is not permitted to create an order
    '409':
      description: Business conflict or incompatible idempotency replay
    '422':
      description: Semantically invalid order input
~~~

### 18.1. Vì sao mã status thường được quote?

Trong YAML, cách viết:

~~~yaml
responses:
  '200':
    description: OK
~~~

rõ ràng hơn vì key của OpenAPI Response Object là **string** biểu diễn status code. Dùng dấu nháy giúp tránh những khác biệt parser YAML và giữ document nhất quán.

### 18.2. `description` là bắt buộc trong Response Object

Một response:

~~~yaml
'200':
  description: Order returned
~~~

cần `description`; không chỉ có `content` mà bỏ nó. Mô tả nên nêu **ý nghĩa nghiệp vụ**, không chỉ lặp “Successful response”.

### 18.3. `default` response không phải giá trị mặc định của dữ liệu

~~~yaml
responses:
  '200':
    description: OK
  default:
    description: Unexpected error response
~~~

`default` ở **Responses Object** có nghĩa mô tả response fallback cho các status không liệt kê; nó **không liên quan** keyword `default` trong JSON Schema. Nên mô tả rõ các status có ý nghĩa đặc biệt (ví dụ 201/202/204/409/412/429) thay vì gom hết vào `default`.

### 18.4. Không hứa status chỉ vì đã đưa vào tài liệu

Nếu handler trả 200 nhưng OpenAPI mô tả 201, các code generator, SDK và contract tests có thể hiểu sai. Tài liệu phải đi cùng implementation, và test cần xác minh **status/headers/body thực tế**.

## 19. 200, 201, 202, 204 và 304: cùng “thành công” nhưng hợp đồng khác

| Status | Ý nghĩa điển hình | Body và metadata thường cần |
| --- | --- | --- |
| **200 OK** | Đọc/trả kết quả thành công | Body theo schema đã công bố, nếu có |
| **201 Created** | Tài nguyên được tạo thành công | `Location` có thể trỏ tới tài nguyên mới; body tùy contract |
| **202 Accepted** | Request được nhận để xử lý, **chưa hoàn tất** | Operation ID/status URL và cách tra cứu |
| **204 No Content** | Thành công và không có response body | **Không khai báo JSON body cho 204** |
| **304 Not Modified** | Conditional GET/HEAD: representation không đổi theo validator | **Không có response body**; dùng metadata revalidation |

### 19.1. 200 với body

~~~yaml
'200':
  description: Order returned
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/Order'
~~~

### 19.2. 201 tạo resource mới

~~~yaml
'201':
  description: Order created
  headers:
    Location:
      description: URI of the created order resource
      schema:
        type: string
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/Order'
~~~

Response HTTP:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-81
Content-Type: application/json

{"id":"ORD-81","status":"created"}
~~~

Body ở trên chỉ là ví dụ rút gọn; nó phải **thực sự khớp schema Order** mà API công bố. Không dùng ví dụ có field thiếu trong tài liệu production.

### 19.3. 202: chưa thể kết luận nghiệp vụ đã hoàn tất

~~~yaml
'202':
  description: >
    The creation command has been accepted.
    Follow the operation resource to determine final outcome.
  headers:
    Location:
      description: URI of the operation status resource
      schema:
        type: string
  content:
    application/json:
      schema:
        $ref: '#/components/schemas/OperationStatus'
~~~

Ví dụ:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json

{"operationId":"OP-81","state":"queued"}
~~~

**202 không có nghĩa đã tạo xong resource đích.** Client cần biết khi nào GET operation status, liệu operation có thể bị hủy hay không, và xử lý lỗi cuối thế nào.

### 19.4. 204 không có JSON body

~~~yaml
'204':
  description: Order cancellation completed with no response body
~~~

Không mô tả:

~~~yaml
'204':
  description: Cancelled
  content:
    application/json:
      schema:
        type: object
~~~

vì 204 có ngữ nghĩa **không có message content**. Nếu cần trả object kết quả, dùng status khác thích hợp theo contract.

### 19.5. 304 không phải một body rỗng thay cho 200

Conditional GET:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
If-None-Match: "order-v8"

HTTP/1.1 304 Not Modified
ETag: "order-v8"
~~~

304 không mang representation body. Client/cache có thể sử dụng body đã lưu theo cache/conditional request semantics. Khi tài nguyên cá nhân nhạy cảm, cần chính sách cache và authorization phù hợp, không chỉ thêm ETag.

## 20. Mô tả response error bằng Problem Details

Một API tốt cần cho consumer **xử lý lỗi có cấu trúc**, thay vì parse chuỗi tiếng Anh từ body.

### 20.1. Problem Details

Với media type `application/problem+json`, có thể dùng mô hình Problem Details:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-order",
  "title":"Order input is invalid",
  "status":422,
  "detail":"One or more items are invalid.",
  "instance":"/v1/orders",
  "code":"INVALID_ORDER",
  "errors":[
    {"pointer":"/items/0/quantity","code":"MUST_BE_POSITIVE"}
  ]
}
~~~

Trong đó:

- `type`, `title`, `status`, `detail`, `instance` thuộc mô hình Problem Details.
- `code` và `errors` là **extensions của ứng dụng**, không bắt buộc theo Problem Details.
- `pointer` là đường dẫn để xác định field lỗi theo convention mà API cần mô tả rõ.

### 20.2. Mô tả schema

~~~yaml
components:
  schemas:
    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
          minimum: 100
          maximum: 599
        detail:
          type: string
        instance:
          type: string
        code:
          type: string
      additionalProperties: true
~~~

Đây là schema rút gọn. `additionalProperties:true` cho phép mở rộng lỗi theo hợp đồng; nếu consumer cần cấu trúc cụ thể của `errors` thì định nghĩa thêm schema riêng. **Không bắt consumer xử lý bằng cách so sánh nguyên văn `title` hoặc `detail`** vì câu chữ có thể đổi.

### 20.3. Response lỗi trong operation

~~~yaml
'422':
  description: Request body is syntactically valid but violates business constraints
  content:
    application/problem+json:
      schema:
        $ref: '#/components/schemas/Problem'
      examples:
        invalidQuantity:
          value:
            type: https://api.example.com/problems/invalid-order
            title: Order input is invalid
            status: 422
            code: INVALID_ORDER
~~~

### 20.4. 400, 401, 403, 404, 409, 412, 415, 422, 429 và 5xx

| Status | Tình huống tiêu biểu | Consumer nên hiểu |
| --- | --- | --- |
| **400** | JSON cú pháp sai, query malformed | Sửa request |
| **401** | Không có/không hợp lệ credential | Cần xác thực hợp lệ |
| **403** | Đã xác thực nhưng không được thực hiện | Không retry mù |
| **404** | Resource không có hoặc bị giấu tồn tại theo policy | Không suy quyền từ ID |
| **409** | Conflict trạng thái, key reuse không tương thích | Kiểm tra trạng thái/current operation |
| **412** | `If-Match`/precondition không thỏa | Đọc lại phiên bản, quyết định lại |
| **415** | `Content-Type` không được hỗ trợ | Gửi đúng media type |
| **422** | Nội dung có cấu trúc đúng nhưng không hợp lệ về ngữ nghĩa | Sửa field hoặc điều kiện nghiệp vụ |
| **429** | Vượt rate limit | Chờ theo policy/`Retry-After` |
| **500/502/503/504** | Lỗi server, gateway hoặc downstream | Không suy chắc business side effect chưa commit |

Không cần mô tả **mọi status trong bảng cho mọi operation** nếu operation thực tế không thể trả; tài liệu nên chính xác với hành vi runtime thay vì liệt kê status cho đẹp.

### 20.5. Không đưa secret vào lỗi và examples

Không phản hồi:

~~~json
{"error":"Token eyJ... invalid for user private@example.com"}
~~~

Chỉ trả reason/code có kiểm soát, request ID/operation ID khi phù hợp. Dữ liệu nhạy cảm để trong hệ thống điều tra có quyền truy cập riêng, không chép vào response công khai.

## 21. Response headers là một phần của hợp đồng

### 21.1. Mô tả `Location`, `ETag` và `Retry-After`

~~~yaml
responses:
  '201':
    description: Order created
    headers:
      Location:
        description: URI of the new order
        schema:
          type: string
      ETag:
        description: Validator for the returned order representation
        schema:
          type: string
    content:
      application/json:
        schema:
          $ref: '#/components/schemas/Order'
  '429':
    description: Too many requests
    headers:
      Retry-After:
        description: Delay or HTTP-date to retry according to server policy
        schema:
          type: string
    content:
      application/problem+json:
        schema:
          $ref: '#/components/schemas/Problem'
~~~

`Retry-After` trong HTTP có thể là **số giây hoặc HTTP date**, không chỉ integer giây. Nếu chỉ dùng `type: integer` có thể mô tả sai các dạng server thực sự trả.

### 21.2. `Content-Type` được mô tả bằng `content`

Không cần định nghĩa:

~~~yaml
headers:
  Content-Type:
    schema:
      type: string
~~~

để biểu thị response JSON; OAS dùng `response.content` với media type `application/json`. Các header chuẩn `Content-Type` có vị trí mô tả riêng theo semantics của OAS.

### 21.3. Correlation headers

Một API có thể thêm header:

~~~http
X-Request-Id: REQ-81
~~~

Và mô tả:

~~~yaml
headers:
  X-Request-Id:
    description: Request correlation identifier generated or normalized by the server
    schema:
      type: string
~~~

Không coi request ID là access token hoặc bằng chứng đã commit; nó chỉ là **metadata hỗ trợ điều tra**. Nếu API trả cả `operationId` ở body, ghi rõ vai trò khác nhau của hai ID.

## 22. Response collection: items, phân trang và metadata

### 22.1. Không chỉ trả mảng trần nếu cần cursor

Một response danh sách có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items":[
    {
      "id":"ORD-81",
      "status":"created",
      "customerId":"CUS-81",
      "items":[{"sku":"BOOK-42","quantity":2}]
    }
  ],
  "page":{
    "nextCursor":"cursor-page-2"
  }
}
~~~

Một schema:

~~~yaml
OrderPage:
  type: object
  required: [items, page]
  properties:
    items:
      type: array
      items:
        $ref: '#/components/schemas/Order'
    page:
      type: object
      required: [nextCursor]
      properties:
        nextCursor:
          type: [string, "null"]
~~~

`nextCursor:null` khác với việc không có `page`. Nếu dùng null nghĩa là “không còn trang tiếp”, hãy document và giữ nhất quán.

### 22.2. Query params phải khớp pagination response

Nếu client gọi `?limit=20&cursor=...`, server cần công bố:

- `limit` được áp dụng trước hay sau permission filtering?
- `cursor` có opaque, hết hạn hoặc gắn tenant/filter không?
- Thứ tự sort nào bảo đảm?
- Nếu dữ liệu thay đổi giữa các trang, có thể gặp duplicate/missing không?
- Mã lỗi khi cursor không hợp lệ hoặc hết hạn.

OpenAPI có thể diễn đạt **shape**, nhưng những bảo đảm thứ tự/consistency thường phải nằm trong `description` và contract tests.

### 22.3. Filter response theo authorization

Không mô tả rằng API sẽ trả mọi đơn của hệ thống chỉ vì `GET /v1/orders` có `200`. Description nên nói rõ **chỉ những đơn caller có quyền xem**. Schema của response không thay thế row/field-level authorization.

## 23. `securitySchemes` và `security`: xác thực đúng vị trí

### 23.1. Khai báo HTTP bearer

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
security:
  - bearerAuth: []
~~~

`bearerFormat: JWT` là **gợi ý tài liệu**, không phải bằng chứng server xác minh JWT hay validator tự kiểm tra chữ ký. Server phải xác thực token, issuer/audience/time/scope theo policy thực tế.

### 23.2. Security ở cấp operation

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      security:
        - bearerAuth: []
      responses:
        '200':
          description: Authorized order returned
~~~

Một operation có thể override khai báo `security` cấp root. Nếu operation thực sự **public**, có thể đặt `security: []` để loại requirement kế thừa. Nhưng đừng quên phân quyền thực tế nếu endpoint vẫn có dữ liệu nhạy cảm.

### 23.3. Mô hình OR và AND trong Security Requirement Object

~~~yaml
security:
  - bearerAuth: []
  - apiKeyAuth: []
~~~

Hai object trong danh sách thường biểu thị **một trong các lựa chọn** (OR).

~~~yaml
security:
  - bearerAuth: []
    secondFactorScheme: []
~~~

Hai schemes trong **cùng một object** biểu thị **phải thỏa cả hai** (AND), với giả định schemes được định nghĩa và được hỗ trợ. Không nhầm hai hình thức vì tooling/code generator có thể hiểu khác hẳn requirement.

### 23.4. API key trong header

~~~yaml
components:
  securitySchemes:
    apiKeyAuth:
      type: apiKey
      in: header
      name: X-API-Key
~~~

Vì `X-API-Key` là credential, không nên khai báo như một `parameters` thông thường và nghĩ đã đủ mô tả authentication.

### 23.5. OAuth2 scopes và quyền trên resource

OpenAPI có thể mô tả OAuth2 flows/scopes, nhưng:

- Scope `orders:read` không tự chứng minh caller được đọc **ORD-81**.
- Server vẫn cần object/tenant-level authorization.
- Scope rộng không thay kiểm tra ownership/business policy.
- Lỗi 401/403, token expiry và rotation thuộc runtime/security contract cần ghi riêng.

## 24. `components` và `$ref`: tái sử dụng có kiểm soát

### 24.1. Các nhóm components thường dùng

~~~yaml
components:
  schemas:
    Order:
      type: object
  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      schema:
        type: string
  responses:
    NotFound:
      description: Resource not found
  requestBodies:
    CreateOrder:
      required: true
      content:
        application/json:
          schema:
            $ref: '#/components/schemas/Order'
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
~~~

Đây là ví dụ **hình dạng components**, không phải thiết kế request đúng nhất vì `CreateOrder` ở đây tham chiếu `Order` để đơn giản hóa cú pháp. Trong API thật nên tách `CreateOrderRequest` và `Order` như phần 16.

### 24.2. `$ref` là JSON Reference, không phải tên class

~~~yaml
$ref: '#/components/schemas/Order'
~~~

Đường dẫn này trỏ tới object `Order` trong cùng document. Các chuỗi trong `#/components/...` phải tồn tại và đúng loại object mà vị trí tham chiếu yêu cầu.

Lỗi phổ biến:

~~~yaml
$ref: '#/components/schema/Order'   # Sai: schema thay vì schemas
~~~

hoặc tham chiếu tới object được đặt tên khác.

### 24.3. Dùng chung parameter

~~~yaml
components:
  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      description: Stable order ID
      schema:
        type: string
paths:
  /v1/orders/{orderId}:
    parameters:
      - $ref: '#/components/parameters/OrderId'
    get:
      responses:
        '200':
          description: Found
~~~

Giữ một source-of-truth giúp tránh GET gọi parameter `orderId` là string nhưng PATCH lại hiểu integer.

### 24.4. Dùng chung error responses

~~~yaml
components:
  responses:
    Unauthorized:
      description: Missing or invalid credential
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
paths:
  /v1/orders:
    get:
      responses:
        '401':
          $ref: '#/components/responses/Unauthorized'
~~~

Tái sử dụng giúp consistency, nhưng **đừng dùng một response generic để che mất lỗi đặc thù của từng operation** như 409 khi trạng thái order conflict hoặc 412 cho ETag.

### 24.5. Reference cycles và mở rộng models

Một schema có thể có reference lồng hoặc đệ quy hợp lệ theo JSON Schema, nhưng generator không phải lúc nào hỗ trợ như nhau. Cần:

- Kiểm tra refs resolve được.
- Tránh cycle ngoài ý muốn khi dùng DTOs.
- Kiểm tra tool có hỗ trợ `allOf`/`oneOf`/`anyOf`/discriminator` phù hợp.
- Không dùng composition phức tạp chỉ để giảm số dòng YAML.

**Mục tiêu là hợp đồng dễ hiểu và dùng được**, không phải tối đa hóa số lượng `$ref`.

## 25. Ví dụ OpenAPI 3.1 xuyên suốt: Orders API

Phần này ghép các khái niệm vừa học thành một **document mô tả API tương đối hoàn chỉnh**. Đặc tả minh họa:

- `GET /v1/orders`: liệt kê các đơn caller được quyền xem, có phân trang.
- `POST /v1/orders`: tạo đơn, yêu cầu JSON body và Idempotency-Key.
- `GET /v1/orders/{orderId}`: tra cứu một đơn theo ID.
- `PATCH /v1/orders/{orderId}`: đổi ghi chú giao hàng qua JSON Merge Patch và `If-Match`.
- `GET /v1/order-operations/{operationId}`: tra cứu tác vụ tạo đơn chưa hoàn tất.

### 25.1. Đặc tả mẫu

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: >
    API quản lý đơn hàng minh họa cho hợp đồng tích hợp.
    Mọi tài nguyên đều phải được kiểm tra quyền và tenant ở server.

servers:
  - url: https://api.example.com
    description: Production (illustrative)

tags:
  - name: Orders
    description: Order collections and resources
  - name: Order Operations
    description: Long-running order commands

security:
  - bearerAuth: []

paths:
  /v1/orders:
    get:
      tags: [Orders]
      operationId: listOrders
      summary: List visible orders
      description: >
        Returns orders that the authenticated caller can read.
        Cursor values are opaque and scoped to the query and caller.
      parameters:
        - $ref: '#/components/parameters/Limit'
        - $ref: '#/components/parameters/Cursor'
      responses:
        '200':
          description: A page of orders
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'

    post:
      tags: [Orders]
      operationId: createOrder
      summary: Create an order
      description: >
        A retry using the same idempotency key and equivalent
        business input must not create a second order operation.
        If processing cannot complete synchronously, the API
        may return a durable operation resource with status 202.
      parameters:
        - $ref: '#/components/parameters/IdempotencyKey'
      requestBody:
        required: true
        description: Customer and order lines to create
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            examples:
              standardOrder:
                summary: One order with one line
                value:
                  customerId: CUS-81
                  items:
                    - sku: BOOK-42
                      quantity: 2
      responses:
        '201':
          description: Order created and committed
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
            ETag:
              description: Strong validator for conditional updates
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '202':
          description: Operation durably accepted but not completed
          headers:
            Location:
              description: URI of the operation status resource
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '409':
          $ref: '#/components/responses/Conflict'
        '422':
          $ref: '#/components/responses/UnprocessableContent'

  /v1/orders/{orderId}:
    parameters:
      - $ref: '#/components/parameters/OrderId'

    get:
      tags: [Orders]
      operationId: getOrder
      summary: Get an order by ID
      description: >
        Caller must be authorized to view the order. A not-found
        response may avoid disclosing cross-tenant resource existence.
        Sensitive representations must not be stored in shared caches.
      responses:
        '200':
          description: Order representation
          headers:
            ETag:
              description: Validator for subsequent If-Match updates
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

    patch:
      tags: [Orders]
      operationId: patchOrder
      summary: Update an order delivery note
      description: >
        Uses JSON Merge Patch. A null member value removes the
        member; omission leaves it unchanged. Requires an ETag
        precondition and authorization for the target order.
      parameters:
        - $ref: '#/components/parameters/IfMatch'
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              $ref: '#/components/schemas/PatchOrderRequest'
            examples:
              updateNote:
                value:
                  deliveryNote: Giao sau 18 giờ
              removeNote:
                value:
                  deliveryNote: null
      responses:
        '200':
          description: Updated order representation
          headers:
            ETag:
              description: Updated representation validator
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/BadRequest'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'
        '412':
          $ref: '#/components/responses/PreconditionFailed'
        '422':
          $ref: '#/components/responses/UnprocessableContent'

  /v1/order-operations/{operationId}:
    parameters:
      - $ref: '#/components/parameters/OperationId'
    get:
      tags: [Order Operations]
      operationId: getOrderOperation
      summary: Get order creation progress
      description: >
        Returns the state of a previously accepted operation.
        The caller must be authorized for its tenant and resource.
      responses:
        '200':
          description: Operation state returned
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderOperation'
        '401':
          $ref: '#/components/responses/Unauthorized'
        '403':
          $ref: '#/components/responses/Forbidden'
        '404':
          $ref: '#/components/responses/NotFound'

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

  parameters:
    OrderId:
      name: orderId
      in: path
      required: true
      description: Stable order identifier
      schema:
        type: string
        minLength: 1
      example: ORD-81

    OperationId:
      name: operationId
      in: path
      required: true
      description: Stable long-running operation ID
      schema:
        type: string
        minLength: 1
      example: OP-81

    Limit:
      name: limit
      in: query
      required: false
      description: >
        Maximum items in one page; server uses 20 if omitted.
      schema:
        type: integer
        minimum: 1
        maximum: 100
        default: 20

    Cursor:
      name: cursor
      in: query
      required: false
      description: Opaque cursor returned by the previous page
      schema:
        type: string

    IdempotencyKey:
      name: Idempotency-Key
      in: header
      required: true
      description: >
        Key identifying one logical create-order operation.
        Reusing it with different semantic input is rejected.
      schema:
        type: string
        minLength: 8
        maxLength: 255
      example: order-ORD-81-create-a1

    IfMatch:
      name: If-Match
      in: header
      required: true
      description: Strong ETag of the representation being changed
      schema:
        type: string
      example: '"order-v8"'

  schemas:
    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 128
        quantity:
          type: integer
          minimum: 1
          maximum: 999
      additionalProperties: false

    CreateOrderRequest:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
          minLength: 1
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderLine'
      additionalProperties: false

    PatchOrderRequest:
      type: object
      properties:
        deliveryNote:
          type: [string, "null"]
          maxLength: 500
      additionalProperties: false

    Order:
      type: object
      required: [id, customerId, items, status, version]
      properties:
        id:
          type: string
        customerId:
          type: string
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderLine'
        status:
          type: string
          enum: [created, processing, completed, cancelled]
        version:
          type: integer
          minimum: 1
        createdAt:
          type: string
          format: date-time
        deliveryNote:
          type: [string, "null"]
          maxLength: 500

    OrderPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Order'
        page:
          type: object
          required: [nextCursor]
          properties:
            nextCursor:
              type: [string, "null"]

    OrderOperation:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
        state:
          type: string
          enum: [queued, running, succeeded, failed]
        orderId:
          type: [string, "null"]

    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
        code:
          type: string
      additionalProperties: true

  responses:
    BadRequest:
      description: Malformed request or invalid parameter syntax
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    Unauthorized:
      description: Missing or invalid authentication credential
      headers:
        WWW-Authenticate:
          description: Authentication challenge
          schema:
            type: string
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    Forbidden:
      description: Caller is not allowed to perform the operation
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    NotFound:
      description: Resource not found or not visible to the caller
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    Conflict:
      description: Conflicting resource state or idempotency key
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    PreconditionFailed:
      description: If-Match does not match the current resource state
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'

    UnprocessableContent:
      description: Request violates semantic business constraints
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
~~~

### 25.2. Cách đọc đặc tả từ trên xuống

Để hiểu `POST /v1/orders`, đi theo thứ tự:

1. `servers`: base URL `https://api.example.com`.
2. `paths./v1/orders.post`: operation tạo đơn.
3. `security`: cần bearer authentication theo yêu cầu cấp document.
4. `parameters`: header `Idempotency-Key` bắt buộc.
5. `requestBody.content.application/json`: JSON input đúng `CreateOrderRequest`.
6. `responses.'201'`: tạo xong, có Order JSON và `Location`.
7. `responses.'202'`: được nhận để xử lý, có `OrderOperation` và status URL.
8. `responses.4xx`: dùng Problem Details theo từng loại lỗi.

Đây là **hợp đồng diễn đạt ý định**, cần kiểm thử xác minh thực tế server thực thi theo đúng các rules được mô tả.

### 25.3. Chỗ cần bổ sung cho production

Mẫu trên vẫn cố ý bỏ một số yêu cầu tùy hệ thống:

- Các response 429/5xx và retry semantics chi tiết.
- Order cancellation/DELETE policy.
- SLO, timeout, reconciliation và TTL của idempotency key.
- Mô hình scope OAuth2, field-level authorization.
- Versioning, deprecation, compatibility policy.
- Audit events cho thao tác nhạy cảm.
- Phân loại cache/no-store theo dữ liệu.

**Ví dụ dài không có nghĩa có thể đưa lên production ngay.** Phải kiểm tra schema, references, permissions, failure behavior và contract tests trong bối cảnh triển khai.

## 26. Từ OpenAPI đến một chu kỳ request–response thực tế

### 26.1. Bước 1: Client tra operation

Trong document:

~~~text
POST /v1/orders
operationId = createOrder
requestBody = CreateOrderRequest
security = bearerAuth
header = Idempotency-Key
~~~

Client chuẩn bị:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>
Idempotency-Key: order-ORD-81-create-a1
Content-Type: application/json
Accept: application/json

{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

### 26.2. Bước 2: Server xác thực và validate

Server phải thực thi những bước mà file YAML **không thể tự thực thi**:

~~~text
1. Kiểm tra Bearer credential thực tế
2. Xác định tenant/client và quyền create order
3. Kiểm tra Content-Type, parse JSON
4. Validate CreateOrderRequest schema
5. Kiểm tra customerId và quantity với nghiệp vụ
6. Claim/check Idempotency-Key trong trusted scope
7. Ghi transaction/operation state có độ bền phù hợp
8. Tạo response đúng status/schema/headers
~~~

Không cho rằng `schema.required` đủ bảo vệ quyền khách hàng hay uniqueness của payment operation.

### 26.3. Bước 3A: Đơn được tạo ngay

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-81
ETag: "order-v1"
Content-Type: application/json

{
  "id":"ORD-81",
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":2}],
  "status":"created",
  "version":1
}
~~~

Client biết ID tài nguyên và representation. Có thể tiếp tục GET hoặc PATCH bằng ETag nếu được cấp quyền.

### 26.4. Bước 3B: Server chuyển xử lý nền

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-operations/OP-81
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"queued"
}
~~~

Client không được coi 202 là “đơn đã được tạo”. Phải GET operation status:

~~~http
GET /v1/order-operations/OP-81 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"succeeded",
  "orderId":"ORD-81"
}
~~~

### 26.5. Bước 3C: Validation error

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-order",
  "title":"Order input is invalid",
  "status":422,
  "code":"INVALID_ORDER"
}
~~~

**Response này khác 401/403/409/412 về nguyên nhân và cách khắc phục**. Người tích hợp phải dựa trên status/mã lỗi có cấu trúc và mô tả contract, không chỉ hiện một thông báo “API failed”.

## 27. OpenAPI mô tả shape; business semantics cần văn bản và kiểm thử

### 27.1. Những điều schema diễn đạt tốt

| Chủ đề | Công cụ OAS |
| --- | --- |
| URI template và method | `paths`, `get`/`post`/`patch` |
| Tên/id của operation | `operationId` |
| Path/query/header/cookie | `parameters` |
| JSON body, media type | `requestBody.content` |
| Properties required, type, enum, ranges | JSON Schema |
| Các response statuses/body/headers | `responses` |
| Authentication schemes | `securitySchemes`, `security` |
| Tái sử dụng models | `components`, `$ref` |

### 27.2. Những điều cần description, examples và contract tests

| Chủ đề | Cần mô tả thêm |
| --- | --- |
| Phân quyền theo tài nguyên | Tenant ownership, policy, field-level rules |
| Lũy đẳng khi retry | Scope/key TTL, same-key conflict, commit result |
| Phân trang | Thứ tự ổn định, cursor expiry, consistency |
| Trạng thái 202 | Completion, failure, polling và reconciliation |
| Null/default | Omitted khác null, runtime default và update semantics |
| Retry/timeout | Khi nào retry, 5xx sau commit, status lookup |
| Cache | Freshness, biến thể, quyền đọc, read-after-write |
| Phát triển phiên bản | Enum mới, deprecation, backward compatibility |
| Giao dịch đa hệ thống | Partial success, compensation và confirmation |

Ví dụ `quantity: integer, minimum: 1` không giải thích liệu kho có đủ hàng; `status: completed` không giải thích hoàn tất **đơn hàng** hay hoàn tất **thanh toán**. Những ngữ nghĩa ấy cần tên field/mã rõ ràng và tài liệu nghiệp vụ.

### 27.3. Viết description có thể kiểm chứng

Mơ hồ:

> “Tạo đơn và trả kết quả khi thành công.”

Cụ thể hơn:

> “POST tạo một đơn trong phạm vi tenant đã xác thực. Cùng Idempotency-Key và cùng ý định không tạo đơn thứ hai trong cửa sổ đã công bố. Nếu xử lý hoàn tất, trả 201 và Location của đơn; nếu đã tiếp nhận bền vững nhưng chưa hoàn tất, trả 202 và operation status URL. Response 409 báo xung đột trạng thái hoặc dùng lại key với nội dung khác.”

Description tốt giúp consumer viết retry logic đúng **trước khi integration tests chạy**.

## 28. Chu trình xây dựng đặc tả: design-first và code-first

### 28.1. Design-first

~~~mermaid
flowchart LR
    A["Yêu cầu tích hợp"] --> B["OpenAPI draft"]
    B --> C["Review contract"]
    C --> D["Mock / SDK / Test"]
    D --> E["Triển khai server"]
    E --> F["Conformance tests"]
    F --> G["Publish docs"]
~~~

Ưu điểm:

- Consumer review paths, parameters và responses trước khi viết server.
- Có thể sinh mock/SDK sớm.
- Dễ phát hiện endpoint không rõ trạng thái hoặc thiếu lỗi 409/412.

Nhược điểm: nếu nhóm không giữ đặc tả và code đồng bộ, document vẫn có thể **drift** so với runtime.

### 28.2. Code-first

~~~mermaid
flowchart LR
    A["Triển khai controllers / models"] --> B["Generate OpenAPI"]
    B --> C["Review generated contract"]
    C --> D["Correct annotations & examples"]
    D --> E["Contract tests"]
    E --> F["Publish docs"]
~~~

Ưu điểm: mô tả cấu trúc có thể được suy ra từ code đã triển khai. Rủi ro:

- Generator có thể không biết business semantics.
- Một số error responses hoặc header không được annotate.
- Nullable/default có thể khác runtime validation.
- Endpoint nội bộ không nên công bố có thể bị sinh nhầm.

**Không có phương án tự động tốt tuyệt đối.** Cần review contract như một artifact có chủ sở hữu và test để phát hiện drift.

### 28.3. Một vòng thay đổi nên gồm

1. Đề xuất thay đổi operation/parameter/schema.
2. So sánh với contract đã công bố.
3. Đánh giá consumer compatibility.
4. Cập nhật OpenAPI, examples và error responses.
5. Chạy validation/spec lint và generated SDK smoke test nếu dùng.
6. Chạy contract tests kiểm chứng server.
7. Publish/version docs và release notes.

Đừng cập nhật YAML sau release nhiều tuần; consumer có thể đã viết integration dựa trên tài liệu sai.

## 29. Các lớp kiểm tra một OpenAPI document

Không nên coi “YAML parse được” là đồng nghĩa “API contract đã đúng”. Có ít nhất năm lớp kiểm tra độc lập.

### 29.1. Lớp 1 — YAML/JSON syntax

Ví dụ lỗi YAML:

~~~yaml
paths:
  /v1/orders:
  get:              # Sai mức indent: get không thuộc path item
    responses:
      '200':
        description: OK
~~~

YAML này có thể vẫn parse nhưng **cây object không đúng như ý tác giả**. Cần xem parsed tree, không chỉ đếm dấu cách.

### 29.2. Lớp 2 — Cấu trúc và tính hợp lệ của OpenAPI

Kiểm tra:

- `openapi` có phiên bản được toolchain hỗ trợ.
- `info` có các trường bắt buộc.
- `paths` chứa path đúng dạng.
- Mỗi operation có `responses`.
- Mỗi Response Object có `description`.
- Mọi path template variable đều có parameter tương ứng.
- Path parameters khai báo `in: path, required: true`.
- Các `$ref` đều resolve đến object đúng loại.
- `operationId` không trùng.
- Các loại parameter serialization/media types đúng cấu trúc.

**Validator OpenAPI** giúp phát hiện lớp lỗi này, nhưng không thể tự biết một enum mới có gây double charge hoặc bỏ qua quyền truy cập hay không.

### 29.3. Lớp 3 — JSON Schema của payload

Kiểm tra examples:

~~~json
{
  "customerId":"CUS-81",
  "items":[{"sku":"BOOK-42","quantity":0}]
}
~~~

Nếu schema quy định `minimum: 1` cho quantity, example trên **không hợp lệ**. Test phải phát hiện; không chỉ render docs đẹp.

Tương tự:

- Response thực tế có đầy đủ `required` fields không?
- Server có trả literal null khi schema chỉ cho string không?
- Các enum đầu ra có nằm trong tập được hỗ trợ không?
- Các fields `additionalProperties:false` có thực sự được xử lý như mô tả không?
- Validator và serializer có khác nhau ở default/format không?

### 29.4. Lớp 4 — Protocol contract

Không chỉ validate body. Kiểm tra:

| Kiểm tra | Ví dụ |
| --- | --- |
| HTTP status | POST tạo xong trả `201`, chưa xong có thể `202` |
| Headers | `Location` có khi trả tài nguyên/operation URL theo contract |
| Media type | Response lỗi mang `application/problem+json` |
| Empty body | `204`, `304` không mang JSON representation body |
| Cache validators | `ETag` đúng với representation |
| Request serialization | Query array `explode` đúng trên wire |
| Authentication | 401/403 và WWW-Authenticate phù hợp |
| Concurrency | `If-Match` không khớp trả 412 |

### 29.5. Lớp 5 — Hành vi nghiệp vụ và độ tin cậy

Test những việc OpenAPI chỉ có thể **mô tả bằng description**:

- Caller không đọc được order thuộc tenant khác.
- Retry cùng Idempotency-Key không tạo hai order operations.
- Client không tự suy 504 = chưa commit.
- Cursor không lộ dữ liệu ngoài quyền.
- 202 có operation status thực sự, không chỉ hàng đợi RAM mất khi restart.
- PATCH JSON Merge Patch null xóa member đúng semantics.
- Khi status/state mới xuất hiện, client không thực hiện hành động nguy hiểm dựa trên default sai.

**Chất lượng của một OpenAPI artifact phải được đo bằng khả năng triển khai tích hợp chính xác**, không chỉ số lỗi lint bằng 0.

## 30. Phát triển hợp đồng OpenAPI mà không làm hỏng consumer

### 30.1. Các thay đổi thường cần xem xét

| Thay đổi | Nguy cơ |
| --- | --- |
| Bỏ một path/method | Client cũ mất operation |
| Đổi `operationId` | Generated SDK bị đổi tên hàm |
| Đổi tên path parameter | SDK/mapping và route template có thể hỏng |
| Biến query optional thành required | Client cũ bị 400 |
| Đổi query serialization `explode` | Client/server parse lệch |
| Đổi `application/json` thành media type khác | 415 hoặc client không parse được |
| Thêm required request property | Client cũ gửi body thiếu field |
| Response bắt đầu cho phép null | Client cũ có thể crash/logic sai |
| Thêm enum value ở response | Closed enum SDK có thể lỗi |
| Đổi response 200 thành 202 | Client cũ có thể tưởng đã hoàn tất |
| Bỏ response header `Location` | Client mất đường tra cứu resource |
| Đổi `public`/`private`/`no-store` | Rủi ro dữ liệu riêng tư và cache |
| Đổi default của query/field input | Cùng request có hành vi khác |
| Đổi 409 thành 200 cho cùng tình huống | Retry conflict handling có thể sai |

### 30.2. Không chỉ so schema

Một commit chỉ sửa:

~~~yaml
description: >
  Omitted notifyCustomer now means false instead of true.
~~~

có thể là **breaking semantic change** dù không đổi structure của requestBody.

Ngược lại, thêm một optional response field thường ít rủi ro hơn nếu consumer tuân thủ tolerant reader phù hợp; nhưng vẫn phải xem xét field có chứa dữ liệu nhạy cảm hoặc làm response từ public thành personalized hay không.

### 30.3. Phiên bản tài liệu và phiên bản đường dẫn

`info.version: 1.1.0` có thể mô tả phiên bản mới của tài liệu API. Nó **không tự tạo endpoint `/v1.1/orders`** và không bắt server deploy phiên bản mới.

Quyết định phát `/v2/...`, thay đổi media type hoặc dùng capability phải theo chính sách versioning đã công bố. Quan trọng nhất là người tiêu dùng biết:

- Khi nào tính tương thích bị thay đổi.
- Các phiên bản có thể cùng tồn tại trong bao lâu.
- Cách chuyển đổi request/response.
- Có cần đổi SDK hoặc hành vi retry không.

### 30.4. Contract diff, SDK và consumer-driven tests

Một pipeline có thể:

~~~text
Change OpenAPI
   |
   +--> Parse/lint/validate
   +--> Diff against published contract
   +--> Generate SDK and compile smoke tests
   +--> Consumer contract tests
   +--> Server conformance tests
   +--> Security/business scenario tests
   |
   v
Review + publish versioned documentation
~~~

Diff giúp chỉ ra **khả năng breaking change**, không thể chứng minh mọi consumer sẽ dùng API đúng. Đặc biệt, logic nghiệp vụ như tính phí, đổi quyền hoặc trạng thái chờ đối soát cần test riêng.

## 31. Các lỗi mô tả OpenAPI thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đưa domain đầy đủ vào `paths` | URI được ghép sai | Dùng `servers` và path bắt đầu `/` |
| Đưa `?limit=10` vào path key | Query không thành Parameter Object | Dùng `parameters: in: query` |
| Thiếu parameter cho `{orderId}` | Path template không hoàn chỉnh | Khai báo `in:path`, `required:true` |
| Khai báo path parameter optional | Trái quy tắc OAS | Required phải true |
| Đặt body thành `parameters in:body` | Không thuộc OAS 3.x | Dùng `requestBody` |
| Đặt bearer token thành header parameter thông thường | Không mô hình hóa authentication đúng | Dùng `securitySchemes` |
| Quên `responses` ở operation | Thiếu contract output | Khai báo status map |
| Thiếu `description` ở response | Response Object không hợp lệ | Ghi mô tả kết quả |
| Dùng 204 kèm JSON body | Mâu thuẫn HTTP semantics | Bỏ content hoặc đổi status |
| Dùng 202 như thể operation đã commit xong | Client quyết định sai | Có operation status resource |
| Dùng `Content-Type` trong response headers để mô tả JSON | Sai chỗ trong OAS | Dùng `responses.content` |
| Dùng schema default như auto-fill | Runtime không áp giá trị | Mô tả/test hành vi server |
| Nhầm required với non-null | SDK/validation hiểu sai | Định nghĩa presence và type riêng |
| Thêm response enum mà không test SDK cũ | Deserialize hoặc logic lỗi | Unknown-safe policy và contract test |
| Nhầm JSON Merge Patch với JSON Patch | Null/array bị xử lý sai | Media type và schema đúng |
| Chỉ định `format: date-time` rồi tin mọi runtime validate | Dữ liệu invalid lọt qua | Kiểm tra validator mode |
| Reuse cùng schema request/response bừa bãi | Mass-assignment/field exposure | Tách input và output models |
| Đặt `$ref` sai đường dẫn | Tool không resolve | Validate references |
| Trùng `operationId` | SDK method collision | Đặt ID duy nhất và ổn định |
| Query array không quy định `style/explode` khi cần | SDK gửi định dạng khác server | Ghi serialization rõ |
| Dùng một lỗi 500 cho mọi validation/authz | Client không biết cách khắc phục | Trả status/Problem Details hợp lý |
| Đặt toàn bộ response là `default` | Mất ý nghĩa 201/202/409/412 | Mô tả status cụ thể |
| Cho rằng OpenAPI thực thi quyền/TTL/idempotency | Server vẫn lỗi khi runtime không theo | Contract tests và runtime enforcement |
| Đưa token thật vào examples | Rò credential | Chỉ dùng placeholder giả |
| Đổi tài liệu nhưng không cập nhật SDK/mock/test | Drift và tích hợp sai | CI/review gắn với contract |

## 32. Bài tập thực hành có gợi ý lời giải

### Bài 1 — Path template thiếu parameter

Cho:

~~~yaml
paths:
  /v1/orders/{orderId}:
    get:
      responses:
        '200':
          description: Found
~~~

Thiếu gì?

**Gợi ý:** Cần `orderId` là parameter `in: path`, `required: true`, schema type. Có thể đặt ở Path Item hoặc operation.

### Bài 2 — Đặt query vào path

Một người viết `paths: /v1/orders?status=created`. Hãy sửa.

**Gợi ý:** Giữ `/v1/orders` trong `paths`; khai báo `status` với `in: query`, schema enum/filter.

### Bài 3 — Hai operations cùng operationId

GET và POST `/v1/orders` đều có `operationId: orders`. Vì sao rủi ro?

**Gợi ý:** OperationId cần duy nhất, tool sinh SDK có thể tạo tên hàm trùng. Dùng `listOrders` và `createOrder`.

### Bài 4 — Body bằng Parameter Object

Một đặc tả `POST` dùng `in: body` để khai báo JSON. Đúng OAS 3.1 không?

**Gợi ý:** Không. Dùng `requestBody.required` và `content.application/json.schema`.

### Bài 5 — Hai cấp required

`requestBody.required:true` nhưng schema không có `required:[customerId]`. Server có phải nhận customerId không?

**Gợi ý:** Không suy được. `requestBody.required` yêu cầu body; `schema.required` yêu cầu property. Cần cả hai nếu ý định là body và customerId đều bắt buộc.

### Bài 6 — 201 hay 202?

Order API trả khi job mới được enqueue nhưng chưa có order ID. Nên mô tả 201 hay 202?

**Gợi ý:** 202 thường phù hợp nếu đã chấp nhận nhưng chưa hoàn tất. Cần Location/status operation, không khẳng định đã tạo order.

### Bài 7 — 204 có JSON

Một `DELETE` mô tả `'204': content: application/json` với body `{"deleted":true}`. Có mâu thuẫn không?

**Gợi ý:** Có. 204 không có body; hoặc bỏ body, hoặc dùng status phù hợp khi cần trả representation.

### Bài 8 — Lỗi response không có description

~~~yaml
responses:
  '404':
    content:
      application/problem+json:
        schema:
          type: object
~~~

Thiếu gì?

**Gợi ý:** Response Object cần `description`; nên tái sử dụng Problem schema và mô tả semantics 404.

### Bài 9 — Authorization là một header parameter?

Đặc tả mô tả bearer token bằng `parameters: in:header, name:Authorization`. Có nên làm vậy?

**Gợi ý:** Không nên. Dùng `components.securitySchemes` với HTTP bearer và `security`.

### Bài 10 — Query array

Server mong `?status=created&status=processing` nhưng client sinh `?status=created,processing`. Lỗi ở đâu?

**Gợi ý:** Contract serialization `style: form`, `explode` và SDK behavior không khớp. Ghi rõ và test request thực tế.

### Bài 11 — Trường nullable

Schema có `deliveryNote.type: [string,"null"]` nhưng không ở `required`. Body bỏ `deliveryNote` có hợp lệ không?

**Gợi ý:** Có, theo hai ràng buộc ấy. Nullable và required là hai thuộc tính độc lập.

### Bài 12 — Default trong schema

Query `limit` có `default:20` nhưng server dùng 100 khi bỏ qua. Đây là vấn đề gì?

**Gợi ý:** Document và runtime drift; default annotation không tự thi hành. Cần sửa runtime hoặc contract để cùng semantics.

### Bài 13 — ETag header

Một PATCH yêu cầu tránh lost update. Nên mô tả `If-Match` ở đâu và mã HTTP nào khi precondition thất bại?

**Gợi ý:** Header parameter trong operation, `required:true` nếu chính sách buộc dùng, và `412 Precondition Failed` khi validator không khớp.

### Bài 14 — Hai schema cho request/response

Order response có `id`, `status`, `createdAt`. Có nên cho client gửi cả ba trong `CreateOrderRequest` không?

**Gợi ý:** Không mặc định; tách server-managed fields khỏi input, tránh mass assignment.

### Bài 15 — Response mới và SDK cũ

Server thêm `awaiting_review` vào status enum. JSON vẫn hợp lệ nhưng SDK cũ có enum đóng. Có rủi ro không?

**Gợi ý:** Có. Old consumer có thể không deserialize hoặc xử lý sai; đánh giá backward compatibility và unknown-safe handling.

### Bài 16 — Content-Type

Client gửi `Content-Type: application/json` nhưng server chỉ nhận `application/merge-patch+json` cho PATCH. Điều gì cần mô tả?

**Gợi ý:** RequestBody phải có đúng media type; runtime có thể trả 415 theo contract. Không mặc định JSON thường có semantics Merge Patch.

### Bài 17 — Scope và resource authorization

OpenAPI có `security: [{bearerAuth: []}]`. Có đủ để bảo đảm user A không đọc đơn của user B?

**Gợi ý:** Không. Security scheme mô tả cách xác thực; server phải kiểm tra object/tenant-level authorization.

### Bài 18 — Idempotency header

Một endpoint khai báo `Idempotency-Key` là required. Có tự bảo đảm POST không tạo hai đơn khi retry không?

**Gợi ý:** Không. Server còn phải claim key nguyên tử, scope, lưu result/operation, xử lý concurrent duplicates và downstream.

### Bài 19 — Cùng API, nhiều clients

Nhóm phát triển đổi `operationId: getOrder` thành `retrieveOrder`, giữ method/URI. Ai có thể bị ảnh hưởng?

**Gợi ý:** Người dùng generated SDK có thể phải đổi tên hàm; HTTP callers tự viết có thể không bị ảnh hưởng. Cần review tooling compatibility.

### Bài 20 — Example sai schema

Body example có `quantity:0` nhưng schema yêu cầu `minimum:1`. Có nên giữ example để “minh họa lỗi” trong requestBody examples thành công?

**Gợi ý:** Không nên. Examples ở request thành công phải hợp lệ; ví dụ lỗi nên đặt trong bài kiểm thử/error use case và ghi rõ là invalid.

## 33. Checklist trước khi phát hành tài liệu OpenAPI

- [ ] Chọn **OpenAPI version** phù hợp toolchain và phân biệt với `info.version`.
- [ ] Có `info.title`, `info.version` và `servers` đúng môi trường.
- [ ] Key của `paths` là URI path template bắt đầu `/`, không nhúng query string.
- [ ] Mỗi path variable có **parameter đúng tên, `in:path` và `required:true`**.
- [ ] Mỗi HTTP operation có **`operationId` duy nhất**, `summary` và description có ích.
- [ ] Phân biệt GET/POST/PUT/PATCH/DELETE theo **ngữ nghĩa HTTP**.
- [ ] Query parameters mô tả filters/sort/limit/cursor và **default runtime** rõ.
- [ ] Query array/object có serialization `style/explode` rõ khi cần.
- [ ] Không đưa body vào `Parameter Object in:body`; dùng **`requestBody`**.
- [ ] RequestBody có `required`, `content`, media type và schema đúng.
- [ ] Chỉ rõ khi nhận `application/json`, `application/merge-patch+json`, `application/json-patch+json` hoặc multipart.
- [ ] Request models chỉ chứa fields caller được phép gửi; không mở mass assignment.
- [ ] JSON Schema thể hiện đúng **required, nullable, enum, min/max, array cardinality và additionalProperties**.
- [ ] Không coi schema `default` và `format` là bảo đảm runtime tự áp/validate trong mọi tool.
- [ ] Examples là dữ liệu giả **khớp schema**, không chứa credentials hoặc PII thật.
- [ ] Mỗi operation có `responses`; mỗi Response Object có `description`.
- [ ] Mô tả **status khác nhau theo kết quả**: 200/201/202/204/304, không gom tất cả thành 200.
- [ ] 204 và 304 không khai báo JSON response body.
- [ ] 201/202 có `Location`/operation ID khi cần và có hành vi tra cứu rõ.
- [ ] Các lỗi quan trọng có **status và schema có cấu trúc**; dùng Problem Details khi thích hợp.
- [ ] 401/403/404/409/412/422/429 được phân biệt theo tình huống thực tế.
- [ ] Response headers `ETag`, `Location`, `Retry-After`, request correlation được document khi dùng.
- [ ] `Content-Type` và `Authorization` không bị mô tả sai như header parameter thường.
- [ ] Auth scheme dùng **`securitySchemes` và `security`**, có phân biệt security toàn API và từng operation.
- [ ] Server kiểm tra **tenant/resource authorization**, không coi OpenAPI security scheme là đủ.
- [ ] Các `$ref` trong `components` resolve đúng; không có parameter trùng không rõ nghĩa.
- [ ] Có mô tả **cache, retry, timeout, idempotency, pagination và async status** khi tác động consumer.
- [ ] Review **compatibility** khi đổi enum, default, required, URI, serialization, media type hoặc operationId.
- [ ] Có validation/lint cho OpenAPI và kiểm tra examples với schema.
- [ ] Có protocol contract tests cho status, headers và body.
- [ ] Có business/security tests cho permission, concurrency, partial failure và retry.
- [ ] Document được phát hành cùng code/SDK/mock đúng phiên bản, có quy trình tránh drift.

---

**Ghi nhớ:** Với OpenAPI, **`paths` xác định URI template**, mỗi **operation** gắn method với một hành vi cụ thể, **`parameters` xác định dữ liệu ở path/query/header/cookie**, **`requestBody` mô tả nội dung và media type gửi lên**, còn **`responses` xác định status, headers và body server có thể trả**. `components` và `$ref` giúp tái sử dụng hợp đồng, trong khi `securitySchemes`/`security` cho biết cơ chế xác thực. Nhưng đặc tả không tự thi hành phân quyền, idempotency, độ tin cậy hoặc ràng buộc nghiệp vụ. Một API có tài liệu tốt là API mà **client có thể viết request đúng, hiểu response/lỗi chính xác, xử lý retry an toàn và kiểm chứng được hành vi triển khai so với hợp đồng**.
