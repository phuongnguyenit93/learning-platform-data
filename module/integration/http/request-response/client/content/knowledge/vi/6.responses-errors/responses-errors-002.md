# Phản hồi 200, 201, 202, 204 và khác biệt về kết quả xử lý

> **Chương:** Phản hồi và lỗi  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy trong ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử những tình huống mạng bất thường.  
> **Ngữ cảnh thực hành:** Java JDK `HttpClient`, Spring `RestClient` và `WebClient`.

## 1. Vì sao “đều là 2xx” chưa nói đủ về kết quả?

Một lời gọi HTTP thành công ở **tầng giao thức** chưa chắc có cùng ý nghĩa nghiệp vụ trong mọi trường hợp. Cùng nhận được trạng thái thuộc nhóm `2xx`, HTTP client có thể phải **đọc dữ liệu**, **ghi nhận tài nguyên mới**, **theo dõi công việc đang xử lý**, hoặc **chấp nhận không có response body**.

Ví dụ một hệ thống tích hợp đơn hàng:

```text
GET    /orders/42       -> 200 OK          Đọc được kết quả
POST   /orders          -> 201 Created     Đã tạo tài nguyên
POST   /reports         -> 202 Accepted    Đã nhận yêu cầu, xử lý tiếp
DELETE /orders/42       -> 204 No Content  Đã xử lý, không gửi nội dung
```

Đây là **bốn tình huống minh họa**, không phải quy tắc bắt buộc gắn mỗi method với một mã trạng thái. Tính đúng đắn còn phụ thuộc hợp đồng endpoint và trạng thái thực tế của thao tác.

| Mã trạng thái | Ý nghĩa HTTP cốt lõi | Kết quả xử lý tại thời điểm trả lời | Response body | Hành động thường gặp ở client |
| --- | --- | --- | --- | --- |
| **200 OK** | Yêu cầu đã thành công | Thành công theo ngữ nghĩa method; với GET thường trả biểu diễn tài nguyên | Có thể có; nội dung tùy method và hợp đồng; HEAD không gửi body | Đọc body nếu hợp đồng có, kiểm tra kiểu và schema |
| **201 Created** | Yêu cầu đã được thực hiện và dẫn đến tạo ít nhất một tài nguyên mới | Tài nguyên được báo là đã tạo; không đồng nghĩa toàn bộ quy trình phân tán về sau đã hoàn tất | Có thể có hoặc không | Lấy URI tài nguyên từ `Location` nếu có, xử lý representation/ID |
| **202 Accepted** | Yêu cầu được chấp nhận để xử lý | **Chưa hoàn tất** hoặc chưa bắt đầu thực hiện; kết quả cuối có thể thành công hoặc thất bại | Có thể có mô tả trạng thái và cách theo dõi | Ghi operation ID và theo dõi kết quả theo hợp đồng, không tự coi nghiệp vụ đã xong |
| **204 No Content** | Server đã thực hiện thành công yêu cầu và không có nội dung bổ sung để gửi | Thao tác được báo thành công, **không gửi representation body** | **Không được có message body** | Dựa vào status và metadata; không deserialize JSON từ body |

Điểm quan trọng nhất: **`201` khẳng định việc tạo tài nguyên theo ý nghĩa HTTP, `202` chỉ xác nhận tiếp nhận để xử lý, `204` xác nhận thành công nhưng không trả nội dung, còn `200` diễn đạt thành công với ý nghĩa thay đổi theo method**.

Sau bài này, bạn có thể:

- Diễn giải đúng `200`, `201`, `202`, `204` theo method và hợp đồng API.
- Xử lý `Location`, `ETag`, `Retry-After` và body mà không suy diễn sai.
- Thiết kế HTTP client cho công việc bất đồng bộ, polling, timeout và idempotency.
- Phân biệt thành công HTTP, thành công nghiệp vụ và trạng thái chưa xác định sau lỗi mạng.
- Xây mã và bộ kiểm thử thực tế với JDK `HttpClient`, Spring `RestClient` và `WebClient`.

## 2. 200 OK: thành công, nhưng “thành công của thao tác nào?”

`200 OK` có nghĩa request thành công. **Nội dung response phụ thuộc HTTP method và hợp đồng của API**. Mã `200` không đồng nghĩa với “trả một JSON object hợp lệ” trong mọi tình huống.

### 2.1. Với GET: thường là biểu diễn tài nguyên

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v3"
Cache-Control: private, max-age=0

{"id":"42","status":"PAID","amount":125000}
```

Client cần kiểm tra `Content-Type`, phân tích JSON, xác thực cấu trúc và áp dụng quy tắc nghiệp vụ. Nếu trả `200` nhưng body có schema sai, đó là **lỗi hợp đồng hoặc dữ liệu** ở góc nhìn client, mặc dù status HTTP vẫn là 200.

Với danh sách rỗng, một API thường trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Điều này khác với `404 Not Found` cho một tài nguyên được định danh mà không tồn tại. Việc chọn `200 []`, `204` hay `404` cho trường hợp cụ thể phải dựa trên thiết kế API, không thể đoán chỉ vì query trả về 0 bản ghi.

### 2.2. Với POST hoặc PUT: có thể là kết quả của hành động

```http
POST /v1/pricing/quote HTTP/1.1
Host: orders.example.test
Content-Type: application/json

{"productId":"P-10","quantity":3}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"total":450000,"currency":"VND"}
```

Đây là POST xử lý đồng bộ và trả kết quả tính giá, không nhất thiết tạo tài nguyên mới. Một lệnh PUT cập nhật tài nguyên hiện hữu cũng có thể trả `200` kèm biểu diễn mới của tài nguyên.

### 2.3. Với HEAD: 200 vẫn không mang body

`HEAD` có ngữ nghĩa gần GET nhưng response **không chứa message body**, kể cả khi server trả `200`. Các header có thể mô tả biểu diễn mà GET tương ứng sẽ trả.

```http
HEAD /v1/orders/42 HTTP/1.1
Host: orders.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-42-v3"
```

Vì vậy, câu “200 luôn có JSON body” là sai. Nếu client tái sử dụng cùng một decoder JSON cho HEAD và GET mà không xét method, có thể ném lỗi giải mã không cần thiết.

### 2.4. 200 có nghĩa nghiệp vụ đã hoàn tất chưa?

Đối với endpoint đồng bộ báo “thanh toán đã hoàn tất”, `200` có thể biểu thị kết quả cuối **nếu hợp đồng định nghĩa như vậy**. Nhưng một endpoint theo dõi job hoàn toàn có thể trả:

```http
GET /v1/operations/op-123 HTTP/1.1
Host: jobs.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"operationId":"op-123","state":"RUNNING"}
```

Ở đây **GET tài nguyên trạng thái đã thành công**, còn *job* vẫn đang chạy. Không được suy luận “nhận 200 nghĩa là job đã thành công” khi chính payload nói `RUNNING`. HTTP status mô tả **kết quả của HTTP request hiện tại**, không tự bảo đảm mọi nghiệp vụ mà body nhắc đến đã xong.

## 3. 201 Created: tài nguyên đã được tạo

`201 Created` cho biết request đã được thực hiện và dẫn đến tạo **một hoặc nhiều tài nguyên mới**. Nó xuất hiện phổ biến sau POST tạo tài nguyên hoặc PUT tạo mới tại URI chưa có, nhưng không bị giới hạn ở một method duy nhất.

### 3.1. Ví dụ tạo đơn hàng

```http
POST /v1/orders HTTP/1.1
Host: orders.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: 3a0c6394-6a1d-4baa-9e11-c5c7b3dca8ad

{"productId":"P-10","quantity":2}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/8431
Content-Type: application/json
ETag: "order-8431-v1"

{"id":"8431","productId":"P-10","quantity":2,"status":"NEW"}
```

Trong ví dụ:

- `Location` nhận diện tài nguyên chính được tạo. Giá trị có thể là **URI tương đối**, phải được giải quyết so với ngữ cảnh response khi cần.
- Body là biểu diễn mà API **chọn** trả; `201` **không bắt buộc phải có JSON body**.
- `ETag` có thể giúp client thao tác cập nhật có điều kiện sau này.
- `Idempotency-Key` là header theo hợp đồng của API minh họa; chỉ có tác dụng chống tạo trùng khi **server thực sự hỗ trợ và lưu/kiểm tra khóa**.

Nếu `201` không có `Location`, theo ngữ nghĩa HTTP, tài nguyên chính được tạo sẽ được xác định bằng URI đích của request. Tuy nhiên, với API `POST /orders` tạo tài nguyên có ID server cấp, **thiếu `Location` và thiếu ID trả về có thể là vấn đề của hợp đồng API**: client khó tìm đơn vừa tạo. Hãy kiểm tra contract và làm rõ, đừng tự đoán `/orders/{id}`.

### 3.2. 201 nói chính xác điều gì về “đã hoàn tất”?

`201` thể hiện server **xác nhận việc tạo tài nguyên**. Tuy nhiên, một quy trình phân tán có thể còn các bước độc lập:

```text
POST /orders
  -> Lưu tài nguyên Order          (201 Created)
  -> Gửi email xác nhận          (có thể chạy nền)
  -> Đẩy dữ liệu tìm kiếm         (có thể eventual consistency)
  -> Tính điểm khách hàng        (có thể thực hiện sau)
```

Nếu API cam kết tạo Order đồng bộ, `201` không chứng minh mọi bước email/tìm kiếm/điểm thưởng đều đã hoàn tất. Client chỉ có thể dựa vào **điều mà endpoint cam kết đã tạo và trạng thái trả về**, không suy diễn thêm về các hệ thống phụ thuộc.

Một tình huống tinh tế: endpoint tạo **tài nguyên công việc** `/operations/op-123` và trả `201` vì *bản ghi operation* đã được tạo. Việc xử lý nền mà operation đại diện vẫn có thể đang chờ. Do vậy, phải luôn hỏi: **201 đã tạo tài nguyên nào?** Nếu là job resource, đó không đồng nghĩa kết quả nghiệp vụ của job đã có.

### 3.3. Location không phải lệnh tự động gọi tiếp

`Location: /v1/orders/8431` giúp nhận diện URI, nhưng client chỉ thực hiện GET tiếp nếu use case cần và hợp đồng cho phép. Giá trị `Location` có thể là URI tuyệt đối hoặc tương đối.

Khi server nằm sau proxy/gateway, một `Location` có host khác mong đợi có thể đến từ cấu hình external URL sai hoặc một endpoint thật sự khác. **Không tự động gửi credential đến mọi host được nêu trong Location**: kiểm tra scheme, host, port/allowlist và phạm vi token trước khi gọi tiếp.

## 4. 202 Accepted: đã nhận để xử lý, chưa phải kết quả cuối

`202 Accepted` có ý nghĩa rất khác `201`: request đã được **chấp nhận để xử lý**, nhưng việc xử lý chưa hoàn tất. Đây là response **không ràng buộc bảo đảm kết quả cuối cùng**: công việc có thể về sau thất bại, bị hủy hoặc không thực thi được. HTTP không gửi một response thứ hai cho cùng request để “đổi 202 thành 201” sau vài phút.

### 4.1. Ví dụ yêu cầu tạo báo cáo chạy nền

```http
POST /v1/reports HTTP/1.1
Host: reports.example.test
Content-Type: application/json
Accept: application/json
Idempotency-Key: 69159e50-3d6d-4cc7-89e9-826e77f0bf64

{"from":"2026-01-01","to":"2026-01-31","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-123
Content-Type: application/json
Cache-Control: no-store
Retry-After: 3

{"operationId":"op-123","state":"QUEUED",
 "statusUrl":"/v1/operations/op-123"}
```

Trong **hợp đồng minh họa**, `Location` và `statusUrl` trỏ đến nơi client có thể theo dõi công việc. `Retry-After: 3` được API sử dụng như gợi ý đợi trước lần kiểm tra tiếp theo; đây là lựa chọn của API, **không phải header bắt buộc cho mọi 202**. Khi xử lý thực tế, hãy đọc quy tắc polling của nhà cung cấp, không tự áp một tần suất mặc định cho mọi endpoint.

### 4.2. Luồng xử lý bất đồng bộ hoàn chỉnh

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP client / Caller
    participant A as API tiếp nhận
    participant W as Worker xử lý nền
    C->>A: POST /reports (Idempotency-Key)
    A->>W: Giao công việc
    A-->>C: 202 Accepted + operationId / statusUrl
    Note over C,A: Client lưu operationId, áp deadline và polling policy
    loop Chỉ khi chưa có kết quả cuối
        C->>A: GET /operations/op-123
        A-->>C: 200 OK + state: QUEUED / RUNNING
    end
    W-->>A: Báo kết quả SUCCEEDED hoặc FAILED
    C->>A: GET /operations/op-123
    A-->>C: 200 OK + state: SUCCEEDED + resultUrl
    opt Cần lấy tài nguyên kết quả
        C->>A: GET /reports/rep-456
        A-->>C: 200 OK + nội dung báo cáo / metadata
    end
```

Ở sơ đồ, các response `200` từ endpoint `/operations` chỉ chứng tỏ **truy vấn trạng thái thành công**, không phải job hoàn tất. Client phải đọc `state` của operation. Một API khác có thể báo trạng thái bằng webhook, callback, event bus hoặc `303 See Other` để dẫn tới kết quả; không có một hợp đồng polling chung cho toàn bộ HTTP.

### 4.3. Thiết kế tài nguyên theo dõi công việc

Ví dụ một contract dễ dùng:

| Trường | Ví dụ | Công dụng |
| --- | --- | --- |
| `operationId` | `op-123` | Định danh bền vững của công việc |
| `state` | `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED` | Phân biệt trạng thái trung gian và kết thúc |
| `statusUrl` | `/v1/operations/op-123` | Điểm kiểm tra tiến độ |
| `resultUrl` | `/v1/reports/rep-456` | URI lấy kết quả sau khi thành công |
| `error.code` | `SOURCE_UNAVAILABLE` | Lỗi cuối nếu công việc thất bại, không chứa bí mật |
| `updatedAt` | ISO-8601 timestamp | Giúp quan sát lần thay đổi gần nhất |
| `expiresAt` | ISO-8601 timestamp | Cho biết khi nào operation/result có thể bị xóa |

Các field trên là **gợi ý thiết kế API**, không phải schema tiêu chuẩn của `202`. Bên cung cấp có thể trả cấu trúc khác. Quan trọng là caller phân biệt được **đang chờ / thành công / thất bại / bị hủy** và biết khi nào phải dừng polling.

### 4.4. Retry POST khi mất response 202 có an toàn?

Giả sử server **đã xếp công việc vào queue** nhưng kết nối đứt trước khi caller nhận `202`. Caller không biết job đã tồn tại hay chưa. Nếu gửi lại POST một cách mù quáng, có thể tạo **hai job**. Cách xử lý:

1. Dùng `Idempotency-Key` nếu endpoint **có triển khai** cơ chế nhận diện và lưu kết quả theo khóa.
2. Nếu có mã giao dịch do caller cấp và API hỗ trợ tra cứu, kiểm tra trạng thái bằng mã đó.
3. Chỉ retry POST theo chính sách giới hạn, deadline, backoff và hợp đồng idempotency cụ thể.
4. Không coi connect/read timeout hoặc mất phản hồi là bằng chứng server chưa tiếp nhận request.

Nếu API không có cách xác định một yêu cầu đã được nhận hay chưa, phải coi kết quả là **chưa xác định (outcome unknown)** và xử lý nghiệp vụ/đối soát tương ứng.

### 4.5. Polling có giới hạn

Một client tin cậy **không nên GET status liên tục trong vòng lặp không nghỉ**. Cần:

- Tôn trọng `Retry-After` hoặc khoảng kiểm tra do API quy định; có backoff và jitter khi phù hợp.
- Đặt **deadline tổng** cho việc hoàn tất công việc, khác với HTTP timeout của từng request polling.
- Dừng khi đạt trạng thái kết thúc, khi hết deadline, khi bị hủy hoặc khi điều kiện xác thực không còn hợp lệ.
- Phân loại `404` khi poll: operation chưa sẵn sàng, không tồn tại hoặc đã hết hạn có thể khác nhau tùy contract; đừng tự quyết định retry vô hạn.
- Giữ operation ID và correlation/trace ID để điều tra; không dùng những ID duy nhất này làm metric label có cardinality không giới hạn.
- Xem xét `429`, `503` và nghẽn mạng khi lựa chọn tốc độ polling.

## 5. 204 No Content: thành công và không có nội dung phản hồi

`204 No Content` báo server đã xử lý thành công request và không có nội dung bổ sung để đưa vào **response message body**.

Ví dụ xóa một tài nguyên:

```http
DELETE /v1/sessions/42 HTTP/1.1
Host: identity.example.test
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 204 No Content
Cache-Control: no-store
```

Sau dòng kết thúc header, **không có body**. Với HTTP/1.1, response 204 kết thúc ở cuối header section, không có phần nội dung JSON, không có `null`, `{}`, `[]` hoặc dòng báo “ok” ẩn trong body.

### 5.1. 204 có thể đi cùng ETag

```http
PUT /v1/preferences/42 HTTP/1.1
Host: settings.example.test
Content-Type: application/json
If-Match: "prefs-v2"

{"theme":"dark"}
```

```http
HTTP/1.1 204 No Content
ETag: "prefs-v3"
```

Server xác nhận cập nhật thành công nhưng không gửi representation; `ETag` có thể cho biết entity tag của biểu diễn mới và hỗ trợ update có điều kiện sau này. **Không được suy luận “204 nghĩa là không có header”**: 204 vẫn có thể chứa metadata hợp lệ.

Ngược lại, theo quy tắc HTTP, **server không được gửi `Content-Length` trong response 204**, kể cả `Content-Length: 0`. Đừng tạo một payload rồi chỉ đổi status sang 204; framework/transport có thể loại bỏ body hoặc xử lý không nhất quán. Response 204 cũng không có trailer section.

### 5.2. 204 khác 200 với body rỗng như thế nào?

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2

[]
```

Khác với:

```http
HTTP/1.1 204 No Content
```

Trường hợp đầu tiên cung cấp **biểu diễn JSON là một danh sách rỗng**; trường hợp thứ hai **không cung cấp biểu diễn**. Client không thể lấy từ response 204 một danh sách rỗng, object mặc định hay thông tin tài nguyên đã bị xóa nếu hợp đồng không quy định rõ. Việc “tự chuyển 204 thành `[]`” có thể che lấp lỗi hợp đồng.

Nếu server dùng 204 cho GET một collection không có phần tử, client và server phải thống nhất rằng đây là lựa chọn cố ý. Nhiều API chọn `200 []` để giữ cùng schema và giảm nhánh xử lý.

### 5.3. DELETE trả 204 có nghĩa gì?

Nếu contract định nghĩa DELETE đồng bộ và trả 204, caller có thể coi thao tác xóa theo **cam kết của endpoint** đã thành công. Tuy nhiên:

- Không nhất thiết chứng minh dữ liệu đã biến mất khỏi mọi read replica, cache hoặc hệ thống tìm kiếm ngay lập tức.
- Server có thể thiết kế DELETE idempotent và trả 204 kể cả khi tài nguyên đã không tồn tại; API khác có thể trả 404. Cần đọc hợp đồng.
- Nếu xóa chạy nền, `202 Accepted` thường diễn đạt rõ rằng yêu cầu đã được nhận nhưng chưa xong, thay vì dùng 204 để ngầm báo đang xử lý.

**204 không đồng nghĩa “chẳng có gì xảy ra”**; nó có nghĩa không có **response content**.

## 6. Bảng đối chiếu theo HTTP method

Không thể quyết định response code chỉ từ method. Bảng sau là cách chọn thường gặp khi server thiết kế API, kèm điểm client cần kiểm tra.

| Method và mục tiêu | Mã thường hợp lý | Khi nào dùng? | Lưu ý |
| --- | --- | --- | --- |
| `GET /orders/42` đọc đơn | `200` | Có biểu diễn đơn hàng | `200` không hứa body có schema chuẩn nếu API sai hợp đồng; HEAD là trường hợp khác |
| `HEAD /orders/42` kiểm tra metadata | `200` | Tài nguyên tồn tại và HEAD thành công | Không gửi message body dù 200 |
| `POST /orders` tạo đơn đồng bộ | `201` | Đã tạo resource Order | Nên trả URI/ID, có thể kèm representation |
| `POST /price/quote` tính kết quả | `200` | Thực hiện xử lý đồng bộ và trả kết quả | Không cần tạo tài nguyên |
| `POST /reports` tạo báo cáo nền | `202` | Đã chấp nhận xử lý nhưng chưa hoàn tất | Cần hợp đồng theo dõi/nhận kết quả sau |
| `PUT /preferences/42` cập nhật và trả representation | `200` | Đã áp dụng thay đổi và gửi representation | Có thể kèm ETag |
| `PUT /preferences/42` cập nhật không trả body | `204` | Đã cập nhật thành công | Không deserialize body; có thể có ETag |
| `PUT /preferences/42` tạo mới | `201` | Trước đó chưa có resource và nay được tạo | Cần mô tả resource đã tạo |
| `DELETE /sessions/42` xóa đồng bộ | `204` hoặc `200` | 204 nếu không cần response content; 200 nếu trả kết quả | Thống nhất chính sách khi tài nguyên không tồn tại |
| `DELETE /accounts/42` yêu cầu xóa lâu | `202` | Chấp nhận xóa nền, chưa hoàn tất | Phải theo dõi trạng thái cuối |

Một thao tác cũng có thể trả mã khác do precondition, auth, concurrency hoặc throttling. Ví dụ `412 Precondition Failed` khi `If-Match` không khớp, `409 Conflict` khi xung đột nghiệp vụ, `429 Too Many Requests` khi vượt quota; **không ép tất cả response thành 2xx** chỉ vì request đã tới server.

## 7. Header quyết định cách diễn giải kết quả

### 7.1. Location

| Trạng thái | Ý nghĩa thường gặp của `Location` |
| --- | --- |
| `201 Created` | URI nhận diện **tài nguyên chính vừa được tạo** |
| `202 Accepted` | Nếu API thiết kế như vậy: URI của tài nguyên theo dõi trạng thái hoặc operation |
| `200 OK` / `204 No Content` | Không có quy tắc buộc phải trả `Location` chỉ vì thành công |

`Location` là header HTTP đã chuẩn hóa, nhưng **202 không bắt buộc phải có Location**. Nếu không có cách theo dõi kết quả, hợp đồng API phải mô tả cơ chế khác (webhook, event, truy vấn bằng mã giao dịch) hoặc chấp nhận caller không thể biết kết cục.

Client nên resolve URI tương đối dựa trên response URI thực tế, rồi kiểm tra authority/allowlist trước khi tự gọi tiếp. `Location` có thể là dữ liệu do server/gateway tạo, không tự động được phép dùng để gửi token đến miền khác.

### 7.2. Content-Type

`Content-Type: application/json` mô tả representation có trong body. Với `200`, `201` hoặc `202` có body JSON, client nên kiểm tra media type và schema. Với `204` **không có message body**, không nên ép JSON parser chạy chỉ vì một response object có trường body rỗng hoặc metadata content type bất thường.

Header `Accept: application/json` của request chỉ bày tỏ dạng response mong muốn; nó không bảo đảm server sẽ luôn trả JSON ở mọi status hoặc mọi tình huống lỗi.

### 7.3. ETag và các yêu cầu có điều kiện

`ETag` biểu diễn phiên bản/cấu trúc định danh của một selected representation theo HTTP. Nó có thể xuất hiện sau một GET 200 hoặc khi server trả metadata hợp lệ cho cập nhật/tạo mới, kể cả 204. Client có thể dùng giá trị này với `If-Match` khi cập nhật có điều kiện, theo hợp đồng API.

```http
PATCH /v1/preferences/42 HTTP/1.1
Host: settings.example.test
If-Match: "prefs-v3"
Content-Type: application/json

{"theme":"light"}
```

Khi precondition không còn đúng, server có thể trả `412 Precondition Failed`. Không mặc định retry bằng cách bỏ `If-Match`, vì làm vậy có thể ghi đè thay đổi của người khác.

### 7.4. Retry-After

`Retry-After` có thể chỉ số giây cần đợi hoặc một ngày giờ HTTP hợp lệ. Các response thường cần chú ý gồm `429`, `503` và một số redirect; một số API **cũng dùng** header này để hướng dẫn polling sau `202`. Đừng mặc định rằng 202 luôn có `Retry-After` hoặc chỉ số đó là thời gian công việc **sẽ hoàn tất**.

Nếu API dùng `Retry-After` cho việc kiểm tra trạng thái, client phải kết hợp với deadline, rate limit và chính sách backoff. Thời gian chờ là gợi ý/chính sách của bên cung cấp, không bảo đảm sẵn có kết quả ở lần poll kế tiếp.

### 7.5. Cache-Control

Không được kết luận mọi `2xx` đều được cache hoặc đều không được cache. HTTP cacheability phụ thuộc method, status, headers và chính sách cache. Ví dụ `200` có thể cache theo điều kiện, còn `204` có thể được lưu heuristically trong các trường hợp thích hợp. Dữ liệu đơn hàng/công việc có chứa thông tin cá nhân hoặc trạng thái động thường cần chính sách như `private` hoặc `no-store` theo yêu cầu bảo mật và tính mới.

Đặc biệt, `GET /operations/op-123` cần tránh cache trạng thái `RUNNING` quá lâu khiến client tưởng job chưa xong. `Cache-Control: no-store` trong các ví dụ là **lựa chọn của API**, không phải header bắt buộc bởi mã `202` hay `200`.

## 8. Phân biệt kết quả HTTP, kết quả nghiệp vụ và kết quả chưa biết

Ba lớp kết quả không đồng nghĩa:

1. **Kết quả giao thức:** nhận được status, headers và body hợp lệ hay xảy ra lỗi trước khi có response?
2. **Kết quả của HTTP request:** server báo 200, 201, 202, 204 hoặc lỗi HTTP khác theo ngữ nghĩa method.
3. **Kết quả nghiệp vụ cuối:** đơn hàng có được tạo/chấp nhận/thanh toán không? Job tạo báo cáo đã thành công chưa? Tác vụ nền có thất bại không?

```mermaid
flowchart TD
    A["HTTP client thực hiện request"] --> B{"Có HTTP response hợp lệ?"}
    B -- "Không: timeout/reset/TLS..." --> U["Kết quả chưa xác định<br/>cần đối soát nếu có side effect"]
    B -- "Có" --> C{"Status là gì?"}
    C -- "200" --> D["Thành công theo method<br/>đọc representation/hợp đồng"]
    C -- "201" --> E["Tài nguyên được tạo<br/>lấy Location/ID nếu có"]
    C -- "202" --> F["Đã chấp nhận<br/>theo dõi kết quả cuối"]
    C -- "204" --> G["Đã xử lý thành công<br/>không đọc body"]
    C -- "4xx/5xx" --> H["Phân loại lỗi/status<br/>theo hợp đồng và chính sách"]
```

### 8.1. 2xx nhưng payload là lỗi nghiệp vụ

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"success":false,"error":{"code":"OUT_OF_STOCK"}}
```

Theo giao thức, request nhận 200. Nhưng **theo hợp đồng ứng dụng**, nghiệp vụ báo không thành công. Nếu API được thiết kế như vậy, client phải đọc field `success` và `error`. Tuy nhiên, kiểu “trả 200 cho mọi lỗi” dễ làm sai số liệu, gây khó cho cache, retry, monitoring và hệ sinh thái HTTP. Khi thiết kế API mới, nên sử dụng mã HTTP phù hợp với loại lỗi, đồng thời có error body có cấu trúc.

Ngược lại, một body `{"status":"DONE"}` trả kèm 202 từ một API có hợp đồng lạ không tự làm response 202 trở thành 200. **Ý nghĩa status và contract phải nhất quán**; nếu mâu thuẫn cần xác minh tài liệu hoặc sửa phía server.

### 8.2. Lỗi mạng sau khi server đã xử lý

```mermaid
sequenceDiagram
    participant C as Caller
    participant H as HTTP client
    participant S as Server
    C->>H: POST /orders
    H->>S: Request đã gửi
    S->>S: Tạo order 8431
    S-->>H: 201 Created + Location
    Note over H,C: Response bị mất / timeout
    H--xC: IOException / timeout
```

Caller **không nhận được 201**, nhưng điều đó **không chứng minh** resource chưa được tạo. Trạng thái cần quản lý là **outcome unknown**. Giải pháp có thể là idempotency key, client-generated request ID được server hỗ trợ tra cứu, hoặc đối soát giao dịch. Chỉ tự động retry POST sau timeout có thể gây tạo trùng.

Với `202`, lỗi tương tự còn có thể tạo nhiều job nếu request được chấp nhận trước khi phản hồi bị mất. Ngay cả với `204` của DELETE, timeout cũng không chứng minh xóa chưa được thực hiện.

### 8.3. Status code là kết quả của một endpoint, không phải toàn bộ workflow

Giả sử ứng dụng dùng ba lời gọi:

```text
POST /orders             -> 201 Created
POST /payments            -> 202 Accepted
GET /payments/operations  -> 200 OK + state: FAILED
```

Đơn hàng có thể đã được tạo, lệnh thanh toán đã được tiếp nhận, nhưng thanh toán cuối cùng **thất bại**. Nếu hệ thống chỉ đếm `201` và `202` thành “giao dịch thành công”, dashboard sẽ báo sai. Cần đo thành công cuối cùng của workflow riêng với HTTP response latency/success rate.

## 9. Thực hành JDK HttpClient: phân nhánh theo status và header

Ví dụ Java 11+ gọi API tạo đơn hàng. Host và token chỉ minh họa; đoạn mã không nên được chạy với endpoint giả trong tài liệu. Nó chủ động **không bật tự động redirect** để tránh gửi credential đến nơi không dự kiến.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Optional;

public final class OrderCreationClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public void createOrder(String json, String accessToken,
                            String idempotencyKey)
            throws IOException, InterruptedException {

        URI endpoint = URI.create(
                "https://orders.example.test/v1/orders");

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + accessToken)
                .header("Idempotency-Key", idempotencyKey)
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        int status = response.statusCode();

        if (status == 200) {
            // Thành công; ý nghĩa body phụ thuộc contract.
            System.out.println("Completed: " + response.body());
        } else if (status == 201) {
            Optional<String> location =
                    response.headers().firstValue("Location");
            location.ifPresent(value -> {
                URI createdUri = response.uri().resolve(value);
                // Chỉ sử dụng createdUri sau khi kiểm tra
                // scheme/host/allowlist và phạm vi credential.
                System.out.println("Created at: " + createdUri);
            });
        } else if (status == 202) {
            // Không coi thao tác nghiệp vụ đã hoàn tất.
            String monitorUrl = response.headers()
                    .firstValue("Location")
                    .orElse("(see response contract)");
            System.out.println("Accepted; monitor: " + monitorUrl);
        } else if (status == 204) {
            // Không giải mã body; lấy status/headers làm kết quả.
            System.out.println("Completed without response content");
        } else {
            // Có thể là 4xx/5xx; phân loại theo API contract.
            throw new IOException(
                    "Order API returned HTTP " + status);
        }
    }
}
```

**Giới hạn có chủ đích của ví dụ:**

- `HttpClient.send` trả `HttpResponse` đối với HTTP 4xx/5xx; nó không tự ném lỗi chỉ vì status. Các lỗi mạng, TLS hoặc timeout được biểu diễn qua exception riêng.
- `BodyHandlers.ofString()` thích hợp để minh họa khi response có thể chứa body text; trong thực tế nên xác thực `Content-Type`/schema và giới hạn kích thước body. `204` không được giả định có JSON để parse.
- `response.uri().resolve(...)` cho phép giải quyết `Location` tương đối; không biến URI được trả về thành mục tiêu tin cậy một cách tự động.
- `202` chỉ nhận được URL theo dõi nếu contract cung cấp; đoạn mã chưa triển khai polling, deadline tổng, backoff và persistence của operation ID.
- Nếu endpoint không hỗ trợ `Idempotency-Key`, việc tự thêm header không làm retry POST an toàn; header có thể cần bỏ hoặc đổi theo hợp đồng thực tế.
- **Không log access token hay toàn bộ body nhạy cảm.** Các lệnh `System.out` chỉ để diễn giải trong bài; ứng dụng thực cần logging có redaction và correlation ID.

Một client thực tế nên trả về một **kiểu kết quả miền nghiệp vụ** như `Completed`, `Created(location)`, `Accepted(operationId)`, `DoneNoContent` hoặc `UpstreamError` thay vì chỉ in ra màn hình. Caller khi đó không cần hiểu chi tiết `HttpResponse`.

## 10. Spring RestClient: giữ lại status và headers

Trong Spring Framework 6.1+, `RestClient` dùng fluent API đồng bộ. Điểm cần lưu ý: `retrieve()` thường tự báo lỗi bằng exception cho 4xx/5xx. Muốn xử lý cả status, header và body của response thành công, có thể nhận `ResponseEntity`.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class SpringOrderClient {
    private final RestClient rest = RestClient.create(
            "https://orders.example.test");

    public void create(String payload, String token, String key) {
        ResponseEntity<String> response = rest.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set("Idempotency-Key", key);
                })
                .body(payload)
                .retrieve()
                .toEntity(String.class);

        int code = response.getStatusCode().value();

        if (code == 201) {
            // URI có thể null nếu server không cung cấp Location.
            System.out.println("Created: "
                    + response.getHeaders().getLocation());
        } else if (code == 202) {
            System.out.println("Accepted; follow API workflow");
        } else if (code == 204) {
            // getBody() thường là null khi không có body.
            System.out.println("No response body by contract");
        } else if (code == 200) {
            System.out.println("Completed; validate response body");
        }
    }
}
```

Trong trường hợp chỉ cần xác minh trạng thái mà không cần body, `toBodilessEntity()` có thể phù hợp. Tuy nhiên, không nên dùng một API chỉ để lấy body rồi bỏ mất status khi cần phân biệt 200/201/202/204.

**Chi phí cấu hình vẫn tồn tại:** `RestClient` dùng một `ClientHttpRequestFactory`/transport cụ thể để thực hiện kết nối. Timeout, proxy, TLS và pool không tự nhiên đúng chỉ vì code ngắn. Phải cấu hình theo hệ thống và kiểm thử bằng request thật; điều chỉnh status handler nếu muốn lỗi 4xx/5xx được ánh xạ sang kiểu lỗi nghiệp vụ riêng.

## 11. Spring WebClient: đừng đánh đồng Mono hoàn tất với job hoàn tất

`WebClient` trả dữ liệu qua Reactor. `Mono` hoàn tất khi **trao đổi HTTP mà nó biểu diễn** đã xong, không phải khi một job bất đồng bộ đã đạt trạng thái `SUCCEEDED` sau phản hồi 202.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveReportClient {
    private final WebClient web = WebClient.create(
            "https://reports.example.test");

    public Mono<ResponseEntity<String>> submit(String json,
                                               String token,
                                               String key) {
        return web.post()
                .uri("/v1/reports")
                .contentType(MediaType.APPLICATION_JSON)
                .headers(headers -> {
                    headers.setBearerAuth(token);
                    headers.set("Idempotency-Key", key);
                })
                .bodyValue(json)
                .retrieve()
                .toEntity(String.class);
    }
}
```

Khi `submit(...)` phát ra `ResponseEntity` với status `202`, publisher của **lần gọi POST** đã hoàn tất thành công; client vẫn phải theo dõi operation theo hợp đồng API. Nếu `204`, `toEntity(String.class)` vẫn giúp lấy status và headers, còn body thường là `null`. Nếu chỉ gọi `bodyToMono(MyDto.class)` cho mọi response, một 204 có thể hoàn thành **không phát giá trị**; không nên tự coi đó là lỗi decode.

Nếu cần thay đổi cách đọc body dựa trên status, `exchangeToMono(...)` cho phép chọn đường giải mã/giải phóng body phù hợp. Với `retrieve()`, WebClient mặc định chuyển nhiều 4xx/5xx thành error signal; không được nhầm error signal này với lỗi mạng, cũng không được retry vô hạn trên mọi exception.

Trên luồng reactive:

- Không dùng `block()` trong event-loop để chờ job hoàn tất.
- Dùng chuỗi xử lý bất đồng bộ và operator timeout/backoff khi cần, gắn **deadline tổng** cho workflow.
- Khi caller hủy subscription hoặc mất kết nối, **không mặc định** server đã hủy công việc tạo báo cáo; cần hợp đồng hủy operation riêng.
- Propagate tracing/correlation qua các lần poll và retry, nhưng không đưa operation ID/trace ID làm metric tag có cardinality lớn.

## 12. Mapping kết quả: đừng để caller phải đoán

Một ứng dụng tích hợp thường cần chuẩn hóa response trước khi trả lên tầng nghiệp vụ:

| HTTP observation | Kết quả adapter gợi ý | Caller nên làm gì? |
| --- | --- | --- |
| `200` với body đúng contract | `Completed(result)` | Dùng kết quả; kiểm tra trạng thái nghiệp vụ nếu payload mô tả job |
| `201` | `Created(resourceUri, resource)` | Lưu ID/URI tạo mới và dùng tiếp theo nhu cầu |
| `202` | `Accepted(operationId, statusUrl)` | Lưu operation; theo dõi kết quả cuối, không xác nhận job đã xong |
| `204` | `CompletedWithoutContent` | Xác nhận thành công; không đọc representation |
| `400` / `422` | `InvalidRequest(details)` | Sửa dữ liệu; thường không retry y nguyên |
| `401` / `403` | `UnauthorizedOrForbidden` | Kiểm tra credential, quyền và policy |
| `404` | `NotFound` | Xử lý theo ngữ cảnh tài nguyên hoặc operation |
| `409` / `412` | `ConflictOrPreconditionFailed` | Giải quyết xung đột/phiên bản, không ép retry |
| `429` | `RateLimited(retryAfter)` | Throttle/backoff có giới hạn |
| `502` / `503` / `504` | `UpstreamUnavailable` | Retry có điều kiện theo idempotency, deadline và hợp đồng |
| Timeout/reset không có response | `OutcomeUnknown` nếu request có side effect | Đối soát/idempotency thay vì khẳng định thất bại |
| `200` với JSON sai schema | `InvalidUpstreamResponse` | Báo lỗi hợp đồng; không coi body không hợp lệ là thành công |

Tên kiểu trên chỉ là **mô hình kết quả minh họa**, không phải API có sẵn của JDK hoặc Spring. Ở hệ thống thật, cần gắn với mô hình domain, mục tiêu nghiệp vụ và điều kiện retry cụ thể.

### 12.1. Không retry mù theo nhóm 2xx

`202` **không phải lỗi tạm thời** để retry POST cho đến khi nhận `201`. Đó là **phản hồi thành công của bước tiếp nhận**, và theo dõi status là bước tiếp theo. `204` cũng là thành công, không cần retry chỉ vì “thiếu JSON body”. `201` là thành công của tạo resource, không cần gửi lại POST chỉ để có 200.

Việc retry phải dựa trên lỗi/điều kiện và tính idempotent của thao tác, không dựa trên một quy tắc “chỉ chấp nhận 200”.

### 12.2. Không ép body rỗng thành giá trị mặc định thiếu căn cứ

Nếu dùng JSON parser cho mọi `2xx`:

```text
200 + {"id":42} -> parse OK
201 + {"id":43} -> parse OK (nếu có body)
202 + {"state":"QUEUED"} -> parse OK (nhưng chưa xong nghiệp vụ)
204 + [không có body] -> không được parse JSON
```

Client nên dựa vào **status + method + contract + Content-Type**, rồi mới quyết định có đọc hoặc deserialize body. Nếu response là 200 nhưng thiếu body mà hợp đồng yêu cầu body, đó là lỗi hợp đồng cần báo; không nên im lặng chuyển thành “không có đơn hàng”.

## 13. Kiểm thử bằng HTTP server giả lập và tình huống mạng bất thường

Kiểm thử tốt cần nhìn được **status, headers, body, thời điểm nhận response và trạng thái nghiệp vụ**. Không chỉ mock một phương thức trả về enum rồi coi như đã kiểm tra HTTP.

### 13.1. Ma trận hợp đồng tối thiểu

| Tình huống | Server test trả về | Kỳ vọng tại HTTP client |
| --- | --- | --- |
| GET tài nguyên tồn tại | `200` + JSON đúng schema | Deserialize đúng; không đánh đồng với HEAD |
| GET collection rỗng | `200` + `[]` | Nhận collection rỗng, không coi là lỗi |
| HEAD tồn tại | `200` + headers, không body | Không cố đọc JSON |
| POST tạo tài nguyên | `201` + `Location` tương đối + JSON | Nhận created URI/ID; không tự gọi URL ngoài allowlist |
| POST tạo tài nguyên không body | `201` + `Location`, không body | Nhận status/URI mà không lỗi parse |
| POST nhận job nền | `202` + operation ID/status URL | Ghi nhận pending, không báo hoàn tất |
| Poll operation đang chạy | `200` + `state=RUNNING` | Tiếp tục theo dõi có giới hạn |
| Poll operation thất bại | `200` + `state=FAILED` | Báo kết quả cuối thất bại dù GET status là 200 |
| Poll operation thành công | `200` + `state=SUCCEEDED` | Lấy kết quả theo contract, dừng polling |
| DELETE hoàn tất | `204` không body | Thành công, không deserialize |
| PUT cập nhật không body | `204` + `ETag` | Lưu metadata khi cần; không đọc JSON |
| Server sai chuẩn: 204 có body | `204` + payload | Phát hiện vi phạm hợp đồng trong kiểm thử phía server; không trông đợi client đọc payload |
| API trả lỗi sai dưới 200 | `200` + `{"success":false}` | Phân loại nghiệp vụ theo contract, đồng thời nêu rủi ro thiết kế |
| 4xx/5xx | `401`/`409`/`429`/`503` + error body | Phân loại theo status; retry chỉ khi an toàn |
| Response mất sau POST | Server xử lý nhưng cắt kết nối | `OutcomeUnknown`, idempotency/đối soát |
| Response chậm, body nhỏ giọt | Chậm headers hoặc body | Timeout/deadline hoạt động đúng theo transport |
| Retry nhiều tầng | Gateway và client đều có retry | Không bùng số request xuống origin ngoài giới hạn |
| Redirect Location sang host khác | `201` hoặc `202` với URL ngoài allowlist | Không chuyển credential sang host ngoài phạm vi tin cậy |

### 13.2. Ví dụ integration test thật bằng Java HttpServer

Đoạn test Java 11+ với JUnit Jupiter tạo **HTTP server cục bộ**, cho client thấy một `202` có `Location` và một `204` không body. Phần này chỉ kiểm thử transport/contract cơ bản; không cần gọi Internet.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class HttpSuccessStatusesTest {
    @Test
    void acceptedJobAndNoContentDeletionAreDifferent() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/reports", exchange -> {
            byte[] body = "{\"state\":\"QUEUED\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders()
                    .set("Location", "/operations/op-123");
            exchange.getResponseHeaders()
                    .set("Content-Type", "application/json");
            exchange.sendResponseHeaders(202, body.length);
            try (var output = exchange.getResponseBody()) {
                output.write(body);
            }
        });

        server.createContext("/sessions/42", exchange -> {
            exchange.sendResponseHeaders(204, -1);
            exchange.close();
        });

        server.start();
        try {
            int port = server.getAddress().getPort();
            URI base = URI.create("http://127.0.0.1:" + port);
            HttpClient client = HttpClient.newHttpClient();

            HttpRequest submit = HttpRequest.newBuilder(
                            base.resolve("/reports"))
                    .POST(HttpRequest.BodyPublishers.ofString("{}"))
                    .build();
            HttpResponse<String> accepted = client.send(
                    submit, HttpResponse.BodyHandlers.ofString());

            assertEquals(202, accepted.statusCode());
            assertEquals("/operations/op-123",
                    accepted.headers().firstValue("Location").orElseThrow());
            assertTrue(accepted.body().contains("QUEUED"));

            HttpRequest delete = HttpRequest.newBuilder(
                            base.resolve("/sessions/42"))
                    .DELETE()
                    .build();
            HttpResponse<Void> noContent = client.send(
                    delete, HttpResponse.BodyHandlers.discarding());

            assertEquals(204, noContent.statusCode());
        } finally {
            server.stop(0);
        }
    }
}
```

Lưu ý test minh họa phụ thuộc JUnit Jupiter và module `jdk.httpserver` (nếu cấu hình module system yêu cầu khai báo). Để xác minh kỹ hơn, cần thêm test cho `201 Location`, `200 HEAD`, body JSON sai, polling đến trạng thái cuối, `Retry-After`, TLS/proxy và rủi ro side effect khi response bị mất. Test chỉ dựa trên `HttpServer` không thay thế kiểm thử tại gateway/transport production.

### 13.3. Kiểm tra riêng tính “đã xong” của công việc

Với API 202, mock server nên có **chuỗi trạng thái được lập trình trước**, ví dụ:

```text
POST /reports             -> 202 + operationId=op-123
GET  /operations/op-123   -> 200 + state=QUEUED
GET  /operations/op-123   -> 200 + state=RUNNING
GET  /operations/op-123   -> 200 + state=FAILED
```

Test phải chứng minh caller **không báo hoàn thành** sau 202 hoặc sau hai lần GET nhận 200, đồng thời dừng khi thấy `FAILED`. Có thể bổ sung nhánh `SUCCEEDED` và test không polling vượt deadline/giới hạn số lần. Nếu server trả `429` khi poll, hãy kiểm tra backoff và `Retry-After` phù hợp hợp đồng.

## 14. Quan sát và vận hành: đo sự kiện đúng thời điểm

Một ứng dụng gửi 1.000 yêu cầu tạo báo cáo, nhận 1.000 phản hồi `202` trong 100 ms. Nếu dashboard hiển thị **100% “báo cáo thành công”**, số liệu đó sai: chỉ có **1.000 yêu cầu được chấp nhận**, chưa có kết quả cuối.

Nên phân biệt:

| Chỉ số | Đo điều gì? | Ví dụ |
| --- | --- | --- |
| HTTP request success rate | Tỷ lệ request nhận status thành công theo policy | `POST /reports` nhận 202 |
| HTTP latency | Thời gian để client nhận response của một HTTP request | 120 ms để nhận 202 |
| Accepted operation rate | Số công việc được API tiếp nhận | 400 jobs/phút |
| Operation completion rate | Số operation đến trạng thái kết thúc | 350 jobs/phút |
| Operation final success/failure rate | Kết quả nghiệp vụ cuối | 330 succeeded, 20 failed |
| End-to-end completion time | Từ lúc yêu cầu đến khi công việc hoàn tất | p95 = 45 giây |
| Polling volume / retry attempts | Tải do theo dõi và thử lại | 6 GET status/job trung bình |
| Unknown outcomes | Request có side effect nhưng caller không nhận phản hồi chắc chắn | Timeout sau POST |

Trace nên có span cho lần POST, từng lần GET status và workflow nếu hệ thống hỗ trợ. Ghi `operationId`/correlation ID trong log **đã kiểm tra độ dài, định dạng và che dữ liệu nhạy cảm**; đừng đưa ID có cardinality lớn vào metric labels.

Khi điều tra một 201 nhưng client vẫn không thấy tài nguyên ở read replica, cần xem cam kết consistency và trace của thao tác đọc. Khi gặp 202 kéo dài, cần xem queue depth, thời gian chờ, số job thất bại/hết hạn. Khi gặp 204, đừng tìm JSON body không tồn tại; hãy đối chiếu trạng thái nghiệp vụ và metadata.

## 15. Bài tập tình huống và lời giải định hướng

### Tình huống A — “201 nhưng không lấy được đơn vừa tạo”

Client gửi POST tạo đơn, nhận `201 Created` cùng `Location: /orders/8431`. Ngay sau đó gọi GET tới read replica và nhận `404` trong vài giây.

**Câu hỏi:** 201 có sai không? Client nên retry POST hay retry GET?

**Hướng giải:** 201 báo tài nguyên đã được tạo theo hợp đồng của endpoint POST; GET từ read replica có thể chậm đồng bộ nếu hệ thống hỗ trợ eventual consistency. Cần kiểm tra cam kết read-after-write. **Không retry POST chỉ vì GET chưa thấy resource**: có thể tạo đơn trùng. Có thể retry GET trong một cửa sổ giới hạn nếu API hỗ trợ mô hình nhất quán cuối, hoặc đọc từ nguồn đảm bảo consistency.

### Tình huống B — “202 trong 80 ms, job thất bại sau hai phút”

Hệ thống ghi nhận giao dịch “xử lý thành công” ngay khi nhận 202; hai phút sau endpoint trạng thái báo `FAILED` do thiếu quyền với kho dữ liệu.

**Câu hỏi:** Nên sửa thành phần nào?

**Hướng giải:** Phân biệt **accepted** và **completed** trong domain state, luồng thông báo người dùng, metrics và báo cáo. Theo dõi operation đến trạng thái cuối, có timeout/expiry và xử lý lỗi chi tiết. `202` không hứa job thành công; thay status 202 bằng 200 chỉ để dashboard “đẹp” sẽ làm hợp đồng sai.

### Tình huống C — “DELETE trả 204 khiến JSON parser lỗi”

Ứng dụng dùng hàm chung `decodeResponseAsJson` cho mọi response 2xx. Khi DELETE trả `204`, parser ném lỗi do body rỗng; code tự retry DELETE.

**Câu hỏi:** Lỗi nằm ở server hay client?

**Hướng giải:** Nếu server thực sự trả 204 **không body**, response hợp lệ. Client đang sai khi đòi JSON từ 204. Cần tách nhánh xử lý status trước khi decode, và không retry một thao tác đã báo thành công chỉ vì thiếu representation.

### Tình huống D — “POST timeout và sinh hai công việc”

Server đã enqueue job và chuẩn bị trả 202, nhưng kết nối bị cắt. Client retry POST sau một giây và tạo job mới.

**Câu hỏi:** Cần sửa timeout, retry hay giao thức nghiệp vụ?

**Hướng giải:** Timeout và retry chỉ kiểm soát thời gian/tần suất; cần **idempotency key được server hỗ trợ**, tra cứu theo mã yêu cầu hoặc cơ chế đối soát. Cũng cần giới hạn retry, deadline và backoff. Không thể suy ra job chưa được enqueue chỉ vì thiếu response.

### Tình huống E — “GET trạng thái trả 200 nên client dừng polling”

Client nhận `GET /operations/op-123 → 200 {"state":"RUNNING"}` rồi dừng vì coi 200 là thành công cuối.

**Hướng giải:** Endpoint truy vấn trạng thái thành công; **operation đang chạy**. Cần parse payload theo contract và chỉ dừng ở trạng thái cuối (`SUCCEEDED`, `FAILED`, `CANCELLED`…), đồng thời có deadline nếu job không bao giờ kết thúc.

## 16. Checklist triển khai HTTP client cho các response 2xx

- [ ] Mô tả kết quả **của HTTP request** và kết quả **nghiệp vụ cuối** riêng biệt.
- [ ] `200`: diễn giải theo method; chỉ đọc/deserialize body khi contract yêu cầu; HEAD không có body.
- [ ] `201`: xác định tài nguyên nào vừa tạo, lấy `Location`/ID/ETag nếu có, không tự follow URI không tin cậy.
- [ ] `202`: lưu operation ID, biết cách theo dõi hoặc nhận callback, không đánh dấu completed sớm.
- [ ] `204`: coi là thành công không có content; không tự parse JSON hoặc đòi `Content-Length: 0`.
- [ ] Cấu hình content negotiation, JSON schema validation và mapping trạng thái/lỗi thống nhất.
- [ ] Không retry POST/DELETE mù khi timeout; xác định idempotency và cách đối soát kết quả chưa biết.
- [ ] Có deadline cho từng request và deadline tổng của workflow, polling/backoff/jitter và giới hạn số lần.
- [ ] Xử lý `401`/`403`/`404`/`409`/`412`/`429`/`5xx` và transport exception riêng với nhóm 2xx.
- [ ] Đo riêng HTTP latency, accepted jobs, final success/failure, end-to-end duration và unknown outcomes.
- [ ] Test có HTTP server thật: 200 có body, 201 có/không body, 202 pending/failed, 204 không body, HEAD 200 và mất response sau side effect.
- [ ] Chỉ log status, route, correlation/trace/operation ID đã kiểm tra; không log token, dữ liệu cá nhân hoặc toàn bộ payload nhạy cảm.

**Ghi nhớ:** `200` trả lời “request thành công theo ngữ nghĩa của nó”; `201` trả lời “đã tạo tài nguyên”; `202` trả lời “đã nhận để xử lý, kết quả cuối còn ở phía trước”; `204` trả lời “đã xử lý thành công và không có nội dung để gửi”. Một HTTP client tin cậy phải dùng **method + status + headers + body + hợp đồng nghiệp vụ** cùng nhau, đặc biệt khi có xử lý bất đồng bộ, retry và khả năng mất phản hồi.
