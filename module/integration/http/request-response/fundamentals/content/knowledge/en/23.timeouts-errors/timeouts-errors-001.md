# Ngân sách thời gian của toàn bộ một yêu cầu

Một client gọi `GET /orders/42` và đặt **timeout 3 giây**. Sau 3 giây, client có thể chưa nhận được gì, dù server chỉ cần 400 ms để truy vấn cơ sở dữ liệu. Phần thời gian còn lại đã bị tiêu hao khi chờ connection pool, phân giải DNS, thiết lập TCP/TLS, gửi request, qua các proxy, xếp hàng ở server hoặc tải response body. Nếu client tự retry mà không tính thời gian đã trôi qua, một thao tác tưởng chừng có timeout 3 giây có thể kéo dài 10–15 giây.

Bài này thuộc chương **Thời gian và lỗi** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Mục tiêu là xây dựng **ngân sách thời gian (time budget)** cho *toàn bộ một yêu cầu* HTTP request–response: từ lúc ứng dụng bắt đầu thao tác cho tới khi hoàn tất nhận và xử lý kết quả cần thiết. Ta sẽ phân biệt deadline và từng loại timeout, phân bổ ngân sách qua DNS, kết nối, TLS, upload, chờ server, download, redirect và retry; đọc mã lỗi, truyền deadline qua nhiều dịch vụ và thực hành với Java, JavaScript và `curl`.

## 1. Ngân sách thời gian là gì?

**Ngân sách thời gian của một yêu cầu** là khoảng thời gian tối đa mà hệ thống cho phép một **thao tác logic** tiêu thụ trước khi kết luận không thể tiếp tục chờ theo chính sách.

Ví dụ ứng dụng đặt mục tiêu: từ khi người dùng bấm **Xem đơn hàng**, việc gọi API và nhận đủ dữ liệu để hiển thị không được vượt quá **3.000 ms**. Khi bắt đầu, ứng dụng có 3.000 ms; sau 1.200 ms, nó chỉ còn 1.800 ms — **không có một khoản 3.000 ms mới** dành cho từng bước tiếp theo.

Nên phân biệt ba phạm vi:

| Phạm vi | Ví dụ | Điều được đo |
|---|---|---|
| **Thao tác logic** | “Lấy đơn hàng và dữ liệu để hiển thị” | Bao gồm nhiều HTTP call/retry nếu ứng dụng quy định |
| **Một HTTP exchange/attempt** | Một lần gửi `GET /orders/42` | Bao gồm các bước của lần gọi đó theo chính sách client |
| **Một hop** | Gateway gọi service Orders | Chỉ phần việc ở hop này, không đồng nghĩa thời gian toàn thao tác |

Một request có thể đi qua nhiều hop. Cộng timeout 2 giây cho mỗi hop **không tạo** timeout 2 giây cho người dùng.

### Điểm bắt đầu và điểm kết thúc phải được định nghĩa

“Request đã xong” có thể có nhiều nghĩa:

- Đã gửi hết request body.
- Đã nhận **response headers** và status code.
- Đã nhận **byte đầu tiên** của response (*time to first byte*, TTFB).
- Đã nhận **toàn bộ response body**.
- Đã parse JSON, validate và cập nhật trạng thái ứng dụng.

Nếu giao diện cần JSON đầy đủ để sử dụng, việc nhận status `200 OK` chưa đủ: **body vẫn có thể đang truyền** hoặc bị cắt giữa chừng. Ngân sách **end-to-end** cần bao trùm tới điểm kết thúc mà nghiệp vụ thực sự quan tâm.

Với streaming không có điểm kết thúc cố định (SSE, stream sự kiện, tải liên tục), phải tách **ngân sách thiết lập/nhận dữ liệu đầu tiên** với chính sách **idle timeout, heartbeat và tuổi thọ stream**. Không áp dụng máy móc một deadline “đọc hết body” cho luồng được thiết kế không bao giờ kết thúc.

## 2. Thời gian đi đâu trong hành trình HTTP?

Một request đến server và trở về có thể trải qua các công đoạn:

```mermaid
flowchart TD
    A["Client bắt đầu thao tác"] --> B["Chờ slot/connection pool"]
    B --> C["DNS lookup nếu cần"]
    C --> D["Thiết lập TCP hoặc QUIC"]
    D --> E["TLS handshake khi dùng HTTPS"]
    E --> F["Gửi request headers và body"]
    F --> G["Proxy/gateway, hàng đợi và routing"]
    G --> H["Server xử lý, gọi DB/dịch vụ khác"]
    H --> I["Response headers/first byte"]
    I --> J["Tải toàn bộ response body"]
    J --> K["Decode/decompress/parse/validate"]
    K --> L["Ứng dụng nhận kết quả"]
```

Sơ đồ là một **mô hình logic** để kiểm tra các nguồn trễ, **không** khẳng định tất cả giai đoạn luôn nối tiếp hoàn toàn: HTTP/2 multiplexing, kết nối tái sử dụng, upload streaming và xử lý song song có thể làm các khoảng thời gian chồng nhau.

| Giai đoạn | Khi nào xuất hiện? | Vì sao có thể chậm? |
|---|---|---|
| Chờ pool | Dùng HTTP client có giới hạn kết nối/stream | Hết slot, request khác chiếm kết nối |
| DNS | Cần phân giải hostname | Cache miss, resolver chậm hoặc lỗi |
| Kết nối TCP/QUIC | Cần kết nối mới | Packet loss, route/RTT, server không phản hồi |
| TLS | HTTPS/kết nối bảo mật mới | Handshake, xác minh chứng chỉ, mạng chậm |
| Gửi request | Nhất là POST/upload lớn | Băng thông thấp, server đọc chậm, backpressure |
| Proxy/gateway | Hệ thống qua nhiều tầng | Queue, cân bằng tải, policy, retry ở proxy |
| Xử lý server | API, DB hoặc downstream | Lock, truy vấn, saturation, fan-out |
| Chờ first byte | Sau khi gửi xong hoặc trong lúc gửi | Server/transport chưa tạo phản hồi |
| Tải response | File/JSON lớn hoặc mạng kém | Byte truyền chậm, stream ngắt |
| Parse/validate | Sau hoặc đồng thời với download | JSON/XML lớn, giải nén và kiểm tra lược đồ |

**Không nên suy từ “server xử lý 400 ms” rằng client chỉ cần timeout 400 ms.** Metric ứng dụng server thường không bao gồm DNS, thời gian chờ pool hoặc thời gian tải response phía client.

## 3. Ví dụ tính ngân sách 3.000 ms

Giả sử một request không có retry và các giai đoạn trong ví dụ được đo tuần tự:

| Công đoạn | Thời gian đã dùng | Ngân sách còn |
|---|---:|---:|
| Bắt đầu | 0 ms | 3.000 ms |
| Chờ pool | 120 ms | 2.880 ms |
| DNS | 80 ms | 2.800 ms |
| TCP + TLS | 200 ms | 2.600 ms |
| Gửi request | 50 ms | 2.550 ms |
| Gateway và chờ server | 250 ms | 2.300 ms |
| Xử lý ứng dụng/DB | 1.200 ms | 1.100 ms |
| Chờ và nhận response headers | 100 ms | 1.000 ms |
| Đọc response body | 300 ms | 700 ms |
| Giải mã/parse/validation | 100 ms | **600 ms** |

Tổng ví dụ = **2.400 ms**, còn **600 ms**. Bảng minh họa ý tưởng “ngân sách giảm dần”, không phải công thức cộng trực tiếp mọi metric thực tế: nhiều metric đo **khoảng bao nhau**. Ví dụ TTFB đã có thể bao gồm phần lớn thời gian server xử lý, nên nếu lấy TTFB cộng với server processing sẽ **đếm hai lần**.

Công thức đúng cho một deadline đơn giản:

```text
totalBudget = 3_000 ms
elapsed = currentMonotonicTime - operationStart
remaining = totalBudget - elapsed

if remaining <= 0:
    dừng chờ/bắt đầu thao tác tiếp theo
else:
    chỉ cấp timeout cho công việc kế tiếp <= remaining
```

Ở một timeline không chồng lắp, các đoạn thời gian có thể cộng lại để kiểm tra tổng. Ở hệ thống thật, đo **thời gian trôi qua từ đầu đến cuối** làm nguồn sự thật, rồi dùng metric từng giai đoạn để phân tích nguyên nhân.

### Dành chỗ cho xử lý cuối

Nếu phần còn lại là 150 ms mà còn phải tải body và parse JSON, **không nên** khởi động thêm retry với timeout 150 ms rồi không còn thời gian trả kết quả cho người dùng. Có thể dự trữ một khoản *safety margin* (ví dụ 100–200 ms tùy yêu cầu) cho mã hóa response, network, parse và cleanup; đây là **chính sách hệ thống**, không phải hằng số của HTTP.

## 4. Timeout theo giai đoạn không đồng nghĩa deadline toàn yêu cầu

Các HTTP client, web server và proxy thường có nhiều timeout:

| Cấu hình/khái niệm | Phạm vi điển hình | Không nên hiểu nhầm thành |
|---|---|---|
| **Pool acquisition timeout** | Chờ lấy kết nối/slot từ pool | Độ dài toàn HTTP request |
| **DNS lookup timeout** | Giới hạn thao tác DNS theo resolver/client | Thời gian hoàn tất request |
| **Connect timeout** | Thiết lập kết nối mới | Timeout đọc body hoặc xử lý server |
| **TLS handshake timeout** | Thực hiện bắt tay TLS | Thời gian đọc JSON sau đó |
| **Write/upload timeout** | Gửi request body | Thời gian server tạo kết quả |
| **Response/header timeout** | Chờ response/headers/first byte theo API | Thời gian tải toàn bộ body |
| **Read/idle timeout** | Giới hạn khoảng chờ dữ liệu trên stream | Tổng thời gian stream |
| **Per-attempt request timeout** | Một lần gọi HTTP theo semantics thư viện | Deadline chung qua nhiều retry |
| **Operation deadline** | Từ bắt đầu tới hết toàn thao tác logic | Một timeout riêng lẻ của kết nối |

Tên và semantics **thay đổi theo thư viện**, nhất là “read timeout” và “request timeout”. Có client đo thời gian chờ giữa hai lần đọc byte; có client đo tới khi nhận response headers; có client bao gồm quá trình nhận body khi handler đọc hết. **Đọc tài liệu API của thư viện đang dùng**, không suy từ tên setting.

### Ví dụ về timeout trông có vẻ hợp lý nhưng sai

```text
connect timeout       = 2 s
read timeout          = 3 s (được reset sau mỗi lần đọc)
retry tối đa          = 3 lần
backoff               = 0.5 s, 1 s
deadline toàn thao tác= KHÔNG CÓ
```

Nếu mỗi lần thử kéo dài gần 3 giây và client retry ba lần, thời gian có thể lớn hơn nhiều **3 giây**; nếu server liên tục gửi một ít dữ liệu trước mỗi idle timeout, một stream còn có thể kéo dài rất lâu mà không vi phạm “read idle timeout”.

**Giải pháp:** thiết lập **deadline chung** rồi coi timeout theo giai đoạn là các **hạn mức cục bộ** nằm bên trong deadline ấy.

## 5. Deadline khác timeout như thế nào?

**Timeout** thường mô tả một **khoảng thời gian tối đa**, ví dụ “chờ connect không quá 500 ms”.

**Deadline** là một **mốc kết thúc** cho thao tác, ví dụ “toàn tác vụ phải xong trước mốc được xác định từ lúc bắt đầu + 3 giây”.

Tại mốc bắt đầu:

```text
start     = t0
budget    = 3_000 ms
deadline  = t0 + 3_000 ms
```

Sau khi chờ pool 400 ms và gọi downstream 900 ms, ngân sách còn khoảng 1.700 ms. Nếu ta lại đặt timeout 3.000 ms cho lần gọi tiếp theo, tổng thời gian **có thể vượt deadline**.

### Đo thời gian bằng đồng hồ đơn điệu

Trong **một tiến trình**, đo khoảng thời gian trôi qua bằng clock **monotonic** như `System.nanoTime()` (Java) hoặc `performance.now()` (JavaScript), thay vì lấy `System.currentTimeMillis()` rồi giả định đồng hồ hệ thống không bao giờ điều chỉnh.

```java
long startedNanos = System.nanoTime();
long elapsedNanos = System.nanoTime() - startedNanos;
long remainingNanos =
    java.time.Duration.ofSeconds(3).toNanos() - elapsedNanos;
```

`System.nanoTime()` thích hợp để tính **elapsed time trong cùng tiến trình**, không phải timestamp UTC để gửi cho server khác. Các counter monotonic giữa máy khác nhau **không có chung mốc**.

Khi cần chia sẻ deadline giữa các service, thường phải chọn một hợp đồng rõ ràng: gửi **remaining timeout** tương đối hoặc gửi **absolute timestamp có timezone/clock-skew policy**. Cả hai đều có đánh đổi; xem phần truyền deadline giữa các service.

## 6. Định nghĩa ngân sách theo thao tác, không chỉ theo URL

Một màn hình “Chi tiết đơn hàng” có thể cần:

```text
loadOrderPage()
  ├── GET /orders/42
  ├── GET /customers/C101
  └── GET /shipping/O-42
```

Nếu ba request được gọi **tuần tự**, đặt 3 giây cho **mỗi request** có thể làm trang mất gần 9 giây (chưa kể parse/render). Nếu chúng chạy **song song**, thời gian tổng có thể phụ thuộc request chậm nhất, nhưng vẫn phải tính chi phí tổng và giới hạn tài nguyên.

Thiết kế phù hợp:

```text
loadOrderPage budget = 3 s
  ├── call A: timeout <= remaining
  ├── call B: timeout <= remaining
  └── call C: timeout <= remaining
all calls share one operation deadline
```

**Parallel requests không có nghĩa mỗi request được phép dùng toàn 3 giây rồi sau đó còn thêm thời gian parse và render.** Deadline toàn thao tác vẫn áp dụng cho điểm hoàn thành nghiệp vụ đã định nghĩa.

### Ngân sách theo SLO hay cấu hình tùy hứng?

Nên lấy kỳ vọng từ nhu cầu người dùng và SLO của dịch vụ:

- UI cần phản hồi nhanh để tránh treo thao tác.
- Payment không nên timeout ngắn tới mức luôn bỏ lỡ response hợp lệ, nhưng cũng không được chờ vô hạn.
- Report xuất file lớn có thể chọn mô hình job bất đồng bộ và polling thay vì giữ một HTTP request rất dài.

Một **latency SLO** như “99% request thành công dưới 1 giây” là mục tiêu đo lường, **không tự động là timeout 1 giây**. Timeout là quyết định cắt chờ; đặt quá thấp có thể gây timeout hàng loạt dù server đang hoạt động bình thường. Đặt quá cao có thể làm cạn tài nguyên và xấu trải nghiệm.

## 7. Ngân sách ở từng hop: client, gateway, backend, database

Giả sử:

```text
Browser ──> API Gateway ──> Orders service ──> Inventory service
       3 s           ?                  ?
```

Nếu browser chỉ chờ 3 giây mà gateway lại sẵn sàng đợi Orders 10 giây, hệ thống có thể tiếp tục tiêu thụ tài nguyên lâu sau khi người dùng đã ngừng chờ.

Ngược lại, nếu Orders gọi Inventory với timeout 3 giây **dù chỉ còn 500 ms** trong deadline chung, request không có cơ hội hoàn thành kịp.

Một cách phân bổ:

```text
Ngân sách phía client ban đầu:       3_000 ms
Đã dùng trước khi vào gateway:         400 ms
Thời gian còn tại gateway:           2_600 ms
Gateway dành margin để ghi response:   200 ms
Hạn mức gọi Orders:                  2_400 ms
Orders đã dùng queue/validation:       500 ms
Hạn mức Inventory (còn margin):      <= 1_900 ms, trừ phần dự phòng khác
```

Các số chỉ để minh họa; **ngân sách downstream phải được thu hẹp theo thời gian còn lại**, không tự đặt lại timeout lớn ở mỗi hop. Thời gian vận chuyển giữa hai service cũng tiêu hao ngân sách.

### Truyền deadline qua header

HTTP chung không có một header deadline **bắt buộc, phổ quát** mà mọi server tự áp dụng. Nội bộ có thể tự quy định, ví dụ:

```http
X-Request-Timeout-Ms: 1700
```

Đây là **header tùy biến chỉ minh họa**: nó báo số mili giây còn lại theo hợp đồng nội bộ. Không được giả định thư viện hoặc proxy sẽ tự thực thi header ấy.

Quy tắc có thể áp dụng ở từng service:

```text
incomingRemaining = timeout còn lại do caller đáng tin báo
localMax          = giới hạn của service cho thao tác này
effectiveBudget   = min(incomingRemaining, localMax)

elapsedHere       = thời gian đã tiêu hao ở service
downstreamBudget  = effectiveBudget - elapsedHere - safetyMargin
```

Nếu `downstreamBudget <= 0`, không nên khởi động một công việc downstream mới chỉ để chờ thất bại.

**Bảo mật:** không tin vô điều kiện header deadline do người dùng Internet tự khai báo. Gateway cần xác thực/giới hạn hoặc tự gán ngân sách; service nội bộ phải áp dụng **localMax** và giới hạn tài nguyên bất kể giá trị client gửi.

### Relative timeout và absolute deadline

- **Remaining timeout tương đối** (ví dụ 1.700 ms) không phụ thuộc đồng hồ UTC giữa máy, nhưng **thời gian truyền và xếp hàng** trên hop kế tiếp cũng tiêu hao budget. Bên nhận cần tính lại dựa trên thời điểm nhận và chính sách phù hợp.
- **Deadline tuyệt đối** (ví dụ một timestamp RFC 3339) có thể giúp nhiều hop cùng xem mốc hết hạn, nhưng phụ thuộc **độ lệch đồng hồ** và format được thống nhất. Mỗi hop vẫn cần dùng đồng hồ monotonic để đo khoảng thời gian cục bộ.

Các công nghệ RPC như gRPC có cơ chế deadline/timeout riêng; không tự coi những quy tắc đó là header tiêu chuẩn cho mọi HTTP REST API.

## 8. Timeout và cancellation không bảo đảm server dừng làm việc

Giả sử client gửi:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"P-42","quantity":2}
```

Server tạo đơn thành công, **sau đó** kết nối đứt trước khi response tới client. Client thấy timeout, nhưng đơn đã được tạo.

Đây là **trạng thái không chắc chắn** (*ambiguous outcome*): timeout chỉ cho biết **client không nhận được kết quả đúng hạn**, không chứng minh thao tác ở server thất bại.

Tương tự, khi client hủy request:

- HTTP client có thể đóng kết nối hoặc hủy một stream.
- Gateway/backend có thể nhận tín hiệu ngắt, nhưng không phải mọi thư viện và tác vụ đều dừng tức thì.
- Giao dịch DB hoặc công việc bất đồng bộ có thể đã hoàn tất.
- Tác dụng phụ đã commit **không bị rollback tự động** chỉ vì client ngừng chờ.

Vì vậy cancellation phải được truyền **best effort** tới các việc còn có thể dừng, và logic nghiệp vụ phải chuẩn bị cho khả năng công việc đã xảy ra.

### Retry POST có thể tạo kết quả trùng

Sau timeout, gửi lại `POST /orders` cùng body có thể tạo **hai đơn** nếu API không có bảo vệ chống trùng. Với thao tác cần “thực hiện một lần”, API có thể hỗ trợ **idempotency key** hoặc mô hình đặt tài nguyên bằng `PUT` với identifier ổn định, cùng quy tắc server kiểm tra trùng.

Một idempotency key **không phải thành phần bắt buộc của mọi API**: phải được endpoint công bố và thực thi đúng, đặc biệt trước các trường hợp request đầu đã commit nhưng response mất. Không tự thêm header tùy ý rồi cho rằng server sẽ chống lặp.

## 9. Retry, exponential backoff và ngân sách chung

Retry có ích với lỗi tạm thời, nhưng **mỗi lần retry cũng tiêu hao thời gian**. Cần phân biệt:

- **Retry policy:** khi nào được retry, tối đa mấy lần, điều kiện nào hợp lệ.
- **Per-attempt timeout:** tối đa bao lâu cho một lần thử.
- **Backoff/jitter:** chờ bao lâu giữa các lần thử để tránh cùng lúc dồn tải.
- **Overall deadline:** khi nào toàn thao tác phải kết thúc.

Ví dụ một ngân sách **3.000 ms**, minh họa hai attempt:

```text
t =    0 ms: bắt đầu GET /orders/42
t =  900 ms: attempt 1 kết thúc do lỗi tạm
t = 1100 ms: đã backoff 200 ms
t = 1100 ms: bắt đầu attempt 2, remaining 1900 ms
t = 2400 ms: attempt 2 thành công, tải và parse xong
t = 3000 ms: deadline, không được vượt
```

Nếu attempt 1 tiêu hết 2.900 ms, còn 100 ms thì **không nhất thiết nên retry**. Có thể đã không đủ thời gian cho connect, xử lý và đọc body; lúc đó nên trả kết quả lỗi rõ ràng.

### Quy tắc kiểm tra trước mỗi retry

```text
remaining = budget - elapsed
if remaining <= reserveForCompletion:
    không retry

attemptTimeout = min(perAttemptCap, remaining - reserveForCompletion)

if backoffRequired:
    if backoff >= remaining - reserveForCompletion:
        không retry
    else:
        chờ backoff với jitter trong ngân sách
```

Không đặt **mỗi** attempt timeout 3 giây khi toàn thao tác chỉ có 3 giây. Backoff cũng phải nằm trong deadline, không được cộng thêm ngoài ngân sách.

### Khi nào retry?

| Tình huống | Có thể retry? | Cảnh báo |
|---|---|---|
| `GET` idempotent gặp lỗi mạng tạm | Có thể theo chính sách | Còn budget? Còn retry quota? |
| `503 Service Unavailable` | Có thể khi điều kiện phù hợp | Không gây thêm tải lên dịch vụ đang quá tải |
| `429 Too Many Requests` | Chỉ khi chính sách/rate limit cho phép | Đọc `Retry-After`, không retry tức thì theo mặc định |
| `504 Gateway Timeout` | Có thể trong một số GET/read | Downstream có thể vẫn đang xử lý |
| `400` sai cú pháp | Thường không | Gửi lại cùng body không khắc phục được |
| `401`/`403` | Không tự retry vô hạn | Cần xử lý xác thực/quyền |
| `POST` tạo tài nguyên | Không tự động retry mù | Ambiguous outcome, cần idempotency semantics |

`Retry-After` có thể xuất hiện với một số status như `429` hoặc `503` và có thể là số giây hoặc HTTP-date. Nếu thời gian đề nghị **lớn hơn budget còn lại**, không chờ vượt deadline; trả thông tin để lớp gọi quyết định khi nào khởi động **một thao tác mới**.

### Jitter và retry storm

Nếu 1.000 client cùng bị timeout và cùng retry đúng sau 100 ms, server có thể bị dồn tải lần hai. **Exponential backoff có jitter** giúp phân tán thời điểm retry, nhưng không thay thế rate limiting, retry quota, circuit breaker và ngân sách chung.

## 10. Redirect cũng tiêu hao thời gian

HTTP client có thể theo `Location` khi server trả các mã chuyển hướng như `301`, `302`, `303`, `307` hoặc `308`.

Ví dụ:

```http
GET /reports/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server trả:

```http
HTTP/1.1 302 Found
Location: https://files.example.test/report/42
```

Client phải gọi thêm host `files.example.test`. Có thể phát sinh **DNS mới, kết nối mới, TLS mới và tải body mới**. Nếu reset timeout 3 giây cho mỗi redirect, một chuỗi 5 redirect có thể vượt thời gian tổng mà người dùng mong đợi.

Cách xử lý:

- Tính redirect vào **cùng một deadline** của thao tác.
- Giới hạn số lần redirect để tránh loop.
- Kiểm soát việc chuyển host, chuyển từ HTTPS sang HTTP, cookie và credential.
- Tôn trọng thay đổi method theo từng status; đặc biệt `307`/`308` giữ method khi client tự động redirect.
- Không tự retry request upload khi body không thể phát lại hoặc thao tác có tác dụng phụ chưa rõ kết quả.

**Redirect thành công về mặt HTTP không bảo đảm response cuối có media type mong muốn.** Một API có thể redirect sang trang đăng nhập HTML; client cần xem status cuối, URL cuối, `Content-Type` và body thực tế trước khi deserialize JSON.

## 11. Java 11+: chia sẻ một deadline giữa các lần gọi HTTP

Java `HttpClient` cung cấp một số khả năng hữu ích:

- `HttpClient.Builder.connectTimeout(Duration)` giới hạn giai đoạn **thiết lập kết nối mới** theo semantics JDK; nó không phải total timeout của mọi request. Với kết nối đã tái sử dụng, thường không có một lần connect mới để giới hạn.
- `HttpRequest.Builder.timeout(Duration)` thiết lập timeout của **request hiện tại** theo semantics Java HTTP Client. Nó **không tự biết** rằng ứng dụng đã dùng bao nhiêu thời gian ở những attempt trước, trong backoff hoặc trong bước xử lý business.
- `HttpTimeoutException` báo timeout theo hành vi Java HTTP Client. `HttpConnectTimeoutException` là một loại cụ thể hơn của `HttpTimeoutException` cho lỗi connect timeout.
- `HttpClient.Redirect.NEVER` giúp ví dụ kiểm soát được redirect; nếu ứng dụng bật theo redirect, cần tính cả chuỗi chuyển hướng vào ngân sách.

Ví dụ tự chứa Java 11+ dưới đây giới hạn **toàn thao tác GET** vào khoảng 3 giây, cho phép tối đa hai attempt và một backoff ngắn. Các số là cấu hình minh họa, không phải khuyến nghị chung cho mọi API:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;

public class OverallRequestDeadline {
    private static final Duration TOTAL = Duration.ofSeconds(3);
    private static final Duration FINISH_MARGIN =
        Duration.ofMillis(200);

    static Duration timeLeft(long startedNanos)
            throws HttpTimeoutException {
        long elapsed = System.nanoTime() - startedNanos;
        long usable = TOTAL.toNanos()
            - elapsed - FINISH_MARGIN.toNanos();

        if (usable <= 0) {
            throw new HttpTimeoutException(
                "Operation deadline reached"
            );
        }
        return Duration.ofNanos(usable);
    }

    static void shortBackoff(long startedNanos)
            throws Exception {
        // Không bắt đầu retry nếu thời gian còn quá ít.
        if (timeLeft(startedNanos).compareTo(
                Duration.ofMillis(150)) <= 0) {
            throw new HttpTimeoutException(
                "Not enough budget for another attempt"
            );
        }
        Thread.sleep(100);
    }

    public static void main(String[] args) throws Exception {
        long started = System.nanoTime();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI uri = URI.create(
            "https://api.example.test/orders/42"
        );

        // Chỉ minh họa retry có giới hạn cho GET.
        for (int attempt = 1; attempt <= 2; attempt++) {
            Duration attemptBudget = timeLeft(started);

            HttpRequest request = HttpRequest.newBuilder()
                .uri(uri)
                .header("Accept", "application/json")
                .timeout(attemptBudget)
                .GET()
                .build();

            HttpResponse<byte[]> response;
            try {
                // ofByteArray nhận body vào bộ nhớ: chỉ dùng khi nhỏ.
                response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofByteArray()
                );
            } catch (HttpTimeoutException timeout) {
                if (attempt == 2) {
                    throw timeout;
                }
                shortBackoff(started);
                continue;
            }

            if (response.statusCode() == 503 && attempt == 1) {
                shortBackoff(started);
                continue;
            }

            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected HTTP status: " +
                    response.statusCode()
                );
            }

            if (System.nanoTime() - started >
                    TOTAL.toNanos()) {
                throw new HttpTimeoutException(
                    "Operation completed after deadline"
                );
            }

            System.out.println(
                "Received " + response.body().length +
                " bytes in attempt " + attempt
            );
            return;
        }
    }
}
```

**Điểm chính:** trước **mỗi attempt**, code tính lại `timeLeft(started)` từ **một mốc bắt đầu duy nhất**, nên attempt sau không được tự cấp lại 3 giây. Backoff nằm trong ngân sách; code dành 200 ms dự phòng cho công việc còn lại.

Các giới hạn của ví dụ:

1. `api.example.test` là tên giả định, không phải dịch vụ thật. Cần thay bằng endpoint mà bạn có quyền truy cập khi chạy.
2. **Chỉ retry GET** trong một tình huống minh họa. Retry HTTP status `503` hay timeout thật phải xét thêm chính sách endpoint, `Retry-After`, quota và tác động lên tải hệ thống.
3. `BodyHandlers.ofByteArray()` có thể nạp toàn bộ response vào RAM. API production cần giới hạn kích thước hoặc streaming nếu body lớn.
4. Java `HttpRequest.timeout` **không tự giới hạn** thời gian parse JSON, hiển thị, gọi DB hay retry ở tầng nghiệp vụ. Code mới đo tới khi nhận `byte[]` và kiểm tra elapsed; nếu cần timeout nghiêm ngặt cả việc parse, phải triển khai cơ chế kiểm soát/cancel phù hợp cho từng bước.
5. Hành vi timeout khi body được đọc bằng `BodyHandlers.ofInputStream()` khác với khi body được nhận hết trước khi `send()` trả về: **không mặc định** timeout của request sẽ thay thế deadline cho phần đọc stream mà ứng dụng thực hiện sau đó.
6. `Thread.sleep` và scheduler không cung cấp đảm bảo thời gian thực tuyệt đối. Deadline là chính sách **best effort trong hệ điều hành và runtime thông thường**, không phải bảo đảm real-time.
7. Nếu thread bị ngắt, `HttpClient.send` có thể ném `InterruptedException`; code không nuốt interrupt rồi tự retry vô hạn.

### Nếu timeout xảy ra sau khi gửi POST?

Không dùng lại logic retry GET để tự retry `POST /payments` hay `POST /orders`. Client có thể không nhận response nhưng server đã commit. Cần endpoint công bố **idempotency semantics**, cơ chế tra cứu trạng thái giao dịch hoặc quy trình đối soát trước khi gửi thêm tác dụng phụ.

## 12. JavaScript: ngân sách gồm cả tải body

Trong trình duyệt, `fetch()` trả về `Response` khi nhận được response theo semantics Fetch, trong khi **body có thể chưa được đọc hết**. Bởi vậy:

```javascript
const response = await fetch("/api/orders/42");
// Chưa chắc đã tải, giải mã và parse xong toàn bộ JSON.
const data = await response.json();
```

Nếu chỉ đo đến khi `fetch()` resolve, metric sẽ bỏ lỡ thời gian tải body và parse JSON.

Với môi trường hỗ trợ `AbortSignal.timeout()`, có thể dùng **một signal** cho request và quá trình đọc body:

```javascript
async function getOrder(timeoutMs = 3000) {
  const signal = AbortSignal.timeout(timeoutMs);

  const response = await fetch("/api/orders/42", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase()
      .startsWith("application/json")) {
    throw new Error("Unexpected Content-Type: " + contentType);
  }

  // Việc đọc body cũng dùng cùng signal của response/fetch.
  return await response.json();
}
```

`AbortSignal.timeout` giúp hủy fetch/việc đọc body được liên kết với signal theo khả năng của runtime. **Nó không ngắt một phép tính JavaScript đồng bộ đang chạy** và không thể thu hồi tác dụng phụ đã xảy ra ở server. Môi trường cũ có thể không hỗ trợ API này; khi đó dùng `AbortController` và cơ chế timeout thích hợp, dọn timer trong `finally`.

### Deadline qua nhiều request, không reset per call

Nếu một thao tác cần hai request nối tiếp, đừng gọi `AbortSignal.timeout(3000)` **hai lần** rồi coi là cùng ngân sách 3 giây. Có thể tạo một signal chung để dùng cho cả hai:

```javascript
async function loadPageData() {
  const signal = AbortSignal.timeout(3000);

  const orderResponse = await fetch("/api/orders/42", {
    signal
  });
  if (!orderResponse.ok) {
    throw new Error("Order HTTP " + orderResponse.status);
  }
  const order = await orderResponse.json();

  const customerResponse = await fetch(
    "/api/customers/" + encodeURIComponent(order.customerId),
    { signal }
  );
  if (!customerResponse.ok) {
    throw new Error(
      "Customer HTTP " + customerResponse.status
    );
  }
  const customer = await customerResponse.json();

  return { order, customer };
}
```

Cả hai HTTP request và quá trình đọc body dùng **một signal được tạo lúc bắt đầu**. Tuy nhiên, việc parse/transform rất nặng hoặc render UI sau khi promise resolve cũng cần được tính trong **thời gian của toàn thao tác** nếu đó là điểm kết thúc người dùng quan tâm.

Một abort do timeout không phải HTTP status `408` hay `504`: trình duyệt có thể ném exception và **không có response hợp lệ** để đọc status. Ngược lại, một `504 Gateway Timeout` là **HTTP response thực tế** do gateway gửi tới client.

## 13. Dùng `curl` đo latency và giới hạn thời gian

Lệnh ví dụ với Bash:

```bash
curl -sS -o /dev/null \
  --connect-timeout 0.5 \
  --max-time 3 \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/orders/42'
```

Ý nghĩa:

- `--connect-timeout 0.5` đặt giới hạn phần thiết lập kết nối theo semantics của curl (có thể bao gồm DNS và handshake trong ngữ cảnh áp dụng).
- `--max-time 3` giới hạn thời gian **một transfer**; cách hoạt động khi sử dụng retry cần xem riêng.
- `%{time_namelookup}`, `%{time_connect}`, `%{time_appconnect}`, `%{time_starttransfer}` và `%{time_total}` là các mốc thời gian đo từ đầu transfer tới giai đoạn tương ứng.
- `-o /dev/null` không in body ra terminal trong Bash/POSIX; trên Windows có thể dùng đích tương đương phù hợp (ví dụ `NUL`).
- `-sS` ẩn tiến trình nhưng vẫn hiển thị lỗi; output status cần bổ sung `%{http_code}` nếu muốn log mã HTTP.

**Đừng cộng các trường `time_*` của curl trực tiếp.** Chúng là **thời điểm tích lũy từ đầu** chứ không phải từng đoạn độc lập. Ví dụ chênh lệch giữa `time_appconnect` và `time_connect` có thể gợi ý thêm thời gian TLS của một kết nối điển hình; với connection reuse, proxy hoặc QUIC cần diễn giải theo thực tế.

### Quan sát redirect

```bash
curl -sS -L \
  --max-redirs 3 \
  --connect-timeout 0.5 \
  --max-time 3 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} total=%{time_total}s code=%{http_code}\n' \
  'https://api.example.test/reports/42'
```

`-L` theo redirect và `--max-redirs` giới hạn số lần. Khi theo redirect, có thể xuất hiện DNS/TLS mới. Với thao tác cần ngân sách nghiêm ngặt, đo toàn hành trình của công cụ, không chỉ thời gian server cuối cùng.

### Cẩn thận với `--retry`

```bash
curl --retry 2 --max-time 3 \
  'https://api.example.test/orders/42'
```

Không được suy từ lệnh này rằng **cả chuỗi retry chắc chắn kết thúc trong 3 giây**. `--max-time` giới hạn một transfer theo semantics của curl; retry có thêm attempt/backoff. Curl cũng có `--retry-max-time` để giới hạn thời gian của cơ chế retry, nhưng tài liệu của tùy chọn này không hứa **ngắt một attempt đang chạy ngay khi tổng retry time vừa hết**. Nếu cần hard-ish deadline từ đầu tới cuối chuỗi logic, hãy có **outer deadline** ở ứng dụng/runner và xử lý hủy an toàn.

## 14. Phối hợp deadline ở client, gateway và backend

Một chuỗi timeout không được thiết kế có thể làm mất thông tin lỗi:

```text
Browser timeout:           2.0 s
Gateway upstream timeout:  5.0 s
Orders service timeout:   10.0 s
Database query timeout:   30.0 s
```

Nếu browser hủy sau 2 giây nhưng backend vẫn chạy 30 giây, CPU/DB vẫn bị giữ. Ngoài chi phí, response của backend có thể không còn người nhận.

Một hướng phối hợp minh họa:

```text
Browser operation budget:    3.0 s
Gateway còn tại thời điểm nhận: ~2.8 s
Gateway dành margin:         0.2 s
Orders được cấp:            <=2.6 s
Orders kiểm tra thời gian đã dùng và cấp budget nhỏ hơn cho DB
DB có statement/query timeout riêng và cơ chế cancel khi có thể
```

Các giới hạn phải phù hợp topology, SLO và khả năng hủy việc thực tế. **Không có quy tắc cố định** rằng mọi backend timeout phải bằng client timeout trừ đi đúng 200 ms; margin phải tính network, serialization, queuing và tính không chính xác của timer.

### Timeout dài hơn chưa chắc giúp request thành công

Tăng timeout client từ 3 lên 30 giây có thể che giấu:

- Pool thiếu kết nối.
- Server đang quá tải hoặc queue dài.
- Truy vấn chậm gây lock.
- Proxy retry nhiều lần mà caller không biết.
- Network có mất gói/tắc nghẽn.
- Response body quá lớn so với nghiệp vụ.

Trước khi tăng timeout, xem **latency histogram, queue length, trạng thái connection pool và trace từng hop**. Nếu vấn đề là request dài do công việc thực sự cần nhiều phút, cân nhắc thiết kế **`202 Accepted` + job status/polling** thay vì giữ HTTP request đồng bộ rất lâu.

### Truyền cancellation là best effort

Gateway có thể hủy downstream call khi client disconnect; service có thể hủy DB query hoặc dừng việc chưa bắt đầu. Nhưng không phải mọi tác vụ đều có khả năng hủy tức thì. Cần cleanup tài nguyên, kiểm tra commit state và nhất quán dữ liệu thay vì coi timeout như rollback tự động.

## 15. Mã lỗi HTTP và timeout tại client: không đánh đồng

| Tình huống | Tín hiệu thường gặp | Ý nghĩa |
|---|---|---|
| Client hết deadline trước khi nhận response | Exception/abort/error cục bộ | Không nhất thiết có HTTP status |
| Server chờ nhận request đầy đủ quá lâu | `408 Request Timeout` | Server không nhận hoàn chỉnh request trong thời gian sẵn sàng chờ |
| Gateway chờ upstream nhưng không nhận phản hồi đúng hạn | `504 Gateway Timeout` | Gateway/proxy phản hồi lỗi timeout upstream |
| Gateway nhận response không hợp lệ từ upstream | `502 Bad Gateway` | Không phải định nghĩa riêng cho timeout |
| Server tạm không phục vụ được | `503 Service Unavailable` | Có thể quá tải/bảo trì, không tự đồng nghĩa timeout |
| Rate limit bị vượt | `429 Too Many Requests` | Có thể có `Retry-After` |
| Server trả response bình thường nhưng client đọc body bị cắt | Lỗi I/O/stream hoặc mismatch framing | Status đã nhận không chứng minh body hoàn chỉnh |
| Reverse proxy ghi “499” | Mã log không chuẩn của một số proxy | Thường báo client đóng kết nối; **không phải HTTP status chuẩn** |

### `408 Request Timeout`

Ví dụ server chưa nhận đủ request header/body đúng hạn và có thể trả:

```http
HTTP/1.1 408 Request Timeout
Content-Length: 0
Connection: close
```

`408` liên quan tới **thời gian server chờ request được hoàn tất**, không phải mã mặc định cho mọi “Java HTTP client timed out”. Có thể xảy ra trường hợp client timeout cục bộ và **không nhận bất kỳ HTTP response nào**.

### `504 Gateway Timeout`

Gateway gọi backend và chờ quá timeout của chính nó:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Gateway Timeout",
  "status": 504,
  "detail": "Upstream did not respond in time."
}
```

Body lỗi này là ví dụ theo cách dùng `application/problem+json`. Không phải mọi `504` đều có body JSON: proxy có thể trả HTML hoặc text. Client phải kiểm tra **status và `Content-Type` của response thực tế**.

`504` cũng không chứng minh backend chưa commit. Nếu phía backend xử lý xong sau khi gateway bỏ chờ, caller vẫn có thể phải kiểm tra idempotency hoặc trạng thái nghiệp vụ.

### Phân biệt lỗi HTTP và lỗi truyền tải

`HTTP status` là một phần của **HTTP response đã nhận**. DNS fail, TLS handshake fail, connect timeout, socket reset hoặc abort trước response thường **không tạo ra một status HTTP đáng tin để đọc**. Khi log, hãy giữ loại lỗi gốc thay vì gán tất cả thành `500` hoặc `504` từ phía client.

## 16. Đo và truy vết budget: phải quan sát đúng mốc

Khi request chậm, chỉ một con số `duration=2900ms` chưa đủ. Một trace có thể gồm:

```text
operation=loadOrder      2_850 ms
  client.pool_wait         180 ms
  client.dns                60 ms
  client.connect_tls       170 ms
  gateway.queue            220 ms
  orders.handler         1_450 ms
    inventory.rpc         700 ms (nằm trong handler)
    database.query        500 ms (nằm trong handler)
  client.body_read         310 ms
  client.decode_validate  110 ms
```

**Span lồng nhau không được cộng như các khoảng độc lập**: `inventory.rpc` và `database.query` có thể nằm bên trong thời gian `orders.handler`. Hãy dùng waterfall trace để phân tích đường găng (*critical path*) và độ trễ của phần nối tiếp, không cộng tất cả thời gian span.

Nên theo dõi:

- **End-to-end elapsed** từ lúc bắt đầu thao tác tới lúc nhận được kết quả dùng được.
- **Remaining budget** tại từng hop quan trọng.
- **Attempt index**, số retry, backoff và số redirect.
- **DNS/connect/TLS/TTFB/body download** nếu client/proxy đo được.
- **Queue, worker pool, DB/query wait** ở server.
- **Status code**, exception type, nguyên nhân timeout và thông tin client-cancel.
- **Kích thước request/response** và ảnh hưởng của `Content-Encoding` nếu có.
- **p50/p95/p99 latency**, tỉ lệ timeout, 408/504/503/429 và số request bị hủy.

### Deadline header khác trace header

Header như `traceparent` trong distributed tracing nhằm **liên kết trace context**, không tự mang một deadline được mọi thư viện thực thi. Một deadline hoặc remaining timeout cần **hợp đồng propagation riêng** hoặc cơ chế của RPC framework có hỗ trợ, và mỗi hop vẫn phải giới hạn tài nguyên.

### Tránh log dữ liệu nhạy cảm

Không cần log raw `Authorization`, cookie, token query hoặc body chứa thông tin cá nhân để chẩn đoán timeout. Nên log route template, request ID/trace ID, stage durations, status và tên lỗi, tuân theo chính sách bảo mật.

## 17. Cache, body lớn và content negotiation ảnh hưởng budget

Không phải mỗi lần GET đều đi tới backend:

- **Cache hit** có thể tiết kiệm network và xử lý.
- **Conditional GET** với `If-None-Match` có thể nhận `304 Not Modified`, không có body mới; client/cache tái dùng representation hợp lệ.
- **Redirect** tới vị trí lưu file mới có thể thêm DNS/TLS và làm trễ lần đọc.
- **Content negotiation** qua `Accept`/`Accept-Encoding` có thể chọn JSON/HTML hoặc response nén khác nhau. `Vary` giúp cache phân biệt biến thể khi cần.
- **gzip/br** có thể giảm byte tải nhưng tăng CPU nén/giải nén; với body nhỏ, nén có thể không đáng.
- **Byte-range GET** trả `206 Partial Content` có thể giúp tải tiếp, nhưng cần xác minh `Content-Range` và cùng phiên bản representation.

Một `200 OK` với body rất lớn có thể gửi headers trong 100 ms nhưng mất thêm nhiều giây để tải đủ dữ liệu. Nếu deadline toàn thao tác chỉ theo dõi TTFB, request có thể treo ở body read dù tầng header đã thành công.

Với file lớn, cần tách ngân sách **thiết lập download** khỏi chiến lược tải file có thể tiếp tục, kiểm tra độ dài/checksum nếu hợp đồng yêu cầu, và áp dụng idle timeout/backpressure phù hợp.

## 18. Thiết kế ngân sách dựa trên loại công việc

Không nên sao chép một timeout duy nhất cho mọi endpoint.

| Loại thao tác | Cách nghĩ về budget |
|---|---|
| Autocomplete/search nhanh | Budget ngắn; ưu tiên response nhanh, có thể hủy request cũ |
| Lấy chi tiết đơn | Budget đủ cho downstream thiết yếu; có cache và fallback phù hợp |
| Thanh toán/tạo đơn | Budget rõ, nhưng cần idempotency và đối soát kết quả khi timeout |
| Upload file | Tổng thời gian có thể lớn do kích thước mạng; giới hạn byte, idle timeout và tiến độ |
| Download file lớn | Có thể dùng stream/range/resume; không chờ toàn file trong một timeout cực ngắn |
| Tạo report nặng | Cân nhắc job bất đồng bộ, `202 Accepted`, URL kiểm tra trạng thái |
| SSE/long polling | Tách timeout kết nối/first event, idle/heartbeat và thời gian sống của stream |
| Service-to-service RPC | Propagate remaining deadline, đặt per-hop limit và cancellation best effort |

**Bảo vệ quá tải:** timeout không đủ khi có hàng nghìn request đồng thời. Cần concurrency limits, queue bounds, rate limiting, circuit breaker và quản lý tài nguyên; timeout có thể làm giảm thời gian giữ tài nguyên nhưng không giải quyết mọi hình thái tắc nghẽn.

### Heuristic phân bổ một budget

Một cách bắt đầu có thể là:

1. Chọn **điểm kết thúc** của thao tác mà người dùng cần.
2. Đo latency thực tế p50/p95/p99 và các hop.
3. Chọn budget phản ánh SLO, đặc tính mạng và chi phí khi hủy.
4. Đặt các timeout cục bộ **không lớn hơn remaining budget**, có margin phù hợp.
5. Retry có giới hạn, chỉ khi endpoint an toàn/được thiết kế retry và còn thời gian.
6. Ghi metric/trace để cải thiện theo quan sát, tránh chỉ tăng timeout vì gặp lỗi.

## 19. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Đặt connect timeout rồi cho rằng đã có total timeout | Request vẫn có thể chờ server/body lâu | Thêm overall deadline |
| Đặt 3 giây cho mỗi attempt trong chuỗi 3 attempt | Tổng thời gian vượt nhiều lần 3 giây | Dùng một started/deadline chung |
| Timeout sau khi nhận header nhưng bỏ qua body | JSON/file tải dở, UI vẫn đợi | Tính đến khi nhận và xử lý đủ body |
| Coi timeout là rollback | Tác dụng phụ server có thể đã commit | Idempotency, đối soát trạng thái |
| Retry POST ngay sau timeout | Tạo thanh toán/đơn trùng | Retry theo hợp đồng có bảo vệ |
| Mỗi hop cấp lại nguyên 5 giây | Thao tác end-to-end kéo dài | Propagate remaining budget |
| Chỉ có idle timeout | Stream có thể kéo dài vô hạn | Thêm deadline khi thao tác có điểm kết thúc |
| Dùng đồng hồ UTC để đo elapsed và không xét clock jump | Budget sai khi đồng hồ điều chỉnh | Monotonic clock nội bộ |
| Cộng tất cả span duration | Đếm hai lần các khoảng lồng nhau | Dùng timeline/waterfall/critical path |
| Cho rằng `504` nghĩa backend không xử lý | Có thể đã có tác dụng phụ | Xem tracing và idempotency |
| Cho rằng `408` là mọi lỗi client timeout | Chẩn đoán sai tầng | Phân biệt exception local và status HTTP |
| Đọc `200` rồi xem request hoàn tất | Body có thể chưa tải/parse | Đo tới điểm kết thúc thật |
| Dùng `Retry-After` làm lý do chờ vượt deadline | Bỏ lỡ SLO của caller | Trả lỗi/đặt lịch thao tác mới nếu cần |
| Bỏ qua redirect trong ngân sách | DNS/TLS thêm bất ngờ | Giới hạn redirects và dùng deadline chung |

## 20. Bài tập tự kiểm tra

**Câu 1.** Client đặt `connect timeout=500ms`. Nếu TCP kết nối thành công trong 100 ms nhưng server chờ DB 10 giây, connect timeout có dừng request không?

**Đáp án:** Không. Connect timeout giới hạn thiết lập kết nối, không giới hạn toàn bộ vòng đời request. Cần request/operation deadline và các giới hạn phù hợp.

**Câu 2.** Một thao tác có budget 3 giây. Attempt đầu dùng 2,6 giây, backoff cần 300 ms, còn 100 ms trước deadline. Có nên thử attempt thứ hai timeout 3 giây?

**Đáp án:** Không. Attempt mới không được cấp lại 3 giây. Phải cân nhắc remaining budget, backoff và margin; thường nên dừng vì không còn thời gian hoàn tất hữu ích.

**Câu 3.** Vì sao latency server 400 ms không đồng nghĩa client latency 400 ms?

**Đáp án:** Client còn có thể chờ pool, DNS, TCP/TLS, upload, gateway queue, network, download và parse. Server metric cũng có thể không đo mọi tầng.

**Câu 4.** Client nhận `504 Gateway Timeout`. Có thể kết luận Orders service chưa tạo đơn không?

**Đáp án:** Không. Gateway chỉ biết upstream không trả đúng hạn; backend có thể vẫn thực hiện hoặc đã commit. Cần idempotency/truy vấn trạng thái.

**Câu 5.** Sau timeout của `POST /payments`, retry cùng body có an toàn không?

**Đáp án:** Không tự động. Chỉ retry theo hợp đồng có idempotency hoặc cách xác định rõ kết quả để tránh thanh toán trùng.

**Câu 6.** `HttpClient.connectTimeout` của Java có tự giới hạn thời gian đọc response body trên kết nối đã tái sử dụng không?

**Đáp án:** Không. Nó liên quan thiết lập kết nối mới; cần deadline/timeout ở tầng request và đọc body.

**Câu 7.** Một response `200 OK` tới sau 100 ms nhưng body phải tải 8 giây. Một UI cần dữ liệu JSON đầy đủ trong 3 giây đã đáp ứng budget chưa?

**Đáp án:** Chưa. Nhận headers sớm không đồng nghĩa có đủ body để parse và hiển thị.

**Câu 8.** Trong `curl -w`, có nên lấy `time_namelookup + time_connect + time_appconnect + time_starttransfer + time_total` làm total latency không?

**Đáp án:** Không. Các metric phần lớn là mốc tích lũy từ đầu transfer; cộng sẽ đếm nhiều lần. `time_total` là tổng theo phạm vi được curl đo.

**Câu 9.** Vì sao `X-Request-Timeout-Ms: 1700` không tự có hiệu lực trong mọi HTTP server?

**Đáp án:** Đây là header tùy biến, không phải cơ chế deadline phổ quát của HTTP. Hai phía phải thỏa thuận cách truyền và thực thi, đồng thời giới hạn giá trị không tin cậy.

**Câu 10.** `408` khác `504` thế nào?

**Đáp án:** `408 Request Timeout` thường do server không nhận hoàn chỉnh request đúng hạn; `504 Gateway Timeout` do gateway/proxy không nhận phản hồi đúng hạn từ upstream.

**Câu 11.** Dùng `System.currentTimeMillis()` để đo elapsed 3 giây có vấn đề gì?

**Đáp án:** Đồng hồ tường có thể bị điều chỉnh. `System.nanoTime()` phù hợp hơn để đo khoảng thời gian trong cùng một tiến trình.

**Câu 12.** Tại sao retry đồng loạt có thể khiến dịch vụ đang chậm càng chậm?

**Đáp án:** Retry làm tăng request load vào hệ thống quá tải, gây retry storm. Cần giới hạn attempt, deadline, backoff có jitter và cơ chế bảo vệ tải.

**Câu 13.** Khi dùng `AbortSignal.timeout(3000)` cho `fetch`, việc hủy có bảo đảm server dừng truy vấn DB và rollback không?

**Đáp án:** Không. Abort chủ yếu điều khiển công việc ở client và có thể gửi tín hiệu hủy; server/downstream dừng hay rollback tùy khả năng và trạng thái đã commit.

**Câu 14.** API trả `304 Not Modified` rất nhanh. Có cần đọc JSON body mới để lấy dữ liệu không?

**Đáp án:** Không. `304` không mang body; cache/client xử lý representation đã lưu theo quy tắc HTTP caching.

## Ghi nhớ

- **Ngân sách thời gian toàn yêu cầu** đo từ khi bắt đầu một thao tác logic tới khi có **kết quả thực sự dùng được**, không chỉ tới lúc connect hoặc nhận response headers.
- **Timeout từng giai đoạn** (pool, DNS, connect, TLS, write, read, idle) là các giới hạn cục bộ; **deadline** giữ một mốc chung qua nhiều hop, redirect, retry và backoff.
- Trước mỗi bước, tính `remaining = totalBudget - elapsed` bằng **monotonic clock** trong tiến trình; không cấp lại nguyên budget cho mỗi attempt/hop.
- **Timeout hoặc cancellation không chứng minh server chưa commit**. Đặc biệt với POST tạo đơn/thanh toán, cần idempotency hoặc quy trình đối soát.
- **`408`, `504` và exception timeout ở client là các tín hiệu khác nhau**. Trạng thái HTTP chỉ có khi thực sự nhận được HTTP response.
- Dùng tracing và metric **end-to-end**, đọc các khoảng thời gian **không cộng trùng span**, giới hạn retry và bảo vệ dịch vụ khỏi quá tải.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: 408, 503, 504, redirects, Retry-After và idempotence](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching và conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 6585 — Additional HTTP Status Codes (429 Too Many Requests)](https://www.rfc-editor.org/rfc/rfc6585.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — connection timeout and maximum time](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Distributed tracing concepts](https://opentelemetry.io/docs/concepts/signals/traces/)
