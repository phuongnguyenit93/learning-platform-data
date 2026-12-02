# 200 OK, 201 Created và 204 No Content: các dạng hoàn tất thành công

Khi client gửi một HTTP request, mã trạng thái trong HTTP response cho biết **kết quả của request theo ngữ nghĩa HTTP**. Trong nhóm thành công `2xx`, ba mã thường gặp nhất là **`200 OK`**, **`201 Created`** và **`204 No Content`**. Cả ba đều biểu thị thành công, nhưng chúng trả lời **ba câu hỏi khác nhau**:

- **`200 OK`:** Server đã thực hiện request thành công; kết quả có thể được mô tả trong **response body**, tùy HTTP method.
- **`201 Created`:** Request thành công và **đã tạo ít nhất một tài nguyên mới**; client thường cần biết địa chỉ tài nguyên đó.
- **`204 No Content`:** Request thành công nhưng server **không gửi response body**; client có thể đọc các response headers, nếu có.

Chọn đúng mã giúp client hiểu cần **đọc dữ liệu, lưu địa chỉ tài nguyên mới, hay kết thúc mà không parse body**. Đây là một phần của hành trình HTTP request–response: cần đặt status code bên cạnh **URL, method, headers, body, phiên bản giao thức, cache và tình trạng kết nối** để hiểu chính xác chuyện gì đã xảy ra.

## 1. Nhận diện ba kết quả thành công

| Mã trạng thái | Ý nghĩa trọng tâm | Có tạo tài nguyên mới? | Có được gửi response body? | Trường hợp điển hình |
|---|---|---|---|---|
| **`200 OK`** | Request được xử lý thành công theo method | Không nhất thiết | **Có thể có**; `HEAD` là ngoại lệ không trả body | `GET` lấy JSON, `PUT` cập nhật và trả đối tượng mới |
| **`201 Created`** | Đã tạo một hoặc nhiều tài nguyên | **Có** | **Có thể có**, không bắt buộc | `POST` tạo đơn hàng, `PUT` tạo mới tại URL chỉ định |
| **`204 No Content`** | Request đã hoàn tất và không cần gửi nội dung | Không phải tín hiệu chuyên dùng để báo tạo mới | **Không** | `DELETE` thành công, `PUT` cập nhật không trả dữ liệu |

> **Quy tắc quan trọng:** Đừng chọn status chỉ dựa vào việc body có rỗng hay không. `201` mang ý nghĩa **tạo mới** ngay cả khi không có body; `204` mang ý nghĩa **hoàn tất và không có nội dung**; `200` mô tả thành công tổng quát theo method.

### Vị trí status code trong thông điệp

Trong HTTP/1.1, server gửi status line, headers, dòng trống rồi đến body (nếu loại response đó cho phép):

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store

{"id":42,"name":"HTTP fundamentals"}
```

`200` là mã trạng thái; `OK` là *reason phrase* chỉ để con người đọc. Client phải dựa vào mã số, không dựa vào chuỗi `OK`. Với **HTTP/2 và HTTP/3**, trạng thái nằm trong pseudo-header `:status` (ví dụ `:status` có giá trị `200`); những giao thức này không truyền status line HTTP/1.1 dạng văn bản, nhưng **ý nghĩa của `200`, `201` và `204` vẫn giữ nguyên**.

## 2. `200 OK`: xử lý thành công và có thể có kết quả trả về

`200 OK` thường gặp khi client lấy hoặc thao tác với tài nguyên và server **đã hoàn thành request**. Tuy nhiên, nội dung thành công được hiểu theo HTTP method, không chỉ theo số `200`.

| Method | `200 OK` thường cho biết điều gì? | Nội dung response |
|---|---|---|
| `GET` | Server cung cấp biểu diễn của tài nguyên được yêu cầu | Thường có body: JSON, HTML, ảnh, văn bản... |
| `HEAD` | Giống ý nghĩa truy xuất của `GET` nhưng **không gửi response body** | Headers mô tả dữ liệu lẽ ra có thể nhận bằng `GET` |
| `POST` | Đã xử lý hành động; kết quả xử lý được trả về | Có thể là báo cáo, kết quả phép tính, trạng thái tác vụ hoàn thành |
| `PUT` | Đã tạo hoặc thay thế trạng thái tài nguyên theo request; khi **cập nhật tài nguyên tồn tại**, có thể dùng `200` để trả kết quả | Thường có biểu diễn mới nhất hoặc thông báo kết quả |
| `DELETE` | Đã xử lý việc xóa và có một biểu diễn trạng thái trả về | Có thể là thông tin kết quả xóa |

Với `PUT`, nếu request thành công **tạo mới tài nguyên ở URL đích** thì phải chọn `201 Created`; nếu thay đổi tài nguyên đã tồn tại và muốn trả representation của kết quả thì `200` là phù hợp. Với `DELETE`, cũng có thể chọn `204` nếu không cần gửi thông tin kết quả.

### Ví dụ: `GET` nhận danh sách dữ liệu

Client gửi:

```http
GET /api/products?category=books HTTP/1.1
Host: api.example.test
Accept: application/json

```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60

[
  {"id":10,"name":"HTTP Guide"},
  {"id":11,"name":"API Design"}
]
```

Ở đây, `200` khẳng định việc đọc thành công, còn `Content-Type` cho biết body là JSON. `Cache-Control` hướng dẫn cách lưu cache; với `private`, shared cache không được lưu response này, còn cache cá nhân có thể lưu theo chính sách được cho phép.

**Danh sách trống vẫn là kết quả hợp lệ:** nếu không có sản phẩm phù hợp, API thường trả `200 OK` cùng `[]`. Điều này giúp client nhận một danh sách có cấu trúc và phân biệt rõ “truy vấn thành công nhưng có 0 phần tử” với “response cố ý không có body”.

```http
HTTP/1.1 200 OK
Content-Type: application/json

[]
```

Không nên tự động trả `404 Not Found` chỉ vì danh sách kết quả rỗng: endpoint danh sách vẫn tồn tại và request đã được xử lý. Tất nhiên, `GET /api/products/999` cho một ID không tồn tại lại có thể phù hợp với `404`.

### `200` có bắt buộc có body không?

Không. Dù `200` thường mang biểu diễn kết quả, **`HEAD` với `200` tuyệt đối không có response body**. Một số response thành công có thể có nội dung dài 0 byte theo hợp đồng API. Vì thế không được kết luận “`200` luôn có JSON”.

Ví dụ:

```http
HEAD /api/products/10 HTTP/1.1
Host: api.example.test

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "product-10-v3"

```

Client nhận headers nhưng **không có body**. Nếu dùng code `response.json()` một cách vô điều kiện sau mọi `200`, chương trình có thể gặp lỗi khi body rỗng hoặc không phải JSON.

## 3. `201 Created`: thành công và đã tạo tài nguyên mới

`201 Created` thông báo rằng server đã thực hiện request và **tạo một hoặc nhiều tài nguyên mới**. Mã này xuất hiện phổ biến với `POST`; nó cũng có thể là phản hồi đúng của `PUT` khi client chỉ định URL của một tài nguyên chưa tồn tại và server tạo mới tài nguyên tại đó.

### Ví dụ: `POST` tạo đơn hàng

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"customerId":7,"items":[{"productId":10,"quantity":2}]}
```

Server tạo đơn hàng `481`:

```http
HTTP/1.1 201 Created
Location: /api/orders/481
Content-Type: application/json; charset=utf-8
ETag: "order-481-v1"
Cache-Control: no-store

{
  "id":481,
  "customerId":7,
  "status":"new",
  "totalItems":2
}
```

Phân tích từng thành phần:

1. **`201 Created`:** Có ít nhất một tài nguyên mới được tạo. Đây mới là điểm khác biệt về mặt ngữ nghĩa.
2. **`Location: /api/orders/481`:** Địa chỉ của tài nguyên chính mới tạo, có thể là URI tương đối hoặc tuyệt đối; client cần phân giải URI tương đối theo URI của request/response liên quan.
3. **`Content-Type: application/json`:** Mô tả loại dữ liệu của body được trả về. `Accept` trong request thể hiện định dạng client mong nhận.
4. **`ETag`:** Cung cấp validator cho phiên bản biểu diễn; client có thể dùng trong cập nhật có điều kiện nếu API hỗ trợ.
5. **Response body:** Có thể cung cấp biểu diễn tài nguyên hoặc thông tin mô tả trạng thái và đường dẫn thao tác tiếp theo.

Header `Location` **không bắt buộc trong mọi phản hồi `201`**, nhưng nên có khi server biết URI của tài nguyên chính mới tạo. Theo ngữ nghĩa HTTP, `Location` trong `201` xác định tài nguyên chính được tạo; nếu không có `Location`, URI đích của request được coi là URI xác định tài nguyên chính. Trong API `POST` tạo tài nguyên con như ví dụ, gửi `Location` rõ ràng là thiết kế dễ dùng hơn.

### `Location` của `201` không phải là redirect

Trong phản hồi `201`, `Location` **định danh tài nguyên mới**. Client không bắt buộc tự chuyển sang đó như với các phản hồi redirect thuộc nhóm `3xx`. Client có thể dùng đường dẫn này để xem, sửa hoặc xóa tài nguyên về sau.

So sánh:

```http
HTTP/1.1 201 Created
Location: /api/orders/481

```

```http
HTTP/1.1 303 See Other
Location: /orders/481/confirmation

```

Phản hồi đầu tiên nói “đã tạo đơn hàng”; phản hồi thứ hai hướng client đến tài nguyên khác để xem kết quả bằng `GET`/`HEAD` theo ngữ nghĩa `303`. `Location` có mặt trong cả hai nhưng chức năng **khác nhau vì status code khác nhau**.

### `201` có cần JSON body không?

Không. Đây vẫn là một phản hồi hợp lệ:

```http
HTTP/1.1 201 Created
Location: /api/orders/482
Cache-Control: no-store

```

Mã `201` khẳng định đã tạo mới; body là lựa chọn thiết kế. Trong ví dụ không có body, client không nên cố parse JSON. Ngược lại, **không nên dùng `204` chỉ vì server không muốn trả JSON sau khi tạo mới**: `201` diễn đạt hành vi tạo tài nguyên chính xác hơn.

### Khi nào `PUT` trả `201` thay vì `200` hoặc `204`?

Giả sử API cho phép client chủ động chọn ID:

```http
PUT /api/settings/teams/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"notifications":true}
```

- Nếu `/api/settings/teams/42` **chưa tồn tại**, server tạo mới thành công → **`201 Created`**.
- Nếu tài nguyên **đã tồn tại** và server thay thế/cập nhật thành công, có biểu diễn kết quả trả về → **`200 OK`**.
- Nếu tài nguyên **đã tồn tại**, cập nhật thành công và không cần body → **`204 No Content`**.

Đây là trường hợp rất rõ để thấy status code phải phản ánh **kết quả thực tế** của method trên tài nguyên, không chỉ phản ánh việc request có gửi JSON hay không.

### `201 Created` khác `202 Accepted`

Đừng trả `201` ngay khi chỉ mới đưa công việc vào hàng đợi và **chưa tạo tài nguyên cần tạo**. `202 Accepted` mới là tín hiệu request **đã được chấp nhận để xử lý nhưng việc xử lý chưa hoàn tất**. Nếu việc gửi một tác vụ bất đồng bộ lại tạo ngay một **tài nguyên job** có URI riêng, API có thể dùng `201` để xác nhận tài nguyên job ấy đã được tạo; điều đó không đồng nghĩa kết quả cuối của job đã xong. Cần mô tả hợp đồng API rõ ràng.

## 4. `204 No Content`: hoàn tất, không gửi response body

`204 No Content` khẳng định server đã xử lý thành công và **không có nội dung nào được gửi trong response body**. Đây là lựa chọn gọn cho các thao tác mà client chỉ cần biết **thành công hay thất bại**.

### Ví dụ: Xóa tài nguyên thành công

```http
DELETE /api/orders/481 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

```

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

Client hiểu rằng thao tác xóa đã được thực hiện theo ý nghĩa API, không cần nhận lại JSON như `{"success":true}`. Nếu muốn trả thông tin chi tiết về thao tác xóa, server có thể chọn `200 OK` với body tương ứng; nếu mới **tiếp nhận yêu cầu xóa và sẽ xử lý sau**, `202 Accepted` có thể phù hợp.

### Ví dụ: `PUT` cập nhật và trả ETag

```http
PUT /api/profile/7 HTTP/1.1
Host: api.example.test
Content-Type: application/json
If-Match: "profile-v4"

{"displayName":"An","language":"vi"}
```

```http
HTTP/1.1 204 No Content
ETag: "profile-v5"
Cache-Control: no-store

```

Server không gửi body, nhưng **vẫn có thể gửi headers có giá trị**, chẳng hạn `ETag` mới. Client biết bản cập nhật đã thành công và có thể lưu validator mới cho yêu cầu tiếp theo. Nếu điều kiện `If-Match` không còn đúng vì tài nguyên đã thay đổi, server thường trả `412 Precondition Failed` thay vì `204`. **Lưu ý:** việc phát `ETag` sau `PUT` còn phải tuân theo các ràng buộc HTTP đối với validator, chẳng hạn không phát validator cho biểu diễn đã bị server biến đổi so với nội dung được lưu theo quy định của `PUT`.

### Quy tắc body của `204`

Một response `204` **không có response body** và kết thúc ngay sau phần headers. Theo quy tắc HTTP, server **không được gửi `Content-Length` trong response `204`**, kể cả `Content-Length: 0`. Tránh gửi cả `Transfer-Encoding` để cố tạo body cho `204`. Các ví dụ trên vì vậy cố ý không chứa `Content-Length`.

Đừng gửi:

```http
HTTP/1.1 204 No Content
Content-Type: application/json
Content-Length: 2

{}
```

Đoạn trên là **ví dụ sai**: body `{}` và `Content-Length` vi phạm cách biểu diễn response `204`. Nếu muốn gửi `{}` hoặc `{"ok":true}`, hãy dùng trạng thái cho phép body và có ngữ nghĩa phù hợp, chẳng hạn `200`.

`204` không đồng nghĩa server không có dữ liệu trong database, tài nguyên bị xóa, hay client cần reset form. Đó chỉ là tín hiệu **không có nội dung response**. Với hành vi yêu cầu client đặt lại biểu mẫu sau khi thành công, HTTP còn có `205 Reset Content` mang ý nghĩa riêng.

### `204` và `HEAD 200` đều không có body — có giống nhau không?

Không:

- **`HEAD → 200`:** Client yêu cầu **chỉ lấy metadata** của tài nguyên, không lấy body; status `200` vẫn cho biết biểu diễn mà một `GET` tương ứng có thể nhận được.
- **`PUT/DELETE → 204`:** Client thực hiện **một hành động thành công**; server chọn không gửi biểu diễn kết quả.

Điểm chung là client **không được gọi JSON parser trên response body không tồn tại**. Nhưng ý nghĩa nghiệp vụ của hai trường hợp khác nhau.

## 5. Chọn mã theo method và kết quả thực tế

### Bảng quyết định cho các API thường gặp

| Request | Server thực sự đã làm gì? | Mã phù hợp | Body/headers có ích |
|---|---|---|---|
| `GET /books/42` | Lấy thành công một cuốn sách | `200 OK` | JSON cùng `Content-Type` |
| `GET /books?author=x` | Truy vấn thành công, không có sách phù hợp | `200 OK` | `[]`, không phải lỗi |
| `HEAD /books/42` | Chỉ kiểm tra metadata | `200 OK` | Headers; không có body |
| `POST /books` | Tạo sách mới với ID do server cấp | `201 Created` | `Location: /books/43` và có thể có JSON |
| `POST /reports/summary` | Tính toán xong và trả báo cáo | `200 OK` | Body báo cáo |
| `POST /tasks` | Mới tiếp nhận công việc vào hàng đợi | `202 Accepted` | URL theo dõi/trạng thái công việc (nếu có) |
| `PUT /books/43` | Tạo mới tại chính URL được chỉ định | `201 Created` | Có thể có `Location` và representation |
| `PUT /books/43` | Thay thế bản ghi đang tồn tại, trả bản mới | `200 OK` | Biểu diễn hiện tại |
| `PUT /books/43` | Thay thế bản ghi đang tồn tại, không gửi dữ liệu | `204 No Content` | Có thể có `ETag` |
| `PATCH /books/43` | Sửa một phần thành công, không cần body | `204 No Content` | Có thể có `ETag` |
| `DELETE /books/43` | Xóa xong và không gửi kết quả | `204 No Content` | Không body |
| `DELETE /books/43` | Xóa xong, trả thông tin kết quả | `200 OK` | Body mô tả |

Các method và status code không phải phép ánh xạ một–một. Ví dụ, **không có quy tắc “`POST` thì luôn `201`”**: `POST` có thể kích hoạt một hành động không tạo tài nguyên, trả `200` với kết quả, `204` nếu xử lý thành công mà không cần body, hoặc `202` nếu chỉ nhận xử lý bất đồng bộ. Tuy nhiên, nếu bản chất kết quả là **tạo tài nguyên**, `201` mô tả chính xác hơn.

### Sơ đồ lựa chọn nhanh

```mermaid
flowchart TD
    A[Request đã được xử lý thành công] --> B{Đã tạo tài nguyên mới?}
    B -->|Có| C[201 Created]
    B -->|Không| D{Cần trả representation hoặc kết quả?}
    D -->|Có| E[200 OK]
    D -->|Không| F[204 No Content]
    C --> G[Location nếu biết URI tài nguyên chính]
    E --> H[Content-Type và body khi phù hợp]
    F --> I[Chỉ headers, tuyệt đối không có body]
```

Sơ đồ trên chỉ áp dụng cho **các thao tác đã hoàn tất thành công** đang phân biệt ba mã. Cần xét thêm method, điều kiện HTTP, xử lý bất đồng bộ (`202`), kết quả một phần (`206`) và các mã lỗi nếu chúng phù hợp với tình huống.

## 6. Headers, content negotiation và cache ảnh hưởng ra sao?

Status code cho biết **loại kết quả**; headers cung cấp metadata để client xử lý kết quả đó.

| Header | Thường liên quan đến | Ý nghĩa cần đọc |
|---|---|---|
| `Content-Type` | `200` hoặc `201` có body | Body là JSON, HTML, ảnh hay media type khác |
| `Accept` (request) | `GET`, `POST` và response có representation | Client muốn nhận loại biểu diễn nào; server có thể đàm phán nội dung |
| `Location` | Đặc biệt hữu ích với `201` | URI của tài nguyên chính vừa tạo; **không tự biến `201` thành redirect** |
| `Content-Location` | Response có biểu diễn | Xác định URI liên quan đến representation của body; **không đồng nghĩa với `Location`** |
| `ETag` | `200`, `201` và `204` khi phù hợp | Validator để nhận diện phiên bản biểu diễn, hỗ trợ cache/đồng bộ có điều kiện |
| `Cache-Control` | Bất cứ response nào theo quy tắc cache | Kiểm soát lưu trữ, độ mới và khả năng dùng lại |
| `Vary` | Response được chọn dựa trên request headers | Giúp cache phân biệt biến thể theo `Accept`, `Accept-Language`, v.v. |

### `Content-Type` của request khác `Accept` như thế nào?

`Content-Type: application/json` trong **request** nói rằng **client đang gửi JSON**. `Accept: application/json` trong **request** cho biết **client muốn nhận JSON nếu server có thể cung cấp**. `Content-Type: application/json` trong **response** nói rằng **body thực tế là JSON**. Nếu response là `204`, dù request có `Accept: application/json`, client vẫn **không có JSON body để đọc**.

Khi server có nhiều biểu diễn của một tài nguyên, `Accept` có thể ảnh hưởng cách chọn representation; `Vary: Accept` có thể cần thiết để cache lưu đúng các phiên bản. Nếu không thể cung cấp biểu diễn phù hợp, `406 Not Acceptable` là một khả năng, tùy chính sách server. Đàm phán nội dung không thay đổi quy tắc rằng `204` không gửi body.

### Phân biệt `200`, `204` với `304 Not Modified`

`304 Not Modified` thuộc nhóm **3xx**, không phải “thành công không có nội dung” theo cùng nghĩa `204`. Với `GET` có điều kiện, nếu ETag không đổi, server có thể trả `304` để client **dùng lại bản representation đã cache**. Ngược lại, `204` biểu thị hành động thành công mà **không gửi nội dung response**; nó không yêu cầu client lấy body từ cache của một response trước.

```http
GET /api/books/42 HTTP/1.1
Host: api.example.test
If-None-Match: "book-42-v6"

```

```http
HTTP/1.1 304 Not Modified
ETag: "book-42-v6"

```

Client có bản `200` đã cache thì có thể dùng lại representation theo quy tắc HTTP cache. Không thay `304` bằng `204` để biểu thị “tài nguyên không đổi”.

### Có được cache `200`, `201` và `204`?

**Không thể quyết định chỉ dựa vào mã trạng thái.** `200` và `204` là các mã có thể được cache theo cơ chế *heuristic freshness* khi không có quy định hay chỉ dẫn ngược lại, nhưng khả năng lưu và dùng lại còn phụ thuộc **HTTP method**, headers, quyền truy cập, điều kiện freshness và quy tắc cache của giao thức. `201` không tự động mang cùng tính cache mặc định; các trường hợp có thể cache phải thỏa điều kiện tương ứng.

Ví dụ, `GET` trả `200` và `Cache-Control: public, max-age=120` có thể phù hợp để cache dữ liệu công khai. Một response `204` của `DELETE` không vì thế mà trở thành response tái sử dụng được cho request sau: **response của `DELETE` không phải nội dung có thể cache**; thao tác xóa thành công còn có thể làm vô hiệu các cache liên quan. Với dữ liệu cá nhân hoặc đơn hàng, `Cache-Control: no-store` thường là lựa chọn phù hợp để hạn chế lưu trữ.

## 7. Xử lý response đúng trong JavaScript client

Trong trình duyệt, `fetch()` thường **không reject Promise chỉ vì server trả HTTP `4xx` hay `5xx`**. Hãy kiểm tra `response.ok` (đúng với dải `200`–`299`) và `response.status` trước khi quyết định đọc body.

Ví dụ cập nhật hồ sơ có thể nhận `200` (trả dữ liệu), `201` (tạo mới theo hợp đồng API) hoặc `204` (không body):

```js
async function saveProfile(profile) {
  const response = await fetch('/api/profiles/7', {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'Accept': 'application/json'
    },
    body: JSON.stringify(profile)
  });

  if (!response.ok) {
    throw new Error('HTTP error: ' + response.status);
  }

  const etag = response.headers.get('ETag');

  if (response.status === 204) {
    // 204 không có body: không gọi response.json().
    return { status: 204, resource: null, etag };
  }

  const type = response.headers.get('Content-Type') || '';
  const raw = await response.text();
  const resource = raw && type.includes('application/json')
    ? JSON.parse(raw)
    : (raw || null);

  const location = response.headers.get('Location');
  const resourceUrl = response.status === 201 && location
    ? new URL(location, response.url).href
    : null;

  return { status: response.status, resource, resourceUrl, etag };
}
```

Các điểm đáng chú ý:

1. **Kiểm tra status trước khi parse body.** `204` không có body; `201` và `200` có thể có body nhưng không phải lúc nào cũng chứa JSON.
2. **Chỉ parse JSON khi đúng hợp đồng API.** Ví dụ trên dùng `Content-Type` và kiểm tra chuỗi rỗng để tránh gọi `JSON.parse('')`. Với ứng dụng thật, cần xử lý JSON không hợp lệ theo quy ước API.
3. **Dùng `Location` khi nhận `201`.** Nếu giá trị là URI tương đối, `new URL(location, response.url)` phân giải thành URI đầy đủ trên cơ sở response URL. Trong trình duyệt, việc đọc một số headers của cross-origin response còn chịu quy định CORS: server có thể cần khai báo `Access-Control-Expose-Headers` để JavaScript đọc được `Location` hoặc `ETag`.
4. **Không kết luận `fetch()` reject là server trả `500`.** Lỗi DNS, TLS, mất kết nối, CORS hoặc request bị hủy có thể khiến không có HTTP response mà JavaScript đọc được.

Với `HEAD`, cũng tránh đọc body dù status là `200`. Với `204`, cách làm an toàn là hiển thị tín hiệu thành công cục bộ, cập nhật trạng thái client nếu đủ dữ liệu, hoặc chủ động gửi `GET` tiếp theo nếu giao diện cần lấy lại bản ghi.

### Khi response thành công bị mất trên đường truyền

Giả sử `POST /api/orders` đã tạo đơn hàng và server gửi `201 Created`, nhưng kết nối bị ngắt trước khi client nhận được status. Client **không biết chắc thao tác đã chạy hay chưa**. Gửi lại `POST` vô điều kiện có thể tạo đơn hàng thứ hai. Với thao tác có tác dụng phụ, API có thể hỗ trợ **idempotency key** để ngăn xử lý trùng; client nên dựa trên hợp đồng API và kiểm tra trạng thái thay vì giả định “không thấy `201` nghĩa là chưa tạo”.

`PUT` có ngữ nghĩa idempotent ở tầng HTTP, nên thực hiện lại cùng request hướng đến cùng trạng thái mong muốn; tuy nhiên ứng dụng vẫn cần xem các side effect và cơ chế kiểm soát cạnh tranh. Một response `204` bị mất cũng là tình huống cần xem xét trước khi thử lại.

## 8. Quan sát thực tế bằng `curl` và Developer Tools

Các URL dưới đây chỉ để minh họa; cần thay bằng API thực sự của bạn:

```bash
# Xem cả response headers và body của GET.
curl -i -H 'Accept: application/json' \
  https://api.example.test/api/products

# Tạo tài nguyên mới: kiểm tra 201, Location và body nếu có.
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -d '{"name":"HTTP Guide"}' \
  https://api.example.test/api/products

# Cập nhật tài nguyên: có thể là 200 hoặc 204 tùy API.
curl -i -X PUT \
  -H 'Content-Type: application/json' \
  -d '{"name":"HTTP Guide v2"}' \
  https://api.example.test/api/products/10

# Xóa tài nguyên: nếu 204, chỉ thấy headers, không có body.
curl -i -X DELETE \
  https://api.example.test/api/products/10
```

`curl -i` hiển thị response headers; `curl -v` cho thêm chi tiết về trao đổi request–response và kết nối. Để kiểm tra chỉ metadata của tài nguyên, dùng `curl -I URL` để gửi `HEAD` (nếu server hỗ trợ), không nhầm nó với một `GET` trả body rỗng.

Trong tab **Network** của trình duyệt, quan sát cùng lúc:

- **Request Method và Request URL:** Tài nguyên nào được truy cập, tạo, cập nhật hay xóa?
- **Status / Protocol:** `200`, `201`, `204` và phiên bản HTTP đang dùng.
- **Response Headers:** `Location`, `ETag`, `Content-Type`, `Cache-Control`, `Vary`.
- **Response / Preview:** Nếu không có body, đừng xem đó là lỗi chỉ vì phần preview trống.
- **Timing / Failed requests:** Nếu request lỗi ở tầng kết nối và không có HTTP response, không gán bừa một trong các mã `2xx`.

## 9. Các lỗi thiết kế API thường gặp

| Cách làm dễ gây nhầm | Vấn đề | Cách sửa |
|---|---|---|
| Trả `200` với body `{"error":"Permission denied"}` khi thực sự bị từ chối | Client và monitor nhìn thấy thành công dù nghiệp vụ thất bại | Dùng mã lỗi phù hợp như `401`/`403` và body giải thích nếu cần |
| `POST` tạo tài nguyên nhưng luôn trả `200` không có thông tin | Client khó biết request đã **tạo mới** và tài nguyên nằm ở đâu | Dùng `201` và gửi `Location` nếu biết URI |
| `201` được gửi khi tác vụ mới xếp hàng, chưa tạo tài nguyên nào | Client nghĩ tài nguyên đích đã được tạo | Cân nhắc `202 Accepted`; nếu tạo được tài nguyên job, mô tả rõ đó là tài nguyên nào |
| `204` kèm JSON `{"ok":true}` | Vi phạm ngữ nghĩa và cấu trúc response `204` | Bỏ body hoặc dùng `200` |
| `204` kèm `Content-Length: 0` | Không phù hợp quy định HTTP cho `204` | Không phát header `Content-Length` trong `204` |
| Client gọi `response.json()` sau mọi `2xx` | `204`/`HEAD` và response rỗng gây lỗi parse | Nhìn method, status và hợp đồng API trước khi đọc body |
| `GET` danh sách không có phần tử trả `204` nhưng client luôn mong JSON array | Làm phức tạp hợp đồng dữ liệu đầu ra | Cân nhắc `200 OK` cùng `[]` |
| Dùng `204` thay `304` khi ETag chưa đổi | Mất ý nghĩa tái sử dụng representation trong cache | Dùng `304 Not Modified` cho revalidation phù hợp |

## 10. Tình huống thực hành

**Tình huống 1 — Tạo bài viết:** Client gửi `POST /articles`; server đã ghi bài viết với ID `51` và không muốn gửi JSON. Nên trả mã nào?

**Đáp án:** `201 Created` với `Location: /articles/51`; body có thể để trống. Không cần đổi sang `204` chỉ vì không có nội dung trả về.

**Tình huống 2 — Danh sách trống:** `GET /articles?tag=unknown` xử lý thành công, có 0 bài. Chọn `200 []` hay `204`?

**Đáp án:** `200 OK` với body JSON `[]` thường hợp lý hơn cho API trả danh sách, vì giữ cấu trúc dữ liệu nhất quán.

**Tình huống 3 — Cập nhật hồ sơ:** `PUT /profiles/7` cập nhật thành công một tài nguyên đã tồn tại; server không trả JSON nhưng cung cấp `ETag` mới. Nên chọn gì?

**Đáp án:** `204 No Content` và header `ETag` khi validator hợp lệ; client không parse body. Nếu server muốn trả biểu diễn hồ sơ mới, dùng `200 OK`.

**Tình huống 4 — Xóa trong hàng đợi:** `DELETE /exports/88` được nhận, nhưng việc xóa vật lý còn đang chờ xử lý bất đồng bộ. Có nên trả `204`?

**Đáp án:** `202 Accepted` thường phản ánh chính xác hơn vì công việc mới được nhận, chưa hoàn tất. Nếu server đã thực hiện thao tác xóa theo ngữ nghĩa ứng dụng, `204` có thể phù hợp.

**Tình huống 5 — Phản hồi rỗng:** Một server trả `HTTP/1.1 204 No Content`, `Content-Type: application/json` và `Content-Length: 2`, sau đó gửi `{}`. Đúng hay sai?

**Đáp án:** Sai. `204` không được gửi body và không được chứa `Content-Length`; nếu muốn gửi `{}`, dùng một response cho phép body theo hợp đồng API, thường là `200`.

**Tình huống 6 — Không nhận `201`:** Client timeout sau khi gửi `POST /orders`. Có thể thử lại ngay vì chưa thấy phản hồi?

**Đáp án:** Không thể mặc định an toàn. Request trước có thể đã tạo đơn hàng; cần dùng cơ chế idempotency hoặc xác minh trạng thái theo cách API quy định.

## 11. Ghi nhớ nhanh

| Câu hỏi trước khi chọn status | Nếu câu trả lời là… | Mã cần cân nhắc |
|---|---|---|
| Request đã hoàn tất thành công chưa? | Có | Nhóm `2xx`, rồi xét kết quả cụ thể |
| Server có tạo tài nguyên mới không? | Có | **`201 Created`** |
| Client cần representation hoặc kết quả có body không? | Có, và không phải trường hợp tạo mới | **`200 OK`** |
| Thao tác đã hoàn tất và không cần body? | Có, không phải trường hợp nên dùng `201` | **`204 No Content`** |
| Request mới được tiếp nhận, chưa xử lý xong? | Có | **`202 Accepted`** thay vì giả định đã hoàn tất |
| Client muốn xác thực lại bản đã cache? | Tài nguyên chưa đổi và điều kiện phù hợp | **`304 Not Modified`**, không phải `204` |

Khi đọc log HTTP, hãy đi từ **method và URI → status code → response headers → body → hành vi của client**. Cách tiếp cận này giúp phân biệt “đã đọc hoặc xử lý thành công”, “đã tạo tài nguyên mới” và “đã hoàn tất nhưng không gửi nội dung” một cách nhất quán.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, `200 OK](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.1), [`201 Created](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2), [`204 No Content](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.5): định nghĩa ngữ nghĩa chính thức.
- [RFC 9110 — Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2) và [Content-Length](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.6): ý nghĩa địa chỉ tài nguyên tạo mới và quy tắc framing.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): nguyên tắc lưu cache, freshness, validation và sử dụng lại response.
- [MDN — Response: json()](https://developer.mozilla.org/en-US/docs/Web/API/Response/json): xử lý và parse body khi làm việc với Fetch API.
