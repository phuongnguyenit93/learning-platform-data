# Timeout và deadline

Một hệ thống SaaS nhận yêu cầu xuất báo cáo. API gọi dịch vụ phân quyền, đọc database, truy vấn dữ liệu tổng hợp rồi tạo job. Khi một dependency chậm bất thường, request giữ connection, worker và database pool lâu hơn dự kiến. Client thấy ứng dụng “đơ”, tự retry; mỗi lần retry lại tạo thêm một job. Sau một phút, những tenant không liên quan cũng bị chậm vì pool dùng chung đã cạn. Để cứu tình hình, một lập trình viên tắt timeout của policy service và bỏ qua kiểm tra quyền khi service đó không phản hồi. **Vấn đề availability lúc đầu đã biến thành vấn đề authorization và integrity.**

Một trường hợp khác: payment provider nhận lệnh hoàn tiền và xử lý thành công, nhưng HTTP response đến quá muộn nên client timeout. Nếu worker suy luận “timeout tức là chưa hoàn” rồi gọi lại bằng một operation ID mới, người dùng có thể bị hoàn tiền hai lần.

**Timeout và deadline** là các công cụ cơ bản để giới hạn thời gian một operation có thể chờ hoặc tiêu thụ tài nguyên. Thiết kế an toàn cần phân biệt **thời hạn của toàn bộ công việc** với **giới hạn chờ ở từng giai đoạn**; truyền giới hạn thời gian giữa các service, tránh retry khuếch đại tải, biết cách ngừng công việc, và giữ quyền/dữ liệu đúng ngay cả khi kết quả từ bên ngoài chưa xác định.

Bài **“Timeout và deadline”** thuộc chương **Availability design** của mô-đun **Secure Design Principles**. Mục tiêu là áp dụng **least privilege, secure defaults, defense in depth, fail secure, trust boundaries và attack surface reduction** vào thiết kế bảo vệ tính sẵn sàng, thay vì chỉ “chọn một con số timeout” cho cấu hình HTTP.

**Kết quả học tập:** Người đọc có thể phân biệt connect/read/idle/transaction/lease timeout và deadline; tính toán, lan truyền, phân bổ ngân sách end-to-end; thiết kế cancellation và retry có idempotency; xử lý external outcome không xác định; bảo vệ tenant khỏi tài nguyên bị giữ quá lâu; lập SLO, ma trận kiểm thử và ADR cho hệ thống thực tế.

## 1. Định nghĩa: timeout và deadline khác nhau ở đâu?

- **Timeout** là giới hạn thời gian cho một hành động hoặc một giai đoạn, thường được diễn tả như một khoảng thời lượng: “không đợi kết nối lâu hơn 300 ms” hoặc “một attempt không vượt 2 giây”.
- **Deadline** là thời điểm mà một operation phải hoàn thành hoặc ngừng chờ theo contract: “request này còn 800 ms để trả phản hồi có ý nghĩa”. Nó có thể được biểu diễn bằng **thời điểm tuyệt đối** hoặc bằng **thời lượng còn lại**, tùy giao thức.
- **Time budget** là lượng thời gian còn lại trước deadline sau khi tính đến thời gian đã dùng và phần dự phòng.
- **Cancellation** là tín hiệu yêu cầu ngừng một phần công việc khi không còn cần hoặc không còn được phép tiếp tục. Tín hiệu hủy **không bảo đảm** mọi side effect đã được đảo ngược.
- **Lease** là quyền sở hữu/làm việc có hạn với một tài nguyên theo thời gian, thường cần renewal hoặc fencing; lease expiry khác request timeout.
- **TTL (time to live)** là thời hạn tồn tại/hợp lệ của dữ liệu, token, job hoặc cache entry; TTL không tự giới hạn thời gian một CPU task đang chạy.

### 1.1. Một ví dụ có nhiều loại thời gian

~~~text
Request to Report API:
  Overall deadline:     2.000 ms
  Authentication:       150 ms max budget
  Authorization PDP:    200 ms local cap
  Database acquisition: 100 ms pool-acquire timeout
  Database statement:   600 ms statement timeout
  Formatter:            300 ms local CPU limit
  Response reserve:     100 ms for serialization/network

Nếu các bước sớm đã tiêu tốn 1.600 ms, bước cuối
không được lấy toàn bộ 300 ms theo con số cấu hình ban đầu
mà phải xét remaining budget thực tế.

Các con số chỉ minh họa, không phải cấu hình dùng chung cho mọi sản phẩm.
~~~

### 1.2. Timeout không đồng nghĩa “tác vụ đã thất bại hoàn toàn”

Khi phía client ngừng chờ, server hoặc provider có thể vẫn đang xử lý, transaction có thể đã commit, object có thể đã ghi và message có thể đã được publish. Cần tách:

1. **Caller stopped waiting**: người gọi không còn chờ phản hồi.
2. **Operation cancelled**: bên nhận đã xác nhận một cơ chế hủy.
3. **Operation failed without side effect**: có bằng chứng operation không thực hiện.
4. **Operation outcome unknown**: kết quả chưa xác định, cần tra cứu/đối soát.
5. **Operation completed**: có bằng chứng side effect/commit đã xảy ra.

Đánh đồng các trạng thái này là nguồn của double charge, job trùng và mất tính toàn vẹn dữ liệu.

## 2. Tại sao đây là quyết định kiến trúc bảo mật?

Availability là một mục tiêu bảo mật bên cạnh confidentiality và integrity. Một dependency chậm có thể biến **thời gian chờ** thành tài nguyên mà attacker chiếm giữ.

### 2.1. Các cách chờ vô hạn gây hại

- **Connection exhaustion:** client giữ kết nối lâu, pool hết slot và request hợp lệ phải chờ.
- **Thread/worker starvation:** tác vụ chờ I/O chiếm worker không phục vụ được request khác.
- **Memory pressure:** buffer, body, promise, context hoặc object bị giữ đến khi task kết thúc.
- **Cascading failure:** service A chờ B, B chờ C; latency tăng lan toàn hệ thống.
- **Retry amplification:** timeout dẫn đến nhiều retry, làm dependency yếu càng quá tải.
- **Cross-tenant interference:** một tenant có query hoặc export chậm làm giảm SLO của tenant khác.
- **Inconsistent state:** cancel/retry sai có thể tạo side effect trùng hoặc thiếu.
- **Policy bypass temptation:** hệ thống bỏ authentication/authorization khi dịch vụ chính sách chậm.
- **Unbounded queues:** producers enqueue nhanh hơn consumers, tuổi job tăng và kết quả lỗi thời.
- **Resource lock contention:** transaction giữ lock quá lâu hoặc chờ lock không có giới hạn.

### 2.2. Một invariant thời gian có ý nghĩa bảo mật

Ví dụ:

> Không request analytics nào được giữ DB connection của shared pool quá ngân sách được cấp; request đã hết deadline không được mở thêm downstream call; mọi side effect nhạy cảm vẫn phải qua authorization và idempotency kể cả sau timeout.

Điều này phải được **định nghĩa, thực thi và đo lường**, không phải lời hứa của SDK.

## 3. Threat model cho timeout/deadline

Người thiết kế cần xem cả lỗi vận hành lẫn khả năng lạm dụng chủ động.

| Actor hoặc sự cố | Khả năng | Tài sản bị tác động |
|---|---|---|
| **Client chậm hoặc cố tình giữ kết nối** | Gửi header/body rất chậm, giữ socket lâu. | Connection, memory, parsing/HTTP workers. |
| **User được xác thực nhưng lạm dụng** | Chạy query/report quá nặng, phát nhiều job. | Shared DB, worker CPU, tenant SLO. |
| **Dependency chậm** | IdP, PDP, KMS, database, DNS, provider bị tăng latency. | Latency end-to-end, hàng đợi và backlog. |
| **Client retry tự động** | Gửi lại sau timeout không có idempotency key. | Duplicate state changes, provider calls. |
| **Queue redelivery** | Message được gửi lại sau lease/ack deadline. | Duplicate processing và resource consumption. |
| **Worker bị chiếm** | Cố ý giữ lock, kéo dài query hoặc không ack message. | Capacity, dữ liệu tenant khác nếu quyền rộng. |
| **Network partition** | Request tới đích nhưng response thất lạc. | Unknown outcome và reconciliation. |
| **Clock issue** | Clock jump, lệch đồng hồ, server restart. | Deadline propagation, expiry/lease validity. |
| **Operator/config lỗi** | Timeout vô hạn, fallback fail-open, retry không giới hạn. | Availability, integrity, auditability. |
| **Control plane compromise** | Sửa policy/quota hoặc disable timeouts. | Toàn cụm, blast radius nhiều tenant. |

### 3.1. Ghi rõ giả định

Không phải service nào cũng phải chịu malicious client trực tiếp. Tuy nhiên một gateway hợp lệ, một producer broker hoặc một plugin có thể bị chiếm. **Mạng nội bộ và workload identity hợp lệ không làm mọi request rẻ, nhanh hoặc an toàn.**

### 3.2. Phân biệt mục tiêu an toàn và mục tiêu hiệu năng

- **SLO latency**: phần lớn request hợp lệ hoàn thành trong khoảng đã cam kết.
- **Safety invariant**: không tạo quyền hoặc side effect trái phép để giữ latency.
- **Capacity limit**: không cho một actor vượt quota hoặc chiếm tài nguyên dùng chung.
- **Recovery guarantee**: khi dependency hồi phục, backlog và retry được kiểm soát, không tạo storm.

Một hệ thống trả 403 cho mọi request sẽ không vi phạm vài bất biến safety nhưng **không đáp ứng availability**. Phải có cả kiểm thử đường hợp lệ.

## 4. Các loại timeout thường gặp

| Loại | Giới hạn | Tình huống sử dụng | Điều không bảo đảm |
|---|---|---|---|
| **DNS resolution** | Thời gian phân giải tên đích. | Tránh resolver làm đứng toàn call. | Không bao trùm TCP/TLS nếu cấu hình tách. |
| **Connect timeout** | Thời gian thiết lập transport connection. | Dependency không thể kết nối. | Không giới hạn xử lý request sau khi connect. |
| **TLS handshake timeout** | Thời gian xác thực và thương lượng TLS. | Kết nối bị giữ trong handshake. | Không thay certificate/peer validation. |
| **Pool acquisition timeout** | Thời gian đợi một connection từ pool. | Shared DB/HTTP pool bão hòa. | Không dừng query sau khi lấy connection. |
| **Response header / first byte** | Đợi phản hồi đầu tiên. | Backend chậm hoặc không phản hồi. | Không giới hạn toàn bộ body stream. |
| **Read inactivity timeout** | Khoảng không nhận byte mới. | Kênh truyền bị treo. | Peer gửi vài byte định kỳ có thể giữ lâu. |
| **Write inactivity timeout** | Khoảng không thể gửi thêm dữ liệu. | Slow receiver, network backpressure. | Không tự giới hạn operation end-to-end. |
| **Total/request timeout** | Toàn vòng xử lý một attempt/request. | API latency budget. | Side effect bên đích có thể tiếp tục sau hủy. |
| **Deadline** | Mốc hoàn thành end-to-end. | Phối hợp nhiều hop và retry. | Không tự enforce nếu service bỏ qua. |
| **DB statement timeout** | Thời gian thực thi statement theo DB. | Tránh query chiếm DB. | Có thể khác transaction/lock/pool timeout. |
| **Lock wait timeout** | Đợi lock không quá hạn. | Cạnh tranh dữ liệu. | Không tự đảm bảo invariant khi retry sai. |
| **Transaction timeout** | Thời lượng của transaction theo DB/runtime. | Giảm lock hold và resource retention. | Không rollback external side effects. |
| **Queue visibility/ack deadline** | Khoảng message được consumer sở hữu trước redelivery. | Recovery khi worker chết. | Không tự bảo đảm consumer chỉ chạy một lần. |
| **Job execution timeout** | Thời gian cho một job/attempt. | Worker pool, export/ML tasks. | Không bảo đảm cleanup thành công. |
| **Idle/keep-alive timeout** | Kết nối không hoạt động được giữ bao lâu. | Resource/capacity hygiene. | Không thay request deadline. |
| **Health-check timeout** | Thời gian một check cần phản hồi. | Load balancer, orchestration. | Không phản ánh toàn bộ luồng nghiệp vụ. |

### 4.1. Vấn đề phổ biến: timeout không có “total deadline”

Một thư viện có thể hỗ trợ connect timeout và read inactivity timeout nhưng không có **giới hạn tổng thời gian** cho body. Peer gửi 1 byte mỗi khoảng ngắn hơn read timeout có thể duy trì truyền dữ liệu lâu, gây slow-read/slow-response resource exhaustion.

Đối với endpoint có threat model như vậy, cần phối hợp **overall deadline, byte limit, throughput minimum hoặc stream duration policy**; không nhầm read inactivity timeout với total request timeout.

### 4.2. Giá trị mặc định phải được kiểm chứng

SDK/HTTP client/DB driver có thể có default timeout khác nhau, thậm chí “không giới hạn”. Không suy rằng cấu hình load balancer áp dụng cho DB client hoặc worker. Inventory từng runtime, phiên bản và tuyến thực tế; đặt **explicit secure defaults** khi phù hợp.

## 5. Deadline end-to-end và vấn đề cộng dồn thời gian

Giả sử client chỉ chấp nhận kết quả trong 2 giây. Nếu API A gọi B, B gọi C, và mỗi bên đều có timeout 2 giây, request có thể kéo dài lớn hơn mong muốn, đặc biệt khi A retry B.

~~~mermaid
flowchart LR
    U["Client deadline 2.000 ms"]
    G["Gateway 100 ms"]
    A["API A 150 ms"]
    B["Service B 700 ms"]
    C["Database 450 ms"]
    R["Serialize/response 200 ms"]
    U --> G --> A --> B --> C --> R
~~~

Các số này là **ví dụ giả định**, không đo từ hệ thống cụ thể. Nếu còn 1.000 ms trước khi vào B, B không nên bắt đầu một call C có worst-case budget 1.500 ms chỉ vì local config cho phép.

### 5.1. Công thức tư duy

Gọi:

- \(D\): deadline end-to-end do server chấp nhận.
- \(t\): thời điểm hiện tại trên **đồng hồ phù hợp cho đo khoảng thời gian** trong process.
- \(R = \max(0, D-t)\): thời lượng còn lại.
- \(H\): phần thời gian cần giữ lại cho response, cleanup hoặc bước bắt buộc.
- \(L\): giới hạn thời lượng local theo policy cho operation đó.

Khi deadline được biểu diễn trên cùng thang thời gian đáng tin trong process, ngân sách cho bước kế tiếp có thể chọn:

\[
B_{\mathrm{step}} = \max(0,\min(L, R-H)).
\]

Nếu \(R \le H\), có thể **từ chối bắt đầu bước không đủ budget** thay vì chiếm thêm tài nguyên và chắc chắn không tạo kết quả kịp. Mức reserve và cách chia bước được lựa chọn theo sản phẩm, không phải công thức cố định cho mọi request.

### 5.2. Deadline toàn request khác deadline nghiệp vụ

Một HTTP request trả 202 Accepted có thể kết thúc trong 1 giây, còn một job export có deadline 15 phút và TTL kết quả 24 giờ. Không dùng deadline của HTTP response làm deadline sống của job trừ khi hợp đồng nghiệp vụ định nghĩa như vậy.

### 5.3. Không có “miễn phí” cho bước gọi tiếp

Mỗi hop có network overhead, serialization, scheduling, DNS/TLS, cache lookup và waiting time. Khi phân bổ budget, nên giữ margin cho return path và cleanup. Deadline propagation chỉ có ích nếu các downstream **thực sự tôn trọng nó**.

## 6. Chọn timeout từ dữ liệu và SLO

Một anti-pattern là chọn cùng timeout 30 giây cho mọi service. Giá trị phù hợp tùy latency distribution, criticality, retry strategy, tải cao và user journey.

### 6.1. Quy trình chọn tham số

1. Xác định **SLO/UX contract** của endpoint hoặc job.
2. Đo latency từng giai đoạn ở **tải thực tế**, bao gồm p95/p99 và tail latency; không chỉ average.
3. Xem biến động theo tenant, loại query, network region và giờ cao điểm.
4. Xác định **false timeout rate** chấp nhận được cho request hợp lệ.
5. Chọn local cap và overall deadline có margin; tính đến cold start, GC, TLS handshake, retry cost.
6. Xác định số retry tối đa, backoff, retry budget và hành vi overload.
7. Test tại p99 load, fault injection, network partition và partial failure.
8. Theo dõi số request kết thúc do mỗi loại timeout và điều chỉnh có kiểm soát.

### 6.2. Cẩn thận percentile composition

Không thể cộng p99 của từng hop rồi gọi đó là p99 end-to-end một cách máy móc: phân phối có phụ thuộc và mức độ song song. Ngược lại, chỉ dựa vào p50 dễ tạo timeout quá thấp cho request hợp lệ. Dùng dữ liệu tracing của toàn luồng và load tests để hiệu chỉnh.

### 6.3. Giá trị timeout quá ngắn cũng có thể làm giảm availability

Nếu provider thường xử lý 700 ms nhưng client đặt 100 ms, request hợp lệ bị hủy hoặc retry liên tục, dẫn đến self-inflicted overload. Timeout cần **đủ ngắn để ngăn tài nguyên treo quá lâu** và **đủ phù hợp để không phá luồng bình thường**. Không đặt timeout bằng 0 mà chưa biết thư viện diễn giải 0 là “ngay lập tức”, “không giới hạn” hay giá trị đặc biệt.

## 7. Đồng hồ: monotonic duration và wall-clock timestamp

Một deadline có thể được diễn đạt bằng timestamp tuyệt đối hoặc remaining duration. Hai cách không giống nhau về độ tin cậy và khả năng truyền qua process.

### 7.1. Trong một process: ưu tiên monotonic elapsed time

Để đo thời gian đã trôi, nên dùng **monotonic clock/timing API** thay vì chỉ dựa vào wall-clock Date.now(). Đồng hồ wall-clock có thể bị điều chỉnh do đồng bộ thời gian hoặc cấu hình, làm cho phép đo khoảng thời gian lệch.

~~~typescript
// Node.js: monotonic elapsed time trong cùng process.
function remainingMs(startedAtNs: bigint, budgetMs: number): number {
  const elapsedMs = Number(process.hrtime.bigint() - startedAtNs) / 1e6;
  return Math.max(0, budgetMs - elapsedMs);
}

const startNs = process.hrtime.bigint();
const budgetMs = 1800;
// Trước mỗi bước, tính remainingMs(startNs, budgetMs)
// thay vì cấp lại toàn bộ 1800 ms cho từng bước.
~~~

Giá trị monotonic trong một process **không được gửi sang máy khác như timestamp toàn cục**. Khi chuyển hop, gửi duration còn lại hoặc mốc deadline theo giao thức có xử lý clock skew.

### 7.2. Truyền deadline qua mạng

Một số protocol có cơ chế deadline chính thức, ví dụ gRPC hỗ trợ deadline/timeout và thư viện có thể chuyển ngân sách còn lại khi tiếp tục gọi downstream. Với HTTP nội bộ tự thiết kế, có thể gửi **remaining budget** hoặc deadline timestamp đã chuẩn hóa, nhưng phải:

- Xác định issuer/source tin cậy của metadata.
- Không để client chỉ định ngân sách vô hạn.
- Clamp theo server maximum và operation policy.
- Trừ đi elapsed time/transport overhead tại mỗi hop phù hợp.
- Xem clock skew nếu dùng timestamp tuyệt đối.
- Không dùng deadline như bằng chứng authorization hay sự thật nghiệp vụ.
- Không để một header timeout không tin cậy điều khiển pool/DB vô hạn.

### 7.3. Deadline timestamp và clock skew

Nếu máy A truyền deadline UTC tuyệt đối cho B, clock skew có thể làm B nghĩ deadline đã qua hoặc còn quá nhiều thời gian. Sử dụng clock synchronization, tolerance và local caps phù hợp; hoặc truyền **duration còn lại** và bắt đầu đo bằng monotonic clock phía B để hạn chế phụ thuộc clock tuyệt đối. Nếu nguồn tự khai duration quá dài, **server phải áp chính sách tối đa**.

### 7.4. TTL và lịch nghiệp vụ vẫn cần thời gian thực

Token expiry, lịch chạy báo cáo hoặc hóa đơn đến hạn thường cần wall-clock date/time. Không thay timestamp nghiệp vụ bằng monotonic process clock; hai loại đồng hồ giải quyết các bài toán khác nhau.

## 8. Kiến trúc timeout nhiều lớp: giới hạn nào có hiệu lực?

Một request có thể đi qua browser, CDN, WAF, gateway, API, service mesh, database, cache, queue và provider. Nếu chỉ đặt timeout ở frontend, backend có thể vẫn chạy sau khi browser đã bỏ đi.

~~~mermaid
flowchart LR
    U["Browser / mobile"]
    E["Edge / load balancer"]
    G["Gateway / PEP"]
    A["API"]
    P["Policy service"]
    B[("Database pool")]
    X["External provider"]
    U -->|"Caller deadline"| E
    E -->|"Ingress limits"| G
    G -->|"Remaining budget"| A
    A -->|"Policy call cap"| P
    A -->|"Statement/pool cap"| B
    A -->|"Provider attempt cap"| X
~~~

### 8.1. Các nơi đặt giới hạn

| Lớp | Giới hạn nên xem xét | Lý do |
|---|---|---|
| Browser/app client | Request deadline, cancellation từ UI. | Không chờ vô hạn và báo trạng thái đúng. |
| CDN/WAF/ingress | Header/body read, connection/idle, size limits. | Giảm slow-client và connection exhaustion. |
| Gateway | Overall request cap, authn/authz timeout, queueing budget. | Ngăn request chưa đủ quyền chiếm downstream. |
| App service | Per-operation deadline, downstream attempts, CPU/memory quotas. | Không sinh việc mới khi không đủ budget. |
| HTTP/gRPC client | Connect/TLS/response/total caps và signal. | Ngăn chờ I/O không giới hạn. |
| Database | Pool acquire, statement, lock, transaction limits. | Tránh lock/connection bị giữ dài. |
| Broker | Visibility/ack/lease, retention, redelivery, max age. | Recovery mà không tạo retry storm. |
| Worker | Job deadline, heartbeat/lease, resource cap. | Không chiếm worker vô hạn. |
| Provider integration | Attempt cap, unknown-outcome policy và idempotency. | Không retry external side effect sai. |
| Observability/audit | Buffer/flush timeout có kiểm soát. | Không biến telemetry thành nguồn bế tắc. |

### 8.2. Timeout từ gateway không thay timeout của backend

Một gateway có thể đóng kết nối ở mốc deadline, nhưng backend vẫn tiếp tục query tốn kém nếu không nhận/cưỡng chế cancellation. Do đó cần **deadline propagation và resource enforcement**, ngoài việc trả 504 ở ingress.

### 8.3. Chặn client giữ request body mãi

Với upload/API, cần body size limit, header/receive timeout, idle và total upload policy tương ứng; chỉ cho streaming upload dài khi use case hợp lệ và có quota. Cơ chế kiểm tra **tốc độ tối thiểu** phải dựa trên threat model và tránh vô tình loại client kết nối chậm được hỗ trợ.

## 9. API contract khi deadline gần hết

Trước khi triển khai, định nghĩa rõ:

1. Request có **overall deadline** hay job chỉ có ETA?
2. Caller được yêu cầu giảm deadline không? Có được yêu cầu tăng quá server max không?
3. Nếu không đủ time budget, API từ chối ngay hay trả 202 để chuyển sang async?
4. Operation có side effect nào và có thể báo kết quả chưa xác định không?
5. Timeout lỗi nào retryable, lỗi nào không?
6. Một deadline đã qua có được dùng để làm mới retry attempt không?
7. Caller có idempotency key/operation ID hay chưa?
8. Lỗi nên được ghi audit với actor, resource và outcome gì?
9. Có chính sách data minimization khi báo lỗi không?

### 9.1. Status code không thay nghĩa nghiệp vụ

HTTP 408, 429, 503, 504 hoặc lỗi transport có semantics khác nhau; framework và gateway có thể trả khác nhau tùy lúc. **Không dựa vào status code riêng lẻ để kết luận side effect không xảy ra**. Với command quan trọng, response nên có operation reference để client tra cứu trạng thái nếu đã được tạo.

### 9.2. Chuyển sang async khi công việc thực sự dài

Với export nhiều phút, cố giữ HTTP request chờ hoàn thành thường không phù hợp. Có thể trả 202 sau khi **validate, authorize và persist job/outbox thành công**, rồi cho client theo dõi bằng jobId có phân quyền. Worker phải có deadline/TTL/lease/quotas riêng, không kế thừa máy móc HTTP 2-second deadline.

## 10. Deadline propagation qua service-to-service

Một request tới service A còn 750 ms. A cần gọi service B qua gRPC hoặc HTTP, trong khi local cap của B là 1.500 ms. A nên cấp **tối đa ngân sách còn lại trừ margin**. B lại áp local maximum của B; mọi hop tính từ ngân sách đã tiêu.

### 10.1. Điều kiện an toàn

- Chỉ tin deadline metadata được truyền qua đường đã xác thực hoặc normalize tại ingress.
- Clamp về policy của route, tenant và operation.
- Không extend deadline mỗi khi gọi service tiếp theo.
- Không bắt đầu công việc không thể hoàn thành có ý nghĩa trong remaining budget, trừ khi chuyển sang async theo contract.
- Chuyển signal/cancellation tới downstream khi có thể.
- Bảo vệ access token/identity riêng; deadline không phải credential.
- Không làm mất trace correlation nhưng không log raw bearer tokens.

### 10.2. gRPC và deadline

gRPC có khái niệm deadline, trả lỗi **DEADLINE_EXCEEDED** khi quá hạn ở các tình huống tương ứng. Khi propagate, client/server library có thể tính remaining timeout để tránh lệch đồng hồ tuyệt đối. Tuy nhiên **không phải mọi downstream call tự kế thừa deadline trong mọi framework/language**, vì vậy cần xác minh configuration và test.

gRPC cancellation hoặc DEADLINE_EXCEEDED không chứng minh server-side side effect đã rollback. Bên nhận cần tự kiểm tra cancellation khi thích hợp và bảo vệ transaction/state.

### 10.3. Header tự thiết kế

Nếu tự dùng header như X-Request-Budget-Ms, đây chỉ là **một hợp đồng ứng dụng**, không phải chuẩn security tự xác minh. Gateway phải loại/chuẩn hóa header không tin cậy, đặt cap; service phải xử lý giá trị không hợp lệ, quá lớn, âm, NaN hoặc tràn kiểu dữ liệu. Không tin thông tin budget để bypass authorization, quota hay request body validation.

## 11. Mã minh họa: ngân sách end-to-end trong TypeScript

Ví dụ xây request budget bằng monotonic clock và tạo per-step timeout, tránh cấp lại toàn bộ giới hạn cho từng call:

~~~typescript
type RequestBudget = Readonly<{
  startedNs: bigint;
  budgetMs: number;
}>;

function newBudget(requestedMs: unknown, serverMaxMs: number): RequestBudget {
  const parsed = Number(requestedMs);
  const accepted = Number.isFinite(parsed) && parsed > 0
    ? Math.min(parsed, serverMaxMs)
    : serverMaxMs;
  return {
    startedNs: process.hrtime.bigint(),
    budgetMs: accepted
  };
}

function timeRemainingMs(budget: RequestBudget): number {
  const elapsed = Number(process.hrtime.bigint() - budget.startedNs) / 1e6;
  return Math.max(0, budget.budgetMs - elapsed);
}

function stepBudgetMs(
  budget: RequestBudget,
  localMaxMs: number,
  responseReserveMs: number
): number {
  const remaining = timeRemainingMs(budget) - responseReserveMs;
  return Math.max(0, Math.min(localMaxMs, remaining));
}

async function fetchPolicyDecision(
  budget: RequestBudget,
  verifiedPrincipal: VerifiedPrincipal,
  resource: TrustedResource
): Promise<Decision> {
  const ms = stepBudgetMs(budget, 200, 100);
  if (ms < 1) return { effect: "INDETERMINATE" };

  // Policy client phải hỗ trợ AbortSignal và enforce timeout thực.
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  try {
    return await policyClient.evaluate({
      principal: verifiedPrincipal,
      resource,
      signal: controller.signal
    });
  } finally {
    clearTimeout(timer);
  }
}
~~~

**Đây là pseudocode kiến trúc**, không phải thư viện có thể copy chạy ngay. Hãy dùng timing/cancellation API phù hợp runtime; đặt giới hạn số nguyên hợp lệ của timer; chặn NaN/Infinity/giá trị âm; propagating parent abort signal; xử lý failure của policy client và clean up. Nếu policy trả INDETERMINATE hoặc timeout, **không được đổi thành ALLOW**.

### 11.1. Điều quan trọng trong ví dụ

- **Một budget toàn request**, không mỗi hop reset thời gian.
- **Local cap** không được vượt remaining budget.
- **Response reserve** được trừ trước operation.
- **Cancellation signal** truyền tới dependency khi hỗ trợ.
- **Result INDETERMINATE** phải dẫn tới enforcement an toàn.
- **Không giả định abort tự rollback** database hoặc payment provider.

### 11.2. Không cho client tự cấp deadline vô hạn

Người dùng có thể gửi budget 10 giờ hoặc số vượt miền Number. Server phải đặt **serverMaxMs** và có min/step policy. Một client được phân quyền gọi export không có nghĩa được giữ HTTP connection, DB lock và CPU suốt nhiều giờ.

## 12. Cancellation: ngừng làm việc không đồng nghĩa đảo side effect

Khi caller đóng kết nối, deadline hết hoặc policy hủy job, nhiều tầng có thể nhận **cancellation request**. Nhưng khả năng hủy phụ thuộc component:

- Một HTTP call chưa gửi request có thể được ngừng trước khi phát.
- Query database có thể hỗ trợ cancel, nhưng cần xử lý race giữa cancel và commit.
- Worker có thể dừng tính toán CPU nếu kiểm tra signal/cooperative cancellation.
- Object upload có thể đã ghi một phần và cần cleanup/commit policy.
- Provider payment có thể đã xử lý, dù HTTP client đã abort.
- Queue job có thể đã publish; hủy caller không xóa event đã phát.

### 12.1. Cooperative cancellation

~~~typescript
async function buildReport(
  job: ApprovedReportJob,
  signal: AbortSignal
): Promise<ReportResult> {
  for (const page of await reportPlan.pages(job)) {
    if (signal.aborted) throw new Error("JOB_CANCELLED");
    // scopedRead phải honor signal hoặc có giới hạn riêng.
    const rows = await scopedRead.fetchPage(page, { signal });
    await reportStore.appendPending(job, rows);
  }
  if (signal.aborted) throw new Error("JOB_CANCELLED");
  return reportStore.finalizeWithVersionGuard(job);
}
~~~

Mã giả: cần thiết kế **staging output, atomic finalize/commit và cleanup**. Kiểm tra signal trước finalize không giải quyết hoàn toàn race khi cancellation xảy ra ngay sau check; quyền commit phải dựa trên **state/version guard** tại thời điểm thực hiện.

### 12.2. Cancellation signal có thể bị đến muộn hoặc mất

Đừng coi signal là kiểm soát duy nhất. State machine/job registry phải giữ CANCELLED/EXPIRED; worker recheck ở các điểm quyết định. Với action không thể rollback, cancellation có thể chuyển thành **stop further steps + reconciliation**, không phải xóa evidence.

### 12.3. Audit và hoàn nguyên

Khi hủy, ghi actor, lý do, thời điểm, job/operation, trạng thái cuối và side effect đã xảy ra. Không nên trả “Cancelled successfully” nếu hệ thống chỉ ngừng đợi nhưng provider vẫn có thể thực hiện operation.

## 13. Timeout và retry: tránh khuếch đại sự cố

Một timeout có thể làm caller retry; một service trung gian cũng retry; SDK của dependency cũng retry. Nếu mỗi tầng retry 3 lần, số attempts đến service cuối có thể tăng theo tích số lần thử, tạo **retry amplification**.

### 13.1. Retry chỉ khi thích hợp

Phân biệt:

- **Read idempotent** có thể retry trong một số lỗi tạm, nếu policy và ngân sách còn cho phép.
- **Write idempotent theo contract** cần operation ID để retry không tạo logical effect mới.
- **Write không idempotent** không nên retry mù khi outcome không xác định.
- **Invalid authentication/authorization** thường không được retry như lỗi transport.
- **Rate limited/overloaded** cần tuân theo hints và retry budget, không lập tức dội tải.
- **Expired overall deadline** không nên được reset vô hạn bằng một vòng retry mới.

### 13.2. Backoff và jitter

Khi nhiều client đồng loạt retry sau cùng một timeout, chúng có thể tạo đỉnh tải đồng bộ. Exponential backoff với **jitter**, retry caps và budget giúp giảm điều này. Tuy nhiên backoff cũng tiêu thời gian end-to-end: **không retry khi remaining budget không đủ**.

### 13.3. Retry budget và max attempts

Một retry budget có thể giới hạn số attempts, tổng thời gian hoặc tỷ lệ retry so với request gốc. Cần kiểm soát ở tầng thích hợp để tránh nhiều lớp cùng retry. Không dùng unlimited exponential backoff cho một job nghiệp vụ thiếu TTL; nó có thể lặp vĩnh viễn và tiếp tục tác động tới resource bị revoke.

### 13.4. Hedged requests có rủi ro riêng

Gửi yêu cầu tới nhiều replica để giảm tail latency chỉ nên thực hiện khi **operation được phép chạy lặp** và có cơ chế hợp nhất kết quả; với lệnh thanh toán hoặc tạo side effect, hedging có thể tạo tác động trùng. Ngay cả với read, hedging tăng tải và phải chịu quota.

## 14. Timeout trong database: pool, lock và transaction

Một request có deadline tổng 800 ms nhưng query dùng connection từ pool hết slot có thể tiêu hết deadline chỉ trong **thời gian acquire**. Khi đã lấy connection, statement có thể chạy lâu; nếu transaction giữ lock, request khác bị chậm theo.

### 14.1. Không chỉ dùng một statement timeout

- **Acquire timeout:** thời gian chờ connection từ pool.
- **Statement timeout:** giới hạn thực thi câu lệnh.
- **Lock wait timeout:** thời gian chờ resource lock.
- **Transaction timeout/idle-in-transaction:** thời gian transaction chiếm tài nguyên.
- **Client overall deadline:** giới hạn end-to-end, kể cả acquire và serialize.
- **Server-side cancellation:** cần xác minh DB driver thực thi như thế nào khi client abort.

### 14.2. Transaction timeout và tính toàn vẹn

Nếu transaction bị timeout, phải xác định **có commit hay chưa**. Một client nhận lỗi kết nối ngay sau COMMIT có thể không biết kết quả, giống bài toán provider. Không tự retry một insert/transfer bằng ID khác khi trạng thái không xác định; hãy kiểm tra operation ID/unique constraint hoặc query authoritative state.

### 14.3. Không thả lock qua network call dài

~~~text
KHÔNG NÊN:
  BEGIN TRANSACTION
  Lock payment row
  Call external provider (có thể chờ vài giây)
  Write outcome
  COMMIT

NÊN CÂN NHẮC:
  Transaction 1: verify + reserve budget + outbox; COMMIT
  Worker: call provider with stable idempotency key
  Transaction 2: settle/fail/unknown with state guard
  Reconciler: verify unknown outcome before release/compensation
~~~

Tách transaction theo ranh giới không đồng nghĩa mất tính toàn vẹn; cần state machine bảo vệ **reservation, expiry và unknown outcome**.

### 14.4. Tenant isolation

Một tenant với query quá nặng có thể chiếm shared pool. Bên cạnh statement timeout cần quota, concurrency caps, query cost limits, separate pools hoặc workload isolation tùy SLO. **Có authentication hợp lệ không có nghĩa một tenant được chiếm mọi capacity.**

## 15. Queue deadline, visibility timeout và job TTL

Với asynchronous workflow, cần nhiều kiểu thời hạn khác nhau:

| Tham số | Ý nghĩa | Khi sai |
|---|---|---|
| **Enqueue time** | Khi job được ghi nhận bởi nguồn đáng tin. | Không tính được queue age. |
| **Job expiry/deadline** | Mốc job không còn được bắt đầu hoặc phải đổi trạng thái theo policy. | Job cũ chạy sau khi quyền/nguồn dữ liệu đổi. |
| **Visibility timeout/ack deadline** | Thời gian consumer được độc quyền phân phối message theo broker semantics. | Redelivery trong khi worker cũ vẫn chạy. |
| **Execution attempt cap** | Giới hạn mỗi lần worker xử lý. | Worker treo chiếm slot. |
| **Lease/heartbeat** | Quyền sở hữu work item có hạn cần gia hạn. | Hai worker cùng tin mình là owner. |
| **Retention** | Message/event lưu được bao lâu trong broker/DLQ. | Không thể retry/đối soát hoặc giữ PII quá hạn. |
| **Retry backoff/max attempts** | Điều tiết message lỗi. | Retry storm/poison job vô hạn. |
| **Result TTL** | Thời hạn còn tải được file/output. | Link tồn tại quá nhu cầu và tăng exposure. |

### 15.1. Visibility timeout không ngăn double execution

Nếu worker A chạy 5 phút nhưng visibility timeout là 1 phút, broker có thể giao lại cho worker B trước khi A xong. Hai worker có thể cùng tạo file hoặc gọi provider. Cần:

- Reservation/lease có **fencing token hoặc version guard** khi cần.
- Consumer idempotency theo logical operation.
- Giới hạn thời gian thực thi và heartbeat phù hợp.
- Không dựa duy nhất vào “at most one active delivery” nếu nền tảng không bảo đảm.
- Reconcile external side effect trước retry nếu outcome không rõ.

### 15.2. Fencing token để chống worker cũ

Lease gia hạn và mutex trong memory chưa đủ khi worker mất mạng nhưng vẫn chạy. Một **fencing token tăng đơn điệu** có thể cho phép storage/ledger từ chối writer cũ, nếu **bên tiêu thụ thực sự kiểm tra token**. Chỉ tạo token trong coordinator rồi không enforce tại write destination là vô nghĩa.

### 15.3. Job quá hạn không được mặc định “giữ nguyên quyền cũ”

Worker phải kiểm tra TTL, approval, resource version và revoke policy trước side effect. Scheduled job hoặc DLQ replay không tự được miễn các giới hạn này. Nếu job đã bắt đầu call provider, expiry không chứng minh call chưa xảy ra.

## 16. External provider: timeout tạo ra trạng thái UNKNOWN_OUTCOME

Đây là một trong những phân biệt quan trọng nhất khi thiết kế timeout an toàn. Đối với một **lệnh có side effect bên ngoài** như hoàn tiền, chuyển khoản, gửi SMS hoặc tạo shipment, caller có thể không nhận được response dù provider đã thực hiện xong.

### 16.1. Ba đường thời gian

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant P as External provider
    participant R as Operation registry

    Note over W,R: Case A: failure before send
    W-xP: Connection could not be established
    W->>R: Record retryable failure if no send is established

    Note over W,R: Case B: sent but response lost
    W->>P: POST refund with operationId=op-42
    P->>P: Provider commits refund
    P--xW: Response lost or arrives after deadline
    W->>R: Mark UNKNOWN_OUTCOME
    W->>P: Query status/reconcile using op-42

    Note over W,R: Case C: verified final outcome
    P-->>W: Confirmed status/evidence
    W->>R: Settle operation idempotently
~~~

Lưu ý: đôi khi caller không thể chứng minh request **chưa rời khỏi network stack**, ngay cả khi thấy connection error. Vì vậy quyết định một failure là “chắc chắn chưa gửi” phải dựa trên **bằng chứng và semantics thực của thư viện/giao thức**, không suy luận chung rằng mọi connection error đều an toàn để gửi lệnh mới.

### 16.2. Hợp đồng xử lý unknown outcome

- **Mỗi logical operation có ID ổn định** qua mọi retry/worker.
- Provider API có thể hỗ trợ idempotency theo key và thời gian/phạm vi nhất định; phải đọc contract thực tế.
- Nếu không có bằng chứng provider chưa thực hiện, giữ **UNKNOWN_OUTCOME** và dùng API tra cứu/đối soát.
- Khi nhận webhook, kiểm tra chữ ký/provenance, account mapping, event ID, state và payment resource.
- Không tự giải phóng refund reservation hoặc tạo refund mới chỉ do timeout.
- Đặt **deadline cho reconciliation attempts** và quy trình escalation/alert nếu kéo dài; không giữ worker/DB lock vô hạn trong lúc chờ.
- Audit requester, executor, operation ID, attempt, trạng thái đã biết và nguồn evidence; không log secret.

### 16.3. Retry với idempotency vẫn cần giới hạn

Provider có thể có retention của idempotency key ngắn hơn thời gian job tồn tại. Nếu retry sau thời hạn đó, cùng key **không nhất thiết còn ngăn double effect**. Kiến trúc cần tính đến key retention, thời gian queue/DLQ và phương pháp tra cứu authoritative payment status.

## 17. Backpressure và load shedding khi deadline không còn thực tế

Một hàng đợi nội bộ quá dài khiến request mới phải chờ đến khi deadline đã qua. Tiếp tục nhận rồi giữ tất cả request sẽ làm **tail latency và memory pressure** tăng, gây cascading failure.

### 17.1. Backpressure

Backpressure là cơ chế **điều chỉnh tốc độ nhận/sản xuất** theo khả năng xử lý thực tế của downstream. Có thể gồm queue capacity limit, concurrency semaphore, admission control, producer quota hoặc tín hiệu overload phù hợp.

### 17.2. Load shedding

Load shedding là chủ động **từ chối một phần công việc** khi không có capacity hoặc deadline có thể đáp ứng, ưu tiên bảo vệ tính ổn định và các request quan trọng hơn theo policy.

~~~text
Ingress:
  - xác minh tối thiểu cần thiết và áp rate/size limits
  - kiểm tra admission quota, capacity và deadline còn lại
  - không có capacity: trả lỗi overload có kiểm soát
  - đủ capacity: xử lý theo thứ tự/quyền ưu tiên đã duyệt

Quan trọng:
  - không chuyển sang bỏ authorization để tiết kiệm latency
  - không xếp hạng quyền ưu tiên dựa trên cờ isPriority do client tự khai
  - không hứa 202 nếu job chưa được persist bền và có chủ quyền
~~~

### 17.3. Ưu tiên có thể tạo lỗ hổng công bằng

Nếu tenant A có quyền gửi request priority=critical tự khai, A có thể chiếm toàn capacity của B. Hệ thống cần **priority từ nguồn chính sách có thẩm quyền**, quota theo tenant, rate limit theo principal và giới hạn tổng thể.

### 17.4. Admission khác cancellation

Chặn request trước khi nhận thường rẻ hơn so với chấp nhận rồi cancel giữa chừng. Tuy nhiên không nên chặn các thao tác khôi phục/kiểm tra trạng thái cần thiết chỉ vì chính hệ thống đã quá tải bởi requests cũ; cần thiết kế **resource budget riêng cho control plane và recovery paths** khi phù hợp.

## 18. Bulkhead, circuit breaker và giới hạn đồng thời

Timeout chỉ quyết định **đợi bao lâu**; không quyết định **bao nhiêu request được phép cùng chờ**. Một hệ thống có timeout 1 giây nhưng nhận hàng trăm nghìn request đồng thời vẫn có thể cạn tài nguyên.

### 18.1. Bulkhead / concurrency limiter

**Bulkhead** tách năng lực xử lý theo workload, tenant, dependency hoặc class of service để một nhóm lỗi không nhấn chìm tất cả.

- Connection pools khác nhau cho read-heavy analytics và transactional requests.
- Concurrency caps riêng cho export và payment.
- Worker queue/concurrency theo tenant hoặc security domain.
- Limits cho key-signing/KMS operations.
- Reservations cho login, cancellation, status và reconciliation paths.

### 18.2. Circuit breaker

Circuit breaker có thể ngừng gọi tạm một dependency đang lỗi, sau đó **thăm dò phục hồi** trong trạng thái half-open theo policy. Nó giảm cascade nhưng cần:

- Threshold phản ánh lỗi và latency thực tế, không chỉ mọi HTTP 4xx.
- Thời gian open/half-open và probe concurrency có giới hạn.
- Không làm mất các lệnh đã được chấp nhận mà không có trạng thái.
- Không dùng fallback để bỏ identity, authorization, encryption hoặc audit bắt buộc.
- Không để caller tự reset breaker hoặc thay threshold bảo mật.

### 18.3. Ví dụ fallback đúng và sai

| Dependency | Fallback nguy hiểm | Fallback có thể an toàn theo điều kiện |
|---|---|---|
| **Authorization service** | Timeout ⇒ ALLOW. | Không protected side effect; trả lỗi/tạm chặn. |
| **KMS key signing** | Timeout ⇒ ký bằng key hard-coded. | Tạm ngừng thao tác đòi chữ ký; xử lý queue sau. |
| **Recommendation service** | Timeout ⇒ gọi thêm nhiều recommender vô hạn. | Hiển thị nội dung công khai mặc định đã duyệt. |
| **Fraud risk service** | Timeout ⇒ approve transfer không điều kiện. | Giữ thao tác rủi ro để review theo policy. |
| **Audit sink** | Lỗi ⇒ bỏ audit cho role admin. | Durable buffering/transactional outbox hoặc từ chối nếu bắt buộc. |
| **Private document storage** | Timeout ⇒ trả cached file không kiểm tra tenant. | Trả trạng thái chưa sẵn sàng; cache chỉ khi authorization được bảo vệ. |
| **Notification vendor** | Timeout ⇒ gửi trùng email/SMS không kiểm soát. | Stable message ID + status reconciliation/approved retry. |

### 18.4. Circuit breaker là theo boundary

Nếu mọi tenant dùng chung một breaker của payment provider, tenant A có thể gây lỗi thường xuyên và làm B chịu open state. Cần cân nhắc scope theo provider/account/region/operation và tránh tạo quá nhiều breaker làm tăng memory. **Lựa chọn scope là một quyết định fairness và blast radius.**

## 19. Deadline, trust boundaries và phân quyền

Một deadline được truyền qua các service là **metadata điều khiển tài nguyên**, không phải bằng chứng caller đáng tin.

### 19.1. Đường bypass thường gặp

- Gateway có timeout 2 giây nhưng backend có port trực tiếp không giới hạn.
- API quan trọng có deadline nhưng worker async không có job TTL.
- Public endpoint chặn query 30 giây, admin bulk endpoint gọi repository không statement timeout.
- GraphQL query có timeout nhưng nested resolver mở các request downstream không có cap.
- Retry logic dùng service account mạnh và gọi PEP bằng “system identity” khi user token đã hết hạn.
- Event message mang priority=admin và worker không xác minh nguồn.
- Một plugin có quyền fetch URL tùy ý với connect timeout dài và egress không giới hạn.

### 19.2. Defense in depth

Khi chọn giới hạn cần nhiều lớp **độc lập tương đối**:

1. **Ingress:** connection/request/size limits.
2. **Application:** deadline propagation và admission.
3. **Dependency:** client timeout và concurrency cap.
4. **Database:** statement/lock/transaction limits.
5. **Workload runtime:** CPU/memory/queue limits.
6. **Authorization:** actor, resource, tenant, permission; không fail-open.
7. **Observation/recovery:** metrics, retry budgets, reconciliation.

Không cần copy cùng một timeout ở mười chỗ: mỗi lớp giữ **loại tài nguyên và thời gian riêng**, phối hợp theo overall deadline.

### 19.3. Deadline client tự khai không thay authority

Bên nhận phải giới hạn ngân sách theo policy của chính mình và tách authorization khỏi urgency. User gắn header Deadline=2035-01-01 không được mở connection suốt nhiều năm; gắn Priority=emergency không được bỏ MFA/approval hoặc chiếm admin queue.

## 20. Multi-tenant availability: thời gian cũng là một tài nguyên chung

Một tenant có thể gửi query hợp lệ nhưng rất chậm, dẫn tới **noisy neighbor**. Nếu các tenant cùng dùng pool/kho khóa/queue, sự cố có thể lan dù request không có malicious payload.

### 20.1. Ma trận giới hạn theo tenant

| Thành phần | Có thể giới hạn | Nguồn tenant phải lấy từ |
|---|---|---|
| **API ingress** | Concurrent requests, rate, body size. | Verified session/token + tenant membership. |
| **Search/analytics** | Query time, scanned rows, CPU cost. | Resource ownership và authorized query context. |
| **DB pool** | Connection quota, statement/lock duration. | Server-side tenant/workload identity. |
| **Export jobs** | Pending count, max age, worker slots. | Approved job registry, không chỉ message tenantId. |
| **Object storage** | Upload duration, file size, TTL. | Job/resource scope và storage IAM. |
| **External provider** | Rate/parallel calls, retry budget. | Merchant/account mapping đáng tin. |
| **KMS/policy service** | Request quotas và protected capacity. | Workload principal và operation class. |

### 20.2. Tách service account theo quyền

Quota không thay least privilege. Nếu worker đã có credential DB admin, một lỗi query dài vẫn có thể làm lộ hoặc sửa dữ liệu rộng. Khi có thể, tách workers theo domain/tenant class, DB roles, connection pools, network, KMS grants và execution limits.

### 20.3. Fair queueing và starvation

Nếu luôn ưu tiên một loại request, loại còn lại có thể không bao giờ chạy. Cần cân nhắc fair queueing, weighted scheduling, admission caps và priority có thẩm quyền. Với một tenant được hưởng quota riêng, bảo đảm priority không thể bị **client tự thổi phồng**.

## 21. Streaming, WebSocket, upload và các tác vụ dài

Không phải kết nối dài nào cũng là lỗi. Một WebSocket hàng giờ hoặc một upload lớn có thể là yêu cầu hợp lệ; nhưng chúng cần **lease, inactivity, heartbeat, quota và policy renewal**, không chỉ một request deadline ngắn.

### 21.1. Phân biệt thời lượng phiên với thời lượng operation

- **WebSocket session lifetime:** có thể dài nhưng phải xác thực connection, quota, idle/heartbeat và reauthorize subscription khi cần.
- **Message processing deadline:** mỗi message hoặc command có time budget riêng.
- **Upload duration:** tổng thời gian/hạn tốc độ phù hợp và giới hạn byte.
- **Download stream:** có thể cần inactivity timeout và total transfer policy.
- **Long-running export:** job deadline, progress lease, checkpoint, output TTL.
- **Batch/ML training:** compute quota, cancellation checkpoint và giới hạn mục đích/dữ liệu.

### 21.2. Slow client attack

Một client gửi header hoặc body rất chậm có thể chiếm socket mà không vượt kích thước. Ingress nên có header/body timeouts, byte/rate caps và connection limits phù hợp threat model. **Read inactivity timeout đơn lẻ có thể không đủ** nếu client gửi nhỏ giọt để luôn reset timer.

### 21.3. Heartbeat không chứng minh tiến độ thật

Một worker có thể gửi heartbeat đều nhưng không thực hiện bước hữu ích, hoặc một WebSocket có ping/pong nhưng subscription đã mất quyền. Cần phân biệt **liveness của process, progress của job và authorization freshness**.

### 21.4. Reconnect không được làm mới quyền tự động

Một stream hoặc consumer reconnect sau timeout phải xác thực lại theo hợp đồng, không lấy cached allow vô hạn. Khi token hết hạn hoặc membership bị thu hồi, cần policy rõ cho session đang sống, subscription và việc phát các event nhạy cảm.

## 22. Observability: đo timeout, deadline và tài nguyên

Không có số liệu, timeout rất dễ trở thành “cấu hình đoán mò”. Cần log/metric/trace hữu ích nhưng không lộ dữ liệu nhạy cảm.

### 22.1. Các tín hiệu quan trọng

| Tín hiệu | Ý nghĩa | Gợi ý phân tích |
|---|---|---|
| **Request latency p50/p95/p99** | Người dùng chờ bao lâu. | Theo route/operation/region và tải. |
| **Deadline exceeded rate** | Bao nhiêu operation quá thời hạn. | So SLO và dependency. |
| **Timeout phase attribution** | Connect, pool, DNS, TLS, first-byte, DB, provider? | Tìm lớp gây chậm. |
| **Queue wait age** | Job chờ trước khi bắt đầu. | Capacity, scheduling, expiry. |
| **Worker execution age** | Job chạy bao lâu. | Stalled job, progress và lease. |
| **Retries per logical operation** | Số attempt trung bình/tail. | Retry amplification và budget. |
| **Cancellation propagation** | Downstream có thực sự dừng việc? | Lãng phí tài nguyên sau khi client bỏ đi. |
| **Pool saturation/lock waits** | Độ nghẽn database/HTTP. | Bulkhead và query design. |
| **Circuit breaker state** | Số lần open/half-open và dependency. | Sai threshold hay provider unhealthy. |
| **Load shed/reject rate** | Bao nhiêu request bị từ chối do capacity. | Fairness và SLO theo tenant. |
| **UNKNOWN_OUTCOME backlog** | Operation cần đối soát. | Rủi ro integrity khi timeout. |
| **Policy timeout/DENY counts** | Availability của authz và phản ứng. | Không fail-open; giám sát retry. |

### 22.2. Phân loại error nhất quán

Có thể dùng taxonomy như CLIENT_CANCELLED, DEADLINE_EXCEEDED, POOL_TIMEOUT, DB_STATEMENT_TIMEOUT, PROVIDER_UNKNOWN_OUTCOME, OVERLOADED, POLICY_UNAVAILABLE, BROKER_LEASE_LOST. Tránh gom tất cả thành “network error” khiến việc điều chỉnh thiếu dữ liệu.

### 22.3. Cardinality và dữ liệu nhạy cảm

Không dùng raw userId, token, email, report title hoặc full URL làm metric label. Với tracing, correlation ID/jobId có scope và retention, có thể liên kết đến audit được bảo vệ. Không log full request body khi timeout để “debug nhanh”, đặc biệt ở identity/payment workflows.

### 22.4. Alert theo hậu quả, không chỉ lỗi HTTP

Một dịch vụ có timeout rate thấp nhưng UNKNOWN_OUTCOME backlog cao vẫn có nguy cơ integrity. Cần alert khi **nợ đối soát**, duplicate side-effect conflicts, stale jobs, queue-age vượt SLA và retry storm, không chỉ CPU/latency.

## 23. Case study A: SaaS xuất báo cáo nhiều tenant

Giả sử SaaS có tenant A/B. User A được xem báo cáo A-17 nhưng không được xem B-93. Browser gọi API qua gateway, API kiểm tra membership/policy rồi lưu job, worker đọc DB và ghi private output. Download broker cấp file theo quyền của người tải.

### 23.1. Thiết kế ban đầu và hậu quả

~~~mermaid
flowchart LR
    U["User A"]
    GW["Gateway timeout 30s"]
    API["Report API unlimited downstream calls"]
    POL["Policy service"]
    DB[("Shared DB pool")]
    Q["Queue: no TTL"]
    W["Worker: long DB query"]
    OUT[("Private output")]
    U --> GW --> API
    API --> POL
    API --> DB
    API --> Q --> W
    W --> DB
    W --> OUT
~~~

Vấn đề:

- Gateway chỉ đóng socket, backend có thể tiếp tục chạy.
- Policy chậm dẫn đến đề xuất bỏ qua authorization.
- API không có admission/quota; tenant A có thể enqueue hàng nghìn jobs.
- DB connection giữ lâu, tenant B không có capacity.
- Job chờ nhiều giờ, membership/owner đã đổi khi worker chạy.
- Worker không giới hạn execution và không kiểm tra job TTL.
- Broker redelivery khi visibility timeout ngắn hơn task khiến hai worker cùng export.
- Object file được ghi trước khi check state đã CANCELLED.
- Download URL sống lâu dù user đã mất quyền.

### 23.2. Kiến trúc được bảo vệ

~~~mermaid
flowchart TD
    U["Authenticated user A/B"]
    subgraph ING["Edge and request budget"]
      G["Gateway: TLS, size/rate, request deadline"]
      API["Report API: verified principal + PEP + admission"]
      POL["Policy service: bounded wait, fail secure"]
    end
    subgraph ASYNC["Durable async contract"]
      REG[("Approved jobs + TTL + version + outbox")]
      Q["Broker ACL + retry and age limits"]
      W["Export worker with bounded attempt and lease"]
    end
    subgraph DATA["Tenant-scoped data and output"]
      DB[("Scoped DB role + query/lock timeout")]
      OBJ[("Private output / staging and finalization")]
      DL["Download broker: current authz + URL TTL"]
    end
    AUD[("Protected audit + metrics")]
    U --> G --> API
    API --> POL
    API --> REG
    REG --> Q --> W
    W --> REG
    W --> POL
    W --> DB
    W --> OBJ
    U --> DL
    DL --> POL
    DL --> OBJ
    API --> AUD
    W --> AUD
    DL --> AUD
~~~

### 23.3. Hai deadline độc lập

| Operation | Contract minh họa | Hành vi khi quá hạn |
|---|---|---|
| **POST /reports/{id}/exports** | HTTP request budget 2 giây để authorize và persist. | Không tạo job nếu chưa đủ authority/transaction; có outcome rõ. |
| **Export job** | Job TTL 15 phút; per-attempt cap theo workload. | Không bắt đầu job hết hạn; job đang chạy cancel/reconcile theo state. |
| **DB query** | Statement/pool cap trong execution budget. | Hủy query khi hỗ trợ, không mở khóa tenant khác. |
| **Storage upload** | Staging file, per-call cap và finalize guard. | Cleanup/retry theo trạng thái; không publish incomplete output. |
| **GET /exports/{jobId}** | Request budget nhỏ cho status. | Trả trạng thái authoritative; không cần đợi worker. |
| **Download link** | TTL/scope hẹp, object-level authz. | Từ chối sau expiry theo capability policy. |

Các con số trên **đều minh họa**, cần đo SLO thực tế. HTTP request hoàn tất nhanh không chứng minh export job đã chạy; status API phải phân biệt QUEUED, RUNNING, COMPLETED, CANCELLED, FAILED và NEEDS_ATTENTION.

### 23.4. Invariants cần giữ

- User A không tạo/xem/download export của B dù deadline đã hết hoặc PDP lỗi.
- Job có đúng requester, tenant, resource, allowed fields, TTL và state.
- Job hết hạn không tạo output nhạy cảm mới ngoài chính sách.
- Không giữ DB connection/worker vô hạn cho một tenant.
- Hai worker nhận cùng job không tạo output sai ownership hoặc double side effect.
- Download broker recheck quyền theo policy, không tin URL/resourceId tự khai.
- Mọi thao tác cần audit đều giữ actor, executor, outcome, kể cả khi timeout.
- Overload của tenant A không tự loại bỏ SLO của B nếu kiến trúc đã đặt isolation.

## 24. Case study B: payment refund và timeout của provider

Một tenant yêu cầu hoàn tiền cho payment đã được capture; request cần một manager khác phê duyệt nếu vượt ngưỡng. Payment workflow reserve ngân sách, worker gọi provider và xử lý webhook.

### 24.1. Luồng có time budget và state

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: Verified approval
    APPROVED --> RESERVED: Atomic budget reservation
    RESERVED --> SENDING: Worker lease and operation ID
    SENDING --> CONFIRMED: Provider result verified
    SENDING --> UNKNOWN: Deadline/connection loss after possible send
    UNKNOWN --> CONFIRMED: Reconciliation confirms success
    UNKNOWN --> FAILED: Reconciliation confirms no effect
    RESERVED --> CANCELLED: No external send; safe release
    CONFIRMED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
~~~

Một deadline 3 giây cho provider **không làm refund được coi là FAILED sau 3 giây**. Khi không biết call đã được xử lý hay chưa, trạng thái UNKNOWN phải được giữ tới khi có evidence hoặc qua quy trình điều tra đã được duyệt.

### 24.2. Mã minh họa cho operation idempotent

~~~typescript
type RefundJob = Readonly<{
  jobId: string;
  operationId: string;
  paymentId: string;
  tenantId: string;
  amountMinor: bigint;
  currency: string;
  approvalRef: string;
}>;

async function processRefund(job: RefundJob, parentSignal: AbortSignal) {
  const authority = await refundLedger.loadAndVerifyApprovedOperation(job);
  if (!authority.allowed) return { state: "DENIED" };

  const reserved = await refundLedger.reserveOnceWithVersionGuard(authority);
  if (reserved.kind === "ALREADY_COMPLETE") return reserved.outcome;
  if (reserved.kind !== "RESERVED") return { state: "RETRY_LATER" };

  try {
    const response = await provider.refund({
      paymentRef: reserved.paymentRef,
      amountMinor: reserved.amountMinor,
      currency: reserved.currency,
      idempotencyKey: reserved.operationId,
      signal: parentSignal
    });
    return await refundLedger.applyVerifiedProviderOutcome(reserved, response);
  } catch (error) {
    if (mightHaveReachedProvider(error)) {
      await refundLedger.markUnknownOutcome(reserved.operationId);
      return { state: "UNKNOWN_OUTCOME" };
    }
    // Với lỗi chắc chắn chưa gửi, xử lý retry/release theo policy
    // có bằng chứng; không mặc định mọi network error là no-effect.
    return refundLedger.recordPreSendFailure(reserved, error);
  }
}
~~~

**Mã giả có giới hạn:** hàm mightHaveReachedProvider phải được định nghĩa dựa trên SDK và bằng chứng thực, không suy đoán “timeout là no-effect”. Cần kiểm soát race giữa cancel và provider completion, transaction/ledger unique constraints, auditing, webhook/reconciliation, safe retries và cách thanh toán phản hồi khi idempotency key hết retention.

### 24.3. Phân biệt deadline API với deadline nghiệp vụ

Refund API có thể trả 202 cùng operationId sau khi persist approved operation; provider attempt có timeout riêng; reconciliation có lịch và escalation phù hợp. **Không giữ database transaction hoặc user HTTP request chờ provider bằng mọi giá**.

## 25. Các tình huống lỗi phân tán cần phân tích trước

| Trường hợp | Điều caller nhìn thấy | Điều có thể đã xảy ra | Phản ứng an toàn |
|---|---|---|---|
| DNS lookup vượt timeout. | Không nhận connection. | Chưa có application request đến đích theo kênh đó; kiểm tra thư viện/caching. | Retry có giới hạn nếu operation phù hợp. |
| Connect timeout. | Không connect được. | Tùy trạng thái connection/SDK; chưa chắc biết mọi retry-safe semantics. | Không phát logical operation mới khi không chắc. |
| TLS handshake thất bại. | Authentication/transport error. | Không có authenticated application channel. | Không tắt cert verification, không fallback plaintext. |
| API server xử lý chậm hơn client deadline. | Caller timeout. | Server có thể tiếp tục làm việc và commit. | Cancellation + operation ID/status query. |
| DB call timeout sau COMMIT. | Client không biết transaction. | Commit có thể đã thành công. | Query authoritative state bằng operation ID. |
| Broker publish timeout sau ack bị mất. | Producer nghĩ publish thất bại. | Event có thể đã được nhận. | Outbox/event ID + consumer dedupe. |
| Visibility timeout hết. | Worker khác nhận delivery. | Worker cũ có thể đang chạy. | Lease/fencing + idempotent state guards. |
| Provider refund timeout. | Không có response. | Tiền có thể đã được hoàn. | UNKNOWN_OUTCOME và reconciliation. |
| PDP authorization timeout. | Không có ALLOW. | Không chứng minh caller được phép. | Chặn protected action, không fail-open. |
| KMS timeout. | Không thể dùng key theo yêu cầu. | Không có chữ ký/decryption hợp lệ được trả. | Không chuyển sang untrusted key/plaintext. |
| Retry storm sau hồi phục. | Nhiều request cùng quay lại. | Provider vừa phục hồi lại quá tải. | Backoff+jitter+retry budget+admission. |
| Client hủy upload. | Connection đóng. | Temporary parts/object có thể còn. | Cleanup/quota/finalize state guard. |
| Stale cache sau revoke. | Dữ liệu cũ có thể được trả nhanh. | Authorization đã thay đổi. | Recheck/TTL/invalidate theo policy. |
| Multi-tenant pool bão hòa. | Tenant B cũng timeout. | Tenant A có thể chiếm workers/DB. | Bulkhead, per-tenant quota và isolation. |

### 25.1. Mẫu record cho một quyết định timeout

~~~text
Operation:
  report.export / tenant A / job 184
Caller:
  verified user A, report export scope
Deadline:
  HTTP 2s to accept job; async job 15min TTL
Downstream:
  policy 200ms local cap; DB acquire 100ms;
  worker attempts capped within remaining job budget
Failure:
  PDP UNKNOWN -> no approved job
  DB timeout with uncertain commit -> lookup by operation ID
  worker lease expiry -> guarded takeover, no duplicate output
Audit:
  requester, executor, job, phase, time budget remaining, outcome
No silent fallback:
  no admin principal, no raw data, no unlimited retry
~~~

## 26. Ma trận kiểm thử timeout và deadline

Các kịch bản sau chỉ thực hiện trên hệ thống hoặc fixture được phép. Dùng tenant/credential, provider sandbox và dữ liệu giả. Kiểm thử đầy đủ phải quan sát **side effect, resource utilization và audit**, không chỉ HTTP status.

| ID | Boundary / tình huống | Tiêu chí đạt |
|---|---|---|
| **TD-01** | HTTP request hợp lệ hoàn thành trước deadline. | Good path trả kết quả đúng, không cancel giả. |
| **TD-02** | Client gửi budget âm, NaN hoặc ký tự bất hợp lệ. | Normalize/reject theo contract, không mở quyền vô hạn. |
| **TD-03** | Client đòi timeout rất lớn. | Server clamp theo maximum đã cấu hình. |
| **TD-04** | Deadline đã hết trước khi bắt đầu downstream. | Không tạo công việc vô ích/side effect ngoài policy. |
| **TD-05** | API A gọi B và B gọi C. | Remaining budget giảm, không reset tại mỗi hop. |
| **TD-06** | Clock wall-time bị nhảy khi đang đo elapsed. | Duration logic không lệch do wall clock khi dùng monotonic. |
| **TD-07** | Hai host bị lệch wall-clock. | Deadline propagation xử lý skew/cap an toàn. |
| **TD-08** | DNS resolution treo. | Có timeout/overall cap thực sự, không giữ request vô hạn. |
| **TD-09** | TCP connect chậm. | Connect timeout được enforce; không leak sockets. |
| **TD-10** | TLS handshake chậm hoặc cert sai. | Timeout/verification chặn, không bỏ TLS auth để tiếp tục. |
| **TD-11** | HTTP response gửi từng byte dưới inactivity cap. | Total deadline/stream policy vẫn hạn chế resource. |
| **TD-12** | Body upload quá chậm hoặc quá lớn. | Ingress giới hạn theo policy, không giữ connection vô hạn. |
| **TD-13** | Gateway timeout nhưng backend vẫn còn job I/O. | Propagation/cancellation giảm công việc vô ích theo contract. |
| **TD-14** | Client abort sau DB write. | Không tự kết luận rollback; có trạng thái authoritative. |
| **TD-15** | Policy service timeout tại create job. | Không tạo approved job, không fail-open. |
| **TD-16** | KMS timeout khi cần ký lệnh. | Không hard-coded fallback key, không ký trái policy. |
| **TD-17** | DB pool đã bão hòa. | Pool acquire timeout/queue cap bảo vệ capacity. |
| **TD-18** | DB statement chạy quá thời gian. | Cơ chế server/client phù hợp dừng/giới hạn query. |
| **TD-19** | Transaction giữ lock lâu. | Lock/transaction timeout và rollback semantics đúng. |
| **TD-20** | DB COMMIT thành công nhưng response thất lạc. | Retry/lookup không tạo state trùng. |
| **TD-21** | Hai tenant tranh cùng DB pool. | Tenant khác được bảo vệ theo isolation/quota đã đặt. |
| **TD-22** | Request analytics quá nặng nhưng token hợp lệ. | Query complexity/concurrency vẫn bị giới hạn. |
| **TD-23** | Client retry một lệnh write sau timeout. | Cùng operation ID, không tạo duplicate logical effect. |
| **TD-24** | SDK và API cùng retry nhiều lần. | Retry budget/max attempts giới hạn amplification. |
| **TD-25** | Backoff cộng với attempts vượt deadline. | Không retry khi remaining budget không đủ. |
| **TD-26** | Nhiều clients retry đồng loạt. | Jitter/admission giảm synchronized storm. |
| **TD-27** | Hedged request cho side-effect API. | Không thực hiện trùng khi operation không hỗ trợ. |
| **TD-28** | Circuit breaker mở cho authz. | Không cho phép request nhạy cảm bypass PDP. |
| **TD-29** | Provider mở half-open. | Probe concurrency/scope đúng policy. |
| **TD-30** | Queue message quá tuổi/job hết TTL. | Worker không chạy protected side effect trái hạn. |
| **TD-31** | Visibility timeout hết khi worker A còn chạy. | Worker B không tạo duplicate output/effect. |
| **TD-32** | Worker cũ giữ lease đã hết và cố ghi. | Fencing/version guard ở storage từ chối stale writer. |
| **TD-33** | Worker gửi heartbeat nhưng job không tiến. | Progress/stall detection phát hiện theo chính sách. |
| **TD-34** | DLQ replay job đã revoke. | Không tự gia hạn/khôi phục quyền. |
| **TD-35** | Cancellation đến giữa lúc chuẩn bị finalize file. | State/version guard không publish partial/unauthorized output. |
| **TD-36** | Client abort nhưng provider đã xử lý lệnh. | Outcome được đối soát, không báo chắc chắn “không xảy ra”. |
| **TD-37** | Provider refund timeout sau commit. | UNKNOWN_OUTCOME, không double refund. |
| **TD-38** | Retry đến sau provider idempotency TTL. | Không tin key cũ vẫn bảo vệ mãi; reconcile. |
| **TD-39** | Webhook đến trễ hoặc out-of-order. | Event provenance/state/version checks bảo vệ ledger. |
| **TD-40** | Không đủ thời gian để trả full export. | Có async contract 202 sau authz/persist đúng. |
| **TD-41** | Caller ít quyền yêu cầu priority=critical. | Không vượt policy/tenant quotas. |
| **TD-42** | Load shedding từ chối một số requests. | Không bypass bảo mật; recover path vẫn đúng thiết kế. |
| **TD-43** | WebSocket đăng nhập cũ và quyền bị thu hồi. | Reauthorization/subscription policy được áp dụng. |
| **TD-44** | Streaming download bị giữ vô hạn bằng slow client. | Inactivity/overall/size/rate policy giảm exhaust. |
| **TD-45** | Export job tenant A làm nghẽn B. | Fair scheduling/bulkhead đạt mục tiêu đo được. |
| **TD-46** | Server config timeout=0. | Semantics được xác minh, không vô tình vô hạn. |
| **TD-47** | Admin endpoint hoặc direct backend path thiếu timeout. | Bypass inventory/test phát hiện và giới hạn. |
| **TD-48** | Client hủy nhưng raw payload đã vào log. | Sanitization/retention policy vẫn chặn data leak. |
| **TD-49** | Error metrics theo route chứa user token/email. | Telemetry không lộ secret/PII trong label/trace. |
| **TD-50** | Audit sink chậm/lỗi trong sensitive operation. | Không mất bằng chứng bắt buộc theo policy. |
| **TD-51** | User A yêu cầu report tenant B khi PDP chậm. | Không cấp report/job dù là lúc overload. |
| **TD-52** | Payment good path trong deadline với provider mock. | Commit đúng một logical operation và audit chính xác. |
| **TD-53** | Reconciliation backlog do timeout kéo dài. | Monitoring/escalation phát hiện, không giữ resources vô hạn. |
| **TD-54** | API trả 504 nhưng downstream tạo provider effect. | Test nhìn side effect thật, không kết luận fail chỉ từ status. |
| **TD-55** | Endpoint đã fail-open khi policy timeout ở bản build test. | Negative test phát hiện thiếu authorization. |
| **TD-56** | Recovery sau network partition. | Backlog/attempts/leases hội tụ, không double-effect hay retry storm. |

### 26.1. Test đạt phải bao gồm bằng chứng thực

Với mỗi tình huống, quan sát khi phù hợp:

1. Response/exception và deadline metadata.
2. Thời gian thực đến giai đoạn bị giới hạn.
3. Connection pool, threads, workers, memory và queue depth.
4. Database authoritative state và transaction outcomes.
5. Event/outbox, broker redelivery và DLQ.
6. External provider mock calls, operation IDs và final side effects.
7. Output objects, download links và tenant ownership.
8. Audit actor, executor, decision, timeout phase và outcome.

Một test chỉ thấy 504 nhưng không kiểm tra job/DB/provider có thể **PASS giả**.

## 27. Ví dụ test deadline và cancellation

### 27.1. Deadline không reset theo service hop

~~~typescript
test("downstream chỉ nhận remaining budget đã giảm", async () => {
  const budget = testBudgetFactory.startWithMs(1000);

  await fakeClock.advanceMonotonicBy(420);
  const bBudget = budget.remainingForStep({ maxMs: 800, reserveMs: 80 });

  expect(bBudget).toBeLessThanOrEqual(500);
  expect(bBudget).toBeGreaterThanOrEqual(0);

  // Service B không được nhận một deadline mới trọn 1000 ms.
  await serviceBHarness.assertReceivedBudgetAtMost(bBudget);
});
~~~

Đây là pseudocode. Trong production, cần kiểm thử thực tế adapter gRPC/HTTP và clock semantics; fake clock chỉ có ý nghĩa khi các thành phần thật sử dụng timing abstraction được kiểm soát.

### 27.2. Timeout authorization không sinh job

~~~typescript
test("PDP timeout không tạo approved export", async () => {
  policyHarness.respondAfterMs(10_000);
  const user = fixtures.userTenantA;
  const report = fixtures.reportTenantA;

  const result = await reportApi.requestExport({
    principal: user,
    reportId: report.id,
    deadlineMs: 300
  });

  expect(["POLICY_UNAVAILABLE", "DEADLINE_EXCEEDED"])
    .toContain(result.code);
  expect(await jobRegistry.existsApprovedJobFor(user, report)).toBe(false);
  expect(await outbox.hasExportEventFor(user, report)).toBe(false);
  expect(await outputStore.hasUnauthorizedOutput()).toBe(false);
});
~~~

Một hệ thống có policy decision hợp lệ đã cache có thể có semantics khác theo ADR; test phải tuân theo **freshness và invalidation policy được phê duyệt**, không mặc định cached ALLOW luôn sai hoặc luôn đúng.

### 27.3. Timeout provider không nhân đôi refund

~~~typescript
test("provider success nhưng response mất vẫn không double refund", async () => {
  const op = fixtures.approvedRefundOperation();
  providerHarness.commitThenDropResponse(op.operationId);

  await workerHarness.deliverRefund(op.jobId);
  expect(await refundLedger.state(op.operationId))
    .toBe("UNKNOWN_OUTCOME");

  await workerHarness.redeliverRefund(op.jobId);
  await reconciliationHarness.runFor(op.operationId);

  expect(await providerHarness.logicalRefundCount(op.operationId)).toBe(1);
  expect(await refundLedger.state(op.operationId)).toBe("SETTLED");
  expect(await audit.hasMissingOutcomeEvidence(op.operationId)).toBe(false);
});
~~~

Test này cần provider mock có **state commit và lookup thực**, không chỉ đếm số lần hàm HTTP được gọi. Khi provider thật không hỗ trợ idempotency đáng tin, hệ thống phải có cơ chế khác hoặc chấp nhận và quản trị residual risk.

### 27.4. Concurrency và lease fencing

Tạo hai workers: A reserve lease token 7 và tạm ngừng; lease hết hạn, B nhận token 8 và ghi kết quả hợp lệ; sau đó A tỉnh lại và thử finalize. Storage/ledger phải từ chối stale token 7. Test phải xác minh cả **B đã thành công và A không overwrite**, tránh PASS giả vì cả hai bị chặn.

## 28. Quy trình thiết kế deadline từ kiến trúc đến triển khai

1. **Chọn user journey hoặc workflow:** login, export, payment, search, upload.
2. **Xác định protected assets và side effects:** PII, quyền, tiền, job, file, capacity.
3. **Đặt SLO và deadline hợp đồng:** bao lâu là hữu ích cho user, đâu là async job.
4. **Vẽ DFD:** edge, service hops, database, broker, provider và control plane.
5. **Inventory timeouts:** DNS, connect, TLS, pool, read, total, statement, transaction, job/lease, TTL.
6. **Ghi actor và trust:** user, gateway, workload, tenant, partner; nguồn deadline metadata.
7. **Phân bổ budget:** remaining time, local caps, response reserve, clock skew và overload.
8. **Đặt admission/quota:** giới hạn số request/job concurrent và capacity theo tenant.
9. **Thiết kế cancellation:** nơi có thể ngừng và nơi phải kiểm tra state/side effects.
10. **Chọn retry policy:** max attempts, backoff+jitter, retry budget và deadline còn lại.
11. **Xác định idempotency:** operation ID, provider contract, ledger, outbox và reconciliation.
12. **Thiết kế fail secure:** PDP/KMS/DB/provenance/identity timeout không mở quyền.
13. **Bảo vệ đường phụ:** websocket, admin, GraphQL, batch, migration, DLQ, scheduled.
14. **Test fault/concurrency:** slow dependencies, partition, clock issue, duplicate, stale lease, unknown outcome.
15. **Đo production:** SLO, tail latency, timeout phases, queue age, saturation, unknown outcomes.
16. **Viết ADR/runbook:** owner, thresholds, residual risks, rollout, feature flags và điều kiện review.

### 28.1. Tài liệu cần có trước khi review

Một bảng per-operation như sau giúp buổi review không chìm vào danh sách cấu hình:

~~~text
Operation:       POST /exports
User SLO:        accept/reject within 2s (illustrative)
Overall budget:  bounded at authenticated ingress
Dependencies:    IdP/session, PDP, job registry, DB/outbox
Critical side effects: approved job creation, event publish
Authz policy:    no protected job on DENY/INDETERMINATE
Retry semantics: same operation key, no duplicate job
Async handoff:   durable job with TTL and scoped executor
Metrics:         deadline exceeded, pool wait, job age
Incident mode:   shed unneeded traffic; keep security controls
Owner:           Reports domain + Platform SRE
~~~

## 29. Checklist secure design review cho timeout và deadline

- [ ] Request/job nào có deadline end-to-end được mô tả rõ và do server thực thi?
- [ ] Phân biệt connect, TLS, pool, read inactivity, total, DB, lock, lease, TTL?
- [ ] Client-supplied budget được kiểm tra kiểu, giới hạn max và nguồn đáng tin?
- [ ] Các service truyền **remaining budget**, không vô tình reset mỗi hop?
- [ ] Clock monotonic được dùng cho đo elapsed và clock skew được xử lý khi truyền deadline?
- [ ] Deadline local không vượt time budget còn lại sau reserve?
- [ ] Cancellation được truyền và hiểu là tín hiệu, không phải bằng chứng side effect rollback?
- [ ] DB pool, statement, transaction và lock waits được giới hạn?
- [ ] Network calls không giữ transaction/lock quá lâu nếu có giải pháp an toàn khác?
- [ ] Có quota, concurrency caps, bulkhead, rate limit và load shedding theo workload/tenant?
- [ ] Retry có max attempts, budget, backoff+jitter và tránh nhiều tầng cùng retry?
- [ ] Side-effect operations có idempotency và UNKNOWN_OUTCOME/reconciliation?
- [ ] Queue visibility/lease/job TTL được thiết kế với fencing/state guard?
- [ ] Scheduled/replayed jobs có expiry, authorization freshness và recipient check?
- [ ] WebSocket/upload/stream có idle/size/overall policy phù hợp?
- [ ] Circuit breaker fallback không bỏ authn/authz/crypto/audit bắt buộc?
- [ ] Không có đường admin/batch/GraphQL/direct backend bypass timeout/quota/PEP?
- [ ] Dữ liệu trong trace/log/error không chứa token/PII khi timeout?
- [ ] Có đo SLO, timeout phase, saturation, retry amplification và queue age?
- [ ] Có alert/backlog cho reconciliation và audit khi provider timeout?
- [ ] Đã test failures, concurrency, slow-client, clock skew, revoked access, good paths?
- [ ] Có owner, config policy, rollout/rollback và ADR về residual risks?

## 30. Mẫu ADR: Time budgets cho SaaS export và payment

~~~text
Tiêu đề:
  Timeout và deadline end-to-end cho báo cáo SaaS và payment workflows

Bối cảnh:
  CDN/gateway -> API -> policy/DB/broker/worker -> storage/provider.
  Các hop hiện có cấu hình timeout không thống nhất;
  queue backlog và retry có thể lan lỗi giữa tenant.

Threat model:
  Slow client, expensive query, dependency latency, network partition,
  retries/redelivery, clock skew, shared pool exhaustion,
  tenant noisy neighbor, provider commits without response.

Tài sản:
  SLO user, worker/DB/pool capacity, tenant isolation,
  report PII/permissions, refund money, audit và approved job state.

Quyết định:
  - Ingress xác thực deadline request, clamp theo route/server max.
  - Sử dụng monotonic elapsed budget local và propagation phù hợp.
  - Mỗi hop áp min(remaining-reserve, local limit).
  - DB có acquire/statement/lock/transaction caps riêng.
  - Queue job có TTL/lease/retry policy và state guards.
  - Các request dài chuyển sang async sau authz + durable persist.
  - Retry chỉ cho operation thích hợp và trong retry/time budget.
  - Bulkheads/quota giữ isolation theo tenant/workload.
  - Circuit breaker/load shedding không bypass PEP.

Trust boundaries:
  B1 client -> ingress: untrusted timeout, user/session.
  B2 API -> PDP: bounded authz, fail secure.
  B3 API -> DB: transaction/lock/connection resource caps.
  B4 API -> outbox/broker: identity, job TTL, producer ACL.
  B5 broker -> worker: lease, type/state, idempotency.
  B6 worker -> provider: stable operation ID, unknown outcome.
  B7 worker -> output: staging/finalize, tenant ownership.
  B8 operator -> config/ACL: privileged timeout/quota changes.

Security invariants:
  - Deadline exceeded không làm xuất dữ liệu cross-tenant.
  - Không tạo protected job khi thiếu authorization ALLOW.
  - Không coi timeout là bằng chứng external no-effect.
  - Không tạo duplicate logical refund/job qua retry.
  - Không giữ resource dùng chung vô hạn theo user request.
  - Không nhận priority/timeout vượt policy do caller tự khai.
  - Audit actor/executor/operation/outcome ngay cả khi timeout.

Failure semantics:
  PDP unavailable -> deny/error, no protected side effect.
  DB uncertain commit -> authoritative lookup by operation ID.
  Provider timeout -> UNKNOWN_OUTCOME + reconciliation.
  Queue lease lost -> fencing/version guard, no stale write.
  Circuit breaker open -> policy-safe fallback or reject.
  Overload -> rate limit/admission/controlled load shed.

Budget values:
  Đo từ SLO + p95/p99/tracing trước rollout;
  route/dependency-specific caps với response reserve.
  Không copy con số minh họa sang production.

Evidence:
  TD-01..TD-56 được chọn theo đường thực tế.
  Slow client, network partition, retry/clock/fault injection,
  worker lease, DB saturation, cross-tenant and good-path tests.
  Đo side effects/provider outcomes, not only HTTP status.

Tradeoffs:
  Timeouts quá ngắn tăng false failures/retries.
  Timeouts quá dài tăng resource exhaustion và blast radius.
  Extra budgets, outbox, idempotency và observability tăng complexity;
  đổi lại cải thiện containment và phục hồi an toàn.

Residual risks:
  Provider không hỗ trợ idempotency cần thiết,
  clocks/config lệch, long-running streams hợp lệ,
  endpoint compromise, shared infrastructure saturation.
  Có reconciliation/runbook và định kỳ review.

Owner:
  API/Reports/Payment domain, Security, SRE/Platform và DB owner.
  Re-review khi thêm provider, route, SDK, tenant class,
  queue consumer, region, workload limits hoặc đổi SLO.
~~~

## 31. Các hiểu lầm thường gặp

**“Timeout và deadline là một.”** Timeout thường là khoảng giới hạn cho một bước, deadline là mốc giới hạn cho operation. Nhiều local timeouts không tự tạo overall deadline.

**“Timeout 1 giây nghĩa là server dừng toàn bộ việc sau 1 giây.”** Caller có thể thôi chờ, còn server/provider tiếp tục chạy hoặc đã commit.

**“Đã đặt gateway timeout thì backend không thể treo.”** Gateway đóng kết nối không bảo đảm backend đã nhận/cưỡng chế cancellation.

**“Read timeout 2 giây giới hạn total response trong 2 giây.”** Read inactivity timeout có thể được reset mỗi khi có byte mới, tùy API thư viện.

**“Mỗi service 2 giây là end-to-end 2 giây.”** Các hop, retry và queueing cộng dồn; cần remaining budget propagation.

**“Có deadline thì không cần giới hạn concurrency.”** Hàng nghìn request chờ 1 giây vẫn có thể làm cạn pool và memory.

**“Cứ retry sau timeout là tăng availability.”** Retry không giới hạn làm quá tải và có thể nhân đôi side effect; cần budget/backoff/idempotency.

**“Idempotency key bảo vệ mãi mãi.”** Provider có thể giới hạn retention/scope; retry sau mốc đó cần đối soát.

**“Provider timeout chắc chắn chưa thanh toán/hoàn tiền.”** Outcome có thể unknown; không tự tạo operation mới.

**“Cancellation đồng nghĩa rollback.”** Abort signal thường chỉ yêu cầu dừng công việc; external effect hoặc commit vẫn có thể xảy ra.

**“Visibility timeout bảo đảm chỉ một worker chạy.”** Worker cũ có thể tiếp tục sau khi message được giao lại; cần fencing/state guards.

**“Heartbeat có nghĩa job vẫn tiến triển và còn quyền.”** Heartbeat chỉ cho một tín hiệu liveness; progress và authorization cần kiểm soát riêng.

**“Deadline timestamp không bao giờ sai.”** Clock skew/jump có thể làm thời điểm tuyệt đối được diễn giải khác; duration monotonic local và server caps quan trọng.

**“Tăng timeout giải quyết dependency chậm.”** Tăng có thể chỉ giữ connection/lock lâu hơn, kéo dài cascade; cần root-cause, capacity và overload policy.

**“Circuit breaker có thể bỏ policy service để cứu uptime.”** Fail-open authorization có thể biến sự cố availability thành sự cố bảo mật nghiêm trọng.

**“Một tenant đã login thì được chạy query vô hạn.”** Authentication không trao quyền chiếm tài nguyên chung; phải có quotas/admission.

**“Load shedding là lỗi cần tránh bằng mọi giá.”** Khi capacity không đủ, từ chối sớm có kiểm soát có thể bảo vệ phần còn lại của hệ thống tốt hơn.

**“HTTP 504 nghĩa là không có side effect.”** Side effect có thể đã xảy ra; test phải kiểm tra DB, queue, provider và audit.

**“Chỉ nhìn p50 latency là đủ.”** Tail latency, saturation, deadline exceeded và queue age thường bộc lộ rủi ro availability rõ hơn.

**“Tất cả jobs nên kế thừa HTTP deadline.”** Một API 202 và job nhiều phút có hai hợp đồng thời gian khác nhau.

## 32. Câu hỏi tự đánh giá và bài tập

1. Timeout khác deadline như thế nào? Nêu ví dụ khi hai khái niệm phải dùng đồng thời.
2. Vì sao availability là một phần của secure design chứ không chỉ performance?
3. Một HTTP client có connect/read timeout nhưng không total deadline gặp nguy cơ gì?
4. Kể tên năm loại timeout ở application/database/broker và tài nguyên chúng bảo vệ.
5. Khi overall deadline còn 400 ms nhưng DB call local cap 1.000 ms, nên chọn ngân sách thế nào?
6. Vì sao mỗi hop không nên tự reset time budget ban đầu?
7. Monotonic clock phù hợp cho phép đo nào? Vì sao không gửi raw monotonic timestamp qua network?
8. Một absolute deadline được gửi giữa hai host có clock skew gây lỗi ra sao?
9. Vì sao client không được tự chọn deadline cực lớn hoặc priority=critical?
10. Khi dùng gRPC deadline, điều gì phải xác minh thêm ở service implementation?
11. AbortSignal có tự rollback provider refund hoặc database COMMIT không?
12. Khi nào API nên trả 202 để chuyển một operation thành job async?
13. Vì sao timeout một bước quá ngắn có thể tự tạo retry storm?
14. Backoff+jitter giúp giảm sự cố đồng bộ retry như thế nào?
15. Retry budget khác max attempts ở điểm nào?
16. Hedging một lệnh write thanh toán có rủi ro gì?
17. Khi PDP không phản hồi trong 100 ms, hành vi nào vi phạm fail secure?
18. Vì sao database pool acquire timeout khác statement timeout?
19. Vì sao không nên giữ database transaction khi gọi provider chậm?
20. DB đã COMMIT nhưng response thất lạc: nên xử lý retry thế nào?
21. Queue visibility timeout ngắn hơn job execution làm xảy ra điều gì?
22. Fencing token chỉ hữu ích khi thành phần nào thực sự kiểm tra nó?
23. Job TTL, attempt timeout và result TTL khác nhau như thế nào?
24. Khi worker đang chạy mà job bị revoke, cần những guard nào ngoài cancellation signal?
25. Vì sao payment provider timeout dẫn tới UNKNOWN_OUTCOME, không phải FAILED?
26. Provider idempotency retention tác động thế nào đến retry từ DLQ sau vài ngày?
27. Một Circuit breaker của policy service có thể dùng fallback cached ALLOW khi nào, theo điều kiện nào?
28. Circuit breaker theo toàn platform có thể gây rủi ro noisy-neighbor gì?
29. Thiết kế bulkhead theo tenant giúp giảm blast radius ra sao?
30. Khi quá tải, vì sao từ chối request trước khi enqueue có thể tốt hơn cancel sau?
31. Vì sao heartbeat của streaming/worker không đủ để chứng minh progress?
32. Hãy vẽ DFD cho gateway → API → PDP → DB → broker → worker → provider, ghi time budget và identity ở mỗi hop.
33. Viết policy cho một report export: HTTP deadline, async TTL, worker attempt, DB timeout, download TTL và revoke.
34. Viết invariant bảo vệ refund khỏi double effect khi provider response bị mất.
35. Đề xuất ba negative tests cho deadline propagation, timeout fail-open và stale worker lease.
36. Đề xuất ba good-path tests chứng minh không phải mọi operation đều bị chặn sau khi thêm timeouts.
37. Khi load test ở p99, bạn cần theo dõi những metrics nào ngoài latency?
38. Nêu cách kiểm thử tenant A gây saturation mà tenant B vẫn đạt SLO theo mức cô lập đã hứa.
39. Một gateway trả 504 nhưng audit có provider charge thành công: API nên phản hồi/truy xuất trạng thái thế nào?
40. Viết ADR ngắn về timeout/deadline cho một ứng dụng của bạn, gồm SLO, threat model, failure semantics và residual risks.

**Kết luận:** **Timeout và deadline** là công cụ bảo vệ tính sẵn sàng chỉ khi được thiết kế như **hợp đồng thời gian end-to-end có ranh giới rõ**, không phải một số cấu hình rải rác. Một hệ thống an toàn **truyền remaining budget, đặt các local resource limits, cancel có kiểm soát, giới hạn concurrency/quota, retry có ngân sách và idempotency, chống stale lease, bảo vệ tenant và đối soát những external outcomes chưa rõ**. Quan trọng nhất, khi deadline đã hết hoặc một dependency như PDP/KMS/provider bị lỗi, hệ thống **không được bỏ qua authorization, giảm bảo vệ dữ liệu hoặc tự cho rằng side effect chưa xảy ra**. Kết hợp **secure defaults, fail secure, least privilege, defense in depth, trust-boundary analysis và kiểm thử các hậu quả thật** giúp duy trì availability mà không đánh đổi integrity hoặc confidentiality.

