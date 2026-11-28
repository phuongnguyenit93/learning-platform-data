# Mã tương quan để tra cứu một lỗi trong quá trình hỗ trợ tích hợp

> **Chương:** Thiết kế lỗi như một phần của hợp đồng  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một hệ thống bán hàng gửi yêu cầu tạo vận đơn và nhận `500 Internal Server Error`. Ở phía đối tác, log có hàng nghìn request mỗi phút. Nếu consumer chỉ báo “API lỗi lúc sáng”, đội hỗ trợ khó xác định đúng lần gọi, nguyên nhân, thành phần gặp sự cố và tác dụng phụ đã xảy ra hay chưa. Nhưng nếu response mang **mã tương quan** như `req_01JH8AZ2K5F6M4V9T3`, người vận hành có thể dùng mã đó để tìm log hoặc distributed trace liên quan, đối chiếu thời điểm và hỗ trợ consumer nhanh hơn.

Vấn đề không kết thúc ở việc thêm một chuỗi bất kỳ vào header. Mã phải có **phạm vi, vòng đời, nơi phát sinh, quy tắc truyền qua nhiều hệ thống, cách ghi log, bảo mật và quy trình tra cứu**. Một request bị mất response, một lệnh được retry, một gateway tự tạo lỗi hoặc một tác vụ xử lý bất đồng bộ đều đòi hỏi cách liên kết khác nhau.

Bài học thuộc `INTEGRATION_API_FUNDAMENTALS`, trong đó API được xem như **hợp đồng giao tiếp giữa các hệ thống**: từ request–response, trao đổi dữ liệu, HTTP cho đến lỗi, phiên bản, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. **Mã tương quan là một phần của hợp đồng lỗi và khả năng hỗ trợ tích hợp**, không thay thế nội dung lỗi, phân quyền hoặc cách xác nhận kết quả nghiệp vụ.

Sau bài này, bạn có thể:

1. Giải thích mục đích và giới hạn của mã tương quan khi truy cứu một lỗi API.
2. Phân biệt **request ID**, **correlation ID**, **trace ID**, **span ID**, **business/operation ID**, **event ID** và **idempotency key**.
3. Thiết kế metadata tương quan trong HTTP response, Problem Details và log của gateway/service.
4. Phác họa đường truyền ngữ cảnh truy vết khi request đi qua proxy, service, database, queue và webhook.
5. Xử lý các tình huống không có HTTP response, response do gateway phát, retry và xử lý bất đồng bộ.
6. Xây dựng quy trình hỗ trợ tích hợp có đủ bằng chứng mà không làm lộ token hoặc dữ liệu khách hàng.
7. Viết tiêu chí chấp nhận cho tính duy nhất, tính liên kết, bảo mật, hiệu năng và tính tương thích của metadata lỗi.

## 1. Vấn đề: “API bị lỗi” thường chưa đủ để điều tra

Giả sử một đối tác báo:

> Vào khoảng 10 giờ, bên tôi gọi API tạo vận đơn, nhận lỗi 504. Có thể kiểm tra giúp không?

Thông tin này chưa đủ: trong cùng phút có thể có hàng trăm lần gọi; một request có thể đi qua API gateway, service vận chuyển và hãng giao hàng, trong khi `504` chỉ cho biết gateway không nhận upstream đúng hạn, **không chứng minh** yêu cầu chưa được xử lý.

Một báo cáo hữu ích hơn:

```text
Môi trường: production
HTTP method: POST
API route: /v1/shipment-requests
Thời điểm quan sát: 2026-11-27T03:00:06Z
HTTP status: 504 Gateway Timeout
X-Request-Id: req_01JH8AZ2K5F6M4V9T3
shipmentRequestId: srq_8245_1
Idempotency-Key: [đã che, dùng giá trị đã trao đổi qua kênh an toàn nếu cần]
Phía gọi đã retry? Có, 1 lần, giữ nguyên ý định
Tác dụng phụ cuối: chưa xác định
```

Đây là **dữ liệu minh họa**; số ID và thời điểm không chỉ tới giao dịch có thật. Thông tin cho phép phân biệt:

- **Lần trao đổi HTTP nào** đã gặp lỗi?
- **Tác vụ nghiệp vụ nào** mà lần trao đổi đó muốn thực hiện?
- Có **retry** với cùng ý định hay đã tạo ý định khác?
- Lỗi được phát tại **gateway** hay **upstream service**?
- Muốn xác minh kết quả cuối, cần tra cứu theo **ID nghiệp vụ**, không chỉ theo HTTP status.

**Nguyên tắc:** một mã tương quan giúp **định vị bằng chứng**, không phải bằng chứng tự thân rằng lỗi đã xảy ra ở một nơi cụ thể hoặc giao dịch đã rollback.

## 2. Từ “mã tương quan” đến các loại định danh cần tách bạch

Từ “correlation ID” có thể được các tổ chức dùng với nghĩa khác nhau. Có nơi coi nó là mã của **một request HTTP**, có nơi là mã **một hành trình nghiệp vụ qua nhiều request**, có nơi dùng nó như tên khác của distributed trace ID. Khi thiết kế hợp đồng cần chọn một định nghĩa cụ thể.

| Loại mã | Định danh điều gì? | Phạm vi và vòng đời thường gặp | Ví dụ |
| --- | --- | --- | --- |
| **Request ID** | Một lần yêu cầu HTTP đi vào ranh giới API. | Thường khác nhau theo mỗi lần gửi, kể cả retry. | `req_01JH8AZ2K5F6M4V9T3` |
| **Correlation ID** | Một nhóm hoạt động cần liên kết, theo quy ước ứng dụng. | Có thể bao trùm một chuỗi request/response của một hành trình tích hợp. | `corr_shipment_8245` |
| **Trace ID** | Một distributed trace gồm nhiều span. | Giữ trong một trace khi ngữ cảnh được truyền qua các hop. | `4bf92f3577b34da6a3ce929d0e0e4736` |
| **Span ID** | Một thao tác hoặc chặng xử lý bên trong trace. | Khác nhau giữa các span. | `00f067aa0ba902b7` |
| **Business ID** | Tài nguyên hoặc thực thể nghiệp vụ. | Bền vững theo vòng đời tài nguyên. | `shp_501` |
| **Operation/request-for-work ID** | Một ý định xử lý bất đồng bộ. | Bền vững từ tiếp nhận tới trạng thái cuối. | `srq_8245_1` |
| **Event ID** | Một thông báo sự kiện cụ thể. | Dùng để nhận diện thông điệp, chống xử lý trùng. | `evt_7190` |
| **Idempotency key** | Cùng một ý định lệnh qua nhiều lần gửi lại. | Phạm vi và thời hạn do provider cam kết. | `ship-ord8245-attempt1` |
| **Support case ID** | Một hồ sơ hỗ trợ chứa nhiều bằng chứng. | Theo vòng đời ticket của nhóm hỗ trợ. | `CASE-1042` |

Những mã này **không thay thế nhau**. Một lệnh tạo vận đơn có thể được retry ba lần: có **ba request ID**, có thể nhiều trace ID, nhưng **một operation ID** và **một idempotency key** nếu đúng là cùng ý định trong phạm vi hợp đồng.

### 2.1. Vì sao không dùng request ID làm ID vận đơn?

Request ID giúp tìm đúng lần gọi; nó **không phải** định danh lâu dài của tài nguyên. Khi request được gửi lại, ID lần gửi mới có thể khác trong khi vận đơn phải vẫn là một. Nếu hệ thống tự tạo vận đơn mới từ mỗi request ID, retry sau timeout sẽ có nguy cơ tạo trùng.

### 2.2. Vì sao không dùng idempotency key làm mã hỗ trợ mặc định?

Khóa idempotency dùng để khớp các lần thực hiện cùng ý định theo chính sách provider. Nó có thể chứa dữ liệu do consumer tạo, có thời hạn lưu và cần giữ nhất quán qua retry. Request ID riêng do server phát hành thường phù hợp hơn để tra log từng lần gọi. Khi cần đối soát kết quả nghiệp vụ, có thể bổ sung operation ID hoặc một định danh được hỗ trợ.

### 2.3. Phải công bố nghĩa chính xác của “correlationId”

Một API có thể chọn:

- `requestId`: mỗi lần gọi HTTP nhận một giá trị duy nhất tại gateway.
- `correlationId`: client có thể cung cấp để liên kết nhiều lời gọi trong cùng workflow.
- `traceId`: do hệ thống quan sát phân tán quản lý.
- `shipmentRequestId`: ID yêu cầu tạo vận đơn được ghi bền vững.

Nếu API chỉ có một `correlationId`, cần ghi rõ **nó định danh một lần gọi, một workflow hay một trace**. Không để SDK và gateway mỗi bên diễn giải một kiểu.

## 3. Phạm vi duy nhất, nơi sinh mã và thời hạn sử dụng

Một mã chỉ hữu ích khi hệ thống biết cách sinh, truyền, lưu và tìm.

### 3.1. Sinh ID ở ranh giới nhận request

Một chính sách thường dùng: gateway hoặc API edge **sinh server request ID** khi nhận được request; nếu đã có ID hợp lệ từ hạ tầng tin cậy, có thể kế thừa theo quy tắc. Các service bên trong ghi cùng **public request ID** vào log và có thể tạo thêm **local span ID** hoặc ID riêng cho từng hop.

Mã server cấp nên:
- Có khả năng trùng rất thấp trong **phạm vi và thời hạn log** cần tra cứu.
- Không phụ thuộc tên bảng, địa chỉ IP, số điện thoại, email hay dữ liệu có thể bị đổi.
- Đủ ngắn để cung cấp khi báo lỗi, có bộ ký tự/độ dài ổn định, tránh newline/ký tự điều khiển.
- Được tạo trước khi thực thi nghiệp vụ, để có thể gắn vào log thất bại ở những bước sớm.
- Có thể đưa vào response thành công và thất bại ở những tầng **thực sự tạo được HTTP response**.

Ví dụ cách nhìn:

```text
requestId: req_01JH8AZ2K5F6M4V9T3
scope: một request HTTP vào public API
issuer: API gateway
propagation: gateway -> service -> internal clients
retention: liên quan chính sách log, không phải thời gian tồn tại của tài nguyên
```

Các giá trị là **quy ước minh họa**. Không có chuẩn HTTP nào bắt mọi API phải dùng prefix `req_`.

### 3.2. Client có nên tự sinh correlation ID?

Có thể. Khi client cần liên kết nhiều request trong một workflow, nó có thể gửi một mã do client cấp theo header được thỏa thuận, chẳng hạn `X-Correlation-Id`. Nhưng server không nên mặc nhiên dùng mã này làm **ID duy nhất đáng tin cho log**: giá trị do client gửi có thể trùng, giả mạo, quá dài hoặc chứa dữ liệu gây lỗi khi ghi log.

Một chính sách thực tế:

1. Client có thể gửi `X-Correlation-Id` để giúp tìm chuỗi thao tác.
2. Gateway **kiểm tra** định dạng, độ dài và chính sách chấp nhận ID đầu vào.
3. Gateway sinh **server request ID riêng** cho từng lần gọi.
4. Log lưu cả `requestId` và `clientCorrelationId` nếu đã được chấp nhận và cần thiết.
5. Khi hỗ trợ, tra cứu theo server request ID trước; correlation ID giúp nhóm nhiều lần gọi nhưng không tự cấp quyền xem chúng.

### 3.3. Tính duy nhất phải đủ cho phạm vi tìm kiếm

“Duy nhất trên một máy” có thể không đủ nếu toàn bộ production gồm nhiều replica và vùng dữ liệu. Có thể dùng UUID hoặc bộ sinh ID phân tán phù hợp. **Không cần dự đoán hoặc giải mã thời điểm/shard từ ID** để tra cứu; nên dùng index/tracing backend.

Tính duy nhất cao không thay thế việc kiểm tra quyền. Một ID khó đoán vẫn có thể bị lộ và không phải credential.

## 4. Thiết kế response lỗi có mã để hỗ trợ tra cứu

Giả sử API nhận yêu cầu sai kiểu dữ liệu:

```http
POST /v1/shipment-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
X-Correlation-Id: checkout-8245

{
  "orderId": "ord_8245",
  "packageWeightGrams": -5
}
```

Một phản hồi minh họa:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_01JH8AZ2K5F6M4V9T3

{
  "type": "https://api.example.test/problems/invalid-package",
  "title": "Invalid package",
  "status": 422,
  "detail": "Khối lượng kiện hàng phải lớn hơn 0.",
  "code": "INVALID_PACKAGE_WEIGHT",
  "requestId": "req_01JH8AZ2K5F6M4V9T3"
}
```

Đây là **schema minh họa** sử dụng cấu trúc Problem Details (`application/problem+json`). Theo kiểu Problem Details, các trường như `type`, `title`, `status`, `detail` có ngữ nghĩa chung; `code` và `requestId` ở đây là **extension members** do API tự công bố.

### 4.1. Các vai trò khác nhau trong một lỗi

| Thành phần | Được dùng để | Không nên dùng để |
| --- | --- | --- |
| **HTTP 422** | Phân loại kết quả cuộc trao đổi ở tầng HTTP. | Xác định duy nhất một giao dịch trong hàng triệu request. |
| **`code: INVALID_PACKAGE_WEIGHT`** | Cho consumer biết loại lỗi ứng dụng ổn định để xử lý. | Làm khóa tra log một lần gọi cụ thể. |
| **`detail`** | Giúp người đọc hiểu và sửa đầu vào theo phạm vi an toàn. | Dùng làm mã lỗi machine-readable ổn định; message có thể đổi. |
| **`requestId`** | Cung cấp khóa tra cứu log/trace của lần trao đổi cụ thể. | Khẳng định vận đơn chưa tạo, hoặc chứng minh người gọi có quyền. |
| **`type`** | Định danh loại vấn đề và có thể trỏ tới mô tả theo thiết kế. | Thay thế toàn bộ metadata hỗ trợ hay mã ID yêu cầu. |
| **`instance` nếu được dùng** | Định danh một lần xuất hiện cụ thể của vấn đề theo Problem Details. | Mặc định cho là URL công khai ai cũng truy cập được. |

### 4.2. Header hay body: có nên trả cả hai?

Nếu API công bố `X-Request-Id` và `requestId` trong body, cần **cam kết chúng khớp** cho cùng response hoặc giải thích rõ nếu hai field mang hai vai trò khác nhau. Trả header hữu ích khi client không đọc được body JSON; trả trong body giúp đội hỗ trợ khi người dùng chỉ gửi bản ghi lỗi ứng dụng.

Không phải mọi lỗi đều có body: `204 No Content` không có body và các response không thành công có thể bị proxy chặn, bị ngắt truyền hoặc khác Content-Type. Vì vậy, **đừng thiết kế quy trình chỉ dựa vào một nơi lưu mã**. Một số API chỉ công bố header, số khác dùng cả hai; quan trọng là nhất quán với hợp đồng.

### 4.3. Request ID không phải trường bắt buộc của HTTP

`X-Request-Id` và `X-Correlation-Id` là **header theo quy ước**, không phải điều kiện bắt buộc của mọi HTTP API. Một tổ chức có thể chọn tên khác hoặc dùng chuẩn trace context cho hạ tầng quan sát. Trong một API mới, tài liệu phải chỉ rõ:
- Tên header chính xác và kiểu ký tự cho phép.
- Server có tạo lại ID nếu client không gửi hoặc gửi sai định dạng không.
- ID được trả ở thành công, lỗi validation, lỗi gateway và các tình huống khác đến đâu.
- Client có thể tìm mã ở đâu khi không có JSON body.
- Có cần truyền mã này qua các downstream không và xử lý khi ngữ cảnh không truyền được ra sao.

## 5. Một request đi qua gateway, service và hệ thống phụ thuộc

Mã tương quan có giá trị nhất khi các thành phần phối hợp theo một quy tắc thống nhất.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client đối tác
    participant G as API Gateway
    participant S as Shipping Service
    participant D as Database
    participant P as Carrier Provider
    C->>G: POST /v1/shipments + clientCorrelationId
    G->>G: Sinh requestId và trace context
    G->>S: Request + requestId + traceparent phù hợp
    S->>D: Tra cứu/ghi dữ liệu
    D-->>S: Kết quả
    S->>P: Gọi API ngoài theo hợp đồng
    P-->>S: Lỗi hoặc thành công
    S-->>G: HTTP response + metadata lỗi
    G-->>C: Response + X-Request-Id
    Note over G,S: Log của các hop được liên kết theo requestId/traceId
```

Sơ đồ chỉ mô tả **luồng minh họa**; không phải mọi request đều gọi DB và đối tác khác. Từ góc nhìn vận hành:
- **Gateway** ghi thời điểm nhận, route dạng mẫu, client identity/tenant ở mức được phép, status trả client, upstream target và lỗi kết nối/timeout nếu có.
- **Shipping service** ghi request ID, trace/span context, bước validation, mã lỗi nghiệp vụ và kết quả tác dụng phụ nếu phù hợp.
- **DB/queue** có thể ghi span/operation ID; không cần đưa toàn bộ ID công khai vào từng bản ghi hệ thống nếu không có mục đích.
- **Carrier provider** có thể không hỗ trợ cùng format request ID. Cần lưu **mapping** từ ID nội bộ sang request/transaction ID mà đối tác trả, nếu điều khoản và kỹ thuật cho phép.

### 5.1. Truy vết qua nhiều hop không phải một chuỗi ID duy nhất

Một trace có nhiều span. Mỗi span có **span ID khác**, cùng **trace ID** khi đúng ngữ cảnh. Gateway và service có thể chia sẻ **public request ID** để đội hỗ trợ tra cứu; điều này không yêu cầu dùng cùng span ID.

Nếu tất cả các service tạo request ID mới rồi **không giữ liên hệ với ID bên ngoài**, đội hỗ trợ khó nối log. Một cách là:
- Ghi `externalRequestId` hoặc `rootRequestId` từ gateway tại các hop.
- Mỗi hop có thể ghi `localRequestId`, `traceId`, `spanId` riêng.
- Truy vết thể hiện quan hệ parent–child theo trace context và các metadata phù hợp.

### 5.2. Dịch vụ trung gian cũng có thể là client

Shipping service là **server** khi nhận request từ gateway, nhưng là **client** khi gọi provider vận chuyển. Nếu provider trả request ID trong response lỗi, service có thể lưu thêm `providerRequestId` và tên provider dưới log bảo vệ, rồi liên kết với root request ID. Không nên đưa mọi ID và tên máy chủ nội bộ lên public response nếu không có mục đích hợp đồng.

## 6. Trace ID và W3C Trace Context

Khi nhiều dịch vụ tham gia, thường dùng cơ chế distributed tracing. **W3C Trace Context** định nghĩa các header như `traceparent` và `tracestate` để truyền ngữ cảnh trace giữa các thành phần tương thích.

Ví dụ header `traceparent` theo định dạng version 00:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần minh họa:
- `00`: phiên bản định dạng.
- `4bf92f3577b34da6a3ce929d0e0e4736`: **trace ID** gồm 16 byte, viết bằng 32 ký tự hex.
- `00f067aa0ba902b7`: **parent ID** trong header, đại diện span ở phía truyền, gồm 8 byte.
- `01`: trace flags; trong định dạng hiện hành, bit sampled có ý nghĩa riêng, **không đảm bảo mọi span đều đã được ghi/lưu**.

Ví dụ hai log thuộc cùng trace:

```json
{
  "service": "api-gateway",
  "requestId": "req_01JH8AZ2K5F6M4V9T3",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "httpStatus": 504
}
```

```json
{
  "service": "shipping-service",
  "requestId": "req_01JH8AZ2K5F6M4V9T3",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "b7ad6b7169203331",
  "operation": "create-shipment",
  "outcome": "processing"
}
```

**Trace ID và request ID không phải cùng định dạng bắt buộc.** Có thể tổ chức chọn trace ID làm khóa tra cứu chính, nhưng khi muốn tương thích W3C và công khai API, nên quy định rõ cách chuyển ánh xạ thay vì gọi mọi thứ là `correlationId`.

### 6.1. Trace context phải được xử lý tại ranh giới tin cậy

Header trace do caller gửi là **dữ liệu đầu vào không tin cậy**. Gateway cần kiểm tra định dạng/giới hạn, áp chính sách sampling và propagation, đồng thời quyết định giữ hay tạo trace mới cho từng ranh giới. Không được tin nội dung `tracestate` hoặc baggage do bên ngoài gửi để phân quyền hay chọn tenant.

**Baggage** (nếu hệ thống sử dụng) có thể truyền metadata và lan sang nhiều dịch vụ; tránh đưa token, địa chỉ, email, thông tin sức khỏe, số tài khoản hoặc bí mật vào đó. Truyền trace qua đối tác ngoài tổ chức cần xét việc chia sẻ metadata, quyền riêng tư và khả năng tương thích.

### 6.2. Tracing có thể không đầy đủ

Sampling có thể bỏ qua một số span. Process crash hoặc collector mất kết nối có thể khiến trace thiếu dữ liệu. Không tìm thấy span **không chứng minh** request chưa chạy hay DB chưa commit. Khi cần xác nhận tác dụng phụ, phải đối chiếu audit/DB, operation ID hoặc hệ thống nguồn có thẩm quyền.

## 7. Đặt mã tương quan vào cấu trúc log

Log dạng cấu trúc giúp tìm kiếm và liên kết hơn việc chỉ ghi chuỗi văn bản như “API error”:

```json
{
  "timestamp": "2026-11-27T03:00:06.250Z",
  "environment": "production",
  "service": "shipping-service",
  "route": "POST /v1/shipment-requests",
  "httpStatus": 422,
  "applicationErrorCode": "INVALID_PACKAGE_WEIGHT",
  "requestId": "req_01JH8AZ2K5F6M4V9T3",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "operationId": "srq_8245_1",
  "durationMs": 41,
  "outcome": "rejected-validation"
}
```

Một số thực hành hữu ích:

1. **Tên khóa ổn định** giữa các dịch vụ, hoặc có adapter/query rõ để ánh xạ.
2. **Timestamps có timezone**, nên dùng ISO 8601/UTC khi thích hợp; đồng bộ đồng hồ và biết độ lệch.
3. **Route dạng mẫu** như `POST /v1/shipments/{id}` trong metric để tránh cardinality quá lớn; log có thể giữ ID theo chính sách truy cập.
4. **HTTP status tách error code**, không ghi mọi loại lỗi dưới một trường `error` mơ hồ.
5. **Thời gian xử lý theo tầng**: gateway duration khác service duration hoặc business completion latency.
6. **Mã lỗi ổn định** để consumer/đội hỗ trợ nhóm nguyên nhân, không dùng thông điệp tiếng người có thể thay đổi.
7. **Dữ liệu nhạy cảm được ẩn/bỏ**; không dump toàn bộ header/body chỉ để có ID.

### 7.1. Log theo sự kiện hay theo trạng thái?

Một request có thể có nhiều mốc:
- `received`
- `authenticated`
- `validation-rejected`
- `business-intent-recorded`
- `upstream-call-started`
- `upstream-timeout`
- `response-sent`

Mỗi mốc cần request ID và metadata phù hợp. Nhưng không nhất thiết log mọi bước ở mức chi tiết cho mọi request: cân đối hiệu năng, mức độ quan sát, log volume, retention và rủi ro dữ liệu. Để điều tra **hậu quả nghiệp vụ**, log commit/operation status quan trọng hơn một thông điệp “started”.

### 7.2. Chứng cứ cần nhất quán với nguồn

Một dòng log `response-sent` có thể ghi nhận ứng dụng đã giao response cho socket, **không chứng minh client thực sự nhận và đọc đủ body**. Một dòng log `business-committed` đáng tin nếu ghi sau commit thành công, nhưng vẫn phải xét phạm vi transaction và mọi hệ thống phụ thuộc.

**Dấu vết là bằng chứng theo mức độ quan sát của từng thành phần**, không phải sự thật tuyệt đối về toàn bộ cuộc trao đổi.

## 8. Khi response lỗi do gateway tạo

Một request có thể không tới business service nhưng client vẫn nhận HTTP response. Ví dụ gateway:
- Trả `413 Content Too Large` vì body vượt giới hạn.
- Trả `429 Too Many Requests` theo chính sách.
- Trả `401 Unauthorized` khi token không hợp lệ theo cơ chế edge.
- Trả `502 Bad Gateway` vì lỗi upstream response/kết nối theo quy ước gateway.
- Trả `504 Gateway Timeout` vì chờ upstream quá hạn.

### 8.1. Ví dụ response 504 tại edge

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_01JH8B7H6ETX9G5S27

{
  "type": "https://api.example.test/problems/gateway-timeout",
  "title": "Upstream did not respond in time",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req_01JH8B7H6ETX9G5S27"
}
```

Nếu gateway tự tạo response, **nó phải tự có khả năng gắn mã được công bố**; chỉ triển khai middleware gắn ID trong service phía sau là chưa đủ. Với hạ tầng có CDN/edge proxy và gateway, cần xác định tầng nào sở hữu ID công khai và cách ID được chuyển qua các tầng.

### 8.2. Không biến request ID thành bằng chứng xác định lỗi

Client đưa mã `req_01JH8B7H6ETX9G5S27` để hỗ trợ. Nhóm kỹ thuật có thể thấy:

```text
edge: response_status=504, upstream_wait=3.0s
gateway: request forwarded to shipping-service
shipping-service: request received, worker started
DB: commit_success at 5.1s
```

Khi đó `504` là lỗi **mốc chờ của gateway**, nhưng công việc có thể đã commit. Phải dùng **operation ID** để xác minh kết quả và tránh retry tạo trùng.

## 9. Trường hợp không có HTTP response: giới hạn của mã do server trả

Nếu DNS thất bại, TLS handshake lỗi, kết nối bị reset hoặc client timeout trước khi nhận đủ response, **không có bảo đảm sẽ tồn tại một `X-Request-Id` từ server mà client có thể đọc**.

Một ứng dụng client có thể chủ động tạo:
- `clientAttemptId`: mã một lần gọi do ứng dụng tạo để ghi log local.
- `clientCorrelationId`: mã liên kết nhiều request của một workflow.
- `idempotencyKey`: mã giữ ổn định cho cùng ý định nghiệp vụ theo hợp đồng.

Ví dụ trước khi gọi:

```text
clientAttemptId: app-req-23c5
clientCorrelationId: checkout-8245
operationId: srq_8245_1
attempt: 1
requestSentAt: 2026-11-27T03:00:00Z
```

Nếu không nhận response, khách hàng có thể gửi **clientAttemptId, thời gian UTC, route, môi trường, loại lỗi mạng và operation ID** để hỗ trợ. Khi server đã nhận request và chấp nhận correlation header, các hệ thống có thể đối chiếu. Nhưng nếu request chưa từng tới gateway, **sẽ không có log server để tìm**.

### 9.1. Không tự gán HTTP status cho lỗi transport

Ví dụ:
- Lỗi tên miền: chưa có HTTP status.
- TLS certificate invalid: chưa có HTTP status.
- Socket timeout: có thể chưa nhận HTTP response.
- `504 Gateway Timeout`: phải có HTTP response thực sự do proxy/gateway phát.

Client SDK cần phân biệt `NetworkError`/`TimeoutError` với `HttpError(status=504)`. Nếu gán mọi timeout thành 504 để đơn giản hóa, đội hỗ trợ sẽ tìm nhầm tầng và có thể bỏ lỡ đường đi mạng.

### 9.2. Không thấy log server chưa đủ chứng minh server chưa xử lý

Log có thể mất, bị sampling, bị gửi trễ, lưu ở vùng khác hoặc không bao phủ mọi hop. Nếu có tác dụng phụ như thu tiền/tạo vận đơn, kết luận “chưa xử lý” cần **bằng chứng nghiệp vụ**, không chỉ sự vắng mặt của một request ID trong hệ thống log.

## 10. Retry: một ý định nhưng nhiều lần gọi

Giả sử client gửi `POST /v1/shipment-requests`, server chấp nhận nhưng response mất mạng. Client gửi lại vì chưa biết kết quả.

| Lần thử | HTTP request ID | Client correlation ID | Idempotency key | Operation ID |
| --- | --- | --- | --- | --- |
| Lần 1 | `req_A1` | `checkout-8245` | `ship-ord8245-attempt1` | `srq_8245_1` |
| Lần 2 | `req_A2` | `checkout-8245` | `ship-ord8245-attempt1` | `srq_8245_1` |
| Lần 3 | `req_A3` | `checkout-8245` | `ship-ord8245-attempt1` | `srq_8245_1` |

**Request ID khác nhau** để tra được từng lần gửi và mỗi lỗi cụ thể. **Idempotency key và operation ID giữ ổn định** cho cùng ý định trong phạm vi hợp đồng. Correlation ID của workflow có thể giữ nguyên để nhóm các lần thử; đây là quy ước ứng dụng, không có nghĩa mọi sản phẩm tracing tự động gộp nhiều HTTP retry vào một trace.

### 10.1. Có nên giữ cùng trace ID qua retry?

Tùy kiến trúc tracing: một SDK có thể giữ cùng trace context cho một hành trình hoặc tạo trace mới cho mỗi attempt rồi dùng liên kết/metadata để điều tra. **Không bắt buộc trace ID phải luôn giống nhau qua các retry cách nhau lâu**. Điều quan trọng là không dùng việc đổi trace ID làm lý do đổi ý định nghiệp vụ hoặc sinh thêm vận đơn.

### 10.2. Dùng mã để hỗ trợ, không phải để retry mù quáng

Một HTTP `500`, `502` hoặc `504` không đảm bảo request chưa có tác dụng phụ. Khi lệnh có thể ghi dữ liệu:
1. Giữ nguyên idempotency key cho cùng ý định nếu provider hỗ trợ.
2. Tra cứu theo operation ID hoặc mã nghiệp vụ ổn định.
3. Nếu cần retry, tuân thủ giới hạn số lần, backoff, jitter và total deadline.
4. Không sinh một request nghiệp vụ mới khi chưa xác định kết quả cũ.
5. Đối soát hoặc chuyển hỗ trợ nếu đã vượt thời hạn giữ idempotency key.

Mã tương quan giúp tìm các lần gọi; **cơ chế idempotency và nguồn trạng thái có thẩm quyền** mới giúp quyết định việc thực hiện lại có an toàn không.

## 11. Xử lý bất đồng bộ: request ID không theo tác vụ suốt đời

Một API có thể trả `202 Accepted` và xử lý trong queue/worker sau đó. Khi HTTP response ban đầu đã kết thúc, **request ID của response không còn đủ** để nói trạng thái cuối của tác vụ.

Ví dụ:

```http
POST /v1/certificate-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: certificate-cmp-123

{
  "completionAttemptId": "cmp_123"
}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_123
X-Request-Id: req_001

{
  "issuanceRequestId": "cerq_123",
  "processingStatus": "PENDING"
}
```

Khi worker hoàn tất, client có thể gọi:

```http
GET /v1/certificate-requests/cerq_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-Id: req_002

{
  "issuanceRequestId": "cerq_123",
  "processingStatus": "FAILED",
  "failureCode": "CERTIFICATE_TEMPLATE_UNAVAILABLE"
}
```

**HTTP 200 của lần GET là tra cứu trạng thái thành công**, không có nghĩa tác vụ cấp chứng chỉ thành công. Hai request ID `req_001` và `req_002` khác nhau; `issuanceRequestId` giữ nguyên để tra được toàn bộ công việc và lỗi cuối.

### 11.1. Liên kết từ request HTTP sang queue

Nếu queue/worker hỗ trợ metadata, có thể ghi:
- `operationId` là định danh bền vững.
- `originRequestId`: request ban đầu dẫn tới việc tạo tác vụ.
- `trace context`/trace links khi phù hợp và an toàn qua queue.
- `eventId` cho từng message trong hàng đợi.
- `attemptNumber` hoặc retry metadata của worker.

Không nên lấy `originRequestId` làm khóa chống trùng của message/job: một tác vụ có thể có nhiều message và retry nội bộ. Cần idempotency và dedup ở mức nghiệp vụ/consumer tương ứng.

### 11.2. Trace bị ngắt giữa HTTP và xử lý sau

Một tác vụ có thể chạy sau nhiều giờ, hoặc ở hệ thống khác không hỗ trợ trace context liên tục. Lưu `operationId` và `originRequestId` trong trạng thái/audit có thể quan trọng hơn việc cố giữ một trace span mở suốt nhiều giờ. Distributed tracing có thể sử dụng trace links hoặc quan hệ theo metadata để giải thích luồng bất đồng bộ.

## 12. Webhook và đối tác ngoài tổ chức

Khi hệ thống phát webhook báo hoàn tất vận đơn, consumer cần phân biệt:

```json
{
  "eventId": "evt_7190",
  "eventType": "ShipmentCreated",
  "shipmentId": "shp_501",
  "originOperationId": "srq_8245_1",
  "occurredAt": "2026-11-27T03:00:07Z"
}
```

- `eventId`: nhận diện **thông báo** để phát hiện xử lý trùng.
- `shipmentId`: nhận diện **vận đơn**.
- `originOperationId`: nối lại với **yêu cầu tạo vận đơn** đã được chấp nhận.
- HTTP request ID của lần giao webhook: giúp tra **lần chuyển message**, khác với ID sự kiện.
- Trace ID có thể liên kết thêm khi hai bên đã thống nhất chia sẻ ngữ cảnh theo ranh giới bảo mật.

Nếu webhook thất bại 5 lần rồi được gửi lại, mỗi lần truyền có thể có request ID riêng nhưng **eventId không nhất thiết đổi** nếu đó là cùng một sự kiện. Không tự cấp lại một event ID mới trong mỗi lần retry nếu hợp đồng của sự kiện dùng ID để deduplicate.

### 12.1. Khi mỗi đối tác dùng một loại ID

Một hãng vận chuyển có thể trả `X-Provider-Request-Id` theo format của hãng. API điều phối nên lưu ánh xạ:

```text
ourRequestId       = req_01JH8AZ2K5F6M4V9T3
ourOperationId     = srq_8245_1
providerName       = carrier-A
providerRequestId  = carrier-req-7782
providerShipmentId = carrier-shp-901
```

Vì giá trị có thể trùng giữa các hãng, cần **gắn hệ thống nguồn và phạm vi tài khoản** khi tra cứu mã đối tác. Không ép hai bên dùng cùng một chuỗi ID nếu quyền sở hữu, định dạng hoặc vòng đời khác nhau.

## 13. Một quy trình hỗ trợ tích hợp có thể thực hiện

Mục tiêu là giúp consumer báo đủ thông tin mà không phải gửi token hoặc toàn bộ dữ liệu khách hàng.

### Bước 1 — Thu bằng chứng tối thiểu từ consumer

Yêu cầu các thông tin sau, nếu có:
- Tên môi trường (test/production) và mã tổ chức/tài khoản hỗ trợ **được phép tiết lộ**.
- Endpoint ở dạng route hoặc path được làm sạch; HTTP method.
- Timestamp có timezone, tốt nhất UTC, và khoảng thời gian ước tính.
- HTTP status hoặc loại lỗi transport; nếu có response thì Content-Type và mã lỗi ứng dụng.
- **Server request ID** từ header/body, nếu đã nhận được.
- **Client attempt/correlation ID**, nếu không có server request ID.
- **Operation/business ID** nếu cần xác minh tác dụng phụ, đã được cung cấp qua kênh hợp đồng.
- Số lần retry và việc giữ nguyên hay đổi idempotency key.
- Tình trạng nghiệp vụ quan sát sau đó (đã tạo vận đơn, đang xử lý, chưa rõ).

Không yêu cầu gửi **bearer token, API key, cookie, mật khẩu, thông tin thanh toán hoặc dữ liệu cá nhân đầy đủ** qua ticket thông thường.

### Bước 2 — Xác thực phạm vi hỗ trợ trước khi tìm dữ liệu

Đội hỗ trợ cần kiểm tra đối tác/tài khoản đang hỏi có quyền đối với thông tin giao dịch cần tra cứu hay không. **Có request ID không đồng nghĩa được quyền xem log hoặc dữ liệu**. Một ID có thể bị lộ qua ảnh chụp lỗi, email hoặc hệ thống của tenant khác.

### Bước 3 — Tìm tại ranh giới gần consumer nhất

Tra cứu server request ID trong gateway/edge:
- Request có đến không?
- Thành phần nào tạo HTTP response?
- HTTP status thực tế được gửi là gì?
- Upstream nào được chọn và đã có phản hồi hợp lệ không?
- Có trace ID hoặc ID downstream để tiếp tục tìm không?

Nếu không tìm thấy, kiểm tra phạm vi log, thời hạn lưu, timestamp/timezone, vùng triển khai, sampling và mã phía client. Không kết luận quá sớm rằng request chưa gửi.

### Bước 4 — Theo dấu sang service và dependency

Dùng trace ID/span, root request ID hoặc ID ánh xạ để tìm log:
- Service nhận request, xác thực và validation thành công chưa?
- Có gọi DB/provider/queue không?
- Có lỗi gì tại từng hop?
- Lỗi 500/502/504 được sinh ở đâu, lúc nào?
- DB/queue có ghi nhận tác vụ và trạng thái gì?

### Bước 5 — Xác minh tác dụng phụ bằng ID nghiệp vụ

Nếu lệnh tạo vận đơn/thu tiền/cấp chứng chỉ, tra theo **operation ID hoặc business ID** ở hệ thống có thẩm quyền. **Không dùng request ID để suy ra kết quả cuối**. Kết quả có thể đã commit, đang xử lý, thất bại, bị bù trừ hoặc vẫn chưa rõ.

### Bước 6 — Trả lời consumer bằng hành động cụ thể

Câu trả lời tốt nêu:
- Đã xác định được request tương ứng hay chưa và ở phạm vi nào.
- Nguyên nhân đã xác minh hoặc giả thuyết cần theo dõi.
- **Trạng thái nghiệp vụ đã được xác nhận** hoặc điều gì vẫn chưa chắc chắn.
- Cách khôi phục an toàn: sửa dữ liệu, tra cứu, retry theo idempotency, hay chờ hỗ trợ.
- Mã hồ sơ hỗ trợ, kênh cập nhật và thay đổi hợp đồng nếu cần.

Không công bố hostname nội bộ, stack trace, SQL, danh tính tenant khác hoặc thông tin bảo mật trong phản hồi hỗ trợ.

## 14. Mẫu yêu cầu hỗ trợ để consumer gửi

Có thể chuẩn hóa một đoạn thông tin dễ copy, dùng nhãn không chứa bí mật:

```text
Chủ đề: API shipment request – lỗi 504 – req_01JH8B7H6ETX9G5S27

Môi trường: production
Thời điểm: 2026-11-27T03:00:06Z
Method và route: POST /v1/shipment-requests
HTTP status: 504 Gateway Timeout
Application error code: UPSTREAM_TIMEOUT
Server request ID: req_01JH8B7H6ETX9G5S27
Client correlation ID: checkout-8245
Operation ID: srq_8245_1
Số lần gọi: 2 (lần đầu + 1 retry)
Idempotency: giữ nguyên khóa cho cùng ý định
Kết quả nghiệp vụ: chưa thể xác nhận; chưa tạo yêu cầu mới
Yêu cầu hỗ trợ: xác minh trạng thái operation và đề xuất bước tiếp theo
```

Nếu hệ thống chưa cung cấp request ID, phần mẫu cần ghi rõ **“không nhận được HTTP response”** hay **“server không trả mã”**, thay vì bịa ra một server ID. Đội hỗ trợ có thể dùng client-generated correlation ID, timestamp và operation ID để điều tra trong giới hạn bằng chứng.

## 15. Bảo mật và quyền riêng tư của mã tương quan

Mã tương quan nhìn có vẻ vô hại nhưng thường đi kèm log có thông tin người dùng, token, payload và hành trình nghiệp vụ. Vì vậy cần mô hình rủi ro riêng.

| Rủi ro | Biểu hiện | Biện pháp |
| --- | --- | --- |
| **Đưa PII vào ID** | ID chứa email, số điện thoại, họ tên hoặc mã hồ sơ nhạy cảm. | Sinh mã opaque; tách dữ liệu định danh cá nhân khỏi mã tra cứu. |
| **Header injection/log forging** | Client gửi ID chứa ký tự điều khiển, newline, chuỗi quá dài. | Validate bộ ký tự, chiều dài và xử lý escape trước khi ghi log. |
| **Collision/giả mạo mã** | Hai client dùng cùng ID để gây nhập nhằng. | Sinh server request ID riêng; giới hạn tin cậy đối với client correlation ID. |
| **Lộ trace context/baggage** | Truyền metadata nhạy cảm qua nhiều dịch vụ hoặc bên thứ ba. | Chỉ propagate dữ liệu cần, hạn chế baggage, kiểm tra trust boundary. |
| **Tra cứu không phân quyền** | Ai có request ID cũng xem được raw log/giao dịch. | Xác thực nhân viên và quyền truy cập theo tenant, phạm vi hỗ trợ và audit. |
| **Tiết lộ kiến trúc nội bộ** | Body lỗi chứa IP private, tên DB, cluster, stack trace. | Trả mã lỗi và request ID; chi tiết kỹ thuật trong log bảo vệ. |
| **Liên kết hành vi ngoài ý muốn** | Một correlation ID cố định theo người dùng quá lâu cho phép theo dõi chéo. | Giới hạn phạm vi/vòng đời ID, không dùng ID như tracking identifier dài hạn không cần thiết. |
| **Quá tải log/trace** | Kẻ gọi tạo vô số ID/trace để làm cạn tài nguyên. | Rate limit, sampling, quota và giới hạn kích thước metadata. |
| **Lộ thông tin qua URL hỗ trợ** | ID và thông tin riêng tư nằm trong query string chia sẻ rộng. | Dùng kênh hỗ trợ đã xác thực, hạn chế PII, không đưa credential vào URL. |

### 15.1. Mã tra cứu không phải mã truy cập

Một đường dẫn như `/support/requests/{requestId}` nếu có chức năng thực sự phải được **phân quyền**; không cho bất kỳ ai biết ID truy vấn xem toàn bộ log. Nếu dùng link chia sẻ hỗ trợ, cần cơ chế capability riêng (token phù hợp, hạn dùng, thu hồi, phạm vi), không coi request ID thông thường là bí mật bảo mật.

### 15.2. Không tin tenant từ input tương quan

Client có thể gửi `X-Correlation-Id: tenantB-...`. Chuỗi đó **không phải chứng cứ** rằng client thuộc tenant B. Tenant và quyền phải đến từ ngữ cảnh xác thực đã kiểm tra và dữ liệu có thẩm quyền.

### 15.3. Lưu giữ theo nguyên tắc tối thiểu

Request ID có thể tồn tại trong log ngắn hạn, trace sampling, audit lâu hạn và ticket hỗ trợ. Cần chính sách retention, hạn chế truy cập, xóa theo quy định, đồng bộ dữ liệu giữa log và hệ thống hỗ trợ. Không giữ toàn bộ payload nhạy cảm chỉ để tra một ID sau nhiều tháng.

## 16. Hiệu năng và khả năng quan sát: không làm log trở thành cổ chai

Thêm ID vào request/response thường không tốn nhiều băng thông, nhưng việc ghi và lưu mọi span/log với độ chi tiết rất cao có thể ảnh hưởng chi phí, độ trễ và khả năng vận hành.

### 16.1. Cân bằng log, metric và distributed trace

| Loại tín hiệu | Nên dùng cho | Lưu ý |
| --- | --- | --- |
| **Structured logs** | Tìm request cụ thể, nguyên nhân lỗi, business outcome. | Index phù hợp, bảo vệ PII, retention rõ. |
| **Metrics** | Theo dõi tỷ lệ lỗi, độ trễ, SLA/SLO, tỷ lệ retry. | **Không dùng request ID/trace ID làm metric label** vì cardinality rất cao. |
| **Distributed traces** | Nhìn đường đi request qua các hop và latency từng span. | Sampling và mất span có thể làm trace không đầy đủ. |
| **Business audit/status** | Xác minh tác dụng phụ, trạng thái giao dịch, kết quả cuối. | Có phân quyền/retention nghiệp vụ, không phụ thuộc hoàn toàn vào trace. |
| **Support tickets** | Gắn các bằng chứng và trao đổi xử lý sự cố. | Chỉ lưu thông tin cần thiết; không dùng ticket như kho raw token. |

Ví dụ metric hợp lý: `api_errors_total{route="/v1/shipment-requests",status="504"}`. Không hợp lý: thêm `requestId="req_..."` vào nhãn metric cho mỗi request, vì số chuỗi nhãn tăng rất lớn.

### 16.2. Khi lưu log ở nhiều nơi

Một request ID có thể xuất hiện trong:
- Edge log có retention 7 ngày.
- Service logs có retention 14 ngày.
- Trace sampling có retention khác.
- Audit nghiệp vụ được lưu theo chính sách lâu hơn.

Các con số trên chỉ **minh họa**, không phải khuyến nghị thời hạn. Đội hỗ trợ cần biết **kênh nào tìm được thông tin gì và trong bao lâu**. Khi log hết hạn, phải trung thực rằng không thể xác minh chi tiết từng hop, nhưng có thể vẫn đối soát từ hệ thống nghiệp vụ nếu được phép.

## 17. Client web và CORS: đọc mã từ response header

Một trình duyệt ở origin khác có thể nhận HTTP response từ API, nhưng JavaScript **không tự đọc được mọi response header** nếu CORS chưa expose chúng.

Ví dụ một actual CORS response:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Access-Control-Allow-Origin: https://admin.example.test
Access-Control-Expose-Headers: X-Request-Id
X-Request-Id: req_01JH8AZ2K5F6M4V9T3

{
  "type": "https://api.example.test/problems/invalid-package",
  "title": "Invalid package",
  "status": 422,
  "code": "INVALID_PACKAGE_WEIGHT",
  "requestId": "req_01JH8AZ2K5F6M4V9T3"
}
```

`Access-Control-Expose-Headers` cho phép frontend đọc `X-Request-Id` khi chính sách CORS cho phép response. Nếu thiếu, client JS có thể đọc body hợp lệ theo CORS nhưng không truy cập được custom header này.

Đồng thời:
- Preflight CORS dùng `Access-Control-Allow-Headers` để cho phép **request header** client muốn gửi; nó không thay thế `Access-Control-Expose-Headers` của response.
- Backend-to-backend client không bị CORS của trình duyệt chi phối, nhưng vẫn cần xác thực và phân quyền.
- Nếu preflight thất bại hoặc browser chặn actual response theo CORS, JS có thể **không lấy được mã từ header/body** dù gateway có log request. Cần fallback thông tin client/timestamp.
- Với credentialed CORS, origin và các header credentials phải được cấu hình theo quy tắc CORS, không dùng wildcard origin một cách thiếu kiểm soát.

### 17.1. Thông điệp lỗi hiển thị cho người dùng

UI có thể hiển thị:

> Không thể hoàn tất thao tác. Vui lòng thử lại theo hướng dẫn hoặc liên hệ hỗ trợ và cung cấp mã: `req_01JH8AZ2K5F6M4V9T3`.

Không hiển thị raw stack trace hoặc yêu cầu người dùng chụp/ gửi token. Chỉ đưa mã nếu thực sự nhận được từ response; nếu không, hiển thị mã client attempt đã lưu và giải thích đó là mã phía ứng dụng.

## 18. Mô tả contract bằng OpenAPI và quy ước lỗi

Một API nên công bố các trường tương quan ở **những response có thể xuất hiện**, không chỉ trong phần giới thiệu.

Ví dụ OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Shipping API
  version: 1.0.0
paths:
  /v1/shipment-requests:
    post:
      summary: Tiếp nhận yêu cầu tạo vận đơn
      responses:
        "202":
          description: Yêu cầu đã được tiếp nhận
          headers:
            X-Request-Id:
              description: Server ID của lần trao đổi HTTP để hỗ trợ tra cứu.
              schema:
                type: string
        "422":
          description: Yêu cầu hợp cú pháp nhưng không hợp lệ theo hợp đồng.
          headers:
            X-Request-Id:
              description: Server ID để tra cứu lỗi.
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                type: object
                properties:
                  type:
                    type: string
                  title:
                    type: string
                  status:
                    type: integer
                  code:
                    type: string
                  requestId:
                    type: string
        "500":
          description: Lỗi không dự kiến từ server.
          headers:
            X-Request-Id:
              description: Mã hỗ trợ nếu đã được phát ở tầng trả response.
              schema:
                type: string
```

Đây là **minh họa** cho cấu trúc hợp đồng, chưa phải OpenAPI production đầy đủ (request schema, security, toàn bộ response, problem schema reusable, range errors, v.v.). Trong triển khai thực tế, cần document lỗi từ gateway (`401`, `429`, `502`, `504`), và xử lý khi response không hình thành. Không nên hứa **mọi lỗi network/TLS đều có X-Request-Id**, vì không phải lúc nào tồn tại HTTP response.

### 18.1. Một quy ước lỗi nhất quán qua các tầng

Đội API có thể thống nhất:
- HTTP status phân loại lỗi giao thức.
- `code` là mã lỗi ứng dụng ổn định, không chứa nội dung PII.
- `requestId` chỉ tới cuộc trao đổi đã phát response.
- `operationId` được trả khi có tác vụ có trạng thái dài hạn.
- Header `X-Request-Id` được phát từ edge cho các response phù hợp.
- Body lỗi dùng Problem Details khi có body JSON.
- Mọi lỗi công khai không tiết lộ nội bộ; log/trace nội bộ chứa chẩn đoán chi tiết.

Một số lỗi gateway không được service nhìn thấy. Chính gateway cần triển khai error schema/correlation phù hợp, tránh frontend gặp một kiểu lỗi hoàn toàn khác khi đổi từ 422 sang 504.

### 18.2. Versioning metadata tương quan

Đổi tên `X-Request-Id` thành `X-Trace-Id` không phải thay đổi vô hại nếu consumer dùng header cũ để mở ticket. Cần đánh giá:
- Tên trường/header và phạm vi nghĩa có thay đổi không?
- Format/độ dài ID thay đổi có ảnh hưởng validation, SDK, log parser không?
- Có giai đoạn song song hai header không, và chúng có cùng giá trị hay ID khác?
- Đường tra cứu nội bộ có tiếp tục tìm được mã đã phát hành trước không?
- Những client có trình duyệt đã được cập nhật `Access-Control-Expose-Headers` chưa?

**Một chuỗi ID không có ngữ nghĩa và vòng đời rõ thì khó giữ khả năng tương thích lâu dài.**

## 19. Các sai lầm phổ biến và cách phòng tránh

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ trả `500` và “Unexpected error”. | Không thể tìm đúng lần gọi nhanh chóng. | Thêm server request ID và mã lỗi ứng dụng ổn định. |
| Coi `requestId` là bằng chứng giao dịch đã rollback. | Retry gây trùng tác dụng phụ. | Tra operation/business ID và trạng thái có thẩm quyền. |
| Dùng một request ID cho mọi retry. | Log khó phân biệt các lần gửi. | Request ID mới cho mỗi attempt, idempotency key giữ cho cùng ý định. |
| Đặt tên mọi loại mã là `correlationId`. | Client nhầm phạm vi và vòng đời. | Phân biệt request/trace/business/event/idempotency IDs. |
| Tin hoàn toàn mã do client gửi. | Collision, log injection, spoofing hoặc quá tải. | Validate và sinh ID server riêng khi cần. |
| Service trả ID nhưng gateway phát lỗi không có ID. | Không tra được sự cố 502/504 ở edge. | Tạo/propagate ID tại ranh giới phát response. |
| Dùng `traceId` làm metric label. | Cardinality tăng mạnh, tăng chi phí giám sát. | Giữ ID trong log/trace, metric theo nhãn hữu hạn. |
| Không đồng bộ timezone. | Tìm sai khoảng thời gian. | UTC/timestamp có timezone, biết clock skew. |
| Dùng request ID làm credential hỗ trợ. | Lộ log/PII cho người không có quyền. | Xác thực, phân quyền tra cứu và audit thao tác hỗ trợ. |
| Đưa token/email vào ID hoặc baggage. | Rò dữ liệu qua nhiều service. | Chỉ sử dụng metadata an toàn, tối thiểu. |
| Không truyền context qua queue. | Worker lỗi nhưng không nối được với yêu cầu ban đầu. | Lưu operation ID, origin request ID, trace links khi phù hợp. |
| Cho rằng không thấy trace là request chưa chạy. | Kết luận sai do sampling/mất log. | Đối chiếu business audit và trạng thái nguồn. |
| Dùng webhook delivery ID thay event ID. | Retry webhook bị xử lý trùng. | ID sự kiện bền vững, delivery attempt ID riêng. |
| Chỉ gắn request ID trong body JSON. | Response không parse được hoặc gateway đổi body làm mất mã. | Header và/hoặc body theo hợp đồng, có fallback rõ. |
| Không expose custom header qua CORS. | Frontend không đọc được mã để gửi ticket. | `Access-Control-Expose-Headers` trên actual response. |
| Hứa mọi lỗi đều có server request ID. | DNS/TLS/client timeout không thể đáp ứng lời hứa. | Mô tả phạm vi bảo đảm và fallback client attempt ID. |
| Đổi định dạng ID nhưng không thông báo SDK. | Client cũ từ chối hoặc cắt ID. | Định nghĩa ID opaque và chính sách tương thích. |

## 20. Tiêu chí chấp nhận Given–When–Then

Các bài kiểm thử sau mô tả **hành vi quan sát được** trong môi trường kiểm thử, không phụ thuộc vào một công cụ log/tracing cụ thể.

### AC-01 — Lỗi validation có mã tra cứu

```gherkin
Given API công bố header X-Request-Id và extension requestId trong body lỗi
When client gửi một request không hợp lệ và service trả 422
Then client nhận được một X-Request-Id không rỗng
And requestId trong body bằng giá trị X-Request-Id theo hợp đồng
And đội hỗ trợ có thể tìm log của lần gọi bằng ID đó trong phạm vi retention
```

### AC-02 — Gateway tự tạo lỗi vẫn có mã

```gherkin
Given gateway phát response 504 do upstream quá hạn
And business service có thể chưa trả HTTP response
When client nhận response 504
Then gateway gắn server request ID theo hợp đồng
And gateway ghi thời gian chờ và upstream target trong log bảo vệ
And response công khai không chứa IP nội bộ, stack trace hoặc access token
```

### AC-03 — Retry phân biệt các lần thử

```gherkin
Given client tạo vận đơn với operation ID O và idempotency key K
And response đầu tiên bị mất
When client retry cùng ý định và K
Then mỗi HTTP attempt có request ID riêng
And operation ID O và idempotency key K tiếp tục đại diện cùng ý định
And provider không tạo thêm vận đơn ngoài quy tắc idempotency đã cam kết
```

### AC-04 — Không có response không bịa server ID

```gherkin
Given client gặp DNS failure trước khi kết nối tới API
When thư viện client trả NetworkError mà không có HTTP response
Then client không gán HTTP status 500, 502 hoặc 504
And không tự nhận một client-generated ID là server request ID
And hồ sơ hỗ trợ có thể dùng client attempt ID, thời gian và route để báo lỗi
```

### AC-05 — Context qua service và worker

```gherkin
Given API tiếp nhận tác vụ bất đồng bộ O với root request ID R
When tác vụ được đưa vào queue và worker xử lý
Then trạng thái nghiệp vụ vẫn định danh bằng operation ID O
And audit/log worker có thể nối với O và root request R theo quy tắc
And event ID của thông báo xử lý khác operation ID và request ID
```

### AC-06 — Không ai được xem log chỉ nhờ request ID

```gherkin
Given tenant A có request ID R của giao dịch nhạy cảm
And một người dùng tenant B biết chuỗi R
When người đó cố mở thông tin hỗ trợ của R
Then hệ thống kiểm tra xác thực và quyền theo tenant
And không tiết lộ log, payload hoặc kết quả của tenant A
```

### AC-07 — Input correlation header được kiểm tra

```gherkin
Given client được phép gửi X-Correlation-Id theo hợp đồng
When client gửi ID có ký tự điều khiển hoặc vượt giới hạn kích thước
Then gateway từ chối hoặc chuẩn hóa theo chính sách đã công bố
And không ghi nguyên chuỗi nguy hiểm vào log
And server request ID đáng tin vẫn tuân theo quy tắc phát sinh riêng
```

### AC-08 — Browser đọc được mã từ actual response

```gherkin
Given browser tại origin được phép gọi API theo chính sách CORS
When API trả một response lỗi có header X-Request-Id
Then actual response có CORS exposure phù hợp cho X-Request-Id
And JavaScript của origin được phép đọc mã hỗ trợ đó
And một origin không được phép không được cấp quyền chỉ nhờ biết request ID
```

### AC-09 — Lỗi nghiệp vụ cuối khác lỗi HTTP tra cứu

```gherkin
Given yêu cầu cấp chứng chỉ O đã được tiếp nhận bằng HTTP 202
And worker sau đó ghi processingStatus FAILED
When client dùng GET tra cứu trạng thái O
Then response GET có request ID riêng của lần tra cứu
And HTTP 200 của GET không bị hiểu là nghiệp vụ cấp chứng chỉ thành công
And client nhận trạng thái FAILED và mã lỗi cuối theo hợp đồng
```

### AC-10 — Truy vết mất một span vẫn còn đường đối soát

```gherkin
Given distributed trace sampling không lưu đủ tất cả span
And operation ID O đã được ghi vào hệ thống trạng thái nghiệp vụ
When đội hỗ trợ không tìm thấy một số span của request
Then không kết luận O chưa được xử lý chỉ từ thiếu span
And đội hỗ trợ vẫn có thể tra cứu trạng thái nghiệp vụ của O theo quyền
```

## 21. Bài thực hành: hỗ trợ lỗi thanh toán rồi cấp chứng chỉ

**Bối cảnh:** Nền tảng đào tạo nhận yêu cầu mua khóa học, dùng dịch vụ thanh toán bên ngoài, sau đó cấp chứng chỉ khi học viên hoàn thành. Một số lần gọi báo lỗi `502` hoặc `504` tại gateway; người dùng đã thanh toán nhưng giao diện hiện thất bại. Trong trường hợp khác, API trả `422` do dữ liệu đầu vào không hợp lệ.

### Nhiệm vụ

1. Thiết kế **một ID cho mỗi HTTP attempt**, **một ID cho workflow thanh toán–ghi danh**, **một ID giao dịch thanh toán**, **một idempotency key của thao tác thu tiền**, **một trace ID** và **một operation ID cấp chứng chỉ**. Giải thích ai sinh và khi nào mã thay đổi.
2. Viết response `422` dạng Problem Details có HTTP status, mã lỗi ứng dụng và request ID hỗ trợ.
3. Viết một response `504` do gateway phát, nêu thông tin công khai an toàn và metadata cần giữ trong gateway log.
4. Vẽ luồng client → gateway → payment service → provider → DB/queue và điểm ghi ID để khi có lỗi vẫn truy được tới đúng giao dịch.
5. Khi response thu tiền bị mất và client retry, ID nào cần giữ nguyên để không thu tiền hai lần?
6. Khi người dùng gọi GET tra cứu cấp chứng chỉ, tại sao request ID của GET khác ID tác vụ cấp chứng chỉ?
7. Lập mẫu ticket hỗ trợ không chứa token, card details, password hoặc dữ liệu học viên quá mức cần thiết.
8. Đề xuất bộ test cho lỗi 422, 502 do gateway, 504 có commit muộn, lỗi transport không response, CORS và truy cập log sai tenant.
9. Đặt giới hạn kích thước cho correlation header và thiết kế cách xử lý chuỗi có ký tự điều khiển.
10. Nêu cách trả lời trung thực nếu trace/log đã hết thời hạn lưu nhưng trạng thái giao dịch nghiệp vụ còn có thể tra cứu.

### 21.1. Gợi ý bảng mã

| Mã | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `requestId` | `req_pay_001`, `req_pay_002` | Mỗi lần HTTP attempt một ID. |
| `clientCorrelationId` | `checkout-learner-271` | Nhóm các lời gọi theo workflow, sau kiểm tra đầu vào. |
| `traceId` | `4bf92f3577b34da6a3ce929d0e0e4736` | Liên kết các span của một trace khi context được truyền. |
| `paymentId` | `pay_8172` | Giao dịch thanh toán đã ghi ở nguồn có thẩm quyền. |
| `paymentIdempotencyKey` | `pay-enroll-271-v1` | Cùng ý định thanh toán trong thời hạn cam kết. |
| `certificateOperationId` | `cerq_123` | Theo dõi tác vụ cấp chứng chỉ tới trạng thái cuối. |
| `eventId` | `evt_payment_confirmed_09` | Phân biệt thông điệp PaymentConfirmed và retry giao event. |

Cần phân biệt **mã mang dữ liệu định danh cá nhân** với mã opaque: `checkout-learner-271` chỉ là ví dụ dễ đọc; khi production nên dùng mã ngẫu nhiên/opaque hoặc format không lộ danh tính, đồng thời giới hạn phạm vi và thời hạn tồn tại.

### 21.2. Một câu trả lời hỗ trợ có trách nhiệm

> Chúng tôi đã định vị được lần gọi HTTP tương ứng với mã `req_pay_001`. Gateway ghi nhận lỗi chờ upstream, nhưng mã đó không chứng minh giao dịch chưa được xử lý. Qua nguồn trạng thái thanh toán có thẩm quyền, giao dịch `pay_8172` đã được ghi nhận thành công. Không gửi lại ý định thanh toán mới; hãy dùng endpoint tra cứu trạng thái hoặc quy trình đồng bộ đã công bố. Nếu vẫn chưa thấy ghi danh, cung cấp mã hồ sơ hỗ trợ để tiếp tục đối soát.

Câu trả lời chỉ được dùng khi những thông tin nêu ra **đã thực sự được xác minh**. Nếu chưa có dữ liệu xác nhận, phải nói rõ đang điều tra, **không đoán “đã thu tiền” hoặc “chắc chắn chưa thu tiền”** từ một mã 5xx.

## 22. Checklist trước khi công bố mã tương quan trong hợp đồng lỗi

- [ ] Đã phân biệt **request ID, correlation ID, trace ID, span ID, operation/business ID, event ID và idempotency key**.
- [ ] Mỗi ID có định nghĩa rõ ai sinh, phạm vi duy nhất, vòng đời và khi nào đổi.
- [ ] Server request ID được tạo đủ sớm tại ranh giới phù hợp để theo dõi lỗi ngay cả trước business service.
- [ ] Có quy tắc validate/trust đối với client-supplied correlation/trace headers.
- [ ] Header/body lỗi công bố ID theo một quy tắc ổn định và không tự mâu thuẫn.
- [ ] Lỗi do gateway sinh cũng có mã tra cứu khi tạo được HTTP response.
- [ ] Không hứa server request ID trong trường hợp **chưa có HTTP response**; có đường dùng client attempt ID/timestamp.
- [ ] Request ID của retry được phân biệt; idempotency key/operation ID giữ đúng ý định theo hợp đồng.
- [ ] Trace context được truyền giữa các hop khi phù hợp và bảo vệ tại trust boundary.
- [ ] Queue/worker/webhook có metadata nối với operation ID và event ID tương ứng.
- [ ] Consumer có thể cung cấp mã an toàn khi liên hệ hỗ trợ mà không gửi token/raw PII.
- [ ] Đội hỗ trợ xác thực và phân quyền trước khi tra cứu log/giao dịch của tenant.
- [ ] Log có timestamp UTC, route dạng mẫu, status, error code và ID liên kết phù hợp.
- [ ] Metrics không dùng request ID hoặc trace ID làm label cardinality cao.
- [ ] Đã có chính sách sampling, retention, bảo vệ log và xử lý khi mất trace.
- [ ] API có cách xác minh kết quả nghiệp vụ độc lập với request ID, nhất là sau 500/502/504 hoặc timeout.
- [ ] Header tương quan trên actual CORS response được expose khi browser cần đọc.
- [ ] Error schema/OpenAPI/SDK/cách hỗ trợ được đồng bộ khi thay header, định dạng hoặc ý nghĩa ID.
- [ ] Có bài kiểm thử cho validation, lỗi gateway, retry, không response, bất đồng bộ, bảo mật và khả năng tra cứu.
- [ ] Có runbook hỗ trợ phân biệt **bằng chứng đã xác minh** với **giả thuyết** và phạm vi không thể kết luận.

**Ghi nhớ:** **mã tương quan không giải thích lỗi thay cho log, cũng không xác nhận kết quả nghiệp vụ thay cho trạng thái có thẩm quyền**. Nó là **chìa khóa liên kết bằng chứng** giữa request–response, gateway, service, trace và quy trình hỗ trợ. Thiết kế API tốt phải nói rõ mã nào dành cho **một lần gọi**, mã nào nối **nhiều hoạt động**, mã nào định danh **tác vụ hoặc tài nguyên**, đồng thời bảo vệ dữ liệu và quyền tra cứu. Khi đó các bên mới có thể xử lý lỗi chính xác, retry an toàn, đối soát tin cậy và duy trì khả năng tương thích trong hệ thống tích hợp.
