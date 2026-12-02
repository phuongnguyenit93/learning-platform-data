# Lựa chọn response body cho thành công, kết quả rỗng và lỗi

## 1. Response body là một quyết định của hợp đồng API

Khi tích hợp hai hệ thống, client không chỉ cần biết endpoint trả HTTP `200` hay `404`. Nó còn phải biết **có body hay không**, body chứa loại representation nào, cấu trúc dữ liệu ra sao và ý nghĩa của kết quả rỗng là gì. Nếu thiết kế thiếu nhất quán, client có thể parse lỗi, hiển thị sai trạng thái hoặc gửi lại một giao dịch đã hoàn thành.

Xét một API đơn hàng với ba tình huống:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-1042","status":"paid"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.org/problems/order-not-found","title":"Không tìm thấy đơn hàng","status":404}
```

Ba response có thể đều hợp lệ nhưng **không thể thay thế nhau**: response đầu là một đơn hàng, response thứ hai là một tập kết quả không có phần tử, còn response thứ ba cho biết server không tìm thấy hoặc không muốn tiết lộ tài nguyên được yêu cầu.

Trong module `INTEGRATION_API_FUNDAMENTALS` và chương **Mã trạng thái HTTP và metadata của phản hồi**, mục tiêu là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**: status code, header, body và ngữ nghĩa nghiệp vụ phải nhất quán. Bài này tập trung vào việc chọn body cho **thành công có dữ liệu**, **thành công không có dữ liệu**, **kết quả rỗng**, **lỗi** và **kết quả chưa hoàn tất**, đồng thời xét đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

## 2. Phân biệt HTTP status, message content và dữ liệu nghiệp vụ

Một HTTP response thường có **status code**, các **header fields** và, nếu được phép và được gửi, **message content**. Trên HTTP/1.1, nội dung xuất hiện sau phần header và dòng trống; HTTP/2/3 dùng các frame/stream nhưng vẫn giữ ngữ nghĩa status, header và content.

| Thành phần | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **HTTP status** | Request được xử lý ở cấp HTTP theo tình huống nào? | `200 OK`, `201 Created`, `204 No Content`, `404 Not Found`. |
| **Response headers** | Nội dung có media type nào, cache được không, tài nguyên mới ở đâu? | `Content-Type`, `Location`, `ETag`, `Cache-Control`. |
| **Response content/body** | Dữ liệu/biểu diễn tài nguyên hoặc thông tin lỗi nào được gửi? | JSON order, JSON array, Problem Details, PDF. |
| **Business state trong body** | Tài nguyên hoặc quy trình đang ở trạng thái nghiệp vụ gì? | `"status":"processing"`, `"status":"paid"`. |

Đừng nhầm hai nghĩa của `status`: `HTTP 200` có thể mô tả một yêu cầu **đọc trạng thái job** thành công, trong khi body cho biết job `failed`. Ngược lại, nếu yêu cầu **thực hiện giao dịch** bị từ chối ngay vì dữ liệu không hợp lệ, việc trả `200` kèm `{"success":false}` có thể làm mất ngữ nghĩa lỗi HTTP mà các client và gateway cần sử dụng.

### 2.1. “Không có body” không giống một JSON rỗng

| Kết quả nhận được | Có content? | Ý nghĩa thường gặp |
| --- | --- | --- |
| `204 No Content` | **Không** | Thao tác thành công nhưng không gửi representation trong response. |
| `200 OK` + `[]` | **Có** | Một collection/list hợp lệ có **0 phần tử**. |
| `200 OK` + `{}` | **Có** | Một object JSON hợp lệ, không có thuộc tính; cần biết schema có cho phép không. |
| `200 OK` + `null` | **Có** | Giá trị JSON null; cần định nghĩa rõ nó đại diện cho điều gì. |
| `200 OK` + `""` | **Có** | Một chuỗi JSON hợp lệ với độ dài 0. |
| `200 OK` với 0 byte body | Không có byte content để parse | Về mặt API JSON, đây **không phải** JSON `null` hay `[]`; `response.json()` có thể lỗi. |
| `404 Not Found` + Problem Details | **Có** | Target resource không được tìm thấy/không được tiết lộ, có thông tin lỗi. |

Một API không nên tự ý thay `[]` bằng `204`, hay thay `404` bằng `200` + `null`, nếu điều đó làm client phải diễn giải lại hợp đồng. **Rỗng** là đặc điểm của dữ liệu; **không có content** là đặc điểm của response; **không tồn tại** là trạng thái của tài nguyên được yêu cầu.

## 3. Sơ đồ lựa chọn body từ ngữ nghĩa của request

```mermaid
flowchart TD
    A["Nhận request đã được xác thực/kiểm tra"] --> B{"Kết quả xử lý HTTP?"}
    B -->|Thành công| C{"Thao tác đã hoàn tất?"}
    C -->|Chưa, đã tiếp nhận xử lý| D["202 Accepted + thông tin theo dõi nếu contract quy định"]
    C -->|Có| E{"Request chỉ đọc một tập kết quả?"}
    E -->|Có, kể cả tập rỗng| F["200 OK + collection representation, ví dụ []"]
    E -->|Không| G{"Có representation cần trả?"}
    G -->|Có| H["200 / 201 + body và Content-Type phù hợp"]
    G -->|Không| I["204 No Content hoặc mã thành công khác phù hợp"]
    B -->|Không tìm thấy tài nguyên| J["404, body lỗi nếu phù hợp"]
    B -->|Validation/conflict/permission| K["4xx + mô tả lỗi có cấu trúc nếu phù hợp"]
    B -->|Lỗi server/upstream| L["5xx + thông tin an toàn, có thể do gateway phát"]
```

Sơ đồ là **gợi ý chọn thiết kế**, không phải thuật toán bao quát mọi status HTTP. Những response như `HEAD`, `304 Not Modified`, `206 Partial Content` và `3xx` có quy tắc riêng. Trước khi chọn body, cần xác định tài nguyên và method đã được hợp đồng mô tả như thế nào.

Một bảng quyết định nhanh:

| Tình huống | Status thường phù hợp | Body nên chọn | Lưu ý |
| --- | --- | --- | --- |
| GET một tài nguyên tồn tại | `200` | Object hoặc representation theo media type | Tuân theo schema đã công bố. |
| GET collection, không có phần tử | `200` | `[]` hoặc envelope `{"items":[]}` | Không nhầm với collection URI không tồn tại. |
| POST tạo xong tài nguyên | `201` | Có thể trả representation; không bắt buộc | Nên công bố URI mới bằng `Location` khi phù hợp. |
| POST nhận job chưa hoàn tất | `202` | Thông tin status/job ID nếu có thể | Không hứa công việc đã thành công. |
| PUT/PATCH thành công, cần representation mới | `200` | Representation mới | Thích hợp khi client cần ngay dữ liệu server chuẩn hóa. |
| PUT/PATCH/DELETE thành công, không cần representation | `204` | **Không có body** | Client không được cố parse JSON. |
| GET một resource không tồn tại | `404` | Thông tin lỗi nếu phù hợp | Có thể có chính sách không tiết lộ tài nguyên. |
| Request không hợp lệ, xung đột, thiếu quyền | `4xx` thích hợp | Problem Details nếu hỗ trợ | Dùng code/type ổn định. |
| Lỗi server hoặc gateway | `5xx` thích hợp | Lỗi an toàn, có thể không đúng schema của backend | Không lộ stack trace, dữ liệu nội bộ. |

## 4. Thành công khi đọc một tài nguyên: 200 + representation

Với `GET /v1/orders/ORD-1042`, client cần thông tin để hiển thị trạng thái, kiểm tra tiền và xử lý workflow. Nếu order tồn tại và caller có quyền:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1042-v7"
Cache-Control: private, no-store

{
  "id": "ORD-1042",
  "status": "paid",
  "total": 125000,
  "currency": "VND"
}
```

**Điều nên làm:** trả một representation có ý nghĩa, với tên trường, kiểu dữ liệu, đơn vị và điều kiện nullable rõ ràng. Nếu `status` là enum, mô tả những giá trị client phải xử lý. Nếu giá tiền được lưu bằng đơn vị nhỏ nhất hoặc là số nguyên VND, nêu rõ trong contract.

**Điều không nên làm:** trả `200 OK` nhưng không gửi JSON trong khi tài liệu hứa một object bắt buộc; hoặc trả `{"error":"not-found"}` trong body `200` khi tình huống thật sự là tài nguyên không tìm thấy.

### 4.1. Body là representation, không nhất thiết là bản ghi database

Provider có thể thêm trường tính toán, bỏ field nhạy cảm và chuyển model nội bộ sang model công khai. Client **không được** giả định mọi cột database đều hiện diện. Một representation tốt phù hợp nhu cầu consumer nhưng che giấu chi tiết dễ thay đổi, giúp API tiến hóa mà không phá các bên tích hợp.

### 4.2. 200 với business status `failed` có khi vẫn đúng

Giả sử `GET /v1/report-jobs/JOB-17`:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "jobId": "JOB-17",
  "status": "failed",
  "failureCode": "SOURCE_DATA_UNAVAILABLE"
}
```

HTTP `200` **đúng** vì request đọc resource job thành công. Job `failed` là **trạng thái nghiệp vụ của tài nguyên**; client phải đọc nó. Nếu chính request `POST /report-jobs` bị từ chối ngay do input không hợp lệ, response lỗi HTTP như `400`/`422` thường thích hợp hơn.

## 5. Kết quả danh sách rỗng: trả một collection hợp lệ

Một trường hợp dễ nhầm lẫn là truy vấn không tìm thấy phần tử:

```http
GET /v1/orders?status=cancelled HTTP/1.1
Host: api.shop.example
Accept: application/json
```

Nếu endpoint `/v1/orders` là collection hợp lệ và không có order nào đáp ứng bộ lọc, mô hình thường dễ dùng nhất là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Hoặc một **envelope nhất quán**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": 1,
  "pageSize": 20,
  "totalItems": 0
}
```

Envelope có lợi nếu client cần phân trang, links, metadata, sort và khả năng mở rộng schema. Tuy nhiên, **chỉ chọn một hợp đồng representation và giữ nhất quán**. Đừng tự động chuyển giữa `[]` và `{"items":[]}` theo số phần tử: client cần một schema dự đoán được.

### 5.1. Vì sao không mặc định trả 404?

`GET /v1/orders?status=cancelled` hỏi **tập kết quả**; tập rỗng là một kết quả hợp lệ. Không có item không có nghĩa collection URI `/v1/orders` không tồn tại. `404` phù hợp hơn khi **target resource** không được tìm thấy/tiết lộ, ví dụ `GET /v1/orders/ID-KHONG-CO`.

Ví dụ khác:

| Request | Giải thích | Hợp đồng thường hợp lý |
| --- | --- | --- |
| `GET /v1/products?category=unknown` | Collection tồn tại, bộ lọc cho 0 sản phẩm. | `200` + `[]`. |
| `GET /v1/products/PR-404` | Product ID không tồn tại. | `404` + lỗi nếu phù hợp. |
| `GET /v1/users/U-1/orders` | User có thật và có quyền, chưa có đơn. | `200` + `[]`. |
| `GET /v1/users/U-KHONG-CO/orders` | Parent user không tồn tại hoặc không được tiết lộ. | `404` theo mô hình tài nguyên/quyền. |
| `GET /v1/orders?page=100` | Trang nằm ngoài dữ liệu nhưng tham số hợp lệ. | Thường `200` + `[]`, trừ khi contract quy định lỗi page. |
| `GET /v1/orders?page=-1` | Tham số không hợp lệ. | `400` hoặc lỗi validation phù hợp; không âm thầm trả `[]`. |

Chính sách với page ngoài phạm vi, parent không tồn tại hoặc resource ẩn cần được **viết rõ**, vì một số API chủ đích trả `404` cho tài nguyên không được phép xem để giảm rò rỉ thông tin.

### 5.2. Không trá hình lỗi thành kết quả rỗng

Nếu database lỗi, downstream timeout hoặc người dùng thiếu quyền, trả `200` + `[]` sẽ khiến consumer tưởng là không có dữ liệu. Điều này nguy hiểm khi dùng để quyết định hàng tồn, tài chính hoặc đồng bộ.

**Quy tắc:** tập rỗng chỉ mô tả **truy vấn thành công nhưng không có phần tử phù hợp**. Khi hệ thống không thực hiện được truy vấn, hãy trả lỗi thích hợp hoặc trạng thái xử lý theo hợp đồng.

## 6. 204 No Content: thành công nhưng không cần trả representation

`204 No Content` nói rằng server đã hoàn tất request thành công và **không có content trong response**. Ví dụ:

```http
DELETE /v1/drafts/D-19 HTTP/1.1
Host: documents.example.org
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 204 No Content
Date: Fri, 27 Nov 2026 09:30:00 GMT
```

**Không thêm** `{}`, `null`, chuỗi rỗng theo kiểu JSON `""`, hoặc dòng thông báo sau header. Đối với HTTP/1.1, response `204` kết thúc ở phần header, không được chứa message content. Tránh phát `Content-Length` trong `204`; HTTP cấm gửi field này cho response `204`.

### 6.1. Những lúc 204 phù hợp

- **DELETE** hoàn tất, không cần biểu diễn dữ liệu đã bị xóa.
- **PUT/PATCH** thành công, client đã biết trạng thái đích và không cần nhận representation mới.
- Một thao tác theo hợp đồng được xác nhận thành công nhưng không tạo dữ liệu trả về.

Với `PUT/PATCH`, một `204` có thể mang metadata thích hợp, chẳng hạn validator nếu server hỗ trợ và giá trị tuân theo ngữ nghĩa HTTP. Nhưng `204` **không phải cách biểu diễn “không tìm thấy dữ liệu”** hay “job đang chạy”.

### 6.2. 204 so với 200 và 202

| Tình huống | Nên cân nhắc | Vì sao |
| --- | --- | --- |
| PATCH cập nhật xong và trả representation server chuẩn hóa | `200` + JSON | Client cần đọc dữ liệu hiện hành. |
| PATCH cập nhật xong, không cần representation | `204` | Không có body theo hợp đồng. |
| DELETE được thực hiện xong, không có nội dung mới | `204` | Biểu đạt thành công không có content. |
| DELETE được nhận xử lý sau, chưa hoàn tất | `202` + status/operation ID nếu có | `204` sẽ dễ tạo ấn tượng thao tác đã hoàn tất. |
| GET collection có 0 phần tử | Thường `200` + `[]` | Tập rỗng vẫn là một representation của collection. |

**Đừng dùng `204` chỉ để tiết kiệm vài byte JSON** nếu điều đó buộc mọi consumer phải thêm một nhánh xử lý đặc biệt cho collection trong khi schema `[]` ổn định hơn.

### 6.3. 205 Reset Content, HEAD và 304 cũng không có content

- **`205 Reset Content`**: server đã hoàn tất request và mong user agent đặt lại giao diện nhập về trạng thái trước khi gửi; server **không được tạo content** trong response. Không thay bừa `204` bằng `205`; ý nghĩa chúng khác nhau.
- **`HEAD`**: response không có content, kể cả khi status là `200`; header có thể mô tả representation mà một GET tương ứng sẽ trả.
- **`304 Not Modified`**: response cho conditional request với cache validator, **không có content**; sử dụng representation đã cache theo quy tắc.
- **`1xx`**: response thông tin trung gian, **không mang content** và không phải kết quả cuối.

Một `200` cho HEAD không có body **không đồng nghĩa** một `200` cho GET được phép âm thầm bỏ representation đã cam kết.

## 7. POST, PUT và PATCH: lúc nào trả dữ liệu sau thành công?

### 7.1. POST tạo tài nguyên: 201 Created

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"items":[{"sku":"SKU-01","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1042
Content-Type: application/json

{
  "id": "ORD-1042",
  "status": "created",
  "links": {"self":"/v1/orders/ORD-1042"}
}
```

`201` báo request thành công và tạo tài nguyên. Có body là **lựa chọn hợp đồng**, không phải điều kiện bắt buộc của mọi `201`. Nếu body có, nó có thể giúp client lấy ID, trạng thái và link mà không cần gọi GET lần nữa. Nếu chỉ trả `Location` mà không có body, cần tài liệu hóa điều đó.

Đối với thao tác tạo có side effect, chỉ có `201` khi client nhận được response không giải quyết tình huống **response bị mất sau khi server đã commit**. Cần có cơ chế idempotency, external business reference hoặc tra cứu kết quả.

### 7.2. POST có kết quả ngay nhưng không phải tạo resource

`POST` có thể là thao tác tính toán hoặc thực hiện một operation do API định nghĩa. Nếu hoàn tất và trả kết quả, `200 OK` cùng representation phù hợp:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"quotedPrice":125000,"currency":"VND","expiresAt":"2026-11-27T10:00:00Z"}
```

Không bắt buộc mọi POST đều trả `201`; ngữ nghĩa tạo tài nguyên khác ngữ nghĩa xử lý request và trả kết quả.

### 7.3. Tác vụ chưa hoàn tất: 202 Accepted

```http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/JOB-17
Content-Type: application/json
Retry-After: 5

{
  "jobId": "JOB-17",
  "status": "queued",
  "statusUrl": "/v1/report-jobs/JOB-17"
}
```

`202` nói yêu cầu **đã được chấp nhận để xử lý**, nhưng xử lý chưa hoàn tất và có thể cuối cùng thất bại. Body trạng thái là một lựa chọn hữu ích để consumer biết cách kiểm tra tiến độ; `Location` và `Retry-After` trong ví dụ là quy ước được API công bố. `Retry-After: 5` không có nghĩa job chắc chắn xong sau 5 giây.

**Mẫu nên tránh:** trả `200` cùng `{"success":true}` chỉ vì đã đưa message vào queue, khiến consumer tưởng tác vụ nghiệp vụ đã hoàn tất. Nếu API chọn trả `202`, cần làm rõ state machine, thời hạn lưu job, mã lỗi cuối cùng và cách retry.

### 7.4. PUT và PATCH: 200, 201 hay 204?

- PUT **tạo mới** tại target URI: `201 Created` khi server thực sự tạo thành công.
- PUT **thay thế resource hiện có** thành công: `200` nếu gửi representation trạng thái mới hoặc `204` nếu không gửi content.
- PATCH áp dụng thành công: thường chọn `200` kèm representation hoặc `204` không content, theo hợp đồng API.
- Khi có **conditional update** bằng `If-Match`, nếu precondition không thỏa thì `412 Precondition Failed` thay vì âm thầm ghi đè; body lỗi có thể theo Problem Details.

Thao tác PUT/PATCH có thể được xử lý bất đồng bộ nếu API thiết kế như vậy; khi chưa hoàn tất, cần mô tả rõ kết quả tạm và cách theo dõi, không tùy tiện trả success như đã commit.

## 8. Không tồn tại, không có quyền và lỗi truy vấn: chọn status trước body

Đôi khi một response JSON trông “rỗng” nhưng nguyên nhân lại hoàn toàn khác nhau.

| Tình huống | Status thường cân nhắc | Body |
| --- | --- | --- |
| Tài nguyên cụ thể chưa tồn tại | `404 Not Found` | Thông tin lỗi nếu phù hợp. |
| Tài nguyên đã bị gỡ và server muốn công bố tình trạng đó | `410 Gone` | Thông tin phù hợp, nếu chính sách cho phép. |
| Dữ liệu không được phép tiết lộ | `403 Forbidden` hoặc `404` để không tiết lộ tồn tại | Không tiết lộ thông tin nhạy cảm. |
| Thiếu hoặc sai thông tin xác thực | `401 Unauthorized` | Lỗi và `WWW-Authenticate` challenge thích hợp. |
| Query parameter sai định dạng | `400 Bad Request` hoặc lỗi phù hợp | Chỉ ra trường không hợp lệ an toàn. |
| Request hợp lệ cú pháp nhưng không thực hiện được theo ngữ nghĩa | `422 Unprocessable Content` khi thích hợp | Mã lỗi nghiệp vụ/validation. |
| Trạng thái tài nguyên xung đột với thao tác | `409 Conflict` | Mã lỗi, gợi ý cách giải quyết xung đột. |
| `If-Match` hoặc tiền điều kiện khác không thỏa | `412 Precondition Failed` | Lỗi precondition nếu phù hợp. |

`404` không nên được hiểu quá chặt là “tên miền không tồn tại”: đó là response HTTP từ một server/gateway. Ngược lại, nếu client không resolve được DNS hoặc TLS handshake thất bại, **không có HTTP response/status để chọn body**.

### 8.1. Hai ví dụ trông giống nhau nhưng khác hợp đồng

```http
GET /v1/orders?customerId=C-19 HTTP/1.1
Host: api.shop.example
```

Nếu khách C-19 được phép truy vấn và chưa có đơn: `200 OK` với `[]`.

```http
GET /v1/orders/ORD-KHONG-CO HTTP/1.1
Host: api.shop.example
```

Nếu đơn không tồn tại: `404 Not Found` với thông tin lỗi nếu có. Nếu caller cố xem đơn thuộc tenant khác, API có thể cố ý trả `404` để giảm khả năng dò thông tin. Dù chọn `403` hay `404`, provider phải thực thi **object-level authorization**, không chỉ dựa vào ID khó đoán.

## 9. Body lỗi có cấu trúc: Problem Details theo RFC 9457

Một body lỗi tốt không chỉ có chuỗi `"Something went wrong"`. Nó cần giúp consumer nhận ra loại lỗi ổn định, hiển thị thông báo phù hợp, biết có nên retry hay không và liên hệ được với request đang điều tra.

**Problem Details** được RFC 9457 định nghĩa cho HTTP API, với media type `application/problem+json`. Ví dụ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-409-a91

{
  "type": "https://api.shop.example/problems/order-state-conflict",
  "title": "Không thể hủy đơn ở trạng thái hiện tại",
  "status": 409,
  "detail": "Đơn ORD-1042 đã được giao cho bên vận chuyển.",
  "instance": "/v1/operations/OP-91",
  "code": "ORDER_STATE_CONFLICT"
}
```

| Trường | Ý nghĩa | Lưu ý cho consumer |
| --- | --- | --- |
| `type` | URI nhận diện loại problem; có thể trỏ đến tài liệu mô tả loại lỗi. | Là khóa nhận diện loại lỗi khi được API cam kết; không dựa vào `title`. |
| `title` | Mô tả ngắn gọn loại lỗi cho con người. | Có thể bản địa hóa/thay đổi câu chữ. |
| `status` | HTTP status dành cho việc tham chiếu trong body. | Trạng thái **thực tế** nằm ở HTTP status của response. |
| `detail` | Giải thích cụ thể cho trường hợp đang xảy ra. | Không parse chuỗi để quyết định logic nghiệp vụ. |
| `instance` | URI nhận diện trường hợp lỗi cụ thể. | Không mặc định là endpoint truy cập được. |
| `code` | **Extension riêng của API** trong ví dụ. | Có thể ổn định cho xử lý máy nếu contract công bố. |

Các member chuẩn là `type`, `title`, `status`, `detail`, `instance` và đều có quy tắc/khả năng tùy chọn theo RFC; `code` là phần **mở rộng do API lựa chọn**, không phải trường bắt buộc của RFC. Nếu `type` bị lược bỏ, default là `about:blank`. Với `about:blank`, `title` thường tương ứng reason phrase HTTP status theo quy tắc chuẩn.

**Quan trọng:** body Problem Details không thay thế HTTP status. Nếu HTTP response là `500` nhưng JSON chứa `"status":400`, đó là bất nhất cần điều tra; client không nên tự bỏ qua HTTP status chỉ vì body nói khác.

### 9.1. Lỗi validation với nhiều trường

Một API có thể thêm extension riêng, ví dụ `invalidParams`, để client hiển thị lỗi nhập liệu:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/invalid-order",
  "title": "Dữ liệu đơn hàng không hợp lệ",
  "status": 422,
  "code": "ORDER_VALIDATION_FAILED",
  "invalidParams": [
    {"name":"items[0].quantity","reason":"Giá trị phải lớn hơn 0"},
    {"name":"currency","reason":"Giá trị không được hỗ trợ"}
  ]
}
```

`invalidParams`, `name` và `reason` ở đây là **schema do API tự quy định**; RFC 9457 không ấn định chính xác các tên này như trường chuẩn. Nếu tài liệu công bố lỗi `400` cho dữ liệu thiếu/sai cú pháp và `422` cho semantic validation, phải áp dụng nhất quán và có tests.

### 9.2. Tránh lỗi vừa khó parse vừa rò dữ liệu

Không trả trong Problem Details:

- Stack trace, câu SQL hoặc tên bảng/cột nội bộ.
- Access token, password, private key, cookie bí mật.
- Chi tiết tài nguyên của tenant khác hoặc cách phân quyền bị từ chối.
- Nội dung payload nhạy cảm không cần thiết.
- Các thông điệp lệ thuộc thứ tự ngôn ngữ làm khóa xử lý máy.

Nếu cần hỗ trợ chẩn đoán, response có thể cung cấp request/correlation ID; log phía server giữ chi tiết theo chính sách bảo vệ dữ liệu. Giới hạn độ dài `detail` và các field nhập từ client để tránh phản chiếu thông tin không an toàn.

## 10. Header đi cùng body và status: không thể thiết kế riêng lẻ

| Header | Khi nào cần chú ý | Sai lầm thường gặp |
| --- | --- | --- |
| `Content-Type` | Có representation JSON/PDF/Problem Details được gửi. | Ghi JSON trong body nhưng khai sai media type, hoặc hứa JSON khi không có content. |
| `Location` | `201 Created`, redirect, hoặc URI status job theo quy ước API. | Giả định `Location` ở `202` mặc nhiên có nghĩa “đã hoàn thành”. |
| `ETag` | Validator để cache hoặc kiểm soát ghi đồng thời khi áp dụng. | Tách ETag thành số version nghiệp vụ dù hợp đồng không nói vậy. |
| `Cache-Control` | Quy tắc lưu và sử dụng lại response. | Cache nhầm dữ liệu cá nhân hoặc hiểu `no-cache` là `no-store`. |
| `Retry-After` | Tình huống `429`, `503` và ngữ cảnh khác nếu được công bố. | Hiểu là request tiếp theo chắc chắn thành công. |
| `WWW-Authenticate` | Challenge khi `401 Unauthorized`. | Trả `401` mà không cung cấp thông tin xác thực theo quy tắc HTTP. |
| `Allow` | Response `405 Method Not Allowed`. | Thiếu danh sách method được phép. |
| `Content-Encoding` | Body có content coding như gzip. | Parse byte nén trực tiếp thành JSON. |
| `Vary` | Response khác nhau theo request fields liên quan. | Cache chọn sai representation theo locale hoặc encoding. |
| `X-Request-ID` hoặc trace context | Theo dõi request qua gateway/backend. | Coi tên field riêng này là chuẩn bắt buộc; log thông tin nhạy cảm. |

Khi body lỗi được phục vụ qua gateway, gateway có thể tự tạo `502`, `503` hoặc `504` và **không sử dụng cùng schema JSON của ứng dụng**. Client nên ưu tiên HTTP status, kiểm tra `Content-Type` rồi parse body nếu có; chuẩn bị fallback an toàn nếu response chứa HTML hay không có body.

### 10.1. Đừng phát header mâu thuẫn với việc không có body

Không thể “chuyển `204` thành JSON” bằng cách thêm `Content-Type: application/json` rồi nhét `{}` vào body. Với status cấm content, **content không được có**. Trên HTTP/1.1, việc gửi body trái quy tắc còn có thể gây lỗi framing khi client và proxy diễn giải các byte tiếp theo.

Đối với `HEAD`, header như `Content-Type` và `Content-Length` có thể mô tả nội dung mà GET tương ứng sẽ có; không vì thế mà HEAD có message body. Cần phân biệt ngữ nghĩa theo **method + status**, không chỉ nhìn một header.

## 11. Lựa chọn giữa JSON object, array, envelope và binary

Sau khi đã xác định có body, hãy chọn representation dựa trên **loại kết quả và nhu cầu consumer**.

| Representation | Khi thích hợp | Điều phải mô tả |
| --- | --- | --- |
| JSON object | Một resource hoặc kết quả có nhiều field. | Required/optional fields, kiểu, enum, nullable, đơn vị. |
| JSON array | Tập phần tử đơn giản, không cần metadata bổ sung. | Item schema, cách hiểu `[]`, thứ tự và tính ổn định. |
| JSON envelope | Collection có phân trang, tổng số, links hoặc metadata. | `items`, `page`, `nextCursor`, `total` khi có; cách biểu diễn rỗng. |
| JSON scalar/`null` | Kết quả có kiểu primitive hoặc optional theo hợp đồng. | Phân biệt không tìm thấy resource, field vắng mặt và null. |
| `application/problem+json` | Lỗi HTTP cần cấu trúc chuẩn theo RFC 9457. | `type`, status, extensions, thông tin an toàn. |
| PDF, ảnh hoặc dữ liệu nhị phân | Xuất tài liệu, tải tệp, nội dung media. | `Content-Type`, `Content-Disposition`, kích thước, range khi hỗ trợ. |
| Không có content | Một status/method không cho hoặc không cần body. | Client không được parse, response status/headers phải đủ ý nghĩa. |

Ví dụ endpoint xuất hóa đơn thành công có thể trả `200 OK` + `Content-Type: application/pdf` với byte PDF; client **không nên** gọi JSON parser chỉ vì các API khác trong cùng hệ thống trả JSON.

### 11.1. `null` khác field vắng mặt

Xét hai JSON:

```json
{"customerId":"C-19","phone":null}
```

```json
{"customerId":"C-19"}
```

Trường `phone: null` có thể có nghĩa “biết rõ là không có số điện thoại”, còn field vắng mặt có thể mang nghĩa “không công bố/không được phép đọc/chưa được cung cấp”, tùy contract. **Không thể suy các ý nghĩa đó chỉ từ cú pháp JSON**; phải nêu trong schema và tài liệu. Đối với partial update, một field `null` còn có thể mang ý nghĩa xóa giá trị trong một số media type như JSON Merge Patch.

### 11.2. Đừng dùng object rỗng để che thiếu dữ liệu

`{}` là JSON object hợp lệ, nhưng nếu contract yêu cầu `id`, `status` và `total`, response `200` + `{}` vẫn **vi phạm schema**. Tương tự, `200` + `null` không tự thay thế `404`; nếu API chủ đích dùng nullable result, phải định nghĩa rõ và kiểm tra với consumer.

## 12. Cache, ETag và 304: trường hợp không trả JSON mới

Lần đầu client đọc sản phẩm:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-01-v4"

{"id":"SKU-01","name":"Sách lập trình"}
```

Sau đó client gửi:

```http
GET /v1/products/SKU-01 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-01-v4"
```

Nếu validator còn khớp và điều kiện phù hợp:

```http
HTTP/1.1 304 Not Modified
ETag: "product-01-v4"
Cache-Control: public, max-age=60
```

**`304` không có content**, nên client/cache dùng representation cũ sau khi xác thực và cập nhật metadata theo RFC 9111. `304` không phải lỗi nghiệp vụ và cũng không phải `200` + `[]`.

Lựa chọn cache phải xem dữ liệu thay đổi nhanh đến đâu, quyền và tenant: danh mục công khai khác dữ liệu đơn hàng hoặc ví tiền. `Cache-Control: private` và `no-store` có tác dụng khác nhau; với nội dung nhạy cảm, xác định rõ shared cache có được phép lưu/tái sử dụng hay không.

**Một HTTP status có thể được cache theo quy tắc cụ thể, kể cả một số lỗi như `404`**. Không giả định mọi 4xx/5xx luôn không cache. Nếu response lỗi chứa nội dung nhạy cảm hoặc có thể gây stale nguy hiểm, hãy lựa chọn chính sách cache phù hợp.

## 13. Client đọc body an toàn: kiểm tra method, status, media type

Một HTTP client thường dễ mắc lỗi khi luôn gọi JSON parser:

```javascript
// Dễ lỗi với 204, HEAD, 304, content rỗng hoặc lỗi HTML từ gateway:
const data = await response.json();
```

Với `fetch` trong JavaScript, HTTP `404` và `500` **thường vẫn resolve thành đối tượng Response**. Promise chỉ reject trong một số lỗi mạng/abort; HTTP status cần đọc từ `response.status`. Ngoài ra, `response.ok` chỉ đúng với `2xx`, nên `304` cần nhánh riêng nếu API sử dụng conditional GET.

Đoạn minh họa dưới đây tập trung vào quyết định **có đọc body hay không**:

```javascript
async function requestJson(url, { method = "GET", headers = {}, ...options } = {}) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      method,
      headers: {
        Accept: "application/json, application/problem+json",
        ...headers,
      },
    });
  } catch (cause) {
    // Chưa có HTTP response để đọc status/body.
    throw new Error("Không nhận được HTTP response", { cause });
  }

  if (response.status === 304) {
    return {
      kind: "not-modified",
      status: 304,
      etag: response.headers.get("ETag"),
    };
  }

  const noBody =
    method.toUpperCase() === "HEAD" ||
    (response.status >= 100 && response.status < 200) ||
    response.status === 204 ||
    response.status === 205;

  let body = null;
  if (!noBody) {
    const raw = await response.text();
    if (raw.length > 0) {
      const contentType = (response.headers.get("Content-Type") ?? "").toLowerCase();
      const jsonType = contentType.includes("application/json") ||
        contentType.includes("application/problem+json");

      if (jsonType) {
        try {
          body = JSON.parse(raw);
        } catch (cause) {
          throw new Error("Response khai JSON nhưng body không hợp lệ", { cause });
        }
      } else {
        body = { nonJsonBody: raw.slice(0, 200) }; // Fallback demo, không log bí mật.
      }
    }
  }

  if (!response.ok) {
    const code = body && typeof body === "object" ? body.code : undefined;
    throw new Error(`HTTP ${response.status}: ${code ?? "request failed"}`);
  }

  return { kind: "response", status: response.status, body };
}
```

**Giới hạn của ví dụ:** Đây không phải HTTP client production hoàn chỉnh. Cần thêm timeout/abort policy, giới hạn kích thước response trước khi đọc toàn bộ vào RAM, kiểm tra schema, bảo vệ secrets, xử lý `application/*+json` theo media types đã công bố, binary/stream, retry và các trường hợp request thực tế. Đặc biệt, một `200` không body chỉ được hàm trên chấp nhận về mặt cú pháp: **nếu contract yêu cầu JSON object, consumer vẫn phải báo lỗi vi phạm hợp đồng**, không âm thầm xem đó là kết quả rỗng hợp lệ.

### 13.1. Không cho JSON parser quyết định ngữ nghĩa nghiệp vụ

Việc parse `{"items":[]}` thành object thành công không chứng minh hệ thống đã tra cứu thành công với dữ liệu thật. Client còn phải đọc `response.status`, kiểm tra schema, phân biệt `job.status` và HTTP status, sau đó quyết định luồng nghiệp vụ.

### 13.2. Không tự động retry chỉ vì không có body

Mất body do lỗi mạng **khác** với `204 No Content` hợp lệ. Khi client bị timeout sau POST tạo đơn, server có thể đã commit; thử lại mù quáng có thể tạo trùng. Với thao tác có side effect, cần idempotency key được provider hỗ trợ hoặc mã giao dịch để tra cứu/đối soát.

## 14. Mô tả response có body và không body bằng OpenAPI

Đoạn OpenAPI 3.1 dưới đây mô tả tường minh các trường hợp quan trọng cho một API đơn hàng. Đây là **đặc tả rút gọn để học**, chưa bao quát auth scheme, rate limit và toàn bộ nghiệp vụ production.

```yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
paths:
  /orders:
    get:
      summary: Liệt kê đơn theo quyền của caller
      responses:
        "200":
          description: Danh sách đơn; có thể rỗng
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/Order"
              examples:
                empty:
                  summary: Tập kết quả rỗng
                  value: []
    post:
      summary: Tạo đơn
      responses:
        "201":
          description: Đã tạo tài nguyên
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
  /orders/{orderId}:
    parameters:
      - name: orderId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Đọc một đơn
      responses:
        "200":
          description: Đơn tồn tại và caller được quyền đọc
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "404":
          description: Không tìm thấy hoặc không được tiết lộ
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
    delete:
      summary: Xóa đơn khi nghiệp vụ cho phép
      responses:
        "204":
          description: Đã xóa, không có response content
        "409":
          description: Đơn đang ở trạng thái không thể xóa
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id:
          type: string
        status:
          type: string
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
```

Lưu ý ở `"204"`: response **không có trường `content`**. Đây là cách mô tả ý định không trả body. `"200"` cho collection lại khai báo `array`, nên `[]` thuộc schema hợp lệ. `"404"` có `application/problem+json` để mô tả lỗi có body. Khi một status có thể trả nhiều media type, phải khai báo và làm rõ content negotiation.

**Không chỉ dựa vào OpenAPI để kiểm tra đúng nghiệp vụ.** Cần test trên server/gateway thật để xác minh status, headers, body, media type, phân quyền và tác động khi retry.

## 15. Tính tương thích: đổi body cũng có thể là breaking change

Một số thay đổi gây lỗi cho consumer dù endpoint và HTTP method không đổi:

| Thay đổi | Rủi ro |
| --- | --- |
| `GET /orders` từ `[]` đổi thành `204` khi rỗng | Client đang parse JSON array có thể gặp lỗi hoặc xử lý khác. |
| `GET /orders` từ array sang `{"items":[]}` | Mọi consumer dùng array trực tiếp phải đổi schema. |
| `404` chuyển thành `200` + `null` | Client/gateway/monitoring có thể hiểu lỗi thành thành công, logic retry/caching thay đổi. |
| `201` có `Location` chuyển thành `202` không có status URL | Client không biết tài nguyên cuối cùng hoặc cách theo dõi xử lý. |
| Lỗi `application/problem+json` đổi thành HTML | Client parse JSON thất bại; thường do proxy/gateway thay cách trả lỗi. |
| Mã lỗi máy đọc `ORDER_NOT_FOUND` đổi tên | Consumer dựa vào `code` có thể phân nhánh sai. |
| Response object bắt buộc chuyển một trường sang `null` | Client strict schema hoặc tính toán số có thể lỗi. |
| Bỏ `ETag`, `Cache-Control` hoặc `Retry-After` | Thay đổi behavior của cache, optimistic concurrency và retry. |

Khi cần thay hợp đồng, hãy kiểm kê consumer, dùng contract tests, có chính sách version/deprecation và phương án chuyển đổi. Thay đổi **bằng chứng về trạng thái** mà client sử dụng (status, body, metadata) quan trọng không kém thay đổi endpoint.

## 16. Bảo mật, độ tin cậy và hiệu năng của body phản hồi

### 16.1. Bảo mật

- Lỗi phân quyền không tiết lộ thông tin tài nguyên của tenant khác, kể cả qua `detail`, độ dài body hay timing dễ đoán.
- Response dữ liệu riêng tư dùng chính sách cache phù hợp, có thể `private` hoặc `no-store` theo mức nhạy cảm và nhu cầu sử dụng; không dùng shared cache tùy tiện.
- Không đưa token, secret, stack trace, dữ liệu thanh toán nhạy cảm vào body/log.
- Giới hạn kích thước lỗi validation để tránh phản chiếu payload quá lớn hoặc nguy hiểm.
- Với `401`, `WWW-Authenticate` có ý nghĩa protocol; `403` không tự động được giải quyết bằng việc retry cùng credential.

### 16.2. Độ tin cậy

- Client nhận **lỗi mạng không có HTTP response** phải xử lý khác với server trả `204` hợp lệ.
- Với `202`, theo dõi job đến trạng thái cuối; không đếm mọi `202` là nghiệp vụ thành công.
- Với `429`/`503`, xem `Retry-After`, backoff và deadline; với side effect, xem idempotency.
- Với `409`/`412`, xử lý xung đột và lấy lại trạng thái mới thay vì retry nguyên request vô hạn.
- Trên gateway, lỗi `502`/`504` có thể xuất hiện khác schema lỗi của service; cần fallback rõ và correlation ID.

### 16.3. Hiệu năng

- Collection lớn cần phân trang/cursor, giới hạn page size; không trả tất cả chỉ vì `200` cho phép JSON array.
- Dữ liệu ít đổi có thể dùng `ETag` và conditional GET để giảm payload; `304` không gửi representation mới.
- Khi phù hợp, cân nhắc nén content và truyền stream/binary; client phải xử lý `Content-Encoding` và `Content-Type` đúng.
- Tránh trả body rất lớn cho mọi `201`/PUT nếu consumer không cần, nhưng **đừng hy sinh tính sử dụng của hợp đồng** chỉ để tiết kiệm vài byte.

## 17. Bài tập tình huống

**Bài 1 — Collection rỗng.** Client gọi `GET /v1/orders?status=cancelled`. Không có đơn nào đáp ứng điều kiện, nhưng collection và tham số đều hợp lệ. Nên trả `200 []`, `204` hay `404`? Giải thích.

**Bài 2 — Resource không tồn tại.** `GET /v1/orders/ORD-NOT-FOUND` không tìm thấy ID. Vì sao `200` + `[]` có thể làm sai nghĩa? Đề xuất status và body lỗi.

**Bài 3 — Xóa tài nguyên.** `DELETE /v1/drafts/D-19` thành công, không cần trả tài nguyên. Một lập trình viên gửi `204` và `{}` sau dòng trống. Phần nào sai?

**Bài 4 — HTTP status và job status.** `GET /v1/report-jobs/JOB-17` trả `200` + `{"status":"failed"}`. Đây có phải là lỗi HTTP không? Làm sao để client biết job đã thất bại?

**Bài 5 — Giao dịch chưa hoàn tất.** `POST /v1/report-jobs` đưa công việc vào queue, sau đó trả `200` + `{"success":true}`. Có rủi ro gì? Nêu một response thay thế và cách lấy trạng thái cuối.

**Bài 6 — Error body.** Một API trả `HTTP 409` với `Content-Type: application/problem+json`, nhưng body có `"status":200` và `"detail"` chứa stack trace/SQL. Nêu các lỗi.

**Bài 7 — Conditional GET.** Client gửi `If-None-Match`; server trả `304`. Client có nên parse JSON từ body `304` không? Dữ liệu sản phẩm lấy từ đâu?

**Bài 8 — Thay hợp đồng.** Endpoint trước đây trả `200 []` khi collection không có phần tử. Nhóm backend muốn đổi sang `204` “cho nhẹ”. Tại sao đây có thể là breaking change dù HTTP đều biểu đạt thành công?

**Bài 9 — Quyết định parse.** `fetch` nhận `204` và `response.json()` bị lỗi. Bạn sẽ kiểm tra điều gì trước khi quy kết backend hỏng?

**Bài 10 — Chẩn đoán.** Client nhận `504 Gateway Timeout` dưới dạng HTML thay vì Problem Details của ứng dụng sau một `POST /payments`. Có thể suy ra payment chưa thực hiện không? Client nên xử lý thế nào?

<details>
<summary>Gợi ý đáp án</summary>

1. Thường `200 OK` + `[]` hoặc envelope với `items: []`. Collection tồn tại và truy vấn thành công; tập kết quả rỗng là dữ liệu hợp lệ, không phải lỗi.
2. Nên dùng `404 Not Found` theo hợp đồng, có thể kèm `application/problem+json` với type/code `ORDER_NOT_FOUND` nếu việc tiết lộ phù hợp quyền. `[]` dễ bị hiểu nhầm thành collection không có phần tử.
3. `204` không được có response content. Không gửi `{}`; client không parse JSON và server không được phát body ẩn sau header.
4. Không: HTTP GET đọc tài nguyên job thành công. Trường `status: "failed"` là trạng thái nghiệp vụ; client phải đọc field này và xử lý failureCode theo hợp đồng.
5. `200 success=true` có thể khiến client hiểu công việc đã hoàn tất. `202 Accepted` kèm `jobId`, URI theo dõi trạng thái và hướng dẫn polling/callback phù hợp hơn khi chỉ tiếp nhận xử lý.
6. HTTP status `409` không khớp field `status:200`; body lỗi chứa thông tin nội bộ nhạy cảm; cần sửa status member cho đúng và thay chi tiết bằng mã lỗi ổn định + thông điệp an toàn.
7. Không, `304` không có content. Cache/client dùng representation đã lưu hợp lệ sau revalidation và cập nhật metadata theo quy tắc.
8. Client parse array trên mọi `200` có thể gặp lỗi JSON khi nhận `204`; cấu trúc response và nhánh xử lý thay đổi. Cần đánh giá consumer, tài liệu và kế hoạch chuyển đổi.
9. Kiểm tra status trước: `204` hợp lệ không có body. Hành vi `response.json()` thất bại vì không có JSON để parse là điều dự đoán được; client cần nhánh no-body.
10. Không. `504` cho biết gateway không nhận upstream response đúng hạn, nhưng backend có thể đã xử lý payment. Cần idempotency key, operation/payment ID để tra cứu/đối soát, tránh retry mù quáng; parser lỗi HTML fallback không được che mất status.

</details>

## 18. Checklist cho API provider và consumer

1. **Phân biệt tình huống:** request thành công có tài nguyên, thành công không có content, tập kết quả rỗng, resource không tồn tại, lỗi validation/quyền, tác vụ đang xử lý.
2. **Chọn status trước body:** `200`, `201`, `202`, `204`, `304`, `4xx`, `5xx` phải phản ánh đúng ngữ nghĩa HTTP.
3. **Body đúng media type:** JSON object, array, envelope, Problem Details, binary hay không content — không kết hợp tùy tiện.
4. **Khai báo cả kết quả rỗng:** tập rỗng là `[]` hay `{"items":[]}`, trang rỗng và resource không tồn tại xử lý ra sao?
5. **Tuân theo no-body semantics:** `1xx`, `204`, `205`, `304`, response cho HEAD; không parse hay phát body trái quy tắc.
6. **Metadata đúng mục đích:** `Content-Type`, `Location`, `ETag`, `Cache-Control`, `Retry-After`, `WWW-Authenticate`, `Allow` khi áp dụng.
7. **Lỗi đủ để xử lý máy:** mã/type ổn định, detail không nhạy cảm; phân biệt HTTP status thực và business status.
8. **Lỗi mạng khác HTTP lỗi:** không có response khi DNS/TCP/TLS timeout; khi request có side effect, xác định kết quả trước khi retry.
9. **Tài liệu/kiểm thử:** OpenAPI mô tả schema theo từng status; contract tests xác minh body, header, cache, proxy và lỗi ngoài happy path.
10. **Khả năng tiến hóa:** thay `[]` thành `204`, đổi media type, bỏ body hoặc đổi mã lỗi phải được đánh giá như thay hợp đồng, không chỉ tối ưu nội bộ.

## 19. Tài liệu tham khảo và kết luận

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, representation, content, `HEAD`, `204`, `205`, `304`, `Location` và conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache policy, freshness, validators và sử dụng lại response.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): cấu trúc thông điệp, status line, header section và framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): cách truyền HTTP response bằng pseudo-header và frame/stream.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): `application/problem+json`, các trường chuẩn và extensions.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): mô tả response theo status, media type, header và schema.

**Điểm ghi nhớ:** **`200` + `[]`** là một tập kết quả hợp lệ nhưng rỗng; **`204`** là thành công không có content; **`404`** phản ánh tài nguyên không tìm thấy hoặc không được tiết lộ; **`202`** chỉ tiếp nhận xử lý; **`4xx/5xx`** mô tả thất bại HTTP và có thể đi kèm Problem Details. Chọn response body đúng nghĩa và nhất quán giúp consumer xử lý an toàn, tránh nhầm dữ liệu rỗng với lỗi và tránh quyết định retry sai trong tích hợp thực tế.
