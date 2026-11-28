# Thiết kế enum, giá trị chưa biết và khả năng mở rộng tập giá trị

## 1. Vì sao enum là một phần quan trọng của hợp đồng API?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**: bên cung cấp và bên sử dụng cần hiểu nhất quán cấu trúc request–response, dữ liệu trao đổi, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Trong hợp đồng ấy, các trường biểu thị **trạng thái**, **loại nghiệp vụ**, **lý do** hoặc **cấp độ** thường được mô hình hóa bằng *enum* — tập giá trị có tên và ý nghĩa được xác định.

Ví dụ đơn hàng:

~~~json
{
  "id": "ORD-42",
  "status": "confirmed",
  "paymentStatus": "pending",
  "fulfillmentMethod": "delivery"
}
~~~

Các chuỗi `confirmed`, `pending`, `delivery` không phải văn bản tùy ý. Chúng đại diện cho những **mã nghiệp vụ** mà client dựa vào để hiển thị giao diện, kích hoạt bước xử lý hoặc đánh giá điều kiện.

Điều gì xảy ra nếu một ngày server trả:

~~~json
{
  "id": "ORD-42",
  "status": "awaiting_manual_review"
}
~~~

trong khi client cũ chỉ biết `draft`, `confirmed`, `shipped`, `cancelled`?

- Client có thể **crash khi parse** vì enum code không được nhận diện.
- Client có thể gán mặc định `confirmed` và **cho phép giao hàng nhầm**.
- Client có thể hiển thị “Không xác định”, nhưng vẫn cho người dùng **thực hiện thao tác bị cấm**.
- Một số client có thể bỏ qua sự kiện hoặc ghi đè giá trị chưa biết khi gửi lại bản cập nhật.

**Thiết kế enum vì vậy không dừng ở liệt kê giá trị.** Hợp đồng cần quyết định:

1. Tập giá trị **đóng** hay **có thể mở rộng**?
2. Mỗi mã có **ý nghĩa ổn định** nào và có được đổi tên không?
3. Khi nhận **mã chưa biết**, consumer phải làm gì?
4. Phân biệt thế nào giữa **chưa biết**, **khác**, **không có**, **không áp dụng** và **lỗi dữ liệu**?
5. Quy trình nào bảo đảm client cũ vẫn an toàn khi server có thêm mã mới?

## 2. Enum là mã có ngữ nghĩa, không chỉ một chuỗi hợp lệ

Một trường enum gồm ít nhất bốn yếu tố:

| Thành phần | Ví dụ | Nội dung cần công bố |
| --- | --- | --- |
| **Tên trường** | `status` | Trường mô tả trạng thái nào? |
| **Mã trên wire** | `"confirmed"` | Giá trị chính xác khi truyền qua JSON/gRPC |
| **Ý nghĩa nghiệp vụ** | Đơn đã được xác nhận theo quy tắc hệ thống | Hệ quả gì đã được bảo đảm? |
| **Hành vi consumer** | Hiển thị xác nhận; chỉ cho thao tác hợp lệ | Xử lý, hiển thị, retry, điều kiện chuyển trạng thái |

Ví dụ một tập trạng thái:

| Mã | Ý nghĩa gợi ý | Có cho phép giao hàng? |
| --- | --- | --- |
| `draft` | Đơn đang được soạn, chưa chốt | Không |
| `confirmed` | Đơn đã được xác nhận, chờ xử lý tiếp | Chỉ khi các điều kiện khác thỏa |
| `fulfilling` | Đang chuẩn bị hàng | Phụ thuộc chính sách |
| `shipped` | Hàng đã bàn giao cho đơn vị vận chuyển | Không tạo thêm lần giao trùng |
| `cancelled` | Đơn bị hủy | Không |

Đây chỉ là **mô hình minh họa**, không phải danh sách trạng thái bắt buộc của mọi hệ thống.

Một mã enum **không nên thay đổi ý nghĩa âm thầm**. Nếu `confirmed` trước đây nghĩa là “đã xác nhận tồn kho” nhưng sau này lại nghĩa “đã thanh toán”, client cũ có thể xử lý sai dù schema JSON và tên mã không đổi. Thay đổi ngữ nghĩa có thể là **breaking change** nghiêm trọng hơn một thay đổi cú pháp.

### 2.1. Enum khác văn bản hiển thị

Không nên dùng bản dịch giao diện làm mã hợp đồng:

~~~json
{"status":"Đã xác nhận"}
~~~

rồi đổi thành:

~~~json
{"status":"Confirmed"}
~~~

chỉ vì người dùng chuyển ngôn ngữ. Thay vào đó, giữ mã ổn định:

~~~json
{
  "status": "confirmed",
  "statusLabel": "Đã xác nhận"
}
~~~

`status` là **mã ổn định cho máy**, còn `statusLabel` là **văn bản hiển thị** có thể thay đổi theo ngôn ngữ, kênh hoặc branding. Client không nên đưa `statusLabel` vào logic nghiệp vụ hay lưu làm mã định danh.

## 3. Enum đóng và enum có thể mở rộng

### 3.1. Enum đóng (closed enum)

**Closed enum** có tập giá trị được hợp đồng giới hạn. Giá trị ngoài tập đó là **không hợp lệ** trong phạm vi hợp đồng đã công bố.

Ví dụ một loại lựa chọn chính xác, ổn định theo nghiệp vụ:

~~~json
{
  "sortDirection": "asc"
}
~~~

Hợp đồng quy định `sortDirection` chỉ nhận `asc` hoặc `desc`. Request gửi `sideways` nên bị từ chối, không được âm thầm đổi thành một hướng sắp xếp khác.

Đặc điểm:

- Validator có thể áp dụng `enum` để kiểm tra nghiêm ngặt.
- Client có thể có tập nhánh xử lý đầy đủ, với giả định **chỉ những giá trị đã công bố mới hợp lệ**.
- Thêm mã mới có thể phá vỡ client/validator cũ và cần một kế hoạch phiên bản rõ ràng.
- Phù hợp khi tập giá trị mang tính ràng buộc của một operation và không được thay đổi bất ngờ.

### 3.2. Enum mở rộng (open/extensible enum)

**Open enum** có các giá trị đã biết tại thời điểm công bố, nhưng **server có thể bổ sung mã mới** theo chính sách đã thỏa thuận mà không nhất thiết thay đổi endpoint/schema lớn.

Ví dụ trường `shipmentStatus` trong response:

~~~json
{
  "shipmentId": "SHP-81",
  "shipmentStatus": "customs_inspection"
}
~~~

Một client cũ chưa biết `customs_inspection` vẫn cần:

- Đọc được response mà **không crash**.
- Bảo toàn giá trị thô để hỗ trợ log, hiển thị hoặc chuyển tiếp nếu phù hợp.
- **Không** suy rằng trạng thái chưa biết tương đương `delivered`.
- Không tự bật thao tác giao hàng, hoàn tiền hay xác nhận hoàn tất dựa trên giả định.
- Có khả năng cập nhật sau này để hiểu mã mới.

Đặc điểm:

- **Trên response**, client phải chịu được mã mới theo chính sách hợp đồng.
- Bên cung cấp cần mô tả các **giá trị đã biết**, quy tắc mở rộng và hành vi khi client không nhận diện được.
- **Trên request**, server vẫn phải validation và chỉ chấp nhận giá trị có ngữ nghĩa mà nó xử lý được; open response không có nghĩa request được tự ý gửi chuỗi bất kỳ.

### 3.3. Bảng quyết định

| Tiêu chí | Closed enum | Open enum |
| --- | --- | --- |
| Tập mã | Xác định đầy đủ cho phiên bản hợp đồng | Các mã được tài liệu hóa nhưng có thể bổ sung |
| Mã mới trong response | Có thể coi là vi phạm hợp đồng hiện tại | Client cần có **nhánh xử lý unknown** |
| Request gửi mã bất kỳ | Thường bị từ chối | Vẫn phải kiểm tra; “mở” không có nghĩa không giới hạn đầu vào |
| Schema JSON | Có thể dùng `enum` nghiêm ngặt | Có thể dùng `type: string` và mô tả danh sách mã đã biết |
| Nguy cơ | Thêm mã gây breaking change | Client xử lý fallback thiếu an toàn |
| Trường hợp hay gặp | Cấu hình operation giới hạn rõ | Trạng thái đối tác, event type, phương thức fulfillment phát triển theo thời gian |

**Không có lựa chọn luôn đúng.** Một trường có thể cần closed enum cho **request command**, trong khi một trường khác cần open enum cho **response mô tả thực tế đang thay đổi**.

## 4. Phân biệt unknown, OTHER, null, missing và invalid

Từ “không biết” thường che giấu nhiều tình huống khác nhau. Gộp tất cả vào một mã khiến hợp đồng khó hiểu và làm mất thông tin.

| Dạng dữ liệu | Ý nghĩa có thể dùng | Ví dụ |
| --- | --- | --- |
| **Unrecognized value** | Có một mã cụ thể, nhưng **phiên bản consumer hiện tại chưa biết** | Server gửi `customs_inspection`, client cũ chưa nhận diện |
| **UNKNOWN/UNSPECIFIED** | Bên cung cấp công bố một trạng thái “chưa xác định/chưa được chỉ định” trong chính miền nghiệp vụ | `"status":"unknown"` theo quy ước |
| **OTHER** | Giá trị thuộc một nhóm khác ngoài các lựa chọn cụ thể đã phân loại | `"reason":"other"` kèm mô tả khi cần |
| **null** | Có trường nhưng giá trị null theo schema | `"assignedCarrier":null` |
| **Missing** | Trường không xuất hiện trong object | Không có khóa `assignedCarrier` |
| **Invalid/unsupported** | Mã hoặc cấu trúc không hợp lệ theo hợp đồng xử lý hiện tại | Request `"sortDirection":"sideways"` |

### 4.1. Unrecognized value là góc nhìn của client

Giá trị `customs_inspection` có thể **hoàn toàn hợp lệ với server mới**. Nó chỉ là **chưa được client cũ biết đến**. Không nên thay thế giá trị này bằng `unknown` rồi quên đi chuỗi gốc nếu còn cần chẩn đoán hoặc chuyển tiếp.

Một cách lưu trong client:

~~~text
rawStatus = "customs_inspection"
parsedStatus = UNRECOGNIZED
displayLabel = "Trạng thái mới/chưa được hỗ trợ"
allowSensitiveActions = false
~~~

`UNRECOGNIZED` ở đây là **trạng thái nội bộ của parser/client**, không phải mã do server đã gửi.

### 4.2. UNKNOWN là một giá trị nghiệp vụ nếu hợp đồng định nghĩa

Ví dụ hệ thống thực sự chưa nhận được trạng thái từ đối tác:

~~~json
{
  "shipmentId": "SHP-81",
  "shipmentStatus": "unknown",
  "lastSyncedAt": "2026-11-27T08:00:00Z"
}
~~~

Nếu `unknown` là một mã đã được công bố, nó có nghĩa **bên cung cấp đang không biết trạng thái**; khác với việc server trả một mã mới mà client chưa hỗ trợ.

Không nên tự coi mọi mã lạ thành `unknown`, vì làm vậy che giấu thay đổi hợp đồng và mất thông tin để phân tích.

### 4.3. OTHER là một nhánh phân loại có chủ đích

Ví dụ lý do từ chối:

~~~json
{
  "rejectionReason": "other",
  "rejectionDescription": "Tài liệu nguồn không thể kiểm chứng"
}
~~~

`other` hợp lý khi người dùng hoặc nghiệp vụ **cố ý chọn “lý do khác”**. Nó không phải nhãn chung để che mọi giá trị chưa biết hoặc sai chính tả. Nếu sử dụng OTHER, cần nói rõ **khi nào phải gửi trường mô tả bổ sung**.

### 4.4. Null và missing có ý nghĩa riêng

Hai payload:

~~~json
{"assignedCarrier":null}
~~~

~~~json
{}
~~~

có thể mang nghĩa khác nhau:

- `null`: trường được cung cấp nhưng chưa có hãng vận chuyển được gán.
- Vắng mặt: API không đưa thông tin hãng vận chuyển vào representation hiện tại, ví dụ do quyền, chế độ projection hoặc phiên bản.

Đây là **quy ước nghiệp vụ cần công bố**, không phải điều JSON tự suy diễn. **Required** và **nullable** cũng khác nhau: một field nằm trong `required` vẫn có thể mang `null` nếu schema cho phép.

## 5. Đặt tên và mã hóa enum sao cho ổn định

### 5.1. Chọn wire value có thể sử dụng lâu dài

Với JSON API, nhiều đội chọn **string code**:

~~~json
{"status":"awaiting_payment"}
~~~

Ưu điểm: con người dễ đọc, log dễ tìm, không cần ghi nhớ bảng mã số. Nhưng cần quy định:

- Kiểu chữ và cách phân tách: `snake_case`, `kebab-case` hoặc `UPPER_SNAKE_CASE`.
- Phân biệt chữ hoa–chữ thường: `confirmed` và `CONFIRMED` có phải cùng mã không?
- Có được đổi tên hoặc dùng alias không?
- Code mang ý nghĩa nghiệp vụ ổn định, tránh chứa thuật ngữ tạm thời của UI.
- Khi ngừng dùng một mã, server còn đọc được dữ liệu lịch sử hay không?

**Không dùng display label làm mã wire**. Dịch ngôn ngữ hoặc đổi lời văn marketing không được thay đổi ý nghĩa giao tiếp với client.

### 5.2. Có nên dùng số nguyên?

Ví dụ:

~~~json
{"status":3}
~~~

Số nguyên có thể phù hợp với một số giao thức nhị phân hoặc hệ thống legacy, nhưng ở JSON API nó làm người đọc khó hiểu nếu không có bảng tra, và dễ lỗi khi người phát triển **chèn thêm mã làm dịch chuyển thứ tự**.

Nếu dùng số nguyên, **mỗi số là một mã được gán ổn định**, không phải index trong mảng enum có thể đổi thứ tự. Không được tự đổi ý nghĩa số `3` từ “confirmed” sang “cancelled”.

### 5.3. Tránh mã pha trộn nhiều chiều

Ví dụ không nên gộp:

~~~json
{
  "status": "paid_shipped_customer_notified"
}
~~~

Nếu trạng thái thanh toán, vận chuyển và thông báo tiến hóa độc lập, nên có các trường riêng:

~~~json
{
  "paymentStatus": "captured",
  "shipmentStatus": "in_transit",
  "notificationStatus": "sent"
}
~~~

Không nên tạo một tập enum là **tích Descartes** của nhiều chiều độc lập, vì số mã có thể tăng rất nhanh và có nhiều tổ hợp vô nghĩa.

## 6. Thiết kế closed enum trong JSON Schema

Với trường chỉ nhận một tập cố định, có thể dùng `enum` của JSON Schema:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sortDirection"],
  "properties": {
    "sortDirection": {
      "type": "string",
      "enum": ["asc", "desc"]
    }
  },
  "additionalProperties": false
}
~~~

Các request:

~~~json
{"sortDirection":"asc"}
~~~

~~~json
{"sortDirection":"sideways"}
~~~

Lần lượt là **hợp lệ** và **không hợp lệ** với schema này.

Một server nhận mã không hỗ trợ trong request có thể trả lỗi validation có cấu trúc:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-enum",
  "title": "Invalid enum value",
  "status": 422,
  "errors": [
    {
      "path": "/sortDirection",
      "code": "UNSUPPORTED_VALUE",
      "allowedValues": ["asc", "desc"]
    }
  ]
}
~~~

`errors` và `allowedValues` trong ví dụ là **trường mở rộng của API**, không phải field bắt buộc của chuẩn Problem Details. Khi nghiệp vụ có dữ liệu nhạy cảm, không nên công bố mã hoặc nội dung nội bộ không cần thiết trong lỗi.

**Không tự động đưa một request value lạ về `asc` hoặc `desc`**, vì client có thể nhận kết quả không đúng ý định mà không biết mình đã gửi sai.

## 7. Diễn tả enum mở rộng trong JSON Schema/OpenAPI

Một schema dùng:

~~~json
{
  "type": "string",
  "enum": ["pending", "processing", "completed"]
}
~~~

đang **giới hạn chính xác** tập giá trị hợp lệ ở mức schema. Nếu server trả `needs_manual_review`, response đó **không hợp lệ với schema này**, dù ứng dụng có thể parse chuỗi được.

Nếu hợp đồng muốn nói “hiện biết ba mã này, nhưng có thể bổ sung mã khác”, cần mô tả khác.

### 7.1. Cách thể hiện một trường mở ở cấp wire

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["status"],
  "properties": {
    "status": {
      "type": "string",
      "minLength": 1,
      "description": "Extensible code. Known values: pending, processing, completed. Consumers must handle new string values safely."
    }
  }
}
~~~

Schema này cho phép **chuỗi không rỗng**, còn danh sách mã đã biết nằm trong `description`. Vì vậy:

- Validator không từ chối mã mới chỉ vì chưa được tài liệu hóa.
- Bên phát hành cần **quy tắc quản trị mã** để không tạo tùy tiện các giá trị không được chấp thuận.
- Client có thể sinh kiểu `string` hoặc kiểu enum tùy công cụ và hợp đồng; không nên giả định codegen tự tạo nhánh unknown an toàn.
- Validation schema không thể hiện toàn bộ ý nghĩa nghiệp vụ của từng mã.

### 7.2. Extension trong OpenAPI cần hiểu đúng

Một số hệ sinh thái dùng extension như `x-extensible-enum` để liệt kê các mã đã biết mà không đóng chặt schema. Đây là **vendor extension**, không phải từ khóa chuẩn mà mọi validator OpenAPI/JSON Schema tự hiểu.

Ví dụ minh họa:

~~~yaml
type: string
description: >
  Mã trạng thái có thể mở rộng.
  Client phải xử lý mã chưa biết theo chính sách an toàn.
x-extensible-enum:
  - pending
  - processing
  - completed
~~~

Nếu công cụ client generation bỏ qua extension, code được sinh có thể khác mong đợi. Phải xác minh hành vi thực tế của generator/runtime và bổ sung **contract test**, thay vì dựa vào tên extension.

### 7.3. Kết hợp danh sách mã đã biết với kiểu mở

Với JSON Schema, có thể mô tả chuỗi chung và cung cấp examples, documentation hoặc annotation riêng về **known values**. Tránh dùng biểu thức `anyOf` với một nhánh `enum` và một nhánh `type: string` chỉ để “mở rộng”: phép hợp đó thực tế tương đương cho phép mọi string, nên có thể gây ảo tưởng rằng validator vẫn ràng buộc mã đã biết.

**Lưu ý về phiên bản:** OpenAPI 3.1 sử dụng cơ chế schema gần với JSON Schema 2020-12; OpenAPI 3.0 có khác biệt về dialect và cách diễn tả nullable. Chọn cú pháp phù hợp **phiên bản đặc tả đang dùng**, không sao chép tùy tiện.

## 8. Thiết kế client chịu được giá trị enum mới

Một client vững vàng cần tách **giá trị nhận được**, **giá trị đã hiểu** và **quyết định nghiệp vụ**. Không nên giải mã trực tiếp từ string thành enum khép kín rồi để parser ném exception cho mọi mã lạ trong một response được công bố là mở rộng.

### 8.1. Mẫu parsing có nhánh unknown

~~~text
function parseShipmentStatus(raw):
    switch raw:
        case "created":
            return {kind: KNOWN, value: CREATED, raw: raw}
        case "in_transit":
            return {kind: KNOWN, value: IN_TRANSIT, raw: raw}
        case "delivered":
            return {kind: KNOWN, value: DELIVERED, raw: raw}
        case "cancelled":
            return {kind: KNOWN, value: CANCELLED, raw: raw}
        default:
            return {kind: UNRECOGNIZED, raw: raw}
~~~

Đây là **pseudocode**, không phải SDK cụ thể. Khi client phát hiện `UNRECOGNIZED`:

1. **Không crash** toàn bộ màn hình hoặc pipeline chỉ vì xuất hiện mã mới.
2. **Không gán thành một trạng thái đã biết** nếu không có quy tắc chuyển đổi được công bố.
3. Giữ `raw` cho log/tracing và hiển thị an toàn nếu cần.
4. Đưa ra UI hoặc hành vi an toàn cho trường hợp **chưa rõ khả năng thực thi hành động**.
5. Ghi metric/cảnh báo để biết khi nào API có mã chưa được client hỗ trợ.

### 8.2. Không có một fallback phù hợp với mọi trường

| Nhóm dữ liệu | Fallback có thể chấp nhận | Không nên làm |
| --- | --- | --- |
| Nhãn giao hàng trong màn hình xem thông tin | Hiển thị “Trạng thái chưa được hỗ trợ” và cho xem ID | Tự hiển thị “Đã giao” |
| Quyết định mở khóa tài khoản | Không tự cấp quyền; yêu cầu trạng thái/kiểm tra bổ sung | Coi mã mới là “được phép” |
| Trạng thái thanh toán | Hiển thị chưa xác định; tra cứu xác nhận từ nguồn có thẩm quyền | Tự xác nhận đã thu tiền |
| Event type của hệ thống đối soát | Đưa vào xử lý unknown có quan sát và lưu vết | Bỏ qua âm thầm rồi xác nhận đã đồng bộ đầy đủ |
| Giá trị chọn bộ lọc giao diện | Hiển thị giá trị khác/chưa hỗ trợ nếu hợp đồng cho phép | Gửi lại mã tùy tiện thành command ghi |

**Tolerant reader không có nghĩa “chấp nhận rồi hành động tùy ý”.** Nó có nghĩa client có thể nhận dữ liệu mới mà không hỏng toàn bộ, nhưng **quyết định nhạy cảm phải dựa trên những trạng thái đã hiểu và điều kiện rõ ràng**.

### 8.3. Chính sách fail-closed và fail-open

Với **quyền, thanh toán, phê duyệt, giao dịch tiền và quyết định an toàn**, một trạng thái chưa biết thường nên dẫn tới **không tự thực hiện hành động**, yêu cầu xác minh hoặc chuyển xử lý thủ công.

Với **hiển thị mô tả, thống kê không quyết định quyền**, có thể hiển thị nhãn chung và giữ dữ liệu gốc.

Không đánh đồng:

- **Không nhận diện giá trị** → chưa có đủ thông tin để quyết định.
- **Giá trị xác nhận được phép** → hệ thống đã có bằng chứng theo hợp đồng.

Ví dụ đặc biệt nguy hiểm:

~~~text
if paymentStatus != "failed":
    shipOrder()
~~~

Biểu thức trên có thể cho giao hàng cả khi `paymentStatus` là `pending` hoặc một mã mới như `manual_review`. Thay bằng điều kiện **khẳng định trạng thái cho phép** và các ràng buộc nghiệp vụ cần thiết.

~~~text
if paymentStatus == "captured" and orderIsReadyToShip():
    shipOrder()
else:
    keepForReview()
~~~

## 9. Request và response cần chính sách khác nhau

Một lỗi thiết kế phổ biến là nói “enum mở” nhưng không rõ **mở ở chiều nào**.

### 9.1. Response có thể mở

Server mới có thể trả trạng thái `customs_inspection`, client cũ phải chịu được như một **mã chưa nhận diện** nếu hợp đồng cam kết mở rộng.

~~~http
GET /v1/shipments/SHP-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "SHP-81",
  "status": "customs_inspection"
}
~~~

Một client xem danh sách đơn có thể tiếp tục hiển thị mã trạng thái chung và không cho thao tác phụ thuộc vào trạng thái đã xác định.

### 9.2. Request command vẫn phải có tập hành động được hỗ trợ

Ví dụ một API cho phép cập nhật lựa chọn giao hàng:

~~~http
POST /v1/orders/ORD-42/fulfillment-preferences HTTP/1.1
Content-Type: application/json

{"method":"teleport"}
~~~

Nếu `teleport` không phải phương thức mà server hiểu, việc request mang string hợp lệ về cú pháp **không đủ để được chấp nhận**. Server phải trả lỗi theo hợp đồng, không âm thầm chuyển thành `delivery` và không tạo giao dịch sai.

**Quy tắc:** “Client đọc được enum mới từ server” không có nghĩa “server phải thực thi mọi enum bất kỳ do client gửi”.

### 9.3. Echo lại giá trị lạ có thể cũng nguy hiểm

Giả sử client đọc một object có `status` mới rồi gửi lại toàn bộ object trong PUT. Nếu client đã mất chuỗi gốc hoặc server v2 hiểu giá trị khác, có thể gây **ghi đè sai**.

Nên:

- Thiết kế **request schema** chỉ gồm những trường client được phép sửa.
- Tránh cho client tự ghi trạng thái do server quản lý.
- Dùng **PATCH field cụ thể** hoặc operation riêng cho chuyển trạng thái.
- Sử dụng ETag/`If-Match` khi cần chống cập nhật dựa trên dữ liệu cũ.
- Bảo toàn raw value nếu thực sự cần round-trip mà không làm biến nghĩa.

## 10. Enum trạng thái và máy trạng thái nghiệp vụ

Một trường enum có thể mô tả **trạng thái hiện tại**, nhưng **không tự định nghĩa** những chuyển trạng thái nào hợp lệ.

~~~mermaid
stateDiagram-v2
    [*] --> draft
    draft --> confirmed: confirm
    draft --> cancelled: cancel
    confirmed --> fulfilling: allocate
    confirmed --> cancelled: cancel
    fulfilling --> shipped: dispatch
    shipped --> delivered: confirm receipt
~~~

Ví dụ `status = "confirmed"` không bảo đảm rằng client được tự gọi `PATCH {"status":"shipped"}`. Server còn phải kiểm tra quyền, tồn kho, thanh toán và trạng thái các hệ thống liên quan.

### 10.1. Thêm trạng thái mới có thể làm thay đổi workflow

Giả sử hệ thống bổ sung:

~~~text
confirmed -> awaiting_manual_review -> fulfilling
~~~

Client cũ chỉ biết `confirmed` và `fulfilling`. Nếu nó coi mọi trạng thái khác là `fulfilling`, có thể khởi động giao hàng trước khi duyệt xong.

Thêm một giá trị enum có thể:

- **Tương thích ở mức biểu diễn:** payload JSON vẫn là string.
- **Không tương thích ở mức codegen:** client dùng parser enum khép kín có thể crash.
- **Không tương thích về nghiệp vụ:** client cũ có quy tắc quyết định trạng thái không còn đúng.

**Đánh giá thay đổi enum phải gồm cả ba lớp trên**, không chỉ kiểm tra JSON có parse được hay không.

### 10.2. Khi nào dùng một trạng thái, khi nào dùng nhiều chiều?

Không nên nhồi thanh toán, giao hàng và phê duyệt vào một enum cực lớn:

~~~json
{"status":"payment_captured_shipping_waiting_review"}
~~~

Nếu ba miền có vòng đời khác nhau, hãy tách:

~~~json
{
  "paymentStatus": "captured",
  "shippingStatus": "not_dispatched",
  "reviewStatus": "pending"
}
~~~

Tuy vậy, việc tách chiều không có nghĩa client được tự kết hợp các giá trị theo ý muốn. Server cần công bố các **bất biến nghiệp vụ** và không cho phép tổ hợp vô nghĩa.

## 11. Enum trong Protobuf/gRPC: lưu ý giá trị số và mặc định

Với Protobuf, enum thường được định nghĩa bằng **tên hằng và mã số nguyên**:

~~~proto
syntax = "proto3";

package shipping.v1;

enum ShipmentStatus {
  SHIPMENT_STATUS_UNSPECIFIED = 0;
  SHIPMENT_STATUS_CREATED = 1;
  SHIPMENT_STATUS_IN_TRANSIT = 2;
  SHIPMENT_STATUS_DELIVERED = 3;
  SHIPMENT_STATUS_CANCELLED = 4;
}

message Shipment {
  string id = 1;
  ShipmentStatus status = 2;
}
~~~

### 11.1. Tại sao thường dùng UNSPECIFIED = 0?

Trong `proto3`, giá trị enum đầu tiên phải có số **0**. Với trường enum scalar không có cơ chế presence riêng, việc không gán giá trị có thể dẫn tới biểu diễn mặc định là **giá trị 0**. Vì vậy, quy ước:

~~~proto
SHIPMENT_STATUS_UNSPECIFIED = 0;
~~~

giúp tránh diễn giải giá trị mặc định thành một **trạng thái nghiệp vụ thành công** như DELIVERED.

Tuy nhiên, `UNSPECIFIED` chỉ là một giá trị mang ý nghĩa **chưa được chỉ định** theo hợp đồng. Nếu cần phân biệt **trường vắng mặt** với **trường có giá trị 0**, cần thiết kế presence phù hợp, ví dụ sử dụng `optional` hoặc cấu trúc khác theo phiên bản Protobuf và ngôn ngữ/runtime.

### 11.2. Không tùy tiện thay đổi mã số enum

Sau khi công bố:

~~~proto
SHIPMENT_STATUS_DELIVERED = 3;
~~~

không được đổi số 3 sang nghĩa CANCELLED hoặc tráo số chỉ vì muốn sắp xếp source code đẹp hơn. Trên wire, mã số có thể được client cũ diễn giải theo **ý nghĩa cũ**.

Khi loại bỏ một enum value, nên xem xét **`reserved` số và tên đã sử dụng** để tránh tái sử dụng:

~~~proto
enum ShipmentStatus {
  SHIPMENT_STATUS_UNSPECIFIED = 0;
  SHIPMENT_STATUS_CREATED = 1;
  SHIPMENT_STATUS_IN_TRANSIT = 2;
  SHIPMENT_STATUS_DELIVERED = 3;
  reserved 4;
  reserved "SHIPMENT_STATUS_CANCELLED";
}
~~~

Đây là **ví dụ tiến hóa sau khi đã ngừng hỗ trợ giá trị 4**, không phải khuyến nghị xóa mã còn đang được client sử dụng. `reserved` giúp tránh định nghĩa lại trong source tương lai; server và client vẫn phải có **chiến lược xử lý dữ liệu lịch sử**.

### 11.3. Giá trị enum chưa biết trong proto3

Protobuf có ngữ nghĩa cho **giá trị số chưa được khai báo trong enum**. Các runtime có thể cung cấp hoặc bảo toàn giá trị số thô theo API riêng. Tuy nhiên, cách mã sinh ánh xạ một mã lạ thành `UNRECOGNIZED`, số nguyên thô hoặc một cơ chế khác **phụ thuộc ngôn ngữ và phiên bản thư viện**.

Do đó:

- Không giả định mọi SDK đều tự trả một hằng `UNKNOWN` khi gặp số chưa khai báo.
- Kiểm tra cách runtime thực tế xử lý mã số lạ trong deserialize/serialize.
- Không đánh đồng **enum value 0 đã khai báo** với **một số lạ do server mới gửi**.
- Không dùng mặc định `0` như trạng thái thành công khi dữ liệu có thể vắng mặt.
- Chạy **contract tests giữa client cũ và server mới**, đặc biệt khi sinh lại mã Protobuf.

## 12. Bổ sung giá trị enum: lộ trình tương thích

Giả sử hệ thống vận chuyển đang trả:

~~~json
{"status":"in_transit"}
~~~

và muốn bổ sung `customs_inspection`. Không nên chỉ thêm mã vào server rồi coi như mọi client đều hiểu.

### 12.1. Các bước phát hành có kiểm soát

1. **Xác định ý nghĩa mã mới**: khi nào đi vào trạng thái này, khi nào rời, có trạng thái cuối không?
2. **Phân loại hợp đồng**: enum response mở hay đóng? Client đã được yêu cầu xử lý unknown chưa?
3. **Khảo sát consumer**: SDK, browser, batch, đối tác ngoài, pipeline sự kiện có dùng switch exhaustive hay không?
4. **Cập nhật tài liệu/schema**: thêm mã vào danh sách đã biết hoặc chuẩn bị version mới nếu là closed enum.
5. **Triển khai consumer an toàn trước** nếu có thể: bổ sung nhánh unknown, logging, permission handling và thử nghiệm.
6. **Triển khai server có kiểm soát**: feature flag/rollout theo tenant hoặc tập consumer nếu kiến trúc hỗ trợ.
7. **Đo tỷ lệ mã mới và lỗi**: parser failures, event drops, action rejection, số consumer chưa hiểu.
8. **Mở rộng phạm vi sau khi xác minh** và có phương án rollback không làm mất trạng thái nghiệp vụ.

Nếu consumer không thể nâng cấp trước, phải cân nhắc **API version mới**, adapter hoặc ánh xạ tương thích **chỉ khi giữ được ý nghĩa an toàn**.

### 12.2. Ánh xạ giá trị mới sang mã cũ có thể nguy hiểm

Ví dụ không nên tự động ánh xạ:

~~~text
customs_inspection -> delivered
~~~

vì hai trạng thái có hậu quả nghiệp vụ khác nhau.

Một số trường hợp có thể định nghĩa một **nhóm trừu tượng đã được cam kết**:

~~~json
{
  "status": "customs_inspection",
  "statusCategory": "in_progress"
}
~~~

Ở đây, `statusCategory` có thể là một enum **ít thay đổi hơn**, giúp client cũ hiểu trạng thái tổng quát để hiển thị. Nhưng:

- `statusCategory` cũng phải có ý nghĩa và quy tắc ổn định.
- Client không nên dựa duy nhất vào category để thực hiện hành động nhạy cảm.
- Nếu có category mới, vẫn phải có chiến lược unknown.
- Không thêm một lớp category chỉ để che mất trạng thái chi tiết mà client cần.

### 12.3. Loại bỏ giá trị enum cũng là thay đổi hợp đồng

Nếu bỏ `legacy_approved`, cần xem xét:

- Hệ thống có bản ghi lịch sử vẫn mang giá trị cũ không?
- Consumer cũ có đang gửi lại mã đó trong request không?
- Sự kiện cũ có thể được replay không?
- Báo cáo/BI/đối tác đã lưu mã như một hằng cố định chưa?
- Thời hạn deprecation và chính sách dữ liệu lưu giữ là gì?

Không được tái sử dụng mã cũ cho một nghĩa mới chỉ vì mã cũ “không còn dùng thường xuyên”.

## 13. Enum trong sự kiện và webhook: quan sát giá trị mới mà không mất dữ liệu

Với API request–response, một giá trị lạ thường xuất hiện trong JSON response. Với **webhook hoặc event streaming**, mã mới còn có thể quyết định consumer có xử lý sự kiện hay không.

Ví dụ:

~~~json
{
  "eventId": "EV-118",
  "eventType": "shipment.customs_inspection",
  "occurredAt": "2026-11-27T08:30:00Z",
  "data": {
    "shipmentId": "SHP-81",
    "status": "customs_inspection"
  }
}
~~~

Client chỉ biết các event type cũ có thể:

- Ghi nhận `eventType` chưa biết, lưu metadata phù hợp và theo dõi metrics.
- Bỏ qua **một loại sự kiện không cần thiết** nếu hợp đồng cho phép bỏ qua an toàn.
- Gửi vào hàng đợi chờ cập nhật xử lý, hoặc cơ chế xử lý ngoại lệ.
- Đọc lại trạng thái hiện tại từ API nếu có quyền và cần xác minh kết quả.

**Không có quy tắc “bỏ qua mọi event lạ” phù hợp cho tất cả consumer**. Một sự kiện mới có thể là loại không quan trọng với một hệ thống analytics, nhưng là bước bắt buộc trong quy trình thanh toán/kiểm soát rủi ro.

### 13.1. Xử lý lặp và đúng thứ tự

Mã enum mới không thay thế:

- `eventId` để phát hiện event trùng.
- `occurredAt` và nguồn thời gian đáng tin khi cần phân tích.
- `version`/`sequence` cho thứ tự nghiệp vụ nếu có.
- Cơ chế replay, checkpoint, dead-letter và đối soát.

Ví dụ nếu consumer nhận `shipment.delivered` rồi nhận một event trạng thái cũ `in_transit` đến trễ, chỉ so sánh enum đơn giản không đủ. Cần xác định version/sequence và quy tắc xử lý trễ theo hợp đồng.

## 14. Enum có giá trị mới có thể ảnh hưởng bảo mật và độ tin cậy

Enum thường xuất hiện trong các chỗ có quyền và quyết định nghiệp vụ:

| Trường | Hệ quả nếu xử lý unknown sai | Hành vi an toàn cần cân nhắc |
| --- | --- | --- |
| `authorizationDecision` | Cấp quyền cho người không hợp lệ | Chỉ chấp nhận quyết định **allow** được xác thực rõ |
| `paymentStatus` | Giao hàng khi chưa thu tiền | Chỉ tiếp tục khi trạng thái thanh toán được xác nhận |
| `refundStatus` | Hoàn tiền lần nữa hoặc đóng case quá sớm | Truy vấn xác minh, idempotency và đối soát |
| `shipmentStatus` | Cập nhật giao hàng sai, thông báo sai khách | Hiển thị chưa biết, xác minh trước hành động |
| `riskLevel` | Bỏ qua kiểm soát rủi ro | Không tự hạ cấp mã chưa biết thành `low` |
| `retentionPolicy` | Xóa dữ liệu khi chưa đủ điều kiện | Không tự suy “được xóa” |

### 14.1. Không dùng điều kiện phủ định quá rộng

Nguy hiểm:

~~~text
if status != "blocked":
    allowSensitiveOperation()
~~~

Mã mới `pending_review` cũng không bằng `blocked`, nên có thể bị cho phép sai.

Tốt hơn:

~~~text
if status == "approved":
    allowSensitiveOperation()
else:
    requireExplicitReviewOrDeny()
~~~

Đây là pseudocode minh họa. Trong sản phẩm thực, quyết định quyền còn phụ thuộc vào xác thực, phân quyền và dữ liệu có thẩm quyền; enum chỉ là một đầu vào, không phải bằng chứng duy nhất.

### 14.2. Quan sát thay đổi hợp đồng

Hệ thống nên có metrics/logs cho:

- Tần suất nhận **unrecognized enum** theo service, field và consumer version.
- Mã mới lần đầu xuất hiện tại mỗi integration (với giới hạn cardinality để không làm quá tải metrics).
- Request bị từ chối vì **unsupported enum input**.
- Sự kiện bị đưa vào hàng đợi ngoại lệ hoặc dead-letter do mã lạ.
- Số lần phải dùng fallback UI và các thao tác nhạy cảm bị chặn.

Không ghi payload chứa dữ liệu nhạy cảm vào logs. Đối với mã do đối tác kiểm soát, nên hạn chế độ dài và tập ký tự trước khi dùng trong nhãn metrics hoặc hệ thống quan sát.

## 15. Lỗi phổ biến khi thiết kế enum

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi enum response là tập đóng trong khi server sẽ thêm mã | Client cũ crash khi parse | Công bố open enum và có unknown handling, hoặc version hợp đồng |
| Tất cả mã chưa biết đều biến thành `success` | Dẫn đến quyết định nghiệp vụ sai | Chỉ cho phép hành động với trạng thái được công nhận rõ |
| Gộp unknown, OTHER, null, missing thành một | Mất ý nghĩa dữ liệu và khả năng chẩn đoán | Định nghĩa từng trường hợp và lưu raw code khi cần |
| Đổi mã `confirmed` thành `approved` không có kế hoạch | Phá client lưu hằng cũ | Duy trì mã ổn định, deprecation và migration |
| Dùng nhãn tiếng Việt/Anh làm wire value | Đổi ngôn ngữ làm hỏng hợp đồng | Tách code ổn định và display label |
| Đổi ý nghĩa của mã đã tồn tại | Lỗi âm thầm, khó phát hiện | Xem là breaking change; cân nhắc mã/version mới |
| Dùng JSON Schema `enum` nhưng muốn cho phép string mới | Server response mới vi phạm schema | Chọn schema mở và quy tắc documentation phù hợp |
| Gọi `x-extensible-enum` là tiêu chuẩn mọi tool hiểu | Client generator có thể xử lý sai | Thử công cụ thực tế, contract test |
| Thêm giá trị mới rồi rollout server trước mọi client nhạy cảm | Workflow hoặc hệ thống tích hợp cũ hỏng | Chuẩn bị unknown fallback/compatibility trước |
| Dùng `UNKNOWN = 0` như mã mặc định thành công trong proto3 | Missing bị hiểu sai thành trạng thái thành công | Số 0 nên có ngữ nghĩa chưa chỉ định, kiểm tra presence khi cần |
| Tự tráo số enum Protobuf cho đẹp | Giải mã sai dữ liệu cũ | Giữ số và ý nghĩa ổn định, reserve giá trị bị loại |
| Gửi mã lạ trong request và mong server tự hiểu | Thao tác không xác định hoặc bị xử lý sai | Validation và lỗi rõ ràng theo operation |
| Bỏ qua mọi event type không biết | Mất tín hiệu nghiệp vụ quan trọng | Chọn chính sách unknown theo loại consumer và rủi ro |

## 16. Mẫu hợp đồng enum cho trường trạng thái

Một bản mô tả enum đủ dùng trong review có thể gồm:

~~~yaml
field: shipmentStatus
type: string
direction: response
extensibility: open
nullable: false
required: true
wireFormat: lower_snake_case
knownValues:
  created:
    meaning: "Đơn vận chuyển đã được tạo"
  in_transit:
    meaning: "Hàng đang trong quá trình vận chuyển"
  delivered:
    meaning: "Đã có xác nhận giao hàng theo hợp đồng"
  cancelled:
    meaning: "Đơn vận chuyển đã bị hủy"
unknownValuePolicy:
  parsing: "Chấp nhận string chưa biết; giữ raw value"
  display: "Hiển thị trạng thái chưa được hỗ trợ"
  actions: "Không tự thực hiện hành động nhạy cảm"
  telemetry: "Ghi metric/cảnh báo có kiểm soát"
compatibility:
  addition: "Có thể thêm mã trong response"
  renaming: "Không đổi wire code đã công bố"
  removal: "Deprecation và kế hoạch chuyển đổi"
~~~

Đây là **phiếu mô tả hợp đồng minh họa**, không phải một schema OpenAPI chính thức. Các trường như `extensibility` và `unknownValuePolicy` phải được chuyển thành documentation, validation và quy tắc client/server thực tế.

### 16.1. Mẫu hợp đồng cho enum request đóng

~~~yaml
field: sortDirection
type: string
direction: request
extensibility: closed
required: false
defaultWhenMissing: asc
allowedValues:
  - asc
  - desc
onUnsupportedValue: "422 với mã lỗi UNSUPPORTED_VALUE"
~~~

Nếu đặt `defaultWhenMissing: asc`, cần hiểu rằng **vắng mặt** được mặc định thành `asc`, nhưng **giá trị không hợp lệ** như `sideways` vẫn phải bị từ chối, không được gộp với missing.

## 17. Chiến lược kiểm thử enum và khả năng tương thích

Không nên chỉ kiểm thử các mã đang được liệt kê. Bài kiểm thử tốt phải cố ý tạo **mã mới giả định** để xem client phản ứng.

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Response có enum đã biết | Client parse và áp dụng đúng ngữ nghĩa |
| Response có enum lạ hợp lệ theo contract mở | Client không crash, giữ raw value, dùng fallback an toàn |
| Response có enum lạ trong quyết định thanh toán/quyền | Client không mặc định cho phép hành động |
| Response thiếu field required | Parser/validator báo lỗi hợp đồng có kiểm soát |
| Response có `null` ở field non-null | Không âm thầm coi là giá trị đã biết |
| Request dùng mã ngoài closed enum | Server trả lỗi validation, không thực thi sai |
| Server thêm mã mới, client cũ | Giao tiếp không phá vỡ phần được cam kết; workflow không sai |
| Client mới gửi mã mới đến server cũ | Server từ chối rõ hoặc có quy tắc tương thích, không đoán |
| Event có eventType mới | Consumer theo chính sách unknown, không mất dấu khi phải xử lý |
| Replay sự kiện lịch sử chứa mã đã deprecate | Có khả năng đọc/đối soát dữ liệu cũ |
| Protobuf nhận số enum chưa khai báo | Runtime không mất dữ liệu hoặc hiểu thành trạng thái sai theo chính sách |
| Protobuf thiếu trường enum | Không hiểu mặc định 0 thành trạng thái thành công |
| Giá trị enum có chữ hoa/thường hoặc khoảng trắng bất ngờ | Validation và normalization theo hợp đồng, không tùy tiện |
| Unknown code dài hoặc chứa ký tự đặc biệt | Logging/metrics/UI xử lý an toàn, không gây injection/cardinality lớn |

### Ví dụ contract test phía client

~~~text
given response = {
    "shipmentId": "SHP-81",
    "status": "customs_inspection"
}

when client parses response under old known-values set

then:
    doesNotCrash = true
    parsed.kind = UNRECOGNIZED
    parsed.raw = "customs_inspection"
    markDelivered = false
    allowCapturePayment = false
    unknownMetricIncremented = true
~~~

Điểm quan trọng không phải cụ thể mã `customs_inspection`, mà là **khả năng tiếp nhận bất kỳ giá trị mới nào hợp lệ về kiểu**, không làm hỏng hệ thống hoặc suy ra một quyết định nguy hiểm.

## 18. Bài tập tình huống có lời giải

### Bài 1 — Giao diện vận chuyển gặp mã mới

Client đang biết `created`, `in_transit`, `delivered`. Server thêm `customs_inspection` trong response. Client nên xử lý thế nào nếu enum được công bố là mở?

**Gợi ý:** Parse thành trạng thái nội bộ `UNRECOGNIZED`, giữ nguyên raw code, hiển thị trạng thái tổng quát, không đánh dấu đã giao, ghi metric và nâng cấp client khi cần.

### Bài 2 — Một enum vừa required vừa nullable

JSON Schema có:

~~~json
{
  "type": "object",
  "required": ["decision"],
  "properties": {
    "decision": {
      "type": ["string", "null"],
      "enum": ["allow", "deny", null]
    }
  }
}
~~~

Payload `{"decision":null}` có hợp lệ không? Payload `{}` có hợp lệ không?

**Gợi ý:** `null` **hợp lệ** vì được cho phép cả trong `type` và `enum`. Payload thiếu `decision` **không hợp lệ** vì tên trường nằm trong `required`. Hợp đồng nghiệp vụ cần giải thích null có nghĩa gì.

### Bài 3 — Loại lý do “Khác”

Một API cho `rejectionReason` có `fraud`, `missing_document` và `other`. Khi consumer chưa hiểu một mã mới `document_expired`, có nên tự chuyển nó thành `other`?

**Gợi ý:** Không mặc định. `other` là một lựa chọn nghiệp vụ cụ thể; mã chưa nhận diện cần xử lý riêng và giữ raw value. Chỉ ánh xạ khi hợp đồng có quy tắc rõ và không mất ý nghĩa quan trọng.

### Bài 4 — Nguy cơ fail-open

Đoạn code:

~~~text
if reviewStatus != "rejected":
    approveTransfer()
~~~

Khi có mã mới `pending_manual_review`, điều gì có thể xảy ra?

**Gợi ý:** Chuyển tiền có thể được duyệt sai. Chỉ cho phép khi có **trạng thái approved được xác minh** và các điều kiện khác thỏa.

### Bài 5 — Mã số Protobuf

Trong một enum đã phát hành, `DELIVERED = 3`. Developer muốn chuyển thành `DELIVERED = 5` để nhóm mã theo thứ tự. Có an toàn không?

**Gợi ý:** Không. Số enum là giá trị wire đã công bố; đổi số có thể khiến client cũ diễn giải sai. Giữ số ổn định, thêm mã mới bằng số chưa dùng, xử lý deprecation đúng quy trình.

### Bài 6 — Request dùng open enum

Response `shipmentStatus` được công bố là extensible string. Một consumer gửi lệnh `POST /shipments/.../actions` với `{"action":"teleport"}` và lập luận “enum mở nên server phải nhận”. Lập luận này sai ở đâu?

**Gợi ý:** Hợp đồng đọc response và hợp đồng command request là hai chiều khác nhau. Server chỉ thực thi những hành động được hỗ trợ và phải validation mã nhập vào.

### Bài 7 — Server mới, client cũ

Server muốn thêm `awaiting_manual_review` vào trạng thái đơn, nhưng client cũ đang dùng switch exhaustive không có default. Làm gì trước rollout?

**Gợi ý:** Kiểm tra contract consumer, bổ sung nhánh unknown an toàn hoặc adapter/version phù hợp, xác minh lại hành vi nhạy cảm, rồi rollout có giám sát. Không chỉ sửa danh sách enum ở server.

### Bài 8 — OpenAPI extension

Một schema dùng `x-extensible-enum`. Có thể kết luận mọi validator và codegen sẽ hiểu đây là enum mở không?

**Gợi ý:** Không; đó là vendor extension. Phải kiểm thử toolchain thực tế và tài liệu hóa nghĩa của open enum; không thể dựa vào extension để bảo đảm hành vi client.

## 19. Checklist thiết kế enum cho API tích hợp

- [ ] Mỗi field enum có **ý nghĩa nghiệp vụ, kiểu wire, tên mã và quy ước đặt tên ổn định**.
- [ ] Đã quyết định enum **đóng hay có thể mở rộng**, và chỉ rõ **chiều request/response/event**.
- [ ] Nếu response enum mở, client có nhánh **unrecognized** không crash và **giữ raw value** khi cần.
- [ ] Không đánh đồng **unrecognized**, **UNKNOWN/UNSPECIFIED**, **OTHER**, **null**, **missing** và **invalid**.
- [ ] Với quyết định nhạy cảm, chỉ cho hành động khi nhận được **trạng thái cho phép rõ ràng**; không fail-open khi gặp mã lạ.
- [ ] Các mã `status`, `reason`, `type` và `category` có ngữ nghĩa và quan hệ được mô tả, không nhồi nhiều chiều vào một enum.
- [ ] Client không dùng label hiển thị đã dịch làm wire value hoặc logic nghiệp vụ.
- [ ] JSON Schema/OpenAPI thể hiện đúng closed/open enum; extension không chuẩn được tài liệu hóa và kiểm chứng.
- [ ] Request value không hỗ trợ được **validation** và trả lỗi rõ; không tự biến thành một hành động khác.
- [ ] Đã xác định null/missing/default riêng với giá trị không hợp lệ.
- [ ] Số mã enum trong Protobuf giữ ổn định; có mã **UNSPECIFIED = 0** phù hợp và xử lý presence khi cần.
- [ ] Không tái sử dụng mã enum đã loại bỏ cho nghĩa mới; dữ liệu cũ và event replay vẫn được xem xét.
- [ ] Thêm mã mới có lộ trình **consumer compatibility**, rollout, monitoring và rollback an toàn.
- [ ] Webhook/event có chính sách unknown theo rủi ro nghiệp vụ, không im lặng đánh mất sự kiện quan trọng.
- [ ] Có contract test cho **known, unknown, null, missing, invalid, version mismatch** và các nhánh quyền/thanh toán.
- [ ] Mã mới được quan sát bằng logs/metrics phù hợp, không để lộ dữ liệu nhạy cảm hoặc tạo cardinality quá lớn.

---

**Ghi nhớ:** Enum là **mã mang ý nghĩa nghiệp vụ trong hợp đồng API**, không chỉ là danh sách string hợp lệ. **Closed enum** thích hợp khi tập giá trị cố định và phải kiểm tra chặt; **open enum** phù hợp khi response hoặc event có thể xuất hiện giá trị mới, với điều kiện consumer được thiết kế để **đọc được nhưng không suy đoán hành động**. Phải phân biệt giá trị **chưa được client nhận diện** với `UNKNOWN`, `OTHER`, null và trường vắng mặt. Khi mở rộng enum, hãy bảo vệ **ngữ nghĩa, tính tương thích, quyền, tính đúng đắn và khả năng quan sát**, nhất là ở các luồng thanh toán, bảo mật và trạng thái nghiệp vụ quan trọng.
