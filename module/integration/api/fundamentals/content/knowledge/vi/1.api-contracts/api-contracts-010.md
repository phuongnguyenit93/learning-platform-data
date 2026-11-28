# Những ngộ nhận phổ biến khi xem API chỉ là một đường dẫn HTTP

## 1. Từ một URL đến một hợp đồng giao tiếp

Khi bắt đầu tích hợp hai hệ thống, ta thường nhận được một địa chỉ như `https://api.example.com/v1/orders`. Địa chỉ đó rất quan trọng: nó cho biết **nơi** gửi request. Tuy nhiên, biết địa chỉ không có nghĩa là đã biết **cách** giao tiếp, **khi nào** thao tác hợp lệ, **kết quả** được hiểu ra sao và **phải làm gì khi xảy ra lỗi**.

Ví dụ, cùng đường dẫn `/v1/orders` có thể hỗ trợ:

- `GET /v1/orders`: tìm danh sách đơn hàng, có phân trang và điều kiện lọc.
- `POST /v1/orders`: tạo đơn hàng mới dựa trên payload và quyền của bên gọi.

Hai lời gọi dùng cùng một path nhưng khác **phương thức HTTP**, **ý nghĩa nghiệp vụ**, **cấu trúc dữ liệu**, **quyền truy cập**, **mã phản hồi** và **rủi ro khi gọi lại**. Nếu chỉ đưa URL cho đối tác, các phần còn lại phải được đoán mò. Việc đoán mò đặc biệt nguy hiểm khi một request có thể tạo giao dịch, làm thay đổi tiền hoặc tác động đến dữ liệu khách hàng.

**API như một hợp đồng giao tiếp** là tập hợp các cam kết giữa bên cung cấp và bên sử dụng: thao tác nào được phép, request hợp lệ trông như thế nào, phản hồi có ý nghĩa gì, lỗi được biểu diễn ra sao, cách xác thực và phân quyền, giới hạn vận hành, chính sách thay đổi phiên bản và những đảm bảo mà hai bên có thể dựa vào.

Đó là nền tảng của module **INTEGRATION_API_FUNDAMENTALS**: thiết kế API cho nhu cầu tích hợp phải kết hợp mô hình request–response, dữ liệu, HTTP, lỗi, phiên bản, khả năng tương thích, bảo mật, độ tin cậy và hiệu năng.

## 2. Mười hai ngộ nhận phổ biến

| Ngộ nhận | Điều dễ bỏ sót | Cách hiểu đúng |
| --- | --- | --- |
| **1. Có URL là tích hợp được** | Phương thức, header, schema, quyền, điều kiện nghiệp vụ | URL chỉ định vị điểm giao tiếp; hợp đồng mới xác định cách sử dụng |
| **2. API chính là REST** | API có thể theo REST, RPC, GraphQL, event hoặc phong cách khác | HTTP là giao thức; REST là một phong cách kiến trúc |
| **3. Gửi JSON nào server cũng hiểu** | Kiểu dữ liệu, trường bắt buộc, đơn vị đo, quy tắc `null` | JSON là cú pháp; schema và ngữ nghĩa dữ liệu mới xác định tính hợp lệ |
| **4. HTTP 200 nghĩa là giao dịch đã hoàn tất** | 202, 204, xử lý bất đồng bộ, trạng thái nghiệp vụ | Diễn giải theo status và hợp đồng cụ thể của thao tác |
| **5. Lỗi nào cũng trả 400 hoặc 500** | Xác thực, quyền, xung đột, validation, rate limit | Trả status phù hợp kèm mã lỗi ứng dụng ổn định |
| **6. Có HTTPS là đủ bảo mật** | Quyền trên tài nguyên, vòng đời token, log, giới hạn truy cập | HTTPS bảo vệ đường truyền; không thay thế kiểm soát truy cập |
| **7. Request timeout tức là chưa có gì xảy ra** | Server có thể đã ghi dữ liệu trước khi mất phản hồi | Trạng thái kết quả có thể không xác định; cần tra cứu hoặc cơ chế idempotency |
| **8. Gọi lại một request luôn vô hại** | POST tạo dữ liệu có thể lặp tác dụng phụ | Retry phải xét ngữ nghĩa HTTP, thao tác và chính sách API |
| **9. Có cùng JSON là có tính tương thích** | Thay ý nghĩa trường, status, thứ tự, mặc định hoặc quyền | Tương thích bao gồm hành vi và kỳ vọng của client, không chỉ hình dạng dữ liệu |
| **10. Có `/v1` rồi thì sửa gì cũng được** | Client cũ còn phụ thuộc hợp đồng đã phát hành | Phiên bản không miễn trừ trách nhiệm quản lý breaking change |
| **11. Có tài liệu OpenAPI là API đúng** | Triển khai lệch tài liệu, trường hợp lỗi chưa khai báo | Cần ví dụ, kiểm thử hợp đồng, theo dõi thay đổi thực tế |
| **12. API chạy được trên máy tôi là đủ** | Timeout, tải lớn, pagination, giới hạn gọi, quan sát sự cố | Khả năng vận hành là một phần của chất lượng hợp đồng tích hợp |

Các ngộ nhận liên quan nhau: một định nghĩa dữ liệu thiếu rõ ràng có thể dẫn tới lỗi nghiệp vụ; xử lý lỗi không nhất quán khiến client retry sai; retry sai lại làm tăng tải hoặc tạo giao dịch trùng.

## 3. Ngộ nhận về địa chỉ, HTTP và ý nghĩa thao tác

### 3.1. “API là một URL, chỉ cần gọi đúng URL”

Một request HTTP thường có ít nhất **method, target, header** và đôi khi có **body**. Để sử dụng được API, client cần biết chính xác:

| Thành phần | Câu hỏi của bên tích hợp |
| --- | --- |
| **Method + path** | Dùng `GET`, `POST`, `PUT`, `PATCH` hay `DELETE`? Tài nguyên/thao tác là gì? |
| **Query/path parameters** | Tên, kiểu, định dạng, giới hạn, cách escape và giá trị mặc định? |
| **Headers** | Content type, authentication, tracing, điều kiện cập nhật hoặc khóa idempotency? |
| **Body/schema** | Trường nào cần có, kiểu nào hợp lệ, số lượng/đơn vị/ngữ nghĩa ra sao? |
| **Response** | Thành công dùng 200, 201, 202 hay 204? Có `Location` hoặc body hay không? |
| **Error contract** | Mỗi lỗi có status, mã ổn định, chi tiết và hướng xử lý như thế nào? |
| **Operational contract** | Timeout, rate limit, retry, phân trang, khả năng sẵn sàng? |

Ví dụ một request tạo đơn có chủ đích rõ:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-from-partner-7842

{
  "externalOrderId": "partner-7842",
  "currency": "VND",
  "items": [
    { "sku": "BOOK-01", "quantity": 2, "unitPrice": 125000 }
  ]
}
~~~

Đây là ví dụ **giả định**. Header `Idempotency-Key` và ý nghĩa `unitPrice` chỉ có giá trị khi API công bố chính sách tương ứng. Một số hệ thống biểu diễn giá bằng số nguyên đơn vị nhỏ nhất, một số dùng chuỗi thập phân, một số không chấp nhận giá do client khai báo. Không thể suy ra các quy tắc ấy từ tên trường hoặc path.

Response thành công có thể là:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord-982

{
  "id": "ord-982",
  "externalOrderId": "partner-7842",
  "status": "PENDING",
  "createdAt": "2026-11-27T08:30:00Z"
}
~~~

**201 Created** nói rằng tài nguyên đã được tạo; `Location` chỉ vị trí của tài nguyên mới. Nhưng trường `status: "PENDING"` chỉ là **trạng thái nghiệp vụ** của đơn hàng: nó có thể vẫn cần duyệt hoặc thanh toán. Giao thức thành công không đồng nghĩa mọi bước của quy trình kinh doanh đã hoàn tất.

### 3.2. “HTTP API nào cũng là REST”

HTTP là nền tảng truyền tải request và response; REST là phong cách kiến trúc có các ràng buộc riêng. Một hệ thống gọi `POST /rpc/calculateShipping` vẫn có thể là API HTTP hữu ích dù không tổ chức thao tác theo tài nguyên REST. Tương tự, GraphQL thường dùng HTTP nhưng có mô hình truy vấn và xử lý lỗi riêng.

Điều thiết thực là **xác định và tài liệu hóa phong cách giao tiếp đang được dùng**. Không nên mặc định rằng mọi HTTP API tuân theo cùng một quy ước đặt tên hoặc hành vi như một REST API lý tưởng. Một giao thức nhất quán, dễ hiểu và phù hợp nhu cầu tích hợp quan trọng hơn việc gắn nhãn tùy tiện.

### 3.3. “Method chỉ là cách truyền dữ liệu”

Phương thức HTTP mang ngữ nghĩa mà client, proxy và cơ chế retry có thể dựa vào:

| Method | Ngữ nghĩa thường dùng | Đặc tính quan trọng |
| --- | --- | --- |
| `GET` | Đọc biểu diễn của tài nguyên | **Safe** theo ngữ nghĩa HTTP: client không yêu cầu thay đổi trạng thái |
| `POST` | Gửi dữ liệu cho tài nguyên xử lý; thường tạo mới hoặc kích hoạt thao tác | **Không mặc nhiên idempotent** |
| `PUT` | Tạo hoặc thay thế biểu diễn của tài nguyên đích | **Idempotent** theo hiệu ứng được yêu cầu |
| `PATCH` | Áp dụng thay đổi một phần | **Không mặc nhiên idempotent**; phụ thuộc cách định nghĩa patch |
| `DELETE` | Yêu cầu xóa liên kết/tài nguyên | **Idempotent** về hiệu ứng được yêu cầu |

**Idempotent** nghĩa là thực hiện cùng một yêu cầu nhiều lần có cùng **hiệu ứng dự kiến trên server** như một lần, không có nghĩa status/body của mọi response phải giống hệt nhau. Chẳng hạn, lần `DELETE` đầu có thể trả 204, lần sau trả 404, nhưng tài nguyên vẫn ở trạng thái không tồn tại. Còn `GET` có thể tạo log, số liệu thống kê mà vẫn giữ đặc tính safe vì các tác động đó không phải mục đích của client.

Vì vậy, không nên dùng `GET /transfer-money?amount=1000` để tạo giao dịch. Việc gửi một request dễ bị cache, prefetch hoặc retry tự động có thể gây ra tác dụng phụ ngoài ý muốn.

## 4. Ngộ nhận về JSON: cú pháp không phải ngữ nghĩa

### 4.1. “Có body JSON hợp lệ là request hợp lệ”

Hai tài liệu JSON dưới đây đều đúng cú pháp:

~~~json
{ "quantity": 2, "currency": "VND" }
~~~

~~~json
{ "quantity": -2, "currency": 17 }
~~~

Nhưng body thứ hai có thể sai hợp đồng vì `quantity` không được âm và `currency` phải là mã tiền tệ dạng chuỗi. Để quyết định, bên cung cấp phải định nghĩa **schema** và **ràng buộc miền nghiệp vụ**:

- Trường **bắt buộc** hay **tùy chọn**? Vắng trường khác với trường có `null` hay không?
- Kiểu `number` có cho phép số thập phân không? Dùng đơn vị nào? Giới hạn min/max?
- Ngày giờ dùng `date` hay `date-time`? Có múi giờ hay luôn UTC?
- `status` là tập giá trị cố định nào? Client nên ứng xử thế nào với giá trị chưa biết?
- Dữ liệu đầu vào có những quan hệ chéo nào, ví dụ `startDate <= endDate`?
- Có cho phép trường chưa biết hay không? Cách xử lý trường không được hỗ trợ?

Trong tích hợp tài chính, mơ hồ đơn vị `price` giữa “đồng” và “nghìn đồng” có thể nghiêm trọng hơn lỗi parse JSON. Một hợp đồng tốt mô tả **đơn vị, độ chính xác và quy tắc làm tròn**, không chỉ tên field.

### 4.2. “Chỉ cần thống nhất tên trường”

Xét trường `customerId`: cùng kiểu `string` nhưng có thể là ID nội bộ, ID đối tác hoặc mã hiển thị. Client gửi nhầm loại ID vẫn vượt qua kiểm tra cú pháp nhưng dẫn đến tìm sai khách hàng. Vì vậy API cần diễn giải **nguồn gốc, phạm vi và tính duy nhất** của định danh.

Một lỗi thiết kế khác là dùng `status: "1"` mà không định nghĩa `1` nghĩa là đã tạo, đang xử lý hay đã hoàn tất. Giá trị phải có ngữ nghĩa công bố để client xử lý an toàn. Hợp đồng dữ liệu còn cần giải thích trường nào có thể thay đổi, trường nào do server quyết định và ràng buộc về tính nhất quán sau khi ghi.

## 5. Ngộ nhận về response và lỗi

### 5.1. “Mọi thành công đều là 200, mọi lỗi đều là 500”

HTTP status giúp các thành phần giao tiếp hiểu kết quả trước khi đọc body:

| Status | Ví dụ điển hình | Hiểu đúng |
| --- | --- | --- |
| **200 OK** | Đọc thông tin hoặc xử lý xong và có biểu diễn trả về | Request thành công theo ý nghĩa operation |
| **201 Created** | Tạo tài nguyên mới | Thao tác tạo tài nguyên thành công |
| **202 Accepted** | Job được tiếp nhận để xử lý sau | Chưa bảo đảm công việc nền đã hoàn tất |
| **204 No Content** | Xóa hoặc cập nhật thành công mà không cần body | Không có response body để parse |
| **400 Bad Request** | JSON không đọc được hoặc request sai định dạng đã quy định | Client cần sửa request |
| **401 Unauthorized** | Thiếu hoặc không hợp lệ thông tin xác thực | Cần xác thực theo cơ chế được cấp |
| **403 Forbidden** | Đã xác thực nhưng không có quyền thao tác | Cần quyền phù hợp; không chỉ làm mới token |
| **404 Not Found** | Không tìm thấy tài nguyên hoặc ẩn sự tồn tại vì bảo mật | Kiểm tra ID, quyền và trạng thái tài nguyên |
| **409 Conflict** | Trạng thái hiện hành xung đột với thao tác | Đọc lại trạng thái, điều chỉnh luồng |
| **422 Unprocessable Content** | Dữ liệu đúng cú pháp nhưng không hợp lệ về ngữ nghĩa | Sửa giá trị/điều kiện nghiệp vụ |
| **429 Too Many Requests** | Vượt giới hạn tốc độ | Giảm tốc; theo `Retry-After` nếu có |
| **503 Service Unavailable** | Dịch vụ tạm thời quá tải/không sẵn sàng | Có thể thử lại một cách an toàn và có giới hạn |

Không có quy tắc “mỗi nhóm lỗi chỉ có một mã HTTP duy nhất”. Ví dụ, với validation, một API có thể dùng 400 cho mọi request không hợp lệ hoặc dùng 422 cho nội dung có cú pháp hợp lệ nhưng vi phạm ngữ nghĩa; cần **công bố ranh giới và duy trì nhất quán**.

### 5.2. “Trả chuỗi thông báo là đủ để xử lý lỗi”

Con người cần thông điệp dễ hiểu nhưng chương trình cần dữ liệu **có cấu trúc, ổn định**. Một cách thông dụng là dùng **Problem Details** theo RFC 9457:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-3f89

{
  "type": "https://api.example.com/problems/invalid-order-input",
  "title": "Invalid order input",
  "status": 422,
  "detail": "Số lượng sản phẩm phải lớn hơn 0.",
  "code": "INVALID_ORDER_INPUT",
  "requestId": "req-3f89",
  "errors": [
    {
      "pointer": "/items/0/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Số lượng phải lớn hơn 0."
    }
  ]
}
~~~

Trong ví dụ, `type`, `title`, `status`, `detail` là các thành viên được RFC 9457 định nghĩa. `code`, `requestId`, `errors` là **trường mở rộng do API này quy định**. `pointer` là đường dẫn kiểu JSON Pointer đến vị trí sai trong request body.

Client có thể dựa vào `status` và `code` để quyết định xử lý, rồi hiển thị `detail` hay `message`. Không nên phân nhánh bằng câu chữ cụ thể như `detail == "Số lượng sản phẩm phải lớn hơn 0."`, bởi thông điệp có thể được viết lại hoặc dịch sang ngôn ngữ khác.

**Lưu ý:** `status` trong body phải thống nhất với status thực tế trên response. Không trả `200 OK` kèm `"code": "INVALID_ORDER_INPUT"` rồi yêu cầu client tự suy ra lỗi, vì gateway và công cụ giám sát sẽ nhìn nhận sai kết quả.

### 5.3. “HTTP 202 nghĩa là nghiệp vụ đã thành công”

Đối với tác vụ lâu như xuất báo cáo, một API có thể nhận request rồi đưa vào hàng đợi:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/job-507

{
  "jobId": "job-507",
  "status": "QUEUED",
  "statusUrl": "/v1/jobs/job-507"
}
~~~

Hợp đồng cần nói rõ **cách lấy trạng thái**, trạng thái cuối nào là thành công/thất bại, thời hạn lưu kết quả và điều gì xảy ra nếu job bị hủy. Nếu không, client có thể nhầm “đã được nhận” thành “đã xử lý xong”.

## 6. Ngộ nhận về bảo mật: HTTPS chỉ là một lớp

HTTPS bảo vệ tính bí mật và toàn vẹn dữ liệu trên đường truyền trong điều kiện cấu hình đúng. Nó không tự trả lời câu hỏi **ai đang gọi API** và **người đó được làm gì**.

Một hệ thống tích hợp cần xem xét:

1. **Authentication:** nhận diện bên gọi bằng cơ chế đã thỏa thuận như OAuth 2.0, bearer token hoặc API key.
2. **Authorization:** kiểm tra quyền đối với **đúng tài nguyên, hành động và tenant**; có token hợp lệ chưa đủ để sửa đơn hàng của tổ chức khác.
3. **Secrets và log:** không ghi token, API key, mật khẩu hoặc dữ liệu cá nhân nhạy cảm vào URL, log và thông báo lỗi.
4. **Input validation:** không tin dữ liệu client; kiểm tra cả schema lẫn quy tắc nghiệp vụ và bảo vệ truy cập dữ liệu.
5. **Abuse control:** giới hạn lưu lượng, kích thước request, phạm vi truy cập và quyền tối thiểu để giảm rủi ro bị lạm dụng.

Ví dụ, `GET /v1/orders/ord-982` có thể dùng HTTPS và token hợp lệ, nhưng server vẫn phải xác minh đơn `ord-982` thuộc phạm vi bên gọi được phép đọc. Nếu chỉ kiểm tra token mà bỏ qua quyền trên từng đối tượng, API có thể để lộ dữ liệu qua việc thay ID trong URL.

Không nên coi trạng thái 401 và 403 là tương đương: **401** liên quan đến thông tin xác thực không hợp lệ hoặc còn thiếu, còn **403** thường là đã xác thực nhưng thiếu quyền. Trong một số trường hợp, trả **404** thay cho 403 là lựa chọn bảo mật để che giấu việc tài nguyên tồn tại.

## 7. Ngộ nhận về timeout, retry và độ tin cậy

### 7.1. “Không nhận response nghĩa là server chưa xử lý”

Một kịch bản thường gặp:

~~~text
Client                    API                    Database
  |                        |                         |
  |---- POST /orders ----->|                         |
  |                        |---- INSERT order ------>|
  |                        |<--- COMMIT thành công ---|
  |      kết nối đứt       |                         |
  X<--- 201 Created -------|                         |
  |                        |                         |
  |--- retry POST -------> |   Có thể tạo đơn thứ hai |
~~~

Client không nhận được response nên **không biết chắc** request trước đã thành công hay chưa. Nếu ngay lập tức gửi lại một `POST` không có bảo vệ, hệ thống có thể ghi trùng đơn hàng hoặc thanh toán hai lần.

Cần thiết kế một hoặc nhiều cơ chế phù hợp:

- **Idempotency key:** client gửi khóa duy nhất cho một ý định tạo giao dịch; server ghi nhận và xử lý retry theo chính sách đã công bố. Đây là cơ chế **phải được API hỗ trợ và mô tả cụ thể**, không thể chỉ tự thêm header mà kỳ vọng có tác dụng.
- **Định danh nghiệp vụ do bên gọi cung cấp:** ví dụ `externalOrderId` có ràng buộc duy nhất theo đối tác, giúp tra cứu và phát hiện giao dịch đã tạo.
- **API tra cứu trạng thái:** sau timeout, client dùng mã yêu cầu hoặc mã nghiệp vụ để xác định kết quả trước khi thử lại.
- **Retry có giới hạn:** dùng timeout phù hợp, exponential backoff có jitter, giới hạn số lần gọi và thời gian chờ tổng.

Một số thao tác có thể thất bại tạm thời (503, 429), nhưng **retry vẫn phải xét tác dụng phụ của request**. Với `GET`, retry thường ít rủi ro hơn; với `POST` tạo giao dịch, cần cơ chế chống trùng trước.

### 7.2. “API chạy nhanh một lần là đủ”

API tích hợp vận hành dưới tải thực, qua mạng và nhiều thành phần phụ thuộc. Hợp đồng và tài liệu cần giúp client dự đoán:

- **Pagination:** giới hạn kích thước trang, quy tắc `cursor` hoặc `page`, thứ tự sắp xếp và khả năng dữ liệu đổi giữa các lần đọc.
- **Rate limit:** khi vượt giới hạn trả 429, có thể kèm `Retry-After`, tránh client tự gọi dồn dập.
- **Timeout:** phía client và server cần đặt giới hạn phù hợp mục tiêu nghiệp vụ; tác vụ dài nên cân nhắc mô hình bất đồng bộ.
- **Caching/conditional requests:** với dữ liệu phù hợp, có thể sử dụng `ETag`, `If-None-Match` để giảm lưu lượng; phải xác định khả năng cache và giới hạn dữ liệu nhạy cảm.
- **Observability:** mã `requestId` hoặc `traceId` hỗ trợ đối chiếu log và tracing; metric nên phân biệt 4xx do tích hợp sai với 5xx do hệ thống.

Không nhất thiết đưa mọi chỉ số hiệu năng thành cam kết công khai. Nhưng những giới hạn ảnh hưởng cách client **thực hiện request và phục hồi sau lỗi** phải được mô tả đủ rõ; các mục tiêu như độ trễ hoặc mức sẵn sàng chỉ là cam kết khi có thỏa thuận cụ thể.

## 8. Ngộ nhận về phiên bản và khả năng tương thích

### 8.1. “Đổi API mà giữ URL cũ thì không ai biết”

Một thay đổi có thể phá vỡ client ngay cả khi route và schema còn nguyên:

- Trước đây `amount` tính bằng VND, sau đó mặc nhiên tính bằng nghìn VND.
- Trước đây `status` chỉ có `PENDING` và `DONE`, giờ thêm `REVIEW` nhưng client dùng `switch` không có nhánh dự phòng.
- Trước đây cập nhật đơn trả 200, giờ trả 202 khiến client tưởng đã cập nhật xong.
- Trước đây một trường có thể vắng mặt, giờ server yêu cầu bắt buộc.
- Trước đây phân trang có thứ tự ổn định, giờ đổi mặc định làm client bỏ sót hoặc xử lý trùng phần tử.

Đó là **thay đổi hành vi của hợp đồng**, không đơn thuần là khác biệt về JSON.

### 8.2. “Thêm trường luôn tương thích ngược”

Bổ sung một trường response không bắt buộc **thường** an toàn cho client có khả năng bỏ qua trường lạ. Nhưng client dùng parser nghiêm ngặt có thể từ chối. Thêm trường vào request rồi bắt client cũ luôn gửi nó là breaking change. Thêm giá trị enum cũng có thể làm client cũ lỗi nếu chương trình giả định tập giá trị là đóng.

Vì vậy cần xác định rõ khả năng mở rộng trong hợp đồng:

| Thay đổi | Tác động thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| Thêm trường response tùy chọn | Thường ít rủi ro | Client cũ có bỏ qua field lạ không? |
| Đổi tên hoặc xóa trường | Rủi ro cao | Có client đang đọc trường đó không? |
| Đổi kiểu/đơn vị/ngữ nghĩa trường | Rủi ro cao | Dữ liệu có bị diễn giải sai âm thầm không? |
| Thêm giá trị enum | Có thể phá vỡ client | Client có hành vi mặc định khi gặp giá trị mới không? |
| Thêm endpoint mới | Thường ít rủi ro | Có thay đổi giới hạn chung hoặc quyền không? |
| Đổi HTTP status hoặc error code | Có thể phá vỡ nhánh xử lý lỗi | Logic retry, auth, validation của client có phụ thuộc không? |

Versioning qua URL (`/v1`, `/v2`), header hoặc cơ chế khác là lựa chọn kiến trúc. **Có số phiên bản không đồng nghĩa mọi thay đổi trong phiên bản đều an toàn**. Đội API cần ghi rõ chính sách tương thích, thông báo thay đổi và thời gian chuyển đổi nếu có breaking change.

### 8.3. “Tài liệu API không quan trọng khi code đã chạy”

Đối tác thường tích hợp mà không có quyền xem source code của server. Vì vậy hợp đồng cần được mô tả thành tài liệu có thể chia sẻ và kiểm tra, ví dụ **OpenAPI**:

~~~yaml
openapi: 3.1.0
info:
  title: Order Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      responses:
        "201":
          description: Đã tạo đơn hàng
        "422":
          description: Dữ liệu đơn hàng không hợp lệ
        "409":
          description: Xung đột định danh hoặc trạng thái đơn hàng
        "503":
          description: Dịch vụ tạm thời không sẵn sàng
~~~

Đây chỉ là **đoạn minh họa**; một bản hợp đồng hoàn chỉnh còn phải mô tả request body/schema, security scheme, response body, headers, lỗi và ví dụ. OpenAPI hữu ích khi tài liệu phù hợp **hành vi triển khai thực tế**. Kiểm thử hợp đồng (contract test) giúp phát hiện trường hợp server trả 500 thay vì 409 hoặc thay đổi cấu trúc JSON mà đối tác đang sử dụng.

## 9. Tình huống: tích hợp tạo đơn hàng giữa hai công ty

Giả sử **hệ thống bán hàng của đối tác A** gửi yêu cầu sang **dịch vụ đơn hàng của hệ thống B**. Nhóm A nhận địa chỉ `POST /v1/orders` và được yêu cầu tích hợp trong một tuần.

Nếu chỉ có đường dẫn, nhóm A phải tự đoán các câu hỏi: giá trị tiền tính bằng đơn vị nào, `externalOrderId` có duy nhất không, token có cần quyền `orders:create` không, khi quá tải có được gọi lại không, khi response timeout làm sao tra đơn đã tạo, khi trả 202 có nghĩa đơn đã được chấp nhận hay đang chờ xử lý?

Một **bản hợp đồng tối thiểu có thể thực thi** cần làm rõ:

| Khía cạnh | Quyết định minh họa cho API tạo đơn |
| --- | --- |
| Endpoint | `POST /v1/orders` |
| Xác thực và quyền | Bearer token hợp lệ; cần quyền `orders:create` trong đúng tenant |
| Request | JSON theo schema công bố; `externalOrderId`, `currency`, `items`; số lượng là số nguyên dương |
| Đơn vị tiền | `unitPrice` dùng số nguyên VND trong ví dụ; server kiểm tra đơn vị và giá hợp lệ |
| Thành công | `201 Created` với `id`, `status` và `Location`; `status` phản ánh bước nghiệp vụ tiếp theo |
| Xử lý lỗi | 400 cho lỗi cú pháp, 401/403 cho auth, 409 cho trùng/xung đột, 422 cho dữ liệu sai, 429/503 cho giới hạn hoặc gián đoạn |
| Thử lại | Client cung cấp `Idempotency-Key`; server định nghĩa phạm vi khóa, thời hạn lưu, hành vi khi payload khác nhau |
| Tra cứu | `GET /v1/orders/{id}` hoặc tra bằng `externalOrderId` theo quyền truy cập để kiểm tra kết quả |
| Vận hành | Phân trang đối với endpoint danh sách, header `X-Request-Id`, mô tả rate limit và timeout |
| Tương thích | Thông báo trước thay đổi phá vỡ schema/ngữ nghĩa; có ví dụ và kiểm thử hợp đồng |

Đây là **các quyết định thiết kế ví dụ**, không phải quy định mặc định cho mọi API đơn hàng. Có hệ thống không cho client gửi giá, dùng API key hoặc chọn xử lý bất đồng bộ. Chính nhu cầu nghiệp vụ và rủi ro tích hợp quyết định hợp đồng phù hợp.

### Tự đánh giá ba tình huống

**Tình huống 1:** Client gửi `POST /v1/orders` hợp lệ. Server ghi đơn thành công nhưng kết nối đứt trước khi trả 201. Client có nên gửi lại ngay với một request mới không?

**Trả lời:** Không thể mặc định gửi lại an toàn. Cần dùng chính sách idempotency đã công bố, hoặc tra cứu đơn theo định danh đã biết để tránh trùng.

**Tình huống 2:** Server thêm `status: "UNDER_REVIEW"` vào tập trạng thái trả về, trong khi client chỉ biết `PENDING` và `DONE`. Đây có phải thay đổi vô hại vì kiểu dữ liệu vẫn là chuỗi?

**Trả lời:** Không chắc. Client có thể bị lỗi hoặc hiển thị sai nếu không xử lý giá trị lạ. Hợp đồng cần nói rõ enum có mở rộng được hay không và hành vi dự phòng của client.

**Tình huống 3:** API có HTTPS và xác thực token, nhưng người dùng đổi `/orders/123` thành `/orders/124` để đọc đơn của một tổ chức khác. Kiểm tra token thành công đã đủ chưa?

**Trả lời:** Chưa. Server cần kiểm tra **quyền truy cập tới đúng tài nguyên** và tổ chức ở mỗi request; HTTPS và token chỉ giải quyết một phần của bảo mật.

## 10. Checklist trước khi công bố một API

Khi đánh giá một API mới, hãy đặt những câu hỏi sau:

1. **Tài nguyên và thao tác:** phương thức HTTP và đường dẫn có phản ánh hành vi thực tế không? Có nêu rõ side effect không?
2. **Đầu vào:** schema, trường bắt buộc, `null`, kiểu dữ liệu, đơn vị, giới hạn và quy tắc validation có rõ không?
3. **Đầu ra:** các status thành công, response body, xử lý bất đồng bộ và tính nhất quán dữ liệu đã được mô tả chưa?
4. **Lỗi:** mỗi trường hợp quan trọng có HTTP status, mã lỗi ổn định và hướng khắc phục chưa?
5. **Bảo mật:** xác thực, phân quyền trên từng tài nguyên/tenant, quyền tối thiểu và dữ liệu nhạy cảm đã được cân nhắc chưa?
6. **Độ tin cậy:** client biết xử lý timeout, retry và tránh giao dịch trùng theo chính sách API chưa?
7. **Hiệu năng:** pagination, rate limit, caching hoặc giới hạn payload có được mô tả nơi cần thiết chưa?
8. **Vận hành:** request ID, log/tracing và cách phối hợp điều tra lỗi đã đủ rõ chưa?
9. **Tiến hóa:** cơ chế phiên bản, chính sách tương thích và thông báo thay đổi đã được xác định chưa?
10. **Kiểm chứng:** ví dụ, OpenAPI và các kiểm thử hợp đồng có phản ánh đúng hành vi triển khai không?

Nếu một API chỉ có URL và một vài ví dụ `curl`, danh sách này giúp nhận ra **những quyết định chưa được ghi thành hợp đồng**. Khi các quyết định đó được làm rõ, cả bên cung cấp lẫn bên tích hợp đều giảm hiểu nhầm và chi phí thay đổi.

## 11. Ghi nhớ

**URL xác định điểm đến; hợp đồng API xác định cách hai hệ thống phối hợp.** Hợp đồng bao gồm ý nghĩa thao tác, schema, mã trạng thái, lỗi, xác thực, phân quyền, retry, giới hạn vận hành và cách giữ tương thích khi nâng cấp. Càng nhiều hệ thống phụ thuộc một API, các chi tiết này càng cần **rõ ràng, ổn định và có thể kiểm tra**. Thiết kế tốt giúp client không chỉ gọi API thành công trong trường hợp lý tưởng, mà còn xử lý đúng khi dữ liệu sai, quyền không đủ, mạng lỗi, hệ thống quá tải hoặc server thay đổi theo thời gian.

**Tài liệu tham khảo:** RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details for HTTP APIs), RFC 6585 (Additional HTTP Status Codes), OpenAPI Specification 3.1.
