# Hoàn thiện bộ đặc tả, ví dụ và tiêu chí kiểm thử để bàn giao tích hợp

Một API có thể chạy đúng trên môi trường phát triển nhưng vẫn thất bại khi kết nối với hệ thống khác: hai bên hiểu khác nhau về đơn vị tiền, một bên chờ `201 Created` trong khi bên kia trả `200 OK`, hoặc webhook được gửi lại nhưng phía nhận ghi nhận giao dịch hai lần. Để bàn giao tích hợp, cần biến những hiểu biết ngầm thành **hợp đồng có thể đọc, chạy thử và kiểm chứng**.

Trong module **INTEGRATION_API_FUNDAMENTALS** về thiết kế API như hợp đồng giao tiếp giữa các hệ thống, bài học thuộc chương **Tình huống tổng hợp và rà soát hợp đồng API**. Ta kết hợp mô hình request–response, HTTP, định dạng dữ liệu, xử lý lỗi, phiên bản, tương thích, bảo mật, độ tin cậy và hiệu năng để hoàn thiện một **gói bàn giao tích hợp**. Kết quả mong muốn không chỉ là một file OpenAPI đẹp mà là việc cả bên cung cấp lẫn bên tiêu thụ có thể trả lời thống nhất: *gửi gì, nhận gì, khi nào xảy ra lỗi, xử lý lại ra sao và dựa vào bằng chứng nào để chấp nhận bàn giao?*

## 1. Tình huống và phạm vi bàn giao

Giả sử **Order Service** cung cấp API cho **hệ thống ERP của đối tác** để tạo đơn và tra cứu đơn. Khi trạng thái đơn hàng thay đổi, Order Service gửi webhook đến ERP. Đây là ví dụ giả định; các tên miền `example.com`, giá trị giới hạn và thời điểm chỉ để minh họa, phải thay bằng thông tin đã được phê duyệt ở dự án thực tế.

Phạm vi của gói bàn giao phiên bản `v1`:

| Luồng nghiệp vụ | Hợp đồng | Bên khởi tạo | Mục đích |
| --- | --- | --- | --- |
| Tạo đơn hàng | `POST /v1/orders` | ERP → Order Service | Tạo đơn theo mã tham chiếu của ERP, tránh tạo trùng khi retry |
| Tra cứu đơn | `GET /v1/orders/{orderId}` | ERP → Order Service | Lấy trạng thái và tổng tiền của một đơn |
| Nhận trạng thái đơn | Webhook `order.status_changed` | Order Service → ERP | Thông báo trạng thái để ERP đồng bộ bất đồng bộ |

Các quy tắc nghiệp vụ mẫu cần được hai bên xác nhận:

- Mỗi client có một `externalReference` duy nhất cho đơn hàng. Một mã tham chiếu không được vô tình tạo thành hai đơn khác nhau.
- `currency` trong phạm vi ví dụ chỉ nhận `VND`. Mọi trường `*Minor` là **số nguyên ở đơn vị tiền nhỏ nhất**; với VND trong ví dụ, `150000` tương ứng 150.000 VND. Không truyền số thập phân qua kiểu `float` để tính tiền.
- Một đơn gồm từ 1 đến 100 dòng hàng. Với ví dụ chưa xét chiết khấu/thuế/phí, `totalMinor = Σ(quantity × unitPriceMinor)`.
- `status` chỉ gồm `CREATED`, `CONFIRMED`, `CANCELLED`. Trạng thái mới đòi hỏi rà soát tương thích enum của client.
- Thời điểm truyền theo định dạng ISO 8601 có múi giờ, ví dụ `2026-11-27T08:00:00Z`.
- Việc phân quyền dựa trên client/tenant; ERP của một tenant không được truy cập đơn của tenant khác.

**Ngoài phạm vi ví dụ:** thanh toán, tồn kho, hoàn tiền, phân trang và cập nhật đơn qua `PATCH`. Nếu dự án thật có các luồng này thì phải thêm vào gói bàn giao trước khi nghiệm thu; không được suy diễn rằng chúng đã được bao phủ bởi đặc tả ở đây.

## 2. Cấu trúc của gói bàn giao

Gói bàn giao có ít nhất sáu thành phần liên kết với nhau qua phiên bản và mã trường hợp kiểm thử:

| Thành phần | Nội dung tối thiểu | Người sử dụng |
| --- | --- | --- |
| **Đặc tả máy đọc được** | OpenAPI, URI, HTTP method, bảo mật, schema, tham số, response, lỗi, webhook | Lập trình viên, CI, công cụ sinh client/mock |
| **Quy ước nghiệp vụ** | Đơn vị tiền, trạng thái, tính duy nhất, idempotency, thời gian, quyền truy cập | Phân tích nghiệp vụ, backend, ERP |
| **Ví dụ thực thi** | Request/response thành công, lỗi, retry, webhook và chữ ký | Nhà tích hợp, QA |
| **Bộ kiểm thử nghiệm thu** | Mã test, điều kiện đầu vào, thao tác, kết quả mong đợi, bằng chứng | QA và đại diện cả hai hệ thống |
| **Hướng dẫn môi trường và vận hành** | Sandbox, cấp token, test data, cấu hình endpoint, rate limit, timeout, logging, đầu mối sự cố | DevOps, bảo mật, vận hành |
| **Biên bản quyết định/bàn giao** | Phiên bản tài liệu, thay đổi đã chốt, ngoại lệ, kết quả test, người ký xác nhận | Chủ API và chủ tích hợp |

Đặc tả, ví dụ và bộ kiểm thử **phải nói cùng một ngôn ngữ**. Nếu OpenAPI khai báo `totalMinor` là số nguyên nhưng ví dụ trả chuỗi `"150000"` hoặc test mong đợi số thực `150000.0`, gói bàn giao chưa đạt.

```mermaid
flowchart LR
    A["Quy tắc nghiệp vụ"] --> B["OpenAPI + hợp đồng webhook"]
    B --> C["Mock / môi trường sandbox"]
    B --> D["Ví dụ request-response"]
    B --> E["Contract test"]
    C --> F["Kiểm thử với ERP thật"]
    D --> F
    E --> G["Biên bản nghiệm thu"]
    F --> G
    G --> H["Phát hành có giám sát"]
```

## 3. Đặc tả OpenAPI có thể dùng làm nền bàn giao

Ví dụ dưới đây dùng **OpenAPI 3.1** để mô tả đồng nhất hai endpoint và một webhook. Đây là nội dung mẫu của file `openapi-orders-v1.yaml`; khi triển khai cần thay hostname, URL máy chủ xác thực và chính sách vận hành theo môi trường thực tế.

```yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
  description: API mẫu tạo và tra cứu đơn hàng để tích hợp ERP
servers:
  - url: https://sandbox.api.example.com
    description: Môi trường thử nghiệm
  - url: https://api.example.com
    description: Môi trường chính thức
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn hàng
      security:
        - OrderOAuth: [orders:write]
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: Khóa ổn định cho một ý định tạo đơn
          schema:
            type: string
            minLength: 1
            maxLength: 128
        - name: X-Correlation-Id
          in: header
          required: false
          schema:
            type: string
            minLength: 1
            maxLength: 64
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
            example:
              externalReference: ERP-2026-1042
              currency: VND
              items:
                - sku: SKU-A
                  quantity: 2
                  unitPriceMinor: 75000
      responses:
        '201':
          description: Đã tạo đơn; retry hợp lệ có thể trả cùng kết quả
          headers:
            Location:
              description: Địa chỉ tài nguyên vừa tạo
              schema:
                type: string
            X-Correlation-Id:
              description: Mã đối chiếu yêu cầu
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
              example:
                id: ord_1024
                externalReference: ERP-2026-1042
                status: CREATED
                currency: VND
                totalMinor: 150000
                items:
                  - sku: SKU-A
                    quantity: 2
                    unitPriceMinor: 75000
                createdAt: '2026-11-27T08:00:00Z'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Problem'
        '403':
          $ref: '#/components/responses/Problem'
        '409':
          $ref: '#/components/responses/Problem'
        '422':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/Problem'
        '500':
          $ref: '#/components/responses/Problem'
        '503':
          $ref: '#/components/responses/Problem'
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Tra cứu đơn hàng theo ID
      security:
        - OrderOAuth: [orders:read]
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
        - name: X-Correlation-Id
          in: header
          required: false
          schema:
            type: string
            minLength: 1
            maxLength: 64
      responses:
        '200':
          description: Thông tin đơn hàng
          headers:
            X-Correlation-Id:
              description: Mã đối chiếu yêu cầu
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '400':
          $ref: '#/components/responses/Problem'
        '401':
          $ref: '#/components/responses/Problem'
        '403':
          $ref: '#/components/responses/Problem'
        '404':
          $ref: '#/components/responses/Problem'
        '429':
          $ref: '#/components/responses/Problem'
        '500':
          $ref: '#/components/responses/Problem'
        '503':
          $ref: '#/components/responses/Problem'
webhooks:
  orderStatusChanged:
    post:
      operationId: receiveOrderStatusChanged
      summary: Order Service gửi trạng thái đơn đến ERP
      parameters:
        - name: X-Webhook-Timestamp
          in: header
          required: true
          schema:
            type: string
        - name: X-Webhook-Signature
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/OrderStatusEvent'
      responses:
        '204':
          description: ERP đã chấp nhận sự kiện để xử lý
        '401':
          description: Chữ ký webhook không hợp lệ
        '500':
          description: ERP tạm thời không tiếp nhận được sự kiện
components:
  securitySchemes:
    OrderOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.com/oauth2/token
          scopes:
            orders:read: Đọc đơn hàng được cấp quyền
            orders:write: Tạo đơn hàng được cấp quyền
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [externalReference, currency, items]
      properties:
        externalReference:
          type: string
          minLength: 1
          maxLength: 64
        currency:
          type: string
          enum: [VND]
        items:
          type: array
          minItems: 1
          maxItems: 100
          items:
            $ref: '#/components/schemas/OrderItem'
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity, unitPriceMinor]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
          maximum: 10000
        unitPriceMinor:
          type: integer
          minimum: 0
          maximum: 999999999999
    Order:
      type: object
      required:
        - id
        - externalReference
        - status
        - currency
        - totalMinor
        - items
        - createdAt
      properties:
        id:
          type: string
          example: ord_1024
        externalReference:
          type: string
        status:
          type: string
          enum: [CREATED, CONFIRMED, CANCELLED]
        currency:
          type: string
          enum: [VND]
        totalMinor:
          type: integer
          minimum: 0
        items:
          type: array
          items:
            $ref: '#/components/schemas/OrderItem'
        createdAt:
          type: string
          format: date-time
    OrderStatusEvent:
      type: object
      required: [eventId, type, occurredAt, data]
      properties:
        eventId:
          type: string
        type:
          type: string
          const: order.status_changed
        occurredAt:
          type: string
          format: date-time
        data:
          type: object
          required: [id, externalReference, status]
          properties:
            id:
              type: string
            externalReference:
              type: string
            status:
              type: string
              enum: [CREATED, CONFIRMED, CANCELLED]
    Problem:
      type: object
      required: [type, title, status, detail, code, correlationId]
      properties:
        type:
          type: string
          format: uri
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
        correlationId:
          type: string
  responses:
    Problem:
      description: Lỗi theo cấu trúc application/problem+json
      content:
        application/problem+json:
          schema:
            $ref: '#/components/schemas/Problem'
```

Đây là một **bản đặc tả mẫu hoàn chỉnh trong phạm vi ba luồng đã xác định**, nhưng chưa thay thế những cấu hình triển khai cần chốt ngoài OpenAPI như thời hạn lưu idempotency key, lịch retry webhook, đầu mối cấp credentials và chỉ số vận hành. Các chính sách đó được xác định ở phần tiếp theo và phải liên kết tới cùng phiên bản hợp đồng.

### Những quyết định cần chốt khi review schema

- **Tên và kiểu:** Phân biệt `integer` với `string`, `required` với tùy chọn, trường không có với `null`. Không tự thêm `nullable: true` khi đã dùng OpenAPI 3.1; nếu một trường nhận `null`, mô tả bằng JSON Schema như `type: [string, 'null']`.
- **Giá trị và giới hạn:** `items` nhận 1–100 phần tử; `quantity` từ 1 đến 10.000; `unitPriceMinor` không âm. Giới hạn payload thực tế và độ lớn `totalMinor` còn phải được kiểm tra để tránh tràn số trong các ngôn ngữ client.
- **Trạng thái và trình tự:** Công bố tập enum được hỗ trợ và trạng thái nào có thể chuyển sang trạng thái nào, ví dụ `CREATED → CONFIRMED` hoặc `CREATED → CANCELLED`. Không tự ý thêm trạng thái mà không đánh giá các client đang dùng.
- **Response mở rộng:** Client nên bỏ qua trường mới không ảnh hưởng ý nghĩa hiện tại; bên cung cấp vẫn phải đánh giá tác động tương thích trước khi thêm trường hoặc enum.
- **Định danh:** `id` do Order Service sinh, `externalReference` do ERP cung cấp. Hai trường không thay thế được nhau.
- **Phân quyền:** Các scope `orders:read` và `orders:write` được mô tả ở từng operation; ngoài scope còn phải kiểm tra quyền trên từng tenant/đơn hàng.
- **Lỗi:** Cấu trúc `Problem` thống nhất, nhưng mã HTTP và `code` phải phản ánh đúng nguyên nhân. Không biến mọi lỗi thành HTTP `200` kèm `"success": false`.

## 4. Ví dụ request–response làm căn cứ đối chiếu

Các ví dụ phải tương ứng với dữ liệu trong đặc tả; tên token và endpoint bên dưới là giả lập.

### 4.1. Tạo đơn thành công

```http
POST /v1/orders HTTP/1.1
Host: sandbox.api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-erp-2026-1042
X-Correlation-Id: trace-6f5a
```

```json
{
  "externalReference": "ERP-2026-1042",
  "currency": "VND",
  "items": [
    {
      "sku": "SKU-A",
      "quantity": 2,
      "unitPriceMinor": 75000
    }
  ]
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_1024
X-Correlation-Id: trace-6f5a
```

```json
{
  "id": "ord_1024",
  "externalReference": "ERP-2026-1042",
  "status": "CREATED",
  "currency": "VND",
  "totalMinor": 150000,
  "items": [
    {
      "sku": "SKU-A",
      "quantity": 2,
      "unitPriceMinor": 75000
    }
  ],
  "createdAt": "2026-11-27T08:00:00Z"
}
```

`Location` giúp client biết URI tra cứu đơn vừa tạo. Khi nhận được `201`, ERP nên lưu `id` đi kèm với `externalReference` để phục vụ đối soát và xử lý webhook.

### 4.2. Tra cứu đơn

```http
GET /v1/orders/ord_1024 HTTP/1.1
Host: sandbox.api.example.com
Authorization: Bearer <access-token>
Accept: application/json
X-Correlation-Id: trace-6f5b
```

Nếu tìm thấy đơn trong phạm vi quyền truy cập, server trả `200 OK` và `Order` đúng schema. Nếu không tồn tại hoặc không được phép tiết lộ sự tồn tại của đơn thuộc tenant khác, theo chính sách đã thống nhất trong ví dụ này server trả `404 Not Found`; client không được suy ra danh tính đơn từ sự khác nhau về lỗi.

### 4.3. Lỗi nghiệp vụ có cấu trúc

Ví dụ ERP gửi SKU có định dạng hợp lệ nhưng SKU không còn được bán. Payload đúng JSON, song không thỏa điều kiện nghiệp vụ:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Correlation-Id: trace-6f5c
```

```json
{
  "type": "https://docs.example.com/errors/sku-unavailable",
  "title": "Unprocessable order",
  "status": 422,
  "detail": "SKU-A is not available for ordering.",
  "instance": "/v1/orders",
  "code": "SKU_UNAVAILABLE",
  "correlationId": "trace-6f5c"
}
```

ERP nên xử lý bằng **`status` HTTP và `code` ổn định**, không tự phân tích câu trong `detail`. `detail` dành cho chẩn đoán và có thể thay đổi cách diễn đạt. Phần mô tả lỗi không nên tiết lộ dữ liệu nội bộ hoặc thông tin của tenant khác.

### 4.4. Phân biệt các nhóm lỗi và hành động client

| HTTP | Khi nào dùng trong hợp đồng mẫu | Ứng xử kỳ vọng từ ERP |
| --- | --- | --- |
| `400 Bad Request` | JSON sai cú pháp, thiếu trường bắt buộc, kiểu sai | Sửa payload, không retry nguyên xi |
| `401 Unauthorized` | Không có token, token hết hạn/không hợp lệ | Lấy token hợp lệ rồi gửi lại theo chính sách xác thực |
| `403 Forbidden` | Token hợp lệ nhưng thiếu scope/quyền | Dừng và yêu cầu cấp quyền đúng |
| `404 Not Found` | Không có đơn hoặc đơn ngoài phạm vi được phép tiết lộ | Kiểm tra ID và quyền; không suy ra tài nguyên của tenant khác |
| `409 Conflict` | Idempotency key bị tái sử dụng với payload khác, hoặc tham chiếu nghiệp vụ bị trùng | Đối soát ý định giao dịch, không tự tạo mã mới để retry mù |
| `422 Unprocessable Content` | Payload hợp lệ về cấu trúc nhưng vi phạm quy tắc nghiệp vụ | Sửa dữ liệu/nghiệp vụ trước khi gửi lại |
| `429 Too Many Requests` | Vượt hạn mức | Lùi thời gian gửi, tôn trọng `Retry-After` khi có |
| `500 Internal Server Error` | Lỗi server ngoài dự kiến | Kiểm tra trạng thái giao dịch trước khi retry thao tác tạo đơn |
| `503 Service Unavailable` | Phụ thuộc tạm thời không sẵn sàng | Retry có backoff, giới hạn lượt và idempotency |

Hợp đồng phải nêu hành vi của `Retry-After` đối với `429/503` khi được cung cấp; có thể là số giây hoặc thời điểm HTTP-date. Không hứa hẹn mọi lỗi tạm thời đều được sửa bằng retry ngay lập tức.

## 5. Hai điều khoản vận hành thường bị bỏ sót

### 5.1. Idempotency khi tạo đơn

Trong phạm vi hợp đồng ví dụ, API áp dụng chính sách:

1. ERP tạo một `Idempotency-Key` cho **một ý định tạo đơn** và dùng lại cùng khóa khi retry, không sinh khóa mới sau mỗi timeout.
2. Order Service ghi nhận khóa theo `(client_id, Idempotency-Key)` cùng dấu vết của request chuẩn hóa và kết quả đã xử lý, giữ **tối thiểu 72 giờ** theo thỏa thuận mẫu.
3. Retry cùng khóa và cùng nội dung trong thời hạn hiệu lực trả lại **cùng đơn hàng và cùng kết quả `201 Created`**, không tạo bản ghi mới.
4. Dùng lại cùng khóa với nội dung khác trả `409 Conflict`, mã lỗi ví dụ `IDEMPOTENCY_KEY_REUSED`.
5. `externalReference` vẫn có ràng buộc duy nhất theo client. Một tham chiếu đã dùng với idempotency key khác không tạo đơn mới; hệ thống trả `409` để ERP đối soát.
6. Sau thời hạn lưu khóa, ERP không được tự giả định retry là an toàn: trước tiên cần đối soát theo tham chiếu đã lưu hoặc quy trình hỗ trợ đã thỏa thuận.

Giá trị “72 giờ” là **quyết định nghiệp vụ trong tình huống giả định**, không phải yêu cầu mặc định của HTTP hay OpenAPI. Dự án thật phải chọn thời hạn dựa trên khoảng lỗi mạng, lịch batch, quy trình khôi phục và chính sách lưu dữ liệu.

Bài test quan trọng: gửi một lệnh tạo đơn, giả lập mất response, rồi gửi lại với cùng khóa. Kết quả hợp lệ là **một đơn hàng** với cùng ID, chứ không chỉ hai response thành công.

### 5.2. Webhook bất đồng bộ

Ví dụ webhook Order Service gửi đến endpoint do ERP đăng ký:

```http
POST /integrations/order-events HTTP/1.1
Host: erp.example.com
Content-Type: application/json
X-Webhook-Timestamp: 1795766470
X-Webhook-Signature: sha256=<hex-hmac-sha256>
```

```json
{
  "eventId": "evt_9001",
  "type": "order.status_changed",
  "occurredAt": "2026-11-27T08:01:00Z",
  "data": {
    "id": "ord_1024",
    "externalReference": "ERP-2026-1042",
    "status": "CONFIRMED"
  }
}
```

*Lưu ý:* `X-Webhook-Timestamp` phải là thời gian gửi tương ứng của lần giao webhook. Giá trị bên trên chỉ minh họa định dạng; khi triển khai, timestamp và chữ ký phải được tạo thực tế cho cùng lần gửi.

Quy ước bảo mật webhook cần được mô tả rõ, chẳng hạn:

```text
signedPayload = UTF8(timestamp + "." + rawRequestBody)
signature = HMAC_SHA256(subscriptionSecret, signedPayload)
header = "sha256=" + lowercaseHex(signature)
```

ERP xác minh chữ ký trên **byte body gốc** trước khi parse hoặc biến đổi JSON, so sánh giá trị chữ ký theo cách tránh rò rỉ khác biệt thời gian, và từ chối timestamp nằm ngoài cửa sổ chống phát lại đã thỏa thuận (ví dụ ±5 phút, với đồng hồ được đồng bộ). Mỗi lần giao lại phải có timestamp và chữ ký mới phù hợp. Bí mật ký webhook được cấp theo từng subscription, có quy trình thay khóa và không xuất hiện trong log.

Một chính sách giao nhận minh họa:

- ERP phản hồi `204 No Content` sau khi **lưu bền vững** sự kiện để xử lý; không cần chờ hoàn tất nghiệp vụ đồng bộ trong cùng kết nối HTTP.
- Nếu timeout hoặc nhận response khác `2xx`, Order Service thử giao lại với backoff và giới hạn số lần/khoảng thời gian đã thỏa thuận. Ví dụ chính sách hỗ trợ retry trong vòng 24 giờ, sau đó đưa vào danh sách cần xử lý thủ công.
- Cơ chế giao nhận có tính chất **at-least-once**: cùng `eventId` có thể đến nhiều lần. ERP phải khử trùng lặp theo `eventId`.
- Không giả định webhook đến đúng thứ tự. Khi nhận sự kiện cũ sau sự kiện mới, ERP phải có quy tắc xử lý phiên bản/trạng thái hoặc chủ động GET trạng thái hiện tại.
- Việc nhận `204` thể hiện đã nhận/lưu sự kiện, không đồng nghĩa chắc chắn hoàn thành toàn bộ nghiệp vụ phía ERP.
- Cần đối soát sự kiện chưa giao được và có cơ chế phát lại an toàn.

Thành công của `POST /v1/orders` và thành công của webhook là hai kết quả độc lập. Bàn giao phải có test mất webhook, giao trùng, đến sai thứ tự và chữ ký sai.

## 6. Biến đặc tả thành tiêu chí kiểm thử đo được

Tiêu chí kiểm thử tốt có đủ **điều kiện đầu vào, thao tác, kết quả cụ thể và bằng chứng kiểm tra**. Câu “API hoạt động ổn định” chưa đủ để ký nghiệm thu; câu “gửi request hợp lệ trả `201` và đúng schema, sau retry cùng khóa chỉ có một đơn hàng” có thể kiểm chứng được.

### Ma trận yêu cầu → kiểm thử → bằng chứng

| Mã | Yêu cầu hợp đồng | Thao tác kiểm thử | Điều kiện PASS |
| --- | --- | --- | --- |
| `CT-01` | Tạo đơn hợp lệ | POST với token có `orders:write`, khóa mới và payload mẫu | `201`, có `Location`, `Order` đúng schema, `totalMinor = 150000` |
| `CT-02` | Tra cứu đơn | GET ID trả từ `CT-01` với `orders:read` | `200`, ID và tham chiếu khớp, dữ liệu đúng schema |
| `CT-03` | Idempotency cùng ý định | POST lại cùng key và payload của `CT-01` | Cùng ID và kết quả `201`; hệ thống chỉ có một đơn |
| `CT-04` | Khóa trùng nhưng ý định khác | POST cùng key, thay `quantity` | `409` với mã lỗi ổn định; không tạo đơn mới |
| `CT-05` | Tham chiếu nghiệp vụ duy nhất | POST với `externalReference` cũ và key mới | `409`; không phát sinh bản ghi thứ hai |
| `CT-06` | Kiểm tra JSON/schema | Gửi JSON lỗi, thiếu `items`, hoặc `quantity` sai kiểu | `400`, `application/problem+json`, chỉ rõ lỗi phù hợp |
| `CT-07` | Kiểm tra nghiệp vụ | Gửi SKU hợp lệ về định dạng nhưng không được bán | `422` và `code = SKU_UNAVAILABLE` |
| `CT-08` | Xác thực | Gửi request thiếu hoặc có token không hợp lệ | `401`, không truy xuất/tạo tài nguyên |
| `CT-09` | Phân quyền | Gửi token thiếu scope cần thiết | `403`; không vượt quyền |
| `CT-10` | Cách ly tenant | GET ID đơn thuộc tenant khác | Theo quy ước ví dụ trả `404`; không lộ dữ liệu đơn |
| `CT-11` | Webhook hợp lệ | Đổi trạng thái đơn, nhận sự kiện đã ký | Xác minh chữ ký, lưu event và trả `204` |
| `CT-12` | Webhook gửi trùng | Giao cùng `eventId` hai lần | ERP chỉ áp dụng hiệu ứng nghiệp vụ một lần |
| `CT-13` | Webhook giả mạo/phát lại | Chữ ký sai hoặc timestamp quá hạn | ERP từ chối, không lưu như sự kiện hợp lệ |
| `CT-14` | Webhook trễ/sai thứ tự | Nhận thông báo trạng thái cũ sau trạng thái mới | ERP không ghi đè trạng thái mới thành cũ |
| `CT-15` | Giới hạn lưu lượng | Gửi vượt ngưỡng đã thỏa thuận | Nhận `429`, xử lý `Retry-After`/backoff, không bão retry |
| `CT-16` | Mất mạng giữa lúc tạo đơn | Server tạo đơn nhưng response không đến ERP | Retry cùng khóa không tạo trùng; đối soát xác định được một đơn |
| `CT-17` | Tải và độ trễ | Chạy profile lưu lượng đã phê duyệt, cả đọc và ghi | Đạt SLO đã thỏa thuận, không suy giảm quá ngưỡng |
| `CT-18` | Tương thích phiên bản | Chạy bộ contract test của client v1 trên bản phát hành mới | Các hành vi đã cam kết của v1 tiếp tục PASS |

Mỗi test nên liên kết trực tiếp đến `operationId`, trường schema, quy tắc nghiệp vụ hoặc chính sách vận hành đã ghi. Ví dụ `CT-04` kiểm tra cả HTTP `409` và **không có đơn mới**; nếu chỉ kiểm tra HTTP thì chưa chứng minh được an toàn dữ liệu.

### Mẫu Given–When–Then

```gherkin
Feature: Tao don hang an toan khi retry

  Scenario: Retry cung khoa sau khi mat response
    Given ERP co token voi quyen orders:write
    And khong ton tai don co externalReference "ERP-2026-1042"
    When ERP POST /v1/orders voi Idempotency-Key "order-erp-2026-1042"
    And request duoc xu ly nhung response dau tien bi mat
    And ERP POST lai request giong het voi cung Idempotency-Key
    Then ERP nhan ket qua tao don 201 voi cung order id
    And he thong chi co mot don cho externalReference "ERP-2026-1042"
```

Bộ kiểm thử tự động có thể dùng schema validation, contract testing phía consumer và test tích hợp môi trường sandbox. Nhưng **contract test không thay thế kiểm thử nghiệp vụ**: một response có schema hợp lệ vẫn có thể mang số tiền sai hoặc trạng thái không đúng thực tế.

### Mức độ kiểm thử và nơi thực hiện

| Tầng kiểm thử | Trả lời câu hỏi | Thực hiện ở đâu |
| --- | --- | --- |
| Schema/lint OpenAPI | YAML hợp lệ? `$ref` đúng? Security, status, schema có đủ? | CI của bên cung cấp |
| Provider contract test | Server thực tế trả đúng hợp đồng đã công bố? | CI và sandbox của Order Service |
| Consumer contract test | Bản client ERP đang chạy có giải mã/xử lý đúng? | CI và môi trường kiểm thử ERP |
| End-to-end nghiệp vụ | Tạo → GET → webhook → đồng bộ → đối soát đúng? | Sandbox kết nối hai bên |
| Security/negative test | Sai token, thiếu quyền, chữ ký giả, ID tenant khác có bị chặn? | Sandbox với test data riêng |
| Reliability/performance test | Retry, timeout, webhook lặp, tải cao ảnh hưởng ra sao? | Môi trường đủ gần cấu hình dự kiến |
| Smoke test sau triển khai | Endpoint, token, webhook và metric có hoạt động đúng? | Môi trường chính thức với giao dịch thử được kiểm soát |

Nếu bộ đặc tả thay đổi, chạy lại kiểm thử liên quan; nếu thay đổi có khả năng phá vỡ client, phải đánh giá phiên bản và lấy xác nhận của consumer trước khi phát hành.

## 7. Cách xây dựng bộ ví dụ và dữ liệu thử

Ví dụ nên có khả năng lặp lại và đối chiếu giữa tài liệu, mock, test script và log. Một bộ dữ liệu thử tối thiểu gồm:

| Dữ liệu | Giá trị minh họa | Công dụng |
| --- | --- | --- |
| Client hợp lệ | `erp_sandbox_a` | Tạo/đọc đơn thuộc tenant A |
| Client khác tenant | `erp_sandbox_b` | Xác minh không đọc được đơn của A |
| SKU còn bán | `SKU-A` | Test `201` và tính tổng tiền |
| SKU ngừng bán | `SKU-DISCONTINUED` | Test lỗi nghiệp vụ `422` |
| Tham chiếu mới | `ERP-2026-1042` | Test tạo mới, idempotency |
| Tham chiếu đã tồn tại | `ERP-2026-EXISTING` | Test xung đột nghiệp vụ |
| Subscription webhook | Endpoint sandbox ERP, secret riêng | Test chữ ký, replay, retry, trùng lặp |

Để test có thể chạy nhiều lần:

1. Dùng **namespace dữ liệu theo run** hoặc reset sandbox có kiểm soát; `externalReference` không được vô tình trùng từ lần chạy trước.
2. Cố định payload cần so sánh, nhưng không hard-code `id`, `createdAt`, token hoặc chữ ký nếu môi trường sinh động. So sánh các trường bất biến và lưu ID mới vào context test.
3. Kiểm tra kết quả ở hệ thống nguồn hoặc qua API kiểm chứng; riêng test idempotency phải kiểm tra số đơn thực tế, không chỉ hai response.
4. Tách credentials sandbox khỏi production. Không commit secret, access token hoặc thông tin cá nhân thật vào repository hay bộ log minh chứng.
5. Gắn test run ID/correlation ID vào log hai hệ thống để có thể truy vết cùng giao dịch.

Ví dụ kiểm tra bằng JavaScript/TypeScript ở mức ý tưởng:

```ts
const response = await client.post("/v1/orders", requestBody, {
  headers: {
    Authorization: `Bearer ${token}`,
    "Idempotency-Key": idempotencyKey
  }
});

expect(response.status).toBe(201);
expect(response.data.externalReference).toBe(requestBody.externalReference);
expect(response.data.totalMinor).toBe(
  requestBody.items.reduce(
    (sum, item) => sum + item.quantity * item.unitPriceMinor,
    0
  )
);
expect(response.headers.location).toContain(response.data.id);
```

Đây chỉ là một test minh họa; khi đưa vào CI cần thêm kiểm tra OpenAPI schema, các nhánh lỗi và các ràng buộc idempotency, quyền truy cập. Các thư viện sử dụng cũng phải được cấu hình để không hiển thị token trong output test thất bại.

## 8. Kiểm tra tính nhất quán trước khi gửi đối tác

Review chéo giữa đặc tả, tài liệu và bài test theo bảng sau:

| Câu hỏi review | Dấu hiệu chưa đạt | Cách khắc phục |
| --- | --- | --- |
| Operation nào cũng rõ method, path và quyền? | Tài liệu có endpoint nhưng OpenAPI thiếu `security` | Bổ sung scope, xác thực, trường hợp `401/403` |
| Request và response có schema nhất quán? | Ví dụ dùng `total` trong khi schema dùng `totalMinor` | Cập nhật một nguồn chuẩn và đồng bộ ví dụ |
| Trường thời gian, tiền và enum có ngữ nghĩa? | Chỉ ghi kiểu dữ liệu, không ghi đơn vị hoặc trạng thái | Thêm quy ước nghiệp vụ và test biên |
| Có đầy đủ các nhánh lỗi quan trọng? | Ví dụ mọi lỗi đều trả `500` | Phân loại `400/401/403/404/409/422/429/5xx` |
| Có quy tắc retry để tránh giao dịch lặp? | Client retry POST bằng khóa mới | Công bố idempotency và test mất response |
| Webhook có tính tới giao trùng, trễ, giả mạo? | Chỉ có một ví dụ event thành công | Bổ sung chữ ký, replay window, dedup, retry, xử lý thứ tự |
| Có test xuyên hai hệ thống? | Provider test pass nhưng ERP chưa chạy | Thực hiện E2E trong sandbox và lưu bằng chứng |
| Có đầu mối vận hành và cơ chế xử lý sự cố? | Không biết ai chịu trách nhiệm khi timeout | Bổ sung runbook, escalation và tiêu chí khôi phục |
| Có tài liệu tương thích/versioning? | Thay đổi enum hoặc đơn vị mà không thông báo | Đánh giá breaking change và lịch chuyển phiên bản |

Tài liệu hỗ trợ đọc bằng mắt rất cần thiết, nhưng một **nguồn hợp đồng có version cố định** mới giúp phát hiện sai khác trong CI. Quy ước tốt là version file OpenAPI đi cùng mã commit/release, lưu changelog và giữ các bản đã công bố để chạy kiểm thử hồi quy.

## 9. Chuẩn bị môi trường bàn giao và hướng dẫn vận hành

Trước buổi nghiệm thu, chủ API cần cung cấp rõ:

**Thông tin kết nối:** URL sandbox và production; cách đăng ký `client_id`/credential; OAuth token endpoint; scope; điều kiện network/TLS/IP allowlist nếu có; callback/webhook subscription URL; cách đăng ký và đổi khóa ký webhook. Không gửi bí mật qua tài liệu chung.

**Quy ước gọi API:** timeout kết nối và timeout tổng, retryable status, backoff, tôn trọng `Retry-After`, idempotency retention, giới hạn request, quy tắc tính tổng tiền, định dạng ngày giờ và encoding UTF-8. Không có con số hiệu năng hay hạn mức nào được coi là cam kết nếu hai bên chưa chốt.

**Quan sát và hỗ trợ:** tên môi trường, owner API, owner ERP, kênh báo sự cố, `X-Correlation-Id`, log và dashboard theo client/endpoint/status, cách đối soát đơn, cách xử lý webhook chưa giao thành công. Log cần loại bỏ token, secret và dữ liệu nhạy cảm.

**Quản lý phiên bản:** nơi lấy đặc tả và changelog, chính sách bổ sung trường/enum, cách công bố thay đổi breaking, lịch hỗ trợ v1 và yêu cầu nâng cấp. Đường dẫn `/v1` là cam kết về hợp đồng được hỗ trợ, không phải bảo đảm rằng backend sẽ giữ nguyên cấu trúc mã nguồn.

**Kế hoạch chạy thử:** khung giờ, test data, người trực hai bên, rollback cho cấu hình client, điều kiện dừng nếu phát hiện dữ liệu tiền sai, mất webhook hoặc tạo trùng đơn.

Có thể phân rõ vai trò bằng bảng trách nhiệm:

| Việc | Order Service | ERP | QA/đại diện nghiệp vụ |
| --- | --- | --- | --- |
| Công bố và cập nhật OpenAPI | Chủ trì | Review khả năng sử dụng | Xác nhận tính đầy đủ |
| Cấp môi trường và token sandbox | Chủ trì | Tiếp nhận, cấu hình an toàn | Xác minh test chạy được |
| Chuẩn bị consumer contract tests | Phối hợp | Chủ trì | Review kịch bản |
| Test webhook, signature, retry | Tạo sự kiện và xử lý giao lại | Xác minh, dedup, ACK | Xem kết quả và bằng chứng |
| Đối soát tiền, đơn và trạng thái | Xuất kết quả nguồn | Đối chiếu kết quả nhận | Ký xác nhận nghiệp vụ |
| Theo dõi sự cố sau phát hành | Phụ trách API và delivery | Phụ trách client và đồng bộ | Quyết định mức độ ảnh hưởng |

## 10. Tiêu chí ký nghiệm thu và bàn giao phát hành

Một biên bản bàn giao nên ghi **phiên bản đặc tả**, **phiên bản triển khai**, **môi trường**, **người chịu trách nhiệm**, **kết quả test** và **các ngoại lệ chưa xử lý**. Đánh dấu “đã hoàn thành” khi tất cả tiêu chí bắt buộc sau có bằng chứng:

1. **Hợp đồng được duyệt:** OpenAPI phiên bản cuối hợp lệ, schema và ví dụ nhất quán, quy tắc nghiệp vụ/bảo mật/webhook được xác nhận bằng văn bản.
2. **Tích hợp chạy thực tế:** ERP hoàn thành tối thiểu luồng tạo đơn → GET → nhận webhook → đối soát theo ID và tham chiếu nghiệp vụ.
3. **Không tạo trùng/mất giao dịch:** Các test timeout, retry, idempotency, webhook lặp và sai thứ tự có kết quả đạt hoặc ngoại lệ được xử lý rõ ràng.
4. **An toàn truy cập:** Token và scope đúng; truy cập khác tenant bị chặn; webhook giả mạo và replay không được chấp nhận.
5. **Lỗi dễ chẩn đoán:** Có mã lỗi ổn định, correlation ID, log hai phía và đầu mối vận hành đã thực hành truy vết một test lỗi.
6. **Hiệu năng/độ tin cậy đạt mục tiêu:** Các ngưỡng P95/P99, tỷ lệ lỗi, mức tải, thời gian retry, backlog webhook được đôi bên **chốt bằng số cụ thể** và kiểm thử trên môi trường phù hợp.
7. **Sẵn sàng phát hành:** Có lịch triển khai, smoke test, người trực, cơ chế dừng/đảo cấu hình an toàn và cách thông báo/khôi phục nếu kết quả nghiệm thu bị vi phạm.

Mẫu bảng ghi kết quả:

| Test ID | Kết quả | Bằng chứng | Người xác nhận | Ghi chú/ngoại lệ |
| --- | --- | --- | --- | --- |
| `CT-01` | PASS / FAIL / BLOCKED | Run ID, link báo cáo, correlation ID | API owner + ERP owner | ... |
| `CT-03` | PASS / FAIL / BLOCKED | ID đơn, số lượng bản ghi, log retry | QA + ERP owner | ... |
| `CT-11` | PASS / FAIL / BLOCKED | Event ID, signature verification, ACK | API owner + ERP owner | ... |
| `CT-17` | PASS / FAIL / BLOCKED | Báo cáo tải, biểu đồ latency và lỗi | SRE + ERP owner | ... |

Một test ở trạng thái **BLOCKED** không được tự xem như **PASS**. Nếu có ngoại lệ được chấp nhận, cần ghi rõ ảnh hưởng, thời hạn xử lý, người phê duyệt và ràng buộc trước khi đưa vào production. Ký nghiệm thu là xác nhận dựa trên bằng chứng và phạm vi đã chốt, không phải bảo đảm mọi lỗi tương lai đều không xảy ra.

## 11. Bài tập áp dụng: phát hiện hợp đồng chưa sẵn sàng

Một nhóm gửi cho đối tác ba thứ: file OpenAPI chỉ mô tả `POST /v1/orders` và response `200`, một ảnh chụp JSON `{ "total": 150000.0 }`, và câu “nếu lỗi hãy gọi lại”. Trên production, API thực tế trả `201`, trường `totalMinor` và webhook có thể gửi lại ba lần.

**Yêu cầu:** xác định ít nhất năm điểm chưa đủ để bàn giao và đề xuất bằng chứng kiểm thử cần bổ sung.

**Gợi ý giải:**

- OpenAPI chưa khớp response thực tế: phải thống nhất `201 Created`, header `Location` và schema `Order`.
- Ví dụ JSON khác tên/kiểu trường và chưa công bố đơn vị tiền; cần ví dụ có thể chạy cùng test tính tổng tiền bằng số nguyên.
- Không có chính sách idempotency cho retry POST, dễ tạo đơn trùng; cần khóa ổn định và test mất response.
- Không mô tả webhook, chữ ký, ACK, retry, duplicate hay thứ tự; cần đặc tả webhook cùng test giao lại và chống giả mạo.
- Thiếu phân loại lỗi, `code` ổn định và trách nhiệm xử lý từng nhóm HTTP status.
- Chưa công bố scope/token, phân quyền tenant, rate limit, timeout, môi trường sandbox, test data và đầu mối hỗ trợ.
- Không có ma trận test, kết quả đối soát hay biên bản chấp nhận giữa provider và consumer.

Nếu file OpenAPI, ví dụ, bài kiểm thử và hành vi runtime còn mâu thuẫn, chưa thể coi tích hợp là đã bàn giao dù endpoint có thể gọi thành công.

## 12. Bảng kiểm cuối cùng dành cho người bàn giao

Trước khi chuyển bộ tài liệu cho đội triển khai hoặc đối tác, hãy tự trả lời:

- Người chưa tham gia dự án có hiểu mục đích, ranh giới và thứ tự các luồng tích hợp?
- Mỗi endpoint có request, response, status, schema, quyền truy cập, ví dụ thành công và lỗi?
- Các trường dữ liệu có kiểu, đơn vị, quy tắc mặc định, giới hạn và ý nghĩa nhất quán?
- Idempotency, retry, timeout, webhook và đối soát đã có quy tắc rõ?
- Test có `ID`, đầu vào, kết quả mong đợi, môi trường và bằng chứng?
- Sandbox và hướng dẫn cấp quyền có đủ để phía nhận tự chạy thử an toàn?
- Có owner, đầu mối hỗ trợ, phiên bản, changelog, phương án phát hành và xử lý sự cố?
- Điều kiện ký nghiệm thu có thể kiểm chứng và được hai bên đồng thuận?

**Sản phẩm bàn giao tốt là một hợp đồng có thể thực thi và kiểm chứng.** OpenAPI định nghĩa cấu trúc; ví dụ làm rõ cách dùng; quy tắc nghiệp vụ giải thích ý nghĩa; kiểm thử và bằng chứng xác nhận hai hệ thống hiểu giống nhau; runbook duy trì sự an toàn sau khi đưa vào vận hành. Khi các phần này đồng bộ, việc tích hợp API trở thành một công việc có tiêu chí chấp nhận rõ ràng, giảm đáng kể rủi ro hiểu sai hợp đồng trong quá trình phát triển và vận hành.
