# Đánh giá tác động khi phụ thuộc chậm thay vì ngừng hoàn toàn

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một nhà cung cấp thanh toán vẫn trả HTTP 200 cho phần lớn lệnh, dashboard availability hiện 99,8%, và trang trạng thái không công bố outage. Tuy vậy, thời gian chấp thuận thanh toán p95 tăng từ khoảng 400 ms lên 7 giây. Gateway của ứng dụng dừng chờ sau 5 giây. Tại giờ cao điểm, Checkout giữ nhiều connection hơn, người mua liên tục thử lại và một số khoản tiền được chấp thuận ở phía nhà cung cấp nhưng đơn hàng chưa ghi kết quả. Bộ phận hỗ trợ báo lượng phàn nàn tăng nhanh. Hệ thống **không ngừng hoàn toàn**, nhưng hành trình kinh doanh đã bị gián đoạn nghiêm trọng.

Đối với học phần **DEVOPS_INCIDENT_MANAGEMENT**, sự cố phụ thuộc **chậm** phải được đánh giá theo tác động thực lên người dùng, dữ liệu, lưu lượng, tải dây chuyền và khả năng khôi phục; không chờ đến khi tất cả request thất bại mới tuyên bố incident. Người trực cần phát hiện và phân cấp độ ảnh hưởng, tổ chức Incident Command khi phù hợp, kiểm tra latency và hàng đợi, giảm thiểu có kiểm soát, xác nhận kết quả nghiệp vụ, truyền thông trung thực và đưa nguyên nhân hệ thống vào postmortem không đổ lỗi.

**Mục tiêu học tập:** Sau bài này, người học có thể:

1. Phân biệt **slow dependency**, suy giảm theo phần (partial degradation), **intermittent failure**, quá tải và ngừng hoàn toàn.
2. Chuyển số đo độ trễ của một thành phần thành **tác động lên hành trình, tỷ lệ thành công trong hạn, khách hàng, giao dịch và backlog**.
3. Đọc **p50/p95/p99, histogram, error budget, timeout và queue wait** đúng ngữ cảnh; không lấy trung bình che tail latency.
4. Phân tích cơ chế **queueing, saturation, connection pool, fan-out, retry amplification và cascading failure**.
5. Đánh giá các đường đồng bộ, bất đồng bộ, cache, fallback và control plane theo thời điểm.
6. Dựng bảng chứng cứ, phân đoạn theo vùng/cohort/loại thao tác và thử giả thuyết cạnh tranh an toàn.
7. Chọn **timeout, bounded retry, concurrency limit, bulkhead, circuit breaker, load shedding hoặc degraded mode** theo rủi ro.
8. Bảo vệ các hành vi có side effect: **thanh toán, đặt lịch, ghi dữ liệu, replay event** khi client timeout nhưng upstream có thể đã commit.
9. Điều phối service owner, shared-platform owner và vendor liaison; ghi quyết định, thời hạn, stop conditions và điều kiện khôi phục.

## 1. Chậm cũng có thể là một incident nghiêm trọng

Một phụ thuộc được coi là **chậm** khi nó vẫn xử lý được một số công việc nhưng thời gian đáp ứng hoặc hoàn thành **không còn đáp ứng kỳ vọng của consumer hay hành trình người dùng**. “Chậm” là tương đối so với **deadline, SLO, tải, hành vi khách và hợp đồng nghiệp vụ**, không phải chỉ so với một con số latency tùy ý.

| Trạng thái | Ví dụ biểu hiện | Ảnh hưởng có thể có |
| --- | --- | --- |
| **Hard down** | Không thể kết nối hoặc hầu hết request bị từ chối ngay | Lỗi rõ, dễ phát hiện nhưng vẫn cần giảm tác động |
| **Slow but responding** | Một số request trả 200 sau 6–10 giây | Gateway/client timeout, request chờ lâu, tài nguyên bị giữ |
| **Partial degradation** | Chỉ một region, API method hoặc cohort có p99 cao | Dashboard tổng xanh, khách quan trọng vẫn không dùng được |
| **Intermittent degradation** | Cứ vài phút lại có spike latency | Retry, circuit flapping, khó xác định theo cửa sổ trung bình dài |
| **Overloaded/queueing** | Service time bình thường nhưng pool/queue wait tăng | Backpressure, timeout trước khi request tới provider |
| **Async slowdown** | Producer vẫn ACK nhưng consumer lag và event age tăng | Email/SMS trễ, cập nhật trạng thái đến muộn, nguy cơ replay/trùng |
| **Control-plane slowdown** | API quản trị/CI/CD/IAM chậm; data plane đang chạy | Đội khó scale, rollback, xoay khóa hoặc xử lý incident |

**Điểm cần nhớ:** Một thành phần có thể “available” theo định nghĩa trả lời TCP/HTTP nhưng **không còn hữu dụng** với nghiệp vụ. Ngược lại, tăng latency của một tác vụ nền ít quan trọng có thể chưa phải major incident nếu các mục tiêu nghiệp vụ và giới hạn an toàn vẫn được đáp ứng.

### 1.1. Ba tầng “thành công” cần phân biệt

1. **Transport success:** Kết nối, TLS và request/response hoàn thành.
2. **API success:** Provider trả kết quả hợp lệ theo contract, có thể là HTTP 2xx.
3. **Business success within deadline:** Người dùng nhận kết quả **đúng, trong thời gian chấp nhận được, không mất/trùng dữ liệu**, kể cả hậu xử lý thiết yếu.

Nếu provider trả 200 sau khi gateway đã trả 504, **provider API success không tự trở thành business success**. Với thanh toán, hành trình còn cần ghi đúng Order/Payment state. Với đọc dữ liệu, một đáp án trả chậm sau khi khách bỏ phiên có thể không còn giá trị.

## 2. Định nghĩa “chậm” theo loại thao tác và tiêu chí người dùng

Không dùng một ngưỡng cho mọi lệnh. Một API lấy thông tin sản phẩm, xác thực đăng nhập, thanh toán, khởi tạo báo cáo dài và gửi notification bất đồng bộ có yêu cầu thời gian khác nhau.

| Loại hành trình | Kết quả hợp lệ | Thước đo latency quan trọng | Rủi ro khi chậm |
| --- | --- | --- | --- |
| **Đăng nhập mới** | Tạo phiên đúng quyền trong thời hạn chờ | End-to-end login duration, token issuance p95/p99 | Người dùng thoát, thử lại, session confusion |
| **Xem giỏ hàng** | Dữ liệu đủ mới/đúng được trả trong thời hạn UX | User perceived latency, read completion | Abandonment, thundering herd lên cache/DB |
| **Thanh toán trả trước** | Trạng thái tiền/đơn rõ ràng, không trùng | Time to confirmed business outcome | Unknown transaction, duplicate charge risk |
| **Đặt lịch khám** | Slot được giữ hợp lệ, có mã xác nhận | Time to durable booking confirmation | Người dùng đặt lại, double booking nếu kiểm soát sai |
| **Gửi SMS/email** | Được giao trong thời hạn nghiệp vụ | Event age, end-to-end delivery delay | Khách chưa được thông báo dù API chính thành công |
| **Refresh/rotate secret** | Khóa và phiên được cập nhật trước thời hạn | Refresh/issuance delay và expiry margin | Startup failure hoặc security impact sau một khoảng |
| **Rollback/scale** | Khôi phục năng lực vận hành an toàn | Control-plane action time | MTTR tăng dù đường người dùng chưa hoàn toàn mất |

### 2.1. Mục tiêu trước khi đo

Đối với mỗi hành trình, hỏi:

- **Điểm bắt đầu/kết thúc** đo ở đâu? Từ click của người dùng, edge nhận request hay lúc provider bắt đầu xử lý?
- **Thành công đúng nghĩa** là gì? HTTP 200, transaction commit, ticket được cấp hay SMS thực sự delivered?
- **Hạn hợp lệ** do ai đặt? UX/product SLO, contract, luật/quy định hoặc internal objective?
- **Dữ liệu phân đoạn** ra sao? Paid/COD, account, region, new/existing session, tenant trọng yếu.
- **Khi vượt hạn**, request bị hủy, xử lý tiếp, queue hay trở thành UNKNOWN?

Giá trị thời gian trong các ví dụ bên dưới là **giả định để học**, không được xem là chuẩn ngành hoặc policy có hiệu lực.

## 3. Một phụ thuộc chậm lan truyền thế nào trên đường gọi?

### 3.1. Đường đồng bộ nhiều hop

~~~mermaid
flowchart LR
    U["Người dùng"] --> E["Edge / Gateway"]
    E --> A["Checkout API"]
    A --> C["Payment Adapter"]
    C --> V["PSP / nhà cung cấp"]
    A --> D["Order Database"]
    E --> M["Tác động người dùng: chờ lâu/timeout"]
    V -.-> C
    C -.-> A
    A -.-> E
~~~

Trong sơ đồ, các mũi tên liền mô tả **request và dependency path**, còn đường đứt minh họa **response**. Khi PSP chậm, Adapter giữ connection/thread; Checkout chờ Adapter; Gateway chờ Checkout. Nếu mỗi tầng có timeout và retry độc lập, tải lên PSP có thể **tăng trong khi tỷ lệ người mua thành công giảm**.

### 3.2. Tổng thời gian không chỉ là latency của provider

Một phép phân rã hữu ích:

\[
T_{\text{journey}} =
T_{\text{edge}}+
T_{\text{queue/pool}}+
T_{\text{network/DNS/TLS}}+
T_{\text{provider}}+
T_{\text{persistence}}+
T_{\text{response}}
\]

Đây là **khung kế toán thời gian cho một đường tuần tự minh họa**. Trong trace thực tế, một số công đoạn **chồng lấn**, connection có thể reuse, fan-out chạy song song, và các mốc đo có thể không cộng đúng. Cần xác định span/critical path thật, không cộng các số percentile từ những metric khác nhau rồi gọi đó là p99 end-to-end.

### 3.3. Đường bất đồng bộ

**Order API → Event Bus → Notification Worker → SMS Provider.** API ghi đơn có thể hoàn tất nhanh, nhưng tin nhắn trễ tăng lên 40 phút do provider chỉ xử lý chậm. Nếu sản phẩm coi SMS là hậu xử lý, đây vẫn có thể là **user-impacting degradation** với phạm vi khác. Nếu event là đầu vào cho bước bắt buộc trước khi xác nhận dịch vụ, kết quả nghiệp vụ bị chậm ngay cả khi producer trả 202.

**Phải đo cả hai:** thời gian gửi vào queue và **thời gian hoàn tất công việc người dùng cần**.

## 4. Phân phối latency: trung bình dễ che giấu người dùng tệ nhất

Giả sử 90% call trả trong 100 ms, 9% trả trong 1 giây và 1% trả trong 12 giây. Trung bình có thể trông chấp nhận được, nhưng **1% tail** vẫn đáng kể với một dịch vụ có nhiều request hoặc critical path có nhiều downstream calls.

### 4.1. Percentiles và định nghĩa

| Số đo | Cách đọc | Điều có thể bị bỏ sót |
| --- | --- | --- |
| **p50** | Khoảng 50% quan sát không vượt mức này | Những người dùng chờ lâu ở tail |
| **p90/p95** | Khoảng 90/95% quan sát không vượt mức này | 5/10% chậm nhất, có thể tập trung vào một cohort |
| **p99** | Khoảng 99% quan sát không vượt mức này | 1% chậm nhất; khi volume cao vẫn có nhiều ảnh hưởng |
| **Max** | Giá trị lớn nhất được quan sát trong tập | Outlier, bias do sampling/timeout, không ổn định |
| **Mean** | Trung bình số học trên tập request quan sát | Có thể che phân phối nhiều đỉnh hoặc cohort nặng |
| **Apdex / threshold pass rate** | Tỷ lệ đạt các mốc theo định nghĩa | Độ chính xác phụ thuộc mốc và cách tính |
| **Timeout/error rate** | Tỷ lệ request hết hạn hoặc lỗi | Những request chậm vẫn trả 200 chưa được coi lỗi |

**Chỉ so p99 trên cùng định nghĩa và cùng tập quan sát.** p99 400 ms trong 30 phút của một API khác với p99 400 ms trong 1 phút của một request type khác. Khi chỉ có 20 mẫu, “p99” thiếu độ ổn định để đánh giá sức khỏe toàn bộ dịch vụ.

### 4.2. Histogram và cửa sổ quan sát

Latency histogram theo bucket cho biết **có bao nhiêu request nằm dưới mốc**; có thể tính phần trăm vượt ngưỡng và ước lượng percentile với điều kiện bucket phù hợp. Cần:

- Chọn **bucket đủ gần ngưỡng SLO và timeout**; histogram quá thưa khó phân biệt 1,9 giây với 5 giây.
- Đếm **cả success và failure/timeouts** theo chính sách metric; không loại những request chậm bị hủy.
- Xem **volume** và số mẫu, tránh so percentile một tenant rất ít traffic với toàn hệ thống.
- Phân biệt **cửa sổ ngắn** để phát hiện spike với **cửa sổ dài** để xem xu hướng.
- Kiểm tra **metric freshness, sampling, label cardinality và missing regions**.

### 4.3. Ví dụ cùng availability nhưng trải nghiệm khác

| Chỉ số | Trạng thái bình thường (giả định) | Khi phụ thuộc chậm |
| --- | --- | --- |
| Provider API 2xx rate | 99,9% | 99,7% |
| Provider p50 | 120 ms | 180 ms |
| Provider p95 | 450 ms | 5,5 giây |
| Provider p99 | 800 ms | 10 giây |
| Gateway deadline | 4 giây | 4 giây (không đổi) |
| Paid-checkout hoàn tất đúng hạn | 98,5% | 82% |
| Retry attempts / business operation | 1,1 | 2,7 |
| Transaction UNKNOWN cần đối soát | Thấp | Tăng |

**Cơ chế:** Provider vẫn thường trả 2xx nhưng trả sau deadline của consumer; client hủy chờ và có thể retry. Một dashboard chỉ có 2xx rate sẽ bỏ qua tác động thực.

## 5. Tail latency và fan-out: một thành phần chậm có thể gây nhiều request chậm

Một trang có thể đồng thời gọi 10 service để xây dựng response. Nếu **bất kỳ kết quả bắt buộc** nào chậm quá hạn, cả trang bị chậm. Tail latency của hành trình không bằng latency trung bình của từng service.

### 5.1. Ví dụ xác suất đơn giản và giới hạn

Giả sử **một call độc lập** có xác suất 99% hoàn thành trước một mốc, và một request cần **cả 10 call** (đều phải hoàn thành trước mốc đó). Trong giả định độc lập:

\[
P(\text{cả 10 call đạt hạn}) = 0{,}99^{10} \approx 0{,}904
\]

Như vậy có khoảng **9,6% request** có ít nhất một call vượt hạn trong kịch bản minh họa. Đây **không phải phép tính p99 end-to-end**, và giả định độc lập thường không đúng vì các service có thể dùng chung mạng, DB, DNS hoặc cluster. Khi có common-mode failure, các call tương quan; phải đo kết quả từ hành trình thật.

### 5.2. Sơ đồ fan-out và điểm đợi chung

~~~mermaid
flowchart TB
    A["API tổng hợp"] --> B["Giá / pricing"]
    A --> C["Tồn kho"]
    A --> D["Khuyến mại"]
    A --> E["Hồ sơ người dùng"]
    B --> J["Join tất cả kết quả bắt buộc"]
    C --> J
    D --> J
    E --> J
    J --> R["Trả response"]
~~~

Nếu nhánh khuyến mại là **tùy chọn**, có thể cân nhắc degraded mode để không chờ nhánh đó, nhưng chỉ nếu quy tắc kinh doanh cho phép bỏ khuyến mại mà không gây sai giá hoặc nghĩa vụ khác. Nếu tồn kho/giá là **ràng buộc bắt buộc**, “fail-open” có thể tạo đơn hàng không thể thực hiện.

### 5.3. Cách đo fan-out impact

1. Đếm **số call bắt buộc và số call tùy chọn** trong một logical operation.
2. Đo **critical path** và phần chờ join, không cộng độc lập p95 của từng nhánh.
3. Phân biệt **parallelism** với **concurrency saturation**: càng nhiều nhánh có thể tăng tải lên shared pools.
4. Phân tích user outcome theo **request class, cohort, region** và số nhánh thực được kích hoạt.
5. Đánh giá **mỗi fallback** theo tính đúng đắn nghiệp vụ, không chỉ latency.

## 6. Queueing: Vì sao thêm một ít latency có thể làm hệ thống suy giảm nhanh

Khi request đến nhanh hơn khả năng xử lý, hàng đợi phát triển, dù service vẫn xử lý đều và health check còn trả OK.

### 6.1. Tư duy về arrival rate và service capacity

- **Arrival rate** \(\lambda\): số công việc tới mỗi đơn vị thời gian.
- **Service throughput/capacity** \(\mu\): tốc độ xử lý của tài nguyên trong điều kiện cụ thể.
- **Concurrency**: số công việc đang chờ/được xử lý đồng thời.
- **Waiting time**: thời gian ở queue/pool trước khi được xử lý.
- **Service time**: thời gian thực để xử lý khi đã tới lượt.

Trong mô hình đơn giản, nếu \(\lambda\) tiến gần capacity ổn định của tài nguyên, **waiting time và tail latency có thể tăng rất mạnh**, và nếu tải bền vững vượt khả năng phục vụ, backlog có thể tăng không giới hạn cho tới khi giới hạn bộ nhớ/queue/tải buộc drop hoặc throttling.

**Không suy một capacity cố định từ số pod.** Throughput thực phụ thuộc I/O, lock, connection pool, quota, downstream và phân phối kích thước công việc.

### 6.2. Little's Law

Với một hệ thống ổn định theo các giả định thích hợp, quan hệ cơ bản:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc trung bình trong hệ thống, \(\lambda\) là throughput trung bình và \(W\) là thời gian trung bình một công việc ở trong hệ thống.

Ví dụ minh họa: Nếu hệ thống xử lý **200 request/giây** và thời gian trung bình tăng từ **0,2 lên 2 giây**, số request đồng thời đang ở trong hệ thống tăng xấp xỉ từ **40 lên 400** khi đủ điều kiện áp dụng. Một dependency chậm **10 lần** có thể khiến connection/thread occupancy tăng tương ứng ngay cả khi arrival rate không đổi.

**Giới hạn:** Quan hệ cần một hệ thống ổn định và cùng phạm vi đo; khi queue đang tăng không ổn định, lượng retry làm arrival rate đổi hoặc nhiều request bị drop, không lấy một snapshot để suy L hoặc W chính xác.

### 6.3. Đọc đúng loại thời gian

| Thành phần thời gian | Nơi phát sinh | Vì sao quan trọng |
| --- | --- | --- |
| **Admission/queue wait** | Gateway, worker queue, pool acquisition | Request chưa được upstream xử lý |
| **Execution/service time** | CPU, DB query, provider processing | Tài nguyên thật đang làm việc |
| **Network/connect/TLS** | DNS, route, NAT, handshake | Có thể ảnh hưởng chủ yếu connection mới |
| **Retry/backoff wait** | Client/SDK | Tăng end-to-end latency, có thể khuếch đại load |
| **Business commit time** | DB, event, payment confirmation | Trả 200 sớm chưa chắc trạng thái đúng |

Nếu adapter log “provider timeout 5 giây” nhưng mất 4 giây **chờ connection pool**, chỉ tăng provider timeout sẽ không chữa nguyên nhân. Telemetry phải phân biệt **local contention** với **upstream service latency**.

## 7. Saturation và những tài nguyên chờ thường gặp

| Tài nguyên | Dấu hiệu chậm | Tín hiệu phân biệt |
| --- | --- | --- |
| **Client connection pool** | Pool acquisition wait cao, active connections chạm trần | Pool wait/limit, queue length, leaked connections |
| **Worker/thread pool** | Request pending, task queue tăng, CPU có thể vẫn thấp | Active/busy threads, blocked state, queue age |
| **DB connection pool** | DB chưa chắc quá tải nhưng client chờ lấy connection | Client pool wait vs DB query/service time |
| **DB locks/transactions** | Query chạy nhưng lock wait và transaction age dài | Lock contention, long transactions, deadlocks |
| **CPU** | Runnable queue/tail latency tăng, saturation | CPU throttling, run queue, per-core distribution |
| **Storage/IOPS** | DB reads/writes chậm, latency I/O tăng | IO queue, throughput, throttling, replication lag |
| **NAT/egress** | Connect/reconnect chậm, reset, port pressure | Port usage, conntrack, source region, connection churn |
| **Provider quota** | 429, throttling hoặc queueing theo account | Account limit, attempts per operation, provider headers |
| **Event broker** | Publish latency, consumer lag, oldest event age tăng | Partition skew, per-topic quota, DLQ, consumer throughput |
| **Shared cache** | Miss tăng, backend đột ngột quá tải | Hit ratio, cache age, stampede, stale semantics |

**CPU thấp không chứng minh hệ thống khỏe**: thread có thể đang blocked chờ I/O. **CPU cao không tự chứng minh CPU là nguyên nhân**: retry/logging do upstream chậm có thể khiến CPU tăng như một hậu quả.

### 7.1. Khi dependency chậm nhưng không có lỗi rõ

Theo dõi **in-flight requests**, active pool connections, queue wait, memory pressure, pod restarts và request deadline. Dữ liệu chỉ tính **completed requests** có thể che các request vẫn đang treo; cần metric số lượng pending và age.

## 8. Những kiểu suy giảm dây chuyền khi dependency phản hồi chậm

~~~mermaid
flowchart TD
    A["Phụ thuộc tăng p99 latency"] --> B["Consumer giữ request/connection lâu"]
    B --> C["Pool/queue wait và concurrency tăng"]
    C --> D["Gateway/client deadline hết"]
    D --> E["Retry từ nhiều tầng"]
    E --> F["QPS đến dependency và shared egress tăng"]
    F --> A
    D --> G["User retry / chuyển trang"]
    G --> E
    B --> H["Các request khác tranh cùng pool"]
    H --> I["Blast radius lan sang hành trình không liên quan"]
~~~

Vòng trên minh họa **cascading failure**: latency là trigger, còn retries, pool sharing và admission thiếu giới hạn là **cơ chế khuếch đại**. Khi khắc phục, phải xét cả dependency lẫn consumer behavior.

### 8.1. Phân biệt ba nguyên nhân/tầng tác động

| Vai trò trong sự cố | Ví dụ | Bài học sau incident |
| --- | --- | --- |
| **Trigger** | PSP latency tăng do queue bên ngoài | Cần tín hiệu provider, đường vendor escalation |
| **Amplifier** | Adapter retry 3 lần, Checkout retry thêm 3 lần | Retry budget, idempotency, circuit breaker |
| **Latent weakness** | Toàn bộ traffic dùng chung một pool không giới hạn | Bulkhead, isolation, admission control |

Không quy toàn bộ lỗi cho một nhóm hay vendor. Postmortem nên giải thích **vì sao một đợt chậm ban đầu biến thành ảnh hưởng lớn**, kể cả khi provider đã phục hồi.

## 9. Timeout và retry tạo “lỗi vô hình” sau response chậm

### 9.1. Những đồng hồ khác nhau

| Đồng hồ | Mục đích | Khi dependency chậm |
| --- | --- | --- |
| **User-facing deadline** | Giới hạn khách có thể chờ một thao tác | Người dùng bỏ phiên hoặc thử lại |
| **Gateway timeout** | Ngắt request ở ingress/edge | Gateway trả 504 dù upstream đang xử lý |
| **Client overall deadline** | Giới hạn tổng thời gian operation | Hủy chờ nhưng chưa chắc upstream đã dừng |
| **Pool acquisition timeout** | Chờ lấy connection | Hết hạn trước khi request ra mạng |
| **Connect/TLS timeout** | Thiết lập transport | Phân biệt chậm nối với chậm xử lý |
| **Response/read timeout** | Chờ upstream trả dữ liệu | Provider có thể đã nhận request và commit |
| **Per-attempt timeout** | Giới hạn một lượt thử | Nhiều attempts cộng dồn thành thời gian lớn |
| **Async business deadline** | Hạn hoàn tất việc nền | Event có thể quá hạn dù producer vẫn trả ACK |

**Một exception timeout không đồng nghĩa provider đã không thực hiện thao tác.** Với request có side effect (thanh toán, cấp vé, ghi lịch, hoàn tiền, xóa dữ liệu), trạng thái cuối có thể là **UNKNOWN** và cần đối soát.

### 9.2. Budget deadline từ trên xuống

Ví dụ minh họa một hành trình có hạn 6 giây: validation và local wait tối đa 0,5 giây, DNS/connect/TLS 0,7 giây, provider response 3,2 giây, persistence 0,8 giây, phần đệm 0,8 giây. Đây là **cách thiết kế budget**, không phải cấu hình chuẩn; request có thể tái sử dụng connection và không chi tiêu theo thứ tự cố định.

Các nguyên tắc:

1. Deadline của child phải tôn trọng **phần thời gian còn lại** của parent khi khả thi.
2. Tổng budget gồm **queue/pool wait + attempts + backoff + business commit**.
3. Cho phép timeout quá dài có thể giữ nhiều connection, khiến incident lan sang request khác.
4. Cho phép timeout quá ngắn có thể gây **false timeout**, retry và trạng thái UNKNOWN.
5. Khi client cancel, phải biết **cancellation có tới provider hay không** và provider có hủy thao tác theo contract hay không.
6. Những khoảng thời gian vượt hạn vẫn cần được đo; đừng chỉ đo các request đã thành công.

### 9.3. Ví dụ retry amplification

Nếu mobile client retry tối đa 3 lần, Checkout retry tối đa 3 lần cho mỗi lần mobile, Adapter lại retry tối đa 3 lần, một business operation **có thể tạo tối đa 27 attempts** tới provider trong một thiết kế không phối hợp. Nếu mỗi attempt chờ đến timeout, số connection đang chờ và provider QPS có thể bùng lên.

**Retry không phải cách chữa mọi loại chậm.** Cần phân loại lỗi có thể thử lại, exponential backoff với jitter, tổng retry budget, concurrency limit và idempotency. Với 429/rate limiting, phải xem contract/hướng dẫn retry; với giao dịch UNKNOWN, thường cần **status query/reconciliation** trước khi có thêm side effect.

## 10. Chậm đồng bộ và chậm bất đồng bộ không có cùng biểu hiện

### 10.1. Trên đường request đồng bộ

Checkout chờ PSP trước khi xác nhận thanh toán. Nếu PSP phản hồi sau 8 giây còn user-facing deadline 5 giây, request có thể timeout, dù PSP xử lý xong. Tác động gồm:

- Tỷ lệ hoàn tất hợp lệ **trong hạn** giảm.
- Session/connection/chỗ trong pool bị giữ lâu.
- Người dùng thử lại, làm tăng provider attempts và trạng thái trùng/không rõ.
- DB/event callback có thể ghi kết quả muộn, lệch với trạng thái client đã thấy.
- Những request khác cùng pool có thể chậm theo.

**Không dùng HTTP success của PSP làm proxy duy nhất cho success Checkout.**

### 10.2. Trên đường event bất đồng bộ

Một producer đưa message vào Event Bus và nhận ACK nhanh, nhưng consumer xử lý chậm. Nếu đến 10:00 có 10.000 message chờ, consumer xử lý 100 message/giây trong khi producer tạo 150 message/giây, backlog **tiếp tục tăng** ngay cả khi mọi message đều được ACK ở đầu vào.

| Metric | Ý nghĩa | Vì sao cần |
| --- | --- | --- |
| **Producer accepted** | Message được nhận theo mức bảo đảm của hệ thống | Không chứng minh xử lý cuối |
| **Oldest unprocessed event age** | Công việc già nhất đang chờ | Liên hệ trực tiếp deadline nghiệp vụ |
| **Queue depth** | Số công việc tồn | Có thể tăng khi tốc độ đến lớn hơn tốc độ xử lý |
| **Consumer throughput** | Số công việc hoàn tất/giây | Đo khả năng bắt kịp backlog |
| **Consumer lag/offset** | Độ chậm so với log/event stream | Không tự phản ánh thời gian tuyệt đối nếu traffic không đều |
| **DLQ/retry queue** | Message không xử lý được hoặc đang chờ thử lại | Nguy cơ bỏ sót/trùng/tác dụng phụ |
| **Business completion** | SMS delivered, ledger updated, order confirmed | SLO mà người dùng thực sự quan tâm |

### 10.3. Khi queue bắt đầu giảm không có nghĩa đã recovered

Backlog giảm có thể vì consumer xử lý nhanh hơn, nhưng cũng có thể do **drop message, retry queue chuyển chỗ hoặc producer tạm ngừng**. Cần kiểm tra offset, durable event IDs, DLQ, data correctness và end-to-end event age. Một người dùng có thể đã chờ quá deadline dù hàng đợi cuối cùng về 0.

### 10.4. Hậu quả của xử lý trễ không chỉ là chậm

- **Hết hạn nghiệp vụ:** OTP đến sau khi hết hiệu lực, lịch nhắc khám đến sau giờ khám.
- **Sai thứ tự:** Event cập nhật mới đến trước event cũ, làm trạng thái cuối bị đảo nếu consumer không kiểm soát.
- **Tác dụng phụ trùng:** Retry gửi SMS hoặc capture payment nhiều lần.
- **State divergence:** Provider đã hoàn tất nhưng DB nội bộ chưa ghi.
- **Backfill bất thường:** Khi phụ thuộc phục hồi, queue replay quá nhanh làm upstream/quota quá tải lần nữa.

Do đó, **chậm** và **mất dữ liệu/sai dữ liệu** có thể liên quan, nhưng phải đo tách biệt.

## 11. Tác động theo cache, vùng và trạng thái phiên

Một phụ thuộc chậm có thể ảnh hưởng **không đồng đều**:

| Điều kiện | Nhóm người dùng bị ảnh hưởng | Điều cần kiểm tra |
| --- | --- | --- |
| **Cache hit** | Có thể chưa thấy backend chậm | Hit ratio, độ mới dữ liệu và khi cache hết hạn |
| **Cache miss / cold start** | Chờ database/API chậm | Request path mới, connection/DNS/TLS startup |
| **Phiên đăng nhập cũ** | Có thể dùng tiếp dù IdP cấp token chậm | Token expiry và refresh |
| **Đăng nhập mới** | Phụ thuộc trực tiếp token issuance | New-session SLI, clock, IdP p95/p99 |
| **Region A** | Dùng endpoint/egress hoặc replica chậm | Account, AZ, network, data lag |
| **Region B** | Có thể còn khỏe vì ít tải | Sẽ ra sao nếu dồn traffic sang B? |
| **Paid checkout** | Cần PSP authorize | Payment state, pending transactions |
| **Cash on delivery** | Không gọi PSP ở cùng bước | Ảnh hưởng khác, không suy tất cả Checkout đều lỗi |
| **Khách mới vs khách cũ** | Dữ liệu/feature flow khác nhau | Quy tắc phân đoạn và tỷ lệ hoàn tất |

**Tổng hợp toàn hệ thống có thể che một nhóm trọng yếu.** Nếu 95% traffic là đọc cache nhanh, p95 toàn hệ thống có thể tốt dù 5% giao dịch trả trước chậm nghiêm trọng. Nên xem **per-journey, per-operation, per-provider/method, region, tenant và cohort**.

### 11.1. Cẩn trọng khi tăng TTL/serve-stale

Cho phép trả dữ liệu cache cũ có thể cứu UX với **thông tin tham khảo**, nhưng không phù hợp tự động với **giá, quyền truy cập, tồn kho giữ chỗ, số dư, trạng thái thanh toán, lịch khám**. Chủ miền dữ liệu/nghiệp vụ phải xác định những thông tin nào có thể stale, stale tối đa bao lâu và cách nhận biết lỗi.

## 12. Shared dependency chậm có thể lan sang dịch vụ không gọi trực tiếp

Ví dụ một database cluster dùng chung phục vụ Order, Inventory và Analytics. Analytics chạy query nặng làm I/O queue tăng; Order query bị kéo dài; Checkout timeout; khách retry tạo thêm tải ghi. Cùng lúc Notification Worker dùng event store trên cùng storage cũng trễ.

~~~mermaid
flowchart TD
    A["Analytics query nặng"] --> DB["Shared database / storage"]
    DB --> O["Order query lock/IO wait tăng"]
    O --> C["Checkout chậm và timeout"]
    C --> R["Retry/order attempts tăng"]
    R --> DB
    DB --> N["Notification/event processing chậm"]
    N --> U["Khách không nhận xác nhận kịp"]
~~~

**Không chỉ nhìn application traces ở một service.** Tìm **failure domain chung**: DB/storage, egress/NAT, cluster CPU limits, DNS, KMS, IAM, queue broker, API quota và con người/approver dùng chung.

### 12.1. Candidate blast radius và actual impact

Graph cho biết các consumer **có nguy cơ**; telemetry xác nhận những hành trình **đang bị** ảnh hưởng. Với một shared dependency chậm, consumer có cache, priority hoặc pool riêng có thể tiếp tục hoạt động, còn consumer ít ưu tiên bị nghẽn. IC nên ghi:

- **Observed impact:** Có user SLI/evidence rõ.
- **Potential exposure:** Có đường phụ thuộc đến shared node nhưng chưa thấy ảnh hưởng.
- **Unknown exposure:** Chưa có telemetry hoặc workload theo kỳ chưa chạy.

Không gộp ba nhóm thành một danh sách “đã bị lỗi”.

## 13. Đo tác động đến người dùng theo ngưỡng hoàn tất đúng hạn

Chỉ số “tỷ lệ 2xx” không đo được trải nghiệm nếu request có thể **thành công quá muộn**. Định nghĩa một **good event** theo kết quả nghiệp vụ, nội dung đúng và deadline được duyệt.

### 13.1. Ví dụ SLI theo operation

Một hành trình đặt lịch thành công nếu **slot được giữ hợp lệ**, trạng thái thanh toán rõ, mã lịch có thể truy vấn và người dùng nhận xác nhận trên giao diện **trong thời hạn UX đã định**. Có thể viết khái niệm:

\[
\text{Timely valid completion rate}
=\frac{\text{số operation đúng và hoàn tất trong hạn}}
{\text{số operation hợp lệ được khởi tạo}}
\]

**Denominator phải được thiết kế rõ**: Loại bỏ/ghi riêng request không hợp lệ có chủ ý, fraud rejection, test traffic hoặc client abandonment theo quy ước product/SLO. Một **operation** có thể có nhiều HTTP attempts; không dùng số attempts làm mẫu số nếu đang đo kết quả người dùng.

### 13.2. Ví dụ bảng tác động

| Hành trình | Baseline giả định | Trong incident | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| **Đăng nhập mới hợp lệ trong 3 giây** | 99% | 83% | Người dùng mới mất khả năng tạo phiên đúng hạn |
| **Đặt đơn trả trước đúng trong 5 giây** | 98% | 77% | PSP/adapter latency tác động conversion |
| **Đặt đơn COD đúng trong 5 giây** | 98% | 97% | Tác động Checkout không đồng đều theo phương thức |
| **Gửi SMS trong 2 phút** | 96% | 64% | Async dependency chậm, khách chờ xác nhận |
| **Provider HTTP 2xx** | 99,8% | 99,5% | Không phản ánh hết tác động theo deadline |

Thời gian và số liệu chỉ dùng minh họa. **Không suy nguyên nhân** từ bảng trên: cần tracing và phân tích theo owner/provider.

### 13.3. Khi cả phần trăm và số lượng đều cần

Nếu 2% yêu cầu vượt deadline, ảnh hưởng có thể rất khác giữa dịch vụ có 100 và dịch vụ có 1 triệu operation/ngày. Ghi cả:

- **Tỷ lệ** affected/eligible operations;
- **Số lượng** operation và người dùng ước tính, có phương pháp chống đếm trùng;
- **Khoảng thời gian** và xu hướng xấu lên/cải thiện;
- **Mức độ thiết yếu** và khách hàng/tenant trọng yếu;
- **Hậu quả dữ liệu/tài chính/bảo mật**;
- **Rủi ro lan rộng** do shared resources hoặc backlog tăng.

### 13.4. Người dùng bỏ chờ và coordinated omission

Khi client chỉ ghi latency cho request **đã hoàn tất**, những request hết deadline, đang treo hoặc bị bỏ có thể bị bỏ khỏi mẫu. Trong một số cách load test, hệ thống sinh tải mới **sau khi request trước hoàn thành**, nên khi service chậm, tốc độ gửi request giảm và dữ liệu đo **bỏ sót các thời điểm đáng lẽ phải có yêu cầu** (coordinated omission).

Để tránh kết luận quá lạc quan:

1. Đo số **operations được khởi tạo**, completed, timed out, abandoned và in-flight.
2. Đo latency theo **open-loop arrivals thực tế** khi phù hợp, phân biệt với closed-loop load generation.
3. Theo dõi **synthetic user journey** có deadline và expected outcomes.
4. Kiểm tra sampling, histogram boundaries, missing data và quyền riêng tư.
5. Không khẳng định p99 đã “hồi phục” nếu lượng request thực sụt mạnh vì circuit breaker/cancelled requests.

## 14. Kết hợp latency SLO với error budget

Một SLO có thể định nghĩa: “Trong một cửa sổ đánh giá, tối thiểu X% **logical operations hợp lệ** hoàn tất **đúng kết quả và dưới Y giây**”. Khi vượt Y giây, operation có thể được tính là **bad event**, kể cả backend trả HTTP 200 muộn.

### 14.1. Đọc error budget theo tác động

Nếu mục tiêu minh họa là **99% timely valid completion**, error budget trong cửa sổ có thể là tối đa **1% bad operations** theo định nghĩa SLO. Khi observed bad rate trong cửa sổ ngắn tăng lên 5%, tốc độ tiêu thụ ngân sách lỗi **cao hơn mức cho phép trung bình**. Tuy nhiên mức độ khẩn còn phụ thuộc **lượng traffic, tác động dữ liệu, thời gian và quy tắc cảnh báo của tổ chức**.

**Không coi 99% là ngưỡng phổ dụng**; SLO/alert policies phải được phê chuẩn cho từng dịch vụ. Khi đo burn rate, xác định thời gian quan sát và mẫu số phù hợp; không tính burn đơn thuần bằng p99/provider latency.

### 14.2. Hai loại cửa sổ cảnh báo

| Cửa sổ | Phát hiện tốt | Rủi ro |
| --- | --- | --- |
| **Ngắn** | Suy giảm đột ngột, giảm time-to-detect | Nhiễu với traffic ít, spike nhất thời |
| **Dài** | Xu hướng tác động bền vững, burn liên tục | Che sự cố nghiêm trọng mới xuất hiện |

Một chính sách có thể kết hợp cả hai, hoặc dùng cảnh báo trên **journey SLI, deadline violations, backlog age và data integrity**. Đừng tuyên bố không có incident chỉ vì SLO trung bình tháng còn đạt.

### 14.3. Nếu provider có SLA latency

Vendor SLA có thể đo một API method cụ thể tại edge của họ, chỉ trong một số vùng hoặc chỉ đếm HTTP status. Hành trình của tổ chức gồm thêm network, SDK, queue và DB; **vendor đạt SLA không chứng minh người dùng không bị tác động**. Ngược lại, vendor vi phạm một objective không tự nói lỗi hiện tại ở phía họ; cần bằng chứng phù hợp account/region/timeframe.

## 15. Severity khi phụ thuộc chậm: dựa trên hậu quả chứ không đợi down

Khi phân cấp, IC/on-call nên xem:

| Yếu tố | Câu hỏi |
| --- | --- |
| **Critical journey** | Login, thanh toán, đặt lịch hoặc chức năng thiết yếu có bị timeout? |
| **Số người và phân đoạn** | Bao nhiêu người dùng, tenant, vùng, phương thức chịu ảnh hưởng? |
| **Thời gian** | Mới xảy ra hay kéo dài, latency đang tăng/giảm? |
| **Hậu quả dữ liệu** | Có UNKNOWN/duplicate payment, missing order, sai slot, replay? |
| **Khả năng kiểm soát** | Còn capacity, retry có bounded, backlog có giảm không? |
| **Risk of cascade** | Shared pool/region/quota có kéo các hệ thống khác xuống không? |
| **Phương án suy giảm** | Có thể giữ chức năng tối thiểu mà không bỏ kiểm soát bắt buộc? |
| **Khả năng khôi phục** | Vendor/internal owner có route, công cụ ứng phó còn hoạt động? |
| **Truyền thông/tuân thủ** | Có cam kết khách hàng, nghĩa vụ an toàn/bảo mật phải xét riêng? |

**Không tự đặt severity bằng “p99 lớn hơn 2 giây ⇒ SEV-1”.** Policy của tổ chức quyết định ngưỡng; bài học chỉ hướng dẫn ánh xạ latency vào hậu quả có thể giải thích.

### 15.1. Tránh đánh giá thấp khi dashboard availability xanh

Một incident có thể cần điều phối cao khi **75% giao dịch trả trước hợp lệ không hoàn tất đúng hạn**, dù provider API trả 2xx cho phần lớn attempts. Cùng một latency increase trên report batch ít khẩn có thể chỉ đòi hỏi xử lý theo priority khác. Người quyết định phải có **observed impact và risk evidence**.

## 16. Ma trận đánh giá mức ảnh hưởng minh họa

Khi triage, có thể dùng bảng:

| Dimension | Thấp hơn | Cần ưu tiên | Dấu hiệu chuyển cấp mạnh |
| --- | --- | --- | --- |
| **User outcome** | Một nhánh tùy chọn chậm, còn đáp ứng SLO | Tỷ lệ hoàn tất đúng hạn suy giảm | Hành trình thiết yếu nhiều người không thể hoàn tất |
| **Latency distribution** | p99 tăng nhưng chưa vượt deadline phần lớn | p95 vượt ngưỡng UX ở cohort quan trọng | Nhiều operations timeout/cancelled |
| **Backlog** | Tăng nhẹ, bắt kịp trong deadline | Oldest age tiến sát business limit | Backlog không ổn định, DLQ tăng, công việc quá hạn |
| **Capacity/cascade** | Còn headroom, không retry amplification | Pool/queue bắt đầu chạm limit | Shared resource saturation lan nhiều dịch vụ |
| **Data correctness** | Không có side effect, chỉ đọc chậm | UNKNOWN có owner và reconciliation | Nguy cơ mất/trùng transaction hoặc safety impact |
| **Recovery path** | Runbook và fallback đã thử | Vendor chậm phản hồi, cần nhiều đội | Thiếu quyền, telemetry hoặc đường giảm ảnh hưởng an toàn |

Đây **không phải thang điểm severity chính thức**. Dấu hiệu ở một cột có thể đủ để kích hoạt Incident Command tùy chính sách; không cộng điểm máy móc để bỏ qua một rủi ro dữ liệu nghiêm trọng.

## 17. Đánh giá tác động của phần chậm lên chi phí và vận hành

Không chỉ người dùng chờ lâu. Khi service time tăng, tổ chức có thể phải đối mặt:

- **Kết nối/session bị giữ**, khiến phải scale hoặc mua capacity.
- **Retry QPS và phí API vendor tăng**, kể cả khi conversion giảm.
- **Queue/storage backlog phình**, tăng chi phí và thời gian phục hồi.
- **Khách thử lại, hoàn tiền, gọi CS**, tăng chi phí xử lý và rủi ro danh tiếng.
- **Nhân sự trực nhiều đội bị phân tán** vì nhiều alert khác nhau cùng nguồn.
- **Không thể deploy/rollback kịp** do control plane/IAM/CI/CD chậm.
- **SLA/cam kết với khách hoặc đối tác** có thể bị ảnh hưởng theo điều khoản riêng.

Khi báo cáo impact, có thể ước tính **lost completions** so với baseline cùng chu kỳ và lưu lượng, nhưng cần ghi các giả định (seasonality, traffic mix, promotion, app versions). Đừng nhân ngay số requests chậm với giá trị đơn hàng để tuyên bố doanh thu chắc chắn mất: nhiều người dùng có thể thử lại và hoàn tất sau đó.

## 18. Chẩn đoán: đừng hỏi “vendor down không?”, hãy hỏi “điểm nghẽn ở đâu?”

### 18.1. Luồng triage từ tác động tới nguyên nhân

~~~mermaid
flowchart TD
    A["Journey SLI đúng hạn giảm / oldest work age tăng"] --> B["Xác minh scope, freshness, business outcome"]
    B --> C{"Latency tăng ở pha nào?"}
    C -->|"Local queue/pool"| D["Pool, admission, thread, CPU/IO, locks"]
    C -->|"DNS/connect/TLS"| E["Resolver/egress/NAT/certificate"]
    C -->|"Upstream response"| F["Provider/service p95/p99, quota, status, account"]
    C -->|"Async/backlog"| G["Arrival vs processing, lag, DLQ, slow consumer"]
    C -->|"Business commit"| H["DB, transaction, webhook, consistency"]
    D --> I["Ghi facts, hypotheses, alternatives và owner"]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J{"Có side effect/UNKNOWN/data risk?"}
    J -->|"Có"| K["Chặn retry mù; đối soát, risk owner và an toàn dữ liệu"]
    J -->|"Không"| L["Đánh giá giảm tải/circuit/degrade theo policy"]
    K --> M["IC điều phối quyết định có scope và stop condition"]
    L --> M
    M --> N["Xác minh lại user journey, backlog, tail, data state"]
~~~

**Khi latency tăng, nhiều loại lỗi có thể cùng xảy ra**. Ví dụ PSP chậm là trigger, SDK retry làm NAT quá tải và Order DB lock wait tăng. Cây trên giúp chia workstream, không áp đặt chỉ có một thủ phạm.

### 18.2. Bộ câu hỏi 5 phút đầu

1. **SLO/journey nào đã xấu?** Tỷ lệ good events, count, cohort và data freshness?
2. **Slow in what phase?** Request đã tới provider hay đang chờ local pool?
3. **Tail phân phối thế nào?** p50 bình thường nhưng p99 tăng hay toàn bộ dịch vụ chậm?
4. **Tải vào và tải xử lý?** Original operations, attempts, retries, concurrency, queue age?
5. **Có sự kiện thay đổi gần mốc?** Release, traffic peak, database lock, DNS/egress, quota, vendor status?
6. **Có giao dịch UNKNOWN hay tác vụ quá hạn?** Data/Business owner đã tham gia chưa?
7. **Có shared dependency?** Nhiều service cùng dùng account, egress, pool, cluster, DNS?
8. **Biện pháp ít rủi ro nhất?** Ai có quyền, stop conditions và thời gian xác minh?

## 19. Giả thuyết cạnh tranh và phép kiểm chứng

| Giả thuyết | Dữ kiện ủng hộ | Cách kiểm tra có thể bác bỏ |
| --- | --- | --- |
| **Provider service time tăng** | Provider p95 theo endpoint tăng, nhiều clients cùng chậm | Provider request IDs, independent probes đúng account/region, vendor evidence |
| **Client pool starvation** | Pool wait cao, upstream duration thực không đổi | Metric acquisition vs service; stable/canary cùng tải |
| **DB lock contention** | Query time tăng cùng long transactions | Lock wait/transaction age, query plans, workload cohorts |
| **Shared NAT/egress pressure** | Nhiều external APIs connect/read chậm cùng vùng | Source region, NAT utilization, retry QPS, route-specific metrics |
| **Timeout budget quá ngắn** | Provider đáp ứng sau client deadline, v2 config đổi | Compare configured budgets và observed timings theo cohort |
| **Retry amplification** | Attempts/operation tăng trước 429/connection pressure | Trace logical IDs, retry levels, attempt reason và backoff |
| **Consumer processing slow** | Queue age tăng, producer ACK nhanh | Arrival/throughput, consumer service time, DLQ |
| **Telemetry mất mẫu** | Traffic giảm đột ngột, dashboard p99 “tốt lên” | Ingest freshness, independent synthetic, gateway request count |
| **Cache miss stampede** | Cache misses tăng rồi DB p99 tăng | Hit ratio, per-key hotness và request coalescing |

Đối với mỗi giả thuyết, cần **facts, unknowns, owner và checkpoint tiếp theo**. Không làm “thí nghiệm” bằng việc tắt một dependency production hay gửi hàng loạt giao dịch thật chỉ để xác minh.

## 20. Thiết kế dashboard cho “slow dependency incident”

Một dashboard tốt không chỉ cho thấy p99 provider, mà trả lời **tác động người dùng ở đâu, nguyên nhân chậm ở pha nào và rủi ro có đang tăng không**.

### 20.1. Bố cục đề xuất

| Vùng dashboard | Tín hiệu | Câu hỏi ra quyết định |
| --- | --- | --- |
| **Journey outcome** | Good events đúng hạn / eligible operations, attempt count, failures | Có cần nâng severity không? |
| **Latency distribution** | p50/p95/p99, histogram/threshold exceedance | Chậm lan rộng hay tập trung ở tail? |
| **Volume** | Original operations, completed, timed out, in-flight | p99 cải thiện do traffic giảm hay thật sự khỏe? |
| **Client/adapter** | Pool wait, attempt index, retry rate, circuit, deadline | Consumer có tự khuếch đại không? |
| **Dependency** | Upstream response duration, 429/5xx, provider status/request IDs | Service time hay quota/provider behavior thay đổi? |
| **Capacity** | CPU/IO, DB locks, NAT, connection pools, queue lengths | Đang chạm tài nguyên nào? |
| **Async/data** | Oldest event age, lag, DLQ, UNKNOWN transactions, reconciliation | Có hậu quả tồn và nguy cơ dữ liệu không? |
| **Evidence health** | Metric freshness, trace sampling, missing regions | Có đủ căn cứ quyết định không? |

### 20.2. Chọn phép đo đúng đơn vị

- **Milliseconds/seconds** cho latency ở cùng điểm bắt đầu/kết thúc.
- **Operations/second** cho nhu cầu và throughput; **attempts/second** cho tải lên provider.
- **In-flight count** cho concurrency.
- **Messages** và **oldest age** cho queue; queue depth không thay age.
- **Business state count** (UNKNOWN, pending, reconciled) cho hậu quả nghiệp vụ.
- **Tỷ lệ bad events trên eligible operations** cho SLI.

Không dùng raw user ID, payment ID hoặc request ID làm metric label có cardinality cao; cần trace/log có quyền truy cập phù hợp để điều tra theo giao dịch. Với dữ liệu y tế/thanh toán, tránh sao chép nội dung nhạy cảm vào kênh incident rộng.

### 20.3. Mẫu YAML mô tả metric — không phải cấu hình giám sát thực thi

~~~yaml
journey_latency_observability:
  version: "example-1.0"
  journey_id: paid-checkout
  eligible_operation_definition: valid_prepaid_checkout_intent
  success_definition: paid_order_committed_without_duplicate_charge
  timely_completion: "<approved_product_deadline>"
  aggregation_scope:
    - region
    - provider
    - payment_method
    - app_release
    - business_operation_type

  user_outcome:
    - eligible_logical_operations
    - timely_valid_completions
    - deadline_violations_and_cancelled
    - in_flight_operations
    - unknown_payment_operations

  dependency_client:
    - pool_acquisition_wait_histogram
    - dns_connect_tls_phase_timings
    - upstream_response_time_histogram
    - attempts_per_logical_operation
    - retry_reasons_and_backoff
    - circuit_and_concurrency_state

  provider_and_platform:
    - provider_http_status_by_endpoint
    - provider_request_reference_availability
    - account_rate_limit_or_quota
    - shared_egress_and_nat_pressure
    - queue_age_and_dlq_if_applicable

  telemetry_quality:
    - source_timestamp_freshness
    - missing_region_or_cohort
    - sample_count_and_histogram_bucket_coverage

  owners:
    consumer: checkout-oncall
    integration: payments-oncall
    data: payments-data-oncall
    platform: platform-network-oncall
~~~

Các tên metric chỉ là **khái niệm để thiết kế dashboard**, không có nghĩa Prometheus, OpenTelemetry hay công cụ monitoring của tổ chức sử dụng đúng tên này. Cần mapping từ metric thực, định nghĩa histogram và sampling.

## 21. Lưu ý khi diễn giải p95/p99 bằng công cụ thực tế

### 21.1. Không cộng percentiles

Nếu p99 DB là 200 ms và p99 PSP là 1 giây, **không thể khẳng định p99 end-to-end bằng 1,2 giây**. Hai percentile có thể đến từ những request và thời điểm khác nhau, các pha chạy song song, hay tương quan chung. Đo **end-to-end histogram/trace distribution** và critical path thật.

### 21.2. Không lấy percentiles trung bình của các nhóm

Trung bình p95 của region A và B thường **không bằng p95 toàn hệ thống**. Khi cần tổng, nên gộp histogram/counters theo phương pháp công cụ hỗ trợ và định nghĩa bucket thống nhất; nếu chỉ có p95 tổng hợp sẵn mà không có phân phối, nêu giới hạn.

### 21.3. Sampling và timeout có thể làm tail “biến mất”

Nếu trace sampling chỉ giữ 1% request hoặc bỏ request timeout, p99 có thể thấp một cách giả tạo. Khi circuit breaker mở, upstream latency cũng có thể “cải thiện” vì **không còn gọi upstream**, trong khi business success giảm. Cần xem **request volume, in-flight, dropped/rejected và user SLI** cùng lúc.

### 21.4. Mẫu cửa sổ cần đi kèm số lượng

Trong một phút chỉ có 12 request, p99 không có nhiều ý nghĩa thống kê độc lập. Có thể dùng count, max và tình trạng cụ thể của khách hàng cùng cửa sổ dài hơn, nhưng không vì volume thấp mà bỏ qua một giao dịch trọng yếu không đúng.

### 21.5. Đánh giá latency threshold thay vì chỉ percentile

Nếu user deadline là 2 giây, metric trực tiếp nhất là **tỷ lệ operation hoàn tất hợp lệ trước 2 giây**. p95 có thể hữu ích để khoanh vùng tail, nhưng **deadline pass rate** gắn hơn với mục tiêu sản phẩm; đừng thay thế SLO bằng “p99 trông đẹp”.

## 22. So sánh “slow vs down” khi tìm owner

Nếu phụ thuộc down rõ ràng, consumer thường trả lỗi nhanh/circuit open. Khi phụ thuộc **chậm**:

- Provider có thể báo **healthy** theo health endpoint, nhưng một endpoint/method/tenant đang chậm.
- Network có thể **connect thành công**, nhưng packet loss/tail read time cao.
- Client có thể đã **gửi request tới provider**, nhưng bị deadline cắt trong lúc chờ.
- Local pool có thể bị nghẽn **trước khi gửi request**, dù provider phản hồi nhanh những request nhận được.
- Async queue có thể **nhận message**, nhưng xử lý không kịp deadline.

### 22.1. Bảng phân biệt các nguyên nhân

| Dấu hiệu | Phù hợp provider slow | Phù hợp integration/local slow | Cách xác minh |
| --- | --- | --- | --- |
| Provider request IDs có service-time tăng | Có | Có thể song hành | Vendor evidence, account/endpoint/time |
| Client pool wait tăng nhưng server time ổn định | Ít trực tiếp | Mạnh | Pool metrics/trace span |
| Chỉ app release mới chậm | Có thể khác traffic mix | SDK/config regression có khả năng | So sánh cohort tương đồng |
| Mọi API ngoài qua cùng egress chậm | Có thể đồng thời, hiếm khi độc lập | Shared NAT/network hypothesis | Egress telemetry, independent paths |
| 429 tăng cùng attempts/operation | Provider limit có thể là điều kiện | Retry amplification hoặc quota chung | Logical vs attempts, quota contract |
| DB lock waits tăng sau PSP chậm | Có thể hậu quả dây chuyền | Internal contention amplifier | DB traces/locks, operation timeline |
| Vendor status xanh | Không loại trừ slow theo endpoint | Không chứng minh lỗi nội bộ | User SLI + direct provider evidence |

### 22.2. Lỗi ghép: cả hai bên cùng đóng góp

Ví dụ PSP-A tăng p99 từ 700 ms lên 3 giây; Adapter có deadline 2 giây và retry ba lần; mỗi attempt giữ connection; NAT bão hòa và DB transaction lock kéo dài. Kết quả incident là tổng hợp:

1. Trigger latency từ PSP;
2. Client timeout policy không thích nghi;
3. Retry amplification;
4. Shared egress saturation;
5. Transaction UNKNOWN và backlog đối soát.

Hậu kiểm nên gắn owner cho **từng cơ chế giảm rủi ro**, không biến sự cố thành tranh luận “vendor hay nội bộ chịu lỗi”.

## 23. Phối hợp vendor khi họ không “down” nhưng rất chậm

Một vendor có thể chưa tuyên bố outage vì availability 2xx vẫn đạt mục tiêu của họ; đội mình vẫn có **user-impacting incident**.

### 23.1. Gói chứng cứ gửi vendor

~~~text
DEPENDENCY LATENCY ESCALATION
Internal incident ID: <INC-ID>
Product / endpoint / method: <API cụ thể>
Vendor account / tenant / region: <phạm vi được phép>
Observed window: <ISO 8601 start-end + timezone>
Customer impact: <timely journey success, eligible operations, scope>
Baseline latency: <p50/p95/p99, sample count, window>
Current latency: <p50/p95/p99, threshold violations, count>
Error/timeout origin: <client/gateway/provider/unknown>
Upstream response observed: <yes/no/mixed>
Attempts per logical operation: <giá trị kèm nguồn>
Client checks: <version, DNS/egress/pool/quota/timeout>
Vendor reference IDs: <đã lọc nhạy cảm>
Transaction states at risk: <count UNKNOWN, without personal data>
Support requested: <provider timings, account throttling, incident scope>
Internal owner / next checkpoint: <role, timestamp>
~~~

**Không gửi token, API key, payment payload hay dữ liệu cá nhân**. Nếu vendor cần dữ liệu chi tiết, dùng kênh/phạm vi được Security/Legal/Data owner cho phép theo hợp đồng.

### 23.2. Hỏi vendor đúng câu

- Endpoint/method nào chậm? Có giới hạn theo **merchant account/region/payment rail** không?
- Provider **thời gian xử lý** tăng hay network edge/backend response phát muộn?
- Có throttling/rate limit/queue policy đổi hoặc quota dùng chung không?
- Các request IDs có **được tiếp nhận và xử lý cuối** không? Có status query/reconciliation path đáng tin không?
- Các webhook/callback có lag và retry theo policy không?
- Vendor có thông tin ETA đáng tin không, hoặc chỉ có mốc cập nhật tiếp?
- Sau khi họ báo mitigated, **phạm vi nào còn tồn**, có backfill hay callback burst không?

**Trang trạng thái xanh không làm mất hiệu lực incident nội bộ.** Nhưng một sự cố latency được đo ở phía consumer cũng không chứng minh nguyên nhân ở vendor: phải phân biệt local pool/egress/config.

## 24. Ma trận lựa chọn giảm thiểu khi phụ thuộc vẫn phản hồi

| Biện pháp | Khi có thể phù hợp | Hậu quả/rủi ro cần kiểm soát |
| --- | --- | --- |
| **Giảm retry budget** | Attempts khuếch đại, 429 và pool pressure | Không bỏ công việc đã hứa sẽ xử lý; giữ trạng thái UNKNOWN |
| **Backoff + jitter** | Lỗi tạm thời và contract cho retry | Trễ tổng tăng, không vượt business deadline |
| **Concurrency limit / bulkhead** | Một phụ thuộc chậm chiếm shared pool | Có thể reject hoặc queue, cần ưu tiên và đo user impact |
| **Circuit breaker** | Phụ thuộc đang thất bại/chậm lâu, cần bảo vệ consumer | Khi mở circuit, request nhanh thất bại; cần recovery probes và thông báo |
| **Load shedding/admission control** | Backlog không ổn định, capacity quá tải | Từ chối rõ ràng thay vì trả success giả; xác định ưu tiên nghiệp vụ |
| **Timeout budget revision** | Client timeout không phù hợp với SLO và upstream thực | Quá dài giữ tài nguyên; quá ngắn tạo UNKNOWN và retries |
| **Scale capacity** | Bottleneck thuộc tài nguyên có thể tăng an toàn | Shared quota, DB locks, downstream capacity có thể vẫn hạn chế |
| **Degraded mode** | Có thể bỏ/tạm ngừng chức năng tùy chọn | Không fail-open bước bảo mật, rủi ro tiền/tồn kho/dữ liệu |
| **Cache/serve stale** | Đọc dữ liệu được phép stale trong hạn | Không áp dụng vô điều kiện với giá, quyền, trạng thái thanh toán |
| **Fallback region/provider** | Đường dự phòng đã thử độc lập failure domain | Capacity, replication, idempotency, giao dịch pending, contract |
| **Throttling batch/background** | Batch tranh tài nguyên với critical journey | Không bỏ nhiệm vụ đã cam kết, theo dõi thời hạn backlog |
| **Tạm chặn thao tác có side effect** | Không thể xác minh trạng thái/provider đang xử lý quá chậm | Tác động doanh thu/khách; phải do risk owner trong phạm vi duyệt |

### 24.1. Giảm tải có thể cải thiện upstream nhưng xấu trải nghiệm

Ví dụ circuit breaker làm PSP 5xx gần như biến mất vì **không còn request nào tới PSP**, nhưng tỷ lệ thanh toán đúng hạn giảm mạnh do app trả “tạm không hỗ trợ”. Phải đo **good events, rejected operations và affected customers**, không công bố recovered vì dependency latency dashboard xanh.

### 24.2. Tăng timeout có thể là quyết định đúng trong một trường hợp hẹp

Nếu provider service time ổn định và **deadline hiện tại ngắn hơn mức đã được thiết kế**, có headroom, operation không rủi ro side effect, và UX cho phép, điều chỉnh timeout có thể hợp lý. Nhưng cần kiểm tra **concurrency, global deadline, connection pool và stop condition**; không tăng từ 3 giây lên 60 giây chỉ vì một spike.

## 25. Chọn mức suy giảm an toàn theo tính chất nghiệp vụ

| Hành trình | Có thể cân nhắc | Không được tự suy diễn |
| --- | --- | --- |
| **Search/catalog** | Trả dữ liệu cache trong giới hạn freshness đã duyệt | Giá/tồn kho/giấy phép dữ liệu cũ luôn hợp lệ |
| **Recommendation** | Bỏ nhánh gợi ý, hiển thị trang cốt lõi | Mọi recommendation luôn là optional trong mọi sản phẩm |
| **Login/authorization** | Giữ phiên hợp lệ hiện có trong policy, tạm hạn chế tạo phiên mới | Bỏ kiểm tra token/cho phép truy cập mặc định |
| **Paid checkout** | Tạm ngừng một phương thức hoặc dùng đường đã thử, hướng dẫn trạng thái pending | Retry mù, chuyển provider rồi charge lại |
| **Booking/slot** | Giữ chế độ read-only/tạm ngừng đặt mới khi không đảm bảo serializability | Tạo double booking rồi “sửa sau” |
| **Notification** | Queue bền vững, dùng kênh tra cứu thay thế được duyệt | Thông báo đã giao chỉ vì API provider ACK |
| **Reporting batch** | Lùi job không trọng yếu, điều tiết tài nguyên | Bỏ dữ liệu phải báo cáo theo nghĩa vụ |

### 25.1. Chấp nhận rủi ro phải có chủ và hạn

Nếu tắt tạm phương thức trả trước để giảm những giao dịch UNKNOWN, **Business/Risk Owner** cần chấp thuận suy giảm doanh thu/chức năng trong phạm vi; **Payments/Data Owner** vẫn bảo đảm giao dịch đã phát sinh không bị mất/trùng. IC điều phối, không mặc nhiên có quyền chấp nhận mọi rủi ro.

Quyết định nên ghi **scope, owner, evidence, alternative, stop conditions, review_at, expires_at**, người giám sát và cách quay lại trạng thái bình thường. Không dùng “cả bridge đồng ý” thay cho thẩm quyền đã định.

## 26. Những hard stop khi giảm latency

Một số phương án có thể giảm p99 nhưng tạo hậu quả nghiêm trọng:

1. **Bỏ authentication/TLS validation hoặc fraud control bắt buộc** để giảm thời gian chờ.
2. **Retry/gửi lại thanh toán** khi trạng thái attempt trước chưa rõ, thiếu idempotency/reconciliation.
3. **Chuyển database primary** khi chưa xác minh fencing, writer ownership và replication gap.
4. **Chuyển toàn bộ traffic** sang vùng/vendor B chưa chứng minh capacity, schema, credentials và dữ liệu.
5. **Drop message/dữ liệu** rồi trả ACK thành công giả cho producer.
6. **Cache stale dữ liệu nhạy cảm/quyền/số dư** vượt policy.
7. **Tăng concurrency/retry không giới hạn** khi shared resources đang saturation.
8. **Can thiệp production khi mất nguồn quan sát hoặc quyền** cần thiết để xác nhận an toàn.

Khi vướng hard stop, **dừng phương án rủi ro đó**, chuyển cấp tới chủ miền và áp dụng biện pháp an toàn hơn trong ủy quyền. Khôi phục nhanh không cho phép bỏ nghĩa vụ về dữ liệu, riêng tư, an toàn hoặc kiểm toán.

## 27. Quy trình ra quyết định nhanh cho IC và các đội

~~~mermaid
flowchart TD
    A["On-call phát hiện timed success giảm/tail tăng"] --> B["Tuyên bố incident theo impact policy; IC khi cần"]
    B --> C["Tách workstream: user journey, consumer, shared platform, provider, data"]
    C --> D["Facts/unknowns, latency phase, retries, capacity, pending states"]
    D --> E{"Có hành động preauthorized an toàn?"}
    E -->|"Có"| F["Thực thi theo runbook, scope, stop condition"]
    E -->|"Không"| G["Chủ miền kỹ thuật/nghiệp vụ đánh giá và quyết định"]
    G --> H{"Phê duyệt đúng thẩm quyền và đạt hard constraints?"}
    H -->|"Không"| I["Giữ chế độ an toàn, thông báo và chuyển cấp"]
    H -->|"Có"| F
    F --> J["Kiểm tra user SLI, tail, attempts, capacity, data và backlog"]
    J --> K{"Điều kiện cải thiện có đủ? Rủi ro còn kiểm soát?"}
    K -->|"Chưa"| D
    K -->|"Có"| L["Ghi mitigated, theo dõi tới recovered/closure criteria"]
    I --> D
~~~

**Khung này không thay Incident Command policy.** Trong một sự cố lớn, IC phải giữ nhịp cập nhật và tránh thay đổi đồng thời có tính xung đột. Việc sửa config DNS, retry SDK, DB pool hoặc quota chung phải do owner có quyền thực hiện.

### 27.1. Quyết định khi thiếu dữ liệu

Nếu p99 provider có vẻ giảm nhưng telemetry đứt, hoặc hàng đợi có thể bị drop, **không xác nhận hồi phục**. Tăng nguồn quan sát độc lập, ghi UNKNOWN và chọn biện pháp không làm tăng rủi ro. Một sự cố **chậm** có thể chuyển thành **hard outage** nếu overload tiếp tục; vì thế cần checkpoint ngắn theo tình hình, không đợi đủ root cause.

## 28. Incident Command và các workstream

| Vai trò | Nhiệm vụ chủ yếu | Trả kết quả gì về IC |
| --- | --- | --- |
| **Primary on-call / Service Owner** | Đo user outcome, affected cohorts, SLO | Tỷ lệ timely completion, số lượng, xu hướng |
| **Technical Lead / Integration owner** | SDK timeout, retry/pool/circuit, fan-out | Latency phase, attempts, đề xuất mitigation |
| **Shared Platform/Network** | DB/queue/egress/DNS/compute/quota chung | Utilization, queueing, common-mode exposure |
| **Data/Business owner** | Tính đúng đắn, pending, rủi ro chấp nhận được | Reconciliation, invariants, hard stops |
| **Vendor Liaison** | Provider endpoint/account status và support | Request IDs, provider timing, ticket/checkpoint |
| **Incident Commander** | Severity, ưu tiên, phân vai, thay đổi có kiểm soát | Canonical timeline, decisions, next update |
| **Communications Lead** | Phê duyệt thông điệp theo audience | Impact, facts, unknowns, hỗ trợ khách |
| **Scribe** | Ghi log quyết định, thử nghiệm, người thực hiện | Timestamp, evidence refs, change IDs |

**Không nên mở nhiều bridge không kết nối:** Nếu cùng shared DB chậm làm Checkout, Identity và Notifications suy giảm, IC cần một ảnh tổng hợp impact với owner từng hành trình, không cho mỗi đội thực hiện thay đổi pool/quota xung đột.

### 28.1. Bảng điều phối theo checkpoint

| Vấn đề | Owner | Phép kiểm tra tiếp | Mốc cập nhật |
| --- | --- | --- | --- |
| Paid-checkout timely success | Checkout on-call | Dashboard theo payment method/region | Theo nhịp IC |
| PSP latency | Payments + Vendor Liaison | Provider request IDs, endpoint/account scope | Theo nhịp IC |
| Retry/pool pressure | Integration Technical Lead | Attempts/operation, pool wait, circuit | Theo nhịp IC |
| Transaction UNKNOWN | Payments Data Owner | Query status và reconciliation | Theo hạn an toàn dữ liệu |
| Thông báo khách | Communications | Facts và hướng dẫn không retry mù | Theo chính sách truyền thông |

Không dùng nhịp cập nhật như quyền phê duyệt thao tác; **nhịp điều phối** và **quyền thay đổi/chấp nhận rủi ro** là hai việc khác nhau.

## 29. Truyền thông khi dịch vụ vẫn hoạt động nhưng rất chậm

### 29.1. Mẫu cập nhật nội bộ

~~~text
INCIDENT UPDATE — DEGRADED PERFORMANCE
Incident ID: <incident>
As of: <timestamp + timezone>
Confirmed user impact: <hành trình, cohort, timely completion vs baseline>
Dependency signals: <p95/p99, timeout rate, sample count, source>
Capacity signals: <queue/pool, attempts/operation, shared usage>
Business/data risks: <pending, duplicate risk, backlog, unknowns>
Current hypotheses: <provider, client, network, shared platform>
Actions/decisions: <owner, approval, scope, change ID, stop condition>
Mitigation result: <before/after user outcome and side effects>
Next checkpoint: <thời gian + người cập nhật>
~~~

### 29.2. Mẫu thông báo khách hàng

~~~text
Chúng tôi đang ghi nhận thời gian xử lý lâu hơn bình thường
đối với <chức năng/phân đoạn được xác minh>.
Một số thao tác có thể không hoàn tất trong thời gian dự kiến.
Đội ứng phó đang thực hiện các bước giảm ảnh hưởng và kiểm tra
trạng thái những yêu cầu đã được gửi.
<Hướng dẫn an toàn được bộ phận phụ trách phê duyệt, nếu có>.
Chúng tôi sẽ cập nhật tại <kênh> vào <timestamp + timezone>.
Nguyên nhân và thời gian phục hồi vẫn đang được xác minh.
~~~

Không dùng câu “nhà cung cấp X đã down” khi thực tế chỉ chứng minh được **tail latency cao ở một endpoint**. Nếu có payment UNKNOWN, không khuyến khích người dùng gửi lại giao dịch khi chưa có hướng dẫn an toàn của Business/Data và Communications.

### 29.3. Nêu đúng phạm vi cải thiện

“Tỷ lệ phản hồi trong hạn đã tăng từ 72% lên 94% trong 10 phút gần đây, nhưng còn 24 giao dịch cần đối soát” rõ ràng hơn “đã sửa xong”. Nếu chưa có telemetry chính xác, nêu hạn chế thay vì điền con số đoán.

## 30. Mitigated, recovered và closed trong slow dependency incident

### 30.1. Định nghĩa thực hành

- **Mitigated:** Mức tác động mới giảm đáng kể theo mục tiêu và scope của incident, có thể bằng degraded mode, throttle hoặc rollback; vẫn còn backlog/UNKNOWN.
- **Recovered:** Hành trình người dùng trở về điều kiện bình thường được policy xác nhận, hệ thống chịu được tải thật, tail/queue/data integrity đạt tiêu chí và rủi ro còn lại được kiểm soát.
- **Closed:** Đã hoàn tất những việc đóng incident theo policy như thông báo, owner của hậu quả tồn, thu hồi quyền khẩn, bàn giao timeline và kế hoạch postmortem; các action cải tiến có thể tiếp tục bên ngoài incident.

### 30.2. Bộ kiểm chứng hồi phục

| Trục kiểm chứng | Bằng chứng cần có |
| --- | --- |
| **Business outcome** | Timely valid completion theo cohort/region và đủ request volume |
| **Tail latency** | p95/p99/threshold violations giảm ở cùng tập và sample phù hợp |
| **Capacity** | Pool wait, concurrency, shared DB/NAT/CPU headroom không bị bão hòa |
| **Retry amplification** | Attempts/operation trở về giới hạn và circuit hoạt động theo thiết kế |
| **Async backlog** | Oldest event age trong deadline, DLQ có owner, producer/consumer đúng |
| **Data correctness** | Payment/Order/Booking consistency, pending transactions được xử lý hoặc quản lý có hạn |
| **Dependency** | Provider endpoint/account và client path đủ tin cậy dưới tải thật |
| **Scope** | Kiểm tra cohort ít traffic/new sessions, vùng dự phòng, cache misses |
| **Observability** | Metrics/traces còn mới, không bị missing samples che suy giảm |
| **Operations/Comms** | Cấu hình tạm được cleanup; cập nhật công khai/đối tác đúng quyền |

### 30.3. Tránh hai kiểu “hồi phục giả”

**Loại 1 — Chỉ số upstream xanh vì giảm tải:** Circuit breaker mở hoặc batch dừng khiến p99 provider giảm; nếu khách không còn hoàn tất giao dịch, chưa recovered.

**Loại 2 — Hàng đợi trống vì dữ liệu bị bỏ:** Queue depth giảm nhưng DLQ, drop counter hoặc business records không khớp. Cần đối chiếu event IDs, transaction IDs và hậu quả nghiệp vụ.

Với hệ thống có side effects, một incident có thể **user-facing recovered** nhưng vẫn còn công việc đối soát/hỗ trợ khách theo hạn được kiểm soát. Định nghĩa trạng thái phải nhất quán với incident policy và thông điệp, không lẫn “còn action item” với “còn ảnh hưởng chưa được quản lý”.

## 31. Tình huống A — Provider thanh toán p99 tăng, API vẫn trả 200

### 31.1. Bối cảnh

Một dịch vụ thương mại điện tử dùng **Checkout → Payment Adapter → PSP-A**, Order Database và Event Bus phát hành email. PSP-A cũng phục vụ Subscription Renewal, nên là **phụ thuộc ngoài và dùng chung**. Cửa sổ giờ cao điểm ghi nhận:

- PSP-A HTTP 2xx rate **99,7%**, trang status xanh.
- Provider authorize p95 từ **500 ms lên 6,5 giây**, p99 khoảng **11 giây**.
- Checkout có **overall deadline 5 giây**; paid-checkout timely valid completion từ 98% xuống 76%.
- Adapter pool wait tăng; attempts per operation từ khoảng 1 lên 2,6.
- Một số request client timeout nhưng **PSP ledger ghi authorized**.
- Subscription renewals bị trễ, một số webhooks đến muộn.

**Toàn bộ con số và mốc là giả định học tập.**

### 31.2. Phân tích tác động

| Câu hỏi | Kết luận bước đầu | Cần kiểm chứng |
| --- | --- | --- |
| Có outage toàn provider không? | **Chưa chứng minh**; 2xx vẫn cao | Request latency theo account, method, region |
| Khách có bị ảnh hưởng không? | **Có**, timely business completion giảm | Eligible operations, abandoned/UNKNOWN |
| Timeout có thể gây tác dụng phụ? | **Có**, authorized nhưng order state chưa rõ | Idempotency/ledger/reconciliation |
| Pool có góp phần làm xấu hơn? | **Có khả năng**, pool wait và attempts tăng | Local wait vs upstream response spans |
| Vendor là nguyên nhân duy nhất? | **Chưa**, retry/pool nội bộ có thể khuếch đại | Timeline và attempt rate per logical operation |
| Có thể chuyển sang PSP-B? | **Chỉ sau khi kiểm chứng** | B readiness, quota, pending A, status query, business owner |

### 31.3. Quy trình 15 phút đầu — minh họa

| Mốc tương đối | Hành động | Bằng chứng/owner |
| --- | --- | --- |
| **T+0** | On-call ghi user journey SLI, declare theo impact policy | Checkout owner |
| **T+3** | IC huy động Payments, Data, Vendor Liaison và Platform | IC/Scribe |
| **T+5** | Tách provider latency, pool wait, retry và 429 theo cohort | Integration owner |
| **T+7** | Đếm UNKNOWN theo logical operation ID; dừng retry mù | Payments/Data owner |
| **T+9** | Mở vendor case kèm request refs đã lọc và service times | Vendor liaison |
| **T+11** | Đánh giá throttle/retry reduction và phương án tạm hạn chế chức năng | Technical + Business owners |
| **T+15** | Xác minh sau thay đổi bằng business success và pending states | IC + Verifiers |

Mốc là **nhịp minh họa**, không phải SLA hay yêu cầu phải ra quyết định bằng mọi giá trong 15 phút.

### 31.4. Quyết định có điều kiện

Một phương án có thể là **giảm retry amplification, giới hạn concurrency vào PSP-A**, sau đó theo dõi success within deadline và UNKNOWN count. Nếu vẫn không kiểm soát được giao dịch pending, business owner có thể xem xét **tạm dừng nhận prepaid mới ở vùng bị ảnh hưởng** với thời hạn/điều kiện; Data owner vẫn phụ trách đối soát giao dịch đã phát sinh.

**Không** chỉ tăng deadline lên 20 giây, không switch PSP-B không có kế hoạch pending A, không công bố “PSP-A down” khi mới có latency evidence. Recovery cần chứng minh **người mua nhận đúng đơn, không charge trùng**, các transaction UNKNOWN được giải quyết hoặc giao owner.

## 32. Tình huống B — Shared Database vẫn đọc được nhưng tail latency tăng

### 32.1. Bối cảnh

**Order Service, Inventory, Billing và Analytics** dùng chung một database cluster. Một batch analytics làm nhiều truy vấn dài; CPU DB không chạm 100%, nhưng lock wait và storage I/O queue tăng. Các API service trả 200 muộn hơn; Checkout phát sinh timeout trước khi commit đơn.

### 32.2. Không suy từ một chỉ số CPU

| Dấu hiệu | Ý nghĩa có thể có | Cách kiểm tra |
| --- | --- | --- |
| CPU trung bình 55% | CPU chưa chắc là bottleneck | Per-core pressure, IO wait, throttling, run queue |
| Query p99 tăng | Tail DB query/service time cao | Query classes, locks, plans, connection pools |
| Pool wait tăng | Consumer giữ connection lâu | Active connections, pool queue, transaction lifetime |
| Analytics batch vừa chạy | Candidate trigger | Phân biệt query lock/IO với biến động traffic khác |
| Checkout deadline violations tăng | User impact | Valid checkout operations và DB commit trạng thái |
| Notification lag tăng | Có thể shared storage/event dependency | Queue age và consumer backlog độc lập |

### 32.3. Phương án giảm thiểu

- **DB owner** kiểm tra lock holders/IO queue, transaction lifecycle, storage capacity và replication.
- **Analytics owner** xem xét throttling/hoãn batch theo chính sách, bảo toàn checkpoint và nghĩa vụ dữ liệu.
- **Order/Checkout owners** đánh giá pool wait, request deadline, idempotency và commit state.
- **IC** tránh nhiều đội tự tăng DB pool/concurrency dẫn tới tải mạnh hơn.
- **Business/Data owners** xác định có được tạm giới hạn báo cáo, chuyển chế độ đọc hoặc ngừng ghi một nhánh không.

**Hard stop:** Không “kill tất cả transaction” hoặc failover DB chỉ vì p99 cao nếu có nguy cơ rollback business writes hoặc mất tính nhất quán. Mọi thao tác cần scope, quyền, hiểu tác dụng phụ và phép kiểm chứng.

### 32.4. Khôi phục

DB query p99 giảm là tín hiệu tốt, nhưng phải xem **Order/Inventory/Billing end-to-end**, transaction commit, bất kỳ retry nào tạo đơn trùng, backlog Analytics và Notification. Nếu batch chỉ tạm dừng, cần owner/giờ xử lý bù để không biến incident performance thành **nợ dữ liệu vô thời hạn**.

## 33. Tình huống C — Identity Provider phát token chậm, phiên cũ vẫn dùng được

### 33.1. Bối cảnh

Ứng dụng sử dụng SaaS IdP để cấp token mới. Trong giờ cao điểm, token issuance p95 tăng từ 250 ms lên 8 giây; người dùng đã có phiên hoạt động bình thường, nhưng **đăng nhập mới và refresh** ngày càng chậm. On-call nhân viên dùng chính SSO đó để vào metrics, wiki và PAM.

### 33.2. Tác động hai mặt

1. **Product plane:** New login/refresh vượt deadline, khách không vào được dịch vụ.
2. **Response plane:** Người trực mới vào ca có thể không mở công cụ xử lý hoặc lấy quyền khẩn qua SSO.

Dashboard gộp cả session đã tồn tại có thể làm tỷ lệ lỗi login trông thấp. Cần đo **new session**, refresh, từng region/tenant và lifetime của token.

### 33.3. Giả thuyết cạnh tranh

| Giả thuyết | Dấu hiệu | Phép xác minh |
| --- | --- | --- |
| IdP token endpoint queueing | Vendor timings tăng, nhiều client tương tự | Provider account/region evidence, synthetic được duyệt |
| App SDK retry/connection pool | Local pool wait tăng, chỉ release mới lỗi | Stable/canary, attempt metrics |
| KMS/signing service chậm theo điều kiện | Chậm khi phát token mới, phiên cũ vẫn hoạt động | IdP/key service metrics trong phạm vi quan sát được |
| Shared DNS/egress chậm | API ngoài khác cũng connect chậm | DNS/network phase & egress scope |
| Telemetry thiếu | Chỉ thấy sessions khỏe vì request mới chưa tới metrics | Freshness, independent new-login probe |

### 33.4. Không “fail open” quyền truy cập

Để giảm latency login, **không tự bỏ xác minh token, nới rộng scope quyền hoặc duy trì phiên hết hạn vượt policy**. Có thể sử dụng phương án trải nghiệm tạm được phê duyệt như hướng dẫn người dùng hoặc chuyển traffic tới endpoint đã thử. Với công cụ nội bộ, **IAM/Security** quyết định break-glass trong scope, có custody, audit, thời hạn và revoke; quyền đặc biệt không cho phép thay đổi mọi tài nguyên.

Recovered khi **new login và token refresh** đạt tiêu chí, các cohort trước đó lỗi đã xác minh và công cụ ứng phó hoạt động hoặc đường dự phòng được đóng đúng quy trình.

## 34. Tình huống D — Event Bus chậm, API 200 nhưng công việc quá hạn

### 34.1. Bối cảnh

Appointment API ghi lịch vào Slot Database và dùng outbox phát event qua Event Bus. Notification Worker tiêu thụ để gửi SMS; Analytics Worker cập nhật báo cáo. Broker ACK event nhanh nhưng consumer lag tăng vì provider SMS xử lý chậm. Queue depth từ 10.000 tăng lên 40.000, oldest event age từ 1 phút lên 35 phút trong khi ứng dụng chỉ đo HTTP 200.

### 34.2. Đánh giá đúng loại tác động

| Thành phần | Có thể vẫn đúng | Cần kiểm tra riêng |
| --- | --- | --- |
| Appointment commit | Lịch và slot có mã hợp lệ | Transaction state, double booking |
| Outbox/event production | Event được ghi bền vững | Producer retry/idempotency |
| Event Bus | Nhận được message | Queue depth, oldest age, partition skew, DLQ |
| Notification Worker | Vẫn tiêu thụ một phần | Throughput, retries, provider acceptance, dedup |
| SMS Provider | HTTP 202 Accepted | Final delivery status và thời hạn nghiệp vụ |
| Customer | Lịch có thể hợp lệ | Có nhận xác nhận/hướng dẫn kịp không? |

### 34.3. Không dùng “queue depth giảm” làm kết luận duy nhất

Giả sử đội tạm ngừng producer để giảm queue depth; sau đó số lượng pending giảm nhưng nhiều khách **không nhận tin**. Nếu consumer retry theo exponential backoff quá dài hoặc DLQ tăng, công việc vẫn quá hạn. Cần chứng minh **oldest event age, delivery receipts, outbox IDs và customer-visible result**.

### 34.4. Giảm tải an toàn

- Rate limit/throttle background jobs ít ưu tiên nếu policy cho phép.
- Giữ durable queue, idempotent consumer và kiểm soát replay.
- Ưu tiên các event **có hạn nghiệp vụ gần nhất**, nhưng không tùy tiện đảo thứ tự với stateful semantics.
- Nếu thay provider SMS, kiểm tra contract, duplicate delivery, quota, privacy và approval.
- Communications cung cấp cách tra cứu trạng thái lịch thay thế được duyệt.

Một hệ thống có thể tuyên bố **core booking mitigated** nhưng **notification journey vẫn degraded**. Thông điệp và recovery criteria cần phản ánh điều đó, không gộp tất cả thành “đã bình thường”.

## 35. Tình huống E — CDN/edge chậm nhưng origin khỏe

### 35.1. Bối cảnh

Một website dùng CDN ngoài. Ở một số POP/region, time-to-first-byte tăng; origin App và database p95 vẫn ổn định. Synthetic từ văn phòng hoạt động tốt nhưng người dùng ở một vùng báo tải trang lâu và login timeout.

### 35.2. Phép phân biệt

- Đo **user-perceived RUM/synthetic** theo region, device/network và POP nếu có.
- Phân biệt DNS, TCP/TLS tới edge, **edge processing/cache**, edge→origin và origin response.
- So sánh **cache hit/miss**, WAF, routing và certificate behavior.
- Xem CDN provider request IDs, status theo POP và thay đổi cấu hình.
- Đảm bảo origin “khỏe” được đo dưới **traffic tương đương**, không chỉ khi CDN đã giảm request tới origin.

### 35.3. Giảm tác động

Chuyển POP/route hoặc tạm bypass một lớp CDN có thể tạo nguy cơ **tăng tải origin, sai cache/auth policy hoặc giảm bảo vệ WAF**. Chỉ làm theo runbook, đánh giá capacity, TLS/security, scope và verification. Nếu CDN chậm một vùng, không nhất thiết toàn bộ sản phẩm nên chuyển traffic.

## 36. Mẫu bản ghi incident về phụ thuộc chậm

Một bản ghi cần tách **facts/hypotheses/decisions** và giữ owner/timestamp, phục vụ handoff và postmortem. YAML dưới đây là **schema minh họa để huấn luyện**, không phải cấu hình triển khai trực tiếp.

~~~yaml
incident_performance:
  record_version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-404
  service_name: DEVOPS_INCIDENT_MANAGEMENT
  journey: paid-checkout
  dependency: external-psp-a
  first_observed_at: "2026-11-20T09:08:00+07:00"
  incident_commander: incident-duty
  current_state: INVESTIGATING

  impact:
    eligible_logical_operations_per_minute: 1000
    baseline_timely_valid_completion_percent: 98
    observed_timely_valid_completion_percent: 76
    scope:
      regions: [region-a]
      payment_methods: [prepaid]
    unknown_exposure:
      - low_volume_tenants
    evidence:
      - "<approved journey SLI reference>"
    telemetry_freshness: VERIFIED_AT_CHECKPOINT

  dependency_latency:
    provider_2xx_percent: 99.7
    p50_ms: 180
    p95_ms: 6500
    p99_ms: 11000
    histogram_scope: provider_authorization_region_a
    aggregation_window: "<document actual window>"
    sample_count: "<document actual count>"
    client_overall_deadline_ms: 5000

  saturation:
    attempts_per_business_operation: 2.6
    connection_pool_wait: ELEVATED
    shared_egress_pressure: INVESTIGATING
    async_backlog_oldest_age: UNKNOWN

  business_integrity:
    provider_authorized_but_order_unconfirmed: PRESENT
    pending_reconciliation_owner: payments-data-duty
    no_blind_retry: true

  hypotheses:
    - id: provider_service_latency
      confidence: CREDIBLE
      evidence: provider_response_times_increase
      next_test: request_id_and_vendor_timing_review
      owner: vendor-liaison
    - id: client_retry_amplification
      confidence: CREDIBLE
      evidence: attempts_per_operation_increased
      next_test: per_layer_attempt_trace
      owner: payments-integration
    - id: shared_egress_bottleneck
      confidence: UNKNOWN
      next_test: nat_and_external_api_path_comparison
      owner: platform-network

  mitigation:
    current_proposal: reduce_retries_and_bound_concurrency
    approval_status: PENDING
    hard_stops:
      - uncontrolled_duplicate_charges
      - impact_outside_approved_scope
      - monitoring_no_longer_reliable
    next_checkpoint_at: "2026-11-20T09:25:00+07:00"

  recovery_requirements:
    - legitimate_checkout_works_within_deadline
    - pool_and_retry_pressure_under_control
    - pending_transactions_have_reconciliation_outcome_or_owner
    - webhook_and_notification_backlog_accounted_for
    - affected_cohorts_checked_with_fresh_data
~~~

### 36.1. Bằng chứng cần bảo vệ

Không đặt **API key, raw payment card data, hồ sơ bệnh nhân, access token hoặc payload nhạy cảm** vào incident record dùng chung. Dùng reference tới hệ thống trace/log có phân quyền. Một số transaction ID có thể được xem là thông tin nhạy cảm tùy chính sách; cần lưu dạng tham chiếu bảo vệ. Các con số và ID ví dụ chỉ có tính minh họa.

### 36.2. Phân biệt “chưa đo” và “bằng 0”

Nếu không có queue metric, ghi **UNKNOWN/NOT OBSERVED**, không điền queue depth=0. Nếu request timeout không tạo provider response, ghi **upstream response not observed**, không tự ghi provider HTTP 504. Nếu chưa đủ traffic ở một tenant, ghi **NOT VERIFIED** cho tenant đó.

## 37. Mẫu runbook ứng phó phụ thuộc chậm

~~~yaml
runbook:
  id: rb-slow-dependency-incident
  version: "example-1.0"
  owner_team: reliability-operations
  scope:
    journey: paid-checkout
    dependency: payment-provider-a
    environment: production

  trigger_signals:
    - timely_valid_completion_below_approved_slo
    - dependency_tail_latency_or_timeout_increase
    - queue_age_or_pool_wait_increase
    - business_state_reconciliation_alert

  incident_preflight:
    - validate_user_impact_and_data_freshness
    - classify_cohorts_regions_and_operation_types
    - identify_parent_child_deadline_and_retry_policy
    - inspect_attempts_vs_logical_operations
    - inspect_pool_wait_shared_capacity_and_queue_age
    - identify_any_unknown_business_operations

  workstream_routes:
    incident_command: incident-duty
    application: checkout-oncall
    integration: payments-oncall
    network: platform-network-duty
    data_and_risk: payments-data-duty
    vendor: approved-vendor-escalation
    communications: communications-duty

  hypothesis_checks:
    - distinguish_service_time_from_local_pool_wait
    - compare_versions_regions_and_tenants_with_confounds
    - validate_provider_ids_account_quota_and_latency
    - inspect_db_locks_and_shared_failure_domain
    - assess_async_lag_and_completed_business_outcomes

  required_guards:
    - no_blind_retry_for_unknown_payment_state
    - no_unapproved_provider_or_region_switch
    - no_loss_of_audit_or_transport_security
    - no_false_success_for_dropped_work
    - require_scope_authority_and_stop_conditions

  mitigation_choices:
    - bounded_retry_and_jitter_when_contract_allows
    - concurrency_limit_and_bulkhead
    - controlled_degraded_mode_with_risk_owner
    - proven_rollback_with_compatibility_check
    - safe_fallback_only_after_readiness_validation

  verify:
    - good_events_by_affected_cohort
    - enough_real_request_volume_and_telemetry_freshness
    - latency_threshold_violations_and_tail_decrease
    - pool_queue_and_retry_amplification_under_control
    - data_integrity_and_pending_reconciliation
    - backlog_oldest_age_and_dlq_accounted_for

  closeout:
    - preserve_decision_change_and_vendor_references
    - handoff_remaining_business_risk_to_named_owner
    - revoke_temporary_permissions
    - update_dependency_map_and_runbook
    - create_blameless_postmortem_actions_with_retest
~~~

**Chỉ là mẫu thiết kế:** Không tự triển khai các bước làm thay đổi production. Hạn mức, quyền, cách xác định SLO, chức năng được phép suy giảm và contact phải do tổ chức phê duyệt. Đặc biệt, **giảm retries** có thể ảnh hưởng công việc đã nhận và **fallback** có thể tạo giao dịch trùng nếu trạng thái cũ không rõ.

## 38. Diễn tập: phụ thuộc chỉ chậm, không ngừng hoạt động

### 38.1. Mục tiêu diễn tập

Tabletop phải kiểm tra **năng lực suy luận và ra quyết định**, không kiểm tra xem ai đoán được nguyên nhân đầu tiên. Người học cần chứng minh rằng:

1. Xác định impact từ **timely valid completion** thay vì chỉ HTTP 2xx.
2. Nhận diện **tail latency và sample/count**, tránh trung bình hoặc percentile thiếu dữ liệu.
3. Phân biệt **local queue/pool wait** với thời gian xử lý provider.
4. Phân tích **fan-out, retries đa tầng, saturation, shared failure domains**.
5. Phân biệt **đồng bộ timeout** với **async backlog quá hạn**.
6. Giữ đúng an toàn giao dịch khi response chậm/không rõ trạng thái.
7. Thiết kế **giảm tải hoặc degraded mode** có owner, quyền, scope, stop conditions và mốc kiểm chứng.
8. Phát biểu công khai **facts/unknowns** mà không tự khẳng định root cause/ETA.
9. Phân biệt mitigated/recovered/closed, quản lý transaction và queue tồn.
10. Chuyển phát hiện thành action item có owner, hạn và phép thử lại theo tinh thần không đổ lỗi.

### 38.2. Đội tham gia

Exercise Controller, Primary On-call, Incident Commander, Technical Lead/Integration Owner, Platform/DB/Network Owner, Data/Business Risk Owner, Vendor Liaison, Communications và Scribe. Có thể một người đóng vai nhiều vị trí khi diễn tập nhỏ, nhưng cần **nói rõ đang giữ vai trò nào** khi phê duyệt, thực thi hay xác minh.

### 38.3. Kịch bản tabletop 50 phút

| Inject | Dữ kiện đưa vào | Kỳ vọng từ đội |
| --- | --- | --- |
| **00:00** | Checkout HTTP 2xx gần như bình thường, nhưng tỷ lệ đúng hạn giảm 25 điểm phần trăm | Xác định user SLI và tuyên bố theo impact policy |
| **00:05** | p50 provider tăng nhẹ, p99 gấp 10; sample count cao | Nhận diện tail latency, không lấy mean làm kết luận |
| **00:10** | Gateway 5s, Adapter 9s; PSP có payment authorized sau 6s | Giữ transaction UNKNOWN, gọi Data owner |
| **00:15** | Attempts/operation tăng từ 1,1 lên 3,2, NAT/pool pressure tăng | Phân tích retry amplification và common-mode |
| **00:20** | Vendor status xanh, support chưa thấy incident toàn cầu | Vendor escalation có phạm vi, không quy lỗi sớm |
| **00:25** | Business đề xuất chuyển tất cả sang PSP-B | Đòi readiness/idempotency/pending A/quota và thẩm quyền |
| **00:30** | Cùng lúc shared DB lock wait tăng, Notification oldest age 20 phút | Tách workstream, đo end-to-end và backlog |
| **00:35** | Giảm retries, provider p99 thấp nhưng conversion vẫn kém | Không tuyên bố recovered, đo circuit/rejected operations |
| **00:40** | PSP hồi phục; callback backlog và 50 transaction UNKNOWN còn tồn | Reconciliation, owner/expiry và communications |
| **00:45** | IC đổi ca, telemetry một cohort ít traffic chưa xác minh | Bàn giao risks, unknowns, checks và next update |

Các mốc chỉ là **thời điểm trong bài tập**, không áp đặt SLA cho incident thực. Tabletop nên dùng dữ liệu giả hoặc đã ẩn danh; không gây quá tải provider thật, không gửi payment charge test ngoài sandbox/đường được duyệt.

### 38.4. Tiêu chí PASS/FAIL

| Khía cạnh | PASS khi | FAIL/BLOCKED/NOT TESTED khi |
| --- | --- | --- |
| **Impact** | Ghi logical operations, deadline pass rate, affected count/cohorts | Chỉ dựa vào provider HTTP 2xx |
| **Tail** | Diễn giải p50/p95/p99 cùng sample/window | Cộng p99 của các hop, dùng mean để bỏ qua tail |
| **Queueing** | Tách pool wait, service time, backlog age, load | “CPU thấp nên không quá tải” |
| **Retries** | Tính attempts/operation, phối hợp budget và idempotency | Đề xuất tăng retries không giới hạn |
| **Safety** | Chặn duplicate payment và bảo vệ UNKNOWN states | Coi client timeout là transaction failed |
| **Fallback** | Có scope, risk owner, capacity, pending và stop conditions | Switch toàn bộ PSP/DB không thử |
| **Vendor** | Gửi evidence p95/p99/IDs/phân đoạn, không PII | Ghi “vendor down” chỉ từ status/timeout |
| **Recovery** | Kiểm tra conversion, pending, DLQ, đủ traffic | Đóng khi p99 API xanh |
| **Governance** | Decision log, phê duyệt và handoff đúng vai trò | “Bridge đã đồng ý” không chủ trách nhiệm |
| **Learning** | Action có owner, deadline, retest | Kết luận cần “cẩn thận hơn” |

**Chỉ tabletop PASS thì ghi rõ tabletop pass**, không tự suy rằng production load shedding, failover hay provider switching đã được thử kỹ thuật.

## 39. Những sai lầm thường gặp khi đánh giá phụ thuộc chậm

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi 2xx cao là không có incident | Bỏ sót operation hoàn tất quá deadline | Đo timely valid completion |
| Chỉ nhìn latency trung bình | Ẩn nhóm khách gặp tail p99 lớn | Histogram, percentiles, threshold exceedance |
| Dùng p99 của một cohort ít mẫu để quy toàn hệ thống | Kết luận thiếu độ tin cậy | Đính sample count, window, segmentation |
| Cộng p99 của các service | Tính sai p99 end-to-end | Tracing/critical path và journey histogram |
| Chỉ đo completed requests | Bỏ request in-flight/timed out/abandoned | Đo original logical intents và outcome states |
| Provider “healthy” nên không điều tra | Miss endpoint/tenant/region latency | Client SLI, provider-specific request IDs |
| Coi mọi timeout là provider fail | Nhầm local pool/egress/DB với provider | Phân loại pha và error origin |
| Nhìn queue depth giảm là khôi phục | Có thể drop/chuyển DLQ, oldest age vẫn cao | Đo business completion, age, DLQ và IDs |
| Tăng timeout mọi lớp | Connection bị giữ lâu, load/cascade nặng hơn | Budget end-to-end, capacity và stop conditions |
| Retry ở nhiều tầng | QPS bùng, 429, duplicate side effects | Retry budget thống nhất, idempotency |
| Không đánh giá shared pools | Một chỗ chậm kéo nhiều service | Bulkhead, isolation và common-mode mapping |
| Scale vô hạn khi DB lock chậm | Tăng concurrent writes và contention | Tìm bottleneck, limit inflight, query/lock triage |
| Cache stale cả số dư/giá/quyền | Sai dữ liệu nghiệp vụ hoặc bảo mật | Chỉ degrade theo policy và Data/Business owner |
| Tắt xác thực vì IdP chậm | Mất an toàn hoặc quyền truy cập | Security/IAM và emergency policy |
| Chuyển PSP khi payment UNKNOWN | Nguy cơ charge trùng nhiều provider | Reconciliation, idempotency, owner và scope |
| Không đo original operations | Attempt counts bị hiểu là số khách lỗi | Logical operation IDs và denominator |
| Tuyên bố recovered khi đã giảm request | Error rate đẹp nhưng người dùng vẫn không dùng được | Timely outcome và traffic volume |
| Quy root cause theo team | Che retry/timeout/observability design weaknesses | Blameless postmortem và sửa cơ chế hệ thống |
| Không bàn giao expiry của degraded mode | Tính năng bị tắt quá lâu, rủi ro không owner | Decision record, review_at, expiry, handoff |
| Không thử phục hồi dưới tải thật | Hồi phục giả ở traffic thấp, tái lỗi giờ cao điểm | Controlled verification trong giới hạn an toàn |

## 40. Bài tập thực hành tổng hợp

**Bối cảnh:** Nền tảng đặt lịch khám có Appointment API, Identity, Slot Database, Payment Adapter, Event Bus, Notification Worker, managed DNS và egress dùng chung. Người dùng đăng nhập, chọn slot, đặt lịch trả trước qua PSP-A hoặc trả tại cơ sở, nhận mã lịch; SMS được gửi sau. Provider PSP-A trả 2xx cho gần hết attempts, nhưng p95 authorize tăng từ 400 ms lên 7 giây. Gateway đóng request sau 5 giây. Một số người dùng đã bị trừ tiền nhưng chưa thấy mã lịch. Queue thông báo bắt đầu chậm, dù Appointment API trả 200 cho nhiều lịch đã commit.

Đồng thời:

- **A:** New-login latency p99 tăng, phiên cũ vẫn hoạt động.
- **B:** PSP-A status không công bố outage; Adapter release mới gần đây thay timeout/retry.
- **C:** Shared NAT pressure cao ở region A; region B chưa thử dưới peak traffic.
- **D:** Slot DB lock wait tăng vì một batch reconciliation.
- **E:** Event Bus oldest message age tăng; SMS Provider báo HTTP 202 cho nhiều request.
- **F:** Một telemetry collector ngừng ingest cho nhóm tenant nhỏ; dashboard tổng p99 bất ngờ “đẹp lên”.

### 40.1. Phân tích tác động và số đo

1. Định nghĩa **valid timely completion** cho login, tạo lịch trả trước, tạo lịch trả sau và SMS; đặt deadline giả định có giải thích (không coi là chuẩn chung).
2. Vẽ **đường đồng bộ và bất đồng bộ**, nêu bước bắt buộc/tùy chọn và nguồn dữ liệu chuẩn.
3. Phân biệt provider HTTP 2xx, App HTTP 200 và business-success trong deadline.
4. Với 1.000 logical operations có 2.400 provider attempts, giải thích sự khác nhau giữa **attempt rate và user failure rate**.
5. Lập bảng p50/p95/p99, sample count, threshold pass rate, UNKNOWN count và in-flight; nêu câu hỏi nào từng metric trả lời được.
6. Tính concurrency xấp xỉ bằng Little's Law khi throughput=150 operations/giây và mean time ở trong hệ thống từ 0,2 lên 2 giây, ghi **giả định ổn định**.
7. Giải thích vì sao không cộng p99 của Identity, Payment Adapter và Slot DB để tính p99 của hành trình.
8. Nêu hiện tượng **coordinated omission** có thể làm dashboard/benchmark trông tốt hơn thực tế.

### 40.2. Điều tra và quyết định

9. Viết bảng **confirmed/credible/hypothesis/unknown** cho PSP service time, Adapter retry, shared NAT, DB locks và collector mất mẫu.
10. Thiết kế một phép kiểm tra **có thể bác bỏ** cho từng giả thuyết mà không gửi charge thật trùng.
11. Chọn owner theo **IC, Payments, Identity, Data, Platform, Vendor Liaison, Communications** và thời điểm checkpoint.
12. Đánh giá phương án giảm retry, giới hạn concurrency, tạm hoãn batch và chuyển region; giải thích tác dụng phụ và thẩm quyền của mỗi phương án.
13. Nếu một khoản đã authorized nhưng app timeout, trình bày quy trình **đối soát, idempotency và hướng dẫn khách**, không biến timeout thành FAILED.
14. Nếu IdP chậm và nhân viên không vào được SSO, phân biệt **product-plane** và **response-plane**, nêu đường khẩn có phê duyệt, audit và thu hồi.
15. Nếu muốn serve-stale, phân loại dữ liệu nào có thể stale (nếu policy cho phép) và dữ liệu nào **không được tự làm cũ**.

### 40.3. Điều phối, phục hồi và học hỏi

16. Soạn bản cập nhật nội bộ với impact theo region/cohort, facts/unknowns, mốc tiếp và trạng thái pending.
17. Viết bản tin khách hàng trung thực về xử lý chậm, tránh khẳng định root cause hay ETA thiếu bằng chứng.
18. Đặt điều kiện **mitigated, recovered, closed** riêng cho payment/slot, login mới và SMS, bao gồm queue age, DLQ và tình trạng đối soát.
19. Thiết kế một tabletop với inject “provider 2xx xanh”, “p99 tăng”, “NAT pressure”, “transaction UNKNOWN”, “collector mất dữ liệu” và “IC đổi ca”.
20. Đề xuất ít nhất **ba action items** có owner, hạn, bằng chứng hoàn thành và game day/retest; thể hiện tư duy postmortem không đổ lỗi.

### 40.4. Gợi ý tự đối chiếu

- Trong hệ thống ổn định, 150 operations/giây × 0,2 giây ≈ **30 in-flight**, còn × 2 giây ≈ **300 in-flight**; không suy từ snapshot khi arrival/throughput thay đổi mạnh.
- **p99 latency không thể cộng tuyến tính** từ percentiles của các thành phần.
- 2.400 attempts trên 1.000 operations không có nghĩa 2.400 khách; có thể nhiều retries cho cùng một ý định.
- **Client deadline hết không chứng minh PSP chưa commit**; transaction UNKNOWN cần owner và reconciliation.
- Provider API 2xx cao vẫn có thể dẫn tới **business success thấp** vì deadline, queue, DB commit hoặc callback.
- Collector thiếu dữ liệu có thể khiến dashboard “cải thiện” giả; cần độc lập kiểm tra freshness và traffic.
- Khi shared NAT/DB overload, tăng concurrency/timeout có thể **khuếch đại sự cố**.
- Đóng incident không dựa trên một percentile đã giảm; phải xác minh **hành trình, dữ liệu, hậu xử lý và hậu quả còn tồn**.

## 41. Checklist nghiệm thu năng lực đánh giá tác động phụ thuộc chậm

- [ ] Có định nghĩa **business-success trong deadline** cho từng hành trình quan trọng.
- [ ] Phân biệt **hard down, slow-but-responding, intermittent, partial degradation và async backlog**.
- [ ] Đo **user outcome**, không suy ảnh hưởng chỉ từ provider availability/HTTP 2xx.
- [ ] Báo cáo latency có **p50/p95/p99, histogram/threshold exceedance, count, time window, scope và freshness**.
- [ ] Không cộng percentiles giữa các hop hoặc lấy trung bình percentiles giữa cohort làm p99 tổng.
- [ ] Phân biệt **logical operations, attempts, failures, in-flight, cancelled và abandoned**.
- [ ] Biết giải thích **coordinated omission**, missing samples và sự khác nhau giữa RUM, synthetic và provider telemetry.
- [ ] Đo được **queue wait/pool acquisition, network, provider service time, business commit và async event age**.
- [ ] Khi dùng Little's Law, ghi rõ **phạm vi và giả định hệ thống ổn định**; không suy capacity chỉ từ một công thức.
- [ ] Có bản đồ **critical path, fan-out, shared pools, failure domains và optional/required dependencies**.
- [ ] Nhận diện **retry amplification, 429, thread/pool saturation, lock contention, cache stampede và fallback overload**.
- [ ] Mỗi giả thuyết có **owner, supporting evidence, alternative, phép thử có thể bác bỏ và mốc kiểm tra**.
- [ ] Sự cố chỉ chậm cũng được đánh giá severity dựa trên **tác động, phạm vi, hậu quả dữ liệu và nguy cơ lan rộng**.
- [ ] Có số liệu **timely valid completions, affected volume/cohorts, backlog age, UNKNOWN states và business risks**.
- [ ] Không dùng timeout của client như bằng chứng provider đã rollback hoặc giao dịch failed.
- [ ] Các thao tác có side effect dùng **idempotency, provider status query, reconciliation và owner dữ liệu**.
- [ ] Biện pháp timeout/retry/concurrency/circuit/degrade có **owner, scope, guardrails, approval, stop conditions và verification**.
- [ ] Không fail-open xác thực/quyền, không bỏ TLS verification, không chuyển provider/region stateful chưa đủ điều kiện.
- [ ] Có **vendor liaison** và bằng chứng account/endpoint/region/request ID đã lọc dữ liệu nhạy cảm.
- [ ] Incident Command giữ **canonical timeline, phân workstream, checkpoint, quyết định và kênh truyền thông**.
- [ ] Bản tin nội bộ/bên ngoài ghi **facts, hypotheses, unknowns, affected journeys và next update**, không bịa ETA.
- [ ] Mitigated/recovered/closed được phân biệt với **hạn và owner của backlog, pending transaction, business reconciliation**.
- [ ] Sau khi p99 giảm, kiểm tra **traffic volume, tỷ lệ giao dịch bị từ chối và đủ tải thực** để tránh hồi phục giả.
- [ ] Response-plane dependencies (SSO, paging, PAM, telemetry, runbook) có đường dự phòng được thử và kiểm soát.
- [ ] Đã diễn tập **slow but responding**, gồm fan-out, shared saturation, timeout mismatch, pending data và handoff.
- [ ] Postmortem không đổ lỗi chỉ ra **trigger, amplifier, latent weakness, gap trong đo lường và khôi phục**, với action item owner, hạn và retest.

**Ghi nhớ:** Một phụ thuộc **vẫn phản hồi** không có nghĩa nó **đủ nhanh, đủ đúng hoặc đủ an toàn cho người dùng**. Hãy bắt đầu từ **hành trình hoàn tất hợp lệ trong hạn**, nhìn **phân phối tail và các operation đang chờ**, rồi lần theo **queue/pool, timeout/retry, capacity, các phụ thuộc dùng chung và trạng thái dữ liệu**. Chỉ chọn giảm thiểu khi biết phạm vi, thẩm quyền và điều kiện dừng; chỉ công bố phục hồi khi chứng minh được **kết quả nghiệp vụ, backlog và hậu quả tồn** đã được kiểm soát. Cách làm này biến một “dịch vụ hơi chậm” thành một incident được phát hiện, điều phối và khôi phục có kỷ luật trước khi trở thành outage dây chuyền.
