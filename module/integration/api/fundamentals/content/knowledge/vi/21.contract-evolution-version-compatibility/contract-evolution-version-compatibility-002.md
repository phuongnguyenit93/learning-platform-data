# Đánh giá thay đổi theo góc nhìn từng loại bên tiêu thụ

## 1. Bài toán: cùng một thay đổi API, nhiều kết quả tương thích khác nhau

Một nền tảng bán hàng cung cấp `GET /v1/orders/{orderId}` cho nhiều bên: giao diện web, ứng dụng di động, đối tác vận chuyển, một SDK Java được sinh từ OpenAPI, tiến trình báo cáo hàng đêm và bộ nhận webhook.

Ban đầu response có dạng:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord-501",
  "status": "PAID",
  "totalAmount": 150000,
  "currency": "VND"
}
~~~

Nhóm API bổ sung hai thông tin mới:

~~~json
{
  "id": "ord-501",
  "status": "PAID",
  "totalAmount": 150000,
  "currency": "VND",
  "deliveryWindow": null,
  "fulfillmentMode": "COURIER"
}
~~~

Từ góc nhìn server, đây có vẻ là thay đổi **chỉ thêm field** và không xóa thông tin cũ. Nhưng tác động không giống nhau:

- **Web client** chỉ đọc `id` và `status`, bỏ qua field khác: có thể tiếp tục hoạt động.
- **SDK sinh mã** dùng parser cấu hình từ chối thuộc tính không khai báo: có thể không deserialize được response.
- **Batch ETL** dùng schema cứng và nạp nguyên JSON vào kho bảng: có thể bị lỗi schema evolution hoặc bị đổi thứ tự/cấu trúc cột.
- **Ứng dụng di động cũ** có logic đòi `deliveryWindow` luôn là object nếu field tồn tại: việc thêm giá trị `null` có thể gây lỗi.
- **Đối tác vận chuyển** coi `fulfillmentMode` là enum đóng và không hỗ trợ giá trị mới: có thể dừng luồng xử lý.

Vì vậy câu hỏi **“Thay đổi này có backward compatible không?”** chưa đủ nếu chưa hỏi:

> **Tương thích với ai, ở phiên bản client nào, trên operation nào, với hành vi thực tế và cam kết nào?**

Bài này thuộc chương **“Tiến hóa hợp đồng, phiên bản và khả năng tương thích”** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu của module là xem API như **hợp đồng giao tiếp giữa các hệ thống**: từ request-response, HTTP và dữ liệu đến lỗi, bảo mật, độ tin cậy, hiệu năng và lựa chọn thiết kế tích hợp.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân loại **các nhóm bên tiêu thụ API** và nhận diện giới hạn của từng nhóm.
2. Phân biệt **wire compatibility, schema compatibility, behavioral compatibility và operational compatibility**.
3. Đánh giá tác động theo **request, response, error, auth, phân trang, cache, webhook và mức tải**.
4. Giải thích vì sao “thêm field optional” hoặc “thêm enum” **không luôn an toàn**.
5. Xây **consumer impact matrix** và kiểm thử hợp đồng theo hành vi của consumer thực tế.
6. Lập kế hoạch rollout, giao tiếp thay đổi, hỗ trợ client cũ và deprecation.
7. Đưa ra quyết định **giữ một phiên bản, thêm khả năng thương lượng, hoặc tạo phiên bản mới** có căn cứ.

## 2. Trước hết phải biết ai đang tiêu thụ API

Một endpoint công khai có thể được gọi bởi nhiều loại client hơn nhóm phát triển dự tính. Cần kiểm kê **principal/client ID, owner, runtime, cách triển khai, chu kỳ nâng cấp và hợp đồng mà họ đang sử dụng**.

| Loại consumer | Đặc tính thường gặp | Nguy cơ nổi bật khi API đổi |
| --- | --- | --- |
| **Web SPA / frontend** | Deploy khá nhanh, JS linh hoạt nhưng có code chạy trong tab cũ | UI phụ thuộc tên field, cache và logic trạng thái |
| **Ứng dụng di động** | Phiên bản cũ vẫn tồn tại trên thiết bị, offline/cache lâu | Không ép toàn bộ người dùng cập nhật ngay |
| **SDK sinh từ OpenAPI** | Kiểu dữ liệu mạnh, mã deserialize được sinh | Unknown field/enum, nullability, đổi kiểu gây lỗi |
| **Đối tác B2B server-to-server** | Deploy theo lịch riêng, vận hành không cùng tổ chức | Thay đổi phá quy trình, retry, đối soát, SLA |
| **Script/batch/ETL** | Chạy không thường xuyên, nhiều khi dùng schema/CSV cứng | Lỗi chỉ lộ lúc cuối ngày/tháng, mất dữ liệu âm thầm |
| **Webhook receiver** | Nhận POST do provider chủ động gửi, có retry/replay | Event type mới, signature, thứ tự, duplicate |
| **Gateway/proxy/CDN** | Đọc URI, headers, cache key, status | Thay route, headers, cache policy làm sai request |
| **Hệ thống nội bộ khác** | Có thể cùng repo hoặc khác chu kỳ deploy | Tưởng “nội bộ” là nâng cấp đồng thời được |
| **Human-driven integration** | Công cụ low-code, bảng tính, kịch bản vận hành thủ công | Thay tên trường, thông điệp lỗi hoặc format làm gián đoạn thao tác |

**Các nhóm là dạng thường gặp, không phải định luật.** Một web app có thể tồn tại offline, còn một B2B client có thể deploy hằng ngày. Đánh giá phải dựa vào **thực trạng đã xác minh**, không dựa nhãn “web” hay “enterprise”.

### 2.1. Một bên tiêu thụ không nhất thiết tương ứng một tổ chức

Cùng một đối tác có thể có:

- Một service tạo đơn phiên bản mới.
- Một job nightly đối soát chạy SDK rất cũ.
- Một hệ thống nhận webhook thuộc nhóm vận hành khác.
- Một dashboard phân tích copy dữ liệu từ access logs.

Nếu chỉ hỏi một người đại diện “đối tác đã nâng cấp chưa?”, có thể bỏ sót các đường sử dụng khác.

### 2.2. Client không hiện trên dashboard vẫn có thể tồn tại

Một consumer gọi API mỗi tháng một lần không xuất hiện trong log một tuần gần nhất. Một số client còn dùng caching hoặc hoạt động theo mùa. **Không có traffic gần đây không chứng minh không còn phụ thuộc**.

Cần kết hợp inventory, hợp đồng, registry, telemetry đủ thời gian, owner xác nhận và các kỳ nghiệp vụ đặc biệt.

## 3. API contract không chỉ là danh sách trường JSON

Một consumer có thể phụ thuộc vào nhiều bề mặt:

| Bề mặt hợp đồng | Ví dụ | Tác động có thể thấy |
| --- | --- | --- |
| **URI và method** | `GET /v1/orders/{id}` | Client route cũ nhận 404/405 |
| **Request schema** | `customerId`, `limit`, `If-Match` | Request cũ bị 400/422/428 |
| **Response schema** | `totalAmount`, `status` | Parser lỗi hoặc UI diễn giải sai |
| **Giá trị và ngữ nghĩa** | `PAID` nghĩa đã ghi nhận thanh toán | Quyết định nghiệp vụ sai dù parse được |
| **HTTP status/error** | `409`, `429`, mã lỗi `RATE_LIMITED` | Retry hoặc cảnh báo sai |
| **Headers và caching** | `ETag`, `Cache-Control`, `Location` | Bản stale, lost update, tải không cần |
| **Auth/security** | OAuth scope, audience, tenant | Client hợp lệ trước đây bị từ chối hoặc có dữ liệu ngoài quyền |
| **Pagination/filter/sort** | `cursor`, thứ tự bản ghi | Job bỏ sót/đọc trùng bản ghi |
| **Giới hạn vận hành** | rate limit, payload size, timeout | Batch chạy thành công trước đây bị quá tải |
| **Async/webhook** | 202, operationId, event type, retry | Mất notification, tác dụng phụ trùng |
| **Độ chính xác dữ liệu** | tiền là integer đơn vị nhỏ nhất, timestamp UTC | Tính sai tiền hoặc ngày |
| **Thời điểm và consistency** | Read-after-write, snapshot, eventual consistency | Consumer thấy kết quả cũ hoặc suy luận sai |

Một OpenAPI diff chỉ ra thay đổi về schema rất hữu ích nhưng **không tự phát hiện thay đổi hành vi ẩn** như “lọc đơn hiện chỉ trả đơn gần 90 ngày” hoặc “webhook nay được gửi trước khi read replica cập nhật”.

### 3.1. Wire compatibility vs behavioral compatibility

- **Wire compatibility:** message còn parse được theo protocol/serialization cũ.
- **Schema compatibility:** dữ liệu phù hợp schema và validation mà consumer đang dùng.
- **Behavioral compatibility:** request/response còn mang ý nghĩa và tác dụng phụ mà consumer kỳ vọng.
- **Operational compatibility:** tốc độ, tải, giới hạn, thời gian và khả năng phục hồi còn trong phạm vi mà consumer có thể vận hành.

Ví dụ: `status` vẫn là chuỗi và JSON parse được, nhưng đổi ý nghĩa `PAID` từ “thanh toán đã xác nhận” thành “đang chờ cổng thanh toán” là **behavioral breaking change** dù wire/schema không đổi.

## 4. Tương thích luôn có hướng: provider mới với client cũ hay ngược lại?

Có ít nhất hai kịch bản:

1. **Provider upgrade trước:** Server triển khai hợp đồng mới nhưng các client cũ vẫn tiếp tục gửi request và nhận response.
2. **Consumer upgrade trước:** Client mới có thể bắt đầu dùng một khả năng mà server chưa triển khai ở mọi vùng/instance.

Trong trường hợp (1), ưu tiên **backward compatibility của provider đối với consumers đã tồn tại**. Trong trường hợp (2), cần cân nhắc **forward compatibility, feature detection và rollout phối hợp**.

~~~text
                    API provider version
                old                   new
Consumer old    baseline             must assess backward compatibility
Consumer new    may need fallback    intended target
~~~

### 4.1. Reader và writer có thể có chính sách khác nhau

- **Request:** consumer là **writer**, API là **reader**.
- **Response:** API là **writer**, consumer là **reader**.
- **Webhook:** API provider là **writer**, webhook receiver là **reader**.
- **SDK generated models:** có thể vừa serialize request vừa deserialize response, mỗi chiều có rủi ro riêng.

Điều này giải thích vì sao **thêm field bắt buộc vào request** khác hoàn toàn với **thêm field tùy chọn vào response**.

### 4.2. “Tolerant reader” có giới hạn

Một client chỉ đọc các field cần thiết và bỏ qua unknown properties có thể chịu được additive response fields. Nhưng không nên **bỏ qua mọi thứ không hiểu** khi đó là trạng thái bảo mật, quyết định thanh toán hoặc enum quan trọng.

Mức độ nghiêm ngặt nên phụ thuộc **ngữ nghĩa trường**: có field có thể bỏ qua, có field buộc fail-safe/unknown-state handling.

## 5. Consumer impact matrix: công cụ ra quyết định

Tạo ma trận **mỗi thay đổi × mỗi loại consumer**, không chỉ nhãn “breaking/non-breaking”.

| Thay đổi dự kiến | Web linh hoạt | Mobile cũ | SDK typed strict | B2B batch | Webhook receiver |
| --- | --- | --- | --- | --- | --- |
| Thêm field optional vào response | Thường thấp | Tùy parser | Có thể cao | Tùy schema import | Tùy decoder |
| Thêm giá trị enum `RETURNING` | Tùy UI state | Có thể crash/sai nhánh | Thường rủi ro cao | Có thể báo sai | Có thể không xử lý event |
| Bắt buộc request field mới | Cao nếu chưa gửi | Cao | Cao | Cao | Không áp dụng trực tiếp |
| Đổi mã 200 sang 202 | Cao | Cao | Cao | Cao | Không áp dụng nếu không gọi endpoint |
| Thay cursor pagination | Trung bình/cao | Trung bình | Tùy SDK | Cao nếu ETL duyệt trang | Thường không trực tiếp |
| Tăng yêu cầu scope OAuth | Cao khi chưa cấp quyền | Cao | Cao | Cao | Tùy bước fetch theo event |
| Thêm event type webhook | Không trực tiếp | Không trực tiếp | Tùy consumer | Không trực tiếp | Tùy dispatcher |
| Giảm rate limit | Tùy request rate | Tùy đồng bộ | Tùy retry | Cao ở batch cao điểm | Có thể ảnh hưởng replay |

Bảng là **gợi ý đánh giá**, không phải kết quả kiểm thử. Ô “thường thấp” chỉ có nghĩa đáng ưu tiên kiểm tra thấp hơn trong một bối cảnh điển hình, **không phải cam kết tương thích**.

### 5.1. Ghi kết luận theo bằng chứng

Mỗi ô nên có:

- Consumer và **version triển khai**.
- Contract/endpoint được dùng.
- Hành vi đã xác minh: parser, unknown fields, null/default, retry...
- Kịch bản ảnh hưởng, tần suất và mức độ quan trọng.
- Test hoặc telemetry chứng minh.
- Phương án tương thích/migration.
- Owner xác nhận.
- Độ tin cậy kết luận: verified, likely, unknown.

**Unknown không được tự quy thành compatible**.

## 6. Thêm field vào response: “additive” không đồng nghĩa “an toàn tuyệt đối”

Provider thêm `deliveryWindow` vào response:

~~~json
{
  "id": "ord-501",
  "status": "PAID",
  "deliveryWindow": {
    "start": "2026-12-01T08:00:00Z",
    "end": "2026-12-01T10:00:00Z"
  }
}
~~~

Một client linh hoạt:

~~~javascript
function orderLabel(order) {
  return order.id + ": " + order.status;
}
~~~

không phụ thuộc `deliveryWindow`, nên có thể hoạt động như trước.

Nhưng consumer validate chính xác danh sách field:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "status"],
  "properties": {
    "id": { "type": "string" },
    "status": { "type": "string" }
  }
}
~~~

có thể **từ chối** field mới. Nhiều SDK sinh mã mặc định bỏ qua unknown fields, nhưng cũng có SDK hoặc cấu hình parser nghiêm ngặt; phải thử bản SDK thật.

### 6.1. Nếu thêm field trùng tên với extension tùy biến

Một consumer có thể tự lưu metadata nội bộ tên `deliveryWindow` khi chuyển đổi response. Provider thêm field cùng tên nhưng ý nghĩa khác có thể gây **collision** dù không phá JSON schema cũ.

### 6.2. Mở rộng schema nhưng thay đổi size/performance

Thêm một mảng `items` lớn vào mỗi response có thể tăng băng thông, memory và chi phí parse. Một mobile client có giới hạn mạng/thiết bị có thể bị ảnh hưởng dù cho phép unknown fields.

### 6.3. Biện pháp giảm rủi ro

- Giữ response default gọn và thêm field theo opt-in `fields`/`include` khi phù hợp.
- Thử parser thực tế của các client quan trọng.
- Kiểm tra schema strict và các pipeline downstream.
- Không dùng additive fields để che một thay đổi ngữ nghĩa.
- Đánh giá tác động hiệu năng và quyền riêng tư trước khi trả field mới.

## 7. Request: thêm trường required thường phá client hiện hữu

Giả sử request tạo đơn cũ:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-501", "quantity": 1 }]
}
~~~

Phiên bản server mới bất ngờ bắt buộc `salesChannel`:

~~~json
{
  "externalOrderId": "partner-a-781",
  "salesChannel": "PARTNER",
  "items": [{ "sku": "SKU-501", "quantity": 1 }]
}
~~~

Client cũ vẫn gửi payload trước, nên nhận 422/400 dù thao tác từng hoạt động.

### 7.1. Cách tiến hóa ít rủi ro hơn

Một số lựa chọn:

1. **Giữ optional** và có giá trị mặc định mang ngữ nghĩa rõ.
2. Suy ra giá trị từ **authenticated client configuration** nếu an toàn và hợp đồng cho phép.
3. Mở một endpoint/version/feature opt-in mới trước khi bắt buộc.
4. Thông báo migration, đo usage và chỉ bật rule mới khi client cũ đã nâng cấp.
5. Nếu giá trị mới liên quan an toàn hoặc tuân thủ, đặt **kế hoạch cưỡng chế và ngoại lệ có hạn**, không tự dùng một default nguy hiểm.

### 7.2. Optional trong OpenAPI không nghĩa server được tùy ý suy đoán

`required: false` chỉ nói không bắt buộc có key trong request theo schema. Nó **không tự định nghĩa** ý nghĩa của thiếu field, null, empty string hay default nghiệp vụ. Những điều này phải được mô tả.

### 7.3. Làm request strict hơn có thể phá client không chính thức

Server thay từ “bỏ qua unknown properties” thành `additionalProperties: false` có thể bắt đầu từ chối payload của consumer đang gửi trường thừa, dù public schema chưa thay đổi. Cần quyết định **chính sách nhận dữ liệu ngoài hợp đồng** và cách khắc phục; không xem hành vi vốn sai contract là một cam kết vô hạn, nhưng cũng không bỏ qua nguy cơ gián đoạn.

## 8. Absent, null, empty và default: khác nhau với từng consumer

Các payload này không tương đương:

~~~json
{}
~~~

~~~json
{ "deliveryNote": null }
~~~

~~~json
{ "deliveryNote": "" }
~~~

~~~json
{ "deliveryNote": "Gọi trước khi giao" }
~~~

Consumer có thể xử lý:

- **Absent:** không biết/trường chưa được gửi/không đổi khi dùng patch phù hợp.
- **Null:** không có giá trị, hoặc yêu cầu xóa trong một số patch formats.
- **Empty string:** giá trị chuỗi rỗng có ý nghĩa riêng.
- **Non-empty:** dữ liệu thực.

### 8.1. Response chuyển từ absent sang null

Một SDK typed định nghĩa `deliveryNote?: string` có thể không chấp nhận `null` nếu runtime parser phân biệt `undefined` và `null`. Một client khác coi null như thiếu field. **Đây là rủi ro thật của thay đổi “chỉ trả thêm null”.**

### 8.2. Nullable không đồng nghĩa optional

Trong JSON Schema/OpenAPI 3.1, schema cho phép `null` khi định nghĩa type phù hợp, ví dụ:

~~~yaml
type: object
properties:
  deliveryNote:
    type: [string, "null"]
required:
  - deliveryNote
~~~

Field ở đây **bắt buộc có mặt** nhưng có thể mang `null`. Nếu bỏ khỏi `required`, nó mới được phép **vắng mặt** theo schema.

### 8.3. PATCH lại có ngữ nghĩa riêng

Trong JSON Merge Patch, `"deliveryNote": null` biểu thị **xóa member** theo thuật toán RFC 7386, không tự đồng nghĩa với “đặt field thành null”. Với JSON Patch, các operation `remove` và `replace` diễn tả ý định khác. Thay đổi patch media type là thay đổi hợp đồng đáng kể đối với consumer.

### 8.4. Default có thể làm sai nghiệp vụ

Đổi default `includeArchived=false` thành `true` có thể làm tăng dữ liệu, lộ quyền truy cập hoặc sai báo cáo ngay cả khi request schema không đổi. **Default là một phần của behavior contract**.

## 9. Enum mới: rủi ro đặc biệt với consumer typed và state machine

Ban đầu trạng thái đơn:

~~~yaml
status:
  type: string
  enum: [DRAFT, PAID, SHIPPED, CANCELLED]
~~~

Provider thêm `RETURNING`:

~~~yaml
status:
  type: string
  enum: [DRAFT, PAID, SHIPPED, RETURNING, CANCELLED]
~~~

Đây thường là thay đổi **mở rộng tập giá trị output**, nhưng không mặc định tương thích.

### 9.1. Client switch không có nhánh unknown

~~~typescript
function renderStatus(status: "DRAFT" | "PAID" | "SHIPPED" | "CANCELLED"): string {
  switch (status) {
    case "DRAFT": return "Chưa xác nhận";
    case "PAID": return "Đã thanh toán";
    case "SHIPPED": return "Đã giao cho vận chuyển";
    case "CANCELLED": return "Đã hủy";
  }
}
~~~

Trong JS runtime, giá trị `RETURNING` đến từ mạng **không bị kiểu TypeScript loại bỏ tự động**. Hàm có thể trả `undefined`, khiến UI sai. Một SDK khác có thể throw lỗi deserialize.

### 9.2. Fallback phải đúng về an toàn và nghiệp vụ

Một consumer có thể xử lý trạng thái không hiểu bằng:

~~~typescript
function renderStatusSafe(status: string): string {
  switch (status) {
    case "DRAFT": return "Chưa xác nhận";
    case "PAID": return "Đã thanh toán";
    case "SHIPPED": return "Đang giao";
    case "CANCELLED": return "Đã hủy";
    default: return "Trạng thái chưa được hỗ trợ";
  }
}
~~~

Nhưng **không được tự coi trạng thái unknown là SHIPPED/PAID**, nhất là khi nó quyết định giao hàng, thu tiền hoặc xuất kho.

### 9.3. Tách enum request và response

- **Response enum:** server mới có thể phát giá trị mới khiến reader cũ lỗi.
- **Request enum:** server mới chấp nhận thêm giá trị không nhất thiết phá client cũ; nhưng một client mới gửi giá trị đó tới **server cũ** có thể nhận 422.

Việc rollout phải xét **hướng dữ liệu và phiên bản mỗi bên**, không gọi chung “enum additive”.

## 10. Đổi kiểu, định dạng, đơn vị và độ chính xác

Một số thay đổi nhìn vô hại trên JSON nhưng gây sai dữ liệu:

| Thay đổi | Consumer có thể bị ảnh hưởng |
| --- | --- |
| `totalAmount` integer → decimal | SDK dùng integer, rounding logic, báo cáo |
| Integer → string | Parser typed, so sánh/sắp xếp dữ liệu |
| Cent/smallest-unit → đơn vị tiền chính | Mọi phép tính tiền, đối soát |
| `timestamp` UTC → local time không offset | Mobile, batch, lịch giao nhận |
| ISO 8601 string → Unix epoch number | Serializer, UI, ETL |
| `id` numeric → opaque string | DB schema, URL construction, SDK |
| `boolean` → string `"true"` | Deserialization và logic điều kiện |
| Array object → map object | Batch parser, code generated models |
| Trường hợp chữ hoa/thường của enum | Branch và validation |
| Number có thể vượt JavaScript safe integer | Web JS mất độ chính xác |

### 10.1. Ví dụ tiền

~~~json
{
  "totalAmount": 150000,
  "currency": "VND"
}
~~~

Nếu hôm sau số `150000` đổi nghĩa từ **VND** sang **số đơn vị nhỏ hơn** mà vẫn giữ tên field, client không thể tự suy ra. Nên **định nghĩa rõ đơn vị** trong hợp đồng và cân nhắc trường mới có tên biểu đạt như `totalMinorUnits` khi tiến hóa. Không thay đổi cách biểu diễn âm thầm.

### 10.2. Ví dụ thời điểm

~~~json
{ "createdAt": "2026-11-27T10:15:00Z" }
~~~

Khác với:

~~~json
{ "createdAt": "2026-11-27T10:15:00" }
~~~

Chuỗi thứ hai thiếu offset. Một client có thể diễn giải theo múi giờ cục bộ, gây sai lệch. **Format đúng về cú pháp không đảm bảo còn cùng ngữ nghĩa thời điểm**.

### 10.3. Thay đổi precision và nullability

Tăng precision decimal hoặc số lớn hơn giới hạn kiểu `int32` có thể gây overflow. Mở rộng phạm vi dữ liệu trong response là thay đổi cần test **giá trị biên**, không chỉ test shape JSON.

## 11. HTTP status và error contract là giao diện của consumer

Client thường dựa vào status để retry:

~~~text
if status == 409:
    refetchAndResolveConflict()
else if status == 429:
    waitRetryAfter()
else if status >= 500:
    retryIfSafe()
~~~

Nếu provider đổi `409 Conflict` (trạng thái nghiệp vụ) thành `503 Service Unavailable` cho cùng trường hợp mà không có lý do phù hợp, client có thể **retry vô hạn thao tác không thể thành công**, tăng tải và side effects.

### 11.1. Những thay đổi cần đánh giá

- Đổi từ **201 Created** sang **202 Accepted**: client phải chờ job, không thể coi đã có tài nguyên cuối.
- Đổi **404** sang **403**: có thể lộ thêm tín hiệu về sự tồn tại tài nguyên và thay cách UI xử lý.
- Đổi **409** sang **412**: SDK có thể phải xử lý precondition, GET ETag mới và hợp nhất.
- Bổ sung **429**: client phải hiểu Retry-After, backoff, quota, không retry storm.
- Chuyển error body từ `{"error":"..." }` sang **Problem Details** `application/problem+json`: parser và branch theo code có thể đổi.
- Đổi `error.code` hoặc biến mã ổn định thành message tự do: automation có thể phân nhánh sai.
- Bỏ `Retry-After` trên 503/429: client có thể mất chỉ dẫn cần để phục hồi.

### 11.2. Một thay đổi “chuẩn hóa lỗi” vẫn có thể breaking

Trước:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{ "error": "OUT_OF_STOCK" }
~~~

Sau:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.net/problems/out-of-stock",
  "title": "Không đủ tồn kho",
  "status": 409,
  "code": "OUT_OF_STOCK"
}
~~~

Phiên bản sau có thể diễn đạt tốt hơn nhưng **client cũ chỉ đọc `error` dưới 400 sẽ không hiểu**. Cần có kế hoạch tương thích, hỗ trợ parser cũ hoặc migration có version.

### 11.3. Retry không chỉ phụ thuộc status

Ngay cả 503/504 hoặc timeout cũng không chứng minh thao tác POST có tác dụng phụ chưa commit. Consumer B2B thanh toán/đặt hàng cần idempotency và đối soát, đặc biệt nếu provider thay đổi timeout hoặc retry semantics.

## 12. Authentication, authorization và quyền dữ liệu là thay đổi hợp đồng

Những thay đổi bảo mật có thể cần thiết, nhưng không được đánh giá như một thay đổi schema thuần túy.

| Thay đổi | Rủi ro consumer | Quyết định triển khai |
| --- | --- | --- |
| Bắt buộc OAuth scope mới | Token cũ không đủ scope | Công bố trước, provision lại quyền |
| Đổi token audience/issuer | SDK hoặc service-to-service call thất bại | Migration credential, kiểm chứng auth flow |
| Bỏ API key cũ | Script/batch không gọi được | Thời gian chuyển đổi, hạn chế rủi ro key |
| Thêm field-level authorization | Một số response thiếu trường so với trước | Test từng role/tenant và privacy |
| Hạn chế truy vấn chéo tenant | Client từng dựa vào bug sẽ bị chặn | Sửa tích hợp, không duy trì lỗ hổng |
| Đổi thời hạn access token | SDK refresh logic cũ bị lỗi | Kiểm tra refresh/retry, clock skew |
| Thắt cache policy trên dữ liệu riêng | Client offline/edge cache thay đổi | Đánh giá hiệu năng và chức năng |

### 12.1. Tương thích không được đánh đổi an toàn

Nếu API từng vô tình trả dữ liệu tenant khác, **không thể coi việc duy trì lỗ hổng là nghĩa vụ backward compatibility**. Cần sửa bảo mật, đồng thời có kế hoạch thông báo, hướng dẫn client chuyển sang endpoint/quyền hợp lệ và theo dõi tác động.

### 12.2. Phân biệt yêu cầu cấp quyền và thay đổi dữ liệu

Một consumer có thể vẫn xác thực thành công nhưng response bị lọc một số field do chính sách mới. Test chỉ kiểm tra status 200 sẽ **không phát hiện khác biệt nội dung theo role**.

## 13. Pagination, filtering, ordering và tính nhất quán

Danh sách là điểm nhạy cảm của nhiều batch và đối tác đồng bộ.

Ban đầu:

~~~http
GET /v1/orders?limit=50&offset=0&sort=createdAt HTTP/1.1
Authorization: Bearer <access-token>
~~~

Provider chuyển sang cursor:

~~~http
GET /v1/orders?limit=50&cursor=eyJ... HTTP/1.1
Authorization: Bearer <access-token>
~~~

Nếu xóa `offset` mà không hỗ trợ migration, client cũ không thể duyệt danh sách. Ngay cả khi giữ `offset`, thay thứ tự mặc định cũng có thể làm **mất bản ghi hoặc đọc trùng** khi dữ liệu thay đổi giữa các trang.

### 13.1. Các cam kết thường bị phụ thuộc

- **Default limit** và maximum limit.
- **Sort mặc định**, khóa phụ ổn định khi nhiều bản ghi cùng timestamp.
- **Cách áp dụng filter**: OR vs AND, phân biệt hoa/thường, null.
- **Ý nghĩa totalCount/hasNext**: trước hay sau phân quyền, exact hay approximate.
- **Cursor lifetime**, định dạng opaque, tính gắn với bộ lọc và tenant.
- **Consistency**: snapshot, eventual, read-your-writes, thay đổi trong lúc phân trang.
- **Delete/archived**: có xuất hiện trong list hay không.
- **Thời gian dữ liệu**: mặc định lấy 30 ngày hay toàn bộ lịch sử.

### 13.2. Cursor opaque không phải field để client giải mã

Client không nên tự parse và sửa cursor do server cấp, nhưng nếu nhiều consumer đã làm vậy thì **thay đổi cursor format có thể gây sự cố thực tế**. Phải phân biệt *hành vi ngoài hợp đồng* với *tác động cần xử lý khi rollout*. Hướng dẫn chuyển sang dùng cursor như chuỗi opaque.

### 13.3. Batch và ETL khác UI về rủi ro

Một UI bỏ sót một bản ghi trong trang thứ hai có thể khó nhận ra nhưng nhanh được người dùng phát hiện. Một ETL bỏ sót một ngàn đơn có thể ảnh hưởng báo cáo tháng hoặc đối soát tiền và chỉ được phát hiện lâu sau. **Cùng thay đổi pagination, mức độ nghiêm trọng khác nhau theo consumer**.

## 14. URI, method, headers và caching cũng ảnh hưởng tương thích

### 14.1. Đổi URI hoặc method

Thay `GET /v1/orders/{id}` bằng `POST /v1/orders/lookup` có thể hợp lý cho truy vấn nhạy cảm hoặc phức tạp, nhưng là **thay đổi giao diện**: client, proxy cache, firewall rules, SDK methods và monitoring đều cần cập nhật.

### 14.2. Đổi ETag / If-Match

Nếu một API cập nhật trước đây không yêu cầu precondition nhưng nay bắt `If-Match`, client cũ có thể nhận **428 Precondition Required**. Đây có thể là thay đổi cần thiết để tránh lost update, nhưng phải công bố cách GET ETag, cập nhật SDK và xử lý **412 Precondition Failed**.

### 14.3. Đổi cache policy

- Chuyển response từ `public, max-age=300` sang `private, no-store` có thể tăng tải và làm ứng dụng offline mất khả năng dùng cache.
- Ngược lại, cache nhầm dữ liệu riêng tư có thể làm lộ thông tin người dùng.
- Đổi `Vary` hoặc format cache key có thể ảnh hưởng CDN và proxy.
- Consumer có thể phụ thuộc `ETag`/conditional GET `If-None-Match` để tiết kiệm băng thông.

### 14.4. Đổi Content-Type hoặc charset

API chuyển từ JSON sang CBOR hoặc thay `application/json` thành một media type khác có thể phá parser. Dù body trông giống JSON, SDK/intermediary có thể nhánh theo Content-Type. Cần dùng content negotiation hoặc versioning phù hợp.

## 15. Webhook và event consumers có trục thời gian riêng

Provider có thể đổi webhook `order.paid` bằng `order.payment_confirmed`, thêm payload field hoặc tăng số lần retry. Những thay đổi này không ảnh hưởng trực tiếp GET client, nhưng có thể phá **webhook receiver**:

- Dispatcher cũ chỉ đăng ký `order.paid`, bỏ qua event mới.
- Receiver parse enum đóng và throw khi gặp type mới.
- Event payload đổi từ snapshot sang delta mà consumer không biết.
- Retry nhiều hơn làm lộ lỗi **không chống trùng theo eventId**.
- Delivery đến sai thứ tự làm state cũ ghi đè state mới.
- Thay signature HMAC scheme khiến tất cả event bị 401.
- Callback chuyển từ `2xx` là ack sang yêu cầu đúng `204` gây retry ngoài ý muốn.
- Đổi retry horizon/retention làm mất cơ hội replay.

### 15.1. Thêm event mới không giống thay event cũ

**Thêm `order.returning`** trong một subscription opt-in có thể tương đối an toàn nếu receiver bỏ qua unknown events đúng hợp đồng. Nhưng **đổi tên `order.paid` và ngừng phát tên cũ** là breaking với receiver chỉ hiểu tên cũ.

### 15.2. Chiều dữ liệu đảo ngược

Webhook **provider là writer và consumer là reader**. Đánh giá tương thích response schema cho GET là cần, nhưng **không đủ** để đánh giá webhook. Đôi khi webhook được xử lý bởi đội ngũ/SDK hoàn toàn khác.

### 15.3. Mô hình event version

~~~json
{
  "id": "evt-901",
  "type": "order.returning",
  "schemaVersion": "2.0",
  "subject": "ord-501",
  "time": "2026-11-27T02:02:00Z",
  "data": {
    "orderId": "ord-501",
    "aggregateVersion": 9,
    "status": "RETURNING"
  }
}
~~~

Đây là **event envelope minh họa**, không tự biến JSON thành CloudEvents chuẩn. Khi dùng tiêu chuẩn sự kiện phải thực thi specification thực tế.

### 15.4. Retention, replay và deprecation phải đồng bộ

Một provider có thể duy trì event cũ trong 30 ngày để replay, trong khi consumer mới chỉ hiểu event v2. Nếu hệ thống hỗ trợ replay dài hạn, cần biết **định dạng của sự kiện lịch sử** có thay đổi không và receiver có thể chấp nhận cả hai dạng trong giai đoạn chuyển tiếp.

## 16. Operational compatibility: không đổi schema vẫn có thể làm hỏng tích hợp

Các thay đổi vận hành thường khó phát hiện qua OpenAPI:

| Thay đổi | Rủi ro | Consumer nhạy cảm |
| --- | --- | --- |
| Giảm rate limit 1000 → 100 req/min | 429, backlog tăng | Batch/ETL, SDK có retry |
| Tăng latency p99 | Read timeout, retry storm | B2B, web/mobile mạng yếu |
| Rút kết quả export retention 7 → 1 ngày | Batch tải không kịp | ETL định kỳ |
| Đổi kết quả đọc từ strong sang eventual consistency | GET sau POST chưa thấy dữ liệu | Đối soát, payment workflow |
| Giảm max page size 500 → 50 | Nhiều request hơn, job chạy lâu | Bulk sync |
| Rút TTL cursor hoặc signed URL | File tải không kịp, pagination lỗi | Mobile offline, batch |
| Bỏ hỗ trợ TLS cũ | Client runtime cũ không kết nối | Legacy B2B |
| Đổi deadline job | Tác vụ trước đây thành FAILED | Báo cáo lớn |
| Tăng số webhook retries | Hành vi duplicate tăng | Receiver không idempotent |
| Bật timeout ngắn cho mutation | Outcome không xác định | Đặt đơn và thanh toán |

### 16.1. Hiệu năng là một phần kỳ vọng của consumer

Một client đặt timeout 4 giây dựa trên latency trước đây p99 1 giây có thể thất bại hàng loạt khi provider đổi thuật toán khiến p99 tăng lên 8 giây, dù response không đổi. **Performance regression có thể là compatibility regression**.

### 16.2. Hạn mức có nhiều chiều

Rate, quota, concurrency, request body size, query cost, số phần tử batch, webhook retry và tính sẵn sàng từng vùng đều có thể nằm trong hợp đồng vận hành. Khi thay đổi cần công bố, đo theo client class và cho thời gian migration nếu phù hợp.

### 16.3. SLO/SLA không thể tự suy từ status 200

Một request cuối cùng trả 200 nhưng sau 90 giây có thể đã bị SDK timeout từ giây thứ 10. Tương thích phải nhìn theo **đường đi thực tế của consumer**, không chỉ kết quả backend khi test thủ công.

## 17. Phát hiện consumer thật trước khi đánh giá tác động

Đánh giá chỉ chính xác khi biết **ai đang sử dụng operation nào**, không dựa vào cảm giác rằng “chắc không ai gọi nữa”.

### 17.1. Các nguồn bằng chứng

- **API gateway telemetry**: endpoint, client ID, status, phiên bản API, thời điểm gọi, response size và latency.
- **Credential/tenant registry**: ứng dụng nào được cấp quyền, ai là owner, có ngày hết hạn không.
- **SDK/package telemetry** (khi hợp pháp và được phép): phiên bản SDK hoặc `User-Agent` tự khai, kết hợp với dữ liệu khác.
- **Consumer contract tests** do các bên giao nộp và duy trì.
- **Webhook subscriptions**: callback URL, event types đăng ký, phiên bản payload và trạng thái giao.
- **Batch schedule/ETL catalog**: tác vụ cuối tháng, lịch đối soát, retry và điểm xuất báo cáo.
- **Support tickets, runbooks và lịch nâng cấp** của các đối tác.
- **Báo cáo owner**: xác nhận client chưa bị xóa hoặc tạm ngừng theo mùa.

**Telemetry không phải chân lý tuyệt đối.** `User-Agent` có thể bị bỏ trống/giả, một API key dùng bởi nhiều chương trình, còn endpoint ít khi gọi có thể không xuất hiện trong cửa sổ quan sát ngắn.

### 17.2. Inventory theo tuyến sử dụng, không chỉ tên app

| Consumer ID | Owner | Operation | Version SDK | Tần suất | Mức độ quan trọng |
| --- | --- | --- | --- | --- | --- |
| `partner-a-order-sync` | Đối tác A | POST orders, GET status | Java SDK 2.x | Hằng ngày | Cao |
| `partner-a-monthly-etl` | Nhóm dữ liệu A | GET orders collection | Python script cũ | Cuối tháng | Rất cao |
| `mobile-app-legacy` | Nhóm ứng dụng | GET order details | App 3.x | Liên tục | Trung bình/cao |
| `warehouse-webhook` | Nhóm kho | Nhận `order.paid` | Receiver riêng | Theo event | Rất cao |
| `admin-console` | Nội bộ | PATCH orders | Web mới | Liên tục | Cao |

Dữ liệu chỉ minh họa. Một consumer có thể xuất hiện nhiều dòng vì dùng nhiều operation với mức nhạy cảm khác nhau.

### 17.3. Độ phủ quan sát và điểm mù

Nếu thời gian quan sát ngắn hơn chu kỳ sử dụng dài nhất, kết luận “không còn traffic” có thể sai. Với endpoint tạo báo cáo năm/quý, cần xét thời gian đủ dài hoặc nhận xác nhận từ owner.

Một số hợp đồng B2B có thể còn hiệu lực dù không có request trong sáu tháng. **Ngừng hỗ trợ phải dựa trên cả hợp đồng và nghiệp vụ**, không chỉ số request.

## 18. Chấm mức ảnh hưởng theo consumer và khả năng khôi phục

Không phải tất cả failures có mức ưu tiên như nhau. Một trường hiển thị sai màu trên UI khác việc gửi thanh toán hai lần hoặc mất đơn trong batch.

### 18.1. Bốn trục hữu ích

1. **Khả năng xảy ra:** Consumer có đang sử dụng field/operation bị đổi không? Có bằng chứng test không?
2. **Mức độ hậu quả:** Lỗi UI, ngừng dịch vụ, mất dữ liệu, giao dịch trùng, lộ quyền hay tiền?
3. **Khả năng phát hiện:** Có alert/contract test, hay lỗi chỉ được biết sau đối soát tháng?
4. **Khả năng phục hồi:** Client có thể deploy nhanh, dùng fallback, retry an toàn hoặc cần phát hành app store?

Một bảng ghi nhận:

| Consumer | Thay đổi | Impact | Bằng chứng | Cách giảm rủi ro |
| --- | --- | --- | --- | --- |
| Web hiện tại | Thêm response field | Thấp có điều kiện | Test decoder | Canary và error metrics |
| Mobile 3.x | Enum RETURNING | Cao | App switch thiếu nhánh default | Không phát giá trị mới trước khi có fallback |
| Java SDK 2.x | Unknown field | Chưa rõ | Parser setting chưa kiểm tra | Chạy contract tests với SDK 2.x |
| ETL cuối tháng | Mặc định sort đổi | Rất cao | Cursor/checkpoint phụ thuộc thứ tự | Giữ sort cũ hoặc chuyển có migration |
| Kho | Event type đổi tên | Rất cao | Receiver chỉ subscribe tên cũ | Gửi song song trong giai đoạn chuyển tiếp và dedup |

**Không nên cộng điểm rủi ro rồi xem đó là một phép tính khoa học chính xác.** Ma trận giúp ưu tiên điều tra và phê duyệt, không thay kiểm thử và trách nhiệm owner.

### 18.2. Thay đổi “không thấy lỗi ngay” có thể nghiêm trọng hơn 500

Một parser thất bại trả 500 dễ phát hiện. Một thay đổi làm ETL **âm thầm bỏ sót 5% đơn** nhưng vẫn trả 200 có thể gây thiệt hại hơn. Đánh giá phải kiểm tra **độ đúng của kết quả cuối**, không chỉ availability.

### 18.3. Định nghĩa mức chấp nhận theo nghiệp vụ

Với API truy vấn catalog công khai, có thể chấp nhận UI tạm hiển thị “Trạng thái chưa biết”. Với API xác nhận chuyển tiền, **không thể tự suy đoán trạng thái unknown là PAID** chỉ để giữ UI hoạt động.

## 19. Consumer-driven contract testing: kiểm tra điều từng consumer thật sự cần

**Consumer-driven contract (CDC)** là cách bên tiêu thụ mô tả các request/response/tương tác mà họ kỳ vọng, sau đó dùng chúng kiểm tra provider. Đây là một cách tăng chất lượng đánh giá tương thích, nhưng **không thay toàn bộ integration/e2e test**.

### 19.1. Ví dụ expectation của consumer

Một client chỉ cần:

~~~json
{
  "id": "ord-501",
  "status": "PAID",
  "totalAmount": 150000
}
~~~

Nó có thể công bố rằng:

- `id` phải là string không rỗng.
- `status` là trạng thái được xử lý theo một chính sách có fallback.
- `totalAmount` là integer đơn vị VND, không âm.
- Những field khác **được bỏ qua** nếu không làm thay đổi ngữ nghĩa.

Một consumer khác có thể yêu cầu mạnh hơn:

~~~text
When GET /v1/orders/ord-501:
  - status HTTP 200
  - Content-Type application/json
  - status ∈ {PAID, SHIPPED, CANCELLED}
  - totalAmount là integer trong phạm vi an toàn
  - GET phải có read-after-write consistency theo contract
~~~

Expectation thứ hai sẽ báo lỗi khi server bắt đầu trả `RETURNING`; đây là tín hiệu cần **mở rộng consumer hoặc giữ compatible behavior**, không phải cứ xóa test.

### 19.2. Điều gì nên thử?

- **Happy path** và các trạng thái hiếm.
- Null, absent, empty, unknown fields, unknown enum values.
- 4xx/5xx, error schema, retry headers.
- Pagination boundary, empty list, giá trị lớn và Unicode.
- Authorization theo role và tenant.
- Job 202/FAILED, webhook duplicate/out-of-order.
- Điều kiện concurrency, idempotency và timeout.
- Độ trễ, payload size, quota và tác động tải.

### 19.3. Contract tests cần bản consumer đang triển khai

Test chống lại **SDK mới nhất** không chứng minh app mobile cũ hoạt động. Cần bộ mẫu có version **thực sự còn được hỗ trợ hoặc được dùng quan trọng**.

### 19.4. Kiểm thử chỉ phủ hành vi đã khai báo

Nếu consumer contract không kiểm tra error code, provider có thể thay lỗi làm hỏng client mà CI vẫn xanh. CDC là công cụ **thu thập kỳ vọng và biến thành test**, không phải bằng chứng tuyệt đối về mọi hành vi không được mô tả.

## 20. Kết hợp OpenAPI diff, test thực tế và canary

Một quy trình đánh giá có thể có bốn lớp:

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi"] --> B["Diff OpenAPI và schema"]
    B --> C["Đối chiếu consumer inventory/impact matrix"]
    C --> D["Chạy consumer contract + integration tests"]
    D --> E{"Có regression chưa giải quyết?"}
    E -->|"Có"| F["Thiết kế tương thích hoặc migration"]
    F --> D
    E -->|"Không"| G["Canary/opt-in theo client"]
    G --> H["Quan sát 4xx, parse errors, latency và business outcomes"]
    H --> I{"Có tác động thực tế?"}
    I -->|"Có"| J["Rollback/disable feature và xử lý"]
    I -->|"Không"| K["Mở rộng rollout, cập nhật contract"]
~~~

### 20.1. Static diff phát hiện được gì?

- Field thêm/xóa/đổi kiểu/required/nullability.
- Enum values.
- Path/method/parameter/status được mô tả.
- Security schemes/scopes và media types.
- Một số breaking changes ở schema/request/response.

Nó **không tự chứng minh** rằng consumer xử lý giá trị mới, hoặc rằng latency/semantics không đổi. Công cụ có thể phân loại một thay đổi là “non-breaking” dựa trên quy tắc chung nhưng không biết decoder strict hay state machine của partner.

### 20.2. Test thực tế phải dựng client có cấu hình thật

Ví dụ một test kỹ thuật:

~~~typescript
type OldOrder = {
  id: string;
  status: "DRAFT" | "PAID" | "SHIPPED" | "CANCELLED";
};

function renderOldClient(order: OldOrder): string {
  switch (order.status) {
    case "DRAFT": return "Nháp";
    case "PAID": return "Đã thanh toán";
    case "SHIPPED": return "Đang giao";
    case "CANCELLED": return "Đã hủy";
  }
}

const eventFromNewProvider = {
  id: "ord-501",
  status: "RETURNING"
};

// Runtime JSON không được TypeScript type tự bảo vệ.
// Phải dùng decoder validation + unknown-state policy trước khi gọi render.
~~~

Một test chỉ dựa vào compile-time TypeScript sẽ bỏ qua trường hợp dữ liệu runtime không thuộc union.

### 20.3. Canary theo consumer thay vì chỉ chia ngẫu nhiên traffic

Một canary 1% tổng request có thể không chạm vào batch cuối tháng hoặc webhook receiver quan trọng. Nên lập canary theo **đường sử dụng và loại consumer**, gồm request hiếm và critical operations; có cơ chế opt-in/feature flag phù hợp.

### 20.4. Chỉ đo HTTP 2xx là chưa đủ

Theo dõi:

- Tỷ lệ 400/401/403/409/412/422/429/5xx.
- SDK deserialization errors.
- Retry volume, timeout, latency p95/p99.
- Pagination duplicates/missing items.
- Tỷ lệ job tạo thành công và hoàn tất.
- Webhook delivery, DLQ, consumer lag.
- Business outcomes: đơn được xác nhận, thanh toán được đối soát, dữ liệu batch đầy đủ.

## 21. Thử nghiệm phản ví dụ: không chỉ kiểm thử consumer “ngoan”

Một thay đổi hay được coi an toàn khi chỉ test client vừa nâng cấp. Cần cố tình chạy các trường hợp trái kỳ vọng của provider:

| Kịch bản | Mục tiêu |
| --- | --- |
| Parser reject unknown property | Phát hiện additive field breaking |
| Closed enum không có default | Phát hiện status mới làm crash/sai nhánh |
| Absent thay null | Kiểm tra nullability/optional handling |
| Timestamp không offset hoặc DST edge | Phát hiện logic thời gian |
| ID > JavaScript safe integer | Phát hiện mất độ chính xác |
| GET danh sách khi có insert/delete giữa các trang | Phát hiện bỏ sót/đọc trùng |
| POST đã commit nhưng response timeout | Phát hiện retry tạo side effect trùng |
| 202 thay 201 | Client có biết poll status không |
| 429 kèm Retry-After | Client có backoff và deadline không |
| Auth scope đổi | Token cũ/mới có được cấp đúng không |
| User đúng tenant nhưng field không được phép | Phát hiện thiếu field-level authorization |
| Webhook sự kiện mới | Dispatcher unknown event có fail-safe không |
| Webhook gửi lặp/sai thứ tự | Receiver có dedup/version không |
| SDK 2.x vs SDK 3.x | Kiểm tra hỗ trợ cả bản đang triển khai |
| Batch offline 30 ngày | Kiểm tra cursor/retention/replay lâu dài |
| CDN cache phiên bản cũ | Tránh stale hoặc trả response sai phân vùng |

### 21.1. Consumer simulator cần phản ánh cách tiêu thụ thật

Nếu production SDK dùng Jackson/Gson/System.Text.Json với tùy chọn strict, test nên dùng cùng parser/config. Một mock HTTP chỉ kiểm tra status 200 không phát hiện lỗi deserialize ở client thật.

### 21.2. Hạn chế dùng dữ liệu thật trong kiểm thử

Tạo dữ liệu synthetic với các giá trị biên, không đưa access token, dữ liệu khách hàng hoặc giao dịch thật vào log/test fixtures. Quyền riêng tư của consumer và môi trường thử nghiệm cũng là một phần của thay đổi API.

## 22. Chiến lược triển khai: mở rộng trước, chuyển đổi, rồi thu hẹp

Một chiến lược phổ biến là **expand–migrate–contract**:

~~~text
Giai đoạn A: Expand
  Server hỗ trợ hợp đồng cũ + capability mới dạng opt-in

Giai đoạn B: Migrate
  Consumer được thông báo, nâng SDK, đổi hành vi, có test/telemetry

Giai đoạn C: Contract
  Loại bỏ behavior cũ khi hết nghĩa vụ hỗ trợ và đủ bằng chứng
~~~

### 22.1. Expand

- Thêm endpoint hoặc parameter opt-in, giữ default behavior cũ.
- Phát event type mới theo subscription chọn phiên bản.
- Trả field mới theo `include` nếu cần, không bắt consumer cũ nhận ngay.
- Chuẩn bị server chấp nhận cả request format cũ/mới có thời hạn.
- Có feature flags theo tenant/client để triển khai có kiểm soát.

### 22.2. Migrate

- Cung cấp tài liệu trước/sau, ví dụ payload và guide theo từng SDK.
- Đối tác có thể deploy rồi xác nhận version.
- Theo dõi traffic từ client cũ, lỗi và kết quả nghiệp vụ.
- Có rollback để tắt khả năng mới khi phát sinh regression.
- Kiểm tra client ít hoạt động theo chu kỳ nghiệp vụ.

### 22.3. Contract

- Ngừng hỗ trợ giao diện cũ theo policy/deprecation window.
- Cập nhật error/status hợp đồng khi client đã chuyển hoặc cần bắt buộc.
- Dừng phát event cũ khi receiver đã xác nhận hỗ trợ mới.
- Loại bỏ code compatibility sau khi có evidence thay vì chỉ theo lịch đoán.

**Không được giữ hai cách hiểu cùng một field vô thời hạn**, vì nguy cơ ambiguity và chi phí bảo trì tăng. Nhưng cũng không nên cắt đột ngột chỉ vì code mới đã deploy.

### 22.4. Dual-write/dual-event cũng có rủi ro

Nếu phát cả `order.paid` và `order.payment_confirmed` cho cùng sự kiện, một receiver subscribe cả hai có thể **xử lý side effect hai lần**. Cần event identity/correlation, version subscriptions hoặc cơ chế mapping đủ rõ để tránh trùng nghiệp vụ.

## 23. Khi nào cần phiên bản API mới?

**Versioning** là công cụ quản lý hợp đồng, không phải điều kiện duy nhất để có tương thích. Một thay đổi được phân loại “major/minor/patch” trong kho mã không tự đảm bảo cách client hoạt động.

### 23.1. Ba lựa chọn thường gặp

| Lựa chọn | Ví dụ | Phù hợp khi |
| --- | --- | --- |
| **Giữ phiên bản, thay đổi tương thích** | Thêm opt-in optional projection | Consumer cũ không bị ảnh hưởng |
| **Feature negotiation/capability flag** | `Prefer` hoặc parameter đã công bố để chọn chế độ mới | Muốn triển khai dần mà không nhân endpoint |
| **API version mới** | `/v2/orders`, media type versioned | Đổi semantics/schema lớn không thể giữ default cũ an toàn |

Version có thể đặt ở path, header hoặc media type theo kiến trúc. **Đừng giả định có một cách versioning đúng duy nhất** cho mọi sản phẩm.

### 23.2. Thêm field có cần tăng major không?

Không thể trả lời chỉ bằng quy tắc chung. Nếu field tùy chọn được tất cả consumer hỗ trợ thì có thể là một thay đổi tương thích trong cùng phiên bản. Nếu consumer quan trọng có strict parser hoặc field làm sai nghiệp vụ, cần giải pháp khác: opt-in, hỗ trợ parser cũ, rollout phối hợp hoặc version.

### 23.3. Đổi bảo mật khẩn cấp có thể không chờ migration thông thường

Một vulnerability đang cho phép truy cập trái quyền không nên bị duy trì chỉ vì client cũ trông chờ hành vi đó. Có thể cần chặn ngay, sau đó hỗ trợ consumer chuyển sang cách hợp lệ; thông tin về tác động vẫn cần rõ ràng.

### 23.4. Version number không cứu semantic ambiguity

Nếu `v2` vẫn dùng `totalAmount` nhưng không công bố đơn vị, client mới vẫn có thể hiểu sai. API version phải đi cùng **schema, quy tắc dữ liệu, errors, auth, retry và hành vi** được mô tả chính xác.

## 24. Deprecation, Sunset và kế hoạch ngừng hỗ trợ

Khi loại bỏ một operation hoặc behavior, cần phân biệt:

- **Deprecated:** provider không khuyến khích sử dụng và công bố kế hoạch chuyển đổi; **chưa đồng nghĩa đã ngừng hoạt động**.
- **Sunset:** thời điểm dự kiến tài nguyên/phiên bản hoặc khả năng được ngừng cung cấp theo chính sách.
- **Removal:** thực tế không còn hỗ trợ hoặc endpoint đã chuyển trạng thái theo hợp đồng.

### 24.1. Thông báo nhiều kênh

- Changelog và migration guide.
- Email/portal cho owner của từng consumer.
- Dashboard riêng cho phiên bản client đang dùng.
- Headers thông báo deprecation/sunset khi phù hợp.
- Tài liệu OpenAPI/SDK và thử nghiệm môi trường sandbox.
- Nhắc lại trước hạn và hỗ trợ đối tác có chu kỳ deploy chậm.

Một HTTP header không đảm bảo chủ sở hữu batch job cuối tháng đã đọc được thông báo.

### 24.2. Ví dụ thông báo ở response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Sat, 01 Jan 2028 00:00:00 GMT
Link: <https://docs.example.net/migrations/orders-v2>; rel="deprecation"

{
  "id": "ord-501",
  "status": "PAID"
}
~~~

Đây là **minh họa cú pháp**. `Deprecation` sử dụng structured field date theo RFC 9745, `Sunset` có định dạng HTTP-date theo RFC 8594. Hai mốc phải được chốt thống nhất trong chính sách thực tế; timestamp/date ở ví dụ không phải lịch phát hành cụ thể. Header có thể bị client/intermediary bỏ qua, nên không dùng chúng làm phương thức thông báo duy nhất.

### 24.3. Một migration guide tối thiểu

| Nội dung | Câu trả lời cần có |
| --- | --- |
| Cái gì sẽ thay đổi? | Operation/field/event/status/semantics cụ thể |
| Ai bị ảnh hưởng? | SDK, mobile, batch, B2B, webhook subscriptions nào |
| Vì sao thay? | Lý do nghiệp vụ, độ tin cậy, bảo mật hay hiệu năng |
| Cần làm gì? | Code sample before/after, schema mới |
| Deadline? | Mốc opt-in, bắt buộc, sunset, rollback window |
| Cách tự kiểm tra? | Contract tests, sandbox, version endpoint |
| Khi có lỗi? | Hỗ trợ, error code, cơ chế rollback/đối soát |

### 24.4. Nghĩa vụ hỗ trợ khác nhau theo hợp đồng

Consumer nội bộ có thể phối hợp release nhanh, trong khi đối tác bên ngoài hoặc ứng dụng di động có nghĩa vụ hỗ trợ bản cũ lâu hơn. Chính sách versioning nên tính **thời gian nâng cấp thực tế**, không dựa kỳ vọng nhà cung cấp.

## 25. Ứng dụng di động, offline clients và SDK cũ: thử thách tồn tại phiên bản

### 25.1. Mobile có “đuôi phiên bản” dài

Một ứng dụng phát hành bản mới trên app store không đồng nghĩa mọi thiết bị chạy bản đó. Người dùng có thể:

- Tắt cập nhật tự động.
- Ở lâu trong mạng yếu/offline.
- Dùng thiết bị không được hỗ trợ bản mới.
- Mở app cũ sau nhiều tuần, đồng bộ một loạt thao tác.
- Giữ cache/token và dữ liệu được tạo theo schema cũ.

Đổi request required field hoặc xóa endpoint có thể khiến app cũ **mất khả năng gửi dữ liệu**, kể cả khi bản mới đã phát hành.

### 25.2. Capability negotiation

Nếu client có thể gửi capability identifier:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
X-Client-Capabilities: order-status-v2
~~~

Server có thể chọn representation/behavior theo contract. Đây là **header tùy biến minh họa**, không phải header chuẩn HTTP; nếu chọn cách này cần định nghĩa bảo mật, cache partitioning, version support và cách chống client giả khai.

### 25.3. Không chỉ kiểm tra nhãn phiên bản client

Một client tự khai `X-App-Version: 4.0` có thể không thực sự hỗ trợ tính năng đó. **Không dùng dữ liệu tự khai làm cơ sở cấp thêm quyền hoặc bỏ kiểm tra bảo mật**. Feature negotiation giúp tương thích, không thay authz.

### 25.4. SDK generated code cần test phiên bản thư viện và runtime

Một schema diff có thể sinh:

- Phương thức SDK đổi tên hoặc signature.
- Kiểu `string?` thành `string`, gây lỗi compile.
- Enum union thay đổi, phát sinh exhaustive-switch error.
- Generic type và serialization setting khác.
- HTTP client retry/deadline thay đổi mặc định.

Phát hành SDK mới nên có **changelog và migration guide**, đồng thời provider phải nhớ rằng nhiều consumer vẫn đang chạy binary SDK cũ.

## 26. Tình huống xuyên suốt: mở rộng API giao hàng cho đối tác

Nền tảng A cung cấp `GET /v1/shipments/{id}`, `POST /v1/shipments` và webhook `shipment.updated` cho nhiều consumer.

### 26.1. Hợp đồng hiện hành

~~~http
GET /v1/shipments/shp-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "shipmentId": "shp-501",
  "status": "IN_TRANSIT",
  "eta": "2026-12-01T12:00:00Z"
}
~~~

Các bên tiêu thụ:

- **Client M:** mobile 3.x hiển thị tình trạng vận chuyển.
- **Client J:** Java SDK 2.x của đối tác kho, decode enum strict.
- **Client D:** batch ETL cuối tháng lưu trạng thái giao hàng vào bảng phân tích.
- **Client W:** webhook receiver tạo ticket hỗ trợ nếu shipment giao thất bại.

Provider dự định:

1. Thêm field `deliveryWindow`.
2. Thêm trạng thái `RETURNING`.
3. Chuyển một số lệnh tạo shipment sang **202 + operation ID** khi cần xử lý chậm.
4. Gửi webhook `shipment.returning` khi có chuyển hoàn.

### 26.2. Đánh giá từng thay đổi

| Thay đổi | Client M | Client J | Client D | Client W |
| --- | --- | --- | --- | --- |
| Thêm `deliveryWindow` | Có thể bỏ qua | Parser có strict không? | Schema ETL có thêm cột không? | Không trực tiếp nếu event không đổi |
| Enum `RETURNING` | UI cần fallback | Có thể parse lỗi | Mapping dimension cần hỗ trợ | Receiver có logic event mới không? |
| POST đôi lúc trả 202 | App phải poll job | SDK kỳ vọng 201 có thể lỗi | Có thể không gọi POST | Không trực tiếp |
| Webhook `shipment.returning` | Không trực tiếp | Không trực tiếp | Nếu ETL dùng event thì có | Cần subscription/handler mới |

**Kết luận không được ghi chung “tất cả additive, an toàn”.** Rủi ro lớn nhất là SDK J không hiểu RETURNING, client M hiểu nhầm status và lệnh tạo shipment bị coi thành công trước khi job hoàn thành.

### 26.3. Kế hoạch mở rộng an toàn

**Giai đoạn 1:** Provider thêm `deliveryWindow` theo opt-in hoặc đảm bảo parser của consumer quan trọng chấp nhận field; duy trì semantics cũ.

**Giai đoạn 2:** SDK J thêm `UNKNOWN` handling và trạng thái RETURNING; mobile M cập nhật UI với fallback an toàn; ETL D cập nhật dimension/schema.

**Giai đoạn 3:** Tạo capability để client chủ động chọn chế độ async hoặc endpoint mới rõ nghĩa. Các client chỉ biết 201 tiếp tục dùng behavior cũ trong giai đoạn hỗ trợ.

**Giai đoạn 4:** Webhook W đăng ký event mới, thử duplicate, ordering, signature và replay. Không ngừng phát notification cũ nếu còn hợp đồng hoặc consumer quan trọng chưa chuyển.

**Giai đoạn 5:** Canary theo từng client, đo 4xx, parse errors, job completion và webhook failures. Mở dần sau khi owner xác nhận và có rollback path.

### 26.4. Đối chiếu response cũ/mới

Với API response mới:

~~~json
{
  "shipmentId": "shp-501",
  "status": "RETURNING",
  "eta": null,
  "deliveryWindow": null
}
~~~

Cần test:

- Mobile xử lý `RETURNING` và `eta=null` ra sao.
- SDK strict có deserialize được không.
- ETL có ghi nhận `RETURNING` hay gán nhầm DELIVERED.
- Khách chỉ có quyền xem shipment của tenant mình có thấy field mới hay dữ liệu thừa không.

### 26.5. Đừng dùng compatibility để che lỗi phân quyền

Nếu field mới `returnReasonInternal` chứa ghi chú nhạy cảm, không thêm vào response công khai chỉ vì “SDK cũ bỏ qua unknown fields”. **Đảm bảo dữ liệu tối thiểu và field-level authorization là điều kiện bắt buộc**, song song với tương thích.

### 26.6. Tiêu chí “đã sẵn sàng” của từng consumer

| Consumer | Bằng chứng chấp nhận |
| --- | --- |
| M | Test app 3.x/4.x, UI hiển thị unknown và trạng thái chuyển hoàn đúng |
| J | Test SDK 2.x/3.x với fixtures field/enum mới |
| D | Chạy mô phỏng batch cuối tháng, đối chiếu số lượng và trạng thái |
| W | Test event mới, retry, signature, duplicate, ordering và DLQ |

Đừng đánh dấu toàn bộ đối tác là “migrated” nếu chỉ một trong bốn đường sử dụng đã nâng cấp.

## 27. Giao tiếp và quản trị thay đổi theo vòng đời

Một thay đổi API nên có thông tin đủ rõ để người sở hữu consumer quyết định.

### 27.1. Phiếu thay đổi gợi ý

~~~yaml
changeId: CHANGE-2026-124
api: Shipments API
operation: GET /v1/shipments/{shipmentId}
proposedChange: Add RETURNING status value
riskCategory: response-enum-expansion
affectedConsumers:
  - mobile-3.x
  - warehouse-java-sdk-2.x
  - monthly-etl
status: impact-assessment
migration:
  - addUnknownStateFallback
  - regenerateAndTestSdk
  - updateDataWarehouseMapping
rollout:
  - optInPartners
  - canary
  - gradualEnablement
rollback:
  - disableNewStatusEmissionWhereBusinessSafe
validation:
  - consumerContractTests
  - parserTests
  - endToEndBusinessChecks
~~~

Đây là **mẫu quản trị nội bộ minh họa**, không phải schema OpenAPI chuẩn. Trong thực tế có thể bổ sung owner, mức độ quan trọng, lịch và bằng chứng test.

### 27.2. Những câu hỏi cần người chịu trách nhiệm trả lời

1. Consumer nào còn được hỗ trợ?
2. Có client không kiểm soát được phiên bản?
3. Thay đổi có tác động dữ liệu, bảo mật, pháp lý hoặc tài chính?
4. Có thể rollout bằng opt-in hoặc chạy song song không?
5. Có cần migration cho dữ liệu/ETL lịch sử?
6. Có sandbox/mock, SDK và test fixtures trước rollout không?
7. Có thể rollback mà không làm sai state mới đã commit không?
8. Ai theo dõi dashboard/cảnh báo?
9. Khi nào có thể ngừng hỗ trợ behavior cũ?
10. Làm sao chứng minh migration đã thành công, không chỉ deploy xong?

### 27.3. Rollback cũng cần được đánh giá tương thích

Nếu provider bắt đầu tạo trạng thái `RETURNING`, sau đó tắt việc phát trạng thái mới, **các tài nguyên đã ở RETURNING vẫn tồn tại**. Rollback code không tự biến dữ liệu về trạng thái cũ. Cần kế hoạch xử lý **data đã ghi theo schema/semantics mới**, tránh rollback làm hệ thống không đọc được dữ liệu của chính mình.

### 27.4. Dữ liệu lịch sử có tuổi thọ khác client

Một webhook cũ có thể còn trong DLQ để replay, một báo cáo cũ có thể chứa enum từ hai năm trước, còn bản ghi trong data lake có thể dùng field đã ngừng. Tiến hóa hợp đồng cần tính **lịch sử dữ liệu và khả năng đọc lại**, không chỉ traffic trực tuyến.

## 28. Những ngộ nhận cần tránh

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “Thêm field JSON là luôn backward compatible.” | Parser strict, ETL schema, nullability và hiệu năng có thể bị ảnh hưởng |
| “Optional nghĩa là có thể trả null.” | Optional và nullable là hai tính chất khác nhau |
| “Enum mới chỉ là thêm giá trị.” | Closed enum/switch có thể crash hoặc sai nghiệp vụ |
| “TypeScript union sẽ tự loại JSON sai tại runtime.” | Type system không tự validate dữ liệu từ mạng |
| “API không đổi path là không breaking.” | Semantics, status, auth, timeout và pagination có thể đổi |
| “OpenAPI diff xanh nghĩa client chắc chắn an toàn.” | Công cụ không biết mọi hành vi thực tế/operational contract |
| “SDK mới test pass là tất cả client test pass.” | Binary/SDK cũ vẫn tồn tại |
| “Web app luôn deploy cùng provider.” | Tabs/cache/offline và môi trường khác có thể giữ bản cũ |
| “Mobile user sẽ cập nhật ngay.” | Phiên bản cũ có thể tồn tại lâu |
| “Đối tác A là một consumer.” | Một đối tác có nhiều app, batch và receiver khác nhau |
| “Không có traffic một tuần là không còn sử dụng.” | Job tháng/quý có thể chưa chạy |
| “Giữ JSON shape là giữ behavior.” | Ý nghĩa status, đơn vị, default, ordering vẫn có thể đổi |
| “Chỉ cần quan tâm success responses.” | Error codes, Retry-After và timeout quyết định cách phục hồi |
| “Mọi client nên bỏ qua unknown enum như đã thành công.” | Trạng thái nhạy cảm phải fail-safe |
| “Thay 201 bằng 202 không phá gì.” | Client phải theo dõi operation, không thể coi đã hoàn tất |
| “Webhook mới không tác động consumer REST.” | Có thể có consumer dùng cả REST và webhook |
| “Giảm rate limit không liên quan tương thích.” | Batch và retry có thể ngừng hoạt động |
| “Version v2 giải quyết mọi thứ.” | V2 vẫn cần schema, semantics, migration và kiểm thử |
| “Deprecated nghĩa endpoint đã tắt.” | Deprecation là cảnh báo/hướng chuyển, không mặc định removal |
| “Sunset header đủ để mọi đối tác biết.” | Cần nhiều kênh thông báo và xác nhận |
| “Tương thích nghĩa phải giữ lỗ hổng bảo mật cũ.” | Security fix có thể bắt buộc; phải hỗ trợ migration hợp lệ |
| “Rollback code sẽ hoàn tác dữ liệu mới.” | Data đã commit có thể cần migration hoặc backward reader |
| “HTTP 200 nghĩa batch không mất dữ liệu.” | Có thể mất/trùng bản ghi mà không có lỗi HTTP |

## 29. Câu hỏi tự kiểm tra

**Câu 1.** API thêm `deliveryWindow` tùy chọn vào response. Đã có thể kết luận tương thích chưa?

**Trả lời:** Chưa. Phải kiểm tra strict parser, schema ETL, nullability, response size và nhóm consumer thực sự đọc response.

**Câu 2.** Vì sao thêm giá trị enum `RETURNING` có thể nguy hiểm hơn thêm một string field mới?

**Trả lời:** Client có thể dùng closed enum hoặc switch exhaustive và không có nhánh unknown; có thể crash hoặc quyết định sai trong workflow.

**Câu 3.** Provider thêm request field `salesChannel` bắt buộc. Client cũ bị gì?

**Trả lời:** Client không gửi field đó sẽ nhận lỗi validation. Cần optional/default an toàn, migration hoặc phiên bản mới trước khi bắt buộc.

**Câu 4.** Vì sao chuyển POST từ 201 sang 202 có thể breaking dù vẫn cùng URL?

**Trả lời:** 201 thường mô tả tài nguyên được tạo thành công, còn 202 chỉ tiếp nhận job; client phải hiểu operation ID và theo dõi kết quả cuối.

**Câu 5.** Một batch chỉ chạy cuối tháng. Telemetry một tuần không có request. Có thể ngừng endpoint không?

**Trả lời:** Không đủ bằng chứng. Cần xem chu kỳ nghiệp vụ, owner, hợp đồng, lịch job và dữ liệu lịch sử.

**Câu 6.** Consumer-driven contract tests có thay hoàn toàn E2E tests không?

**Trả lời:** Không. Chúng xác nhận kỳ vọng đã mô tả; vẫn cần kiểm thử behavior, hiệu năng, phân quyền, retry, dữ liệu thực tế và end-to-end outcomes.

**Câu 7.** Một SDK typed parser từ chối unknown JSON property, nhưng web JS bỏ qua. API có tương thích không?

**Trả lời:** Chỉ có thể nói tương thích với **web JS trong kịch bản đã kiểm tra**; chưa tương thích với SDK strict.

**Câu 8.** Đổi default sort của collection có thể làm batch sai thế nào?

**Trả lời:** Kết hợp phân trang và dữ liệu thay đổi có thể khiến batch bỏ sót hoặc đọc trùng bản ghi; cần stable sort, cursor/snapshot contract và kiểm thử.

**Câu 9.** Vì sao đổi auth scope là thay đổi hợp đồng dù request/response JSON không đổi?

**Trả lời:** Token trước đây hợp lệ có thể nhận 403; owner phải cấp mới scope và cập nhật flow.

**Câu 10.** Có nên giữ hành vi lộ dữ liệu ngoài tenant để tránh làm hỏng client cũ?

**Trả lời:** Không. Cần sửa quyền và bảo mật; hỗ trợ consumer chuyển sang truy cập hợp pháp thay vì giữ lỗ hổng.

**Câu 11.** Provider đã rollout status mới và muốn rollback. Có rủi ro gì?

**Trả lời:** Dữ liệu đã có status mới có thể không đọc được bởi code cũ. Rollback cần xử lý cả dữ liệu và reader.

**Câu 12.** Vì sao một client xử lý unknown status bằng `PAID` là nguy hiểm?

**Trả lời:** Nó có thể làm giao hàng, đối soát hoặc thu tiền sai. Unknown phải được xử lý an toàn, không tự đồng nhất với trạng thái thành công.

## 30. Checklist đánh giá thay đổi theo từng bên tiêu thụ

- [ ] Đã liệt kê **consumer IDs, owner, version, operation và tần suất** thực tế.
- [ ] Có xem xét client offline, mobile cũ, batch tháng/quý và webhook receiver.
- [ ] Thay đổi được phân loại theo **request/response/error/auth/pagination/webhook/operational semantics**.
- [ ] Đánh giá **provider mới với client cũ** và **client mới với server cũ** khi rollout lệch phiên bản.
- [ ] Không coi “additive response field” là chắc chắn tương thích.
- [ ] Kiểm tra strict parser, unknown fields, generated SDK và nullability.
- [ ] Phân biệt **absent, null, empty, default** theo schema và nghiệp vụ.
- [ ] Test enum mới bằng client cũ với chính sách unknown/fail-safe.
- [ ] Kiểm tra type/precision, đơn vị tiền, timestamp, timezone và ID lớn.
- [ ] HTTP status, error code, Content-Type, Retry-After và retry semantics còn phù hợp.
- [ ] Đổi 201 → 202 chỉ khi client đã hiểu operation status và kết quả async.
- [ ] OAuth scopes, audience, tenant và field-level authorization được đánh giá.
- [ ] Pagination, sort/filter, totalCount, cursor TTL và consistency được test.
- [ ] URI, method, headers, cache, ETag/If-Match và content negotiation được xem xét.
- [ ] Webhook schema, event types, signature, ordering, retry và replay có migration plan.
- [ ] Độ trễ, payload size, rate limit, quota, concurrency và retention không làm gián đoạn consumer.
- [ ] Có **consumer impact matrix** với bằng chứng và owner, không chỉ đánh nhãn breaking.
- [ ] Chạy static OpenAPI diff **và** contract/integration/e2e tests với SDK đang dùng.
- [ ] Bao phủ kịch bản hiếm, error, concurrency, timeout và dữ liệu biên.
- [ ] Có canary/opt-in theo **loại consumer**, không chỉ phần trăm traffic chung.
- [ ] Có metrics HTTP, parse errors, business outcomes, webhook failures và dữ liệu bị bỏ sót.
- [ ] Nếu cần migration, có **expand–migrate–contract**, versioning hoặc feature negotiation phù hợp.
- [ ] Deprecation/Sunset có lịch, guide, thông báo nhiều kênh và hỗ trợ chủ sở hữu.
- [ ] Không giữ hành vi mất an toàn chỉ vì tương thích.
- [ ] Kế hoạch rollback tính đến **dữ liệu đã ghi theo schema/semantics mới**.
- [ ] Đã xác nhận readiness của từng client/SDK/job/receiver, không chỉ một đối tác chung.
- [ ] Có hướng xử lý khi consumer không nâng cấp đúng hạn hoặc không thể liên lạc.
- [ ] Quyết định cuối được ghi thành **hợp đồng và bằng chứng kiểm thử** có thể tra cứu.

## 31. Kết luận và tài liệu tham khảo

**Tương thích API là một quan hệ giữa thay đổi của provider và hành vi cụ thể của từng consumer**, không phải một thuộc tính có thể khẳng định tuyệt đối chỉ từ diff schema. Một JSON field mới có thể an toàn với frontend linh hoạt nhưng phá SDK parser strict. Một enum mới có thể khiến app mobile cũ hiểu sai trạng thái. Một thay đổi không đụng JSON như giảm rate limit, đổi HTTP status, quyền hoặc thời hạn webhook cũng có thể làm hỏng tích hợp.

Khi đánh giá, hãy **lập inventory consumer**, phân tích chiều request/response, thu thập kỳ vọng qua contract tests, kiểm thử các phiên bản thực tế, thiết kế **ma trận ảnh hưởng**, triển khai từng bước và quan sát kết quả nghiệp vụ. Nếu không thể bảo toàn behavior cũ, cần kế hoạch **opt-in, version mới, migration, deprecation/sunset** với mốc và trách nhiệm rõ.

Điều quan trọng nhất là đặt câu hỏi **“Bên tiêu thụ này sẽ diễn giải và hành động thế nào với dữ liệu/kết quả mới?”**. Từ đó, hợp đồng API có thể tiến hóa có trách nhiệm mà vẫn giữ tính đáng tin cậy, bảo mật và khả năng tích hợp của các hệ thống phụ thuộc.

**Tài liệu tham khảo định hướng:** OpenAPI Specification 3.1; JSON Schema 2020-12; RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 8594 (*The Sunset HTTP Header Field*); RFC 9745 (*The Deprecation HTTP Response Header Field*); RFC 7386 (*JSON Merge Patch*); CloudEvents Specification 1.0 (khi sử dụng event envelope chuẩn); các phương pháp consumer-driven contract testing và expand–migrate–contract. Các URI, dữ liệu, SDK versions, lịch nâng cấp, giới hạn và chính sách trong bài là ví dụ học tập, cần xác minh theo hợp đồng và môi trường thực tế.

