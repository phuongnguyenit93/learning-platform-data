# Yêu cầu không hợp lệ về cú pháp và yêu cầu hợp lệ nhưng sai nghiệp vụ

Hai request có thể đều khiến server trả lỗi `4xx` nhưng sai ở **hai tầng hoàn toàn khác nhau**. Request thứ nhất có thể bị từ chối **trước khi HTTP server đọc được đối tượng cần thao tác**, vì thông điệp thiếu `Host`, sai cú pháp request-line hoặc body JSON không parse được. Request thứ hai có thể **hoàn toàn hợp lệ về cú pháp** nhưng yêu cầu thao tác không được chấp nhận: mua số lượng âm, đặt hàng vượt tồn kho, chuyển trạng thái đơn không hợp lệ, hoặc cập nhật dựa trên phiên bản dữ liệu đã cũ.

Hiểu sự khác nhau này giúp client biết **phải sửa định dạng hay sửa ý định**, giúp server trả **status code** chính xác và giúp đội vận hành định vị lỗi ở proxy, parser, schema, xác thực hay tầng nghiệp vụ.

Đây là bài thuộc chương **Yêu cầu HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Trong bức tranh HTTP request–response qua URL, method, header, body, status code, phiên bản giao thức và kết nối, nội dung bài tập trung vào **ranh giới giữa tính hợp lệ của thông điệp, khả năng hiểu dữ liệu và khả năng thực hiện yêu cầu**, từ đó liên hệ tới cache, redirect, content negotiation và lỗi truyền tải.

Sau bài học, bạn sẽ:

- Phân biệt lỗi **cú pháp HTTP**, lỗi **cú pháp nội dung**, lỗi **schema/validation**, và lỗi **quy tắc nghiệp vụ hoặc trạng thái tài nguyên**.
- Biết khi nào cân nhắc `400`, `409`, `412`, `415`, `422` và các status liên quan; tránh coi `422` là mã chung cho mọi lỗi kinh doanh.
- Hiểu thứ tự xử lý từ network/framing tới authentication, phân quyền, validation và transaction.
- Thiết kế response lỗi dễ dùng, có mã máy ổn định nhưng không rò rỉ bí mật.
- Thực hành phân tích bằng `curl` và ánh xạ lỗi trong Java Spring Boot.

> Các hostname `*.example.test` và ID trong bài dùng cho minh họa. Các ví dụ HTTP tập trung vào phần thông tin cần bàn luận; những đoạn request có body nhưng không khai báo `Content-Length` được xem là **đoạn trích logic**, không phải byte-stream HTTP/1.1 đầy đủ để gửi nguyên xi. Khi truyền thực tế, client/thư viện phải dùng framing hợp lệ.

## 1. Một request đi qua nhiều tầng kiểm tra

Server không nhảy thẳng từ byte nhận được sang nghiệp vụ. Một request thường phải vượt qua nhiều tầng:

```mermaid
flowchart TD
    A[Nhận kết nối và byte giao thức] --> B{Framing / cú pháp HTTP hợp lệ?}
    B -- Không --> X[400 hoặc lỗi giao thức / đóng kết nối]
    B -- Có --> C{Target URI, method, header chấp nhận được?}
    C -- Không --> Y[400, 404, 405, 414, 431 ...]
    C -- Có --> D{Media type và content coding hỗ trợ?}
    D -- Không --> Z[415 hoặc phản hồi phù hợp]
    D -- Có --> E{Body parse được?}
    E -- Không --> F[400 Bad Request thường gặp]
    E -- Có --> G{Dữ liệu đúng schema/hợp đồng?}
    G -- Không --> H[400 hoặc 422 theo hợp đồng]
    G -- Có --> I{Xác thực, phân quyền và precondition?}
    I -- Không --> J[401, 403, 412, 428 ...]
    I -- Có --> K{Quy tắc nghiệp vụ và trạng thái hiện tại?}
    K -- Không --> L[409, 422 hoặc status phù hợp]
    K -- Có --> M[Thực hiện thao tác và trả response]
```

Sơ đồ mô tả **các nhóm câu hỏi**, không bắt buộc thứ tự thực thi của mọi server. Ví dụ authentication có thể diễn ra trước khi đọc body lớn, hoặc gateway có thể chặn ngay dựa trên kích thước header; hệ thống không nên làm việc tốn tài nguyên trước khi hoàn tất những kiểm tra cần thiết. Đừng suy ra một status cụ thể chứng minh được chính xác tầng gây lỗi khi chưa có log.

| Tầng | Câu hỏi kiểm tra | Ví dụ |
|---|---|---|
| Kết nối/giao thức | Có nhận được request hoàn chỉnh không? | TLS handshake lỗi, timeout, HTTP/2 stream không hợp lệ. |
| Cú pháp thông điệp HTTP | Request-line, header fields và framing hợp lệ? | HTTP/1.1 có hai trường `Host`, `Content-Length` sai. |
| Định tuyến/ngữ nghĩa HTTP | Method và target có được hỗ trợ không? | `POST` đến route chỉ hỗ trợ `GET`. |
| Biểu diễn nội dung | Content coding/media type có được hỗ trợ? | API chỉ nhận JSON nhưng client gửi XML. |
| Parser nội dung | Có giải mã/phân tích được byte thành JSON/form không? | JSON bị thiếu dấu ngoặc kép. |
| Schema | Trường dữ liệu đúng kiểu, bắt buộc, giới hạn? | `quantity` phải là số nguyên dương. |
| Bảo mật/điều kiện | Có token hợp lệ, quyền, phiên bản tài nguyên đúng? | `If-Match` không khớp ETag. |
| Nghiệp vụ/trạng thái | Thao tác có được phép trong trạng thái thực tế? | Tồn kho không đủ hoặc đơn đã giao không thể hủy. |

**Phân biệt quan trọng:** “Thông điệp hợp lệ” không đồng nghĩa “thao tác được phép”, và “không thực hiện được thao tác” không đồng nghĩa “JSON sai cú pháp”.

## 2. Yêu cầu không hợp lệ về cú pháp HTTP

HTTP/1.1 có quy tắc biểu diễn request-line, header section và xác định độ dài thông điệp. Ví dụ hợp lệ về cấu trúc:

```http
GET /v1/products/p-42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Request-line có ba thành phần phân cách bằng dấu cách: `method`, `request-target`, `HTTP-version`. Các dòng header có dạng `field-name: field-value`. Dòng trống CRLF kết thúc header section. **Các byte sai cấu trúc có thể bị từ chối trước khi controller được gọi.**

### 2.1. Sai request-line hoặc request-target

Ví dụ cố ý viết **sai**, chỉ dùng để nhận diện lỗi:

```text
GET products/42 HTTP/1.1
Host: api.example.test
```

Với yêu cầu origin-form thông thường, request-target phải bắt đầu bằng `/`, nên `products/42` không phải origin-form hợp lệ. Một request thường dùng là:

```http
GET /products/42 HTTP/1.1
Host: api.example.test

```

Một lỗi khác là đưa dấu cách thô vào request-target:

```text
GET /search?q=java http HTTP/1.1
Host: api.example.test
```

Khoảng trắng trong dữ liệu query cần được mã hóa phù hợp, ví dụ:

```http
GET /search?q=java%20http HTTP/1.1
Host: api.example.test

```

Trong URL trình duyệt, fragment như `#section` được xử lý phía client và **không gửi trong HTTP request-target**. Khi cần ký tự `#` làm dữ liệu của path hoặc query, phải mã hóa thành `%23`.

Ngoài request-target sai cú pháp, request có thể bị từ chối vì URI quá dài (`414 URI Too Long`), khác với một request dài nhưng vẫn được server chấp nhận.

### 2.2. `Host` thiếu, trùng hoặc không hợp lệ

HTTP/1.1 yêu cầu client gửi `Host`. Server phải trả `400 Bad Request` nếu request thiếu, có **nhiều trường `Host`**, hoặc giá trị `Host` không hợp lệ. Ví dụ:

```text
GET /v1/orders HTTP/1.1
Host: api.example.test
Host: alternate.example.test
```

Đây không phải request có “hai host để dự phòng”. Server không được tùy tiện chọn field đầu hay cuối để giải quyết mâu thuẫn. `Host` và `:authority` liên quan **đích** chứ không phải cơ chế xác thực quyền của người gửi.

Với request đi qua forward proxy, khi request-target ở **absolute-form**, proxy dựa trên authority của URI trong request-target để xác định đích và tạo `Host` phù hợp khi chuyển tiếp. Đừng cố tình tạo thông điệp có giá trị đích mâu thuẫn giữa các lớp.

### 2.3. Header fields có cú pháp riêng

Tên header field phải theo cú pháp HTTP; giá trị không được tự chèn CR/LF để tạo thêm field hoặc cắt thông điệp. Header không hợp lệ, quá lớn hoặc không nhất quán có thể dẫn đến việc từ chối request.

| Trường hợp | Vấn đề | Phản ứng khả dĩ |
|---|---|---|
| Header name chứa ký tự không hợp lệ | Sai cú pháp field | `400` hoặc đóng kết nối theo giao thức. |
| `Host` bị lặp trong HTTP/1.1 | Không thể xác định authority một cách hợp lệ | `400` bắt buộc theo HTTP/1.1. |
| Header section quá lớn | Vượt giới hạn bộ nhận | `431 Request Header Fields Too Large`, hoặc xử lý tương đương. |
| Giá trị field chứa CR/LF không hợp lệ | Nguy cơ header injection hoặc nhầm ranh giới thông điệp | Từ chối request, không ghép chuỗi tùy ý. |

Không phải mọi lỗi field đều buộc trả `431`: status này đặc biệt hữu ích khi server không muốn xử lý vì **các trường header quá lớn**, còn cú pháp sai thông thường thường được xử lý bằng `400`.

### 2.4. Framing và giới hạn độ dài nội dung

Ví dụ một POST gửi JSON theo HTTP/1.1:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 27

{"sku":"p-42","quantity":2}
```

Trong ví dụ, body ASCII có **27 byte**; `Content-Length` mô tả số **byte của content**, không phải số ký tự Unicode. Thư viện HTTP thường tính độ dài và framing tự động.

Các tình huống cần kiểm tra:

- `Content-Length` không phải số hợp lệ hoặc các giá trị `Content-Length` mâu thuẫn.
- `Content-Length` không khớp số byte thực tế được gửi.
- HTTP/1.1 nhận cả `Content-Length` và `Transfer-Encoding` trong cùng một thông điệp; đây là tín hiệu nguy hiểm cần xử lý theo quy tắc framing chuẩn, không tự đoán.
- Client đóng kết nối giữa chừng hoặc proxy chặn trước khi đủ byte.

Sai framing có thể khiến server trả `400`, từ chối request hoặc đóng kết nối. **Không có bảo đảm lúc nào cũng nhận được một HTTP status**, vì lỗi có thể xảy ra khi còn đang đọc thông điệp. Không nên cố mô phỏng các kiểu framing mâu thuẫn trên hệ thống thật; chúng liên quan đến rủi ro HTTP request smuggling.

## 3. Cú pháp HTTP hợp lệ nhưng nội dung chưa đọc được

Giả sử request-line, `Host` và framing đều hợp lệ. Server vẫn phải **biết nội dung mang media type gì**, giải mã content coding nếu có và parse byte theo định dạng tương ứng.

### 3.1. Media type không được hỗ trợ: `415`

API quy định nhận JSON, nhưng client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Content-Length: 17

<order id="123"/>
```

Trong ví dụ, XML ASCII là **17 byte**; framing có thể đúng, nhưng endpoint không chấp nhận media type này. Một response phù hợp có thể là **`415 Unsupported Media Type`**. Status `415` cũng có thể liên quan đến **content coding** không được hỗ trợ, tùy request/implementation.

**Đừng nhầm `Accept` với `Content-Type`:** `Content-Type` mô tả body **client gửi lên**; `Accept` nêu media type của **response client muốn nhận**. Một server không thể đáp ứng yêu cầu `Accept` có thể trả **`406 Not Acceptable`**, không phải `415`.

### 3.2. JSON không parse được: thường là `400`

Xét body:

```json
{"sku":"p-42","quantity":}
```

Giá trị sau dấu `:` bị thiếu. Đây là **lỗi cú pháp JSON**, không phải quy tắc “số lượng phải dương”. Parser không thể tạo object JSON hợp lệ để kiểm tra nghiệp vụ.

Một ví dụ khác:

```text
{"sku":"p-42", quantity:2}
```

Tên thuộc tính `quantity` không được bao trong dấu ngoặc kép như JSON yêu cầu. Nhiều API trả `400 Bad Request` cho cả hai tình huống. Một số API dùng mã lỗi riêng trong response body; client cần tuân theo hợp đồng, nhưng **không nên gắn `422` cho mọi JSON hỏng mà không phân biệt cú pháp**.

### 3.3. Content encoding hoặc charset không nhất quán

Nếu client khai `Content-Encoding: gzip` nhưng gửi byte không phải gzip hợp lệ, server không thể giải mã nội dung để đưa đến JSON parser. Phản hồi phụ thuộc chính sách xử lý: có thể là lỗi request, `415` nếu content coding bị từ chối, hoặc một status phù hợp được tài liệu hóa. Không nên nói mặc định “đây là lỗi nghiệp vụ”.

Với JSON hiện đại truyền qua HTTP, UTF-8 là dạng thông dụng; client và server cần thống nhất cách mã hóa byte. **Lỗi giải mã byte** khác **JSON parse lỗi**, và cả hai khác với việc JSON hợp lệ nhưng trường dữ liệu sai.

## 4. JSON hợp lệ về cú pháp vẫn có thể sai schema

Một JSON có thể parse hoàn toàn nhưng không phù hợp với hợp đồng API. Giả sử `POST /v1/orders` yêu cầu:

```json
{
  "sku": "p-42",
  "quantity": 2
}
```

Với hợp đồng: `sku` là chuỗi không rỗng, `quantity` là số nguyên ít nhất bằng 1.

| JSON gửi lên | Có parse được không? | Vấn đề tiếp theo |
|---|---|---|
| `{"sku":"p-42","quantity":2}` | Có | Hợp lệ ở mức schema ví dụ. |
| `{"sku":"p-42","quantity":"two"}` | Có | Sai kiểu: string thay vì integer. |
| `{"sku":"p-42","quantity":null}` | Có | Thiếu giá trị số lượng nếu field bắt buộc khác null. |
| `{"sku":"p-42"}` | Có | Thiếu field `quantity` nếu hợp đồng yêu cầu. |
| `{"sku":"","quantity":2}` | Có | `sku` không được rỗng. |
| `{"sku":"p-42","quantity":-2}` | Có | `quantity` vi phạm giới hạn tối thiểu. |

Các tình huống này **không phải lỗi cú pháp JSON**. Sau khi parse được JSON, server vẫn cần xác thực shape, kiểu dữ liệu, giới hạn, ràng buộc giữa các trường và ý nghĩa nghiệp vụ.

### 4.1. `400` hay `422` cho schema validation?

**Không có quy tắc HTTP bắt buộc mọi lỗi schema đều phải dùng `422`.** Nhiều framework dùng **`400 Bad Request`** khi bind/validation thất bại, đặc biệt khi kiểu dữ liệu không khớp hoặc thiếu field bắt buộc. Các API khác chủ đích dùng **`422 Unprocessable Content`** cho request có media type được hiểu, cú pháp nội dung đúng, nhưng các chỉ dẫn trong content không thể xử lý.

Vì vậy, hai lựa chọn có thể hợp lý nếu contract nhất quán:

- **`400`** cho lỗi request input nói chung, bao gồm không deserialize được hoặc validation sai theo chính sách framework.
- **`422`** khi API phân biệt rõ “đã hiểu media type và cú pháp content nhưng không thực hiện được nội dung mà client yêu cầu”.

Một lựa chọn hữu ích là **`400` cho JSON parse/binding cơ bản** và **`422` cho ràng buộc dữ liệu nghiệp vụ có cấu trúc**, nhưng đây là **quyết định thiết kế**, không phải chuẩn bắt buộc. Quan trọng hơn là response có mã lỗi máy, chi tiết field và tài liệu rõ để client sửa.

### 4.2. Trường không biết, kiểu dữ liệu sai và null

Đừng để framework tự quyết định âm thầm:

- API có chấp nhận field lạ hay từ chối để tránh gõ nhầm?
- `null` có nghĩa “xóa giá trị”, “không cung cấp” hay “không hợp lệ”?
- Số thập phân có được chuyển ngầm thành số nguyên không?
- Một chuỗi ngày có cần timezone hay không?
- Giá trị vượt phạm vi `int`/`long` xử lý thế nào?

Ví dụ, `{"quantity":"2"}` **là JSON hợp lệ**, nhưng nếu server đòi số nguyên thì việc có ép kiểu từ chuỗi sang số hay không là **quy tắc binder/hợp đồng API**; không thể suy ra từ HTTP. Các quy tắc cần được thử nghiệm và nhất quán để tránh việc một client được nhận còn client khác bị từ chối bất ngờ.

## 5. Hợp lệ cả schema nhưng sai nghiệp vụ

Đây là lớp vấn đề mà tên bài nhấn mạnh nhất. Giả sử client gửi một yêu cầu hợp lệ:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 27

{"sku":"p-42","quantity":2}
```

Body đúng media type, parse được, trường đúng kiểu, số lượng dương. Nhưng server có thể **vẫn không thực hiện được**:

- Sản phẩm `p-42` đã ngừng bán.
- Kho còn 1 sản phẩm nhưng client đặt 2.
- Khách hàng vượt giới hạn đặt hàng theo chính sách.
- Mã khuyến mãi có cú pháp đúng nhưng không áp dụng cho sản phẩm.
- Đơn ở trạng thái `SHIPPED`, yêu cầu hủy không được phép theo máy trạng thái.
- Một yêu cầu tạo tài nguyên xung đột với tài nguyên hiện có.

Đây là **lỗi quy tắc miền nghiệp vụ, trạng thái hoặc xung đột**, không phải lỗi cú pháp HTTP/JSON. **Status phù hợp tùy bản chất**: có trường hợp `409 Conflict`, có trường hợp `422 Unprocessable Content`, có thể `403 Forbidden` hoặc mã khác phù hợp với hợp đồng.

### 5.1. `422 Unprocessable Content`

`422` mô tả trường hợp server **hiểu media type**, **cú pháp content hợp lệ**, nhưng **không thể xử lý các chỉ dẫn chứa trong content**. Ví dụ:

```json
{
  "sku": "p-42",
  "quantity": -2
}
```

JSON và cấu trúc có thể đọc được, nhưng yêu cầu tạo đơn với số lượng âm vi phạm quy tắc của API. Nếu API chọn dùng `422` cho lỗi này, response nên nêu rõ trường nào và quy tắc nào đã bị vi phạm.

Một ví dụ khác là đặt lịch với `startAt` sau `endAt`: các timestamp đều parse được nhưng khoảng thời gian không hợp lệ theo miền nghiệp vụ. `422` có thể phù hợp nếu lỗi nằm trong **content của yêu cầu**.

**Lưu ý:** `422` không có nghĩa “mọi request hợp lệ nhưng không thành công”. Ví dụ token hết hạn là vấn đề xác thực, `If-Match` không khớp là precondition, route không tồn tại là tài nguyên đích, và xung đột với trạng thái hiện tại thường cần được xét riêng.

### 5.2. `409 Conflict` và trạng thái tài nguyên

`409 Conflict` phù hợp khi request không thể hoàn thành do **xung đột với trạng thái hiện tại của tài nguyên đích hoặc hệ thống liên quan**. Ví dụ:

```text
POST /v1/orders
Body: {"sku":"p-42","quantity":2}

Trạng thái kho hiện tại: còn 1 sản phẩm
Quy tắc: phải trừ tồn kho nguyên tử trước khi xác nhận đơn
```

API có thể trả `409` vì thao tác xung đột với trạng thái tồn kho hiện tại. Response nên cho biết cách xử lý an toàn, chẳng hạn tải lại tồn kho và cho người dùng điều chỉnh số lượng. Một tình huống thường gặp khác là **tạo bản ghi trùng mã duy nhất** khiến tài nguyên mới xung đột với bản ghi đã tồn tại.

**Phân biệt tinh tế với `422`:** Một quy tắc “`quantity` phải ít nhất 1” thường là ràng buộc **của content tự thân**; tình huống “`quantity=2` nhưng kho hiện tại chỉ còn 1” phụ thuộc **trạng thái máy chủ ở thời điểm xử lý**. `422` có thể vẫn được một API dùng cho tồn kho không đủ theo contract riêng, nhưng `409` thường giúp mô tả rõ tính chất **xung đột với trạng thái hiện tại**.

### 5.3. Máy trạng thái nghiệp vụ

Giả sử một đơn có luồng trạng thái:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: Thanh toán
    CREATED --> CANCELLED: Hủy
    PAID --> SHIPPED: Bàn giao vận chuyển
    PAID --> CANCELLED: Hủy khi còn cho phép
    SHIPPED --> DELIVERED: Giao thành công
    CANCELLED --> [*]
    DELIVERED --> [*]
```

Ví dụ đây là máy trạng thái của **một ứng dụng giả định**, không phải quy tắc chung của mọi hệ thống đặt hàng. Request `POST /orders/o-149/cancel` có thể hoàn toàn hợp lệ về cú pháp, schema và quyền, nhưng **nếu đơn ở `DELIVERED` thì không được hủy**. `409` là lựa chọn phù hợp khi lỗi do trạng thái hiện tại xung đột với chuyển tiếp; response có thể trả mã máy như `ORDER_NOT_CANCELLABLE`.

### 5.4. Transaction phải bảo vệ quy tắc nghiệp vụ

Không đủ để code làm:

```text
1. SELECT stock = 2
2. If requested quantity <= 2, accept
3. UPDATE stock = stock - quantity
```

Nếu hai request chạy đồng thời, cả hai có thể đọc cùng tồn kho trước khi cập nhật. Cần giải pháp **transactional**: lock thích hợp, optimistic concurrency, câu cập nhật có điều kiện hoặc cơ chế bảo toàn invariant tương đương. Trả đúng `409` chỉ có ý nghĩa khi **thao tác thực sự không làm hỏng dữ liệu**.

HTTP status mô tả kết quả ở lớp giao thức; cơ sở dữ liệu và logic giao dịch mới đảm bảo ràng buộc nghiệp vụ không bị phá vỡ.

## 6. Lỗi precondition là nhóm riêng: `412` và `428`

Khi client sửa một tài nguyên đã đọc trước đó, server có thể yêu cầu thay đổi **chỉ nếu phiên bản hiện tại còn khớp**. Ví dụ:

```http
PATCH /v1/orders/o-149 HTTP/1.1
Host: api.example.test
If-Match: "order-v7"
Content-Type: application/merge-patch+json

{"deliveryNote":"Giao buổi sáng"}
```

Ví dụ là **đoạn logic** không hiển thị framing body. `If-Match` là request header tiêu chuẩn dùng validator như ETag mạnh.

- Nếu ETag hiện tại vẫn là `"order-v7"` và các kiểm tra khác đạt yêu cầu, server có thể áp dụng thay đổi.
- Nếu ETag đã sang `"order-v8"`, precondition không còn thỏa; server thường trả **`412 Precondition Failed`** và không thực hiện thay đổi được yêu cầu.
- Nếu API quy định phải có precondition để chống lost update mà request **không gửi** precondition bắt buộc, server có thể trả **`428 Precondition Required`**.

Đừng tự đổi `412` thành `422` chỉ vì body JSON đúng mà request không thực hiện được. **Precondition HTTP có status được định nghĩa riêng**.

### 6.1. `412` khác `409`

| Tình huống | Status hợp lý | Cách client phục hồi |
|---|---|---|
| `If-Match` không khớp ETag hiện tại | `412 Precondition Failed` | GET lại tài nguyên/ETag, xem thay đổi rồi gửi lại có điều kiện. |
| API yêu cầu có `If-Match` nhưng client không gửi | `428 Precondition Required` | Đọc validator và thêm precondition theo hợp đồng. |
| Không dùng precondition, nhưng cập nhật xung đột với trạng thái hiện có | `409 Conflict` | Tải lại trạng thái và giải quyết xung đột nghiệp vụ. |
| Body yêu cầu số lượng âm hoặc khoảng thời gian vô lý | `422` hoặc `400` tùy hợp đồng | Sửa dữ liệu đầu vào, không chỉ retry giống hệt. |

Precondition không thay thế **phân quyền**. Client có ETag hợp lệ cho tài nguyên vẫn cần quyền sửa tài nguyên đó.

## 7. Bảng chọn status code theo bản chất lỗi

**Không có bảng nào thay thế ngữ nghĩa RFC và hợp đồng API**, nhưng bảng sau giúp chọn đúng hướng thay vì gom mọi thứ vào `400` hoặc `422`.

| Status | Nhóm lỗi | Ví dụ sử dụng phù hợp |
|---|---|---|
| **`400 Bad Request`** | Request không thể/không nên được xử lý do lỗi phía client, ví dụ cú pháp hoặc framing | Request-line sai, HTTP/1.1 thiếu `Host`, JSON parse lỗi; nhiều API cũng dùng cho schema validation. |
| **`401 Unauthorized`** | Thiếu credentials hợp lệ cho tài nguyên bảo vệ | Token hết hạn; response phải có `WWW-Authenticate` challenge. |
| **`403 Forbidden`** | Hiểu yêu cầu nhưng từ chối thực hiện | Người gọi không được phép thực hiện thao tác. |
| **`404 Not Found`** | Không tìm thấy representation/tài nguyên đích hoặc không muốn tiết lộ sự tồn tại | URL không đúng hoặc tài nguyên bị ẩn theo chính sách. |
| **`405 Method Not Allowed`** | Method được biết nhưng không được hỗ trợ cho tài nguyên đích | `DELETE /health` khi endpoint không cho DELETE; response phải có `Allow`. |
| **`406 Not Acceptable`** | Không có biểu diễn response phù hợp ràng buộc thương lượng được chấp nhận | Client chỉ chấp nhận `application/pdf`, endpoint chỉ trả JSON theo chính sách. |
| **`409 Conflict`** | Xung đột với trạng thái hiện tại | Đơn đã giao không thể hủy, phiên bản miền xung đột, kho không đủ theo hợp đồng. |
| **`410 Gone`** | Tài nguyên được biết là không còn sẵn và tình trạng dự kiến lâu dài | Endpoint/tài nguyên đã ngừng phục vụ theo quyết định có chủ đích. |
| **`412 Precondition Failed`** | Điều kiện HTTP không thỏa | `If-Match` sai ETag. |
| **`413 Content Too Large`** | Request content vượt giới hạn server | Upload tệp quá lớn. |
| **`414 URI Too Long`** | Request target quá dài | Dồn JSON lớn vào query. |
| **`415 Unsupported Media Type`** | Media type hoặc content coding của request không được hỗ trợ | Gửi XML cho API chỉ hỗ trợ JSON. |
| **`422 Unprocessable Content`** | Content có kiểu được hiểu, cú pháp đúng nhưng không xử lý được chỉ dẫn | Khoảng thời gian vô lý, số lượng âm theo hợp đồng chọn `422`. |
| **`428 Precondition Required`** | Server yêu cầu request có điều kiện | Bắt buộc `If-Match` để sửa tài nguyên. |
| **`429 Too Many Requests`** | Vượt chính sách rate limit | Client gửi quá nhiều request; có thể có `Retry-After`. |
| **`431 Request Header Fields Too Large`** | Header section/field quá lớn | Cookie hoặc header tùy chỉnh quá dài. |
| **`501 Not Implemented`** | Server không nhận diện hoặc không hỗ trợ chức năng cho method | Method không được server hỗ trợ ở mức giao thức. |

**Hai điểm dễ nhầm:**

1. `405` khác `501`: `405` nghĩa là server biết method nhưng **tài nguyên đích không cho dùng method đó**, còn `501` liên quan khả năng server hỗ trợ/nhận diện method nói chung. Response `405` phải kèm `Allow` nêu những method được hỗ trợ hiện tại cho tài nguyên.
2. `404` không phải mã “JSON sai nghiệp vụ”; nó gắn với **tài nguyên đích**. Một API cũng có thể dùng `404` để không tiết lộ sự tồn tại của tài nguyên bị cấm truy cập theo chính sách.

Các lỗi server `5xx` như `500` hoặc `503` diễn tả những tình huống khác: sự cố nội bộ, thiếu khả năng phục vụ tạm thời. Một timeout/TLS failure thậm chí có thể xảy ra **trước khi có HTTP status**. Không gọi mọi thất bại nghiệp vụ là “server error” nếu request thực tế không thỏa hợp đồng hoặc xung đột với trạng thái được quản lý.

## 8. Phân biệt `400`, `415`, `422` và `409` qua cùng một endpoint

Giả sử API:

```text
POST /v1/orders
Content-Type: application/json

Schema: sku là chuỗi không rỗng; quantity là integer >= 1.
Quy tắc: sku phải còn bán; số lượng đặt không vượt tồn kho hiện tại.
```

Ta có thể phân loại:

| Request/tình trạng | Sai ở đâu? | Status có thể chọn |
|---|---|---|
| Body `{"quantity":}` | JSON không parse được | `400` |
| Body là XML, API chỉ nhận JSON | Media type không hỗ trợ | `415` |
| Body `{"sku":"p-42","quantity":"two"}` | Sai kiểu/schema | `400` hoặc `422` theo contract; thường `400` khi binder không deserialize được. |
| Body `{"sku":"p-42","quantity":-2}` | Cú pháp JSON đúng, rule dữ liệu sai | `422` hoặc `400` theo contract. |
| Body `{"sku":"p-42","quantity":2}`, kho còn 1 | Xung đột trạng thái tồn kho hiện tại | `409` thường hữu ích; có API chọn `422` theo contract. |
| Body hợp lệ nhưng thiếu token | Authentication | `401` |
| Body hợp lệ, token đúng nhưng không được mua hàng | Authorization | `403` |
| Body hợp lệ, ETag yêu cầu không khớp | HTTP precondition | `412` |
| Request hợp lệ, tạo đơn thành công | Thành công | `201 Created` thường phù hợp nếu tài nguyên mới được tạo. |

Từ bảng này, có thể thấy cùng một chuỗi JSON hợp lệ vẫn có thể trả `201`, `409`, `412` hoặc `403` tùy **bối cảnh**. Để gỡ lỗi phải đọc **request + trạng thái hệ thống + status + response body**, không chỉ kiểm tra JSON parser.

## 9. Thiết kế response lỗi dễ dùng với Problem Details

Chỉ trả `HTTP/1.1 422` không đủ để client biết trường nào sai. Chuẩn **Problem Details for HTTP APIs** (RFC 9457) định nghĩa cách biểu diễn các thông tin lỗi bằng media type **`application/problem+json`**.

Ví dụ response khi số lượng không hợp lệ:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Order data violates constraints",
  "status": 422,
  "detail": "quantity must be at least 1",
  "instance": "/v1/requests/req-7",
  "errors": [
    {
      "pointer": "/quantity",
      "code": "positive_required"
    }
  ]
}
```

Response trên là **ví dụ logic**: khi thực sự gửi bằng HTTP/1.1, server phải đóng khung body hợp lệ; ví dụ lược `Content-Length` để tập trung cấu trúc. Các trường:

| Thành phần | Ý nghĩa | Cần lưu ý |
|---|---|---|
| `type` | URI nhận diện **loại vấn đề** | Client có thể phân nhánh theo loại ổn định; URI có thể dẫn tới tài liệu lỗi. |
| `title` | Tóm tắt ngắn gọn cho loại vấn đề | Thường ổn định theo type, có thể bản địa hóa. |
| `status` | Mã HTTP status phản ánh tình huống | **Status trên HTTP response** mới là mã thật; thành viên body hỗ trợ khi lưu log hoặc xem dữ liệu. |
| `detail` | Mô tả cụ thể cho lần lỗi này | Hữu ích cho người đọc, không nên làm chuỗi duy nhất mà client phụ thuộc để điều khiển logic. |
| `instance` | URI reference nhận diện lần xảy ra lỗi | Có thể dùng cho correlation/support, không nhất thiết là endpoint được gọi. |
| `errors` | **Extension member do API tự định nghĩa** | **Không** phải một cấu trúc field-errors bắt buộc của RFC 9457. |

**Nguyên tắc thiết kế:**

- Mã lỗi máy như `positive_required` hoặc problem `type` nên ổn định qua bản dịch ngôn ngữ.
- Không tiết lộ stack trace, SQL, địa chỉ máy nội bộ, token, cookie hoặc dữ liệu cá nhân trong `detail`.
- Dùng đường dẫn trường như JSON Pointer nếu API đã định nghĩa quy tắc rõ ràng; bảo đảm client không nhầm `/quantity` với URI tài nguyên.
- Có thể dùng một request ID/correlation ID độc lập để tra log nội bộ.
- Tránh trả nội dung lỗi trái ngược với HTTP status, ví dụ HTTP `200 OK` nhưng body có `"status":422` khi request thực sự thất bại.

**Không phải lỗi nào cũng cần cùng body.** Lỗi framing chưa đủ để parse, lỗi trước TLS hoặc response từ proxy có thể không mang `application/problem+json`. `WWW-Authenticate` cho `401`, `Allow` cho `405` và `Retry-After` trong một số tình huống có vai trò giao thức riêng, không thể thay bằng một trường JSON tùy ý.

## 10. Kiểm tra theo lớp và phản hồi theo khả năng phục hồi của client

Client nên ứng xử dựa trên **nguyên nhân**, không tự động gửi lại mọi request `4xx`.

| Lỗi | Hành động client thường phù hợp | Tránh |
|---|---|---|
| `400` sai JSON/URI | Sửa cách mã hóa và tạo request; hiển thị trường nào nhập sai nếu có | Retry y nguyên liên tục. |
| `415` | Gửi media type/content coding được API hỗ trợ | Chỉ sửa `Accept` khi lỗi ở request `Content-Type`. |
| `422` validation | Cho người dùng sửa dữ liệu, giữ lại input nếu an toàn | Tự đoán sửa quy tắc nghiệp vụ. |
| `409` conflict | Tải lại trạng thái hiện tại, giải quyết xung đột rồi thử lại theo policy | Retry dồn dập không kiểm tra dữ liệu. |
| `412` | GET lại ETag/biểu diễn, so sánh và cập nhật lại có điều kiện | Bỏ `If-Match` để ép ghi đè. |
| `401` | Làm mới credentials/đăng nhập lại theo cơ chế hệ thống | Retry vô hạn với token đã hết hạn. |
| `403` | Kiểm tra quyền/role/tài nguyên; báo từ chối | Đổi `Origin` hoặc `Host` để vượt quyền. |
| `429` | Giảm tần suất, tôn trọng `Retry-After` khi được cung cấp | Gửi thêm nhiều request ngay lập tức. |
| `503` | Retry có backoff hợp lý nếu thao tác có thể retry an toàn | Tự gửi lại `POST` tạo dữ liệu mà không xét trùng lặp. |

**Tính idempotent và retry:** `GET`, `PUT` và `DELETE` có ngữ nghĩa idempotent theo HTTP; `POST` và `PATCH` không mặc định như vậy. Dù request thất bại trên mạng, server có thể **đã xử lý** trước khi client thấy response. Khi cần chống tạo trùng trên `POST`, API có thể hỗ trợ một khóa idempotency ở tầng ứng dụng với phạm vi/thời hạn rõ ràng. Không suy luận rằng cứ `5xx` hay timeout thì thao tác chắc chắn chưa được thực thi.

## 11. Bảo mật: đừng để validation và parser hiểu khác nhau

Sự khác biệt giữa các tầng phân tích là nguồn của nhiều lỗi bảo mật. Những tình huống đáng chú ý:

- **HTTP request smuggling:** các tầng proxy/backend không thống nhất framing hoặc xử lý header mâu thuẫn. Giải pháp là parser theo chuẩn, từ chối thông điệp mơ hồ và tránh tự viết bộ phân tích HTTP bằng chuỗi.
- **Header injection:** đưa CR/LF từ dữ liệu người dùng vào header hoặc response. Giải pháp là dùng API tạo header với kiểm tra field-value hợp lệ.
- **Path traversal:** router, proxy và ứng dụng giải mã `%2F`, `..` hoặc Unicode khác nhau. Giải pháp là chuẩn hóa tại ranh giới đáng tin cậy, từ chối target mơ hồ và kiểm tra resource access sau canonicalization.
- **Mass assignment:** JSON hợp lệ có thêm `"role":"admin"` hoặc `"price":0`; binder gán thẳng vào entity nhạy cảm. Giải pháp là input DTO/allowlist, kiểm tra quyền và chỉ cho phép thay đổi các field được công bố.
- **IDOR/BOLA:** body hoặc path có ID hợp lệ nhưng client không có quyền đối với object đó. Giải pháp là **kiểm tra phân quyền trên từng tài nguyên**, không chỉ validation cú pháp.
- **Thông tin lỗi quá chi tiết:** response lộ SQL hoặc stack trace. Giải pháp là problem type/code ổn định cho client, log chi tiết ở server với correlation ID và redaction.

**JSON hợp lệ không phải dữ liệu đáng tin**. Phải xác thực token, kiểm tra quyền và ràng buộc nghiệp vụ, kể cả khi toàn bộ schema đã pass.

### 11.1. Vị trí lỗi có thể là proxy chứ không phải ứng dụng

Nếu request bị từ chối ở CDN/WAF do header quá dài, Spring controller có thể **không hề nhận request**. Nếu TLS handshake hoặc DNS lỗi, client cũng không có HTTP response từ ứng dụng. Khi phân tích status, cần ghi nhận **lớp nào tạo response**, HTTP version, request ID và upstream được chọn. Không dựa vào status code để suy ra chắc chắn nơi gây lỗi.

### 11.2. Validation phải chống được race condition

Ngay cả khi ứng dụng đã kiểm tra `quantity <= stock`, trạng thái có thể đổi trước thao tác ghi. Dùng transaction, kiểm tra cập nhật có điều kiện, ràng buộc DB hoặc lock phù hợp. Nếu xung đột xảy ra, ứng dụng nên ánh xạ exception nghiệp vụ thành `409`/mã đã công bố, **không trả `500` không giải thích được cho client chỉ vì code kiểm tra trước đó đã pass**.

## 12. Java Spring Boot: ví dụ từ request tới response lỗi

Trong Spring Boot 3 / Spring Framework 6, một endpoint có thể tách rõ **binding**, **validation** và **domain logic**.

### 12.1. DTO và validation

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.net.URI;

record CreateOrderRequest(
        @NotBlank String sku,
        @NotNull @Min(1) Integer quantity) {
}

record OrderView(String id, String sku, int quantity) {
}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderView created = orderService.create(request);
        return ResponseEntity
                .created(URI.create("/v1/orders/" + created.id()))
                .body(created);
    }
}
```

`OrderService` là service ứng dụng phải tự định nghĩa. Ví dụ nhằm thể hiện **các lớp trách nhiệm**, không phải dự án độc lập có thể biên dịch khi thiếu service và các cấu hình.

- Nếu JSON không parse hoặc không bind được sang DTO, Spring MVC thường dùng lỗi request **`400`** (ví dụ `HttpMessageNotReadableException`).
- Với `@Valid` và Bean Validation, một request body bind được nhưng vi phạm `@NotBlank` hoặc `@Min(1)` thường gây `MethodArgumentNotValidException` và mặc định thường nhận **`400`** khi dùng cấu hình MVC mặc định.
- Service tiếp tục kiểm tra **tồn kho, đơn hiện hữu, phân quyền và giao dịch**. Những lỗi này cần ánh xạ riêng để client hiểu chính xác.

Để dùng `@Valid` và các annotation `jakarta.validation`, ứng dụng cần khai báo dependency Bean Validation/provider tương ứng. Không có annotation nào tự đảm bảo quy tắc stock hoặc quản lý transaction.

### 12.2. Chuyển xung đột nghiệp vụ thành `409`

Giả sử service ném `OutOfStockException` khi tồn kho hiện tại không đáp ứng yêu cầu. Có thể xử lý như sau:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorHandler {
    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ProblemDetail> outOfStock(
            OutOfStockException ex) {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setType(URI.create(
                "https://api.example.test/problems/inventory-conflict"));
        problem.setTitle("Inventory conflict");
        problem.setDetail(
                "Current stock is insufficient; refresh the item.");
        problem.setProperty("code", "OUT_OF_STOCK");

        return ResponseEntity
                .status(HttpStatus.CONFLICT)
                .body(problem);
    }
}
```

`OutOfStockException` là exception ứng dụng giả định. Khi gửi response thực tế, Spring có cơ chế hỗ trợ Problem Details nhưng việc cấu hình exception handlers/message converters quyết định định dạng body và headers. Client không nên lệ thuộc vào chuỗi `detail` có thể bản địa hóa; nên dùng `type` hoặc mã máy ổn định như `OUT_OF_STOCK`.

**Điểm thực hành quan trọng:** Không tự chuyển mọi lỗi `@Valid` từ `400` sang `422` chỉ vì muốn “RESTful hơn”. Nếu chọn `422` cho những lỗi schema đã parse được, cần định nghĩa tiêu chí nhất quán, handler phù hợp và test hành vi toàn API. Lỗi binding/JSON không parse vẫn nên được phân biệt trong log và response.

### 12.3. Mapping riêng cho các điều kiện HTTP

`If-Match` không được áp dụng chỉ vì method controller có tham số `@RequestHeader("If-Match")`. Service phải thực hiện **so sánh precondition đúng chuẩn** cùng kiểm soát cập nhật atomically, sau đó phản hồi `412` khi điều kiện không thỏa. Nếu API bắt buộc có precondition và thiếu, có thể chọn `428` theo hợp đồng. Dùng `409` cho những xung đột trạng thái không được thể hiện bằng precondition chuẩn.

## 13. Thực hành với `curl` trong môi trường kiểm thử

Những lệnh sau dành cho API giả định tại `http://localhost:8080` mà bạn quản lý. Response thực tế phụ thuộc cách ứng dụng định nghĩa endpoint, validation và trạng thái dữ liệu. `curl` thường tự tạo method POST và `Content-Length` phù hợp khi dùng `--data-binary`; đừng tự khai độ dài byte.

### 13.1. Request hợp lệ về schema

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"p-42","quantity":2}' \
  'http://localhost:8080/v1/orders'
```

Kết quả có thể là `201 Created` nếu đủ điều kiện; cũng có thể là `409` khi xung đột với trạng thái tồn kho, hoặc `401`/`403` nếu API yêu cầu xác thực/phân quyền mà request chưa đáp ứng. **Chỉ nhìn body chưa đủ kết luận status**.

### 13.2. JSON sai cú pháp

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"p-42","quantity":}' \
  'http://localhost:8080/v1/orders'
```

Server thường trả `400` vì parser JSON không đọc được; backend có thể không đi tới bước kiểm tra tồn kho.

### 13.3. Dữ liệu đúng cú pháp nhưng quantity vô lý

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"p-42","quantity":-2}' \
  'http://localhost:8080/v1/orders'
```

Body là JSON hợp lệ; nếu dùng Bean Validation mặc định ở Spring MVC, có thể nhận `400`; nếu API chủ động ánh xạ validation tương ứng, có thể nhận `422`. Không viết test chỉ khẳng định “bắt buộc `422`” nếu hợp đồng chưa quy định.

### 13.4. Media type không được hỗ trợ

```bash
curl --http1.1 -i \
  -H 'Content-Type: application/xml' \
  --data-binary '<order><sku>p-42</sku></order>' \
  'http://localhost:8080/v1/orders'
```

Với endpoint chỉ nhận JSON, `415` là phản hồi thường gặp. Không giải quyết bằng cách thêm `Accept: application/json`: `Accept` nói về kiểu **response**.

### 13.5. Kiểm tra điều kiện cập nhật

```bash
curl --http1.1 -i \
  -X PATCH \
  -H 'If-Match: "order-v7"' \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"deliveryNote":"Giao buổi sáng"}' \
  'http://localhost:8080/v1/orders/o-149'
```

Nếu ETag đã thay đổi, `412` phù hợp. Nếu API chưa hỗ trợ `PATCH` hoặc chưa triển khai cập nhật có điều kiện, kết quả có thể khác; cần đọc contract endpoint. Với lỗi xác thực, cũng có thể thấy `401`/`403` trước khi đánh giá precondition.

### 13.6. Đọc response lỗi theo status và body

Khi sử dụng `curl -i -v`, đối chiếu **status line**, các header quan trọng (`Content-Type`, `WWW-Authenticate`, `Allow`, `Retry-After`), rồi mới tới nội dung problem details nếu có. Khi chia sẻ log, che `Authorization`, cookie, mã xác thực và thông tin cá nhân.

## 14. Các tình huống debug thường gặp

| Triệu chứng | Bước điều tra quan trọng | Không nên kết luận vội |
|---|---|---|
| `400` ngay cả khi JSON nhìn đúng | Kiểm tra request-line, `Host`, framing, JSON parse và binding; xem proxy tạo lỗi hay controller tạo lỗi. | “Chắc chắn logic nghiệp vụ sai.” |
| `422` với trường quantity | Kiểm tra JSON parse đã qua, rule nào bị vi phạm, mã lỗi máy và schema phiên bản hiện tại. | “HTTP request sai cú pháp.” |
| `409` khi tạo đơn | Đọc trạng thái tồn kho, trạng thái đơn, unique constraints và transaction logs. | “Sửa dấu ngoặc trong JSON là hết.” |
| `412` khi PATCH | Đối chiếu ETag nhận lần trước và `If-Match` hiện tại, kiểm tra concurrent updates. | “Retry lại y nguyên sẽ thành công.” |
| `415` dù client có `Accept: application/json` | Kiểm tra `Content-Type` và content coding của **request**, controller `consumes`. | “Accept đã là JSON nên body chắc đúng.” |
| `405` khi gọi DELETE | Xem route và `Allow`, có thể endpoint chỉ hỗ trợ GET/POST. | “Tài nguyên không tồn tại.” |
| `401` hoặc `403` | Kiểm tra cơ chế xác thực, hạn token và quyền tài nguyên. | “Origin/Referer không đúng nên đổi Host cho qua.” |
| Browser báo CORS error | Xem preflight, `Access-Control-Allow-*`, status response thực từ mạng. | “Server chắc chắn chưa nhận request.” |
| Timeout hoặc TLS error | Kiểm tra DNS, handshake, kết nối, upstream, proxy; có thể chưa có response. | “Đó là HTTP `500`.” |

### 14.1. Log thế nào để tìm đúng tầng lỗi?

Một log hữu ích có thể gồm:

```text
requestId=req-7
method=POST
target=/v1/orders
responseStatus=422
errorCode=INVALID_QUANTITY
validationPath=/quantity
errorLayer=domain-validation
durationMs=12
```

Thông tin trên là ví dụ log có cấu trúc **do ứng dụng tự thiết kế**, không phải các field được HTTP chuẩn hóa. Cần ghi thêm correlation ID qua các tầng proxy để biết response được tạo ở đâu. **Không log token, mật khẩu, cookie, dữ liệu thẻ hoặc toàn bộ request body nhạy cảm**; dùng redaction và giới hạn quyền truy cập log.

## 15. Bài tập tình huống có đáp án

### Bài 1 — Chọn lỗi cú pháp HTTP

```text
GET /v1/products HTTP/1.1
Host: api.example.test
Host: other.example.test
```

Đây là lỗi nghiệp vụ hay lỗi cấu trúc request?

**Đáp án:** Lỗi **cấu trúc HTTP/1.1** vì có nhiều `Host`. Server phải trả `400 Bad Request`; chưa có lý do chạy logic tìm sản phẩm.

### Bài 2 — Phân biệt JSON parse và schema

Hai body: A là `{"quantity":}`; B là `{"quantity":-2}`. Body nào không parse được?

**Đáp án:** A **sai cú pháp JSON**, thường trả `400`. B **parse được**, nhưng có thể vi phạm schema/nghiệp vụ yêu cầu số lượng dương; `400` hoặc `422` tùy hợp đồng.

### Bài 3 — Chọn giữa `415` và `406`

API chỉ nhận request JSON và chỉ có thể trả response JSON. Client gửi `Content-Type: application/xml` và `Accept: application/pdf`. Có những vấn đề nào?

**Đáp án:** `Content-Type` không được endpoint hỗ trợ, nên `415` có thể là phản hồi phù hợp. `Accept` cũng yêu cầu response PDF mà endpoint không thể cung cấp, nên `406` có thể phù hợp nếu xử lý đến giai đoạn thương lượng response. **Không có thứ tự ưu tiên status chung bắt buộc** cho một request đồng thời sai nhiều điều kiện; tùy thứ tự kiểm tra của server, client cần sửa cả hai.

### Bài 4 — Số lượng hợp lệ nhưng vượt tồn kho

Request gửi `{"sku":"p-42","quantity":2}`. Schema pass, nhưng kho còn một sản phẩm. Có phải JSON sai cú pháp không?

**Đáp án:** Không. Đây là **xung đột trạng thái nghiệp vụ**; `409` thường phù hợp, hoặc API có thể chọn `422` theo hợp đồng. Phải đảm bảo kiểm tra tồn kho và trừ kho một cách nguyên tử.

### Bài 5 — ETag không khớp

Client sửa đơn với `If-Match: "order-v7"`, nhưng server hiện là `"order-v8"`. Mã nào phù hợp hơn: `409`, `412` hay `422`?

**Đáp án:** **`412 Precondition Failed`** vì request có **precondition HTTP** cụ thể không thỏa. Client nên GET lại tài nguyên và ETag, xem thay đổi rồi gửi lại một yêu cầu mới nếu còn hợp lệ.

### Bài 6 — Có cần luôn dùng `422` cho @Valid?

Spring MVC có DTO `@NotBlank` và `@Min(1)`; request body JSON hợp lệ nhưng vi phạm annotation. Client nói “HTTP chuẩn bắt buộc phải `422`” — đúng hay sai?

**Đáp án:** **Sai.** Spring MVC mặc định thường trả `400` cho `MethodArgumentNotValidException`. HTTP không bắt buộc mọi validation error phải là `422`. API có thể chọn `422` và cấu hình handler riêng nếu hợp đồng phân loại rõ.

### Bài 7 — Sai method trên đúng tài nguyên

`GET /health` thành công, nhưng `DELETE /health` không được endpoint hỗ trợ. Server biết method DELETE nhưng route không cho phép. Mã nào hợp lý?

**Đáp án:** **`405 Method Not Allowed`**, response phải kèm `Allow` theo trạng thái tài nguyên. `501` phù hợp khi server không hỗ trợ/không nhận diện chức năng method ở mức chung, không phải chỉ vì endpoint này không cho DELETE.

### Bài 8 — Response body có lỗi nhưng HTTP status lại 200

API trả:

```text
HTTP/1.1 200 OK
Content-Type: application/json

{"status":422,"error":"invalid_quantity"}
```

Thiết kế này có vấn đề gì?

**Đáp án:** Nếu request thực sự thất bại và thao tác không được thực hiện, HTTP `200 OK` có thể làm client, cache, monitoring hoặc SDK hiểu nhầm là thành công. Nên dùng **HTTP status tương ứng** và response body mô tả lỗi, ví dụ Problem Details, thay vì chỉ báo lỗi trong JSON khi tầng HTTP vẫn báo thành công.

### Bài 9 — Không có HTTP status

Client nhận lỗi TLS handshake khi gọi API. Có nên giải thích đó là `400` hoặc `422` vì body sai không?

**Đáp án:** Không. TLS handshake xảy ra **trước khi trao đổi HTTP request**. Có thể chưa có request được server ứng dụng parse, nên không có HTTP status code. Cần debug chứng chỉ, SNI, phiên bản TLS, kết nối và cấu hình proxy trước.

### Bài 10 — Lỗi xảy ra đồng thời

Request có token hết hạn và body JSON sai cú pháp. Server trả `401` thay vì `400`. Có thể kết luận server sai chuẩn không?

**Đáp án:** Không thể kết luận chỉ từ việc đó. Server có thể kiểm tra authentication trước khi đọc/parse content. Nhiều điều kiện lỗi cùng tồn tại, và **không có một thứ tự ưu tiên chung bắt buộc** giữa mọi bước validation/authentication cho tất cả server. Điều quan trọng là chính sách ổn định, không rò rỉ thông tin và status phản ánh bước từ chối.

## 16. Checklist thiết kế API và kiểm thử lỗi

| Câu hỏi | Điều cần xác minh |
|---|---|
| Có phân biệt cú pháp HTTP với nội dung không? | Kiểm tra request-line, Host, framing trước khi suy ra lỗi JSON. |
| Parser có phân biệt media type, decoding, JSON parse? | `415` khác `400` malformed content; `406` áp dụng cho response negotiation. |
| Schema và quy tắc miền có rõ ràng? | Kiểu dữ liệu, thiếu/null, giới hạn, trạng thái hợp lệ và quan hệ giữa field. |
| Mapping status có hợp đồng nhất quán? | `400`/`422` cho validation, `409` cho conflict, `412` cho precondition, v.v. |
| Authentication và authorization có tách biệt? | `401`/`403` không bị trộn với lỗi schema hoặc status ngẫu nhiên. |
| Response lỗi có hữu ích và an toàn? | Có problem type/mã lỗi ổn định, field path khi thích hợp, không lộ secrets. |
| Có bảo đảm invariants khi concurrent requests không? | Transaction, lock, optimistic concurrency và constraints được kiểm tra. |
| Client biết khi nào retry không? | Không retry y nguyên mọi `4xx`; xét `Retry-After`, idempotency và state mới. |
| Các tầng proxy có cùng cách parse? | Không có mâu thuẫn Content-Length/Transfer-Encoding, Host và target URI. |
| Debug có phân biệt response HTTP với lỗi kết nối? | DNS/TLS/timeout có thể không có status; correlation logs có nguồn tạo lỗi. |
| Ví dụ và test có kiểm tra đúng byte? | Content-Length dùng byte UTF-8; media type khớp body; test nhiều tầng lỗi. |

## Ghi nhớ

**“Không hợp lệ về cú pháp”** là request mà một tầng phân tích không thể hiểu hợp lệ theo quy tắc của nó: cú pháp/framing HTTP, media type hoặc parser JSON. **“Hợp lệ nhưng sai nghiệp vụ”** là request đã đi qua những bước đó nhưng không thỏa **quy tắc dữ liệu, điều kiện tài nguyên, quyền hoặc trạng thái hiện tại**. Cần xác định **tầng nào từ chối** thay vì coi mọi status `4xx` là một loại lỗi.

`400` thường dùng cho malformed request và nhiều lỗi validation; `415` cho kiểu content không được hỗ trợ; `422` cho content hiểu được nhưng không thể xử lý; `409` cho xung đột trạng thái; `412` cho HTTP precondition sai. Chọn status theo **ngữ nghĩa**, trả response lỗi nhất quán và đừng để server áp dụng thao tác khi validation, authorization hoặc transaction chưa bảo đảm an toàn.

**Tài liệu chuẩn tham khảo:** RFC 9110 (*HTTP Semantics*: status codes, methods, conditional requests); RFC 9112 (*HTTP/1.1 Message Syntax and Routing*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 9111 (*HTTP Caching*); RFC 9457 (*Problem Details for HTTP APIs*); RFC 7396 (*JSON Merge Patch*) và RFC 3986 (*URI Generic Syntax*).
