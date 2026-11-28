# Phân biệt 400, 415 và 422 theo định dạng, kiểu nội dung và tính hợp lệ

## 1. Ba request trông giống nhau nhưng lỗi ở ba lớp khác nhau

Giả sử hệ thống đối tác gọi **POST /v1/orders** để tạo đơn hàng. API quy định request body phải là **JSON**, có trường **externalOrderId** là chuỗi không rỗng, trường **quantity** là số nguyên lớn hơn hoặc bằng 1.

Ba trường hợp minh họa:

**Trường hợp A — JSON bị hỏng cú pháp:**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"P-42","quantity":1,}
~~~

Dấu phẩy thừa trước dấu ngoặc đóng làm nội dung **không phải JSON hợp lệ**. Một cách phản hồi thường phù hợp: **400 Bad Request**.

**Trường hợp B — body nhìn giống JSON nhưng khai báo kiểu nội dung khác:**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"externalOrderId":"P-42","quantity":1}
~~~

Nếu endpoint chỉ chấp nhận **application/json** và không hỗ trợ **text/plain** cho request này, một cách phản hồi phù hợp: **415 Unsupported Media Type**. Body nhìn “giống JSON” không làm Content-Type tự đổi thành JSON.

**Trường hợp C — JSON đúng cú pháp, đúng media type nhưng sai quy tắc dữ liệu:**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"P-42","quantity":0}
~~~

JSON hợp lệ, định dạng được hỗ trợ, nhưng **quantity = 0** vi phạm ràng buộc nghiệp vụ của endpoint. API có thể dùng **422 Unprocessable Content** để phân biệt với lỗi cú pháp. **400** cũng có thể được dùng cho lỗi validation nếu hợp đồng của dịch vụ thống nhất như vậy.

| Request | Lớp không đạt | Phản hồi thường chọn | Hành động sửa |
| --- | --- | --- | --- |
| A: JSON thiếu đúng cấu trúc | **Cú pháp thông điệp** | **400** | Sửa JSON rồi gửi lại |
| B: Content-Type không được hỗ trợ | **Kiểu nội dung được công bố/hỗ trợ** | **415** | Gửi đúng media type mà endpoint nhận |
| C: JSON hợp lệ nhưng quantity sai | **Ngữ nghĩa/ràng buộc nội dung** | **422** hoặc **400** theo hợp đồng | Sửa giá trị quantity |

Đây chính là chủ đề của bài trong chương **Mã trạng thái HTTP và metadata của phản hồi**, thuộc module **INTEGRATION_API_FUNDAMENTALS**. Khi API đóng vai trò **hợp đồng giữa các hệ thống**, việc phân biệt lỗi định dạng, lỗi media type và lỗi tính hợp lệ giúp client sửa đúng vấn đề, tránh retry vô ích, ghi log có ý nghĩa và duy trì tương thích khi API phát triển.

**Mục tiêu học tập:** nhận diện chính xác ba lớp lỗi; đọc HTTP request/response và metadata liên quan; thiết kế error contract nhất quán; thử nghiệm bằng curl; đánh giá bảo mật, độ tin cậy và trường hợp biên.

> **Nguyên tắc cốt lõi:** 400, 415 và 422 không phải ba cấp độ nghiêm trọng. Chúng mô tả **những nguyên nhân từ chối khác nhau**. Không có một quy tắc bắt buộc mọi API phải dùng 422 cho mọi lỗi validation; điều quan trọng là semantics phù hợp, hợp đồng nhất quán và client nhận được hướng sửa đúng.

## 2. Ý nghĩa nền tảng của từng status theo HTTP

### 2.1. 400 Bad Request

**400** có nghĩa máy chủ không thể hoặc không muốn xử lý request vì có điều được coi là lỗi phía client, chẳng hạn cú pháp request sai, framing không hợp lệ hoặc định tuyến yêu cầu sai lệch. Đây là mã khá **rộng**.

Trong API JSON, 400 thường được dùng khi:

- Body được khai báo là JSON nhưng **JSON không parse được**.
- Query parameter có cú pháp không hợp lệ.
- Một header bắt buộc cho thao tác bị sai định dạng, theo hợp đồng ứng dụng.
- URI/request target hoặc cấu trúc request vi phạm quy tắc mà máy chủ áp dụng.
- Dữ liệu vi phạm schema và **API cố ý quy ước mọi lỗi validation thành 400**.

Vì phạm vi rộng, một API trả 400 cần **mã lỗi máy đọc được** để phân biệt cú pháp với validation và các lỗi khác. Chỉ trả “Bad Request” khiến bên tích hợp khó biết phải sửa gì.

### 2.2. 415 Unsupported Media Type

**415** cho biết origin server từ chối phục vụ request vì nội dung có định dạng mà tài nguyên đích **không hỗ trợ**. Vấn đề có thể liên quan **Content-Type** hoặc **Content-Encoding**, hoặc phát hiện định dạng nội dung thực sự không được hỗ trợ theo cách xử lý của server.

Ví dụ endpoint chỉ nhận **application/json**, nhưng client gửi:

~~~http
Content-Type: application/xml
~~~

hoặc:

~~~http
Content-Type: text/plain
~~~

API có cơ sở để trả **415** trước khi cố hiểu body theo JSON schema.

Một trường hợp khác: body có **Content-Encoding: br** nhưng dịch vụ không hỗ trợ giải mã Brotli cho request. Server có thể trả 415 theo quy tắc về content coding không được hỗ trợ. Đừng chỉ gắn 415 với một chuỗi Content-Type.

### 2.3. 422 Unprocessable Content

**422** được dùng khi server hiểu kiểu nội dung, cú pháp request content đúng, nhưng **không thể xử lý những chỉ thị chứa trong nội dung đó**. Ví dụ:

- JSON có kiểu cấu trúc đúng cơ bản, nhưng **quantity = -3** trong thao tác đặt hàng.
- Ngày kết thúc trước ngày bắt đầu trong yêu cầu xuất báo cáo.
- Body chứa trường không thỏa mãn enum hoặc giới hạn dữ liệu đã công bố.
- Một quy tắc nghiệp vụ của payload bị vi phạm, dù cú pháp hợp lệ.

422 trước đây thường gắn với WebDAV; hiện tên **Unprocessable Content** và semantics được mô tả trong **RFC 9110**. Nên tránh chỉ giải thích 422 là “JSON sai schema” vì nó rộng hơn lỗi schema thuần túy, và ranh giới với 400/409 còn phụ thuộc chính sách endpoint.

### 2.4. Bảng quyết định tóm tắt

| Câu hỏi | Nếu câu trả lời là “không” | Mã thường dùng |
| --- | --- | --- |
| HTTP request có cú pháp/framing chấp nhận được không? | Request bản thân có lỗi | **400**, đôi khi mã khác theo chi tiết |
| Media type/coding của body có được endpoint hỗ trợ không? | Không thể/không muốn xử lý kiểu nội dung này | **415** |
| Body có đúng cú pháp của định dạng được hỗ trợ không? | JSON/XML không parse được | **400** |
| Chỉ thị/dữ liệu trong body có hợp lệ để xử lý không? | Sai miền giá trị hoặc quy tắc nội dung | **422** hoặc **400** theo hợp đồng |
| Dữ liệu hợp lệ nhưng xung đột trạng thái hiện tại của tài nguyên không? | Có xung đột | Cân nhắc **409** hoặc mã phù hợp khác |
| Request hợp lệ nhưng người gọi không đủ quyền? | Không | **401/403** theo điều kiện |

**Không có thứ tự toàn cục bắt buộc** giữa mọi kiểm tra. Một gateway có thể trả 401 hoặc 413 trước khi ứng dụng kiểm tra media type. Nếu request vừa sai Content-Type vừa sai JSON, response thực tế phụ thuộc lớp phát hiện đầu tiên và chính sách được công bố. Không thể yêu cầu server “luôn phải trả 415 trước 400” trong mọi triển khai.

## 3. Trước khi chọn status: đọc metadata của request

Để phân biệt chính xác, phải biết client đã gửi **điều gì** chứ không chỉ nhìn phần JSON được hiển thị trong log.

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Encoding: gzip
Content-Length: 128

[gzip-compressed bytes]
~~~

Các thông tin cần tách riêng:

| Thành phần | Câu hỏi | Liên quan lỗi nào? |
| --- | --- | --- |
| **Method và target** | Request gửi đúng thao tác/tài nguyên? | 400, 404, 405 và các lỗi khác |
| **Content-Type** | Body là JSON, XML, form hay multipart theo khai báo? | **415** nếu định dạng không hỗ trợ |
| **Content-Encoding** | Body đã được mã hóa gzip/br/loại khác? | **415** nếu coding không hỗ trợ |
| **Content-Length / framing** | Message body được phân định theo byte thế nào? | **400** hoặc lỗi tầng HTTP khác nếu framing sai |
| **Accept** | Client nhận được các media type response nào? | Thường liên quan **406**, không phải 415 |
| **Authorization** | Caller đã chứng thực và có quyền? | **401/403** hoặc lỗi bảo mật tương ứng |
| **Body thực tế** | Decode và parse được không, dữ liệu có đúng schema/semantics không? | **400** hoặc **422** theo tình huống |

**Content-Type mô tả nội dung của body đang gửi**, còn **Accept mô tả kiểu response mà client muốn nhận**. Đây là hai hướng trao đổi khác nhau. Nhầm hai header này là nguyên nhân phổ biến dẫn tới chẩn đoán sai 406/415.

### 3.1. Content-Type không phải phần mở rộng tên tệp

Một body văn bản chứa chuỗi mở đầu bằng dấu ngoặc nhọn không tự mang media type JSON. Server xem xét **Content-Type** và chính sách tài nguyên đích. Một số server có thể suy luận định dạng từ byte hoặc chấp nhận request thiếu header, nhưng **không nên thiết kế client dựa trên việc server tự đoán**.

Ví dụ:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: text/plain

{"externalOrderId":"P-42","quantity":1}
~~~

Nếu API hỗ trợ **text/plain** và định nghĩa cách xử lý text, nó có thể chấp nhận. Nếu API chỉ hỗ trợ **application/json**, nó có thể trả 415. **Status phụ thuộc những định dạng mà tài nguyên thực sự hỗ trợ**, không phụ thuộc hình dạng dữ liệu mà lập trình viên nhìn thấy.

### 3.2. Media type gồm type, subtype và tham số

Một Content-Type có thể gồm media type và các tham số, chẳng hạn:

~~~http
Content-Type: application/json
~~~

~~~http
Content-Type: application/json; charset=utf-8
~~~

~~~http
Content-Type: application/vnd.example.order+json
~~~

**application/json** là kiểu phổ biến cho JSON. Với JSON trao đổi giữa hệ thống, **UTF-8** là lựa chọn tương thích phổ biến và cần tuân theo các quy tắc mã hóa liên quan. Tham số **charset** không được định nghĩa như một cơ chế đổi ngữ nghĩa cho media type **application/json** trong RFC 8259; client và server không nên tự biến một giá trị charset thành quy tắc riêng gây bất tương thích.

**application/vnd.example.order+json** có hậu tố cấu trúc **+json**, nhưng không có nghĩa mọi endpoint chỉ nhận application/json đều tự chấp nhận tất cả vendor media type. Các bên cần công bố tập Content-Type hỗ trợ. Tương tự, Content-Type có cấu trúc đúng vẫn có thể bị 415 nếu không thuộc tập đó.

### 3.3. Content-Encoding khác Content-Type

~~~http
Content-Type: application/json
Content-Encoding: gzip
~~~

Nghĩa là biểu diễn có kiểu JSON nhưng nội dung được gzip để truyền/tiếp nhận. Server phải hỗ trợ content coding và giải nén theo đúng quy tắc trước khi parse JSON.

- **Content-Type được hỗ trợ, Content-Encoding không được hỗ trợ:** có thể là **415**.
- **Content-Encoding được hỗ trợ nhưng byte gzip bị hỏng:** là lỗi giải mã dữ liệu; nhiều API chọn **400**, nhưng mã cụ thể phải được hợp đồng xác định.
- **Giải nén thành JSON sai cú pháp:** thường là **400**.
- **Giải nén thành JSON hợp lệ nhưng dữ liệu sai nghiệp vụ:** cân nhắc **422** hoặc **400** theo contract.

**Transfer-Encoding** của HTTP/1.1 và **Content-Encoding** không đồng nghĩa. Transfer coding phục vụ framing/transport; content coding liên quan đến biểu diễn nội dung.

## 4. Mô hình kiểm tra nhiều lớp: từ byte đến nghiệp vụ

Một cách phân tích hữu ích là tách năm lớp:

~~~mermaid
flowchart TD
    A["HTTP request đến server"] --> B{"Cú pháp / framing request chấp nhận được?"}
    B -->|Không| E400["400 hoặc lỗi HTTP phù hợp"]
    B -->|Có| C{"Media type và content coding được hỗ trợ?"}
    C -->|Không| E415["415 Unsupported Media Type"]
    C -->|Có| D{"Giải mã và parse đúng định dạng?"}
    D -->|Không| F400["400 Bad Request thường gặp"]
    D -->|Có| E{"Schema / chỉ thị trong body hợp lệ?"}
    E -->|Không| E422["422 hoặc 400 theo contract"]
    E -->|Có| F["Kiểm tra quyền, xung đột tài nguyên và xử lý nghiệp vụ"]
    F --> G["2xx hoặc status phù hợp khác"]
~~~

Đây là **sơ đồ tư duy**, không phải yêu cầu thực thi mọi middleware theo đúng trình tự. Xác thực, kiểm tra quota, body limit, routing hoặc bảo vệ hạ tầng có thể diễn ra trước bước parse và trả 401, 403, 413, 429... Các status 400/415/422 chỉ phân loại một số dạng từ chối, không thay thế toàn bộ mã trạng thái HTTP.

### 4.1. Ba tầng xác thực nội dung

**Tầng 1 — Nhận diện media type/coding:**

Server đọc Content-Type, Content-Encoding, xác định có khả năng xử lý định dạng đã khai báo hay không. Nếu không, **415** thường mô tả vấn đề.

**Tầng 2 — Parse biểu diễn:**

Parser nhận JSON/XML/multipart được hỗ trợ, kiểm tra cú pháp. JSON lỗi dấu phẩy, thiếu dấu nháy, chuỗi chưa đóng... thường dẫn tới **400**. Đây là lỗi trước khi có đối tượng dữ liệu hợp lệ để áp quy tắc nghiệp vụ.

**Tầng 3 — Đánh giá dữ liệu và chỉ thị:**

JSON đã parse thành công nhưng thiếu trường cần thiết, trường sai kiểu, số lượng không hợp lệ, dữ liệu vượt giới hạn ngữ nghĩa hoặc trái quy tắc nghiệp vụ. Có thể phân loại **422**. Nếu contract thống nhất gom validation thành **400**, cũng có thể dùng 400 với mã lỗi cụ thể trong response.

### 4.2. Cần phân biệt ba kiểu “định dạng”

Cụm “sai định dạng” có thể ám chỉ nhiều nguyên nhân:

| Người báo lỗi nói | Câu hỏi làm rõ | Phân loại phù hợp |
| --- | --- | --- |
| “Sai định dạng” vì gửi XML tới API JSON | Endpoint có nhận **application/xml** không? | Thường **415** |
| “Sai định dạng” vì JSON có dấu phẩy thừa | Parser có đọc được JSON không? | Thường **400** |
| “Sai định dạng” vì ngày là chuỗi **27-11-2026** thay vì ISO 8601 | Đây là chuỗi JSON hợp lệ nhưng sai format theo schema? | Thường **422**, hoặc **400** theo contract |
| “Sai định dạng” vì Content-Encoding khai báo gzip nhưng server không hỗ trợ | Coding này có được hỗ trợ? | Thường **415** |
| “Sai định dạng” vì body vượt giới hạn byte | Có vượt maximum body không? | Thường **413**, không phải 422 |

Không nên chọn mã chỉ dựa trên chữ “format” trong thông báo lỗi nội bộ. Hãy xác định **lớp nào không đạt**.

## 5. 400: cú pháp request và biểu diễn không thể parse

### 5.1. JSON bị lỗi cú pháp

Request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"P-42","quantity":1,}
~~~

Đây là JSON **không hợp lệ** vì có dấu phẩy kết thúc object. Response ví dụ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Request body không phải JSON hợp lệ",
  "status": 400,
  "code": "MALFORMED_JSON",
  "detail": "Không thể đọc cú pháp JSON của request."
}
~~~

**MALFORMED_JSON** là mã lỗi do API ví dụ tự định nghĩa. Không có yêu cầu mọi server dùng tên này; nên chọn tên ổn định và công bố.

Các lỗi JSON khác thường rơi vào cùng nhóm:

~~~text
{"quantity": 1,}        <- Dấu phẩy cuối object
{'quantity': 1}         <- JSON không cho phép nháy đơn làm dấu chuỗi
{"quantity": 01}        <- JSON number không cho phép số 0 đầu dạng này
{"quantity": 1          <- Thiếu dấu đóng object
{"note": "chưa đóng}    <- Chuỗi chưa đóng
~~~

**Lưu ý:** JSON **null**, **false**, **0**, **""**, **[]** và **{}** đều là những giá trị JSON hợp lệ về cú pháp. Chúng có thể sai schema hoặc nghĩa vụ nghiệp vụ đối với endpoint, nhưng **không phải lỗi cú pháp JSON**.

### 5.2. Query, header và đường dẫn có thể dẫn tới 400

Không phải 400 nào cũng do body:

~~~http
GET /v1/orders?pageSize=abc HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

Nếu endpoint định nghĩa **pageSize** là số nguyên, server có thể trả **400** vì tham số query không hợp lệ. Lỗi này không phải “JSON trong body sai nghiệp vụ”; có thể request GET không có body.

Một số API chọn 400 cho header tham số bị lỗi, phần path không đúng cấu trúc hoặc encoding URI không hợp lệ. Với một số lỗi HTTP cấp thấp, request thậm chí chưa tới handler nghiệp vụ và gateway có thể tự trả 400.

### 5.3. 400 là mã rộng, không phải đồng nghĩa “JSON sai”

RFC 9110 cho phép 400 mô tả nhiều vấn đề phía request. Vì vậy một API có thể dùng:

~~~text
400 + code=MALFORMED_JSON
400 + code=INVALID_QUERY_PARAMETER
400 + code=MISSING_REQUIRED_FIELD
400 + code=INVALID_FIELD_VALUE
~~~

Nếu quyết định như vậy, cần **mã lỗi ổn định, vị trí trường và mô tả cách sửa** để client không phải đọc chuỗi tiếng Việt. Điểm yếu của việc “mọi lỗi đều 400” là khó phân loại qua metrics HTTP status; bù lại, tính nhất quán có thể dễ duy trì nếu đội phát triển và đối tác đã thống nhất.

Không thay 400 bằng 422 chỉ để “trông chuyên nghiệp hơn”. Cần chọn **rõ tiêu chí**, áp dụng thống nhất và kiểm thử.

## 6. 415: body có kiểu nội dung/coding không được hỗ trợ

### 6.1. Gửi text/plain tới endpoint chỉ nhận JSON

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"externalOrderId":"P-42","quantity":1}
~~~

Nếu endpoint chỉ nhận **application/json**:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Kiểu nội dung không được hỗ trợ",
  "status": 415,
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "detail": "Endpoint này chấp nhận request body application/json."
}
~~~

Điểm cần hiểu: máy chủ không cần chứng minh chuỗi trong body là JSON hợp lệ trước khi từ chối. **Content-Type: text/plain** đã không phù hợp contract.

### 6.2. Gửi XML tới endpoint không hỗ trợ XML

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml

<Order><Quantity>1</Quantity></Order>
~~~

**application/xml** là media type hợp lệ. Nó chỉ **không được endpoint này hỗ trợ** nếu tài nguyên không có bộ xử lý XML. Đây là lý do 415 khác với “request hoàn toàn không có định dạng hợp lệ”.

Nếu endpoint thực sự hỗ trợ cả XML và JSON, không nên trả 415 chỉ vì request dùng XML. Khi đó XML hỏng cú pháp có thể dẫn tới 400; XML hợp lệ nhưng sai XSD hoặc quy tắc ứng dụng có thể dẫn tới 422/400 theo chính sách.

### 6.3. Thiếu Content-Type xử lý thế nào?

Request có body nhưng không khai báo Content-Type:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Length: 39

{"externalOrderId":"P-42","quantity":1}
~~~

Một server có thể từ chối vì không có metadata cần thiết, ví dụ trả 415 hoặc 400 theo hợp đồng. Một server khác có thể nhận diện định dạng theo cách riêng. **Không có quy tắc chung rằng mọi request thiếu Content-Type phải trả chính xác 415**.

Nếu endpoint chỉ nhận JSON và yêu cầu Content-Type, tài liệu cần nêu rõ:

- Content-Type có **bắt buộc** khi body hiện diện không?
- Chấp nhận **application/json** và những biến thể nào?
- Thiếu Content-Type trả status và mã lỗi gì?
- Không có body khác gì body rỗng khi requestBody bắt buộc?

**Khuyến nghị:** đừng buộc client phụ thuộc vào khả năng server tự đoán định dạng.

### 6.4. Content-Encoding không được hỗ trợ

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: br
Content-Length: 1024

[bytes được mã hóa Brotli]
~~~

Nếu server chỉ hỗ trợ request body không nén hoặc gzip, có thể phản hồi **415** cho content coding không được hỗ trợ. Phải tách tình huống này khỏi **gzip được hỗ trợ nhưng dữ liệu gzip bị hỏng**: trường hợp sau là lỗi dữ liệu/giải mã, mã có thể do hợp đồng quy định, không tự động mặc định 415.

### 6.5. Vendor media type và versioning

~~~http
Content-Type: application/vnd.company.order.v2+json
~~~

Hậu tố **+json** chỉ gợi ý một cú pháp có cấu trúc JSON; nó không bắt buộc endpoint v1 nhận media type này. Nếu dịch vụ chỉ công bố **application/json** và media type riêng v1, nó có thể trả 415 cho v2.

Khi dùng versioning bằng media type, cần ghi chính xác những kiểu nào được hỗ trợ, cách client chuyển phiên bản, và phản hồi khi nhận kiểu cũ/mới. Tránh tự suy luận một media type chỉ dựa vào việc body có thể parse như JSON.

## 7. 422: cú pháp đúng nhưng chỉ thị trong nội dung không xử lý được

### 7.1. Giá trị vượt miền nghiệp vụ

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "externalOrderId": "P-42",
  "quantity": 0
}
~~~

JSON đúng cú pháp, Content-Type đúng. Nếu hợp đồng yêu cầu **quantity >= 1**, API có thể chọn:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải lớn hơn hoặc bằng 1."
    }
  ]
}
~~~

Ở đây **errors** là **trường mở rộng của ứng dụng**, không phải trường bắt buộc của chuẩn Problem Details. **/quantity** là đường dẫn đến trường body theo quy ước JSON Pointer, không phải đường dẫn API.

Lỗi thuộc nhóm **không thể xử lý nội dung đúng cú pháp**. Nếu hệ thống đã thống nhất dùng 400 cho schema validation, cùng tình huống cũng có thể trả **400** nhưng phải nhất quán và công bố rõ.

### 7.2. Cú pháp JSON hợp lệ nhưng kiểu dữ liệu không đúng schema

~~~json
{
  "externalOrderId": "P-42",
  "quantity": "hai"
}
~~~

Chuỗi **"hai"** là JSON hợp lệ. Nhưng nếu **quantity** bắt buộc là integer, request **không hợp lệ theo schema**. Nhiều API đặt lỗi này vào **422**; một số khác đặt vào **400** vì coi cấu trúc body không thỏa contract đầu vào.

Không gọi đây là lỗi parser JSON. Parser đã đọc thành công một object chứa trường quantity kiểu string. Sai xảy ra ở **bước kiểm tra schema/kiểu của ứng dụng**.

### 7.3. Ràng buộc giữa nhiều trường

~~~json
{
  "startAt": "2026-11-27T10:00:00Z",
  "endAt": "2026-11-27T09:00:00Z"
}
~~~

Hai chuỗi ngày có thể đúng dạng ISO 8601, JSON hợp lệ, nhưng **endAt trước startAt**. Đây là lỗi quy tắc nội dung, thường phù hợp **422** hoặc 400 theo contract.

### 7.4. Quy tắc nghiệp vụ không luôn là 422

Giả sử client tạo đơn với **externalOrderId = P-42** đã được một đơn khác sử dụng. Request hoàn toàn hợp lệ về cú pháp và schema nhưng xung đột với trạng thái hiện tại.

~~~text
POST /orders với externalOrderId = P-42
                 |
                 v
Tài nguyên khác đã dùng externalOrderId này
~~~

Khi đó **409 Conflict** thường biểu đạt xung đột trạng thái tài nguyên tốt hơn 422. Tương tự, khi **If-Match** không còn khớp ETag, **412 Precondition Failed** mô tả tiền điều kiện HTTP bị thất bại.

**Không gom mọi lỗi nghiệp vụ vào 422**. Cần phân biệt **nội dung không đáp ứng quy tắc dữ liệu** với **xung đột ở trạng thái hiện tại**, **phân quyền**, **quota**, **bộ điều kiện HTTP** và **downstream**.

### 7.5. Các trạng thái giá trị cần được phân biệt

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

~~~json
{}
~~~

Cả ba đều có cú pháp JSON hợp lệ. Nhưng hợp đồng có thể yêu cầu:

- **Thiếu note:** dùng giá trị mặc định.
- **note = null:** xóa giá trị hoặc không chấp nhận, tùy nghiệp vụ.
- **note = "":** chuỗi rỗng hợp lệ hoặc vi phạm minLength.

Đừng coi JSON có một khóa null là “sai định dạng” ở tầng cú pháp. Các lựa chọn chấp nhận/từ chối nằm ở schema và ngữ nghĩa; nếu từ chối, thường cân nhắc 422 hoặc 400 theo contract.

## 8. So sánh ranh giới 400 và 422 bằng ví dụ một endpoint

Giả sử API chấp nhận duy nhất JSON object:

~~~json
{
  "externalOrderId": "P-42",
  "quantity": 2,
  "shippingMethod": "standard"
}
~~~

Quy tắc được công bố:

- **externalOrderId:** string không rỗng.
- **quantity:** integer từ 1 đến 100.
- **shippingMethod:** một trong **standard**, **express**.
- Tài nguyên được tạo cho tenant đã xác thực.

| Body hoặc điều kiện | Có parse JSON thành công không? | Lỗi nằm ở đâu? | Phản hồi thường dùng |
| --- | --- | --- | --- |
| **{"quantity":1,}** | Không | Cú pháp JSON | **400** |
| **{"quantity":** | Không | Cú pháp JSON | **400** |
| **[]** | Có | Schema yêu cầu object | **422** hoặc **400** |
| **{}** | Có | Thiếu trường required | **422** hoặc **400** |
| **{"quantity":0}** | Có | Min value, có thể thêm lỗi thiếu trường | **422** hoặc **400** |
| **{"quantity":"2"}** | Có | Sai kiểu string/integer | **422** hoặc **400** |
| **{"shippingMethod":"drone"}** | Có | Không thuộc enum | **422** hoặc **400** |
| **{"quantity":2,"shippingMethod":"standard"}** | Có | Thiếu externalOrderId | **422** hoặc **400** |
| JSON hoàn chỉnh nhưng Content-Type **text/plain** | Có thể parse nếu thử, nhưng không cần | Media type không hỗ trợ | **415** |
| JSON hợp lệ với **Content-Encoding** không hỗ trợ | Chưa thể giải mã | Content coding | **415** |
| JSON hợp lệ nhưng ID thuộc tenant khác | Có | Phân quyền | **403** hoặc **404** theo bảo mật |
| JSON hợp lệ nhưng externalOrderId đã tồn tại | Có | Xung đột hiện trạng | Cân nhắc **409** |

**Tính hợp lệ** cần được diễn giải theo nhiều mức:

1. **Syntax validity:** chuỗi byte có phải JSON hợp lệ?
2. **Structural validity:** object có trường/kiểu đúng schema không?
3. **Domain validity:** giá trị và quan hệ giữa trường có tuân thủ nghiệp vụ không?
4. **State validity:** thao tác có được phép trong trạng thái hiện tại của hệ thống không?
5. **Authorization:** caller có được thực hiện thao tác đó không?

Trong ví dụ này, một API có thể chọn **400 cho syntax**, **422 cho structural/domain**, **409 cho state conflict**, **403 cho quyền**. Một API khác có thể chọn **400 cho syntax và structural/domain**. Hai cách vẫn có thể hợp lý nếu được mô tả rõ, bảo đảm nhất quán và không nhầm các lỗi không liên quan.

## 9. Phân biệt 415 với 406: Content-Type khác Accept

Một nhầm lẫn thường gặp là dùng 415 khi server không thể trả **response** đúng kiểu client yêu cầu. Trường hợp đó cần xem xét **406 Not Acceptable**, vì **415** liên quan đến định dạng **request content**.

### 9.1. Content-Type của request: tôi gửi thứ gì?

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<Order><Quantity>2</Quantity></Order>
~~~

Nếu endpoint không nhận XML nhưng có thể trả JSON, nó vẫn có thể từ chối **415**. **Accept: application/json** không biến request XML thành request JSON.

### 9.2. Accept của request: tôi muốn nhận response dạng gì?

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Accept: application/xml

~~~

Nếu endpoint chỉ có thể cung cấp **application/json** và không đáp ứng điều kiện Accept, **406** có thể phù hợp. Theo semantics HTTP, server cũng có những lựa chọn phản hồi khác trong các trường hợp thương lượng; không có quy tắc mọi Accept không khớp đều bắt buộc 406. Quan trọng là contract không nhầm giữa **media type request** và **representation response**.

### 9.3. Cùng một request có thể sai cả hai

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/xml

<Order><Quantity>2</Quantity></Order>
~~~

Giả sử API chỉ nhận JSON và chỉ trả JSON. Request này có thể bị từ chối vì **Content-Type** (415) hoặc điều kiện nhận response không phù hợp (406) tùy thứ tự đánh giá. Không nên yêu cầu một hệ thống đa tầng bảo đảm một thứ tự lỗi tuyệt đối nếu không có lý do và hợp đồng cụ thể.

## 10. Các tình huống biên thường bị phân loại sai

### 10.1. Body quá lớn: 413 thay vì 400/422/415

~~~text
Content-Type: application/json
Body size: 20 MiB
Endpoint limit: 1 MiB
~~~

Nếu request content lớn hơn mức server sẵn sàng xử lý, **413 Content Too Large** thường phù hợp. Không cần phải parse đủ 20 MiB để rồi trả 422 “quá nhiều items”. Gateway có thể từ chối sớm khi thấy Content-Length hoặc khi đọc tới giới hạn.

Nếu JSON nhỏ nhưng mảng vượt **maxItems** được công bố, đó lại là lỗi giới hạn **số phần tử** chứ không nhất thiết vượt body size: có thể là 422/400 theo contract. **Byte limit** và **schema limit** là hai điều kiện khác nhau.

### 10.2. Body rỗng khi requestBody bắt buộc

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 0

~~~

Một request có body rỗng không giống JSON value **null**. Với endpoint bắt buộc body, nhiều API chọn **400** cho thiếu body hoặc **422** cho nội dung không thỏa contract. Nếu parser coi chuỗi rỗng là JSON không parse được, 400 là lựa chọn tự nhiên.

Nếu endpoint **không yêu cầu body**, body rỗng có thể hợp lệ và không nên tự động trả lỗi. Hợp đồng phải nói rõ **body có bắt buộc không** và cách xử lý các trạng thái thiếu/rỗng/null.

### 10.3. Multipart/form-data và boundary

~~~http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=----demo-boundary

[multipart bytes]
~~~

Ở multipart, tham số **boundary** giúp parser nhận diện các phần dữ liệu. Nếu endpoint chỉ nhận JSON, multipart thường là **415**. Nếu endpoint nhận multipart nhưng boundary bị thiếu/hỏng hoặc nội dung không theo cấu trúc multipart, đó là **lỗi cú pháp/parse**, có thể là **400**.

Không kết luận “bất kỳ lỗi multipart nào đều là 415”. Cần hỏi **media type có được hỗ trợ không** rồi mới hỏi **multipart có đúng cú pháp và hợp đồng không**.

### 10.4. Dữ liệu đúng kiểu nhưng sai charset hoặc encoding

~~~http
Content-Type: application/json
~~~

Dữ liệu JSON trong giao tiếp mở dùng UTF-8 theo yêu cầu tương thích của JSON hiện đại; nếu body chứa byte không phải UTF-8 hợp lệ trong điều kiện phải UTF-8, đó là vấn đề **giải mã/cú pháp nội dung**, thường dẫn đến 400. Không tự động phân loại mọi vấn đề byte thành 415, vì media type vẫn được hỗ trợ.

Nếu API không hỗ trợ một **content coding** được khai báo, đó có thể là 415. Đừng nhầm character encoding với content coding như gzip.

### 10.5. Unsupported method: 405, không phải 415

~~~http
PATCH /v1/order-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{}
~~~

Nếu tài nguyên không hỗ trợ PATCH, **405 Method Not Allowed** có thể phù hợp, thường kèm **Allow** liệt kê phương thức được hỗ trợ. Content-Type JSON có thể hoàn toàn hợp lệ; vấn đề là **phương thức với tài nguyên đích**.

### 10.6. Có JSON hợp lệ nhưng không có quyền: 401/403

Một request đặt hàng đúng schema nhưng token không hợp lệ có thể bị từ chối bằng **401**, còn caller không có quyền trên tenant thì có thể **403** hoặc **404** theo chính sách che giấu tài nguyên. Không được “ưu tiên validation đến mức làm lộ dữ liệu hay cấu trúc nội bộ” trước kiểm tra quyền theo ý muốn.

### 10.7. Điều kiện HTTP thất bại: 412

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-v3"

{"note":"Giao buổi sáng"}
~~~

Nếu ETag hiện tại khác **"order-v3"**, **412 Precondition Failed** phù hợp hơn 422 “note hợp lệ nhưng không cập nhật được”. Điều kiện HTTP và ràng buộc nội dung là những lớp khác nhau.

### 10.8. Quota và downstream: 429/5xx

Khi body đã hoàn toàn hợp lệ nhưng tenant vượt quota, **429 Too Many Requests** thường phản ánh chính sách tốc độ. Khi downstream không sẵn sàng, **503 Service Unavailable** hoặc **502/504** có thể xuất hiện tùy gateway và nguyên nhân. Không đổi thành 422 chỉ vì kết quả xử lý không thành công.

## 11. Thiết kế error response: status đi cùng metadata có thể dùng được

HTTP status xác định **nhóm lỗi**, nhưng tích hợp thực tế cần hơn thế. Một response hữu ích nên giúp client biết:

- Lỗi nằm ở **request target, header, media type, cú pháp body, trường dữ liệu hay trạng thái hệ thống**?
- Có **mã lỗi ổn định** để client xử lý bằng chương trình không?
- Nếu sai trường, biết **trường nào**, **quy tắc nào** và cách sửa an toàn?
- Có **requestId/traceId** để đối soát log không?
- Có nên retry hay phải sửa request trước?
- Phản hồi có chứa thông tin nhạy cảm cần che giấu không?

### 11.1. Problem Details là một lựa chọn chuẩn hóa

Theo **RFC 9457**, một response lỗi HTTP có thể dùng media type **application/problem+json**. Các member tiêu chuẩn gồm **type**, **title**, **status**, **detail**, **instance**; một số member có thể không hiện diện.

Ví dụ lỗi validation:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-42

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request content không đáp ứng quy tắc",
  "status": 422,
  "detail": "Có hai trường cần chỉnh sửa.",
  "instance": "/v1/orders",
  "code": "VALIDATION_FAILED",
  "requestId": "req-42",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity phải từ 1 đến 100."
    },
    {
      "path": "/externalOrderId",
      "code": "REQUIRED",
      "message": "externalOrderId là trường bắt buộc."
    }
  ]
}
~~~

Trong ví dụ:

- **type/title/status/detail/instance** tuân theo mô hình Problem Details.
- **code/requestId/errors** là **extension members của hợp đồng ví dụ**, không phải bắt buộc của mọi Problem Details.
- **instance** ở đây là định danh vị trí liên quan tới lần lỗi được ghi, không đồng nghĩa bắt buộc phải là endpoint hoặc JSON Pointer.
- **errors[].path** dùng JSON Pointer để trỏ tới trường trong **request body**, theo quy ước do ứng dụng công bố.

Không nên dùng nội dung câu chữ **detail** làm khóa logic vì có thể thay đổi theo ngôn ngữ hoặc cải tiến thông báo. Client nên dựa vào **status + type/code ổn định + path khi cần**.

### 11.2. Ba response cùng cấu trúc nhưng khác nguyên nhân

**400 — không parse được:**

~~~json
{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON",
  "status": 400,
  "code": "MALFORMED_JSON"
}
~~~

**415 — media type không được hỗ trợ:**

~~~json
{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported Media Type",
  "status": 415,
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "supportedMediaTypes": ["application/json"]
}
~~~

**422 — validation không đạt:**

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Validation Failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {"path": "/quantity", "code": "MIN_VALUE"}
  ]
}
~~~

**supportedMediaTypes** cũng là extension của ứng dụng. Không có một response field bắt buộc chung cho mọi 415 liệt kê supported media types. Nếu đưa vào, phải bảo đảm dữ liệu phù hợp từng endpoint và không tiết lộ cấu hình nhạy cảm.

### 11.3. Response metadata cũng phải đúng

- **HTTP status thực** phải nhất quán với trường **status** trong body nếu body chứa trường đó.
- **Content-Type: application/problem+json** phải phù hợp với cấu trúc JSON trả về.
- Nếu server trả lỗi do gateway, body có thể khác schema nghiệp vụ; client cần xử lý an toàn.
- **Content-Length** nếu có phải đo đúng byte body theo quy tắc HTTP, không phải số ký tự hiển thị.
- **Retry-After** dùng với những lỗi phù hợp như 429/503, **không phải hướng dẫn mặc định cho 400/415/422**.
- **Cache-Control** cần phản ánh tính nhạy cảm và khả năng cache của response lỗi cụ thể; không tự dùng no-store cho mọi trường hợp mà không xét yêu cầu.

## 12. Những quy ước nên công bố trong hợp đồng API

Một bảng quy tắc giúp cả team backend và các đối tác xử lý nhất quán:

| Mục | Ví dụ chính sách | Điều cần kiểm chứng |
| --- | --- | --- |
| Media type nhận | **application/json** cho POST /orders | Gửi text/plain/XML trả 415 |
| Coding nhận | Body không nén hoặc gzip theo cấu hình | Coding không hỗ trợ trả lỗi đã công bố |
| Cú pháp | JSON phải parse được, byte hợp lệ | Dấu phẩy thừa trả 400 |
| Validation | JSON đúng cú pháp nhưng sai schema/quy tắc trả **422** | Số 0, thiếu required, enum sai |
| Query/header validation | 400 kèm mã lỗi chỉ tên trường | pageSize=abc trả lỗi máy đọc được |
| Business conflict | 409 cho externalOrderId trùng intent khác | Không tạo trùng |
| Quá lớn | 413 khi vượt giới hạn byte request | Không đọc/ghi vô hạn |
| Lỗi nghiệp vụ có đường sửa | code/path không thay đổi tùy ngôn ngữ | Client không parse message |
| Error Content-Type | **application/problem+json** nếu triển khai | SDK đọc được cả lỗi gateway ngoài chuẩn |
| Bảo mật | Không echo token, mật khẩu, PII | Kiểm thử log và response |
| Tương thích | Giữ stable status, code, path semantics | Contract test với client cũ |

**Đây là một ví dụ chính sách**, không phải bảng bắt buộc của chuẩn HTTP. Nếu sản phẩm của tổ chức đã quy định **400 cho mọi lỗi validation**, cần giữ chính sách đó nhất quán cho client hiện hữu hoặc thực hiện migration có phiên bản, thay vì tự ý đổi sang 422.

## 13. OpenAPI 3.1: mô tả kiểu nội dung, schema và lỗi

Ví dụ hợp đồng rút gọn cho **POST /v1/orders**:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Tạo đơn hàng
      description: >
        Request body phải là JSON. JSON sai cú pháp trả 400;
        media type hoặc content coding không hỗ trợ trả 415;
        dữ liệu vi phạm schema hoặc quy tắc nội dung trả 422.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalOrderId, quantity]
              properties:
                externalOrderId:
                  type: string
                  minLength: 1
                  maxLength: 64
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        '201':
          description: Đã tạo đơn hàng.
          headers:
            Location:
              description: URI tài nguyên đơn hàng mới.
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, externalOrderId, quantity]
                properties:
                  id:
                    type: string
                  externalOrderId:
                    type: string
                  quantity:
                    type: integer
        '400':
          description: Request sai cú pháp hoặc tham số HTTP không hợp lệ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '415':
          description: Media type hoặc content coding không được hỗ trợ.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: Nội dung JSON đúng cú pháp nhưng không hợp lệ để xử lý.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '409':
          description: Xung đột với trạng thái tài nguyên hiện tại.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '413':
          description: Request content vượt giới hạn kích thước.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

### 13.1. OpenAPI định nghĩa được gì?

Ở ví dụ:

- **requestBody.content.application/json** công bố **media type request** được hỗ trợ.
- **schema** mô tả object, trường bắt buộc, kiểu dữ liệu và giới hạn.
- **responses.400/415/422** mô tả những trường hợp lỗi khác nhau.
- **application/problem+json** mô tả **media type của error response**, độc lập với request media type.
- **components.schemas.Problem** cho phép client sinh kiểu dữ liệu lỗi dùng chung.

### 13.2. OpenAPI không tự thực thi toàn bộ hợp đồng

Việc có dòng **'422'** trong OpenAPI **không làm server tự trả 422**. Backend, gateway, middleware và validation layer phải thực thi tương ứng. Tương tự, schema không tự định nghĩa cách xử lý lỗi charset, content coding, timeout, giới hạn byte sau giải nén hoặc xung đột nghiệp vụ.

Ví dụ chỉ mô tả **một phần** error contract để tập trung vào 400/415/422. Dịch vụ thật cần bổ sung **401/403, 429, 5xx**, cơ chế xác thực, quy tắc body rỗng, idempotency và giới hạn vận hành phù hợp.

### 13.3. Schema đúng chưa đủ cho quy tắc liên trường

Ví dụ schema nói quantity >= 1 nhưng chưa nói “không cho đặt SKU đã ngừng bán” hoặc “tổng số lượng tối đa theo chính sách khách hàng”. Những kiểm tra phụ thuộc nghiệp vụ và trạng thái cần quy định thêm; mã lỗi có thể là **422, 409 hoặc mã khác** tùy tính chất.

Hợp đồng nên có ví dụ **request lỗi + response lỗi** cho từng nhóm để client hiểu logic sửa, không chỉ nhìn thấy OpenAPI status mà không biết khi nào xảy ra.

## 14. Cài đặt logic phân loại: ranh giới nào thuộc tầng nào?

Một triển khai thường có gateway, router, parser, validator và business service.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as API handler
    participant P as Parser
    participant V as Validator
    participant B as Business
    C->>G: POST /orders
    G->>G: TLS, auth/quota/body limits
    G->>A: Request đã qua gateway
    A->>A: Kiểm tra media type/coding
    alt Media type hoặc coding không hỗ trợ
      A-->>C: 415
    else Có thể xử lý định dạng
      A->>P: Decode + parse body
      alt Parse lỗi
        P-->>C: 400
      else Parse thành công
        A->>V: Validate schema và quy tắc nội dung
        alt Nội dung không đạt
          V-->>C: 422 hoặc 400 theo policy
        else Nội dung hợp lệ
          A->>B: Quyền, xung đột, thực thi
          B-->>C: 201 hoặc kết quả/lỗi khác
        end
      end
    end
~~~

Đây là sơ đồ **phân loại trách nhiệm**, không phải yêu cầu bắt buộc parser phải ở một process riêng hay gateway không thể trả 415/400.

### 14.1. Pseudocode cho một chính sách nhất quán

~~~text
handleCreateOrder(request):
    authenticateAndAuthorizeRequestContext(request)  // có thể trả 401/403

    if bodySizeExceedsLimit(request):
        return problem(413, "CONTENT_TOO_LARGE")

    if not isSupportedContentEncoding(request.contentEncoding):
        return problem(415, "UNSUPPORTED_CONTENT_ENCODING")

    mediaType = parseContentType(request.contentType)
    if not isSupportedRequestMediaType(mediaType):
        return problem(415, "UNSUPPORTED_MEDIA_TYPE")

    bytes = decodeBodyWithBounds(request.body)
    if decodingFails(bytes):
        return problem(400, "INVALID_BODY_ENCODING")

    try:
        document = parseJsonStrictly(bytes)
    catch JsonSyntaxError:
        return problem(400, "MALFORMED_JSON")

    violations = validateOrderSchemaAndDomainRules(document)
    if violations.notEmpty():
        return problem(422, "VALIDATION_FAILED", violations)

    return createOrderOrRespondWithSpecificBusinessStatus(document)
~~~

Các hàm trên là **pseudocode**; chúng không phải thư viện/framework có sẵn. Triển khai thật phải xử lý streaming, giới hạn sau giải nén, media type parameters, trạng thái thiếu header, request không có body, các kiểu JSON, chống DoS và cách ghi dữ liệu an toàn.

**Điểm cần tránh:** middleware tự động parse JSON **trước khi kiểm tra Content-Type** nhưng lại trả 400 cho tất cả lỗi. Như vậy request **text/plain** có body JSON hỏng có thể bị xem là “malformed JSON” thay vì “unsupported media type”, dẫn tới khác biệt với hợp đồng. Tính nhất quán cần được kiểm tra ở cấp tích hợp, không chỉ trong một controller.

### 14.2. Một request có nhiều lỗi thì trả lỗi nào?

Ví dụ: **Content-Type: text/plain**, body có JSON sai cú pháp, token hết hạn. Server có thể từ chối ngay vì xác thực (401) hoặc từ chối content type (415) tùy kiến trúc; không nhất thiết phải xử lý toàn bộ và trả một danh sách lỗi. Hợp đồng nên mô tả **nguyên tắc ưu tiên đủ để client biết cách sửa**, đồng thời tránh tiết lộ cấu trúc của tài nguyên trước khi có quyền.

## 15. Thực hành bằng curl: thấy rõ từng lớp

Các URL **api.example.test** là **địa chỉ minh họa**, không phải API thật có thể chạy ngay. Hãy thay bằng endpoint trong môi trường thử nghiệm được phép. Những response bên dưới là **kết quả kỳ vọng nếu server tuân theo hợp đồng ví dụ**.

### 15.1. Baseline: request hợp lệ

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":2}' \
  'https://api.example.test/v1/orders'
~~~

Vì có **--data-binary**, curl thường dùng POST nếu không chỉ định method khác. Tại server ví dụ, request có thể trả **201 Created** nếu các điều kiện nghiệp vụ và phân quyền đều đạt.

### 15.2. 400: lỗi cú pháp JSON

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":2,}' \
  'https://api.example.test/v1/orders'
~~~

Lỗi là dấu phẩy sau số 2 trước dấu ngoặc đóng object. Kỳ vọng theo chính sách: **400 + code=MALFORMED_JSON**.

### 15.3. 415: sai Content-Type

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain' \
  --data-binary '{"externalOrderId":"P-42","quantity":2}' \
  'https://api.example.test/v1/orders'
~~~

JSON nhìn vẫn đúng, nhưng request khai báo text/plain. Nếu API chỉ nhận application/json, kỳ vọng: **415 + code=UNSUPPORTED_MEDIA_TYPE**.

Một bẫy thường gặp: khi dùng **curl -d/--data** mà không khai báo Content-Type, curl có thể tự gửi **application/x-www-form-urlencoded**, không phải application/json. Luôn xem **request header thực sự** bằng chế độ verbose khi nghi ngờ 415.

### 15.4. 422: đúng cú pháp, sai miền giá trị

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":0}' \
  'https://api.example.test/v1/orders'
~~~

Kỳ vọng theo hợp đồng ví dụ: **422 + code=VALIDATION_FAILED**, với error path **/quantity**.

### 15.5. 422 hoặc 400: JSON đúng nhưng sai kiểu

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":"hai"}' \
  'https://api.example.test/v1/orders'
~~~

Đây là JSON hợp lệ, nhưng quantity là string. Nếu API chọn 422 cho mọi schema validation thì kỳ vọng 422; nếu API chọn 400 cho validation thì kỳ vọng 400. **Không coi khác biệt là bug nếu hợp đồng đã nêu rõ cách phân loại.**

### 15.6. Xem request thật bằng verbose

~~~bash
curl --http1.1 -v \
  -H 'Content-Type: text/plain' \
  --data-binary '{"externalOrderId":"P-42","quantity":2}' \
  'https://api.example.test/v1/orders'
~~~

Trong output, **>** thường đánh dấu thông tin request, **<** đánh dấu response và **\*** thể hiện chẩn đoán kết nối. Kiểm tra:

- Method và URL đã gửi.
- Content-Type thực sự.
- HTTP status và response Content-Type.
- Body Problem Details, code và path.
- Có gateway/proxy tham gia hay không.

**Không chia sẻ nguyên output verbose/trace có token, cookie hoặc dữ liệu cá nhân.**

### 15.7. Phân biệt HTTP status và exit code của curl

Curl có thể kết thúc với **exit code 0** khi đã trao đổi được một response HTTP 400/415/422 theo cách thông thường. Muốn làm rõ, ghi riêng mã HTTP:

~~~bash
curl -sS -o /dev/null \
  -w 'http_status=%{http_code}\n' \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":0}' \
  'https://api.example.test/v1/orders'
~~~

Trên bản curl có hỗ trợ, **--fail-with-body** là một lựa chọn để trả exit code lỗi cho nhiều HTTP 4xx/5xx nhưng vẫn giữ body; không thay thế việc đọc mã HTTP và mã lỗi ứng dụng.

## 16. Quy tắc của client: sửa nội dung thay vì retry vô ích

Một client tích hợp cần phân biệt **loại hành động tiếp theo**.

| Status | Loại hành động thường hợp lý | Không nên làm |
| --- | --- | --- |
| **400** | Sửa cú pháp JSON, query, header hoặc trường theo mã lỗi | Gửi lại y nguyên hàng chục lần |
| **415** | Đặt đúng Content-Type/Content-Encoding hoặc dùng định dạng được API hỗ trợ | Chỉ sửa giá trị quantity rồi retry |
| **422** | Sửa schema/giá trị/quy tắc nghiệp vụ của payload | Tăng timeout vì tưởng network chậm |
| **406** | Điều chỉnh Accept hoặc thương lượng representation | Thay Content-Type của body nếu lỗi chỉ ở Accept |
| **409** | Đọc lại trạng thái tài nguyên, giải quyết xung đột | Tạo ID mới để né ràng buộc uniqueness |
| **412** | Đọc lại ETag/điều kiện cập nhật | Bỏ If-Match rồi ghi đè vô điều kiện |
| **413** | Giảm kích thước body hoặc dùng upload/batch phù hợp | Retry cùng payload lớn |
| **429** | Chờ/giảm nhịp; xét Retry-After | Retry ngay toàn bộ request đồng thời |
| **503/504** | Điều tra lỗi tạm thời, retry có kiểm soát nếu an toàn | Tự khẳng định thao tác ghi chưa xảy ra |

**400/415/422 thường là lỗi cần sửa request**, không phải lỗi hạ tầng tạm thời. Tự động retry cùng request có thể làm tăng tải, log và chi phí mà không cải thiện kết quả.

### 16.1. Không mặc định lỗi 4xx chứng minh “không có tác dụng phụ”

Nếu server tuân thủ nguyên tắc **validate trước khi commit**, 400/415/422 thường được phát hiện sớm và không tạo tác dụng phụ. Tuy nhiên, HTTP status **không phải bằng chứng giao dịch nguyên tử tuyệt đối**, đặc biệt khi request được stream, có middleware khác hoặc thao tác đã gọi downstream trước khi phát hiện lỗi.

Với thao tác POST có tác dụng phụ, một tích hợp an toàn nên có **Idempotency-Key**, **business key**, đường tra cứu trạng thái và quy tắc commit được công bố. Nếu response thất lạc, đừng tự phát intent mới chỉ vì caller không nhận status.

### 16.2. Điều gì xảy ra khi request có nhiều lỗi?

Ví dụ Content-Type sai và quantity sai. Nếu client sửa Content-Type rồi gửi lại, server có thể tiếp tục trả 422 cho quantity. Đây là hành vi bình thường: một lỗi sớm có thể che các lỗi sâu hơn. Client nên sửa theo từng lớp hoặc dùng validation local để giảm số lần round-trip.

## 17. Bảo mật và độ tin cậy trong thiết kế lỗi validation

Lỗi chi tiết giúp client sửa request, nhưng response quá chi tiết cũng có thể gây lộ dữ liệu.

### 17.1. Không tiết lộ dữ liệu không cần thiết

Không nên đưa vào Problem Details:

- Stack trace, tên bảng/cột SQL, đường dẫn tệp server.
- Toàn bộ token, cookie, mật khẩu, thông tin thanh toán hoặc body gốc.
- Danh sách tài nguyên của tenant khác.
- Giá trị nội bộ và cấu hình hạ tầng không cần cho client sửa request.

Ví dụ tốt hơn:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Request content không hợp lệ",
  "status": 422,
  "code": "INVALID_QUANTITY",
  "errors": [
    {"path": "/quantity", "code": "OUT_OF_RANGE"}
  ]
}
~~~

Mã lỗi cho client đủ để sửa dữ liệu mà không cần công bố nội bộ database.

### 17.2. Giới hạn việc parse để tránh cạn tài nguyên

Một body JSON có thể đúng media type nhưng dài hàng chục MB, lồng nhau quá sâu hoặc có mảng hàng triệu phần tử. Server cần giới hạn kích thước byte, độ sâu, số phần tử, thời gian parse và kích thước sau giải nén.

- Vượt giới hạn byte request: thường **413**.
- Định dạng không được hỗ trợ: **415**.
- JSON lỗi cú pháp: thường **400**.
- JSON hợp lệ nhưng quá nhiều item theo quy tắc schema: **422/400** theo contract.

**Không bắt buộc parse toàn bộ payload** chỉ để trả được 422 nếu điều đó gây cạn CPU/RAM. Gateway có thể trả 413 sớm hơn.

### 17.3. Quan sát nhưng không để log làm lộ bí mật

Có thể ghi metadata phục vụ điều tra:

~~~json
{
  "event": "request_rejected",
  "requestId": "req-42",
  "method": "POST",
  "route": "/v1/orders",
  "status": 415,
  "errorCode": "UNSUPPORTED_MEDIA_TYPE",
  "requestMediaType": "text/plain",
  "durationMs": 5
}
~~~

Chỉ ghi những thông tin được phép. **Không log nguyên Authorization hoặc body thật**. Nếu cần trace, quản lý quyền xem log, thời hạn lưu, cơ chế che và chống truy cập chéo tenant.

### 17.4. Mã lỗi không được trở thành công cụ dò quyền

Nếu caller không có quyền xem đơn, server có thể chọn 403 hoặc 404 theo bảo mật. Không trả 422 với thông điệp xác nhận rằng một đơn hàng thuộc tenant khác đang tồn tại. Phân loại lỗi phải tôn trọng ranh giới authorization.

## 18. Tính tương thích: thay đổi 400 sang 422 có phá client không?

**Có thể.** Dù cùng thuộc nhóm 4xx, client và SDK có thể có nhánh xử lý khác nhau:

~~~text
Nếu HTTP 400: hiển thị lỗi đầu vào tổng quát
Nếu HTTP 422: hiển thị lỗi chi tiết từng trường
Nếu HTTP 415: cấu hình lại serializer / Content-Type
~~~

Nếu một API trước đây trả 400 cho mọi lỗi schema, rồi âm thầm đổi sang 422, một số client cũ có thể không đi vào nhánh xử lý mong đợi. Cũng vậy, nếu API đột nhiên chỉ chấp nhận vendor media type mới và trả 415 cho application/json cũ, đối tác sẽ bị gián đoạn dù body không đổi.

### 18.1. Những thay đổi cần đánh giá trước khi phát hành

| Thay đổi | Rủi ro tích hợp |
| --- | --- |
| Đổi 400 validation thành 422 | SDK/client chỉ xử lý một mã |
| Đổi media type nhận từ application/json sang vendor type | Client cũ nhận 415 |
| Bổ sung Content-Encoding bắt buộc | Client cũ không biết nén |
| Thay schema required, nullable, enum, giới hạn | Tăng 422/400 dù JSON vẫn parse được |
| Đổi cấu trúc Problem Details | Client không lấy được code/path |
| Đổi mã lỗi ổn định trong body | Nhánh retry/sửa dữ liệu bị sai |
| Đổi cơ chế ưu tiên auth vs validation | Client hoặc monitoring nhìn status khác |
| Giảm request body limit | Tăng 413 cho payload trước đây hợp lệ |

### 18.2. Quy trình thay đổi an toàn

1. Công bố quy tắc mới và lý do thay đổi.
2. Kiểm kê client đang dựa vào HTTP status/error code nào.
3. Bổ sung ví dụ request-response lỗi trước/sau, kiểm thử với SDK.
4. Nếu phá hợp đồng, tạo phiên bản hoặc chính sách migration phù hợp.
5. Theo dõi tỷ lệ 400/415/422 theo endpoint và client/tenant ở mức bảo vệ dữ liệu.
6. Giữ cách phân loại nhất quán trên gateway, backend và tài liệu.

Một hợp đồng lỗi rõ ràng là một phần của **khả năng tương thích API**, không chỉ là vấn đề ghi log.

## 19. Ma trận kiểm thử hợp đồng với 30 tình huống

Hãy chuẩn bị một endpoint thử nghiệm chỉ hỗ trợ **application/json**, có schema đơn hàng như phần 13 và chính sách trả **400 khi JSON parse lỗi, 415 khi media type/coding không hỗ trợ, 422 khi schema/miền dữ liệu sai**. Sau đó kiểm thử cả response HTTP và việc **không tạo dữ liệu trái phép**.

| # | Request/tình huống | Kết quả kỳ vọng theo hợp đồng ví dụ |
| --- | --- | --- |
| 1 | JSON hợp lệ, Content-Type application/json, đủ trường | Xử lý nghiệp vụ; nếu tạo thành công trả **201** |
| 2 | Body JSON có dấu phẩy cuối object | **400 MALFORMED_JSON** |
| 3 | Body thiếu dấu đóng ngoặc | **400 MALFORMED_JSON** |
| 4 | JSON dùng nháy đơn | **400 MALFORMED_JSON** |
| 5 | Body chứa chuỗi JSON chưa đóng | **400 MALFORMED_JSON** |
| 6 | Body khai báo application/json nhưng chứa XML | **400 MALFORMED_JSON** hoặc lỗi parse đã công bố |
| 7 | Body là JSON hợp lệ nhưng Content-Type text/plain | **415 UNSUPPORTED_MEDIA_TYPE** |
| 8 | Body là JSON hợp lệ nhưng Content-Type application/xml | **415 UNSUPPORTED_MEDIA_TYPE** |
| 9 | Content-Type là vendor media type chưa được hỗ trợ | **415** |
| 10 | Body có Content-Encoding không được hỗ trợ | **415** |
| 11 | Body có gzip được hỗ trợ nhưng byte gzip lỗi | Mã lỗi giải mã theo contract; thường **400**, không tự coi là 415 |
| 12 | Body JSON đúng cú pháp nhưng quantity = 0 | **422 VALIDATION_FAILED** |
| 13 | quantity là string thay vì integer | **422** theo policy ví dụ |
| 14 | Không có externalOrderId | **422** theo policy ví dụ |
| 15 | externalOrderId là chuỗi rỗng | **422** theo minLength |
| 16 | quantity = 101 vượt maximum | **422** |
| 17 | JSON root là mảng trong khi schema cần object | **422** theo policy ví dụ |
| 18 | JSON root là null trong khi schema cần object | **422** theo policy ví dụ |
| 19 | Có trường không khai báo khi additionalProperties=false | **422** theo policy ví dụ |
| 20 | Query pageSize=abc ở endpoint dùng pageSize integer | **400** hoặc lỗi query theo hợp đồng |
| 21 | Body rỗng nhưng requestBody bắt buộc | **400/422** theo quy tắc body rỗng đã công bố |
| 22 | Body vượt giới hạn byte | **413 Content Too Large** |
| 23 | Content-Type application/json; charset=utf-8 | Không bị từ chối chỉ vì tham số charset khi hỗ trợ JSON tương ứng |
| 24 | GET Accept application/xml tới endpoint chỉ trả JSON | **406** nếu server chọn cách từ chối thương lượng |
| 25 | PATCH gửi tới tài nguyên không hỗ trợ PATCH | **405** theo semantics method |
| 26 | Request hợp lệ nhưng token thiếu | **401** hoặc mã xác thực phù hợp |
| 27 | Request hợp lệ nhưng truy cập tenant khác | **403/404** theo bảo mật |
| 28 | externalOrderId trùng với tài nguyên khác | Cân nhắc **409**, không tạo trùng |
| 29 | If-Match không khớp tài nguyên hiện tại | **412 Precondition Failed** |
| 30 | Tenant vượt quota với request hợp lệ | **429**, có Retry-After nếu contract hỗ trợ |

**Điều cần assert** ngoài status:

- **Content-Type của response lỗi** đúng với body trả về.
- **type/code/status** của Problem Details nhất quán và ổn định.
- Với lỗi validation, **errors[].path** đúng trường.
- Không lộ stack trace, token, dữ liệu tenant khác.
- Không tạo tài nguyên hoặc tác dụng phụ không mong muốn khi lỗi đầu vào được phát hiện.
- Metrics/log ghi đúng tầng bị từ chối, giúp phân biệt lỗi ở gateway và application.

Lưu ý: ca 23 không có nghĩa mọi chuỗi charset bất kỳ đều phải được chấp nhận; chỉ khẳng định việc thêm **charset=utf-8** không nên tự tạo lỗi 415 trong hợp đồng JSON tương thích. Ca 24 và ca 21 cần theo **chính sách có tài liệu**, không phải một status cố định của mọi HTTP server.

## 20. Bài tập tình huống: lỗi gì xuất hiện sau khi sửa Content-Type?

**Bối cảnh:** Một đối tác gửi dữ liệu tạo đơn. Client SDK nhận **415 Unsupported Media Type**; lập trình viên kiểm tra log và thấy:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

externalOrderId=P-42&quantity=0
~~~

API chỉ hỗ trợ request body **application/json**, quantity phải là integer từ 1 đến 100.

### 20.1. Phân tích từng bước

1. **Vấn đề đầu tiên:** request khai báo form-urlencoded, endpoint không nhận kiểu này. **415** là cách phân loại phù hợp.
2. **Không chỉ sửa header:** nếu đổi Content-Type thành application/json nhưng giữ nguyên body **externalOrderId=P-42&quantity=0**, body sẽ **không phải JSON**. Khi server parse JSON, có thể nhận **400**.
3. **Sửa body thành JSON:** **{"externalOrderId":"P-42","quantity":0}**. Lúc này parser đọc được JSON, nhưng quantity không đạt ràng buộc; theo hợp đồng ví dụ server trả **422**.
4. **Sửa giá trị quantity = 1:** request đạt các điều kiện đầu vào đang xét; server còn có thể kiểm tra chứng thực, phân quyền, xung đột và trạng thái nghiệp vụ trước khi tạo đơn.

Chuỗi thay đổi:

~~~text
Form-urlencoded, endpoint chỉ nhận JSON
   |
   v
415: kiểu nội dung không được hỗ trợ
   |
   | Đổi Content-Type nhưng giữ body form
   v
400: JSON không parse được
   |
   | Biểu diễn lại body thành JSON hợp lệ
   v
422: quantity = 0 sai quy tắc
   |
   | Sửa quantity = 1
   v
Tiếp tục kiểm tra auth / nghiệp vụ / conflict
   |
   v
201 Created nếu tạo thành công theo hợp đồng
~~~

**Điều rút ra:** một lỗi được sửa có thể làm lộ lỗi ở lớp sâu hơn. Không có nghĩa server thay đổi thất thường. Mỗi status cho biết **đến bước nào request được hiểu và vì sao bị từ chối**.

### 20.2. Câu hỏi tự đánh giá

1. Nếu body chứa JSON hợp lệ nhưng Content-Type là text/plain, vì sao không nhất thiết phải parse JSON trước khi trả 415?
2. Vì sao chuỗi **"quantity": "0"** không phải lỗi cú pháp JSON?
3. Có bắt buộc mọi API dùng 422 thay vì 400 cho quantity sai không?
4. Nếu request đã hợp lệ nhưng tài nguyên trùng ID, vì sao 409 có thể chính xác hơn 422?
5. Nếu client chỉ đặt **Accept: application/json** mà không đặt **Content-Type**, đã đủ để gửi JSON đúng hợp đồng chưa?
6. Vì sao lệnh curl nhận HTTP 415 vẫn có thể có exit code 0?
7. Khi 415 xuất hiện, có nên retry cùng payload 5 lần với backoff để “vượt lỗi” không?
8. Vì sao không nên echo toàn bộ body vào thông báo validation lỗi?

**Gợi ý:** (1) Media type request không được hỗ trợ đã đủ để từ chối. (2) String là JSON hợp lệ nhưng sai kiểu/giá trị schema. (3) Không, 400 rộng và có thể là chính sách validation. (4) Xung đột với trạng thái tài nguyên. (5) Không; Accept nói về response. (6) Curl exit code đo thành công transfer theo chế độ, không nhất thiết HTTP 2xx. (7) Không; cần sửa media type. (8) Có thể rò rỉ PII, token hoặc dữ liệu kinh doanh.

## 21. Checklist thiết kế và review API

Trước khi phát hành một endpoint có request body, hãy xác nhận:

1. **Media type:** endpoint hỗ trợ Content-Type nào? Chấp nhận tham số nào và vendor media type nào?
2. **Content coding:** có hỗ trợ gzip/br không; phản hồi khi coding không hỗ trợ?
3. **Body bắt buộc:** thiếu body, body rỗng, JSON null được xử lý khác nhau ra sao?
4. **Cú pháp:** lỗi parser JSON/XML/multipart trả status và mã lỗi nào?
5. **Schema:** required, type, nullability, min/max, enum, additional properties có rõ không?
6. **Ngữ nghĩa:** quy tắc liên trường, miền giá trị và trạng thái nghiệp vụ thuộc lớp nào?
7. **Phân loại status:** khi nào 400, 415, 422; khi nào ưu tiên 401/403, 405, 406, 409, 412, 413, 429?
8. **Metadata response:** Content-Type lỗi, status, type/code, path, requestId có nhất quán?
9. **Lỗi an toàn:** tránh stack trace, token, dữ liệu cá nhân và thông tin quyền không được phép?
10. **Lỗi không retry:** client có biết 400/415/422 thường cần sửa request trước khi gửi lại?
11. **Hạ tầng:** gateway, framework parser và service có cùng chính sách không? Status có bị thay thế ở tầng trung gian không?
12. **Giới hạn tài nguyên:** body byte limit, sau giải nén, độ sâu và số phần tử được kiểm tra trước khi cạn bộ nhớ?
13. **Tương thích:** đổi 400 sang 422 hoặc thay Content-Type có ảnh hưởng client cũ không?
14. **Kiểm thử:** có ít nhất một ca cho media type sai, JSON parse lỗi, schema sai, nghiệp vụ sai, body rỗng, sai quyền và body quá lớn?
15. **Quan sát:** dashboard phân biệt tỷ lệ 400/415/422 theo endpoint và request media type mà không làm lộ dữ liệu nhạy cảm?

## 22. Ghi nhớ

- **400 Bad Request:** mã rộng cho vấn đề request, thường dùng khi **cú pháp JSON hoặc request không hợp lệ**. Cũng có thể được API dùng cho validation nếu chính sách định nghĩa như vậy.
- **415 Unsupported Media Type:** endpoint **không hỗ trợ định dạng nội dung hoặc content coding** của request. Body nhìn giống JSON không giúp nếu khai báo Content-Type không được chấp nhận.
- **422 Unprocessable Content:** server hiểu kiểu nội dung và cú pháp, nhưng **không thể xử lý chỉ thị trong nội dung**. Thường hữu ích cho schema/domain validation, nhưng **không bắt buộc thay thế 400 cho mọi validation**.
- **Content-Type** mô tả body gửi lên; **Accept** mô tả representation muốn nhận. Không nhầm **415** với **406**.
- **413** dành cho nội dung vượt giới hạn kích thước; **409** cho xung đột trạng thái; **412** cho tiền điều kiện HTTP không đạt; **401/403** cho xác thực/phân quyền.
- Một hợp đồng API tốt cần **status + mã lỗi máy đọc được + metadata + ví dụ + test**, không chỉ một câu “request không hợp lệ”.
- Các lỗi 400/415/422 thông thường yêu cầu **sửa request**, không phải tăng timeout hay retry vô hạn; với thao tác ghi, vẫn phải quan tâm **idempotency và mức chắc chắn của commit**.
- **Cách phân loại là một phần của khả năng tương thích**. Đừng thay đổi status, media type hoặc error schema âm thầm khi client đã phụ thuộc chúng.

**Tham khảo chuẩn:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (400, 406, 413, 415, 422 và semantics của content), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0). Trong thực tế, hãy luôn đối chiếu các nguyên tắc trên với hợp đồng mà hệ thống của bạn đã công bố và triển khai.
