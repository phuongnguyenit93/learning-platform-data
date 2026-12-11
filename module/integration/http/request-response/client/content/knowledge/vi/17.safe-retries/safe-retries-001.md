# Phân loại lỗi có thể retry theo ngữ nghĩa và trạng thái xử lý

> **Chương:** Thử lại an toàn  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Phân loại lỗi HTTP và lỗi transport theo ngữ nghĩa request, mức độ chắc chắn về việc server đã xử lý, khả năng phát lại request và ngân sách thời gian. Ví dụ sử dụng Java 17+, Spring Framework 6.1+, Reactor và JDK HttpClient; điều chỉnh API theo phiên bản thực tế.

## 1. Vì sao không thể retry chỉ dựa trên exception?

Một ứng dụng đặt hàng gửi:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-op-42

{"sku":"P-42","quantity":2}
```

Server đã lưu đơn hàng, nhưng connection bị reset trước khi response `201 Created` về tới client. Ở phía ứng dụng, lời gọi ném exception. Nếu code xử lý mọi exception bằng `retry(3)`, client có thể gửi lại POST và tạo thêm đơn hàng.

Trong một tình huống khác, client không kết nối được tới host vì DNS không phân giải. Request chưa đến server. Retry sau một khoảng ngắn có thể hợp lý nếu lỗi DNS chỉ tạm thời. Hai tình huống đều có thể được biểu diễn bằng exception, nhưng **trạng thái xử lý của request hoàn toàn khác nhau**.

Vì vậy, quyết định retry cần trả lời đồng thời bốn câu hỏi:

1. **Lỗi thuộc lớp nào?** HTTP response, DNS, TCP, TLS, timeout, lỗi giải mã hay lỗi nghiệp vụ?
2. **Request đã đi đến đâu?** Chắc chắn chưa gửi, đã nhận response, hay đã gửi nhưng không biết server xử lý tới đâu?
3. **Lặp lại có an toàn không?** HTTP method có ngữ nghĩa idempotent không, server có hỗ trợ idempotency key không, body có thể phát lại không?
4. **Còn ngân sách không?** Deadline, retry budget, `Retry-After` và tải hiện tại có cho phép thử lại?

**Retry không phải cách biến một request lỗi thành request thành công. Retry là một quyết định phát lại một thao tác có điều kiện.**

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt lỗi có thể tạm thời, lỗi cố định và lỗi cần can thiệp nghiệp vụ.
- Phân loại theo ba trạng thái: **chắc chắn chưa gửi**, **đã có response**, **outcome unknown**.
- Hiểu safe/idempotent theo ngữ nghĩa HTTP và giới hạn thực tế khi retry.
- Xác định khi nào GET, PUT, DELETE, POST, PATCH được phép retry.
- Dùng `Retry-After`, exponential backoff, jitter, retry budget và overall deadline.
- Thiết kế idempotency key ổn định cho một logical operation.
- Tránh retry nhiều tầng, retry storm, request body không replayable và lỗi bị che giấu.
- Kiểm thử số lần request thực sự tới server, kể cả trường hợp server đã xử lý nhưng response bị mất.

## 2. Ba trục phân loại: lỗi, trạng thái xử lý và khả năng phát lại

### 2.1. Trục thứ nhất: lỗi đến từ đâu?

| Nhóm | Ví dụ | Đã có HTTP response? |
| --- | --- | --- |
| HTTP client nhận response lỗi | 400, 401, 403, 404, 409, 429, 503 | Có |
| Name resolution | DNS lookup failure | Không |
| Kết nối | Connection refused, connect timeout | Không |
| TLS | Certificate expired, hostname mismatch, handshake failure | Thường không có HTTP response của origin |
| Gửi request | Write timeout, connection reset khi đang upload | Có thể chưa gửi đủ body |
| Đọc response | Read timeout, truncated body, reset sau headers | Có thể đã nhận một phần response |
| Decode/contract | JSON sai schema, content type không đúng, enum lạ | Thường đã nhận response |
| Nghiệp vụ | Version conflict, insufficient stock, invalid command | Thường đã nhận response hợp lệ theo HTTP |
| Tài nguyên local | Pool lease timeout, worker queue full, bulkhead reject | Chưa chắc request đã ra mạng |

Không phải mọi lỗi không có status đều là transient. Ví dụ certificate hết hạn, hostname mismatch hoặc URL cấu hình sai thường không tự biến mất sau 200 ms. Ngược lại, một HTTP 503 có thể chỉ ra upstream đang quá tải tạm thời, nhưng cũng có thể là lỗi cấu hình kéo dài.

### 2.2. Trục thứ hai: client biết gì về trạng thái xử lý?

Đây là trục quan trọng nhất khi request có side effect.

<box>
  <title>Ba trạng thái cần phân biệt</title>
  <box border radius="lg" padding={3} gap={1}>
    **A. Chắc chắn chưa gửi / chưa được chấp nhận**

    Client có bằng chứng request chưa đến bước server có thể xử lý, ví dụ lỗi resolve DNS trước khi có kết nối. Nếu body và thao tác có thể phát lại, retry thường có thể xem xét.
  </box>
  <box border radius="lg" padding={3} gap={1}>
    **B. Đã nhận HTTP response**

    Client biết status và headers. Phân loại theo status, hợp đồng API, mã lỗi và `Retry-After`. Response 4xx/5xx không tự động có nghĩa retry được.
  </box>
  <box border radius="lg" padding={3} gap={1}>
    **C. Outcome unknown**

    Request có thể đã tới server và đã tạo side effect, nhưng response không tới hoặc body bị đứt. Client không thể suy ra server chưa xử lý. Chỉ retry khi có idempotency/deduplication contract hoặc cơ chế đối soát.
  </box>
</box>

### 2.3. Trục thứ ba: request có phát lại được không?

Một thao tác chỉ nên retry khi **cả ngữ nghĩa nghiệp vụ và payload** cho phép phát lại:

- Request body có thể tạo lại với cùng nội dung không?
- File stream đã bị đọc một phần có thể mở lại không?
- Multipart boundary và metadata có được tái tạo hợp lệ không?
- Token, timestamp, signature hoặc nonce có phải tạo mới không?
- Idempotency key có giữ nguyên qua các attempts của cùng một thao tác không?
- Server có lưu kết quả theo key và trả lại kết quả cũ khi nhận key trùng không?

**Replayable body không đồng nghĩa replayable operation.** Một POST body có thể được gửi lại byte-for-byte, nhưng nghiệp vụ vẫn có thể tạo hai đơn hàng.

### 2.4. Ma trận quyết định tổng quát

| Trạng thái | Thao tác an toàn/idempotent? | Body replayable? | Quyết định sơ bộ |
| --- | --- | --- | --- |
| Chắc chắn chưa gửi | Có | Có | Có thể retry nếu lỗi có khả năng hồi phục và còn deadline |
| Chắc chắn chưa gửi | Không | Có | Có thể retry vì chưa có side effect, nhưng cần kiểm tra request có thực sự chưa được gửi |
| Chắc chắn chưa gửi | Có | Không | Không thể phát lại body; tạo body mới từ nguồn có kiểm soát hoặc dừng |
| Đã có response 429/503 | Có | Có | Có thể retry theo `Retry-After`/backoff, budget và contract |
| Đã có response 400/401/403/422 | Bất kỳ | Bất kỳ | Thường sửa input/auth/quyền trước; không retry y nguyên vô hạn |
| Outcome unknown | Có ngữ nghĩa idempotent | Có | Có thể retry có giới hạn nếu server tuân thủ ngữ nghĩa và contract |
| Outcome unknown | POST có idempotency key server hỗ trợ | Có | Có thể retry cùng key theo retention/contract |
| Outcome unknown | Không idempotent, không có deduplication | Có | Không retry mù; tra cứu hoặc đối soát |
| Bất kỳ | Bất kỳ | Không | Không retry tự động nếu không tái tạo payload an toàn |

Đây là **ma trận quyết định**, không phải một thuật toán tự động cho mọi API. Cần biết server thực sự làm gì với status và key, thay vì chỉ nhìn HTTP method.

## 3. HTTP method: safe và idempotent có nghĩa gì?

HTTP định nghĩa một số thuộc tính ngữ nghĩa của method:

- **Safe:** client không yêu cầu server thực hiện thay đổi trạng thái nghiệp vụ qua method đó. `GET` và `HEAD` là các method safe điển hình.
- **Idempotent:** nhiều lần thực hiện cùng một request có cùng intended effect như một lần thực hiện. `PUT` và `DELETE` có ngữ nghĩa idempotent theo HTTP.
- **POST:** không mặc định safe hoặc idempotent.
- **PATCH:** không mặc định idempotent; phụ thuộc patch document và semantics của endpoint.

### 3.1. Bảng method và retry

| Method | Safe? | Idempotent theo ngữ nghĩa HTTP? | Hướng retry |
| --- | --- | --- | --- |
| GET | Có | Có | Thường có thể retry lỗi transient, nhưng vẫn giới hạn tải/deadline |
| HEAD | Có | Có | Tương tự GET; kiểm tra response semantics |
| OPTIONS | Có | Có | Thường có thể retry khi lỗi tạm thời |
| PUT | Không | Có | Có thể retry cùng representation và preconditions phù hợp |
| DELETE | Không | Có | Có thể retry theo intended effect; status lần sau có thể khác |
| POST | Không | Không mặc định | Cần idempotency key hoặc contract deduplication trước retry outcome unknown |
| PATCH | Không | Không mặc định | Phụ thuộc loại patch; phải có contract rõ |

### 3.2. Idempotent không có nghĩa response giống nhau

Ví dụ:

```http
DELETE /v1/items/P-42 HTTP/1.1
```

Lần đầu server xóa tài nguyên và trả `204 No Content`. Lần thứ hai tài nguyên đã không còn, server có thể trả `404 Not Found`. Response khác nhau, nhưng intended effect “tài nguyên không còn” đã đạt.

PUT cũng vậy: cùng một representation có thể trả `200` lần đầu và `204` lần tiếp theo, tùy API. Nếu có `If-Match`, lần đầu cập nhật làm ETag đổi; lần retry với ETag cũ có thể nhận `412 Precondition Failed`. Do đó, **idempotent không cho phép bỏ qua precondition hoặc diễn giải status theo cách tùy tiện**.

### 3.3. Safe không có nghĩa không tốn tài nguyên

GET có thể an toàn về semantics nhưng vẫn:

- Tốn quota/rate limit.
- Kích hoạt audit/access logs.
- Làm tăng tải database/cache.
- Trả dữ liệu nhạy cảm phụ thuộc token.
- Gây tác động phụ nếu server vi phạm HTTP semantics.

Không retry GET vô hạn chỉ vì method safe. Safe/idempotent là điều kiện ngữ nghĩa, không phải ngân sách tài nguyên.

### 3.4. PATCH có thể idempotent nếu contract thiết kế như vậy

Một patch kiểu “đặt trạng thái thành CLOSED” có thể có intended effect idempotent. Một patch kiểu “tăng số lượng thêm 1” không idempotent:

```json
{"op":"replace","path":"/state","value":"CLOSED"}
```

so với:

```json
{"op":"add","path":"/quantity","value":1}
```

Nếu request thứ hai được áp dụng lặp lại, quantity có thể tăng hai lần. Phải xem media type, patch format và nghiệp vụ, không suy từ chữ PATCH.

## 4. Phân loại HTTP status theo ngữ nghĩa

Một status là tín hiệu quan trọng, nhưng không phải chính sách retry hoàn chỉnh.

### 4.1. 2xx: thành công ở mức HTTP, chưa chắc nghiệp vụ đã xong

| Status | Ý nghĩa thường gặp | Điều cần làm |
| --- | --- | --- |
| 200 OK | Request được xử lý thành công | Validate body và kết quả nghiệp vụ |
| 201 Created | Resource đã được tạo | Đọc `Location`/body; không POST lại chỉ vì caller mất response |
| 202 Accepted | Request được chấp nhận để xử lý | Theo dõi operation ID; không gửi lại POST chỉ vì job chưa xong |
| 204 No Content | Thành công không có body | Không cố deserialize JSON |

Nếu một client nhận `202` rồi polling trạng thái, các GET poll là **requests khác**. Retry POST không phải cách chờ operation hoàn tất.

### 4.2. 4xx: thường cần thay đổi request hoặc xử lý nghiệp vụ

| Status | Ý nghĩa thường gặp | Retry cùng request? |
| --- | --- | --- |
| 400 Bad Request | Cú pháp/parameter/body không hợp lệ | Thường không |
| 401 Unauthorized | Thiếu hoặc credential không hợp lệ | Có thể refresh token và gửi lại **một lần có giới hạn**, nếu đúng audience và body replayable |
| 403 Forbidden | Đã xác thực nhưng không đủ quyền | Thường không; sửa scope/permission |
| 404 Not Found | Resource/route không tồn tại hoặc bị che quyền | Không mặc định; theo contract có thể là kết quả rỗng |
| 405 Method Not Allowed | Method không được endpoint hỗ trợ | Không |
| 408 Request Timeout | Server/gateway trả HTTP timeout | Có thể retry nếu thao tác an toàn và policy cho phép |
| 409 Conflict | Xung đột nghiệp vụ/trạng thái | Thường cần đọc lại hoặc giải quyết conflict |
| 412 Precondition Failed | `If-Match`/precondition không còn đúng | Không retry nguyên ETag cũ một cách mù |
| 413 Content Too Large | Body vượt giới hạn | Không; giảm/chia payload nếu contract hỗ trợ |
| 415 Unsupported Media Type | Content-Type không hỗ trợ | Sửa media type/encoding |
| 422 Unprocessable Content | Dữ liệu không qua validation nghiệp vụ | Không retry y nguyên |
| 425 Too Early | Server từ chối request có nguy cơ replay quá sớm | Chỉ retry theo semantics và transport/protocol policy thích hợp |
| 429 Too Many Requests | Rate limit | Có thể retry sau thời gian chờ, xét `Retry-After` |

### 4.3. 5xx: không phải status nào cũng transient

| Status | Diễn giải thường gặp | Hướng xử lý |
| --- | --- | --- |
| 500 Internal Server Error | Server gặp lỗi nội bộ | Có thể tạm thời hoặc lỗi code; retry có giới hạn nếu an toàn |
| 501 Not Implemented | Server không hỗ trợ chức năng | Thường không retry |
| 502 Bad Gateway | Gateway nhận phản hồi không hợp lệ từ upstream | Có thể transient, kiểm tra source và retry budget |
| 503 Service Unavailable | Service quá tải/bảo trì | Có thể retry theo `Retry-After`, giới hạn tải |
| 504 Gateway Timeout | Gateway không nhận response kịp | Outcome của thao tác có thể chưa rõ; retry chỉ khi an toàn/idempotent |
| 505 HTTP Version Not Supported | Phiên bản HTTP không hỗ trợ | Không retry cùng protocol/config |

**500 không đồng nghĩa “chắc chắn thử lại sẽ được”.** Nếu server luôn ném lỗi do dữ liệu không hợp lệ hoặc bug deterministic, retry chỉ nhân tải. Cần mã lỗi ổn định, correlation ID và quan sát upstream.

### 4.4. HTTP 408/504 khác client-side timeout

| Sự kiện | Client nhận được gì? | Phân loại |
| --- | --- | --- |
| Server trả `408` | Một HTTP response status 408 | HTTP failure có response |
| Gateway trả `504` | Một HTTP response status 504 | HTTP failure từ gateway |
| JDK ném `HttpTimeoutException` | Client-side timeout | Không phải HTTP status |
| OkHttp ném `SocketTimeoutException`/`IOException` | Lỗi I/O theo pha | Có thể chưa có response hoàn chỉnh |
| Reactor `timeout` phát `TimeoutException` | Publisher không phát tín hiệu kịp | Cancellation phía client; không chứng minh server rollback |

Đừng chuyển mọi timeout exception thành “upstream trả 504” trong metrics. Nếu API của bạn muốn trả 504 cho caller, đó là **mapping ở biên server của chính bạn**, không phải response gốc từ upstream.

## 5. Phân loại lỗi transport theo trạng thái request

### 5.1. Lỗi trước khi có thể gửi request

Các tình huống thường có thể biết request chưa đến origin:

- URI sai định dạng trước khi gọi client.
- DNS lookup thất bại trước khi có route.
- TCP connection refused khi chưa kết nối được tới origin.
- Không lấy được connection từ pool trước khi request bắt đầu, nếu client báo rõ phase này.
- TLS certificate validation thất bại trước khi gửi HTTP request trong tunnel đã thiết lập.

Những lỗi này có thể **chưa tạo side effect ở origin**, nhưng vẫn không nhất thiết retry hữu ích. DNS sai vĩnh viễn, port sai, certificate hết hạn hoặc trust store sai cần sửa cấu hình, không cần lặp 10 lần.

### 5.2. Lỗi khi đang gửi request

Ví dụ:

- Write timeout khi upload.
- Connection reset khi đang gửi body.
- Caller bị cancel trong lúc request body đang được stream.

Client có thể biết đã gửi một phần hoặc chưa gửi đủ body, nhưng không phải transport nào cũng cung cấp bằng chứng đủ mạnh về số bytes origin đã nhận và xử lý. Proxy có thể buffer request rồi chuyển tiếp; server có thể bắt đầu xử lý trước khi client hoàn tất ghi.

**Nếu không có bằng chứng rõ rằng request chưa được chấp nhận, hãy bảo thủ và xem trạng thái là outcome unknown đối với side effect.**

### 5.3. Lỗi khi chờ/đọc response

Đây là tình huống nguy hiểm:

1. Client đã gửi đầy đủ request.
2. Server có thể đã commit transaction.
3. Server gửi response, nhưng mạng bị reset hoặc client hết timeout trước khi nhận đủ.
4. Client chỉ nhìn thấy exception.

Đối với GET, retry thường hợp lý nếu còn deadline. Đối với POST tạo payment/order/reservation, **exception không phải bằng chứng chưa tạo resource**.

### 5.4. Không suy đoán trạng thái chỉ từ tên exception

Một `IOException` hoặc `ResourceAccessException` có thể bao bọc nhiều nguyên nhân. Muốn phân loại chính xác hơn, hãy xem:

- Exception cause chain.
- HTTP status/headers nếu đã nhận response.
- Transport phase/metrics nếu client cung cấp.
- Request body đã được subscribe/ghi tới mức nào.
- Proxy/gateway logs theo request ID.
- Server operation/idempotency record.

Nếu không có đủ bằng chứng, chọn nhánh **outcome unknown**, không tự nâng độ chắc chắn.

## 6. Bảng quyết định retry theo lỗi và ngữ nghĩa

| Lỗi | GET/HEAD | PUT/DELETE | POST/PATCH có side effect | Điều kiện bổ sung |
| --- | --- | --- | --- | --- |
| DNS tạm thời | Có thể retry | Có thể retry nếu body replayable | Chỉ nếu chắc chắn chưa gửi; nếu không rõ, cần idempotency | Cap attempts, deadline |
| Connection refused | Có thể retry | Có thể retry | Tùy bằng chứng request chưa được gửi | Kiểm tra endpoint/health |
| Connect timeout | Có thể retry | Có thể retry | Chỉ khi chưa kết nối/không thể đã gửi request | Phân biệt proxy/origin |
| TLS certificate invalid | Không | Không | Không | Sửa trust/cert/hostname |
| Write timeout/reset khi upload | Có thể retry | Cần body replayable | Outcome có thể unknown | Idempotency/đối soát |
| Read timeout sau khi gửi | Có thể retry | Có thể theo idempotent contract | Không retry mù | Server có thể đã xử lý |
| HTTP 400/422 | Không | Không | Không | Sửa request |
| HTTP 401 | Refresh rồi có thể gửi lại một lần | Tương tự, xét replayability | Chỉ sau auth refresh có giới hạn và operation an toàn/idempotent | Không loop |
| HTTP 403 | Không | Không | Không | Sửa quyền |
| HTTP 404 | Theo contract | Theo contract | Theo contract | Có thể là kết quả miền, không phải transient |
| HTTP 409/412 | Không mù | Không mù | Không mù | Đọc lại state/ETag và giải quyết conflict |
| HTTP 429 | Có thể | Có thể nếu idempotent | Chỉ nếu idempotent/deduplicated | `Retry-After` + rate control |
| HTTP 500 | Có điều kiện | Có điều kiện | Chỉ có idempotency/đối soát | Xác định lỗi deterministic |
| HTTP 502/503/504 | Thường có điều kiện | Có điều kiện | Outcome có thể unknown | Deadline, retry budget, body replay |
| JSON decode/schema error | Không | Không | Không | Contract/version/decoder bug |
| Local bulkhead reject | Có thể thử lại sau | Có thể | Có thể nếu chưa gửi | Không tạo thêm queue overload |

Từ “có thể” không có nghĩa luôn retry. Nó có nghĩa **được phép xem xét sau khi qua các điều kiện còn lại**.

## 7. Idempotency key: bảo vệ logical operation, không phải từng attempt

### 7.1. Một key cho một thao tác nghiệp vụ

Ví dụ người dùng bấm “Tạo đơn” một lần. Ứng dụng sinh:

```text
logical operation = create-order-42
idempotency key  = 7e8d... (opaque random value)

attempt #1 -> Idempotency-Key: 7e8d...
attempt #2 -> Idempotency-Key: 7e8d...
attempt #3 -> Idempotency-Key: 7e8d...
```

**Không sinh key mới bên trong hàm retry hoặc interceptor chạy theo mỗi attempt.** Nếu mỗi attempt có key khác nhau, server coi chúng là những thao tác khác nhau và có thể tạo nhiều resource.

### 7.2. Hợp đồng server cần quy định gì?

Một idempotency implementation đáng tin cậy cần định nghĩa:

1. **Scope:** key duy nhất theo tenant, account, endpoint hay toàn hệ thống?
2. **Payload matching:** key trùng nhưng body khác thì trả lỗi gì?
3. **Atomicity:** ghi idempotency record và side effect có được bảo vệ trong cùng transaction/consistency boundary không?
4. **Concurrent duplicates:** hai request cùng key tới đồng thời thì một request xử lý, request còn lại chờ/trả kết quả nào?
5. **Stored response:** retry cùng key nhận lại status/body/headers cũ hay trạng thái operation?
6. **Retention:** key được giữ bao lâu? Client còn được retry sau khoảng đó không?
7. **Failure state:** server crash trước/sau commit thì record ở trạng thái nào?
8. **Security:** key có được giới hạn theo principal/tenant và tránh lộ thông tin không?

Header `Idempotency-Key` chỉ là một convention cho tới khi provider thực thi và công bố các quy tắc trên.

### 7.3. Không dùng idempotency key để che payload thay đổi

Nếu attempt đầu gửi:

```json
{"sku":"P-42","quantity":2}
```

nhưng attempt thứ hai cùng key lại gửi:

```json
{"sku":"P-42","quantity":3}
```

server cần từ chối hoặc xử lý theo contract. Client phải giữ **cùng logical payload** cho một operation; nếu người dùng sửa quantity, đó là operation mới với key mới.

### 7.4. Outcome unknown: tra cứu trước khi phát lại

Nếu provider có:

```http
GET /v1/operations/by-idempotency-key/{key}
```

client có thể tra cứu trạng thái theo key sau timeout. Tên endpoint chỉ minh họa; phải dùng API provider thực sự hỗ trợ. Nếu không có endpoint tra cứu, retry cùng key chỉ an toàn khi server cam kết deduplication theo key trong retention window.

## 8. Request body có replayable không?

Một retry policy có thể chọn đúng status nhưng vẫn thất bại vì body đã bị tiêu thụ.

| Body source | Khả năng replay | Điều cần kiểm tra |
| --- | --- | --- |
| DTO/JSON nhỏ trong memory | Thường có thể tạo lại | Giữ nguyên logical payload và serializer semantics |
| Byte array | Có thể tạo lại | Memory và giới hạn size |
| File path | Thường có thể mở lại | File không bị thay đổi giữa attempts; quản lý handle |
| InputStream đã mở | Thường không tự rewind được | Mở stream mới hoặc không retry |
| Multipart có file stream | Phụ thuộc từng part | Boundary, filename, content type, stream repeatability |
| Publisher dữ liệu một lần | Có thể không replayable | Operator/source có thể chỉ phát một lần |
| Live camera/socket/pipe | Thường không replayable | Cần buffer/persist có giới hạn hoặc dừng retry |

### 8.1. Tạo body mới từ nguồn ổn định

Nếu upload từ file đã được lưu và kiểm tra checksum:

```java
import java.nio.file.Path;
import java.nio.file.Files;
import java.io.InputStream;

Path source = Path.of("/data/outbound/report.csv");

// Mỗi attempt mở stream mới từ cùng một file đã cố định.
InputStream openAttemptBody() throws java.io.IOException {
    return Files.newInputStream(source);
}
```

Đoạn code chỉ minh họa cách mở lại file. Cần đảm bảo file không bị ghi/thay thế giữa các attempts, đóng stream đúng cách, giới hạn số bytes và xác minh checksum. Không giữ một InputStream đã đọc dở rồi đưa lại cho attempt tiếp theo.

### 8.2. WebClient và body publisher

```java
Mono<UploadReceipt> upload(Path path, String key) {
    return Mono.defer(() ->
            webClient.post()
                    .uri("/v1/uploads")
                    .header("Idempotency-Key", key)
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .body(BodyInserters.fromResource(
                            new FileSystemResource(path)))
                    .retrieve()
                    .bodyToMono(UploadReceipt.class));
}
```

`Mono.defer` giúp tạo lại request spec khi mỗi subscription, nhưng **không tự chứng minh mọi body source đều replayable**. Với file path ổn định, Resource có thể mở stream mới; với InputStreamResource một lần, điều đó có thể không đúng. Kiểm thử số lần file mở, bytes thực gửi và cleanup.

## 9. Retry-After: tôn trọng thời gian server yêu cầu

`Retry-After` thường xuất hiện trong response `429 Too Many Requests` hoặc `503 Service Unavailable`. Nó có thể biểu diễn:

- **Delta-seconds:** số giây chờ, ví dụ `Retry-After: 3`.
- **HTTP-date:** thời điểm được phép thử lại, ví dụ `Retry-After: Wed, 21 Oct 2026 07:28:00 GMT`.

### 9.1. Quy tắc sử dụng

1. Đọc header từ response thật; không parse từ body error text.
2. Parse theo định dạng HTTP-date/seconds đúng chuẩn.
3. Xét clock skew khi dùng HTTP-date; ưu tiên đồng hồ hệ thống được đồng bộ và cap thời gian.
4. Không đợi lâu hơn business deadline còn lại.
5. Nếu server yêu cầu chờ 60 giây nhưng caller còn 5 giây, **không retry** trong operation hiện tại; trả lỗi có thông tin phù hợp.
6. Không retry ngay lập tức chỉ vì header thiếu hoặc parse lỗi; dùng fallback policy đã định nghĩa.
7. Tôn trọng rate limit toàn service, không chỉ từng request.

### 9.2. Exponential backoff và jitter

Một backoff cơ bản:

\[
cap_n = \min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Full jitter:

\[
delay_n \sim Uniform(0, cap_n)
\]

Ví dụ `baseDelay = 200ms`, `maxDelay = 5s`:

| Retry index | Cap trước jitter | Full jitter chọn trong khoảng |
| ---: | ---: | --- |
| 1 | 200 ms | 0–200 ms |
| 2 | 400 ms | 0–400 ms |
| 3 | 800 ms | 0–800 ms |
| 4 | 1.600 ms | 0–1.600 ms |
| 5 | 3.200 ms | 0–3.200 ms |
| 6+ | 5.000 ms | 0–5.000 ms |

Jitter làm giảm khả năng nhiều clients cùng retry tại một thời điểm. Khi có `Retry-After`, policy cần phối hợp giá trị server với backoff cục bộ và deadline; **không chọn thời gian ngắn hơn server yêu cầu** chỉ để hoàn tất nhanh.

### 9.3. Mẫu parser Retry-After ở mức ứng dụng

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock) {
        if (value == null || value.isBlank()) {
            return Optional.empty();
        }
        String trimmed = value.trim();

        try {
            long seconds = Long.parseLong(trimmed);
            if (seconds < 0) {
                return Optional.empty();
            }
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException ignored) {
            // Tiếp tục thử HTTP-date.
        }

        try {
            Instant retryAt = ZonedDateTime.parse(
                    trimmed,
                    DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
            Duration delay = Duration.between(
                    clock.instant(), retryAt);
            return Optional.of(delay.isNegative()
                    ? Duration.ZERO : delay);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
```

Đây là parser minh họa theo RFC 1123 date form thường dùng trong HTTP-date. Production cần xét range overflow cho delta-seconds, giới hạn tối đa, clock skew, format/date parser theo HTTP specification và log parse failure không chứa dữ liệu nhạy cảm. Parser trả `Duration` không có nghĩa ứng dụng phải chờ; caller vẫn so với deadline và max delay.

## 10. Backoff, retry budget và overall deadline

Retry cần ba giới hạn cùng lúc:

- **Attempt limit:** tối đa bao nhiêu lần thử (nói rõ là tổng attempts hay số retries sau lần đầu).
- **Time budget:** còn bao nhiêu thời gian trong logical operation.
- **Retry budget/load policy:** service được phép tiêu thụ bao nhiêu request bổ sung để hồi phục lỗi.

### 10.1. Tổng attempts và retries

`retry(3)` trong nhiều API có nghĩa **ba lần retry sau lần đầu**, tức tối đa bốn attempts. Cấu hình khác có thể định nghĩa `maxAttempts=3` là tổng ba lần. Tên property không đủ rõ: đọc tài liệu và viết test xác nhận số request thực tế.

### 10.2. Tính deadline trước khi bắt đầu

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

final class Deadline {
    private final long startNanos = System.nanoTime();
    private final long budgetNanos;

    Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        this.budgetNanos = budget.toNanos();
    }

    Duration remaining() throws TimeoutException {
        long left = budgetNanos - (System.nanoTime() - startNanos);
        if (left <= 0) {
            throw new TimeoutException("Deadline exceeded");
        }
        return Duration.ofNanos(left);
    }
}
```

`System.nanoTime()` dùng cho elapsed time trong một process, không phải timestamp để gửi nguyên sang máy khác. Khi truyền deadline qua service boundaries, dùng một định dạng/hợp đồng có xét clock skew và luôn cap bằng policy của server nhận.

### 10.3. Một thuật toán quyết định retry

```text
on failure:
  1. Nếu không còn deadline -> STOP
  2. Xác định loại lỗi và HTTP status (nếu có)
  3. Nếu permanent/config/auth/validation/conflict -> STOP hoặc xử lý riêng
  4. Xác định trạng thái request:
       NOT_SENT / RESPONSE_RECEIVED / OUTCOME_UNKNOWN
  5. Kiểm tra method semantics + idempotency contract
  6. Kiểm tra request body có thể replay không
  7. Kiểm tra attempts/retry budget/circuit breaker
  8. Tính delay = policy backoff + Retry-After
  9. Nếu delay + attempt budget vượt deadline -> STOP
 10. Gửi lại cùng logical operation, payload và idempotency key
```

### 10.4. Retry budget tránh amplification

Một service có thể đặt quota retry, ví dụ số retries bổ sung chỉ chiếm một tỷ lệ nhỏ so với request thành công trong một cửa sổ thời gian. Khi upstream suy giảm, retry budget cạn thì **fail fast** thay vì gửi thêm tải.

Retry budget khác attempt limit:

- Attempt limit giới hạn một operation.
- Retry budget giới hạn **toàn hệ thống hoặc một downstream** trong một khoảng thời gian.
- Circuit breaker có thể ngừng gọi một upstream đang lỗi; nó không thay thế idempotency.

## 11. Code phân loại lỗi trước khi retry

### 11.1. Một mô hình quyết định minh họa

Thay vì một hàm `isRetryable(Throwable)` chỉ trả boolean, có thể biểu diễn quyết định có lý do:

```java
enum ProcessingState {
    DEFINITELY_NOT_SENT,
    RESPONSE_RECEIVED,
    OUTCOME_UNKNOWN
}

enum RetryReason {
    TRANSIENT_CONNECT,
    RATE_LIMITED,
    UPSTREAM_UNAVAILABLE,
    AUTH_REFRESH_ONCE,
    PERMANENT_HTTP,
    VALIDATION,
    CONFLICT,
    TLS_CONFIGURATION,
    DECODE_FAILURE,
    LOCAL_OVERLOAD,
    UNSAFE_UNKNOWN_OUTCOME,
    BODY_NOT_REPLAYABLE,
    DEADLINE_EXHAUSTED
}

record RetryDecision(
        boolean retry,
        RetryReason reason,
        ProcessingState processingState,
        Duration delay) {}
```

Kiểu dữ liệu giúp metrics và log thể hiện **vì sao** một request được retry hoặc dừng. Trong hệ thống thật, trạng thái xử lý có thể không biết chính xác; hãy giữ trạng thái `OUTCOME_UNKNOWN` thay vì ép mọi lỗi vào `DEFINITELY_NOT_SENT`.

### 11.2. Phân loại HTTP status có điều kiện

```java
RetryDecision classifyHttpStatus(
        int status,
        boolean idempotentOperation,
        boolean bodyReplayable,
        Duration retryAfter,
        Duration remaining) {

    if (remaining.isZero() || remaining.isNegative()) {
        return new RetryDecision(false,
                RetryReason.DEADLINE_EXHAUSTED,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    if (!bodyReplayable) {
        return new RetryDecision(false,
                RetryReason.BODY_NOT_REPLAYABLE,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    boolean candidate = status == 408
            || status == 429
            || status == 502
            || status == 503
            || status == 504;

    if (!candidate) {
        RetryReason reason = status == 409 || status == 412
                ? RetryReason.CONFLICT
                : status == 400 || status == 422
                ? RetryReason.VALIDATION
                : RetryReason.PERMANENT_HTTP;
        return new RetryDecision(false, reason,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    if (!idempotentOperation) {
        return new RetryDecision(false,
                RetryReason.UNSAFE_UNKNOWN_OUTCOME,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    Duration delay = retryAfter == null
            ? Duration.ofMillis(200) : retryAfter;
    if (delay.compareTo(remaining) >= 0) {
        return new RetryDecision(false,
                RetryReason.DEADLINE_EXHAUSTED,
                ProcessingState.RESPONSE_RECEIVED,
                Duration.ZERO);
    }

    return new RetryDecision(true,
            status == 429 ? RetryReason.RATE_LIMITED
                    : RetryReason.UPSTREAM_UNAVAILABLE,
            ProcessingState.RESPONSE_RECEIVED,
            delay);
}
```

Đây là **mẫu giảng dạy**, không phải thư viện retry hoàn chỉnh:

- Tập status candidate phụ thuộc API/provider; 500 có thể được bổ sung có điều kiện.
- `retryAfter` phải được parse/cap và kết hợp jitter trước khi đưa vào.
- `idempotentOperation` phải đến từ contract thực, không chỉ suy từ method name.
- `bodyReplayable` phải xác minh theo body source thật.
- `remaining` cần tính thêm thời gian attempt tiếp theo, không chỉ delay.
- 401 token refresh, 407 proxy auth, 425, redirect và transport failures cần policy riêng.

### 11.3. Lỗi transport cần trạng thái xử lý riêng

Không nên viết:

```java
boolean retryable(Throwable ex) {
    return ex instanceof IOException;
}
```

Vì `IOException` có thể đại diện cho DNS tạm thời, TLS certificate invalid, reset khi gửi POST, response body truncated hoặc lỗi local file. Cần phân tích cause, phase và operation semantics.

Một interface phân loại tốt hơn:

```java
interface FailureClassifier {
    RetryDecision classify(
            Throwable error,
            RequestSemantics request,
            ProcessingState processingState,
            Duration remaining);
}

record RequestSemantics(
        String method,
        boolean idempotentByContract,
        boolean bodyReplayable,
        boolean serverDeduplicatesKey) {}
```

`RequestSemantics` là metadata của adapter theo endpoint. Không cho caller tùy ý set `idempotentByContract=true` chỉ để vượt qua một exception.

## 12. Ví dụ với JDK HttpClient: retry GET có giới hạn

JDK HttpClient trả `HttpResponse` cho các HTTP status như 429/503; nó không mặc định chuyển tất cả 4xx/5xx thành exception. Vì vậy, code cần **đọc status và quyết định**.

### 12.1. Một vòng lặp GET đơn giản

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryReader {
    private final HttpClient client;

    public InventoryReader(HttpClient client) {
        this.client = client;
    }

    public HttpResponse<String> getWithLimitedAttempts(URI uri)
            throws IOException, InterruptedException {
        int maxAttempts = 3; // Tổng attempts, bao gồm lần đầu.

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(3))
                    .header("Accept", "application/json")
                    .GET()
                    .build();
            try {
                HttpResponse<String> response = client.send(
                        request, HttpResponse.BodyHandlers.ofString());
                int status = response.statusCode();

                if (status == 429 || status == 502
                        || status == 503 || status == 504) {
                    if (attempt == maxAttempts) {
                        return response;
                    }
                    sleepBackoff(attempt);
                    continue;
                }
                return response;
            } catch (java.net.http.HttpConnectTimeoutException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                sleepBackoff(attempt);
            } catch (java.net.http.HttpTimeoutException ex) {
                if (attempt == maxAttempts) {
                    throw ex;
                }
                sleepBackoff(attempt);
            }
        }
        throw new IllegalStateException("Unreachable");
    }

    private static void sleepBackoff(int attempt)
            throws InterruptedException {
        long capMillis = Math.min(1000L, 100L << (attempt - 1));
        long delay = java.util.concurrent.ThreadLocalRandom.current()
                .nextLong(capMillis + 1);
        Thread.sleep(delay);
    }
}
```

Đoạn code minh họa **GET** và phân biệt status response với timeout exception. Nó chưa production-ready: chưa parse `Retry-After`, chưa truyền workflow deadline, chưa có retry budget, chưa phân tích mọi IOException, và `sleep` giữ thread. Không dùng trực tiếp vòng lặp này trên Reactor event-loop.

### 12.2. Không tự retry tất cả IOException

Nếu thêm:

```java
catch (IOException ex) {
    // Không nên retry mù mọi IOException.
}
```

...bạn có thể lặp lại TLS/certificate failure, lỗi file/body publisher hoặc reset sau khi POST đã được gửi. Chỉ thêm một nhánh sau khi biết **loại lỗi và trạng thái xử lý**.

## 13. Ví dụ với Spring RestClient: phân loại response lỗi

`RestClient.retrieve()` mặc định ánh xạ nhiều 4xx/5xx thành exception. Caller có thể đọc status/headers/body từ `RestClientResponseException`, nhưng cần giới hạn việc xử lý error body.

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

public final class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto find(String sku) {
        try {
            return client.get()
                    .uri("/v1/products/{sku}", sku)
                    .retrieve()
                    .body(ProductDto.class);
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 404) {
                throw new ProductNotFoundException(sku);
            }
            if (status == 429 || status == 503) {
                throw new RetryableUpstreamException(
                        status, ex.getResponseHeaders(), ex);
            }
            throw new UpstreamHttpException(status, ex);
        } catch (ResourceAccessException ex) {
            // Phân tích cause/phase; không mặc định mọi trường hợp retry.
            throw new UpstreamTransportException(ex);
        }
    }
}
```

`ProductNotFoundException`, `RetryableUpstreamException`, `UpstreamHttpException` và `UpstreamTransportException` là exception do ứng dụng định nghĩa. Ví dụ GET có thể retry nếu status transient và còn deadline. Với POST, adapter cần thêm **request semantics/idempotency** trước khi cho phép retry.

### 13.1. Đọc Retry-After từ response headers

```java
catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String retryAfter = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("Retry-After");
    if (status == 429 || status == 503) {
        // Parse, cap và so với remaining deadline.
        // Không Thread.sleep trên WebFlux event-loop.
        throw new RetryableUpstreamException(
                status, retryAfter, ex);
    }
    throw ex;
}
```

Đoạn code là phần xử lý trong adapter, không phải một method hoàn chỉnh riêng. Không chờ trực tiếp bằng `Thread.sleep` trong reactive flow; dùng scheduler/async delay phù hợp. Đóng/tiêu thụ response body theo contract trước khi connection được reuse.

## 14. Ví dụ với WebClient: retry chỉ một số lỗi

Với WebClient, `retrieve()` thường biến response 4xx/5xx thành `WebClientResponseException` error signal. `retryWhen` **resubscribe** vào publisher; nếu nguồn là HTTP request cold, resubscription có thể phát request mạng mới.

### 14.1. Chỉ retry GET với 429/503

```java
import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<ProductDto> findWithRetry(WebClient client, String sku) {
    return client.get()
            .uri("/v1/products/{sku}", sku)
            .retrieve()
            .bodyToMono(ProductDto.class)
            .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
                    .filter(error -> {
                        if (error instanceof WebClientResponseException ex) {
                            int status = ex.getStatusCode().value();
                            return status == 429 || status == 503;
                        }
                        return false;
                    }));
}
```

`retry(2)` ở đây là tối đa **hai retries sau lần đầu**, tức tối đa ba HTTP attempts trong trường hợp đơn giản. Ví dụ chưa tôn trọng `Retry-After`, chưa thêm jitter/deadline/retry budget và chưa kiểm soát retry ở gateway/mesh. Hãy bổ sung các điều kiện đó trước khi production.

### 14.2. Đừng áp retry GET cho POST

Phản mẫu:

```java
Mono<OrderReceipt> unsafeCreate(OrderRequest request) {
    return webClient.post()
            .uri("/v1/orders")
            .bodyValue(request)
            .retrieve()
            .bodyToMono(OrderReceipt.class)
            .retryWhen(Retry.backoff(3, Duration.ofMillis(100)));
}
```

Nếu server đã tạo order rồi response bị reset, `retryWhen` có thể tạo thêm order. Chỉ dùng retry cho POST khi **provider hỗ trợ idempotency** và cùng một key được giữ ổn định qua mọi subscriptions/attempts:

```java
Mono<OrderReceipt> createSafely(
        WebClient client,
        OrderRequest request,
        String operationKey) {
    return Mono.defer(() -> client.post()
            .uri("/v1/orders")
            .header("Idempotency-Key", operationKey)
            .bodyValue(request)
            .retrieve()
            .bodyToMono(OrderReceipt.class));
}
```

Đoạn trên mới minh họa giữ key khi mỗi subscription tạo request; **nó chưa có retry policy** và không chứng minh server deduplicate. Nếu caller tạo `operationKey` mới cho mỗi retry, lợi ích bị mất. Nếu nhiều người dùng cùng share một publisher, cần bảo vệ scope/key theo logical operation.

### 14.3. Xử lý lỗi 404 thành rỗng không phải retry

```java
Mono<ProductDto> optionalLookup = client.get()
        .uri("/v1/products/{sku}", sku)
        .retrieve()
        .bodyToMono(ProductDto.class)
        .onErrorResume(
                WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
```

Đây là **mapping nghiệp vụ** nếu 404 nghĩa là “không tồn tại”. Không gọi nó là retry. Không biến 401/403/429/503 thành empty vì sẽ che lỗi.

## 15. Authentication retry là một policy riêng

401 và 407 có thể kích hoạt một lần xác thực lại, nhưng phải phân biệt:

| Status | Thành phần trả về | Challenge header | Credential liên quan |
| --- | --- | --- | --- |
| 401 Unauthorized | Origin/API | `WWW-Authenticate` | `Authorization` |
| 407 Proxy Authentication Required | Forward proxy | `Proxy-Authenticate` | `Proxy-Authorization` |

### 15.1. Quy tắc refresh token

Khi API trả 401 do access token hết hạn:

1. Kiểm tra `WWW-Authenticate`/error code và hợp đồng identity provider.
2. Refresh token đúng principal, tenant, audience và scope.
3. Giữ nguyên logical request/body/idempotency key.
4. Gửi lại tối đa một lần theo policy đã định nghĩa.
5. Nếu vẫn 401, dừng và báo lỗi authentication.
6. Không refresh cho mọi 403; thiếu quyền không được sửa bằng cách lặp cùng token.

### 15.2. Ngăn refresh storm

Nếu 500 request đồng thời cùng dùng token hết hạn, tất cả cùng refresh có thể tạo 500 calls tới identity provider. Dùng **single-flight refresh** theo đúng token/principal, cache có TTL hợp lý và giới hạn thời gian chờ. Không dùng một token global cho nhiều tenant.

### 15.3. 407 không phải 401

Không đổi Bearer token của origin để sửa lỗi proxy 407. Cấu hình proxy credentials ở transport và kiểm tra CONNECT route. Không ghi `Proxy-Authorization` vào logs.

## 16. Retry nhiều tầng tạo retry storm

Giả sử một thao tác đi qua:

- Ứng dụng: 3 attempts.
- API gateway: 2 attempts cho mỗi lần app gửi.
- Service mesh: 2 attempts cho mỗi lần gateway gửi.

Số network attempts tối đa trong ví dụ nhân tầng:

\[
3 \times 2 \times 2 = 12
\]

Một logical operation có thể biến thành 12 requests, làm upstream đang quá tải càng quá tải hơn.

### 16.1. Chọn một nơi sở hữu retry chính

Không nhất thiết mọi retry phải nằm ở một thư viện duy nhất, nhưng phải có **ownership và ngân sách tổng**:

| Tầng | Vai trò phù hợp | Rủi ro nếu không phối hợp |
| --- | --- | --- |
| HTTP transport | Follow-up protocol được kiểm soát như connection recovery/redirect theo policy | Retry ẩn không được quan sát |
| Client adapter | Policy theo endpoint/status/idempotency | Nhiều client tự retry chồng nhau |
| Service orchestration | Retry workflow nhiều bước khi hiểu business state | Phát lại cả workflow, side effect trùng |
| API gateway/service mesh | Chính sách routing/health cho request phù hợp | Không biết đầy đủ idempotency nghiệp vụ |

Đối với thao tác tạo đơn/thanh toán, lớp có **operation key và hiểu business outcome** phải quyết định retry. Không giao cho một proxy mạng retry POST tùy ý khi nó không biết contract.

### 16.2. Circuit breaker không thay retry classifier

Circuit breaker có thể ngừng gửi calls khi downstream lỗi nhiều, giảm áp lực lên upstream. Nó không chứng minh một request an toàn khi phát lại, và cũng không tự biết POST đã được commit hay chưa.

Kết hợp thường gặp:

```text
Request
  -> deadline / admission control
  -> retry classifier (method + state + body + status)
  -> bounded retries with jitter
  -> circuit breaker / bulkhead (theo policy)
  -> HTTP transport
```

Thứ tự cụ thể phụ thuộc semantics của thư viện resilience. Kiểm thử số attempts và state transitions thực tế; đừng giả định circuit breaker luôn bao một lần attempt hay toàn logical operation nếu chưa cấu hình rõ.

## 17. Retry với Feign và client blocking

Spring Cloud OpenFeign cung cấp `Retryer` nhưng **không nên dựa vào default của Feign core** để suy ra ứng dụng Spring Cloud đang retry. Spring Cloud OpenFeign phổ biến cấu hình `Retryer.NEVER_RETRY` mặc định; custom bean/property hoặc wrapper có thể thay đổi behavior.

### 17.1. Phân biệt Retryer và retry bên ngoài

```java
@Bean
Retryer inventoryRetryer() {
    return Retryer.NEVER_RETRY;
}
```

Đây là ví dụ explicit không retry trong Feign. Nếu muốn retry:

- Chỉ tạo policy cho client cụ thể.
- Phân loại `RetryableException`/`FeignException` theo version và error decoder.
- Xác minh request body có thể replay.
- Giới hạn attempts, delay, deadline và idempotency.
- Kiểm tra gateway/mesh không retry thêm ngoài policy.

### 17.2. Không retry mọi IOException qua Reactor

```java
Mono<InventoryItem> result = Mono.fromCallable(
        () -> feign.getItem("P-42"))
        .subscribeOn(Schedulers.boundedElastic())
        .retry(3);
```

Đây là phản mẫu nếu dùng trong production mà không lọc lỗi. `retry(3)` resubscribe vào callable và gọi Feign lại; nó có thể lặp 4xx, lỗi TLS, decode failure hoặc POST side effect nếu áp vào method khác. Hãy dùng classifier dựa trên endpoint semantics, status và cause chain.

## 18. Kiểm thử: xác nhận server nhận bao nhiêu requests

Test retry tốt phải đo **số request thật**, không chỉ xác minh method Java được gọi bao nhiêu lần.

### 18.1. GET 503 rồi 200 với MockWebServer

Ví dụ dùng OkHttp MockWebServer 4.x, JUnit Jupiter, WebClient và Reactor Test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Duration;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

class RetryStatusTest {
    @Test
    void retries503ThenSucceeds() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(503).setBody("unavailable"));
        server.enqueue(new MockResponse()
                .setResponseCode(200).setBody("{\"sku\":\"P-42\"}")
                .addHeader("Content-Type", "application/json"));
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            var result = client.get().uri("/items/P-42")
                    .retrieve().bodyToMono(String.class)
                    .retryWhen(Retry.fixedDelay(
                            1, Duration.ofMillis(20))
                            .filter(error ->
                                    error instanceof WebClientResponseException ex
                                    && ex.getStatusCode().value() == 503));

            StepVerifier.create(result)
                    .expectNext("{\"sku\":\"P-42\"}")
                    .verifyComplete();
            assertEquals(2, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

Test chứng minh một lần 503 được retry một lần rồi nhận 200. Nó chưa kiểm tra `Retry-After`, deadline tổng, proxy, TLS hoặc tải đồng thời.

### 18.2. 400 không retry

```java
server.enqueue(new MockResponse()
        .setResponseCode(400).setBody("invalid request"));

StepVerifier.create(result)
        .expectError(WebClientResponseException.BadRequest.class)
        .verify();

assertEquals(1, server.getRequestCount());
```

Đoạn này là phần nối tiếp trong test tương ứng, sau khi cấu hình `result` với filter chỉ chấp nhận 503. Nó chứng minh lỗi 400 không tạo attempt thứ hai.

### 18.3. POST outcome unknown: server đã commit nhưng response bị mất

Test cần mô phỏng:

1. Server nhận POST với `Idempotency-Key: op-42`.
2. Server ghi nhận operation vào một store test.
3. Server đóng connection trước khi client đọc response.
4. Client nhận lỗi transport.
5. Client tra cứu hoặc retry cùng key theo contract.
6. Server xác minh chỉ có **một logical operation**.

Pseudocode server-side:

```java
// Pseudocode: store và server handler là thành phần test.
String key = request.getHeader("Idempotency-Key");
Operation operation = store.getOrCreateAtomically(
        key, request.body());
connection.closeBeforeResponse();
```

Sau đó:

```java
assertEquals(1, store.countOperationsFor("op-42"));
```

Đây là kiểm thử **server deduplication contract**. Chỉ đếm client attempts chưa đủ: client có thể gửi hai lần nhưng server vẫn bảo đảm một logical operation nhờ key. Ngược lại, client chỉ gửi một lần nhưng server có thể commit trước khi response bị mất.

### 18.4. Test Retry-After và deadline

Kịch bản:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
```

Nếu remaining deadline chỉ còn 2 giây, kỳ vọng:

- Không sleep 5 giây rồi gửi lại.
- Không bỏ qua `Retry-After` rồi retry sau 100 ms.
- Trả rate-limit result/error phù hợp, có thông tin thời gian thử lại nếu contract cho phép.
- Không giữ thread blocking chỉ để chờ một khoảng vượt SLA.

Dùng clock/timer có thể điều khiển trong test để tránh chờ thật nhiều giây và giảm flaky CI.

### 18.5. Ma trận kiểm thử đầy đủ

| Case | Fixture | Số request/expected behavior |
| --- | --- | --- |
| DNS fail trước request | Resolver/test route lỗi | Không có request tới origin; retry chỉ nếu lỗi transient |
| Connect refused | Port loopback không listen | Không có request tới server; không lặp config sai vô hạn |
| GET 503 → 200 | Hai response liên tiếp | Hai attempts nếu policy cho phép |
| GET 400 | Response 400 | Một attempt |
| GET 401 → refresh → 200 | Token cũ rồi token mới | Tối đa một follow-up theo auth policy |
| GET 403 | Response 403 | Một attempt, không refresh/retry mù |
| GET 429 + Retry-After | Header seconds/date | Delay tôn trọng server và deadline |
| POST reset sau commit, cùng key | Store dedupe theo key | Một logical operation, nhiều nhất các attempts được phép |
| POST reset không có idempotency | Origin có thể commit | Client không tự retry |
| PUT timeout | Endpoint idempotent theo contract | Retry cùng representation/precondition nếu còn hợp lệ |
| DELETE lần đầu 204, lần sau 404 | Resource đã bị xóa | Mapping theo contract, không báo lỗi nghiệp vụ sai |
| PATCH increment | Hai lần cùng patch | Chứng minh không retry nếu patch không idempotent |
| Body không replayable | InputStream một lần | Không retry tự động |
| Deadline hết trước backoff | Retry-After dài | Dừng, không phát request tiếp |
| Retry nhiều tầng | App + gateway + mesh | Đếm network attempts tổng |
| Response body truncated | Server reset giữa body | Không trả DTO thành công; release resources |
| Circuit open/bulkhead reject | Local overload | Không nhầm với HTTP response từ origin |

## 19. Các anti-pattern cần loại bỏ

### 19.1. Retry mọi exception

```java
try {
    return client.call();
} catch (Exception ex) {
    return client.call(); // Sai: không phân loại.
}
```

Lỗi validation, TLS, 401, 403, schema và bug Java không được sửa bằng một lần gọi giống hệt. Cần classifier theo status/cause/processing state.

### 19.2. Retry POST với key mới

```java
// Sai nếu key được tạo mỗi lần attempt:
retry(() -> api.create(order, UUID.randomUUID().toString()));
```

Mỗi lần gửi được xem là một logical operation mới. Sinh key **một lần** trước retry orchestration và giữ cùng payload/key.

### 19.3. Retry khi body không thể phát lại

Đọc một InputStream đã hết bytes rồi gửi lại không tái tạo payload ban đầu. Nếu cần retry, phải có nguồn ổn định có thể mở lại hoặc buffer có giới hạn. Nếu không, dừng và yêu cầu client/producer gửi lại theo giao thức an toàn.

### 19.4. Retry 401 và 403 như nhau

401 có thể liên quan credential thiếu/hết hạn; 403 là không đủ quyền. Refresh token cho 403 thường chỉ tạo tải identity provider mà không giải quyết scope. Phân biệt 401, 403 và 407.

### 19.5. Bỏ qua Retry-After

Retry ngay sau 429 có thể làm rate limit nặng hơn. Đọc header, cap theo policy và remaining deadline. Nếu không đủ thời gian, trả kết quả rate-limited.

### 19.6. Không có deadline tổng

Ba attempts, mỗi attempt 10 giây và backoff 2 giây có thể kéo operation hơn 30 giây. Giới hạn attempts mà không có deadline vẫn có thể phá SLA.

### 19.7. Hai tầng retry cùng sở hữu policy

Feign retry 3 lần, Reactor retry 3 lần và gateway retry 2 lần có thể khuếch đại số requests. Chọn owner, giới hạn tổng attempts và quan sát logical operation.

### 19.8. Retry sau cancel

Caller đã đóng kết nối nhưng một async retry scheduler vẫn tiếp tục phát request. Propagate cancellation tới retry orchestration, kiểm tra deadline và dừng các attempts chưa bắt đầu. Không giả định hủy local sẽ rollback remote side effect đã gửi.

## 20. Bài tập tình huống và lời giải định hướng

### Bài A — Timeout sau POST

API tạo hóa đơn trả timeout. Logs cho thấy request body đã được ghi, nhưng không có status response.

**Câu hỏi:** Có được retry không?

**Đáp án:** Chưa đủ thông tin. Đây là **outcome unknown**. Nếu provider có idempotency key/deduplication contract, có thể tra cứu hoặc retry cùng key, cùng payload trong retention window. Nếu không, không retry mù; đối soát theo business reference.

### Bài B — 503 từ gateway

GET stock nhận 503 kèm `Retry-After: 2`, deadline còn 6 giây, body replayable.

**Đáp án:** Có thể xem xét retry sau ít nhất khoảng server yêu cầu, cộng jitter theo policy và giữ đủ thời gian cho attempt. Giới hạn số attempts và kiểm tra retry budget. Nếu 503 lặp lại hoặc deadline không đủ, dừng.

### Bài C — 401 sau khi token hết hạn

GET profile trả 401; client refresh token thành công, request thứ hai vẫn 401.

**Đáp án:** Chỉ follow-up một lần theo auth policy. 401 lần hai là lỗi credential/audience/configuration cần xử lý, không lặp refresh vô hạn. Kiểm tra `WWW-Authenticate` và không log token.

### Bài D — 403 Forbidden

API trả 403 do role thiếu permission. Client retry 5 lần.

**Đáp án:** Sai policy. 403 thường là lỗi authorization cố định cho principal hiện tại; sửa quyền hoặc trả lỗi. Không refresh/retry nguyên trạng.

### Bài E — PUT có If-Match

PUT resource với ETag cũ trả 412. Client muốn retry cùng body.

**Đáp án:** Không retry mù. Đọc lại resource/ETag, giải quyết conflict và quyết định cập nhật lại theo nghiệp vụ. Ngữ nghĩa idempotent của PUT không xóa yêu cầu precondition.

### Bài F — PATCH tăng quantity

PATCH `{"op":"increment","path":"/quantity","value":1}` bị timeout. Client không biết server đã áp dụng chưa.

**Đáp án:** Outcome unknown và patch không idempotent. Không phát lại nếu chưa có idempotency contract. Tra cứu quantity hoặc dùng API command có operation ID/deduplication.

### Bài G — 429 nhưng deadline còn 1 giây

Server yêu cầu `Retry-After: 5`.

**Đáp án:** Không retry trong operation hiện tại. Trả rate-limit error/response phù hợp, để caller thử lại sau hoặc lên lịch công việc ngoài deadline.

### Bài H — DNS sai hostname

DNS lookup thất bại liên tục vì config dùng `inventroy.example.test` (sai chính tả).

**Đáp án:** Không retry theo exponential backoff dài. Đây là lỗi cấu hình deterministic. Fail fast, cảnh báo và sửa base URL.

### Bài I — POST body là InputStream một lần

Upload timeout giữa chừng; ứng dụng retry cùng object InputStream.

**Đáp án:** Body không replayable. Mở lại nguồn ổn định (file/object storage) và xác minh nội dung; nếu không thể, dừng retry. Dùng upload session/resumable protocol nếu cần.

### Bài J — 12 network attempts từ một lần click

App retry 3, gateway retry 2, mesh retry 2.

**Đáp án:** Retry amplification. Đặt ownership, giới hạn attempts toàn logical operation và xem retry budget. Không cho mọi tầng nhân số lần thử một cách độc lập.

## 21. Checklist trước khi bật retry trong production

### Ngữ nghĩa và trạng thái xử lý

- [ ] Biết endpoint có side effect gì; không suy từ tên method.
- [ ] Phân biệt safe, idempotent và non-idempotent theo contract thật.
- [ ] Phân loại trạng thái request: chắc chắn chưa gửi, đã có response, outcome unknown.
- [ ] Không biến một transport exception thành bằng chứng server chưa xử lý.
- [ ] Với POST/PATCH, có idempotency/deduplication hoặc cơ chế đối soát trước khi retry outcome unknown.
- [ ] Giữ cùng operation key và payload qua các attempts của một logical operation.

### Lỗi và response

- [ ] Có allowlist status retryable theo endpoint, không dùng blanket retry.
- [ ] Phân biệt 401, 403 và 407.
- [ ] Phân biệt 408/504 HTTP responses với client-side timeout exceptions.
- [ ] Không retry 400/405/413/415/422, TLS certificate/configuration hoặc schema failures một cách mù.
- [ ] Xử lý 409/412 theo conflict/precondition.
- [ ] Đọc `Retry-After` từ 429/503 và kiểm tra deadline.
- [ ] Không coi 202 Accepted là business completion; polling dùng GET riêng.

### Body, thời gian và tải

- [ ] Body replayable; stream/file/multipart được mở lại an toàn.
- [ ] Có max attempts và quy ước rõ tổng attempts hay số retries.
- [ ] Có exponential backoff, jitter và cap.
- [ ] Có overall deadline/retry budget xuyên các attempts, queue và backoff.
- [ ] Không retry khi delay/attempt tiếp theo vượt remaining budget.
- [ ] Có concurrency/rate limit, bulkhead/circuit breaker theo upstream.
- [ ] Đếm attempts qua application, gateway, mesh và transport.

### Kiểm thử và vận hành

- [ ] Test 503→200, 400 không retry, 401 refresh hữu hạn, 403 không retry.
- [ ] Test 429 + Retry-After seconds/date và deadline không đủ.
- [ ] Test reset sau POST commit, idempotency key trùng và key/payload mismatch.
- [ ] Test body không replayable và response body truncated.
- [ ] Test cancel trong backoff và không phát attempt sau deadline/cancel.
- [ ] Metrics phân biệt logical operations, attempts, status và transport failures.
- [ ] Logs không chứa token, cookie, PII hoặc payload nhạy cảm.
- [ ] Có cơ chế đối soát outcome unknown và cảnh báo duplicate side effects.

**Kết luận:** Phân loại retry an toàn phải kết hợp **loại lỗi, trạng thái xử lý của request, ngữ nghĩa nghiệp vụ, khả năng phát lại body và ngân sách thời gian**. GET/HEAD thường dễ retry hơn; PUT/DELETE có ngữ nghĩa idempotent nhưng vẫn cần xét preconditions; POST/PATCH cần contract deduplication khi outcome unknown. Một policy production cần status allowlist, `Retry-After`, backoff có jitter, deadline, retry budget và kiểm thử số request thực tế. **Khi không biết server đã xử lý hay chưa, hãy coi kết quả là unknown — không tự giả định thao tác chưa xảy ra.**
