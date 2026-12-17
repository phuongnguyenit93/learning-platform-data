# Mô tả API bằng OpenAPI, ví dụ dữ liệu và quy ước lỗi

> **Trọng tâm bài học:** Mô tả cùng một thao tác HTTP bằng schema, ví dụ dữ liệu và quy ước lỗi để người gọi API có thể triển khai mà không phải đoán. **Nguyên tắc cốt lõi:** Hợp đồng chỉ đáng tin khi mã HTTP, header, body và các nhánh lỗi được đối chiếu với ứng dụng Python, không chỉ với trang tài liệu hiển thị.

## Mục tiêu học tập

- Phân biệt vai trò của schema, example và description trong một hợp đồng OpenAPI 3.1.
- Thiết kế request/response cho `POST /orders`, bao gồm trường bắt buộc, giới hạn giá trị và header `Location`.
- Ánh xạ JSON hỏng, dữ liệu sai và xung đột nghiệp vụ sang mã HTTP cùng Problem Details nhất quán.
- Đối chiếu tài liệu OpenAPI với model, exception handler và kiểm thử của ứng dụng FastAPI.
- Đánh giá tác động đến client khi thay đổi schema, ví dụ hoặc mã lỗi trước khi phát hành.

Một API không chỉ là danh sách URL. Người gọi còn cần biết dữ liệu nào bắt buộc, số lượng được phép bao nhiêu, khi thành công sẽ nhận gì và phải xử lý lỗi như thế nào. Nếu những điều này chỉ nằm trong mã Python hoặc trong trao đổi miệng, giao diện người dùng, tác vụ nền và dịch vụ tích hợp rất dễ hiểu khác nhau.

Bài học này dùng một API tạo đơn hàng nhỏ để xây dựng hợp đồng API có thể đọc, kiểm tra và đưa vào quy trình phát hành ứng dụng Python. Mục tiêu không phải tạo trang tài liệu đẹp trước tiên, mà là làm cho mô tả, ví dụ và phản hồi thực tế thống nhất với nhau.

## 1. OpenAPI mô tả hợp đồng, không thay thế phần triển khai

OpenAPI là cách mô tả HTTP API độc lập với ngôn ngữ lập trình. Từ một tài liệu YAML hoặc JSON, công cụ có thể dựng giao diện tra cứu, hỗ trợ sinh mã client và kiểm tra hợp đồng. Bài này cố định ví dụ ở **OpenAPI 3.1.0**, không coi đây là lời khẳng định về phiên bản mới nhất. Đối chiếu cú pháp tại [đặc tả OpenAPI 3.1.0](https://spec.openapis.org/oas/v3.1.0.html).

Có thể hình dung các lớp trách nhiệm như sau:

```mermaid
flowchart TD
    A["Hành vi nghiệp vụ đã chốt"] --> B["Hợp đồng OpenAPI"]
    B --> C["Schema đầu vào, đầu ra và header"]
    B --> D["Ví dụ dữ liệu và ý nghĩa nghiệp vụ"]
    B --> E["Mã HTTP, quy ước lỗi và xác thực"]
    C --> F["Ứng dụng Python kiểm tra dữ liệu"]
    F --> G["Nghiệp vụ và giao dịch cơ sở dữ liệu"]
    G --> H["HTTP response thực tế"]
    D --> I["Kiểm thử đối chiếu hợp đồng"]
    E --> I
    H --> I
    I --> J["Duyệt bản phát hành"]
    I -->|"Có sai lệch"| B
```

Một dòng `minimum: 1` trong tài liệu không tự ngăn dịch vụ Flask nhận số âm. Tương tự, khai báo phản hồi `409` không tự tạo nhánh xử lý trùng dữ liệu. Cần có mã thực thi và kiểm thử tương ứng.

Phân biệt ba thành phần dễ nhầm:

| Thành phần | Vai trò | Không bảo đảm được điều gì? |
|---|---|---|
| Schema | Quy định cấu trúc và ràng buộc dữ liệu | Không diễn đạt hết nghiệp vụ nhiều bước |
| Example | Minh họa một giá trị cụ thể | Không thay thế toàn bộ tập giá trị hợp lệ |
| Description | Giải thích ý nghĩa, điều kiện, cách sử dụng | Không được thực thi chỉ vì đã viết trong tài liệu |

Ví dụ `quantity: 2` không có nghĩa số lượng luôn phải bằng 2. Giới hạn `1..100` phải nằm trong schema; lý do giới hạn có thể nằm trong `description`.

## 2. Chốt hành vi trước khi viết YAML

Xét một dịch vụ Python nhận yêu cầu tạo đơn hàng cho **một dòng sản phẩm**. Đây là phạm vi cố ý thu nhỏ để tập trung vào hợp đồng, không phải mô hình thương mại điện tử đầy đủ.

Quy ước của ví dụ:

- Endpoint: `POST /orders`.
- `external_ref`: mã tham chiếu do bên gọi tạo, dài từ 1 đến 64 ký tự.
- `sku`: mã sản phẩm, dài từ 1 đến 32 ký tự.
- `quantity`: số nguyên từ 1 đến 100.
- Cả ba trường đều bắt buộc; không nhận trường ngoài danh sách.
- Thành công trả `201 Created`, một đối tượng đơn hàng và header `Location`.
- Nếu `external_ref` đã tồn tại, trả `409 Conflict`. Ví dụ này không triển khai cơ chế gửi lại yêu cầu có tính idempotent; gửi lại cùng mã không tự trả lại đơn cũ.
- JSON không phân tích được trả `400`; JSON phân tích được nhưng không đạt kiểm tra đầu vào trả `422`.
- Mọi thời điểm trong đầu ra dùng UTC. Ví dụ này tuần tự hóa UTC bằng hậu tố `Z`.
- Đơn mới ở trạng thái `accepted`. Trạng thái này không khẳng định đã thanh toán hoặc đã giao hàng.

`external_ref` trong ví dụ là duy nhất trên toàn bộ kho dữ liệu minh họa. Với hệ thống nhiều khách hàng, cần mô tả rõ phạm vi duy nhất, chẳng hạn cặp `(tenant_id, external_ref)`, đồng thời kiểm tra quyền truy cập tương ứng.

### Một lần gọi thành công

```http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json, application/problem+json

{
  "external_ref": "PO-2026-0042",
  "sku": "BOOK-PY-01",
  "quantity": 2
}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/7c495ff3-048c-4c9b-88cb-58dbed322f48

{
  "id": "7c495ff3-048c-4c9b-88cb-58dbed322f48",
  "external_ref": "PO-2026-0042",
  "sku": "BOOK-PY-01",
  "quantity": 2,
  "status": "accepted",
  "created_at": "2026-04-15T08:30:00Z"
}
```

Các địa chỉ `example.com`, mã đơn và thời điểm trên đều là dữ liệu minh họa. `Location` chỉ ra URI của tài nguyên vừa tạo. Một dịch vụ hoàn chỉnh cần triển khai việc tra cứu tài nguyên đó; bài này chỉ mô tả thao tác tạo, không tuyên bố đã có endpoint đọc đơn hàng.

## 3. Đọc và thiết kế cấu trúc tài liệu OpenAPI

Những phần thường cần trong tài liệu:

| Khóa | Nội dung cần diễn đạt |
|---|---|
| `openapi` | Phiên bản đặc tả dùng để đọc tài liệu |
| `info` | Tên, mô tả và phiên bản hợp đồng của dịch vụ |
| `servers` | Địa chỉ gốc để công cụ ghép với đường dẫn |
| `paths` | Các đường dẫn và thao tác HTTP |
| `operationId` | Tên thao tác ổn định, duy nhất trong tài liệu |
| `requestBody` | Kiểu nội dung và dữ liệu gửi trong body |
| `responses` | Các phản hồi theo mã HTTP |
| `components` | Schema và thành phần có thể tái sử dụng |

`openapi: 3.1.0` và `info.version: 1.0.0` có ý nghĩa khác nhau: một giá trị là phiên bản ngôn ngữ mô tả, giá trị kia là phiên bản hợp đồng do nhóm phát triển quản lý. Chúng cũng không tự quyết định có tiền tố `/v1` trong URL hay không.

### Bắt buộc có trường khác với không nhận null

Schema này yêu cầu có `quantity` và chỉ nhận số nguyên trong khoảng cho phép:

```yaml
type: object
required: [quantity]
properties:
  quantity:
    type: integer
    minimum: 1
    maximum: 100
additionalProperties: false
```

Các trường hợp khác nhau cần được suy nghĩ riêng:

| JSON | Kết quả theo schema trên |
|---|---|
| `{}` | Sai vì thiếu `quantity` |
| `{"quantity": null}` | Sai vì `null` không phải số nguyên |
| `{"quantity": 1}` | Hợp lệ |
| `{"quantity": 2.0}` | Hợp lệ theo JSON Schema vì giá trị không có phần thập phân khác 0 |
| `{"quantity": "1"}` | Sai theo hợp đồng vì đây là chuỗi |
| `{"quantity": 0}` | Sai vì nhỏ hơn giới hạn |
| `{"quantity": 1, "debug": true}` | Sai vì có trường ngoài danh sách |

Trong OpenAPI 3.1, có thể diễn đạt trường chấp nhận null bằng `type: [string, "null"]`. Việc có mặt trong danh sách `required` vẫn là quyết định riêng. Không trộn cách viết `nullable: true` của OpenAPI 3.0 vào ví dụ 3.1.

Không đặt `default: 1` để che việc thiếu dữ liệu nếu nghiệp vụ yêu cầu người gọi phải chọn số lượng. `default` cũng không bảo đảm mọi máy chủ hoặc client sẽ tự chèn giá trị đó.

Các định dạng như `uuid` và `date-time` hữu ích cho công cụ và người đọc, nhưng mức kiểm tra `format` tùy bộ kiểm tra. Hãy kiểm thử ràng buộc quan trọng trên ứng dụng thực tế, thay vì chỉ thấy có `format` là cho rằng mọi chuỗi sai đều đã bị chặn.

### Tách dữ liệu ghi vào khỏi dữ liệu đọc ra

Không nên dùng một model chứa toàn bộ cột cơ sở dữ liệu cho cả request và response. Trong ví dụ:

- Người gọi được chọn `external_ref`, `sku`, `quantity`.
- Máy chủ sinh `id`, `status`, `created_at`.
- Schema đầu vào không có các trường do máy chủ quản lý.

Tách `OrderCreate` và `Order` làm ý định rõ hơn, đồng thời tránh vô tình nhận `status: "paid"` do người gọi tự truyền. Nếu dùng chung schema với `readOnly` hoặc `writeOnly`, vẫn cần kiểm tra cách framework và công cụ sinh client xử lý chúng; đó không phải cơ chế phân quyền.

### Với tham số không nằm trong body

Một trường `order_id` nằm trong URL phải được mô tả bằng parameter `in: path`, không thêm nó vào `requestBody`. Parameter trên path phải có `required: true`. Tham số tìm kiếm như `limit` thường dùng `in: query`.

Ví dụ đoạn trích cho thao tác tra cứu, **chưa phải phần của hợp đồng tạo đơn ở dưới**:

```yaml
parameters:
  - name: order_id
    in: path
    required: true
    schema:
      type: string
      format: uuid
```

Khi có mảng hoặc bộ lọc phức tạp trong query, hãy ghi cả cách tuần tự hóa và ví dụ URL. `?tag=python&tag=api` và `?tag=python,api` không tự nhiên là cùng một quy ước.

## 4. Một hợp đồng đầy đủ cho thao tác tạo đơn

Tài liệu sau có thể được lưu thành một tài liệu OpenAPI độc lập khi thực hành. Các schema dùng `$ref` để tránh lặp cấu trúc. Mỗi mã lỗi quan trọng có mô tả riêng, không gộp tất cả thành một phản hồi `default` mơ hồ.

```yaml
openapi: 3.1.0
info:
  title: Order Creation API
  version: 1.0.0
  description: API minh họa tạo đơn hàng một dòng sản phẩm.
servers:
  - url: https://api.example.com
    description: Địa chỉ minh họa, không dùng làm máy chủ thật.
tags:
  - name: Orders
    description: Thao tác tạo đơn hàng.
paths:
  /orders:
    post:
      tags: [Orders]
      operationId: create_order
      summary: Tạo đơn hàng
      description: >-
        external_ref phải chưa tồn tại. Gửi lại một mã đã dùng trả 409,
        không tự trả lại đơn cũ. JSON hỏng trả 400; dữ liệu không đạt
        kiểm tra đầu vào trả 422. Ví dụ không triển khai xác thực.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/OrderCreate'
            examples:
              twoBooks:
                summary: Đặt hai cuốn sách
                value:
                  external_ref: PO-2026-0042
                  sku: BOOK-PY-01
                  quantity: 2
              minimumQuantity:
                summary: Số lượng nhỏ nhất được chấp nhận
                value:
                  external_ref: PO-2026-0043
                  sku: BOOK-PY-01
                  quantity: 1
      responses:
        '201':
          description: Đơn hàng được tạo và ở trạng thái accepted.
          headers:
            Location:
              description: URI của đơn hàng vừa tạo.
              schema:
                type: string
                format: uri-reference
              example: /orders/7c495ff3-048c-4c9b-88cb-58dbed322f48
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
              examples:
                created:
                  value:
                    id: 7c495ff3-048c-4c9b-88cb-58dbed322f48
                    external_ref: PO-2026-0042
                    sku: BOOK-PY-01
                    quantity: 2
                    status: accepted
                    created_at: '2026-04-15T08:30:00Z'
        '400':
          description: Body không phân tích được thành JSON.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
              examples:
                invalidJson:
                  value:
                    type: https://api.example.com/problems/invalid-json
                    title: JSON không hợp lệ
                    status: 400
                    detail: Không thể phân tích body JSON.
                    instance: urn:uuid:d90aa2da-5cab-4a0c-a65b-eec366f17817
                    code: INVALID_JSON
                    trace_id: d90aa2da-5cab-4a0c-a65b-eec366f17817
        '409':
          description: external_ref đã được sử dụng.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
              examples:
                duplicateReference:
                  value:
                    type: https://api.example.com/problems/order-reference-conflict
                    title: Mã tham chiếu bị trùng
                    status: 409
                    detail: external_ref đã được sử dụng.
                    instance: urn:uuid:c08c35b5-49ef-479a-977a-3de2a7190520
                    code: ORDER_REFERENCE_CONFLICT
                    trace_id: c08c35b5-49ef-479a-977a-3de2a7190520
        '422':
          description: JSON đọc được nhưng dữ liệu đầu vào không hợp lệ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/ValidationProblem'
              examples:
                invalidQuantity:
                  value:
                    type: https://api.example.com/problems/validation-error
                    title: Dữ liệu không hợp lệ
                    status: 422
                    detail: Kiểm tra lại dữ liệu được gửi lên.
                    instance: urn:uuid:897e8235-0e76-4d3c-b585-470ef4cab48b
                    code: VALIDATION_ERROR
                    trace_id: 897e8235-0e76-4d3c-b585-470ef4cab48b
                    errors:
                      - location: [body, quantity]
                        code: INVALID_FIELD
                        message: Giá trị không hợp lệ hoặc thiếu trường bắt buộc.
        '500':
          description: Lỗi nội bộ; phản hồi không chứa chi tiết triển khai.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    OrderCreate:
      type: object
      additionalProperties: false
      required: [external_ref, sku, quantity]
      properties:
        external_ref:
          type: string
          minLength: 1
          maxLength: 64
          description: Mã tham chiếu duy nhất do bên gọi cung cấp.
        sku:
          type: string
          minLength: 1
          maxLength: 32
          description: Mã sản phẩm; ví dụ không kiểm tra danh mục sản phẩm.
        quantity:
          type: integer
          minimum: 1
          maximum: 100
    Order:
      type: object
      additionalProperties: false
      required: [id, external_ref, sku, quantity, status, created_at]
      properties:
        id:
          type: string
          format: uuid
        external_ref:
          type: string
          minLength: 1
          maxLength: 64
        sku:
          type: string
          minLength: 1
          maxLength: 32
        quantity:
          type: integer
          minimum: 1
          maximum: 100
        status:
          type: string
          enum: [accepted]
        created_at:
          type: string
          format: date-time
          description: Thời điểm tạo theo UTC.
    Problem:
      type: object
      required: [type, title, status, detail, instance, code, trace_id]
      properties:
        type:
          type: string
          format: uri-reference
          description: Định danh ổn định của loại lỗi.
        title:
          type: string
          description: Tóm tắt ngắn để con người đọc.
        status:
          type: integer
          minimum: 400
          maximum: 599
          description: Phải khớp mã HTTP thực tế theo quy ước dịch vụ.
        detail:
          type: string
          description: Thông tin an toàn về lần xảy ra lỗi này.
        instance:
          type: string
          format: uri-reference
          description: Định danh lần xảy ra lỗi, ví dụ một URN UUID.
        code:
          type: string
          description: Mã lỗi ổn định để client phân nhánh xử lý.
        trace_id:
          type: string
          format: uuid
          description: Mã đối chiếu với log của dịch vụ minh họa.
      additionalProperties: true
    FieldError:
      type: object
      additionalProperties: false
      required: [location, code, message]
      properties:
        location:
          type: array
          description: Nguồn dữ liệu rồi đến tên trường hoặc chỉ số phần tử.
          minItems: 1
          items:
            anyOf:
              - type: string
              - type: integer
                minimum: 0
        code:
          type: string
        message:
          type: string
    ValidationProblem:
      allOf:
        - $ref: '#/components/schemas/Problem'
        - type: object
          required: [errors]
          properties:
            errors:
              type: array
              minItems: 1
              items:
                $ref: '#/components/schemas/FieldError'
```

### Những quyết định cần đọc cùng YAML

1. **Mã HTTP được viết trong dấu nháy.** Tránh bộ đọc YAML suy luận chúng thành khóa số không như công cụ OpenAPI mong đợi.
2. **Ví dụ ở cấp media type dùng map có tên.** `twoBooks` là tên ví dụ, `value` mới là dữ liệu được gửi. Không gửi cả lớp bọc `summary` và `value` lên API.
3. **Không để ví dụ sai dưới schema đầu vào hợp lệ.** Ví dụ gửi `quantity: 0` nên nằm trong tình huống kiểm thử lỗi hoặc phần hướng dẫn riêng. Nội dung phản hồi lỗi tương ứng có thể nằm dưới `422` như trên.
4. **Problem cho phép trường mở rộng.** Vì `ValidationProblem` bổ sung `errors`, không đặt `additionalProperties: false` ở schema cha rồi ghép bằng `allOf`. `allOf` yêu cầu thỏa đồng thời các schema, không phải thao tác ghi đè thuộc tính của lớp cha.
5. **Schema Problem là lớp bao chung.** Chỉ kiểm tra schema này chưa đủ để chứng minh mã `409` luôn đi với `ORDER_REFERENCE_CONFLICT`. Quy tắc ghép mã HTTP, `type`, `code` cần được kiểm thử; nếu cần kiểm tra hoàn toàn bằng schema, có thể tách schema lỗi cụ thể với `const`.
6. **Quy ước ký tự trắng chưa được bổ sung.** `minLength: 1` không cấm một chuỗi chỉ có dấu cách. Nếu nghiệp vụ yêu cầu trim hoặc cấm khoảng trắng, phải thay đổi cả mô tả, schema phù hợp và mã kiểm tra, không âm thầm xử lý khác hợp đồng.

Trong bản dùng thật, chỉ khai báo `servers` trỏ tới các môi trường được phép sử dụng. Nếu có xác thực, cần bổ sung `securitySchemes`, yêu cầu `security`, quyền cần thiết và các phản hồi liên quan. Tài liệu không có xác thực trong ví dụ không phải khuyến nghị công khai endpoint tạo đơn ngoài Internet.

## 5. Quy ước lỗi để client xử lý được

### Dùng mã HTTP và nội dung lỗi cho đúng vai trò

HTTP status cho biết loại kết quả chung. Mã lỗi nghiệp vụ cho biết nguyên nhân cụ thể. Không trả `200 OK` kèm `{"success": false}` cho mọi lỗi: middleware, client và hệ thống giám sát có thể hiểu đó là yêu cầu thành công.

Một bảng quy ước cho dịch vụ thực tế có thể bắt đầu như sau:

| Mã HTTP | Trường hợp sử dụng | Client thường cần làm gì? |
|---|---|---|
| `400` | Yêu cầu không đọc được hoặc sai cú pháp theo quy ước đã công bố | Sửa cách tạo yêu cầu |
| `401` | Thiếu thông tin xác thực hợp lệ | Lấy hoặc làm mới thông tin xác thực; chú ý header `WWW-Authenticate` phù hợp |
| `403` | Không được phép thực hiện thao tác | Không lặp lại nguyên yêu cầu với cùng quyền |
| `404` | Tài nguyên không tồn tại hoặc không được phép tiết lộ sự tồn tại | Kiểm tra định danh và ngữ cảnh truy cập |
| `409` | Xung đột với trạng thái hiện tại, như mã tham chiếu bị trùng | Đối chiếu trạng thái rồi quyết định thao tác mới |
| `422` | Nội dung đọc được nhưng không đạt kiểm tra đầu vào của API này | Hiển thị lỗi tại trường tương ứng |
| `429` | Vượt giới hạn tần suất | Tuân thủ chính sách chờ, kể cả `Retry-After` nếu có |
| `500` | Lỗi nội bộ không dự kiến | Ghi nhận mã tra cứu; không mặc định gửi lại thao tác tạo |
| `503` | Dịch vụ tạm thời chưa sẵn sàng | Chờ theo chính sách; chỉ gửi lại khi an toàn |

Không phải mọi API đều tách `400` và `422` giống nhau. Điều quan trọng là thống nhất trong nhóm, diễn đạt rõ và không để framework mặc định quyết định khác tài liệu mà không ai nhận ra. Bảng này là hướng dẫn mở rộng, không tuyên bố endpoint minh họa đã triển khai toàn bộ các mã trên.

### Một định dạng chung dựa trên Problem Details

[Problem Details theo RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) cung cấp định dạng JSON lỗi với media type `application/problem+json`. Các trường chuẩn gồm `type`, `title`, `status`, `detail`, `instance`; dịch vụ có thể thêm trường mở rộng. Trong bài này, `code`, `trace_id`, `errors` là quy ước riêng, không phải tên trường bắt buộc do RFC đặt ra.

Cách sử dụng trong ứng dụng:

- Phân nhánh logic bằng `code` hoặc `type` ổn định, không so sánh câu tiếng Việt trong `detail`.
- Dùng `title` để tóm tắt loại lỗi, `detail` để giải thích an toàn cho lần lỗi cụ thể.
- Duy trì cùng quan hệ giữa HTTP status và trường `status` trong JSON.
- Dùng `instance` nhận diện lần lỗi. Ví dụ chọn URN thay vì hứa rằng client có thể mở một trang hỗ trợ.
- Ghi `trace_id` vào log để tìm lại sự kiện; không dùng nó làm bằng chứng người gọi có quyền đọc log.
- Không yêu cầu client phải hiểu mọi trường mở rộng mới thêm vào Problem.

RFC không bắt buộc mọi trường chuẩn đều có mặt ở mọi phản hồi; danh sách `required` trong schema là lựa chọn chặt hơn của dịch vụ này.

### Không đưa thông tin nội bộ vào lỗi

Một lỗi cơ sở dữ liệu có thể chứa tên bảng, câu SQL, chuỗi kết nối hoặc dữ liệu người khác. Không trả trực tiếp `str(exc)` hoặc toàn bộ `exc.errors()` ra ngoài chỉ vì chúng thuận tiện khi gỡ lỗi.

Ví dụ không nên trả:

```json
{
    "detail": "IntegrityError: duplicate key in internal_customer_orders"
}
```

Thay vào đó, ánh xạ lỗi đã biết sang `ORDER_REFERENCE_CONFLICT`, ghi chi tiết cần thiết vào log có kiểm soát truy cập và trả một mã tra cứu. Với đầu vào nhạy cảm, tránh ghi lại toàn bộ body, token hoặc mật khẩu vào cả log lẫn tài liệu ví dụ.

Lỗi phát sinh tại reverse proxy, cổng API hoặc máy chủ ASGI/WSGI có thể chưa đi qua bộ xử lý lỗi của ứng dụng. Nếu tổ chức yêu cầu định dạng lỗi thống nhất toàn tuyến, phải kiểm thử cả những lớp đó; một exception handler Python không đủ để bảo đảm toàn bộ đường truyền.

## 6. Sản phẩm mẫu: liên kết hợp đồng với ứng dụng Python

**Kịch bản đầu-cuối:** Một client gửi `external_ref: PO-TEST-01`, `sku: BOOK-PY-01`, `quantity: 2` tới dịch vụ tạo đơn một dòng sản phẩm. Kho minh họa ban đầu rỗng; yêu cầu đầu tiên tạo đơn `accepted`, còn yêu cầu thứ hai cùng mã tham chiếu phải nhận `409` mà không tạo thêm đơn. Sản phẩm gồm hợp đồng YAML đầy đủ ở mục 4, ứng dụng `app.py` và bộ kiểm thử bên dưới; tất cả sử dụng cùng các quy ước đã chốt ở mục 2.

Có hai cách tổ chức chính:

- **Design-first:** chỉnh tài liệu OpenAPI trước, duyệt với người dùng API rồi triển khai theo hợp đồng đã chốt.
- **Code-first:** mô hình dữ liệu và khai báo route tạo ra OpenAPI; nhóm phát triển duyệt bản sinh ra như một sản phẩm phát hành.

Với FastAPI, cách thứ hai thuận tiện vì model và khai báo route hỗ trợ sinh tài liệu. Với ứng dụng Flask hoặc khung WSGI khác, có thể duy trì hợp đồng riêng hoặc dùng công cụ tích hợp tương ứng. Dù chọn cách nào, cần một nguồn có thẩm quyền và một bước phát hiện sai lệch, không duy trì hai bản độc lập bằng trí nhớ.

### Ví dụ FastAPI: khai báo và thực thi cùng một quy ước

Mã dưới đây dùng cú pháp Python 3.10+ và Pydantic v2. Đây là ví dụ học tập cho một tiến trình, lưu dữ liệu trong bộ nhớ; chưa phải dịch vụ sản xuất. Khả năng thay exception handler được mô tả trong [tài liệu xử lý lỗi chính thức của FastAPI](https://fastapi.tiangolo.com/tutorial/handling-errors/).

```python
from datetime import datetime, timezone
import logging
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

logger = logging.getLogger(__name__)
app = FastAPI(title="Order Creation API", version="1.0.0")


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_ref: Annotated[str, Field(min_length=1, max_length=64)]
    sku: Annotated[str, Field(min_length=1, max_length=32)]
    quantity: Annotated[int, Field(strict=True, ge=1, le=100)]

    @field_validator("quantity", mode="before")
    @classmethod
    def normalize_json_integer(cls, value: object) -> object:
        # JSON Schema integer xét giá trị, không phân biệt 2 và 2.0.
        # Không ép chuỗi hoặc bool; strict=True vẫn loại hai kiểu đó.
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value


class Order(OrderCreate):
    id: UUID
    status: Literal["accepted"]
    created_at: datetime


class OrderReferenceConflict(Exception):
    pass


orders_by_ref: dict[str, Order] = {}


def problem(status: int, kind: str, code: str, title: str,
            detail: str, *, errors: list[dict] | None = None,
            trace_id: str | None = None) -> JSONResponse:
    trace_id = trace_id or str(uuid4())
    body = {
        "type": f"https://api.example.com/problems/{kind}",
        "title": title,
        "status": status,
        "detail": detail,
        "instance": f"urn:uuid:{trace_id}",
        "code": code,
        "trace_id": trace_id,
    }
    if errors is not None:
        body["errors"] = errors
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content=body,
    )


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request,
                          exc: RequestValidationError):
    # Không trả input, ctx hoặc lỗi nội bộ nguyên bản về client.
    if any(error["type"] == "json_invalid" for error in exc.errors()):
        return problem(
            400, "invalid-json", "INVALID_JSON",
            "JSON không hợp lệ", "Không thể phân tích body JSON.",
        )
    errors = [
        {
            "location": list(error["loc"]),
            "code": "INVALID_FIELD",
            "message": "Giá trị không hợp lệ hoặc thiếu trường bắt buộc.",
        }
        for error in exc.errors()
    ]
    return problem(
        422, "validation-error", "VALIDATION_ERROR",
        "Dữ liệu không hợp lệ", "Kiểm tra lại dữ liệu được gửi lên.",
        errors=errors,
    )


@app.exception_handler(OrderReferenceConflict)
async def duplicate_reference(request: Request,
                              exc: OrderReferenceConflict):
    return problem(
        409, "order-reference-conflict", "ORDER_REFERENCE_CONFLICT",
        "Mã tham chiếu bị trùng", "external_ref đã được sử dụng.",
    )


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    trace_id = str(uuid4())
    logger.error(
        "Unhandled order API error trace_id=%s", trace_id,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return problem(
        500, "internal-error", "INTERNAL_ERROR",
        "Lỗi nội bộ", "Không thể hoàn tất yêu cầu.",
        trace_id=trace_id,
    )


class Problem(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: Annotated[str, Field(json_schema_extra={"format": "uri-reference"})]
    title: str
    status: Annotated[int, Field(ge=400, le=599)]
    detail: str
    instance: Annotated[str, Field(json_schema_extra={"format": "uri-reference"})]
    code: str
    trace_id: UUID


class FieldError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: Annotated[
        list[str | Annotated[int, Field(ge=0)]], Field(min_length=1)
    ]
    code: str
    message: str


# Hai model này không chứa model con nên schema không có $ref lồng nhau.
# Ghép schema nội tuyến để tài liệu sinh ra không phụ thuộc một URL bên ngoài.
problem_schema = Problem.model_json_schema()
validation_schema = {
    **problem_schema,
    "title": "ValidationProblem",
    "required": [*problem_schema["required"], "errors"],
    "properties": {
        **problem_schema["properties"],
        "errors": {
            "type": "array",
            "minItems": 1,
            "items": FieldError.model_json_schema(),
        },
    },
}


@app.post(
    "/orders",
    operation_id="create_order",
    status_code=201,
    response_model=Order,
    responses={
        201: {
            "description": "Đơn hàng được tạo ở trạng thái accepted.",
            "headers": {
                "Location": {
                    "description": "URI của đơn hàng vừa tạo.",
                    "schema": {"type": "string", "format": "uri-reference"},
                }
            },
        },
        400: {
            "description": "Body không phân tích được thành JSON.",
            "content": {"application/problem+json": {"schema": problem_schema}},
        },
        409: {
            "description": "external_ref đã được sử dụng.",
            "content": {"application/problem+json": {"schema": problem_schema}},
        },
        422: {
            "description": "Dữ liệu đầu vào không hợp lệ.",
            "content": {"application/problem+json": {"schema": validation_schema}},
        },
        500: {
            "description": "Lỗi nội bộ.",
            "content": {"application/problem+json": {"schema": problem_schema}},
        },
    },
)
def create_order(payload: OrderCreate, response: Response) -> Order:
    if payload.external_ref in orders_by_ref:
        raise OrderReferenceConflict()
    order = Order(
        **payload.model_dump(),
        id=uuid4(),
        status="accepted",
        created_at=datetime.now(timezone.utc),
    )
    orders_by_ref[payload.external_ref] = order
    response.headers["Location"] = f"/orders/{order.id}"
    return order
```

Trong đoạn trên, hai model lỗi không chứa model con. Vì vậy có thể ghép schema nội tuyến mà không để lại `$ref` tới một URL minh họa. Với hệ thống lớn, nên đưa schema dùng chung vào `components.schemas` và dùng tham chiếu nội bộ thay vì lặp chúng tại từng response. Nếu gọi `model_json_schema()` cho model có cấu trúc lồng nhau, phải xử lý cả các định nghĩa và tham chiếu được sinh ra, không chỉ chép riêng phần `properties`.

Các model lỗi ở đây phục vụ việc mô tả. Việc khai báo chúng **không thay thế** các handler trả `application/problem+json` và không tự kiểm tra body lỗi được tạo thủ công.

Ba quyết định thiết kế giúp nối tài liệu với mã thực thi:

1. **Tách quyền ghi và dữ liệu trả về:** `OrderCreate` không nhận `id`, `status`, `created_at`; `Order` bổ sung chúng ở đầu ra. Client không thể tự chọn trạng thái đã thanh toán chỉ bằng cách thêm trường vào request.
2. **Giữ mã lỗi cho máy, thông báo cho người:** Handler trả `code` ổn định và `application/problem+json`, thay vì buộc client phân tích câu tiếng Việt trong `detail`. Dữ liệu lỗi đầu vào chỉ gồm vị trí và thông báo đã được lọc.
3. **Mô tả đi cùng bằng chứng hành vi:** Route khai báo `201`, `Location` và các nhánh lỗi; kiểm thử kiểm tra giá trị thực tế. Chỉ khai báo một response trong OpenAPI không được tính là đã triển khai nhánh đó.

Các giới hạn khác cần thấy rõ:

- Khai báo `responses` mô tả nhánh lỗi nhưng không tạo nhánh lỗi. Handler mới tạo response thực tế.
- `response_model=Order` hỗ trợ kiểm soát đầu ra thành công. `JSONResponse` trả trực tiếp trong handler không tự được kiểm tra theo schema lỗi đã khai báo.
- `strict=True` tránh việc model âm thầm nhận chuỗi `"2"` hoặc bool làm số lượng. Validator trước đó chỉ chuẩn hóa số thực có giá trị nguyên như `2.0` thành integer để khớp cách JSON Schema xét giá trị số; số có phần lẻ như `2.5` vẫn bị từ chối. Kiểm thử cả hai dạng biểu diễn số khi đối chiếu hợp đồng.
- Ví dụ không kiểm tra SKU có thật hay không. Đừng mô tả nó là API kiểm tra tồn kho.
- Dictionary không có ràng buộc duy nhất ở cấp cơ sở dữ liệu, không an toàn cho nhiều worker và mất dữ liệu khi tiến trình dừng. Bản thật cần unique constraint phù hợp, giao dịch và ánh xạ lỗi xung đột đã biết.
- Không bắt mọi lỗi cơ sở dữ liệu thành `409`. Lỗi mất kết nối hoặc lỗi lập trình không phải bằng chứng trùng mã.
- Mã `json_invalid` thuộc giao diện lỗi của bộ thư viện đang dùng. Khi nâng phiên bản phụ thuộc, kiểm thử lại phép ánh xạ này.
- Bản sinh OpenAPI có thể khác bản YAML ở tên schema, ví dụ hoặc các trường mô tả. Cần đối chiếu trước khi phát hành, không giả định chúng giống nhau chỉ vì cùng một endpoint.

### Kiểm thử các hành vi mà tài liệu hứa

Ví dụ sau giả sử mã ứng dụng nằm trong `app.py`, dùng `pytest` và `fastapi.testclient.TestClient`. Đây là mẫu kiểm thử để người học thực hành, không phải khẳng định đã chạy trong môi trường của họ.

```python
import pytest
from fastapi.testclient import TestClient

from app import app, orders_by_ref


@pytest.fixture(autouse=True)
def clean_demo_store():
    orders_by_ref.clear()
    yield
    orders_by_ref.clear()


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def payload():
    return {
        "external_ref": "PO-TEST-01",
        "sku": "BOOK-PY-01",
        "quantity": 2,
    }


def test_created_order(client):
    response = client.post("/orders", json=payload())
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "accepted"
    assert body["quantity"] == 2
    assert response.headers["Location"] == f"/orders/{body['id']}"


def test_duplicate_reference(client):
    assert client.post("/orders", json=payload()).status_code == 201
    response = client.post("/orders", json=payload())
    assert response.status_code == 409
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["status"] == response.status_code
    assert response.json()["code"] == "ORDER_REFERENCE_CONFLICT"


@pytest.mark.parametrize("quantity", [1, 100, 2.0])
def test_valid_quantity(client, quantity):
    data = payload()
    data["quantity"] = quantity
    response = client.post("/orders", json=data)
    assert response.status_code == 201
    assert response.json()["quantity"] == int(quantity)


@pytest.mark.parametrize("quantity", [0, 101, 2.5, "2", True, None])
def test_invalid_quantity(client, quantity):
    data = payload()
    data["quantity"] = quantity
    response = client.post("/orders", json=data)
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert response.json()["errors"][0]["location"] == ["body", "quantity"]


def test_broken_json(client):
    response = client.post(
        "/orders",
        content=b'{"external_ref":',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_JSON"
```

Các kiểm thử này chứng minh một số hành vi, chưa phải bộ kiểm tra hợp đồng hoàn chỉnh. Cần thêm kiểm tra thiếu trường, trường thừa, độ dài biên, cấu trúc đầy đủ của response, kiểu thời gian, media type, quyền truy cập khi có xác thực và các đường lỗi có ý nghĩa.

Để kiểm thử handler `500`, dùng một lỗi được tạo có kiểm soát trong môi trường kiểm thử. Lưu ý `TestClient` mặc định có thể ném lại exception của máy chủ; khi cần quan sát phản hồi `500`, cấu hình `raise_server_exceptions=False`. Không thay việc này bằng cách vô hiệu hóa báo lỗi của ứng dụng trong sản xuất.

### Chạy và nghiệm thu kịch bản trên máy thực hành

Trong môi trường ảo riêng có Python 3.10+, FastAPI hỗ trợ Pydantic v2, Uvicorn, pytest và HTTPX, lưu hai khối Python trên lần lượt thành `app.py` và `test_app.py`. Ghi lại phiên bản phụ thuộc đã kiểm chứng trong dự án; đoạn hướng dẫn này không khẳng định một tổ hợp phiên bản bất kỳ đã được chạy thử.

```bash
uvicorn app:app --host 127.0.0.1 --port 8000
```

Ở terminal khác, gửi yêu cầu vào đúng tiến trình vừa khởi động:

```bash
curl -i http://127.0.0.1:8000/orders \
  -H 'Content-Type: application/json' \
  --data '{"external_ref":"PO-TEST-01","sku":"BOOK-PY-01","quantity":2}'
```

Đầu ra đạt yêu cầu là `201`, `Content-Type: application/json`, một `id` UUID mới và `Location` có cùng `id`; `external_ref`, `sku`, `quantity` giữ đúng dữ liệu gửi vào, `status` là `accepted`, `created_at` là thời điểm UTC do máy chủ sinh. Không đối chiếu UUID và thời điểm với giá trị cố định trong ví dụ tài liệu.

**Nhánh ngoại lệ:** Gửi lại nguyên lệnh curl trong cùng tiến trình phải nhận `409`, media type `application/problem+json`, `code: ORDER_REFERENCE_CONFLICT`, `status: 409` và các trường Problem đã mô tả. Đổi sang mã tham chiếu mới nhưng gửi `quantity: 0` phải nhận `422` với `errors` chỉ tới `["body", "quantity"]`; JSON bị cắt giữa chừng phải nhận `400`. Các phép thử này phân biệt xung đột nghiệp vụ, sai dữ liệu và sai cú pháp.

Chạy bộ kiểm thử mẫu bằng `pytest -q test_app.py` trong môi trường thực hành. Sau đó mở `http://127.0.0.1:8000/openapi.json` để đối chiếu schema và response với YAML mục 4, đặc biệt các trường hợp lỗi; đừng coi việc `/docs` hiển thị được là bằng chứng hoàn tất kiểm thử hợp đồng. Khi dừng tiến trình, dữ liệu trong dictionary biến mất nên phép thử trùng mã phải làm trước khi khởi động lại.

## 7. Ví dụ dữ liệu và quy trình phát hành không bị lệch nhau

### Chọn ví dụ giúp người gọi hiểu đúng

Một tập ví dụ hữu ích nên có:

- Một yêu cầu tối thiểu hợp lệ.
- Một trường hợp ở biên, chẳng hạn `quantity: 1` hoặc `quantity: 100`.
- Một lỗi đầu vào với vị trí trường cụ thể.
- Một lỗi nghiệp vụ, ở đây là trùng `external_ref`.
- Nếu có phân trang, xác thực hoặc tác vụ bất đồng bộ, thêm ví dụ riêng cho những hành vi đó khi chúng thực sự được triển khai.

Dùng dữ liệu giả nhưng nhất quán. Mã tham chiếu trong response phải khớp request; URI trong `Location` phải khớp `id`; thời điểm không được là một giá trị sai định dạng. Đừng dùng token thật hoặc bản ghi thật của khách hàng để làm ví dụ cho dễ nhìn.

Một lỗi phổ biến là sửa schema thành `quantity <= 100` nhưng giữ ví dụ `quantity: 200`. Công cụ dựng tài liệu vẫn có thể hiển thị bình thường. Vì vậy cần kiểm tra ví dụ theo schema, không chỉ nhìn trang hiển thị.

### Các lớp kiểm tra nên tách rõ

| Lớp kiểm tra | Câu hỏi được trả lời |
|---|---|
| Đọc YAML/JSON | Tệp có phân tích được không? |
| Kiểm tra OpenAPI | Cấu trúc tài liệu, tham chiếu, operationId có hợp lệ không? |
| Kiểm tra ví dụ theo schema | Dữ liệu minh họa có đúng loại và ràng buộc không? |
| Kiểm thử ứng dụng | Máy chủ thực sự trả đúng mã, header, body không? |
| Kiểm thử hợp đồng | Request/response thực tế có phù hợp tài liệu phát hành không? |
| So sánh phiên bản | Client cũ có bị ảnh hưởng bởi thay đổi không? |

Chọn bộ kiểm tra có hỗ trợ đúng OpenAPI 3.1 và cách xử lý JSON Schema mà dự án dùng. Một công cụ chỉ hiểu OpenAPI 3.0 không phải căn cứ đáng tin để kết luận tài liệu 3.1 sai. Khi kiểm thử hợp đồng tự sinh yêu cầu ghi dữ liệu, chạy trên môi trường cô lập, không trỏ nhầm tới hệ thống sản xuất.

Một quy trình phát hành thực tế:

1. Sửa model hoặc tài liệu có thẩm quyền cùng thay đổi nghiệp vụ.
2. Cập nhật ví dụ và quy tắc lỗi liên quan.
3. Xuất bản OpenAPI ứng viên; kiểm tra cú pháp và mọi `$ref`.
4. Kiểm tra ví dụ và chạy kiểm thử với ứng dụng.
5. So sánh hợp đồng với bản đang cung cấp cho người dùng API.
6. Duyệt tác động đến client, rồi phát hành mã ứng dụng và tài liệu tương ứng.
7. Lưu bản hợp đồng theo phiên bản để truy vết sự cố tích hợp.

Không cần đợi trang tài liệu được hoàn thiện về giao diện mới kiểm tra nội dung hợp đồng.

### Nhận diện thay đổi có thể phá vỡ client

Những thay đổi sau cần được xem xét kỹ:

- Thêm một trường bắt buộc vào request.
- Giảm `maximum` từ 100 xuống 20.
- Đổi `quantity` từ số sang chuỗi.
- Xóa hoặc đổi tên một trường response.
- Đổi `409` thành `422` cho cùng lỗi trùng mã.
- Đổi mã `ORDER_REFERENCE_CONFLICT` dù câu thông báo vẫn giữ nguyên.
- Đổi `operationId`, vì công cụ sinh client có thể đổi tên phương thức.
- Bổ sung giá trị enum đầu ra, vì client có thể đang phân nhánh đầy đủ theo tập giá trị cũ.

Ngay cả thêm một trường response cũng có thể ảnh hưởng client kiểm tra dữ liệu theo kiểu đóng. Trong ví dụ, `Order` đặt `additionalProperties: false`, vì vậy thêm trường đầu ra không nên mặc nhiên được coi là tương thích với mọi client. Chính sách mở rộng phải được chốt từ đầu và kiểm thử với hệ sinh thái sử dụng API.

Nếu API có tác vụ nền, cũng cần diễn đạt đúng lời hứa: `202 Accepted` thường có nghĩa công việc đã được tiếp nhận, không phải hoàn thành. Không giữ nguyên ví dụ `201` của bài rồi dùng nó để mô tả một thao tác thực tế chỉ mới xếp hàng.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chỉ ghi `quantity: 2` trong example và cho rằng đã giới hạn số lượng. | Example không phải ràng buộc; server hoặc client có thể nhận giá trị ngoài ý định. | Đặt `type: integer`, `minimum: 1`, `maximum: 100` trong schema và kiểm thử giá trị 0, 1, 100, 101. |
| Đặt `type: [string, "null"]` rồi cho rằng trường luôn có thể bỏ qua. | Khả năng nhận null và sự hiện diện của khóa là hai quyết định khác nhau; client có thể bị báo thiếu trường. | Xét riêng `required`; với `note` tùy chọn, bỏ nó khỏi `required` của request và khai báo mặc định `None` trong model minh họa. |
| Dùng `nullable: true` trong tài liệu cố định ở OpenAPI 3.1. | Trộn cách viết giữa các phiên bản khiến công cụ diễn giải không như mong muốn. | Dùng kiểu có nhánh `"null"` theo 3.1 và bộ kiểm tra hỗ trợ đúng phiên bản tài liệu. |
| Khai báo response `422` trong `responses` nhưng handler thực tế vẫn trả JSON lỗi mặc định khác schema. | Nhầm mô tả với thực thi; client nhận media type hoặc cấu trúc không đúng hợp đồng. | Ánh xạ `RequestValidationError` trong handler, trả Problem và kiểm thử status, `Content-Type`, `code`, `errors`. |
| Dùng `allOf` để thêm `errors` trong khi schema Problem cha cấm mọi thuộc tính ngoài danh sách. | `allOf` không ghi đè giới hạn của cha, nên lỗi hợp lệ theo ý định lại không thỏa schema. | Cho phép mở rộng Problem như ví dụ, hoặc thiết kế lại cách đóng schema sau khi tổ hợp; kiểm tra chính example `422`. |
| Trả `200` cho trùng mã, hoặc dùng câu trong `detail` làm điều kiện phân nhánh. | Công cụ giám sát coi yêu cầu là thành công; thay câu chữ có thể làm hỏng logic client. | Trả `409` cùng `ORDER_REFERENCE_CONFLICT`; client phân nhánh bằng `code` hoặc `type` ổn định. |
| Trả nguyên exception cơ sở dữ liệu hoặc chép body thật vào ví dụ. | Thông tin nội bộ và dữ liệu nhạy cảm có thể bị lộ qua tài liệu, log hoặc phản hồi. | Trả thông báo an toàn cùng mã tra cứu; chỉ ghi chi tiết cần thiết trong log có kiểm soát và dùng dữ liệu giả nhất quán. |

## Bài thực hành

### Bài 1. Phân loại dữ liệu theo schema

Đầu vào là schema `OrderCreate` ở mục 4 và bảy request sau. Với mỗi request, các trường không được nêu vẫn giữ giá trị cơ sở `{"external_ref":"EX-01","sku":"BOOK-PY-01","quantity":2}`; mỗi ca được xét độc lập khi kho rỗng:

| Ca | Thay đổi so với request cơ sở |
|---|---|
| A | Không thay đổi |
| B | Bỏ `quantity` |
| C | Gửi `quantity: null` |
| D | Gửi `quantity: "2"` |
| E | Gửi `quantity: 100` |
| F | Gửi `quantity: 101` |
| G | Thêm `status: "accepted"` |

Đầu ra cần có: bảng hợp lệ/không hợp lệ, từ khóa schema quyết định và kết quả HTTP dự kiến khi gọi ứng dụng minh họa. Không dựa vào nội dung example để suy ra giới hạn.

### Bài 2. Thiết kế các phản hồi lỗi độc lập

Đầu vào gồm ba ca: body bị cắt `{"external_ref":`; body hợp lệ có `quantity: 0` cùng hai trường chuỗi hợp lệ; và request hợp lệ dùng `external_ref: EX-DUP` đã tồn tại trong kho. Không cộng dồn trạng thái giữa các ca ngoài điều kiện đã nêu.

Đầu ra cần có: một bảng mã HTTP, media type, `type`, `code` cho ba ca và một JSON Problem hoàn chỉnh cho lỗi số lượng. Dùng UUID minh họa hợp lệ cho `trace_id` và `instance`; nêu vị trí trường trong `errors`, không đưa body gốc hoặc exception nội bộ vào phản hồi.

### Bài 3. Bổ sung ghi chú cho đơn hàng

Giả sử nhóm muốn thêm `note` cho người gọi, tối đa 200 ký tự, có thể bỏ qua hoặc gửi `null`. Nếu không gửi, máy chủ lưu và trả `null`.

Hãy tự thực hiện các việc sau trên bản thực hành của mình:

1. Thêm `note` vào schema đầu vào, nhưng không làm trường này bắt buộc.
2. Mô tả rõ sự khác nhau giữa bỏ qua, `null` và chuỗi rỗng.
3. Cập nhật schema đầu ra theo hành vi máy chủ đã chọn.
4. Viết ví dụ hợp lệ có `note`, một ví dụ bỏ qua và một ca kiểm thử dài 201 ký tự.
5. Giữ nguyên quy ước lỗi `422` và vị trí trường khi độ dài không hợp lệ.
6. Đánh giá tác động đến client đang sử dụng schema `Order` đóng.

Đầu ra cần có: phần schema request/response đã sửa, model tương ứng, hai ví dụ hợp lệ và bảng kỳ vọng cho bỏ qua, null, chuỗi rỗng, 200 ký tự, 201 ký tự. Đây là thay đổi của bản thực hành, không phải mô tả rằng ứng dụng mẫu hiện tại đã có `note`.

### Bài 4. Duyệt một bản thay đổi hợp đồng

Đầu vào là bản hợp đồng ở mục 4 và đề xuất mới: giảm `quantity.maximum` từ 100 xuống 20; đổi lỗi trùng mã từ `409` thành `422`; thêm trường `warehouse` vào response `Order` nhưng client cũ vẫn kiểm tra schema đóng; chỉ thay lời giải thích của `summary`, không thay hành vi còn lại.

Đầu ra cần có: ma trận bốn thay đổi với cột tác động đến client, kiểm thử minh chứng và quyết định giữ/hoãn/mở phiên bản tương thích riêng. Chốt thứ tự kiểm tra và phát hành để không xuất bản tài liệu hứa một hành vi mà server chưa có. Không dùng một kết quả “YAML phân tích được” để chấp thuận tất cả thay đổi.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

| Ca | Kết quả | Căn cứ và HTTP dự kiến |
|---|---|---|
| A | Hợp lệ | Đủ ba trường, đúng kiểu và giới hạn; trả `201` khi kho rỗng. |
| B | Không hợp lệ | `required` bắt buộc có `quantity`; trả `422`. |
| C | Không hợp lệ | `type: integer` không chấp nhận null; trả `422`. |
| D | Không hợp lệ | Chuỗi không phải integer; model dùng `strict=True` nên trả `422`. |
| E | Hợp lệ | Bằng `maximum: 100` vẫn đạt; trả `201` trong ca độc lập. |
| F | Không hợp lệ | Vượt `maximum: 100`; trả `422`. |
| G | Không hợp lệ | `additionalProperties: false` và model `extra="forbid"` không nhận `status` đầu vào; trả `422`. |

Các ca thành công không xung đột với nhau vì đề bài xét kho rỗng riêng từng ca. Nếu chạy liên tiếp cùng `EX-01` trên một tiến trình mà không xóa dữ liệu, cần tách lỗi trùng mã khỏi kết quả kiểm tra schema.

### Bài 2

| Ca | HTTP | Media type | `type` | `code` |
|---|---|---|---|---|
| JSON bị cắt | `400` | `application/problem+json` | `https://api.example.com/problems/invalid-json` | `INVALID_JSON` |
| `quantity: 0` | `422` | `application/problem+json` | `https://api.example.com/problems/validation-error` | `VALIDATION_ERROR` |
| Trùng `EX-DUP` | `409` | `application/problem+json` | `https://api.example.com/problems/order-reference-conflict` | `ORDER_REFERENCE_CONFLICT` |

Một body đáp ứng hợp đồng cho lỗi số lượng:

```json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Kiểm tra lại dữ liệu được gửi lên.",
  "instance": "urn:uuid:897e8235-0e76-4d3c-b585-470ef4cab48b",
  "code": "VALIDATION_ERROR",
  "trace_id": "897e8235-0e76-4d3c-b585-470ef4cab48b",
  "errors": [
    {
      "location": ["body", "quantity"],
      "code": "INVALID_FIELD",
      "message": "Giá trị không hợp lệ hoặc thiếu trường bắt buộc."
    }
  ]
}
```

Ba ca không dùng chung mã vì lỗi cú pháp, vi phạm ràng buộc trường và xung đột trạng thái cần cách khắc phục khác nhau. HTTP thực tế phải là `422` khi gửi body trên; chỉ đặt `status: 422` bên trong JSON là chưa đủ.

### Bài 3

Phần đầu vào có thể diễn đạt như sau:

```yaml
note:
  type: [string, "null"]
  maxLength: 200
  description: >-
    Ghi chú tùy chọn. Bỏ qua hoặc gửi null đều được lưu thành null.
    Chuỗi rỗng được giữ nguyên là chuỗi rỗng.
```

Không thêm `note` vào `required` của request. Với response luôn có khóa `note`, thêm nó vào `required` của schema đầu ra và vẫn cho phép giá trị `null`.

Model Pydantic v2 tương ứng cho đầu vào có thể là:

```python
note: Annotated[str | None, Field(max_length=200)] = None
```

Giá trị mặc định `None` thể hiện trường có thể bỏ qua trong ví dụ này. Chỉ viết `note: str | None` không đồng nghĩa mọi model đều xem trường đó là không bắt buộc. Sau khi thay đổi, phải kiểm tra tài liệu thực sự sinh ra và cập nhật response cùng ví dụ, không chỉ thêm một dòng kiểu dữ liệu.

Với `Order` kế thừa `OrderCreate` trong ví dụ, cần bảo đảm `note` luôn xuất hiện ở response, không bị loại bởi cấu hình loại trường chưa được gửi. Nếu cần model đầu ra khai báo trường bắt buộc, có thể khai báo lại `note: Annotated[str | None, Field(max_length=200)]` trong `Order` và truyền rõ `note` khi tạo model; bản YAML đầu ra thêm `note` vào danh sách `required`. Điều này tách yêu cầu “client có thể bỏ qua” khỏi cam kết “server luôn trả khóa”.

Hai request hợp lệ có thể dùng mã riêng để không gây xung đột:

```json
[
  {"external_ref": "EX-NOTE-1", "sku": "BOOK-PY-01", "quantity": 2, "note": "Gói riêng"},
  {"external_ref": "EX-NOTE-2", "sku": "BOOK-PY-01", "quantity": 2}
]
```

Mảng trên chỉ nhóm **hai request độc lập** trong tài liệu, không phải body mảng được gửi vào endpoint. Request thứ nhất trả `note: "Gói riêng"`; request thứ hai trả `note: null`.

| Giá trị đầu vào | Kết quả mong đợi | Lý do |
|---|---|---|
| Bỏ qua | `201`, response có `note: null` | Model đầu vào dùng mặc định `None`. |
| `null` | `201`, response có `note: null` | Schema cho phép null. |
| `""` | `201`, giữ chuỗi rỗng | Không có `minLength` hay quy tắc đổi chuỗi rỗng thành null. |
| 200 ký tự `a` | `201`, giữ nguyên chuỗi | Đúng biên `maxLength: 200`. |
| 201 ký tự `a` | `422`, `VALIDATION_ERROR`, vị trí `["body", "note"]` | Vượt giới hạn; không cắt ngắn âm thầm. |

Client kiểm tra `Order` cũ với `additionalProperties: false` có thể từ chối response mới chứa `note`. Cần thử client cũ và thống nhất lộ trình tương thích hoặc phiên bản riêng, không kết luận thay đổi luôn an toàn chỉ vì request mới vẫn tùy chọn.

### Bài 4

| Thay đổi | Tác động và kiểm thử minh chứng | Quyết định gợi ý |
|---|---|---|
| Giảm tối đa xuống 20 | Client cũ gửi 21 từng hợp lệ nay bị từ chối; kiểm thử 20, 21, 100 trên cả hợp đồng cũ và mới. | Hoãn trong phiên bản hiện hành hoặc tách phiên bản/lộ trình được client chấp thuận. |
| Trùng mã từ `409` sang `422` | Logic xử lý xung đột cũ có thể không chạy; gửi hai request cùng mã và kiểm tra nhánh client. | Giữ `409` nếu chưa có kế hoạch chuyển đổi được duyệt. |
| Thêm `warehouse` ở response đóng | Validator theo schema cũ từ chối trường mới; chạy response mới qua schema/client cũ. | Hoãn hoặc cung cấp phiên bản tương thích riêng, không tự nới schema phía client. |
| Chỉ sửa `summary` | Không đổi dữ liệu hay hành vi; so sánh diff và chạy kiểm tra cấu trúc để xác nhận đúng phạm vi. | Có thể giữ nếu diff thực sự chỉ thay mô tả. |

Thứ tự phù hợp là chốt quyết định tương thích, cập nhật nguồn hợp đồng có thẩm quyền cùng triển khai và ví dụ, kiểm tra cấu trúc/tham chiếu, kiểm tra ví dụ, chạy kiểm thử ứng dụng và client cũ, rồi phát hành tài liệu tương ứng với mã đã sẵn sàng. Mỗi lớp kiểm tra chứng minh một phần riêng nên không thể bỏ hết chỉ vì YAML hợp lệ.

</details>

## Câu hỏi tự kiểm tra

1. `openapi: 3.1.0` và `info.version: 1.0.0` khác nhau thế nào? Giá trị nào tự thêm `/v1` vào đường dẫn?
2. Vì sao một example hợp lệ không đủ chứng minh schema đã mô tả đầy đủ dữ liệu được phép gửi?
3. Một trường vừa nằm trong `required` vừa có kiểu `[string, "null"]` có được bỏ qua không? Nó có nhận null không?
4. Vì sao khai báo `responses` hoặc `response_model` cho thành công không bảo đảm các handler lỗi trả đúng Problem Details?
5. Vì sao client nên phân nhánh bằng `code` hoặc `type`, không bằng `detail`? `trace_id` có vai trò gì khác?
6. Điều gì xảy ra nếu chỉ kiểm tra schema Problem chung, nhưng không kiểm tra cặp HTTP `409` và `ORDER_REFERENCE_CONFLICT`?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `openapi` chọn phiên bản đặc tả để đọc tài liệu, còn `info.version` là phiên bản hợp đồng do nhóm quản lý. Không giá trị nào tự thêm `/v1`; đường dẫn và `servers` phải mô tả rõ quyết định định tuyến.
2. Example chỉ là một giá trị minh họa, không định nghĩa toàn bộ miền hợp lệ. Cần schema cho kiểu, sự hiện diện và giới hạn, cộng mô tả/kiểm thử cho nghiệp vụ không biểu diễn đầy đủ bằng schema.
3. Không được bỏ qua vì `required` yêu cầu khóa tồn tại, nhưng được gửi null vì kiểu có nhánh `"null"`. Hai thuộc tính giải quyết hai câu hỏi độc lập.
4. `responses` mô tả chứ không thực thi; model đầu ra thành công không tự kiểm tra `JSONResponse` trả trực tiếp từ handler lỗi. Phải triển khai handler và kiểm thử status, media type, header, body của từng nhánh đã công bố.
5. `code` hoặc `type` được giữ ổn định cho logic máy; `detail` có thể đổi câu chữ hoặc ngôn ngữ. `trace_id` nhận diện một lần lỗi để đối chiếu log, không phải tên loại lỗi và không cấp quyền truy cập log.
6. Body vẫn có thể đạt schema chung dù dùng sai mã nghiệp vụ hoặc không khớp status HTTP. Cần kiểm thử quan hệ giữa HTTP, `status`, `type`, `code` hoặc dùng schema lỗi cụ thể có ràng buộc tương ứng.

</details>

## Checklist trước khi xuất bản

- [ ] Tài liệu khai báo đúng phiên bản OpenAPI mà bộ kiểm tra của dự án hỗ trợ, các mã response là khóa chuỗi và mọi `$ref` phân giải được.
- [ ] Mỗi operation có `operationId` duy nhất; path, method, parameter và body khớp route thực tế.
- [ ] Request tách trường client được ghi khỏi trường server sinh; `required`, null, giới hạn và trường thừa có kiểm thử tương ứng.
- [ ] Tất cả example hợp lệ đều đạt schema; có dữ liệu ở biên và các ví dụ phản hồi lỗi được đặt đúng response.
- [ ] Thành công trả đúng `201`, media type, cấu trúc `Order`, UTC và `Location` khớp `id`.
- [ ] JSON hỏng, dữ liệu sai và trùng tham chiếu lần lượt khớp quy ước `400`, `422`, `409` của dịch vụ này.
- [ ] Các nhánh lỗi đã hứa trả `application/problem+json`; HTTP status khớp `status`, `type` và `code` theo bảng quy ước đã duyệt.
- [ ] Response lỗi và dữ liệu ví dụ không chứa token, bản ghi thật hay chi tiết exception; mã tra cứu có thể đối chiếu với log được kiểm soát truy cập.
- [ ] Kiểm tra cấu trúc, ví dụ, ứng dụng và hợp đồng được phân biệt; kiểm thử ghi dữ liệu chỉ chạy trong môi trường cô lập được phép.
- [ ] Diff với hợp đồng đang phát hành đã được duyệt về client cũ, nhất là schema response đóng, enum, giới hạn và mã lỗi.
- [ ] Bản OpenAPI sinh từ mã đã được đối chiếu với bản có thẩm quyền; tài liệu, mã ứng dụng và phiên bản phụ thuộc kiểm chứng được lưu cùng bản phát hành.

## Kết luận

Một tài liệu API dùng được phải trả lời được ba câu hỏi: **gửi gì**, **nhận gì**, **xử lý sai sót thế nào**. OpenAPI giúp biểu diễn hợp đồng; ví dụ làm hợp đồng dễ hiểu; quy ước lỗi giúp client ứng xử nhất quán. Với ứng dụng Python, giá trị thực sự xuất hiện khi cả ba được đối chiếu với mã chạy và được kiểm tra cùng mỗi lần phát hành.

## Tài liệu tham khảo

- [OpenAPI Specification 3.1.0](https://spec.openapis.org/oas/v3.1.0.html): Tra cứu cấu trúc tài liệu, Schema Object, Media Type Object, example và các quy tắc tham chiếu dùng trong hợp đồng của bài.
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): Tra cứu ý nghĩa các trường Problem chuẩn, media type `application/problem+json`, trường mở rộng và lưu ý bảo vệ thông tin lỗi.
- [FastAPI: Handling Errors](https://fastapi.tiangolo.com/tutorial/handling-errors/): Tra cứu exception handler, xử lý `RequestValidationError` và cách thay đổi phản hồi lỗi mặc định trong ứng dụng Python.
