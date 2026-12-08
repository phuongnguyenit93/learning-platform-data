# Phân tích retry ở proxy và nguy cơ che khuất hoặc khuếch đại lỗi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **một yêu cầu logic từ client** với **nhiều upstream attempts** do reverse proxy, API gateway, load balancer hoặc service mesh tạo ra.
- Giải thích khi nào retry có thể che một lỗi ngắt quãng và khi nào nó làm tăng tải, độ trễ hoặc gây tác dụng phụ không mong muốn.
- Đọc retry condition, số lần thử, per-try timeout, overall deadline, backoff, retry budget và circuit breaker trong ngữ cảnh của từng tầng.
- Phân biệt **an toàn để thử lại** với việc chỉ thấy HTTP method có vẻ idempotent; đặc biệt thận trọng với POST, RPC ghi, streaming và request đã được backend xử lý nhưng response bị mất.
- Truy vết bằng access/error logs, trace/span, response status, request ID, upstream address và metric từng attempt để xác định **lỗi thực, tầng retry và đích nhận lại**.
- Lập kế hoạch kiểm chứng ít tác động trước khi chỉnh retry policy, timeout, traffic splitting hay load balancing.

Bài thuộc chương **Proxy và cân bằng tải** của mô-đun **NETWORK_TROUBLESHOOTING**. Mô-đun rèn quy trình tìm nguyên nhân sự cố từ triệu chứng, phạm vi ảnh hưởng tới DNS, IP, routing, TCP, TLS, HTTP bằng phép đo, packet capture và log. Riêng với retry, việc chỉ nhìn status cuối rất dễ dẫn đến kết luận sai. **Retry là cơ chế phục hồi có điều kiện, đồng thời có thể làm lỗi khó nhìn thấy và khuếch đại lỗi ban đầu.**

> Các tên `api.example.test`, `orders.internal.example.test`, IP thuộc `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, timestamp và log trong bài chỉ là dữ liệu minh họa. Không chạy phép thử nguyên xi với các đích đó. Khi thực hành, dùng dịch vụ, nguồn và quyền đã được chủ hệ thống cho phép.

## 1. Một request không đồng nghĩa một lần gọi backend

### 1.1. Đường đi nhiều tầng

```text
Người dùng / Client SDK
       |
       | Logical request L-100 (GET /v1/catalog)
       v
CDN / Edge proxy                      có thể retry origin
       |
       v
API Gateway / Ingress                 có thể retry upstream
       |
       v
Service Mesh Sidecar / Internal LB    có thể retry endpoint
       |
       +----> Backend A
       |
       +----> Backend B
                 |
                 v
          Database / Cache / RPC
```

Từng proxy có thể thiết lập **kết nối TCP/TLS riêng** tới upstream. Khi gateway thử A thất bại rồi thử B, client có thể chỉ nhận một response HTTP 200; capture ở client **không hiển thị** những lần thử lại được thực hiện trên kết nối proxy → backend. Vì vậy phải đo tại đúng tầng có retry.

**Request logic** là công việc người dùng mong thực hiện một lần, chẳng hạn đọc danh mục. **Attempt** là một lần thử gửi request tới upstream. Một logical request có thể có một hoặc nhiều attempts ở mỗi tầng; đồng thời một upstream attempt có thể kích hoạt attempts mới ở tầng kế tiếp.

Có thể gọi:

- **Retry ở client:** SDK/trình duyệt hoặc code ứng dụng gửi lại qua edge.
- **Retry ở proxy:** edge/ingress/proxy tạo attempt mới tới upstream, thường giữ kết nối downstream của client.
- **Hedging:** gửi thêm một attempt **khi attempt trước còn đang chạy**, không đợi nó thất bại. Hedging khác retry tuần tự và có rủi ro nhân tải mạnh hơn.
- **Failover:** chuyển sang endpoint/cluster khác; có thể là kết quả của retry, health policy hoặc route failover, không mặc định mỗi failover là retry một request.

### 1.2. Ví dụ timeline: lỗi bị che bởi lần thử thứ hai

```text
Thời gian        Client          Ingress proxy              Backend
0 ms             GET /catalog -> nhận request
5 ms                             attempt #1 -----------> A
25 ms                                                 A reset connection
26 ms                            ghi upstream reset
56 ms                            attempt #2 -----------> B
100 ms                                                B trả HTTP 200
105 ms            <-- HTTP 200   chuyển tiếp HTTP 200
```

Nếu chỉ kiểm tra response cuối, client thấy **200 OK**. Nhưng backend A đã có lỗi. Khi proxy giữ lại response lỗi và trả response thành công của attempt sau, lỗi ban đầu được **che khỏi người dùng**, không nhất thiết biến mất khỏi hệ thống.

Điều này có hai mặt:

- **Tích cực:** người dùng ít lỗi hơn khi một backend gặp sự cố ngắt quãng.
- **Tiêu cực:** nếu dashboard chỉ có downstream HTTP 5xx, hệ thống trông “xanh” dù tỷ lệ upstream reset/timeout tăng, thời gian phản hồi dài hơn và tài nguyên backend bị tiêu hao.

Phải tách **success rate của logical requests** với **failure rate của upstream attempts**.

### 1.3. Khi retry không tạo response thành công

```text
Client -> Gateway -> attempt #1 tới A: TCP reset
                  -> attempt #2 tới B: connect timeout
                  -> attempt #3 tới C: HTTP 503
Client <- Gateway: HTTP 503 (hoặc 502/504 theo cấu hình)
```

Proxy thường chọn response cuối dựa trên các quy tắc riêng: lỗi mạng, mã HTTP, deadline, circuit breaker, có còn endpoint và đã gửi headers xuống client chưa. Không có quy tắc phổ quát rằng **“hết retry thì trả 503”**. Cần xem log và tài liệu đúng phiên bản proxy, không suy từ một mã ở client.

## 2. Lý do proxy retry và các điều kiện không nên retry

### 2.1. Phân nhóm tín hiệu lỗi

| Tín hiệu tại upstream | Có thể retry không? | Điều cần kiểm chứng |
| --- | --- | --- |
| **TCP connect failure** trước khi gửi request | Thường là ứng viên retry nếu route/idempotency policy cho phép. | Endpoint lỗi, chưa gửi body; còn deadline/budget và upstream khác không? |
| **Connect timeout** | Có thể retry có giới hạn. | Mất gói chiều đi/về, overload, total deadline; retry có làm tăng SYN/tải không? |
| **Connection reset trước khi gửi request** | Có thể an toàn hơn reset sau khi gửi body. | Proxy biết chính xác bytes đã gửi và request state chưa? |
| **Reset/EOF sau khi đã gửi request** | **Không mặc định an toàn** cho thao tác ghi. | Backend có thể đã commit trước khi response bị mất. |
| **HTTP 502** từ upstream | Có thể là lỗi gateway tầng sau, cấu hình retry tùy proxy. | 502 do tầng nào sinh? Nguyên nhân TCP/TLS/response framing? |
| **HTTP 503** | Có thể tạm thời nhưng retry có thể làm overload trầm trọng. | Rate/overload, healthy endpoints, Retry-After, breaker. |
| **HTTP 504** | Có thể do timeout sau khi backend đã xử lý. | Request có side effect, remaining deadline, per-try timeout và trạng thái thực? |
| **HTTP 429** | Chỉ thử lại theo policy/quota và backoff thích hợp. | `Retry-After`, limiter key, tenant, budget; có cần ngừng gửi không? |
| **HTTP 400/401/403/404** | Thông thường **không retry tự động** nếu input/quyền không đổi. | Xác định lỗi client, authentication hoặc resource; exception theo contract. |
| **gRPC UNAVAILABLE/RESOURCE_EXHAUSTED** | Có thể retry theo service config và tính an toàn method. | `grpc-status`, deadline, server pushback, streaming và retry policy. |
| **TLS verification failure** | Thử lại cùng endpoint thường không sửa thiếu CA/sai SAN. | Chain/SNI/trust store và node cụ thể; không tắt certificate verification. |

Đây là hướng định vị, **không phải cấu hình retry chung cho mọi hệ thống**. Một ingress có thể chỉ retry `error`/`timeout`; một service mesh có thể có mã response/flags và chính sách khác. Không lấy danh sách mã HTTP trong bảng để bật retry hàng loạt.

### 2.2. Retry được phép phụ thuộc trạng thái đã gửi

Cần hỏi **proxy đang biết chắc điều gì về request đã tới backend?**

```text
Trạng thái 1: Chưa nối được upstream
  Proxy --X TCP connect--> Backend
  Chưa gửi HTTP request
  -> Retry tương đối dễ chứng minh không gây ghi trùng ở backend này.

Trạng thái 2: Đã gửi request, chưa nhận response
  Proxy --POST /orders--> Backend
  Backend có thể đã COMMIT; response bị mất
  -> Retry có nguy cơ tạo thêm đơn hàng.

Trạng thái 3: Đã gửi response headers cho downstream
  Proxy --HTTP 200 headers--> Client
  Sau đó upstream stream reset
  -> Không thể đổi HTTP status đã gửi thành 502 rồi bắt đầu lại bình thường.
```

Với streaming và upload lớn, retry còn phụ thuộc proxy có buffer body hay có khả năng **replay** dữ liệu không. Nếu request body đã được stream một phần tới upstream hoặc response đã bắt đầu, retry tự động có thể không thể thực hiện hoặc không an toàn. Buffering nhằm hỗ trợ retry cũng tốn RAM/disk và tăng latency; không bật bừa trên production.

### 2.3. HTTP method, idempotency và nghiệp vụ

| Loại tác vụ | Tính chất theo ngữ nghĩa HTTP | Khuyến nghị khi retry |
| --- | --- | --- |
| `GET`/`HEAD` | Được định nghĩa là **safe** và idempotent; hệ thống thực có thể vi phạm do triển khai sai. | Thường là ứng viên, nhưng vẫn giới hạn attempts và quan sát tải/cache. |
| `PUT` | Về ngữ nghĩa HTTP là idempotent khi lặp cùng request. | Xem server thực thi, điều kiện `If-Match`, side effects phụ và trạng thái concurrent. |
| `DELETE` | Về ngữ nghĩa HTTP là idempotent theo trạng thái đích, không bảo đảm response giống nhau mỗi lần. | Kiểm tra nghiệp vụ, audit/event, race và quyền; không retry mù. |
| `POST` tạo đơn/thanh toán | Thông thường không idempotent. | Chỉ retry khi có **contract idempotency/dedup được server thực thi** và kết quả chưa rõ được xử lý đúng. |
| gRPC unary đọc | Tùy semantics của method, không do tên RPC tự đảm bảo. | Đặt policy theo method và deadline. |
| gRPC streaming hoặc event write | Có thể chứa nhiều message và trạng thái đã xử lý. | Cần semantics resume/ack/sequence cụ thể; không mặc định có thể replay stream. |

**Idempotency key** hữu ích khi backend có cơ chế dedup đủ bền và đúng scope (tenant, operation, payload, thời gian lưu key, concurrency). Chỉ đính kèm header `Idempotency-Key` từ proxy **không đủ** nếu backend không thực hiện contract đó. Ngoài ra một `POST` dùng key nhưng backend thực hiện side effect ngoài giao dịch, ví dụ gửi email trước khi ghi dedup record, vẫn có thể tạo tác dụng phụ trùng. Cần chứng minh bằng thiết kế và quan sát thực.

**Thông điệp cốt lõi:** retry một thao tác đã được commit nhưng mất phản hồi là vấn đề *at-least-once delivery*, không phải chỉ là cách tăng availability.

## 3. Retry nhân tải như thế nào?

### 3.1. Nhiều tầng cùng retry

Giả sử hệ thống có:

- Client: tối đa **3 attempts** cho một logical request (lần đầu + 2 retry).
- API gateway: tối đa **2 upstream attempts** cho mỗi lần nhận request.
- Service mesh sidecar: tối đa **2 attempts** tới backend cho mỗi attempt ở gateway.

Nếu mọi tầng đều sử dụng tối đa cấu hình ấy trong cùng một luồng, số attempts có thể lên tới:

```text
Client requests gửi tới gateway: 3
Gateway attempts gửi tới mesh : 3 x 2 = 6
Mesh attempts gửi tới backend  : 3 x 2 x 2 = 12
```

Từ **1 yêu cầu logic** có thể xuất hiện **12 backend attempts** — tức **11 lần thử thêm** so với một attempt không retry. Đây là **mức trần minh họa khi tất cả attempts được kích hoạt**, không phải số lần chắc chắn của mọi request; deadline, response thành công, buffering, budget và circuit breaker có thể cắt sớm.

Nếu có 1.000 logical requests cùng đến vào lúc backend chậm, về lý thuyết có thể có tới **12.000 attempts** dưới cấu hình này, làm tăng CPU, kết nối, hàng đợi, rate limit và thời gian chờ. Nếu retry làm backend quá tải hơn, sẽ xuất hiện vòng phản hồi dương:

```text
Backend chậm hoặc lỗi
       |
       v
Timeout / reset / 503 tăng
       |
       v
Client + gateway + mesh cùng retry
       |
       v
Requests/attempts, queue, CPU, connection pool tăng
       |
       v
Backend càng chậm -> timeout và 503 tăng hơn
```

**Không “chữa 503 bằng tăng retry count” khi chưa biết tải phát sinh thêm.** Retry có thể hữu ích khi lỗi độc lập, thoáng qua, capacity còn đủ và attempts được giới hạn. Khi lỗi tập trung vào cùng một backend/cùng dependency, retry tới các endpoint có chung điểm nghẽn chỉ nhân tải.

### 3.2. Amplification ratio và số liệu nên theo dõi

Gợi ý các chỉ số, với cùng cửa sổ và phạm vi route:

```text
amplification_ratio =
    total_backend_attempts / total_logical_requests

additional_attempts =
    total_backend_attempts - total_logical_requests

upstream_attempt_failure_rate =
    failed_upstream_attempts / total_upstream_attempts

user_visible_error_rate =
    failed_logical_requests / total_logical_requests
```

Nếu 100 logical requests dẫn tới 160 backend attempts, **amplification_ratio = 1,6**. Giả sử 20 attempts fail nhưng đều được retry thành công, user-visible error rate vẫn có thể là 0%. Cách đếm attempts phải thống nhất; có request bị reject ở edge và **không có backend attempt**, nên không dùng công thức “additional” máy móc trên các nhóm không đi cùng pipeline hoặc thiếu dữ liệu.

Không so tổng `proxy_requests` với `backend_requests` khi retry ở cả hai phía, cache hit, health checks, prefetch, hedging hoặc asynchronous tasks không được loại/truy vết; các nhóm số liệu khác nhau sẽ tạo amplification ratio sai.

### 3.3. Độ trễ và long-tail amplification

Một retry thành công vẫn có thể làm latency tăng:

```text
Attempt #1: connect 50 ms + chờ 800 ms rồi timeout
Backoff   : 200 ms
Attempt #2: connect 40 ms + xử lý 150 ms
------------------------
Tổng tối thiểu khoảng 1.240 ms, chưa tính các overhead khác
```

Nếu client SLO là 500 ms, response cuối 200 sau 1,2 s vẫn có thể **không đạt kỳ vọng người dùng**. Vì vậy cần quan sát p50/p95/p99 của logical request, tổng thời gian retry, per-attempt latency và deadline, không chỉ tỷ lệ cuối cùng là 2xx.

### 3.4. Hedging cũng nhân tải

Hedging khởi động attempt mới **trước khi attempt trước xác nhận lỗi** (ví dụ gửi bản sao sau một ngưỡng latency). Nó có thể cắt tail latency khi backend có những lần rất chậm nhưng làm tăng simultaneous work và nguy cơ side effect. Cần cơ chế hủy attempt thừa, bảo đảm idempotency và retry/hedge budget. **Hủy ở client không chứng minh server chưa xử lý**; phải dựa vào contract của ứng dụng.

## 4. Hạn mức thời gian: retry phải nằm trong deadline

### 4.1. Các timeout khác nhau

| Cấu hình | Tác dụng | Điều cần tránh |
| --- | --- | --- |
| **Connect timeout** | Giới hạn thời gian tạo kết nối tới upstream. | Không đồng nhất với thời gian ứng dụng xử lý HTTP/gRPC. |
| **Per-try timeout** | Giới hạn cho một upstream attempt, tùy proxy bắt đầu tính từ mốc riêng. | Không dùng toàn bộ deadline cho mỗi attempt rồi cộng các lần thử vô hạn. |
| **Overall request timeout/deadline** | Giới hạn tổng thời gian phục vụ logical request. | Không retry khi thời gian còn lại không đủ để hoàn thành có ích. |
| **Idle/read timeout** | Phát hiện không có byte/progress trong một khoảng. | Không hiểu idle timeout là tổng processing time. |
| **Retry backoff** | Khoảng nghỉ giữa attempts, thường tăng dần và thêm jitter. | Không cho mọi client retry đồng bộ cùng một thời điểm. |
| **Connection pool/queue timeout** | Thời gian chờ lấy kết nối hoặc admission vào pool. | Tăng retry khi pool đã bão hòa làm tải tệ hơn. |

### 4.2. Timeline phân bổ ngân sách

Giả sử client có deadline **8 giây**, gateway per-try timeout **3 giây**, tổng gateway timeout **7 giây**. Nếu lần đầu chờ đủ 3 giây rồi nghỉ 0,2 giây, còn gần 3,8 giây trong ngân sách gateway; lần hai có thể thử nhưng còn phải tính connect, response và overhead. Nếu client cắt ở 5 giây, các attempts muộn có thể không còn ích cho người dùng.

```text
T0         T1            T2          T3               T4
|----------|-------------|-----------|----------------|
request    attempt #1    fail        attempt #2       downstream deadline
           3 s           backoff
```

Không dùng một con số timeout chung để giải thích tất cả tầng. Cần ghi **deadline client**, **route timeout gateway**, **per-try timeout**, **connect timeout**, **idle timeout** và thời điểm thực của từng attempt. Một lỗi `504` ở edge có thể phát sinh trước khi retry ở mesh hoàn thành; tăng timeout ở proxy phía sau có thể không giúp gì.

### 4.3. Backoff, jitter, retry budget

Ví dụ chiến lược exponential backoff với full jitter, **chỉ là minh họa**:

```text
base_delay = 100 ms
max_delay  = 2.000 ms
attempt k  = 0, 1, 2, ...
upper      = min(base_delay * 2^k, max_delay)
sleep      = random value from 0..upper
```

Công thức không có nghĩa nên áp dụng nguyên xi cho mọi route; giá trị phải căn cứ SLO, tải, error budget và đặc tính dịch vụ. Với HTTP `Retry-After`/gRPC retry pushback, client/proxy phải tôn trọng chính sách của hệ thống tương ứng, không bỏ qua tín hiệu yêu cầu chậm lại. **Không xếp hàng retry vượt overall deadline.**

**Retry budget** có thể ràng buộc số retry theo tỷ lệ traffic hợp lệ hoặc tổng token/budget trong một cửa sổ, kết hợp cap attempts và concurrency. Mục đích: khi hệ thống đang lỗi mạnh, retries phải **giảm hoặc bị giới hạn**, chứ không tăng vô điều kiện. Không có một cấu hình duy nhất áp dụng cho mọi Nginx, Envoy, HAProxy, cloud LB, CDN hoặc client SDK.

## 5. Retry và load balancing tương tác thế nào?

### 5.1. Retry tới cùng endpoint hay endpoint khác?

Khi retry, proxy có thể chọn:

- **Cùng upstream connection/host** nếu policy/connection pool làm như vậy.
- **Endpoint khác trong cùng cluster** nếu host selection và health policy cho phép.
- **Cluster hoặc region khác** nếu có failover/cross-zone routing phù hợp.
- **Không retry** nếu đã trả headers, không còn retry budget, không thể replay body, hoặc deadline đã hết.

Nếu backend A lỗi cục bộ và B khỏe, retry sang B có thể tăng xác suất thành công. Nếu A và B cùng sử dụng database đang quá tải, retry sang B không loại điểm nghẽn chung mà còn tạo thêm DB calls.

**Đừng coi “có ba backend” là đủ để retry an toàn ba lần**: các backend có thể cùng AZ, dùng chung dependency, cùng version lỗi, hoặc cùng nhận request ghi đã được xử lý một phần.

### 5.2. Health check, outlier ejection và circuit breaker

Một số proxy có cơ chế phát hiện endpoint lỗi và tạm **eject** endpoint khỏi pool; circuit breaker hạn chế kết nối/request concurrent; health check đánh giá đủ điều kiện nhận traffic. Chúng có thể tương tác với retry:

- Ejection giúp tránh endpoint đang lỗi, nhưng cũng giảm capacity của pool còn lại.
- Circuit breaker bảo vệ upstream, song proxy có thể trả `503` khi không còn slot; retry ngay có thể làm breaker mở lâu hơn.
- Health check trả 200 không bảo đảm method/dataset/dependency thật khỏe.
- Retry làm tăng số attempts, ảnh hưởng cách tính error rate của outlier detector và alarm.
- Một failure trước khi request được gửi và một HTTP 503 do ứng dụng tạo có thể được policy tính điểm sức khỏe khác nhau.

Nếu thấy tỉ lệ 503 tăng khi rollout, kiểm tra **đồng thời** health pool, endpoint selection, retry policy và connection limit, không chỉ chỉnh `max_retries`.

### 5.3. Kết nối keep-alive và stale connection

Proxy tái sử dụng upstream keep-alive connection có thể gặp reset/EOF vì server hoặc middlebox đã hết idle state. Một retry trên **kết nối mới** có thể thành công nhanh, khiến lỗi bị che khỏi client. Đây là manh mối kiểm tra:

- Idle timeout client/proxy/server/firewall có tương thích không?
- Proxy có biết connection bị stale trước khi gửi request không?
- Reset xảy ra **trước hay sau khi request body được gửi**?
- Tỉ lệ retry có tăng quanh những mốc idle cố định không?

Không tắt keep-alive toàn hệ thống hoặc tăng retries trước khi có log/capture xác nhận. Với HTTP/2 multiplexing, một TCP connection có nhiều streams; stream reset và connection reset **khác nhau** về phạm vi ảnh hưởng.

## 6. Làm thế nào retry che khuất lỗi?

### 6.1. HTTP 200 ở downstream không xóa lỗi upstream

```text
logical_request_id = L-100
  attempt 1: backend-a, 503, 72 ms
  attempt 2: backend-b, 200, 130 ms
downstream: 200, total 245 ms
```

Nếu dashboard chỉ dùng `status_code` cuối: **100% request thành công** trong ví dụ. Nhưng tỉ lệ upstream attempt failure là **1/2 = 50%**. Sự cố backend A có thể không tạo alert cho tới khi B cũng lỗi hoặc số attempt vượt budget.

Cần thu hai loại metric riêng:

- **Downstream/logical:** số request của client, final status, latency, SLO, tỷ lệ người dùng thực bị lỗi.
- **Upstream/attempt:** số lần thử, reason retry, endpoint, mỗi status/error, per-attempt latency, retries exhausted, retry budget exceeded.

### 6.2. Bẫy dashboard và sampling

| Hiện tượng | Ngộ nhận | Kiểm chứng đúng |
| --- | --- | --- |
| Final HTTP 200, upstream reset tăng | “Không có lỗi.” | Xem upstream retry/error rate và attempts per logical request. |
| Backend A 5xx tăng nhưng client 5xx không tăng | “Backend logs sai.” | Ghép request ID/attempt, xem proxy có retry sang B. |
| Client p99 tăng, final status vẫn 200 | “Ứng dụng chỉ hơi chậm.” | Tách per-try timeout, backoff và số lần retry trong critical path. |
| Origin traffic tăng nhưng người dùng không tăng | “Traffic bot hoặc tăng trưởng.” | So retry amplification, cache miss, hedging, health probes và background jobs. |
| Proxy 503 tăng trong khi health check 200 | “Service vẫn khỏe nên proxy lỗi.” | Kiểm tra limiter, breaker, no endpoint, timeouts, readiness và retry. |
| Traces thiếu attempts lỗi | “Không có retry.” | Kiểm tra sampling policy, request/attempt spans và log riêng proxy. |

Sampling của tracing có thể chỉ giữ trace thành công sau retry; phải đảm bảo độ quan sát cho các **upstream failures được che** bằng metrics tổng và sampling/logging có chủ đích. Tránh ghi payload/auth vào high-cardinality metrics labels.

### 6.3. Logs chỉ ghi attempt cuối là không đủ

Ví dụ một access log downstream đơn giản:

```text
time=2026-12-08T10:28:10+07:00 request_id=req-100 status=200
upstream=10.40.1.12:8080 total_ms=250
```

Không biết request trước đó đã thử backend nào. Một log hữu ích hơn (giả định):

```text
logical_request_id=req-100
final_status=200 total_ms=250 attempts=2
attempt[1]={host:10.40.1.11:8080,result:reset,ms:68}
attempt[2]={host:10.40.1.12:8080,status:200,ms:131}
retry_reason=upstream_reset_before_headers backoff_ms=40
```

Đây chỉ là **mẫu trình bày**, không phải schema mặc định của proxy. Nếu log không có `attempts`, `retry_reason` hoặc `upstream_host`, phải dựa vào các metrics/traces/log phù hợp hoặc yêu cầu owner thiết kế observability **qua change được phê duyệt**, không tự bật debug logging production có thể gây lộ dữ liệu và tăng tải.

## 7. Phương pháp thu bằng chứng theo từng tầng

### 7.1. Xác định flow đúng của yêu cầu lỗi

Trước tiên ghi:

| Trường | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Client/nguồn | `client-vpn-07`, IP `10.20.8.17`, VPN A | Source identity/NAT có thể chọn route/quota khác nhau. |
| Request | `GET https://api.example.test/v1/catalog` | Retry safety và route phụ thuộc method/path. |
| Peer đầu tiên | `203.0.113.20:443`, HTTP/2 | Địa chỉ DNS/CDN có thể đổi giữa lần thử. |
| Logical request ID | `req-100` | Ghép các attempts về cùng một yêu cầu người dùng. |
| Trace ID | `trace-100` hoặc trace context được hệ thống cấp | Ghép spans proxy → backend nếu propagated đúng. |
| Timestamp | `2026-12-08T10:28:10+07:00` | Cần đồng bộ giữa client, proxy và backend. |
| Proxy route/cluster | `catalog-v1`, region, policy version | Xác định đúng bản retry config, endpoint pool. |
| Mã cuối và thời gian | `HTTP 200`, total 250 ms | Chưa thể hiện attempts lỗi. |
| Attempt metadata | host/port, status/error, duration, retry reason | Xác định chính xác retry đã xảy ra. |
| Timeouts/budget | client deadline, gateway per-try/overall, max tries | Phân biệt hết hạn và từ chối retry. |

Nếu có CDN, service mesh hoặc outbound proxy, mỗi tầng có thể **thay/gắn thêm request ID**. Không tin một header do client tự gửi là duy nhất hoặc đáng tin nếu hệ thống không xác minh/ghi đè nó tại edge. Có thể cần một cặp logical ID + per-attempt ID; trace ID/span ID hoặc log mapping giữa các hop.

### 7.2. Thử một request đọc, không tạo tải

Với `curl` trong môi trường được phép, dùng endpoint đọc và giữ xác thực TLS:

```bash
date --iso-8601=seconds
curl --http2 --retry 0 --connect-timeout 3 --max-time 12 \
  -sS -D - -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} tcp_s=%{time_connect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  https://api.example.test/health
echo "curl_exit=$?"
```

**Diễn giải đúng:**

- `--retry 0` bảo đảm **curl ở client không tự retry theo tùy chọn của nó**; proxy phía sau vẫn có thể retry và trả 200. Đừng suy “no retries end-to-end” chỉ từ lệnh này.
- `--http2` chỉ hữu ích khi curl build hỗ trợ HTTP/2 và server thương lượng được; kiểm tra protocol thực nếu cần.
- `-D -` in headers, có thể chứa `Set-Cookie` hoặc thông tin nhạy cảm; **chỉ chia sẻ bản đã lọc**.
- `http_code=000` khi chưa có response **không phải HTTP status**.
- `time_connect`/`time_starttransfer` là các mốc **tích lũy** từ đầu phép thử, không phải thời lượng riêng từng bước.
- Nếu có HTTP proxy/CONNECT, `remote_ip` có thể là proxy, không phải origin; ghi điểm đo thật.

Để quan sát một request có retry trong proxy, cần log/traces tại proxy; không nên cố tình tạo nhiều lỗi bằng cách flood backend. Với request ghi, chỉ tái hiện trong lab có cơ chế kiểm soát idempotency/side effect.

### 7.3. Quan sát route và TCP của proxy → backend

Ở chặng upstream, client mạng thực là **proxy**, không phải người dùng ban đầu. Khi gặp `connect timeout` hoặc `reset`, thu source IP của proxy, upstream IP/port, TLS SNI, mTLS, route và NAT.

Linux, trên host/namespace đúng của proxy (nếu có quyền):

```bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 192.0.2.20
ss -ntp
```

Nếu được phép capture với filter nhỏ trong đúng cửa sổ:

```bash
sudo tcpdump -i eth0 -nn -tttt -c 60 \
  'host 192.0.2.20 and tcp port 8080'
```

Packet capture cho thấy SYN/SYN-ACK/RST/retransmission ở chặng được đo, nhưng với HTTPS/HTTP2/TLS **không thể dễ dàng nhìn thấy HTTP status/attempt ID trong ciphertext**. Cần đối chiếu gateway logs/tracing và server logs. Đừng suy từ một TCP reset rằng một request ghi chưa được xử lý, nhất là khi đã có data được gửi.

Nếu upstream có NAT hoặc service mesh, capture tại host có thể không tương đương capture trong pod network namespace; ghép 5-tuple trước/sau NAT và các ID ứng dụng.

### 7.4. Đọc trường retry trong reverse proxy/ngateway

Với **Nginx** (tùy cấu hình/phiên bản), những biến quan sát hữu ích có thể gồm:

- `$status`, `$request_time`, `$request_id`.
- `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`.
- Các giá trị `$upstream_*` có thể chứa **danh sách** ứng với nhiều attempts/upstream; cần parse đúng quy ước dấu phân cách, không lấy giá trị cuối rồi quên attempts trước.
- `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout` là các cấu hình liên quan retry/giới hạn với HTTP proxy. Việc thực hiện retry còn phụ thuộc request có thể gửi lại và response đã chuyển xuống client hay chưa. **Không copy config từ bài này áp production.**

Với **Envoy/service mesh** (tùy phiên bản và route):

- Quan sát `response_code`, `response_code_details`, `response_flags`, `upstream_host`, `upstream_cluster`, response timing, và counters/histograms liên quan upstream retries.
- Retry condition, per-try timeout, retry policy, runtime retry budget hoặc circuit breaker do cấu hình quản trị quyết định.
- Một số triển khai xuất attempt count qua metadata/header hoặc tracing; không mặc định luôn có `x-envoy-attempt-count` trong mọi response. Header và logging behavior phụ thuộc cấu hình.
- `upstream reset`, `overflow`, `no healthy upstream` và `per_try_timeout` mang ý nghĩa khác nhau; phải kiểm tra loại failure thực.

Với **HAProxy/CDN/managed load balancer**, tên counter, điều kiện retry, khả năng phát lại HTTP request và quyền truy cập log khác nhau. Dùng tài liệu và cấu hình của **đúng sản phẩm/phiên bản đang chạy**, không gán nguyên mẫu Nginx hay Envoy cho tất cả.

### 7.5. Ghép một request thành timeline đa hop

Ví dụ record giả định đã được log từ các tầng:

```text
10:28:10.000 client  GET /v1/catalog, id=L-100
10:28:10.010 edge    forward id=L-100 -> gateway
10:28:10.020 gateway attempt=1 -> backend-a
10:28:10.090 gateway attempt=1 result=RST before response headers
10:28:10.130 gateway attempt=2 -> backend-b
10:28:10.260 backend-b returns HTTP 200
10:28:10.270 gateway returns HTTP 200
10:28:10.280 client receives HTTP 200
```

Kết luận hợp lệ: gateway có ít nhất hai upstream attempts theo log, attempt đầu thất bại, attempt sau thành công; client được phục vụ nhờ retry. **Chưa kết luận** backend A hỏng vì ứng dụng nếu không có logs/packet capture từ A; reset có thể do proxy, server hoặc thiết bị trung gian. Cũng chưa biết request đầu đã tạo side effect hay chưa nếu request có body và được gửi trước reset.

**Phải ghi giới hạn:** timestamp có đồng bộ không, trace có sampling không, log field có bị truncation không, retry ở edge/client có xảy ra nhưng không được instrument không.

### 7.6. Bằng chứng nào hỗ trợ khoanh vùng gốc?

| Hiện tượng được quan sát | Nhánh điều tra ưu tiên | Phép xác minh tiếp |
| --- | --- | --- |
| Attempt #1 reset khi reuse keep-alive, #2 kết nối mới thành công | Stale upstream connection/idle timeout. | So thời gian idle, proxy pool, server/firewall close logs và capture. |
| Các attempts đều connect timeout tới cùng subnet | IP route/firewall/NAT/SYN backlog hoặc outage chung. | Route/capture đa điểm, kiểm tra chiều đi/về và pool health. |
| Retry từ A sang B thành công, A liên tục fail | Endpoint A cục bộ hoặc đường đến A. | So listeners, TLS, logs và health tại A/B. |
| Retry từ A sang B vẫn 503, cả hai dùng chung DB | Dependency overload hoặc policy chung. | Tracing tới DB, queue/connection pool và resource saturation. |
| 429 tăng sau 503, backend attempts vượt logical requests | Retry amplification/rate limit. | Per-layer retry counts, limiter key, `Retry-After` và traffic baseline. |
| Client HTTP 200 nhưng upstream error rate tăng mạnh | Retry che lỗi. | Attempt metrics, logs, p99, exhausted retries. |
| Request POST có hai backend commits cho một id logic | Retry không an toàn/dedup thất bại. | Audit trail, idempotency contract, transaction boundaries; ngừng phép thử ghi. |
| Proxy log retry exhausted rồi trả 504 | Cạn attempts/budget/deadline. | Per-try vs overall timeout, retry reason, upstream latency và client deadline. |

## 8. Phân biệt loại lỗi trước khi quyết định retry

### 8.1. Connect refused và reset

Một `ECONNREFUSED` tại proxy → backend thường tương ứng TCP SYN nhận phản hồi từ chối (có thể RST do endpoint hoặc middlebox). Retry sang endpoint khác có thể thành công, nhưng **tại sao endpoint đầu từ chối** vẫn phải điều tra: listener sai port, deployment, policy firewall hoặc LB route nhầm.

Reset **sau khi request đã gửi** nguy hiểm hơn với thao tác ghi: backend có thể đã commit nhưng response bị reset. `RST` không phải bằng chứng “server chưa xử lý”. Cần ghép upstream access/app logs, request ID, body forwarding state và transaction/audit records.

### 8.2. Timeout: chiều đi, chiều về và server chậm

Một timeout có thể xảy ra khi:

- Proxy chưa nối được TCP tới backend.
- Proxy đã kết nối, request được gửi nhưng chưa có response headers.
- Backend đã gửi response nhưng packet mất ở chiều về.
- Proxy chờ một stream gRPC/HTTP2 không có progress theo idle timer.
- Retry/overall deadline đã cạn dù từng attempt chưa hết timeout riêng.

Chỉ biết `504` không đủ chỉ ra loại timeout. Thu `connect_time`, `header_time`, `response_time` nếu có, TLS logs, backend start/end, packet capture và counter drop. Đừng tăng timeout cho mọi route để giấu một dependency chậm.

### 8.3. Retry theo HTTP status không giống retry theo transport error

HTTP 503 là **một phản hồi đã được server hoặc proxy tạo**. TCP reset trước headers thường **không có HTTP status từ upstream**. Tùy proxy, chính sách retry với `5xx` có thể gồm hoặc không gồm trường hợp `reset`/`connect failure`. Khi báo cáo, ghi **reason** thực, không chỉ mã cuối. Nếu downstream nhận HTTP 502 từ gateway nhưng gateway log cho thấy backend trả HTTP 502 hợp lệ, cần phân biệt **forwarded 502** với **gateway-generated 502**.

## 9. gRPC retries qua service mesh và proxy

gRPC thường dùng HTTP/2 và báo kết quả RPC ở `grpc-status` trong trailers, không nhất thiết ở HTTP status:

```text
HTTP/2 :status: 200
content-type: application/grpc
...
grpc-status: 14  # UNAVAILABLE
```

Một RPC có `grpc-status: 14` đã thất bại dù HTTP status là 200. Một proxy hoặc gRPC client có thể retry `UNAVAILABLE` nếu policy cho phép và method an toàn. Lỗi `DEADLINE_EXCEEDED (4)`, `RESOURCE_EXHAUSTED (8)`, `UNAVAILABLE (14)` có ý nghĩa khác nhau; không suy “HTTP 200 = RPC OK”.

Các điểm cần lưu ý:

1. **gRPC deadline** là tổng thời gian mà client chấp nhận; retries cần giữ ngân sách, không tạo attempts vô hạn.
2. **gRPC service config / client policy** và **mesh retry policy** có thể cùng tồn tại. Đếm attempts ở cả hai.
3. **Transparent retry** của gRPC có điều kiện riêng; việc một RPC fail không mặc định sẽ retry dù service config không đặt retries.
4. Khi call đã được server application xử lý hoặc stream đã **committed** theo semantics của gRPC, retry tự động không thể tùy tiện tái phát toàn bộ RPC.
5. **Streaming RPC** cần quan tâm message sequence, application ack, khả năng resume và side effects; không dùng policy unary đọc cho stream ghi.
6. Nếu một intermediary tạo HTTP 502/503/504 mà không có trailers gRPC hợp lệ, gRPC SDK có thể chuyển đổi transport error thành gRPC status theo mapping riêng. Thu cả HTTP status, gRPC status, details và trace để xác định retry condition nào đã kích hoạt.

Nếu có công cụ `grpcurl` và endpoint **gRPC Health Checking Protocol** hỗ trợ reflection hoặc có descriptor phù hợp, có thể gọi method đọc để kiểm tra trong môi trường được phép:

```bash
grpcurl -vv -d '{"service":""}' \
  api.example.test:443 grpc.health.v1.Health/Check
```

Đây là kiểm tra **health unary cụ thể**, chưa chứng minh gRPC method nghiệp vụ đang lỗi có cùng semantics, retry config hoặc backend selection. Không dùng `-insecure` để bỏ TLS validation; nếu reflection tắt, cần descriptor được owner cung cấp thay vì kết luận endpoint hỏng.

## 10. Quy trình điều tra có hệ thống

### Bước 1 — Phát biểu triệu chứng đúng tầng

Mẫu câu nên dùng:

> “Từ client VPN A, `GET /v1/catalog` trả HTTP 200 trong 250 ms lúc 10:28:10, nhưng gateway ghi 1 upstream reset và 1 retry sang backend B. Cần xác nhận vì sao attempt tới backend A reset và retry có làm tăng tail latency hoặc backend traffic không.”

Không chỉ báo “service OK vì 200” hoặc “backend A down” khi chưa biết source RST. Nếu user nhận 502/503/504, ghi **đúng mã cuối** và thời điểm, không tự thay bằng lỗi đã được proxy retry.

### Bước 2 — Thu baseline logic vs attempts

Trong một cửa sổ ví dụ 5 phút có đồng bộ clock, ghi:

- Logical request count, downstream 2xx/4xx/5xx theo route/tenant/region; p50/p95/p99.
- Upstream attempts, retries attempted, retries succeeded, retries exhausted, retries overflow/budget exceeded.
- Attempts theo error reason: connect failure, reset, timeout, 5xx, 429 hoặc gRPC status.
- Endpoints, healthy pool, outlier ejections, circuit breaker, connection pool saturation.
- Backend CPU/queue/DB connections và retry amplification ratio.
- Policy version, rollout/config changes, client retry settings, traffic source và SLO.

Nếu dùng metrics vendor, tên counter và ý nghĩa “request”, “retry”, “attempt” phải được xác nhận. Đừng so một metric đo logical requests với một metric đếm HTTP/2 streams mà không hiểu scope.

### Bước 3 — Chọn một request cụ thể và lần theo

Từ log client hoặc response header, lấy logical request ID, timestamp, method/path, status, timeout và source. Tra edge → gateway → mesh → backend; tạo bảng:

| Tầng | Logical ID / attempt | Upstream được chọn | Kết quả | Thời gian |
| --- | --- | --- | --- | --- |
| Client | L-100 | Edge | HTTP 200 cuối | 280 ms |
| Edge | L-100 / forward 1 | Gateway | Forward success | 260 ms |
| Gateway | L-100 / attempt 1 | Backend A | Reset trước headers | 68 ms |
| Gateway | L-100 / attempt 2 | Backend B | HTTP 200 | 131 ms |
| Backend A | app log? | Shared DB? | Chưa xác minh | Chưa biết |
| Backend B | L-100 / attempt 2 | — | HTTP 200 | 125 ms |

Chưa thấy backend A log **không tự chứng minh** attempt chưa tới A; log có thể sampling hoặc bị mất do process crash. Cần capture/log khác nếu yêu cầu truy nguồn lỗi.

### Bước 4 — Xác minh retry condition và deadline thực

Đọc config hiện tại của owner (không thay đổi) để trả lời:

- Status, error flag, gRPC code nào được retry?
- Max retries/attempts tính cả lần đầu hay không? (cách đặt tên khác theo sản phẩm).
- Per-try timeout, global deadline, backoff/jitter và Retry-After có được dùng không?
- Có retry budget/circuit breaker, max in-flight, outlier ejection không?
- Có buffer request body? Có thể replay POST hay streaming không?
- Có retry tại client, CDN, API gateway **và** mesh không?
- Retry có chuyển endpoint hoặc region? Traffic allocation/consistent hashing/session stickiness ảnh hưởng không?

**Không giả định rằng “retry=3” luôn nghĩa ba lần gửi lại.** Một nền tảng dùng “3 attempts” (gồm lần đầu), nền tảng khác dùng “3 retries” (thêm ba lần). Báo cáo ghi giá trị cấu hình và **số upstream attempts quan sát thực**.

### Bước 5 — Đối chiếu dữ liệu mạng và ứng dụng

Khi reason là connect error/reset/timeout, kiểm tra DNS, route/source, TCP SYN/SYN-ACK/RST tại **proxy → backend**, TLS/mTLS chain/SNI và NAT/firewall ở chặng này. Khi reason là HTTP 503/429, tập trung log application/quota/overload/health. Khi là gRPC, kiểm tra `grpc-status`, trailers, deadline và streaming. Một trace có thể cho thấy backend thực hiện DB transaction rồi bị timeout: trong trường hợp ấy **không tự retry thao tác ghi**.

### Bước 6 — Kết luận và quyết định thay đổi

Phân loại rõ ba trường:

- **Đã xác minh:** có hai upstream attempts, reset trước headers tại proxy, backend B trả 200.
- **Giả thuyết:** reset do stale keep-alive connection phía backend A.
- **Chưa biết:** backend A đã nhận byte nào, middlebox nào tạo RST, client SDK có retry không.

Phép đo tiếp theo phải nhằm phân biệt giả thuyết, không phải “đổi timeout xem còn lỗi không”. Khi phải thay retry policy, chỉ sau khi có owner, approval, phạm vi route, baseline, dự kiến tác động, rollback và bảo đảm nghiệp vụ.

## 11. Hai ví dụ phân tích chi tiết

### 11.1. Tình huống A — Retry che một backend lỗi

**Bối cảnh giả định:** Dịch vụ catalog có hai pod A/B. Trong 10 phút, client chỉ thấy lỗi HTTP 5xx khoảng 0,1%, nhưng `upstream_reset` tại ingress tăng từ 0,2% lên 8%. P99 latency tăng gấp đôi.

**Log rút gọn:**

```text
time=2026-12-08T10:28:10+07:00
logical_id=req-cat-42 method=GET path=/v1/catalog
downstream=200 total_ms=260
attempt1: backend=a, result=upstream_reset_before_headers, duration=62ms
attempt2: backend=b, result=200, duration=135ms
```

**Giả thuyết ban đầu:** backend A hoặc connection reuse tới A gặp lỗi ngắt quãng. **Không** kết luận A crash chỉ từ `upstream_reset`; reset có thể do firewall, LB trung gian hoặc stale connection.

**Chuỗi kiểm chứng:**

1. Tách reset theo backend A/B, source proxy và thời gian; xem có trùng idle timeout hoặc rollout không.
2. So backend process/connection logs, listener, deployment, socket errors; capture filter nhỏ ở chặng proxy → A nếu cần.
3. So retry count, upstream errors, downstream success và p99 để lượng hóa mức **bị che**.
4. Nếu A thực sự lỗi, kiểm tra health/outlier policy và sửa nguyên nhân tại A; không mặc định tăng `max_retries` là giải pháp.
5. Sau thay đổi được duyệt, xác minh **attempt failure rate và tail latency giảm**, không chỉ final HTTP 200 vẫn ổn.

**Bài học:** một dịch vụ có thể đáp ứng thành công nhờ retry nhưng vẫn mang rủi ro khi số endpoint khỏe hoặc retry budget không còn.

### 11.2. Tình huống B — Retry khuếch đại 503 và tạo dữ liệu trùng

**Bối cảnh giả định:** `POST /v1/orders` ghi vào database. Client SDK cho phép ba attempts; gateway cho hai; mesh cho hai. Database đang chậm, gateway ghi timeout sau khi gửi body, retry sang pod khác. Backend không có cơ chế idempotency/dedup bền.

**Dấu hiệu:**

```text
Logical order: order-client-ref-99
Request status cuối: HTTP 504
Upstream attempts: >1 trên nhiều pod
DB audit: xuất hiện 2 record tạo đơn cho cùng logical operation
Request body: đã gửi tới backend trước timeout
```

**Kết luận quan trọng:** timeout/504 cuối **không chứng minh lệnh ghi thất bại**. Retry có thể đã gửi lại sau khi một attempt commit nhưng response không đến gateway. Đây là sự cố **tính đúng đắn dữ liệu**, không chỉ availability.

**Hành động an toàn:**

1. **Ngừng hoặc hạn chế phép thử ghi** gây tác dụng phụ, kích hoạt xử lý sự cố dữ liệu theo owner.
2. Ghép logical request ID, per-attempt IDs và DB transaction/audit để xác minh trùng.
3. Kiểm tra hợp đồng idempotency; nếu chưa có, không cho gateway tự retry POST sau khi request đã gửi.
4. Thiết kế idempotency key gắn với transaction/dedup đúng scope và xử lý kết quả chưa chắc chắn; kiểm tra cùng owner ứng dụng.
5. Giới hạn retries tại từng tầng và tổng tải khi dependency chậm; thêm backoff/jitter và budget nếu hợp đồng an toàn cho phép.
6. Sau thay đổi, test trong lab bằng thao tác ghi được kiểm soát và kiểm tra **không tạo dữ liệu trùng**, không chỉ HTTP success rate.

**Bài học:** một retry thành công về mặt HTTP có thể gây lỗi nghiệp vụ nghiêm trọng hơn lỗi timeout ban đầu.

## 12. Bảng quyết định theo triệu chứng

| Triệu chứng | Có thể xảy ra | Ưu tiên kiểm chứng |
| --- | --- | --- |
| Client 200 ổn định, upstream errors tăng | Retry đang che lỗi. | Metrics attempt, retry success/exhausted, p99, endpoint distribution. |
| Client p99 tăng nhưng 5xx không tăng | Các attempts thất bại trước khi response cuối thành công. | Per-try duration, backoff, timeout/retry timeline. |
| Cả client 5xx và backend load tăng sau bật retry | Retry amplification hoặc dependency chung quá tải. | Tổng attempts/logic, client/proxy/mesh policy, queue/CPU. |
| 503 + circuit breaker open | Thiếu capacity hoặc thắt ngưỡng theo chính sách. | Breaker counters, pool saturation, retry contribution, health state. |
| 429 tăng sau nhiều 503/504 | Retry storm có thể đụng rate limiter. | Retry-After, limiter key, rate vs attempts, backoff/jitter. |
| Một backend có resets; retry endpoint khác thành công | Backend/path cục bộ hoặc stale pool. | Logs/capture A vs B, health, connection idle. |
| POST tạo dữ liệu trùng sau timeout | Attempt đầu đã có side effect trước khi response mất. | DB audit, idempotency/dedup, proxy buffering, policy non-idempotent. |
| gRPC HTTP 200 nhưng `grpc-status: 14` | RPC lỗi UNAVAILABLE; policy có thể retry. | Per-attempt grpc-status, client SDK, mesh, propagated deadline. |
| Downstream HTTP 502/504, gateway attempt count = 1 | Không nhất thiết đã retry; policy/budget có thể cấm. | Retry eligibility, body replay, deadline, budget/exhaustion. |
| Không còn thấy backend lỗi sau “đổi proxy” | Có thể proxy đang retry/đổi endpoint hoặc log bị thiếu. | Upstream attempts, per-endpoint counters, tracing sampling. |

## 13. Mẫu biên bản sự cố retry tại proxy

Mẫu dưới đây là dữ liệu **minh họa**; số liệu phải được thay bằng output thực tế trong incident được phép truy cập.

```yaml
incident_id: NET-PROXY-20261208-009
topic: "Proxy retry che khuất hoặc khuếch đại lỗi"
status: investigating
window:
  start: "2026-12-08T10:28:00+07:00"
  end: "2026-12-08T10:35:00+07:00"
  clocks_synchronized: "đang xác minh"
impact:
  user_symptom: "P99 tăng; thỉnh thoảng HTTP 504"
  affected_route: "GET /v1/catalog"
  client_scope: "VPN A, chưa xác minh các site khác"
logical_request:
  id: "req-cat-42"
  method: GET
  url: "https://api.example.test/v1/catalog"
  client_ip: "10.20.8.17"
  remote_edge_ip: "203.0.113.20"
  client_retry_policy: "chưa xác minh"
  downstream_final_status: 200
  downstream_total_ms: 260
proxy:
  tier: "API gateway / ingress"
  route: "catalog-v1"
  overall_timeout: "chưa xác minh"
  per_try_timeout: "chưa xác minh"
  retry_condition: "upstream reset trước response headers"
  max_attempts_configured: "chưa xác minh"
  attempts_observed: 2
  attempt_records:
    - attempt: 1
      host: "192.0.2.11:8080"
      outcome: "reset before headers"
      elapsed_ms: 62
      request_body_forwarded: "không áp dụng cho GET trong ví dụ"
    - attempt: 2
      host: "192.0.2.12:8080"
      outcome: "HTTP 200"
      elapsed_ms: 135
      request_body_forwarded: "không áp dụng"
  backoff_ms_observed: "chưa xác minh"
  retries_budget_status: "chưa xác minh"
  other_retry_layers: "edge/mesh/client chưa xác minh"
metrics:
  logical_requests: "cần thu theo route và thời gian"
  upstream_attempts: "cần thu theo cùng phạm vi"
  retry_rate: "chưa xác minh"
  upstream_reset_rate: "chưa xác minh"
  latency_p99: "cần so baseline"
observations:
  - "Gateway đã ghi nhận hai upstream attempts của một logical request"
  - "Attempt đầu reset, attempt sau trả 200"
  - "Downstream HTTP 200 đã che lỗi upstream của attempt đầu"
hypotheses:
  - "Stale keep-alive hoặc lỗi cục bộ trên đường tới backend A"
not_proven:
  - "Chưa xác minh ai phát RST"
  - "Chưa biết retry ở client/edge/mesh có làm tăng tổng số attempts không"
  - "Chưa đủ bằng chứng để thay timeout hoặc max retries"
next_actions:
  - "Đối chiếu logs/capture chặng gateway -> backend A"
  - "So per-attempt errors, amplification ratio, latency p99"
  - "Đọc chính sách retry/idle timeout và health pool thực"
changes_made: "Không"
owner: "đội ingress/service mesh phối hợp backend và SRE"
```

Nếu đang điều tra `POST` ghi, thêm trường idempotency key được **băm/ẩn danh**, trạng thái commit/dedup và business effect theo giao dịch. Không lưu raw request body, API key, cookie, bearer token hay dữ liệu cá nhân vào ticket. Với NAT/service mesh, lưu 5-tuple trước/sau biến đổi và trace/span ID đã được hệ thống xác minh.

## 14. Kiểm soát thay đổi chính sách retry

### 14.1. Điều kiện trước thay đổi

Không nên chỉnh `max_retries`, `retry_on`, timeout hoặc circuit breaker khi chưa trả lời:

1. **Lỗi gốc ở đâu?** Phân loại connect failure/reset/HTTP code/gRPC status và upstream endpoint.
2. **Retry có che lỗi không?** Downstream 2xx có tăng nhờ upstream attempts lỗi không; user p99 có vượt SLO?
3. **Retry có nhân tải không?** Có attempts tại client, edge, gateway, mesh và SDK hay không?
4. **Nghiệp vụ có an toàn không?** Request đọc hay ghi; có idempotency/dedup/stream replay contract chưa?
5. **Deadline còn bao nhiêu?** Attempt mới có khả năng hoàn tất trước deadline không?
6. **Upstream còn capacity không?** Health, queue, breaker, DB connection và rate-limit cho biết gì?
7. **Phạm vi rủi ro là gì?** Route, tenant, region, version, source/IP, canary, traffic shift?
8. **Có chủ sở hữu/phê duyệt/rollback không?** Đã lưu cấu hình ban đầu và tiêu chí dừng?

### 14.2. Giả thuyết có thể đo thay vì thay đổi mù

Ví dụ giả thuyết:

> “Các reset chỉ xuất hiện ở upstream keep-alive connection đã idle hơn 60 giây. Nếu đồng bộ idle timeout hoặc tránh reuse connection không hợp lệ theo cấu hình được phê duyệt, tỷ lệ reset trên attempt đầu sẽ giảm; không cần tăng số retry.”

Đo trước/sau cùng route/client, cùng time window đủ đại diện và lưu lượng tương ứng:

- Tỷ lệ upstream attempt lỗi, lý do retry, retries succeeded/exhausted.
- `attempts_per_logical_request` và backend traffic.
- HTTP/gRPC final success/error, p95/p99 latency và SLO.
- Backend capacity, queue, CPU/connection pool, circuit breaker.
- Tác dụng phụ dữ liệu (duplicate operations, idempotency conflicts) nếu có nghiệp vụ ghi.

Một thay đổi khiến downstream 5xx giảm nhưng backend attempts tăng gấp đôi và p99 vượt SLO **không nhất thiết là cải thiện**.

### 14.3. Biện pháp thường xem xét khi đúng nguyên nhân

- **Sửa lỗi gốc** ở backend/network/TLS, không để retry thay thế sửa chữa.
- **Retry có giới hạn** cho những lỗi thoáng qua và method thực sự an toàn; quan sát retry budget.
- **Exponential backoff có jitter** và tôn trọng `Retry-After`/pushback phù hợp.
- **Giới hạn tổng số tầng có retry**; chọn một tầng chịu trách nhiệm khi có thể để tránh nhân attempts.
- **Duy trì deadline end-to-end**, không mở per-try timeout lớn hơn budget logic.
- **Circuit breaker, load shedding, outlier detection** khi đã xác minh load/health behavior; đánh giá tác động giảm capacity.
- **Idempotency keys/dedup bền vững** cho thao tác ghi và rõ semantics khi response bị mất.
- **Observability per-attempt** để không biến những lần retry thành lỗi “vô hình”.

Không áp dụng các biện pháp trên như một checklist thay cấu hình hàng loạt; mỗi lựa chọn cần dựa trên bằng chứng, thử nghiệm nhỏ được duyệt và rollback.

## 15. Bài tập tình huống và đáp án định hướng

### Bài A — Client thấy HTTP 200, backend A trả 503

**Đề bài:** Access log gateway ghi `attempt #1 backend A → HTTP 503`, `attempt #2 backend B → HTTP 200`. Client chỉ nhận 200. Nhóm vận hành cho rằng vì client không lỗi nên không cần kiểm tra A.

**Đáp án:** Có retry thành công che lỗi upstream. Cần so lỗi của A theo thời gian, nguyên nhân 503, healthy pool, p95/p99 và attempt count. Người dùng chưa thấy lỗi trong request này, nhưng khả năng phục hồi phụ thuộc retry budget và endpoint B. Không tăng retry mà bỏ qua lỗi A.

### Bài B — Có tối đa 3/2/2 attempts ở ba tầng

**Đề bài:** Client tối đa 3 attempts, gateway tối đa 2 cho mỗi client attempt, mesh tối đa 2 cho mỗi gateway attempt. Trong điều kiện tất cả attempts được kích hoạt, backend có thể nhận tối đa bao nhiêu attempts cho một logical request?

**Đáp án:** `3 × 2 × 2 = 12`. So với một attempt là 11 lần thêm. Đây là mức trần minh họa, không phải số thực cố định; phải đo logs và tính đến deadline/budget/circuit breaker.

### Bài C — POST ghi đơn hàng timeout, gateway muốn retry

**Đề bài:** Proxy đã gửi `POST /orders` và body tới backend. Sau đó proxy hết thời gian chờ, không nhận HTTP response; backend có thể đã ghi đơn hàng. Có nên retry sang pod khác?

**Đáp án:** **Không mặc định.** Lần đầu có thể đã commit. Chỉ retry khi nghiệp vụ có hợp đồng idempotency/dedup đủ an toàn và hệ thống xử lý trạng thái không chắc chắn. Kiểm tra DB/audit, per-attempt ID, transaction semantics; không dùng “POST retry on timeout” chung cho production.

### Bài D — Một backend reset khi reuse connection

**Đề bài:** Gateway thường gặp reset ở attempt đầu sau khoảng idle dài, attempt hai trên kết nối mới thành công. Đề xuất tăng max attempts từ 2 lên 5.

**Đáp án:** Hướng ưu tiên là kiểm tra stale connection, idle timeout giữa gateway/server/firewall, reuse policy và capture. Tăng max attempts che triệu chứng nhưng có thể làm tail latency và tải tăng. Chỉ đổi chính sách sau khi có bằng chứng và đánh giá SLO.

### Bài E — 503 tăng sau khi bật retry

**Đề bài:** Khi backend queue dài, gateway bắt đầu retry `HTTP 503` từ 2 attempts lên 4 attempts. CPU, queue và 503 đều tăng mạnh.

**Đáp án:** Nghi retry amplification gây overload. So logical requests và upstream attempts, total in-flight, queue/dependency saturation, Retry-After, breaker. Xem xét rollback thay đổi đã duyệt và điều tiết load; không tiếp tục tăng attempts.

### Bài F — gRPC trả HTTP 200 nhưng RPC lỗi

**Đề bài:** Một RPC trả HTTP/2 `:status 200` nhưng trailers có `grpc-status: 14`. Client gRPC retry và cuối cùng thành công. HTTP dashboard báo 100% 2xx.

**Đáp án:** gRPC attempt đầu `UNAVAILABLE`; lỗi bị che khỏi HTTP status dashboard. Thu per-attempt gRPC codes, deadline, client/mesh attempts, request method và safety. Không khẳng định RPC đầu thành công chỉ vì HTTP 200.

### Bài G — 429 có Retry-After nhưng gateway retry ngay

**Đề bài:** Upstream trả `429 Retry-After: 30`. Gateway lập tức retry ba lần trong 100 ms, tạo thêm 429. Có nên giảm Retry-After xuống 0?

**Đáp án:** Không. Phải xem policy limiter/quota và bảo đảm proxy/client tôn trọng hướng dẫn chờ và retry budget theo contract. Retry tức thì có thể làm limiter bị đánh nặng hơn. Cần kiểm tra đơn vị, nguồn header, scope và backoff, không sửa limiter mù.

### Bài H — Chỉ có final 502, không thấy retries trong log

**Đề bài:** Client thấy 502, access log gateway có một dòng `status=502`. Nhóm trực kết luận gateway đã thử đúng một backend.

**Đáp án:** Chưa đủ bằng chứng. Access log downstream có thể chỉ ghi final status; cần `upstream_status`/addresses, retry counters, per-attempt tracing, config và error logs. Mặt khác nếu config không cho retry hoặc không replay được body, thực sự có thể chỉ một attempt. Phải xác minh, không suy từ một dòng log.

## 16. Checklist khi xử lý sự cố retry proxy

1. Đã phân biệt **logical request** với **upstream attempts** ở từng tầng chưa?
2. Có biết tầng nào retry: client SDK, CDN, API gateway, ingress, service mesh, backend client không?
3. Đã ghi đúng IP/route, method/path hoặc gRPC method, request ID, timestamps, proxy policy version chưa?
4. Với mỗi attempt, có **endpoint**, `status/error reason`, thời gian, điểm gửi body/headers và kết quả không?
5. Final 2xx có đang **che** upstream failures/timeout/503 không?
6. Có đo attempts per logical request và sự thay đổi p95/p99, queue/CPU, 429/503/504 không?
7. Retry condition có phù hợp **safety/idempotency**? Có thao tác đã commit mà response bị mất không?
8. Per-try timeout, overall deadline, backoff/jitter, retry budget, Retry-After và circuit breaker đã kiểm tra chưa?
9. Retry có đổi backend/region không? Các endpoints có dùng chung dependency đang lỗi không?
10. Nếu là HTTP/2/gRPC, đã đọc stream status, `grpc-status`, deadlines, trailers và attempt count thay vì chỉ HTTP status chưa?
11. Khi cần packet capture, đã đo đúng chặng **proxy → backend**, đúng namespace/5-tuple/trong thời gian lỗi chưa?
12. Logs/traces có sampling và schema giới hạn nào khiến attempts bị thiếu không?
13. Nếu cần chỉnh config, đã có owner, approval, baseline, thử nghiệm nhỏ, rollback và tiêu chí dừng chưa?
14. Sau thay đổi, đã xác nhận **đồng thời** user-visible success, attempt failure, load amplification, p99 và không trùng tác vụ ghi chưa?

## Ghi nhớ

**Retry ở proxy vừa có thể tăng khả năng phục vụ, vừa có thể che lỗi và nhân tải.** Một HTTP 200 cuối cùng không phủ nhận những attempt trước đã reset/503; nhiều tầng cùng retry có thể biến một yêu cầu logic thành hàng loạt upstream attempts, làm hàng đợi, latency và tỷ lệ lỗi tăng. Nguy hiểm hơn, retry sau khi đã gửi request ghi có thể nhân bản tác dụng nghiệp vụ nếu backend chưa có idempotency/dedup đúng. Cách chẩn đoán đúng là **truy vết từng attempt**, đối chiếu retry condition, endpoint, timeout, log và kết quả cuối, rồi chỉ thay policy có kiểm soát sau khi đã hiểu nguyên nhân.
