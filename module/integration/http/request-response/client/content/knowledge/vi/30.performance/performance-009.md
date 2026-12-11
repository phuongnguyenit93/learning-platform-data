# Đánh giá tải đột biến và thời gian phục hồi sau quá tải

Một dịch vụ tích hợp xử lý ổn định 200 yêu cầu/giây. Trong đợt khuyến mại, lưu lượng tăng lên 1.200 yêu cầu/giây trong 30 giây. HTTP client dùng connection pool giới hạn, phía đối tác đáp ứng chậm hơn, các lời gọi bắt đầu timeout. Retry tự động khiến một yêu cầu nghiệp vụ tạo ba HTTP attempts. Khi lưu lượng đầu vào trở lại 200 yêu cầu/giây, độ trễ vẫn cao thêm nhiều phút vì hàng đợi chưa thoát, pool bị chiếm bởi các requests đã quá deadline và circuit breaker mở/đóng liên tục. Nếu chỉ đo throughput cực đại, bài kiểm thử có thể kết luận sai rằng hệ thống “chịu tải tốt”.

**Khả năng chịu tải đột biến (spike tolerance)** và **khả năng phục hồi sau quá tải (overload recovery)** là hai thuộc tính riêng biệt. Một HTTP client tin cậy không nhất thiết hoàn thành mọi request khi nhu cầu vượt công suất; nó phải **giới hạn tài nguyên, từ chối tải có kiểm soát, giữ deadline, tránh khuếch đại retry và quay về trạng thái ổn định trong thời gian chấp nhận được**.

Bài thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI, headers, method và response tới authentication, timeout, retry, connection pooling, observability và kiểm thử mạng bất thường, với JDK `HttpClient`, Spring `RestClient`/`WebClient` cùng các transport liên quan. Bài tập trung cách thiết kế và đo một thí nghiệm tải đột biến có thể tái lập; không chỉ liệt kê công cụ benchmark hoặc tối ưu một tham số pool.

> **Kết luận định hướng:** Chỉ số “có bao nhiêu requests/giây đã hoàn tất” là chưa đủ. Cần quan sát đồng thời **nhu cầu đầu vào, kết quả người dùng, HTTP attempts, tail latency, queue/pool saturation, tỷ lệ bị từ chối, retry amplification và thời gian hệ thống trở về ngưỡng ổn định**.

## 1. Phân biệt throughput, tải đề nghị và công suất thật

Các thuật ngữ phải được định nghĩa trước khi chạy test:

| Thuật ngữ | Nghĩa trong bài | Dễ nhầm với |
| --- | --- | --- |
| **Offered load** | Tốc độ mà bộ sinh tải **cố gắng gửi** logical operations | Throughput server hoàn thành |
| **Arrival rate** | Tốc độ requests/operations thực sự đến ranh giới đang đo | Tốc độ theo kế hoạch của load generator |
| **Achieved throughput** | Số operations hoàn tất mỗi giây tại ranh giới đánh giá | Số HTTP attempts phát ra |
| **Goodput** | Số operations hoàn tất **đúng và kịp deadline** mỗi giây | Tổng completions kể cả lỗi/trễ |
| **HTTP attempt rate** | Tổng số requests thực gửi tới upstream, gồm retries | Logical request rate |
| **Concurrency / in-flight** | Số operations đang hoạt động | Số connections trong pool |
| **Backlog/queue depth** | Số công việc đang chờ được xử lý/gửi | Số requests hoàn tất |
| **Latency p95/p99** | Phân vị độ trễ trong tập mẫu được xác định rõ | Trung bình hoặc max |
| **Recovery time** | Thời gian trở lại **và duy trì** các tiêu chí ổn định sau overload | Thời điểm load generator ngừng tăng tải |

Ví dụ 500 logical operations/giây, trung bình 2,4 HTTP attempts cho mỗi operation có thể tạo **1.200 outbound HTTP attempts/giây**. Nếu chỉ xem “requests đến service”, sẽ đánh giá thấp tải thật tới pool và đối tác.

### 1.1. Logical operation và HTTP attempt

```mermaid
flowchart LR
    A["Caller: 1 logical operation"] --> B["Client adapter"]
    B --> C["Attempt 1: HTTP 503"]
    C --> D["Retry policy + backoff"]
    D --> E["Attempt 2: timeout"]
    E --> F["Retry policy + budget check"]
    F --> G["Attempt 3: HTTP 200"]
    G --> H["1 successful operation"]
```

Một logical operation thành công sau ba attempts **không** xóa lỗi của hai attempts trước: phía upstream đã chịu ba lượt xử lý và client giữ tài nguyên/độ trễ cho cả quá trình. Cần số liệu **attempt-level** lẫn **operation-level**.

### 1.2. Open-loop và closed-loop load generation

- **Open-loop / arrival-rate-based:** bộ sinh tải chủ động lập lịch arrivals theo tốc độ mục tiêu, không chờ request trước hoàn tất để quyết định khi nào tạo request tiếp theo. Hữu ích cho đợt tăng lưu lượng bất ngờ trong thực tế.
- **Closed-loop / fixed virtual users:** mỗi user thường gửi yêu cầu tiếp theo sau khi hoàn tất yêu cầu trước (cộng think time). Khi hệ thống chậm, tốc độ phát sinh request tự giảm; test có thể **che mất** sức ép thực tế của spike.

Ví dụ 100 virtual users với độ trễ từ 100 ms tăng lên 2 giây có thể khiến request rate giảm mạnh dù số users không đổi. Khi mục tiêu là “từ 200 lên 1.200 requests/giây trong 10 giây”, **arrival-rate model** thường phản ánh câu hỏi tốt hơn.

Không có model nào đúng cho mọi nghiệp vụ: hệ thống có người dùng tương tác với think time thực có thể cần closed workload; webhook, batch jobs và message consumers có thể tạo arrivals gần open-loop. Nêu rõ model, không chỉ ghi “1.000 users”.

## 2. Định nghĩa spike và hồi phục bằng mốc thời gian

Giả sử nhu cầu hợp lệ ở mức nền là 200 ops/s, bước tăng lên 1.200 ops/s trong 30 giây, sau đó quay lại 200 ops/s.

```text
Offered logical operations / second
1200           +-------------------------+
               |       Spike phase       |
 200 ---------+                           +--------------------
       baseline   surge starts        surge ends    recovery
                t1                   t2           t3
                                                     |
                                                     stable again
```

Chia thí nghiệm thành:

1. **Warm-up:** khởi tạo JVM/JIT, caches, connections và exporters trong giới hạn đã đặt; không trộn vào latency chính nếu thiết kế đo steady state.
2. **Baseline:** tải nền đủ lâu để có mốc so sánh ổn định.
3. **Spike:** tăng arrivals theo bước hoặc tốc độ ramp định nghĩa sẵn.
4. **Overload hold:** giữ mức tải cao, quan sát saturation, rejection và retry amplification.
5. **Recovery:** trả offered load về nền, tiếp tục thu telemetry cho tới khi ổn định bền vững.
6. **Cool-down/cleanup:** chờ terminal requests, dừng load generator/stub và xác nhận không có background tasks tồn đọng.

### 2.1. Định nghĩa Time To Recover (TTR) có thể kiểm chứng

Đặt `t₂` là thời điểm **offered load đã giảm về mức nền** (được đo từ nguồn phát, không lấy thời điểm server bắt đầu thấy ít requests). Đặt điều kiện hồi phục `R(t)` là đồng thời:

- Goodput đạt ít nhất ngưỡng đã định cho offered baseline, với error/rejection rate chấp nhận được.
- p95 hoặc p99 **end-to-end operation latency** trở lại dưới giới hạn.
- Queue depth và pending pool acquisitions trở lại mức nền/giới hạn cho phép.
- In-flight operations ổn định; không còn xu hướng tăng.
- Retry amplification và circuit state ổn định theo chính sách.

Chọn cửa sổ ổn định liên tục `W`, ví dụ 30 giây. Khi đó:

\[
t_{\mathrm{recover}}
= \inf\left\{t \ge t_2 :
R(u)\ \text{đúng liên tục trong }[t,t+W]\right\}
\]

\[
\mathrm{TTR}=t_{\mathrm{recover}}-t_2
\]

**TTR phải được báo cùng cửa sổ W và định nghĩa R.** Một p95 tốt trong một giây rồi xấu trở lại không phải là hồi phục. Nếu hệ thống không hồi phục trong giới hạn quan sát, ghi **TTR chưa đạt / censored at test end**, không gán bằng 0 hoặc “5 phút vì hết test”.

### 2.2. Ví dụ điều kiện chấp nhận có thể đổi theo SLO

| Thuộc tính | Baseline ví dụ | Spike cho phép | Hồi phục cần đạt |
| --- | --- | --- | --- |
| Offered load | 200 ops/s | 1.200 ops/s x 30 s | Quay lại 200 ops/s |
| Operation p95 | ≤ 250 ms | Có thể tăng, có giới hạn hard deadline | ≤ 300 ms liên tục 30 s |
| Operation success | ≥ 99,9% | Controlled shedding có thể được chấp nhận theo policy | ≥ 99,5% liên tục 30 s |
| Queue depth | ≤ 100 | Không vượt bounded limit | ≤ 100 liên tục 30 s |
| Pending pool acquisition | Gần 0 | Có thể tăng nhưng bị bound | Trở lại gần 0 |
| Retry amplification | Gần 1 | Không vượt retry budget | ≤ 1,1 trong cửa sổ 30 s |
| TTR | Không áp dụng | Bắt đầu tính khi trở về nền | ≤ 90 s, nếu SLO chọn vậy |

**Mọi con số là fixture giả định**, không phải định mức cho mọi hệ thống. Thay bằng SLA, user deadlines, partner rate limits và cost constraints thực. Với nghiệp vụ ưu tiên tính toàn vẹn, shedding ở spike có thể an toàn hơn cố giữ 100% success bằng queue vô hạn.

## 3. Mô hình hàng đợi: tải vượt công suất tạo “nợ xử lý”

Định nghĩa:

- `λ`: tốc độ công việc đến (logical operations/s hoặc attempts/s, phải nhất quán).
- `μ`: tốc độ có thể hoàn thành/bảo vệ theo cùng đơn vị.
- `Q(t)`: số công việc đang chờ.

Trong mô hình xấp xỉ **không admission control, không drop, không deadline expiry**, nếu `λ > μ`:

\[
\frac{dQ}{dt}\ \approx\ \lambda-\mu
\]

Ví dụ `λ = 1.200` ops/s, `μ = 700` ops/s trong 20 giây:

\[
\Delta Q \approx (1200-700)\times20=10\,000
\]

Sau spike, nếu arrivals còn 200 ops/s và công suất giữ 700 ops/s, backlog 10.000 jobs cần xấp xỉ:

\[
T_{\mathrm{drain}} \approx
\frac{10\,000}{700-200}=20\ \text{giây}
\]

Đây chỉ là **mô hình lý tưởng**. Trong thực tế:

- Requests có timeout/cancel, bị shed hoặc retry.
- Công suất `μ` có thể giảm khi pool/thread/GC/remote server bão hòa.
- Queue có thể bị giới hạn và từ chối requests.
- Fairness, priority và deadlines thay đổi thời gian drain.
- Remote server có thể vẫn xử lý những requests phía client đã hủy.

Mục tiêu không phải giữ mọi request trong queue; đó là đảm bảo **bounded memory và bounded waiting time** để không tích lũy công việc đã hết giá trị.

### 3.1. Little's Law chỉ áp dụng đúng bối cảnh

Ở trạng thái ổn định, với hệ thống đo thống nhất:

\[
L=\lambda W
\]

Trong đó `L` là số công việc trung bình trong hệ thống, `λ` là throughput/arrival rate ổn định và `W` là thời gian trung bình ở hệ thống. Nếu 500 requests/s và trung bình 100 ms:

\[
L = 500\times0.1=50
\]

Tức khoảng 50 requests đồng thời **trong hệ thống đo**, không nhất thiết là 50 TCP connections. Khi spike/queue tăng chưa ổn định, không lấy `L=λW` một cách máy móc cho từng giây để “dự báo” backlog.

### 3.2. Concurrency cap và max pending queue là hai núm khác nhau

| Cơ chế | Giới hạn | Điều gì xảy ra khi đầy? |
| --- | --- | --- |
| Max active connections | Số sockets/connections HTTP transport quản lý | Acquire pending/fail theo transport |
| HTTP/2 stream limit | Số concurrent streams/connection | Chờ stream hoặc tạo thêm connections theo policy |
| Semaphore/bulkhead | Số logical operations được phép chạy | Immediate rejection hoặc timed acquisition |
| Executor thread pool | Số blocking workers | Task queue/rejection |
| Pending acquisition queue | Số operations đợi connection | Acquire timeout/reject |
| Request/deadline | Thời gian một request còn có giá trị | Timeout/cancel; phải cleanup |
| Rate limiter | Tốc độ request/attempts được phép | Delay/reject theo contract |

Một HTTP/2 connection có thể chứa nhiều concurrent streams; **“số connections” không bằng “số requests song song”**. Ngược lại, một blocking RestClient call có thể giữ thread suốt lúc chờ, dù socket được reuse.

## 4. Xác định câu hỏi thí nghiệm trước khi chọn công cụ

Một thiết kế kiểm thử tốt nêu rõ:

1. **Ranh giới đo:** HTTP client adapter, một service nhận inbound requests, hay upstream giả?
2. **Mẫu công việc:** 100% GET, hay 90% GET/10% POST? Body sizes và phân phối paths?
3. **Auth/tenant:** một token synthetic hay nhiều tenants đã cô lập? Có shared cache không?
4. **Load model:** open-loop arrivals hay closed-loop users?
5. **SLO:** p95/p99, error budget, max in-flight, max queue, TTR.
6. **Failure mode:** tăng latency, HTTP 429/503, TCP reset, handshake failure hay capacity throttling?
7. **Client config:** connection pool, timeouts, retry/backoff, redirect, TLS/proxy.
8. **Upstream capacity:** được giới hạn giả lập ra sao và quan sát ở đâu?
9. **Không gian an toàn:** localhost/staging được cấp phép, không bắn spike vào partner production ngoài thỏa thuận.
10. **Kiểm soát nhiễu:** warm-up, shared CI load, CPU/RAM/GC, recorder overhead, load generator saturation.

Một kết quả “hệ thống chịu được 10.000 RPS” không có ý nghĩa nếu không nêu method mix, body sizes, upstream response profile, latency/error distribution và tài nguyên. Cũng không so sánh hai lần chạy khi một lần HTTP/1.1 còn lần kia HTTP/2 hoặc pool settings khác nhau.

### 4.1. Hồ sơ workload minh họa

```yaml
experiment: outbound-orders-spike
environment: isolated-staging
generator: open-loop-arrival-rate
target: application-ingress
baseline:
  arrival_rate_per_sec: 200
  duration_seconds: 120
spike:
  arrival_rate_per_sec: 1200
  duration_seconds: 30
recovery:
  arrival_rate_per_sec: 200
  observation_seconds: 180
mix:
  GET_/orders/{id}: 0.95
  GET_/catalog/{id}: 0.05
upstream_stub:
  fixed_service_time_ms: 80
  overload_policy: bounded_concurrency_and_503
success_rule:
  recovery_window_seconds: 30
  recovery_operation_p95_ms: 300
  recovery_max_error_fraction: 0.005
  recovery_max_queue_depth: 100
  recovery_ttr_seconds: 90
```

Đây là **spec test minh họa**, không phải cấu hình có thể nạp trực tiếp vào k6/Gatling. Luôn ghi version của client/transport, CPU limits, heap, max connections, max pending, retry policy và sampling khi lưu kết quả.

## 5. Các dạng tải cần chạy, không chỉ một spike

| Profile | Hình dạng | Mục đích |
| --- | --- | --- |
| Steady-state baseline | Ổn định tại tải nền | Hiệu chuẩn công suất, độ trễ, resources |
| Ramp-up | Tăng dần theo từng mức | Tìm knee-point/saturation threshold |
| **Step spike** | Nhảy tức thời từ baseline lên N lần | Kiểm tra admission control và tail latency |
| Burst train | Nhiều đợt ngắn lặp lại | Phát hiện backlog tích lũy giữa bursts |
| Spike + degraded upstream | Tải tăng khi upstream chậm/503 | Kiểm tra retry amplification, pool saturation |
| Spike + cancellation | Caller deadlines ngắn hơn thời gian queue | Kiểm tra dead-work cleanup |
| Sudden return to baseline | Hạ tải đột ngột | Đo TTR, queue drain và hysteresis |
| Soak sau spike | Giữ baseline lâu hơn | Tìm memory/thread/socket leaks, stale breaker state |
| Cold-start spike | Không warm-up trước surge | Đánh giá first-connection/DNS/JIT/scale-up |

Không dùng một spike 5 giây rồi coi là đủ: có cơ chế chỉ kích hoạt sau vài chục giây (pool eviction, circuit breaker windows, GC), và hồi phục có thể chậm hơn cả thời gian surge.

### 5.1. Phân phối request thực tế quan trọng

Khác biệt giữa:

- 1.000 GET/s tới cùng một URI với cache hit 99%, và
- 1.000 GET/s tới 1.000 resource IDs, mọi response phải gọi partner,

có thể lớn hơn khác biệt giữa hai HTTP libraries. Phải ghi rõ cache hit/miss, payload size, compression, idempotency, body replayability và response status mix. Với authenticated API, không dùng chung token/tenant sai phạm vi chỉ để cải thiện cache hit rate.

## 6. Tạo arrival-rate spike với k6

Trong test HTTP-level từ phía caller đến application gateway, một bộ sinh tải như **k6** có thể tạo workload theo arrival-rate. K6 `ramping-arrival-rate` điều khiển số iterations được lên lịch bắt đầu theo thời gian, không phải cố giữ cố định số users. Một iteration có thể gồm một HTTP operation; nếu kịch bản nhiều calls/iteration, không được đồng nhất iterations/s với logical operations/s.

### 6.1. Kịch bản JavaScript minh họa

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const accepted = new Counter('logical_accepted');
const rejected = new Counter('logical_rejected');

export const options = {
  scenarios: {
    orders_spike: {
      executor: 'ramping-arrival-rate',
      startRate: 200,
      timeUnit: '1s',
      preAllocatedVUs: 600,
      maxVUs: 2000,
      stages: [
        { duration: '2m',  target: 200 },
        { duration: '1s',  target: 1200 },
        { duration: '30s', target: 1200 },
        { duration: '1s',  target: 200 },
        { duration: '3m',  target: 200 },
      ],
      gracefulStop: '30s',
    },
  },
  thresholds: {
    dropped_iterations: ['count==0'],
  },
};

const BASE = __ENV.BASE_URL;
const approvedLoopback =
  /^http:\/\/127\.0\.0\.1:[0-9]+$/.test(BASE || '');
const approvedStaging = BASE === 'https://staging.example.test';
if (!approvedLoopback && !approvedStaging) {
  throw new Error('Use only an approved local/staging target');
}

export default function () {
  // Bounded synthetic resource set; no production IDs/credentials.
  const id = 1 + ((__VU * 131 + __ITER * 17) % 1000);
  const res = http.get(`${BASE}/v1/orders/${id}`, {
    headers: {
      Accept: 'application/json',
      Authorization: 'Bearer synthetic-load-token',
    },
    tags: { endpoint: 'orders-get' },
    timeout: '2s',
    redirects: 0,
  });

  const ok = res.status === 200 &&
             typeof res.body === 'string' && res.body.length > 0;
  const controlledRejection = [429, 503].includes(res.status);
  accepted.add(ok ? 1 : 0);
  rejected.add(controlledRejection ? 1 : 0);
  check(res, {
    'response handled by contract': () => ok || controlledRejection,
  });
}
```

Đây là script minh họa cho ứng dụng nhận HTTP requests. Trong bản thực tế:

- `BASE_URL` phải đến từ môi trường staging hoặc stub được cấp phép, không nhắm partner production. Ví dụ chỉ cho phép URL loopback theo dạng `http://127.0.0.1:<port>` hoặc chính xác hostname staging giả định; thay bằng allowlist thực đã phê duyệt. Không dùng `startsWith(hostname)` để validate origin vì có thể chấp nhận hostname giả mạo có cùng tiền tố. Allowlist trong code không thay chính sách egress/network authorization.
- `429`/`503` là controlled rejection chỉ khi contract cho phép; chúng **không phải operation success**. Counter `accepted` chỉ đếm responses thành công theo định nghĩa ví dụ.
- `check()` và custom counters không thay thế phân tích full error taxonomy và deadlines.
- Đo `dropped_iterations`, CPU, memory, active VUs của generator: nếu không đủ VUs, 1.200 iterations/s kế hoạch chưa chắc được khởi tạo.
- `preAllocatedVUs` và `maxVUs` phải size theo latency thực; VU cap quá thấp làm under-drive target.
- `gracefulStop` cho phép in-flight iterations hoàn tất sau khi scenario scheduling dừng. Dùng mốc phase timestamp thay vì process exit để tính recovery.
- `res.status=0`/network failures cần nhánh phân loại riêng; script chỉ trình bày khung đo.

### 6.2. Phân tích theo phase, không chỉ summary cuối test

Aggregated p95 toàn bộ test không thể trả lời “hồi phục sau bao nhiêu giây”. Cần time series có timestamp và phase annotations:

```text
time_since_start,phase,offered_ops_s,achieved_ops_s,
goodput_ops_s,error_fraction,p95_ms,queue_depth,retry_factor
0..120,baseline,...
120..151,spike,...
151..331,recovery,...
```

Export metrics từ generator, SUT và HTTP client với timestamp nhất quán. Tính TTR từ mốc **offered load giảm về nền** đến khoảng ổn định liên tục, không lấy lần đầu latency thấp hơn threshold.

### 6.3. Load generator có thể là bottleneck

Dấu hiệu: `dropped_iterations > 0`, CPU generator bão hòa, active VUs chạm max, sockets/ports/bandwidth không đủ hoặc arrival scheduling lệch target. Khi đó cân đối VUs, phân tán generators và kiểm soát resource limits; đừng quy mọi throughput thấp cho HTTP client. Không tăng VUs vô hạn ở staging dùng chung.

## 7. Mô phỏng upstream có công suất hữu hạn

Nếu stub luôn trả `200` sau 1 ms trên một máy mạnh, thí nghiệm dễ chỉ benchmark load generator và application route. Để kiểm tra client chịu quá tải, upstream cần **có giới hạn công suất và hành vi bão hòa được định nghĩa trước**.

### 7.1. Thiết kế stub có kiểm soát

```text
Incoming HTTP request
    |
    v
Admission gate: max 40 active upstream operations
    | acquired                      | full
    v                               v
Simulated service time             503 + Retry-After
    |
    v
200 with bounded JSON payload
    |
    v
Release active slot (always, including failure)
```

Stub nên ghi `incoming_requests_total`, `active_requests`, `admission_rejected_total`, request service time, response status, số connections/client disconnections và executor queue depth. **Không để chính stub thành bottleneck không đo được.** Nếu worker pool có task queue vô hạn, overload có thể xảy ra trước admission gate và latency tăng mà không có `503`.

### 7.2. Java HTTP stub đơn giản với Semaphore

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class LimitedPartnerStub implements AutoCloseable {
    private final HttpServer server;
    private final java.util.concurrent.ExecutorService workers;
    private final Semaphore active = new Semaphore(40);
    private final AtomicInteger rejected = new AtomicInteger();

    public LimitedPartnerStub() throws IOException {
        server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0);
        workers = Executors.newFixedThreadPool(96);
        server.setExecutor(workers);
        server.createContext("/v1/orders", this::handle);
    }

    public void start() { server.start(); }
    public int port() { return server.getAddress().getPort(); }
    public int rejectedCount() { return rejected.get(); }

    private void handle(HttpExchange exchange) throws IOException {
        try {
            if (!active.tryAcquire()) {
                rejected.incrementAndGet();
                exchange.getResponseHeaders().add("Retry-After", "1");
                send(exchange, 503, "{\"error\":\"overloaded\"}");
                return;
            }
            try {
                // Bounded, illustrative service latency.
                TimeUnit.MILLISECONDS.sleep(80);
                send(exchange, 200, "{\"id\":\"ord-test-42\"}");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                send(exchange, 503, "{\"error\":\"interrupted\"}");
            } finally {
                active.release();
            }
        } finally {
            exchange.close();
        }
    }

    private static void send(
            HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
            "Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        try (var body = exchange.getResponseBody()) {
            body.write(bytes);
        }
    }

    @Override
    public void close() {
        server.stop(1);
        workers.shutdownNow();
    }
}
```

Đây là **stub tối giản**, không phải benchmark-grade load server. `Executors.newFixedThreadPool(96)` có task queue không giới hạn, nên rất nhiều requests có thể chờ trước khi `handle()` và làm sai số bão hòa. Khi cần số liệu chính thức, thêm bounded executor admission/rejection có phản hồi HTTP xác định hoặc dùng load simulator chuyên dụng. Chỉ sau khi đo riêng công suất stub mới đưa kết quả vào báo cáo. Trong ví dụ, `sleep(80 ms)` chỉ nằm ở upstream test simulator, **không** dùng sleep để “tối ưu” production HTTP client.

### 7.3. Kiểm định stub trước khi đo client

Đo trực tiếp stub qua rates từ thấp đến cao; xác minh nó trả controlled errors đúng thiết kế, không âm thầm queue vô hạn, có đủ CPU/GC/network headroom, log response body/headers hợp lệ và có thể phục hồi sau burst. Nếu stub chính là bottleneck được tạo có chủ đích, nêu công suất giả lập rõ; nếu nó nghẽn ngoài ý muốn, không dùng kết quả để so sánh hai HTTP client settings.

## 8. Điểm nghẽn HTTP client trong spike

Sự cố overload thường xuất hiện ở nhiều lớp:

| Lớp | Dấu hiệu bão hòa | Hậu quả |
| --- | --- | --- |
| Admission/bulkhead | Rejected count tăng | Fast-fail bảo vệ downstream; user thấy controlled rejection |
| Blocking worker threads | Active/max threads, task queue tăng | Caller deadline hết trước khi I/O gửi |
| Connection pool | Pending acquire, leased/max connections | Requests chờ slot trước khi gửi HTTP |
| HTTP/2 stream concurrency | Pending streams/max streams | Tail latency dù ít TCP sockets |
| Remote service | Response latency, `503/429` tăng | Retry pressure |
| DNS/TLS/proxy | Connect/handshake latency, churn tăng | Mở kết nối mới đắt |
| JVM heap/GC | Allocation rate, pause tăng | Latency jitter, nguy cơ OOM |
| Reactive event loop | Blocked thread, pending tasks | Nhiều requests chậm đồng thời |
| Retry layer | Attempts per operation tăng | Load amplification |
| Observability/exporter | Logging/trace exporter block | Thêm pressure, làm benchmark nhiễu |

### 8.1. Pending-acquire khác upstream response latency

Khi pool hết slot, request có thể tiêu phần lớn deadline **chờ có connection** trước khi gửi byte nào. Upstream service-time vẫn nhanh, nhưng client end-to-end latency cao. Cần quan sát pool pending/acquire wait cùng `http.client.requests` p95/p99, remote latency và operation-level latency; không chỉ nhìn HTTP status.

Đừng tăng max connections một cách mù quáng: nhiều connections có thể vượt quota, tăng TLS handshakes và đẩy remote vào quá tải nặng hơn.

### 8.2. Blocking và reactive nghẽn theo cách khác nhau

`RestClient` blocking giữ một caller thread khi chờ HTTP. `WebClient` reactive thường xử lý nhiều in-flight calls mà không cần thread-per-request, nhưng vẫn chịu giới hạn sockets, CPU, heap, remote capacity và deadline. Gọi `.block()` ngay trên event-loop có thể gây starvation.

Reactive không đồng nghĩa không có queue: khi `Flux` phát 100.000 items mà `flatMap` chỉ cho 32 concurrent calls, phần còn lại phải buffer, backpressure, drop hoặc reject theo policy đã chọn. Cần giới hạn memory/queue cả trước reactive operator lẫn tại transport.

## 9. Admission control: chấp nhận ít hơn để phục hồi nhanh hơn

Khi incoming load vượt năng lực xử lý bền vững, hệ thống thường có ba lựa chọn:

1. **Queue:** giữ request chờ, có nguy cơ hết deadline trước khi được xử lý.
2. **Shed/reject:** từ chối sớm với status/category có kiểm soát, giữ tài nguyên cho phần công việc còn lại.
3. **Degrade:** trả dữ liệu đã được phép cache, response rút gọn hoặc fallback đã được thỏa thuận (không tạo dữ liệu giả không an toàn).

Queue vô hạn thường là lựa chọn tệ trong spike. Khi chờ 20 giây mà caller timeout sau 2 giây, hệ thống đang tiêu RAM/threads để xử lý công việc **đã không còn người nhận**. Cần đặt **concurrency cap + queue bound + max wait + total deadline** nhất quán.

### 9.1. Cách đặt giới hạn theo budget

Ví dụ contract caller yêu cầu hoàn thành trong 2 giây. Một cấu hình minh họa:

| Thành phần | Giới hạn |
| --- | --- |
| Admission wait | Tối đa 50 ms |
| Max active outbound operations | 64 |
| Pending queue | 128 hoặc từ chối ngay theo policy |
| Per HTTP attempt timeout | 1 giây |
| Retry | Tối đa 1 retry với budget còn lại |
| Total logical operation deadline | 2 giây, gồm cả acquire và backoff |
| Rejection khi không có capacity | Fast-fail mapped sang 429/503 hoặc domain overload signal |

**Không cộng từng timeout độc lập rồi để tổng vượt deadline.** Sau mỗi lần backoff/acquire cần tính lại **remaining budget**, và không gửi attempt mới khi không còn đủ thời gian. Nếu áp dụng stale response như fallback, dữ liệu phải được phép dùng theo authorization/cache policy của nghiệp vụ.

### 9.2. Java: chặn số blocking outbound calls bằng Semaphore

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BoundedJdkPartnerClient {
    private final HttpClient http;
    private final Semaphore active;
    private final Duration maxAcquireWait;
    private final Duration attemptTimeout;

    public BoundedJdkPartnerClient(
            HttpClient http,
            int maxConcurrent,
            Duration maxAcquireWait,
            Duration attemptTimeout) {
        this.http = Objects.requireNonNull(http);
        if (maxConcurrent <= 0) {
            throw new IllegalArgumentException("maxConcurrent");
        }
        this.active = new Semaphore(maxConcurrent);
        this.maxAcquireWait = Objects.requireNonNull(maxAcquireWait);
        this.attemptTimeout = Objects.requireNonNull(attemptTimeout);
        if (maxAcquireWait.isNegative() ||
                attemptTimeout.isZero() ||
                attemptTimeout.isNegative()) {
            throw new IllegalArgumentException("Timeout policy");
        }
    }

    public HttpResponse<String> get(URI vettedUri)
            throws IOException, InterruptedException {
        // URI phải được allowlist/validate trước khi tới phương thức này.
        if (!active.tryAcquire(
                maxAcquireWait.toNanos(), TimeUnit.NANOSECONDS)) {
            throw new RejectedExecutionException(
                "Outbound concurrency limit reached");
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(vettedUri)
                .timeout(attemptTimeout)
                .header("Accept", "application/json")
                .GET()
                .build();
            return http.send(
                request, HttpResponse.BodyHandlers.ofString());
        } finally {
            active.release();
        }
    }
}
```

Mẫu này **giới hạn số blocking calls đang hoạt động**, không trực tiếp cấu hình max connections của JDK HTTP transport. `Semaphore.tryAcquire` có giới hạn chờ; `finally` luôn trả permit, kể cả khi HTTP request ném exception hoặc thread bị interrupt. Nếu `InterruptedException` được propagate, cờ interrupt đã bị clear theo semantics của phương thức ngắt, và caller có trách nhiệm truyền tiếp/hủy theo chính sách; không nuốt exception để retry vô hạn.

**Giới hạn của ví dụ:** tổng thời gian `maxAcquireWait + attemptTimeout` vẫn có thể lớn hơn operation-level deadline. Code không có full deadline, retry, authentication, redirect allowlist hay async cancellation; chỉ minh họa **một lớp bảo vệ**. Production adapter phải kết hợp các policy đó và không nhận `vettedUri` trực tiếp từ untrusted input mà chưa xác thực host/scheme.

### 9.3. Không biến `RejectedExecutionException` thành HTTP 500 chung

Nếu client trong service bị bulkhead từ chối, đó là **local overload** chứ không phải response HTTP 503 từ partner. Adapter có thể map sang domain `OverloadedException` và tầng inbound trả `429`/`503` với retry hint hợp lệ; cần tránh nhầm telemetry là remote HTTP status. Gắn tags hữu hạn như `reason=bulkhead_full`, không đưa request ID hay token vào metric label.

### 9.4. Bảo vệ reactive pipeline

Trong WebClient, một mẫu đơn giản cho **batch hữu hạn**:

```java
import java.util.List;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

public Flux<String> fetchBatch(
        WebClient client, List<String> ids) {
    return Flux.fromIterable(ids)
        .flatMap(id -> client.get()
                .uri("/v1/orders/{id}", id)
                .retrieve()
                .bodyToMono(String.class),
            32); // Tối đa 32 inner subscriptions đồng thời.
}
```

`flatMap(..., 32)` giới hạn số inner publishers đồng thời trong pipeline này, **không phải global bulkhead** cho mọi callers, và không áp dụng admission control cho một source không bounded trước operator. Với high-volume event stream, cần request/backpressure, bounded prefetch/buffer, reject/drop policy, timeout/cancellation và global concurrency control (nếu dùng chung partner quota). Đừng dùng `onBackpressureBuffer` không giới hạn để giữ mọi event trong spike.

## 10. Retry amplification: quá tải gây thêm quá tải

Retry giúp khắc phục lỗi tạm thời, nhưng trong overload có thể biến một spike ngắn thành nhiều phút áp lực.

Định nghĩa:

\[
A(t)=\frac{\text{HTTP attempts trong khoảng }t}
{\text{logical operations trong khoảng }t}
\]

Hãy gắn các attempts với logical operations theo window/cohort phù hợp. Với nhiều requests đang chờ/retry xuyên qua ranh giới window, tỷ số đơn giản attempts per second chia operations per second có thể dao động và **không đại diện chính xác số retries cho một cohort**.

Nếu 400 logical operations có tổng 1.000 attempts thì:

\[
A_{\mathrm{cohort}}=\frac{1000}{400}=2.5
\]

Tải đề nghị tới upstream có thể tăng 2,5 lần so với logical operations. Nếu có retry ở cả SDK, HTTP library và application, số attempts lý thuyết có thể nhân lên; phải xác định **tầng nào thực sự gửi thêm HTTP requests**, không chỉ đếm exception retries.

### 10.1. Nên giới hạn retries bằng gì?

- Chỉ retry operation **an toàn/idempotent** hoặc có cơ chế idempotency key/reconciliation.
- Retry **có điều kiện** theo lỗi, status và timeout classification; không retry lỗi auth/certificate.
- Có `maxAttempts`; cần phân biệt “2 retries” là tối đa **3 total attempts**.
- Exponential backoff với jitter để tránh synchronized retries.
- Tôn trọng `Retry-After` trên `429/503` theo contract và remaining budget.
- Dừng khi deadline hết; cancel pending timers/futures để không còn “orphaned” attempts.
- Dùng retry budget/token bucket theo tỷ lệ so với original traffic để ngăn storm.
- Cân nhắc circuit breaker và rate limiter khi upstream liên tục quá tải.

### 10.2. So sánh hai cấu hình cùng spike

| Cấu hình | Trước spike | Trong spike | Sau khi hạ tải |
| --- | --- | --- | --- |
| Retry 3 lần, không jitter, queue vô hạn | Success cao | Attempts tăng mạnh, queue lớn | TTR kéo dài do backlog/retries |
| Retry 1 lần, jitter, bounded queue | Có thể ít retries hơn | Fast-fail có kiểm soát | Queue drain nhanh hơn, TTR ngắn hơn |
| Không retry, circuit breaker mở sớm | Fast-fail nếu threshold chạm | Bảo vệ partner | Có thể cần thời gian half-open để hồi phục |
| Adaptive concurrency/rate limit | Tối ưu qua feedback | Giảm inflight khi latency/error tăng | Hồi phục tùy policy và tuning |

Đây là kỳ vọng định tính, **không phải kết quả đo đã xác thực**. Một policy quá gắt có thể làm giảm goodput dù partner còn capacity, và circuit breaker cooldown quá dài có thể kéo TTR tăng. Chỉ kết luận sau khi chạy A/B với cùng workload, upstream profile và tài nguyên.

## 11. Circuit breaker và trạng thái hồi phục

Circuit breaker có thể giảm pressure khi remote liên tục fail, nhưng tự nó có một state machine và thời gian mở:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Error/slow-call threshold reached
    OPEN --> HALF_OPEN: Wait duration elapsed
    HALF_OPEN --> CLOSED: Probe calls satisfy policy
    HALF_OPEN --> OPEN: Probe calls fail
```

Quan sát:

- Thời điểm chuyển `CLOSED → OPEN`.
- Số operations bị **local rejection** khi `OPEN`.
- Thời gian `OPEN` và số probe calls ở `HALF_OPEN`.
- Thời điểm quay về `CLOSED` và có ổn định không.
- Có state flapping hay không; một lần closed ngắn chưa đủ gọi là recovered.

### 11.1. TTR khi breaker vẫn mở

Nếu offered load đã hạ nhưng breaker còn `OPEN` 60 giây, HTTP attempt traffic tới upstream có thể giảm rất đẹp. Tuy nhiên user operations vẫn bị reject, nên **chưa hồi phục**. Định nghĩa `R(t)` phải bao gồm **operation success/goodput**, không chỉ upstream latency thấp hay pool trống.

### 11.2. Slow-call threshold có thể gây kích hoạt giả

Nếu mọi request bị chậm do **local pool queue** nhưng breaker ghi nhận chậm ở toàn operation, breaker có thể mở dù upstream xử lý vẫn nhanh. Phải rõ metric breaker nhận được là HTTP attempt latency hay operation latency. Không che local thread starvation bằng một circuit breaker đặt sai chỗ.

### 11.3. Tránh retry đè lên breaker

Khi breaker mở, caller có thể nhận `CallNotPermittedException` (hoặc domain equivalent tùy thư viện). Không retry lỗi local reject như thể `503` từ remote; nếu hàng nghìn callers retry ngay, bạn chỉ chuyển overload sang scheduler/queue khác. Respect retry budget và backoff tại tầng ownership đã thống nhất.

## 12. Bộ chỉ số tối thiểu để giải thích TTR

Để xác định hệ thống đã phục hồi chưa và vì sao chưa, cần đồng bộ **ba nguồn telemetry**:

1. **Generator:** offered logical operations, actual starts, completions, dropped iterations, errors, latency tại caller.
2. **Application/client:** logical operations, HTTP attempts, retry count, queue/pool/in-flight, circuit state, deadlines, exception types.
3. **Upstream stub/partner:** arrivals thực, 2xx/4xx/5xx, service time, rejection, active requests.

### 12.1. Metrics nên thu thập

| Signal | Ví dụ metric/concept | Định nghĩa và mục tiêu |
| --- | --- | --- |
| Offered operations/s | `offered_ops_per_second` | Mức tải generator lên lịch |
| Actual started operations/s | `started_ops_per_second` | Đề phòng generator dropped iterations |
| Goodput/s | `successful_in_deadline_total` rate | Kết quả hữu ích đúng thời hạn |
| Logical outcome | `partner_operation_total{outcome}` | Success, timeout, reject, remote-error, cancel |
| Operation latency | `partner_operation_duration_seconds` | Bao gồm acquire, retry, backoff, decode nếu contract quy định |
| HTTP attempts | `http.client.requests`/counter tương ứng | Mỗi exchange thực qua client |
| HTTP status/error | `status`, `error`, `outcome` labels | Phân loại 429, 503 và network errors |
| Retry | `partner_retry_attempts_total{reason}` | Tải khuếch đại |
| Bulkhead | `partner_bulkhead_active`, `partner_bulkhead_rejected_total` | Admission saturation và shedding |
| Pool | `pool_active`, `pool_pending`, `pool_acquire_duration` | Capacity của connection/stream |
| Executor | `executor_active`, `executor_queued` | Blocking workers nghẽn |
| Circuit | `circuit_state`, `call_not_permitted_total` | Không có HTTP attempt nhưng caller fail |
| System | CPU, heap, GC pauses, open sockets, network throughput | Tách resource exhaustion |
| Generator | `dropped_iterations`, active VUs, CPU | Xác nhận target được drive đúng |

Các tên `partner_*` và `pool_*` là **quy ước minh họa**, không phải metric mặc định của Spring Boot. Trong Spring Boot 3.x/Micrometer, HTTP client observation có thể dùng tên `http.client.requests` và được exporter đổi tên, ví dụ Prometheus hậu tố `_seconds` cho timer. Native metrics của Apache HC5, Reactor Netty, OkHttp, JDK HttpClient khác nhau theo phiên bản/config; không giả định chỉ thêm Actuator là có đầy đủ pool/transport metrics.

### 12.2. Phân loại lỗi ở hai tầng

| Biểu hiện | HTTP attempt status? | Operation outcome |
| --- | --- | --- |
| HTTP 200, JSON hợp lệ, trước deadline | 200 | success |
| HTTP 503 rồi retry 200 trước deadline | 503 và 200 | success, `retry_count=1` |
| Remote HTTP 429, không retry | 429 | rate_limited hoặc rejected theo contract |
| Client semaphore từ chối trước network | **Không có HTTP status** | local_overload_reject |
| TCP connect refused | **Không có HTTP response** | transport_error |
| TLS trust failure | **Không có HTTP response** | security_transport_error |
| Timeout khi upstream có thể đã commit POST | Có thể chưa có response | timeout_uncertain_outcome |
| Circuit OPEN không cho call | Không có HTTP attempt | circuit_rejected |
| Caller hủy do deadline | Có thể có in-flight attempt | cancelled/deadline_exceeded |
| Body JSON parse fail sau HTTP 200 | 200 | decode_error |

Đừng biến mọi exception không có response thành `status=500`; đó là giá trị HTTP origin **chưa hề gửi**. Một biểu đồ “5xx tăng” có thể bị sai hoàn toàn nếu gộp local overload và network exception vào 5xx.

### 12.3. Percentile phải chỉ rõ tập mẫu

Các phân vị p95/p99 có thể được tính trên:

- **Mọi started operations**, gồm timeout/error (cần quy tắc biểu diễn duration của failed requests).
- Chỉ **successful operations** — thường che giấu slow failures nếu nhìn riêng.
- **HTTP attempts**, có thể bị giảm khi bulkhead từ chối trước network.
- **Upstream service time**, không bao gồm local queue.

Khi báo cáo ghi rõ cohort, status filter, timeout representation và histogram window. Một p95 của successful HTTP attempts tốt lên trong khi 60% logical operations bị reject là dấu hiệu **survivorship bias**, không phải phục hồi user experience.

### 12.4. Tránh metric cardinality explosion khi spike

Không đưa `orderId`, raw URI, token, tenant ID, trace ID, exception message hoặc full query vào labels. Dùng route template như `/v1/orders/{id}` và partner aliases hữu hạn. Khi spike, số label combinations tăng có thể làm exporter/backend nghẽn và biến bài performance test thành benchmark telemetry overhead.

## 13. Đo TTR từ time series: cách tính có thể tự kiểm thử

Cho mỗi giây trong recovery phase, xây một `SecondSample` gồm:

- `second`: giây kể từ test start, theo một nguồn timestamp nhất quán.
- `offeredOpsPerSecond`: để xác nhận đã quay lại baseline.
- `goodputPerSecond`: operations hoàn thành đúng và kịp deadline.
- `p95Millis`: p95 operation latency từ tập mẫu định nghĩa trước.
- `errorsFraction`: tỷ lệ failures/rejections trong logical operations.
- `queueDepth`: pending queue ở cuối hoặc một thống kê được chọn rõ.

**Đo theo giây không có nghĩa p95 của giây ít samples luôn đáng tin.** Có thể dùng rolling window 10–30 giây để ổn định thống kê, sau đó yêu cầu các windows liên tiếp trong một khoảng W. Không trộn p95 theo giây bằng trung bình cộng; percentile không có tính cộng tuyến đơn giản.

### 13.1. Thuật toán cửa sổ hồi phục

Giả sử các samples được sắp theo thời gian và mỗi sample đại diện một cửa sổ đúng một giây; missing bins là khoảng không đạt, không tự điền 0.

```java
import java.util.List;
import java.util.OptionalLong;
import java.util.function.Predicate;

public record SecondSample(
        long second,
        double offeredOpsPerSecond,
        double goodputPerSecond,
        double p95Millis,
        double errorFraction,
        int queueDepth) {}

public final class RecoveryCalculator {
    private RecoveryCalculator() {}

    public static OptionalLong firstStableStart(
            List<SecondSample> samples,
            long downshiftSecond,
            int requiredConsecutiveSeconds,
            Predicate<SecondSample> stable) {
        if (requiredConsecutiveSeconds <= 0) {
            throw new IllegalArgumentException("window");
        }

        long previous = Long.MIN_VALUE;
        int consecutive = 0;
        for (SecondSample s : samples) {
            if (s.second() < downshiftSecond) {
                continue;
            }
            boolean contiguous = previous != Long.MIN_VALUE
                && s.second() == previous + 1;
            if (!contiguous) {
                consecutive = 0;
            }
            previous = s.second();

            if (stable.test(s)) {
                consecutive++;
                if (consecutive >= requiredConsecutiveSeconds) {
                    return OptionalLong.of(
                        s.second() - requiredConsecutiveSeconds + 1);
                }
            } else {
                consecutive = 0;
            }
        }
        return OptionalLong.empty();
    }
}
```

Đây là thuật toán minh họa cho **complete 1-second bins**. `SecondSample` và `RecoveryCalculator` là hai public top-level Java types; khi dùng trong dự án, đặt chúng vào các tệp Java riêng theo tên type. Caller phải bảo đảm timestamps tăng dần, không lặp/đảo; nếu dữ liệu bị reorder, cần sort và validate trước. `stable` phải chứa cả điều kiện offered load đã hạ, không chỉ p95:

```java
var stable = (java.util.function.Predicate<SecondSample>) s ->
    s.offeredOpsPerSecond() >= 195.0
    && s.offeredOpsPerSecond() <= 205.0
    && s.goodputPerSecond() >= 199.0
    && s.p95Millis() <= 300.0
    && s.errorFraction() <= 0.005
    && s.queueDepth() <= 100;

var recovered = RecoveryCalculator.firstStableStart(
    samples, 151L, 30, stable);

if (recovered.isPresent()) {
    long ttrSeconds = recovered.getAsLong() - 151L;
    // Report: TTR + stable-window length + thresholds.
} else {
    // Not recovered within observation horizon.
}
```

`samples` là tập dữ liệu đã được chuẩn hóa từ metrics. `goodputPerSecond ≥ 199` với offered 200 là quy tắc 99,5% success của ví dụ, không phải ngưỡng bắt buộc chung. Trong thực tế phải xét sample size, missing data, tracking của in-flight requests và histogram rollup khi chọn window.

### 13.1.1. JUnit: cửa sổ ổn định và missing sample

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import java.util.OptionalLong;
import java.util.function.Predicate;
import org.junit.jupiter.api.Test;

class RecoveryCalculatorTest {
    private static SecondSample sample(
            long t, double p95, double goodput) {
        return new SecondSample(
            t, 200.0, goodput, p95, 0.0, 10);
    }

    private final Predicate<SecondSample> stable =
        s -> s.offeredOpsPerSecond() == 200.0
            && s.goodputPerSecond() >= 199.0
            && s.p95Millis() <= 300.0
            && s.queueDepth() <= 100;

    @Test
    void stableStartIsReportedOnlyAfterFullWindow() {
        List<SecondSample> samples = new ArrayList<>();
        for (long t = 151; t < 171; t++) {
            samples.add(sample(t, 600.0, 170.0));
        }
        for (long t = 171; t <= 200; t++) {
            samples.add(sample(t, 200.0, 200.0));
        }

        OptionalLong result = RecoveryCalculator.firstStableStart(
            samples, 151L, 30, stable);

        assertEquals(OptionalLong.of(171L), result);
        assertEquals(20L, result.getAsLong() - 151L);
    }

    @Test
    void missingSecondBreaksContinuousRecoveryWindow() {
        List<SecondSample> samples = List.of(
            sample(151, 200, 200),
            sample(152, 200, 200),
            // Second 153 is missing.
            sample(154, 200, 200),
            sample(155, 200, 200));

        assertTrue(RecoveryCalculator.firstStableStart(
            samples, 151L, 3, stable).isEmpty());
    }
}
```

Hai test này kiểm tra **thuật toán phân tích recovery**, không mở HTTP socket và không chứng minh môi trường đã chịu được spike. Việc missing bin ngắt chuỗi là quyết định nghiêm ngặt có chủ đích; trong production analytics, cần đánh giá data-quality và tách `NOT_RECOVERED` khỏi `INSUFFICIENT_DATA` nếu telemetry thiếu nhiều.

### 13.2. TTR tính từ thời điểm nào?

Giả sử spike kết thúc ở giây 151. `R(t)` đạt liên tục từ giây 171 tới 200 (30 giây):

- **Recovery stable-start:** 171 s.
- **TTR theo định nghĩa phần 2:** `171 − 151 = 20 s`.
- **Thời điểm đủ dữ liệu xác nhận hồi phục:** tới cuối cửa sổ giây 200, muộn hơn stable-start.

Hai thời điểm này khác nhau: báo cáo có thể ghi cả `TTR=20s` và `confirmation after 30s window`. Không coi “chờ 30 giây xác nhận” là thời gian hệ thống bắt đầu tốt lên; cũng không rút ngắn cửa sổ xác nhận chỉ để TTR đẹp hơn.

### 13.3. Các điều kiện khiến TTR bị báo sai

| Lỗi tính toán | Hậu quả |
| --- | --- |
| Chỉ nhìn success HTTP attempts | Bỏ qua local rejection trước HTTP |
| P95 từ successful requests | Slow errors/timeouts không được phản ánh |
| p95 một điểm đơn lẻ dưới ngưỡng | Thấy hồi phục giả khi metrics dao động |
| Quên ghi offered-load downshift thực tế | Mốc `t₂` sai |
| Dùng tổng summary thay time series | Không thể xác định TTR |
| Missing bins được điền 0 latency/errors | Tạo “ổn định” khi telemetry bị mất |
| Trộn tags route/tenant khác nhau | Che route đang nghẽn |
| Queue không drain nhưng latency của thành công giảm | Backlog còn nguy hiểm |
| Breaker OPEN, không còn client requests | P95 đẹp vì mọi call bị reject |
| Clock skew giữa generator và SUT | Phase alignment sai |

Tính TTR trên **logical operation SLO** và thêm các điều kiện resource/queue phù hợp. Nếu không đủ sample trong recovery phase, ghi **inconclusive**, không coi đó là pass.

## 14. Coordinated omission và tail latency bị đánh giá thấp

**Coordinated omission** xảy ra khi hệ thống đo bỏ qua những requests *lẽ ra phải tới* trong thời gian server bị chậm, điển hình ở closed-loop load generator: caller phải chờ request A hoàn tất rồi mới gửi B. Khi A bị chậm 5 giây, nhiều arrivals dự kiến không được gửi, nên histogram ghi nhận ít điểm chậm hơn thực tế.

Ví dụ:

```text
Expected arrival: 1 request every 100 ms
Actual closed-loop:
  request A begins at t=0
  system stalls for 5 s
  request A completes at t=5
  request B begins only at t=5

Open-loop intended arrivals would also occur at:
  t=0.1, 0.2, 0.3, ..., 4.9 seconds
```

Nếu benchmark chỉ ghi các requests mà closed-loop thực sự gửi, **tốc độ arrivals đã giảm để phù hợp với hệ thống chậm**, và p99/throughput sẽ phản ánh workload khác với dự định.

### 14.1. Giảm nguy cơ phối hợp sai

- Dùng **arrival-rate scheduling** khi mục tiêu là đánh giá tác động của traffic burst độc lập với response latency.
- Đo `planned vs started vs completed` operations, không chỉ response histogram.
- Ghi `dropped_iterations` của generator; nếu generator không giữ target, đánh dấu thí nghiệm chưa đạt điều kiện.
- Dùng histogram/load tool hỗ trợ correction **chỉ khi hiểu rõ model và report phương pháp**; không thêm synthetic samples tùy tiện.
- Phân tích tail latency theo phase và deadline; với requests timeout, cần chính sách rõ để không loại bỏ khỏi latency distribution âm thầm.

### 14.2. Không trộn workload và đo lường

Một khách hàng thực có think time sau khi nhận kết quả là closed-loop tự nhiên; không nhất thiết phải biến mọi luồng thành open-loop. Quan trọng là **workload model khớp giả thuyết**. Để so sánh hai configs, giữ nguyên model, arrival schedule, mix, payload và response distribution.

## 15. Đọc biểu đồ recovery mà không tự đánh lừa

Một báo cáo tốt cần có cùng trục thời gian cho arrival rate, goodput, tail latency, errors, queue/in-flight và retry amplification.

### 15.1. Timeline dữ liệu minh họa

| Giây từ test start | Offered ops/s | Goodput ops/s | p95 operation | Queue depth | Attempts / op | Ghi chú |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 100 | 200 | 200 | 180 ms | 8 | 1,0 | Baseline |
| 121 | 1.200 | 650 | 800 ms | 450 | 1,4 | Spike bắt đầu |
| 140 | 1.200 | 480 | 1.950 ms | 950 | 2,1 | Queue/retries tăng |
| 151 | 200 | 130 | 1.600 ms | 820 | 1,8 | Đã hạ tải, chưa hồi phục |
| 161 | 200 | 180 | 600 ms | 320 | 1,2 | Đang drain backlog |
| 171 | 200 | 199 | 280 ms | 50 | 1,05 | Ngưỡng đạt lần đầu |
| 200 | 200 | 200 | 200 ms | 10 | 1,01 | 30 giây liên tục đạt |

Tất cả số liệu **là giả định minh họa**. Kết luận theo định nghĩa `R(t)` của phần 2/13: bắt đầu cửa sổ ổn định giây 171, offered load giảm ở giây 151, nên `TTR=20 s` (xác nhận sau đủ 30 giây). **Không kết luận** ở giây 151 chỉ vì incoming RPS đã hạ.

### 15.2. Không chỉ nhìn biểu đồ p95

Các trường hợp gây hiểu lầm:

| Hiện tượng | P95 trông thế nào? | Cần nhìn thêm |
| --- | --- | --- |
| Bulkhead shed 70% requests | p95 các successful requests giảm | Goodput và local rejections |
| Circuit breaker OPEN | Gần như không có HTTP samples | Logical operation failures/circuit state |
| Pool pending queue còn lớn | HTTP attempts mới ít | Queue depth, oldest-item age, acquisition wait |
| Success sau nhiều retries | p95 attempts có thể thấp | Operation latency và attempts/op |
| Timeout cắt sau 1s | Histogram bị cắt cụt | Timeout rate và deadline success |
| GC pause gây spike ngắn | p95 window có thể che p99 | p99, GC pauses, raw time series |
| Một route khỏe, một route hỏng | Aggregate p95 đẹp | Route-level goodput/errors/latency |
| Generator dropped 30% iterations | SUT nhận ít hơn dự định | Generator `dropped_iterations` |

### 15.3. Tại sao cửa sổ rolling quá rộng cũng có hại?

Nếu histogram p95 tính từ 5 phút qua, một spike 30 giây có thể làm p95 còn cao rất lâu sau khi **requests mới** đã khỏe trở lại. Ngược lại, cửa sổ 1 giây ít samples sẽ dao động mạnh. Chọn window theo sample volume/SLO và ghi rõ cách tính. Để điều tra TTR, dùng cả **phân tích phase-aligned** với các cửa sổ đủ mẫu và raw counters/histograms; không thay ngầm sliding window giữa hai runs.

### 15.4. Prometheus/OTLP và tên metrics

Một PromQL template cho histogram được exporter cung cấp có thể là:

```promql
histogram_quantile(
  0.95,
  sum by (le, client_name) (
    rate(http_client_requests_seconds_bucket[30s])
  )
)
```

**Đây là query minh họa**, không bảo đảm copy chạy ngay: tên metric/bucket và label như `client_name` phụ thuộc Spring Boot/Micrometer version, metrics configuration và exporter normalization. `http.client.requests` timer không tự luôn xuất histogram buckets nếu chưa bật percentile histogram/SLO buckets thích hợp. Cần xác minh thực tại metrics endpoint. Quan trọng hơn, query này đo **HTTP attempts**, chưa phải logical-operation latency hoặc goodput, vì vậy không tự dùng nó làm điều kiện TTR duy nhất.

## 16. Kiểm thử admission control bằng HTTP socket thật, không đoán thứ tự threads

Trước khi chạy 1.200 ops/s, kiểm tra **hợp đồng concurrency cap** một cách xác định bằng JUnit và stub. Không cần chạy load test lớn để biết semaphore có trả fast-fail khi hết permit.

### 16.1. Test JUnit 5 + MockWebServer + CountDownLatch

```java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class BoundedClientSocketTest {
    @Test
    void rejectsSecondCallWhileOnePermitIsHeld() throws Exception {
        CountDownLatch firstRequestArrived = new CountDownLatch(1);
        CountDownLatch allowResponse = new CountDownLatch(1);
        MockWebServer upstream = new MockWebServer();
        upstream.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                firstRequestArrived.countDown();
                try {
                    if (!allowResponse.await(4, TimeUnit.SECONDS)) {
                        return new MockResponse().setResponseCode(503);
                    }
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return new MockResponse().setResponseCode(503);
                }
                return new MockResponse()
                    .setResponseCode(200).setBody("ok");
            }
        });
        upstream.start();

        ExecutorService workers = Executors.newSingleThreadExecutor();
        Future<HttpResponse<String>> first = null;
        try {
            var http = HttpClient.newHttpClient();
            var client = new BoundedJdkPartnerClient(
                http, 1, Duration.ZERO, Duration.ofSeconds(6));
            var uri = upstream.url("/v1/orders/42").uri();

            first = workers.submit(() -> client.get(uri));
            assertTrue(
                firstRequestArrived.await(2, TimeUnit.SECONDS));

            assertThrows(RejectedExecutionException.class,
                () -> client.get(uri));
            assertEquals(1, upstream.getRequestCount(),
                "Second call must fail before sending HTTP");

            allowResponse.countDown();
            assertEquals(200,
                first.get(3, TimeUnit.SECONDS).statusCode());
        } finally {
            allowResponse.countDown();
            if (first != null && !first.isDone()) {
                first.cancel(true);
            }
            workers.shutdownNow();
            workers.awaitTermination(3, TimeUnit.SECONDS);
            upstream.shutdown();
        }
    }
}
```

Test này dùng `CountDownLatch` để buộc request đầu **đã được upstream nhận và đang giữ permit** trước khi gọi request thứ hai. Nó không dựa vào `Thread.sleep` hay thời gian scheduling chính xác. `getRequestCount()==1` chứng minh call thứ hai bị local bulkhead từ chối trước wire; đó là **local rejection**, không phải remote HTTP 503.

Nếu test không thể giữ request đầu đủ lâu, hãy tăng timeout của test fixture/dispatcher theo giới hạn hợp lý hoặc đưa semaphore vào một abstraction có thể inject để test policy thuần; đừng tăng số lần rerun để che race. Test này chỉ chứng minh concurrency gate hoạt động trong một tình huống, **không** chứng minh TTR dưới spike thật.

### 16.2. Những assertions tải nặng không nên viết quá cứng

```java
// Dễ flaky trên máy chia sẻ CPU:
assertEquals(1000, completedExactlyAtSecondOne);
assertEquals(200, latencyMillis);
```

Thay bằng:

- Arrival generator xác nhận mục tiêu đã được drive.
- Error/latency/queue thresholds dùng thống kê trên windows đủ sample.
- TTR từ stable window, không một timestamp tùy ý.
- Resource leaks kiểm tra sau bounded quiescence.
- Chạy đủ số repetitions và báo độ biến thiên; không trông một lần đo đẹp.

## 17. WebClient/Reactor Netty: cấu hình pool và pending acquisition có giới hạn

Với Spring Boot-managed `WebClient.Builder`, client observation có thể đến từ Spring/Micrometer, còn connection pool có thể thuộc Reactor Netty. Muốn đo overload, cần biết **connection provider thực tế**:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class BoundedWebClientConfig {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider partnerConnectionProvider() {
        return ConnectionProvider.builder("partner-orders")
            .maxConnections(64)
            .pendingAcquireMaxCount(128)
            .pendingAcquireTimeout(Duration.ofMillis(150))
            .metrics(true)
            .build();
    }

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder bootBuilder,
            ConnectionProvider partnerConnectionProvider,
            @Value("${partners.orders.base-url}") String baseUrl) {
        HttpClient netty = HttpClient.create(
                partnerConnectionProvider)
            .option(
                ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
            .responseTimeout(Duration.ofSeconds(1));

        return bootBuilder
            .baseUrl(baseUrl)
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
```

Trong Spring Boot project thực, quản lý dependencies qua BOM đúng versions; `ConnectionProvider`/Netty metric APIs có thể khác giữa các Reactor Netty versions. `metrics(true)` có thể cần MeterRegistry/recorder tương ứng để thực sự xuất metrics. `destroyMethod="dispose"` bảo đảm provider tự tạo được dọn khi Spring context đóng, **không** sau mỗi HTTP call.

### 17.1. Phân biệt ba giới hạn quan trọng

- `maxConnections(64)`: giới hạn connections theo semantics provider, không bảo đảm luôn bằng 64 in-flight HTTP requests (HTTP/2 multiplexing).
- `pendingAcquireMaxCount(128)`: giới hạn hàng chờ acquire; đạt mức này có thể tạo pending-acquire errors/fast failure theo transport policy.
- `pendingAcquireTimeout(150ms)`: giới hạn thời gian chờ acquire, **không** phải toàn bộ HTTP operation deadline.

`HttpClient.responseTimeout(1s)` điều chỉnh response wait theo Reactor Netty semantics, **không** đồng nghĩa total operation time gồm queue, retry, backoff và decode. Nếu caller deadline 2 giây, phải ràng buộc ở operation-level và tránh retry khi budget đã cạn.

### 17.2. Cấu hình phải được kiểm chứng bằng workload và metrics

Một cấu hình pool “64/128/150ms” chỉ là giả thuyết. Chạy A/B để đo `pending-acquire`, rejection, p95/p99, goodput, CPU/GC, upstream 429/503 và TTR. Nếu tăng max connections làm goodput giảm do remote overload, không giữ thay đổi chỉ vì pool pending giảm.

### 17.3. Chia sẻ đúng scope

Nếu nhiều partners có quotas và TLS/proxy khác nhau, không vô tình dùng một pool config chung mà không tính starvation/fairness. Có thể dùng provider/pool theo upstream, cùng tổng resource budget của ứng dụng. Trong test multi-tenant, không để cookies/auth token rò vào shared WebClient defaults. Tối ưu pool không được thay thế authorization isolation.

## 18. Fault injection kết hợp spike và hồi phục

Một spike thuần 200 → 1.200 ops/s không tái hiện hết sự cố thực. Cần chạy thêm fault profiles có chủ đích, mỗi lần thay **một nguyên nhân chính** để suy ra tác động.

| Fault profile | Cách tạo có kiểm soát | Điều cần theo dõi |
| --- | --- | --- |
| Response latency tăng | Stub delay response headers/body | p95, pending pool, deadline failures |
| Remote throttling | HTTP 429 + `Retry-After` | Rate limit adherence, retry factor |
| Remote unavailable | HTTP 503, rồi phục hồi 200 | Retry storm, breaker cooldown, TTR |
| TCP reset giữa response | MockWebServer socket policy/fault proxy | Resource cleanup, transport classification |
| Connect failures | Proxy/network fault simulator | Connect timeout/refusal, not fabricated 5xx |
| TLS certificate failure | HTTPS stub/test CA sai trust/SAN | Không retry certificate error |
| Partial body/truncated JSON | Stub content length/abrupt close | Decoder/stream cleanup |
| Connection churn | Đóng/recreate transport connections | TLS/handshake overhead, pool metrics |
| Pool constrained | maxConnections giảm, pending queue nhỏ | Fast-fail vs long waiting |
| Caller cancellation | Drop caller/timeout logical operation | No orphaned requests/retries |
| Retry layer disabled | Switch policy | Throughput vs amplification effect |
| CPU/GC pressure ở client | Isolated CPU limit/injected load | P99, thread starvation, recovery |
| Multiple bursts | 3 spikes cách nhau 30 giây | Backlog/circuit state có được reset không |

### 18.1. Thứ tự thí nghiệm

Nên chạy:

1. **No-fault baseline:** biết config hoạt động khi upstream khỏe.
2. **Spike only:** đo overload do offered load.
3. **Fault only:** upstream chậm/throttled ở baseline.
4. **Spike + fault:** kiểm tra tương tác giữa các cơ chế bảo vệ.
5. **Recovery/soak:** tiếp tục ở baseline sau fault và kiểm tra leaks/hysteresis.

Nếu thử cả DNS, TLS, 503, CPU pressure và 1.200 ops/s đồng thời ngay lần đầu, khó quy trách nhiệm cho component nào. Cần kiểm soát variables như thí nghiệm khoa học.

### 18.2. Xác thực fault thực sự được tạo

Ví dụ muốn mô phỏng “remote xử lý 400 ms”:

- Stub/server đo latency request handler ~400 ms.
- Client đo time-to-headers, total operation latency và deadline.
- Phía generator đo offered rate và response status.

Nếu không có bằng chứng stub thực delay, không kết luận HTTP client handling chậm. Nếu test chỉ dùng `Thread.sleep` phía load generator, nó làm giảm arrivals thay vì làm upstream chậm.

### 18.3. Không bắn fault vào endpoint không được phép

Chỉ thử TCP reset, mTLS failure, proxy manipulation, load spike hoặc `429/503` storm trên **local test stub/staging có phê duyệt**. Không gây quá tải external third-party production bằng cách “đo hiệu năng” khi chưa được cho phép; điều đó có thể gây ngừng dịch vụ, quota cost và điều khoản sử dụng bị vi phạm.

## 19. So sánh A/B configurations công bằng

Một lần tối ưu được cho là thành công khi cùng workload và điều kiện đo, cấu hình B cải thiện mục tiêu **không gây thoái hóa mức chấp nhận được ở dimensions khác**.

### 19.1. Các yếu tố phải giữ cố định

- Cùng code functional behavior, response schema, request mix và IDs distribution.
- Cùng JVM version, GC, heap, CPU quota, transport protocol, TLS/proxy.
- Cùng upstream stub capacity, response delay/error schedule.
- Cùng arrival-rate profile và peak duration.
- Cùng timeout/deadline/retry budget, trừ tham số được thử nghiệm có chủ đích.
- Cùng metrics sampling/cardinality configuration.
- Cùng warm-up và duration recovery observation.
- Cùng version load generator và số VUs có headroom.

Chỉ thay một tham số nếu có thể, ví dụ max concurrent 32 → 64. Nếu thay pool, timeout, retry và executor đồng thời, không thể biết thành phần nào làm TTR thay đổi.

### 19.2. Bảng báo cáo minh họa

| Metric | A: queue lớn, retries 3 | B: bounded queue, retries 1 | Đánh giá |
| --- | ---: | ---: | --- |
| Baseline p95 | 180 ms | 185 ms | Gần tương đương |
| Spike max goodput | 500 ops/s | 520 ops/s | B tốt hơn nhẹ |
| Spike local rejects | 1% | 12% | B shed sớm; cần xét policy |
| Spike p99 of success | 5.000 ms | 1.100 ms | B giảm tail latency |
| Retry factor peak | 2,7 | 1,3 | B giảm load amplification |
| Peak queue depth | 18.000 | 128 | B giữ memory bounded |
| TTR (W=30 s) | 150 s | 25 s | B hồi phục nhanh hơn |
| Post-spike 5-min errors | 2,0% | 0,1% | B ổn định hơn |

**Các số đều là giả định, không phải kết quả đo đã thực hiện.** B có thể có nhiều rejections hơn trong spike nhưng giữ được deadline/khả năng phục hồi; việc chấp nhận B phụ thuộc hợp đồng người dùng, business priority và error budget. Không ẩn tỷ lệ shed khi trình bày p99 đẹp hơn.

### 19.3. Repetitions và sai số

Một thí nghiệm performance có nhiễu từ JIT, CPU scheduling, GC, network và exporter. Chạy nhiều repetitions, đổi thứ tự A/B nếu có thể, xem median, spread (IQR/min-max), và phân tích distributions theo phase; đừng đưa ra kết luận từ một run. Không so sánh p99 từ 20 samples với p99 từ 10.000 samples như cùng mức tin cậy.

### 19.4. Chi phí của cơ chế bảo vệ

Fast-fail tăng controlled rejection trong peak nhưng giảm phí xử lý dead work và giữ hệ thống hồi phục. Nhưng nếu business không thể mất đơn hàng, cần architecture giữ durable queue ở upstream ingress/message broker với capacity và backpressure riêng; **không** đặt hàng đợi vô hạn trong HTTP client process. Giải pháp đúng phụ thuộc hợp đồng giao hàng/ordering/idempotency, không chỉ một tham số timeout.

## 20. Playbook điều tra: tải đã hạ nhưng hệ thống vẫn chậm

**Tình huống:** lúc 14:00, load generator nhảy từ 200 lên 1.200 ops/s; 14:01 hạ về 200 ops/s; đến 14:04 p95 vẫn >1 giây, dù partner báo service time bình thường.

### Bước 1. Xác nhận tải thực và ranh giới đo

- Generator **đã giảm actual started arrivals** hay chỉ giảm mục tiêu theo script?
- `dropped_iterations` có xuất hiện làm lệch phase không?
- Có một consumer/cron/background job tiếp tục gửi requests qua cùng client không?
- RPS upstream có đang > baseline vì **retries tồn đọng** không?
- Có các requests từ các tenants khác dùng chung connection provider không?

Đừng kết luận “hệ thống không hồi phục” khi generator thực ra vẫn đang áp lưu lượng cao hoặc hidden workloads chưa được thống kê.

### Bước 2. Phân rã operation latency

Lập bảng theo timestamp:

| Phần thời gian | Metric/signal | Ý nghĩa |
| --- | --- | --- |
| Admission wait | Bulkhead semaphore wait/reject | Có bị queue trước HTTP không? |
| Executor queue | Executor queued, thread count | Blocking thread starvation? |
| Pool acquire | Pending connections, acquire timer | Chờ socket/HTTP2 stream? |
| HTTP exchange | Client attempts duration/status | Remote/network time |
| Backoff | Retry scheduler queue/time | Có retry debt không? |
| Decode/business | DTO processing/operation duration | CPU/serialization bottleneck? |
| Caller remaining deadline | Deadline expiry/cancel count | Dead work còn được xử lý? |

Nếu `http.client.requests` p95 là 200 ms nhưng `partner.operation.duration` p95 là 2 giây, nguyên nhân có thể ở admission/queue/backoff, không nhất thiết remote HTTP. Nếu ngược lại, xem connection pool, network và partner.

### Bước 3. Xác định backlog và tuổi công việc

Queue depth giảm từ 10.000 xuống 1.000 là tiến triển, nhưng queue oldest-item age 10 giây khi caller deadline 2 giây nghĩa là vẫn còn nhiều **dead work**. Đo:

- Queue depth và oldest-item age.
- In-flight request age distribution.
- Number of requests vượt deadline vẫn giữ resources.
- Future/subscription cancellations thực sự cleanup không.
- Pool pending acquire timeout/rejection và executor queue size.

Không chỉ “chờ đến khi queue tự hết”: nếu hàng đợi vô hạn hoặc requests retry trùng, backlog có thể được tái tạo liên tục.

### Bước 4. Xem circuit breaker, retry và rate limiter

- Breaker có còn OPEN/HALF_OPEN không?
- Probe calls được giới hạn hay tất cả requests cùng thử lại?
- `Retry-After` có bị hiểu sai là milliseconds thay vì seconds/HTTP-date?
- Backoff timers có bị lên lịch quá nhiều, giữ memory không?
- Retry budget áp dụng theo logical operation hay từng attempt reset?
- Rate limiter có bị backlog của các requests đã hết deadline chiếm quota không?

Circuit breaker đóng lại không đủ: nếu queue/retry amplification vẫn cao thì đường xử lý chưa ổn định.

### Bước 5. Xem tài nguyên client và upstream

- CPU, JVM GC pauses/heap, open file descriptors/sockets.
- TLS handshake/connection churn, proxy saturation.
- Reactor Netty event loop blocked/queued tasks.
- Upstream concurrency/503/429 và latency.
- Telemetry exporter có blocking/log storm làm tốn CPU/disk không?

Nếu upstream đã khỏe nhưng client còn saturation, không tăng max connections ngay; trước tiên xem dangling operations, missing cancellation và queue ownership.

### Bước 6. Thử một thay đổi có chủ đích

Ví dụ **đặt maxAcquireWait=50 ms** và **pendingAcquireMaxCount=128** rồi chạy lại cùng spike, đo local rejection, operation success/goodput, p95/p99, memory và TTR. Nếu kết quả xấu hơn ở business SLO, rollback hoặc điều chỉnh. Không thay đồng thời hàng loạt tham số để “test tuning” rồi mất khả năng suy ra nguyên nhân.

### Bước 7. Xác nhận hồi phục bền vững

Sau offered load downshift:

1. Goodput đạt SLO.
2. P95/p99 đạt thresholds trong cửa sổ đủ dài.
3. Error/reject/cancellation rates trở lại nền.
4. Pending queue, pool wait và in-flight trở về bound.
5. Retry factor gần 1 và circuit state ổn định.
6. Không thấy resource leak trong soak sau spike.

Tính TTR theo cửa sổ `W` đã chốt **trước thí nghiệm**, không chỉnh thresholds sau khi nhìn số để làm report pass.

## 21. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ báo cáo throughput cao nhất | Không phản ánh timeout/rejection/recovery | Báo goodput, tail, TTR |
| Dùng 1.000 fixed VUs và gọi đó là 1.000 RPS | Closed-loop load giảm khi latency tăng | Dùng arrival-rate khi phù hợp |
| Không đo `dropped_iterations` | Generator không phát đủ tải | Kiểm tra generator headroom |
| So sánh run có upstream delay khác nhau | Bài test không cùng workload | Giữ stub/service profile cố định |
| Gộp logical operations và HTTP attempts | Che retry amplification | Hai lớp metrics rõ |
| Chỉ nhìn HTTP 200 successful latency | Survivorship bias | Đo errors, rejects, caller deadline |
| Gán local bulkhead rejection thành remote 503 | Sai error source | Phân loại local/remote/transport |
| Xem pool trống là đã hồi phục | Breaker có thể OPEN, tất cả calls fail-fast | Đo operation goodput |
| Lấy p95 một giây làm TTR | Dao động ngắn gây false recovery | Stable window W liên tục |
| Tính TTR từ khi spike bắt đầu | Không đo phục hồi sau downshift | Đặt `t₂` bằng offered-load downshift |
| Tăng max connections để giảm acquire queue | Có thể overload partner | Tune theo quota và end-to-end SLO |
| Dùng queue vô hạn | Tích lũy dead work, OOM, TTR dài | Bounded queue/admission |
| Retry 429/503 ngay lập tức cùng lúc | Retry storm | Backoff+jitter/budget/Retry-After |
| Reset deadline mỗi retry | Operation vượt caller budget | Remaining deadline across attempts |
| Retry POST timeout mà không idempotency | Duplicate business effects | Idempotency key/reconciliation |
| Dùng circuit breaker OPEN như dấu hiệu latency thấp | Từ chối mọi calls | Theo dõi breaker và goodput |
| Coi Reactor concurrency 32 là global limit | Chỉ một pipeline bị giới hạn | Global bulkhead/rate limiter riêng |
| Coi maxConnections là max HTTP/2 concurrent requests | Stream multiplexing | Đo stream concurrency/pending |
| Coi responseTimeout là total logical deadline | Không tính pool acquire/backoff | Operation-level deadline |
| K6 target RPS bằng achieved RPS | Generator drop/queue | Đo actual starts/completions |
| Dùng server stub queue vô hạn | Bottleneck giả khó quan sát | Bounded/simulator được kiểm định |
| Dựa vào một lần run | Nhiễu JIT/GC/CI | Warm-up, repetitions, variation |
| Đo trên CI shared runner và coi số liệu chính thức | CPU contention không kiểm soát | Isolated benchmark resources |
| Dùng p95 nhiều route gộp chung | Che route chậm | Phân tích route/partner bounded |
| Gắn raw URI/user ID vào metrics labels | High cardinality và PII leak | Route template, tags hữu hạn |
| Bật wire logging mọi request trong spike | Tăng CPU/disk và lộ secrets | Sampling/redaction, controlled logging |
| Chỉ kiểm tra spike, không chờ hồi phục | Bỏ sót retry debt/leaks | Recovery và soak phase |
| Coi mọi timeout là server đã rollback | Remote mutation có thể đã commit | Outcome uncertainty/reconciliation |
| Tăng thời gian timeout vô hạn | Queue càng dài, TTR xấu | Deadline consistent và shedding |
| Bắn load spike vào partner production tự phát | Gây thiệt hại/quota/vi phạm | Local/staging approved load |

## 22. Bài tập tình huống có đáp án

**Tình huống 1.** Baseline 200 ops/s, surge 1.200 ops/s, upstream ổn định 700 ops/s. Không drop, không retry, surge 20 giây. Backlog tăng xấp xỉ bao nhiêu?

**Đáp án:** `(1.200 − 700) × 20 = 10.000` operations trong mô hình fluid queue. Thực tế queue/deadlines/rejection sẽ thay đổi kết quả.

**Tình huống 2.** Sau surge, arrivals về 200 ops/s và capacity còn 700 ops/s, backlog 10.000. Thời gian drain lý tưởng?

**Đáp án:** `10.000/(700−200)=20s`. Đây không tự là TTR, vì p95/error/circuit/resource còn có thể chưa đạt ngưỡng.

**Tình huống 3.** k6 được cấu hình 1.200 arrivals/s nhưng `dropped_iterations` tăng và actual starts chỉ 800/s. Có được nói SUT chịu được spike 1.200/s không?

**Đáp án:** Không. Generator không phát đủ load. Phải xử lý VU/resource giới hạn hoặc đánh dấu test inconclusive.

**Tình huống 4.** Closed-loop test 100 users, khi latency tăng thì RPS tự giảm. Số đo có đại diện cho một webhook burst 1.200/s không?

**Đáp án:** Không trực tiếp. Webhook burst thường cần arrival-rate workload; closed-loop phù hợp interactive users có think time.

**Tình huống 5.** 400 logical operations tạo 1.000 outbound attempts. Retry amplification theo cohort?

**Đáp án:** `1000/400=2,5` attempts/operation. Báo cùng distribution/số failures; không chỉ count original calls.

**Tình huống 6.** Khi breaker OPEN, HTTP client latency p95 từ 2 giây giảm còn 100 ms, nhưng 90% operations bị từ chối. Hệ thống đã hồi phục?

**Đáp án:** Chưa. P95 của attempts tồn tại bị thiên lệch; operation success/goodput không đạt.

**Tình huống 7.** Load giảm ở giây 151, metrics đạt điều kiện liên tục từ giây 171 đến hết giây 200 (30 bins). TTR theo định nghĩa stable-start?

**Đáp án:** `171−151=20s`; chỉ xác nhận khi quan sát đủ cửa sổ. Báo rõ `W=30s` và thresholds.

**Tình huống 8.** maxConnections=64 trên WebClient dùng HTTP/2. Có thể khẳng định tối đa 64 concurrent HTTP calls không?

**Đáp án:** Không. Một HTTP/2 connection có thể multiplex nhiều streams. Phải đo stream concurrency, pool/acquire semantics và global bulkhead nếu cần.

**Tình huống 9.** `pendingAcquireTimeout=150ms`, `responseTimeout=1s`, caller budget 2s. Có nghĩa total operation luôn ≤1,15s?

**Đáp án:** Không. Operation còn bao gồm adapter queue, retries, backoff, decode và các pha khác. Cần outer deadline tính remaining budget.

**Tình huống 10.** Caller timeout sau 2 giây, nhưng executor queue giữ job 20 giây rồi gửi request. Vì sao TTR xấu?

**Đáp án:** Hệ thống xử lý dead work, chiếm capacity sau khi caller đã bỏ. Dùng bounded queue, queue-age/deadline checks và cancel pending work.

**Tình huống 11.** Để “giải quyết 503”, team nâng retries từ 1 lên 5 ngay, không jitter. Nguy cơ?

**Đáp án:** Retry storm làm upstream thêm quá tải; attempt rate tăng, queue/phí CPU/connection tăng và TTR có thể kéo dài. Cần retry budget, backoff+jitter, rate limiting/circuit breaker.

**Tình huống 12.** Một POST timeout sau khi gửi hết body. Client có nên tự động gửi lại với idempotency key mới?

**Đáp án:** Không. Remote có thể đã commit. Cần idempotency key ổn định qua attempts, reconciliation và contract an toàn.

**Tình huống 13.** Team đo p95 chỉ với responses `200` và thấy cải thiện từ 500ms còn 200ms sau khi bật fast-fail. Nhưng success giảm từ 95% xuống 50%. Kết luận?

**Đáp án:** Không thể gọi là cải thiện toàn diện. Goodput/availability có thể giảm. So sánh operation-level outcomes, latency và error budget cùng lúc.

**Tình huống 14.** Stub có Semaphore(40) nhưng executor fixed 96 threads dùng unbounded queue. `503` ít xuất hiện dù có spike; tại sao?

**Đáp án:** Requests có thể chờ trong executor queue **trước** khi đến Semaphore; test đang đo hàng đợi ẩn. Dùng bounded executor/admission rõ và theo dõi stub queue.

**Tình huống 15.** Circuit breaker đã CLOSED nhưng client pool pending còn 2.000 requests; p95 operations >3s. Đã hồi phục?

**Đáp án:** Chưa. TTR phải bao gồm latency, queue/pool saturation, goodput và error rate, không chỉ breaker state.

**Tình huống 16.** K6 aggregated p95 = 420 ms cho toàn bộ baseline, spike và recovery. Có tính được TTR không?

**Đáp án:** Không. Cần time series gắn mốc downshift và stable window; summary không cho biết khi nào hệ thống ổn định trở lại.

**Tình huống 17.** App có 2.000 req/s nhưng remote partner chỉ nhận 800/s, phần còn lại local rejected. Báo cáo nào cần bổ sung?

**Đáp án:** Offered/actual logical starts, local rejected, goodput và HTTP attempts phải được tách. Chỉ xem remote RPS khiến tưởng application xử lý ít tải.

**Tình huống 18.** Đợt spike hết và p95 ngay lập tức thấp, nhưng GC/heap tăng liên tục trong 10 phút. Hệ thống đạt tiêu chí?

**Đáp án:** Chưa thể kết luận khỏe. Cần post-spike soak/resource leak thresholds; có thể memory leak dù latency tạm ổn.

## 23. Checklist trước, trong và sau bài kiểm thử spike

### Trước khi chạy

- [ ] Thí nghiệm có mục tiêu rõ: spike factor, hold duration, baseline và TTR target.
- [ ] Đã thống nhất **offered logical operations** khác HTTP attempts và goodput.
- [ ] Workload open-/closed-loop được chọn phù hợp nghiệp vụ, có bằng chứng planned/started rates.
- [ ] Chỉ sử dụng local/staging đã phê duyệt, không stress partner production vô phép.
- [ ] Test data/auth/tenant, URI distribution, method mix, payload sizes, cache hit ratio được ghi rõ.
- [ ] Generator có VUs/CPU/memory/network headroom và `dropped_iterations` được theo dõi.
- [ ] Stub/partner capacity, response delay/status mix, fault profile được kiểm định.
- [ ] Spring RestClient/WebClient/JDK HttpClient transport thực và phiên bản đã được ghi.
- [ ] Pool/max connections/pending acquire, executor/bulkhead, timeouts, retry/circuit policies đã được lưu cùng run.
- [ ] Warm-up và baseline đủ dài để có số liệu đáng tin.
- [ ] Có metrics theo timestamp cho generator, logical operation, HTTP attempt, pool, breaker, GC và upstream.
- [ ] P95/p99 histogram/window, missing-data policy và error taxonomy được định nghĩa.
- [ ] `R(t)`, recovery window `W` và mốc downshift `t₂` được cố định trước test.

### Trong spike

- [ ] Đo actual offered/started rate, không chỉ target profile.
- [ ] Có goodput, success/error/rejection/timeout theo logical operations.
- [ ] Có HTTP attempt rate/status/error, retry amplification và backoff.
- [ ] Có pool pending/acquire, active connections, executor queue, global bulkhead rejections.
- [ ] Có p95/p99 theo operation và HTTP attempt với population rõ ràng.
- [ ] Theo dõi oldest queued work và deadline-expired in-flight operations nếu có.
- [ ] Theo dõi remote `429/503`, response latency và Retry-After adherence.
- [ ] Không gắn IDs/token/raw URL vào metric labels hoặc log full request bodies.
- [ ] Có safety stop nếu staging/producer/partner resource limits bị vượt.

### Khi hạ tải và đo recovery

- [ ] Ghi timestamp actual offered load trở lại baseline.
- [ ] Không dừng telemetry khi spike hết; giữ recovery/soak phase đủ dài.
- [ ] Không coi pool trống hoặc HTTP p95 đẹp khi breaker OPEN là recovered.
- [ ] Cần stable window liên tục đạt goodput, p95/p99, error, queue/inflight và retry criteria.
- [ ] TTR báo cùng `W`, thresholds, observation horizon; không recovered thì báo censored/inconclusive.
- [ ] Kiểm tra các retry timers, cancelled futures/streams, pending acquire và thread/socket cleanup.
- [ ] Kiểm tra GC/heap/CPU và leak sau spike, không chỉ transient latency.
- [ ] Đã so sánh với baseline và các runs lặp lại bằng cùng workload.

### Khi quyết định tuning

- [ ] Có một giả thuyết bottleneck được hỗ trợ bằng metrics.
- [ ] Thay ít tham số cùng lúc; pool/queue/retry/breaker adjustments không bị trộn tùy tiện.
- [ ] Tránh queue vô hạn, total deadline reset mỗi attempt và retry storm.
- [ ] Cân đối goodput, local shedding, tail latency, memory/CPU và TTR.
- [ ] Không đánh đổi authorization/data integrity để lấy throughput.
- [ ] Đã kiểm tra HTTPS/proxy/HTTP2/connection reuse khác biệt giữa benchmark và production.
- [ ] Có rollback plan và accepted error-budget criteria.

**Ghi nhớ:** **Spike test** trả lời hệ thống phản ứng ra sao khi offered load tăng đột ngột; **recovery test** trả lời mất bao lâu để goodput, tail latency, error rate và queue/pool trở về ổn định **sau khi tải đã hạ**. Tính TTR bằng cửa sổ liên tục, không bằng một điểm p95 tốt. Giới hạn hàng đợi, concurrency và total deadline để tránh xử lý công việc đã hết giá trị; kiềm chế retry amplification để không khuếch đại overload. Mỗi báo cáo phải công khai offered-vs-achieved load, attempts-vs-operations, controlled rejection, resource saturation, cách định nghĩa recovery và độ biến thiên qua các runs. Một hệ thống bảo vệ được tài nguyên và phục hồi nhanh có thể đáng tin cậy hơn hệ thống cố xử lý tất cả requests nhưng mất nhiều phút để trở lại bình thường.







