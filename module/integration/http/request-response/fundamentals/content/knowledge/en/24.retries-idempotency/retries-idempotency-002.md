# Đánh giá khả năng thử lại theo phương thức, trạng thái và lỗi đường truyền

## Mục tiêu bài học

Sau bài học này, bạn có thể:

1. Đưa ra quyết định **retry, chờ rồi retry, kiểm tra kết quả trước, sửa request hoặc dừng** bằng cách kết hợp HTTP method, status code, loại lỗi mạng và hợp đồng API.
2. Phân biệt ba câu hỏi độc lập: **lỗi có thể tự hồi phục không**, **thao tác có an toàn khi lặp lại không**, và **request có thể gửi lại nguyên vẹn không**.
3. Hiểu sự khác biệt giữa **safe method**, **idempotent method**, thao tác nghiệp vụ có chống lặp và dữ liệu request body có thể phát lại.
4. Phân tích tình huống không nhận được response: lỗi trước khi gửi khác lỗi sau khi request có thể đã đến server; **timeout không chứng minh thao tác thất bại**.
5. Đánh giá những status thường được cân nhắc retry như `408`, `429`, `502`, `503`, `504` và những trường hợp không nên thử lại nguyên request như `400`, `401`, `404`, `409`, `412`, `415`.
6. Lập chính sách retry có giới hạn, `Retry-After`, exponential backoff, jitter, timeout/deadline và đo lường; vận dụng trong HTTP client Java.

Bài thuộc chương **Thử lại và lũy đẳng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Bên cạnh URL, method, status code, header, body, các phiên bản giao thức và kết nối, module chú trọng đọc lỗi truyền tải và hành trình request–response đúng ngữ nghĩa. Trọng tâm của bài không phải “retry bao nhiêu lần?” mà là **“request này có đủ điều kiện để được gửi lại hay không?”**.

> **Nguyên tắc quyết định:** Một status hay exception riêng lẻ không đủ để cho phép retry. Cần kết hợp **khả năng hồi phục của lỗi + tác dụng khi lặp + bằng chứng request đã được thực hiện hay chưa + khả năng tái tạo request + ngân sách retry**.

---

## 1. Một ma trận ba chiều thay vì một danh sách status

Giả sử HTTP client nhận `503 Service Unavailable`. Nếu request là `GET /lessons/42`, retry có thể hợp lý. Nhưng nếu request là `POST /payments` và kết quả giao dịch không rõ, tự gửi lại có thể gây **thu tiền hai lần**.

Tương tự, cùng một `POST /orders`, lỗi **trước khi request rời client** khác hẳn lỗi **sau khi server đã commit nhưng response mất trên mạng**.

Hãy đọc theo ba chiều:

| Chiều đánh giá | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Phương thức và tác dụng** | Lặp thao tác có đổi kết quả nghiệp vụ không? | `GET` đọc; `PUT` đặt trạng thái; `POST` tạo đơn |
| **Status HTTP** | Server/gateway đã phản hồi lỗi gì, có khả năng tạm thời không? | `429` cần giảm tốc; `503` có thể bảo trì |
| **Lỗi đường truyền và thời điểm** | Request đã được gửi/xử lý đến đâu, kết quả có chắc chắn không? | Connect timeout khác read timeout sau commit |

Hai điều kiện khác luôn đi kèm:

- **Replayability:** client còn có thể tái tạo chính xác method, URI, header và body của lần gửi hợp lệ không?
- **Retry budget:** còn thời gian, số lần thử, giới hạn lưu lượng và yêu cầu hủy từ caller không?

Từ đó mới quyết định. Chẳng hạn:

```text
GET + 503 + còn deadline           -> Có thể retry sau backoff.
POST tạo thanh toán + read timeout -> Xác minh giao dịch/dùng idempotency, không retry mù.
POST gửi XML + 415                 -> Sửa Content-Type và body, không retry y nguyên.
PUT đặt trạng thái + 502           -> Có thể retry nếu request giống hệt, vẫn phải xét điều kiện.
GET + TLS certificate sai          -> Sửa cấu hình tin cậy, không retry vô hạn.
```

Bảng trên là quy tắc định hướng. **Hợp đồng endpoint** có thể đặt điều kiện chặt hơn.

## 2. Phương thức HTTP quyết định mức độ an toàn khi lặp

### Safe và idempotent là hai thuộc tính khác nhau

Một method **safe** khi ngữ nghĩa của nó không yêu cầu thay đổi trạng thái server. Một method **idempotent** khi việc thực hiện nhiều request **giống hệt** có **tác dụng dự định** tương đương thực hiện một lần.

| Method | Safe theo HTTP? | Idempotent theo HTTP? | Đánh giá ban đầu khi retry |
| --- | --- | --- | --- |
| `GET` | Có | Có | Thường có thể retry lỗi tạm thời |
| `HEAD` | Có | Có | Thường có thể retry |
| `OPTIONS` | Có | Có | Có thể retry khi cần |
| `TRACE` | Có về ngữ nghĩa | Có | Hầu như không sử dụng; nhiều hệ thống vô hiệu hóa |
| `PUT` | Không | Có | Có thể retry **cùng trạng thái đích** nếu hợp đồng đúng |
| `DELETE` | Không | Có | Có thể retry **cùng thao tác xóa**; status có thể khác |
| `POST` | Không | Không được bảo đảm | Cần chứng cứ an toàn hoặc cơ chế chống lặp |
| `PATCH` | Không | Không được bảo đảm | Phụ thuộc nội dung patch/hợp đồng cụ thể |

**Safe không có nghĩa server tuyệt đối không ghi log hoặc metrics.** Các hiệu ứng phụ không được client yêu cầu vẫn có thể xảy ra. Và **idempotent không có nghĩa mọi response giống nhau**.

### `PUT`: cùng trạng thái đích, có thể khác status

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"displayName":"Minh"}
```

Lần đầu có thể trả `201 Created`, lần sau trả `200 OK` hoặc `204 No Content`. Nếu hai lần thực hiện đều có tác dụng dự định là `displayName = "Minh"` thì tính lũy đẳng vẫn giữ, dù status/body khác nhau.

Nhưng nếu client **thay payload giữa các lần gửi**, hoặc endpoint không thực hiện đúng ngữ nghĩa của `PUT`, không thể lấy tính lũy đẳng theo chuẩn để bảo đảm an toàn nghiệp vụ trong mọi triển khai.

### `DELETE`: lần sau có thể là `404`

```text
DELETE /documents/42 -> 204 No Content
DELETE /documents/42 -> 404 Not Found
```

Tác dụng mong muốn vẫn là “tài liệu không còn tồn tại”. Client cần biết hợp đồng có coi `404` sau retry là trạng thái cuối chấp nhận được hay yêu cầu xử lý khác. **Không tự sửa mọi `404` thành `204`** nếu hợp đồng không cho phép.

### `POST` và `PATCH`: không mặc định lũy đẳng

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Gửi hai lần có thể tạo hai đơn hàng. Với patch tăng bộ đếm:

```text
PATCH /counters/42
{"operation":"increment","by":1}
```

lặp lại có thể tăng bộ đếm hai lần. Một số API có thể thiết kế `POST` hoặc `PATCH` **lũy đẳng ở cấp nghiệp vụ**, nhưng đó phải là **lời hứa cụ thể** của endpoint, không phải thuộc tính mặc định của method.

### Bằng chứng request đầu tiên chắc chắn chưa được áp dụng

Một request `POST` chưa kịp gửi bất kỳ byte nào do lỗi xảy ra trước đó có thể được tạo và gửi lại mà **không nhân đôi tác dụng của lần đầu**. Tuy nhiên, chỉ được kết luận như vậy khi **có bằng chứng đáng tin cậy** rằng request chưa được áp dụng; **tên exception** từ một thư viện chưa chắc xác định được ranh giới đó.

HTTP cho phép client tự động retry method không mặc định lũy đẳng khi client có **kiến thức cụ thể rằng thao tác thực ra lũy đẳng**, hoặc **biết chắc lần gửi đầu chưa được áp dụng**. Proxy không nên tự ý retry một request không lũy đẳng nếu không bảo đảm tính an toàn ấy.

## 3. Lỗi đường truyền: giai đoạn xảy ra lỗi thay đổi quyết định

HTTP client có thể chỉ thấy một exception thay vì HTTP status. Lúc đó phải hỏi: **byte request đã đi tới đâu?**

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant S as Origin
    Note over C,G: A. Chưa thiết lập kết nối
    C-xG: Connect failed / timeout
    Note over C: Có thể thử kết nối lại nếu lỗi tạm thời
    Note over C,G: B. Request đang truyền
    C->>G: POST /orders, có thể chỉ gửi một phần
    G-xC: Connection reset
    Note over C: Chưa rõ upstream đã thực hiện request chưa
    Note over C,S: C. Server đã xử lý nhưng response mất
    C->>G: POST /orders
    G->>S: Chuyển request
    S->>S: Ghi đơn hàng #101
    S-->>G: 201 Created
    G-xC: Response thất lạc
    Note over C: Read timeout không chứng minh đơn chưa tạo
```

### A. Lỗi kết nối trước khi request được gửi

Ví dụ:

- Connect timeout vì máy chủ tạm không phản hồi.
- `ECONNREFUSED` do service vừa khởi động lại hoặc chưa lắng nghe.
- Lỗi phân giải DNS thoáng qua.
- Kết nối trong pool đã cũ, không còn dùng được.

Retry có thể giúp trong trường hợp tạm thời. Nhưng:

- DNS **NXDOMAIN** do hostname không tồn tại thường là lỗi cấu hình, không phải lỗi tạm thời.
- Chứng chỉ TLS sai, hostname không khớp hoặc chuỗi tin cậy không hợp lệ cần được sửa, **không bỏ xác thực TLS để retry**.
- Sai URL, sai port hoặc proxy configuration cố định sẽ không tự biến thành đúng sau nhiều lần gửi.

**Cần bằng chứng:** “connect timeout” của một attempt mới thường cho thấy attempt ấy chưa gửi HTTP message đến đích qua kết nối vừa tạo, nhưng thư viện có thể tự gửi lại ngầm hoặc ứng dụng đã thực hiện attempt trước đó. Hãy xét **toàn bộ thao tác logic**, không chỉ một exception.

### B. Lỗi giữa lúc đang gửi body

Ví dụ một request `POST` upload tệp lớn:

```http
POST /uploads HTTP/1.1
Host: api.example.test
Content-Type: application/octet-stream

[body 50 MB đang truyền]
```

Kết nối bị reset khi client đã gửi 30 MB. Không thể mặc định:

- Server chắc chắn chưa xử lý gì.
- Server đã nhận đúng 30 MB.
- Gateway chưa buffer đủ body để chuyển lên upstream.
- Server không tạo bản ghi/tệp tạm thời.

Retry toàn bộ upload chỉ phù hợp khi hợp đồng endpoint có xử lý an toàn: ví dụ upload có **upload ID**, byte ranges, checksum, trạng thái tiến độ và cách phát hiện phần đã nhận. Nếu không, việc gửi lại có thể lãng phí băng thông hoặc nhân đôi dữ liệu.

### C. Lỗi khi đợi response

Đây là tình huống khó nhất với thao tác ghi:

```text
Client gửi POST /payments
Origin xử lý và commit thanh toán thành công
Response 201 hoặc 200 bị mất do read timeout
Client nhận exception
```

Client **không biết giao dịch đã hoàn tất hay chưa**. Retry mù có thể nhân đôi thanh toán. Cần **idempotency key có server hỗ trợ**, truy vấn theo mã tham chiếu nghiệp vụ hoặc đối soát.

### D. Trả status từ gateway không chứng minh upstream chưa xử lý

`502 Bad Gateway` và `504 Gateway Timeout` có thể do gateway không nhận được response hợp lệ hoặc kịp thời từ origin. Một `504` sau `POST` **không phải bằng chứng** rằng origin chưa tạo đơn hàng.

Kết luận: **lỗi transport không trả status vẫn có ngữ nghĩa quan trọng**, và **có status 5xx từ proxy** cũng không loại trừ việc upstream đã thực hiện tác dụng phụ.

## 4. Đánh giá status theo khả năng tự hồi phục

Một HTTP status là thông tin về kết quả xử lý ở một lớp cụ thể. Không status nào tự cho biết **có thể lặp một tác dụng nghiệp vụ cụ thể hay không**.

| Status | Ý nghĩa thường gặp | Đánh giá retry có điều kiện |
| --- | --- | --- |
| `408 Request Timeout` | Server không nhận được request hoàn chỉnh trong thời gian cho phép | Có thể thử lại, nhưng vẫn xét phương thức/tác dụng và khả năng replay |
| `429 Too Many Requests` | Vượt rate limit | Đợi `Retry-After` nếu có; giảm tốc, retry trong ngân sách |
| `500 Internal Server Error` | Lỗi không mong đợi ở server | Chỉ retry khi có cơ sở lỗi là tạm thời và thao tác an toàn |
| `502 Bad Gateway` | Gateway không nhận được phản hồi hợp lệ từ upstream | Có thể tạm thời; upstream có thể đã thực hiện tác dụng phụ |
| `503 Service Unavailable` | Service quá tải hoặc bảo trì tạm thời | Thường có thể thử lại sau backoff hoặc `Retry-After` |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn | Có thể retry nếu an toàn; trạng thái upstream **không chắc chắn** |
| `421 Misdirected Request` | Kết nối/server hiện tại không phù hợp để xử lý request theo authority | Có thể gửi lại qua **kết nối khác phù hợp** theo ngữ nghĩa protocol |
| `425 Too Early` | Server tránh xử lý request có nguy cơ bị replay qua early data | Có thể thử lại **không dùng early data** khi client/protocol cho phép |
| `501 Not Implemented` | Server không hỗ trợ chức năng/method cần để thực hiện request | Không retry y nguyên trừ khi đã thay đổi điều kiện triển khai |
| `505 HTTP Version Not Supported` | Server không hỗ trợ phiên bản giao thức đó | Cần thay đổi thương lượng/khả năng protocol; không gửi y nguyên vô hạn |

**`408`, `429`, `502`, `503`, `504`** thường là nhóm *ứng viên* cho retry, chứ **không phải danh sách cho phép tự động mọi method**.

### `429` và `503` cần đặc biệt tôn trọng backpressure

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

Client nên giảm tần suất, cân nhắc chờ và không dùng retry tức thì như cách “vượt quota”. Nếu hết deadline, **dừng và báo lỗi**, không mở rộng thời gian chờ vô hạn.

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: text/plain; charset=utf-8

Hệ thống đang tạm bảo trì.
```

`Retry-After: 5` là gợi ý chờ **5 giây**. Header này cũng có thể chứa **HTTP-date**. Không phải mọi `429` hay `503` đều gửi `Retry-After`, và retry vẫn là quyết định của client.

### `500` không luôn là transient

Một `500` có thể xảy ra **sau khi server đã ghi dữ liệu thành công nhưng lỗi ở bước tạo response**. Với `POST`, thử lại `500` mà không có deduplication có thể tạo bản ghi kép. Với `GET` đọc dữ liệu, có thể retry có giới hạn nếu hệ thống có quan sát rằng `500` thường là lỗi thoáng qua.

## 5. Các status cần sửa hoặc đối soát thay vì retry nguyên request

| Status | Việc nên làm trước tiên | Vì sao không retry y nguyên? |
| --- | --- | --- |
| `400 Bad Request` | Sửa cú pháp request/body | Lỗi client ổn định |
| `401 Unauthorized` | Kiểm tra xác thực; có thể refresh token một lần theo hợp đồng | Gửi lại cùng credential sai không giúp gì |
| `403 Forbidden` | Kiểm tra quyền và policy | Thiếu quyền không phải lỗi mạng |
| `404 Not Found` | Kiểm tra URI hoặc trạng thái tài nguyên | Chỉ polling/retry khi API công bố eventual consistency |
| `405 Method Not Allowed` | Dùng method được endpoint hỗ trợ | Lặp method sai không thay đổi kết quả |
| `409 Conflict` | Lấy trạng thái mới và hòa giải xung đột | Cần thay đổi điều kiện/ý định, không lặp mù |
| `412 Precondition Failed` | Lấy validator mới, xem thay đổi hiện tại | `If-Match` cũ sẽ tiếp tục thất bại |
| `413 Content Too Large` | Giảm body hoặc dùng upload theo phần | Payload không tự nhỏ đi |
| `415 Unsupported Media Type` | Chuyển định dạng/coding của request | `Accept` response không sửa được input sai |
| `422 Unprocessable Content` | Sửa dữ liệu nghiệp vụ | Cú pháp hợp lệ nhưng chỉ dẫn không xử lý được |

### `409` và `412` có thể yêu cầu một request **mới**

Ví dụ client cập nhật tài liệu có điều kiện:

```http
PUT /documents/42 HTTP/1.1
Host: api.example.test
If-Match: "version-7"
Content-Type: application/json

{"title":"Bản sửa"}
```

Nếu `If-Match` không còn khớp, server trả:

```http
HTTP/1.1 412 Precondition Failed
ETag: "version-8"
```

Lặp lại **cùng `If-Match: "version-7"`** không giải quyết xung đột. Client cần đọc tài liệu mới, quyết định gộp thay đổi hay bỏ thao tác, sau đó tạo request phù hợp. **Đây là quy trình khắc phục xung đột, không phải retry nguyên request.**

Nếu request đầu tiên **đã thành công** nhưng response bị mất, retry `PUT` có `If-Match` cũ có thể nhận `412`. Không được suy ngược rằng lần đầu thất bại: kiểm tra trạng thái tài nguyên/ETag để xác nhận tác dụng đã đạt được hay chưa.

### `404` có ngoại lệ theo hợp đồng

Nếu ứng dụng tạo công việc bất đồng bộ, sau `202 Accepted` client có thể `GET /jobs/99` cho tới khi kết quả sẵn sàng. Trong một số hợp đồng eventual consistency, `404` tạm thời có thể được xem là tín hiệu tiếp tục polling. Nhưng **`404` của một URI nhập sai** không nên retry vô hạn.

### `401` sau khi làm mới token

Một client có thể refresh credential rồi gửi lại request **một lần có điều kiện**. Đó là **sửa điều kiện xác thực**, không phải `401` mặc định transient. Phải giới hạn chu kỳ refresh và xét tác dụng nghiệp vụ nếu request trước có thể đã xử lý.

## 6. Ghép phương thức với status: ma trận quyết định ban đầu

Bảng giả sử request không bị lỗi cấu hình, body replayable và còn ngân sách thời gian.

| Method/tác dụng | `408`/`502`/`503`/`504` | `429` | `400`/`415`/`422` | `409`/`412` | Timeout không rõ server đã xử lý |
| --- | --- | --- | --- | --- | --- |
| `GET`/`HEAD` | Thường retry giới hạn | Đợi theo chính sách | Sửa request | Đọc lại trạng thái/điều kiện | Thường retry được |
| `PUT` lũy đẳng đúng hợp đồng | Có thể retry **cùng request** | Đợi; xét tác dụng | Sửa input | Đối soát validator | Có thể retry nhưng kiểm tra điều kiện |
| `DELETE` lũy đẳng đúng hợp đồng | Có thể retry | Đợi nếu hợp đồng cho phép | Sửa request | Đối soát trạng thái | Có thể retry; có thể thấy `404` lần sau |
| `POST` tạo mới không có dedup | **Không retry mù** | Không retry mù khi chưa biết tác dụng | Sửa input | Đối soát | **Kiểm tra kết quả trước** |
| `POST` có cơ chế lũy đẳng ứng dụng được đảm bảo | Có thể retry cùng khóa/dữ liệu | Đợi và dùng lại khóa | Sửa có chủ đích; không đổi payload của cùng key | Theo hợp đồng dedup | Có thể retry cùng key trong TTL |
| `PATCH` thao tác tăng tương đối | **Không retry mù** | Chỉ khi đã bảo vệ lặp | Sửa input | Hòa giải trạng thái | Rủi ro nhân đôi thay đổi |
| `PATCH` được API thiết kế lũy đẳng | Có thể retry nếu đúng hợp đồng | Đợi và giới hạn | Sửa request | Đối soát điều kiện | Tùy chứng minh lũy đẳng thực tế |

Không có cột “retry tất cả 5xx”. Với request không lũy đẳng, tình huống upstream **đã commit rồi mới mất response** khiến cả `502`/`504` cũng cần đối soát.

### Một quy tắc sáu câu hỏi

Trước khi tự động gửi lại, hỏi:

1. **Lỗi có khả năng hồi phục?** Hay là lỗi cấu hình/validation/quyền?
2. **Đã có response HTTP?** Nếu có, status có hướng dẫn đợi hoặc sửa request không?
3. **Request thuộc loại an toàn để lặp?** Safe/idempotent theo method và đúng ngữ nghĩa endpoint, hoặc có cơ chế chống lặp?
4. **Có bằng chứng attempt trước chưa được áp dụng?** Nếu không, kết quả phải được coi là chưa chắc chắn với thao tác có tác dụng phụ.
5. **Có thể tạo lại chính xác request?** Body, stream, checksum, key, header và URI có sẵn để replay không?
6. **Còn retry budget?** Deadline, số lần thử, `Retry-After`, hủy từ người dùng, tải hệ thống?

Chỉ khi các điều kiện có thể đáp ứng và chính sách cho phép mới retry.

## 7. Body có replayable hay không cũng quyết định retry

Một method idempotent vẫn có thể **không dễ gửi lại** nếu body được tạo từ nguồn chỉ đọc một lần:

```text
PUT /large-file
Body đọc trực tiếp từ một stream không thể tua lại
Lần đầu truyền được 70%, kết nối đứt
Lần retry không còn đủ dữ liệu nguồn
```

Điểm phải kiểm tra:

| Thành phần | Điều cần bảo đảm khi retry |
| --- | --- |
| Method và URI | Cùng thao tác logic, không tự đổi endpoint tùy tiện |
| Body | Có thể tạo lại **cùng dữ liệu** và checksum nếu cần |
| Stream | Có thể mở stream mới hoặc nguồn dữ liệu tái đọc được |
| Authentication | Token/cookie hợp lệ nhưng không tự đổi ý nghĩa thao tác |
| Conditional header | `If-Match`/`If-Unmodified-Since` còn được hiểu đúng |
| Idempotency key | Giữ **cùng key** cho cùng thao tác; không tạo key mới cho mỗi attempt |
| Timestamp/signature | Nếu phải ký lại request, phải tuân cách server ràng buộc chữ ký và payload |
| Tham số sinh động | Tránh thêm nonce hoặc mã giao dịch mới làm request thành thao tác khác |

### Ví dụ Java với request body

`HttpRequest.BodyPublishers.ofString(...)` tạo từ chuỗi sẵn có nên dễ tạo lại cùng dữ liệu trong mỗi attempt. Nhưng request lấy body từ stream, generator ngẫu nhiên hoặc nguồn chỉ đọc một lần cần được thiết kế để cung cấp nguồn mới. Nếu framework tự replay, vẫn phải kiểm tra **ngữ nghĩa nghiệp vụ**: stream replayable không làm `POST` tự lũy đẳng.

### Không nhầm retry và resume

Với upload lớn, **resume theo offset** có thể hiệu quả và an toàn hơn gửi lại toàn bộ từ đầu, nhưng chỉ khi server công bố protocol upload theo phần, upload ID, byte ranges/checksum và cách xác nhận chunk đã nhận. HTTP `Range` chủ yếu được biết đến cho lấy dữ liệu theo phần; **không được tự suy endpoint upload hỗ trợ tiếp tục ghi** chỉ vì HTTP có cơ chế range.

## 8. Idempotency-Key: hỗ trợ retry khi thao tác không tự lũy đẳng

Giả sử API tạo đơn hàng có hợp đồng chống lặp:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-7a9b42

{"sku":"BOOK-42","quantity":1}
```

Server có thể ghi nhận một thao tác logic theo **key**, tài khoản, endpoint, payload và trạng thái xử lý. Client bị read timeout sau khi server đã tạo đơn, rồi gửi lại:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: op-7a9b42

{"sku":"BOOK-42","quantity":1}
```

Nếu server thực sự hỗ trợ deduplication đúng hợp đồng, nó có thể trả lại kết quả đã ghi nhận hoặc trạng thái xử lý, **không tạo đơn thứ hai**.

### Các điều khoản không thể bỏ qua

- **Phạm vi key:** theo tài khoản/tenant, operation, route hay toàn API?
- **Thời gian lưu:** key hết hạn khi nào? Retry sau TTL có thể tạo thao tác mới.
- **Ràng buộc với payload:** cùng key nhưng body khác phải được xử lý thế nào?
- **Đồng thời:** hai request cùng key đến cùng lúc phải được đồng bộ thế nào?
- **Trạng thái chưa kết thúc:** key đang xử lý sẽ trả response gì?
- **Tác dụng phụ bên ngoài:** lưu key ở API không tự bảo đảm việc gửi email, thanh toán qua hệ thống phụ chỉ diễn ra một lần.
- **Response khi retry:** trả lại status/body ban đầu hay tài nguyên hiện tại? Cần công bố rõ.

**Chỉ thêm `Idempotency-Key` ở client không đủ.** Server phải triển khai lưu dấu/đối soát và bảo vệ thao tác. Tên header này không nên được hiểu là mọi endpoint HTTP đều mặc định hỗ trợ.

### Nếu API không có cơ chế chống lặp

Khi `POST` có kết quả không chắc chắn:

1. Dừng retry tự động.
2. Dùng mã tham chiếu nghiệp vụ để truy vấn đơn/thanh toán đã được tạo chưa.
3. Nếu có endpoint truy vấn trạng thái, ưu tiên dùng nó.
4. Nếu không có cách xác minh, báo trạng thái **chưa xác định** và kích hoạt đối soát.
5. Chỉ gửi thao tác mới khi biết chắc không nhân đôi tác dụng.

Đối với chuyển tiền, đặt chỗ, tạo đơn và gửi thông báo không thể rút lại, bước xác minh quan trọng hơn mong muốn “nhận được HTTP 200 bằng mọi giá”.

## 9. Bằng chứng từ HTTP/2, HTTP/3 và lỗi stream

Các phiên bản HTTP thay đổi cách **đóng gói và truyền** request/response, không thay đổi ngữ nghĩa lũy đẳng của `GET`, `PUT` hay `POST`.

Trong HTTP/1.1, kết nối TCP bị đóng sau khi request được gửi có thể khiến client không biết trạng thái thực hiện.

Trong HTTP/2, **stream** độc lập trên cùng kết nối có thể bị reset hoặc kết nối có thể nhận frame `GOAWAY`. Trong một số trường hợp, protocol cung cấp thông tin rằng **một stream chưa được server xử lý**:

- `GOAWAY` có thông tin stream ID cuối mà peer **có thể đã xử lý**; những stream ID lớn hơn giá trị này có thể được xem xét retry qua kết nối mới theo ngữ nghĩa giao thức.
- `REFUSED_STREAM` biểu thị stream bị từ chối trước khi xử lý và có ý nghĩa khác với lỗi reset không rõ nguyên nhân.
- HTTP/3 cũng có những lỗi stream cụ thể, như `H3_REQUEST_REJECTED`, được dùng để báo request chưa được xử lý.

**Không được suy rằng mọi `RST_STREAM`, lỗi đọc kết nối hoặc timeout HTTP/2/3 đều bảo đảm “chưa xử lý”.** Thư viện HTTP có thể cung cấp thông tin lỗi ở mức cao đã mất chi tiết frame; cần dựa trên **tín hiệu protocol đáng tin cậy được thư viện bộc lộ**, không đoán từ một chuỗi exception.

Điểm cần nhớ: **bằng chứng request chưa được áp dụng** có thể cho phép gửi lại một request vốn không mặc định lũy đẳng, nhưng phải dùng đúng ngữ nghĩa lỗi của phiên bản protocol và bảo đảm chưa có tầng trung gian xử lý tác dụng nghiệp vụ.

## 10. Retry-After, backoff và ngân sách retry

Cho dù request an toàn để lặp, retry vẫn có thể làm dịch vụ quá tải hơn.

### `Retry-After`

Ví dụ:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 8
```

Giá trị là **8 giây**. Header cũng có thể chứa một **HTTP-date**:

```http
Retry-After: Wed, 21 Oct 2037 07:28:00 GMT
```

Với `429` và `503`, khi server cung cấp chỉ dẫn trì hoãn, client nên tôn trọng nếu còn deadline. `Retry-After` cũng có vai trò với một số redirect; đó là xử lý chuyển hướng, **không phải retry lại cùng target**.

### Exponential backoff và jitter

Một công thức minh họa cho **full jitter**:

```text
trầnDelay(k) = min(delayMax, delayBase * 2^k)
delay(k)     = số ngẫu nhiên trong [0, trầnDelay(k)]
```

Với `delayBase = 200 ms`, `delayMax = 3000 ms`:

| Retry thứ | Trần trì hoãn | Giá trị thực tế |
| --- | --- | --- |
| 1 (k=0) | 200 ms | Ngẫu nhiên 0–200 ms |
| 2 (k=1) | 400 ms | Ngẫu nhiên 0–400 ms |
| 3 (k=2) | 800 ms | Ngẫu nhiên 0–800 ms |
| Các lần sau | Tăng dần, tối đa 3000 ms | Ngẫu nhiên trong trần |

Nếu hàng nghìn client cùng gặp `503`, jitter giảm nguy cơ tất cả đồng loạt kết nối lại vào cùng thời điểm.

### Max retries khác max attempts

```text
maxRetries = 2  -> tối đa 3 lần gửi (1 ban đầu + 2 retry)
maxAttempts = 3 -> tối đa 3 lần gửi (gồm 1 ban đầu)
```

### Deadline tổng và timeout từng lần

| Giới hạn | Vai trò |
| --- | --- |
| Connect timeout | Chặn chờ thiết lập kết nối quá lâu |
| Per-attempt timeout | Chặn một request cố định kéo dài |
| Overall deadline | Chặn toàn bộ chuỗi gửi + backoff vượt ngân sách thời gian |
| Max attempts | Chặn số lần gửi |
| Retry budget | Chặn tổng lượng retry làm khuếch đại tải |
| Cancellation | Ngừng gửi khi caller/người dùng đã hủy |

Một retry policy có `maxAttempts=3` và mỗi lần timeout 2 giây **không tự đảm bảo** toàn bộ công việc hoàn tất trong 6 giây: còn thời gian backoff, kết nối, parse và xử lý. Deadline phải được truyền và áp dụng trên toàn hành trình.

## 11. Sơ đồ ra quyết định kết hợp các chiều

```mermaid
flowchart TD
    A[Quan sát lỗi hoặc status] --> B{Lỗi ổn định cần sửa request?}
    B -- Có --> C[Dừng retry, sửa hoặc xử lý lỗi]
    B -- Không --> D{Lỗi có khả năng tạm thời?}
    D -- Không --> E[Dừng và báo kết quả]
    D -- Có --> F{Có thể phát lại request chính xác?}
    F -- Không --> G[Dừng, phục hồi nguồn dữ liệu hoặc resume theo hợp đồng]
    F -- Có --> H{Lặp request có an toàn?}
    H -- Có --> I[Kiểm tra Retry-After và ngân sách]
    H -- Không --> J{Chắc chắn attempt trước chưa áp dụng?}
    J -- Có --> I
    J -- Không --> K{Có idempotency của API được bảo đảm?}
    K -- Có --> I
    K -- Không --> L[Kiểm tra trạng thái hoặc đối soát, không retry mù]
    I --> M{Còn deadline, budget và chưa hủy?}
    M -- Không --> N[Dừng]
    M -- Có --> O[Đợi backoff hoặc Retry-After]
    O --> P[Gửi attempt mới]
```

**Đây là quy trình phân tích**, không phải thuật toán chuẩn duy nhất. Với `421`, `425` hoặc lỗi stream, việc “thử lại” còn cần đúng điều kiện kết nối/early data; với một số `500` phải có bằng chứng lỗi tạm thời. Hệ thống thực tế cũng cần auth, tracing, policy của endpoint và các giới hạn khác.

## 12. Ví dụ Java: tách phần **quyết định** khỏi phần **gửi lại**

Đoạn Java dưới đây minh họa một **bộ phân loại chính sách** dựa trên method, status (nếu có), bằng chứng attempt trước chưa được áp dụng, khả năng chống lặp, replayability và retry budget. Mã **không tự gửi lại** nên dễ kiểm thử quyết định trước khi kết nối với một HTTP client thật.

```java
import java.util.Locale;

public class RetryDecisionExample {
    enum Action {
        RETRY_WITH_BACKOFF,
        WAIT_FOR_RETRY_AFTER,
        RECONCILE_FIRST,
        FIX_REQUEST,
        STOP
    }

    static boolean methodIdempotent(String method) {
        return switch (method.toUpperCase(Locale.ROOT)) {
            case "GET", "HEAD", "OPTIONS", "TRACE",
                 "PUT", "DELETE" -> true;
            default -> false;
        };
    }

    static Action decide(
            String method,
            Integer status,                // null nếu lỗi transport
            boolean previousNotApplied,    // BẰNG CHỨNG đáng tin cậy
            boolean apiIdempotencySupported,
            boolean requestReplayable,
            boolean retryBudgetAvailable) {

        if (!requestReplayable || !retryBudgetAvailable) {
            return Action.STOP;
        }

        boolean safeToRepeat = methodIdempotent(method)
            || apiIdempotencySupported
            || previousNotApplied;

        if (status == null) {
            return safeToRepeat
                ? Action.RETRY_WITH_BACKOFF
                : Action.RECONCILE_FIRST;
        }

        if (status == 429 || status == 503) {
            return safeToRepeat
                ? Action.WAIT_FOR_RETRY_AFTER
                : Action.RECONCILE_FIRST;
        }

        if (status == 408 || status == 502 || status == 504) {
            return safeToRepeat
                ? Action.RETRY_WITH_BACKOFF
                : Action.RECONCILE_FIRST;
        }

        if (status == 400 || status == 405
                || status == 413 || status == 415 || status == 422) {
            return Action.FIX_REQUEST;
        }

        if (status == 409 || status == 412) {
            return Action.RECONCILE_FIRST;
        }

        // 500, 401, 403, 404, 421, 425 và status khác
        // phải được đánh giá theo hợp đồng hoặc tín hiệu protocol.
        return Action.STOP;
    }

    public static void main(String[] args) {
        System.out.println(decide(
            "GET", 503, false, false, true, true
        )); // WAIT_FOR_RETRY_AFTER

        System.out.println(decide(
            "POST", null, false, false, true, true
        )); // RECONCILE_FIRST

        System.out.println(decide(
            "POST", null, false, true, true, true
        )); // RETRY_WITH_BACKOFF nếu API thật có deduplication
    }
}
```

**Giới hạn của đoạn mã minh họa:**

- `apiIdempotencySupported` chỉ đúng khi có **hợp đồng API, key/payload được giữ đúng và server đã triển khai**; không được đánh dấu `true` chỉ vì client gửi một header.
- `previousNotApplied` phải dựa trên **bằng chứng giao thức/transport đáng tin cậy**, không đoán bằng một lỗi chung chung.
- Code xử lý `429`/`503` ở mức “đợi theo chính sách”, chưa parse `Retry-After`, chưa tính overall deadline, chưa áp dụng jitter hoặc gửi request.
- `500` không được tự động retry ở đây; có thể bổ sung riêng khi có hiểu biết rằng trường hợp cụ thể transient và an toàn.
- `421`/`425` cần cách retry phù hợp với kết nối/early data nên không được xử lý như status quá tải chung.
- Nếu một server không thực hiện đúng ngữ nghĩa method, việc đánh giá lũy đẳng theo method đơn thuần không thể bảo đảm an toàn nghiệp vụ.
- Mã dùng **switch expression**, cần Java phiên bản hỗ trợ cú pháp này (Java 14+); có thể viết lại bằng `switch` thông thường với bản Java cũ.

Trong production, logic tương đương nên được kết hợp với **policy theo endpoint**, HTTP client, deadline, retry budget, parser status/error, `Retry-After`, cancellation và telemetry.

## 13. Thực hành phân loại kết quả với ví dụ HTTP

### Tình huống A: GET gặp quá tải

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
```

Đánh giá: `GET` safe/idempotent, `503` có khả năng tạm thời; nếu còn deadline và server cho phép, **chờ theo `Retry-After` rồi retry**. Nếu `Retry-After` là 5 giây nhưng caller chỉ còn 2 giây, dừng/đưa lỗi lên tầng gọi thay vì cố chờ.

### Tình huống B: POST tạo đơn gặp gateway timeout

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

```http
HTTP/1.1 504 Gateway Timeout
```

Đánh giá: `504` không nói origin đã hay chưa ghi đơn. Nếu không có cơ chế idempotency hoặc endpoint xác minh theo mã tham chiếu, **không retry mù**; truy vấn trạng thái/đối soát trước.

### Tình huống C: PUT có điều kiện bị `412`

```http
PUT /profiles/42 HTTP/1.1
Host: api.example.test
If-Match: "v3"
Content-Type: application/json

{"displayName":"Minh"}
```

```http
HTTP/1.1 412 Precondition Failed
```

Đánh giá: Dù `PUT` là idempotent, **không retry y nguyên** một điều kiện đã thất bại. Cần tải phiên bản tài nguyên mới và quyết định tiếp tục hay không.

### Tình huống D: POST gửi sai media type

```http
POST /lessons HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<lesson><title>HTTP</title></lesson>
```

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{"title":"Unsupported Media Type","status":415}
```

Đánh giá: Đổi media type và **chuyển dữ liệu thật sự sang định dạng được endpoint hỗ trợ**. Không retry nguyên request XML.

### Tình huống E: response bị mất khi server đã thành công

```text
POST /payments, transactionRef=TX-1001
Server xử lý và lưu thanh toán
Mạng đứt trước khi trả response cho client
Client thấy read timeout
```

Đánh giá: Đây là **outcome unknown** ở client. Kiểm tra `TX-1001` hoặc retry bằng **cùng idempotency key** nếu server bảo đảm hành vi đó. Nếu không có cơ chế, chuyển sang đối soát; không tự coi timeout = thất bại.

### Tình huống F: request được nhận cho công việc bất đồng bộ

```http
HTTP/1.1 202 Accepted
Location: /jobs/99
```

Đánh giá: `202` không có nghĩa request lỗi. Nếu hợp đồng xác định công việc đã được nhận, **poll trạng thái tại `/jobs/99`**; không gửi lại `POST` chỉ vì kết quả cuối cùng chưa có.

## 14. Thực hành kiểm thử có kiểm soát với `curl`

Các lệnh dưới đây là **ví dụ cho server thử nghiệm** tại `http://localhost:8080`. Chúng không khẳng định endpoint đang chạy hay có cơ chế retry/deduplication thực tế.

### GET với retry giới hạn

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  -H 'Accept: application/json' \
  http://localhost:8080/lessons/42
```

- `--retry 2` là **tối đa hai lần retry** ngoài lần gửi đầu, khi curl nhận lỗi mà phiên bản đó coi là retryable.
- `--retry-delay 1` đặt khoảng đợi minh họa, không dùng jitter.
- `--connect-timeout 2` giới hạn giai đoạn thiết lập kết nối.
- `--max-time 5` áp thời gian cho một transfer theo semantics curl; không nên suy nó là deadline tổng cho toàn bộ các lần thử.

Dùng `curl -v` và log server để đếm chính xác số request được gửi. Cách curl nhận diện status có thể retry và tính thời gian phụ thuộc phiên bản/cấu hình.

### Không bật retry mọi lỗi cho POST tạo giao dịch

```bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Nếu timeout mà không biết server đã tạo đơn chưa, đừng chạy lại nguyên lệnh một cách mù quáng. Không nên bật các tùy chọn retry quá rộng trên thao tác không lũy đẳng chỉ để cố đạt `200`.

### POST có idempotency **được API hỗ trợ**

```bash
curl -i \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: order-op-1001' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Nếu server thử nghiệm đã triển khai deduplication cho endpoint, thử gửi lại **cùng key và cùng payload** rồi kiểm tra cơ sở dữ liệu: một thao tác logic không được tạo ra hai đơn. Nếu server không hỗ trợ header, nó **không có tác dụng bảo vệ**.

### Kiểm thử lỗi xảy ra sau khi server xử lý

Muốn kiểm tra trường hợp khó, tạo một **fault-injection endpoint trong môi trường thử nghiệm**:

1. Nhận request `POST` và ghi dữ liệu.
2. Commit thành công.
3. Cố ý đóng kết nối trước khi gửi response.
4. Cho client retry theo policy đang kiểm thử.
5. Đếm bản ghi và các side effect, không chỉ kiểm tra exception của client.

Chỉ thực hiện trên **môi trường kiểm thử**, không chủ động cắt kết nối hay lặp giao dịch thật.

## 15. Ma trận 20 ca kiểm thử quyết định retry

| Ca | Method | Lỗi/status | Điều kiện kèm theo | Quyết định cần kiểm tra |
| --- | --- | --- | --- | --- |
| T1 | `GET` | `503` | Còn deadline | Retry có giới hạn |
| T2 | `GET` | `429` | `Retry-After: 10` | Đợi nếu ngân sách cho phép |
| T3 | `GET` | `404` | URI không tồn tại | Không retry y nguyên |
| T4 | `GET` | TLS certificate sai | Lỗi cố định | Dừng, sửa cấu hình |
| T5 | `GET` | Read timeout | Request replayable | Có thể retry |
| T6 | `HEAD` | `502` | Lỗi gateway thoáng qua | Retry giới hạn |
| T7 | `PUT` | `504` | PUT thật sự idempotent, body replayable | Có thể retry |
| T8 | `PUT` | `412` | `If-Match` đã lỗi | Đối soát, không retry nguyên request |
| T9 | `DELETE` | `204` rồi `404` khi gọi lại | Hợp đồng mục tiêu xóa | Kiểm tra trạng thái cuối thay vì coi status phải trùng |
| T10 | `POST /orders` | Read timeout | Không có deduplication | Truy vấn/đối soát trước |
| T11 | `POST /orders` | Read timeout | Key/payload ổn định, server deduplicate | Có thể retry theo hợp đồng |
| T12 | `POST /orders` | `502` | Không biết upstream đã xử lý | Không retry mù |
| T13 | `POST` | Lỗi kết nối **được xác minh trước khi gửi** | Body replayable | Có thể gửi lại theo policy |
| T14 | `PATCH` tăng +1 | `503` | Không có chống lặp | Không tự động retry |
| T15 | `PATCH` idempotent theo hợp đồng | `503` | Có chống lặp, body replayable | Có thể retry theo policy |
| T16 | `POST` | `415` | XML gửi tới endpoint JSON | Sửa serializer/body |
| T17 | `GET` | `500` | Chưa có bằng chứng lỗi transient | Không bật retry vô hạn; đánh giá thêm |
| T18 | `GET` | `421` | Có kết nối khác đúng authority | Xem xét gửi lại trên kết nối khác |
| T19 | `POST /jobs` | `202` | Có `Location` theo hợp đồng | Poll job, không tạo thêm job |
| T20 | `GET` | `304` | Request conditional để revalidate | Dùng cache validation, không coi là retry lỗi |

Khi kiểm thử, ghi lại **method/URI, body, request ID, idempotency key (nếu có), attempt count, status/exception, giai đoạn lỗi, thời gian chờ và tác dụng thực tế tại server**. Chỉ nhìn status cuối cùng **không đủ** để xác minh an toàn retry.

## 16. Retry nhiều tầng có thể khuếch đại sự cố

Giả sử:

```text
Client SDK: tối đa 3 lần gửi
Gateway: tối đa 3 lần gọi upstream trên mỗi request
Internal service: tối đa 3 lần gọi dependency trên mỗi request
```

Trong kịch bản mọi tầng dùng hết budget, một thao tác logic có thể dẫn đến tới:

```text
3 × 3 × 3 = 27 request đến dependency cuối
```

Đây là **retry amplification**. Lỗi càng nặng, lưu lượng tự retry càng có thể làm backend quá tải.

Biện pháp:

- Chỉ định **tầng sở hữu retry** cho mỗi loại lỗi.
- Truyền **deadline tổng** qua các service.
- Dùng **retry budget** để giới hạn lượng retry so với request bình thường.
- Áp dụng **jitter** để tránh các client đồng loạt thử lại.
- Giới hạn concurrency/rate; tôn trọng server backpressure.
- Có **circuit breaker** khi dependency lỗi kéo dài.
- Giữ cùng **idempotency key** xuyên suốt chuỗi attempt liên quan nếu API hỗ trợ.
- Không retry request đã bị caller hủy hoặc mục tiêu nghiệp vụ không còn.
- Đo tỷ lệ retry, latency tăng thêm và mức độ phục hồi thực tế.

Không nên giải quyết mọi `5xx` bằng việc tăng `maxAttempts`. Sự cố cấu hình, lỗi nghiệp vụ hoặc nghẽn kéo dài cần được sửa tận gốc.

## 17. Quan sát được tác dụng cuối cùng, không chỉ kết quả HTTP

Đánh giá khả năng retry cần **truy vết và đối soát** khi mất response.

| Dữ liệu quan sát | Mục đích |
| --- | --- |
| Correlation/trace ID | Liên kết các attempt và hệ thống trung gian |
| Attempt index | Biết lần gửi thứ mấy phát sinh lỗi |
| HTTP status hoặc loại exception | Phân loại response/transport |
| Phase chứng minh được | Biết lỗi trước gửi, đang gửi hay sau xử lý |
| Idempotency key | Nhận diện thao tác logic cho deduplication |
| Tên method/endpoint | Kiểm tra rủi ro lũy đẳng |
| Số lần thực thi nghiệp vụ | Phát hiện ghi hai lần dù client chỉ nhận một response |
| Retry delay và `Retry-After` | Kiểm tra backpressure |
| Deadline/budget bị cạn | Hiểu vì sao ngừng retry |
| Kết quả đối soát | Xác nhận tác dụng cuối khi response không chắc chắn |

**Trace ID không thay idempotency key.** Trace ID giúp quan sát đường đi; idempotency key giúp server nhận diện thao tác cần chống lặp theo hợp đồng. Một thao tác logic có thể có nhiều attempt/trace span nhưng giữ nguyên key.

Cũng không nên log đầy đủ token, cookie, thông tin thanh toán hoặc request body nhạy cảm. Truy vết phải được thiết kế phù hợp với bảo mật và quyền riêng tư.

## 18. Những hiểu nhầm cần tránh

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “`503` thì method nào cũng retry được.” | Trạng thái tạm thời chưa bảo đảm an toàn tác dụng nghiệp vụ |
| “`GET` không bao giờ có side effect.” | GET là safe theo ngữ nghĩa; server vẫn có thể log/đo metrics; API sai thiết kế cũng có thể gây side effect |
| “`PUT` retry thì response phải giống lần đầu.” | Idempotent là tác dụng dự định, không phải status/body giống nhau |
| “`POST` có cùng JSON thì tự nhiên lũy đẳng.” | Gửi hai POST có thể tạo hai tài nguyên |
| “Read timeout nghĩa là server chưa commit.” | Commit có thể thành công trước khi response mất |
| “`504` chứng minh upstream không làm gì.” | Gateway không biết kết quả upstream có thể đã commit |
| “Mọi `500` đều transient.” | Lỗi có thể kéo dài hoặc xảy ra sau side effect |
| “`401` nên retry y nguyên nhiều lần.” | Cần xử lý xác thực; có thể refresh một lần theo hợp đồng |
| “`412` cứ retry PUT cũ cho tới khi thành công.” | Precondition không khớp cần giải quyết xung đột |
| “Body stream nào cũng replay được.” | Có stream đọc một lần; phải có khả năng mở lại nguồn |
| “Có `Idempotency-Key` là bảo đảm exactly once mọi nơi.” | Phụ thuộc server, TTL, đồng thời và hệ thống phụ |
| “`Retry-After` luôn là số giây.” | Có thể là delay-seconds hoặc HTTP-date |
| “Backoff là đủ, không cần max attempts.” | Cần deadline, max attempts và budget |
| “`202` và `304` là lỗi nên retry.” | `202` thường dẫn đến polling; `304` là cache validation |
| “Mọi stream reset đều chứng minh chưa xử lý.” | Cần tín hiệu protocol cụ thể đáng tin cậy |
| “Thử lại ở mọi tầng làm hệ thống vững hơn.” | Có thể khuếch đại lưu lượng và làm sự cố nặng hơn |

## 19. Câu hỏi và tình huống tự kiểm tra

**Câu 1.** Vì sao `POST /payments` nhận `504` lại nguy hiểm hơn `GET /lessons/42` nhận cùng `504`?

**Câu 2.** Một `PUT` lũy đẳng có `If-Match: "v3"`, nhưng retry nhận `412`. Có thể kết luận lần đầu thất bại không? Cần làm gì?

**Câu 3.** Client nhận connection reset sau khi gửi toàn bộ body `POST`. Có thể khẳng định server chưa xử lý không?

**Câu 4.** Với `429 Too Many Requests` và `Retry-After: 20`, caller còn deadline 4 giây. Chính sách nên quyết định thế nào?

**Câu 5.** Một client retry upload bằng cùng URI nhưng body được đọc từ stream không thể tua lại. Vấn đề là gì?

**Câu 6.** `GET` trả `415`. Retry giữ nguyên request có khắc phục được lỗi không? Cần xem yếu tố nào?

**Câu 7.** `POST` có `Idempotency-Key` nhưng server không công bố hỗ trợ. Có thể tự động retry sau read timeout không?

**Câu 8.** Với `PATCH` kiểu tăng số lượng thêm `1`, điều gì xảy ra nếu attempt đầu đã thành công nhưng response mất?

**Câu 9.** HTTP/2 `GOAWAY` có thể cung cấp loại bằng chứng nào hữu ích hơn một connection reset chung chung?

**Câu 10.** Giải thích vì sao `maxRetries = 2` không đồng nghĩa `maxAttempts = 2`.

**Câu 11.** Khi `GET` nhận `500`, yếu tố nào giúp quyết định retry có ích hơn việc “cứ thấy 500 là retry”?

**Câu 12.** `POST /jobs` trả `202 Accepted` và `Location: /jobs/99`. Client nên làm gì?

**Câu 13.** Vì sao không nên tự bật retry ở SDK, gateway và service cùng lúc mà không chia sẻ ngân sách?

**Câu 14.** Kể ít nhất sáu dữ kiện cần ghi nhận khi điều tra một thanh toán có nghi ngờ bị thực hiện hai lần sau timeout.

### Gợi ý trả lời

1. `GET` safe/idempotent; `POST` thanh toán có thể đã thực hiện và lặp sẽ nhân tác dụng.
2. Không. Attempt đầu có thể đã cập nhật thành công rồi response thất lạc. Đọc trạng thái và validator hiện tại để đối soát.
3. Không. Gateway/upstream có thể đã nhận và xử lý; trạng thái kết quả chưa chắc chắn.
4. Không chờ 20 giây vượt deadline để retry; dừng và báo lỗi hoặc chuyển xử lý theo hợp đồng.
5. Request không replayable; retry có thể gửi dữ liệu thiếu/khác. Cần nguồn tái đọc hoặc protocol resume.
6. Retry y nguyên thường không; kiểm tra `Content-Type`/`Content-Encoding` của request body và hợp đồng endpoint.
7. Không. Header chỉ có tác dụng nếu server có deduplication và hợp đồng rõ.
8. Bộ đếm có thể tăng hai lần. Cần idempotency hoặc đối soát.
9. Có thể xác định một số stream chưa được peer xử lý; từ đó cân nhắc retry qua kết nối mới theo ngữ nghĩa protocol.
10. `maxRetries = 2` thường nghĩa một lần đầu cộng tối đa hai lần gửi lại; `maxAttempts = 2` gồm cả lần đầu.
11. Kiểm tra lỗi có transient không, method có an toàn không, kết quả đã có tác dụng chưa, deadline và bằng chứng vận hành.
12. Poll/truy vấn `/jobs/99` theo hợp đồng, không gửi lại POST chỉ vì job chưa xong.
13. Retry bị nhân ở các tầng, gây quá tải; cần một retry budget và điều phối thống nhất.
14. Method/URI, mã tham chiếu nghiệp vụ, key idempotency, attempt IDs, loại timeout, thời điểm commit, số bản ghi, log gateway/upstream, trạng thái thanh toán bên thứ ba.

## Ghi nhớ

- **Đánh giá retry là bài toán nhiều chiều**: method/tác dụng, status, giai đoạn lỗi transport, bằng chứng request đã xử lý, replayability và budget.
- **`GET`/`HEAD` thường dễ retry hơn `POST`/`PATCH`**; `PUT`/`DELETE` idempotent theo ngữ nghĩa nhưng vẫn phải đúng hợp đồng và xử lý điều kiện cạnh tranh.
- **`408`, `429`, `502`, `503`, `504` là ứng viên retry, không phải giấy phép retry mọi request**. `400`/`415` cần sửa input; `409`/`412` cần hòa giải trạng thái.
- **Read timeout và gateway timeout không chứng minh server chưa commit**. Với thao tác có tác dụng phụ, ưu tiên xác minh, đối soát hoặc cơ chế idempotency được server bảo đảm.
- **Chỉ retry khi request replayable**, vẫn còn deadline/attempt budget, và đã áp dụng `Retry-After`, backoff+jitter khi phù hợp.
- **Một retry policy tốt ngừng đúng lúc** và không khuếch đại tải ở nhiều tầng.
- Khi phân tích giao tiếp HTTP, hãy nối **URI/method → request headers/body → thời điểm lỗi/status → tính lũy đẳng → chính sách retry → response/tác dụng nghiệp vụ cuối cùng**.

Câu hỏi cuối trước mỗi retry không chỉ là “*lần này server có thể khỏe hơn không?*”, mà còn là **“nếu lần trước thực ra đã thành công, lần gửi lại này sẽ làm gì?”**. Đó là cách đánh giá đúng khả năng thử lại mà không đổi một lỗi kết nối thành lỗi nghiệp vụ.
