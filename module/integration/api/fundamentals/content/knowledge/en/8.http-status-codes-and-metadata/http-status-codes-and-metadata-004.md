# Sử dụng Location khi tạo tài nguyên hoặc công bố nơi theo dõi tác vụ

## 1. Bài toán: tạo xong tài nguyên và nhận xử lý tác vụ là hai việc khác nhau

Một ứng dụng bán hàng gửi yêu cầu tạo đơn hàng. Nếu đơn được tạo ngay, phía client muốn biết **địa chỉ tài nguyên mới** để xem lại, cập nhật hoặc hiển thị chi tiết. Một ứng dụng khác yêu cầu tạo báo cáo tổng hợp hàng triệu giao dịch; việc sinh báo cáo có thể mất nhiều phút. Lúc này, client cần biết **nơi theo dõi tiến trình**, chứ không nên nhận một response làm như báo cáo đã hoàn tất.

Cả hai tình huống đều có thể sử dụng header HTTP **`Location`**, nhưng **mã trạng thái và ý nghĩa của URI trong `Location` không giống nhau**:

- Với **`201 Created`**, `Location` thường định danh **tài nguyên chính đã được tạo thành công**.
- Với **`202 Accepted`**, server **có thể chọn một quy ước API**: đặt trong `Location` địa chỉ **tài nguyên trạng thái/tác vụ** để client theo dõi công việc đã tiếp nhận. Đây là **một thiết kế hữu ích, không phải quy tắc mà HTTP tự áp đặt cho mọi response 202**.
- Với **`303 See Other`**, `Location` xác định **đích mà client nên truy cập để lấy kết quả/biểu diễn từ một tài nguyên khác**, chẳng hạn chuyển từ một yêu cầu tạo đã hoàn tất sang tài nguyên kết quả có thể GET.

Nếu không phân biệt rõ, client có thể GET nhầm địa chỉ, thông báo “thành công” khi công việc còn chờ, hoặc gửi lại POST sau timeout và tạo hai tác vụ giống nhau.

Bài học thuộc chương **Mã trạng thái HTTP và metadata của phản hồi** trong `INTEGRATION_API_FUNDAMENTALS`. Trọng tâm là API như **hợp đồng giao tiếp giữa các hệ thống**: cần nêu rõ status, header, body, URL, quyền truy cập, timeout, retry, trạng thái nghiệp vụ và khả năng tương thích.

Sau bài học, bạn có thể:

1. Đọc đúng `201`, `202`, `303` và `Location` theo ngữ nghĩa HTTP.
2. Thiết kế luồng **tạo tài nguyên đồng bộ** và **thực hiện tác vụ bất đồng bộ** có URL theo dõi.
3. Phân biệt `Location` với `Content-Location` và các liên kết `Link` hoặc link trong JSON.
4. Xử lý đường dẫn tương đối, gateway/reverse proxy, quyền truy cập, cache và redirect.
5. Thiết kế idempotency, polling, xử lý timeout và kiểm thử contract để client không suy diễn sai kết quả.

## 2. Location là gì trong một response HTTP?

`Location` là một **response header field** chứa **URI reference** liên quan đến response. Ý nghĩa cụ thể phụ thuộc vào **mã trạng thái**. Theo RFC 9110:

- Với `201 Created`, `Location` định danh tài nguyên chính đã được tạo.
- Với mã chuyển hướng `3xx`, `Location` cung cấp URI đích để chuyển hướng.
- `Location` có thể xuất hiện trong các thiết kế API khác, nhưng không được suy ra rằng **mọi `Location` đều có cùng ý nghĩa “tài nguyên vừa tạo”**.

Một response minh họa:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Type: application/json
Cache-Control: no-store

{
  "id": "o_204",
  "status": "CREATED",
  "totalAmount": 350000,
  "currency": "VND"
}
```

`Location: /v1/orders/o_204` giúp client biết URI đích để truy cập tài nguyên. Nó **không phải request header**; client không gửi `Location` để chỉ định chỗ server phải tạo dữ liệu. Khi client muốn quy định URI đích theo hợp đồng, có thể dùng `PUT` tới một URI được phép với ngữ nghĩa riêng của PUT, hoặc trường định danh trong body được server xác thực.

### 2.1. Giá trị có thể là URI tuyệt đối hoặc tương đối

Hai ví dụ có thể hợp lệ:

```http
Location: https://api.example.test/v1/orders/o_204
```

```http
Location: /v1/orders/o_204
```

Giá trị tương đối được giải quyết theo cơ sở URI của request theo quy tắc URI reference. Không được xem `Location` như một chuỗi đường dẫn luôn có thể nối vào hostname bằng phép cộng ký tự.

Một bẫy:

```text
Request URL: https://api.example.test/v1/orders
Location: o_204
Result:      https://api.example.test/v1/o_204
```

Vì đường dẫn request `/v1/orders` không kết thúc bằng dấu `/`, segment cuối được thay khi giải quyết `o_204`. Nếu ý định là `/v1/orders/o_204`, dùng `Location: /v1/orders/o_204` hoặc URI tuyệt đối để tránh nhập nhằng. Nếu request là `/v1/orders/`, quy tắc giải quyết tương đối sẽ khác.

### 2.2. Location không bảo đảm tài nguyên được xem công khai

Nhận được URI không có nghĩa mọi caller đều được phép GET hay sửa nó. Tài nguyên được tạo có thể thuộc một tenant, đang chờ xuất bản, có quyền xem hạn chế hoặc có thời gian sống ngắn. Client cần giữ credential theo chính sách bảo mật, nhưng **không tự gửi token tới host lạ** chỉ vì host đó xuất hiện trong `Location`.

Ngoài ra, URI ở `Location` cần phù hợp với hợp đồng và thời gian tồn tại của tài nguyên. Một URI tạm thời chỉ có hiệu lực trong 5 phút phải được mô tả khác với URI định danh đơn hàng lâu dài.

## 3. Luồng đồng bộ: POST tạo tài nguyên và 201 Created

Giả sử Orders API tạo đơn hàng ngay trong phạm vi xử lý đồng bộ, sau khi đã kiểm tra đầu vào và lưu kết quả.

Client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: 8461d9aa-3a3b-4e62-8e01-46f8b4a08f23

{
  "customerId": "c_17",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ]
}
```

Nếu đơn hàng `o_204` được tạo thành công:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Type: application/json
ETag: "order-o_204-v1"
Cache-Control: private, no-store

{
  "id": "o_204",
  "customerId": "c_17",
  "status": "CREATED",
  "items": [
    {"productId": "p_204", "quantity": 2}
  ],
  "totalAmount": 350000,
  "currency": "VND"
}
```

Client có thể lưu `id` và URI trong `Location`, hoặc thực hiện:

```http
GET /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

### 3.1. Vì sao 201 phù hợp?

`201 Created` cho biết request **đã được thực hiện và dẫn đến việc tạo một hoặc nhiều tài nguyên mới**. Nếu response chứa `Location`, URI đó định danh **tài nguyên chính được tạo**, hữu ích khi request POST vào collection như `/v1/orders`.

HTTP không bắt buộc response 201 phải có body JSON. Server có thể trả header `Location` cùng `201` và một body trống hoặc representation theo hợp đồng. Tuy nhiên, khi client cần biết các thuộc tính do server cấp (ID, trạng thái, thời gian tạo), body có thể tiết kiệm một lần GET bổ sung.

### 3.2. Nếu thiếu Location thì sao?

Theo HTTP Semantics, tài nguyên chính được tạo bởi 201 được định danh bằng `Location` **nếu có**, hoặc bằng **target URI của request** nếu không có `Location`. Điều này có ý nghĩa rõ ràng với `PUT /v1/orders/o_204` tạo mới tại URI đích. Nhưng khi client POST tới **collection `/v1/orders`**, bỏ `Location` khiến việc tìm URI của đơn hàng mới trở nên mơ hồ đối với client; target URI lúc đó là collection, không phải URI riêng của đơn.

Do đó, với **POST tạo một phần tử trong collection**, nên công bố URI của phần tử qua `Location` (và/hoặc link trong representation), chứ không buộc client tự nối `/v1/orders/` với ID theo phỏng đoán.

### 3.3. Một request có thể tạo nhiều tài nguyên

Một thao tác tạo đơn có thể tạo thêm bản ghi dòng hàng, lịch sử hoặc reservation nội bộ. `201` vẫn dùng `Location` để định danh **tài nguyên chính** theo hợp đồng (ví dụ đơn hàng). Không cố nhét nhiều URI vào một header `Location` theo cách tự chế; nếu cần công bố các tài nguyên liên quan, dùng representation và liên kết có quan hệ rõ ràng.

### 3.4. 201 không đồng nghĩa mọi bước nghiệp vụ đã hoàn tất

Tạo thành công tài nguyên đơn hàng không nhất thiết đồng nghĩa **đã thanh toán hoặc giao hàng**. Trạng thái `CREATED` có thể chỉ là bước đầu trong vòng đời đơn. Client phải đọc trường trạng thái hoặc quan hệ trong representation theo hợp đồng thay vì đồng nhất `201` với “mọi hệ thống phụ thuộc đều thành công”.

## 4. Luồng bất đồng bộ: 202 Accepted và địa chỉ theo dõi

Có những tác vụ quá lâu hoặc khó bảo đảm kết quả ngay trong một request: xuất báo cáo, xử lý video, nhập dữ liệu lớn, xác minh hồ sơ hay thực hiện quy trình liên hệ nhiều dịch vụ. Giữ một kết nối HTTP mở hàng phút dễ gặp timeout của client, proxy, gateway hoặc upstream.

Một lựa chọn là **tiếp nhận yêu cầu, tạo bản ghi tác vụ và trả lời sớm**. Client truy vấn trạng thái về sau.

`202 Accepted` có nghĩa yêu cầu **đã được chấp nhận để xử lý, nhưng chưa hoàn tất**; nó có thể được thực thi sau, hoặc cuối cùng bị từ chối. Đây là response **không cam kết thành công cuối cùng** (*noncommittal*). HTTP không có cơ chế tự gửi “một status cuối mới” để thay thế response 202 đã gửi, nên API cần thiết kế một cách theo dõi kết quả.

### 4.1. Ví dụ xuất báo cáo

Client yêu cầu xuất báo cáo:

```http
POST /v1/report-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: report-export-nov-2026-req-17

{
  "type": "sales-summary",
  "from": "2026-11-01",
  "to": "2026-11-26",
  "format": "csv"
}
```

Máy chủ tiếp nhận, ghi một bản ghi tác vụ và trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "PENDING",
  "statusUrl": "/v1/operations/op_901",
  "message": "The export has been queued."
}
```

Ở đây, `Location` **trỏ đến tài nguyên theo dõi `op_901`**. Đây là **quy ước do API chọn và tài liệu hóa**, không phải ý nghĩa phổ quát được RFC 9110 định nghĩa riêng cho mọi response `202`. Trong hợp đồng khác, URL theo dõi có thể chỉ nằm trong body hoặc `Link`; nhưng client không được mặc định mọi `202` đều có `Location`.

### 4.2. Client GET theo Location

```http
GET /v1/operations/op_901 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Trong lúc đang chạy:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "RUNNING",
  "progress": {
    "completed": 35,
    "total": 100,
    "unit": "percent"
  },
  "createdAt": "2026-11-27T08:00:00Z",
  "updatedAt": "2026-11-27T08:00:08Z"
}
```

Khi thành công:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "SUCCEEDED",
  "result": {
    "href": "/v1/reports/r_501",
    "contentType": "text/csv"
  },
  "completedAt": "2026-11-27T08:02:11Z"
}
```

Client tiếp tục gọi `GET /v1/reports/r_501` để lấy kết quả nếu có quyền.

**Điểm quan trọng:** `200 OK` ở endpoint **GET trạng thái** nghĩa việc đọc trạng thái thành công. Kết quả nghiệp vụ nằm trong `status`: `RUNNING`, `SUCCEEDED` hay `FAILED`. Không dùng `500` cho mọi tác vụ đã thất bại nếu bản thân endpoint đọc trạng thái vẫn đang hoạt động bình thường; phải tách rõ “lấy trạng thái lỗi” khỏi “lấy trạng thái của một tác vụ đã thất bại”.

### 4.3. Sơ đồ vòng đời

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Export API
    participant W as Worker
    C->>A: POST /report-exports + Idempotency-Key
    A-->>C: 202 Accepted + Location: /operations/op_901
    A->>W: Đưa tác vụ vào hàng xử lý
    C->>A: GET /operations/op_901
    A-->>C: 200 + status RUNNING
    W->>A: Lưu kết quả r_501, đánh dấu SUCCEEDED
    C->>A: GET /operations/op_901
    A-->>C: 200 + status SUCCEEDED + result href
    C->>A: GET /reports/r_501
    A-->>C: 200 + CSV
```

Sơ đồ giả định hệ thống có bản ghi tác vụ bền vững để client tiếp tục theo dõi sau khi kết nối POST kết thúc. Nếu server chỉ ghi tác vụ trong bộ nhớ của một instance rồi trả `202`, việc restart có thể làm biến mất nơi theo dõi. Hợp đồng phải quy định độ bền, thời hạn lưu và cách phục hồi.

## 5. Thiết kế tài nguyên trạng thái: không trộn trạng thái HTTP với trạng thái tác vụ

Một operation resource như `/v1/operations/op_901` nên có schema rõ để client có thể theo dõi từ lúc tiếp nhận đến lúc kết thúc.

| Trạng thái ứng dụng minh họa | Ý nghĩa | Hành vi client |
|---|---|---|
| `PENDING` | Yêu cầu đã được ghi nhận, đang chờ đến lượt | Hiển thị “đang chờ”, theo dõi với tần suất hợp lý. |
| `RUNNING` | Đang xử lý | Có thể hiển thị tiến độ nếu server cung cấp. |
| `SUCCEEDED` | Tác vụ hoàn tất thành công | Đọc `result` hoặc theo link kết quả. |
| `FAILED` | Tác vụ kết thúc với lỗi nghiệp vụ/kỹ thuật được xác nhận | Hiển thị lỗi và hướng phục hồi theo hợp đồng. |
| `CANCELLED` | Tác vụ đã bị hủy theo chính sách được xác nhận | Dừng chờ; không tự coi như chưa từng có tác động. |
| `RECONCILING` | Hệ thống đang xác minh kết quả không chắc chắn ở dịch vụ phụ thuộc | Tiếp tục chờ trong giới hạn hoặc chuyển hỗ trợ, không đoán thất bại. |

Đây là **enum do API tự định nghĩa**, không phải trạng thái HTTP chuẩn. Với hệ thống đơn giản, có thể chỉ dùng `PENDING`, `SUCCEEDED`, `FAILED`. Điều quan trọng là phân biệt rõ trạng thái **chưa kết thúc** và **kết thúc**, cùng ý nghĩa của mỗi kết quả.

### 5.1. Biểu diễn khi thất bại

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "operationId": "op_901",
  "status": "FAILED",
  "error": {
    "code": "REPORT_SOURCE_UNAVAILABLE",
    "message": "Report source could not be read.",
    "retryable": false
  },
  "completedAt": "2026-11-27T08:02:11Z"
}
```

Endpoint `GET` hoạt động đúng; nó đang trả một **thông tin thất bại cuối của tác vụ**. Trường `retryable` trong ví dụ là metadata nghiệp vụ tự định nghĩa: server phải nêu rõ nếu client có thể tạo tác vụ mới, gửi lại cùng ý định hay cần can thiệp.

### 5.2. Tiến độ không phải lúc nào cũng là phần trăm

Tác vụ có thể gồm các pha: đọc dữ liệu, tổng hợp, ghi tệp, xác minh. `progress: 50` không nhất thiết có nghĩa còn đúng một nửa thời gian. Nếu server không thể xác định tiến độ đáng tin, có thể chỉ trả `status: RUNNING` và `updatedAt`. Không hứa phần trăm tăng đều hoặc ETA chính xác nếu không có cơ chế đo phù hợp.

### 5.3. Trạng thái tác vụ phải có vòng đời và thời gian lưu

Sau khi thành công, operation resource có thể tồn tại trong một thời gian để phục vụ retry, audit và hỗ trợ khách hàng. Hợp đồng cần nêu:

- Bao lâu sau khi hoàn tất operation còn được GET?
- Kết quả (tệp báo cáo) tồn tại bao lâu và có cần URL ký có hạn không?
- Có trả `410 Gone` khi resource theo dõi đã bị xóa có chủ đích hay `404 Not Found` theo chính sách?
- Việc operation hết hạn có nghĩa **báo cáo/giao dịch trước đây chưa từng xảy ra** hay không? (Câu trả lời thường là **không**.)
- Có API tìm tác vụ theo định danh client hoặc khóa idempotency không?

Một `404` khi tra cứu ngay sau timeout cũng **chưa đủ để kết luận lệnh ban đầu chưa được thực hiện** nếu request vẫn đang trên đường xử lý hoặc read model có độ trễ. Nguồn tra cứu và bảo đảm nhất quán phải được công bố.

## 6. 201 và 202: chọn status theo điều đã thực sự xảy ra

Hai trường hợp có thể dễ bị lẫn:

- `POST /v1/reports` tạo ngay một tài nguyên báo cáo hoàn chỉnh rồi trả `201` và `Location: /v1/reports/r_501`.
- `POST /v1/report-exports` nhận yêu cầu nhưng chưa làm xong báo cáo, trả `202` và một địa chỉ theo dõi nếu hợp đồng có quy ước đó.

### Bảng lựa chọn

| Kết quả ngay khi trả response | Status thường phù hợp | Location nên trỏ tới | Điều client được kết luận |
|---|---|---|---|
| Tài nguyên chính được tạo xong | `201 Created` | Tài nguyên chính mới tạo | Việc tạo tài nguyên đã hoàn tất; các bước nghiệp vụ khác có thể còn chờ. |
| Request đã nhận, xử lý còn tiếp tục | `202 Accepted` | **Theo quy ước**: operation/status resource nếu có | Chưa biết kết quả cuối, cần theo dõi. |
| Thao tác thành công và trả biểu diễn nhưng không tạo tài nguyên mới | `200 OK` | Thường không cần `Location` | Thành công theo nghĩa của operation. |
| Thao tác thành công, không trả body | `204 No Content` | Thường không cần `Location` | Hoàn tất phần được hợp đồng xác nhận, không có body. |
| Hướng client tới tài nguyên khác sau xử lý | `303 See Other` | URI của tài nguyên cần GET | Có đích đọc khác; cần theo redirect. |

**Sắc thái quan trọng:** Nếu yêu cầu thực sự là **tạo một job resource** và job đó đã được tạo thành công, `201 Created` với `Location` của job cũng có thể hợp lý, dù công việc mà job đại diện chưa hoàn tất. Nếu yêu cầu là “hãy sinh báo cáo này” và xử lý chưa xong, `202` thường diễn đạt tốt hơn tính chưa hoàn tất. Hợp đồng cần nói rõ **tài nguyên nào** được coi là đã tạo và **thành công** đang nói đến phần nào của quy trình.

Không chọn `201` chỉ vì đã sinh một ID trong database; cũng không chọn `202` chỉ vì thao tác có thể mất vài mili giây. Chọn theo **ý nghĩa đối với client** mà server thật sự bảo đảm tại thời điểm trả response.

## 7. 303 See Other: khi client nên lấy kết quả ở một URI khác

Một API có thể muốn chuyển client sau POST tới một tài nguyên có thể GET. `303 See Other` cung cấp một cách diễn đạt có ngữ nghĩa HTTP rõ ràng: response trỏ tới tài nguyên khác, và sau một POST, user agent thường dùng **GET** tới URI mới để lấy biểu diễn.

Ví dụ một thao tác tạo đã hoàn thành và server không gửi biểu diễn kết quả trực tiếp:

```http
HTTP/1.1 303 See Other
Location: /v1/reports/r_501
Cache-Control: no-store
```

Client thực hiện:

```http
GET /v1/reports/r_501 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Một lựa chọn khác là sau khi operation thành công, `GET /v1/operations/op_901` trả `303` tới `/v1/reports/r_501` theo **hợp đồng cụ thể**. Khi đó, client cần biết rằng đọc trạng thái ở pha cuối có thể chuyển hướng sang tài nguyên kết quả thay vì luôn nhận JSON trạng thái.

### 7.1. Không nhầm 303 với 307 hoặc 308

| Status chuyển hướng | Đặc điểm quan trọng | Rủi ro nếu dùng sai |
|---|---|---|
| `303 See Other` | Hướng client truy cập tài nguyên khác, thường bằng GET sau POST | Không phù hợp khi cần phát lại **chính request POST** tới địa chỉ mới. |
| `307 Temporary Redirect` | Không được đổi method khi tự động redirect | Có thể phát lại POST/body đến host mới; cần đánh giá bảo mật và idempotency. |
| `308 Permanent Redirect` | Giữ method; thông báo chuyển hướng lâu dài | Client có thể lưu chuyển hướng, gây ảnh hưởng lớn tới các lệnh ghi. |
| `301`/`302` | Có lịch sử hành vi đổi POST thành GET ở client | Không nên dựa vào hành vi không rõ khi thực hiện giao dịch quan trọng. |

`Location` trên `303` là **đích lấy thông tin**, khác `Location` trên `201` là **định danh tài nguyên được tạo**. Nếu hệ thống cần theo dõi tác vụ, chuyển hướng ngay tới báo cáo chưa tồn tại là thiết kế dễ gây `404` khó hiểu. Nên trả địa chỉ operation trước, rồi đưa client tới kết quả khi có bằng chứng đã hoàn thành.

## 8. Location, Content-Location, Link và các trường URI trong JSON

Bốn cách công bố địa chỉ thường gặp không đồng nghĩa:

| Cơ chế | Vai trò | Ví dụ |
|---|---|---|
| **`Location`** | URI tham chiếu theo ngữ nghĩa status, điển hình tài nguyên mới với `201` hoặc đích redirect với `3xx` | `Location: /v1/orders/o_204` |
| **`Content-Location`** | URI gắn với **biểu diễn được gửi trong message** theo HTTP, không phải lệnh redirect | `Content-Location: /v1/orders/o_204` |
| **`Link` header** | Liên kết có quan hệ (*rel*) giữa các tài nguyên theo RFC 8288 | `Link: </v1/operations/op_901>; rel="status"` theo relation được hợp đồng định nghĩa |
| **Link hoặc URL trong body** | Trường dữ liệu do media type/schema API định nghĩa | `"statusUrl": "/v1/operations/op_901"` |

### 8.1. Content-Location không thay thế Location

Trong response `201`, nếu `Content-Location` trùng với `Location`, có những ý nghĩa HTTP cụ thể về việc representation gửi kèm là biểu diễn hiện tại của tài nguyên vừa tạo. Nhưng `Content-Location` nói về **biểu diễn**, không phải “hãy tới đây để xem tiến độ”.

Ví dụ:

```http
HTTP/1.1 201 Created
Location: /v1/orders/o_204
Content-Location: /v1/orders/o_204
Content-Type: application/json

{"id":"o_204","status":"CREATED"}
```

Không đặt `Content-Location: /v1/operations/op_901` chỉ vì muốn client biết nơi poll, trong khi body mô tả tài nguyên khác. Khi muốn định nghĩa nơi theo dõi, dùng `Location` theo quy ước API đã công bố, link có quan hệ hoặc trường status URL được mô tả rõ.

### 8.2. Link relation có thể biểu thị rõ loại quan hệ

HTTP `Link` cho phép gắn một loại quan hệ với URI. Các relation chuẩn đã có tên đăng ký (ví dụ `self`, `next`); relation nghiệp vụ riêng phải được định nghĩa phù hợp, có thể dùng URI nhận diện relation. Không giả định `rel="status"` là quan hệ chuẩn tự hiểu chung trong mọi phần mềm: nếu dùng trong API, phải định nghĩa nó và cách client diễn giải.

Một response có thể công bố song song URL theo dõi trong body và qua `Location` để thuận tiện, nhưng **các giá trị đó phải nhất quán**. Không đưa ba URL khác nhau mà không giải thích đâu là operation, đâu là kết quả và đâu là bản biểu diễn.

## 9. Thiết kế Location qua reverse proxy và API gateway

Một ứng dụng có thể phục vụ công khai tại:

```text
https://api.example.test/v1/orders
```

nhưng backend nội bộ chạy tại:

```text
http://orders.internal:8080/orders
```

Nếu backend trả:

```http
HTTP/1.1 201 Created
Location: http://orders.internal:8080/orders/o_204
```

client bên ngoài có thể không truy cập được URL nội bộ, hoặc địa chỉ này làm lộ cấu trúc hạ tầng. Gateway/reverse proxy cần bảo đảm **URI công khai mà client được phép sử dụng** xuất hiện trong `Location`, bằng cấu hình base URL đúng hoặc rewrite có kiểm soát.

### 9.1. Tạo URL công khai một cách an toàn

- Ưu tiên dùng **public base URL được cấu hình đáng tin cậy** hoặc đường dẫn tương đối bắt đầu bằng `/` khi phù hợp.
- Nếu dùng `Forwarded`, `X-Forwarded-Proto`, `X-Forwarded-Host` để xác định scheme/host, chỉ tin các giá trị đã được proxy được ủy quyền đặt và chuẩn hóa.
- Không tin trực tiếp `Host` do client gửi để tạo `Location` tới domain bất kỳ; có thể dẫn đến host header injection hoặc redirect không mong muốn.
- Khi response đi qua nhiều proxy, cần kiểm thử URI được tái tạo đúng scheme, host, base path và query theo hợp đồng.
- Nếu tạo URL tuyệt đối, không vô tình dùng `http://` cho một API chỉ công bố qua HTTPS.

### 9.2. Không tự ghép đường dẫn từ ID khi đã có Location

Một client nhận:

```http
Location: /v1/tenants/t_9/orders/o_204
```

không nên bỏ qua rồi tự gọi `/v1/orders/o_204` chỉ vì biết `id = o_204`. URI đích có thể chứa tenant, phiên bản, thay đổi đường dẫn hoặc chuyển tới một host riêng được tin cậy. Client nên xử lý đúng URI reference trong `Location` **trong giới hạn host và chính sách truy cập được phép**.

### 9.3. Không được dùng URI tùy ý như một mục tiêu gọi nội bộ

Nếu một service backend tự động GET mọi giá trị `Location` trả về từ đối tác mà không kiểm tra origin, nó có thể bị lừa truy cập địa chỉ nội bộ hoặc endpoint nhạy cảm (**SSRF**). Chỉ theo các URL thuộc tập dịch vụ được phép, kiểm soát chuyển hướng, credential, DNS và đích cuối theo chính sách bảo mật của hệ thống.

## 10. Khi response bị mất: Location không đủ để phục hồi

Giả sử client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-intent-3a9ce4f2
Authorization: Bearer <access_token>

{"customerId":"c_17","items":[{"productId":"p_204","quantity":2}]}
```

Backend tạo `o_204`, trả `201 Created` với `Location: /v1/orders/o_204`, nhưng response mất trước khi tới client.

**Client không biết `Location`**, mặc dù đơn đã được tạo. Nếu client tự gửi lại POST với một key mới, đơn trùng có thể phát sinh. Vì vậy, ngoài `Location`, API cần một cơ chế **nhận diện ý định nghiệp vụ** và truy vấn kết quả:

- Client tạo `Idempotency-Key` ổn định **trước lần gửi đầu** và lưu nó bền vững.
- Server ràng buộc key với tenant, operation và payload có ý nghĩa; chống xử lý hai request đồng thời cùng key.
- Khi client retry **cùng ý định với cùng key/payload** trong thời hạn hợp đồng, server không tạo một đơn khác mà trả lại kết quả trước đó, hoặc trả địa chỉ theo dõi nhất quán.
- Nếu cùng key nhưng payload khác, server phải từ chối theo quy tắc rõ.
- Nếu hệ thống không thể xác định kết quả, client chuyển sang truy vấn/đối soát thay vì đoán thao tác thất bại.

`Idempotency-Key` trong các ví dụ là một **quy ước do API cam kết hỗ trợ**, không phải header tự động bảo đảm mọi POST được xử lý đúng một lần. Cần ghi rõ thời gian lưu key và cách khôi phục khi key hết hạn.

### 10.1. Response giống nhau chỉ là một lựa chọn

Khi retry, server có thể trả lại `201` và `Location` gốc, hoặc trả `200` với tài nguyên đã tạo hay `202` cùng operation đang chạy, **tùy hợp đồng đã công bố**. Quan trọng nhất là không sinh thêm hiệu ứng nghiệp vụ ngoài ý định đã nhận và client có cách biết URI kết quả.

### 10.2. Timeout hoặc 504 không chứng minh thao tác chưa xảy ra

Một gateway trả `504 Gateway Timeout` vì upstream chậm không có nghĩa backend đã rollback. Nếu `202` kèm `Location` bị mất, operation có thể vẫn đang chạy. Trong trường hợp này, phải tra cứu bằng key/client request ID đã biết hoặc dùng quy trình đối soát, không tạo lệnh thứ hai chỉ vì không thấy Location.

## 11. Theo dõi tác vụ: polling, backoff và hạn mức

Sau khi nhận `202` và địa chỉ theo dõi, client thường dùng **GET** để đọc trạng thái. Không gửi lại POST tạo tác vụ vào mỗi chu kỳ kiểm tra.

### 11.1. Polling có giới hạn

```mermaid
flowchart TD
    A[POST tạo yêu cầu] --> B{Nhận 202 và URL theo dõi?}
    B -- Có --> C[GET operation status]
    B -- Không / timeout --> D[Truy vấn theo key hoặc đối soát]
    D --> C
    C --> E{Trạng thái cuối?}
    E -- SUCCEEDED --> F[GET link kết quả nếu cần]
    E -- FAILED / CANCELLED --> G[Hiển thị kết quả cuối và hướng phục hồi]
    E -- PENDING / RUNNING --> H{Còn ngân sách chờ?}
    H -- Có --> I[Chờ với backoff/jitter]
    I --> C
    H -- Không --> J[Dừng poll, lưu operation ID và thông báo đang xử lý]
```

Sơ đồ giả định trường hợp mất response vẫn có thể tìm lại operation bằng một định danh đã lưu. Nếu API không hỗ trợ tra cứu an toàn, client không được giả định từ `404` là chắc chắn không có tác vụ. Khi hết ngân sách chờ, giao diện nên báo “đang tiếp tục xử lý; bạn có thể kiểm tra sau” hoặc có quy trình hỗ trợ rõ ràng.

### 11.2. Quy định tần suất

Hợp đồng nên nêu khoảng chờ tối thiểu hoặc khuyến nghị, backoff, số lần tối đa và giới hạn kết nối. Ví dụ **giả định**:

```text
Lần đầu GET status: sau 2 giây
Lần tiếp theo:       sau 4 giây
Lần tiếp theo:       sau 8 giây
Giới hạn chờ UI:     60 giây, rồi lưu ID để kiểm tra lại sau
```

Đây chỉ là một chiến lược minh họa; không phải chỉ dẫn chuẩn áp dụng cho mọi API. Nếu hàng nghìn client poll mỗi 100 ms, endpoint trạng thái có thể quá tải dù tác vụ chính đang chạy bình thường.

**`Retry-After`** có ngữ nghĩa HTTP chuẩn đặc biệt trong các trường hợp như `503 Service Unavailable` và redirect; một số API dùng nó làm **gợi ý thời gian poll** trong response `202` hoặc trạng thái operation. Nếu chọn cách này, cần tài liệu hóa như một **quy ước của API**, không giả định mọi client HTTP tự hiểu `Retry-After` trên `202` là lịch poll chuẩn.

Khi nhận `429 Too Many Requests`, client cần điều chỉnh tần suất và tôn trọng `Retry-After` nếu được cung cấp. Với `503`, áp dụng retry/backoff trong giới hạn và không chuyển sang POST lại để “cho chắc” nếu tác vụ đã được nhận.

### 11.3. Có thể thay polling bằng event hoặc callback không?

Có. Một số hệ thống sử dụng webhook, queue hoặc server-sent events để phát tín hiệu hoàn tất, nhưng chúng cũng có thể đến trễ, lặp hoặc mất. Dù có callback, **tài nguyên trạng thái tra cứu được** vẫn hữu ích để phục hồi sau ngắt kết nối và đối soát. Consumer cần xử lý idempotent, xác thực event và kiểm tra nguồn có thẩm quyền khi kết quả quan trọng.

## 12. Cache và metadata của tài nguyên được tạo, tài nguyên trạng thái

### 12.1. Cache của operation status

Tài nguyên trạng thái có thể thay đổi liên tục; cache quá lâu khiến client tiếp tục thấy `PENDING` sau khi tác vụ đã hoàn tất. Với dữ liệu theo quyền người dùng, có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"operationId":"op_901","status":"RUNNING"}
```

Nếu muốn giảm tải bằng cache có kiểm soát, API có thể công bố `ETag` cho trạng thái operation và cho client gửi `If-None-Match`. Khi không đổi, server có thể trả `304 Not Modified` theo quy tắc HTTP; client tái sử dụng bản representation phù hợp đã lưu. Cần định nghĩa thời hạn tươi, quyền truy cập và rủi ro dữ liệu chậm.

**Không** giả định `201` hoặc `202` mặc nhiên được cache để mọi người dùng cùng xem; phải tuân thủ `Cache-Control`, quy tắc RFC 9111 và quyền riêng tư. Một response chứa URL báo cáo riêng hoặc định danh tác vụ của người khác có thể tiết lộ dữ liệu.

### 12.2. ETag của tài nguyên kết quả

Một báo cáo đã hoàn tất có thể có `ETag` hoặc `Last-Modified` để client kiểm tra phiên bản, và `Content-Type`/`Content-Disposition` phù hợp để tải file. Metadata của **kết quả** là khác với trạng thái **operation**: `ETag` trên `/v1/operations/op_901` không nên bị nhầm với validator của tệp `/v1/reports/r_501`.

### 12.3. URL tải có thời hạn

Nếu kết quả nằm trong object storage và API trả một URL ký có thời hạn, phải quy định thời gian hiệu lực và cách làm mới. Không đưa URL chứa chữ ký dài hạn vào log hoặc response được cache công khai. Nếu client không tải kịp trước khi URL hết hạn, operation vẫn có thể thành công; client cần một cách có quyền để xin liên kết tải mới.

## 13. Bảo mật của Location và status endpoint

### 13.1. Địa chỉ theo dõi cũng là dữ liệu cần bảo vệ

Một operation resource có thể tiết lộ người tạo yêu cầu, tên báo cáo, điều kiện lọc, số lượng giao dịch hoặc mã lỗi. Vì vậy:

1. Yêu cầu xác thực phù hợp với dữ liệu và dịch vụ.
2. Phân quyền theo **đối tượng và tenant** cho từng `GET /operations/{id}`, kể cả khi ID khó đoán.
3. Không coi việc sở hữu URL là bằng chứng đã được ủy quyền, trừ khi hệ thống cố ý dùng capability URL với biện pháp bảo vệ cụ thể.
4. Không trả stack trace, token, định danh nội bộ nhạy cảm hoặc dữ liệu cá nhân không cần thiết trong body trạng thái.
5. Áp dụng rate limit cho polling, giới hạn việc đoán ID và kiểm soát cache.

### 13.2. Location không tự cấp quyền truy cập

Tài nguyên `/v1/reports/r_501` có thể được tạo bởi người dùng A nhưng người dùng B không có quyền truy cập. Việc client nhận `Location` từ một response cũ hoặc log không làm tăng quyền. Khi client theo URL, server phải thực hiện kiểm tra danh tính và chính sách đối tượng tại endpoint đích.

Với redirect sang hostname khác, **không tự chuyển tiếp `Authorization` hoặc cookie**. Chỉ gửi credential đến origin được phép; HTTP library có thể có hành vi redirect khác nhau, cần kiểm thử. Với URL ký có thời hạn, giữ bí mật token trên URL và tránh phát tán qua referrer/log theo chính sách.

### 13.3. Location qua gateway phải tránh open redirect và host spoofing

Nếu service lấy hostname từ header do client có thể giả mạo rồi ghép vào `Location`, response có thể hướng người dùng tới domain do kẻ tấn công chọn. Cần xác định public base URL từ cấu hình an toàn hoặc metadata từ reverse proxy đáng tin, đồng thời giới hạn redirect host. Không xuất URL nội bộ chưa được cho phép sang phía client.

## 14. Mã lỗi và trường hợp biên của quy trình

Các status dưới đây cần được định nghĩa theo **ngữ cảnh request nào**: POST tạo yêu cầu, hay GET trạng thái/kết quả.

| Status | Trong luồng tạo và theo dõi | Điều cần tránh suy diễn |
|---|---|---|
| `200 OK` | GET trạng thái thành công hoặc thao tác thành công trả representation | `200` từ GET trạng thái không chứng minh operation đã `SUCCEEDED`. |
| `201 Created` | Tạo tài nguyên chính thành công | Không đồng nghĩa thanh toán, giao hàng hoặc job nền đã hoàn tất hết. |
| `202 Accepted` | Đã nhận xử lý nhưng chưa hoàn tất | Không cam kết kết quả cuối; `Location` monitor là quy ước API nếu có. |
| `204 No Content` | Thao tác thành công không trả body | Client không được trông đợi JSON sau header. |
| `303 See Other` | Trỏ tới tài nguyên khác để đọc kết quả | Không phải yêu cầu phát lại POST cùng body. |
| `400 Bad Request` | Request sai cú pháp hoặc quy tắc request | Không tự retry y nguyên khi chưa sửa. |
| `401 Unauthorized` | Thiếu/sai credential | Không bỏ qua xác thực khi theo URI trong `Location`. |
| `403 Forbidden` | Không có quyền truy cập resource/operation | Không xem ID task là vé truy cập tự động. |
| `404 Not Found` | Không tìm thấy hoặc che giấu sự tồn tại | Khi tra cứu sau timeout, chưa chắc request đầu chưa xảy ra. |
| `409 Conflict` | Trùng idempotency key với payload khác, hoặc xung đột nghiệp vụ theo hợp đồng | Không retry cùng dữ liệu một cách mù quáng. |
| `410 Gone` | Tài nguyên theo dõi đã bị xóa và tình trạng được biết là không còn sẵn | Không hiểu là thao tác nghiệp vụ trước kia chưa thành công. |
| `429 Too Many Requests` | Poll quá nhanh hoặc vượt hạn mức | Điều chỉnh lịch, tôn trọng `Retry-After` nếu có. |
| `500`/`502`/`503`/`504` | Lỗi dịch vụ hoặc tầng trung gian | Không kết luận chắc chắn tạo tài nguyên/tác vụ đã rollback. |

### Phân biệt lỗi GET status với trạng thái FAILED

Nếu `GET /v1/operations/op_901` thành công và body ghi `"status":"FAILED"`, đó là **thông tin về tác vụ thất bại**. Nếu chính hệ thống theo dõi không thể truy vấn dữ liệu, nó có thể trả `503` hoặc lỗi phù hợp; lúc đó client **chưa có bằng chứng trạng thái cuối**. Hai trường hợp nên được phân biệt trong log, metric và giao diện người dùng.

### Problem Details cho lỗi đồng bộ

Với response lỗi có body, API có thể dùng `application/problem+json` theo RFC 9457:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/idempotency-key-reused",
  "title": "Idempotency key already used with different input",
  "status": 409,
  "detail": "Use the original request for this key or create a new business intent."
}
```

Nhưng Problem Details không giúp client khi **response bị mất hoàn toàn**. Khả năng tra cứu theo key và nguồn có thẩm quyền vẫn là phần cốt lõi của hợp đồng.

## 15. Khả năng tương thích khi thay đổi URL hoặc trạng thái

Client có thể lưu `Location` trong database, bookmark hoặc tác vụ nền. Khi server thay đổi cấu trúc URL, cần xem **URI được công bố là một phần của hợp đồng có thể tồn tại lâu dài**.

Những nguyên tắc giúp giảm lỗi:

- Không làm gãy các URI tài nguyên đã tạo nếu có thể; nếu di chuyển, dùng redirect có kiểm soát khi phù hợp, lưu ý khác biệt `303`/`307`/`308` và phương thức được phát lại.
- Với operation có thời gian sống ngắn, công bố chính sách hết hạn để client không kỳ vọng theo dõi mãi mãi.
- Tránh thay đổi `status` từ `SUCCEEDED` sang `DONE` mà không có chiến lược mở rộng enum; client cũ có thể không hiểu.
- Nếu trước đây `Location` của `202` trỏ đến operation, không tự đổi sang URL file kết quả khi công việc vẫn chưa hoàn tất.
- Có thể thêm link `result` mới bên cạnh `statusUrl` cũ, nhưng cần nêu rõ quan hệ và thời điểm link xuất hiện.
- Nếu dùng URL tuyệt đối, cân nhắc môi trường staging/production, gateway, hostname và TLS khi nâng cấp.
- Khi công bố hợp đồng bằng OpenAPI, mô tả response headers (`Location`), media type, schema của `201`/`202`, lỗi, redirect và điều kiện truy cập.

Một ví dụ mô tả **ý tưởng** (không phải tài liệu OpenAPI hoàn chỉnh):

```yaml
operation: requestReportExport
method: POST
path: /v1/report-exports
acceptedResponse:
  status: 202
  headers:
    Location: /v1/operations/{operationId}
  body:
    operationId: string
    status: PENDING
statusEndpoint:
  method: GET
  path: /v1/operations/{operationId}
  states: [PENDING, RUNNING, SUCCEEDED, FAILED]
  resultWhenSucceeded: /v1/reports/{reportId}
security:
  operationAccess: owner-or-authorized-tenant-role
recovery:
  idempotencyKey: required
  pollRate: bounded-by-contract
```

Để triển khai thực tế, các trường ví dụ phải được chuyển sang schema và response hợp lệ của công cụ định nghĩa contract đang dùng. Đừng chỉ ghi `Location` trong tài liệu mà quên test response khi đi qua API gateway.

## 16. Các lỗi thiết kế phổ biến

| Thiết kế sai | Hậu quả | Cách cải thiện |
|---|---|---|
| POST tạo đơn trả `201` nhưng `Location` trỏ đến collection `/v1/orders` | Client không tìm được đơn vừa tạo | Trả URI của tài nguyên chính `/v1/orders/{id}`. |
| Tác vụ còn chờ nhưng server trả `201` với `Location` của file chưa có | Client GET nhận `404` và hiểu sai thành thất bại | Dùng `202` + URL theo dõi theo hợp đồng, hoặc giải thích rõ job resource đã được tạo. |
| Server trả `202` nhưng không có cách lấy kết quả sau đó | Client không biết lúc nào thành công/thất bại | Công bố operation ID và status URL hoặc callback có cơ chế phục hồi. |
| Client nghĩ `Location` của mọi `202` luôn là tài nguyên cuối | GET sai đích hoặc diễn giải sai trạng thái | Định nghĩa rõ URI đó là **operation/status** hay **result**. |
| Dùng `Content-Location` để chỉ nơi poll | Sai ý nghĩa representation của HTTP | Dùng URL trong body/`Location` theo quy ước/`Link` có relation rõ. |
| Backend trả URL `http://service.internal:8080/...` | Client không truy cập được hoặc lộ hostname nội bộ | Tạo URI công khai qua cấu hình tin cậy/gateway. |
| Client nối `o_204` sau URL request thay vì đọc `Location` | Sai prefix/version/tenant | Giải quyết URI reference chính xác, tôn trọng đích công bố. |
| GET trạng thái `200`/`FAILED` bị UI báo “Hoàn thành” | Nhầm thành công HTTP với kết quả nghiệp vụ | Kiểm tra `status` và kết quả cuối của operation. |
| Poll liên tục mỗi 100 ms | Quá tải status service | Poll có giới hạn, backoff/jitter, rate limit, event khi thích hợp. |
| Khi POST timeout, tạo key mới và gửi lại | Có thể tạo hai tài nguyên/tác vụ | Giữ cùng idempotency key; tra cứu/đối soát. |
| GET operation theo ID bất kỳ không kiểm tra tenant | Lộ trạng thái và dữ liệu tác vụ người khác | Phân quyền đối tượng trên từng GET và link kết quả. |
| Trả URL kết quả ký có hạn rồi cache công khai | Rò rỉ token truy cập và liên kết nhạy cảm | Quy định cache/TTL và kiểm soát truy cập phù hợp. |

## 17. Checklist kiểm thử hợp đồng

Kiểm thử nên đi qua **endpoint công khai như client thật sử dụng**, không chỉ gọi trực tiếp service trong mạng nội bộ.

| Kịch bản | Kiểm tra kỳ vọng |
|---|---|
| POST tạo tài nguyên thành công | `201`, `Location` xác định đúng tài nguyên chính, GET được theo quyền. |
| POST tạo tài nguyên với một ID không được phép đặt trước | Server cấp ID an toàn, client không điều khiển URI đích tùy tiện. |
| Request có nhiều hiệu ứng phụ | `Location` chỉ tài nguyên chính, body/link mô tả tài nguyên liên quan khi cần. |
| Response 201 không có body | Client vẫn biết URI và không đợi JSON nếu hợp đồng không trả. |
| POST tác vụ lâu | `202`, URL theo dõi theo quy ước, body nói rõ chưa hoàn tất. |
| GET status đang chạy | `200` + `RUNNING`/`PENDING`, không tự coi operation thành công. |
| GET status kết thúc thành công | `SUCCEEDED` và link kết quả GET được theo quyền. |
| GET status kết thúc thất bại | `FAILED` + lỗi có cấu trúc, không lẫn với lỗi GET status. |
| Chuyển hướng 303 | `Location` trỏ đúng kết quả, client dùng phương thức thích hợp. |
| Location tương đối và qua gateway | Resolve đúng URI ngoài, không lộ địa chỉ nội bộ. |
| Location tới host không được phép | Client không tự gửi credential hoặc gọi đích nội bộ. |
| POST đã commit nhưng response bị mất | Retry cùng key/tra cứu không tạo trùng, khôi phục được URI gốc. |
| POST cùng key nhưng payload khác | Bị từ chối nhất quán, không trả nhầm dữ liệu khách khác. |
| Poll song song/cực nhanh | Có giới hạn, không tạo tải tăng không kiểm soát; xử lý `429`. |
| Operation đã hết thời gian lưu | `404`/`410` theo hợp đồng; không báo tác vụ chắc chắn thất bại. |
| User khác tenant truy cập operation | Không được xem status/metadata/kết quả trái quyền. |
| Thay đổi tên miền và prefix tại proxy | Response `Location` vẫn công bố URL hợp lệ cho client. |
| Tài nguyên kết quả cache/ETag | Không trộn validator giữa operation và result; không cache dữ liệu riêng công khai. |

### Thử bằng curl trong môi trường test

Tạo tài nguyên:

```bash
curl -i --max-time 10 \
  -X POST \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-order-intent-001' \
  --data '{"customerId":"c_17","items":[{"productId":"p_204","quantity":2}]}' \
  'https://api.example.test/v1/orders'
```

Theo dõi một tác vụ **đã được tạo trong môi trường test**:

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/operations/op_901'
```

`example.test` là miền ví dụ. Nếu API thật yêu cầu xác thực, dùng credential được quản lý an toàn, không ghi token thật vào shell history hay log. Kiểm tra **status, header `Location`, body và trạng thái nghiệp vụ thực tế**; không coi test đạt chỉ vì response có chuỗi URL.

## 18. Bài tập tình huống: dịch vụ tạo báo cáo doanh thu

Một nhóm phát triển triển khai API:

```text
POST /v1/revenue-reports
GET  /v1/revenue-reports/{reportId}
GET  /v1/report-operations/{operationId}
```

Yêu cầu: báo cáo nhỏ có thể tạo ngay, báo cáo lớn mất vài phút. Client muốn theo dõi tiến trình, không tạo báo cáo trùng khi mạng chập chờn, chỉ chủ sở hữu được xem kết quả và các URL phải hoạt động qua reverse proxy.

Nhóm đang đề xuất:

- Với mọi POST, trả `201 Created`, `Location: /v1/revenue-reports/r_501` ngay cả khi worker chưa tạo file.
- Khi báo cáo lớn chưa xong, `GET /revenue-reports/r_501` trả `404`.
- Client timeout sẽ tự gửi POST lại bằng key mới.
- Mọi response `202` sẽ được coi là “báo cáo thành công”.
- Backend đặt `Location: http://reports.internal:8080/report/r_501`.
- `GET /report-operations/op_901` không kiểm tra tenant vì ID có dạng UUID.

**Hãy trả lời:**

1. Đề xuất status và `Location` phù hợp cho hai trường hợp tạo ngay và chạy nền.
2. Với tác vụ nền, thiết kế representation của status resource qua các trạng thái `PENDING`, `RUNNING`, `SUCCEEDED` và `FAILED`.
3. Có thể dùng `303 See Other` ở bước nào và nó khác `307` ra sao?
4. Vì sao `404` của URL báo cáo chưa có hoặc `504` của gateway chưa đủ chứng minh POST thất bại?
5. Cần dùng idempotency key và endpoint tra cứu như thế nào để phục hồi sau khi response POST bị mất?
6. Kiểm thử nào chứng minh không lộ URL nội bộ, không lộ dữ liệu tenant khác và không poll quá mức?
7. Nếu operation đã `SUCCEEDED` nhưng URL ký tải file hết hạn, có nghĩa tác vụ thất bại không? Cần công bố cơ chế gì?

**Gợi ý giải quyết:**

- **(1)** Báo cáo đã tạo xong có thể trả `201` + `Location: /v1/revenue-reports/r_501`. Tác vụ chưa xong có thể trả `202` + `Location: /v1/report-operations/op_901` **theo quy ước đã tài liệu hóa**, cùng ID và status trong body.
- **(2)** Mỗi operation có ID, status, thời điểm cập nhật; `SUCCEEDED` trả link tới báo cáo; `FAILED` trả mã lý do có cấu trúc. `200` của GET status chỉ xác nhận việc đọc thành công.
- **(3)** `303` có thể chuyển client đến tài nguyên báo cáo hoàn chỉnh để GET. `307` giữ method/body khi redirect, không phù hợp để thay thế một luồng “POST xong, hãy GET kết quả” mà không cân nhắc cụ thể.
- **(4)** Báo cáo chưa tồn tại không có nghĩa task chưa chạy; `504` không bảo đảm backend rollback. Client phải tra cứu trạng thái/đối soát.
- **(5)** Client tạo key ổn định cho một ý định xuất báo cáo trước khi gửi; server ràng buộc key và payload, trả cùng operation hoặc kết quả khi retry trong phạm vi cam kết.
- **(6)** Kiểm thử qua gateway để bảo đảm `Location` dùng public HTTPS URL, không có host nội bộ; thử cross-tenant GET operation/result bị chặn; thử polling vượt ngưỡng nhận xử lý rate limit.
- **(7)** Không. Task vẫn `SUCCEEDED`; client cần cơ chế được ủy quyền để lấy URL tải mới hoặc yêu cầu truy xuất kết quả theo hợp đồng và thời gian lưu.

**Bài tập mở rộng:** Viết OpenAPI response definitions cho `201`, `202` và `303` (bao gồm `Location`, body, schema lỗi); sau đó viết một test giả lập “backend đã commit operation nhưng gateway làm mất response” và kiểm tra client khôi phục được đúng `operationId`.

## 19. Kết luận

**`Location` là metadata mang ý nghĩa theo mã trạng thái, không phải một URL có ý nghĩa cố định trong mọi response.** Với `201 Created`, nó thường chỉ tài nguyên chính mới được tạo; với `3xx`, nó chỉ đích chuyển hướng. Với `202 Accepted`, API **có thể chủ động dùng `Location` làm URI theo dõi tác vụ** nhưng phải công bố rõ quy ước đó và cung cấp schema trạng thái để client không nhầm tiếp nhận với hoàn tất.

Một thiết kế tích hợp tốt đi xa hơn một header: URI phải giải quyết đúng qua gateway, tài nguyên theo dõi cần phân quyền và thời gian sống, client phải có polling có giới hạn hoặc cơ chế thông báo phù hợp, và các thao tác ghi cần định danh ý định/đối soát để phục hồi khi response mất. Hãy kiểm thử cả **kết quả HTTP lẫn trạng thái nghiệp vụ**, bởi một response bị mất không tự chứng minh rằng server chưa thực hiện công việc.

**Tài liệu tham khảo:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (status 201/202/303, `Location`, `Content-Location`, method); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (relative URI reference và resolution); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (quan hệ liên kết); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (biểu diễn lỗi); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả response headers và schema); [W3C Trace Context](https://www.w3.org/TR/trace-context/) (truy vết xuyên dịch vụ).
