# DELETE và ý nghĩa xóa liên kết với tài nguyên đích

## 1. DELETE thực sự yêu cầu điều gì?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Khi thiết kế phương thức HTTP, hợp đồng cần diễn đạt đúng **ý nghĩa của thao tác**, thay vì chỉ đặt tên endpoint rồi mặc định rằng server sẽ làm một việc giống thao tác trong cơ sở dữ liệu.

Theo ngữ nghĩa HTTP, **DELETE** yêu cầu máy chủ gốc **gỡ bỏ mối liên hệ giữa tài nguyên đích (target resource) và chức năng hiện tại của tài nguyên đó**. Hiểu thực tế: client yêu cầu URI đang định danh một tài nguyên **không còn cung cấp tài nguyên theo trạng thái/quan hệ hiện hành**. DELETE **không quy định** server phải hủy dữ liệu vật lý, xóa bản ghi trong database, xóa backup hoặc lập tức xóa mọi bản sao.

Ví dụ:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>

HTTP/1.1 204 No Content
~~~

Nếu hợp đồng quy định DELETE xóa một tài liệu khỏi tập tài liệu đang hoạt động, server có thể:

- Xóa bản ghi và các file liên quan theo chính sách.
- Đánh dấu `deleted_at` rồi loại tài liệu khỏi truy vấn thông thường.
- Gỡ URI khỏi không gian tài nguyên công khai, nhưng giữ bản ghi kiểm toán hoặc backup theo thời hạn.
- Ghi một **tombstone** để biết URI từng có tài nguyên và ngăn tạo lại trùng định danh.

Các cách triển khai khác nhau có thể đều tương thích với ngữ nghĩa DELETE, **nếu kết quả quan sát được và các cam kết nghiệp vụ đúng theo hợp đồng**.

**Cần phân biệt hai nghĩa của “liên kết”:**

1. **Liên hệ giữa URI đích và tài nguyên/chức năng hiện hành:** đây là ngữ nghĩa nền tảng của phương thức DELETE trong HTTP.
2. **Quan hệ nghiệp vụ giữa hai tài nguyên:** ví dụ một người là thành viên dự án. DELETE có thể được dùng để loại bỏ quan hệ đó **nếu API đã mô hình hóa quan hệ thành tài nguyên đích riêng**.

Hai nghĩa có liên quan, nhưng không đồng nhất. DELETE `/users/U-12` không mặc nhiên có nghĩa “gỡ U-12 khỏi dự án”; còn DELETE `/projects/P-7/members/U-12` có thể có nghĩa “xóa tư cách thành viên của U-12 trong P-7”, tùy hợp đồng URI.

## 2. Nền tảng: target URI, representation và trạng thái lưu trữ

Trước khi chọn cách xóa, hãy phân biệt ba lớp:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Target URI** | Request đang tác động vào tài nguyên nào? | `/v1/documents/DOC-42` |
| **HTTP representation** | GET tài nguyên đó cung cấp nội dung gì cho client? | JSON mô tả tài liệu, tên, trạng thái, quyền |
| **Dữ liệu và nghiệp vụ phía server** | Tài nguyên được lưu, tham chiếu và vận hành như thế nào? | Hàng trong DB, file object storage, lịch sử/audit |

Sơ đồ minh họa:

~~~mermaid
flowchart LR
    C["Client"] -->|"DELETE /documents/DOC-42"| A["Document API"]
    A --> M["URI /documents/DOC-42"]
    M -->|"Ánh xạ hiện hành"| R["Tài nguyên tài liệu"]
    R --> D["Database"]
    R --> F["Object storage"]
    R --> L["Audit / backup"]
~~~

Sau DELETE thành công, server cần thực hiện kết quả đã hứa với **tài nguyên đích**; còn các thao tác với database, object storage, audit hoặc backup phải theo chính sách đã công bố.

### Không đồng nhất tài nguyên với một hàng database

Một tài nguyên HTTP có thể được:

- Sinh động từ nhiều bảng.
- Tổng hợp dữ liệu từ dịch vụ khác.
- Trả từ cache hoặc read replica.
- Định danh bằng URI nhưng lưu trên object storage.
- Biểu diễn một quan hệ nghiệp vụ hay một yêu cầu xử lý, không phải thực thể độc lập trong DB.

Vì vậy, thiết kế DELETE bằng câu “chạy `DELETE FROM table`” là chưa đủ để mô tả hợp đồng API. Cần nêu **điều client sẽ quan sát** và **các quy tắc nghiệp vụ**.

## 3. DELETE là phương thức unsafe nhưng idempotent

HTTP phân biệt **safe** và **idempotent**:

- **Safe:** client không yêu cầu thay đổi trạng thái của server. GET/HEAD có ngữ nghĩa safe; DELETE **không safe** vì chủ đích làm thay đổi tài nguyên.
- **Idempotent:** nhiều request giống nhau có **hiệu ứng mong muốn** trên server giống một lần request đó. DELETE **idempotent theo ngữ nghĩa HTTP**.

Ví dụ:

~~~text
Trạng thái ban đầu: /v1/documents/DOC-42 đang hoạt động

Lần DELETE thứ nhất:
  tài liệu không còn hiện diện ở URI công khai

Lần DELETE thứ hai cùng URI:
  tài liệu tiếp tục không còn hiện diện ở URI công khai

Hiệu ứng mong muốn cuối cùng: như nhau
~~~

### Idempotent không có nghĩa response lặp lại giống hệt

Hai lần gọi DELETE có thể nhận **status khác nhau**:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

Và sau đó:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "title": "Document not found",
  "status": 404
}
~~~

Ví dụ thứ hai vẫn có thể đúng: lần gọi lại không tạo ra một “xóa thêm” đối với tài nguyên đích. Một API cũng có thể quy định **204 cho cả trường hợp tài nguyên đã không còn**, nếu điều đó phù hợp cách diễn đạt thành công và không làm mất thông tin cần thiết cho client.

Hợp đồng nên ghi **chính xác hành vi với DELETE lặp**, vì client phải biết liệu 404 là trạng thái cuối chấp nhận được hay là lỗi cần điều tra.

### Có thể có tác dụng phụ ngoài trạng thái tài nguyên

Việc ghi access log, audit hoặc tăng bộ đếm vận hành có thể xảy ra mỗi lần gọi mà không phủ nhận ngữ nghĩa idempotent của hiệu ứng yêu cầu. Tuy nhiên, nếu mỗi lần DELETE vô tình **hoàn tiền thêm một lần** hoặc **xóa tài nguyên khác**, đó là dấu hiệu hợp đồng và cách xử lý tác dụng phụ cần được xem xét.

**Idempotency của DELETE không tự bảo đảm toàn bộ workflow phân tán sẽ chính xác một lần**; với thao tác nhiều hệ thống, cần thiết kế deduplication, đối soát và phục hồi phù hợp.

## 4. Chọn target URI: xóa đối tượng hay xóa quan hệ?

Hai URI có thể cùng chứa ID người dùng, nhưng **đích của DELETE khác nhau**.

| Request | Tài nguyên đích theo mô hình API | Ý định hợp lý |
| --- | --- | --- |
| `DELETE /v1/users/U-12` | Người dùng U-12 | Loại bỏ tài nguyên người dùng theo chính sách |
| `DELETE /v1/projects/P-7/members/U-12` | Tư cách thành viên của U-12 tại P-7 | Gỡ thành viên ra khỏi dự án, không xóa tài khoản |
| `DELETE /v1/orders/O-81/items/LI-3` | Dòng hàng LI-3 trong đơn O-81 | Bỏ dòng hàng nếu trạng thái đơn cho phép |
| `DELETE /v1/sessions/S-19` | Phiên đăng nhập S-19 | Thu hồi phiên đó |
| `DELETE /v1/inventory-reservations/R-27` | Lượt giữ hàng R-27 | Giải phóng hoặc loại bỏ lượt giữ hàng theo hợp đồng |

Tên URI không tự động quyết định tất cả hành vi. Ví dụ, nếu `/projects/P-7/members/U-12` là **tài nguyên tư cách thành viên**, DELETE nhắm vào membership. Điều này **không** yêu cầu server xóa bản ghi user toàn cục.

### 4.1. Quan hệ có thể là tài nguyên được định danh

Giả sử API dự án có:

~~~http
GET /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "projectId": "P-7",
  "userId": "U-12",
  "role": "editor",
  "joinedAt": "2026-11-01T08:00:00Z"
}
~~~

Khi client gửi:

~~~http
DELETE /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>

HTTP/1.1 204 No Content
~~~

thì việc xóa có thể được diễn giải như **xóa association resource**. Sau đó:

~~~http
GET /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
~~~

Nếu hợp đồng yêu cầu **read-after-delete consistency**, phản hồi GET sau DELETE thành công phải phản ánh việc membership không còn ở nguồn đọc được quy định. Tài nguyên `/v1/users/U-12` vẫn có thể tồn tại bình thường.

### 4.2. Không dùng DELETE lên tài nguyên gốc để ngầm xóa quan hệ

Thiết kế không rõ ràng:

~~~http
DELETE /v1/users/U-12 HTTP/1.1
X-Project-Id: P-7
~~~

Nếu hành động mong muốn chỉ là **loại user khỏi một dự án**, cách đặt target URI vào `/users/U-12` dễ tạo hiểu nhầm rằng người dùng bị xóa. Đối với quan hệ có danh tính, URI của association thường rõ ràng và dễ kiểm thử hơn.

**Không đưa quyết định “xóa gì” vào một header ngầm** nếu có thể xác định bằng URI tài nguyên đích và hợp đồng minh bạch.

## 5. DELETE khác với hủy, vô hiệu hóa và thay đổi trạng thái

Không phải thao tác nghiệp vụ nào có chữ “xóa” trong giao diện người dùng cũng nên dùng DELETE.

| Nghiệp vụ | Cách biểu diễn thường phù hợp | Lý do |
| --- | --- | --- |
| Gỡ một thành viên khỏi dự án | `DELETE /projects/{id}/members/{userId}` | Loại bỏ association resource |
| Xóa một file người dùng không còn cần | `DELETE /files/{id}` | Loại bỏ tài nguyên file theo chính sách |
| Tạm **vô hiệu hóa** tài khoản | `PATCH /users/{id}` với `enabled: false` | Tài khoản vẫn tồn tại, chỉ đổi trạng thái |
| **Hủy** đơn hàng đã phát sinh thanh toán | `POST /orders/{id}/cancellation-requests` hoặc action tương đương | Có điều kiện nghiệp vụ và bước bù trừ |
| **Thu hồi** một API key | `DELETE /api-keys/{id}` hoặc một operation thu hồi rõ nghĩa | Chọn theo mô hình vòng đời và yêu cầu audit |
| Xóa mềm và cho phục hồi tài liệu | `DELETE /documents/{id}` nếu hợp đồng quy định; cung cấp cơ chế restore riêng | DELETE có thể gỡ tài nguyên khỏi không gian sử dụng hiện hành mà vẫn lưu dữ liệu |
| Chuyển thư mục của file | `PATCH /files/{id}` | Đổi thuộc tính; file không bị xóa |

**Ví dụ về đơn hàng:** nếu DELETE `/orders/O-81` có thể khiến client hiểu đơn bị loại bỏ, nhưng nghiệp vụ thực sự cần ghi **yêu cầu hủy**, xác nhận điều kiện, hoàn tiền và giải phóng kho, hãy mô hình hóa **cancellation request** với trạng thái và ID riêng.

Không nên sử dụng GET để thực hiện xóa vì GET có ngữ nghĩa **safe**; browser prefetcher, crawler hoặc cache có thể gửi GET mà không kỳ vọng thay đổi dữ liệu.

## 6. Response DELETE: 200, 202 và 204

DELETE thành công **không bắt buộc trả một kiểu status duy nhất**. Phản hồi nên thể hiện mức độ hoàn tất và nhu cầu cung cấp thông tin.

| Status | Khi phù hợp | Body |
| --- | --- | --- |
| **204 No Content** | Thao tác xóa đã có hiệu lực theo hợp đồng, không cần trả thêm nội dung | **Không có response body** |
| **200 OK** | Thao tác đã có hiệu lực và server trả representation mô tả trạng thái/kết quả | Có nội dung mô tả trạng thái, theo hợp đồng |
| **202 Accepted** | Server chấp nhận yêu cầu nhưng **chưa hoàn tất thao tác** | Có thể trả URI/job ID để client theo dõi |

### 6.1. 204 khi đã xử lý xong

~~~http
DELETE /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

Client không nên gọi JSON parser trên một response 204: **204 không có body**. HTTP headers vẫn có thể mang metadata thích hợp. Đừng gửi `{"success": true}` hoặc `null` trong body của 204.

### 6.2. 200 khi cần giải thích kết quả

~~~http
DELETE /v1/sessions/S-19 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sessionId": "S-19",
  "revoked": true,
  "revokedAt": "2026-11-27T08:00:00Z"
}
~~~

Đây là body mô tả **trạng thái của hành động đã hoàn tất**. Khi chọn 200, tài liệu phải giải thích schema kết quả; không nên nhầm với việc tài nguyên vừa xóa vẫn còn hoạt động.

### 6.3. 202 khi xóa là tác vụ nền

Giả sử xóa một workspace yêu cầu xử lý hàng nghìn file, chỉ mục và kết nối downstream:

~~~http
DELETE /v1/workspaces/W-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 202 Accepted
Location: /v1/operations/DEL-19
Content-Type: application/json

{
  "operationId": "DEL-19",
  "state": "queued",
  "statusUrl": "/v1/operations/DEL-19"
}
~~~

API trong ví dụ dùng `Location` để chỉ endpoint theo dõi **theo quy ước riêng**, không phải vì mọi response 202 bắt buộc có Location. Client có thể gọi:

~~~http
GET /v1/operations/DEL-19 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "DEL-19",
  "state": "succeeded",
  "targetUri": "/v1/workspaces/W-81"
}
~~~

Với 202, việc **đã nhận yêu cầu xóa** chưa bảo đảm rằng xóa cuối cùng sẽ thành công. Cần công bố cách phát hiện `failed`, `cancelled`, retry và thời hạn lưu trạng thái.

### Response code phải gắn với ranh giới hoàn tất

Nếu hệ thống trả 204 ngay khi chỉ đẩy công việc vào queue, consumer có thể nghĩ việc xóa đã hoàn tất. Hãy xác định rõ **phần nào đã có hiệu lực** khi phản hồi: gỡ tài nguyên khỏi URI, hủy quyền truy cập, xóa nội dung vật lý, cleanup downstream, hay chỉ tạo tác vụ?

## 7. Những lỗi DELETE cần phân biệt

| Status | Ý nghĩa thường gặp | Cách client xử lý |
| --- | --- | --- |
| **400 Bad Request** | URI/tham số/request không hợp lệ | Sửa request |
| **401 Unauthorized** | Thiếu xác thực hợp lệ | Lấy thông tin xác thực phù hợp |
| **403 Forbidden** | Bên gọi không được phép xóa | Không retry vô hạn; xem lại quyền |
| **404 Not Found** | Target không được tìm thấy hoặc server không muốn tiết lộ | Kiểm tra URI và chính sách với tài nguyên đã xóa |
| **405 Method Not Allowed** | Target không hỗ trợ DELETE | Đọc header `Allow` và hợp đồng operation |
| **409 Conflict** | Trạng thái nghiệp vụ hiện tại không cho phép xóa | Kiểm tra ràng buộc, quan hệ phụ thuộc |
| **410 Gone** | Target đã không còn được cung cấp và server biết trạng thái này có tính lâu dài | Chuyển sang luồng xử lý tài nguyên đã loại bỏ |
| **412 Precondition Failed** | Điều kiện như `If-Match` không thỏa | Đọc lại bản mới rồi quyết định có xóa hay không |
| **423 Locked** | Tài nguyên bị khóa theo cơ chế mà API hỗ trợ, mã thường gắn với WebDAV | Xem chính sách khóa; không giả định mọi API dùng mã này |
| **429 Too Many Requests** | Vượt quota/rate limit | Chờ theo chính sách, không retry đồng loạt |
| **500/502/503/504** | Server/gateway gặp lỗi | Kiểm tra trạng thái trước khi retry nếu kết quả không chắc |

### 404, 410 và DELETE lặp

- **404** không xác nhận target từng tồn tại hay chưa, và không mặc nhiên cho biết việc xóa trước đó đã xảy ra.
- **410** thông báo target không còn khả dụng và server biết tình trạng đó có khả năng lâu dài.
- Một số API trả **204 cho DELETE lặp** để consumer coi “không còn tài nguyên” là kết quả mong muốn.
- Không nên phụ thuộc vào một kiểu response chưa được tài liệu hóa; chọn quy ước và kiểm thử client đúng với quy ước đó.

### 409 khi có ràng buộc nghiệp vụ

Ví dụ không cho xóa dự án vẫn còn hóa đơn chưa quyết toán:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/project-has-open-invoices",
  "title": "Project cannot be deleted",
  "status": 409,
  "detail": "There are unsettled invoices linked to this project."
}
~~~

Hợp đồng nên nêu **điều kiện cần giải quyết** thay vì trả 500 cho một xung đột đã biết. Tuy nhiên, không đưa chi tiết nhạy cảm của dự án hoặc hóa đơn vào thông báo cho người không có quyền.

## 8. Conditional DELETE để tránh xóa dựa trên phiên bản cũ

Hãy xét hai người chỉnh sửa cùng một tài nguyên:

1. Client A đọc `GET /v1/documents/DOC-42` và nhận ETag `"doc-v7"`.
2. Client B cập nhật tài liệu thành phiên bản `"doc-v8"`.
3. Client A vẫn muốn xóa, nhưng quyết định dựa trên nội dung phiên bản cũ.

Nếu xóa không kiểm soát, A có thể loại bỏ cả phiên bản B vừa sửa. **Conditional request** giúp hạn chế rủi ro:

~~~http
DELETE /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com
If-Match: "doc-v7"
~~~

Khi representation hiện tại có ETag khác:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "title": "Precondition failed",
  "status": 412,
  "detail": "The document has changed since it was last read."
}
~~~

Client đọc lại tài nguyên, xác minh nội dung hiện tại và **quyết định lại** trước khi gửi DELETE với ETag mới.

### Những điểm phải thực hiện đúng

- Dùng `If-Match` với **strong ETag** khi cần bảo vệ trước ghi/xóa dựa trên phiên bản. So sánh của `If-Match` sử dụng ngữ nghĩa **strong comparison**.
- Kiểm tra tiền điều kiện và thực hiện xóa trong một ranh giới đồng thời phù hợp; nếu tách “check ETag” và “delete” thành hai bước không bảo vệ, vẫn có thể xảy ra **race condition**.
- Với `If-Match: *`, request yêu cầu target tồn tại tại thời điểm đánh giá điều kiện, theo ngữ nghĩa chuẩn.
- Đừng nhầm `If-Match` (tránh lost update) với `If-None-Match` hay cache validation.
- ETag và cách kiểm tra phiên bản là một phần **hợp đồng endpoint**. Không tự tạo ETag giả mà server không thể dùng để kiểm chứng.

Conditional DELETE đặc biệt quan trọng khi tài nguyên thay đổi thường xuyên, việc xóa khó đảo ngược hoặc có nhiều hệ thống cùng thao tác.

## 9. Request body với DELETE: đừng giả định mọi bên đều hỗ trợ

Khác với POST hoặc PATCH, **content trong DELETE request không có ngữ nghĩa chung được định nghĩa bởi HTTP**. Nội dung body không được tự hiểu là thay đổi ý nghĩa hay đích của request DELETE. Một số implementation có thể chọn hỗ trợ body dựa trên thỏa thuận trực tiếp, nhưng nhiều client, proxy, gateway hoặc server có thể **không hỗ trợ, từ chối hoặc xử lý khác nhau**.

Một rủi ro khi dùng DELETE có body qua các trung gian không thống nhất là **lệch cách phân định thông điệp**, bao gồm các vấn đề có thể dẫn đến request smuggling. Vì vậy, theo ngữ nghĩa HTTP hiện đại, **client không nên tạo content trong DELETE request trừ khi server gốc đã chỉ rõ sự hỗ trợ và ngữ nghĩa riêng; server không nên dựa vào giả định mọi trung gian hiểu giống nhau**.

Ví dụ cần tránh trong tích hợp nhiều bên:

~~~http
DELETE /v1/orders/O-81 HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"reason":"customer_changed_mind","refund":true}
~~~

Nếu nghiệp vụ xóa yêu cầu **lý do, người duyệt, chính sách hoàn tiền và tác dụng phụ phức tạp**, thường nên mô hình hóa **một tài nguyên yêu cầu hủy/xóa** hoặc action endpoint dùng POST:

~~~http
POST /v1/orders/O-81/cancellation-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: cancel-O81-20261127

{"reason":"CUSTOMER_REQUEST"}
~~~

Lựa chọn đó giúp body có ngữ nghĩa rõ, giữ được lịch sử yêu cầu và tránh phụ thuộc vào hỗ trợ DELETE body qua các proxy không kiểm soát.

## 10. Xóa mềm, xóa cứng, tombstone và khôi phục

DELETE nói về **hiệu ứng đối với tài nguyên đích**, còn việc lưu trữ thực tế được điều khiển bởi chính sách và yêu cầu nghiệp vụ.

### 10.1. Soft delete

Server đánh dấu dữ liệu đã bị xóa:

~~~text
document_id = DOC-42
deleted_at = 2026-11-27T08:00:00Z
status = "deleted"
~~~

Sau thao tác, GET thông thường tại URI công khai có thể trả 404 hoặc 410 theo hợp đồng; dữ liệu vẫn tồn tại để phục hồi, truy vết, điều tra hoặc đáp ứng chính sách lưu giữ.

**Không phải cứ database còn bản ghi thì DELETE thất bại**. Nhưng nếu API hứa xóa vĩnh viễn trong một khoảng thời gian cụ thể, lưu lại trái quy định là vấn đề cần xử lý ở mức hợp đồng và vận hành.

### 10.2. Hard delete

Server xóa bản ghi/file khỏi hệ thống lưu trữ chính. Tuy nhiên, khái niệm “xóa cứng” cũng cần phạm vi:

- Chỉ xóa dữ liệu ở database chính?
- Có xóa object storage, search index, read replica?
- Bản sao trong backup được xử lý theo lịch nào?
- Có sự kiện xóa để downstream vô hiệu hóa dữ liệu không?
- Có nghĩa vụ lưu giữ một số dữ liệu kiểm toán không?

Không thể dựa vào **HTTP 204** để suy ra mọi hệ thống và backup đã bị xóa nếu hợp đồng không nói rõ.

### 10.3. Tombstone

Một **tombstone** lưu dấu vết rằng tài nguyên hoặc quan hệ từng tồn tại nhưng đã bị xóa. Trong hệ thống đồng bộ, tombstone có thể giúp bên nhận tránh **khôi phục nhầm** bản ghi đã xóa do sự kiện cũ hoặc một bản sao lạc hậu.

Ví dụ một sự kiện nội bộ:

~~~json
{
  "eventId": "EV-110",
  "eventType": "DocumentDeleted",
  "resourceId": "DOC-42",
  "version": 8,
  "deletedAt": "2026-11-27T08:00:00Z"
}
~~~

Đây là schema nghiệp vụ minh họa. Muốn xử lý đúng dữ liệu đến trễ, cần thiết kế **version/sequence, deduplication, retention của tombstone và xử lý khi mất sự kiện**. Bản thân DELETE không quy định cơ chế đồng bộ đó.

### 10.4. Restore không phải “đảo ngược DELETE tự động”

Nếu hệ thống cho phép khôi phục, nên công bố thao tác riêng, chẳng hạn:

~~~http
POST /v1/document-restoration-requests HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"documentId":"DOC-42","reason":"USER_REQUEST"}
~~~

Restore có thể gặp xung đột tên, quyền, phiên bản, quan hệ và trạng thái dữ liệu; không nên suy rằng một lần PUT lại nội dung cũ luôn phục hồi đầy đủ mọi tham chiếu và tác dụng phụ.

## 11. DELETE qua nhiều hệ thống và tính nhất quán

Một tài nguyên có thể xuất hiện trong nhiều thành phần:

~~~mermaid
flowchart LR
    C["Client"] -->|"DELETE document"| A["Document API"]
    A --> D["Database chính"]
    A --> O["Outbox"]
    O --> E["Event broker"]
    E --> S["Search index"]
    E --> K["Cache / downstream"]
    D --> R["Read replica"]
~~~

Server có thể commit ở database chính trước, sau đó các bản sao và hệ thống phụ trợ mới nhận sự kiện xóa.

### 11.1. Cam kết gì khi trả 204?

Một hợp đồng có thể định nghĩa:

> Khi trả 204 cho `DELETE /documents/{id}`, tài nguyên được đánh dấu đã xóa trong nguồn chính; truy vấn qua API đọc chính không còn trả tài nguyên đó. Việc cập nhật search index và cache liên vùng có thể hoàn tất sau, trong giới hạn độ mới được công bố.

Nếu client cần **không còn đọc thấy tài nguyên ngay tại mọi nơi**, cần thiết kế read-after-delete consistency và phạm vi đo cụ thể, không chỉ đặt câu “API DELETE thành công”.

### 11.2. Event mất hoặc đến trùng

Nếu database đã xóa nhưng hệ thống chết trước khi phát sự kiện, search index có thể tiếp tục hiển thị dữ liệu cũ. Một giải pháp thường dùng là **transactional outbox**: ghi trạng thái xóa và ý định phát sự kiện trong cùng transaction, rồi một worker chuyển sự kiện đi.

Tuy vậy, worker có thể gửi trùng sau crash. Consumer cần xử lý **idempotent event consumption**, version và cơ chế đối soát. Không thể coi “HTTP DELETE idempotent” là bảo đảm mọi hệ thống phụ trợ xử lý đúng chính xác một lần.

### 11.3. Cascade delete và quan hệ phụ thuộc

DELETE một dự án có thể liên quan tới thành viên, tệp, vai trò truy cập và hóa đơn:

- **Restrict:** không cho xóa khi còn tài nguyên phụ thuộc, thường trả 409 với lý do rõ.
- **Cascade:** xóa các quan hệ/tài nguyên phụ thuộc theo chính sách đã công bố.
- **Detach:** giữ tài nguyên phụ thuộc nhưng bỏ quan hệ với dự án.
- **Archive:** chuyển dự án khỏi hoạt động và giữ các đối tượng cần lưu giữ.

Chọn cách nào phụ thuộc nghiệp vụ. **Không nên tự suy ra hành vi cascade từ hình dạng URI**. Ví dụ DELETE `/projects/P-7` không tự động có nghĩa xóa vĩnh viễn tất cả tài liệu và tài khoản người dùng liên quan.

## 12. Cache, CDN và dữ liệu cũ sau DELETE

Một GET có thể được phục vụ từ cache trong khi DELETE được xử lý ở nguồn chính. Khi thành công, API cần làm rõ khi nào các bản sao không còn trả nội dung cũ.

### Ngữ nghĩa HTTP caching

- Response DELETE **không phải response có thể lưu cache theo ngữ nghĩa bình thường**.
- Khi một cache nhận phản hồi **không lỗi** cho DELETE, cache phải thực hiện các hành vi **invalidation** theo quy tắc caching đối với target URI mà nó quản lý.
- Nhưng một cache chỉ vô hiệu hóa dữ liệu nó biết. Một lần DELETE **không có nghĩa** mọi CDN, browser cache, search index hoặc client cache độc lập đã cập nhật tức thì.

Ví dụ client đọc:

~~~http
GET /v1/documents/DOC-42 HTTP/1.1
Host: api.example.com
~~~

sau khi đã DELETE. Nếu vẫn thấy bản cũ, cần xác định:

1. API đọc có đi qua cache không?
2. Có read replica hoặc eventual consistency không?
3. Cache key có nhiều biến thể theo authorization, ngôn ngữ hoặc query không?
4. Đường DELETE có đi qua cùng hệ thống cache quản lý GET không?
5. Hệ thống có publish event invalidation đến các consumer khác không?

Các giải pháp gồm cấu hình `Cache-Control` phù hợp với dữ liệu nhạy cảm, invalidation có kiểm soát, ETag/version, tombstone hoặc cấm cache đối với loại tài nguyên đặc biệt. Không dùng TTL dài tùy tiện cho dữ liệu mà hợp đồng yêu cầu biến mất ngay sau DELETE.

## 13. Bảo mật và quyền thực hiện DELETE

DELETE là thao tác thay đổi trạng thái, có thể không đảo ngược. Bảo mật cần thiết kế theo **tài nguyên, hành động và phạm vi tenant**.

| Rủi ro | Thiết kế giảm thiểu |
| --- | --- |
| Người dùng đoán được ID và xóa tài nguyên người khác | Xác thực và **kiểm tra quyền trên chính đối tượng** tại server |
| Quyền đọc bị dùng nhầm để cho phép xóa | Tách scope/role đọc và xóa; kiểm tra policy hành động |
| Gỡ một user khỏi project bị hiểu thành xóa tài khoản | Mô hình URI membership rõ ràng; test giới hạn tác dụng phụ |
| DELETE URI bị gọi qua GET/prefetch | Không xây đường xóa gây tác dụng phụ trên GET |
| ID nhạy cảm xuất hiện ở logs | Tránh đưa bí mật/PII vào URI; kiểm soát logs và retention |
| Retry do lỗi mạng kích hoạt xóa thêm thứ khác | Bảo đảm idempotency ở mức nghiệp vụ; theo dõi request ID |
| Client truy vấn trạng thái xóa của tenant khác | Kiểm tra quyền trên operation/status resource |

**404 có thể được dùng thay cho 403 trong một số chính sách để không tiết lộ sự tồn tại của tài nguyên**, nhưng phải nhất quán và không để lộ thông tin qua response body hoặc thời gian xử lý.

Với tài nguyên đặc biệt nhạy cảm, có thể cần **phê duyệt hai bước, chờ xác nhận hoặc nhật ký kiểm toán**. Các quy tắc đó thuộc hợp đồng nghiệp vụ; không phải một hành vi được DELETE mặc định tạo ra.

## 14. Độ tin cậy: timeout sau DELETE và kết quả không chắc chắn

Hãy xét:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Resource API
    participant D as Database
    C->>S: DELETE /documents/DOC-42
    S->>D: Commit trạng thái deleted
    D-->>S: Thành công
    S--xC: Response 204 bị mất
    Note over C: Client chỉ thấy timeout
    C->>S: DELETE /documents/DOC-42 lần nữa
    S-->>C: 204 hoặc 404 theo hợp đồng
~~~

DELETE idempotent giúp lời gọi lặp không tạo thêm hiệu ứng xóa mong muốn, **nhưng phía client không thể coi timeout là bằng chứng thao tác chưa diễn ra**.

Khi xóa có tác dụng phụ ngoài tài nguyên đích, nên thiết kế:

- **Idempotency theo operation ID** nếu xóa kích hoạt workflow tốn tài nguyên.
- **Tra cứu trạng thái** cho các lệnh xóa bất đồng bộ.
- **Retry có giới hạn** sau các lỗi tạm thời, backoff và jitter; tôn trọng deadline và quota.
- **Quan sát được kết quả cuối**: tài nguyên hiện còn, đã xóa hay đang xử lý.
- **Kiểm tra sự kiện và tác dụng phụ**: không phát nhiều lần thao tác không mong muốn khi request lặp.

### DELETE và tính nhất quán khi retry

Nếu lần đầu trả 202 và công việc vẫn đang chạy, lần DELETE tiếp theo cần có chính sách rõ:

- Trả lại operation ID hiện có.
- Trả trạng thái “đang xử lý”.
- Hoặc từ chối request mới theo quy tắc xung đột đã công bố.

Không nên tạo nhiều tác vụ xóa độc lập cùng làm một việc nếu chúng có thể gây tác dụng phụ trùng hoặc cạnh tranh nhau.

## 15. Chọn DELETE hay tạo một operation resource?

Một cách ra quyết định:

~~~mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ 'xóa'"] --> B{"Đích có URI tài nguyên rõ ràng?"}
    B -- "Không" --> C["Xem lại mô hình tài nguyên và ý định"]
    B -- "Có" --> D{"Mục tiêu là gỡ tài nguyên/quan hệ hiện hành?"}
    D -- "Không" --> E["PATCH hoặc POST action / workflow resource"]
    D -- "Có" --> F{"Xử lý có thể xác nhận hoàn tất ngay?"}
    F -- "Có" --> G["DELETE và 204/200 khi thành công"]
    F -- "Chưa" --> H["DELETE và 202 + URI theo dõi,<br/>hoặc POST tạo deletion request"]
    C --> I["Chốt quyền, trạng thái, retry, dữ liệu"]
    E --> I
    G --> I
    H --> I
~~~

Ví dụ:

| Nhu cầu | Lựa chọn gợi ý | Ghi chú |
| --- | --- | --- |
| Gỡ một thành viên khỏi nhóm | DELETE target membership | Giữ user và group tồn tại |
| Xóa tài liệu cá nhân | DELETE target document | Công bố soft/hard delete, hậu quả với phiên bản và link |
| Khóa một tài khoản trong 24 giờ | PATCH trạng thái hoặc POST action | Đối tượng vẫn tồn tại, không phải “xóa” |
| Hủy đơn đã thu tiền | POST cancellation request | Theo dõi hoàn tiền và bước bù trừ |
| Xóa workspace rất lớn | DELETE → 202 hoặc POST deletion job | Cần theo dõi tác vụ và ranh giới hoàn tất |
| Yêu cầu xóa dữ liệu cá nhân qua nhiều hệ thống | Tạo erasure request có ID và quy trình kiểm chứng | Cần phân biệt tiếp nhận yêu cầu và hoàn tất xóa theo phạm vi đã cam kết |

**Không có một cách biểu diễn bắt buộc cho mọi nghiệp vụ.** Cần chọn nhất quán với mô hình tài nguyên, kỳ vọng consumer và khả năng chứng minh kết quả.

## 16. Ví dụ hợp đồng API đầy đủ: gỡ thành viên dự án

### 16.1. Bối cảnh nghiệp vụ

Dự án P-7 có thành viên U-12. Người quản trị muốn **gỡ tư cách thành viên**, không xóa tài khoản U-12. Membership có quyền, ngày tham gia và quan hệ tới dự án; trong API, membership được định danh bằng URI:

~~~text
/v1/projects/{projectId}/members/{userId}
~~~

### 16.2. Xác định operation

| Hạng mục | Hợp đồng đề xuất |
| --- | --- |
| **Method** | DELETE |
| **Target URI** | `/v1/projects/P-7/members/U-12` |
| **Ý nghĩa** | U-12 không còn là thành viên của P-7 |
| **Không bao gồm** | Không xóa user U-12, không xóa project P-7 |
| **Quyền** | Caller có quyền quản lý thành viên của P-7 |
| **Điều kiện** | Không được gỡ thành viên cuối cùng có quyền quản trị nếu quy tắc yêu cầu |
| **Thành công đồng bộ** | 204 No Content |
| **Xóa lặp** | 404 nếu membership không còn tồn tại, theo hợp đồng |
| **Trạng thái không hợp lệ** | 409 Conflict nếu vi phạm ràng buộc quản trị |
| **Đồng thời** | Có thể hỗ trợ If-Match dựa trên ETag membership |
| **Audit** | Ghi caller, member bị gỡ, project và thời điểm |

### 16.3. Request và response

~~~http
DELETE /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
If-Match: "membership-v4"

HTTP/1.1 204 No Content
~~~

Giả sử user U-12 là quản trị viên duy nhất của P-7:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/last-project-admin",
  "title": "Cannot remove the last project administrator",
  "status": 409,
  "detail": "Assign another administrator before removing this member."
}
~~~

### 16.4. Kiểm chứng kết quả

Sau khi nhận 204, client có thể kiểm tra:

~~~http
GET /v1/projects/P-7/members/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
~~~

Đồng thời:

~~~http
GET /v1/users/U-12 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"U-12","status":"active"}
~~~

Kịch bản này minh họa chính xác **xóa liên kết nghiệp vụ**: membership biến mất nhưng user toàn cục vẫn tồn tại. Nếu API dùng eventual consistency cho nguồn đọc, phải điều chỉnh thời điểm và quy tắc xác minh theo mức độ mới dữ liệu đã thỏa thuận.

## 17. Kiểm thử DELETE đúng theo hợp đồng

Một bộ kiểm thử hữu ích nên kiểm tra **trạng thái tài nguyên sau request**, không chỉ response code:

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| DELETE target tồn tại, đủ quyền | Trả 204/200 đúng schema; tài nguyên không còn hoạt động tại URI theo cam kết |
| DELETE lặp | Không gây hiệu ứng nghiệp vụ trùng; status theo quy ước |
| DELETE target không tồn tại | 404/410/204 theo hợp đồng; không làm thay đổi tài nguyên khác |
| DELETE khi thiếu xác thực/quyền | 401/403 hoặc 404 che giấu; không xóa |
| DELETE với ETag cũ | 412 và giữ nguyên phiên bản mới |
| DELETE vi phạm ràng buộc nghiệp vụ | 409, nêu lý do an toàn và không phá dữ liệu |
| DELETE trong lúc request GET đang truy xuất | Nhất quán theo policy, không trả dữ liệu hỏng hoặc trạng thái nửa chừng |
| Mất response sau commit | Retry an toàn, kết quả cuối kiểm chứng được |
| Xóa mềm | GET/list/restore tuân theo chính sách; audit được giữ theo phạm vi |
| Xóa async | 202 có operation ID; theo dõi succeeded/failed; tránh tác vụ trùng |
| Xóa tài nguyên có phụ thuộc | Restrict/cascade/detach đúng quy định, không xóa ngoài phạm vi |
| Cache hoặc read replica chậm | Độ mới dữ liệu sau xóa đạt mục tiêu đã công bố |
| Xóa membership | Quan hệ bị gỡ, user và project vẫn còn |

Nên thử cả **hai request DELETE đồng thời**, DELETE cạnh tranh với PATCH/PUT, rolling deploy gây timeout, broker phát event trùng và một client gọi qua proxy hỗ trợ HTTP khác phiên bản. Khi thao tác đi qua nhiều hệ thống, kiểm tra **logs/traces, audit và dữ liệu downstream** là cần thiết.

## 18. Những sai lầm phổ biến

| Sai lầm | Vấn đề | Cách sửa |
| --- | --- | --- |
| Nghĩ DELETE buộc xóa vĩnh viễn mọi dữ liệu | Nhầm ngữ nghĩa HTTP với chính sách lưu trữ | Ghi rõ hard/soft delete, backup, retention và kết quả quan sát |
| DELETE `/users/U-12` để bỏ U-12 khỏi một dự án | Target URI gợi nghĩa xóa user | Mô hình tài nguyên membership riêng |
| Dùng GET `/delete/{id}` | GET là safe, có thể bị prefetch/crawl | Dùng DELETE hoặc POST theo ngữ nghĩa |
| DELETE body chứa cả workflow và được kỳ vọng mọi proxy hỗ trợ | DELETE content không có ngữ nghĩa chung, rủi ro tương thích | Dùng operation resource hoặc POST action nếu cần body phức tạp |
| Trả 204 khi chỉ mới đưa job xóa vào queue | Client có thể hiểu đã hoàn tất | Dùng 202 với status monitor, hoặc nêu rõ ranh giới |
| Trả 204 cùng `{"success":true}` | 204 không có body | Trả 204 rỗng hoặc 200 có body |
| Retry sau timeout và kích hoạt xóa dây chuyền nhiều lần | Hiệu ứng phụ không được kiểm soát | Deduplication, operation ID, giao dịch và đối soát |
| Chỉ xóa DB, bỏ qua dữ liệu ở cache/search | Client vẫn thấy tài nguyên đã xóa | Đồng bộ/invalidation và freshness contract |
| Không kiểm tra quyền từng tài nguyên | Có thể xóa đối tượng của tenant khác | Object-level authorization |
| Không có quy tắc xóa khi tài nguyên đang được dùng | Mất tham chiếu hoặc phá vỡ nghiệp vụ | Restrict/cascade/detach có chủ đích |
| Cho rằng DELETE lần hai phải có status y hệt lần đầu | Nhầm idempotency với đồng nhất response | Tài liệu hóa 204/404/410 và kiểm tra trạng thái cuối |

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Một người dùng gửi `DELETE /v1/files/F-9` và nhận 204. Điều gì có thể kết luận chắc chắn về việc file đó còn nằm trong backup?

**Câu 2.** Hệ thống dùng `DELETE /v1/projects/P-7/members/U-12`. Tài nguyên nào là target? Có cần xóa user U-12 không?

**Câu 3.** Hai lần DELETE cùng URI nhận lần lượt 204 và 404. Điều này có phá vỡ idempotency không?

**Câu 4.** DELETE một workspace mất 10 phút. Có thể trả 204 ngay sau khi enqueue job không? Cần cách thiết kế nào để client hiểu trạng thái?

**Câu 5.** Client A đọc tài liệu phiên bản v7; client B sửa lên v8; client A muốn xóa chỉ nếu tài liệu chưa đổi. Nên dùng điều kiện HTTP nào?

**Câu 6.** API hỗ trợ soft delete, nhưng search index vẫn trả tài liệu cũ 5 phút sau. Điều này có liên quan đến ngữ nghĩa DELETE và thỏa thuận nào?

**Câu 7.** Vì sao việc đặt lý do hoàn tiền và danh sách thao tác phức tạp trong body DELETE gây rủi ro cho hệ thống qua nhiều proxy?

### Gợi ý đáp án

1. **Không thể kết luận** dữ liệu backup đã bị xóa. 204 xác nhận thao tác đã hoàn tất theo **hợp đồng DELETE**, còn chính sách xóa vật lý/backup phải được công bố riêng.
2. Target là **membership của U-12 trong P-7** nếu API mô hình hóa như vậy; không xóa tài khoản user U-12.
3. **Không**; idempotency nói về hiệu ứng mong muốn trên trạng thái, không yêu cầu mọi response giống nhau.
4. Nếu công việc thực sự chưa hoàn tất, **202 Accepted** với operation status là cách phù hợp; một API cũng có thể tạo deletion job resource riêng.
5. **If-Match** với strong ETag đã đọc, server trả **412 Precondition Failed** nếu tài nguyên thay đổi.
6. Liên quan đến **cache/read replica, sự kiện xóa và độ mới dữ liệu**. Hợp đồng phải nói rõ khi nào các nguồn đọc phản ánh việc xóa.
7. DELETE request content không có ngữ nghĩa chung trong HTTP; trung gian có thể xử lý khác nhau, gây lỗi tương thích hoặc bảo mật. Một **POST tạo operation resource** thường rõ ràng hơn.

## 20. Checklist khi thiết kế DELETE cho API tích hợp

- [ ] URI đích xác định **đúng tài nguyên**: tài nguyên chính, thành viên, quan hệ hay một đối tượng có vòng đời riêng.
- [ ] Ngữ nghĩa được mô tả là **gỡ mối liên hệ với tài nguyên đích**, không mặc định là xóa vật lý trong mọi hệ thống.
- [ ] Đã xác định DELETE khác gì với **cancel**, **disable**, **revoke**, **archive** hoặc **restore** của nghiệp vụ.
- [ ] Response **200/202/204** đúng ranh giới hoàn tất; 204 không có body, 202 có cách theo dõi trạng thái.
- [ ] Hành vi DELETE lặp với tài nguyên đã không còn được quy định; client hiểu idempotency đúng.
- [ ] Có chính sách cho **404, 410, 409, 412, 401/403, 429** và lỗi 5xx.
- [ ] Có thể dùng **If-Match** khi cần tránh xóa dựa trên phiên bản cũ; việc kiểm tra tránh race condition.
- [ ] Không phụ thuộc vào DELETE body nếu không có thỏa thuận hỗ trợ trực tiếp và khả năng tương thích với hạ tầng.
- [ ] Chính sách **soft/hard delete, tombstone, backup, retention và restore** được công bố khi có liên quan.
- [ ] Ràng buộc phụ thuộc và hành vi **restrict/cascade/detach** được chỉ rõ; không xóa lan ngoài phạm vi.
- [ ] Có cơ chế **cache invalidation**, đồng bộ downstream và ngưỡng độ mới dữ liệu sau DELETE.
- [ ] Quyền xóa được kiểm tra theo người gọi, tài nguyên, tenant và trạng thái; dữ liệu nhạy cảm được bảo vệ.
- [ ] Timeout và retry sau commit không gây thay đổi/truyền sự kiện trùng ngoài ý muốn.
- [ ] Kiểm thử kiểm chứng **trạng thái tài nguyên và tác dụng phụ** trước/sau lỗi mạng, không chỉ status HTTP.

---

**Ghi nhớ:** DELETE là yêu cầu gỡ bỏ liên hệ giữa **URI đích và tài nguyên/chức năng hiện hành**; khi URI đích đại diện một quan hệ, DELETE có thể dùng để **gỡ quan hệ ấy** mà không xóa các thực thể liên quan. DELETE **unsafe nhưng idempotent**, có thể trả **200, 202 hoặc 204** tùy mức hoàn tất, và **không đồng nghĩa xóa vật lý mọi dữ liệu**. Hợp đồng tích hợp tốt phải làm rõ **target, quyền, trạng thái sau xóa, xử lý lặp, điều kiện phiên bản và đồng bộ dữ liệu**, để client xử lý an toàn cả khi mạng gặp sự cố.
