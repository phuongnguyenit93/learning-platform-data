# Timeout và circuit breaker: Case study thiết kế service an toàn khi dependency suy giảm

## 1. Tình huống mở đầu: “chờ thêm một chút” có thể làm sập cả hệ thống

Một nền tảng SaaS giả định tên **HarborOrders** cung cấp API đặt hàng cho nhiều doanh nghiệp (tenant). Mỗi yêu cầu tạo đơn phải xác minh danh tính, đánh giá quyền của người gọi, kiểm tra hàng tồn và ghi lại trạng thái đơn. Những đơn có yêu cầu thanh toán ngay còn gọi một payment provider. Hệ thống cũng hiển thị gợi ý sản phẩm và gửi thông báo qua nhà cung cấp bên ngoài.

Trong một buổi khuyến mãi, dịch vụ kiểm tra tồn kho bắt đầu trả lời chậm: thời gian phản hồi tăng từ vài chục mili giây lên vài giây. Tầng API không đặt timeout rõ ràng và tự thử lại ba lần. Những request chưa xong giữ connection, memory và worker. Tốc độ yêu cầu mới không giảm, database pool dần cạn, rồi cả những chức năng không liên quan cũng trả lỗi.

Một kỹ sư đề xuất “cứ thấy service phụ thuộc bị timeout thì cho qua để khách hàng không bị gián đoạn”. Nếu áp dụng cho authorization, hành động trái quyền có thể được thực hiện. Nếu áp dụng cho thanh toán, đơn hàng có thể bị đánh dấu paid khi provider chưa xác nhận. Nếu áp dụng cho nội dung gợi ý không thiết yếu, thay bằng danh sách công khai được duyệt lại có thể là phương án hợp lý.

Vấn đề không chỉ là giảm độ trễ. Bài toán là **giới hạn thời gian và tài nguyên chờ**, **không khuếch đại lỗi**, **duy trì các bất biến bảo mật**, và **phục hồi có kiểm chứng**.

### Vai trò của bài học

Bài **Timeout và circuit breaker** thuộc chương **Case study service** của module **Secure Design Principles**. Qua một service cụ thể, chúng ta sẽ vận dụng:

- **Least privilege:** lỗi dependency không cho phép chuyển sang principal quyền rộng.
- **Secure by default:** thiếu quyết định tin cậy không được biến thành quyền truy cập.
- **Defense in depth:** timeout, circuit breaker, bulkhead, quota, IAM và transaction cùng giảm thiệt hại theo các cơ chế khác nhau.
- **Fail secure:** khi chưa xác minh được quyền hoặc kết quả thanh toán, hệ thống không giả thành công.
- **Trust boundaries:** mỗi service, cache, replica, queue và provider phải có hợp đồng nguồn gốc, hiệu lực và quyền riêng.
- **Attack-surface reduction:** không để một đường fallback không được kiểm soát tồn tại vĩnh viễn.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt timeout, deadline, retry, circuit breaker, bulkhead, rate limit và load shedding.
2. Phân bổ thời gian cho một request gồm nhiều call, tránh chờ vượt deadline và retry storm.
3. Thiết kế state machine **closed/open/half-open**, phân loại lỗi và xác định điều kiện chuyển trạng thái.
4. Quyết định hành vi an toàn cho policy engine, inventory, payment và recommendation khi chúng suy giảm.
5. Định nghĩa idempotency, tình huống kết quả không xác định và reconciliation.
6. Kiểm thử failure injection, observability, threshold tuning và cơ chế rollback trong production.

## 2. Kiến trúc giả định của HarborOrders

Một request tạo đơn đi qua các thành phần sau:

~~~mermaid
flowchart TD
    Client["Client / tenant user"] --> Edge["API gateway: TLS, identity, quotas"]
    Edge --> API["Order API / application use case"]
    API --> Policy["Authorization service"]
    API --> Stock["Inventory service"]
    API --> DB[("Order DB + outbox")]
    API --> Pay["Payment provider adapter"]
    API --> Rec["Recommendation service (optional)"]
    DB --> Outbox["Outbox publisher"]
    Outbox --> Q["Message queue"]
    Q --> Worker["Notification worker"]
    Worker --> Notify["Email provider"]
    API --> Audit["Audit pipeline"]
~~~

Phần mềm được triển khai ở nhiều instance, nhưng sử dụng chung một số dependency như database, connection pool và dịch vụ chính sách. Vì vậy lỗi ở một downstream có thể ảnh hưởng nhiều luồng nghiệp vụ.

### Các hành động có mức rủi ro khác nhau

| Tác vụ | Dependency thiết yếu | Có thể suy giảm đến mức nào? |
| --- | --- | --- |
| Xem trang giới thiệu công khai | Recommendation | Dùng danh sách công khai đã kiểm chứng hoặc bỏ gợi ý |
| Đọc đơn hàng của một tenant | Authentication, authorization, data store | Không trả dữ liệu nhạy cảm nếu không xác minh được quyền |
| Tạo đơn chưa thanh toán | AuthZ, inventory, order DB | Chỉ tiếp nhận theo hợp đồng nếu có reservation và ghi trạng thái đáng tin |
| Thanh toán đơn | Payment provider và trạng thái order | Timeout tạo trạng thái chưa xác định; phải đối soát |
| Cấp quyền quản trị tenant | Policy/approval và audit | Không cho phép nếu thiếu quyết định hoặc chứng cứ bắt buộc |
| Gửi email xác nhận | Durable queue, email provider | Có thể queue và thử lại nếu transaction chính đã commit |

**Lưu ý:** kết quả HTTP thành công không phải thước đo duy nhất. Hệ thống phải trả trạng thái **đúng về mặt nghiệp vụ và bảo mật**.

## 3. Đặt security invariants và operational goals trước khi chọn ngưỡng

Một service có thể rất nhanh nhưng không an toàn, hoặc rất an toàn trong lý thuyết nhưng từ chối tất cả người dùng vì cấu hình timeout sai. Vì vậy trước khi chọn 200 ms hay 500 ms, cần xác định:

### Bất biến không thể thương lượng

1. Không có thao tác dữ liệu riêng của tenant nếu chưa xác minh actor, action, resource và tenant.
2. Không coi policy engine timeout, cache decision hết hạn hoặc kết quả không hợp lệ là PERMIT.
3. Không đánh dấu đơn đã thanh toán khi payment outcome chưa được xác nhận có thẩm quyền.
4. Không tạo reservation hoặc payment duplicate bởi retry.
5. Không giao hàng hoặc phát hành tài nguyên phải trả phí dựa trên trạng thái UNKNOWN.
6. Không bỏ TLS, kiểm tra peer, chữ ký hoặc quyền KMS chỉ vì dependency chậm.
7. Không dùng một service account quản trị toàn hệ thống làm fallback mặc định.
8. Không chuyển request từ tenant A sang cache/replica có dữ liệu tenant B.
9. Không tuyên bố tác vụ hoàn thành khi mới được queue nhận nhưng chưa thực thi.
10. Không tắt audit bắt buộc mà không có hợp đồng xử lý lỗi được phê duyệt.

### Mục tiêu vận hành giả định

| Chỉ tiêu | Mục tiêu minh họa | Diễn giải |
| --- | --- | --- |
| API latency | Phần lớn request dưới một deadline được chọn | Cần đo theo loại tác vụ, không lấy một ngưỡng cho mọi API |
| Error rate | Không vượt error budget dịch vụ | Không cho phép lỗi bảo mật để đổi lấy tỷ lệ 2xx |
| Downstream utilization | Không cạn connection/thread pool | Có concurrency limits và backpressure |
| Recovery time | Circuit không giữ Open lâu hơn cần thiết | Probe an toàn và auto-recovery |
| Security correctness | Không có unauthorized successful operation | Negative/fault tests, security canaries |
| Transaction integrity | Không có double payment hoặc duplicate order | Idempotency và reconciliation |

Giá trị số ở các phần sau đều là **ví dụ giả định**, không phải cấu hình mặc định khuyến nghị cho mọi hệ thống. Cần đo phân bố latency, SLO, ngân sách tài nguyên, tải đỉnh và hậu quả khi lỗi.

## 4. Phân loại lỗi dependency trước khi áp dụng fallback

Không phải mọi phản hồi không thành công đều có cùng ý nghĩa. Nếu client nhập sai dữ liệu, retry sẽ không giúp ích. Nếu policy trả DENY, circuit breaker không được diễn giải đó là “downstream lỗi” để thử một đường không kiểm quyền.

| Loại lỗi/kết quả | Ví dụ | Có thể thử lại? | Circuit breaker có nên tính là lỗi kỹ thuật? |
| --- | --- | --- | --- |
| Timeout do dependency | Không có response trước deadline | Tùy tác vụ và thời gian còn lại | Thường có, tùy policy |
| Connection reset / unavailable | Không thiết lập được kết nối | Thường có điều kiện | Thường có |
| HTTP 5xx của dependency | Lỗi server | Thường có điều kiện | Thường có |
| Rate limit 429 | Provider giới hạn | Theo Retry-After và ngân sách | Tùy hợp đồng; không mặc định là 5xx |
| HTTP 400 do request sai | Schema không hợp lệ | Không, cần sửa request | Không |
| HTTP 401/403 hợp lệ | Thiếu danh tính hoặc không có quyền | Không để đạt quyền | Không |
| Quyết định DENY hợp lệ | Policy từ chối thao tác | Không | Không |
| Chữ ký/issuer/audience sai | Token hoặc response không đáng tin | Không thử qua kênh yếu | Có thể kích hoạt xử lý security incident riêng |
| Response 200 sai schema | Không đủ dữ liệu để đánh giá | Không coi là thành công | Thường có thể tính invalid result |
| Payment request timeout | Có thể đã commit tại provider | Không retry tạo giao dịch mới | Theo adapter, nhưng outcome vẫn UNKNOWN |
| Người dùng hủy yêu cầu | Client abort | Thông thường dừng xử lý chưa commit | Không gán thành lỗi dependency vô tội vạ |

**Phân loại kết quả phải theo ngữ nghĩa**, không chỉ status HTTP. Một HTTP 200 chứa policy decision hết hạn vẫn là dữ liệu không đáng tin. Một HTTP 403 hợp lệ không phải dấu hiệu để mở circuit.

## 5. Timeout và deadline: hai khái niệm không thể đánh đồng

**Timeout** giới hạn thời gian một thao tác chờ, ví dụ đọc response từ Inventory Service. **Deadline** là mốc thời gian tuyệt đối (hoặc thời gian còn lại tính theo đồng hồ đơn điệu) khi toàn request phải dừng hoặc hoàn tất.

### Vì sao deadline quan trọng?

Nếu request cha còn 400 ms nhưng call con cho phép đợi 2 giây, hệ thống sẽ giữ tài nguyên để làm một công việc khách hàng không còn chờ. Nếu mỗi tầng tự đặt timeout 1 giây mà không lan truyền deadline, tổng chuỗi có thể mất nhiều giây.

~~~text
Client → Order API → Policy → Inventory → Order DB

Sai:
  Policy timeout = 1.000 ms
  Inventory timeout = 1.000 ms
  DB timeout = 1.000 ms
  Mỗi tầng retry riêng, không có deadline toàn request.

Đúng về nguyên tắc:
  Deadline toàn request = một giới hạn đã xác định
  Mỗi call chỉ sử dụng phần thời gian còn lại và budget riêng
  Dừng retry khi không còn đủ thời gian để hoàn tất an toàn
~~~

### Các lớp timeout khác nhau

| Timeout | Vai trò | Hậu quả nếu cấu hình sai |
| --- | --- | --- |
| Connection timeout | Không chờ vô hạn để thiết lập TCP/TLS | Giữ socket và pool khi endpoint không reachable |
| TLS handshake timeout | Giới hạn thời gian bắt tay | Resource exhaustion hoặc bỏ kết nối đúng |
| Response/header timeout | Giới hạn chờ server bắt đầu trả dữ liệu | Giữ request dài ngoài mục tiêu |
| Read/stream idle timeout | Chặn stream treo khi không có tiến triển | Download treo vô hạn |
| Per-attempt timeout | Giới hạn một lần gọi downstream | Retry tiêu hao hết deadline |
| Overall request deadline | Giới hạn toàn tác vụ | Một chuỗi call vượt SLO hoặc sống sau client abort |
| Server-side processing deadline | Hạn tài nguyên ở downstream | Downstream làm việc vô ích sau khi upstream dừng |

Với upload/download stream dài, không nên dùng mù một timeout ngắn áp cho toàn nội dung; cần phân biệt tổng deadline, idle timeout, hạn băng thông và chính sách kích thước.

## 6. Phân bổ time budget cho một request cụ thể

Giả định API tạo một đơn **không thanh toán trực tiếp** có deadline tổng **1.200 ms**. Nhóm dùng phép đo ở tải đỉnh để lập budget minh họa:

| Công đoạn | Ngân sách tối đa | Ghi chú |
| --- | ---: | --- |
| Parse và xác thực token tại API | 50 ms | Không phụ thuộc login online cho đường có thể xác minh cục bộ theo policy |
| Policy check | 230 ms | Fail secure nếu thiếu quyết định |
| Inventory reservation | 350 ms | Cần idempotency theo order intent |
| Order database transaction | 250 ms | Bao gồm ghi outbox nếu cần |
| Response serialization | 70 ms | Có định dạng trạng thái rõ |
| Buffer vận hành | 250 ms | Dành cho scheduling, network jitter và overhead |
| **Tổng** | **1.200 ms** | Ngân sách ví dụ, không phải SLO production |

Các số là **phân bổ giới hạn**, không có nghĩa mỗi giai đoạn luôn sử dụng hết thời gian rồi mới qua giai đoạn tiếp. Nếu bước trước hoàn thành sớm, application vẫn phải giới hạn call sau bằng deadline còn lại.

### Công thức cơ bản

Gọi D là deadline toàn request; tại thời điểm t, **remaining budget** là:

\[
B_{\mathrm{remaining}} = \max(0, D - t)
\]

Một call i chỉ được chờ tối đa:

\[
T_i = \min(T_{i,\mathrm{configured}}, B_{\mathrm{remaining}} - B_{\mathrm{reserve}})
\]

Nếu T_i không dương, **không bắt đầu call mới**. Với deadline so sánh trong một process, dùng clock monotonic khi nền tảng hỗ trợ; khi lan truyền qua mạng cần xử lý sai lệch đồng hồ và giới hạn thời gian hợp lý.

### Ví dụ timeline

~~~text
t=0 ms       API nhận request, deadline còn 1.200 ms
t=40 ms      Authn xong, còn 1.160 ms
t=210 ms     Policy PERMIT, còn 990 ms
t=480 ms     Inventory reservation thành công, còn 720 ms
t=665 ms     Commit order + outbox, còn 535 ms
t=710 ms     Response hoàn tất, còn 490 ms

Khi Policy chưa phản hồi tới mốc per-call timeout:
  → Không tự cấp quyền
  → Không gọi Inventory hoặc ghi order
  → Trả lỗi tạm thời phù hợp, có audit/metrics cần thiết
~~~

**Điểm quan trọng:** nếu inventory đã commit reservation nhưng API timeout, application phải đối soát hoặc dùng idempotency key; timeout không chứng minh downstream đã rollback.

## 7. Ngân sách deadline và cancellation phải lan qua các lớp

Một parent request bị hủy nên phát tín hiệu ngừng công việc cho downstream khi chưa commit. Tuy nhiên **cancellation không đảm bảo rollback** đối với thao tác đã được downstream chấp nhận hoặc hoàn tất.

~~~mermaid
sequenceDiagram
    actor U as Client
    participant API as Order API
    participant P as Policy Service
    participant I as Inventory Service
    participant DB as Order DB
    U->>API: POST /orders (deadline)
    API->>P: Evaluate with propagated budget
    P-->>API: PERMIT
    API->>I: Reserve with idempotency key + timeout
    alt Inventory response hợp lệ
      I-->>API: Reservation ID
      API->>DB: Commit order + outbox
      DB-->>API: Committed
      API-->>U: 201 Created
    else Timeout / result unknown
      API-->>U: Pending/unknown or unavailable per contract
      API->>I: Reconcile by reservation key when safe
    end
~~~

### Những quy tắc cần thể hiện trong thiết kế

1. Parent truyền deadline hoặc timeout budget còn lại xuống dependency theo giao thức đáng tin.
2. Mỗi service áp trần của chính mình; không tin deadline vô hạn do client tự khai.
3. Khi cancel, đóng kết nối/pool resource hợp lý và dừng retry chưa cần thiết.
4. Với side effect đã gửi, lưu lại intent/job ID và kiểm tra trạng thái có thẩm quyền.
5. Không gọi lại tạo một reservation mới chỉ vì response bị mất.
6. Phân biệt **client canceled** với **downstream timeout** trong metrics và breaker.
7. Tránh timeout quá ngắn gây false failure và retry storm; cần đo thực tế.

Đối với thời gian tuyệt đối trong request headers, phải giới hạn độ tin cậy của timestamp do nguồn ngoài cung cấp. Có thể truyền duration budget nội bộ để giảm tác động clock skew, đồng thời bảo vệ không cho caller tùy ý mở rộng ngân sách.

## 8. Chọn timeout bằng dữ liệu, không bằng trực giác

Một cách tiếp cận là chọn timeout dựa trên phân bố độ trễ ở **tải thực tế** và số lỗi giả được chấp nhận. Ví dụ nếu chọn timeout quanh percentile cao của latency, cần kiểm tra phân bố theo vùng, tenant, thời điểm và mức tải.

Tuy nhiên:

- **P99 ở tải thường không phải P99 trong outage.** Phải thử khi queueing và resource contention tăng.
- Có call sở hữu side effect; timeout của caller không nhất thiết làm downstream dừng.
- Một kết nối mới cần DNS/TLS/handshake khác kết nối tái sử dụng.
- Deadline quá chặt tạo retry amplification, làm tình trạng xấu hơn.
- Deadline quá rộng làm pool cạn, tăng tail latency của request khác.
- Kết quả trung bình không cho biết tail latency hay starvation theo tenant.

### Quy trình định ngưỡng

1. Đo distribution latency theo dependency, endpoint, payload size, region và tải.
2. Xác định upper bound từ SLO của request cha và các bước còn lại.
3. Quyết định false-timeout budget và tác động bảo mật/transaction.
4. Chọn connection timeout, per-attempt timeout và overall deadline riêng.
5. Thử qua fault injection và tải đỉnh, đo pool, retry count, error codes.
6. Triển khai canary, quan sát và tinh chỉnh với owner của downstream.

Không có một ngưỡng timeout chung an toàn cho mọi service.

## 9. Retry có điều kiện: tăng availability nhưng cũng có thể khuếch đại lỗi

Một request đơn lẻ được retry quá nhiều lần có thể tạo nhiều lần tải lên downstream. Nếu 4 tầng độc lập đều tối đa thử 3 lần, số lời gọi tới tầng sâu nhất trong trường hợp xấu có thể đạt:

\[
3^4 = 81
\]

Đây là con số lý thuyết cho cấu hình mỗi tầng thực sự retry toàn bộ lệnh gọi con; các topology khác sẽ có số khác nhau. Dù vậy, nó minh họa **retry amplification**.

### Quy tắc retry an toàn

- Chỉ retry lỗi được xác định có khả năng tạm thời, không retry deny hoặc invalid credential.
- Dùng **exponential backoff kèm jitter**, giới hạn số lần và tổng thời gian.
- Tôn trọng Retry-After hoặc rate limit theo hợp đồng nhà cung cấp khi hợp lý.
- Dùng **retry budget** và giới hạn concurrency để tránh cả fleet đồng loạt tấn công downstream đang yếu.
- Với thao tác ghi, chỉ retry khi đã có idempotency contract hoặc biết chắc chưa tạo side effect.
- Không retry nếu deadline còn lại không đủ cho một lần thực hiện có ý nghĩa.
- Quan sát hiệu quả của retry: tỷ lệ cứu được request, chi phí tải và số duplicate.

### Backoff minh họa

Một chính sách giả định cho request đọc idempotent: lần đầu ngay; lần thử lại đầu tiên chờ ngẫu nhiên trong khoảng 0–100 ms; lần tiếp chờ trong khoảng 0–200 ms; sau đó dừng. Đây **không phải cấu hình tối ưu phổ quát**. Số lần còn được giới hạn bởi deadline toàn request và tổng retry budget.

**Jitter** giúp các instance không cùng retry tại một thời điểm. Tuy nhiên nếu nguồn outage kéo dài, tạm ngừng gọi bằng circuit breaker và giới hạn tài nguyên có thể hiệu quả hơn việc cứ thử lại.

## 10. Idempotency: ngăn timeout trở thành hai giao dịch

**Idempotency** nghĩa là nhiều lần gửi cùng một thao tác có cùng định danh sẽ không tạo thêm các hiệu ứng nghiệp vụ ngoài những gì hợp đồng quy định. Đây là thuộc tính rất quan trọng với tạo đơn, giữ tồn kho và thanh toán.

### Luồng tạo reservation

1. Client tạo request với idempotency key được sinh phù hợp và scope theo principal/tenant.
2. API ghi intent hoặc truyền cùng key sang Inventory Service.
3. Inventory lưu kết quả theo key và ngữ nghĩa payload đã xác minh.
4. Nếu response bị mất, caller tra kết quả bằng key hoặc thử lại có kiểm soát với **cùng key**.
5. Nếu key cũ được dùng với payload khác, hệ thống từ chối xung đột.
6. Key có TTL/retention phù hợp với cửa sổ giao dịch và đối soát; không xóa quá sớm làm tái tạo side effect.

### Ví dụ event

~~~json
{
  "request_id": "req-58a1",
  "tenant_ref": "tenant-A",
  "order_intent_ref": "intent-4be9",
  "idempotency_ref": "idem-91d2",
  "action": "inventory.reserve",
  "outcome": "unknown",
  "dependency": "inventory-primary"
}
~~~

Event này mô tả **kết quả không xác định**; nó không thể dùng làm bằng chứng reservation thất bại hoặc thành công. Không log raw tokens hoặc thông tin thanh toán nhạy cảm cùng idempotency key.

### Vì sao POST không đương nhiên an toàn để retry?

Một request có thể timeout **sau khi downstream commit nhưng trước khi caller nhận được response**. Với POST không có deduplication/reconciliation, lần thử thứ hai có thể tạo đơn, giữ chỗ hoặc trừ tiền lần nữa. Chỉ dùng HTTP method hoặc một trường tên Idempotency-Key không đủ; backend phải thực thi hợp đồng.

## 11. Circuit breaker giải quyết vấn đề nào?

**Circuit breaker** là cơ chế ở phía caller hoặc một tầng trung gian giúp tạm thời ngừng gọi dependency có tín hiệu thất bại/độ trễ vượt ngưỡng, nhằm giảm request vô ích và tránh lây lan quá tải. Nó **không sửa lỗi downstream**, không thay retry budget, không tự mang tính năng fallback an toàn, và không bảo đảm hệ thống sẽ phục hồi tức thì.

### Ba trạng thái điển hình

| Trạng thái | Hành vi | Ý nghĩa |
| --- | --- | --- |
| **CLOSED** | Gọi downstream bình thường và đo kết quả | Chưa đạt ngưỡng mở |
| **OPEN** | Từ chối gọi downstream ngay, trả fallback/error đã định nghĩa | Giảm tải và fail fast |
| **HALF_OPEN** | Cho lượng nhỏ request thử nghiệm tới downstream | Xác định có đủ điều kiện đóng lại |

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure / slow-call threshold reached
    Open --> HalfOpen: Open duration elapsed
    HalfOpen --> Closed: Sufficient successful probes
    HalfOpen --> Open: Probe failure / degradation
~~~

**OPEN không có nghĩa PERMIT.** Nếu circuit đang bảo vệ authorization service, mọi request thiếu một quyết định hợp lệ vẫn phải từ chối hoặc trả unavailable. Nếu circuit bảo vệ recommendation, API có thể trả danh mục công khai đã xác minh.

## 12. Các thông số quan trọng của circuit breaker

Một cấu hình có ý nghĩa phải thể hiện:

| Tham số | Vai trò | Cạm bẫy |
| --- | --- | --- |
| Minimum calls | Chỉ xét tỷ lệ lỗi khi đã có đủ quan sát | Một lỗi duy nhất làm mở mạch toàn fleet |
| Sliding window | Khoảng mẫu theo thời gian hoặc số lần gọi | Cửa sổ quá ngắn làm trạng thái dao động |
| Failure-rate threshold | Tỷ lệ call kỹ thuật thất bại để mở | Tính cả DENY hợp lệ khiến circuit mở sai |
| Slow-call threshold | Tỷ lệ call vượt latency được coi chậm | Không phân biệt downstream chậm và client abort |
| Open duration | Thời gian chờ trước khi probe | Quá ngắn gây thác lũ thử lại; quá dài kéo outage |
| Half-open permitted calls | Giới hạn số probe cùng lúc | Toàn bộ fleet probe đồng thời gây quá tải |
| Success criteria | Điều kiện đủ để đóng mạch | Một request thành công chưa chứng minh downstream đã khỏe |
| Error classification | Lỗi nào tính vào state | 401/403, invalid token bị coi là lỗi hạ tầng |
| Fallback policy | Trả gì khi mạch mở | Nhánh bypass bảo mật hoặc trả thành công giả |
| Observability | Events, reasons, durations và ownership | Không biết mạch đang Open suốt nhiều giờ |

### Bộ thông số hoàn toàn minh họa

~~~yaml
dependency: recommendation-service
circuit_breaker:
  sliding_window_type: count
  sliding_window_size: 40
  minimum_number_of_calls: 20
  failure_rate_threshold_percent: 50
  wait_duration_in_open_state_ms: 5000
  permitted_half_open_calls: 3
  slow_call_duration_ms: 300
  slow_call_rate_threshold_percent: 70
fallback:
  action: omit_nonessential_recommendations
  response_label: degraded
~~~

Giá trị trong ví dụ **không được bê nguyên vào production**. Ngưỡng cần dựa trên phân bố thực tế, tải và mức độ thiết yếu. Nhiều thư viện cung cấp các tên tham số tương tự nhưng semantics khác nhau; cần đọc contract của thư viện đang dùng.

## 13. Khi nào circuit breaker mở? Bài toán tỷ lệ, cỡ mẫu và nhiễu

Giả sử cửa sổ có 40 lời gọi gần nhất tới Inventory Service, trong đó 24 thành công và 16 timeout. Failure rate:

\[
\frac{16}{40}\times100\%=40\%
\]

Nếu ngưỡng mở là 50% với minimum calls = 20, **chưa mở theo ngưỡng failure rate** (giả sử không có điều kiện mở khác). Nếu 22/40 timeout thì 55%, có thể mở nếu các điều kiện đi kèm đều thỏa.

### Vì sao minimum calls cần thiết?

Một dependency được gọi một lần mỗi giờ không nên tự động mở mạch trong 30 phút vì một timeout đơn lẻ nếu điều đó làm gián đoạn toàn bộ tác vụ. Ngược lại, một dependency khối lượng lớn có thể cần phát hiện lỗi nhanh để không chiếm pool.

### Tính chậm riêng với tính lỗi

Một call phản hồi thành công sau 3 giây có thể vẫn **làm cạn tài nguyên** khi request cha chỉ có 1 giây. Một breaker có thể theo dõi slow-call rate bên cạnh failure rate, nhưng cần đo slow threshold hợp lý và không mở mạch chỉ vì client cố ý truyền deadline quá ngắn.

### Chọn rolling window có ý nghĩa

- Cửa sổ **theo count** phản ứng dựa trên số request đã quan sát.
- Cửa sổ **theo thời gian** phản ứng theo khoảng đo định nghĩa.
- Cửa sổ quá ngắn dễ dao động; cửa sổ quá dài có thể chậm nhận ra outage.
- Một lỗi của 1 tenant không nhất thiết khiến tất cả tenant phải bị chặn, nhưng partition breaker quá nhỏ sẽ tạo nhiều trạng thái/pool khó quản lý.

**Breaker phải dựa trên lỗi của dependency chứ không dựa trên ý định “mở đường dự phòng”.**

## 14. Chọn đơn vị circuit breaker để tránh lây lỗi giữa tenant

Một breaker duy nhất cho mọi loại request có thể gây collateral damage:

- Recommendation lỗi cho tenant A làm tắt cả recommendation của tenant B.
- API trả 403 vì actor không có quyền nhưng được đếm là lỗi khiến Policy breaker Open.
- Request download file lớn làm những request đọc metadata ngắn bị coi chậm.
- Một upstream attacker gửi hàng nghìn request có input sai để kích hoạt breaker.

### Cách phân nhóm

Chọn key cho breaker theo nhu cầu: dependency, endpoint group, vùng, workload, provider hoặc tenant class. Không tự tạo một breaker mỗi user vô hạn, vì chi phí memory và state quản lý có thể lớn.

| Mô hình | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Mỗi dependency một breaker | Đơn giản, dễ quan sát | Có thể gây blast radius rộng |
| Mỗi endpoint/operation | Phân loại read/write và latency | Nhiều state hơn; cần inventory |
| Mỗi region/provider | Cô lập outage theo nguồn | Cần route/health state đáng tin |
| Theo tenant class hoặc quota pool | Hạn chế noisy-neighbor | Dễ nổ số state nếu key tùy ý |
| Kết hợp breaker + bulkhead | Giới hạn cả số call và tài nguyên | Cấu hình/phép thử phức tạp hơn |

**Không tin tenantId do client tự khai để phân mạch**. Tenant context phải được xác minh tại boundary tương ứng; nếu không attacker có thể thao túng thống kê và chiếm tài nguyên.

## 15. Closed, Open và Half-open trong một timeline thực tế

Xét một breaker bảo vệ Recommendation Service, sử dụng một window đủ mẫu. Giả định sự cố diễn ra lúc 14:00:

~~~text
14:00:00  CLOSED: đa số request trả thành công.
14:00:03  Lỗi 5xx và timeout tăng, window đủ minimum calls.
14:00:04  Failure threshold vượt ngưỡng, CLOSED → OPEN.
14:00:04  API bỏ call recommendation, trả sản phẩm public có kiểm chứng.
14:00:09  Hết thời gian OPEN, chuyển sang HALF_OPEN.
14:00:09  Chỉ 3 probe được phép, những request khác vẫn fail fast/degrade.
14:00:10  Probe #1 success, #2 success, #3 timeout.
14:00:10  HALF_OPEN → OPEN, mở thêm theo chính sách.
14:00:17  HALF_OPEN lần sau, các probe đủ điều kiện thành công.
14:00:18  HALF_OPEN → CLOSED, lưu lượng thường tăng có kiểm soát.
~~~

Trong ví dụ trên, việc một probe thất bại làm mở lại mạch là một **policy lựa chọn**. Một số thư viện yêu cầu nhiều mẫu hơn hoặc hỗ trợ tỷ lệ lỗi khác. Cần ghi chính xác semantics của thư viện sử dụng.

### Ngăn mạch đóng/mở liên tục

Hiện tượng **flapping** xảy ra khi dependency phục hồi từng phần. Các kỹ thuật:

- Dùng minimum samples và sliding window phù hợp.
- Giới hạn half-open probes và tăng dần lưu lượng trở lại.
- Đặt thời gian Open có backoff/jitter khi outage kéo dài, nếu được thư viện và SLO hỗ trợ.
- Không để probe có payload nặng hoặc có tác dụng phụ nguy hiểm.
- Kết hợp bulkhead và concurrency limit để upstream không ập xuống ngay khi đóng mạch.
- Theo dõi số lần transition và nguyên nhân để phát hiện ngưỡng quá nhạy.

**Không được gọi một API thanh toán thật chỉ để làm health probe** nếu mỗi lần gọi có thể tạo side effect. Dùng probe an toàn hoặc request nghiệp vụ được kiểm soát bằng idempotency và trạng thái.

## 16. Circuit breaker cho Policy Service: fail fast nhưng vẫn deny by default

Đây là phần quan trọng nhất về an toàn. Nếu Policy Service mở circuit, caller không được lược bỏ authorization như một bước không thiết yếu.

### Hợp đồng quyết định

~~~typescript
type AuthorizationDecision =
  | {
      kind: "permit";
      actorId: string;
      tenantId: string;
      action: string;
      resourceId: string;
      policyVersion: string;
      validUntilMs: number;
    }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; reasonCode: string }
  | { kind: "invalid"; reasonCode: string };

function isPermitForRequest(
  result: AuthorizationDecision,
  request: {
    actorId: string;
    tenantId: string;
    action: string;
    resourceId: string;
  }
): boolean {
  return result.kind === "permit"
    && result.actorId === request.actorId
    && result.tenantId === request.tenantId
    && result.action === request.action
    && result.resourceId === request.resourceId
    && result.validUntilMs > Date.now();
}
~~~

Đây là **một phần rất nhỏ** của xác minh quyền. Production còn cần xác minh provenance của quyết định, policy version, signature/transport, resource state, revocation và các điều kiện cụ thể. Đừng để caller tùy ý tạo object có kind = permit.

### Ma trận trạng thái Policy breaker

| Trạng thái Policy breaker | Kiểm soát đã có | Hành vi với lệnh đọc/ghi nhạy cảm |
| --- | --- | --- |
| CLOSED | Policy decision PERMIT hợp lệ | Tiếp tục theo scope và domain rules |
| CLOSED | Policy DENY | Từ chối; không tính DENY là lỗi hạ tầng |
| CLOSED | Policy result invalid | Từ chối/không khả dụng, cảnh báo về nguồn |
| OPEN | Không thể lấy quyết định hiện hành | Không thực hiện; trả unavailable hoặc deny theo hợp đồng |
| HALF_OPEN | Probe chưa trả kết quả | Không tự cho phép request khác |
| HALF_OPEN | Probe thành công hợp lệ | Chỉ xử lý call được phép và có decision riêng |

Nếu ứng dụng có **offline signed policy bundle** được phê duyệt, nó chỉ có thể dùng cho các tác vụ đã định nghĩa, với nguồn tin cậy, độ mới, phạm vi và mô hình thu hồi đúng. Không mặc định tái sử dụng quyết định cũ cho hành động xuất PII hoặc cấp admin cần quyền hiện hành.

### Tách lỗi policy khỏi lỗi nghiệp vụ

Một Policy API trả 403/decision DENY hợp lệ **không phải sự cố của dịch vụ**. Nếu tính mọi DENY thành failure, một attacker có thể gửi request trái quyền để cố tình mở breaker và gây DoS.

Ngược lại, HTTP 200 nhưng chữ ký kết quả sai hoặc không khớp tenant không phải permit; nó phải được xử lý như invalid response với tín hiệu security riêng.

## 17. Timeout trong thanh toán: kết quả chưa biết không phải thất bại

HarborOrders gọi provider để capture tiền. Một kịch bản đặc trưng:

1. Order API gửi capture với payment attempt ID và idempotency key.
2. Provider commit capture ở hệ thống của họ.
3. Mạng bị đứt trước khi caller nhận response.
4. Timeout được kích hoạt; caller **không biết** tiền đã bị trừ hay chưa.

Nếu ứng dụng đánh dấu FAILED rồi tạo capture mới qua provider khác, khách có thể bị trừ tiền hai lần. Nếu đánh dấu PAID mà chưa có bằng chứng, có thể giao hàng khi chưa thu tiền.

### State machine

~~~mermaid
stateDiagram-v2
    [*] --> Initiated
    Initiated --> Submitted: Request với idempotency key
    Submitted --> Confirmed: Bằng chứng provider xác nhận
    Submitted --> Rejected: Provider từ chối cuối cùng
    Submitted --> Unknown: Timeout / response thất lạc
    Unknown --> Reconciling: Tra status/webhook đáng tin
    Reconciling --> Confirmed: Status khớp và hợp lệ
    Reconciling --> Rejected: Provider xác minh chưa xử lý/đã từ chối
    Reconciling --> Unknown: Chưa có kết quả đáng tin
~~~

### Hợp đồng với payment circuit breaker

- **OPEN:** dừng gửi request capture mới trên đường phụ thuộc đang lỗi, không đổi đơn hàng thành PAID.
- **HALF_OPEN:** không dùng capture có tác dụng phụ như health check ngẫu nhiên. Nếu thử bằng request thật, phải theo hợp đồng idempotency và quyền kinh doanh cho phép.
- **Timeout sau submit:** trạng thái UNKNOWN và lưu payment attempt, không lặp bằng key mới.
- **Provider dự phòng:** chỉ xem xét sau khi biết chắc trạng thái giao dịch trước và hợp đồng giữa hai provider; idempotency của hai provider thường không tự liên thông.
- **Status lookup/webhook:** phải xác thực nguồn, signature, invoice/order/amount/currency và chống replay.
- **Order fulfillment:** không phát hàng theo trạng thái chưa xác minh.

**Circuit breaker giúp bảo vệ tài nguyên upstream**, không thể tự xác định một giao dịch đã được provider commit hay chưa. Reconciliation là trách nhiệm khác.

## 18. Recommendation có thể degraded, nhưng dữ liệu fallback vẫn cần trust

Khác với authorization hoặc payment, recommendation thường là chức năng tùy chọn. Khi breaker mở, Order API có thể:

1. Không hiển thị mục gợi ý, vẫn cho tiếp tục các tác vụ chính.
2. Hiển thị danh mục **công khai đã được xác minh**, còn hiệu lực trong giới hạn TTL.
3. Thông báo degraded state khi UX/hợp đồng yêu cầu, không che lấp lỗi nghiệp vụ khác.

### Những điều kiện không được bỏ

- Cache không chứa giá riêng theo tenant hoặc dữ liệu khách hàng nếu được dùng cho toàn bộ user.
- Không trả nội dung đã chuyển private hoặc bị xóa mà cache chưa cập nhật theo yêu cầu.
- Có giới hạn staleness và kiểm tra nguồn, phiên bản, data classification.
- Không sử dụng URL tự do từ downstream như một đích gọi nội bộ nếu chưa kiểm soát SSRF.
- Không cho client bật “skip authorization” bằng query flag để buộc fallback.

**Degradation an toàn** nghĩa là giảm năng lực ít rủi ro, không thay thế một tính năng bảo mật bằng hành vi cho phép vô điều kiện.

## 19. Bulkhead, concurrency limits và load shedding

Breaker có thể mở sau một số quan sát lỗi, nhưng trước khi đạt ngưỡng, các request chậm vẫn có thể chiếm toàn bộ connection pool. **Bulkhead** cách ly tài nguyên theo nhóm dependency hoặc loại công việc.

| Cơ chế | Bảo vệ điều gì? | Điểm khác circuit breaker |
| --- | --- | --- |
| Timeout/deadline | Không giữ một request quá lâu | Giới hạn thời gian cho từng việc |
| Circuit breaker | Không tiếp tục gọi nguồn đang lỗi liên tục | Dựa trên trạng thái sức khỏe |
| Bulkhead | Không cho một dependency chiếm hết pool | Giới hạn tài nguyên và đồng thời |
| Queue limit | Không nhận vô hạn công việc chưa xử lý | Giới hạn backlog |
| Rate limiter | Giới hạn tốc độ theo principal/tenant/route | Kiểm soát lượng đầu vào |
| Load shedding | Từ chối việc ít ưu tiên khi quá tải | Bảo vệ khả năng phục vụ cốt lõi |
| Retry budget | Không khuếch đại lỗi downstream | Giới hạn số lời gọi bổ sung |

### Ví dụ quota pool

~~~text
Order API (một instance)
  Inventory call permits: 30 concurrent
  Payment status lookup: 10 concurrent
  Recommendation: 8 concurrent
  Audit/outbox resources: dedicated policy and capacity

Nếu Recommendation chậm:
  8 permits được sử dụng → request mới dùng fallback/degraded.
  Không để Recommendation chiếm 100% connection của Inventory.
~~~

Số permits chỉ minh họa. Cần đo throughput, latency, thread/connection usage và queueing. Một semaphore đặt tại mỗi instance không kiểm soát được **tổng lưu lượng toàn fleet** nếu số instance tăng đột ngột; có thể cần phối hợp rate limit hoặc capacity với downstream.

### Không để starvation trở thành vượt quyền

Khi một pool hết tài nguyên, hệ thống có thể fail fast hoặc trả 429/503. Tuy nhiên không được chuyển sang một database superuser, bỏ qua tenant isolation hoặc tắt audit chỉ để giảm tải.

## 20. Trình tự thiết kế: deadline → bulkhead → breaker → call → result

Một request tới dependency thường đi qua nhiều lớp resilience có mục tiêu riêng. Sơ đồ khái niệm:

~~~mermaid
flowchart TD
    A["Use case: actor/action/resource"] --> B{"Có deadline budget?"}
    B -->|"Không"| U["Unavailable / timeout safely"]
    B -->|"Có"| C{"Bulkhead có capacity?"}
    C -->|"Không"| L["Load shed / fail fast"]
    C -->|"Có"| D{"Circuit cho phép call?"}
    D -->|"Không"| F["Fallback theo hợp đồng từng tác vụ"]
    D -->|"Có"| E["Call dependency với timeout + identity"]
    E --> G{"Result class?"}
    G -->|"Success valid"| H["Validate semantics + security invariant"]
    G -->|"Transient failure"| R["Record failure, retry nếu đủ điều kiện"]
    G -->|"Business DENY"| I["Record as valid deny, never permit"]
    G -->|"Invalid/untrusted"| J["Reject and trigger security handling"]
    R --> B
    H --> K["Execute permitted next step"]
~~~

**Thứ tự triển khai cụ thể** có thể khác giữa thư viện, nhưng cần giữ invariants:

- Không giữ bulkhead permit khi call đã bị từ chối mở circuit mà không cần.
- Không để retry loop bỏ qua deadline hoặc acquire thêm tài nguyên vô hạn.
- Không coi nhánh Fallback như một PEP cấp quyền mới.
- Không bỏ qua lớp security validation của result khi circuit đóng.
- Ghi metrics rõ attempt vs request và nguyên nhân fail-fast.

## 21. Pseudocode TypeScript: phối hợp timeout, breaker và bulkhead

Ví dụ sau mô tả **hợp đồng orchestration**. Các interface như CircuitBreaker, Bulkhead, invokeWithTimeout và classifyResult là các thành phần giả định cần có implementation được kiểm thử. Pseudocode không nhằm thay thế thư viện resilience production.

~~~typescript
type CallFailure =
  | { kind: "timeout"; retryable: true }
  | { kind: "unavailable"; retryable: true }
  | { kind: "rate_limited"; retryable: true; retryAfterMs: number }
  | { kind: "invalid_response"; retryable: false }
  | { kind: "business_deny"; retryable: false };

type CallResult<T> =
  | { kind: "success"; value: T }
  | { kind: "failure"; failure: CallFailure };

interface Clock {
  monotonicNowMs(): number;
}

interface CircuitBreaker {
  tryAcquireCallPermission(): boolean;
  recordSuccess(): void;
  recordFailure(reason: string): void;
  recordIgnoredResult(): void;
}

interface Bulkhead {
  tryAcquire(): (() => void) | null; // release callback
}

async function protectedCall<T>(
  deps: {
    clock: Clock;
    breaker: CircuitBreaker;
    bulkhead: Bulkhead;
    invokeWithTimeout: (timeoutMs: number) => Promise<CallResult<T>>;
  },
  deadlineMonotonicMs: number,
  configuredAttemptTimeoutMs: number
): Promise<CallResult<T>> {
  const remainingMs = deadlineMonotonicMs - deps.clock.monotonicNowMs();
  if (remainingMs <= 0) {
    return { kind: "failure", failure: { kind: "timeout", retryable: true } };
  }

  const release = deps.bulkhead.tryAcquire();
  if (!release) {
    return {
      kind: "failure",
      failure: { kind: "unavailable", retryable: true }
    };
  }

  try {
    if (!deps.breaker.tryAcquireCallPermission()) {
      return {
        kind: "failure",
        failure: { kind: "unavailable", retryable: true }
      };
    }

    const timeoutMs = Math.min(configuredAttemptTimeoutMs, remainingMs);
    // invokeWithTimeout phải thực sự hủy call hoặc giới hạn tài nguyên;
    // Promise.race đơn độc KHÔNG dừng network operation.
    const result = await deps.invokeWithTimeout(timeoutMs);

    if (result.kind === "success") {
      deps.breaker.recordSuccess();
      return result;
    }

    if (result.failure.kind === "business_deny") {
      deps.breaker.recordIgnoredResult();
    } else {
      deps.breaker.recordFailure(result.failure.kind);
    }
    return result;
  } finally {
    release();
  }
}
~~~

### Phạm vi và cảnh báo với mã minh họa

1. Code chỉ điều phối **một attempt**, không triển khai retry policy, fallback policy hay state machine đầy đủ.
2. Phân loại outcome cho breaker (ví dụ rate_limited, invalid_response) phải tuân hợp đồng riêng; ví dụ trên đơn giản hóa thành recordFailure, không là mặc định cho mọi dependency.
3. Half-open permission và transition trong thực tế phải thread-safe/concurrency-safe, chống double release và race.
4. Cancellation phải thật sự tác động lên client transport; Promise.race mà không abort có thể làm operation vẫn chạy sau timeout.
5. Business DENY là kết quả chính sách hợp lệ: nó **không được** trở thành PERMIT và không được tính như downstream outage.
6. Nếu invokeWithTimeout throw exception thay vì trả CallResult, production code phải phân loại/cập nhật breaker đúng và giải phóng tài nguyên. Ví dụ này cố tình bỏ exception mapping để tập trung vào hợp đồng.
7. Với side effect đã gửi, một timeout không đủ để biết downstream đã commit; tầng nghiệp vụ phải dùng idempotency và reconciliation.

### Chính sách fallback nằm ngoài generic resilience wrapper

Không viết hàm chung “khi breaker mở thì trả true”. Order use case quyết định:

- Policy unavailable → từ chối/tạm không khả dụng.
- Inventory reservation unknown → pending hoặc đối soát, chưa khẳng định đã giữ hàng.
- Payment unknown → trạng thái cần xác minh.
- Recommendation unavailable → bỏ mục gợi ý hoặc public snapshot phù hợp.

Đây là sự phân tách giữa **cơ chế resilience** và **quy tắc security/business**.

## 22. Tạo HTTP client có timeout thực sự và giới hạn transport

Một anti-pattern là dùng Promise.race để trả lỗi timeout nhưng HTTP request bên dưới vẫn đang chạy và vẫn giữ socket. Pseudocode sử dụng AbortController:

~~~typescript
async function fetchJsonWithDeadline(
  url: string,
  timeoutMs: number,
  trustedHeaders: Record<string, string>
): Promise<unknown> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: trustedHeaders,
      signal: controller.signal,
      redirect: "error"
    });

    if (!response.ok) {
      throw new DownstreamHttpError(response.status);
    }
    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}
~~~

Ví dụ **không bao quát tất cả điều kiện production**: cần truyền abort signal từ parent và gộp theo cách được runtime hỗ trợ, giới hạn kích thước response/stream, xử lý DNS/connect/TLS, schema validation, bảo vệ endpoint khỏi SSRF và kiểm soát pooling. Một AbortSignal chỉ giúp client ngừng chờ/gửi tiếp, **không cam kết side effect ở server đã bị hủy**.

### Bảo vệ trust boundary khi đổi endpoint

Không tự đổi URL từ HTTPS sang HTTP vì TLS handshake timeout. Không tin URL do client cung cấp để truy cập mạng nội bộ. Đối với provider dự phòng, phải xác minh allowlist endpoint, certificate/trust anchor, credentials, tenant routing và hợp đồng dữ liệu trước khi chuyển lưu lượng.

## 23. Nhiều instance: breaker cục bộ, đồng bộ trạng thái và retry storm

Trong HarborOrders có 60 API instances. Nếu mỗi instance có breaker riêng, tất cả đều có thể ở CLOSED khi downstream bắt đầu lỗi, dẫn đến hàng nghìn call hỏng trước khi đủ dữ liệu thống kê. Khi thời gian Open của các instance hết gần như đồng thời, chúng có thể đồng loạt gửi probe.

### Những lựa chọn thiết kế

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Breaker cục bộ từng process | Không tạo dependency điều phối mới; phản ứng nhanh | State khác nhau, half-open probes có thể quá nhiều |
| Centralized rate/concurrency limit | Kiểm soát tổng tải tới dependency | Tạo control plane phụ thuộc mới |
| Service mesh/sidecar outlier detection | Policy chung tại kết nối | Có thể không hiểu semantics nghiệp vụ và security |
| Shared/coordination breaker state | Quan sát toàn fleet và hạn chế probe tập thể | Độ trễ, split brain, điểm lỗi điều phối |
| Adaptive capacity + load shedding | Phản ứng theo sức chứa downstream | Khó tuning, cần test fairness |

Không có một mô hình luôn tốt. **Breaker cục bộ** thường là điểm xuất phát đơn giản; có thể bổ sung concurrency limit, jitter trong Open duration, hợp đồng backpressure và metrics ở cấp fleet. Nếu sử dụng state tập trung, cần thiết kế nó không trở thành dependency khiến chính hệ thống resilience bị lỗi dây chuyền.

### Security failure mode khi breaker dùng chung

Nếu một nhóm user gửi request sai chữ ký hoặc thiếu quyền và các sự kiện này được tính như 5xx, attacker có thể mở breaker cho toàn tenant khác. Vì vậy cần phân loại lỗi rõ và áp quota trước downstream, không để lỗi client giả mạo sức khỏe dịch vụ.

## 24. Breaker không phải health check, health check không phải authorization

Một endpoint /health có thể trả 200 trong khi service xử lý authorization sai; ngược lại, một yêu cầu nghiệp vụ hợp lệ bị DENY có thể là dấu hiệu policy đang làm việc đúng.

### Tách ba lớp tín hiệu

1. **Liveness:** process có hoạt động không?
2. **Readiness:** instance có đủ điều kiện nhận loại lưu lượng dự kiến không?
3. **Correctness/security canary:** kết quả có đáp ứng các bất biến về actor, tenant, state, integrity và provenance không?

Circuit breaker thường quan sát **kết quả call thực tế** hoặc health signal đã được định nghĩa phù hợp. Không chuyển từ health=200 sang mặc định mọi business action được chấp nhận.

### Ví dụ canary policy

Tạo hai principal thử nghiệm: actor A có quyền đọc resource A, actor B không có quyền. Khi chạy canary:

- Request của A phải có kết quả PERMIT hợp lệ.
- Request của B phải bị DENY.
- Nếu policy unavailable, không request nào tự trở thành allow.
- Kết quả được audit/metric theo đúng loại mà không lộ dữ liệu nhạy cảm.

Kiểm thử sự kiện được phép quan sát từ đầu đến cuối cho thấy **kiểm soát còn cưỡng chế**, không chỉ process còn sống.

## 25. Observability: đo request, attempt và chuyển trạng thái riêng

Các chỉ số nên phân biệt:

| Metric | Dùng để làm gì? | Dễ diễn giải sai khi nào? |
| --- | --- | --- |
| Request success/latency | Trải nghiệm end-user | Trả 2xx nhưng trạng thái nghiệp vụ sai |
| Downstream attempt count | Chi phí gọi thực tế | Retry nhiều lần làm số attempt cao hơn request |
| Timeout count by dependency | Chỉ ra chỗ vượt thời gian | Lỗi client abort bị gán nhầm timeout |
| Breaker state/transition | Khi nào OPEN/HALF_OPEN/CLOSED | Không có tag nguyên nhân |
| Open duration | Thời gian không gọi downstream | Không đo được sự cố bị che bởi fallback |
| Half-open probe outcomes | Đánh giá phục hồi | Probe thành công nhưng business semantics sai |
| Retry amplification ratio | Tổng attempts / original requests | Không phân nhóm theo call type |
| Bulkhead rejections | Khi pool đã đầy | Không phân biệt với circuit fail fast |
| Deadline budget exhausted | Request không đủ thời gian gọi tiếp | Các bước trước chiếm budget vì thiết kế |
| Security DENY/UNAVAILABLE | Kiểm soát quyền và sự cố policy | Gộp hai loại làm sai tỷ lệ tấn công |
| Payment UNKNOWN backlog | Công việc cần đối soát | Tự xóa pending theo timeout không có bằng chứng |
| Degraded-mode rate | Mức độ fallback thực tế | Một trang degraded nhưng báo "healthy" hoàn toàn |

### Trace có ngữ nghĩa

~~~text
trace_id: trace-92a1
request_id: req-014b
tenant_class: enterprise
operation: order.create
deadline_budget_ms: 1200
policy: permit / 170 ms
inventory: timeout / 350 ms / breaker=CLOSED
order_commit: not_started
api_outcome: unavailable
retry_attempts: 0
~~~

Trace minh họa không chứa token, email, secret hoặc thông tin đơn hàng. Trong thực tế cần kiểm soát cardinality của nhãn metrics và bảo vệ logs/traces theo classification và retention.

**Một con số latency đẹp khi breaker OPEN chưa đủ**. Cần giám sát tỷ lệ yêu cầu phải suy giảm/từ chối và khả năng phục hồi downstream, đồng thời không được làm mờ false permits.

## 26. Alerting và SLO khi service đang degraded

Đặt alert theo tác động, không chỉ theo việc circuit chuyển trạng thái. Một Open ngắn của recommendation có thể chấp nhận; Policy breaker Open kéo dài có thể ngăn mọi thao tác nhạy cảm.

| Tín hiệu | Ưu tiên minh họa | Phản ứng |
| --- | --- | --- |
| Policy unavailable tăng trên luồng nhạy cảm | Cao | Xác minh identity, PDP, cache và trust anchors, bảo vệ fail secure |
| Payment UNKNOWN tăng | Cao | Dừng retry không an toàn, đối soát payment attempts |
| Inventory timeout và pool gần đầy | Cao | Kiểm tra overload, shed tải, khống chế retries |
| Recommendation breaker Open ngắn | Trung bình/thấp | Theo dõi degraded UX và dependency |
| Breaker flapping nhiều lần | Trung bình/cao tùy tác động | Review thresholds/probes và downstream health |
| TLS verification thất bại trên provider | Security incident | Không đổi sang kênh không mã hóa |
| Audit pipeline mất sự kiện bắt buộc | Cao | Áp contract fail-secure, bảo toàn bằng chứng |
| Canary cross-tenant bất ngờ PERMIT | Critical | Dừng luồng rủi ro, điều tra ngay |

### SLI phải phản ánh nghiệp vụ

Với Order API, có thể theo dõi cả **tỷ lệ tạo đơn hợp lệ thành công**, **tỷ lệ tạo đơn bị từ chối vì lỗi dependency**, **độ trễ** và **số đơn có trạng thái UNKNOWN cần đối soát**. Một 202 Accepted đúng nghĩa không phải một order đã được thanh toán; KPI không được đếm chung khi semantics khác nhau.

Chỉ số tổng không được che sự cố ở một tenant hoặc vùng. Cần phân nhóm theo tính trọng yếu mà không dùng dữ liệu cá nhân làm metric labels.

## 27. Hợp đồng API: phản hồi đúng khi timeout và breaker OPEN

Một client không nên phải đoán trạng thái từ chuỗi “Something went wrong”.

| Kịch bản | HTTP gợi ý | Nội dung quan trọng |
| --- | --- | --- |
| Token không hợp lệ | 401 | Không thực thi use case |
| Policy trả DENY | 403 hoặc 404 theo threat model | Không tiết lộ dữ liệu trái quyền |
| Policy unavailable / breaker OPEN | 503 | Lỗi tạm thời, không tự cấp quyền |
| Quá tải/rate limit | 429 hoặc 503 | Backoff/retry guidance khi phù hợp |
| Request vượt deadline | 504 ở gateway hoặc lỗi miền API tương ứng | Không khẳng định transaction chưa commit |
| Reservation/Payment UNKNOWN sau submit | 202/status resource hoặc mã miền nghiệp vụ phù hợp | Có request/attempt ID và cơ chế đối soát |
| Recommendation optional unavailable | 200 với phần lõi đúng hoặc metadata degraded phù hợp | Không trả dữ liệu giả nhạy cảm |
| Optimistic concurrency conflict | 409 | Client có thể lấy trạng thái mới và quyết định lại |

**Đây là lựa chọn gợi ý**, còn phải phù hợp contract HTTP, proxy và trạng thái thật. HTTP 504 được trả bởi gateway không đồng nghĩa downstream đã rollback. HTTP 202 chỉ phù hợp nếu hệ thống thật sự **đã lưu ý định bền vững** để xử lý sau.

### Mẫu response trạng thái chưa xác định

~~~json
{
  "request_id": "req-58a1",
  "order_intent_id": "intent-4be9",
  "state": "pending_verification",
  "message": "Yêu cầu đã được tiếp nhận và đang được xác minh.",
  "status_resource": "/v1/order-intents/intent-4be9"
}
~~~

Chỉ trả status_resource nếu caller có quyền tra cứu intent đó; endpoint trạng thái không được trở thành đường dò order của tenant khác.

## 28. Kiểm thử timeout: phân biệt lỗi trước gửi và sau khi downstream commit

Một timeout ở client có thể xảy ra ở nhiều thời điểm:

1. Không kết nối được với dependency.
2. Kết nối được nhưng chưa gửi hết request.
3. Dependency đã nhận và đang xử lý.
4. Dependency đã commit nhưng response chưa tới caller.
5. Caller nhận headers nhưng body stream bị ngắt.

Các tình huống 3 và 4 đặc biệt nguy hiểm cho lệnh ghi. Nếu không biết server đã xử lý tới đâu, hệ thống phải có **idempotency/reconciliation contract**.

### Ma trận thử nghiệm

| Kịch bản | Cách tạo lỗi | Kết quả cần chứng minh |
| --- | --- | --- |
| DNS không trả kết quả | Giả sự cố resolver | Fail fast trong budget, không treo thread |
| TLS handshake treo | Stall handshake test | Có timeout; không bỏ chứng chỉ để tiếp tục |
| Connect bị reset | Inject connection reset | Phân loại transient, retry đúng budget |
| Server đọc request rồi không trả | Stall response | Timeout/cancel, pool không rò |
| Slow response hợp lệ | Delay thấp hơn và cao hơn ngưỡng | Không mở mạch nhầm hoặc chờ vô hạn |
| Partial response | Cắt body giữa chừng | Không dùng JSON/schema chưa xác minh |
| Retry sau client abort | Cancel parent request | Không tạo thêm side effect không cần thiết |
| Inventory đã commit, response mất | Drop reply sau commit | Reservation không bị tạo trùng |
| Payment đã capture, response mất | Drop reply sau commit | Order ở UNKNOWN, đối soát không double capture |
| Clock skew hoặc deadline thiếu | Thay timestamp budget | Không tin mốc thời gian không hợp lệ từ client |

### Cách đo test

Mỗi test cần ghi request ID, idempotency key reference, thời điểm, cấu hình deadline, số attempts, trạng thái breaker, outcome và DB/provider state. Không chỉ assert “có exception timeout” mà phải xác minh **không có side effect sai hoặc rò tài nguyên**.

## 29. Kiểm thử circuit breaker: state, tải và khả năng tự hồi phục

State machine chỉ có giá trị nếu test chứng minh threshold và transition đúng dưới concurrency thực.

### Test theo từng trạng thái

- **CLOSED:** success được ghi nhận đúng, DENY hợp lệ không làm tăng failure count, timeout được phân loại.
- **CLOSED → OPEN:** đạt minimum calls và vượt ngưỡng thì chỉ những call tiếp theo bị fail fast theo chính sách.
- **OPEN:** không phát sinh request downstream nghiệp vụ ngoài probe được cho phép; fallback đúng theo từng use case.
- **OPEN → HALF_OPEN:** có delay phù hợp, không mở toàn bộ concurrency ngay lập tức.
- **HALF_OPEN success:** đủ số probe hợp lệ và điều kiện đóng; không reset quá sớm.
- **HALF_OPEN failure:** quay lại OPEN theo policy, không phát sinh thác lũ.
- **Flapping:** giảm oscillation với sliding window và giới hạn probe.
- **Config change:** ngưỡng mới được version, audit, rollback khi cần; không tự mở quyền.

### Test dưới concurrency

~~~text
Giả định:
  100 request đồng thời
  Breaker HALF_OPEN cho 3 probes
  Bulkhead tối đa 20 calls đến dependency

Mong đợi:
  Không quá 3 half-open probes thực sự được gửi theo policy.
  Các request khác nhận fallback/error đúng và nhanh.
  Không double-release bulkhead permits.
  Không có race khiến breaker đóng từ một success đơn lẻ.
  Không có request nhạy cảm được permit thiếu policy.
~~~

Nếu hệ thống nhiều instance, cần đo cả tổng số probe toàn fleet; mỗi instance có 3 permits không có nghĩa toàn hệ thống chỉ gửi 3 probes.

## 30. Fault injection theo từng lớp trong kiến trúc

Hãy kiểm thử không chỉ downstream “chết”, mà cả những trường hợp dependency trả kết quả sai.

| Thành phần | Lỗi được tạo có chủ đích | Bất biến cần giữ |
| --- | --- | --- |
| Policy Engine | Timeout, 5xx, invalid signature, stale version | Không cấp quyền trái phép |
| IdP/JWKS | Timeout, key rotation, token expired | Không bỏ xác minh token |
| Inventory | Slow response, duplicate reservation, stale stock | Không bán dựa trên reservation chưa xác minh |
| Payment | Timeout sau commit, webhook duplicate | Không double charge hoặc paid giả |
| Database | Pool exhaustion, deadlock, write timeout | Không giả commit; transaction state đúng |
| Recommendation | 5xx, slow calls, cache stale | Chỉ degrade nội dung không nhạy cảm |
| Notification | Queue unavailable, provider 429 | Không báo đã gửi khi chưa gửi; retry an toàn |
| KMS/Secrets | Decrypt denied, key unavailable | Không export plaintext key hoặc bỏ mã hóa |
| Audit sink | Collector offline, queue full | Bảo toàn audit bắt buộc theo contract |
| DNS/TLS | Wrong peer, certificate invalid | Không chuyển sang kênh thiếu xác minh |

### Quy tắc an toàn khi thử lỗi

Chạy trước trong môi trường staging/test với dữ liệu giả và bản dựng tương thích. Với production, chỉ dùng canary/chaos đã phê duyệt có blast radius nhỏ, người giám sát, stop conditions và phương án rollback. Không thực hiện thí nghiệm làm lỗi thanh toán thật hoặc làm lộ dữ liệu khách hàng để chứng minh resilience.

## 31. Bảo vệ trước tấn công chủ động nhằm kích hoạt breaker

Circuit breaker là control vận hành, nhưng nếu attacker có thể tác động tín hiệu lỗi, họ có thể gây gián đoạn hoặc ép hệ thống dùng nhánh yếu hơn.

### Một số đường tấn công

1. Gửi nhiều request sai token để biến 401/403 thành “lỗi” của Policy Service.
2. Gửi payload lớn hoặc request cố tình khó xử lý khiến latency vượt slow-call threshold.
3. Tạo traffic theo chu kỳ để circuit liên tục OPEN/HALF_OPEN.
4. Gửi tenantId tùy ý để chiếm các bucket breaker hoặc quota.
5. Giả mạo health signal hoặc response 200 malformed để gây kết quả không nhất quán.
6. Gây timeout có chủ đích rồi khai thác fallback bỏ kiểm tra quyền.
7. Chuyển luồng đến endpoint/provider dự phòng kém an toàn hơn hoặc thiếu audit.

### Kiểm soát phòng vệ

- Rate/size limits và authentication ở boundary, trước khi gọi downstream cần bảo vệ.
- Phân loại lỗi kỹ thuật so với lỗi nghiệp vụ hợp lệ.
- Breaker không đưa ra quyết định **PERMIT**, chỉ cho phép/không cho phép thử gọi dependency.
- Không để client chỉ định force_fallback, debug_allow hoặc provider URL tùy ý.
- Hạn chế tài nguyên của từng tenant và workload để giảm noisy-neighbor.
- Audit thay đổi ngưỡng, chế độ, feature flags và failover routing.
- Detection cho circuit flapping, bất thường theo principal/tenant và gia tăng lỗi không hợp lệ.
- Review trust của dữ liệu dự phòng tương đương với dữ liệu chính theo mục tiêu.

**Không tin mọi lỗi là lỗi hạ tầng.** Nếu client cố ý gửi request trái quyền, hệ thống bảo vệ phải DENY chứ không “hỏng” và chuyển qua đường yếu hơn.

## 32. Runbook xử lý khi Inventory Service suy giảm

Một runbook cần mô tả những quyết định cụ thể, không chỉ có lệnh restart service.

### Bước 1 — Xác nhận tín hiệu và phạm vi

Kiểm tra request rate, latency histogram, timeouts, error classes, downstream saturation, breaker transitions và tenant/region bị ảnh hưởng. Xác định có dấu hiệu attacker-induced load hay không.

**Đầu ra:** incident ID, dependency, phạm vi và điều kiện an toàn hiện tại.

### Bước 2 — Khoanh vùng ảnh hưởng

Áp deadline và concurrency limits đã phê duyệt, ngừng retry khuếch đại, mở breaker khi đạt điều kiện. Giữ nguyên authorization và bảo vệ database/queue khỏi exhaust.

**Đầu ra:** request mới không làm pool cạn hoặc tác động toàn hệ thống.

### Bước 3 — Chọn mode có trách nhiệm

Với đơn cần reservation tức thời, trả unavailable hoặc pending theo hợp đồng nếu reservation chưa được xác minh. Không “đánh dấu còn hàng” để cho user hoàn tất sai. Các trang public không phụ thuộc Inventory có thể tiếp tục.

**Đầu ra:** mô tả chính xác tác vụ nào còn dùng được, trạng thái nào tạm dừng.

### Bước 4 — Theo dõi và đối soát

Giám sát backlog, reservation intents, idempotency conflicts, duplicate attempts và trạng thái payment. Đảm bảo không có giao dịch nào bị chuyển từ UNKNOWN sang CONFIRMED khi thiếu bằng chứng.

**Đầu ra:** sai lệch được phát hiện và có người chịu trách nhiệm xử lý.

### Bước 5 — Khôi phục thận trọng

Khi dependency phục hồi, cho half-open probes giới hạn, tăng tải từng bước, xác minh inventory semantics và sử dụng lại idempotency key theo hợp đồng. Không replay queue vô điều kiện gây bão.

**Đầu ra:** trạng thái breaker ổn định, tải về mức bình thường, không vi phạm invariant.

### Bước 6 — Đóng sự cố và hậu kiểm

Thu hồi feature flag tạm, giảm quyền khẩn cấp, lưu metrics và audit, xác định nguyên nhân gốc. Phân biệt vấn đề do downstream, timeout quá nhạy, retry storm, pool misconfiguration hoặc caller tạo tải không hợp lệ.

**Đầu ra:** postmortem có evidence, owner và action items, không giữ fallback yếu lâu dài.

## 33. Rollout cấu hình resilience: canary, đánh giá và rollback

Thay đổi timeout hoặc breaker threshold có thể tác động nhiều request dù code nghiệp vụ không đổi. Một giảm timeout từ 1 giây xuống 100 ms có thể làm false timeout tăng mạnh. Một breaker mở quá dễ có thể làm từ chối hàng loạt; mở quá khó thì tài nguyên cạn trước khi phát hiện.

### Kế hoạch rollout đề xuất

1. Ghi baseline latency, failure rate, retry amplification, pool usage, business outcomes.
2. Đặt cấu hình theo dependency/operation, review với owner downstream và security.
3. Chạy test trên traffic mô phỏng, negative/fault tests với policy, payment, inventory.
4. Triển khai canary ít lưu lượng, quan sát phân bố lỗi và security invariants.
5. Tăng từng phần sau khi đủ mẫu, không chỉ nhìn response time trung bình.
6. Có kill switch hoặc rollback cấu hình đã review, audit việc thay đổi.
7. Không rollback sang một trạng thái **fail-open** nếu policy mới gây false denies.
8. Đảm bảo các phiên bản cùng chạy hiểu deadline headers, error classes và idempotency giống nhau.

### Điều kiện dừng

| Tín hiệu | Hành động |
| --- | --- |
| Unauthorized successful request trong canary | Dừng ngay luồng rủi ro và điều tra |
| Payment duplicate hoặc sai trạng thái | Dừng phát hành, bảo vệ giao dịch, đối soát |
| Error rate tăng vượt giới hạn | Dừng tăng traffic, kiểm tra timeout và saturation |
| Breaker flapping nghiêm trọng | Xem xét ngưỡng, window, half-open policy |
| Unknown/pending backlog tăng không kiểm soát | Giới hạn nhận mới, tăng năng lực đối soát có kiểm soát |
| Audit bị mất cho hành động bắt buộc | Áp hợp đồng fail-secure, xử lý pipeline |
| Fallback trả nội dung stale/confidential trái scope | Tắt fallback và bảo vệ dữ liệu |

### Không lấy shadow mode làm bằng chứng bảo mật duy nhất

Có thể chạy policy breaker hoặc routing logic ở chế độ quan sát để đo dự kiến sẽ mở lúc nào. Nhưng trong shadow mode, hành vi thực chưa thay đổi; điều này không chứng minh fallback khi OPEN đã fail secure. Phải có negative/fault test chạy đúng nhánh được triển khai.

## 34. Architecture Decision Record cho timeout và breaker

Một ADR giúp đội mới hiểu tại sao ngưỡng và phương án được chọn.

~~~text
ADR: ORDER-RES-005 (minh họa)
Title: Inventory timeout and circuit breaker

Context:
  - Order API cần reservation để commit order.
  - Inventory có tail latency tăng trong giờ cao điểm.
  - Một request chậm có thể giữ API connection và DB pool.

Decision:
  - Deadline toàn request được xác định theo SLO.
  - Inventory attempt dùng timeout trong phần budget còn lại.
  - Retry chỉ khi thao tác idempotent và còn budget.
  - Breaker ghi nhận lỗi kỹ thuật; 4xx hợp lệ không tính failure.
  - Bulkhead bảo vệ tổng số inventory calls đang thực thi.
  - OPEN/UNAVAILABLE không được tạo order giả đã reserve.

Alternatives rejected:
  - Unlimited retries và timeout vô hạn.
  - Tự giả reservation thành công.
  - Dùng DB admin credential làm fallback.

Security invariants:
  - Authz phải được xác minh trước tác vụ nhạy cảm.
  - UNKNOWN reservation phải được đối soát.
  - Không cross-tenant state, không duplicate reservation.

Validation:
  - Peak-load simulation và connection pool tests.
  - Fault injection timeout-after-commit.
  - Circuit state and half-open concurrency tests.
  - Cross-tenant and policy-unavailable negative tests.

Owners:
  - Order API, Inventory, Platform SRE và Security.

Revisit when:
  - Đổi SLO, provider, traffic scale, client library hoặc contract.
~~~

Một ADR không tự là bằng chứng rằng phương án đang hoạt động. Cần ghép với runtime config, test và metrics của phiên bản deploy.

## 35. Anti-patterns: trông như resilience nhưng tạo sự cố hoặc lỗ hổng

| Anti-pattern | Vì sao nguy hiểm | Thiết kế thay thế |
| --- | --- | --- |
| Không có timeout cho call mạng | Resource treo vô hạn | Connection/attempt/deadline budgets |
| Mỗi service timeout riêng không lan deadline | Tổng chuỗi vượt SLO | Propagate remaining budget |
| Promise.race timeout không hủy I/O | Request nền tiếp tục giữ socket | Abort/cancellation + cleanup |
| Retry mọi HTTP error | 403/400 không thay đổi, tăng tải | Classify retryable failures |
| Retry ở mọi tầng | Amplification theo cấp số nhân | Single retry owner + total retry budget |
| Retry POST bằng key mới | Duplicate payment/reservation | Idempotency + status lookup |
| Timeout payment → FAILED | Có thể đã capture tiền | UNKNOWN + reconciliation |
| Timeout payment → PAID | Giao hàng chưa có bằng chứng | Chỉ CONFIRMED theo nguồn thẩm quyền |
| Policy timeout → allow | Bypass authorization có thể kích hoạt | Deny/unavailable, source trust validation |
| Đếm 403 hợp lệ là lỗi breaker | Attacker dễ tạo DoS | Phân loại business decision |
| Breaker OPEN → bypass TLS | MITM và credential disclosure | Không hạ mức xác thực kênh |
| Một breaker toàn hệ thống cho mọi endpoint | Lỗi một chức năng ảnh hưởng tất cả | Partition theo dependency/operation phù hợp |
| Half-open thả toàn bộ tải | Downstream vừa hồi phục lại quá tải | Limited probes, gradual ramp |
| Probe có side effect không idempotent | Giao dịch giả hoặc trùng | Safe probe hoặc request được quản lý |
| Chỉ dùng breaker, không bulkhead | Pool có thể cạn trước khi mở mạch | Capacity isolation |
| Circuit không có metrics/alert | Degraded mode bị duy trì mãi | State, transition, open duration telemetry |
| Cache fallback không ràng buộc tenant | Cross-tenant data leak | Scope/freshness/authorization |
| Tăng timeout vô hạn khi lỗi | Giữ tài nguyên lâu hơn | Backpressure và capacity investigation |
| Chọn threshold từ trung bình latency | Không thấy tail latency | Distribution ở tải, fault injection |
| Giới hạn retry nhưng không giới hạn queue | Backlog không kiểm soát | Capacity budget và DLQ |
| Tắt audit khi overload | Mất chứng cứ giao dịch nhạy cảm | Audit durability contract, bảo vệ tài nguyên |
| Ẩn timeout dưới HTTP 200 | Monitoring và caller suy trạng thái sai | Typed errors, explicit pending/degraded |

## 36. Bài tập thiết kế: sửa một Order API có retry storm

### Đề bài

Một đội đang phát triển HarborOrders với luồng:

~~~text
POST /v1/orders
  -> Authn
  -> Policy Service
  -> Inventory reservation
  -> Payment capture
  -> Order DB commit
  -> Email Service

Nhiều SDK client được cấu hình:
  policy timeout = 2 giây, retries = 3
  inventory timeout = 2 giây, retries = 3
  payment timeout = 3 giây, retries = 3
  email timeout = 3 giây, retries = 3

Các service không truyền deadline, không dùng idempotency key,
không có circuit breaker hoặc bulkhead.
Khi policy lỗi, handler mặc định trả PERMIT.
Khi payment timeout, handler đánh dấu FAILED rồi gọi lại.
Email chậm làm API tạo đơn cũng chậm.
~~~

Đội muốn đạt một deadline API khách hàng **1.500 ms** cho luồng tạo intent đơn và trạng thái ban đầu. Giả định mô hình nghiệp vụ cho phép xử lý thanh toán và email **bất đồng bộ sau khi ghi intent bền vững**, và không xác nhận PAID trước khi nhận bằng chứng.

### Yêu cầu

1. Liệt kê ít nhất **tám lỗi thiết kế** trong luồng cũ.
2. Chọn ranh giới giữa công việc đồng bộ và bất đồng bộ, giải thích trạng thái trả cho client.
3. Đề xuất một time budget minh họa tổng không vượt 1.500 ms cho luồng đồng bộ.
4. Xây chính sách retry, circuit breaker và bulkhead cho Policy và Inventory.
5. Mô tả hành vi khi Policy Service OPEN, Inventory timeout và Payment UNKNOWN.
6. Viết năm negative/fault tests bao gồm timeout-after-commit và quyền cross-tenant.
7. Đề xuất ít nhất sáu metrics giúp xác định hệ thống đang phục hồi an toàn.
8. Cho cửa sổ breaker Inventory với 25 call, 14 timeout, minimum calls = 20, threshold = 50%, hỏi nên chuyển trạng thái nào nếu không có điều kiện khác?

### Gợi ý lời giải

**Lỗi cần nhận diện:** timeout nhiều tầng không lan deadline; nhiều tầng retry gây bão; policy fail-open; payment không có idempotency; payment timeout coi FAILED; email nằm trên đường sync; không có bulkhead; không có breaker; thiếu phân loại 403; thiếu unknown state; không kiểm tra result provenance; không có audit và đối soát rõ.

**Thiết kế đồng bộ:** xác thực, authorization, xác minh/giữ reservation và ghi order intent/outbox nếu đủ điều kiện. Payment capture, email và các thao tác tốn thời gian khác xử lý qua worker với trạng thái pending phù hợp. Nếu mô hình business bắt buộc thanh toán ngay để xác nhận đơn, API **không được** trả PAID khi worker chưa xác nhận.

**Ngân sách ví dụ:**

| Công đoạn đồng bộ | Budget |
| --- | ---: |
| Ingress, parse, token verification | 75 ms |
| Policy evaluate | 250 ms |
| Inventory reservation | 450 ms |
| DB order intent + outbox | 350 ms |
| Response/error mapping | 125 ms |
| Buffer/overhead | 250 ms |
| **Tổng** | **1.500 ms** |

Budget là giới hạn minh họa; mỗi attempt dùng remaining deadline. Cần đo thực tế, không mặc định các con số đáp ứng SLO dưới tải.

**Policy breaker:** DENY hợp lệ không tính lỗi; timeout/5xx có thể tính theo policy; OPEN trả unavailable/deny cho hành động nhạy cảm; không dùng fallback cấp quyền; half-open chỉ probe có kiểm soát.

**Inventory breaker:** đặt threshold/window/minimum calls theo telemetry, concurrency limit và hạn retry; dùng idempotency key theo order intent. UNKNOWN reservation cần status lookup/reconciliation, không giả success.

**Payment:** worker lưu attempt ID/idempotency key; timeout sau submit → UNKNOWN, reconcile qua provider status/webhook có xác thực; không capture lại với key mới.

**Ví dụ test:** token tenant A gọi order resource B; policy timeout không tạo reservation; inventory commit rồi mất response không tạo hai reservation; payment capture rồi mất response không tạo capture thứ hai; email provider lỗi không mất transaction hoặc báo email đã gửi giả; thêm test 403 không mở breaker.

**Metrics:** per-dependency latency/timeouts, circuit state, retry amplification, bulkhead rejections, unknown payment backlog, idempotency conflicts, cross-tenant security canary, audit delivery.

**Bài toán breaker:** 14/25 timeout = 56%, vượt threshold 50%, 25 ≥ minimum calls 20. Nếu các timeout đều là failure được tính và các điều kiện khác phù hợp, breaker đang CLOSED có thể chuyển sang **OPEN**. Nếu đang HALF_OPEN, áp chính sách probe của trạng thái ấy thay vì suy trực tiếp từ công thức closed-window.

### Câu hỏi mở rộng

Nếu 1.500 ms chưa đủ để đảm bảo reservation và commit ở tải đỉnh, có thể nhận **ý định tạo đơn** trước rồi thực hiện reservation bất đồng bộ không? Có thể, **nếu hợp đồng sản phẩm cho phép trạng thái chưa giữ hàng**, dữ liệu intent được lưu bền, quyền được xác minh và client không được báo đã giữ hàng/đã thanh toán. Việc đổi trạng thái nghiệp vụ này phải được thiết kế cùng UX và xử lý timeout/retry.

## 37. Checklist review kiến trúc service có timeout và circuit breaker

### A. Hợp đồng và bất biến

- [ ] Đã phân loại dependency theo critical/optional và mức độ tin cậy.
- [ ] Có dependency graph cho sync calls, async jobs, cache, KMS và policy.
- [ ] Xác định actor/action/resource/tenant ở mọi đường nhạy cảm.
- [ ] Policy lỗi hoặc không có quyết định không dẫn đến permit.
- [ ] Payment và inventory UNKNOWN có quy trình đối soát; không giả success.
- [ ] Có danh sách chức năng được degrade mà không lộ dữ liệu.
- [ ] Fallback được phê duyệt, giới hạn phạm vi/TTL và có cách rút lại.

### B. Timeout và retries

- [ ] Có deadline toàn request, per-attempt timeout và reservation cho các bước tiếp.
- [ ] Deadline được lan qua service, không thể bị client mở rộng tùy ý.
- [ ] Connect/TLS/header/body/stream timeouts được đánh giá theo nhu cầu.
- [ ] Cancellation không bị nhầm với rollback của side effect.
- [ ] Retry chỉ áp cho lỗi có thể thử lại, còn budget và số lần hạn chế.
- [ ] Có backoff với jitter và hệ thống giới hạn retry amplification.
- [ ] Idempotency key bind đúng tenant, actor/operation và payload theo hợp đồng.
- [ ] Retry không làm payment/reservation hoặc notification duplicate ngoài chính sách.

### C. Circuit breaker và isolation

- [ ] Breaker có states CLOSED/OPEN/HALF_OPEN và transitions được kiểm thử.
- [ ] Đã định nghĩa minimum calls, sliding window, thresholds, open duration, probe limit.
- [ ] Classifier không coi DENY hợp lệ/401/403 của client là outage.
- [ ] Invalid/untrusted response không được trở thành PERMIT.
- [ ] Half-open không probe bằng side effect không idempotent tùy ý.
- [ ] Breaker key có phạm vi phù hợp; một tenant không dễ gây DoS toàn hệ thống.
- [ ] Bulkhead, concurrency limits, queue budgets và load shedding được thiết kế.
- [ ] Có kế hoạch tránh đồng bộ probe/retry storm ở nhiều instances.
- [ ] Không dùng service account, endpoint hoặc TLS mode yếu hơn khi breaker mở.

### D. Evidence, rollout và vận hành

- [ ] Positive, negative và fault tests chạy qua các ranh giới thật.
- [ ] Test timeout-before-commit và timeout-after-commit được phân biệt.
- [ ] Có test permission DENY, policy timeout và cross-tenant canary.
- [ ] Đo request vs attempt, transition, degraded rate và UNKNOWN backlog.
- [ ] Alert gắn với business impact và bất biến bảo mật, không chỉ status 5xx.
- [ ] Config resilience có owner, phiên bản, audit, canary và rollback.
- [ ] Runbook có stop conditions, recovery gates, reconciliation và hậu kiểm.
- [ ] Không có branch tạm cho phép mọi request được giữ lại sau incident.

## 38. Kết luận

**Timeout** xác định giới hạn chờ, **deadline** điều phối ngân sách toàn request, **retry** phục hồi những lỗi tạm thời trong một giới hạn, còn **circuit breaker** chủ động ngừng gọi dependency đã suy giảm để tránh lan truyền sự cố. **Bulkhead và load shedding** bảo vệ tài nguyên trước khi lỗi có thể làm cả service cạn năng lực. Các cơ chế này bổ sung cho nhau nhưng không tự bảo đảm tính đúng của nghiệp vụ.

Trong HarborOrders, lựa chọn an toàn phụ thuộc **mức độ tin cậy cần thiết của hành động**: recommendation có thể suy giảm; authorization thiếu quyết định phải từ chối; reservation không rõ kết quả phải đối soát; payment timeout không có nghĩa giao dịch thất bại hay thành công. Một circuit breaker mở chỉ nói caller nên ngừng gọi dependency đang lỗi, **không cấp quyền vượt kiểm soát**.

Khi review thiết kế service, cần trả lời được ba câu hỏi bằng bằng chứng: **Request được phép giữ tài nguyên bao lâu và retry bao nhiêu lần? Khi dependency lỗi, trạng thái nghiệp vụ và quyền truy cập nào vẫn được bảo vệ? Hệ thống chứng minh đã phục hồi đúng bằng kết quả kiểm thử, đối soát và telemetry nào?** Một kiến trúc trả lời rõ ba câu hỏi ấy sẽ bền vững hơn mà không đánh đổi nguyên tắc thiết kế an toàn.
