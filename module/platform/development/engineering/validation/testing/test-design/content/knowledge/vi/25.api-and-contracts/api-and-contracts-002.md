# Method, route, parameter, header và payload

Một API HTTP có thể được nhìn như một hợp đồng gồm nhiều phần phối hợp: **method** xác định loại thao tác, **route** xác định tài nguyên hoặc hành động đích, **parameter** cung cấp dữ liệu để định vị hoặc lọc, **header** mang metadata và thông tin điều khiển, còn **payload** mang nội dung gửi hoặc nhận. Chỉ cần một phần không khớp hợp đồng, client và server có thể hiểu khác nhau dù endpoint vẫn trả về một mã trạng thái có vẻ hợp lý.

Thiết kế test API vì vậy cần kiểm tra toàn bộ request và response theo từng thành phần, đồng thời xác minh quan hệ giữa chúng. Ví dụ, GET /orders/123 có thể đúng route nhưng sai nếu server chấp nhận body không được hỗ trợ, bỏ qua quyền trong Authorization, hiểu sai query parameter includeItems hoặc trả payload không đúng schema. Test chỉ kiểm tra “status là 200” sẽ bỏ qua phần lớn hợp đồng.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này hướng dẫn chuyển hợp đồng API thành test condition và test case có đầu vào, kết quả mong đợi và khả năng truy vết rõ ràng. Nội dung tập trung vào method, route, path/query parameter, header, payload, response và các tương tác giữa chúng; đồng thời trình bày cách kiểm tra giá trị biên, lỗi xác thực, tương thích và contract giữa consumer với provider.

## 1. Một request API gồm những gì?

Một HTTP request thường có các thành phần:

1. **Method:** hành động hoặc semantics của request, ví dụ GET, POST, PUT, PATCH, DELETE.
2. **Route/target URI:** đường dẫn tài nguyên và các thành phần URI liên quan.
3. **Path parameter:** giá trị nằm trong một đoạn của route, ví dụ /orders/{orderId}.
4. **Query parameter:** tham số sau dấu ?, thường dùng lọc, phân trang hoặc tùy chọn biểu diễn.
5. **Header:** metadata như Authorization, Content-Type, Accept, If-Match, Idempotency-Key.
6. **Payload/body:** dữ liệu gửi lên, thường là JSON, form, multipart hoặc byte stream.

Response cũng có hợp đồng riêng:

- Status code.
- Response header.
- Payload hoặc body rỗng.
- Schema, kiểu dữ liệu, trường bắt buộc và quy tắc nullability.
- Các tác động có thể quan sát trên trạng thái tài nguyên.

Ví dụ:

~~~http
POST /v1/orders?notify=false HTTP/1.1
Host: api.example.test
Authorization: Bearer <token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-8f12

{
  "customerId": "C-100",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
~~~

Trong request này, method là POST, route là /v1/orders, query parameter là notify, header xác thực và mô tả nội dung được gửi, còn JSON payload chứa khách hàng và dòng hàng. Test cần xác định từng thành phần có hợp lệ không và kết quả khi một thành phần sai.

## 2. Chuyển hợp đồng API thành test condition

Trước khi viết test, hãy thu thập nguồn hợp đồng:

- Tài liệu API hoặc OpenAPI specification.
- Quy tắc nghiệp vụ và quyền truy cập.
- Schema request/response.
- Quy ước HTTP và semantics đã công bố.
- Thỏa thuận giữa consumer và provider.
- Hành vi tương thích ngược và chính sách phiên bản.

Không suy đoán hợp đồng chỉ từ implementation hiện tại. Nếu tài liệu và hành vi thực tế mâu thuẫn, ghi nhận điểm chưa rõ để chủ sở hữu API quyết định; test không nên âm thầm biến một lỗi triển khai thành quy tắc mới.

### Mẫu phân rã hợp đồng

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Method | Method nào được phép và semantics là gì? | POST tạo đơn |
| Route | Đường dẫn nào ánh xạ tới operation? | /v1/orders/{orderId} |
| Path parameter | Kiểu, định dạng và miền giá trị? | orderId không rỗng, đúng định dạng ID |
| Query parameter | Bắt buộc, mặc định, lặp được không? | page=1, size=20 |
| Header | Header nào bắt buộc, tùy chọn hoặc bị cấm? | Authorization, Accept |
| Payload | Schema, trường bắt buộc, kiểu, giới hạn? | items là mảng có ít nhất một phần tử |
| Response | Status, header và schema nào phải trả? | 201, Location, body có id |
| Side effect | Trạng thái nào được tạo/thay đổi? | Một đơn hàng mới được lưu |

Mỗi quy tắc nên có ID hoặc tham chiếu nguồn để liên kết với test case. Nếu một operation có nhiều điều kiện độc lập, hãy chia thành các nhóm test condition thay vì gom mọi lỗi vào một test tổng quát.

## 3. HTTP method và semantics

Method không chỉ là một chuỗi cần khớp. Nó mô tả ý nghĩa của thao tác và tạo ra kỳ vọng về tác động, tính an toàn (safe) và tính lặp lại an toàn (idempotent).

### Các method phổ biến

| Method | Mục đích thường gặp | Safe? | Idempotent? |
|---|---|---|---|
| GET | Đọc biểu diễn tài nguyên | Có | Có |
| HEAD | Lấy metadata như GET nhưng không trả body | Có | Có |
| POST | Tạo tài nguyên hoặc thực hiện thao tác theo semantics của endpoint | Không | Không mặc định |
| PUT | Tạo/thay thế biểu diễn tài nguyên tại URI đã biết | Không | Có |
| PATCH | Áp dụng thay đổi một phần | Không mặc định | Phụ thuộc semantics và định dạng patch |
| DELETE | Xóa hoặc đánh dấu tài nguyên đã xóa | Không | Có theo semantics HTTP |
| OPTIONS | Khám phá phương thức hoặc khả năng giao tiếp | Có | Có |

Safe có nghĩa request được định nghĩa là chỉ đọc, không yêu cầu thay đổi trạng thái tài nguyên. Idempotent có nghĩa thực hiện cùng một request nhiều lần tạo hiệu ứng dự kiến tương đương với một lần. Điều đó không yêu cầu response của mọi lần giống hệt nhau; ví dụ lần DELETE đầu có thể trả 204, lần sau 404, nhưng trạng thái cuối vẫn như nhau theo hợp đồng.

### Kiểm tra method được hỗ trợ

Với mỗi route, xác định:

- Method nào được phép.
- Method không được hỗ trợ trả status nào, thường là 405 Method Not Allowed.
- Response có header Allow liệt kê method được phép khi phù hợp.
- Method có tạo tác động ngoài ý muốn không.
- Method có tuân thủ semantics safe/idempotent được công bố không.

Ví dụ nếu /v1/orders/123 chỉ hỗ trợ GET, request POST tới cùng route không nên vô tình sửa đơn. Nếu route không tồn tại, response có thể là 404; nếu route tồn tại nhưng method không được phép, thường là 405. Test cần phân biệt hai tình huống theo router và hợp đồng API.

### Kiểm tra tính an toàn của GET và HEAD

Một request GET có thể tạo log hoặc metrics vận hành, nhưng không nên gây thay đổi nghiệp vụ như trừ tồn kho, thu tiền hoặc chuyển trạng thái đơn. Test nên gửi cùng request nhiều lần và xác minh trạng thái nghiệp vụ không đổi.

Với HEAD, kiểm tra status và header tương ứng với GET theo hợp đồng, đồng thời xác minh response không có body. Không nên chỉ kiểm tra client không hiển thị body; cần kiểm tra response thực tế.

### Kiểm tra PUT và tính idempotent

Nếu PUT /profiles/42 thay thế biểu diễn hồ sơ bằng payload đã gửi, gửi cùng payload nhiều lần phải đưa tài nguyên về cùng trạng thái. Kiểm tra cả:

- Tài nguyên sau lần đầu.
- Tài nguyên sau lần thứ hai.
- Tác động phụ như tạo sự kiện hoặc gửi thông báo theo hợp đồng.

Nếu mỗi lần PUT gửi một email hoặc tạo một giao dịch mới, cần xem xét liệu endpoint có thực sự tuân thủ semantics được công bố hay tác động đó cần được xử lý idempotent.

### Kiểm tra POST và idempotency key

POST thường không idempotent mặc định. Nếu API hỗ trợ Idempotency-Key, gửi lại cùng request với cùng key có thể phải trả kết quả tương đương và không tạo tài nguyên hoặc thanh toán trùng. Test cần xác định:

- Key có bắt buộc không?
- Phạm vi duy nhất của key là theo người dùng, endpoint hay toàn hệ thống?
- Cùng key và cùng payload xử lý thế nào?
- Cùng key nhưng payload khác xử lý thế nào?
- Key hết hạn hoặc được dùng lại sau thời gian lưu giữ ra sao?

Đừng giả định mọi POST đều có thể gửi lại an toàn. Hãy lấy quy tắc từ hợp đồng cụ thể.

## 4. Route và route matching

Route xác định operation hoặc tài nguyên được gọi. Một route có thể chứa segment cố định và path parameter.

Ví dụ:

~~~text
GET    /v1/orders
POST   /v1/orders
GET    /v1/orders/{orderId}
PATCH  /v1/orders/{orderId}
DELETE /v1/orders/{orderId}
GET    /v1/customers/{customerId}/orders
~~~

### Các trường hợp cần kiểm tra

- Route chính xác được ánh xạ tới đúng operation.
- Segment cố định không bị nhầm với path parameter.
- Route gần giống nhưng không tồn tại trả kết quả phù hợp.
- Thiếu hoặc thừa segment được xử lý đúng.
- Route lồng nhau không bắt nhầm request của nhau.
- Method không được hỗ trợ trên route có tồn tại được phân biệt với route không tồn tại.
- Quy tắc dấu / cuối, chữ hoa/chữ thường và URL encoding nhất quán.

### Ví dụ xung đột route

Hai route:

~~~text
GET /v1/orders/search
GET /v1/orders/{orderId}
~~~

Nếu router coi search là một giá trị orderId, request /v1/orders/search có thể đi sai operation. Test cần xác minh route tĩnh được phân giải đúng theo cấu hình router. Không nên chỉ test một ID thông thường.

### Route không tồn tại và route gần đúng

| Request | Kỳ vọng cần xác định |
|---|---|
| /v1/orders/123 | Route chi tiết tồn tại |
| /v1/orders | Route collection tồn tại |
| /v1/order/123 | Sai segment số ít/số nhiều; thường không khớp |
| /v1/orders/123/items/1/extra | Thừa segment; không được bắt nhầm |
| /v1/orders/ | Theo quy tắc trailing slash của API |
| /v1/orders/%31%32%33 | Theo quy tắc decode và chuẩn hóa URI |

### URL encoding và ký tự đặc biệt

Path parameter có thể chứa ký tự cần percent-encoding. Cần xác định API chấp nhận định dạng nào và router decode ở tầng nào. Dấu / đã encode có thể được xử lý khác giữa proxy, web server và framework. Test nên bao gồm ký tự Unicode, khoảng trắng, dấu %, dấu ? và # nếu chúng thuộc miền ID hợp lệ.

Không tự decode hai lần hoặc chuẩn hóa khác nhau giữa gateway và ứng dụng. Nếu hai tầng diễn giải URI khác nhau, có thể dẫn đến route mismatch hoặc kiểm tra quyền trên một tài nguyên khác với tài nguyên thực sự được truy cập.

## 5. Path parameter

Path parameter là một phần của đường dẫn và thường định danh tài nguyên.

Ví dụ:

~~~text
GET /v1/orders/{orderId}
~~~

Các câu hỏi thiết kế test:

- Path parameter có bắt buộc không?
- Kiểu dữ liệu và định dạng có hợp lệ không?
- Giá trị rỗng, quá dài hoặc sai ký tự được xử lý thế nào?
- ID đúng định dạng nhưng không tồn tại trả gì?
- ID có tồn tại nhưng thuộc người dùng khác xử lý ra sao?
- ID đã bị xóa hoặc hết hiệu lực có hành vi gì?
- Path parameter có được decode/normalize trước khi kiểm tra quyền không?

### Lớp tương đương cho ID

| Lớp | Ví dụ | Kết quả mong đợi |
|---|---|---|
| ID hợp lệ và tồn tại | ORD-1001 | Trả tài nguyên nếu người gọi có quyền |
| Đúng định dạng nhưng không tồn tại | ORD-9999 | 404 hoặc phản hồi theo chính sách |
| Sai định dạng | *** | Lỗi validation, thường 400 |
| Rỗng hoặc thiếu segment | /v1/orders/ | Không khớp route hoặc lỗi theo hợp đồng |
| Quá dài | ID vượt giới hạn | Từ chối có kiểm soát |
| ID thuộc người khác | ID hợp lệ nhưng không được truy cập | 403 hoặc 404 theo chính sách chống lộ tài nguyên |

Không được gộp “không tồn tại” và “không có quyền” nếu chính sách bảo mật yêu cầu phân biệt hoặc cố ý che giấu sự tồn tại. Test phải theo đúng hợp đồng bảo mật.

## 6. Query parameter

Query parameter thường điều khiển lọc, sắp xếp, phân trang hoặc tùy chọn biểu diễn mà không thay đổi route.

Ví dụ:

~~~text
GET /v1/orders?status=PAID&page=2&size=20&sort=createdAt,desc
~~~

### Các thuộc tính cần xác minh

- Tên parameter chính xác.
- Có bắt buộc hay không.
- Giá trị mặc định khi vắng mặt.
- Kiểu dữ liệu và miền hợp lệ.
- Quy tắc khi parameter xuất hiện nhiều lần.
- Phân biệt parameter vắng mặt, rỗng và có giá trị.
- Quy tắc kết hợp nhiều bộ lọc.
- Thứ tự và cách encode giá trị.
- Hành vi với parameter không được hỗ trợ.

### Thiếu, rỗng và giá trị tường minh

Ba request sau có thể mang nghĩa khác nhau:

~~~text
GET /v1/orders
GET /v1/orders?status=
GET /v1/orders?status=PAID
~~~

Request đầu không cung cấp filter; request thứ hai cung cấp filter rỗng; request thứ ba lọc theo trạng thái. API phải xác định xử lý từng trường hợp. Không nên để framework tự chuyển tất cả thành cùng một giá trị mà không có chủ đích.

### Query parameter lặp

~~~text
GET /v1/orders?status=PAID&status=SHIPPED
~~~

Parameter lặp có thể được hiểu là danh sách, lấy giá trị đầu, lấy giá trị cuối hoặc bị từ chối. Test cần ghi rõ quy tắc. Đặc biệt, gateway và ứng dụng phải thống nhất cách diễn giải để tránh kiểm tra khác nhau giữa các tầng.

### Kiểm tra phân trang

Với page và size, hãy xác định:

- Trang bắt đầu từ 0 hay 1.
- size tối thiểu và tối đa.
- Giá trị mặc định.
- page âm hoặc size=0 được xử lý ra sao.
- Trang vượt số trang có trả danh sách rỗng hay lỗi.
- Kết quả có ổn định khi sort và dữ liệu thay đổi không.
- Metadata total, page, size, next có nhất quán với body không.

Giá trị biên nên gồm trang đầu, trang cuối, size tối thiểu, size tối đa và vượt tối đa một đơn vị. Nếu API hỗ trợ cursor pagination, test cursor rỗng, cursor không hợp lệ, cursor hết hạn và cursor lặp.

## 7. Header và metadata của request

Header truyền metadata và điều khiển cách server xác thực, giải mã, biểu diễn hoặc xử lý request. Header thường có phạm vi áp dụng rộng, nên sai sót có thể ảnh hưởng nhiều route.

Các header thường gặp:

| Header | Mục đích | Test condition tiêu biểu |
|---|---|---|
| Authorization | Xác thực hoặc mang credential | Thiếu, sai, hết hạn, không đủ quyền |
| Content-Type | Định dạng payload gửi lên | Đúng media type, sai type, thiếu header |
| Accept | Định dạng response client chấp nhận | JSON được hỗ trợ, type không hỗ trợ, nhiều type |
| Accept-Language | Ngôn ngữ biểu diễn nếu API hỗ trợ | Ngôn ngữ mặc định, được hỗ trợ, không hỗ trợ |
| If-Match | Điều kiện cập nhật theo ETag | ETag đúng, sai hoặc thiếu theo hợp đồng |
| If-None-Match | Cache validation | ETag khớp và không khớp |
| Idempotency-Key | Chống tác động trùng khi retry | Key mới, key lặp cùng payload, key lặp khác payload |
| X-Correlation-ID hoặc traceparent | Theo dõi request | Giữ hoặc tạo ID theo chính sách |

Tên header không phân biệt chữ hoa/chữ thường theo HTTP, nhưng giá trị và quy tắc xử lý có thể có phân biệt. Test nên xác minh semantics thay vì yêu cầu server chỉ chấp nhận một cách viết hoa tên header.

### Authorization

Các trường hợp cơ bản:

- Không có header.
- Scheme không được hỗ trợ.
- Token sai định dạng.
- Token hết hạn hoặc bị thu hồi.
- Token hợp lệ nhưng thiếu scope/role.
- Token hợp lệ và có quyền.
- Token hợp lệ nhưng tài nguyên thuộc tenant/người dùng khác.

Kết quả có thể là 401 Unauthorized cho vấn đề xác thực và 403 Forbidden cho vấn đề quyền, nhưng một số API dùng 404 để không tiết lộ tài nguyên. Phải lấy expected result từ chính sách bảo mật đã công bố.

Không đưa token thật hoặc bí mật vào fixture, log hay tài liệu test. Dùng credential giả lập hoặc token test có vòng đời kiểm soát.

### Content-Type

Content-Type mô tả định dạng body được gửi. Nếu endpoint nhận JSON, test nên kiểm tra:

- application/json được chấp nhận.
- Media type không hỗ trợ bị từ chối theo hợp đồng, thường là 415 Unsupported Media Type.
- Header thiếu được xử lý nhất quán.
- Charset được xử lý theo quy tắc.
- Body không khớp media type không được parse như định dạng khác một cách ngoài ý muốn.

### Accept

Accept cho biết định dạng response client chấp nhận. Nếu server không thể tạo representation phù hợp, có thể trả 406 Not Acceptable. Test cần xác minh API có hỗ trợ media type được yêu cầu, cách chọn khi có nhiều giá trị và xử lý wildcard theo hợp đồng.

### Header điều kiện và cache

Với If-Match/If-None-Match, test cần xác minh ETag đúng, sai và thay đổi giữa lần đọc với lần cập nhật. Điều này giúp kiểm tra optimistic concurrency hoặc cache validation. Không nên chỉ kiểm tra status; cần xác minh tài nguyên không bị ghi đè khi điều kiện không khớp.

## 8. Payload request và schema

Payload là phần dữ liệu chính của request. Với JSON, schema thường quy định:

- Kiểu dữ liệu của object, array, string, number, boolean và null.
- Trường bắt buộc và tùy chọn.
- Trường chỉ đọc hoặc chỉ ghi.
- Miền giá trị, độ dài, pattern và giới hạn số lượng.
- Quan hệ giữa các trường.
- Quy tắc với trường không được biết (unknown fields).
- Quy tắc versioning và mở rộng schema.

Ví dụ payload tạo đơn:

~~~json
{
  "customerId": "C-100",
  "items": [
    {
      "sku": "SKU-01",
      "quantity": 2
    }
  ],
  "note": "Giao giờ hành chính"
}
~~~

### Trường bắt buộc và tùy chọn

Với mỗi trường, ghi:

- Có bắt buộc xuất hiện không?
- Có được phép null không?
- Có giá trị mặc định không?
- Chuỗi rỗng có hợp lệ không?
- Có giới hạn độ dài hoặc miền số không?
- Có được phép bỏ qua khi update không?

“Không có trường” khác với “trường có giá trị null” và khác với “chuỗi rỗng”. Ví dụ khi PATCH hồ sơ:

- Bỏ displayName: giữ nguyên tên hiện tại.
- displayName là null: xóa tên nếu hợp đồng cho phép.
- displayName là chuỗi rỗng: đặt tên rỗng hoặc từ chối theo validation.

Không nên giả định ba trường hợp này tương đương.

### Kiểu dữ liệu và coercion

Nếu quantity phải là số nguyên, test cần kiểm tra:

- Integer hợp lệ.
- Decimal như 2.5.
- String như "2".
- Boolean hoặc object.
- Null.
- Số quá lớn gây overflow.
- Giá trị âm, 0 và biên trên.

Một số framework tự chuyển kiểu từ chuỗi sang số. Hãy xác định API có cho phép coercion không; không để hành vi ngầm của parser trở thành hợp đồng ngoài ý muốn.

### Trường không được biết

Khi payload có trường ngoài schema, API có thể:

- Từ chối request.
- Bỏ qua trường lạ.
- Lưu extension field nếu hỗ trợ.

Quy tắc này ảnh hưởng khả năng tương thích khi client mới gửi thêm trường. Test phải xác minh hành vi được công bố, đặc biệt với các trường nhạy cảm như role, isAdmin, price hoặc ownerId mà client không được phép tự đặt.

## 9. Payload lồng nhau, collection và giá trị biên

Payload phức tạp cần test cả cấu trúc và nội dung.

Với một mảng items, các trường hợp thường gặp:

- Mảng thiếu.
- Mảng rỗng.
- Một phần tử.
- Nhiều phần tử.
- Số phần tử tối đa.
- Vượt giới hạn.
- Phần tử trùng.
- Phần tử sai kiểu hoặc thiếu trường.
- Một phần tử không hợp lệ giữa các phần tử hợp lệ.

Nếu hợp đồng yêu cầu tất cả phần tử hợp lệ mới chấp nhận request, test một phần tử sai ở đầu, giữa và cuối để xác minh validation không bỏ sót. Nếu API cho phép partial success, response cần mô tả rõ từng phần tử thành công và thất bại.

### Giá trị biên cho trường số

Giả sử quantity nằm trong khoảng 1 đến 100:

| Giá trị | Mục tiêu |
|---:|---|
| -1 | Dưới miền hợp lệ |
| 0 | Biên dưới ngoài miền |
| 1 | Biên dưới hợp lệ |
| 2 | Giá trị gần biên |
| 99 | Giá trị gần biên trên |
| 100 | Biên trên hợp lệ |
| 101 | Vượt biên trên |

Với tiền tệ, tránh dùng floating-point nếu hợp đồng yêu cầu độ chính xác thập phân. Kiểm tra scale, làm tròn và đơn vị nhỏ nhất theo currency.

### Giá trị biên cho chuỗi

- Rỗng.
- Chỉ chứa khoảng trắng.
- Độ dài tối thiểu.
- Độ dài tối đa.
- Dài hơn tối đa một ký tự hoặc byte.
- Unicode và ký tự tổ hợp.
- Ký tự điều khiển hoặc ký tự cần escape.
- Pattern đúng và sai.

Nếu giới hạn theo byte, tạo dữ liệu sao cho byte length sau encode đúng bằng biên. Không dùng String.length() làm oracle cho byte length.

## 10. Content negotiation và định dạng response

API có thể hỗ trợ nhiều media type hoặc phiên bản biểu diễn. Test cần xác minh request header và response tương ứng.

Các trường hợp:

- Accept: application/json nhận JSON.
- Accept chứa nhiều media type theo thứ tự ưu tiên.
- Accept: */* theo chính sách server.
- Media type không được hỗ trợ.
- Content-Type response đúng với body.
- Response không có body khi hợp đồng quy định body rỗng.
- HEAD không trả body.

Không nên chỉ parse response thành object rồi bỏ qua header. Client có thể phụ thuộc vào Content-Type, charset, ETag hoặc cache control.

## 11. Status code và response contract

Status code là một phần của hợp đồng, nhưng không đủ để xác minh response. Test cần kiểm tra cả header, payload và trạng thái sau request.

Một số mã thường gặp:

| Status | Ý nghĩa thường gặp | Điều cần xác minh |
|---|---|---|
| 200 OK | Request thành công và có representation hoặc kết quả | Body, header và trạng thái đúng |
| 201 Created | Tài nguyên mới được tạo | ID, Location nếu có, body và trạng thái lưu |
| 202 Accepted | Đã nhận xử lý bất đồng bộ | Job ID hoặc trạng thái theo dõi; chưa mặc định hoàn tất |
| 204 No Content | Thành công không có body | Body thực sự rỗng |
| 400 Bad Request | Request sai cú pháp hoặc validation theo hợp đồng | Mã lỗi và chi tiết trường phù hợp |
| 401 Unauthorized | Thiếu hoặc sai thông tin xác thực | Challenge/header nếu áp dụng, không tiết lộ dữ liệu |
| 403 Forbidden | Không đủ quyền | Không có tác động bị cấm |
| 404 Not Found | Route hoặc tài nguyên không tìm thấy | Không nhầm với lỗi method hoặc chính sách che giấu |
| 405 Method Not Allowed | Method không được hỗ trợ cho route | Header Allow khi phù hợp |
| 406 Not Acceptable | Không có representation phù hợp với Accept | Không trả sai media type |
| 409 Conflict | Xung đột trạng thái hoặc dữ liệu | Mô tả conflict và trạng thái không bị ghi sai |
| 412 Precondition Failed | Điều kiện như If-Match không đạt | Không ghi đè tài nguyên |
| 413 Content Too Large | Payload vượt giới hạn | Từ chối có kiểm soát |
| 415 Unsupported Media Type | Media type không được hỗ trợ | Không parse sai định dạng |
| 422 Unprocessable Content | Nội dung đúng cú pháp nhưng không hợp lệ theo ngữ nghĩa, nếu API dùng mã này | Chi tiết validation theo contract |
| 429 Too Many Requests | Vượt giới hạn tốc độ | Retry-After nếu được cung cấp, không xử lý quá mức |
| 500 Internal Server Error | Lỗi máy chủ không dự kiến | Không lộ stack trace hoặc bí mật |
| 503 Service Unavailable | Dịch vụ tạm thời không sẵn sàng | Retry guidance và trạng thái phụ thuộc |

Việc dùng 400, 422 hoặc mã khác cho validation có thể khác theo API. Test phải lấy mã chính xác từ contract thay vì áp dụng một quy ước chung cho mọi dịch vụ.

### Kiểm tra error payload

Response lỗi có thể chứa:

- Mã lỗi ổn định.
- Thông điệp có thể hiển thị hoặc xử lý bởi client.
- Danh sách lỗi theo trường.
- Correlation/trace ID.
- Thông tin retry hoặc thời điểm thử lại.

Không nên kiểm tra chuỗi thông báo dài nếu nó có thể thay đổi theo ngôn ngữ hoặc phiên bản. Ưu tiên error code và cấu trúc ổn định; kiểm tra thông điệp người dùng ở test riêng nếu đó là yêu cầu.

## 12. Header và payload phải nhất quán với nhau

Một số lỗi chỉ xuất hiện khi các thành phần kết hợp.

Ví dụ:

- Content-Type: application/json nhưng body là XML.
- Accept: application/xml nhưng server luôn trả JSON.
- Header If-Match tham chiếu ETag cũ nhưng body cập nhật tài nguyên mới.
- Idempotency-Key giống nhau nhưng payload khác nhau.
- Header tenant chỉ tới tenant A nhưng payload chứa customerId thuộc tenant B.
- Authorization có scope chỉ đọc nhưng method là DELETE.

Thiết kế test theo cặp hoặc tổ hợp có rủi ro để xác minh server không chỉ kiểm tra từng trường riêng lẻ mà còn kiểm tra quan hệ giữa chúng.

### Ma trận kết hợp đại diện

| Method | Header | Payload | Kỳ vọng cần xác minh |
|---|---|---|---|
| GET | Authorization hợp lệ | Không có | Trả tài nguyên được phép đọc |
| GET | Token thiếu quyền | Không có | Từ chối theo chính sách, không lộ dữ liệu |
| POST | Content-Type JSON | Payload hợp lệ | Tạo tài nguyên đúng |
| POST | Content-Type sai | JSON hợp lệ | Từ chối media type |
| POST | Content-Type JSON | JSON sai schema | Từ chối validation |
| PATCH | If-Match đúng | Patch hợp lệ | Cập nhật phiên bản hiện tại |
| PATCH | If-Match cũ | Patch hợp lệ | Từ chối conflict/precondition, không ghi đè |
| POST | Idempotency-Key lặp | Cùng payload | Không tạo tác động trùng theo hợp đồng |

Không cần kiểm tra mọi tổ hợp Cartesian nếu số yếu tố lớn. Ưu tiên tổ hợp có rủi ro bảo mật, tác động dữ liệu, tính tương thích hoặc có khả năng bị diễn giải khác giữa gateway và ứng dụng.

## 13. Xác thực và quyền truy cập theo route và method

Authorization thường không chỉ áp dụng ở cấp API chung. Quyền có thể phụ thuộc vào method, route, tài nguyên, tenant và trạng thái người dùng.

Ví dụ một vai trò có thể:

- Đọc đơn của chính mình.
- Không được đọc đơn người khác.
- Sửa đơn khi trạng thái còn DRAFT.
- Không được xóa đơn đã thanh toán.
- Quản trị viên có quyền rộng hơn nhưng vẫn bị giới hạn bởi chính sách tenant.

### Ma trận quyền

| Vai trò | GET /orders/{id} | PATCH /orders/{id} | DELETE /orders/{id} |
|---|---|---|---|
| Chủ đơn | Cho phép nếu đơn thuộc mình | Cho phép ở trạng thái được hỗ trợ | Theo chính sách |
| Người dùng khác | Từ chối/che giấu | Từ chối | Từ chối |
| Admin | Theo quyền quản trị | Theo quyền quản trị và trạng thái | Theo chính sách quản trị |
| Token thiếu scope | Từ chối | Từ chối | Từ chối |

Mỗi ô cần được thay bằng quy tắc thực tế của sản phẩm. Test nên bao gồm cùng một route với nhiều method và cùng một method trên các route có chính sách khác nhau.

### Xác minh không có side effect khi bị từ chối

Khi request bị từ chối vì xác thực, quyền hoặc validation, kiểm tra:

- Không thay đổi tài nguyên.
- Không tạo giao dịch hoặc bản ghi một phần.
- Không phát sự kiện nghiệp vụ ngoài ý muốn.
- Không gửi thông báo hoặc gọi dịch vụ nhạy cảm.
- Không tiết lộ dữ liệu thuộc tài nguyên người khác.

Chỉ kiểm tra status 403 chưa đủ nếu hệ thống đã thay đổi trạng thái trước khi từ chối.

## 14. API versioning và tương thích hợp đồng

API có thể phiên bản hóa bằng path (/v1/...), header, media type hoặc cơ chế khác. Test cần xác minh version được chọn đúng và các client cũ không bị phá vỡ ngoài chính sách.

Các câu hỏi:

- Version nào được hỗ trợ?
- Version mặc định là gì nếu client không chỉ định?
- Version không tồn tại trả kết quả nào?
- Có thời gian deprecation không?
- Trường mới có được thêm theo cách tương thích ngược không?
- Trường bị xóa hoặc đổi kiểu có ảnh hưởng client hiện tại không?
- Response có thay đổi semantics dù schema không đổi không?

### Tương thích ngược

Thay đổi thường có thể tương thích nếu thêm trường response tùy chọn mà client cũ bỏ qua được. Nhưng thêm trường request bắt buộc có thể phá client cũ. Đổi đơn vị của trường số, thay ý nghĩa status hoặc đổi thứ tự xử lý cũng có thể phá contract dù tên và kiểu trường không đổi.

Test contract nên xác minh cả cấu trúc lẫn semantics. Nếu consumer chỉ dựa vào totalAmount, hãy kiểm tra đơn vị tiền tệ và cách làm tròn chứ không chỉ kiểu number.

## 15. Contract test giữa consumer và provider

Contract test xác minh hai phía giao tiếp cùng tuân theo một hợp đồng. Consumer là thành phần gửi request hoặc sử dụng response; provider là thành phần cung cấp API.

Contract có thể bao gồm:

- Method và route.
- Request path/query/header/body.
- Response status/header/body.
- Schema và kiểu dữ liệu.
- Quy tắc lỗi và retry.
- Các điều kiện bảo mật liên quan.
- Semantics và side effect được cam kết.

### Consumer-driven contract

Consumer mô tả những tương tác mà nó cần provider hỗ trợ. Provider xác minh mình đáp ứng các kỳ vọng đó. Cách này hữu ích khi nhiều client dùng chung API và mỗi client chỉ phụ thuộc vào một phần contract.

Tuy nhiên, consumer-driven contract không nên chỉ mô tả những gì client tình cờ đang làm nếu API còn có quy tắc bắt buộc rộng hơn. Provider vẫn cần kiểm tra hợp đồng công khai và các yêu cầu nghiệp vụ của mình.

### Provider verification

Provider chạy contract test với các request mẫu và xác minh response thật khớp kỳ vọng. Cần đảm bảo dữ liệu và trạng thái nền đủ để kết quả ổn định, không phụ thuộc môi trường production.

### Khi nào cần contract test?

- Nhiều consumer dùng chung một API.
- Consumer và provider phát hành độc lập.
- Có gateway hoặc adapter chuyển đổi request/response.
- Schema message hoặc API được quản lý theo phiên bản.
- Thay đổi API có nguy cơ phá client hiện hữu.

Contract test bổ sung cho unit và integration test; nó không thay thế việc kiểm tra logic nghiệp vụ hoặc toàn bộ hành trình.

## 16. Kiểm thử OpenAPI hoặc schema

Nếu API được mô tả bằng OpenAPI hoặc một schema tương đương, có thể dùng đặc tả để tạo test condition và kiểm tra tự động.

Những nội dung nên đối chiếu:

- Path và method.
- Path/query/header parameter.
- Kiểu, format, required, nullable và default.
- Request body media type và schema.
- Response status, header và schema.
- Security scheme và scope.
- Enum, pattern, min/max, minLength/maxLength và array limits.
- Ví dụ request/response.

Schema validation có thể phát hiện payload sai cấu trúc, nhưng không tự xác minh mọi quy tắc nghiệp vụ. Ví dụ schema cho phép quantity từ 1 đến 100 nhưng không biết mặt hàng đã hết tồn kho hay chưa.

### Tránh schema và implementation lệch nhau

Nếu OpenAPI nói trường customerId bắt buộc nhưng server chấp nhận thiếu, cần xác định tài liệu hay implementation sai. Nếu test được sinh tự động từ schema, cần kiểm tra schema có phản ánh đúng yêu cầu và có được version hóa cùng code không.

## 17. Thiết kế test case theo từng thành phần request

Một cách thực dụng là xây ma trận test condition theo từng phần, sau đó bổ sung các tổ hợp có rủi ro.

### Method

- Method hợp lệ.
- Method không được hỗ trợ.
- Method sai chữ hoặc sai định dạng nếu client gửi raw request.
- Method safe không gây thay đổi trạng thái.
- Method idempotent được gửi lặp.
- Method yêu cầu body nhưng body thiếu hoặc rỗng.

### Route

- Route chính xác.
- Thiếu/thừa segment.
- Path parameter hợp lệ và không hợp lệ.
- Route tĩnh xung đột route động.
- Trailing slash, encoding và chữ hoa/chữ thường theo quy tắc.

### Parameter

- Bắt buộc và tùy chọn.
- Thiếu, rỗng, null nếu áp dụng.
- Sai kiểu hoặc sai format.
- Giá trị min/max và ngoài biên.
- Parameter lặp.
- Default và kết hợp nhiều parameter.

### Header

- Thiếu, hợp lệ, sai hoặc hết hạn.
- Media type được hỗ trợ và không hỗ trợ.
- Conditional header đúng/sai.
- Header trùng hoặc xung đột nếu gateway có thể tạo tình huống đó.
- Header correlation và trace được giữ hoặc tạo đúng.

### Payload

- Body hợp lệ tối thiểu.
- Thiếu trường bắt buộc.
- Null, rỗng và bỏ trường.
- Sai kiểu, sai format, enum không hỗ trợ.
- Giá trị biên, collection rỗng/một/nhiều phần tử.
- Trường lạ, trường chỉ đọc hoặc trường nhạy cảm.
- Payload lớn, sâu hoặc malformed nếu thuộc phạm vi.

### Response

- Status code.
- Header và media type.
- Body/schema và dữ liệu.
- Error code và chi tiết lỗi.
- Side effect và trạng thái tài nguyên.

## 18. Ví dụ hoàn chỉnh: API tạo đơn hàng

Giả sử API có hợp đồng minh họa:

~~~text
POST /v1/orders
Headers:
  Authorization: Bearer token
  Content-Type: application/json
  Accept: application/json
  Idempotency-Key: required

Request body:
  customerId: required string
  items: required array, at least 1 item
  items[].sku: required string
  items[].quantity: integer from 1 to 100

Success:
  201 Created
  Location: /v1/orders/{orderId}
  Response body contains orderId, status and totalAmount
~~~

Đây là hợp đồng giả định để minh họa thiết kế test; hệ thống thực tế cần dùng giá trị và quy tắc đã phê duyệt.

### Test case đại diện

| ID | Thành phần | Đầu vào | Kết quả mong đợi |
|---|---|---|---|
| ORD-API-01 | Toàn request | Method, route, header và body hợp lệ | 201, có Location, body có ID và trạng thái ban đầu đúng |
| ORD-API-02 | Method | Gửi GET tới route chỉ hỗ trợ POST | 405, Allow phù hợp, không tạo đơn |
| ORD-API-03 | Route | Gửi tới /v1/order sai path | 404 theo routing contract, không tạo đơn |
| ORD-API-04 | Authorization | Thiếu token | 401, không tạo đơn |
| ORD-API-05 | Authorization | Token hợp lệ nhưng thiếu scope | 403 hoặc chính sách đã công bố, không tạo đơn |
| ORD-API-06 | Content-Type | Gửi text/plain | 415, không tạo đơn |
| ORD-API-07 | Accept | Chỉ chấp nhận media type không hỗ trợ | 406 nếu contract quy định |
| ORD-API-08 | customerId | Thiếu trường | Lỗi validation theo contract |
| ORD-API-09 | items | Mảng rỗng | Lỗi validation; không tạo đơn |
| ORD-API-10 | quantity | 0 | Lỗi validation |
| ORD-API-11 | quantity | 1 | Hợp lệ nếu các điều kiện khác đạt |
| ORD-API-12 | quantity | 100 | Hợp lệ tại biên trên |
| ORD-API-13 | quantity | 101 | Lỗi validation |
| ORD-API-14 | Idempotency | Cùng key, cùng payload gửi hai lần | Không tạo đơn trùng; response theo idempotency contract |
| ORD-API-15 | Idempotency | Cùng key, payload khác | Từ chối conflict hoặc hành vi đã công bố |
| ORD-API-16 | Response | Tạo đơn thành công | Content-Type đúng, Location hợp lệ, schema đúng |

### Kiểm tra side effect

Với các test bị từ chối do method, xác thực, media type hoặc validation, kiểm tra:

- Không có đơn mới.
- Không trừ tồn kho.
- Không thu tiền.
- Không phát sự kiện tạo đơn.
- Không lưu payload sai thành trạng thái một phần.

Nếu API có cơ chế reservation trước thanh toán, expected result cần phản ánh đúng thứ tự và chính sách rollback/reservation release.

## 19. Ví dụ request/response và assertion

Request hợp lệ:

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer test-token
Content-Type: application/json
Accept: application/json
Idempotency-Key: test-order-001

{
  "customerId": "C-100",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
~~~

Response minh họa:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-9001

{
  "orderId": "ORD-9001",
  "status": "PENDING_PAYMENT",
  "totalAmount": 250000,
  "currency": "VND"
}
~~~

Assertion nên kiểm tra:

- Status là 201 theo hợp đồng.
- Location trỏ tới route tài nguyên hợp lệ.
- Body có orderId không rỗng và status đúng.
- totalAmount và currency đúng quy tắc, không chỉ đúng kiểu.
- Đơn có thể được đọc lại qua API nếu contract yêu cầu.
- Chỉ một đơn được tạo cho idempotency key đó.

Không nên hard-code ID nếu server sinh ID. Thay vào đó, kiểm tra định dạng, sự tồn tại và liên kết giữa body với Location.

## 20. Thiết kế negative test mà không che lấp nguyên nhân

Một request có thể sai nhiều thành phần cùng lúc. Nếu method sai, token thiếu và body sai schema, response đầu tiên không cho biết server xử lý các lỗi còn lại thế nào.

Để xác minh một quy tắc cụ thể, giữ các thành phần khác hợp lệ và chỉ thay đổi một yếu tố chính. Ví dụ:

- Test Content-Type sai nhưng route, method, auth và payload hợp lệ.
- Test payload thiếu customerId nhưng header và auth hợp lệ.
- Test token thiếu quyền nhưng payload hợp lệ.

Sau đó bổ sung một số test kết hợp có chủ đích để xác minh thứ tự validation, bảo mật và hành vi gateway.

### Xác định ưu tiên validation

API có thể kiểm tra theo thứ tự:

1. Routing và method.
2. Authentication.
3. Authorization.
4. Content negotiation và media type.
5. Parse payload.
6. Schema validation.
7. Quy tắc nghiệp vụ.
8. Ghi trạng thái và side effect.

Thứ tự thực tế phụ thuộc kiến trúc. Test không nên giả định thứ tự nếu hợp đồng không yêu cầu, nhưng cần xác minh các ranh giới bảo mật được thực thi trước tác động nhạy cảm.

## 21. Kiểm tra tính lặp lại, concurrency và conditional request

API cập nhật tài nguyên có thể cần ngăn ghi đè dữ liệu khi hai client cùng sửa.

Ví dụ:

~~~http
PATCH /v1/profiles/42 HTTP/1.1
If-Match: "version-7"
Content-Type: application/merge-patch+json

{ "displayName": "Lan" }
~~~

Test cần xác minh:

- ETag hiện tại khớp thì cập nhật được.
- ETag cũ không khớp thì từ chối theo contract, thường 412.
- Khi từ chối, dữ liệu không bị ghi đè.
- Response thành công trả ETag mới nếu API hỗ trợ.
- Hai cập nhật đồng thời không làm mất dữ liệu ngoài chính sách.

### Idempotency và retry

Client có thể retry khi mất kết nối sau khi server đã xử lý request. Nếu endpoint hỗ trợ idempotency, test cần mô phỏng:

- Server xử lý thành công nhưng client không nhận response.
- Client gửi lại cùng key và payload.
- Server trả kết quả đã lưu hoặc response tương đương.
- Không tạo thêm side effect.

Nếu cùng key nhưng payload khác, API cần hành vi rõ ràng để tránh dùng nhầm kết quả cũ cho một thao tác khác.

## 22. Kiểm tra header trùng, proxy và chuẩn hóa request

Trong môi trường thực tế, request có thể đi qua CDN, API gateway, reverse proxy và ứng dụng. Các tầng có thể chuẩn hóa header hoặc URI khác nhau.

Những tình huống cần cân nhắc:

- Header xuất hiện nhiều lần.
- Header có giá trị phân tách bằng dấu phẩy.
- Header có khoảng trắng thừa.
- Header không hợp lệ hoặc quá dài.
- Content-Length và Transfer-Encoding mâu thuẫn.
- Proxy decode URL khác ứng dụng.
- Gateway và provider xử lý duplicate query parameter khác nhau.

Đây là các trường hợp có thể ảnh hưởng an toàn và định tuyến. Test ở mức phù hợp với kiến trúc; không tự tạo request sai chuẩn qua client thông thường nếu client đã chuẩn hóa chúng trước khi gửi. Khi cần, dùng raw HTTP client hoặc test gateway chuyên biệt và chạy trong môi trường cô lập.

## 23. Traceability từ API contract tới test case

Mỗi test cần truy vết được tới operation và quy tắc mà nó bảo vệ.

Một cấu trúc ID có thể gồm:

- API-ORD-POST-ROUTE-01 cho route/method.
- API-ORD-AUTH-01 cho xác thực.
- API-ORD-PAYLOAD-QUANTITY-BOUND-01 cho biên payload.
- API-ORD-RESP-201-01 cho response contract.
- API-ORD-IDEMPOTENCY-01 cho request lặp.

### Mẫu bảng truy vết

| Requirement/Contract ID | Thành phần | Test ID | Bằng chứng |
|---|---|---|---|
| ORD-API-METHOD-01 | Method | ORD-API-02 | Status, Allow, trạng thái đơn |
| ORD-API-AUTH-01 | Authorization | ORD-API-04/05 | Status và không có side effect |
| ORD-API-REQ-01 | Payload schema | ORD-API-08/09/10 | Error code và trạng thái |
| ORD-API-QTY-01 | Quantity range | ORD-API-11/12/13 | Giá trị biên và response |
| ORD-API-RESP-01 | Response schema | ORD-API-16 | Header, body và Location |
| ORD-API-IDEMP-01 | Idempotency | ORD-API-14/15 | Số tài nguyên và giao dịch được tạo |

### Mẫu đặc tả một test API

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Định danh duy nhất |
| API operation | Method và route |
| Contract reference | Operation/requirement/schema ID |
| Path parameters | Tên, kiểu, giá trị |
| Query parameters | Tên, giá trị, default và trường hợp lặp |
| Headers | Giá trị và điều kiện bắt buộc |
| Payload | Body hoặc lý do không có body |
| Preconditions | Người dùng, quyền và trạng thái dữ liệu |
| Expected status | Mã HTTP chính xác theo contract |
| Expected headers | Content-Type, Location, ETag, retry metadata... |
| Expected body | Schema, giá trị và quy tắc nghiệp vụ |
| Side effects | Trạng thái được tạo/thay đổi hoặc phải giữ nguyên |
| Evidence | Response, resource state, event và log an toàn |

## 24. Ma trận bao phủ API

Với một operation, có thể dùng ma trận để theo dõi các chiều bao phủ:

| Chiều | Các lớp cần cân nhắc |
|---|---|
| Method | Đúng method, method không hỗ trợ, semantics safe/idempotent |
| Route | Route đúng, sai, thiếu/thừa segment, route động/tĩnh |
| Path parameter | Hợp lệ, sai định dạng, không tồn tại, không có quyền, biên |
| Query parameter | Thiếu, default, rỗng, lặp, sai kiểu, biên, tổ hợp |
| Header | Thiếu, đúng, sai, hết hạn, không hỗ trợ, xung đột |
| Payload | Tối thiểu, đầy đủ, thiếu trường, null, sai kiểu, biên, unknown field |
| Response | Status, header, schema, body rỗng, lỗi và metadata |
| Side effect | Tạo, cập nhật, xóa, không thay đổi khi bị từ chối |
| Compatibility | Version cũ/mới, consumer contract, schema evolution |

Không nhất thiết tạo test cho mọi tổ hợp. Hãy dùng phân lớp tương đương, giá trị biên, bảng quyết định và phân tích rủi ro để chọn trường hợp đại diện, sau đó bổ sung các tổ hợp có thể tạo lỗi bảo mật hoặc tác động dữ liệu.

## 25. Quy trình thiết kế test cho một API operation

1. **Xác định operation.** Ghi method, route và version.
2. **Đọc contract.** Thu thập parameter, header, payload, response, security và side effect.
3. **Phân rã từng thành phần.** Tách path/query parameter, header và trường payload.
4. **Xác định miền hợp lệ.** Kiểu, format, required, nullable, default, enum, min/max và giới hạn kích thước.
5. **Tạo lớp tương đương.** Hợp lệ, không hợp lệ, thiếu, rỗng, sai kiểu, không có quyền và không tồn tại.
6. **Chọn giá trị biên.** Min-1, min, min+1, max-1, max, max+1 hoặc tương đương theo kiểu dữ liệu.
7. **Xác định tổ hợp liên quan.** Method với quyền, Content-Type với payload, If-Match với version, idempotency key với request lặp.
8. **Định nghĩa response oracle.** Status, header, schema, dữ liệu và error code.
9. **Xác minh side effect.** Kiểm tra trạng thái và tác động ngoài cả khi thành công lẫn thất bại.
10. **Chọn ranh giới test.** Unit adapter, component, contract, integration hoặc end-to-end theo câu hỏi.
11. **Viết test case và truy vết.** Gắn ID tới operation, schema và quy tắc nghiệp vụ.
12. **Kiểm tra tương thích.** Đối chiếu provider/consumer và version được hỗ trợ.
13. **Lưu bằng chứng.** Request/response đã loại bí mật, trạng thái tài nguyên, log và cấu hình.

## 26. Sai lầm thường gặp

- **Chỉ kiểm tra status code.** Bỏ qua header, body, schema và side effect.
- **Chỉ kiểm tra payload.** Bỏ qua method, route, quyền và content negotiation.
- **Nhầm 404 với 405.** Route không tồn tại khác route tồn tại nhưng method không được phép.
- **Không kiểm tra semantics method.** GET gây tác động hoặc PUT không idempotent ngoài hợp đồng.
- **Giả định POST có thể retry an toàn.** Có thể tạo tài nguyên hoặc giao dịch trùng.
- **Không phân biệt path và query parameter.** Router hoặc client có thể xử lý khác nhau.
- **Bỏ qua parameter lặp.** Gateway và ứng dụng có thể chọn giá trị khác nhau.
- **Nhầm vắng mặt, null và chuỗi rỗng.** Đặc biệt dễ gây lỗi với PATCH và default.
- **Không kiểm tra byte encoding.** Unicode có thể vượt giới hạn dù số ký tự không đổi.
- **Chấp nhận coercion ngoài hợp đồng.** Chuỗi số hoặc decimal có thể được chuyển kiểu ngầm.
- **Mock toàn bộ provider rồi gọi đó là contract test.** Không xác minh được provider thật.
- **Không kiểm tra side effect khi request bị từ chối.** Có thể đã lưu dữ liệu hoặc thu tiền trước lỗi.
- **Hard-code ID do server sinh.** Test mong đợi không ổn định.
- **Không kiểm tra tương thích schema.** Thay đổi nhỏ có thể phá consumer cũ.
- **Ghi token hoặc payload nhạy cảm vào log.** Làm lộ bí mật trong artifact kiểm thử.
- **Tạo tổ hợp quá lớn không theo rủi ro.** Tăng số test nhưng giảm khả năng chẩn đoán.

## 27. Checklist trước khi chấp nhận test API

- Method và route đúng theo contract.
- Đã kiểm tra method không được hỗ trợ và phân biệt với route không tồn tại.
- Path parameter có test cho định dạng, miền giá trị và quyền truy cập.
- Query parameter có test cho thiếu, default, rỗng, lặp và giá trị biên khi áp dụng.
- Header bắt buộc, tùy chọn và không hợp lệ được kiểm tra.
- Content-Type và Accept được xác minh cùng payload/response.
- Payload được kiểm tra về required, nullable, kiểu, format, enum, min/max và unknown fields.
- Có test cho mảng rỗng, một phần tử, nhiều phần tử và giới hạn.
- Response status, header và schema được kiểm tra đầy đủ.
- Error response có mã lỗi ổn định và không lộ dữ liệu nhạy cảm.
- Quyền truy cập được kiểm tra theo method, route, tài nguyên và tenant.
- Request bị từ chối không tạo side effect bị cấm.
- Idempotency, conditional request và retry được kiểm tra nếu API hỗ trợ.
- Contract consumer/provider và version được đối chiếu.
- Test có ID, dữ liệu, expected result và liên kết tới nguồn hợp đồng.
- Request/response được lưu làm bằng chứng mà không chứa bí mật thật.

Một API operation chỉ được kiểm tra đầy đủ khi method, route, parameter, header và payload được xác minh như các phần của cùng một hợp đồng. Khi mỗi phần có miền hợp lệ, giá trị biên và hành vi lỗi rõ ràng, đồng thời response và side effect được kiểm tra, test sẽ bảo vệ được cách consumer và provider giao tiếp thay vì chỉ xác nhận endpoint có phản hồi.
