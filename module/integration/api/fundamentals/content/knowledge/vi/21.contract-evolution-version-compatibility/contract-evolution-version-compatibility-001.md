# Phân biệt tương thích cú pháp, tương thích ngữ nghĩa và tương thích hành vi

Một API đơn hàng đang trả:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_2048",
  "totalAmount": 250000,
  "currency": "VND",
  "status": "confirmed"
}
```

Ở phiên bản mới, JSON vẫn có đủ các trường và kiểu dữ liệu như cũ. Nhưng nhóm triển khai thay đổi cách hiểu `totalAmount` từ **số tiền phải thanh toán** thành **số tiền trước chiết khấu**, hoặc tự động thay trạng thái `confirmed` thành `paid` ngay sau khi tạo đơn. Client cũ vẫn parse JSON thành công, không báo lỗi schema, song hóa đơn hiển thị sai hoặc luồng thanh toán bị kích hoạt nhầm. **Đây là lỗi tương thích ngữ nghĩa hoặc hành vi dù cú pháp không đổi.**

Ngược lại, API bổ sung trường `"displayLabel"` vào response. Thay đổi này nhìn như hoàn toàn vô hại, nhưng một client cấu hình JSON decoder từ chối trường không biết có thể đột ngột ngừng hoạt động. **Một thay đổi cộng thêm cũng chưa chắc tương thích cú pháp với mọi consumer.**

Để thiết kế API như một **hợp đồng giao tiếp giữa các hệ thống**, cần phân biệt ba lớp tương thích:

1. **Tương thích cú pháp (syntactic compatibility):** dữ liệu, request và response có còn phù hợp **định dạng và cấu trúc** mà hai bên có thể đọc/kiểm tra không?
2. **Tương thích ngữ nghĩa (semantic compatibility):** các trường, giá trị, sự kiện, điều kiện và quy tắc nghiệp vụ có còn **mang cùng ý nghĩa** mà consumer đã dựa vào không?
3. **Tương thích hành vi (behavioral compatibility):** cùng một chuỗi tương tác có còn dẫn tới **kết quả, side effect, lỗi, thời điểm và tính chất vận hành** mà consumer đã được hứa không?

Bài nằm trong chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** của module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng thiết kế API từ request-response, trao đổi dữ liệu và HTTP tới lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Vì vậy, tương thích ở đây không dừng tại OpenAPI hay JSON Schema mà bao gồm **toàn bộ hợp đồng mà client có thể quan sát và phụ thuộc**.

Các URI, phiên bản, số tiền, quy tắc và dịch vụ dưới đây là ví dụ học tập. Quyết định một thay đổi có tương thích trong hệ thống thật phải dựa trên **hợp đồng đã công bố, consumer thực tế và các tình huống sử dụng được hỗ trợ**.

Sau bài học, bạn có thể:

- Phân loại thay đổi theo ba lớp **cú pháp – ngữ nghĩa – hành vi**, không chỉ theo schema diff.
- Đánh giá chiều tương thích giữa **server mới và client cũ**, hoặc client mới và server cũ.
- Nhận diện breaking changes ẩn trong đơn vị tiền, ý nghĩa enum, default, null, lỗi HTTP, pagination, idempotency và phân quyền.
- Thiết kế test và quy trình rollout giúp API phát triển mà vẫn bảo vệ các tích hợp hiện có.
- Quyết định khi nào có thể mở rộng cùng version, khi nào cần giai đoạn chuyển tiếp hoặc version mới.

## 1. Tương thích là một quan hệ giữa hai hệ thống, không phải nhãn trên một file

Một bản OpenAPI có thể hợp lệ, một response có thể là JSON đúng chuẩn, và một bộ unit tests của server có thể xanh, nhưng client cũ vẫn hỏng khi chạy với server mới. Lý do: **“hợp lệ” khác “tương thích”**.

Hãy tách ba câu hỏi:

| Câu hỏi | Phép kiểm tra sơ bộ | Ví dụ thất bại |
|---|---|---|
| **Cú pháp** — có đọc được không? | JSON parser, OpenAPI/JSON Schema, decoder, type validator | `totalAmount` đổi từ number sang object |
| **Ngữ nghĩa** — có hiểu đúng không? | Định nghĩa field, đơn vị, invariant, business examples | `totalAmount` vẫn number nhưng từ tổng thanh toán thành tổng trước giảm giá |
| **Hành vi** — dùng như trước được không? | Integration/contract tests theo chuỗi HTTP và side effects | POST trước trả 201 tạo xong, nay 202 nhưng client tưởng đã tạo xong |

**Không nên coi ba lớp là hoàn toàn tách rời.** Một thay đổi có thể phá nhiều lớp. Chuyển `totalAmount` thành string là cú pháp, nhưng nếu đồng thời đổi đơn vị thì còn là ngữ nghĩa. Đổi response từ 201 sang 202 là hành vi HTTP và có thể đi kèm thay đổi schema.

### Ví dụ chỉ nhìn schema sẽ bỏ sót

```json
{"totalAmount":250000,"currency":"VND"}
```

Hai phiên bản cùng parse hợp lệ với:

```json
{
  "type":"object",
  "required":["totalAmount","currency"],
  "properties":{
    "totalAmount":{"type":"integer"},
    "currency":{"type":"string"}
  }
}
```

Nhưng ở v1, `totalAmount` là **số tiền cuối cùng phải thu**; ở v2 là **giá niêm yết trước giảm giá**. Schema không thể tự phát hiện đổi nghĩa này.

## 2. Một mô hình ba vòng kiểm tra hợp đồng

```mermaid
flowchart TD
  A["API thay đổi"] --> B{"Cú pháp còn được đọc<br/>và validate đúng?"}
  B -->|Không| C["Breaking về cấu trúc/format"]
  B -->|Có| D{"Ý nghĩa field, enum,<br/>đơn vị, invariant còn giữ?"}
  D -->|Không| E["Breaking về ngữ nghĩa"]
  D -->|Có| F{"Chuỗi tương tác, lỗi,<br/>side effect, timing còn giữ?"}
  F -->|Không| G["Breaking về hành vi"]
  F -->|Có| H["Ứng viên tương thích"]
  H --> I["Kiểm chứng consumer thực tế,<br/>contract tests và rollout"]
```

Sơ đồ giúp nhớ thứ tự phân tích, **không phải thuật toán chứng minh tương thích tuyệt đối**. Một thay đổi được đánh giá là an toàn khi nó phù hợp với **tập consumer, dữ liệu và hành vi được hỗ trợ** trong phạm vi xác định.

### Ba câu hỏi ở mỗi lần review

- Client cũ có **nhận và giải mã** message mới mà không lỗi?
- Giải mã thành công rồi, client cũ có **diễn giải đúng** dữ liệu theo mục đích nghiệp vụ?
- Client cũ gọi API theo **trình tự trước đây** có còn đạt cùng kết quả/được xử lý lỗi theo cách đã công bố?

Nếu chỉ trả lời câu đầu, vẫn còn hai lớp rủi ro lớn.

## 3. Phân biệt chiều tương thích: ai mới, ai cũ?

Hai thuật ngữ *backward compatibility* và *forward compatibility* dễ gây tranh luận nếu không nói rõ **đối tượng đang phát triển**.

Trong API client–server, nên đặt tình huống cụ thể:

| Cặp tương tác | Câu hỏi thực tế | Tên gọi thường dùng theo góc nhìn provider |
|---|---|---|
| **Client cũ → Server mới** | Deploy API mới có làm hỏng các app hiện có không? | Backward compatibility của API mới |
| **Client mới → Server cũ** | Client deploy trước có tiếp tục chạy với API instance cũ không? | Forward compatibility, hoặc rollout compatibility |
| **Consumer cũ → Event mới** | Consumer có đọc message từ producer mới không? | Forward compatibility của **reader cũ** với data mới |
| **Consumer mới → Event cũ** | Consumer mới có đọc lịch sử message cũ không? | Backward compatibility của **reader mới** với data cũ |

Trong schema registry, các nhãn *backward*, *forward*, *full* có thể được định nghĩa theo hướng **reader/schema writer** và khác cách nói ở API public. **Đừng chỉ ghi “backward compatible: yes”**; hãy ghi rõ *phiên bản bên gửi, bên nhận, loại message và các test đã chạy*.

### Ma trận hai phiên bản

```text
                  Server v1       Server v2
Client v1       baseline        phải tiếp tục hoạt động
Client v2       tùy rollout     mục tiêu cuối
```

Nếu rollout server từng cụm, client có thể gặp cả v1 và v2 trong cùng thời gian. Nếu client cũ sống trên mobile nhiều tháng, server phải hỗ trợ client v1 lâu hơn. **Chu kỳ triển khai của mỗi phía là ràng buộc kiến trúc**, không chỉ câu chuyện đặt `/v2` trong URL.

## 4. Chiều request và response không đối xứng

Một API provider vừa **nhận request**, vừa **phát response**:

- Với **request**, server mới cần tiếp tục **chấp nhận những request hợp lệ của client cũ**.
- Với **response**, server mới cần tiếp tục **trả những representation mà client cũ hiểu và sử dụng đúng**.

Hai mặt có rủi ro khác nhau.

| Thay đổi | Request do client gửi | Response do server gửi |
|---|---|---|
| Thêm trường **optional** | Client cũ không gửi nên thường vẫn được chấp nhận | Client cũ có thể từ chối unknown field |
| Thêm trường **required** | Client cũ không gửi → breaking | Consumer cũ có thể đọc, nhưng schema mới và semantics cần xét |
| Xóa trường | Client cũ còn gửi field có thể bị từ chối/ignore khác trước | Client cũ đọc field đó sẽ lỗi |
| Đổi kiểu | Client cũ gửi format cũ có thể bị từ chối | Decoder/logic client cũ có thể hỏng |
| Nới validation đầu vào | Thường cho phép nhiều request hơn | Có thể thay kết quả nghiệp vụ |
| Siết validation đầu vào | Request cũ từng hợp lệ có thể bị từ chối | Không thấy ở response schema |

**“Thêm trường là non-breaking” chỉ là quy tắc gần đúng có điều kiện**, không phải chân lý. Tolerance của reader, ý nghĩa dữ liệu và contract có thể khiến thay đổi nhỏ trở thành breaking.

## 5. Tương thích cú pháp gồm những gì?

Cú pháp trong tích hợp API bao gồm nhiều hơn việc chuỗi có là JSON hợp lệ:

- **Media type:** `application/json`, `application/problem+json`, binary, XML.
- **Cấu trúc:** object/array, field name, nesting, field required/optional.
- **Kiểu:** string, integer, number, boolean, null, array, object.
- **Ràng buộc schema:** enum, min/max, pattern, minItems, uniqueItems, additionalProperties.
- **Encoding:** UTF-8, base64, compression/transport theo giao thức.
- **Tên field/header/query parameter/path parameter** và cách chúng được parse.
- **Cấu trúc OpenAPI/JSON Schema** mà code generator và strict deserializer dùng.
- **Dạng lỗi:** body Problem Details hoặc schema lỗi tự định nghĩa.

Một thay đổi từ:

```json
{"price":250000}
```

sang:

```json
{"price":{"amount":250000,"currency":"VND"}}
```

đổi `price` từ number sang object. Client mong chờ integer sẽ lỗi parse, map sai kiểu hoặc làm phép tính không đúng: **cú pháp không tương thích**.

### Chuyển đổi dữ liệu “có vẻ đơn giản” vẫn nguy hiểm

```json
{"orderId":2048}
```

thành:

```json
{"orderId":"2048"}
```

Dù JavaScript có thể ép kiểu, client Java/Kotlin/Go, validator hay generated SDK có thể yêu cầu kiểu cố định. ID còn có thể chứa leading zero hoặc ký tự không số về sau. **Không dựa vào ép kiểu ngầm để tuyên bố tương thích.**

## 6. Trường mới trong response: an toàn khi consumer chịu được mở rộng

Phiên bản đầu:

```json
{
  "id":"ord_2048",
  "status":"confirmed"
}
```

Phiên bản mới:

```json
{
  "id":"ord_2048",
  "status":"confirmed",
  "displayLabel":"Đơn hàng 2048"
}
```

Nếu consumer parse vào một object cho phép unknown fields và chỉ dùng `id`/`status`, thêm `displayLabel` thường không làm hỏng.

Nhưng strict JSON decoder có thể từ chối:

```typescript
// Pseudocode validator "strict": field lạ có thể gây lỗi.
const OrderV1 = object({
  id: string(),
  status: enumOf("draft", "confirmed")
}).strict();

OrderV1.parse(responseV2); // Có thể lỗi vì displayLabel.
```

**Điều kiện để gọi đây là tương thích:**

1. Hợp đồng nói consumer cần **bỏ qua trường chưa biết** khi phù hợp.
2. Parser và SDK được kiểm tra thực tế.
3. Trường mới không thay nghĩa trường cũ.
4. Không vô tình đưa dữ liệu nhạy cảm ra response.
5. Không làm payload vượt giới hạn kích thước hoặc gây tác động vận hành đáng kể.
6. Response caching/ETag và field-level authorization vẫn đúng.

Ngay cả khi cú pháp compatible, một client có logic “nếu thấy `displayLabel` thì không hiển thị status” có thể thay đổi hành vi; cần hiểu consumer.

## 7. Thêm trường required trong request thường là breaking

Giả sử endpoint cũ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"cartId":"cart_71"}
```

Server mới yêu cầu thêm `deliveryWindow`:

```json
{
  "cartId":"cart_71",
  "deliveryWindow":"morning"
}
```

Nếu server từ chối request cũ thiếu field này, **client cũ bị phá hợp đồng**, dù response schema không đổi.

### Cách chuyển tiếp ít rủi ro hơn

- Giai đoạn 1: thêm `deliveryWindow` **optional** với default được công bố.
- Giai đoạn 2: cho client mới gửi field, ghi telemetry về tỷ lệ không gửi.
- Giai đoạn 3: cập nhật SDK/documentation, thông báo thời điểm ngừng hỗ trợ.
- Giai đoạn 4: chỉ chuyển thành required khi đã có migration hoặc **phiên bản API mới** theo chính sách.

Nếu default mới làm thay đổi **thời gian giao hàng** so với behavior cũ, có thể vẫn breaking **ngữ nghĩa/hành vi**, dù server chấp nhận cú pháp cũ. Default cần được đánh giá như một phần của hợp đồng, không chỉ giải pháp cho validator.

## 8. Null, missing và giá trị mặc định: ba ý nghĩa không nên gộp

Ví dụ:

```json
{}
```

```json
{"nickname":null}
```

```json
{"nickname":""}
```

Ba request có thể mang ý nghĩa khác nhau:

- **Missing:** chưa yêu cầu thay đổi hoặc dùng default.
- **Null:** chủ động xóa giá trị, hoặc chưa có dữ liệu, tùy contract.
- **Empty string:** giá trị hợp lệ rỗng, hoặc invalid.

Nếu phiên bản mới bắt đầu serialise field thiếu thành `null`, nhiều client có thể thay đổi logic:

```typescript
// Pseudocode: client cũ phụ thuộc field absence.
if ("nickname" in profile) {
  renderNickname(profile.nickname.toUpperCase());
}
```

Trước đây field không có thì nhánh không chạy; giờ `null` làm lỗi runtime. Đây có thể là **thay đổi cú pháp/schema** (nullable) và **ngữ nghĩa** (missing vs null).

### API PATCH đặc biệt nhạy cảm

Với JSON Merge Patch, `null` thường có ý nghĩa **loại bỏ member**. Nếu server đổi `null` thành “không thay đổi”, request vẫn parse hợp lệ nhưng hành vi cập nhật khác hẳn. Với JSON Patch, các operations `add`/`remove`/`replace` có semantics riêng; không được đổi cách hiểu path/array index mà không xét compatibility.

**Hãy tài liệu hóa rõ:** trường nào optional, nullable, default, “omitted” khác “explicit null” và behavior theo method.

## 9. Enum: thay đổi nhỏ trên wire, rủi ro lớn trên code

Response v1:

```json
{"status":"confirmed"}
```

Response v2 cho thêm:

```json
{"status":"on_hold"}
```

Vẫn là JSON string, nhưng client có thể dùng:

```typescript
function nextAction(status: "draft" | "confirmed" | "shipped") {
  switch (status) {
    case "draft": return "Edit";
    case "confirmed": return "Cancel";
    case "shipped": return "Track";
  }
}
```

Khi nhận `on_hold`, hàm không có return. Với strict schema, `on_hold` còn có thể bị từ chối ngay từ decode.

### Có hai khía cạnh

- **Cú pháp/schema:** enum set cũ có chấp nhận giá trị mới không?
- **Ngữ nghĩa/hành vi:** giá trị mới có ý nghĩa gì, hành động nào hợp lệ, có ảnh hưởng UI/workflow không?

Nếu enum được công bố là **closed**, thêm value có thể là breaking. Nếu công bố là **extensible** và consumer phải có `UNKNOWN`/default, việc thêm giá trị có thể an toàn hơn; nhưng vẫn cần test mọi thao tác nghiệp vụ nhạy cảm.

**Không nên** map mọi status lạ sang `confirmed` để “tiếp tục chạy”, đặc biệt trong thanh toán, giao hàng hoặc phân quyền. Fallback có thể là hiển thị “đang cập nhật” và chặn thao tác nguy hiểm cho tới khi biết trạng thái thật.

## 10. Số, đơn vị và độ chính xác: cú pháp hợp lệ chưa chắc đúng nghĩa

```json
{"amount":250000,"currency":"VND"}
```

Một số nguyên không cho biết `amount` đang dùng:

- Đơn vị tiền chính (VND).
- Đơn vị nhỏ nhất theo tiền tệ.
- Số tiền trước thuế hay sau thuế.
- Số tiền gross hay net.
- Số tiền đã thực thu hay còn phải trả.

Nếu server đổi `amount` từ số tiền sau giảm giá thành số tiền trước giảm giá mà giữ type integer, client cũ có thể **thu sai tiền** dù parser và schema đều pass.

### Thiết kế chặt hơn

```json
{
  "price": {
    "amountMinor": 250000,
    "currency": "VND",
    "includesTax": true,
    "calculationBasis": "final_payable"
  }
}
```

Tùy domain, metadata rõ hơn giúp giảm hiểu nhầm. Tuy nhiên **chỉ bổ sung field không chữa được việc âm thầm đổi ý nghĩa của field cũ**. Nếu phải đổi đơn vị, nên tạo field/version mới hoặc chuyển đổi có giai đoạn hỗ trợ.

### Kiểu number và floating point

Đổi từ integer sang floating point JSON number có thể vẫn parse vào `number` trong một số ngôn ngữ, nhưng gây **mất chính xác**, overflow hoặc rounding khác. Với tiền, cần chọn quy ước số nguyên/decimal string, scale/precision và chính sách làm tròn, không dựa vào giả định “JSON number là đủ”.

## 11. Thời gian và múi giờ: cùng string, khác thời điểm

Response v1:

```json
{"createdAt":"2026-11-27T08:10:04Z"}
```

Response v2:

```json
{"createdAt":"2026-11-27T08:10:04"}
```

Cả hai đều là string, nhưng chuỗi thứ hai thiếu offset, làm consumer khó xác định thời điểm tuyệt đối. Kể cả giữ định dạng RFC 3339, việc đổi `createdAt` từ **thời điểm ghi đơn vào DB** sang **thời điểm user nhấn nút** vẫn làm thay đổi ngữ nghĩa.

Những điểm cần ghi trong contract:

- `occurredAt`, `createdAt`, `processedAt`, `updatedAt` đo mốc nào?
- Múi giờ nào? UTC hay offset rõ ràng?
- Độ chính xác milli/microseconds được đảm bảo không?
- Server có thay timestamp khi retry không?
- Thời gian phát webhook có được thay bằng thời gian nhận không?
- Consumer có được dùng timestamp làm thứ tự sự kiện không?

**Timestamp hợp lệ không đồng nghĩa có bảo đảm total ordering**. Nếu thứ tự thay đổi resource quan trọng, dùng `resourceVersion`/sequence có semantics rõ thay vì chỉ so `updatedAt`.

## 12. Tương thích ngữ nghĩa: thay tên ít hơn nhưng phá nhiều hơn

Ngữ nghĩa là **ý nghĩa thật** mà producer cam kết và consumer đã dựa vào.

Giả sử API luôn trả:

```json
{"availableQuantity":10}
```

Ở v1, `availableQuantity` là **số hàng có thể bán ngay trong kho chính**. Ở v2, nó là **tổng hàng chưa bán bao gồm kho đặt trước**, vẫn là integer. Client có thể hiển thị “còn 10 sản phẩm” và nhận đơn không thể thực hiện.

### Một bảng thay đổi ngữ nghĩa không cần đổi schema

| Trường/khái niệm | Nghĩa cũ | Nghĩa mới | Rủi ro |
|---|---|---|---|
| `totalAmount` | Tổng phải trả | Tổng trước chiết khấu | Thu tiền sai |
| `stockAvailable` | Có thể giao ngay | Có thể nhập trong 7 ngày | Hứa giao hàng sai |
| `status:"completed"` | Đã ghi nhận và đối soát | Đã nhận yêu cầu, còn xử lý | Hành động downstream quá sớm |
| `customerId` | Chủ thể mua hàng | Người liên hệ nhận hàng | Sai ownership/permission |
| `createdAt` | Commit timestamp | Thời gian client tự khai | Sai thời gian đối soát |
| `isActive` | Có quyền truy cập | Chưa bị xóa mềm | Lỗ hổng phân quyền |
| `discount` | Giá trị tiền | Phần trăm | Tính sai tiền |
| `shippingDays` | Ngày làm việc | Ngày lịch | Sai kỳ vọng SLA |

**Nếu consumer dùng giá trị để quyết định nghiệp vụ**, thay đổi ý nghĩa có thể nghiêm trọng hơn một lỗi parse: hệ thống tiếp tục chạy và tạo ra kết quả sai khó phát hiện.

### Hợp đồng ngữ nghĩa cần ví dụ

```text
totalAmountMinor:
  - Đơn vị: minor unit của currency theo quy ước hệ thống
  - Ý nghĩa: số tiền cuối cùng còn phải thanh toán
  - Đã gồm: discount, tax được áp dụng
  - Chưa gồm: khoản hoàn tiền đã thực hiện sau thanh toán
  - Không âm nếu không có credit adjustment theo contract
```

Đây là mô tả minh họa. Những điều như **thuế, tỷ giá, refund và rounding** cần được định nghĩa theo nghiệp vụ thật, không bịa từ schema.

## 13. Tương thích hành vi là gì?

**Hành vi** của API gồm những gì consumer quan sát khi thực hiện một hoặc nhiều lời gọi:

- Method và resource nào tạo mới/cập nhật/xóa.
- HTTP status, header, body, link, redirect và error code.
- Xử lý retry, timeout, idempotency và tác động lặp.
- Side effects: ghi DB, phát webhook, gửi email, thu tiền.
- Trạng thái workflow, điều kiện hợp lệ và khả năng chuyển trạng thái.
- Thứ tự/trang dữ liệu, cursor, tổng count và cách filter.
- Quyền xác thực/phân quyền, data visibility và tenant isolation.
- Điều kiện concurrency, `ETag`, `If-Match` và transaction.
- Khi nào kết quả trở nên nhìn thấy, có cần polling hay chờ event.
- Những cam kết vận hành như rate limits, deadline, availability và khả năng phục vụ một request hợp lệ.

Một API có thể giữ nguyên schema nhưng đổi một trong các hành vi này, khiến client cũ thất bại.

### Hành vi có tính lịch sử

Không chỉ xem **một response đơn lẻ**. Ví dụ client:

1. `POST /orders`.
2. Nếu nhận `201` thì lấy `Location`.
3. Gọi `GET Location` để hiển thị order.
4. Nếu thất bại, retry với `Idempotency-Key` cũ.

Nếu server mới đổi POST thành async, trả `202` và không cung cấp cùng loại `Location`, **chuỗi tương tác cũ không còn hoạt động** dù request body không đổi.

## 14. HTTP status codes: một thay đổi nhỏ phá workflow

Một endpoint v1 tạo đơn đồng bộ:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"cartId":"cart_71"}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

Server v2 chọn xử lý async:

```http
HTTP/1.1 202 Accepted
Location: /v1/order-jobs/job_71
Content-Type: application/json

{"jobId":"job_71","status":"queued"}
```

Đây là **thay đổi về hành vi**, không chỉ thay status. Client cũ có thể:

- Coi `202` là lỗi vì chỉ nhận `201`.
- Đọc `Location` như order URI, nhưng nay là job URI.
- Thử giao hàng ngay dù order chưa có.
- Retry request vì không thấy `orderId`.

**Không được thay đổi đồng bộ → bất đồng bộ âm thầm**. Cần cung cấp contract riêng, opt-in/version mới hoặc migration đã kiểm thử, cùng trạng thái job, idempotency và xử lý kết quả cuối.

### Không phải mọi thay đổi status đều breaking

Một `204 No Content` thay `200` có thể vẫn an toàn nếu consumer chỉ kiểm tra 2xx và không đọc body; nhưng sẽ breaking nếu consumer luôn gọi `response.json()`. Compatibility phụ thuộc **cam kết và cách consumer sử dụng**, không phải mã nào “đẹp hơn”.

## 15. Lỗi: cùng status nhưng khác machine code cũng phá tương thích

Response lỗi v1:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/order-not-cancellable",
  "title":"Order cannot be cancelled",
  "status":409,
  "code":"ORDER_NOT_CANCELLABLE"
}
```

V2 vẫn trả `409` nhưng đổi `code` thành `INVALID_ORDER_STATE`. Client cũ có thể dùng `ORDER_NOT_CANCELLABLE` để mở dialog hỗ trợ người dùng và giờ rơi vào nhánh xử lý lỗi chung.

### Lỗi cũng là contract

- HTTP status phải khớp loại lỗi được công bố.
- Machine code, `type` URI của Problem Details và extension fields cần chính sách ổn định/phiên bản.
- `title`/`detail` có thể dịch, **không dùng nội dung thông báo để điều khiển logic**.
- Giữ hoặc công bố `Retry-After`, `WWW-Authenticate`, `ETag` và header liên quan.
- Không biến lỗi thiếu quyền `403` thành `409` chứa thông tin state nhạy cảm.
- Không đổi `404` thành lỗi tiết lộ resource tồn tại khi policy yêu cầu che.
- Thay đổi từ `429` sang `503` có thể làm client retry khác, ảnh hưởng tải hệ thống.

**Compatibility của lỗi quan trọng ngang compatibility của response thành công**, bởi nhiều lỗi xuất hiện chính trong giai đoạn hệ thống suy giảm.

## 16. Retry, idempotency và tác dụng phụ

Một endpoint `POST /v1/payments` dùng `Idempotency-Key` và đảm bảo retry cùng key không thu tiền hai lần. V2 vẫn chấp nhận header và trả cùng JSON schema nhưng **xóa record idempotency sau 1 phút thay vì 24 giờ**. Client có thể retry sau 2 phút khi mạng lỗi và tạo giao dịch thứ hai.

Đó là **breaking behavioral change** ngay cả khi schema không thay đổi.

| Quy tắc | Cũ | Mới | Có thể ảnh hưởng |
|---|---|---|---|
| Idempotency retention | 24 giờ | 1 phút | Retry muộn, double effects |
| Retryable error | `503` + Retry-After | `500` không chỉ dẫn | Retry storm, UX |
| Timeout | 10 giây | 1 giây | Client hợp lệ không hoàn tất |
| Duplicate POST | Replay kết quả cũ | Trả lỗi 409 | Client recovery |
| Webhook retry | 24 giờ | 1 giờ | Subscriber outage dài |
| Event delivery | At-least-once | Best-effort không retry | Mất event |

Tương thích hành vi cần đánh giá **thời gian và lỗi mạng**, không chỉ đường đi happy-path.

### “Idempotent” không phải chỉ thêm header

Nếu v2 trả đúng response đã lưu nhưng vẫn gọi provider hai lần, **hợp đồng idempotency bị phá**. Tương tự, nếu v2 giữ business uniqueness nhưng không còn replay kết quả và client cũ không đối soát được, **trải nghiệm hợp đồng request** có thể bị phá.

## 17. Pagination, filter và sort: danh sách là một phần của hành vi

Giả sử:

```http
GET /v1/orders?limit=20&status=confirmed HTTP/1.1
```

V1 mặc định sort theo `createdAt DESC, id DESC`. V2 chuyển thành `updatedAt DESC`, response vẫn là:

```json
{
  "items":[{"id":"ord_2"},{"id":"ord_1"}],
  "nextCursor":"opaque-token"
}
```

Schema giống hệt, nhưng những thay đổi về sort có thể:

- Khiến item xuất hiện lại hoặc bị bỏ sót khi client nối các trang.
- Làm thứ tự màn hình thay đổi bất ngờ.
- Phá incremental synchronization.
- Làm cursor cũ không còn hợp lệ.

### Những hợp đồng ẩn cần chú ý

- `limit` là tối đa, chính xác, hay gợi ý? Default bao nhiêu?
- Thứ tự ổn định theo tie-breaker nào?
- Cursor ràng buộc filter/sort/tenant/authorization nào?
- `totalCount` có chính xác hay approximate?
- Filter `status=confirmed` có phân biệt hoa/thường không?
- Null sort trước hay sau?
- Dữ liệu mới xuất hiện giữa hai trang được xử lý thế nào?
- Một list trả tập kết quả sau authorization hay trước?

**Không được thay sort hoặc filter interpretation âm thầm** nếu consumer được phép dựa vào semantics đó. Nếu trước đây thứ tự không được cam kết, hãy nói rõ thay vì suy từ một sample response.

## 18. Thay đổi quy tắc cập nhật: PUT, PATCH và field semantics

V1 cho phép:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"shippingAddress":{"city":"Đà Nẵng"}}
```

Một số thay đổi v2 có thể gây breaking:

- Đổi `null` từ xóa field sang bỏ qua.
- Đổi `PATCH` từ merge-patch thành replace toàn bộ resource.
- Không còn tôn trọng `If-Match`, gây lost update.
- Thay default từ giữ trường thiếu sang reset field.
- Chấp nhận sửa `totalAmount` vốn là trường server-owned, tạo lỗi phân quyền.
- Đổi từ atomic PATCH sang áp một phần rồi trả success.
- Đổi policy conflict từ `412` sang `200` nhưng không cập nhật dữ liệu.

**Request JSON vẫn parse được không chứng minh cập nhật có hành vi tương thích**. Contract cần nêu rõ phương thức, media type, omission/null, trạng thái, ETag và transaction boundary.

### Ví dụ thay một toán tử trong endpoint

```http
POST /v1/inventory/sku_51/adjustments HTTP/1.1
Content-Type: application/json

{"delta":2}
```

Nếu v1 nghĩa “tăng tồn kho thêm 2” còn v2 nghĩa “đặt tồn kho thành 2”, cấu trúc không đổi nhưng ngữ nghĩa và side effect thay hoàn toàn. Không thể chữa bằng việc tăng `schemaVersion` rồi hy vọng consumer tự hiểu.

## 19. Authentication và authorization cũng có hợp đồng thay đổi

API v1 cho token có scope `orders:read` xem đơn thuộc tenant hiện tại. V2 đột ngột yêu cầu thêm scope `orders:read:extended` cho cùng endpoint mà không có giai đoạn migration.

Schema response không đổi nhưng client cũ bắt đầu nhận `403`. Đó là thay đổi **hành vi truy cập** và ảnh hưởng tương thích.

Tuy nhiên phải phân biệt:

- **Sửa lỗ hổng phân quyền** từng cho phép đọc sai tenant là thay đổi hành vi **cần thiết về bảo mật**; không được giữ lỗ hổng chỉ để “tương thích”.
- **Siết quyền hợp lệ đã công bố** có thể cần thông báo, phê duyệt, kế hoạch cấp scope hoặc version.
- **Thay cơ chế auth** từ API key sang OAuth cần migration, dù resource paths/body không đổi.
- **Giảm dữ liệu cá nhân** do yêu cầu quyền riêng tư có thể thay response; ưu tiên an toàn và pháp lý, nhưng vẫn cần cung cấp đường chuyển tiếp có thể được phép.
- **Đổi 401/403/404** có thể ảnh hưởng cả UX, auth refresh, enumeration privacy và retry.

Tính tương thích không phải lý do giữ behavior không an toàn, nhưng **đội API phải nhìn nhận đó là thay đổi hợp đồng**, quản lý và truyền thông tương ứng.

## 20. Caching, ETag và freshness là hành vi quan sát được

Một API có thể giữ nguyên JSON shape nhưng đổi:

```http
Cache-Control: private, max-age=60
ETag: "order-rev-7"
```

thành:

```http
Cache-Control: no-store
```

Đây có thể là thay đổi bảo mật hợp lý nhưng ảnh hưởng cache hit, latency và client offline. Ngược lại, tăng TTL từ 30 giây lên 1 giờ có thể làm người dùng thấy dữ liệu stale lâu hơn, vi phạm kỳ vọng tính mới.

Những thay đổi cần xem xét:

- `Cache-Control`, `ETag`, `Last-Modified`, `Vary` và điều kiện `304`.
- Cache key theo user, tenant, field selection và Authorization.
- Các endpoint trước đây có thể được cache nay không còn.
- Thời gian invalidation sau update.
- Stale-while-revalidate nếu có, cùng điều kiện được phép.
- Response riêng tư có bị đẩy vào shared cache hay không.

**Một cache optimization không được thay đổi visibility hoặc mức độ mới của dữ liệu trái với contract.** Một số thay đổi về caching không bắt buộc bump version, nhưng vẫn cần test điều kiện consumer thực sự phụ thuộc.

## 21. Webhook và sự kiện: metadata có cùng ba lớp tương thích

Một webhook v1:

```json
{
  "eventId":"evt_100",
  "type":"order.shipped",
  "schemaVersion":"1.0",
  "resourceVersion":18,
  "occurredAt":"2026-11-27T08:10:04Z",
  "data":{"orderId":"ord_2048","status":"shipped"}
}
```

Một thay đổi v2 có thể phá:

- **Cú pháp:** `data` chuyển object thành array, hoặc `schemaVersion` chuyển number/string.
- **Ngữ nghĩa:** `occurredAt` từ lúc trạng thái đã commit chuyển thành lúc webhook được gửi.
- **Hành vi:** mỗi retry phát `eventId` mới, consumer inbox không còn dedupe hiệu quả.
- **Hành vi thứ tự:** trước đây event theo aggregate sequence, nay không có bảo đảm.
- **Bảo mật:** payload mới chứa nhiều PII hơn quyền subscription đã cấp.
- **Reliability:** webhook retry retention bị rút ngắn, ACK semantics thay đổi.

### Đừng nhầm các loại version

```text
schemaVersion      -> cách đọc payload
resourceVersion    -> phiên bản trạng thái resource
specversion        -> phiên bản event envelope spec (ví dụ CloudEvents)
apiVersion         -> phiên bản public API khi hợp đồng dùng
```

Tăng `resourceVersion` không tự yêu cầu đổi schemaVersion. Tăng schemaVersion cũng không có nghĩa sự kiện mới hơn về thời gian/nghiệp vụ. **Compatibility của event phải được kiểm tra với các consumer có thể xử lý lại lịch sử và nhận duplicate/out-of-order.**

## 22. Độ tin cậy và hiệu năng cũng có phần thuộc hợp đồng

Không phải mọi chênh lệch latency 5 ms đều là breaking change. Nhưng nếu API đã công bố:

- Tối đa 50 items/batch.
- Tỷ lệ/khung rate limit.
- Deadline/timeout mong đợi cho synchronous operation.
- Khả năng retry an toàn trong 24 giờ.
- Độ mới dữ liệu theo read model.
- Mức nhất quán sau ghi (read-your-writes).
- Thời gian giữ job result.
- Chính sách backpressure khi hệ thống quá tải.

thì thay đổi đáng kể những giá trị này có thể là **tương thích hành vi/vận hành** cần được xem xét.

Ví dụ giảm `maxBatchSize` từ 50 xuống 10 khiến client cũ gửi 40 items bị từ chối dù JSON vẫn hợp lệ về mặt cú pháp. Có thể xếp đây là **validation contract (cú pháp/ràng buộc)** và **hành vi được chấp nhận** cùng lúc.

### SLO không phải phép thử duy nhất

Một API có SLO p99 dưới 500 ms không nghĩa mọi request lớn phải luôn dưới 500 ms. Cần mô tả **workload, payload limit, caller tier và error budget** để đánh giá. Compatibility không đồng nghĩa hiệu năng phải y hệt mãi, nhưng **không được âm thầm phá cam kết vận hành quan trọng với consumer**.

## 23. Phân loại thay đổi bằng ma trận ba lớp

| Thay đổi | Cú pháp | Ngữ nghĩa | Hành vi |
|---|---|---|---|
| Đổi `price` integer thành object | **Có rủi ro** | Có thể | Có thể |
| Thêm response field optional | **Tùy strict reader** | Có thể | Có thể |
| Bắt thêm field request required | **Breaking cho client cũ** | Có thể | Có |
| Đổi đơn vị `amount` nhưng giữ integer | Không đổi | **Breaking** | Có thể |
| Thêm enum status chưa biết | **Tùy schema** | **Cần định nghĩa** | Có thể |
| Đổi `201` thành `202` | Response body có thể đổi | Có | **Breaking** |
| Đổi mã lỗi `ORDER_LOCKED` | Shape không đổi | **Có** | **Có** |
| Giảm retry TTL | Không | Có thể | **Breaking** |
| Đổi sort mặc định | Không | Có thể | **Breaking** |
| Thay cursor semantics | Có thể không | Có | **Breaking** |
| Bỏ kiểm tra `If-Match` | Không | Có | **Breaking / lỗi correctness** |
| Thêm trường nhạy cảm vào webhook | Có thể | Có | **Lỗi privacy/permission** |
| Đổi scope cần thiết | Không | Có thể | **Breaking** |
| Giảm `maxBatchSize` | Schema constraint đổi | Có | **Breaking** |
| Sửa lỗi đọc xuyên tenant | Không nhất thiết | Có thể | Có, nhưng **bắt buộc vì an toàn** |
| Thêm endpoint mới riêng biệt | Thường không phá endpoint cũ | Không nếu riêng | Thường tương thích |

Các ô **không phải lời phán tự động**. Ví dụ “thêm field optional” có thể breaking với strict consumer nhưng lại hoàn toàn an toàn với consumer tolerant. Muốn ra quyết định cần biết **những consumer nào nằm trong cam kết hỗ trợ**.

## 24. Case study: tiến hóa API tính tổng tiền của một đơn

Giả sử ở v1:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Accept: application/json
```

```json
{
  "id":"ord_2048",
  "subtotal":280000,
  "discount":30000,
  "totalAmount":250000,
  "currency":"VND",
  "status":"confirmed"
}
```

Hợp đồng v1 ghi `totalAmount` là **số tiền cuối cùng phải thanh toán sau discount**, còn `discount` là số tiền giảm trừ, không phải phần trăm. Client checkout sử dụng `totalAmount` để xác nhận tiền.

### Đề xuất A: thêm trường mới

```json
{
  "id":"ord_2048",
  "subtotal":280000,
  "discount":30000,
  "totalAmount":250000,
  "currency":"VND",
  "status":"confirmed",
  "taxBreakdown":[]
}
```

Nếu consumer bỏ unknown fields, field mới không nhạy cảm và ý nghĩa cũ giữ nguyên, đây có thể là **additive compatible change**. Cần test strict decoders và output size.

### Đề xuất B: đổi nghĩa `totalAmount`

```json
{
  "id":"ord_2048",
  "subtotal":280000,
  "discount":30000,
  "totalAmount":280000,
  "currency":"VND",
  "status":"confirmed"
}
```

Body vẫn cùng schema. Nhưng checkout cũ sẽ yêu cầu người dùng trả 280.000 thay vì 250.000. Đây là **breaking semantic change**, phải giữ field v1 hoặc tạo field/version mới với migration.

### Đề xuất C: tạo đơn async

Trước đây `POST /orders` trả 201 ngay; nay trả 202 và job. Client cũ không thể lấy `orderId` trong lần gọi đầu. Đây là **breaking behavioral change**. Hợp lý hơn là hỗ trợ opt-in async hoặc endpoint/version riêng.

### Đề xuất D: giảm batch max size

Nếu `POST /orders:batchGet` từ 50 xuống 10 IDs, integration đang gửi 40 IDs sẽ gặp lỗi, dù không thay tên route. Đây là **breaking validation/behavior change** nếu giới hạn 50 từng được công bố.

### Đề xuất E: sửa lỗi bảo mật

Endpoint vô tình trả order của tenant khác. Phiên bản mới trả 404 cho resource ngoài quyền. Client từng khai thác behavior sai sẽ không hoạt động, nhưng **không có nghĩa phải duy trì lỗ hổng**. Cần sửa, quan sát, thông báo theo mức phù hợp và cập nhật test an toàn.

## 25. Cách thiết kế trường mới khi cần đổi ý nghĩa

Thay vì đổi nghĩa `totalAmount` âm thầm, có thể thêm tên rõ:

```json
{
  "id":"ord_2048",
  "subtotalAmountMinor":280000,
  "discountAmountMinor":30000,
  "payableAmountMinor":250000,
  "currency":"VND",
  "totalAmount":250000
}
```

Trong giai đoạn chuyển tiếp:

1. **Giữ `totalAmount` với ý nghĩa v1** cho consumer cũ.
2. Thêm các field tên rõ, giới hạn quyền/units.
3. Cập nhật documentation/SDK; client mới dùng `payableAmountMinor`.
4. Đo mức sử dụng field cũ bằng telemetry phù hợp (không ghi PII).
5. Thông báo deprecation, ngày dự kiến ngừng hỗ trợ theo chính sách.
6. Chỉ xóa/đổi field cũ khi có version mới hoặc đã hoàn tất migration có chứng cứ.

**Không nên** gửi cả hai trường nhưng tính toán khác nhau vì data source không nhất quán. Trong một representation, những field đồng nghĩa hoặc liên hệ phải tuân invariant đã công bố.

## 26. OpenAPI có thể mô tả điều gì và còn thiếu điều gì?

Một phần contract OpenAPI minh họa:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      summary: Get a visible order
      description: >
        Returns only orders the caller may read in the selected tenant.
        totalAmount is the final payable amount, after applied discounts,
        expressed in minor currency units according to the API contract.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order details in the caller's authorized scope
          content:
            application/json:
              schema:
                type: object
                required: [id, totalAmount, currency, status]
                properties:
                  id: {type: string}
                  totalAmount:
                    type: integer
                    description: Final payable amount in minor units.
                  currency: {type: string}
                  status:
                    type: string
                    enum: [draft, confirmed, shipped]
        '401':
          description: Authentication required
        '403':
          description: Operation not permitted
        '404':
          description: Not visible or not found
```

Đây là **trích đoạn minh họa**, chưa có các components/security schemes/schemas cần thiết cho một tài liệu OpenAPI hoàn chỉnh.

OpenAPI có thể giúp kiểm tra **route, method, parameters, media type, types, required fields, status và documentation**, nhưng **không tự chứng minh**:

- `totalAmount` có đúng số tiền cuối cùng trong database không.
- Một POST đã commit chỉ một business effect khi retry.
- A không đọc được đơn của tenant B.
- Sort có ổn định khi phân trang.
- Webhook có giữ event ID qua lần giao lại.
- Phản hồi `202` có job và trạng thái đúng khi việc kéo dài.

Những điều này phải có **invariants, tests, traces/metrics và kiểm tra vận hành**.

## 27. Không dùng schema diff như bằng chứng duy nhất

Một tool diff có thể phân loại:

```text
Added optional response property: likely non-breaking
Removed required response property: breaking
Changed response property type: breaking
Added required request field: breaking
```

Hữu ích để lọc các vấn đề **cấu trúc**. Nhưng:

- Thêm enum value có thể breaking với exhaustive switch.
- Thêm optional response property có thể breaking với strict reader.
- Đổi description từ “gross” sang “net” là breaking về nghĩa mà tool không thấy nếu nội dung không được đọc/so sánh.
- Đổi timeout, Retry-After, auth policy hay sort mặc định có thể không xuất hiện trong schema.
- Thay default cũng có thể thay behavior thực tế.
- Đổi nullable/required nên đánh giá cả **request và response direction**.

**Schema diff là tín hiệu đầu vào**, không phải quyết định cuối. Cần kết hợp với test hành vi và tác động tới consumer.

## 28. Consumer-driven contract testing

Trong môi trường nhiều consumer, provider không phải lúc nào cũng biết consumer dùng những trường/hành vi nào. **Consumer-driven contracts** giúp mỗi consumer mô tả expectation mà provider phải giữ.

Ví dụ consumer checkout mong đợi:

```text
Given:
  Order ord_2048 belongs to the caller's tenant
  subtotalAmount = 280000
  discountAmount = 30000

When:
  GET /v1/orders/ord_2048

Then:
  status = 200
  Content-Type = application/json
  body.totalAmount = 250000
  body.currency = "VND"
  body.status = "confirmed"
  no fields from other tenant
```

Test này đánh giá **ngữ nghĩa số tiền**, không chỉ kiểu integer. Nếu client cần retry POST, contract cũng phải thử response loss, idempotency và số effects thực tế.

### Ba nhóm expectation

| Nhóm | Consumer công bố gì? | Provider kiểm tra thế nào? |
|---|---|---|
| Syntax | Có các trường/kiểu/media type nào? | Validator/decoder/schema fixture |
| Semantics | Field nghĩa gì, invariant nào? | Domain fixtures, property tests, data comparisons |
| Behavior | Trình tự gọi và lỗi/side effect nào? | Integration tests, fault injection, state machine tests |

**Một consumer có thể dựa vào behavior không được public contract cam kết**, chẳng hạn thứ tự trả kết quả không xác định. Khi phát hiện, hãy quyết định nên **chính thức hóa hợp đồng** hay **sửa consumer để không dựa vào giả định**, thay vì coi mọi behavior vô tình là ràng buộc bất biến.

## 29. Test pyramid cho compatibility

```mermaid
flowchart TD
  A["Đề xuất thay đổi API"] --> B["Schema/OpenAPI diff + codegen checks"]
  B --> C["Semantic fixtures + property/domain tests"]
  C --> D["Consumer-driven contract tests"]
  D --> E["Integration tests qua HTTP/database/broker"]
  E --> F["Fault injection: retry, timeout, concurrency"]
  F --> G["Canary + metrics consumer/tenant/version"]
  G --> H["Rollout có kiểm soát"]
```

Không phải mỗi thay đổi cần chạy một bộ test khổng lồ như nhau, nhưng **những thay đổi nguy hiểm tới tiền, quyền, tác vụ async hoặc idempotency** cần kiểm tra sâu hơn so với một field hiển thị mới.

### Ví dụ test cú pháp

```typescript
// Pseudocode validation: decoder cũ phải đọc response mới
test("old consumer can decode new order response", () => {
  const newResponse = {
    id: "ord_2048",
    totalAmount: 250000,
    currency: "VND",
    status: "confirmed",
    displayLabel: "Đơn hàng 2048"
  };
  expect(() => oldClientDecoder(newResponse)).not.toThrow();
});
```

### Ví dụ test ngữ nghĩa

```typescript
test("totalAmount still means final payable", async () => {
  const order = await createOrderWithDiscount({
    subtotal: 280000, discount: 30000, currency: "VND"
  });
  const response = await getOrderAsOwner(order.id);

  expect(response.body.totalAmount).toBe(250000);
  expect(response.body.currency).toBe("VND");
});
```

### Ví dụ test hành vi

```typescript
test("same payment intent does not charge twice on response loss", async () => {
  const key = "pay-intent-2048";
  await sendPaymentAndDropResponse({ key, intentId: "pi_2048" });
  await retryPayment({ key, intentId: "pi_2048" });

  expect(await countCommittedCaptures("pi_2048")).toBe(1);
});
```

Đây là **pseudocode**, không chạy được nếu thiếu fixtures/server. Điều cốt lõi là **mỗi lớp cần bằng chứng riêng**, không chỉ assertions về JSON shape.

## 30. Ma trận compatibility theo hướng triển khai

Một hệ thống có thể cần kiểm tra bốn tổ hợp:

| Consumer | Provider | Câu hỏi |
|---|---|---|
| Client v1 | Server v1 | Baseline đã hoạt động |
| Client v1 | Server v2 | Server mới có phá client cũ? |
| Client v2 | Server v1 | Client mới có hoạt động khi rollout server chưa xong? |
| Client v2 | Server v2 | Trạng thái mục tiêu có đúng? |

Với event/queue, thêm:

- Consumer v1 đọc message producer v2.
- Consumer v2 đọc message lịch sử producer v1.
- Consumer v2 đọc cả snapshot và delta cũ nếu được yêu cầu.
- Consumer v1 xử lý unknown event type theo policy, không làm queue retry vô hạn.

**Nếu producer và consumer triển khai độc lập**, không được chỉ test cặp phiên bản mới nhất. Client mobile không nâng cấp đồng loạt; scheduled job hoặc data lake reader có thể xử lý dữ liệu cũ sau nhiều tháng.

## 31. Kịch bản kiểm thử âm và failure cases

Một schema-compatible thay đổi có thể lỗi chỉ trong trường hợp ít gặp:

| Kịch bản | Lớp cần quan sát | Rủi ro |
|---|---|---|
| Response thêm trường lạ | Cú pháp | Strict decoder thất bại |
| Enum có giá trị mới | Cú pháp/ngữ nghĩa | Không có nhánh xử lý an toàn |
| Field từ missing thành null | Cú pháp/ngữ nghĩa | Null dereference hoặc xóa giá trị |
| `amount` đổi đơn vị | Ngữ nghĩa | Sai hóa đơn/thu tiền |
| Filter thay case sensitivity | Ngữ nghĩa/hành vi | Tập kết quả khác |
| Sort mặc định đổi | Hành vi | Duplicate/missing item qua trang |
| `POST` trả 202 thay 201 | Hành vi | Client tưởng đã hoàn tất |
| Retry cùng key không còn replay | Hành vi | Double effect/không đối soát |
| `ETag` không còn được trả | Hành vi | Concurrency/cache workflow hỏng |
| `If-Match` bị bỏ qua | Hành vi | Lost update |
| `403` chuyển thành `409` chi tiết | Hành vi/bảo mật | Lộ trạng thái ngoài quyền |
| Webhook retry cấp ID mới | Hành vi | Inbox không dedupe |
| Event timestamp đổi nghĩa | Ngữ nghĩa | Sai thời gian báo cáo |
| API siết quota | Hành vi/vận hành | Client hợp lệ nhận 429 |
| Server rollback giữa việc | Hành vi | Response và side effect không nhất quán |
| Shared cache bỏ tenant scope | Bảo mật/hành vi | Cross-tenant data leak |

### Kiểm thử lỗi được chọn theo đường tác động

Không phải test “có response 200” là đủ. Với payment, nên chèn lỗi **sau commit nhưng trước response**. Với batch, chèn lỗi khi vài item đã hoàn tất. Với webhook, chèn lỗi **sau nhận nhưng trước ACK**. Với pagination, chèn update giữa hai trang. Với authorization, thay owner/tenant và kiểm tra denied behavior.

## 32. Chiến lược triển khai: expand → migrate → contract

Khi thay đổi có nguy cơ breaking, một chiến lược thường an toàn là **mở rộng trước, di chuyển consumer, rồi thu hẹp**.

```mermaid
flowchart LR
  A["Expand: thêm representation/capability tương thích"] --> B["Migrate: client/SDK chuyển dần"]
  B --> C["Measure: có bằng chứng consumer cũ đã rời đi"]
  C --> D["Contract: bỏ behavior cũ theo lịch/version"]
```

Ví dụ đổi `totalAmount` thành `payableAmountMinor`:

1. **Expand:** thêm `payableAmountMinor`, giữ `totalAmount` cũ.
2. **Migrate:** cập nhật docs/SDK và các consumer mà bạn quản lý.
3. **Observe:** đo việc sử dụng endpoint/version, consumer telemetry, lỗi decode/behavior; tránh theo dõi PII.
4. **Contract:** thông báo deprecation/sunset, rồi ngừng field/endpoint cũ khi chính sách cho phép.

### Nếu không biết hết consumer?

Public API thường có consumer không được kiểm soát. Cần:

- Hạn chế phá vỡ trong cùng version.
- Dùng version mới và giai đoạn hỗ trợ song song khi cần.
- Công bố migration guide với ví dụ request/response/lỗi.
- Có test với SDK ngôn ngữ phổ biến và consumer contracts biết được.
- Canary theo app version/client ID ở mức cho phép, theo dõi error rates.
- Cơ chế rollback feature flag/route nếu thấy regression.

**Không nên chỉ bật một flag và coi thay đổi đã an toàn** nếu dữ liệu đã được ghi theo nghĩa mới mà rollback không thể đảo ngược. Cần migration dữ liệu/sự kiện, dual-write hoặc kế hoạch phục hồi phù hợp.

## 33. Versioning: khi nào cần phiên bản API mới?

Version là công cụ để **tách các hợp đồng không thể cùng tồn tại**. Không phải mọi thay đổi đều yêu cầu `/v2`; cũng không thể dùng `/v2` như lời bảo đảm đã giải quyết tương thích.

Những cách thường gặp:

| Cách | Ví dụ | Lợi ích | Đánh đổi |
|---|---|---|---|
| URI major version | `/v1/orders`, `/v2/orders` | Rõ, dễ route/document | Nhiều endpoints/song song |
| Media type / Accept version | `Accept: application/vnd.example.orders.v2+json` | URL ổn định | Negotiation/tooling/cache phức tạp |
| Header version | `API-Version: 2026-11-27` | Tách version khỏi URI | Cần mọi client/proxy xử lý nhất quán |
| Date-based API version | `2026-11-27` | Dễ gắn một snapshot contract | Cần policy hỗ trợ/retention |
| Additive evolution không bump | Thêm optional field | Ít friction | Phải chứng minh không breaking |

### Chọn version theo breaking surface

Một thay đổi thường cần version mới hoặc cách opt-in/transition rõ khi:

- Thay kiểu/format bắt buộc mà client cũ không đọc được.
- Đổi nghĩa field hoặc đơn vị nhưng vẫn giữ tên.
- Chuyển sync sang async, thay status/URI workflow.
- Thay required request input không có default tương thích.
- Đổi pagination/cursor semantics không thể đọc song song.
- Thay điều kiện idempotency/transaction mà client cũ phụ thuộc.
- Thay event type/schema incompatible và không thể hỗ trợ cả hai.

**Version phải bảo vệ hành vi được hứa**, không chỉ bảo vệ JSON schema. Một server có hai URLs nhưng cùng đọc dữ liệu đã đổi nghĩa có thể vẫn phá cả client v1 lẫn v2.

## 34. Semantic Versioning có giúp tự động quyết định không?

**Semantic Versioning (SemVer)** thường phân biệt major/minor/patch dựa trên mức độ thay đổi của **public API đã định nghĩa**. Nhưng API HTTP và tích hợp liên hệ đến cả runtime behavior, phụ thuộc dữ liệu, schema, auth, sự kiện, SLO và phiên bản client.

- **Patch** có thể là sửa bug; nếu bug từng làm lộ dữ liệu thì phải sửa dù vài client từng dựa vào nó.
- **Minor** thường dành cho mở rộng tương thích, nhưng thêm enum value có thể không tương thích với strict consumers.
- **Major** dành cho breaking contract theo policy; tuy nhiên đổi `/v2` không tự sửa client v1.

Nếu dùng SemVer, phải **định nghĩa public contract đầy đủ**: field meanings, status codes, retry behavior, auth scopes, validation, events. Chỉ nói “schema không đổi nên patch” không đủ.

**Một số API chọn date-based versioning hoặc policy ổn định không theo SemVer**; điều quan trọng là nhất quán, tài liệu và cam kết hỗ trợ phiên bản cũ.

## 35. Deprecation, sunset và truyền thông thay đổi

Khi chuẩn bị bỏ behavior cũ:

1. **Công bố** chính xác endpoint/field/behavior bị thay.
2. Mô tả **thay thế** và ví dụ before/after.
3. Nêu thời điểm bắt đầu deprecation và **mốc ngừng hỗ trợ** nếu có.
4. Cung cấp migration guide cho các SDK/consumer.
5. Theo dõi telemetry sử dụng phiên bản cũ (có bảo vệ dữ liệu).
6. Phối hợp hỗ trợ đối tác và kế hoạch rollback.
7. Xác định việc lưu trữ **response/cursor/job/event lịch sử** có cần hỗ trợ sau sunset không.
8. Khi ngừng, trả lỗi rõ và không tiết lộ dữ liệu ngoài quyền.

### Header deprecation

HTTP có những cơ chế header như `Deprecation`, `Sunset` và `Link` cho tài liệu/migration, nhưng **cách và thời điểm hỗ trợ cần tuân theo đặc tả và hệ thống client**. Không giả định chỉ thêm header là consumer tự cập nhật. API vẫn cần changelog, thông báo đối tác và kiểm thử thực.

Một ví dụ minh họa ngữ cảnh:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1796083200
Sunset: Thu, 31 Dec 2026 00:00:00 GMT
Link: <https://api.example.test/docs/migrate-orders-v2>; rel="deprecation"
```

Các thời điểm và URL trên **chỉ là ví dụ**; không dùng làm lịch ngừng thật. Một số client không đọc các header này, và HTTP-date/structured date cần được tạo đúng định dạng theo đặc tả tương ứng.

## 36. Quy trình review thay đổi hợp đồng

Khi một pull request sửa API, có thể dùng chuỗi quyết định sau:

```mermaid
flowchart TD
  A["Đề xuất API change"] --> B["Liệt kê consumer, request, response,<br/>event và error contracts"]
  B --> C{"Có đổi schema/format/validation?"}
  C --> D["Schema diff + parse/codegen tests"]
  D --> E{"Có đổi ý nghĩa field,<br/>đơn vị, enum, default?"}
  C -->|Không| E
  E --> F["Semantic examples + domain invariant tests"]
  F --> G{"Có đổi flow, status, auth,<br/>retry, ordering, side effects?"}
  E -->|Không| G
  G --> H["Behavioral/integration/fault tests"]
  H --> I{"Client cũ với server mới<br/>còn đúng contract?"}
  G -->|Không| I
  I -->|Có| J["Canary + monitor + rollout"]
  I -->|Không| K["Expand-migrate-contract,<br/>opt-in hoặc major version"]
```

Sơ đồ chỉ là **khung kiểm tra**. Các bước schema/semantic/behavior phải được làm phù hợp thay đổi, không bỏ qua semantic tests chỉ vì không đổi schema.

### Mẫu mô tả change review

```text
Change:
  GET /v1/orders thêm field shippingEta

Consumer direction:
  Server v2 -> Client v1

Syntax:
  Thêm optional string field; thử strict JSON decoders

Semantics:
  shippingEta là thời điểm dự kiến, có offset UTC;
  null/missing và nghĩa độ chính xác được công bố

Behavior:
  Không đổi status, sort, caching, retry, ownership checks

Compatibility evidence:
  OpenAPI diff; old SDK tests; semantic fixtures;
  canary theo client version; đo 4xx/5xx/decoder errors

Rollout:
  Feature flag; monitor; fallback; docs cập nhật
```

Bản mô tả này giúp tránh việc gọi “non-breaking” mà không ghi **bằng chứng, assumptions và phạm vi kiểm thử**.

## 37. Danh sách anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách thay |
|---|---|---|
| “JSON parse được nghĩa là compatible” | Bỏ qua semantics/behavior | Test đủ ba lớp |
| “Thêm field luôn an toàn” | Strict reader có thể fail | Consumer tolerance tests |
| “SchemaVersion tăng là đủ” | Client không tự hiểu nghĩa mới | Migrations và versioned semantics |
| Đổi đơn vị tiền không đổi tên field | Sai giao dịch âm thầm | Field/version mới rõ unit |
| Dùng message lỗi để điều khiển logic | Dịch text làm hỏng client | Stable code/type |
| Đổi 201 thành 202 “vì vẫn là 2xx” | Workflow async khác | Explicit async contract |
| Thay default sort mà không công bố | Pagination trùng/thiếu | Sort/tie-breaker contract |
| Đổi null/missing trong PATCH | Xóa/giữ field sai | Media-type semantics rõ |
| Thêm enum mà không có UNKNOWN fallback | Consumer crash hoặc hành động sai | Open/closed enum policy |
| Chỉ chạy schema diff | Không thấy bug nghiệp vụ | Semantic/behavior tests |
| Thử client v2 với server v2 duy nhất | Bỏ sót client cũ | Cross-version matrix |
| Chỉ chạy happy-path GET | Bỏ sót lỗi, retry, race | Fault-injection tests |
| Đổi quyền rồi coi “không phá schema” | Client nhận 403 | Security migration review |
| Giữ lỗ hổng vì backward compatibility | Tiếp tục mất an toàn | Sửa an toàn + truyền thông |
| Tăng TTL cache tùy tiện | Dữ liệu stale/riêng tư | Freshness/privacy contract |
| Bump `/v2` nhưng dùng chung semantics v1 đã sửa | v1 vẫn bị phá | Tách logic/representation |
| Sunset không có lộ trình migration | Đối tác bất ngờ ngừng chạy | Changelog, headers, support |
| Không đo consumer usage | Không biết client cũ còn tồn tại | Telemetry có kiểm soát |
| “Tương thích 100%” khi chưa biết consumer | Lời hứa không kiểm chứng | Ghi phạm vi/bằng chứng/rủi ro |

## 38. Bài tập tình huống

Dùng API đơn hàng giả định với client v1 đang hoạt động. Schema v1 quy định `totalAmount` là số nguyên, đơn vị minor currency, **số tiền phải thanh toán sau giảm giá**; `POST /orders` trả `201` với order URI; `GET /orders` sort theo `createdAt DESC, id DESC`; `PATCH` tôn trọng `If-Match`. Mọi nhận định cần xét ba lớp cú pháp, ngữ nghĩa và hành vi.

**Câu 1.** API thêm `"displayLabel"` vào response. Vì sao chưa thể chắc chắn non-breaking?

**Câu 2.** `totalAmount` giữ integer nhưng đổi thành tổng trước giảm giá. Lớp nào bị phá và vì sao nguy hiểm?

**Câu 3.** Server đòi thêm request field `deliveryWindow` required. Client v1 chỉ gửi `cartId`. Đây là thay đổi gì?

**Câu 4.** Trường `nickname` trước đây thường thiếu; nay luôn có `null`. Có thể gây lỗi gì?

**Câu 5.** Server trả `status:"on_hold"` thay vì chỉ ba giá trị enum cũ. Cần kiểm tra những gì?

**Câu 6.** POST trước đây trả `201` với order URI; nay trả `202` với job URI. Có thể chỉ xem đây là thay status không?

**Câu 7.** Server đổi mã lỗi `ORDER_NOT_CANCELLABLE` thành `INVALID_STATE` nhưng giữ `409`. Client có thể bị ảnh hưởng không?

**Câu 8.** API đổi sort mặc định của GET collection. JSON shape và field types không đổi. Đây là compatibility risk ở đâu?

**Câu 9.** Server rút thời gian replay `Idempotency-Key` từ 24 giờ xuống 1 phút. Tại sao đáng lo?

**Câu 10.** API đổi `PATCH` với `null` từ “xóa field” thành “giữ nguyên”. Lớp nào liên quan?

**Câu 11.** Một provider phát webhook retry với event ID mới mỗi lần, schema giữ nguyên. Vì sao consumer có thể xử lý trùng?

**Câu 12.** Client cũ dùng strict decoder, client mới dùng tolerant decoder. Thêm optional response field tương thích với client nào?

**Câu 13.** Đội backend chỉ có schema diff và unit tests xử lý JSON. Điều gì còn thiếu để tuyên bố an toàn?

**Câu 14.** Đội mobile deploy client v2 trước khi server v2 có ở mọi vùng. Cặp version nào phải test thêm?

**Câu 15.** API sửa lỗi đọc được đơn tenant khác, khiến một client cũ nhận 404. Có nên giữ lỗ hổng để tránh breaking change không?

**Câu 16.** V2 thêm field `payableAmountMinor` và giữ `totalAmount` đúng nghĩa cũ. Đây là bước nào của chiến lược tiến hóa?

**Câu 17.** Consumer lấy `updatedAt` để quyết định thứ tự webhook, nhưng producer thay ý nghĩa timestamp. Nên làm gì?

**Câu 18.** API chuyển `Cache-Control: private, max-age=30` thành `public, max-age=3600` cho dữ liệu đơn hàng cá nhân. Có vấn đề gì ngoài compatibility?

**Câu 19.** Team tuyên bố “đã lên `/v2` nên không thể breaking”. Điều gì còn phải chứng minh?

**Câu 20.** Một client kiểm tra mọi response 2xx, không bao giờ đọc body và không dựa vào Location. Đổi `200` sang `204` có chắc breaking không?

### Đáp án và giải thích

1. **Strict decoder** có thể reject unknown field; ngoài ra cần kiểm tra quyền dữ liệu, payload size và nghĩa field cũ.
2. **Breaking ngữ nghĩa**; checkout có thể thu tiền sai dù cú pháp hoàn toàn giữ.
3. **Breaking cú pháp/validation và hành vi chấp nhận request**; client v1 không gửi field required mới.
4. Nullable/absence semantics đổi; client có thể null dereference hoặc hiểu “đã khai báo giá trị” sai.
5. Kiểm tra **enum schema, exhaustive switch, fallback an toàn và nghĩa nghiệp vụ** của `on_hold`; có cả rủi ro cú pháp lẫn ngữ nghĩa/hành vi.
6. **Không.** Thay sync → async, Location/resource, polling và thời điểm hoàn tất đều đổi hành vi.
7. **Có.** Client có thể branch theo machine code. Lỗi cũng là hợp đồng, không chỉ status.
8. **Hành vi**: order, cursor, pagination và incremental sync có thể khác dù JSON không đổi.
9. Retry muộn có thể bị coi là operation mới; rủi ro **double business effect** và mất khả năng đối soát.
10. **Ngữ nghĩa và hành vi PATCH**, có thể liên quan media type/validation; request parse được vẫn cập nhật sai.
11. Inbox dedupe theo event ID sẽ xem mỗi delivery là event mới; phá **at-least-once processing safety**.
12. Thường an toàn hơn với **tolerant client**, có thể breaking với **strict client**. Cần test consumer thật.
13. Thiếu **semantic fixtures, behavior/integration tests, các luồng lỗi/retry/concurrency, canary và consumer matrix**.
14. **Client v2 với Server v1** trong rollout hỗn hợp; đồng thời vẫn phải test client v1 với server v2.
15. **Không.** Bảo mật và cô lập tenant là ưu tiên; sửa lỗ hổng rồi quản lý thay đổi và truyền thông phù hợp.
16. **Expand**, tạo field rõ nghĩa mà vẫn hỗ trợ representation cũ trước migration.
17. Không dùng timestamp đổi nghĩa để ordering; định nghĩa **resourceVersion/sequence**, cập nhật consumer và migration đúng.
18. **Rò dữ liệu qua shared cache** nghiêm trọng; cần cache scope/permission và không public-cache representation riêng tư.
19. Phải chứng minh **v1 vẫn giữ contract**, v2 có semantics/hành vi rõ, routing/cache/SDK/test và giai đoạn chuyển tiếp hoạt động.
20. **Không nhất thiết.** Nếu body/header không được consumer dùng và contract cho phép, có thể compatible. Nhưng phải đánh giá những consumer khác và lời hứa của endpoint.

## 39. Checklist trước khi công bố thay đổi API

- [ ] Đã liệt kê consumer và **chiều tương thích** cần giữ (client cũ ↔ server mới, producer ↔ consumer).
- [ ] Đã kiểm tra **schema/format/validation** cho request và response, không chỉ JSON parse.
- [ ] Đã xác định field mới, field removed, nullable, required, default và enum behavior.
- [ ] Đã kiểm tra **ý nghĩa**, đơn vị, timezone, rounding, ownership và invariant của dữ liệu cũ.
- [ ] Đã kiểm tra HTTP status, headers, error codes, `Location` và Problem Details.
- [ ] Đã kiểm tra sync/async workflow, state transitions, side effects và kết quả sau retry.
- [ ] Đã kiểm tra sort, pagination, filter, cursor và consistency semantics.
- [ ] Đã kiểm tra `PUT/PATCH`, `If-Match`, null/omission và atomic updates.
- [ ] Đã kiểm tra thay đổi scope/role/auth và không làm lộ dữ liệu ngoài quyền.
- [ ] Đã kiểm tra cache, ETag, Vary, freshness và tenant isolation.
- [ ] Đã kiểm tra idempotency key, retention, webhook/event IDs, retry và error outcomes.
- [ ] Đã kiểm tra batch/query size, quota, rate limiting và deadline khi có cam kết.
- [ ] Đã chạy schema diff **và** semantic/business fixtures **và** behavioral integration tests.
- [ ] Đã chạy compatibility matrix cho các tổ hợp client/server có thể cùng tồn tại.
- [ ] Đã có test với strict/tolerant decoders và SDK ngôn ngữ liên quan.
- [ ] Đã chạy test lỗi/timeout/concurrency khi thay đổi có side effect hoặc tính nhất quán.
- [ ] Đã xác định cách migrate consumer, rollout/canary, telemetry và rollback.
- [ ] Có changelog, deprecation/sunset policy và hướng dẫn chuyển đổi khi breaking.
- [ ] Không chỉ dựa vào SemVer, đường dẫn `/v2` hoặc tag schema để hứa tương thích.
- [ ] Đã ghi rõ **phạm vi bảo đảm** và các assumptions chưa được kiểm chứng.

**Kết luận:** **Tương thích cú pháp** giúp hai bên tiếp tục đọc đúng định dạng và cấu trúc, nhưng chưa đủ để bảo đảm tích hợp an toàn. **Tương thích ngữ nghĩa** bảo vệ ý nghĩa thật của field, enum, đơn vị và các bất biến nghiệp vụ; **tương thích hành vi** bảo vệ điều consumer quan sát khi gọi API, gặp lỗi, retry, phân trang, cập nhật hoặc nhận sự kiện. Một thay đổi chỉ thật sự an toàn khi các consumer được hỗ trợ vẫn **đọc đúng, hiểu đúng và hành động đúng** trong điều kiện bình thường lẫn sự cố. Vì vậy việc tiến hóa hợp đồng cần kết hợp schema diff, ví dụ nghiệp vụ, integration/fault tests, ma trận phiên bản và lộ trình expand–migrate–contract — thay vì chỉ tăng số version hoặc giữ JSON hợp lệ.
