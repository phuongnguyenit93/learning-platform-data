# Thiết kế cập nhật toàn bộ và cập nhật từng phần với dữ liệu tùy chọn

## 1. Vấn đề: một trường không được gửi có nghĩa là gì?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Với thao tác cập nhật, hợp đồng không chỉ cần mô tả dữ liệu có kiểu gì mà còn phải quy định **ý nghĩa của dữ liệu được gửi, dữ liệu không được gửi và thời điểm thay đổi có hiệu lực**. Nếu quy tắc này không rõ, hai hệ thống có thể cùng gửi JSON hợp lệ nhưng hiểu khác nhau, dẫn đến xóa nhầm thông tin hoặc ghi đè thay đổi của nhau.

Giả sử ứng dụng bán hàng lưu cấu hình nhận thông báo của một khách hàng:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly",
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Người dùng chỉ muốn **tắt email**, ứng dụng gửi:

~~~json
{"emailEnabled":false}
~~~

Server phải hiểu ra sao?

1. **Thay toàn bộ cấu hình** bằng object mới chỉ còn `emailEnabled`, khiến các trường khác bị bỏ hoặc đưa về mặc định?
2. **Chỉ thay một trường**, giữ nguyên `smsEnabled`, `language`, `digestFrequency` và `quietHours`?
3. **Từ chối** vì không đủ trường để thực hiện cập nhật toàn bộ?

Cả ba cách có thể xuất hiện trong các API khác nhau; hợp đồng phải nói rõ **method, media type, schema và quy tắc xử lý trường vắng mặt**. Không thể kết luận chỉ từ việc body là một JSON object.

### Kết quả học tập

Sau bài này, người học cần:

- Phân biệt **PUT** để đặt/thay thế trạng thái tài nguyên với **PATCH** để áp dụng thay đổi từng phần.
- Mô tả tường minh các thao tác **giữ nguyên, đặt giá trị, xóa trường, gán null và đưa về mặc định**.
- Chọn giữa **JSON Merge Patch**, **JSON Patch** và kiểu update request tùy chỉnh.
- Thiết kế validation, field-level authorization, xử lý xung đột và khả năng tương thích.
- Phòng tránh **lost update**, **mass assignment**, lỗi cập nhật mảng và tác dụng phụ bị thực hiện trùng.

## 2. Phân biệt trạng thái tài nguyên với lệnh thay đổi

Có hai cách tư duy về request cập nhật:

| Cách tư duy | Câu hỏi request trả lời | Ví dụ |
| --- | --- | --- |
| **Desired state / replacement** | “Sau request, tài nguyên phải mang representation nào?” | PUT toàn bộ cấu hình thông báo |
| **Change instruction / patch** | “Những thay đổi nào phải áp dụng lên trạng thái hiện tại?” | PATCH chỉ tắt email |

Ví dụ trạng thái trước:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi"
}
~~~

Nếu dùng **PUT** với một representation hoàn chỉnh:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi"
}
~~~

Ý định là **đặt lại trạng thái cấu hình được quản lý** theo representation đầy đủ được cung cấp.

Nếu dùng **PATCH** với một tài liệu patch phù hợp:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

Ý định là **chỉ thay giá trị `emailEnabled`**. Các trường không có trong patch giữ nguyên theo quy tắc **JSON Merge Patch**.

**Không phải PUT không thể cập nhật vài thuộc tính ở một tài nguyên được thiết kế riêng.** Ví dụ PUT `/customers/CUS-81/preferences/email` với một representation hoàn chỉnh của **tài nguyên email preference** vẫn là PUT hợp lệ. Điều cần giữ đúng là **URI đích và representation của tài nguyên đó**, không phải đếm số trường có trong body.

## 3. PUT: thiết lập/thay thế trạng thái tài nguyên đích

### 3.1. Ý nghĩa cơ bản

Với HTTP, **PUT** yêu cầu tạo hoặc thay thế trạng thái của **tài nguyên đích** bằng trạng thái được định nghĩa qua representation của request. Theo ngữ nghĩa HTTP, PUT là **idempotent**: lặp lại cùng ý định đặt trạng thái có hiệu ứng mong muốn giống một lần, dù response hoặc tác dụng phụ vận hành có thể khác.

Một hợp đồng PUT thiết kế tốt cần xác định rõ:

1. **Đích:** URI nào được cập nhật?
2. **Representation đầy đủ:** những trường thuộc trạng thái mà client được đặt là gì?
3. **Trường bắt buộc:** thiếu trường được từ chối, xóa khỏi trạng thái hay nhận default?
4. **Trường không ghi được:** ID, thời gian tạo, phiên bản, số dư, trạng thái do server kiểm soát được xử lý ra sao?
5. **Kết quả:** tạo mới, thay thế thành công, vi phạm ràng buộc hay xung đột phiên bản?

Ví dụ, API cấu hình khách hàng có thể quy định toàn bộ trạng thái **do client quản lý** gồm:

| Trường | Kiểu | Quy tắc PUT |
| --- | --- | --- |
| `emailEnabled` | boolean | Bắt buộc, nhận cả `true` và `false` |
| `smsEnabled` | boolean | Bắt buộc |
| `language` | string enum | Bắt buộc, chỉ chấp nhận giá trị được hỗ trợ |
| `digestFrequency` | string enum | Bắt buộc |
| `quietHours` | object tùy chọn | Nếu vắng mặt nghĩa là cấu hình này không được đặt |

Một request PUT hợp lệ:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "preferences-v7"

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

Trong **hợp đồng minh họa này**, `quietHours` là trường tùy chọn trong representation đầy đủ: **không gửi nghĩa là bỏ cấu hình khung giờ yên lặng**. Các trường còn lại là bắt buộc; nếu bỏ `language`, server nên từ chối theo quy tắc thay vì âm thầm giữ `language` cũ.

### 3.2. “Cập nhật toàn bộ” không có nghĩa client ghi mọi cột database

Server có thể sở hữu các trường như:

- `id`, `createdAt`, `updatedAt`.
- `version`, ETag hoặc dấu thời gian đồng bộ.
- Quyền truy cập, điểm rủi ro, trạng thái thanh toán.
- Các giá trị được tính từ hệ thống khác.

Những trường ấy có thể xuất hiện trong **response**, nhưng không nhất thiết nằm trong **request PUT**. “Toàn bộ” ở đây là **toàn bộ representation có thể được client thay thế đối với tài nguyên đã công bố**, không phải bản sao 1:1 của một entity nội bộ.

Nếu muốn client chỉ sửa một nhóm trường, thiết kế **một tài nguyên con có ranh giới rõ** thường an toàn hơn việc bắt PUT một object cực lớn có nhiều trường server quản lý.

### 3.3. PUT có thể tạo mới nếu hợp đồng cho phép

Với URI mà client biết trước:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/json

{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

Nếu tài nguyên chưa tồn tại và server **cho phép PUT tạo mới**, response thành công phù hợp là **201 Created**. Nếu đã tồn tại và được thay thế, có thể trả **200 OK** với body hoặc **204 No Content**. Nếu API **không cho client tạo tài nguyên này**, phải công bố cách xử lý tài nguyên chưa tồn tại.

### 3.4. Lỗi thường gặp: dùng PUT như PATCH nhưng không nói rõ

Không nên công bố PUT mang nghĩa “bất kỳ field nào không gửi sẽ được giữ nguyên” rồi lại gọi đó là **full replacement**. Cách này khiến client không biết sự vắng mặt của một field sẽ **giữ**, **xóa** hay **đặt default**, nhất là khi schema phát triển.

Nếu API legacy đã có quy tắc PUT đặc biệt, cần **tài liệu hóa chính xác**, kiểm thử và cân nhắc cải tiến phiên bản sau. Không nên mặc định mọi server PUT đều triển khai đầy đủ ngữ nghĩa thay thế một cách giống nhau.

## 4. PATCH: mô tả và áp dụng thay đổi từng phần

**PATCH** gửi một tài liệu chỉ dẫn thay đổi tài nguyên đích. PATCH không mặc định idempotent; điều đó phụ thuộc **các phép thay đổi cụ thể** được định nghĩa.

Ví dụ:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "preferences-v7"

{"emailEnabled":false}
~~~

Ở đây `Content-Type` không chỉ nói rằng body là JSON. Nó nói **cách áp dụng patch**. Hai định dạng thường gặp:

| Định dạng | Media type | Body đại diện cho | Điểm nổi bật |
| --- | --- | --- | --- |
| **JSON Merge Patch** | `application/merge-patch+json` | Một object mô tả thay đổi theo cấu trúc; null mang nghĩa xóa thành viên | Dễ viết khi phần lớn là cập nhật field |
| **JSON Patch** | `application/json-patch+json` | Một array các operation `add`, `remove`, `replace`, `move`, `copy`, `test` | Phân biệt xóa với gán null; có thao tác trên array và điều kiện |
| **Custom PATCH** | Media type/hợp đồng do API xác định | Một schema riêng, ví dụ `set`/`unset`/field mask | Có thể phù hợp nghiệp vụ nhưng phải mô tả đầy đủ |

Chỉ gửi body JSON với `Content-Type: application/json` **không tự khiến server áp dụng JSON Merge Patch**. Cần có thỏa thuận rõ về ngữ nghĩa. Nếu server công bố chỉ hỗ trợ một media type patch mà client gửi loại khác, lỗi thường phù hợp là **415 Unsupported Media Type**.

### 4.1. Có thể công bố định dạng patch được hỗ trợ

Một server có thể dùng response header `Accept-Patch` để công bố các media type mà nó hỗ trợ, chẳng hạn:

~~~http
OPTIONS /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com

HTTP/1.1 204 No Content
Allow: GET, PUT, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
~~~

Đây là ví dụ khi server thật sự hỗ trợ cả hai định dạng. Không nên công bố `Accept-Patch` cho định dạng chưa triển khai. Một số API chỉ hỗ trợ một loại patch để giảm độ phức tạp.

## 5. Bốn trạng thái của trường tùy chọn: không gửi, có giá trị, null, xóa

Điểm gây lỗi thường xuyên nhất ở API update là không phân biệt **trạng thái của một thuộc tính** và **ý định thay đổi thuộc tính**.

### 5.1. Đối với resource representation

Giả sử trường `nickname` có thể xuất hiện như sau:

~~~json
{"nickname":"An"}
~~~

~~~json
{"nickname":null}
~~~

~~~json
{}
~~~

Ba biểu diễn lần lượt là **có string**, **có giá trị JSON null** và **không có thuộc tính nickname**. Chúng chỉ mang ý nghĩa giống nhau nếu **hợp đồng chủ động quy định** như vậy.

### 5.2. Đối với update request, có thêm ý định “không đổi”

Một API cập nhật từng phần thường cần phân biệt:

| Ý định của caller | Ví dụ | Kết quả mong muốn |
| --- | --- | --- |
| **Giữ nguyên** | Không đề cập `nickname` trong patch | Không thay đổi nickname hiện tại |
| **Đặt một giá trị** | `"nickname":"An"` | Gán nickname = “An” |
| **Xóa/clear** | Thao tác xóa được media type định nghĩa | Không còn nickname hoặc đưa về trạng thái chưa đặt |
| **Gán null thật sự** | Trường có mặt và giá trị là JSON null, nếu patch format hỗ trợ phân biệt | Trạng thái mới chứa `"nickname":null` |

Hai ý định **xóa thuộc tính** và **đặt thuộc tính thành null** có thể khác nhau. Không phải định dạng patch nào cũng thể hiện được cả hai.

### 5.3. “Optional trong schema” không đồng nghĩa “không đổi khi vắng mặt”

Trong JSON Schema, `required` quyết định thuộc tính có cần xuất hiện trong object hay không. Nhưng JSON Schema **không tự quy định** việc bỏ field trong PUT/PATCH sẽ dẫn đến cập nhật thế nào.

Ngữ nghĩa này thuộc **method, media type và hợp đồng nghiệp vụ**:

- Với **PUT replacement**, field tùy chọn vắng mặt có thể là một phần của trạng thái mong muốn: **không còn thuộc tính đó**.
- Với **JSON Merge Patch**, thuộc tính vắng mặt trong patch object thường mang nghĩa **giữ nguyên trường ở target**.
- Với **JSON Patch**, chỉ những path được operation nhắc tới mới được tác động.

## 6. JSON Merge Patch: object thiếu field = không đổi, null = xóa

**JSON Merge Patch (RFC 7396)** diễn tả thay đổi bằng một JSON document, thường là object. Với **một object patch**:

1. Nếu key không được gửi, thành viên tương ứng của target **giữ nguyên**.
2. Nếu key có giá trị khác null, giá trị ấy được áp dụng; với object con, quy tắc merge được áp dụng đệ quy.
3. Nếu key có `null`, thành viên cùng tên trong target **bị loại bỏ** nếu đang tồn tại.
4. **Array được thay thế như một giá trị**, không merge từng phần tử theo ID.

### 6.1. Cập nhật một field mà không làm mất field khác

Trạng thái trước:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

Patch:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"emailEnabled":false}
~~~

Trạng thái sau:

~~~json
{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly"
}
~~~

Chỉ `emailEnabled` đổi, vì các field khác không có trong patch.

### 6.2. Xóa một trường tùy chọn bằng null

Trạng thái trước:

~~~json
{
  "language": "vi",
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Patch:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"quietHours":null}
~~~

Trạng thái sau:

~~~json
{"language":"vi"}
~~~

Trong Merge Patch, `null` ở đây **không phải yêu cầu gán giá trị JSON null** mà là **xóa thành viên `quietHours`**. Vì vậy định dạng này không phù hợp nếu bạn cần đặt **null có ý nghĩa độc lập** cho một thuộc tính vốn phải được giữ trong representation.

### 6.3. Object lồng được merge, không mặc định thay toàn bộ

Trạng thái trước:

~~~json
{
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Patch:

~~~json
{"quietHours":{"start":"23:00"}}
~~~

Kết quả theo Merge Patch:

~~~json
{
  "quietHours": {
    "start": "23:00",
    "end": "07:00"
  }
}
~~~

**Không được mặc định** field `end` bị xóa chỉ vì nó vắng mặt trong object con của patch. Nếu nghiệp vụ coi hai thời điểm phải luôn được cập nhật cùng nhau, server cần validation trên trạng thái **sau merge** và có thể quy định thao tác riêng.

### 6.4. Array được thay nguyên khối

Trạng thái trước:

~~~json
{"notificationDays":["mon","wed","fri"]}
~~~

Patch:

~~~json
{"notificationDays":["tue","thu"]}
~~~

Trạng thái sau:

~~~json
{"notificationDays":["tue","thu"]}
~~~

Không có thao tác “đổi chỉ thứ Tư thành thứ Năm” được định nghĩa tự động ở mức phần tử array. Với danh sách thay đổi thường xuyên bởi nhiều client, thay nguyên mảng có nguy cơ **lost update**; cân nhắc JSON Patch với điều kiện phiên bản hoặc tài nguyên con có định danh riêng.

### 6.5. Merge Patch không nhất thiết luôn có object ở gốc

Theo RFC 7396, nếu toàn bộ patch **không phải object**, nó có thể biểu diễn việc **thay thế toàn bộ target** bằng giá trị đó. Với API chỉ cho phép tài nguyên gốc là object, server nên kiểm tra và từ chối patch kiểu không phù hợp thay vì vô tình làm biến một cấu hình thành string/array.

## 7. JSON Patch: thao tác rõ ràng trên đường dẫn dữ liệu

**JSON Patch (RFC 6902)** có body là **array các operation**. Mỗi operation chỉ định kiểu thao tác và một đường dẫn dạng **JSON Pointer**.

Ví dụ:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json-patch+json
If-Match: "preferences-v7"

[
  {"op":"replace","path":"/emailEnabled","value":false},
  {"op":"remove","path":"/quietHours"}
]
~~~

Tác dụng:

- `replace` thay một trường đang tồn tại bằng giá trị mới.
- `remove` xóa một trường.

Ở đây, **xóa thuộc tính** được viết bằng operation `remove`, không dùng null. Nếu hợp đồng/schema cho phép giá trị null:

~~~json
[
  {"op":"replace","path":"/nickname","value":null}
]
~~~

là lệnh **gán null** cho một thuộc tính đã tồn tại; khác với `remove`. Nếu thuộc tính chưa có, có thể cần `add` thay vì `replace`, vì `replace` yêu cầu đường dẫn đích đã tồn tại.

### 7.1. Các operation chính

| Operation | Ý nghĩa ngắn | Ví dụ |
| --- | --- | --- |
| `add` | Thêm giá trị tại path; với object có thể tạo/thay thành viên | `{"op":"add","path":"/nickname","value":"An"}` |
| `remove` | Bỏ giá trị tại path | `{"op":"remove","path":"/nickname"}` |
| `replace` | Thay giá trị tại path đã có | `{"op":"replace","path":"/emailEnabled","value":false}` |
| `move` | Di chuyển giá trị từ `from` đến `path` | Có thể cần khi tái tổ chức object/array |
| `copy` | Sao chép giá trị từ `from` đến `path` | Không phù hợp với mọi miền dữ liệu |
| `test` | So sánh giá trị tại path với giá trị mong đợi, thất bại nếu không khớp | `{"op":"test","path":"/language","value":"vi"}` |

Không phải mọi operation về mặt cấu trúc đều nên được cho phép trên mọi trường nghiệp vụ. Ví dụ chuyển `customerId` hoặc sao chép `role` có thể bị cấm bởi field-level authorization.

### 7.2. JSON Pointer và đường dẫn lồng

Đường dẫn như `/quietHours/start` nhắm đến field `start` trong object `quietHours`. Trong JSON Pointer:

- `~1` biểu diễn dấu `/` trong tên trường.
- `~0` biểu diễn dấu `~` trong tên trường.

Ví dụ nếu object có tên field `a/b`, path đúng là `/a~1b`, không phải `/a/b`. Server phải dùng parser JSON Pointer chuẩn, tránh tự cắt chuỗi path theo dấu slash rồi bỏ qua escaping.

### 7.3. Array và tính idempotent

JSON Patch hỗ trợ thao tác array theo index và có thể dùng `-` để thêm vào cuối array:

~~~json
[
  {"op":"add","path":"/notificationDays/-","value":"sun"}
]
~~~

Nếu áp dụng lại patch này, `sun` có thể được **thêm lần nữa**. Vì vậy PATCH nói chung **không mặc định idempotent**, mặc dù một patch chỉ `replace` giá trị cố định thường có hiệu ứng lặp ổn định.

Thao tác theo index như `/items/1` dễ tác động nhầm phần tử nếu người khác đã thêm/xóa/reorder array. Khi phần tử có danh tính nghiệp vụ, cân nhắc endpoint tài nguyên con:

~~~http
PATCH /v1/orders/ORD-42/items/LINE-2 HTTP/1.1
Content-Type: application/merge-patch+json

{"quantity":3}
~~~

Thiết kế này không áp dụng cho mọi loại array, nhưng thường dễ kiểm soát hơn khi nhiều client cập nhật từng phần tử.

### 7.4. `test` và yêu cầu áp dụng nguyên tử

Ví dụ:

~~~json
[
  {"op":"test","path":"/language","value":"vi"},
  {"op":"replace","path":"/language","value":"en"}
]
~~~

Nếu `test` không thỏa, patch không được tiếp tục để lại một phần thay đổi. Theo ngữ nghĩa PATCH, server cần áp dụng **toàn bộ tập thay đổi một cách nguyên tử** đối với tài nguyên được patch, không để client thấy trạng thái giữa chừng. Khi workflow có tác dụng phụ qua nhiều hệ thống, tính nguyên tử của phần cập nhật tài nguyên **không tự bảo đảm** các hệ thống ngoài cũng rollback được.

`test` hữu ích khi điều kiện nằm trong document; **ETag/If-Match** vẫn là cơ chế phổ biến để bảo vệ **toàn bộ phiên bản** tài nguyên trước concurrent modification.

## 8. Khi nào chọn PUT, Merge Patch, JSON Patch hoặc command riêng?

| Tình huống | Phương án nên cân nhắc | Lý do |
| --- | --- | --- |
| Client quản lý toàn bộ cấu hình nhỏ, có representation rõ | **PUT** | Truyền trạng thái mong muốn đầy đủ, dễ hiểu tính idempotent |
| Chỉ đổi một vài thuộc tính scalar | **JSON Merge Patch** | Body ngắn, field vắng mặt không đổi |
| Cần phân biệt gán null với xóa field | **JSON Patch** hoặc patch schema tùy chỉnh | `replace null` và `remove` là hai thao tác khác |
| Cần thao tác trên array với điều kiện rõ | **JSON Patch** + precondition, hoặc tài nguyên con | Kiểm soát từng operation và tránh ghi đè |
| Client cần thay toàn bộ danh sách có giới hạn | **PUT** hoặc Merge Patch thay array | Representation sau cập nhật rõ ràng |
| Cập nhật dòng hàng theo ID | **PATCH/PUT** tài nguyên con | Ít phụ thuộc vào index của array |
| Hủy đơn, thu tiền, chốt sổ, duyệt yêu cầu | **POST action/operation resource** | Đây là thao tác có điều kiện và tác dụng phụ, không chỉ sửa field |
| Cần cập nhật field trong protobuf/gRPC | Request có **FieldMask** hoặc semantics hiện diện rõ | Tránh hiểu thiếu scalar như yêu cầu ghi giá trị mặc định |

**Không nên dùng một endpoint PATCH tổng quát như “sửa mọi field” cho những thay đổi cần kiểm soát workflow.** Các trạng thái `paid`, `approved` hoặc `shipped` có thể phải được sinh từ operation nghiệp vụ có phân quyền và validation riêng.

## 9. Optional field không được xóa nhầm khi ánh xạ dữ liệu vào code

Ngay cả khi hợp đồng đúng, cách server decode request vẫn có thể làm mất ý nghĩa “field không được gửi”.

### 9.1. Lỗi chuyển missing thành null

Giả sử JSON Merge Patch:

~~~json
{"emailEnabled":false}
~~~

Nếu code deserialize vào một object có các trường nullable rồi thực hiện kiểu:

~~~text
preferences.emailEnabled = request.emailEnabled
preferences.smsEnabled = request.smsEnabled
preferences.language = request.language
preferences.quietHours = request.quietHours
~~~

với các field không được gửi được gán mặc định `null`, server có thể **xóa nhầm dữ liệu**.

Để xử lý đúng, lớp input phải giữ được **field presence**:

~~~text
if fieldIsPresent(patch, "emailEnabled"):
    preferences.emailEnabled = patch["emailEnabled"]

if fieldIsPresent(patch, "language"):
    validateAndAssign(patch["language"])
~~~

Đây là pseudocode minh họa; với Merge Patch, nếu field có `null` còn phải thực hiện quy tắc **xóa member**, không phải gán null không điều kiện.

### 9.2. Giá trị false, 0 và chuỗi rỗng không phải missing

Sai:

~~~text
if patch.emailEnabled:
    preferences.emailEnabled = patch.emailEnabled
~~~

Khi caller gửi `false`, điều kiện không chạy và server **không tắt email**.

Tương tự, cách lấy default dựa trên truthiness có thể biến số `0` hợp lệ thành default khác. Cần kiểm tra **trường có hiện diện hay không**, sau đó validate giá trị:

~~~text
if hasOwnField(patch, "emailEnabled"):
    requireBoolean(patch["emailEnabled"])
    preferences.emailEnabled = patch["emailEnabled"]
~~~

Với string rỗng, phải quyết định nghiệp vụ: đó là giá trị được phép, yêu cầu xóa, hay invalid? Không tự coi `""`, `null`, `false` và `0` là một trạng thái.

### 9.3. Protobuf/gRPC và FieldMask

Trong RPC/gRPC, nhiều field scalar của Protobuf có thể trả **giá trị mặc định** khi không được gửi, tùy cơ chế presence/phiên bản/runtime. Nếu một update request chỉ có object `Preferences`, server khó biết caller muốn:

- Giữ nguyên `email_enabled`.
- Hay đặt `email_enabled = false`?

Một thiết kế phổ biến dùng **FieldMask** để chỉ rõ những field được cập nhật:

~~~proto
syntax = "proto3";

import "google/protobuf/field_mask.proto";

message Preferences {
  bool email_enabled = 1;
  bool sms_enabled = 2;
  string language = 3;
}

message UpdatePreferencesRequest {
  string customer_id = 1;
  Preferences preferences = 2;
  google.protobuf.FieldMask update_mask = 3;
}
~~~

Khi `update_mask` liệt kê `email_enabled`, server hiểu caller muốn **cập nhật trường đó**, kể cả khi giá trị mới là `false`. Khi không có trường trong mask, server giữ nguyên theo hợp đồng. Cần quy định rõ semantics với default, nested path, clear operation và các trường không được cập nhật.

**FieldMask không tự thực hiện validation hoặc phân quyền**; server vẫn phải kiểm tra scope, field allowlist và phiên bản.

## 10. Validation: kiểm tra request patch và trạng thái cuối

Với cập nhật từng phần, validation cần làm ở **hai thời điểm**:

1. **Trước áp dụng:** patch document có cú pháp và cấu trúc hợp lệ không? Field/path có được phép sửa không? Kiểu và format của giá trị thay đổi có đúng không?
2. **Sau áp dụng:** trạng thái kết quả có thỏa **bất biến nghiệp vụ toàn cục** không?

Ví dụ tài nguyên có:

~~~json
{
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Nếu client dùng Merge Patch:

~~~json
{"quietHours":{"end":null}}
~~~

trạng thái sau merge sẽ thiếu `end`. Nếu hợp đồng quy định “khi `quietHours` tồn tại thì **phải có cả start và end**”, server phải **từ chối toàn bộ patch**; không thể chỉ thấy object patch hợp lệ về JSON mà ghi dữ liệu thiếu.

### 10.1. Tránh dùng create-schema để bắt patch phải có đủ field

Nếu schema tạo resource yêu cầu:

~~~json
{
  "required": ["emailEnabled","smsEnabled","language"]
}
~~~

thì không được dùng nguyên schema ấy để bắt **Merge Patch** có cả ba field; patch chỉ đổi `emailEnabled` là hợp lệ theo ngữ nghĩa cập nhật từng phần.

Một kiến trúc dễ kiểm soát:

~~~text
parse request media type
    |
    v
validate patch syntax + allowed paths
    |
    v
load current resource + check If-Match
    |
    v
apply patch to a working copy
    |
    v
validate final resource + business invariants
    |
    v
commit atomically + generate ETag
    |
    v
return response
~~~

Sơ đồ đơn giản hóa; thực tế phải đảm bảo kiểm tra phiên bản và commit nằm trong **một ranh giới đồng thời phù hợp** để tránh race condition.

### 10.2. Validation ngoài schema

Ví dụ:

- `language` phải thuộc tập được hỗ trợ.
- `quietHours.start` và `quietHours.end` phải đúng format thời gian và quy tắc nghiệp vụ.
- Tần suất bản tin có thể bị giới hạn theo người dùng hoặc khu vực.
- Không cho tắt thông báo bảo mật bắt buộc bằng sửa cấu hình chung.
- Không cho một tenant cập nhật resource của tenant khác.
- Trạng thái `paid` phải xuất phát từ xác minh thanh toán, không phải request tùy ý.

JSON Schema kiểm tra **hình dạng dữ liệu**, không tự thay cho validation nghiệp vụ, tính nhất quán hoặc object-level authorization.

## 11. Lỗi phản hồi và trạng thái HTTP khi cập nhật

| Status | Tình huống có thể gặp | Cách client xử lý |
| --- | --- | --- |
| **200 OK** | PUT/PATCH hoàn tất, trả representation mới | Dùng body và ETag mới |
| **204 No Content** | Cập nhật hoàn tất, không cần body | Không parse JSON body; có thể dùng header mới |
| **201 Created** | PUT tạo mới tài nguyên trước đó chưa có, khi hợp đồng cho phép | Ghi nhận URI và trạng thái tài nguyên |
| **400 Bad Request** | JSON/patch document sai cú pháp | Sửa request |
| **401/403** | Thiếu xác thực hoặc không có quyền cập nhật | Xử lý auth và quyền |
| **404 Not Found** | Không tìm thấy target hoặc chính sách không tiết lộ | Kiểm tra URI/quyền |
| **405 Method Not Allowed** | Endpoint không hỗ trợ PUT/PATCH | Đọc hợp đồng và `Allow` |
| **409 Conflict** | Mâu thuẫn trạng thái nghiệp vụ | Đọc lại trạng thái và xử lý |
| **412 Precondition Failed** | `If-Match` không khớp phiên bản hiện tại | Đọc mới, so sánh và quyết định lại |
| **415 Unsupported Media Type** | PATCH gửi định dạng không được hỗ trợ | Dùng media type công bố |
| **422 Unprocessable Content** | Body đúng cú pháp nhưng vi phạm ràng buộc nội dung | Sửa giá trị hoặc quan hệ trường |
| **428 Precondition Required** | API yêu cầu request có điều kiện nhưng client không gửi | Lấy ETag và gửi `If-Match` |
| **429/503** | Quota hoặc quá tải | Retry có giới hạn theo chính sách; chú ý tác dụng phụ |

Không nên dùng mọi trường hợp bất hợp lệ thành **500**. Response lỗi nên nêu **field/path và mã lỗi ổn định** mà không làm lộ dữ liệu nhạy cảm.

Ví dụ một response validation theo Problem Details:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-preferences",
  "title":"Invalid preferences",
  "status":422,
  "errors":[
    {
      "path":"/quietHours/end",
      "code":"REQUIRED_WHEN_QUIET_HOURS_PRESENT",
      "message":"end is required when quietHours is configured."
    }
  ]
}
~~~

`errors` và `path` ở đây là **trường mở rộng do API tự định nghĩa**; không phải field bắt buộc của Problem Details. Với patch, path lỗi có thể chỉ tới **trạng thái kết quả** thay vì một path thực sự có mặt trong body patch, nên cần ghi rõ cách diễn giải.

## 12. Cập nhật đồng thời: tránh lost update bằng ETag và If-Match

### 12.1. Lỗi ghi đè giữa hai client

Trạng thái ban đầu:

~~~json
{"emailEnabled":true,"language":"vi"}
~~~

Hai client A và B cùng đọc phiên bản `v7`:

1. A muốn `emailEnabled = false`.
2. B muốn `language = en`.
3. A gửi PUT từ snapshot v7 và được ghi nhận.
4. B gửi PUT từ snapshot v7, vẫn chứa `emailEnabled = true`, khiến thay đổi của A **bị ghi đè**.

Đây là **lost update**. PATCH chỉ thay field liên quan có thể giảm rủi ro khi thay đổi độc lập, nhưng **không tự loại bỏ mọi xung đột**. Hai PATCH cùng cập nhật `language` hoặc cùng thay toàn bộ array vẫn có thể ghi đè nhau.

### 12.2. Conditional update với strong ETag

Server trả GET:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v7"

{"emailEnabled":true,"language":"vi"}
~~~

A gửi:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "preferences-v7"

{"emailEnabled":false}
~~~

Server kiểm tra ETag phù hợp, áp dụng và trả ETag mới:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v8"

{"emailEnabled":false,"language":"vi"}
~~~

B vẫn dùng `If-Match: "preferences-v7"`, server phát hiện thay đổi và có thể trả:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "title":"Resource version changed",
  "status":412,
  "detail":"Read the current resource and re-evaluate the update."
}
~~~

B cần đọc trạng thái mới, so sánh với ý định ban đầu và gửi request phù hợp trên phiên bản hiện tại.

### 12.3. Các điểm cần làm đúng

- ETag là **validator do server phát hành**, không phải số version client tự đặt.
- `If-Match` sử dụng **strong comparison**; weak ETag không dùng được để đáp ứng điều kiện strong match.
- Kiểm tra ETag và ghi cập nhật phải được phối hợp **nguyên tử theo ranh giới lưu trữ phù hợp**, tránh “check xong rồi người khác cập nhật trước commit”.
- Nếu server yêu cầu điều kiện nhưng client thiếu `If-Match`, có thể dùng **428 Precondition Required** theo chính sách API.
- Có thể dùng `If-None-Match: *` trong tình huống **chỉ tạo nếu chưa tồn tại**, nếu endpoint hỗ trợ.
- **412** là precondition của HTTP không thỏa; **409** thường dành cho xung đột trạng thái nghiệp vụ khác, không đánh đồng hai trường hợp.

**ETag không tự giải quyết xung đột giữa nhiều hệ thống downstream**. Nó giúp kiểm soát phiên bản tài nguyên mà endpoint cung cấp và bảo vệ trước các cập nhật đồng thời theo hợp đồng.

## 13. Idempotency, retry và kết quả không chắc chắn

Một client gửi request cập nhật có thể gặp **timeout sau khi server đã commit**. Khi đó, việc client không nhận response **không chứng minh** thay đổi chưa thực hiện.

### 13.1. PUT và một số PATCH có thể retry an toàn hơn

Với PUT đặt cấu hình cố định:

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/json

{"emailEnabled":false,"smsEnabled":false,"language":"vi","digestFrequency":"weekly"}
~~~

Lặp lại cùng request thường có **hiệu ứng mong muốn giống nhau** đối với trạng thái được quản lý. Tuy nhiên, nếu sử dụng `If-Match`, retry sau commit có thể nhận **412** vì ETag đã đổi; client cần tra cứu kết quả thay vì coi 412 chắc chắn có nghĩa thay đổi chưa từng xảy ra.

Với Merge Patch đặt một scalar thành giá trị cố định:

~~~json
{"emailEnabled":false}
~~~

lặp lại thường vẫn giữ giá trị false. Nhưng PATCH **không có bảo đảm idempotent chung**: một custom patch `{"incrementBy":1}` hoặc JSON Patch thêm phần tử vào cuối array có thể tăng/thêm nhiều lần.

### 13.2. Tác dụng phụ nghiệp vụ có thể làm “ghi lại y hệt” nguy hiểm

Nếu thay `notificationEnabled` còn kích hoạt:

- Gửi email chào mừng.
- Tạo lịch định kỳ.
- Gọi hệ thống marketing.
- Phát sự kiện để các consumer khác cập nhật.

thì server cần xác định khi nào sự kiện phát sinh: **mỗi HTTP request**, hay **chỉ khi trạng thái thật sự chuyển đổi**? Nếu operation có tác dụng phụ không được lặp, cần cơ chế chống trùng hoặc mô hình action riêng.

### 13.3. Retry theo chính sách

Trước khi retry cần xem:

1. Method/patch cụ thể có an toàn để áp dụng lại không?
2. Request trước có **If-Match**, operation ID hoặc idempotency key được hỗ trợ không?
3. Server có thể đã commit nhưng response bị mất không?
4. Có endpoint tra cứu trạng thái hiện tại, audit hoặc operation result không?
5. Có backoff, jitter, deadline, rate limit và giới hạn số lần thử không?

**Không retry vô hạn** vì có thể tạo tải bổ sung khi server vốn đang chậm. Nếu nghiệp vụ là thanh toán, phê duyệt hoặc hủy đơn, cân nhắc **operation resource** với idempotency và trạng thái rõ thay vì cho client patch một field tùy ý.

## 14. Field-level authorization và ngăn mass assignment

Một API không nên cho client PATCH bất kỳ đường dẫn nào chỉ vì parser hiểu JSON Patch.

Ví dụ response đọc tài khoản:

~~~json
{
  "id":"CUS-81",
  "displayName":"Nguyen An",
  "emailVerified":true,
  "creditLimitMinor":5000000,
  "loyaltyTier":"silver"
}
~~~

Client có thể được phép sửa `displayName`, nhưng **không được tự viết** `emailVerified`, `creditLimitMinor` hoặc `loyaltyTier`.

Nguy hiểm nếu server ánh xạ mọi field JSON vào entity:

~~~http
PATCH /v1/customers/CUS-81 HTTP/1.1
Content-Type: application/merge-patch+json

{"displayName":"An","creditLimitMinor":999999999}
~~~

Thiết kế đúng cần:

- **Allowlist writable fields** theo endpoint và quyền của người gọi.
- **Schema riêng** cho request PUT, Merge Patch và JSON Patch nếu hỗ trợ.
- Kiểm tra path của JSON Patch trước khi áp dụng, gồm cả nested paths.
- Không để **null/remove** xóa field bắt buộc hoặc field quản trị.
- Kiểm tra **tenant và object-level authorization** trước khi đọc/ghi tài nguyên đích.
- Không serialize toàn bộ database model rồi dùng lại nó như input schema cập nhật.

Với JSON Patch, phải kiểm soát cả `from` trong `move`/`copy`, tránh đọc hoặc chuyển dữ liệu thuộc vùng không được phép. Một số path có thể hợp lệ về JSON Pointer nhưng **bị cấm theo nghiệp vụ**.

## 15. Arrays, object lồng và những cập nhật cần mô hình hóa lại

### 15.1. Cập nhật toàn bộ array có thể ghi đè ý định của người khác

Giả sử:

~~~json
{"tags":["priority","gift"]}
~~~

A muốn thêm `fragile`; B muốn xóa `gift`. Nếu cả hai tạo array mới từ snapshot cũ rồi gửi patch thay toàn bộ mảng, request đến sau có thể làm mất thay đổi của request trước.

Hướng thiết kế:

1. Dùng `If-Match` để phát hiện version cũ và yêu cầu client đối chiếu.
2. Nếu phần tử có danh tính bền vững, cung cấp **resource con** như `/orders/ORD-42/items/LINE-2`.
3. Nếu array là một tập hợp đơn giản, có thể công bố **operation thêm/xóa theo ID giá trị** với idempotency rõ; không tự xem array index là danh tính.
4. Với JSON Patch index-based, dùng precondition để tránh áp dụng lên vị trí đã thay đổi.

### 15.2. Nested object cần ranh giới validation

Với Merge Patch:

~~~json
{"shippingAddress":{"city":"Hanoi"}}
~~~

nếu object `shippingAddress` đã tồn tại, những field con khác thường được **giữ nguyên**. Nhưng nếu nghiệp vụ yêu cầu một địa chỉ phải có `line1` và `countryCode`, server phải validate **object sau merge**; khi `shippingAddress` chưa tồn tại, patch này có thể không đủ dữ liệu để tạo object hợp lệ.

### 15.3. Khi update thực chất là một command

Ví dụ:

~~~http
PATCH /v1/orders/ORD-42 HTTP/1.1
Content-Type: application/merge-patch+json

{"status":"paid"}
~~~

Thiết kế này có thể cho client **tự tuyên bố thanh toán thành công**. Nếu muốn thu tiền, nên cung cấp thao tác như tạo `payment capture` hoặc xác nhận từ payment provider, với quyền, trạng thái và idempotency riêng.

**Không ép mọi thao tác nghiệp vụ vào PATCH để “giữ API giống CRUD”.** Mô hình resource/operation phải theo ngữ nghĩa thực.

## 16. Tương thích phiên bản với optional fields và update semantics

Sự thay đổi schema có thể phá consumer ngay cả khi chỉ thêm một trường tùy chọn.

### 16.1. Thêm field mới với PUT replacement

Phiên bản đầu có:

~~~json
{"emailEnabled":true,"smsEnabled":false}
~~~

Phiên bản mới thêm:

~~~json
{"emailEnabled":true,"smsEnabled":false,"language":"vi"}
~~~

Nếu client cũ đọc một phần rồi PUT toàn bộ representation mà nó hiểu, `language` có thể bị bỏ. Với replacement semantics, server có thể **xóa/default field mới**. Điều này tạo rủi ro **client cũ vô tình làm mất giá trị mới**.

Cần chọn chiến lược:

- Phiên bản PUT mới và schema rõ, với cơ chế migration.
- Cho client sửa những **tài nguyên con** ổn định.
- Dùng PATCH cho nhu cầu cập nhật field độc lập, với quy tắc giữ field vắng mặt.
- Bắt buộc `If-Match` để phát hiện stale snapshots.
- Công bố rõ field nào server quản lý, field nào client có quyền đặt.

Không nên chỉ thêm field và cho rằng vì nó optional nên PUT của client cũ chắc chắn an toàn.

### 16.2. Thêm field optional vào PATCH

Với một Merge Patch object, **không gửi field mới** đồng nghĩa giữ nguyên field đó. Điều này thường thuận lợi hơn cho consumer cũ, nhưng vẫn cần xác minh:

- Client cũ có parser phản hồi quá nghiêm ngặt không?
- Server có thêm validation liên trường khiến patch cũ bị từ chối không?
- Field mới có thay đổi ý nghĩa của field cũ không?
- Một giá trị default mới có tác dụng phụ hoặc thay đổi hành vi không?

### 16.3. Đổi semantics của null là breaking change

Nếu ban đầu `"nickname":null` trong một custom PATCH nghĩa là “xóa nickname”, nhưng phiên bản sau lại nghĩa là “giữ nguyên”, client cũ có thể hành động sai. Không được thay đổi quy tắc **missing/null/clear** mà không công bố và có kế hoạch phiên bản.

### 16.4. Giữ media type và format ổn định

Client gửi Merge Patch không thể tự động được diễn giải như JSON Patch. Nếu chuyển định dạng, cần thông báo media type, cập nhật OpenAPI/SDK và kiểm thử nhiều phiên bản consumer. Không nên nhận nhầm `application/json` rồi đoán định dạng theo body không có quy tắc.

## 17. Ví dụ hoàn chỉnh: hợp đồng cập nhật cấu hình thông báo

### 17.1. Mô hình resource

URI:

~~~text
/v1/customers/{customerId}/preferences
~~~

Representation đọc:

~~~json
{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly",
  "quietHours": {
    "start": "22:00",
    "end": "07:00"
  }
}
~~~

Quy ước:

- `emailEnabled`, `smsEnabled`, `language` và `digestFrequency` là **trường bắt buộc** của representation có thể thay thế.
- `quietHours` có thể **không tồn tại**; nếu có, phải chứa cả `start` và `end` đúng format.
- Client không được tự sửa `customerId`, `createdAt` hoặc trường quyền.
- Server hỗ trợ PUT và **JSON Merge Patch**. Không giả định hỗ trợ JSON Patch nếu chưa công bố.
- Các thao tác ghi yêu cầu **If-Match**; thiếu precondition có thể trả **428** theo chính sách.

### 17.2. GET hiện tại

~~~http
GET /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v7"

{
  "emailEnabled": true,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "weekly",
  "quietHours": {"start":"22:00","end":"07:00"}
}
~~~

### 17.3. PUT toàn bộ trạng thái mong muốn

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "preferences-v7"

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "daily"
}
~~~

Trường `quietHours` vắng mặt nên **bị bỏ khỏi trạng thái mới** theo hợp đồng của PUT này. `emailEnabled` và `digestFrequency` nhận giá trị mới. Một response phù hợp:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "preferences-v8"

{
  "emailEnabled": false,
  "smsEnabled": false,
  "language": "vi",
  "digestFrequency": "daily"
}
~~~

### 17.4. PATCH chỉ đổi một trường

Client khác GET được ETag `"preferences-v8"`, chỉ muốn bật SMS:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "preferences-v8"

{"smsEnabled":true}
~~~

Server kiểm tra quyền, ETag, validation, rồi cập nhật `smsEnabled`; các trường khác giữ nguyên. Nếu không cần trả body, có thể trả:

~~~http
HTTP/1.1 204 No Content
ETag: "preferences-v9"
~~~

**204 không có response body**. Client dùng ETag mới theo quy ước hoặc GET lại để nhận representation mới.

### 17.5. Request không hợp lệ

Sai kiểu:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "preferences-v9"

{"smsEnabled":"false"}
~~~

`"false"` là **string**, không phải JSON boolean `false`. Server cần báo lỗi validation, không tự ép kiểu âm thầm nếu hợp đồng không cho phép.

Xóa trường bắt buộc:

~~~http
PATCH /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "preferences-v9"

{"language":null}
~~~

Theo Merge Patch, lệnh này **xóa `language`**; vì representation yêu cầu luôn có ngôn ngữ, **trạng thái kết quả không hợp lệ** và server phải từ chối toàn bộ patch, không tự ghi resource thiếu field.

### 17.6. Quy tắc PUT không đầy đủ

~~~http
PUT /v1/customers/CUS-81/preferences HTTP/1.1
Content-Type: application/json
If-Match: "preferences-v9"

{"emailEnabled":false}
~~~

Theo hợp đồng đã công bố, request PUT này **không đầy đủ** vì thiếu các trường bắt buộc khác. Nó phải bị từ chối, **không được lén xử lý như PATCH**. Nhờ vậy client biết rõ mình nên dùng method nào.

## 18. Kiểm thử hợp đồng với dữ liệu tùy chọn và đồng thời

| Kịch bản | Điều cần kiểm chứng |
| --- | --- |
| PUT đủ field | Tài nguyên sau update khớp desired representation theo hợp đồng |
| PUT thiếu field bắt buộc | Bị từ chối, không âm thầm giữ field cũ |
| PUT bỏ field tùy chọn | Field bị xóa/reset theo đúng semantics đã công bố |
| Merge Patch bỏ field | Field cũ giữ nguyên |
| Merge Patch gửi `false` | Giá trị false được áp dụng, không bị coi là missing |
| Merge Patch gửi `0` | Số 0 được kiểm tra theo miền và áp dụng nếu hợp lệ |
| Merge Patch gửi `null` cho field tùy chọn | Field bị loại bỏ theo Merge Patch |
| Merge Patch gửi `null` cho field bắt buộc | Patch bị từ chối do trạng thái cuối không hợp lệ |
| Merge Patch object con chỉ cập nhật một field | Field con không được gửi giữ nguyên |
| Merge Patch array | Array được thay như một giá trị |
| JSON Patch `replace null` so với `remove` | Gán null khác xóa field nếu server hỗ trợ JSON Patch |
| JSON Patch với path/operation bị cấm | Không có phần thay đổi nào được commit |
| Hai client dùng cùng ETag | Một request thành công, request dựa trên ETag cũ bị từ chối theo precondition |
| Request ghi không có If-Match khi bắt buộc | Có lỗi `428` hoặc phản hồi hợp đồng phù hợp |
| Timeout sau commit | Client có thể tra cứu/xác minh kết quả, retry không tạo tác dụng phụ trùng |
| Update field server quản lý | Bị từ chối kể cả khi field tồn tại trong GET response |
| Cập nhật tài nguyên tenant khác | Không vượt object-level authorization |
| Server thêm field mới, client cũ PUT/PATCH | Không gây mất dữ liệu ngoài kế hoạch tương thích |

Nên kiểm tra cả **response code, ETag mới, trạng thái lưu cuối, tác dụng phụ và audit event**. Kiểm thử chỉ đối chiếu HTTP 200 mà không xác minh field bị giữ/xóa là chưa đủ cho nghiệp vụ cập nhật.

## 19. Bài tập tự kiểm tra

### Câu 1 — PUT hay PATCH?

Client đọc cấu hình có 5 trường, chỉ muốn đổi `emailEnabled`. Khi nào nên dùng PUT và khi nào nên dùng PATCH?

**Gợi ý:** Nếu client có representation đầy đủ và chủ động muốn đặt toàn bộ trạng thái, PUT phù hợp. Nếu chỉ muốn thay một field và giữ nguyên các field khác, PATCH với media type/hợp đồng rõ thường an toàn hơn.

### Câu 2 — Missing so với null

Với Merge Patch, hai body sau có khác nhau không?

~~~json
{}
~~~

~~~json
{"nickname":null}
~~~

**Gợi ý:** Có. Object rỗng thường không thay đổi gì; `nickname:null` yêu cầu xóa thành viên nickname khỏi target.

### Câu 3 — Gán null thật sự

Một API cần lưu `"nickname":null` như một trạng thái khác với nickname bị xóa. Có nên dùng Merge Patch `{"nickname":null}` để gán null không?

**Gợi ý:** Không; theo Merge Patch, null biểu thị xóa thành viên. Có thể chọn JSON Patch `replace`/`add` với `value:null` hoặc schema tùy chỉnh phân biệt set/unset.

### Câu 4 — Lỗi false

Server dùng `if (request.emailEnabled)` trước khi cập nhật. Vì sao client không thể tắt email?

**Gợi ý:** `false` không thỏa điều kiện truthy; phải kiểm tra **field presence**, sau đó xử lý boolean.

### Câu 5 — Validation object lồng

`quietHours` yêu cầu cả `start` và `end`. Client Merge Patch `{"quietHours":{"start":"23:00"}}` lên resource đã có cả hai field. Kết quả hợp lệ không?

**Gợi ý:** Theo merge đệ quy, `end` được giữ; trạng thái có thể hợp lệ nếu quy tắc thời gian cho phép. Nếu trước đó chưa có `quietHours`, cần validation sau merge và có thể từ chối thiếu `end`.

### Câu 6 — Lost update

A và B đọc ETag `v7`. A cập nhật email thành công, nhận `v8`. B gửi PUT với `If-Match: v7`. Server phải làm gì?

**Gợi ý:** Tiền điều kiện không thỏa nên thường trả **412 Precondition Failed**, để B đọc lại và quyết định cập nhật trên phiên bản mới.

### Câu 7 — Array và retry

JSON Patch `add` vào `/tags/-` bị timeout. Client có nên gửi lại nguyên patch vô điều kiện?

**Gợi ý:** Không. Lần trước có thể đã thêm phần tử; retry có thể thêm trùng. Cần xác minh trạng thái, precondition hoặc một operation idempotent theo ID rõ.

### Câu 8 — Bảo mật field update

Body Merge Patch hợp lệ về JSON nhưng chứa `{"creditLimitMinor":999999999}`. Có thể chấp nhận vì schema parser đọc được không?

**Gợi ý:** Không. Server cần writable-field allowlist, authorization và quy tắc nghiệp vụ, không cho client tự sửa field server quản lý.

## 20. Checklist thiết kế API cập nhật

- [ ] Đã định nghĩa rõ **tài nguyên đích**, representation có thể thay thế và quyền ghi của client.
- [ ] Đã chọn **PUT** cho desired-state replacement hoặc **PATCH** cho thay đổi từng phần với media type được công bố.
- [ ] Với PUT, mọi trường bắt buộc được kiểm tra; field tùy chọn vắng mặt có semantics rõ.
- [ ] Với PATCH, phân biệt **không gửi**, **đặt giá trị**, **xóa** và **gán null** khi hợp đồng cần.
- [ ] Không nhầm **JSON Merge Patch null = remove** với gán JSON null.
- [ ] Nếu dùng JSON Patch, kiểm tra operation/path hợp lệ, khả năng thay array và yêu cầu áp dụng nguyên tử.
- [ ] Parser/server không làm mất thông tin **field presence**; xử lý đúng `false`, `0` và chuỗi rỗng.
- [ ] Schema và validation riêng cho create, replacement, patch; kiểm tra trạng thái **sau update**.
- [ ] Không cho client sửa trường server quản lý; có **field-level và object-level authorization**.
- [ ] Có kiểm soát **concurrency** bằng ETag/`If-Match` hoặc cơ chế tương đương khi cần.
- [ ] Server phân biệt lỗi validation, thiếu precondition, xung đột phiên bản và xung đột nghiệp vụ.
- [ ] Cập nhật array/nested object tránh xóa nhầm hoặc lost update; cân nhắc tài nguyên con có ID.
- [ ] Retry và timeout không tạo hiệu ứng phụ trùng; có cách xác minh trạng thái sau lỗi mạng.
- [ ] Thay đổi optional field, default, null semantics và schema có kế hoạch tương thích client cũ.
- [ ] Đã kiểm thử **missing/null/value/clear**, concurrent update, lỗi sau commit và payload không được phép.

---

**Ghi nhớ:** **PUT** diễn đạt trạng thái mong muốn đầy đủ của tài nguyên đích; **PATCH** diễn đạt thay đổi từng phần theo **định dạng patch đã công bố**. Với dữ liệu tùy chọn, điều quan trọng không chỉ là thuộc tính có thể thiếu hay nhận null, mà là **thiếu nghĩa gì, null nghĩa gì và client có muốn xóa hay không**. Thiết kế tốt cần kết hợp **schema và validation sau cập nhật, kiểm soát quyền ghi, ETag/If-Match, idempotency và quy tắc tương thích**, để thay đổi nhỏ không vô tình làm mất dữ liệu hoặc tạo lỗi nghiệp vụ khi nhiều hệ thống cùng tích hợp.
