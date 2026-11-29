# 408 Request Timeout và 429 Too Many Requests: thời gian chờ và giới hạn tải

Khi một HTTP request không hoàn tất như mong đợi, client có thể thấy thông báo **timeout**, **quá nhiều request**, hoặc chỉ đơn giản là một lỗi kết nối. Hai mã trạng thái thường bị nhầm trong nhóm này là **`408 Request Timeout`** và **`429 Too Many Requests`**. Chúng đều có thể khiến client cân nhắc gửi lại request, nhưng **nguyên nhân hoàn toàn khác nhau**:

- **`408 Request Timeout`:** Server **không nhận được một thông điệp request hoàn chỉnh trong khoảng thời gian nó sẵn sàng chờ**. Trọng tâm là **thời gian chờ hoàn tất request đang đến server**.
- **`429 Too Many Requests`:** Client, tài khoản, token hoặc một nhóm request đã **vượt giới hạn tần suất được server áp dụng**. Trọng tâm là **số lượng/tốc độ request**, không phải request riêng lẻ gửi quá chậm.

Hai trạng thái này thuộc chương **Mã trạng thái** của mô-đun nền tảng HTTP request–response. Để xử lý đúng, cần xem **URL, method, request headers, request body, response status, response headers, response body, phiên bản giao thức và kết nối**. Đặc biệt, phải tách **HTTP response có status `408`** khỏi **timeout phía client khi chưa nhận được HTTP response nào**.

> **Ghi nhớ:** `408` nói *server không chờ thêm để nhận đủ request*. `429` nói *server đã nhận nhiều request hơn mức cho phép*. Còn một Promise `fetch()` bị timeout **không tự chứng minh server đã trả `408`**.

## 1. Bảng đối chiếu nhanh

| Câu hỏi | `408 Request Timeout` | `429 Too Many Requests` |
|---|---|---|
| Bản chất | Không nhận đủ **request message** trong thời gian server chờ | Vượt **giới hạn tốc độ/tần suất** request |
| Lớp cần kiểm tra | Đường truyền, gửi headers/body, idle timeout, cấu hình server/gateway | Rate limiter, quota, token/IP/user, window, concurrency/policy |
| Request có thể đã được server nhận đủ chưa? | Theo ý nghĩa `408`, **chưa nhận hoàn chỉnh** tại nơi phát response | Thường server đã đủ dữ liệu để áp dụng chính sách đếm/giới hạn; không có cam kết về mọi tầng xử lý |
| Header response đáng chú ý | `Connection: close` với HTTP/1.1 khi phù hợp | `Retry-After` nếu server đưa hướng dẫn chờ |
| Retry có tự động an toàn không? | Chỉ sau khi xét method, trạng thái thực thi, khả năng gửi lại body | Chỉ sau khi xét quota, thời gian chờ, method và idempotency |
| Có nghĩa server bị lỗi nội bộ không? | **Không nhất thiết** | **Không nhất thiết** |
| Có nghĩa request body quá lớn không? | Không; vấn đề là thời gian nhận request | Không; vấn đề là tần suất request |
| Mã chuẩn tham khảo | RFC 9110, `408 | RFC 6585, `429 |

Một lời giải ngắn cho client:

```text
HTTP 408  -> kiểm tra request có được gửi hoàn chỉnh không,
             mạng/connection/timeout ra sao và có an toàn để thử lại?

HTTP 429  -> kiểm tra giới hạn/quota, Retry-After và nhịp gửi;
             giảm tốc hoặc chờ thay vì gửi lại ngay.
```

**Không nên dùng chung một nhánh “retry ngay khi lỗi” cho tất cả `4xx`.** `408` và `429` có những cách khôi phục khác nhau, và cả hai đều cần cân nhắc an toàn khi request có tác dụng phụ.

## 2. Một HTTP request diễn ra qua những giai đoạn nào?

Ví dụ client gửi một tệp bằng HTTP/1.1:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[1.048.576 byte nội dung nhị phân]
```

Trong thực tế, request có thể đi qua nhiều giai đoạn:

1. **Chuẩn bị kết nối:** DNS, TCP, TLS hoặc thiết lập HTTP/2/HTTP/3 khi cần.
2. **Gửi HTTP headers:** Method, URI, `Host`/`:authority` và metadata của nội dung.
3. **Gửi HTTP body:** Tải dữ liệu lên, có thể theo nhiều lần ghi hoặc nhiều frame.
4. **Server nhận và xử lý:** Kiểm tra cú pháp, xác thực, giới hạn, handler ứng dụng.
5. **Server gửi response:** Status code, response headers và body nếu có.
6. **Client đọc response:** Có thể xảy ra redirect, cache, retry hoặc hiển thị kết quả.

**`408` liên quan chủ yếu đến việc server chờ hoàn tất bước nhận request**. Nếu server đã nhận đủ request và xử lý logic quá lâu, kết quả timeout ở một gateway thường có ngữ nghĩa khác, chẳng hạn **`504 Gateway Timeout`**. **`429`** thường đến từ một cơ chế kiểm soát lưu lượng khi server/gateway quyết định request đã vượt chính sách.

### Nhận ra response thật trong HTTP/1.1

```http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

```

Và:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"title":"Rate limit exceeded","status":429}
```

Hai status line này thuộc **response từ server**. Chúng khác với thông báo của thư viện như `TimeoutError` hoặc `HttpTimeoutException`: ngoại lệ từ thư viện có thể xuất hiện khi **không có bất kỳ HTTP response hợp lệ nào đến client**.

## 3. `408 Request Timeout`: server không nhận đủ request kịp thời

Theo RFC 9110, `408 Request Timeout` cho biết server **không nhận được một request message hoàn chỉnh** trong thời gian mà nó chuẩn bị chờ. Một server có thể đặt giới hạn thời gian đọc headers hoặc body để không giữ mãi kết nối chậm/bỏ dở.

### Tình huống 1 — Client gửi body quá chậm

Giả sử server cho phép 15 giây để nhận request theo chính sách. Client gửi headers khai báo có body, bắt đầu upload nhưng kết nối chậm đến mức server không nhận đủ nội dung đúng hạn:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 1048576

[chỉ một phần dữ liệu đã đến server; client tạm ngừng]
```

Minh họa này **không phải thông điệp HTTP hoàn chỉnh**: dòng trong ngoặc vuông chỉ diễn giải dữ liệu chưa được truyền đủ. Nếu server quyết định không chờ thêm, nó có thể gửi:

```http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

```

Ở đây, `408` không nói rằng tệp **quá lớn**. Nếu server từ chối vì nội dung vượt giới hạn kích thước, mã chuyên biệt thường là **`413 Content Too Large`**. `408` nói về **thời gian chờ hoàn tất request**, bất kể request có kích thước cụ thể nào.

### Tình huống 2 — Kết nối đã mở nhưng chưa gửi đủ request

Một client có thể mở HTTP/1.1 connection, rồi không gửi headers hoặc body kịp thời. Server áp dụng timeout để tránh tiêu tốn socket và tài nguyên vô hạn. Một số server có thể gửi `408` và đóng kết nối; server khác có thể đơn giản **đóng kết nối mà client không đọc được response `408`**. Không được suy ra mọi idle socket bị đóng đều đi kèm mã `408`.

Trong log, cần phân biệt các cấu hình thời gian:

| Loại timeout | Ý nghĩa | Có nhất thiết là HTTP `408`? |
|---|---|---|
| **Request header timeout** | Giới hạn thời gian nhận headers của request | Có thể phát `408` nếu server còn khả năng gửi response |
| **Request body/read timeout** | Giới hạn thời gian nhận đủ body/luồng request | Có thể phát `408` |
| **Keep-alive idle timeout** | Kết nối nhàn rỗi giữa các request quá lâu | Có thể đóng socket mà **không có response**; một số triển khai phát `408` |
| **Client-side deadline** | Client hết thời gian chờ kết quả của request | Có thể **không có HTTP response**, không phải tự động `408` |
| **Upstream/gateway timeout** | Proxy không nhận kịp response từ upstream | Có thể là **`504 Gateway Timeout`**, không phải `408` |

Giá trị timeout cụ thể **không do mã `408` quy định**; nó phụ thuộc server, gateway, load balancer, giao thức và cấu hình sản phẩm.

### `Connection: close` trong HTTP/1.1

RFC 9110 nêu server **nên** gửi connection option `close` trong response `408` trên HTTP/1.1, vì server đã quyết định không tiếp tục chờ trên kết nối đó:

```http
HTTP/1.1 408 Request Timeout
Connection: close
Content-Length: 0

```

Client không nên cố dùng lại một connection đã đóng. Nếu request đang gửi dở và ứng dụng quyết định thử lại, nó cần dùng **một kết nối/luồng trao đổi mới thích hợp**.

**Lưu ý phiên bản:** `Connection` và các connection-specific headers **không được dùng theo cùng cách trong HTTP/2 hoặc HTTP/3**. HTTP/2/HTTP/3 có cơ chế quản lý stream/kết nối riêng; không sao chép nguyên response `Connection: close` sang HTTP/2/3. Tuy nhiên ý nghĩa của status `408` vẫn thuộc HTTP Semantics.

### `408` không bắt buộc server phải gửi JSON

Response `408` có thể có body giải thích, nhưng **body không bắt buộc**. Một gateway có thể trả trang HTML, một API có thể trả Problem Details và một server có thể chỉ gửi headers rồi đóng connection. Client phải kiểm tra `Content-Type` trước khi parse body, không mặc định tất cả `408` có JSON.

## 4. `429 Too Many Requests`: giới hạn tốc độ truy cập

`429 Too Many Requests` được định nghĩa trong RFC 6585 và biểu thị user/client đã gửi **quá nhiều request trong một khoảng thời gian nhất định**. Đây là một trong những cách server bảo vệ tài nguyên, phân chia quota hợp lý và tránh một client chiếm hết năng lực xử lý.

### Ví dụ — API cho phép 100 request/phút

Giả sử API công bố mỗi access token được phép **100 request trong một cửa sổ một phút**. Client gửi quá ngưỡng:

```http
GET /api/products?page=8 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json

```

Server có thể trả:

```http
HTTP/1.1 429 Too Many Requests
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "Đã vượt giới hạn yêu cầu trong cửa sổ hiện tại."
}
```

`Retry-After: 30` hướng dẫn client **chờ khoảng 30 giây** trước khi thử request mới. Nó **không đảm bảo** quota sau thời gian ấy chắc chắn đủ, bởi các client khác có thể dùng cùng token, hoặc hệ thống còn giới hạn khác.

### Ai bị giới hạn?

RFC 6585 **không quy định cách server nhận diện user hoặc đếm request**. Một hệ thống có thể áp dụng:

| Phạm vi giới hạn | Ví dụ | Điều cần lưu ý |
|---|---|---|
| **Access token/API key** | 100 request/phút/token | Nhiều thiết bị dùng chung token có thể ảnh hưởng nhau |
| **Tài khoản/tổ chức** | 10.000 request/giờ/tổ chức | Nhiều dịch vụ cùng chia sẻ một quota |
| **Địa chỉ IP hoặc mạng** | 300 request/phút/IP | NAT hoặc proxy có thể khiến nhiều người chung IP |
| **Endpoint/method** | Tạo báo cáo: 5 request/phút; đọc danh sách: 100/phút | `POST` tốn tài nguyên có thể có giới hạn riêng |
| **Toàn hệ thống/khu vực** | Áp dụng tạm thời khi lưu lượng tăng mạnh | Các client khác nhau cùng có thể nhận `429` |
| **Nhiều mức kết hợp** | Theo token và theo tổ chức | Hết một giới hạn dù giới hạn khác còn dư |

Do đó, **`429` không chứng minh client gửi request sai cú pháp**, và cũng không tự cho biết quota được tính theo IP hay token. Hãy dựa vào tài liệu API, response headers hoặc mã lỗi riêng có cấu trúc khi hệ thống cung cấp.

### Rate limiting và concurrency limiting

**Rate limit** kiểm soát số request trong một khoảng thời gian hoặc tốc độ trung bình; **concurrency limit** kiểm soát số request/tác vụ **đang chạy đồng thời**. Một API có thể áp dụng cả hai. Khi vượt chính sách, status cụ thể là quyết định thiết kế; **`429`** thường diễn đạt giới hạn tần suất, còn một hệ thống quá tải tạm thời có thể dùng **`503 Service Unavailable`**.

Client không được suy đoán “`429` chỉ xảy ra sau đúng 100 request” hay “mỗi request `429` đều cần chờ 60 giây”. Tốc độ có thể được tính bằng **fixed window, sliding window, token bucket, leaky bucket** hoặc các cơ chế khác.

## 5. `Retry-After`: chờ bao lâu và đọc giá trị ra sao?

`Retry-After` là header HTTP tiêu chuẩn giúp server chỉ dẫn client **nên chờ bao lâu** trước khi gửi một request tiếp theo. Với `429`, server **có thể** gửi header này; nó **không phải trường bắt buộc của mọi response `429`**.

### Dạng 1 — Số giây không âm

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 120
Content-Length: 0

```

Giá trị `120` nghĩa là **delta-seconds = 120 giây**. Không có đơn vị `ms` hoặc `s` trong giá trị. `Retry-After: 0` về cú pháp biểu diễn không yêu cầu chờ thêm thời gian, nhưng client vẫn cần xem chính sách backoff/quota để tránh vòng lặp quá nhanh.

### Dạng 2 — Thời điểm tuyệt đối theo HTTP-date

```http
HTTP/1.1 429 Too Many Requests
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
Content-Length: 0

```

Trong ví dụ, server hướng dẫn chờ tới **09:05:00 GMT**, tức khoảng 5 phút tính từ `Date`. Vì client và server có thể lệch đồng hồ, một client tốt nên xét `Date` và tình trạng thực tế, không giả định đồng hồ local tuyệt đối chính xác. Header `Retry-After` không có nghĩa request đã được đưa vào hàng đợi để hoàn tất sau thời điểm đó.

### `Retry-After` cũng có thể xuất hiện ở status khác

`Retry-After` có ý nghĩa với một số response khác, ví dụ:

- **`503 Service Unavailable`:** Hướng dẫn chờ trong tình huống dịch vụ chưa sẵn sàng.
- **`3xx` redirect:** Có thể chỉ ra thời gian tối thiểu cần chờ trước khi tự thực hiện request chuyển hướng.
- **`413 Content Too Large`:** Nếu nguyên nhân giới hạn kích thước mang tính tạm thời, server nên có thể hướng dẫn chờ theo ngữ nghĩa áp dụng.

Vì vậy, **không xem sự xuất hiện của `Retry-After` là bằng chứng response phải là `429`**. Ngược lại, client nhận `429` mà **không có `Retry-After`** vẫn phải kiểm soát retry thay vì gửi lại liên tục.

### Phân biệt `Retry-After` với quota metadata

Một số API gửi các headers về giới hạn, số lượt còn lại và thời điểm reset, ví dụ các trường do API công bố như `X-RateLimit-Limit` hoặc `X-RateLimit-Remaining`:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 25
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 0
Cache-Control: no-store
Content-Length: 0

```

Các header có tiền tố `X-RateLimit-*` ở ví dụ là **quy ước của API minh họa**, **không phải fields bắt buộc của `429`**. Chúng có thể bổ sung ngữ cảnh, nhưng client cần đọc tài liệu để biết quota tính theo đơn vị/thời gian nào. **`Retry-After` trực tiếp diễn đạt thời gian chờ gợi ý**, còn metadata giới hạn có thể mô tả một cửa sổ quota cụ thể; các con số không nhất thiết hoàn toàn tương ứng nếu hệ thống có nhiều lớp giới hạn.

## 6. So sánh `408` và `429` với các lỗi timeout/quá tải khác

| Mã hoặc tình trạng | Ai đang chờ/giới hạn điều gì? | Phản ứng cần cân nhắc |
|---|---|---|
| **`408 Request Timeout`** | Server không nhận **đủ request message** kịp thời | Kiểm tra kết nối, upload và retry an toàn |
| **`429 Too Many Requests`** | Request **vượt rate limit/quota** | Đọc `Retry-After`, giảm nhịp, giới hạn concurrency |
| **`503 Service Unavailable`** | Server chưa thể phục vụ, thường do bảo trì/quá tải tạm thời | Backoff, theo `Retry-After` nếu có, cân nhắc circuit breaker |
| **`504 Gateway Timeout`** | Gateway/proxy **không nhận kịp response từ upstream** | Kiểm tra upstream, thời gian xử lý, retry có kiểm soát |
| **`502 Bad Gateway`** | Gateway nhận response không hợp lệ từ upstream | Phân tích upstream/proxy; không quy là client gửi chậm |
| **`413 Content Too Large`** | Request content vượt giới hạn server chấp nhận | Giảm body/chia tải theo hợp đồng API |
| **`431 Request Header Fields Too Large`** | Header fields của request quá lớn | Giảm cookie/token/header, sửa cấu hình phù hợp |
| **Client-side timeout/abort** | Client tự hết hạn chờ hoặc hủy request | Có thể **không có HTTP response**, cần xác định request đã chạy chưa |

### Một gateway có thể gây nhầm như thế nào?

Giả sử client gửi request đến proxy trước ứng dụng:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Application
    C->>G: POST /api/reports
    G->>A: Chuyển tiếp request đầy đủ
    Note over A: Worker xử lý lâu, chưa có response
    G-->>C: 504 Gateway Timeout
    Note over C,A: Không suy ra chắc ứng dụng đã hủy tác vụ
```

Nếu gateway đã **chuyển request hoàn chỉnh** đến ứng dụng và **đang chờ upstream response**, ngữ nghĩa `504` thường phù hợp hơn `408`. Nếu gateway **chưa nhận đủ request từ client**, `408` có thể phù hợp. Nếu gateway **chủ động giới hạn lượng request**, `429` có thể xuất hiện ngay mà request không đi đến ứng dụng.

### `504` cũng không bảo đảm công việc đã dừng

Ngay cả khi client nhận `504`, upstream có thể vẫn đang xử lý hoặc thậm chí đã thực hiện thao tác trước khi gateway timeout. Với thao tác `POST` có tác dụng phụ, **không retry mù quáng**: cần idempotency key hoặc cơ chế đối chiếu kết quả nếu API hỗ trợ.

## 7. Retry: đọc status trước, xét tính an toàn sau

**Retry** là gửi một HTTP request mới sau khi lần trước không đạt kết quả mong muốn. Retry có thể giúp vượt qua lỗi tạm thời nhưng cũng có thể tạo **tác dụng phụ trùng lặp** hoặc khiến hệ thống đang quá tải càng tệ hơn.

### Idempotent method là gì?

HTTP định nghĩa một method là **idempotent** nếu tác động dự định lên server của nhiều request giống nhau **tương đương một request duy nhất**. Các method thông dụng:

| Method | Idempotent theo HTTP? | Ví dụ tác động khi retry |
|---|---|---|
| **`GET`** | Có; còn là safe method | Thường có thể thử lấy lại representation |
| **`HEAD`** | Có; safe | Kiểm tra metadata lần nữa |
| **`PUT`** | Có về **hiệu ứng dự định** | Đặt tài nguyên về cùng trạng thái yêu cầu, dù response có thể khác |
| **`DELETE`** | Có về **hiệu ứng dự định** | Tài nguyên vẫn bị xóa, dù lần 2 có thể `404` |
| **`POST`** | **Không mặc định idempotent** | Có thể tạo thêm đơn hàng, thanh toán hoặc tác vụ |
| **`PATCH`** | Không mặc định idempotent | Tùy dạng patch và hợp đồng API |

**Idempotent không đồng nghĩa luôn an toàn để retry vô điều kiện.** Request có thể có tiền điều kiện `If-Match`, body stream chỉ đọc được một lần, token hết hạn, hoặc phát sinh side effects ngoài mô hình trạng thái đích. Đặc biệt, “có thể thử lại” còn tùy chính sách của client và server.

### Nếu nhận được `408`

RFC 9110 cho biết nếu client còn một request đang truyền dở, nó **có thể lặp request đó trên kết nối mới**. Nhưng để thực hiện an toàn, client phải biết:

1. Request đã được server nhận/áp dụng đến đâu trong kiến trúc nhiều tầng?
2. Method có idempotent không, và body có thể phát lại nguyên vẹn không?
3. Kết nối/luồng cũ đã đóng chưa và client có đang gửi trùng song song không?
4. Nếu là `POST`, API có hỗ trợ **idempotency key** hoặc kiểm tra kết quả trước khi thử lại không?

Đừng suy ra một **timeout phía client không có response** tương đương việc **đã nhận `408`**. Trong trường hợp không có response, client biết ít hơn và cần thận trọng hơn.

### Nếu nhận được `429`

Client nên ưu tiên **chờ theo `Retry-After` nếu có**, sau đó chỉ retry với **giới hạn số lần và tổng thời gian**. Nếu không có chỉ dẫn chờ, dùng exponential backoff và jitter hợp lý; không gửi lại ngay vì một `429` là tín hiệu server đang muốn **giảm lưu lượng**.

Một cơ chế retry đúng cần giới hạn:

- **Số lần thử lại:** Không lặp vô hạn.
- **Tổng deadline:** Không giữ UI hay worker chờ mãi.
- **Độ dài chờ tối đa:** Không ngủ một khoảng thời gian khổng lồ chỉ do một header bất thường.
- **Tốc độ toàn ứng dụng:** Nhiều request cùng thất bại phải được điều phối; retry riêng từng request có thể gây “thundering herd”.
- **An toàn nghiệp vụ:** Với `POST`/`PATCH` có tác dụng phụ, chỉ retry khi hợp đồng API bảo đảm hoặc có cơ chế idempotency.

## 8. Backoff, jitter và điều phối quota

### Exponential backoff

Một chính sách đơn giản khi **không có `Retry-After`**:

```text
Lần 1 bị 429: chờ khoảng 1 giây
Lần 2 bị 429: chờ khoảng 2 giây
Lần 3 bị 429: chờ khoảng 4 giây
Lần 4 bị 429: chờ khoảng 8 giây
...
Giới hạn tối đa, ví dụ 30 giây, và dừng sau số lần thử quy định.
```

Đây chỉ là **ví dụ lựa chọn tham số**, không phải công thức do RFC 6585 bắt buộc. Nếu server đã gửi một `Retry-After` hợp lệ, client nên **tôn trọng hướng dẫn này**, không tự rút ngắn xuống vài mili-giây.

### Jitter: tránh mọi client thử lại cùng lúc

Nếu một nghìn client cùng nhận `429` và tất cả ngủ đúng 30 giây, tất cả có thể **đánh thức cùng lúc** và lại gây quá tải. **Jitter** thêm độ ngẫu nhiên có kiểm soát vào thời điểm retry. Ví dụ:

```text
baseDelay = min(maxDelay, 2^attempt * initialDelay)
retryDelay = random(0, baseDelay)
```

Với hướng dẫn `Retry-After`, jitter nên được thêm theo cách **không khiến client gửi sớm hơn thời gian chờ tối thiểu được chỉ dẫn**. Trong ứng dụng nhiều worker, nên có **shared rate limiter hoặc queue** để giảm tổng nhịp gọi API, thay vì để mỗi worker tự retry mà không biết quota chung.

### 429 không phải lời mời “chạy song song để nhanh hơn”

Nếu API cho phép 100 request/phút/token, tăng từ 5 lên 50 kết nối song song có thể chỉ khiến hệ thống nhận nhiều `429` hơn. Điều cần làm là **lập lịch theo quota**: xếp hàng, gom lô nếu API hỗ trợ, cache kết quả đọc, bỏ request dư thừa và giảm tần suất polling.

Với yêu cầu xử lý bất đồng bộ có `202 Accepted`, client nên **poll có kiểm soát**. Poll mỗi 50 ms cho hàng nghìn job có thể nhanh chóng chạm `429`, dù mỗi request `GET` riêng lẻ rất nhẹ.

## 9. `Expect: 100-continue` có giúp tránh `408` hoặc `429` không?

Với HTTP/1.1, client upload body lớn có thể gửi header **`Expect: 100-continue`** để đề nghị server xác nhận sơ bộ trước khi truyền toàn bộ body:

```http
POST /api/uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 10485760
Expect: 100-continue

```

Server có thể:

- Trả **`100 Continue`** để client tiếp tục gửi body.
- Trả một **response cuối** như `401`, `413` hoặc `429` nếu có đủ thông tin để từ chối sớm.
- Không gửi `100` kịp lúc, khiến client có thể bắt đầu gửi body sau thời gian chờ theo cơ chế HTTP client.

**`100 Continue` không có nghĩa request đã thành công.** Đó chỉ là phản hồi trung gian thuộc nhóm `1xx`. Nếu sau đó client gửi body quá chậm và server không nhận đủ, server có thể xử lý timeout. Mặt khác, nếu server xác định request vượt rate limit từ headers/token, nó có thể từ chối bằng `429` mà không cần đọc toàn bộ body.

Không được coi `Expect: 100-continue` là giải pháp tự động cho mọi `408`: lỗi mạng, tốc độ upload quá chậm hoặc connection idle vẫn cần timeout và retry hợp lý.

## 10. Cache và các response `408`/`429`

Không phải mọi response lỗi thuộc `4xx` đều có cùng quy tắc cache.

### `429` có quy tắc cấm lưu riêng

RFC 6585 quy định **response `429 Too Many Requests` không được lưu bởi cache**. Trong một API, có thể gửi thêm:

```http
Cache-Control: no-store
```

... để nói rõ chủ ý, nhưng quy tắc **không lưu response `429`** đã nằm trong đặc tả của mã. Điều này giúp tránh một cache trung gian lưu response “quá giới hạn” rồi trả lại cho các request sau khi quota thực tế đã được khôi phục.

**Không nên lạm dụng `429` để che giấu chính sách truy cập** hoặc trả cho mọi user như một lỗi cache dùng chung. Cần giữ response an toàn và xác định phạm vi hạn mức phù hợp với credentials/quota.

### `408` không phải tín hiệu được tái sử dụng như kết quả tài nguyên

`408` **không thuộc nhóm status có thể mặc định được cache theo heuristic freshness** như `404` hoặc `410`. Khi gặp một `408`, client cần xử lý nguyên nhân request chưa hoàn chỉnh, không dùng một bản lỗi cũ để kết luận một URL đang “timeout vĩnh viễn”.

Về mặt chuẩn cache, khả năng lưu những response không được cache mặc định còn phụ thuộc điều kiện tường minh, method và các quy tắc khác. Với API và gateway, gửi `Cache-Control: no-store` khi có body lỗi chứa thông tin riêng hoặc muốn tránh lưu response lỗi thường là lựa chọn thực dụng.

### `Cache-Control` không sửa được rate limit

`Cache-Control: no-cache` của request **không có nghĩa “bỏ qua rate limiter”**. Nó điều khiển cache, không cấp thêm quota. Ngược lại, một `GET` có cache hiệu quả có thể **giảm số request tới origin**, nhưng mức giảm và cách quota được tính tùy tầng thực hiện rate limiting: CDN có thể đếm request trước hoặc sau khi tra cache.

## 11. Phiên bản HTTP và lỗi do kết nối

Ngữ nghĩa `408` và `429` nằm ở **HTTP Semantics**, nhưng cách truyền status và cách quản lý kết nối khác nhau.

| Giao thức | Cách biểu diễn status | Điểm cần chú ý khi phân tích |
|---|---|---|
| **HTTP/1.1** | Status line, ví dụ `HTTP/1.1 408 Request Timeout` | `Connection: close` có ý nghĩa ở tầng kết nối |
| **HTTP/2** | Pseudo-header `:status` chứa `408`/`429` | Nhiều stream trên một kết nối; stream reset không đồng nghĩa đã có HTTP `408` |
| **HTTP/3** | Pseudo-header `:status` trong HTTP/3 frames | Dùng QUIC streams; lỗi transport/stream không tự trở thành `408` |

### Nếu bị ngắt kết nối thì có luôn một status không?

Không. Một kết nối có thể bị reset, đóng hoặc hết timeout trước khi client nhận được response headers. Khi đó công cụ có thể báo `ECONNRESET`, `ETIMEDOUT`, `TimeoutError`, `HttpTimeoutException`, “network error” hoặc thông báo tương tự. **Đây không phải mã trạng thái HTTP**.

Ngược lại, khi client đã nhận được `HTTP/1.1 429 Too Many Requests` hoặc `:status = 429`, thì một HTTP response thực sự đã được tạo và truyền thành công đến tầng client quan sát được, dù việc đọc body của response có thể vẫn lỗi sau đó.

### Phân biệt request timeout, response timeout và idle timeout

```text
Client --(gửi headers/body chậm)--> Server
                  Server hết thời hạn nhận request -> có thể 408

Client --(gửi request đầy đủ)--> Gateway -> Backend
                  Gateway chờ backend quá lâu -> có thể 504

Client --(gửi request)--> Network ...
                  Client tự hết deadline -> có thể không có status HTTP

Client --(gửi nhiều request nhanh)--> Rate limiter
                  Quá quota -> có thể 429
```

Đây là bốn tình huống quan sát khác nhau. Không chọn `408` chỉ vì một tác vụ xử lý mất lâu, và không chọn `429` chỉ vì hệ thống đang chậm.

## 12. JavaScript Fetch: phân biệt HTTP `408`/`429` và timeout phía client

Trong browser, **`fetch()` không reject Promise chỉ vì server trả `408` hoặc `429`**. Code nên đọc `response.status`. Promise có thể reject khi kết nối lỗi, request bị hủy, browser chặn response vì CORS hoặc client hết hạn chờ theo `AbortController`.

### Ví dụ: Retry an toàn với GET và `Retry-After`

Đoạn mã sau **chỉ áp dụng cho `GET`**, để không tự động tạo tác dụng phụ trùng:

```js
const sleep = (ms) => new Promise(resolve => setTimeout(resolve, ms));

function parseRetryAfter(headerValue, responseDate = null) {
  if (!headerValue) return null;
  const raw = headerValue.trim();

  // Dạng delta-seconds: số nguyên không âm.
  if (/^\d+$/.test(raw)) {
    return Number(raw) * 1000;
  }

  // Dạng HTTP-date; Date.parse có thể đọc HTTP-date hợp lệ.
  const target = Date.parse(raw);
  if (!Number.isFinite(target)) return null;

  // Dùng Date của server nếu có để giảm lệch đồng hồ;
  // trong production cần xét Age/độ trễ và chính sách client.
  const base = responseDate ? Date.parse(responseDate) : Date.now();
  if (!Number.isFinite(base)) return null;
  return Math.max(0, target - base);
}

async function getWithRateLimitRetry(url, maxAttempts = 4) {
  for (let attempt = 0; attempt < maxAttempts; attempt++) {
    const response = await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json' }
    });

    if (response.ok) return response;

    const retryable = response.status === 429 || response.status === 408;
    if (!retryable || attempt === maxAttempts - 1) {
      throw new Error('HTTP ' + response.status);
    }

    const retryAfter = response.status === 429
      ? parseRetryAfter(
          response.headers.get('Retry-After'),
          response.headers.get('Date'))
      : null;

    // Ví dụ giới hạn thời gian chờ mỗi lần; không hứa retry sẽ thành công.
    // Jitter dùng cho backoff khi không có Retry-After hợp lệ.
    const exponentialMs = Math.min(30000, 1000 * (2 ** attempt));
    const backoffMs = Math.floor(Math.random() * exponentialMs);
    const waitMs = retryAfter === null
      ? backoffMs
      : Math.max(backoffMs, retryAfter);

    if (waitMs > 120000) {
      throw new Error('Thời gian chờ vượt giới hạn ứng dụng');
    }
    await sleep(waitMs);
  }

  throw new Error('Đã dùng hết số lượt thử');
}
```

**Giới hạn của ví dụ:** Chưa dùng tổng deadline, `AbortSignal`, queue chia sẻ giữa nhiều request, kiểm soát body stream, handling CORS và jitter theo chính sách cụ thể. Với dạng ngày của `Retry-After`, môi trường production cần tính thêm **`Age`, độ trễ đường truyền và clock skew**; cách dùng `Date` ở đây là giản lược để dạy hai dạng cú pháp.

Nếu API gửi `Retry-After` cùng `429`, client **không nên tự thử sớm hơn** chỉ vì jitter tạo ra thời gian ngắn hơn. Đoạn code dùng `Math.max` để tránh rút ngắn thời gian chờ server đã gợi ý. Với hệ thống lớn, shared rate limiter tốt hơn việc mỗi request tự chờ theo cách riêng.

### Ví dụ: Client tự timeout nhưng không hề thấy `408`

```js
async function getWithClientDeadline(url) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 8000);

  try {
    const response = await fetch(url, {
      method: 'GET',
      signal: controller.signal
    });
    return { kind: 'http_response', status: response.status };
  } catch (error) {
    if (controller.signal.aborted) {
      return { kind: 'client_timeout_without_known_http_status' };
    }
    return { kind: 'network_or_policy_error', message: error.message };
  } finally {
    clearTimeout(timeoutId);
  }
}
```

Khi timer 8 giây tự hủy request, client **không tự nhận được một response `408`**. Server có thể vẫn đang xử lý hoặc đã hoàn tất công việc trước khi client hủy; kết quả phụ thuộc tầng mạng và kiến trúc. Nếu code dùng `AbortController` cho `POST`, không mặc định có thể gửi lại an toàn khi bị abort.

### Browser, CORS và response headers

Với request **cross-origin**, JavaScript có thể không đọc được `Retry-After` hoặc các quota headers nếu server chưa expose chúng qua CORS. Ví dụ server có thể cần:

```http
Access-Control-Expose-Headers: Retry-After
```

Tương tự, một CORS preflight `OPTIONS` bị từ chối có thể khiến browser **không gửi request chính**, và code chỉ nhận lỗi CORS. CORS không phải cơ chế cấp quota; client vẫn phải thực hiện authentication, authorization và rate limiting theo hợp đồng.

## 13. Java `HttpClient`: status so với `HttpTimeoutException`

Java 11+ cung cấp `java.net.http.HttpClient`. Ví dụ dưới đây minh họa một request **`GET`** có timeout phía client:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class RateLimitStatusExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.example.test/api/products"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        try {
            HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (status == 408) {
                System.out.println("HTTP 408: server chưa nhận đủ request kịp");
            } else if (status == 429) {
                String wait = response.headers()
                    .firstValue("Retry-After")
                    .orElse("(không có hướng dẫn)");
                System.out.println("HTTP 429, Retry-After: " + wait);
            } else {
                System.out.println("HTTP status: " + status);
            }
        } catch (HttpTimeoutException ex) {
            // Timeout do HttpClient quan sát; không có HTTP response để đọc.
            System.out.println("Timeout phía Java client, không mặc định HTTP 408");
        }
    }
}
```

Trong ứng dụng thật, còn phải xử lý các `IOException` khác, lỗi TLS, gián đoạn luồng và các chính sách retry. `HttpTimeoutException` là **ngoại lệ của client**, không phải một `HttpResponse` có status `408`. Cũng không nên đưa toàn bộ access token, cookie hoặc body nhạy cảm vào log phục vụ debug.

## 14. Quan sát bằng `curl` và Developer Tools

Các URL `example.test` chỉ để **minh họa**. Muốn tái hiện `408`/`429` cần có **môi trường test được kiểm soát**; không cố tình gây quá tải dịch vụ thật hoặc làm chậm kết nối của hệ thống không thuộc quyền quản lý.

```bash
# Xem HTTP response hiện tại và các headers hướng dẫn quota.
curl -i https://api.example.test/api/products

# Xem chi tiết giao thức, kết nối và các response headers.
curl -v https://api.example.test/api/products

# Giới hạn tổng thời gian phía curl; nếu hết hạn có thể là lỗi công cụ,
# không phải response HTTP 408 từ server.
curl --max-time 8 -i https://api.example.test/api/products

# Khi test upload trong môi trường được phép, quan sát request/response.
curl -v --data-binary @sample.bin \
  -H 'Content-Type: application/octet-stream' \
  https://files.example.test/api/uploads
```

`curl --max-time 8` đặt **deadline phía client**. Nếu nó báo lỗi timeout (thường là mã lỗi của `curl`, không phải HTTP status), không được ghi vào log nghiệp vụ rằng server đã trả `408` trừ khi thực sự thấy status response đó.

### Dùng DevTools phân biệt những gì?

| Mục quan sát | Khi nghi `408` | Khi nghi `429` |
|---|---|---|
| **Request Method/URL** | Có upload hoặc request dài/stream không? | Endpoint nào bị gọi quá thường xuyên? |
| **Request Headers** | `Content-Length`, `Expect`, connection metadata | `Authorization`, API key và headers giới hạn |
| **Status** | Có `408` thật hay chỉ network error? | Có `429` thật và `Retry-After` không? |
| **Timing** | Stalled, upload/send, wait, connection closing | Nhiều request dồn trong cửa sổ ngắn? |
| **Response Headers** | `Connection: close` trên HTTP/1.1 (nếu có) | `Retry-After`, quota metadata (nếu có) |
| **Response Body** | HTML/JSON/rỗng? | Problem Details giải thích quota? |
| **Initiator** | Ai bắt đầu request? Có hủy khi chuyển trang? | Polling, vòng lặp fetch, nhiều tab hay retry tự động? |
| **Gateway/CDN** | Request chưa đến ứng dụng hay chưa đọc đủ? | Giới hạn được áp dụng ở edge hay origin? |

Một `429` từ API gateway có thể không xuất hiện trong log handler ứng dụng vì request bị chặn **trước khi đến ứng dụng**. Một `408` do reverse proxy phát cũng có thể không xuất hiện ở backend. Hãy dùng correlation/request ID và log các tầng (không lộ credential) để xác định nơi tạo status.

### Hai sơ đồ thời gian

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP Server
    C->>S: POST /upload + headers
    C->>S: Gửi một phần body
    Note over C,S: Client chậm / chưa gửi đủ trước deadline của server
    S-->>C: 408 Request Timeout
    Note over S: HTTP/1.1 có thể Connection: close
```

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Rate limiter / API
    C->>R: GET /items (nhiều lần)
    R-->>C: 200 OK (khi còn quota)
    C->>R: GET /items tiếp theo
    R-->>C: 429 + Retry-After: 30
    Note over C: Giảm nhịp, chờ và điều phối retry
    C->>R: GET /items sau thời gian thích hợp
    R-->>C: 200 hoặc 429 tùy quota hiện tại
```

## 15. Thiết kế server: timeout và rate limit là hai chính sách riêng

### Timeout khi nhận request

Server/gateway nên có giới hạn thời gian nhận headers/body để ngăn kết nối treo hoặc hành vi gửi chậm kéo dài. Tuy nhiên, cấu hình quá ngắn có thể gây lỗi cho **mạng di động, upload tệp lớn hoặc client ở xa**.

Một số nguyên tắc triển khai:

1. Đặt giới hạn **có chủ đích** cho header read timeout, body read timeout và keep-alive idle timeout; phân biệt từng loại.
2. Xem xét **kích thước upload và tốc độ truyền thực tế** trước khi chọn deadline.
3. Khi trả `408`, tuân thủ hành vi connection của phiên bản HTTP; với HTTP/1.1 cân nhắc `Connection: close`.
4. Giới hạn tài nguyên để chống kết nối gửi headers/body quá chậm, nhưng đừng biến mọi trễ do xử lý backend thành `408`.
5. Ghi nhận request ID, trạng thái đã nhận đủ headers/body hay chưa, thời điểm đóng kết nối và tầng tạo response.

### Chính sách rate limiting cho `429`

Một server có thể dùng **token bucket** hoặc **sliding window** để điều phối quota. Tài liệu API nên nêu:

- **Đối tượng chịu giới hạn:** user, tổ chức, token, IP, endpoint, region hay kết hợp.
- **Phạm vi thời gian:** request/giây, request/phút, quota/ngày hoặc giới hạn đồng thời.
- **Cách phản hồi:** Khi nào trả `429`, có `Retry-After`/quota metadata không, format lỗi nào được dùng.
- **Khả năng chịu lỗi:** Quota được lưu/đồng bộ thế nào nếu nhiều gateway hoặc vùng địa lý.
- **Hành vi an toàn:** Tránh để quota metadata tiết lộ token hoặc thông tin tài khoản khác.

Đừng đơn giản tin `X-Forwarded-For` do một client bất kỳ gửi để quyết định quota theo IP; chỉ sử dụng thông tin forwarded từ **proxy đáng tin cậy** theo kiến trúc hệ thống. Đồng thời, nếu cả tổ chức dùng chung quota, nên giúp ứng dụng client nhận ra **giới hạn dùng chung** để không để các worker cạnh tranh và retry liên tục.

### Khi nào server nên dùng `503` thay vì `429`?

Nếu một client đã vượt **quota/tần suất được áp dụng cho nó**, `429` mô tả rõ vấn đề. Nếu dịch vụ **không thể phục vụ tạm thời vì quá tải hoặc bảo trì**, `503` thường truyền đạt chính xác hơn. Cả hai có thể có `Retry-After`, nhưng chúng **không cùng ngữ nghĩa**. Một server có thể áp dụng nhiều lớp kiểm soát và chọn status theo nguyên nhân thực tế tại tầng phát response.

## 16. Những hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
|---|---|
| “`408` là client chờ response quá lâu.” | `408` nói server **không nhận đủ request message** trong thời gian chờ; chờ upstream có thể là `504`. |
| “Mọi timeout trong `fetch` hoặc `curl` đều là HTTP `408`.” | Timeout phía client có thể **không có HTTP response** nào. |
| “`408` và `429` đều do server quá tải.” | `408` liên quan quá trình nhận request; `429` liên quan vượt tần suất/quota. |
| “`429` nghĩa là request JSON hỏng.” | JSON sai cú pháp thường liên quan `400`; `429` là giới hạn request. |
| “Nhận `429` phải retry ngay để lấy kết quả nhanh.” | Cần **giảm nhịp**, tuân thủ `Retry-After` và có giới hạn retry. |
| “`429` lúc nào cũng có `Retry-After`.” | Header này **tùy chọn**, dù rất hữu ích. |
| “`Retry-After: 60` là 60 mili-giây.” | Nó là **60 giây**, không phải mili-giây. |
| “Có `Retry-After` thì chắc chắn hết giờ chờ sẽ thành công.” | Không có bảo đảm; quota và trạng thái hệ thống có thể tiếp tục thay đổi. |
| “`Retry-After` chỉ xuất hiện cùng `429`.” | Cũng có thể xuất hiện với `503` và những status khác theo ngữ nghĩa HTTP. |
| “Tăng số kết nối song song sẽ vượt qua `429`.” | Có thể làm giới hạn bị chạm sớm hơn và tăng tải. |
| “`POST` gặp lỗi thì cứ gửi lại cùng body.” | `POST` không mặc định idempotent; retry có thể tạo giao dịch/tác vụ trùng. |
| “`GET` idempotent nên retry vô hạn cũng ổn.” | Vẫn cần giới hạn thời gian, số lần, quota và backoff. |
| “`429` có thể lưu trong cache để giảm tải.” | RFC 6585 quy định **response `429` không được lưu**. |
| “`Connection: close` phải có trong `408` HTTP/2.” | Connection-specific header không dùng như HTTP/1.1 trong HTTP/2/3. |
| “Một server luôn phát `408` trước khi đóng socket idle.” | Có thể đóng mà client không đọc được status; phụ thuộc triển khai. |
| “`Expect: 100-continue` bảo đảm server đã đồng ý xử lý toàn bộ request.” | `100 Continue` chỉ là phản hồi trung gian, không bảo đảm kết quả cuối. |
| “`429` từ gateway chắc sẽ có trong application logs.” | Gateway có thể từ chối trước khi request vào ứng dụng. |

## 17. Bài tập tình huống và đáp án

**Tình huống 1 — Upload quá chậm.** Client gửi headers `POST /upload`, nhưng sau 20 giây server vẫn chưa nhận đủ body và đã hết thời gian chờ nhận request. Nếu server gửi response, mã nào phù hợp?

**Đáp án:** **`408 Request Timeout`**, vì server không nhận được thông điệp request hoàn chỉnh trong thời gian nó chờ. Nếu nguyên nhân là **vượt kích thước**, `413` mới phù hợp hơn.

**Tình huống 2 — Vượt quota theo token.** API cho phép 60 request/phút/token, client gửi 100 request trong 10 giây. Server từ chối request tiếp theo. Mã nào?

**Đáp án:** **`429 Too Many Requests`**. Client nên giảm tốc độ, tuân thủ `Retry-After` nếu có và giới hạn số lần retry.

**Tình huống 3 — Nhầm timeout.** Java `HttpClient` ném `HttpTimeoutException` khi chờ response 8 giây. Có thể ghi “HTTP 408” vào hệ thống monitor không?

**Đáp án:** **Không.** Đây là timeout phía client và có thể chưa nhận được status code HTTP nào. Cần phân loại riêng network/client timeout.

**Tình huống 4 — Gateway chờ backend.** Client đã gửi request đầy đủ. Gateway đợi backend 30 giây, không nhận được response và quyết định timeout. `408` hay `504`?

**Đáp án:** Thường là **`504 Gateway Timeout`**, vì vấn đề ở việc gateway **không nhận response upstream** kịp thời, không phải client gửi request chưa hoàn chỉnh.

**Tình huống 5 — `Retry-After` theo giây.** Server trả `429` cùng `Retry-After: 45`. Client nên hiểu giá trị đó thế nào?

**Đáp án:** Hướng dẫn chờ **45 giây** trước khi thử lại, không phải 45 mili-giây. Không bảo đảm lần sau chắc thành công.

**Tình huống 6 — `Retry-After` theo HTTP-date.** Response có `Date: Sun, 29 Nov 2026 09:00:00 GMT` và `Retry-After: Sun, 29 Nov 2026 09:03:00 GMT`. Mức chờ theo server là bao lâu?

**Đáp án:** Khoảng **3 phút** theo các mốc thời gian đã cung cấp, trước khi xét độ trễ và sai lệch đồng hồ.

**Tình huống 7 — Không có `Retry-After`.** Server trả `429` mà không có header chờ. Có nên gửi lại tức thì 100 lần?

**Đáp án:** **Không.** Cần backoff, jitter, giới hạn retry và điều phối quota; nên xem tài liệu API để biết chính sách.

**Tình huống 8 — Retry tạo trùng đơn hàng.** Client `POST /orders`, mất kết nối trước khi nhận response, rồi gửi lại cùng body. Có thể tạo hai đơn không?

**Đáp án:** **Có thể.** Nếu request đầu đã được xử lý, request thứ hai có thể tạo thêm đơn. Dùng idempotency key hoặc cơ chế tra cứu theo hợp đồng API; không lấy sự vắng mặt của HTTP status làm bằng chứng chưa xử lý.

**Tình huống 9 — Rate limit theo tổ chức.** Năm worker dùng cùng token hoặc quota tổ chức và đều retry sau `429`. Vì sao mỗi worker có backoff mà vẫn có thể gây quá tải?

**Đáp án:** Vì quota **được chia sẻ**; các worker không phối hợp có thể đồng loạt thử lại. Cần rate limiter/queue dùng chung và jitter.

**Tình huống 10 — Trình duyệt báo CORS.** Network có thể cho thấy response `429`, nhưng JavaScript `fetch()` bị reject và không đọc được `Retry-After`. Có thể chỉ kiểm tra `response.status` trong mã không?

**Đáp án:** **Không** nếu browser chưa cho ứng dụng truy cập response. Cần cấu hình CORS cho response lỗi, expose header khi phù hợp và xử lý riêng lỗi mạng/policy.

**Tình huống 11 — `Expect: 100-continue`.** Client muốn upload 50 MiB, server biết token đã vượt quota từ request headers. Có nhất thiết phải gửi `100 Continue` trước rồi mới `429`?

**Đáp án:** **Không.** Server có thể gửi response cuối `429` sớm để từ chối mà không cần yêu cầu client tiếp tục truyền toàn bộ body.

**Tình huống 12 — Cache nhận `429`.** Một shared cache muốn lưu response `429` để trả cho request khác trong 30 giây. Có đúng chuẩn không?

**Đáp án:** **Không.** RFC 6585 quy định response `429` **không được lưu bởi cache**.

**Tình huống 13 — HTTP/2 stream bị reset.** Client gửi request HTTP/2 rồi nhận lỗi stream reset trước khi có `:status`. Có thể khẳng định server đã trả `408`?

**Đáp án:** **Không.** Có thể không có HTTP response nào; cần phân tích stream/connection và log gateway.

**Tình huống 14 — Phân biệt rate limit và kích thước.** Client chỉ gửi một upload 500 MiB, giới hạn endpoint 10 MiB, dù chưa vượt giới hạn request/phút. Mã phù hợp hơn `429` là gì?

**Đáp án:** **`413 Content Too Large`**, vì lỗi nằm ở **kích thước nội dung request**, không phải tần suất.

## 18. Checklist xử lý thực tế

Khi thấy một request thất bại, đi theo thứ tự:

1. **Có nhận HTTP response không?** Nếu chỉ có DNS/TLS/timeout/connection reset, không tự gán `408` hoặc `429`.
2. **Đọc đúng status:** `408` là request chưa nhận đủ kịp; `429` là giới hạn tần suất/quota.
3. **Kiểm tra URL và method:** Request nào thất bại, có `POST`/`PATCH` tạo tác dụng phụ không?
4. **Đọc request headers/body:** `Content-Length`, `Expect`, body streaming, token và loại request liên quan.
5. **Đọc response headers:** `Retry-After` và quota metadata với `429`; `Connection: close` khi `408` trên HTTP/1.1 nếu có.
6. **Xác định tầng phát status:** Browser, CDN, WAF, gateway hay ứng dụng? Có log/correlation ID không?
7. **Chọn hành động client:** Chờ/backoff khi `429`; điều tra truyền request/connection khi `408`; không retry mù quáng.
8. **Bảo vệ dữ liệu và trạng thái:** Với request ghi, dùng idempotency hoặc kiểm tra kết quả khi hợp đồng cho phép; giới hạn retry cả số lần lẫn tổng thời gian.
9. **Xét cache/CORS/HTTP version:** `429` không được cache; browser có thể không đọc được headers nếu CORS không expose; HTTP/2/3 dùng `:status`.
10. **Theo dõi chỉ số tách biệt:** Số `408`, số `429`, timeout phía client, `504` upstream, lượng retry và tỷ lệ thành công sau retry là những chỉ số khác nhau.

**Kết luận:** `408 Request Timeout` cho biết server **không nhận đủ request kịp thời**; `429 Too Many Requests` cho biết **lưu lượng gửi vượt giới hạn được áp dụng**. Phân biệt đúng nguyên nhân giúp client quyết định **có nên thử lại, chờ bao lâu, có cần giảm tải hay sửa luồng kết nối**, đồng thời tránh tạo tác vụ trùng và giảm nguy cơ làm hệ thống quá tải hơn.

### Tài liệu tham khảo

- [RFC 9110 — `408 Request Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.9): ý nghĩa request không được nhận đủ trong thời gian chờ và hướng dẫn kết nối HTTP/1.1.
- [RFC 6585 — `429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): ngữ nghĩa rate limiting, `Retry-After` và quy tắc không lưu cache.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): hai dạng giá trị delta-seconds và HTTP-date.
- [RFC 9110 — `503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4) và [`504 Gateway Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.5): phân biệt dịch vụ tạm thời không sẵn sàng và gateway chờ upstream.
- [RFC 9110 — Idempotent Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): tác động của method khi thử lại request.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cơ chế cache, freshness và các hạn chế lưu response.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html): cách biểu diễn thông tin lỗi có cấu trúc trong API.
