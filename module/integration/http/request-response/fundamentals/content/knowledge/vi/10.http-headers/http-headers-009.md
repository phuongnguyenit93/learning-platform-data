# Location, Retry-After và thông tin hướng dẫn bước tiếp theo

Sau khi client gửi một HTTP request, server không phải lúc nào cũng trả ngay nội dung cuối cùng. Nó có thể cho biết tài nguyên đã được tạo ở một URI mới, đề nghị client truy cập nơi khác, yêu cầu chờ trước khi thử lại, hoặc cung cấp một liên kết để kiểm tra tiến độ xử lý. Những thông tin này được truyền qua **status code và các trường HTTP**; trong đó `Location` và `Retry-After` là hai trường rất dễ bị nhầm nếu chỉ nhìn header mà bỏ qua ngữ cảnh.

Bài thuộc chương **Trường HTTP** của mô-đun **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình request–response từ URL, method, status code, header và body đến phiên bản giao thức, cache, redirect và lỗi truyền tải, mục tiêu của chúng ta là trả lời: **Bên nhận nên làm gì tiếp theo? Đi đâu? Chờ bao lâu? Có được gửi lại cùng request không?**

Sau bài học, bạn có thể:

- Giải thích `Location` là URI reference, được dùng theo ngữ nghĩa **status**: redirect với nhiều mã `3xx` và nhận diện tài nguyên mới với `201 Created`.
- Phân tích các redirect `301`, `302`, `303`, `307`, `308` theo tác động lên method và request body.
- Giải thích `Retry-After` có thể là **số giây** hoặc **HTTP-date**, thường đi cùng `503`, `429` và một số redirect.
- Phân biệt **retry**, **redirect** và **kiểm tra tiến độ tác vụ bất đồng bộ**.
- Nhận biết những field bổ sung chỉ dẫn như `Link`, `Allow`, `WWW-Authenticate`, `Accept-Patch`.
- Xử lý an toàn việc chuyển URI, chuyển tiếp credentials, cache redirect, gửi lại request không idempotent và thời gian chờ.
- Thực hành đọc `Location` và `Retry-After` bằng Java 11+ mà không cần kết nối tới server thật.

## 1. Tổng quan: “đi tới đâu” khác “chờ bao lâu”

Xét hai response:

~~~http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Length: 0

~~~

Response thứ nhất nói: **Có một URI khác đáng truy cập**; client phải đọc ngữ nghĩa `303` để quyết định cách tạo request tiếp theo. Response thứ hai nói: **Dịch vụ hiện chưa sẵn sàng và gợi ý đợi 120 giây**; nó không cung cấp URI thay thế.

| Thành phần | Câu hỏi được trả lời | Không tự chứng minh điều gì? |
|---|---|---|
| `Location` | “URI tham chiếu của đích tiếp theo/tài nguyên mới ở đâu?” | Không bảo đảm đích an toàn, có quyền truy cập hoặc phải luôn redirect |
| `Retry-After` | “Nên chờ bao lâu hoặc đến thời điểm nào trước hành động tiếp theo?” | Không bảo đảm retry sẽ thành công hay method có thể gửi lại an toàn |
| Status `3xx` | “Cần áp dụng ngữ nghĩa redirect nào?” | Không tự quyết định chuyển method nếu chưa xem từng mã |
| Status `201` | “Tài nguyên đã được tạo như thế nào?” | Có `Location` không đồng nghĩa có redirect |
| Status `429`/`503` | “Vì sao request không được phục vụ lúc này?” | Không bắt buộc client phải thử lại ngay hoặc vô hạn |
| `Link` và các field chỉ dẫn khác | “Có quan hệ tài nguyên hoặc khả năng nào cần khám phá?” | Không tự động là chuyển hướng HTTP |

**Quy tắc quan trọng:** Đọc **method + request URI + status code + header** cùng nhau. Đừng viết logic “hễ có `Location` thì GET ngay” hoặc “hễ có `Retry-After` thì gửi lại POST” mà không có kiểm tra khác.

## 2. `Location`: một URI reference, không phải luôn là URL tuyệt đối

Theo HTTP Semantics, `Location` là trường phản hồi chứa **URI reference**. URI reference có thể là **URI tuyệt đối** hoặc **tham chiếu tương đối**, và cách hiểu phụ thuộc request URI hiệu lực cùng quy tắc URI resolution.

### 2.1. URI tuyệt đối, tương đối, path tuyệt đối và query

Giả sử request ban đầu nhắm tới:

~~~text
https://api.example/v1/orders/17?view=detail
~~~

| Giá trị `Location` | URI đích khi resolve | Lưu ý |
|---|---|---|
| `https://shop.example/orders/18` | `https://shop.example/orders/18` | URI tuyệt đối, có thể đổi origin |
| `/login` | `https://api.example/login` | Path bắt đầu `/`, giữ scheme và authority của base |
| `../orders/18` | `https://api.example/v1/orders/18` | Relative-path, resolve theo vị trí của request URI |
| `?view=summary` | `https://api.example/v1/orders/17?view=summary` | Query mới với path hiện tại |
| `//accounts.example/login` | `https://accounts.example/login` | Network-path reference, giữ scheme nhưng thay authority |
| `#receipt` | `https://api.example/v1/orders/17?view=detail#receipt` | Tham chiếu fragment; fragment không gửi tới server trong request target |

Trong thực tế, client nên dùng **URI parser/resolver chuẩn** thay vì nối chuỗi:

~~~text
newUrl = requestUrl + locationHeader
~~~

Phép nối như trên có thể tạo URL sai, xử lý nhầm `..`, query, dấu `#`, port hoặc network-path reference `//...`. Cần resolve trước, sau đó **kiểm tra URI đích** bằng chính sách client.

### 2.2. Ý nghĩa của Location do status quyết định

Hai response có cùng `Location` nhưng rất khác nhau:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

~~~

~~~http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

~~~

Ở `201 Created`, `Location` thường nhận diện **tài nguyên chính đã được tạo**. Ở `303 See Other`, `Location` định hướng client lấy một biểu diễn ở tài nguyên khác, thường qua `GET`. Không thể kết luận response đầu tiên là redirect chỉ vì nó cũng có `Location`.

### 2.3. `Location` không phải `Host`, `Content-Location` hay `Link`

| Trường/thành phần | Vai trò |
|---|---|
| Request target và `Host` / `:authority` | Xác định đích mà **request hiện tại** nhắm tới |
| `Location` | URI reference được response cung cấp; có ngữ nghĩa theo status |
| `Content-Location` | URI liên quan **biểu diễn** được gửi, theo quy tắc representation metadata |
| `Link` | Các liên kết có quan hệ mô tả rõ, ví dụ “next” hoặc “prev”; không nhất thiết là redirect |

Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Location: /guides/7?lang=vi
~~~

`Content-Location` ở một `200` không nói client phải chuyển tới URI đó. Ngược lại:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/guides/7
Content-Length: 0

~~~

`Location` kết hợp với `308` đưa ra redirect vĩnh viễn với ngữ nghĩa **không tự đổi method**.

### 2.4. Fragment trong redirect

Fragment như `#chapter-2` được xử lý ở phía user agent, không được gửi như một phần request-target lên HTTP server. Theo quy tắc HTTP redirect, khi `Location` của response `3xx` **không có fragment**, user agent xử lý nó theo quy tắc kế thừa fragment từ URI reference ban đầu dùng để tạo request, nếu có. Vì vậy, điều hướng tới tài liệu có anchor không nhất thiết mất anchor chỉ vì server trả `Location: /new-page`.

Đây là một chi tiết triển khai mà client custom dễ bỏ sót khi tự dựng redirect. Hãy để URI/redirect handler tuân thủ tiêu chuẩn quản lý fragment thay vì cắt phần sau dấu `#` rồi luôn bỏ đi.

## 3. Ma trận redirect: `301`, `302`, `303`, `307` và `308`

Không có một quy tắc chuyển method chung cho tất cả redirect. Đặc biệt, `POST` có thể mang body và gây thay đổi trạng thái, nên việc gửi lại cùng request hay chuyển sang `GET` là khác biệt lớn.

| Status | Ý nghĩa | Ảnh hưởng tới method khi user agent tự follow |
|---|---|---|
| **`301 Moved Permanently`** | URI tài nguyên đã chuyển lâu dài | Do tương thích lịch sử, user agent **có thể** đổi `POST` thành `GET` khi tự redirect |
| **`302 Found`** | Tài nguyên tạm ở URI khác | Do tương thích lịch sử, user agent **có thể** đổi `POST` thành `GET` |
| **`303 See Other`** | Hãy truy xuất một biểu diễn khác ở `Location` | User agent có thể tạo request truy xuất `GET` hoặc `HEAD` tới URI mới, thay vì lặp hành động POST ban đầu |
| **`307 Temporary Redirect`** | Redirect tạm thời | Khi tự follow, user agent **không được tự đổi method** |
| **`308 Permanent Redirect`** | Redirect lâu dài | Khi tự follow, user agent **không được tự đổi method** |

`301`/`302` không có nghĩa “POST chắc chắn luôn thành GET”; đây là hành vi **được phép** để tương thích và còn phụ thuộc client. `307`/`308` bảo toàn method, nhưng **không làm việc gửi lại POST trở nên an toàn tự động**. Body có thể cần replay nguyên vẹn, và hành động trước đó có thể đã tạo tác dụng phụ.

### 3.1. `303` trong mô hình POST/Redirect/GET

Client gửi:

~~~http
POST /orders HTTP/1.1
Host: shop.example
Content-Type: application/json
Content-Length: 8

{"id":7}
~~~

Server xử lý và trả:

~~~http
HTTP/1.1 303 See Other
Location: /orders/7
Content-Length: 0

~~~

Client có thể chuyển sang:

~~~http
GET /orders/7 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

Việc dùng `303` giúp phân tách **lệnh tạo tài nguyên** khỏi **lệnh đọc kết quả**. Nó thường được gọi là *POST/Redirect/GET* ở web application. Client không nên gửi lại JSON POST body vào request GET đích.

`Content-Length: 8` ở request minh họa chính xác tám byte ASCII của `{"id":7}`. Dù ví dụ dùng cùng host, `Location` có thể đổi host; lúc đó vẫn phải kiểm tra ranh giới tin cậy.

### 3.2. `307`: đổi địa điểm xử lý nhưng giữ method

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://uploads.example/v2/objects
Content-Length: 0

~~~

Nếu request gốc là `POST /uploads`, một client tự động follow `307` phải giữ method `POST` khi tạo request mới. Điều này khác `303`, nơi client chuyển sang retrieval.

**Quan trọng:** Không có nghĩa client luôn có thể replay body. Một upload dạng stream chỉ đọc một lần có thể không tua lại được. Hãy dùng HTTP client có policy rõ ràng cho body repeatability, redirect limit, origin mới và credentials; hoặc xử lý redirect ở tầng ứng dụng thay vì để library tự quyết.

### 3.3. `301` và `308`: có thể ảnh hưởng cache và liên kết lâu dài

Redirect vĩnh viễn báo rằng URI mới nên được dùng về sau theo ngữ nghĩa status. `301` và `308` có thể được cache mặc định theo điều kiện caching, nên một redirect cấu hình sai có thể **tồn tại lâu hơn** cả lúc server đã được sửa.

Khi di chuyển API:

- Dùng `308` nếu muốn duy trì method khi client tự redirect, thay vì dựa vào hành vi lịch sử của `301`.
- Xác định rõ URI đích, policy cache và thời gian chuyển đổi.
- Kiểm tra client có hỗ trợ status/redirect này không.
- Đừng dùng `301`/`308` cho một điểm đích thay đổi liên tục.

### 3.4. Không phải mọi `3xx` đều có nghĩa follow Location như trên

- `300 Multiple Choices` có thể mô tả nhiều biểu diễn/đích lựa chọn; một `Location` có thể chỉ lựa chọn ưu tiên, nhưng việc chọn còn phụ thuộc client.
- `304 Not Modified` phục vụ **request có điều kiện và cache**; nó không chứa response content và **không phải một redirect tới URI mới**.
- `305 Use Proxy` đã bị deprecated; `306` được dành riêng. Không thiết kế logic tự động chuyển theo cách suy đoán từ số `3xx`.

Vì vậy, mọi đoạn code kiểu `if (status / 100 == 3) follow(location)` là quá đơn giản cho HTTP client đáng tin cậy.

## 4. `201 Created` và `202 Accepted`: tài nguyên đã tạo hay công việc đang xử lý?

### 4.1. `201 Created`: tài nguyên đã được tạo

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

`201` cho biết request đã thành công và dẫn tới việc tạo tài nguyên. `Location` xác định tài nguyên chính mới được tạo khi server cung cấp trường này. Trong ví dụ, body JSON là biểu diễn kết quả.

**Không có redirect tự động bắt buộc ở đây.** Một client API có thể ghi nhận URI mới, lưu định danh đơn hàng hoặc chủ động gọi `GET /orders/42` khi cần. Nếu ứng dụng muốn trình duyệt chuyển sang màn hình chi tiết đơn hàng, nó có thể dùng một response redirect phù hợp như `303` thay vì chỉ dựa vào `201`.

### 4.2. `202 Accepted`: yêu cầu đã được nhận, chưa hoàn tất

Với tác vụ kéo dài, API có thể nhận request:

~~~http
POST /exports HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 2

{}
~~~

Và trả metadata của một công việc:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
Content-Type: application/json

{"jobId":42,"state":"queued","statusUrl":"/jobs/42"}
~~~

Đây là **ví dụ hợp đồng API**: body JSON và `Location` mô tả endpoint kiểm tra tiến độ do ứng dụng định nghĩa; chưa có framing hoàn chỉnh của response HTTP/1.1 vì không ghi `Content-Length` và không minh họa chấm dứt kết nối. **`202` không mặc định buộc client tự follow `Location` hay đảm bảo tác vụ sẽ hoàn thành.** Ứng dụng cần nói rõ URI kiểm tra, thời hạn tồn tại, các trạng thái công việc, điều kiện lỗi và tần suất polling.

Một chuỗi xử lý hợp lý theo hợp đồng API:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    C->>A: POST /exports
    A-->>C: 202 + statusUrl: /jobs/42
    C->>A: GET /jobs/42
    A-->>C: 200 + state=running
    Note over C: Chờ theo policy/backoff
    C->>A: GET /jobs/42
    A-->>C: 200 + state=done + resultUrl
    C->>A: GET resultUrl
    A-->>C: 200 + file
~~~

**Phân biệt rõ:** Polling status URL là **cơ chế của API ứng dụng**; tự động HTTP redirect là hành vi được định nghĩa theo status `3xx`. Không đồng nhất hai quy trình.

### 4.3. Khi nào nên kết hợp Retry-After với trạng thái bất đồng bộ?

Một API có thể gợi ý khoảng chờ trong hợp đồng riêng khi tác vụ chưa hoàn tất. Tuy nhiên, `Retry-After` có ngữ nghĩa được đặc tả rõ với các response như `503` và redirect, và được `429` mở rộng; **không coi `Retry-After` trong `202` là lệnh polling phổ quát tự động của HTTP**. Nếu API sử dụng nó để gợi ý lần poll kế tiếp, phải tài liệu hóa hành vi và xác định liệu client có nên gọi lại endpoint trạng thái hay gửi lại request tạo việc.

Đặc biệt, **không tự POST lại `/exports` chỉ vì nhận `202`**: server có thể đã xếp hàng công việc, và POST lại có thể tạo thêm một bản export.

## 5. `Retry-After`: số giây hoặc thời điểm tuyệt đối

`Retry-After` là một response field nêu khoảng thời gian client nên đợi trước khi gửi request tiếp theo theo ngữ cảnh. Nó có **hai dạng giá trị**:

~~~http
Retry-After: 120
~~~

~~~http
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
~~~

| Dạng | Cú pháp | Diễn giải |
|---|---|---|
| **delay-seconds** | Một số nguyên thập phân không âm, ví dụ `120` hoặc `0` | Đợi khoảng từng ấy **giây sau khi nhận response** |
| **HTTP-date** | Ngày giờ HTTP theo cú pháp chuẩn, ví dụ `Sun, 29 Nov 2026 09:05:00 GMT` | Đợi đến thời điểm được nêu, cân nhắc đồng hồ và chính sách client |

`Retry-After: 120` có nghĩa **120 giây**, không phải 120 mili giây; cũng không có nghĩa 120 lần thử. Không dùng giá trị dạng `q=...` hoặc số âm như `-20` ở đây.

**Đây không phải danh sách các lựa chọn thời gian.** Dấu phẩy trong `Sun, 29 Nov ...` thuộc cú pháp **HTTP-date**. Một parser dùng `split(",")` sẽ phá hỏng ngày. Nhiều dòng `Retry-After` xung đột không phải tín hiệu “lấy dòng đầu/dòng cuối tùy ý”; phải xử lý đầu vào mơ hồ theo policy an toàn.

### 5.1. Dạng delay-seconds

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Length: 0

~~~

Client có thể hiểu server dự đoán tình trạng quá tải/bảo trì sẽ được cải thiện sau khoảng một phút. Trong thời gian đó, ứng dụng có thể hiển thị thông báo, lên lịch kiểm tra lại hoặc dừng luồng. **Server không cam kết** rằng sau 60 giây request chắc chắn thành công.

### 5.2. Dạng HTTP-date

~~~http
HTTP/1.1 503 Service Unavailable
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
Content-Length: 0

~~~

Server dự kiến client đợi đến **09:05 GMT**. `Date` mô tả thời điểm tạo response; `Retry-After` mô tả thời điểm nên thử lại. Hai trường **không đồng nghĩa**.

Nếu đồng hồ client lệch xa đồng hồ server, việc tính khoảng chờ từ HTTP-date phải cẩn thận. Một client đáng tin có thể dùng thông tin thời điểm nhận response, `Date` và policy giới hạn thời gian thay vì tin tuyệt đối một giá trị ngày không được xác thực.

Nếu thời điểm `Retry-After` đã qua, ứng dụng có thể coi khoảng chờ thực tế đã hết nhưng **không nhất thiết retry ngay**: còn phải cân nhắc rate limit, backoff, phương thức request, mức tải, số lần thử và trạng thái hệ thống.

### 5.3. Những giá trị bất thường

| Giá trị nhận được | Đánh giá |
|---|---|
| `Retry-After: 0` | Giá trị delay hợp lệ; không tự đảm bảo gửi lại ngay là nên làm |
| `Retry-After: 15` | Khoảng chờ 15 giây |
| `Retry-After: Sun, 29 Nov 2026 09:05:00 GMT` | Dạng ngày HTTP |
| `Retry-After: -1` | **Không hợp lệ**: delay-seconds không âm |
| `Retry-After: 1.5` | **Không hợp lệ** theo dạng delay-seconds nguyên giây |
| `Retry-After: tomorrow` | Không phải cú pháp ngày HTTP hợp lệ |
| `Retry-After: 999999999999999999999` | Cần xử lý overflow/giới hạn policy; không cấp phát timer vô hạn |

Client phải kiểm tra cú pháp và có **giới hạn nội bộ** về độ trễ, tổng số lần thử, deadline và kích thước đầu vào. Không để một header tùy ý gây tràn số hoặc buộc chương trình ngủ vô thời hạn.

## 6. `Retry-After` thường gặp với những status nào?

### 6.1. `503 Service Unavailable`: tạm thời không phục vụ

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Cache-Control: no-store
Content-Length: 0

~~~

`503` thường nói server hiện không thể xử lý request do quá tải hoặc bảo trì tạm thời. `Retry-After` đưa ra gợi ý khi nào client **có thể** thử lại. Một server vẫn có thể trả `503` không kèm `Retry-After`; khi đó client cần backoff theo policy của mình.

Không đồng nhất `503` với mất kết nối TCP: đây là **HTTP response đã được nhận**. Lỗi timeout/kết nối thất bại trước khi nhận response là một tình huống khác, nơi client có thể không biết server đã xử lý request hay chưa.

### 6.2. `429 Too Many Requests`: bị giới hạn tần suất

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
~~~

`429` được định nghĩa bởi RFC 6585 để báo client đã gửi quá nhiều request trong khoảng thời gian nhất định. Response **có thể** có `Retry-After` để gợi ý khi nào nên thử lại. Không phải `429` nào cũng kèm trường này.

Khi gặp `429`:

- Dừng nhịp gọi API đang gây quá tải hoặc vượt quota.
- Tôn trọng hướng dẫn `Retry-After` hợp lệ cùng policy giới hạn client.
- Hợp nhất/backoff các request đồng loại thay vì tạo thêm luồng thử lại song song.
- Tìm hiểu quota/rate-limit contract của API; không giả định mỗi lần chờ xong sẽ được cấp quota vô hạn.

### 6.3. `3xx`: chờ trước khi follow redirect

HTTP cũng định nghĩa `Retry-After` trong các response redirect để nêu **thời gian tối thiểu user agent được yêu cầu chờ trước khi phát request được redirect** theo ngữ nghĩa của trường.

~~~http
HTTP/1.1 302 Found
Location: /maintenance-status
Retry-After: 45
Content-Length: 0

~~~

`Location` trả lời **đi đâu**; `Retry-After` trả lời **đợi bao lâu trước khi đi**. Client phải xử lý đồng thời redirect status, target URI, policy follow và thời gian chờ; không được bỏ mặc `Location` và POST lại URI cũ chỉ vì nhìn thấy `Retry-After`.

Trong thực tế, không phải HTTP client nào cũng tự thi hành mọi chi tiết `Retry-After` khi follow redirect. Nếu thời gian chờ là yêu cầu quan trọng của nghiệp vụ, ứng dụng cần kiểm soát rõ hành vi của client library.

### 6.4. Các status khác

Việc nhận một lỗi `408 Request Timeout`, một kết nối bị cắt hoặc một response `500` **không tự tạo ra quy tắc Retry-After**. Ứng dụng có thể có retry policy riêng, nhưng phải xét liệu request đã gây tác dụng phụ, có thể replay body và còn deadline hay không.

`Retry-After` cũng **không tự biến `202 Accepted` thành 503/429**. Nếu API dùng trường này làm gợi ý polling cho `202`, phải nói rõ trong hợp đồng ứng dụng; tránh dùng heuristic gửi lại request ban đầu.

## 7. Retry đúng: method, idempotency, giới hạn và backoff

Một lỗi nguy hiểm là “cứ gặp `503` hoặc `429` thì gửi lại nguyên request”. Việc gửi lại **không nhất thiết an toàn**, nhất là với request làm thay đổi trạng thái.

### 7.1. Safe và idempotent không phải một khái niệm

| Method | Đặc tính theo ngữ nghĩa HTTP | Tác động tới retry |
|---|---|---|
| `GET` | Safe và idempotent | Thường có thể retry để đọc, nhưng vẫn cần giới hạn và chống quá tải |
| `HEAD` | Safe và idempotent | Thường có thể retry, không kỳ vọng response content |
| `PUT` | Idempotent theo **intended effect** | Có thể retry trong một số điều kiện, nhưng vẫn cần kiểm tra precondition, payload và tác dụng phụ triển khai |
| `DELETE` | Idempotent theo ngữ nghĩa HTTP | Retry có thể đổi status `204`/`404`; không có nghĩa response luôn giống nhau |
| `POST` | Không idempotent theo mặc định | Có nguy cơ tạo lệnh/thanh toán/tác vụ trùng |
| `PATCH` | Không idempotent theo mặc định | Phụ thuộc định dạng patch và hợp đồng ứng dụng; có thể gây áp dụng lặp |

**Idempotent** nghĩa là nhiều request giống nhau có cùng *intended effect* như một request, không phải “không tạo log, không tốn tài nguyên hay luôn trả cùng status”. Đừng suy việc có thể retry chỉ từ tên method nếu ứng dụng không tuân thủ ngữ nghĩa.

### 7.2. POST và idempotency key của ứng dụng

Một endpoint thanh toán hoặc tạo đơn hàng nên hỗ trợ cơ chế chống xử lý trùng theo hợp đồng, ví dụ một idempotency key do client tạo:

~~~http
POST /payments HTTP/1.1
Host: api.example
Idempotency-Key: order-2026-00042
Content-Type: application/json
~~~

Đây là **ví dụ hợp đồng API**, không phải bảo đảm mọi server hỗ trợ `Idempotency-Key` hoặc cùng quy tắc. Server phải xác thực key, ràng buộc nó với chủ thể và payload, giới hạn thời gian hiệu lực, lưu trạng thái xử lý và trả kết quả nhất quán khi nhận lại. Không để client tự gắn một chuỗi rồi mặc định request đã trở thành idempotent.

Nếu client timeout sau khi POST, nó có thể **không biết server đã tạo tài nguyên chưa**. Hướng an toàn là tra cứu kết quả theo transaction ID/idempotency key hoặc cơ chế reconciliation trước khi quyết định gửi lại.

### 7.3. Backoff, jitter và deadline

Một client trưởng thành có thể kết hợp:

1. **`Retry-After` hợp lệ** từ server, nếu có.
2. **Exponential backoff**: tăng khoảng chờ khi liên tiếp thất bại.
3. **Jitter**: thêm độ ngẫu nhiên hợp lý để tránh tất cả client cùng thử lại tại một thời điểm.
4. **Maximum attempts** và **overall deadline**: không thử mãi.
5. **Giới hạn song song**: không để retry làm nhân lưu lượng đổ lên server.
6. **Circuit breaker hoặc load shedding**, nếu hệ thống cần.

Ví dụ chính sách minh họa:

~~~text
attempt = 1..4
clientBackoff = min(2^(attempt-1) seconds, 8 seconds)
serverHint = thời gian chờ từ Retry-After hợp lệ, nếu có
plannedWait = max(clientBackoff + jitter, serverHint)
if plannedWait vượt deadline hoặc giới hạn ứng dụng:
    dừng retry và trả kết quả lỗi có kiểm soát
~~~

Đây không phải công thức bắt buộc của HTTP. Mục đích là **không retry sớm hơn server gợi ý** nếu ứng dụng lựa chọn tuân thủ gợi ý, đồng thời bảo vệ giới hạn thời gian của client. Nếu server đưa thời điểm rất xa, ứng dụng có thể dừng và hiển thị thông báo thay vì giữ một tác vụ đang chạy vô hạn.

## 8. Các field hướng dẫn hành động tiếp theo khác

`Location` và `Retry-After` không phải hai trường duy nhất giúp client quyết định hành động. Một số response fields mô tả **khả năng** hoặc **liên hệ** để client lựa chọn bước tiếp theo.

| Field | Ngữ cảnh thường gặp | Thông tin cung cấp |
|---|---|---|
| `Link` | Phân trang, tài liệu, API hypermedia | URI và quan hệ liên kết như `next`, `prev`, `describedby` |
| `Allow` | `405 Method Not Allowed`, `OPTIONS` | Các method được hỗ trợ cho tài nguyên trong ngữ cảnh |
| `WWW-Authenticate` | `401 Unauthorized` | Authentication challenge; client cần credentials phù hợp |
| `Proxy-Authenticate` | `407 Proxy Authentication Required` | Challenge từ proxy thay vì origin |
| `Accept-Patch` | Khả năng xử lý PATCH | Các media type patch document mà tài nguyên chấp nhận |
| `Accept-Ranges` | Tải một phần biểu diễn | Đơn vị range request được server hỗ trợ, ví dụ `bytes` |
| `Content-Location` | Metadata biểu diễn | URI liên quan biểu diễn được gửi, **không tự là redirect** |

### 8.1. `Link`: “có liên kết” chứ không phải “hãy chuyển hướng ngay”

~~~http
HTTP/1.1 200 OK
Link: </products?page=3>; rel="next"
Link: </products?page=1>; rel="prev"
Content-Type: application/json
~~~

Response này mô tả các liên kết phân trang. Client có thể hiện nút “Trang tiếp” và “Trang trước”; không có status redirect, nên **không có lệnh HTTP mặc định tự follow `Link`**.

`Link` có cú pháp và tập relation type theo Web Linking (RFC 8288). Một quan hệ mới chỉ có ý nghĩa trong ngữ cảnh hợp đồng/đặc tả của API; đừng nhầm `rel="next"` với `Location` của `302`.

### 8.2. `Allow`: endpoint chấp nhận method nào?

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
Content-Length: 0

~~~

`Allow` nói resource hỗ trợ những method nào tại thời điểm response. Client có thể thay đổi cách thao tác, nhưng **không được tự biến một POST thay đổi dữ liệu thành GET** chỉ vì thấy `Allow: GET`. Hợp đồng và ngữ nghĩa nghiệp vụ vẫn cần được tôn trọng.

### 8.3. `WWW-Authenticate`: phải xác thực trước khi thử lại

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports"
Content-Length: 0

~~~

Khác `Retry-After`, `WWW-Authenticate` không nói “đợi x giây”; nó đưa ra **challenge** để client cung cấp credentials theo scheme. Việc lặp lại request y hệt không credentials có thể chỉ tạo thêm `401`. Cần xác thực token và quyền truy cập thay vì tăng số lần retry.

### 8.4. Thông tin của body cũng có thể hướng dẫn bước tiếp theo

Một response `409 Conflict` có thể cung cấp JSON lỗi với liên kết đến tài nguyên đang xung đột. Một `202 Accepted` có thể trả `statusUrl`. Một response `429` có thể kèm tài liệu quota trong body.

Các chỉ dẫn này phụ thuộc **media type và hợp đồng ứng dụng**. Phải parse `Content-Type`, kiểm tra status/body và không tự coi mọi URL trong JSON là lệnh điều hướng HTTP.

## 9. Redirect và Retry-After tương tác với cache như thế nào?

### 9.1. Redirect có thể được cache

`301 Moved Permanently` và `308 Permanent Redirect` có quy tắc cho phép cache theo ngữ nghĩa HTTP; trong nhiều hoàn cảnh chúng có thể được cache theo heuristic nếu không có quy định khác. Một proxy hoặc browser có thể tiếp tục sử dụng đích cũ đã được ghi nhớ sau khi server đổi cấu hình.

Ví dụ:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/items
Cache-Control: max-age=600
Content-Length: 0

~~~

`Cache-Control: max-age=600` hướng dẫn về **độ tươi khi lưu response**; nó **không** yêu cầu client chờ 600 giây rồi mới đi theo redirect. Muốn hướng dẫn thời gian chờ trước hành động redirect trong ngữ cảnh hợp lệ, server dùng `Retry-After`.

### 9.2. Retry-After không phải Cache-Control

| Field | Câu hỏi | Ví dụ |
|---|---|---|
| `Retry-After` | Khi nào client nên thử lại/follow redirect? | `Retry-After: 60` |
| `Cache-Control: max-age=...` | Response được coi là fresh tối đa bao lâu theo thuật toán cache? | `Cache-Control: max-age=60` |
| `Expires` | Mốc hết freshness của response theo quy tắc cache | `Expires: ... GMT` |
| `Date` | Thời điểm tạo thông điệp | `Date: ... GMT` |
| `Age` | Ước tính tuổi response khi được cache phục vụ | `Age: 30` |

Một response `503` có `Retry-After: 60` **không có nghĩa** mọi cache nên lưu response đó trong 60 giây; việc lưu trữ phải tuân theo cache semantics riêng và các chỉ thị response.

### 9.3. Redirect và Vary

Một dịch vụ có thể chọn đích redirect dựa trên các request fields như `Accept-Language`, `Accept` hoặc dấu hiệu biến thể khác. Nếu response redirect **có thể được lưu cache** và sự lựa chọn thực sự phụ thuộc field nào đó, cần đánh giá `Vary` tương ứng.

Ví dụ:

~~~http
HTTP/1.1 302 Found
Location: /vi/help
Vary: Accept-Language
Cache-Control: private, max-age=60
Content-Length: 0

~~~

`Vary: Accept-Language` giúp cache xét field yêu cầu khi đánh giá khả năng tái sử dụng redirect. Không dùng `Vary` thay authentication/authorization, và không gửi client này sang đường dẫn cá nhân của client khác.

## 10. An toàn khi xử lý Location: open redirect, SSRF và credentials

### 10.1. Open redirect ở phía server

Giả sử một endpoint tạo response như:

~~~text
Location: <giá trị từ tham số next do người dùng gửi>
~~~

Nếu ứng dụng chấp nhận bất kỳ URI nào, kẻ tấn công có thể tạo liên kết đăng nhập dẫn người dùng tới domain lừa đảo sau một bước redirect qua domain đáng tin. Nguy cơ này gọi là **open redirect**.

Biện pháp giảm rủi ro:

1. Ưu tiên đích **tương đối nội bộ** đã được kiểm tra hoặc danh sách host/scheme được phép.
2. Resolve và **chuẩn hóa URI** trước khi kiểm tra chính sách. Nhận diện cả `//attacker.example`, encoded path, port, fragment và các biến thể cú pháp.
3. Không dựng `Location` tuyệt đối từ `Host` hoặc `X-Forwarded-Host` không tin cậy; dùng public base URI/canonical host đã được xác thực.
4. Tránh đưa credentials hoặc token vào URI redirect; URL có thể xuất hiện trong history, log và referrer.

### 10.2. SSRF khi HTTP client ở backend tự follow Location

Một dịch vụ backend lấy URL từ nguồn không tin cậy rồi tự động follow redirect có thể bị dẫn tới endpoint nội bộ, loopback, địa chỉ quản trị hoặc dịch vụ metadata cloud, ngay cả khi URL ban đầu trông là domain bên ngoài.

Nếu ứng dụng thực sự cần tải URL từ bên ngoài:

- Xác thực **mỗi URI đích ở từng redirect hop** và giới hạn scheme, port, hostname, địa chỉ IP được phép.
- Chặn mạng riêng, loopback, link-local và đích quản trị theo policy; cân nhắc DNS rebinding và cách DNS thực tế được resolve khi kết nối.
- Giới hạn số redirect, thời gian, kích thước response và tổng lưu lượng.
- Không tự gửi cookies, Bearer token hoặc proxy credentials sang đích mới nếu không được ủy quyền.
- Không cho phép HTTP redirect chuyển sang giao thức ngoài phạm vi ứng dụng.

Không đủ nếu chỉ kiểm tra **URL đầu tiên** rồi mặc định tất cả `Location` tiếp theo đều an toàn.

### 10.3. Cross-origin redirect và Authorization

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/payments
Content-Length: 0

~~~

Nếu client đang gửi `POST` với `Authorization: Bearer ...`, `307` yêu cầu giữ method khi tự follow nhưng **không trao quyền chuyển Bearer token sang origin khác**. Client phải áp dụng chính sách bảo vệ credentials; nhiều HTTP library có xử lý an toàn mặc định ở một số kiểu chuyển hướng, song vẫn cần kiểm tra hành vi ở phiên bản/library đang dùng.

Chuyển từ `https://` sang `http://` có thể làm giảm bảo mật kênh; nhiều client không cho phép downgrade khi redirect tự động hoặc cần chính sách riêng. Đừng bật “follow mọi Location” cho request mang dữ liệu nhạy cảm.

### 10.4. Redirect loop và thiếu giới hạn

Hai route có thể trả redirect vòng:

~~~text
/login  -> /signin
/signin -> /login
~~~

Client cần **maximum redirects**, phát hiện vòng lặp khi phù hợp và deadline tổng. Nếu không, một request nhỏ có thể thành vô số request, chiếm kết nối và làm log khó đọc.

## 11. Java 11+: parse Location và Retry-After mà không gọi mạng

Java HTTP client có thể hỗ trợ redirect theo policy, nhưng trước tiên hãy xem cách đọc header và quyết định đúng một bước ở **bộ nhớ**. Ví dụ sau không thực hiện `send()` hoặc gọi server:

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;

public class NextStepHeadersDemo {
    private static final long MAX_WAIT_SECONDS = 3600;

    // Demo cú pháp Retry-After, giới hạn thời gian theo policy của ứng dụng.
    static long retryWaitSeconds(String raw, Instant receivedAt) {
        String value = raw.trim();

        if (value.matches("[0-9]+")) {
            try {
                return Math.min(Long.parseLong(value), MAX_WAIT_SECONDS);
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(
                    "Retry-After vượt giới hạn số nguyên", ex);
            }
        }

        try {
            Instant deadline = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            long seconds = Math.max(
                0, Duration.between(receivedAt, deadline).getSeconds());
            return Math.min(seconds, MAX_WAIT_SECONDS);
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Retry-After không hợp lệ", ex);
        }
    }

    public static void main(String[] args) {
        // Giả lập response 303 chứa Location tương đối.
        URI requestUri = URI.create(
            "https://api.example/v1/orders/17");
        HttpHeaders redirectHeaders = HttpHeaders.of(
            Map.of("Location", List.of("../orders/18")),
            (name, value) -> true
        );

        String location = redirectHeaders
            .firstValue("location").orElseThrow();
        URI resolved = requestUri.resolve(location);
        System.out.println(resolved);
        // https://api.example/v1/orders/18

        // Giả lập response 503 với Retry-After hai cách biểu diễn.
        HttpHeaders busyHeaders = HttpHeaders.of(
            Map.of("Retry-After", List.of("120")),
            (name, value) -> true
        );
        Instant receivedAt = Instant.parse("2026-11-29T09:00:00Z");
        long delay = retryWaitSeconds(
            busyHeaders.firstValue("retry-after").orElseThrow(),
            receivedAt
        );
        System.out.println(delay); // 120 (giây)

        long fromDate = retryWaitSeconds(
            "Sun, 29 Nov 2026 09:02:00 GMT", receivedAt);
        System.out.println(fromDate); // 120 (giây)
    }
}
~~~

Giải thích:

1. `requestUri.resolve(location)` **resolve cú pháp**, không kiểm chứng URI đích an toàn. Phải kiểm tra scheme, host, port, origin, quyền truy cập và chính sách redirect trước khi thực sự tạo request mới.
2. `HttpHeaders.firstValue` tìm tên field không phân biệt hoa–thường; giá trị `Location` vẫn phải parse như URI reference, không được tự hạ chữ.
3. `Retry-After` có **hai dạng khác nhau**; code minh họa parse một trường có giá trị, không phải parser đầy đủ cho mọi trường hợp header lặp/malformed.
4. Giới hạn `MAX_WAIT_SECONDS` là **policy của demo**. Trong hệ thống thật, nếu server gợi ý đợi lâu hơn deadline được phép, nên **dừng hoặc báo người dùng**, không tự retry sớm chỉ vì đã clamp xuống một giờ.
5. Với HTTP-date, cần xử lý đồng hồ lệch, response đi qua cache/proxy và các định dạng ngày cũ nếu thư viện cần hỗ trợ đầy đủ `HTTP-date` theo RFC. Parser `RFC_1123_DATE_TIME` phù hợp ví dụ IMF-fixdate.
6. Ví dụ không gọi mạng, không theo redirect và không ngủ. Việc quyết định retry phải dựa trên **method, status, idempotency và ngân sách thời gian** bên cạnh header.

### 11.1. Java HttpClient cho phép cấu hình chính sách redirect

~~~java
import java.net.http.HttpClient;

HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

`NEVER` hữu ích khi ứng dụng muốn tự thẩm định `Location` và credentials trước khi đi tới URI mới. Java còn có `NORMAL` và `ALWAYS` với chính sách follow khác nhau; chọn đúng theo nhu cầu và đọc tài liệu của phiên bản JDK đang dùng. Không mặc định thư viện sẽ tự tôn trọng `Retry-After` cho mọi status, hoặc sẽ replay được mọi request body.

## 12. Công cụ quan sát và quy trình debug

### 12.1. Xem response thô trước khi follow redirect

Ví dụ lệnh để học cách kiểm tra, dùng domain minh họa:

~~~bash
# Hiển thị status, headers và body; không tự follow Location.
curl -i https://api.example/old-path

# Chỉ lấy headers bằng HEAD (chú ý: HEAD khác GET).
curl -I https://api.example/old-path

# Chủ động follow redirect nhưng giới hạn số hop.
curl --location --max-redirs 5 -i https://api.example/old-path
~~~

Khi debug token, cookie hoặc body nhạy cảm, **không dùng verbose logs không kiểm soát**. Với request `POST` hoặc `PATCH` có tác dụng phụ, đừng bật tự follow/retry trước khi hiểu library sẽ thay method/replay body ra sao.

### 12.2. Khi response “không có dữ liệu như mong đợi”

Đọc theo thứ tự:

1. **Method và URL gốc**: GET/POST/PUT? URI có query, fragment, host, scheme nào?
2. **Status code**: `201`, `202`, `301`, `302`, `303`, `307`, `308`, `429` hay `503`?
3. **`Location`**: giá trị là URI reference nào? Resolve ra URI gì? Có chuyển origin hoặc downgrade scheme không?
4. **`Retry-After`**: số giây hay HTTP-date? Có hợp lệ, trong deadline, hoặc có lệch đồng hồ không?
5. **Hành động client dự kiến**: follow redirect, GET tài nguyên mới, poll status endpoint, thử lại request cũ hay dừng?
6. **Credentials và body**: có `Authorization`/`Cookie`? Body có thể replay? POST đã có tác dụng phụ chưa?
7. **Cache/proxy**: `Cache-Control`, `Vary`, redirect cache hoặc gateway có thay `Location` không?
8. **Giới hạn**: max redirects, max attempts, rate limit, tổng deadline, jitter và điều kiện từ bỏ.

### 12.3. Bảng triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| Client không đến URI mới dù nhận `302` | Không bật follow redirect hoặc chưa xử lý URI tương đối | Kiểm tra status, `Location`, redirect policy và URI resolution |
| POST biến thành GET sau redirect | `301`/`302` theo hành vi tương thích hoặc `303` | Nếu cần giữ method, xem `307`/`308` và khả năng replay |
| Upload lỗi sau `307` | Stream request body không tua lại được | Thiết kế body repeatability hoặc xử lý redirect trước upload |
| Redirect lặp vô hạn | Hai route trỏ qua lại hoặc proxy viết sai Location | Giới hạn hops, kiểm tra chain tại từng hop |
| API trả `201` nhưng client tự điều hướng không đúng | Xem `Location` như redirect | `201` nói tài nguyên đã tạo; client quyết định bước GET riêng |
| `202` dẫn tới tạo nhiều job | Client POST lại thay vì poll endpoint trạng thái | Dùng status URL theo hợp đồng, idempotency key nếu phù hợp |
| `429` vẫn spam API | Bỏ qua `Retry-After` hoặc retry tất cả request ngay lập tức | Backoff/jitter, quota, giới hạn attempts và thời gian |
| `503` có ngày Retry-After trong quá khứ | Sai lệch đồng hồ hoặc response cũ | Kiểm tra `Date`, cache, thời điểm nhận và policy |
| JSON lỗi “parse Retry-After” | Dùng split dấu phẩy cho HTTP-date | Parser phân biệt delta-seconds với HTTP-date |
| Token bị gửi sang domain lạ | Redirect cross-origin không được kiểm soát | Xác thực từng URI đích, không chuyển credentials vô điều kiện |
| Backend truy cập địa chỉ nội bộ không mong muốn | SSRF qua redirect chain | Chặn đích cấm sau mỗi redirect và tại lúc kết nối |
| Cache tiếp tục dùng URI redirect cũ | `301`/`308` hoặc chính sách freshness | Kiểm tra cache, headers và cách thu hồi redirect |

## 13. Bài tập thực hành có đáp án

### Bài A — `Location` với `201`

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

~~~

**Hỏi:** Client có bắt buộc tự thực hiện redirect như `302` không?

**Lời giải:** Không. `201` thông báo tài nguyên đã tạo; `Location` giúp nhận diện tài nguyên chính được tạo. Client có thể dùng URI ấy cho một request mới theo nhu cầu/hợp đồng ứng dụng, nhưng `201` không phải redirect status.

### Bài B — POST nhận `303`

~~~http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

~~~

**Hỏi:** Sau POST tạo đơn, client nên lấy kết quả bằng method nào khi theo chỉ dẫn `303`?

**Lời giải:** Trong mô hình thông thường, dùng **GET** tới `/orders/42` để truy xuất biểu diễn của kết quả. Không gửi lại POST body tới URI mới như một lần tạo đơn thứ hai.

### Bài C — POST nhận `307`

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Content-Length: 0

~~~

**Hỏi:** Có được tự đổi POST thành GET không? Có nên tự follow khi body là stream một lần?

**Lời giải:** Khi tự follow `307`, **không được tự đổi method**. Nhưng client vẫn cần khả năng replay body và policy tránh lặp tác dụng phụ; với stream một lần, có thể phải dừng hoặc thiết kế lại luồng.

### Bài D — URI tương đối

Request URI là `https://api.example/v1/orders/17`; response có:

~~~http
Location: ../orders/18
~~~

**Hỏi:** URI đích sau resolve là gì?

**Lời giải:** `https://api.example/v1/orders/18`. Phải dùng URI resolution theo chuẩn, không nối thẳng hai chuỗi.

### Bài E — Network-path reference

Request ban đầu dùng HTTPS và response có:

~~~http
Location: //auth.example/login
~~~

**Hỏi:** Có thể coi đây là cùng origin vì thiếu `https:` không?

**Lời giải:** Không. URI reference này kế thừa scheme `https` nhưng đổi authority sang `auth.example`. Đích mới là `https://auth.example/login`, có thể là **cross-origin**; cần kiểm tra credentials và redirect policy.

### Bài F — Retry-After dạng số

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 90
Content-Length: 0

~~~

**Hỏi:** Con số 90 có đơn vị gì? Có bảo đảm lần gọi sau thành công không?

**Lời giải:** Là **90 giây** sau khi nhận response, không phải mili giây. Đây là gợi ý chờ, không phải bảo đảm quota đã được cấp hoặc request sẽ thành công.

### Bài G — Retry-After dạng ngày có dấu phẩy

~~~http
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
~~~

**Hỏi:** Dùng `split(",")` có cho ra hai thời hạn hợp lệ không?

**Lời giải:** Không. Đây là **một HTTP-date**; dấu phẩy nằm trong cú pháp ngày. Phải parse toàn bộ ngày, đánh giá lệch đồng hồ và deadline.

### Bài H — Location và Retry-After cùng có mặt

~~~http
HTTP/1.1 302 Found
Location: /maintenance-status
Retry-After: 60
Content-Length: 0

~~~

**Hỏi:** Client đang được hướng dẫn làm gì?

**Lời giải:** `Location` chỉ URI redirect; `Retry-After` đề nghị chờ ít nhất khoảng một phút trước khi phát request được redirect theo ngữ nghĩa của trường. Không tự lặp request gốc rồi bỏ qua redirect status.

### Bài I — `202 Accepted` với statusUrl

API trả:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"statusUrl":"/jobs/42","state":"queued"}
~~~

**Hỏi:** Client có nên POST lại `/exports` ngay để kiểm tra công việc?

**Lời giải:** Không. Nếu hợp đồng API cung cấp `statusUrl`, client nên dùng **GET endpoint trạng thái** theo chính sách polling, không tự tạo job mới. `202` không bảo đảm việc đã hoàn thành.

### Bài J — `Link` khác `Location`

~~~http
HTTP/1.1 200 OK
Link: </catalog?page=2>; rel="next"
Content-Type: application/json
~~~

**Hỏi:** Đây có phải redirect HTTP tự động tới trang 2?

**Lời giải:** Không. `Link` mô tả quan hệ “next” để client khám phá hoặc hiển thị điều hướng; status `200` không phải redirect. Việc đi trang 2 là hành động ứng dụng.

### Bài K — `Retry-After` với POST thanh toán

Một client POST lệnh thanh toán rồi nhận timeout; trước đó trong phiên khác từng gặp `503 Retry-After: 10`.

**Hỏi:** Có nên mặc định POST lại sau 10 giây?

**Lời giải:** Không. Timeout khiến client có thể không biết thao tác đã xảy ra chưa; `Retry-After` từ một response khác không tự cho phép replay POST. Cần transaction ID, idempotency contract hoặc truy vấn trạng thái trước khi thử lại.

### Bài L — `Cache-Control` hay `Retry-After`?

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/catalog
Cache-Control: max-age=600
Content-Length: 0

~~~

**Hỏi:** Có phải client chờ 600 giây rồi mới follow redirect?

**Lời giải:** Không. `max-age=600` liên quan **cache freshness**, không phải thời gian trì hoãn redirect. `Retry-After` mới có ngữ nghĩa thời điểm chờ trước hành động redirect khi được sử dụng.

### Bài M — Redirect sang origin khác

Client có Bearer token cho `https://api.example`, nhận:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

**Hỏi:** Có nên tự sao chép `Authorization` và body POST sang origin mới?

**Lời giải:** Không tự động. `307` quy định giữ method khi follow nhưng không cấp quyền tiết lộ token hoặc body sang origin khác. Phải kiểm tra URI đích, audience/token scope, body repeatability và chính sách tin cậy; có thể cần dừng thay vì follow.

### Bài N — `304` có phải redirect?

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v3"
Cache-Control: max-age=60

~~~

**Hỏi:** Vì `304` thuộc nhóm `3xx`, client có nên tìm `Location` rồi chuyển URI?

**Lời giải:** Không. `304` xác nhận điều kiện cache; nó không mang content và **không phải redirect** như `302`/`307`. Client/cache cập nhật hoặc dùng biểu diễn đã lưu theo quy tắc HTTP.

## 14. Checklist triển khai cho client, server và proxy

### 14.1. Client

1. Đọc status trước khi diễn giải `Location` hoặc `Retry-After`.
2. Resolve `Location` bằng URI parser chuẩn; xác thực target **ở mỗi hop**, tránh loop và cross-origin credential leak.
3. Áp dụng ma trận method cho `301`/`302`/`303`/`307`/`308`; kiểm tra khả năng replay body.
4. Phân biệt `Retry-After` dạng delta-seconds và HTTP-date; kiểm tra cú pháp, đồng hồ và policy giới hạn.
5. Chỉ retry request có ngữ nghĩa an toàn/idempotency được thiết kế đúng.
6. Áp dụng backoff, jitter, max attempts và deadline.
7. Không tự động poll một `statusUrl` của `202` nếu chưa biết hợp đồng API và cách xác định công việc.

### 14.2. Server

1. Chọn đúng status: `201` để báo đã tạo tài nguyên, `202` cho tác vụ được nhận nhưng chưa hoàn tất, `303` để hướng tới biểu diễn khác, `307`/`308` khi cần giữ method trong redirect.
2. Dùng `Location` với URI đúng cú pháp, URI đích được kiểm tra và tránh open redirect.
3. Chỉ dùng `Retry-After` khi có ý nghĩa về thời gian; giá trị là **giây nguyên không âm** hoặc **HTTP-date hợp lệ**.
4. Tránh cho client hiểu nhầm “retry POST là vô hại”; cung cấp trạng thái công việc và idempotency contract khi cần.
5. Định nghĩa rõ rate-limit, backoff, polling và quyền truy cập vào URI tiếp theo.
6. Thiết lập `Cache-Control`/`Vary` thích hợp đối với redirect và response cá nhân hóa.

### 14.3. Proxy/gateway

1. Không thay đổi `Location` một cách sai cú pháp; nếu rewrite host/scheme, cần cấu hình trust boundary và public origin.
2. Không tự chuyển Bearer token/cookie đến đích redirect khác origin khi không có quyền.
3. Cần nhất quán cách xử lý method, status và body khi chuyển HTTP/1.1 ↔ HTTP/2/3.
4. Không coi `Retry-After` là hướng dẫn cache response, và không bỏ qua `Cache-Control` khi lưu redirect.
5. Giám sát chuỗi redirect, 429/503 bursts và retry storms.

## 15. Tổng kết và tài liệu tham khảo

Ghi nhớ ba mô hình:

~~~text
REDIRECT
Request A -> 303/307/308 + Location -> Request B (theo quy tắc method)

RETRY
Request A -> 429/503 + Retry-After -> chờ theo policy -> có thể thử lại A

ASYNC WORK
POST /jobs -> 202 + status URL theo hợp đồng -> GET /jobs/{id} -> kết quả
~~~

**`Location` trả lời “đi đâu?”, `Retry-After` trả lời “đợi bao lâu?”, còn status/method và hợp đồng ứng dụng quyết định “có nên đi hoặc thử lại hay không?”.** Một client an toàn không tự động làm mọi thứ chỉ vì nhận được header; nó phải bảo vệ credentials, giới hạn truy cập mạng, tránh lặp tác dụng phụ và tuân thủ cache/redirect semantics.

Nguồn tiêu chuẩn:

- [RFC 9110 — HTTP Semantics, mục 10.2.2: Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2): cú pháp URI reference và ý nghĩa của Location.
- [RFC 9110 — mục 10.2.3: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): hai dạng giá trị delay-seconds/HTTP-date và ngữ cảnh sử dụng.
- [RFC 9110 — mục 15.3: Successful 2xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3): `201 Created` và `202 Accepted`.
- [RFC 9110 — mục 15.4: Redirection 3xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4): `301`, `302`, `303`, `304`, `307` và `308`.
- [RFC 9110 — mục 15.6.4: 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4): gợi ý retry khi tạm không phục vụ.
- [RFC 6585 — mục 4: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): phản hồi giới hạn tần suất và Retry-After.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): cú pháp URI reference và giải quyết tham chiếu tương đối.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): `Link` và các quan hệ liên kết.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache redirect, `Cache-Control`, `Vary` và freshness.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): đóng khung, trường HTTP và phiên bản giao thức.
