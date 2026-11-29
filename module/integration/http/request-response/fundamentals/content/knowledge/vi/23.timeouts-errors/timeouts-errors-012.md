# Truyền ngữ cảnh thời hạn giữa các dịch vụ theo hợp đồng hệ thống

Một người dùng gọi `GET /checkout/quote` với kỳ vọng nhận kết quả trong **3 giây**. API Gateway chuyển yêu cầu tới Pricing, Pricing gọi Inventory, Inventory lại chờ một dịch vụ khác. Mỗi dịch vụ đều đặt `timeout=3s` riêng. Sau nhiều bước hoặc retry, tổng thời gian có thể vượt xa 3 giây, dù không thành phần nào “vi phạm timeout cục bộ”. Tệ hơn, gateway đã ngừng chờ nhưng Inventory vẫn tiếp tục tính toán, giữ connection DB và tiêu thụ CPU cho một kết quả không còn người nhận.

Để giải quyết, hệ thống cần một **hợp đồng truyền ngữ cảnh thời hạn** (*deadline context propagation*): mỗi hop phải biết **thời gian còn lại của thao tác tổng**, giới hạn công việc của mình và chuyển một ngân sách **không tăng** cho downstream. Việc này phải được quy định rõ trong API/gateway/service contract; **HTTP nói chung không tự động truyền một deadline nghiệp vụ qua mọi dịch vụ**.

Bài thuộc chương **Thời gian và lỗi** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Ta kết nối URL, method, status, header, body, phiên bản HTTP, kết nối, gateway, retry và timeout để thiết kế deadline xuyên nhiều hop. Có công thức, timeline, HTTP message mẫu, Java 17 HttpClient/HttpServer, JavaScript Fetch, `curl`, quy tắc bảo mật, tracing và bài tập tự kiểm tra.

## 1. Timeout và deadline là hai đại lượng khác nhau

**Timeout** là một **khoảng thời gian** mà một thành phần cho phép cho một pha hoặc một lời gọi; **deadline** là **mốc kết thúc của một thao tác**.

| Khái niệm | Ví dụ | Giải thích |
|---|---|---|
| Connect timeout | 500 ms | Giới hạn thiết lập kết nối mới |
| Per-request timeout | 2 s | Giới hạn một lần gọi HTTP theo API của thư viện |
| Read idle timeout | 5 s giữa hai lần đọc | Giới hạn khoảng thiếu tiến triển, **không nhất thiết là deadline tổng** |
| Overall operation budget | 3 s | Tổng thời gian được phép để cung cấp kết quả cho một thao tác |
| Absolute deadline | `2026-11-29T10:00:03Z` | Mốc thời gian tường ứng với lúc ngân sách tổng kết thúc |
| Remaining budget | 1.450 ms | Thời gian **còn lại ngay lúc đo** |
| Cancellation request | “Ngừng chờ/đang yêu cầu hủy” | Một tín hiệu điều khiển; **không chứng minh side effect đã rollback** |

### Hai cách biểu diễn deadline

**Dạng mốc tuyệt đối:**

\[
D = t_{\mathrm{start}} + B
\]

Trong đó `B` là ngân sách thao tác tổng, `D` là thời điểm dự kiến hết hạn.

**Dạng ngân sách còn lại:**

\[
R(t) = \max(0,\ B - E(t))
\]

Trong đó `E(t)` là elapsed time tính **từ đầu cùng một thao tác**, bao gồm network, queue, xử lý và các retry đã thực hiện nếu hợp đồng là end-to-end.

Không được reset `B=3000ms` mỗi khi chuyển sang dịch vụ mới. Một lời gọi downstream chỉ được dành **một phần của `R`**.

## 2. Không truyền deadline: mỗi hop tự cấp lại thời gian

Đây là kiến trúc dễ gây trễ vượt SLO:

```text
Browser deadline = 3s
    │
    ▼
Gateway ── timeout tới Pricing = 3s
                         │
                         ▼
Pricing ── timeout tới Inventory = 3s
                                  │
                                  ▼
Inventory ── DB timeout = 3s
```

Có thể xảy ra:

```text
t=0.0s   Browser gửi GET /checkout/quote
t=0.5s   Gateway mới chuyển tới Pricing
t=1.4s   Pricing mới gọi Inventory
t=2.7s   Inventory bắt đầu DB query
t=3.0s   Browser hết deadline, ngừng chờ
t=4.1s   Inventory vẫn đang chạy vì timeout DB tính từ t=2.7s
t=4.8s   Pricing/gateway có thể vẫn xử lý hoặc gặp write failure
```

Một timeout 3 giây **tính từ mỗi hop** không tạo nên một deadline tổng 3 giây. Hệ quả:

- Người dùng đã từ bỏ request nhưng backend tiếp tục tiêu thụ CPU/DB/connection.
- Thread/connection pool có thể bị giữ quá lâu trong tình huống quá tải.
- Retry ở nhiều tầng khuếch đại số calls, làm latency tail và sự cố nặng hơn.
- Các dịch vụ có thể quan sát `HttpTimeoutException`, `Broken pipe`, `502`/`504` khác nhau nên khó truy nguồn.
- HTTP response có thể bị cắt sau khi status đã gửi; hủy caller không bảo đảm server đã ngừng.

### Mục tiêu đúng

**Một thao tác logic có một ngân sách tổng**. Mỗi hop phải xử lý như sau:

```text
Nhận request
  → kiểm tra quyền + xác định deadline hợp lệ
  → đo thời gian còn lại tại thời điểm quyết định
  → nếu không đủ budget: từ chối/hoàn thành sớm theo contract
  → nếu đủ: dùng timeout cục bộ <= remaining có margin
  → chỉ chuyển ngân sách đã giảm cho downstream
  → ghi trace và kết quả thực tế
```

Deadline propagation giúp giảm việc làm vô ích; nó **không bảo đảm mọi service chắc chắn ngừng ngay**, không thay transaction rollback hoặc idempotency.

## 3. Timeline xuyên dịch vụ: ngân sách chỉ có thể giảm

Giả sử gateway xác định **overall budget 3.000 ms** khi nhận request; các mốc đo trong cùng ví dụ:

| Sự kiện | Elapsed từ gateway | Budget còn lại lý tưởng |
|---|---:|---:|
| Gateway nhận request | 0 ms | 3.000 ms |
| Hoàn tất auth/routing | 180 ms | 2.820 ms |
| Tới Pricing qua network/queue | 300 ms | 2.700 ms |
| Pricing tính dữ liệu cục bộ | 650 ms | 2.350 ms |
| Pricing bắt đầu gọi Inventory | 720 ms | 2.280 ms |
| Inventory nhận request | 850 ms | 2.150 ms |
| Inventory bắt đầu DB query | 1.100 ms | 1.900 ms |
| DB trả kết quả | 1.750 ms | 1.250 ms |
| Pricing tổng hợp và tạo response | 2.200 ms | 800 ms |
| Gateway gửi xong response | 2.400 ms | 600 ms |

Con số minh họa này giả định có thể quan sát các mốc trong một timeline chung. Trong thực tế **không thể đem `System.nanoTime()` của máy A trừ trực tiếp `System.nanoTime()` của máy B**. Mỗi tiến trình đo elapsed bằng đồng hồ đơn điệu riêng; các span và timestamp giữa máy cần được correlate, xét clock skew.

Với mỗi downstream call, deadline chung vẫn phải dành chỗ cho **serialization, network về, parsing và response cuối**. Nếu `R=350ms` mà caller còn cần 200ms để đóng gói trả về, gọi downstream mất 350ms có thể là quyết định sai.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant P as Pricing
    participant I as Inventory
    participant D as Database
    C->>G: GET /checkout/quote (budget <=3000ms)
    Note over G: Chốt budget và tính elapsed
    G->>P: GET /price (remaining <=2820ms)
    Note over P: Trừ queue/compute tại Pricing
    P->>I: GET /stock (remaining <=2280ms)
    Note over I: Kiểm tra budget trước DB
    I->>D: Query (timeout <= remaining - margin)
    D-->>I: Stock
    I-->>P: HTTP 200
    P-->>G: HTTP 200
    G-->>C: HTTP 200 + response đầy đủ
```

## 4. Hợp đồng deadline trong HTTP: **header tự định nghĩa** không tự là chuẩn

HTTP có những header và status liên quan thời gian, nhưng **không có một request header HTTP tổng quát bắt buộc mọi HTTP client/gateway/backend phải tự hiểu là “overall deadline”**. Một tổ chức có thể thiết kế header nội bộ:

```http
GET /inventory/items/SKU-42 HTTP/1.1
Host: inventory.internal.example
Accept: application/json
X-Operation-Remaining-Ms: 2150
Traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
```

**`X-Operation-Remaining-Ms` là header hợp đồng giả định của hệ thống trong bài**, không phải header chuẩn được RFC 9110 quy định. Tên, đơn vị, format và quy tắc trust boundary phải được tài liệu API nêu rõ. Ví dụ này dùng **milliseconds nguyên không âm** và chỉ tin header sau khi **một gateway/service đáng tin** đã chuẩn hóa.

### Hợp đồng cần định nghĩa tối thiểu

| Quy tắc | Câu hỏi phải trả lời |
|---|---|
| Tên/đơn vị/format | Header nào, số mili giây nguyên, min/max, có decimal không? |
| Nguồn tin cậy | Browser được đề nghị budget hay gateway áp policy của mình? |
| Missing/invalid | Dùng default, reject hay coi không có deadline? |
| Giá trị 0/hết hạn | Trả sớm, cancel work hay xử lý fallback? |
| Per-hop cap | Service được phép đặt timeout local nhỏ hơn incoming budget thế nào? |
| Truyền tiếp | Lúc nào đo lại remaining? Ai trừ elapsed và margin? |
| Clock model | Relative budget, absolute deadline hay cả hai? |
| Retry/redirect/fan-out | Có giữ một overall budget hay mỗi attempt có budget mới? |
| Telemetry | Header có vào trace/log ra sao mà không lộ dữ liệu? |
| Streaming/async | Deadline bao gồm body transfer, parse, queue và xử lý nền không? |

### Không nhầm với các header khác

- `traceparent` của **W3C Trace Context** là header cho **tracing**, **không chứa overall deadline**.
- `baggage` của OpenTelemetry có thể truyền metadata theo lựa chọn ứng dụng, nhưng không tự đặt deadline; tránh nhét secret/untrusted policy vào đó.
- `Retry-After` diễn tả thời gian đề nghị thử lại trong các ngữ cảnh HTTP và contract; **không phải thời hạn hoàn tất thao tác**.
- `Keep-Alive: timeout=...` (nếu stack sử dụng) liên quan connection idle/persistence, **không phải nghiệp vụ request deadline**.
- `Prefer: wait=5` được RFC 7240 mô tả trong cơ chế preference; nó **không tự trở thành overall deadline xuyên dịch vụ**.
- `grpc-timeout` có định dạng riêng trong **gRPC over HTTP/2**. Nó không tự là header chung cho mọi HTTP/REST API. gRPC còn có khả năng deadline propagation theo runtime/config của nó; cần kiểm chứng contract trên từng hop.

## 5. Relative remaining budget và absolute deadline: lợi ích và nhược điểm

Hai mô hình thông dụng:

### A. Relative budget: truyền `remainingMs`

```http
X-Operation-Remaining-Ms: 2150
```

Ưu điểm:

- Không cần chia sẻ thời điểm `System.nanoTime` giữa máy.
- Một service có thể dùng đồng hồ **monotonic của chính nó** để trừ phần elapsed kể từ khi nhận header.
- Dễ clamp theo local policy.

Nhược điểm:

- Thời gian **request đang trên đường truyền** không tự bị trừ khỏi giá trị đã gửi trong header.
- Một service chỉ biết số còn lại **tại lúc upstream đóng gói request**, không thể đo chính xác one-way transit nếu không có clock/latency model bổ sung.
- Nếu service copy nguyên giá trị qua nhiều hop thay vì trừ thời gian đã tiêu, budget sẽ bị cấp lại ngầm.
- Rounding, queue và proxy buffering có thể tạo sai lệch; nên có margin và local hard caps.

### B. Absolute deadline: truyền thời điểm UTC

```http
X-Operation-Deadline-At: 2026-11-29T10:00:03.000Z
```

Ưu điểm:

- Mốc thời gian gốc vẫn như nhau qua các hop, **không bị reset** bằng cách vô tình ghi lại duration.
- Thời gian truyền mạng cũng góp vào việc “deadline gần tới” theo đồng hồ UTC mà receiver quan sát.
- Dễ correlate với log khi clock sync tương đối tốt.

Nhược điểm:

- Máy A và B có thể lệch đồng hồ; một server nhanh/chậm vài giây có thể tưởng deadline đã qua hoặc còn quá dài.
- Không được dùng wall clock để đo elapsed nội bộ nếu có thể sử dụng monotonic clock.
- Parse format/timezone sai có thể gây lỗi nghiêm trọng; “giờ local” không timezone không đủ rõ.

### C. Kết hợp theo hợp đồng có trust boundary

Một số kiến trúc giữ **deadline timestamp** cho tính nhất quán và **remainingMs** để service tự đặt timeout. Khi cả hai xuất hiện, phải quy định cách hòa giải, ví dụ lấy giới hạn **ngắn hơn sau khi đã xét sai lệch đồng hồ và clamp policy**, rồi khởi tạo deadline monotonic cục bộ. Không đơn giản coi hai giá trị là ngang nhau và chọn giá trị dài hơn.

**Không có giải pháp truyền deadline qua nhiều máy nào bỏ qua hoàn toàn network latency và clock skew chỉ bằng một header.** Cần thiết kế margin, local caps và kiểm thử biên. Với hệ thống có đồng hồ UTC đồng bộ đủ tốt, absolute deadline có thể hữu ích; với relative budget, đo elapsed chính xác ở từng hop và giữ biên an toàn.

## 6. Đồng hồ đơn điệu ở trong tiến trình; đồng hồ tường để diễn giải thời điểm

Trong Java:

```java
long startedNanos = System.nanoTime();

// ... xử lý một phần thao tác trên chính process ...

long elapsedNanos = System.nanoTime() - startedNanos;
```

`System.nanoTime()` phù hợp đo khoảng thời gian **giữa hai lần gọi trong cùng tiến trình**. Giá trị tuyệt đối của nó **không có nghĩa thời gian UTC** và không được đưa vào HTTP header gửi sang máy khác như một timestamp có thể so sánh.

Để biểu diễn thời điểm UTC:

```java
import java.time.Instant;
import java.time.Duration;

Instant deadlineAt = Instant.now().plus(
    Duration.ofSeconds(3)
);
String wireValue = deadlineAt.toString();
```

`Instant.now()` dựa trên nguồn wall clock, có thể chịu đồng bộ NTP và điều chỉnh thời gian hệ thống. Nó phù hợp mô tả **mốc thời gian lịch**, nhưng elapsed budget trong handler nên đo bằng monotonic clock.

### Lỗi do lệch clock

```text
Gateway clock:    10:00:00.000
Inventory clock:  10:00:01.200  (nhanh hơn 1,2s)

Gateway gửi deadlineAt=10:00:03.000
Inventory thấy ngay còn ~1,8s thay vì ~3s
```

Nếu clock lệch theo chiều ngược lại, Inventory có thể **nghĩ còn nhiều thời gian hơn** rồi tiếp tục xử lý quá deadline caller thực. Bởi vậy hợp đồng absolute deadline phải có giới hạn clock skew, local maximum và chiến lược fail-safe.

**Không bù skew bằng cách tự ý cộng thêm vài giây ở mọi hop.** Cộng thêm có thể phá deadline tổng. Khi độ chính xác rất quan trọng, thiết kế dựa trên clock sync, measurement và dành biên hợp lý, đồng thời đặt local cap chặt hơn.

## 7. Công thức chọn timeout cục bộ tại từng hop

Giả sử:

- `R`: remaining budget được coi là hợp lệ khi bắt đầu một bước;
- `C`: local cap của bước đó (service policy);
- `M`: safety margin dành cho đóng gói response, network và phần việc sau;
- `Q`: tài nguyên/queue overhead đã biết hoặc dự phòng.

Một quy tắc minh họa:

\[
T_{\mathrm{call}} =
\max\!\big(0,\ \min(R,C) - M - Q\big)
\]

**Nếu `T_call ≤ 0`, không khởi động downstream call mới** mà cần xử lý theo contract (fallback, từ chối sớm, hoặc đổi sang async workflow).

Ví dụ:

```text
Incoming remaining      R = 1250 ms
Local downstream cap    C = 1000 ms
Response margin         M = 150 ms
Queue allowance         Q = 100 ms
----------------------------------
Downstream timeout      T =  750 ms
```

Trong thực tế, đừng trừ `Q` hai lần nếu thời gian queue đã thực sự tiêu và được tính vào `R` tại lúc đo lại. `Q` ở ví dụ là **chi phí dự phòng còn chưa xảy ra**. Nên tính lại `R` **ngay trước khi gọi downstream**, thay vì dùng số đo lúc request mới vào gateway.

### Một phép toán quan trọng: chỉ giảm

```text
Parent incoming budget: 1250ms
→ spent 250ms before forwarding
→ remaining theo monotonic local: ~1000ms
→ reserve 150ms for response path
→ propagated child budget <=850ms
```

Nếu child callback trả sau 700ms, parent chỉ còn khoảng 150ms trong phạm vi kế hoạch ấy. Không được đặt `childTimeout=1250ms` chỉ vì inbound header có số 1250 đã đọc từ đầu handler.

### Budget theo pha

Một request có thể có các pha:

```text
DNS/connect/TLS
→ gửi request headers/body
→ chờ response headers
→ đọc response body
→ giải content coding
→ parse/validate JSON
→ tổng hợp kết quả
→ gửi response về caller
```

Nếu API chỉ giới hạn **response headers** nhưng sau đó body stream kéo dài, tổng thao tác vẫn có thể vượt deadline. Deadline contract phải xác định **phạm vi kết thúc**: nhận headers, nhận đủ body, parse xong, hay commit nghiệp vụ. Với tác vụ cần trả JSON hoàn chỉnh, thường phải tính cả **body read và parse** vào budget workflow, dù một HTTP library chỉ tự giới hạn một phần vòng đời.

## 8. Edge/gateway là nơi chốt hợp đồng đáng tin

Một browser hoặc client bên ngoài có thể gửi:

```http
GET /checkout/quote HTTP/1.1
Host: api.example.test
X-Operation-Remaining-Ms: 3600000
```

**Không được tin ngay số 3.600.000 ms (1 giờ)** và truyền tiếp tới backend. Nếu client được phép tự đặt deadline quá dài, attacker có thể giữ thread/connection và quota lâu, gây rủi ro tài nguyên.

Gateway nên:

1. **Authenticate/authorize** caller và xác định loại operation.
2. **Xóa/ghi đè header deadline nội bộ** do client bên ngoài gửi để tránh giả mạo.
3. Nếu sản phẩm cho phép caller đề nghị timeout, parse giá trị trên **header công khai khác** theo contract.
4. Clamp vào **min/max theo service, route, tenant, gói dịch vụ**.
5. Tạo deadline cho operation với monotonic timer tại edge.
6. Tính remaining ở mỗi hop theo elapsed đã tiêu; truyền tiếp chỉ qua **kênh nội bộ được tin cậy** (TLS/mTLS và policy phù hợp).
7. Áp local hard cap dù header upstream bị lỗi/bị chỉnh sửa.
8. Ghi request ID/trace ID và deadline policy version vào logs thích hợp.

Ví dụ contract:

```text
Route: GET /checkout/quote
Default overall budget: 3000ms
Min requested budget: 100ms
Max allowed overall budget: 5000ms
Client hint header: X-Client-Preferred-Timeout-Ms
Internal hop header: X-Operation-Remaining-Ms
Downstream local max: service-specific
Invalid/untrusted internal header from Internet: strip and replace
```

Các tên và số liệu chỉ là **hợp đồng tự thiết kế**, không phải tiêu chuẩn bắt buộc của HTTP. Trong service mesh, proxy có thể áp request timeout độc lập; contract phải thống nhất với cấu hình mesh/ingress.

## 9. Nếu thiếu, sai hoặc đã hết deadline: phản ứng theo contract

| Tình huống | Hành động an toàn gợi ý |
|---|---|
| Không có header nội bộ tại ingress | Gateway đặt default budget theo route |
| Không có header ở downstream đáng tin | Dùng fallback local hard cap; log contract violation nếu kỳ vọng phải có |
| Giá trị không phải số nguyên | Reject/ignore theo policy; không parse thành 0 hoặc vô hạn tùy ý |
| Giá trị âm/overflow/quá lớn | Reject hoặc clamp theo contract; không cấp thêm thời gian |
| Giá trị `0` hoặc đã hết | Không mở thêm downstream call; trả response/fallback có ngữ nghĩa phù hợp |
| Giá trị nhỏ hơn thời gian cần để nhận body/validate | Trả sớm hoặc async, không cố chờ vượt hạn |
| Absolute deadline đã qua theo local clock | Kiểm tra skew policy và hard cap; không tự cộng budget |
| Hai header relative/absolute mâu thuẫn | Dùng precedence/fail-safe có tài liệu; không chọn giá trị lớn hơn vì tiện |
| Propagation sang hệ thống không hiểu deadline | Local timer vẫn giới hạn caller wait; downstream có thể tiếp tục, cần cancellation/recovery |

### HTTP status nào cho “không còn ngân sách”?

**Không có một HTTP status chuẩn duy nhất cho mọi trường hợp application-level deadline exceeded.** Tùy service đang là client, origin hay gateway và đã gửi response headers chưa:

- **`504 Gateway Timeout`:** phù hợp khi một **gateway/proxy không nhận upstream response đúng hạn**; không nên gán cho mọi service origin tự hết CPU budget.
- **`408 Request Timeout`:** server **không nhận request message hoàn chỉnh** kịp, không phải mọi tình huống xử lý business quá hạn.
- **`503 Service Unavailable`:** có thể dùng khi dịch vụ không sẵn sàng/overload theo contract, nhưng không đại diện mặc định cho mọi deadline.
- **`429 Too Many Requests`:** khi caller vượt rate/quota.
- **`500 Internal Server Error`** hoặc một **problem code chuyên biệt** theo contract có thể xuất hiện cho lỗi xử lý nội bộ; cần tránh biến status thành suy đoán.
- Nếu **client đã timeout trước khi nhận response**, có thể **không có HTTP status nào** để đọc.
- Nếu đã gửi `200` rồi response body bị cắt, **không thể đổi status đã gửi thành `504`** hồi tố.

Một API có thể trả **RFC 9457 Problem Details** khi còn khả năng gửi body lỗi rõ ràng. `type`/`title`/`status`/`detail` nên mô tả lỗi và không lộ internals.

## 10. `traceparent`, correlation ID và deadline context không giống nhau

Ví dụ request nội bộ:

```http
GET /pricing?sku=SKU-42 HTTP/1.1
Host: pricing.internal.example
Traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
X-Operation-Remaining-Ms: 1830
X-Operation-Id: quote-874
Accept: application/json
```

Ba giá trị có mục đích khác nhau:

| Trường | Mục đích |
|---|---|
| `traceparent` | Truyền trace identity/span context cho quan sát phân tán |
| `X-Operation-Remaining-Ms` | Truyền **ngân sách thời gian** theo hợp đồng nội bộ |
| `X-Operation-Id` | Liên kết các attempts/các bước của một thao tác logic |

**Tracing không tự áp timeout.** Có traceparent không có nghĩa HTTP client, DB driver và worker sẽ dừng đúng thời hạn. Deadline thực sự có hiệu lực khi mỗi hop **đọc, validate, propagate và áp dụng** nó.

Cũng không nên nhét deadline policy vào baggage rồi mong mọi downstream tự hiểu. Baggage có thể được propagate rộng, chứa dữ liệu nhạy cảm nếu thiết kế sai và không có ý nghĩa điều khiển thời hạn mặc định.

## 11. Deadline và HTTP caching, redirect, content negotiation

### Cache hit có thể trả nhanh, nhưng vẫn phải kiểm tra contract

Một `GET` có thể lấy dữ liệu từ cache hợp lệ mà không gọi origin. Điều đó giúp giảm elapsed và tránh dùng downstream budget. Tuy nhiên cache phải tuân theo `Cache-Control`/`Vary`, validation và quyền dữ liệu; không tự bỏ qua deadline cho các bước parse/response của client.

### Conditional GET có thể tiết kiệm data transfer

```http
GET /catalog/items/SKU-42 HTTP/1.1
If-None-Match: "v12"
Accept: application/json
```

Nếu representation không đổi, `304 Not Modified` không mang body mới. Có thể tiết kiệm truyền tải, nhưng không có nghĩa deadline ngừng áp dụng: client vẫn phải nhận response đúng hạn và dùng representation cache đã lưu hợp lệ.

### Redirect tiêu hao ngân sách

Nếu một client được cấu hình tự theo redirect:

```text
GET /catalog → 302 Location: /v2/catalog
GET /v2/catalog → 307 Location: /region/catalog
GET /region/catalog → 200
```

Ba HTTP exchanges **cùng thuộc một thao tác người dùng** nếu contract đặt overall deadline cho thao tác. Không tự cấp `timeout=3s` mới cho mỗi redirect rồi tuyên bố tổng 3 giây. Đồng thời phải giới hạn redirect count, bảo vệ token khi đổi origin và hiểu phương thức thay đổi theo status `301`/`302`/`303`/`307`/`308`.

### Content negotiation và body download

`Accept`/`Accept-Encoding` có thể làm server chọn representation khác nhau. Một response gzip nhỏ trên wire nhưng tốn thời gian/CPU giải nén, parse JSON hoặc kiểm tra schema. Nếu deadline của operation bao gồm việc **sử dụng được dữ liệu**, phải tính những bước đó, không chỉ thời điểm headers đến.

## 12. Retry: mỗi lần thử phải dùng **phần ngân sách còn lại**

Retry có thể giúp vượt qua lỗi tạm thời, nhưng nếu mỗi attempt được cấp lại toàn bộ timeout, caller có thể giữ tác vụ rất lâu.

```text
Overall budget: 3000ms

Attempt 1:
  connect + wait = 1400ms → timeout/lỗi 503

Backoff:
  250ms

Remaining theo deadline tổng:
  ~1350ms

Attempt 2:
  timeout tối đa <=1350ms trừ response margin
  KHÔNG được cấp lại 3000ms
```

Nếu attempt thứ hai mất 1.000ms, chỉ còn khoảng 350ms để parse/response hoặc trả fallback. Không có “ngân sách miễn phí” cho retry tiếp theo.

### Ngân sách bao gồm cả backoff

\[
B \geq \sum_i T_{\mathrm{attempt}_i}
+ \sum_i T_{\mathrm{backoff}_i}
+ T_{\mathrm{other\ work}}
\]

Đây là cách **phân bổ giới hạn thời gian**, không phải lời hứa mọi attempt luôn chạy hết timeout. Mỗi lần thử có thể thành công hoặc thất bại sớm.

Nếu `Retry-After` từ upstream đề nghị chờ 2 giây nhưng **remaining budget chỉ còn 600ms**, một lời gọi đồng bộ thường không nên chờ 2 giây rồi tự tạo deadline mới. Có thể trả kết quả chưa sẵn sàng, fallback hoặc chuyển thành job bất đồng bộ theo contract.

### Idempotency và khả năng phát lại request

**Có đủ thời gian không đồng nghĩa được phép retry.** Theo ngữ nghĩa HTTP:

- `GET` và `HEAD` là safe/idempotent theo semantics;
- `PUT` và `DELETE` có idempotent intended effects nhưng vẫn phải xét contract, preconditions và side effects;
- `POST`/`PATCH` không được bảo đảm idempotent chỉ vì gửi lại cùng body.

Một `POST /payments` timeout có thể đã commit. Nếu retry, cần **idempotency key được server thực thi** hoặc đối soát theo operation ID. Deadline propagation **không giải quyết duplicate side effects**, chỉ hạn chế thời gian mà các attempts chiếm dụng.

### Retry amplification nhiều tầng

```text
Client retry 3 lần
Gateway retry upstream 2 lần
Service A retry DB 3 lần

Tổng trường hợp xấu có thể tới:
3 × 2 × 3 = 18 DB attempts cho một ý định
```

Phải chọn **tầng sở hữu retry**, giới hạn quota và giữ **một overall budget** qua các attempts. Ngoài backoff/jitter, cần circuit breaker/concurrency limits để giảm tải dịch vụ đang suy yếu.

## 13. Fan-out: một deadline cha cho nhiều nhánh song song

Một API tổng hợp dữ liệu:

```text
                  ┌── Pricing
GET /product ─────┼── Inventory
                  └── Recommendations
```

Nếu ba calls chạy **song song**, deadline tổng không nhất thiết bằng **tổng duration** của chúng; thường bị chi phối bởi nhánh chậm nhất trên critical path.

Ví dụ parent còn `1.000ms` sau khi parse input. Parent dành 150ms cho response assembly và mạng về:

```text
Parent remaining: 1000ms
Response margin:  150ms
------------------------
Child budget <=   850ms

Pricing call:          cap 500ms
Inventory call:        cap 700ms
Recommendations call:  cap 800ms
```

Tất cả **cùng bị giới hạn bởi parent deadline**. Không nhân `850ms` lên 3 vì có ba nhánh: chạy đồng thời khác chạy tuần tự.

### Xử lý partial results theo contract

Nếu Recommendations chậm nhưng Pricing và Inventory đã có dữ liệu, parent có thể:

- Trả `200` với recommendation không có, **chỉ nếu response contract cho phép degradation rõ ràng**;
- Trả lỗi đã được quy định nếu Recommendations là dữ liệu bắt buộc;
- Chuyển sang `202 Accepted` nếu toàn việc phù hợp xử lý bất đồng bộ;
- Trả dữ liệu cache hợp lệ nếu được phép về freshness và security.

**Không tự biến partial response thành thành công đầy đủ**. Các field `missing`, `partial`, `sourceStatus` hoặc metadata chất lượng cần thống nhất với consumer để tránh hiểu sai.

### Hedged requests

Một số hệ thống gửi request dự phòng tới một replica khác để giảm latency tail. Hedging tăng số attempt và tải, nên:

1. Chỉ thực hiện với operations có semantics phù hợp, thường là **đọc idempotent**.
2. Hai nhánh sử dụng **cùng parent deadline**, không cấp lại `B`.
3. Cancel nhánh thua theo khả năng, nhưng **cancellation best effort**.
4. Giới hạn số hedges và quota; không áp dụng tùy tiện khi downstream đã quá tải.

Với `POST` có side effects, hedging mù quáng có thể tạo tác dụng lặp.

## 14. Queue và thread pool: ngân sách tiêu ngay cả khi chưa chạy handler

Một request đi qua gateway rồi chờ trong thread pool 1.000ms trước khi handler bắt đầu. Nếu handler chỉ đọc header `X-Operation-Remaining-Ms: 2500` và dùng nguyên giá trị đó cho downstream, nó **đã bỏ quên 1.000ms elapsed**.

### Thời gian queue phải được tính

```text
t=0ms    Service nhận request với budget 2500ms
t=100ms  Được enqueue
t=1200ms Worker/handler mới được chạy
t=1300ms Bắt đầu gọi DB

Remaining đúng (bỏ qua in-flight skew):
  <= 2500 - 1300 = 1200ms

Không phải 2500ms.
```

Nên **khởi tạo local monotonic deadline ngay ở điểm tiếp nhận** (hoặc ngay trước khi đưa vào queue), chuyển **context nội bộ** cùng task khi queue, rồi kiểm tra khi worker claim.

Nếu chỉ lưu integer remaining tại lúc enqueue mà không lưu time-base cục bộ, handler có thể cấp lại một phần ngân sách đã tiêu. Một scheduler tốt có thể ưu tiên/loại bỏ những việc đã hết deadline **trước khi lấy tài nguyên đắt tiền**.

### Bounded queue và admission control

Nếu request còn 200ms nhưng dự báo queue wait ~2.000ms, việc đưa vào queue thường vô ích và làm tắc những request khác. Cần xét:

- Queue depth và expected queue delay;
- Time budget còn lại;
- Per-tenant capacity;
- Request cost và priority theo policy;
- Circuit breaker/overload protection.

Khi không thể phục vụ, API phải trả **status phù hợp contract** nếu còn khả năng trả response; `503` hoặc `429` có thể phù hợp các trường hợp không sẵn sàng/quota. Không sử dụng `408` chỉ vì handler đợi queue lâu.

## 15. Deadline propagation qua tác vụ bất đồng bộ và `202 Accepted`

Đối với công việc chạy nhiều phút, việc ép **deadline HTTP request 3 giây** xuống toàn bộ job là một sai lầm nếu product muốn job tiếp tục sau khi caller rời đi.

```text
POST /report-jobs
  ├─ HTTP submit deadline: 3s
  ├─ Persist job/intent
  └─ HTTP 202 Accepted + jobId

Worker xử lý:
  ├─ Job execution deadline: 5 phút
  ├─ Queue wait/lease policy
  └─ Durable operation state

GET /report-jobs/{id}
  └─ Status request deadline: 2s, có thể poll nhiều lần
```

**Deadline của HTTP submit và deadline của job là hai hợp đồng khác nhau.** Nếu server đã **bền vững hóa job** rồi `202` bị mất, client timeout không tự làm mất job. Cần stable operation key/idempotency và tra cứu status.

### Khi nào được “tách” deadline?

Khi API nói rõ **accept job để xử lý độc lập với caller** (`202` + job status), worker có thể có budget mới do **hợp đồng nghiệp vụ job** xác định. Đây **không phải lách** deadline 3 giây: nó là **một operation khác với vòng đời khác** được chấp nhận rõ.

Ngược lại, nếu request đồng bộ chỉ muốn trả JSON trước 3 giây, không nên âm thầm chuyển toàn bộ work sang task nền với deadline 5 phút mà không có status/ownership/cleanup; điều đó gây side effects bất ngờ.

### Cancellation và commit

Caller hủy HTTP request, `AbortController.abort()` hoặc Java `future.cancel(true)` không bảo đảm backend đã ngừng. Một payment đã commit có thể không rollback, dù response bị hủy trước khi tới client. Deadline propagation **hữu ích để yêu cầu các service ngừng công việc không còn giá trị**, nhưng transaction/PSP/email/queue cần **idempotency, trạng thái `UNKNOWN` và reconciliation** riêng.

## 16. Java 17: lớp `DeadlineBudget` dùng monotonic clock

Ví dụ sau minh họa một lớp tạo local budget **được clamp từ trước**, tính remaining bằng `System.nanoTime()` và không tự cấp lại thời gian khi gọi downstream.

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class DeadlineBudget {
    private final long startNanos;
    private final long totalNanos;

    public DeadlineBudget(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException(
                "Budget must be positive"
            );
        }

        // Contract: duration đã được clamp nhỏ (ví dụ <=5s).
        this.totalNanos = budget.toNanos();
        this.startNanos = System.nanoTime();
    }

    public long remainingNanos() {
        long elapsed = System.nanoTime() - startNanos;
        return Math.max(0L, totalNanos - elapsed);
    }

    public long remainingMillisFloor() {
        return TimeUnit.NANOSECONDS.toMillis(
            remainingNanos()
        );
    }

    public boolean expired() {
        return remainingNanos() <= 0L;
    }

    public Duration childBudget(
            Duration localCap,
            Duration responseMargin) {

        long available = remainingNanos();
        long capped = Math.min(
            available, localCap.toNanos()
        );
        long afterMargin =
            capped - responseMargin.toNanos();

        if (afterMargin <= 0L) {
            throw new IllegalStateException(
                "Insufficient deadline budget"
            );
        }
        return Duration.ofNanos(afterMargin);
    }
}
```

### Quy tắc cho lớp này

- `DeadlineBudget` **chỉ dùng trong một JVM/process**. Không serialize `startNanos` sang máy khác.
- `Duration.toNanos()` có thể overflow với duration cực lớn. Ví dụ giả định **input đã được clamp**; code production cần validate trước khi tạo budget.
- `childBudget` là **giới hạn cho một child call**, không chứng minh gọi ấy sẽ hoàn thành.
- `remainingMillisFloor` làm tròn xuống để **không cấp dư thời gian** khi chuyển thành integer milliseconds.
- Khi còn dưới 1ms, hàm trả 0ms, nên dừng/không chuyển request mới.
- Cần truyền budget cục bộ vào queue task khi xử lý asynchronous; nếu tạo `DeadlineBudget` mới ở thời điểm worker bắt đầu bằng original budget, sẽ **reset deadline** sai.
- `responseMargin` là bảo lưu thời gian theo policy. Nếu sau khi tính toán route/network latency thay đổi, cần đo lại budget ngay trước khi tạo HTTP request.

### Ví dụ sử dụng với Java HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

// Giả định đã tạo "budget" lúc operation bắt đầu.
DeadlineBudget budget =
    new DeadlineBudget(Duration.ofSeconds(3));

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

// Một ít local work có thể đã trôi qua:
performAuthenticationAndRouting();

// Tính lại ngay trước khi forward.
Duration childDuration = budget.childBudget(
    Duration.ofSeconds(2),
    Duration.ofMillis(200)
);

long outgoingMs =
    TimeUnit.NANOSECONDS.toMillis(
        childDuration.toNanos()
    );

if (outgoingMs < 1) {
    throw new IllegalStateException(
        "No deadline budget for child call"
    );
}

HttpRequest child = HttpRequest.newBuilder()
    .uri(URI.create(
        "https://inventory.internal.example/items/SKU-42"
    ))
    .header(
        "X-Operation-Remaining-Ms",
        Long.toString(outgoingMs)
    )
    .timeout(Duration.ofMillis(outgoingMs))
    .GET()
    .build();

HttpResponse<byte[]> result = client.send(
    child,
    HttpResponse.BodyHandlers.ofByteArray()
);
```

**Đây là đoạn code minh họa đặt trong method có `performAuthenticationAndRouting()` do ứng dụng tự định nghĩa, không phải file Java biên dịch độc lập.** Khi sản phẩm thật dùng request/response lớn, cần giới hạn kích thước/streaming thay vì `ofByteArray()` không có cap trước khi tải vào RAM.

### Điểm quan trọng của API Java

- `HttpRequest.Builder.timeout(Duration)` giới hạn **một HTTP request theo semantics thư viện**, không tự bảo đảm deadline cho việc parse sau `send()`, retry ngoài method hay job phía server.
- `HttpClient.Builder.connectTimeout(Duration)` có phạm vi kết nối mới; kết nối keep-alive tái sử dụng có thể không đi qua connect phase mới.
- `HttpTimeoutException` là **exception cục bộ**, không tự là HTTP `408`/`504`.
- `HttpResponse.statusCode()==504` nghĩa đã nhận response `504` thật, khác `HttpTimeoutException`.
- Một `send()` bị timeout/hủy không bảo đảm backend đã rollback; với POST cần đối soát/idempotency.

### Race sát deadline

Sau khi tính `outgoingMs`, có thể có elapsed nhỏ trước khi `client.send()` bắt đầu. Điều đó có thể làm parent mất vài ms ngoài dự kiến. Cần **safety margin**, không thiết kế deadline cứng chính xác đến nanosecond qua các hop network.

## 17. JavaScript Fetch: deadline của thao tác ở browser

Trình duyệt có thể áp một **overall observation/interaction deadline** và mỗi request có signal, nhưng browser **không thể ra lệnh backend commit/rollback** chỉ bằng `AbortController`.

```javascript
async function loadCheckoutQuote({ userSignal } = {}) {
  const totalBudgetMs = 3000;
  const startedAt = performance.now();

  const deadlineSignal = AbortSignal.timeout(totalBudgetMs);
  const signal = AbortSignal.any([
    userSignal ?? new AbortController().signal,
    deadlineSignal
  ]);

  const response = await fetch("/api/checkout/quote", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const type = response.headers.get("Content-Type") ?? "";
  if (!type.toLowerCase().startsWith("application/json")) {
    throw new Error("Unexpected Content-Type");
  }

  const data = await response.json();
  const elapsedMs = performance.now() - startedAt;

  // Ứng dụng kiểm tra elapsed theo contract của UI.
  // DeadlineSignal cũng có thể abort lúc đọc body.
  if (elapsedMs > totalBudgetMs) {
    throw new Error("Quote arrived after UI deadline");
  }

  return data;
}
```

Trong môi trường hỗ trợ, `AbortSignal.timeout()` và `AbortSignal.any()` giúp dừng Fetch/body consumption theo signal. **Nó không tự gửi header budget nội bộ**, không tự chuyển deadline xuyên API Gateway → backend và không rollback một transaction đã commit.

Nếu sản phẩm cho phép client đề nghị timeout, có thể có một **header công khai đã công bố**:

```http
X-Client-Preferred-Timeout-Ms: 3000
```

Gateway **phải validate/clamp** và tạo header **nội bộ đáng tin**. Không để browser tự ghi `X-Operation-Remaining-Ms` rồi coi đó là authority.

### Clock ở browser cũng có giới hạn

`performance.now()` thích hợp đo elapsed trong cùng browser context; không gửi giá trị của nó sang server như timestamp so sánh được. `AbortSignal.timeout` có semantics theo runtime, tab suspension/main-thread scheduling có thể làm thời gian thực tế khác con số nominal. Server luôn cần enforce deadline/resource caps của mình; client timer chỉ bổ sung UX và giải phóng network.

### Redirect và signal

Cùng một `fetch` với signal có thể bao gồm redirect chain do Fetch xử lý theo policy; nhưng nếu code ứng dụng **tự tạo nhiều fetch calls** cho follow-up hoặc retry, cần truyền **một overall deadline** xuyên các calls, không tạo một `AbortSignal.timeout(3000)` mới rồi cho rằng tổng vẫn 3 giây.

## 18. gRPC deadline propagation: một ví dụ chuyên biệt, **không phải mọi HTTP API**

gRPC có khái niệm **deadline** trong RPC contract và giao thức `grpc-timeout`, cùng APIs ở client/server để đọc thời gian còn lại. Trong một số runtime cấu hình đúng, deadline có thể được truyền qua các RPC và server thấy deadline exceeded/cancellation.

Ví dụ về header gRPC:

```http
grpc-timeout: 1500m
```

Trong định dạng `grpc-timeout`, `m` biểu thị **milliseconds**, nên `1500m` là 1.500ms. Đây là **header trong giao thức gRPC**, không phải một header REST chung được mọi HTTP server hiểu. Khác biệt quan trọng:

- Một HTTP REST API **không tự hiểu `grpc-timeout`** chỉ vì chạy HTTP/2.
- Một gRPC service gọi REST downstream vẫn cần **bridge deadline** vào hợp đồng REST.
- Một REST client gọi gRPC backend phải convert từ **remaining budget hợp lệ** sang deadline gRPC với giới hạn local.
- gRPC server có thể thấy deadline exceeded nhưng **tác dụng phụ đã commit vẫn không tự rollback**.
- Không giả định propagation tự hoạt động qua từng language/runtime/interceptor nếu chưa kiểm thử.

### Tracing context không thay cho gRPC deadline

`traceparent` giúp correlate các spans; `grpc-timeout` điều khiển thời gian trong gRPC; hợp đồng custom `X-Operation-Remaining-Ms` của REST điều khiển thời gian ở HTTP services. Ba thứ có thể cùng xuất hiện, nhưng **mỗi thứ có semantics riêng**.

## 19. HTTP/1.1, HTTP/2 và HTTP/3: timeout contract không phụ thuộc framing

**Ngữ nghĩa deadline** là hợp đồng ứng dụng/gateway, không biến đổi chỉ vì version HTTP thay đổi.

| Giao thức | Khả năng liên quan deadline | Điều không nên nhầm |
|---|---|---|
| HTTP/1.1 | Connection/keep-alive; framing Content-Length/chunked; proxy timeout | Connection close ≠ business cancellation |
| HTTP/2 | Multiplex streams; `RST_STREAM` có thể hủy một stream | `RST_STREAM` ≠ HTTP `504` |
| HTTP/3 | QUIC streams; `RESET_STREAM`/`STOP_SENDING` | QUIC reset ≠ gRPC/REST deadline header |
| TLS/HTTPS | Bảo mật hop; có TLS handshake timeout | TLS thành công ≠ response body đầy đủ |

Một call có thể kết thúc bằng:

1. **HTTP response `200`/`503`/`504`** thật, có status và headers.
2. **Client local exception** trước response.
3. **Status `200` đã tới nhưng body bị cắt** vì reset/timeout.
4. **Stream reset** ở HTTP/2/3 không mang HTTP status mới.
5. **Job tiếp tục chạy** dù caller đã bỏ chờ.

Nếu một middleware muốn ghi `http_status`, chỉ ghi giá trị thật sự đã được gửi/nhận ở hop tương ứng; không map mọi `TimeoutException` thành `504` trong log client.

## 20. Java HttpServer localhost: minh họa truyền budget qua hai hop

Ta dựng một **gateway và backend giả lập trong cùng chương trình Java 17**, chỉ nghe trên `127.0.0.1`:

- `GET /edge?workMs=...&budgetMs=...`: mô phỏng gateway nhận request từ client; **clamp requested budget**, tiêu một ít thời gian, tính remaining rồi gọi HTTP tới backend.
- `GET /backend?workMs=...`: mô phỏng service **hợp tác** kiểm tra budget nội bộ theo các checkpoint.
- `GET /legacy?workMs=...`: mô phỏng service **không quan tâm deadline**, cứ ngủ rồi cố gửi response.
- Gateway trả **HTTP `504` thật** khi lời gọi upstream bị local `HttpTimeoutException`, vì nó đang đóng vai trò gateway chờ upstream quá lâu.

**Đây là demo học tập trên loopback, không dùng để xử lý dữ liệu production.** Một process có nhiều contexts chỉ minh họa logic budget giữa hai HTTP exchanges; ở hệ thống thật mỗi hop chạy trên máy/instance khác và cần mTLS, tracing, policy.

### Code `DeadlineGatewayDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.Executors;

public final class DeadlineGatewayDemo {
    private static final String BASE =
        "http://127.0.0.1:8098";

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    static final class Budget {
        final long startedNanos = System.nanoTime();
        final long allowedNanos;

        Budget(long milliseconds) {
            // Chỉ dùng sau validation/clamp: 1 <= ms <= 4000.
            this.allowedNanos = milliseconds * 1_000_000L;
        }

        long leftMs() {
            long elapsed = System.nanoTime() - startedNanos;
            return Math.max(
                0L, (allowedNanos - elapsed) / 1_000_000L
            );
        }
    }

    static long number(
            URI uri, String name, long fallback) {
        String raw = uri.getRawQuery();
        if (raw == null) return fallback;

        for (String pair : raw.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2
                    && parts[0].equals(name)) {
                return Long.parseLong(parts[1]);
            }
        }
        return fallback;
    }

    static void reply(
            HttpExchange x,
            int status,
            String contentType,
            String body) throws IOException {
        byte[] bytes =
            body.getBytes(StandardCharsets.UTF_8);

        x.getResponseHeaders().set(
            "Content-Type", contentType
        );
        x.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );

        x.sendResponseHeaders(status, bytes.length);
        try (var out = x.getResponseBody()) {
            out.write(bytes);
        }
    }

    static void handleEdge(HttpExchange x)
            throws IOException, InterruptedException {

        if (!"GET".equals(x.getRequestMethod())) {
            reply(x, 405, "text/plain", "GET required");
            return;
        }

        final long requestedMs;
        final long workMs;
        final long legacy;

        try {
            requestedMs = number(
                x.getRequestURI(), "budgetMs", 2500
            );
            workMs = number(
                x.getRequestURI(), "workMs", 500
            );
            legacy = number(
                x.getRequestURI(), "legacy", 0
            );
        } catch (NumberFormatException badInput) {
            reply(x, 400, "text/plain",
                "Invalid query number");
            return;
        }

        if (requestedMs <= 0
                || workMs < 0 || workMs > 4000
                || (legacy != 0 && legacy != 1)) {
            reply(x, 400, "text/plain",
                "Invalid query range");
            return;
        }

        // Edge chốt budget từ hint đã validate/clamp.
        // Bỏ qua mọi inbound X-Operation-Remaining-Ms:
        // client bên ngoài KHÔNG sở hữu header nội bộ.
        long overallMs = Math.min(requestedMs, 4000);
        Budget budget = new Budget(overallMs);

        // Mô phỏng auth/routing; thời gian này CŨNG tiêu budget.
        Thread.sleep(150);

        long remaining = budget.leftMs();
        long childMs = Math.min(
            1500, remaining - 300
        );

        // Dành 300ms cho response path/overhead.
        if (childMs < 1) {
            reply(x, 503, "application/problem+json",
                "{\"type\":\"about:blank\","
                + "\"title\":\"Service Unavailable\","
                + "\"detail\":\"Insufficient operation budget\"}");
            return;
        }

        String path = legacy == 1 ? "/legacy" : "/backend";
        URI uri = URI.create(
            BASE + path + "?workMs=" + workMs
        );

        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .header(
                "X-Operation-Remaining-Ms",
                Long.toString(childMs)
            )
            // Chừa một khoảng để gateway đóng gói reply.
            .timeout(Duration.ofMillis(
                Math.min(
                    remaining - 100, childMs + 200
                )
            ))
            .GET()
            .build();

        System.out.println(
            "Edge budget=" + overallMs
            + " remaining=" + remaining
            + " forwarded=" + childMs
        );

        try {
            HttpResponse<String> upstream = CLIENT.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            // Demo response rất nhỏ. Production phải giới hạn
            // response size và parse Content-Type.
            int status = upstream.statusCode();
            reply(
                x,
                status,
                status == 200
                    ? "application/json"
                    : "application/problem+json",
                upstream.body()
            );

        } catch (HttpTimeoutException timeout) {
            // Đây là GATEWAY chờ upstream quá lâu.
            // Chỉ trong tình huống này demo tạo HTTP 504.
            reply(x, 504, "application/problem+json",
                "{\"type\":\"about:blank\","
                + "\"title\":\"Gateway Timeout\","
                + "\"detail\":\"Upstream exceeded local wait\"}");

        } catch (IOException networkFailure) {
            // Mapping 502 ở đây là policy của gateway demo.
            reply(x, 502, "application/problem+json",
                "{\"type\":\"about:blank\","
                + "\"title\":\"Bad Gateway\"}");
        }
    }

    static void handleDownstream(
            HttpExchange x, boolean cooperative)
            throws IOException, InterruptedException {

        if (!"GET".equals(x.getRequestMethod())) {
            reply(x, 405, "text/plain", "GET required");
            return;
        }

        final long workMs;
        try {
            workMs = number(
                x.getRequestURI(), "workMs", 500
            );
        } catch (NumberFormatException badInput) {
            reply(x, 400, "text/plain",
                "Invalid workMs");
            return;
        }

        if (workMs < 0 || workMs > 4000) {
            reply(x, 400, "text/plain",
                "workMs out of range");
            return;
        }

        // Chỉ hợp lệ ở demo localhost hoặc kênh nội bộ
        // đã xác thực. Không tin deadline từ caller công khai.
        String incoming = x.getRequestHeaders()
            .getFirst("X-Operation-Remaining-Ms");

        long incomingMs;
        try {
            incomingMs = incoming == null
                ? 1000 : Long.parseLong(incoming);
        } catch (NumberFormatException badInput) {
            reply(x, 400, "text/plain",
                "Invalid internal budget");
            return;
        }

        if (incomingMs <= 0) {
            reply(x, 503, "application/problem+json",
                "{\"title\":\"Service Unavailable\"}");
            return;
        }

        Budget budget = new Budget(
            Math.min(incomingMs, 1500)
        );

        if (!cooperative) {
            // Service cũ không kiểm tra lại deadline.
            // Caller có thể rời đi khi nó vẫn đang ngủ.
            Thread.sleep(workMs);
        } else {
            long worked = 0;

            while (worked < workMs) {
                long piece = Math.min(50, workMs - worked);
                Thread.sleep(piece);
                worked += piece;

                if (budget.leftMs() == 0) {
                    // 503 ở đây là CHÍNH SÁCH API demo
                    // cho một origin không thể hoàn tất
                    // trong budget, không phải HTTP rule.
                    reply(x, 503, "application/problem+json",
                        "{\"type\":\"about:blank\","
                        + "\"title\":\"Service Unavailable\","
                        + "\"detail\":\"Work budget expired\"}");
                    return;
                }
            }
        }

        reply(x, 200, "application/json",
            "{\"state\":\"DONE\","
            + "\"workMs\":" + workMs + "}");
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8098), 0
        );

        server.createContext("/edge", x -> {
            try {
                handleEdge(x);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                try {
                    reply(x, 503, "text/plain",
                        "Edge interrupted");
                } catch (IOException ignored) {
                    // Caller có thể đã đóng connection.
                }
            } finally {
                x.close();
            }
        });

        server.createContext("/backend", x -> {
            try {
                handleDownstream(x, true);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                System.err.println(
                    "Backend response delivery failed: "
                    + e.getClass().getSimpleName()
                );
            } finally {
                x.close();
            }
        });

        server.createContext("/legacy", x -> {
            try {
                handleDownstream(x, false);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } catch (IOException e) {
                System.err.println(
                    "Legacy response delivery failed: "
                    + e.getClass().getSimpleName()
                );
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(8)
        );
        server.start();

        System.out.println(
            "Demo http://127.0.0.1:8098/edge"
        );
        // Dừng bằng Ctrl+C sau bài thử.
    }
}
```

### Vì sao có ba endpoint?

| Endpoint | Mục đích học tập |
|---|---|
| `/edge` | Chốt budget, trừ elapsed, giữ response margin, truyền header nội bộ và tạo 504 khi upstream timeout |
| `/backend` | Kiểm tra deadline ở các checkpoint và trả lỗi theo contract nếu không thể hoàn tất |
| `/legacy` | Minh họa backend **có thể vẫn chạy** khi caller/gateway đã hết hạn và hủy chờ |

### Điều demo cố ý không thực hiện

- Không có auth, mTLS, rate limiting, header integrity hay server-to-server trust boundary thực.
- Không có database, idempotency, queue, durable job hoặc giao dịch nghiệp vụ.
- Không có cancellation propagation chủ động từ `HttpTimeoutException` sang thread `/legacy`. Legacy có thể tiếp tục ngủ rồi phát hiện socket đã đóng khi ghi.
- Chỉ chạy trên loopback, không được coi `budgetMs` ngoài Internet là chính sách đáng tin. Production phải đặt budget tại gateway theo route/tenant.
- Số ms từ header là relative budget tại lúc edge gửi; thời gian network trên đường truyền thực tế chưa được trừ chính xác. Demo dùng loopback để giảm sai số, nhưng contract production vẫn cần margin và local caps.
- `Thread.sleep`, fixed thread pool và response buffering ở đây không thể scale thành service hàng chục nghìn requests; demo chỉ chứng minh mechanics.
- Tùy timing, service cooperative có thể trả `503` nhưng gateway local timeout trước khi kịp nhận body; **race gần deadline là hiện tượng thật**, cần biên an toàn.
- Code source-file mode dùng JDK 17+ module `jdk.httpserver`.

## 21. Thực hành `curl` trên demo deadline

Chạy ở terminal A:

```bash
java --add-modules jdk.httpserver DeadlineGatewayDemo.java
```

Dùng terminal B để thử ba tình huống. Các lệnh chỉ gọi `127.0.0.1`.

### A. Đủ ngân sách: downstream hoàn tất trước hạn

```bash
curl --silent --show-error --include \
  --max-time 5 \
  --write-out '\nhttp=%{http_code} exit=%{exitcode} total=%{time_total}s\n' \
  'http://127.0.0.1:8098/edge?budgetMs=2000&workMs=400'
```

Kỳ vọng trong điều kiện localhost ổn định:

- Edge clamp/cấp budget tổng 2.000ms.
- Trừ khoảng 150ms mô phỏng auth/routing.
- Child được cấp giới hạn không quá 1.500ms và margin.
- `/backend` hoàn tất sau khoảng 400ms.
- Edge thường trả `200 OK` với JSON `state=DONE`.

### B. Service hợp tác với deadline, hết budget xử lý

```bash
curl --silent --show-error --include \
  --max-time 5 \
  'http://127.0.0.1:8098/edge?budgetMs=1200&workMs=1800'
```

Edge còn ít thời gian và chỉ truyền khoảng vài trăm ms cho child. Backend cooperative kiểm tra `budget.leftMs()` ở mỗi chunk 50ms; khi hết, nó trả một response lỗi theo **policy demo**.

Thông thường client có thể nhận `503 Service Unavailable` từ backend được gateway chuyển về. Nhưng do network/response margin/scheduling, gateway có thể hết local timeout trước rồi trả `504 Gateway Timeout`. **Không dùng con số output của một lần chạy như bảo đảm cứng**: cần xem log `Edge budget / remaining / forwarded` và status thực nhận.

### C. Service không tuân deadline, gateway tự hết hạn

```bash
curl --silent --show-error --include \
  --max-time 5 \
  'http://127.0.0.1:8098/edge?budgetMs=1200&workMs=2500&legacy=1'
```

`/legacy` cố ngủ 2.500ms, trong khi edge chỉ chờ một phần của budget 1.200ms. Edge có thể ném `HttpTimeoutException` khi gọi upstream và **tạo HTTP `504`** để trả cho curl.

**Nguyên nhân:** edge đóng vai trò gateway chờ upstream quá lâu. `504` ở đây **khác** tình huống curl tự hết hạn `--max-time`.

### D. Client tự hết thời gian trước gateway

```bash
curl --silent --show-error \
  --max-time 0.3 \
  --write-out 'curl_exit=%{exitcode} http=%{http_code}\n' \
  'http://127.0.0.1:8098/edge?budgetMs=2000&workMs=1200'
```

Client có thể hết hạn sau 300ms **trước khi edge/backend hoàn tất**. Curl thường báo **exit 28** và có thể `http=000` nếu chưa nhận status. Đây là timeout **của curl**, không tự là HTTP `408`/`504`. Backend vẫn có thể tiếp tục đến lúc nhận được cancel hoặc tự hết budget.

### E. Giả mạo header nội bộ từ client

```bash
curl --silent --show-error --include \
  --header 'X-Operation-Remaining-Ms: 3600000' \
  'http://127.0.0.1:8098/edge?budgetMs=1000&workMs=300'
```

Edge của demo **không dùng** giá trị header `3600000` từ client; nó chỉ lấy `budgetMs` đã validate/clamp, rồi tạo header nội bộ mới khi gọi `/backend`. Trong production, đừng tin cả `budgetMs` như quyền điều khiển tài nguyên vô hạn; demo dùng tham số đó chỉ để học, còn gateway thật cần policy theo route/tenant.

### Quan sát curl exit code khác HTTP status

| Curl kết quả | Ý nghĩa |
|---|---|
| `exit=0 http=200` | Có response 200 hoàn chỉnh theo curl |
| `exit=0 http=503` | Có HTTP 503 thật; curl mặc định có thể exit 0 với 5xx |
| `exit=0 http=504` | Có HTTP 504 thật do gateway tạo |
| `exit=28 http=000` | Curl local timeout trước khi có status phù hợp |
| `exit=28 http=200` | Có thể đã nhận headers 200 rồi timeout body |
| `exit=22 http=504` | Curl bật fail-on-HTTP-status thích hợp và nhận 504 |
| `exit=18 http=200` | Có thể transfer body không đủ theo framing |

`http=000` **không phải HTTP status code**. `--max-time` giới hạn curl transfer, không chỉnh timeout của gateway hoặc service. Dùng `--fail-with-body` nếu muốn curl nonzero khi gặp nhiều HTTP 4xx/5xx, nhưng nó **không thay thế** việc phân loại transport error và response status riêng.

## 22. JavaScript, Java và gateway phải có cùng **budget ownership**

Để một hệ thống có ngữ nghĩa rõ ràng, nên tách **ai đặt deadline** và **ai thực thi**.

| Thành phần | Trách nhiệm chính |
|---|---|
| Browser/mobile | UX deadline, AbortSignal, dừng chờ khi user rời đi |
| Public ingress/gateway | Xác thực, clamp client hint, tạo trusted overall budget và trace |
| Service A | Đo remaining bằng local monotonic clock, giữ margin, forward budget nhỏ hơn |
| Service B | Áp remaining vào HTTP/DB/queue operations, kiểm tra cancellation an toàn |
| Database driver | Query/lock timeout và cancellation theo semantics driver |
| Worker async | Deadline riêng theo job contract, không tự dùng lại caller HTTP timeout |
| Observability | Correlate timestamps/span/operation ID, ghi remaining và lý do kết thúc |

### Header không phải cơ chế enforce

Một hệ thống có thể chuyển `X-Operation-Remaining-Ms: 500` qua 10 hop mà **không hop nào dùng nó** để đặt timeout. Khi đó deadline **không có hiệu lực**, chỉ là metadata.

Ngược lại, một service có thể **enforce local cap 500ms** nhưng không forward giảm dần. Upstream vẫn có thể trải qua nhiều khoảng 500ms nối tiếp vượt budget tổng.

Muốn đúng cần **cả hai**: contract **truyền** và logic **áp dụng/đo lại/cleanup** ở từng hop.

### Response đã gửi một phần thì sao?

Nếu gateway đã chuyển `200 OK` và body bytes xuống client, rồi deadline hết khi đang streaming, gateway không thể hồi tố đổi status thành `504` trong cùng response. Client có thể nhận `200` + truncated body/stream reset.

Không tự “chữa” tình huống này bằng cách tăng deadline ở hop cuối; phải thiết kế deadline bao gồm response body transfer, áp giới hạn response size/streaming protocol và phát hiện incomplete body đúng HTTP framing.

## 23. Tracing: quan sát budget và sự kiện ở từng hop

Ví dụ telemetry minh họa (không phải HTTP headers chuẩn):

```text
trace_id=tr-874
operation_id=quote-874
route=/checkout/quote
overall_budget_ms=3000
hop=gateway
elapsed_ms=180
remaining_before_forward_ms=2820
outbound_budget_ms=2500
response_status=200
response_body_complete=true
```

Một span của Pricing:

```text
trace_id=tr-874
hop=pricing
inbound_budget_ms=2500
queue_wait_ms=140
local_compute_ms=260
remaining_before_inventory_ms=2100
inventory_timeout_ms=1700
call_result=http_200
```

Một timeout do gateway:

```text
trace_id=tr-875
hop=gateway
upstream=pricing
remaining_before_call_ms=800
upstream_timeout_ms=650
failure_kind=upstream_response_timeout
http_status_sent_to_client=504
upstream_business_state=unknown
```

**Các con số phải được đo, không được ghi thành giả định.** Ví dụ `inbound_budget_ms` là thời gian được công bố khi hop nhận header; nó không nhất thiết trùng remaining lý tưởng của client sau network transit.

### Field nên log và cảnh báo

| Field / metric | Công dụng |
|---|---|
| `trace_id` / `operation_id` | Ghép các service và retries cùng ý định |
| `overall_budget_ms` tại ingress | Policy gốc theo route/tenant |
| `remaining_at_receive_ms` | Hop nhận bao nhiêu budget |
| `remaining_before_downstream_ms` | Đã tiêu bao nhiêu trước khi forward |
| `outbound_budget_ms` | Có giảm dần và dành margin không |
| `queue_wait_ms` | Budget có bị mất trong queue |
| `connect_ms` / `ttfb_ms` / `body_read_ms` | Pha nào chiếm thời gian |
| `retry_attempt` / `backoff_ms` | Retry có cấp lại budget không |
| `deadline_exceeded_stage` | DNS/connect/TLS/queue/DB/upstream/body/parse |
| `http_status_received` + `http_status_sent` | Phân biệt status thật và lỗi local |
| `exception_class` / `cancel_reason` | Lý do dừng của từng hop |
| `upstream_commit_state` | Tác dụng nghiệp vụ đã xảy ra chưa |
| `budget_violation_count` | Service nào chạy quá deadline đã nhận |
| `client_aborted_requests` | Hủy phía caller có được giải phóng resources không |

**Không cộng các duration span lồng nhau**. Một trace client→gateway→Pricing→DB có các span chạy bao nhau; sử dụng critical path/waterfall. Với fan-out song song, tổng duration các child có thể lớn hơn elapsed toàn thao tác mà không vi phạm deadline.

### Bảo mật telemetry

Không ghi raw `Authorization`, cookie, API key, payment card, body chứa PII hoặc full query chứa credential. Các field budget thường ít nhạy cảm hơn nhưng vẫn có thể tiết lộ policy/service capacity; không cho untrusted user điều khiển log cardinality vô hạn qua header.

## 24. Hợp đồng deadline giữa các team: cần ghi ra giấy trước khi triển khai

Khi nhiều team sở hữu gateway, Java services, database, gRPC worker và frontend, một “header timeout” không đủ làm giao diện giữa các đội. Một bản hợp đồng kỹ thuật nên mô tả:

| Mục trong contract | Quy tắc minh họa |
|---|---|
| Operation | `GET /checkout/quote`, đồng bộ, cần JSON đủ body trước hạn |
| Ingress policy | Default 3.000ms, max 5.000ms, clamp theo tenant/route |
| Public client hint | `X-Client-Preferred-Timeout-Ms`; chỉ là đề nghị |
| Trusted internal header | `X-Operation-Remaining-Ms`; integer milliseconds |
| Trust boundary | Ingress strip header nội bộ từ Internet, mTLS/internal auth |
| Clock | Mỗi process đo elapsed bằng local monotonic clock |
| Budget propagation | Chuyển `remaining - margin`, không bao giờ cấp tăng |
| Rounding | Làm tròn xuống ms, 0 là expired |
| Missing header | Fallback theo route/service cap, ghi contract violation |
| Invalid/oversized | Reject hoặc clamp theo chính sách được công bố |
| Per-hop local cap | Ví dụ Pricing 1.500ms, Inventory 800ms |
| Queue waiting | Tính vào deadline; không reset khi task được worker nhận |
| Retries | Bounded attempts/backoff/jitter, cùng overall deadline |
| Fan-out | Child branch deadline ≤ parent; partial result theo contract |
| Cancellation | Best effort; không tự rollback commit |
| Response completion | Đủ body và parse/validate trong phạm vi workflow |
| Error mapping | 408 vs 504 vs local timeout, Problem Details |
| Streaming | Quy định budget là tới headers, đủ body hay stream lifetime |
| Async jobs | `202` + job ID, worker execution deadline riêng |
| Tracing | Log ingress budget, remaining, outbound budget, failure stage |
| Security | Header policy không do untrusted caller kiểm soát |
| Testing | Có ca caller sớm hạn, downstream chậm, retry, clock skew |

### Một điều khoản mẫu bằng lời

> Với `GET /checkout/quote`, ingress cấp tối đa 3.000ms từ khi chấp nhận request đến khi server hoàn tất response. Mỗi hop tính budget còn lại bằng monotonic clock cục bộ, không tin header nội bộ từ client công khai, trừ chi phí đã tiêu và margin trước khi gọi downstream. Hop không đủ budget phải trả sớm/fallback theo contract, không mở công việc đắt tiền chỉ vì timeout cục bộ có thể đặt dài hơn. Một status `504` chỉ được ghi khi gateway thực sự tạo/trả response 504; caller local timeout không tự là HTTP status.

Đây là **ví dụ điều khoản**, không phải chuẩn HTTP universal. Một dịch vụ streaming hoặc batch có thể cần phạm vi deadline khác; điều đó phải được làm rõ.

### Cần thống nhất cách xử lý khi mất một hop

Nếu service A chuyển header nhưng service B bỏ qua, service C không thể biết A/B đã dùng bao nhiêu budget trong thời gian request bị queue và truyền. Vấn đề không thể được sửa đơn thuần bằng cách C đọc một số còn lại do A gửi từ trước. Cần **đọc lại và giảm tại từng hop**, đồng thời có fallback hard cap khi không nhận metadata hợp lệ.

## 25. Ma trận kiểm thử deadline propagation

Chỉ thực hiện thử nghiệm trên loopback, staging hoặc môi trường được phép. Đừng cố tạo quá tải, giữ connection hay ngắt dịch vụ thật để kiểm tra deadline.

| Ca | Tình huống | Điều cần xác minh |
|---|---|---|
| **A. Sớm hơn deadline** | Child hoàn tất nhanh | Response thành công đầy đủ, budget giảm hợp lệ |
| **B. Header không có ở ingress** | Client không gửi hint | Gateway dùng default, không đợi vô hạn |
| **C. Header giả mạo** | Public client gửi internal budget 1h | Gateway strip/overwrite, không tin |
| **D. Header âm/không phải số** | `-5`, `abc`, overflow | Reject/clamp đúng policy, không cấp budget vô hạn |
| **E. Deadline hết trước khi gọi** | Parent có 0ms | Không gọi downstream; fallback/error được định nghĩa |
| **F. Queue chờ lâu** | Request nằm chờ 1s | Remaining giảm trong queue, không reset lúc handler start |
| **G. Local cap nhỏ hơn inbound** | R=2s, service cap=700ms | Child timeout ≤cap sau margin |
| **H. Local cap lớn hơn inbound** | R=500ms, cap=5s | Child timeout không được >remaining |
| **I. Retry có backoff** | Attempt 1 tiêu 1,4s | Attempt 2 chỉ dùng remaining trừ backoff |
| **J. Retry POST có side effect** | POST timeout sau khi server commit | Không phát lại mù; idempotency/reconciliation |
| **K. Fan-out song song** | Ba nhánh có timeout khác nhau | Nhánh nào cũng tuân parent deadline; partial policy |
| **L. Gateway timeout upstream** | Child không trả response kịp | Gateway có thể tạo HTTP 504 thật trước headers |
| **M. Local client timeout trước gateway** | Curl `--max-time 0.3` | Curl exit 28, không tự HTTP 504 |
| **N. Response body cắt** | HTTP 200 rồi stream reset | Body incomplete, không đánh success chỉ vì status |
| **O. UTC clock skew** | B clock nhanh hơn A | Absolute deadline handling theo skew policy |
| **P. Relative budget trên mạng chậm** | Transit 200ms | Không được nghĩ header ở receiver còn nguyên budget lý tưởng |
| **Q. Cache hit/304** | Không cần gọi origin | Không tiêu child budget vô ích; response/cache hợp lệ |
| **R. Redirect chain** | Nhiều redirect | Overall deadline không reset qua redirects |
| **S. Connection reuse** | Keep-alive HTTP/2 | Local connect timeout không thay overall deadline |
| **T. gRPC → REST bridge** | gRPC deadline sang custom REST header | Convert đúng đơn vị, clamp và propagate |
| **U. REST → gRPC bridge** | Relative budget sang grpc timeout | Có contract, không nhầm với HTTP 408/504 |
| **V. `202 Accepted`** | Submit xong, job chạy phút | Submit deadline không bị áp cứng cho worker độc lập |
| **W. Người dùng hủy** | Abort Fetch | Caller ngừng chờ; commit state cần kiểm tra riêng |
| **X. Overload** | Thread/DB pool đầy | Admission/rate limit, giữ overall budget, không queue vô hạn |
| **Y. Streaming** | Headers tới sớm, body kéo dài | Contract về thời điểm complete và idle/total caps |
| **Z. Rolling deploy** | Service restart giữa request | Caller có lỗi transport hợp lệ; operation ID để trace/recovery |

### Cách đánh giá kết quả

Đối với mỗi ca, kiểm tra **tối thiểu bốn tín hiệu**:

1. **Remaining budget tại từng hop** có giảm sau khi tiêu thời gian không?
2. **Timeout hiệu lực** của connect/HTTP/DB/queue có tuân local cap và parent deadline không?
3. **HTTP response status thật** và **exception cục bộ** đã được phân biệt chưa?
4. **Trạng thái nghiệp vụ** (commit, result, job) có được ghi/đối soát độc lập với việc caller ngừng chờ không?

Một bài test chỉ kiểm tra “curl trả 504” chưa đủ: nếu 504 do gateway trả trước khi upstream xử lý, kết quả khác hẳn nếu upstream đã commit nhưng gateway không nhận response.

## 26. Những sai lầm thiết kế thường gặp

| Sai lầm | Vì sao sai | Cách làm đúng |
|---|---|---|
| Mỗi service `timeout=3s` rồi tổng vẫn 3s | Timeout reset theo hop | Một overall budget, propagate remaining |
| Dùng `System.nanoTime()` gửi qua network | Monotonic origin khác nhau giữa machines | Chỉ dùng nội bộ; truyền relative/UTC có contract |
| Dùng UTC timestamp mà không xét clock skew | Service nhanh/chậm giờ gây expiry giả | Clock sync, local caps và skew policy |
| Copy nguyên budget inbound qua các hop | Không trừ elapsed | Tính lại ngay trước mỗi call |
| Trừ thời gian queue hai lần | Budget quá ngắn không cần thiết | Phân biệt elapsed đã tiêu và margin tương lai |
| Cho client tự tăng budget nội bộ | Giữ tài nguyên lâu, DOS risk | Ingress strip/clamp theo trust policy |
| Header có nghĩa tự áp timeout | Metadata không enforce resource | HTTP/DB/queue local timeouts + cancellation |
| `traceparent` = deadline | Trace chỉ định danh span | Header/deadline contract riêng |
| `Retry-After` = deadline | Retry hint không quy định overall budget | Parse rồi so với remaining |
| `grpc-timeout` là chuẩn REST chung | Chỉ thuộc gRPC protocol | Bridge có explicit mapping |
| Timeout headers nghĩa body đã đủ | Body có thể stream lâu/đứt giữa chừng | Deadline completion + body integrity |
| Tăng timeout proxy đến vô hạn | Giữ nhiều resources và tail latency | Bounded wait/concurrency/queue |
| `proxy_read_timeout` là tổng deadline | Nhiều proxy đo idle giữa reads | Phân biệt per-phase và total |
| Retry mọi lỗi trước khi hết hạn | POST có thể đã commit, tải tăng | Safe/idempotent semantics + quota |
| Đặt deadline mới cho mỗi retry | Vượt overall SLO | Remaining chung qua attempts |
| Hedge POST thanh toán | Có thể tạo double charge | Chỉ hedge operations an toàn theo contract |
| Cho worker async cùng timeout 3s của POST | Job dài bị hủy nhầm | `202` + job deadline riêng |
| Client Abort = server rollback | Cancellation best effort | Operation state/reconciliation |
| HTTP 408 = client response wait lâu | 408 là server nhận request chưa hoàn chỉnh | Phân biệt caller timeout và 408 |
| HTTP 504 = mọi timeout | 504 là gateway upstream timeout response | Chỉ ghi 504 khi có HTTP response thật |
| Stream reset = HTTP 504 | Tín hiệu protocol khác tầng | Log transport/stream signal riêng |
| Proxy đã gửi 200 rồi đổi thành 504 | HTTP status đã gửi không hồi tố | Đánh body incomplete/stream reset |
| Không để margin cho response về | Child chiếm hết parent budget | Reserve headroom |
| Chỉ log total latency client | Không biết timeout tại hop nào | Trace, remaining, failure stage |
| Không xác thực deadline trên ingress | Untrusted input điều khiển policy | Verify + clamp + internal transport |

## 27. Bài tập tự kiểm tra

**Câu 1.** Gateway có overall budget 3 giây. Gateway tiêu 600ms rồi gọi service A, A tiêu thêm 400ms trước khi gọi B. Nếu bỏ qua transit, còn tối đa bao nhiêu trước khi gọi B?

**Đáp án:** Khoảng `3000-600-400=2000ms`, còn phải dành margin cho response/network/parse; không được cấp B đủ 3 giây mới.

**Câu 2.** `HttpRequest.Builder.timeout(Duration.ofSeconds(3))` ở từng hop có bảo đảm toàn chuỗi microservices hoàn tất trong 3 giây không?

**Đáp án:** Không. Đó là timeout của một request theo Java API, không tự propagate overall deadline sang các calls tiếp theo.

**Câu 3.** Vì sao không gửi `System.nanoTime()` trực tiếp trong header rồi so ở service B?

**Đáp án:** Giá trị monotonic chỉ so sánh có nghĩa trong cùng tiến trình/nguồn clock thích hợp; giữa máy không chia sẻ mốc chung.

**Câu 4.** Absolute deadline UTC luôn chính xác tuyệt đối giữa hai máy không?

**Đáp án:** Không. Clock skew/NTP điều chỉnh có thể làm server tính remaining quá ngắn hoặc dài, cần contract và local caps.

**Câu 5.** `X-Operation-Remaining-Ms` trong bài có phải một header HTTP chuẩn mọi server phải hiểu không?

**Đáp án:** Không. Đây là header nội bộ **tự thiết kế**; phải thống nhất tên, đơn vị, semantics, trust boundary, validation và propagation.

**Câu 6.** Client công khai gửi internal header với budget 1 giờ. Gateway nên tin không?

**Đáp án:** Không. Strip/overwrite header không tin cậy và xác lập policy theo route/tenant; nếu cho caller chọn timeout thì dùng hint riêng có clamp.

**Câu 7.** Nhận header `remainingMs=500`, service tiêu 300ms xử lý rồi chuyển nguyên `500` cho downstream. Sai ở đâu?

**Đáp án:** Đã cấp lại 300ms đã tiêu. Phải đo lại monotonic elapsed và chuyển tối đa 200ms trừ margin còn cần.

**Câu 8.** Parent còn 900ms, local cap 2.000ms và response margin 150ms. Child budget tối đa khoảng bao nhiêu nếu không tính chi phí khác?

**Đáp án:** Khoảng `min(900,2000)-150=750ms`, không phải 2.000ms.

**Câu 9.** Retry lần đầu tiêu 1.400ms trong 3.000ms, backoff 300ms. Attempt sau được nhận 3.000ms mới không?

**Đáp án:** Không. Còn khoảng 1.300ms trước margin/overhead; attempts dùng chung deadline tổng.

**Câu 10.** `Retry-After: 5` khi budget chỉ còn 500ms có nghĩa caller phải đợi 5 giây trong cùng operation không?

**Đáp án:** Không. Retry-After là hint theo HTTP/context; phải xét deadline, có thể dừng, fallback hoặc workflow async.

**Câu 11.** Một API gateway trả `504` khi chờ Pricing quá hạn. Có thể kết luận Pricing chưa commit gì không?

**Đáp án:** Không. Pricing có thể đã xử lý/commit mà response không đến gateway đúng hạn.

**Câu 12.** Java client ném `HttpTimeoutException` nhưng không có HTTP response. Có nên log `http_status=504` không?

**Đáp án:** Không. Ghi local timeout/exception và `http_status` không có dữ liệu; 504 chỉ là HTTP status nếu thật sự được gửi/nhận.

**Câu 13.** `408 Request Timeout` có phải mã HTTP dành cho mọi trường hợp server xử lý DB quá lâu không?

**Đáp án:** Không. 408 liên quan server chưa nhận đủ request message đúng hạn.

**Câu 14.** Trong một fan-out có ba calls chạy song song, có phải tổng deadline bằng tổng ba timeout không?

**Đáp án:** Không. Các nhánh chia sẻ parent deadline; tổng latency thường bị chi phối bởi critical path, cần riêng caps/margin.

**Câu 15.** Proxy có `proxy_read_timeout 20s`. Nó có luôn là hard total deadline 20s cho mọi request không?

**Đáp án:** Không. Với NGINX, proxy_read_timeout thường đo khoảng giữa các lần đọc upstream. Cần total deadline riêng khi contract yêu cầu.

**Câu 16.** Tại sao một response `200 OK` có thể vẫn là lỗi truyền tải?

**Đáp án:** Status headers có thể đã tới, nhưng body có thể bị timeout/reset, thiếu byte hoặc JSON chưa parse được. Cần kiểm tra body completion.

**Câu 17.** `traceparent` có tự buộc JDBC query timeout theo overall deadline không?

**Đáp án:** Không. Trace context dùng quan sát; phải chuyển và áp dụng deadline vào DB driver/statement/transaction policy riêng.

**Câu 18.** `grpc-timeout: 1500m` có thể dùng làm deadline chung cho mọi REST endpoint không?

**Đáp án:** Không. Đây là format của giao thức gRPC, với `m` là milliseconds; REST chỉ hiểu nếu có bridge/contract explicit.

**Câu 19.** Request được enqueue 2 giây rồi handler mới chạy. Khi bắt đầu handler có nên dùng nguyên inbound budget 3 giây không?

**Đáp án:** Không. Queue time đã tiêu ngân sách, handler phải dùng remaining tính từ lúc request/operation bắt đầu.

**Câu 20.** User đóng trình duyệt trong khi `POST /payments` đang xử lý. Hệ thống có chắc rollback không?

**Đáp án:** Không. Abort/timeout của caller không bảo đảm transaction/PSP rollback; cần idempotency key và reconciliation.

**Câu 21.** `POST /report-jobs` được nhận thành `202 Accepted`, worker chạy 4 phút. Có nên buộc worker cũng hết hạn sau 3 giây vì HTTP submit timeout 3 giây?

**Đáp án:** Không nếu contract là job bất đồng bộ độc lập. Worker dùng job execution deadline riêng; submit status và operation status phải tách biệt.

**Câu 22.** Khi clock ở server B chạy nhanh hơn A một giây, chọn deadline lớn hơn hai giá trị header để tránh báo timeout sớm có an toàn không?

**Đáp án:** Không. Chọn giá trị lớn hơn có thể vi phạm parent deadline. Cần precedence, skew policy, local caps và fail-safe.

**Câu 23.** Vì sao phải để response margin khi gọi downstream?

**Đáp án:** Vì sau khi child trả về, parent còn cần truyền response, encode/parse/validate hoặc tổng hợp kết quả. Dùng hết remaining cho child sẽ khiến overall operation trễ.

**Câu 24.** Nếu một service nhận header deadline hợp lệ nhưng không đặt timeout cho network/DB và không kiểm tra lại trước queue work, propagation có tác dụng gì?

**Đáp án:** Hầu như chỉ làm metadata. Cần enforcement ở pha phù hợp và cleanup/recovery để deadline có hiệu lực.

**Câu 25.** Nếu gateway đã gửi `200` và 30% body rồi upstream hết deadline, có thể đổi status thành `504` trên cùng response không?

**Đáp án:** Không. Status đã được gửi; downstream nhận body lỗi/truncated hoặc stream reset, cần báo incomplete.

**Câu 26.** Một cache trả `304 Not Modified`. Có nghĩa caller có thể bỏ deadline cho tất cả bước còn lại không?

**Đáp án:** Không. 304 không có body mới nhưng client vẫn cần dùng cached representation hợp lệ và hoàn tất thao tác trong budget.

## Ghi nhớ

- **Timeout là khoảng chờ của một pha/lời gọi; deadline là mốc giới hạn của một thao tác tổng.** Nhiều timeout cục bộ bằng nhau không tạo nên một overall deadline.
- **Một overall budget phải giảm theo thời gian** và được tái tính trước downstream call, sau queue wait và qua retries/redirects; không cấp lại từ đầu ở mỗi hop.
- HTTP REST **không tự có deadline header universal**. `X-Operation-Remaining-Ms` trong bài là contract tự định nghĩa, cần thống nhất format, trust boundary, clamp, fallback và error mapping.
- **Monotonic clock** đo elapsed trong một tiến trình; không gửi `System.nanoTime()` sang máy khác. **UTC absolute deadline** cần xét clock skew, còn **relative budget** cần trừ elapsed/in-flight overhead và margin.
- **Gateway chốt deadline đáng tin**; không cho client bên ngoài tự cấp một giờ budget bằng header nội bộ.
- **Deadline propagation + enforcement** phải đi cùng: HTTP timeout, DB query/cancellation, queue limits, retry budget, resource cleanup và observability.
- **`408` khác `504`, local timeout khác HTTP status.** Hết deadline client không tự tạo HTTP response 504, và không chứng minh backend chưa commit.
- **Fan-out/retry chỉ dùng remaining của parent**; với side effects phải xét idempotency, trạng thái `UNKNOWN` và đối soát.
- **`202 Accepted` tách HTTP submit deadline với job execution deadline** nếu API có hợp đồng xử lý bất đồng bộ rõ ràng.
- **Truy vết** cần lưu ingress budget, remaining trước mỗi hop, propagated budget, failure stage, response completion và business state; không chỉ đếm số 5xx.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: HTTP methods, status 408/429/502/503/504, Retry-After, content negotiation](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing, incomplete messages, connection management](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 stream semantics và RST_STREAM](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3 stream semantics](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9111 — HTTP Caching, conditional requests, ETag](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 7240 — Prefer Header for HTTP: preference wait](https://www.rfc-editor.org/rfc/rfc7240.html)
- [W3C — Trace Context Recommendation](https://www.w3.org/TR/trace-context/)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [gRPC — Deadlines guide](https://grpc.io/docs/guides/deadlines/)
- [gRPC — HTTP/2 protocol: grpc-timeout header](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime())
- [Java SE 17 — Duration](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Duration.html)
- [Java SE 17 — Instant](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Instant.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — manpage: --connect-timeout, --max-time, --write-out](https://curl.se/docs/manpage.html)
- [NGINX — proxy_read_timeout và các timeout upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
