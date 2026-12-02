# Thử lại (retry) nhằm phục hồi lỗi nào trong giao tiếp HTTP

## Mục tiêu bài học

Sau khi học xong, bạn có thể:

- Giải thích **retry** là gì, khi nào nó giúp phục hồi lỗi tạm thời (*transient failure*) và vì sao không thể dùng retry để sửa mọi HTTP status code.
- Phân biệt lỗi **trước khi gửi request**, lỗi **đang truyền**, lỗi **đợi response**, lỗi do gateway và lỗi ứng dụng; xác định khi nào kết quả của request **không chắc chắn**.
- Xác định những trường hợp thường đáng cân nhắc thử lại: lỗi mạng thoáng qua, `408`, `429`, `502`, `503` và `504`; nhận diện các trường hợp **không tự động thử lại**.
- Phân biệt **safe method**, **idempotent method** và thao tác **có thể bị nhân đôi tác dụng phụ**; hiểu vai trò của `Idempotency-Key` như một hợp đồng API riêng.
- Thiết kế retry có **giới hạn lần thử**, **timeout**, **deadline**, **exponential backoff**, **jitter** và hỗ trợ `Retry-After` khi phù hợp.
- Đọc request–response, phân tích các lỗi do proxy, cache, redirect và đường truyền; kiểm tra bằng `curl` và minh họa Java `HttpClient`.

Bài này thuộc chương **Thử lại và lũy đẳng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module đi từ URI, method, status code, header, body và phiên bản giao thức tới cache, redirect, content negotiation và lỗi truyền tải. **Retry** nằm ở điểm giao nhau giữa *độ tin cậy của kết nối* và *ngữ nghĩa của yêu cầu*: gửi lại HTTP request chỉ an toàn khi ta hiểu request ấy có thể đã được xử lý hay chưa.

> **Thông điệp trung tâm:** Retry phù hợp khi lỗi **có khả năng tự hết** và **việc gửi lại request không gây hậu quả nghiệp vụ sai**. Timeout hoặc mất kết nối không chứng minh server chưa thực hiện thao tác.

---

## 1. Retry là gì? Nó phục hồi loại lỗi nào?

**Retry** nghĩa là thực hiện lại một thao tác HTTP sau khi lần trước không đạt kết quả mong muốn, chẳng hạn:

1. Client xây dựng request.
2. Client gửi request đến server hoặc gateway.
3. Client nhận lỗi kết nối, hết thời gian chờ hoặc HTTP response báo tình trạng tạm thời.
4. Client **quyết định có nên gửi lại hay không**.
5. Nếu có, client đợi một khoảng thời gian phù hợp rồi gửi request mới theo chính sách đã định.

Ví dụ:

```text
Lần 1: GET /lessons/42 -> gateway trả 503 Service Unavailable
Đợi một khoảng ngắn theo chính sách retry
Lần 2: GET /lessons/42 -> 200 OK
```

Retry có ích nếu backend tạm quá tải hoặc instance vừa được khởi động lại. Tuy nhiên, nếu URI sai hoặc token không hợp lệ, gửi lại y nguyên thường chẳng cải thiện điều gì.

### Phân loại lỗi trước khi quyết định

| Nhóm lỗi | Ví dụ | Retry có thể hữu ích không? | Câu hỏi an toàn |
| --- | --- | --- | --- |
| **Lỗi mạng tạm thời** | Mất kết nối ngắn, TCP reset, kết nối bị đóng bất ngờ | Có thể | Request đã tới server chưa? |
| **Timeout** | Connect timeout, read timeout, request timeout | Có thể | Server có thể đã xử lý thành công không? |
| **Hạ tầng tạm thời** | Gateway mất upstream, backend bảo trì, quá tải | Thường có thể | Có `Retry-After` hoặc giới hạn tần suất không? |
| **Rate limiting** | `429 Too Many Requests` | Thường chỉ sau khi đợi | Retry ngay có làm quá tải thêm không? |
| **Lỗi client ổn định** | JSON sai, media type sai, thiếu quyền, URI sai | Thường không | Cần sửa request hoặc credential chứ? |
| **Xung đột nghiệp vụ** | Số dư không đủ, điều kiện cập nhật sai | Không retry mù quáng | Điều kiện/phiên bản tài nguyên có thay đổi không? |
| **Lỗi server không rõ nguồn gốc** | `500 Internal Server Error` | Chỉ khi có cơ sở đây là lỗi tạm thời | Thao tác đã có tác dụng phụ chưa? |

Bảng chỉ giúp **đánh giá**, không phải quy tắc retry tự động cho mọi ứng dụng. **An toàn nghiệp vụ** quan trọng ngang với khả năng lỗi tạm thời sẽ hết.

## 2. Lỗi trước khi gửi khác lỗi sau khi server có thể đã xử lý

Xem ba thời điểm lỗi trên đường đi:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant G as Gateway
    participant S as Server
    Note over C,G: Trường hợp A: chưa tạo được kết nối
    C-xG: Connect timeout
    Note over C: Request chưa được gửi qua kết nối này
    Note over C,S: Trường hợp B: đang truyền request
    C->>G: POST /orders (gửi được một phần)
    G-xC: Kết nối đứt
    Note over C: Không biết gateway/upstream đã nhận đủ chưa
    Note over C,S: Trường hợp C: server đã xử lý nhưng response thất lạc
    C->>G: POST /orders
    G->>S: Chuyển request
    S->>S: Tạo đơn hàng thành công
    S-->>G: 201 Created
    G-xC: Response thất lạc / read timeout
    Note over C: Client không biết đơn đã được tạo
```

### A. Lỗi trước khi request được gửi

Ví dụ kết nối tới đích không thiết lập được:

```text
connect timeout
connection refused (có thể tạm thời)
DNS lookup timeout (có thể tạm thời)
```

Nếu chắc chắn **chưa có byte request nào được gửi tới server**, thử lại có nguy cơ nhân đôi thao tác thấp hơn. Nhưng không nên mặc định mọi lỗi DNS hoặc kết nối đều tạm thời: tên miền không tồn tại, địa chỉ sai, cấu hình proxy sai hay chứng chỉ TLS không hợp lệ thường **không thể khắc phục chỉ bằng retry**.

### B. Lỗi khi đang gửi request

Một kết nối có thể bị reset sau khi client gửi **một phần** hoặc **toàn bộ** request. Client thường không thể khẳng định server đã nhận và xử lý bao nhiêu. Nếu có reverse proxy, load balancer hoặc cơ chế buffering, số byte client gửi không nói chắc số byte ứng dụng cuối cùng đã nhận.

Với `GET`, gửi lại thường đơn giản hơn. Với `POST` tạo giao dịch, gửi lại có thể tạo **hai giao dịch** nếu lần đầu đã được xử lý.

### C. Lỗi khi đợi response

Server có thể **đã commit giao dịch** nhưng response bị thất lạc. Đây là tình huống rủi ro nhất khi retry thao tác có tác dụng phụ:

```text
Client: gửi POST /orders
Server: tạo order #101, commit thành công
Đường truyền: response 201 bị mất
Client: thấy "Read timed out"
Client retry không bảo vệ -> server tạo order #102
```

**Timeout là điều client quan sát được, không phải bằng chứng server thất bại.** Chính vì sự không chắc chắn này, retry phải đi cùng tính lũy đẳng và hợp đồng API.

## 3. Status code nào thường liên quan tới retry?

Không có một danh sách “HTTP status cần retry” bắt buộc cho mọi client. Cần xét **ngữ nghĩa status, bối cảnh tạm thời, method, thời điểm lỗi và chính sách dịch vụ**.

| Status | Ý nghĩa ngắn gọn | Cách đánh giá retry |
| --- | --- | --- |
| `408 Request Timeout` | Server không nhận trọn request trong thời gian sẵn sàng đợi | Có thể thử lại trên kết nối mới nếu an toàn; cần xét request có tác dụng phụ |
| `429 Too Many Requests` | Client vượt giới hạn tần suất | Thường **đợi** theo `Retry-After` nếu có; không retry dồn dập |
| `500 Internal Server Error` | Server gặp lỗi không mong đợi | **Có điều kiện**: không chắc tạm thời; cần giới hạn và kiểm tra tác dụng phụ |
| `502 Bad Gateway` | Gateway nhận phản hồi không hợp lệ từ upstream | Thường đáng cân nhắc khi lỗi hạ tầng thoáng qua; kết quả phía upstream có thể không chắc chắn |
| `503 Service Unavailable` | Server tạm không phục vụ, thường do quá tải/bảo trì | Thường đáng cân nhắc sau khi đợi; tôn trọng `Retry-After` nếu có |
| `504 Gateway Timeout` | Gateway không nhận phản hồi upstream đúng hạn | Có thể retry, nhưng upstream **có thể đã thực hiện** request |
| `421 Misdirected Request` | Request được gửi đến server không thể tạo response cho authority/target đó | Có thể gửi lại qua **kết nối khác thích hợp**; không phải retry mù trên cùng kết nối |
| `425 Too Early` | Server không muốn xử lý request có nguy cơ bị replay, thường liên quan TLS early data | Chỉ retry theo cơ chế thích hợp, ví dụ gửi lại **không dùng early data**; không coi như lỗi quá tải phổ biến |

Một số status **thường không retry nguyên request y hệt**:

| Status | Vì sao retry mù thường không hữu ích? | Khi nào có ngoại lệ có kiểm soát? |
| --- | --- | --- |
| `400 Bad Request` | Request sai cú pháp hoặc không hợp lệ | Sửa request trước |
| `401 Unauthorized` | Thiếu/thất bại xác thực | Làm mới credential/token **một lần** rồi gửi lại có điều kiện |
| `403 Forbidden` | Không đủ quyền | Cần thay đổi quyền hoặc chính sách |
| `404 Not Found` | Không tìm thấy tài nguyên | Chỉ polling theo **hợp đồng eventual consistency**, không coi `404` là transient mặc định |
| `405 Method Not Allowed` | Method không được hỗ trợ | Dùng method đúng theo tài liệu |
| `409 Conflict` | Xung đột trạng thái tài nguyên | Đọc lại trạng thái, hòa giải xung đột rồi tạo request mới nếu cần |
| `412 Precondition Failed` | Điều kiện như `If-Match` không thỏa | Lấy lại validator, xử lý xung đột; không gửi lặp y nguyên |
| `413 Content Too Large` | Body vượt giới hạn | Giảm kích thước/chia tải lên theo hợp đồng |
| `415 Unsupported Media Type` | Media type/content coding request không được hỗ trợ | Chuyển đổi body và metadata đúng |
| `422 Unprocessable Content` | Server hiểu cú pháp nhưng không xử lý được nội dung | Sửa dữ liệu theo quy tắc nghiệp vụ |

**3xx redirect không đồng nghĩa retry lỗi.** Chuyển hướng theo `Location` có quy tắc HTTP riêng, nhất là khi thay đổi URI hoặc method; không cộng các lần redirect vô điều kiện vào một vòng lặp retry thiếu kiểm soát.

### `500` không phải giấy phép tự động thử lại

Một endpoint có thể trả `500` sau khi đã ghi dữ liệu nhưng gặp lỗi khi xây dựng response hoặc gọi hệ thống phụ. Với `POST` không được bảo vệ, retry trên `500` có thể nhân đôi tác dụng phụ. Hãy dựa trên hợp đồng, khả năng deduplicate và quan sát hệ thống trước khi bật retry cho thao tác ghi.

## 4. Retry và tính lũy đẳng (idempotency)

**Lũy đẳng** theo ngữ nghĩa HTTP là: nhiều request **giống hệt** được thực hiện liên tiếp có **tác dụng dự định lên server giống như** khi chỉ thực hiện một request. Điều đó **không có nghĩa** mọi lần retry đều trả cùng status, cùng body hoặc không tạo thêm log/metrics.

| HTTP method | Safe? | Idempotent theo ngữ nghĩa method? | Hướng xử lý retry |
| --- | --- | --- | --- |
| `GET` | Có | Có | Thường phù hợp retry nếu cần; lưu ý chi phí và giới hạn |
| `HEAD` | Có | Có | Tương tự GET |
| `OPTIONS` | Có | Có | Có thể retry trong giới hạn |
| `TRACE` | Có theo ngữ nghĩa HTTP | Có | Ít dùng và thường bị vô hiệu hóa vì rủi ro bảo mật |
| `PUT` | Không | Có | Có thể retry **cùng nội dung/đích** khi đã xác nhận hợp đồng và điều kiện |
| `DELETE` | Không | Có | Có thể retry **cùng yêu cầu**; kết quả status lần sau có thể khác |
| `POST` | Không | Không được bảo đảm | Chỉ retry khi ứng dụng có cơ chế bảo vệ hoặc xác nhận an toàn |
| `PATCH` | Không | Không được bảo đảm | Chỉ retry khi ngữ nghĩa thao tác cụ thể/idempotency của API cho phép |

**Safe** nghĩa là client không yêu cầu những **tác dụng làm thay đổi trạng thái** theo ngữ nghĩa phương thức, dù server vẫn có thể ghi log, đo metrics và thực hiện các hiệu ứng phụ không được người gọi yêu cầu. **Idempotent** nói về tác dụng dự định khi lặp request giống hệt.

### `PUT`: lũy đẳng không có nghĩa response giống nhau

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"nickname":"An"}
```

Giả sử lần đầu tạo tài nguyên, server có thể trả `201 Created`. Lần thứ hai đặt lại cùng trạng thái có thể trả `200 OK` hoặc `204 No Content`. **Tác dụng dự định cuối cùng** vẫn là `nickname = "An"`, nên tính lũy đẳng không bị phá vỡ chỉ vì response khác.

Tuy nhiên, nếu client đổi nội dung mỗi lần, ví dụ tạo timestamp mới, thì đó **không còn là request giống hệt** về mặt tác dụng. Hệ thống còn có thể có những side effect ngoài hợp đồng như gửi email mỗi lần cập nhật; cần kiểm thử ngữ nghĩa cụ thể của API trước khi retry tùy tiện.

### `DELETE`: lần thứ hai có thể trả `404`

```text
Lần 1: DELETE /documents/42 -> 204 No Content
Lần 2: DELETE /documents/42 -> 404 Not Found
```

Dù status khác nhau, tài nguyên vẫn **không tồn tại** sau cả hai lần. Nếu mục tiêu của client là bảo đảm tài nguyên không còn, `404` sau một lần xóa đã thành công có thể được hợp đồng coi là trạng thái đích đạt được; nhưng không nên tự động thay đổi ngữ nghĩa status mà chưa đọc tài liệu API.

### `POST`: ví dụ không an toàn để retry mù

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"productId":15,"quantity":1}
```

Nếu mỗi request `POST` tạo một đơn hàng mới, gửi hai lần có thể tạo **hai đơn hàng**. Ngay cả khi hai request có body giống nhau, **POST không được HTTP mặc định bảo đảm lũy đẳng**.

Đối với hành động tài chính, tạo đơn, gửi email, chuyển tiền hoặc phát hành vé, hãy tránh retry tự động nếu chưa có cơ chế chống lặp tác dụng phụ.

## 5. Khi nào có thể retry `POST`? Hợp đồng Idempotency-Key

Một số API cung cấp **idempotency key** để client có thể gửi lại cùng một thao tác logic khi kết quả lần trước không rõ. Cơ chế này cần **server hỗ trợ và công bố**; không thể chỉ tự thêm header rồi cho rằng đã an toàn.

Ví dụ API giả định cho phép header `Idempotency-Key`:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-attempt-7f89a2

{"productId":15,"quantity":1}
```

Lần đầu server tạo đơn hàng `#101` và lưu quan hệ giữa:

- **Phạm vi khóa** (ví dụ tenant, tài khoản, endpoint).
- **Idempotency key**.
- **Định danh thao tác/payload** để xác minh client không dùng lại key cho một thao tác khác.
- **Kết quả xử lý** hoặc trạng thái đang xử lý theo quy tắc API.

Nếu client timeout sau khi server xử lý, nó gửi lại **cùng key với cùng dữ liệu**. Theo hợp đồng đã hỗ trợ deduplication, server sẽ không tạo thêm đơn mới; có thể trả lại kết quả trước đó, hoặc phản hồi về trạng thái đang xử lý.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Orders API
    participant D as Database
    C->>S: POST /orders + Idempotency-Key: K
    S->>D: Kiểm tra K; tạo order 101 và ghi nhận K
    D-->>S: Commit thành công
    S--xC: Response 201 bị mất
    Note over C: Kết quả lần trước chưa rõ
    C->>S: Retry POST, cùng key K và cùng payload
    S->>D: Tra K và đối chiếu payload
    D-->>S: Đã có order 101
    S-->>C: Trả kết quả theo hợp đồng, không tạo order mới
```

### Những điều phải được công bố rõ

| Quy tắc | Vì sao quan trọng? |
| --- | --- |
| Header/tên trường để gửi key | `Idempotency-Key` chỉ có tác dụng nếu endpoint xử lý |
| Key tạo cho một **thao tác logic** | Dùng lại đúng key cho retry, tạo key mới cho thao tác mới |
| Phạm vi và thời gian lưu key | Key có thể hết hạn; retry sau TTL có nguy cơ thành thao tác mới |
| Cùng key nhưng payload khác | Phải phát hiện/ứng xử rõ; thường là lỗi hoặc xung đột theo hợp đồng |
| Hai request cùng key đến đồng thời | Cần kiểm soát tranh chấp và ghi nhận nguyên tử |
| Trạng thái khi lần đầu vẫn đang xử lý | API có thể trả trạng thái chờ, xung đột hoặc kết quả cuối cùng |
| Trường hợp có hệ thống phụ | Deduplication tại API không tự bảo đảm mọi email/thanh toán bên ngoài chỉ xảy ra một lần |

**Idempotency key không đồng nghĩa “exactly once” trên toàn hệ thống.** Nếu tạo đơn trong database và gửi yêu cầu tới bên thứ ba không nằm trong cùng giao dịch, cần thiết kế outbox, deduplication hoặc khả năng đối soát phù hợp. Cũng không nên coi mọi HTTP method lũy đẳng là một cam kết về xử lý giao dịch phân tán.

### Phương án khi server không hỗ trợ idempotency key

Với thao tác ghi mà lần trước đã timeout:

1. Không tự động gửi lại ngay một `POST` có thể tạo tài nguyên mới.
2. Dùng **mã tham chiếu nghiệp vụ** hoặc endpoint kiểm tra trạng thái nếu API hỗ trợ.
3. Truy vấn xem thao tác đã hoàn thành hay chưa.
4. Chỉ tạo request mới khi có đủ bằng chứng hoặc hợp đồng cho phép.
5. Nếu không thể xác minh, báo trạng thái **chưa chắc chắn** và thực hiện đối soát thay vì giả vờ thất bại.

Cách này đặc biệt quan trọng với thanh toán, đặt chỗ và thao tác không dễ đảo ngược.

## 6. `Retry-After`: đợi đúng lúc thay vì thử lại ngay

Khi bị quá tải hoặc giới hạn tần suất, server có thể hướng dẫn client chờ trước khi gửi request tiếp theo.

### `503 Service Unavailable` có `Retry-After`

```http
HTTP/1.1 503 Service Unavailable
Content-Type: text/plain; charset=utf-8
Retry-After: 5

Server đang bảo trì tạm thời.
```

`Retry-After: 5` chỉ **độ trễ 5 giây**. Client có thể chờ ít nhất khoảng được chỉ ra trước khi retry, nếu deadline tổng thể cho phép.

### `429 Too Many Requests` có `Retry-After`

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

Gửi lại ngay sau `429` có thể làm tăng tải, kéo dài thời gian rate limit hoặc khiến nhiều client cùng thất bại. Với API có rate limit, trước hết giảm tần suất và tôn trọng chỉ dẫn thời gian nếu được cung cấp.

### Cú pháp hai dạng

`Retry-After` hỗ trợ:

1. **`delay-seconds`:** số nguyên thập phân không âm, ví dụ `Retry-After: 3`.
2. **`HTTP-date`:** thời điểm tương lai theo cú pháp ngày HTTP, ví dụ:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Với HTTP-date, client phải tính thời gian còn lại và lưu ý chênh lệch đồng hồ. Nếu field không hợp lệ hoặc quá xa deadline, client cần dùng chính sách fallback rõ ràng; **không ngủ vô hạn**.

`Retry-After` cũng được dùng trong một số response **3xx** để chỉ thời gian tối thiểu trước khi thực hiện request chuyển hướng; đó là một trường hợp **redirect**, không phải đơn giản retry cùng URI. Không phải mọi `429`/`503` đều có `Retry-After`.

## 7. Backoff, jitter, giới hạn lần thử và deadline

**Retry ngay tức khắc, liên tục** thường làm lỗi quá tải nặng hơn. Một chiến lược thực tế thường dùng **exponential backoff có giới hạn** và **jitter**.

### Exponential backoff

Giả sử thời gian cơ sở là `200 ms`:

```text
Sau thất bại lần 1: tối đa 200 ms
Sau thất bại lần 2: tối đa 400 ms
Sau thất bại lần 3: tối đa 800 ms
...
Trần backoff: ví dụ 3.000 ms
```

Đây là **các giá trị ví dụ**, không phải tham số chuẩn của HTTP. Nếu nhiều client đều đợi đúng 200 ms, 400 ms, 800 ms, chúng vẫn có thể gửi lại cùng lúc và tạo “thundering herd”.

### Jitter: làm ngẫu nhiên thời điểm thử lại

Với **full jitter**, có thể chọn:

```text
backoffCap = min(maxDelay, baseDelay * 2^retryIndex)
delay = random(0, backoffCap)
```

Trong đó `retryIndex = 0` ứng với lần retry đầu tiên sau lần gửi đầu; `random(0, backoffCap)` chọn một độ trễ trong khoảng đó. Hành vi cụ thể và đơn vị thời gian do hệ thống quyết định.

| Lần gửi | Trạng thái | Trần độ trễ trước lần kế | Độ trễ thực tế với full jitter |
| --- | --- | --- | --- |
| 1 | Gửi ban đầu | 200 ms | Ngẫu nhiên từ 0 đến 200 ms nếu retry |
| 2 | Retry lần 1 | 400 ms | Ngẫu nhiên từ 0 đến 400 ms nếu retry |
| 3 | Retry lần 2 | — | Dừng nếu chính sách giới hạn **3 lần gửi tổng cộng** |

Cần phân biệt **max attempts** (bao gồm lần gửi ban đầu) với **max retries** (chỉ các lần gửi thêm). Nếu cấu hình `maxAttempts = 3`, chỉ có tối đa **hai lần retry**.

### Deadline và timeout là hai loại giới hạn khác nhau

- **Connect timeout**: thời gian chờ thiết lập kết nối.
- **Request/response timeout**: thời gian chờ một lần gọi HTTP theo API client.
- **Overall deadline**: thời gian tối đa cho **toàn bộ thao tác**, gồm các lần thử và thời gian đợi.
- **Retry budget**: giới hạn tổng số hoặc tỷ lệ retry để tránh làm dịch vụ quá tải khi lỗi lan rộng.

Ví dụ:

```text
Overall deadline: 8 giây
Per-attempt timeout: 2 giây
Tổng số lần gửi tối đa: 3
Backoff: có trần + jitter
Nếu không đủ thời gian thực hiện lần tiếp: dừng
```

Không cộng cứng ba lần timeout 2 giây rồi quên thời gian backoff. Và không nên bắt đầu retry mới nếu nó chắc chắn vượt deadline hoặc request đã bị người dùng hủy.

### Pseudocode chính sách retry

```text
deadline = now + totalTimeBudget
for attempt = 1 .. maxAttempts:
    if cancelled or deadlineExceeded:
        stop

    result = sendOnce(
        sameLogicalRequest,
        perAttemptTimeout <= remainingTime
    )

    if success:
        return result

    if not isTransient(result):
        return failureWithoutRetry

    if not isSafeToRepeat(sameLogicalRequest, result):
        return uncertainOutcomeOrFailure

    if attempt == maxAttempts:
        return lastFailure

    delay = recommendedRetryAfter(result)
            or exponentialBackoffWithJitter(attempt)

    if delay + minimumTimeForNextAttempt > remainingTime:
        stop

    wait(delay)
return lastFailure
```

Đây là **mô hình chính sách**, không phải thuật toán chuẩn HTTP. Với `Retry-After`, ứng dụng cần quy định cách phối hợp với deadline và backoff; không bỏ qua chỉ dẫn server chỉ để retry nhanh hơn.

## 8. Đọc một ví dụ request–response qua gateway

Giả sử client gửi:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Gateway trả:

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json

{"title":"Bad Gateway","status":502}
```

Lý do **có thể** là gateway không nhận được phản hồi hợp lệ từ upstream. Đây là trường hợp retry đáng cân nhắc cho `GET`, vì `GET` là safe/idempotent theo ngữ nghĩa. Nhưng các khả năng cần kiểm tra vẫn gồm:

- Gateway có đang trỏ tới upstream sai cấu hình lâu dài không?
- Lỗi chỉ xảy ra trên một instance hay tất cả instance?
- Số lượng request đồng thời có quá lớn không?
- Cache có thể phục vụ response hợp lệ đã lưu không?
- Client đã hết deadline chưa?

Một retry có backoff giới hạn có thể tìm được upstream khỏe mạnh và nhận:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"id":42,"title":"HTTP"}
```

Nhưng nếu route sai cấu hình kéo dài, retry chỉ làm tăng lưu lượng thất bại. **Số lần thử tối đa không phải giải pháp thay thế giám sát và sửa lỗi server.**

### `504 Gateway Timeout` đặc biệt nguy hiểm với thao tác ghi

`504` chỉ cho biết gateway không nhận phản hồi upstream đúng hạn; **không khẳng định upstream chưa hoàn tất thao tác**. Với `POST /payments` hoặc `POST /orders`, xử lý `504` phải cẩn trọng tương tự read timeout: kiểm tra idempotency hoặc trạng thái thao tác trước khi lặp.

## 9. Retry khác redirect, polling và cache validation

Một số hoạt động đều tạo nhiều HTTP request, nhưng không có cùng mục đích.

| Cơ chế | Mục đích | Dấu hiệu điển hình |
| --- | --- | --- |
| **Retry** | Thực hiện lại thao tác khi có lỗi hoặc thất bại tạm thời | Timeout, `503`, `429` |
| **Redirect** | Đi đến URI khác theo quy tắc HTTP | `301`, `302`, `303`, `307`, `308` cùng `Location` |
| **Polling** | Hỏi lại về trạng thái của một công việc bất đồng bộ | `202 Accepted`, endpoint `/jobs/{id}` |
| **Cache revalidation** | Kiểm tra response đã lưu còn hợp lệ | `If-None-Match`, `ETag`, `304 Not Modified` |
| **Token refresh** | Lấy credential mới rồi gọi lại có kiểm soát | `401` và quy tắc xác thực của API |

### `202 Accepted` không có nghĩa phải gửi lại thao tác tạo việc

Ví dụ:

```http
POST /exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"format":"csv"}
```

Server đáp:

```http
HTTP/1.1 202 Accepted
Location: /jobs/99

```

Nếu hợp đồng nói job đã được nhận để xử lý bất đồng bộ, **không retry POST chỉ vì chưa có file**. Client nên theo dõi `GET /jobs/99` theo chính sách polling. Retry POST có thể tạo thêm job khác.

### `304 Not Modified` không phải lỗi cần retry

Khi cache/client gửi conditional request và nhận `304`, có nghĩa điều kiện cache phù hợp; xử lý theo quy tắc validation, không coi `304` là thất bại để retry vô hạn.

### `401` có thể cần làm mới token, nhưng không retry nguyên request vô hạn

Nếu token hết hạn, một client có thể refresh token thành công rồi gửi lại **một lần** theo chính sách. Nhưng đó là **khôi phục điều kiện xác thực**, không phải việc `401` tự trở thành lỗi tạm thời. Phải tránh vòng lặp refresh/retry bất tận.

## 10. Thiết kế chính sách riêng cho từng nhóm endpoint

Không nên áp một bộ retry mặc định cho **mọi method và mọi URI** trong ứng dụng.

| Endpoint minh họa | Tác dụng | Chính sách retry khả thi |
| --- | --- | --- |
| `GET /lessons/42` | Đọc dữ liệu | Retry giới hạn cho network timeout/`502`/`503`/`504` nếu không còn cache phù hợp |
| `HEAD /lessons/42` | Lấy metadata | Tương tự GET |
| `PUT /profiles/42` | Đặt trạng thái tài nguyên | Có thể retry request **giống hệt** khi hợp đồng PUT đúng lũy đẳng; xét `If-Match` nếu có |
| `DELETE /documents/42` | Xóa tài nguyên | Có thể retry theo ngữ nghĩa lũy đẳng; quy định cách hiểu `404` sau lần xóa trước |
| `POST /orders` | Tạo đơn | Chỉ retry tự động nếu API cung cấp idempotency/deduplication đủ an toàn |
| `POST /payments` | Chuyển tiền/thanh toán | Cần idempotency mạnh và khả năng đối soát; không retry mù khi kết quả chưa rõ |
| `POST /jobs` | Bắt đầu tác vụ nền | Không gửi lại chỉ vì kết quả job chưa có; dùng polling qua job ID |
| `PATCH /counters/42` với tăng `+1` | Thay đổi tương đối | Không retry mù, vì lặp sẽ tăng nhiều lần |

**`PUT` và `DELETE` là idempotent theo ngữ nghĩa phương thức HTTP**, nhưng ứng dụng vẫn phải thực thi đúng hợp đồng, xử lý điều kiện cạnh tranh và chi phí. `PATCH` có thể được thiết kế idempotent với patch document cụ thể, nhưng không được HTTP mặc định bảo đảm như `PUT`.

## 11. Minh họa Java `HttpClient`: retry có giới hạn cho GET

Đoạn mã sau minh họa một chính sách **riêng cho GET**, tối đa ba lần gửi, có timeout mỗi lần và backoff với jitter. Nó không phải HTTP retry framework hoàn chỉnh; phiên bản production cần thêm **deadline tổng**, parsing `Retry-After` đủ cả hai dạng, telemetry và quy tắc lỗi cụ thể của hệ thống.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public class RetryGetExample {
    private static final int MAX_ATTEMPTS = 3;

    private static boolean retryableStatus(int status) {
        return status == 408 || status == 429
            || status == 502 || status == 503 || status == 504;
    }

    private static long jitterDelayMillis(int attempt) {
        // attempt=1 -> giới hạn 200 ms, attempt=2 -> 400 ms
        long cap = Math.min(2_000L, 200L << (attempt - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    public static HttpResponse<String> getWithRetry(
            HttpClient client, URI uri) throws IOException, InterruptedException {

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .GET()
                .build();

            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString()
                );

                if (!retryableStatus(response.statusCode())
                        || attempt == MAX_ATTEMPTS) {
                    return response;
                }

                // Chỉ minh họa jitter; production phải tôn trọng
                // Retry-After của 429/503 và deadline tổng.
                Thread.sleep(jitterDelayMillis(attempt));
            } catch (IOException transportError) {
                if (attempt == MAX_ATTEMPTS) {
                    throw transportError;
                }
                Thread.sleep(jitterDelayMillis(attempt));
            }
        }

        throw new IllegalStateException("Không thể tới nhánh này");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpResponse<String> response = getWithRetry(
            client, URI.create("http://localhost:8080/lessons/42")
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

**Những giới hạn quan trọng của ví dụ:**

- Chỉ gửi lại `GET` nên không đại diện cho an toàn của `POST`/`PATCH`.
- `IOException` là nhóm lỗi vận chuyển; hệ thống thực cần phân biệt lỗi tạm thời với lỗi cấu hình như TLS certificate sai, DNS không tồn tại hoặc dữ liệu không thể gửi lại.
- `Thread.sleep` có thể bị ngắt; mã để `InterruptedException` truyền ra để bên gọi quyết định hủy thao tác. Nếu tự bắt, cần bảo toàn trạng thái interrupt khi thích hợp.
- `429` và `503` có thể có `Retry-After`; mã minh họa **chưa xử lý**, nên không sao chép nguyên xi thành retry policy production.
- `MAX_ATTEMPTS = 3` là **ba lần gửi tổng cộng**, không phải ba lần retry thêm.
- `BodyHandlers.ofString()` không tự xác nhận đây là JSON; ứng dụng cần đọc `Content-Type` và parse schema sau khi status thành công.

### Tách chính sách khỏi mã gửi HTTP

Trong ứng dụng thực tế, nên xây cơ chế retry có thể cấu hình:

```text
retryPolicy:
  eligibleMethods: [GET, HEAD]
  eligibleStatuses: [408, 429, 502, 503, 504]
  maxAttempts: 3
  perAttemptTimeout: 2s
  totalDeadline: 8s
  backoff: exponential-with-full-jitter
  maxBackoff: 2s
  respectRetryAfter: true
```

Đây là **cấu hình minh họa**, không phải YAML tiêu chuẩn của một thư viện nào. Với endpoint ghi, cần một policy khác gắn với khả năng lũy đẳng/deduplication.

## 12. Thực hành với `curl` và quan sát lỗi thật

Những ví dụ dưới đây dành cho API **do bạn tự triển khai** tại `http://localhost:8080` hoặc một môi trường thử nghiệm. Chúng không khẳng định endpoint tồn tại hay lỗi sẽ xảy ra đúng như kịch bản.

### 12.1. Retry GET có giới hạn

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

Ý nghĩa các tham số:

- `--retry 2` cho phép **tối đa hai lần thử lại** ngoài lần gửi ban đầu, tùy điều kiện lỗi mà phiên bản curl nhận diện.
- `--retry-delay 1` đặt khoảng đợi theo cấu hình ví dụ thay vì chiến lược backoff mặc định của curl.
- `--connect-timeout 2` giới hạn giai đoạn thiết lập kết nối.
- `--max-time 5` giới hạn thời gian **một lần transfer** theo cách curl áp dụng, không nên xem nó là bảo đảm deadline tổng cho toàn chuỗi retry.

Hỗ trợ retry theo từng status, lỗi timeout và tùy chọn khác có thể thay đổi theo phiên bản curl. Kiểm tra `curl --help all` và tài liệu của phiên bản cài đặt trước khi phụ thuộc chính xác vào một behavior.

### 12.2. Kiểm tra `Retry-After`

Nếu server giả định trả:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 3

```

hãy quan sát liệu client/thư viện có dùng giá trị này để tính lịch thử lại không. Khi tự lập trình, cần parse được cả số giây lẫn HTTP-date; tránh retry trước thời gian server khuyến nghị nếu yêu cầu đó còn nằm trong ngân sách thời gian.

### 12.3. Không retry POST tạo đơn nếu chưa có bảo vệ

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"productId":15,"quantity":1}' \
  http://localhost:8080/orders
```

Nếu response thất lạc hoặc timeout, **đừng lập tức chạy lại lệnh đó** trên hệ thống thực có tác dụng phụ. Kiểm tra trạng thái đơn hàng hoặc cơ chế idempotency của API.

Nếu hệ thống thử nghiệm **đã công bố hỗ trợ** `Idempotency-Key`, có thể dùng:

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-order-7f89a2' \
  --data '{"productId":15,"quantity":1}' \
  http://localhost:8080/orders
```

Khi kiểm tra retry, gửi lại **cùng key và cùng payload**, quan sát server có chỉ tạo **một thao tác logic** không. Không tạo key mới cho lần retry của chính thao tác đó. Ngược lại, không dùng key cũ cho một đơn hàng mới khác.

### 12.4. Khi nào cần `--retry-connrefused`?

Connection refused thường cho biết không có listener phù hợp hoặc dịch vụ chưa sẵn sàng. Một số công cụ như curl có tùy chọn cho phép coi tình huống này là lỗi tạm thời để retry. Chỉ bật khi **có cơ sở hạ tầng thực sự sẽ sớm sẵn sàng**, ví dụ health check khi khởi động; nếu host/port cấu hình sai, retry liên tục không có ích.

Đừng bật tùy chọn thử lại **mọi lỗi** một cách tùy tiện trên thao tác có tác dụng phụ: chính sách như vậy có thể phát lại `POST` thành công nhưng bị mất response.

## 13. Ma trận quyết định retry

Bảng sau giúp lựa chọn retry policy cho một API có cả đọc và ghi:

| Tình huống | Request | Kết quả quan sát | Quyết định gợi ý | Lý do |
| --- | --- | --- | --- | --- |
| T1 | `GET /lessons/42` | `503` tạm thời | Retry giới hạn, backoff | GET idempotent; hạ tầng có thể hồi phục |
| T2 | `GET /lessons/42` | `429` có `Retry-After: 10` | Đợi nếu deadline cho phép | Không tăng tải/rate limit |
| T3 | `GET /lessons/42` | `404` do URI sai | Không retry y nguyên | Cần sửa URI |
| T4 | `GET /lessons/42` | TLS certificate không hợp lệ | Không retry vô hạn | Cấu hình/bảo mật cần sửa |
| T5 | `GET /lessons/42` | Read timeout | Có thể retry | GET idempotent, nếu còn deadline |
| T6 | `POST /orders` | Connect lỗi chắc chắn trước khi gửi | Chỉ retry khi xác định an toàn | Cần bảo đảm chưa xử lý hoặc có idempotency |
| T7 | `POST /orders` | Read timeout sau khi gửi | Không retry mù | Có thể đơn đã tạo |
| T8 | `POST /orders` có key được server hỗ trợ | Response thất lạc | Retry cùng key/payload theo hợp đồng | Dùng deduplication |
| T9 | `PUT /profiles/42` | `502` | Có thể retry request giống hệt | PUT idempotent theo ngữ nghĩa, nhưng xét hợp đồng/điều kiện |
| T10 | `DELETE /documents/42` | `204` trước, `404` khi lặp | Xử lý theo mục tiêu hợp đồng | Trạng thái “không tồn tại” đã đạt |
| T11 | `PATCH /counters/42` tăng +1 | Timeout | Không retry mù | Có thể tăng hai lần |
| T12 | `POST /lessons` | `415` | Sửa media type/body | Retry y nguyên không giải quyết |
| T13 | `POST /lessons` | JSON sai, `400` | Sửa cú pháp | Lỗi client ổn định |
| T14 | `POST /payments` | `504` | Đối soát/idempotency trước retry | Upstream có thể đã thanh toán |
| T15 | `GET /lessons/42` | `502` kéo dài | Dừng khi hết budget | Tránh khuếch đại sự cố |
| T16 | `POST /jobs` | `202 Accepted` | Poll trạng thái job | Không tạo thêm job |
| T17 | `GET` qua cache | `304 Not Modified` | Dùng quy tắc cache validation | Không phải lỗi retry |
| T18 | `GET` | `401` do token hết hạn | Refresh có kiểm soát, rồi thử lại | Thay điều kiện xác thực, không retry y nguyên |

Bảng là **khuyến nghị thiết kế**, không thể thay thế hợp đồng endpoint hoặc đánh giá tác dụng phụ.

## 14. Retry cũng có thể khiến hệ thống tệ hơn

Nếu một server vốn quá tải nhận 1.000 request/giây, mỗi client lập tức gửi lại ba lần khi thấy lỗi, lượng request đến có thể phình lên nhiều lần. Đây là **retry amplification**: client cố khắc phục sự cố nhưng vô tình tạo thêm áp lực cho chính hệ thống đang gặp vấn đề.

Một số biện pháp:

- **Giới hạn số lần thử** và deadline tổng.
- **Exponential backoff + jitter** thay vì retry đồng loạt.
- **Retry budget**: giới hạn số request retry so với tổng lưu lượng.
- **Circuit breaker**: tạm ngừng gọi khi dependency lỗi kéo dài, mở lại theo chính sách.
- **Rate limiting / concurrency limiting**: tránh làm backend quá tải.
- **Tôn trọng `Retry-After`** và các chỉ dẫn giới hạn của API.
- **Không retry ở nhiều tầng cùng lúc mà thiếu điều phối**: SDK, gateway và service đều retry có thể nhân số lần upstream nhìn thấy.
- **Hủy khi người dùng hủy** hoặc request mất ý nghĩa; không tiếp tục retry ngầm sau deadline.
- **Quan sát và cảnh báo** khi số lần retry tăng, latency bị kéo dài hoặc tỷ lệ thành công cuối cùng giảm.

### Retry ở nhiều tầng: hiệu ứng nhân

Giả sử client cho tối đa **3 lần gửi**, gateway lại tự thử upstream tối đa **3 lần** cho mỗi request. Khi upstream luôn lỗi, một thao tác client có thể tạo tới **9 lần gọi upstream**. Nếu còn một service trung gian retry thêm, con số có thể lớn hơn.

Do đó cần rõ **tầng nào sở hữu retry**, retry cho những method/status nào, cách truyền deadline và idempotency key xuyên suốt, và cách giới hạn tổng tải.

## 15. Khả năng quan sát và kiểm thử hành vi retry

Retry thành công đôi khi che mất lỗi đang lặp lại. Một hệ thống khỏe phải phân biệt được **thành công ở lần đầu** với **thành công sau retry**.

### Những chỉ số nên ghi nhận

| Quan sát | Dùng để trả lời |
| --- | --- |
| Số lần thử trên mỗi thao tác logic | Có retry quá nhiều không? |
| Tỷ lệ retry theo status/lỗi transport | Loại lỗi nào xuất hiện nhiều nhất? |
| Latency tính cả backoff | Người dùng phải đợi bao lâu? |
| Tỷ lệ thành công sau retry | Retry có thực sự giúp hồi phục không? |
| Số request bị dừng do deadline/budget | Chính sách có chặn được vòng lặp không? |
| Idempotency key hit/mismatch | Có lặp thao tác ghi hoặc dùng sai key không? |
| `Retry-After` được dùng/bị bỏ qua | Client có tôn trọng hướng dẫn server không? |
| Tỷ lệ `429`, `503` từ các dependency | Có quá tải hoặc quota không? |

**Correlation ID / trace ID** giúp liên kết log giữa client–gateway–server. Nó **khác** idempotency key: trace ID phục vụ quan sát; idempotency key phục vụ nhận diện **một thao tác logic** cho deduplication theo hợp đồng. Một lần retry có thể có attempt ID mới nhưng giữ nguyên idempotency key.

Tránh ghi toàn bộ token, cookie, body nhạy cảm hoặc idempotency key có chứa dữ liệu cá nhân vào log không cần thiết.

### Kịch bản kiểm thử tối thiểu

1. **Tạm lỗi rồi hồi phục:** giả lập `503` một lần rồi `200`, xác nhận retry một lần và thành công.
2. **Lỗi kéo dài:** trả `503` liên tục, xác nhận dừng ở `maxAttempts` hoặc deadline, không vòng lặp vô tận.
3. **Rate limit:** trả `429` và `Retry-After`, xác nhận client đợi đúng chính sách.
4. **Lỗi client:** trả `400`/`415`, xác nhận không retry nguyên request.
5. **Mất response sau commit:** tạo đơn thành công nhưng cắt kết nối trước khi client nhận response; xác nhận API có idempotency thì không tạo hai đơn.
6. **POST không bảo vệ:** mô phỏng timeout, xác nhận client không tự động nhân đôi giao dịch.
7. **Hủy request:** người dùng/caller hủy, bảo đảm các lần retry kế tiếp dừng.
8. **Nhiều client đồng thời:** kiểm tra jitter hạn chế các đợt retry đồng thời.
9. **Nhiều tầng gateway/service:** đo tổng số lần gọi upstream để phát hiện retry amplification.
10. **Conditional/cached GET:** xác nhận client xử lý `304` theo cache validation thay vì retry như lỗi.

Để kiểm thử kết quả bất định, chỉ dựa vào **status cuối cùng** là chưa đủ: cần kiểm tra **số lần server thực thi tác dụng nghiệp vụ**, dữ liệu trong hệ thống và log của các hệ thống phụ.

## 16. Những hiểu nhầm phổ biến

| Hiểu nhầm | Điều cần nhớ |
| --- | --- |
| “Timeout nghĩa là server chưa xử lý.” | Server có thể đã commit rồi response mới bị mất |
| “Mọi `5xx` đều phải retry.” | Chỉ một số lỗi có khả năng tạm thời; `500` có thể xảy ra sau tác dụng phụ |
| “`429` thì retry càng nhanh càng tốt.” | Cần giảm tốc độ và đợi, thường theo `Retry-After` |
| “GET và POST retry giống nhau.” | GET safe/idempotent; POST không được bảo đảm lũy đẳng |
| “Idempotent nghĩa là status luôn giống nhau.” | Tác dụng dự định giống nhau; response có thể khác |
| “POST có cùng body thì chắc chắn chỉ tạo một bản ghi.” | Không nếu server không deduplicate theo hợp đồng |
| “Thêm `Idempotency-Key` là tự nhiên an toàn.” | Cần server hỗ trợ, kiểm tra payload, TTL và xử lý đồng thời |
| “Retry mọi lỗi mạng đều vô hại.” | Lỗi xảy ra sau khi request được gửi có kết quả không chắc chắn |
| “`Retry-After: 5` luôn là HTTP-date.” | Có thể là số giây; header hỗ trợ cả HTTP-date |
| “Tăng số lần retry luôn làm hệ thống bền hơn.” | Có thể làm quá tải nặng hơn và tăng latency |
| “Retry thành công nghĩa là không có lỗi cần giám sát.” | Retry có thể che sự cố upstream thường xuyên |
| “`202 Accepted` nghĩa là phải retry POST cho đến khi hoàn thành.” | Thường cần polling trạng thái công việc, không tạo thêm job |
| “`404` luôn là lỗi tạm thời.” | Chỉ có thể polling/retry theo hợp đồng eventual consistency cụ thể |
| “Idempotency key bảo đảm exactly once qua mọi dịch vụ.” | Vẫn cần xử lý giao dịch phân tán, side effect và đối soát |
| “`--retry 3` trong curl là ba lần gửi tất cả.” | Nó biểu thị số lần **thử lại** theo cách curl định nghĩa; cần phân biệt với maxAttempts của SDK |

## 17. Câu hỏi tự kiểm tra

**Câu 1.** Client gửi `POST /orders`, server tạo đơn thành công nhưng response bị mất. Client nhận read timeout. Có thể khẳng định đơn chưa được tạo không? Retry mù có rủi ro gì?

**Câu 2.** Vì sao một `GET` trả `503` thường phù hợp với retry hơn một `POST` tạo thanh toán nhận `504`?

**Câu 3.** `PUT` được coi là lũy đẳng nhưng lần thứ nhất trả `201`, lần thứ hai trả `200`. Điều đó có mâu thuẫn không?

**Câu 4.** `Retry-After` chấp nhận những dạng giá trị nào? Client nên làm gì nếu thời gian đợi vượt quá deadline?

**Câu 5.** Khi response là `429 Too Many Requests`, tại sao retry ngay lập tức có thể phản tác dụng?

**Câu 6.** Sự khác nhau giữa `maxRetries=3` và `maxAttempts=3` là gì?

**Câu 7.** `POST /jobs` trả `202 Accepted` cùng URI `/jobs/99`. Client cần retry POST hay theo dõi URI job?

**Câu 8.** `POST` có `Idempotency-Key` do client tự bịa nhưng server không hỗ trợ header này. Liệu retry đã an toàn chưa?

**Câu 9.** Tại sao `PATCH` kiểu “tăng bộ đếm thêm 1” nguy hiểm khi retry sau timeout?

**Câu 10.** Nếu HTTP client, gateway và backend đều retry tối đa 3 lần, tối đa bao nhiêu lần gọi ở tầng trong có thể xuất hiện khi mọi tầng đều dùng hết lượt?

**Câu 11.** Một response `415 Unsupported Media Type` có nên retry nguyên request không? Cần sửa gì?

**Câu 12.** Hãy nêu ít nhất bốn điều kiện bạn sẽ đặt trong một retry policy an toàn cho `GET`.

### Gợi ý trả lời

1. Không. Server có thể đã commit; retry mù có thể tạo hai đơn. Cần idempotency hoặc đối soát trạng thái.
2. `GET` safe/idempotent; `504` trên POST không chứng minh upstream chưa thanh toán.
3. Không. Lũy đẳng nói về tác dụng dự định, không bắt status/response giống nhau.
4. Số giây không âm hoặc HTTP-date. Nếu không đủ thời gian theo deadline, dừng/hoãn theo hợp đồng, không chờ vô hạn.
5. Nó tăng tải và có thể vi phạm giới hạn; cần tôn trọng `Retry-After` và backoff.
6. `maxRetries=3` thường cho tối đa bốn lần gửi tổng cộng; `maxAttempts=3` gồm lần đầu và tối đa hai lần gửi lại.
7. Theo dõi `/jobs/99` theo hợp đồng, không tạo job thứ hai.
8. Chưa. Phải có server-side deduplication và hợp đồng key/payload/thời gian lưu.
9. Nếu lần đầu đã tăng thành công, lặp lại có thể tăng lần thứ hai.
10. Có thể tới `3 × 3 × 3 = 27` lần gọi ở tầng trong, nếu ba tầng thực sự lồng nhau như giả định.
11. Không retry y nguyên; chọn media type/content coding input được server hỗ trợ và chuyển đổi body thật.
12. Chẳng hạn nhóm lỗi được retry, max attempts, per-attempt timeout, deadline tổng, backoff+jitter, `Retry-After`, cancellation, retry budget và telemetry.

## Ghi nhớ

- **Retry giải quyết các thất bại có thể hồi phục**, như lỗi mạng thoáng qua, quá tải/rate limit và một số status `408`/`429`/`502`/`503`/`504`. Nó **không sửa lỗi request sai ổn định**.
- **Timeout không nói chắc server đã hay chưa xử lý**, nhất là khi response thất lạc sau commit.
- **Lũy đẳng quyết định an toàn khi lặp**, không phải sự giống nhau của status. `GET` và các phương thức safe/idempotent thường dễ retry hơn `POST`/`PATCH`.
- **Thao tác ghi cần hợp đồng**: `Idempotency-Key` chỉ hữu ích nếu server thật sự deduplicate, xử lý đồng thời, kiểm tra payload và có chính sách TTL/trạng thái.
- **Retry cần có giới hạn**: max attempts, deadline, timeout, backoff, jitter, tôn trọng `Retry-After` và tránh khuếch đại tải.
- **Retry khác redirect, polling và cache revalidation**; không gửi lại một thao tác tạo việc chỉ vì kết quả công việc chưa hoàn tất.
- Khi debug HTTP, hãy đọc toàn bộ **method/URI → thời điểm lỗi → trạng thái request có thể đã xử lý → status/header → chính sách retry → tác dụng nghiệp vụ cuối cùng**.

Khi phải chọn giữa “thử lại ngay” và “xác minh kết quả”, hãy ưu tiên **xác minh hoặc cơ chế lũy đẳng** với những yêu cầu có tác dụng phụ không thể dễ dàng đảo ngược. Đó là nền tảng để hồi phục lỗi truyền tải mà không tạo thêm lỗi nghiệp vụ.
