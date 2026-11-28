# Phân biệt lỗi có thể thử lại với lỗi cần sửa yêu cầu

## 1. Vì sao “thử lại” không phải phản ứng mặc định khi API báo lỗi?

Một hệ thống bán hàng gọi API đối tác để tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

Có hai tình huống nhìn bên ngoài đều là “gọi API không thành công” nhưng cần hành động hoàn toàn khác:

- API trả **422 Unprocessable Content** vì `quantity` bằng `-2`. Gửi lại cùng body một trăm lần không làm số lượng thành hợp lệ. **Client cần sửa yêu cầu**.
- API trả **503 Service Unavailable** vì máy chủ đang bảo trì ngắn. Gửi lại sau khoảng chờ phù hợp **có thể** thành công. Tuy nhiên, nếu thao tác tạo đơn đã được thực hiện trước khi lỗi truyền thông xảy ra, gửi lại một POST không có cơ chế chống trùng có thể tạo **hai đơn**.

Vì vậy, câu hỏi không phải chỉ là **“status có thuộc 4xx hay 5xx không?”** mà là:

> Lỗi có khả năng tự hết mà không đổi dữ liệu hay không? Yêu cầu có thể gửi lại an toàn không? Ta có biết tác dụng phụ của lần gọi trước đã xảy ra chưa?

Trong module **INTEGRATION_API_FUNDAMENTALS**, API được xem là **hợp đồng giao tiếp giữa các hệ thống**. Một error contract tốt cần giúp bên tích hợp quyết định hành động có thể lập trình được: **sửa đầu vào**, **lấy lại thông tin xác thực**, **đọc lại trạng thái**, **chờ rồi thử lại**, **đối soát kết quả**, hoặc **chuyển xử lý thủ công**.

Bài học thuộc chương **“Thiết kế lỗi như một phần của hợp đồng”**, tập trung vào cách phân loại lỗi theo **khả năng phục hồi**, thay vì chỉ thuộc lòng các mã HTTP.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **lỗi cần sửa yêu cầu**, **lỗi tạm thời có thể thử lại**, **lỗi xung đột cần đọc lại**, và **lỗi chưa biết kết quả**.
2. Đánh giá mã 400/401/403/404/409/412/422 và 408/425/429/500/502/503/504 trong đúng ngữ cảnh.
3. Thiết kế retry có giới hạn bằng **backoff, jitter, Retry-After, timeout và deadline**.
4. Nhận diện tác dụng phụ của POST/PATCH/PUT/DELETE, sử dụng **idempotency key** hoặc điều kiện cập nhật khi cần.
5. Xây error response theo **RFC 9457 Problem Details**, mô tả hành động cho client và kiểm thử các tình huống lỗi thực tế.

## 2. Hai câu hỏi độc lập: lỗi có tạm thời không, và retry có an toàn không?

Có hai trục thường bị gộp làm một:

**Trục A — Nguyên nhân có thể tự thay đổi không?**

- **Lỗi bền vững hoặc do yêu cầu:** body sai schema, tài nguyên không thuộc quyền, giá trị nghiệp vụ không hợp lệ. Nếu gửi cùng request với cùng trạng thái và quyền, kết quả thường vẫn lỗi.
- **Lỗi tạm thời:** quá tải ngắn hạn, service phụ thuộc mất kết nối, giới hạn tốc độ trong một khoảng, gateway timeout. Điều kiện có thể thay đổi theo thời gian.
- **Lỗi phụ thuộc trạng thái:** một phiên bản tài nguyên đã cũ hoặc đơn đang ở trạng thái không phù hợp. Có thể giải quyết bằng **đọc lại, thay request, đợi sự kiện hoặc hành động người dùng**.
- **Không xác định:** timeout hoặc kết nối mất, chưa biết server đã xử lý hay chưa. Không thể kết luận chỉ từ việc client không nhận response.

**Trục B — Gửi lại có thể gây tác dụng phụ ngoài mong muốn không?**

- **GET/HEAD** được định nghĩa là *safe* theo ngữ nghĩa HTTP; gửi lại thường ít nguy cơ tạo tác dụng phụ nghiệp vụ hơn, nhưng vẫn cần giới hạn tải và quyền.
- **PUT/DELETE** là *idempotent* theo HTTP: nhiều request cùng ý định có hiệu ứng dự kiến như một request. Tuy vậy vẫn phải xét điều kiện phiên bản, quyền, xử lý đồng thời và triển khai thực tế.
- **POST/PATCH** **không mặc nhiên idempotent**. Một lệnh tạo đơn, thu tiền hoặc tăng số lượng có thể sinh tác dụng phụ lặp nếu gọi lại.
- Một **API riêng** có thể làm một thao tác POST có khả năng retry an toàn nhờ idempotency key hoặc định danh nghiệp vụ duy nhất, nhưng phải có **cam kết và triển khai** cụ thể.

Bảng hai trục:

| Nguyên nhân lỗi | Gửi lại cùng yêu cầu có an toàn? | Hành động ưu tiên |
| --- | --- | --- |
| Validation sai | Có thể gửi lại, nhưng chắc chắn vô ích nếu không sửa | **Sửa dữ liệu/schema**, rồi gửi yêu cầu mới |
| Quá tải tạm thời | Có | **Chờ có giới hạn và retry** |
| Quá tải tạm thời | Không/không rõ | **Kiểm tra kết quả hoặc chống trùng trước khi retry** |
| Xung đột phiên bản | Không nên gửi mù | **GET mới, hợp nhất thay đổi, dùng precondition mới** |
| Không rõ đã commit hay chưa | Không rõ | **Đối soát trạng thái theo ID/khóa idempotency**, rồi quyết định |
| Thiếu quyền | Dù retry kỹ thuật được, cũng không giải quyết | **Sửa quyền hoặc quy trình xác thực hợp lệ** |

**Không coi nhãn `retryable=true` là giấy phép tự động gửi lại mọi request.** Client vẫn phải đánh giá method, ý định nghiệp vụ và khả năng xử lý trùng.

## 3. Năm nhóm hành động mà error contract nên làm rõ

Có thể phân loại phản hồi thành bốn nhóm hành động thực tế:

| Nhóm | Dấu hiệu | Client cần làm |
| --- | --- | --- |
| **FIX_REQUEST** | Sai cú pháp, loại dữ liệu, giá trị hoặc ràng buộc nghiệp vụ | Sửa payload, URI, header hoặc lựa chọn người dùng |
| **FIX_AUTH_OR_ACCESS** | Credential hết hạn, không có quyền hoặc sai phạm vi | Làm mới credential đúng quy trình, xin quyền hoặc ngừng gọi |
| **REFRESH_STATE** | Xung đột phiên bản, điều kiện cập nhật không đạt | Đọc lại tài nguyên, giải quyết xung đột, tạo request mới |
| **RETRY_LATER** | Rate limit hoặc sự cố tạm thời có thể phục hồi | Chờ phù hợp, giới hạn retry, chống trùng khi có tác dụng phụ |
| **VERIFY_OUTCOME** | Mất response/timeout sau thao tác ghi; kết quả không biết | Tra cứu trạng thái theo định danh hoặc idempotency key trước khi tái gửi |

**VERIFY_OUTCOME** cần được xem là nhánh riêng, không được ép vào “retry” hoặc “sửa request”. Đây là một khác biệt quan trọng khi xây hệ thống tích hợp có thanh toán, đơn hàng hay vận chuyển.

Một client vững chắc nên có **decision policy** theo **operation + status + error code + response headers + trạng thái request**, chứ không dùng một hàm duy nhất kiểu `if (status >= 500) retry()`.

## 4. 4xx thường cần hành động của client — nhưng không phải mọi 4xx đều giống nhau

Nhóm **4xx Client Error** cho biết server không thể hoặc không muốn thực hiện yêu cầu như đã nhận, nhưng nguyên nhân cụ thể khác nhau.

| Mã | Trường hợp điển hình | Hành động đúng hơn |
| --- | --- | --- |
| **400 Bad Request** | JSON sai cú pháp, tham số query không parse được | Sửa request, **không retry y nguyên** |
| **401 Unauthorized** | Thiếu/không hợp lệ credential | Thực hiện luồng xác thực phù hợp; có thể thử lại **một lần có kiểm soát** sau khi lấy credential mới |
| **403 Forbidden** | Có danh tính nhưng không được phép | Dừng và xử lý phân quyền, **không retry tự động** |
| **404 Not Found** | URI/tài nguyên không tìm thấy hoặc không được tiết lộ | Kiểm tra ID/URI/quyền; chỉ polling nếu hợp đồng công bố tài nguyên có thể xuất hiện trễ |
| **405 Method Not Allowed** | URI không hỗ trợ method | Sửa method/endpoint theo `Allow` và hợp đồng |
| **409 Conflict** | Trạng thái tài nguyên xung đột với thao tác | Đọc lại trạng thái, xử lý theo mã lỗi nghiệp vụ; **không retry mù** |
| **412 Precondition Failed** | `If-Match`/`If-None-Match` không thỏa | Làm mới validator/trạng thái rồi quyết định thao tác tiếp |
| **415 Unsupported Media Type** | `Content-Type` hoặc content coding request không hỗ trợ | Chọn định dạng/coding được API hỗ trợ |
| **422 Unprocessable Content** | Cú pháp đúng nhưng dữ liệu không thỏa ngữ nghĩa | Sửa dữ liệu nghiệp vụ/schema |
| **428 Precondition Required** | API yêu cầu precondition mà request thiếu | Thêm điều kiện phù hợp, thường sau khi đọc tài nguyên |
| **429 Too Many Requests** | Vượt giới hạn tốc độ/quota | **Có thể retry sau thời gian chờ**, tùy loại quota và hợp đồng |

**Ngoại lệ đáng nhớ:** `429` thuộc nhóm 4xx nhưng **thường có yếu tố tạm thời**. Ngược lại, `409` hoặc `412` có thể được giải quyết sau khi điều kiện thay đổi, nhưng điều đó **không làm việc retry y nguyên trở thành đúng**.

### 4.1. Lỗi validation: 400 và 422

Ví dụ:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [{ "sku": "BOOK-01", "quantity": -2 }]
}
~~~

Nếu `quantity` phải là số nguyên dương, một response phù hợp có thể là:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order",
  "title": "Đơn hàng không hợp lệ",
  "status": 422,
  "code": "INVALID_ORDER",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "reason": "Phải lớn hơn 0"
    }
  ]
}
~~~

**Hành động:** sửa `quantity` thành giá trị hợp lệ và gửi một **yêu cầu đã sửa**. Không tự động lặp request cũ sau vài giây.

API có thể chọn 400 cho một số lỗi validation và 422 cho lỗi nội dung đúng cú pháp nhưng không thỏa ngữ nghĩa. Quan trọng là **công bố quy tắc phân loại và mã lỗi ổn định**, không giả định mọi dịch vụ dùng đúng cùng một ranh giới.

### 4.2. 401 khác 403

**401** thường yêu cầu thông tin xác thực hợp lệ theo cơ chế HTTP authentication; server sử dụng challenge `WWW-Authenticate` phù hợp. Client có thể:

1. Xác định token có hết hạn hoặc cần làm mới không.
2. Thực hiện quy trình lấy token mới bằng kênh được phép.
3. Gửi lại **một lần có giới hạn** với credential hợp lệ nếu request/operation phù hợp.
4. Nếu vẫn 401, báo lỗi xác thực thay vì refresh vô hạn.

**403** cho biết bên gọi không được phép thực hiện hành động trong ngữ cảnh đó. Refresh token lặp đi lặp lại **không tự cấp quyền**. Một số API có thể trả 404 để không tiết lộ tài nguyên không được phép xem; client không nên suy đoán sự tồn tại từ việc mã lỗi khác nhau.

### 4.3. 404 có thể tạm thời trong một hợp đồng bất đồng bộ

Sau khi nhận `202 Accepted` cho một job, có hệ thống mà tài nguyên job chưa xuất hiện ngay trên một replica đọc. Nếu **hợp đồng nêu rõ tính nhất quán cuối cùng**, 404 có thể là tín hiệu “chưa xuất hiện” trong một khoảng có giới hạn.

Tuy nhiên, **404 thông thường không phải lỗi để retry mãi**. Thiết kế tốt hơn là endpoint trạng thái trả một trạng thái rõ như `QUEUED` hoặc `PENDING`, không bắt client đoán từ 404. Chỉ áp dụng polling 404 khi đã được hai bên thống nhất.

## 5. 409 và 412: xung đột cần đọc lại, không phải lỗi mạng

Hai status này đặc biệt quan trọng khi nhiều hệ thống cùng cập nhật tài nguyên.

### 5.1. 409 Conflict — xung đột trạng thái hoặc quy tắc nghiệp vụ

Ví dụ:

~~~http
POST /v1/orders/ord-501/confirmations HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "confirmedBy": "partner-a" }
~~~

Nếu đơn đang ở trạng thái `CANCELLED`, API có thể trả:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Không thể xác nhận đơn",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "Đơn hàng hiện không ở trạng thái cho phép xác nhận.",
  "currentState": "CANCELLED"
}
~~~

**Hành động:** client đọc lại trạng thái, thay đổi quy trình hoặc yêu cầu người dùng quyết định. Chờ một giây rồi gửi lại cùng lệnh không giúp nếu đơn đã bị hủy vĩnh viễn.

Mặt khác, một số xung đột là **tạm thời** như khóa nghiệp vụ đang được tiến trình khác giữ. Nếu API công bố mã `RESOURCE_TEMPORARILY_LOCKED` với thời gian chờ có kiểm soát, client có thể retry theo hợp đồng. Vì vậy, **cùng status 409 có thể dẫn tới hành động khác nhau theo error code**, nhưng không được tự suy đoán.

### 5.2. 412 Precondition Failed — version đã cũ

Giả sử client đọc đơn và lấy strong ETag:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{ "id": "ord-501", "deliveryNote": "Giao sáng" }
~~~

Sau đó client gửi cập nhật:

~~~http
PATCH /v1/orders/ord-501 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-v7"

{ "deliveryNote": "Giao chiều" }
~~~

Nếu đơn đã được sửa lên phiên bản khác, server có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/version-conflict",
  "title": "Điều kiện cập nhật không thỏa",
  "status": 412,
  "code": "RESOURCE_VERSION_CHANGED"
}
~~~

**Hành động đúng:** GET lại tài nguyên, xem thay đổi của bên khác, quyết định giữ hay sửa lại mong muốn, rồi gửi request **mới** với `If-Match` phù hợp. Không gỡ `If-Match` để vượt qua kiểm tra, vì như vậy có thể gây **lost update**.

Nếu API bắt buộc header điều kiện nhưng client không gửi, **428 Precondition Required** có thể phù hợp.

### 5.3. 409 và 412 không đồng nghĩa nhau

- **409**: xung đột với trạng thái/ngữ nghĩa của tài nguyên theo hành động.
- **412**: một **HTTP precondition** được cung cấp đã đánh giá không thành công.

Hai mã cùng có thể yêu cầu **refresh state**, nhưng không nên tự động hoán đổi vì client có thể dựa vào đúng nhánh xử lý đã công bố.

## 6. Những 5xx nào có thể retry, và điều gì khiến chúng không an toàn?

Nhóm 5xx thường báo server hoặc hệ thống trung gian không thực hiện thành công yêu cầu. Tuy vậy **5xx không phải cam kết lỗi sẽ tự hết trong vài giây**, và **không cho biết tác dụng phụ đã xảy ra hay chưa**.

| Mã | Diễn giải thường gặp | Retry có điều kiện |
| --- | --- | --- |
| **500 Internal Server Error** | Lỗi xử lý không được phân loại cụ thể | Có thể do lỗi tạm, cũng có thể do bug cố định; không retry mù, nhất là thao tác ghi |
| **502 Bad Gateway** | Gateway/proxy nhận phản hồi không hợp lệ từ upstream | Có thể tạm thời; cần đánh giá request đã được upstream xử lý chưa |
| **503 Service Unavailable** | Tạm không sẵn sàng, có thể do quá tải/bảo trì | Có thể retry sau chờ; `Retry-After` nếu có cần được xem xét |
| **504 Gateway Timeout** | Gateway không nhận phản hồi upstream kịp thời | Kết quả nghiệp vụ **có thể chưa biết**; tránh gửi lại thao tác ghi không chống trùng |

### 6.1. Tình huống 504 nhưng đơn hàng đã được tạo

~~~text
Client                     API Gateway            Order Service/Database
   |                             |                          |
   |--- POST /orders ----------->|--- chuyển tiếp ---------->|
   |                             |                          |
   |                             |                  tạo đơn, COMMIT
   |                             |                          |
   |                             X-- chờ upstream quá lâu --|
   |<-- 504 Gateway Timeout -----|                          |
   |                             |                 đơn vẫn tồn tại
~~~

Nếu client thấy 504 rồi lập tức POST lại, hệ thống có thể tạo hai đơn hoặc thực hiện hai lần tác dụng phụ. **504 mô tả lỗi giao tiếp ở gateway, không chứng minh transaction phía sau đã rollback.**

Với thao tác ghi, cần kết hợp **định danh nghiệp vụ**, **idempotency key** và **endpoint tra cứu trạng thái** trước khi retry.

### 6.2. Lỗi 500 lặp lại không nhất thiết sẽ tự hồi phục

Nếu code server luôn ném exception với một field không được hỗ trợ, retry cùng request có thể tạo thêm tải mà không thay đổi kết quả. Client nên có **giới hạn số lần**, thống kê tỷ lệ lỗi và **circuit breaker** nếu dịch vụ liên tục thất bại. Đội vận hành cần kiểm tra log/tracing theo request ID và sửa nguyên nhân gốc.

### 6.3. Vì sao server không nên trả 500 cho mọi lỗi?

Nếu client gửi một SKU không hợp lệ mà server trả 500, client có thể coi đó là sự cố hạ tầng để thử lại, gây **retry storm**. Hợp đồng nên phân loại lỗi validation/nghiệp vụ thành 4xx phù hợp, giữ 5xx cho sự cố phía server thực sự.

## 7. 408, 425 và 429: ba tình huống cần hiểu đúng

### 7.1. 408 Request Timeout

**408 Request Timeout** là phản hồi server cho biết nó không nhận được **request message hoàn chỉnh** trong thời gian cho phép chờ. Client có thể lặp lại yêu cầu chưa hoàn tất trên kết nối mới theo quy tắc HTTP, nhưng vẫn phải cân nhắc phương thức và khả năng tái phát.

Phân biệt **HTTP 408** với **timeout ở client**:

- **Nhận được HTTP 408:** có một status do server trả.
- **Client tự timeout hoặc connection reset:** có thể **không có bất kỳ HTTP status nào**. Request có thể chưa được gửi, đã được xử lý hoặc response đã bị mất.

Một `connect timeout` trước khi request được gửi thường có nguy cơ tác dụng phụ thấp hơn `read timeout` sau khi client đã gửi body, nhưng ứng dụng chỉ nên kết luận điều này nếu thư viện cung cấp bằng chứng đáng tin.

### 7.2. 425 Too Early

**425 Too Early** liên quan tình huống server không muốn xử lý request có rủi ro bị **replay**, đặc biệt khi request được gửi qua TLS early data (0-RTT).

Không nên chỉ nhìn 425 rồi tự động gửi lại lệnh thanh toán. Client và tầng truyền tải cần hiểu liệu request đang dùng early data, có thể gửi lại **sau khi handshake hoàn tất** và thao tác có được bảo vệ khỏi replay hay không. Với các thao tác không idempotent, cần xem xét chính sách 0-RTT và cơ chế chống trùng.

### 7.3. 429 Too Many Requests

**429 Too Many Requests** báo client vượt một giới hạn tốc độ do server áp dụng; giới hạn có thể theo API key, tài khoản, tenant, IP, endpoint hoặc các điều kiện vận hành khác.

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30

{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Vượt giới hạn tốc độ",
  "status": 429,
  "code": "RATE_LIMITED",
  "detail": "Giảm tốc độ yêu cầu và thử lại sau."
}
~~~

`Retry-After: 30` là **30 giây**, không phải timestamp Unix hay số mili giây. `Retry-After` có thể là **HTTP-date** thay vì số giây:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Fri, 27 Nov 2026 10:00:00 GMT
~~~

Khi có `Retry-After`, client cần kiểm tra cú pháp, thời điểm hiện tại và **deadline của thao tác**. Không được đợi vô hạn nếu thời gian chờ vượt hạn mà nghiệp vụ chấp nhận.

Một lỗi `429` không luôn chỉ là giới hạn ngắn hạn: có thể quota theo ngày hoặc gói sử dụng đã hết. Khi đó thử lại sau vài giây không ích lợi; **error code và metadata quota** theo hợp đồng phải giúp client phân biệt.

## 8. Lỗi mạng không có status: trạng thái UNKNOWN phải được xử lý riêng

Trong hệ thống phân tán, client có thể nhận những lỗi **không phải HTTP response**:

- DNS lookup tạm thời thất bại hoặc trả `NXDOMAIN`.
- Không kết nối được TCP/QUIC.
- TLS handshake không thành công.
- Kết nối bị reset giữa lúc gửi request.
- Client write timeout khi gửi body.
- Client read timeout khi chờ response.
- Proxy cắt kết nối trước khi gửi status line.

Không nên gộp tất cả thành “500” hoặc tự gán `retryable=true`.

| Lỗi | Điều có thể biết | Hướng xử lý |
| --- | --- | --- |
| Connect timeout trước khi gửi byte request, có bằng chứng rõ | Upstream có thể chưa nhận yêu cầu | Có thể retry sau đánh giá, vẫn giới hạn |
| Read timeout sau khi gửi request ghi | **Không biết** upstream đã commit hay chưa | Tra cứu/idempotency trước khi gửi lại |
| TLS certificate không tin cậy | Vấn đề cấu hình/bảo mật, không nên vượt qua | Sửa chứng chỉ/trust config, **không tắt xác minh TLS** |
| DNS lỗi tạm do resolver | Có thể tự hồi phục | Retry có giới hạn, quan sát |
| DNS `NXDOMAIN` do sai hostname | Có thể là cấu hình sai cố định | Kiểm tra DNS/endpoint, không retry liên tục |
| Connection reset giữa upload | Không rõ server nhận đến đâu hoặc có xử lý phần hoàn chỉnh khác không | Xác minh kết quả theo hợp đồng |
| Gateway cắt kết nối | Có thể chưa có status nhưng backend vẫn đã chạy | Đối soát trước với thao tác có tác dụng phụ |

Đối với thanh toán, tạo đơn, phát hành hóa đơn hoặc gửi lệnh xuất kho, **UNKNOWN OUTCOME** là trạng thái thực tế cần mô hình hóa, không nên chuyển thẳng thành “FAILED” nếu chưa có căn cứ. Client có thể lưu `PENDING_VERIFICATION` trong hệ thống của mình để tránh người dùng vô tình tạo lại thao tác.

## 9. Tính an toàn của retry phụ thuộc phương thức và thao tác nghiệp vụ

HTTP mô tả một số tính chất của method:

| Phương thức | Safe theo HTTP? | Idempotent theo HTTP? | Hướng retry thông dụng |
| --- | --- | --- | --- |
| **GET** | Có | Có | Có thể retry lỗi tạm, có giới hạn và xét cache/rate limit |
| **HEAD** | Có | Có | Tương tự GET, không có response body |
| **PUT** | Không | Có | Có thể retry cùng trạng thái đích, nhưng xét phiên bản và tác dụng phụ |
| **DELETE** | Không | Có | Có thể retry cùng ý định; response lần sau có thể khác (ví dụ 404) |
| **POST** | Không | Không mặc nhiên | Chỉ retry khi hợp đồng bảo vệ trùng/đã đối soát |
| **PATCH** | Không | Không mặc nhiên | Tùy ý nghĩa patch và precondition, không retry mù |

**Safe** nói về tác dụng do client yêu cầu: GET không được thiết kế nhằm thay đổi trạng thái nghiệp vụ của tài nguyên. Việc server ghi log hoặc thống kê không làm GET mất tính safe theo nghĩa đó.

**Idempotent** nói về **hiệu ứng dự kiến** khi nhiều request giống nhau được áp dụng, không phải cam kết rằng response luôn giống nhau hoặc không có log bổ sung.

### 9.1. PUT idempotent nhưng vẫn có thể ghi đè dữ liệu mới

Giả sử client A PUT trạng thái đơn `READY`, sau đó client B sửa thành `SHIPPED`. Khi A retry cùng PUT cũ, nó có thể ghi đè `SHIPPED` thành `READY` nếu server không có kiểm soát phiên bản.

Dù method là PUT, **retry cũ sau khi trạng thái đã thay đổi** có thể vi phạm quy tắc nghiệp vụ. Sử dụng `If-Match`, version hoặc state transition validation khi cần. Khi `If-Match` cũ không còn khớp, server trả **412**; client nên đọc lại trạng thái thay vì bỏ điều kiện.

### 9.2. DELETE lặp lại có thể cho response khác

Lần đầu `DELETE /v1/drafts/d-1` có thể trả **204 No Content**, lần hai có thể trả **404 Not Found**, tùy hợp đồng. Điều này **không tự vi phạm idempotency** vì tác dụng dự kiến “bản nháp không còn” đã đạt.

Tuy nhiên, nếu server lập hóa đơn hoặc gửi thông báo nghiệp vụ mới ở **mỗi** lần nhận DELETE, thiết kế cần xem lại cách quản lý tác dụng phụ để không gây sự kiện trùng ngoài ý muốn.

### 9.3. Một PATCH có thể có hoặc không có tính idempotent

Một phép **đặt giá trị** như “`active=false`” có thể có hiệu ứng lặp không đổi; một phép **cộng thêm 1** vào số lượng thì không. Nhưng PATCH **không idempotent mặc định theo HTTP**, nên client cần xem media type patch, quy tắc áp dụng, điều kiện phiên bản và khả năng đối soát của endpoint cụ thể.

### 9.4. Có thể phải tái tạo request body

Không phải mọi request đều có thể gửi lại nguyên vẹn. Với upload stream hoặc body được đọc từ nguồn chỉ một lần, middleware có thể **không phát lại** được body sau lỗi kết nối. Hợp đồng retry cần xét khả năng replay body, thời hạn token và dữ liệu đã thay đổi kể từ lần gửi trước.

## 10. Idempotency key và định danh nghiệp vụ: chống tạo trùng khi retry POST

Một API tạo đơn có thể công bố hỗ trợ **`Idempotency-Key`**:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Idempotency-Key: partner-a-create-order-781
Content-Type: application/json

{
  "externalOrderId": "partner-a-781",
  "items": [
    { "sku": "BOOK-01", "quantity": 2 }
  ]
}
~~~

Nếu yêu cầu hoàn tất nhưng response bị mất, client có thể gửi lại **cùng ý định nghiệp vụ, cùng khóa và payload phù hợp** theo hợp đồng chống trùng của API.

### 10.1. Header không tự động tạo ra bảo đảm

Một server chỉ ghi `Idempotency-Key` vào log **không đủ**. Muốn thực sự bảo vệ, cần quy định:

1. **Phạm vi khóa:** duy nhất theo đối tác, tenant, endpoint, loại thao tác hay toàn hệ thống?
2. **Gắn khóa với request nào:** cùng khóa mà payload khác có bị từ chối không?
3. **Thời hạn lưu:** khóa tồn tại bao lâu; sau TTL, client có thể gặp rủi ro gì?
4. **Tác dụng phụ nguyên tử:** trạng thái khóa và việc tạo đơn phải được phối hợp để tránh hai request đồng thời cùng thực thi.
5. **Trạng thái đang xử lý:** duplicate đến khi request đầu còn chạy được chờ, nhận 409/202 hay trả response nào?
6. **Cách phát lại kết quả:** có trả lại cùng status/body hay một trạng thái tra cứu riêng?
7. **Cách xử lý lỗi:** lỗi validation có được ghi nhận theo khóa không; các 5xx có được lưu kết quả không?
8. **Cách đối soát sau timeout:** có URI/ID để GET trạng thái kết quả không?

Các câu trả lời phụ thuộc **hợp đồng và triển khai cụ thể**. Không nên mặc định một API hỗ trợ header này nếu tài liệu không công bố.

### 10.2. Ví dụ workflow có chống trùng

~~~text
Client                              API                  Kho trạng thái
  |                                  |                         |
  |-- POST + key K ----------------->| kiểm tra K và payload    |
  |                                  |---- ghi nhận yêu cầu --->|
  |                                  |---- tạo đơn + commit --->|
  X<-- 201 mất do lỗi mạng ----------|                         |
  |                                  |                         |
  |-- POST lại cùng key K ---------->| tra cứu K               |
  |<-- kết quả theo hợp đồng --------| không tạo đơn lần hai   |
~~~

API có thể phát lại `201 Created` kèm body/Location ban đầu, hoặc dùng cách trả kết quả khác **đã mô tả**. Quan trọng là **không lặp tác dụng phụ nghiệp vụ ngoài dự kiến**.

### 10.3. Phân biệt idempotency key và request ID

- **Idempotency key:** client giữ **ổn định cho cùng một ý định nghiệp vụ** qua nhiều lần gửi lại; server dùng để chống thực thi trùng theo hợp đồng.
- **Request ID:** định danh **một lần HTTP request** để truy vết; mỗi attempt có thể có request ID riêng.
- **Business ID** như `externalOrderId`: giúp đối soát thực thể và có thể được ràng buộc duy nhất, nhưng chỉ chống trùng nếu server áp dụng ràng buộc phù hợp.

Không thay thế ba khái niệm này cho nhau theo tên gọi. Một request ID sinh mới ở mỗi retry **không giúp server nhận ra cùng ý định** nếu cơ chế chống trùng chỉ dựa vào idempotency key.

### 10.4. Chống trùng không tự mang lại exactly-once tuyệt đối

Trong hệ thống phân tán, các sự cố giữa database, hàng đợi và service bên ngoài có thể khiến tác dụng phụ cần được điều phối, đối soát hoặc bù trừ. Idempotency giúp xử lý các request lặp, nhưng không tự bảo đảm **mọi tác dụng phụ xuyên nhiều hệ thống được thực hiện đúng một lần** trong mọi kiểu lỗi.

## 11. Retry-After, exponential backoff và jitter

Retry có lợi chỉ khi nó **không làm hệ thống đang quá tải tệ hơn**. Nếu hàng nghìn client cùng nhận 503 rồi tất cả thử lại sau đúng một giây, lưu lượng tăng đột ngột có thể kéo dài sự cố.

### 11.1. Exponential backoff

Một chính sách minh họa:

~~~text
baseDelay = 0.5 giây
maxDelay = 8 giây

attempt 1: tối đa 0.5 giây chờ trước retry
attempt 2: tối đa 1.0 giây
attempt 3: tối đa 2.0 giây
attempt 4: tối đa 4.0 giây
attempt 5: tối đa 8.0 giây
~~~

Có thể tính `cap = min(maxDelay, baseDelay * 2^retryIndex)`. Sau đó dùng **full jitter** để chọn thời gian chờ ngẫu nhiên từ **0 đến cap** thay vì mọi client đợi đúng cap.

Một ví dụ pseudocode:

~~~text
retryIndex = 0

while retryIndex < maxRetries:
    response = sendRequestOnce()

    if successful(response):
        return response

    decision = classify(response, operation, sideEffectRisk)

    if decision is FIX_REQUEST or FIX_AUTH_OR_ACCESS:
        return errorToCaller(response)

    if decision is REFRESH_STATE or VERIFY_OUTCOME:
        return controlledRecoveryFlow(response)

    if decision is not RETRY_LATER:
        return errorToCaller(response)

    cap = min(maxDelay, baseDelay * (2 ^ retryIndex))
    delay = randomBetween(0, cap)  # full jitter

    if validRetryAfter(response):
        delay = max(delay, retryAfterRemaining(response))

    if now() + delay >= overallDeadline:
        return deadlineExceeded()

    sleep(delay)
    retryIndex = retryIndex + 1
~~~

Đây chỉ là **thuật toán minh họa**, không phải code production. Mỗi phép gửi phải có timeout riêng; toàn bộ thao tác cần **deadline**, giới hạn số retry và xử lý hủy. Hàm `classify` còn phải xét **POST có chống trùng hay chưa**, trạng thái request và mã lỗi nghiệp vụ.

### 11.2. Retry-After là tín hiệu, không phải lời hứa thành công

Nếu server trả:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
~~~

client có thể cân nhắc chờ **120 giây** trước khi thử lại. Nhưng nếu deadline nghiệp vụ chỉ còn 10 giây, nó nên **dừng và báo trạng thái thích hợp**, không tự đặt người dùng chờ ngoài hợp đồng.

Nếu `Retry-After` là HTTP-date, cần xử lý đúng cú pháp HTTP-date và đồng hồ. Một client nên tránh tin tuyệt đối vào mốc thời gian không hợp lệ, âm hoặc xa bất thường; áp dụng chính sách giới hạn và báo lỗi quan sát khi cần.

### 11.3. Giới hạn để tránh retry storm

Các điều kiện cần thiết:

- **Maximum attempts:** tổng số lần gọi được phép, kể cả lần đầu.
- **Per-attempt timeout:** mỗi request không chờ vô hạn.
- **Overall deadline:** toàn bộ tác vụ có giới hạn phù hợp nghiệp vụ.
- **Retry budget:** giới hạn tỷ lệ hoặc tổng lưu lượng retry trên lưu lượng thực.
- **Backoff + jitter:** giảm đồng bộ truy cập.
- **Circuit breaker:** tạm ngừng gọi phụ thuộc đang thất bại liên tục.
- **Rate limiting:** client chủ động không vượt quota đã biết.
- **Cancellation:** khi người dùng/hệ thống đã hủy tác vụ, không tiếp tục retry vô ích.

Không nên retry ở **nhiều tầng cùng lúc** mà không điều phối. Nếu SDK retry 3 lần, service retry 3 lần, gateway retry 3 lần, một yêu cầu có thể biến thành hàng chục lần gọi upstream.

## 12. Khi nào cần đọc lại trạng thái thay vì gửi lại request?

Tình huống cập nhật đơn hàng:

~~~http
GET /v1/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v7"

{
  "id": "ord-501",
  "status": "READY",
  "deliveryNote": "Giao buổi sáng"
}
~~~

Client gửi PATCH kèm `If-Match: "order-v7"` nhưng nhận **412** vì người dùng khác đã chỉnh ghi chú. Lúc này có hai cách sai:

- Retry vô hạn cùng PATCH và ETag cũ; kết quả 412 lặp lại.
- Bỏ `If-Match` để bắt buộc server ghi đè; có thể làm mất thay đổi của người khác.

**Luồng đúng hơn:**

~~~text
1. GET bản hiện tại, lấy ETag mới.
2. So sánh trạng thái mới với ý định cập nhật ban đầu.
3. Nếu có thể hợp nhất an toàn, tạo PATCH/PUT mới.
4. Gửi với If-Match mới.
5. Nếu vẫn xung đột, giới hạn số lần xử lý và yêu cầu quyết định nghiệp vụ.
~~~

Một số tình huống có thể dùng version hoặc compare-and-swap trong body thay vì ETag, nhưng hợp đồng phải quy định nhất quán và tránh lost update.

## 13. Error contract chuẩn hóa: HTTP status + Problem Details + chính sách hành động

Một response có status code hợp lệ vẫn chưa đủ nếu client cần biết **sửa trường nào**, **có nên retry** hoặc **lấy trạng thái ở đâu**.

**RFC 9457 Problem Details for HTTP APIs** định nghĩa các trường chung như:

- `type`: URI nhận diện loại vấn đề; có thể trỏ tới tài liệu mô tả.
- `title`: tiêu đề ngắn, ổn định về loại vấn đề.
- `status`: mã HTTP phản ánh response.
- `detail`: mô tả tình huống cụ thể, thường dành cho con người.
- `instance`: URI nhận diện lần xuất hiện cụ thể khi thích hợp.

API có thể bổ sung **extension members** như `code`, `invalidParams`, `retryable`, `requestId`, `resourceId` theo **hợp đồng riêng**.

### 13.1. Lỗi cần sửa request

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Có một hoặc nhiều trường không đạt yêu cầu.",
  "code": "VALIDATION_FAILED",
  "retryable": false,
  "invalidParams": [
    { "name": "items[0].quantity", "reason": "Phải lớn hơn 0." }
  ],
  "requestId": "req-901"
}
~~~

**Hành động:** sửa body và tạo request phù hợp. `retryable=false` là một **quy ước của API ví dụ**, không phải field bắt buộc trong RFC 9457.

### 13.2. Lỗi tạm thời có thể thử lại

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 15

{
  "type": "https://api.example.com/problems/temporary-unavailable",
  "title": "Dịch vụ tạm không sẵn sàng",
  "status": 503,
  "detail": "Hãy thử lại sau khi dịch vụ phục hồi.",
  "code": "TEMPORARY_UNAVAILABLE",
  "retryable": true,
  "requestId": "req-902"
}
~~~

**Hành động:** nếu operation có thể retry an toàn, chờ theo `Retry-After` và chính sách deadline. Nếu đó là POST tạo đơn không chống trùng mà response đang mơ hồ về tác dụng phụ, client **vẫn cần đối soát**.

### 13.3. Không đánh đồng HTTP retry và sửa request mới

Một request sau khi sửa `quantity` hoặc làm mới `If-Match` không còn là **cùng request** theo nghĩa retry y nguyên. Đây là **quy trình khôi phục sau lỗi** có hành động mới. Phân biệt này hữu ích khi đo metric: số lỗi validation được người dùng sửa không nên tính là retry kỹ thuật của hạ tầng.

### 13.4. Ưu tiên của các tín hiệu

Khi xây quyết định, có thể theo trình tự:

1. **Kết quả nhận được là HTTP response hay lỗi truyền tải không status?**
2. **Operation có thể phát sinh tác dụng phụ hoặc cần precondition không?**
3. **HTTP status và error `code/type` có mô tả hành động cụ thể không?**
4. **`Retry-After` hoặc metadata quota có giới hạn thời điểm retry không?**
5. **Chính sách tổng thể của client có cho retry trong deadline không?**

Trường `retryable` chỉ nên là **gợi ý được hiểu trong bối cảnh**, không được ưu tiên cao hơn các biện pháp chống trùng và kiểm soát quyền.

## 14. Phác thảo hợp đồng OpenAPI cho retry và validation

Ví dụ OpenAPI 3.1 rút gọn về một endpoint tạo đơn:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn theo ý định nghiệp vụ có thể đối soát
      description: >
        Nếu endpoint hỗ trợ Idempotency-Key, client sử dụng
        cùng khóa cho cùng ý định và cùng dữ liệu theo chính sách
        thời hạn lưu khóa đã được công bố riêng.
      parameters:
        - name: Idempotency-Key
          in: header
          required: false
          schema:
            type: string
          description: >
            Khóa chống trùng nếu được dịch vụ hỗ trợ; phạm vi và TTL
            phải được mô tả trong hợp đồng tích hợp.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [externalOrderId, items]
              properties:
                externalOrderId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        "201":
          description: Đơn hàng được tạo
        "400":
          description: Request sai cú pháp
        "409":
          description: Xung đột theo quy tắc nghiệp vụ
        "422":
          description: Dữ liệu hợp cú pháp nhưng không hợp lệ
        "429":
          description: Vượt giới hạn tốc độ
          headers:
            Retry-After:
              description: Delta-seconds hoặc HTTP-date nếu có
              schema:
                type: string
        "503":
          description: Dịch vụ tạm không sẵn sàng
          headers:
            Retry-After:
              description: Khoảng chờ nếu có
              schema:
                type: string
~~~

Đây là **khung minh họa**, chưa có security scheme, response schema, đầy đủ header/status hoặc định nghĩa Problem Details. Hợp đồng triển khai phải nêu rõ **endpoint có thật sự hỗ trợ Idempotency-Key hay không** và cách phát lại kết quả. Một OpenAPI chỉ liệt kê 503 nhưng không mô tả **chiến lược retry và chống trùng** vẫn chưa đáp ứng nhu cầu tích hợp đáng tin cậy.

## 15. Trường hợp bất đồng bộ: polling không phải retry tạo tài nguyên

Giả sử tác vụ xuất báo cáo chạy lâu:

~~~http
POST /v1/reports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{ "month": "2026-11" }
~~~

Server chấp nhận:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/report-jobs/job-507
Content-Type: application/json

{
  "jobId": "job-507",
  "status": "QUEUED",
  "statusUrl": "/v1/report-jobs/job-507"
}
~~~

Client nên **poll tài nguyên job** theo quy tắc được công bố:

~~~http
GET /v1/report-jobs/job-507 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Nếu job trả `RUNNING`, client chờ rồi GET lại sau khoảng phù hợp. **Đây là polling trạng thái**, không phải gửi lại POST tạo báo cáo. Nếu job `FAILED`, client cần đọc mã lỗi công việc để biết có được tạo job mới hay cần sửa tham số.

**202 Accepted không có nghĩa xử lý đã thành công**, và không phải cứ chưa thấy báo cáo là nên gửi lại POST. Khi job có deadline hoặc hết hạn, tài liệu phải chỉ rõ quy tắc hủy, tra cứu và xử lý kết quả sau gián đoạn.

## 16. Tình huống xuyên suốt: tạo đơn, xác nhận và đối soát sau lỗi

Hệ thống A tạo đơn tại hệ thống B. Phía A cần đảm bảo một đơn nguồn không bị tạo thành nhiều đơn ở B và không bỏ sót khi kết nối chập chờn.

### 16.1. Quyết định hợp đồng

| Yếu tố | Quy tắc minh họa |
| --- | --- |
| **Định danh nguồn** | `externalOrderId` duy nhất trong phạm vi đối tác |
| **Tạo đơn** | `POST /v1/orders` với `Idempotency-Key` được B hỗ trợ |
| **Tra cứu kết quả** | `GET /v1/orders/by-external-id/{externalOrderId}` với quyền phù hợp |
| **Validation** | 400/422 + mã lỗi và vị trí trường sai |
| **Trạng thái đơn** | 409 khi chuyển trạng thái không hợp lệ |
| **Đồng thời** | 412 khi điều kiện `If-Match` không thỏa |
| **Quá tải** | 429/503, có thể kèm `Retry-After` |
| **Timeout không rõ kết quả** | Tra cứu theo ID hoặc khóa trước khi tạo lại |
| **Giới hạn retry** | Số lần, backoff+jitter và deadline do A quy định |
| **Theo dõi** | Mỗi attempt có request ID; các attempt của cùng ý định có correlation ID phù hợp |

URI tra cứu `/by-external-id/` và hành vi idempotency ở bảng là **lựa chọn minh họa**, không phải đặc tính bắt buộc của mọi API.

### 16.2. Luồng quyết định sau khi gửi POST

~~~mermaid
flowchart TD
    A["POST tạo đơn với business ID và idempotency key"] --> B{"Nhận kết quả gì?"}
    B -->|"201/200 theo hợp đồng"| C["Ghi nhận đơn được tạo"]
    B -->|"400/422"| D["Sửa request rồi gửi ý định phù hợp"]
    B -->|"401/403"| E["Xử lý xác thực hoặc quyền"]
    B -->|"409/412"| F["Đọc trạng thái, giải quyết xung đột"]
    B -->|"429/503"| G{"Có thể retry an toàn và còn deadline?"}
    G -->|"Có"| H["Chờ Retry-After/backoff+jitter"]
    H --> A
    G -->|"Không"| I["Đối soát hoặc chuyển xử lý"]
    B -->|"504/timeout/mất kết nối"| J["Tra cứu kết quả bằng ID/khóa"]
    J --> K{"Đơn đã tồn tại đúng ý định?"}
    K -->|"Có"| C
    K -->|"Không rõ"| I
    K -->|"Chưa, được phép gửi lại"| A
~~~

Sơ đồ đơn giản hóa quy trình; trong triển khai thật, nhánh `504` **có thể cũng cần chống trùng** như timeout. Với `429/503`, dù server cho phép retry, client vẫn phải tuân thủ policy về tác dụng phụ, quota, deadline và an toàn.

### 16.3. Một ví dụ lỗi có hướng hành động

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-already-exists",
  "title": "Đơn hàng nguồn đã tồn tại",
  "status": 409,
  "code": "EXTERNAL_ORDER_ID_CONFLICT",
  "detail": "externalOrderId đã được sử dụng với dữ liệu khác.",
  "externalOrderId": "partner-a-781",
  "retryable": false
}
~~~

Trường hợp này **không nên tự động retry cùng dữ liệu**. Client cần đối soát hai bên xem request nào đã tạo đơn và liệu cùng business ID đã được dùng với payload khác. API không nên trả dữ liệu của đơn thuộc đối tác khác chỉ vì client đoán được ID.

### 16.4. Ma trận kiểm thử chấp nhận

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| Request có `quantity=-2` | 422/400 theo hợp đồng; không tự động retry |
| Token hết hạn | 401; làm mới credential hợp lệ có giới hạn |
| Không có quyền tạo cho tenant khác | 403/404 theo chính sách; không vượt quyền |
| Đơn đã hủy nhưng client xác nhận lại | 409; đọc trạng thái và xử lý nghiệp vụ |
| ETag cũ | 412; GET lại và điều chỉnh, không bỏ `If-Match` |
| Vượt rate limit | 429; tuân theo chờ/quota |
| Service quá tải ngắn hạn | 503; backoff+jitter, deadline, retry an toàn |
| Gateway timeout sau khi B đã commit | Tra cứu/khóa chống trùng, không tạo đơn thứ hai |
| Gửi lại cùng idempotency key + payload | Không lặp tác dụng phụ theo cam kết |
| Gửi cùng key nhưng payload khác | Lỗi hợp đồng hoặc từ chối theo chính sách chống trùng |
| Retry có nhiều tầng | Tổng số attempt bị kiểm soát |
| Request không có replayable body | Không tự retry nếu không thể tái tạo body |
| Job 202 còn chạy | GET job theo polling, không POST tạo job lần nữa |
| Quá deadline | Dừng retry, ghi trạng thái cần đối soát hoặc báo lỗi rõ |
| Lỗi có `requestId` | Log và trace truy xuất được, không lộ dữ liệu nhạy cảm |

## 17. Bảo mật và vận hành khi đưa retry vào production

### 17.1. Đừng tạo thêm nguy cơ từ cơ chế phục hồi

- **Xác thực lại khi cần**: token hết hạn hoặc bị thu hồi phải theo quy trình hợp lệ, không tự bỏ qua kiểm tra TLS hay phân quyền.
- **Không dùng URL có chứa token để retry thuận tiện hơn**: URL có thể lưu trong log/proxy.
- **Không gửi raw body nhạy cảm vào log lỗi**; chỉ ghi metadata an toàn và ID truy vết.
- **Không để retry vượt kiểm soát quyền** khi tài nguyên, tenant hoặc chính sách đã thay đổi.
- **Không chuyển thao tác có tác dụng phụ thành GET** chỉ để đạt tính idempotent theo nhãn method.
- **Không dùng error message tự do làm công tắc retry**; thông điệp có thể được dịch hoặc đổi câu chữ.

### 17.2. Các metric hữu ích

| Metric | Giúp trả lời |
| --- | --- |
| Tỷ lệ lỗi theo HTTP status + error code | Sai yêu cầu hay sự cố tạm thời? |
| Retry attempts trên mỗi nghiệp vụ | Có bị tăng tải do lặp không? |
| Retry success rate | Retry có thực sự giúp phục hồi không? |
| Tổng thời gian từ lần đầu đến kết quả cuối | Độ trễ với người dùng/đối tác ra sao? |
| Tỷ lệ `UNKNOWN_OUTCOME` hoặc đối soát thủ công | Có thể mất response sau commit nhiều không? |
| Tỷ lệ duplicate/idempotency conflict | Có bị retry tạo trùng hoặc reuse key sai không? |
| 429 và thời gian chờ | Client có tuân thủ rate limit không? |
| 503/504, timeout, circuit breaker open | Upstream có đang quá tải hoặc không ổn định không? |

**Request ID** nên khác nhau cho từng attempt và có thể liên hệ với **operation/correlation ID** xuyên nhiều attempt. Đừng lưu idempotency key công khai trong log nếu nó có thể được dùng để suy đoán hoặc khai thác trạng thái nghiệp vụ; áp dụng chính sách bảo vệ dữ liệu và TTL phù hợp.

### 17.3. Circuit breaker, queue và dead-letter queue

Trong hệ thống tích hợp hàng loạt, retry tức thời không phải lựa chọn duy nhất:

- **Circuit breaker** giới hạn gọi tới dịch vụ đang thất bại, cho phép thử lại thăm dò khi thích hợp.
- **Queue** có thể dàn lưu lượng theo khả năng xử lý; mỗi message vẫn cần định danh và cơ chế xử lý lặp.
- **Dead-letter queue** lưu những công việc không thể xử lý sau số lần phù hợp để kiểm tra/thao tác lại.
- **Outbox/inbox hoặc deduplication** có thể giúp phối hợp thay đổi dữ liệu với phát/tái nhận sự kiện, khi kiến trúc cần.

Không tự động đưa mọi lỗi vào queue retry vô hạn. Lỗi validation cần sửa nội dung; lỗi quyền cần sửa cấu hình; lỗi xung đột cần xử lý trạng thái; chỉ những lỗi tạm thời phù hợp mới nên được tự thử lại.

## 18. Các ngộ nhận phổ biến cần tránh

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Cứ 5xx là retry.” | 5xx có thể là bug cố định; thao tác ghi còn có kết quả chưa biết |
| “4xx không bao giờ retry.” | 429 có thể retry sau chờ; 401 có thể gửi lại sau refresh credential; 409/412 cần thao tác phục hồi |
| “Đã timeout nghĩa là server chưa làm gì.” | Request có thể đã commit, response chỉ bị mất |
| “504 chứng minh upstream không chạy.” | Gateway timeout không quyết định kết quả nghiệp vụ |
| “Retry và sửa request là một việc.” | Sửa dữ liệu/đổi precondition tạo yêu cầu mới, khác retry kỹ thuật y nguyên |
| “POST có thể retry vì body giống nhau.” | POST không tự idempotent; cần hợp đồng chống trùng |
| “Thêm Idempotency-Key là đã chống trùng.” | Server phải kiểm soát phạm vi, TTL, payload, cạnh tranh và tác dụng phụ |
| “PUT idempotent nên có thể ghi lại mãi.” | Retry với trạng thái cũ có thể ghi đè thay đổi của bên khác |
| “Retry-After là số milliseconds.” | Có thể là delta-seconds hoặc HTTP-date |
| “Càng nhiều retry càng đáng tin.” | Có thể gây quá tải và tăng độ trễ; cần budget/deadline |
| “429 chỉ có giới hạn một vài giây.” | Cũng có thể là quota dài hạn, cần metadata/hợp đồng |
| “409 luôn có thể thử lại ngay.” | Nhiều xung đột cần sửa trạng thái hoặc quyết định nghiệp vụ |
| “412 có thể xử lý bằng bỏ If-Match.” | Làm vậy có nguy cơ lost update |
| “202 Accepted nghĩa là tác vụ xong.” | 202 chỉ nói request được chấp nhận để xử lý |
| “Ứng dụng nhận 304 cần retry vì không có body.” | 304 là xác thực cache, không phải lỗi; dùng body đã lưu |
| “Một trường retryable=true đủ quyết định.” | Còn method, idempotency, side effects, deadline và quyền |
| “Không có HTTP status thì coi là 500.” | Lỗi truyền tải phải giữ trạng thái UNKNOWN khi cần |

## 19. Câu hỏi tự kiểm tra

**Câu 1.** API trả 422 vì `quantity=-5`. Client nên retry nguyên request sau một giây?

**Trả lời:** Không. Lỗi dữ liệu không tự hết; cần sửa quantity theo schema rồi gửi yêu cầu hợp lệ.

**Câu 2.** API trả 503 kèm `Retry-After: 30` cho GET danh mục. Có thể làm gì?

**Trả lời:** Nếu còn deadline và giới hạn retry, có thể chờ ít nhất theo chỉ dẫn phù hợp rồi gửi lại GET. Thêm backoff/jitter khi cần để tránh retry storm.

**Câu 3.** POST tạo đơn bị read timeout sau khi client đã gửi đầy đủ body. Có thể kết luận không có đơn nào được tạo?

**Trả lời:** Không. Server có thể đã commit nhưng response bị mất. Cần dùng idempotency key hoặc tra cứu theo business ID để đối soát trước khi gửi lại.

**Câu 4.** Client nhận 412 khi PUT với `If-Match` cũ. Có nên bỏ `If-Match` và gửi lại?

**Trả lời:** Không. Nên GET phiên bản mới, quyết định hợp nhất thay đổi và gửi request mới với precondition đúng.

**Câu 5.** Client nhận 401 do token hết hạn; refresh thành công. Đây có phải bằng chứng 401 luôn là retryable?

**Trả lời:** Không. Đây là **phục hồi xác thực có hành động**, thường được giới hạn; nếu refresh thất bại hoặc credential không hợp lệ vĩnh viễn, phải dừng.

**Câu 6.** 429 và 409 đều là 4xx. Vì sao không thể xử lý giống nhau?

**Trả lời:** 429 thường là giới hạn tốc độ nên có thể chờ rồi retry; 409 là xung đột trạng thái, có thể cần đọc lại/sửa quy trình và không nên retry y nguyên.

**Câu 7.** Có thể dùng `retryable=true` trong JSON lỗi để tự động retry mọi POST không?

**Trả lời:** Không. Đây chỉ là metadata mở rộng của API; client vẫn phải đảm bảo thao tác có cơ chế chống trùng và không vượt deadline/quyền.

**Câu 8.** Một GET trả 404 ngay sau khi POST trả 202 cho job mới. Có nên retry GET mãi?

**Trả lời:** Chỉ polling 404 có giới hạn khi hợp đồng công bố sự chậm trễ xuất hiện dữ liệu. Nếu không, 404 có thể là ID sai hoặc quyền không phù hợp.

**Câu 9.** DELETE lần đầu trả 204, lần sau trả 404. Có làm DELETE mất tính idempotent không?

**Trả lời:** Không nhất thiết. Hiệu ứng dự kiến đã đạt; response lần hai có thể khác.

**Câu 10.** Tại sao cần jitter thay vì mọi client retry sau đúng một giây?

**Trả lời:** Jitter giúp phân tán các lần thử lại, giảm khả năng tất cả client cùng dồn tải lên dịch vụ đang phục hồi.

## 20. Checklist khi xây hợp đồng lỗi và chính sách retry

- [ ] Mỗi error code cho biết **nguyên nhân và hành động khuyến nghị**, không chỉ thông báo tự do.
- [ ] Phân biệt **sửa input**, **sửa xác thực/quyền**, **đọc lại trạng thái**, **retry sau chờ** và **đối soát kết quả chưa biết**.
- [ ] Không phân loại retry chỉ từ số 4xx/5xx; xét operation và error code.
- [ ] Phản hồi validation chỉ ra field sai mà không làm lộ dữ liệu nhạy cảm.
- [ ] 401 có quy trình refresh credential có giới hạn; 403 không bị retry vô hạn.
- [ ] 409/412 có cơ chế đọc lại trạng thái và xử lý xung đột.
- [ ] 429/503 có chính sách `Retry-After`, quota và deadline rõ ràng.
- [ ] 408, 504 và network timeout được xử lý theo mức độ biết chắc kết quả.
- [ ] POST/PATCH có tác dụng phụ chỉ được retry khi **chống trùng/đối soát** được bảo đảm.
- [ ] PUT/DELETE được thực thi đúng ngữ nghĩa idempotent và vẫn kiểm soát concurrency.
- [ ] `Idempotency-Key` có phạm vi, thời hạn, so sánh payload và phối hợp tác dụng phụ.
- [ ] Có một API/ID để **tra cứu kết quả** sau timeout khi nghiệp vụ cần.
- [ ] Retry có **max attempts, per-attempt timeout, overall deadline, backoff và jitter**.
- [ ] Tránh retry nhiều tầng làm nhân số request; có retry budget/circuit breaker khi phù hợp.
- [ ] Client xử lý body lỗi theo Problem Details hoặc schema ổn định, không dựa vào câu chữ.
- [ ] 202 và job polling tách khỏi retry request tạo job.
- [ ] Log/metric có request ID và correlation ID nhưng không lộ token/payload nhạy cảm.
- [ ] Kiểm thử trường hợp **đã commit nhưng response mất**, duplicate đồng thời và lỗi quota.
- [ ] Thay đổi mã lỗi, mặc định retry hoặc chính sách TTL được xem như **thay đổi hợp đồng**.
- [ ] Có quy trình xử lý thủ công khi retry đã hết giới hạn hoặc kết quả vẫn mơ hồ.

## 21. Ghi nhớ

**Một lỗi “có thể thử lại” phải thỏa cả hai điều kiện:** nguyên nhân có khả năng phục hồi theo thời gian **và** việc thử lại được thực hiện **an toàn cho thao tác cụ thể**. Lỗi validation thường cần sửa request; lỗi quyền cần xử lý danh tính/phân quyền; xung đột cần đọc lại trạng thái; quá tải tạm thời có thể chờ rồi retry; timeout sau thao tác ghi có thể đòi hỏi đối soát trước tiên.

Trong hợp đồng API tích hợp, hãy công bố **HTTP status, mã lỗi ổn định, trường dữ liệu sai, chính sách Retry-After, điều kiện chống trùng, cách tra cứu kết quả và giới hạn retry**. Client cần dùng **backoff, jitter và deadline**, không để cơ chế phục hồi tạo thêm tải hoặc tác dụng phụ. Khi hiểu những ranh giới này, hệ thống có thể giảm lỗi dữ liệu, tránh tạo trùng đơn hàng và phục hồi có kiểm soát khi hạ tầng gặp sự cố.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*, error responses, method semantics, conditional requests và Retry-After); RFC 6585 (*Additional HTTP Status Codes*, 428/429); RFC 8470 (*Using Early Data in HTTP*, 425); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1. Các URL, mã lỗi mở rộng, thời hạn và chính sách trong bài chỉ là ví dụ; cần xác nhận lại theo hợp đồng thực tế giữa các hệ thống.
