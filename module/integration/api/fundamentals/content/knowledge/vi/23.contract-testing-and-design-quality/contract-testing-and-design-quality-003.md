# Kiểm tra request và response theo schema của hợp đồng

## 1. Một API chạy được nhưng vẫn có thể vi phạm hợp đồng

Giả sử nhóm tích hợp phát hành Orders API. Tài liệu công bố rằng khi tạo đơn thành công, server trả HTTP **201 Created**, body JSON có **id**, **status**, **currency**, **items**, và header **Location**:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json

{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [{"sku": "sku_01", "quantity": 2}]
}
~~~

Response được hứa trong hợp đồng:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/ord_42
Content-Type: application/json

{
  "id": "ord_42",
  "externalOrderId": "P-42",
  "status": "CREATED",
  "currency": "VND",
  "items": [{"sku": "sku_01", "quantity": 2}],
  "createdAt": "2026-11-27T10:15:30Z"
}
~~~

Nhưng bản triển khai mới lại trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": 42,
  "state": "NEW",
  "items": [{"sku": "sku_01", "quantity": "2"}]
}
~~~

Một bài kiểm thử chỉ kiểm tra “HTTP không phải 500” có thể vẫn báo thành công. Thực tế API đã có nhiều sai lệch:

- **200** không khớp status **201** được công bố cho tạo tài nguyên.
- Thiếu header **Location** mà contract yêu cầu.
- **orderId** dạng số thay vì **id** dạng chuỗi.
- **state=NEW** thay vì field **status** với các giá trị enum đã công bố.
- **quantity** bị serialize thành chuỗi thay vì số nguyên.
- Thiếu **externalOrderId**, **currency** và **createdAt** bắt buộc trong response.

Nếu SDK đối tác được sinh từ OpenAPI, quá trình deserialize có thể lỗi, bỏ dữ liệu hoặc tạo hành vi khó dự đoán. **Schema validation** giúp phát hiện các khác biệt cấu trúc; **contract testing** giúp kiểm tra toàn bộ giao kèo HTTP chứ không chỉ một JSON body.

Bài **“Kiểm tra request và response theo schema của hợp đồng”** thuộc chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** của module **INTEGRATION_API_FUNDAMENTALS**. Module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống: từ request-response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, tương thích, bảo mật, độ tin cậy và hiệu năng. Bài này tập trung biến **hợp đồng máy đọc được** thành những phép kiểm thử đủ tin cậy để bảo vệ cả bên cung cấp và bên tích hợp.

**Sau bài học, người học có thể:**

1. Phân biệt **request schema validation**, **response schema validation** và **behavioral contract testing**.
2. Đọc và áp dụng constraints trong **OpenAPI 3.1 / JSON Schema 2020-12** cho các request/response.
3. Kiểm tra cả **status, path, query, headers, Content-Type, body, required/optional/nullability và enum**, không chỉ JSON hợp lệ.
4. Tạo **positive, negative, boundary và concurrency/failure tests**, có ánh xạ về từng operation.
5. Phân biệt lỗi **400/415/422** và các lỗi quyền, xung đột, quota, downstream theo hợp đồng.
6. Bảo vệ việc serialize dữ liệu: **int64, decimal, datetime, Unicode, arrays, unknown fields, oneOf/anyOf và readOnly/writeOnly**.
7. Thiết lập **provider contract tests**, **consumer verification**, kiểm tra tương thích và CI/release gates.
8. Hiểu điều **schema không chứng minh được**: authorization, idempotency, nhất quán nghiệp vụ, latency và side effects.

> **Nguyên tắc:** Một request hợp schema chưa chắc được phép xử lý; một response là JSON hợp lệ chưa chắc đúng hợp đồng. Phải kiểm tra **đúng schema ở đúng phương thức, đường dẫn, status, media type và ngữ cảnh**.

## 2. Bốn lớp kiểm tra cần phân biệt

Thay vì chỉ hỏi “JSON có parse được không?”, hãy chia thành bốn lớp:

| Lớp | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Cú pháp/transport** | HTTP request và representation có đọc được không? | JSON thiếu dấu đóng ngoặc, header sai, body quá lớn |
| **Schema/shape** | Dữ liệu có đúng kiểu, trường bắt buộc và constraints không? | quantity phải là integer tối thiểu 1 |
| **Hợp đồng HTTP** | Operation trả status, media type, header và body đúng mô tả không? | POST thành công phải trả 201 và Location |
| **Ngữ nghĩa/nghiệp vụ/bảo mật** | Caller được quyền và hành vi có đúng domain không? | Không tạo đơn trùng khi retry; tenant không đọc đơn của tenant khác |

Các lớp không độc lập tuyệt đối; ứng dụng có thể thiết kế một bộ test bao trùm nhiều lớp. Nhưng phân biệt giúp tránh kết luận quá mức:

- **Schema PASS** không chứng minh user có quyền truy cập.
- **HTTP 201 PASS** không chứng minh body đúng shape hoặc đơn đã commit.
- **Body đúng JSON Schema** không chứng minh payment không bị charge hai lần.
- **Contract tests PASS** không thay thế load tests, security tests hay monitoring.

### 2.1. Request và response có vai trò đối xứng nhưng trách nhiệm khác

**Request:** provider cần kiểm tra dữ liệu client gửi trước khi dùng để quyết định nghiệp vụ. Client SDK cũng có thể validate sớm để cải thiện trải nghiệm, nhưng **không được tin validation phía client là hàng rào bảo mật**.

**Response:** provider phải giữ output phù hợp hợp đồng đã công bố; consumer có thể kiểm tra để bảo vệ mình trước drift. Khi response sai, đó thường là **bug của provider hoặc mismatch hợp đồng**, không phải lỗi để đổ cho caller.

### 2.2. Contract tests và schema tests liên hệ thế nào?

**Schema test** là phép kiểm tra một đối tượng/biểu diễn so với schema. **Contract test** rộng hơn: chọn operation, gửi request, xác minh status/media type/headers, đối chiếu schema response và trong nhiều trường hợp kiểm tra cả nghĩa của tương tác.

Ví dụ server trả JSON body đúng nhưng **Content-Type: text/html**: một JSON Schema validator chỉ nhìn body vẫn PASS, trong khi contract HTTP có thể FAIL.

## 3. Bản đồ vị trí của schema trong OpenAPI

Một tài liệu OpenAPI có các nhóm thành phần khác nhau:

~~~text
OpenAPI document
  info / servers
  paths
    /v1/orders
      post
        parameters            -> header Idempotency-Key
        requestBody           -> application/json + CreateOrder schema
        responses
          201                 -> Location + application/json + Order schema
          400                 -> Problem schema nếu công bố
          401                 -> authentication error
          409                 -> conflict body
          422                 -> validation error
    /v1/orders/{orderId}
      get
        parameters            -> path orderId
        responses
          200                 -> ETag + application/json + Order schema
  components
    schemas
      CreateOrder
      Order
      Problem
    securitySchemes
~~~

### 3.1. Schema nào áp dụng cho request nào?

Không lấy một schema **Order** rồi dùng chung để kiểm tra mọi request. Ví dụ:

- **POST /v1/orders** nhận **CreateOrder** không có server-generated **id**.
- **GET /v1/orders/{id}** trả **Order** có **id**, **status**.
- **PATCH /v1/orders/{id}** có thể dùng **MergePatchOrder** với requiredness khác POST.
- **422** có thể trả **Problem Details**, không phải Order.
- **204 No Content** không được tự yêu cầu body Order vì response không có representation content.

### 3.2. Chọn theo cả status code và media type

Một operation có thể trả:

~~~text
POST /v1/orders
  -> 201 application/json          Order
  -> 400 application/problem+json  Problem
  -> 409 application/problem+json  Problem
  -> 422 application/problem+json  Problem
~~~

Một schema validator phải nhận **đúng schema của status/Content-Type thực tế**. Nếu chạy Order schema trên response **422**, nó sẽ báo sai, dù response 422 đúng Problem contract.

### 3.3. OAS 3.1 và JSON Schema 2020-12

OpenAPI 3.1 dùng **JSON Schema dialect tương thích JSON Schema Draft 2020-12** cho Schema Object, với các quy tắc bổ sung của OpenAPI. Các keyword như **type, properties, required, minLength, maximum, items, oneOf, allOf, additionalProperties** có nghĩa theo JSON Schema và dialect phù hợp.

**Chọn validator hỗ trợ đúng dialect**. Một tool chỉ hiểu OpenAPI 3.0 hoặc JSON Schema draft cũ có thể cho kết quả sai với **type: [string, 'null']**, **unevaluatedProperties**, các schema composition hoặc những tính năng mới.

### 3.4. Không đánh đồng validator của OpenAPI document với validator payload

- **Document validation:** File OpenAPI có đúng cấu trúc, reference và rules được đặc tả không?
- **Instance validation:** JSON request/response có khớp Schema Object tương ứng không?
- **HTTP contract validation:** Header, method, path, parameter serialization, status và media type có khớp operation không?

Cần cả ba lớp công cụ hoặc một test harness xử lý đầy đủ chúng.

## 4. Ví dụ OpenAPI 3.1 cho kiểm thử request và response

Một bản đặc tả rút gọn dùng xuyên suốt bài:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Contract Testing API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity]
      additionalProperties: false
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 1000
    CreateOrder:
      type: object
      required: [externalOrderId, currency, items]
      additionalProperties: false
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 100
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
          maxLength: 500
    Order:
      type: object
      required: [id, externalOrderId, status, currency, items, createdAt]
      properties:
        id:
          type: string
          minLength: 1
          readOnly: true
        externalOrderId:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
          readOnly: true
        currency:
          type: string
          enum: [VND, USD]
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        note:
          type: [string, 'null']
        createdAt:
          type: string
          format: date-time
          readOnly: true
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        errors:
          type: array
          items:
            type: object
            required: [path, reason]
            properties:
              path:
                type: string
              reason:
                type: string
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn hàng
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Đã tạo đơn
          headers:
            Location:
              required: true
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          description: Request sai cú pháp
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Thiếu hoặc sai credential
        '403':
          description: Không đủ quyền
        '409':
          description: Xung đột nghiệp vụ
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '415':
          description: Content-Type không được hỗ trợ
        '422':
          description: Dữ liệu hợp cú pháp nhưng không thỏa ràng buộc
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '429':
          description: Giới hạn tốc độ hoặc quota
        '503':
          description: Dịch vụ tạm không sẵn sàng
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
      responses:
        '200':
          description: Đơn có thể đọc
          headers:
            ETag:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Thiếu hoặc sai credential
        '403':
          description: Không đủ quyền
        '404':
          description: Không có tài nguyên có thể cung cấp
~~~

Đây là **hợp đồng ví dụ để học**, không phải chuẩn bắt buộc mọi API. Đặc tả có thể mở rộng thêm **examples, scopes, 429/503 bodies, error codes, PATCH, pagination, headers** và các policies khác khi nhu cầu thực tế đòi hỏi.

### 4.1. Đọc các ràng buộc quan trọng

- **CreateOrder.required**: request phải có **externalOrderId**, **currency**, **items**.
- **additionalProperties: false**: CreateOrder và OrderItem không chấp nhận member ngoài danh sách schema cho phép.
- **items.minItems: 1**: danh sách items không được rỗng.
- **quantity.type: integer**, **minimum: 1**: quantity=0, -2, "2" đều không phù hợp, với cách serialize JSON đã công bố.
- **note.type: [string, 'null']**: note có thể vắng mặt vì không nằm trong required; nếu có thì có thể là string hoặc null.
- **Order.required**: response 201/200 phải có **id**, **status**, **createdAt** bên cạnh các field khác.
- **response headers.Location.required: true**: riêng 201 phải có Location theo hợp đồng.
- **Problem**: lỗi có shape khác Order và được chọn theo status/media type.

### 4.2. Các giới hạn của ví dụ

- **format: date-time** mô tả cách biểu diễn thời gian, nhưng **format trong JSON Schema có thể chỉ là annotation**; muốn assert RFC 3339 phải cấu hình validator hỗ trợ format assertion hoặc kiểm tra riêng.
- **readOnly** không có nghĩa runtime validator bất kỳ sẽ tự loại bỏ field đó khỏi request; phải hiểu chiều request/response và cách công cụ xử lý annotations.
- **Idempotency-Key** được mô tả là required, nhưng schema không tự lưu key hoặc ngăn double insert.
- **bearerAuth** yêu cầu caller có credential, nhưng không chứng minh tenant authorization.
- **additionalProperties: false** chỉ được áp dụng tại nơi có khai báo, không tự đóng toàn bộ mọi nested response object.
- OpenAPI **không tự quyết định** request bị giới hạn tốc độ, timeout hay conflict nghiệp vụ.

## 5. Dùng một pipeline kiểm tra đúng thứ tự

Một request đi qua nhiều lớp xử lý:

~~~mermaid
flowchart TD
    A["HTTP request đến gateway/server"] --> B["Giới hạn kích thước, cú pháp và media type"]
    B --> C["Xác thực caller"]
    C --> D["Chọn operation theo method/path"]
    D --> E["Parse path/query/header/body theo contract"]
    E --> F["Validate schema và constraints"]
    F --> G["Phân quyền theo tenant/resource/field"]
    G --> H["Kiểm tra domain invariants và concurrency"]
    H --> I["Commit/execute operation"]
    I --> J["Build response đúng status+headers+body"]
    J --> K["Response conformance test / telemetry có kiểm soát"]
~~~

Sơ đồ là **mô hình logic**, không áp đặt một thứ tự duy nhất cho mọi framework. Một số hệ thống route trước authentication; tầng gateway có thể giới hạn request size trước auth; resource authorization có thể cần lấy dữ liệu; **HTTP preconditions** có thứ tự đánh giá chuẩn; và response validation có thể chỉ chạy trong CI/staging vì chi phí production.

### 5.1. Đừng tính validation schema là authorization

Dữ liệu có thể đúng schema nhưng caller không có quyền:

~~~http
GET /v1/orders/ord_other_tenant HTTP/1.1
Authorization: Bearer <token-tenant-A>
~~~

**orderId** là string hợp lệ không làm đơn của tenant B trở thành tài nguyên được phép đọc. Runtime vẫn phải authorize theo principal, tenant và ownership.

### 5.2. Đừng tự biến mọi failure thành 422

Các lỗi có nguyên nhân khác nhau:

| Tình huống | Status thường phù hợp | Lớp lỗi |
| --- | --- | --- |
| JSON body sai cú pháp | **400 Bad Request** | Parsing/syntax |
| Content-Type không được hỗ trợ | **415 Unsupported Media Type** | Representation/media type |
| JSON hợp cú pháp nhưng sai schema semantic validation | **422 Unprocessable Content**, hoặc **400** theo policy | Schema/validation |
| Token thiếu hoặc sai | **401 Unauthorized** | Authentication |
| Đúng token nhưng không đủ quyền | **403 Forbidden** hoặc 404 để che tồn tại | Authorization |
| Tài nguyên không tìm thấy/không thể cung cấp | **404 Not Found** | Routing/domain visibility |
| State transition/unique business conflict | **409 Conflict** theo contract | Domain |
| If-Match hiện tại không khớp | **412 Precondition Failed** | HTTP precondition |
| Thiếu điều kiện mà endpoint bắt buộc | **428 Precondition Required** | HTTP policy |
| Giới hạn request/quota | **429 Too Many Requests** | Admission control |
| Dịch vụ tạm quá tải | **503 Service Unavailable** | Capacity/availability |

Không có quy tắc HTTP yêu cầu mọi vi phạm JSON Schema trả 422; **hãy chọn và công bố nhất quán**, kể cả error body và hành động client cần làm.

## 6. Request validation không chỉ có JSON body

Một HTTP operation có thể nhận dữ liệu từ:

1. **Path parameter**: orderId.
2. **Query parameters**: pageSize, cursor, filter, sort.
3. **Request headers**: Idempotency-Key, If-Match, Accept, Authorization.
4. **Cookie parameters** nếu API dùng.
5. **Request body**: JSON, form, multipart, binary hoặc media type khác.

Một tool chỉ chạy JSON Schema trên body **không kiểm tra đầy đủ request contract**.

### 6.1. Path parameter

~~~http
GET /v1/orders/ord_42 HTTP/1.1
~~~

OpenAPI có thể khai báo:

~~~yaml
- name: orderId
  in: path
  required: true
  schema:
    type: string
    minLength: 1
~~~

Path parameter được parse/percent-decode theo URI rules của router/HTTP stack trước khi áp schema; không lấy raw path string rồi so trực tiếp với regex cho JSON. Phải xử lý path traversal, encoded separators, ambiguous normalization và authorization trong application/security layer.

### 6.2. Query parameter và serialization

~~~http
GET /v1/orders?pageSize=50&status=CREATED HTTP/1.1
~~~

Ví dụ khai báo:

~~~yaml
- name: pageSize
  in: query
  required: false
  schema:
    type: integer
    minimum: 1
    maximum: 100
- name: status
  in: query
  required: false
  schema:
    type: string
    enum: [CREATED, CONFIRMED, CANCELLED]
~~~

Wire value **pageSize=50** đi qua query string là text và được **parse theo parameter serialization**, rồi validate như integer. Đừng áp “kiểu JSON string” lên raw query và kết luận trang số 50 sai.

Ngược lại, **pageSize=fifty** hoặc **pageSize=1000** phải bị từ chối theo contract nếu parameter được cung cấp.

### 6.3. Repeated và array parameters

Các trường hợp:

~~~text
?status=CREATED&status=CONFIRMED
?status=CREATED,CONFIRMED
~~~

có semantics khác nhau tùy **style/explode** và backend parser. Nếu API hỗ trợ multi-status filter, phải định nghĩa serialization rõ trong OpenAPI; không để framework A lấy giá trị đầu còn framework B lấy giá trị cuối.

### 6.4. Header parameters

~~~http
Idempotency-Key: order-P-42-intent-1
~~~

Schema có thể ràng buộc độ dài/type, nhưng còn cần quy tắc nghiệp vụ: **cùng key + cùng intent**, scope theo caller/tenant, handling key conflict và retention. Header name theo HTTP là **case-insensitive**, vì vậy không nên fail chỉ vì client gửi **idempotency-key** thay cho **Idempotency-Key**.

### 6.5. Authorization và Accept không phải hai string bất kỳ

**Authorization** không được xử lý như “có header dài hơn 1 ký tự là hợp lệ”; phải verify token/credential và quyền. **Accept** dùng quy tắc content negotiation, có thể ảnh hưởng media type của response. Nếu client không chấp nhận representation nào server có thể cung cấp, API cần behavior theo HTTP/content negotiation policy, có thể trả **406 Not Acceptable** nếu appropriate.

### 6.6. Missing vs empty ở query/header

Thiếu query parameter **pageSize** khác với **pageSize=**. Missing Idempotency-Key khác header có value rỗng. Requiredness ở OpenAPI không tự giải thích mọi semantic default; cần test rõ request parser và chuẩn hóa đầu vào.

## 7. Content-Type và parsing: kiểm tra trước schema instance

### 7.1. JSON hợp lệ nhưng media type sai

~~~http
POST /v1/orders HTTP/1.1
Content-Type: text/plain

{"externalOrderId":"P-42","currency":"VND","items":[{"sku":"sku_01","quantity":2}]}
~~~

Body trông là JSON, nhưng **text/plain** không phù hợp requestBody chỉ công bố **application/json**. Server có thể trả **415 Unsupported Media Type**, không nên tự parse mọi text thành JSON nếu contract không cho phép.

### 7.2. application/json nhưng JSON lỗi cú pháp

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"externalOrderId":"P-42","items":[}
~~~

Đây là lỗi **parsing/representation syntax**, thường trả **400 Bad Request**. JSON Schema validator chưa có JSON instance hợp lệ để kiểm tra.

### 7.3. Body hợp JSON syntax nhưng sai schema

~~~json
{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [
    {"sku": "sku_01", "quantity": "2"}
  ]
}
~~~

**quantity** là chuỗi, trong khi schema yêu cầu **integer**. Không coi đây là request đúng chỉ vì một framework đã tự **coerce** chuỗi thành số. Nếu server có chủ đích chấp nhận coercion, phải xem lại hợp đồng wire/validation và tài liệu hóa rõ.

### 7.4. Media type có parameters

~~~http
Content-Type: application/json; charset=utf-8
~~~

Cần dùng parser media type đúng; không so toàn chuỗi với **application/json** một cách máy móc rồi từ chối các tham số hợp lệ theo policy. Với JSON, charset encoding phải được xử lý theo chuẩn JSON/HTTP, không tùy tiện decode thành một kiểu bất kỳ.

### 7.5. Không phải body nào cũng là JSON

OpenAPI có thể mô tả **multipart/form-data**, **application/x-www-form-urlencoded**, **application/octet-stream** hoặc **application/problem+json**. Công cụ cần chọn validator/decoder tương ứng. Không lấy JSON Schema validator rồi thử chạy trực tiếp trên bytes PDF/upload mà không có hợp đồng biểu diễn thích hợp.

### 7.6. Kích thước và độ sâu phải có giới hạn độc lập

Một JSON body có thể hợp schema nhưng lớn bất thường hoặc lồng quá sâu theo cách gây tiêu tốn CPU/memory. Cần max body bytes, parser depth, timeout và resource budget. Các constraints như **maxItems** hữu ích nhưng không thay thế protection ở transport và gateway.

## 8. Required, optional, null, rỗng và default

Đây là nhóm gây nhiều lỗi giữa SDK client và backend.

### 8.1. Required nghĩa là member phải xuất hiện

Schema:

~~~json
{
  "type": "object",
  "required": ["externalOrderId"],
  "properties": {
    "externalOrderId": {"type": "string", "minLength": 1}
  }
}
~~~

Một instance:

~~~json
{}
~~~

không hợp vì **externalOrderId** vắng mặt.

Instance sau có member nhưng sai constraint:

~~~json
{"externalOrderId": ""}
~~~

vì minLength=1.

### 8.2. Optional không đồng nghĩa nullable

Schema:

~~~json
{
  "type": "object",
  "properties": {
    "note": {"type": "string"}
  }
}
~~~

Cho phép:

~~~json
{}
~~~

và:

~~~json
{"note":"Giao giờ hành chính"}
~~~

nhưng **không cho phép**:

~~~json
{"note": null}
~~~

trừ khi thêm **null** vào type hoặc schema combinator tương ứng.

### 8.3. Nullable trong OAS 3.1

~~~json
{
  "type": "object",
  "properties": {
    "note": {
      "type": ["string", "null"],
      "maxLength": 500
    }
  }
}
~~~

Cho phép **note vắng mặt, null hoặc string tối đa 500 ký tự**. Keyword **maxLength** chỉ áp dụng khi instance là string, không khiến null tự bị lỗi.

OpenAPI 3.0 có cách biểu diễn khác với **nullable: true**; khi dùng OAS 3.1, ưu tiên cú pháp JSON Schema dialect phù hợp. Đừng đưa **nullable: true** kiểu 3.0 vào OAS 3.1 rồi mặc định validator Draft 2020-12 sẽ hiểu.

### 8.4. Empty array khác absent và null

~~~json
{"items":[]}
~~~

Với schema **minItems: 1**, đây là array đúng type nhưng **không hợp constraint**. **items: null** thì sai type, còn items vắng mặt vi phạm **required**.

### 8.5. Số 0 và false là giá trị hợp lệ theo type

~~~json
{"quantity":0}
~~~

Lỗi vì **minimum: 1**, không phải vì 0 bị xem như missing. Tương tự **false** là boolean có mặt, không được xem như field vắng mặt bởi logic “if (!value)”.

### 8.6. default không phải câu lệnh tự động điền dữ liệu

Một schema:

~~~json
{
  "type": "integer",
  "default": 50,
  "minimum": 1,
  "maximum": 100
}
~~~

Keyword **default** trong JSON Schema đóng vai trò annotation; JSON Schema validation **không bắt buộc tự chèn 50** vào instance khi field vắng mặt. Một framework có thể cấu hình defaulting nhưng đó là **hành vi implementation**, phải được công bố và test.

### 8.7. readOnly/writeOnly ảnh hưởng request/response direction

Một property **readOnly** có thể xuất hiện trong response và không nên được consumer gửi làm giá trị cập nhật có thẩm quyền; **writeOnly** dùng cho dữ liệu request mà không nên trả về. Ý nghĩa và requiredness khi dùng trong OpenAPI sẽ được phân tích riêng vì đây là nguồn sai khác rất thường gặp giữa generators.

## 9. Số nguyên, thập phân và độ chính xác

### 9.1. Integer là kiểu JSON number có giá trị nguyên

JSON có number, không có kiểu int32/int64 ở cú pháp. JSON Schema **type: integer** áp dụng cho giá trị JSON số nguyên về mặt toán học; một validator có thể chấp nhận numeric token **2.0** như integer nếu số không có phần thập phân về giá trị, tùy cách parser giữ representation.

Không dùng **regex trên JSON text** thay thế JSON Schema semantics nếu hợp đồng không yêu cầu cú pháp chữ số cụ thể.

### 9.2. int64 và JavaScript safe integer

Một số backend serialize identifier hoặc counter 64-bit:

~~~json
{"orderSequence": 9007199254740993}
~~~

Giá trị này vượt **Number.MAX_SAFE_INTEGER = 9007199254740991** của JavaScript. Dù JSON hợp cú pháp và schema dùng integer, client JS parse thành Number có thể **mất chính xác**.

Nếu cần giữ nguyên identifier lớn, cân nhắc wire format dạng string:

~~~json
{"orderSequence": "9007199254740993"}
~~~

và công bố schema/type tương ứng. Không tự đổi một field đang là number sang string mà bỏ qua compatibility của clients cũ.

### 9.3. Decimal money không nên dùng float thiếu kiểm soát

Ví dụ:

~~~json
{"amount": "125000.50", "currency": "VND"}
~~~

Dùng chuỗi decimal có quy tắc hoặc integer minor units theo currency có thể phù hợp hơn khi yêu cầu chính xác. Schema cần mô tả **type, pattern/range, precision và unit**. Validation cũng cần kiểm tra currency/amount business rules, không chỉ chuỗi khớp pattern.

### 9.4. NaN, Infinity và negative zero

**NaN/Infinity** không là number hợp lệ của JSON theo RFC 8259. Parser nên từ chối hoặc xử lý như lỗi cú pháp theo chính sách. **-0** có thể parse thành số không; nếu nghiệp vụ coi dấu âm của zero có nghĩa đặc biệt, schema type=number không tự thể hiện được semantics đó.

### 9.5. minimum, maximum và multipleOf

~~~json
{
  "type": "number",
  "minimum": 0,
  "exclusiveMaximum": 100,
  "multipleOf": 0.01
}
~~~

Một validator đúng cần xử lý giá trị số theo semantics JSON Schema, không dùng float nhị phân ngây thơ rồi tự kết luận **0.3** không chia hết **0.01** do sai số máy. Với tiền và precision, cần kiểm thử trên thư viện decimal phù hợp.

## 10. Chuỗi, Unicode và thời gian

### 10.1. minLength/maxLength không đo byte UTF-8

JSON Schema độ dài string được diễn giải theo **Unicode code points** theo quy tắc của JSON Schema, không phải số byte UTF-8 hoặc số UTF-16 code units của từng ngôn ngữ. Một chuỗi có dấu hoặc emoji có thể khác đáng kể giữa byte length và character/code point length.

Test với tiếng Việt có dấu, ký tự emoji, tổ hợp dấu và các input Unicode hợp lệ; đừng tự dùng một thư viện length của runtime làm thước đo tương đương chuẩn nếu nó đếm đơn vị khác.

### 10.2. pattern là regex nhưng cần biết flavor

~~~json
{
  "type": "string",
  "pattern": "^[A-Z]{3}-[0-9]{4}$"
}
~~~

Ví dụ chấp nhận **ORD-0042** và từ chối **ord-0042**. JSON Schema pattern sử dụng một cú pháp regex theo khuyến nghị ECMA-262, nhưng mức hỗ trợ của validators có thể khác nhau; nên dùng tập con ổn định và kiểm thử các client languages.

### 10.3. format date-time

~~~json
{
  "type": "string",
  "format": "date-time"
}
~~~

Giá trị ví dụ:

~~~json
"2026-11-27T10:15:30Z"
~~~

Cần phân biệt **schema annotation/format assertion** và kiểm tra nghiệp vụ: một ngày hợp RFC 3339 vẫn có thể **nằm ngoài cửa sổ được phép** hoặc không thỏa deadline quy trình. Đừng khẳng định định dạng date-time đã bảo đảm thời gian hiện tại/hạn token.

### 10.4. Không tùy tiện dùng timezone địa phương

Các mốc instant trao đổi qua API nên có timezone/offset rõ; nếu contract dùng UTC, ví dụ cần có **Z** hoặc định dạng tương thích. **Date-only** như ngày sinh hoặc ngày hóa đơn thường có ý nghĩa lịch, không giống instant trong timezone.

### 10.5. Email, URI và format khác

Keyword **format: email/uri/uuid** không phải mọi validator đều assert mặc định. Nếu format ảnh hưởng acceptance ở server, xác định rõ **format assertion mode**, phụ thuộc thư viện và negative tests. UUID syntax hợp lệ không chứng minh resource tồn tại; email syntax hợp lệ không chứng minh mailbox thực sự nhận thư.

### 10.6. Unicode normalization

Hai chuỗi nhìn giống nhau có thể dùng code points khác nhau. JSON Schema **không tự NFC-normalize input**. Nếu domain key/name cần normalization hoặc case folding, quyết định quy tắc trước validation/dedup và test nhất quán ở mọi tầng.


## 11. Objects, nested arrays và constraints ở nhiều cấp

Một request hợp lệ:

~~~json
{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [
    {"sku": "sku_01", "quantity": 2},
    {"sku": "sku_02", "quantity": 1}
  ],
  "note": null
}
~~~

Validator cần kiểm tra root **object**, required members, enum currency, items array **1..100** phần tử, từng item có sku/quantity đúng type và giới hạn, cùng rule unknown fields. Chỉ kiểm tra root có property tên **items** là chưa đủ.

### 11.1. additionalProperties: false là quyết định công khai

~~~json
{
  "type": "object",
  "required": ["sku", "quantity"],
  "additionalProperties": false,
  "properties": {
    "sku": {"type": "string"},
    "quantity": {"type": "integer"}
  }
}
~~~

Một instance:

~~~json
{"sku":"sku_01","quantity":2,"isAdmin":true}
~~~

sai schema vì có unknown property. Rule này hữu ích để phát hiện typo và overposting. Nhưng **additionalProperties: false** trong schema **response** cũng có thể khiến SDK/consumer validator strict từ chối field mới trong tương lai. Đừng đóng mọi response object mà không xét chính sách tương thích.

### 11.2. Unknown request fields: ba lựa chọn

- **Reject:** lỗi rõ, giúp ngăn typo và mass assignment.
- **Ignore:** khoan dung nhưng có thể che bug client vì field không được áp dụng.
- **Extension fields:** chấp nhận một namespace/map đã ràng buộc kiểu và kích thước.

Chọn chính sách, công bố và test nhất quán. Nếu spec cấm unknown fields nhưng runtime âm thầm bỏ qua, đã có **contract drift**.

### 11.3. uniqueItems không đồng nghĩa unique business key

~~~json
{
  "type": "array",
  "uniqueItems": true,
  "items": {"type": "string"}
}
~~~

**uniqueItems** loại JSON values giống nhau. Nhưng hai line items có cùng sku và quantity khác nhau có thể là hai JSON objects khác nhau; JSON Schema không tự kết luận **sku phải duy nhất**. Quy tắc nghiệp vụ đó cần custom validation/thiết kế model phù hợp.

### 11.4. Ràng buộc nhiều trường

Một schema có thể yêu cầu **pickupLocationId** khi **deliveryMethod=PICKUP**:

~~~json
{
  "type": "object",
  "required": ["deliveryMethod"],
  "properties": {
    "deliveryMethod": {"enum": ["PICKUP", "SHIPPING"]},
    "pickupLocationId": {"type": "string"},
    "shippingAddress": {"type": "string"}
  },
  "if": {
    "properties": {"deliveryMethod": {"const": "PICKUP"}},
    "required": ["deliveryMethod"]
  },
  "then": {"required": ["pickupLocationId"]},
  "else": {"required": ["shippingAddress"]}
}
~~~

**if/then/else**, **dependentRequired** và composition có thể biểu diễn nhiều cross-field conditions. Tuy nhiên, schema này không biết pickupLocationId có tồn tại, thuộc tenant đúng hoặc đang mở cửa.

### 11.5. Map fields và property names

Một field labels có thể là map:

~~~json
{"labels":{"department":"support","priority":"normal"}}
~~~

Có thể dùng **additionalProperties: {type: string}**, **patternProperties**, **propertyNames**, **maxProperties** để giới hạn kiểu/keys. Nhưng vẫn cần max payload bytes và resource budgets để chặn input quá lớn hoặc nested quá sâu.

## 12. oneOf, anyOf, allOf và discriminator

### 12.1. oneOf nghĩa là đúng một schema khớp

~~~json
{
  "oneOf": [
    {
      "type": "object",
      "required": ["kind", "orderId"],
      "properties": {
        "kind": {"const": "OrderCreated"},
        "orderId": {"type": "string"}
      }
    },
    {
      "type": "object",
      "required": ["kind", "reason"],
      "properties": {
        "kind": {"const": "OrderRejected"},
        "reason": {"type": "string"}
      }
    }
  ]
}
~~~

Instance phải khớp **chính xác một** nhánh. Nếu schema của các nhánh overlap, một instance khớp cả hai sẽ **không** hợp oneOf.

### 12.2. anyOf và allOf

- **anyOf:** ít nhất một subschema đúng.
- **allOf:** tất cả subschemas đúng.
- **oneOf:** chính xác một subschema đúng.

Dùng đúng toán tử khi contract chứa polymorphic payloads. Không dùng oneOf chỉ vì “trông giống union” mà bỏ qua khả năng overlap.

### 12.3. OpenAPI discriminator không thay thế validation

**discriminator** hỗ trợ ánh xạ subtype trong các công cụ OpenAPI, nhưng không tự làm JSON instance hợp schema khi subschema constraints sai. Test phải chạy **oneOf/anyOf** thật, không chỉ đọc field kind rồi bỏ qua ràng buộc còn lại.

### 12.4. Composition với additionalProperties

Khi dùng **allOf** để ghép object schemas, một subschema đặt **additionalProperties: false** có thể từ chối properties được định nghĩa ở subschema khác. JSON Schema 2020-12 có **unevaluatedProperties** để hỗ trợ một số mô hình composition, nhưng cần validator đúng dialect và tests.

## 13. readOnly, writeOnly và schema dùng hai chiều

### 13.1. Cùng một Order schema có thể gây nhầm

~~~yaml
Order:
  type: object
  required: [id, status, createdAt]
  properties:
    id:
      type: string
      readOnly: true
    status:
      type: string
      readOnly: true
    createdAt:
      type: string
      format: date-time
      readOnly: true
    customerNote:
      type: string
    internalSecret:
      type: string
      writeOnly: true
~~~

Trong OpenAPI, **readOnly** định hướng property cho response, **writeOnly** cho request. Khi một property readOnly thuộc required, tính bắt buộc áp ở **response**; với writeOnly thuộc required thì áp tương ứng ở **request**.

### 13.2. JSON Schema validator thông thường không tự hiểu direction

Các keyword readOnly/writeOnly có tính chất annotation trong JSON Schema. Một validator chỉ nhìn JSON Schema không biết đang kiểm tra request hay response, cũng không nhất thiết enforce requiredness theo chiều OpenAPI.

Có thể chọn:

- **OpenAPI-aware validator** cấu hình context request/response.
- **Schemas tách biệt** như CreateOrder, UpdateOrderPatch và OrderResponse.
- **Negative tests** xác minh id/status từ client không bị dùng để sửa field server-managed, writeOnly secrets không được echo.

### 13.3. Không lấy annotation làm bảo mật

Nếu framework tự bind request body vào database entity, caller có thể thử:

~~~json
{
  "externalOrderId": "P-42",
  "currency": "VND",
  "items": [{"sku": "sku_01", "quantity": 2}],
  "tenantId": "tenant-other",
  "status": "CONFIRMED"
}
~~~

Một API có **additionalProperties: false** phải từ chối unknown fields; ngoài ra vẫn cần **DTO allowlist, resource authorization và domain rules**, không chỉ tin readOnly/description. Đây là nguy cơ mass assignment/overposting.

### 13.4. Tách hướng có thể giảm nhầm lẫn

~~~text
CreateOrderRequest   -> externalOrderId, currency, items, note
OrderResponse        -> id, externalOrderId, status, createdAt, ...
OrderMergePatch      -> chỉ các field được phép sửa
ProblemResponse      -> type, title, status, code, errors
~~~

Dùng component chung cho Item, Money hay Address nếu ổn, nhưng không buộc mọi representation chia cùng requiredness.

## 14. Response validation phải chọn đúng status, headers và media type

Một test response cần hỏi:

1. **Status** có được operation công bố không?
2. **Content-Type** có phù hợp body và response content map không?
3. **Headers** bắt buộc có đủ, values hợp lệ không?
4. **Body** hợp schema của đúng **status + media type** không?
5. Headers/body có tuân HTTP semantics, ví dụ 201 Location hoặc 204 không content?
6. Error response có tuân Problem Details/error contract, tránh leak không?
7. Hành vi nghiệp vụ thực đã commit và quyền có đúng không?

### 14.1. Status sai dù body đúng

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id":"ord_42",
  "externalOrderId":"P-42",
  "status":"CREATED",
  "currency":"VND",
  "items":[{"sku":"sku_01","quantity":2}],
  "createdAt":"2026-11-27T10:15:30Z"
}
~~~

Body có thể hợp Order schema. Nhưng nếu **POST** contract chỉ mô tả **201** cho tạo đơn thành công và không công bố 200 cho trường hợp này, **status/operation contract mismatch** vẫn phải bị phát hiện.

### 14.2. 201 đúng status nhưng thiếu Location

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "id":"ord_42",
  "externalOrderId":"P-42",
  "status":"CREATED",
  "currency":"VND",
  "items":[],
  "createdAt":"2026-11-27T10:15:30Z"
}
~~~

Response này thiếu **Location** bắt buộc theo ví dụ OpenAPI. Ngoài ra items=[] có thể vi phạm nghiệp vụ. Riêng **Order schema** trong ví dụ chưa có **minItems** ở response, nên một validator chạy chỉ schema đó vẫn có thể **PASS items=[]**. Đây là minh họa **schema chỉ kiểm được những ràng buộc thực sự đã công bố**.

### 14.3. Headers có syntax riêng

Header names HTTP **case-insensitive**. **Content-Type: application/json; charset=utf-8** không nhất thiết là vi phạm nếu policy cho phép. **Location** là URI reference cần semantics tương ứng; **ETag** dùng cú pháp entity-tag; **Retry-After** có thể dùng delta-seconds hoặc HTTP-date.

Đừng chỉ dùng JSON Schema **type: string** cho header rồi kết luận mọi value đều đúng nghĩa.

### 14.4. Gateway tạo response cũng phải tuân hợp đồng

Một 422 của backend có thể là Problem JSON, nhưng một 429 của API gateway hoặc 503 của load balancer có thể trả HTML. Nếu docs hứa mọi error response dùng **application/problem+json**, cần test cả các tầng đó; nếu không thể đảm bảo, SDK phải có fallback dựa trên **status/Content-Type**.

## 15. 204, 304, 202 và những response không có JSON Order

### 15.1. 204 No Content

~~~http
HTTP/1.1 204 No Content
ETag: "order-42-v8"
~~~

**204** không có message content. Không được cố parse JSON body Order hoặc yêu cầu id trong body 204. Nếu backend thực tế gửi JSON body cho 204 thì vi phạm HTTP semantics.

### 15.2. 304 Not Modified

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-42-v8"
Cache-Control: private, no-cache
~~~

**304** không mang representation content. Một cache có thể dùng stored body theo quy tắc revalidation; không coi body trống của 304 là resource rỗng.

### 15.3. 202 Accepted

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/job_42

{
  "jobId": "job_42",
  "state": "queued",
  "statusUrl": "/v1/jobs/job_42"
}
~~~

**202** có thể trả **JobAccepted schema**, không phải Order schema. API chỉ nhận yêu cầu để xử lý; job có thể thất bại sau đó. Test cần kiểm tra status endpoint và async workflow.

### 15.4. 201 theo HTTP khác một contract 201 cụ thể

HTTP không bắt buộc mọi response 201 đều có JSON Order body, nhưng **OpenAPI ví dụ ở bài này yêu cầu Location và body Order**. Phân biệt nghĩa vụ từ HTTP với nghĩa vụ mà một provider tự công bố.

### 15.5. HEAD không có representation body

**HEAD** cung cấp metadata tương ứng GET theo HTTP semantics khi được hỗ trợ, nhưng không truyền body. Không chạy GET response-body validation trên một HEAD response trống mà không xét phương thức.

## 16. Problem Details và kiểm thử error schema

### 16.1. Error response là phần bắt buộc của thiết kế hợp đồng

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_422_a1

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Dữ liệu đơn hàng không hợp lệ",
  "status": 422,
  "detail": "Có trường không thỏa ràng buộc.",
  "code": "VALIDATION_FAILED",
  "errors": [
    {"path": "/items/0/quantity", "reason": "MUST_BE_POSITIVE_INTEGER"}
  ]
}
~~~

Các members **type, title, status, detail** thuộc RFC 9457 Problem Details; **code/errors** là extensions theo hợp đồng ví dụ. Phải công bố những extensions client cần dựa vào, không coi chúng là thuộc tính bắt buộc của mọi Problem.

### 16.2. Body status và HTTP status phải nhất quán

Một response HTTP 422 với JSON **"status": 500** vẫn có thể khớp schema chỉ yêu cầu integer, nhưng **vi phạm semantic contract**. Cần assertion so hai giá trị và kiểm tra code/reason theo error catalog.

### 16.3. Lỗi theo field path

~~~json
{
  "errors": [
    {"path": "/items/0/quantity", "reason": "MUST_BE_POSITIVE_INTEGER"}
  ]
}
~~~

Nếu dùng **JSON Pointer**, phải định nghĩa escaping ký tự **~** và **/**, cũng như cách biểu diễn lỗi query/header. Không mặc định mọi server error path tuân JSON Pointer nếu contract chưa công bố.

### 16.4. Không leak dữ liệu lỗi nội bộ

Schema có thể cho extra fields, nên một payload lỡ chứa **SQL exception, raw token, password hoặc tenant data** vẫn có thể PASS basic schema. Cần security tests và response allowlist/redaction. Không echo nguyên request nhạy cảm vào public validation error.

### 16.5. Authentication, authorization và gateway errors

401/403/404/429/503 cũng cần negative tests. Nếu một lỗi được tạo trước khi tới application, cần cấu hình proxy/gateway để đáp ứng contract hoặc công bố fallback hợp lý cho SDK. Không giả định mọi lỗi đều có JSON body.

## 17. Kiểm tra request phía server và tránh coercion ngoài hợp đồng

Pseudocode:

~~~text
handleCreateOrder(httpRequest):
    limitIncomingBytesAndDecodeSafely(httpRequest)
    actor = authenticate(httpRequest)
    route = resolveOperation("POST", "/v1/orders")
    assertSupportedMediaType(httpRequest.contentType, route)

    rawPayload = parseJson(httpRequest.body)
    rejectAmbiguousDuplicateKeysAccordingToPolicy(rawPayload)

    request = validateAgainstSchema(
        rawPayload,
        schema = CreateOrder,
        dialect = "OpenAPI 3.1 / JSON Schema 2020-12",
        direction = "request"
    )

    key = parseAndValidateHeader(httpRequest, "Idempotency-Key")
    authorize(actor, "orders:create", request)
    validateDomainRules(request)

    order = commitWithIdempotency(actor, key, request)
    return build201Response(order)
~~~

Đây là pseudocode, không áp đặt thứ tự middleware duy nhất cho mọi framework. Cấu hình parser, authentication, tenant isolation, HTTP preconditions và rate limit cần phối hợp theo hệ thống cụ thể.

### 17.1. Validator cần đúng dialect

Một validator chỉ hỗ trợ Draft 7 không nên được xem là đã kiểm thử đầy đủ schema OAS 3.1 dùng **type union, unevaluatedProperties, if/then** và các keywords 2020-12. Chọn đúng phiên bản và test cả các keyword khó.

### 17.2. Không tự biến string thành number trong JSON body

Nếu body gửi:

~~~json
{"quantity":"2"}
~~~

một framework có chế độ **coerce string to integer** có thể accept. Nhưng nếu public JSON contract yêu cầu integer, runtime đã accept ngoài schema. Query parameters cần deserialize từ URI text, còn JSON body đã có JSON types; hai trường hợp **không nên bị trộn lẫn**.

### 17.3. Schema đúng chưa chứng minh authorization

Sau validation vẫn cần actor permissions, tenant ownership, database constraints, idempotency, transaction và request cost limits. Không lấy schema validator làm lớp bảo mật duy nhất.

### 17.4. Validate trước side effect không mong muốn

Request quantity=-3 bị 422 **không nên gọi Payment API để giữ tiền** rồi mới từ chối. Nếu domain workflow có side effects, validation/admission boundaries phải được thiết kế để một request bị reject không gây mutation trái hợp đồng.


## 18. Mẫu kiểm tra response theo contract đã publish

Một response harness có thể kiểm tra theo thứ tự logic sau:

~~~text
assertResponseMatchesContract(request, response, openapi):
    operation = resolveOperation(request.method, request.path, openapi)
    responseSpec = matchResponseStatus(operation.responses, response.status)

    assertAllowedStatus(response.status, responseSpec)
    assertRequiredHeaders(response.headers, responseSpec.headers)

    if request.method == "HEAD" or response.status in [204, 304]:
        assertNoRepresentationContent(response)
        return

    contentSpec = matchMediaType(
        response.headers.ContentType,
        responseSpec.content
    )

    instance = decodeBodyByMediaType(response.body, contentSpec)
    validateJsonSchema(
        instance,
        contentSpec.schema,
        direction = "response",
        dialect = "JSON Schema 2020-12"
    )

    assertSemanticInvariants(request, response, instance)
~~~

Đây là pseudocode, không bao quát mọi trường hợp HTTP như 1xx, CONNECT, response streaming hoặc multipart. Mục tiêu là tránh cách kiểm sai như **mọi 2xx đều dùng Order schema**, **mọi error đều có JSON body**.

### 18.1. Chọn đúng operation khi có route parameters

Request thực:

~~~http
GET /v1/orders/ord_42 HTTP/1.1
~~~

Phải ánh xạ tới operation trong spec:

~~~text
GET /v1/orders/{orderId}
~~~

không tra raw path **/v1/orders/ord_42** như một key literal. Bộ kiểm tra cũng phải phát hiện route mơ hồ, percent encoding và path precedence.

### 18.2. Status cụ thể, wildcard và default

OpenAPI Response Object có thể mô tả status cụ thể như **200, 201, 422**, patterns như **2XX** hoặc response **default** theo đặc tả. Một validator phải dùng matching rules phù hợp, không lấy schema 200 để kiểm tra mọi 2xx một cách tùy tiện.

Khi hợp đồng có default error response, vẫn cần phân biệt **error body không được công bố** với lỗi 4xx/5xx thuộc default. Test nên báo rõ schema nào được dùng để đánh giá.

### 18.3. Content-Type và headers phải được đối chiếu độc lập

Nếu body là JSON nhưng server trả **Content-Type: text/html**, một JSON Schema validator sẽ không phát hiện vấn đề HTTP. Nếu Location required mà thiếu, body đúng schema vẫn chưa đạt. Hãy kiểm tra đầy đủ status/header/media type trước instance validation.

### 18.4. Response validation ở staging và production

**CI/staging:** có thể validate đầy đủ responses và fail test ngay khi mismatch.

**Production:** validate toàn bộ body lớn hoặc streaming có thể tốn tài nguyên; có thể sampling, giới hạn kích thước và chỉ log **mã lỗi + schema path + operation ID**, không ghi raw PII. Nhưng sampling không thay CI conformance; production telemetry dùng phát hiện drift ngoài môi trường test.

### 18.5. Không tự sửa response thiếu field bằng cách gán default

Nếu provider quên **status**, client SDK tự đặt **status=CREATED** có thể che provider bug và gây quyết định nghiệp vụ sai. Tests cần ghi nhận mismatch thay vì lặng lẽ sửa response để vượt schema.

## 19. Provider và consumer contract testing

### 19.1. Provider verification

Provider chạy API triển khai thật, gửi request theo contract và kiểm tra response:

~~~text
POST /v1/orders, valid body, valid caller
 -> 201, Location, Order schema

POST /v1/orders, quantity=0
 -> error theo policy, Problem schema nếu công bố

GET /v1/orders/ord_42, authorized
 -> 200, Order schema

GET /v1/orders/ord_42, caller tenant khác
 -> không lộ dữ liệu
~~~

Không chỉ validate file OpenAPI: **đã publish thì implementation phải khớp**.

### 19.2. Consumer-driven contracts

Consumer có thể ghi những interactions nó dựa vào: request shape, status, một số fields quan trọng, error behavior. Provider chạy verification với interactions đó trước release.

**Consumer-driven contract tests** bổ sung bảo vệ cho client cụ thể, nhưng không thay full public OpenAPI, validation của các endpoints khác, bảo mật hoặc các trường hợp chưa consumer nào ghi lại.

### 19.3. Nhiều consumers đồng thời

Client A chỉ dùng **id/status**; client B cần **createdAt/items**; SDK C có enum đóng. Provider có thể pass test A nhưng phá B/C.

Cần:

- Một **public contract** có version.
- Provider conformance với contract chung.
- Consumer verification cho các client versions được hỗ trợ.
- Compatibility rules và deprecation notices.
- Tránh chỉ test SDK mới nhất.

### 19.4. Mock không thay server thật

Mock sinh từ spec có thể luôn trả một JSON Order đúng, trong khi backend trả 500 hoặc thiếu Location. Mock giúp frontend/partner làm việc sớm, **không chứng minh runtime schema conformance hoặc domain behavior**.

### 19.5. Spec sinh từ code có thể cùng sai với code

Nếu test provider bằng OpenAPI vừa sinh tự động từ chính code sai, cả hai có thể **khớp nhau nhưng cùng phá bản đã công bố**. Luôn diff với **published baseline**, không tự lấy generated spec hiện tại làm chân lý duy nhất cho compatibility.

## 20. Thiết kế tests từ các schema constraints

Đừng chỉ tạo một valid JSON và một invalid JSON tổng quát. Mỗi keyword cần positive, negative và boundary cases.

| Constraint | Request hợp lệ | Request cần bị từ chối |
| --- | --- | --- |
| type: string | "P-42" | 42 |
| required | Member có mặt | Member vắng |
| minLength: 1 | "x" | "" |
| maxLength: 100 | 100 code points | 101 code points |
| enum: [VND, USD] | "VND" | "EUR" |
| type: integer | 2 | "2" hoặc 2.5 |
| minimum: 1 | 1 | 0 |
| maximum: 1000 | 1000 | 1001 |
| minItems: 1 | Một phần tử | [] |
| maxItems: 100 | 100 phần tử | 101 phần tử |
| additionalProperties: false | Known fields | Field không được khai báo |
| type: [string, null] | string, null | true |
| format: date-time | Timestamp đúng RFC 3339 | Chuỗi không hợp lệ nếu validator bật assertion |
| pattern | Chuỗi đúng định dạng | Chuỗi sai case/length |
| oneOf | Match đúng một nhánh | Match không hoặc nhiều nhánh |
| readOnly/writeOnly | Đúng chiều | Gửi/echo trái policy |

### 20.1. Một invalid case cho một rule chính

Nếu một request vừa thiếu externalOrderId, vừa có quantity âm, vừa dùng currency không hợp lệ, backend có thể chỉ báo lỗi đầu tiên. Điều đó **không chứng minh đã kiểm tra cả ba constraints**.

Nên test từng constraint độc lập, sau đó có thêm multi-error tests cho error aggregation nếu contract công bố.

### 20.2. Test expected status, không chỉ “bị từ chối”

Nếu quantity=0, test cần assert **HTTP status** theo policy (ví dụ 422), media type **application/problem+json**, schema Problem và code/path tương ứng. **500** cũng là từ chối, nhưng không đúng loại lỗi hợp đồng.

### 20.3. Boundary tests bắt off-by-one

Với minLength 1: kiểm tra 0 và 1; với maxItems 100: kiểm tra 100 và 101; với quantity range 1..1000: kiểm tra 0, 1, 1000, 1001. Không chỉ test 2 và 999 rồi tin boundaries đúng.

### 20.4. Test cả nested fields

Với items array, lỗi có thể ở **/items/0/quantity**. Test có nhiều phần tử, thử phần tử đầu, giữa và cuối; đối chiếu error paths không bị chỉ số sai.

## 21. Fuzzing, property-based và metamorphic tests

### 21.1. Schema-driven fuzzing

Một generator có thể tạo nhiều JSON instances hợp/không hợp schema. Hữu ích để phát hiện parser crashes, edge cases và unexpected type coercion. Nhưng fuzzing **không tự biết** payment đã charge hai lần hoặc tenant isolation bị sai.

### 21.2. Property-based validation

Một số thuộc tính:

~~~text
For each valid CreateOrder generated from schema:
    request must not fail solely because of structural mismatch

For each CreateOrder with one mandatory member removed:
    request must fail structural validation

For each number outside declared minimum/maximum:
    request must not pass the corresponding numeric constraint
~~~

Những thuộc tính này phải kèm **preconditions về quyền, business state và resource limits**; không phải mọi JSON hợp schema đều phải tạo đơn thành công.

### 21.3. Metamorphic testing

Các biến đổi không thay ý nghĩa JSON:

- Đổi thứ tự JSON object members, giữ nguyên values.
- Thêm whitespace JSON hợp lệ.
- Đổi tên HTTP header từ **Idempotency-Key** sang **idempotency-key**.
- Parse cùng datetime instant với offset hợp lệ khác nếu contract chấp nhận.

Những biến đổi này không nên làm server diễn giải sai dữ liệu theo semantics chuẩn. Các biến đổi có thể làm đổi business outcome (như đổi tenant token hoặc currency) phải được kiểm tra theo ý nghĩa riêng, không xem là tương đương.

### 21.4. Duplicate JSON keys

JSON object với hai member cùng tên có thể được parser khác nhau xử lý **first-wins, last-wins hoặc reject**. RFC 8259 nói tên member nên unique để interoperable; schema validation trên object đã parse có thể **không phát hiện được duplicate raw keys**.

Nếu an toàn/độ nhất quán yêu cầu reject duplicate keys, phải kiểm tra ở **JSON parsing layer** hoặc dùng parser có chế độ strict; không kỳ vọng một JSON Schema validator sau parse nhìn thấy cả hai key.

### 21.5. Giới hạn fuzzing

Chỉ chạy fuzz/load trên staging được cấp phép; giới hạn request size, nested depth, RPS, concurrency, timeout, số cases và cleanup. Không tự gửi payload hàng gigabyte để “xem giới hạn” trên production.

## 22. Đo coverage theo hợp đồng, không chỉ theo code

### 22.1. Coverage theo operation và status

| Operation | Happy path | Input errors | Auth errors | Domain conflict | Capacity |
| --- | --- | --- | --- | --- | --- |
| POST /v1/orders | 201 + Order | 400/415/422 | 401/403 | 409 | 429/503 |
| GET /v1/orders/{id} | 200 + Order | Invalid path/query | 401/403/404 | Không áp nếu không có ghi | 429/503 |
| PATCH /v1/orders/{id} | 200/204 theo contract | 400/415/422 | 401/403/404 | 409/412/428 | 429/503 |

Đây là matrix định hướng; mỗi operation thực tế chỉ cần test các responses có trong **published contract**. Không áp mọi status cho mọi method.

### 22.2. Coverage theo từng constraint

Với mỗi required field có test missing; với optional nullable có test missing/null/value; với enum có test allowed/unknown; với nested arrays có size bounds và item schema.

### 22.3. Coverage theo client version

Nếu SDK phiên bản cũ vẫn được hỗ trợ, provider phải chạy compatibility/consumer tests tương ứng. Một response thêm status enum có thể phù hợp spec mới nhưng phá client cũ với exhaustive switch.

### 22.4. Khi spec bị thiếu, coverage 100% vẫn sai

Một OpenAPI không có endpoint **/v1/admin/export** có thể đạt 100% coverage cho những routes được liệt kê, trong khi endpoint thực tế không được kiểm soát. Cần đối chiếu **route inventory**, gateway configuration và generated metadata với public spec.

## 23. Compatibility: schema mới đúng nhưng consumer cũ vẫn hỏng

### 23.1. Thay requiredness

Một request field **optional → required** có thể khiến mọi client cũ không gửi field bị từ chối. Một response field **required → optional** có thể làm SDK cũ thiếu dữ liệu. Cần diff/schema review và migration policy.

### 23.2. Thêm enum response value

Nếu **Order.status** thêm **ARCHIVED**, một client dùng enum đóng có thể không deserialize được. Việc thêm enum không nhất thiết backward compatible với mọi consumers. Nên công bố **open enum** hoặc unknown fallback khi nghiệp vụ có thể mở rộng.

### 23.3. additionalProperties và extension policy

Một provider thêm optional response field nhưng schema **additionalProperties: false** và consumer strict validator vẫn dựa vào schema cũ có thể bị lỗi. Nếu API muốn hỗ trợ mở rộng, cần contract chính thức về unknown response fields và test SDK.

### 23.4. Đổi HTTP status dù body giữ nguyên

Provider đổi POST tạo đơn từ **201 Created** sang **202 Accepted** có thể thay hẳn workflow: client không còn nhận created resource mà phải poll job. Schema diff có thể báo thay responses, nhưng chỉ **semantic review** mới đánh giá đủ tác động.

### 23.5. Những thay đổi schema không nhận diện được

Một endpoint vẫn trả cùng schema nhưng đổi sort order, timezone interpretation, quota, idempotency semantics hoặc quyền field; compatibility tool chỉ nhìn JSON shape có thể không phát hiện. Cần behavior tests và changelog.

### 23.6. Provider-driven và consumer-driven không loại trừ nhau

Provider kiểm tra hợp đồng public; consumer tests kiểm tra tương tác thực của client. Dùng cả hai để giảm rủi ro khi phát hành không đồng bộ.

## 24. Contract drift: khi spec, code và tài liệu không còn khớp

Có nhiều dạng drift:

~~~text
OpenAPI says required field currency
Server accepts requests without currency silently
    -> request contract drift

OpenAPI says POST returns 201 + Location
Server returns 200 without Location
    -> response contract drift

OpenAPI says 422 application/problem+json
Gateway returns 422 text/html
    -> cross-layer contract drift

OpenAPI schema is generated from new backend
Public clients still use previous contract
    -> published-compatibility drift
~~~

### 24.1. Design-first hay code-first đều có drift

Design-first có thể sửa spec mà quên implement; code-first có thể refactor DTO rồi sinh spec mới mà không review với consumers. Cần CI conformance và baseline diff ở cả hai luồng.

### 24.2. Mocks không thể là nguồn xác minh cuối

Mock sinh từ spec draft có thể đúng shape nhưng backend chưa hỗ trợ. Client pass mock không chứng minh production release sẵn sàng.

### 24.3. Contract version khớp deployment stage

Không công bố OpenAPI của code branch mới nhất như contract production khi server production chưa triển khai. Cần **spec artifact có version**, SDK/docs phù hợp và release compatibility window rõ.

### 24.4. Drift báo từ telemetry phải có owner

Khi phát hiện status không công bố, response body thiếu field hoặc 422 thay vì 409, cần có owner xử lý, regression test và quyết định **sửa code hay sửa contract** sau khi đánh giá tác động. Không “sửa spec cho khớp lỗi” mà bỏ qua lời hứa với consumer cũ.


## 25. Tích hợp schema validation vào CI và release gates

Một quy trình tốt không chỉ chạy validator trên một file YAML, mà phải bảo vệ **contract đã công bố** trước khi consumer nhận release mới.

### 25.1. Pipeline design-first

~~~yaml
# CI pseudocode; tên action minh họa trách nhiệm, không phải lệnh thật.
pull_request:
  files: [api/openapi.yaml, docs/api]
steps:
  - name: Validate OpenAPI and references
    action: validate_oas_3_1
  - name: Check examples and conventions
    action: schema_example_tests_and_lint
  - name: Compare against published contract
    action: breaking_change_diff
  - name: Verify provider implementation
    action: run_http_conformance_in_staging
  - name: Verify supported consumers
    action: consumer_contract_verification
  - name: Publish matching artifacts
    action: release_server_spec_docs_sdk
~~~

Một spec PR có thể đi trước backend, nhưng trước release vẫn cần **provider runtime conformance**, security và integration tests.

### 25.2. Pipeline code-first

~~~yaml
# CI pseudocode, không phải cấu hình của CI provider cụ thể.
pull_request:
  files: [src/controllers, src/models, src/validators]
steps:
  - name: Build and unit test
    action: build_server
  - name: Generate OpenAPI deterministically
    action: generate_openapi
  - name: Validate generated specification
    action: validate_refs_schema_examples
  - name: Compare against public baseline
    action: breaking_change_diff
  - name: Verify actual HTTP behavior
    action: provider_conformance_tests
  - name: Verify supported SDK versions
    action: consumer_compatibility_tests
  - name: Release matching artifacts
    action: versioned_publication
~~~

**Generated OpenAPI đúng code hiện tại chưa chắc đúng public contract cũ**. Nếu generator và server cùng thay, test chỉ so hai thứ đó sẽ bỏ qua breaking changes đối với consumer.

### 25.3. Phân tầng gates

| Gate | Điều bắt được |
| --- | --- |
| OpenAPI validator | File sai OAS 3.1, refs sai |
| Schema example validator | Ví dụ JSON không hợp schema |
| Lint/style rules | Naming, errors, security metadata thiếu |
| Compatibility diff | Breaking schema/status/parameter changes |
| HTTP provider conformance | Runtime request/response lệch spec |
| Consumer verification | Client version cũ bị phá |
| Security negatives | BOLA, mass assignment, secret leaks |
| Resilience/load tests | Retry, timeout, capacity và concurrency |
| Runtime telemetry | Drift hiếm xảy ra ngoài CI |

### 25.4. Pin toolchain và dialect

Một số validators/generators khác nhau về **nullable type union, format assertion, oneOf, Unicode, additionalProperties, precision**. Pin phiên bản, kiểm tra output deterministic, và chạy regression tests khi nâng tooling để phân biệt lỗi từ tool với thay đổi contract thật.

### 25.5. Publish đúng release stage

Một portal tự lấy spec từ nhánh main mới nhất có thể mô tả endpoint production chưa hỗ trợ. Cần quản lý **server version, OpenAPI artifact, SDK, docs, release notes và tính tương thích** như những phần của cùng public contract lifecycle.

## 26. Thực hành với curl và một test harness

Địa chỉ **api.example.test** và token placeholders chỉ để học; dùng staging được phép khi thực hành.

### 26.1. Request hợp schema

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Idempotency-Key: test-P-42' \
  -H 'Content-Type: application/json' \
  --data '{"externalOrderId":"P-42","currency":"VND","items":[{"sku":"sku_01","quantity":2}]}'
~~~

Test không dừng ở 2xx: kiểm tra status **201**, **Location**, **Content-Type**, JSON Order schema, createdAt, id và khả năng đọc resource theo Location với quyền phù hợp.

### 26.2. Request sai nested type

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Idempotency-Key: test-bad-quantity' \
  -H 'Content-Type: application/json' \
  --data '{"externalOrderId":"P-43","currency":"VND","items":[{"sku":"sku_01","quantity":"2"}]}'
~~~

Khi schema yêu cầu integer và server không có policy coercion, cần từ chối theo validation contract (ví dụ 422), không tự chấp nhận chuỗi "2".

### 26.3. Content-Type sai

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Idempotency-Key: test-wrong-media' \
  -H 'Content-Type: text/plain' \
  --data '{"externalOrderId":"P-44"}'
~~~

Nếu operation chỉ nhận application/json, thường mong đợi **415 Unsupported Media Type** theo HTTP/contract, chứ không parse text/plain như JSON.

### 26.4. Một test harness có schema awareness

~~~text
1. Parse OpenAPI 3.1 và resolve refs.
2. Chọn operation từ method + path template.
3. Chọn request schema từ requestBody content media type.
4. Validate input JSON instance bằng đúng JSON Schema dialect.
5. Gửi request đến provider và ghi nhận HTTP status/headers/body.
6. Chọn response schema từ status + Content-Type.
7. Validate response body, status và required headers.
8. Kiểm tra semantic invariants, quyền và side effects.
~~~

Nếu chỉ làm bước 4, đó là **schema instance test**, chưa phải HTTP contract test. Nếu chỉ làm bước 5, có thể bỏ sót mismatch ở response.

### 26.5. Một bộ assertions mẫu

~~~text
response = sendValidCreateOrderRequest()

assert response.status == 201
assert mediaType(response.ContentType) == "application/json"
assert headerExists(response, "Location")
assert matchesSchema(response.json, OrderResponseSchema)
assert response.json.status == "CREATED" for this scenario
assert noSensitiveInternalProperties(response.json)
assert GET(response.Location, tenantA) can read new order
assert GET(response.Location, tenantB) cannot read new order
~~~

Các assertion về **status=CREATED**, Location GET và tenant isolation là semantic/security tests, không thể thay hoàn toàn bằng JSON Schema.

### 26.6. Không hard-code toàn bộ dynamic response

Một error body có requestId/timestamp mới mỗi lần. Snapshot byte-for-byte có thể thất bại giả. Ưu tiên schema + semantic assertions có chủ đích; chỉ snapshot các phần ổn định đã công bố.

## 27. Bảo mật và dữ liệu thử nghiệm

### 27.1. Schema pass chưa phải authorization pass

Một caller có thể gửi JSON đúng schema nhưng dùng **orderId của tenant khác**. Server vẫn phải kiểm tra token, scope, tenant/resource ownership và field permissions.

### 27.2. Mass assignment

~~~json
{
  "externalOrderId":"P-42",
  "currency":"VND",
  "items":[{"sku":"sku_01","quantity":2}],
  "tenantId":"tenant-other",
  "approved":true
}
~~~

Với schema CreateOrder **additionalProperties: false**, test phải xác minh unknown fields bị từ chối. Ngoài ra runtime cần **DTO allowlist và authorization**, không cho caller đổi server-managed fields ngay cả khi code binding dễ dãi.

### 27.3. Response schema mở có thể không bắt secret leak

~~~json
{
  "id":"ord_42",
  "externalOrderId":"P-42",
  "status":"CREATED",
  "currency":"VND",
  "items":[],
  "createdAt":"2026-11-27T10:15:30Z",
  "internalAccessToken":"<secret>"
}
~~~

Nếu schema response cho additional properties, JSON này có thể **PASS schema** dù có thông tin nhạy cảm không được công bố. Cần explicit response serializers/allowlists, security tests và secret scanning. Ví dụ dùng placeholder, tuyệt đối không đưa token thật vào fixtures.

### 27.4. Validation failures không nên lưu raw PII

Khi contract tests hoặc runtime validators thất bại, log có thể chứa payload đầy đủ. Nên chỉ lưu **operationId, schema path/keyword, status, requestId** và scrub/redact dữ liệu nhạy cảm. Dùng test tenants, synthetic data và quyền kiểm soát truy cập phù hợp.

### 27.5. Không thử cross-tenant với tài khoản production thật

Security negatives nên thực hiện trong staging/lab được phép với hai test principals/tenants. Mục tiêu kiểm tra isolation, không phải truy cập dữ liệu thật của người khác.

### 27.6. Schema validation không thay an toàn truy vấn

Một field hợp pattern có thể vẫn nguy hiểm nếu server nối trực tiếp vào SQL, command hoặc URL. Cần parameterized queries, output encoding, URL allowlists và SSRF protection theo threat model. Không dùng schema như hàng rào an ninh duy nhất.


## 28. Reliability và failure handling vẫn cần semantic tests

### 28.1. Timeout không chứng minh request chưa commit

Một POST có thể qua schema validation, commit thành công, rồi response bị mất. Client thấy timeout nhưng **không thể kết luận chưa tạo đơn**. Contract cần mô tả Idempotency-Key và cách đối soát operation.

~~~text
POST /v1/orders + Idempotency-Key=intent-42
  -> server commit ord_42
  -> response 201 mất trên mạng
  -> client retry cùng key + cùng payload
  -> provider trả kết quả/trạng thái intent đã nhận
  -> không tạo thêm ord_43 chỉ vì retry
~~~

### 28.2. 429 và 503 có thể đến từ tầng khác

Một gateway trả **429** theo rate/quota, backend trả **503** do quá tải. Nếu contract công bố **Retry-After**, kiểm tra header (delta-seconds hoặc HTTP-date) và hành vi backoff/retry budget của SDK. Error body hợp schema chưa chứng minh retry an toàn.

### 28.3. Async 202 cần theo dõi kết quả

Response 202 có thể hợp JobAccepted schema nhưng job cuối cùng thất bại. Test GET status, terminal states, cancellation, error contract và idempotency của job, không chỉ xác nhận response 202 đầu tiên.

### 28.4. Optimistic concurrency không được bỏ qua

Một PATCH có schema đúng nhưng **If-Match stale** phải bị xử lý theo HTTP precondition, thường **412 Precondition Failed**. Điều kiện phải được kiểm tra nguyên tử khi commit; JSON Schema không nhìn thấy tình trạng race.

### 28.5. Xác minh side effect đối với negative requests

Nếu một request có quantity=-3 và bị 422 nhưng Payment đã được gọi để giữ tiền, hệ thống đã vi phạm kỳ vọng admission/validation. Test phải kiểm tra database, outbox và downstream events, không chỉ status.

### 28.6. Production response validation cần ngân sách hiệu năng

Validate toàn bộ response body lớn hoặc stream có thể làm tăng p99 latency, memory/CPU. Chạy conformance đầy đủ trong CI/staging; ở production có thể dùng sampling/size limit/structured telemetry nhưng phải bảo vệ PII và không phụ thuộc duy nhất vào sampling.

## 29. Ma trận 70 tình huống kiểm thử request/response contract

Bảng này bao gồm **schema constraints, HTTP semantics, security, compatibility và runtime behavior**. Không bắt một JSON Schema validator xử lý toàn bộ các mục; mỗi mục cần test ở tầng thích hợp.

| # | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | OpenAPI YAML sai cú pháp | Parser reject |
| 2 | YAML parse nhưng sai OAS 3.1 | Specification validator fail |
| 3 | $ref tới component không tồn tại | Reference resolution fail |
| 4 | Validator không hỗ trợ 2020-12 union | Tool/dialect incompatibility được phát hiện |
| 5 | Request JSON thiếu dấu đóng ngoặc | 400 theo syntax policy |
| 6 | Request JSON duplicate member names | Parser xử lý theo chính sách an toàn/nhất quán |
| 7 | POST Content-Type text/plain | 415 theo contract |
| 8 | POST Content-Type application/json; charset=utf-8 | Parse media type đúng |
| 9 | Thiếu header Idempotency-Key bắt buộc | Reject theo contract |
| 10 | Idempotency-Key rỗng | minLength reject |
| 11 | Idempotency-Key quá 128 ký tự | maxLength reject |
| 12 | Tên header idempotency-key viết thường | Parse case-insensitive |
| 13 | GET thiếu orderId path segment | Routing/validation hợp đồng |
| 14 | Query pageSize=abc | Reject type conversion |
| 15 | Query pageSize=0 | minimum reject |
| 16 | Query pageSize=100 với max 100 | Boundary accept |
| 17 | Query pageSize=101 | maximum reject |
| 18 | Query list serialization sai style/explode | Parse/validation theo contract |
| 19 | POST body là array thay vì object | Schema reject |
| 20 | Thiếu externalOrderId | required reject |
| 21 | externalOrderId="" | minLength reject |
| 22 | externalOrderId vượt 100 code points | maxLength reject |
| 23 | currency="EUR" | enum reject |
| 24 | currency=null | type reject |
| 25 | items vắng | required reject |
| 26 | items=null | type reject |
| 27 | items=[] | minItems reject |
| 28 | items có 100 phần tử | Boundary accept |
| 29 | items có 101 phần tử | maxItems reject |
| 30 | item thiếu sku | Nested required reject |
| 31 | sku="" | Nested minLength reject |
| 32 | quantity="2" | Type reject, không silent coerce |
| 33 | quantity=2.5 | Integer type reject |
| 34 | quantity=0 | minimum reject |
| 35 | quantity=1000 | Boundary accept |
| 36 | quantity=1001 | maximum reject |
| 37 | Root có isAdmin=true | additionalProperties reject |
| 38 | Nested item có extra internal field | Nested additionalProperties reject |
| 39 | note vắng | Optional accepted |
| 40 | note=null | Nullable accepted |
| 41 | note=123 | Type reject |
| 42 | note dài hơn 500 code points | maxLength reject |
| 43 | Unicode tiếng Việt/emoji | Length validation đúng |
| 44 | date-time RFC 3339 hợp lệ | Format pass khi assertion phù hợp |
| 45 | date-time vô nghĩa | Reject khi format assertion được bật |
| 46 | oneOf instance không khớp nhánh nào | Reject |
| 47 | oneOf instance khớp hai nhánh | Reject |
| 48 | Caller gửi server-managed id/status | Runtime không cho thay ngoài quyền |
| 49 | writeOnly secret bị echo trong response | Security test fail |
| 50 | Request hợp schema, token thiếu | 401 theo contract |
| 51 | Request hợp schema, caller khác tenant | 403/404, không lộ dữ liệu |
| 52 | 201 body hợp Order schema | Response schema pass |
| 53 | 201 thiếu Location required | Header contract fail |
| 54 | 201 có orderId number thay id string | Response schema fail |
| 55 | 201 thiếu createdAt | Required response fail |
| 56 | 201 có quantity dạng string | Nested response schema fail |
| 57 | 201 status="NEW" ngoài enum | Response schema fail |
| 58 | Tạo đơn trả 200 thay vì expected 201 | HTTP operation contract fail |
| 59 | 422 trả Content-Type text/html trái contract | Error media type fail |
| 60 | HTTP 422 nhưng Problem.status=500 | Semantic consistency fail |
| 61 | Problem errors[0].path không theo convention | Error contract fail |
| 62 | 204 mang JSON body | HTTP semantics fail |
| 63 | 304 mang JSON body | HTTP semantics fail |
| 64 | Async response 202 dùng Job schema | Chọn đúng status/schema |
| 65 | Gateway 429/503 không như docs | Cross-layer conformance fail |
| 66 | POST retry sau commit, response mất | Không tạo duplicate, có đối soát |
| 67 | PATCH có If-Match stale | 412, không overwrite |
| 68 | Provider thêm enum value; SDK cũ enum đóng | Compatibility test phát hiện |
| 69 | Generated spec đổi required request field | Diff với published baseline |
| 70 | Response lộ raw secret trong extra property | Security/allowlist test fail |

### 29.1. Phân nhóm test ownership

**Schema/unit:** 19–47 và các ràng buộc thuộc type/required/array/composition.

**HTTP/provider conformance:** 5–18, 52–65.

**Security/domain:** 48–51, 66–67, 70.

**Compatibility:** 68–69 và các thay đổi status/nullable/enum/pagination khác.

Các nhóm có overlap; phân loại để bố trí trách nhiệm và CI, không có ý nghĩa chỉ được chạy một lần.

### 29.2. Dùng fixture đúng một nguồn

Tạo một valid CreateOrder JSON làm baseline; mỗi negative case thay đổi **một** ràng buộc chính. Cách này tránh request sai nhiều thứ nhưng server báo một lỗi khiến tests kết luận thiếu cơ sở.

### 29.3. Kiểm thử side effects

Khi request bị reject theo hợp đồng, kiểm tra thêm **không có order mới, không có payment charge, không có outbox event sai**. Chỉ assert 422 không đủ nếu business mutation đã xảy ra trước bước validation.


## 30. Case study: CI “xanh” nhưng đối tác vẫn không đọc được response

**Bối cảnh:** Orders API phục vụ nhiều đối tác. CI hiện chỉ làm hai việc: kiểm tra OpenAPI có parse được và gọi POST một lần với JSON hợp lệ, assert status thuộc họ 2xx. Sau khi refactor, backend:

- Trả **quantity: "2"** thay vì integer.
- Đổi status tạo đơn từ **201** sang **200**.
- Bỏ field required **createdAt**.
- Một lỗi 422 do gateway trả **HTML** thay vì application/problem+json.
- Trả thêm **internalRiskScore** và thông tin nội bộ không được phép công bố.
- Client SDK đối tác cũ không parse được schema mới, và error handler crash khi gặp HTML.

### 30.1. Vì sao tests cũ không phát hiện?

| Biểu hiện | Khoảng trống |
| --- | --- |
| quantity là string | Không validate nested item schema trên response |
| 200 thay vì 201 | Chỉ kiểm “2xx”, không kiểm exact operation response |
| Thiếu createdAt | Không kiểm required response members |
| 422 trả HTML | Không kiểm Content-Type và gateway-generated errors |
| internalRiskScore bị trả | Không có public serializer allowlist/security test |
| SDK cũ parse lỗi | Không chạy consumer compatibility tests |
| Portal có schema mới nhưng server cũ | Spec/server artifact không được ghép version |

### 30.2. Thiết kế lại bộ test

1. Xác định **published OpenAPI baseline** có thẩm quyền.
2. Test POST 201, **Location**, Content-Type và Order schema.
3. Validate nested items, enum status, createdAt và optional/null semantics.
4. Test 400/415/422 và Problem Details qua cả gateway lẫn backend.
5. Dùng response DTO allowlist để tránh công bố field nội bộ.
6. Test authorization/tenant isolation riêng với schema.
7. Chạy consumer verification với SDK versions được hỗ trợ.
8. Diff spec/code thay đổi với public baseline trước merge.
9. Gắn spec/docs/SDK đúng server version.
10. Ghi telemetry các mismatch nhưng không log raw PII.

### 30.3. Một test đủ sâu hơn

~~~text
Given: valid tenant A credential + valid CreateOrder

When: POST /v1/orders

Then:
  HTTP status == 201
  Content-Type == application/json (media type tương đương)
  Location header exists
  JSON body matches OrderResponse schema
  id is a nonempty string
  createdAt format is checked by configured assertion
  status == CREATED for this creation scenario
  internalRiskScore is absent
  GET Location from tenant A can read new resource
  tenant B cannot read it
~~~

Trong đó **status == CREATED**, GET Location, resource được commit và tenant B bị từ chối là **semantic/security assertions**, không phải kết luận của JSON Schema riêng lẻ.

### 30.4. Câu hỏi thảo luận

1. Vì sao YAML/OpenAPI parse thành công chưa bảo đảm runtime đúng?
2. Một JSON body hợp schema có cứu được status sai không?
3. Khi 201 thiếu Location mà header được khai báo required, test phải kết luận gì?
4. Vì sao một schema response mở có thể bỏ lọt data leak?
5. Ai kiểm soát lỗi do gateway tạo nếu hứa Problem Details?
6. Nếu provider sinh OpenAPI tự động từ code lỗi, kiểm thử thêm gì để không phá consumer?
7. Dùng một valid fixture rồi mutation từng field có lợi gì?
8. Tại sao phải kiểm tra business side effects của rejected requests?
9. Làm sao tránh ghi token/PII vào contract-test failure logs?
10. Khi nào cần test provider, consumer, integration và load riêng?

**Gợi ý:** (1) Mới kiểm tài liệu. (2) Không. (3) Contract fail. (4) Unknown response members được cho qua. (5) API platform/provider chịu trách nhiệm phối hợp. (6) Public baseline diff và consumer verification. (7) Tách nguyên nhân lỗi. (8) Có thể đã commit trước khi từ chối. (9) Scrub/structured logs. (10) Theo mục tiêu tương ứng, không thay thế nhau.

## 31. Checklist trước khi công bố API đáp ứng hợp đồng

1. **Operation:** Đã chọn đúng method, path template và request/response contract?
2. **Document:** OpenAPI 3.1 hợp lệ, $ref resolution đúng?
3. **Dialect:** JSON Schema validator hỗ trợ đúng Draft 2020-12/OAS dialect?
4. **Transport:** Có kiểm HTTP syntax, body size và parser errors?
5. **Media type:** Request Content-Type khớp operation requestBody?
6. **Parameters:** Path/query/header/cookie được parse theo style/explode?
7. **Missing/null:** Required khác optional, null, empty string, empty array, false và 0?
8. **Types:** JSON string không bị silent coerce thành integer ngoài hợp đồng?
9. **Object fields:** additionalProperties/unknown-field policy nhất quán?
10. **Nested:** Array items, subobjects, reference schemas được validate sâu?
11. **Boundaries:** minimum/maximum/minLength/maxLength/minItems/maxItems có tests biên?
12. **Composition:** oneOf/anyOf/allOf/discriminator đúng semantics?
13. **Format:** RFC 3339, email/uri/uuid validators có cấu hình assertion và tests?
14. **Precision:** int64/decimal/Unicode/timezone không mất nghĩa giữa platforms?
15. **Direction:** readOnly/writeOnly và response requiredness đúng?
16. **Authentication:** Token/credential được kiểm chứng, không chỉ có header?
17. **Authorization:** Tenant/resource/field permissions được kiểm tra độc lập schema?
18. **Admission:** Rejected input không thực hiện side effect trái contract?
19. **HTTP status:** Chọn response schema theo đúng status của operation?
20. **Headers:** Location, ETag, Retry-After và các required headers đúng?
21. **Content-Type:** Response body khớp media type đã khai báo?
22. **Body:** Request/response đều được validate theo schema đúng chiều?
23. **No body:** 204/304/HEAD không bị coi như JSON object rỗng?
24. **Errors:** Problem Details/status/code/path và error recovery ổn định?
25. **Gateway:** Errors từ proxy/gateway có tuân contract hoặc fallback được công bố?
26. **Security:** Không lộ secret/PII/stack trace qua response hoặc logs?
27. **Idempotency:** Retry cùng intent sau timeout không tạo trùng?
28. **Concurrency:** If-Match/version conflict được xử lý nguyên tử?
29. **Async:** 202/job status/error states được test theo workflow?
30. **Compatibility:** Diff với published baseline, không chỉ generated spec hiện tại?
31. **Consumers:** SDK/client versions đang hỗ trợ có verification tests?
32. **Coverage:** Có positive, negative, boundary, malformed payload, errors và auth cases?
33. **CI:** Spec lint, examples, conformance, compatibility, security gates chạy?
34. **Telemetry:** Mismatch có requestId/schema path nhưng không log raw dữ liệu?
35. **Release:** Spec/docs/SDK được ghép đúng bản backend đang phục vụ?

## 32. Ghi nhớ và tài liệu chuẩn

- **Request schema validation** kiểm tra dữ liệu client gửi sau parse: type, required, enum, constraints, nested values và media type/parameter semantics. Nó **không thay thế authentication, authorization hoặc business invariants**.
- **Response schema validation** phải kiểm tra body cùng **method, path, status, Content-Type và headers**. Body đúng JSON Schema nhưng trả sai status vẫn có thể vi phạm hợp đồng.
- **OpenAPI 3.1** và **JSON Schema Draft 2020-12** yêu cầu tooling hiểu đúng dialect; **format** không mặc nhiên được assert và readOnly/writeOnly cần ngữ cảnh request/response.
- **Missing, null, empty, zero, false** khác nhau. String vs integer, large int64, decimal money, Unicode và timezone là nguồn sai khác phổ biến giữa backend và SDK.
- **additionalProperties** và schema composition cần được thiết kế theo compatibility policy. Schema response mở có thể cho phép mở rộng nhưng **không tự bảo vệ khỏi secret leak**.
- **204/304/HEAD** không có body content; **202** có thể dùng Job schema; **201** có thể được contract yêu cầu Location/Order body.
- **RFC 9457 Problem Details** tạo khung error response, nhưng extensions như code/errors phải công bố rõ; kiểm tra cả lỗi do gateway tạo.
- **Provider conformance**, **consumer verification** và **breaking-change diff so published baseline** bảo vệ lời hứa với client khi spec và code thay đổi.
- **Schema PASS không có nghĩa nghiệp vụ PASS**: vẫn cần tests cho tenant isolation, retry/idempotency, concurrency, side effects và reliability.
- **Contract tests có chiều sâu** cần test từng keyword, biên, status và client version; đừng coi 100% schema test coverage là bằng chứng đặc tả đủ mọi behavior.
- **Release đúng hợp đồng** gồm bản spec, docs, SDK, server và CI gates có version và owner rõ.

**Tài liệu chuẩn tham khảo:**

- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0)
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12)
- [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396)
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902)

Một API tích hợp đáng tin cậy không chỉ **nhận được một JSON hợp lệ rồi trả lại một JSON hợp lệ**. Nó phải **nhận hoặc từ chối đúng request, trả đúng response cho từng HTTP outcome, bảo vệ dữ liệu và nghiệp vụ**, và tiếp tục giữ cam kết đó khi provider nâng cấp nhưng các consumer vẫn dùng nhiều phiên bản khác nhau.
