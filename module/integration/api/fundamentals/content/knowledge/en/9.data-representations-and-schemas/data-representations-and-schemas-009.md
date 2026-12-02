# Xử lý trường chưa biết và dữ liệu mở rộng trong hợp đồng

Một client cũ nhận JSON response có thêm trường `deliveryEstimate` mà nó chưa biết. Nó nên bỏ qua, báo lỗi, hay lưu lại? Ở chiều ngược lại, một client mới gửi trường `discountRate` mà API cũ chưa hỗ trợ. Server nên âm thầm bỏ qua hay từ chối? Hai tình huống cùng liên quan tới **trường chưa biết** (*unknown fields*), nhưng **không nhất thiết có cùng cách xử lý**. Quyết định ảnh hưởng trực tiếp tới tính đúng đắn của nghiệp vụ, bảo mật và khả năng nâng cấp từng hệ thống một cách độc lập.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**, không chỉ là URL và JSON chạy được. Bài thuộc chương **Biểu diễn dữ liệu và hợp đồng schema**. Trọng tâm là phân biệt dữ liệu không được schema nhận diện với **vùng mở rộng có chủ đích**, rồi thiết kế chính sách xử lý cho request, response và sự kiện tích hợp sao cho rõ ràng, có thể kiểm thử và tương thích khi API phát triển.

Ví dụ xuyên suốt: hệ thống bán hàng gửi yêu cầu tạo **đơn giữ hàng** tới API kho `POST /v1/reservations`. API dùng JSON và mô hình hóa `externalOrderId`, `warehouseId`, `items`; tất cả endpoint, key và mã lỗi trong bài là **ví dụ**, không phải yêu cầu bắt buộc của HTTP.

## 1. Trường chưa biết là gì? Không phải cứ mới là sai

Giả sử bản hợp đồng ban đầu công bố request:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ]
}
```

Một request khác xuất hiện:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ],
  "salesChanel": "web",
  "discountRate": 0.15
}
```

Nếu schema hiện tại **không khai báo** `salesChanel` và `discountRate`, cả hai là trường chưa biết đối với phiên bản schema đó. Nhưng chúng có thể có bản chất rất khác:

- `salesChanel` có thể là **lỗi chính tả** của `salesChannel`. Bỏ qua sẽ khiến consumer tưởng hệ thống ghi nhận kênh bán nhưng thực tế không làm.
- `discountRate` có thể là tính năng của một client mới mà server cũ **chưa hỗ trợ**. Bỏ qua sẽ khiến đơn hàng được xử lý **không có chiết khấu**, có thể dẫn tới sai lệch tài chính.
- Một trường mới trong **response** như `deliveryEstimate` có thể chỉ cung cấp thông tin bổ sung, client cũ không cần dùng vẫn thực hiện được nghiệp vụ.
- Một trường như `extensions.x-partner-campaign` có thể nằm trong **vùng mở rộng được hợp đồng cho phép**, vì thế không bị coi là lỗi dù tên cụ thể chưa được liệt kê.

**Unknown là khái niệm tương đối với schema và phiên bản mà phía nhận hiểu.** Một trường có thể được provider phiên bản mới hỗ trợ nhưng vẫn “unknown” với consumer cũ. Ngược lại, một trường có thể hiện diện trong JSON nhưng **không được phép ghi** qua endpoint cụ thể dù server có sử dụng nó ở response.

### 1.1. Phân biệt năm trường hợp

| Trường hợp | Ví dụ | Cách nhìn đúng |
| --- | --- | --- |
| Trường được khai báo và có giá trị hợp lệ | `quantity: 2` | Hợp lệ theo schema và còn phải qua kiểm tra nghiệp vụ. |
| Trường được khai báo nhưng kiểu/giá trị sai | `quantity: "two"` | **Known field, invalid value**; không phải unknown field. |
| Trường không khai báo ở vị trí đó | `salesChanel` | **Unknown field** theo schema đang áp dụng. |
| Trường mở rộng được cho phép theo cấu trúc riêng | `extensions: {"x-channel": "web"}` | Hợp lệ **nếu** đúng quy tắc của vùng mở rộng. |
| Trường server biết nhưng client không được sửa | `unitPrice` trong request tạo đơn | **Forbidden/read-only input**, cần ngăn cập nhật trái phép; không chỉ là “unknown”. |

Định nghĩa này phải xét **đúng vị trí lồng nhau**: schema có thể cho phép `extensions` ở cấp request nhưng từ chối `extraFlag` trong từng phần tử `items[]`. Không nên áp một cờ “allow unknown” toàn bộ payload rồi bỏ qua sự khác biệt ấy.

## 2. Ba chính sách phổ biến: từ chối, bỏ qua, giữ lại

| Chính sách khi nhận trường chưa biết | Hành vi | Điểm mạnh | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Từ chối** (*reject / strict*) | Trả lỗi validation có chỉ rõ trường không hỗ trợ. | Bắt lỗi chính tả, ngăn yêu cầu bị hiểu sai, giảm bề mặt tấn công. | Client mới có thể không gọi được server cũ khi gửi thêm thuộc tính. |
| **Bỏ qua** (*ignore / tolerant*) | Tiếp tục xử lý những trường đã hiểu; không sử dụng trường lạ. | Giúp một số consumer cũ vẫn đọc được response được mở rộng. | Có thể âm thầm làm mất ý định nghiệp vụ của caller; không phải bảo đảm tương thích tuyệt đối. |
| **Giữ lại** (*preserve / round-trip*) | Lưu hoặc chuyển tiếp dữ liệu lạ theo chính sách, có thể trả lại sau. | Hữu ích cho hệ thống chuyển tiếp/sự kiện và extension được quản lý. | Phức tạp về schema, quyền, quyền riêng tư, kích thước, ánh xạ và vòng đời dữ liệu. |

**Không có quy tắc “luôn bỏ qua” hoặc “luôn từ chối”.** Cần ra quyết định theo **chiều dữ liệu và mức độ ảnh hưởng**.

### 2.1. Reject: lựa chọn hữu ích cho request thay đổi dữ liệu

Khi request có tác động nghiệp vụ, việc từ chối trường lạ thường an toàn hơn **chấp nhận thành công nhưng bỏ mất ý định**:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json
Accept: application/problem+json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "discountRate": 0.15
}
```

Nếu `discountRate` không thuộc hợp đồng request, API ví dụ **không tự bỏ qua**. Nó từ chối và cho consumer biết trường nào chưa được hỗ trợ; đồng thời **không tạo bản giữ hàng**. Nếu nghiệp vụ bắt buộc áp dụng chiết khấu, bỏ qua rồi trả `201 Created` sẽ là sai hợp đồng nghiêm trọng.

Lưu ý: không có quy định HTTP bắt buộc mọi unknown field đều trả `422`. Provider có thể chọn `400 Bad Request` hoặc `422 Unprocessable Content` theo chính sách validation được công bố, miễn nhất quán và dễ xử lý.

### 2.2. Ignore: hữu ích cho response bổ sung trường không bắt buộc

Client cũ chỉ cần `reservationId` và `status`:

```json
{
  "reservationId": "res_8472",
  "status": "reserved",
  "deliveryEstimate": "2026-11-29T08:00:00Z"
}
```

Nếu tài liệu hợp đồng nói response có thể bổ sung **trường tùy chọn**, client cũ có thể đọc hai trường đã biết và bỏ qua `deliveryEstimate` mà không ảnh hưởng quyết định giữ hàng. Đây là cách thiết kế **tolerant reader** có mục đích.

Nhưng **bỏ qua một trường không có nghĩa hiểu đúng toàn bộ response**. Nếu server dùng trường mới để thay đổi ý nghĩa `status`, hoặc một trường mới mang cảnh báo quan trọng mà client phải hành động, việc bỏ qua có thể sai nghiệp vụ. Những thay đổi đó cần **đàm phán khả năng, phiên bản hợp đồng hoặc một cách biểu diễn khác**.

### 2.3. Preserve: không được ngầm hứa giữ thông tin mà hệ thống không hiểu

Một gateway chỉ xác thực và chuyển JSON có thể giữ nguyên payload; một SDK giải mã response thành struct chỉ có hai thuộc tính có thể **làm rơi các trường lạ** khi mã hóa lại.

```mermaid
flowchart LR
    P["Producer v2<br/>status + deliveryEstimate"]
    T["Transformer v1<br/>chỉ hiểu status"]
    D["Consumer / storage"]
    P -->|"JSON đầy đủ"| T
    T -->|"Serialize chỉ trường đã biết"| D
    N["deliveryEstimate bị mất<br/>nếu không có cơ chế preserve"]
    T -.-> N
```

**Round-trip preservation phải là cam kết được thiết kế và kiểm thử**, không thể suy ra từ việc parser chấp nhận unknown field. Cần trả lời liệu trường lạ có được lưu, có được trả lại, có được chuyển tiếp qua tất cả service, có bị loại theo chính sách bảo mật hay không.

## 3. Chiều request, response và event nên có chính sách riêng

| Luồng dữ liệu | Mục tiêu | Chính sách thường hợp lý | Cảnh báo |
| --- | --- | --- | --- |
| **Request ghi** (`POST`, `PUT`, `PATCH`) | Client yêu cầu tạo hoặc thay đổi trạng thái | **Strict cho các trường lõi**, cho phép extension trong vùng được kiểm soát | Không âm thầm bỏ qua những trường ảnh hưởng giá, quyền, trạng thái hoặc dữ liệu cần ghi. |
| **Request đọc** (query/filter) | Client yêu cầu điều kiện tìm kiếm | Tài liệu hóa các tham số và có chính sách rõ khi gặp tham số lạ | Bỏ qua `?includeDeleted=true` sai chính tả có thể trả dữ liệu không đúng kỳ vọng. |
| **Response API** | Server cung cấp representation | Client thường **chấp nhận trường bổ sung không bắt buộc** | Trường mới không được thay đổi ngữ nghĩa đã công bố một cách âm thầm. |
| **Event/message** | Producer thông báo thay đổi cho nhiều consumer | Consumer có thể bỏ qua trường tùy chọn mới; relay có thể cần preserve | Schema registry, replay, thứ tự, mở rộng enum và dữ liệu nhạy cảm có thể ảnh hưởng tương thích. |
| **Proxy/adapter** | Chuyển tiếp hoặc chuyển đổi dữ liệu | Quy định rõ copy, filter, map, preserve hay reject | Không biến bộ chuyển đổi thành kênh vượt validation hoặc làm mất dữ liệu âm thầm. |

**Tolerant reader và strict writer không mâu thuẫn.** Một hệ thống có thể linh hoạt khi **đọc** response từ provider nhưng nghiêm ngặt khi **nhận** command có tác dụng phụ từ consumer khác. Điều này giảm lỗi nghiệp vụ mà vẫn cho phép nâng cấp response theo hướng mở rộng.

### 3.1. Chấp nhận unknown field không đồng nghĩa hỗ trợ tính năng

Giả sử v2 có trường `allowPartialReservation`:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "allowPartialReservation": true
}
```

Nếu server v1 không biết trường đó nhưng vẫn trả `201`, client mới có thể nghĩ server **đã cho phép giữ hàng một phần**, trong khi nó xử lý nguyên tắc **all-or-nothing**. Vì thế cần từ chối hoặc chọn phiên bản/capability đã công bố. **Bỏ qua unknown request không phải một hình thức hỗ trợ ngược đáng tin cậy cho mọi thao tác.**

### 3.2. Dữ liệu phải đi qua nhiều bước cần chính sách bảo toàn

```mermaid
sequenceDiagram
    autonumber
    participant C as Client mới
    participant G as API Gateway
    participant S as Service cũ
    participant DB as Database
    C->>G: POST payload + trường unknown
    G->>S: Forward theo chính sách
    alt Strict request schema
        S-->>G: 422 Unknown field
        G-->>C: Lỗi có vị trí trường
    else Ignore unknown (chỉ nếu hợp đồng cho phép)
        S->>DB: Ghi những trường đã hỗ trợ
        DB-->>S: Commit
        S-->>C: 201, không được ngầm khẳng định đã xử lý trường lạ
    end
```

Sơ đồ nhấn mạnh **hai chính sách thay thế nhau**. Endpoint ví dụ của bài sẽ chọn **strict cho request lõi**. Nhánh ignore chỉ phù hợp nơi contract nói rõ trường mới có thể bị bỏ qua và việc đó không thay đổi kết quả nghiệp vụ cần thiết.

## 4. Thiết kế vùng mở rộng: mở có kiểm soát

Một cách đơn giản để tránh phải mở toàn bộ JSON object là dành **một vị trí rõ ràng** cho metadata mở rộng:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [
    {"sku": "SKU-101", "quantity": 2}
  ],
  "extensions": {
    "x-sales-channel": "web",
    "x-partner-campaign": "spring-2027"
  }
}
```

Ở đây, `extensions` được **khai báo trong schema**, còn các tên bên trong nó được cho phép theo một quy ước, có thể chưa có nghĩa với dịch vụ kho. Tên `x-...` chỉ là **quy ước của API ví dụ**, không phải tiền tố do JSON hay HTTP bắt buộc.

### 4.1. Phải nêu rõ mục đích của extension

| Thuộc tính thiết kế | Hợp đồng minh họa |
| --- | --- |
| Vị trí | Chỉ `extensions` ở cấp request, không nhận trường tùy tiện ở root. |
| Tên key | Bắt đầu bằng `x-`, chỉ gồm chữ thường, số, dấu gạch nối. |
| Loại giá trị | String tối đa 100 ký tự trong ví dụ. |
| Số lượng | Tối đa 10 key, để giới hạn chi phí lưu và truyền. |
| Ý nghĩa | Metadata vận hành/đối soát mở rộng; **không điều khiển tính tiền, tồn kho hay quyền truy cập**. |
| Quy tắc unknown key hợp lệ | Có thể lưu/trả lại nếu hợp đồng hứa preserve; không diễn giải như trường lõi. |
| Quyền truy cập | Chỉ caller có quyền; giá trị được xử lý như dữ liệu không đáng tin, có thể chứa thông tin cần bảo vệ. |
| Tương thích | Nếu một key trở thành tính năng lõi, cần quy trình nâng cấp và chuyển đổi rõ ràng. |

Nếu doanh nghiệp muốn ghi metadata dạng object, boolean, số hoặc mảng, cần thiết kế **schema giá trị có giới hạn** thay vì thay mọi thứ bằng kiểu bất kỳ. Dùng `additionalProperties: true` không giới hạn có thể chấp nhận payload không dự đoán được, gây khó khăn về kiểm soát dữ liệu và nâng cấp.

### 4.2. Không dùng extension để vượt qua quy tắc lõi

Không nên chấp nhận:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "extensions": {
    "x-is-admin": "true",
    "x-charge-amount": "0",
    "x-approved": "true"
  }
}
```

rồi dùng ba key này để cấp quyền quản trị, thay đổi số tiền hoặc phê duyệt giao dịch. Dù key **hợp cú pháp**, chúng chỉ là **dữ liệu do client khai báo**. Nếu nghiệp vụ cần tính năng đó, hãy thêm trường/endpoint được xác thực, phân quyền và kiểm thử riêng, không nâng một key metadata tự do thành nguồn quyết định đáng tin.

Một số key có thể bị từ chối theo **denylist** hoặc registry, nhưng **chỉ denylist là không đủ** để bảo vệ hoạt động nghiệp vụ. Logic quyết định cần dùng nguồn đã xác minh và allowlist các trường được phép thay đổi.

### 4.3. Đặt tên tránh va chạm

Hai đối tác cùng gửi `extensions.priority` nhưng một bên hiểu “mức xử lý kỹ thuật” và bên kia hiểu “ưu tiên giao hàng” sẽ gây mâu thuẫn ngữ nghĩa. Có thể dùng namespace rõ như `partnerA.campaign`, `warehouse.clientContext` hoặc một tên có tiền tố đã công bố; quan trọng là **quyền sở hữu và ý nghĩa được định nghĩa**, không phải hình thức dấu chấm hay gạch nối.

Nếu API chỉ chấp nhận pattern `^x-[a-z0-9][a-z0-9-]*$`, tên có dấu chấm sẽ **không hợp lệ**; muốn dùng namespace dấu chấm phải đổi pattern/schema phù hợp. Một quy tắc tên tốt phải được tài liệu hóa và test chứ không chỉ mô tả chung chung “đặt tên rõ ràng”.

## 5. JSON Schema và OpenAPI: thể hiện chính sách một cách máy đọc được

JSON Schema hỗ trợ kiểm soát những thuộc tính nào được phép xuất hiện trong object. Các keyword quan trọng gồm:

- `properties`: khai báo tên và schema của các thuộc tính đã biết.
- `required`: liệt kê thuộc tính bắt buộc, không có nghĩa những thuộc tính khác bị cấm.
- `additionalProperties`: áp schema (hoặc boolean `false`) cho các thuộc tính không khớp `properties`/`patternProperties` **trong cùng schema object**.
- `patternProperties`: định nghĩa schema cho các key khớp biểu thức chính quy.
- `propertyNames`: kiểm tra tên thuộc tính, không kiểm tra giá trị của nó.
- `unevaluatedProperties`: có thể hữu ích khi kết hợp schema/`allOf`, xét những thuộc tính chưa được các nhánh phù hợp đánh giá.
- `minProperties`/`maxProperties` và các giới hạn chuỗi/array: giới hạn số lượng, kích thước khi phù hợp.

**Mặc định quan trọng:** với JSON Schema, **không khai báo `additionalProperties` không tự động cấm unknown field**. Nếu muốn đóng một object, hãy viết chính sách rõ ràng. Đồng thời, schema machine-readable cần phù hợp implementation validator/server thật — chỉ có OpenAPI trên giấy chưa đủ.

### 5.1. Ví dụ OpenAPI 3.1: root strict, extension map được kiểm soát

Đoạn sau là **một schema minh họa** cho JSON request `POST /v1/reservations`, sử dụng cú pháp Schema Object của OpenAPI 3.1 tương thích hướng JSON Schema:

```yaml
type: object
required:
  - externalOrderId
  - warehouseId
  - items
properties:
  externalOrderId:
    type: string
    minLength: 1
    maxLength: 64
  warehouseId:
    type: string
    minLength: 1
    maxLength: 64
  items:
    type: array
    minItems: 1
    maxItems: 50
    items:
      type: object
      required: [sku, quantity]
      properties:
        sku:
          type: string
          minLength: 1
          maxLength: 64
        quantity:
          type: integer
          minimum: 1
      additionalProperties: false
  extensions:
    type: object
    maxProperties: 10
    propertyNames:
      pattern: '^x-[a-z0-9][a-z0-9-]*$'
    additionalProperties:
      type: string
      maxLength: 100
additionalProperties: false
```

Đọc đúng ngữ nghĩa:

1. `externalOrderId`, `warehouseId` và `items` là **bắt buộc**.
2. Root object chỉ được chứa **bốn key đã khai báo**; `discountRate` hoặc `salesChanel` ở root bị từ chối.
3. Mỗi phần tử `items[]` chỉ có `sku` và `quantity`; một key `unitPrice` trong item bị từ chối.
4. `extensions` là **tùy chọn**, nhưng nếu có thì chỉ chứa tối đa 10 key đúng pattern; mỗi giá trị là string tối đa 100 ký tự.
5. Schema mới kiểm tra **hình dạng và giới hạn cơ bản**; nó không tự xác minh warehouse thuộc tenant của caller, SKU tồn tại hay metadata có chứa dữ liệu nhạy cảm.

Ví dụ hợp lệ:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "extensions": {"x-sales-channel": "web"}
}
```

Ví dụ bị từ chối vì field không thuộc root schema:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "discountRate": 0.15
}
```

Ví dụ bị từ chối vì extension sai kiểu:

```json
{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "extensions": {"x-sales-channel": {"label": "web"}}
}
```

API có thể mở rộng schema giá trị trong tương lai, nhưng đổi từ string-only sang object không tự động an toàn với mọi consumer đang giả định giá trị là string. **Hợp đồng extension cũng cần phiên bản và kiểm thử.**

### 5.2. Ví dụ response có thể thêm trường tùy chọn

Nếu muốn cho consumer cũ đọc response có trường mới, hợp đồng có thể xác định rằng response được phép có thêm các trường *không bắt buộc*:

```yaml
type: object
required: [reservationId, status]
properties:
  reservationId:
    type: string
  status:
    type: string
    enum: [reserved, confirmed, cancelled]
  deliveryEstimate:
    type: string
    format: date-time
additionalProperties: true
```

`additionalProperties: true` ở đây nghĩa là **schema cho phép** các thuộc tính khác; nó **không yêu cầu consumer phải xử lý** những thuộc tính ấy, cũng không đảm bảo SDK sẽ bảo toàn chúng khi serialize lại. Nếu muốn hạn chế kiểu dữ liệu của các trường bổ sung, có thể dùng một schema thay vì boolean `true`. Các client phải tuân điều khoản tolerant reader của hợp đồng.

### 5.3. Bẫy `additionalProperties: false` khi dùng `allOf`

Một tình huống thường gây nhầm lẫn:

```yaml
# Ý định: kế thừa schema lõi rồi bổ sung reference
allOf:
  - type: object
    properties:
      id: {type: string}
    additionalProperties: false
  - type: object
    properties:
      reference: {type: string}
```

Trong ví dụ trên, nhánh đầu chỉ biết `id` và **từ chối `reference`** vì `additionalProperties: false` được đánh giá trong **cùng schema object** với `id`. `allOf` không tự “nối properties của mọi nhánh” cho keyword này.

Với JSON Schema 2019-09/2020-12 và công cụ hỗ trợ đúng, có thể thiết kế:

```yaml
allOf:
  - type: object
    properties:
      id: {type: string}
  - type: object
    properties:
      reference: {type: string}
unevaluatedProperties: false
```

Hoặc khai báo tất cả properties trong schema đóng cuối cùng. **Lưu ý khác biệt dialect và thư viện:** OpenAPI 3.1 dùng nền tảng JSON Schema mới hơn OpenAPI 3.0, nhưng công cụ sinh SDK/validator có thể hỗ trợ không đồng đều. Test schema đúng trên **validator và codegen thực tế**, không chỉ nhìn ví dụ YAML.

### 5.4. Không để parser và schema bất đồng

JSON object về mặt cú pháp có thể chứa tên thuộc tính lặp lại, nhưng khả năng tương tác giữa parser có thể khác. Ví dụ:

```json
{
  "quantity": 1,
  "quantity": 100
}
```

JSON tiêu chuẩn khuyến nghị tên thuộc tính **duy nhất**; một số parser chọn giá trị đầu, một số chọn giá trị cuối, một số báo lỗi. Với request có tác dụng phụ, nên **từ chối duplicate property names** hoặc có chính sách parsing thống nhất ở mọi gateway/service. Nếu gateway kiểm tra `quantity: 1` nhưng service xử lý `quantity: 100`, đó có thể là lỗ hổng lớn hơn câu chuyện unknown fields thông thường.

Tên property JSON **phân biệt chữ hoa/thường**: `warehouseId` không tự tương đương `warehouseID`. Tránh dựa vào cơ chế biến đổi tên “thân thiện” của từng framework khi hợp đồng chưa định nghĩa.

## 6. Định nghĩa hành vi server khi gặp unknown field

Với một endpoint ghi dữ liệu, có thể thiết kế pipeline:

```mermaid
flowchart TD
    I["Nhận JSON request"]
    P{"JSON phân tích được,<br/>không vượt giới hạn?"}
    E0["400 hoặc lỗi phù hợp<br/>không có side effect"]
    A{"Caller có quyền và<br/>đúng phạm vi tài nguyên?"}
    E1["401 / 403 / 404 theo chính sách"]
    S{"Schema request đạt<br/>bao gồm unknown policy?"}
    E2["400 / 422 + field path<br/>không có side effect"]
    B{"Quy tắc nghiệp vụ hợp lệ?"}
    E3["4xx nghiệp vụ phù hợp"]
    W["Ghi bằng allowlist và transaction<br/>trả response theo hợp đồng"]
    I --> P
    P -->|"Không"| E0
    P -->|"Có"| A
    A -->|"Không"| E1
    A -->|"Có"| S
    S -->|"Không"| E2
    S -->|"Có"| B
    B -->|"Không"| E3
    B -->|"Có"| W
```

Đây là **mô hình triển khai minh họa**, không phải thứ tự xử lý bắt buộc của mọi API. Chẳng hạn một server có thể xác minh danh tính trước khi đọc toàn bộ body; và lỗi bảo mật phải được ưu tiên theo chính sách chống tiết lộ tài nguyên. Điều cần giữ: **không để unknown field tác động lên dữ liệu chỉ vì parser đã giải mã thành công**.

### 6.1. Chỉ ánh xạ các trường được phép ghi

Anti-pattern:

```javascript
// Ví dụ NGUY HIỂM: sao chép mọi key mà client gửi
Object.assign(reservationRecord, requestBody);
```

Nếu object dữ liệu chứa `isApproved`, `tenantId`, `unitPrice` hay `deletedAt`, caller có thể sửa các thuộc tính **không được phép** dù API không công bố chúng. Lỗi này được gọi là **mass assignment / over-posting**.

Một cách tiếp cận an toàn hơn:

```javascript
// Ví dụ minh họa: các trường lõi ghi được là allowlist rõ ràng
const record = {
  externalOrderId: body.externalOrderId,
  warehouseId: body.warehouseId,
  items: body.items.map(item => ({
    sku: item.sku,
    quantity: item.quantity
  }))
};

// Kiểm tra quyền warehouseId và quy tắc nghiệp vụ trước khi ghi.
// extensions chỉ xử lý theo schema, quota và chính sách riêng.
```

Đây là **minh họa ý tưởng**, không phải một endpoint sản xuất đầy đủ: phải thực hiện validation trước khi ánh xạ, xử lý lỗi đúng, dùng transaction khi cần, kiểm tra quyền/tenant và giới hạn dữ liệu. Với extension map, tránh key nguy hiểm như `__proto__` trong môi trường có nguy cơ prototype pollution, dùng parser/kiểu lưu an toàn và không trộn map tự do vào object có quyền quyết định.

### 6.2. Bảo mật và dữ liệu nhạy cảm trong extension

Vùng `extensions` thường có mức kiểm soát schema yếu hơn dữ liệu lõi, nên cần:

- **Giới hạn kích thước request**, độ sâu JSON, số key và độ dài giá trị để chống lạm dụng tài nguyên.
- **Giới hạn loại nội dung**: không nhận file, token, mật khẩu hoặc dữ liệu cá nhân nhạy cảm chỉ vì client muốn “đính kèm thêm”.
- **Không tin metadata từ client để cấp quyền** hoặc thay đổi giá, thuế, tồn kho và trạng thái.
- **Kiểm soát ghi log/tracing**: extension lạ có thể chứa bí mật; không đổ cả body vào log một cách vô điều kiện.
- **Quản lý lưu giữ và quyền xóa** nếu có cam kết preserve; dữ liệu không được hiểu vẫn có thể tạo nghĩa vụ bảo vệ dữ liệu.
- **Ngăn key collision và injection** khi chuyển sang SQL, NoSQL, search index, template hoặc HTTP header.

Khi server không thể xác minh metadata mở rộng an toàn, **từ chối là một lựa chọn hợp lệ**. Không nên biến nơi lưu trữ mở rộng thành “đường vòng” để bỏ qua chính sách dữ liệu.

## 7. Ảnh hưởng của unknown field tới PUT, PATCH và cập nhật từng phần

Một rủi ro ít thấy là **consumer cũ đọc representation mới rồi gửi lại** sau khi chỉ sửa một trường.

Giả sử server v2 trả:

```json
{
  "id": "res_8472",
  "status": "reserved",
  "deliveryPolicy": "priority"
}
```

SDK v1 không biết `deliveryPolicy`, nên ánh xạ thành:

```json
{
  "id": "res_8472",
  "status": "reserved"
}
```

Nếu SDK gửi object này bằng **`PUT` để thay thế toàn bộ representation**, API có thể hiểu trường `deliveryPolicy` bị bỏ đi và đặt về mặc định/xóa nó theo ngữ nghĩa thay thế đã công bố. Consumer cũ vừa vô tình **làm mất dữ liệu mới**.

### 7.1. Không đồng nhất “ignore unknown” với “round-trip safe”

- **Đọc tolerant:** client chấp nhận dữ liệu mới nhưng không nhất thiết giữ lại trường lạ.
- **Cập nhật full replacement:** API phải có quy tắc rõ khi thiếu field trong request `PUT`; không thể giả định sẽ tự giữ các trường mới.
- **Cập nhật partial:** `PATCH` với media type và schema được công bố có thể chỉ sửa phần được chỉ định, giúp giảm nguy cơ xóa trường không liên quan.
- **Concurrency:** `ETag` và `If-Match` giúp phát hiện representation đã đổi; chúng không thay thế quy tắc hiểu từng trường hay guarantee bảo toàn dữ liệu lạ.

Một hợp đồng tốt có thể **tách request schema cập nhật** khỏi response schema, cấm gửi các trường read-only và cho phép update các field được chọn. Không nhất thiết lấy nguyên representation của `GET` làm body cho `PUT`.

### 7.2. Chú ý khác biệt absent và null

```json
{"deliveryNote": "Giao sau 18h"}
```

```json
{"deliveryNote": null}
```

```json
{}
```

Ba representation trên có ý nghĩa khác nhau nếu API định nghĩa:

- **Có giá trị:** đặt ghi chú cụ thể.
- **`null`:** có thể xóa ghi chú hoặc thể hiện chưa có dữ liệu, tùy schema/phương thức.
- **Vắng trường:** trong partial update thường có nghĩa **không thay đổi trường đó**; trong full replacement có thể dùng mặc định/loại bỏ, tùy hợp đồng.

Với **JSON Merge Patch** (`application/merge-patch+json`), `null` đối với một thành viên object có ngữ nghĩa **loại bỏ thành viên** theo quy tắc của định dạng patch. Không thể áp trực tiếp cách hiểu đó cho mọi JSON body hoặc mọi schema API.

Lẫn lộn *absent*, `null`, chuỗi rỗng và unknown field có thể dẫn tới mất dữ liệu hoặc cập nhật ngoài ý định. Hãy quy định rõ từng trường và từng method.

## 8. Thêm trường mới vào response và xử lý enum/variant lạ

### 8.1. Thêm trường tùy chọn thường dễ hơn đổi ý nghĩa trường cũ

Giả sử response v1:

```json
{
  "reservationId": "res_8472",
  "status": "reserved"
}
```

Response v2:

```json
{
  "reservationId": "res_8472",
  "status": "reserved",
  "expiresAt": "2026-11-27T10:00:00Z"
}
```

Client v1 tolerant reader có thể bỏ qua `expiresAt` và vẫn hiểu trạng thái `reserved`. Tuy nhiên, nếu v2 **đổi ngữ nghĩa** rằng `reserved` giờ chỉ là tạm thời và client bắt buộc tôn trọng `expiresAt` để không giao quá hạn, thì đây có thể là **thay đổi nghiệp vụ phá vỡ tương thích**, dù về mặt JSON chỉ thêm một trường tùy chọn.

Do đó, đánh giá tương thích phải xét **các quyết định mà consumer đưa ra**, không chỉ xét schema có parse được.

### 8.2. Enum lạ không phải thuộc tính lạ

Một response:

```json
{
  "reservationId": "res_8472",
  "status": "awaiting_manual_review"
}
```

`status` là **trường đã biết**, nhưng giá trị `awaiting_manual_review` có thể **không thuộc enum v1**. Đây là vấn đề **unknown enum value**, khác với unknown field.

Với consumer chỉ hiển thị thông tin, có thể chọn cách hiển thị trạng thái “Chưa được hỗ trợ” và giữ nguyên giá trị gốc để ghi nhận. Nhưng với consumer có quyết định nghiệp vụ — ví dụ `reserved` thì giao hàng, `cancelled` thì hoàn tiền — **không được tự coi enum lạ là `reserved` hoặc `confirmed`**. Khi không hiểu trạng thái mới, cần fail closed hoặc chặn thao tác tự động theo quy tắc an toàn đã định.

### 8.3. Unknown union/discriminator có thể làm thay đổi cả schema

Nếu API dùng trường `type` để chọn một trong nhiều dạng payload:

```json
{
  "type": "partial_reservation",
  "reservedItems": [{"sku": "SKU-101", "quantity": 1}],
  "unavailableItems": [{"sku": "SKU-102", "quantity": 2}]
}
```

Consumer chỉ biết `type = full_reservation` hoặc `type = rejected` **không thể chỉ bỏ qua trường mới rồi coi như xử lý được**. Nó chưa biết semantics của variant `partial_reservation`. Cần một nhánh xử lý **unsupported variant** rõ ràng hoặc đàm phán tính năng/phiên bản. Đây cũng là lý do một thay đổi “chỉ thêm discriminator value” có thể là breaking change.

## 9. Tương thích hai chiều khi hợp đồng phát triển

**Backward compatibility** và **forward compatibility** cần được định nghĩa gắn với ai đang đọc ai. Trong bài này:

- **Consumer cũ đọc dữ liệu provider mới:** thường gọi là tương thích ngược của provider đối với client cũ.
- **Consumer mới gửi dữ liệu đến provider cũ:** đòi khả năng chấp nhận từ phía server cũ, **không thể mặc định** chỉ vì server cho phép thêm trường response.

| Thay đổi schema/hành vi | Client cũ đọc response mới | Server cũ nhận request mới | Điều kiện để an toàn |
| --- | --- | --- | --- |
| Thêm field **tùy chọn, không thay đổi ngữ nghĩa** vào response | Thường ổn nếu client tolerant | Không liên quan | Không phá parser/mapping/logic client cũ. |
| Thêm field **bắt buộc phải hiểu** vào response | Có thể phá vỡ logic | Không liên quan | Đàm phán capability/phiên bản hoặc duy trì hành vi cũ. |
| Thêm field tùy chọn vào request | Không liên quan | Có thể bị từ chối nếu strict | Client chỉ gửi khi server công bố hỗ trợ. |
| Thêm field bắt buộc vào request | Không liên quan | Server cũ không hiểu | Có fallback/versioning; tránh ép client cũ gửi ngay. |
| Đổi tên field | Client cũ có thể mất dữ liệu | Server cũ không hiểu tên mới | Giai đoạn song song, ánh xạ/deprecation có kiểm soát. |
| Xóa field khỏi response | Client cũ có thể lỗi | Không liên quan | Kiểm tra consumer phụ thuộc field đó. |
| Đổi kiểu `quantity` từ integer sang string | Thường phá parser/logic | Có thể bị reject | Thiết kế schema/version khác thay vì đổi âm thầm. |
| Thêm giá trị enum `status` | Có thể lỗi dù schema object không đổi | Không liên quan | Consumer có fallback an toàn hoặc nâng cấp có kiểm soát. |
| Mở `additionalProperties` không giới hạn | Client có thể nhận thêm dữ liệu | Server có thể chấp nhận field vô chủ | Phải phân tích bảo mật, dữ liệu và semantic; không tự động an toàn. |

Một thay đổi chỉ được gọi là “non-breaking” nếu **consumer thực tế** vẫn hoạt động đúng. OpenAPI diff và schema compatibility checker hữu ích để tìm thay đổi cấu trúc, nhưng không chứng minh mọi quy tắc nghiệp vụ đã tương thích.

### 9.1. Có cần version mới cho mọi trường mở rộng?

Không nhất thiết. Nếu chỉ thêm một trường response tùy chọn và tất cả client tuân tolerant reader, có thể nâng cấp trong cùng phiên bản hợp đồng. Nhưng khi thêm request field **ảnh hưởng kết quả**, enum mới bắt buộc hiểu, ràng buộc validation mới, hoặc đổi cách xử lý unknown fields, cần xem xét **capability negotiation, feature flag được công bố, versioning hoặc thời gian hỗ trợ song song**.

Ví dụ nếu client muốn tính năng giữ hàng một phần:

```http
POST /v2/reservations HTTP/1.1
Host: api.warehouse.example
Content-Type: application/json

{
  "externalOrderId": "order-1042",
  "warehouseId": "WH-HCM",
  "items": [{"sku": "SKU-101", "quantity": 2}],
  "allowPartialReservation": true
}
```

`/v2` ở đây chỉ là **lựa chọn minh họa** khi có thay đổi ngữ nghĩa lớn. Có hệ thống thay bằng endpoint mới hoặc version trong media type; dù cách version hóa nào, client phải biết **server thực sự hỗ trợ hành vi** trước khi gửi một trường điều khiển.

### 9.2. Từ extension thành trường lõi

Giả sử `extensions.x-sales-channel` về sau trở thành `salesChannel` chính thức:

1. Công bố `salesChannel` có schema, ngữ nghĩa và quyền rõ.
2. Chọn quy tắc chuyển đổi dữ liệu cũ và thời gian hỗ trợ `x-sales-channel`.
3. Nếu cả hai xuất hiện trong một request, **không âm thầm chọn ngẫu nhiên**: từ chối mâu thuẫn hoặc công bố quy tắc ưu tiên phù hợp.
4. Bổ sung test cho client cũ, client mới và hệ thống chuyển tiếp.
5. Không cho metadata tự do vượt qua validation chỉ vì tên key bây giờ trùng trường lõi.

Điều này tránh có hai “nguồn sự thật” cạnh tranh cho cùng thuộc tính nghiệp vụ.

## 10. Response lỗi khi schema gặp unknown field

Với API ví dụ **strict input**, có thể trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8c31

{
  "type": "https://api.warehouse.example/problems/unsupported-field",
  "title": "Trường dữ liệu chưa được hỗ trợ",
  "status": 422,
  "code": "UNKNOWN_FIELD",
  "invalidParams": [
    {
      "name": "discountRate",
      "reason": "Field không thuộc schema request v1"
    }
  ]
}
```

Đây là ví dụ sử dụng **Problem Details (RFC 9457)**. Trường `type`, `title` và `status` thuộc mô hình chung; `code` và `invalidParams` là **thành phần mở rộng do API ví dụ định nghĩa**. `X-Request-Id` là mã liên kết log theo quy ước hệ thống, không phải header chuẩn buộc phải có.

Nếu field nằm trong array/object, cần chỉ ra vị trí một cách **không mơ hồ**:

```json
{
  "code": "UNKNOWN_FIELD",
  "invalidParams": [
    {"name": "items[0].unitPrice", "reason": "Không cho phép trong request"},
    {"name": "extensions.bad key", "reason": "Tên extension không đúng pattern"}
  ]
}
```

`invalidParams.name` ở đây là một **quy ước mô tả path** của API ví dụ, không phải JSON Pointer tiêu chuẩn. Nếu cần một định dạng máy đọc được xuyên hệ thống, có thể chọn JSON Pointer (ví dụ `/items/0/unitPrice`) rồi công bố quy tắc escape ký tự.

### 10.1. Xác định trách nhiệm của client và server

| Sự cố | Phản ứng được mong đợi |
| --- | --- |
| Client gửi field mới chưa được endpoint hỗ trợ | Client bỏ field hoặc gọi endpoint/version có capability đúng; không retry y nguyên. |
| Client gõ sai tên trường | Sửa lỗi ở client; bổ sung validation/schema test trước khi triển khai. |
| Server phát response có field mới tùy chọn | Client cũ tolerant xử lý trường đã biết và không hiểu sai semantics. |
| Server gửi enum/variant mới chưa hỗ trợ | Consumer chặn hành động nghiệp vụ không an toàn và ghi nhận incompatibility. |
| Proxy/SDK làm mất extension cần preserve | Kiểm tra end-to-end serialization, sửa adapter hoặc điều chỉnh hợp đồng. |
| Extension vượt quota/kích thước | Trả lỗi rõ; không cắt dữ liệu âm thầm rồi trả thành công nếu hợp đồng yêu cầu nguyên vẹn. |

**Không gắn mọi tình huống vào `500 Internal Server Error`.** Unknown request field là vấn đề hợp đồng/validation; một response vượt cam kết tương thích có thể là lỗi của provider nhưng cần phân tích nguyên nhân thực tế thay vì đổi mã status tùy tiện.

## 11. Kiểm thử hợp đồng với nhiều phiên bản và nhiều mức độ nghiêm ngặt

| ID | Đầu vào / điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| SCH-01 | `POST` với các trường lõi hợp lệ | Tạo đúng một reservation; phản hồi đúng schema. |
| SCH-02 | `POST` thêm `discountRate` ở root | Bị từ chối theo strict input; không tạo dữ liệu. |
| SCH-03 | `POST` có `salesChanel` gõ sai | Báo unknown field rõ ràng; không âm thầm bỏ qua. |
| SCH-04 | `items[0].unitPrice` trong body | Bị từ chối vì object item đóng với `additionalProperties: false`. |
| SCH-05 | `extensions` có một key hợp pattern và string hợp lệ | Chấp nhận theo giới hạn; ghi nhận/preserve chỉ nếu contract cam kết. |
| SCH-06 | `extensions` có key không khớp pattern | Validation thất bại. |
| SCH-07 | `extensions` có object khi chỉ cho phép string | Validation thất bại; không tự ép kiểu. |
| SCH-08 | `extensions` vượt `maxProperties` hoặc `maxLength` | Validation thất bại, tránh tải quá lớn. |
| SCH-09 | JSON có hai key `quantity` trùng tên | Parser/API xử lý theo chính sách rõ; ưu tiên từ chối, không để proxy và service hiểu khác. |
| SCH-10 | Response v2 thêm `deliveryEstimate` tùy chọn | Consumer v1 tolerant vẫn đọc `reservationId`/`status` và không lỗi. |
| SCH-11 | Response thêm `status = awaiting_manual_review` | Consumer cũ không tự coi là `reserved` hoặc `confirmed` để thực hiện side effect. |
| SCH-12 | SDK cũ đọc response mới rồi serialize lại | Nếu tuyên bố preserve, trường mới phải được giữ; nếu không, không dùng luồng round-trip để ghi đè. |
| SCH-13 | `PUT` full replacement không chứa trường mới | Hành vi với trường vắng phải khớp hợp đồng, tránh mất dữ liệu bất ngờ. |
| SCH-14 | `PATCH` chỉ cập nhật `deliveryNote` | Các trường khác không bị đổi ngoài ý định; kiểm tra `null` vs absent. |
| SCH-15 | Request cố gửi `isApproved` hoặc `tenantId` do client tự khai | Không thể nâng quyền/ghi trường cấm; kiểm tra phân quyền và allowlist thực tế. |
| SCH-16 | Client v2 gửi feature mới tới server v1 | Server v1 không trả thành công giả nếu không thực thi điều kiện bắt buộc; có cơ chế fallback/version. |
| SCH-17 | Event v2 đi qua adapter v1 và tới consumer v2 | Các extension cần bảo toàn không bị mất nếu hệ thống cam kết round-trip. |
| SCH-18 | Dữ liệu mở rộng chứa PII/token hoặc key nguy hiểm | Bị chặn/ẩn/kiểm soát theo chính sách; không lộ trong log, cache, response trái quyền. |

Khi kiểm thử, không chỉ khẳng định schema parser báo pass/fail. Cần xem **đã ghi gì vào database, đã phát event nào, có thay đổi giá/quyền không, adapter có làm mất trường không và consumer cũ có đưa ra quyết định an toàn không**.

### 11.1. Ba tiêu chí chấp nhận theo Given–When–Then

```text
AC-UNKNOWN-01: Reject unknown command input
Given API /v1/reservations dùng strict root schema
When  caller gửi POST hợp lệ nhưng thêm discountRate ở root
Then  request bị từ chối với code UNKNOWN_FIELD
And   không tạo reservation, không phát event giữ hàng

AC-UNKNOWN-02: Tolerant response consumer
Given consumer v1 chỉ cần reservationId và status
When  provider trả thêm deliveryEstimate tùy chọn
Then  consumer vẫn xử lý đúng hai trường đã biết
And   không coi dữ liệu chưa biết là một hành động nghiệp vụ

AC-UNKNOWN-03: Controlled extension input
Given schema chỉ cho tối đa 10 extension string theo pattern x-...
When  caller gửi extensions hợp lệ về cú pháp và được phép theo chính sách
Then  request được xử lý theo quy tắc nghiệp vụ bình thường
And   extension không tự quyết định quyền, giá hoặc trạng thái
```

Đây là các **tiêu chí ví dụ**, cần cụ thể hóa bằng bộ test dữ liệu, API version, vai trò caller, tenant, side effects và cách quan sát hệ thống trong môi trường dự án.

## 12. Bài tập tình huống và đáp án

### Bài 1 — Sai chính tả nhưng server trả `201`

Client gửi `"salesChanel":"web"`; server bỏ qua unknown field rồi tạo đơn thành công.

**Vấn đề:** Hai hệ thống có thể hiểu sai hợp đồng, mã nguồn client không biết trường đã bị bỏ qua. Với trường có ý nghĩa nghiệp vụ, nên **từ chối request** và trả path + mã lỗi, thay vì chấp nhận thành công giả.

### Bài 2 — Consumer cũ thấy `estimatedDelivery`

Response thêm trường ngày giao dự kiến, consumer cũ chỉ hiển thị mã và trạng thái.

**Hướng xử lý:** Nếu trường mới thật sự tùy chọn và không đổi nghĩa trường cũ, client có thể bỏ qua để giữ tương thích. Nếu ngày giao mới là điều kiện bắt buộc để quyết định thanh toán/giao hàng, cần cơ chế nâng cấp/feature negotiation.

### Bài 3 — Đối tác muốn gửi metadata riêng

Đối tác cần lưu mã chiến dịch `campaign-2027` nhưng API không muốn mở mọi thuộc tính root.

**Hướng xử lý:** Cân nhắc `extensions` với key namespace đã thống nhất, schema giá trị, quota và bảo mật; ví dụ `"x-partner-campaign": "campaign-2027"`. Tài liệu hóa việc provider có lưu/trả lại extension hay không.

### Bài 4 — SDK bỏ rơi trường mới qua `PUT`

SDK v1 đọc representation v2, không hiểu `deliveryPolicy`, rồi gửi lại toàn bộ dữ liệu đã biết bằng `PUT`.

**Vấn đề:** Có thể ghi đè/xóa `deliveryPolicy` theo hợp đồng full replacement. Cần không dùng mô hình round-trip này nếu SDK không preserve, tách schema cập nhật, dùng `PATCH` phù hợp và precondition để tránh cập nhật đồng thời.

### Bài 5 — Trạng thái lạ

Server trả `status: "awaiting_manual_review"`; client v1 chỉ hiểu `reserved`, `confirmed`, `cancelled`.

**Hướng xử lý:** Không được coi trạng thái lạ là `confirmed` để tự động giao hàng. Dùng fallback an toàn, lưu/ghi nhận giá trị gốc và quy trình nâng cấp consumer. Unknown enum **không phải unknown field**.

### Bài 6 — Trường mở rộng cấp quyền

Caller gửi `extensions.x-is-admin = "true"` và server dựa vào đó để cho phép thao tác quản trị.

**Vấn đề:** Đây là lỗi bảo mật. Metadata do client gửi không phải danh tính được xác minh; server phải kiểm tra quyền thực sự và không để extension điều khiển các thuộc tính nhạy cảm.

### Bài 7 — Bản tin đi qua adapter cũ

Producer v2 phát event có `riskCategory` mới; adapter v1 đọc vào một struct cũ rồi serialize, field biến mất.

**Hướng xử lý:** Nếu luồng có yêu cầu **preserve** và consumer downstream cần field, phải thay adapter/serialization để bảo toàn trong phạm vi an toàn, hoặc nâng cấp contract. Nếu chỉ có chính sách **ignore**, không được tuyên bố rằng extension vẫn đi qua nguyên vẹn.

## 13. Checklist khi thiết kế và công bố schema có thể mở rộng

1. **Phân loại**: field lạ là lỗi typo, field phiên bản mới, field read-only hay extension đã được cho phép?
2. **Tách chiều**: request ghi, request đọc, response và event có chính sách unknown field riêng chưa?
3. **Công bố reject/ignore/preserve**: nếu preserve thì phạm vi, thời hạn và đường đi qua các service thế nào?
4. **Schema thực thi**: `additionalProperties`, `required`, `propertyNames`, `maxProperties` và giới hạn nested object đã đúng chưa?
5. **Mở rộng có ranh giới**: key namespace, kiểu giá trị, quota, ý nghĩa và quyền sử dụng metadata đã rõ chưa?
6. **Ngữ nghĩa nghiệp vụ**: không được bỏ qua các trường ảnh hưởng giá, quyền, trạng thái hoặc kết quả cần thiết mà vẫn trả thành công.
7. **Bảo mật**: chống mass assignment, key injection, rò dữ liệu, lưu token/PII và mâu thuẫn tenant.
8. **Đồng bộ dữ liệu**: SDK, gateway, adapter, message broker và replay có thực sự preserve khi hợp đồng yêu cầu?
9. **Tương thích**: xử lý unknown enum/variant, thêm field bắt buộc, đổi kiểu, bỏ field và thay đổi semantics có kế hoạch nâng cấp?
10. **Kiểm thử**: có test client cũ/provider mới, client mới/provider cũ, unknown nested, duplicate keys, null/absent, `PUT`/`PATCH`, side effects và giới hạn payload?

## Ghi nhớ

**Trường chưa biết** là trường mà phía nhận không có định nghĩa trong **schema và ngữ cảnh hiện tại**; nó có thể là lỗi chính tả, tính năng chưa được hỗ trợ hoặc dữ liệu bổ sung. **Dữ liệu mở rộng** chỉ hợp lệ khi hợp đồng **chủ động dành một vùng, quy tắc và giới hạn** cho nó. Ba cách xử lý — **từ chối, bỏ qua, giữ lại** — có mục tiêu và hệ quả khác nhau, không có cách nào mặc định đúng cho mọi chiều trao đổi.

Đối với API tích hợp, hướng thiết kế thường đáng tin cậy là **kiểm soát chặt request có tác dụng phụ, cho phép consumer đọc response mở rộng một cách an toàn, và chỉ bảo toàn dữ liệu lạ khi có cam kết rõ ràng**. Kết hợp JSON Schema/OpenAPI, phân quyền, kiểm tra dữ liệu, chiến lược versioning và kiểm thử các cặp phiên bản sẽ giúp hệ thống phát triển mà không âm thầm làm sai nghiệp vụ hoặc đánh mất dữ liệu.
