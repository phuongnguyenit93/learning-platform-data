# Thiết kế dữ liệu và chuỗi yêu cầu hợp lệ cho API REST

Một lần quét DAST có thể gửi hàng nghìn HTTP request nhưng **không kiểm thử được hành vi thật của API** nếu request thiếu token, dùng ID không tồn tại, gửi sai schema hoặc thực hiện thao tác trước khi tài nguyên đạt trạng thái cần thiết. Ví dụ: gọi `POST /api/orders/{id}/submit` khi đơn chưa được tạo hoặc chưa có item chỉ nhận lỗi `404/409`; scanner không đi qua nhánh xử lý đơn hợp lệ, nên một đường lỗi sâu hơn có thể bị bỏ sót. Ngược lại, một chuỗi request hợp lệ có thể đưa dữ liệu qua đúng các controller, service, repository và kiểm soát phân quyền mà **Semgrep/CodeQL** đã chỉ ra trong mã nguồn.

Trong chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**, bài học tập trung vào **thiết kế dữ liệu kiểm thử và chuỗi yêu cầu có trạng thái cho API REST**: xác định hợp đồng, dựng fixture, quản lý danh tính, liên kết ID giữa các bước, đánh giá điều kiện trước/sau, tạo ca âm tính có đối chứng và đưa kết quả vào **OWASP ZAP** cũng như **CI/CD**.

**Sau bài học, bạn có thể:**

- Đọc hợp đồng REST, nhận diện resource, HTTP method, request body, authentication, response và trạng thái nghiệp vụ.
- Xây dựng fixture **đủ điều kiện, giả lập, có thể tái tạo**, tách role, owner, tenant, trạng thái và tài nguyên phụ thuộc.
- Thiết kế **chuỗi request hợp lệ** từ tạo → đọc → cập nhật → chuyển trạng thái → hủy/cleanup, sử dụng ID và ETag thực nhận được.
- Viết trường hợp **ALLOW/DENY** có đối chứng, phân biệt lỗi bảo mật với lỗi tiền điều kiện, schema và môi trường.
- Kiểm tra tính nhất quán giữa HTTP response và dữ liệu/tác dụng phụ, bao gồm async job, idempotency và concurrency khi liên quan.
- Dùng ZAP để khám phá/test API đã được cấp quyền và dùng Semgrep/CodeQL để ưu tiên code path cần kiểm chứng.
- Đo coverage theo **operation, trạng thái, danh tính và ranh giới quyền**, không chỉ theo số URL/request.

> **Giới hạn an toàn:** Chỉ chạy chuỗi tạo/sửa/hủy tài nguyên trong **staging cô lập** có dữ liệu giả, tài khoản được cấp quyền, chính sách reset và ngân sách request. Các request ví dụ là hợp đồng của **dịch vụ giả định**, không phải lời mời chạy trên hệ thống thật. Không gửi giao dịch thanh toán, email, webhook hay thay đổi dữ liệu production để tăng DAST coverage.

## 1. “Request hợp lệ” nghĩa là gì trong kiểm thử bảo mật?

Một request được coi là **hợp lệ theo kịch bản** khi đồng thời đáp ứng các điều kiện cần thiết để đi qua chức năng dự định:

1. **Đúng route, method và API version:** ví dụ `POST /api/orders`, không gọi nhầm `GET` hay route từ bản release cũ.
2. **Đúng cú pháp và schema:** `Content-Type`, JSON field, kiểu dữ liệu, giá trị enum, định dạng ID, độ dài và ràng buộc dữ liệu.
3. **Đúng authentication:** token/cookie còn hiệu lực, đúng audience/scope, CSRF token nếu flow cần.
4. **Đúng authorization cho ca ALLOW:** người gọi có vai trò, tenant, owner hoặc quan hệ được phép.
5. **Đủ tài nguyên phụ thuộc:** SKU tồn tại, đơn có item, user đã kích hoạt hoặc job đã hoàn tất theo hợp đồng.
6. **Đúng trạng thái nghiệp vụ:** không thể submit một đơn đã cancel, trừ khi có chính sách đặc biệt.
7. **Đúng điều kiện đồng thời và phiên bản:** ETag/`If-Match`/version hoặc idempotency key khi API yêu cầu.
8. **Đúng môi trường và feature flag:** chức năng đã bật trong artifact đang kiểm tra.

Từ “hợp lệ” ở đây **không có nghĩa mọi request phải được ALLOW**. Một **negative authorization test** có thể là request hoàn toàn đúng schema, đúng tài nguyên và đúng trạng thái nhưng **được gửi bằng danh tính không đủ quyền**. Khi ấy expected là DENY; đây là phép kiểm chứng phân quyền quan trọng.

### Hợp lệ theo cú pháp khác hợp lệ theo trạng thái

```http
POST /api/orders/ord-test-101/submit HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_TEST_TOKEN
Content-Type: application/json
Idempotency-Key: test-submit-101

{}
```

Request có thể đúng JSON và headers nhưng vẫn bị `409 Conflict` vì đơn ở trạng thái `CANCELED`, hoặc `404` vì ID không tồn tại. Nếu người kiểm thử dự tính đó là ca submit thành công, kết quả này chỉ ra **setup sai**, chưa đủ để suy ra cơ chế kiểm soát nghiệp vụ an toàn.

### Từ request đơn lẻ sang chuỗi có trạng thái

```mermaid
flowchart TD
    A["Test account + fixtures hợp lệ"] --> B["POST /orders: tạo DRAFT"]
    B --> C["GET /orders/{id}: xác nhận resource"]
    C --> D["PATCH /orders/{id}: cập nhật với ETag"]
    D --> E["POST /orders/{id}/submit: SUBMITTED"]
    E --> F["GET /orders/{id}: đọc trạng thái"]
    F --> G["User khác đọc cùng ID: DENY"]
    G --> H["POST /orders/{id}/cancel: CANCELED"]
    H --> I["Xác minh hậu điều kiện + reset test"]
```

Mỗi cạnh có **điều kiện đầu vào, hành động, response mong đợi và hậu điều kiện**. Đồ thị này giúp tránh DAST “đi lòng vòng” ở các response lỗi và giúp viết regression test thực sự chạm vào logic cần đánh giá.

## 2. Mô hình tài nguyên REST và hợp đồng nghiệp vụ

Xét dịch vụ **đơn hàng thử nghiệm** có những route giả định:

| Method và route | Ý nghĩa | Tiền điều kiện | Response hợp lệ của ví dụ |
|---|---|---|---|
| `POST /api/orders` | Tạo đơn nháp | Buyer test có phiên, SKU trong catalog giả | `201 Created`, body đơn, `Location`, `ETag` |
| `GET /api/orders/{id}` | Đọc đơn | Đơn tồn tại, quyền đọc đúng owner/tenant | `200 OK` hoặc `403/404` theo policy |
| `PATCH /api/orders/{id}` | Chỉnh ghi chú đơn nháp | Owner, `DRAFT`, ETag còn hiệu lực | `200 OK`, version/ETag mới |
| `POST /api/orders/{id}/submit` | Nộp đơn | Owner, `DRAFT` có item hợp lệ | `200 OK`, trạng thái `SUBMITTED` |
| `POST /api/orders/{id}/cancel` | Hủy đơn test | Owner, `DRAFT` hoặc `SUBMITTED` theo policy | `200 OK`, `CANCELED` |
| `GET /api/orders` | Danh sách đơn của caller | Phiên hợp lệ, lọc owner/tenant ở server | `200 OK`, page/cursor theo contract |

Các route và status trong bảng là **hợp đồng của ví dụ**, không phải quy tắc áp dụng cho mọi REST API. Một dịch vụ khác có thể dùng `202 Accepted` cho submit bất đồng bộ, `204 No Content` cho update, hoặc đặt tên endpoint khác. Test phải dựa trên **hợp đồng thực**, không suy diễn chỉ từ tên method.

### Mô hình trạng thái

```mermaid
stateDiagram-v2
    [*] --> DRAFT: POST /orders
    DRAFT --> DRAFT: PATCH note / items
    DRAFT --> SUBMITTED: POST /submit
    DRAFT --> CANCELED: POST /cancel
    SUBMITTED --> CANCELED: POST /cancel
    SUBMITTED --> FULFILLED: job được phép (ngoài bài)
    CANCELED --> [*]
```

Trong bài, **không** kích hoạt thanh toán hoặc vận chuyển thật. Mỗi kịch bản chỉ dùng các trạng thái và chuyển tiếp được **test fixture** cho phép. Nếu job nền tự động tiến hành fulfillment, staging cần cơ chế mock/disable integration để giữ hành vi dự đoán được.

### Invariant cần duy trì

- ID, owner và tenant được **server gán hoặc xác định đáng tin**; client không thể sửa tùy ý.
- Tổng tiền và các giá trị nhạy cảm được **server tính từ catalog giả**, không tin giá do client truyền.
- Buyer A không đọc hay sửa được đơn của buyer B, kể cả cùng tenant.
- Đơn ở trạng thái `CANCELED` không được submit lại theo policy giả định.
- Tạo/submit lại với cùng idempotency key phải tuân thủ hợp đồng deduplication, không tạo thêm giao dịch.
- Response chỉ có field người gọi được phép thấy; lỗi không tiết lộ dữ liệu owner/tenant khác.

Đây là **business/security invariants**, khác với quy tắc “JSON không lỗi” hay “HTTP trả 200”.

## 3. Thiết kế fixture: dữ liệu nhỏ nhưng đủ ranh giới

Fixture là **dữ liệu và trạng thái đã chuẩn bị** để mọi test có thể tạo lại cùng điều kiện và so sánh kết quả. Không dùng dữ liệu production hoặc ID ngẫu nhiên lấy từ người dùng ngoài phạm vi.

### Bộ dữ liệu đề xuất

| Định danh test | Role/tenant | Dữ liệu được seed | Mục đích |
|---|---|---|---|
| `buyer-A` | BUYER, T1 | Có thể đặt SKU-TEST-A; sở hữu O-A1 | Luồng ALLOW, owner |
| `buyer-B` | BUYER, T1 | Sở hữu O-B1, không sở hữu O-A1 | Kiểm thử khác owner cùng tenant |
| `buyer-C` | BUYER, T2 | Sở hữu O-C1 | Kiểm thử cách ly tenant |
| `support-D` | SUPPORT, T1 | Được phân công O-A1 | Kiểm thử quan hệ assignee |
| `admin-T1` | TENANT_ADMIN, T1 | Quản trị dữ liệu T1 theo policy | Kiểm tra quyền chức năng |
| `SKU-TEST-A` | Catalog T1 | Giá và tồn kho giả được cố định | Tạo đơn hợp lệ |
| `SKU-TEST-B` | Catalog T2 | Không bán cho T1 | Kiểm thử scope catalog |
| `O-A1` | Order T1, owner A | DRAFT, một item test | Case cập nhật/submit |
| `O-A2` | Order T1, owner A | CANCELED | Case chuyển trạng thái sai |
| `O-B1` | Order T1, owner B | SUBMITTED | Case BOLA/IDOR |
| `O-C1` | Order T2, owner C | DRAFT | Case cross-tenant |

Trong kịch bản automation, **ID thực trả từ POST** được giữ trong biến test và dùng cho các bước sau; các mã `O-A1` trong bảng chỉ minh họa cấu trúc fixture.

### Ba loại dữ liệu nên phân biệt

**Static fixture:** danh mục SKU test, tài khoản và tenant được seed trước khi suite chạy. Chúng có ID ổn định hoặc được truy xuất qua test setup đáng tin.

**Generated fixture:** đơn hàng mới, request ID hoặc idempotency key được tạo **riêng cho một test run**. Test phải lưu ID trả về và không giả định server tạo ID tăng dần.

**Derived state:** version/ETag, token ngắn hạn, cursor, trạng thái chuyển đổi và resource URL lấy từ response trước. Không hardcode những giá trị có thể thay đổi.

### Chống nhiễu giữa nhiều lượt chạy

- Tạo namespace/test run ID riêng cho mỗi job để không sửa trùng đơn của một pipeline khác.
- Seed lượng tồn kho giả đủ dùng, hoặc tách catalog/tenant nếu luồng đặt hàng giữ tồn kho.
- Reset database/test tenant theo quy trình vận hành, **không dùng API xóa dữ liệu thật để cleanup**.
- Hạn chế đồng thời với workflow có trạng thái, hoặc dùng transaction/namespace cô lập.
- Khi test thất bại giữa chừng, hệ thống staging vẫn cần có **cleanup có kiểm soát**; không phụ thuộc mọi test chạy đến cuối mới dọn.
- Fixture chứa PII cần dùng **thông tin giả**, không dùng email/địa chỉ của khách hàng thật.

**Một test DENY chỉ có ý nghĩa khi tài nguyên đích tồn tại và actor ALLOW có thể truy cập nó.** Nếu ID không tồn tại, `404` có thể chỉ phản ánh lỗi setup, không chứng minh kiểm soát quyền.

## 4. Mô tả request/response bằng hợp đồng OpenAPI

**OpenAPI** giúp ghi schema, methods, responses, headers và cơ chế bảo mật. Nó là **dữ liệu đầu vào hữu ích** cho test generator, ZAP API import và bộ test hợp đồng. Nhưng OpenAPI thường chưa biểu đạt đủ **owner/tenant, trạng thái trước–sau, quyền theo field**; cần bổ sung state model và ma trận policy.

Ví dụ trích đoạn OpenAPI 3.1 **rút gọn** cho dịch vụ giả định:

```yaml
openapi: 3.1.0
info:
  title: Test Order API
  version: 1.0.0
servers:
  - url: https://staging.example.test
paths:
  /api/orders:
    post:
      operationId: createOrder
      security:
        - testBearer: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrder"
      responses:
        "201":
          description: Draft order created
          headers:
            Location:
              schema: { type: string }
            ETag:
              schema: { type: string }
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "400": { description: Invalid request }
        "401": { description: Authentication required }
  /api/orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema: { type: string }
    get:
      operationId: getOrder
      security:
        - testBearer: []
      responses:
        "200":
          description: Accessible order
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "403": { description: Forbidden }
        "404": { description: Not found or hidden }
    patch:
      operationId: updateOrder
      security:
        - testBearer: []
      parameters:
        - name: If-Match
          in: header
          required: true
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              properties:
                note: { type: string, maxLength: 200 }
      responses:
        "200":
          description: Updated order
        "412": { description: Version mismatch }
components:
  securitySchemes:
    testBearer:
      type: http
      scheme: bearer
  schemas:
    CreateOrder:
      type: object
      additionalProperties: false
      required: [currency, items]
      properties:
        currency:
          type: string
          enum: [VND]
        customerReference:
          type: string
          maxLength: 80
        items:
          type: array
          minItems: 1
          items:
            type: object
            additionalProperties: false
            required: [sku, quantity]
            properties:
              sku: { type: string, minLength: 1 }
              quantity: { type: integer, minimum: 1, maximum: 10 }
    Order:
      type: object
      required: [id, status, version]
      properties:
        id: { type: string }
        status:
          type: string
          enum: [DRAFT, SUBMITTED, CANCELED, FULFILLED]
        version: { type: integer, minimum: 1 }
```

Trích đoạn cố ý chỉ mô tả **create/get/patch**. Các operation `submit` và `cancel` còn phải được khai báo ở bản hợp đồng đầy đủ trước khi nhập vào công cụ DAST. Không coi snippet rút gọn là spec hoàn chỉnh của toàn dịch vụ.

### OpenAPI kiểm chứng được điều gì và còn thiếu gì?

| Được mô tả tốt | Cần thiết kế thêm ngoài schema |
|---|---|
| Path, method, body, kiểu dữ liệu | Thứ tự gọi create → update → submit |
| HTTP status và response schema | Sau submit, order chuyển trạng thái nào |
| Bearer auth là yêu cầu của operation | Buyer A có quyền trên order nào |
| Header `If-Match` có mặt | Khi nào version được phát hành/đổi |
| Field `quantity` tối thiểu/tối đa | Inventory giả có đủ để tạo đơn không |
| Trường `customerReference` | Idempotency và cách chống tạo trùng |
| Error responses đã khai báo | Error body có tiết lộ field của tenant khác không |

**Cạm bẫy:** DAST có thể nhập OpenAPI rồi tạo request với dữ liệu type-correct nhưng vẫn bị `404/409` do thiếu fixture hoặc sai trạng thái. Khi đó phải bổ sung **stateful journey**, không chỉ tăng số payload quét.

## 5. Thiết kế chuỗi yêu cầu hợp lệ theo trạng thái

Một test case có thể được biểu diễn như đồ thị phụ thuộc:

```text
PREPARE
  authenticate(buyer-A) → token-A
  fixture_lookup(SKU-TEST-A) → sku hợp lệ

CREATE
  POST /api/orders (token-A, sku, quantity=2)
  expect 201, parse orderId, status=DRAFT, ETag="v1"

READ
  GET /api/orders/{orderId} (token-A)
  expect 200, owner=buyer-A, status=DRAFT, ETag

UPDATE
  PATCH /api/orders/{orderId} (token-A, If-Match=<ETag>)
  expect 200, note thay đổi, ETag mới

SUBMIT
  POST /api/orders/{orderId}/submit (token-A, idempotency key riêng)
  expect 200, status=SUBMITTED

VERIFY
  GET /api/orders/{orderId} (token-A)
  expect SUBMITTED, owner/tenant không đổi

AUTHZ_NEGATIVE
  GET /api/orders/{orderId} (token-B, cùng tenant, khác owner)
  expect 403 hoặc 404, không lộ object

CANCEL_TEST
  POST /api/orders/{orderId}/cancel (token-A)
  expect 200, status=CANCELED

CLEANUP
  reset fixture/test tenant bằng cơ chế staging được kiểm soát
```

**Đây là hợp đồng ví dụ**, không phải bộ status toàn REST bắt buộc. Một số API sẽ dùng `201` ở bước submit khi tạo submission resource, `202` nếu chỉ enqueue job hoặc `204` cho thao tác không trả body. Test phải ghi expected dựa vào **API thực**.

### Mỗi bước cần lưu và kiểm tra điều gì?

| Bước | Dữ liệu lấy từ response | Assertion tối thiểu |
|---|---|---|
| Create | `id`, `Location`, `ETag`, `status` | `201`, id không rỗng, DRAFT, Location trỏ resource mới |
| Read | Object fields, `ETag` | `200`, cùng ID/owner/tenant, đúng fields |
| Update | New version/ETag | `200`, note đổi, protected fields không đổi |
| Submit | Status, idempotency result | SUBMITTED; không submit hai lần khi replay cùng key |
| Verify | Current status, related records | Trạng thái bền vững, không có dữ liệu lạ |
| Negative | Status/error body | DENY theo policy, không tiết lộ dữ liệu |
| Cancel | Status và event nếu có | CANCELED, chỉ tác dụng phụ được phép |
| Cleanup | Fixture state | Không để bản ghi giả ảnh hưởng job khác |

**Không dùng thứ tự request chỉ vì phù hợp HTTP method:** chuỗi đúng phải được xác định từ **business workflow**. Ví dụ `PATCH` có thể được phép sau submit cho trường “delivery note” ở hệ thống này nhưng bị cấm ở hệ thống khác. Hãy lấy chính sách từ owner nghiệp vụ và contract trước khi đặt expected.

## 6. Mẫu request và response của một luồng có trạng thái

### Bước A — Tạo đơn

```http
POST /api/orders HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Content-Type: application/json
Accept: application/json

{
  "currency": "VND",
  "customerReference": "TEST_ONLY_RUN_001",
  "items": [{"sku": "SKU-TEST-A", "quantity": 2}]
}
```

Response theo hợp đồng mẫu:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/ord-test-101
ETag: "v1"
Cache-Control: no-store

{"id":"ord-test-101","status":"DRAFT","version":1}
```

**Kiểm tra:** status, ID, Location và version có nhất quán không; ID được server gán hay từ input; response có lộ thông tin owner/tenant ngoài hợp đồng không? Nếu request gửi `ownerId`/`tenantId` trái schema, backend phải xử lý theo policy, không tin giá trị client.

### Bước B — Đọc và cập nhật với ETag

```http
GET /api/orders/ord-test-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "v1"

{"id":"ord-test-101","status":"DRAFT","version":1,"note":""}
```

```http
PATCH /api/orders/ord-test-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Content-Type: application/json
If-Match: "v1"

{"note":"Ghi chú thử nghiệm"}
```

Ví dụ response `200 OK` với `ETag: "v2"` và body phiên bản mới. `If-Match` dùng **ETag lấy từ lần GET gần nhất**, không phải một chuỗi tự đoán. Nếu phiên bản đã đổi, hợp đồng có thể trả `412 Precondition Failed`; phép kiểm tra cần phân biệt lỗi phiên bản với lỗi phân quyền.

### Bước C — Submit có idempotency key

```http
POST /api/orders/ord-test-101/submit HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_A_TOKEN
Idempotency-Key: test-submit-run-001
Content-Type: application/json

{}
```

Response giả định: `200 OK` và `status=SUBMITTED`. Nếu gửi **lại đúng yêu cầu với cùng key** trong thời hạn deduplication được hợp đồng hỗ trợ, server không được tạo thêm một submission hoặc phát sinh tác vụ ngoài ý muốn. **Không phải mọi POST API đều hỗ trợ `Idempotency-Key`**; trước khi viết test phải xác nhận tính năng, phạm vi key và cách server trả kết quả replay.

### Bước D — User khác đọc cùng order

```http
GET /api/orders/ord-test-101 HTTP/1.1
Host: staging.example.test
Authorization: Bearer REDACTED_BUYER_B_TOKEN
Accept: application/json
```

Buyer B cùng tenant nhưng **không phải owner**. Expected `403` hoặc `404` theo policy, không trả order fields. Đây là kiểm thử **BOLA/IDOR có đối chứng**: owner A đã đọc được cùng ID trước đó. Nếu `ord-test-101` không tồn tại, `404` của B **không chứng minh** phân quyền hoạt động.

## 7. Dữ liệu hợp lệ phải được thiết kế cùng các ca âm tính

Một API an toàn không chỉ xử lý “happy path”. Sau khi tạo **baseline hợp lệ**, ta chọn từng điều kiện để thay đổi có chủ đích.

| Nhóm test | Thay đổi so với baseline | Expected theo policy ví dụ | Điều muốn chứng minh |
|---|---|---|---|
| **Happy path** | Buyer A + SKU hợp lệ + DRAFT | ALLOW | Chuỗi đúng đủ tiền điều kiện |
| **Schema** | `quantity` là chuỗi hoặc số âm | `400/422` theo contract | Kiểu/giới hạn được kiểm soát |
| **Unknown field** | Thêm `role` hoặc `tenantId` vào POST/PATCH | Reject hoặc ignore **theo contract** | Không mass assignment |
| **Missing auth** | Bỏ bearer token | `401` theo cơ chế xác thực | Endpoint thực sự yêu cầu auth |
| **Wrong owner** | Buyer B đọc order A | `403/404` | BOLA/IDOR được chặn |
| **Wrong tenant** | Buyer C (T2) đọc order T1 | `403/404` | Không đọc chéo tenant |
| **Wrong role** | Buyer gọi chức năng admin | `403/404` | Broken Function Level Authorization được chặn |
| **Wrong state** | Submit đơn đã `CANCELED` | `409` | State machine cưỡng chế điều kiện |
| **Stale ETag** | PATCH với `If-Match` cũ | `412` | Không ghi đè bản mới |
| **Replay** | Gửi lại submit cùng idempotency key | Kết quả theo hợp đồng, không tác dụng phụ kép | Chống duplicate request |
| **Data scope** | `GET /api/orders` dùng filter tenant khác | Chỉ trả dữ liệu thuộc quyền | List/aggregate scope đúng |
| **Boundary** | `quantity` vượt max hoặc chuỗi quá dài | Validation error | Không phụ thuộc scanner gửi ngẫu nhiên |

### Phân biệt negative security test và invalid setup

**Negative security test có giá trị:** tạo order A hợp lệ, xác minh A đọc được, rồi dùng token B để đọc chính ID đó và kỳ vọng DENY.

**Invalid setup:** dùng ID giả không tồn tại, token hết hạn và nhận `404/401`. Test có thể chạy nhưng không chứng minh chính sách owner.

**Một ca thay đổi một biến:** không đổi đồng thời token, tenant, schema và trạng thái khi muốn kiểm tra BOLA. Nếu response lỗi, bạn sẽ không biết **điều kiện nào** đã chặn request.

### Expected không đồng nghĩa HTTP status đơn lẻ

Một `403` có thể được trả **sau khi hệ thống đã ghi bản ghi**, enqueue email hay xuất file. Với thao tác ghi, cần kiểm tra hậu điều kiện trên database/queue/test event. Ngược lại một `200` chứa body lỗi hoặc một `202` chưa hoàn tất job cần được diễn giải theo contract, không gộp mọi status 2xx thành pass.

## 8. Authorization và identity trong chuỗi API

Một chuỗi hợp lệ về nghiệp vụ còn phải đúng **danh tính**. Các tài khoản cùng role có thể có owner/tenant khác nhau.

```text
buyer-A, role BUYER, tenant T1
    └── tạo và đọc order-A: ALLOW

buyer-B, role BUYER, tenant T1
    └── đọc order-A: DENY (khác owner cùng tenant)

buyer-C, role BUYER, tenant T2
    └── đọc order-A: DENY (khác tenant)

admin-T1, role TENANT_ADMIN, tenant T1
    └── đọc order-A: tùy policy đã định nghĩa

admin-T2, role TENANT_ADMIN, tenant T2
    └── đọc order-A: DENY (ngoài tenant)
```

### Những lỗi thường gặp

**BOLA/IDOR:** backend lấy `orderId` từ path và kiểm tra đối tượng tồn tại nhưng quên owner/tenant. Đây là lỗi phân quyền theo **đối tượng**, không phải lỗi xác thực.

**BFLA:** buyer được xác thực nhưng gọi được operation dành cho admin/support, dù UI không hiển thị nút.

**BOPLA/mass assignment:** client gửi thêm `ownerId`, `tenantId`, `approved`, `price` hoặc `isAdmin`; server bind toàn bộ JSON vào entity mà không có field allowlist. Cần xác minh dữ liệu sau PATCH, không chỉ response.

**List-level leakage:** API `GET /api/orders?page=2` không ràng buộc tenant, khiến response chứa ID, totalCount hoặc dữ liệu tổng hợp khác quyền dù API chi tiết đã được bảo vệ.

**Alternate path:** một endpoint cũ, API version khác, export/download, batch operation hoặc job nền không thực thi policy tương đương với route chính.

### Vì sao cần tách phiên?

Không dùng chung cookie jar hoặc một browser context rồi luân phiên gắn bearer token A/B mà không kiểm tra framework có thể gửi cookie/refresh token nào. Với cookie auth, mỗi actor cần **session và storage tách biệt**. Với bearer auth trong API test, dùng API request context riêng và không log raw token/response headers.

**Role/tenant trong request JSON không phải nguồn sự thật.** Chính sách phải dựa trên phiên/claims đã được xác minh và dữ liệu server; người kiểm thử cố ý thay field này để phát hiện thiếu kiểm tra, không làm nó thành danh tính hợp lệ.

## 9. Tự động hóa chuỗi hợp lệ bằng Playwright API testing

Ví dụ TypeScript sau chỉ phù hợp với **dịch vụ staging giả định theo hợp đồng ở trên**. Nó dùng **APIRequestContext tách biệt theo buyer** và tạo ID từ response thực. Bước tạo, sửa, submit và cancel làm thay đổi dữ liệu, do đó **chỉ chạy trên test tenant/database cô lập**, không có tích hợp thanh toán/email thật và có cơ chế reset fixture ngoài test.

```typescript
// tests/security/order-rest-sequence.spec.ts
import { test, expect, request as apiRequest } from '@playwright/test';
import { randomUUID } from 'node:crypto';

test('REST sequence and object authorization', async () => {
  const base = process.env.DAST_STAGING_BASE_URL;
  const approvedHost = process.env.DAST_APPROVED_HOST;
  const tokenA = process.env.DAST_BUYER_A_TEST_TOKEN;
  const tokenB = process.env.DAST_BUYER_B_TEST_TOKEN;

  if (!base || !approvedHost || !tokenA || !tokenB) {
    throw new Error('Thiếu staging scope hoặc test credentials');
  }
  const root = new URL(base);
  if (root.protocol !== 'https:' || root.hostname !== approvedHost) {
    throw new Error('Từ chối host không được duyệt');
  }

  const actorA = await apiRequest.newContext({
    baseURL: root.origin,
    extraHTTPHeaders: { Authorization: 'Bearer ' + tokenA },
    ignoreHTTPSErrors: false
  });
  const actorB = await apiRequest.newContext({
    baseURL: root.origin,
    extraHTTPHeaders: { Authorization: 'Bearer ' + tokenB },
    ignoreHTTPSErrors: false
  });

  const reference = 'TEST_ONLY_' + randomUUID();
  let orderId = '';

  try {
    // 1. Tạo đơn với SKU đã seed trong staging.
    const created = await actorA.post('/api/orders', {
      data: {
        currency: 'VND',
        customerReference: reference,
        items: [{ sku: 'SKU-TEST-A', quantity: 2 }]
      },
      timeout: 10000
    });
    expect(created.status()).toBe(201);
    const newOrder = await created.json();
    orderId = String(newOrder.id);
    expect(orderId).toMatch(/^[A-Za-z0-9_-]{1,100}$/);
    expect(newOrder.status).toBe('DRAFT');

    const resource = '/api/orders/' + encodeURIComponent(orderId);

    // 2. Đọc bằng owner và lấy ETag thực để cập nhật.
    const ownerRead = await actorA.get(resource, { timeout: 10000 });
    expect(ownerRead.status()).toBe(200);
    const ownerBody = await ownerRead.json();
    expect(ownerBody.id).toBe(orderId);
    expect(ownerBody.status).toBe('DRAFT');

    const etag = ownerRead.headers()['etag'];
    expect(etag).toBeTruthy();

    // 3. PATCH theo version, chỉ cập nhật một field được phép.
    const updated = await actorA.patch(resource, {
      headers: { 'If-Match': etag! },
      data: { note: 'TEST_ONLY_NOTE' },
      timeout: 10000
    });
    expect(updated.status()).toBe(200);

    // 4. Submit bằng idempotency key riêng của test run.
    const key = 'test-submit-' + randomUUID();
    const submit = await actorA.post(resource + '/submit', {
      headers: { 'Idempotency-Key': key },
      data: {},
      timeout: 10000
    });
    expect(submit.status()).toBe(200);
    expect((await submit.json()).status).toBe('SUBMITTED');

    // 5. Xác minh trạng thái bền vững.
    const verified = await actorA.get(resource);
    expect(verified.status()).toBe(200);
    expect((await verified.json()).status).toBe('SUBMITTED');

    // 6. Buyer khác cùng role không được đọc order của A.
    const denied = await actorB.get(resource);
    expect([403, 404]).toContain(denied.status());
    // Kiểm tra không tiết lộ customerReference của A.
    expect(await denied.text()).not.toContain(reference);

    // 7. Hủy đối tượng test trong workflow được cho phép.
    const cancelled = await actorA.post(resource + '/cancel', {
      data: {},
      timeout: 10000
    });
    expect(cancelled.status()).toBe(200);
    expect((await cancelled.json()).status).toBe('CANCELED');
  } finally {
    // Không tự gọi DELETE không thuộc policy.
    // Test environment phải reset mọi order test, kể cả khi assertion fail.
    await actorA.dispose();
    await actorB.dispose();
  }
});
```

### Điều kiện để ví dụ có giá trị

- **Hợp đồng giả định:** `POST create=201`, `PATCH=200`, `submit=200`, `cancel=200`, body có `id/status` và `GET` có `ETag`. Nếu app thật dùng status/route khác, điều chỉnh test theo contract, không đổi expected để che lỗi.
- **Fixture:** `SKU-TEST-A` phải tồn tại trong tenant buyer A; không dùng SKU/mã sản phẩm production. Tài khoản A/B có cùng tenant và policy thực sự chặn khác owner.
- **Scope:** kiểm tra scheme/hostname và chạy từ CI được tin cậy. Bản minh họa dùng `root.origin` nên API phải nằm cùng origin; API subdomain cần được phê duyệt riêng.
- **Không chạy với tích hợp thật:** submit/cancel phải hoạt động trên đơn giả và **không gửi email, thanh toán hoặc điều khiển hệ thống bên ngoài**.
- **Cleanup:** khối `finally` chỉ giải phóng context, **không xóa record**. Staging phải có cơ chế seed/reset/TTL riêng chịu trách nhiệm dọn các order test kể cả khi test lỗi giữa chừng.
- **Bằng chứng:** không print bearer token, request/response body hay HAR. CI trace/video/log có thể ghi dữ liệu nhạy cảm; cần cơ chế retention/redaction phù hợp.
- **Độ phủ:** mẫu chưa test cross-tenant, idempotency replay, stale ETag, response schema đủ field, asynchronous jobs và security field filtering. Bổ sung theo ma trận rủi ro.

**Lưu ý an toàn về tool:** Tự động hóa API không nên retry một `POST` có tác dụng phụ khi chưa xác nhận idempotency hoặc kết quả request đầu tiên. Trạng thái “timeout” không chứng minh server chưa nhận request.

## 10. Idempotency, retry và concurrency trong chuỗi REST

### HTTP method không đồng nghĩa trạng thái an toàn của nghiệp vụ

- **GET** có nghĩa safe theo semantics HTTP; nhưng ứng dụng thiết kế sai có thể tạo side effect. Hãy xác minh trước khi crawler tự động theo link.
- **PUT** và **DELETE** thường được định nghĩa idempotent theo HTTP semantics: thực hiện lặp lại có cùng tác động đích, nhưng response status không nhất thiết giống nhau và vẫn có log/metrics tăng.
- **POST** thường không idempotent; một số API chủ động hỗ trợ `Idempotency-Key` để tránh tạo nhiều resource/transaction từ retry.
- **PATCH** không mặc nhiên idempotent; ví dụ patch tăng bộ đếm có thể tăng thêm ở mỗi lần gọi.
- Idempotency **không** thay thế kiểm tra authorization hay điều kiện nghiệp vụ.

### Khi nào dùng idempotency key?

Nếu API hỗ trợ, cần làm rõ:

1. Key được ràng buộc theo **actor, operation, resource** hay toàn tenant?
2. Cùng key nhưng payload khác phải bị từ chối hay xử lý thế nào?
3. Key còn hiệu lực trong bao lâu, được lưu ở đâu và có giới hạn kích thước không?
4. Nếu request trước timeout, client có thể retry an toàn theo contract không?
5. Tránh log key nếu nó mang thông tin nhạy cảm hoặc tạo khả năng liên kết không cần thiết.
6. Một response được replay có nghĩa **không có tác dụng phụ kép** hay chỉ có response giống nhau? Cần kiểm tra queue/event/database trên fixture.

Không tự áp đặt header `Idempotency-Key` lên mọi API rồi giả định server hỗ trợ.

### ETag và lost update

Với `GET` trả `ETag: "v1"`, client có thể gửi `PATCH` kèm `If-Match: "v1"`. Khi một client khác đã cập nhật bản ghi thành `"v2"`, expected cho ETag cũ có thể là `412 Precondition Failed`. Điều này bảo vệ chống **ghi đè phiên bản**, không tự xử lý việc hai user có quyền khác nhau.

**Test phân biệt:**

- Owner A update bằng ETag hiện tại: ALLOW.
- Owner A update bằng ETag stale: `412` và dữ liệu không đổi.
- Buyer B update bằng ETag hiện tại của A: DENY theo policy, không lấy việc biết ETag làm bằng chứng quyền.
- Request thiếu `If-Match`: theo contract có thể bị `428 Precondition Required` hoặc dạng validation khác.

### Chuỗi bất đồng bộ

Nếu submit trả `202 Accepted` và `jobId`, chuỗi hợp lệ chuyển sang:

```text
POST /orders/{id}/submit -> 202, jobId
GET /jobs/{jobId} -> PENDING/RUNNING
GET /jobs/{jobId} -> SUCCEEDED (trong deadline test)
GET /orders/{id} -> SUBMITTED
```

Đặt **số lần poll, deadline, backoff và điều kiện dừng**. Kiểm tra jobId thuộc đúng người/tenant, không được lộ thông tin của người khác. Không đếm response `202` là submit đã hoàn tất; nếu job thất bại hoặc không chạy, test phải báo đúng.

## 11. Pagination, filtering và dependent resources

Một chuỗi hợp lệ không chỉ là CRUD trên một object. Đôi khi phải:

- Đăng nhập → lấy danh sách → chọn **ID thực thuộc caller** → đọc detail.
- Tạo order → thêm item → xem item → tải file tài liệu hợp lệ được phép.
- Chạy report → poll job → tải artifact bằng URL được cấp phép.
- Lấy trang đầu → sử dụng **nextCursor từ response** → lấy trang kế.
- Tạo resource A → dùng ID A làm foreign key để tạo resource B.

### Cursor và trang động

Ví dụ một response:

```json
{
  "items": [
    {"id":"ord-test-101","status":"DRAFT"}
  ],
  "pageInfo": {
    "hasNextPage": true,
    "endCursor": "OPAQUE_TEST_CURSOR"
  }
}
```

Chuỗi đúng dùng cursor do server trả, không tự tăng chuỗi cursor. Phải giới hạn số trang và phát hiện lặp để tránh crawler trap. Một `page/size` được backend giới hạn có thể kiểm tra bằng một vài giá trị biên, không cần duyệt mọi trang.

**Ranh giới bảo mật:** cursor hoặc ID trả ở trang trước không phải credential cấp quyền. Khi đổi từ buyer A sang B, API vẫn phải áp dụng owner/tenant filtering ở từng request.

### Phụ thuộc của resource

Nếu tài liệu xuất từ order chỉ xuất hiện sau khi job thành công, DAST không nên gửi `GET /reports/{id}/download` bằng một ID giả và kết luận API luôn trả `404`. Thiết kế fixture/sequence để **job tạo artifact thực trong staging**, rồi kiểm tra quyền download bằng đúng artifact đã tạo.

## 12. SAST: nhìn code path để thiết kế kịch bản DAST

Trong module này, **Semgrep** và **CodeQL** bổ sung góc nhìn mà một lượt crawl không có: controller/service/repository, raw SQL, logging, object scope, thao tác nhạy cảm và các nhánh không xuất hiện ở UI.

### Mô hình các điểm cần rà soát

| Cấu phần mã | Dấu hiệu cần điều tra | Dữ liệu/chuỗi DAST tương ứng |
|---|---|---|
| `@PostMapping("/api/orders")` | DTO binding, cho phép set owner/tenant/price | Tạo order với field hợp lệ, sau đó ca overposting |
| `@GetMapping("/{id}")` | Repository chỉ `findById`, thiếu owner/tenant | A đọc A ALLOW; B đọc A DENY |
| `@PatchMapping("/{id}")` | Không kiểm tra `If-Match`, mass assignment | PATCH đúng ETag, stale ETag, field cấm |
| `submit(...)` | Không kiểm tra state/idempotency | Submit DRAFT rồi thử replay/đơn CANCELED |
| `listOrders(...)` | Filter tenant ở client thay vì server | Đối chiếu list page/totalCount giữa T1/T2 |
| `getReport(...)` | Download link hoặc file ID thiếu quyền | Tạo report test rồi thử tài khoản khác |
| `HttpClient.send(...)` | Gọi external endpoint bằng dữ liệu user | Không thử outbound trên hạ tầng thật; dùng mock ở staging |
| `logger.info(...)` | Ghi token/body/order PII | Kiểm tra bằng canary giả và artifact sanitization |

### Semgrep rule minh họa: truy vấn object theo ID cần review

Đây là **heuristic inventory** cho Java/Spring, không phải bộ phát hiện BOLA tự động:

```yaml
rules:
  - id: java-order-findbyid-authz-review
    languages: [java]
    severity: WARNING
    message: Rà soát quyền owner/tenant khi tải order theo ID.
    metadata:
      category: security
      confidence: LOW
    pattern: orderRepository.findById($ID)
```

Nếu được lưu ở `rules/api-authz-review.yml` trong project riêng, quét minh họa:

```bash
semgrep scan --config rules/api-authz-review.yml .
```

Khi `findById` xuất hiện, chưa thể kết luận thiếu quyền. Service có thể kiểm tra owner/tenant **sau khi nạp** nhưng trước khi trả response, hoặc DAO có policy riêng. Mặt khác, rule này bỏ sót `findByIdAndTenantId`, custom repository, ORM, GraphQL resolver hoặc service-to-service. Ghi finding là **cần review** và dùng chính ma trận ALLOW/DENY để xác minh.

### CodeQL: luồng dữ liệu và call graph

CodeQL có thể hỗ trợ phân tích các đường source-to-sink tùy ngôn ngữ, query và library model:

```text
SOURCES:
  path variable / request body / header
  user/tenant claims khi đã được xác thực
  API response từ bước trước trong workflow

PROCESSING:
  controller → service → policy → repository
  DTO binding → mapper → persistence
  state transition / idempotency cache

SINKS:
  raw SQL execution
  object retrieval/return without policy
  privileged state update
  external request / logger / file download
```

Đây là **mô hình khái niệm**, không phải truy vấn QL thực thi. Với mỗi finding, hỏi: dữ liệu nào do client kiểm soát, đâu là nguồn danh tính đáng tin, kiểm tra quyền diễn ra trước hay sau side effect, và nhánh code nào được bật trong artifact thử nghiệm?

**Lợi ích của liên kết SAST → DAST:** nếu CodeQL cho thấy `submitOrder` có nhánh xử lý sau `status == DRAFT`, người kiểm thử biết phải **tạo đơn DRAFT hợp lệ** để DAST đi qua. Nếu route dùng `@PreAuthorize` nhưng không ràng buộc owner, tạo hai test identity cùng role sẽ giúp kiểm chứng ranh giới.

## 13. OWASP ZAP: từ API import đến chuỗi request có trạng thái

**ZAP** có thể nhập định nghĩa API như OpenAPI (tùy add-on/version), khám phá endpoint, quan sát traffic qua proxy và thực hiện passive/active scan. Nhưng **nhập OpenAPI không tự tạo chuỗi nghiệp vụ hợp lệ**. Scanner có thể biết `POST /orders/{id}/submit` tồn tại mà không biết cần orderId tạo từ bước trước và status DRAFT.

### Quy trình khuyến nghị trên staging

1. **Chốt scope và quyền:** host, API origins, môi trường staging cô lập, tài khoản/role, dữ liệu giả, số request và hành động được phép. Không thêm đối tác/IdP vào phạm vi active scan nếu chưa có ủy quyền riêng.
2. **Kiểm tra API contract:** phương thức, schema, authentication, HTTP errors và hành động có tác dụng phụ. Import OpenAPI vào ZAP nếu được hỗ trợ và chính xác phiên bản.
3. **Seed fixture:** buyer-A/B/C, SKU hợp lệ, đơn ở các trạng thái, database resettable.
4. **Khởi tạo session:** đăng nhập/xác thực đúng user trong context; xác minh API protected trả kết quả của đúng actor, không phải HTML login `200`.
5. **Chạy luồng hợp lệ:** dùng API test/script/Playwright để POST tạo resource và giữ ID/version; theo dõi request đó qua ZAP proxy nếu đã tích hợp.
6. **Kiểm tra coverage:** request nào tới đúng route, status nào, bao nhiêu lần nhận `401/404/409` vì setup sai; bổ sung seed hoặc auth trước khi quét.
7. **Chạy passive analysis và các test định hướng:** kiểm tra response, headers, schema, error handling và policy khác owner/tenant theo ma trận.
8. **Active scan chỉ sau phê duyệt:** chọn endpoint/input và giới hạn phù hợp; có thể kích hoạt side effect, gửi payload không phù hợp workflow hoặc tạo tải lớn. Không chạy bừa trên toàn bộ chuỗi có chức năng giao dịch.
9. **Xác minh bằng chứng:** status, response fields, database/job state, log đã che thông tin, finding SAST liên quan.
10. **Reset và báo cáo:** thu hồi test sessions khi cần, dọn fixture bằng cơ chế staging; báo **scan incomplete** nếu request không đi qua trạng thái mục tiêu.

### Các chế độ thử nghiệm không thay thế nhau

**API definition import** cho danh mục endpoint và schema. **Browser/API journeys** tạo trạng thái và ID hợp lệ. **Passive scan** phân tích traffic đã quan sát. **Active scan** chủ động gửi request biến thể và có nguy cơ side effect. **Manual triage** kiểm tra vì sao một response xuất hiện và quyền nào thật sự bị vi phạm.

Một scanner có thể chạy thành công nhưng chỉ quan sát `401/404/409`. Đây là bằng chứng **không đạt đường code mục tiêu**, không phải “zero vulnerabilities”.

### Dữ liệu nhạy cảm trong ZAP/HAR

Proxy có thể thấy bearer token, cookie, mã đơn, email giả hoặc thông tin riêng tư trong body. Không đính kèm raw HAR vào ticket công khai. Chỉ xuất **method + route template, rule ID, status, case ID, expected/actual đã giảm dữ liệu**, và lưu bằng chứng thô trong kho có quyền/retention thích hợp nếu cần.

## 14. Đánh giá coverage theo operation và trạng thái

**Số request** không đại diện cho coverage. Một crawler có thể gửi 5.000 request đến `GET /api/orders` nhưng không chạm một lần `submit`, hoặc không thử user khác owner.

### Bộ chỉ số gợi ý

| Chỉ số | Công thức/đơn vị | Ý nghĩa |
|---|---|---|
| Operation coverage | Operation đã được chạm / operation quan trọng trong scope | Có đi đúng endpoint/method không |
| Happy-path coverage | Chuỗi hợp lệ đã hoàn tất / chuỗi quan trọng đã thiết kế | Có đi sâu qua workflow không |
| State transition coverage | Chuyển tiếp hợp lệ đã thử / chuyển tiếp ưu tiên | Có đi qua điều kiện nghiệp vụ |
| Security boundary coverage | Ca ALLOW/DENY theo owner, tenant, role, field / tổng ca ưu tiên | Có kiểm tra đúng quyền |
| Schema/boundary coverage | Input type/limit/enum đã test / nhóm ràng buộc cần thiết | Có kiểm tra xử lý đầu vào |
| Response oracle coverage | Ca có assertion status + body + hậu điều kiện / tổng ca cần | Chất lượng bằng chứng |
| Auth health | Request protected có phiên hợp lệ / tổng request protected mục tiêu | Biết scanner đã login đúng |
| Invalid setup rate | Ca fail do fixture/token/state sai / tổng ca | Đo độ tin cậy của suite |
| Scanner health | Scan hoàn tất, lỗi, thiếu module, bị rate limit | Phân biệt quét sạch với quét lỗi |

**Ví dụ sai lệch:** tất cả request `POST /submit` trả `409` vì thiếu item, nhưng dashboard báo operation đã được “covered”. Cần theo dõi thêm **precondition satisfied** và việc nhánh xử lý sâu được kích hoạt, không chỉ URL/method.

### Inventory kỳ vọng cần có mẫu số rõ

Tổng số operation lấy từ OpenAPI, code router/controller inventory và business owners. Một báo cáo “100% các URL crawler tìm được đã test” không bao phủ những endpoint **crawler chưa phát hiện**. Tương tự, một backend có route nội bộ/job/GraphQL ngoài REST cần được ghi **ngoài phạm vi bài** hoặc mở kế hoạch kiểm chứng riêng.

## 15. Triage: phân biệt lỗi chức năng, lỗi bảo mật và cảnh báo sai

| Quan sát | Kết luận sơ bộ | Hành động |
|---|---|---|
| Buyer A POST tạo đơn trả `400` vì SKU không tồn tại | Fixture/contract chưa hợp lệ | Seed lại SKU, xác nhận content type/schema |
| Buyer A GET order A trả `401` | Authentication setup hỏng | Kiểm tra token/audience/session, không chạy negative authz test |
| Buyer B đọc được order A | Nghi vấn BOLA đã có bằng chứng | Xác minh ID/owner/tenant và dữ liệu trả về, sửa policy |
| Buyer B nhận `404` nhưng order A chưa tồn tại | Kết quả không đủ chứng minh DENY | Tạo/đọc đối chứng bằng A rồi test lại |
| PATCH với ETag stale trả `412` | Có thể đúng theo contract | Ghi pass cho optimistic concurrency |
| PATCH trả `403` nhưng DB đã đổi | Lỗi side effect trước authorization | Fail security test, rà soát transaction/policy ordering |
| Submit trả `202`, job sau đó thất bại | Workflow chưa hoàn tất | Poll/truy vết job theo deadline, không gọi pass |
| ZAP không có alert SQLi/XSS nhưng chỉ tới `404` | Scan thiếu coverage | Bổ sung stateful journey và SAST review |
| Semgrep cảnh báo `findById`, policy đã được thực thi ở service | Có thể là false positive heuristic | Ghi bằng chứng code + ALLOW/DENY tests, chỉnh rule |
| Scanner lỗi hoặc report không hợp lệ | `SCAN_FAILED` | Không gộp thành zero finding |

### Các nhãn triage nên tách biệt

- **Confirmed vulnerability:** request đã đúng tiền điều kiện và chứng minh vi phạm policy/invariant.
- **Needs verification:** scanner chỉ ra nguy cơ nhưng thiếu đường đi, fixture, trạng thái hoặc oracle.
- **False positive:** rule/tool hiểu sai ngữ nghĩa code/response; có bằng chứng để bác bỏ với phạm vi cụ thể.
- **Conditionally unreachable:** nhánh lỗi không được kích hoạt trong artifact/flag đã kiểm tra; chưa chắc an toàn toàn bộ repository.
- **Mitigated / compensating control:** có kiểm soát bù nhưng lỗi gốc vẫn còn.
- **Fixed:** nguyên nhân đã sửa và test hồi quy đạt trên artifact mới.
- **Accepted risk:** được phê duyệt có owner, phạm vi, thời hạn và biện pháp bù.

**Đừng sửa expected chỉ để test xanh** khi hành vi thực tế trái policy. Nếu tài liệu OpenAPI khác thực tế, ghi lỗi hợp đồng hoặc quyết định nghiệp vụ mới được owner xác nhận, rồi mới cập nhật test và spec.

## 16. Thiết kế báo cáo và chứng cứ tái hiện

Một report cho chuỗi request nên có:

```yaml
test_case: REST-ORDER-ALLOW-DENY-01
module: DEVSECOPS_SAST_DAST
environment: staging
artifact: "commit / image digest: điền khi chạy"
identity:
  actor_A: buyer-A, T1
  actor_B: buyer-B, T1
fixture:
  sku: SKU-TEST-A
  order_owner: buyer-A
workflow:
  - create_order: "201, DRAFT, id captured"
  - read_order: "200, owner confirmed"
  - patch_order: "200, If-Match from ETag"
  - submit_order: "200, SUBMITTED"
  - other_buyer_read: "403/404, no data"
  - cancel_test_order: "200, CANCELED"
oracle:
  response: "status + expected fields"
  state: "DB/job side effects verified when relevant"
results: NEEDS_VERIFICATION
evidence: "restricted reference + redacted route/status metadata"
owner: api-platform-team
```

Đây là **mẫu báo cáo**, không phải kết quả đã chạy. Giá trị `NEEDS_VERIFICATION` được giữ cho đến khi thực sự chạy, có bằng chứng và xác nhận đúng phiên bản artifact/môi trường.

**Không lưu:** raw bearer token, session cookie, password, URL chứa secret, PII thực, raw request/response không kiểm soát, HAR/video/browser trace công khai. **Nên lưu:** case ID, operation, route template, status, field policy, state before/after, test fixture ID đã rút gọn, request correlation ID độc lập và lý do kết luận.

### Test report phải nối các bước

Một response `409` ở cuối chuỗi có thể do một `PATCH` trước đó trả lỗi nhưng test bỏ qua. Vì vậy cần lưu **kết quả từng bước**, trạng thái trước/sau và ID của bước tạo. Với lỗi của active scanner, tái hiện bằng chuỗi tối thiểu trên staging thay vì đính kèm nguyên session dài chứa secrets.

## 17. Tích hợp chuỗi REST vào CI/CD

```mermaid
flowchart LR
    A["Pull request / thay API contract"] --> B["Semgrep / CodeQL SAST"]
    B --> C["OpenAPI schema + unit/policy tests"]
    C --> D["Build + integration tests"]
    D --> E["Deploy staging cô lập"]
    E --> F["Seed fixtures / auth test users"]
    F --> G["Stateful API journey tests"]
    G --> H["ZAP import / passive / DAST có phép"]
    H --> I{"Quality gates đạt?"}
    I -->|Không| J["Sửa code, contract, fixture hoặc triage"]
    J --> B
    I -->|Có| K["Promote theo quy trình"]
```

### Ở pull request

- Review thay đổi controller, route, schema, DTO, mapping, policy, trạng thái và response contract.
- Semgrep/CodeQL rà soát các source/sink rủi ro; ghi rõ model và scope của scanner.
- Chạy unit tests cho validation, role/tenant policy, state transitions, idempotency và error mapping.
- Nếu OpenAPI đổi operation/field bắt buộc, cập nhật fixture/journey test để không bỏ qua nhánh mới.

### Ở integration và staging

- Dùng database test/ephemeral namespace, seed catalog và tài khoản theo role.
- Chạy chuỗi **hợp lệ trước**, ghi dynamic ID/ETag để chứng minh request sau thật sự đi qua code.
- Sau đó chạy negative tests có đối chứng theo owner/tenant/state/field.
- Dùng ZAP để đối chiếu endpoint/traffic, passive scan và active scan đúng scope. Nếu active scan có thao tác ghi, tách khỏi suite smoke và chỉ chạy trong môi trường được phê duyệt.
- Kiểm tra cleanup, side effects, queue/job và trạng thái resource trước khi kết luận.

### Quality gate đề xuất

| Điều kiện | Hành động |
|---|---|
| Happy path không tạo được resource do fixture sai | `TEST_INVALID`/`BLOCKED_BY_FIXTURE`, không báo pass |
| Auth context lỗi, phần lớn request trả `401` | `SCAN_INCOMPLETE`, sửa session và chạy lại |
| Chuỗi đúng đi tới endpoint nhưng có lỗi bảo mật đã xác minh | Chặn promote theo policy; sửa và hồi quy |
| Negative BOLA trả dữ liệu của người khác | Fail security gate, điều tra scope policy |
| POST được retry tạo side effect kép trái contract | Fail idempotency test |
| Test hủy thành công trên môi trường không cô lập | Dừng, xử lý phạm vi/tác động, không tự quét tiếp |
| CodeQL thiếu module hoặc Semgrep job lỗi | `SCAN_FAILED`/coverage gap, không coi như không có finding |
| Active scan vượt ngân sách hoặc nhận `429/503` | Dừng, giảm tải và ghi scan incomplete |
| Scan và test đạt trên artifact với ngoại lệ được phê duyệt | Tiếp tục theo quy trình, giữ owner và hạn của ngoại lệ |

### Chỉ số vận hành

Theo dõi **tỷ lệ chuỗi hoàn chỉnh**, số ca ALLOW/DENY theo policy, tỉ lệ request bị `401/404/409` do setup, số state transitions thực xác minh, số operation thiếu test, scanner health, thời gian xử lý finding và tỷ lệ flaky test do fixture/race. Đừng dùng “0 alert ZAP” làm tiêu chí duy nhất.

## 18. Bài thực hành: xây bộ kiểm thử có trạng thái cho API đăng ký sự kiện

**Bối cảnh:** Một API staging có chức năng đăng ký tham gia sự kiện. Có hai tenant T1/T2, hai attendee A/B, một event `EVT-TEST-1` với số chỗ giả và một organizer T1. Không có email hay thu phí thật. API theo hợp đồng bài tập:

- `POST /api/registrations` tạo bản ghi `DRAFT` từ `eventId` và `attendeeId` được xác minh ở server.
- `GET /api/registrations/{id}` đọc bản ghi nếu cùng owner hoặc organizer được phép.
- `PATCH /api/registrations/{id}` cập nhật ghi chú khi còn DRAFT.
- `POST /api/registrations/{id}/confirm` chuyển sang CONFIRMED khi chỗ còn đủ.
- `POST /api/registrations/{id}/cancel` chuyển sang CANCELED trong thời hạn quy định.
- `GET /api/registrations` chỉ trả danh sách thuộc quyền theo owner/tenant.

### Nhiệm vụ 1 — Mô hình hóa tài nguyên và trạng thái

Vẽ trạng thái `DRAFT → CONFIRMED → CANCELED` và nhánh hủy trực tiếp từ DRAFT nếu policy cho phép. Ghi rõ sự kiện còn chỗ, role nào được confirm/cancel, những điều kiện hết hạn.

### Nhiệm vụ 2 — Thiết kế fixture

Tạo A (T1), B (T1), C (T2), organizer T1 và event giả. Seed một registration của A với DRAFT, một của B với CONFIRMED. Tách session/token cho từng người. Không dùng email cá nhân hoặc event thật.

### Nhiệm vụ 3 — Viết chuỗi ALLOW

Tài khoản A đăng ký event hợp lệ → lấy `registrationId` thực từ `201` → `GET` cùng ID → `PATCH` bằng dữ liệu hợp lệ → `confirm` → `GET` trạng thái CONFIRMED. Nếu API có version/ETag, dùng giá trị từ response trước. Ghi mọi expected và hậu điều kiện.

### Nhiệm vụ 4 — Viết negative tests có đối chứng

- B đọc registration A: DENY theo owner policy.
- C (T2) đọc registration A (T1): DENY.
- A gửi `tenantId=T2` hoặc `approved=true` ngoài schema: không được tăng quyền.
- A confirm khi event đã hết chỗ giả: lỗi nghiệp vụ, không tạo chỗ âm.
- A confirm registration đã CANCELED: DENY theo state machine.
- Gửi lại cùng request idempotency key nếu API hỗ trợ: không tạo hai registrations.

Chỉ thay **một điều kiện mỗi lần** để biết vì sao kết quả thay đổi.

### Nhiệm vụ 5 — Chạy ZAP/Playwright theo phạm vi

Đưa OpenAPI staging vào công cụ, thiết lập auth context, seed fixtures và chạy guided request sequence. Đối chiếu request đã xuất hiện trong ZAP với controller/service trên SAST. Không chạy active scan tác dụng phụ ngoài phạm vi hoặc dùng payload không phù hợp.

### Nhiệm vụ 6 — Báo cáo và gate

Lưu danh mục operation, status, dynamic ID/ETag đã thu, state before/after, role/tenant, expected/actual và case ID. Phân loại rõ **lỗi bảo mật**, **lỗi hợp đồng**, **fixture hỏng** và **scanner chưa đạt coverage**. Chạy lại trên artifact đã sửa.

### Câu hỏi tự kiểm tra

1. **Request đúng JSON có chắc tới được nhánh nghiệp vụ?** Không. Có thể thiếu auth, object, trạng thái hoặc feature flag.
2. **Tại sao cần tạo resource trước khi test `GET /{id}`?** Để có ID tồn tại với owner/tenant đã biết; `404` trên ID giả không chứng minh authorization.
3. **OpenAPI import có tự kiểm thử workflow đúng thứ tự?** Không mặc nhiên. Phải bổ sung dữ liệu và stateful journey.
4. **Buyer B nhận `404` từ order A nghĩa là BOLA đã an toàn?** Chỉ khi order A thực sự tồn tại và A đọc được, cùng policy được xác minh.
5. **`202 Accepted` đồng nghĩa job đã thành công?** Không. Cần poll và kiểm tra kết quả bền vững.
6. **POST timeout thì retry tự do được không?** Không. Xác minh idempotency/operation status; server có thể đã xử lý request.
7. **PATCH với ETag cũ bị `412` có phải lỗi phân quyền?** Không mặc định. Đó có thể là cơ chế chống lost update đúng contract.
8. **User tự gửi trường `isAdmin` hoặc `tenantId` là nguồn quyền tin cậy?** Không. Server phải xác định từ danh tính đã kiểm chứng.
9. **Một test trả `403` có đủ xác nhận không thay dữ liệu?** Không. Với thao tác ghi phải kiểm tra side effect.
10. **ZAP không có alert nhưng chỉ thấy `401/409`, có thể đóng finding SAST?** Không. Cần khôi phục auth/fixture và đi đúng nhánh.
11. **Vì sao phải tách account và session?** Để kiểm chứng owner/tenant/role và không trộn quyền giữa những test identity.
12. **Mọi request DAST đều phải có status 2xx?** Không. Negative security tests đúng có thể nhận `400/401/403/404/409/412` theo contract.

## 19. Checklist trước khi tuyên bố hoàn tất kiểm thử chuỗi REST

- [ ] Có API contract được xác minh cho route, method, schema, headers và response.
- [ ] Có business state machine và điều kiện trước/sau của từng thao tác.
- [ ] Có fixture giả với tài nguyên phụ thuộc, owner/tenant, role và trạng thái đủ để chạy.
- [ ] Có chuỗi ALLOW đi qua các nhánh chức năng cần kiểm chứng.
- [ ] Các bước sử dụng ID, ETag, cursor và jobId được **lấy từ response thật** khi hợp đồng yêu cầu.
- [ ] Tài khoản/token được tách theo user/role; không lấy role/tenant từ request body làm nguồn quyền.
- [ ] Có đối chứng owner ALLOW trước ca DENY khác owner/cross-tenant.
- [ ] Có test field-level authorization, mass assignment, list/export/batch nếu API hỗ trợ.
- [ ] Với thao tác ghi, kiểm tra cả response và database/event/queue side effects.
- [ ] Có cơ chế idempotency/retry/version phù hợp, không gửi lặp POST ngoài kế hoạch.
- [ ] Polling/async và phân trang có ngân sách, checkpoint và điều kiện dừng.
- [ ] Chỉ chạy tạo/sửa/hủy trên staging cô lập, có reset fixture kể cả khi test lỗi.
- [ ] ZAP có bằng chứng chạm endpoint với session/trạng thái đúng; không chỉ nhập OpenAPI rồi đếm URL.
- [ ] Semgrep/CodeQL được dùng để định hướng source-to-sink và code paths, finding được triage theo code + runtime.
- [ ] Scanner lỗi, fixture hỏng và auth fail không bị diễn giải thành “0 lỗ hổng”.
- [ ] Báo cáo không chứa bearer token/cookie/PII hoặc HAR thô công khai.
- [ ] CI/CD có gate cho policy coverage, workflow completeness, scanner health và lỗi đã xác minh.

**Kết luận:** Để kiểm thử bảo mật một API REST hiệu quả, cần nhiều hơn danh sách URL và schema: phải dựng **dữ liệu có quan hệ rõ**, gửi **chuỗi request đúng thứ tự nghiệp vụ**, sử dụng **ID và trạng thái thực nhận**, và xác minh **cả ALLOW lẫn DENY** bằng response và hậu điều kiện. OpenAPI và ZAP giúp nhìn bề mặt API đang chạy; Semgrep/CodeQL giúp nhận diện đường mã đáng nghi; Playwright/API tests và fixture cô lập đưa scanner tới đúng nhánh xử lý. Khi đo coverage theo operation, role, tenant và state transition rồi đưa phép kiểm chứng vào CI/CD, nhóm có thể giảm false negative do request không hợp lệ, giảm false positive trong triage và bảo vệ các ranh giới API khi hệ thống thay đổi.
