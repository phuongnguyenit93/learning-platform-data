# Location và địa chỉ liên quan đến tài nguyên hoặc bước tiếp theo

Khi server trả lời một HTTP request, đôi khi client chưa nên dừng ở status code và body. Phản hồi có thể cung cấp **địa chỉ của tài nguyên vừa tạo**, **URI đích để thực hiện một request tiếp theo** hoặc **liên kết tới trạng thái xử lý một công việc**. Header quan trọng nhất trong nhóm này là `Location`, nhưng ý nghĩa của nó **phụ thuộc vào status code** và không thể đánh đồng với mọi trường chứa URL.

Hai ví dụ có vẻ giống nhau nhưng ý nghĩa khác:

- `POST /v1/orders` nhận `201 Created` cùng `Location: /v1/orders/812`: địa chỉ này xác định **tài nguyên đơn hàng mới tạo**. Client có thể lưu URI để truy vấn, nhưng đây **không phải lệnh chuyển hướng bắt buộc**.
- `GET /old-page` nhận `308 Permanent Redirect` cùng `Location: /new-page`: đây là **địa chỉ đích cho request chuyển hướng**. Client có thể gửi request mới tới đó theo quy tắc redirect và chính sách an toàn.

Bài học nằm trong chương **Phản hồi HTTP** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Ta sẽ nối kết URL, HTTP method, status, headers, body, cache, redirect và quản lý kết nối để xác định *Location đang nói về tài nguyên nào, ai phải đi tới đó, và cần kiểm tra điều gì trước bước tiếp theo*.

## 1. Location là gì? Đọc cùng status code trước khi hành động

`Location` là **response header field** có giá trị là một **URI reference**: có thể là URI tuyệt đối hoặc tham chiếu tương đối. Ý nghĩa của tham chiếu này được xác định bởi **ngữ nghĩa status code và request**.

```http
HTTP/1.1 201 Created
Location: /v1/orders/812
Content-Type: application/json
Connection: close

{"id":812,"state":"NEW"}
```

Trong ví dụ, server đã tạo tài nguyên và chỉ ra địa chỉ của nó. Hãy phân biệt:

| Thông tin | Câu hỏi được trả lời |
|---|---|
| Request method + target URI | Client yêu cầu hành động gì, ở đâu? |
| `201 Created` | Hành động đã tạo tài nguyên thành công ở cấp HTTP |
| `Location: /v1/orders/812` | Tài nguyên chính được tạo nằm tại URI nào? |
| `Content-Type: application/json` | Body hiện tại được diễn giải theo media type nào? |
| `{"id":812,"state":"NEW"}` | Dữ liệu nghiệp vụ của tài nguyên có những giá trị gì? |

Client không cần lập tức GET `/v1/orders/812` chỉ vì có Location. Nếu body đã chứa đầy đủ dữ liệu cần thiết, client có thể dùng body đó; nếu cần đọc trạng thái mới nhất, client có thể GET theo API contract.

### 1.1. Một Location, nhiều ý nghĩa theo status

| Status response | Ý nghĩa thường gặp của `Location` | Hành động phù hợp |
|---|---|---|
| `201 Created` | Xác định **tài nguyên chính vừa tạo** | Lưu URI, truy vấn tài nguyên khi cần |
| `301 Moved Permanently` / `308 Permanent Redirect` | URI thay thế mang tính lâu dài | Cân nhắc cập nhật liên kết và thực hiện redirect theo quy tắc method |
| `302 Found` / `307 Temporary Redirect` | URI đích tạm thời | Có thể follow, nhưng không mặc định thay thế URI gốc vĩnh viễn |
| `303 See Other` | URI của **tài nguyên khác để truy xuất kết quả** | Thực hiện truy xuất kiểu GET/HEAD phù hợp; hữu ích sau POST |
| `300 Multiple Choices` | Có thể nêu lựa chọn ưu tiên nếu server cung cấp `Location` | Xử lý theo khả năng client và lựa chọn của người dùng |
| `304 Not Modified` | **Không phải** redirect dù thuộc nhóm 3xx | Dùng/cập nhật bản đã cache; không chờ Location |
| `202 Accepted` | Một số API dùng `Location` làm **quy ước riêng** cho URI giám sát tác vụ | Chỉ coi là URL trạng thái khi **API contract quy định**; không tự auto-redirect |

**Chỉ có giá trị `Location` không đủ để xác định hành động.** Ví dụ `204 No Content` là phản hồi thành công không có body; ngay cả khi thấy một header chứa URI, client không được tự suy ra server yêu cầu redirect nếu status không mang ngữ nghĩa đó.

## 2. Cú pháp Location và cách giải URI tương đối

Header Location có dạng tổng quát:

```http
Location: URI-reference
```

Một phản hồi có thể dùng **URI tuyệt đối**:

```http
HTTP/1.1 302 Found
Location: https://docs.example.test/manual/latest
Content-Length: 0

```

Hoặc một **tham chiếu tương đối**:

```http
HTTP/1.1 302 Found
Location: ../latest
Content-Length: 0

```

Client cần giải tham chiếu tương đối theo **target URI của request** để tạo URI đích. Không nên nối chuỗi tùy tiện kiểu `base + location`.

### 2.1. Những dạng tham chiếu thường gặp

Giả sử request có target URI tuyệt đối là `https://api.example.test/v1/orders/812`:

| Giá trị Location | URI sau khi giải tham chiếu |
|---|---|
| `https://api.example.test/v2/orders/812` | `https://api.example.test/v2/orders/812` |
| `/v2/orders/812` | `https://api.example.test/v2/orders/812` |
| `../orders/900` | `https://api.example.test/v1/orders/900` |
| `details` | `https://api.example.test/v1/orders/details` |
| `?view=summary` | `https://api.example.test/v1/orders/812?view=summary` |
| `//cdn.example.test/orders/812` | `https://cdn.example.test/orders/812` |

Lưu ý: tham chiếu `details` được giải tương đối từ **thư mục của path hiện tại** chứ không phải luôn nối vào cuối path. Nếu server muốn địa chỉ con của `/v1/orders/812`, nó thường phải dùng `/v1/orders/812/details` hoặc cấu trúc URI chính xác khác. **Dấu gạch chéo cuối path** có thể ảnh hưởng kết quả giải tham chiếu.

Ví dụ so sánh:

```text
Base:     https://api.example.test/v1/jobs
Location: 123
Resolved: https://api.example.test/v1/123

Base:     https://api.example.test/v1/jobs/
Location: 123
Resolved: https://api.example.test/v1/jobs/123
```

Vì vậy API nên trả path rõ ràng, ví dụ `Location: /v1/jobs/123`, khi muốn tránh nhầm lẫn. Thư viện URI chuẩn nên chịu trách nhiệm xử lý `..`, query string, dấu `/` và phần mã hóa percent-encoding.

### 2.2. Fragment trong redirect

Fragment là phần sau dấu `#`, ví dụ `#examples` trong URI trình duyệt. Fragment thông thường **không được gửi trong request target trên HTTP**; nó được user agent xử lý ở phía client.

Đối với chuyển hướng `3xx`, nếu giá trị `Location` **không có fragment**, user agent xử lý redirect theo quy tắc **kế thừa fragment của URI tham chiếu ban đầu**, nếu có.

Ví dụ:

```text
Người dùng mở: https://docs.example.test/old#examples
Server trả:    301 Moved Permanently
               Location: /new
Điều hướng:    https://docs.example.test/new#examples
```

Nếu `Location` chứa fragment mới, chẳng hạn `/new#overview`, fragment được chỉ định đó thay thế fragment cũ. Khi dùng thư viện URI thông thường để tự follow redirect, hãy lưu ý quy tắc HTTP này: thao tác `resolve()` đơn thuần không nhất thiết tự thực hiện bước kế thừa fragment của redirect.

Fragment **không phải** một cách để server gửi tham số bí mật hoặc thao tác được thực hiện trên server khi gửi request mới.

## 3. 201 Created: Location chỉ ra tài nguyên vừa được tạo

### 3.1. Ví dụ POST tạo đơn hàng

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 23

{"sku":"KB-42","qty":1}
```

Trong ví dụ, request body JSON có 23 byte ASCII. Server tạo đơn hàng và trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/812
Content-Type: application/json
Content-Location: /v1/orders/812
Cache-Control: no-store
Connection: close

{"id":812,"sku":"KB-42","qty":1,"state":"PENDING_PAYMENT"}
```

Ý nghĩa từng phần:

1. `201 Created`: server đã hoàn thành request tạo tài nguyên theo ngữ nghĩa HTTP.
2. `Location`: chỉ URI của **tài nguyên chính vừa tạo**, ở đây là đơn hàng 812.
3. `Content-Location` trùng với `Location`: trong trường hợp này, body thể hiện representation của tài nguyên vừa tạo.
4. `state: "PENDING_PAYMENT"`: đơn hàng mới đang chờ thanh toán; không được kết luận đã thanh toán.
5. `Cache-Control: no-store`: chính sách minh họa để tránh lưu trữ phản hồi nhạy cảm; không phải mọi response 201 đều bắt buộc có trường này.

`Location` ở đây là **tham chiếu để xác định tài nguyên**, không phải yêu cầu user agent tự gửi thêm GET, và **không phải** một 3xx redirect.

### 3.2. Nếu 201 không có Location thì sao?

Theo ngữ nghĩa HTTP, tài nguyên chính đã tạo được xác định bởi **Location nếu có**; nếu không nhận được Location, **target URI của request** được dùng làm địa chỉ xác định tài nguyên chính đó.

Điều này có thể phù hợp khi client tạo hoặc thay thế tài nguyên tại chính URI đích:

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 16

{"theme":"dark"}
```

Nếu tài nguyên trước đó chưa tồn tại và server tạo mới, có thể trả:

```http
HTTP/1.1 201 Created
Content-Length: 0

```

Khi không có Location, URI `/v1/profiles/42` của request là URI xác định tài nguyên chính được tạo. Ngược lại, với `POST /v1/orders` tạo một thành viên mới trong collection, trả `Location: /v1/orders/812` sẽ rõ ràng hơn cho client.

**Không tự suy ra** mã định danh mới bằng cách đọc tùy ý đoạn body hoặc gán URI ngẫu nhiên nếu API contract yêu cầu Location mà server bỏ sót. Khi response không có đủ thông tin cần thiết, client nên xử lý lỗi contract hoặc làm theo cơ chế tra cứu được API công bố.

### 3.3. 201, 200 và 202 không tương đương

| Status | Trạng thái thường diễn đạt | Vai trò của một URI liên quan |
|---|---|---|
| `201 Created` | Tài nguyên đã được tạo | `Location` xác định tài nguyên chính vừa tạo |
| `200 OK` | Request đã thành công theo ngữ nghĩa method | Body có thể cung cấp representation hoặc liên kết theo contract |
| `202 Accepted` | Server đã chấp nhận xử lý, **chưa cam kết hoàn tất** | URI giám sát tiến trình có thể nằm trong body hoặc được API quy ước |

Không dùng `201` chỉ vì server đã **đưa một việc vào hàng đợi** nếu tài nguyên được hứa tạo vẫn chưa tồn tại. Ngược lại, nếu server thực sự tạo một **tài nguyên job** ngay lập tức, contract có thể dùng `201` để diễn đạt sự tạo thành công của chính tài nguyên job, còn việc nền của job vẫn đang chạy. Cần nói rõ tài nguyên nào đã được tạo.

## 4. 3xx: Location là đích của chuyển hướng

Khi status mang ngữ nghĩa redirect, `Location` thường xác định **URI đích** để client cân nhắc gửi request tiếp theo. Phản hồi redirect vẫn là **phản hồi cuối cùng của request hiện tại**. Request đến URI mới là **một request khác**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Server tại URI cũ
    participant B as Server tại URI mới
    C->>A: GET /old-page
    A-->>C: 308 Permanent Redirect + Location: /new-page
    Note over C: Giải tham chiếu URI và kiểm tra chính sách
    C->>B: GET /new-page
    B-->>C: 200 OK + representation
```

Hai server trong sơ đồ là các bên xử lý logic; trên thực tế cả hai URI có thể nằm ở **cùng một host** và sử dụng **cùng kết nối** nếu giao thức và điều kiện cho phép. Điều quan trọng là phân biệt **hai request** với hai response có status riêng.

### 4.1. Bảng redirect và phương thức HTTP

| Mã | Tính chất | Method của request tiếp theo |
|---|---|---|
| `301 Moved Permanently` | Đích mới mang tính lâu dài | Một số user agent **có thể** chuyển `POST` sang `GET` theo tương thích lịch sử; không dùng 301 nếu bắt buộc giữ method |
| `302 Found` | Đích mới tạm thời | Một số user agent **có thể** chuyển `POST` sang `GET`; hành vi cần xét theo client |
| `303 See Other` | Truy xuất **tài nguyên khác** để xem kết quả | Thực hiện request truy xuất `GET` (hoặc `HEAD` khi phù hợp), thay vì phát lại thao tác ghi |
| `307 Temporary Redirect` | Redirect tạm thời | Khi tự động follow, **không đổi method** |
| `308 Permanent Redirect` | Redirect lâu dài | Khi tự động follow, **không đổi method** |

Nếu cần chắc chắn một request `POST` không bị tự đổi thành `GET`, hãy hiểu rõ khác biệt của `307`/`308` so với `301`/`302`. Với redirect giữ method, body và các điều kiện của request tiếp theo cần được xử lý an toàn; không phải mọi client có thể phát lại một request body dạng stream.

### 4.2. 303 See Other và mẫu POST/Redirect/GET

Khi client gửi một form POST tạo tác vụ hoặc ghi dữ liệu, server có thể trả `303 See Other` để hướng client đến **một URI truy xuất kết quả**:

```http
POST /checkout HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded
Content-Length: 11

orderId=812
```

```http
HTTP/1.1 303 See Other
Location: /orders/812/receipt
Content-Length: 0

```

Client sau đó truy xuất kết quả:

```http
GET /orders/812/receipt HTTP/1.1
Host: shop.example.test

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Thông tin đơn hàng 812</body></html>
```

Ý nghĩa:

- POST đầu tiên đã có **final response `303`**.
- `Location` chỉ **tài nguyên để xem kết quả**; không nhất thiết là URI của tài nguyên chính được tạo theo nghĩa của `201`.
- Client thực hiện một **request truy xuất mới**, thường là GET, để hiển thị trang kết quả.
- Mẫu này thường được gọi là **POST/Redirect/GET (PRG)**; nó giúp trình duyệt không mặc nhiên phát lại POST chỉ vì người dùng refresh trang kết quả.

PRG **không** thay thế cơ chế chống thao tác trùng khi mạng timeout hoặc khi client chủ động gửi POST nhiều lần. Các thao tác ghi nhạy cảm vẫn nên có logic idempotency/deduplication thích hợp.

### 4.3. 300 Multiple Choices và 304 Not Modified

`300 Multiple Choices` cho biết có nhiều lựa chọn representation hoặc tài nguyên; server có thể cung cấp danh sách lựa chọn và có thể nêu URI ưu tiên bằng `Location`. Không nên giả định mọi client đều tự chọn một phương án.

`304 Not Modified` thuộc nhóm `3xx` nhưng **không phải chuyển hướng theo Location**. Nó dùng trong conditional GET/HEAD: cache có thể dùng lại bản đã lưu và cập nhật metadata. Nếu thấy `304`, hãy đọc `ETag`, `Cache-Control`, `Vary` và ngữ cảnh cache, **không đợi `Location`**.

Khi server không cung cấp Location trong một response redirect thông thường, client có thể không biết đích cần tới. Đừng tự dựng URI theo reason phrase, text body hay giả định tên folder; xử lý theo status và contract.

## 5. 202 Accepted: địa chỉ theo dõi là quy ước của API, không phải redirect tự động

Trong xử lý bất đồng bộ, server thường không thể gửi ngay kết quả cuối của công việc. Client tạo yêu cầu xuất báo cáo:

```http
POST /v1/exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 16

{"format":"csv"}
```

Response minh họa:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store
Location: /v1/export-jobs/job-91
Connection: close

{
  "jobId": "job-91",
  "state": "QUEUED",
  "statusUrl": "/v1/export-jobs/job-91"
}
```

Đây là **một quy ước cụ thể của API minh họa**: tài liệu API định nghĩa `Location` và `statusUrl` là địa chỉ để client truy vấn trạng thái job. **HTTP không quy định chung rằng mọi `202` có Location đều là redirect hoặc đều mang URI theo dõi.** Client không nên tự động chuyển hướng do thấy Location trên `202`.

Theo contract này, client có thể:

1. Ghi lại URI trạng thái đã được chuẩn hóa từ giá trị tương đối.
2. Đợi khoảng thời gian hợp lý hoặc tuân thủ hướng dẫn polling/webhook của API.
3. Gửi `GET /v1/export-jobs/job-91` để đọc trạng thái.
4. Chỉ tải kết quả khi trạng thái job và response thực tế cho thấy dữ liệu đã sẵn sàng.

Ví dụ khi kiểm tra:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{"jobId":"job-91","state":"RUNNING"}
```

Sau đó:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "jobId": "job-91",
  "state": "SUCCEEDED",
  "resultUrl": "/v1/exports/result-91.csv"
}
```

`200 OK` khi GET trạng thái chỉ chứng minh **đọc được trạng thái job**. Trạng thái `SUCCEEDED` và `resultUrl` mới cho phép client biết bước tiếp theo theo API contract. Nếu `state: "FAILED"`, việc đọc trạng thái vẫn có thể trả `200`; bản thân công việc đã thất bại.

### 5.1. 202 không bắt buộc có Location

API có thể dùng:

- Một trường trong JSON như `statusUrl` hoặc `links.status.href`.
- Một header `Link` với quan hệ liên kết được API thống nhất.
- Webhook hoặc cơ chế sự kiện thay vì client polling.
- Một URI job đã biết từ request trước đó.

Các phương thức này có tính **hợp đồng ứng dụng** khác nhau. Chỉ sử dụng URI theo cách contract quy định; không gán nghĩa “tài nguyên vừa tạo” của `201` hay “đích redirect” của `3xx` cho chúng.

### 5.2. Polling, Retry-After và trạng thái thật

Nếu server yêu cầu hạn chế tần suất kiểm tra, API có thể công bố quy tắc polling hoặc gửi hướng dẫn thời điểm thử lại phù hợp. `Retry-After`, khi được sử dụng, thể hiện một **khoảng chờ hoặc thời điểm**; nó không phải địa chỉ. Một response `429 Too Many Requests` hoặc `503 Service Unavailable` cũng có thể cung cấp `Retry-After`.

Client nên tránh polling quá dày, có timeout tổng, giới hạn retry và dừng khi trạng thái job đạt cuối cùng như `SUCCEEDED`/`FAILED`/`CANCELLED` theo contract.

## 6. Location khác Content-Location, Link và URL trong body

Cùng là URI nhưng mỗi trường có vai trò khác:

| Nơi xuất hiện | Vai trò điển hình | Có tự gây redirect không? |
|---|---|---|
| `Location` trên `201` | Xác định tài nguyên chính được tạo | **Không** |
| `Location` trên các mã `3xx` redirect thích hợp | URI đích cho request chuyển hướng | **Có thể**, tùy status và client |
| `Content-Location` | URI liên quan đến **representation của response hiện tại** | **Không** |
| `Link` | Mô tả quan hệ giữa tài nguyên hiện tại và một URI khác | **Không**, trừ khi ứng dụng tự xử lý quan hệ đó |
| `statusUrl`, `nextUrl`, `links.next.href` trong JSON | Ý nghĩa do API contract quy định | **Không tự động** |
| `type` / `instance` trong Problem Details | URI loại vấn đề / trường hợp lỗi cụ thể | **Không** |

### 6.1. Content-Location mô tả biểu diễn, không phải lệnh đi tiếp

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Location: /docs/guide?lang=vi
Vary: Accept-Language
Connection: close

<html><body>Tài liệu hướng dẫn</body></html>
```

`Content-Location` ở đây cho biết URI gắn với representation được truyền. Dù có một URI khác trong header, status vẫn là `200 OK`: **client không bị yêu cầu redirect**. Không nên dùng `Content-Location` thay `Location` trong phản hồi `303`, và không dùng `Location` thay `Content-Location` để mô tả biến thể nội dung.

Nếu ở response `201`, `Content-Location` trùng `Location` thì body có thể được hiểu là representation của tài nguyên vừa được tạo theo ngữ nghĩa HTTP. Nếu hai URI khác nhau, cần đọc ngữ nghĩa biểu diễn theo contract thay vì giả định body luôn là toàn bộ tài nguyên mới.

### 6.2. Link biểu diễn quan hệ “bước tiếp theo”

Ví dụ một trang kết quả có liên kết đến trang sau:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/products?page=3>; rel="next"
Cache-Control: private, max-age=30
Connection: close

{"items":[{"id":42}],"page":2}
```

`Link` mang **quan hệ** `rel="next"`, diễn đạt tài nguyên tiếp theo trong chuỗi phân trang. Nó không có nghĩa request GET hiện tại bị redirect. API cũng có thể đưa liên kết này vào JSON, ví dụ `{"links":{"next":"/v1/products?page=3"}}`; tên trường/quan hệ cần được tài liệu hóa.

Một số quan hệ liên kết khác có thể chỉ tài nguyên thay thế, canonical hoặc tài liệu liên quan. Mục đích của `Link` là mô tả quan hệ; không có quy tắc chung rằng cứ thấy một đường dẫn trong response thì user agent phải tự điều hướng.

### 6.3. Địa chỉ trong thông báo lỗi

Body kiểu `application/problem+json` có thể dùng `type` để chỉ một loại lỗi và `instance` để xác định một lần xảy ra vấn đề:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "instance": "/problems/occurrences/e-281"
}
```

Những URI đó **không phải redirect targets**. Tương tự, `WWW-Authenticate` trong `401` mô tả thử thách xác thực; `Retry-After` trong `429` nói thời gian chờ. Đừng tự gán nghĩa “bước tiếp theo là GET URL” cho mọi URI hoặc header.

## 7. Redirect và phương thức: đừng phát lại tác vụ ghi bất cẩn

Xét một request có tác dụng phụ:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 17

{"amount":100000}
```

Nếu response là `307 Temporary Redirect` tới `/v1/payments/new-endpoint`, user agent tự follow **không được đổi POST thành GET**. Điều đó có thể yêu cầu gửi lại body và thực hiện thao tác ở URI đích. Không nên tự tái gửi body có chứa token, thông tin thanh toán hoặc dữ liệu nhạy cảm đến một host khác mà không kiểm tra.

Ngược lại, `303 See Other` thường hướng tới **GET một tài nguyên kết quả**, tránh phát lại POST khi điều hướng. Nhưng ngay cả với 303, POST ban đầu vẫn có thể đã thực hiện thay đổi; không suy ra thao tác an toàn để tự gửi lại khi timeout.

Quy trình quyết định:

```mermaid
flowchart TD
    A["Nhận HTTP response"] --> B{"Có status redirect phù hợp?"}
    B -- "Không" --> X["Xử lý theo status và API contract"]
    B -- "Có" --> C{"Có Location hợp lệ?"}
    C -- "Không" --> Y["Không thể tự suy ra đích"]
    C -- "Có" --> D["Giải URI relative với request URI"]
    D --> E["Kiểm tra scheme, origin và chính sách an toàn"]
    E --> F{"Cho phép follow?"}
    F -- "Không" --> Z["Dừng và báo lý do"]
    F -- "Có" --> G["Áp dụng quy tắc method của mã 3xx"]
    G --> H["Gửi request mới; theo dõi số hop"]
```

Đừng nhầm `Location` với một đảm bảo rằng đích an toàn, khả dụng hoặc có body đúng `Content-Type`. Request mới phải được đánh giá từ đầu theo status và headers mới.

## 8. Bảo mật khi dùng địa chỉ từ Location

URI trong response là **dữ liệu từ phía bên kia kết nối**. Khi ứng dụng tự động truy cập Location, cần kiểm tra ít nhất:

1. **Scheme:** chỉ cho phép những scheme client thực sự hỗ trợ, thường là `https` cho API ngoài mạng; không tự chuyển sang `file:`, `javascript:` hoặc giao thức khác.
2. **Origin/host:** với API chỉ cho phép nội bộ, kiểm soát scheme, hostname, cổng và đích cuối; không chỉ so chuỗi tiền tố URL.
3. **Thông tin xác thực:** không tự chuyển tiếp `Authorization`, cookie hoặc token bí mật sang một origin không tin cậy. Cơ chế cookie của trình duyệt và header do ứng dụng tự thêm có quy tắc khác nhau.
4. **Hạ cấp HTTPS:** kiểm soát redirect từ `https` sang `http` để tránh truyền dữ liệu nhạy cảm qua kết nối không mã hóa.
5. **Redirect loop và số hop:** đặt giới hạn để tránh `/a → /b → /a`, timeout hoặc làm cạn tài nguyên.
6. **Địa chỉ do người dùng cung cấp:** không tạo open redirect bằng cách phản chiếu tham số `next=...` tùy ý; kiểm soát đích và mã hóa/trình bày đầu vào phù hợp.
7. **Backend tự gọi URL:** nếu backend follow một Location từ nguồn không tin cậy, phải phòng ngừa **SSRF**, bao gồm đích mạng nội bộ và thay đổi DNS/redirect qua nhiều hop.

Ví dụ về open redirect cần tránh:

```text
GET /login?next=https://attacker.example.test/collect
302 Found
Location: https://attacker.example.test/collect
```

Nếu server cho phép người dùng điều khiển hoàn toàn đích redirect, người dùng khác có thể bị dẫn đến website không tin cậy dưới vỏ bọc domain hợp pháp. Cách sửa là whitelist đích hợp lệ hoặc chỉ nhận các path tương đối nội bộ đã được kiểm tra và chuẩn hóa.

**Lưu ý:** response `201` với Location cũng cần kiểm tra khi client định sử dụng URI đó. Nó không phải lệnh redirect tự động, nhưng vẫn là một địa chỉ có thể khiến ứng dụng truy cập một đích ngoài ý muốn nếu dùng không kiểm soát.

## 9. Cache, content negotiation và Location

### 9.1. Permanent và temporary redirect

Một `301` hoặc `308` thể hiện ý định chuyển hướng lâu dài; user agent/cache **có thể lưu và tái sử dụng** thông tin redirect theo quy tắc HTTP caching. Một `302` hoặc `307` chỉ hướng dẫn tạm thời, không nên tự chuyển thành mapping vĩnh viễn; khả năng cache còn phụ thuộc các chỉ dẫn cache cụ thể.

Nếu hệ thống đổi đường dẫn API, cần cân nhắc tác động đến client cũ, method `POST`, search engine và cache. Thay vì đổi reason phrase, hãy chọn mã 3xx phù hợp và đặt Location đúng.

### 9.2. Redirect không thay thế thương lượng nội dung

Giả sử client gửi `Accept: application/json` nhưng server trả:

```http
HTTP/1.1 302 Found
Location: /v2/products/42
Content-Length: 0

```

Client có thể follow đến URI mới, nhưng response của request mới **vẫn phải được kiểm tra**: có thể trả `200 application/json`, `406 Not Acceptable` hoặc `401 Unauthorized`. Không nên giả định Location tự đảm bảo định dạng, ngôn ngữ hay quyền truy cập.

Với một tài nguyên có nhiều biến thể, header `Vary` và các validator như `ETag` có thể ảnh hưởng cache và lựa chọn representation. `304 Not Modified` liên quan xác thực biểu diễn đã lưu; không phải một “địa chỉ đi tiếp” dù nó cũng thuộc họ `3xx`.

### 9.3. Đường dẫn tạo mới và phiên bản API

Một API có thể trả `Location: /v2/orders/812` khi endpoint tạo tài nguyên nằm tại `/v1/orders`. Client nên dùng **URI mà server công bố** thay vì tự ghép `/v1/orders/` + `id`. Tuy nhiên, vẫn cần kiểm tra URI theo chính sách an toàn và contract. Điều này đặc biệt quan trọng khi có reverse proxy, gateway, hostname khác nhau hoặc thay đổi phiên bản.

## 10. Thực hành quan sát bằng curl

Các lệnh sau dùng endpoint ví dụ `api.example.test`; thay bằng dịch vụ thử nghiệm do bạn kiểm soát. Không giả định các URL này hoạt động thật.

```bash
# Nhìn 201 và Location khi tạo tài nguyên.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"KB-42","qty":1}' \
  https://api.example.test/v1/orders

# Không follow: quan sát redirect status và Location thực nhận.
curl --http1.1 -i https://api.example.test/old-page

# Follow redirect và xem request/response ở từng hop.
curl --http1.1 -v -L https://api.example.test/old-page

# Quan sát HEAD mà không tải representation body.
curl --http1.1 -I https://api.example.test/old-page

# Gửi POST thử nghiệm đến endpoint có thể dùng mẫu POST/Redirect/GET.
curl --http1.1 -i \
  --data 'orderId=812' \
  https://api.example.test/checkout
```

**Cách đọc kết quả:**

- `-i` hiển thị response headers, giúp nhìn thấy status và Location. Nó **không tự động follow redirect**.
- `-L` yêu cầu curl theo redirect; log `-v` có thể có **nhiều request và response**. `200` cuối cùng có thể là response của URL mới, không phải status của request ban đầu.
- `-I` thực sự gửi method `HEAD`, nên không tương đương GET với body bị bỏ đi.
- Với `POST` và redirect, curl có các quy tắc thay đổi hoặc giữ method tùy mã 3xx và tùy chọn; không tự dùng `-X POST -L` như một cách follow redirect an toàn khi chưa hiểu tác động.
- Không chia sẻ `-v` log nguyên bản nếu có `Authorization`, `Cookie` hay token nhạy cảm.

## 11. Java 11+: lấy Location và giải tham chiếu chuẩn

Ví dụ `java.net.http.HttpClient` này **tắt auto redirect**, để ứng dụng phân biệt `201` với các response 3xx và xem Location của phản hồi ban đầu.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Optional;

public class InspectLocation {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI requestUri = URI.create("https://api.example.test/v1/orders");
        HttpRequest request = HttpRequest.newBuilder(requestUri)
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"sku\":\"KB-42\",\"qty\":1}"))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        Optional<String> location = response.headers()
                .firstValue("Location");

        System.out.println("HTTP status: " + status);
        if (location.isEmpty()) {
            if (status == 201) {
                System.out.println("Không có Location; dùng request target URI "
                        + "để xác định tài nguyên chính theo ngữ nghĩa 201.");
            }
            return;
        }

        URI locationRef = URI.create(location.get());
        URI resolvedUri = response.request().uri().resolve(locationRef);
        System.out.println("Location resolved: " + resolvedUri);

        if (status == 201) {
            System.out.println("URI tài nguyên mới tạo; không auto-redirect.");
        } else if (status == 301 || status == 302 || status == 303
                || status == 307 || status == 308) {
            System.out.println("Đích redirect; kiểm tra origin, scheme, "
                    + "method và giới hạn hop trước khi follow.");
        } else if (status == 202) {
            System.out.println("Đọc API contract để biết Location có là "
                    + "URI trạng thái job hay không.");
        } else {
            System.out.println("Đọc ý nghĩa Location theo status/contract.");
        }
    }
}
```

Đoạn mã chỉ **quan sát và giải tham chiếu**, không tự gửi request đến URI được trả. Nếu triển khai auto redirect riêng, còn phải xử lý fragment inheritance của redirect, các mã 3xx khác, kiểm tra URL hợp lệ, origin, quyền xác thực, giới hạn hop, method và khả năng phát lại request body. `URI.create()` cũng có thể ném ngoại lệ khi header không phải URI-reference hợp lệ.

Java `HttpClient` có tùy chọn `Redirect.NORMAL` và `Redirect.ALWAYS`, nhưng không nên bật một cách máy móc cho client API có request ghi nhạy cảm. Khi tự động follow, phản hồi ứng dụng nhận được có thể là response ở URI **cuối chuỗi redirect**, khiến Location của những hop trước không còn hiển thị trực tiếp trong status cuối.

## 12. Bài tập nhận diện “địa chỉ” trong response

Xác định client nên làm gì trong từng trường hợp.

**A — Tạo tài nguyên thành công**

```http
HTTP/1.1 201 Created
Location: /v1/orders/55
Content-Length: 0

```

**B — POST được hướng tới tài nguyên kết quả**

```http
HTTP/1.1 303 See Other
Location: /orders/55/receipt
Content-Length: 0

```

**C — Giám sát xử lý bất đồng bộ**

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Connection: close

{"jobId":"j-55","statusUrl":"/jobs/j-55"}
```

**D — Representation hiện tại có URI liên quan**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /catalog?lang=vi
Link: </catalog?page=2>; rel="next"
Connection: close

{"items":[],"page":1}
```

**E — Xác nhận cache**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v5"

```

**F — Redirect tạm thời giữ method**

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api2.example.test/v1/payments
Content-Length: 0

```

**Đáp án:**

1. **A:** `Location` xác định tài nguyên chính mới tạo `/v1/orders/55`. Không cần tự redirect; có thể lưu URI hoặc GET khi contract/yêu cầu giao diện cần.
2. **B:** `303` hướng tới một resource khác để truy xuất kết quả; client thường thực hiện GET tới URI đã giải tham chiếu, không phát lại POST như cũ.
3. **C:** `202` chưa kết luận job hoàn tất. Địa chỉ `statusUrl` có ý nghĩa theo API contract; client có thể polling phù hợp hoặc dùng webhook.
4. **D:** `Content-Location` mô tả representation; `Link` chỉ trang kế tiếp. Không có redirect HTTP trong phản hồi `200` này.
5. **E:** `304` không có body mới và không yêu cầu Location; dùng lại representation cache phù hợp, cập nhật metadata.
6. **F:** `307` giữ method khi tự động follow; vì URI đích đổi host, cần kiểm tra origin và thông tin xác thực trước khi cho phép gửi lại request có tác dụng phụ.

## 13. Checklist khi dùng Location trong hệ thống thực

1. **Ghi nhận request gốc:** method, target URI, request headers, body và mục tiêu endpoint.
2. **Đọc status trước Location:** `201` mô tả tài nguyên mới; `3xx` redirect phù hợp chỉ bước đi tiếp; `202` cần contract; `304` là cache.
3. **Giải tham chiếu URI đúng:** dùng API URI chuẩn với target URI, lưu ý path có/không có dấu gạch chéo cuối, query và fragment.
4. **Không lẫn `Location` với `Content-Location`, `Link` hay trường URL trong JSON.** Mỗi loại có ngữ nghĩa khác nhau.
5. **Chọn method cho bước tiếp:** `303` thường dẫn tới GET; `307`/`308` giữ method; `301`/`302` có hành vi tương thích lịch sử với POST.
6. **Kiểm tra an toàn:** scheme, origin, auth, cookie/token, HTTPS downgrade, open redirect/SSRF và số redirect hop.
7. **Đọc phản hồi mới độc lập:** status, `Content-Type`, body, cache và lỗi truyền tải của request kế tiếp có thể khác hoàn toàn.
8. **Phân biệt trạng thái công việc:** `201` không có nghĩa đã thanh toán; `202` không có nghĩa job xong; `200` khi hỏi job có thể chứa `state=FAILED`.
9. **Đừng coi URI là đảm bảo:** đích có thể trả `404`, `401`, `503`, redirect tiếp, hoặc thay đổi sau thời điểm ban đầu.
10. **Ghi log có ngữ cảnh nhưng không lộ bí mật:** lưu status/hop/URI đích đã kiểm soát; che token và dữ liệu nhạy cảm.

**Ghi nhớ:** `Location` trả lời câu hỏi **“URI nào liên quan đến response này?”**, nhưng **status code mới quyết định quan hệ và hành động**: `201` nói về tài nguyên đã tạo; `3xx` thích hợp chỉ đích chuyển hướng; `202` cần contract để hiểu địa chỉ theo dõi. `Content-Location`, `Link` và URL trong body có vai trò riêng. Khi bước tiếp theo có thể tạo request mới, hãy giải URI chuẩn, kiểm tra method và an toàn, rồi xử lý response mới như một trao đổi HTTP độc lập.
