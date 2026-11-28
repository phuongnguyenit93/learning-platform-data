# Phân biệt lũy đẳng theo ngữ nghĩa với việc trả cùng một response

## 1. Vấn đề thực tế: client gửi lại thì hệ thống có làm hai lần không?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**, từ request–response, HTTP, dữ liệu trao đổi, lỗi và phiên bản đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Một trong những yêu cầu độ tin cậy quan trọng nhất là: **khi cùng một request được gửi nhiều lần, những thay đổi nghiệp vụ có bị thực hiện lại không?**

Giả sử Order Service gọi Payment API để thu tiền:

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Authorization: Bearer <redacted>
Content-Type: application/json

{
  "orderId": "ORD-81",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

Payment API có thể đã thu tiền thành công, nhưng kết nối mất **trước khi Order Service nhận response**. Client chỉ nhìn thấy timeout. Nếu gửi lại request và server tạo một giao dịch mới, khách hàng có thể **bị thu tiền hai lần**.

Mặt khác, hãy xét:

~~~http
DELETE /v1/sessions/SESSION-81 HTTP/1.1
Host: api.example.com
~~~

Lần đầu server xóa session và trả `204 No Content`. Lần thứ hai, session đã không còn, server trả `404 Not Found`. **Response khác nhau**, nhưng trạng thái mục tiêu vẫn là **session không tồn tại**.

Hai tình huống đặt ra sự phân biệt cốt lõi:

> **Lũy đẳng theo ngữ nghĩa (semantic idempotency)** nói về **hiệu ứng mong muốn của thao tác lên trạng thái hệ thống**, không nói rằng mọi lần gọi phải trả **cùng HTTP status, cùng JSON body hoặc cùng header**.

Ngược lại, nếu server trả hai response giống hệt nhau nhưng mỗi request âm thầm tạo một thanh toán mới, thao tác **không lũy đẳng** chỉ vì response trông giống nhau.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích đúng **lũy đẳng** theo ngữ nghĩa HTTP và theo tác dụng nghiệp vụ.
2. Chứng minh bằng ví dụ rằng **lũy đẳng không đồng nghĩa response giống hệt**.
3. Phân biệt **HTTP method idempotency**, **operation-level deduplication**, **response replay** và **exactly-once effect**.
4. Thiết kế **Idempotency-Key**, phạm vi khóa, fingerprint, TTL và xử lý request đồng thời.
5. Xử lý **timeout sau commit**, request trùng, kết quả bất định và downstream không chắc chắn.
6. Kết hợp lũy đẳng với **ETag/If-Match**, khóa phiên bản và các quy tắc nhất quán.
7. Viết kiểm thử dựa trên **trạng thái, tác dụng phụ và bất biến**, không chỉ so sánh response.

## 2. Định nghĩa lũy đẳng theo hiệu ứng mong muốn

Trong toán học, một phép biến đổi `f` là lũy đẳng khi:

\[
f(f(x)) = f(x)
\]

Đối với API, cần diễn giải thận trọng hơn: thực hiện **nhiều request giống hệt nhau** phải có **hiệu ứng mong muốn lên server** giống như thực hiện **một request ấy**, trong phạm vi ngữ nghĩa mà API cam kết.

Ví dụ hàm đặt trạng thái:

~~~text
setEmailNotificationsEnabled(false)

Sau 1 lần: emailNotificationsEnabled = false
Sau 2 lần: emailNotificationsEnabled = false
Sau 10 lần: emailNotificationsEnabled = false
~~~

Ví dụ hàm tăng bộ đếm:

~~~text
incrementRetryCountBy(1)

Sau 1 lần: retryCount = 1
Sau 2 lần: retryCount = 2
Sau 10 lần: retryCount = 10
~~~

Tác vụ **đặt giá trị cố định** thường dễ đạt lũy đẳng. Tác vụ **tăng, cộng dồn, append, thu tiền hoặc tạo mới không có định danh ý định** thường không lũy đẳng nếu chỉ gửi lại cùng lệnh.

### 2.1. Hiệu ứng mong muốn và hiệu ứng phụ quan sát được

Theo ngữ nghĩa HTTP, lũy đẳng nói về **intended effect** trên server. Server vẫn có thể ghi access log, số liệu monitoring hoặc audit cho từng request riêng. Những hoạt động quan sát này **không tự làm mất tính lũy đẳng của phương thức**.

Tuy nhiên, cần phân biệt **log kỹ thuật của request** với **tác dụng phụ nghiệp vụ**:

| Hiện tượng ở lần gọi thứ hai | Cách hiểu |
| --- | --- |
| Ghi thêm một access log record | Thường là hiệu ứng quan sát cho mỗi request; không có nghĩa thao tác nghiệp vụ được thực thi hai lần |
| Tăng số lượt request trong metrics | Thường chấp nhận được |
| Tạo thêm một payment mới | Không lũy đẳng đối với ý định “thu tiền một lần” |
| Gửi thêm email xác nhận thanh toán như một sự kiện nghiệp vụ độc lập | Có thể phá bảo đảm không lặp tác dụng phụ mà client kỳ vọng |
| Tăng business version dù representation và ý định không đổi | Cần xem xét vì có thể kích hoạt event hoặc làm thay trạng thái nghiệp vụ có ý nghĩa |
| Đổi `Date` header ở lần gọi thứ hai | Response khác nhưng không nhất thiết có thay đổi nghiệp vụ |

Không nên dùng câu “có log thêm thì không lũy đẳng”. Ngược lại, cũng không được lấy định nghĩa về access log để bỏ qua một **khoản phí, email hay webhook bị tạo lại**.

### 2.2. Đơn vị nào được xem là cùng ý định?

Một câu hỏi quan trọng:

> Hai request được coi là cùng thao tác khi nào?

Có thể dựa trên:

- **Cùng HTTP method, URI và representation** theo hợp đồng.
- **Cùng định danh tài nguyên** do client chọn.
- **Cùng business operation ID**.
- **Cùng Idempotency-Key trong scope được công bố**, với payload tương ứng.

Không thể chỉ nhìn “hai body JSON trùng nhau” rồi kết luận hai yêu cầu là một ý định. Ví dụ hai lần mua cùng một sản phẩm với cùng giá có thể là **hai đơn hàng hợp lệ khác nhau**. Hợp đồng phải có cách phân biệt **retry của một ý định** với **ý định mới**.

## 3. Response giống nhau và lũy đẳng là hai trục độc lập

Có bốn khả năng:

| Hiệu ứng nghiệp vụ lũy đẳng? | Response giống nhau? | Có thể xảy ra? | Ví dụ |
| --- | --- | --- | --- |
| **Có** | **Có** | Có | Hai PUT đặt cùng giá trị, server trả cùng body |
| **Có** | **Không** | Có | DELETE lần đầu 204, lần sau 404 |
| **Không** | **Có** | Có | Hai POST đều trả `{"accepted":true}` nhưng tạo hai job |
| **Không** | **Không** | Có | Hai POST tạo hai payment khác ID và trả hai body khác |

Do đó:

**Không thể dùng điều kiện `response1 === response2` để kiểm tra idempotency.** Kể cả khi body giống, cần kiểm tra **tác dụng thực tế trên resource, database và downstream**.

### 3.1. Lũy đẳng nhưng response khác

~~~text
DELETE /v1/carts/CART-81

Lần đầu:
  HTTP 204 No Content
  Cart bị xóa

Lần thứ hai:
  HTTP 404 Not Found
  Cart vẫn không tồn tại
~~~

Hợp đồng cũng có thể chọn trả 204 cho cả hai lần; điều đó không thay đổi bản chất thao tác xóa cùng một tài nguyên. Việc lựa chọn response phải được công bố để client xử lý đúng.

### 3.2. Response giống nhưng thực hiện hai lần

Giả sử API thiết kế thiếu kiểm soát:

~~~http
POST /v1/notification-jobs HTTP/1.1
Content-Type: application/json

{"template":"receipt","orderId":"ORD-81"}

HTTP/1.1 202 Accepted
Content-Type: application/json

{"accepted":true}
~~~

Nếu gửi lại cùng body và lần nào server cũng **tạo một job độc lập**, cả hai response có thể giống hệt, nhưng hệ thống sẽ gửi **hai email hóa đơn**.

### 3.3. Response replay không đồng nghĩa backend không chạy lại

Một hệ thống có thể lưu response đầu tiên rồi phát lại response đó khi nhận cùng khóa. Cách này **chỉ an toàn nếu cơ chế ngăn tái thực thi business effect cũng đúng**.

Nếu server:

1. Thu tiền.
2. Thu tiền lần nữa do race condition.
3. Trả response đã cache của lần đầu.

thì client nhìn thấy response giống nhau nhưng khách hàng **vẫn bị thu hai lần**.

**Chất lượng của idempotency nằm ở bất biến nghiệp vụ, không ở vẻ ngoài của HTTP body.**

## 4. HTTP method nào có ngữ nghĩa lũy đẳng?

HTTP quy định lũy đẳng cho **ngữ nghĩa của phương thức**, không buộc mọi triển khai thiếu chuẩn đều tự động an toàn.

| Method | Safe theo HTTP? | Idempotent theo HTTP? | Ghi chú |
| --- | --- | --- | --- |
| **GET** | Có | Có | Đọc representation; có thể khác nội dung khi dữ liệu đổi |
| **HEAD** | Có | Có | Giống mục tiêu GET nhưng không trả response body |
| **OPTIONS** | Có | Có | Hỏi khả năng/metadata |
| **TRACE** | Có theo semantics | Có | Thường bị tắt vì rủi ro bảo mật; không có nghĩa nên bật |
| **PUT** | Không | Có | Đặt/thay thế trạng thái của tài nguyên đích |
| **DELETE** | Không | Có | Yêu cầu loại bỏ liên kết giữa URI và chức năng/tài nguyên đích |
| **POST** | Không | Không được bảo đảm | Có thể được thiết kế lũy đẳng ở cấp operation |
| **PATCH** | Không | Không được bảo đảm | Phụ thuộc các phép thay đổi của patch document |

**Safe** và **idempotent** khác nhau:

- Safe: client **không yêu cầu thay đổi trạng thái có ý nghĩa nghiệp vụ** chỉ bằng việc thực hiện method đó.
- Idempotent: thực hiện nhiều lần có **cùng intended effect như một lần**.

Vì vậy PUT và DELETE **không safe** nhưng **idempotent**. GET safe/idempotent dù mỗi GET vẫn tạo logs và response có thể phản ánh trạng thái mới do người khác cập nhật.

### 4.1. Tại sao POST không mặc định lũy đẳng?

POST cho phép resource đích xử lý representation theo semantics riêng. Một POST có thể:

- Tạo resource mới.
- Gửi email.
- Thu tiền.
- Kích hoạt job.
- Thực hiện thao tác nghiệp vụ có side effects.

Nếu không công bố cơ chế nhận diện cùng ý định, gửi lại POST **có thể tạo thêm kết quả**. Tuy nhiên POST **có thể được thiết kế lũy đẳng ở cấp ứng dụng** nhờ operation ID, Idempotency-Key hoặc business uniqueness constraint.

### 4.2. PATCH không mặc định lũy đẳng

Ví dụ đặt giá trị:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

Áp dụng lại cùng JSON Merge Patch cho một thuộc tính boolean thường dẫn đến **cùng giá trị cuối**. Nhưng PATCH không mặc định mang bảo đảm idempotency chung:

~~~http
PATCH /v1/orders/ORD-81 HTTP/1.1
Content-Type: application/json-patch+json

[
  {"op":"add","path":"/tags/-","value":"priority"}
]
~~~

JSON Patch `add` vào cuối array có thể thêm `priority` **nhiều lần** nếu retry; đây là patch **không lũy đẳng**.

Với custom patch `{"incrementBy":1}`, request lặp cũng làm tăng bộ đếm thêm lần nữa. Cần đánh giá **từng thao tác patch**, không suy từ chữ PATCH.

## 5. PUT: cùng intended state, không buộc cùng response

Giả sử client có quyền quản lý cấu hình gửi email tại một URI rõ ràng:

~~~http
PUT /v1/customers/CUS-81/preferences/email HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"enabled":false}
~~~

Nếu API cho phép tạo resource:

~~~http
HTTP/1.1 201 Created
Location: /v1/customers/CUS-81/preferences/email
Content-Type: application/json

{"enabled":false}
~~~

Gửi lại cùng request khi resource đã tồn tại:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"enabled":false}
~~~

**201 ở lần đầu và 200 ở lần sau không phá idempotency**. Resource cuối cùng vẫn là cấu hình `enabled=false`.

Một API khác có thể trả **204 No Content** khi thay thế thành công; client không nên dùng “cùng status” làm tiêu chí xác minh.

### 5.1. Đổi `updatedAt` hoặc `version` trên mỗi PUT

Nếu hai request giống nhau đặt cùng trạng thái nhưng server vẫn tăng `version` và phát `PreferenceChanged` mỗi lần, phải xem xét tác dụng đó có thuộc **ngữ nghĩa nghiệp vụ** không.

Ví dụ:

~~~text
PUT {"enabled":false}
  -> value false, version 17, gửi event PreferenceChanged

PUT {"enabled":false} (retry)
  -> value false, version 18, gửi thêm event PreferenceChanged
~~~

Mặc dù giá trị `enabled` vẫn false, những consumer dựa vào version/event có thể coi đó là **hai lần thay đổi**. Thiết kế tốt thường:

- Chỉ phát **business transition event** khi có chuyển đổi có ý nghĩa.
- Phân biệt `RequestReceived`/audit attempt với `PreferenceChanged`.
- Không để duplicate retry tạo side effect không cần thiết.
- Nếu version tăng ngay cả khi state không đổi, phải đánh giá tác động concurrency và tài liệu hóa rõ.

**Không gộp “PUT theo HTTP có ngữ nghĩa lũy đẳng” với “mọi side effect trong một triển khai PUT chắc chắn không lặp”.** Server phải giữ đúng intended effect của thao tác đã công bố.

## 6. DELETE: 204 rồi 404 vẫn có thể lũy đẳng

Ví dụ:

~~~http
DELETE /v1/sessions/SES-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
~~~

Request lặp:

~~~http
DELETE /v1/sessions/SES-42 HTTP/1.1
Host: api.example.com

HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "title":"Session not found",
  "status":404
}
~~~

Ở lần thứ hai, session vẫn không tồn tại. Đây là ví dụ chuẩn của **hiệu ứng như nhau nhưng response khác nhau**.

### 6.1. Không phải mọi 404 đều chứng minh DELETE trước đã thành công

Khi timeout rồi retry DELETE được 404, có nhiều khả năng:

- Lần đầu đã xóa thành công.
- Resource vốn không tồn tại.
- URI hoặc ID sai.
- Server cố ý dùng 404 để không tiết lộ resource thuộc người khác.
- Resource đã bị một actor khác xóa.

Vì vậy một client có thể coi **“resource hiện không tồn tại”** là trạng thái mục tiêu đã đạt trong một workflow phù hợp, nhưng không được suy ra **ai đã xóa, khi nào và liệu hành động ban đầu có thành công** chỉ từ 404.

### 6.2. Soft delete và hành động nối tiếp

Nếu `DELETE` chỉ đánh dấu `deletedAt`, các lần gửi lặp không nên tạo **một chuỗi tác vụ hoàn tiền, gửi thư hoặc ghi phí hủy** độc lập trừ khi đó là semantics đã được thiết kế idempotent.

Ví dụ **xóa giỏ hàng** có thể an toàn khi lặp; nhưng **hủy đơn và hoàn tiền** là workflow phức tạp, nên cân nhắc operation resource hoặc command có idempotency thay vì gán mọi side effect cho một DELETE đơn giản.

## 7. GET: cùng request nhưng response thay đổi là bình thường

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-81","status":"pending"}
~~~

Một phút sau, hệ thống khác xác nhận thanh toán:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-81","status":"paid"}
~~~

Hai GET là cùng request về mặt method và URI, nhưng representation khác nhau vì trạng thái resource đã bị **một tác nhân khác** thay đổi. GET vẫn safe và idempotent vì **chính việc GET không yêu cầu chuyển trạng thái**.

Một GET có thể thêm access log hoặc thống kê lượt xem. Nhưng **thiết kế GET để thu tiền hoặc kích hoạt hủy đơn chỉ vì người dùng truy cập URL** là sai ý nghĩa safe của HTTP và tạo rủi ro với crawler, prefetch, cache, link preview.

### 7.1. Caching và response không phải hiệu ứng nghiệp vụ

Header `ETag`, `Last-Modified`, `Date`, `Cache-Control` hoặc status `304 Not Modified` có thể làm response khác giữa các lượt gọi/các request có điều kiện. Điều đó không phải phép đo idempotency.

**Các thay đổi response do cache và phiên bản resource** phải được đánh giá riêng với **bảo đảm không nhân đôi hành động nghiệp vụ**.

## 8. Sự khác biệt giữa semantic idempotency và response replay

Hai hợp đồng có thể được thiết kế:

### 8.1. Hợp đồng A: bảo đảm cùng business effect

~~~text
Request lần 1:
  POST tạo payment với Idempotency-Key K
  -> tạo PAY-81, status 201

Request lần 2 (cùng K + cùng ý định):
  -> KHÔNG tạo payment mới
  -> status 200, trả trạng thái hiện tại của PAY-81
~~~

Response khác, nhưng cùng một payment.

### 8.2. Hợp đồng B: bảo đảm phát lại response đã ghi nhận

~~~text
Request lần 1:
  POST tạo payment với Idempotency-Key K
  -> tạo PAY-81, lưu response 201

Request lần 2:
  -> KHÔNG tạo payment mới
  -> trả lại response 201 đã lưu theo chính sách
~~~

Hợp đồng B có **response replay**; hợp đồng A có **current status/result lookup**. Cả hai có thể đạt lũy đẳng nghiệp vụ nếu việc tạo payment được bảo vệ đúng.

### 8.3. Bảng đối chiếu

| Khái niệm | Cần bảo đảm điều gì? | Có bắt buộc cùng response? |
| --- | --- | --- |
| **HTTP method idempotency** | Lặp request có cùng intended effect trên server | **Không** |
| **Operation-level idempotency** | Cùng ý định không tạo tác dụng nghiệp vụ trùng trong phạm vi đã cam kết | **Không** |
| **Response replay** | Server trả lại response đã lưu theo quy tắc | **Có**, trong phạm vi nội dung được replay, nhưng headers có thể thay |
| **Result lookup** | Client tra cứu trạng thái hiện tại của cùng operation | **Không** |
| **Exactly-once delivery** | Gói tin/messaging được giao đúng một lần | **Không được bảo đảm chỉ nhờ idempotency** |
| **Exactly-once business effect** | Mỗi ý định chỉ có một lần commit hợp lệ trong phạm vi cam kết | Có thể đạt ở một ranh giới nhất định, không đồng nghĩa response giống |

**Cần dùng thuật ngữ chính xác trong tài liệu.** Nói “API hỗ trợ idempotency” chưa đủ: phải mô tả **idempotency của điều gì, với khóa nào, trong thời gian nào và xử lý retry ra sao**.

## 9. Timeout: client không biết request trước đã commit hay chưa

Tình huống phổ biến:

~~~mermaid
sequenceDiagram
    participant C as Order Service
    participant P as Payment API
    participant D as Payment Database
    C->>P: POST /payments (operation K)
    P->>D: Commit payment PAY-81
    D-->>P: Committed
    P--xC: Response bị mất do mạng
    Note over C: Client chỉ nhìn thấy timeout
    C->>P: Retry cùng operation K
    P->>D: Lookup operation K
    D-->>P: PAY-81 đã tồn tại
    P-->>C: Trả kết quả PAY-81, không charge lần hai
~~~

Timeout có thể xảy ra ở nhiều giai đoạn:

1. Request chưa tới server.
2. Request tới server nhưng bị từ chối trước xử lý.
3. Server đang xử lý.
4. Server đã commit nhưng response chưa tới client.
5. Downstream đã commit nhưng Payment API chưa xác minh được.

Từ phía client, một lỗi transport **không đủ để phân biệt năm tình huống**. Đặc biệt:

> **Không nhận response thành công không có nghĩa thao tác thất bại hoặc chưa có tác dụng phụ.**

### 9.1. Vì sao retry mù nguy hiểm?

Giả sử hai request POST đều có body:

~~~json
{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}
~~~

Nhưng server sinh `paymentId` mới mỗi lần. Khi đó hai lần gửi tạo:

~~~text
Lần 1 -> PAY-81 -> charge 125000 VND
Lần 2 -> PAY-82 -> charge 125000 VND
~~~

Response trả về ở lần hai có thể `201` rất rõ ràng, nhưng nó **không cho biết lần một đã bị thu tiền**. Cần cơ chế nhận diện ý định từ trước khi bắt đầu.

## 10. Idempotency-Key: nhận diện retry của cùng một ý định

Với những POST có tác dụng phụ, API có thể cho client gửi **Idempotency-Key** theo hợp đồng ứng dụng:

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: pay-ORD-81-attempt-01

{
  "orderId":"ORD-81",
  "amountMinor":125000,
  "currency":"VND"
}
~~~

Ở đây `pay-ORD-81-attempt-01` là **giá trị minh họa**, không phải chuỗi mẫu nên dùng cho mọi request trong sản phẩm. Một hệ thống có thể yêu cầu key ngẫu nhiên với độ dài và định dạng cụ thể.

### 10.1. Key phân biệt retry với ý định mới

| Trường hợp | Key | Payload/ý định | Xử lý mong muốn |
| --- | --- | --- | --- |
| Gửi lần đầu | K1 | Thu cho đơn ORD-81 | Tạo một operation |
| Retry do timeout | **K1** | **Cùng ý định** | Không tạo operation mới |
| Người dùng chủ động thực hiện giao dịch khác | K2 | Ý định mới, dù có cùng số tiền | Xử lý như operation mới nếu hợp lệ |
| Dùng lại K1 nhưng đổi `amountMinor` | K1 | **Khác ý định** | Từ chối theo conflict policy, không biến thành operation mới |

**Không nên chỉ so sánh body để deduplicate mọi thanh toán cùng số tiền**. Hai giao dịch giống dữ liệu vẫn có thể là hai giao dịch khác nhau. Ngược lại, **không được đổi key khi retry cùng ý định** chỉ vì request trước bị timeout.

### 10.2. Quy tắc scope của key

Một record định danh ý định có thể dùng khóa tổng hợp:

~~~text
(tenantId, authenticatedClientId, operationType, idempotencyKey)
~~~

Phạm vi cụ thể tùy API, nhưng cần:

- Không để client của tenant A đọc kết quả của tenant B bằng key giống nhau.
- Không vô tình gộp POST tạo payment với POST tạo refund vì cùng key.
- Không coi key là **token xác thực**.
- Không để caller thay đổi URI/operation quan trọng trong khi giữ key như cũ.
- Có quy tắc khi credential hoặc principal thay đổi sau lần gọi đầu.

Scope phải do server **xác định từ identity được xác thực**, không chỉ dựa trên `tenantId` do body gửi.

### 10.3. Fingerprint để phát hiện dùng lại key sai payload

Server nên gắn record key với một **fingerprint của ý định**:

~~~text
Fingerprint inputs (minh họa):
  HTTP method / API operation
  logical resource or business operation type
  canonical request fields affecting business effect
  tenant / authorized client scope
  relevant version or operation parameters
~~~

Không nhất thiết hash thẳng toàn bộ JSON bytes: hai payload có thứ tự key khác nhau vẫn có thể mang cùng ý định; ngược lại một trường bị bỏ qua do serializer có thể mang ý nghĩa khác null/default. **Quy tắc canonicalization và field selection phải bám vào semantics của API**, không được gộp hai ý định khác nhau.

Nếu cùng key nhưng fingerprint không khớp, một hợp đồng có thể trả:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/idempotency-key-reused",
  "title":"Idempotency key reused with a different request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_CONFLICT"
}
~~~

`code` là trường mở rộng của API. Status 409 là **lựa chọn minh họa**, không phải một quy tắc bắt buộc cho mọi provider. Không nên trả lại body gốc có chứa dữ liệu nhạy cảm chỉ để giải thích sự khác biệt.

## 11. Hai chiến lược response hợp lệ cho cùng một operation

Giả sử Payment API đã tạo một payment operation và lưu ID.

### 11.1. Lần gọi đầu

~~~http
POST /v1/payments HTTP/1.1
Idempotency-Key: pay-ORD-81-attempt-01
Content-Type: application/json

{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}

HTTP/1.1 201 Created
Location: /v1/payments/PAY-81
Content-Type: application/json

{
  "paymentId":"PAY-81",
  "state":"processing"
}
~~~

### 11.2. Retry cùng key khi payment đã hoàn tất

Hợp đồng **trả trạng thái hiện tại**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "paymentId":"PAY-81",
  "state":"succeeded",
  "transactionId":"TXN-81"
}
~~~

**Response khác** về cả status và body, nhưng **không có payment thứ hai**. Điều đó vẫn là idempotent theo ý định “tạo/thực hiện payment này một lần”.

Hợp đồng **replay response ban đầu** có thể trả lại `201` với body `processing` đã cache, kèm cách GET trạng thái mới. Trong trường hợp ấy client **không nên xem response replay là bản trạng thái mới nhất**; phải biết response được replay hay lấy từ nguồn live.

### 11.3. Nên công bố cụ thể điều gì?

- Cùng key trả **original response**, **current operation status** hay một **operation resource URL**?
- Những header nào được replay, những header nào được tạo mới?
- Key còn hợp lệ trong bao lâu?
- Nếu operation đang chạy, trả 202, 200, hay conflict?
- Những lỗi validation/authentication có được lưu kết quả để replay không?
- Nếu request trước đã timeout nhưng operation chưa có kết quả cuối, client tra cứu bằng ID nào?
- Quyền truy cập kết quả được kiểm tra lại thế nào?

Không thể suy toàn bộ chính sách này chỉ từ sự xuất hiện của header `Idempotency-Key`.

## 12. Xử lý request cùng key đến đồng thời

Một trong những lỗi nghiêm trọng nhất là **hai request đồng thời cùng lọt qua bước kiểm tra key**.

### 12.1. Code sai: check rồi mới insert

~~~text
if not exists(idempotencyKey):
    payment = chargeCard()
    save(idempotencyKey, payment)
    return payment
else:
    return existingPayment(idempotencyKey)
~~~

Nếu hai worker A và B chạy đồng thời:

~~~text
A: exists(K) -> false
B: exists(K) -> false
A: chargeCard() -> charge #1
B: chargeCard() -> charge #2
A: save(K, PAY-81)
B: save(K, PAY-82)
~~~

Kiểm tra `exists(K)` riêng lẻ **không bảo đảm tính nguyên tử**. Có race condition giữa kiểm tra và ghi.

### 12.2. Mô hình an toàn hơn

Một thiết kế có thể dùng **unique constraint/conditional insert/atomic compare-and-set**:

~~~text
onRequest(K, fingerprint, request):
    principal = authenticateAndAuthorize(request)
    scope = deriveTrustedScope(principal, operation)

    record = atomicallyClaimOrGet(scope, K, fingerprint)

    if record.fingerprint != fingerprint:
        return IDEMPOTENCY_KEY_CONFLICT

    if record.state == COMMITTED:
        return recordedResultOrCurrentOperation(record)

    if record.state == IN_PROGRESS:
        return sameOperationStatusOrInProgressPolicy(record)

    if record.state == UNKNOWN:
        return reconciliationStatus(record)

    if claimOwnedByThisWorker(record):
        performAndRecordBusinessEffectSafely(record, request)
~~~

Đây là **pseudocode kiến trúc**, chưa phải thuật toán phân tán hoàn chỉnh. Cần xử lý lease, crash, fencing token, transaction boundary và downstream.

### 12.3. Khi request trùng đang xử lý

Một API có thể:

- Trả **202 Accepted** cùng `operationId` và `Location` để caller theo dõi.
- Trả **409 Conflict** với mã `REQUEST_IN_PROGRESS` nếu đó là chính sách đã công bố.
- Chờ cùng operation hoàn tất trong một deadline hợp lý rồi trả kết quả.

Điều quan trọng hơn mã status là:

**Request đến đồng thời không được tạo thêm một business operation độc lập.**

### 12.4. “Có lock” chưa chắc an toàn

Một distributed lock có thể hết lease trong lúc worker A vẫn gọi downstream. Worker B nhận lock mới và **làm lại operation** nếu không có fencing/dedup phù hợp. Với payment provider, cần chuyển cùng **business idempotency identifier** đến provider hoặc tra cứu theo operation ID trước khi gọi lại.

Lock giúp phối hợp, nhưng bảo đảm idempotent **phải sống sót qua crash, retry, lease expiry và network partition trong phạm vi cam kết**.

## 13. Bản ghi idempotency cần có vòng đời trạng thái

Một record bền vững có thể có:

~~~json
{
  "keyId":"idem-rec-91",
  "scope":"TENANT-81/payments/create",
  "requestFingerprint":"sha256:illustrative-digest",
  "operationId":"PAY-OP-81",
  "state":"IN_PROGRESS",
  "createdAt":"2026-11-27T08:00:00Z",
  "expiresAt":"2026-11-30T08:00:00Z"
}
~~~

Fingerprint trong ví dụ là **chuỗi minh họa**, không phải hash thật hay mẫu truyền qua API.

### 13.1. Trạng thái cần phân biệt

| Record state | Ý nghĩa | Hành động với retry cùng key |
| --- | --- | --- |
| `NEW/CLAIMED` | Key đã được nhận diện và dành cho một worker/operation | Không tạo claim thứ hai |
| `IN_PROGRESS` | Operation đang chạy, chưa có kết quả cuối | Trả cùng operation ID hoặc chính sách in-progress |
| `COMMITTED` | Tác dụng nghiệp vụ đã được xác nhận trong phạm vi cam kết | Trả/replay kết quả của cùng operation |
| `FAILED_FINAL` | Thất bại cuối với semantics đã được xác định | Trả kết quả lỗi tương ứng, không âm thầm thực thi lại |
| `UNKNOWN/RECONCILING` | Không thể xác nhận đã commit chưa, đặc biệt ở downstream | Trả trạng thái bất định và cho tra cứu/đối soát |
| `EXPIRED` | Key hết hạn theo retention policy | Xử lý theo hợp đồng; **không mặc định an toàn để chạy lại** |

Không nên gộp `UNKNOWN` vào `FAILED_FINAL`: một timeout sau khi provider thu tiền là **kết quả chưa biết**, không phải bằng chứng “chưa thu”.

### 13.2. Cần phối hợp record với business commit

Nếu record key được đánh dấu COMMITTED trước khi nghiệp vụ commit, client có thể nhận “thành công” dù không có payment. Nếu business commit xong nhưng record key không được ghi vì crash, retry có thể tạo payment thứ hai.

Trong **cùng database**, có thể dùng **transaction nguyên tử** ghi business resource, operation ID, trạng thái idempotency và audit/outbox phù hợp.

Với **nhiều hệ thống**, không thể tự coi một transaction database cục bộ bao phủ cả payment provider. Cần mã định danh xuyên hệ thống, provider idempotency, trạng thái trung gian và reconciliation.

## 14. Tác dụng phụ downstream và giới hạn của dedup tại API Gateway

Một API có thể nhận một request POST nhưng gọi nhiều nơi:

~~~mermaid
flowchart LR
    C["Client"] --> G["API Gateway"]
    G --> A["Payment Service"]
    A --> D["Business DB"]
    A --> P["External PSP"]
    A --> O["Outbox / Event Bus"]
    O --> N["Notification Service"]
~~~

Nếu gateway deduplicate request nhưng Payment Service:

- Tạo payment trong DB.
- Gọi PSP.
- Phát event.

thì **cùng ý định phải được theo dõi qua các ranh giới**. Gateway cache response không đủ nếu Payment Service bị retry nội bộ hoặc worker phát lại sự kiện.

### 14.1. Hợp đồng với downstream

Cần xác định:

- Provider có hỗ trợ idempotency key riêng không?
- Key có cùng scope, TTL và payload policy không?
- API lấy lại trạng thái qua `paymentRequestId` hoặc `transactionId` bằng cách nào?
- Nếu provider timeout sau khi commit, **ai đối soát**?
- Khi event được giao nhiều lần, consumer dựa vào ID nào để dedup?

Ví dụ:

~~~text
Client operation ID: pay-ORD-81-attempt-01
Payment Service operation ID: PAY-OP-81
Provider idempotency reference: PSP-REQ-81
Business payment ID: PAY-81
Event ID: EVT-PAY-81-SETTLED
~~~

Các ID không nhất thiết giống nhau, nhưng phải có quan hệ rõ trong storage/audit và dùng lại đúng scope. Không thay provider idempotency reference khi retry cùng operation chưa xác minh.

### 14.2. Outbox và event deduplication

Nếu Payment Service commit xong rồi process chết trước khi publish event, downstream có thể không nhận thông báo. **Transactional outbox** cho phép ghi thay đổi state và event cần phát trong cùng transaction, sau đó worker publish lại nếu cần.

Publisher có thể gửi trùng vì mất ACK. Consumer cần dedup theo `eventId` hoặc `(aggregateId, sequence)` theo hợp đồng; không nên xử lý mỗi lần nhận là một lần thu tiền hoặc gửi hóa đơn mới.

**At-least-once delivery + idempotent consumer** thường là mô hình thực dụng. Không nên hứa “mạng chỉ gửi đúng một lần” khi hệ thống không có cơ chế bảo đảm ở phạm vi đó.

## 15. Idempotency khác kiểm soát đồng thời

**Idempotency** giải quyết nguy cơ **cùng một ý định được phát lại nhiều lần**.

**Concurrency control** giải quyết nguy cơ **hai ý định khác nhau tranh chấp cùng tài nguyên**.

Ví dụ A và B cùng sửa địa chỉ giao hàng:

~~~text
Thời điểm T0: address = "Old", version 7

Client A: muốn "A Street"
Client B: muốn "B Street"

Nếu cả hai PUT từ snapshot v7:
  A ghi xong rồi B ghi đè A
~~~

Mỗi PUT riêng có thể **idempotent**, nhưng hệ thống vẫn có **lost update** giữa hai client.

### 15.1. ETag/If-Match chống lost update

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "address-v7"

{"shippingAddress":"Old"}
~~~

A gửi:

~~~http
PUT /v1/orders/ORD-81/shipping-address HTTP/1.1
Content-Type: application/json
If-Match: "address-v7"

{"shippingAddress":"A Street"}
~~~

Nếu thành công, server trả ETag mới `"address-v8"`. B vẫn gửi `If-Match: "address-v7"` sẽ nhận:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "title":"Resource version changed",
  "status":412
}
~~~

B phải đọc lại trạng thái rồi quyết định tiếp, thay vì ghi đè mù.

### 15.2. Retry cùng PUT với If-Match có thể đổi response

Nếu A **đã commit** nhưng mất response, retry đúng request kèm `If-Match: "address-v7"` có thể nhận **412** vì resource hiện là version 8.

Điều này **không có nghĩa PUT thiếu idempotency theo HTTP**. Ý định đặt `"A Street"` đã được thực hiện một lần; precondition cũ không còn khớp ở retry.

Nhưng 412 cũng **không chứng minh** chính request của A đã commit, vì một actor khác có thể đã thay đổi resource. Nếu cần biết **operation của A** đã xảy ra, hãy dùng operation ID/audit/result lookup thay vì suy từ một ETag conflict.

### 15.3. Khi nào cần cả hai?

Ví dụ POST xác nhận thay đổi hạn mức:

- **Idempotency-Key** tránh xử lý trùng cùng một quyết định phê duyệt do retry.
- **If-Match/version** tránh phê duyệt trên trạng thái hạn mức cũ khi có một yêu cầu khác đã cập nhật.
- **Authorization** bảo đảm caller có quyền phê duyệt.
- **Business invariant** bảo đảm hạn mức nằm trong quy tắc.

Mỗi cơ chế bảo vệ một loại lỗi khác nhau; không nên coi Idempotency-Key là sự thay thế cho version check hoặc phân quyền.

## 16. Lỗi HTTP khi retry: mã nào nói điều gì?

| HTTP status | Ý nghĩa điển hình | Có biết request đầu đã commit không? |
| --- | --- | --- |
| **200 OK** | Request hiện tại thành công, có thể trả kết quả operation đã tồn tại | Chỉ biết theo body/hợp đồng, không suy từ 200 đơn thuần |
| **201 Created** | Tài nguyên được tạo thành công hoặc response tạo được replay theo hợp đồng | Phải xem `resourceId`/operation ID |
| **202 Accepted** | Đã tiếp nhận, xử lý chưa hoàn tất | **Không**, cần monitor |
| **204 No Content** | Thao tác thành công, không body | Không bảo đảm response các lần sau giống |
| **400/422** | Request sai cú pháp hoặc nội dung không hợp lệ | Tùy ranh giới validation và side effects đã xảy ra |
| **401/403** | Vấn đề xác thực/phân quyền | Không dùng để suy trạng thái của request cũ |
| **404 Not Found** | Target không tồn tại hoặc chính sách không tiết lộ | Không tự chứng minh DELETE trước đã thành công |
| **409 Conflict** | Xung đột nghiệp vụ, key reuse sai hoặc operation đang chạy theo contract | Phải đọc mã lỗi chi tiết |
| **412 Precondition Failed** | Điều kiện `If-Match` không còn thỏa | Không tự chứng minh attempt trước đã commit |
| **428 Precondition Required** | Server yêu cầu gửi precondition | Client lấy validator/version phù hợp |
| **429 Too Many Requests** | Rate limit | Retry có giới hạn; kiểm tra `Retry-After` |
| **500/502/503/504** | Lỗi server/gateway/downstream | **Không thể kết luận không có tác dụng phụ** |

**Không có quy tắc “hễ 5xx thì request chắc chắn chưa được thực hiện”.** Một gateway có thể trả 504 sau khi backend đã commit và đang trả response.

### 16.1. Problem Details cho key conflict

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/idempotency-in-progress",
  "title":"Operation is already in progress",
  "status":409,
  "code":"REQUEST_IN_PROGRESS",
  "operationId":"PAY-OP-81"
}
~~~

`code` và `operationId` là **trường mở rộng do API định nghĩa**; không phải thành phần bắt buộc của Problem Details. Nếu có thể, cung cấp link/status resource để client theo dõi, đồng thời phải kiểm tra quyền xem operation.

### 16.2. Retry-After không thay thế idempotency

`Retry-After` có thể hướng dẫn client chờ khi bị 429/503 hoặc trong một số response khác. Nhưng nó chỉ liên quan **thời điểm thử lại**, không cho biết thử lại **có tạo tác dụng phụ trùng hay không**.

## 17. Idempotency-Key không được coi là secret hoặc quyền truy cập

Idempotency-Key là **định danh ý định**, không phải access token. Một attacker có key của người khác **không được phép** tra cứu payment hoặc replay response chứa dữ liệu nhạy cảm nếu không có authorization phù hợp.

### 17.1. Nguyên tắc bảo mật

- Gắn record key với **tenant và authenticated principal/client** hoặc scope tin cậy tương ứng.
- Kiểm tra quyền **ở từng request và khi GET operation status**, kể cả khi kết quả đã cache.
- Không trả kết quả của tenant khác khi key trùng nhau.
- Không đưa token, raw payment card data hoặc PII vào fingerprint/log.
- Giới hạn độ dài/tập ký tự của key và quota tạo key để chống memory/storage abuse.
- Không lưu body nhạy cảm nguyên văn chỉ để replay nếu không thực sự cần và không có policy bảo vệ.
- Khi credential bị revoke, không coi việc biết key cũ là quyền xem response đã tạo.

### 17.2. Ví dụ rủi ro cross-tenant

~~~text
Tenant A: Idempotency-Key = "create-123"
Tenant B: Idempotency-Key = "create-123"
~~~

Nếu storage chỉ đánh chỉ mục theo string key, B có thể bị trả kết quả của A hoặc bị xung đột vô lý. Cần **trusted scoping** và unique constraint tương ứng.

### 17.3. Logs và metrics

Idempotency key có thể chứa ID nghiệp vụ do caller tự tạo; tránh log nguyên value trong các hệ thống không cần. Có thể ghi `operationId` nội bộ và kết quả `deduplicated/replayed`, với quyền xem và retention.

Không dùng raw key làm metric label có cardinality vô hạn.

## 18. TTL và nguy cơ “trùng sau khi record đã bị xóa”

Một record idempotency không thể được giữ vô hạn trong mọi hệ thống. Cần quy định **cửa sổ lưu giữ**.

Ví dụ:

~~~text
K được tạo tại T0
Server giữ record đến T0 + 72 giờ
Trong cửa sổ: retry cùng K không tạo operation mới
Sau cửa sổ: contract phải định nghĩa kết quả khi K không còn record
~~~

72 giờ trong ví dụ chỉ là **số giả định**, không phải thời hạn chuẩn.

### 18.1. Chọn TTL theo rủi ro thực tế

TTL cần xét:

- Độ trễ tối đa của retry và message queue.
- Thời gian một batch/job có thể đang chạy.
- Khả năng client offline rồi gửi lại sau nhiều ngày.
- Thời gian đối soát transaction và xử lý sự cố.
- Yêu cầu lưu trữ/riêng tư và chi phí vận hành.

**Không xóa record khi operation còn IN_PROGRESS/UNKNOWN** nếu hành vi sau khi xóa có thể làm hệ thống chạy lại tác dụng phụ chưa được xác minh.

### 18.2. Business uniqueness bền vững hơn TTL

Với yêu cầu như “mỗi order line chỉ được thu đúng một khoản payment chính”, có thể thêm một **ràng buộc nghiệp vụ**:

~~~text
unique active payment intent for (tenantId, orderId, paymentPurpose)
~~~

Đây là mô hình minh họa, cần cân nhắc installment, partial payments, retry after failure và nghiệp vụ thanh toán thực tế. Ràng buộc business identity không phải luôn “một payment duy nhất cho một order” vì nhiều giao dịch hợp lệ có thể tồn tại.

**Lớp bảo vệ quan trọng:** TTL idempotency key giúp xử lý retry trong một cửa sổ; business invariant giúp ngăn tạo tác dụng phụ trùng trong phạm vi nghiệp vụ lâu dài hơn.

### 18.3. Kết quả lỗi có được lưu không?

Cần công bố riêng:

- Lỗi 400/422 xảy ra **trước execution** có tạo key record không?
- Lỗi 401/403 có được cache/replay không? Không được bỏ qua kiểm tra quyền ở lần sau.
- Lỗi 5xx do downstream có thể là `UNKNOWN`; không được tự cache thành “failed chắc chắn”.
- Lỗi nghiệp vụ cuối `INSUFFICIENT_FUNDS` có được coi là kết quả của operation và phát lại không?

Không mặc định mọi response lần đầu, kể cả lỗi transient, đều phải replay vĩnh viễn.

## 19. Retry an toàn không đồng nghĩa retry vô hạn

Ngay cả với operation idempotent, retry quá nhiều có thể gây:

- Quá tải gateway, database và provider.
- Tăng chi phí, latency và backpressure.
- Tạo lock/contention khiến operation khác chậm.
- Làm đầy bảng idempotency hoặc queue.
- Phát sinh nhiều audit attempts và metrics.

### 19.1. Chính sách retry có giới hạn

Một client nên xem xét:

1. Đây là method idempotent theo HTTP hay **operation có idempotency contract**?
2. Đã có key/operation ID và payload fingerprint đúng chưa?
3. Trạng thái hiện tại là `IN_PROGRESS`, `COMMITTED`, `FAILED_FINAL` hay `UNKNOWN`?
4. Server có trả `Retry-After` hoặc status URL không?
5. Có deadline/tổng số lần thử và retry budget không?
6. Có thể **tra cứu kết quả trước** thay vì gửi lại tác vụ tạo mới không?

Ví dụ backoff có jitter:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
~~~

Đây là công thức khái niệm; một client production cần giới hạn concurrency, thời gian còn lại và tính toán phù hợp với tải hệ thống.

### 19.2. Khi nào cần ngừng retry và đối soát?

Đặc biệt với thanh toán, hoàn tiền, gửi hàng hoặc cấp quyền:

- Khi downstream trả trạng thái bất định.
- Khi operation đã tồn tại nhưng chưa có terminal result.
- Khi key hết hạn và không có bảo đảm chống trùng sau TTL.
- Khi client nhận 409/412 cần quyết định lại.
- Khi provider yêu cầu điều tra hoặc có bất biến nghiệp vụ mâu thuẫn.

Không cố đổi key để “né conflict” nếu ý định cũ chưa rõ kết quả; điều đó có thể tạo tác vụ thứ hai.

## 20. Thiết kế operation resource cho tác vụ dài

Với công việc chưa thể kết thúc trong một request, thiết kế **operation resource** giúp tách ý định khỏi trạng thái tiến trình.

### 20.1. Tạo operation có key

~~~http
POST /v1/refund-operations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: refund-REF-81-01

{
  "refundRequestId":"REF-81",
  "amountMinor":125000,
  "currency":"VND"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/refund-operations/ROP-81
Content-Type: application/json

{
  "operationId":"ROP-81",
  "state":"queued"
}
~~~

Client có thể tra cứu:

~~~http
GET /v1/refund-operations/ROP-81 HTTP/1.1
Host: api.example.com

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"ROP-81",
  "state":"succeeded",
  "refundId":"RF-81"
}
~~~

**HTTP 200 của GET** chỉ nói rằng truy vấn trạng thái thành công, còn `state` mới là kết quả của refund operation.

### 20.2. Trạng thái nên có

~~~mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> succeeded
    running --> failed_final
    running --> needs_reconciliation
    needs_reconciliation --> succeeded
    needs_reconciliation --> failed_final
~~~

Sơ đồ là một mô hình minh họa; hệ thống có thể có thêm `cancel_requested`, `compensating`, `cancelled`, tùy nghiệp vụ.

### 20.3. Vì sao operation resource có ích?

- Retry cùng key trả cùng operation ID, không tạo job độc lập.
- Client có đường tra cứu sau timeout.
- Server có thể tiếp tục xử lý sau khi HTTP request kết thúc.
- Tác vụ có thể phân biệt accepted, running, unknown và terminal result.
- Có ID dùng để audit, tracing, reconciliation và customer support.

Nhưng operation resource **không tự bảo đảm** side effect phía provider chỉ thực hiện một lần; vẫn cần dedup và idempotency xuyên các ranh giới.

## 21. Điểm dễ nhầm: response của retry có thể “lùi” về status cũ

Giả sử lần đầu server đã trả:

~~~json
{"operationId":"ROP-81","state":"queued"}
~~~

Sau đó operation hoàn tất. Nếu server **replay nguyên body đầu**, retry POST vẫn nhận `queued` dù GET status đã là `succeeded`.

Điều này không có nghĩa operation bị reset về queued. Nó phản ánh **chính sách replay response cũ**, không phải trạng thái hiện tại.

Hợp đồng nên chọn cách thể hiện rõ:

| Response từ retry POST | Client nên hiểu |
| --- | --- |
| Replay original response | Đây là bản phản hồi đã lưu; truy vấn operation status nếu cần mới nhất |
| Return current operation status | Body có thể khác và phản ánh tiến trình đã cập nhật |
| Return `Location`/operation ID | Cùng operation; follow-up GET để biết kết quả |
| Return in-progress error có mã và URL | Không tạo tác vụ mới, đợi/tra cứu theo chính sách |

**Mục tiêu chính vẫn là không tạo thêm hiệu ứng nghiệp vụ**; response chỉ là cách consumer quan sát kết quả.

## 22. Ràng buộc business invariant mạnh hơn việc nhìn cùng response

Một số bất biến quan trọng:

- Một **payment request** có một định danh nghiệp vụ và không được charge thêm lần hai do retry.
- Một **reservation line** không được nhân đôi số lượng giữ hàng khi worker phát lại message.
- Một **refund operation** có thể được đối soát theo ID, không bị hoàn tiền thêm khi response mất.
- Một **approval transition** từ pending sang approved không phát nhiều quyết định phê duyệt độc lập từ cùng ý định.

### 22.1. Kiểm thử trạng thái thay vì chỉ response

Không đủ:

~~~text
assert response1.status == response2.status
assert response1.body == response2.body
~~~

Tốt hơn:

~~~text
send operation with key K
simulate timeout after server commit
retry operation with the same K and semantic payload

assert paymentCountForOperation(K) == 1
assert totalChargedForOperation(K) == 125000
assert both responses refer to same paymentId/operationId
assert downstreamProviderCreatedAtMostOneCharge(K)
assert duplicate operation was not independently executed
~~~

Đây là **pseudocode kiểm thử**, các assertion phải dựa vào nguồn dữ liệu có thẩm quyền và phạm vi cam kết cụ thể.

### 22.2. Response giống nhau không chứng minh consistency

Hai response `{"balance":100}` có thể giống nhau trong khi:

- Một request đã tạo hai lần phí nhưng hệ thống đọc balance cache cũ.
- Một service đã commit còn replica khác chưa nhận cập nhật.
- Hai operation khác nhau cùng tạo một result summary.

Nếu cần đánh giá consistency, phải kiểm tra **trạng thái và thứ tự commit/version qua các thành phần**, không dựa trên equality của body.

## 23. Một hợp đồng idempotency mẫu đủ rõ

Giả sử Payment API công bố quy tắc:

~~~yaml
operation: createPayment
method: POST
path: /v1/payments
idempotency:
  keyHeader: Idempotency-Key
  required: true
  scope: authenticatedTenant + client + operation
  keyFormat: opaque-string
  retention: 72h
  payloadRule: same business intent and canonical fields
  onSameKeySameIntent:
    behavior: return same payment operation/result
    responseMode: current-operation-status
  onSameKeyDifferentIntent:
    status: 409
    code: IDEMPOTENCY_KEY_CONFLICT
  onConcurrentDuplicate:
    behavior: return same operation identifier
  onUnconfirmedDownstreamEffect:
    state: needs_reconciliation
  afterRetention:
    behavior: no dedup guarantee based only on old key
security:
  requireAuthentication: true
  authorizeEveryRequest: true
  tenantIsolation: true
~~~

**Đây là tài liệu hợp đồng minh họa**, không phải cú pháp OpenAPI hay chuẩn HTTP. Các field cần được chuyển thành description, error responses, schema và tests cụ thể của API.

### 23.1. Những câu không đủ rõ

Không nên chỉ viết:

> “POST hỗ trợ retry.”

Hoặc:

> “Gửi lại sẽ trả response cũ.”

Vì consumer vẫn chưa biết:

- Retry có tạo thêm charge không?
- Key được scope thế nào?
- Khi nào key hết hạn?
- Có được retry sau lỗi 500/504 không?
- Retry đồng thời có an toàn không?
- Khi dùng lại key với payload khác thì sao?
- Client có thể tra cứu operation chưa chắc chắn ở đâu?

Một hợp đồng hoàn chỉnh phải nêu những điểm này **dưới dạng có thể kiểm thử**.

## 24. Kiểm thử theo ma trận: response và effect

| Tình huống | Điều cần khẳng định |
| --- | --- |
| PUT cùng representation hai lần | Intended resource state cuối giống một lần; response có thể khác |
| PUT tạo mới rồi retry | Có thể 201 rồi 200/204 nhưng không tạo hai resource tương đương |
| DELETE hai lần | Target không còn; 204/404 theo hợp đồng, không phát tác dụng phụ nghiệp vụ trùng |
| GET hai lần sau khi actor khác sửa dữ liệu | Body có thể khác; GET không gây business mutation |
| POST không có key được gửi hai lần | Không mặc định lũy đẳng; test thấy nguy cơ tạo hai operation |
| POST cùng key, cùng payload | Cùng operation ID, business effect không nhân đôi |
| POST cùng key, payload khác | Bị từ chối với mã lỗi rõ, không tạo operation thứ hai |
| Hai POST cùng key đồng thời | Unique claim, không double execution |
| Worker crash sau claim trước commit | Recovery không để key treo vĩnh viễn hoặc chạy trùng không kiểm soát |
| Worker crash sau commit trước response | Retry lấy kết quả đã commit, không thực thi lại |
| Downstream commit nhưng response mất | State unknown/reconciliation, không tự charge lần hai |
| Key hết hạn rồi retry | Hành vi phù hợp retention contract và business uniqueness |
| Retry khi token đổi | Authorization vẫn được kiểm tra; không lộ kết quả cross-tenant |
| Key giống ở hai tenant | Không trả result của tenant khác |
| Retry PATCH thêm phần tử array | Có thể nhân đôi nếu thiếu bảo vệ, không giả định idempotent |
| PUT với If-Match cũ sau commit | Có thể 412; không suy operation chưa thực hiện |
| A và B cập nhật khác ý định cùng version | Precondition kiểm soát lost update, không nhầm với idempotency |
| Response replay original khi operation đã complete | Client biết phải GET status mới nhất |
| Outbox event bị publish hai lần | Consumer dedup, không nhân đôi tác dụng phụ |
| Audit attempts và commit events | Đếm đúng requests vs business operations |
| Retry storm do 503 | Backoff, rate limit và deadline bảo vệ hệ thống |

### 24.1. Tách ba loại assertion

Một bài kiểm thử nên có:

1. **Protocol assertions:** mã HTTP, headers, schema và error codes.
2. **Business effect assertions:** số payment, tổng tiền, version, inventory và event nghiệp vụ.
3. **Resilience assertions:** timeout, crash, replay, concurrency, expired key và downstream reconciliation.

**Chỉ so sánh response thuộc lớp thứ nhất**, không đủ chứng minh hai lớp còn lại.

## 25. Bài tập tình huống có lời giải

### Bài 1 — Hai response khác nhau, một hiệu ứng

Client gửi `DELETE /sessions/S1` lần đầu nhận 204, lần thứ hai nhận 404. Có thể gọi DELETE là không lũy đẳng vì status khác nhau không?

**Gợi ý:** Không. Cả hai lần đều hướng đến session không tồn tại. Response không bắt buộc giống nhau, nhưng 404 cũng không chứng minh chính lần DELETE đầu đã xóa.

### Bài 2 — Hai response giống hệt, hai khoản thu

Một API POST luôn trả `{"accepted":true}` nhưng mỗi lần tạo transaction mới. API có lũy đẳng không?

**Gợi ý:** Không, nếu cùng ý định retry mà tạo hai transaction. Equality của body không phải bằng chứng.

### Bài 3 — PUT tạo mới

Client PUT một representation đến URI chưa có. Lần đầu server trả 201; retry trả 200. Điều này có vi phạm lũy đẳng không?

**Gợi ý:** Không, nếu intended state của resource sau hai lần giống một lần và không tạo thêm một resource nghiệp vụ độc lập.

### Bài 4 — JSON Patch append

PATCH `[{"op":"add","path":"/tags/-","value":"urgent"}]` gửi hai lần. Rủi ro?

**Gợi ý:** `urgent` có thể được thêm hai lần; PATCH không mặc định idempotent.

### Bài 5 — Mất response sau commit

Payment Service đã commit nhưng client chỉ thấy timeout. Có thể dùng một Idempotency-Key mới để retry cùng ý định không?

**Gợi ý:** Không nên. Dùng lại cùng key theo hợp đồng hoặc tra cứu operation/đối soát; key mới có thể tạo giao dịch khác.

### Bài 6 — Same key, different amount

Lần đầu client gửi K1 với `amountMinor=125000`, lần sau gửi K1 với `amountMinor=150000`. Server nên làm gì?

**Gợi ý:** Phát hiện fingerprint khác và trả conflict/validation theo contract; không lén dùng payment cũ hoặc tạo payment mới dưới cùng key.

### Bài 7 — Hai worker cùng claim key

Hai worker thấy K chưa tồn tại rồi cùng charge. Chỉ kiểm tra `exists(K)` trước khi gọi provider có đủ không?

**Gợi ý:** Không. Có race check-then-act; cần atomic claim/unique constraint cùng cơ chế bảo vệ downstream.

### Bài 8 — PUT và 412

PUT dùng `If-Match: v7`, server commit thành v8 nhưng response mất. Retry nhận 412. Có thể kết luận PUT không lũy đẳng hoặc request đầu thất bại không?

**Gợi ý:** Không. 412 cho biết precondition của retry không thỏa; muốn biết operation trước có commit phải đọc/đối soát thêm.

### Bài 9 — Key hết hạn

Client gửi K1 sau khi TTL lưu idempotency đã hết. Có được bảo đảm server vẫn chống trùng không?

**Gợi ý:** Chỉ khi contract và business uniqueness vẫn bảo đảm điều đó. Không được mặc định record cũ còn tồn tại hoặc reuse K sau TTL vẫn an toàn.

### Bài 10 — Cross-tenant key

Hai tenant dùng cùng chuỗi K1. Nếu server key store chỉ có `K1` là unique key, điều gì nguy hiểm?

**Gợi ý:** Lẫn kết quả, xung đột hoặc lộ dữ liệu. Phải scope bằng identity/tenant và kiểm tra quyền.

### Bài 11 — Retry 503 có phải không có side effect?

Client gọi tạo đơn rồi nhận 503. Có thể kết luận đơn chưa được tạo để gửi lại với ID mới không?

**Gợi ý:** Không; 503 có thể xảy ra sau commit hoặc ở gateway. Cần status lookup, operation ID/idempotency và retry có giới hạn.

### Bài 12 — Same response replay nhưng trạng thái đã đổi

Server replay body `{"state":"queued"}` khi retry POST, nhưng GET operation trả `{"state":"succeeded"}`. Đây có phải inconsistency không?

**Gợi ý:** Không nhất thiết; POST đang replay response lịch sử theo hợp đồng, còn GET trả trạng thái hiện tại. API phải mô tả rõ để client không hiểu queued là tác vụ bị chạy lại.

### Bài 13 — Idempotency và lost update

Hai client A/B đều gửi PUT idempotent nhưng ghi các địa chỉ khác nhau từ cùng snapshot. Có thể mất cập nhật không?

**Gợi ý:** Có. Idempotency không giải quyết hai ý định cạnh tranh; dùng ETag/If-Match hoặc kiểm soát đồng thời tương đương.

### Bài 14 — Audit hai request attempts

Client gửi lại cùng key sau timeout. Server lưu hai request attempt logs nhưng chỉ một event `PAYMENT_COMMITTED`. Có mâu thuẫn với idempotency không?

**Gợi ý:** Không. Ghi nhận nhiều lần gọi là hiệu ứng quan sát; phải tránh nhân đôi business commit và phân biệt hai đơn vị đếm.

## 26. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| “Response khác nhau nghĩa là không lũy đẳng” | Đánh giá sai PUT/DELETE/GET | Kiểm tra intended business effect |
| “Response giống nhau nghĩa là xử lý một lần” | Che mất double charge/job duplicate | Kiểm tra resource/side effects |
| “POST luôn không thể lũy đẳng” | Bỏ qua thiết kế operation key | Hỗ trợ idempotent business operation có chủ đích |
| “PATCH luôn lũy đẳng vì chỉ sửa ít field” | Append/increment bị thực hiện hai lần | Đánh giá patch operation và precondition |
| “504 là server chưa commit” | Tạo giao dịch trùng | Tra cứu trạng thái, retry cùng ý định |
| “Có Idempotency-Key là đủ” | Race hoặc downstream vẫn double execute | Atomic claim, durable state, provider dedup |
| “Cùng key với payload khác cứ xử lý mới” | Mất ý nghĩa định danh ý định | Fingerprint và conflict policy |
| Chỉ unique theo raw key | Lẫn tenant/operation | Scoped uniqueness + authorization |
| Cache response mà không bảo vệ effect | Client thấy một kết quả, hệ thống tạo hai tác dụng | Dedupe business commit xuyên các ranh giới |
| Cache response nhưng không nói đó là lịch sử | Client hiểu sai operation progress | Công bố replay/current-status behavior |
| Bỏ record khi job còn unknown | Retry sau TTL tạo tác dụng phụ trùng | Giữ trạng thái/reconciliation phù hợp |
| Dùng Idempotency-Key thay ETag | Vẫn lost update giữa hai ý định | Kết hợp concurrency controls |
| Retry vô hạn chỉ vì method idempotent | Retry storm, tốn tải | Backoff, retry budget, deadline |
| Không kiểm tra quyền ở retry | Có thể lộ cached response | Authn/authz cho mọi attempt |
| Đếm mọi retry là payment mới trong audit | Báo cáo sai và khó điều tra | Tách request attempt và business operation |

## 27. Checklist thiết kế lũy đẳng cho API tích hợp

- [ ] Đã định nghĩa **intended business effect** của thao tác, không dùng response equality làm thước đo.
- [ ] Đã phân loại GET/HEAD/OPTIONS/TRACE là safe/idempotent theo HTTP; PUT/DELETE idempotent; POST/PATCH không tự được bảo đảm.
- [ ] Hiểu rằng **204 rồi 404**, **201 rồi 200** hoặc body GET đổi theo thời gian không tự vi phạm idempotency.
- [ ] Có bài test chứng minh **cùng response vẫn có thể che tác dụng phụ bị lặp**.
- [ ] Với operation POST có tác dụng phụ, đã xác định **Idempotency-Key hoặc định danh ý định** phù hợp.
- [ ] Key có **scope tin cậy theo tenant, authenticated client và operation**, không thay thế xác thực.
- [ ] Same key + same semantic payload dùng cùng operation; **same key + changed intent** có conflict rõ.
- [ ] Fingerprint chỉ gồm các trường có ý nghĩa nghiệp vụ, canonicalization có quy tắc và không lưu secret thô.
- [ ] Có **atomic claim/unique constraint** để chống request đồng thời lọt qua kiểm tra.
- [ ] Record có trạng thái **in-progress, committed, failed final, unknown/reconciling**, cùng TTL và phương án recovery.
- [ ] Business effect và idempotency record được phối hợp bền vững trong ranh giới có thể cam kết.
- [ ] Downstream PSP/queue/event consumer có idempotency hoặc dedup riêng; không dựa duy nhất vào cache response ở gateway.
- [ ] Client biết chính sách **replay original response hay current operation status**, bao gồm nơi tra cứu.
- [ ] Timeout/5xx **không bị diễn giải là chắc chắn chưa commit**; có status lookup hoặc reconciliation.
- [ ] Retry giữ cùng key và ý định, có backoff, retry budget, deadline và tuân thủ quota.
- [ ] Key retention/TTL được công bố; không tự động coi retry sau expiry là an toàn.
- [ ] Với nghiệp vụ quan trọng, có **business uniqueness invariant** thích hợp ngoài TTL key.
- [ ] ETag/`If-Match` hoặc version được dùng khi cần ngăn **lost update** từ hai ý định khác nhau.
- [ ] Authorization áp dụng cho mọi request, cả replay và GET operation; không lộ kết quả cross-tenant.
- [ ] Audit phân biệt **request attempts**, **business operations** và **side effects đã xác nhận**.
- [ ] Contract test gồm **PUT/DELETE response khác, POST response giống nhưng effect trùng, concurrent duplicates, crash, after-commit timeout, provider unknown, expiry và 412**.

---

**Ghi nhớ:** **Lũy đẳng là thuộc tính của hiệu ứng mong muốn, không phải của chuỗi response.** Một PUT có thể trả 201 rồi 200; một DELETE có thể trả 204 rồi 404; GET có thể trả dữ liệu mới hơn — tất cả vẫn phù hợp với ngữ nghĩa lũy đẳng của phương thức. Ngược lại, hai POST trả cùng body không có nghĩa đã tránh được double charge hoặc tạo job trùng. Trong hệ thống tích hợp có timeout, retry và xử lý đồng thời, hãy định danh **cùng ý định**, bảo vệ **business commit** bằng cơ chế bền vững, định nghĩa rõ **response replay so với trạng thái hiện tại**, kết hợp concurrency control, idempotency của downstream và kiểm thử trên **tác dụng phụ thực tế**. Đó mới là cơ sở của một hợp đồng API đáng tin cậy.
