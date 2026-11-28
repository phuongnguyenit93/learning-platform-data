# Phản hồi xung đột và hướng dẫn phía gọi đọc lại hoặc hợp nhất thay đổi

## 1. Vì sao API cần trả lời “có xung đột” thay vì âm thầm ghi đè?

Một hệ thống quản lý đơn hàng được sử dụng đồng thời bởi cổng quản trị, ứng dụng kho và một đối tác giao vận. Hai nhân viên cùng mở đơn `ord-501` khi ghi chú giao hàng đang là **“Giao buổi sáng”**.

- **Client A** đổi ghi chú thành **“Giao sau 15 giờ”**.
- **Client B** đổi địa chỉ nhận thành một địa chỉ mới, hoặc cũng sửa ghi chú thành **“Gọi trước khi giao”**.
- Nếu cả hai gửi toàn bộ bản sao đơn được đọc từ đầu, request đến sau có thể **ghi đè thay đổi của request đến trước** mà không ai biết.

Hiện tượng này gọi là **lost update**. Một phản hồi `200 OK` hoặc `204 No Content` cho mọi lần ghi chưa chắc chứng minh rằng ý định của từng người được giữ lại.

Ví dụ nguy hiểm khi API cho phép thay thế toàn bộ mà không kiểm tra phiên bản:

~~~http
PUT /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "deliveryNote": "Giao sau 15 giờ",
  "deliveryAddress": "Địa chỉ cũ"
}
~~~

Nếu B vừa cập nhật địa chỉ nhưng A không biết và vẫn gửi địa chỉ cũ, dữ liệu mới của B có thể biến mất. **Lỗi không nằm ở JSON sai cú pháp**, mà nằm ở việc hai bên sửa dựa trên **các phiên bản trạng thái khác nhau**.

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là một **hợp đồng giao tiếp giữa các hệ thống**. Vì vậy, hợp đồng cập nhật phải nói rõ: khi phát hiện xung đột thì server **không được lặng lẽ ghi đè**; response phải cho client biết **xung đột gì, có thể đọc lại ở đâu, nên giữ hay hợp nhất thay đổi thế nào và khi nào được gửi một yêu cầu mới**.

Bài này thuộc chương **“Tính lũy đẳng, đồng thời và tính nhất quán”**, tập trung vào phản hồi xung đột và cách phục hồi có kiểm soát.

### Sau bài học, bạn có thể

1. Phân biệt xung đột **phiên bản**, xung đột **trạng thái nghiệp vụ** và lỗi **validation**.
2. Dùng **ETag, If-Match** và **optimistic concurrency control** để tránh lost update.
3. Phân biệt **409 Conflict**, **412 Precondition Failed** và **428 Precondition Required**.
4. Thiết kế lỗi có mã ổn định, hướng dẫn **GET lại, so sánh, hợp nhất hoặc yêu cầu người dùng quyết định**.
5. Hiểu **three-way merge**, xử lý **PUT, PATCH, JSON Patch, JSON Merge Patch** và trường hợp không được tự hợp nhất.
6. Kiểm tra atomicity ở database, tính idempotent, retry và các giới hạn về bảo mật/tenant.
7. Xây API contract, client flow, bộ kiểm thử và checklist triển khai.

## 2. Mô hình cơ bản: base, ours, theirs và phiên bản tài nguyên

Để giải quyết xung đột, cần phân biệt **ba trạng thái**:

| Thuật ngữ | Nghĩa | Trong ví dụ |
| --- | --- | --- |
| **Base** | Phiên bản client đã đọc trước khi bắt đầu chỉnh sửa | `v7`: ghi chú “Giao buổi sáng” |
| **Ours** | Những thay đổi client muốn áp dụng lên base | A muốn “Giao sau 15 giờ” |
| **Theirs / Current** | Trạng thái mới nhất mà server đã chấp nhận | `v8`: B vừa đổi địa chỉ hoặc ghi chú |

Nếu **ours** và **theirs** thay đổi **cùng trường theo hai cách không tương thích**, hệ thống có một xung đột thực sự cần xử lý. Nếu mỗi bên sửa các trường độc lập, có thể tồn tại cách **hợp nhất an toàn**; nhưng vẫn phải kiểm tra quy tắc nghiệp vụ và các ràng buộc xuyên trường.

### 2.1. Hai loại xung đột hay gặp

**Xung đột kỹ thuật về phiên bản:** Client gửi thay đổi dựa trên ETag `v7`, server đã ở `v8`. Điều kiện cập nhật thất bại. Đây là trường hợp điển hình của **HTTP 412** nếu request dùng precondition `If-Match`.

**Xung đột nghiệp vụ:** Đơn đang ở trạng thái `CANCELLED` nhưng client yêu cầu `confirm`. Dù client có đọc phiên bản mới nhất, hành động vẫn không được phép theo state machine. **HTTP 409** thường phù hợp nếu hành động xung đột với trạng thái hiện tại.

### 2.2. Không dùng thời gian client làm bằng chứng phiên bản

Hai client có thể có đồng hồ khác nhau, timestamp bị làm tròn hoặc dữ liệu được ghi ở nhiều node. Một trường như `updatedAt` hữu ích cho hiển thị/đồng bộ, nhưng nếu dùng để chặn lost update thì server phải định nghĩa **độ chính xác, quy tắc so sánh và cập nhật nguyên tử**.

Một **revision/version do server kiểm soát** hoặc **strong ETag** thường rõ ràng hơn cho điều kiện cập nhật. Không so sánh chuỗi timestamp do client tự tạo như thể đó là bằng chứng toàn cục chắc chắn.

## 3. Các mã HTTP: đừng gọi mọi lỗi cập nhật là “Conflict”

| HTTP status | Khi nào phù hợp | Client nên làm gì |
| --- | --- | --- |
| **200 OK** | Thao tác thành công và trả representation/kết quả | Cập nhật trạng thái local từ response |
| **204 No Content** | Thao tác thành công, không có body | Ghi nhận thành công; dùng metadata/version mới nếu server cung cấp |
| **400 Bad Request** | Request không thể parse hoặc query sai cú pháp | Sửa request |
| **401 Unauthorized** | Thiếu/không hợp lệ thông tin xác thực | Xử lý credential hợp lệ, có giới hạn |
| **403 Forbidden** | Bên gọi không được phép thao tác | Dừng và xử lý quyền |
| **404 Not Found** | Tài nguyên không tồn tại hoặc không được tiết lộ | Kiểm tra URI/phạm vi quyền |
| **409 Conflict** | Hành động mâu thuẫn với trạng thái hiện tại hay bất biến nghiệp vụ | Đọc trạng thái, sửa ý định hoặc yêu cầu quyết định |
| **412 Precondition Failed** | Điều kiện HTTP gửi kèm, như `If-Match`, đánh giá không thành công | Đọc lại version và hợp nhất theo policy |
| **422 Unprocessable Content** | Nội dung hợp cú pháp nhưng không đạt quy tắc xử lý | Sửa dữ liệu/ràng buộc |
| **428 Precondition Required** | Server yêu cầu precondition cho cập nhật nhưng client chưa gửi | GET trước, thêm `If-Match` phù hợp |
| **429 Too Many Requests** | Vượt giới hạn yêu cầu | Chờ theo chính sách, không retry mù |
| **503 Service Unavailable** | Service tạm không sẵn sàng | Retry có giới hạn nếu an toàn về side effect |

**Không có quy tắc rằng mọi cạnh tranh ghi phải trả 409.** Khi lỗi trực tiếp là **HTTP precondition thất bại**, 412 mô tả chính xác hơn. Khi yêu cầu sai nội dung, 422/400 phù hợp hơn. Khi một thao tác không hợp lệ với state machine, 409 thường thể hiện rõ vấn đề.

### 3.1. Mã lỗi nghiệp vụ vẫn cần thiết

Cùng là `409`, nhưng:

- `ORDER_ALREADY_CANCELLED`: đơn đã bị hủy.
- `ORDER_STATE_CONFLICT`: trạng thái không cho thực hiện hành động.
- `EXTERNAL_REFERENCE_ALREADY_USED`: mã tham chiếu đã thuộc đối tượng khác.
- `OPERATION_IN_PROGRESS`: một tác vụ cùng loại vẫn đang chạy theo quy ước hệ thống.

Những tình huống này dẫn đến **các hướng phục hồi khác nhau**. Client không nên chỉ có một nhánh `if status==409 then retry()`.

## 4. ETag: dấu nhận diện phiên bản representation

Một cách thông dụng để hỗ trợ optimistic concurrency qua HTTP là cho server trả **ETag** khi client đọc tài nguyên.

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v7"
Cache-Control: private, no-store

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Giao buổi sáng",
  "deliveryAddress": "Địa chỉ A"
}
~~~

ETag là **entity tag do server phát hành cho selected representation**. Giá trị `"order-501-v7"` chỉ là **opaque tag minh họa**: client không nên tự tính `v8`, cắt chuỗi hoặc dùng ID/version suy đoán thay cho ETag server đã cấp.

### 4.1. Strong ETag và weak ETag

Ví dụ:

~~~http
ETag: "order-501-v7"
~~~

là **strong entity tag** theo cú pháp nếu không có tiền tố `W/`. Trong khi:

~~~http
ETag: W/"order-501-v7"
~~~

là **weak entity tag**.

**If-Match sử dụng phép so sánh strong**, vì vậy weak entity tag không phải lựa chọn phù hợp để đảm bảo thay đổi chính xác trên bản đang sửa. Nếu API hỗ trợ conditional update bằng `If-Match`, nên trả **strong ETag** cho representation có thể cập nhật theo hợp đồng.

Không coi ETag đơn thuần là số phiên bản database và tự triển khai tùy tiện: server phải đảm bảo tag phản ánh những thay đổi cần được phát hiện cho selected representation theo ngữ nghĩa HTTP.

### 4.2. ETag phụ thuộc representation

ETag có thể khác khi server chọn representation khác qua content negotiation, encoding hoặc projection. Hợp đồng cần xác định **URL/representation nào là nguồn ETag để cập nhật**, thay vì giả định một ETag dùng an toàn cho mọi biến thể của resource.

Với API có nhiều dạng response, cần thiết kế rõ cách gắn version cập nhật và tránh dùng ETag của một representation không liên quan.

### 4.3. ETag không phải secret hoặc quyền truy cập

Client vẫn phải gửi credential và server vẫn phải kiểm tra tenant, object-level authorization và field-level authorization. Có ETag đúng **không cấp quyền ghi**. Không dùng ETag làm “mật khẩu bí mật” cho một đối tượng.

## 5. If-Match: cập nhật chỉ khi trạng thái chưa đổi

Sau khi đọc `v7`, client gửi PATCH kèm điều kiện:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json
If-Match: "order-501-v7"

{
  "deliveryNote": "Giao sau 15 giờ"
}
~~~

Nếu trạng thái vẫn phù hợp với strong ETag `"order-501-v7"`, server có thể thực thi thao tác và trả ETag mới:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v8"

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Giao sau 15 giờ",
  "deliveryAddress": "Địa chỉ A"
}
~~~

Nếu một client khác đã cập nhật resource trước, precondition không còn khớp:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Tài nguyên đã được thay đổi",
  "status": 412,
  "code": "RESOURCE_VERSION_CHANGED",
  "detail": "Phiên bản dùng để cập nhật không còn là phiên bản hiện tại.",
  "resource": "/v1/orders/ord-501"
}
~~~

**Ý nghĩa:** server không thực thi thay đổi dựa trên trạng thái cũ khi precondition thất bại, theo quy tắc HTTP. Một ngoại lệ hẹp của HTTP conditional requests liên quan việc server xác định thao tác tương ứng đã thành công trước đó cần được triển khai đúng chuẩn; không lấy ngoại lệ này làm lý do bỏ qua version check.

### 5.1. Không được “sửa” 412 bằng cách đổi ETag mà giữ nguyên toàn bộ body cũ

Hành vi không an toàn:

~~~text
PATCH/PUT với If-Match: "v7" -> 412
GET -> nhận ETag: "v8"
PUT lại toàn bộ payload cũ nhưng thay If-Match: "v8"
~~~

Nếu PUT chứa bản sao cũ của các field khác, thao tác mới có thể **ghi đè thay đổi mà server vừa nhận ở v8**. **Phải so sánh và hợp nhất dữ liệu**, không chỉ làm mới header.

### 5.2. If-Match: * dùng để làm gì?

~~~http
If-Match: *
~~~

Theo HTTP, ký hiệu này yêu cầu có representation hiện tại phù hợp để method được thực hiện; **nó không yêu cầu khớp một phiên bản cụ thể**. Vì vậy, `If-Match: *` có thể hữu ích khi không muốn tạo tài nguyên mới nếu tài nguyên chưa tồn tại, nhưng **không thay thế ETag cụ thể để chống lost update**.

### 5.3. Khi nào phải gửi If-None-Match: *?

Một trường hợp khác là **tạo tại một URI xác định chỉ khi tài nguyên chưa tồn tại**:

~~~http
PUT /v1/orders/external-781 HTTP/1.1
Content-Type: application/json
If-None-Match: *

{
  "externalOrderId": "external-781",
  "status": "DRAFT"
}
~~~

Nếu tại URI này đã có representation phù hợp, điều kiện không thỏa và server có thể trả **412 Precondition Failed**. Đây là cơ chế **create-if-absent**, khác với **update-if-unchanged** qua `If-Match`.

## 6. Diễn tiến của hai client: từ v7 tới xung đột v8

Giả sử A và B cùng đọc phiên bản `v7`.

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant API as Orders API
    participant B as Client B
    A->>API: GET /orders/501
    API-->>A: 200 ETag "v7"
    B->>API: GET /orders/501
    API-->>B: 200 ETag "v7"
    B->>API: PATCH address + If-Match "v7"
    API-->>B: 200 ETag "v8"
    A->>API: PATCH deliveryNote + If-Match "v7"
    API-->>A: 412 RESOURCE_VERSION_CHANGED
    A->>API: GET /orders/501
    API-->>A: 200 ETag "v8"
    A->>A: So sánh base, ours, theirs và quyết định
    A->>API: PATCH đã hợp nhất + If-Match "v8"
    API-->>A: 200 ETag "v9"
~~~

**Điểm quan trọng:** A không cần biết B là ai để phát hiện version đã thay đổi. A cần server bảo vệ thao tác ghi **nguyên tử với việc kiểm tra phiên bản**. Sau đó A có thể giải quyết xung đột theo chính sách trường dữ liệu.

### 6.1. Vì sao không dùng chiến lược last-write-wins cho mọi thứ?

Nếu API chấp nhận request đến sau bất kể version, các thay đổi có thể mất âm thầm. Với trường **ghi chú mang tính cá nhân**, tổ chức có thể chọn một chính sách tương đối linh hoạt. Nhưng với **địa chỉ giao hàng, số lượng, hạn mức, trạng thái thanh toán hoặc quyền**, last-write-wins có thể gây thiệt hại nghiệp vụ.

Last-write-wins là **một chính sách xung đột có chủ ý**, không phải mặc định an toàn.

### 6.2. Version check không thay quy tắc trạng thái

Ngay cả khi A GET v8 và có ETag mới, nếu B đã **hủy đơn**, PATCH đổi thông tin giao có thể bị từ chối vì đơn không cho sửa nữa. Khi đó server có thể trả 409 theo quy tắc state machine sau khi precondition hợp lệ.

## 7. 428 Precondition Required: bắt client đọc trước khi sửa

Một API muốn bảo vệ cập nhật bằng điều kiện phiên bản có thể **bắt buộc `If-Match`** cho PUT/PATCH/DELETE.

Request thiếu precondition:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json

{ "deliveryNote": "Giao sau 15 giờ" }
~~~

Response minh họa:

~~~http
HTTP/1.1 428 Precondition Required
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/precondition-required",
  "title": "Thiếu điều kiện cập nhật",
  "status": 428,
  "code": "IF_MATCH_REQUIRED",
  "detail": "Hãy GET tài nguyên, lấy ETag và gửi lại cập nhật với If-Match."
}
~~~

**428 không có nghĩa tài nguyên chắc chắn bị sửa bởi người khác**. Nó chỉ cho biết **request chưa cung cấp điều kiện** mà server yêu cầu.

### 7.1. Hành động phía gọi với 428

1. GET tài nguyên theo quyền hiện tại.
2. Lưu **ETag đúng representation** và trạng thái base.
3. Áp dụng thay đổi mong muốn lên base.
4. Gửi request có `If-Match`.
5. Nếu nhận 412, chuyển sang **luồng đọc lại/hợp nhất** chứ không tự vô hiệu precondition.

Một SDK nên hiển thị lỗi `IF_MATCH_REQUIRED` cho tích hợp chưa biết quy tắc, thay vì tự “chữa” bằng `If-Match: *`.

## 8. 409 Conflict: phiên bản có thể đúng nhưng thao tác vẫn trái nghiệp vụ

Ví dụ đối tác muốn xác nhận đơn đã bị hủy:

~~~http
POST /v1/orders/ord-501/confirmations HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{ "confirmedBy": "partner-a" }
~~~

Server thấy trạng thái hiện tại là `CANCELLED`. Phản hồi:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Không thể xác nhận đơn",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "Đơn không ở trạng thái cho phép xác nhận.",
  "currentState": "CANCELLED",
  "allowedActions": []
}
~~~

Trường `currentState` và `allowedActions` là **extension do API minh họa định nghĩa**, chỉ trả khi caller có quyền xem chúng. Không có chuyện cứ thêm một giây rồi POST lại là lệnh sẽ thành công.

### 8.1. Các loại 409 thường gặp

| Code ứng dụng | Nguyên nhân | Hành động đúng |
| --- | --- | --- |
| `ORDER_STATE_CONFLICT` | Transition không hợp lệ | GET trạng thái mới, chọn hành động khác |
| `RESOURCE_ALREADY_EXISTS` | Tài nguyên/khóa nghiệp vụ đã được dùng | Đối soát đối tượng hiện có, không tạo trùng |
| `DUPLICATE_EXTERNAL_ID` | Mã tham chiếu nguồn đã thuộc bản ghi khác | Kiểm tra business ID và dữ liệu |
| `INVENTORY_HOLD_CONFLICT` | Không thể giữ hàng theo điều kiện hiện tại | Đọc tồn/hold, cập nhật ý định |
| `OPERATION_IN_PROGRESS` | Một operation đang xử lý theo chính sách | Tra cứu operation/status URL, có thể đợi theo contract |
| `TEMPORARY_RESOURCE_LOCK` | Khóa tạm theo policy ứng dụng | Có thể chờ có giới hạn nếu hợp đồng nói rõ |

**409 không tự quy định `retryable=true`.** Với xung đột trạng thái vĩnh viễn, retry mù chỉ lãng phí lưu lượng; với khóa tạm, server có thể công bố cách chờ. Client phải phân nhánh theo **error code** và thông tin trạng thái đáng tin.

## 9. Phân biệt 409, 412, 422 bằng ba câu hỏi

Một request cập nhật có thể thất bại vì nhiều nguyên nhân. Hãy hỏi theo thứ tự khái niệm:

1. **HTTP precondition có được cung cấp và có khớp không?** Nếu không, **412** cho precondition thất bại.
2. **Body có hợp lệ theo schema/ràng buộc dữ liệu không?** Nếu không, **400/422** theo hợp đồng.
3. **Thao tác có được phép với trạng thái nghiệp vụ hiện tại không?** Nếu không, **409** khi xung đột trạng thái là nguyên nhân phù hợp.

Trật tự xử lý trong triển khai còn phụ thuộc **xác thực, phân quyền và các quy tắc đánh giá precondition của HTTP**; bảng trên là **cách phân loại lỗi**, không phải một pipeline tuyệt đối cho mọi middleware.

| Request | Trạng thái server | Lỗi điển hình |
| --- | --- | --- |
| `PATCH If-Match: "v7"` | ETag hiện tại `"v8"` | **412** |
| `PATCH` thiếu `If-Match` khi API bắt buộc | Bất kỳ | **428** |
| `PATCH quantity=-2` | Giá trị vi phạm schema | **422** hoặc 400 |
| `POST confirm` | Đơn đã `CANCELLED` | **409** |
| `GET /orders/unknown` | Không có/không được tiết lộ | **404** |
| `PATCH` không có quyền trên tenant | Trái phạm vi quyền | **403/404** theo policy |

Với lỗi đồng thời, **status + mã lỗi ổn định + hành động phục hồi** hữu ích hơn chỉ trả chuỗi “Conflict”.

## 10. Error response nên cung cấp gì để client xử lý được?

RFC 9457 **Problem Details for HTTP APIs** cung cấp cấu trúc chuẩn cho lỗi HTTP. Một hợp đồng có thể bổ sung metadata hướng dẫn phục hồi:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store
Link: </v1/orders/ord-501>; rel="alternate"

{
  "type": "https://api.example.com/problems/resource-version-changed",
  "title": "Phiên bản đã thay đổi",
  "status": 412,
  "code": "RESOURCE_VERSION_CHANGED",
  "detail": "Dữ liệu đã đổi kể từ lần bạn đọc gần nhất.",
  "resource": "/v1/orders/ord-501",
  "resolution": "REFETCH_AND_MERGE",
  "requestId": "req-901"
}
~~~

**Lưu ý:** `code`, `resource`, `resolution`, `requestId` là **extension members của API**, không phải trường bắt buộc của RFC 9457. `Link` ở ví dụ là một liên kết minh họa; muốn máy khách phụ thuộc vào quan hệ link để phục hồi, hợp đồng phải xác định rõ. Đôi khi chỉ cần `resource` hoặc URI đã gọi.

### 10.1. Nên cung cấp

- HTTP status phù hợp.
- `type` và `code` ổn định để client phân nhánh.
- `title`/`detail` đủ cho con người, không phải thứ client phải parse.
- Tham chiếu URI có thể **GET lại** nếu caller có quyền.
- Hướng hành động: `REFETCH_AND_MERGE`, `RESOLVE_BUSINESS_STATE` hoặc `FIX_REQUEST`.
- `requestId` để điều tra lỗi.
- Metadata an toàn về phiên bản hoặc trường xung đột, nếu thực sự cần.

### 10.2. Không nên cung cấp

- Toàn bộ bản ghi mới nhất nếu bên gọi chưa được kiểm tra quyền đọc.
- Secret, internal notes, access token, dữ liệu tenant khác hoặc stack trace.
- Chữ ký/khóa nội bộ, nội dung idempotency store không cần thiết.
- Hướng dẫn “thay ETag bằng giá trị này rồi gửi lại toàn bộ” mà không kiểm tra merge.
- Chuỗi `retryable=true` mơ hồ khiến client retry thao tác ghi có side effect.

### 10.3. Có cần trả current ETag ngay trong lỗi không?

Có API cung cấp một revision hoặc URI để hỗ trợ đọc lại. Nhưng **ETag dùng cho GET và representation phải có ngữ nghĩa nhất quán**; cách đơn giản, ít mơ hồ là trả hướng dẫn **GET lại**, nhận representation cùng ETag từ response mới, rồi hợp nhất trước khi cập nhật.

Nếu muốn cung cấp current version trong lỗi, phải định nghĩa rõ **nó có được dùng cho If-Match hay chỉ là metadata**, tránh khiến client bỏ qua việc đọc trạng thái mới.

## 11. Client nên làm gì ngay sau 412? Quy trình đọc lại–so sánh–hợp nhất

Một flow thực dụng:

~~~mermaid
flowchart TD
    A["Gửi thay đổi kèm If-Match từ base"] --> B{"HTTP response?"}
    B -->|"200/204"| S["Thành công, lưu trạng thái/version mới"]
    B -->|"412"| C["GET resource hiện tại theo quyền"]
    B -->|"428"| D["Lấy ETag và khởi tạo điều kiện cập nhật"]
    D --> C
    B -->|"409"| E["Đọc error code và trạng thái nghiệp vụ"]
    B -->|"400/422"| F["Sửa input, không retry nguyên request"]
    C --> G{"So sánh base / ours / theirs"}
    G -->|"Độc lập và được policy cho phép"| H["Xây thay đổi đã hợp nhất"]
    G -->|"Cùng trường hoặc có invariant liên quan"| I["Yêu cầu quyết định/hợp tác người dùng"]
    H --> J["Gửi request mới với If-Match hiện tại"]
    J --> B
    E --> K["Hủy thao tác, đổi quy trình hoặc đối soát"]
~~~

Sơ đồ giản lược. Trong triển khai phải có **giới hạn số vòng giải quyết xung đột**, deadline, quyền dữ liệu và khả năng abort. Không để client lặp GET/PATCH vô hạn khi tài nguyên đang thay đổi liên tục.

### 11.1. Các bước chi tiết

1. **Lưu base và ý định** khi người dùng bắt đầu sửa; không chỉ giữ JSON mới.
2. Gửi request với `If-Match` hoặc điều kiện đã công bố.
3. Nếu thành công, cập nhật local state từ response/metadata.
4. Nếu **412**, không coi đây là lỗi mạng tạm thời. **GET** bản mới theo URI/caller hiện tại.
5. Nếu GET trả **403/404**, dừng: quyền hoặc tài nguyên có thể đã đổi.
6. So sánh **base → ours** để xác định field mà người dùng thật sự thay đổi.
7. So sánh **base → theirs** để xác định field thay đổi từ server.
8. Nếu không xung đột và các bất biến nghiệp vụ còn đúng, tạo payload **hợp nhất**.
9. Nếu xung đột thật, trình bày cho người có quyền chọn **giữ bản đang có, áp dụng ý định mới, sửa thủ công hoặc hủy**.
10. Gửi request mới với **ETag mới**, kiểm tra response một lần nữa.
11. Nếu lại nhận 412, xử lý có giới hạn; có thể yêu cầu người dùng tải lại hoặc chuyển phối hợp.
12. Ghi nhận các quyết định ở mức audit thích hợp, tránh log payload nhạy cảm.

### 11.2. Không tự động áp dụng ý định đã lỗi thời

Ví dụ người dùng chọn **hủy đơn** nhưng sau lần GET mới đơn đã **SHIPPED**. Không thể đơn giản rebase một lệnh hủy bằng ETag mới và gửi lại; phải kiểm tra state machine và chính sách hoàn trả/chuyển giao.

**Refresh state** là điều kiện cần để hiểu xung đột, không phải giấy phép gửi lại mọi ý định.

## 12. Three-way merge: phân biệt trường độc lập và trường xung đột

**Three-way merge** là so sánh ba bản `base`, `ours`, `theirs` để quyết định kết quả mong muốn.

### 12.1. Ví dụ hai bên sửa các field độc lập

Base `v7`:

~~~json
{
  "deliveryNote": "Giao buổi sáng",
  "deliveryAddress": "Địa chỉ A",
  "receiverPhone": "000-000-000"
}
~~~

Client A muốn:

~~~json
{
  "deliveryNote": "Giao sau 15 giờ",
  "deliveryAddress": "Địa chỉ A",
  "receiverPhone": "000-000-000"
}
~~~

Server `v8` sau khi B sửa:

~~~json
{
  "deliveryNote": "Giao buổi sáng",
  "deliveryAddress": "Địa chỉ B",
  "receiverPhone": "000-000-000"
}
~~~

Chỉ khi nghiệp vụ cho phép kết hợp hai thay đổi độc lập, A có thể chuẩn bị trạng thái mới:

~~~json
{
  "deliveryNote": "Giao sau 15 giờ",
  "deliveryAddress": "Địa chỉ B",
  "receiverPhone": "000-000-000"
}
~~~

và gửi với `If-Match` của **v8**, không phải v7. Với PATCH, có thể chỉ gửi trường `deliveryNote` sau khi đã kiểm tra tình trạng hiện tại; với PUT full replacement, phải dùng **toàn bộ dữ liệu đã hợp nhất**.

### 12.2. Bảng quyết định field-level

| Base | Ours | Theirs | Xử lý gợi ý |
| --- | --- | --- | --- |
| `A` | `A` | `B` | A không đổi field; dùng `B` |
| `A` | `B` | `A` | Chỉ ours đổi; có thể dùng `B` |
| `A` | `B` | `B` | Cả hai cùng đặt `B`; thường không xung đột |
| `A` | `B` | `C` | Hai ý định khác nhau; phải quyết định |
| `A` | *xóa field* | `B` | Xóa vs cập nhật, thường cần giải quyết |
| `A` | `B` | *xóa field* | Cập nhật vs xóa, thường cần giải quyết |

Đây là **heuristic của merge dữ liệu**. Kết quả còn phụ thuộc field là tiền, trạng thái, quyền, danh sách, timestamp hay dữ liệu mô tả. Một merge “không trùng tên field” vẫn có thể sai nếu hai field có quan hệ nghiệp vụ.

### 12.3. Xung đột cùng trường

Nếu base note là `"Giao sáng"`, A đổi thành `"Giao tối"` và B đổi thành `"Gọi trước 30 phút"`, không có một đáp án tự động đúng. Có thể:

- Giữ bản hiện tại của B.
- Người dùng xác nhận ghi đè bằng giá trị A **sau khi đã thấy bản B**.
- Kết hợp thành một câu mới do người dùng biên tập.
- Hủy thao tác và nhờ hai bên phối hợp.

**Không nên dùng thời điểm gửi request làm tiêu chí ưu tiên duy nhất** cho các quyết định có ảnh hưởng người nhận và vận hành.

## 13. Không phải mọi kiểu dữ liệu đều merge giống nhau

### 13.1. Chuỗi tự do

Ghi chú, mô tả có thể được **merge thủ công** hoặc bằng một thuật toán chuyên dụng nếu phạm vi cho phép; nối hai chuỗi tự động có thể làm câu sai nghĩa.

### 13.2. Danh sách và thứ tự

Giả sử hai client cùng sửa `items` của đơn. A xóa SKU X, B tăng số lượng SKU X. “Hợp nhất mảng theo vị trí” dễ sai nếu item đã bị thêm, xóa hoặc đổi thứ tự.

Thường cần định danh phần tử theo **SKU/lineItemId**, phân tích ý định thay đổi và kiểm tra lại tổng tiền, tồn kho, thuế và ràng buộc đơn hàng.

### 13.3. Số lượng và phép cộng

Hai request `quantity = 8` từ base `quantity = 5` không có nghĩa tổng đúng là 16 hay 11. Cần phân biệt:

- **Set:** đặt giá trị tuyệt đối thành 8.
- **Increment:** cộng thêm 3 so với thời điểm base.
- **Reserve:** giảm khả dụng nếu đủ tồn theo điều kiện nguyên tử.

Với counter/đếm không yêu cầu duyệt thủ công, server có thể cung cấp operation **increment có tính nguyên tử**; nhưng client không nên tự biến PUT thành increment dựa trên suy đoán.

### 13.4. Trạng thái và tiền

Những field như `status=PAID`, `refundAmount`, `availableStock`, `creditLimit` phải chịu **business invariants**. Kể cả khi hai người sửa field khác nhau, tổ hợp mới có thể không hợp lệ.

**Tự động merge chỉ nên áp dụng cho những field được hợp đồng công bố là có thể merge**, sau khi validate lại tài nguyên cuối.

## 14. PUT và PATCH: cùng cần kiểm soát xung đột nhưng khác ngữ nghĩa

| Thao tác | Ý nghĩa theo hợp đồng | Rủi ro khi dùng dữ liệu cũ |
| --- | --- | --- |
| **PUT** | Tạo/thay thế state tại URI theo ngữ nghĩa API | Full representation cũ có thể ghi đè nhiều field mới |
| **PATCH** | Áp dụng tập thay đổi theo patch media type | Có thể ghi đè một field vừa bị người khác sửa hoặc phá invariant |
| **POST action** | Yêu cầu thực hiện nghiệp vụ, ví dụ confirm/cancel | Có thể lặp side effect hoặc transition sai trạng thái |
| **DELETE** | Yêu cầu xóa tài nguyên | Có thể xóa tài nguyên đã đổi/hợp đồng cần precondition |

**PATCH không tự động giải quyết concurrency.** Việc chỉ gửi một field giảm phạm vi ghi đè, nhưng hai client vẫn có thể sửa **cùng field** hoặc tạo thay đổi xuyên field mâu thuẫn.

### 14.1. JSON Merge Patch theo RFC 7386

Request dùng `application/merge-patch+json`:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v8"

{
  "deliveryNote": "Giao sau 15 giờ"
}
~~~

Với JSON Merge Patch, field vắng mặt trong patch thường có nghĩa **không thay đổi field đó**. Giá trị `null` trong object patch có ngữ nghĩa **xóa member** theo thuật toán Merge Patch, không đơn giản là đặt dữ liệu nghiệp vụ thành JSON null.

Ví dụ:

~~~json
{
  "deliveryNote": null
}
~~~

có thể có nghĩa **xóa trường `deliveryNote`**, tùy schema/đường xử lý của API. Nếu nghiệp vụ cần phân biệt “xóa field” và “giá trị null thật”, Merge Patch có những hạn chế cần cân nhắc.

**Mảng trong Merge Patch không tự merge theo phần tử**: một array trong patch thường thay thế array tương ứng. Vì vậy cần đặc biệt cẩn thận khi cập nhật items/tags.

### 14.2. JSON Patch theo RFC 6902

JSON Patch mô tả một danh sách thao tác cụ thể:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "order-501-v8"

[
  {
    "op": "test",
    "path": "/deliveryNote",
    "value": "Giao buổi sáng"
  },
  {
    "op": "replace",
    "path": "/deliveryNote",
    "value": "Giao sau 15 giờ"
  }
]
~~~

`test` cho phép client yêu cầu **giá trị tại một JSON Pointer phải giống giá trị mong đợi** trước khi replace. Tuy nhiên:

- `test` kiểm tra đúng path/value đã nêu, không thay version control cho toàn bộ resource nếu đó là yêu cầu nghiệp vụ.
- `If-Match` vẫn hữu ích để bảo vệ tính nhất quán tổng thể.
- Nếu `test` thất bại, status cụ thể phải do API quy định phù hợp ngữ nghĩa (ví dụ 409 hoặc 422 tùy bối cảnh); **không mặc nhiên gọi là 412 nếu không có HTTP precondition thất bại**.
- HTTP PATCH phải áp dụng thay đổi như **một tập nguyên tử**, không để client thấy tài nguyên bị cập nhật nửa vời.

### 14.3. JSON Pointer và mảng

Đường dẫn `/items/0/quantity` gắn với **vị trí trong array**, có thể đổi khi người khác chèn/xóa item. Với nghiệp vụ phức tạp, một endpoint theo ID item hoặc operation rõ nghĩa có thể an toàn hơn:

~~~http
PATCH /v1/orders/ord-501/items/item-7 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "item-7-v3"

{ "quantity": 2 }
~~~

Đây là endpoint **minh họa**, chỉ phù hợp nếu item có vòng đời và version độc lập theo thiết kế hệ thống. Không tự tạo endpoint con nếu tài nguyên không có ngữ nghĩa độc lập.

## 15. Merge tự động: điều kiện cần trước khi cho phép

Một SDK muốn tự hợp nhất trường không trùng nhau có thể làm như sau:

~~~text
base    = localSnapshotAtEditStart
ours    = applyUserIntention(base)
theirs  = GET(currentResource)
changesOurs   = diff(base, ours)
changesTheirs = diff(base, theirs)

if overlaps(changesOurs, changesTheirs):
    requireConflictResolution()
else if violatesBusinessInvariant(theirs + changesOurs):
    requireConflictResolution()
else if fieldMergePolicyAllows(changesOurs):
    merged = applyChanges(theirs, changesOurs)
    PATCH/PUT merged with If-Match = currentETag
else:
    requireConflictResolution()
~~~

Đây là **pseudocode**, không phải thuật toán tổng quát có thể áp dụng cho mọi JSON. Một thay đổi ở `discountCode` có thể làm `totalAmount` cần tính lại dù khác field; một thay đổi `address` có thể làm phương thức vận chuyển không còn hợp lệ.

### 15.1. Khi nào có thể tự merge?

Cân nhắc auto-merge nếu:

- Cả hai phía có base xác định.
- Những field thay đổi là **độc lập theo nghiệp vụ**, không chỉ khác tên.
- Không liên quan quyền, thanh toán, số lượng hoặc state transition nhạy cảm.
- Thuật toán merge được **công bố và kiểm thử**.
- Server vẫn xác minh version và mọi invariant tại thời điểm commit.
- Có giới hạn vòng retry nếu phát sinh xung đột tiếp.

### 15.2. Khi nào nên dừng và hỏi người dùng?

- Hai bên cùng sửa một field với giá trị khác nhau.
- Một bên xóa, bên kia sửa cùng dữ liệu.
- Danh sách có ý nghĩa thứ tự hoặc giá trị tính toán.
- Có thay đổi tài nguyên/tenant/quyền.
- Trạng thái đã chuyển sang bước nghiệp vụ không thể đảo lại.
- Có tác động tài chính, giao hàng hoặc pháp lý cần phê duyệt.

Một thông báo tốt cần nói **trường nào thay đổi** và đưa phương án rõ; không chỉ hiện “Conflict 409” cho người dùng cuối.

## 16. Server phải kiểm tra phiên bản và ghi dữ liệu theo cách nguyên tử

Nếu server thực hiện:

~~~text
1. Đọc version hiện tại.
2. Thấy version đúng.
3. Một request khác cập nhật.
4. Request đầu ghi đè bản mới.
~~~

thì dù đã kiểm tra version, hệ thống vẫn có **time-of-check to time-of-use race (TOCTOU)**.

### 16.1. Conditional update ở database

Ví dụ SQL:

~~~sql
UPDATE orders
SET delivery_note = :newNote,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND version = :expectedVersion;
~~~

Server phải kiểm tra **affected row count**. Nếu đúng một row được cập nhật, operation đã thắng điều kiện ở thời điểm ghi. Nếu 0 row, có thể vì:

- Không tồn tại ID.
- Caller không có quyền trong tenant.
- Version không còn khớp.
- Bản ghi không thỏa một điều kiện nghiệp vụ khác.

Cần phân loại theo policy **mà không làm lộ tài nguyên ngoài quyền**. Không nên suy diễn mọi update 0 row là 412 trước khi biết precondition và ngữ cảnh phù hợp.

### 16.2. Cập nhật nhiều bảng

Một thao tác đổi địa chỉ, tính lại phí giao hàng và ghi audit có thể liên quan nhiều bảng hoặc service. Hệ thống cần thiết kế transaction/coordination để tránh ghi nửa vời và trả 200 khi thực tế chỉ một phần được cập nhật.

Trong cùng một database, transaction và constraint có thể bảo vệ nhiều bất biến. Qua nhiều service, có thể cần saga, outbox, retry có idempotency và đối soát. **ETag tự nó không cung cấp atomicity xuyên nhiều hệ thống**.

### 16.3. Mất kết nối sau commit

Server có thể đã commit bản `v8` nhưng response bị mất. Client nhận timeout và không biết operation thành công hay chưa. Đây **không phải 412/409** vì không có HTTP response nào nhận được; cần:

1. Tra cứu resource hoặc operation status.
2. So sánh trạng thái hiện tại với **ý định** đã gửi.
3. Dùng idempotency hoặc version policy để tránh gửi lại side effect ngoài ý muốn.
4. Nếu không thể kết luận, ghi trạng thái **cần đối soát** thay vì tự giả định failed.

## 17. Tính lũy đẳng khác kiểm soát đồng thời

**Idempotency** hỏi: gửi lại **cùng ý định** có tạo thêm tác dụng phụ hay không?

**Optimistic concurrency** hỏi: liệu có ai đã thay đổi trạng thái giữa lần đọc và lần ghi hay không?

Hai khái niệm bổ sung nhưng **không thay thế nhau**.

| Cơ chế | Bảo vệ chủ yếu | Không tự giải quyết |
| --- | --- | --- |
| `If-Match` + ETag | Chặn cập nhật trên representation đã thay đổi | Không đảm bảo POST tạo tác dụng phụ không lặp |
| `Idempotency-Key` | Chống lặp một ý định nghiệp vụ khi client retry theo contract | Không mặc nhiên phát hiện hai client sửa các field khác nhau |
| Database unique constraint | Ngăn trùng giá trị định danh theo ràng buộc | Không giải thích cách hợp nhất thay đổi |
| Transaction/CAS | Thực thi điều kiện và cập nhật nguyên tử | Không quyết định chính sách nghiệp vụ khi có xung đột |
| Business state machine | Chỉ cho chuyển trạng thái hợp lệ | Không tự bảo vệ mọi race nếu không nguyên tử |

### 17.1. Same key, same intent

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: create-order-781
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "SKU-1", "quantity": 2 }]
}
~~~

Nếu response bị mất và client gửi lại **cùng key, cùng payload theo policy**, server có thể trả lại kết quả của intent đã xử lý mà không tạo đơn thứ hai.

### 17.2. Same key, different payload

Nếu client dùng lại `Idempotency-Key: create-order-781` nhưng đổi `quantity` từ 2 thành 5, nhiều API chọn **409 Conflict** hoặc lỗi khác theo hợp đồng. Đây là **xung đột giữa ý định và khóa idempotency**, không phải ETag version mismatch.

Error minh họa:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/idempotency-key-conflict",
  "title": "Khóa idempotency đã được sử dụng cho yêu cầu khác",
  "status": 409,
  "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST"
}
~~~

Hợp đồng cần xác định **phạm vi khóa, thời hạn lưu, cách so sánh payload, xử lý đồng thời và trả lại kết quả**. Không dùng key chỉ để “xóa” mọi xung đột trạng thái.

## 18. Retry: xung đột không giống quá tải tạm thời

Một client có thể được phép retry lỗi tạm như `503` hoặc `429` sau chờ phù hợp. Nhưng:

- **412:** phải đọc lại state/merge; cùng If-Match cũ thường tiếp tục thất bại.
- **409 state conflict:** phải xử lý workflow, không gửi lại mù.
- **428:** phải bổ sung điều kiện cập nhật.
- **422:** phải sửa dữ liệu.
- **Timeout không có response:** kết quả chưa rõ; phải kiểm tra tác dụng phụ.
- **503/429:** có thể chờ/backoff và retry **chỉ khi an toàn với operation**.

### 18.1. Retry-After không phải công cụ chung cho 409

`Retry-After` thường dùng với các tình huống server yêu cầu chờ như 503 hoặc 429. Có thể một API riêng công bố thời gian chờ cho **lock tạm**; nhưng **không suy ra mọi 409 cần Retry-After** hoặc “chờ N giây là tự hết”.

### 18.2. Retry có hạn mức và deadline

Ngay cả auto-merge hợp lệ có thể gặp 412 liên tiếp nếu nhiều bên cùng sửa. Cần giới hạn:

~~~text
maxAutomaticConflictResolutions = 2
overallDeadline = 10 seconds

on 412:
    if automaticAttempts >= maxAutomaticConflictResolutions:
        stopAndAskForDecision()
    else:
        refetchAndEvaluateMerge()
~~~

Các con số chỉ minh họa. **Không tạo loop GET/PATCH vô hạn** vì một tài nguyên quá nóng; có thể cần chiến lược khóa ứng dụng hoặc quy trình quản lý sửa đổi khác.

## 19. Conflict response cho thao tác bất đồng bộ và trạng thái đang xử lý

Không phải mọi hành động hoàn tất ngay trong một request. Ví dụ `POST /v1/orders/ord-501/confirmations` tạo một operation xác nhận dài.

Nếu server chấp nhận để xử lý:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-701
Content-Type: application/json

{
  "operationId": "op-701",
  "status": "RUNNING"
}
~~~

Client tra cứu:

~~~http
GET /v1/operations/op-701 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Một request confirm khác tới cùng đơn trong khi operation cũ chạy có thể được xử lý bằng cơ chế idempotency, trả trạng thái operation đang xử lý hoặc **409 `OPERATION_IN_PROGRESS`**, tùy hợp đồng.

**Đừng yêu cầu client POST lại lệnh confirm chỉ vì response 202 chưa phải SUCCESS**. 202 nghĩa yêu cầu đã được chấp nhận để xử lý, không phải thất bại. Cần phân biệt **poll status** với **retry tạo operation**.

## 20. Thông tin xung đột: trả gì để vừa hữu ích vừa không lộ dữ liệu?

Một API nhiều tenant phải trả hướng dẫn khôi phục mà **không tiết lộ bản ghi ngoài quyền**.

### 20.1. Quy tắc tối thiểu

- Chỉ trả `currentState` hoặc `conflictingFields` khi caller **có quyền đọc chúng**.
- Không cho ETag hoặc revision trở thành cách thăm dò sự tồn tại tài nguyên ngoài quyền.
- GET bản mới phải tiếp tục kiểm tra token, tenant, object-level và field-level authorization.
- Mã lỗi nên ổn định; `detail` không echo toàn bộ payload cũ/mới.
- Tránh trả thông tin về người sửa trước nếu không cần nghiệp vụ.
- Dùng `Cache-Control` phù hợp với dữ liệu cá nhân; không để shared cache trộn tenant.
- Audit cần ghi **actor, action, resource reference, version, outcome** ở mức được phép, không log raw secret hoặc bản ghi nhạy cảm.

### 20.2. Response “ít tiết lộ” vẫn có thể giúp phục hồi

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Không thể thực hiện hành động ở trạng thái hiện tại",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "resolution": "REFETCH_RESOURCE",
  "requestId": "req-902"
}
~~~

Một người dùng có quyền xem trạng thái có thể GET lại để biết chi tiết. Người không có quyền không cần nhận bản copy dữ liệu khác tenant trong error response.

## 21. OpenAPI 3.1: mô tả precondition và lỗi xung đột

Ví dụ rút gọn cho PATCH ghi chú giao hàng:

~~~yaml
openapi: 3.1.0
info:
  title: Order Update API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      summary: Đọc đơn kèm ETag
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Trạng thái hiện tại của đơn
          headers:
            ETag:
              description: Strong ETag cho cập nhật có điều kiện
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        "404":
          description: Không tìm thấy hoặc không tiết lộ tài nguyên
    patch:
      summary: Cập nhật có điều kiện để tránh lost update
      description: >
        Client GET trước, lưu base/ETag, gửi If-Match với strong ETag.
        Khi nhận 412 phải GET lại và hợp nhất thay đổi theo policy,
        không tự thay ETag rồi gửi lại bản cũ.
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: If-Match
          in: header
          required: true
          description: Strong ETag lấy từ GET tài nguyên hiện tại
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              additionalProperties: false
              properties:
                deliveryNote:
                  type: string
                  maxLength: 500
                deliveryAddress:
                  type: string
      responses:
        "200":
          description: Cập nhật thành công
          headers:
            ETag:
              description: Strong ETag sau cập nhật
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        "409":
          description: Xung đột trạng thái nghiệp vụ
        "412":
          description: If-Match không còn khớp
        "428":
          description: Thiếu precondition bắt buộc
        "422":
          description: Nội dung cập nhật không hợp lệ
components:
  schemas:
    Order:
      type: object
      required: [id, status, deliveryNote, deliveryAddress]
      properties:
        id:
          type: string
        status:
          type: string
        deliveryNote:
          type: string
        deliveryAddress:
          type: string
~~~

Đây là **OpenAPI học tập**, chưa có security scheme, Problem Details schemas và toàn bộ quy tắc cập nhật. Đặc biệt, để hỗ trợ **xóa field bằng null** trong Merge Patch, schema và nghiệp vụ phải định nghĩa rõ; ví dụ chỉ mô tả cập nhật chuỗi, không công bố tác vụ xóa.

### 21.1. Tài liệu cần ghi rõ hơn header

- Cách GET ETag đúng representation.
- PATCH media type được hỗ trợ.
- Có bắt buộc `If-Match` cho DELETE/PUT/PATCH hay không.
- 409 vs 412/428/422 được phân biệt thế nào.
- Trường nào được auto-merge và trường nào cần xác nhận.
- Có `conflictingFields`, `currentVersion` hoặc read link không.
- Có endpoint operation status khi tác vụ đang chạy không.
- Version/ETag có bị ảnh hưởng bởi thay đổi field ẩn, cập nhật nền hay không.
- Các rule bảo mật/tenant và hạn mức xử lý khi nhiều client ghi đồng thời.

## 22. Tình huống xuyên suốt: A sửa ghi chú, B sửa địa chỉ, C hủy đơn

Giả sử ba hệ thống cùng thao tác trên đơn `ord-501`.

### 22.1. Trạng thái ban đầu

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-501-v7"

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Giao buổi sáng",
  "deliveryAddress": "Địa chỉ A"
}
~~~

A muốn sửa note; B muốn sửa address; C có quyền hủy đơn khi các điều kiện được thỏa.

### 22.2. B cập nhật trước

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v7"

{ "deliveryAddress": "Địa chỉ B" }
~~~

Server ghi thành `v8`. A còn giữ base v7 nên nhận 412 khi gửi note kèm `If-Match: "order-501-v7"`.

### 22.3. A GET lại và merge

A GET thấy `status=READY`, `deliveryAddress="Địa chỉ B"`, `deliveryNote` vẫn là “Giao buổi sáng”, ETag `v8`. Client xác định **A chỉ sửa note**; B chỉ sửa address, hai field được phép hợp nhất theo chính sách.

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-501-v8"

{ "deliveryNote": "Giao sau 15 giờ" }
~~~

Nếu server chấp nhận, version thành `v9`, cả note và address mới được giữ.

### 22.4. C hủy đơn sau đó

Client C yêu cầu hủy theo operation được cấp quyền; server ghi `status=CANCELLED`, version `v10`. A còn màn hình từ v9 và muốn sửa note lần nữa.

- Nếu A gửi `If-Match: "v9"`, server trả **412** vì version đã đổi.
- A đọc lại thấy đơn `CANCELLED`.
- Nếu policy cấm sửa ghi chú sau khi hủy, A **không auto-merge**, dù chỉ sửa một field.
- Nếu A gửi ý định sửa theo version v10, server từ chối **409** vì state machine không cho phép.
- UI giải thích “Đơn đã hủy, không thể sửa ghi chú” thay vì “Thử lại sau”.

Đây là ví dụ cho thấy **xung đột phiên bản và xung đột nghiệp vụ nối tiếp nhau nhưng không giống nhau**.

### 22.5. Nếu A không nhận được response thành công

Nếu request ghi note v9 đã được commit nhưng kết nối bị ngắt, A phải **GET và đối soát** trước khi quyết định gửi lại; đừng tự tạo một operation mới gây tác dụng phụ như gửi thông báo giao vận hai lần.

## 23. Kiểm thử tích hợp và concurrency

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| GET tài nguyên đang tồn tại và được phép | 200 + strong ETag phù hợp |
| PATCH với ETag hiện tại | 200/204 và state đúng |
| Hai client cùng dùng ETag v7, chỉ một ghi trước | Client còn lại nhận 412 |
| PATCH thiếu If-Match trong API bắt buộc | 428 có mã lỗi ổn định |
| PATCH với weak ETag không đáp ứng strong comparison | Không được cập nhật theo điều kiện không khớp |
| PATCH với `If-Match: *` | Theo ngữ nghĩa tồn tại, không giả vờ chống lost update |
| PUT create-if-absent với `If-None-Match: *` khi URI tồn tại | 412, không ghi đè |
| PUT toàn bộ body cũ sau khi chỉ làm mới ETag | Test phải phát hiện nguy cơ lost update |
| GET sau 412 | Lấy được version mới nếu caller vẫn có quyền |
| A/B sửa hai field độc lập | Có thể merge khi policy cho phép và invariant đạt |
| A/B cùng sửa một field khác giá trị | Không auto-merge nếu không có quy tắc rõ |
| A xóa, B sửa cùng field | Yêu cầu giải quyết xung đột |
| JSON Merge Patch đặt null | Kiểm tra ngữ nghĩa xóa member theo contract |
| JSON Merge Patch với array | Không nhầm là merge từng phần tử |
| JSON Patch `test` không đạt | Không áp dụng nửa patch, trả lỗi theo contract |
| Cập nhật item theo index sau reorder | Không sửa nhầm item |
| Chuyển trạng thái từ CANCELLED sang CONFIRMED trái rule | 409 |
| Quantity âm hoặc field không hợp lệ | 400/422 theo policy, không coi là 409 |
| Sai tenant hoặc không có quyền đọc current | 403/404; lỗi không tiết lộ state trái quyền |
| 2 request đồng thời check version | Chỉ một ghi thắng CAS theo DB transaction |
| Update liên quan nhiều bảng có lỗi giữa chừng | Không để state nửa vời/200 sai |
| Timeout sau commit | GET/đối soát, không giả định failed |
| Retry cùng idempotency key + payload | Không nhân business effect |
| Cùng key nhưng payload khác | Lỗi conflict theo policy |
| Client nhận 409 operation đang xử lý | Đọc operation status, không tạo operation mới tùy tiện |
| 412 liên tiếp vì tài nguyên nóng | Giới hạn auto-merge loop và yêu cầu quyết định |
| Version trong lỗi không có quyền xem | Không lộ nội dung ngoài quyền |
| Error response chứa requestId | Có thể truy vết mà không lộ payload |
| Cache trả bản stale hoặc sai tenant | Không dùng làm căn cứ ghi trái quyền |
| Nhiều SDK/language cùng thực thi | Đều tôn trọng If-Match, 409/412/428 và schema |

**Kiểm thử hai request đồng thời quan trọng hơn việc chỉ gọi tuần tự.** Nên dùng môi trường và dữ liệu tổng hợp, kiểm tra kết quả cuối cùng và affected rows, không chỉ status code.

## 24. Observability: phân biệt cạnh tranh bình thường với lỗi hệ thống

Một hệ thống nhiều người sửa cùng tài nguyên có thể có 412 **bình thường**, không nhất thiết là sự cố hạ tầng. Nhưng tỷ lệ 412 cao hoặc kéo dài có thể cho thấy thiết kế update kém, UI giữ dữ liệu quá lâu hoặc API thiếu cơ chế phối hợp.

### 24.1. Những metric hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| 409 theo error code/operation | State conflicts hay duplicate business identifiers? |
| 412 theo resource type/endpoint | Mức độ stale update/cạnh tranh |
| 428 | Client chưa tuân theo precondition contract |
| Số vòng auto-merge và tỷ lệ thành công | Chiến lược merge có hữu ích không? |
| Thời gian từ GET base đến PATCH | UI/SDK có giữ snapshot quá lâu không? |
| Số request thất bại với affected rows = 0 | Kiểm tra concurrency/tenant logic |
| Tỷ lệ lost update được phát hiện trong test | Độ an toàn trước regression |
| Timeout sau write và tác vụ đối soát | Theo dõi UNKNOWN OUTCOME |
| Idempotency key conflicts | Tái sử dụng key sai hoặc thử lại bất thường |

### 24.2. Logging an toàn

Có thể ghi:

~~~json
{
  "event": "order.update.conflict",
  "requestId": "req-901",
  "routeTemplate": "/v1/orders/{orderId}",
  "httpStatus": 412,
  "errorCode": "RESOURCE_VERSION_CHANGED",
  "operation": "PATCH",
  "conflictCategory": "stale-version"
}
~~~

Không log raw token, địa chỉ, nội dung ghi chú hoặc toàn bộ bản ghi chỉ để điều tra xung đột. Khi cần audit thay đổi, nên dùng hệ thống có quyền truy cập, retention và khả năng liên kết phù hợp.

### 24.3. Không tự động cảnh báo mọi 412

Cần phân biệt **xung đột hợp lệ do người dùng cùng chỉnh sửa** với **sự cố do bug** như mọi request đều mang ETag cũ sau một phiên bản triển khai. Đặt cảnh báo theo tỷ lệ, endpoint, thay đổi đột biến và tác động tới người dùng.

## 25. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “409 nghĩa là thử lại sau một giây.” | Nhiều 409 cần sửa quy trình hoặc đọc state, không tự hết |
| “412 và 409 là một.” | 412 gắn với HTTP precondition thất bại; 409 thường là state conflict |
| “428 có nghĩa server bị lỗi.” | 428 yêu cầu client bổ sung precondition |
| “Có ETag đúng thì người dùng chắc chắn có quyền.” | ETag không thay authentication/authorization |
| “ETag luôn là một số version client có thể tăng.” | ETag opaque, do server phát hành cho representation |
| “Weak ETag đủ cho If-Match để tránh lost update.” | If-Match dùng strong comparison |
| “If-Match: * chống sửa đè.” | Nó chủ yếu kiểm tra sự tồn tại, không ràng phiên bản cụ thể |
| “Đổi If-Match sang version mới là sửa xong xung đột.” | Còn phải đọc lại và hợp nhất payload đúng |
| “PATCH không bao giờ gây lost update.” | Hai client vẫn có thể sửa cùng field hoặc phá invariant |
| “PUT idempotent nên luôn retry an toàn.” | Có thể ghi đè thay đổi mới nếu không dùng precondition |
| “Merge hai field khác nhau luôn hợp lệ.” | Có thể tồn tại ràng buộc nghiệp vụ xuyên field |
| “Last-write-wins luôn là cách dễ nhất và đúng.” | Có thể làm mất ý định/tiền/hàng/quyền |
| “JSON Merge Patch null là luôn đặt field thành null.” | Trong Merge Patch, null dùng để xóa member |
| “JSON Patch test tự thay mọi version check.” | test chỉ kiểm tra những path/value khai báo |
| “Cứ nhận timeout là chưa commit.” | Có thể đã ghi thành công nhưng response mất |
| “Idempotency key giải quyết mọi xung đột concurrent edit.” | Nó chống lặp intent, không tự merge hai ý định khác nhau |
| “409 response nên trả toàn bộ bản mới nhất.” | Phải cân nhắc quyền/tenant và dữ liệu nhạy cảm |
| “Tất cả xung đột có thể tự giải quyết trong SDK.” | Nhiều xung đột cần quyết định người dùng hoặc quy tắc nghiệp vụ |
| “Một SELECT version rồi UPDATE là atomic.” | Có race nếu không ràng version trong update/transaction |
| “Hai client nhận 200 là bằng chứng không có lost update.” | Cần test final state và precondition |

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Client GET đơn với ETag `"v7"`, sau đó PATCH `If-Match: "v7"` và nhận 412. Có nên thay bằng `"v8"` rồi gửi lại full PUT body cũ?

**Trả lời:** Không. GET bản mới, so sánh base/ours/theirs, tạo payload đã hợp nhất; chỉ gửi lại với ETag mới khi business policy cho phép.

**Câu 2.** PATCH không có `If-Match` trong API yêu cầu conditional update. Status nào phù hợp?

**Trả lời:** **428 Precondition Required**, với hướng dẫn đọc tài nguyên rồi gửi điều kiện phù hợp.

**Câu 3.** Đơn ở `CANCELLED`, client gửi `confirm`. Đây nhất thiết là 412 không?

**Trả lời:** Không. Nếu nguyên nhân là state machine không cho transition, **409 Conflict** phù hợp hơn; 412 dành cho HTTP precondition thất bại.

**Câu 4.** A sửa note, B sửa address. Có thể auto-merge không?

**Trả lời:** Có thể nếu các thay đổi độc lập theo **ngữ nghĩa nghiệp vụ**, không vi phạm invariant và server ghi với precondition/version mới. Không auto-merge chỉ dựa vào tên field khác nhau.

**Câu 5.** `If-Match: *` khác gì `If-Match: "v7"`?

**Trả lời:** `*` kiểm tra có representation phù hợp tồn tại; ETag cụ thể ràng với phiên bản selected representation, thích hợp hơn để phát hiện cập nhật đồng thời.

**Câu 6.** JSON Merge Patch `{"deliveryNote": null}` luôn có nghĩa đặt note thành JSON null?

**Trả lời:** Không. Theo Merge Patch, null trong object patch biểu thị **xóa member**; cần chọn patch format/contract phù hợp nếu muốn lưu null thật.

**Câu 7.** Nếu server nhận hai request cùng version, chỉ kiểm tra version bằng SELECT trước UPDATE có đủ không?

**Trả lời:** Chưa. Cần CAS/conditional update nguyên tử hoặc transaction/lock phù hợp để tránh TOCTOU.

**Câu 8.** Cùng một idempotency key được dùng với body khác nhau, server trả 409. Có phải lỗi ETag?

**Trả lời:** Không. Đây là **idempotency intent conflict** theo hợp đồng, khác việc precondition phiên bản không khớp.

**Câu 9.** Client nhận timeout sau PATCH. Có thể kết luận update đã thất bại không?

**Trả lời:** Không. Có thể server đã commit nhưng response bị mất; cần đọc lại/đối soát trước khi quyết định tái gửi.

**Câu 10.** Một người dùng có quyền sửa đơn nhưng không có quyền xem ghi chú nội bộ. Response 409 có thể trả toàn bộ bản hiện tại để người dùng merge không?

**Trả lời:** Không. Error và GET đều phải áp dụng object/field authorization; chỉ trả thông tin đủ trong phạm vi quyền, có thể yêu cầu xử lý bởi người có quyền.

## 27. Checklist thiết kế API xung đột và phục hồi

- [ ] Đã phân biệt **version conflict**, **business state conflict**, **validation error** và **unknown outcome**.
- [ ] GET tài nguyên phục vụ chỉnh sửa trả **strong ETag** hoặc cơ chế version rõ ràng.
- [ ] API xác định rõ **PUT/PATCH/DELETE** nào bắt buộc `If-Match`.
- [ ] Client thiếu precondition nhận **428** nếu đó là policy.
- [ ] Precondition không khớp được xử lý bằng **412**, không âm thầm ghi đè.
- [ ] `If-Match: *` và `If-None-Match: *` được hiểu đúng vai trò.
- [ ] Error response dùng **Problem Details**, mã lỗi ổn định và hướng hành động.
- [ ] 409 state conflict có mã nghiệp vụ rõ, không được coi mặc định retryable.
- [ ] 422/400 cho input sai không bị gộp thành 409.
- [ ] Client giữ **base snapshot, ý định sửa, ETag** để có thể three-way merge.
- [ ] Sau 412 client **GET lại**, kiểm tra quyền và trạng thái mới trước khi rebase.
- [ ] Auto-merge chỉ áp dụng field/operation **được policy cho phép**.
- [ ] Trường tiền, tồn kho, trạng thái, quyền và ràng buộc xuyên field không bị auto-merge mù.
- [ ] Có cách trình bày/giải quyết xung đột cho người dùng khi hai ý định khác nhau.
- [ ] JSON Merge Patch/JSON Patch được xử lý theo đúng media type và ngữ nghĩa.
- [ ] PUT full replacement không làm rơi field mới của server.
- [ ] Conditional update được thực thi **nguyên tử** ở DB/transaction.
- [ ] Các side effect xuyên service có coordination/idempotency/đối soát phù hợp.
- [ ] Retry có deadline, giới hạn lần và **không dùng lại payload cũ để ghi đè**.
- [ ] Idempotency key được định nghĩa riêng với version/ETag.
- [ ] Timeout sau commit được mô hình là **outcome chưa biết**, không tự gán FAILED.
- [ ] Resource/field/tenant authorization được áp dụng cả khi GET lại và trả lỗi.
- [ ] Không log raw token, payload nhạy cảm hoặc toàn bộ bản ghi trong error.
- [ ] OpenAPI và SDK cùng hiểu `409`, `412`, `428`, ETag, If-Match và patch format.
- [ ] Có kiểm thử **hai request đồng thời**, xung đột cùng field, field độc lập và state transition.
- [ ] Giám sát tỷ lệ conflict, auto-merge, requestId và tác động đến người dùng.
- [ ] Thay đổi chính sách version/merge/error code được xem xét như **thay đổi hợp đồng**.

## 28. Ghi nhớ

**Xung đột không phải lỗi cần “thử lại cho đến khi thành công”.** Nó thường là tín hiệu rằng **trạng thái client đang dùng không còn đúng** hoặc **hành động đã mâu thuẫn với nghiệp vụ**. Với HTTP precondition, `If-Match` và strong ETag giúp server phát hiện lost update; **412** nghĩa điều kiện không thỏa, **428** nghĩa thiếu điều kiện bắt buộc, còn **409** thường phản ánh xung đột trạng thái hoặc định danh nghiệp vụ.

Một client đúng phải biết **đọc lại trạng thái**, so sánh **base–ours–theirs**, kiểm tra **có thể merge hay phải hỏi người dùng**, và chỉ gửi **request mới với version mới** khi các điều kiện vẫn hợp lệ. PATCH không tự giải quyết mọi xung đột; PUT không được ghi đè dữ liệu mới chỉ vì đã làm mới ETag; idempotency không thay thế kiểm soát đồng thời.

Trong hợp đồng API tích hợp, hãy mô tả **status, error code, precondition, ETag, patch semantics, business invariants, hướng phục hồi, quyền dữ liệu và kiểm thử concurrency**. Đó là cách biến xung đột từ một sự cố khó đoán thành một tình huống có thể xử lý rõ ràng, an toàn và đáng tin.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*, conditional requests, ETag, If-Match và status 409/412); RFC 6585 (*Additional HTTP Status Codes*, 428); RFC 5789 (*PATCH Method for HTTP*); RFC 6902 (*JSON Patch*); RFC 7386 (*JSON Merge Patch*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. Các URI, trường mở rộng, version, chính sách merge và thao tác nghiệp vụ trong bài là ví dụ học tập; cần xác nhận với hợp đồng và hệ thống thực tế trước khi triển khai.
