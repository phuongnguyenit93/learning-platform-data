# Xóa, đổi tên, đổi kiểu và siết ràng buộc của dữ liệu trao đổi

Một API đơn hàng đã được nhiều đối tác tích hợp trong hai năm. Phiên bản đầu trả trường `customerName` dạng chuỗi và `totalAmount` dạng số JSON. Nhóm phát triển muốn “dọn schema”: bỏ `customerName`, thay `totalAmount` bằng một object có đơn vị tiền tệ và quy định `note` bắt buộc dài tối thiểu 10 ký tự. Những thay đổi có vẻ hợp lý nếu nhìn vào code mới, nhưng client cũ có thể mất dữ liệu, không parse được JSON hoặc không còn tạo được đơn hàng.

**Tiến hóa hợp đồng API** không đơn giản là thay một schema để sạch hơn. Hợp đồng đang tồn tại là **cam kết giao tiếp giữa provider và những consumer đang chạy**: dữ liệu nào phải có, kiểu và ý nghĩa của nó ra sao, dữ liệu nào được nhận, lỗi và hành vi nào được trả, mỗi bên có thể triển khai/nâng cấp vào lúc nào. Đặc biệt, **xóa, đổi tên, đổi kiểu và siết ràng buộc** là bốn nhóm thay đổi cần phân tích từ cả phía **request** lẫn **response**.

Bài thuộc chương **Tiến hóa hợp đồng, phiên bản và khả năng tương thích** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu module là xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, dữ liệu trao đổi và HTTP đến lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng. Bài dùng ví dụ JSON/HTTP/OpenAPI và kế hoạch rollout để giúp người thiết kế phân biệt **thay đổi an toàn**, **thay đổi có điều kiện** và **thay đổi phải quản lý như breaking change**.

> **Nguyên tắc trung tâm:** Không kết luận “tương thích” chỉ vì schema mới hợp lệ. Hãy xác định **ai tạo dữ liệu, ai đọc dữ liệu, tập giá trị cũ/mới và hành vi thực của consumer**. Thay đổi làm mất giá trị được hứa hẹn, đưa ra dạng mà consumer không hiểu hoặc từ chối input từng hợp lệ là ứng viên breaking change.

Endpoint, ID, status, thời điểm, version và dữ liệu trong bài chỉ mang tính **minh họa**. Không tồn tại một quy tắc versioning duy nhất do HTTP bắt buộc áp dụng cho mọi API.

## 1. Đổi schema vì sao có thể làm đứt tích hợp?

Xét hợp đồng ban đầu:

```http
GET /v1/orders/ord_1042 HTTP/1.1
Host: api.orders.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_1042",
  "customerName": "Nguyễn An",
  "totalAmount": 299000,
  "currency": "VND",
  "note": null,
  "status": "confirmed"
}
```

Một consumer hiện hữu có thể đang:

- Hiển thị `customerName` trong hóa đơn.
- Parse `totalAmount` thành số và lưu vào một hệ thống kế toán.
- Phân biệt `note: null` với `note: ""`.
- Dùng enum `status` để quyết định khi nào phát shipment.
- Serialize chính response ấy vào cache, event hoặc báo cáo.

Giờ provider trả:

```json
{
  "id": "ord_1042",
  "customer": {"displayName": "Nguyễn An"},
  "totalAmount": {"value": "299000.00", "currency": "VND"},
  "note": "Giao trong giờ hành chính",
  "status": "confirmed"
}
```

Dù JSON mới **parse được**, nó **không còn cùng hợp đồng**:

- `customerName` biến mất.
- `totalAmount` chuyển từ **number** sang **object**.
- `currency` chuyển vào cấu trúc khác.
- `note` từng nullable, có thể nay bị yêu cầu non-null hoặc độ dài tối thiểu.

Lỗi có thể xuất hiện lúc parse, trong mapping, ở nghiệp vụ hoặc **im lặng**: màn hình vẫn tải nhưng hiển thị số tiền sai. Vì vậy cần kiểm cả **schema compatibility** lẫn **semantic compatibility**.

### 1.1. Hợp đồng không chỉ là tên và kiểu field

| Tầng | Ví dụ cam kết | Thay đổi có thể phá vỡ |
| --- | --- | --- |
| Cú pháp | `application/json`, object có trường `totalAmount` | Bỏ trường, đổi số thành object |
| Cấu trúc | `items` là array, `note` có thể null | Đổi array thành object; bắt buộc non-null |
| Ngữ nghĩa | `totalAmount` là tổng tiền theo VND | Cùng số nhưng đổi từ đồng sang nghìn đồng |
| Quyền | `customerName` chỉ được trả cho người có quyền | Rò dữ liệu hoặc ngừng trả thông tin đã được phép |
| Hành vi | `POST` nhận order có `note` tùy chọn | Bỗng từ chối request không có `note` |
| Lỗi | `409 ORDER_ALREADY_CONFIRMED` | Trả code khác khiến nhánh xử lý cũ không chạy |
| Thời gian | Timestamp là instant UTC | Đổi sang local datetime không có offset |
| Khả năng quan sát | Status/field còn được dùng bởi SDK | Không có telemetry, không biết client cũ còn phụ thuộc |

OpenAPI/JSON Schema bắt được nhiều sai khác cấu trúc, nhưng **không tự hiểu mọi ý nghĩa nghiệp vụ**. Cần mô tả và kiểm thử cả semantics.

## 2. Hai hướng compatibility: dữ liệu vào và dữ liệu ra

Đầu tiên cần xác định **ai là producer và consumer của representation**:

| Hướng | Producer | Consumer | Câu hỏi khi provider nâng phiên bản |
| --- | --- | --- | --- |
| **Request body** | Client/đối tác | API server | Server mới có tiếp tục chấp nhận request cũ hợp lệ không? |
| **Response body** | API server | Client/đối tác | Client cũ có tiếp tục đọc và hiểu response mới đúng không? |
| **Webhook/event outbound** | Service phát event | Receiver | Receiver cũ có hiểu payload event mới không? |
| **Callback/request inbound** | Đối tác gửi callback | Service nhận | Listener mới có tiếp tục nhận payload cũ không? |

Không nên dùng câu “thêm field là an toàn” mà không chỉ rõ **thêm ở hướng nào** và consumer xử lý unknown field ra sao.

### 2.1. Mô hình tập dữ liệu hợp lệ

Gọi:

- \(I_{\mathrm{old}}\): tập request được hợp đồng cũ chấp nhận.
- \(I_{\mathrm{new}}\): tập request được hợp đồng mới chấp nhận.
- \(O_{\mathrm{old}}\): tập response phù hợp hợp đồng cũ.
- \(O_{\mathrm{new}}\): tập response phù hợp hợp đồng mới.

Nếu muốn **server mới phục vụ client cũ** mà không bắt client sửa request, điều kiện cấu trúc lý tưởng:

\[
I_{\mathrm{old}} \subseteq I_{\mathrm{new}}
\]

Nghĩa là request đã hợp lệ **không bị server mới từ chối thêm**.

Đối với response, client cũ vốn chỉ được hứa dữ liệu nằm trong \(O_{\mathrm{old}}\). Một điều kiện cấu trúc đủ chặt để không phát sinh output ngoài cam kết:

\[
O_{\mathrm{new}} \subseteq O_{\mathrm{old}}
\]

Nghĩa là server mới **không trả dạng dữ liệu nằm ngoài những gì hợp đồng cũ đã cho phép**.

**Đây là mô hình đơn giản hóa, không phải chứng minh tương thích trọn vẹn.** Còn phải xét:

- Consumer có xử lý **unknown fields** hay enum chưa biết không?
- Trường optional có thực sự được consumer xem là optional không?
- Giá trị bị thu hẹp trên response có làm thay đổi hành vi nghiệp vụ không?
- Schema mới có định nghĩa khác về currency, timezone, precision, uniqueness hoặc ordering không?
- Có thay đổi quyền, caching, error mapping, status HTTP hoặc retention không?

Một schema response “chặt hơn” có thể vẫn phá một client nếu provider **đổi ý nghĩa dữ liệu** hoặc không còn cung cấp tình huống mà client phụ thuộc. Không nên dùng mỗi phép bao hàm tập để phê duyệt rollout.

### 2.2. Ví dụ siết ràng buộc theo hai hướng

Giả sử `note` của request cũ cho phép chuỗi từ 0 đến 500 ký tự. Server mới yêu cầu tối thiểu 10 ký tự:

```text
Request cũ hợp lệ: {"note":"Hi"}
Request mới:       yêu cầu note.length >= 10
Kết quả:           request từng hợp lệ bị từ chối
```

Đây là **breaking request change** nếu tiếp tục dùng cùng hợp đồng cũ.

Ngược lại, nếu server **luôn trả** response `status` thuộc `["draft","confirmed","cancelled"]` và nay cam kết chỉ trả `["confirmed","cancelled"]`, dữ liệu mới về mặt shape nằm trong tập cũ. Nhưng nếu consumer chờ thấy `draft` để hoàn tất một workflow, **hành vi nghiệp vụ đã thay đổi**. Cần kiểm cả behavior và expectations.

## 3. Bản đồ rủi ro của bốn loại thay đổi

| Loại thay đổi | Request: server mới nhận dữ liệu | Response: client cũ đọc dữ liệu | Kết luận mặc định |
| --- | --- | --- | --- |
| **Xóa field** | Từ chối hoặc bỏ qua một field client cũ còn gửi | Field mà client cũ cần không còn | **Rủi ro cao**, nhất là field required |
| **Đổi tên field** | Client cũ tiếp tục gửi tên cũ, server mới chỉ nhận tên mới | Client cũ tìm tên cũ và nhận missing | **Thường là breaking** nếu không có alias |
| **Đổi kiểu** | Input cũ không hợp type mới | Parser/mapping không nhận type mới | **Thường là breaking**, kể cả khi giá trị “trông tương tự” |
| **Siết ràng buộc** | Loại bớt các request từng hợp lệ | Output nằm trong tập hẹp hơn nhưng có thể đổi semantics | **Request thường breaking; response cần đánh giá semantics** |

“Thường”, “có thể” và “theo hợp đồng” ở đây rất quan trọng. Một field đã optional, không còn client nào dùng, hoặc một provider được quyền phát triển theo cơ chế mở rộng có thể là ngoại lệ. **Phải xác minh**, không phê duyệt bằng cảm giác.

### 3.1. Phân biệt tương thích cú pháp và tương thích kỳ vọng

Một SDK có thể deserialize JSON thành class và tự đặt `customerName = null` khi key vắng, không ném exception. Nhưng UI sau đó vẫn có thể hiển thị “Khách hàng: null” hoặc tạo hóa đơn thiếu tên. **Không crash không đồng nghĩa không breaking**.

Tương tự, một API có thể chấp nhận chuỗi `"299000"` thay số `299000`, nhưng mapping sang số có thể mất precision, thay rounding hoặc fail với định dạng thập phân. Cần test **đầu ra nghiệp vụ**.

## 4. Xóa trường: khác nhau giữa bỏ khỏi request và bỏ khỏi response

### 4.1. Xóa field khỏi response

Hợp đồng cũ:

```json
{
  "id": "ord_1042",
  "customerName": "Nguyễn An"
}
```

Hợp đồng mới chỉ trả:

```json
{
  "id": "ord_1042"
}
```

Nếu `customerName` là **required** hoặc một client thực tế đang dùng, đây là breaking change. Ngay cả khi schema cho optional, việc server **ngừng trả hoàn toàn** có thể là semantic break với consumer xây dựng dựa trên thói quen provider luôn cung cấp field.

Phân biệt:

- **Required field:** schema cũ bảo đảm có mặt; bỏ là vi phạm cấu trúc.
- **Optional field:** schema cũ cho phép thiếu; bỏ có thể đúng cấu trúc, nhưng cần kiểm tiêu thụ thực.
- **Nullable field:** nếu vẫn required nhưng value có thể `null`, thì **vắng field** vẫn khác `field: null`.
- **Field deprecated:** đánh dấu deprecated là tín hiệu di trú, **không tự cho phép xóa ngay** khi còn client hỗ trợ.

### 4.2. Xóa field khỏi request

Client cũ gửi:

```json
{
  "externalOrderId": "order-1042",
  "note": "Giao sau 18 giờ"
}
```

Server mới không còn lưu `note`:

- Nếu schema có `additionalProperties: false` và `note` bị xóa khỏi properties, client cũ có thể nhận `422` hoặc `400`.
- Nếu server **bỏ qua** `note`, request vẫn được chấp nhận nhưng **ý định giao hàng của client không còn được thực hiện**. Đây có thể là **semantic breaking change nguy hiểm hơn lỗi rõ ràng**.
- Nếu trường chứa thông tin nhạy cảm không còn được phép nhận, tiếp tục nhận/bỏ qua có thể trái yêu cầu compliance; cần chính sách chấm dứt rõ.

**“Accept but ignore” chỉ phù hợp khi field được xác định không còn tác dụng nghiệp vụ, client được thông báo rõ và có bằng chứng/điều khoản tương thích.** Không nên che việc mất dữ liệu bằng response `200` hoặc `202`.

### 4.3. Trường đã deprecated vẫn là cam kết trong giai đoạn hỗ trợ

Ví dụ tài liệu:

```yaml
customerName:
  type: string
  deprecated: true
  description: >
    Dùng customer.displayName trên client mới.
    Trường này vẫn được trả cho các client thuộc phiên bản v1
    trong thời gian hỗ trợ đã công bố.
```

`deprecated: true` trong OpenAPI giúp công cụ hiển thị cảnh báo, **không tự chuyển đổi client hoặc dừng gửi field**. Cần kế hoạch loại bỏ, quan sát usage và thời hạn hỗ trợ.

### 4.4. Trường nên được xóa vào thời điểm nào?

Một tiêu chí xét:

1. Contract cũ đã **hết thời hạn hỗ trợ chính thức** hay chưa?
2. Có biết **client/SDK đang dùng field** không, hay chỉ phỏng đoán từ access log?
3. Có adapter hoặc version endpoint phục vụ client cũ không?
4. Có thông báo, ví dụ migration và test cũ/mới không?
5. Field có chứa PII/secret cần dừng lộ sớm hơn lộ trình thông thường không?

Nếu cần bỏ field để khắc phục rò dữ liệu nghiêm trọng, **bảo mật có thể ưu tiên hơn compatibility**, nhưng provider vẫn cần công bố thay đổi, phân tích tác động, điều chỉnh contract và hỗ trợ consumer thích nghi; không coi đó là “non-breaking”.

## 5. Đổi tên field: thêm đường di trú, đừng thay một phát

Giả sử muốn đổi `customerName` thành `customer.displayName` vì cần thêm nhiều thuộc tính.

### 5.1. Breaking rename

Từ:

```json
{
  "customerName": "Nguyễn An"
}
```

sang:

```json
{
  "customer": {
    "displayName": "Nguyễn An"
  }
}
```

Đây **không chỉ đổi nhãn**: cả **tên field và đường dẫn dữ liệu** thay đổi. Consumer đọc `response.customerName` không thể tự biết phải tìm `response.customer.displayName`.

### 5.2. Expand: trong giai đoạn chuyển tiếp, trả cả hai

Response chuyển tiếp:

```json
{
  "customerName": "Nguyễn An",
  "customer": {
    "displayName": "Nguyễn An"
  }
}
```

Với consumer **cho phép unknown fields**, việc thêm `customer` có thể tương thích, trong khi client mới dùng đường dẫn mới. Tuy nhiên:

- Client có parser strict `additionalProperties: false` theo schema cũ có thể từ chối field mới.
- Hai field phải có **một source of truth**, không được trả `customerName` khác `customer.displayName`.
- Việc đổi sang object có thể ảnh hưởng cache body size, ETag và field-level authorization.
- Nếu tên hiển thị có khác biệt về locale, format hoặc redaction, không thể gọi hai field “alias tương đương” mà không định nghĩa rõ.

### 5.3. Request alias: nhận tên cũ và tên mới

Trong giai đoạn chuyển tiếp, server có thể nhận:

```json
{"customerName":"Nguyễn An"}
```

hoặc:

```json
{"customer":{"displayName":"Nguyễn An"}}
```

Nhưng nếu client gửi **cả hai**:

```json
{
  "customerName": "Nguyễn An",
  "customer": {"displayName": "Nguyễn Bình"}
}
```

phải có **quy tắc xử lý xung đột**. Phương án an toàn của ví dụ: **từ chối request khi hai representation hiện diện và giá trị không nhất quán** bằng code `CONFLICTING_CUSTOMER_FIELDS`, thay vì chọn field mới âm thầm.

Với dữ liệu tương đương, có thể chấp nhận cả hai theo migration policy, chuẩn hóa vào **một canonical value** và trả cảnh báo deprecation. Nếu hợp đồng muốn chỉ chấp nhận **một trong hai**, dùng `oneOf`/validation thích hợp và giải thích rõ vì sao payload gửi cả hai bị từ chối.

### 5.4. Không đồng nhất tên mới với nghĩa mới

Nếu `customerName` trước đây nghĩa “tên trên hóa đơn” nhưng `customer.displayName` là “tên hiển thị người dùng”, chúng **không phải alias an toàn**. Cần đặt field mới theo đúng semantics (ví dụ `billingName`), giữ field cũ tới khi có quy trình chuyển đổi dữ liệu và consumer xác nhận.

## 6. Đổi kiểu field: lỗi thường ẩn trong parse và tính toán

Đổi `totalAmount` từ JSON number sang object:

```json
{"totalAmount":299000}
```

sang:

```json
{
  "totalAmount": {
    "amount": "299000.00",
    "currency": "VND"
  }
}
```

đây là **breaking type change**: `number` → `object`, thêm đường dẫn và thay representation của decimal. Việc dùng cùng tên `totalAmount` **không khiến hai dạng tương thích**.

### 6.1. Bảng các thay đổi kiểu thường gặp

| Trước | Sau | Rủi ro |
| --- | --- | --- |
| `number` | `string` | SDK nhận type khác; parse số, locale, precision khác |
| `number` | `object{amount,currency}` | Thay toàn bộ shape và đường dẫn |
| `integer` | `number` cho phép thập phân | Consumer chỉ hỗ trợ integer có thể không xử lý |
| `string` | `integer` | Leading zeros của mã đơn, mã bưu chính hoặc identifier bị mất |
| `string timestamp` | `integer epoch` | Đổi kiểu, đơn vị và timezone |
| `object` | `array` | Đổi cấu trúc và thứ tự/uniqueness semantics |
| `array` | `object keyed by ID` | Consumer lặp mảng không còn hoạt động |
| `boolean` | `string enum` | `true/false` không tương đương `"yes"/"no"` |
| `string` | `string` nhưng đổi nghĩa | Không lỗi parser nhưng có thể hỏng nghiệp vụ |

**Một field giữ nguyên JSON type vẫn có thể breaking nếu đổi semantics.** Ví dụ `"2026-11-27"` là calendar date nhưng giờ lại được hiểu là timestamp; `"299000"` được đổi từ đồng sang nghìn đồng mà không đổi kiểu.

### 6.2. Vấn đề number, precision và tiền tệ

JSON có kiểu `number` nhưng client runtime có giới hạn precision. JavaScript Number biểu diễn số nguyên chính xác trong khoảng an toàn đến `Number.MAX_SAFE_INTEGER`. Một order ID 19 chữ số nên là **string identifier**, không biến thành number chỉ vì “nhìn giống số”.

Tiền tệ cần có:

- Đơn vị tiền và currency được chỉ rõ.
- Decimal precision và rounding rõ.
- Quy tắc cho amount âm, số rất lớn, minor units, null.
- Conversion code không thay đổi nghĩa ngầm.

Một migration an toàn hơn là:

```json
{
  "totalAmount": 299000,
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  }
}
```

Trường `totalAmount` cũ **giữ kiểu và ý nghĩa cũ**, `total` mới có nghĩa mới. Consumer mới chuyển dần sang `total`; sau thời hạn hỗ trợ, field cũ được xóa ở version mới. Đừng dùng một field chứa **hai kiểu tùy lần gọi**, vì làm parser/schema/test rất khó dự đoán.

### 6.3. Vì sao `oneOf: [number, object]` chưa chắc là giải pháp tốt?

Server có thể công bố schema cho phép hai dạng:

```yaml
totalAmount:
  oneOf:
    - type: number
    - type: object
      required: [amount, currency]
      properties:
        amount: {type: string}
        currency: {type: string}
```

Nhưng provider nếu **bắt đầu trả object** trong cùng response cho client cũ, parser vốn chỉ nhận number vẫn hỏng. **Nới schema trên giấy không tự nâng cấp consumer đã deploy**. Có thể dùng union ở một request API mới hoặc version mới khi consumer biết cả hai loại, nhưng không coi đó là bằng chứng backward compatible với client cũ.

### 6.4. Date/time type và timezone

Ví dụ đổi:

```json
{"orderedAt":"2026-11-27T10:00:00Z"}
```

sang:

```json
{"orderedAt":1795773600}
```

sẽ đổi **string → number**, đổi luôn quy ước đơn vị (giây hay mili giây). Ngay cả khi chuyển từ `Z` sang `+07:00` vẫn cần xác định consumer có so instant hay so chuỗi literal. Với ngày lịch như `2026-11-27`, timezone conversion có thể biến đổi **ngày nghiệp vụ**. Nên định nghĩa rõ RFC 3339 instant, date-only, offset, precision và nullability thay vì tự suy.

## 7. Siết ràng buộc: đổi tập giá trị hợp lệ

Ràng buộc có thể nằm ở JSON Schema/OpenAPI, validation code, DB constraint hoặc business rules. Khi siết, API **thu hẹp tập giá trị nó chấp nhận hoặc có thể trả**.

### 7.1. Những kiểu siết thường gặp

| Ràng buộc | Trước | Sau | Tác động request phổ biến |
| --- | --- | --- | --- |
| `minLength` | 0 | 10 | Chuỗi cũ dài 1–9 bị từ chối |
| `maxLength` | 500 | 100 | Chuỗi dài 101–500 bị từ chối |
| `minimum` | 0 | 1 | Giá trị 0 từng hợp lệ bị loại |
| `maximum` | 10000 | 1000 | Giá trị 1001–10000 bị loại |
| `pattern` | Bất kỳ chuỗi | Chỉ uppercase + dấu gạch ngang | Giá trị cũ không khớp regex |
| `enum` | draft, confirmed, cancelled | confirmed, cancelled | Draft từng hợp lệ không được nhận |
| `required` | `note` tùy chọn | `note` bắt buộc | Request thiếu note bị từ chối |
| `nullable` | `string \| null` | `string` | `note: null` bị từ chối |
| `additionalProperties` | Cho phép field mở rộng | `false` | Unknown request field bị từ chối |
| `minItems` | 0 | 1 | Danh sách rỗng bị từ chối |
| `uniqueItems` | Không ràng buộc | `true` | Mảng lặp phần tử từng hợp lệ bị từ chối |
| `format` / business validator | Kiểm tra nới lỏng | Kiểm tra chặt hơn | Có thể loại dữ liệu lịch sử mà client từng gửi |

Với **request**, siết bất kỳ ràng buộc nào có thể làm `I_new` **không chứa toàn bộ** `I_old` và là breaking change, trừ khi contract cũ đã nói rõ yêu cầu đó và server trước đây chỉ **thực thi sai** (vẫn cần đánh giá ảnh hưởng thực tế).

### 7.2. `required`, `nullable` và `default` khác nhau

Ví dụ JSON Schema:

```yaml
type: object
required: [id, note]
properties:
  id:
    type: string
  note:
    type: [string, "null"]
```

Ở đây `note` **bắt buộc hiện diện**, nhưng value có thể `null`.

Ba request:

```json
{"id":"ord_1042"}
```

```json
{"id":"ord_1042","note":null}
```

```json
{"id":"ord_1042","note":""}
```

Theo schema ví dụ, request thứ nhất **không hợp lệ** (thiếu `note`), hai request sau hợp lệ (trừ khi có thêm minLength). Không được gộp **absent / null / empty string** làm một chỉ vì tiện cho serializer.

Một JSON Schema `default` mang thông tin mặc định cho công cụ/consumer; **không bảo đảm mọi JSON Schema validator tự chèn default**. Nếu API muốn áp giá trị mặc định khi request thiếu field, phải công bố **runtime semantics** và test.

### 7.3. Siết ràng buộc ở response có thể khác

Nếu response trước đây bảo đảm `quantity` nằm trong `[0, 1000]` nhưng server mới chỉ trả `[1, 1000]`, response mới **vẫn hợp schema cũ** về kiểu và khoảng. Tuy nhiên:

- Một consumer dùng `quantity=0` để phát hiện hàng hết có thể không còn thấy tín hiệu đó.
- Việc không trả đơn hàng `draft` nữa có thể phá workflow.
- Nếu schema cũ nói `note` có thể null và server mới luôn trả string, đó thường là **thu hẹp dạng response**, nhưng làm thay đổi semantics của trường hợp chưa có note.

Tóm lại: **thu hẹp output có thể tương thích cấu trúc nhưng không tự động tương thích nghiệp vụ**.

### 7.4. Nới ràng buộc cũng có thể breaking ở chiều ngược

Nếu server đổi `status` response từ enum ba giá trị thành năm giá trị, đây là **mở rộng tập output**. Consumer dùng exhaustive switch trên ba giá trị có thể crash hoặc đi vào nhánh sai.

Nếu server **nới request** để nhận thêm giá trị, client cũ thường không bị ảnh hưởng khi gửi request cũ; nhưng nếu client mới bắt đầu gửi giá trị mới đến server cũ trong quá trình rollout phân tán, có thể gặp lỗi. Phải xét **mixed-version deployment và thứ tự cập nhật**.

## 8. Đừng quên response lỗi, metadata và enum

“Dữ liệu trao đổi” không chỉ là JSON body của `200 OK`. Một API còn gửi lỗi, headers và event:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.orders.example/problems/order-already-confirmed",
  "title": "Đơn hàng đã được xác nhận",
  "status": 409,
  "code": "ORDER_ALREADY_CONFIRMED",
  "orderId": "ord_1042"
}
```

Nếu provider đổi `code` thành `ALREADY_DONE`, loại bỏ `orderId` hoặc chuyển `409` thành `200` kèm `success=false`, consumer có thể không còn xử lý đúng.

### 8.1. Mã lỗi thường ổn định hơn câu mô tả

Với Problem Details (RFC 9457), `type` định danh loại vấn đề, `title` và `detail` là thông tin dễ đọc, `status` phản ánh HTTP status của response. Trường `code` và `orderId` trong ví dụ là **extension do API định nghĩa**, không phải field bắt buộc của RFC.

Các thay đổi nên phân loại:

| Thay đổi | Phân tích tương thích |
| --- | --- |
| Sửa chính tả `title` hoặc bản dịch `detail` | Thường an toàn **nếu** consumer không parse câu mô tả |
| Đổi `type` hoặc `code` đang được client dùng | Có thể breaking, cần alias/phiên bản/chuyển tiếp |
| Bỏ `orderId` mà consumer dùng để đối soát | Breaking với consumer ấy |
| Thêm extension field tùy chọn | Có điều kiện: consumer phải chịu unknown field |
| Đổi `409` thành `422` | Có thể breaking đối với retry/branching SDK |
| Đổi boolean `retryable` hoặc ý nghĩa của nó | Có thể gây retry sai và side effect |
| Đổi `Retry-After` thành dạng khác hoặc bỏ đi | Có thể thay hành vi tải và độ tin cậy |

### 8.2. Enum là trường hợp dễ đánh giá nhầm

Đối với **response enum**, thêm giá trị `"on_hold"` vào `status` có thể breaking nếu consumer cũ dùng exhaustive switch và không có nhánh unknown. Đối với **request enum**, thêm giá trị mà server chấp nhận thường nới tập input; nhưng client mới chỉ được gửi giá trị ấy tới **server version đã hỗ trợ**.

Đối với **xóa giá trị enum ở request**, client cũ có thể tiếp tục gửi giá trị đã bị cấm. Đối với **xóa giá trị enum ở response**, schema có thể thu hẹp, nhưng workflow đã dựa vào trạng thái đó có thể không chạy nữa.

Thiết kế SDK có nhánh fallback `UNKNOWN` giúp chịu **giá trị enum response mới** khi hợp đồng cho phép mở rộng. Nhưng không nên âm thầm biến một trạng thái thanh toán chưa biết thành `PAID` hoặc `FAILED`; fallback phải có semantics an toàn.

### 8.3. Webhook và event cũng cần contract migration

Ví dụ consumer nhận `order.confirmed` event v1:

```json
{
  "eventId": "evt_9021",
  "eventType": "order.confirmed",
  "eventVersion": 1,
  "data": {
    "orderId": "ord_1042",
    "totalAmount": 299000
  }
}
```

Nếu đổi `data.totalAmount` từ number sang object, **receiver của event cũ** có thể hỏng dù REST API được version. Cần version/schema cho **message/event riêng**, giữ event ID để dedup và xác định adapter/dual-publish nếu cần.

Việc publish hai phiên bản event có thể làm consumer xử lý cùng một business event **hai lần** nếu không có scope/event identity đúng. Không “dual publish” mà bỏ qua thiết kế dedup/idempotency.

## 9. Case xuyên suốt: nâng Order API mà client cũ vẫn chạy

**Mục tiêu thiết kế:** tách tên khách hàng, biểu diễn tiền tệ chính xác hơn và chuẩn hóa ghi chú, nhưng không làm sập ERP cũ ngay khi deploy.

### 9.1. Hợp đồng v1 đang chạy

```http
POST /v1/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 12d799bb-a2fe-4e87-a8e6-275ead2d68fb

{
  "externalOrderId": "ext-1042",
  "customerName": "Nguyễn An",
  "totalAmount": 299000,
  "currency": "VND",
  "note": "Giao sau 18 giờ"
}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_1042
Content-Type: application/json

{
  "id": "ord_1042",
  "customerName": "Nguyễn An",
  "totalAmount": 299000,
  "currency": "VND",
  "note": "Giao sau 18 giờ",
  "status": "created"
}
```

Hợp đồng v1 quy định:

- `customerName` là **string bắt buộc** cho request, phản hồi cũng phải có.
- `totalAmount` là **integer VND theo đơn vị đồng** (không dùng để lưu thập phân ngoại tệ).
- `currency` hiện chỉ hỗ trợ `VND`.
- `note` là optional trong request; response có thể `null`.
- `status` trả một trong `created`, `confirmed`, `cancelled`.

Nhóm mới muốn thêm `customer.displayName` và `total: {amount, currency}`, đồng thời bỏ `customerName`, `totalAmount` và `currency` khỏi v2.

### 9.2. Phương án sai: thay trực tiếp representation v1

```json
{
  "id": "ord_1042",
  "customer": {"displayName": "Nguyễn An"},
  "total": {"amount": "299000.00", "currency": "VND"},
  "note": "Giao sau 18 giờ",
  "status": "created"
}
```

Nếu response này được trả ngay từ `GET /v1/orders/{id}`, các client đang nhận `number totalAmount` và `string customerName` **bị phá contract**. Dù OpenAPI mới mô tả object đúng, SDK cũ chưa được tái biên dịch và deploy.

### 9.3. Giai đoạn expand ở phiên bản hỗ trợ hai kiểu client

Nếu response schema cũ cho phép extension fields và client đã được xác nhận chịu unknown fields, có thể **thêm field mới nhưng giữ field cũ**:

```json
{
  "id": "ord_1042",
  "customerName": "Nguyễn An",
  "customer": {
    "displayName": "Nguyễn An"
  },
  "totalAmount": 299000,
  "currency": "VND",
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  },
  "note": "Giao sau 18 giờ",
  "status": "created"
}
```

Điều kiện:

- **Cùng một source of truth** cho cả representation cũ/mới.
- Có kiểm thử mapping amount chính xác, không drift tiền tệ.
- Có schema/tài liệu nêu field mới optional cho client cũ.
- Client strict không chấp nhận unknown field phải được phục vụ bằng representation v1 nguyên dạng hoặc version/profile riêng.
- Field cũ không bị bỏ chỉ vì số client mới tăng nhanh.

### 9.4. Request trong giai đoạn migration

Server có thể chấp nhận **hai shape** và map vào model chuẩn nội bộ:

```mermaid
flowchart TD
    IN["POST /v1/orders hoặc /v2/orders"]
    AUTH["Authn/authz, tenant scope, size limits"]
    V1["Validate v1<br/>customerName + integer totalAmount + currency"]
    V2["Validate v2<br/>customer.displayName + total.amount + currency"]
    MAP["Map vào canonical domain model"]
    BIZ["Business validation, transaction, idempotency"]
    R1["Serialize response v1"]
    R2["Serialize response v2"]
    IN --> AUTH
    AUTH -->|"v1 profile"| V1
    AUTH -->|"v2 profile"| V2
    V1 --> MAP
    V2 --> MAP
    MAP --> BIZ
    BIZ --> R1
    BIZ --> R2
```

Đây là **sơ đồ kiến trúc**, không có nghĩa server phải thực thi cả serializers cho mỗi request. API chọn **đúng một version/profile** cho từng request và trả response tương ứng.

### 9.5. Hợp đồng v2 minh họa

```http
POST /v2/orders HTTP/1.1
Host: api.orders.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: 818ab3d9-79e2-4e9b-841e-65a67e6c5e38

{
  "externalOrderId": "ext-2042",
  "customer": {
    "displayName": "Nguyễn An"
  },
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  },
  "note": "Giao trong giờ hành chính"
}
```

```http
HTTP/1.1 201 Created
Location: /v2/orders/ord_2042
Content-Type: application/json

{
  "id": "ord_2042",
  "customer": {"displayName": "Nguyễn An"},
  "total": {
    "amount": "299000.00",
    "currency": "VND"
  },
  "note": "Giao trong giờ hành chính",
  "status": "created"
}
```

V2 **không mặc nhiên nhận các ràng buộc siết mới** nếu điều đó phá nghiệp vụ consumer cần được hỗ trợ. Ví dụ muốn yêu cầu note tối thiểu 10 ký tự, provider phải giải thích **vì sao**, làm gì với `note=null`/missing của v1 và bảo đảm migration v2 được chuẩn bị. Ràng buộc version mới không nên được áp ngầm lên v1 khi cả hai còn được hỗ trợ.

### 9.6. Hai version cùng ghi một đơn hàng

Trong giai đoạn chuyển đổi:

- V1 và v2 đều map về **canonical domain model**, không lưu hai bản business object độc lập.
- Business uniqueness như `(tenantId, externalOrderId)` vẫn phải được enforce xuyên phiên bản khi nghiệp vụ yêu cầu.
- `Idempotency-Key` cần namespace/operation semantics rõ: **retry cùng logical operation không được tạo trùng** chỉ vì URL được đổi từ `/v1` sang `/v2`.
- Nếu cross-version replay không được hỗ trợ, công bố rằng client phải giữ **cùng version của request ban đầu** và có business lookup/reconciliation khi di trú.
- Response bản cũ giữ nguyên ý nghĩa số và enum, bản mới dùng projection mới.

Không chạy “dual write” hai database riêng rồi giả định tự nhất quán; cần transaction/outbox/reconciliation theo kiến trúc thực.

## 10. Expand → migrate → contract: quy trình giảm rủi ro

Quy trình thường có ba giai đoạn, nhưng cần thêm **quan sát và điểm dừng rollback**:

### 10.1. Expand

Provider chuẩn bị khả năng chấp nhận hoặc phát **cả shape cũ và mới** trong đúng profile đã hỗ trợ:

- Bổ sung field mới **mà chưa xóa field cũ**, nếu điều đó tương thích với consumer hoặc dùng version-specific response.
- Server chấp nhận request cũ; endpoint v2 có thể bắt đầu nhận request mới.
- Tạo adapter v1↔domain và v2↔domain, tránh đưa logic v2 lẫn vào code v1.
- Bổ sung CI schema diff, contract tests, telemetry sử dụng version/field.
- Đặt marker `deprecated` và tài liệu migration, không chỉ viết release note chung.

### 10.2. Migrate

- Nâng SDK/client theo từng nhóm đã nhận diện.
- Consumer đọc field mới, có fallback **đúng semantics**, không fallback tùy tiện.
- Theo dõi client nào còn yêu cầu response v1; với response field cụ thể, chỉ traffic log **không chứng minh** consumer không đọc field cũ.
- Đối chiếu giá trị cũ/mới để tìm mapping drift.
- Với input đã đổi shape, kiểm reject rate, mismatch rate, data correctness và side effect trùng.
- Giữ khả năng rollback mà không làm hỏng dữ liệu đã được v2 ghi.

### 10.3. Contract

Sau khi các điều kiện kết thúc được đáp ứng:

- Ngừng hỗ trợ field cũ **ở version/profile đã công bố end-of-support**; không làm mất dữ liệu v1 khi v1 vẫn hỗ trợ.
- Có thể xóa adapter cũ sau khi không còn consumer, message lịch sử và retry cần đọc.
- Cập nhật tài liệu/changelog, code generation và contract tests.
- Loại bỏ feature flag/dual-write sau khi có chứng cứ.

```mermaid
flowchart LR
    E["EXPAND<br/>schema + adapters hỗ trợ cũ/mới"]
    M["MIGRATE<br/>client rollout + quan sát + đối soát"]
    G{"Đủ điều kiện<br/>chấm dứt hỗ trợ?"}
    C["CONTRACT<br/>bỏ field/adapter cũ ở version mới"]
    H["Giữ hỗ trợ<br/>điều tra và thông báo"]
    E --> M --> G
    G -->|"Có"| C
    G -->|"Chưa"| H --> M
```

### 10.4. Điều kiện chấm dứt phải dựa trên bằng chứng

| Kiểm tra | Tiêu chí ví dụ |
| --- | --- |
| Consumer inventory | Có danh sách client owner, SDK versions và kênh liên hệ |
| Traffic version | Không còn request v1 trong thời gian quan sát phù hợp, **nếu đủ để kết luận** |
| Field usage | Consumer xác nhận đã bỏ field; contract tests của client mới chạy |
| Data conversion | Old/new values đối chiếu qua bộ mẫu đa dạng, không mất precision |
| Backfill/history | Dữ liệu cũ đã migrate hoặc adapter đọc được |
| Pending workflows | Không còn job/retry/event lịch sử cần shape cũ |
| Change communication | Có mốc thông báo, lộ trình và hướng dẫn rollback |
| Security | Không duy trì field nhạy cảm lâu hơn nhu cầu được phê duyệt |

**Không thể quan sát mọi field được client đọc chỉ từ request logs**. Provider có thể biết client gọi `GET /orders` nhưng không biết nó lấy `customerName` hay không. Consumer-driven contracts và xác nhận của các bên tích hợp giúp lấp khoảng trống này.

## 11. Versioning khi không thể giữ hai schema trong một representation

Khi thay đổi phá vỡ hợp đồng đã công bố, provider cần tách phiên bản hoặc profile để consumer cũ và mới không bị ép dùng cùng representation.

### 11.1. Những cách thể hiện version

| Cách | Ví dụ | Điểm cần quyết định |
| --- | --- | --- |
| URL path | `/v1/orders` và `/v2/orders` | Rõ trên URL; route và cache/docs phải hỗ trợ hai version |
| Media type | `Accept: application/vnd.example.order-v2+json` | Content negotiation và cache `Vary: Accept` |
| Version header riêng | `Api-Version: 2026-11-27` | Gateway, cache và SDK phải truyền chính xác |
| API theo release date | `2026-11-27` | Cần tài liệu version selection và sunset |
| Separate endpoint/resource | `/orders` vs `/order-views` | Có thể phù hợp khi đổi hẳn mô hình, không chỉ field name |

Không có cách nào tự bảo đảm backward compatibility. **Version là ranh giới contract được công bố**, còn backend có thể dùng chung code/domain model. Nếu version trong header quyết định representation, phải xem xét cache keys, `Vary`, observability và quyền.

### 11.2. SemVer không thay phép thử consumer

Một API dùng “major version” khi breaking change là một **quy ước tốt có thể áp dụng**, không phải luật HTTP. Một schema diff tool có thể gắn nhãn “major” cho việc bỏ required field, nhưng không biết:

- Đơn vị amount bị đổi mà JSON type vẫn `number`.
- Field cũ chỉ được phép trả cho một nhóm quyền.
- Client có dùng giá trị enum cũ để kích hoạt workflow không.
- Bảng dữ liệu cũ còn record vi phạm constraint mới.

Versioning cần kết hợp **semantic review, consumer contracts và real deployment**.

### 11.3. Không nhầm version API với version persistence

Một database có thể migrate `customer_name` thành hai cột khác nhưng endpoint v1 vẫn có thể map và trả `customerName` đúng như trước. Ngược lại, dữ liệu database giữ nguyên không có nghĩa API response được phép đổi tên field.

Tách **internal schema evolution** khỏi **external API contract** giúp provider cải tiến storage mà không bắt mọi đối tác nâng cấp đồng thời.

### 11.4. Deprecation, Sunset và thông báo

Provider có thể công bố lộ trình:

```text
T0:  Công bố field customerName deprecated; hỗ trợ customer.displayName.
T1:  SDK mới và endpoint v2 có mặt; bắt đầu migration.
T2:  Theo dõi mức sử dụng, đối soát, contact client còn phụ thuộc.
T3:  Công bố thời điểm ngừng hỗ trợ v1 và hướng dẫn nâng cấp.
T4:  Ngừng v1 sau khi chính sách hỗ trợ/ngoại lệ được giải quyết.
```

HTTP có các cơ chế header có thể hỗ trợ thông báo deprecation/sunset, nhưng client sẽ không tự di trú chỉ vì server gửi header. Nếu dùng, cần triển khai theo semantics/format của đặc tả tương ứng và **không thay thế** tài liệu, email/portal thông báo, hỗ trợ SDK và theo dõi consumer.

### 11.5. Mixed-version deployment là một trạng thái bình thường

Trong triển khai rolling/canary, một phần server hoặc client có thể chạy version cũ:

```text
Client v1 -> Server v1 hoặc v2
Client v2 -> Server v1 hoặc v2
```

Ma trận bốn kết hợp phải được đánh giá. Nếu server v1 chưa nhận field mới, không bật client gửi field mới tới mọi server trước khi server fleet đã hỗ trợ. Nếu phản hồi mới được phát trước khi client fleet đã cập nhật, các thiết bị offline lâu ngày có thể bị hỏng.

## 12. OpenAPI/JSON Schema: ví dụ before–after có thể kiểm tra

### 12.1. Schema request v1

```yaml
OrderCreateV1:
  type: object
  required:
    - externalOrderId
    - customerName
    - totalAmount
    - currency
  properties:
    externalOrderId:
      type: string
      maxLength: 64
    customerName:
      type: string
      minLength: 1
      maxLength: 200
    totalAmount:
      type: integer
      minimum: 0
      description: Số tiền nguyên theo đơn vị đồng VND
    currency:
      type: string
      enum: [VND]
    note:
      type: [string, "null"]
      maxLength: 500
  additionalProperties: false
```

### 12.2. Schema request v2

```yaml
OrderCreateV2:
  type: object
  required:
    - externalOrderId
    - customer
    - total
  properties:
    externalOrderId:
      type: string
      maxLength: 64
    customer:
      type: object
      required: [displayName]
      properties:
        displayName:
          type: string
          minLength: 1
          maxLength: 200
      additionalProperties: false
    total:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^[0-9]+(\.[0-9]{1,2})?$'
          description: Decimal string không âm; quy tắc scale rõ theo currency
        currency:
          type: string
          enum: [VND]
      additionalProperties: false
    note:
      type: [string, "null"]
      maxLength: 500
  additionalProperties: false
```

Hai schema trên **không thay thế cho nhau**. V2 dùng type/shape khác, nên cần version/adapter. Lưu ý ví dụ **chưa siết** `note` để chứng minh **việc đổi shape không bắt buộc kéo theo siết validation**. Nếu muốn siết, thực hiện quyết định riêng với đánh giá migration và dữ liệu lịch sử.

### 12.3. Schema response v1 giữ nguyên khi v1 còn hỗ trợ

```yaml
OrderResponseV1:
  type: object
  required: [id, customerName, totalAmount, currency, status]
  properties:
    id: {type: string}
    customerName: {type: string}
    totalAmount: {type: integer}
    currency: {type: string, enum: [VND]}
    note: {type: [string, "null"]}
    status: {type: string, enum: [created, confirmed, cancelled]}
  additionalProperties: false
```

Vì `additionalProperties: false`, việc thêm `customer` vào chính response v1 **có thể phá client tuân schema strict**. Trong ví dụ, cách an toàn là **trả representation v1 đúng schema v1** cho consumer v1; response v2 chỉ trả ở endpoint/profile v2. Đây là lý do không luôn dùng kỹ thuật “trả cả field cũ và mới” trên một endpoint đã công bố closed schema.

### 12.4. Schema response v2

```yaml
OrderResponseV2:
  type: object
  required: [id, customer, total, status]
  properties:
    id: {type: string}
    customer:
      type: object
      required: [displayName]
      properties:
        displayName: {type: string}
    total:
      type: object
      required: [amount, currency]
      properties:
        amount: {type: string}
        currency: {type: string, enum: [VND]}
    note: {type: [string, "null"]}
    status: {type: string, enum: [created, confirmed, cancelled]}
```

Các snippet là **fragment OpenAPI 3.1/JSON Schema** để so sánh, chưa phải file OpenAPI hoàn chỉnh có `openapi/info/paths/securitySchemes` và mọi metadata. Server phải validate **runtime** và test mapping; chỉ viết schema không làm adapter hoạt động đúng.

### 12.5. Schema diff có thể và không thể làm gì?

Diff tự động thường có thể phát hiện:

- Required field bị xóa hoặc thêm.
- Property đổi kiểu, `enum` bị thay, min/max/pattern bị siết.
- Path/method/response code bị bỏ.
- Media type, parameter hoặc security requirement thay đổi.

Nhưng diff không chứng minh:

- Hai field alias có cùng nghĩa.
- Dữ liệu lịch sử convert không mất số/currency.
- Business validation và authorization giữ nguyên.
- Dịch vụ phụ trợ vẫn nhận event schema cũ.
- Các consumer đang chạy đã thực sự nâng cấp.

**Diff là tín hiệu sớm để review, không phải giấy chứng nhận compatible.**

## 13. Adapter và chuyển đổi dữ liệu: bảo toàn ý nghĩa, không chỉ ép kiểu

Trong hai phiên bản, nên chọn một **mô hình nghiệp vụ chuẩn** để tránh hai nhánh code có hai logic xử lý đơn hàng khác nhau.

```text
            Contract v1           Contract v2
                |                      |
         validate + map v1      validate + map v2
                |                      |
                +------ Canonical order model ------+
                               |
                        Business service
                               |
                    Persist / authorize / events
                               |
                  +------------+------------+
                  |                         |
             serialize v1             serialize v2
```

### 13.1. Pseudocode TypeScript minh họa adapter

```typescript
type OrderV1 = {
  externalOrderId: string;
  customerName: string;
  totalAmount: number; // integer đồng VND, chỉ khi bảo đảm safe integer
  currency: "VND";
  note?: string | null;
};

type OrderV2 = {
  externalOrderId: string;
  customer: { displayName: string };
  total: { amount: string; currency: "VND" };
  note?: string | null;
};

type CanonicalOrder = {
  externalOrderId: string;
  billingDisplayName: string;
  amountMinorUnits: bigint;
  currency: "VND";
  note: string | null;
};

function fromV1(input: OrderV1): CanonicalOrder {
  if (!Number.isSafeInteger(input.totalAmount) || input.totalAmount < 0) {
    throw new Error("INVALID_TOTAL_AMOUNT");
  }
  return {
    externalOrderId: input.externalOrderId,
    billingDisplayName: input.customerName,
    amountMinorUnits: BigInt(input.totalAmount),
    currency: input.currency,
    note: input.note ?? null
  };
}

function fromV2(input: OrderV2): CanonicalOrder {
  // Ví dụ: VND sử dụng số nguyên đồng. Chỉ nhận decimal .00,
  // không dùng Number(input.total.amount) để làm tròn âm thầm.
  if (!/^(0|[1-9][0-9]*)(\.00)?$/.test(input.total.amount)) {
    throw new Error("INVALID_TOTAL_AMOUNT");
  }
  const whole = input.total.amount.split(".")[0];
  return {
    externalOrderId: input.externalOrderId,
    billingDisplayName: input.customer.displayName,
    amountMinorUnits: BigInt(whole),
    currency: input.total.currency,
    note: input.note ?? null
  };
}
```

Đây là **đoạn học thuật**, không phải validation đầy đủ. Trước khi gọi adapter vẫn phải kiểm schema, xác thực caller, tenant, quyền, độ dài input và giới hạn số tiền phù hợp nghiệp vụ; khi trả v1 phải kiểm số tiền có thể biểu diễn theo **integer range của v1**. Mô hình dùng `bigint` để tránh sai số ở domain, nhưng JSON serializer **không tự stringify BigInt** trong JavaScript: cần chuyển sang representation v1/v2 đã định nghĩa trước khi gửi HTTP.

### 13.2. Không tự làm tròn dữ liệu khi migrate

Nếu v2 nhận `"299000.50"` VND mà nghiệp vụ chỉ hỗ trợ số nguyên đồng, adapter ví dụ **từ chối**. Nếu tự làm tròn thành 299001, chuyển sang v1 rồi lại lấy lại v2, dữ liệu **không còn giữ nguyên ý nghĩa**. Với currency có minor units khác, phải có quy tắc cụ thể theo currency; không ép mọi đồng tiền vào một regex cố định rồi tuyên bố tương thích đa tiền tệ.

### 13.3. Data backfill và schema migration

Nếu storage cũ chỉ có `customer_name`, version v2 có thể đọc từ đó qua adapter mà không cần backfill ngay. Nhưng khi cần thêm cấu trúc customer mới:

- **Expand database schema** trước khi app mới ghi dữ liệu mới.
- Backfill theo batch có checkpoint, idempotency và audit; không khóa hệ thống vô hạn.
- Ghi đồng bộ hoặc dùng nguồn canonical để giữ old/new projection nhất quán.
- Đọc đối chiếu các bản ghi đã chuyển, gồm null/Unicode/amount lớn.
- Chỉ drop cột cũ khi không còn reader/job/event lịch sử phụ thuộc.

**External API change và database schema migration là hai lịch trình khác nhau**; phối hợp thứ tự để tránh downtime, nhưng không lộ tên cột database thành hợp đồng công khai.

## 14. Biên giới validation: đừng áp rule v2 lên client v1

Mỗi version nên có **schema và error mapping tương ứng**:

```mermaid
sequenceDiagram
    autonumber
    participant C1 as Client v1
    participant C2 as Client v2
    participant A as API version router
    participant V1 as v1 validator/adapter
    participant V2 as v2 validator/adapter
    participant D as Domain service
    C1->>A: POST /v1/orders
    A->>V1: Validate v1 input
    V1->>D: Canonical order
    D-->>V1: Outcome
    V1-->>C1: Serialize v1 response
    C2->>A: POST /v2/orders
    A->>V2: Validate v2 input
    V2->>D: Canonical order
    D-->>V2: Outcome
    V2-->>C2: Serialize v2 response
```

### 14.1. Validation order hợp lý

1. Parse media type/request body đúng giới hạn.
2. Authenticate/authorize trong scope đã được xác minh.
3. Chọn **version/profile** dựa trên route/header/media type hợp lệ.
4. Validate cấu trúc theo schema version đã chọn.
5. Chuẩn hóa kiểu với adapter **không mất semantics**.
6. Apply business rules áp dụng cho operation/caller, có cân nhắc contract version.
7. Thực thi idempotency/concurrency/transaction đúng scope.
8. Serialize response theo **cùng version đã chọn** và quyền hiện tại.

Thứ tự chi tiết của authentication, parsing và routing có thể thay đổi theo gateway/framework; điểm thiết yếu là **không chọn policy theo một field do caller tự khai mà không kiểm tra**, và không lẫn validation v2 với v1.

### 14.2. Cách xử lý unknown field cần được công bố

Nếu API **đóng schema** với `additionalProperties: false`, client gửi field ngoài danh mục có thể bị reject. Điều này bảo vệ việc typo input bị lặng lẽ bỏ qua nhưng làm additive evolution khó hơn.

Nếu API **mở schema**, nó có thể bỏ qua field chưa biết hoặc giữ extension ở nơi được định nghĩa. Nhưng **không được bỏ qua các field có ảnh hưởng đến side effect khi consumer tưởng đã được xử lý**. Ví dụ `"sendEmail": false` bị server bỏ qua rồi vẫn gửi email là lỗi semantic nguy hiểm.

Nên:

- Dùng allowlist cho field điều khiển nghiệp vụ/bảo mật.
- Phân biệt **unknown extension** với **known-but-deprecated** field.
- Không đánh đồng “JSON parser bỏ qua” với “server có bảo đảm tương thích”.
- Với event, receiver có thể bỏ qua extension không hiểu nhưng vẫn phải validate envelope và các field quyết định hành động.

### 14.3. Mismatch giữa OpenAPI và runtime là một lỗi contract

Nếu schema v1 nêu `note maxLength=500` nhưng server mới đột nhiên từ chối note dài hơn 100, contract **đã bị siết tại runtime** dù OpenAPI không đổi. Một API diff chỉ so file OpenAPI sẽ không phát hiện.

Cần contract tests gửi **giá trị biên hợp lệ theo v1** tới provider đang chạy, không chỉ validate tài liệu. Tương tự, nếu server trả object mới trong field mà schema vẫn ghi number, response validation phải phát hiện.

## 15. Ma trận phân loại tương thích để review thay đổi

Đối với một API v1 đang phục vụ client cũ:

| Thay đổi | Request compatibility | Response compatibility | Lưu ý |
| --- | --- | --- | --- |
| Thêm field **optional** vào request schema, server vẫn nhận input cũ | Thường được | Không áp dụng trực tiếp | Không đòi client cũ gửi ngay |
| Thêm field **required** vào request | **Breaking** | Không áp dụng | Request cũ thiếu field |
| Bỏ required field khỏi request schema | Có thể nới input nếu server vẫn giữ semantics | Không áp dụng | Bỏ validation khác với bỏ **hành vi** của field |
| Bỏ field request đang dùng, server reject nó | **Breaking** | Không áp dụng | Client cũ tiếp tục gửi |
| Bỏ field request nhưng server ignore | Có thể chấp nhận về syntax | Không áp dụng | Có thể breaking về side effect |
| Đổi tên request và chỉ nhận tên mới | **Breaking** | Không áp dụng | Cần alias/adapter hoặc v2 |
| Đổi type request | **Thường breaking** | Không áp dụng | Cần converter có semantics |
| Siết min/max/pattern/enum request | **Breaking** khi loại giá trị cũ | Không áp dụng | Phải đo dữ liệu gửi thực |
| Nới min/max/enum request | Thường tương thích với client cũ | Không áp dụng | Client mới chưa nên gửi tới server cũ |
| Thêm field optional vào response | Không áp dụng | **Có điều kiện** | Strict parser/closed schema có thể reject |
| Thêm field required vào response | Không áp dụng | Có điều kiện | Output có field mới; client cũ có thể không biết |
| Bỏ required field response | Không áp dụng | **Breaking** | Client cũ được hứa luôn có |
| Bỏ optional field response | Không áp dụng | Có thể đúng cấu trúc | Vẫn cần xem consumer thực tế |
| Đổi tên response field | Không áp dụng | **Thường breaking** | Cần giữ field cũ hoặc v2 |
| Đổi type response field | Không áp dụng | **Thường breaking** | Không nên tự trả union cho parser cũ |
| Siết tập giá trị response | Không áp dụng | Có thể đúng cấu trúc | Cần kiểm nghĩa và workflow |
| Nới tập giá trị response/enum | Không áp dụng | Có thể breaking | Consumer phải có fallback an toàn |
| Đổi ý nghĩa field nhưng giữ type | Có thể breaking | Có thể breaking | Schema diff khó nhận ra |

**Một thay đổi có thể thuộc nhiều dòng.** Chẳng hạn đổi `totalAmount` sang `total.amount` vừa **rename, đổi type, đổi cấu trúc và đổi representation precision**.

## 16. CI và consumer-driven contract tests

### 16.1. Bốn lớp kiểm tra bổ sung nhau

| Lớp | Cách kiểm tra | Điều nó không tự chứng minh |
| --- | --- | --- |
| **Schema diff** | So `OpenAPI` cũ/mới và phân loại thay đổi | Semantics nghiệp vụ, runtime thực tế |
| **Provider contract tests** | Gửi request biên, validate response thực | Client cụ thể có đọc field nào |
| **Consumer-driven contracts** | Consumer mô tả phần contract họ cần; provider xác nhận | Mọi consumer đều được biết hoặc luôn cập nhật |
| **End-to-end migration tests** | Chạy SDK cũ/mới, dữ liệu cũ/mới, thử mixed versions | Hành vi ngoài môi trường/tải chưa được đại diện |

### 16.2. Bộ kiểm thử v1 → v2 cần chứng minh gì?

Với một SDK v1 còn được hỗ trợ:

- Vẫn gửi được request v1 không có field mới.
- Provider vẫn trả `customerName` **string** và `totalAmount` **integer VND**.
- `note=null`/missing được xử lý theo **đúng quy tắc v1**.
- Các giá trị `status` mà v1 đã hỗ trợ vẫn có semantics tương ứng.
- Response lỗi giữ `status/type/code` ổn định hoặc có alias/đường migration.
- Dữ liệu không bị mất precision hay lộ sai tenant.

Với SDK v2:

- Gửi `customer.displayName` và `total.amount` theo schema.
- Không trông chờ field v1 nếu v2 không có.
- Giá trị amount không hợp lệ nhận lỗi validation **ổn định**.
- Nếu chọn cùng business reference, dedup/idempotency không bị phá vì có hai version.
- Kết quả domain sau map v1/v2 **tương đương** trên tập giá trị hai version cùng biểu diễn được.

### 16.3. Kiểm thử tương đương theo nghiệp vụ

Ví dụ cùng đơn hàng theo hai shape:

```text
v1: totalAmount=299000, currency=VND
v2: total.amount="299000.00", currency=VND
expected canonical amount = 299000 đồng VND
```

Test không chỉ so hai JSON string; kiểm **canonical amount, order ID, business action, output của serializer** và trường hợp lỗi.

Không thử `v2 amount="299000.50"` rồi “mong v1 trả 299001” trừ khi có rounding policy được công bố. Một migration có thể **từ chối** những giá trị không biểu diễn được trong model cũ.

### 16.4. Test không chỉ với ví dụ “đẹp”

Các input cần đưa vào:

- Field missing, `null`, empty string, whitespace-only.
- Unicode tiếng Việt, emoji, chữ có dấu, escaping.
- Số lớn ở biên safe integer và precision decimal.
- Enum chưa biết, tên field sai chính tả.
- Length đúng bằng min/max, ngay dưới/trên ranh giới.
- Timezone/offset khác nhau nhưng cùng instant.
- Hai alias hiện diện cùng giá trị, khác giá trị.
- Client strict unknown fields và client tolerant reader.
- Tenant không có quyền, ID đoán được, consumer cũ đi qua proxy/cache.

## 17. Rollout an toàn: telemetry, canary và rollback

### 17.1. Trước deploy

1. Ghi rõ **contract version đang được hỗ trợ** và các bên phụ thuộc.
2. Tạo schema diff/consumer contracts/behavior tests trong CI.
3. Đảm bảo storage hỗ trợ cả payload cũ/mới và dữ liệu lịch sử.
4. Có kế hoạch rollback schema/routing **không làm mất dữ liệu v2 đã ghi**.
5. Chuẩn bị tài liệu, ví dụ migration và owner của từng consumer trọng yếu.

### 17.2. Khi canary

Phân phối có kiểm soát và quan sát:

- Tỷ lệ `400`/`409`/`422` theo version, operation và **error code**.
- Trường request v1 còn được gửi, theo **số lượng/shape**, không log full payload nhạy cảm.
- Tỷ lệ mapping old→new thất bại hoặc round-trip không tương đương.
- Client SDK version khi có metadata đáng tin; lưu ý header SDK tự khai không thay authentication.
- Mức dùng endpoint `/v1`/`/v2` và các job/event còn chạy theo schema cũ.
- Hiệu năng serialize, kích thước response và query latency khi tạm trả hai trường.
- Lỗi cache/ETag khi phục vụ nhiều representation.

**Không dùng raw PII, access token hoặc order body làm metric label.** Nên dùng operation ID, version, code, caller group đã được phép và phép đếm tổng hợp.

### 17.3. Khi phát hiện breaking impact

- **Dừng tăng canary** hoặc rollback về schema/serializer vẫn tương thích.
- Không xóa/migrate dữ liệu v2 đã ghi theo cách làm old readers crash sau rollback.
- Có adapter tạm thời để restore field cũ với đúng semantics khi có thể.
- Thông báo consumer chịu ảnh hưởng và mã lỗi/triệu chứng cụ thể.
- Mở regression test để lỗi không tái diễn.

Một rollback không phải lúc nào cũng chỉ là deploy lại binary cũ. Nếu dữ liệu mới không còn được code cũ đọc được, phải có **forward/backward-compatible storage migration** hoặc đường rollback được thử nghiệm.

## 18. Bảo mật, quyền và lý do thay đổi hợp đồng

### 18.1. Xóa field nhạy cảm có thể là bắt buộc

Nếu provider nhận ra `customerName` bị trả cho caller không có quyền, việc duy trì field để “không breaking” có thể duy trì rò dữ liệu. Cần sửa kiểm tra object/field-level authorization, giảm dữ liệu trả, thông báo thay đổi và đánh giá khách hàng bị ảnh hưởng.

**Không coi compatibility là lý do để tiếp tục phát dữ liệu ngoài quyền.** Nhưng vẫn phải **đặt tên rõ đây là thay đổi có tác động** và có kế hoạch phục hồi workflow đúng quyền.

### 18.2. Siết validation vì bảo mật

Một API từng nhận URL tùy ý và nay chỉ cho phép URL HTTPS từ nguồn đã phê duyệt. Đó là **siết request input có chủ ý** để ngăn SSRF. Việc một request cũ bị chặn có thể là **hành vi bảo mật đúng**, nhưng với đối tác hợp lệ dùng URL cũ cần migration path hoặc connector riêng.

Tương tự, siết độ dài string, giới hạn nesting, max items hoặc tắt unknown executable fields có thể cần thiết để chống DoS/injection. Phải:

- Tách giá trị không còn an toàn khỏi trường hợp hợp lệ cần hỗ trợ.
- Công bố lỗi `400`/`413`/`422` theo policy và code ổn định.
- Không trả thông tin nội bộ nhạy cảm trong detail lỗi.
- Kiểm thử client cũ để tránh phá hơn mức cần thiết.

### 18.3. Alias và dual representation tăng bề mặt tấn công

Nhận cả `customerName` và `customer.displayName` có thể tạo **parameter pollution** nếu hai field mâu thuẫn. Điều đó cần quy tắc conflict rõ, không để lớp authz đọc tên cũ còn lớp business logic đọc tên mới.

Nếu có hai representation số tiền, phải tránh việc validator kiểm `totalAmount` nhưng transaction dùng `total.amount` chưa kiểm; nếu có hai tenant fields, **chỉ tin tenant scope đã xác thực**. Migration code có thể chứa bug bảo mật dù schema mới trông sạch.

## 19. Các quyết định thiết kế thường bị bỏ sót

### 19.1. Thêm field mới vào response có thực sự non-breaking?

Với consumer bỏ qua unknown fields và schema mở, thêm optional field thường phù hợp. Nhưng nếu client dùng deserializer strict, hash toàn body, cache raw response hoặc kiểm chữ ký trên nội dung, thay đổi representation có thể làm hỏng tích hợp. **Chỉ gọi non-breaking sau khi có điều khoản tolerance hoặc kiểm chứng consumer cụ thể**.

### 19.2. Tên field thay nhưng ID/ETag không thay?

Nếu `GET` response thay shape, ETag/cache key phải phản ánh representation/version đúng semantics. Không phục vụ v1 cached JSON cho v2 request chỉ vì resource ID giống nhau. Với version qua `Accept`, cache có thể cần `Vary: Accept`; với URL version, URI khác thường giúp tách representation nhưng quyền vẫn phải kiểm.

### 19.3. Event schema cũ trong queue

Khi consumer mới deploy, queue vẫn có message v1 đã tồn tại nhiều ngày. Nếu consumer mới chỉ đọc v2, nó có thể không xử lý được message cũ. Cần giữ deserializer/adapter v1 cho tới khi hàng đợi, DLQ và replay window đã kết thúc, hoặc migrate message theo quy tắc có idempotency.

### 19.4. Field đổi kiểu ở request nhưng stored idempotency fingerprint còn phiên bản cũ

Một client gửi `POST /v1/orders` với key `K` rồi timeout. Trong lúc retry, nó nâng SDK và gửi `POST /v2/orders` cùng business data nhưng shape khác. Nếu fingerprint dựa trên raw JSON, server thấy mismatch; nếu namespace theo route, nó có thể tạo job/order thứ hai.

Một contract an toàn có thể yêu cầu **retry cùng version/key/payload đã gửi ban đầu** cho đến khi có outcome, rồi mới nâng cấp. Nếu provider hỗ trợ cross-version retry, phải có **canonical fingerprint và operation identity** có phiên bản, uniqueness và reconciliation rõ; không mặc định có sẵn.

### 19.5. Siết pattern trong schema có luôn là bug fix?

Nếu contract cũ công bố pattern `^[A-Z0-9-]+$` nhưng runtime từng chấp nhận chữ thường, sửa runtime theo spec là **phù hợp tài liệu**. Tuy nhiên, có thể đã có client phụ thuộc vào hành vi nới lỏng. Provider nên thông báo, đo request thực, triển khai cảnh báo hoặc grace period khi không gây rủi ro, và bảo đảm lỗi không làm mất dữ liệu âm thầm.

### 19.6. Thêm `required` ở response có an toàn hơn ở request?

Một provider trước đây có response optional field, giờ luôn trả giá trị non-null có thể **thu hẹp tập response được phép** và tương thích về cấu trúc. Nhưng thêm field **không có trong schema closed v1** và bắt nó required trong schema mới có thể làm strict client fail. Lại phải xét dữ liệu và consumer thực, không phân loại bằng từ `required` đứng một mình.

## 20. Ma trận kiểm thử hợp đồng khi thay đổi field

Kiểm thử trong môi trường được phép với **schema v1 và v2 được cố định, SDK hoặc contract fixture đại diện, dữ liệu biên và kiểm tra side effect thực**. Các ID bên dưới là một bộ gợi ý dành cho bài học, không phải một framework test tự động đã được chạy.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| EVOL-01 | Client v1 gửi request v1 không chứa field mới | Endpoint v1 còn hỗ trợ vẫn chấp nhận nếu request hợp lệ theo v1 |
| EVOL-02 | Response v1 sau khi server triển khai v2 | Vẫn giữ `customerName` string và `totalAmount` integer theo schema v1 |
| EVOL-03 | Provider bỏ required response `customerName` ngay trên v1 | Contract test phát hiện breaking change |
| EVOL-04 | Provider bỏ optional response `note` | Schema có thể cho phép; consumer-driven test vẫn kiểm nghĩa thực tế |
| EVOL-05 | Response v1 closed schema nhận thêm `customer` | Strict deserializer/schema test phát hiện field không được phép |
| EVOL-06 | Response v1 open schema nhận optional field mới | Consumer chịu unknown field không hỏng theo policy |
| EVOL-07 | Client v1 gửi request `note` trước đây có tác dụng | Server không lặng lẽ ignore và làm mất chỉ dẫn giao hàng |
| EVOL-08 | Server mới chỉ nhận `customer` mà v1 gửi `customerName` | Test phát hiện request từng hợp lệ bị reject |
| EVOL-09 | Giai đoạn alias nhận chỉ `customerName` | Adapter tạo canonical value đúng |
| EVOL-10 | Giai đoạn alias nhận chỉ `customer.displayName` | Adapter tạo cùng canonical value theo semantics |
| EVOL-11 | Request có cả alias và giá trị bằng nhau | Theo policy chấp nhận hoặc từ chối rõ, không mapping không ổn định |
| EVOL-12 | Request có hai alias nhưng giá trị khác | Trả code `CONFLICTING_CUSTOMER_FIELDS`, không tạo side effect |
| EVOL-13 | `totalAmount` từ number sang object trên v1 | Contract test phát hiện type mismatch |
| EVOL-14 | v2 dùng `total.amount` decimal string | SDK v2 parse không mất precision |
| EVOL-15 | VND v2 amount `"299000.00"` | Canonical value đúng 299000 đồng nếu policy chấp nhận |
| EVOL-16 | VND v2 amount `"299000.50"` | Reject theo policy v2 minh họa; không âm thầm làm tròn |
| EVOL-17 | v1 amount vượt `Number.MAX_SAFE_INTEGER` của client tương ứng | Không ép số sai precision rồi chấp nhận |
| EVOL-18 | External ID `"001042"` | Không biến thành number `1042` |
| EVOL-19 | Timestamp instant có offset khác nhau | Chuyển đổi đúng instant; không đổi ngày lịch ngoài semantics |
| EVOL-20 | Client v1 gửi `note` rỗng khi old minLength=0 | Nếu v1 còn hỗ trợ, không áp minLength=10 của v2 lên v1 |
| EVOL-21 | Client v1 gửi 500 ký tự khi maxLength v1=500 | Biên hợp lệ vẫn được chấp nhận |
| EVOL-22 | Client v2 gửi 501 ký tự khi maxLength=500 | Validation v2 từ chối rõ |
| EVOL-23 | Request v1 thiếu `note` optional | Server xử lý theo v1, không bỗng bắt buộc |
| EVOL-24 | Request v1 có `note: null` | Phân biệt null với missing/empty theo v1 |
| EVOL-25 | Response v1 required `note` nullable | Vắng field không bị coi như `null` khi schema yêu cầu present |
| EVOL-26 | Siết enum request bỏ giá trị `draft` | Review phát hiện request cũ có thể bị từ chối |
| EVOL-27 | Thêm response enum `on_hold` | Consumer cũ có fallback an toàn hoặc rollout version riêng |
| EVOL-28 | Sửa `title` lỗi Problem Details | Client không parse message tiếng Việt để nhánh nghiệp vụ |
| EVOL-29 | Đổi `code` của lỗi `ORDER_ALREADY_CONFIRMED` | Contract test đánh dấu breaking nếu client phụ thuộc |
| EVOL-30 | Đổi HTTP `409` thành `200` kèm error object | Contract test phát hiện status semantics thay đổi |
| EVOL-31 | JSON Schema `default` xuất hiện nhưng runtime không chèn | Test hành vi mặc định được xác định rõ thay vì suy từ schema |
| EVOL-32 | Server v1 và v2 cùng xử lý một `externalOrderId` | Business uniqueness/idempotency ngăn tạo trùng theo domain |
| EVOL-33 | Retry sau timeout của `POST /v1/orders` | Giữ version/key/payload, không tạo order thứ hai |
| EVOL-34 | Client đổi v1→v2 giữa cùng logical retry | Có chính sách rõ về fingerprint và business reconciliation |
| EVOL-35 | Event v1 còn trong message queue khi consumer mới deploy | Consumer mới còn đọc được v1 hoặc có adapter/migration |
| EVOL-36 | Dual-publish event v1/v2 cho cùng business event | Dedup/event identity không xử lý giao dịch hai lần |
| EVOL-37 | SDK v1 đi qua canary server mới | Cùng request/response semantics như v1 đã công bố |
| EVOL-38 | SDK v2 gặp old server trong rolling deploy | Không gửi shape mới tới server chưa hỗ trợ; routing/rollout bảo vệ |
| EVOL-39 | API v1 response đổi nhưng ETag/cache validator không đổi | Kiểm thử phát hiện variant/cached representation sai |
| EVOL-40 | Version theo `Accept` | `Vary: Accept` và representation caching đúng |
| EVOL-41 | Response có PII mới khi mở rộng customer object | Field-level authz và cache không lộ ngoài quyền |
| EVOL-42 | Request v2 gửi hai field amount có nghĩa mâu thuẫn qua alias | Canonical mapping reject conflict, không “chọn đại” |
| EVOL-43 | Runtime siết maxLength dù OpenAPI v1 chưa đổi | Provider contract test trên input biên phát hiện |
| EVOL-44 | Adapter v2 dữ liệu cũ thiếu customer metadata | Dựng đúng fallback hoặc trạng thái lỗi được công bố |
| EVOL-45 | Schema migration rollback khi đã ghi dữ liệu v2 | Code rollback vẫn có đọc/khôi phục theo kế hoạch |
| EVOL-46 | Consumer cố gửi field unknown có ảnh hưởng business | Không chấp nhận rồi im lặng bỏ ý định quan trọng |
| EVOL-47 | Bỏ field nhạy cảm vì bảo mật | Authorization và migration notice được xử lý; không giữ leak |
| EVOL-48 | Thêm `required` ở request v2 | Chỉ v2 bị enforce; v1 vẫn chấp nhận shape v1 còn hỗ trợ |
| EVOL-49 | Đọc record cũ qua endpoint v2 | Converter không mất số, null semantics và unit |
| EVOL-50 | Ghi record v2 rồi đọc qua endpoint v1 còn hỗ trợ | Có representation v1 đúng hoặc lỗi giới hạn biểu diễn được công bố |
| EVOL-51 | Thay đổi JSON number thành string trong event response | Contract event consumer phát hiện mismatch |
| EVOL-52 | Đổi pattern mã đơn cho cả historical data | Backfill/compat test xác định record cũ không bị bỏ sót |
| EVOL-53 | Provider thêm field chỉ được trả cho role admin | Non-admin không thấy field nhạy cảm, kể cả qua cache |
| EVOL-54 | Khi deprecated field, traffic v1 giảm nhưng client chưa xác nhận | Không suy “zero traffic = không ai đọc field”; có acceptance owner |
| EVOL-55 | Loại v1 sau window hỗ trợ | Chỉ thực hiện theo kế hoạch/mốc công bố và policy ngoại lệ |

### 20.1. Given–When–Then: hành vi phải được quan sát, không chỉ biên dịch

```text
AC-EVOL-01: Bỏ required field response là breaking
Given SDK v1 cần customerName theo OrderResponseV1
When  provider thử trả response v1 không có customerName
Then  provider contract test hoặc consumer contract test thất bại
And   rollout cùng version v1 bị chặn

AC-EVOL-02: Rename qua version vẫn giữ client cũ
Given v1 trả customerName và v2 trả customer.displayName
When  hai client gọi phiên bản tương ứng với cùng order
Then  mỗi client nhận đúng shape được hứa
And   hai trường biểu diễn cùng nghĩa nguồn khi ánh xạ được
And   không client nào cần parse field ngoài version của họ

AC-EVOL-03: Type đổi nhưng tiền không mất precision
Given v1 biểu diễn 299000 đồng VND theo integer
And   v2 biểu diễn amount="299000.00" currency=VND
When  adapter chuyển hai request qua canonical domain model
Then  business amount bằng nhau
And   không có floating-point rounding
And   value v2 không thể biểu diễn trong v1 bị xử lý theo policy

AC-EVOL-04: Siết input không phá v1
Given v1 công bố note optional, maxLength=500
When  client v1 gửi note dài 200 ký tự
And   validator v2 có ràng buộc mới chặt hơn
Then  route v1 vẫn xử lý theo v1 trong thời gian hỗ trợ
And   không trả lỗi vì đã lấy nhầm rule v2

AC-EVOL-05: Alias mâu thuẫn phải bị phát hiện
Given request migration có customerName="Nguyễn An"
And   customer.displayName="Nguyễn Bình"
When  provider chuẩn hóa input
Then  request bị từ chối với code CONFLICTING_CUSTOMER_FIELDS
And   không có order mới được commit

AC-EVOL-06: Versioning không tạo trùng giao dịch
Given một order đã commit khi client gọi POST v1
And   response bị mất trên mạng
When  client retry logical attempt theo idempotency policy
Then  kết quả trỏ về order đã tạo
And   không có side effect tạo order thứ hai
And   thay phiên bản phải tuân policy cross-version đã công bố

AC-EVOL-07: Mixed-version rollout
Given client v1 và v2 cùng hoạt động trong thời gian migration
When  provider triển khai canary mới
Then  v1 request/response tiếp tục tuân contract v1
And   v2 request/response tuân contract v2
And   hệ thống không trộn schema/cache/tenant permissions giữa hai nhóm

AC-EVOL-08: Hủy hỗ trợ có kiểm soát
Given field cũ đã deprecated và ngày ngừng hỗ trợ được công bố
And   consumer inventory và migration tests đã được xem xét
When  provider kết thúc thời gian hỗ trợ field/v1
Then  hành vi mới khớp hợp đồng phiên bản được công bố
And   rollback, audit, dữ liệu lịch sử và consumer còn phụ thuộc được xử lý
```

Khi đánh giá, cần quan sát **schema thực, body request/response, dữ liệu persisted, error code, giao dịch phát sinh, cache behavior và quyền theo tenant**. Một test chỉ kiểm `HTTP 200` hoặc `JSON.parse` thành công **không phát hiện được sai nghĩa hoặc mất dữ liệu âm thầm**.

## 21. Bài tập tình huống và lời giải

### Tình huống A — “Bỏ required field vì frontend mới không dùng”

Nhóm backend xóa `customerName` khỏi `GET /v1/orders/{id}` vì màn hình mới chỉ hiển thị order ID.

**Lời giải:** Frontend mới không đại diện mọi consumer. Nếu `customerName` required theo v1, việc xóa là breaking. Giữ representation v1 hoặc tạo v2, kiểm inventory/consumer contracts và có thông báo migration trước khi contract v1 hết hỗ trợ.

### Tình huống B — “Đổi tên trực tiếp rồi gắn deprecated”

Team đổi `customerName` thành `customer.displayName` trong response và đánh dấu `customerName deprecated` ở OpenAPI.

**Lời giải:** Deprecated marker không trả lại field đã biến mất. Cần **giữ field cũ trong thời gian hỗ trợ** hoặc phục vụ hai version/profile; field mới phải giữ đúng ý nghĩa. Test SDK cũ, không chỉ swagger docs.

### Tình huống C — “Cùng key nhưng hai alias khác giá trị”

Client gửi `customerName="An"` và `customer.displayName="Bình"` khi migration.

**Lời giải:** Không âm thầm ưu tiên một alias vì hai layer có thể đọc hai giá trị khác nhau. Theo policy bài, reject với `CONFLICTING_CUSTOMER_FIELDS`; log mã lỗi, không log PII; không ghi đơn.

### Tình huống D — “Number thành string để giữ precision”

API muốn đổi field amount từ `299000` sang `"299000.00"` trên cùng endpoint.

**Lời giải:** Có lý do kỹ thuật hợp lý nhưng đổi JSON type vẫn breaking. Thêm field/version mới với decimal semantics rõ, adapter conversion không làm tròn, test giá trị biên. Không dựa vào việc một số client JavaScript tự cast được string thành number.

### Tình huống E — “Field optional giờ thành required”

Đối tác cũ không gửi `note`. Provider cho rằng mọi đơn hàng phải có ghi chú tối thiểu 10 ký tự.

**Lời giải:** Đây là siết request, loại request v1 từng hợp lệ. Nếu cần quy tắc mới, áp ở v2 với migration, xác định fallback/mặc định nghiệp vụ thật; không tự chèn ghi chú giả nếu làm thay đổi ý định của người mua.

### Tình huống F — “Client strict thấy field mới thì crash”

Provider thêm `customer` bên cạnh `customerName` và gọi đó là additive non-breaking, nhưng SDK cũ reject unknown field.

**Lời giải:** Cần kiểm schema cũ có closed object/strict parser không. Giữ response v1 nguyên dạng, phục vụ v2 riêng hoặc sửa SDK sau thỏa thuận. Không coi mọi additive output change đều an toàn.

### Tình huống G — “Enum mới nhưng server cũ còn chạy”

Client v2 bắt đầu gửi `status="on_hold"` khi một nửa server fleet vẫn chỉ chấp nhận `created/confirmed/cancelled`.

**Lời giải:** Thứ tự triển khai sai. Server fleet phải hỗ trợ input mới trước khi client mới gửi, hoặc version-aware routing. Trên response, client cũ cần fallback nếu hợp đồng cho phép mở rộng enum; không mặc định unknown là confirmed.

### Tình huống H — “Mặc định mới nhưng JSON Schema chỉ có default”

OpenAPI bổ sung `default: "VND"` cho currency rồi xóa validation cũ, nghĩ server tự gán VND khi field thiếu.

**Lời giải:** JSON Schema `default` không buộc validator tự điền. Cần implementation runtime rõ, test request thiếu currency và kiểm currency thực được lưu. Nếu default semantics thay, review breaking impact.

### Tình huống I — “Đổi timestamp từ giây sang mili giây”

Response vẫn là JSON number, nhưng `orderedAt` từ epoch seconds chuyển sang epoch milliseconds.

**Lời giải:** Kiểu không đổi nhưng **đơn vị đổi**, là semantic breaking change. Tạo field mới (ví dụ `orderedAtEpochMs`) hoặc dùng version, có docs timezone/unit/precision; test các giá trị cố định qua hai representation.

### Tình huống J — “Bỏ giá trị enum vì không còn tạo mới”

Provider ngừng tạo order ở `draft` và xóa `draft` khỏi schema, nhưng database vẫn còn hàng triệu order draft cũ.

**Lời giải:** Cần phân biệt **new writes** và **historical reads**. Request mới có thể được siết ở version mới, nhưng response GET có thể vẫn phải biểu diễn draft lịch sử. Không làm dữ liệu cũ biến mất hoặc chuyển sai trạng thái chỉ để thỏa schema mới.

### Tình huống K — “Diff OpenAPI xanh nhưng client vẫn hỏng”

Đội phát triển không đổi property name/type, chỉ chuyển `totalAmount` từ đồng sang nghìn đồng.

**Lời giải:** Schema diff không thấy semantic break. Cần domain examples/invariants, consumer contracts, test đối soát giá trị và review versioning. Tên và kiểu giống nhau không chứng minh cùng nghĩa.

### Tình huống L — “Dùng field v1 để duy trì rò dữ liệu”

Một field response cũ chứa tên khách hàng được phát cho role không còn được phép xem.

**Lời giải:** Ưu tiên sửa field-level authorization và privacy risk; đó có thể là breaking change có chủ ý. Công bố/đánh giá tác động, cung cấp representation thay thế đúng quyền thay vì giữ lỗ hổng để duy trì schema.

### Tình huống M — “Hai event cùng nghiệp vụ, một bản v1 một bản v2”

Receiver nhận hai webhook `order.confirmed` cùng `orderId` và thực hiện shipment hai lần.

**Lời giải:** Dual-publish cần event identity/dedup scope rõ hoặc kênh phân tách consumer theo version. Duy trì idempotency theo nghiệp vụ, không coi mỗi phiên bản event là một giao dịch khác.

### Tình huống N — “Không có traffic v1 nên xóa ngay”

Dashboard cho thấy `/v1/orders` không có request trong ba ngày; team định gỡ endpoint.

**Lời giải:** Client offline, batch monthly, webhook retry hoặc đối tác ít dùng có thể chưa xuất hiện. Cần inventory, window phù hợp SLA, thông báo, xác nhận consumer và exception policy. Traffic là một tín hiệu, không phải bằng chứng tuyệt đối.

## 22. Checklist đánh giá thay đổi breaking/non-breaking

1. **Hướng:** thay đổi nằm ở request, response, event hay callback?
2. **Nguồn sở hữu:** provider/consumer nào phát dữ liệu và ai parse nó?
3. **Contract cũ:** schema, HTTP status, error code, nullability và semantics nào đã công bố?
4. **Required/optional:** field có bắt buộc hiện diện hay chỉ có thể null?
5. **Xóa field:** consumer có dùng field không, có adapter hoặc version hỗ trợ cũ không?
6. **Đổi tên:** đường dẫn cũ/mới có cùng nghĩa không, cần alias bao lâu?
7. **Alias conflict:** nếu cả hai giá trị hiện diện và mâu thuẫn thì xử lý thế nào?
8. **Đổi kiểu:** numeric/string/object/array, decimal precision, ID và timezone có bảo toàn nghĩa?
9. **Siết ràng buộc:** min/max/length/pattern/enum/required có loại request từng hợp lệ?
10. **Output constraint:** tập output có thu hẹp/mở rộng và có làm đổi workflow consumer?
11. **Unknown fields:** closed schema/strict parser hay tolerant reader, đã kiểm chứng chưa?
12. **Enum fallback:** consumer xử lý giá trị mới không biết một cách an toàn?
13. **Default:** runtime thật có áp mặc định, hay chỉ schema có annotation?
14. **OpenAPI/runtime:** schema và validation code có khớp trên dữ liệu biên?
15. **Version boundary:** v1/v2 qua path, header hoặc media type được chọn, cache đúng profile?
16. **Schema migration:** database, data backfill và rollback đọc được cả cũ/mới?
17. **Source of truth:** dual fields/dual write có nhất quán, có kiểm drift?
18. **Idempotency:** retry, business IDs và operation scope có tránh duplicate khi đổi version?
19. **Events:** queue/webhook/DLQ/historical messages còn hỗ trợ schema cũ?
20. **Bảo mật:** field-level authz, PII, request validation và alias confusion được kiểm tra?
21. **Error contract:** status/type/code/headers của Problem Details có ổn định hoặc migration?
22. **Consumer inventory:** ai đang dùng v1, có owner và ngày nâng cấp dự kiến?
23. **Verification:** schema diff, provider tests, consumer-driven tests và mixed-version e2e có chạy?
24. **Rollout:** canary, metrics, mốc deprecation/sunset, hướng rollback và điều kiện contract được công bố?
25. **Tương thích thực chất:** có test cả kết quả nghiệp vụ, dữ liệu lịch sử và quyền, không chỉ JSON parse thành công?

## Ghi nhớ

**Xóa, đổi tên, đổi kiểu và siết ràng buộc của dữ liệu trao đổi đều có thể phá hợp đồng API đang tồn tại.** Với request, server mới cần tiếp tục chấp nhận những input cũ đã được hứa hỗ trợ; với response, consumer cũ cần tiếp tục nhận những dạng và ý nghĩa dữ liệu nó có thể hiểu. Một field optional có thể vẫn quan trọng, một thay đổi “additive” có thể phá strict parser, và một field giữ nguyên type vẫn có thể đổi nghĩa.

Thay vì sửa schema rồi yêu cầu mọi client nâng cấp cùng lúc, hãy **đánh giá từng hướng tương thích, phân tách version/profile khi cần, mở rộng trước, di trú có đo lường, rồi mới thu hẹp hợp đồng khi đủ điều kiện**. Dùng adapter và canonical domain model để bảo toàn ý nghĩa, contract tests để bắt cả lỗi cấu trúc lẫn hành vi, và thông báo deprecation/retention rõ cho consumer. Một API tiến hóa tốt không phải API không bao giờ thay đổi, mà là API **thay đổi có kiểm soát, minh bạch và không làm mất dữ liệu hoặc nhân đôi side effect ngoài ý định**.
