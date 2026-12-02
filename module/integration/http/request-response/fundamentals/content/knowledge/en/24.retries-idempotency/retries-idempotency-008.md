# Giới hạn số lần thử, tổng thời gian và điều kiện dừng

## Mục tiêu bài học

Sau khi hoàn thành bài này, bạn có thể:

1. Phân biệt **lần gửi đầu**, **lần thử lại**, `maxAttempts` và `maxRetries`; tính được số HTTP request tối đa mà một thao tác logic tạo ra.
2. Phân biệt **connect timeout**, **per-attempt timeout**, **overall deadline** và **retry budget**; lý giải vì sao một chuỗi retry có thể kéo dài hơn tổng các timeout riêng lẻ.
3. Thiết lập **exponential backoff có jitter**, giới hạn độ trễ và sử dụng `Retry-After` mà không tạo thêm tải cho dịch vụ đang quá tải.
4. Đưa ra **điều kiện dừng rõ ràng** khi thành công, lỗi không thể phục hồi, hết lần thử, hết deadline, bị hủy, request không thể phát lại hoặc thao tác ghi có kết quả chưa xác định.
5. Kết hợp HTTP method, status code và lỗi đường truyền để **không retry mù quáng** `POST`/`PATCH` có tác dụng phụ.
6. Viết một chính sách retry có giới hạn trong Java `HttpClient` và kiểm thử bằng tình huống mất response, `429`, `503`, timeout, hủy yêu cầu và nhiều tầng gateway.

Bài thuộc chương **Thử lại và lũy đẳng** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Module đặt trọng tâm vào hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức và kết nối, cũng như cache, redirect, content negotiation và lỗi truyền tải. Trong phạm vi này, retry là **một quyết định về khả năng phục hồi lỗi**, không phải quyền gửi lại request vô hạn.

> **Nguyên tắc xuyên suốt:** Chỉ thử lại khi **lỗi có khả năng tự hồi phục**, **lặp thao tác an toàn**, **request có thể phát lại**, và **vẫn còn ngân sách lần thử lẫn thời gian**. Khi một trong các điều kiện không còn đúng, **dừng gửi thêm**; nếu kết quả nghiệp vụ chưa rõ, chuyển sang tra cứu hoặc đối soát.

---

## 1. Vì sao retry phải có giới hạn?

Giả sử một client gửi:

```http
GET /lessons/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Gateway trả `503 Service Unavailable`. Nếu client gửi lại ngay lập tức và không dừng, nó có thể làm dịch vụ đang quá tải **càng quá tải hơn**. Nếu hàng nghìn client đồng thời làm như vậy, hệ thống có thể rơi vào **retry storm**.

Một mặt khác: người dùng đang chờ trang bài học. Sau 30 giây, kết quả tải trang có thể đã hết ý nghĩa dù server hồi phục. Retry vô hạn vừa lãng phí tài nguyên vừa phá trải nghiệm.

Vì vậy mỗi thao tác HTTP cần ít nhất ba loại giới hạn:

| Giới hạn | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Số lần gửi** | Ta được gửi request bao nhiêu lần tất cả? | Tối đa 3 attempts |
| **Thời gian tổng** | Từ lúc bắt đầu đến khi phải có quyết định cuối là bao lâu? | Deadline 8 giây |
| **Điều kiện dừng** | Khi nào phải ngừng dù vẫn còn lượt hoặc thời gian? | Đã thành công, `400`, caller hủy, thao tác không an toàn khi lặp |

Backoff, jitter và quota retry giúp **phân phối** các lần thử; chúng **không thay thế** ba giới hạn trên.

### Ví dụ không có giới hạn

```text
Lặp mãi:
    gửi GET
    nếu lỗi:
        gửi lại ngay
```

Hệ quả có thể là:

- Chiếm kết nối, thread, socket và CPU vô thời hạn.
- Tạo tải cao hơn trong lúc upstream lỗi.
- Tăng chi phí mạng và cloud.
- Làm deadline của user/request đã hết nhưng tác vụ vẫn tiếp tục chạy.
- Tăng nguy cơ nhiều tầng SDK/proxy cùng gửi lại.
- Che giấu lỗi cấu hình cố định, ví dụ host sai hoặc credential bị từ chối.

**Có retry** không tự động đồng nghĩa **đáng tin cậy hơn**. Chỉ khi dừng và đợi đúng cách thì retry mới có thể giúp khôi phục lỗi thoáng qua.

## 2. Đếm đúng: attempt và retry không phải một

**Attempt** là một lần thực hiện lời gọi HTTP ở tầng đang xét, bao gồm **lần gửi ban đầu**. **Retry** là một attempt bổ sung sau một attempt không đạt mục tiêu.

```text
Attempt 1: gửi ban đầu
Attempt 2: retry thứ nhất
Attempt 3: retry thứ hai
```

Nếu không có các lần gửi ẩn ở tầng khác:

```text
maxAttempts = 1 + maxRetries
maxRetries  = maxAttempts - 1
```

Đây là cách hiểu phổ biến, nhưng **mỗi SDK có thể đặt tên/thống kê khác nhau**. Luôn xác nhận cấu hình thư viện.

| Cấu hình | Số lần gửi tối đa ở tầng client |
| --- | --- |
| `maxAttempts = 1` | 1 lần gửi, không retry |
| `maxAttempts = 2` | 1 lần đầu + 1 retry |
| `maxAttempts = 3` | 1 lần đầu + 2 retry |
| `maxRetries = 0` | 1 lần đầu |
| `maxRetries = 2` | Thường là 1 lần đầu + 2 retry |
| `maxRetries = 3` | Thường là 1 lần đầu + 3 retry |

### Không nhầm giới hạn retry với số lỗi

Nếu `maxAttempts=3` và attempt thứ nhất đã thành công, chỉ có **một** request được gửi. Cấu hình này là **trần**, không phải yêu cầu buộc phải gửi ba lần.

```text
A. Thành công ngay:
    Attempt 1 -> 200; DỪNG.

B. Lỗi rồi hồi phục:
    Attempt 1 -> 503
    Attempt 2 -> 200; DỪNG.

C. Lỗi kéo dài:
    Attempt 1 -> 503
    Attempt 2 -> 503
    Attempt 3 -> 503; DỪNG vì hết attempts.
```

**Không thực hiện attempt thứ tư** chỉ vì “thử một lần cuối nữa cho chắc”. Việc nới trần cần thay đổi chính sách có kiểm soát, không tự phát sinh khi lỗi.

## 3. Một thao tác logic có thể tạo nhiều request ở nhiều tầng

Giới hạn của riêng HTTP client chưa chắc là giới hạn số lần origin nhìn thấy request.

```mermaid
sequenceDiagram
    participant C as Client SDK
    participant G as Gateway
    participant S as Origin
    C->>G: Attempt 1 GET
    G->>S: Upstream attempt 1
    S-->>G: 503
    G->>S: Gateway retry
    S-->>G: 503
    G-->>C: 503
    Note over C: Client chờ backoff
    C->>G: Attempt 2 GET
    G->>S: Upstream attempt 1 của request thứ hai
    S-->>G: 200
    G-->>C: 200
```

Nếu:

```text
Client: tối đa 3 HTTP requests đến gateway
Gateway: tối đa 3 lần gọi origin mỗi request
Service nội bộ: tối đa 3 lần gọi dependency mỗi request

Worst-case khi mọi tầng sử dụng hết số lần:
    3 * 3 * 3 = 27 lời gọi đến dependency cuối
```

Đây là **retry amplification**. Một tổng số lần gửi tối đa ở client không thể ngăn gateway hoặc SDK bên trong tự retry nếu chúng chưa được điều phối.

Khi thiết kế hệ thống, hãy công bố:

- Tầng nào **sở hữu retry** cho từng loại lỗi?
- Proxy/HTTP client có tự retry kết nối hoặc stream không?
- Có giữ cùng idempotency key trên đường đi không?
- Deadline tổng được truyền xuống các tầng không?
- Có **retry budget** chung hoặc hạn mức phù hợp cho cả chuỗi không?

**Đừng cùng lúc bật retry rộng ở client, gateway và backend rồi chỉ dựa vào `maxAttempts` của một tầng.**

## 4. Phân biệt timeout của một lần gửi với deadline tổng

Timeout và deadline có liên quan nhưng không đồng nghĩa.

| Loại thời gian | Phạm vi | Điều xảy ra khi hết |
| --- | --- | --- |
| **DNS lookup timeout** | Phân giải tên ở một attempt | Thao tác resolve bị giới hạn |
| **Connect timeout** | Thiết lập kết nối TCP (và khả năng thư viện quy định) | Connect không hoàn tất đúng hạn |
| **TLS handshake timeout** | Thương lượng TLS, nếu client hỗ trợ tách riêng | Chưa hoàn tất TLS đúng hạn |
| **Write timeout** | Gửi request/stream body | Có thể đã gửi một phần hoặc toàn bộ |
| **Response/read timeout** | Chờ response hoặc các byte tiếp theo | Không chứng minh server chưa xử lý |
| **Per-attempt timeout** | Toàn một lần gọi theo semantics của thư viện | Lần gửi đó hết thời gian |
| **Overall deadline** | Toàn thao tác logic, kể cả retry, backoff và một số bước liên quan | Không khởi động attempt mới; xử lý kết quả theo hợp đồng |
| **Idempotency TTL** | Thời gian server giữ dấu operation key | Không phải timeout của client hay deadline |
| **Retry budget** | Số lượng/tỷ lệ retry hoặc mức tiêu hao tài nguyên | Giảm/dừng retry khi cạn ngân sách tải |

Một request có thể timeout phía client **sau khi server đã commit**. Vì vậy, việc deadline hết **không tự rollback** transaction server.

### Vì sao ba timeout 2 giây có thể kéo dài quá 6 giây?

Giả sử:

```text
maxAttempts = 3
perAttemptTimeout = 2 giây
backoff sau attempt 1 = 0,5 giây
backoff sau attempt 2 = 1 giây
```

Worst-case theo các thành phần ví dụ:

```text
Attempt 1: 2,0 giây
Wait 1:    0,5 giây
Attempt 2: 2,0 giây
Wait 2:    1,0 giây
Attempt 3: 2,0 giây

Tổng: 7,5 giây
```

Nếu còn bước phân giải DNS, kết nối, validate, serialize, đọc body hoặc xử lý ứng dụng nằm ngoài cách thư viện định nghĩa per-attempt timeout, tổng thực tế còn có thể khác.

Vì vậy:

> **`maxAttempts × perAttemptTimeout` không phải là deadline của toàn thao tác.** Thời gian đợi giữa những lần thử phải được tính vào ngân sách tổng.

## 5. Thiết lập overall deadline đúng cách

**Overall deadline** là thời điểm cuối cùng mà thao tác phải **ngừng khởi động hành động mạng mới** hoặc chuyển kết quả lên caller theo chính sách.

Có hai cách biểu diễn:

- **Absolute deadline:** thời điểm kết thúc đã được xác định.
- **Remaining budget:** lượng thời gian còn lại tính từ một mốc bắt đầu.

Trong tiến trình đơn lẻ, nên tính thời gian trôi qua bằng **đồng hồ monotonic** như `System.nanoTime()` trong Java, thay vì chỉ lấy wall-clock có thể bị đồng bộ lại.

```text
startedAt = monotonicNow()
totalBudget = 8 giây

remaining = totalBudget - (monotonicNow() - startedAt)

nếu remaining <= 0:
    dừng retry / dừng công việc đang chờ theo quy tắc
```

### Không reset deadline sau mỗi lần retry

Cách sai:

```text
attempt 1 -> tạo deadline mới 8 giây
attempt 2 -> tạo deadline mới 8 giây
attempt 3 -> tạo deadline mới 8 giây
...
```

Nếu deadline được đặt lại mỗi attempt, thao tác có thể kéo dài tùy ý dù client được hứa giới hạn 8 giây.

Cách đúng:

```text
Bắt đầu ý định A: một deadline 8 giây
Attempt 1: dùng ngân sách của A
Backoff: trừ vào ngân sách của A
Attempt 2: dùng phần thời gian A còn lại
Attempt 3: chỉ được bắt đầu nếu A vẫn còn đủ ngân sách
```

### Tính per-attempt timeout theo phần thời gian còn lại

Ví dụ chính sách:

```text
perAttemptMax = 2 giây
remainingTime = 1,3 giây

timeout cho attempt tiếp = min(2 giây, 1,3 giây)
                         = 1,3 giây
```

Trên thực tế, cần chừa **một khoảng thời gian hợp lý** để kết thúc/ghi log/trả lỗi; không bắt đầu request khi thời gian còn lại quá ngắn khiến nó hầu như chắc chắn không thể hoàn tất. Khoảng tối thiểu này tùy hệ thống.

### Deadline ở nhiều service

Một API có thể gọi ba dependency. Nếu mỗi dependency được phép tự dùng 8 giây dù caller chỉ còn 2 giây, tổng thời gian có thể vọt xa kỳ vọng. Tầng dưới nên nhận **remaining deadline** hoặc deadline được truyền theo hợp đồng và giảm timeout phù hợp.

Không nên truyền `System.nanoTime()` trực tiếp qua máy khác: đó là mốc monotonic **cục bộ**, không có ý nghĩa chung giữa các process/host. Khi truyền qua mạng, dùng cơ chế timeout còn lại hoặc timestamp/deadline có xử lý chênh lệch đồng hồ theo thiết kế.

## 6. Vẽ trục thời gian cho một chuỗi retry

Giả sử:

- `maxAttempts = 3`.
- `overallDeadline = 5 giây`.
- `perAttemptTimeout = 2 giây`.
- Backoff có jitter; ví dụ thực tế sinh ra 350 ms sau lỗi đầu.

```text
t=0,00  Attempt 1 GET bắt đầu
t=2,00  Attempt 1 timeout
t=2,35  Hết backoff 350 ms
t=2,35  Attempt 2 bắt đầu
t=3,10  Server trả 503
t=3,10  Retry-After yêu cầu đợi 3 giây
t=5,00  Overall deadline của thao tác
```

Nếu cần chờ đến `t=6,10` trước khi retry theo chỉ dẫn server nhưng deadline là `t=5,00`, client **không khởi động attempt thứ ba**.

Kết quả có thể là trả lại `503` đã quan sát, một lỗi hết deadline hoặc trạng thái tương ứng của SDK, tùy hợp đồng. Điểm quan trọng: **không vi phạm deadline chỉ để sử dụng hết lượt thử còn lại**.

### Sơ đồ quyết định theo thời gian

```mermaid
flowchart TD
    A[Bắt đầu một thao tác logic] --> B[Tạo deadline tổng và maxAttempts]
    B --> C{Còn thời gian và chưa hủy?}
    C -- Không --> D[Dừng; trả kết quả/UNKNOWN phù hợp]
    C -- Có --> E[Gửi attempt với timeout ≤ remaining]
    E --> F{Thành công theo hợp đồng?}
    F -- Có --> G[Dừng thành công]
    F -- Không --> H{Lỗi có thể retry và lặp an toàn?}
    H -- Không --> I[Dừng hoặc đối soát]
    H -- Có --> J{Đã hết maxAttempts hoặc retry budget?}
    J -- Có --> D
    J -- Không --> K[Tính Retry-After/backoff+jitter]
    K --> L{Đủ thời gian chờ và gửi attempt tiếp?}
    L -- Không --> D
    L -- Có --> M[Đợi có khả năng hủy]
    M --> C
```

**Không có yêu cầu phải gửi đủ số lần thử.** Một điều kiện dừng mạnh hơn luôn có thể kết thúc sớm.

## 7. Exponential backoff: đợi lâu dần khi lỗi lặp

Khi một server tạm không phục vụ, việc gửi lại ngay có thể làm lỗi kéo dài. **Exponential backoff** tăng trần độ trễ theo số lần retry.

Công thức minh họa:

```text
cap(k) = min(maxDelay, baseDelay * 2^k)
```

Trong đó:

- `k = 0` với lần retry thứ nhất.
- `baseDelay` là thời gian cơ sở.
- `maxDelay` là trần độ trễ.
- `cap(k)` là trần dành cho lần retry đó.

Ví dụ `baseDelay=200 ms`, `maxDelay=2000 ms`:

| Retry thứ | `k` | Trần delay |
| --- | ---: | ---: |
| 1 | 0 | 200 ms |
| 2 | 1 | 400 ms |
| 3 | 2 | 800 ms |
| 4 | 3 | 1.600 ms |
| 5 | 4 | 2.000 ms, đã chạm trần |

Đó là **một chiến lược có thể chọn**, không phải thuật toán bắt buộc của HTTP. Tùy loại API, base/max delay phải phù hợp latency, rate limit và năng lực server.

### Không để phép nhân vượt giới hạn số

Khi số lần retry quá lớn, tính `baseDelay * 2^k` có thể overflow nếu không giới hạn. Production cần tính an toàn (saturating arithmetic hoặc kiểm tra trước phép nhân), kể cả khi số attempt thường đã nhỏ.

## 8. Jitter: tránh nhiều client cùng thử lại một lúc

Nếu hàng nghìn client đều gặp `503` cùng lúc, và tất cả đều chờ chính xác 200 ms rồi 400 ms, chúng có thể tạo các đợt request **đồng bộ** vào server.

**Jitter** là yếu tố ngẫu nhiên giúp phân tán thời điểm retry.

Một biến thể thường dùng là **full jitter**:

```text
cap(k)   = min(maxDelay, baseDelay * 2^k)
delay(k) = random(0, cap(k))
```

Ví dụ với cap 800 ms, mỗi client có thể đợi một khoảng khác nhau trong `[0, 800 ms]`.

| Cách chờ | Ví dụ | Rủi ro |
| --- | --- | --- |
| Không chờ | 0 ms mọi lần | Gửi dồn dập vào server lỗi |
| Backoff cố định đồng bộ | 200, 400, 800 ms | Các client vẫn cùng lúc retry |
| Backoff + full jitter | Ngẫu nhiên trong từng trần | Giảm xác suất “thundering herd” |
| Retry theo lịch server | Theo `Retry-After` | Tôn trọng backpressure; có thể cần jitter **sau mốc tối thiểu** nếu hợp đồng cho phép |

### Jitter không thay thế giới hạn

Nếu dùng full jitter nhưng `maxAttempts` vô hạn, một client vẫn có thể thử lại mãi. Nếu không có deadline, chuỗi chờ dài vẫn có thể vượt yêu cầu người dùng. **Backoff + jitter phải đi cùng attempt/time budget.**

### Không thêm jitter theo cách vi phạm hướng dẫn server

Khi có `Retry-After`, không được chọn ngẫu nhiên một giá trị **nhỏ hơn** khoảng chờ server khuyến nghị chỉ vì full jitter. Một chính sách phổ biến là:

```text
delayToUse = max(backoffWithJitter, retryAfterDelay)
```

Nếu muốn tránh nhiều client thức dậy đúng cùng thời điểm `Retry-After`, có thể thêm độ phân tán **sau** thời điểm tối thiểu, nếu tổng deadline cho phép. Cách kết hợp cụ thể do chính sách client và hợp đồng server quyết định.

## 9. `Retry-After`: server báo phải đợi bao lâu?

`Retry-After` có thể xuất hiện với những response như `429 Too Many Requests` hoặc `503 Service Unavailable`.

### Dạng số giây

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 15
Content-Type: application/problem+json

{"title":"Too Many Requests","status":429}
```

`Retry-After: 15` chỉ khoảng chờ **15 giây**, không phải 15 ms hoặc “15 lần retry”.

### Dạng HTTP-date

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 01 Jan 2030 00:00:00 GMT
```

Đây là thời điểm HTTP-date; client cần tính khoảng còn lại so với đồng hồ đang dùng và lưu ý sai lệch đồng hồ giữa client/server.

### Khi `Retry-After` dài hơn deadline

Ví dụ:

```text
Deadline còn:           3 giây
Retry-After:           20 giây
Số attempts còn:        2
```

**Quyết định hợp lý:** không gửi thêm request trong deadline hiện tại. Có thể trả kết quả lỗi tạm thời hoặc chuyển sang cơ chế nền/đối soát theo hợp đồng.

**Không coi số attempts còn dư là lý do được phép bỏ qua `Retry-After`.**

### Trường hợp header thiếu hoặc sai

Nếu không có `Retry-After`:

- Dùng chính sách backoff + jitter của client.
- Có thể giảm tần suất đồng thời hoặc chặn retry nếu rate limit kéo dài.

Nếu giá trị không hợp lệ hoặc quá lớn:

- Đọc nó theo parser phòng thủ.
- Không overflow khi đổi giây sang mili-giây.
- Dùng fallback đã công bố cho giá trị không hợp lệ.
- Khi giá trị hợp lệ nhưng vượt budget/deadline, **dừng** thay vì lén cắt nó xuống một khoảng chờ ngắn hơn.

`Retry-After` cũng có vai trò ở một số response **3xx redirect**. Đó là chỉ dẫn cho việc chuyển hướng, không phải tự động lặp request đến cùng URI; xử lý redirect cần tuân quy tắc riêng.

## 10. Điều kiện dừng 1: đã đạt mục tiêu thành công

**Khi request thành công theo hợp đồng, phải dừng retry.** Điều này nghe hiển nhiên, nhưng cách xác định “thành công” đôi khi bị viết sai.

### Không chỉ coi `200 OK` là thành công

| Status | Diễn giải thường gặp | Điều client nên làm |
| --- | --- | --- |
| `200 OK` | Request xử lý thành công, có thể kèm representation | Parse body/schema theo hợp đồng |
| `201 Created` | Tài nguyên được tạo | Lưu `Location`/resource ID |
| `202 Accepted` | Request được nhận, **chưa chắc xử lý xong** | Theo dõi job/operation theo hợp đồng; không retry POST tạo thêm job |
| `204 No Content` | Request thành công, không có response content | Không cố parse body JSON |
| `206 Partial Content` | Trả một phần representation theo range | Kiểm tra range/assembly, không coi là lỗi chung |
| `304 Not Modified` | Conditional request/cache validation | Dùng cache metadata; không retry như `5xx` |

Với một API bất đồng bộ, **`202` có thể kết thúc giai đoạn “submit operation”** nhưng không có nghĩa công việc nền đã hoàn tất. Client chuyển sang **polling** hoặc nhận webhook theo hợp đồng; đó là một workflow khác với retry lại chính `POST`.

**Không gửi tiếp chỉ vì chưa thấy `200`.**

## 11. Điều kiện dừng 2: lỗi không thể sửa bằng cách gửi lại y nguyên

Các lỗi request/credential/configuration thường cần sửa nguyên nhân, không phải thử lại.

| Tín hiệu | Quyết định thường phù hợp | Ghi chú |
| --- | --- | --- |
| `400 Bad Request` | Dừng; sửa request | JSON/cú pháp/validation |
| `401 Unauthorized` | Dừng hoặc refresh credential có giới hạn | Không thử lại vô hạn với token cũ |
| `403 Forbidden` | Dừng; kiểm tra quyền | Retry y nguyên không cấp thêm quyền |
| `404 Not Found` | Dừng/kiểm tra URI | Ngoại lệ polling eventual consistency phải theo hợp đồng |
| `405 Method Not Allowed` | Dừng; dùng method đúng | Không sửa bằng backoff |
| `409 Conflict` | Dừng hoặc hòa giải trạng thái | Không mặc định mọi 409 là transient |
| `412 Precondition Failed` | Dừng retry y nguyên; đọc lại validator | `If-Match` cũ không tự khớp |
| `413 Content Too Large` | Đổi chiến lược upload/body | Không gửi lại body y nguyên |
| `415 Unsupported Media Type` | Đổi serializer, `Content-Type` hoặc content coding | `Accept` response không sửa input sai |
| `422 Unprocessable Content` | Sửa nội dung nghiệp vụ | Retry y nguyên thường vô ích |
| TLS certificate không hợp lệ | Dừng; sửa cấu hình tin cậy | Không tắt xác minh TLS để retry |
| Hostname hoặc port sai cố định | Dừng; sửa cấu hình | Không retry dài vô nghĩa |

### `401` có ngoại lệ được kiểm soát

Nếu API cho phép refresh access token, client có thể làm mới rồi gửi lại **một lần phù hợp với policy**. Đây là **sửa điều kiện xác thực**, không phải `401` tự biến thành transient. Với thao tác có tác dụng phụ, vẫn cần xét request trước đã xử lý hay chưa và idempotency.

### `409` và `412` có thể cần một request mới, không phải retry

Một cập nhật `PUT` với `If-Match: "v7"` nhận `412` thường cần:

1. `GET` tài nguyên hiện tại.
2. Xem ETag và dữ liệu mới.
3. Hòa giải xung đột nghiệp vụ.
4. Nếu người dùng vẫn muốn thay đổi, tạo **request mới** với điều kiện hợp lệ.

Lặp request cũ vô hạn không giúp validator cũ tự trở thành đúng. `412` sau read timeout cũng có thể xảy ra vì attempt đầu đã thành công và ETag đổi; cần **đối soát**, không suy kết quả trước chỉ từ status.

## 12. Điều kiện dừng 3: lỗi tạm thời nhưng request không an toàn khi lặp

Một số status có khả năng tự hồi phục:

| Lỗi/status | Vì sao có thể tạm thời? | Có tự động retry mọi method không? |
| --- | --- | --- |
| `408 Request Timeout` | Server không nhận đủ request kịp | **Không**; xét method và kết quả |
| `429 Too Many Requests` | Rate limit có thể hết sau một thời gian | **Không**; đợi `Retry-After` và xét an toàn |
| `500 Internal Server Error` | Có thể lỗi thoáng qua, nhưng cũng có thể bug lâu dài | **Không** |
| `502 Bad Gateway` | Upstream/gateway lỗi thoáng qua | **Không**; upstream có thể đã commit |
| `503 Service Unavailable` | Quá tải/bảo trì | **Không**; backoff và xét tác dụng |
| `504 Gateway Timeout` | Gateway đợi upstream quá hạn | **Không**; upstream có thể đã commit |

### Tính lũy đẳng của method

| Method | Idempotent theo ngữ nghĩa HTTP? | Điểm cần kiểm tra |
| --- | --- | --- |
| `GET`, `HEAD` | Có, và safe | Có thể retry lỗi tạm thời trong budget |
| `OPTIONS`, `TRACE` | Có | `TRACE` thường bị tắt vì bảo mật |
| `PUT` | Có | Retry cùng trạng thái đích và cùng điều kiện; server phải tuân ngữ nghĩa |
| `DELETE` | Có | Status có thể đổi `204 → 404` mà tác dụng cuối vẫn không đổi |
| `POST` | Không mặc định | Cần server-side idempotency hoặc bằng chứng chưa xử lý |
| `PATCH` | Không mặc định | Phụ thuộc patch cụ thể và hợp đồng |

**Lỗi có thể hồi phục ≠ thao tác an toàn để gửi lại.**

### Read timeout sau `POST`: phải ngừng retry mù

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders
    S->>D: COMMIT order 101
    D-->>S: OK
    S--xC: Response 201 thất lạc
    Note over C: Read timeout, kết quả chưa xác định
    C-->>C: Không tự tạo POST thứ hai
    C->>S: Truy vấn operation theo business reference nếu API hỗ trợ
    S-->>C: Order 101 đã tồn tại
```

Nếu server **không có idempotency key hoặc endpoint tra cứu trạng thái**, client nên báo **outcome unknown** và chuyển đối soát thay vì hứa rằng thao tác thất bại.

Tương tự, `504` từ gateway không bảo đảm upstream chưa ghi dữ liệu.

## 13. Điều kiện dừng 4: body không thể phát lại đúng

Ngay cả khi `PUT` là idempotent theo method, client còn phải **tái tạo được request**.

Ví dụ upload:

```text
PUT /files/42
body lấy từ một InputStream chỉ đọc một lần
kết nối đứt ở 70% body
lần retry không còn nguồn byte ban đầu
```

Nếu retry với body trống, body thiếu, dữ liệu khác hoặc chữ ký không còn hợp lệ, đó không phải lần gửi lại đúng request.

Kiểm tra:

- Có thể mở stream mới hoặc buffer dữ liệu trong giới hạn an toàn không?
- Có checksum/length để phát hiện body không nguyên vẹn không?
- `Content-Type`, `Content-Encoding` và schema còn phù hợp không?
- `If-Match`/precondition và idempotency key có giữ ý nghĩa không?
- Chữ ký có phải tạo lại theo protocol nhưng vẫn ràng buộc **cùng payload** không?
- Upload lớn có giao thức **resume** hoặc chunk ID thay vì gửi lại toàn bộ không?

**Khi request không replayable, dừng retry tự động**; phục hồi nguồn body hoặc dùng cơ chế resume/đối soát theo hợp đồng.

## 14. Điều kiện dừng 5: hết số attempt

Giả sử:

```text
maxAttempts = 3
attempt 1 -> 503
attempt 2 -> 503
attempt 3 -> 503
```

Dù `503` có thể hết sau vài giây, client **dừng** vì đã dùng hết ba attempt. Không tự thêm attempt thứ tư.

Dừng ở đây thường là trả lại **lỗi gần nhất**, một exception đã được phân loại, hoặc kết quả “retry exhausted” của SDK. Nếu đây là thao tác `POST` có kết quả chưa chắc chắn, **đừng tự biến nó thành “giao dịch chắc chắn thất bại”**; có thể cần trạng thái chưa xác định và bước đối soát.

### Phân biệt exhausted và terminal

| Tình huống | Tại sao dừng? |
| --- | --- |
| `GET` trả `400` ngay attempt đầu | **Terminal**: lỗi không retryable |
| `GET` trả `503` ba lần | **Exhausted**: hết số attempt |
| `GET` trả `429`, `Retry-After` vượt deadline | **Deadline/backpressure** |
| `POST` gặp read timeout, không có dedup | **Safety stop**: không chắc tác dụng |
| Caller hủy request | **Cancellation stop** |

Các lý do dừng nên được giữ riêng trong log/metrics để không làm mất tín hiệu chẩn đoán.

## 15. Điều kiện dừng 6: hết overall deadline

Ví dụ:

```text
Overall deadline: 5 s
Attempt 1: mất 2 s -> timeout
Backoff 1: 0,5 s
Attempt 2: mất 2 s -> 503
Còn 0,5 s
Độ trễ tối thiểu hợp lệ trước retry tiếp: 1 s
-> DỪNG vì không còn thời gian.
```

Một cách tính trước lần gửi mới:

```text
remaining = deadline - now
requiredWait = max(retryAfter, backoffWithJitter)

if requiredWait >= remaining:
    STOP

if remaining - requiredWait < minimumTimeForUsefulAttempt:
    STOP

perAttemptTimeout = min(maxPerAttemptTimeout, remainingAfterWait)
```

`minimumTimeForUsefulAttempt` là lựa chọn thiết kế; không có con số chuẩn HTTP.

### Hết deadline không đồng nghĩa server rollback

Một HTTP call có thể kết thúc phía client vì deadline, trong khi server vẫn đang:

- Xử lý request.
- Chờ database transaction.
- Gửi message.
- Nhận callback của payment provider.
- Ghi kết quả vào storage.

Hệ thống cần tách **“client không chờ nữa”** khỏi **“operation đã bị hủy thật”**. Nếu nghiệp vụ yêu cầu hủy, nên có state machine và cancel API riêng khi phù hợp.

## 16. Điều kiện dừng 7: caller hủy hoặc mục tiêu không còn

Ví dụ:

- Người dùng đóng màn hình tìm kiếm.
- Một tác vụ nền bị shutdown.
- Caller đã có kết quả từ một nguồn khác.
- Request phụ thuộc vào phiên giao dịch đã hết hạn.
- Một tác vụ tạo báo cáo được người dùng hủy.

Khi nhận cancellation:

1. **Dừng mọi retry chưa bắt đầu**.
2. Hủy việc chờ backoff nếu cơ chế hỗ trợ.
3. Cố gắng ngừng attempt hiện tại theo API client.
4. Không khẳng định server đã rollback chỉ vì client hủy.
5. Với thao tác có tác dụng phụ, giữ ID/reference để tra cứu outcome nếu cần.

### Cancellation cần lan truyền

Một client đã hủy nhưng gateway vẫn tiếp tục retry nội bộ có thể khiến server xử lý request không còn ý nghĩa. Vì vậy cần truyền cancellation/deadline khi khả thi, nhưng cũng phải chấp nhận **việc hủy không thể đảm bảo hoàn tác tác dụng đã commit**.

## 17. Điều kiện dừng 8: retry budget đã cạn hoặc circuit breaker mở

`maxAttempts` là giới hạn cho **một thao tác**. Nhưng nếu một triệu thao tác đều được retry ba lần, lượng tải sinh thêm vẫn lớn.

### Retry budget

Có thể dùng một budget ở cấp service/client:

```text
Ví dụ minh họa:
    Cho phép tối đa 10 retry requests
    trên mỗi 100 requests ban đầu trong một cửa sổ đo lường,
    hoặc một token bucket riêng cho retry.
```

Đó là **tham số thiết kế**, không phải mức bắt buộc. Ý tưởng là:

- Request ban đầu và retry có thể dùng quota khác nhau.
- Khi dependency lỗi hàng loạt, không để tất cả request ban đầu đồng loạt nhân thành 3–5 request.
- Khi budget cạn, **dừng retry**, kể cả còn `maxAttempts` và thời gian.

### Circuit breaker

Một circuit breaker có thể:

- **Closed:** cho request đi qua bình thường.
- **Open:** tạm ngăn lời gọi mới khi dependency lỗi nhiều.
- **Half-open:** cho lượng request thăm dò nhỏ để xem service đã hồi phục chưa.

Nếu breaker **Open**, retry không nên cố vòng qua giới hạn đó. Nếu thăm dò Half-open được cho phép, chỉ những lời gọi được policy chấp nhận mới nên đi qua.

### Rate limiting và concurrency limiting

Ngoài retry budget, cần giới hạn số request đồng thời, đặc biệt khi endpoint xử lý lâu. Tránh để retry chiếm toàn bộ connection pool và chặn request mới có khả năng thành công.

## 18. Thứ tự ưu tiên của các điều kiện dừng

Khi nhiều điều kiện xảy ra cùng lúc, chính sách phải có thứ tự rõ. Một quy trình thực tế:

1. **Đã nhận thành công cuối cùng theo contract:** trả kết quả, không gửi thêm.
2. **Caller đã hủy hoặc deadline hết:** dừng attempt mới, giữ trạng thái outcome nếu cần.
3. **Lỗi terminal/validation/config:** không gửi lại request y nguyên.
4. **Không đủ bằng chứng an toàn khi lặp:** dừng retry, ưu tiên tra cứu/đối soát.
5. **Request không replayable:** dừng, không gửi payload thiếu/khác.
6. **Đã hết `maxAttempts` hoặc retry budget:** dừng.
7. **Có `Retry-After` hoặc backoff nhưng không đủ thời gian chờ:** dừng.
8. **Nếu mọi điều kiện đều qua:** đợi có khả năng hủy và thử lại.

Thứ tự cụ thể có thể đổi theo SDK, nhưng bất kỳ thiết kế nào cũng phải tránh:

- Retry thao tác ghi không an toàn chỉ vì status là `503`.
- Bỏ qua deadline để chờ hết `Retry-After`.
- Gửi một attempt mới sau khi caller hủy.
- Thử lại dù lỗi rõ ràng phải sửa input.
- Reset attempt count sau mỗi `504` và tạo vòng lặp vô hạn.

## 19. Status nào cần dừng, status nào chỉ là ứng viên retry?

Không có danh sách status tự động đúng cho mọi hệ thống.

| Status hoặc sự kiện | Có thể cân nhắc retry? | Khi nào dừng? |
| --- | --- | --- |
| `200` / `201` / `204` | Thường **không cần** | Dừng khi đạt hợp đồng |
| `202 Accepted` | Không retry submit chỉ vì job chưa xong | Chuyển sang polling/status |
| `206 Partial Content` | Không coi là lỗi retry chung | Xử lý range đúng hợp đồng |
| `304 Not Modified` | Không | Dùng cache revalidation |
| `301`/`302`/`303`/`307`/`308` | Chuyển hướng, không phải lỗi retry thông thường | Xử lý redirect và giới hạn riêng |
| `400`/`405`/`415`/`422` | Thường không | Sửa request trước |
| `401` | Có thể refresh token một lần theo contract | Dừng nếu không khôi phục xác thực |
| `403`/`404` | Thường không | Quyền/URI; ngoại lệ polling được công bố |
| `409`/`412` | Không retry y nguyên | Hòa giải xung đột hoặc trạng thái đã thay đổi |
| `408` | Có điều kiện | Dừng khi không lũy đẳng/không replayable/budget hết |
| `429` | Có điều kiện sau khi chờ | Dừng nếu quota/backpressure hoặc deadline không cho phép |
| `500` | Chỉ khi có cơ sở transient | Dừng nếu side effect chưa rõ hoặc lỗi kéo dài |
| `502`/`503`/`504` | Có điều kiện | Dừng nếu không an toàn khi lặp hoặc cạn budget |
| `421 Misdirected Request` | Có thể gửi trên **kết nối khác phù hợp** | Không lặp vô hạn trên cùng kết nối sai |
| `425 Too Early` | Có thể gửi lại **không dùng early data** | Không xem như lỗi quá tải chung |
| DNS hostname không tồn tại | Thường không | Sửa hostname/cấu hình |
| Connect timeout ngắn | Có thể | Dừng nếu quá số lần/thời gian hoặc lỗi cố định |
| Read timeout sau `POST` | Phụ thuộc idempotency | Dừng retry mù nếu outcome không chắc chắn |

`421` và `425` có cơ chế đặc thù của giao thức; không nhất thiết đưa vào một hàm retry status chung dành cho `429`/`503`.

### Tại sao không retry mọi `500`?

`500` có thể là lỗi tạm thời, nhưng cũng có thể:

- Bug ứng dụng không biến mất qua vài mili-giây.
- Lỗi cấu hình cố định.
- Lỗi xảy ra **sau khi server đã ghi dữ liệu** nhưng trước khi dựng response.

Vì vậy `500` cần chính sách theo endpoint và quan sát vận hành, không đơn giản thêm vào mọi retry policy.

## 20. Mẫu chính sách retry theo nhóm endpoint

| Nhóm endpoint | Lỗi được xem xét | Điều kiện an toàn | Điều kiện dừng đặc biệt |
| --- | --- | --- | --- |
| `GET /lessons/42` | Timeout, `408`, `429`, `502`, `503`, `504` | GET đúng ngữ nghĩa safe/idempotent | Hết deadline, rate limit, cancellation |
| `HEAD /lessons/42` | Tương tự GET | HEAD idempotent | Chỉ cần metadata; đừng retry khi đã đủ |
| `PUT /profiles/42` | Lỗi mạng/gateway tạm | Body cùng trạng thái đích, server tuân PUT | `412` cần đối soát; không bỏ precondition |
| `DELETE /documents/42` | Timeout/gateway tạm | Hợp đồng DELETE lũy đẳng | `404` lần sau phải giải thích theo mục tiêu |
| `POST /orders` có idempotency key | Chỉ lỗi cho phép theo hợp đồng | Cùng key/payload/scope, còn TTL, server dedup | Key mismatch, operation đang xử lý, deadline |
| `POST /payments` không chống trùng | Không tự retry sau response không rõ | Cần bằng chứng chắc chắn chưa áp dụng | Chuyển đối soát, không tạo charge thứ hai |
| `POST /jobs` đã trả `202` | Không retry submit | Công việc đã được chấp nhận | Poll job theo contract |
| `PATCH /counter` tăng `+1` | Không tự retry mù | Cần idempotency nghiệp vụ hoặc bằng chứng chưa áp dụng | Dừng nếu outcome unknown |
| Upload stream một lần | Phụ thuộc lỗi | Có thể tái tạo body hoặc resume protocol | Dừng nếu không thể replay đúng |

Dù `PUT` và `DELETE` idempotent theo ngữ nghĩa HTTP, **trạng thái bị thay đổi bởi actor khác** có thể làm retry ghi đè dữ liệu mới. Cần concurrency control như `ETag` và `If-Match` nếu nghiệp vụ cần bảo vệ cập nhật cạnh tranh.

## 21. Pseudocode: chính sách dừng có thể kiểm thử

```text
function executeWithRetry(operation, policy):
    start = monotonicNow()
    attempts = 0
    lastObservation = null

    while true:
        remaining = policy.totalBudget - (monotonicNow() - start)

        if operation.cancelled:
            return STOP_CANCELLED(lastObservation)
        if remaining <= 0:
            return STOP_DEADLINE(lastObservation)
        if attempts >= policy.maxAttempts:
            return STOP_ATTEMPTS(lastObservation)
        if policy.retryBudgetExhausted:
            return STOP_RETRY_BUDGET(lastObservation)

        attempts += 1
        attemptTimeout = min(policy.perAttemptMaxTimeout, remaining)
        observation = sendOneAttempt(operation, attemptTimeout)
        lastObservation = observation

        if observation.meetsSuccessContract:
            return SUCCESS(observation)

        if observation.isTerminal:
            return STOP_TERMINAL(observation)

        if not observation.mayBeTransient:
            return STOP_NOT_RETRYABLE(observation)

        if not operation.safeToRepeat(observation):
            return UNKNOWN_OUTCOME_OR_RECONCILE(observation)

        if not operation.requestReplayable:
            return STOP_NON_REPLAYABLE(observation)

        if attempts >= policy.maxAttempts:
            return STOP_ATTEMPTS(observation)

        wait = max(
            policy.backoffWithJitter(attempts),
            parseRetryAfterIfRelevant(observation)
        )
        remaining = policy.totalBudget - (monotonicNow() - start)

        if wait + policy.minimumUsefulAttemptTime > remaining:
            return STOP_DEADLINE_OR_BACKPRESSURE(observation)

        cancellableSleep(wait)
```

**Điểm cần nhớ:**

- `sendOneAttempt` không phải hàm được phép tự retry vô hạn; nếu thư viện HTTP đã retry nội bộ, cần hiểu và điều phối hành vi đó.
- `safeToRepeat` phụ thuộc method **và hợp đồng endpoint**, không chỉ exception.
- `parseRetryAfterIfRelevant` phải hỗ trợ số giây và HTTP-date.
- Chờ phải **có thể hủy** hoặc ít nhất đáp ứng nhanh với cancellation nếu hệ thống yêu cầu.
- Khi outcome chưa rõ sau `POST`, kết quả cuối có thể là **UNKNOWN**, không phải “failed chắc chắn”.

## 22. Java `HttpClient`: GET với ba lần gửi và deadline tổng

Đoạn mã sau minh họa Java 11+ cho một **`GET`**; GET được chọn vì có ngữ nghĩa safe/idempotent. Nó giới hạn:

- Tối đa **3 attempts** tính cả lần đầu.
- Thời gian tổng mục tiêu **8 giây**.
- Per-attempt timeout không vượt thời gian còn lại.
- Retry một tập status có thể tạm thời.
- Backoff + full jitter.
- `Retry-After` số giây hoặc HTTP-date.
- Không gửi thêm khi không đủ thời gian chờ hoặc đã hết attempts.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;

public class BoundedGetRetry {
    private static final int MAX_ATTEMPTS = 3;
    private static final long TOTAL_NS =
        Duration.ofSeconds(8).toNanos();
    private static final long PER_ATTEMPT_NS =
        Duration.ofSeconds(2).toNanos();

    private static boolean retryableStatus(int code) {
        return code == 408 || code == 429
            || code == 502 || code == 503 || code == 504;
    }

    private static long remainingNs(long startNs) {
        // Đo elapsed bằng đồng hồ monotonic của cùng process.
        return TOTAL_NS - (System.nanoTime() - startNs);
    }

    private static long fullJitterMs(int retryNumber) {
        // retryNumber=1 -> cap 200 ms; retryNumber=2 -> 400 ms
        long cap = Math.min(2_000L, 200L << (retryNumber - 1));
        return ThreadLocalRandom.current().nextLong(cap + 1);
    }

    private static long retryAfterMs(HttpResponse<?> response) {
        Optional<String> value = response.headers()
            .firstValue("Retry-After");

        if (value.isEmpty()) return -1L;

        String raw = value.get().trim();
        if (raw.matches("[0-9]+")) {
            try {
                return Math.multiplyExact(
                    Long.parseLong(raw), 1_000L);
            } catch (NumberFormatException | ArithmeticException ex) {
                return -1L; // Trị số không thể biểu diễn.
            }
        }

        try {
            Instant when = ZonedDateTime.parse(
                raw, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            return Math.max(0L,
                Duration.between(Instant.now(), when).toMillis());
        } catch (DateTimeParseException | ArithmeticException ex) {
            return -1L; // Dữ liệu không hợp lệ.
        }
    }

    public static HttpResponse<String> get(
            HttpClient client, URI uri)
            throws IOException, InterruptedException {

        long started = System.nanoTime();
        HttpResponse<String> lastResponse = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = remainingNs(started);
            if (remaining <= Duration.ofMillis(100).toNanos()) {
                if (lastResponse != null) return lastResponse;
                throw new IOException("Overall deadline exhausted");
            }

            HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofNanos(
                    Math.min(PER_ATTEMPT_NS, remaining)))
                .header("Accept", "application/json")
                .GET()
                .build();

            boolean timedOut = false;
            try {
                HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

                lastResponse = response;
                if (!retryableStatus(response.statusCode())) {
                    return response; // Thành công hoặc lỗi terminal.
                }
            } catch (HttpTimeoutException ex) {
                timedOut = true; // GET có thể xem xét retry.
            }

            if (attempt == MAX_ATTEMPTS) break;

            long delay = fullJitterMs(attempt);
            if (!timedOut && lastResponse != null) {
                int code = lastResponse.statusCode();
                if (code == 429 || code == 503) {
                    long suggested = retryAfterMs(lastResponse);
                    if (suggested >= 0L) {
                        delay = Math.max(delay, suggested);
                    }
                }
            }

            long timeLeftNs = remainingNs(started);
            long safetyNs = Duration.ofMillis(100).toNanos();

            // Tránh đổi delay quá lớn sang nanoseconds gây overflow.
            if (delay > (timeLeftNs - safetyNs) / 1_000_000L) {
                if (lastResponse != null) return lastResponse;
                throw new IOException("No time for next attempt");
            }

            Thread.sleep(delay);
        }

        if (lastResponse != null) return lastResponse;
        throw new IOException("GET attempts exhausted by timeout");
    }

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

        HttpResponse<String> response = get(
            client, URI.create("http://localhost:8080/lessons/42"));

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Body: " + response.body());
    }
}
```

### Giới hạn quan trọng của ví dụ

1. **Chỉ dành cho GET.** Không thay `GET()` thành `POST()` rồi bật vòng lặp giống hệt trên endpoint tạo giao dịch.
2. Code chỉ bắt `HttpTimeoutException`. Những `IOException` khác được truyền ra để tránh retry mù lỗi certificate, DNS/config hoặc lỗi không được phân loại; production có thể phân loại rõ những lỗi mạng tạm thời khác.
3. Đây là **mô hình đồng bộ**; `Thread.sleep` chặn thread. Hệ thống tải lớn có thể dùng async scheduler, cancellation token và deadline được truyền đi.
4. `HttpRequest.timeout` thuộc semantics `HttpClient` của Java; vẫn phải kiểm thử ứng xử với DNS/TLS, download body dài và các tầng proxy. Đừng tuyên bố là hard wall-clock guarantee tuyệt đối.
5. Đo thời gian bằng `System.nanoTime()` trong một process; không truyền mốc đó trực tiếp sang máy khác.
6. `Retry-After` dạng HTTP-date phụ thuộc đồng hồ wall clock; có thể sai lệch. Code parse một field; production cần chính sách phòng thủ trước nhiều giá trị/header sai và độ trễ bất hợp lý.
7. Khi delay còn quá ít, ví dụ **trả response lỗi gần nhất** thay vì tạo attempt mới. Nếu toàn bộ attempts chỉ timeout, code trả `IOException`; một ứng dụng thật nên dùng kiểu kết quả/exception có mã lý do dừng rõ ràng.
8. Nếu đã nhận `503` ở attempt trước rồi attempt mới timeout, `lastResponse` vẫn giữ status cũ trong đoạn minh họa. Production cần lưu **lastObservation** chính xác (response hoặc exception) để không làm mất nguyên nhân thực sự mới nhất.
9. Chưa có **retry budget toàn hệ thống, circuit breaker, cancellation tường minh, HTTP tracing** hay đảm bảo yêu cầu xử lý **response body có schema đúng**.
10. Với request bị hủy hoặc thao tác ghi sau timeout, cần một cách xử lý hoàn toàn khác: **ngừng attempt mới và đối soát** khi outcome chưa chắc chắn.

**Điểm đáng học ở ví dụ là các giới hạn được kiểm tra trước và sau mỗi attempt**, chứ không phải chính xác bộ timeout hay retry status nào.

## 23. Ví dụ Java dễ sai: deadline bị reset và retry vô hạn

### Sai: tạo budget mới mỗi vòng

```java
while (true) {
    long started = System.nanoTime(); // Sai: reset ở mỗi vòng
    try {
        return callServer();
    } catch (Exception ex) {
        Thread.sleep(100);
    }
}
```

Hàm này vừa bắt mọi exception, vừa không giới hạn số attempt, vừa không bảo đảm tổng thời gian. Nó có thể phát lại lỗi input, permission hoặc thao tác `POST` đã commit.

### Sai: lặp POST với key mới

```java
for (int attempt = 0; attempt < 3; attempt++) {
    String idempotencyKey = java.util.UUID.randomUUID().toString();
    // Sai nếu đây là ba attempts của cùng một payment!
    sendPayment(idempotencyKey);
}
```

Với một API đã hỗ trợ idempotency, **cùng một ý định phải dùng cùng key**, payload và scope trong phạm vi hợp đồng. Tạo key mới trên mỗi retry khiến server có thể coi đó là **ba thao tác độc lập**.

### Sai: không giới hạn tổng thời gian

```text
attemptTimeout = 5s
retries = 10
retryDelay = exponential
overallDeadline = none
```

Mặc dù từng attempt có timeout 5 giây, toàn thao tác có thể kéo dài rất lâu khi cộng tất cả lần thử và thời gian chờ.

### Sai: coi response lỗi là chưa có tác dụng

```text
POST /payments
-> 504 Gateway Timeout
-> Retry ngay một POST mới không có key

Sai vì upstream có thể đã thu tiền.
```

**Hành động đúng:** tra cứu transaction reference hoặc dùng idempotency key được server hỗ trợ để retry an toàn; nếu không xác minh được, báo **UNKNOWN** và đối soát.

## 24. Thực hành với `curl`

Các ví dụ dùng API **thử nghiệm do bạn tự triển khai** tại `http://localhost:8080`. Lệnh không bảo đảm endpoint tồn tại hoặc sẽ trả đúng tình huống minh họa.

### 24.1. Giới hạn số lần retry cho GET

```bash
curl -i \
  --retry 2 \
  --retry-delay 1 \
  --connect-timeout 2 \
  --max-time 5 \
  http://localhost:8080/lessons/42
```

Ý nghĩa:

- `--retry 2` cho phép tối đa **hai lần retry** ngoài lần gửi ban đầu, tùy loại lỗi curl nhận diện và phiên bản.
- `--retry-delay 1` đặt thời gian chờ minh họa là 1 giây giữa các lần thử, thay vì backoff tự động của curl.
- `--connect-timeout 2` giới hạn thiết lập kết nối.
- `--max-time 5` giới hạn **mỗi transfer** theo semantics curl; nó không phải overall deadline cho toàn chuỗi retry.

### 24.2. Giới hạn thời gian của toàn chuỗi retry

Nhiều bản curl hỗ trợ `--retry-max-time`, dùng để giới hạn khoảng thời gian dành cho các lần retry theo semantics của curl:

```bash
curl -i \
  --retry 3 \
  --retry-delay 1 \
  --retry-max-time 8 \
  --connect-timeout 2 \
  --max-time 4 \
  http://localhost:8080/lessons/42
```

**Cần phân biệt:** `--retry-max-time` được curl dùng để quyết định liệu còn có thể bắt đầu một lần thử lại nữa hay không; nó **không nhất thiết cưỡng bức dừng ngay transfer đang chạy** khi đồng hồ vượt mốc. Nếu cần **hard overall deadline** cho toàn workflow, dùng cơ chế bên ngoài hoặc code có deadline kiểm soát đủ chặt, và kiểm thử với phiên bản curl đang sử dụng.

### 24.3. Khi gặp `429` có `Retry-After`

Tạo một endpoint test trả:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

Quan sát client có chờ phù hợp không; nếu deadline chỉ 5 giây, chính sách ứng dụng nên **ngừng**, không buộc thử lại sớm hơn mốc do server khuyến nghị.

### 24.4. Không tự bật retry mọi lỗi cho POST tạo đơn

```bash
curl -i \
  --max-time 3 \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","quantity":1}' \
  http://localhost:8080/orders
```

Nếu server đã tạo đơn nhưng response mất, chạy lại nguyên lệnh có thể tạo đơn thứ hai. Đừng bật các tùy chọn retry quá rộng như `--retry-all-errors` trên thao tác có side effect khi API không hỗ trợ chống lặp.

Nếu API **thực sự** hỗ trợ `Idempotency-Key`, client cần tạo key **một lần**, gửi cùng key/payload cho những retry được cho phép; khi hết budget hoặc key TTL, đối soát kết quả qua reference.

### 24.5. Quan sát số lần gửi

Trên môi trường thử nghiệm, dùng `curl -v` và log server để kiểm tra:

- Có bao nhiêu HTTP request vào server?
- Sau status nào curl thử lại?
- Có tôn trọng `Retry-After` không?
- Có dừng khi số retry/time budget hết không?
- Gateway có tự retry làm tổng upstream attempt nhiều hơn không?

**Không lấy số lần in status ở terminal làm số lần thực thi nghiệp vụ**; một request có thể qua nhiều tầng và nhiều attempt không trả response về client.

## 25. Ma trận kiểm thử 30 tình huống

| Ca | Điều kiện | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | `maxAttempts=1`, server `503` | Chỉ gửi một lần; không retry |
| T2 | `maxAttempts=3`, `503` liên tục | Gửi tối đa ba lần |
| T3 | `maxAttempts=3`, lần đầu `200` | Chỉ gửi một lần rồi dừng |
| T4 | `503` rồi `200` | Dừng ngay sau thành công |
| T5 | `400` ngay lần đầu | Không retry dù budget còn |
| T6 | `415` vì media type sai | Không gửi y nguyên lần hai |
| T7 | `401` do token hết hạn | Refresh có giới hạn, không vòng lặp vô hạn |
| T8 | `412` do `If-Match` cũ | Hòa giải trạng thái, không retry y nguyên |
| T9 | `429` có `Retry-After: 10` | Không retry trước thời gian được chỉ dẫn |
| T10 | `Retry-After` dài hơn deadline | Dừng hoặc chuyển workflow, không bỏ qua chỉ dẫn |
| T11 | `Retry-After` dạng HTTP-date | Parse ngày đúng, xét lệch đồng hồ |
| T12 | `Retry-After` không hợp lệ | Fallback rõ; không overflow/crash |
| T13 | Backoff 200/400/800 ms | Trần tăng đúng và không vượt max delay |
| T14 | Nhiều client gặp `503` cùng lúc | Jitter giúp phân tán thời điểm retry |
| T15 | Per-attempt 2s, deadline 5s | Không cho attempt mới vượt phần thời gian còn lại |
| T16 | Client dừng ở deadline | Không reset deadline giữa các attempt |
| T17 | Caller hủy khi đang sleep | Không gửi attempt tiếp; sleep có thể hủy |
| T18 | Caller hủy khi request đang chạy | Client dừng chờ, không tự suy rollback |
| T19 | Retry budget service đã cạn | Dừng dù còn `maxAttempts` |
| T20 | Circuit breaker đang Open | Không vượt breaker để retry |
| T21 | Client, gateway, service cùng retry | Không tạo retry amplification mất kiểm soát |
| T22 | `GET` read timeout | Retry giới hạn nếu kết nối/lỗi tạm |
| T23 | `GET` lỗi TLS certificate | Dừng, sửa cấu hình |
| T24 | `POST /orders` timeout không key | Không retry mù, outcome UNKNOWN |
| T25 | `POST /orders` có key còn TTL | Cùng key/payload, retry/query theo contract |
| T26 | `POST` có key đã hết TTL | Đối soát trước khi gửi lại |
| T27 | `PATCH /counter` tăng `+1` | Không tự retry sau response mất |
| T28 | Request body stream không replayable | Dừng hoặc tái tạo nguồn trước retry |
| T29 | `202 Accepted` từ job submit | Poll job; không retry POST tạo job thứ hai |
| T30 | `304 Not Modified` từ cache validation | Dùng cache metadata, không coi là lỗi retry |

### Ca kiểm thử tích hợp nên bổ sung

- Lỗi kết nối trước khi gửi vs sau khi gửi đủ body.
- `504` từ gateway trong khi origin đã commit.
- Retry xảy ra ở hai vùng server có độ trễ đồng bộ khác nhau.
- Response HTTP nhận đủ nhưng parse application schema thất bại.
- Tốc độ gửi request lúc dependency lỗi liên tục.
- Deadline bị truyền qua nhiều service.
- Cancellation xảy ra đúng lúc timer backoff chuẩn bị kết thúc.
- Retry sau khi người dùng đã điều hướng khỏi màn hình.
- Kết quả nghiệp vụ của lần trước chưa rõ nhưng retry policy dừng vì budget.

Một test tốt xác nhận **cả số HTTP attempts lẫn số tác dụng nghiệp vụ**.

## 26. Quan sát và báo cáo lý do dừng

Một client hoặc gateway nên có telemetry giúp trả lời **vì sao nó thử lại** và **vì sao nó dừng**.

| Dữ liệu | Ý nghĩa |
| --- | --- |
| Operation ID/trace ID | Liên kết những attempt của một thao tác |
| HTTP method và route | Xác định mức độ an toàn khi lặp |
| Attempt number, maxAttempts | Kiểm tra trần số lần gửi |
| Error category/status | Biết lỗi transport hay HTTP response |
| Request phase | Biết connect, send, read, gateway hay xử lý |
| Per-attempt duration | Thấy timeout từng lần |
| Total elapsed và remaining deadline | Kiểm tra deadline tổng |
| Backoff chosen | Đo độ trễ thực tế |
| `Retry-After` | Kiểm tra chỉ dẫn server |
| Stop reason | `SUCCESS`, `TERMINAL`, `ATTEMPTS_EXHAUSTED`, `DEADLINE`, `CANCELLED`, `UNSAFE_RETRY`, `NON_REPLAYABLE`, `BUDGET_EXHAUSTED` |
| Idempotency key/reference được bảo vệ | Xem retry có cùng operation không |
| Result state | Thành công, thất bại cuối, chưa xác định, đang đối soát |
| Total upstream calls | Phát hiện retry amplification |

### Phân biệt “retry thành công” với “dịch vụ khỏe”

Nếu 90% request đầu nhận `503` nhưng phần lớn thành công sau hai retry, tỷ lệ thành công cuối có thể trông đẹp trong khi latency, tài nguyên và trải nghiệm người dùng đang tệ. Vì vậy cần đo:

- **First-attempt success rate**.
- **Final success rate**.
- **Retries per operation**.
- **Latency bao gồm backoff**.
- **Retry amplification factor**.
- **Deadline/cancellation rate**.
- **Outcome-unknown rate** cho thao tác có side effect.

Không log token, cookie, nội dung thanh toán, body nhạy cảm hoặc key chứa thông tin người dùng. Trace ID giúp quan sát; nó **không thay thế idempotency key**.

## 27. Những hiểu nhầm phổ biến

| Hiểu nhầm | Điều đúng |
| --- | --- |
| “`maxRetries=3` nghĩa tổng ba lần gửi.” | Thường là ba lần **thêm**; xem semantics SDK |
| “Còn attempts thì cứ retry.” | Có thể đã hết deadline, caller hủy hoặc thao tác không an toàn |
| “Per-attempt timeout 2s và ba attempts nghĩa tổng tối đa 6s.” | Còn backoff và các giai đoạn liên quan |
| “`maxAttempts=3` buộc phải gửi đúng ba lần.” | Thành công/terminal sẽ dừng sớm |
| “Retry ngay sẽ hồi phục nhanh hơn.” | Có thể khuếch đại quá tải |
| “Backoff tăng dần là đủ.” | Cần jitter, deadline, budget, cancellation |
| “Jitter cho phép retry trước `Retry-After`.” | Không bỏ qua thời gian tối thiểu server khuyến nghị |
| “`Retry-After` lúc nào cũng là số giây.” | Có thể là HTTP-date |
| “`Retry-After` vượt deadline thì cứ ngủ thêm.” | Dừng attempt mới hoặc chuyển workflow |
| “Retry budget chỉ là maxAttempts.” | Budget có thể giới hạn retry **toàn service** |
| “Circuit breaker Open vẫn có thể retry để thử vận may.” | Phải tôn trọng policy breaker |
| “`200` là status thành công duy nhất.” | `201`, `202`, `204` và status khác có ngữ nghĩa riêng |
| “`202` nghĩa phải retry POST đến khi công việc xong.” | Poll job/status theo contract |
| “`304` là lỗi cần retry.” | Cache revalidation, không phải lỗi |
| “`400`/`415` có thể tự sửa bằng vài lần retry.” | Cần thay đổi request |
| “`503` là giấy phép retry mọi method.” | Còn phải an toàn khi lặp |
| “`504` nghĩa upstream chưa xử lý.” | Upstream có thể đã commit |
| “Read timeout làm server tự rollback.” | Client không nhận response không nói trạng thái transaction |
| “`PUT` idempotent nên không cần `If-Match`.” | Idempotency không ngăn cập nhật cạnh tranh |
| “Body stream nào cũng có thể gửi lại.” | Stream đọc một lần có thể không replayable |
| “Nhiều tầng retry làm hệ thống mạnh hơn.” | Có thể nhân số request lên nhiều lần |
| “Deadline reset mỗi retry vẫn là deadline tổng.” | Không, đó là deadline theo từng attempt |
| “Khi dừng retry nghĩa giao dịch chắc chắn thất bại.” | Với operation chưa rõ, phải giữ trạng thái UNKNOWN/đối soát |
| “Client cancel nghĩa server đã dừng và rollback.” | Không có bảo đảm đó |

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Phân biệt `maxAttempts=3` và `maxRetries=3`. Mỗi cấu hình thường cho tổng bao nhiêu lần gửi?

**Câu 2.** Ba attempt, mỗi attempt tối đa 2 giây, có backoff 0,5 giây rồi 1 giây. Tổng thời gian ví dụ có thể bằng bao nhiêu?

**Câu 3.** Vì sao nên đo elapsed time bằng `System.nanoTime()` khi tính deadline trong một process?

**Câu 4.** Một `GET` trả `503` hai lần rồi `200` lần thứ ba. Client có nên gửi attempt thứ tư nếu `maxAttempts=5` không?

**Câu 5.** `GET` nhận `429` với `Retry-After: 30` nhưng deadline chỉ còn 5 giây. Cách xử lý phù hợp là gì?

**Câu 6.** Backoff không jitter và jitter khác nhau ở điều gì khi hàng nghìn client cùng lỗi?

**Câu 7.** Vì sao retry budget toàn service có ích dù mỗi request đã có `maxAttempts=3`?

**Câu 8.** Một `POST /payments` có read timeout nhưng không có idempotency key. Nếu còn ba attempts, client có được gửi tiếp ngay không?

**Câu 9.** Server trả `202 Accepted` với `Location` đến job status. Có nên retry lại `POST` vì chưa có kết quả cuối?

**Câu 10.** Một `PUT` với `If-Match` nhận `412`. Vì sao dừng retry y nguyên thường đúng hơn gửi tiếp?

**Câu 11.** Nếu caller hủy sau khi request đến server, có thể khẳng định server đã rollback không?

**Câu 12.** Connect timeout có luôn chứng minh toàn bộ thao tác logic chưa gửi request lần nào không?

**Câu 13.** Tại sao không nên bật retry đồng thời ở SDK, gateway và service mà không có điều phối?

**Câu 14.** Khi nào một request idempotent vẫn không thể tự retry vì giới hạn kỹ thuật của body?

**Câu 15.** `--max-time` và `--retry-max-time` của curl khác nhau ở ý tưởng gì? Vì sao cả hai chưa chắc là hard wall-clock deadline cho workflow?

**Câu 16.** Nêu sáu stop reason nên có trong log của retry policy.

### Gợi ý trả lời

1. `maxAttempts=3` gồm lần đầu và tối đa hai retry; `maxRetries=3` thường thêm ba retry, tối đa bốn lần gửi.
2. Khoảng 7,5 giây cho các thành phần đã cho; không tính overhead khác nếu có.
3. Monotonic elapsed không phụ thuộc thay đổi đồng hồ wall-clock của hệ điều hành; chỉ dùng trong cùng process.
4. Không. Thành công rồi thì dừng, số attempts là trần chứ không phải mục tiêu phải dùng hết.
5. Không retry trước khoảng chờ; dừng theo deadline và đưa lỗi/điều phối phù hợp.
6. Jitter phân tán thời điểm thử lại, giảm nhiều client cùng dồn request sau các mốc 200/400/800 ms.
7. Nó chặn hàng loạt request cùng nhân tải khi dependency lỗi, không chỉ từng operation riêng.
8. Không. Timeout không nói payment chưa commit; kết quả chưa xác định, cần đối soát hoặc cơ chế lũy đẳng được server hỗ trợ.
9. Không. Theo dõi công việc qua `Location`/status theo hợp đồng.
10. Precondition đã không khớp; cần đọc lại trạng thái và hòa giải, không spam request cũ.
11. Không. Hủy phía client không tự rollback server.
12. Không. Có thể đã có attempt trước hoặc SDK/proxy retry ngầm; phải xét toàn bộ logical operation.
13. Các tầng có thể nhân số lần gọi cuối, tạo retry storm; cần budget, deadline và ownership.
14. Khi body là stream chỉ đọc một lần hoặc dữ liệu/chữ ký không tái tạo được tương đương.
15. `--max-time` giới hạn transfer theo semantics curl; `--retry-max-time` giới hạn giai đoạn quyết định retry. Phải kiểm tra bản curl và kiểm soát ngoài nếu cần hard deadline.
16. Ví dụ `SUCCESS`, `TERMINAL`, `ATTEMPTS_EXHAUSTED`, `DEADLINE`, `CANCELLED`, `UNSAFE_RETRY`, `BUDGET_EXHAUSTED`.

## Ghi nhớ

- **Attempts bao gồm lần gửi đầu; retries là những lần gửi thêm.** Đọc đúng ý nghĩa `maxAttempts` và `maxRetries` trong SDK.
- **Per-attempt timeout khác overall deadline.** Tổng thời gian gồm attempt, backoff và những công việc liên quan; deadline phải tạo một lần cho một thao tác logic.
- **Backoff + jitter giảm retry storm**, nhưng vẫn phải có max attempts, retry budget, deadline và cancellation.
- **`Retry-After` cung cấp chỉ dẫn chờ**, có thể là số giây hoặc HTTP-date; khi thời gian chờ vượt deadline, dừng thay vì bỏ qua chỉ dẫn.
- **Dừng sớm khi đã thành công**, khi lỗi terminal cần sửa request, khi operation không an toàn để gửi lại hoặc body không replayable.
- **`503`/`504`/timeout không tự cho phép retry `POST`.** Timeout sau commit có thể tạo unknown outcome; cần key do server hỗ trợ hoặc đối soát.
- **Circuit breaker và rate/concurrency limits** bảo vệ hệ thống khi nhiều request cùng lỗi; phối hợp retry nhiều tầng.
- **Dừng retry không đồng nghĩa nghiệp vụ thất bại.** Với thao tác ghi chưa rõ kết quả, giữ operation reference và chuyển sang tra cứu/đối soát.

Mỗi khi thiết kế retry, hãy trả lời đủ bốn câu hỏi: **“Có được lặp thao tác này không? Còn bao nhiêu lần gửi? Còn bao nhiêu thời gian thực tế? Điều kiện nào bắt buộc phải dừng ngay?”**. Một chính sách tốt không chỉ biết **khi nào thử lại**, mà còn phải biết **khi nào ngừng một cách an toàn**.
