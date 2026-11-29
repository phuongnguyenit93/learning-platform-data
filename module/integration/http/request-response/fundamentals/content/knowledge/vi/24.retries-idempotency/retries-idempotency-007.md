# Thử lại sau timeout với kết quả xử lý chưa xác định

## Mục tiêu bài học

Sau khi học bài này, bạn có thể:

1. Giải thích vì sao **timeout là điều client quan sát được**, không phải bằng chứng rằng server chưa thực thi yêu cầu.
2. Xác định khoảng **kết quả xử lý chưa biết** (*unknown/ambiguous outcome*) khi request đã có thể đến server nhưng HTTP response không đến client.
3. Phân biệt **connect timeout**, timeout khi gửi body, **read/response timeout**, deadline tổng và `504 Gateway Timeout` theo vị trí xảy ra và mức độ chắc chắn về tác dụng nghiệp vụ.
4. Ra quyết định **gửi lại, tra cứu trạng thái, đối soát hoặc dừng** dựa trên HTTP method, khả năng lũy đẳng, hợp đồng API và bằng chứng xử lý.
5. Thiết kế thao tác `POST` có **idempotency key**, định danh nghiệp vụ bền vững, lưu kết quả và kiểm tra request lặp.
6. Hiểu ranh giới của `GET`, `PUT`, `DELETE`, `POST`, `PATCH`, `If-Match` và `If-None-Match` khi retry sau một response bị thất lạc.
7. Xây chính sách retry với **max attempts, backoff, jitter, `Retry-After`, deadline** và kiểm thử lỗi sau commit bằng fault injection.
8. Đọc request–response, ví dụ Java `HttpClient` và `curl` để điều tra một thao tác có nguy cơ bị thực hiện hai lần.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module tìm hiểu toàn bộ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, cùng những vấn đề như cache, redirect, content negotiation và lỗi truyền tải. Trong bài này, câu hỏi trọng tâm là: **“Sau khi chờ response quá lâu, client có biết server đã làm gì hay không?”**

> **Kết luận cốt lõi:** Nếu request có thể đã được gửi và xử lý, **timeout không xác nhận thành công, nhưng cũng không xác nhận thất bại**. Với thao tác có tác dụng phụ như tạo đơn hàng hoặc thanh toán, không gửi lại mù quáng; cần một bảo đảm lũy đẳng đáng tin cậy hoặc cơ chế tra cứu/đối soát kết quả.

---

## 1. Một request, hai góc nhìn khác nhau

Giả sử người dùng bấm nút “Đặt hàng” đúng một lần. Ứng dụng gửi:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"sku":"BOOK-42","quantity":1}
```

Server tạo đơn hàng `#101`, commit transaction thành công và định trả:

```http
HTTP/1.1 201 Created
Location: /orders/101
Content-Type: application/json

{"orderId":101,"state":"CREATED"}
```

Tuy nhiên, response bị mất giữa server và client:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as HTTP Client
    participant G as Gateway
    participant S as Orders API
    participant D as Database
    U->>C: Đặt một đơn hàng
    C->>G: POST /orders
    G->>S: Chuyển POST
    S->>D: INSERT order 101
    D-->>S: COMMIT thành công
    S-->>G: 201 Created, order 101
    G-xC: Response bị thất lạc
    Note over C: Read timeout
    Note over S: Đơn hàng 101 đã tồn tại
```

Cả hai nhận định sau đều đúng:

- **Client:** “Tôi không nhận được câu trả lời trong thời gian cho phép.”
- **Server:** “Tôi đã hoàn tất xử lý yêu cầu và ghi đơn hàng.”

Nhận định sai là: **“Client timeout nên đơn hàng chưa được tạo.”**

### Vấn đề không chỉ nằm ở lỗi mạng

Nếu client tự gửi lại request `POST` ban đầu, server có thể tạo đơn `#102`. Khi đó một lỗi truyền tải vô hại về mặt kết nối bị biến thành lỗi nghiệp vụ nghiêm trọng: **một ý định mua hàng tạo hai đơn**.

Ngược lại, nếu server thật sự chưa nhận request mà client không thử lại hoặc không có cách khôi phục, người dùng có thể bị kẹt. Hệ thống đáng tin cậy cần giải quyết **cả hai phía**: không nhân tác dụng và vẫn có cách tìm được kết quả cuối.

## 2. Phân biệt bốn điều khác nhau

| Khái niệm | Nó trả lời câu hỏi gì? | Nó **không** nói gì? |
| --- | --- | --- |
| **Timeout** | Một giai đoạn hoặc toàn thao tác đã vượt thời gian chờ | Không xác nhận server có commit hay không |
| **HTTP error status** | Một HTTP actor báo trạng thái cho request | Không luôn phản ánh mọi side effect đã xảy ra |
| **Idempotency** | Gửi lại cùng thao tác có làm tăng tác dụng dự định không? | Không có nghĩa handler chỉ chạy đúng một lần |
| **Reconciliation** | Có thể xác minh kết quả nghiệp vụ cuối từ nguồn tin cậy không? | Không tự tạo bảo đảm nếu không có định danh/nguồn trạng thái |

Một client có thể nhận `201` và biết server tuyên bố đã tạo tài nguyên. Nhưng nếu client không nhận được response, nó cần **bằng chứng bổ sung** để phân biệt ba trạng thái:

```text
A. Chưa có thao tác nghiệp vụ nào được áp dụng.
B. Thao tác đang chạy; kết quả cuối chưa xác định.
C. Thao tác đã hoàn tất nhưng response không đến client.
```

**Không nên thu gọn cả A, B, C thành một giá trị `false` hay `failed`.**

## 3. Timeout xuất hiện ở đâu trên đường đi HTTP?

Một request thường đi qua nhiều giai đoạn:

```text
Client
  |
  +-- DNS lookup / chọn proxy
  +-- Tạo kết nối TCP, và TLS nếu dùng HTTPS
  +-- Gửi request line, headers, body
  +-- Chờ gateway/origin xử lý
  +-- Nhận response headers
  +-- Đọc response body
  |
Ứng dụng đọc và xử lý kết quả
```

Tùy thư viện, những timeout sau có thể được cấu hình riêng hoặc gộp:

| Loại chờ | Quan sát của client | Có thể kết luận server chưa xử lý? |
| --- | --- | --- |
| **DNS timeout** | Không tra cứu được địa chỉ đúng hạn | Nếu chắc chưa gửi attempt này thì chưa áp dụng qua đường đó; vẫn xét các attempt khác |
| **Connect timeout** | Không thiết lập được kết nối đúng hạn | Thường chưa gửi HTTP request **trên kết nối mới ấy**, nhưng phải kiểm tra retry ngầm/attempt trước |
| **TLS handshake timeout** | Chưa hoàn tất bắt tay bảo mật | Không mặc định đã gửi HTTP request; cần xem thư viện, proxy và retry ngầm |
| **Write/send timeout** | Chưa gửi hết request đúng hạn | **Không chắc**: một phần hoặc toàn request có thể đã tới server/gateway |
| **Read/response timeout** | Không nhận được response/byte tiếp theo kịp thời | **Không chắc**: server có thể đã commit |
| **Overall deadline** | Toàn bộ thao tác vượt ngân sách thời gian | **Không chắc**: deadline phía client không tự rollback phía server |
| **Gateway timeout `504`** | Gateway không nhận upstream response kịp | **Không chắc**: upstream có thể đã hoàn tất |
| **Application processing timeout** | Server chặn xử lý quá thời hạn của chính nó | Tùy điểm dừng và transaction; có thể rollback hoặc đã commit |

**Tên exception không phải bằng chứng đủ mạnh về thời điểm xử lý.** Một HTTP client, proxy hoặc load balancer có thể buffer body, mở kết nối upstream riêng và tự retry trong một số điều kiện.

### Một kết nối TCP thành công vẫn chưa nói thao tác đã commit

- Kết nối mở được chỉ xác nhận thiết lập đường truyền.
- Request byte được OS ghi thành công không chứng minh application đã nhận.
- TCP ACK xác nhận lớp truyền tải, **không xác nhận database commit**.
- Response `100 Continue` chỉ là phản hồi tạm về việc tiếp tục gửi request content, **không phải kết quả cuối của thao tác**.
- HTTP status cuối cùng được nhận đầy đủ và đúng schema mới có thể được diễn giải theo hợp đồng nghiệp vụ.

## 4. Ba mốc lỗi cần suy luận khác nhau

### Trường hợp A — Chắc chắn chưa gửi request

```text
POST /orders
  -> không mở được kết nối
  -> thư viện xác nhận chưa có request HTTP nào được gửi
```

Nếu **có bằng chứng đáng tin cậy** request chưa được áp dụng, gửi lại có nguy cơ duplicate thấp hơn. Nhưng không nên dựa hoàn toàn vào từ “connect timeout” nếu SDK đã từng gửi attempt khác, có proxy retry ngầm hoặc request được tạo qua một đường truyền khác.

### Trường hợp B — Request đang được gửi thì mất kết nối

```text
POST /uploads
  -> đã gửi được một số byte body
  -> connection reset
```

Có thể:

- Gateway chỉ nhận một phần body.
- Gateway buffer đủ body rồi chuyển đi.
- Server đã tạo bản ghi/tệp tạm.
- Server đã thực thi một tác dụng nghiệp vụ trước khi đọc hết body.
- Client không biết hệ thống đã nhận chính xác bao nhiêu.

Với upload lớn, có thể cần **upload ID**, checksum, resume protocol hoặc cách hỏi offset đã được nhận, thay vì đơn giản gửi lại toàn bộ.

### Trường hợp C — Server đã commit, response không đến client

```text
POST /payments
  -> server gọi payment provider
  -> provider ghi nhận thanh toán
  -> server lưu kết quả
  -> response bị mất
  -> client thấy read timeout
```

Đây là tình huống **unknown outcome** kinh điển. Nếu gửi lại một `POST` không được bảo vệ, có thể phát sinh giao dịch thứ hai.

```mermaid
flowchart TD
    A[Client gặp timeout] --> B{Có bằng chứng attempt trước chưa được áp dụng?}
    B -- Có --> C[Có thể xem xét gửi lại nếu lỗi tạm thời và request replayable]
    B -- Không --> D{Thao tác an toàn khi lặp theo method và hợp đồng?}
    D -- Có --> E[Xem xét retry có giới hạn]
    D -- Không --> F{Có server-side idempotency hoặc operation reference?}
    F -- Có --> G[Giữ cùng key, tra cứu hoặc retry theo hợp đồng]
    F -- Không --> H[Báo kết quả chưa xác định, đối soát trước khi tạo thao tác mới]
    C --> I[Giới hạn deadline, backoff và số lần thử]
    E --> I
    G --> I
```

**Sơ đồ là hướng dẫn đánh giá**, không phải quy tắc tự động cho mọi method hoặc exception. Bản thân việc timeout có thể đến từ nhiều tầng.

## 5. Lỗi từ gateway: `502` và `504` không chứng minh upstream thất bại

Một gateway/reverse proxy nhận request, rồi gọi upstream. Client có thể thấy:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"title":"Gateway Timeout","status":504}
```

Điều `504` nói là **gateway không nhận được phản hồi upstream đúng hạn** trong vai trò gateway của nó. Nó **không khẳng định upstream chưa thực hiện tác dụng nghiệp vụ**.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Payment API
    participant P as Provider
    C->>G: POST /payments, reference TX-1001
    G->>S: Chuyển POST
    S->>P: Thu tiền với reference TX-1001
    P-->>S: Thanh toán thành công
    S->>S: Lưu kết quả
    Note over G: Hết thời gian chờ upstream
    G-->>C: 504 Gateway Timeout
    S-->>G: Response đến quá muộn
```

Tương tự, `502 Bad Gateway` cho biết gateway nhận response không hợp lệ khi làm việc với upstream, **không bảo đảm upstream chưa commit**.

### Phân biệt `408`, `504`, `429` và `503`

| Status | Ai/thành phần nào thường báo? | Ý nghĩa chính | Retry sau khi xử lý tình huống chưa rõ |
| --- | --- | --- | --- |
| `408 Request Timeout` | Server đợi request hoàn chỉnh quá lâu | Không nhận được đầy đủ request trong thời gian sẵn sàng đợi | Có thể retry, nhưng phải xét method, attempt và tác dụng |
| `504 Gateway Timeout` | Gateway/proxy | Upstream không trả đáp ứng kịp | Với POST không bảo vệ: tra cứu/đối soát |
| `502 Bad Gateway` | Gateway/proxy | Upstream trả phản hồi không hợp lệ | Không suy upstream chưa ghi dữ liệu |
| `429 Too Many Requests` | Dịch vụ giới hạn tốc độ | Client đang vượt giới hạn | Đợi, `Retry-After` nếu có; không retry dồn dập |
| `503 Service Unavailable` | Server/gateway | Tạm không phục vụ do quá tải/bảo trì | Backoff; `Retry-After` nếu có; xét an toàn lặp |
| `500 Internal Server Error` | Server | Lỗi không mong đợi | Không mặc định transient; có thể xảy ra sau side effect |

Một status là **dấu hiệu giúp phân loại**, không phải giấy phép retry mọi request. Với thao tác thanh toán, **`500` hoặc `504` vẫn có thể xuất hiện sau khi tiền đã được ghi nợ**.

## 6. Tính lũy đẳng giúp giới hạn tác dụng của retry

Theo HTTP, một method lũy đẳng khi **nhiều request giống hệt có cùng tác dụng dự định trên server như một request**. Nó không đòi mọi HTTP response giống nhau.

| Method | Safe? | Idempotent theo ngữ nghĩa HTTP? | Cách xét retry sau timeout |
| --- | --- | --- | --- |
| `GET` | Có | Có | Thường có thể retry có giới hạn khi lỗi tạm thời |
| `HEAD` | Có | Có | Tương tự GET |
| `OPTIONS` | Có | Có | Có thể retry nếu cần |
| `TRACE` | Có theo ngữ nghĩa HTTP | Có | Ít dùng; có thể bị tắt vì bảo mật |
| `PUT` | Không | Có | Retry cùng trạng thái đích khi endpoint tuân ngữ nghĩa; xét precondition |
| `DELETE` | Không | Có | Có thể retry cùng target; status sau có thể khác |
| `POST` | Không | **Không mặc định** | Cần bảo đảm nghiệp vụ hoặc bằng chứng chưa áp dụng |
| `PATCH` | Không | **Không mặc định** | Phụ thuộc chỉ dẫn patch/hợp đồng |

### Vì sao `GET` thường dễ retry hơn `POST`?

`GET /lessons/42` theo ngữ nghĩa safe chỉ lấy thông tin. Nếu response mất, gửi lại thường không gây thêm **tác dụng ghi được client yêu cầu**. Server vẫn có thể ghi log/metrics, nhưng đó không phải tác dụng chính của request.

Ngược lại, `POST /orders` có thể nghĩa là **tạo thêm một order mỗi lần**. Cùng JSON không làm nó tự lũy đẳng.

### `PUT` và `DELETE` có thể trả status khác sau retry

```text
PUT /profiles/42, body {"displayName":"Lan"}
Lần 1: 201 Created; response mất
Lần 2: 204 No Content
Trạng thái đích: một profile với displayName="Lan"

DELETE /documents/42
Lần 1: 204 No Content; response mất
Lần 2: 404 Not Found
Trạng thái đích: tài liệu không còn tồn tại
```

**Status khác nhau không phủ định tính lũy đẳng.** Tuy vậy, `404` sau DELETE không được tự động coi là bằng chứng lần xóa đầu thành công: URI có thể sai, tài nguyên có thể do actor khác xóa hoặc server có chính sách khác.

## 7. Request có điều kiện: `412` sau timeout có thể là dấu vết của lần thành công trước

Giả sử client đọc profile:

```http
GET /profiles/42 HTTP/1.1
Host: api.example.test
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "profile-v7"

{"displayName":"Lan"}
```

Client gửi cập nhật có điều kiện:

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
If-Match: "profile-v7"
Content-Type: application/json

{"displayName":"Minh"}
```

Server cập nhật thành công, ETag đổi sang `"profile-v8"`, nhưng response `204` bị mất. Retry y nguyên `If-Match: "profile-v7"` có thể nhận:

```http
HTTP/1.1 412 Precondition Failed
```

Có hai khả năng quan trọng:

1. **Lần đầu đã thành công**, làm ETag đổi, nên điều kiện cũ không còn đúng.
2. **Một tác nhân khác** đã sửa profile trong khoảng thời gian đó, làm ETag đổi.

`412` **không xác nhận trường hợp nào**. Đúng hơn là client phải **`GET` lại representation và ETag**, so sánh với trạng thái mong muốn rồi xử lý cạnh tranh nếu cần.

### `If-Match` không phải Idempotency-Key

- `If-Match`: bảo vệ **điều kiện phiên bản tài nguyên** trước khi thay đổi.
- `Idempotency-Key`: theo hợp đồng ứng dụng, nhận diện **một ý định logic** qua nhiều attempt.

Một điều kiện `If-Match` có thể giúp chống *lost update*, nhưng không thay thế cơ chế nhận diện cùng giao dịch thanh toán.

### Tạo mới với `If-None-Match: *`

```http
PUT /documents/client-doc-1001 HTTP/1.1
Host: api.example.test
If-None-Match: *
Content-Type: application/json

{"title":"Báo cáo"}
```

Nếu lần đầu tạo thành công và response mất, retry cùng request có thể nhận `412` vì tài nguyên đã tồn tại. Client cần kiểm tra **đúng URI, đúng scope và dữ liệu đích**, thay vì tạo một URI mới vô điều kiện.

## 8. `POST` sau timeout: vì sao cùng body không đủ để an toàn?

Hai request:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

có thể là:

- **Một ý định A được retry** do response lần đầu thất lạc.
- **Hai ý định độc lập A và B**: người dùng thực sự muốn đặt hai đơn giống nhau.

Server không thể suy ra hai request là cùng ý định chỉ từ body. Vì vậy cần một **operation identity**.

### Idempotency key đại diện cho một ý định

```text
Ý định A:
  Attempt 1 -> key K1, payload P
  Retry     -> key K1, payload P

Ý định B:
  Attempt 1 -> key K2, payload P (vẫn có thể trùng body)
```

Nếu API hỗ trợ khóa:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-9ac71b

{"sku":"BOOK-42","quantity":1}
```

Sau timeout, client có thể gửi lại **cùng key** và payload nếu hợp đồng cho phép.

**Nhưng:** Header `Idempotency-Key` không tự làm việc tại mọi server. Phải có **server-side deduplication** với phạm vi, fingerprint, TTL, trạng thái và kết quả được lưu đúng.

### Một số hợp đồng có thể dùng định danh nghiệp vụ khác

Thay vì một idempotency key riêng, API có thể yêu cầu:

- `clientOrderId` duy nhất và do client tạo.
- `transactionRef` của thanh toán có thể tra cứu.
- `operationId` bền vững.
- URI của tài nguyên do client chọn với `PUT`.
- Một job ID được trả từ endpoint bất đồng bộ.

Điều quan trọng không phải tên header hay field, mà là **server cam kết cách dùng định danh để phát hiện/đối soát thao tác**.

## 9. Server phải lưu gì để retry sau timeout có nghĩa?

Một idempotency record hữu ích có thể chứa:

| Dữ liệu | Ví dụ | Chức năng |
| --- | --- | --- |
| **Scope** | Tenant A + `POST /orders` | Không lẫn request của user/endpoint khác |
| **Key** | `op-9ac71b` | Nhận diện một ý định |
| **Fingerprint** | Digest payload/request semantic | Phát hiện key cũ với nội dung khác |
| **Processing state** | `IN_PROGRESS`, `COMPLETED`, `UNKNOWN` | Phân biệt đang xử lý, hoàn tất, cần đối soát |
| **Business reference** | `orderId=101` | Tra cứu tác dụng thật |
| **Stored result** | `201`, `Location`, body hoặc domain result | Trả kết quả sau khi response đầu bị mất |
| **TTL** | Ví dụ 24 giờ sau hoàn tất | Giới hạn thời hạn nhận diện duplicate |
| **Recovery metadata** | Lease, attempt ID, transaction state | Phục hồi crash và xử lý đồng thời |

### Một lần retry với key cũ

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant I as Idempotency Store
    participant D as Database
    C->>S: POST /orders + K + P
    S->>I: Claim K, fingerprint P
    I-->>S: IN_PROGRESS
    S->>D: Tạo order 101
    D-->>S: COMMIT
    S->>I: COMPLETED, result order 101
    S--xC: Response bị mất
    C->>S: Retry POST + cùng K + P
    S->>I: Tìm K và so fingerprint
    I-->>S: Khớp, COMPLETED, result 101
    S-->>C: Trả kết quả theo hợp đồng, không tạo order 102
```

### Fingerprint là điều kiện quan trọng

Nếu client gửi lại key `K` nhưng thay quantity từ `1` thành `2`, đó **không phải cùng thao tác**. Server nên từ chối theo error contract, ví dụ `422` hoặc `409` tùy API, chứ không âm thầm trả kết quả cũ hoặc tạo order khác dưới cùng key.

### Scope tránh rò rỉ dữ liệu

Key phải được hiểu trong phạm vi phù hợp: tenant/account, method, endpoint, hoặc loại operation. Một user không được dùng key đoán được của user khác để lấy kết quả giao dịch của họ. **Vẫn phải xác thực và phân quyền khi retry**, kể cả khi key đã được lưu.

## 10. Request lặp đến khi thao tác cũ vẫn đang chạy

Timeout phía client có thể xảy ra trong khi server vẫn xử lý request đầu. Khi đó một retry có thể **chạy song song với attempt đầu**, không chỉ đến sau khi đã hoàn tất.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Orders API
    participant I as Idempotency Store
    C->>S: POST K P, attempt 1
    S->>I: Claim K = IN_PROGRESS
    I-->>S: Thành công
    Note over C: Hết thời gian chờ response
    C->>S: Retry POST K P
    S->>I: Tìm K, fingerprint khớp
    I-->>S: IN_PROGRESS
    S-->>C: 409/202/đợi theo hợp đồng
    Note over S: Không tạo xử lý lần thứ hai
    S->>I: COMPLETED, result 101
    C->>S: Truy vấn trạng thái theo hợp đồng
    S-->>C: result 101
```

Một API có thể:

- Trả `409 Conflict` với mã riêng **OPERATION_IN_PROGRESS**.
- Trả `202 Accepted` nếu thực sự dùng workflow bất đồng bộ.
- Đợi trong khoảng thời gian có giới hạn rồi trả kết quả đầu.
- Cung cấp `GET /operations/{id}` để client hỏi trạng thái.

**Không có status duy nhất bắt buộc cho mọi API khi key đang xử lý.** Cần phân biệt `409` do operation đang chạy với `409` do xung đột nghiệp vụ thông thường.

### Atomic claim bảo vệ race condition

Thiết kế sai:

```text
if key chưa tồn tại:
    tạo order
    lưu key
```

Hai request đến cùng lúc có thể cùng thấy key chưa có và tạo hai order. Hệ thống cần **claim key nguyên tử**, unique constraint/transaction và một state machine chống thực thi đồng thời.

Tránh chỉ lưu key trong memory của một instance: retry có thể được load balancer đưa đến instance khác.

## 11. Crash recovery: mất response không phải lỗi duy nhất

Xét những thời điểm server có thể crash:

| Điểm crash | Trạng thái có thể có | Rủi ro retry |
| --- | --- | --- |
| Trước khi claim key | Chưa nhận thao tác | Thường có thể gửi lại khi đúng hợp đồng |
| Sau claim `IN_PROGRESS`, trước nghiệp vụ | Key bị treo | Recovery phải giải phóng/tiếp tục an toàn |
| Sau commit order, trước khi lưu kết quả key | Order tồn tại, key chưa `COMPLETED` | Có thể tạo order lần hai nếu phục hồi sai |
| Sau lưu `COMPLETED`, trước response | Đã có kết quả bền vững | Duplicate có thể replay hoặc query |
| Sau gọi bên thanh toán, trước khi ghi kết quả | Payment outcome chưa chắc | Phải đối soát provider, không gửi charge mới mù quáng |

### Transaction và sự thật nghiệp vụ

Nếu order record và idempotency record nằm cùng một database, ứng dụng có thể phối hợp chúng bằng transaction và unique constraints.

```text
BEGIN
  claim/lock K theo scope
  kiểm tra fingerprint và state
  ghi order hoặc lấy order đã có
  ghi business_ref/result = order 101
  đánh dấu COMPLETED
COMMIT
```

Đây là **phác thảo**, không phải giao dịch chạy trực tiếp. Nếu cần đánh dấu `IN_PROGRESS` trong một transaction trước khi bắt đầu xử lý, phải thiết kế lease/recovery để không kẹt mãi và không chạy lại sau khi side effect đã xảy ra.

Nếu có payment provider hoặc message broker bên ngoài, transaction database **không thể rollback mọi bên thứ ba**. Cần downstream idempotency, outbox, dedup consumer, operation reference và reconciliation.

## 12. Ba kết quả của việc tra cứu trạng thái sau timeout

Một API có thể công bố:

```http
GET /operations/op-9ac71b HTTP/1.1
Host: api.example.test
Accept: application/json
```

Response được mô tả trong hợp đồng ví dụ:

### A. Đang xử lý

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-9ac71b","state":"IN_PROGRESS"}
```

**Hành động:** không tạo operation mới; chờ/poll theo chính sách, timeout và deadline.

### B. Đã thành công

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId":"op-9ac71b",
  "state":"SUCCEEDED",
  "resource":"/orders/101"
}
```

**Hành động:** lưu reference và kết thúc thao tác tạo order; không retry `POST`.

### C. Kết quả vẫn chưa rõ

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-9ac71b","state":"RECONCILING"}
```

**Hành động:** giữ định danh thao tác, theo dõi cho đến khi có trạng thái kết thúc hoặc chuyển quy trình hỗ trợ/đối soát. Không tạo payment hoặc order thứ hai.

### Tại sao `404` từ endpoint operation không đủ?

Nếu `GET /operations/K` trả `404`, có thể:

- Operation chưa được ghi nhận.
- Bản ghi chưa đồng bộ đến replica đang đọc.
- Bản ghi hết TTL.
- URI/scope không đúng.
- API che giấu thao tác do không có quyền.

**`404` không tự chứng minh request `POST` ban đầu chưa bao giờ được xử lý.** Chỉ khi hợp đồng có bảo đảm tra cứu đầy đủ, nhất quán và thời hạn xác định, client mới có thể dựa vào kết quả tra cứu để loại trừ việc đã áp dụng thao tác.

## 13. Phân biệt retry và reconciliation

Hai chiến lược khôi phục có mục tiêu khác nhau:

| Chiến lược | Việc client làm | Khi nào phù hợp? |
| --- | --- | --- |
| **Retry** | Gửi lại yêu cầu thực hiện thao tác | Khi lỗi có thể tự hồi phục **và** gửi lại an toàn |
| **Query/poll status** | Hỏi thao tác cũ đang ở trạng thái nào | Khi có operation ID hoặc endpoint trạng thái |
| **Reconciliation** | Đối chiếu order/payment với nguồn tin cậy | Khi response thất lạc, hệ thống phân tán hoặc key hết TTL |
| **Manual review** | Chuyển cho con người xác minh với thông tin đầy đủ | Khi không có nguồn tự động đủ tin cậy |
| **Compensation** | Thực hiện thao tác nghiệp vụ bù theo quy trình | Khi side effect đã xảy ra và cần hoàn tác hợp lệ |

**Không chọn compensation chỉ vì client thấy timeout.** Phải xác nhận trạng thái giao dịch và điều kiện hoàn tác. Ví dụ không tự động hoàn tiền ngay khi chưa biết khoản thu đã thành công hay chưa.

### “Thử lại cho đến khi nhận được 200” là mục tiêu sai

Mục tiêu đúng là **một thao tác logic đạt trạng thái cuối mà client có thể xác minh**. Server có thể trả `201 Created`, `202 Accepted`, `204 No Content` hoặc response công bố khác. Một số lỗi sau timeout đòi tra cứu, không phải cứ thấy thiếu `200` thì gửi lại `POST`.

## 14. Ví dụ hợp đồng: một ý định được xác nhận bằng reference bền vững

Giả sử một API thanh toán có tài liệu:

| Quy định | Ví dụ minh họa |
| --- | --- |
| Method, URI | `POST /payments` |
| Request body | `transactionRef`, `amount`, `currency` |
| Khóa chống trùng | Bắt buộc `Idempotency-Key` |
| Scope | Merchant/account + operation + key |
| So khớp input | Fingerprint của transactionRef, số tiền, tiền tệ và nguồn thanh toán |
| Thành công | `201` hoặc `200` theo cách tạo payment của API |
| Đang xử lý | Có trạng thái `PROCESSING` và endpoint truy vấn |
| Kết quả không rõ | `UNKNOWN`/`RECONCILING`, không cho tạo charge mới tự động |
| Key cũ, payload khác | Lỗi hợp đồng, ví dụ `422` hoặc `409` |
| Thời hạn lưu key | Ví dụ 24 giờ sau hoàn tất |
| Tra cứu trạng thái | `GET /payments/by-reference/{transactionRef}` nếu có triển khai |
| Downstream | Payment provider cũng nhận operation reference/key phù hợp |
| Retry | Chỉ cùng key/payload trong TTL, backoff/deadline |
| Bảo mật | Xác thực, phân quyền, không lộ payment cross-merchant |

Đây **chỉ là hợp đồng minh họa**, không phải cơ chế HTTP mặc định. Một API thật có thể dùng tên header, cách trả lỗi, TTL và URI trạng thái khác.

### Lợi ích của transaction reference

Nếu client bị timeout, nó có thể hỏi bằng **transaction reference** đã được tạo và lưu **trước khi gửi request**:

```text
Payment intent P:
    transactionRef = TX-1001
    idempotencyKey = K-P
    payload = (amount=1000, currency=VND, ...)
```

Khi app khởi động lại, nó có thể khôi phục thông tin của P để đối soát. Nếu chỉ sinh key trong RAM rồi mất đi sau crash, client có thể không tìm được thao tác cũ.

### Không dùng key làm bằng chứng sở hữu

Một operation ID hoặc idempotency key không thay thế authentication và authorization. Mọi endpoint tra cứu phải bảo vệ dữ liệu theo user/account/merchant, kể cả khi client biết đúng transaction reference.

## 15. Một thuật toán quyết định sau timeout

Thuật toán khái niệm:

```text
onAttemptFailure(operation, observation):

    if callerCancelled or overallDeadlineExceeded:
        markOutcomeUnknownIfNeeded()
        stopNewAttempts()
        return

    if errorIsPermanentConfigurationOrValidation(observation):
        return failureRequiresFix

    if operation.methodIsIdempotentAndContractRespected:
        if requestReplayable and failureMayBeTransient:
            return retryWithBudgetAndBackoff()
        return stop

    if operation.isNonIdempotent:
        if reliableProofPreviousAttemptNotApplied:
            if requestReplayable and failureMayBeTransient:
                return retryWithBudgetAndBackoff()

        if serverSupportsIdempotencyForThisEndpoint:
            keepOriginalKeyAndPayload()
            if statusEndpointAvailable:
                result = queryOperationState()
                if result == SUCCEEDED:
                    return successWithoutResubmission
                if result == IN_PROGRESS or result == UNKNOWN:
                    return waitOrReconcileAccordingToPolicy()
                if result == FAILED_FINAL:
                    return handleDocumentedFailure()

            if retryEligibleAndWithinKeyTTLAndBudget:
                return retrySameOperationKeyWithBackoff()

        return outcomeUnknownAndNeedsReconciliation

    return stopAndReport
```

### Điều kiện không được bỏ qua

- `requestReplayable`: body stream/file có thể được tạo lại **đúng dữ liệu**.
- `failureMayBeTransient`: phân biệt timeout thoáng qua với TLS certificate sai, host không tồn tại hoặc input không hợp lệ.
- `withinKeyTTL`: server vẫn giữ dấu thao tác; sau TTL có thể mất chống lặp.
- `overallDeadline`: timeout của từng attempt không thay thế deadline toàn bộ.
- `retryBudget`: tránh khuếch đại tải.
- `serverSupportsIdempotencyForThisEndpoint`: không tự suy chỉ từ việc có header trong request.
- `reliableProofPreviousAttemptNotApplied`: phải thực sự là bằng chứng; một `read timeout` chung **không đạt điều kiện này**.

**Cần công bố quy tắc thành công, thất bại cuối và trạng thái chưa xác định** trong SDK/API contract; không biến tất cả thành một exception `TimeoutError` thiếu thông tin.

## 16. Backoff, jitter, `Retry-After` và deadline

Một retry có thể an toàn về nghiệp vụ nhưng vẫn làm hệ thống quá tải nếu gửi quá nhanh.

### Exponential backoff có jitter

Ví dụ:

```text
baseDelay = 200 ms
maxDelay  = 2.000 ms

Retry thứ 1: random(0, 200 ms)
Retry thứ 2: random(0, 400 ms)
Retry thứ 3: random(0, 800 ms)
...
```

Công thức full jitter:

```text
cap(k)   = min(maxDelay, baseDelay * 2^k)
delay(k) = random(0, cap(k))
```

Với `k=0` là lần retry đầu tiên. Đây là **một chiến lược triển khai**, không phải bắt buộc của HTTP.

### `Retry-After`

Server có thể trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

Giá trị số nghĩa là **5 giây**. Header cũng có thể là một HTTP-date:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Với `429` hoặc `503`, client nên tôn trọng chỉ dẫn chờ khi thích hợp; nó **không thay thế** việc kiểm tra an toàn lũy đẳng. Nếu không còn thời gian để đợi, **dừng attempt mới** và giữ trạng thái cho việc tra cứu/đối soát, không âm thầm retry sớm hơn.

### Bốn giới hạn khác nhau

| Giới hạn | Chức năng |
| --- | --- |
| **Connect timeout** | Hạn chế thời gian thiết lập kết nối |
| **Per-attempt timeout** | Hạn chế mỗi lần gọi HTTP |
| **Overall deadline** | Hạn chế cả request, polling, backoff và retry của thao tác tương tác |
| **Max attempts/retry budget** | Hạn chế số lần gửi và tải gây ra |

Nếu `maxAttempts = 3`, đó là **tối đa ba lần gửi**, gồm lần đầu và hai lần retry. Nếu cấu hình `maxRetries = 3`, một số thư viện hiểu là ba lần gửi **thêm**, tức tối đa bốn lần gửi tổng cộng. Luôn đọc semantics của client/SDK.

### Timeout không “hủy giao dịch” ở server

Khi deadline client hết, việc đóng kết nối hoặc hủy future **không chứng minh** server đã ngừng xử lý. Server có thể còn thực hiện tác vụ nền, đang commit hoặc gọi dịch vụ ngoài. Nếu nghiệp vụ cần hỗ trợ hủy, hãy định nghĩa **cancel operation** riêng với state transition và điều kiện rõ.

## 17. HTTP/2 và HTTP/3: tín hiệu “chưa xử lý” phải thực sự đáng tin

HTTP/2 và HTTP/3 dùng framing/stream khác HTTP/1.1, nhưng **không thay đổi tính lũy đẳng của HTTP method**.

Trong một số tình huống, giao thức cung cấp tín hiệu có ý nghĩa hơn một timeout chung:

- HTTP/2 `GOAWAY` có **last-stream-ID** cho biết giới hạn stream có thể đã được xử lý. Các stream ID lớn hơn giới hạn đó có thể được xem là chưa xử lý trên kết nối liên quan và được cân nhắc gửi lại qua kết nối khác phù hợp.
- HTTP/2 `REFUSED_STREAM` có ý nghĩa stream bị từ chối **trước khi áp dụng xử lý**.
- HTTP/3 có tín hiệu từ chối request, ví dụ `H3_REQUEST_REJECTED`, được định nghĩa để cho biết request chưa được xử lý.

Tuy nhiên:

- **Không phải mọi stream reset đều chứng minh chưa xử lý.**
- Một `read timeout` sau khi gửi stream vẫn có thể xảy ra sau commit.
- Một số HTTP library chỉ trả exception mức cao và **không cho ứng dụng biết tín hiệu protocol chính xác**.
- Nếu có tầng gateway/proxy tự gửi request khác, phải xét **toàn bộ đường đi và các attempt**, không chỉ client-to-gateway connection.

Đừng chỉ nhìn “HTTP/2” hoặc “HTTP/3” mà cho phép retry `POST` vô điều kiện. Chỉ dùng tín hiệu **cụ thể và đáng tin cậy** nếu thư viện cùng hợp đồng cho phép.

## 18. Java `HttpClient`: không biến timeout của POST thành retry vô điều kiện

Ví dụ sau dùng Java 11+ với một API **giả định** đã công bố `POST /orders` hỗ trợ `Idempotency-Key` và `GET /operations/{operationId}`. Mục tiêu minh họa là **giữ định danh thao tác**, nhận biết response chưa rõ và **tra cứu** trước khi quyết định gửi lại.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public class UnknownOutcomeDemo {
    private static final String BASE = "http://localhost:8080";

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        // Sinh một lần cho MỘT ý định.
        // Production cần lưu operationId, key và payload bền vững.
        String operationId = UUID.randomUUID().toString();
        String key = UUID.randomUUID().toString();
        String payload =
            "{\"clientOrderRef\":\"" + operationId + "\","
          + "\"sku\":\"BOOK-42\",\"quantity\":1}";

        HttpRequest create = HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/orders"))
            .timeout(Duration.ofSeconds(3))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .header("Idempotency-Key", key)
            .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8))
            .build();

        boolean outcomeUncertain = false;
        try {
            HttpResponse<String> response = client.send(
                create, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            System.out.println("POST status: " + status);
            System.out.println("POST body: " + response.body());

            if (status == 502 || status == 503 || status == 504
                    || status == 500) {
                // Với POST, không suy chắc backend đã rollback.
                outcomeUncertain = true;
            } else if (status == 202) {
                // Công việc có thể đang xử lý, cần đọc API contract.
                outcomeUncertain = true;
            } else if (status >= 200 && status < 300) {
                System.out.println("API đã báo thành công.");
                return;
            } else {
                System.out.println(
                    "Đọc error contract trước khi sửa hoặc thử lại.");
                return;
            }
        } catch (IOException transportFailure) {
            // Ví dụ không retry POST trong catch.
            // Exception này chưa cho biết server đã commit chưa.
            System.out.println("Không nhận được kết quả chắc chắn: "
                + transportFailure.getClass().getSimpleName());
            outcomeUncertain = true;
        }

        if (outcomeUncertain) {
            HttpRequest statusRequest = HttpRequest.newBuilder()
                .uri(URI.create(BASE + "/operations/" + operationId))
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> statusResponse = client.send(
                    statusRequest, HttpResponse.BodyHandlers.ofString());
                System.out.println("Operation lookup status: "
                    + statusResponse.statusCode());
                System.out.println("Operation lookup body: "
                    + statusResponse.body());

                // Production: parse đúng schema state SUCCEEDED,
                // PROCESSING, FAILED_FINAL, RECONCILING...
                // KHÔNG coi 404 của lookup là bằng chứng POST chưa commit,
                // trừ khi API bảo đảm tra cứu nhất quán như vậy.
            } catch (IOException lookupFailure) {
                System.out.println(
                    "Chưa đối soát được: " + lookupFailure.getMessage());
            }

            System.out.println(
                "Giữ operationId và key; chưa tạo POST mới mù quáng.");
        }
    }
}
```

### Các giới hạn có chủ ý của ví dụ

- **API thử nghiệm phải thực sự hỗ trợ** cả `Idempotency-Key` lẫn endpoint trạng thái. Không phải HTTP tự cung cấp những khả năng này.
- Mã tạo `operationId`/key trong RAM. Production cần lưu bền vững trước khi gửi, để app restart vẫn biết thao tác cũ.
- Không tự retry `POST` ngay khi bắt `IOException` hoặc nhận `504`.
- Mã chỉ **in response trạng thái**, không parse JSON, không thực thi polling và không triển khai đầy đủ deadline/retry budget.
- `IOException` có thể gồm lỗi cấu hình cố định; không mặc định là transient.
- `202` có thể đi kèm workflow đã được chấp nhận; cách theo dõi cụ thể do hợp đồng quyết định.
- `404` từ lookup không mặc định nghĩa POST chưa từng xử lý.
- `BodyPublishers.ofString` dùng dữ liệu cố định; stream/file chỉ đọc một lần cần cơ chế replay riêng.
- Khi một POST đã được xác minh thành công, client không nên gửi thao tác đó thêm lần nữa.
- Với `InterruptedException`, ví dụ cho exception truyền ra để caller kiểm soát hủy; mã thực phải xử lý interruption đúng chính sách.

**Giá trị lớn nhất của ví dụ không phải vài dòng HTTP client, mà là việc giữ được ý định ban đầu và tách “không nhận response” khỏi “chưa có nghiệp vụ”.**

## 19. Nếu phải retry POST, chính xác những gì phải giữ nguyên?

Giả sử API đã hỗ trợ deduplication và cho phép retry:

| Thành phần | Yêu cầu khi gửi lại |
| --- | --- |
| Method | Vẫn là `POST` của đúng operation |
| Target endpoint | Đúng URI/operation đã công bố |
| Idempotency key | **Giữ nguyên** với cùng thao tác |
| Business reference | **Giữ nguyên** |
| Request body | Tái tạo tương đương theo fingerprint của API |
| Currency/amount/recipient | Không tự thay đổi giữa attempt |
| Content-Type/schema version | Phù hợp hợp đồng, không thay ý nghĩa |
| Authentication | Có thể refresh hợp lệ, **không thay scope ngoài ý định** |
| Attempt/trace ID | Có thể thay cho mục đích quan sát, không phải key nghiệp vụ |
| Timeout/deadline | Theo ngân sách còn lại, không reset vô hạn |
| Retry-After | Tôn trọng nếu có và áp dụng |
| Payload stream | Có thể mở/tái tạo lại đúng dữ liệu |

### Lỗi dễ gặp

```text
attempt 1:
    key = UUID_A
    POST /payments amount=1000

read timeout

attempt 2:
    key = UUID_B  <-- Sai: đã biến retry thành một thao tác mới!
    POST /payments amount=1000
```

Cũng không nên thay số tiền, người nhận hoặc tạo `transactionRef` mới vì ứng dụng nghĩ “lần trước thất bại”. **Khi chưa biết kết quả lần trước, thay đổi định danh sẽ làm mất khả năng đối soát cùng ý định.**

## 20. `curl`: thực hành với API giả định

Những lệnh sau dành cho API **do bạn tự triển khai trên localhost**. Không khẳng định endpoint đang tồn tại hay mặc định hỗ trợ idempotency. Chỉ dùng dữ liệu test.

### 20.1. Gửi POST có operation ID và key cố định

```bash
curl -i \
  --connect-timeout 2 \
  --max-time 3 \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: test-operation-1001' \
  --data '{"clientOrderRef":"test-operation-1001","sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

`--max-time 3` giới hạn thời gian **một transfer** theo curl, không có nghĩa server sẽ rollback sau 3 giây.

### 20.2. Kiểm tra operation status

```bash
curl -i \
  -H 'Accept: application/json' \
  http://localhost:8080/operations/test-operation-1001
```

Đọc body/status theo hợp đồng API. Nếu trạng thái `SUCCEEDED` trả reference `/orders/101`, lưu reference và **không tạo order lần hai**.

### 20.3. Retry cùng key chỉ khi contract cho phép

Nếu API hỗ trợ retry cùng key/payload, chạy lại lệnh `POST` từ mục 20.1. Kiểm tra có **một order logic**, không chỉ kiểm tra status.

**Không tự bật `curl --retry-all-errors` cho POST có side effect** khi server không bảo đảm lũy đẳng. Tùy phiên bản curl, công cụ có thể retry thêm những lỗi mà ta không muốn phát lại một giao dịch.

### 20.4. Sử dụng key mới là thao tác mới

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: test-operation-1002' \
  --data '{"clientOrderRef":"test-operation-1002","sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Đây là **ý định độc lập** nếu người dùng thật sự muốn đơn mới. Không dùng mã `1002` để “sửa timeout” của thao tác `1001` khi kết quả của `1001` chưa xác minh.

### 20.5. Với GET, retry transport thường dễ hơn

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

`--retry 2` cho tối đa hai lần **thử lại** ngoài lần gửi đầu khi curl coi lỗi phù hợp; đây là minh họa **GET idempotent**, không đại diện cho `POST` tạo order.

## 21. Quy trình đối soát thanh toán sau timeout

Với thanh toán, một quy trình thực tế có thể chia thành những bước:

1. **Trước khi gửi:** tạo `transactionRef` duy nhất, idempotency key và payload; lưu lại ở client/backend theo độ bền cần thiết.
2. **Gửi lần đầu:** theo dõi attempt ID và trace ID; không coi chúng là business reference.
3. **Nếu response chắc chắn thành công:** ghi nhận payment ID và trạng thái đã xác minh.
4. **Nếu timeout/`504`:** đánh dấu **UNKNOWN/RECONCILING**, không tự tạo payment mới.
5. **Tra cứu nhà cung cấp/API:** dùng `transactionRef` hoặc operation ID được tài liệu hóa.
6. **Nếu SUCCEEDED:** kết thúc; không charge thêm.
7. **Nếu PROCESSING:** chờ/poll theo chính sách, không gửi thao tác song song.
8. **Nếu FAILED_FINAL và chưa có side effect:** xử lý lỗi cuối; tạo một ý định mới chỉ theo hợp đồng và quyết định nghiệp vụ.
9. **Nếu NOT_FOUND:** chỉ suy chưa xử lý nếu nguồn tra cứu được bảo đảm nhất quán và đầy đủ; nếu không vẫn là UNKNOWN.
10. **Nếu không đối soát được:** chuyển quy trình hỗ trợ/điều tra, giữ reference; không ghi sai rằng thanh toán thất bại.
11. **Sau khi có kết quả cuối:** đồng bộ order, inventory, notification theo các sự kiện/transaction ID được bảo vệ chống lặp.

### Tại sao cần nguồn trạng thái tin cậy?

Một replica đọc chậm có thể chưa thấy transaction đã commit ở node khác. Một payment provider có thể xử lý bất đồng bộ. Vì vậy **“chưa thấy bản ghi” không luôn có nghĩa “chưa từng có tác dụng”**.

Đối soát phải dùng nguồn trạng thái có hợp đồng rõ về **độ trễ, tính nhất quán và quyền truy cập**.

## 22. Kiểm thử unknown outcome bằng fault injection

Muốn kiểm thử đúng bài toán, chỉ trả `503` trước xử lý **chưa đủ**. Cần tạo được lỗi **sau commit nhưng trước khi response tới client**.

### Các vị trí nên thử

| Test point | Điều cố ý làm trong môi trường test | Mục tiêu quan sát |
| --- | --- | --- |
| A. Trước khi nhận request | Ngăn kết nối | Xem client có retry được khi chưa áp dụng |
| B. Sau khi nhận headers, trước khi nhận hết body | Cắt stream | Kiểm tra server/proxy không gây tác dụng sai |
| C. Sau khi claim key `IN_PROGRESS` | Kill worker | Có cơ chế recovery, không kẹt mãi |
| D. Sau commit business transaction | Làm mất response | Retry cùng key không tạo duplicate |
| E. Sau khi gọi payment provider nhưng trước khi ghi kết quả | Làm gián đoạn server | Reconciliation không charge lần hai |
| F. Khi operation đang chạy | Gửi duplicate đồng thời | Chỉ một owner xử lý |
| G. Khi key gần hết TTL | Gửi lại attempt muộn | Đúng lời hứa retention |
| H. Qua gateway/reverse proxy | Buộc `504` trong khi upstream tiếp tục | Không suy chưa xử lý |
| I. Client bị hủy | Ngắt chờ response | Server còn có thể xử lý; client vẫn tra cứu được |
| J. Tầng queue | Redeliver event sau side effect | Consumer không nhân email/payment/stock |

**Tất cả fault injection phải chạy trên hệ thống thử nghiệm và dữ liệu không có giá trị thật.** Không chủ động cắt response của thanh toán hoặc tạo giao dịch trùng trong production.

### Các assert quan trọng

```text
for one logical operation K:
    orderCount(K) <= 1
    paymentEffects(K) <= documentedMaximum
    duplicateAttemptCannotCreateNewOrder(K)
    lookupCanFindFinalStatusOrReconciliationState(K)
    keyAndFingerprintAreStableAcrossRetries(K)
    concurrentRequestsHaveSingleProcessingOwner(K)
    timeoutDoesNotForceBusinessStatusToFAILED(K)
```

Đây là giả mã kiểm thử. Một phương thức HTTP có thể được xử lý lại về mặt kỹ thuật, nên **đếm handler call không thay thế đếm hiệu ứng nghiệp vụ**.

## 23. Ma trận 24 ca đánh giá retry sau timeout

| Ca | Request/tình huống | Quan sát | Quyết định cần kiểm tra |
| --- | --- | --- | --- |
| T1 | `GET /lessons/42` | Read timeout | Có thể retry giới hạn nếu lỗi tạm thời |
| T2 | `GET` | TLS certificate không hợp lệ | Không retry vô hạn; sửa cấu hình |
| T3 | `POST /orders` không key | Read timeout | UNKNOWN, không retry mù |
| T4 | `POST /orders` có key còn hiệu lực | Read timeout | Giữ key, query hoặc retry theo hợp đồng |
| T5 | `POST /payments` | `504` | Đối soát provider; không tự tạo transaction mới |
| T6 | `POST /orders` | `502` sau upstream commit | Không coi `502` là rollback |
| T7 | `POST` | Chắc chắn chưa gửi attempt đầu | Có thể gửi lại khi đúng điều kiện và body replayable |
| T8 | `PUT /profiles/42` | Response `204` mất | Có thể retry; trạng thái đích vẫn đúng |
| T9 | `PUT` với `If-Match` | Retry nhận `412` | GET/đối soát, không tự suy lần đầu thất bại |
| T10 | `DELETE /documents/42` | Retry nhận `404` | Kiểm tra target và trạng thái cuối theo contract |
| T11 | `PATCH` increment `+1` | Read timeout | Không retry mù |
| T12 | `PATCH` set giá trị tuyệt đối | Read timeout | Chỉ retry khi contract thực sự lũy đẳng |
| T13 | `POST` có key | Duplicate đến khi `IN_PROGRESS` | Không chạy nghiệp vụ song song |
| T14 | `POST` có key | Retry sau `COMPLETED` | Replay hoặc trả cùng business reference |
| T15 | `POST` có key | Payload khác với key đã dùng | Trả lỗi mismatch; không tạo tác dụng mới |
| T16 | `POST` có key | Key đã hết TTL | Đối soát trước khi gửi thêm |
| T17 | `POST` có key | Hai tenant dùng cùng key | Scope phải tách biệt; không lộ dữ liệu |
| T18 | `POST` có key | Store idempotency unavailable | Không bypass nếu dedup là yêu cầu an toàn |
| T19 | `GET /operations/K` | `404` trên replica chậm | Không tự suy operation chưa xử lý |
| T20 | `POST /jobs` | `202 Accepted` | Poll job theo contract, không tạo thêm job |
| T21 | `POST` | `429` có `Retry-After: 30` | Không retry trước chỉ dẫn; dừng nếu deadline ngắn |
| T22 | `GET` | `503` hồi phục thành `200` | Retry có backoff và giới hạn |
| T23 | Payment provider | Timeout sau charge | Dùng provider reference/downstream idempotency |
| T24 | API + gateway + SDK | Mỗi tầng tự retry | Có budget chung; tránh nhân lưu lượng |

### Các ca cần thêm cho hệ thống thực

Ngoài ma trận trên, thử trường hợp:

- Client restart, cần khôi phục key/reference đã lưu trước khi gửi.
- Một request bị cancel nhưng server vẫn hoàn tất.
- Request body là stream không replayable.
- CDN/gateway cấu hình deadline khác với origin.
- Hai thao tác có body giống nhau nhưng **key khác nhau** là hai ý định hợp lệ.
- Callback/webhook trả trễ hoặc được gửi lặp.
- Server mất kết quả lưu key nhưng business record vẫn còn.
- Authorization thay đổi khi client truy vấn kết quả cũ.

## 24. Observability: chứng minh điều gì đã xảy ra

Khi điều tra một timeout, cần liên kết dữ liệu từ **client → gateway → origin → database/side effects**.

| Dữ liệu | Giá trị chẩn đoán |
| --- | --- |
| Operation/business reference | Liên kết một ý định nghiệp vụ |
| Idempotency key (hoặc fingerprint đã che an toàn) | Nhận diện các attempt cùng ý định |
| Attempt ID | Phân biệt lần gửi thứ nhất/thứ hai |
| Trace/span ID | Theo dõi qua gateway, service và worker |
| Method, URI đã chuẩn hóa | Biết endpoint và ngữ nghĩa lặp |
| Loại timeout | Connect, write, read, gateway, overall deadline |
| Thời điểm nhận request và commit | Phân biệt lỗi trước/sau tác dụng |
| HTTP status từ từng tầng | Biết `504` do gateway hay origin |
| Idempotency state | `IN_PROGRESS`, `COMPLETED`, `UNKNOWN` |
| Business resource ID | Order/payment thực tế đã tạo |
| Downstream transaction ID | Đếm thanh toán/email/queue effect |
| Retry count và delay | Phân tích amplification, `Retry-After` |
| Kết quả tra cứu và độ nhất quán nguồn | Biết `NOT_FOUND` có đáng tin không |

**Trace ID và idempotency key không giống nhau.** Trace phục vụ quan sát; key được server dùng để chống xử lý trùng theo hợp đồng. Retry có thể có attempt/trace span mới nhưng giữ nguyên operation ID/key.

Tránh log token, cookie, số thẻ, body nhạy cảm hoặc key chứa dữ liệu cá nhân. Các thông tin dùng để đối soát phải được bảo vệ theo chính sách quyền truy cập và retention.

## 25. Những hiểu nhầm phổ biến

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Timeout nghĩa là server chưa xử lý.” | Server có thể đã commit rồi mất response |
| “`504` bảo đảm upstream chưa hoàn thành.” | Chỉ biết gateway không nhận response đúng hạn |
| “Client cancel thì server rollback.” | Không có bảo đảm rollback tự động |
| “TCP ACK chứng minh database đã ghi xong.” | ACK chỉ ở lớp truyền tải |
| “`100 Continue` nghĩa POST thành công.” | Chỉ là interim response, không phải kết quả cuối |
| “POST cùng body thì retry được.” | Hai body giống nhau vẫn có thể là hai ý định khác |
| “Thêm `Idempotency-Key` là đủ.” | Server phải thật sự hỗ trợ và triển khai dedup |
| “Key mới cho mỗi retry an toàn hơn.” | Có thể tạo operation mới và nhân tác dụng |
| “`404` khi query operation chứng minh không từng xử lý.” | Có thể lag/TTL/scope/quyền |
| “`412` sau retry nghĩa lần đầu thất bại.” | Lần đầu có thể đã thay ETag |
| “DELETE lặp trả `404` là vi phạm lũy đẳng.” | Status khác không tự làm đổi tác dụng cuối |
| “Idempotent nghĩa response luôn giống nhau.” | Idempotency nói về hiệu ứng dự định |
| “`202` nên retry POST cho tới `201`.” | Thường phải theo dõi job theo contract |
| “`429` retry càng sớm càng tốt.” | Phải tôn trọng rate limit/`Retry-After` |
| “Idempotency key bảo vệ vĩnh viễn.” | Retention/TTL giới hạn hiệu lực |
| “Timeout mỗi attempt là deadline tổng.” | Còn backoff và nhiều attempt |
| “Body nào cũng gửi lại được.” | Stream/file có thể không replayable |
| “HTTP/2 reset luôn có nghĩa chưa xử lý.” | Chỉ một số tín hiệu protocol cụ thể bảo đảm điều đó |
| “Một record order nghĩa payment chỉ có một lần.” | Side effect ở provider/queue có thể bị lặp |
| “Chỉ cần nhận được HTTP 200 là xong.” | Phải xác minh trạng thái nghiệp vụ cuối |

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao một read timeout sau `POST /orders` không thể được diễn giải thành “đơn hàng chắc chắn chưa tạo”?

**Câu 2.** Client bị connect timeout. Có thể gửi lại một `POST` không? Cần chắc chắn điều gì?

**Câu 3.** `504 Gateway Timeout` khác `408 Request Timeout` ở vai trò và ý nghĩa nào?

**Câu 4.** Một payment provider đã ghi nợ nhưng response về gateway mất. Vì sao retry bằng transaction ID mới có thể nguy hiểm?

**Câu 5.** `PUT` với `If-Match: "v7"` sau timeout nhận `412`. Hai nguyên nhân khả dĩ là gì?

**Câu 6.** `DELETE` trả `204` rồi `404`. Điều này tự động chứng minh lần đầu xóa thành công hay vi phạm idempotency không?

**Câu 7.** `POST` có key `K` được server hỗ trợ. Sau timeout, client có nên tạo key `K2` cho lần gửi lại không?

**Câu 8.** Một operation-status endpoint trả `404`. Vì sao không nên tự kết luận giao dịch chưa hề được xử lý?

**Câu 9.** Khi server trả `IN_PROGRESS` cho cùng key sau timeout, client nên làm gì?

**Câu 10.** `Retry-After: 30` nhưng deadline còn 5 giây. Cách xử lý phù hợp?

**Câu 11.** Phân biệt idempotency key, business reference và trace ID.

**Câu 12.** Vì sao một transaction DB không thể rollback thanh toán do nhà cung cấp ngoài đã thực hiện?

**Câu 13.** Nêu ba thời điểm fault injection giúp kiểm tra unknown outcome.

**Câu 14.** Tại sao request body stream có thể khiến một retry lũy đẳng khó thực hiện chính xác?

**Câu 15.** Một client nhìn thấy `500` sau POST, nhưng database đã tạo đơn. Cần lưu gì để lần gửi lại không tạo đơn thứ hai?

**Câu 16.** Một giao dịch đã timeout nhưng hệ thống tra cứu cũng không sẵn sàng. Nên báo “thất bại” hay “chưa xác định”? Vì sao?

### Gợi ý trả lời

1. Server có thể đã commit nhưng response bị mất; timeout chỉ nói client không nhận response đúng hạn.
2. Có thể nếu có bằng chứng request chưa áp dụng, lỗi có khả năng hồi phục, request replayable và còn ngân sách; xét retry ngầm/attempt trước.
3. `408` liên quan server không nhận đủ request đúng hạn; `504` liên quan gateway chờ upstream quá hạn và không khẳng định upstream chưa commit.
4. ID mới làm provider/server có thể coi là giao dịch mới, dẫn đến ghi nợ lần hai.
5. Attempt đầu thành công làm ETag đổi, hoặc một actor khác đã sửa tài nguyên. Cần GET/đối soát.
6. Không. Trạng thái cuối có thể không đổi; cũng không thể suy nguyên nhân chỉ từ status thứ hai.
7. Không. Giữ cùng `K` và payload cho cùng ý định; chỉ tạo key mới cho thao tác mới thực sự.
8. Có thể do replica lag, TTL, scope, URI hoặc quyền; chỉ nguồn trạng thái có bảo đảm nhất quán mới đủ kết luận.
9. Không xử lý song song; chờ/poll/tra cứu theo hợp đồng và deadline.
10. Không retry trước chỉ dẫn để vượt deadline; dừng, giữ trạng thái và chuyển đối soát/điều phối nếu cần.
11. Key nhận diện thao tác cho dedup; business reference dùng tra cứu kết quả nghiệp vụ; trace ID để quan sát luồng.
12. Database transaction của ứng dụng không bao trùm side effect ở provider ngoài; phải có downstream key/reference và reconciliation.
13. Ví dụ: trước khi gửi, sau claim key trước commit, sau commit trước response, sau provider charge trước ghi kết quả.
14. Stream đọc một lần có thể không mở lại được; retry có thể thiếu/thay body. Cần nguồn tái đọc hoặc resume contract.
15. Scope + key + fingerprint + state + business reference/kết quả đã commit, cùng dedup nguyên tử và crash recovery.
16. “Chưa xác định”: chưa có bằng chứng thành công hay thất bại; ghi “thất bại” có thể khiến người dùng thực hiện thêm thao tác trùng.

## Ghi nhớ

- **Timeout là quan sát của client, không phải verdict về transaction server.** Request có thể chưa đến, đang xử lý hoặc đã commit nhưng response mất.
- **Connect timeout, write timeout, read timeout và `504` có mức độ chắc chắn khác nhau**. Không suy outcome chỉ từ tên exception.
- **Lũy đẳng của method giúp retry**, nhưng `POST`/`PATCH` không được mặc định bảo đảm; một API có thể bổ sung idempotency theo operation key và hợp đồng.
- **Giữ cùng key, business reference và payload cho cùng ý định**. Không tạo giao dịch mới để “sửa” một timeout chưa đối soát.
- **Tra cứu trạng thái có thể an toàn hơn retry**, nếu nguồn trạng thái đủ tin cậy; `404` của lookup không tự chứng minh request cũ chưa chạy.
- **`412`, `404` hoặc status khác sau retry không tự xác định kết quả của lần trước**. Phải xét trạng thái tài nguyên và tác dụng cuối.
- **Retry có giới hạn**: backoff, jitter, `Retry-After`, deadline, max attempts, replayable body và cancellation.
- **Kiểm thử lỗi sau commit** và tính đúng của dedup tại từng ranh giới, đặc biệt payment, queue, email và inventory.

Khi một HTTP request hết thời gian chờ, câu hỏi không phải chỉ là **“có nên gửi lại ngay?”**, mà là **“ta có bằng chứng gì về việc thao tác đã xảy ra, nếu gửi lại thì ai bảo đảm nó không xảy ra lần thứ hai, và có thể xác minh kết quả cuối bằng cách nào?”**. Đó là nền tảng để phục hồi lỗi truyền tải mà vẫn giữ nguyên ý định nghiệp vụ.
