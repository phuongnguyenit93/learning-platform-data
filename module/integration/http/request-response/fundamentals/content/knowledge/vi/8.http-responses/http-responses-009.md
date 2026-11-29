# Giới thiệu application/problem+json để biểu diễn chi tiết lỗi

Khi một API trả `HTTP/1.1 422 Unprocessable Content`, client biết rằng request không thể được xử lý như yêu cầu, nhưng có thể chưa biết **trường nào sai**, **mã lỗi nghiệp vụ là gì** hoặc **người dùng cần sửa điều gì**. Ngược lại, chỉ trả một JSON tùy ý như `{"error":"Bad input"}` khiến từng API, SDK và ứng dụng phải tự đoán schema lỗi.

**`application/problem+json`** là media type dành cho cách biểu diễn lỗi có cấu trúc theo **Problem Details for HTTP APIs — RFC 9457**. Thay vì sáng tạo một định dạng lỗi hoàn toàn khác cho mỗi endpoint, server có thể công bố một **loại vấn đề**, một **mô tả dễ đọc**, **mã trạng thái HTTP** và các trường mở rộng cần thiết cho ứng dụng.

Ví dụ:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-92b4
Connection: close

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order validation failed",
  "status": 422,
  "detail": "Số lượng sản phẩm phải lớn hơn 0.",
  "instance": "/problems/occurrences/req-92b4",
  "code": "INVALID_ORDER",
  "errors": [
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ],
  "requestId": "req-92b4"
}
```

Client xử lý được hai lớp thông tin: **status HTTP `422`** cho biết request không được thực hiện thành công, còn **Problem Details** cho biết loại lỗi và dữ liệu bổ sung để sửa input hoặc liên hệ hỗ trợ.

Bài học thuộc chương **Phản hồi HTTP** trong module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Nó kết nối ý nghĩa của URL, method, status, header và body với cách client đọc phản hồi, xử lý cache, content negotiation, redirect và sự cố truyền tải. Trọng tâm của bài này là **cách đọc và sử dụng `application/problem+json` đúng contract**, không phải biến mọi loại kết quả nghiệp vụ thành lỗi.

## 1. Vấn đề mà Problem Details giải quyết

### 1.1. Status code là cần thiết nhưng chưa đủ chi tiết

HTTP cung cấp những mã như:

| Status | Ý nghĩa ở cấp HTTP | Thông tin thêm mà client có thể cần |
|---|---|---|
| `400 Bad Request` | Request có vấn đề khiến server không thể hoặc không muốn xử lý | Phần nào của request không hợp lệ? |
| `401 Unauthorized` | Thiếu hoặc có thông tin xác thực không hợp lệ | Client cần thực hiện cơ chế xác thực nào? |
| `404 Not Found` | Không tìm thấy tài nguyên đích hoặc server không muốn tiết lộ nó | Loại tài nguyên nào, có thể tra cứu lại không? |
| `409 Conflict` | Request xung đột với trạng thái hiện tại của tài nguyên | Phiên bản hoặc trạng thái nào đang gây xung đột? |
| `422 Unprocessable Content` | Content có kiểu/cú pháp được hiểu nhưng chỉ dẫn không thể xử lý | Trường/ràng buộc nghiệp vụ nào bị vi phạm? |
| `429 Too Many Requests` | Quá giới hạn tần suất | Nên chờ bao lâu, còn hạn mức nào? |
| `503 Service Unavailable` | Dịch vụ tạm thời không khả dụng | Có thể thử lại khi nào; mã sự cố nào cần tra cứu? |

Những câu hỏi ở cột phải không thể đều được đưa vào status code. Nếu server tự đặt các mã HTTP không chuẩn cho từng nghiệp vụ, HTTP client, proxy và công cụ quan sát sẽ khó hiểu nhất quán.

### 1.2. Một body lỗi có cấu trúc giúp hai nhóm người đọc

Trong một response lỗi, thường có ít nhất hai đối tượng sử dụng:

- **Máy/SDK:** cần mã lỗi **ổn định**, vị trí trường sai và dữ liệu theo schema để phân nhánh xử lý.
- **Con người:** cần câu giải thích dễ hiểu để sửa form, biết khi nào cần thử lại hoặc đưa mã tham chiếu cho bộ phận hỗ trợ.

Problem Details giúp mô hình hóa cả hai mục đích, nhưng **không yêu cầu** server đưa stack trace, truy vấn SQL, đường dẫn file nội bộ hoặc bí mật vận hành vào response.

### 1.3. HTTP status và dữ liệu lỗi không được đánh đồng

Một API kiểm tra khả năng mua hàng có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Connection: close

{"eligible":false}
```

Đây có thể là **kết quả hợp lệ của một phép kiểm tra thành công**: câu trả lời nghiệp vụ là “không đủ điều kiện”. Ngược lại, nếu client gửi lệnh tạo đơn mà server không thể thực hiện vì xung đột trạng thái, một `409` với Problem Details có thể phù hợp hơn.

**Không dùng `application/problem+json` chỉ vì dữ liệu có giá trị `false`.** Hãy xét mục tiêu của endpoint và contract: đó là một **kết quả bình thường** hay một **vấn đề khi xử lý request**?

## 2. Media type application/problem+json nói điều gì?

`Content-Type: application/problem+json` thông báo **body của HTTP response được biểu diễn bằng JSON theo cấu trúc Problem Details**. Đây là một media type cụ thể; nó **không chỉ là** `application/json` được đổi tên để nhìn đẹp hơn.

So sánh hai phản hồi:

```http
HTTP/1.1 400 Bad Request
Content-Type: text/plain; charset=utf-8

Dữ liệu đầu vào không hợp lệ.
```

và:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{"type":"about:blank","title":"Bad Request","status":400}
```

Body của hai response đều diễn giải lỗi, nhưng **chỉ response thứ hai tuyên bố sử dụng Problem Details**. Client không nên cố parse phản hồi thứ nhất như JSON, cũng không được giả định mọi JSON tùy ý đều tuân thủ RFC 9457.

### 2.1. Media type và mã HTTP làm hai việc khác nhau

| Vị trí | Ví dụ | Vai trò |
|---|---|---|
| HTTP status line ở HTTP/1.1 | `HTTP/1.1 409 Conflict` | Kết quả xử lý request theo HTTP |
| HTTP/2, HTTP/3 status pseudo-header | `:status: 409` | Cùng ngữ nghĩa status; không có reason phrase trên wire |
| Response `Content-Type` | `application/problem+json` | Cách diễn giải body nếu có |
| JSON member `type` | `https://api.example.test/problems/order-conflict` | Danh tính **loại vấn đề cụ thể** |
| JSON member `status` | `409` | Mã HTTP được ghi **bổ sung trong representation**, không thay thế mã thực tế |

`application/problem+json` **không tự chọn mã HTTP**. Server vẫn phải trả đúng mã status theo request; ở ví dụ trên, nếu thật sự có xung đột thì `409` thích hợp hơn việc phát `200 OK` rồi yêu cầu mọi tầng hạ tầng đọc một cờ `success:false`.

### 2.2. Problem Details không chỉ dành riêng một nhóm 4xx

Problem Details thường được dùng với response lỗi `4xx` hoặc `5xx`. Một type có thể mô tả tình huống ở các trạng thái HTTP khác nếu contract có lý do phù hợp, nhưng định dạng này không phải một phép biến đổi tự động “mọi response đều thành problem”.

Các response **không được mang content** như response cho `HEAD`, `204 No Content`, `304 Not Modified` không thể chứa một body Problem Details. Với chúng, client phải xử lý theo **method và status**, ngay cả khi mong chờ thông tin lỗi chi tiết.

### 2.3. Tập trung vào nội dung, không phải phương thức truyền

Đối với HTTP/1.1, các trường header được truyền dưới dạng dòng văn bản rồi đến body; với HTTP/2 và HTTP/3, chúng được mã hóa và chuyển qua frames/streams. **Media type vẫn có cùng ý nghĩa**.

Việc body được truyền bằng `Content-Length`, chunked hay stream khác không thay đổi schema Problem Details. Khi client bị timeout giữa chừng, nó có thể đã thấy `Content-Type: application/problem+json` nhưng **chưa nhận đủ JSON**; không nên cố xem nội dung bị cắt là một problem object hoàn chỉnh.

## 3. Năm member chuẩn của Problem Details

RFC 9457 định nghĩa năm member phổ biến sau. Mỗi member phục vụ một mục đích khác nhau:

| Member | Kiểu JSON | Vai trò | Ví dụ |
|---|---|---|---|
| `type` | String chứa URI reference | Định danh **loại vấn đề** | `"https://api.example.test/problems/invalid-order"` |
| `title` | String | Tóm tắt ngắn, dễ đọc về loại vấn đề | `"Order validation failed"` |
| `status` | Number nguyên | Mã HTTP được mô tả trong body | `422` |
| `detail` | String | Giải thích riêng cho lần xảy ra lỗi này | `"Số lượng phải lớn hơn 0."` |
| `instance` | String chứa URI reference | Định danh một **lần xuất hiện** của vấn đề | `"/problems/occurrences/req-92b4"` |

Các member trên **không bắt buộc tất cả đều xuất hiện**. Client phải chấp nhận trường hợp thiếu một số member, xử lý giá trị đúng kiểu và không tự giả định extension nào luôn được gửi.

### 3.1. type: định danh ổn định của loại vấn đề

`type` là thành phần để một chương trình xác định **đã gặp loại lỗi nào**. Ví dụ:

```text
https://api.example.test/problems/invalid-order
https://api.example.test/problems/order-state-conflict
https://api.example.test/problems/rate-limit
```

Mỗi URI đại diện **một loại vấn đề**, không phải một giao dịch cụ thể. Khi một loại lỗi xuất hiện nhiều lần, giá trị `type` có thể giữ nguyên. Điều này tạo một contract ổn định cho client.

Dùng URI HTTPS trỏ đến tài liệu giải thích là lựa chọn hữu ích, vì người phát triển có thể mở trang đó để hiểu điều kiện lỗi và cách khắc phục. Tuy nhiên, **URI type không bắt buộc phải được client dereference (gửi GET) mỗi lần xảy ra lỗi**. Client không được tự động thực hiện request đến mọi URI nhận được trong một body không tin cậy.

Về cú pháp, `type` cho phép **URI reference**, bao gồm giá trị tương đối. Trong thiết kế API, URI tuyệt đối ổn định thường ít mơ hồ hơn. Nếu dùng URI tương đối, phải áp dụng quy tắc xác định URI nền phù hợp thay vì nối chuỗi thủ công.

### 3.2. title: tên dễ đọc của loại vấn đề

`title` là một **tóm tắt ngắn** của loại lỗi. Nó thường giữ nguyên giữa các lần xảy ra, ngoại trừ thay đổi ngôn ngữ/diễn đạt. Ví dụ các lần kiểm tra đơn khác nhau đều có thể có:

```json
{"title":"Order validation failed"}
```

Không nên nhúng mã đơn hàng, email, số dư hoặc stack trace vào `title`. Những nội dung biến thiên theo sự cố nếu phù hợp và an toàn nên ở `detail` hoặc extension có cấu trúc.

### 3.3. status: mã HTTP được ghi trong body

`status` là một **số nguyên** có ý nghĩa tương ứng với HTTP status. Nó có tính **tư vấn** so với mã status HTTP thực nhận, hữu ích khi problem object được ghi lại hoặc xử lý ngoài ngữ cảnh response.

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"about:blank","title":"Unprocessable Content","status":422}
```

Trong điều kiện bình thường, body `"status":422` khớp status HTTP `422`. Nếu có khác biệt (ví dụ gateway thay status từ `500` sang `502` mà không sửa body), client **phải dựa vào status thực nhận để xử lý giao thức**, ghi nhận sự không nhất quán để chẩn đoán, không để body ghi đè status line.

Đừng đặt mã nghiệp vụ dạng chuỗi vào `status`, như `"status":"OUT_OF_STOCK"`; nếu cần mã riêng, dùng extension được contract quy định.

### 3.4. detail: giải thích lần lỗi cụ thể

`detail` có thể diễn đạt tình huống riêng:

```json
{
  "detail": "Sản phẩm KB-42 còn 0 đơn vị trong kho, không đủ cho yêu cầu 2."
}
```

Nhưng server chỉ nên công khai những thông tin **được phép tiết lộ**. Ví dụ tồn kho thật, ID người khác, điều kiện chống gian lận hoặc nội dung bản ghi riêng tư có thể không phù hợp để gửi trong thông báo.

**Không parse `detail` để điều khiển nghiệp vụ.** Câu chữ có thể được dịch, viết lại hoặc rút gọn; client cần dựa vào `type` và extension máy đọc được.

### 3.5. instance: định danh của một lần xảy ra

`instance` không định danh **loại lỗi** mà định danh **lần lỗi này**. Ví dụ:

```json
{
  "type": "https://api.example.test/problems/order-state-conflict",
  "instance": "/problems/occurrences/evt-8129"
}
```

Hai request có thể có cùng `type` nhưng khác `instance`. Một URI instance **không nhất thiết có endpoint công khai để truy vấn**; nếu có, hệ thống vẫn phải áp dụng xác thực và phân quyền.

Không xem `instance` như token cho phép truy cập log. Nó nên là một định danh không chứa mật khẩu, email, bí mật hoặc dữ liệu định danh nhạy cảm.

## 4. about:blank và cách dùng Problem Details tối giản

Khi không cung cấp `type`, theo RFC 9457 loại vấn đề mặc định là **`about:blank`**. Nó diễn đạt rằng problem **không có ngữ nghĩa bổ sung ngoài HTTP status**.

Ví dụ:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Connection: close

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
```

Phản hồi trên là một Problem Details đơn giản. Không phải lỗi nào cũng cần URI `type` chuyên biệt. Nếu client chỉ cần biết resource không tìm thấy và không có thao tác sửa lỗi riêng, dạng tối giản có thể đủ.

Lưu ý:

- Với `about:blank`, `title` nên là cụm mô tả được HTTP khuyến nghị cho status đó (có thể bản địa hóa).
- `about:blank` **không** có nghĩa trang trình duyệt rỗng, body rỗng hoặc thiếu tài liệu.
- Nếu client cần xử lý lỗi `ORDER_NOT_FOUND` khác `USER_NOT_FOUND`, thiết kế một **problem type riêng** hoặc extension `code` có contract rõ ràng sẽ có ích hơn `about:blank`.

Một object chỉ có `{"title":"Not Found"}` vẫn có thể mang ý nghĩa Problem Details nếu `Content-Type` và các điều kiện liên quan phù hợp; nhưng client nên viết code **chịu được member thiếu** và dùng status HTTP thực nhận.

## 5. Bước từng bước: từ HTTP request sai tới phản hồi 422

Giả sử API đặt chỗ chấp nhận JSON, với quy tắc `quantity > 0` và `email` phải hợp lệ. Client gửi một request **đúng cú pháp JSON nhưng sai ràng buộc**:

```http
POST /v1/reservations HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/problem+json
Content-Length: 32

{"email":"invalid","quantity":0}
```

Body request trên có **32 byte ASCII/UTF-8**. Server hiểu cú pháp và loại content, nhưng chỉ dẫn không thể được thực hiện theo quy tắc của endpoint. API minh họa chọn `422 Unprocessable Content` và trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-71cd
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "detail": "Hai trường dữ liệu chưa hợp lệ.",
  "instance": "/problems/occurrences/req-71cd",
  "code": "INPUT_VALIDATION_FAILED",
  "requestId": "req-71cd",
  "errors": [
    {"pointer": "/email", "code": "INVALID_EMAIL"},
    {"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Client đọc theo thứ tự:

1. **Status:** `422` cho biết request không thành công theo ngữ nghĩa HTTP đã chọn.
2. **Content-Type:** `application/problem+json` cho phép parse body như Problem Details.
3. **type:** URI `.../input-validation` phân loại vấn đề; client có thể biết đây là lỗi có thể sửa input.
4. **title/detail:** hỗ trợ giải thích cho người dùng.
5. **extensions:** `errors` chỉ vị trí trường và mã lỗi riêng, `requestId` hỗ trợ tra cứu log.
6. **Hành động:** đánh dấu hai trường sai và yêu cầu người dùng sửa; **không retry y nguyên vô hạn**.

### 5.1. Extension members không phải thành phần chuẩn bắt buộc

Ba trường sau trong ví dụ là **extension** do nhà phát triển API định nghĩa:

| Extension | Contract minh họa | Lợi ích |
|---|---|---|
| `code` | Chuỗi mã lỗi ổn định | SDK phân nhánh mà không so sánh `detail` |
| `errors` | Mảng các lỗi trường với `pointer` và `code` | Gắn lỗi lên form nhập liệu |
| `requestId` | Mã tương quan request | Kết nối thông báo của client với log server |

RFC 9457 cho phép extension members; nó **không tự quy định** schema của `code`, `errors`, `requestId` hay bất kỳ tên mở rộng nào do API đặt. Một SDK không được yêu cầu những trường này có mặt khi gọi API khác chưa công bố chúng.

### 5.2. JSON Pointer để chỉ vị trí sai

Trong contract minh họa, `pointer` có thể dùng cú pháp **JSON Pointer (RFC 6901)**:

```json
{
  "errors": [
    {"pointer": "/items/0/quantity", "code": "MUST_BE_POSITIVE"},
    {"pointer": "/customer/email", "code": "INVALID_EMAIL"}
  ]
}
```

`/items/0/quantity` nghĩa là trường `quantity` của phần tử thứ nhất trong mảng `items` (chỉ số bắt đầu từ 0). Ký tự `~` trong một token được escape thành `~0`, ký tự `/` thành `~1`. Nếu API dùng chuẩn pointer khác hoặc path riêng, nó phải mô tả trong contract thay vì để client tự đoán.

Không phản chiếu nguyên giá trị nhạy cảm của input vào `errors` chỉ để debug. Nhiều trường sai có thể được báo trong **một** problem object với extension `errors`; không cần tạo riêng một HTTP response cho từng trường.

### 5.3. Không phải mọi validation đều phải trả 422

Các cách phân biệt thường gặp:

| Tình huống | Mã phù hợp có thể chọn | Lý do |
|---|---|---|
| JSON lỗi cú pháp, không parse được | `400 Bad Request` | Request không thể được xử lý vì cú pháp lỗi |
| Request gửi `text/plain` vào API chỉ nhận JSON | `415 Unsupported Media Type` | Content media type của request không được hỗ trợ |
| JSON hợp lệ nhưng `quantity=0` vi phạm quy tắc xử lý | `422 Unprocessable Content` | Server hiểu content nhưng không thực hiện được chỉ dẫn |
| Cập nhật đơn đã khóa, xung đột trạng thái tài nguyên | `409 Conflict` | Trạng thái hiện tại cản trở thao tác |
| Client gửi `If-Match` nhưng validator không khớp | `412 Precondition Failed` | Điều kiện HTTP của request thất bại |

Đây là những **lựa chọn ngữ nghĩa điển hình**, không thay cho API contract cụ thể. Một API có thể dùng `400` cho lỗi validation theo quy ước của nó, miễn cách phân loại nhất quán và được tài liệu hóa. Cũng không nên trả `200 OK` cho một lệnh thất bại chỉ để mọi lỗi có cùng một status.

## 6. Ví dụ một loại vấn đề khác: xung đột khi cập nhật

Client muốn chỉnh đơn đã ở trạng thái `SHIPPED`. Server có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order cannot be modified",
  "status": 409,
  "detail": "Đơn hàng đã được bàn giao vận chuyển.",
  "code": "ORDER_STATE_CONFLICT",
  "currentState": "SHIPPED"
}
```

So với ví dụ `422` trước đó:

- Cấu trúc Problem Details **giữ nhất quán**.
- `type` khác vì **loại vấn đề** khác.
- `status` và HTTP status đều là `409`.
- `currentState` là extension riêng cho loại lỗi này, không phải field bắt buộc của mọi Problem Details.
- Client có thể đề nghị người dùng tải lại trạng thái hoặc không cho sửa đơn đã chuyển giao.

Khi công bố type `order-state-conflict`, tài liệu API có thể nêu trường `currentState` hợp lệ và các mã như `PENDING`, `PAID`, `SHIPPED`. Nếu thông tin trạng thái không được phép tiết lộ cho người gọi, **không được thêm extension này** chỉ vì muốn thông báo “chi tiết”.

## 7. Thiết kế một problem type ổn định cho API

Problem Details không bảo đảm client tự hiểu mọi loại lỗi. **Tài liệu contract** mới mô tả điều cần làm khi gặp một type cụ thể.

Một problem type nên có:

1. **Định danh `type` ổn định.** Không tạo type URI chứa mỗi request ID hoặc timestamp.
2. **Ý nghĩa chính xác.** Tình huống nào tạo ra lỗi này; phân biệt với các loại gần giống.
3. **Các status HTTP có thể dùng.** Thường một mã chính, có thể mô tả thêm ngoại lệ theo endpoint.
4. **Extensions được hỗ trợ.** Tên, kiểu, quy tắc có mặt, tập giá trị và tính nhạy cảm.
5. **Cách người gọi phục hồi.** Sửa input, tải lại tài nguyên, xác thực, liên hệ hỗ trợ hay chờ rồi retry.
6. **Cam kết tương thích.** Có thể thêm trường tùy chọn mà không làm client cũ sập; mã hoặc ý nghĩa type không bị âm thầm đổi.

Ví dụ bản mô tả ngắn cho một type:

```text
Type: https://api.example.test/problems/input-validation
HTTP status thường dùng: 422
Ý nghĩa: Body request được hiểu nhưng có dữ liệu không thỏa ràng buộc.
Extension code: INPUT_VALIDATION_FAILED
Extension errors: [{pointer: string, code: string}]
Cách xử lý: hiển thị lỗi trường; yêu cầu sửa request rồi mới gửi lại.
Lưu ý: không có cam kết mọi lỗi validation đều liệt kê hết trong một lần.
```

**Không dùng title hoặc detail làm khóa định danh.** Hai câu khác nhau như “Số lượng phải dương” và “Quantity must be positive” có thể đại diện cho cùng một mã lỗi `MUST_BE_POSITIVE`.

## 8. Cách client đọc application/problem+json đúng thứ tự

Một trình tự an toàn cho HTTP client là:

```mermaid
flowchart TD
    A["Gửi HTTP request"] --> B{"Nhận được response hoàn chỉnh?"}
    B -- "Không" --> X["Xử lý lỗi mạng/stream; chưa chắc có HTTP status"]
    B -- "Có" --> C["Đọc method, status và headers"]
    C --> D{"Có thể có response content?"}
    D -- "Không: HEAD/204/304/1xx" --> Y["Xử lý theo method và status, không parse body"]
    D -- "Có" --> E{"Status chỉ lỗi request/server?"}
    E -- "Không" --> Z["Xử lý phản hồi theo contract phù hợp"]
    E -- "Có" --> F{"Content-Type = application/problem+json?"}
    F -- "Không" --> G["Fallback lỗi HTTP, không đoán schema"]
    F -- "Có" --> H["Parse JSON và xác thực object"]
    H --> I["Đọc type/status/title/detail/instance"]
    I --> J["Đọc extension đã công bố, thực hiện hành động phù hợp"]
```

Sơ đồ là quy trình định hướng. Khi thực thi, **status HTTP thực nhận luôn là dữ liệu chính** của lớp HTTP; `Content-Type` quyết định parser phù hợp; body còn phải là JSON hợp lệ và có cấu trúc mong đợi. Khi body không đúng schema, client vẫn có status HTTP để hiển thị lỗi tổng quát.

### 8.1. Java 11+ với HttpClient và Jackson

Ví dụ dùng `java.net.http.HttpClient` (Java 11+) và thư viện Jackson Databind để parse JSON. Dự án cần khai báo dependency `com.fasterxml.jackson.core:jackson-databind` phù hợp với hệ thống build của mình.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public class ReadProblemDetails {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/reservations/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());
            int httpStatus = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("")
                    .split(";", 2)[0].trim().toLowerCase(Locale.ROOT);

            if (httpStatus == 204 || httpStatus == 304) {
                System.out.println("Response không có body để parse.");
                return;
            }
            if (httpStatus < 400) {
                System.out.println("Không phải HTTP error 4xx/5xx; xử lý theo status.");
                return;
            }
            if (!"application/problem+json".equals(contentType)) {
                System.out.println("HTTP lỗi " + httpStatus
                        + " nhưng body không có media type Problem Details.");
                return;
            }

            ObjectMapper mapper = new ObjectMapper();
            JsonNode problem = mapper.readTree(response.body());
            if (problem == null || !problem.isObject()) {
                System.out.println("HTTP lỗi " + httpStatus
                        + ", nhưng body không phải JSON object hợp lệ.");
                return;
            }

            String type = problem.path("type").asText("about:blank");
            String title = problem.path("title").asText("(không có title)");
            String detail = problem.path("detail").asText("");
            String code = problem.path("code").asText("UNKNOWN");

            System.out.println("HTTP status: " + httpStatus);
            System.out.println("Problem type: " + type);
            System.out.println("Title: " + title);
            System.out.println("Detail: " + detail);
            System.out.println("Extension code: " + code);

            JsonNode advisoryStatus = problem.get("status");
            if (advisoryStatus != null && advisoryStatus.isInt()
                    && advisoryStatus.intValue() != httpStatus) {
                System.out.println("Warning: body.status khác HTTP status thực nhận.");
            }

            JsonNode errors = problem.path("errors");
            if (errors.isArray()) {
                for (JsonNode error : errors) {
                    System.out.println("Field: "
                            + error.path("pointer").asText("(không có)")
                            + ", code: " + error.path("code").asText("UNKNOWN"));
                }
            }
        } catch (IOException e) {
            System.err.println("Lỗi kết nối/đọc response hoặc JSON: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("HTTP request bị ngắt.");
        }
    }
}
```

Ví dụ minh họa cách đọc **một HTTP error response hoàn chỉnh**. Các điểm quan trọng:

- Java `HttpClient.send()` thông thường **không ném ngoại lệ** chỉ vì status là `400`, `404` hoặc `500`; cần xem `response.statusCode()`.
- `type` và `code` được đọc riêng: `code` là extension minh họa, không phải member chuẩn của mọi response.
- Không bắt buộc `title`, `detail`, `status` hay `errors` phải có mặt. Client cần nhánh fallback.
- Bất kỳ `IOException` nào có thể biểu thị lỗi mạng/đọc body hoặc parse JSON; ví dụ gom chúng trong một catch để ngắn gọn, nhưng ứng dụng thật nên ghi nhận các loại lỗi một cách chính xác hơn.
- Nếu API trả HTML lỗi từ gateway, không parse nó như Problem Details chỉ vì server thường dùng JSON.

Đây **không phải** client production đầy đủ: cần giới hạn kích thước response, giới hạn độ sâu JSON và số phần tử extension, xác thực định dạng từng member, xử lý redirects/caching theo contract, bảo vệ dữ liệu nhạy cảm và kiểm soát retry. Với các request `HEAD`, cần xét method và **không parse body** dù status là lỗi.

### 8.2. JavaScript fetch và response.ok

`fetch` có thuộc tính `response.ok` cho biết **status từ 200 đến 299**. Nó không khẳng định body là JSON hay một phép xử lý nghiệp vụ đã đạt kết quả mong muốn.

```javascript
async function getOrder(id) {
  const response = await fetch("/v1/orders/" + encodeURIComponent(id), {
    headers: { "Accept": "application/json, application/problem+json" }
  });

  if (response.ok) {
    // Đây chỉ là nhánh HTTP 2xx; API này được giả định trả JSON cho 200.
    if (response.status === 204) return null;
    return await response.json();
  }

  const contentType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();

  if (contentType !== "application/problem+json") {
    throw new Error("HTTP " + response.status + ": Không có Problem Details");
  }

  const problem = await response.json();
  const problemType = typeof problem?.type === "string"
    ? problem.type : "about:blank";

  if (problemType === "https://api.example.test/problems/order-state-conflict") {
    return { kind: "conflict", problem };
  }

  throw new Error("HTTP " + response.status + ": "
    + (typeof problem?.title === "string" ? problem.title : "Yêu cầu thất bại"));
}
```

Trong trình duyệt, `fetch` có thể **reject** vì lỗi mạng hoặc chính sách truy cập, nhưng không mặc định reject chỉ vì HTTP status `404`. Phân nhánh HTTP error vẫn phải thực hiện sau khi có response. Ứng dụng thật nên kiểm tra response JSON là object hợp lệ, xử lý `304`/redirect theo bối cảnh cache, và không cho phép người dùng nhìn thấy nội dung chưa được escape an toàn.

## 9. Server nên tạo Problem Details như thế nào?

Một error handler có thể làm theo thứ tự:

1. **Phân loại lỗi trong ứng dụng.** Ví dụ input sai ràng buộc, xung đột trạng thái, thiếu xác thực hoặc lỗi hạ tầng.
2. **Chọn HTTP status phù hợp.** Ví dụ `422` cho content hợp lệ về cú pháp nhưng không thỏa quy tắc xử lý, `409` cho xung đột tài nguyên.
3. **Xác định problem type ổn định.** Không tạo URI type theo từng request.
4. **Chuẩn bị `title`/`detail` an toàn.** Thông báo giúp người gọi hiểu mà không lộ dữ liệu nội bộ.
5. **Gắn extension đã công bố.** Ví dụ `code`, `errors` và `requestId`.
6. **Gửi status, `Content-Type: application/problem+json` và headers khác đúng quy tắc.**
7. **Ghi log kỹ thuật ở kênh riêng có phân quyền**, liên kết qua correlation ID.

Một bảng ánh xạ ở tầng ứng dụng giúp giữ contract nhất quán:

| Lỗi ứng dụng | HTTP status | Problem type | Extension code |
|---|---|---|---|
| Sai ràng buộc dữ liệu | `422` | `/problems/input-validation` | `INPUT_VALIDATION_FAILED` |
| Trạng thái đơn hàng không cho sửa | `409` | `/problems/order-state-conflict` | `ORDER_STATE_CONFLICT` |
| Tài nguyên không thể truy cập/tìm thấy | `404` | `/problems/order-not-found` | `ORDER_NOT_FOUND` |
| Giới hạn tần suất | `429` | `/problems/rate-limit` | `RATE_LIMIT_EXCEEDED` |
| Lỗi không mong muốn | `500` | `/problems/internal-error` | `INTERNAL_ERROR` |

Các giá trị type trong bảng là ví dụ rút gọn của path; khi triển khai thực tế có thể chọn **URI tuyệt đối** tương ứng theo contract, chẳng hạn `https://api.example.test/problems/input-validation`.

Không nên để exception message bất kỳ trở thành `detail`. Các exception chứa chuỗi SQL, tên host, đường dẫn file hay token. Handler nên ánh xạ tới mã/thông điệp công khai có kiểm soát, còn log nội bộ lưu đủ thông tin được phép để chẩn đoán.

## 10. Những headers đi cùng Problem Details

Body JSON không thay thế ngữ nghĩa của HTTP headers:

| Header | Trường hợp | Điều cần biết |
|---|---|---|
| `Content-Type: application/problem+json` | Khi body thực sự là Problem Details JSON | Chọn parser, không tự suy đoán schema |
| `WWW-Authenticate` | Với response `401 Unauthorized` | Cung cấp challenge xác thực theo giao thức |
| `Allow` | Với `405 Method Not Allowed` | Cho biết các method được hỗ trợ |
| `Retry-After` | Có thể có với `429`/`503` khi phù hợp | Chỉ dẫn thời gian chờ; không đảm bảo retry thành công |
| `Cache-Control` | Khi cần hạn chế lưu/caching body lỗi | Lưu ý riêng tư và dữ liệu nhạy cảm |
| `Vary` | Khi representation lỗi thay đổi theo `Accept`/ngôn ngữ... | Giúp cache chọn đúng variant |
| `X-Request-ID` | Quy ước của hệ thống | Liên hệ support/log; không phải header bắt buộc của HTTP |

### 10.1. Xác thực và lỗi 401

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{"type":"about:blank","title":"Unauthorized","status":401}
```

Header `WWW-Authenticate` không được bỏ chỉ vì body đã có `title` hoặc `detail`. Ngược lại, một `401` có thể **không có body** mà vẫn gửi challenge hợp lệ. Client cần xem headers chứ không chỉ đọc JSON.

### 10.2. Retry-After và loại lỗi tạm thời

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Đã vượt giới hạn gửi yêu cầu.",
  "code": "RATE_LIMIT_EXCEEDED"
}
```

`Retry-After: 30` gợi ý chờ **30 giây**; giá trị của header cũng có thể là một HTTP-date hợp lệ. Client cần có **giới hạn retry và backoff**, không gửi lại vô hạn. Với thao tác như thanh toán, nếu chưa nhận được response do timeout, **không biết chắc thao tác có được thực hiện hay chưa**: Problem Details không giúp nếu không có response. Cần cơ chế idempotency/tra cứu trạng thái theo API contract.

## 11. Content negotiation, cache và gateway

### 11.1. Đọc Accept và Content-Type theo đúng chiều

Client có thể gửi:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json, application/problem+json
Accept-Language: vi

```

Server có thể trả:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Content-Language: vi
Vary: Accept, Accept-Language
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Không tìm thấy đơn hàng",
  "status": 404,
  "detail": "Không tìm thấy đơn hàng theo mã đã cung cấp.",
  "code": "ORDER_NOT_FOUND"
}
```

`Accept` và `Accept-Language` là **ưu tiên/khả năng ở request**. `Content-Type` và `Content-Language` mô tả **representation thực nhận**. Dù tiêu đề được dịch sang tiếng Việt, `type`/`code` nên giữ ổn định để ứng dụng phân nhánh.

Không mặc định server luôn có thể đáp ứng media type/language client yêu cầu; với negotiation không thành công, `406 Not Acceptable` có thể xuất hiện theo ngữ nghĩa HTTP.

### 11.2. Không phải mọi lỗi đều mặc định không cache

Một số response lỗi, ví dụ `404`, **có thể được cache** theo các quy tắc HTTP. Với Problem Details chứa dữ liệu người dùng hoặc thông tin hỗ trợ, server nên xem xét `Cache-Control: no-store` hoặc chính sách tương ứng. `Vary` còn quan trọng nếu lỗi có nhiều biến thể về ngôn ngữ hoặc media type.

Không được vô tình phát lại thông báo lỗi chứa dữ liệu của một tài khoản cho tài khoản khác. Việc lựa chọn cache key, quyền truy cập và các cache directives là một phần của thiết kế bảo mật response.

### 11.3. Gateway có thể trả body không thuộc schema

Nếu API origin sử dụng Problem Details nhưng CDN, WAF hoặc gateway sinh lỗi trước khi request đến ứng dụng, client có thể nhận:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Temporary gateway error</body></html>
```

Client phải **giữ mã HTTP `502`** và xử lý fallback. Không cố parse HTML thành Problem Details; cũng không gán giả `"type":".../internal-error"` rồi khẳng định server origin đã tạo lỗi đó.

Khi có redirect như `302` hoặc `307`, request tới URI đích có thể trả Problem Details riêng. Hãy ghi nhận **request và status ở từng hop**, không nhầm body lỗi của request tiếp theo với response redirect ban đầu.

## 12. Bảo mật: thông tin chẩn đoán không phải toàn bộ thông tin nội bộ

Problem Details là **dữ liệu công khai gửi cho người gọi**, do đó không thể coi là nơi chứa mọi thông tin debug.

Một body cần tránh:

```json
{
  "title": "Database query failed",
  "detail": "SQL error on db-prod-03 with token=secret",
  "stackTrace": "com.example.internal.DatabaseException ...",
  "sql": "SELECT * FROM users WHERE email='person@example.test'"
}
```

Body an toàn hơn:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-a18c
Connection: close

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Unable to complete request",
  "status": 500,
  "detail": "Hệ thống chưa thể hoàn tất yêu cầu.",
  "requestId": "req-a18c"
}
```

Phía server có thể ghi log chi tiết trong hệ thống có quyền truy cập được kiểm soát và gắn với `req-a18c`. Mã `requestId` là **extension**, không phải quyền đọc log. Không dùng email, access token hoặc số thẻ làm mã tương quan.

Thực hành bảo mật:

- Không phản chiếu nguyên input người dùng vào `detail` khi chưa kiểm tra dữ liệu nhạy cảm và khả năng gây injection.
- Không xuất lộ stack trace, tên database, đường dẫn triển khai, URL nội bộ hoặc credential.
- Không trả giá trị mã tài nguyên hoặc trạng thái nhạy cảm cho người gọi không đủ quyền, kể cả qua mã lỗi phân biệt.
- Escape thông báo khi hiển thị trong HTML; `title` và `detail` là **văn bản**, không phải HTML đáng tin.
- Hạn chế độ dài body lỗi, số phần tử `errors` và tần suất tạo lỗi để tránh lạm dụng tài nguyên.
- Nếu client ghi log lỗi, loại bỏ token, cookie và dữ liệu cá nhân; không chia sẻ nguyên log `curl -v` chưa được làm sạch.
- URI trong `type`/`instance` nên được xem là **dữ liệu**, không tự động fetch nếu chưa đánh giá scheme, host và rủi ro SSRF.

## 13. Thực hành với curl

Các URL dưới đây là ví dụ, không ngầm khẳng định endpoint thực đang tồn tại. Hãy thay bằng API thử nghiệm bạn kiểm soát.

```bash
# Gửi request có lỗi validation, quan sát status/Content-Type/body.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/problem+json' \
  --data '{"email":"invalid","quantity":0}' \
  https://api.example.test/v1/reservations

# Xem phản hồi 404 ở endpoint minh họa.
curl --http1.1 -i \
  -H 'Accept: application/problem+json' \
  https://api.example.test/v1/orders/not-found

# Xem chi tiết trao đổi HTTP; log có thể chứa cookie/token.
curl --http1.1 -v \
  https://api.example.test/v1/orders/not-found

# Chỉ in HTTP status do curl nhận được.
curl --http1.1 -sS -o /dev/null -w '%{http_code}\n' \
  https://api.example.test/v1/orders/not-found
```

Khi quan sát:

1. Xem **status thật** trước, không chỉ đọc JSON.
2. Xác nhận `Content-Type` có phải `application/problem+json` hay không.
3. Tìm `type`, `title`, `status`, `detail`, `instance` và extensions hiện có.
4. So sánh `status` trong body với status thực nhận nếu body có trường đó.
5. Ghi nhận mã tương quan khi cần hỗ trợ; không công khai `Authorization` và `Cookie`.
6. Nếu request dùng `HEAD`, response không có body; `curl -I` không thích hợp để kiểm tra JSON Problem Details.

## 14. Những lỗi thường gặp

| Nhầm lẫn | Vì sao sai? | Cách đúng |
|---|---|---|
| “Cứ trả JSON lỗi là Problem Details.” | JSON bất kỳ không có contract của media type | Dùng `Content-Type: application/problem+json` và schema theo RFC 9457 |
| “Problem Details bắt buộc có đủ năm trường.” | Các member chuẩn có thể vắng mặt | Xử lý thiếu trường; `type` mặc định `about:blank` |
| “`code` và `errors` là trường chuẩn.” | Đây là extensions do API tự định nghĩa | Tài liệu hóa schema và tính tùy chọn |
| “So sánh `detail` để quyết định nhánh lỗi.” | Thông điệp có thể dịch/thay đổi | Dùng `type` và mã lỗi đã công bố |
| “Body `status` quyết định mã HTTP.” | Status HTTP thực nhận mới quyết định ngữ nghĩa giao thức | Đọc HTTP status trước; body.status mang tính tư vấn |
| “Type URI là endpoint cần GET ngay.” | Type dùng làm định danh loại vấn đề | Không tự fetch URI không tin cậy |
| “Mỗi lần xảy ra lỗi phải tạo type mới.” | Làm mất khả năng phân loại ổn định | Type chung, instance riêng |
| “Mọi `422` đều tự retry được.” | Input thường cần sửa | Dựa trên loại lỗi và contract |
| “Nhận `404` chắc chắn có JSON.” | `HEAD` không có body; gateway có thể trả định dạng khác | Xét method, status và Content-Type |
| “Problem Details cho phép công bố stack trace.” | Dễ rò rỉ hệ thống/bí mật | Chi tiết kỹ thuật giữ ở log được phân quyền |
| “Timeout sau POST tương đương HTTP `500`.” | Có thể chưa nhận HTTP response nào | Xử lý lỗi truyền tải và tính idempotent |

## 15. Bài tập tự kiểm tra

**Tình huống A — Problem Details tối giản**

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Connection: close

{"title":"Not Found","status":404}
```

Câu hỏi: Nếu không có member `type` thì hiểu loại vấn đề là gì? Có bắt buộc thêm `detail` và `instance` không?

**Tình huống B — Một lỗi có các trường mở rộng**

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Connection: close

{
  "type": "https://api.example.test/problems/input-validation",
  "title": "Input validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "errors": [{"pointer": "/quantity", "code": "MUST_BE_POSITIVE"}]
}
```

Câu hỏi: Phần nào là member chuẩn, phần nào là extension? Client nên yêu cầu người dùng làm gì?

**Tình huống C — Gateway trả HTML**

```http
HTTP/1.1 502 Bad Gateway
Content-Type: text/html
Connection: close

<html><body>Gateway error</body></html>
```

Câu hỏi: Có nên parse Problem Details JSON không? Client còn biết điều gì?

**Tình huống D — Bị giới hạn tần suất**

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Connection: close

{"type":"about:blank","title":"Too Many Requests","status":429}
```

Câu hỏi: Client nên đọc header nào để điều tiết retry? Có chắc chắn thành công sau đúng 30 giây không?

**Tình huống E — Body status khác HTTP status**

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Connection: close

{"type":"about:blank","title":"Service Unavailable","status":500}
```

Câu hỏi: Ở cấp HTTP, client phải dùng mã nào? Sự khác biệt nói lên điều gì?

**Đáp án và giải thích:**

1. **A:** Loại vấn đề mặc định là `about:blank`. Không bắt buộc luôn có `detail`/`instance`; có thể xử lý `404` cùng body tối giản.
2. **B:** `type`, `title`, `status` là member chuẩn; `code`, `errors` là extension theo contract. Client nên đánh dấu trường `quantity` và yêu cầu giá trị dương.
3. **C:** Không. Content-Type là HTML, không phải `application/problem+json`. Client vẫn biết status thực nhận là `502`; có thể hiển thị lỗi gateway chung.
4. **D:** Đọc `Retry-After: 30` và áp dụng giới hạn retry. Đây là gợi ý chờ 30 giây, **không bảo đảm** request sau đó sẽ thành công.
5. **E:** Dùng status thực nhận **`503`** để xử lý HTTP; member `status:500` trong body mang tính tư vấn và đang không khớp, cần ghi nhận để chẩn đoán.

## 16. Checklist khi tạo hoặc đọc Problem Details

1. **Xác định request và HTTP status:** method, URI, mục đích endpoint và status code thực nhận.
2. **Kiểm tra có body không:** `HEAD`, `204`, `304` không mang response content để parse.
3. **Đọc đúng media type:** chỉ coi body là Problem Details nếu contract và `Content-Type` phù hợp.
4. **Hiểu các member chuẩn:** `type` định danh loại vấn đề; `title` là tóm tắt; `status` tư vấn; `detail` là giải thích; `instance` định danh lần xảy ra.
5. **Chấp nhận trường thiếu:** `type` mặc định `about:blank`, không giả định extension nào luôn tồn tại.
6. **Phân nhánh theo type/status/mã ổn định:** không parse câu `detail` hay `title` để điều khiển logic.
7. **Xử lý extension có contract:** `errors`/`code`/`requestId` phải được định nghĩa riêng và có fallback.
8. **Đọc headers khác:** `WWW-Authenticate`, `Retry-After`, `Cache-Control`, `Vary`... theo ngữ cảnh.
9. **Tránh lộ thông tin:** không trả stack trace, mật khẩu, SQL, URL nội bộ hoặc dữ liệu cá nhân.
10. **Phân biệt lỗi truyền tải:** timeout/mất kết nối không thể được giải quyết bằng cách parse một body chưa nhận đủ.
11. **Tương thích qua proxy và phiên bản HTTP:** gateway có thể trả HTML hoặc đổi status; HTTP/2/3 truyền status bằng `:status`.
12. **Công bố và duy trì contract:** các problem type/extension cần có tài liệu và chính sách tương thích cho client.

**Ghi nhớ:** `application/problem+json` là **định dạng JSON chuẩn hóa để mô tả một vấn đề xảy ra khi xử lý HTTP request**. Nó **bổ sung**, chứ không thay thế, status code và headers HTTP. Client hiểu lỗi bằng **status thực nhận + media type + problem type + extensions theo contract**, hiển thị thông điệp an toàn và chọn bước tiếp theo phù hợp, thay vì phụ thuộc vào một chuỗi lỗi mơ hồ.
