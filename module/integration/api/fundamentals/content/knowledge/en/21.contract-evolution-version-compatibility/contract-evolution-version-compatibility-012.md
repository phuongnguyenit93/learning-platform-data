# Đánh giá tác động lên SDK, mã sinh tự động và client được triển khai lâu ngày

Một API có thể thay đổi theo cách mà backend đánh giá là “nhỏ”: thêm trường vào JSON, mở rộng một enum, đổi tên `operationId` trong OpenAPI hoặc thay cách xử lý lỗi. Request và response vẫn hợp lệ theo HTTP, các kiểm thử tích hợp mới đều đạt. Thế nhưng một ứng dụng iOS đã phát hành từ năm trước có thể crash khi gặp enum lạ; một SDK Java sinh lại từ OpenAPI có thể không còn biên dịch với mã gọi cũ; một thiết bị đặt tại nhà máy vẫn gửi payload phiên bản trước và không thể cập nhật ngay.

Đó là lý do **khả năng tương thích của API phải được kiểm tra từ góc nhìn những client thực sự đang tồn tại**, không chỉ so sánh hai bản tài liệu OpenAPI hoặc chạy test với client mới nhất. Hợp đồng bao gồm cú pháp dữ liệu, ngữ nghĩa, hành vi lỗi, cách xác thực và cả những giả định mà công cụ sinh mã đã đưa vào SDK.

Bài thuộc chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** trong module **INTEGRATION_API_FUNDAMENTALS**. Theo mục tiêu xây nền tảng thiết kế API như một hợp đồng giao tiếp giữa các hệ thống, bài học kết nối request-response, HTTP, kiểu dữ liệu, phiên bản, bảo mật, độ tin cậy, hiệu năng và nhu cầu tích hợp dài hạn.

Sau bài học, người học có thể phân biệt tương thích ở mức giao thức, source code, binary và ngữ nghĩa; đánh giá các thay đổi schema đối với SDK sinh mã; nhận diện rủi ro của enum, nullable, optional, discriminator, operation ID và kiểu số; xây chiến lược phát hành có client cũ tồn tại lâu ngày; và thiết kế kiểm thử, theo dõi, rollback có căn cứ.

## 1. “API không breaking” chưa đủ để kết luận client không breaking

Giả sử API trả trạng thái đơn hàng:

```http
GET /v1/orders/ord_801 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Bản đầu:

```json
{
  "id": "ord_801",
  "status": "pending",
  "totalMinor": 450000,
  "currency": "VND"
}
```

Một phiên bản server mới bắt đầu trả thêm `riskTier`:

```json
{
  "id": "ord_801",
  "status": "pending",
  "totalMinor": 450000,
  "currency": "VND",
  "riskTier": "medium"
}
```

Nhìn từ JSON, thêm một thuộc tính có vẻ an toàn cho client cũ. Nhưng mức độ an toàn phụ thuộc cách client hoạt động:

- Client giải mã linh hoạt và bỏ qua thuộc tính lạ: thường vẫn chạy.
- Client validate response bằng schema cũ với `additionalProperties: false`: có thể từ chối toàn bộ response.
- SDK có decoder cấu hình `failOnUnknownProperties`: có thể phát sinh exception.
- Client tự tính chữ ký/hash từ toàn bộ JSON theo giả định payload không đổi: có thể sai.
- Client có rule “mọi trường không biết đều là lỗi bảo mật”: hành vi thay đổi có chủ đích.
- SDK mới sinh từ schema mới có model constructor yêu cầu thêm tham số: **mã ứng dụng dùng SDK mới** có thể không biên dịch dù client cũ vẫn đọc response được.

Vì vậy đánh giá phải trả lời ít nhất hai câu khác nhau: **server mới có phục vụ client đã triển khai không?** và **SDK mới có còn tương thích với mã ứng dụng của người dùng SDK không?**

## 2. Năm lớp tương thích cần xem riêng

| Lớp | Câu hỏi kiểm tra | Ví dụ rủi ro |
|---|---|---|
| **Wire/HTTP compatibility** | Request cũ vẫn được chấp nhận và response vẫn có thể đọc? | Đổi path, method, media type, header, status |
| **Schema/data compatibility** | Kiểu, cấu trúc, bắt buộc/tùy chọn và giá trị vẫn đúng với decoder cũ? | Enum lạ, null mới, đổi integer thành string |
| **Source compatibility** | Mã ứng dụng đang dùng SDK có biên dịch sau khi nâng SDK? | Đổi tên method, tham số bắt buộc, constructor |
| **Binary/runtime compatibility** | Ứng dụng đã biên dịch còn nạp/chạy được với thư viện/runtime được cập nhật? | Thay chữ ký binary, ABI, deserialization |
| **Semantic/behavioral compatibility** | Cùng thao tác có giữ ý nghĩa và side effect cũ? | Thay cách tính tổng tiền, thứ tự phân trang, retry |

Một thay đổi có thể tương thích ở lớp này nhưng phá lớp khác:

- Giữ HTTP endpoint nhưng đổi `operationId` trong OpenAPI: **wire không đổi**, generated SDK có thể đổi tên hàm.
- Giữ JSON string nhưng thêm một giá trị enum: **kiểu JSON không đổi**, logic xử lý exhaustive của client có thể hỏng.
- Giữ 200 và schema cũ nhưng thay `totalMinor` từ “bao gồm thuế” sang “chưa tính thuế”: **schema không đổi**, ngữ nghĩa sai.
- SDK đổi cấu trúc model để xử lý nullable tốt hơn: **API không đổi**, mã gọi SDK có thể cần sửa.
- Server bỏ một header rate-limit quan trọng: body không đổi nhưng thuật toán retry/giới hạn tải của client có thể sai.

**Không dùng một nhãn “backward compatible” chung chung mà không nói rõ tương thích với ai, ở lớp nào và với phiên bản nào.**

## 3. Hai chiều tương thích của một lần thay đổi

Khi server và client nâng cấp không đồng thời, phải kiểm tra cả hai chiều.

| Kịch bản | Cần chứng minh | Khi nào thường gặp |
|---|---|---|
| **Client cũ → Server mới** | Server mới tiếp tục nhận request cũ và trả response client cũ dùng được | Mobile app, đối tác chưa nâng SDK |
| **Client mới → Server cũ** | SDK/client mới không gửi yêu cầu vượt khả năng server cũ khi rollout dần | Blue/green, canary, đa vùng, edge |
| **Client cũ → Server cũ** | Baseline vẫn hoạt động | Hồi quy/rollback |
| **Client mới → Server mới** | Tính năng mới hoạt động đầy đủ | Đích phát hành |

Nếu server API được triển khai toàn bộ trước client, chiều **client cũ → server mới** đặc biệt quan trọng. Với hệ thống nhiều vùng hoặc dịch vụ độc lập, **client mới → server cũ** cũng quan trọng vì server chưa được nâng đồng loạt.

Không nhất thiết mọi API phải hỗ trợ tất cả tổ hợp mãi mãi. Điều cần thiết là **công bố rõ cửa sổ tương thích** và kiểm thử đúng các tổ hợp đã cam kết.

### 3.1. Sơ đồ triển khai không đồng bộ

```mermaid
flowchart LR
  A["Client legacy v1.3"] --> G["Gateway / API"]
  B["Mobile v2.1"] --> G
  C["Partner SDK v3.0"] --> G
  D["Thiết bị offline v1.0"] --> G
  G --> E["Server release hiện tại"]
  G --> F["Server release đang rollout"]
```

Một deploy backend có thể tiếp nhận cùng lúc nhiều thế hệ request. Một bản mobile mới cũng không bảo đảm các bản đã cài trước đó biến mất khỏi mạng lưới ngay lập tức.

## 4. Cách OpenAPI trở thành API bề mặt của SDK

OpenAPI mô tả operation, parameter, request body, response, schema, media type và security. Code generator chuyển các mô tả đó thành **kiểu dữ liệu, hàm gọi, tên thuộc tính, serializer, exception, validation và documentation**.

Ví dụ OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
components:
  schemas:
    Order:
      type: object
      required: [id, status, totalMinor]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, paid, cancelled]
        totalMinor:
          type: integer
          format: int64
```

Một generator có thể sinh (tùy ngôn ngữ và công cụ):

```typescript
interface Order {
  id: string;
  status: "pending" | "paid" | "cancelled";
  totalMinor: number;
}

interface OrdersApi {
  getOrder(orderId: string): Promise<Order>;
}
```

Tên `getOrder` đến từ `operationId`. `enum` có thể thành union, enum class hoặc converter có bảng giá trị đóng. `required` có thể thành thuộc tính không optional, constructor bắt buộc hoặc validator runtime.

**OpenAPI là đầu vào codegen, nhưng output cụ thể không hoàn toàn do chuẩn OpenAPI quyết định.** Cùng spec có thể sinh SDK khác nhau giữa TypeScript, Java, Kotlin, C#, Swift, Go, giữa các generator, hoặc giữa các phiên bản/config của cùng generator. Vì thế không thể tuyên bố một thay đổi “an toàn với mọi SDK” chỉ dựa vào một diff của YAML.

## 5. “Thêm trường tùy chọn” có thực sự an toàn?

Một thay đổi thường được đánh giá có nguy cơ thấp là thêm trường response tùy chọn:

```yaml
Order:
  type: object
  required: [id, status, totalMinor]
  properties:
    id:
      type: string
    status:
      type: string
    totalMinor:
      type: integer
    discountCode:
      type: string
      description: Optional discount applied to the order.
```

Những điều cần kiểm tra:

1. Client cũ có bỏ qua field lạ hay validate response strict?
2. Schema cũ có `additionalProperties: false` hoặc decoder reject unknown field không?
3. Thuộc tính mới có làm thay đổi nghiệp vụ của các field cũ không?
4. SDK mới có thay đổi constructor, equals/hash, serialization hoặc equality check không?
5. Server cũ có bỏ qua field mới **nếu SDK mới gửi nó vào request** hay trả `400`?
6. Nếu data trả từ cache/CDN, body hoặc representation version có cập nhật đúng không?

Một số client cũ xem field lạ là lỗi. Với hệ thống đó, thêm field **không bảo đảm tương thích runtime**, dù OpenAPI diff coi là additive.

### 5.1. Phân biệt response addition với request addition

Một thuộc tính response mới **có thể** được old client bỏ qua. Nhưng nếu SDK mới cho phép người dùng đặt thuộc tính request mới, khi client mới gọi server cũ, server cũ có thể từ chối vì chưa biết field đó.

Do đó cần phân biệt:

| Thay đổi | Client cũ → Server mới | Client mới → Server cũ |
|---|---|---|
| Thêm response field | Thường ổn nếu parser tolerant | Không liên quan trực tiếp đến request |
| Thêm request field **tùy chọn** mà server mới chấp nhận | Request cũ thường vẫn hợp lệ | Client mới gửi field sẽ cần server có hỗ trợ |
| Thêm request field **bắt buộc** | Dễ breaking | Client mới có thể gọi server cũ tùy semantics |
| Thêm operation/endpoint | Không ảnh hưởng operation cũ nếu hành vi giữ nguyên | Client mới không thể gọi endpoint chưa deploy |
| Thêm response enum value | Client cũ có thể crash/không xử lý | SDK mới có thể hiểu giá trị nếu nhận từ server mới |

**Optional đối với request schema không có nghĩa mọi server cũ đều hiểu field đó.**

## 6. Required, optional, missing và null

Trong JSON, **trường không xuất hiện** và **trường có giá trị null** là hai trạng thái khác nhau:

```json
{"id":"ord_801"}
```

```json
{"id":"ord_801","closedAt":null}
```

```json
{"id":"ord_801","closedAt":"2026-11-27T10:00:00Z"}
```

OpenAPI 3.1 dùng JSON Schema semantics để mô tả sự khác biệt:

```yaml
type: object
required: [id]
properties:
  id:
    type: string
  closedAt:
    type:
      - string
      - 'null'
    format: date-time
```

Ở đây `closedAt` **có thể vắng mặt** vì không nằm trong `required`, và **có thể null** nếu xuất hiện vì type gồm `'null'`. Hai thuộc tính này độc lập.

Trong OpenAPI 3.0, nhiều tài liệu dùng `nullable: true`; khi chuyển sang OpenAPI 3.1 cần xem hành vi generator vì biểu diễn schema khác và không phải công cụ nào nâng cấp đầy đủ cùng lúc.

### 6.1. Thay đổi required/nullable và rủi ro

| Thay đổi | Rủi ro đối với client |
|---|---|
| Request optional → required | Client cũ không gửi field, server mới từ chối |
| Request required → optional | Thường dễ tiếp nhận request cũ, nhưng semantics default cần rõ |
| Response field luôn có → có thể vắng mặt | Client cũ truy cập trực tiếp/null dereference |
| Response non-null → nullable | Decoder/model strict có thể lỗi, logic nghiệp vụ đổi |
| Response nullable → non-null | Có thể tốt cho client, nhưng cần bảo đảm toàn bộ dữ liệu cũ đã được làm sạch |
| Thêm response required field | Old client tolerant có thể chạy; **SDK mới** có thể sinh constructor bắt buộc |
| Xóa response field | Client cũ có thể cần field đó để hoạt động |
| Thay `null` bằng `""` hoặc `0` | Không chỉ đổi cú pháp mà có thể đổi ý nghĩa nghiệp vụ |

Một mapper SDK có thể chuyển field vắng mặt và field null thành cùng một giá trị `null`, trong khi nghiệp vụ phân biệt “chưa cung cấp” với “đã xóa”. Khi thay hợp đồng, kiểm tra cả serialization khi **gửi request** và deserialization khi **đọc response**.

### 6.2. PATCH nhạy cảm với missing/null

Với `application/merge-patch+json`, trường vắng mặt và trường null thường mang tác dụng khác nhau: vắng mặt nghĩa là không thay đổi, null có thể là xóa thuộc tính theo ngữ nghĩa JSON Merge Patch. Nếu generated SDK tự serialize mọi field không được đặt thành `null`, một PATCH tưởng “chỉ đổi tên” có thể xóa dữ liệu khác.

Hợp đồng phải chỉ rõ media type, cách mã hóa optional/null và test payload thực tế do SDK sinh ra.

## 7. Enum mở rộng là rủi ro phổ biến nhất với client lâu ngày

Giả sử `status` ban đầu có ba giá trị:

```json
{"status":"pending"}
```

Server bắt đầu hỗ trợ trạng thái `chargeback_pending`. JSON vẫn là string, nhưng client Kotlin/Swift/TypeScript cũ có thể dùng enum đóng:

```typescript
type PaymentStatus = "pending" | "paid" | "failed";

function label(status: PaymentStatus): string {
  switch (status) {
    case "pending": return "Đang xử lý";
    case "paid": return "Đã thanh toán";
    case "failed": return "Thất bại";
  }
}
```

Nếu SDK runtime validator hoặc enum parser không chấp nhận `chargeback_pending`, lỗi có thể xảy ra ngay khi parse response. Nếu parser cho giá trị string đi qua nhưng ứng dụng giả định mọi nhánh switch đã đủ, giao diện có thể rơi vào trạng thái không xác định.

### 7.1. Thiết kế enum mở

Với một miền giá trị có thể mở rộng, client nên giữ raw value cho trường hợp chưa biết:

```typescript
type KnownStatus = "pending" | "paid" | "failed";

type ParsedStatus =
  | { kind: "known"; value: KnownStatus }
  | { kind: "unknown"; raw: string };

function parsePaymentStatus(raw: string): ParsedStatus {
  if (raw === "pending" || raw === "paid" || raw === "failed") {
    return { kind: "known", value: raw };
  }
  return { kind: "unknown", raw };
}
```

Ứng dụng có thể hiển thị “Trạng thái mới, cần cập nhật ứng dụng” thay vì crash; đồng thời **không tự quy giá trị unknown thành `paid` hay `failed`** khi đây là thông tin tài chính quan trọng.

Một số generator có tùy chọn tạo nhánh unknown/default. Cần xác minh **runtime decoder thật sự giữ giá trị lạ**, không chỉ có enum type đẹp trong source code.

### 7.2. Không phải enum nào cũng nên “mở”

Một tập `currency` hoặc security action type có thể cần validation chặt. Client không nên thực hiện một quyền/hành động không hiểu. Cách phù hợp:

- **Đọc response:** tolerant ở lớp parse nếu an toàn, có nhánh unknown rõ ràng.
- **Ra quyết định nghiệp vụ:** deny-by-default với quyền/trạng thái chưa hiểu.
- **Gửi request:** chỉ gửi giá trị enum được server công bố và hỗ trợ.
- **Giao diện:** hiển thị fallback hoặc hướng dẫn cập nhật, không tạo giả định nguy hiểm.

Tính mở của schema và tính chặt của quyết định nghiệp vụ **không mâu thuẫn** nếu được thiết kế đúng.

## 8. Kiểu số, ngày giờ, chuỗi và precision

Thay đổi kiểu nhìn có vẻ tương đương trong một ngôn ngữ có thể gây lỗi ở ngôn ngữ khác.

### 8.1. int64 và JavaScript

OpenAPI có thể mô tả:

```yaml
totalMinor:
  type: integer
  format: int64
```

Nhiều runtime JavaScript dùng `number` theo IEEE-754, chỉ biểu diễn **mọi số nguyên một cách chính xác** trong phạm vi từ `-9007199254740991` đến `9007199254740991`. Một generator có thể map int64 thành `number`, `string`, `bigint` hoặc wrapper tùy cấu hình. Nếu server tăng giá trị vượt mức chính xác mà client dùng `number`, tiền hoặc ID số có thể bị làm tròn.

Không tự đổi JSON number sang string mà cho rằng mọi client sẽ chấp nhận: đó là thay đổi **wire type**. Nếu cần chuyển đổi, phải thiết kế field mới/phiên bản mới hoặc cơ chế tương thích đã được kiểm thử.

### 8.2. Decimal và tiền tệ

Một API dùng `price: 12.34` có thể khiến client xử lý floating-point không phù hợp cho thanh toán. Thiết kế `amountMinor` + `currency` rõ hơn cho nhiều trường hợp, nhưng chuyển từ `price` sang `amountMinor` không phải thay đổi không ảnh hưởng:

- Đơn vị thay đổi (major vs minor).
- Kiểu, precision, rounding và trường bắt buộc có thể đổi.
- SDK model và validation thay đổi.
- Các client cũ vẫn tính toán theo `price`.

Khi tiến hóa, có thể cần **giai đoạn song song trường cũ/mới** và quy tắc nhất quán, trước khi deprecate.

### 8.3. Ngày giờ và timezone

`format: date-time` thường dẫn tới kiểu ngày khác nhau giữa ngôn ngữ. Các rủi ro:

- Có timezone offset hay không?
- Millisecond/microsecond precision được giữ chứ?
- Parser có chấp nhận UTC `Z` và offset hợp lệ?
- Chuyển từ date-only sang datetime có làm đổi ý nghĩa không?
- Sắp xếp so sánh thời điểm ở client có dựa vào chuỗi lexicographic không?

Đổi `"2026-11-27"` thành `"2026-11-27T10:00:00Z"` không chỉ thêm thông tin; có thể phá parser hoặc workflow ở client cũ.

## 9. Nested schema, union, discriminator và polymorphism

OpenAPI thường mô tả dữ liệu đa hình bằng `oneOf`, `anyOf`, `allOf` hoặc discriminator. Codegen có thể sinh sealed class, interface, union type hoặc class hierarchy.

Ví dụ:

```yaml
PaymentMethod:
  oneOf:
    - $ref: '#/components/schemas/CardMethod'
    - $ref: '#/components/schemas/BankTransferMethod'
  discriminator:
    propertyName: kind
    mapping:
      card: '#/components/schemas/CardMethod'
      bank_transfer: '#/components/schemas/BankTransferMethod'
```

Nếu server thêm loại `wallet`, một old SDK có thể:

- Không biết subtype mới và từ chối deserialize.
- Gắn vào default subtype sai.
- Gọi logic không tương thích.
- Làm hỏng exhaustive pattern matching trong ứng dụng.

**Thêm một nhánh union không chắc là additive an toàn đối với generated client**, nhất là khi runtime đóng danh sách subtype.

Khi dự kiến mở rộng, cân nhắc cơ chế `UnknownVariant` và lưu raw payload có giới hạn, đồng thời không thực thi hành động nhạy cảm nếu subtype chưa hiểu.

### 9.1. additionalProperties và strict decoders

`additionalProperties: false` hữu ích để ngăn nhận request field không được phép, nhưng nếu dùng nó để validate **mọi response từ server**, old client có thể từ chối response mới chỉ vì thêm field.

Có thể áp quy tắc bất đối xứng khi nghiệp vụ cho phép:

- **Request vào server:** validate chặt field, kiểu, quyền, giới hạn.
- **Response client đọc:** có thể chấp nhận field lạ nhưng kiểm tra chặt field cốt lõi, loại dữ liệu và an toàn nghiệp vụ.

Không vì “tolerant reader” mà chấp nhận giá trị sai kiểu hoặc thực thi enum lạ. Mục tiêu là thích nghi với mở rộng hợp đồng, không bỏ qua xác thực dữ liệu quan trọng.

## 10. operationId, tên schema và API bề mặt của SDK

Thay đổi:

```yaml
# OpenAPI cũ
get:
  operationId: getOrder
```

Sang:

```yaml
# OpenAPI mới, cùng path/method/response
get:
  operationId: retrieveOrder
```

Có thể không đổi **một byte HTTP nào**, nhưng generator đổi tên method:

```typescript
// SDK cũ
await ordersApi.getOrder("ord_801");

// SDK mới có thể sinh
await ordersApi.retrieveOrder("ord_801");
```

Đối tác nâng SDK và chạy build có thể gặp lỗi compile. Các thay đổi tương tự:

| Thay đổi spec/generator | HTTP wire | SDK có thể bị ảnh hưởng |
|---|---|---|
| Đổi `operationId` | Không | Tên method |
| Đổi tên schema/components | Không | Tên model/class |
| Đổi tên parameter trong spec | Có thể không | Tên tham số hoặc named arguments |
| Đổi `tags` | Không | Nhóm API/class namespace |
| Đổi tên property JSON và có alias server | Có thể server hỗ trợ cả hai | Model property, serialization |
| Đổi required flag | Có thể chỉ ở schema | Signature, constructor, compile/runtime validation |
| Thay codegen generator/version | Không | Toàn bộ public SDK surface |
| Đổi cấu hình nullable/enum mapping | Không | Kiểu, parser, constructor |
| Đổi package/namespace | Không | Import, dependency resolution |

**OpenAPI diff không bắt được mọi breaking change trong SDK.** Cần build các fixture ứng dụng thực sự dùng SDK và so sánh public API được sinh.

### 10.1. Nguyên tắc ổn định cho code generation

- Đặt `operationId` có chủ đích và tránh đổi không cần thiết.
- Đặt tên schema/model ổn định; đừng tự “dọn đẹp” trong cùng release nếu sẽ phá public SDK.
- Pin phiên bản generator, template, cấu hình serialization và toolchain.
- Ghi nhận provenance: spec commit, generator version, output artifact và checksum.
- Review diff **của code đã sinh**, không chỉ diff OpenAPI.
- Chạy compiler/typechecker và test serialization với nhiều ngôn ngữ khách hàng dùng.
- Nếu buộc đổi tên, cân nhắc alias/deprecation ở SDK để giữ source compatibility trong giai đoạn chuyển tiếp.

## 11. SDK có vòng đời riêng với API server

Một hệ thống có ít nhất hai loại phiên bản:

1. **API contract/server version:** xác định giao thức và hành vi endpoint.
2. **SDK package version:** xác định public methods, models, dependencies và runtime support.

Hai phiên bản **không cần bằng số nhau**. Một API `v1` có thể được truy cập bằng nhiều bản SDK `1.x`, `2.x` tùy công cụ, thiết kế và semantic versioning của package.

Ví dụ:

| Thành phần | Phiên bản minh họa | Mục đích |
|---|---|---|
| HTTP API | `/v1/orders` | Namespace contract trên wire |
| OpenAPI tài liệu | `1.8.0` | Phiên bản mô tả được phát hành |
| TypeScript SDK | `3.4.1` | Package, API typings và runtime |
| Java SDK | `2.9.0` | Package và dependency Java |
| Mobile ứng dụng | `5.2.0` | Bản client đã phát hành tới người dùng |

**Nâng major SDK không tự có nghĩa server API phải nâng URI major**; và đổi URI major không tự đảm bảo client cũ được hỗ trợ mãi. Mỗi bên cần chính sách release/deprecation riêng.

### 11.1. Source, binary và runtime trong từng hệ sinh thái

- **TypeScript:** type errors có thể xuất hiện ngay cả khi JavaScript runtime vẫn parse response.
- **Java/Kotlin:** đổi method/class signature hoặc generics có thể phá compile; thay binary mà không rebuild có thể gây lỗi linkage.
- **Swift/iOS:** public API của framework và kiểu Codable ảnh hưởng compile, decoding; việc người dùng chưa update app làm client cũ tiếp tục tồn tại.
- **C#/.NET:** thay public surface, nullable annotations, enum converters và target framework ảnh hưởng clients.
- **Go:** đổi struct field type, package path hoặc method signature phá compile; JSON decoder strict/tolerant là cấu hình cụ thể.
- **Python:** dynamic runtime tránh một số compile errors nhưng có thể phát sinh lỗi lúc decode/import, đổi tên thuộc tính hoặc kiểu.

Không giả định “SDK được sinh bằng một máy công cụ duy nhất nên các ngôn ngữ có hành vi giống nhau”.

## 12. Client triển khai lâu ngày có ràng buộc đặc biệt

Client không phải lúc nào cũng là web app được deploy cùng ngày với server. Một số tồn tại nhiều năm:

| Loại client | Ràng buộc | Rủi ro |
|---|---|---|
| Ứng dụng di động | Người dùng có thể tắt auto-update, thiết bị không được hỗ trợ bản mới | Enum/parser cũ vẫn chạy |
| Thiết bị IoT/kiosk | Firmware nâng cấp theo đợt, có thể offline dài | TLS/certificate, schema và endpoint cũ |
| Desktop software tại doanh nghiệp | Chu kỳ phê duyệt IT dài, ít quyền update | SDK/runtime lỗi thời |
| Hệ thống đối tác B2B | Thay đổi cần ký hợp đồng, UAT và lịch triển khai | Không thể nâng theo lịch server |
| App nhúng trong thiết bị công nghiệp | Mạng hạn chế, cửa sổ bảo trì ít | Không thể đổi auth/schema nhanh |
| Script/batch lâu năm | Có thể không có owner rõ ràng | Lỗi âm thầm khi field/mã lỗi đổi |
| Client offline đồng bộ sau nhiều tháng | Dữ liệu local và request cũ được gửi muộn | Migration, schema và idempotency TTL |

Một chính sách “deprecate 30 ngày rồi xóa” có thể không phù hợp với đối tác cần quý sau mới nâng cấp. Nhưng cũng không thể cam kết hỗ trợ vĩnh viễn một API thiếu bảo mật.

**Thời hạn chuyển đổi phải dựa trên bằng chứng về client đang dùng, rủi ro thay đổi và nghĩa vụ hỗ trợ**, không chỉ dựa vào nhãn version.

### 12.1. Offline queue và request được ghi từ trước

Client offline có thể ghi một request ở dạng JSON cũ vào queue rồi gửi sau khi server đã được nâng:

```json
{
  "commandId": "cmd_2024_501",
  "type": "create_order",
  "payload": {
    "sku": "SKU-001",
    "count": 2
  }
}
```

Trong API mới, server dùng `quantity` thay `count`. Một app mới có thể biết tên `quantity`, nhưng queue cũ vẫn có `count` và được phát lại khi có mạng. Để an toàn, cần:

- Định nghĩa phiên bản và migration cho payload đã lưu cục bộ.
- Hoặc server chấp nhận alias cũ trong cửa sổ được công bố.
- Giữ ID ý định/idempotency để không tạo hai đơn khi queue được gửi lại.
- Phân biệt `createdAt` của ý định và thời điểm request thực sự đến server.
- Không xóa/hạ version của message chưa gửi mà không bảo toàn tác dụng nghiệp vụ.

Đây là lý do kiểm thử chỉ “cài app mới rồi gọi API mới” thường bỏ sót lỗi.

## 13. Thay đổi có thể phá hợp đồng dù JSON không đổi

Không phải mọi breaking change nằm trong OpenAPI schema.

### 13.1. Semantic change

Ví dụ `totalMinor` vẫn là integer, nhưng server đổi từ “đã bao gồm thuế” sang “chưa bao gồm thuế”. Client cũ tính tổng phải trả hoặc hiển thị hóa đơn sẽ sai dù JSON parse được.

Cần công bố rõ:

- Đơn vị và cách làm tròn tiền.
- Timezone và cách hiểu mốc thời gian.
- Null/missing semantics.
- Default của filter và sort.
- Tính ổn định của pagination.
- Số lần thực thi tác dụng phụ và retry.
- Độ mới dữ liệu/caching.
- Trạng thái cuối của workflow bất đồng bộ.

### 13.2. Thay HTTP status

Một operation tạo báo cáo trước đây trả `201 Created` kèm body kết quả, giờ trả `202 Accepted` kèm job ID:

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job_81
Content-Type: application/json

{"jobId":"job_81","status":"queued"}
```

Đây là thay đổi hành vi lớn. Client cũ có thể coi mọi `2xx` là thành công cuối, tìm trường `reportUrl` và crash hoặc hiển thị link không tồn tại. Cần migration rõ ràng; không nên đổi đồng bộ → bất đồng bộ trên cùng contract mà không xét client.

### 13.3. Mã lỗi và retry

Đổi `409 CONFLICT` thành `422 UNPROCESSABLE_CONTENT` có thể khiến SDK sinh exception khác; thay `429 Retry-After` bằng 500 chung làm SDK retry sai. Không chỉ response schema, **HTTP status, headers, error.type/code và retry semantics** cũng là hợp đồng.

### 13.4. Auth và bảo mật

Thay cơ chế authentication, OAuth scope, token audience hoặc cách ký request có thể làm client cũ bị `401/403`. Việc thu hồi phương thức yếu là cần thiết khi có rủi ro, nhưng phải có:

- Thống kê client thực sự còn dùng cơ chế cũ.
- Kế hoạch hỗ trợ luân chuyển credentials/keys và thông báo.
- Khả năng nâng thư viện TLS/certificate trên thiết bị lâu ngày.
- Chính sách transition và điều kiện chặn khi bắt buộc bảo mật.
- Không tiếp tục duy trì thuật toán yếu vô hạn chỉ để “giữ tương thích”.

**Khả năng tương thích không được đánh đổi bằng cách tắt xác minh TLS, bỏ authorization hay chấp nhận token thiếu kiểm tra.**

## 14. Ma trận đánh giá thay đổi schema và SDK

Bảng dưới là **điểm khởi đầu để review**, không phải phép chứng minh tự động. Rủi ro còn phụ thuộc client cụ thể, serializer, generator và semantics.

| Thay đổi | Old client → new server | SDK sinh lại | Đánh giá |
|---|---|---|---|
| Thêm endpoint mới | Ít ảnh hưởng client cũ | Thêm API method | Thường additive |
| Thêm optional response field | Có thể fail với strict unknown field | Thêm property/model shape | Cần test |
| Thêm required response field | Old client có thể bỏ qua; strict decoder có thể fail | Constructor/model có thể thay đổi | Cần test |
| Xóa response field | Old client có thể thiếu dữ liệu | Type/property bị xóa | Rủi ro cao |
| Đổi response field thành nullable | Parser cũ có thể null-dereference | Type mới có null | Rủi ro cao |
| Thêm optional request field | Request cũ thường hợp lệ | Signature/model đổi | Kiểm tra server cũ với client mới |
| Thêm required request field | Client cũ bị từ chối | Method/request type đổi | Breaking thường gặp |
| Siết `minLength`, `maximum`, `pattern` | Payload cũ có thể bị từ chối | Validator mới chặt hơn | Breaking với dữ liệu cũ |
| Mở rộng giá trị enum response | Old client có thể không hiểu | Exhaustive switch/parser | Rủi ro đáng kể |
| Xóa/đổi tên enum value | Old client fail hoặc hiểu sai | Enum symbol biến mất | Breaking |
| Đổi type string → integer | Decoder cũ fail | Type mới khác | Breaking |
| Đổi `format`, precision | Parser/tooling có thể khác | Mapping kiểu đổi | Cần test đa ngôn ngữ |
| Đổi schema name/operationId | Wire có thể giữ nguyên | Public symbols đổi | Breaking ở SDK |
| Thêm union/discriminator subtype | Old decoder không có subtype | Sealed union thay đổi | Rủi ro đáng kể |
| Đổi default sort/filter | Old client nhận dữ liệu khác | Có thể không thấy trong diff | Semantic breaking |
| Thay `200` bằng `202` | Client chờ kết quả cũ bị sai | Response type/branch đổi | Breaking |
| Đổi OAuth scope | Caller cũ có thể bị 403 | Auth config có thể đổi | Breaking nhưng có thể cần vì an toàn |
| Thay header `Retry-After`/ETag | Retry/cache logic thay đổi | HTTP middleware khác | Cần test vận hành |
| Bỏ một API version cũ | Client còn dùng ngừng hoạt động | SDK cũ không gọi được | Breaking có chủ đích |

Đặc biệt phải xem **nội dung lỗi, giới hạn lưu lượng, thời gian chờ, idempotency và hành vi song song** vì chúng không phải lúc nào cũng thể hiện đủ trong schema diff.

## 15. Quản lý một bản thay đổi bằng “expand → migrate → contract”

Một chiến lược hữu ích là tách rollout thành ba giai đoạn. Ví dụ đổi request field `count` thành `quantity`.

### 15.1. Expand: server hỗ trợ hợp đồng cũ và mới

Server tạm chấp nhận cả hai field theo quy tắc được định nghĩa:

```json
{"sku":"SKU-001","count":2}
```

```json
{"sku":"SKU-001","quantity":2}
```

Nếu client gửi cả hai, backend **không được tự ý chọn ngẫu nhiên**. Có thể từ chối khi giá trị mâu thuẫn, hoặc áp một chính sách ưu tiên đã công bố. Với trường tiền/đơn vị, nên thận trọng tránh silent conversion.

Trong giai đoạn expand, cần giữ kết quả và side effect thống nhất, không tạo hai loại đơn hoặc hai luồng xử lý khác nhau vì tên field khác.

### 15.2. Migrate: nâng SDK và client

- Sinh SDK hỗ trợ trường mới.
- Giữ alias `count` có deprecation annotation ở SDK nếu có thể.
- Cập nhật ví dụ, hướng dẫn và contract test.
- Cập nhật các client chủ động: web, mobile, batch, đối tác.
- Di chuyển payload offline lưu từ phiên bản cũ.
- Đo lượng request còn dùng field cũ theo tenant/client cohort trong giới hạn privacy.
- Theo dõi tỷ lệ `400/422`, lỗi deserialize, retry bất thường và tác dụng phụ.

Chỉ tuyên bố migrate xong khi **các client thuộc phạm vi hỗ trợ** đã có khả năng sử dụng hợp đồng mới hoặc có biện pháp tương thích rõ.

### 15.3. Contract: ngừng hỗ trợ trường cũ có kiểm soát

Sau khi đạt điều kiện đã cam kết, có thể ngừng chấp nhận `count`. Nhưng bước này cần:

- Thông báo và tài liệu thời hạn rõ ràng.
- Bằng chứng đo lưu lượng còn sử dụng và danh sách bên chưa nâng.
- Chính sách ngoại lệ/extended support khi phù hợp.
- Phương án rollback hoặc compatibility adapter trong cửa sổ an toàn.
- Quyết định chấp nhận rủi ro với client không thể nâng.
- Không vô tình xóa khả năng xử lý request đang nằm trong offline queue mà hệ thống vẫn hứa hỗ trợ.

```mermaid
flowchart LR
  A["Expand: hỗ trợ old + new"] --> B["Migrate: SDK + client + payload queue"]
  B --> C{"Tỷ lệ nâng cấp / điều kiện đáp ứng?"}
  C -->|Chưa| B
  C -->|Có| D["Contract: deprecate rồi gỡ old theo chính sách"]
  D --> E["Quan sát lỗi và khả năng rollback"]
```

Đôi khi cần tạo **API version mới** thay vì alias trên cùng endpoint, đặc biệt khi ý nghĩa nghiệp vụ đổi lớn, dữ liệu không thể chuyển tương đương hoặc lỗi chồng chéo của hai contract khó kiểm soát.

## 16. Phiên bản ở URI, header và media type

Một API có thể version theo URI:

```http
GET /v1/orders/ord_801 HTTP/1.1
```

Và phiên bản mới:

```http
GET /v2/orders/ord_801 HTTP/1.1
```

Hoặc dùng header/media type theo contract. Không có cách duy nhất luôn đúng, nhưng mỗi cách ảnh hưởng client SDK, caching, routing, metrics và quy trình nâng cấp.

| Lựa chọn | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| URI version `/v1`, `/v2` | Dễ nhìn, route/monitor/cache phân biệt | Phải vận hành nhiều contract/song song |
| Version trong media type | Giữ URI ổn định | Client/SDK/proxy phải xử lý negotiation đúng |
| Header version riêng | Linh hoạt | Dễ bị bỏ sót trong cache key/gateway/SDK |
| Không đổi major, mở rộng tương thích | Ít phân mảnh | Đòi giữ đúng tương thích ngược |

**Thêm `/v2` không tự giải quyết di trú.** Client v1 vẫn tiếp tục tồn tại và cần được hỗ trợ theo chính sách; shared data và webhook có thể phải phục vụ hai thế hệ schema khác nhau.

### 16.1. Server adapter cho legacy

Một số hệ thống có thể dùng compatibility adapter:

```text
Client v1 ---> API v1 facade ---> Domain service hiện tại
Client v2 ---------------------> Domain service hiện tại
```

Adapter chuyển đổi schema cũ sang model nội bộ mới và mapping ngược response. Nó phải preserve:

- ID và ý nghĩa nghiệp vụ.
- Phân quyền tenant và field.
- Đơn vị số/tiền và timezone.
- HTTP status/error contract.
- Idempotency và retry semantics.
- Các trường nhạy cảm không được lộ ở v1.

Adapter chỉ nên là **lớp tương thích được kiểm thử**, không phải nơi âm thầm đổi nghĩa thao tác.

## 17. Deprecation và Sunset: thông báo không đủ nếu thiếu đo lường

Một endpoint có thể được đánh dấu deprecated trong tài liệu hoặc OpenAPI:

```yaml
get:
  operationId: listLegacyOrders
  deprecated: true
  responses:
    '200':
      description: Legacy order list
```

Đánh dấu deprecated là tín hiệu để người phát triển tránh dùng trong tương lai; **nó không nâng cấp ứng dụng đã triển khai**. Các client lâu ngày chỉ biết endpoint đang chạy, không thường xuyên đọc tài liệu.

Một chương trình ngừng hỗ trợ cần:

1. Xác định đối tượng bị ảnh hưởng và khả năng liên hệ họ.
2. Công bố lộ trình thay thế, đường nâng cấp và thời hạn.
3. Cung cấp SDK, test fixture và migration guide đủ sớm.
4. Theo dõi sử dụng endpoint/version cũ và lỗi sau phát hành.
5. Đặt tiêu chí có thể gỡ hoặc phải gia hạn hỗ trợ.
6. Có phương án phản ứng khi phát hiện client quan trọng còn phụ thuộc.

HTTP có các cơ chế truyền thông trạng thái deprecation/sunset như `Deprecation` và `Sunset`. Khi dùng, cần tuân theo đặc tả và cú pháp header tương ứng; không giả định mọi client tự phản ứng hoặc tự dừng khi nhìn thấy header.

### 17.1. Không dựa chỉ vào User-Agent

`User-Agent` hoặc `X-SDK-Version` giúp phân loại, nhưng:

- Có thể thiếu, bị sửa, hoặc giả mạo.
- Một SDK version có thể bị nhúng trong ứng dụng khác với chu kỳ phát hành riêng.
- Một client có thể gửi thông qua proxy/gateway thay đổi header.
- Không được coi header khai báo version là credential/authorization.
- Không nên thu thập dữ liệu định danh người dùng vượt nhu cầu quan sát.

Dùng kết hợp telemetry đáng tin, client application identity, owner registry, hợp đồng B2B và thông tin rollout; bảo vệ dữ liệu theo chính sách riêng tư.

## 18. Quan sát client đang dùng phiên bản nào

Một API công khai khó biết chính xác toàn bộ client đã deploy. Tuy vậy, có thể theo dõi các nhóm:

| Dữ liệu | Công dụng | Giới hạn |
|---|---|---|
| Endpoint/version usage | Biết `/v1` còn được gọi | Không biết client offline chưa gọi trong kỳ |
| SDK version header | Xác định nhóm SDK cũ | Có thể thiếu/không đáng tin |
| App/client identity từ auth | Liên hệ owner đối tác | Phải bảo vệ dữ liệu và quyền |
| Thống kê `400/422`/deserialize errors qua SDK telemetry | Phát hiện thay đổi phá schema | Không phải mọi app gửi telemetry |
| Tỷ lệ lỗi theo operation/client cohort | Cảnh báo canary breaking | Cần baseline |
| Offline device last-seen | Thấy quần thể lâu không kết nối | Chưa biết họ sẽ kết nối khi nào |
| Contract test của đối tác | Đo kỳ vọng dữ liệu theo khách hàng | Không thay thế production observation |
| Inventory ứng dụng tích hợp | Lập kế hoạch liên hệ/nâng cấp | Có thể stale, cần duy trì |

Một client không xuất hiện trong log 30 ngày **không có nghĩa đã bị gỡ**. Thiết bị offline, jobs hàng quý hoặc môi trường dự phòng có thể chỉ gọi API sau nhiều tháng.

### 18.1. Cần xác định “mức độ phủ” của rollout

Ví dụ một dashboard báo “95% request dùng SDK mới” nhưng 5% còn lại là giao dịch tài chính quan trọng của một đối tác lớn. Dựa vào số request thuần có thể khiến nhóm vận hành ngừng API cũ quá sớm.

Nên phân tích theo:

- Số client application/tenant quan trọng.
- Loại operation và độ rủi ro nghiệp vụ.
- Tần suất giao dịch và SLO.
- Chu kỳ online/offline.
- Khả năng liên hệ owner và xác nhận đã nâng.
- Nghĩa vụ hợp đồng, an toàn và pháp lý.

Không có một ngưỡng phần trăm cố định phù hợp cho mọi API.

## 19. Kiểm thử contract theo ma trận phiên bản

Một build chỉ kiểm tra **SDK mới → Server mới** chưa bảo đảm tương thích. Nên có ma trận:

| Client/SDK | Server cũ | Server mới | Mục tiêu |
|---|---|---|---|
| Legacy mobile | Baseline | **Bắt buộc test** trong cửa sổ hỗ trợ | Có parse enum mới? |
| SDK TypeScript cũ | Baseline | **Bắt buộc test** | Tolerant response decoder? |
| SDK Java cũ | Baseline | **Bắt buộc test** | Unknown fields/enum? |
| SDK mới | Test khi rollout hỗn hợp | Target | Hành vi ổn định |
| Offline payload cũ | Gửi tới server cũ | **Replay vào server mới** | Alias/migration/idempotency |
| Webhook consumer cũ | Event schema cũ | Event schema mới | Union, event type, ordering |

Các bài kiểm thử nên bao phủ:

1. Serialize request từ SDK thực sự sinh ra.
2. Deserialize response JSON thật từ server mới bằng SDK cũ.
3. Compile ứng dụng mẫu với SDK mới để phát hiện source breaking.
4. Nếu hệ sinh thái yêu cầu, kiểm tra binary compatibility.
5. Thử lỗi HTTP, retry, backoff, paging, auth và cache.
6. Test nghiệp vụ với field thiếu/null/enum unknown/number lớn.
7. Test proxy/CDN, webhook và tương tác giữa versions.
8. Test offline queue tạo trước khi nâng SDK rồi phát lại sau nâng.

### 19.1. Consumer-driven contract tests

Consumer-driven contract testing cho phép client/đối tác thể hiện kỳ vọng vào endpoint: họ dùng trường nào, status nào, loại dữ liệu nào và tương tác ra sao. Provider chạy lại các hợp đồng đó khi thay đổi.

Ưu điểm:

- Phát hiện một số breaking changes gần với nhu cầu consumer thật.
- Tránh việc chỉ dựa vào một OpenAPI schema “lý tưởng”.
- Bổ sung dấu vết client owner và tương tác quan trọng.

Giới hạn:

- Không consumer nào cam kết đã mô tả đủ mọi trạng thái runtime.
- Không tự bắt lỗi enum nếu fixture không có giá trị mới.
- Không chứng minh performance, concurrency và bảo mật.
- Cần phân biệt provider acceptance tests với test logic client.

**Consumer contract test là bằng chứng bổ trợ, không thay thế kiểm thử client thực tế trên nhiều runtime.**

## 20. Schema diff và SDK diff cần chạy cả hai

Một pipeline thay đổi API có thể có:

```mermaid
flowchart TD
  A["Thay OpenAPI / server behavior"] --> B["OpenAPI/schema diff"]
  A --> C["Generate SDK theo toolchain pin"]
  C --> D["Source/binary API diff của SDK"]
  C --> E["Compile client fixtures"]
  A --> F["Provider/consumer contract tests"]
  A --> G["Semantic/regression tests"]
  B --> H["Review tương thích"]
  D --> H
  E --> H
  F --> H
  G --> H
  H --> I{"Đạt policy?"}
  I -->|Có| J["Canary / rollout + monitor"]
  I -->|Không| K["Thiết kế adapter/version mới/migration"]
```

### 20.1. Một diff tool không hiểu hết ngữ nghĩa

Một tool có thể kết luận “thêm field optional” là non-breaking theo quy tắc cấu trúc. Nhưng nó không biết:

- Parser cũ có `failOnUnknownProperties`.
- Client nào switch exhaustive enum.
- Server đổi ý nghĩa của `totalMinor`.
- SDK model rename do đổi generator template.
- Client offline queue còn payload cũ.
- Một idempotency key sẽ bị sinh mới do thay SDK behavior.

Do đó cần manual review những thay đổi nhạy cảm, có **risk register** hoặc mô tả tác động, không chỉ một nhãn xanh/đỏ của linter.

### 20.2. Reproducible SDK builds

Khi codegen output khác giữa hai máy, rất khó phân biệt thay đổi contract với thay đổi toolchain. Nên lưu:

- OpenAPI commit/hash hoặc artifact version.
- Generator version.
- Config/template của generator.
- Runtime/dependency constraints.
- Source diff và public API diff của SDK.
- Test results và artifact checksum.
- Ghi chú phát hành và phiên bản SDK tương ứng.

Những giá trị này giúp rollback, đối soát lỗi và giải thích vì sao một SDK sinh ra kiểu khác dù HTTP contract không đổi.

## 21. Thiết kế client chống chịu nhưng không bỏ qua lỗi quan trọng

Một client tốt có thể **tolerant khi đọc field lạ**, nhưng **strict khi ra quyết định nguy hiểm**.

Ví dụ payment status mới:

```typescript
type PaymentUiState =
  | { kind: "pending" }
  | { kind: "paid"; receiptId: string }
  | { kind: "failed"; reason?: string }
  | { kind: "unsupported_status"; rawStatus: string };

function mapPayment(data: {
  status: string;
  receiptId?: string;
  reason?: string;
}): PaymentUiState {
  switch (data.status) {
    case "pending":
      return { kind: "pending" };
    case "paid":
      if (!data.receiptId) {
        return { kind: "unsupported_status", rawStatus: data.status };
      }
      return { kind: "paid", receiptId: data.receiptId };
    case "failed":
      return { kind: "failed", reason: data.reason };
    default:
      return { kind: "unsupported_status", rawStatus: data.status };
  }
}
```

Đoạn mã không “tự đoán” rằng unknown nghĩa là thất bại hoặc thành công. Với thanh toán, điều đó tránh hiển thị kết quả tài chính sai. Nếu cần cập nhật logic sau khi nhận unknown, client có thể hiển thị trạng thái trung tính, gọi endpoint trạng thái hiện tại hoặc yêu cầu nâng phiên bản.

### 21.1. Không che một breaking change bằng fallback nguy hiểm

Các fallback nên tránh:

- Trạng thái `unknown` → coi là `paid`.
- Scope/permission lạ → cho phép hành động.
- Field amount thiếu → mặc định 0 và thực hiện chuyển tiền.
- HTTP status không hiểu → retry POST bằng key mới.
- Ngày giờ sai format → lấy thời gian local hiện tại cho deadline giao dịch.
- Unknown subtype → ép thành loại đầu tiên trong union.

**Tolerant parsing không đồng nghĩa bỏ qua business invariants và bảo mật.**

## 22. Rollout an toàn: canary, feature gate và khả năng đảo ngược

Một thay đổi schema hoặc behavior nên có chiến lược phát hành:

1. **Prepare:** đánh giá thay đổi, đối tượng ảnh hưởng và bản SDK cũ.
2. **Expand:** server chấp nhận dữ liệu/hành vi cũ và mới nếu có thể.
3. **Generate:** phát SDK mới có alias/deprecation phù hợp.
4. **Test:** chạy ma trận SDK, consumer contracts và offline queue.
5. **Canary:** rollout với nhóm được kiểm soát, theo dõi lỗi theo cohort.
6. **Gradual rollout:** tăng dần khi số liệu ổn định.
7. **Deprecate:** công bố lộ trình bỏ hỗ trợ cũ.
8. **Contract:** gỡ behavior cũ chỉ khi điều kiện phù hợp.
9. **Monitor and respond:** theo dõi sau gỡ, có kế hoạch phục hồi.

### 22.1. Feature flag không thay thế contract

Một feature flag có thể ngăn server trả enum mới cho các client chưa sẵn sàng, hoặc chỉ bật response field mới theo API version. Nhưng phải bảo đảm **server biết client nào được hỗ trợ** bằng cơ chế đáng tin, không chỉ nhận một header version do caller tự khai để truy cập quyền cao hơn.

Ngoài ra, tắt flag sau khi **đã phát sinh dữ liệu kiểu mới** có thể không khôi phục trạng thái cũ. Cần nghĩ tới **data rollback**, không chỉ code rollback.

### 22.2. Rollback không thể đảo mọi thứ

Nếu server mới tạo resource type mà SDK cũ không hiểu, rollback code có thể không làm dữ liệu mới biến mất. Nếu đã đổi đồng nhất amount units, việc rollback schema có thể gây nhầm tiền.

Do đó, nên tránh triển khai **breaking data write** trước khi mọi reader quan trọng đã sẵn sàng, hoặc cung cấp schema/adapter tương thích qua giai đoạn chuyển tiếp.

## 23. Bộ test tình huống thực tế

| Ca kiểm thử | Thiết lập | Kỳ vọng |
|---|---|---|
| Thêm response field | SDK cũ strict/tolerant | Biết rõ client nào từ chối field lạ |
| Thêm enum response value | SDK cũ nhận `chargeback_pending` | Không crash; fallback an toàn hoặc policy blocking rõ |
| Optional → required request | Client cũ không gửi field | Không rollout phá hợp đồng trong cửa sổ hỗ trợ |
| Non-null → nullable response | Client cũ truy cập property | Phát hiện null dereference |
| Missing vs null | Merge PATCH từ SDK | Không vô tình xóa field |
| Đổi integer → string | Old decoder | Bắt breaking wire type |
| int64 vượt safe integer JS | TypeScript SDK | Không làm tròn ID/tiền ngoài ý muốn |
| Đổi date-time precision/zone | Java/Swift/JS parsers | Giá trị đúng khi parse và serialize |
| Thêm oneOf subtype | Old sealed union | Có xử lý unknown variant |
| Đổi operationId | Regenerate SDK | Source diff/compile fixture phát hiện rename |
| Đổi schema name | Regenerate Java/TS | Imports/models cũ không biến mất vô chủ đích |
| Upgrade generator version | Giữ nguyên OpenAPI | Phát hiện generated output breaking |
| Đổi default sort | Client offset pagination | Không bỏ/trùng do ngữ nghĩa mới bị bất ngờ |
| Đổi 201 → 202 | Old client | Không coi accepted là completed |
| Thay 409 error code | Old retry policy | Không retry nhầm nghiệp vụ |
| Thay auth scope | Old token | Có lộ trình migration, không bypass security |
| Hai server versions cùng chạy | New SDK gọi old server | Nhận lỗi có kiểm soát/feature gate |
| Legacy client gọi new server | Nhiều SDK generations | Contract cũ còn hoạt động |
| Offline request cũ | Queue từ bản trước phát lại | Có alias/migration và idempotency |
| SDK mới + body cũ | Deserialize data lịch sử | Field default/null handling đúng |
| Webhook event type mới | Legacy consumer | Quarantine/unknown policy, không side effect sai |
| CDN cache response theo version | Nhiều phiên bản client | Không phục vụ sai schema/tenant |
| Deprecation header | Legacy client | Không giả định client tự nâng cấp |
| Rollback server | Dữ liệu mới đã ghi | Old server đọc được hoặc rollback policy chặn |
| Canary cohort | Chỉ một nhóm dùng schema mới | Theo dõi lỗi chính xác theo nhóm |
| Thiết bị lâu không online | Kết nối sau nhiều tháng | Chính sách support/migration như cam kết |
| Permission thay đổi | SDK cũ tiếp tục gọi | Không giảm mức bảo mật để giữ tương thích |
| Traffic spike do retry | SDK mới đổi retry default | Không gây nhân lưu lượng hoặc double side effect |

### 23.1. Test bằng payload và binary thật

Một bài test có giá trị cao nên lấy:

- Payload do **SDK version cũ thực tế sinh ra**.
- Binary/mobile build thực đã được phát hành khi có thể kiểm thử.
- Contract/fixture từ đối tác đang dùng.
- Model và parser runtime tương ứng (không chỉ kiểu TypeScript).
- Dữ liệu lịch sử/offline queue và trạng thái phiên.
- Response lỗi, 429/503, request timeout và idempotency edge cases.

Mock dựng thủ công có thể bỏ qua serializer behavior của SDK sinh mã. Ví dụ người viết test nghĩ optional field bị bỏ qua nhưng SDK cũ thực tế serialize thành `null`; kết quả server xử lý khác.

## 24. Mẫu phiếu đánh giá tác động trước thay đổi API

Có thể dùng mẫu sau cho một thay đổi được đề xuất:

| Trường đánh giá | Câu hỏi cần trả lời |
|---|---|
| Operation và contract | Endpoint, method, schema, status, headers thay đổi gì? |
| Loại thay đổi | Additive, removal, type, semantic, auth, performance? |
| Hướng tương thích | Old→new và new→old server có còn chạy? |
| SDK surface | Methods, models, enum, nullable, constructor, imports thay đổi gì? |
| Ngôn ngữ/runtime | TS/Java/Swift/Kotlin/C#... có hành vi parser khác? |
| Client triển khai | Mobile, B2B, offline, IoT, batch, owner nào chịu tác động? |
| Business risk | Có gây nhân giao dịch, sai tiền, sai quyền hoặc mất dữ liệu không? |
| Rollout | Expand/migrate/contract hay API v2? |
| Observability | Theo dõi version cohort, lỗi parse, 4xx, retry, side effect ra sao? |
| Test evidence | Diff, generated SDK compile, consumer contracts, canary results? |
| Deprecation | Khi nào thông báo, còn support ai, điều kiện gỡ? |
| Rollback | Code rollback và data rollback có khả thi không? |

Mỗi kết luận “không breaking” nên kèm **bằng chứng test** và danh sách nhóm client được bao phủ, không chỉ nhận định một dòng.

## 25. Bài tập: mở rộng trạng thái đơn hàng trên API hiện có

API hiện tại:

```json
{
  "id": "ord_900",
  "status": "paid",
  "totalMinor": 125000
}
```

OpenAPI cũ mô tả `status` là enum `pending | paid | cancelled`. Nhóm backend muốn thêm `chargeback_pending` và chuyển field `totalMinor` từ number sang string để tránh sai số JavaScript. Đồng thời, nhóm SDK muốn đổi `getOrder` thành `retrieveOrder` cho dễ hiểu.

Hệ thống có:

- Web app deploy hằng ngày, dùng TS SDK mới nhất.
- Mobile app cũ còn dùng SDK Kotlin với enum parser strict.
- Một đối tác dùng Java SDK đã pin phiên bản, chỉ nâng theo quý.
- Một batch xử lý đơn hàng chạy hằng tháng và có offline queue.

**Câu hỏi:**

1. Thay đổi nào phá wire/schema, thay đổi nào phá SDK source?
2. Có thể phát `chargeback_pending` ngay cho mọi client không?
3. Có nên đổi `totalMinor` trực tiếp thành string trên cùng field không?
4. Nếu đổi `operationId` mà không đổi HTTP endpoint, vì sao vẫn cần release note?
5. Có cách nào phát hành từng bước mà không đòi mobile và đối tác nâng cùng ngày?
6. Cần test thêm những trường hợp nào với offline queue?

**Hướng giải:**

1. Enum mở rộng và number→string có thể phá runtime/schema; đổi operationId có thể phá SDK source dù HTTP không đổi.
2. Không nên phát tràn lan trước khi xác định decoder cũ chịu được. Có thể gating theo contract version hoặc giữ representation cũ trong giai đoạn chuyển tiếp.
3. Không nên đổi wire type trực tiếp nếu phải hỗ trợ client cũ. Cân nhắc field mới như `totalMinorText`, version mới hoặc compatibility adapter, có tài liệu rõ ngữ nghĩa.
4. Generator có thể đổi method `getOrder` thành `retrieveOrder`, khiến mã người dùng SDK không compile; cần alias/deprecation hoặc major SDK release phù hợp.
5. Expand API, phát SDK mới, test ma trận, canary, đo client usage, có lộ trình deprecation rồi mới gỡ.
6. Phát lại request được lưu từ trước, kiểm tra field cũ, kiểu số, semantics của idempotency key, trùng giao dịch và migration nếu request queue nằm trên thiết bị offline nhiều tháng.

Điểm mấu chốt: **một thay đổi có thể vừa là breaking ở mức wire, vừa là breaking của SDK, hoặc chỉ breaking về ngữ nghĩa**. Cách xử lý phải dựa trên lớp tương thích thật.

## 26. Checklist khi đánh giá tác động lên SDK và client lâu ngày

- [ ] Đã phân biệt wire, schema, source, binary và semantic compatibility.
- [ ] Đã xét old client → new server và new client → old server trong rollout hỗn hợp.
- [ ] Không suy “additive chắc chắn an toàn” nếu client strict decoder hoặc union đóng.
- [ ] Có kiểm thử unknown enum values và unknown discriminator variants.
- [ ] Đã xem xét required/optional/missing/null theo cả request và response.
- [ ] Có test int64/decimal/precision/date-time theo runtime thực tế.
- [ ] Đã kiểm tra `operationId`, tên schema, tags, parameter names và generated public API.
- [ ] Pin spec artifact, generator, template, config và dependencies của SDK.
- [ ] Đã review generated SDK diff, compile fixture và binary compatibility khi cần.
- [ ] Đã kiểm tra hành vi HTTP status, error code, auth, retry, caching, pagination và idempotency.
- [ ] Không thay đổi đơn vị hoặc ý nghĩa field cũ mà thiếu kế hoạch version/migration.
- [ ] Đã lập danh sách mobile, partner, IoT, batch, offline và client có chu kỳ nâng dài.
- [ ] Có test replay payload cũ/offline queue với server mới.
- [ ] Có consumer-driven contract tests kết hợp runtime tests.
- [ ] Có chiến lược expand → migrate → contract hoặc version mới khi cần.
- [ ] Có deprecation notice, migration guide, lịch phù hợp và owner liên hệ.
- [ ] Có số liệu client cohort, không dựa duy nhất vào User-Agent hoặc tổng request.
- [ ] Canary rollout có metric parse failure, 4xx, retry, side effects và latency.
- [ ] Có rollback plan bao gồm dữ liệu mới đã được tạo, không chỉ binary server.
- [ ] Bảo mật không bị giảm để giữ tương thích với client lỗi thời.
- [ ] Mọi kết luận backward compatible đi kèm test evidence và phạm vi hỗ trợ rõ.
- [ ] API/SDK release notes mô tả thay đổi hành vi có thể ảnh hưởng tích hợp.

**Kết luận:** Tiến hóa API không kết thúc khi JSON hoặc OpenAPI mới hợp lệ. Hợp đồng thực tế còn nằm trong **SDK đã sinh, ứng dụng đã biên dịch, dữ liệu offline đang chờ gửi và các giả định nghiệp vụ của client được triển khai lâu ngày**. Đánh giá tác động phải xem từng lớp tương thích, thử những phiên bản client thật, giữ lộ trình chuyển đổi có quan sát và chỉ gỡ hỗ trợ cũ khi có bằng chứng rõ. Một API có thể phát triển liên tục mà vẫn đáng tin nếu thay đổi được quản lý như thay đổi **hợp đồng giữa nhiều thế hệ hệ thống**, không phải chỉ đổi mã phía server.

### Tài liệu tham khảo

- **OpenAPI Specification 3.1** — operationId, schema, discriminator, deprecated, request/response contracts: https://spec.openapis.org/oas/v3.1.1.html
- **JSON Schema Draft 2020-12** — required, type, enum, additionalProperties, schema compatibility: https://json-schema.org/draft/2020-12
- **RFC 9110 — HTTP Semantics** — request/response, status, content negotiation, methods và conditional requests: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs** — cấu trúc lỗi và extension fields: https://www.rfc-editor.org/rfc/rfc9457
- **RFC 8594 — Sunset HTTP Header Field** — thông báo thời điểm ngừng cung cấp tài nguyên: https://www.rfc-editor.org/rfc/rfc8594
- **Semantic Versioning** — quy tắc version cho public API của software package: https://semver.org/
- **Microsoft REST API Guidelines** — lưu ý thiết kế API, tương thích và mở rộng lâu dài: https://github.com/microsoft/api-guidelines
- **Pact documentation** — consumer-driven contract testing và provider verification: https://docs.pact.io/
