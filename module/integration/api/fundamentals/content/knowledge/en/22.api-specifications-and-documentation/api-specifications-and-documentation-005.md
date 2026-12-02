# Mô tả quy tắc nghiệp vụ vượt ngoài khả năng biểu đạt của schema

Một đặc tả OpenAPI có thể cho biết `quantity` là số nguyên từ 1 đến 20, `currency` phải là `VND` và `shippingAddress` bắt buộc khi khách hàng chọn giao hàng tận nơi. Thế nhưng schema không thể tự biết tài khoản có bị khóa, kho còn hàng tại thời điểm chốt đơn, mã khuyến mãi đã hết lượt sử dụng hay giá báo trước đã hết hiệu lực. Những điều đó phụ thuộc **trạng thái nghiệp vụ, thời điểm, danh tính và các hệ thống khác**.

Nếu chỉ có schema, client có thể gửi một JSON hoàn toàn hợp lệ nhưng vẫn nhận `409 Conflict` hoặc `422 Unprocessable Content`. Không có tài liệu quy tắc bổ sung, người tích hợp phải đoán vì sao và nên làm gì tiếp theo. Ngược lại, nếu chỉ viết tài liệu bằng văn xuôi mà không chuẩn hóa schema, SDK và công cụ kiểm thử khó tự động phát hiện lỗi cú pháp. **Tài liệu tích hợp đáng tin phải kết hợp mô hình dữ liệu và hợp đồng hành vi nghiệp vụ**.

Bài thuộc chương **Đặc tả và tài liệu phục vụ tích hợp** của module **INTEGRATION_API_FUNDAMENTALS**. Trong mục tiêu thiết kế API như hợp đồng giao tiếp giữa các hệ thống, ta sẽ kết nối mô hình request-response, HTTP, điều kiện dữ liệu, lỗi, phân quyền, đồng thời, bảo mật, độ tin cậy và khả năng tương thích vào một phương pháp mô tả quy tắc dễ đọc, kiểm thử và duy trì.

Sau bài học, bạn sẽ có thể:

- Nhận diện chính xác điều gì JSON Schema/OpenAPI biểu đạt được và giới hạn nào đòi tài liệu nghiệp vụ.
- Viết quy tắc có mã ổn định, điều kiện áp dụng, nguồn sự thật, thời điểm đánh giá, ngoại lệ và phản hồi lỗi.
- Diễn đạt điều kiện nhiều nhánh bằng bảng quyết định, ví dụ và sơ đồ trạng thái.
- Gắn quy tắc nghiệp vụ với endpoint, auth, idempotency, concurrency và vòng đời thao tác.
- Thiết kế tài liệu có thể chuyển thành các kiểm thử contract/behavior và được quản lý phiên bản.
- Tránh tài liệu mơ hồ khiến client retry sai, tính tiền sai hoặc tự suy đoán quyền.

## 1. Schema mô tả hình dạng; hợp đồng còn mô tả hành vi

Xét hai request cùng có cấu trúc hợp lệ:

```json
{
  "currency": "VND",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ]
}
```

```json
{
  "currency": "VND",
  "items": [
    {"sku": "SKU-001", "quantity": 2}
  ]
}
```

Về dữ liệu gửi, hai JSON này giống nhau. Nhưng tại thời điểm thứ nhất, kho còn 10 sản phẩm; tại thời điểm thứ hai, kho đã hết. Hai response có thể khác vì **trạng thái hệ thống thay đổi**, không phải JSON đổi.

Một hợp đồng API vì thế có ít nhất ba lớp:

| Lớp | Nội dung chính | Cách mô tả |
|---|---|---|
| **Cấu trúc** | Kiểu, trường bắt buộc, độ dài, format, enum, cấu trúc lồng nhau | JSON Schema trong OpenAPI |
| **Ngữ nghĩa nghiệp vụ** | Ai được làm gì, khi nào, với điều kiện nào, cách tính và phản ứng khi không hợp lệ | Mô tả quy tắc, bảng quyết định, state machine, ví dụ |
| **Hành vi giao tiếp** | Endpoint, HTTP status, header, retry, idempotency, xử lý đồng thời và lỗi | OpenAPI operation, response contracts, quy tắc và luồng tương tác |

Không thể thay thế lớp này bằng lớp khác. **Request đúng schema chưa chắc được phép**, và một lời mô tả hay cũng không thay thế việc validate dữ liệu đầu vào ở runtime.

## 2. JSON Schema thực sự diễn đạt được những gì?

Tránh nhận định sai rằng “schema chỉ kiểm tra type”. **JSON Schema có khả năng biểu đạt nhiều ràng buộc tương đối phong phú**, nhất là trong OpenAPI 3.1 dùng mô hình dựa trên JSON Schema 2020-12.

| Nhóm điều kiện | Ví dụ | Khả năng schema tiêu chuẩn |
|---|---|---|
| Kiểu dữ liệu | `quantity` là integer | `type` |
| Giá trị giới hạn | `quantity` từ 1 đến 20 | `minimum`, `maximum` |
| Độ dài và mẫu chuỗi | `clientOrderRef` dài tối đa 64 | `minLength`, `maxLength`, `pattern` |
| Danh sách giá trị | `currency` là `VND` | `enum`, `const` |
| Trường bắt buộc | Phải có `items` | `required` |
| Kích thước mảng | 1–50 dòng hàng | `minItems`, `maxItems` |
| Tính duy nhất **toàn phần tử** | Không có hai object giống hệt trong mảng | `uniqueItems` |
| Điều kiện dựa trên dữ liệu trong một object | Nếu giao tận nơi thì có địa chỉ | `if` / `then` / `else` |
| Phụ thuộc sự hiện diện của trường | Có trường A thì phải có B | `dependentRequired` |
| Các cấu trúc thay thế | Body thuộc một trong vài dạng | `oneOf`, `anyOf`, `not` |
| Ràng buộc cấu trúc tổ hợp | Một số nhánh dữ liệu cùng tuân quy tắc | `allOf`, `dependentSchemas` |
| Dạng dữ liệu ngày giờ | Chuỗi định dạng date-time | `format`, **phụ thuộc chế độ validation/tooling** |

Đặc biệt, **`format` không phải lúc nào cũng được runtime validator thực thi như một assertion**: tùy dialect, cấu hình và implementation, nó có thể chủ yếu là annotation. Không được giả định chỉ viết `format: date-time` trong OpenAPI là backend chắc chắn từ chối mọi chuỗi thời gian sai.

### 2.1. Ví dụ schema đã diễn đạt được quy tắc có điều kiện

Một request đặt hàng có trường `fulfillmentMethod` và địa chỉ giao hàng. Dùng `if/then` là hoàn toàn hợp lệ:

```yaml
type: object
required:
  - fulfillmentMethod
  - items
properties:
  fulfillmentMethod:
    type: string
    enum: [delivery, pickup]
  shippingAddress:
    $ref: '#/components/schemas/ShippingAddress'
  items:
    type: array
    minItems: 1
    items:
      $ref: '#/components/schemas/OrderItem'
allOf:
  - if:
      properties:
        fulfillmentMethod:
          const: delivery
      required:
        - fulfillmentMethod
    then:
      required:
        - shippingAddress
```

Schema này mô tả được: **khi `fulfillmentMethod=delivery` thì `shippingAddress` phải xuất hiện**. Không cần đưa một quy tắc thuần cấu trúc như vậy ra ngoài schema chỉ vì nó phụ thuộc một field khác.

Nhưng schema trên **không tự kiểm tra** địa chỉ có nằm trong vùng giao được hỗ trợ hôm nay hay không, người gọi có quyền đặt đơn cho tenant này hay không, hoặc phí vận chuyển tính theo bảng giá hiện hành.

### 2.2. Những giới hạn đáng chú ý

Với JSON Schema tiêu chuẩn, một số điều kiện khó hoặc không thể biểu đạt một cách tổng quát, portable:

- **Trạng thái ngoài document**: tài khoản đang hoạt động, kho hiện còn bao nhiêu, coupon có còn lượt sử dụng.
- **So sánh động hai trường bất kỳ**: ví dụ `endAt` phải lớn hơn `startAt` với hai thời điểm bất kỳ; các cấu trúc tiêu chuẩn không có toán tử tham chiếu giá trị trường khác để so sánh tổng quát.
- **Tổng hợp nhiều phần tử**: tổng `quantity` của mọi item phải không vượt 30, dù từng dòng hợp lệ.
- **Duy nhất theo thuộc tính con**: mọi `sku` phải khác nhau, dù hai item có số lượng khác nhau; `uniqueItems` chỉ so sánh **toàn phần tử**, không phải khóa `sku`.
- **Tương tác liên request**: một đơn chỉ được xác nhận một lần, một mã khuyến mãi chỉ được dùng tối đa N lần trên toàn hệ thống.
- **Quyền theo người gọi**: chỉ admin của tenant mới được hủy đơn.
- **Điều kiện theo thời gian và giao dịch**: coupon hết hiệu lực tại thời điểm commit, payment phải captured trước khi ship.
- **Tác dụng phụ và phối hợp**: trừ tồn kho nguyên tử, gửi webhook, rollback hoặc compensation.

Có thể xây các **custom keyword**, rule engine hay extension để kiểm tra thêm, nhưng **không phải là một phần tự động của JSON Schema chuẩn**; tool bên thứ ba có thể không hiểu và không thực thi. Do đó những quy tắc có ngữ nghĩa nghiệp vụ phải được **mô tả công khai** dù triển khai sử dụng công nghệ nào.

## 3. Phân loại quy tắc trước khi viết tài liệu

Một hệ thống dễ bảo trì hơn nếu tách quy tắc theo loại. Việc này giúp chọn vị trí tài liệu, HTTP status và kiểm thử phù hợp.

| Loại quy tắc | Câu hỏi | Ví dụ |
|---|---|---|
| **Định dạng/structure** | Dữ liệu có đúng shape không? | Mỗi item có `sku` và `quantity` |
| **Cross-field/intra-request** | Các trường cùng request có nhất quán? | `delivery` phải có `shippingAddress`; tổng quantity ≤ 30 |
| **Reference integrity** | ID có tồn tại và thuộc phạm vi không? | `sku` phải tồn tại trong catalog của tenant |
| **Authorization/business permission** | Người gọi có được phép thực hiện? | Chỉ chủ đơn được yêu cầu hủy |
| **Dynamic eligibility** | Có đủ điều kiện hiện hành không? | Coupon áp dụng cho mặt hàng và thời gian hiện tại |
| **State transition** | Trạng thái có cho phép chuyển tiếp? | Chỉ đơn đã paid được ship |
| **Uniqueness/idempotency** | Thao tác có bị lặp/trùng? | Cùng `clientOrderRef` không tạo hai đơn |
| **Concurrency/consistency** | Điều gì xảy ra khi có nhiều request đồng thời? | Hai client tranh kiện hàng tồn cuối |
| **Calculation** | Tính tiền/thuế/phí như thế nào? | Làm tròn về đơn vị tiền tệ |
| **Temporal** | Quy tắc có hiệu lực trong khoảng nào? | Coupon hết hạn lúc 23:59:59 theo timezone cửa hàng |
| **External dependency** | Kết quả có phụ thuộc hệ thống khác? | Provider thanh toán trả trạng thái pending |
| **Operational limit** | Giới hạn sử dụng và timeout ra sao? | Quota theo tenant, batch size |
| **Privacy/data lifecycle** | Dữ liệu được lưu, che, trả ra khi nào? | Ẩn email khi quyền người dùng thay đổi |

Một quy tắc có thể thuộc nhiều nhóm. Ví dụ “mã giảm giá tối đa 100 lượt” vừa là điều kiện eligibility vừa cần **atomic counter/transaction** khi hai request dùng lượt cuối cùng.

## 4. Ca xuyên suốt: API tạo đơn hàng

Giả sử hệ thống có endpoint:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: "checkout-2026-ord-801"
Content-Type: application/json

{
  "clientOrderRef": "client-801",
  "currency": "VND",
  "fulfillmentMethod": "delivery",
  "shippingAddress": {
    "country": "VN",
    "provinceCode": "HCM",
    "line1": "12 Đường Mẫu"
  },
  "items": [
    {"sku": "SKU-001", "quantity": 2},
    {"sku": "SKU-002", "quantity": 1}
  ],
  "couponCode": "WELCOME"
}
```

Những ví dụ trong bài dùng miền `example.test` và mã dữ liệu giả, không phản ánh giao dịch thật. Server tính giá dựa trên bảng giá của mình, kiểm tra quyền tenant và dự trữ tồn kho trước khi xác nhận tiếp nhận đơn.

### 4.1. Điều gì là schema, điều gì là nghiệp vụ?

| Điều kiện | Schema giải quyết được? | Cần tài liệu/logic thêm? |
|---|---|---|
| `currency` là `VND` | Có: enum | Cần giải thích đơn vị tiền và hành vi khi đổi currency |
| `items` có từ 1 đến 50 phần tử | Có: `minItems/maxItems` | Cần nếu batch có giới hạn tác dụng khác |
| `quantity` mỗi dòng từ 1 đến 20 | Có | Không, nếu chỉ là ràng buộc cố định |
| `delivery` phải có `shippingAddress` | Có: `if/then` | Có nếu phải xác định vùng giao thực tế |
| Hai dòng có cùng `sku` nhưng quantity khác | `uniqueItems` không đủ | Có: không lặp SKU theo khóa nghiệp vụ |
| Tổng quantity mọi dòng ≤ 30 | Không biểu đạt tổng tùy ý bằng keyword chuẩn phổ thông | Có: cách tính và lỗi |
| Kho còn đủ tại lúc commit | Không | Có: nguồn sự thật và tính nguyên tử |
| Coupon còn thời hạn và còn quota | Không | Có: timezone, quota, ưu tiên áp dụng |
| Giá từ quote được giữ trong bao lâu | Không | Có: snapshot/price version và stale quote |
| Tenant đang được phép đặt hàng | Không chỉ bằng schema | Có: authorization và visibility |
| Một ý định không tạo hai đơn khi retry | Không | Có: idempotency key và dedup |
| Khi thanh toán chưa xác định thì trạng thái đơn là gì | Không | Có: workflow, 202/200/status endpoint |

Mục đích không phải chuyển mọi điều kiện sang văn xuôi. **Cấu trúc ổn định nên để ở schema; điều kiện động và hành vi phải có quy tắc được định nghĩa, ví dụ và test riêng.**

## 5. Dùng OpenAPI cho phần schema và gắn liên kết tới business rules

Đoạn OpenAPI 3.1 sau là hợp đồng **rút gọn minh họa**; các rule động được tham chiếu trong `description` và tài liệu bổ sung, không được giả định OpenAPI tự thực thi chúng.

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo đơn và yêu cầu dự trữ tồn kho
      description: |
        Quy tắc nghiệp vụ áp dụng:
        - BR-ORDER-001: tài khoản/tenant hợp lệ.
        - BR-ORDER-002: tổng số lượng tối đa 30.
        - BR-ORDER-003: mỗi SKU xuất hiện tối đa một lần.
        - BR-ORDER-004: tồn kho được dự trữ nguyên tử.
        - BR-ORDER-005: coupon phải hợp lệ khi chốt.
        - BR-ORDER-006: giá được chốt từ nguồn đáng tin.
        - BR-ORDER-007: retry cùng ý định không tạo đơn trùng.
        Xem tài liệu quy tắc chi tiết để biết thời điểm
        đánh giá, ngoại lệ, mã lỗi và cách client khôi phục.
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 8
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Đơn được tạo, tồn kho dự trữ thành công
        '400':
          description: Dữ liệu gửi không hợp lệ theo hợp đồng
        '401':
          description: Chưa được xác thực
        '403':
          description: Không có quyền thực hiện
        '409':
          description: Trạng thái/nguồn lực xung đột
        '422':
          description: Yêu cầu có cú pháp hợp lệ nhưng vi phạm quy tắc
        '429':
          description: Vượt giới hạn tần suất
        '503':
          description: Tạm thời không thể tiếp nhận an toàn
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    CreateOrderRequest:
      type: object
      additionalProperties: false
      required: [clientOrderRef, currency, fulfillmentMethod, items]
      properties:
        clientOrderRef:
          type: string
          minLength: 1
          maxLength: 64
        currency:
          type: string
          enum: [VND]
        fulfillmentMethod:
          type: string
          enum: [delivery, pickup]
        shippingAddress:
          $ref: '#/components/schemas/ShippingAddress'
        items:
          type: array
          minItems: 1
          maxItems: 50
          items:
            $ref: '#/components/schemas/OrderItem'
        couponCode:
          type: string
          minLength: 1
          maxLength: 40
      allOf:
        - if:
            properties:
              fulfillmentMethod:
                const: delivery
            required: [fulfillmentMethod]
          then:
            required: [shippingAddress]
    OrderItem:
      type: object
      additionalProperties: false
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
        quantity:
          type: integer
          minimum: 1
          maximum: 20
    ShippingAddress:
      type: object
      additionalProperties: false
      required: [country, provinceCode, line1]
      properties:
        country:
          type: string
          enum: [VN]
        provinceCode:
          type: string
          minLength: 1
        line1:
          type: string
          minLength: 1
```

Những phần cần được bổ sung trong một đặc tả production bao gồm response body/schema đầy đủ, Problem Details, `Location`/identifier, bảo đảm idempotency, xác định chính xác security scheme/scopes và ví dụ. Ở đây trọng tâm là **cách liên kết rule ID với operation**.

### 5.1. Schema không thay cho rule engine

Backend phải thực thi các điều kiện nghiệp vụ dù client/SDK đã validate schema. Một client có thể bỏ qua SDK và gọi API trực tiếp; một schema tốt cũng không bảo đảm dữ liệu ở DB giữ nguyên giữa khi kiểm tra và khi commit.

Đừng viết trong tài liệu “Rule BR-ORDER-004 được bảo vệ bởi JSON Schema” nếu thực chất kiểm tra kho diễn ra trong service khác.

## 6. Lập danh mục quy tắc có ID ổn định

Thay vì rải những câu như “đơn phải hợp lệ” ở nhiều trang, hãy lập **rule catalog** với định danh mà API, tests, error code và tài liệu có thể tham chiếu.

| ID | Quy tắc tóm tắt | Nguồn sự thật | Thời điểm xét | Kết quả từ chối thường dùng |
|---|---|---|---|---|
| `BR-ORDER-001` | Caller thuộc tenant đang hoạt động và có quyền tạo đơn | Identity/tenant policy | Trước xử lý nghiệp vụ | `403` hoặc `404` theo visibility |
| `BR-ORDER-002` | Tổng quantity các dòng ≤ 30 | Payload đã validate | Khi tiếp nhận request | `422 TOTAL_QUANTITY_EXCEEDED` |
| `BR-ORDER-003` | Không có hai item cùng SKU | Payload đã chuẩn hóa | Khi tiếp nhận request | `422 DUPLICATE_SKU` |
| `BR-ORDER-004` | Mỗi SKU có đủ tồn kho để dự trữ | Inventory ledger/reservation | Tại bước đặt reservation nguyên tử | `409 INSUFFICIENT_STOCK` |
| `BR-ORDER-005` | Coupon có hiệu lực, đúng phạm vi, còn quota | Promotion service và usage ledger | Tại bước chốt áp dụng | `422 COUPON_NOT_APPLICABLE` hoặc conflict theo lý do |
| `BR-ORDER-006` | Số tiền được tính từ giá và chính sách đáng tin | Price catalog/quote version | Khi chốt giá | `409 PRICE_QUOTE_STALE` khi quote cũ |
| `BR-ORDER-007` | Cùng idempotency key/cùng ý định không tạo hai đơn | Idempotency store + business ref | Claim trước side effect; kiểm tra khi retry | Replay, `409` in-progress, mismatch theo contract |
| `BR-ORDER-008` | Chỉ chuyển trạng thái hợp lệ | Order state machine | Trước khi chuyển và tại commit | `409 INVALID_ORDER_STATE` |
| `BR-ORDER-009` | Chỉ giao hàng tới vùng đang hỗ trợ | Shipping policy | Khi chốt đơn | `422 DELIVERY_REGION_UNSUPPORTED` |
| `BR-ORDER-010` | Không gửi notification trước khi order commit | Order transaction/outbox | Sau chốt nghiệp vụ | Không tự tạo HTTP error; là invariant nội bộ |

**Mã BR ổn định**, còn HTTP code và error code được mô tả riêng. Rule catalog không nên trở thành nơi thay đổi hành vi tùy ý mà không qua quản lý phiên bản.

Một rule ID có thể được liên kết từ mô tả OpenAPI, tài liệu nghiệp vụ, kiểm thử và nhật ký có quyền truy cập. Nếu quy tắc thay đổi ý nghĩa đáng kể, phải đánh giá liệu có cần **phiên bản rule** hoặc rule ID mới để tránh phá client.

## 7. Mẫu mô tả một quy tắc nghiệp vụ đầy đủ

Một quy tắc hữu ích hơn một câu “mã giảm giá phải hợp lệ”. Mẫu nên có những trường sau:

| Trường | Nội dung |
|---|---|
| **Rule ID / tên** | Định danh ổn định, ví dụ `BR-ORDER-005` |
| **Mục đích** | Vì sao phải có quy tắc |
| **Scope** | Operation, đối tượng, tenant, actor áp dụng |
| **Trigger** | Hành động nào khiến quy tắc được đánh giá |
| **Inputs** | Field request và dữ liệu ngoài cần dùng |
| **Source of truth** | Hệ thống có thẩm quyền cho từng dữ liệu |
| **Preconditions** | Điều kiện cần có trước khi xét |
| **Decision/logic** | Quy tắc được diễn đạt đủ chính xác |
| **Evaluation time** | Mốc thời gian dùng để quyết định |
| **Atomicity/concurrency** | Tranh quota/stock được giải quyết ra sao |
| **Exceptions** | Trường hợp loại trừ, ưu tiên, chính sách ngoại lệ |
| **Success effect** | Thay đổi hệ thống khi chấp nhận |
| **Failure contract** | HTTP status, `type`/`code`, phản ứng client |
| **Examples/boundaries** | Tình huống đạt, không đạt, sát ngưỡng |
| **Owner/version** | Ai quản lý và phiên bản hiệu lực |
| **Test mapping** | Test IDs chứng minh quy tắc |

Không phải quy tắc đơn giản nào cũng cần tài liệu dài; nhưng với quy tắc ảnh hưởng tiền, quyền, tồn kho hoặc tích hợp nhiều hệ thống, những trường trên làm rõ các giả định dễ bị bỏ sót.

### 7.1. Ví dụ thẻ quy tắc BR-ORDER-005: mã giảm giá

**Mô tả chuẩn tắc minh họa:**

> Khi một đơn hàng được chốt, mã giảm giá chỉ được áp dụng nếu mã tồn tại trong tenant của đơn, đang ở trạng thái active, thời điểm chốt nằm trong khoảng hiệu lực, các sản phẩm trong đơn đáp ứng điều kiện và số lượt sử dụng chưa vượt hạn mức. Việc giữ một lượt coupon phải được phân xử nguyên tử với việc ghi nhận chốt đơn. Client không được tự tính tổng tiền cuối bằng cách trừ phần trăm từ body; server trả tổng tiền đã chốt.

Cần làm rõ thêm:

- **Nguồn:** Promotion service định nghĩa policy; usage ledger theo dõi quota.
- **Mốc thời gian:** thời điểm quy tắc được áp tại transaction/chốt nghiệp vụ, không phải giờ trên thiết bị client.
- **Timezone:** ngày hiệu lực theo timezone cửa hàng hay UTC? Nếu quy tắc dùng giờ địa phương, phải nói rõ cách chuyển đổi và DST khi áp dụng.
- **Ranh giới:** `validFrom <= evaluatedAt < validUntil` trong ví dụ này; giới hạn cuối **không bao gồm**.
- **Eligibility:** coupon áp dụng tất cả item hay một tập SKU/category? Có tính phí vận chuyển vào ngưỡng tối thiểu?
- **Kết hợp:** có được dùng hai coupon/điểm thưởng cùng lúc không?
- **Concurrency:** nếu chỉ còn một lượt và có hai request đồng thời, chỉ một được giữ quota.
- **Hậu quả:** nếu coupon không hợp lệ, trả lỗi để client xin lựa chọn mới, **không âm thầm tính đơn không giảm giá** nếu hợp đồng yêu cầu người dùng xác nhận tổng tiền.
- **Bảo mật:** không tiết lộ toàn bộ quota, danh sách người dùng hoặc chiến lược khuyến mãi bí mật trong lỗi public.
- **Owner:** nhóm pricing/promotion; kiểm thử theo rule ID và các mốc biên.

Như vậy, một câu “couponCode là string” trong schema chỉ là điểm khởi đầu.

## 8. Bảng quyết định: giảm mơ hồ giữa các điều kiện

Khi nhiều điều kiện phối hợp, văn xuôi dài dễ tạo câu hỏi “điều kiện nào được ưu tiên?”. Bảng quyết định làm rõ các nhánh.

Ví dụ cho coupon:

| Coupon tồn tại? | Đang active? | Trong khoảng hiệu lực? | Hàng đủ điều kiện? | Còn quota? | Kết quả |
|---|---|---|---|---|---|
| Không | — | — | — | — | `COUPON_NOT_FOUND` hoặc thông báo che giấu theo policy |
| Có | Không | — | — | — | `COUPON_NOT_APPLICABLE` |
| Có | Có | Không | — | — | `COUPON_EXPIRED` |
| Có | Có | Có | Không | — | `COUPON_NOT_ELIGIBLE` |
| Có | Có | Có | Có | Không | `COUPON_LIMIT_REACHED` |
| Có | Có | Có | Có | Có | Áp coupon khi giữ quota thành công |

Dấu “—” nghĩa là không cần xét thêm **để quyết định nhánh minh họa đó**, không phải giá trị dữ liệu đầu vào được phép bỏ trống.

### 8.1. Bảng quyết định không tự chứng minh ưu tiên lỗi

Nếu coupon vừa expired vừa hết quota, bảng trên chọn **expired** khi xét trước. Đó là một quyết định hợp đồng cần được công bố nếu client phụ thuộc error code. Một API khác có thể cố ý trả chung `COUPON_NOT_APPLICABLE` để không làm lộ trạng thái khuyến mãi.

Có hai góc nhìn:

1. **Quyết định nghiệp vụ:** Có chấp nhận đơn với coupon không?
2. **Thông báo ra ngoài:** Cho client thấy chi tiết gì, theo thứ tự ưu tiên nào?

Không nên để thứ tự các lệnh `if` trong code quyết định ngầm ngữ nghĩa lỗi public. Với thông tin nhạy cảm, một mã lỗi tổng quát có thể phù hợp hơn, nhưng tài liệu nội bộ và tests vẫn cần biết lý do thực.

### 8.2. Trường hợp sát ngưỡng cần định nghĩa rõ

Nếu coupon hết hạn tại `2026-11-30T00:00:00+07:00`, câu “dùng đến hết ngày 29/11” chưa đủ khi client chạy ở timezone khác.

Quy tắc nên xác định thời gian dưới dạng instant, timezone nguồn và phép so sánh:

```text
validFrom <= serverDecisionInstant < validUntil
```

Nếu có khoảng ân hạn, ưu tiên timezone cửa hàng, hoặc chốt theo thời điểm đặt hàng thay vì commit, đó phải là một nhánh quy tắc rõ ràng, không để client đoán.

## 9. Định nghĩa trạng thái và chuyển tiếp thay cho văn xuôi mơ hồ

Schema có thể liệt kê `status`:

```yaml
status:
  type: string
  enum: [reserved, payment_pending, paid, shipping, cancelled]
```

Nhưng enum không cho biết **từ trạng thái nào có thể chuyển tới trạng thái nào** hay điều kiện, tác dụng phụ của mỗi bước.

Một state machine minh họa:

```mermaid
stateDiagram-v2
  [*] --> Reserved: tạo đơn, giữ tồn kho
  Reserved --> PaymentPending: gửi yêu cầu thanh toán
  PaymentPending --> Paid: provider xác nhận kết quả
  Reserved --> Cancelled: hủy theo quy tắc
  PaymentPending --> Cancelled: chỉ sau xác nhận không thu tiền hoặc bù trừ
  Paid --> Shipping: đơn được phép giao
  Paid --> Cancelled: sau workflow hoàn tiền/hoàn kho
```

Sơ đồ trên là **mô hình rút gọn**; hệ thống thật có thể cần trạng thái `cancel_pending`, partial refund, fraud review hoặc unknown outcome.

### 9.1. Ghi kèm điều kiện và tác dụng phụ

| Transition | Preconditions | Action/side effect | Lỗi khi không hợp lệ |
|---|---|---|---|
| `Reserved → PaymentPending` | Đơn chưa bị hủy | Ghi payment operation/outbox | `409 INVALID_ORDER_STATE` |
| `PaymentPending → Paid` | Kết quả thanh toán có thẩm quyền, amount/currency khớp | Ghi sổ/đánh dấu paid đúng một lần | Giữ UNKNOWN/đối soát nếu chưa rõ |
| `Paid → Shipping` | Giao hàng được phép, tồn kho đã giữ, chính sách fraud đạt | Phát lệnh fulfillment có ID ổn định | `409 NOT_READY_TO_SHIP` |
| `Reserved → Cancelled` | Chưa có charge hoặc quy tắc hủy cho phép | Giải phóng reservation | `409 CANNOT_CANCEL` khi xung đột |
| `Paid → Cancelled` | Có quy trình hoàn tiền xác minh | Refund/compensation với audit | Không coi timeout refund là hoàn tiền thành công |

**Một transition là hợp đồng nghiệp vụ**, gồm quyền, precondition, hậu quả, lỗi và khả năng phục hồi. Trường `status` trong response là dữ liệu phản ánh hợp đồng đó, không phải bản thân toàn bộ hợp đồng.

## 10. Quy tắc phụ thuộc thời gian, dữ liệu động và nguồn bên ngoài

Khác với `maxLength: 64` cố định, một quy tắc “đủ tồn kho” biến đổi từng giây. Tài liệu phải cho client biết **khi nào kết luận còn đáng tin**.

Ví dụ:

| Quy tắc | Dữ liệu động | Điểm xác nhận | Điều không nên hứa |
|---|---|---|---|
| Tồn kho đủ | Reservation ledger | Lúc giữ tồn kho nguyên tử | GET stock trước đó bảo đảm POST sẽ thành công |
| Giá báo trước còn hiệu lực | Price catalog/quote snapshot | Lúc chốt quote/order | Giá ở UI luôn giữ mãi |
| Coupon còn lượt | Promotion usage ledger | Lúc claim quota | Check coupon trước đó bảo đảm được áp |
| Quyền tạo đơn | IAM/tenant policy | Khi server xử lý request | Token hợp lệ luôn có quyền đối với mọi đơn |
| Địa chỉ được giao | Shipping coverage policy | Lúc chốt đơn | Mã tỉnh hợp lệ đồng nghĩa luôn được ship |
| Payment đã hoàn tất | Provider/ledger | Khi provider xác nhận | Client timeout đồng nghĩa chưa thu tiền |

### 10.1. Tránh hiện tượng “check trước, dùng sau”

Một API có thể cung cấp:

```http
GET /v1/products/SKU-001/availability HTTP/1.1
```

và trả `available: true`. Nhưng từ lúc GET đến lúc POST, một người khác có thể mua nốt sản phẩm. **GET availability chỉ là thông tin ở thời điểm quan sát**, không phải giữ chỗ.

Nếu muốn cung cấp bảo đảm, API cần một operation **reservation** với thời hạn, mã reservation và điều kiện sử dụng, hoặc kiểm tra/giữ tồn kho nguyên tử khi đặt đơn.

Tài liệu nên nói rõ:

> Dữ liệu tồn kho trả qua GET là thông tin tham khảo. Chỉ response tạo đơn thành công cùng reservation reference mới xác nhận đơn đã giữ tồn kho theo chính sách tại thời điểm xử lý.

Câu này giúp client không tự hứa với người dùng điều mà API chưa bảo đảm.

### 10.2. Giá và rounding phải là hợp đồng

Đối với tiền, cần tài liệu:

- Đơn vị `amountMinor` theo currency, có quy tắc riêng cho tiền tệ không có hai chữ số thập phân.
- Giá đã gồm thuế/phí hay chưa.
- Thứ tự áp coupon, thuế và phí vận chuyển.
- Quy tắc rounding và điểm áp rounding.
- Có khóa giá theo `quoteId/quoteVersion` hay tính lại lúc commit.
- Nếu giá thay đổi sau xác nhận của người dùng, server trả lỗi gì và client phải làm gì.

Không chỉ viết “server calculates total” rồi để client và server tự triển khai hai phép tính khác nhau.

## 11. Quy tắc quyền truy cập khác validation schema

Một request hợp lệ về hình dạng vẫn có thể không được phép:

```http
POST /v1/tenants/tenant-B/orders HTTP/1.1
Authorization: Bearer <token-of-tenant-A>
Content-Type: application/json

{"currency":"VND","items":[{"sku":"SKU-001","quantity":1}]}
```

Nếu token không được thao tác trên tenant B, server phải từ chối theo chính sách quyền/visibility. Việc body khớp schema không làm caller có quyền.

Một tài liệu rule quyền nên chỉ rõ:

| Chiều quyền | Câu hỏi |
|---|---|
| Identity | Caller là người dùng, app hay service account nào? |
| Tenant scope | Resource thuộc tenant nào? Nguồn tenant đáng tin ở đâu? |
| Operation permission | Caller có quyền tạo/hủy/hoàn đơn không? |
| Object-level permission | Có quyền với **đơn cụ thể** không? |
| Field-level permission | Có quyền xem/sửa từng trường không? |
| Time/context | Quyền có điều kiện theo trạng thái, môi trường hay thời hạn không? |
| Error visibility | Dùng 403 hay 404 để tránh lộ tồn tại của resource? |

Không đặt tất cả nội dung này vào `description` của mỗi field; nên có phần **Authorization and access rules** dùng chung và tham chiếu từ từng operation.

**Không tiết lộ chi tiết quy tắc phân quyền nội bộ có thể giúp vượt kiểm soát**. Hợp đồng public cần nói đủ để caller biết phạm vi được phép, loại quyền và cách xử lý lỗi, không cung cấp thông tin nhạy cảm về chiến lược phát hiện gian lận.

## 12. Chuyển quy tắc thành hợp đồng lỗi HTTP có thể dùng được

Một phản hồi “business rule failed” không đủ để client biết nên sửa dữ liệu, tải lại trạng thái hay chờ thử lại. Nên mô tả cả **HTTP status**, **machine-readable error code** và **hành động tiếp theo**.

| Trường hợp | HTTP thường cân nhắc | Mã lỗi miền | Hành động client |
|---|---|---|---|
| JSON không parse được hoặc field sai cấu trúc | `400 Bad Request` | `INVALID_REQUEST` | Sửa request |
| Request đúng cấu trúc nhưng quantity vượt tổng 30 | `422 Unprocessable Content` | `TOTAL_QUANTITY_EXCEEDED` | Giảm số lượng, gửi ý định phù hợp |
| SKU trùng trong body | `422` | `DUPLICATE_SKU` | Gộp/sửa các dòng |
| Coupon không đủ điều kiện | `422` hoặc mã được contract chọn | `COUPON_NOT_APPLICABLE` | Yêu cầu người dùng chọn lại |
| Tồn kho đã đổi | `409 Conflict` | `INSUFFICIENT_STOCK` | Đọc lại availability, sửa đơn |
| Quote/version hết hiệu lực | `409` hoặc `412` nếu dùng HTTP precondition | `PRICE_QUOTE_STALE` | Lấy quote mới, xác nhận lại |
| Không có quyền trên tenant/order | `403` hoặc `404` theo visibility | `ACCESS_DENIED` | Không retry nguyên request |
| Key idempotency đang processing | `409` theo contract | `IDEMPOTENCY_IN_PROGRESS` | Dùng cùng key, chờ/poll |
| Key idempotency gắn với payload khác | `422` hoặc `409` theo contract | `IDEMPOTENCY_KEY_MISMATCH` | Dừng retry, tạo ý định mới nếu thật sự cần |
| Quá tải hoặc quota | `429`/`503` khi phù hợp | `RATE_LIMITED` / `TEMPORARILY_UNAVAILABLE` | Backoff/deadline theo hướng dẫn |
| Hệ thống ngoài chưa rõ kết quả | `202`/status endpoint hoặc lỗi đã mô tả | `OUTCOME_UNKNOWN` | Tra cứu/đối soát, không nhân thao tác |

Các mã là **lựa chọn minh họa**, không phải mọi API bắt buộc dùng một status cố định cho mọi business rule. Điều phải giữ là **cùng một tình huống được định nghĩa nhất quán**, status hợp ngữ nghĩa HTTP và client nhận được tín hiệu đủ để hành động an toàn.

### 12.1. Dùng Problem Details có cấu trúc

RFC 9457 định nghĩa định dạng `application/problem+json` cho lỗi HTTP API. Ví dụ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Không đủ tồn kho",
  "status": 409,
  "detail": "Một hoặc nhiều mặt hàng không còn đủ số lượng tại thời điểm đặt đơn.",
  "code": "INSUFFICIENT_STOCK",
  "ruleId": "BR-ORDER-004",
  "instance": "/v1/operations/op_123"
}
```

Trong đó:

- `type` là định danh loại vấn đề; URL ví dụ không phải endpoint thật.
- `title` mô tả ngắn; `detail` giúp hiểu tình huống nhưng không phải giao thức để client parse.
- `status` là status HTTP được lặp lại trong body theo Problem Details.
- `code` và `ruleId` là **extension members do API này định nghĩa**, không phải field bắt buộc của RFC.
- `instance` là URI tham chiếu tới lần xảy ra lỗi/thao tác, không tự cấp quyền truy cập resource.

Client nên dựa vào `type/code` có hợp đồng rõ để phân nhánh, **không parse text tiếng Việt của `detail`**. Lỗi public không nên đưa ra số tồn kho nội bộ, danh sách tenant, điều kiện fraud hoặc dữ liệu nhạy cảm không cần thiết.

### 12.2. Định nghĩa lỗi cho nhiều quy tắc cùng vi phạm

Nếu request vừa vượt tổng quantity vừa có SKU trùng, server nên trả lỗi nào?

Các phương án hợp lệ cần được công bố:

1. **First-error:** trả lỗi ưu tiên cao nhất theo một thứ tự có chủ đích.
2. **Multiple violations:** trả nhiều lỗi validation/business độc lập trong một cấu trúc extension.
3. **Security-first:** kiểm tra quyền trước và không tiết lộ validation detail của resource không được phép xem.

Nếu trả nhiều lỗi, cần một schema error extension rõ ràng và tránh thông tin mâu thuẫn; ví dụ chỉ có thể xét coupon/stock sau khi request đã qua validation cấu trúc.

```json
{
  "type": "https://api.example.test/problems/business-rule-violation",
  "title": "Yêu cầu không đạt điều kiện đặt hàng",
  "status": 422,
  "code": "BUSINESS_RULE_VIOLATION",
  "violations": [
    {
      "ruleId": "BR-ORDER-002",
      "code": "TOTAL_QUANTITY_EXCEEDED",
      "pointer": "/items"
    },
    {
      "ruleId": "BR-ORDER-003",
      "code": "DUPLICATE_SKU",
      "pointer": "/items"
    }
  ]
}
```

`violations`/`pointer` ở đây là extension do API tự định nghĩa. Nếu dùng JSON Pointer, nên nói rõ cú pháp; không phải mọi lỗi nghiệp vụ đều gắn được với một field JSON đơn lẻ.

## 13. Quy tắc nghiệp vụ và hành vi retry

Một lỗi nghiệp vụ thường không được giải quyết bằng cách gửi lại nguyên request liên tục.

| Loại lỗi | Có nên tự retry? | Vì sao |
|---|---|---|
| `DUPLICATE_SKU` | Không | Body không thay đổi thì vẫn sai |
| `COUPON_NOT_APPLICABLE` | Thường không | Cần sửa ý định hoặc chờ policy rõ |
| `INSUFFICIENT_STOCK` | Không tự retry vô hạn | Có thể cần người dùng chọn số lượng mới |
| `PRICE_QUOTE_STALE` | Không tự dùng giá mới | Cần nhận lại quote/được xác nhận |
| `IDEMPOTENCY_IN_PROGRESS` | Có thể chờ/poll cùng key | Một ý định đang được xử lý |
| `429` / `503` | Có thể theo chính sách và an toàn ngữ nghĩa | Cần backoff, retry budget |
| Timeout sau `POST` tạo đơn | Kết quả chưa xác định | Dùng idempotency/status lookup, không tự tạo key mới |

Nếu tài liệu viết “Thử lại sau lỗi 409” mà không phân biệt `INSUFFICIENT_STOCK`, `PRICE_QUOTE_STALE` và `IDEMPOTENCY_IN_PROGRESS`, client dễ retry sai.

**Quy tắc lỗi phải có chỉ dẫn hành động**, ví dụ: “giữ nguyên key”, “lấy giá mới và yêu cầu xác nhận”, “sửa payload”, “không được retry tự động” hoặc “poll status endpoint”.

## 14. Ghi rõ bất biến, tính nguyên tử và kiểm soát đồng thời

Một quy tắc viết “không bán vượt tồn kho” không đủ nếu hai người mua cùng lúc.

```text
Inventory SKU-001 = 1

Request A: đọc tồn = 1 → hợp lệ
Request B: đọc tồn = 1 → hợp lệ
Request A: tạo reservation 1
Request B: tạo reservation 1
→ Nếu không phân xử nguyên tử, đã giữ 2 sản phẩm từ tồn 1
```

Rule **BR-ORDER-004** phải diễn đạt bất biến:

> Tổng số lượng đã giữ còn hiệu lực cộng số lượng đã xuất không được vượt nguồn tồn hợp lệ tại điểm phân xử nghiệp vụ. Việc kiểm tra và ghi reservation cho cùng SKU phải được thực hiện với cơ chế concurrency control bảo đảm không có hai request độc lập cùng tiêu thụ một đơn vị hàng cuối.

Đây là mô tả **bảo đảm quan sát được**; tài liệu public không nhất thiết phải lộ chính xác DB lock hay thuật toán nội bộ, nhưng nên quy định phản hồi khi request thua cuộc (ví dụ `409 INSUFFICIENT_STOCK`) và điều client có thể tin sau 201.

### 14.1. Định nghĩa rõ khi nào thành công được coi là đã chốt

Nếu `POST /v1/orders` trả `201 Created` với `status: reserved`, phải nói rõ:

- Order record đã được commit chưa?
- Inventory reservation đã bền vững chưa, có thời hạn bao lâu?
- Giá/tổng tiền đã được khóa hay có thể đổi trước thanh toán?
- Chưa trả tiền thì có được giao hàng không?
- Callback thanh toán đến muộn thì trạng thái ra sao?

Nếu endpoint chỉ **nhận yêu cầu để xử lý về sau**, dùng `202 Accepted` cùng status endpoint là một mô hình khác. **Không lẫn 202 với cam kết side effect đã hoàn tất**.

### 14.2. Precondition và version

Nếu một thao tác chỉ hợp lệ khi order còn ở version 7, có thể dùng `ETag`/`If-Match` hoặc trường version với semantics rõ. Lỗi `412 Precondition Failed` báo điều kiện HTTP không thỏa; lỗi `409` có thể báo xung đột business state.

Đừng nói chung “gửi lại request nếu version cũ” mà không mô tả client phải đọc lại dữ liệu và giải quyết xung đột hay không.

## 15. Idempotency là một quy tắc nghiệp vụ liên request

Schema của một request không thể tự kiểm tra xem **một request giống hệt đã được xử lý ở lần trước**. Hợp đồng idempotency nên ghi:

| Thuộc tính | Cần nêu rõ |
|---|---|
| Header/định dạng | `Idempotency-Key`, giới hạn độ dài/cú pháp |
| Phạm vi | Tenant, client application, operation |
| Một ý định là gì | Cùng đơn hàng/chốt giá/cùng tập item |
| Request fingerprint | Field nghiệp vụ nào phải giống nhau |
| In-progress | Chờ, `409` hay `202`/polling |
| Completed replay | Trả kết quả/ID đã chốt ra sao |
| Payload mismatch | HTTP status/error code |
| TTL/retention | Khóa được nhớ bao lâu; sau TTL có rủi ro gì |
| Khôi phục | Timeout sau commit hoặc downstream unknown xử lý thế nào |

Ví dụ hai request có cùng key nhưng khác quantity không được được coi là “cùng ý định” chỉ vì cùng `clientOrderRef`. Nếu client retry sau timeout, **giữ cùng key và cùng payload** theo hợp đồng; đổi key có thể tạo đơn trùng.

Các chi tiết lưu trữ nội bộ có thể thay đổi, nhưng những hành vi quan sát được bởi client phải ổn định.

## 16. Phân biệt mô tả cho người đọc và khả năng thực thi

Có nhiều cách biểu diễn business rule:

| Phương tiện | Mạnh ở đâu | Hạn chế |
|---|---|---|
| OpenAPI/JSON Schema | Hợp đồng dữ liệu, tài liệu máy đọc được, sinh SDK | Không thay thế stateful business logic |
| Markdown/description có cấu trúc | Ngữ nghĩa, ngoại lệ, ví dụ, chủ sở hữu | Không tự được runtime thực thi |
| Bảng quyết định | Nhiều tổ hợp điều kiện, thứ tự ưu tiên | Cần định nghĩa đầy đủ đầu vào và tác dụng |
| State machine / Mermaid | Trạng thái và chuyển tiếp | Cần bổ sung guard/side effect và race |
| Gherkin/BDD | Kịch bản có thể nối với test | Không chứng minh phủ hết trường hợp |
| Policy/rule engine | Có thể thực thi quy tắc động, version rule | Cần quản lý DSL, testing, audit và bảo mật |
| DMN/decision model | Mô hình bảng quyết định có cấu trúc | Cần công cụ/runtime và thống nhất ngữ nghĩa |
| Contract tests | Bằng chứng backend đáp ứng ví dụ/quy tắc đã mô tả | Không thay thế đầy đủ kiểm thử concurrency/sự cố |

### 16.1. Vendor extensions trong OpenAPI

OpenAPI cho phép các **specification extensions** bắt đầu bằng `x-`. Một nhóm có thể dùng:

```yaml
x-business-rules:
  - id: BR-ORDER-004
    documentation: https://docs.example.test/rules/BR-ORDER-004
    errorCode: INSUFFICIENT_STOCK
  - id: BR-ORDER-005
    documentation: https://docs.example.test/rules/BR-ORDER-005
    errorCode: COUPON_NOT_APPLICABLE
```

Đây là **extension tự định nghĩa**, không phải chuẩn OAS buộc tools phải hiểu. Nếu không có linter/test/runtime sử dụng extension, nó vẫn chỉ là metadata mô tả.

Không ghi một custom keyword rồi giả định validator độc lập, SDK generator hay đối tác sẽ tự thực thi đúng quy tắc nghiệp vụ.

### 16.2. Quy tắc nên có bản nguồn duy nhất về ý nghĩa

Nếu wiki viết “coupon hiệu lực tới hết 23:59”, OpenAPI ghi `validUntil` bao gồm, còn code dùng `evaluatedAt < validUntil`, ba nơi đã mâu thuẫn.

Một nguồn hợp đồng được quản lý rõ phải xác định:

- **Rule owner** chịu trách nhiệm ngữ nghĩa.
- Mô tả chuẩn tắc và version.
- Các trích đoạn OpenAPI và tài liệu công khai liên kết cùng ID.
- Test cases kiểm tra cùng ngưỡng/biên.
- Quy trình review khi đổi quy tắc.
- Cơ chế phát hành tài liệu cùng phiên bản API.

Không nhất thiết mọi thứ phải được “sinh tự động từ một YAML”; mục tiêu là **tránh hai nguồn sự thật xung đột**.

## 17. Tài liệu business rule phải dự đoán góc nhìn client

Một đối tác tích hợp thường muốn biết:

1. **Tôi cần gửi field gì?** — schema, required, pattern, media type.
2. **Tôi có được phép thực hiện không?** — auth, scope, tenant, object/field permission.
3. **Server quyết định dựa trên dữ liệu nào?** — tồn kho, giá, coupon, trạng thái.
4. **Khi nào quyết định được chốt?** — tại receive, khi commit, khi provider xác nhận.
5. **Có thể thay đổi giữa GET và POST không?** — tính động và consistency.
6. **Nếu lỗi thì làm gì?** — sửa dữ liệu, refresh quote, poll, retry, dừng.
7. **Nếu response thất lạc thì sao?** — idempotency key, operation ID, status lookup.
8. **Tôi biết thao tác thành công ở mức nào?** — `201`, `202`, state terminal, side effects.
9. **Điều gì được cam kết ổn định khi phiên bản thay đổi?** — status, rule IDs, aliases, deprecation.

Nếu tài liệu chỉ nói “yêu cầu phải thỏa mãn chính sách kinh doanh hiện hành”, hầu như không câu nào ở trên được trả lời.

### 17.1. Công bố hợp đồng, không nhất thiết công bố thuật toán bí mật

Đối với fraud/risk rules, không nên đưa công thức điểm rủi ro hoặc ngưỡng nội bộ ra công khai. Có thể mô tả an toàn:

> Yêu cầu có thể được từ chối nếu tài khoản không đủ điều kiện theo chính sách rủi ro. API trả mã `ORDER_REVIEW_REQUIRED` hoặc `ORDER_REJECTED` theo trường hợp; client không được retry bằng cách thay thông tin định danh để vượt kiểm soát. Hỗ trợ tra cứu trạng thái hoặc liên hệ quy trình xác minh khi được phép.

Hợp đồng vẫn phải cung cấp **hành vi quan sát được và đường xử lý hợp lệ**, đồng thời bảo vệ thuật toán an ninh.

## 18. Vòng đời tài liệu: viết cùng API, không viết sau deploy

Một quy trình thiết kế tốt:

```mermaid
flowchart TD
  A["Xác định use case, actor, trạng thái và invariants"] --> B["Phân loại: schema vs business rules"]
  B --> C["Viết JSON Schema/OpenAPI và rule IDs"]
  C --> D["Bảng quyết định, state machine, HTTP/error contracts"]
  D --> E["Ví dụ positive/negative/boundary"]
  E --> F["Sinh SDK, kiểm tra parser và contract tests"]
  F --> G["Review product + domain + security + vận hành"]
  G --> H["Deploy có canary/monitoring"]
  H --> I["Đối chiếu behavior và tài liệu sau phát hành"]
```

### 18.1. Review đa chức năng

| Vai trò | Điều cần xác nhận |
|---|---|
| Product/domain owner | Quy tắc đúng ý nghĩa, ngoại lệ, ranh giới |
| API designer | HTTP method/status/header, schema và khả năng tương thích |
| Backend engineer | Tính thực thi, giao dịch, nguồn sự thật, concurrency |
| Security/Privacy | Quyền, tenant isolation, dữ liệu nhạy cảm, thông tin lỗi |
| QA/test engineer | Bảng quyết định, boundary, race, các tình huống lỗi |
| SRE/Operations | Timeout, idempotency, logging, metric, khôi phục |
| Client/SDK maintainer | Hành vi parse, retry, sample code và migration |
| Partner representative | Tài liệu đủ để tích hợp không cần suy đoán |

Một tài liệu chính xác ở thời điểm ký duyệt nhưng không cập nhật khi policy đổi vẫn là một lỗi hợp đồng.

## 19. Business rule thay đổi: phân biệt dữ liệu cấu hình và breaking change

Một số business rules thay đổi thường xuyên:

- Hạn mức tối đa đơn hàng.
- Danh sách khu vực giao hàng.
- Chính sách giảm giá.
- Trạng thái được phép giao hàng.
- Yêu cầu xác minh cho từng loại account.

Không phải mọi thay đổi cấu hình là breaking về schema, nhưng có thể là **breaking về hành vi**.

Ví dụ API trước cho phép tổng `quantity <= 30`, sau đổi còn `<= 10`. Schema vẫn để mỗi dòng `maximum: 20` và list `maxItems: 50`; mọi client vẫn gửi JSON hợp lệ nhưng request trước đây được chấp nhận nay bị từ chối. Đây là **semantic compatibility concern**.

### 19.1. Phân loại tác động

| Thay đổi | Schema diff | Business/SDK impact |
|---|---|---|
| Giảm hạn mức tổng quantity 30 → 10 | Có thể không thay đổi | Client cũ có request hợp lệ trước đây nhưng bị lỗi |
| Thêm vùng giao hàng mới | Có thể không đổi | Thường mở rộng eligibility |
| Loại bỏ vùng giao hàng | Có thể không đổi | Có khách hàng/đơn trước đó bị ảnh hưởng |
| Đổi cách tính thuế | Có thể không đổi | Total/billing semantics thay đổi |
| Thêm trạng thái order `risk_review` | Có thể đổi enum | Old SDK có thể không parse hoặc xử lý |
| Đổi `409` sang `422` cho cùng rule | Đổi response docs | Client retry/error handling có thể khác |
| Đổi timezone hiệu lực coupon | Không nhất thiết đổi schema | Edge cases thay đổi |
| Đổi thời hạn reservation | Có thể không đổi | Retry, payment workflow và UX chịu tác động |

Do đó version review phải kiểm tra **quy tắc hành vi và các client được triển khai**, không chỉ tính additive của field trong JSON.

### 19.2. Grandfathering và rule version

Khi policy mới được áp dụng, cần quyết định các operation đã tạo trước đó có dùng quy tắc cũ không.

Ví dụ:

```text
Policy v1: giữ giá 30 phút.
Policy v2: giữ giá 10 phút.

Order quote Q1 tạo khi v1 còn hiệu lực.
Client xác nhận Q1 sau 12 phút, khi v2 đã bật.
```

Không thể chỉ “đọc cấu hình mới nhất rồi tính” nếu hợp đồng đã hứa Q1 có 30 phút. Có thể:

- **Grandfather** quote tạo trước thời điểm đổi theo v1.
- Áp v2 cho mọi order chưa chốt nhưng phải công bố và xử lý kỳ vọng khách hàng.
- Gắn `policyVersion`/`quoteExpiresAt` vào bản ghi để quyết định ổn định.
- Yêu cầu client lấy quote mới nếu rule thay đổi có tác động đáng kể.

**Version rule** có thể là metadata nội bộ hoặc trường public nếu client cần quan sát. Nó không tự tạo tính nhất quán; vẫn cần dữ liệu và logic thực thi.

## 20. Ví dụ tích hợp: từ request hợp schema tới business response

Hãy xét ba tình huống.

### 20.1. Case A — Hình dạng không hợp lệ

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "checkout-case-a"

{
  "clientOrderRef": "client-801",
  "currency": "VND",
  "fulfillmentMethod": "delivery",
  "items": [{"sku": "SKU-001", "quantity": 0}]
}
```

Vi phạm cấu trúc: thiếu `shippingAddress` khi `delivery` và `quantity=0` dưới `minimum: 1`. Server có thể trả `400` với các vi phạm schema. Không cần truy vấn tồn kho/coupon trước khi request đạt điều kiện cấu trúc và quyền phù hợp.

### 20.2. Case B — Đúng schema, sai quy tắc động

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "checkout-case-b"

{
  "clientOrderRef": "client-802",
  "currency": "VND",
  "fulfillmentMethod": "pickup",
  "items": [{"sku": "SKU-001", "quantity": 2}]
}
```

Giả sử SKU-001 chỉ còn 1 đơn vị có thể giữ. JSON **hợp lệ về cấu trúc**, nhưng server trả lỗi:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/insufficient-stock",
  "title": "Không đủ tồn kho",
  "status": 409,
  "code": "INSUFFICIENT_STOCK",
  "ruleId": "BR-ORDER-004"
}
```

Client không nên retry vô hạn cùng quantity=2. Có thể đọc lại trạng thái và yêu cầu người dùng giảm số lượng.

### 20.3. Case C — Đủ điều kiện, chốt đơn

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: "checkout-case-c"

{
  "clientOrderRef": "client-803",
  "currency": "VND",
  "fulfillmentMethod": "pickup",
  "items": [{"sku": "SKU-001", "quantity": 1}]
}
```

Khi kiểm tra và giữ tồn kho nguyên tử thành công, server có thể trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_803
Cache-Control: no-store

{
  "id": "ord_803",
  "status": "reserved",
  "currency": "VND",
  "totalMinor": 245000,
  "reservationExpiresAt": "2026-11-27T12:15:00Z"
}
```

Hợp đồng cần nói `reservationExpiresAt` là deadline nào: hệ thống sẽ tự hủy reservation sau mốc, có còn cho thanh toán thành công sau mốc không, và client dùng GET status để xác nhận trạng thái ra sao. Một field kiểu `date-time` trong schema không tự giải thích bất kỳ điều nào trong đó.

### 20.4. Mất response không tạo ý định mới

Nếu Case C đã commit nhưng HTTP response bị mất, client retry **cùng idempotency key và cùng payload** để nhận lại `ord_803` theo hợp đồng. Không sinh khóa mới chỉ vì timeout. Một rule tài liệu đầy đủ phải xác định cách tra cứu order bằng `clientOrderRef` hoặc operation ID khi cần.

## 21. Chuyển business rules thành kịch bản kiểm thử

Mỗi rule ID nên có trường hợp đạt, không đạt và ranh giới. Ví dụ dùng kiểu Given–When–Then:

```gherkin
Feature: BR-ORDER-004 - Dự trữ tồn kho khi tạo đơn

  Scenario: Có đủ tồn kho
    Given tenant A được phép đặt hàng
    And SKU-001 còn 2 đơn vị có thể giữ
    When client tạo đơn cho 2 đơn vị SKU-001
    Then API trả 201
    And chỉ một reservation có giá trị 2 được chốt

  Scenario: Không đủ tồn kho
    Given SKU-001 còn 1 đơn vị có thể giữ
    When client tạo đơn cho 2 đơn vị SKU-001
    Then API trả 409 với code INSUFFICIENT_STOCK
    And không có reservation cho ý định này được chốt
```

### 21.1. Kiểm thử đồng thời không thể bỏ qua

```gherkin
Scenario: Hai request tranh một đơn vị tồn cuối
  Given SKU-001 còn 1 đơn vị có thể giữ
  And hai client đã được xác thực gửi hai ý định đặt hàng khác nhau
  When hai request cùng cố đặt mỗi đơn 1 SKU-001 đồng thời
  Then tối đa một ý định được dự trữ thành công
  And không tồn tại tổng reservation vượt 1 đơn vị
  And request còn lại nhận kết quả theo conflict contract
```

Một unit test “gọi A rồi B” không chứng minh concurrency control. Cần stress/transaction/chaos test và kiểm tra **trạng thái thực tế** sau race.

### 21.2. Rule ID nối tài liệu, kiểm thử và log

Một trace nội bộ có thể ghi:

```json
{
  "operation": "createOrder",
  "decision": "rejected",
  "ruleId": "BR-ORDER-004",
  "errorCode": "INSUFFICIENT_STOCK",
  "correlationId": "req_12ac"
}
```

Không nên ghi raw Authorization, payment token hoặc thông tin nhạy cảm. Nếu rule ID bộc lộ cơ chế phát hiện fraud nội bộ, log/response công khai có thể chỉ sử dụng mã tổng quát; bản chi tiết dành cho hệ thống vận hành có quyền.

## 22. Ma trận kiểm thử business rules

| Nhóm test | Tình huống | Kỳ vọng |
|---|---|---|
| Schema | Thiếu `items` | Lỗi cấu trúc theo contract |
| Schema có điều kiện | `delivery` không có địa chỉ | Từ chối theo `if/then` |
| Duplicate SKU | Hai item cùng SKU nhưng khác quantity | `BR-ORDER-003` từ chối |
| Tổng quantity | Mỗi item hợp lệ, tổng vượt 30 | `BR-ORDER-002` từ chối |
| Boundary | Tổng đúng 30 | Chấp nhận nếu các quy tắc khác đạt |
| Coupon trước hạn | `evaluatedAt < validFrom` | Không áp |
| Coupon tại `validUntil` | Giới hạn cuối loại trừ | Không áp |
| Coupon quota | Hai yêu cầu tranh lượt cuối | Không dùng quota quá hạn mức |
| Stock race | Hai đơn tranh tồn cuối | Không over-reserve |
| Reference integrity | SKU không thuộc tenant | Theo visibility/lookup contract |
| Authorization | Caller tenant A tạo cho tenant B | Từ chối, không rò rỉ |
| Price changed | Quote cũ sau thay giá | Lỗi stale quote/confirm lại |
| Timezone | Coupon ở giờ địa phương qua ngày | Đúng instant/timezone |
| Idempotency | Retry sau mất response | Một đơn, cùng result ID |
| Payload mismatch | Cùng key, quantity khác | Từ chối |
| Order status | Hủy đơn đã shipped | Theo state machine, không tự rollback |
| Payment unknown | Provider timeout sau charge | Không charge lại mù quáng |
| Error precedence | Body vừa sai schema vừa sai business | Thứ tự validation nhất quán |
| Privacy | Public error không lộ quota/fraud | Dữ liệu nhạy cảm không lộ |
| Rule version | Quote v1 được chốt khi v2 đã áp dụng | Theo grandfathering policy |
| Client legacy | Client cũ không hiểu error code mới | Fallback an toàn |
| Monitoring | Rule conflict tăng sau rollout | Dashboard và cảnh báo đúng |
| Reconciliation | Operation trạng thái chưa rõ | Có trạng thái/polling/đối soát |
| Documentation drift | Backend rule đổi nhưng docs chưa đổi | Pipeline review/test phát hiện |

Với các quy tắc động, nên dùng test data clock/provisioning có kiểm soát, không phụ thuộc vào “ngày hôm nay” hoặc số tồn kho môi trường chung. Test theo boundary và race cho độ tin cậy cao hơn việc chỉ thử vài payload happy path.

## 23. Các lỗi tài liệu thường gặp

**“Schema không viết được điều kiện nhiều trường.”** Nhận định quá rộng: JSON Schema có `if/then/else`, `dependentRequired`, `oneOf` và những ràng buộc khác. Cần phân biệt điều kiện nội document với stateful business rules.

**“Thêm description là đã đủ.”** Description mơ hồ không chỉ rõ nguồn sự thật, thời điểm đánh giá, ngoại lệ, lỗi và cách retry.

**“Hợp schema tức request sẽ thành công.”** Quyền, inventory, coupon, quote và concurrency có thể khiến request bị từ chối.

**“JSON Schema uniqueItems cấm trùng SKU.”** Nó so toàn phần tử, không ràng buộc duy nhất theo `sku` khi các trường khác nhau.

**“Mã giảm giá hợp lệ vì GET check coupon trả true.”** Quota và điều kiện có thể đổi trước lúc commit; cần xác nhận lại theo bảo đảm đã công bố.

**“Nếu hai điều kiện sai thì trả lỗi nào cũng được.”** Error precedence hoặc multi-violation contract cần rõ để client không phụ thuộc vào thứ tự ngẫu nhiên.

**“Bảng quyết định là executable rule.”** Bảng văn bản chỉ diễn tả; muốn thực thi cần mapping/runtime/test.

**“Chỉ cần enum trạng thái.”** Enum không nói gì về guard, transition, side effect hay compensation.

**“Chính sách lỗi chỉ ghi 400 cho mọi trường hợp.”** Client không biết nên sửa input, đọc lại state, chờ hay dừng retry.

**“Business rule có thể bỏ qua phân quyền vì đó là chính sách nội bộ.”** Quyền là một phần hành vi API; cần mô tả đủ rõ và bảo vệ dữ liệu.

**“Có idempotency key thì khỏi nói khi nào thành công.”** Key không tự chứng minh downstream đã thực hiện đúng một lần hoặc status terminal ra sao.

**“Chính sách thay đổi mà schema không đổi thì không breaking.”** Giảm hạn mức, đổi giá hoặc đổi timezone có thể phá hành vi client.

**“Mọi chi tiết fraud/risk đều phải công bố.”** Chỉ công bố contract quan sát được và đường xử lý; bảo vệ thuật toán bí mật.

**“Test schema đã phủ đủ rule.”** Race, time, external state và idempotency cần test riêng.

## 24. Bài tập: viết lại một tài liệu còn mơ hồ

Một endpoint cho phép đặt hàng với mô tả ban đầu:

> “Gửi danh sách sản phẩm hợp lệ. Hệ thống kiểm tra tồn kho, mã giảm giá và trạng thái khách hàng. Nếu đạt, đơn được tạo. Nếu không, trả lỗi.”

Hãy biến nó thành hợp đồng có thể tích hợp bằng cách trả lời:

1. Thế nào là item hợp lệ? Schema nào dùng cho `sku`/`quantity`?
2. Có giới hạn **tổng** quantity và SKU trùng không?
3. Tồn kho được quan sát hay **dự trữ** tại điểm nào?
4. Coupon có hiệu lực theo thời gian nào, có cộng dồn không, quota phân xử ra sao?
5. Nếu account bị hạn chế, client thấy `403` hay lỗi nghiệp vụ nào?
6. Nếu quote không còn hiệu lực, server có tự dùng giá mới không?
7. Nếu hai request đồng thời tranh tồn cuối, phản hồi và bất biến là gì?
8. Nếu POST timeout, client dùng mã nào để tìm kết quả cũ?
9. Nếu thanh toán bất đồng bộ, `201/202` và state terminal được định nghĩa ra sao?
10. Khi policy đổi, đơn đã tạo trước đó dùng version nào?

**Một đáp án đạt yêu cầu** phải có: JSON Schema cho điều kiện cấu trúc; rule ID cho điều kiện động; nguồn dữ liệu và thời điểm ra quyết định; bảng decision cho coupon; state machine cho order; error table và ví dụ `application/problem+json`; chính sách idempotency/timeout; và ít nhất một bài test race.

Không cần nêu tên DB lock/queue cụ thể nếu đó là chi tiết triển khai nội bộ; nhưng **không được lược bỏ bảo đảm quan sát được** mà client cần dựa vào.

## 25. Checklist tài liệu hóa quy tắc nghiệp vụ ngoài schema

- [ ] Đã phân biệt rõ điều kiện JSON Schema có thể diễn đạt với quy tắc động/liên request.
- [ ] Có schema cho type, required, bounds, enum, cấu trúc và các điều kiện phù hợp.
- [ ] Không dùng `format`/custom keyword mà giả định mọi validator tự thực thi.
- [ ] Các quy tắc ngoài schema có ID ổn định, scope và chủ sở hữu.
- [ ] Có mô tả mục đích, trigger, input và nguồn sự thật.
- [ ] Có thời điểm đánh giá, timezone, ranh giới bao gồm/loại trừ khi cần.
- [ ] Có bảng quyết định nếu nhiều điều kiện chồng nhau.
- [ ] Có policy rõ cho hai lỗi xuất hiện đồng thời và thông tin lỗi được công bố.
- [ ] Có state machine/transition và tác dụng phụ với workflow dài.
- [ ] Có mô tả atomicity/concurrency cho quota, stock, uniqueness và payment.
- [ ] Có idempotency/retry/unknown outcome contract cho thao tác có tác dụng phụ.
- [ ] Có auth/tenant/object/field permission và chính sách visibility.
- [ ] Có quy tắc tính tiền, precision, rounding, quote và giá trị server chốt.
- [ ] Có response/error schemas, HTTP status, mã lỗi ổn định và hướng xử lý client.
- [ ] Có positive, negative, boundary, race và failure-recovery examples.
- [ ] Có test mapping từ rule ID tới regression/contract tests.
- [ ] Có tài liệu phân biệt guarantee public với implementation detail bí mật.
- [ ] Có chính sách tương thích, deprecation, grandfathering và rule version.
- [ ] Các phần OpenAPI, hướng dẫn SDK và tài liệu nghiệp vụ không mâu thuẫn.
- [ ] Có quy trình review khi code/policy đổi để tránh documentation drift.
- [ ] Không công bố PII, quota nhạy cảm hoặc thuật toán bảo mật vượt nhu cầu tích hợp.
- [ ] Có metrics/alerting cho rule reject, retry, trạng thái chưa rõ và sai lệch.
- [ ] Đã kiểm thử với client thực, không chỉ validator schema trên mẫu request.
- [ ] Tất cả quy tắc có thể trả lời được câu hỏi: “client cần làm gì tiếp theo?”

**Kết luận:** Schema là nền tảng cần thiết để mô tả **cấu trúc và một số điều kiện trong payload**, nhưng hợp đồng API còn phải giải thích **ai được thực hiện, khi nào, theo trạng thái và nguồn dữ liệu nào, với bảo đảm gì, lỗi gì và cách khôi phục ra sao**. Một quy tắc nghiệp vụ có ID, phạm vi, điều kiện, thời điểm, mã lỗi, ví dụ và kiểm thử rõ ràng sẽ giúp đội backend, SDK, QA và đối tác hiểu cùng một hành vi. Đó mới là tài liệu tích hợp đủ tin cậy khi hệ thống thay đổi hoặc xảy ra sự cố.

### Tài liệu tham khảo

- **OpenAPI Specification 3.1** — paths, request/response, schema, description, security và specification extensions: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12** — validation, conditionals `if/then/else`, `dependentRequired`, `uniqueItems`, `format`: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics** — phương thức, status, preconditions và ngữ nghĩa giao tiếp: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs** — lỗi có cấu trúc, extension members: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 7396 — JSON Merge Patch** — khác biệt giữa thiếu field và `null` trong cập nhật: https://www.rfc-editor.org/rfc/rfc7396
- **OWASP API Security Top 10 (2023)** — object/function-level authorization, giới hạn tài nguyên và business flows: https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **OMG Decision Model and Notation (DMN)** — tham khảo cách biểu diễn bảng quyết định và policy: https://www.omg.org/dmn/
- **Consumer-driven contract testing (Pact)** — kiểm chứng kỳ vọng client/provider: https://docs.pact.io/
