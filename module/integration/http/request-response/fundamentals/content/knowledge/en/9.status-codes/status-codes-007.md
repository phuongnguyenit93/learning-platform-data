# 304 Not Modified và việc tái sử dụng biểu diễn đã lưu

Trong HTTP, client thường truy xuất cùng một tài nguyên nhiều lần: trình duyệt tải lại CSS, ứng dụng đọc cấu hình hoặc một bộ đệm trung gian (*cache*) phục vụ nhiều request tới cùng URL. Không phải lần nào server cũng cần gửi lại toàn bộ nội dung. Nếu client đã lưu một **biểu diễn** (*representation*) và có bằng chứng rằng biểu diễn đó chưa thay đổi, server có thể trả **`304 Not Modified`** để client **tái sử dụng body đã lưu**.

`304` thuộc nhóm **`3xx`**, nhưng **không phải redirect sang URL khác**. Nó là phản hồi cho một **request có điều kiện** (*conditional request*) với `GET` hoặc `HEAD`, thường dựa trên `ETag` hoặc `Last-Modified`. Để hiểu kết quả, cần đọc **URL, method, status code, request/response headers, body, phiên bản HTTP, cache và kết nối** trong cùng hành trình request–response.

> **Điểm cốt lõi:** `304 Not Modified` có nghĩa **“Biểu diễn đã lưu mà request đang xác thực vẫn dùng lại được theo điều kiện đã gửi”**. Response `304` **không chứa body của tài nguyên**. Muốn hiển thị nội dung, client/cache phải có **bản body hợp lệ từ trước**.

## 1. Phân biệt tài nguyên, biểu diễn và bản cache

Một **tài nguyên** được xác định qua URI, ví dụ `https://static.example.test/assets/app.css`. Server có thể cung cấp một hoặc nhiều **biểu diễn** cho tài nguyên ấy, chẳng hạn CSS chưa nén hoặc CSS nén `gzip`. Các request headers như `Accept-Encoding` hoặc `Accept-Language` có thể ảnh hưởng đến biểu diễn được chọn.

Khi một response thích hợp được lưu, cache thường giữ:

| Thành phần đã lưu | Ví dụ | Mục đích |
|---|---|---|
| URI và method của request | `GET /assets/app.css` | Xác định request nào có thể dùng bản đã lưu |
| Headers tham gia chọn biến thể | `Accept-Encoding: gzip` nếu response có `Vary: Accept-Encoding` | Tránh lấy nhầm biểu diễn |
| Status và response headers | `200 OK`, `Content-Type`, `Cache-Control` | Giữ ngữ nghĩa và quy tắc dùng lại |
| **Response body** | Nội dung CSS | Cung cấp dữ liệu cho client khi dùng bản cache |
| **Validator** | `ETag: "css-v7"` hoặc `Last-Modified` | Xác thực biểu diễn đã đổi hay chưa |
| Thông tin về độ mới | `Date`, `Age`, `max-age`, `Expires` | Quyết định có thể dùng ngay hay phải liên hệ server |

**Lưu biểu diễn** và **biết biểu diễn còn mới** là hai việc khác nhau. Cache có thể có đủ body nhưng không được phép dùng ngay nếu bản đã **stale** và chính sách yêu cầu xác thực lại.

### Fresh và stale không đồng nghĩa mới và cũ về mặt nội dung

- **Fresh:** Bản cache còn trong khoảng được phép sử dụng theo chính sách freshness, nên thường **không cần request mạng** để xác thực.
- **Stale:** Thời hạn freshness đã hết; nội dung **có thể vẫn y nguyên** trên server, nhưng cache cần làm theo chính sách revalidation hoặc các quy định cho phép dùng stale.
- **Not modified:** Khi client gửi điều kiện và server xác định biểu diễn phù hợp **chưa thay đổi**, response `304` có thể cập nhật metadata để cache dùng lại body.

Do đó, **bản cache stale không có nghĩa tài nguyên trên server chắc chắn đã thay đổi**.

## 2. Luồng hoàn chỉnh: lần đầu `200`, lần sau `304`

Giả sử trình duyệt truy cập một trang dùng tệp `/assets/app.css`. Server cung cấp ETag và thời gian cache.

### Bước 1 — Tải biểu diễn và lưu cùng validator

Client gửi:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
Accept: text/css

```

Server trả:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=60
ETag: "css-v7"

body { margin: 0; }
```

Trong ví dụ, body chính là CSS; `ETag: "css-v7"` là nhãn phiên bản do server quản lý. `Cache-Control: public, max-age=60` cho phép các cache thích hợp xem response còn fresh trong khoảng tối đa 60 giây theo tính toán freshness của HTTP. Đây là ví dụ tài nguyên công khai; dữ liệu cá nhân cần chính sách riêng.

### Bước 2 — Trong thời gian fresh, dùng cache ngay

Nếu cache còn fresh và các điều kiện dùng lại đều thỏa mãn, trình duyệt có thể lấy CSS từ cache mà **không gửi `GET` đến server**. Lúc này **không có response `304` mới**. Ứng dụng vẫn nhìn thấy nội dung CSS vì body đã lưu vẫn có sẵn.

### Bước 3 — Khi cần xác thực lại, gửi conditional GET

Khi bản cache đã stale, hoặc chính sách buộc xác thực, client có thể gửi request **đến cùng tài nguyên** với validator trước đó:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
If-None-Match: "css-v7"

```

`If-None-Match` nói rằng client đã có biểu diễn gắn với validator được nêu và muốn biết biểu diễn hiện tại có khác không. Server đối chiếu validator với **biểu diễn hiện được chọn** theo ngữ nghĩa điều kiện HTTP.

### Bước 4A — Không đổi: server trả `304`

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "css-v7"
Cache-Control: public, max-age=60

```

**Không có CSS body** sau phần headers của response `304`. Client/cache **dùng lại body** `body { margin: 0; }` từ response `200` đã lưu, đồng thời cập nhật các trường metadata của cache theo quy tắc HTTP.

### Bước 4B — Đã đổi: server trả biểu diễn mới

Nếu CSS đã thay đổi, server có thể trả response `200 OK` cùng body và ETag mới:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:02:00 GMT
Content-Type: text/css; charset=utf-8
Cache-Control: public, max-age=60
ETag: "css-v8"

body { margin: 8px; }
```

Cache lúc này lưu biểu diễn mới phù hợp thay vì tiếp tục sử dụng body của phiên bản `v7`.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant C as Client / HTTP cache
    participant S as Origin server
    C->>S: GET /assets/app.css
    S-->>C: 200 OK + ETag "css-v7" + CSS body
    Note over C: Lưu body, ETag và metadata cache
    Note over C: Khi fresh: dùng bản lưu, không gửi request
    C->>S: GET /assets/app.css + If-None-Match "css-v7"
    alt Biểu diễn không thay đổi
        S-->>C: 304 Not Modified + metadata, không body
        Note over C: Tái sử dụng CSS body cũ
    else Biểu diễn đã thay đổi
        S-->>C: 200 OK + ETag mới + CSS body mới
        Note over C: Lưu body mới
    end
```

Lưu ý sơ đồ mô tả cache và server origin đơn giản. Trong thực tế có thể có **browser cache, CDN và reverse proxy**; việc tái sử dụng hoặc xác thực lại diễn ra tại các tầng khác nhau, nên không phải request nào cũng chạm tới origin.

## 3. `ETag` và `If-None-Match`: kiểm tra theo phiên bản

**ETag** (*entity tag*) là validator do server tạo cho một biểu diễn. Nó thường thay đổi khi biểu diễn thay đổi, nhưng **không có yêu cầu ETag phải là hash của nội dung**. Client nên xem giá trị ETag là chuỗi **opaque**, không tự giải mã để suy ra ngày sửa, ID hoặc nội dung.

Ví dụ một server có thể trả:

```http
ETag: "article-42-rev9"
```

Một request sau:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.test
If-None-Match: "article-42-rev9"

```

Nếu điều kiện `If-None-Match` **không đạt** vì tag được gửi trùng với tag biểu diễn hiện tại và method là `GET` hoặc `HEAD`, server có thể trả `304` khi các điều kiện còn lại được thỏa mãn.

### Strong ETag và weak ETag

| Validator | Ví dụ | Ý nghĩa |
|---|---|---|
| **Strong ETag** | `ETag: "file-v17"` | Có thể dùng cho so sánh đòi hỏi độ tương đương byte của biểu diễn |
| **Weak ETag** | `ETag: W/"article-semantic-v5"` | Thể hiện sự tương đương ở mức ý nghĩa theo tiêu chí server, không nhất thiết byte giống hệt |

Đối với `If-None-Match`, HTTP dùng **weak comparison**: hai ETag có phần tag trùng nhau có thể được coi là match để xác thực cache, ngay cả khi một bên mang tiền tố `W/`. Điều này phù hợp vì mục tiêu của `GET` revalidation là quyết định có thể dùng lại biểu diễn theo tiêu chí validator đó hay không.

**Không áp dụng máy móc cho mọi điều kiện.** `If-Match` phục vụ kiểm tra tiền điều kiện cập nhật và dùng **strong comparison**; `If-Range` dùng để tiếp tục nhận byte ranges cũng cần validator mạnh phù hợp để tránh ghép dữ liệu khác phiên bản.

### Nhiều ETag và dấu `*`

`If-None-Match` có thể chứa danh sách:

```http
If-None-Match: "css-v6", "css-v7"
```

Điều kiện không đạt nếu một tag trong danh sách match với biểu diễn hiện tại theo quy tắc so sánh. Dạng:

```http
If-None-Match: *
```

... có nghĩa điều kiện không đạt **nếu đã có một biểu diễn hiện tại của tài nguyên**. Với `GET`/`HEAD`, tình huống này có thể dẫn đến `304`; với method thay đổi tài nguyên, tình huống điều kiện không đạt thường dẫn đến **`412 Precondition Failed`**. `If-None-Match: *` còn được dùng để yêu cầu tạo tài nguyên **chỉ nếu nó chưa tồn tại**, ví dụ với `PUT`.

### Vì sao `If-None-Match` ưu tiên hơn `If-Modified-Since`?

Một request có thể vô tình hoặc chủ ý gửi cả hai:

```http
GET /api/articles/42 HTTP/1.1
Host: api.example.test
If-None-Match: "article-42-rev9"
If-Modified-Since: Sun, 29 Nov 2026 08:30:00 GMT

```

Theo quy tắc đánh giá tiền điều kiện, khi `If-None-Match` có mặt, phía nhận request **bỏ qua `If-Modified-Since`**. ETag thường nhận diện thay đổi đáng tin cậy hơn timestamp có độ phân giải hạn chế. Vì vậy, không nên cố quyết định response `304` bằng việc kiểm tra đồng thời cả hai theo một phép `AND` tùy tiện.

## 4. `Last-Modified` và `If-Modified-Since`: kiểm tra theo thời gian

Không phải tài nguyên nào cũng có ETag. Server có thể cung cấp timestamp lần sửa cuối:

```http
HTTP/1.1 200 OK
Date: Sun, 29 Nov 2026 09:00:00 GMT
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Content-Type: text/plain
Cache-Control: max-age=30

Nội dung hướng dẫn phiên bản hiện tại
```

Client về sau có thể gửi:

```http
GET /guides/http.txt HTTP/1.1
Host: docs.example.test
If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT

```

Nếu biểu diễn hiện tại **chưa sửa sau thời điểm được nêu**, server có thể trả:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
Last-Modified: Sun, 29 Nov 2026 08:45:00 GMT
Cache-Control: max-age=30

```

Timestamp của header HTTP dùng định dạng **HTTP-date** (theo chuẩn, ví dụ `Sun, 29 Nov 2026 08:45:00 GMT`). Đây không phải ngày giờ tùy ý như `2026-11-29 08:45`.

### Khi nào kiểm tra thời gian dễ gây sai lệch?

- **Độ phân giải:** `Last-Modified` thường biểu diễn đến giây, nên nhiều thay đổi trong cùng một giây có thể khó phân biệt.
- **Đồng hồ/metadata:** Thời gian tệp từ các hệ thống khác nhau có thể không đồng nhất hoặc bị điều chỉnh.
- **Tài nguyên sinh động:** Biểu diễn có thể phụ thuộc tham số, quyền truy cập hoặc cấu hình và không có một timestamp sửa cuối đáng tin cậy.

Vì vậy, khi có cả ETag và Last-Modified, client có thể lưu cả hai nhưng **ưu tiên điều kiện ETag** cho revalidation. Nếu không có validator phù hợp, cache có thể phải tải lại bằng `GET` thông thường và nhận `200` với body đầy đủ.

## 5. Khi nào cache gửi conditional GET?

Lập trình viên thường hiểu nhầm rằng “cứ tải lại trang là server phải trả `304`”. Thực tế có **ba con đường**:

| Tình trạng bản lưu và chính sách | Hành vi điển hình | Có response `304` mới không? |
|---|---|---|
| **Fresh**, dùng lại được | Trả body từ cache mà không gửi request ra mạng | **Không** |
| **Stale** hoặc buộc revalidate, **có validator** | Gửi `GET`/`HEAD` có `If-None-Match` hoặc `If-Modified-Since` | **Có thể** nhận `304` nếu không đổi; nếu đổi nhận `200` |
| Không có bản lưu phù hợp hoặc không được dùng cache | Gửi request lấy biểu diễn đầy đủ | Thường nhận `200` (hoặc mã khác), **không cần `304`** |

Điều quan trọng là các chính sách cache dùng **freshness lifetime**, *current age* và điều kiện sử dụng lại theo RFC 9111; chỉ so sánh số giây từ lúc tải chưa đủ trong mọi tình huống, vì còn `Date`, `Age`, các cache trung gian và clock skew.

### Các chỉ thị `Cache-Control` thường gặp

| Directive | Ý nghĩa liên quan tới `304` |
|---|---|
| `max-age=60` | Response được xem là fresh theo thời hạn 60 giây, có thể revalidate sau khi stale |
| `s-maxage=120` | Đặt thời hạn freshness riêng cho shared cache, khi áp dụng |
| `no-cache` | **Có thể lưu**, nhưng phải xác thực với origin trước khi dùng lại theo quy tắc |
| `no-store` | Cache không được lưu request/response theo các quy tắc áp dụng, nên thường **không có body lưu sẵn** để dùng với `304` |
| `private` | Chỉ cho phép cache cá nhân lưu response; shared cache không được lưu |
| `public` | Cho biết có thể lưu bởi cache dùng chung trong các điều kiện cho phép |
| `must-revalidate` | Khi stale, không được dùng lại nếu chưa xác thực thành công, trừ trường hợp quy tắc giao thức cho phép |

**`no-cache` không đồng nghĩa `no-store`.** `no-cache` là cách yêu cầu **xác thực lại trước khi dùng**, nên rất thường xuất hiện trong bài toán `304`. Ngược lại, `no-store` nhằm ngăn lưu trữ; khi client hoàn toàn không có body cũ, chỉ nhận `304` sẽ không đủ để hiển thị dữ liệu.

### Request muốn ép revalidation

Client có thể gửi:

```http
GET /assets/app.css HTTP/1.1
Host: static.example.test
Cache-Control: no-cache

```

Header request `Cache-Control: no-cache` yêu cầu cache xác thực lại response trước khi dùng bản lưu. Nó **không tự chứa ETag**: cache, nếu đang có validator phù hợp, có thể thêm `If-None-Match` khi liên hệ server. Đừng nhầm request directive này với một response body hoặc một status code.

Trong một số trường hợp được quy định rõ (ví dụ `stale-while-revalidate` hoặc chính sách cho phép khác), cache có thể sử dụng một bản stale khi đồng thời thực hiện revalidation. Đây là trường hợp đặc biệt theo chính sách, **không phải ý nghĩa mặc định của `304`**.

## 6. `304` chứa những header nào và có body không?

`304` **không chứa response body**, được kết thúc ngay sau phần header fields. Điều này khác với `200 OK` có nội dung và khác cả `204 No Content` tuy cũng không chứa body nhưng diễn đạt **một thao tác đã thành công mà không trả dữ liệu**.

Một response minh họa hợp lệ:

```http
HTTP/1.1 304 Not Modified
Date: Sun, 29 Nov 2026 09:02:00 GMT
ETag: "css-v7"
Cache-Control: public, max-age=60

```

Theo HTTP Semantics, khi gửi `304`, server phải tạo ra các header fields thuộc tập **`Content-Location`, `Date`, `ETag`, `Vary`, `Cache-Control` và `Expires`** mà lẽ ra nó sẽ gửi cùng `200` tương ứng. Các loại metadata biểu diễn khác thường **không cần lặp lại**, trừ khi chúng phục vụ việc cập nhật cache theo quy tắc giao thức.

### Vì sao không gửi lại CSS/JSON trong `304`?

Mục tiêu là **tiết kiệm truyền dữ liệu**: server chỉ cần nói bản đã lưu có thể tiếp tục sử dụng và cung cấp metadata mới nếu có. Client/cache phải kết hợp metadata với **biểu diễn đã lưu trước đó**; nếu không có body trước đó thì `304` không tự biến thành biểu diễn hoàn chỉnh.

Không làm như sau:

```http
HTTP/1.1 304 Not Modified
Content-Type: application/json

{"message":"not changed"}
```

Đây là **ví dụ sai** vì `304` không được có body. Nếu server muốn gửi một đối tượng JSON, nó phải chọn response có ngữ nghĩa và cấu trúc cho phép gửi body, thường là `200` khi thực sự trả biểu diễn.

### `Content-Length` của `304` có được phép không?

Một số người cho rằng vì `304` không có body nên luôn phải có `Content-Length: 0`. Điều này **không đúng**. HTTP cho phép gửi `Content-Length` trong `304` **chỉ khi giá trị bằng số octet của content sẽ được gửi trong `200 OK` tương ứng**, chứ không phải độ dài body của chính `304` (vốn không có body). Để tránh hiểu nhầm, các ví dụ của bài đều **không gửi `Content-Length`** trong `304`.

Đừng suy ra `Content-Length: 2000` ở một `304` hợp lệ có nghĩa **2.000 byte đã được truyền trong body `304`**: nếu header được gửi đúng quy tắc, nó mô tả kích thước của biểu diễn giả định khi trả `200`.

## 7. `Vary`, biến thể và việc tái sử dụng đúng biểu diễn

Cùng một URL có thể trả **nhiều biểu diễn** theo request headers. Ví dụ:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language
ETag: "help-vi-v3"
Cache-Control: public, max-age=30

<h1>Hướng dẫn</h1>
```

Nếu client khác gửi:

```http
GET /help HTTP/1.1
Host: docs.example.test
Accept-Language: en

```

Server có thể trả bản tiếng Anh với ETag khác. Header **`Vary: Accept-Language`** cho cache biết request header nào đã tham gia chọn biểu diễn, từ đó tránh tái sử dụng nhầm body tiếng Việt cho request tiếng Anh.

### Quy tắc đúng khi xác thực cache có nhiều biến thể

1. Cache xác định **đúng stored response có thể được chọn** theo URL, method, `Vary` và các điều kiện khác.
2. Cache gửi validator ứng với **biểu diễn đã lưu cần xác thực**; không lấy bừa ETag của bản tiếng Việt để xác thực bản tiếng Anh.
3. Khi nhận `304`, cache áp dụng các quy tắc của RFC 9111 để chọn stored response tương ứng và cập nhật metadata trước khi dùng lại body.

Ví dụ với `Accept-Encoding: gzip` và `Accept-Encoding: identity`, byte trên đường truyền có thể khác nhau. Server và cache phải bảo đảm validator, `Vary: Accept-Encoding`, content coding và biểu diễn khớp nhau; `304` không cho phép “ghép” các phần nội dung nén và không nén một cách tùy tiện.

**Lưu ý dữ liệu cá nhân:** Một response thay đổi theo người dùng, cookie hoặc quyền truy cập cần chính sách cache phù hợp, chẳng hạn `Cache-Control: private` hoặc `no-store` khi cần. `Vary` giúp phân biệt biến thể, nhưng **không thay thế các biện pháp bảo vệ phân quyền và chính sách lưu thông tin nhạy cảm**. Response cho request có `Authorization` còn chịu quy tắc đặc biệt với shared cache.

## 8. `304` khác các mã thường bị nhầm như thế nào?

| Mã | Ý nghĩa | Có body không? | Hành vi client |
|---|---|---|---|
| **`200 OK`** | Request `GET` thành công và trả biểu diễn đầy đủ (thông thường) | Thường có với `GET` | Lấy và có thể lưu body mới |
| **`204 No Content`** | Request hoàn tất thành công, không có nội dung trả về | **Không** | Xử lý thành công, **không tìm body trong cache do `204`** |
| **`304 Not Modified`** | Biểu diễn được xác thực không thay đổi theo điều kiện | **Không** | Dùng lại body đã lưu và cập nhật cache metadata |
| **`301` / `302` / `307` / `308`** | Chuyển hướng sang URI khác theo quy tắc riêng | Response redirect thường không cần body | Xem `Location`, method và chính sách theo redirect |
| **`412 Precondition Failed`** | Một tiền điều kiện HTTP không thỏa mãn trong tình huống không áp dụng `304` | Có thể có body giải thích | Xử lý điều kiện thất bại, thường phải đọc lại/tránh ghi đè |
| **`206 Partial Content`** | Trả một hoặc nhiều đoạn byte của biểu diễn | Có body chứa phần được yêu cầu | Dùng `Content-Range` và validator để quản lý các phần |

### Vì sao `304` thuộc `3xx` nhưng không có `Location`?

Tên nhóm `3xx Redirection` trong HTTP bao gồm cả các trường hợp **cần thêm hành động để hoàn tất request**. Với `304`, hành động đó là **tái sử dụng biểu diễn đã lưu**, không phải đến URL mới. `304` không có nghĩa tương đương `302 Found`; client không được cố tìm `Location` để redirect sau khi thấy `304`.

### `304` và `412` khi dùng `If-None-Match`

Nếu request `GET`/`HEAD` gửi `If-None-Match` và tag match, server có thể trả `304`. Nhưng cùng loại điều kiện trên một method **không an toàn** như `PUT` có thể yêu cầu server **không thực hiện thao tác ghi** nếu tiền điều kiện không đạt và trả `412 Precondition Failed`.

Ví dụ request tạo mới chỉ khi chưa có tài nguyên:

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"title":"New document"}
```

Nếu tài nguyên đã tồn tại, `If-None-Match: *` thất bại và **`412`** thường là phản hồi thích hợp, **không phải `304`**, bởi đây là `PUT`, không phải request `GET`/`HEAD` xác thực cache.

## 9. HTTP/1.1, HTTP/2, HTTP/3 và các tầng trung gian

Trong **HTTP/1.1**, response bắt đầu bằng status line:

```http
HTTP/1.1 304 Not Modified
ETag: "css-v7"

```

Trong **HTTP/2 và HTTP/3**, status được truyền qua pseudo-header **`:status`** (ví dụ giá trị `304`); không có nguyên văn `HTTP/1.1 304 Not Modified` trên đường truyền. Ngữ nghĩa `304`, headers và cache vẫn thuộc **HTTP Semantics** và **HTTP Caching**, nên không đổi chỉ vì phiên bản giao thức khác nhau.

### Một request có thể được xử lý bởi nhiều tầng cache

```mermaid
flowchart LR
    B[Browser] -->|GET hoặc conditional GET| C[Browser cache]
    C -->|Khi cần xác thực/tải| D[CDN hoặc reverse proxy cache]
    D -->|Khi cần liên hệ nguồn| O[Origin server]
    O -->|200 body hoặc 304 metadata| D
    D -->|Representation phù hợp| C
    C -->|Nội dung cho ứng dụng| B
```

Sơ đồ minh họa ý tưởng; “browser cache” thực tế nằm trong hệ thống xử lý request của trình duyệt chứ không nhất thiết là một nút mạng độc lập. Một CDN có thể nhận `304` từ origin, cập nhật bản `200` đang lưu và cung cấp **body đã lưu** cho browser. Vì vậy, mã mà một tầng quan sát được có thể khác với trạng thái mà tầng ứng dụng nhận sau khi cache đã kết hợp response.

**Quan sát đúng:** Một trace trên đường truyền có thể chứa `304`, trong khi API ứng dụng nhận được một response hiệu dụng có status `200` và body từ HTTP cache. Hành vi cụ thể phụ thuộc browser, cache mode, loại tài nguyên và công cụ DevTools. Đừng kết luận rằng “server đã gửi CSS mới” chỉ vì ứng dụng thấy dữ liệu hoặc vì tab Network hiển thị một response `200` sau xử lý cache.

## 10. Thực hành với `curl`

Các URL có miền `example.test` dưới đây chỉ là **địa chỉ minh họa**. Thay bằng endpoint có thật của bạn; server cần thực sự hỗ trợ validator để tạo `304`.

```bash
# Lần đầu: lấy response headers, body và tìm ETag/Last-Modified.
curl -i https://static.example.test/assets/app.css

# Xác thực lại bằng ETag đã nhận được.
curl -i \
  -H 'If-None-Match: "css-v7"' \
  https://static.example.test/assets/app.css

# Xác thực lại bằng thời điểm sửa cuối, nếu server hỗ trợ.
curl -i \
  -H 'If-Modified-Since: Sun, 29 Nov 2026 08:45:00 GMT' \
  https://docs.example.test/guides/http.txt

# Xem chi tiết request/response ở mức HTTP.
curl -v \
  -H 'If-None-Match: "css-v7"' \
  https://static.example.test/assets/app.css
```

Nếu validator trùng và điều kiện áp dụng, server có thể trả `304` **chỉ có headers**. Nếu tài nguyên đổi hoặc không chấp nhận điều kiện như mong đợi, server có thể trả `200` với body mới. Nếu server chưa có bản cache hoặc validator phù hợp, `curl` **không tự tạo dữ liệu cũ chỉ nhờ nhận `304`**.

**Lưu ý:** `curl -I` gửi request `HEAD`, hữu ích để kiểm tra metadata, nhưng không phải cách lấy body của tài nguyên. `curl` theo các ví dụ trên **không tự cung cấp một kho HTTP cache bền vững** như trình duyệt; người thử phải tự ghi nhớ ETag và body nếu muốn mô phỏng toàn bộ luồng tái sử dụng.

Trong tab **Network** của trình duyệt, xem:

- **Request URL/Method:** Đúng `GET` hoặc `HEAD` cho revalidation?
- **Request Headers:** Có `If-None-Match`/`If-Modified-Since` không?
- **Response Status/Headers:** `304`, `ETag`, `Cache-Control`, `Date` và `Vary` có nhất quán không?
- **Transfer Size / Cache Source:** Body được truyền mới hay lấy từ disk/memory cache?
- **Biến thể và quyền truy cập:** `Accept-Language`, `Accept-Encoding`, user/session có dẫn đến biểu diễn khác không?

## 11. JavaScript: dựa vào browser cache hoặc tự quản lý biểu diễn

### Cách phổ biến: để browser quản lý HTTP cache

Trong trình duyệt, lời gọi:

```js
const response = await fetch('/assets/app.css');
const css = await response.text();

console.log('HTTP status hiệu dụng:', response.status);
console.log('Số ký tự CSS:', css.length);
```

... thường để browser áp dụng chính sách cache mặc định. Browser có thể **dùng body fresh**, **xác thực lại với server**, hoặc **lấy body mới**, tùy headers và tình trạng cache. Khi browser tự xử lý `304`, code ứng dụng có thể chỉ thấy **response hiệu dụng `200` với nội dung đã lưu**. Không nên yêu cầu code luôn nhận `response.status === 304` để phát hiện cache đang hoạt động.

Khi cần yêu cầu xác thực lại theo cơ chế của browser, `fetch` có hỗ trợ `cache: 'no-cache'`, nhưng cách response và DevTools trình bày còn phụ thuộc môi trường:

```js
const response = await fetch('/assets/app.css', {
  cache: 'no-cache'
});
const css = await response.text();
console.log(response.status, css.length);
```

### Ví dụ học thuật: ứng dụng tự giữ body và ETag

Nếu ứng dụng **tự lưu** representation, nó phải xử lý `304` một cách có chủ đích. Đoạn mã sau mô phỏng **một tài nguyên cùng origin**, không phải implementation HTTP cache đầy đủ:

```js
const localRepresentations = new Map();

async function readCssWithOwnValidator(path) {
  const saved = localRepresentations.get(path);
  const headers = {};

  if (saved?.etag) {
    headers['If-None-Match'] = saved.etag;
  }

  // no-store ở đây tránh browser tự kết hợp bản HTTP cache;
  // ứng dụng đang mô phỏng một kho biểu diễn riêng trong bộ nhớ.
  const response = await fetch(path, {
    method: 'GET',
    headers,
    cache: 'no-store'
  });

  if (response.status === 304) {
    if (!saved) {
      throw new Error('Nhận 304 nhưng không có body đã lưu');
    }
    // 304 không có body: trả lại nội dung đã lưu.
    return saved.body;
  }

  if (response.status !== 200) {
    throw new Error('HTTP error: ' + response.status);
  }

  const body = await response.text();
  const etag = response.headers.get('ETag');
  localRepresentations.set(path, { body, etag });
  return body;
}
```

**Giới hạn của ví dụ:** Nó chưa xử lý `Vary`, authorization, sự thay đổi URI, các response có `Content-Encoding` khác nhau, freshness, `Date`, `Age`, cập nhật metadata từ `304` và các trường hợp kết nối lỗi. Không dùng `Map` đơn giản này như một shared cache trong production. Nếu request **cross-origin**, JavaScript có thể không đọc được `ETag` trừ khi server cấu hình CORS và `Access-Control-Expose-Headers` phù hợp.

### Java `HttpClient`: nhận `304` nhưng không có body để parse

Với Java 11+ `java.net.http.HttpClient`, ví dụ dưới đây gửi một conditional GET rõ ràng. Ứng dụng **phải có body đã lưu trước đó** nếu muốn dùng dữ liệu khi nhận `304`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ConditionalGetExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        URI uri = URI.create("https://static.example.test/assets/app.css");

        // Giả sử trước đó ứng dụng đã nhận 200, lưu body và ETag.
        String savedEtag = "\"css-v7\"";
        byte[] savedBody = /* đọc từ cache ứng dụng */ null;

        HttpRequest request = HttpRequest.newBuilder(uri)
            .header("If-None-Match", savedEtag)
            .GET()
            .build();

        HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray());

        if (response.statusCode() == 304) {
            if (savedBody == null) {
                throw new IllegalStateException("304 nhưng thiếu body đã lưu");
            }
            System.out.println("Dùng lại " + savedBody.length + " byte");
        } else if (response.statusCode() == 200) {
            byte[] newBody = response.body();
            String newEtag = response.headers()
                .firstValue("ETag").orElse(null);
            System.out.println("Lưu " + newBody.length
                + " byte với ETag " + newEtag);
        } else {
            System.out.println("HTTP status: " + response.statusCode());
        }
    }
}
```

Biến `savedBody` được đặt `null` để nhắc rằng ví dụ **không tự tạo cache**; trong ứng dụng thực, hãy đọc bytes đã lưu từ bộ nhớ hoặc hệ thống lưu trữ. `HttpClient` không nên được mặc định hiểu là đã quản lý một cache representation hoàn chỉnh cho logic trên.

## 12. Chẩn đoán các trường hợp dễ nhầm

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Client gửi `If-None-Match` nhưng server trả `200` | Biểu diễn đã đổi, server không hỗ trợ validator tương ứng hoặc request chọn biến thể khác | So sánh ETag hiện tại, `Vary`, URL và request headers |
| Không thấy request mạng nhưng CSS vẫn hiển thị | Bản cache đang **fresh** | Xem `Cache-Control` và thông tin cache trong DevTools |
| Network có `304` nhưng trang vẫn có HTML/CSS đầy đủ | Browser/cache đã kết hợp **body từ bản `200` đã lưu** | Xem cache source, transfer size và response hiệu dụng |
| Thư viện cố parse JSON từ `304` và lỗi | `304` **không có body** | Kiểm tra status trước khi đọc body; dùng representation đã lưu |
| Có `If-Modified-Since` nhưng không được `304` | Nội dung đổi, timestamp không phù hợp hoặc `If-None-Match` đang được ưu tiên | Kiểm tra tất cả conditional request headers |
| Bản tiếng Anh hiển thị dữ liệu tiếng Việt | Cache không phân biệt biến thể theo `Vary` hoặc cấu hình cache sai | Kiểm tra `Vary: Accept-Language` và cache key |
| Response có `Cache-Control: no-store` mà logic vẫn chờ `304` | Không có representation được lưu đúng quy tắc | Thiết kế lại chính sách lưu/cache và validation |
| Một request `PUT` với `If-None-Match: *` trả `412` | Điều kiện tạo mới chỉ nếu chưa tồn tại không đạt | Kiểm tra method, resource existence và tiền điều kiện |
| Không thấy status HTTP vì request lỗi | DNS/TCP/TLS/CORS hoặc kết nối bị ngắt trước khi nhận response | Tách lỗi truyền tải khỏi HTTP `304`/`500` |

### Vì sao server không được trả `304` cho mọi request?

Server không nên trả `304` cho **`GET` vô điều kiện**: client chưa khẳng định đang giữ một biểu diễn có thể xác thực. Theo HTTP Semantics, server **không được tạo `304` trừ khi request có `If-None-Match` hoặc `If-Modified-Since`**. Nếu trả `304` mà client không có body phù hợp, ứng dụng sẽ không thể dựng nội dung chỉ từ status code và vài headers.

### Cache có body nhưng ETag không còn đúng?

Nếu server đổi `ETag`, request conditional `GET` nhận `200` với body mới khi không còn thỏa điều kiện. Client phải cập nhật **body lẫn validator**; không chỉ thay ETag rồi giữ body cũ. Tương tự, nếu `Vary` thay đổi cách chọn biểu diễn, cache phải tái đánh giá response nào được phép dùng lại.

### Lỗi kết nối khác gì response `304`?

`304` là một **HTTP response hợp lệ** đến từ quá trình xác thực cache. Nếu request bị lỗi DNS, TLS, TCP reset hoặc timeout trước khi nhận response, client có thể **không có HTTP status** để đọc. Trường hợp browser báo “network error” hoặc `fetch()` reject cũng không chứng minh server đã trả `304` hay `500`. Nếu một cache được phép phục vụ stale khi mất kết nối còn phụ thuộc chính sách HTTP caching cụ thể, không phải do status `304` tự quyết định.

## 13. Tình huống thực hành

**Tình huống 1 — Bản cache còn fresh.** Server trước đó trả `200` với `Cache-Control: max-age=600`. Sau 20 giây, client muốn xem lại cùng biểu diễn và cache được phép dùng. Có bắt buộc gửi request để nhận `304` không?

**Giải thích:** Không. Cache có thể sử dụng ngay body đã lưu; không có response `304` mới nếu không có conditional request ra mạng.

**Tình huống 2 — Revalidation thành công.** Client có body CSS và `ETag: "css-v7"`, gửi `If-None-Match: "css-v7"`, server trả `304` với ETag giữ nguyên. Client lấy body ở đâu?

**Giải thích:** Từ **response `200` đã lưu trước đó**. `304` chỉ cung cấp tín hiệu xác thực và metadata thích hợp; không có CSS body mới.

**Tình huống 3 — Không có bản lưu.** Một script tự gửi `If-None-Match: "css-v7"` nhưng chưa bao giờ lưu CSS. Server trả `304`. Script có thể parse CSS từ body `304` không?

**Giải thích:** Không. Script không có representation để tái sử dụng; cần lấy lại bằng một request phù hợp không có tiền điều kiện dẫn đến `304`, đồng thời thiết kế cache đúng.

**Tình huống 4 — ETag và thời gian cùng xuất hiện.** Request có cả `If-None-Match` và `If-Modified-Since`. Server phải dùng điều kiện nào để xét có `304` không?

**Giải thích:** Khi `If-None-Match` hiện diện, server **bỏ qua `If-Modified-Since`** khi đánh giá điều kiện này theo chuẩn.

**Tình huống 5 — Nhầm biến thể ngôn ngữ.** API có phiên bản tiếng Anh và tiếng Việt của `GET /help`. Cache chỉ xét URL, bỏ qua `Accept-Language`. Điều gì có thể xảy ra?

**Giải thích:** Client có thể thấy nội dung sai ngôn ngữ. Server cần `Vary` phù hợp và cache phải chọn stored response theo biến thể, trước khi dùng validator và ghép metadata `304`.

**Tình huống 6 — Dùng `no-cache`.** Response có `Cache-Control: no-cache`. Có phải cache không được giữ bản này để nhận `304`?

**Giải thích:** Không. `no-cache` cho phép lưu theo các điều kiện áp dụng nhưng yêu cầu xác thực trước khi dùng lại. `no-store` mới là chỉ thị nghiêm ngặt về không lưu.

**Tình huống 7 — Dùng `PUT` với điều kiện.** Client gửi `PUT /documents/42` và `If-None-Match: *`, nhưng tài nguyên đã tồn tại. Có nên trả `304`?

**Giải thích:** Không. Điều kiện cho method ghi không đạt thường dẫn đến `412 Precondition Failed`, không phải cơ chế `304` dùng cho `GET`/`HEAD`.

**Tình huống 8 — Cần chỉ tải phần chưa có.** Client đã lưu 10 MiB đầu của tệp và muốn 5 MiB tiếp theo. `304` có tự gửi 5 MiB còn thiếu không?

**Giải thích:** Không. `304` chỉ nói biểu diễn đã lưu còn dùng được; byte range dùng `Range`/`206 Partial Content` và có thể kết hợp `If-Range` với validator thích hợp để tránh nối nhầm phiên bản.

## 14. Tóm tắt cách đọc đúng `304 Not Modified`

Khi phân tích một response `304`, hãy làm theo thứ tự:

1. **Xem request ban đầu:** Là `GET`/`HEAD` tới URI nào? Có `If-None-Match` hoặc `If-Modified-Since` không?
2. **Xác định biểu diễn đã lưu:** Cache có body hợp lệ từ trước không? Request headers và `Vary` có chỉ đúng biến thể không?
3. **Đọc status code:** `304` là xác thực lại biểu diễn, **không phải redirect** và không trả body.
4. **Đọc headers của `304`:** Validator, `Date`, `Cache-Control`, `Expires` và `Vary` khi có; cập nhật cache metadata theo quy tắc HTTP.
5. **Dùng body đúng nguồn:** Với `304`, tái sử dụng representation đã lưu; với `200`, đọc và lưu body mới; với lỗi HTTP hoặc lỗi mạng, xử lý theo nguyên nhân riêng.
6. **Kiểm tra an toàn cache:** Đảm bảo đúng user, quyền, origin, biến thể, freshness và quy tắc lưu trữ; đừng dùng lại body không tương thích.

**`304 Not Modified` giúp tránh gửi lại dữ liệu không đổi**, nhưng hiệu quả và tính đúng đắn phụ thuộc vào **validator, chính sách cache, khả năng chọn đúng biểu diễn và cách client kết hợp response**. Hiểu các điều kiện đó giúp đọc log chính xác, thiết kế API hiệu quả và xử lý đúng toàn bộ hành trình HTTP request–response.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: `304 Not Modified](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.5): ngữ nghĩa, điều kiện phát `304` và headers của response.
- [RFC 9110 — If-None-Match](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.2) và [If-Modified-Since](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.3): cách đánh giá validator và thứ tự tiền điều kiện.
- [RFC 9110 — ETag](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.3), [Last-Modified](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.8.2) và [Vary](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5): mô tả biểu diễn, validator và cách chọn biến thể.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): freshness, revalidation, cập nhật stored response từ `304` và chính sách lưu cache.
- [MDN — HTTP conditional requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Conditional_requests): tình huống thực tế dùng validator và conditional GET.
