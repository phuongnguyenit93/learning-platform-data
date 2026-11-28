# Thêm trường, thêm endpoint và giới hạn của giả định thay đổi an toàn

Một API đã có người dùng hiếm khi được phép đứng yên. Đội sản phẩm cần bổ sung trường dữ liệu, công bố endpoint mới, hỗ trợ thêm trạng thái đơn hàng hoặc mở rộng khả năng lọc. Những thay đổi này thường được gọi là **additive changes** — thay đổi mang tính bổ sung, không chủ ý xóa hay sửa thành phần cũ. Vì vậy chúng thường được xem là "an toàn" và có thể triển khai mà không tăng phiên bản lớn của API.

Nhưng **"chỉ thêm" không đồng nghĩa "mọi client cũ đều hoạt động đúng"**. Một client có thể dùng JSON parser từ chối trường lạ; code sinh từ OpenAPI có thể map enum thành danh sách đóng; một trường mới có giá trị mặc định thay đổi hành vi tạo đơn; endpoint mới có thể va vào route động hiện có; hoặc một field nhạy cảm bị ghi vào log/cache trước khi consumer cập nhật chính sách. Tính tương thích phải được kiểm chứng theo **hành vi thực tế của từng consumer**, không chỉ theo số lượng dòng diff của schema.

Bài học **“Thêm trường, thêm endpoint và giới hạn của giả định thay đổi an toàn”** thuộc chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** của module `INTEGRATION_API_FUNDAMENTALS`. Module này xây dựng nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: dữ liệu trao đổi, request–response, HTTP, lỗi, phiên bản, bảo mật, độ tin cậy và hiệu năng. Chúng ta sẽ dùng các tình huống tích hợp đơn hàng B2B để đánh giá những thay đổi tưởng như không phá vỡ API.

**Ý chính:**

> Một thay đổi chỉ được coi là tương thích khi **các client thuộc phạm vi hỗ trợ vẫn có thể gửi request cũ, diễn giải response mới và đạt kết quả nghiệp vụ đúng** dưới các điều kiện đã công bố. Khả năng chấp nhận thay đổi không đến từ từ khóa "optional" hay việc tăng số lượng endpoint; nó đến từ hợp đồng, hành vi parser/SDK, phụ thuộc vận hành và kiểm thử.

Sau bài này, bạn có thể:

1. Phân biệt **thay đổi bổ sung ở cấu trúc** với **tương thích về ngữ nghĩa và hành vi**.
2. Đánh giá tác động khi thêm field vào response, thêm input tùy chọn, thêm enum value và thêm nested object.
3. Nhận diện rủi ro từ `unknown fields`, `null`, giá trị mặc định, kiểu dữ liệu, validation và client code generation.
4. Phân tích việc thêm endpoint xét route precedence, auth, rate limit, caching, version và documentation.
5. Dùng bảng tương thích, OpenAPI diff, contract tests và consumer-driven tests để giảm rủi ro.
6. Lập kế hoạch rollout, quan sát và rollback cho một thay đổi API qua nhiều hệ thống.
7. Biết lúc nào nên thêm endpoint/field trong cùng version và lúc nào cần capability opt-in, version mới hoặc migration.

## 1. “Tương thích” luôn có hướng và có đối tượng

Cụm “API mới tương thích với API cũ” chưa đủ nếu không nói ai là bên tạo và ai là bên nhận dữ liệu.

Một hệ thống tích hợp thường có:

~~~mermaid
flowchart LR
    C1["Client v1"] --> G["API Gateway"]
    C2["Client v2"] --> G
    G --> S["Orders API v2"]
    S --> D[("Orders DB")]
    S --> E["Webhook/Event consumers"]
~~~

Trong quá trình triển khai, có thể tồn tại đồng thời:

- Client cũ sử dụng server mới.
- Client mới truy cập server cũ do các vùng triển khai chưa đồng bộ.
- Server và client dùng **cùng một schema danh nghĩa** nhưng parser hoặc business logic khác nhau.
- Một ứng dụng trung gian chuyển tiếp dữ liệu sang service khác với quy tắc validation riêng.
- Webhook receiver chậm cập nhật hơn provider nhiều tuần.

Do đó, nên hỏi theo cặp:

| Cặp tương tác | Câu hỏi |
| --- | --- |
| Client v1 → Server v2 | Server mới còn hiểu request cũ và trả response client cũ xử lý được không? |
| Client v2 → Server v1 | Client mới có tính đến môi trường server chưa hỗ trợ field/endpoint mới không? |
| Server v2 → Consumer webhook v1 | Consumer cũ có chấp nhận event payload mới không? |
| Gateway config v1 → Backend v2 | Route/auth/caching/timeout có thực sự cho request mới đi qua không? |
| SDK cũ → Contract mới | Deserializer, validator, enum switch và exception mapping có còn hợp lệ không? |

**Backward compatibility** thường nói tới việc consumer cũ vẫn làm việc với provider mới. **Forward compatibility** thường nói tới consumer được thiết kế để chịu được những phần mở rộng mà nó chưa biết. Cụ thể tới đâu phụ thuộc giao thức và phạm vi hỗ trợ đã thỏa thuận.

## 2. Hình thức bổ sung và tương thích thực tế khác nhau

Giả sử API ban đầu trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000
}
~~~

Sau một đợt phát hành, response thêm:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "totalAmountMinor": 350000,
  "fulfillmentChannel": "partner-warehouse"
}
~~~

Về mặt **JSON object shape**, server chỉ thêm một key. Với client bỏ qua key chưa biết, thay đổi thường không ảnh hưởng. Nhưng client có thể:

- Deserialize vào lớp có cài đặt `failOnUnknownProperties=true`.
- Xác thực response bằng schema với `additionalProperties: false`.
- So sánh toàn bộ JSON với chuỗi cố định hoặc golden snapshot.
- Dùng HMAC/hash toàn body theo một contract không cho thay đổi.
- Ghi mọi field vào log không có chính sách masking.
- Map generic JSON vào database có số cột/giới hạn cố định.
- Hiển thị tất cả thuộc tính tùy ý mà không escape nội dung.

Vậy tính an toàn cần xét cả **hợp đồng đã công bố** và **consumer thật**. Nếu hợp đồng cũ **bắt buộc đúng ba field và từ chối field khác**, việc thêm field có thể là breaking change, không thể chỉ yêu cầu client "phải linh hoạt" sau khi đã phát hành.

### Ba mức đánh giá

1. **Structural:** JSON/OpenAPI có còn đúng kiểu, field required/optional và đường dẫn không?
2. **Behavioral:** cùng request cũ có còn tạo ra cùng ý nghĩa và side effect hợp lệ không?
3. **Operational/security:** giới hạn response size, quota, authorization, logging, cache, latency, lỗi và deployment có còn phù hợp không?

Chỉ đạt mức structural **chưa đủ** để khẳng định tương thích end-to-end.

## 3. Ma trận nhanh: thay đổi nào thường an toàn?

| Thay đổi | Đánh giá mặc định | Điều kiện/rủi ro nổi bật |
| --- | --- | --- |
| Thêm **response field** không bắt buộc | Thường có thể tương thích | Consumer cho phép unknown field, không phụ thuộc exact body |
| Thêm **optional request field** | Thường có thể tương thích | Request cũ giữ nguyên ngữ nghĩa/default; service cũ có thể reject field mới |
| Thêm endpoint hoàn toàn mới | Thường có thể tương thích | Không va route, auth, cache, resource limits, method/URI hiện có |
| Thêm field vào **required list** của request | Thường breaking với client cũ | Client cũ không gửi field |
| Thêm enum value ở response | Có thể breaking | Exhaustive switch, enum decoder nghiêm ngặt |
| Mở rộng enum được chấp nhận ở request | Thường tương thích với request cũ | Nhưng server cũ có thể từ chối client mới; semantics phải rõ |
| Thêm field với default làm thay đổi side effect | Có thể breaking | Request cũ tạo tài nguyên theo hành vi mới |
| Đổi field từ nullable sang non-null | Có thể breaking | Response cũ có null, client/server kỳ vọng khác |
| Đổi non-null response thành nullable | Thường breaking | Client cũ dereference trực tiếp |
| Đổi ý nghĩa field, đơn vị tiền, timezone | Breaking về ngữ nghĩa | Schema có thể y hệt nhưng dữ liệu sai |
| Thêm status code HTTP mới | Có thể breaking | SDK/error handler có nhánh đóng theo status |
| Thêm lỗi validation chặt hơn | Có thể breaking | Request cũ từng hợp lệ bị từ chối |
| Thêm limit thấp hơn | Có thể breaking | Request hợp lệ cũ nhận `413`/`429` |
| Thêm response header | Thường tương thích | Nhưng cache/cookies/security semantics có thể đổi |
| Thêm query parameter hỗ trợ | Thường tương thích | Nếu không thay default/filter/sort của request cũ |
| Thêm webhook event type | Có thể breaking | Receiver không chịu event mới, retry/DLQ bão hòa |

**Đây là ma trận sàng lọc**, không phải quy tắc tự động quyết định version. Tính tương thích còn phụ thuộc tiêu chuẩn đã cam kết, ngôn ngữ, SDK và hành vi người dùng.

## 4. Trường response mới: phía client có chấp nhận phần chưa biết?

Một response JSON là object có thể thêm thuộc tính theo thời gian **nếu contract cho phép**. Client nên parse những field cần dùng và bỏ qua field chưa biết khi điều đó phù hợp mô hình dữ liệu.

### Consumer khoan dung theo hợp đồng

~~~python
def parse_order(body: dict) -> dict:
    required = ["id", "status", "totalAmountMinor"]
    for key in required:
        if key not in body:
            raise ValueError("Missing required field: " + key)
    return {
        "id": str(body["id"]),
        "status": str(body["status"]),
        "totalAmountMinor": int(body["totalAmountMinor"]),
    }
~~~

Đoạn code minh họa cách **chỉ chọn field đã biết**, không phải validator sản xuất: cần kiểm tra kiểu/chính sách domain chặt chẽ hơn và không chấp nhận chuỗi tùy ý cho mọi field.

### Consumer strict theo schema cũ

~~~json
{
  "type": "object",
  "required": ["id", "status", "totalAmountMinor"],
  "properties": {
    "id": {"type": "string"},
    "status": {"type": "string"},
    "totalAmountMinor": {"type": "integer"}
  },
  "additionalProperties": false
}
~~~

Với một JSON Schema validator thực thi `additionalProperties: false` như trên, việc thêm `fulfillmentChannel` có thể khiến response bị từ chối.

**Không tự tuyên bố "JSON chuẩn nên client buộc bỏ qua field lạ".** JSON xác định cú pháp dữ liệu, còn hành vi từ chối/cho phép unknown properties đến từ schema và parser của ứng dụng.

### Một hợp đồng tiến hóa tốt nên nói rõ

- Response object nào được phép có unknown fields?
- Field mới là optional vì không phải mọi tài nguyên đều có, hay vì rollout chưa đầy đủ?
- Client có được dựa vào field absence để quyết định nghiệp vụ?
- Có phiên bản schema hoặc capability negotiation không?
- Client nào được bảo đảm tương thích, trong khoảng thời gian bao lâu?

## 5. Request và response không đối xứng về khả năng mở rộng

Thêm trường vào **response** và thêm trường vào **request** không cùng rủi ro.

### Server thêm response field

Server v2 gửi dữ liệu mới cho client v1. Câu hỏi chính: client v1 có parse được body nhiều field hơn không?

### Server chấp nhận optional request field

Server v2 nhận request từ client v1 **không có field mới**. Câu hỏi chính: server v2 còn chấp nhận input cũ và giữ hành vi mặc định không?

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

Client v2 có thể thêm:

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}],
  "deliveryPreference": "evening"
}
~~~

Nếu server v1 dùng strict request schema, **client v2 → server v1** có thể bị `400`/`422` vì `deliveryPreference` chưa biết. Đó là vấn đề **forward deployment compatibility**. Vì thế server thường phải hỗ trợ field mới trước khi client bắt đầu bắt buộc gửi nó.

### Không nên mặc nhiên bỏ qua mọi field lạ ở request

Ở request, việc bỏ qua một field client gửi có thể gây **silent failure**:

~~~json
{"shippingAddressId":"addr_17","requireSignatureOnDelivery":true}
~~~

Nếu server cũ bỏ qua `requireSignatureOnDelivery` rồi tạo đơn giao không cần ký nhận, yêu cầu an toàn của khách không được thực thi dù API trả 201.

Vì vậy, chính sách **strict unknown request fields** có thể là lựa chọn đúng để tránh client tưởng đã yêu cầu một thuộc tính có hiệu lực. Response thường có lý do mạnh hơn để chịu được field lạ, nhưng **quyết định phải rõ theo mỗi chiều**.

## 6. “Optional” nói về cú pháp hay về ngữ nghĩa?

Một field không nằm trong danh sách `required` của schema có thể là **tùy chọn về cú pháp**: client được bỏ qua field đó. Nhưng vẫn cần trả lời:

- Khi field vắng mặt, server làm gì?
- Khi field có `null`, có khác với vắng mặt không?
- Khi field có chuỗi rỗng, 0 hoặc false, xử lý thế nào?
- Có default không, default nằm ở contract hay code?
- Giá trị này có thể thay đổi sau khi resource được tạo không?
- Có phải client mới bắt buộc gửi dù schema nói optional?
- Có thể suy từ field khác hay được kế thừa tenant policy?
- Khi rollback, default có giữ nguyên không?

Ví dụ bổ sung tùy chọn:

~~~json
{
  "customerId": "cus_104",
  "notifyCustomer": false
}
~~~

Nếu request cũ không có `notifyCustomer` và trước đây hệ thống **không gửi thông báo**, nhưng sau rollout server mặc định thành `true`, request cũ nay tạo ra side effect mới. Đây là **breaking behavior**, dù `notifyCustomer` optional.

### Đặt default trên hai mặt

| Trường hợp | Hành vi kỳ vọng theo contract |
| --- | --- |
| Field vắng mặt | Giữ hành vi lịch sử hoặc hành vi đã công bố |
| Field `null` | Không nhất thiết giống vắng mặt |
| Field `false` | Giá trị chủ ý, không coi như missing |
| Field `0` | Có thể hợp lệ hoặc không tùy domain |
| Field `""` | Có thể là giá trị trống, cần validate |
| Field không được hỗ trợ | Reject rõ hoặc negotiation, tránh im lặng |

**Field optional chỉ có thể an toàn khi ý nghĩa khi vắng mặt cũng tương thích.**

## 7. Phân biệt absent, null, empty và default

Bốn input sau khác nhau:

~~~json
{}
~~~

~~~json
{"deliveryNote": null}
~~~

~~~json
{"deliveryNote": ""}
~~~

~~~json
{"deliveryNote": "Giao sau 18 giờ"}
~~~

Trong một API tạo resource, hợp đồng có thể chọn:

- **Absent:** dùng default hoặc không thiết lập.
- **Null:** xóa/không có giá trị hoặc bị reject.
- **Empty string:** ghi chuỗi rỗng hoặc bị reject.
- **Non-empty string:** áp giá trị hợp lệ.

Đặc biệt với `PATCH`, khác biệt rất quan trọng.

### JSON Merge Patch có quy tắc riêng

Theo ngữ nghĩa `application/merge-patch+json`, field vắng mặt không thay đổi field đích; field `null` thường biểu thị **xóa member** khỏi object đích, không đơn thuần “gán null” theo mọi trường hợp.

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Content-Type: application/merge-patch+json

{"deliveryNote": null}
~~~

Một API dùng JSON Patch `application/json-patch+json` lại có biểu diễn thao tác khác. Do đó, không xem **null trong body PATCH** giống null trong POST/PUT hoặc ở response mà bỏ qua media type.

### OAS 3.0 và 3.1 biểu diễn null khác nhau

OpenAPI 3.0 thường dùng:

~~~yaml
type: string
nullable: true
~~~

OpenAPI 3.1 bám JSON Schema 2020-12 và có thể dùng:

~~~yaml
type: [string, "null"]
~~~

Không hoán đổi cú pháp giữa các phiên bản specification mà không xem tooling có hỗ trợ. Trong cả hai trường hợp, **nullable không làm field mặc nhiên optional** và `required` không tự cấm null.

## 8. Thêm field mà client cũ có thể hiểu sai ý nghĩa

Giả sử response cũ:

~~~json
{"id":"ord_517","status":"confirmed","priceMinor":350000}
~~~

Server thêm:

~~~json
{
  "id":"ord_517",
  "status":"confirmed",
  "priceMinor":350000,
  "discountMinor":20000
}
~~~

Nếu `priceMinor` trước đây là **số tiền phải trả sau giảm giá**, nhưng server mới bắt đầu coi `priceMinor` là **giá trước giảm** và yêu cầu client trừ `discountMinor`, đây không còn là thay đổi bổ sung. Client cũ sẽ thu sai tiền.

Một field mới **không được dùng để âm thầm tái định nghĩa field cũ**.

Các ví dụ khác:

- Thêm `timezone` rồi đổi cách hiểu `scheduledAt` cũ từ UTC sang local time.
- Thêm `currency` rồi `amount` cũ đổi đơn vị từ cents sang đơn vị tiền chính.
- Thêm `statusDetail` nhưng chuyển ý nghĩa `status="complete"` sang “đã nhận xử lý”.
- Thêm `active` khiến một GET cũ lọc mặc định chỉ còn active records.
- Thêm `version` rồi server bắt buộc `If-Match` cho mọi PATCH cũ mà chưa có lộ trình tương thích.

**Bảo toàn ngữ nghĩa** là điều kiện tiên quyết trước khi gọi một thay đổi là additive-safe.

## 9. Trường mới nhạy cảm có thể tạo lỗi bảo mật

Một response ban đầu:

~~~json
{
  "id": "cus_104",
  "displayName": "Khách hàng B2B"
}
~~~

Server thêm:

~~~json
{
  "id": "cus_104",
  "displayName": "Khách hàng B2B",
  "personalEmail": "customer@example.com"
}
~~~

Dù client không dùng `personalEmail`, việc thêm trường có thể khiến:

- Gateway/CDN cache response chứa PII theo key cũ.
- Client SDK log toàn bộ body vào telemetry.
- Data warehouse ingest toàn bộ JSON mà chưa phân loại PII.
- Field được xuất cho role không có quyền tương ứng.
- OpenAPI/generator tạo accessor làm dữ liệu dễ lan rộng hơn.
- Chính sách retention, export/delete dữ liệu cá nhân bị vi phạm.

Vì thế, **thêm field** cần security/privacy review, field-level authorization, logging redaction, cache policy và data classification, đặc biệt khi field nằm trong tài nguyên nhiều tenant.

Không được cho rằng response đã auth ở route level thì mọi field bổ sung đều có thể được trả cho tất cả principal có quyền đọc route đó.

## 10. Thêm request field phải đi cùng validation và phân quyền

Một endpoint `POST /v1/orders` trước đây cho phép:

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

Product muốn thêm:

~~~json
{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}],
  "requestedDiscountPercent": 15
}
~~~

Field mới không chỉ cần validator kiểu số và range `0..100`. Service phải biết:

- Caller có quyền tự chọn giảm giá không?
- Mức giảm có vượt contract của tenant không?
- Có cần approval/role đặc biệt không?
- Có làm thay đổi giá/side effect khi field vắng mặt không?
- Field này có bị mass assignment vào entity nhạy cảm không?
- Khi server v1 bỏ qua field này, client v2 có bị hiểu nhầm rằng giảm giá đã được áp không?

Một request có schema hợp lệ chưa chắc được phép thực thi. **Phân quyền theo field và nghiệp vụ** thuộc trách nhiệm backend có đủ ngữ cảnh.

### Mô hình allowlist

~~~python
def build_order_create_command(body, principal):
    allowed = {"customerId", "items", "deliveryPreference"}
    unknown = set(body) - allowed
    if unknown:
        raise ValidationError("Unsupported request properties")

    if "requestedDiscountPercent" in body:
        raise ForbiddenOrUnsupportedFieldError()

    return validate_and_authorize_order_command(body, principal)
~~~

Code trên **minh họa**, không phải thiết kế sản xuất: việc kiểm tra quyền thay đổi theo role, business policy và rollout flag. Nó cho thấy không nên tự map mọi field mới thành thuộc tính của record chỉ vì client gửi lên.
## 11. Thêm thuộc tính lồng nhau: lưu ý object đóng và bất biến dữ liệu

Một response cũ có object con:

~~~json
{
  "id": "ord_517",
  "shipping": {
    "carrier": "fast-express",
    "trackingId": "trk_901"
  }
}
~~~

Sau đó thêm `shipping.estimatedDeliveryAt`:

~~~json
{
  "id": "ord_517",
  "shipping": {
    "carrier": "fast-express",
    "trackingId": "trk_901",
    "estimatedDeliveryAt": "2026-12-01T09:00:00Z"
  }
}
~~~

Nếu client cho phép mở rộng top-level object nhưng **strict ở object con `shipping`**, thay đổi vẫn có thể bị reject. Không thể kiểm chứng compatibility chỉ bằng cách nhìn schema cấp cao nhất.

### Một số trường hợp đáng chú ý

- Một object trước đây luôn là `{}` nay có các field.
- Trường `shipping` từ vắng mặt chuyển thành object mặc định; client có thể dùng presence để quyết định có giao hàng hay không.
- Một response chứa field `meta` hoặc `links` mà client từng coi là map khóa tùy ý; việc thêm khóa đặc biệt có thể gây xung đột.
- Dùng `oneOf`/`anyOf` làm client chọn schema nhánh khác khi có field mới.
- Dùng discriminator theo một thuộc tính mới khiến generator tạo kiểu union khác, code cũ có thể không xử lý.

**Tính mở rộng phải được đánh giá tại mọi cấp cấu trúc**, không chỉ nơi thay đổi vừa được thêm vào.

## 12. Thay đổi tập hợp, độ dài và thứ tự cũng có thể phá client

Một response cũ:

~~~json
{
  "items": [
    {"sku":"A","quantity":1},
    {"sku":"B","quantity":2}
  ]
}
~~~

Server thêm một loại phần tử hoặc thêm metadata vào mỗi phần tử; về mặt hình thức vẫn là array. Tuy nhiên:

- Client có thể giả định chỉ có một loại item.
- Code có thể dùng `items[0]` làm bản ghi quan trọng nhất.
- Tập hợp lớn hơn gây vượt giới hạn memory/time.
- Một trường mới kích hoạt server-side sorting khác.
- Client dùng exact-length validation.
- Bản ghi null hoặc missing phần tử tạo lỗi ở mapper.
- API list có thể thêm item do chính sách filter/default thay đổi.

Nếu API có phân trang, thêm dữ liệu **không được âm thầm thay đổi hợp đồng cursor, sort order, filter hoặc total count** khi cùng request cũ.

### Không gán thứ tự tùy ý nếu hợp đồng chưa định nghĩa

Nếu API trả list mà không công bố thứ tự, client không nên dựa vào thứ tự nhìn thấy ngẫu nhiên. Tuy nhiên nếu lịch sử và tài liệu đã khiến khách hàng dựa vào thứ tự nhất quán, thay đổi có thể gây tác động vận hành. Nên cung cấp `sort` với giá trị và default rõ, dùng stable tie-breaker khi phân trang.

## 13. Thêm enum value là ví dụ nổi bật của “additive nhưng phá client”

Ban đầu:

~~~json
{"id":"ord_517","status":"pending"}
~~~

Client dùng enum:

~~~typescript
type OrderStatus = "pending" | "confirmed" | "cancelled";

function label(status: OrderStatus): string {
  switch (status) {
    case "pending": return "Đang chờ";
    case "confirmed": return "Đã xác nhận";
    case "cancelled": return "Đã hủy";
  }
}
~~~

Nếu server bổ sung `"on_hold"`, code cũ có thể:

- Không deserialize được JSON vì enum parser từ chối giá trị chưa biết.
- Chạy vào nhánh không có giá trị trả về.
- Coi trạng thái mới là `cancelled` hoặc `confirmed` một cách sai nghiệp vụ.
- Vô tình vô hiệu hóa nút hủy đơn.
- Ném exception và làm toàn bộ màn hình lỗi.

### Thiết kế enum mở rộng có chủ đích

Một chiến lược là thêm trạng thái `unknown` hoặc giữ raw value:

~~~typescript
type KnownOrderStatus = "pending" | "confirmed" | "cancelled";

type ParsedOrderStatus =
  | { kind: "known"; value: KnownOrderStatus }
  | { kind: "unknown"; raw: string };

function parseStatus(raw: string): ParsedOrderStatus {
  const known = ["pending", "confirmed", "cancelled"];
  return known.includes(raw)
    ? { kind: "known", value: raw as KnownOrderStatus }
    : { kind: "unknown", raw };
}
~~~

Đây là **ví dụ minh họa client chịu được enum mới**; quyết định business vẫn phải an toàn: một trạng thái không hiểu rõ **không được tự cho phép ghi, thanh toán, xóa hoặc hoàn tiền**.

### Enum ở request và response có hướng khác nhau

- **Response enum mở rộng:** client cũ cần chịu giá trị lạ hoặc được giữ trong compatibility profile.
- **Request enum mở rộng:** server mới chấp nhận thêm giá trị thường không phá request cũ; nhưng client v2 gửi giá trị đó tới server v1 có thể nhận `400`/`422`.
- **Thay ý nghĩa giá trị cũ:** thường breaking dù không thêm/bớt enum member.

Đừng khẳng định mọi thay đổi enum đều an toàn vì giá trị mới không nằm trong payload cũ; khi rollout, server có thể bắt đầu gửi nó ngay cho resource đã tồn tại.

## 14. Thêm trạng thái workflow mà không phá hành vi tích hợp

Một API job ban đầu trả:

~~~text
queued → running → completed
queued → running → failed
~~~

Sau đó thêm:

~~~text
queued → running → waiting_external → running → completed
~~~

Về cấu trúc, server chỉ thêm enum value `waiting_external`. Nhưng client cũ có thể:

- Poll mãi vì chỉ chấp nhận `queued`/`running` là non-terminal và `completed` là terminal.
- Xem giá trị lạ là lỗi và tạo job mới.
- Hiểu `waiting_external` là `failed`, hiển thị thông báo sai.
- Không biết khi nào nên tăng interval polling.
- Tắt nút cancel vì status ngoài tập được xử lý.

Một cách tiến hóa:

1. Công bố từ trước rằng status có thể có giá trị mới, với **quy tắc unknown state**.
2. Tách field **`terminal`** hoặc `resultAvailability` ổn định nếu hợp lý.
3. Nếu thêm status mới làm thay đổi business outcome, cân nhắc phiên bản/capability.
4. Kiểm thử SDK cũ với body chứa trạng thái mới.
5. Không bắt client cũ tự hiểu hành vi mà nó chưa được thiết kế.

**Không nên thêm Boolean `terminal=false` rồi tự cho rằng client cũ sẽ đọc nó**: client cũ chưa biết field này, nên vẫn phải đánh giá tương thích.

## 15. Thêm endpoint mới có thể va chạm route cũ

Giả sử API hiện có:

~~~text
GET /v1/orders/{orderId}
~~~

Server bổ sung:

~~~text
GET /v1/orders/search
~~~

Về thiết kế, endpoint mới có vẻ độc lập. Nhưng gateway/router có thể đã định tuyến `/v1/orders/search` thành `orderId="search"`, đặc biệt khi route matcher hoặc precedence không rõ.

Một va chạm khác:

~~~text
GET /v1/users/{userId}
GET /v1/users/me
~~~

Nếu `userId` cho phép chuỗi `"me"`, thêm endpoint `/me` thay đổi cách hiểu URI trước đây. Một client từng sử dụng một user thật có ID `me` có thể bị chuyển sang endpoint mới.

### Cách giảm rủi ro

- Xem route table và quy tắc precedence, không chỉ OpenAPI.
- Tránh danh từ reserved collisions trong các path parameter hoặc thêm pattern constraint nếu phù hợp.
- Xác định rõ **static path** và **parameter path** trước khi triển khai.
- Kiểm thử cả route mới và route động cũ với các giá trị cạnh biên.
- Nếu có resource ID hợp lệ trùng static segment, cân nhắc URI mới không nhập nhằng thay vì đổi precedence âm thầm.
- Kiểm tra URL decoding, encoded slash và normalization qua proxy/gateway.
- Đừng cho phép route mới vô tình bypass authentication hoặc tenant policy.

### Ví dụ khác: method và slash

~~~text
POST /v1/orders/{id}/confirmations
POST /v1/orders/{id}/confirmation
GET  /v1/orders/{id}/confirmations/
~~~

Một route mới gần giống route cũ có thể bị gateway normalize path khác backend, tạo `404`/`405` hoặc policy mismatch. Cần test end-to-end đúng phương thức, path, trailing slash và encoding.

## 16. Endpoint mới không hoạt động nếu gateway chưa có hợp đồng tương ứng

Thêm một controller trong service chưa chắc là công bố API thành công. Hệ thống thường có:

~~~mermaid
flowchart LR
    C["Client"] --> W["WAF / Edge"]
    W --> G["API Gateway"]
    G --> S["Orders Service"]
    S --> D[("Database")]
    G -.-> T["Auth / Rate / Metrics"]
~~~

Gateway có thể cần cấu hình:

- Route/method allowlist.
- OAuth audience/scopes hoặc API key policy.
- Tenant identity propagation đáng tin.
- WAF, header/body limits và content-type constraints.
- Rate limit/quota theo operation.
- Timeout, retry, request buffering và upstream routing.
- Cache policy và response headers.
- CORS/preflight nếu dùng trong browser.
- Observability: route template, metrics và logs.
- Error mapping `401/403/404/405/413/429/503/504` theo contract.

Nếu API thêm `POST /v1/export-jobs` nhưng quên giới hạn quota, endpoint mới có thể tiêu thụ tài nguyên lớn dù endpoint cũ không đổi. Nếu quên scope, nó có thể mở đường tạo export cho caller trái quyền.

**Một endpoint mới có thể không phá mã client cũ mà vẫn gây sự cố bảo mật hoặc tính sẵn sàng trên hạ tầng dùng chung.**

## 17. Thêm endpoint mới làm thay đổi tài nguyên chung như thế nào?

Ví dụ server bổ sung:

~~~http
POST /v1/orders/bulk-import HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "orders": [
    {"customerId":"cus_104","items":[{"sku":"A","quantity":1}]}
  ]
}
~~~

Nếu endpoint mới gửi lượng ghi lớn vào cùng DB/queue với `GET /orders/{id}` và `POST /orders` cũ, những API cũ có thể gặp:

- Lock contention và transaction latency tăng.
- Connection pool exhausted.
- Retry storm khi import làm downstream chậm.
- Quota/rate limit chia sẻ không được phân bổ.
- Thay đổi thứ tự cập nhật hoặc tác động event subscriptions.
- Backpressure khiến endpoint cũ nhận `503` hoặc `504`.

Do đó, **không có xung đột đường dẫn chưa đủ để gọi việc thêm endpoint là “không ảnh hưởng client cũ”**. Cần đánh giá hiệu năng, năng lực và tính cô lập.

Các kiểm soát:

1. Rate/concurrency limit theo operation.
2. Bulkhead hoặc worker pool riêng cho batch.
3. Thử tải và kiểm tra p95/p99 latency của endpoint cũ.
4. Quota theo tenant để một đối tác không chiếm toàn bộ tài nguyên.
5. Hạn chế fan-out và retry có budget.
6. Rollout theo phần trăm, canary và rollback plan.

## 18. OpenAPI biểu diễn field optional và enum ra sao?

Ví dụ OpenAPI 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.2.0

components:
  schemas:
    Order:
      type: object
      required:
        - id
        - status
        - totalAmountMinor
      properties:
        id:
          type: string
        status:
          type: string
          enum: [pending, confirmed, cancelled]
        totalAmountMinor:
          type: integer
          format: int64
        fulfillmentChannel:
          type: string
          description: >
            Trường response mới, có thể vắng ở tài nguyên cũ
            hoặc khi rollout chưa hoàn tất.
      additionalProperties: true

    CreateOrder:
      type: object
      required: [customerId, items]
      properties:
        customerId:
          type: string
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
              quantity:
                type: integer
                minimum: 1
        deliveryPreference:
          type: string
          enum: [standard, evening]
          description: >
            Khi vắng mặt, hành vi giống với default
            standard đã công bố trước đó.
      additionalProperties: false

paths:
  /v1/orders:
    post:
      summary: Tạo đơn
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Đơn đã tạo

  /v1/orders/{orderId}:
    get:
      summary: Đọc đơn
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Đơn
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
~~~

Điểm cần hiểu:

- `required` nằm trên schema object, không phải ở từng property.
- `additionalProperties: true` là một chính sách mở rộng **được khai báo ở object cụ thể**; không nên chỉ thay thành true mà bỏ validation ở mọi nơi.
- `additionalProperties: false` cho request được dùng để từ chối field không hỗ trợ, tránh silent ignore.
- Các mô tả default/absence phải thống nhất với code và contract tests.
- Enum ở response nếu định mở rộng thường xuyên có thể cần chiến lược client unknown handling thay vì coi `enum` là danh sách đóng tuyệt đối.

Trích đoạn này chưa có full security schemes, error models, versioning policy, caching, idempotency và rate limits. OpenAPI diễn đạt **một phần hợp đồng**, không bảo đảm runtime/gateway tuân thủ.

## 19. Không nên tin một công cụ OpenAPI diff là đủ

Một lệnh so sánh OpenAPI cũ và mới có thể báo:

~~~text
+ property fulfillmentChannel (optional)
+ property deliveryPreference (optional)
+ POST /v1/orders/bulk-import
No schema breaking changes detected
~~~

Đây chỉ là **tín hiệu cấu trúc**. Nó không thể tự chứng minh:

- Client Java hoặc TypeScript có enum exhaustive switch phù hợp.
- Request cũ có cùng side effect khi field vắng mặt.
- Policy authz đã cấp đúng scope cho bulk import.
- Endpoint mới không va route/regex.
- Backend không tăng latency cũ do chia sẻ pool.
- Gateway/WAF đã cấu hình route mới.
- Webhook consumer không bị số lượng event tăng đột biến.
- Cache/telemetry đã phân loại field mới chứa PII.
- Client mới không cần field khi vẫn có server cũ đang chạy.

**Schema diff nên là bước đầu của review**, kết hợp contract tests, kiểm tra ngữ nghĩa, vận hành và security.

### Không loại bỏ review chỉ vì SemVer minor

Tăng version từ `1.2.0` lên `1.3.0` không làm thay đổi tự động an toàn. Semantic Versioning hữu ích nếu có **quy tắc công khai** về “compatible additions” và triển khai thực tuân thủ quy tắc. Client không đọc được version patch/minor chỉ vì URL chưa đổi.

## 20. SDK sinh mã có thể khiến đổi nhỏ thành lỗi lớn

Các client thường được tạo từ OpenAPI:

- Java/Kotlin classes hoặc sealed enum.
- TypeScript interfaces và runtime validators.
- C# DTO và JSON deserializers.
- Swift Codable types.
- Python Pydantic/models với strict config.
- Go structs và JSON decoding có thể cấu hình strict/lenient.

Khả năng chịu field lạ hoặc enum mới **phụ thuộc runtime, cấu hình và code generator**, không thể suy từ tên ngôn ngữ.

### Một số failure modes

| SDK/consumer assumption | Khi thêm field/enum |
| --- | --- |
| Strict unknown property | Parse response thất bại |
| Enum generated là tập đóng | Giá trị mới gây exception/unknown |
| Exhaustive switch | Thiếu nhánh hoặc fallback sai |
| Non-null generated accessor | Server trả null khiến crash |
| Golden JSON full equality | Unit test/snapshot gãy |
| Model serialize lại object | Unknown field có thể bị mất khi round-trip |
| Field name trùng keyword | Generator đổi tên hoặc build fail |
| Field mới trùng alias case-insensitive | Hai key map vào một property |
| Property mới có cùng tên trong base/derived schema | Code generation conflict |
| Runtime validation strict schema | Contract mới bị từ chối |
| SDK tự retry mã mới không nhận diện | Hành vi lỗi/retry không đúng |

### Một client bền hơn cần gì?

- Xác định phần nào của response có thể mở rộng.
- Dùng unknown enum handling an toàn hoặc version negotiation.
- Không tự cấp quyền hành động khi gặp state chưa biết.
- Parse required fields chặt chẽ về kiểu và ý nghĩa.
- Cho phép bổ sung field ở nơi contract hứa mở.
- Có test trực tiếp bằng **payload từ provider mới**, không chỉ mock dựa trên model cũ.
- Khi cần round-trip, quyết định chính sách preserve/drop unknown fields; không tự cho rằng mọi serializer đều bảo toàn.

**Tolerant parsing không có nghĩa tolerant business authorization**. Có thể chấp nhận field không biết trong response mà vẫn từ chối một operation không hiểu trạng thái của tài nguyên.
## 21. Các hệ thống trung gian có thể đánh rơi field mới

Một luồng B2B thực tế:

~~~mermaid
flowchart LR
    C["Mobile App"] --> G["Public Gateway"]
    G --> A["Orders API"]
    A --> B["Integration Adapter"]
    B --> P["Partner ERP"]
~~~

Giả sử Orders API gửi field `fulfillmentChannel`. Integration Adapter vẫn deserialize vào DTO cũ và serialize lại sang ERP:

~~~text
Orders API v2:
{ id, status, totalAmountMinor, fulfillmentChannel }

Adapter v1 nhận:
{ id, status, totalAmountMinor }

Adapter v1 gửi ERP:
{ id, status, totalAmountMinor }
~~~

**Field mới bị mất ở tầng chuyển tiếp**, dù adapter không crash. Đây là một dạng **semantic compatibility failure**: tất cả HTTP requests vẫn `200` nhưng hệ thống cuối không nhận giá trị mà client mới mong muốn.

### Hai kiểu adapter khác nhau

- **Projection adapter:** chỉ chuyển một tập field đã biết theo contract. Drop unknown fields có thể là chủ đích và đúng.
- **Transparent proxy/round-trip adapter:** hứa bảo toàn payload. Nếu drop unknown fields thì vi phạm hợp đồng.

Phải biết adapter thuộc loại nào. Không nên chỉ tăng cấu hình serializer để “preserve everything”, vì điều đó có thể làm rò field nội bộ ra đối tác hoặc vượt field-level authorization.

### Kiểm thử đường đi đầy đủ

Một test hợp đồng nên đưa field mới vào payload ở Orders API và kiểm tra **đầu ra thật** của adapter/consumer quan trọng, không chỉ assert backend trả field. Nếu có nhiều consumer với mapping khác nhau, mỗi consumer có một mức hỗ trợ riêng.

## 22. Webhook và event payload cũng chịu giới hạn additive changes

Webhook `order.updated` ban đầu:

~~~json
{
  "eventId": "evt_121",
  "eventType": "order.updated",
  "resourceId": "ord_517",
  "resourceVersion": 11
}
~~~

Provider thêm `changedFields`:

~~~json
{
  "eventId": "evt_121",
  "eventType": "order.updated",
  "resourceId": "ord_517",
  "resourceVersion": 11,
  "changedFields": ["shippingAddressId"]
}
~~~

Nếu receiver cho phép extension fields, việc thêm có thể an toàn. Nhưng:

- Receiver validate event bằng closed schema.
- Chữ ký webhook được xác minh sai vì một tầng serialize/normalize body.
- Consumer coi presence của `changedFields` là điều kiện để xử lý, còn replay event cũ không có.
- Thêm field PII khiến log hoặc DLQ lưu dữ liệu nhạy cảm.
- Thêm event type mới khiến receiver trả `400` rồi provider retry vô hạn.
- Thêm field làm payload lớn vượt giới hạn reverse proxy của đối tác.

### Event type mới là “additive” hay “breaking”?

Nếu provider đã cam kết gửi **một tập đóng** và consumer phải xử lý mọi event, thêm event type có thể phá receiver cũ. Nếu contract cho phép loại mới và receiver phải **ack event không quan tâm** sau xác thực/validation tối thiểu, có thể mở rộng an toàn hơn.

Tuy nhiên một sự kiện có ý nghĩa nghiệp vụ bắt buộc, như `payment.refunded`, không thể được consumer bỏ qua âm thầm mà vẫn bảo đảm nghiệp vụ đúng. Đôi khi cần **subscription opt-in**, capability/feature flag hoặc versioned event stream.

## 23. Tính tương thích với cache, ETag và response metadata

Thêm trường ở response có thể tác động cache:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_517-v9"
Cache-Control: private, max-age=30

{
  "id": "ord_517",
  "status": "confirmed",
  "fulfillmentChannel": "partner-warehouse"
}
~~~

Nếu body đã thay đổi nhưng ETag vẫn là token của representation cũ, client dùng `If-None-Match` có thể nhận `304 Not Modified` và tiếp tục giữ body không có field mới.

### Các điểm cần kiểm tra

1. ETag có phản ánh **representation** theo đúng phương pháp validator không?
2. Cache key có tách tenant/principal/locale/content negotiation khi cần không?
3. `Vary` đã bao quát header ảnh hưởng representation chưa?
4. Field mới có làm response riêng tư hơn trước không?
5. CDN có cache response mang `Authorization` trái policy không?
6. Thay đổi schema có đòi invalidation hoặc điều chỉnh TTL không?
7. Client có fallback nếu cache giữ body không có field mới không?

Không tự gán `ETag = resource DB version` là luôn đúng nếu representation thay đổi theo schema hoặc quyền mà resource version không đổi. Một validator phải có ngữ nghĩa thích hợp với representation thực.

### Thêm header cũng có thể đổi hành vi

Bổ sung `Cache-Control`, `Vary`, `Set-Cookie`, `Content-Encoding` hoặc `Location` có thể thay caching/credential/redirect. Đó không chỉ là thêm metadata vô hại. Phải xét HTTP semantics và các proxy.

## 24. Thêm trường có thể làm thay đổi kích thước và chi phí API

Một response danh sách 100 đơn, mỗi đơn bổ sung một object 2 KiB, có thể tăng khoảng 200 KiB trước nén. Điều này ảnh hưởng:

- Thời gian serialize/deserialze JSON.
- Băng thông mobile và chi phí egress.
- Latency p95/p99 của endpoint.
- Kích thước cache entry.
- Memory và CPU của client yếu.
- Payload limit ở gateway hoặc SDK.
- Logging/tracing nếu ghi body.
- Thời gian đọc response và deadline của client.

### Công thức ước lượng đơn giản

~~~text
Extra response bytes ≈ number_of_items × average_new_field_size

100 items × 2 KiB ≈ 200 KiB tăng trước nén/overhead
~~~

Không phải mọi response có đúng 100 item; dữ liệu nén có tỷ lệ khác nhau. Vì vậy nên đo **serialized bytes, transfer bytes, latency và memory** trên phân phối payload thực.

### Các chiến lược giảm chi phí

- Không tự thêm large nested object vào list projection khi ít consumer cần.
- Có endpoint detail riêng hoặc tham số `fields`/`include` được công bố khi hợp lý.
- Giới hạn page size; giữ sorting/pagination ổn định.
- Dùng cache/ETag phù hợp dữ liệu và quyền.
- Công bố metadata field availability thay vì gửi blob lớn không cần thiết.
- Kiểm thử client cũ trong môi trường mạng yếu.

Một field bổ sung có thể **tương thích về cấu trúc nhưng phá SLO**, từ đó tạo lỗi timeout/retry cho client cũ.

## 25. Thêm endpoint với scope và quota riêng

Ví dụ công bố:

~~~text
GET  /v1/orders/{id}           → orders:read
POST /v1/orders                 → orders:create
POST /v1/orders/{id}/refunds    → orders:refund   (mới)
~~~

Không thể giả định caller có `orders:create` tự có quyền `orders:refund`. Cần:

- Xác thực token theo issuer/audience.
- Coarse scope theo route.
- Object-level authorization theo order/tenant.
- Business rule: đơn đã thanh toán, số tiền còn hoàn, quyền phê duyệt.
- Idempotency cho yêu cầu hoàn tiền.
- Rate/quota để tránh bị lạm dụng.
- Error contract `401/403/404/409/422/429/503` theo ngữ nghĩa.
- Audit và đối soát tài chính.

Việc thêm endpoint `/refunds` có thể không ảnh hưởng API cũ ở mặt HTTP, nhưng **thay đổi bề mặt tấn công và chính sách bảo mật**. Không chỉ review route diff; review **dữ liệu, quyền và tác dụng phụ** của operation mới.

### New endpoint không nên thừa hưởng retry mặc định sai

Nếu gateway đã cấu hình tự retry POST đối với một số upstream errors, endpoint hoàn tiền mới có thể bị gửi lại sau timeout. Với thao tác ghi tài chính, phải có idempotency và mô hình unknown outcome. **Không lấy policy chung cho GET rồi áp lên POST mới** chỉ vì cùng một service.

## 26. Đổi mặc định lọc/sắp xếp cũng là thay đổi hợp đồng

Một API list cũ:

~~~http
GET /v1/orders?limit=50 HTTP/1.1
Accept: application/json
~~~

Server thêm optional query parameter `status` và `sort`:

~~~http
GET /v1/orders?limit=50&status=confirmed&sort=createdAt:desc HTTP/1.1
~~~

Thêm khả năng lọc thường có thể tương thích **nếu request cũ không đổi behavior**. Nhưng nếu server đổi default của `status` từ “tất cả” sang “active”, hoặc default sort từ ID sang ngày, client cũ có thể:

- Bỏ sót đơn bị hủy/chưa hoàn tất.
- Thấy duplicate/missing pages khi dùng cursor cũ.
- Đối soát sai vì `totalCount` thay đổi.
- Hiểu `hasMore=false` sai khi query filter bị đổi.
- Cache response cùng URI cũ nhưng ngữ nghĩa mới.

### Thiết kế evolution của query

1. Giữ hành vi request cũ khi param vắng mặt.
2. Khai báo filter/sort default rõ và không đổi tùy tiện.
3. Ràng buộc cursor với filter/sort/scope.
4. Nếu cần default mới, cân nhắc endpoint/version/capability opt-in.
5. Đo hiệu năng query mới, index và giới hạn `limit`.
6. Không để param mới vô tình bypass tenant filter.

**Một parameter mới chỉ an toàn khi phần request không dùng nó vẫn giữ đúng hợp đồng cũ.**

## 27. Response fields mới không nên trở thành required quá sớm

Quy trình phát hành có thể đi qua:

~~~text
T0: API v1 trả id/status
T1: Server v2 hỗ trợ fulfillmentChannel (optional)
T2: Client mới đọc khi field có, fallback khi thiếu
T3: Backfill dữ liệu của resource cũ
T4: Provider xác minh tất cả nguồn dữ liệu có field
T5: Cân nhắc bắt buộc field trong profile/version thích hợp
~~~

Nếu schema v2 lập tức đánh dấu `fulfillmentChannel` là required nhưng các record cũ chưa có, service có thể phát response không khớp schema hoặc tự tạo giá trị giả. Ngoài ra server instances chưa được cập nhật có thể tiếp tục trả body cũ trong rolling deployment.

### Quy tắc rollout thường an toàn

- **Server hỗ trợ** field mới trước.
- **Server chỉ gửi** field khi dữ liệu có nghĩa và có quyền.
- **Client dùng optional read** với fallback phù hợp.
- **Migration/backfill** trước khi nâng invariant.
- **Contract tests** với body có và không có field.
- Nếu có yêu cầu bắt buộc lâu dài, dùng capability/version được công bố hoặc quá trình deprecation rõ.

Đừng dùng `null` để che mọi khoảng trống nếu business consumer cần phân biệt “chưa biết”, “không áp dụng” và “chưa được cấp quyền”.

## 28. Expand–migrate–contract: lộ trình thay đổi có kiểm soát

Một bài toán: thay field `shippingAddressText` bằng object `shippingAddress`. Xóa field cũ ngay là breaking. Lộ trình:

~~~mermaid
flowchart LR
    A["Expand: hỗ trợ cả old/new"] --> B["Migrate: client opt-in, backfill"]
    B --> C["Measure: xác minh adoption"]
    C --> D["Contract: ngừng old theo chính sách"]
~~~

### Giai đoạn Expand

- Server trả cả field cũ và field mới hoặc hỗ trợ projection phù hợp.
- Server có thể chấp nhận cả input cũ và mới nếu không nhập nhằng.
- Field cũ không đổi ngữ nghĩa.
- Tài liệu nêu precedence khi cả hai xuất hiện.
- Monitor usage của field/SDK cũ trong giới hạn quyền riêng tư.

### Giai đoạn Migrate

- Client mới chuyển sang field mới.
- Consumer cũ vẫn chạy trong compatibility window.
- Dataset cũ được backfill hoặc ánh xạ có căn cứ.
- Cung cấp versioned SDK, test fixtures và migration guide.
- Thực hiện canary và consumer-driven contract tests.

### Giai đoạn Contract

- Thông báo deprecation và thời điểm end-of-support.
- Chỉ ngừng field cũ sau khi chính sách/điều kiện rõ và người dùng có lộ trình.
- Nếu cần thay đổi breaking, sử dụng phiên bản/hợp đồng mới.
- Kiểm tra gateway, webhooks, caches, jobs và event history.

**Không nên gọi việc “thêm field mới rồi xóa field cũ trong cùng ngày” là additive change.** Đó là migration có bước phá tương thích cần quản trị.

## 29. Versioning có thể nằm ở nhiều vị trí nhưng không tự bảo vệ client

Các cách versioning:

| Cơ chế | Ví dụ | Cần cân nhắc |
| --- | --- | --- |
| URI major version | `/v1/orders`, `/v2/orders` | Dễ phân biệt route, nhưng trùng logic/maintenance |
| Header/version negotiation | `API-Version: 2026-11-01` | Gateway/cache/Vary, khả năng phát hiện và test |
| Media type | `Accept: application/vnd.example.order-v2+json` | Content negotiation phức tạp hơn |
| Date-based API version | Một ngày version trong request | Quy tắc snapshot contract và thời hạn |
| Schema/event version | `schemaVersion: 2` trong webhook | Consumer cần dispatch theo version |
| Feature/capability opt-in | `include=fulfillmentChannel` | Hữu ích cho additive migration có kiểm soát |

Không có chiến lược nào tự động bảo đảm tương thích. Ví dụ cùng route `/v1/orders` nhưng server đổi nghĩa field cũ vẫn có thể phá client; ngược lại một field mới có thể được thêm an toàn trong v1 nếu hợp đồng cho phép.

### Khi nào cần version mới?

Cân nhắc version/capability mới khi:

- Client cũ không thể hiểu response mới mà không sửa code.
- Một field/operation cũ buộc thay ý nghĩa.
- Phải thêm required request data.
- Error/status behavior cũ cần đổi đột ngột.
- Enum/workflow mới không có fallback an toàn.
- Cần thay đổi representation lớn làm phá chi phí/performance contract.
- Có breaking changes rõ với nhóm consumer đang được hỗ trợ.

Không nên mặc định “mọi field thêm vào cần v2”, nhưng cũng không né v2 khi thay đổi không thể tương thích theo hợp đồng đã cam kết.

## 30. Có khi endpoint mới là lựa chọn an toàn hơn thêm field vào endpoint cũ

Giả sử `GET /v1/orders/{id}` trả object nhỏ, phổ biến trên mobile. Nhu cầu mới là hiển thị lịch sử chi tiết giao hàng, cần gọi nhiều nguồn.

Hai phương án:

**A. Thêm `trackingHistory` lớn vào response hiện có**

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "trackingHistory": [
    {"at":"2026-11-27T07:00:00Z","location":"Depot A"},
    {"at":"2026-11-27T11:00:00Z","location":"Depot B"}
  ]
}
~~~

**B. Thêm endpoint riêng**

~~~text
GET /v1/orders/{id}/tracking-events
~~~

B có thể bảo toàn kích thước và latency của endpoint cũ, cho phép pagination/quyền/retention riêng. Nhưng B cũng cần auth, quota, route, schema và lifecycle riêng.

### Chọn theo mục tiêu

| Tiêu chí | Thêm field vào response | Endpoint riêng |
| --- | --- | --- |
| Dữ liệu nhỏ, luôn cần | Thường thuận tiện | Có thể quá phân mảnh |
| Dữ liệu lớn hoặc hiếm dùng | Có thể tăng tải vô ích | Thường kiểm soát tải tốt hơn |
| Field có quyền truy cập khác | Dễ làm lộ nếu quên field authz | Dễ áp policy riêng hơn |
| Cần pagination riêng | Phức tạp khi nhúng | Tự nhiên hơn |
| Có lifecycle/TTL khác | Có thể nhập nhằng | Rõ hơn |
| Client cần cập nhật một lần | Ít round trips | Có thêm request |
| Cache policy khác | Khó tối ưu chung | Tách cache dễ hơn |

Cả hai cách đều có trade-off, không có đáp án cố định. **Thay đổi an toàn là thay đổi có độ ảnh hưởng được kiểm soát**, không phải thay đổi có ít endpoint nhất.
## 31. Consumer-driven contracts: kiểm tra nhu cầu của những client thực

Một OpenAPI spec nói được provider **công bố gì**, còn consumer-driven contract (CDC) giúp thấy một consumer cụ thể **đang trông đợi gì** trong tương tác.

Giả sử có ba consumer:

| Consumer | Phụ thuộc nổi bật | Rủi ro khi thêm field/endpoint |
| --- | --- | --- |
| Mobile v1 | Strict enum status, parse 3 field | Enum mới hoặc response field lạ |
| ERP Adapter v1 | Forward JSON qua DTO đã biết | Drop field mới, mất semantics |
| Analytics v1 | Ingest toàn bộ JSON | Field mới làm đổi schema hoặc lưu PII |
| Admin Web v2 | Sử dụng fulfillmentChannel mới | Server chưa triển khai hoặc field missing |
| Partner webhook receiver | Strict schema và HMAC verification | Extra field, event type mới, size/signature |

CDC tests có thể kiểm tra **consumer expectation** nhưng không thay thế security/performance tests. Nếu consumer vô tình phụ thuộc hành vi chưa từng được hợp đồng hứa, test CDC vẫn có thể phát hiện thực tế ấy; sau đó nhóm kỹ thuật phải **đàm phán chính sách hỗ trợ**, không tự xem một giả định bất kỳ là hợp đồng vĩnh viễn.

### Mẫu test tương thích tối thiểu

~~~python
def test_old_client_tolerates_new_response(old_client_parser):
    response_from_new_server = {
        "id": "ord_517",
        "status": "confirmed",
        "totalAmountMinor": 350000,
        "fulfillmentChannel": "partner-warehouse",
    }
    parsed = old_client_parser(response_from_new_server)
    assert parsed.id == "ord_517"
    assert parsed.status == "confirmed"


def test_old_request_keeps_semantics(new_server):
    old_request = {
        "customerId": "cus_104",
        "items": [{"sku": "A", "quantity": 1}],
    }
    result = new_server.create_order(old_request)
    assert result.delivery_preference == "standard"
    assert result.notification_sent is False


def test_new_client_handles_old_response(new_client_parser):
    old_response = {
        "id": "ord_517",
        "status": "confirmed",
        "totalAmountMinor": 350000,
    }
    parsed = new_client_parser(old_response)
    assert parsed.fulfillment_channel is None
~~~

Mã trên là **test minh họa** với fixtures/harness giả định, không chạy trực tiếp khi chưa định nghĩa `old_client_parser`, `new_server` hoặc `new_client_parser`. Giá trị default cũng phải khớp hợp đồng thật, không sao chép máy móc.

### Vì sao cần cả test server cũ?

Trong rolling deployment, client v2 có thể được phát hành khi một số region vẫn chạy server v1. Nếu client v2 **luôn gửi field mới** hoặc gọi endpoint chưa tồn tại, nó sẽ thất bại ở region cũ. Kiểm thử **client mới ↔ server cũ** nếu kiến trúc cho phép hai phiên bản tồn tại đồng thời.

## 32. Ma trận kiểm thử một additive change

Với mỗi thay đổi, nên kiểm tra ít nhất hai chiều:

~~~text
                 Server v1             Server v2
Client v1        Baseline              Backward compatibility
Client v2        Rolling-deploy case   New feature behavior
~~~

Trong một hệ thống lớn còn có gateway, SDK, webhook receiver, event schema và database version.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Client v1 gọi GET từ server v2 | Response mới parse được, hành vi cũ còn đúng |
| Client v1 POST vào server v2 | Optional field vắng mặt có default không đổi |
| Client v2 gọi server v1 | Fallback/feature detection hoặc từ chối có hướng dẫn |
| Server v2 gửi enum mới cho client v1 | Không crash, không thực hiện operation nguy hiểm |
| Client v1 dùng strict unknown JSON fields | Có thể cần compatibility profile/version mới |
| Server trả field vắng mặt với record cũ | Client v2 không giả định luôn có |
| Server trả field `null` | Client xử lý khác absent khi contract quy định |
| Field có `false`/`0`/`""` | Không bị coi nhầm là missing |
| Field mới chứa PII | Field-level auth, no-store/redaction phù hợp |
| Field mới rất lớn | Bytes, memory và latency trong SLO |
| Nested object có field mới | Validator/DTO từng cấp chịu được |
| Enum trong array có giá trị mới | Không có partial parse crash |
| Thêm static route cạnh `/{id}` | Không route collision |
| Trailing slash/percent encoding | Gateway và service hiểu giống nhau |
| Thêm POST side effect | Authorization/idempotency/timeout đầy đủ |
| Route mới cần CORS | Preflight và actual request hoạt động |
| Route mới có rate quota | Không làm nghẽn API cũ |
| Cache trả ETag sau schema change | Revalidation lấy đúng representation |
| Legacy SDK deserialize lại rồi forward | Field có được bảo toàn theo contract không |
| OpenAPI diff báo non-breaking | Security/semantic/perf review vẫn chạy |
| Webhook envelope thêm property | Receiver cũ xác minh và ack đúng |
| Event type mới | Client cũ xử lý unknown an toàn hoặc subscription opt-in |
| Field cũ chuyển deprecated | Client vẫn dùng được trong support window |
| Multiple backend instances | Không trả schema/hành vi bất nhất ngoài policy |
| Rollback server v2→v1 | Client mới có fallback hoặc feature bị khóa an toàn |

Ma trận này là **khung mẫu**. Có thể thêm các trục ngôn ngữ SDK, region, tenant feature flags, caching mode và những consumer chiến lược.

## 33. Negative tests: an toàn không chỉ là “vẫn trả 200”

Một thay đổi bổ sung có thể làm hệ thống trả `200` nhưng dữ liệu/hiệu ứng sai. Vì vậy cần kiểm tra **trường hợp không nên được phép**.

### Ví dụ không hợp lệ

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <ordinary-customer-token>
Content-Type: application/json

{
  "customerId": "cus_104",
  "items": [{"sku":"A","quantity":1}],
  "requestedDiscountPercent": 99
}
~~~

Nếu user không có quyền tự đặt giảm giá, server phải từ chối hoặc xử lý theo một chính sách rõ, không áp giảm giá 99% chỉ vì field mới đã được thêm schema.

### Các negative assertions quan trọng

- Token có scope route nhưng **không có quyền trên object/field**.
- Tenant khác có ID hợp lệ nhưng không được truy cập.
- Unknown request field báo lỗi rõ nếu contract là strict.
- Field cũ và mới cùng xuất hiện với giá trị **mâu thuẫn**.
- Enum giá trị lạ không tự map sang “approved”.
- Giá trị ngoài range/overflow không được ép kiểu im lặng.
- Client gửi body với `null` khi policy chỉ cho absent.
- Route mới không thể vượt WAF/gateway allowlist.
- Error body không lộ tài nguyên hoặc dữ liệu nhạy cảm.
- Gateway timeout không khiến POST mới tự động chạy lại side effect.
- Endpoint mới bị rate-limit/quota mà không làm lộ caller khác.
- Cache không trả response chứa field PII cho principal khác.

**Compatibility không được đạt bằng cách bỏ qua validation và authorization.** Bảo mật, tính đúng đắn và trải nghiệm là các mặt của cùng contract.

## 34. Rollout an toàn: triển khai khả năng trước khi sử dụng bắt buộc

Một kế hoạch theo giai đoạn:

~~~mermaid
flowchart TD
    A["Thiết kế contract + ADR"] --> B["Schema diff + security review"]
    B --> C["Server hỗ trợ field/endpoint mới"]
    C --> D["Canary + metrics ở gateway/backend"]
    D --> E["SDK/client mới có fallback"]
    E --> F["Opt-in / feature flag theo tenant"]
    F --> G["Tăng adoption và theo dõi"]
    G --> H["Bỏ phần cũ sau deprecation policy, nếu cần"]
~~~

### Giai đoạn 1 — chuẩn bị hợp đồng

- Nêu rõ field mới là response-only/request-only hay read-write.
- Định nghĩa absent, null, default, schema version và quyền truy cập.
- Đánh giá route precedence, HTTP method, status/errors.
- Kiểm tra API consumer hiện có và generated SDKs.
- Quyết định có cần capability opt-in/version hay không.

### Giai đoạn 2 — server có khả năng hiểu trước

- Backend v2 chấp nhận body cũ và body mới hợp lệ.
- Gateway đã có policy cho endpoint mới.
- Schema được công bố với metadata chính xác.
- Database migration có thể chạy với cả code cũ và code mới.
- API không bắt client cũ gửi field mới.

### Giai đoạn 3 — client bắt đầu sử dụng có kiểm soát

- Client v2 kiểm tra capability hoặc fallback nếu server cũ còn tồn tại.
- Feature flag cho phép giảm blast radius.
- Dữ liệu hiện hữu được backfill khi cần.
- Consumer webhook có chiến lược unknown event/field.
- SDK release notes nói rõ những ngữ nghĩa mới.

### Giai đoạn 4 — quan sát và mở rộng

- Canary theo region/tenant/partner.
- Theo dõi tỉ lệ parser errors và lỗi enum.
- Theo dõi `4xx/5xx` theo version, `p95/p99` latency và payload bytes.
- Kiểm tra authorization denials, cache behavior và log redaction.
- Có rollback có thể thực hiện mà **không xóa dữ liệu hoặc làm mất side effect**.

### Rollback cũng có giới hạn

Nếu server v2 đã lưu field mới vào database, việc quay lại server v1 có thể làm:

- Code cũ không đọc được enum/database value mới.
- Client mới không tìm thấy field hoặc endpoint.
- Webhook event mới đã được giao cho receiver.
- Migration một chiều không thể đảo lại tức thì.
- Một thao tác ghi mới đã có side effect không thể hủy bằng deploy rollback.

Vì thế cần **rollback plan cho code và migration plan cho data/semantics**, không chỉ một nút đổi image container.

## 35. Quan sát phá tương thích trước khi khách hàng báo lỗi

Một số tín hiệu:

| Metric/signal | Nguy cơ được phát hiện |
| --- | --- |
| Response deserialization errors trong SDK | Unknown field/enum/null |
| `400/422` sau triển khai | Request validation/default thay đổi |
| `404/405` ở route mới | Gateway/router policy chưa đúng |
| `401/403` bất thường | Scope/field/object authz lệch |
| `429` tăng | Rate limit hoặc quota mới quá chặt |
| `503/504` tăng ở endpoint cũ | Endpoint mới đang gây resource contention |
| Median/p99 response size | Field mới làm payload quá lớn |
| Client latency p95/p99 | Tăng thời gian truyền/serialize |
| Cache hit/304 anomalies | ETag/Cache-Control/Vary chưa khớp |
| Webhook delivery failures | Consumer cũ không hiểu event mới |
| Dead-letter queue growth | Event payload/schema không tương thích |
| Usage của field/endpoint cũ | Đánh giá deprecation readiness |
| Partner support tickets | Phản hồi tác động ngữ nghĩa chưa đo được |
| Data quality/reconciliation mismatches | 200 OK nhưng dữ liệu đi sai |

Đừng chỉ quan sát server `2xx` vì một client có thể nhận `200` rồi crash khi deserialize. **Tương thích được trải nghiệm tại client**, nên nếu có telemetry SDK/consumer được phép, nó rất hữu ích. Cần tôn trọng privacy và giới hạn nhãn metrics/cardinality.

### Alert theo release cohort

Nếu có 20% client dùng SDK v1, sau canary server v2 parser errors chỉ tăng ở nhóm đó, dấu hiệu cụ thể hơn tỷ lệ lỗi toàn hệ thống. Có thể phân tách theo **SDK major version, route, region hoặc capability**, nhưng không thu thập định danh người dùng không cần thiết.

## 36. Case study: bổ sung fulfillmentChannel cho Orders API

**Bối cảnh:**

- `GET /v1/orders/{id}` trả ID, status, total amount.
- `POST /v1/orders` tạo đơn với trường customer/items.
- ERP đối tác đọc order qua một adapter cũ.
- Một số mobile client có strict JSON deserializer.
- Business muốn thêm `fulfillmentChannel` trong response và `deliveryPreference` optional trong request.

### Đề xuất thay đổi ban đầu

~~~diff
 {
   "id": "ord_517",
   "status": "confirmed",
-  "totalAmountMinor": 350000
+  "totalAmountMinor": 350000,
+  "fulfillmentChannel": "partner-warehouse"
 }
~~~

Ở mức diff, đây là một response field mới. Nhưng preflight tìm được:

1. Mobile SDK cũ **từ chối unknown properties**.
2. ERP adapter **drop field** khi chuyển tiếp.
3. Gateway có một JSON response size threshold.
4. Một số order cũ **chưa có** fulfillmentChannel.
5. Endpoint tạo đơn có default delivery behavior đang được khách hàng sử dụng.

### Quyết định kiến trúc

- Không tự bật field mới cho toàn bộ client cũ ngay nếu contract/SDK hiện tại không chịu được.
- Có thể cung cấp **capability opt-in** hoặc representation/version mới cho nhóm cần field.
- Phát hành SDK sửa parser theo hợp đồng mở rộng rồi kiểm thử với payload có field mới.
- Server bổ sung `deliveryPreference` optional mà **giữ nguyên default khi vắng mặt**.
- Giữ field response optional cho đến khi backfill tài nguyên có căn cứ.
- Bổ sung field-level authorization và privacy review.
- Adapter v2 được triển khai nếu cần forward field tới ERP, nhưng không tự mở đường chuyển field ngoài scope.
- Có test route/gateway, payload size và cache validators.

### Một rollout mẫu

~~~mermaid
sequenceDiagram
    participant C as Client v1/v2
    participant G as Gateway
    participant S as Orders Service
    participant E as ERP Adapter
    C->>G: GET order (legacy profile)
    G->>S: Forward + trusted context
    S-->>G: Legacy-compatible representation
    G-->>C: Response tương thích
    Note over C,S: Client v2 opt-in thêm field
    C->>G: GET order + capability request
    G->>S: Forward negotiated representation
    S-->>G: Body có fulfillmentChannel khi có và được phép
    G-->>C: Response mở rộng
    S->>E: Dữ liệu theo contract riêng của adapter
~~~

**Đây là một lựa chọn minh họa**, không phải mọi API đều phải thêm header capability. Nếu ngay từ đầu hợp đồng cho phép unknown response fields và client đã được kiểm chứng, có thể chỉ phát hành field trực tiếp. Quan trọng là quyết định dựa trên **dữ kiện consumer thật**, không phải suy đoán.

### Bài học từ case study

Một field mới tưởng nhỏ đã kéo theo yêu cầu về SDK, data migration, privacy, cache, vận hành và partner adapter. Giải pháp tốt nhất không phải luôn tăng major version, mà là **chọn một đường thay đổi có hợp đồng kiểm chứng và mức ảnh hưởng được kiểm soát**.

## 37. Quy trình ra quyết định: additive trong cùng version hay cần hợp đồng mới?

Khi nhận một đề xuất “chỉ thêm field/endpoint”, có thể dùng chuỗi câu hỏi sau:

~~~mermaid
flowchart TD
    A["Đề xuất field/endpoint mới"] --> B{"Request cũ còn giữ ý nghĩa?"}
    B -->|"Không"| V["Thiết kế migration/version/capability"]
    B -->|"Có"| C{"Client cũ parse và xử lý được?"}
    C -->|"Không"| V
    C -->|"Có"| D{"Auth/privacy/cache/performance vẫn đúng?"}
    D -->|"Không"| F["Sửa policy/kiến trúc trước rollout"]
    D -->|"Có"| E{"Server cũ có thể cùng tồn tại?"}
    E -->|"Không, client mới cần feature ngay"| V
    E -->|"Có fallback hoặc deploy theo thứ tự"| T["Tests + canary + metrics"]
    F --> T
    T --> R["Rollout theo hợp đồng"]
~~~

### Câu hỏi tối thiểu phải được trả lời

**A. Cấu trúc:** Có thêm vào object được phép mở rộng không? Nullable/required/enum behavior có rõ không?

**B. Ngữ nghĩa:** Cùng request trước và sau có cùng default, side effect và business rules không?

**C. Người tiêu dùng:** SDK, adapter, webhook receiver và client cũ có hiểu hoặc bỏ qua phần mới đúng cách không?

**D. Vận hành:** Route precedence, cache, timeout, rate limit, body size và pool có giữ SLO không?

**E. Bảo mật:** Trường/endpoint mới có làm lộ dữ liệu, vượt scope hoặc tăng bề mặt tấn công không?

**F. Migration:** Nếu rolling deployment hoặc rollback, những tổ hợp server–client nào còn tồn tại và có đường fallback không?

Nếu bất kỳ câu trả lời nào không rõ, **đánh dấu rủi ro cần điều tra**, không vội gán nhãn “compatible”.

## 38. Những ngộ nhận và lỗi thiết kế thường gặp

| Ngộ nhận | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| “Thêm response field luôn tương thích” | Client có strict parser/closed schema | Test với SDK/consumer cũ |
| “JSON buộc client phải bỏ qua field lạ” | JSON không định nghĩa policy validator | Ghi rõ contract theo object/direction |
| “Thêm optional request field luôn an toàn” | Default hoặc side effect request cũ đổi | Test absence/default |
| “Absent và null giống nhau” | PATCH/validation có semantics khác | Định nghĩa tri-state rõ |
| “Nullable nghĩa optional” | Có thể required nhưng null hợp lệ | Tách required/presence khỏi nullability |
| “Thêm enum value không bao giờ breaking” | Exhaustive switch/decoder có thể crash | Unknown handling hoặc version |
| “Field mới không dùng tới nên không sao” | Cache/log/mapper vẫn có thể xử lý | Privacy/perf review |
| “Thêm endpoint không động vào endpoint cũ” | Route collision, pool/DB contention | Test router + shared resources |
| “GET /users/me luôn mới và độc lập” | Có thể xung đột `/{userId}` | Check namespace/precedence |
| “Cứ thêm endpoint ở backend là đủ” | Gateway scope, WAF, quota, CORS thiếu | Full edge-to-service policy |
| “Client mới không cần hỗ trợ server cũ” | Rolling rollout và region lệch phiên bản | Compatibility matrix hai chiều |
| “OpenAPI diff xanh là rollout an toàn” | Không phát hiện business/perf/security semantics | Review đa chiều |
| “SemVer minor không thể phá client” | Version label không làm parser tự tương thích | Contract tests |
| “Tolerant parser nên chấp nhận mọi input” | Field lạ ở request có thể bị ignore nguy hiểm | Strict input khi cần |
| “Field optional có thể luôn trả null” | Client có thể coi null khác missing | Define field availability |
| “Mọi generated SDK giống nhau” | Config deserializer/enum khác | Test ngôn ngữ/version thực |
| “Thêm field không tăng latency đáng kể” | N×payload trong list có thể lớn | Đo bytes và tail latency |
| “Đổi default filter là thêm khả năng” | Client cũ có thể mất record | Giữ request cũ semantics |
| “Cache chỉ dựa trên resource version” | Representation quyền/schema khác nhau | ETag/cache key theo representation |
| “Có route read quyền rồi mọi field đều đọc được” | Field-level privacy khác route | Authorization tại field/response |
| “Bỏ field deprecated ngay sau khi thêm field mới” | Consumer chưa migrate | Expand–migrate–contract |
| “Rollback chỉ việc deploy image cũ” | Data/event mới có thể không đọc được | Data/schema compatibility plan |
| “200 OK chứng minh không breaking” | Dữ liệu hoặc side effect có thể sai | Assert business outcomes |
| “Webhook thêm field/loại mới luôn an toàn” | Receiver có strict schema/unknown event | Consumer contract + opt-in |
| “Unknown status nên coi là approved” | Có thể tạo hành động nguy hiểm | Fail safe và xử lý unknown rõ |
| “Version lớn là giải pháp cho mọi thứ” | Trùng vận hành và tăng chi phí | Chỉ dùng khi contract đòi hỏi |
| “Không thấy lỗi ở staging nghĩa không có consumer bị ảnh hưởng” | Staging thiếu SDK cũ/partner thật | Có inventory consumer và canary |

## 39. Checklist review trước khi hợp nhất một additive change

- [ ] Mô tả rõ field/endpoint mới và **ý nghĩa nghiệp vụ**.
- [ ] Xác định direction: request, response, event, webhook hay cả hai.
- [ ] Có ma trận client cũ/mới và server cũ/mới theo rollout thực tế.
- [ ] Xác định version/SDK/partner consumers đang được hỗ trợ.
- [ ] Field mới có type, presence, nullability và default rõ.
- [ ] Không đổi ý nghĩa của field/enum/status cũ.
- [ ] Response object được kiểm tra với parser strict/lenient thực tế.
- [ ] Request không bỏ qua trường client kỳ vọng có hiệu lực một cách nguy hiểm.
- [ ] Field `false`, `0`, `""`, `null` và absent được kiểm thử riêng.
- [ ] Nested object, arrays, `oneOf`/discriminator và enum mở rộng được kiểm thử.
- [ ] Event/webhook consumers chịu được payload/event type theo hợp đồng.
- [ ] Không thêm required request field vào cùng contract cũ nếu chưa có migration.
- [ ] Data cũ/backfill không khiến field mới vi phạm required invariant.
- [ ] Route tĩnh và động không xung đột; method/trailing slash/encoding được test.
- [ ] Gateway/WAF/ingress có policy đúng cho endpoint mới.
- [ ] Scope, object/field authorization và tenant isolation đầy đủ.
- [ ] Có review privacy khi bổ sung PII/sensitive fields.
- [ ] Cache-Control, Vary, ETag và response logging vẫn đúng.
- [ ] Payload bytes, response time và memory client được đo.
- [ ] Rate limit, quota, timeout, retry và idempotency cho operation mới phù hợp.
- [ ] Field mới không thay đổi default filter/sort/pagination của request cũ.
- [ ] Adapter/proxy có chủ đích preserve hoặc project field mới.
- [ ] OpenAPI diff và review ngữ nghĩa đã hoàn tất, không chỉ một trong hai.
- [ ] Có consumer-driven tests và negative tests cho quyền/default/unknown enum.
- [ ] Có test rolling deployment với server cũ và client mới khi cần.
- [ ] SDK release và migration guide có ví dụ request/response thật.
- [ ] Rollout theo feature flag/capability/canary phù hợp rủi ro.
- [ ] Có metrics ở cả client và server để phát hiện phá tương thích.
- [ ] Có rollback plan cho code, schema, data và side effects.
- [ ] Nếu là breaking change, đã chọn version/migration/deprecation policy rõ.
- [ ] Tài liệu nêu điều gì được phép thay đổi trong tương lai, không chỉ API hiện tại.

## 40. Tự luyện: đánh giá an toàn hay không và nêu bằng chứng

**Tình huống A — Thêm field trong response.** API thêm `fulfillmentChannel` vào JSON. Một SDK Java cũ bật chế độ reject unknown properties. Có coi là non-breaking với SDK này được không?

**Gợi ý:** Không. Cần sửa/kiểm thử SDK, negotiation hoặc version/capability cho nhóm dùng nó.

**Tình huống B — Optional default đổi.** Thêm `notifyCustomer` optional, default là true; trước đó request cũ không gửi thông báo. Thay đổi có an toàn không?

**Gợi ý:** Không về behavior. Cùng request cũ đã tạo side effect mới; giữ default cũ hoặc migration được chấp nhận.

**Tình huống C — Enum mới.** Order status có thêm `on_hold`. SDK cũ dùng exhaustive switch và mặc định trạng thái lạ là `confirmed`. Rủi ro?

**Gợi ý:** Sai quyết định nghiệp vụ; cần unknown handling an toàn và đánh giá khả năng gửi giá trị mới cho client cũ.

**Tình huống D — Route conflict.** Đã có `GET /users/{userId}` và user ID `me` hợp lệ. Giờ thêm `GET /users/me`. Có rủi ro không?

**Gợi ý:** Có. URI cũ có thể đổi nghĩa; cần thiết kế đường dẫn không nhập nhằng hoặc chiến lược tương thích.

**Tình huống E — Client mới và server cũ.** Web v2 bắt đầu gửi `deliveryPreference=evening`; region B vẫn chạy server v1 strict schema. Điều gì xảy ra?

**Gợi ý:** Server cũ reject request; rollout server trước, hoặc capability detection/fallback có kiểm soát.

**Tình huống F — Trường mới chứa PII.** Thêm `personalEmail` vào API response mà route đọc vẫn giữ nguyên. Có đủ để đánh dấu compatible không?

**Gợi ý:** Không. Cần field authz, cache policy, log masking, retention/privacy review.

**Tình huống G — Cùng 200 nhưng mất dữ liệu.** Orders API trả thêm field; adapter v1 deserialize và gửi đi chỉ các field cũ. Có lỗi không?

**Gợi ý:** Phụ thuộc adapter contract. Nếu hứa round-trip full fidelity thì có; nếu là projection có chủ đích thì cần update mapping khi consumer yêu cầu field mới.

**Tình huống H — Null khác absent.** `PATCH` dạng JSON Merge Patch nhận `{"deliveryNote":null}`. Có thể coi giống body không có `deliveryNote`?

**Gợi ý:** Không. Merge Patch có ngữ nghĩa null xóa member; phải xét media type và contract.

**Tình huống I — New endpoint nặng.** Thêm `POST /orders/bulk-import`, client cũ bắt đầu bị `504` vì connection pool cạn. Có vi phạm backward compatibility không?

**Gợi ý:** Có thể vi phạm operational/SLO compatibility dù API schema cũ không đổi; cần capacity isolation/backpressure.

**Tình huống J — Field list lớn.** Mỗi order thêm lịch sử giao hàng 2 KiB; response có 100 đơn. Cần đo gì?

**Gợi ý:** Payload bytes, serialize/download time, cache size, mobile memory và latency p95/p99.

**Tình huống K — ETag stale.** Server đổi body JSON nhưng trả cùng ETag cũ và `304` cho client. Có phù hợp không?

**Gợi ý:** Không nếu validator không còn tương ứng representation; thiết kế ETag/cache key lại.

**Tình huống L — Client chịu unknown field.** SDK bỏ qua field lạ nhưng một webhook event type mới mang yêu cầu hoàn tiền bắt buộc. Có thể bỏ qua event này vĩnh viễn không?

**Gợi ý:** Không nếu phá business obligations. Cần capability/opt-in, versioning hoặc migration có bảo đảm.

**Tình huống M — Trường mới được đánh required ngay.** Data cũ chưa có giá trị. Rủi ro?

**Gợi ý:** Response không khớp schema, client mới crash hoặc server tạo default giả; cần optional first/backfill/migration.

**Tình huống N — Default query đổi.** Thêm filter `status`, đồng thời request không truyền filter chỉ còn trả active orders. Client cũ dùng danh sách này để đối soát. Có an toàn không?

**Gợi ý:** Không. Request cũ đổi ý nghĩa; nên giữ default hoặc tạo contract mới.

**Tình huống O — API diff báo không breaking.** Công cụ thấy thêm một POST mới. Có được triển khai production không cần review khác?

**Gợi ý:** Chưa. Cần authn/authz, quota, route, error, idempotency, performance/capacity và consumer tests.

**Tình huống P — Rollback.** Server v2 đã lưu enum mới vào DB, nhưng server v1 parser không hiểu enum này. Có thể rollback image v1 an toàn không?

**Gợi ý:** Không chắc. Cần data compatibility/dual-read/fallback/migration plan và kiểm thử.

**Tình huống Q — Thêm endpoint hay field?** Dữ liệu lịch sử giao hàng lớn, hiếm dùng và cần quyền đọc riêng. Nên đặt trong `GET /orders/{id}` hay endpoint riêng?

**Gợi ý:** Endpoint riêng thường giảm tải và tách policy tốt hơn, nhưng cần cân nhắc round-trip và UX; quyết định dựa trên các ràng buộc đã đo.

**Tình huống R — Consumer không biết enum mới.** Client được thiết kế để nhận giá trị lạ mà không crash. Có được tự cho phép hành động “confirm” khi trạng thái lạ không?

**Gợi ý:** Không. Parser có thể khoan dung nhưng business action phải fail-safe khi không biết trạng thái.

**Tình huống S — Deprecation.** Thêm field mới hôm nay và xóa field cũ tuần tới, trong khi đối tác chỉ cập nhật mỗi quý. Có hợp lý không?

**Gợi ý:** Chỉ nếu hợp đồng hỗ trợ điều đó, nếu không cần migration window, adoption evidence và version/deprecation policy.

**Tình huống T — Xác định compatible.** Provider thử server v2 với client v2 thành công 100%. Đã đủ chứng minh không breaking với client v1 chưa?

**Gợi ý:** Chưa. Cần test **old client ↔ new server**, còn có adapter/webhook consumer và yếu tố vận hành.

## Ghi nhớ

**Additive là mô tả hình thức thay đổi; compatible là kết luận về hành vi thực tế giữa các hệ thống.** Thêm response field thường an toàn **khi** contract cho phép mở rộng, consumer chịu unknown fields và ý nghĩa dữ liệu cũ không đổi. Thêm optional request field thường an toàn **khi** request cũ giữ nguyên default/side effect, đồng thời client mới không gửi field chưa được server cũ hỗ trợ một cách mù quáng.

Thêm endpoint mới cũng cần xem **route collision, gateway auth, tenant/field authorization, quota, timeout, cache, idempotency và tài nguyên chung**. Enum mới, nullability, nested objects, SDK sinh mã, webhook events và field chứa PII đều có thể biến một diff “chỉ thêm” thành breaking change.

Hãy đánh giá theo **client cũ ↔ server mới**, **client mới ↔ server cũ**, consumer/adapter, và các điều kiện rollout thực tế. Dùng **schema diff + consumer-driven tests + kiểm thử ngữ nghĩa/bảo mật/hiệu năng**, sau đó triển khai theo **expand–migrate–contract** hoặc một version/capability rõ ràng nếu cần. Một API có khả năng tiến hóa tốt là API **thay đổi được mà bên tích hợp vẫn hiểu đúng, xử lý đúng và vận hành an toàn**.
