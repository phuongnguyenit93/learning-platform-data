# PATCH và hợp đồng cập nhật từng phần

## 1. Vì sao cần một hợp đồng cập nhật từng phần?

Một hệ thống CRM cung cấp tài nguyên khách hàng gồm tên, email, địa chỉ, trạng thái xác minh và thông tin phân hạng. Ứng dụng di động chỉ cần sửa số điện thoại, nhưng nếu gửi lại toàn bộ biểu diễn bằng cách cập nhật không cẩn thận, nó có thể ghi đè địa chỉ vừa được nhân viên hỗ trợ thay đổi hoặc vô tình sửa một trường mà client không có quyền quản lý.

HTTP định nghĩa phương thức **PATCH** để client gửi **tài liệu mô tả những thay đổi cần áp dụng** lên tài nguyên đích, thay vì nhất thiết phải gửi một biểu diễn đầy đủ của trạng thái mới như cách thường dùng với PUT. Tuy nhiên, PATCH không tự định nghĩa một cú pháp JSON chung. Ý nghĩa của body phụ thuộc vào **media type của tài liệu patch** và hợp đồng của endpoint.

Bài học thuộc chương **Ngữ nghĩa phương thức HTTP và thao tác tài nguyên** của `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là thiết kế API như hợp đồng giao tiếp giữa các hệ thống: phương thức HTTP, dữ liệu trao đổi, lỗi, quyền thay đổi, cập nhật đồng thời, retry, hiệu năng và khả năng tương thích phải được thống nhất giữa client với server.

Sau bài học, bạn có thể:

- Phân biệt PATCH với PUT, POST và những thao tác thay đổi nghiệp vụ.
- Giải thích **JSON Merge Patch** và **JSON Patch**, kể cả khác biệt về `null`, thuộc tính vắng mặt và mảng.
- Thiết kế cập nhật có điều kiện với `ETag`, `If-Match` và các status phản ánh xung đột.
- Quy định rõ tính nguyên tử, tính idempotent, cơ chế retry và các bất biến nghiệp vụ.
- Xác định quyền sửa **theo trường**, validation, nhật ký kiểm toán và kiểm thử hợp đồng.

## 2. PATCH mang ý nghĩa gì trong HTTP?

Theo RFC 5789, PATCH yêu cầu máy chủ **áp dụng tập thay đổi được mô tả trong request body** lên tài nguyên được xác định bởi request URI. PATCH không có nghĩa mặc định “hãy hợp nhất object JSON này với object cũ”; việc hợp nhất chỉ đúng khi client sử dụng một định dạng có quy tắc như `application/merge-patch+json`.

Một request ví dụ:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "customer-c_17-v8"

{"phoneNumber":"+84901234567"}
```

Nếu server hỗ trợ JSON Merge Patch, trường `phoneNumber` được đặt sang giá trị mới; các trường khác không có trong tài liệu patch giữ nguyên theo quy tắc định dạng. Server vẫn phải kiểm tra quyền, tính hợp lệ, phiên bản và các ràng buộc nghiệp vụ.

### 2.1. PATCH không phải phương thức safe

PATCH được dùng để **yêu cầu thay đổi trạng thái**, nên không phải phương thức *safe*. Không dùng một công cụ crawler hoặc giám sát tự động gọi PATCH như cách kiểm tra bằng GET/HEAD.

PATCH cũng **không được HTTP bảo đảm là idempotent**. Một PATCH cụ thể có thể được thiết kế để có hiệu ứng idempotent, nhưng các thao tác như thêm phần tử vào cuối danh sách hoặc tăng số lượng có thể tạo hiệu ứng mới mỗi lần gửi.

### 2.2. PATCH không đồng nghĩa sửa đúng một trường

Một tài liệu patch có thể thay đổi một hoặc nhiều thuộc tính trong **một thao tác cập nhật logic**. Ví dụ, đổi đồng thời `street` và `city` để bảo đảm địa chỉ không ở trạng thái nửa mới nửa cũ. Server phải áp dụng cả tài liệu patch một cách nguyên tử theo yêu cầu của PATCH trong HTTP: nếu một bước không thành công, **không được để tài nguyên xuất hiện ở trạng thái chỉ áp dụng được một phần thay đổi**.

### 2.3. URI đích chỉ ra tài nguyên chịu cập nhật

`PATCH /v1/customers/c_17` có mục tiêu là tài nguyên khách hàng `c_17`. Một endpoint `PATCH /v1/customers/c_17/addresses/a_8`, nếu được hỗ trợ, có tài nguyên đích là địa chỉ `a_8`. Quyết định mô hình hóa địa chỉ như thuộc tính hay tài nguyên con phải xuất phát từ vòng đời, quyền sở hữu và thao tác nghiệp vụ, không phải chỉ từ việc địa chỉ là object JSON.

## 3. PATCH, PUT và POST: khác nhau ở đâu?

| Phương thức | Ý nghĩa HTTP | Body thường đại diện cho gì? | Idempotency mặc định |
|---|---|---|---|
| **GET** | Lấy biểu diễn | Không phải yêu cầu ghi | Safe, idempotent |
| **PUT** | Tạo hoặc thay thế trạng thái tài nguyên đích bằng trạng thái xác định trong representation | Biểu diễn trạng thái được mong muốn tại URI đích | Idempotent |
| **PATCH** | Áp dụng các thay đổi nêu trong patch document lên tài nguyên đích | Tài liệu thay đổi theo một media type được công bố | Không được bảo đảm |
| **POST** | Yêu cầu tài nguyên đích xử lý nội dung theo ngữ nghĩa của tài nguyên ấy | Dữ liệu tạo mới, command hoặc input của quy trình | Không được bảo đảm |
| **DELETE** | Yêu cầu xóa ánh xạ tài nguyên đích theo ngữ nghĩa DELETE | Thường không cần body theo hợp đồng thông dụng | Idempotent |

PUT có nghĩa thay thế **trạng thái tài nguyên đích theo representation được cung cấp**. Tuy nhiên, server có thể duy trì những trường do hệ thống quản lý như `createdAt` hoặc ID và phải mô tả rõ biểu diễn nào là hợp lệ khi PUT. Không được nói rằng “PUT luôn ghi đè mọi cột database” hoặc “PUT cập nhật từng trường” như một chân lý của HTTP.

Ví dụ với `/v1/preferences/me`:

```http
PUT /v1/preferences/me HTTP/1.1
Host: api.example.test
Content-Type: application/json
Authorization: Bearer <access_token>

{
  "locale":"vi-VN",
  "theme":"dark",
  "notificationsEnabled":true
}
```

Client nêu trạng thái ưu tiên mong muốn cho tài nguyên này. Ngược lại, chỉ muốn đổi theme có thể dùng:

```http
PATCH /v1/preferences/me HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{"theme":"dark"}
```

**POST phù hợp hơn** khi thao tác là một quyết định nghiệp vụ có quy trình, không đơn thuần là sửa một trường tự do. Ví dụ, hủy đơn hàng phải kiểm tra thanh toán, kho, vận chuyển và quyền hủy. Thay vì cho phép `PATCH /orders/o_204` với `{"status":"CANCELLED"}`, có thể công bố `POST /v1/orders/o_204/cancellation-requests` để tạo yêu cầu hủy có thể được xử lý bất đồng bộ và theo dõi riêng.

## 4. Hai định dạng patch JSON thường dùng

**PATCH là method; JSON Merge Patch và JSON Patch là hai định dạng body khác nhau.** Chúng có media type riêng, cú pháp và quy tắc khác nhau. Không gửi cùng một JSON rồi kỳ vọng server hiểu theo cả hai.

| Thuộc tính | JSON Merge Patch — RFC 7396 | JSON Patch — RFC 6902 |
|---|---|---|
| Media type | `application/merge-patch+json` | `application/json-patch+json` |
| Hình dạng thường gặp | Object chứa các trường muốn thay đổi | Mảng các operation |
| Đổi một giá trị | `{"name":"An"}` | `{"op":"replace","path":"/name","value":"An"}` |
| Xóa thuộc tính | `{"nickname":null}` | `{"op":"remove","path":"/nickname"}` |
| Trường vắng mặt | Không thay đổi | Chỉ những path được nêu trong operation mới được xử lý |
| Mảng | Thường thay thế **cả mảng** khi gửi giá trị mảng | Có `add`, `remove`, `replace` với chỉ số hoặc `-` |
| Điều kiện dựa vào nội dung | Không có operation `test` riêng | Có operation `test` |
| Phù hợp | Thay một số trường đơn giản của object | Thao tác chính xác lên cấu trúc, kể cả mảng |

Hai cách đều có thể dùng với `If-Match` để chống ghi đè do cập nhật đồng thời. Trong thực tế, nhiều API lựa chọn chỉ hỗ trợ **một** media type để giảm độ phức tạp; client phải theo đúng tài liệu của endpoint.

## 5. JSON Merge Patch: ý nghĩa của trường thiếu và null

Giả sử trạng thái hiện tại của khách hàng là:

```json
{
  "id": "c_17",
  "displayName": "An",
  "phoneNumber": "+84901111111",
  "profile": {
    "city": "Hà Nội",
    "country": "VN",
    "postalCode": "100000"
  },
  "tags": ["retail", "loyal"]
}
```

### 5.1. Chỉ cập nhật những trường được gửi

Request:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{
  "phoneNumber": "+84902222222",
  "profile": {
    "city": "Đà Nẵng"
  }
}
```

Theo JSON Merge Patch, `phoneNumber` trở thành số mới; `profile.city` trở thành “Đà Nẵng”; `profile.country` và `profile.postalCode` vẫn giữ nguyên. Các trường như `displayName` và `tags` không xuất hiện trong patch nên không đổi.

Nếu API có quy tắc “không được sửa `phoneNumber` khi chưa xác minh OTP”, server phải áp dụng quy tắc đó **trước khi commit**, dù định dạng merge patch tự thân cho phép trường này xuất hiện.

### 5.2. Null là chỉ thị xóa, không phải “không cập nhật”

Request:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{
  "profile": {
    "postalCode": null
  }
}
```

Trong JSON Merge Patch, `null` biểu thị **loại bỏ thành viên `postalCode`** khỏi object. Nó **không** giống việc bỏ trường khỏi patch.

| Input với Merge Patch | Hiệu quả đối với `profile.postalCode` |
|---|---|
| Không gửi `profile` hoặc không gửi `postalCode` trong `profile` | Giữ nguyên |
| `"postalCode":"550000"` | Đặt giá trị mới |
| `"postalCode":null` | Loại bỏ trường khỏi object |
| `"profile":null` | Loại bỏ toàn bộ thuộc tính `profile` |

Nếu mô hình dữ liệu cần phân biệt “trường hiện diện với giá trị JSON `null`” và “trường bị xóa”, **JSON Merge Patch không phải lựa chọn thuận tiện** cho thao tác gán giá trị null đó. Có thể dùng JSON Patch với `replace` và `value: null`, hoặc định nghĩa hành động chuyên biệt, tùy nhu cầu.

### 5.3. Mảng được thay như một giá trị

Request Merge Patch:

```json
{
  "tags": ["retail", "vip"]
}
```

Mảng `tags` hiện tại được **thay bằng** mảng mới. Đây không phải phép “thêm tag vip” vào danh sách hiện hữu; nếu client không biết tag vừa được một người khác thêm, request có thể làm mất cập nhật đó. Khi cần cập nhật từng phần tử an toàn, cân nhắc JSON Patch, một subresource riêng, hoặc API command với điều kiện phiên bản.

### 5.4. Một chi tiết ít được chú ý: tài liệu patch không nhất thiết là object

RFC 7396 cho phép tài liệu patch có giá trị không phải object (chẳng hạn một mảng hoặc scalar). Theo thuật toán MergePatch, khi patch không phải object, nó **thay toàn bộ target** bằng giá trị patch. API nghiệp vụ có thể giới hạn chỉ chấp nhận patch dạng object và trả lỗi thích hợp cho kiểu khác, nhưng đó là **ràng buộc của hợp đồng ứng dụng**, không phải quy tắc ngầm của RFC.

Vì vậy, đừng chỉ nhận body bất kỳ và đẩy thẳng vào object persistence mà bỏ kiểm tra schema, kiểu, giới hạn kích thước và các trường được phép chỉnh.

## 6. JSON Patch: mô tả thao tác bằng đường dẫn

JSON Patch sử dụng một mảng operation. Mỗi operation có `op`, `path` và các trường khác khi cần. Những giá trị `path` dùng cú pháp **JSON Pointer** (RFC 6901), không phải đường dẫn URI hay JSONPath.

Ví dụ muốn sửa tên hiển thị, xóa nickname và thêm tag:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json-patch+json
If-Match: "customer-c_17-v8"

[
  {"op":"replace","path":"/displayName","value":"An Nguyễn"},
  {"op":"remove","path":"/nickname"},
  {"op":"add","path":"/tags/-","value":"vip"}
]
```

Patch này chỉ thành công khi các điều kiện về path và phép toán được đáp ứng, chẳng hạn `/nickname` phải tồn tại đối với `remove`. Nếu một operation thất bại, **toàn bộ patch phải không được áp dụng một phần**.

### 6.1. Sáu operation chuẩn

| Operation | Ý nghĩa | Ví dụ |
|---|---|---|
| `add` | Thêm giá trị vào object/mảng theo quy tắc JSON Patch; với object có thể thay giá trị member đang tồn tại | `{"op":"add","path":"/tags/-","value":"vip"}` |
| `remove` | Loại bỏ giá trị ở path tồn tại | `{"op":"remove","path":"/nickname"}` |
| `replace` | Thay giá trị ở path tồn tại | `{"op":"replace","path":"/displayName","value":"An"}` |
| `move` | Chuyển giá trị từ `from` đến `path` | `{"op":"move","from":"/a","path":"/b"}` |
| `copy` | Sao chép giá trị từ `from` đến `path` | `{"op":"copy","from":"/a","path":"/b"}` |
| `test` | Kiểm tra giá trị tại path bằng giá trị dự kiến; thất bại thì patch thất bại | `{"op":"test","path":"/status","value":"DRAFT"}` |

Các operation được áp dụng **theo thứ tự trong mảng** trên kết quả trung gian của operation trước, nhưng tính nguyên tử yêu cầu trạng thái chỉ được công bố khi **toàn bộ patch thành công**. Ví dụ, sau khi remove phần tử tại chỉ số 0, các chỉ số mảng tiếp theo thay đổi; việc không chú ý thứ tự là lỗi thường gặp.

### 6.2. JSON Pointer không phải dấu chấm của object

- `/profile/city` trỏ đến thành viên `city` nằm trong `profile`.
- `/tags/0` trỏ phần tử đầu của mảng `tags`.
- `/tags/-` được operation `add` dùng để thêm vào cuối mảng; không mặc định dùng được cho mọi operation.
- Trong một đoạn của JSON Pointer, `~1` giải mã thành ký tự `/` và `~0` giải mã thành `~`. Ví dụ key JSON thực là `a/b` thì path tương ứng là `/a~1b`.

Không sử dụng `/profile.city` để biểu thị key `city` bên trong `profile`; đó là một key khác có tên `profile.city` ở mức gốc, nếu tồn tại.

### 6.3. Operation test không thay thế mọi precondition HTTP

Giả sử chỉ muốn sửa mức ưu tiên khi đơn còn ở trạng thái DRAFT:

```http
PATCH /v1/orders/o_204 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json-patch+json
If-Match: "order-o_204-v3"

[
  {"op":"test","path":"/status","value":"DRAFT"},
  {"op":"replace","path":"/priority","value":"HIGH"}
]
```

`test` kiểm tra một giá trị trong biểu diễn mà patch đang áp dụng. `If-Match` kiểm tra validator của tài nguyên theo HTTP, thường hữu ích để bảo vệ khỏi **lost update** trên toàn biểu diễn. Chúng bổ trợ nhau nhưng không đồng nghĩa; server phải bảo đảm việc kiểm tra và ghi được thực hiện đúng ranh giới giao dịch.

### 6.4. JSON Patch có thể cố ý đặt null

Nếu muốn giá trị JSON `null` thực sự tồn tại ở thuộc tính `nickname`:

```json
[
  {"op":"replace","path":"/nickname","value":null}
]
```

Tùy schema của API, điều này có thể hợp lệ hoặc bị từ chối. Khác với Merge Patch, `value:null` trong JSON Patch không tự biến thành lệnh xóa.

## 7. Hợp đồng PATCH phải nêu những gì?

Một endpoint không đầy đủ nếu chỉ ghi “hỗ trợ PATCH” và đưa một body JSON mẫu. Hai team triển khai độc lập cần cùng hiểu:

| Khía cạnh | Điều khoản cần công bố |
|---|---|
| Tài nguyên đích | URI, định danh, điều kiện tồn tại, quyền đọc/ghi, có cho phép tạo qua PATCH không |
| Media type | `application/merge-patch+json`, `application/json-patch+json` hay định dạng riêng |
| Trường/path hợp lệ | Danh sách được phép ghi; trường chỉ đọc và trường hệ thống quản lý |
| Ngữ nghĩa thiếu/null/mảng | Cách xóa, thay thế, thêm phần tử và biểu diễn giá trị null |
| Kiểu và validation | Định dạng email/số, phạm vi giá trị, enum, quan hệ giữa các trường, độ lớn tối đa |
| Cập nhật đồng thời | `ETag`, `If-Match`, yêu cầu precondition, lỗi khi validator cũ |
| Tính nguyên tử | Không có cập nhật một phần; cách xử lý tác động sang tài nguyên liên quan |
| Status và lỗi | Thành công `200`/`204`, xung đột `409`, precondition `412`, kiểu patch không hỗ trợ `415`, v.v. |
| Khả năng retry | Có idempotent hay không, có hỗ trợ idempotency key hay tra cứu kết quả |
| Versioning | Khi thêm/bỏ trường hoặc đổi quy tắc cập nhật, cách duy trì tương thích |
| Bảo mật/vận hành | Authn/authz theo trường, audit, rate limit, cache, log an toàn và tracing |

Với HTTP, header `Content-Type` nói **body request thuộc định dạng nào**, còn `Accept` nói client mong nhận **kiểu representation nào** trong response. Không nhầm hai trường: một API có thể nhận `application/json-patch+json` nhưng trả `application/json`.

## 8. Khám phá khả năng PATCH: OPTIONS và Accept-Patch

Theo RFC 5789, server có thể công bố những định dạng patch hỗ trợ qua header **`Accept-Patch`**, thường trong response `OPTIONS`. Ví dụ:

```http
OPTIONS /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, PATCH, OPTIONS
Accept-Patch: application/merge-patch+json, application/json-patch+json
```

`Accept-Patch` có thể xuất hiện ở các response khác và việc có header này là dấu hiệu hỗ trợ PATCH cho tài nguyên theo quy tắc RFC. **Không phải API nào cũng công bố `Accept-Patch`**, và thiếu header không tự chứng minh PATCH không được hỗ trợ. `Allow` liệt kê những method được endpoint cho phép; nếu gửi PATCH không được phép, có thể nhận `405 Method Not Allowed` cùng `Allow` phù hợp.

Nếu endpoint hỗ trợ PATCH nhưng không chấp nhận media type mà client gửi, `415 Unsupported Media Type` là phản hồi thích hợp. `406 Not Acceptable` nói về việc không thể cung cấp representation **response** phù hợp `Accept`, không nên nhầm với `415`.

Với trình duyệt, request PATCH liên nguồn (*cross-origin*) có thể cần preflight CORS qua OPTIONS. **CORS không thay thế xác thực, phân quyền và hợp đồng phương thức HTTP**; server phải xử lý đúng cả chính sách nguồn lẫn quyền trên tài nguyên.

## 9. Tránh ghi đè dữ liệu khi nhiều client cập nhật

### 9.1. Vấn đề lost update

Giả sử hai ứng dụng cùng GET biểu diễn khách hàng phiên bản `v8`:

- A muốn đổi số điện thoại.
- B muốn đổi địa chỉ.
- A gửi PATCH với dữ liệu dựa trên `v8`, server cập nhật thành `v9`.
- B vẫn gửi PATCH dựa trên `v8`. Nếu server áp dụng mà không kiểm soát phiên bản, B có thể vô tình ghi đè thông tin mới hoặc vi phạm quy tắc nghiệp vụ tùy định dạng patch và cách triển khai.

Patch một trường đôi khi giúp giảm khả năng đè nhầm so với PUT toàn bộ, nhưng **không tự loại bỏ mọi race condition**. Hai patch cùng sửa một trường, một patch thay cả mảng, hoặc hai trường có bất biến chung vẫn có thể xung đột.

### 9.2. Sử dụng ETag và If-Match

Server gửi validator cho biểu diễn:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-c_17-v8"
Cache-Control: private, no-store

{
  "id":"c_17",
  "displayName":"An",
  "phoneNumber":"+84901111111"
}
```

Client gửi cập nhật trên phiên bản quan sát được:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/merge-patch+json
If-Match: "customer-c_17-v8"

{"phoneNumber":"+84902222222"}
```

Nếu `v8` vẫn là validator hợp lệ của tài nguyên, server có thể áp dụng patch và trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "customer-c_17-v9"
Cache-Control: private, no-store

{
  "id":"c_17",
  "displayName":"An",
  "phoneNumber":"+84902222222"
}
```

Nếu tài nguyên đã đổi thành `v9` trước khi B gửi `If-Match: "customer-c_17-v8"`, server từ chối theo HTTP precondition:

```http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/stale-version",
  "title":"Resource version has changed",
  "status":412,
  "detail":"Fetch the current representation and review the change."
}
```

**`If-Match` dùng so sánh mạnh (*strong comparison*)** theo HTTP; validator yếu `W/"..."` không phù hợp để đạt yêu cầu khớp mạnh của `If-Match`. Trong một API yêu cầu optimistic concurrency, có thể trả `428 Precondition Required` khi client không gửi precondition bắt buộc.

Khi nhận `412`, client **không nên tự gửi lại patch trên phiên bản mới mà không kiểm tra xung đột nghiệp vụ**. Hãy GET dữ liệu hiện tại, xem lại ý định của người dùng, rồi quyết định tạo patch mới khi thích hợp. Với hành động có tác động quan trọng, client có thể cần xác nhận lại.

### 9.3. Phân biệt 409 với 412

- **`412 Precondition Failed`:** điều kiện HTTP, chẳng hạn `If-Match`, không được thỏa.
- **`409 Conflict`:** trạng thái hiện tại của tài nguyên mâu thuẫn với thao tác được đề nghị, trong trường hợp không được thể hiện bằng một precondition HTTP cụ thể hoặc khi hợp đồng chọn dùng status này cho xung đột nghiệp vụ.

Ví dụ, cập nhật ngày giao hàng khi đơn đã bàn giao hãng vận chuyển có thể bị `409`, dù ETag mà client dùng là mới nhất. **Phiên bản mới nhất không tự có nghĩa hành động được phép**.

## 10. Nguyên tử và các bất biến nghiệp vụ

PATCH có yêu cầu **atomic application**: nếu một operation trong tài liệu không thể áp dụng thành công, server không được công bố trạng thái tài nguyên như thể đã áp dụng chỉ vài operation. Điều này đặc biệt dễ thấy với JSON Patch:

```json
[
  {"op":"replace","path":"/contact/phone","value":"+84902222222"},
  {"op":"remove","path":"/address/missingField"}
]
```

Nếu `/address/missingField` không tồn tại, `remove` thất bại. Kết quả phù hợp là **không giữ thay đổi số điện thoại** của operation đầu; server trả lỗi thay vì để tài nguyên ở trạng thái nửa cập nhật.

### 10.1. Validation phải xét trạng thái sau patch

Một hồ sơ có hai trường `startDate` và `endDate`, quy tắc `startDate <= endDate`. Nếu client gửi patch đồng thời thay cả hai, server phải đánh giá kết quả sau khi áp dụng logic patch, không chỉ kiểm tra từng field độc lập một cách máy móc.

Một giỏ hàng có quy tắc tổng số lượng không vượt quá 10. Khi PATCH một dòng giỏ, server còn phải kiểm tra tổng thể, dù endpoint đích chỉ là `/carts/cart_44/items/li_02`. Việc tách resource để dễ cập nhật **không được làm mất bất biến ở cấp aggregate**.

### 10.2. PATCH có thể ảnh hưởng tài nguyên khác

Theo RFC 5789, PATCH có thể tạo tác động bên lề đến các tài nguyên khác theo hợp đồng. Ví dụ sửa địa chỉ hóa đơn có thể cập nhật bản tóm tắt đơn hàng. Tuy nhiên, server phải định nghĩa chính xác phạm vi các tác động đó và bảo đảm tính nguyên tử/nhất quán theo ngữ nghĩa đã công bố. Nếu thay đổi đòi hỏi nhiều dịch vụ phân tán, đừng giả định một request PATCH duy nhất tạo được giao dịch ACID toàn hệ thống.

Khi một nghiệp vụ cần duyệt, gọi đối tác hoặc xử lý bất đồng bộ kéo dài, cân nhắc công bố **tài nguyên yêu cầu** với POST và `202 Accepted`, thay vì hứa rằng PATCH đồng bộ đã hoàn tất mọi bước. Ví dụ `POST /v1/orders/o_204/address-change-requests` có thể theo dõi `PENDING`, `APPROVED` hoặc `REJECTED`. Đó là quyết định mô hình hóa nghiệp vụ, không phải cú pháp HTTP bắt buộc.

## 11. Idempotency, timeout và retry PATCH

PATCH không được HTTP bảo đảm idempotent. Điều đó quan trọng khi **server đã commit thay đổi nhưng response bị mất**: client chỉ thấy timeout, không biết lần đầu đã áp dụng hay chưa.

### 11.1. Một PATCH có thể lặp mà không thêm tác động

Ví dụ Merge Patch cố định:

```json
{"theme":"dark"}
```

Trong một hệ thống đơn giản, đặt `theme` thành `dark` hai lần thường tạo cùng trạng thái mong muốn. Tuy nhiên, hiệu ứng phụ, phiên bản, audit hoặc quy tắc nghiệp vụ có thể khiến hai lần xử lý không tương đương hoàn toàn. Phải xét **hợp đồng cụ thể**, không suy ra mọi Merge Patch đều an toàn để retry.

### 11.2. Một PATCH có thể không idempotent

Ví dụ JSON Patch:

```json
[
  {"op":"add","path":"/tags/-","value":"vip"}
]
```

Mỗi lần áp dụng thành công sẽ thêm một phần tử mới vào cuối mảng, có thể gây tag `vip` trùng. Nếu phản hồi đầu bị mất và client gửi lại mà không có điều kiện hoặc chống trùng, trạng thái có thể thay đổi lần thứ hai.

Một PATCH kiểu nghiệp vụ “tăng `quantity` thêm 1” cũng không idempotent nếu media type/hợp đồng cho phép phép tăng; lưu ý JSON Merge Patch chuẩn không tự định nghĩa operation tăng số lượng như vậy.

### 11.3. Cách phục hồi khi response bị mất

Một lựa chọn là **cập nhật có điều kiện `If-Match`**: nếu lần đầu đã ghi và ETag thay đổi, retry với ETag cũ thường sẽ không áp dụng lần thứ hai. Tuy nhiên, nhận `412` **không tự chứng minh** request đầu đã thành công; tài nguyên có thể đã bị client khác thay đổi. Cần GET lại và kiểm tra trạng thái để xác định kết quả.

Với patch có tác động nghiệp vụ không thể suy từ representation hiện tại, API có thể hỗ trợ **idempotency key** cho ý định cập nhật. Đây là **hợp đồng ứng dụng cần được server triển khai**, không phải tính năng mặc định của mọi endpoint PATCH. Key phải gắn với tenant, tài nguyên, kiểu thao tác và payload có ý nghĩa; xử lý đồng thời phải tránh tạo hai kết quả.

Quy trình thực dụng:

```mermaid
flowchart TD
    A[Client lưu ý định, version và key nếu có] --> B[Gửi PATCH]
    B --> C{Có response?}
    C -- 200 hoặc 204 --> D[Đã xác nhận kết quả theo hợp đồng]
    C -- 412 --> E[GET phiên bản hiện tại và giải quyết xung đột]
    C -- 409 / validation --> F[Xử lý lỗi nghiệp vụ, không retry mù]
    C -- Không / timeout --> G[Chưa biết kết quả]
    G --> H{Có key/đường tra cứu an toàn?}
    H -- Có --> I[Tra cứu hoặc retry cùng key theo chính sách]
    H -- Không --> J[GET và đối chiếu, hoặc chuyển đối soát]
    I --> K{Có kết quả cuối?}
    K -- Có --> D
    K -- Chưa --> L[Giới hạn chờ, backoff, hỗ trợ vận hành]
```

Không retry vô hạn. Cần timeout, deadline, backoff/jitter và tôn trọng `Retry-After` nếu có. Đặc biệt, kiểm tra retry tự động tại **API gateway/service mesh**; client không retry không có nghĩa server chỉ xử lý một lần.

## 12. Quyền sửa theo trường và tránh mass assignment

Một client có token hợp lệ để sửa hồ sơ **không đồng nghĩa được ghi mọi trường** trong representation. Ví dụ:

```json
{
  "id": "c_17",
  "displayName": "An",
  "phoneNumber": "+84901111111",
  "isAdmin": false,
  "creditLimit": 10000000,
  "verifiedAt": "2026-11-26T08:00:00Z"
}
```

Nếu backend nhận mọi field từ PATCH rồi tự động map vào entity/database, client có thể gửi:

```http
PATCH /v1/customers/c_17 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
Authorization: Bearer <access_token>

{"isAdmin":true,"creditLimit":999999999}
```

Đây là lỗi **mass assignment/over-posting**: framework ghi những trường mà caller không có quyền sửa.

Một hợp đồng an toàn cần:

1. **Allowlist trường/path được ghi:** `displayName` và `phoneNumber` có thể cập nhật trong phạm vi này; `isAdmin`, `creditLimit`, `verifiedAt` chỉ do hệ thống hoặc vai trò chuyên biệt quản lý.
2. **Phân quyền theo tài nguyên và theo trường:** quyền sửa profile không tự cấp quyền sửa thông tin thanh toán của người khác.
3. **Kiểm tra JSON Pointer/operation:** JSON Patch có thể có `move`, `copy`, `remove` và path khó nhìn; mọi `from` và `path` phải được kiểm tra theo chính sách, không chỉ tìm chuỗi tên trường.
4. **Validation sau khi áp dụng logic:** kiểm tra định dạng dữ liệu, kích thước mảng, bất biến liên trường và điều kiện vòng đời.
5. **Tránh lộ dữ liệu:** lỗi không nên trả toàn bộ representation hoặc giá trị nhạy cảm chỉ để giải thích tại sao PATCH bị từ chối.

Việc **ẩn trường khỏi UI** không phải bảo vệ. Client khác hoặc request được tạo thủ công vẫn có thể gửi những trường đó. Server phải từ chối hoặc xử lý theo quy tắc rõ ràng; đối với dữ liệu an toàn quan trọng, nên **từ chối trường không cho phép** thay vì âm thầm bỏ qua và báo cập nhật thành công.

### 12.1. Không đặt bí mật trong URL hoặc log

URI có thể xuất hiện trong log, analytics, proxy hoặc history. Dùng định danh opaque trong path; không đặt token, mật khẩu hoặc dữ liệu nhạy cảm vào query string. Khi audit PATCH, có thể ghi **ai sửa trường nào, lúc nào, vì sao và kết quả ra sao**, nhưng tránh log nguyên giá trị token, số thẻ hoặc dữ liệu riêng tư không cần thiết.

## 13. Mã trạng thái và thiết kế phản hồi lỗi

Một API phải nêu chính xác điều kiện trả từng status; bảng sau là **mẫu phân loại**, không phải quy tắc chọn status duy nhất cho mọi sản phẩm.

| Status | Tình huống PATCH điển hình | Hành vi client |
|---|---|---|
| `200 OK` | Patch thành công, server trả representation cập nhật | Đọc body và validator mới nếu có. |
| `204 No Content` | Patch thành công, không gửi body | Cập nhật theo dữ liệu đã biết hoặc GET lại nếu cần. |
| `202 Accepted` | Server tiếp nhận thao tác để xử lý bất đồng bộ theo hợp đồng | Theo dõi operation; **chưa coi là cập nhật cuối cùng đã xong**. |
| `400 Bad Request` | Body JSON lỗi cú pháp hoặc cấu trúc request không hợp lệ | Sửa request. |
| `401 Unauthorized` | Thiếu hoặc sai credential | Xử lý xác thực; không tự retry vô hạn. |
| `403 Forbidden` | Caller không có quyền sửa tài nguyên/path | Không gửi lại nguyên lệnh khi quyền chưa thay đổi. |
| `404 Not Found` | Không tìm thấy tài nguyên hoặc không công bố theo chính sách | Xác minh URI/quyền, tránh suy luận vượt quá tín hiệu. |
| `405 Method Not Allowed` | Endpoint không hỗ trợ PATCH | Kiểm tra `Allow` và tài liệu API. |
| `409 Conflict` | Trạng thái hiện tại/operation xung đột với thay đổi đề nghị | GET lại, giải quyết xung đột nghiệp vụ. |
| `412 Precondition Failed` | `If-Match` hoặc precondition khác không được thỏa | Lấy validator mới, không ghi đè tự động. |
| `415 Unsupported Media Type` | `Content-Type` patch không được endpoint hỗ trợ | Chọn media type được tài liệu/`Accept-Patch` công bố. |
| `422 Unprocessable Content` | Nội dung đúng cú pháp và hiểu được nhưng không thể thực hiện theo ngữ nghĩa | Sửa giá trị/path hoặc dữ liệu nghiệp vụ. |
| `428 Precondition Required` | Endpoint yêu cầu precondition nhưng request thiếu | Gửi `If-Match` hoặc điều kiện được quy định. |
| `429 Too Many Requests` | Vượt hạn mức | Tôn trọng `Retry-After` nếu có và giới hạn retry. |
| `500` / `503` / `504` | Lỗi server, dịch vụ hoặc gateway | Kết quả ghi **có thể chưa xác định**; tra cứu trước khi retry nguy hiểm. |

Với lỗi có body, có thể dùng **Problem Details** (RFC 9457):

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-patch",
  "title": "Invalid partial update",
  "status": 422,
  "detail": "The field creditLimit cannot be modified by this operation.",
  "invalidParams": [
    {"name": "/creditLimit", "reason": "read-only"}
  ]
}
```

`invalidParams` trong ví dụ là **extension member do API tự định nghĩa**; RFC 9457 không bắt buộc một tên trường mở rộng cụ thể. Không công bố thông tin nhạy cảm hoặc trace nội bộ trong response lỗi.

Nếu `PATCH` thất bại vì operation ở giữa không hợp lệ, **không** nên trả `200` rồi ghi trong body rằng “đã sửa 2/3 trường”. Điều đó trái yêu cầu tính nguyên tử của PATCH. Nếu nghiệp vụ thực sự chấp nhận xử lý từng phần độc lập, thiết kế một batch command với ngữ nghĩa và hợp đồng kết quả riêng, thay vì gọi một PATCH trên cùng tài nguyên rồi âm thầm chấp nhận cập nhật nửa chừng.

## 14. Caching, hiệu năng và dấu vết thay đổi

### 14.1. PATCH thay đổi cache như thế nào?

Một PATCH thành công thường khiến biểu diễn đã lưu của tài nguyên đích có thể **không còn hợp lệ**. Cache tuân thủ HTTP phải xử lý vô hiệu hóa các response lưu cho URI đích khi nhận một response thành công đối với phương thức không an toàn theo quy tắc RFC 9111; các URI được liệt kê ở `Location`/`Content-Location` cũng có các quy tắc liên quan.

Không nên giả định CDN sẽ tự biết mọi tài nguyên liên quan phải được làm mới. Ví dụ PATCH một cart item có thể làm thay đổi tổng tiền trong `GET /carts/cart_44`; cache của parent cần chiến lược làm mới phù hợp. Cân nhắc ETag cho dữ liệu thay đổi, chính sách `Cache-Control` và invalidation rõ ràng.

Theo RFC 5789, **response PATCH có thể cache được** khi có thông tin freshness tường minh và `Content-Location` phù hợp với request URI, nhưng cache không được tùy ý dùng body của PATCH như thể đó là representation GET nếu không đáp ứng điều kiện. Trong nhiều API ghi dữ liệu riêng tư, `Cache-Control: no-store` là lựa chọn đơn giản hơn nếu chính sách bảo mật yêu cầu.

### 14.2. PATCH không mặc định tiết kiệm CPU

Gửi ít byte hơn PUT có thể giảm băng thông, nhưng server phải đọc trạng thái hiện tại, kiểm tra version, áp dụng patch, validate invariant, ghi dữ liệu và cập nhật cache. Với JSON Patch lớn có nhiều operation trên mảng, chi phí xử lý và kiểm tra còn có thể cao hơn một cập nhật đơn giản.

Cần giới hạn **body size, số operation, độ sâu JSON Pointer, số phần tử mảng và thời gian xử lý** theo tải mục tiêu. Không cho phép request patch rất lớn làm cạn tài nguyên hoặc gây quá tải, đặc biệt tại các endpoint được gọi thường xuyên.

### 14.3. Audit và observability

Một tác vụ cập nhật quan trọng nên có correlation/trace ID, resource ID, danh tính caller, phiên bản trước–sau, các trường đã thay đổi và kết quả validation. Audit không nhất thiết lưu toàn bộ nội dung trước/sau nếu chứa thông tin nhạy cảm; có thể ghi tóm tắt hoặc dữ liệu đã che theo chính sách.

Khi debug tình huống timeout, cần phân biệt **client không nhận response** với **server chưa commit**. Log từ gateway, service và database cùng operation ID giúp xác minh kết quả, nhất là khi client retry với idempotency key.

## 15. Tiến hóa schema và tính tương thích của PATCH

Cập nhật từng phần có một điểm nhạy hơn GET: client có thể đã mã hóa **tên field và path** vào các patch operation. Đổi cấu trúc từ `/phoneNumber` sang `/contact/phone` không chỉ thay response JSON; nó thay luôn input mà client gửi.

Những thay đổi cần quản lý:

1. **Đổi tên hoặc chuyển vị trí trường:** JSON Patch `path` và Merge Patch nested object của client cũ có thể không còn áp dụng. Cần quy tắc tương thích, alias có thời hạn hoặc phiên bản API.
2. **Bổ sung trường chỉ đọc:** client cũ không nên bị yêu cầu gửi trường mới trong PATCH nếu không liên quan; response mới có thể chứa trường mới theo chiến lược mở rộng.
3. **Đổi nghĩa null:** với Merge Patch, `null` có nghĩa xóa thành viên. Không âm thầm đổi thành “đặt giá trị null” ở phiên bản sau.
4. **Thay đổi enum, validation, bất biến:** client có thể bắt đầu nhận `409` hoặc `422` khi quy tắc nghiệp vụ được siết; cần tài liệu hóa và thử nghiệm.
5. **Thêm hỗ trợ JSON Patch:** phải công bố `Content-Type` mới, semantics, giới hạn operation và cách server phân quyền; không suy ra từ việc endpoint đã hỗ trợ Merge Patch.
6. **Đổi quyền ghi trường:** các thao tác trước đây được phép có thể bị từ chối; cần quản lý chuyển đổi và khả năng tương thích của client.

### Ví dụ mô tả endpoint trong tài liệu hợp đồng

```yaml
operation: updateCustomer
method: PATCH
path: /v1/customers/{customerId}
requestContentTypes:
  - application/merge-patch+json
writableFields:
  - displayName
  - phoneNumber
  - profile.city
  - profile.country
readonlyFields:
  - id
  - verifiedAt
  - creditLimit
requiresIfMatch: true
success:
  - 200
  - 204
errors:
  - 400
  - 401
  - 403
  - 404
  - 409
  - 412
  - 415
  - 422
  - 428
```

Đây là **mẫu YAML diễn giải ý tưởng**, không phải cú pháp OpenAPI hoàn chỉnh. Khi triển khai, dùng schema và responses chuẩn của OpenAPI hoặc công cụ hợp đồng tương ứng, kèm quy định quyền, validator và nguyên tắc retry ở mức nghiệp vụ.

## 16. Kiểm thử hợp đồng PATCH: không chỉ kiểm tra response 200

Một bộ contract test nên chạy qua endpoint công khai mà client thật sử dụng, bao gồm gateway, xác thực và lưu cache nếu có. Cần so sánh **trạng thái dữ liệu sau request**, không chỉ status HTTP.

| Kịch bản | Kỳ vọng |
|---|---|
| Merge Patch chỉ gửi `displayName` | Những field còn lại được giữ nguyên. |
| Merge Patch gửi field nested thiếu một member | Member không gửi giữ nguyên; member gửi được cập nhật theo RFC 7396. |
| Merge Patch gửi `null` | Thành viên tương ứng bị loại bỏ hoặc request bị từ chối nếu schema không cho phép. |
| Merge Patch thay một mảng | Mảng cũ bị thay theo hợp đồng; không tự diễn giải là append. |
| JSON Patch `replace` path hợp lệ | Đúng path được cập nhật, các field khác giữ nguyên. |
| JSON Patch `remove` path không tồn tại | Thất bại, không có thay đổi một phần. |
| JSON Patch operation đầu hợp lệ, operation thứ hai lỗi | Không có trạng thái “operation đầu đã commit”. |
| JSON Patch dùng `test` không khớp | Toàn bộ patch thất bại, không ghi thay đổi. |
| JSON Patch thêm vào `/tags/-` rồi gửi lại | Quan sát rủi ro trùng; bảo đảm cách xử lý theo idempotency contract. |
| `If-Match` khớp | Cập nhật thành công, validator mới được công bố nếu hỗ trợ. |
| `If-Match` cũ hoặc sai | `412`, dữ liệu không bị ghi đè. |
| Không có `If-Match` khi bắt buộc | `428` hoặc phản hồi theo hợp đồng, không âm thầm ghi. |
| PATCH vào tài nguyên người khác | `403`/`404` theo chính sách, không thay đổi dữ liệu trái quyền. |
| Cố PATCH field `isAdmin` hoặc `creditLimit` | Bị từ chối; không phát sinh mass assignment. |
| `Content-Type` không được hỗ trợ | `415`, không xử lý body như định dạng khác. |
| Hai PATCH đồng thời trên cùng tài nguyên | Quy tắc ETag/transaction bảo vệ tránh lost update. |
| Timeout sau commit rồi retry cùng ý định | Không tạo tác động mới ngoài bảo đảm idempotency đã công bố; có thể tra cứu kết quả. |
| Dữ liệu ở parent/subresource liên quan | Invariant, summary và cache đồng bộ theo mức cam kết. |
| Payload quá lớn hoặc path không hợp lệ | Được từ chối an toàn, không rò thông tin và không có cập nhật một phần. |

### Thử nhanh trên môi trường test với curl

Đọc tài nguyên và ETag:

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/customers/c_17'
```

Sau khi có ETag hợp lệ, gửi Merge Patch:

```bash
curl -i --max-time 10 \
  -X PATCH \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Content-Type: application/merge-patch+json' \
  -H 'If-Match: "customer-c_17-v8"' \
  --data '{"displayName":"An Nguyễn"}' \
  'https://api.example.test/v1/customers/c_17'
```

Miền `example.test` chỉ dùng minh họa, không phải dịch vụ hoạt động. Không đặt credential thật trong shell history hoặc log; dùng cơ chế secret của môi trường thử nghiệm. Trong môi trường test, có thể đưa ETag stale để kiểm tra `412` và thử hai request đồng thời để xác nhận server không ghi sai.

## 17. Bài tập tình huống: sửa giỏ hàng và địa chỉ nhận hàng

Một ứng dụng đặt hàng dùng API sau:

```text
GET   /v1/carts/cart_44
PATCH /v1/carts/cart_44
GET   /v1/carts/cart_44/items/li_02
PATCH /v1/carts/cart_44/items/li_02
```

Server lưu giỏ hàng:

```json
{
  "id": "cart_44",
  "status": "OPEN",
  "deliveryAddress": {
    "city": "Hà Nội",
    "country": "VN"
  },
  "items": [
    {"id":"li_01","quantity":1},
    {"id":"li_02","quantity":2}
  ],
  "totalAmount": 350000
}
```

**Quy tắc nghiệp vụ:** Người mua được đổi địa chỉ giao hàng và số lượng dòng khi giỏ còn `OPEN`; tổng số lượng không vượt quá 10. `totalAmount` do server tính. Hai thiết bị có thể chỉnh cùng lúc.

**Câu hỏi:**

1. Với JSON Merge Patch, body nào chỉ đổi `deliveryAddress.city` sang “Hải Phòng” mà giữ `country`? Nếu gửi `{"deliveryAddress":null}` sẽ xảy ra gì?
2. Với JSON Patch, làm sao đổi `quantity` của dòng thứ hai nếu client cập nhật cả mảng `items`? Có rủi ro gì nếu thứ tự mảng đã thay đổi?
3. Khi nào nên gọi `PATCH /v1/carts/cart_44/items/li_02` thay vì patch array `items` trên tài nguyên cha?
4. Vì sao không nên cho client gửi `{"totalAmount":1000}` để đổi giá giỏ?
5. Nếu thiết bị A gửi PATCH với `If-Match: "cart-v5"` và thiết bị B đã nâng version thành `v6`, API nên trả gì?
6. Nếu client nhận timeout sau khi JSON Patch thêm tag `"gift"` vào `/tags/-`, có thể gửi lại y hệt vô điều kiện không?
7. Nếu PATCH dòng `li_02` vẫn thỏa ETag của dòng nhưng tổng số lượng toàn giỏ vượt 10, server phải quyết định ra sao?

**Gợi ý giải quyết:**

- **(1)** Gửi `{"deliveryAddress":{"city":"Hải Phòng"}}`; theo Merge Patch, `country` giữ nguyên. Gửi `{"deliveryAddress":null}` có nghĩa xóa toàn thuộc tính (hoặc bị từ chối bởi schema/ràng buộc).
- **(2)** Nếu JSON Patch trên cart, ví dụ `{"op":"replace","path":"/items/1/quantity","value":3}` có thể đúng với biểu diễn đã quan sát, nhưng path mảng dựa vào **chỉ số**, dễ tác động nhầm phần tử khi thứ tự thay đổi. `If-Match` và kiểm tra `id` hoặc subresource riêng giúp tránh lỗi.
- **(3)** Khi `li_02` có danh tính, vòng đời và thao tác riêng, URI của dòng có thể rõ và giảm phụ thuộc vào thứ tự mảng. Server vẫn phải bảo vệ các bất biến của giỏ cha.
- **(4)** `totalAmount` được tính từ giá, số lượng, chiết khấu và thuế; sửa trực tiếp có thể phá tính toàn vẹn nghiệp vụ. Server chỉ công bố nó như thuộc tính dẫn xuất/không cho sửa qua PATCH.
- **(5)** `412 Precondition Failed` khi `If-Match` không còn khớp; nếu API bắt buộc điều kiện mà client thiếu thì `428` có thể phù hợp.
- **(6)** Không nên: thao tác add vào cuối mảng có thể tạo tag trùng. Cần đọc trạng thái hiện tại, dùng condition hoặc cơ chế chống trùng theo hợp đồng.
- **(7)** Phải từ chối thao tác hoặc chọn xử lý hợp lệ theo chính sách, đảm bảo bất biến ở cấp giỏ. Kiểm tra ETag của dòng không đủ để cho phép vi phạm giới hạn tổng số lượng.

**Bài tập mở rộng:** Viết ma trận quyền cập nhật cho các path `/deliveryAddress/city`, `/status`, `/totalAmount`, `/items/0/quantity`; sau đó đề xuất ba phép thử đảm bảo tính nguyên tử, chống race condition và chống mass assignment.

## 18. Kết luận

**PATCH yêu cầu áp dụng một tài liệu mô tả thay đổi lên tài nguyên; nó không định nghĩa một cơ chế hợp nhất JSON duy nhất.** JSON Merge Patch phù hợp với thay đổi các trường object đơn giản nhưng `null` có nghĩa xóa và mảng được thay trọn. JSON Patch mô tả operation cụ thể trên JSON Pointer, gồm `add`, `remove`, `replace`, `move`, `copy`, `test`; các operation phải được áp dụng nguyên tử.

Một hợp đồng PATCH đáng tin cậy phải nói rõ media type, field/path được ghi, ý nghĩa null/mảng, validation, phân quyền, precondition như `If-Match`, status và cách phục hồi khi mất response. Đừng coi việc dùng PATCH tự động giải quyết cập nhật đồng thời, quyền thay đổi hoặc retry. Những bảo đảm này cần được thiết kế và kiểm thử ở cả tầng HTTP lẫn nghiệp vụ.

**Tài liệu tham khảo:** [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789) (ngữ nghĩa PATCH, tính nguyên tử, Accept-Patch); [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) (các operation); [RFC 6901 — JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901) (cú pháp path); [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) (thiếu/null/mảng); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (method, status, precondition); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (mô tả hợp đồng).
