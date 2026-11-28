# Kiểm thử đường đi thành công, dữ liệu biên và yêu cầu không hợp lệ

Một đối tác tích hợp API đặt hàng và thử gọi `POST /v1/orders` với một đơn hàng hợp lệ. API trả `201 Created`, giao diện hiển thị “Đặt hàng thành công”, nên nhóm triển khai kết luận API đã sẵn sàng. Nhưng sau khi đưa vào sử dụng, đơn hàng có số lượng bằng 0 vẫn được nhận, một request có thiếu trường `items` bị xử lý thành đơn rỗng, client retry sau timeout tạo hai đơn hàng, và khi token không có quyền, server vô tình tiết lộ đơn hàng của tenant khác. **Một happy-path test không đủ chứng minh hợp đồng giao tiếp được giữ đúng.**

Kiểm thử hợp đồng API phải trả lời ba nhóm câu hỏi trước khi triển khai:

1. **Đường đi thành công (*happy path*)**: request hợp lệ có được chấp nhận, trả đúng HTTP status, headers, representation và hiệu ứng nghiệp vụ không?
2. **Dữ liệu biên (*boundary values*)**: những giá trị ở sát ranh giới độ dài, khoảng số, số phần tử, nullability, kích thước payload và trạng thái có được xử lý theo đúng cam kết không?
3. **Yêu cầu không hợp lệ (*invalid requests / negative paths*)**: API có từ chối request sai theo cách nhất quán, bảo mật, có mã lỗi ổn định và **không tạo side effect ngoài ý muốn** không?

Bài thuộc chương **Kiểm thử hợp đồng và đánh giá chất lượng thiết kế** của module **INTEGRATION_API_FUNDAMENTALS**. Module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống: từ request–response, định dạng dữ liệu và HTTP đến lỗi, phiên bản, tương thích, bảo mật, độ tin cậy và hiệu năng. Vì thế ở đây, chúng ta không chỉ viết test chạy được, mà học cách **biến hợp đồng thành các khẳng định kiểm chứng được** trước khi producer và consumer triển khai độc lập.

Endpoint, token, giá, giới hạn, thời gian và status ứng dụng trong bài là **dữ liệu ví dụ**, không phải chuẩn áp dụng cho mọi API. Một số mã HTTP có nhiều cách dùng hợp lệ; khi đã chọn quy tắc cho một API, phải ghi rõ trong contract và kiểm thử nhất quán.

## 1. Kiểm thử hợp đồng khác gì với kiểm thử một hàm?

Unit test có thể xác nhận hàm `calculateTotal()` trả đúng 697000 cho hai sản phẩm. Nhưng một consumer thật giao tiếp qua **HTTP** còn cần biết:

- `POST` hay `PUT`, URI và query parameters nào được hỗ trợ?
- Header `Authorization`, `Content-Type`, `Accept`, `Idempotency-Key` có bắt buộc và được hiểu như thế nào?
- Request body có các field required, optional, nullable, enum và giới hạn gì?
- Response có status `201` hay `200`, có `Location` hay không?
- Schema body được gửi là `application/json` hay `application/problem+json`?
- Lỗi có HTTP status, `type`, `code` ổn định và quy tắc retry không?
- Sau một request lỗi, hệ thống **có thực sự không tạo đơn hàng**?

Kiểm thử hợp đồng kiểm **đường biên giao tiếp** giữa hai hệ thống, nơi phần lớn các giả định tích hợp xuất hiện.

| Loại kiểm thử | Đối tượng chính | Ví dụ |
| --- | --- | --- |
| Unit test | Hàm, service, validator riêng lẻ | `quantity=0` bị validator từ chối |
| Schema test | Request/response có hợp OpenAPI/JSON Schema không | `items` là array; `total.amount` là string |
| **Provider contract test** | API server thực thi đúng contract đã công bố | `POST` hợp lệ trả `201`, `Location` và body đúng |
| **Consumer contract test** | Cam kết provider mà client cụ thể phụ thuộc | SDK kế toán cần `total.amount` và `status` đúng nghĩa |
| Integration test | Nhiều thành phần chạy cùng nhau | Gateway → auth → orders service → database |
| End-to-end test | Luồng nghiệp vụ từ client tới kết quả | Đặt hàng → đọc đơn → trạng thái và tổng tiền đúng |
| Nonfunctional test | Hiệu năng, tải, resilience, bảo mật | `429` khi vượt quota, không làm lộ token |

Các lớp bổ sung cho nhau. **Schema hợp lệ không chứng minh business outcome đúng**, còn một E2E test xanh không chứng minh các trường hợp biên và lỗi đều được xử lý.

### 1.1. “Đúng hợp đồng” có nhiều lớp khẳng định

```mermaid
flowchart TD
    REQ["Request của consumer"]
    P["HTTP protocol<br/>method, URI, headers, media type"]
    S["Schema<br/>type, required, bounds, null"]
    B["Business behavior<br/>identity, permissions, side effects"]
    R["Response contract<br/>status, headers, body, errors"]
    C["Consumer hiểu và dùng được"]
    REQ --> P --> S --> B --> R --> C
```

Một test mạnh thường có ít nhất hai góc nhìn:

1. **Wire contract**: những byte/field/header/mã status được trao đổi có đúng không?
2. **Observable behavior**: tài nguyên và side effect sau khi gọi có đúng không?

Ví dụ `POST` invalid trả `422` nhưng database vẫn tạo order là **thất bại nghiêm trọng**, dù body lỗi đúng schema.

## 2. Chọn một hợp đồng mẫu nhất quán để thiết kế kiểm thử

Xét Orders API:

- `POST /v1/orders` tạo một đơn hàng.
- `GET /v1/orders/{orderId}` đọc đơn hàng theo quyền caller.
- Mọi request qua HTTPS, có bearer access token phù hợp.
- Tạo đơn cần `Idempotency-Key` để retry không tạo trùng trong thời gian lưu key.
- Giá tiền được lấy từ **catalog phía server**, không tin giá do caller tự gửi.
- Số tiền trả về là **decimal string** theo VND, ví dụ `"697000.00"`, để tránh nhầm JSON floating-point.

### 2.1. Một request hợp lệ chuẩn

```http
POST /v1/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 22c28b8e-26d4-4a31-89de-d9f65d82cb7f

{
  "externalOrderId": "shop-1042",
  "customerId": "cus_203",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "note": "Giao sau 18 giờ"
}
```

Giả sử **catalog test fixture** quy định `SKU-ABC123` có đơn giá 299000 đồng, `SKU-DEF456` có đơn giá 99000 đồng, không áp thuế/chiết khấu/phí vận chuyển:

\[
2 \times 299000 + 1 \times 99000 = 697000\ \text{VND}.
\]

### 2.2. Response thành công chuẩn

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_1042
Content-Type: application/json
Cache-Control: no-store

{
  "id": "ord_1042",
  "externalOrderId": "shop-1042",
  "status": "created",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "total": {"amount": "697000.00", "currency": "VND"},
  "createdAt": "2026-11-27T10:00:00Z"
}
```

**`id`, `createdAt` và số tiền do server quyết định.** Test không nên hardcode `ord_1042` cho mọi run nếu ID được sinh động; thay vào đó assert pattern/shape, lưu ID từ response và dùng nó để đọc lại.

### 2.3. Quy tắc dữ liệu của ví dụ

| Vị trí | Quy tắc công bố |
| --- | --- |
| `externalOrderId` | Bắt buộc; string gồm 1–64 ký tự ASCII `A-Z a-z 0-9 _ -` |
| `customerId` | Bắt buộc; string không rỗng, caller phải được phép tạo đơn cho customer |
| `items` | Bắt buộc; array có **1–20** item |
| `items[].sku` | Bắt buộc; dạng `SKU-` theo sau **3–12** ký tự `A-Z 0-9` |
| `items[].quantity` | Bắt buộc; **integer từ 1 đến 100**, bao gồm cả hai đầu |
| SKU trong `items` | Không cho phép SKU trùng nhau trong một request |
| `note` | Optional; nếu có, là string hoặc `null`; string **0–200 Unicode code points** |
| Unknown fields | Bị từ chối theo chính sách schema đóng (`additionalProperties: false`) |
| Request body | JSON hợp lệ, tối đa **16 KiB decoded body** trong ví dụ |
| `Idempotency-Key` | Bắt buộc với `POST`; string từ **16–128 ký tự ASCII** theo policy minh họa |
| `total.amount` ở response | Decimal string, VND theo đơn vị đồng, đúng catalog fixture |
| `createdAt` | RFC 3339 instant có offset; ví dụ dùng `Z` |

**Không phải mọi ràng buộc đều nằm trong JSON Schema.** SKU không trùng nhau, quyền theo tenant, tồn kho, business uniqueness và idempotency có thể cần validation/application logic riêng.

### 2.4. Quy tắc lỗi cho ví dụ

| Tình huống | HTTP status của API ví dụ | Mã lỗi ứng dụng |
| --- | --- | --- |
| JSON body sai cú pháp | `400 Bad Request` | `MALFORMED_JSON` |
| Thiếu `Idempotency-Key` hoặc header bắt buộc sai định dạng | `400 Bad Request` | `INVALID_REQUEST` |
| Request JSON đúng cú pháp nhưng vi phạm schema/giới hạn field | `422 Unprocessable Content` | `VALIDATION_FAILED` |
| Body lớn hơn giới hạn | `413 Content Too Large` | `REQUEST_TOO_LARGE` |
| `Content-Type` không được hỗ trợ | `415 Unsupported Media Type` | `UNSUPPORTED_MEDIA_TYPE` |
| Thiếu/sai/expired bearer token | `401 Unauthorized` | `UNAUTHORIZED` |
| Caller đã xác thực nhưng không có quyền | `403 Forbidden` | `FORBIDDEN` |
| ID không tồn tại hoặc bị che theo policy | `404 Not Found` | `ORDER_NOT_FOUND` |
| `externalOrderId` trùng trái với uniqueness policy | `409 Conflict` | `ORDER_CONFLICT` |
| Cùng idempotency key nhưng fingerprint/payload khác | `409 Conflict` | `IDEMPOTENCY_KEY_CONFLICT` |
| Request bị rate limit | `429 Too Many Requests` | `RATE_LIMITED` |

Những lựa chọn status ở trên **là hợp đồng ví dụ**. `400` và `422` đều có thể được dùng cho một số lỗi validation tùy API; quan trọng là **không sử dụng lẫn lộn ngẫu nhiên** giữa endpoint, version hoặc environment.

## 3. Tư duy test coverage: nhiều hơn một ví dụ đúng

Một cách hữu ích là chia không gian input thành các **lớp tương đương (*equivalence classes*)**: những giá trị dự kiến được xử lý giống nhau theo một quy tắc.

Ví dụ với `quantity`:

| Lớp | Giá trị minh họa | Kỳ vọng |
| --- | --- | --- |
| Nhỏ hơn min | `0`, `-1` | Invalid |
| Tại min | `1` | Valid |
| Bên trong khoảng | `2`, `50` | Valid |
| Tại max | `100` | Valid |
| Lớn hơn max | `101`, `100000` | Invalid |
| Sai kiểu | `"2"`, `true`, `null`, `2.5` | Invalid |
| Missing | Không có `quantity` | Invalid |

Thay vì sinh ngẫu nhiên một triệu số, chọn vài đại diện ở các lớp cần kiểm, sau đó tập trung vào **ranh giới chuyển hành vi**.

### 3.1. Giá trị biên: dưới, tại, trên ngưỡng

Với một khoảng số nguyên `[min, max]`, tập test phổ biến:

```text
min-1  -> invalid
min    -> valid
min+1  -> valid
max-1  -> valid
max    -> valid
max+1  -> invalid
```

Với `quantity` từ 1 tới 100:

```text
0  invalid; 1 valid; 2 valid
99 valid; 100 valid; 101 invalid
```

Không phải cứ đúng mỗi ngưỡng là đủ. Cần thêm **sai kiểu, null, missing, decimal, overflow** và các quan hệ liên trường.

### 3.2. Dữ liệu string: length không chỉ là số byte

`externalOrderId` chỉ cho ASCII nên length ký tự và UTF-8 bytes trùng nhau trong trường hợp hợp lệ. Nhưng `note` cho Unicode: một emoji có thể chiếm nhiều UTF-8 bytes, và `String.length` trong JavaScript đếm UTF-16 code units. JSON Schema `maxLength` được định nghĩa theo **Unicode code points**; ứng dụng phải dùng phép đếm phù hợp hoặc công bố một giới hạn khác có cơ sở.

Ngoài độ dài cần kiểm:

- Chuỗi rỗng `""`, một ký tự, đúng max, max+1.
- Khoảng trắng đầu/cuối và chỉ khoảng trắng; có trim hay không?
- Tiếng Việt có dấu, emoji, combining marks và Unicode normalization.
- Dấu nháy, backslash, newline, ký tự control sau JSON escaping.
- Mẫu pattern: allowed charset, chữ thường/chữ hoa, `-`/`_`.
- Chuỗi trông giống số có leading zeros.
- Payload byte limit **tách biệt** với character count.

Ví dụ `"a"` lặp 200 lần là **boundary hợp lệ** của `note` theo code-point count; 201 là invalid. Nhưng 200 emoji cũng có thể **hợp lệ theo maxLength** dù chiếm nhiều bytes hơn. Đừng vô tình dùng byte-limit như một maxLength bổ sung không công bố.

### 3.3. Missing, null và empty có phải cùng một trường hợp?

Không. Với `note` optional và nullable:

```json
{"externalOrderId":"shop-1042","customerId":"cus_203","items":[{"sku":"SKU-ABC123","quantity":1}]}
```

```json
{"externalOrderId":"shop-1042","customerId":"cus_203","items":[{"sku":"SKU-ABC123","quantity":1}],"note":null}
```

```json
{"externalOrderId":"shop-1042","customerId":"cus_203","items":[{"sku":"SKU-ABC123","quantity":1}],"note":""}
```

Trong hợp đồng ví dụ, **cả ba dạng đều hợp lệ ở tầng schema**. Tuy nhiên phải định nghĩa business semantics nếu muốn phân biệt “không thay đổi ghi chú”, “xóa ghi chú”, “ghi chú rỗng” trong `PATCH`; đối với `POST` hiện tại, có thể chuẩn hóa missing và null về “không có ghi chú” nhưng không bắt buộc đổi chuỗi rỗng thành null.

Đối với `items` là required và non-null, ba dạng **missing**, `null`, `[]` đều không hợp lệ nhưng vì **lý do khác nhau**. Test phải chỉ ra phân loại và đường dẫn field trong lỗi để tránh “pass vì trả bất kỳ 4xx”.

## 4. Happy path: từ request thành công tới tài nguyên đọc lại được

Một happy-path test vững cần đi xa hơn `status === 201`.

### 4.1. Các khẳng định của `POST /v1/orders`

| Tầng | Assertion |
| --- | --- |
| HTTP | Status `201 Created`, `Content-Type: application/json` |
| Header | `Location` là URI reference chỉ đến order mới, trong phạm vi đã được phép |
| Body | Hợp schema `OrderResponse`; `id` được server cấp; `status=created` |
| Dữ liệu | `externalOrderId`/`items` khớp semantics đầu vào |
| Tính toán | `total.amount = "697000.00"` theo catalog fixture |
| Quyền | Response chỉ chứa field caller được phép xem |
| Tác dụng | Có đúng **một** order mới được tạo |
| Follow-up | `GET` theo `Location` trả `200` và cùng order |
| Idempotency | Retry cùng key và payload trả kết quả theo policy mà **không tạo order thứ hai** |

Việc đo đếm side effect bằng database test fixture hoặc API tra cứu phải có cơ chế cô lập. Không nên viết test trên production với order thật, hoặc dùng chung `externalOrderId` giữa các run khiến test flaky.

### 4.2. Happy path khi đọc đơn

```http
GET /v1/orders/ord_1042 HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_1042",
  "externalOrderId": "shop-1042",
  "status": "created",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "total": {"amount": "697000.00", "currency": "VND"},
  "createdAt": "2026-11-27T10:00:00Z"
}
```

Không nên chỉ assert GET trả `200`. Cần kiểm **ID, types, field required, value, quyền xem order và consistency** theo chính sách được công bố. Nếu hệ thống đọc theo eventual consistency, contract phải nói rõ và test được độ trễ/staleness cho phép thay vì mặc định GET ngay lập tức luôn trả order.

### 4.3. Các happy path hợp lệ khác nhau

Ngay cả request thành công cũng có các biến thể:

- Một item, quantity nhỏ nhất.
- Nhiều item tới giới hạn 20, tổng tiền cao nhưng còn hợp lệ.
- `note` không có, `null`, chuỗi rỗng hoặc Unicode.
- Hai đơn khác nhau của cùng tenant với idempotency key khác nhau.
- Cùng order đọc bằng role có quyền khác nhau, field visibility theo contract.
- Client sử dụng `Accept` và `Content-Type` được công bố; không giả định mọi client có behavior giống nhau.
- Sau retry hợp lệ, provider trả **kết quả lưu** của request ban đầu, không tạo duplicate.

Đừng chỉ có một test cho “happy path tiêu chuẩn”; các trường hợp thành công ở **biên hợp lệ** thường phát hiện nhiều bug nhất.

## 5. Boundary testing theo từng lớp schema

### 5.1. Boundary của array `items`

`items` yêu cầu tối thiểu 1 và tối đa 20 item:

| Số item | Kỳ vọng | Vì sao |
| ---: | --- | --- |
| Missing | Invalid | Required |
| `null` | Invalid | Không phải array |
| 0 | Invalid | Nhỏ hơn `minItems=1` |
| 1 | Valid | Tại min |
| 2 | Valid | Ngay trên min |
| 19 | Valid | Ngay dưới max |
| 20 | Valid | Tại max |
| 21 | Invalid | Lớn hơn max |

Để test 20 item hợp lệ, phải dùng **20 SKU khác nhau, hợp pattern và tồn tại trong catalog test**. Nếu sinh 20 item cùng SKU, request bị lỗi duplicate trước khi chạm boundary của `maxItems`, khiến test không thật sự kiểm giới hạn số phần tử.

### 5.2. Boundary của số lượng `quantity`

```json
{"sku":"SKU-ABC123","quantity":1}
```

```json
{"sku":"SKU-ABC123","quantity":100}
```

đều hợp lệ. Ngược lại `0`, `-1`, `101`, `1.5`, `"1"`, `true` hoặc `null` bị từ chối.

Lưu ý JSON Schema `type: integer` kiểm giá trị số nguyên theo ngữ nghĩa số học; `1.0` là số có giá trị nguyên trong nhiều validator JSON Schema, dù representation lexical có dấu thập phân. **Đừng mặc định mọi validator coi `1.0` là sai**, trừ khi API còn công bố quy tắc lexical/serialization riêng. Test phải phản ánh behavior đã cam kết, không gắn chặt vào một thư viện parser.

### 5.3. Boundary của pattern `sku`

Theo quy tắc minh họa `^SKU-[A-Z0-9]{3,12}$`:

| SKU | Kỳ vọng tại lớp pattern | Ghi chú |
| --- | --- | --- |
| `SKU-ABC` | Valid | Ba ký tự hậu tố, tại min |
| `SKU-ABCDEFGHIJKL` | Valid | Mười hai ký tự hậu tố, tại max |
| `SKU-AB` | Invalid | Hai ký tự hậu tố |
| `SKU-ABCDEFGHIJKLM` | Invalid | Mười ba ký tự hậu tố |
| `SKU-abc` | Invalid | Chữ thường không được phép |
| `SKU-ABC_DEF` | Invalid | Dấu gạch dưới không thuộc hậu tố |
| `ABC-123` | Invalid | Sai prefix |
| `SKU-ABC` có format đúng nhưng không tồn tại | Có thể `422` theo catalog validation | Schema-valid không đồng nghĩa business-valid |

**Tách test pattern và test existence**: dùng SKU được seed hợp lệ cho nhóm pattern, và dùng SKU không tồn tại có pattern hợp lệ cho nhóm business error.

### 5.4. Boundary của mã đơn bên ngoài

`externalOrderId` cho phép 1–64 ASCII ký tự. Cần test:

- Dài 0 → invalid; dài 1 và 64 → valid; dài 65 → invalid.
- Allowed characters `a-z A-Z 0-9 _ -`.
- Khoảng trắng, emoji hoặc dấu tiếng Việt → invalid theo **pattern ví dụ**, dù UTF-8 JSON hoàn toàn hợp lệ.
- Trùng ID trong cùng tenant theo uniqueness policy → `409`, không phải lỗi schema `422`.
- Cùng ID ở tenant khác, có cho phép hay không phải theo scope uniqueness đã công bố.

### 5.5. Boundary của body bytes

Body có thể chứa các chuỗi Unicode ngắn về ký tự nhưng nhiều byte UTF-8. API ví dụ có **decoded body limit 16 KiB**, cần test:

1. JSON request với UTF-8 bytes ngay dưới giới hạn.
2. Đúng 16 KiB nếu implementation định nghĩa giới hạn là **≤16 KiB**.
3. Trên giới hạn một byte.
4. Body không có `Content-Length`, truyền streaming/chunked.
5. Nội dung nén nhỏ nhưng giải nén vượt giới hạn, nếu endpoint cho phép request content coding.
6. JSON vẫn hợp schema nhưng quá body limit; lỗi phải phản ánh **giới hạn được áp**.

Không thể bảo đảm một request **vừa hợp mọi field max length** vừa có decoded body đạt 16 KiB nếu tổng schema vốn chỉ cho ít bytes hơn. Hãy tính khả năng đạt ngưỡng trước: nếu giới hạn không thể chạm bằng bất kỳ request schema-valid nào, test 413 có thể dùng body bị quá giới hạn ngay từ ingress, còn không nên tuyên bố đang test “valid payload trên byte limit”.

## 6. Negative path: lỗi phải được thiết kế chứ không chỉ xuất hiện

Đối với API, yêu cầu không hợp lệ có thể bắt nguồn từ:

- **Giao thức**: method, URI, query/header, media type.
- **Cú pháp**: JSON bị cắt, dấu phẩy dư, byte encoding sai.
- **Schema**: missing, sai type, out of range, unknown property.
- **Nghiệp vụ**: SKU không tồn tại, duplicate SKU, hết hàng, external ID trùng.
- **Xác thực/ủy quyền**: token thiếu/sai, thiếu scope, sai tenant.
- **Trạng thái hệ thống**: xung đột idempotency, concurrency, rate limit, dependency lỗi.

Một test âm tính tốt phải nêu rõ **lỗi kỳ vọng và dữ liệu không được ghi**, thay vì chỉ `assert(status >= 400)`.

### 6.1. Một lỗi Problem Details theo RFC 9457

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_e3c4

{
  "type": "https://api.orders.example/problems/validation-failed",
  "title": "Dữ liệu đơn hàng không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/items/0/quantity",
      "code": "OUT_OF_RANGE",
      "message": "quantity phải từ 1 đến 100"
    }
  ]
}
```

Trong ví dụ, `code` và `errors` là **extension của API**, không phải field bắt buộc của Problem Details. `title` và `message` có thể dịch hoặc chỉnh câu chữ; client nên phân loại theo `type`/`code` đã ổn định và path của field, không so nguyên văn tiếng Việt.

Đối với lỗi malformed JSON không parse được field, API có thể trả `MALFORMED_JSON` mà không có `errors.path`. Không cố tạo đường dẫn JSON Pointer khi chưa parse được nội dung.

### 6.2. Không test lỗi bằng một status duy nhất

| Request | Vì sao lỗi | Kỳ vọng ví dụ |
| --- | --- | --- |
| Body `{"items":[}` | JSON không hợp lệ | `400 MALFORMED_JSON` |
| `items=[]` | Vi phạm `minItems` | `422 VALIDATION_FAILED` |
| `quantity=0` | Vi phạm range | `422 VALIDATION_FAILED` |
| `quantity="2"` | Sai type | `422 VALIDATION_FAILED` |
| `items` có hai cùng SKU | Business invariant | `422 DUPLICATE_SKU` |
| SKU đúng pattern nhưng không tồn tại | Referential business validation | `422 UNKNOWN_SKU` |
| Header `Content-Type: text/plain` cho JSON body | Không hỗ trợ media type | `415 UNSUPPORTED_MEDIA_TYPE` |
| Thiếu bearer token | Không xác thực | `401 UNAUTHORIZED` |
| Token hợp lệ nhưng không có quyền với customer | Không đủ quyền | `403 FORBIDDEN` |
| Cùng external ID đã tồn tại | Xung đột business uniqueness | `409 ORDER_CONFLICT` |
| Idempotency key cũ, payload khác | Xung đột retry key | `409 IDEMPOTENCY_KEY_CONFLICT` |
| Body vượt 16 KiB | Quá giới hạn request size | `413 REQUEST_TOO_LARGE` |

Không phải mọi hệ thống dùng `422` cho các lỗi trên; **bảng này là contract ví dụ**. Điều cần kiểm là phân loại được công bố và nhất quán từ gateway đến application.

### 6.3. Phải xác minh không có side effect khi lỗi

Một request `quantity=0` bị từ chối phải bảo đảm không có order mới, không trừ tồn kho, không ghi payment charge và không phát business event tạo đơn thành công.

**Không thể chỉ dựa vào việc tìm không thấy một record sau một mili giây.** Với hệ thống bất đồng bộ, cần dùng test fixture/outbox/event observer, thời hạn chờ hợp lý và semantics rollback/compensation được công bố. Không khẳng định “không có event” nếu quan sát không đủ khả năng chứng minh.

## 7. Kiểm thử giao thức HTTP và content negotiation

Hợp đồng không chỉ là JSON body. Một request hợp lệ về dữ liệu có thể vẫn **không hợp lệ ở tầng HTTP**.

### 7.1. Method, path và media type

| Trường hợp | Assertion cần có |
| --- | --- |
| `POST /v1/orders` hợp lệ | Status `201`, có `Location` và body theo schema |
| `GET /v1/orders/{id}` hợp lệ | Status `200`; không tạo side effect |
| `PUT` vào path chỉ hỗ trợ `GET` | Nếu server chọn `405 Method Not Allowed`, có header `Allow` phù hợp |
| URI path thiếu `orderId` | Route matching hoặc error policy xử lý rõ, không map nhầm resource |
| `Content-Type: application/json` | Request JSON được parse và validate |
| `Content-Type: text/plain` gửi body JSON | `415` nếu endpoint không hỗ trợ media type này |
| `Accept: application/json` | Server trả representation JSON được công bố |
| `Accept: application/xml` trong API chỉ trả JSON | Có thể `406 Not Acceptable` nếu không có representation phù hợp theo policy |
| `Accept-Encoding: gzip` | Nếu response được gzip thì `Content-Encoding: gzip` và body giải nén hợp lệ |

Không được coi việc server trả bất cứ `4xx` nào là đúng. `405` khác `404`; `415` khác `422`; `406` liên quan response representation, còn `415` liên quan request content. Những khác biệt này ảnh hưởng logic sửa request/retry của consumer.

### 7.2. Kiểm HTTP header theo semantics

`Location` của `201` cần trỏ tới resource đã tạo theo contract; không đơn giản assert header khác rỗng rồi bỏ qua URL. Kiểm URI có đường dẫn hợp lệ, không trỏ nhầm host/tenant, và gọi GET theo đó nếu được phép.

`Content-Type` cần khớp media type, không chỉ chuỗi chứa `json`; `application/problem+json` là loại cho Problem Details. Với response gzip, HTTP stack có thể tự giải nén, test cần biết nó đang kiểm bytes nén hay body sau giải nén.

`Content-Length` có thể vắng mặt khi server truyền streaming. Nếu có, nó cần phù hợp số byte **message content đã content-encode**, không phải `JSON.stringify(obj).length` trong JavaScript. Không viết test yêu cầu `Content-Length` luôn tồn tại nếu hợp đồng không cam kết như vậy.

### 7.3. Header trùng và field không được nhận diện

Đối với header quan trọng như `Authorization`, `Idempotency-Key`, một request có nhiều giá trị hoặc header trùng cần được xử lý theo quy tắc an toàn của HTTP stack/gateway. Một số server hoặc proxy có thể gộp giá trị, và cách gộp không luôn thích hợp cho credential/key. Test phải kiểm **gateway và application nhìn cùng một giá trị đã chuẩn hóa**, không để hai lớp diễn giải khác nhau.

Với JSON có **duplicate property names** như hai khóa `quantity` trong cùng object, nhiều parser dùng “last value wins”, nhưng contract không nên dựa vào hành vi ấy. Có thể chọn chính sách từ chối request có duplicate keys nếu parser hỗ trợ phát hiện. Dù chọn policy nào, phải kiểm end-to-end và không để validator kiểm một giá trị trong khi business layer dùng giá trị khác.

## 8. Kiểm thử xác thực và phân quyền như các đường đi hợp đồng

Một payload đúng schema nhưng thiếu credential **không trở thành request được phép**. Kiểm thử auth không chỉ thuộc security team; nó là phần thiết yếu của contract giữa consumer và provider.

### 8.1. Bảng phân lớp identity

| Danh tính/cảnh huống | Kỳ vọng hợp đồng ví dụ |
| --- | --- |
| Không có `Authorization` khi operation yêu cầu bearer | `401`, challenge phù hợp |
| Token sai chữ ký, hết hạn, sai issuer/audience | `401`; không có dữ liệu/side effect |
| Token hợp lệ nhưng thiếu scope tạo đơn | `403`; không tạo order |
| Token hợp lệ và có scope nhưng không được phép tạo cho `customerId` | `403` hoặc `404` theo chính sách che existence được công bố |
| Token của tenant A đọc order tenant B | Không lộ order; status theo policy, không phân biệt response timing/fields gây lộ không cần thiết |
| Token có quyền với customer/tenant | Request hợp lệ có thể đi tiếp sang validation/business logic |

Không “kiểm thử” bằng cách dùng token thật trong code hoặc lưu token vào báo cáo test. Test environment cần **synthetic identities**, token ngắn hạn, scope rõ và secrets được cấp qua môi trường an toàn.

### 8.2. Thứ tự xử lý và thông tin lỗi

Nếu request vừa **không xác thực** vừa **sai schema**, không nên mặc định phải trả `422`: server có thể trả `401` trước để tránh tiết lộ thông tin validation cho caller chưa có quyền. Tùy kiến trúc, một số lỗi HTTP/message framing có thể được phát hiện trước authentication.

Vì vậy, các test trong cùng một ma trận cần **cố định một điều kiện và thay một biến**:

- Test `quantity=0` dùng token đã xác thực và có quyền.
- Test thiếu token dùng payload hợp lệ.
- Test sai tenant dùng payload hợp lệ và token hợp lệ nhưng khác quyền.

Các test tổ hợp nhiều lỗi dùng để kiểm policy ưu tiên và chống rò rỉ, **không thay** những test đơn biến giúp chẩn đoán nguyên nhân.

### 8.3. Object-level authorization phải được thử sau khi tạo tài nguyên

Một luồng:

1. Dùng tenant A tạo `ord_A`.
2. Dùng token A GET `ord_A` → `200` đúng schema.
3. Dùng token B GET `ord_A` → `403` hoặc `404` theo hợp đồng; **không lộ nội dung**.
4. Dùng token B POST tạo đơn cho customer A → bị từ chối, **không có order**.

Không kiểm lỗ hổng theo cách chỉ thay `orderId` rồi assert “mã trả là 4xx” nếu response body vẫn chứa tên khách hàng hoặc header nhạy cảm. Kiểm **nội dung và observable effects**.

## 9. Test idempotency và retry trên một đường đi thành công

Trong hệ thống tích hợp, network timeout có thể xảy ra **sau khi server đã commit**, nhưng **trước khi client nhận response**. Người gọi cần retry mà không tạo trùng tài nguyên.

Hợp đồng ví dụ cho `POST /v1/orders`:

- `Idempotency-Key` bắt buộc cho request tạo.
- Key thuộc namespace gồm caller/tenant và operation theo policy.
- Server gắn key với **fingerprint của logical request**, không chỉ raw text tùy encoding.
- Cùng key + cùng logical payload trong thời gian retention → trả **kết quả đầu tiên đã lưu**; ví dụ `201`, `Location` và JSON body tương đương.
- Cùng key + payload khác → `409 IDEMPOTENCY_KEY_CONFLICT` và không tạo thêm order.
- Cùng key khi request đầu còn đang chạy → xử lý bằng lock/claim hoặc trả lỗi “in progress” theo hợp đồng riêng, không cho chạy trùng.

### 9.1. Kịch bản retry sau timeout

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant A as Orders API
    participant D as Database
    C->>A: POST /v1/orders, key K, payload P
    A->>D: Claim K, validate, create order
    D-->>A: Commit order O + outcome for K
    Note over A,C: Response bị mất do network timeout
    C->>A: Retry key K, payload P
    A->>D: Lookup result for K
    D-->>A: Original outcome O
    A-->>C: Replay 201 + Location + body của O
```

**Test cần xác nhận số đơn được tạo = 1**, không chỉ hai response có cùng `id`. Với side effect qua outbox/event, cần xác định không có hai sự kiện “order.created” **được xử lý như hai giao dịch độc lập**.

### 9.2. Không nhầm với business uniqueness

Giả sử client dùng một **key khác** nhưng cùng `externalOrderId`:

- Idempotency key mới không còn xác định cùng retry theo key cũ.
- Business rule có thể từ chối `409 ORDER_CONFLICT` để không tạo đơn với external ID trùng trong tenant.
- Đây là **hai chính sách độc lập**: key bảo vệ retry, external ID bảo vệ uniqueness nghiệp vụ.

Test cả hai để tránh lỗi “idempotency pass vì database unique constraint đã chặn”, trong khi key replay thực tế không trả lại kết quả đúng.

### 9.3. Concurrent requests và race

Hai request đồng thời với cùng key có thể tới hai instance khác nhau. Test nên gửi chúng ở thời điểm chồng lấn và kiểm:

- Có tối đa một transaction tạo đơn thành công.
- Một caller nhận kết quả gốc, caller còn lại nhận replay hoặc “in progress” theo policy đã công bố.
- Không lưu trạng thái key chỉ ở bộ nhớ một instance nếu hệ thống cần bảo đảm xuyên node.
- Sau khi request đầu hoàn tất, retry trong retention nhận lại kết quả.

Test race bằng cách chỉ chạy tuần tự không đủ; có thể dùng barrier hoặc injectable delay trong **test environment**, không làm chậm production cố ý.

## 10. Thiết kế dữ liệu kiểm thử: sạch, độc lập và tái lập

### 10.1. Một “golden fixture” có ích nhưng không phải tất cả

Định nghĩa một factory tạo request hợp lệ:

```json
{
  "externalOrderId": "shop-1042",
  "customerId": "cus_203",
  "items": [
    {"sku": "SKU-ABC123", "quantity": 2},
    {"sku": "SKU-DEF456", "quantity": 1}
  ],
  "note": "Giao sau 18 giờ"
}
```

Khi cần test một ràng buộc, nên **clone fixture rồi chỉ thay một giá trị**:

```text
validOrder()
  -> set items[0].quantity = 0
  -> expect 422 VALIDATION_FAILED
  -> expect /items/0/quantity reported
  -> expect no order persisted
```

Nếu cùng lúc đổi quantity, token và SKU thì test không xác định được mình đang kiểm điều kiện nào.

### 10.2. Phân vùng dữ liệu test theo scope

Một môi trường test nên có:

- Tenant A và B, mỗi tenant có customer riêng.
- Catalog item `SKU-ABC123` và `SKU-DEF456` với giá cố định; các SKU khác có thể seed cho maxItems.
- Một SKU có pattern đúng nhưng **không tồn tại**.
- Một order đã tạo, một order ở trạng thái không cho thao tác cụ thể (nếu test state transition).
- Token có scope đầy đủ, thiếu scope, hết hạn và sai audience.
- Một idempotency key chưa dùng, một key đã commit, một key đang xử lý.

Không tái sử dụng một ID chung bất biến cho mọi test trong môi trường song song. Sinh namespace test/run và **dọn tài nguyên sau kiểm thử**, hoặc sử dụng database isolated transaction/schema cho từng case.

### 10.3. Giữ thời gian và random có thể kiểm soát

`createdAt` được tạo bởi server, nên assert:

- Là RFC 3339 date-time hợp lệ và biểu diễn instant mong muốn.
- Nằm trong khoảng quan sát hợp lý theo test clock, thay vì so đúng một chuỗi hardcoded.
- Nếu dùng fake clock trong test, có thể so giá trị cụ thể.

Không assert ID là `ord_1042` khi allocator thực tế sinh ID bất định. Có thể kiểm regex/prefix nếu **ID format được contract cam kết**; nếu ID là opaque, tốt hơn chỉ assert non-empty và reuse từ response.

### 10.4. Negative fixtures không được làm hỏng những test sau

Test xung đột/duplicate/timeout phải có cleanup và uniqueness scope. Nếu một invalid request vô tình tạo order, test không nên chỉ báo fail rồi để order đó khiến case tiếp theo bị `409`. Thiết kế isolation và teardown để **lỗi ở một test không che lỗi ở test khác**.

## 11. Một field có nhiều chiều: chọn tổ hợp test hợp lý

Mỗi field có các chiều: hiện diện/thiếu, null, type, độ dài/khoảng, quyền, quan hệ với field khác, trạng thái resource, concurrency. Nếu chạy **mọi tổ hợp của mọi field** sẽ bùng nổ số test.

### 11.1. Chiến lược thực dụng

1. **Base valid request** cho mỗi operation.
2. **Một biến sai tại một thời điểm** để khoanh vùng validation.
3. **Boundary** ngay dưới/tại/trên mọi giới hạn quan trọng.
4. **Pairwise/interaction tests** cho các cặp có rủi ro: auth × tenant, idempotency key × payload, SKU × quantity, media type × encoding.
5. **State/concurrency tests** cho trạng thái và tranh chấp cùng tài nguyên.
6. **Mutation/negative controls** để đảm bảo test thực sự bắt được bug.
7. **Consumer-specific tests** cho field và mã lỗi mà từng đối tác phụ thuộc.

Không dùng pairwise như một chứng minh mọi combination đã được kiểm; các lỗi 3–4 chiều hoặc security invariants vẫn cần test được chọn theo rủi ro.

### 11.2. Ví dụ một ma trận tương tác nhỏ

| Identity | Request shape | Idempotency | Mục tiêu |
| --- | --- | --- | --- |
| Có quyền tenant A | Valid | Key mới | Happy path |
| Có quyền tenant A | Valid | Replay cùng key | Không tạo trùng |
| Có quyền tenant A | Payload khác | Reuse key | `409`, không tạo thêm |
| Có quyền tenant A | Quantity 0 | Key mới | `422`, không side effect |
| Không có token | Valid | Key mới | `401`, không lộ schema/data |
| Token tenant B | Valid nhưng customer A | Key mới | Không tạo cross-tenant order |
| Token thiếu scope | Valid | Key mới | `403` theo policy |

Một test matrix nên được **gắn với requirement ID**, để khi đổi schema/authorization có thể biết case nào cần cập nhật.

## 12. Assertion tốt: đừng chỉ so HTTP status

### 12.1. Tầng giao thức

```text
assert status === 201
assert content-type matches application/json
assert Location is a valid resource reference
assert error responses have the declared media type
```

### 12.2. Tầng schema

```text
assert body.id is a non-empty string
assert body.status is an allowed enum
assert body.items is an array of valid items
assert body.total.amount is a decimal string
assert body.total.currency === "VND"
assert body.createdAt is a valid RFC 3339 instant
assert no forbidden/internal fields are exposed
```

### 12.3. Tầng nghiệp vụ

```text
assert expected total == 697000 VND using catalog fixture
assert persisted order belongs to authenticated tenant
assert created order is readable through Location
assert invalid request did not create order, charge or event
assert retry same key did not duplicate the operation
```

### 12.4. Tầng lỗi

```text
assert status === 422 for schema-invalid JSON under this contract
assert content-type === application/problem+json
assert body.type identifies validation error
assert body.code === "VALIDATION_FAILED"
assert body.errors includes path "/items/0/quantity"
assert no PII, token, stack trace or internals leaked
```

Nếu API hỗ trợ nhiều ngôn ngữ, không assert `title`/`detail` bằng nguyên văn trừ khi localization contract yêu cầu text cố định. Nếu schema cho phép field tùy chọn, không biến test thành yêu cầu mới bằng cách assert field **luôn hiện diện** chỉ vì một fixture có nó.

### 12.5. Cẩn thận kiểm toán học floating-point

Không cộng tiền bằng floating-point rồi so chuỗi format nếu schema dùng decimal string. Với VND và đơn giá integer trong ví dụ, có thể dùng integer arithmetic hoặc decimal library chính xác, rồi format thành `"697000.00"` theo quy tắc API.

Nếu API hỗ trợ nhiều currency/scale hoặc thuế làm tròn, test cần fixture/business rules của từng trường hợp. Đừng suy “mọi amount có đúng hai chữ số thập phân” nếu contract thực không hứa như vậy.

## 13. Một bộ test mẫu ở mức HTTP client

Ví dụ TypeScript dưới đây dùng Node.js `node:test` và `node:assert/strict`, cùng `fetch` có sẵn trong runtime Node.js phù hợp. Nó là **mẫu thiết kế test**, cần môi trường thử nghiệm, token và fixture riêng; không có kết quả test đã chạy trong bài.

### 13.1. Helpers: gửi request và đọc body

```typescript
import { test } from "node:test";
import assert from "node:assert/strict";
import { randomUUID } from "node:crypto";

const baseUrl = process.env.TEST_API_BASE_URL;
const accessToken = process.env.TEST_ACCESS_TOKEN;

if (!baseUrl || !accessToken) {
  throw new Error("Cần TEST_API_BASE_URL và TEST_ACCESS_TOKEN dành riêng cho test");
}

type OrderCreate = {
  externalOrderId: string;
  customerId: string;
  items: Array<{ sku: string; quantity: number }>;
  note?: string | null;
};

function validOrder(): OrderCreate {
  return {
    externalOrderId: "test-" + randomUUID(),
    customerId: "cus_203", // customer do test fixture quản lý
    items: [
      { sku: "SKU-ABC123", quantity: 2 },
      { sku: "SKU-DEF456", quantity: 1 }
    ],
    note: "Giao sau 18 giờ"
  };
}

async function createOrder(
  payload: unknown,
  key: string = randomUUID()
): Promise<Response> {
  return fetch(new URL("/v1/orders", baseUrl), {
    method: "POST",
    headers: {
      Authorization: "Bearer " + accessToken,
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": key
    },
    body: JSON.stringify(payload),
    redirect: "manual"
  });
}
```

**Ghi chú về isolation:** ví dụ dùng một `cus_203` test fixture được cấp quyền; test environment phải có catalog cố định. Không chạy những request tạo đơn này trên production. Mẫu mới minh họa **cách tổ chức test**, không có teardown hoàn chỉnh.

### 13.2. Happy path: kiểm status, schema sơ bộ và GET theo Location

```typescript
test("POST hợp lệ tạo đúng order và GET được", async () => {
  const input = validOrder();
  const response = await createOrder(input);

  assert.equal(response.status, 201);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^application\/json(?:\s*;|$)/i
  );

  const location = response.headers.get("location");
  assert.ok(location, "201 phải có Location theo contract ví dụ");

  const order = await response.json();
  assert.equal(typeof order.id, "string");
  assert.equal(order.externalOrderId, input.externalOrderId);
  assert.equal(order.status, "created");
  assert.equal(order.total.amount, "697000.00");
  assert.equal(order.total.currency, "VND");
  assert.ok(!("internalCost" in order));

  const readUrl = new URL(location, baseUrl);
  assert.equal(readUrl.origin, new URL(baseUrl).origin);
  const read = await fetch(readUrl, {
    headers: { Authorization: "Bearer " + accessToken }
  });

  assert.equal(read.status, 200);
  const stored = await read.json();
  assert.equal(stored.id, order.id);
  assert.equal(stored.externalOrderId, input.externalOrderId);
});
```

Code này **không thay việc validate toàn bộ response bằng JSON Schema**; nó chỉ nêu vài assertions có giá trị nghiệp vụ. Ngoài ra, `location` có thể là relative reference hoặc absolute URI theo contract. Mẫu kiểm `origin` để tránh test client vô tình theo URL tới host ngoài test environment.

### 13.3. Boundary test: quantity 0 phải bị từ chối

```typescript
test("quantity=0 trả lỗi validation có cấu trúc", async () => {
  const input = validOrder();
  input.items[0].quantity = 0;
  const response = await createOrder(input);

  assert.equal(response.status, 422);
  assert.match(
    response.headers.get("content-type") ?? "",
    /^application\/problem\+json(?:\s*;|$)/i
  );

  const problem = await response.json();
  assert.equal(problem.status, 422);
  assert.equal(problem.code, "VALIDATION_FAILED");
  assert.ok(
    problem.errors.some(
      (error: { path?: string }) => error.path === "/items/0/quantity"
    )
  );
  // Trong test tích hợp đầy đủ: kiểm database/outbox KHÔNG có side effect.
});
```

### 13.4. Idempotency: retry cùng key không tạo order mới

```typescript
test("retry POST cùng key/payload trả cùng outcome", async () => {
  const input = validOrder();
  const key = randomUUID();

  const first = await createOrder(input, key);
  const second = await createOrder(input, key);

  assert.equal(first.status, 201);
  assert.equal(second.status, 201); // policy replay của ví dụ
  const [a, b] = await Promise.all([first.json(), second.json()]);

  assert.equal(a.id, b.id);
  assert.equal(a.externalOrderId, b.externalOrderId);
  assert.equal(
    first.headers.get("location"),
    second.headers.get("location")
  );
  // Cần kiểm số order/business events thực tế = 1 bằng test fixture.
});
```

### 13.5. Hạn chế của bộ ví dụ

- Token/URL/seed data phải thuộc **test environment** và có quyền phù hợp.
- Đường dẫn `Location` cần được kiểm theo policy redirect/host; không tin URL không mong đợi.
- Hàm `createOrder()` luôn tạo một idempotency key mới nếu không truyền key; test retry **phải chủ động truyền cùng key**.
- Mẫu happy path chưa tự chứng minh **tổng số order được tạo**, yêu cầu assertion ở database/outbox hoặc API quản trị test.
- Mẫu chưa kiểm đủ schema, cleanup, timeout, concurrency, negative authorization hoặc mọi trường hợp biên. Các phần tiếp theo đưa ra ma trận tổng quát.

Không lấy đoạn code ít assertions này làm “bộ test production hoàn chỉnh”.

## 14. OpenAPI 3.1: biến các quy tắc thành dữ liệu kiểm thử

Một OpenAPI document giúp team nhìn thấy **method/path, header, request body schema, response schema, HTTP status và security requirements**. Đây là nguồn để sinh một phần test, nhưng không bao trùm mọi invariant nghiệp vụ.

Đặc tả rút gọn nhưng có cấu trúc đầy đủ cho ví dụ:

```yaml
openapi: 3.1.0
info:
  title: Orders Contract Testing Example
  version: "1.0.0"
  description: Hợp đồng mẫu dành cho kiểm thử đường thành công và lỗi.
servers:
  - url: https://api.orders.example
paths:
  /v1/orders:
    post:
      operationId: createOrder
      summary: Tạo một đơn hàng
      description: >
        Cần Idempotency-Key cho mỗi logical create operation.
        Giá sản phẩm do server tra cứu; cùng key và payload có
        thể nhận lại kết quả cũ trong thời gian lưu key.
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
            minLength: 16
            maxLength: 128
            pattern: '^[\x21-\x7E]+$'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/CreateOrderRequest"
      security:
        - ordersOAuth: [orders:write]
      responses:
        "201":
          description: Đơn hàng đã được tạo
          headers:
            Location:
              required: true
              description: URI reference của đơn hàng mới
              schema: {type: string, format: uri-reference}
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "400":
          $ref: "#/components/responses/BadRequest"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "409":
          $ref: "#/components/responses/Conflict"
        "413":
          $ref: "#/components/responses/TooLarge"
        "415":
          $ref: "#/components/responses/UnsupportedMediaType"
        "422":
          $ref: "#/components/responses/ValidationError"
        "429":
          $ref: "#/components/responses/RateLimited"
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Đọc một đơn hàng theo quyền
      parameters:
        - name: orderId
          in: path
          required: true
          schema: {type: string, minLength: 1}
      security:
        - ordersOAuth: [orders:read]
      responses:
        "200":
          description: Trả đơn hàng trong phạm vi được phép
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderResponse"
        "401":
          $ref: "#/components/responses/Unauthorized"
        "403":
          $ref: "#/components/responses/Forbidden"
        "404":
          $ref: "#/components/responses/NotFound"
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
            orders:read: Đọc đơn được phép theo tenant
            orders:write: Tạo đơn được phép theo tenant
  schemas:
    OrderItem:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          pattern: '^SKU-[A-Z0-9]{3,12}$'
        quantity:
          type: integer
          minimum: 1
          maximum: 100
      additionalProperties: false
    CreateOrderRequest:
      type: object
      required: [externalOrderId, customerId, items]
      properties:
        externalOrderId:
          type: string
          minLength: 1
          maxLength: 64
          pattern: '^[A-Za-z0-9_-]{1,64}$'
        customerId: {type: string, minLength: 1}
        items:
          type: array
          minItems: 1
          maxItems: 20
          items:
            $ref: "#/components/schemas/OrderItem"
        note:
          type: [string, "null"]
          maxLength: 200
      additionalProperties: false
    Money:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^(0|[1-9][0-9]*)\.[0-9]{2}$'
        currency: {type: string, enum: [VND]}
      additionalProperties: false
    OrderResponse:
      type: object
      required: [id, externalOrderId, status, items, total, createdAt]
      properties:
        id: {type: string, minLength: 1}
        externalOrderId: {type: string}
        status:
          type: string
          enum: [created, confirmed, cancelled]
        items:
          type: array
          items:
            $ref: "#/components/schemas/OrderItem"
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
        errors:
          type: array
          items:
            type: object
            properties:
              path: {type: string}
              code: {type: string}
              message: {type: string}
      additionalProperties: true
  responses:
    BadRequest:
      description: Request sai cú pháp hoặc tham số đầu vào
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    Unauthorized:
      description: Thiếu hoặc không có thông tin xác thực hợp lệ
      headers:
        WWW-Authenticate:
          description: HTTP authentication challenge
          schema: {type: string}
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    Forbidden:
      description: Không có quyền thực thi hoặc đọc tài nguyên
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    NotFound:
      description: Không tìm thấy tài nguyên trong phạm vi cho phép
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    Conflict:
      description: Xung đột uniqueness hoặc idempotency key
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    TooLarge:
      description: Request content vượt giới hạn
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    UnsupportedMediaType:
      description: Content-Type request không được hỗ trợ
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    ValidationError:
      description: Dữ liệu đúng cú pháp nhưng không hợp schema/business rule
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
    RateLimited:
      description: Vượt giới hạn tốc độ hoặc quota
      headers:
        Retry-After:
          description: Hướng dẫn chờ khi policy có thể cung cấp
          schema: {type: string}
      content:
        application/problem+json:
          schema: {$ref: "#/components/schemas/Problem"}
```

### 14.1. OpenAPI cho biết điều gì, và điều gì không?

Từ đặc tả có thể sinh hoặc kiểm:

- `required`, `type`, `minItems/maxItems`, `minimum/maximum`, `pattern`, `maxLength`.
- Status và media type mà từng operation khai báo.
- `Location` của `201` theo ví dụ; token OAuth với scope ở từng operation.
- Các response lỗi có Problem Details schema chung.
- `additionalProperties: false` từ chối unknown fields.

Nhưng OpenAPI trên **chưa tự biểu đạt/không tự enforce**:

- SKU phải có trong catalog hay không.
- SKU không được lặp theo **mã SKU** (khác với `uniqueItems` so sánh toàn object).
- Tổng tiền được tính từ danh mục giá ở thời điểm nào.
- Tài nguyên thuộc tenant nào và caller có quyền hay không.
- Cách retry, lưu idempotency key, fingerprint, retention và concurrency.
- Giới hạn decoded request body 16 KiB và cách middleware trả `413`.
- Mã `code` cụ thể cho từng lỗi và sự nhất quán giữa gateway/backend.

Những yêu cầu này cần **mô tả bổ sung trong contract và test hành vi**, không “tin rằng validator sẽ tự làm” chỉ vì OpenAPI tồn tại.

### 14.2. Ví dụ không được dùng để suy độ phủ

Một response example có `note` hoặc có hai `items` không chứng minh server chấp nhận `note=null` hay max 20 items. Test designer phải lấy **toàn bộ ràng buộc**, gồm các điều kiện ở boundary và các quy tắc ngoài schema, rồi tạo lớp test tương ứng.

### 14.3. Khi schema và runtime khác nhau

Nếu OpenAPI quy định `quantity.minimum=1` nhưng runtime nhận `quantity=0` và tạo order, **runtime sai hợp đồng**. Nếu server đã sửa để chặn nhưng docs vẫn ghi min=0, **đặc tả sai so với API thực**. Cả hai đều cần xử lý: test phải kiểm phần được công bố và đề xuất chỉnh sửa contract hoặc implementation có quản lý phiên bản.

## 15. Ma trận kiểm thử toàn diện theo rủi ro

Các case dưới đây phân thành **đường thành công, biên hợp lệ, đầu vào sai, giao thức, quyền và độ tin cậy**. Dùng dữ liệu test đã được seed, không tái sử dụng key/ID không kiểm soát giữa các run.

### 15.1. Nhóm happy path và hợp đồng response

| ID | Input/hoàn cảnh | Expected result |
| --- | --- | --- |
| CT-01 | POST hợp lệ với 2 SKU, key mới, token có quyền | `201`, `Location`, response đúng schema và tổng 697000 VND |
| CT-02 | GET order vừa tạo bằng token được phép | `200`, cùng `id`/`externalOrderId`, field required đầy đủ |
| CT-03 | POST với 1 item quantity=1 | `201` và một order, tổng tiền theo fixture |
| CT-04 | POST có `note` omitted | `201`, xử lý đúng optional semantics |
| CT-05 | POST có `note=null` | `201`, không nhầm null thành lỗi required |
| CT-06 | POST có `note=""` | `201` nếu rule cho chuỗi rỗng như ví dụ |
| CT-07 | POST có `note` tiếng Việt/emoji hợp maxLength | `201`, không lỗi UTF-8 hoặc mất ký tự |
| CT-08 | POST 20 SKU khác nhau hợp lệ | `201` hoặc outcome business thành công khi fixture đủ catalog |
| CT-09 | GET order thuộc tenant của caller | `200`, không thêm field nội bộ/PII ngoài quyền |
| CT-10 | Tạo hai order khác nhau, key khác nhau | Có hai order riêng theo business input |
| CT-11 | POST cùng key và payload sau commit | Trả outcome gốc theo replay policy, không thêm order |
| CT-12 | GET response sau deserialize/serialize của SDK | Giá, trạng thái, timestamp vẫn đúng nghĩa |

### 15.2. Nhóm ranh giới và equivalence classes

| ID | Dữ liệu | Expected result |
| --- | --- | --- |
| CT-13 | `items=[]` | `422 VALIDATION_FAILED`, không tạo order |
| CT-14 | `items` có 1 phần tử | Thành công nếu các field khác hợp lệ |
| CT-15 | `items` có 19 phần tử | Thành công nếu catalog/permissions hợp lệ |
| CT-16 | `items` có 20 phần tử | Thành công tại max |
| CT-17 | `items` có 21 phần tử | `422`, báo lỗi maxItems |
| CT-18 | `quantity=0` | `422`, chỉ đúng field path |
| CT-19 | `quantity=1` | Thành công tại min |
| CT-20 | `quantity=2` | Thành công ngay trên min |
| CT-21 | `quantity=99` | Thành công ngay dưới max |
| CT-22 | `quantity=100` | Thành công tại max |
| CT-23 | `quantity=101` | `422`, không lưu order |
| CT-24 | `quantity=-1` | `422`, không âm thầm clamp thành 1 |
| CT-25 | `quantity=1.5` | `422` cho type integer |
| CT-26 | `quantity="1"` | `422`, không ép chuỗi thành số nếu contract không cho phép |
| CT-27 | `externalOrderId=""` | `422` theo minLength |
| CT-28 | `externalOrderId` dài 1 ký tự hợp charset | Thành công nếu không trùng |
| CT-29 | `externalOrderId` dài 64 ký tự hợp charset | Thành công tại max |
| CT-30 | `externalOrderId` dài 65 ký tự | `422` |
| CT-31 | `externalOrderId` có emoji/khoảng trắng | `422` theo pattern |
| CT-32 | SKU với hậu tố 3 ký tự uppercase | Thành công nếu SKU đã seed |
| CT-33 | SKU với hậu tố 12 ký tự uppercase | Thành công nếu SKU đã seed |
| CT-34 | SKU với hậu tố 2 ký tự | `422` theo pattern |
| CT-35 | SKU với hậu tố 13 ký tự | `422` theo pattern |
| CT-36 | SKU lowercase hoặc sai prefix | `422` theo pattern |
| CT-37 | `note` có đúng 200 Unicode code points | Hợp lệ theo maxLength; byte limit được xét riêng |
| CT-38 | `note` có 201 Unicode code points | `422` theo maxLength |
| CT-39 | Decoded body đúng ngưỡng 16 KiB nếu có thể đạt hợp schema | Chấp nhận ở tầng byte limit, các validation khác vẫn áp |
| CT-40 | Decoded body vượt 16 KiB | `413` theo policy, không tiêu hao bộ nhớ không giới hạn |

### 15.3. Nhóm request sai, giao thức và business validation

| ID | Dữ liệu/hoàn cảnh | Expected result |
| --- | --- | --- |
| CT-41 | Body JSON bị cắt hoặc sai cú pháp | `400 MALFORMED_JSON` |
| CT-42 | `items` missing | `422 VALIDATION_FAILED`, field path tương ứng |
| CT-43 | `items=null` | `422` theo type |
| CT-44 | `items` là object thay vì array | `422` theo type |
| CT-45 | `quantity` missing | `422` theo required |
| CT-46 | `quantity=null`/boolean | `422` theo type |
| CT-47 | `customerId` missing | `422` theo required |
| CT-48 | `customerId=""` | `422` theo minLength |
| CT-49 | Unknown field `"internalPrice"` trên request | `422` do closed schema; không dùng để tính tiền |
| CT-50 | Hai item có cùng SKU nhưng quantity khác | `422 DUPLICATE_SKU`, không tự gộp nếu contract không cho phép |
| CT-51 | SKU hợp pattern nhưng không có trong catalog | `422 UNKNOWN_SKU` |
| CT-52 | Duplicate `externalOrderId` trong tenant với key mới | `409 ORDER_CONFLICT` |
| CT-53 | Reuse cùng idempotency key với payload khác | `409 IDEMPOTENCY_KEY_CONFLICT` |
| CT-54 | Thiếu `Idempotency-Key` | `400 INVALID_REQUEST`, không âm thầm tạo đơn |
| CT-55 | Key có độ dài 15/129 ký tự | `400 INVALID_REQUEST` theo header-validation policy của ví dụ |
| CT-56 | `Content-Type: text/plain` khi API chỉ chấp nhận JSON | `415 UNSUPPORTED_MEDIA_TYPE` |
| CT-57 | `Accept: application/xml` khi không hỗ trợ | `406` nếu server chọn content negotiation nghiêm ngặt |
| CT-58 | Dùng method không hỗ trợ cho URI hợp lệ | `405` kèm `Allow` nếu route policy dùng `405` |
| CT-59 | Duplicate JSON key/header nhạy cảm | Bị xử lý theo policy rõ; không validator/business mismatch |
| CT-60 | Body nén nhỏ nhưng decoded vượt hạn mức nếu content coding được hỗ trợ | Bị giới hạn trong decompression pipeline |

### 15.4. Nhóm bảo mật, retry và vận hành

| ID | Hoàn cảnh | Expected result |
| --- | --- | --- |
| CT-61 | Request hợp lệ nhưng không có bearer token | `401`, challenge phù hợp, không tạo order |
| CT-62 | Token expired hoặc sai audience | `401`, không lộ chi tiết token |
| CT-63 | Token hợp lệ nhưng thiếu `orders:write` | `403`, không tạo order |
| CT-64 | Token tenant B tạo đơn cho customer tenant A | Từ chối theo policy, không cross-tenant side effect |
| CT-65 | Token tenant B đọc order tenant A | Không lộ order, status/body theo policy |
| CT-66 | Retry cùng key sau timeout khi first attempt đã commit | Trả outcome gốc, một order và một logical side effect |
| CT-67 | Hai POST đồng thời cùng key và payload | Không tạo hai order, kết quả/retry đúng concurrency policy |
| CT-68 | Hai POST cùng `externalOrderId` nhưng key khác nhau | Business uniqueness quyết định conflict, không tạo trùng |
| CT-69 | `429` rate limit | Lỗi/code phù hợp; `Retry-After` khi policy có cung cấp |
| CT-70 | Gateway trả `401` khác schema backend | Contract test qua gateway phát hiện drift |
| CT-71 | API trả `422` nhưng database vẫn có order | Test side effect báo fail |
| CT-72 | API trả `201` nhưng thiếu `Location` | Test header báo fail |
| CT-73 | API trả `201` nhưng `total.amount` là number | Response schema test báo fail |
| CT-74 | Server trả `200` thay `201` cho POST | Test status báo fail dù body hợp lệ |
| CT-75 | Response chứa `internalCost` hoặc access token | Contract/security test báo fail |
| CT-76 | Thay đổi ràng buộc từ max 20 thành max 10 trên cùng v1 | Compatibility test phát hiện input cũ từng hợp lệ bị từ chối |
| CT-77 | Consumer cũ parse response mới có enum chưa biết | Phát hiện break hoặc fallback an toàn theo contract |
| CT-78 | GET sau POST có eventual consistency được công bố | Test tuân freshness/visibility bound, không giả định read-after-write mạnh |

**Từng dòng là ý tưởng test cần cụ thể hóa**, không phải assertion thực thi sẵn. Các case có điều kiện như `406`, `405`, đồng thời, encoding và consistency phải được cấu hình theo **hợp đồng thực tế** thay vì bắt mọi API làm giống ví dụ.

### 15.5. Đừng đánh đồng số lượng test với độ phủ

Có 78 dòng không chứng minh chất lượng nếu:

- 40 test đều dùng cùng fixture trong khi một field cần Unicode/boundary.
- Các test chỉ assert `status >= 400`.
- Không có test quyền cross-tenant và side effect.
- Mock server luôn trả response từ tài liệu nên không bao giờ kiểm backend thật.
- Các test bị bỏ qua do flaky, không chạy trong CI.

Độ phủ tốt là **yêu cầu trọng yếu có test đúng, lỗi được phát hiện và tín hiệu thất bại đáng tin**.

## 16. Contract tests phía provider và consumer

### 16.1. Provider kiểm gì?

Provider chịu trách nhiệm các cam kết đã công bố:

- Mọi request hợp lệ trong supported contract có thể được xử lý theo semantics.
- Những request sai bị từ chối với lỗi được công bố.
- Response thực tế khớp schema, status và headers.
- Error responses không lộ PII/secret và có code ổn định.
- Retry/concurrency không phá uniqueness, idempotency, consistency.
- Bảo mật thực thi đúng ở gateway và backend.

Provider contract suite cần chạy chống lại **bản server xây dựng/triển khai thực**, không chỉ validate một JSON file độc lập.

### 16.2. Consumer cần gì?

Một đối tác kế toán có thể phụ thuộc vào:

- `201` và `Location` để lấy order ID.
- `total.amount` là decimal string, `currency=VND`.
- `409 IDEMPOTENCY_KEY_CONFLICT` để dừng retry và mở đối soát.
- `429` với `Retry-After` để backoff có giới hạn.

Consumer-driven contract mô tả **những tương tác và kỳ vọng consumer thực sự cần**, giúp provider biết thay đổi nào sẽ phá tích hợp. Nhưng các contract riêng lẻ thường không bao phủ mọi rule provider muốn công bố; provider vẫn cần schema tests, security tests và negative tests toàn diện.

### 16.3. Tương thích giữa các phiên bản

Một thay đổi có thể làm test mới xanh nhưng client cũ hỏng. Ví dụ đổi `total.amount` từ string sang number hoặc siết `items.maxItems` từ 20 xuống 10 trong v1.

CI nên so **OpenAPI cũ/mới**, phân loại breaking candidates, chạy **consumer contracts của version còn hỗ trợ** và test dữ liệu lịch sử. Không nên “sửa test cho xanh” bằng cách xóa case phản ánh hợp đồng đã cam kết mà chưa có kế hoạch migration.

## 17. Property-based và fuzz testing: mở rộng dữ liệu biên có kiểm soát

Các ví dụ thủ công `quantity=0`, `quantity=1`, `quantity=100`, `quantity=101` là cần thiết, nhưng vẫn có thể bỏ sót chuỗi Unicode lạ, số rất lớn, nested data hoặc tương tác nhiều field. **Property-based testing** tạo nhiều input theo rule, còn fuzz testing khám phá dạng dữ liệu bất thường. Chúng bổ sung cho test được thiết kế từ contract, không thay thế việc đọc và hiểu đặc tả.

### 17.1. Sinh dữ liệu hợp lệ rồi kiểm invariant

Ví dụ:

```text
Generator validCreateOrder:
  externalOrderId = ASCII allowed charset, length 1..64, unique per run
  customerId      = seeded customer thuộc caller
  items           = 1..20 distinct catalog SKUs
  quantity        = integer 1..100
  note            = missing / null / Unicode string 0..200 code points
  idempotencyKey  = fresh key, length 16..128

Property:
  mọi input được sinh hợp lệ theo schema + business fixtures
  -> POST trả kết quả theo contract (ví dụ 201)
  -> response khớp schema
  -> total theo catalog và số lượng
  -> đúng một order được tạo
```

Để property “mọi input hợp lệ được chấp nhận” đúng, generator phải tôn trọng **business constraints**: không sinh SKU chưa có hàng, customer không có quyền hoặc external ID đã tồn tại. Nếu môi trường có stock/quota thay đổi, generator phải kiểm soát chúng.

### 17.2. Sinh dữ liệu không hợp lệ theo một rule

```text
Generator invalidQuantity:
  tạo validCreateOrder()
  thay quantity bằng một giá trị thuộc lớp:
    n < 1, n > 100, null, string, boolean, fractional number

Property:
  POST từ chối theo validation contract
  và không có side effect tạo order
```

Điểm mấu chốt là **giữ các field khác hợp lệ**. Nếu generator tạo đồng thời một customer sai quyền, server có thể trả `403` thay vì `422` và property test không còn kiểm điều kiện quantity.

### 17.3. Shrinking giúp biến lỗi ngẫu nhiên thành case cố định

Khi generator tìm một lỗi, ví dụ 20 item với một emoji kết hợp, hai SKU lặp và quantity gần giới hạn, nó nên cố **thu nhỏ input** để ra case tái lập:

```json
{
  "externalOrderId": "a",
  "customerId": "cus_203",
  "items": [{"sku": "SKU-ABC123", "quantity": 101}]
}
```

Sau đó lưu **seed, phiên bản generator, input tối thiểu, server build và expected behavior** để có regression test cố định. Không chỉ lưu “fuzzing đã fail một lần” rồi không thể tái hiện.

### 17.4. Fuzz HTTP/parser ở môi trường cô lập

Các case hữu ích gồm:

- JSON bị cắt, nesting sâu, duplicate keys, kiểu không mong đợi.
- UTF-8/Unicode không hợp lệ theo boundary, escaping lạ.
- Header không hợp format, quá dài, bị lặp; content encoding sai.
- Body nén giải nén thành dữ liệu lớn, cần giới hạn bytes và CPU.
- URI/query được percent-encode bất thường.
- Số item hoặc số trường vượt budget.

Chạy trong **môi trường được phép và có resource limits**, không dùng fuzz test gây tải không kiểm soát lên production hoặc dịch vụ bên thứ ba. Mục tiêu là xác nhận hệ thống **từ chối an toàn**, không tạo side effect, không crash/treo và không làm lộ dữ liệu.

### 17.5. Mutation testing kiểm chất lượng assertion

Một cách đánh giá test suite là cố ý tạo các biến đổi trong môi trường test:

- Bỏ kiểm `minItems`.
- Đổi `quantity.minimum` từ 1 thành 0.
- Thay `201` bằng `200`.
- Bỏ `Location`.
- Đổi `total.amount` từ string thành number.
- Bỏ kiểm tenant khi đọc order.

Nếu suite vẫn xanh, có thể **thiếu test hoặc assertion quá yếu**. Mutation testing giúp kiểm **khả năng phát hiện lỗi** của test; cần kiểm soát mutation ở môi trường thử, không đưa mutant vào release.

## 18. Chạy test ở đâu trong pipeline?

Không phải mọi test đều cần database thật hay gateway thật. Phân tầng hợp lý giúp phản hồi nhanh mà vẫn có bằng chứng tích hợp end-to-end.

```mermaid
flowchart LR
    C["Contract source<br/>OpenAPI + business rules"]
    L["Lint / schema diff<br/>resolve refs + examples"]
    U["Unit & validator tests<br/>boundary partitions"]
    P["Provider tests<br/>HTTP + persistence fixture"]
    G["Gateway tests<br/>auth, headers, limits"]
    D["Consumer contracts<br/>SDK + expected interactions"]
    E["Targeted E2E / concurrency<br/>read-after-write, retries"]
    R["Release gate + report"]
    C --> L --> U --> P --> G --> D --> E --> R
```

Sơ đồ biểu diễn **luồng kiểm soát** gợi ý; trên CI thực tế, nhiều bước có thể chạy song song, và không nhất thiết yêu cầu tất cả consumer E2E ở mỗi commit.

### 18.1. Mức 1 — Kiểm đặc tả tĩnh

- Parse OpenAPI, kiểm `$ref` và cấu trúc Schema Object.
- Xác nhận các response status/media type và security requirements đã được định nghĩa.
- Validate request/response examples.
- So schema version cũ/mới để nhận diện breaking candidates.
- Kiểm quy ước error codes, naming, idempotency và docs của limits.

**Lợi ích:** nhanh, bắt lỗi tài liệu. **Giới hạn:** không bảo đảm server runtime đúng.

### 18.2. Mức 2 — Unit/validation tests

- Điều kiện `minLength`, `maxItems`, `minimum`, `pattern`.
- Normalization Unicode/decimal/timestamp.
- Business validator duplicate SKU, tổng tiền, trạng thái.
- Mapping lỗi validation thành code ổn định.

**Lợi ích:** nhanh, cô lập. **Giới hạn:** không kiểm HTTP gateway, headers hay transaction.

### 18.3. Mức 3 — Provider contract/integration tests

- Gửi HTTP thật tới server test.
- Kiểm status, headers, media type và body theo OpenAPI.
- Seed database/catalog cố định, kiểm side effect/order/outbox.
- Retry idempotency và negative requests.

**Lợi ích:** phát hiện drift implementation. **Giới hạn:** có thể chưa thấy gateway/CDN policy thật.

### 18.4. Mức 4 — Gateway, bảo mật và hành vi phân tán

- Thử request qua đúng ingress/gateway như consumer.
- Test thiếu/sai token, thiếu scope, cross-tenant.
- Test body/header limits, content negotiation, `401`/`429` từ gateway.
- Thử concurrent same-key requests trên nhiều instance khi architecture yêu cầu.
- Thử timeout/connection reset trong test environment có fault injection kiểm soát.

**Lợi ích:** bắt lỗi ở ranh giới hệ thống. **Giới hạn:** tốn setup và có thể chậm/flaky nếu môi trường không ổn định.

### 18.5. Mức 5 — Consumer contracts và release compatibility

- Chạy consumer tests tương thích với provider build mới.
- Bảo đảm các SDK đang hỗ trợ không parse sai field/enum/status.
- Kiểm migration/v1→v2 với dữ liệu cũ theo kế hoạch.
- Tách lỗi do dữ liệu fixture, lỗi hạ tầng và lỗi contract để phản hồi đúng.

Một hệ thống có thể chọn pipeline khác tùy quy mô. Điều phải giữ là **mọi yêu cầu hợp đồng trọng yếu đều có một lớp kiểm thử đủ thẩm quyền để xác nhận**, và **đường kiểm thử thực tế được chạy trước release**.

## 19. Những điểm làm test xanh giả hoặc thất bại giả

### 19.1. Test chỉ kiểm status, không kiểm body

Sai:

```typescript
assert.ok(response.status < 500);
```

Một `400`, `403` hay `422` đều qua test này, dù happy path cần `201`. Ngay cả `assert.equal(status, 201)` cũng chưa kiểm `Location`/schema/side effect.

Nên: assert **status chính xác**, media type, headers quan trọng, schema, business value và state.

### 19.2. Hardcode dynamic ID và thời gian

Assert `id === "ord_1042"` làm test fail khi ID mới được sinh đúng. Assert `createdAt === "2026-11-27T10:00:00Z"` sẽ fail trong môi trường có clock thật.

Nên: assert định dạng/quan hệ, hoặc dùng **fake clock và deterministic ID generator** khi thực sự cần so giá trị cố định.

### 19.3. Sai mục tiêu do request mang nhiều lỗi

Test `quantity=0` nhưng token đã expired → server trả `401`. Nếu assertion là “bất kỳ 4xx” sẽ pass, nhưng quantity validator chưa được chạm tới.

Nên: dùng identity có quyền và valid fixture, thay một field.

### 19.4. Test chỉ mock server phản hồi theo schema

Mock provider sinh `201` và body hợp schema, nhưng server thật có thể trả `200` hoặc không thực thi idempotency. Mock hữu ích cho consumer development, nhưng phải có **provider verification** và test với runtime thực.

### 19.5. Dữ liệu test thay đổi theo thời gian

SKU có thể hết hàng, customer bị xóa, token hết hạn, feature flag khác nhau. Test fail không phải do contract change, dẫn tới team bỏ qua test.

Nên: seed data cô lập, token test có vòng đời được quản lý, kiểm clock, trạng thái/fixtures trong log **không chứa secret**.

### 19.6. Test không bảo vệ transaction

Server tạo order rồi mới validate `quantity`, phát `422` nhưng vẫn commit order hoặc event. Test status+schema pass nhưng hệ thống đã có side effect.

Nên: thứ tự validate trước commit, transaction/outbox phù hợp, assertion số record/event và trạng thái sau lỗi.

### 19.7. Dùng `assert.deepEqual` toàn body dù contract không yêu cầu

Một field optional được bổ sung hợp lệ có thể khiến deep equality fail và tạo áp lực “không được tiến hóa API”. Ngược lại, assert chỉ một vài field có thể bỏ sót phá vỡ schema.

Nên: **schema validation cho toàn response** cộng assertion chính xác trên field/semantics consumer phụ thuộc; kiểm unknown fields theo chính sách mở/đóng của contract.

### 19.8. Thông điệp lỗi được so nguyên văn

`detail` được dịch từ tiếng Việt sang tiếng Anh làm test fail dù `type`, `code` và status không đổi. Nếu contract không hứa text cố định, test theo mã ổn định và payload shape.

### 19.9. Kiểm performance bằng ngưỡng không có profile

Test `response < 100 ms` chạy trên CI shared runner có thể flaky. Nếu latency là yêu cầu, cần xác định dataset, concurrency, percentile/window và môi trường; **performance tests** là một nhóm khác và không nên khiến contract suite chức năng phụ thuộc vào nhiễu scheduler vô hạn.

### 19.10. Không có negative control

Một suite luôn xanh dù provider bỏ `Location` hoặc ngừng chặn cross-tenant **không có giá trị bảo vệ**. Mutation tests, chạy thử fixture cố ý sai và review assertions giúp xác định suite có phát hiện được lỗi thật không.

## 20. Tiêu chí chấp nhận dạng Given–When–Then

Những tiêu chí sau áp vào contract mẫu ở phần 2; khi dùng cho dự án khác, thay URI/status/rules bằng hợp đồng được phê duyệt.

```text
AC-CT-01 — Đường thành công tạo đơn
Given catalog cố định: SKU-ABC123=299000 VND và SKU-DEF456=99000 VND
And   caller đã xác thực, có quyền với customer và có orders:write
When  caller POST đơn 2 x SKU-ABC123 và 1 x SKU-DEF456 với key mới
Then  status là 201 Created
And   Content-Type là application/json
And   Location trỏ tới order mới
And   response có total.amount="697000.00" và currency="VND"
And   đúng một order được commit, không có field nội bộ bị lộ

AC-CT-02 — Dữ liệu tại min và max hợp lệ
Given request khác đều hợp lệ và catalog có SKU tương ứng
When  quantity lần lượt là 1 và 100
Then  mỗi request được xử lý theo luồng thành công
And   tổng tiền và số lượng lưu đúng
And   không tự clamp hoặc đổi kiểu số

AC-CT-03 — Dữ liệu ngay ngoài biên bị chặn
Given caller được xác thực và có quyền
When  quantity bằng 0 hoặc 101 trong hai request độc lập
Then  mỗi response có status 422 và code VALIDATION_FAILED
And   lỗi chỉ rõ field /items/0/quantity
And   không có order hoặc business event tạo đơn thành công

AC-CT-04 — Phân biệt missing/null/empty theo schema
Given note là optional, nullable và chuỗi có thể dài 0..200 code points
When  caller gửi note missing, note=null và note="" trong ba request
Then  cả ba trường hợp qua schema validation
And   response và lưu trữ tuân business semantics đã công bố
And   các field required khác vẫn bắt buộc hiện diện

AC-CT-05 — Yêu cầu JSON không hợp lệ
Given caller có quyền nhưng gửi body JSON sai cú pháp
When  POST được thực thi
Then  server trả 400 và code MALFORMED_JSON
And   body Problem Details không lộ stack trace/token
And   không có side effect tạo order

AC-CT-06 — Đúng media type và giới hạn body
Given API chỉ chấp nhận application/json và max decoded body 16 KiB
When  client gửi text/plain hoặc decoded body vượt limit
Then  phản hồi tương ứng với 415 hoặc 413 theo nguyên nhân
And   server không đọc/giải nén đến mức không kiểm soát
And   không tạo đơn từ request không hợp lệ

AC-CT-07 — Retry sau timeout
Given attempt đầu với key K và payload P đã commit order O
And   client không nhận được response vì network timeout
When  client retry đúng key K và payload P trong retention window
Then  API trả outcome của O theo replay policy
And   không commit order mới
And   không có duplicate logical side effect

AC-CT-08 — Idempotency key bị dùng sai
Given key K đã gắn với payload P thành công
When  caller gửi cùng key K với payload Q có fingerprint khác
Then  API trả 409 IDEMPOTENCY_KEY_CONFLICT
And   không tạo hoặc thay đổi order do request Q
And   kết quả gốc của K vẫn được giữ theo policy

AC-CT-09 — Phân quyền theo tenant
Given tenant A có order O và tenant B có credential hợp lệ
When  tenant B đọc O hoặc tạo order cho customer tenant A
Then  API từ chối hoặc che resource theo policy đã công bố
And   không lộ dữ liệu của tenant A
And   không có cross-tenant write

AC-CT-10 — Response schema phải ổn định
Given hợp đồng OrderResponse có total.amount kiểu string
When  provider trả 201 hoặc 200 cho order
Then  body pass JSON Schema đã công bố
And   amount không đổi sang JSON number
And   trường required, status enum và createdAt format đúng

AC-CT-11 — Data size và Unicode boundaries
Given note cho phép tối đa 200 Unicode code points
When  note có đúng 200 code points và tổng body không vượt 16 KiB
Then  request hợp lệ ở lớp note.maxLength
When  note có 201 code points
Then  request bị từ chối bởi validation rule theo contract

AC-CT-12 — Phát hành không làm hỏng consumer cũ
Given v1 còn được hỗ trợ và consumer dựa vào response schema v1
When  provider thay đổi schema/validation trong release mới
Then  contract diff đánh dấu các thay đổi có rủi ro
And   provider và consumer contract tests của v1 vẫn đạt
And   nếu có breaking change thì cần version/migration được phê duyệt
```

## 21. Bài tập tình huống và hướng giải

### Tình huống A — “POST trả 201 là đủ”

Người viết test chỉ assert `response.status === 201` rồi kết luận create order đã thành công.

**Hướng giải:** Kiểm `Location`, schema body, ID/status, tổng tiền theo catalog, GET theo Location và đúng một side effect. `201` mà order không tồn tại hoặc total sai vẫn là sai hợp đồng.

### Tình huống B — “Quantity 0 bị reject, mọi biên đã ổn”

Team có một test `quantity=0` → `422`; chưa từng thử `1`, `100`, `101`.

**Hướng giải:** Dùng boundary value analysis: 0 invalid, 1 valid, 2 valid, 99 valid, 100 valid, 101 invalid; bổ sung wrong type/null/missing. Một test out-of-range chưa chứng minh ngưỡng trên/min đúng.

### Tình huống C — “Mọi 4xx đều là invalid request pass”

Test gửi `quantity=0` nhưng token test đã hết hạn, server trả `401`; suite báo pass vì code nằm trong 400–499.

**Hướng giải:** Test quantity cần token hợp lệ với quyền đủ; assert đúng `422 VALIDATION_FAILED` và field path. Test expired token riêng với payload hợp lệ và kỳ vọng `401`.

### Tình huống D — “Dữ liệu bị ghi dù response 422”

API tạo record và phát event, rồi mới kiểm quantity nên trả `422` sau khi commit.

**Hướng giải:** Bổ sung assertion không có order/outbox event và kiểm transaction boundary. Sửa thứ tự validation/commit hoặc compensation theo kiến trúc; test HTTP status không đủ.

### Tình huống E — “20 item test lại lỗi duplicate SKU”

Muốn test `maxItems=20`, generator tạo 20 bản ghi `SKU-ABC123` giống nhau; server reject `DUPLICATE_SKU`.

**Hướng giải:** Test maxItems phải dùng 20 SKU **khác nhau**, có trong catalog fixture. Kiểm duplicate SKU thành case khác; không nhầm lỗi domain thành lỗi maxItems.

### Tình huống F — “Unicode maxLength đo bằng UTF-16”

Client JavaScript dùng `note.length`, một số emoji tính 2 code units và bị reject sớm so với JSON Schema maxLength.

**Hướng giải:** Xác định contract đếm Unicode code points, kiểm bằng phương pháp phù hợp như `Array.from(note).length` cho số code points và test emoji/combining marks. Giới hạn byte của body được áp riêng.

### Tình huống G — “Một key, hai payload vẫn tạo hai đơn”

Client retry nhưng đổi số lượng từ 1 sang 2 trong khi dùng lại idempotency key cũ; API vẫn tạo order mới.

**Hướng giải:** Key phải ràng buộc với fingerprint request và scope. Theo ví dụ, trả `409 IDEMPOTENCY_KEY_CONFLICT`; không có side effect mới. Test cả retry cùng payload và retry khác payload.

### Tình huống H — “Hai instance xử lý cùng key”

Hai `POST` với cùng key được gửi đồng thời tới hai instance; test tuần tự trước đó luôn xanh.

**Hướng giải:** Dùng concurrency test với barrier trong môi trường thử, kiểm atomic claim/transaction/idempotency store dùng chung và số order cuối cùng bằng 1. Server có thể trả in-progress hoặc replay theo contract.

### Tình huống I — “Schema đúng nhưng vẫn đọc được tenant khác”

`GET /orders/{id}` trả `200` và đúng `OrderResponse` cho cả token tenant A và tenant B.

**Hướng giải:** Đó là lỗi phân quyền cấp object. Test GET chéo tenant, kiểm status/response không lộ order và kiểm authz tại backend/gateway; schema validation không thể thay security test.

### Tình huống J — “Thêm field thì deepEqual fail”

Server thêm optional field mới theo hợp đồng mở; test deep-equal nguyên JSON với fixture cũ fail.

**Hướng giải:** Validate schema theo policy unknown fields, assert các field consumer phụ thuộc. Nếu v1 closed schema thì field mới cũng có thể breaking; không tự bỏ test mà phải kiểm contract cũ.

### Tình huống K — “Body lớn nhưng test vẫn qua vì không đo bytes”

Test chỉ đếm `note` có 200 ký tự, không thử UTF-8 bytes sau serialize và decoded request limit.

**Hướng giải:** Phân biệt code points và body bytes, test `maxLength` và 16 KiB limit riêng. Nếu body threshold không thể chạm bằng request schema-valid, ghi rõ giới hạn và thiết kế phép thử ingress phù hợp.

### Tình huống L — “SDK mới xanh, SDK cũ crash”

Provider đổi `total.amount` từ `string` sang `number`, cập nhật OpenAPI và test mới; consumer SDK cũ vẫn parse theo string.

**Hướng giải:** Đây là ứng viên breaking change. So schema version, chạy consumer contract của version đang hỗ trợ và thực hiện migration/versioning thay vì sửa hết test để hợp code mới.

### Tình huống M — “Gateway trả HTML khi unauthorized”

Ứng dụng luôn trả Problem Details, nhưng gateway trả trang HTML cho `401`; unit tests trong service đều xanh.

**Hướng giải:** Chạy provider contract test qua đúng ingress/gateway, kiểm media type/header/challenge. Chuẩn hóa lỗi gateway hoặc cập nhật contract có chủ đích; test service alone không bao phủ thực tế client nhận.

### Tình huống N — “Số đo CI khiến test lúc xanh lúc đỏ”

Suite fail ngẫu nhiên vì assert mọi response dưới 100 ms trên shared runner.

**Hướng giải:** Chuyển yêu cầu hiệu năng sang load/performance test có dataset, concurrency, percentile và môi trường ổn định; contract suite chức năng vẫn assert hành vi xác định, còn timeout/retry được kiểm bằng fault injection có kiểm soát.

## 22. Đánh giá chất lượng test suite bằng bằng chứng

Một bộ kiểm thử tốt cần chứng minh rằng nó **đủ đại diện cho hợp đồng**, **bắt được lỗi có ý nghĩa** và **cho kết quả có thể tin**. Không nên đánh giá chỉ bằng con số số lượng test, số dòng code hoặc code coverage.

### 22.1. Lập bảng truy vết requirement → test → bằng chứng

| Requirement ID | Cam kết | Test IDs | Bằng chứng chạy cần giữ |
| --- | --- | --- | --- |
| ORD-CREATE-01 | POST hợp lệ tạo order và trả `201/Location` | CT-01, CT-02, CT-72 | HTTP trace đã redacted, ID order test và state |
| ORD-ITEMS-01 | `items` có 1–20 SKU duy nhất | CT-13–17, CT-50 | Kết quả validation và không side effect |
| ORD-QTY-01 | `quantity` integer 1–100 | CT-18–26 | Status/code/path, state sau request |
| ORD-SKU-01 | SKU theo pattern và tồn tại trong catalog | CT-32–36, CT-51 | Fixtures, errors đúng loại |
| ORD-NOTE-01 | `note` optional/null/string ≤200 code points | CT-04–07, CT-37–38 | Unicode inputs, schema results |
| ORD-AUTH-01 | Chỉ caller được phép mới tạo/đọc đơn | CT-61–65 | Principal/scope/tenant (không lộ token) |
| ORD-IDEMP-01 | Retry cùng key không tạo duplicate | CT-11, CT-53, CT-66–68 | Outcome cũ, transaction/event counts |
| ORD-ERROR-01 | Lỗi đúng status, Problem Details và code | CT-41–60, CT-70–71 | Header/body đã redacted và side effect |
| ORD-COMPAT-01 | V1 còn tương thích với consumer được hỗ trợ | CT-76–78 | Schema diff, consumer contracts, migration decision |

Đây là **ma trận truy vết minh họa**, không phải kết quả đã thực thi. Việc map test IDs vào requirement cần được **bảo trì** mỗi khi contract thay đổi; không để “requirement có ID” nhưng không còn test chạy hoặc test đã bị skip.

### 22.2. Chất lượng assertion

Mỗi test cần trả lời:

1. **Điều kiện ban đầu có đúng không?** Token, tenant, fixture, catalog, stock, key state.
2. **Request có đúng một biến thay đổi như chủ đích không?**
3. **Expected result có cụ thể không?** Exact status, media type, error code, path.
4. **Response có được validate theo schema và semantics không?**
5. **Có quan sát side effect đúng mức không?**
6. **Nếu test fail, log/trace có đủ để chẩn đoán mà không lộ secret không?**

Một test âm tính trả đúng `422` nhưng không assert `code` và `errors.path` có thể bỏ sót trường hợp **bị reject vì nguyên nhân khác**. Một test dương tính có status `201` nhưng không đọc lại tài nguyên có thể bỏ sót lỗi commit.

### 22.3. Tỷ lệ flaky và khả năng chẩn đoán

Một contract suite nếu lúc xanh lúc đỏ vì network test không ổn định sẽ bị đội phát triển mất niềm tin. Cần ghi:

- Test ID, operation, build version, contract version, fixture/seed, environment.
- Request ID/trace ID để đối chiếu backend, **không ghi Authorization token hoặc payload PII**.
- Kết quả expected/actual có redaction phù hợp.
- Lỗi do setup/fixture, lỗi hạ tầng, lỗi product behavior được phân loại.
- Mọi test bị skip/quarantine có owner, nguyên nhân và kế hoạch khắc phục.

Không “fix flaky” bằng cách thêm `sleep` cố định dài hơn mọi nơi. Ưu tiên **deterministic setup, fake clock, polling có deadline rõ khi eventually consistent, barrier cho concurrency và resource isolation**.

### 22.4. Release gate và ngoại lệ

Một chính sách phát hành có thể gồm:

| Điều kiện | Hành động |
| --- | --- |
| OpenAPI invalid hoặc `$ref` không resolve | Chặn phát hành |
| Breaking contract change với phiên bản còn hỗ trợ | Chặn hoặc yêu cầu migration/approval |
| Happy path `201` trả sai body/header | Chặn |
| Security cross-tenant fail | Chặn, xử lý như lỗi bảo mật |
| Negative request tạo side effect | Chặn, điều tra transaction/idempotency |
| Contract test flaky do hạ tầng | Điều tra, sửa hạ tầng; không coi kết quả xanh là bằng chứng chắc chắn |
| Performance regression theo SLO đã chốt | Theo performance gate riêng với profile/tải phù hợp |

Những ngưỡng và cơ chế ngoại lệ phải do dự án quản trị; bài không áp một chuẩn release policy cho mọi tổ chức. Nhưng **không được coi hợp đồng đã kiểm chứng nếu những test cốt lõi chỉ bị skip**.

## 23. Checklist trước khi công bố API

1. **Nguồn hợp đồng:** OpenAPI/spec và hành vi nghiệp vụ có version, chủ sở hữu, review?
2. **Operation:** method, URI, query, headers, media type và status đã rõ?
3. **Happy path:** có ít nhất một kịch bản thành công đúng đại diện cho mỗi operation?
4. **Response:** status chính xác, `Location`/headers, body schema và business values đều được kiểm?
5. **Side effect:** sau thành công có đúng tài nguyên/giao dịch được tạo hoặc thay đổi?
6. **Phân lớp input:** mỗi field quan trọng đã có equivalence classes hợp lệ/không hợp lệ?
7. **Biên số:** min−1/min/min+1, max−1/max/max+1 cho integer hoặc các khoảng phù hợp?
8. **Biên mảng:** missing/null/empty, min, max và max+1 được thử?
9. **Biên string:** rỗng, Unicode, pattern, escaping, min/max và limit bytes được tách rõ?
10. **Nullability:** phân biệt missing, `null`, `""`, `[]` và default runtime?
11. **Sai kiểu:** string/number/boolean/object/array/null không bị tự ép ngoài contract?
12. **Business rules:** duplicate SKU, SKU không tồn tại, uniqueness, tồn kho và trạng thái được kiểm?
13. **HTTP negatives:** malformed JSON, `Content-Type` sai, `Accept` không hỗ trợ, method sai?
14. **Error contract:** chính xác status, media type, `type/code` và field path, không dựa vào message text?
15. **Không side effect khi lỗi:** database, outbox, event và payment đều có assertion theo policy?
16. **Authentication:** missing/invalid/expired/audience token có test qua gateway thực?
17. **Authorization:** thiếu scope, sai customer/tenant, field-level và object-level đều được kiểm?
18. **Idempotency:** retry cùng key/payload, key khác payload, concurrency và retention được kiểm?
19. **Consistency:** GET sau POST tuân đúng strong/eventual consistency được công bố?
20. **Giới hạn:** body bytes, decompression, số item, tốc độ/`429` và quota được enforce đúng?
21. **Security hygiene:** test credentials dùng môi trường riêng; không lộ token, PII hay stack trace?
22. **Fixtures:** dữ liệu seed, token, clock, catalog và uniqueness namespace độc lập, tái lập?
23. **Schema tests:** request và response validate theo OpenAPI/JSON Schema đúng version?
24. **Consumer tests:** SDK/đối tác còn hỗ trợ được kiểm trước breaking changes?
25. **CI:** lint/spec diff, provider/consumer verification và security tests được chạy trong release pipeline?
26. **Tính phát hiện lỗi:** suite có bắt được mutation làm sai min/max, type, status hoặc quyền?
27. **Flakiness:** test bị skip hoặc không ổn định có owner và kế hoạch xử lý?
28. **Traceability:** requirement quan trọng có test ID, kết quả và bằng chứng không nhạy cảm?
29. **Observability:** failure report đủ để chẩn đoán nhưng không log secret/PII?
30. **Quyết định phát hành:** các thay đổi contract có owner, compatibility review và điều kiện rollout/rollback rõ?

## Ghi nhớ

**Kiểm thử hợp đồng API không dừng ở “gọi request hợp lệ thấy 200/201”.** Đường đi thành công cần kiểm từ HTTP status, headers, response schema đến **kết quả nghiệp vụ và side effect**; dữ liệu biên cần dùng **equivalence classes và boundary values**; yêu cầu không hợp lệ cần bị từ chối bằng **mã lỗi ổn định, thông tin an toàn và không có side effect ngoài ý muốn**.

Hãy bắt đầu từ một **hợp đồng có quy tắc rõ**, thiết kế fixture hợp lệ làm nền rồi thay từng biến để kiểm min/max, missing/null, type, Unicode, media type, quyền tenant và idempotency. Dùng OpenAPI/schema tests để giữ đúng hình dạng dữ liệu; dùng provider/consumer contracts và kiểm thử qua gateway để xác nhận **hệ thống thật** thực thi đúng cam kết. Sau cùng, liên kết requirement với test ID và release gate để bảo đảm khi API thay đổi, những tích hợp còn được hỗ trợ **không âm thầm hỏng, không mất dữ liệu và không tạo giao dịch trùng**.
