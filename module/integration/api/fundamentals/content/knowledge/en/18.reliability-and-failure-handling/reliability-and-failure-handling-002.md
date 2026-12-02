# Phân bổ deadline xuyên qua chuỗi các lời gọi phụ thuộc

## 1. Một request nhanh ở từng dịch vụ vẫn có thể chậm hoặc thất bại toàn tuyến

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Khi một request đi qua nhiều dịch vụ, hợp đồng không chỉ bao gồm endpoint, HTTP, dữ liệu và mã lỗi; nó còn cần mô tả **mỗi công đoạn được phép tiêu tốn bao nhiêu thời gian** để lời gọi đầu cuối vẫn có cơ hội đáp ứng kỳ vọng của consumer.

Giả sử ứng dụng bán hàng gọi API:

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: checkout.example.com
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01

{
  "orderId":"ORD-81",
  "items":[{"sku":"BOOK-42","quantity":2}],
  "paymentMethodId":"PM-91"
}
~~~

Checkout Service phải đi qua ba phụ thuộc:

~~~mermaid
flowchart LR
    C["Mobile / Web Client"] --> G["Gateway"]
    G --> O["Checkout Service"]
    O --> I["Inventory API"]
    I --> O
    O --> R["Risk API"]
    R --> O
    O --> P["Payment API"]
    P --> O
    O --> G
    G --> C
~~~

Mỗi dependency đều có thể đạt timeout riêng: Inventory tối đa 1,5 giây, Risk 1,5 giây và Payment 1,5 giây. Nhưng nếu chúng chạy **tuần tự**, thời gian chờ ở ba call có thể lên tới **4,5 giây**, chưa tính xác thực, xếp hàng, serialize, network, kiểm tra nghiệp vụ và gửi response.

Trong khi đó, mobile client có thể chỉ sẵn sàng chờ **2 giây**. Đến lúc Payment API bắt đầu chạy, client đã đóng kết nối. Server có thể tiếp tục làm việc không cần thiết, và kết quả cuối trở nên bất định đối với client.

**Cốt lõi:** Không được cấp một timeout mới đầy đủ ở mỗi tầng như thể đồng hồ toàn tuyến vừa được đặt lại. Các lời gọi phải cùng tuân theo **một deadline đầu cuối**, cộng với những giới hạn cục bộ phù hợp.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **deadline**, **timeout**, **latency target**, **SLO** và thời hạn xử lý nghiệp vụ.
- Tính ngân sách thời gian cho **chuỗi tuần tự**, **fan-out song song**, retry và xếp hàng.
- **Lan truyền deadline** qua HTTP/gRPC mà không tin dữ liệu do caller không được ủy quyền tự đặt.
- Chọn **per-hop timeout** nằm trong deadline còn lại và chừa thời gian trả response.
- Thiết kế **cancellation**, xử lý timeout sau commit, idempotency và trạng thái bất định.
- Kết hợp **rate limit, circuit breaker, bulkhead, fallback** để tránh khuếch đại sự cố.
- Định nghĩa API contract, đo latency theo từng giai đoạn và kiểm thử các trường hợp sát hạn chót.

## 2. Deadline và timeout là hai khái niệm liên quan nhưng không đồng nhất

### 2.1. Deadline là một mốc kết thúc

**Deadline** là thời điểm mà một operation **không nên tiếp tục chiếm thời gian của lời gọi đồng bộ**, hoặc sau đó kết quả sẽ không còn đáp ứng cam kết của caller.

Ví dụ:

~~~text
Request bắt đầu: 10:00:00.000
Deadline:        10:00:02.000
Ngân sách:       2000 ms
~~~

Ở 10:00:01.400, toàn tuyến chỉ còn **600 ms**, bất kể request đã qua bao nhiêu dịch vụ.

### 2.2. Timeout là giới hạn thời gian chờ một hành động

**Timeout** là khoảng thời gian tối đa dành cho một bước hoặc một trạng thái chờ. Có thể có:

- **Connection timeout:** chờ kết nối TCP/TLS đến nơi gọi.
- **TLS handshake timeout:** chờ bắt tay bảo mật.
- **Response-header timeout:** chờ server gửi headers.
- **Read/idle timeout:** không nhận dữ liệu trong một khoảng.
- **Per-attempt timeout:** giới hạn một lần thử gửi request.
- **Whole-call timeout:** giới hạn toàn bộ lời gọi dependency, gồm nhiều công đoạn.
- **End-to-end request deadline:** giới hạn thời gian cho toàn workflow đồng bộ.

Một cấu hình `readTimeout = 500ms` thường **không có nghĩa toàn bộ HTTP request không bao giờ quá 500ms**; nhiều thư viện hiểu read timeout là khoảng không có dữ liệu giữa các lần đọc. Cần kiểm tra semantics cụ thể của client library.

### 2.3. SLO/latency target không phải bộ hẹn giờ ở mỗi request

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **SLO** | 99% checkout requests hoàn tất trong 2 giây | Mục tiêu thống kê trên tập request và thời gian quan sát |
| **Latency target** | p95 dưới 1,2 giây | Mục tiêu thiết kế/điều hành |
| **Client deadline** | Request này chỉ chờ tới mốc D | Giới hạn cụ thể của một operation |
| **Per-hop timeout** | Risk API tối đa 350 ms trong lần gọi này | Giới hạn cục bộ, phải nằm trong ngân sách còn lại |
| **Business expiry** | Giữ hàng tới 15 phút | Thời hạn của trạng thái nghiệp vụ, không phải HTTP deadline |

Không đồng nhất **deadline 2 giây của POST** với hạn giữ tồn kho 15 phút. Một business operation có thể tiếp tục xử lý bất đồng bộ sau khi kết nối HTTP hết hạn, nhưng API phải trả về **định danh trạng thái**, mô tả **cách theo dõi** và bảo đảm chống trùng phù hợp.

## 3. Ngân sách toàn tuyến: chỉ có một đồng hồ đang đếm ngược

Với chuỗi tuần tự gồm N bước, độ trễ xấp xỉ:

\[
T_{\mathrm{end\text{-}to\text{-}end}}
=T_{\mathrm{ingress}}+\sum_{i=1}^{N}T_i+
T_{\mathrm{egress}}+T_{\mathrm{overhead}}
\]

Trong đó `T_i` là **thời gian thực tế** của dependency i, không phải cấu hình timeout tối đa của nó.

Nếu có deadline tổng `D`, điều kiện hoàn tất đúng hạn là:

\[
T_{\mathrm{end\text{-}to\text{-}end}}\leq D
\]

Nên giữ **response reserve** và **safety margin** để còn serialize dữ liệu, ghi trạng thái cần thiết, trả response qua gateway, cũng như hấp thụ jitter.

### 3.1. Ví dụ ngân sách 2.000 ms

Checkout request có **2.000 ms** từ khi gateway tiếp nhận tới lúc cần gửi xong response:

| Thành phần | Mức dự trù | Ghi chú |
| --- | ---: | --- |
| Gateway + parse + xác thực | 120 ms | Chi phí đầu vào |
| Kiểm tra nghiệp vụ nội bộ | 80 ms | Đọc trạng thái, validation |
| Inventory API | 500 ms | Tối đa dự trù cho nhánh tuần tự |
| Risk API | 400 ms | Tối đa dự trù |
| Payment API | 550 ms | Tối đa dự trù |
| Serialize + truyền response | 200 ms | **Reserve không để dependency chiếm** |
| Slack cho dao động | 150 ms | Hấp thụ jitter |
| **Tổng** | **2.000 ms** | Không cấp lại ngân sách ở từng hop |

Với tổng mức dự trù trên, `120 + 80 + 500 + 400 + 550 + 200 + 150 = 2.000 ms`.

**Lưu ý:** Đây là **phân bổ thiết kế**, không phải việc server bảo đảm mỗi bước luôn kết thúc đúng phần đã cấp. Nếu Inventory tốn 700 ms thay vì 500 ms, Payment không còn được giữ nguyên 550 ms cộng thêm slack vô hạn; budget phải được **tính lại trên thời gian còn lại thực tế**.

### 3.2. Công thức ngân sách còn lại

Tại thời điểm `now`:

\[
B_{\mathrm{remaining}}=
\max(0,\ D_{\mathrm{absolute}}-\mathrm{now})
\]

Trong một tiến trình, phép đo elapsed và remaining time nên dựa trên **monotonic clock** phù hợp. Mốc deadline truyền qua network cần được xử lý với sự thận trọng về **clock skew**.

Nếu muốn giữ `R` ms để hoàn tất response và cleanup cần thiết:

\[
B_{\mathrm{usable}}=\max(0,\ B_{\mathrm{remaining}}-R)
\]

Khi `B_usable = 0`, **không nên mở thêm một dependency call đồng bộ** chỉ vì timeout mặc định của thư viện vẫn còn.

## 4. Phân bổ động thay vì khóa cứng toàn bộ ngân sách ban đầu

Một lỗi hay gặp: lập bảng budget lúc thiết kế rồi vẫn cấp đúng các timeout đó sau khi request đã chậm bất thường.

### 4.1. Cách tính tại mỗi hop

Tại một bước gọi phụ thuộc:

~~~text
remaining = requestDeadline - monotonicNow()
usable = remaining - responseReserve - mandatoryCleanupBudget

if usable <= 0:
    stopOrReturnDeadlineExceeded()

childTimeout = min(
    usable,
    dependencyPerAttemptCap,
    dependencyBusinessCap
)

callDependency(timeout=childTimeout)
~~~

Đây là **pseudocode**, trong đó deadline nội bộ đã được chuyển sang cùng miền thời gian của monotonic clock trong tiến trình hiện tại. Tùy thư viện, cần tính cả DNS, connect, TLS, queueing, request upload và response download trong **whole-call timeout**.

### 4.2. Bước trước nhanh hơn: có thể giữ hoặc tái phân bổ phần dư

Inventory dự trù 500 ms nhưng thực tế chỉ mất 180 ms. Ngân sách còn nhiều hơn dự kiến. Có thể:

- Giữ giới hạn Risk 400 ms và Payment 550 ms, dùng phần dư làm buffer.
- Cho một bước quan trọng hơn thêm thời gian **nếu vẫn nằm trong deadline tổng và policy cục bộ**.
- Trả response sớm, không cố tiêu hết 2 giây.

**Không có nghĩa cứ rảnh thời gian là tăng mọi timeout tối đa.** Per-dependency cap còn bảo vệ server khỏi phụ thuộc bị treo và giúp duy trì hiệu năng chung.

### 4.3. Bước trước chậm: phải thu hẹp, bỏ qua hoặc chuyển mode

Inventory mất 900 ms. Nếu tiếp tục cho Risk 400 ms và Payment 550 ms, rất dễ vượt deadline. Khi ấy phải:

1. Tính ngân sách còn lại thực tế.
2. Xem bước nào **bắt buộc**, bước nào có fallback được phép.
3. Nếu không còn đủ thời gian an toàn cho Payment, **không bắt đầu** một thao tác tài chính đồng bộ mơ hồ.
4. Có thể trả lỗi trước khi thực hiện side effect, hoặc **chấp nhận job bất đồng bộ** theo contract.

Deadline là **ràng buộc để ra quyết định**, không chỉ là giá trị dùng để thiết lập socket timeout.

## 5. Lan truyền deadline qua các dịch vụ

Nếu Checkout Service gọi Inventory Service, Inventory lại gọi Stock Ledger, deadline ban đầu phải đi qua chuỗi này theo một cách được thỏa thuận.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Checkout API
    participant I as Inventory API
    participant L as Stock Ledger
    C->>G: POST checkout (deadline tổng)
    G->>O: Context có deadline còn lại
    O->>I: Call inventory (child deadline <= parent)
    I->>L: Call ledger (child deadline <= inventory)
    L-->>I: Result trong budget
    I-->>O: Reservation result
    O-->>G: Checkout result
    G-->>C: Response trước parent deadline
~~~

### 5.1. Hai cách biểu diễn thường gặp

**Absolute deadline:**

~~~text
deadlineAt = 2026-11-27T10:00:02.000Z
~~~

Ưu điểm: các hop có thể nhận ra cùng mốc kết thúc, và thời gian trên network **không tự làm tăng budget** nếu được áp dụng chính xác. Nhược điểm: cần xử lý **clock skew** giữa các host và độ tin cậy của mốc do caller cung cấp.

**Remaining duration:**

~~~text
remainingTimeoutMs = 850
~~~

Ưu điểm: không cần so sánh wall-clock tuyệt đối giữa hai host. Nhược điểm: nếu mỗi hop **không trừ thời gian queue/serialization/network đã tiêu tốn**, budget có thể bị làm mới một cách vô tình.

Không được gửi mỗi tầng `timeout=2000ms` chỉ vì request đầu có hạn 2 giây.

### 5.2. Khi dùng HTTP

HTTP/1.1 và HTTP/2 **không có một header deadline toàn tuyến bắt buộc và được mọi API hiểu giống nhau**. Có thể thiết kế một header ứng dụng, ví dụ:

~~~http
POST /internal/v1/inventory/reservations HTTP/1.1
Host: inventory.internal.example.com
X-Request-Deadline: 2026-11-27T10:00:02.000Z
X-Request-Id: REQ-81
Content-Type: application/json

{"orderId":"ORD-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

**`X-Request-Deadline` là ví dụ custom header**, không phải tiêu chuẩn HTTP phổ quát. Nếu dùng cần công bố:

- Định dạng timestamp/duration và timezone.
- Độ chính xác, giá trị tối thiểu/tối đa.
- Hop nào sinh/ghi đè header, hop nào chỉ đọc.
- Cách xử lý header thiếu, không hợp lệ, đã hết hạn.
- Cách trừ thời gian đã tiêu tốn, làm tròn và response reserve.
- Hành vi khi request bị queue trước lúc application handler chạy.
- Cách từ chối caller cố yêu cầu deadline vượt mức server cho phép.

Nếu tổ chức dùng một tên khác, vấn đề là **ngữ nghĩa và thực thi nhất quán**, không phải cố đạt sự tương thích chỉ bằng tên header.

### 5.3. Khi dùng gRPC

gRPC có mô hình **deadline/timeout** ở tầng RPC. Caller có thể đặt deadline; framework/runtime có thể truyền thời hạn qua metadata giao thức (chẳng hạn cơ chế `grpc-timeout`), tùy ngôn ngữ, middleware và cấu hình.

Các nguyên tắc:

- Child RPC **không được vượt deadline cha** nếu muốn tuân thủ request context.
- Khi deadline hết, caller có thể nhận `DEADLINE_EXCEEDED`.
- Hủy RPC hoặc deadline hết ở client **không bảo đảm server đã rollback mọi side effect**.
- Cần kiểm tra liệu thư viện/framework hiện tại có **tự động propagation** hay phải gọi API hỗ trợ truyền context.
- Không tự xây header gRPC bằng chuỗi tùy ý khi framework đã có deadline API.

**Tính tương thích cần được kiểm thử xuyên ngôn ngữ**: Java, Go, Node.js hoặc proxy trung gian có thể cấu hình propagation khác nhau.

## 6. Tin cậy deadline đến từ đâu?

Một header do client công khai tự gửi không được có quyền làm server chờ vô hạn hoặc làm cạn tài nguyên.

### 6.1. Server phải giới hạn deadline do client yêu cầu

Một chính sách có thể là:

~~~text
requested = parseClientTimeoutOrDefault()
effective = min(
    requested,
    publicApiMaxTimeout,
    tenantPolicyMaxTimeout,
    gatewayRemainingTime
)
~~~

Nếu client gửi 30 phút cho endpoint chỉ hỗ trợ 2 giây, gateway có thể **clamp** về 2 giây hoặc từ chối theo quy tắc API. Không chuyển nguyên 30 phút xuống database.

### 6.2. Không cho caller giả mạo deadline của hệ thống nội bộ

Một proxy tin cậy có thể:

- Loại bỏ header deadline nội bộ do caller bên ngoài gửi.
- Tạo **deadline context đáng tin** từ cấu hình/API policy.
- Truyền context đến các service downstream đã xác thực với nhau.

Điều này cũng áp dụng cho `X-Request-Id` và trace context: các ID có thể hữu ích cho tương quan nhưng **không được coi là bằng chứng quyền truy cập hay cam kết thời gian** nếu nguồn không được xác minh.

### 6.3. Clock skew giữa máy chủ

Nếu service A và B có wall-clock lệch 100 ms, một absolute deadline có thể bị B hiểu sai.

Các cách giảm rủi ro:

- Đồng bộ thời gian hệ thống bằng cơ chế hạ tầng phù hợp.
- Dùng monotonic clock để đo elapsed **bên trong một tiến trình**.
- Khi nhận deadline qua mạng, tính remaining một lần rồi gắn với monotonic deadline nội bộ.
- Áp dụng safety margin, không mặc định wall-clock của các host hoàn toàn trùng khớp.
- Với protocol có truyền duration và bù trừ hợp lý, ưu tiên cơ chế có sẵn thay vì tự viết lại.

Không serialize trực tiếp giá trị **monotonic timestamp của host A** rồi so sánh với monotonic timestamp của host B: các đồng hồ monotonic giữa hai máy **không có chung gốc**.

## 7. Xếp hàng, thread pool và network đều tiêu tốn budget

Nhiều hệ thống chỉ bắt đầu đếm timeout khi handler **gọi HTTP client**, bỏ qua thời gian request đã nằm trong queue trước đó.

Ví dụ:

~~~text
End-to-end deadline: 1200 ms
Gateway queue:        250 ms
Authentication:        80 ms
Worker queue:         170 ms
Business logic:        70 ms
--------------------------------
Đã tiêu tốn:          570 ms
Chỉ còn:              630 ms
~~~

Nếu handler vẫn gọi downstream với timeout 1.200 ms, budget đã **bị kéo dài** ngoài mong muốn của caller.

### 7.1. Những vị trí dễ bị quên

| Công đoạn | Cơ chế chậm thường gặp | Đo ở đâu? |
| --- | --- | --- |
| Gateway queue | Quá tải ingress/connection pool | Queue wait time |
| AuthN/AuthZ | Identity provider/cache policy | Auth duration |
| Thread pool | Worker saturation | Scheduling delay |
| Connection pool | Không có connection rảnh | Pool acquisition wait |
| DNS/TCP/TLS | Resolve, connect, handshake | Connect/handshake durations |
| Upload body | Request lớn hoặc mạng chậm | Body receive duration |
| Serialization | JSON/protobuf encode/decode | Serialize/parse duration |
| Downstream queue | Dependency nhận request nhưng chờ xử lý | Server-side queue metric |
| Response transport | Bandwidth, flow control, slow reader | Response write duration |

**Deadline phải bao trùm những bước có thể khiến client chờ**, không chỉ thời gian code chạy trong handler.

### 7.2. Phải tính cả thời gian chờ connection pool

Ví dụ client có pool tối đa 50 kết nối tới Payment API. Khi 50 kết nối đều bận, call thứ 51 có thể chờ trong pool queue.

Nếu per-call timeout chỉ khởi động **sau khi lấy được connection**, request có thể hết deadline trước cả khi TCP send. Nên bảo đảm **whole-call context** bao phủ cả **pool wait**, không chỉ socket read.

### 7.3. Deadline-aware admission control

Khi request mới vào mà deadline còn quá ít để thực hiện bước bắt buộc, server có thể **từ chối sớm** hoặc chuyển sang mode phù hợp thay vì đưa vào queue rồi chắc chắn timeout.

~~~text
if remainingBudget < minimumViableTimeForCriticalPath:
    rejectEarlyOrSwitchToAsync()
~~~

`minimumViableTimeForCriticalPath` không phải con số bảo đảm cứng; đó là ngưỡng thiết kế dựa trên số liệu thực tế, ràng buộc nghiệp vụ và latency distribution.

## 8. Chuỗi tuần tự: lấy tổng thời gian của các bước trên critical path

Nếu các bước thật sự phụ thuộc lẫn nhau:

~~~text
Inventory -> Risk -> Payment -> Commit -> Response
~~~

thì không thể chạy Payment trước khi đã có kết quả Risk nếu nghiệp vụ yêu cầu thứ tự đó.

Độ trễ đường găng gần đúng:

\[
T_{\mathrm{critical}}=
T_{\mathrm{Inventory}}+
T_{\mathrm{Risk}}+
T_{\mathrm{Payment}}+
T_{\mathrm{Commit}}
\]

và vẫn phải cộng ingress/egress overhead.

### 8.1. Ví dụ timeline thành công

Deadline của request là **2.000 ms**, các mốc đo tương đối kể từ lúc gateway nhận:

~~~text
0 ms        nhận request
120 ms      gateway + xác thực xong
200 ms      validation xong
380 ms      Inventory xong (180 ms)
610 ms      Risk xong (230 ms)
990 ms      Payment xong (380 ms)
1110 ms     commit + response được gửi
2000 ms     deadline
~~~

Request hoàn thành ở 1.110 ms nên còn **890 ms dự phòng không sử dụng**. Không cần chờ tới gần deadline để tận dụng hết ngân sách.

### 8.2. Ví dụ một phụ thuộc chậm

~~~text
0 ms        nhận request
200 ms      nội bộ xong
1050 ms     Inventory xong (850 ms)
1450 ms     Risk xong (400 ms)
?           Payment cần khoảng 550 ms
2000 ms     deadline
~~~

Lúc 1.450 ms chỉ còn 550 ms. Nếu còn **200 ms dành cho commit/response**, Payment chỉ có **350 ms khả dụng**, không phải 550 ms. Nếu Payment không hỗ trợ thao tác chắc chắn trong budget đó, việc bắt đầu có thể dẫn tới timeout **sau khi tiền đã bị thu**.

Phương án phụ thuộc nghiệp vụ:

- Từ chối **trước khi gọi Payment** vì không đủ budget cho bước không thể hủy an toàn.
- Trả **202 Accepted** cho một operation bất đồng bộ đã được lưu bền vững, nếu API hỗ trợ.
- Thực hiện một mode giảm tính năng **chỉ khi nghiệp vụ cho phép**.

Không nên giả định payment luôn hoàn thành trong 350 ms chỉ vì con số trung bình là 300 ms; **tail latency** mới thường quyết định lỗi sát deadline.

## 9. Fan-out song song: thời gian phụ thuộc vào nhánh chậm nhất

Không phải mọi bước đều cần tuần tự. Giả sử Checkout Service có thể hỏi:

- Inventory để kiểm tra hàng.
- Promotions để tính khuyến mãi.
- Customer Profile để lấy địa chỉ.

Nếu ba lời gọi độc lập và chạy song song:

~~~mermaid
flowchart TD
    A["Checkout Service"] --> B["Inventory API"]
    A --> C["Promotions API"]
    A --> D["Customer Profile API"]
    B --> E["Join kết quả"]
    C --> E
    D --> E
    E --> F["Payment API"]
    F --> G["Response"]
~~~

Độ trễ của một fan-out cần **tất cả nhánh** gần đúng:

\[
T_{\mathrm{fanout}}=
\max(T_{\mathrm{Inventory}}, T_{\mathrm{Promotions}},
T_{\mathrm{CustomerProfile}})
+T_{\mathrm{join}}
\]

Không phải tổng thời gian của các nhánh song song, nhưng tổng **tài nguyên hệ thống tiêu thụ** vẫn tăng vì cả ba nhánh đều chạy.

### 9.1. Budget cho fan-out

Giả sử còn 900 ms trước khi phải bắt đầu Payment, giữ 150 ms cho xử lý join:

~~~text
Fan-out window: 750 ms
Inventory cap: 500 ms
Promotions cap: 450 ms
Customer Profile cap: 350 ms
Join reserve: 150 ms
~~~

Các cap không cộng thành 1.300 ms để so với cửa sổ 750 ms, vì các nhánh **chạy song song**. Nhưng **mỗi nhánh** vẫn không được vượt deadline chung; join phải biết khi nào **ngừng chờ nhánh cuối**.

### 9.2. All-of, any-of, quorum và fallback

| Kiểu chờ | Ngữ nghĩa | Khi deadline gần hết |
| --- | --- | --- |
| **All-of** | Cần mọi kết quả | Hủy/chấm dứt chờ các nhánh chưa xong, xử lý lỗi hoặc async |
| **Any-of** | Một kết quả phù hợp đủ | Có thể hoàn tất sớm, hủy công việc thừa |
| **Quorum** | Cần một số lượng/tỷ lệ kết quả | Chỉ dùng khi nghiệp vụ và mô hình dữ liệu hỗ trợ |
| **Best-effort enrichment** | Trường bổ sung tùy chọn | Có thể bỏ qua trong response nếu contract cho phép |
| **Required authorization/risk** | Kiểm soát bắt buộc | Không được bỏ qua chỉ để kịp deadline |

**Không bỏ qua kiểm tra bảo mật, số dư, hạn mức hoặc chính sách an toàn chỉ vì một dependency bị chậm.** Fallback phải được đánh giá theo **ngữ nghĩa nghiệp vụ**, không chỉ theo hiệu năng.

### 9.3. Fan-out làm tăng rủi ro tail latency

Ngay cả khi mỗi dependency đạt xác suất hoàn thành trong deadline là 99%, một request cần **cả mười dependency độc lập** cùng thành công sẽ có xác suất xấp xỉ:

\[
0.99^{10}\approx 0.9044=90.44\%
\]

Đây là **minh họa dưới giả định độc lập**, không phải phép dự đoán thực tế; các lỗi có thể tương quan do cùng network/cluster. Ý nghĩa: càng nhiều nhánh bắt buộc, khả năng vướng **một nhánh chậm** càng cao.

Thiết kế nên cân nhắc giảm số round trip, batch query, caching phù hợp, precomputation hoặc thay luồng đồng bộ bằng async nếu phụ thuộc quá phức tạp.

## 10. Mỗi dependency cần cap riêng nhưng vẫn nằm trong parent deadline

Một deadline đầu cuối không có nghĩa mọi dependency được quyền chiếm toàn bộ thời gian còn lại.

### 10.1. Hai ràng buộc cùng lúc

Cho dependency `i`:

\[
T_{i,\mathrm{allowed}}=
\min(T_{i,\mathrm{localCap}},
B_{\mathrm{remaining}}-R_{\mathrm{required}})
\]

trong đó:

- `T_i,localCap`: timeout policy riêng của dependency, có thể dựa trên latency/error budget.
- `B_remaining`: ngân sách của request cha tại lúc gọi.
- `R_required`: thời gian dự trữ cho các bước bắt buộc còn lại và response.

Nếu biểu thức bên phải **không dương**, không được gọi dependency với timeout 0 rồi để thư viện hiểu thành **vô hạn**. Nhiều HTTP library có cấu hình `timeout=0` mang nghĩa “không timeout”; phải hiểu đúng semantics.

### 10.2. Không nhất thiết chia đều

Một lời gọi Risk API có p99 280 ms và Payment API có p99 650 ms. Chia 500 ms cho mỗi bên không phản ánh thực tế.

Việc phân bổ nên xét:

- **Độ trễ thực tế** theo percentile và loại request.
- **Độ quan trọng nghiệp vụ** của kết quả.
- **Khả năng cache/fallback**.
- **Tác dụng phụ khi timeout**.
- **Chi phí retry và giới hạn concurrency**.
- **Thời gian còn lại** sau các bước trước.

Không nên dùng một con số p99 cố định ở môi trường staging rồi tin rằng production luôn đạt mức ấy.

### 10.3. Chừa response reserve không phải chỉ vài millisecond tượng trưng

Response có thể phải:

- Serialize một JSON lớn.
- Gửi qua gateway có thêm filter hoặc logging.
- Ký response hoặc áp dụng compression.
- Chờ network client chậm hoặc flow-control.
- Ghi kết quả operation bền vững trước khi gửi xác nhận.

Reserve nên dựa trên số liệu đo của đường đi thực tế. Một response nhỏ nội bộ và một file export nhiều MB **không cần cùng reserve**.

## 11. Retry nằm bên trong deadline, không được làm mới thời gian toàn tuyến

Một dependency call có thể thất bại tạm thời và client muốn retry. Tuy nhiên, retry tiêu tốn:

\[
T_{\mathrm{retryTotal}}
=\sum T_{\mathrm{attempt}_i}
+\sum T_{\mathrm{backoff}_i}
+T_{\mathrm{processingOverhead}}
\]

Tổng này phải nằm trong **budget còn lại** dành cho dependency và request cha.

### 11.1. Ví dụ sai: mỗi retry lại có timeout đầy đủ

~~~text
Parent deadline còn: 800 ms

Attempt 1: timeout 700 ms
Backoff:             200 ms
Attempt 2: timeout 700 ms
-------------------------
Tối đa: 1600 ms -> vượt budget cha
~~~

Nếu thư viện retry không nhận deadline cha, nó có thể tiếp tục làm việc **sau khi caller đã bỏ cuộc**.

### 11.2. Ví dụ phân bổ retry khả thi

Giả sử dành tối đa **900 ms** cho một dependency với hai lần thử:

~~~text
Attempt 1 cap:          400 ms
Backoff tối đa:         100 ms
Attempt 2 cap:          300 ms
Overhead + slack:       100 ms
--------------------------------
Tổng dự trù:            900 ms
~~~

Nếu lần đầu thành công trong 150 ms, **không retry**. Nếu attempt 1 timeout ở 400 ms, backoff 100 ms và attempt 2 có 300 ms, lời gọi vẫn có cơ hội hoàn tất trong 900 ms. Bất kỳ thời gian phát sinh thực tế nào đều cần bị giới hạn bởi **deadline**, không chỉ bảng phân bổ lý thuyết.

### 11.3. Retry chỉ khi đúng điều kiện

Không retry mọi lỗi như nhau:

| Trường hợp | Hướng xử lý |
| --- | --- |
| Connection thất bại trước khi gửi request | Có thể retry nếu còn budget và policy cho phép |
| 429 hoặc 503 với `Retry-After` | Chỉ retry nếu thời điểm đề xuất còn trong deadline |
| 400/422 vì payload sai | Sửa request, không retry giống hệt |
| 401/403 | Xử lý authentication/authorization, không retry vô hạn |
| POST tạo payment timeout sau khi gửi | Chỉ retry theo **idempotency contract** hoặc tra cứu operation |
| Request đã bị hủy bởi parent deadline | Ngừng retry; không tự cấp deadline mới |
| Downstream báo kết quả chưa xác minh | Đối soát, không tạo ý định mới |

### 11.4. Exponential backoff có jitter

~~~text
delay = min(maxBackoff, baseBackoff * 2^attempt) + jitter
~~~

Đây là công thức minh họa; **delay cuối cùng không được vượt remaining deadline** sau khi trừ thời gian xử lý tối thiểu còn lại. Jitter giúp giảm retry đồng loạt, nhưng deadline quá ngắn đôi khi nên **bỏ retry** thay vì đợi một khoảng không đủ để hoàn tất attempt.

### 11.5. Retry storm khi nhiều tầng cùng retry

Giả sử:

~~~text
Gateway retry 3 lần
Checkout Service retry 3 lần
Payment Client retry 3 lần
~~~

Trong trường hợp xấu, một ý định có thể dẫn tới **27 attempts** ở tầng cuối (`3×3×3`), chưa tính worker queue. Không nên để mọi hop tự retry không phối hợp.

Thiết kế tốt thường đặt retry ở **một hoặc một số tầng có ngữ cảnh đủ để quyết định**, có retry budget, deadline propagation, backpressure và idempotency.

## 12. Per-attempt timeout, whole-call timeout và socket timeout

Một client HTTP có thể có các cấu hình:

~~~text
connectTimeout = 200 ms
readTimeout = 500 ms
retryAttempts = 3
retryBackoff = 100 ms
~~~

Nhưng những con số này **không bảo đảm whole-call <= 500 ms**. Tùy thư viện:

- Connect timeout có thể áp dụng cho mỗi địa chỉ IP/attempt.
- Read timeout là khoảng idle giữa các byte, có thể được reset khi có dữ liệu.
- DNS resolution có thể không nằm trong cùng timeout.
- Retry có thể tự khởi động lại mọi timeout.
- Wait để lấy connection pool có thể không được tính.

Nên có **một deadline context bao trùm cả chuỗi** và cấu hình per-stage để chống bị treo ở từng bước.

### 12.1. Streaming và request body lớn

Với streaming response, mỗi chunk có thể đến trước idle timeout, nhưng toàn stream kéo dài nhiều phút. Điều đó không nhất thiết sai nếu **hợp đồng endpoint là streaming**, song không được dùng idle timeout làm deadline tổng nếu caller cần hoàn tất trong 5 giây.

Phân biệt:

- **Time to first byte/header**.
- **Idle interval**.
- **Total duration của stream**.
- **Deadline để hoàn tất nghiệp vụ**.

Một API tải file lớn có thể có deadline khác API checkout và hỗ trợ **resume/range** thay vì cố tăng deadline checkout.

### 12.2. Kiểm tra semantics thư viện

Khi chọn HTTP/gRPC client, nên xác minh bằng test:

- Timeout bắt đầu khi enqueue hay khi gửi byte đầu tiên?
- Có hủy được DNS, pool wait, TLS, read và retry không?
- Có tự truyền context sang child call không?
- Khi server trả response muộn, client có còn nhận được không?
- Khi cancel, underlying connection/stream có được giải phóng đúng cách không?

Không dựa duy nhất vào tên cấu hình như `timeoutMs` để suy ra phạm vi hiệu lực.

## 13. Cancellation: deadline hết không có nghĩa mọi công việc đã dừng

Một parent deadline hết có thể kích hoạt **cancellation** đến các child requests. Nhưng cancellation thường là một **tín hiệu hợp tác**, không phải rollback giao dịch tự động.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Checkout Service
    participant P as Payment API
    participant D as Payment DB
    C->>O: POST checkout, deadline 2s
    O->>P: Create payment with child deadline
    P->>D: Commit payment
    D-->>P: Commit success
    Note over C,O: Deadline của client hết
    C--xO: Client ngừng chờ / đóng kết nối
    O--xP: Cancellation signal
    Note over P: Commit đã xảy ra, không thể tự undo
    P-->>O: Kết quả có thể đến quá muộn
~~~

### 13.1. Cancellation có thể làm được gì?

- Dừng chờ một lời gọi không còn cần thiết.
- Hủy tác vụ CPU hoặc I/O **chưa gây tác dụng phụ** nếu framework hỗ trợ.
- Giải phóng connection, goroutine, thread, memory, semaphore.
- Ngăn khởi chạy các bước downstream tiếp theo khi kết quả không còn hữu ích.
- Giảm tải trong sự cố thay vì để requests mồ côi tiếp tục chạy.

### 13.2. Cancellation không làm được gì một cách mặc định?

- Không undo một transaction đã commit.
- Không hủy chắc chắn lệnh thanh toán đã được provider nhận.
- Không bảo đảm không có event được publish sau khi client bỏ cuộc.
- Không bảo đảm socket đóng sẽ làm database rollback.
- Không biến POST chưa idempotent thành an toàn để retry.

### 13.3. Xử lý tài nguyên không được phép bỏ dở

Đôi khi sau khi deadline đã hết, server vẫn cần thực hiện **cleanup bắt buộc** như giải phóng lock hoặc lưu trạng thái reconciliation. Cần thiết kế:

- Cleanup chạy có giới hạn và ở phạm vi phù hợp.
- Không tiếp tục chuỗi xử lý nghiệp vụ **không cần thiết**.
- Nếu có công việc bất đồng bộ bền vững, có **operation ID** và trạng thái rõ.
- Không lấy deadline từ client làm lý do bỏ qua consistency của database hoặc mất audit/outbox.

Nếu một thao tác không thể dừng an toàn sau khi bắt đầu, nên **kiểm tra budget trước khi khởi chạy** hoặc chuyển nó thành operation được quản lý riêng.

## 14. Timeout không xác định được kết quả nghiệp vụ

Trạng thái request sau timeout có thể là:

| Giai đoạn timeout | Điều server có thể đã làm | Client biết được gì? |
| --- | --- | --- |
| Trước khi request tới server | Chưa có tác dụng phía server | Có thể chưa biết chắc nếu network stack không báo rõ |
| Sau khi server nhận nhưng trước validation | Có thể chưa thay đổi nghiệp vụ | Timeout không tự chứng minh chưa có tác dụng |
| Trong transaction chưa commit | Có thể rollback hoặc commit tùy thời điểm | Cần xác minh từ nguồn authoritative |
| Sau commit trước response | **Đã có tác dụng phụ** | Client vẫn chỉ thấy timeout |
| Sau khi gửi lệnh tới provider | Provider có thể đã thực hiện | Cần idempotency/lookup/reconciliation |

### 14.1. Idempotency là phần bắt buộc của thiết kế deadline cho thao tác ghi quan trọng

Ví dụ:

~~~http
POST /v1/payment-operations HTTP/1.1
Host: payments.example.com
Content-Type: application/json
Idempotency-Key: pay-ORD-81-primary

{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}
~~~

Khi deadline hết trước response, caller có thể **tra cứu operation theo business ID hoặc operation ID**, hoặc retry **cùng ý định và cùng key** trong cửa sổ được hỗ trợ. Không tự tạo key mới chỉ vì lỗi 504.

### 14.2. ETag/If-Match giải quyết vấn đề khác

Với PUT/PATCH cập nhật resource, `If-Match` giúp phát hiện **lost update** do hai client dùng phiên bản cũ. Nó **không** xác nhận một request ghi trước đã commit sau timeout.

Ví dụ retry cùng `If-Match: "v7"` nhận `412 Precondition Failed` có thể vì:

- Chính request đầu đã commit thành v8.
- Một actor khác đã sửa resource thành v8.

Vì vậy cần phân biệt **concurrency control** với **operation idempotency/result lookup**.

## 15. Chọn HTTP status đúng khi hết budget

HTTP không quy định một status duy nhất dành cho mọi loại **deadline exceeded** của ứng dụng. Cần biết **thành phần nào hết thời gian** và **request đã được xử lý tới đâu**.

| Status hoặc tín hiệu | Bối cảnh điển hình | Điều không được suy ra |
| --- | --- | --- |
| **408 Request Timeout** | Server không nhận được request hoàn chỉnh trong thời gian cho phép | Không phải mã chung cho mọi upstream operation chậm |
| **504 Gateway Timeout** | Gateway/proxy không nhận được response kịp thời từ upstream cần thiết | Không chứng minh upstream chưa commit |
| **503 Service Unavailable** | Server tạm quá tải hoặc không thể đáp ứng, có thể từ chối sớm | Không đồng nghĩa request trước không có tác dụng |
| **429 Too Many Requests** | Caller vượt quota/rate limit | Không phải lỗi latency thuần túy |
| **202 Accepted** | Work đã được **chấp nhận để xử lý** theo hợp đồng async | Không chứng minh nghiệp vụ đã hoàn tất |
| **409/412** | Xung đột nghiệp vụ hoặc precondition không thỏa | Không phải cơ chế timeout chung |
| **Client disconnect** | Client bỏ chờ/đóng kết nối | Server có thể đã/đang commit |
| **gRPC DEADLINE_EXCEEDED** | RPC không hoàn tất trước deadline | Không tự động rollback side effects |
| **gRPC CANCELLED** | RPC bị hủy theo ngữ cảnh | Không tự chứng minh server không thực thi |

### 15.1. Phân biệt 504 và 408

Nếu Gateway chờ Checkout Service nhưng không nhận response trong giới hạn đã định, **504** có thể phù hợp. Nếu client gửi request headers/body dở dang quá lâu và server không muốn chờ thêm, **408** có thể phù hợp.

Không nên trả **408 cho mọi lần Payment API timeout** chỉ vì “đã hết thời gian”; ý nghĩa của mã và tác nhân gây timeout khác nhau.

### 15.2. HTTP 499 không phải mã chuẩn

Một số hệ thống proxy, ví dụ nginx, có thể ghi **499** trong log để biểu diễn client đóng kết nối trước khi server trả response. Đây là **mã log không chuẩn hóa như HTTP status chung**, không nên buộc mọi client hoặc API contract phải hỗ trợ nó như response công khai.

Đối với observability, phân biệt:

~~~text
upstream_timeout
client_cancelled
deadline_exceeded
server_overloaded
downstream_failure
~~~

vì cách khắc phục từng nhóm khác nhau.

### 15.3. Problem Details cho lỗi deadline

Nếu application có thể trả response có cấu trúc **trước khi deadline truyền tải thực sự hết**, nó có thể cung cấp lỗi theo hợp đồng:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://api.example.com/problems/insufficient-time-budget",
  "title":"Not enough time to complete synchronously",
  "status":503,
  "code":"INSUFFICIENT_TIME_BUDGET",
  "operationState":"not_started"
}
~~~

`code` và `operationState` là **trường mở rộng của API**, không phải trường bắt buộc của Problem Details. **503 là lựa chọn minh họa** cho tình huống dịch vụ tạm không thể xử lý đồng bộ; API khác có thể dùng lỗi khác có ý nghĩa phù hợp.

Chỉ trả `operationState:"not_started"` nếu server **có thể xác nhận không khởi chạy tác dụng nghiệp vụ**. Nếu đã gọi provider và chưa rõ kết quả, không được hứa như vậy.

### 15.4. Retry-After không kéo dài deadline hiện tại

Header `Retry-After: 2` hướng dẫn client về thời gian thử **một request mới** khi chính sách cho phép. Nó **không tự cộng hai giây** vào deadline đã hết. Client cần deadline mới cho tương tác mới, giữ **cùng ý định/idempotency key** nếu đó là retry an toàn.

## 16. Từ chối sớm để tránh lãng phí ngân sách

Một hệ thống có thể biết trước request không còn đủ thời gian:

~~~text
Remaining deadline:                  180 ms
Minimum viable payment step:         300 ms
Required response reserve:           100 ms
-------------------------------------------
Decision: do not start payment call
~~~

Đây là **deadline-aware admission control**. Ngay cả khi payment đôi khi hoàn tất trong 100 ms, chính sách có thể không cho mạo hiểm thực hiện **tác vụ không thể hủy chắc chắn** với budget quá nhỏ.

### 16.1. Từ chối request trước khi ghi hay sau khi ghi?

| Trạng thái hiện tại | Hành vi phù hợp |
| --- | --- |
| Chưa validate, chưa commit, chưa gửi lệnh downstream | Có thể fail fast mà không tạo operation |
| Đã lưu operation bền vững để worker chạy nền | Trả operation ID/202/201 theo contract, nếu còn kịp giao response |
| Đã gửi payment command nhưng chưa biết result | Ghi `pending/unknown`, cung cấp tra cứu/đối soát |
| Đã commit business state | Không nói “không thực hiện” chỉ vì response trễ |
| Chỉ đang chờ dữ liệu enrichment tùy chọn | Có thể bỏ qua nếu response schema và nghiệp vụ cho phép |

**Admission control cần chạy trước ranh giới side effect**, nếu mục tiêu là từ chối với bảo đảm “chưa thực hiện”.

### 16.2. Queue timeout và overload

Trong điều kiện quá tải:

~~~text
Arrivals > service capacity
    |
    v
Queue grows
    |
    v
Wait time consumes deadlines
    |
    v
Requests expire before processing
    |
    v
More retry traffic
~~~

Server nên có:

- Giới hạn queue depth/queue wait.
- Kiểm tra deadline **khi nhận, khi dequeue và trước mỗi dependency quan trọng**.
- Ưu tiên hoặc phân loại công việc theo policy, không để một tenant chiếm toàn bộ worker.
- Trả lỗi overload sớm khi không còn khả năng xử lý an toàn.
- Kiểm soát rate limit và concurrency để giảm retry amplification.

Một request đã chờ 900 ms trong queue với deadline 1.000 ms **không nên được đưa vào một payment call 2.000 ms**.

## 17. Circuit breaker, bulkhead và fallback giúp bảo vệ budget

Timeout chỉ giới hạn **một request**; nó không tự ngăn **hàng nghìn request** cùng treo chờ một dependency lỗi.

### 17.1. Circuit breaker

**Circuit breaker** có thể tạm chặn lời gọi tới dependency đang lỗi nặng, giúp tránh giữ connection/thread cho những call ít khả năng thành công.

~~~text
Closed:   cho gọi dependency, đo lỗi/latency
Open:     từ chối sớm trong thời gian giới hạn
Half-open: cho một số probe để đánh giá phục hồi
~~~

Hạn chế:

- Trạng thái breaker có thể khác giữa các instance.
- Probe chưa chắc phản ánh mọi operation type.
- Breaker không thay thế idempotency hoặc tính đúng của retry.
- Từ chối nhanh có thể **giảm latency nhưng tăng lỗi nghiệp vụ** nếu không có phương án xử lý hợp lệ.

### 17.2. Bulkhead và giới hạn concurrency

Nếu Payment API chậm, để mọi request cùng chiếm toàn bộ thread pool của Checkout sẽ làm ảnh hưởng cả endpoint đọc dữ liệu.

Bulkhead có thể:

- Giới hạn số in-flight calls đến Payment.
- Tách connection pools hoặc semaphores theo dependency.
- Giới hạn queue của từng nhóm.
- Từ chối sớm khi vượt capacity.

Lợi ích là **giữ khả năng phục vụ** của phần còn lại thay vì biến lỗi của một dependency thành lỗi toàn hệ thống.

### 17.3. Fallback chỉ hợp lệ khi ngữ nghĩa cho phép

Ví dụ:

| Dependency chậm | Fallback có thể phù hợp | Fallback nguy hiểm |
| --- | --- | --- |
| Recommendation | Bỏ gợi ý sản phẩm nếu trường optional | Tự thêm sản phẩm vào đơn |
| Currency display rate | Dùng giá trị cache đã được công bố là gần đúng | Tự dùng tỷ giá cũ để thực hiện thanh toán có ràng buộc chính xác |
| Shipping ETA | Trả `estimateUnavailable` | Khẳng định giao đúng ngày khi chưa có xác nhận |
| Risk/Authorization | Có thể đưa vào review/pending theo policy | Tự bỏ qua kiểm tra gian lận hoặc quyền truy cập |
| Payment provider | Trả pending/operation status | Giả vờ đã thu tiền để kịp SLA |

**Không được coi “fail open cho đủ deadline” là biện pháp độ tin cậy mặc định**, đặc biệt đối với bảo mật, thanh toán và tuân thủ.

### 17.4. Hedged request cần điều kiện nghiêm ngặt

**Hedging** là gửi một bản sao request tới replica khác khi lời gọi đầu chậm, rồi lấy kết quả hoàn thành trước. Nó có thể cải thiện tail latency cho **read-only/idempotent operation** nếu hạ tầng chịu được chi phí.

Nhưng:

- Tăng tải lên dependency.
- Có thể làm xấu tình trạng quá tải nếu bật sai ngưỡng.
- Không phù hợp để nhân đôi một **payment command không được chống trùng**.
- Cần cancellation, rate limits và chỉ chọn replica/dữ liệu đáp ứng mức nhất quán yêu cầu.

Nếu dùng hedging cho thao tác ghi, phải có **bảo đảm idempotency xuyên các bản sao**, không chỉ cùng HTTP body.

## 18. Deadline và tail latency: thiết kế theo phân phối, không chỉ số trung bình

Độ trễ của API là một phân phối. Hai dependency có trung bình 100 ms nhưng p99 rất khác nhau có thể gây tác động rất khác lên request đầu cuối.

### 18.1. Đọc percentile đúng cách

| Chỉ số | Ý nghĩa |
| --- | --- |
| **p50** | Khoảng 50% observations không vượt giá trị này |
| **p95** | Khoảng 95% observations không vượt giá trị này |
| **p99** | Khoảng 99% observations không vượt giá trị này |
| **Timeout rate** | Tỷ lệ request/attempt vượt giới hạn đã đặt |
| **Queue wait p99** | Độ trễ xếp hàng ở phần đuôi |
| **End-to-end latency** | Thời gian thực tế client quan sát hoặc gateway đo, với ranh giới rõ |

Không nên chỉ tối ưu p50 rồi cho rằng deadline p99 được bảo đảm.

### 18.2. Không cộng thẳng percentile của mỗi dependency để suy percentile toàn tuyến

Với chuỗi:

~~~text
A -> B -> C
~~~

`p99(A) + p99(B) + p99(C)` **không nói chính xác p99 của tổng**. Các lần chậm có thể xảy ra ở những request khác nhau hoặc có tương quan vì cùng chịu load, database hay network.

Để quyết định budget cần:

1. Đo **end-to-end latency distribution** thực tế.
2. Có tracing để biết thành phần nào đóng góp vào critical path.
3. Xem **correlation** giữa các dependency.
4. Chạy load/chaos test với tải và failure modes gần thực tế.
5. Điều chỉnh caps và reserve theo dữ liệu, không chỉ cộng các con số percentile.

### 18.3. Độ trễ tăng khi timeout quá rộng

Nếu client cho phép Payment treo 15 giây trong khi người dùng chỉ chờ 2 giây, một provider chậm có thể giữ worker và connection lâu sau khi request hết giá trị. Khi số lượng request tăng, queue lớn hơn và kéo latency của request mới lên.

Đây là vòng xoáy:

~~~mermaid
flowchart TD
    A["Dependency chậm"] --> B["In-flight requests tăng"]
    B --> C["Pool/threads đầy"]
    C --> D["Queue wait tăng"]
    D --> E["Deadline expirations tăng"]
    E --> F["Client retry thêm"]
    F --> B
~~~

Deadline propagation, bulkhead, backpressure và retry budget giúp **cắt các vòng khuếch đại này**.

## 19. Quan sát vận hành: đo ngân sách đã đi đâu

Để cải thiện deadline, cần truy vết **thời gian tiêu tốn trước, trong và sau các dependency**.

### 19.1. Những trường nên theo dõi

| Tín hiệu | Gợi ý ghi nhận |
| --- | --- |
| Request ID / trace ID | Ghép các hop, không dùng làm quyền truy cập |
| Operation ID | Phân biệt các lần thử cùng ý định |
| Deadline policy | `client-2s`, `internal-5s`, không cần raw credential |
| Remaining budget at hop start | Biết service có nhận request quá muộn không |
| Local queue wait | Tách overload nội bộ khỏi dependency latency |
| Connection acquisition | Phát hiện pool bottleneck |
| Attempt count | Xem retry amplification |
| Child timeout và elapsed | Xem caps được áp dụng đúng không |
| Cancellation reason | Parent expired, client cancelled, local timeout |
| Response reserve consumed | Phát hiện serialize/egress chậm |
| Downstream operation state | Committed, pending, unknown, failed theo nguồn có thẩm quyền |

### 19.2. Một trace timeline minh họa

~~~text
checkout.request                    0 - 2000 ms [deadline]
  ingress.parse_auth                0 -  120 ms
  checkout.validation             120 -  200 ms
  inventory.call                  200 -  520 ms
    pool.wait                     200 -  240 ms
    network+service               240 -  520 ms
  risk.call                       520 -  790 ms
  payment.call                    790 - 1430 ms
    connect                       790 -  840 ms
    provider                      840 - 1430 ms
  commit                          1430 - 1510 ms
  serialize+egress                1510 - 1650 ms
  observed completed             1650 ms
  unused budget                   350 ms
~~~

Với trace này, **client hoàn tất sau 1.650 ms**, không phải tổng của các timeout cấu hình. Nhìn trace giúp phát hiện pool wait, connection setup và chỗ chiếm nhiều budget.

### 19.3. Tránh ghi dữ liệu bí mật trong trace

Không ghi `Authorization`, API key, session cookie hoặc body thanh toán nhạy cảm vào span attributes. Ghi các ID nội bộ được kiểm soát và nhãn loại dependency là đủ trong phần lớn điều tra.

Các field high-cardinality như `orderId` có thể nằm trong trace/log có phân quyền và retention; không đưa bừa vào **metric labels** gây bùng nổ cardinality.

### 19.4. Metrics hữu ích

- End-to-end latency p50/p95/p99 theo operation.
- Deadline exceeded rate và tỷ lệ client cancellations.
- Local queue wait p95/p99, in-flight, connection-pool saturation.
- Downstream timeout rate **theo dependency và attempt number**.
- Retry attempts per business operation.
- Thời gian còn lại khi bắt đầu critical dependency.
- Tỷ lệ request không còn đủ budget và bị từ chối sớm.
- Backoff thời gian thực tế so với budget.
- Tỷ lệ operation cần reconciliation sau client timeout.
- Tỷ lệ response bị trễ vì serialize/egress.

Chỉ biết “504 tăng” là chưa đủ: cần xác định tăng do **provider chậm**, **queue ở gateway**, **pool wait**, **retry storm**, hay **response không kịp gửi**.

## 20. Phân bổ deadline là quyết định bảo mật và quyền riêng tư nữa

Một caller có thể cố đặt timeout rất lớn để chiếm tài nguyên, hoặc đưa metadata không đáng tin vào header nội bộ.

### 20.1. Giới hạn từ gateway và service

- Clamp deadline theo operation/tenant plan/nhóm quyền.
- Không nhận absolute deadline xa trong tương lai từ caller không tin cậy.
- Không cho deadline âm hoặc quá lớn trở thành **no timeout** do lỗi parse.
- Kiểm tra hạn mức queue và concurrent requests.
- Phân biệt request synchronous và background job đã được chấp nhận.
- Loại bỏ header nội bộ do client tự giả mạo rồi tạo context đáng tin.

### 20.2. Deadline không được thay thế authorization

Ngay cả khi parent deadline chỉ còn 50 ms, một request vẫn cần được **xác thực và phân quyền** trước thao tác nhạy cảm. Không bỏ qua kiểm tra quyền hoặc risk policy để “cứu latency”.

Nếu không đủ thời gian để xác minh quyền, lựa chọn an toàn thường là **không thực hiện thay đổi**, thay vì cho qua và hy vọng log lại sau.

### 20.3. Không dùng metadata deadline để lộ cấu trúc nội bộ

Response public không cần nêu từng tên service hoặc nội dung nội bộ nhạy cảm như “risk DB timeout vì shard tenant cụ thể”. Có thể trả mã lỗi ổn định và request/operation ID cho hỗ trợ điều tra. Trace chi tiết nằm trong hệ thống có quyền truy cập phù hợp.

## 21. Hợp đồng API nên mô tả gì về thời hạn?

Một API contract đủ rõ nên trả lời:

1. **Deadline mặc định** nếu client không gửi thông tin.
2. **Giới hạn tối đa/tối thiểu**, và cách server xử lý giá trị vượt mức.
3. **Phạm vi thời gian đo**: từ gateway nhận headers, nhận đủ body, hay lúc handler bắt đầu?
4. **Cách gửi yêu cầu deadline** nếu API cho phép caller cấu hình.
5. **Behavior khi hết hạn trước side effect**.
6. **Behavior khi hết hạn sau khi operation đã được chấp nhận/commit**.
7. **Lỗi/status** mà client có thể nhận, với lưu ý timeout có thể khiến **không nhận response nào**.
8. **Idempotency/retry** cho operation có tác dụng phụ.
9. **Operation status endpoint** nếu cần xử lý kết quả bất định.
10. **Mức cam kết quan sát**: timeout nội bộ, cancellation và tác động tới công việc nền.

### 21.1. Ví dụ một bảng contract

| Hạng mục | Quy tắc minh họa |
| --- | --- |
| Endpoint | `POST /v1/checkout-operations` |
| Mode mặc định | Đồng bộ trong cửa sổ tối đa 2 giây nếu đủ budget |
| Client budget | Có thể gửi custom `X-Request-Timeout-Ms` |
| Max server budget | Clamp về tối đa 2.000 ms |
| Minimum admission budget | Không khởi chạy Payment nếu không đủ thời gian dự kiến và reserve |
| Safety margin | Chừa budget cho commit/serialization/response |
| Idempotency | Yêu cầu key cho thao tác tạo payment |
| Async fallback | Chỉ khi tạo operation resource bền vững |
| Timeout trước execution | Báo lỗi theo contract, không ghi business effect |
| Timeout sau khi đã gọi provider | Trả trạng thái khi có thể; nếu không, tra cứu/đối soát qua operation ID |
| Cancellation | Child calls nhận tín hiệu cancel khi parent hết hạn, không bảo đảm rollback |

Các con số là **ví dụ giáo dục**, không phải khuyến nghị production. `X-Request-Timeout-Ms` là **custom header**, phải document; không giả định mọi HTTP library tự đọc nó.

### 21.2. Ví dụ caller yêu cầu deadline

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: checkout.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01
X-Request-Timeout-Ms: 1800

{
  "orderId":"ORD-81",
  "paymentMethodId":"PM-91"
}
~~~

Gateway có thể:

1. Xác thực và kiểm tra client policy.
2. Parse `1800` ms, clamp nếu cần.
3. Tạo **deadline context bắt đầu tại ranh giới đã công bố**.
4. Chuyển context đáng tin xuống nội bộ.
5. Chặn/hủy theo deadline nếu server chưa hoàn tất.

Nếu client muốn **thời hạn gửi nhận tổng cộng** chứ không chỉ thời gian server được phép xử lý, client vẫn cần một **local total timeout** riêng bao phủ kết nối, gửi body và đọc response.

### 21.3. Cấu hình timeout không phải lời hứa latency

Quy tắc “server timeout sau 2 giây” không có nghĩa “mọi request luôn có response trong 2 giây”; mạng đứt, crash và gateway lỗi vẫn có thể xảy ra. **SLO** mới nói tới tỷ lệ phục vụ trong một khoảng quan sát, còn timeout là **ranh giới xử lý/chờ**.

Để tránh hiểu nhầm, tài liệu phải phân biệt **mục tiêu latency**, **giới hạn xử lý** và **độ bền nghiệp vụ sau khi client ngừng chờ**.

## 22. Case study: checkout với deadline đồng bộ 2 giây

### 22.1. Yêu cầu

Một Checkout API có:

- Client mong kết quả đồng bộ trong khoảng **2.000 ms**.
- Inventory bắt buộc.
- Risk decision bắt buộc.
- Payment có tác dụng phụ không nên retry bằng một operation ID mới.
- Kết quả có thể truy xuất qua `GET /v1/checkout-operations/{operationId}`.
- Request có `Idempotency-Key` và server lưu operation record bền vững.
- Mọi dependency được cấp child deadline **không vượt deadline cha**.

### 22.2. Phân bổ thiết kế

| Bước | Dự trù |
| --- | ---: |
| Gateway + Auth | 120 ms |
| Validation/internal logic | 80 ms |
| Inventory | 500 ms |
| Risk | 400 ms |
| Payment | 550 ms |
| Commit + response | 200 ms |
| Slack | 150 ms |
| **Tổng** | **2.000 ms** |

Các giá trị chỉ tạo **điểm bắt đầu để đặt caps**. Runtime vẫn phải tính **remaining budget sau từng bước**.

### 22.3. Luồng A: thành công nhanh

~~~text
Request accepted     T+0
Auth/validation      T+200
Inventory done       T+380
Risk done            T+610
Payment confirmed    T+990
Commit/response done T+1110
Deadline             T+2000
~~~

Server có thể trả `200 OK` hoặc status phù hợp với endpoint sau khi đã hoàn tất, kèm operation/payment ID. Không cần trì hoãn để sử dụng hết 890 ms còn lại.

### 22.4. Luồng B: không đủ budget trước khi gọi Payment

~~~text
Request accepted   T+0
Auth/validation    T+200
Inventory done     T+1050
Risk done          T+1450
Deadline           T+2000
Available for Payment after 200ms reserve: 350ms
~~~

Nếu theo policy **Payment cần tối thiểu 450 ms để bắt đầu an toàn**, server phải **không mở payment call đồng bộ**. Có thể:

- Từ chối trước khi thực hiện Payment, hoàn/giải phóng reservation theo quy tắc.
- Lưu một operation/job bền vững để worker tiếp tục, trả 202 nếu còn kịp gửi và API hỗ trợ.

Nếu Inventory đã giữ hàng, không thể nói **“toàn bộ checkout không có side effect”**. Cần mô tả trạng thái reservation và kế hoạch release/expiration. Deadline không tự xóa hành động đã làm.

### 22.5. Luồng C: Payment đã commit nhưng response mất

~~~text
Checkout -> Payment: create charge (idempotency K)
Payment -> PSP: charge using provider operation ref
PSP: committed
Payment -> Checkout: response lost
Checkout -> Client: timeout / connection closed
~~~

Trạng thái checkout là **unknown/pending reconciliation**, không phải `payment_failed` chắc chắn. Server cần:

- Lưu operation ID và provider request ID.
- Tra cứu trạng thái có thẩm quyền từ PSP.
- Không retry tạo charge bằng key/reference mới.
- Cập nhật operation và audit/outbox khi đã xác minh.
- Cho client tra cứu bằng endpoint đã được phân quyền.

### 22.6. Luồng D: client chủ động đóng kết nối

Mobile app chuyển sang background và hủy request trước deadline. Checkout Service nên:

1. Nhận cancellation signal nếu platform hỗ trợ.
2. Dừng các bước **chưa khởi chạy** không còn cần thiết.
3. Hủy child read-only calls khi phù hợp.
4. Không tự rollback nghiệp vụ đã commit.
5. Nếu operation đã được lưu để chạy nền, cập nhật trạng thái theo policy.

**Client cancelled** là một sự kiện khác **server deadline exceeded**, nên metrics và tracing cần phân biệt.

## 23. Pseudocode: propagation và điều hành deadline

Ví dụ kiến trúc ở tầng Checkout:

~~~text
handleCheckout(httpRequest):
    caller = authenticate(httpRequest)
    authorize(caller, "checkout.create")
    validateRequest(httpRequest.body)

    effectiveBudget = clampRequestedBudget(
        httpRequest.customTimeout,
        defaultBudget,
        maxAllowedBudgetForCaller(caller)
    )

    # Trong thực tế, mốc bắt đầu deadline được thiết lập tại boundary
    # đã công bố, có thể sớm hơn thời điểm handler chạy.
    context = trustedDeadlineContext(httpRequest, effectiveBudget)

    operation = claimIdempotentOperation(
        caller, httpRequest.idempotencyKey, semanticFingerprint
    )
    if operation.alreadyExists:
        return returnExistingOperationOrStatus(operation)

    if not context.hasBudgetFor(validationAndResponseReserve):
        return rejectBeforeBusinessExecution()

    inventory = callInventory(
        deadline = context.childDeadline(inventoryCap, requiredRemainingBudget)
    )
    if inventory.failed:
        return handleInventoryFailure(operation)

    risk = callRisk(
        deadline = context.childDeadline(riskCap, requiredRemainingBudget)
    )
    if risk.failed:
        return handleRiskFailure(operation)

    if not context.hasBudgetFor(paymentMinimumStartAndResponseReserve):
        return deferOrRejectAccordingToOperationState(operation)

    payment = callPaymentWithSameOperationId(
        deadline = context.childDeadline(paymentCap, responseReserve)
    )
    if payment.unknown:
        persistReconciliationState(operation)
        return operationStatusWhenPossible()

    commitResultAndAudit(operation, payment)
    return successBeforeDeadlineIfPossible()
~~~

**Pseudocode chỉ mô tả luồng thiết kế**, không phải code production hoàn chỉnh. Đặc biệt:

- Deadline nên được tạo **ở ingress boundary**, không đợi sau auth nếu policy tính cả auth.
- Các biến `requiredRemainingBudget` cần được tính từ **remaining time thực tế**, không phải hằng số không đổi.
- Operation/idempotency claim và commit cần **atomicity/durability** phù hợp.
- Nhánh từ chối sau Inventory phải xử lý **reservation đã tạo**.
- Payment provider có thể commit dù local call timeout.
- Response gửi qua network không có bảo đảm luôn tới client; API vẫn cần status lookup.

### 23.1. Quy tắc quan trọng cho child context

~~~text
childDeadline = min(
    parentDeadline,
    localDeadlineFromPerHopCap,
    latestSafeTimeForRemainingWorkflow
)
~~~

Nếu child deadline tính ra đã hết, **không bắt đầu call**. Đảm bảo server không chuyển lỗi “deadline=0” thành “wait forever”.

## 24. Khi nào nên đổi sang bất đồng bộ?

Một workflow kéo dài 30 giây hoặc phụ thuộc đối tác có latency biến động mạnh không nên cố giả vờ hoàn thành trong 2 giây bằng cách tăng timeout ở từng hop.

Có thể thiết kế:

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: checkout.example.com
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01

{"orderId":"ORD-81","paymentMethodId":"PM-91"}

HTTP/1.1 202 Accepted
Location: /v1/checkout-operations/OP-81
Content-Type: application/json

{"operationId":"OP-81","state":"queued"}
~~~

Sau đó:

~~~http
GET /v1/checkout-operations/OP-81 HTTP/1.1
Host: checkout.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"completed",
  "paymentId":"PAY-81"
}
~~~

### 24.1. Hai loại deadline khác nhau

| Deadline | Phạm vi |
| --- | --- |
| **HTTP acceptance deadline** | Thời gian client chờ **tạo/tiếp nhận operation** |
| **Background operation deadline** | Thời hạn worker phải hoàn tất hoặc chuyển sang trạng thái kết thúc/đối soát theo workflow |

Background operation **không được nhận vô hạn thời gian chỉ vì HTTP request đã trả 202**. Nó cần TTL, retry budgets, lease, queue limits, status endpoint và chính sách bù trừ/hủy riêng.

### 24.2. Chỉ trả 202 khi đã thật sự chấp nhận

Không nên trả:

~~~http
HTTP/1.1 202 Accepted
~~~

rồi chỉ giữ job **trong memory** mà không có cơ chế persistence phù hợp, khiến restart làm mất công việc nhưng client tin rằng nó đã được nhận.

Định nghĩa contract phải làm rõ: **đã lưu durable operation**, **đã enqueue**, hay chỉ **đang kiểm tra**? Nếu 202 chỉ xác nhận accepted, hệ thống cần trạng thái và cách đối soát phù hợp với cam kết.

### 24.3. Cancel background job khác cancel HTTP request

Người dùng đóng trình duyệt không mặc nhiên muốn **hủy checkout operation** đã chấp nhận. Nếu hỗ trợ hủy, API cần endpoint hoặc command riêng với:

- Quyền và trạng thái cho phép cancel.
- Phạm vi bước có thể dừng.
- Cách xử lý payment/reservation đã commit.
- Kết quả cancel cuối và các tác vụ compensation.

## 25. Khi consumer có deadline ngắn hơn server

Giả sử Gateway có max timeout **5 giây**, nhưng Mobile Client chỉ cho total request **1,5 giây**. Nếu không lan truyền deadline của client, Gateway có thể chờ 5 giây dù client đã bỏ đi.

### 25.1. Ai quyết định deadline hiệu lực?

Một mô hình:

~~~text
effectiveDeadline = earliestOf(
    callerDeadlineWhenTrustedOrValidated,
    ingressServerPolicyDeadline,
    internalOperationDeadline
)
~~~

Với một số client/browser, server không thể biết chính xác total timeout mà client tự đặt nếu client không truyền thông tin hoặc kết nối chưa đóng. Vì vậy **không thể hứa server luôn biết deadline thực của client**.

### 25.2. Network margin giữa service và caller

Nếu deadline client là 1.500 ms, server trả response ở 1.490 ms chưa chắc client nhận đủ response trước hạn. Phải xét:

- Network round-trip và jitter.
- Gateway buffering.
- Response serialization/transfer.
- Client parsing và xử lý sau khi nhận.

Nên đặt **server-side effective deadline sớm hơn thời hạn caller** một khoảng margin phù hợp với SLO và đặc tính network. Margin phải được đo, không chọn tuỳ ý.

### 25.3. Không đồng nhất “server nhanh” với “user nhận kịp”

Server latency 900 ms nhưng client mất thêm 700 ms qua mạng yếu có thể vượt UX deadline 1.500 ms. Client-observed latency và server-measured latency cần được đo riêng.

## 26. Kiểm thử deadline xuyên nhiều hop

Không đủ nếu từng service có unit test “timeout=500ms trả lỗi”. Cần kiểm thử **toàn chuỗi** trong điều kiện lỗi và đồng thời.

### 26.1. Ma trận kiểm thử

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Cả chuỗi hoàn tất nhanh | Trả response trước deadline, không chờ sử dụng hết budget |
| Inventory tiêu tốn 90% ngân sách | Risk/Payment không tự nhận full timeout mặc định |
| Remaining budget nhỏ hơn response reserve | Không gọi dependency mới |
| Request chờ lâu ở gateway queue | Budget đã tiêu tốn được trừ trước application handler |
| Chờ connection pool | Whole-call timeout bao phủ pool wait |
| DNS/TLS chậm | Không vượt parent deadline chỉ vì phase timeout riêng |
| Fan-out ba nhánh song song | Join theo all-of/quorum/fallback đã công bố |
| Một nhánh fan-out treo | Parent không đợi vô hạn; child được cancel nếu phù hợp |
| Nhánh optional bị timeout | Fallback đúng schema; không bỏ qua bước bảo mật bắt buộc |
| Retry hai lần có backoff | Tổng attempts + backoff không vượt budget |
| Gateway, service, HTTP client cùng tự retry | Không tạo retry amplification ngoài policy |
| Payment timeout sau downstream commit | Trạng thái unknown/reconciliation, không double charge |
| Client cancel giữa gRPC call | Tín hiệu lan truyền; không tuyên bố rollback đã xảy ra |
| Absolute deadline với clock skew | Tính remaining hợp lý, không cho budget tăng vô hạn |
| Relative timeout qua nhiều hop | Trừ thời gian đã qua, không reset tại mỗi hop |
| Client gửi deadline quá lớn | Clamp/reject theo tenant/API max |
| Client giả mạo internal deadline header | Gateway loại bỏ/ghi đè bằng trusted context |
| Deadline bằng 0/âm/overflow | Không vô tình trở thành “no timeout” |
| Request gửi body chậm | Body receive có giới hạn; không bỏ qua ingress deadline |
| Streaming response nhiều chunk | Phân biệt idle timeout và total deadline |
| Request không đủ budget trước side effect | Fail fast hoặc tạo async operation đúng contract |
| 202 khi job không được lưu | Test phải phát hiện và từ chối cam kết accepted sai |
| 504 từ gateway sau backend commit | Client không coi là failure without effect |
| Idempotency key dùng lại sau timeout | Cùng operation, không thêm business effect |
| Circuit breaker mở | Từ chối nhanh, metrics/response phù hợp |
| Bulkhead đầy | Không chiếm toàn bộ threads và queue |
| Hedged GET | Không tạo tác dụng nghiệp vụ, tải tăng trong giới hạn |
| Hệ thống restart giữa queue/call | Deadline, operation state và recovery còn nhất quán |
| Hai tenant khác nhau | Quota/deadline không bị caller khác vượt quyền |

### 26.2. Kiểm thử lỗi mạng sau commit

Một test tích hợp quan trọng:

~~~text
given a checkout with idempotency key K
and a provider that commits payment before replying

when the provider response is deliberately dropped
and the parent deadline expires
and the client retries using the same operation K

then:
    only one logical payment operation exists
    no second charge is created
    operation has pending/unknown state until reconciliation
    final result is discoverable through operation status
    downstream call never exceeds effective child deadline
~~~

Đây là **pseudocode tiêu chí**, không phải mô phỏng mạng bằng command. Cần test ở môi trường an toàn, dùng payment sandbox/giả lập; không cố tạo charge thật để thử timeout.

### 26.3. Kiểm thử thời gian với độ trễ nhân tạo

Ví dụ mock Inventory trì hoãn 800 ms, Risk 300 ms và Payment 450 ms. Bài test phải:

- Kiểm tra **deadline cha 1.500 ms** có được áp dụng không.
- Xác nhận Checkout có thể **ngừng trước khi mở Payment** nếu reserve không đủ.
- Đo số lần call thực tế, không chỉ response status.
- Xác minh không còn child requests không cần thiết sau parent cancellation.
- Phân biệt teardown/cleanup hợp lệ với thực thi nghiệp vụ mới sau deadline.

Không viết test chỉ dựa vào `sleep(1500)` rồi so sánh một timestamp duy nhất; các test thời gian dễ bị flakiness do scheduler/CI. Nên dùng fake clock/injected time source khi phù hợp, kết hợp integration test với ngưỡng có margin.

### 26.4. Kiểm thử SLO và tail latency

Chạy tải với:

- p95/p99 latency của từng dependency và toàn tuyến.
- Connection pool gần saturation.
- Tỷ lệ lỗi 429/503/504 thay đổi.
- Retry có/không jitter.
- Fan-out và queue depth khác nhau.
- Thời gian serialize response lớn.

Đánh giá **tỷ lệ request đúng hạn và tỷ lệ business operation nhất quán**, không chỉ thông số trung bình.

## 27. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đặt timeout 2 giây ở mọi hop | Chuỗi N hop có thể chờ nhiều lần 2 giây | Truyền deadline còn lại |
| Chỉ đo thời gian trong handler | Queue/connection wait bị bỏ qua | Tính từ ingress boundary đã công bố |
| Không chừa thời gian trả response | Dependency xong nhưng client không nhận kịp | Reserve cho commit/serialization/egress |
| Dùng read timeout làm total timeout | Stream/slow reads kéo dài vô hạn | Whole-call deadline bao phủ toàn bộ |
| Retry từng hop độc lập | Retry amplification và quá tải | Một chiến lược retry theo budget |
| Retry POST payment sau timeout với key mới | Double charge | Operation ID/idempotency và đối soát |
| Coi 504 là chưa commit | Ghi lặp dữ liệu hoặc thanh toán | Tra cứu nguồn có thẩm quyền |
| Hết deadline là tự rollback | Business side effects vẫn tồn tại | Coi cancellation là cooperative signal |
| Gửi wall-clock deadline mà không xét skew | Tính budget sai | Monotonic local timer + cơ chế propagation phù hợp |
| Chuyển monotonic timestamp sang host khác | Đồng hồ khác gốc nên deadline vô nghĩa | Gửi duration hoặc absolute timestamp có quy tắc |
| Nhận timeout 1 giờ từ caller công khai | Chiếm thread/connection, DoS | Clamp theo policy và tenant |
| Dùng zero timeout mà library hiểu vô hạn | Request treo | Reject khi budget hết, test config |
| Bỏ qua risk/auth để kịp hạn | Lỗ hổng bảo mật/nghiệp vụ | Fail closed hoặc workflow được phép |
| 202 nhưng chỉ giữ job trong RAM | Mất operation khi restart | Durable operation acceptance |
| Không cancel child đọc dữ liệu sau client disconnect | Lãng phí CPU/network | Propagate cancellation theo policy |
| Chỉ đo p50 | Lỗi p99 và timeout bị bỏ qua | End-to-end p95/p99 + tracing |
| Cộng p99 mọi hop rồi gọi đó là p99 toàn tuyến | Phân tích sai phân phối | Đo thực tế và correlation |
| Fan-out mà không giới hạn số nhánh | Tăng tải và tail latency | Concurrency/parallelism caps |
| Dùng hedging cho write không idempotent | Nhân đôi side effect | Chỉ hedging khi có bảo đảm an toàn |
| Xử lý deadline như chi tiết cấu hình nội bộ | Consumer không biết cách retry hoặc tra cứu | Công bố contract và operation status |

## 28. Bài tập tình huống có hướng dẫn

### Bài 1 — Cộng các timeout

Client chờ tối đa 1.800 ms. Gateway gọi ba service tuần tự, mỗi service có timeout 1.000 ms. Cấu hình này bảo đảm end-to-end không quá 1.800 ms không?

**Gợi ý:** Không. Ba call có thể tiêu tốn tới 3.000 ms chưa tính overhead; phải truyền deadline 1.800 ms, cấp child timeout theo remaining budget và reserve.

### Bài 2 — Ngân sách sau queue

Deadline 1.200 ms, request chờ queue 400 ms và auth 100 ms. Còn bao nhiêu thời gian trước các bước khác?

**Gợi ý:** `1.200 - 400 - 100 = 700 ms`, chưa trừ response reserve và các bước bắt buộc tiếp theo.

### Bài 3 — Cần cộng hay lấy max?

Ba API độc lập chạy song song mất lần lượt 250, 400, 300 ms, chưa tính join. Thời gian fan-out là 950 ms hay khoảng 400 ms?

**Gợi ý:** Khoảng **400 ms** cộng join overhead nếu thật sự chạy đồng thời và cần cả ba; tổng tiêu thụ tài nguyên vẫn gồm cả ba call.

### Bài 4 — Còn 200 ms, Payment cần 500 ms

Checkout còn 200 ms trước deadline, nhưng Payment là bước không thể hủy chắc chắn. Có nên gọi Payment với timeout 500 ms để “cố thử” không?

**Gợi ý:** Không. Kiểm tra budget trước side effect; từ chối an toàn hoặc chuyển sang async operation bền vững theo contract.

### Bài 5 — Retry có vượt budget?

Còn 700 ms. Attempt 1 timeout 450 ms, backoff 200 ms, attempt 2 định dùng 450 ms. Có kịp không?

**Gợi ý:** Không; trước attempt 2 chỉ còn **50 ms** (chưa tính overhead/reserve). Nên bỏ attempt 2 hoặc chọn phương án an toàn.

### Bài 6 — HTTP 504

Gateway trả 504 sau khi Payment API đã gửi lệnh tới provider. Có thể bảo đảm “chưa thu tiền” không?

**Gợi ý:** Không. 504 là gateway không nhận response kịp; cần tra cứu provider/operation ID và idempotency.

### Bài 7 — 408 và 504

Client gửi body chậm tới server và bị timeout; một tình huống khác gateway đợi upstream quá lâu. Có nên dùng chung 408 cho cả hai?

**Gợi ý:** Không. 408 thường liên quan server chờ nhận request; 504 là gateway chờ upstream. API application có thể định nghĩa lỗi riêng theo bối cảnh.

### Bài 8 — Cắt risk call

Risk API bị chậm. Developer đề xuất bỏ qua risk check để kịp checkout deadline. Có hợp lý không?

**Gợi ý:** Chỉ nếu hợp đồng nghiệp vụ và chính sách an toàn **cho phép một mode như review/pending**. Không tự động bỏ qua kiểm tra bắt buộc.

### Bài 9 — HTTP header không chuẩn

Một service nhận `X-Request-Deadline` và cho rằng mọi client HTTP đều hiểu header này. Điều gì sai?

**Gợi ý:** Đây là custom convention, cần tài liệu hóa, proxy/SDK propagation và kiểm tra format/trust/clamping. Không có header deadline chung được mọi HTTP implementation tự hiểu.

### Bài 10 — Clock skew

Service A đặt deadline tuyệt đối, service B có đồng hồ nhanh hơn 150 ms. Điều gì có thể xảy ra?

**Gợi ý:** B có thể tính remaining budget ngắn hơn thực tế; nếu đồng hồ chậm, budget có thể bị kéo dài. Cần xử lý skew và dùng monotonic local timing.

### Bài 11 — gRPC cancellation

Client nhận `DEADLINE_EXCEEDED` cho RPC ghi dữ liệu. Có thể khẳng định DB transaction đã rollback không?

**Gợi ý:** Không. Server có thể đã commit; cancellation không tự rollback. Cần tra cứu operation state hoặc idempotency.

### Bài 12 — Fan-out tail latency

Một request yêu cầu 10 dependency độc lập đều đáp ứng trong hạn; xác suất từng dependency là 99%. Xác suất lý tưởng tất cả đáp ứng là bao nhiêu?

**Gợi ý:** `0.99^10 ≈ 90.44%` dưới giả định độc lập. Cần cân nhắc giảm số nhánh bắt buộc, cache, bulkhead và đo thực tế.

### Bài 13 — Hai mốc deadline với job nền

Server trả 202 sau khi lưu job. Có thể coi job được chạy vô thời hạn vì HTTP response đã kết thúc không?

**Gợi ý:** Không. Background job cần deadline/TTL/retry/lease/status và chính sách kết thúc riêng.

### Bài 14 — Response reserve

Dependency hoàn tất ở T+1.950 ms của deadline 2.000 ms, còn phải serialize JSON và trả qua gateway mất khoảng 100 ms. Hệ thống có đáp ứng deadline không?

**Gợi ý:** Không nếu thời gian còn lại chỉ 50 ms. Cần dành response reserve từ sớm, không để dependency chiếm hết budget.

### Bài 15 — Ứng dụng nhận context đã hết hạn

Server nhận một deadline context mà remaining budget bằng 0. Có nên truyền `timeoutMs=0` xuống thư viện HTTP mà chưa biết semantics?

**Gợi ý:** Không. Một số library dùng 0 để chỉ “no timeout”. Hãy từ chối/hủy trước khi gọi và kiểm thử behavior cấu hình.

### Bài 16 — Circuit breaker và kết quả payment

Breaker Payment đang mở nên Checkout không gọi provider. Có thể đánh dấu checkout “đã thanh toán” để trả 200 nhanh không?

**Gợi ý:** Không. Nên từ chối/defer một cách rõ ràng; chưa có bằng chứng payment committed.

## 29. Checklist trước khi triển khai deadline xuyên nhiều dịch vụ

- [ ] Có **deadline đầu cuối** được định nghĩa từ ranh giới ingress rõ ràng.
- [ ] Phân biệt deadline tổng với **connect/read/idle/per-attempt/whole-call timeouts**.
- [ ] Không dùng timeout per-hop mặc định để vô tình cộng nhiều lần ngân sách.
- [ ] Có **response reserve**, chi phí queue/serialize/network và margin phù hợp.
- [ ] Tại mỗi hop tính **remaining budget thực tế**; child deadline không vượt parent.
- [ ] Mọi công đoạn bắt buộc được phân tích theo **critical path tuần tự** và **fan-out song song**.
- [ ] Keyset/quorum/fallback chỉ dùng nếu **ngữ nghĩa nghiệp vụ cho phép**.
- [ ] HTTP custom deadline header có format, phạm vi, trust boundary và clamp policy được tài liệu hóa.
- [ ] gRPC deadline/cancellation propagation đã được kiểm thử với runtime/proxy/ngôn ngữ đang dùng.
- [ ] Local elapsed time được đo bằng **monotonic clock**; không so sánh monotonic timestamps giữa host.
- [ ] Absolute deadline có chiến lược **clock skew** và phương án xử lý header thiếu/sai/hết hạn.
- [ ] Queue wait, pool wait, DNS/connect/TLS và upload body không bị bỏ ngoài giới hạn tổng.
- [ ] Có **deadline-aware admission control** trước side effect không thể hủy an toàn.
- [ ] Retry budget bao gồm **attempt + backoff + overhead**, có jitter, limit và không reset parent deadline.
- [ ] Không cho các tầng retry độc lập gây **amplification** không được kiểm soát.
- [ ] Các thao tác ghi quan trọng có **idempotency/operation ID/reconciliation** sau timeout.
- [ ] Không coi client cancellation, 504 hoặc `DEADLINE_EXCEEDED` là bằng chứng transaction đã rollback.
- [ ] Fallback không bỏ qua authentication, authorization, risk hoặc ràng buộc bắt buộc.
- [ ] Có bulkhead/circuit breaker/backpressure để tránh dependency chậm làm cạn tài nguyên toàn hệ thống.
- [ ] Khi chuyển async, có **durable acceptance**, status endpoint và worker deadline riêng.
- [ ] Contract nói rõ **200/202/408/429/503/504** và hành vi sau khi operation đã được chấp nhận.
- [ ] Response lỗi không tiết lộ secret, token hoặc cấu trúc nội bộ không cần thiết.
- [ ] Tracing/metrics có **remaining budget, queue wait, attempt count, cancellation reason, p95/p99**.
- [ ] Có test sau commit mất response, delayed queue, clock skew, cancellation, fan-out, retry storm và timeout lồng nhau.
- [ ] Đã đo **client-observed latency** và **server end-to-end latency** dưới tải thực tế.

---

**Ghi nhớ:** Deadline đầu cuối là **một ngân sách chung đang giảm dần qua mọi hop**, không phải tập hợp các timeout cục bộ có thể khởi động lại tùy ý. Với chuỗi tuần tự phải tính **tổng critical path**; với fan-out song song phải xét **nhánh chậm nhất và mức tăng tải**; với retry phải cộng **attempt, backoff và overhead** vào ngân sách còn lại. Deadline phải được truyền qua HTTP/gRPC theo một hợp đồng đáng tin, tính cả queue và network, chừa thời gian trả response và cho phép **hủy công việc không còn hữu ích**. Nhưng khi request đã chạm tới side effect, **timeout hay cancellation không chứng minh nghiệp vụ chưa commit**: cần idempotency, operation status và reconciliation. Thiết kế này kết hợp **độ tin cậy, bảo mật, hiệu năng và khả năng tương thích** để mỗi dịch vụ tôn trọng thời hạn chung mà không hy sinh tính đúng đắn của toàn hệ thống.
