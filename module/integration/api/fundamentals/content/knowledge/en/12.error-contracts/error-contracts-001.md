# Phân loại lỗi cú pháp, xác thực, phân quyền, nghiệp vụ và hạ tầng

## Vì sao cần phân loại lỗi trong hợp đồng API?

API là hợp đồng giao tiếp giữa những hệ thống có thể được phát triển, triển khai và vận hành độc lập. Khi request thất bại, bên gọi cần biết **điều gì đã sai, ai có thể khắc phục và có nên gửi lại request hay không**. Chỉ trả một thông báo chung như “Có lỗi xảy ra” khiến client khó quyết định bước tiếp theo, còn việc trả nhầm mã HTTP có thể khiến client thử lại vô ích, che giấu sự cố hoặc xử lý sai dữ liệu.

Trong thiết kế API tích hợp, có năm nhóm lỗi cần nhận diện rõ:

1. **Lỗi cú pháp/cấu trúc request**: client gửi dữ liệu mà API không thể đọc hoặc không đúng định dạng đầu vào đã công bố.
2. **Lỗi xác thực (authentication)**: API chưa xác định được danh tính đáng tin cậy của bên gọi.
3. **Lỗi phân quyền (authorization)**: danh tính đã được xác thực nhưng không được phép thực hiện thao tác.
4. **Lỗi nghiệp vụ**: request có thể hiểu được nhưng vi phạm quy tắc, điều kiện hoặc trạng thái của miền nghiệp vụ.
5. **Lỗi hạ tầng/hệ thống**: API hoặc thành phần phụ thuộc không thể hoàn tất xử lý như đã cam kết.

Năm nhóm này giải thích **nguyên nhân và cách xử lý**; mã HTTP biểu diễn kết quả ở tầng giao thức. Không có quan hệ một-một giữa nhóm lỗi và mã HTTP. Vì vậy, một hợp đồng lỗi tốt cần cả **HTTP status**, **mã lỗi nghiệp vụ ổn định** và **nội dung lỗi có cấu trúc**.

## 1. Bản đồ phân loại nhanh

| Nhóm lỗi | Dấu hiệu nhận biết | HTTP status thường gặp | Phía có thể xử lý | Có nên tự động thử lại? |
| --- | --- | --- | --- | --- |
| Cú pháp/cấu trúc | JSON sai cú pháp, kiểu dữ liệu không đọc được, thiếu cấu trúc bắt buộc | 400; đôi khi 415 hoặc 422 tùy trường hợp | Client sửa request | Không, nếu request giữ nguyên |
| Xác thực | Thiếu, hết hạn hoặc không hợp lệ thông tin xác thực | 401 | Client lấy/cấp lại thông tin xác thực | Chỉ sau khi xác thực được khắc phục |
| Phân quyền | Đã xác thực nhưng thiếu quyền trên tài nguyên/thao tác | 403; đôi khi 404 để ẩn sự tồn tại tài nguyên | Chủ sở hữu quyền/quản trị | Không, nếu quyền không thay đổi |
| Nghiệp vụ | Vi phạm quy tắc, giới hạn miền, trạng thái hoặc xung đột dữ liệu | 409, 422; đôi khi 404, 412 | Client sửa dữ liệu hoặc điều chỉnh quy trình | Chỉ khi điều kiện nghiệp vụ thay đổi |
| Hạ tầng/hệ thống | Lỗi máy chủ, gateway, dịch vụ phụ thuộc, quá tải hoặc timeout | 500, 502, 503, 504 | Phía cung cấp API/hệ thống phụ thuộc | Có điều kiện, cần kiểm soát an toàn thử lại |

**Lưu ý:** 4xx nhìn chung cho biết request cần được thay đổi hoặc cần điều kiện khác để thành công; 5xx cho biết máy chủ không thể xử lý request ở thời điểm đó. Tuy nhiên, **không thể suy ra khả năng thử lại chỉ từ chữ số đầu của status**: 409 có thể hết xung đột sau khi đọc lại trạng thái, còn 500 có thể đã xảy ra sau khi giao dịch được ghi thành công.

## 2. Phân biệt từng loại lỗi

### 2.1. Lỗi cú pháp và cấu trúc request

Nhóm này phát sinh trước khi có thể thực thi ý định nghiệp vụ: body JSON không hợp lệ, cấu trúc envelope không đọc được, tham số bắt buộc vắng mặt hoặc kiểu dữ liệu không đúng định dạng API yêu cầu.

Ví dụ, endpoint nhận đơn hàng yêu cầu body JSON:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json

{"productId": "p-21", "quantity": 2,}
~~~

Dấu phẩy thừa làm JSON không hợp lệ. API nên trả **400 Bad Request** với thông tin đủ để sửa request, thay vì trả 500 hoặc chạy logic tạo đơn hàng. Nếu client gửi XML trong khi endpoint chỉ chấp nhận JSON, **415 Unsupported Media Type** diễn đạt chính xác hơn 400. Nếu phương thức HTTP không được hỗ trợ trên tài nguyên, status liên quan là **405 Method Not Allowed**, thường kèm header **Allow**.

Cần phân biệt ba cấp độ:

- **Không phân tích cú pháp được**: JSON bị hỏng, thường là 400.
- **Đúng JSON nhưng sai cấu trúc giao tiếp**: một thuộc tính bắt buộc thiếu hoặc có kiểu sai; có thể thống nhất dùng 400, hoặc 422 nếu hợp đồng quy định rõ.
- **Đúng cấu trúc nhưng không hợp lệ về nghĩa**: chẳng hạn số lượng âm, thường là 422 trong API có chính sách tách lỗi kiểm tra dữ liệu với lỗi cú pháp.

Điểm quan trọng là **công bố và áp dụng nhất quán** ranh giới giữa 400 và 422. Client không nên phải đoán từ thông báo văn bản.

### 2.2. Lỗi xác thực: “Bạn là ai?”

Xác thực kiểm tra danh tính của bên gọi, ví dụ bằng bearer token, API key hoặc cơ chế đã được thỏa thuận. Một request không mang token, mang token sai chữ ký hoặc token hết hạn thường dẫn đến **401 Unauthorized**. Dù tên status là “Unauthorized”, trong HTTP nó được dùng để chỉ trường hợp **chưa có thông tin xác thực hợp lệ**.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="integration-api"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED",
  "detail": "Cần thông tin xác thực hợp lệ để truy cập API."
}
~~~

Với cơ chế HTTP authentication, response 401 cần có **WWW-Authenticate** để mô tả cách thực hiện authentication challenge. Client có thể lấy token mới qua luồng hợp lệ rồi gửi lại request, nhưng không nên tự lặp vô hạn với cùng token lỗi.

Không đưa token, API key, nội dung credential, lý do kiểm tra chữ ký chi tiết hoặc thông tin nhạy cảm vào body lỗi và log. Nếu đang dùng xác thực do gateway xử lý, gateway và API cần thống nhất format lỗi trả cho client.

### 2.3. Lỗi phân quyền: “Bạn được làm gì?”

Phân quyền diễn ra sau khi danh tính đã được nhận diện. Ví dụ: tài khoản tích hợp được phép đọc hóa đơn nhưng không được hoàn tiền, hoặc được truy cập dữ liệu khách hàng của tổ chức A nhưng không có quyền với tổ chức B.

Trường hợp danh tính hợp lệ nhưng thiếu quyền thường dùng **403 Forbidden**:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/permission-denied",
  "title": "Permission denied",
  "status": 403,
  "code": "PERMISSION_DENIED",
  "detail": "Bên gọi không có quyền thực hiện thao tác này."
}
~~~

Khi sự tồn tại của tài nguyên là thông tin nhạy cảm, API có thể trả **404 Not Found** thay cho 403 để tránh xác nhận rằng tài nguyên ấy tồn tại. Quy tắc ẩn tài nguyên này phải nhất quán với mô hình bảo mật; không tiết lộ quyền, định danh khách hàng hoặc dữ liệu xuyên tenant qua thông báo lỗi.

Không dùng 401 cho trường hợp token hợp lệ nhưng thiếu quyền, vì client có thể hiểu nhầm và liên tục làm mới token. Không dùng 403 để biểu thị một quy tắc nghiệp vụ thông thường như “đơn hàng đã giao, không thể hủy”; đó là xung đột trạng thái nghiệp vụ.

### 2.4. Lỗi nghiệp vụ: “Yêu cầu có hợp lệ trong trạng thái hiện tại?”

Ở nhóm này, API đã hiểu request và có đủ điều kiện truy cập, nhưng yêu cầu không thỏa một quy tắc của miền nghiệp vụ. Một số tình huống:

- **422 Unprocessable Content**: dữ liệu được truyền đúng cú pháp nhưng giá trị vi phạm ràng buộc ngữ nghĩa, ví dụ số lượng phải lớn hơn 0 hoặc ngày kết thúc phải sau ngày bắt đầu.
- **409 Conflict**: thao tác xung đột với trạng thái hiện hành, ví dụ đơn hàng đã thanh toán không được sửa đơn giá, hoặc tài nguyên đã bị cập nhật bởi phiên khác.
- **412 Precondition Failed**: điều kiện HTTP như **If-Match** không còn đúng, thường gặp khi dùng ETag để chống cập nhật đè.
- **404 Not Found**: đối tượng được tham chiếu không tồn tại hoặc không thể được tiết lộ cho bên gọi.

Ví dụ, client cố hủy đơn hàng đã bàn giao cho đơn vị vận chuyển:

~~~http
POST /v1/orders/ord-123/cancel HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-Id: req-7b2e

{
  "type": "https://api.example.com/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "Đơn hàng đã bàn giao vận chuyển nên không thể hủy.",
  "instance": "/errors/occurrences/req-7b2e",
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "traceId": "req-7b2e",
  "retryable": false
}
~~~

Phần sau dòng trống đầu tiên trong ví dụ là response minh họa cho request phía trước. **409 không có nghĩa là hệ thống bị lỗi**; API đã kiểm tra và từ chối đúng theo quy tắc. Client nên cập nhật trạng thái hiển thị, yêu cầu người dùng chọn hành động khác hoặc tải lại đơn hàng trước khi quyết định.

Lỗi nghiệp vụ cần mô tả **điều kiện bị vi phạm** và, khi an toàn, **hành động khắc phục**. Các mã như **ORDER_CANNOT_BE_CANCELLED** phải có ngữ nghĩa ổn định; không nên sử dụng câu **detail** tiếng Việt để viết nhánh xử lý tự động vì câu chữ có thể thay đổi theo ngôn ngữ hoặc phiên bản.

### 2.5. Lỗi hạ tầng và hệ thống: “Dịch vụ có xử lý được không?”

Nhóm này bao gồm lỗi lập trình chưa được xử lý, cơ sở dữ liệu không sẵn sàng, dịch vụ phía sau bị gián đoạn, gateway nhận phản hồi không hợp lệ, hệ thống quá tải hoặc quá hạn chờ.

| HTTP status | Khi nào phù hợp | Hàm ý đối với client |
| --- | --- | --- |
| **500 Internal Server Error** | Máy chủ gặp tình huống bất ngờ, không có status cụ thể hơn | Ghi nhận mã truy vết; có thể thử lại có kiểm soát nếu thao tác an toàn |
| **502 Bad Gateway** | Gateway/proxy nhận phản hồi không hợp lệ từ upstream | Có thể là sự cố phụ thuộc; tránh thử lại dồn dập |
| **503 Service Unavailable** | Dịch vụ tạm quá tải, bảo trì hoặc chưa sẵn sàng | Có thể thử lại sau thời gian được gợi ý |
| **504 Gateway Timeout** | Gateway/proxy không nhận phản hồi upstream kịp thời | Chưa biết chắc thao tác upstream có hoàn tất hay chưa |

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-8a10

{
  "type": "https://api.example.com/problems/service-temporarily-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "detail": "Dịch vụ tạm thời chưa thể xử lý yêu cầu.",
  "traceId": "req-8a10",
  "retryable": true
}
~~~

Header **Retry-After: 30** gợi ý chờ 30 giây; client vẫn cần giới hạn số lần thử, áp dụng exponential backoff kèm jitter và kiểm soát tổng thời gian chờ. Đặc biệt với thao tác ghi như thanh toán hoặc tạo đơn, **timeout hoặc mất kết nối không chứng minh request chưa được xử lý**. Dùng **Idempotency-Key**, thao tác có tính idempotent hoặc API tra cứu kết quả trước khi thử lại để tránh giao dịch trùng.

**429 Too Many Requests** nên được nhận diện riêng là lỗi vượt hạn mức/tốc độ gọi API. Đây là giới hạn trong hợp đồng sử dụng hoặc bảo vệ hệ thống, không đồng nghĩa với 503; client cần giảm tốc độ và tôn trọng **Retry-After** nếu có. Cũng cần phân biệt **408 Request Timeout** (máy chủ hết thời gian chờ request từ client) với **504 Gateway Timeout** (gateway hết thời gian chờ upstream).

## 3. Thiết kế một cấu trúc lỗi nhất quán

Một response lỗi hữu ích cần giải quyết hai nhu cầu: **máy** phải đọc được quy tắc xử lý ổn định, còn **người** cần hiểu vấn đề. Chuẩn **RFC 9457 – Problem Details for HTTP APIs** cung cấp định dạng **application/problem+json** làm điểm khởi đầu.

| Trường | Vai trò trong hợp đồng |
| --- | --- |
| **type** | URI định danh loại vấn đề; nên có trang tài liệu mô tả ngữ nghĩa và hướng xử lý |
| **title** | Tên ngắn, hướng đến người đọc, thường ổn định theo loại lỗi |
| **status** | Mã HTTP dưới dạng số; khi có phải khớp status thực của response |
| **detail** | Giải thích cho lần xảy ra cụ thể; có thể được dịch, không dùng làm khóa xử lý |
| **instance** | URI nhận diện lần xảy ra cụ thể (nếu có thể cung cấp) |
| **code** *(extension)* | Mã lỗi nội bộ theo hợp đồng, ví dụ **INVALID_QUANTITY**, ổn định cho client |
| **traceId** *(extension)* | Mã liên kết request với log/tracing phía máy chủ |
| **errors** *(extension)* | Danh sách lỗi từng trường nếu request có nhiều vi phạm |
| **retryable** *(extension)* | Gợi ý bổ sung; không thay thế quy tắc thử lại an toàn theo HTTP và nghiệp vụ |

Các trường mở rộng như **code**, **traceId**, **errors** không phải thành viên chuẩn bắt buộc của RFC 9457; đội phát triển API cần ghi rõ tên, kiểu, phạm vi giá trị và cách client diễn giải chúng. Nếu chưa có loại lỗi chuyên biệt, RFC cho phép dùng **about:blank** làm type mặc định, nhưng API tích hợp nên định danh rõ những lỗi mà client cần xử lý riêng.

Ví dụ lỗi một số trường đầu vào:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-order-input",
  "title": "Invalid order input",
  "status": 422,
  "detail": "Dữ liệu đơn hàng không thỏa điều kiện.",
  "code": "INVALID_ORDER_INPUT",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "MUST_BE_POSITIVE",
      "message": "Số lượng phải lớn hơn 0."
    },
    {
      "pointer": "/deliveryDate",
      "code": "INVALID_DELIVERY_DATE",
      "message": "Ngày giao hàng không thể ở trong quá khứ."
    }
  ]
}
~~~

Ở đây **pointer** dùng cách biểu diễn đường dẫn trường theo JSON Pointer; đó là lựa chọn thiết kế của API, cần được tài liệu hóa. Có thể trả nhiều lỗi trường trong một response giúp client hiển thị form hiệu quả hơn, nhưng không tiết lộ dữ liệu không thuộc quyền truy cập của bên gọi.

Khi thiết kế error contract, nên thống nhất:

- **HTTP status** để client/gateway/cache/giám sát hiểu lớp kết quả.
- **type/code** để client phân nhánh xử lý theo hợp đồng ổn định.
- **detail/errors** để người dùng biết phải sửa phần nào.
- **traceId** để vận hành truy vết sự cố mà không lộ stack trace, truy vấn cơ sở dữ liệu, bí mật và thông tin cá nhân.
- **Header giao thức** như **WWW-Authenticate** cho 401, **Retry-After** cho 429/503 và **Allow** cho 405 khi áp dụng.

Không trả **200 OK** chỉ vì HTTP request đến được máy chủ rồi nhét lỗi vào thuộc tính **success: false**. Cách đó làm mất ngữ nghĩa HTTP và khiến bộ giám sát hoặc client chung nhận nhầm thất bại thành thành công. Cũng không nên gộp mọi lỗi vào 400 hoặc 500 vì mất thông tin quyết định cách khắc phục.

## 4. Quy trình xác định nhóm lỗi và phản hồi

Khi một request thất bại, có thể lần theo thứ tự kiểm tra sau. Đây là cách tư duy thiết kế; thứ tự kiểm tra thực tế có thể thay đổi để phù hợp bảo mật và kiến trúc gateway.

~~~text
Request đến API
  |
  +-- Không đọc được cú pháp/định dạng? ----> 400 / 415 / mã 4xx phù hợp
  |
  +-- Thiếu hoặc sai xác thực? -------------> 401 (+ WWW-Authenticate)
  |
  +-- Không có quyền? ---------------------> 403 (hoặc 404 để ẩn tài nguyên)
  |
  +-- Vi phạm điều kiện nghiệp vụ? --------> 422 / 409 / 412 / 404 tùy nguyên nhân
  |
  +-- Không hoàn tất vì lỗi hệ thống? -----> 500 / 502 / 503 / 504 tùy tầng phát sinh
  |
  +-- Thành công --------------------------> 2xx / 3xx phù hợp hợp đồng
~~~

Không phải mọi request đều đi qua tất cả các bước. Chẳng hạn API có thể xác thực trước khi phân tích body để tránh lộ thông tin không cần thiết. Quan trọng là **cùng một nguyên nhân được ánh xạ ổn định**, có tài liệu và có ví dụ kiểm thử.

### Tình huống xuyên suốt: hệ thống bán hàng gọi API đơn hàng

Giả sử đối tác gửi **POST /v1/orders**:

| Tình huống | Phân loại | Phản hồi đề xuất | Hành động đúng của bên gọi |
| --- | --- | --- | --- |
| Body JSON hỏng | Cú pháp | 400 + **MALFORMED_JSON** | Sửa JSON; không lặp request cũ |
| Bearer token hết hạn | Xác thực | 401 + **INVALID_TOKEN** | Xin token mới theo cơ chế được cấp |
| Token hợp lệ nhưng không có quyền tạo đơn | Phân quyền | 403 + **PERMISSION_DENIED** | Kiểm tra quyền được cấp |
| Số lượng đặt hàng bằng 0 | Dữ liệu/nghiệp vụ | 422 + **INVALID_QUANTITY** | Thay giá trị đầu vào |
| Đơn đã tồn tại với định danh nghiệp vụ không được trùng | Xung đột nghiệp vụ | 409 + **ORDER_ALREADY_EXISTS** | Kiểm tra đơn hiện có và quy tắc tạo lại |
| Dịch vụ kho tạm dừng | Hạ tầng/phụ thuộc | 503 + **INVENTORY_SERVICE_UNAVAILABLE** | Chờ và thử lại an toàn; dùng khóa idempotency nếu cần |

Điểm dễ sai là coi “không tạo được đơn” luôn là lỗi 500. Trong thực tế, **đơn trùng** và **thiếu tồn kho** có thể là kết quả nghiệp vụ hợp lệ; trong khi **không kết nối được dịch vụ kho** là lỗi hệ thống. Cùng một thao tác thất bại nhưng hợp đồng phải giúp client đưa ra hành động khác nhau.

## 5. Tác động đến bảo mật, độ tin cậy, hiệu năng và tương thích

**Bảo mật.** Luôn phân tách 401 và 403, quyết định rõ khi nào dùng 404 để che sự tồn tại tài nguyên. Không trả stack trace, tên bảng, địa chỉ nội bộ, token hoặc dữ liệu của tenant khác. Ghi log chi tiết ở máy chủ bằng traceId, còn response chỉ cung cấp thông tin an toàn cho bên gọi.

**Độ tin cậy.** Quyết định retry theo cả status, loại lỗi và tính idempotent của thao tác. Với GET, retry thường ít rủi ro hơn so với POST tạo giao dịch. Với POST, thiết kế **Idempotency-Key** và cơ chế tra cứu kết quả khi kết nối bị ngắt. Đặt timeout, giới hạn retry, backoff và jitter để không khuếch đại sự cố 503 thành làn sóng request mới.

**Hiệu năng/vận hành.** Ghi nhận tỷ lệ 4xx/5xx theo **code**, route và đối tác ở mức tổng hợp; phân biệt 422 do tích hợp sai schema với 503 do dịch vụ phụ thuộc. Theo dõi độ trễ, tần suất timeout và 429 để điều chỉnh giới hạn hoặc phát hiện sự cố. Tránh log toàn bộ payload nhạy cảm chỉ để điều tra lỗi.

**Phiên bản và khả năng tương thích.** Client nên xử lý trước theo nhóm HTTP status rồi xử lý các **code** mà nó biết; khi gặp mã mới, có hành vi dự phòng an toàn. Phía cung cấp nên giữ ổn định ngữ nghĩa **type/code**, tránh đổi loại lỗi từ 409 thành 500 hoặc xóa code đang được sử dụng mà không đánh giá tác động tương thích. Bổ sung trường mở rộng tùy chọn thường dễ tương thích hơn đổi tên/xóa trường, nhưng vẫn phải bảo đảm client bỏ qua trường không biết. Tài liệu API cần ghi cụ thể trường hợp, status, cấu trúc body, header, retry và ví dụ cho từng lỗi có thể dự đoán.

### Danh sách tự kiểm tra khi thiết kế

1. Request lỗi có phân biệt được **không đọc được**, **chưa xác thực**, **thiếu quyền**, **vi phạm nghiệp vụ** và **lỗi dịch vụ** hay không?
2. HTTP status có phản ánh đúng nguyên nhân, nhất quán trên các endpoint và với hành vi của gateway hay không?
3. Client có **code/type ổn định** để xử lý bằng máy, kèm thông điệp rõ ràng để hiển thị cho người dùng hay không?
4. Client có biết **khi nào sửa request, khi nào lấy lại token, khi nào yêu cầu quyền và khi nào thử lại** hay không?
5. Với timeout hoặc retry thao tác ghi, đã có cơ chế tránh tạo dữ liệu trùng và truy vấn trạng thái giao dịch hay chưa?
6. Error response, tài liệu và log có cung cấp khả năng quan sát mà không để lộ thông tin nhạy cảm hay không?

## 6. Ghi nhớ

Trong API tích hợp, lỗi là một phần chính thức của hợp đồng request–response. **400** thường chỉ request không đọc/hiểu được; **401** nói rằng danh tính chưa hợp lệ; **403** nói rằng quyền không đủ; **409/422** mô tả xung đột hoặc vi phạm quy tắc; **5xx** báo thất bại xử lý của phía dịch vụ. Dùng mã HTTP đúng, payload lỗi nhất quán, thông tin retry an toàn và các mã lỗi ổn định giúp hai hệ thống xử lý thất bại có thể dự đoán được ngay cả khi triển khai và nâng cấp độc lập.

**Tài liệu tham khảo:** RFC 9110 (HTTP Semantics), RFC 9457 (Problem Details for HTTP APIs), RFC 6585 (Additional HTTP Status Codes, bao gồm 429).
