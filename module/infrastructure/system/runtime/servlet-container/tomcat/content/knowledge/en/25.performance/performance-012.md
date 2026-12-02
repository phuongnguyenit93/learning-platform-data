# Kiểm thử tải tăng dần, tải đột biến và tải kéo dài

Khi vận hành **Apache Tomcat** như servlet container cho ứng dụng web Java, hiệu năng không thể được đánh giá bằng một lần gọi API thành công hoặc một phép đo tốc độ khi chỉ có một người dùng. Tomcat có HTTP Connector, worker threads, connection queue, JVM heap/GC, Servlet, session, JNDI DataSource và các dependency phía sau. Mỗi thành phần có thể trở thành nút thắt ở một kiểu lưu lượng khác nhau.

Ba hình thức kiểm thử quan trọng là:

- **Tải tăng dần (ramp/stress):** tăng áp lực có kiểm soát để tìm điểm bắt đầu suy giảm, giới hạn capacity và hình thái lỗi.
- **Tải đột biến (spike):** kiểm tra khả năng tiếp nhận, giới hạn và phục hồi khi lưu lượng tăng mạnh trong thời gian ngắn.
- **Tải kéo dài (soak/endurance):** duy trì tải ổn định đủ lâu để phát hiện memory leak, connection leak, session churn, cache growth và suy giảm tích lũy.

Bài học thuộc chương **Hiệu năng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, tập trung vào thiết kế test có thể lặp lại, chỉ số có định nghĩa và quyết định vận hành dựa trên dữ liệu. **Chỉ tạo tải lên hệ thống bạn quản lý và được phép thử**, ưu tiên staging cô lập dữ liệu và người dùng production.

## 1. Kiểm thử hiệu năng phải trả lời câu hỏi nào?

Một phép kiểm thử có ích cần đánh giá:

1. **Capacity:** hoàn tất được bao nhiêu request hoặc business transactions ở chất lượng yêu cầu?
2. **Latency:** p95/p99 phản hồi thay đổi thế nào khi tải tăng?
3. **Reliability:** bao nhiêu thao tác thành công ở mức HTTP và nghiệp vụ?
4. **Saturation:** CPU, Tomcat threads, connection queue, JDBC pool, database hoặc downstream nào cạn trước?
5. **Recovery:** khi tải giảm, độ trễ, lỗi, heap và connection count có về baseline?
6. **Endurance:** sau hàng giờ, throughput và tài nguyên có drift hay leak?
7. **Deployment safety:** WAR/JDK/Connector mới có cải thiện hiệu năng mà không phá session hoặc chức năng?

Một số liệu **10.000 RPS** vô nghĩa nếu phần lớn request trả lỗi, chỉ đọc cache nóng không đại diện production hoặc không hoàn thành transaction nghiệp vụ.

### 1.1. Thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa |
|---|---|
| VU (virtual user) | Tác nhân giả lập luồng hành động người dùng |
| Concurrent users | Số người/phiên hoạt động đồng thời theo mô hình test |
| In-flight requests | Số HTTP requests chưa hoàn thành tại một thời điểm |
| RPS | HTTP requests/giây, không tự bằng transactions/giây |
| Arrival rate | Tốc độ khởi tạo thao tác/request độc lập với latency nếu tool hỗ trợ |
| Think time | Thời gian nghỉ giữa các hành vi của user |
| Throughput | Số request hoặc transactions hoàn tất mỗi giây |
| p95/p99 | 95%/99% mẫu latency không vượt quá giá trị phân vị tương ứng |
| Saturation | Mức sử dụng tài nguyên tới gần giới hạn |
| Error budget | Phần lỗi được phép theo SLO |

### 1.2. Phân biệt một request với một transaction

Ví dụ luồng checkout:

~~~text
1. GET  /orders/catalog
2. GET  /orders/items/{id}
3. POST /orders/cart
4. POST /orders/checkout
5. GET  /orders/receipt/{id}
~~~

Một **business transaction checkout** gồm nhiều HTTP requests. Theo dõi RPS là cần thiết nhưng chưa cho biết số checkout hoàn thành. Nên đo cả **business success rate** và **business transaction duration**.

## 2. Topology kiểm thử Tomcat end-to-end

~~~mermaid
flowchart LR
    LG["Load generator"]
    Proxy["Reverse proxy / LB"]
    TA["Tomcat A<br/>Connector + Servlet"]
    TB["Tomcat B<br/>Connector + Servlet"]
    PA["JNDI pool A"]
    PB["JNDI pool B"]
    DB[("Database")]
    Ext["Cache / External APIs"]
    Obs["Metrics / Logs / Traces"]

    LG -->|"HTTPS"| Proxy
    Proxy --> TA
    Proxy --> TB
    TA --> PA
    TB --> PB
    PA --> DB
    PB --> DB
    TA --> Ext
    TB --> Ext
    TA --> Obs
    TB --> Obs
    Proxy --> Obs
    DB --> Obs
~~~

| Tầng | Điểm nghẽn | Tín hiệu |
|---|---|---|
| Load generator | Không tạo đủ tải, hết CPU/bandwidth/sockets | Actual RPS không đạt target, dropped iterations |
| Proxy | Upstream limits, TLS/connection, timeout | 502/503/504, upstream timing |
| Tomcat Connector | Busy threads, maxConnections, accept queue | Backlog, tail latency, reset/timeout |
| Servlet/application | Lock contention, blocking, lỗi code | Thread dump, route latency, 5xx |
| JVM | CPU, heap, GC pause | GC logs, heap sau GC, CPU |
| JNDI pool | Borrow wait, pool exhausted | Active gần max, idle 0, waiters |
| Database | Lock waits, slow SQL, max connections | Query/transaction latency, lock metrics |
| Session/cache | Large session, cache miss/replication | Heap, hit ratio, active sessions |
| External service | Quota, rate limit, retry storms | Downstream timeout, 429/5xx |

Một chỉ số throughput ở client chỉ là kết quả cuối. Muốn biết vì sao throughput dừng tăng, phải thu dữ liệu ở các tầng tạo ra giới hạn đó.

## 3. Load, ramp, stress, spike và soak khác nhau

~~~mermaid
flowchart TD
    T["Kiểm thử hiệu năng"]
    Baseline["Baseline<br/>tải thấp, ổn định"]
    Load["Load<br/>tải dự kiến"]
    Ramp["Ramp / Stress<br/>tăng theo nấc"]
    Spike["Spike<br/>tăng và giảm gấp"]
    Soak["Soak<br/>duy trì lâu"]

    T --> Baseline
    T --> Load
    T --> Ramp
    T --> Spike
    T --> Soak
~~~

| Loại | Đường tải | Câu hỏi |
|---|---|---|
| Baseline | Thấp và ổn định | Hệ thống bình thường mất bao lâu? |
| Load | Mức dự kiến | Đạt SLO ở tải thông thường và tải đỉnh? |
| Ramp/stress | Tăng theo nấc đến gần/vượt giới hạn | Capacity và điểm suy giảm ở đâu? |
| Spike | Tăng nhanh rồi giảm | Chịu được xung tải và hồi phục không? |
| Soak | Giữ tải nhiều giờ | Có leak hoặc xu hướng chậm dần không? |

Ba bài test chính nên dùng **cùng tập hành vi ứng dụng và cách đo**, nhưng thay đổi dạng đường tải, thời gian giữ và tiêu chí kết thúc. Không chạy mọi loại test với một cấu hình chung rồi đổi tên.

## 4. Closed model và open model

### 4.1. Closed model: mỗi VU chờ response rồi tiếp tục

~~~text
Virtual user:
  request -> đợi response -> think time -> request tiếp theo
~~~

Nếu server chậm, mỗi VU hoàn tất ít thao tác hơn, nên RPS tự giảm. Mô hình này thích hợp cho một tập người dùng hữu hạn đang tương tác và chờ màn hình.

**ramping-vus** trong k6 là một ví dụ closed model.

### 4.2. Open model: arrivals tiếp tục đến theo lịch

~~~text
Time:       0s    1s    2s    3s
Arrivals:  200   200   200   200 iterations/s
~~~

Ngay khi latency tăng, công cụ vẫn cố bắt đầu số iteration theo target, miễn generator đủ tài nguyên.

k6 **constant-arrival-rate** và **ramping-arrival-rate** hỗ trợ mô hình này.

### 4.3. Tại sao lựa chọn mô hình quyết định kết luận?

Giả sử ở tải thấp response chỉ mất 100 ms nhưng khi server nghẽn response mất 2 giây. Với 100 VU chờ nhau, các VU gửi request mới chậm hơn; throughput quan sát được có thể sụt do chính script sinh ít yêu cầu hơn.

Với arrival-rate test, incoming load tiếp tục đến đúng kế hoạch, làm bộc lộ queueing, saturation, timeout và shedding.

### 4.4. Coordinated omission và dropped iterations

**Coordinated omission** là sai lệch đo khi hệ thống chậm khiến load generator cũng giảm nhịp gửi request, bỏ qua một phần trường hợp người dùng lẽ ra phải chờ.

Open model có thể hạn chế sai lệch này nhưng phải đo:

- Target arrival rate so với actual.
- Số dropped iterations.
- Generator CPU, network và available VUs.
- Response time và timeout của cả request lỗi.
- Những iteration không được bắt đầu có được tính vào test outcome không.

Không tuyên bố đã kiểm tra 500 RPS chỉ vì file script ghi target=500.

## 5. Concurrency, throughput và latency

Một quan hệ trực giác trong hệ thống ổn định là **Little's Law**:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số request trung bình đang nằm trong phạm vi hệ thống đo.
- \(\lambda\): throughput trung bình theo đơn vị request/giây.
- \(W\): thời gian lưu trú trung bình của request trong phạm vi đó.

Ví dụ giả định: 200 request/giây, thời gian lưu trú 0,25 giây tương ứng khoảng 50 request đồng thời trung bình trong một hệ thống ổn định.

**Không áp dụng trực tiếp cho giai đoạn ramp nhanh, spike, timeout không được tính đầy đủ hoặc những metric không cùng phạm vi.** Số VU cũng không trực tiếp bằng in-flight HTTP requests vì VU có thể đang think time.

### 5.1. Khi bắt đầu quá tải

~~~text
Arrival tăng
  -> Hàng đợi dài
  -> Thời gian chờ tăng
  -> p95/p99 tăng
  -> Timeout/retry tăng
  -> Throughput hoàn tất chững hoặc giảm
~~~

Capacity không đơn thuần là mức CPU 100%. JDBC pool, DB lock hoặc downstream rate limit có thể tạo trần trước đó.

## 6. Thiết kế workload đại diện production

Cùng 1.000 RPS nhưng cơ cấu endpoint khác nhau tạo áp lực khác nhau.

| Hành vi | Tỷ lệ minh họa | Dependency quan trọng |
|---|---:|---|
| GET danh mục | 50% | Cache/DB read |
| GET chi tiết | 25% | DB/cache, JSON serialization |
| GET giỏ hàng | 15% | Session, DB |
| POST checkout | 8% | Transaction, payment sandbox |
| GET trạng thái đơn | 2% | DB, auth |

Tỷ lệ trên chỉ là ví dụ. Trong dự án thật, lấy phân phối theo logs và user journeys, có xét giờ cao điểm, geographic distribution và các loại tài khoản.

### 6.1. Dữ liệu thử phải đa dạng

- Nhiều product IDs/order IDs, tránh 100% cache-hit.
- Response sizes và quyền truy cập khác nhau.
- Session hoặc token hợp lệ.
- Kết quả cache-hit/cache-miss tương ứng thực tế.
- Payload request với kích thước có tính đại diện.
- Một số trạng thái lỗi/validation có chủ đích.
- Giao dịch có đọc/ghi DB khi hệ thống thực cần.

Một script GET lặp cùng URL không phản ánh checkout, transaction lock, permission check và session behavior.

### 6.2. Tách biệt dữ liệu và side effects

Không tạo hàng loạt giao dịch production hoặc dùng thẻ thanh toán/thông tin khách hàng thật. Dùng staging, sandbox payment, test tenant, synthetic data, idempotency keys và quy trình cleanup.

Nếu một dependency bên ngoài không thuộc phạm vi được phép load test, cần mock hoặc giới hạn traffic tới nó.

### 6.3. Mô phỏng user authentication đúng

Nếu application dùng HttpSession, cần giữ JSESSIONID cookie đúng và không tạo session mới vô tình mỗi request. Nếu dùng bearer token, token test phải còn hiệu lực và có quyền phù hợp.

Không dùng một endpoint public không authentication để kết luận capacity của toàn ứng dụng có auth/DB/transaction.

## 7. Định nghĩa SLO và điều kiện dừng trước test

Ví dụ một bộ tiêu chí được định nghĩa trước:

| Hạng mục | Cách đánh giá |
|---|---|
| HTTP success | Lỗi 5xx không vượt ngân sách |
| Business success | Checkout hoặc thao tác trọng tâm thành công |
| Latency | p95/p99 dưới mục tiêu từng route |
| Throughput | Actual đạt target, không có missed arrivals đáng kể |
| JDBC | Borrow wait/timeout trong giới hạn |
| JVM/Connector | Không chạm vùng nguy hiểm kéo dài |
| Recovery | Metrics trở lại baseline sau giảm tải |
| Endurance | Không có memory/connection/session drift bất thường |

Các ngưỡng phải lấy từ yêu cầu dịch vụ. Không có một p95 hoặc error rate chung cho mọi webapp.

### 7.1. Abort/kill switch

Đặt quyền và phương án dừng test rõ ràng. Dừng khi có mất tính toàn vẹn dữ liệu, DB ảnh hưởng dịch vụ khác, lỗi/timeout vượt ngưỡng an toàn, JVM hoặc DB có nguy cơ crash, hoặc generator phát traffic ngoài rate cap.

Nếu test trên production được cho phép đặc biệt, cần test window, owner trực, người có quyền abort và kế hoạch bảo vệ dữ liệu.

## 8. Chuẩn bị môi trường và baseline

Trước khi chạy:

1. Ghi Tomcat version, Java/JDK, WAR checksum và release.
2. Ghi Connector protocol, maxThreads, maxConnections, acceptCount, keepalive.
3. Ghi JVM heap settings, GC, CPU/memory container limits.
4. Ghi JNDI pool factory, kích thước tối đa, borrow timeout.
5. Ghi DB version, dataset, index/schema và query plan quan trọng.
6. Ghi LB/proxy routing, TLS termination, timeout, session affinity.
7. Ghi số node Tomcat, không thay đổi ngoài kế hoạch.
8. Warm up JIT, connection pool và cache theo protocol thống nhất.
9. Bật metrics/logs/traces với timestamp được đồng bộ.
10. Chạy baseline và kiểm tra generator khỏe.

### 8.1. Warm-up và cold-start

JVM classloading, JIT compilation, lazy Servlet initialization, DB pool và cache có thể khiến request đầu chậm. Phân biệt:

- **Cold-start test:** quan tâm traffic ngay sau deploy/startup.
- **Warm steady-state test:** quan tâm capacity khi hệ thống đã sẵn sàng.

Không bỏ qua cold-start latency nếu bài toán vận hành yêu cầu nhận traffic ngay sau rolling deployment.

### 8.2. Cố định biến

Không đồng thời đổi JDK, heap, WAR, proxy rule và DB pool khi chỉ muốn xác định tác động của maxThreads. Ghi cấu hình cùng dữ liệu test để có thể so sánh lại.

## 9. Chọn công cụ sinh tải

| Công cụ | Điểm mạnh | Lưu ý |
|---|---|---|
| k6 | Kịch bản JavaScript, ramping-VUs, arrival-rate | Cần hiểu executor và generator capacity |
| Apache JMeter | Test Plan/Thread Group phong phú | Thread Group không tự tương đương fixed arrival rate |
| Gatling | Code-based scenarios và mô hình injection | Cần tách workload model khỏi ứng dụng thực |
| Vegeta/HTTP tools | Thử HTTP rate đơn giản | Khó mô tả hành trình user nhiều bước |
| Browser RUM | Trải nghiệm người dùng thật | Không thay thế capacity load test |

Các ví dụ sau sử dụng **k6** để diễn giải cụ thể; không yêu cầu phải dùng một công cụ nhất định.

### 9.1. Load generator cũng có thể là bottleneck

Cần đo CPU/RAM/sockets/network của generator, số dropped iterations, actual RPS so target, lỗi TLS/DNS và chi phí script.

Nếu generator không tạo đủ tải, không kết luận Tomcat đã đạt capacity.

## 10. Mẫu request và kiểm tra response bằng k6

Ví dụ workload đọc danh mục trên môi trường staging:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';
const TOKEN = __ENV.TEST_TOKEN || '';

export default function () {
  const params = {
    headers: {
      Accept: 'application/json',
      ...(TOKEN ? { Authorization: 'Bearer ' + TOKEN } : {}),
    },
    tags: { endpoint: 'catalog' },
    timeout: '10s',
  };

  const res = http.get(BASE + '/api/catalog?category=books', params);

  check(res, {
    'catalog status 200': (r) => r.status === 200,
    'catalog JSON': (r) =>
      (r.headers['Content-Type'] || '').includes('application/json'),
  });

  sleep(1);
}
~~~

Đây là kịch bản học tập đơn giản, không mô phỏng toàn bộ business workflow. Test thật cần thêm phân phối endpoint, cache miss, cookie/session, POST/PUT, data setup/cleanup và business outcome assertions.

### 10.1. Phân biệt HTTP errors và check failures

k6 ghi nhận **checks** riêng. Một check không pass **không tự biến HTTP status thành 500**. Phải đo cả http_req_failed, check pass rate và business success.

Nếu endpoint có response 4xx hợp lệ ở một testcase, xác định expected status rõ để không nhầm validation test thành server outage.

## 11. Kiểm thử tải tăng dần: thiết kế nấc tải

**Ramp test** tăng lưu lượng có kiểm soát để tìm điểm bắt đầu suy giảm và giới hạn capacity, thay vì chỉ tìm một con số RPS tối đa.

~~~text
Traffic
  ^
  |                     _________ 120% tải dự kiến
  |             _______|
  |     _______| 100% tải dự kiến
  |____| 50%
  +--------------------------------> Time
    Warm  Step1 Step2 Step3 Recovery
~~~

Cần xác định:

- Tải cơ sở, tải bình thường và tải đỉnh dự kiến từ telemetry.
- Các nấc VU hoặc arrival rate và thời gian giữ mỗi nấc.
- Phần warm-up và đoạn recovery.
- Workload mix/think time/session không đổi giữa các nấc.
- Metric để đánh giá SLO và bottleneck ở từng nấc.
- Giới hạn an toàn, abort conditions và người có quyền dừng.
- Cách làm sạch dữ liệu test sau khi hoàn tất.

### 11.1. Vì sao cần nấc giữ ổn định?

Nếu cứ tăng tải liên tục mỗi vài giây, queue, GC, JDBC pool và DB chưa có thời gian phản ánh steady-state. Có thể bỏ lỡ điểm mà throughput đã chững hoặc nhầm JIT warm-up với saturation.

Giữ nấc đủ lâu tùy latency, transaction duration, chu kỳ GC và autoscaling, không mặc định thời gian ngắn là đủ cho mọi ứng dụng.

### 11.2. Capacity được xác định theo chất lượng

Nếu ứng dụng đạt 500 RPS nhưng p95 vượt SLO và 5xx tăng, đây không phải capacity vận hành chấp nhận được.

**Operational capacity** là tải cao nhất được duy trì trong điều kiện đáp ứng các tiêu chí chất lượng và an toàn đã định.

### 11.3. Stress test vượt expected peak

Chỉ stress lên vùng quá tải trong staging hoặc môi trường đã được phê duyệt, có rate cap và abort. Không nhất thiết stress tới lúc Tomcat crash nếu giới hạn đã đủ rõ để đưa ra quyết định capacity.

## 12. Ví dụ k6 ramping-vus (closed model)

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    ramp_users: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 20 },
        { duration: '4m', target: 20 },
        { duration: '2m', target: 50 },
        { duration: '5m', target: 50 },
        { duration: '2m', target: 80 },
        { duration: '5m', target: 80 },
        { duration: '2m', target: 0 },
      ],
      gracefulRampDown: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
    checks: ['rate>0.99'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const r = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
    tags: { endpoint: 'catalog' },
  });

  check(r, { 'catalog HTTP 200': (res) => res.status === 200 });
  sleep(1);
}
~~~

Những VU counts, durations và thresholds ở ví dụ này **không đại diện SLO thật** và chỉ nên dùng trên staging.

### 12.1. Đọc cấu hình

- startVUs bắt đầu từ 0, tăng và giữ lần lượt 20/50/80 VU.
- gracefulRampDown cho iteration đang chạy một khoảng kết thúc trước khi giảm VU.
- http_req_failed đo những response được coi là lỗi theo expected-response policy của k6.
- checks đo assertion.
- sleep(1) mô phỏng think time trong closed workload.

### 12.2. VU không bằng đồng thời HTTP requests

VU có thể đang ngủ, parse JSON hoặc thực thi nhiều bước ứng dụng. Số 80 VU không thể tự suy ra có 80 HTTP requests cùng lúc, càng không thể suy ra Tomcat cần 80 threads.

Phải đọc **actual RPS, in-flight requests và response latency**.

## 13. Ví dụ ramping-arrival-rate (open model)

Nếu muốn arrivals giữ nhịp theo thời gian ngay khi server chậm:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    ramp_arrivals: {
      executor: 'ramping-arrival-rate',
      startRate: 10,
      timeUnit: '1s',
      preAllocatedVUs: 80,
      maxVUs: 300,
      stages: [
        { duration: '3m', target: 30 },
        { duration: '4m', target: 30 },
        { duration: '3m', target: 60 },
        { duration: '4m', target: 60 },
        { duration: '3m', target: 90 },
        { duration: '4m', target: 90 },
        { duration: '3m', target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
    dropped_iterations: ['count<1'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const r = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
    tags: { endpoint: 'catalog' },
  });

  check(r, { 'catalog HTTP 200': (res) => res.status === 200 });
}
~~~

Mỗi iteration ở đây làm một HTTP GET nên iterations/giây gần tương ứng GETs được bắt đầu nếu generator giữ đúng nhịp. Nếu một iteration có nhiều HTTP requests, arrival rate là **iterations/giây**, không tự bằng RPS.

### 13.1. preAllocatedVUs và maxVUs

- **preAllocatedVUs**: VUs chuẩn bị trước để chạy iteration theo arrival schedule.
- **maxVUs**: trần số VUs có thể dùng khi latency tăng.
- Generator không đủ VUs/capacity sẽ xuất hiện **dropped_iterations**.
- Một script đạt target config nhưng có nhiều dropped iterations chưa thực sự tạo tải đã yêu cầu.
- Tăng VU trên generator không làm Tomcat tăng capacity; chỉ giúp duy trì tốc độ arrivals dự kiến.

### 13.2. Có nên thêm sleep vào open model?

Open model đã định nghĩa nhịp bắt đầu iterations. Nếu thêm sleep(1) vào mỗi iteration, bạn giữ VU lâu hơn và cần nhiều VUs hơn. Vẫn có thể dùng think time trong user journey nhiều bước, nhưng phải hiểu arrival rate đo **số journey được khởi tạo**, không phải từng HTTP call.

## 14. Phân tích kết quả ramp và knee point

Ví dụ **dữ liệu giả lập trên staging**:

| Target arrivals/s | Actual completed req/s | p95 | HTTP 5xx | JDBC borrow wait p95 |
|---:|---:|---:|---:|---:|
| 30 | 30 | 120 ms | 0% | 3 ms |
| 60 | 60 | 180 ms | 0% | 8 ms |
| 90 | 89 | 430 ms | 0,1% | 40 ms |
| 120 | 110 | 1.200 ms | 2,3% | 400 ms |
| 150 | 112 | 3.000 ms | 8% | 1.100 ms |

Bảng này không phải benchmark đo được từ Tomcat thực.

### 14.1. Đọc dữ liệu

- Thông lượng hoàn tất chỉ tăng nhẹ từ target 120 đến 150.
- Latency/lỗi tăng mạnh, gợi ý đã vượt vùng vận hành an toàn.
- JDBC wait tăng có thể là tín hiệu DB pool hoặc DB bottleneck.
- CPU Tomcat có thể vẫn thấp vì threads đang chờ connection.
- Nếu actual arrivals thấp hơn target, kiểm tra dropped_iterations và generator capacity.

Không tăng maxThreads trước khi xem thread dump, JDBC metrics và DB wait conditions.

### 14.2. Knee point không phải ngưỡng crash

Ứng dụng có thể chưa crash nhưng p95 đã vi phạm SLO tại một mức tải thấp hơn đỉnh throughput. Capacity vận hành phải dựa trên **quality gates**, không phải chỉ mức mà JVM vẫn sống.

### 14.3. Ghi theo từng nấc và từng node

~~~text
timestamp, target_arrivals, actual_arrivals, completions
p50, p95, p99, errors, business_success
Tomcat busy_threads/maxThreads
JDBC active/max, idle, waiters
JVM CPU, post_GC_heap, GC_pause
DB query_latency, lock_waits
Proxy upstream_errors, response_time
~~~

Ở cụm hai Tomcat nodes, một node có thể saturate trước vì session affinity hoặc pool sizing không đều; dashboard toàn cụm có thể che lỗi cục bộ.

## 15. Kiểm thử tải đột biến: ý nghĩa và mục tiêu

**Spike test** tăng arrival rate rất nhanh trong thời gian ngắn rồi giảm, mô phỏng flash sale, chiến dịch marketing, client reconnect sau outage hoặc cache stampede.

~~~text
Traffic
  ^
  |           __________
  |          |          |
  |__________|          |____________
  +------------------------------------> Time
     baseline    peak       recovery
~~~

### 15.1. Cần quan sát gì?

- Proxy có mở/giữ upstream connections đủ nhanh không?
- Tomcat maxThreads, maxConnections, acceptCount có tạo queue hoặc reset?
- JDBC pool bị cạn trong bao lâu?
- CPU/GC có peak ngắn hay pause kéo dài?
- Rate limiting/backpressure có chủ đích và có được đo không?
- Sau spike, latency/errors/queue có quay về baseline?
- Client/proxy retries có kéo dài sự cố sau khi spike kết thúc?

### 15.2. Không biến spike test thành tấn công không kiểm soát

Mức spike cần dựa trên forecast/incident history và scope được phép. Có rate cap, abort, test window, isolation và người trực. Không tự gửi spike vào môi trường của bên thứ ba hoặc production chưa được phê duyệt.

### 15.3. Giai đoạn recovery là bắt buộc

Ngay sau khi traffic giảm, backlog, DB locks, GC và retries có thể còn tồn tại. Một spike test kết thúc ở đỉnh xung không chứng minh hệ thống đã **phục hồi**.

## 16. Ví dụ k6 spike bằng ramping-arrival-rate

Kịch bản minh họa sử dụng **open model**, tăng nhanh từ baseline lên peak, giữ ngắn rồi trở về baseline:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    sudden_traffic: {
      executor: 'ramping-arrival-rate',
      startRate: 15,
      timeUnit: '1s',
      preAllocatedVUs: 100,
      maxVUs: 400,
      stages: [
        { duration: '2m', target: 15 },
        { duration: '10s', target: 100 },
        { duration: '90s', target: 100 },
        { duration: '10s', target: 15 },
        { duration: '5m', target: 15 },
      ],
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.02'],
    http_req_duration: ['p(95)<1200'],
    dropped_iterations: ['count<1'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const res = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
  });

  check(res, { 'HTTP 200': (r) => r.status === 200 });
}
~~~

**15 → 100 iterations/s** và ngưỡng p95/HTTP errors ở đây là dữ liệu học tập. Mức spike thật phải được chọn theo traffic forecast, ngân sách tài nguyên và quyền kiểm thử.

### 16.1. Thế nào là tăng "tức thì"?

Stage 10 giây làm target rate tăng dần trong 10 giây. Nếu cần cú bật gần như tức thì, phải chọn timeline/executor phù hợp và bảo đảm load generator preallocate đủ VUs.

Báo cáo phải trình bày **đường tải thực tế đã tạo được**, không chỉ gọi script là spike.

### 16.2. Percentiles toàn test có thể che peak

Một recovery window dài có thể làm p95 cả bài test đẹp dù 90 giây spike rất tệ. Nên phân tách phases bằng tags hoặc chạy đo theo windows để đánh giá riêng:

- Baseline.
- Transition.
- Peak.
- Recovery.

Tương tự, 5xx tổng thể thấp có thể che việc gần như mọi request trong peak thất bại nếu peak quá ngắn.

### 16.3. 429/503 có khi là cơ chế bảo vệ chủ động

Load shedding có kiểm soát có thể trả 429 hoặc 503 khi vượt capacity. Đây không phải dấu hiệu hoàn toàn vô ích: cần ghi nhận số request bị từ chối, retry-after behavior và khả năng phục hồi.

**Không loại các response bị shed ra khỏi thống kê trải nghiệm** để báo một tỷ lệ thành công cao giả tạo. Ngưỡng chấp nhận shedding cần được thống nhất theo SLO.

## 17. Đo phục hồi sau spike

Timeline:

~~~text
T0 baseline -> p95/error ổn
T1 spike tăng -> queue/threads/DB pool tăng
T2 peak -> actual throughput, 5xx/429, timeouts
T3 giảm traffic -> backlog có bắt đầu giảm?
T4 recovery -> p95/error/threads/borrow wait trở lại baseline?
~~~

Nên đo thêm **recovery time**: khoảng thời gian từ khi tải trở về mức bình thường tới khi các chỉ số chất lượng và backlog về vùng chấp nhận.

| Metric | Khi spike | Khi recovery |
|---|---|---|
| HTTP p95/p99 | Có thể tăng | Trở về ngân sách |
| Error/timeout | Có thể tăng | Phải giảm theo tải |
| Tomcat busy threads | Dâng nhanh | Không kẹt dài |
| JDBC active/waiters | Tăng mạnh | Không giữ waiters cao |
| DB lock waits | Có thể tăng | Không còn queue kéo dài |
| Heap/GC | Có thể peak | Post-GC baseline không drift |
| Session created | Có thể tăng do login | Không tạo session mới vô hạn |

### 17.1. Retry storm kéo dài xung tải

Sau timeout, nhiều client cùng retry có thể gây một xung mới dù campaign traffic đã giảm. Nếu proxy cũng retry, số request tới Tomcat có thể vượt số business actions ban đầu.

Dùng backoff có jitter, idempotency keys cho write operations và circuit breaker/rate limit khi phù hợp. Không retry POST có side effect tùy tiện.

### 17.2. Autoscaling không phải phép màu

Nếu thêm Tomcat node mất vài phút (startup, cache warm-up, readiness), một spike 20 giây có thể qua trước khi node mới có ích. Cần capacity headroom, queue/backpressure hoặc scale policies phù hợp.

Test trên một node cố định và test có autoscaling là hai phép đo khác nhau; phải ghi rõ topology và node count theo thời gian.

## 18. Kiểm thử tải kéo dài (soak/endurance)

**Soak test** duy trì workload thực tế đủ lâu để các vấn đề tích lũy xuất hiện.

~~~text
Traffic
  ^
  |       ____________________________________
  |______|                                    |______
  +-----------------------------------------------> Time
       warm-up       nhiều giờ tải ổn định       recovery
~~~

Nên chọn mức tải **có ý nghĩa vận hành nhưng chưa bão hòa liên tục** nếu mục tiêu là phát hiện leak và degradation ở tải bình thường. Nếu muốn soak gần peak có thể tạo bài test riêng với điều kiện tài nguyên và abort chặt hơn.

### 18.1. Các dấu hiệu soak phát hiện

- Heap sau GC tăng đều qua nhiều giờ.
- HttpSession hoặc cache giữ object không được dọn.
- JDBC Connection bị mượn nhưng không trả.
- Thread hoặc scheduled job leak.
- File descriptors/sockets tăng dần.
- Connection pool không phục hồi sau DB restart/idle timeout.
- Log file hoặc DB transaction log tăng đến giới hạn.
- Query chậm dần do dataset growth.
- Cache eviction/GC cycles gây latency định kỳ.
- Periodic job trùng với traffic.
- Classloader leak nếu kịch bản bao gồm redeploy.

### 18.2. Workload phải có chu kỳ thật

Nếu bài test chỉ GET một bản ghi cache-hot, nó không chạm đường code transaction, session expiry hoặc cleanup.

Nên đưa vào tỷ lệ có kiểm soát của login/logout, CRUD với dữ liệu synthetic, cache invalidation, background jobs, token refresh, timeout, scheduled maintenance và cleanup.

### 18.3. Tạo dữ liệu không được vượt storage budget

Một soak kéo dài có thể tạo hàng triệu rows/events/log entries. Cần thiết kế cleanup, quotas, log retention và dataset reset để tránh chính bài test làm đầy DB hoặc disk.

## 19. Ví dụ k6 soak bằng constant-arrival-rate

Ví dụ staging duy trì **20 iterations/giây trong 4 giờ**, sử dụng endpoint đọc để minh họa cú pháp:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    endurance: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '4h',
      preAllocatedVUs: 80,
      maxVUs: 250,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<800'],
    dropped_iterations: ['count<1'],
  },
};

const BASE = __ENV.BASE_URL || 'https://staging.example.com/orders';

export default function () {
  const res = http.get(BASE + '/api/catalog?category=books', {
    timeout: '10s',
    tags: { endpoint: 'catalog' },
  });

  check(res, { 'catalog HTTP 200': (r) => r.status === 200 });
}
~~~

Đây chỉ là **mẫu executor**, chưa đại diện mọi luồng business. Tùy mục tiêu, thay hàm default bằng kịch bản có session, DB, writes và cleanup phù hợp. Mỗi iteration có thể có nhiều HTTP requests, vì thế không đọc rate như một con số RPS nếu không đo lại actual requests.

### 19.1. Bổ sung warm-up và recovery

Trước 4 giờ soak, warm-up cache/JIT/pool theo quy trình. Sau đó giảm tải hoặc ngừng sinh yêu cầu và tiếp tục quan sát:

- Active JDBC connections còn borrowed không?
- HTTP worker threads có trở về baseline không?
- Post-GC heap có giảm ổn định hay tăng bất thường?
- HTTP session count có hợp lý theo timeout không?
- Jobs/schedulers có tiếp tục giữ resource không?

Một test 100% HTTP 200 trong khi chạy nhưng heap/threads tăng không giới hạn **chưa thể PASS**.

### 19.2. Chi phí và giám sát generator

Ngay cả load generator cũng có thể tăng memory/log/sockets trong 4 giờ. Phải theo dõi nó độc lập để phân biệt lỗi script và lỗi Tomcat.

## 20. Soak analysis: tìm resource drift

Đo cùng một mức tải ở đầu, giữa và cuối:

| Metric | Dấu hiệu tốt | Dấu hiệu đáng điều tra |
|---|---|---|
| p95 theo route | Ổn định | Tăng liên tục |
| Post-GC heap | Dao động quanh baseline | Baseline tăng theo thời gian |
| JDBC active | Trở về mức quen thuộc giữa requests | Tăng và không trở về |
| JDBC waiters | Gần 0 khi không saturate | Tăng dù load không đổi |
| Thread count | Quanh mức kỳ vọng | Tăng mãi do task/thread leak |
| FDs/sockets | Trong vùng ổn định | Tăng đến limit |
| DB query latency | Ổn định | Chậm dần do locks/data growth |
| Business success | Ổn định | Tăng failure/retry |
| Log/storage usage | Tăng đúng ngân sách | Disk/database đầy bất ngờ |

### 20.1. Heap cao không tự chứng minh memory leak

JVM có thể dùng heap tăng rồi được GC giải phóng. Nên xem heap **sau GC**, live set và allocation rate cùng với session/cache metrics.

Heap dump production có thể chứa PII/credentials; chỉ thu, lưu và chia sẻ qua quy trình bảo mật được phép.

### 20.2. Idle connections của database không tự là JDBC leak

Connection pool có thể giữ các physical connections idle để tái sử dụng. DB thấy session idle không chứng minh Java đã quên Connection.close().

Để nghi leak, xem **borrowed/active** của pool tăng không trở về baseline, idle giảm, waiters/borrow timeouts tăng và code paths có thiếu close hay không.

### 20.3. Các chu kỳ bình thường

GC, session expiration, cache eviction, cron jobs, DB maintenance hoặc token refresh có thể tạo dạng "răng cưa" bình thường.

Tách **dao động tuần hoàn** khỏi baseline drift bằng nhiều chu kỳ và event annotations.

## 21. Tomcat Connector: đọc đúng giới hạn và hàng đợi

Một số thuộc tính Connector quan trọng khi thử tải:

| Thuộc tính | Ý nghĩa khái quát |
|---|---|
| maxThreads | Giới hạn các request processing threads do Connector quản lý khi không dùng Executor chung |
| maxConnections | Giới hạn số connections Connector chấp nhận và đang xử lý theo implementation |
| acceptCount | Backlog/queue của incoming connection sau khi đạt điều kiện giới hạn, không phải số HTTP requests ứng dụng có thể xếp hàng vô hạn |
| connectionTimeout | Thời gian chờ liên quan đọc request/connection theo HTTP Connector và version |
| keepAliveTimeout | Thời gian chờ kết nối keep-alive đến request tiếp theo |
| maxKeepAliveRequests | Số request được phép trên một keep-alive connection theo cấu hình |
| Executor | Thread pool dùng chung có thể thay đổi ý nghĩa/nguồn của maxThreads |

Không coi **maxConnections**, **maxThreads** và **acceptCount** là ba biến cùng đơn vị. Một TCP connection keep-alive có thể phục vụ nhiều HTTP requests theo thời gian; HTTP/2 còn cho phép multiplexing theo giao thức và cấu hình.

### 21.1. Ví dụ Connector không phải giải pháp tuning phổ quát

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

Các con số trên minh họa ý nghĩa thuộc tính trong một HTTP NIO Connector. Không dùng chúng như mặc định cho mọi môi trường. Nếu Connector dùng shared Executor, cần xem thread limits ở Executor.

### 21.2. Khi thấy maxThreads bị sử dụng hết

Nếu busy threads gần max nhưng CPU thấp:

- Thread dump có nhiều WAITING ở JDBC pool?
- Có external HTTP calls chờ timeout?
- Có synchronized lock contention?
- Có request streaming/Servlet async chưa kết thúc?
- Có queue task không được đo?

Tăng maxThreads có thể chỉ đẩy tải xuống DB và làm tình hình xấu hơn. Tối ưu điểm chờ và giảm thời gian giữ thread trước.

### 21.3. Backlog và connection refusal

Khi socket/connection handling chạm giới hạn, client có thể gặp connect timeout, reset hoặc request-level error ở proxy. Đọc proxy error logs, Tomcat Connector metrics và OS networking counters.

Một error ở client không chắc đã tới Servlet; nếu Tomcat access log không có request, điều tra proxy/Connector/network thay vì chỉ tìm exception trong controller.

## 22. JVM, GC và heap trong ramp/spike/soak

Tomcat chạy trên JVM. Một số bottleneck nhìn giống "Tomcat bị chậm" thực ra là CPU saturation, allocation pressure hoặc GC pauses.

### 22.1. Những metrics cần quan sát

- JVM heap used/committed/max.
- Post-GC heap baseline.
- Allocation rate nếu có công cụ.
- Young/old GC frequency và pause duration.
- CPU process/container so với quota.
- Thread states, blocked/waiting count.
- Native memory, direct buffers khi sử dụng NIO/TLS.
- Class count/classloader unloading khi có redeploy.

Không chỉ nhìn **max heap**; trong container có memory limit thấp hơn heap + metaspace + direct buffers + thread stacks có thể dẫn tới OOMKill dù Java heap chưa chạm Xmx.

### 22.2. Khi ramp gây GC pause

Nếu p99 tăng đồng thời GC pause tăng, hãy xác minh:

1. Traffic mix có tạo nhiều object lớn bất thường không?
2. JSON serialization/response size có thay đổi không?
3. Session chứa object quá lớn không?
4. Heap/GC cấu hình phù hợp resource limit chưa?
5. Allocation có tăng vì cache miss hoặc exception/logging không?
6. GC pauses có thật sự trùng request latency spikes không?

Không đổi GC collector hoặc tăng heap ngay khi thấy một GC event bình thường. Cần đối chiếu thời điểm, load profile và metrics.

### 22.3. Soak và rò rỉ bộ nhớ

Nếu heap sau GC tăng dần khi tải ổn định, có thể có:

- HttpSession attributes không được dọn.
- Static maps/cache thiếu eviction.
- ThreadLocal giữ object.
- Async tasks hoặc listeners không unregister.
- Classloaders cũ còn bị giữ sau redeploy.
- Log/tracing buffer tăng theo thời gian.

Phân tích object retention qua heap dump trong môi trường được phép, không kết luận leak chỉ từ RSS tăng vì JVM có thể giữ committed memory không trả ngay cho OS.

### 22.4. Virtual threads không loại bỏ mọi bottleneck

Với Java/Tomcat version hỗ trợ cấu hình virtual threads tương ứng, có thể giảm áp lực platform threads trong những workload blocking phù hợp. Tuy nhiên virtual threads **không tự làm database có thêm capacity**, không khắc phục pool exhaustion hoặc lock contention. Kiểm thử phải xác minh lại throughput và giới hạn connection/dependency.

Không giả định Connector/Executor mặc định của mọi Tomcat version đều sử dụng virtual threads.

## 23. JNDI DataSource trong phép thử hiệu năng

Một ứng dụng có thể đạt CPU 40% nhưng vẫn timeout khi **DataSource.getConnection()** chờ pool.

Các số đo quan trọng:

| Metric | Ý nghĩa |
|---|---|
| Active/borrowed | Connection đang được app giữ |
| Idle | Connection sẵn sàng trong pool |
| Pool max | Giới hạn tổng/active tùy factory |
| Borrow wait | Thời gian chờ lấy connection |
| Borrow timeout | Không mượn được connection trong hạn |
| SQL latency | Thời gian DB thực hiện query |
| Transaction duration | Thời gian giữ transaction |
| DB locks | Nội dung chờ bên database |

Tomcat DBCP 2 thường dùng **maxTotal/maxWaitMillis**, còn Tomcat JDBC Pool thường dùng **maxActive/maxWait**. Factory, metrics và đơn vị phải xác minh theo version.

### 23.1. Đừng tăng maxTotal vô hạn

Giả sử có 4 Tomcat nodes, mỗi node pool tối đa 40 connections. Tổng giới hạn danh nghĩa là 160, chưa tính ứng dụng khác và kết nối quản trị DB.

Tăng thành 100 mỗi node có thể khiến DB phải xử lý tới 400 connections, làm locks, memory hoặc context switching tệ hơn.

Sizing dựa vào throughput, transaction duration và khả năng DB; test end-to-end thay vì chỉ thay một số cấu hình.

### 23.2. Phân biệt leak với query chậm

- **Leak:** active không trở về baseline sau khi requests hoàn tất, tiếp tục tăng qua soak.
- **Slow query:** active tăng trong lúc SQL đang chạy, giảm sau khi query kết thúc.
- **Long transaction:** active bị giữ lâu; DB có thể thấy idle in transaction.
- **Traffic spike:** active tăng nhanh nhưng recovery đúng sau khi tải giảm.

Dùng borrow-time stack logging có kiểm soát, thread dump, DB wait state và application traces để tìm nguyên nhân. Không bật abandoned connection reclamation với timeout thấp để "chữa" stress test vì có thể đóng transaction hợp lệ.

## 24. Session, cache và load balancing

Bài test chỉ gọi endpoint công khai không chứa cookie có thể bỏ qua các chi phí quan trọng của ứng dụng web stateful.

### 24.1. Các kiểu session workload

- Một tập user quay lại với cùng HttpSession.
- Nhiều user mới tạo session đồng loạt.
- Session timeout/expiration trong soak.
- Logout/reauthentication.
- Client thay node sau LB failover.
- Session persistence/replication nếu dùng.
- WebSocket reconnect sau proxy/node restart khi có tính năng đó.

**HttpSession count không trực tiếp là số user**, còn JSESSIONID chỉ là session token. Không đưa raw session ID vào log/metrics.

### 24.2. Sticky session

Nếu session local chỉ nằm trong Tomcat A, request của cùng user đến B có thể mất state. Trong load test, điều này có thể tạo 401, redirect login hoặc session creation spike và trông giống lỗi hiệu năng.

Test đúng topology:

- Có bật sticky/affinity không?
- LB có hiểu jvmRoute hoặc phương án khác không?
- Khi node A chết, user có thể tiếp tục ở B không?
- Session replication/shared store chịu được peak write không?
- Cookie Path/Domain/Secure/SameSite có đúng qua proxy không?

### 24.3. Session replication có chi phí

Một thay đổi session attributes liên tục có thể tạo lưu lượng serialization/replication, tăng CPU và network. Tỷ lệ request ghi session trong workload cần tương đương thực tế.

Không tắt replication trong staging rồi suy performance của production cluster có replication.

### 24.4. Cache và dữ liệu

Kết quả khi cache nóng có thể tốt hơn cold-cache đáng kể. Thiết kế những tình huống riêng:

- Warm cache steady state.
- Cold cache sau deploy.
- Cache stampede khi hết hạn cùng lúc.
- Cache invalidation và data update.
- Distributed cache latency/eviction.

Không trộn những tình huống đó vào một số RPS tổng duy nhất mà không chú giải.

## 25. Database và dependency khi tải tăng

Nếu ứng dụng dùng database hoặc external service, response time là kết quả của nhiều chặng.

~~~mermaid
sequenceDiagram
    participant Client as Load generator
    participant Proxy as Reverse proxy
    participant Tomcat as Tomcat Servlet
    participant Pool as JDBC Pool
    participant DB as Database

    Client->>Proxy: HTTP request
    Proxy->>Tomcat: Forward
    Tomcat->>Pool: getConnection()
    Pool-->>Tomcat: Borrow hoặc wait
    Tomcat->>DB: SQL query
    DB-->>Tomcat: Result
    Tomcat->>Pool: close() / return
    Tomcat-->>Proxy: Response
    Proxy-->>Client: HTTP result
~~~

### 25.1. Đo timing theo chặng

- Proxy request/upstream time.
- Tomcat request processing time.
- JDBC borrow wait.
- SQL execution duration.
- Transaction duration.
- Cache fetch/miss.
- External HTTP call duration.
- Serialization/response generation.

Distributed tracing và application timing giúp phân biệt DB time với Java processing, nhưng tracing cũng có overhead; cần giữ mức sampling nhất quán giữa lần test.

### 25.2. Query plan và dữ liệu test

Một database trống vài trăm rows có thể khiến query plan rất khác production hàng triệu rows. Để test có ý nghĩa:

- Dùng dataset synthetic có kích thước/distribution tương đương.
- Indexes và schema version giống môi trường mục tiêu.
- Kiểm tra contention, hot keys và write patterns.
- Không dùng dữ liệu thật nhạy cảm nếu chưa có chính sách phù hợp.
- Không tự động xóa/index rebuild trong lúc đo mà không ghi event.

### 25.3. External API có quota

Nếu checkout gọi payment gateway, email service hoặc identity provider, load test có thể làm phát sinh chi phí, rate limit hoặc tác động bên ngoài. Sử dụng sandbox/mock hoặc phối hợp phạm vi test được đối tác cho phép.

Một kết quả tốt với mocked dependency không thể tuyên bố là end-to-end capacity của hệ thống production; báo cáo phải ghi rõ mock boundaries.

## 26. JMeter: chuyển tư duy kiểm thử sang Thread Group

Nếu đội dùng **Apache JMeter**, có thể xây:

~~~text
Test Plan
  Thread Group: Baseline / Ramp
    HTTP Request Defaults
    HTTP Cookie Manager
    HTTP Header Manager
    CSV Data Set Config
    Transaction Controller: Checkout
      HTTP Request: Catalog
      HTTP Request: Add cart
      HTTP Request: Checkout
    Response Assertions
    Timers / Think time
  Backend Listener / Metrics exporter
~~~

### 26.1. Ramp trong JMeter

Với standard Thread Group, thiết lập number of threads và ramp-up period để tăng VU theo khoảng thời gian. Giữ thời gian test đủ lâu và đọc throughput thực tế; **Thread Group thường là closed/concurrency model**, không tự tạo arrival rate độc lập với response latency.

Nếu mục tiêu là open model hoặc arrival rate được kiểm soát, cần dùng thành phần phù hợp và xác minh cách nó lên lịch, không coi một Constant Throughput Timer đơn lẻ là bảo đảm đạt target RPS trong mọi tình huống.

### 26.2. Spike và soak trong JMeter

- Spike: cần scheduling/throughput model có khả năng bật nhanh và giảm nhanh, đồng thời đủ generator capacity.
- Soak: chạy nhiều giờ với workload mix, cookie management, periodic cleanup và backend listeners.
- Tránh giữ tất cả response bodies trong bộ nhớ của GUI khi test dài/lớn.
- Sử dụng non-GUI execution theo hướng dẫn công cụ và collector tách biệt.

Bất kể công cụ, SLO/metrics và việc mô phỏng session, DB, cache mới quyết định độ tin cậy của kết quả.

## 27. Quy trình chạy kiểm thử có thể lặp lại

Một test run nên có ID và đầy đủ metadata:

~~~text
Run ID: perf-2026-11-28-001
Scenario: ramp-arrival-rate
Service: orders
Tomcat version: theo runtime mục tiêu
JDK: theo runtime mục tiêu
WAR checksum: <sha256 từ pipeline>
Nodes: 2
DB dataset: synthetic-large
Proxy/LB policy: được chụp vào báo cáo
Test window: timestamp với timezone
Load generator capacity: ghi CPU/network/VUs
SLO: được xác nhận trước khi bắt đầu
~~~

### 27.1. Trước test

1. Xác minh quyền và phạm vi target.
2. Ghi config/versions, secrets được giữ an toàn.
3. Xác nhận data seed, cleanup và dependency mocks.
4. Chạy health/readiness và smoke tests.
5. Xác minh collector và clock synchronization.
6. Đo generator baseline, thực hiện request nhẹ.
7. Bảo đảm kill switch/abort hoạt động.
8. Chốt các metrics và thresholds trước khi test.

### 27.2. Trong test

- Ghi target vs actual arrivals/throughput.
- Quan sát phase start/end và deployment markers.
- Theo dõi load generator cùng hệ thống.
- Quan sát HTTP success **và** business success.
- Theo dõi Tomcat Connector, JVM/GC, JNDI, DB và proxy.
- Ghi log bất thường và timestamps.
- Thực hiện abort nếu gặp điều kiện an toàn.

Không thay đổi maxThreads, JVM heap hay query indexes giữa một run rồi tiếp tục báo kết quả như một phép đo có cấu hình cố định. Nếu phải thay đổi, kết thúc run và tạo run ID mới.

### 27.3. Sau test

1. Giảm tải theo phase recovery.
2. Xác minh application vẫn ready và nghiệp vụ bình thường.
3. Kiểm tra session/JDBC/threads/heap trở về mức chấp nhận.
4. Dọn synthetic data và jobs.
5. Lưu raw metrics, logs/traces được phép và configuration snapshot.
6. Viết báo cáo có kết luận, giới hạn đo và hành động tiếp theo.
7. Đối chiếu với baseline và release cũ khi cần.

## 28. Mẫu báo cáo kết quả kiểm thử

Một báo cáo kỹ thuật có thể gồm:

| Trường | Nội dung cần ghi |
|---|---|
| Mục tiêu | Xác minh capacity ước tính, spike recovery hoặc endurance |
| Phạm vi | Endpoint/transaction, môi trường và những dịch vụ được mock |
| Workload | Open/closed model, VUs/arrival profile, distribution |
| Artifact | WAR checksum/version, JDK/Tomcat, Connector/JNDI config |
| Hạ tầng | Nodes, proxy, DB/cache topology và resource limits |
| Chất lượng | HTTP/business success, p50/p95/p99 và throughput |
| Saturation | Thread pool, JVM/GC, JDBC, DB, generator |
| Giới hạn | Data size, cache state, mocks, thiếu telemetry |
| Rủi ro | Các dấu hiệu leak, timeout, failover/session bất thường |
| Recovery | Thời gian đưa chất lượng và resource về baseline |
| Quyết định | PASS/FAIL/INCONCLUSIVE kèm bằng chứng |
| Hành động | Fix/tuning/retest, owner và kiểm thử lại |

### 28.1. Kết quả INCONCLUSIVE là hợp lệ

Nếu generator tạo không đủ target load hoặc monitoring không ghi được JDBC wait, không nên đoán capacity rồi đánh dấu PASS. Kết quả có thể là **INCONCLUSIVE** với kế hoạch sửa test setup và chạy lại.

### 28.2. Đánh giá trước/sau thay đổi

Khi so hai phiên bản:

- Dùng workload và dataset tương đương.
- Cùng thời lượng warm-up và measurement.
- So cùng route, percentiles, error definitions.
- Chạy lặp lại đủ lần để đánh giá biến động.
- Ghi khác biệt CPU/GC/DB thay vì chỉ nhìn throughput.
- Nếu có autoscaling, ghi node counts và scale events.
- Không tuyên bố tối ưu hiệu năng nếu throughput tăng nhưng error rate/latency xấu đi.

### 28.3. Trực quan hóa có ích

Một báo cáo nên có các trục thời gian đồng bộ:

~~~text
Panel 1: Target arrivals vs actual arrivals vs completions
Panel 2: p50/p95/p99 latency + HTTP failures
Panel 3: Tomcat busy threads + JVM CPU/GC
Panel 4: JDBC active/idle/waiters + DB query latency
Panel 5: Session count + business success + deployment events
~~~

Đặt markers cho ramp steps, spike start/end, soak phase và test stop để giải thích sự kiện nhanh hơn.

## 29. Thực hành A — tìm giới hạn tải tăng dần

Giả sử hệ thống Orders staging:

~~~text
Public URL: https://staging.example.com/orders
Tomcat nodes: A, B
Connector: HTTP NIO sau reverse proxy
Database: PostgreSQL staging với dữ liệu synthetic
WAR: orders.war tại Context /orders
~~~

Tất cả giá trị là ví dụ. Cần thay bằng hệ thống đã được phép thử và chọn rate cap theo capacity thật.

### 29.1. Mục tiêu

Tìm nấc traffic cao nhất vẫn đáp ứng:

- HTTP success và business success theo SLO.
- p95/p99 theo route.
- JDBC borrow wait/timeout trong ngân sách.
- Tomcat Connector không duy trì saturation nguy hiểm.
- Không có data corruption hay duplicated checkout.
- Generator đạt target arrivals với dropped iterations chấp nhận được.

### 29.2. Các bước

1. Ghi Tomcat/JDK/WAR/JDBC/DB/LB configs.
2. Seed dữ liệu synthetic và warm-up JIT/cache theo protocol.
3. Xác minh response assertions và workflow outcome.
4. Chạy baseline ở mức thấp.
5. Tăng arrivals theo các nấc đã phê duyệt.
6. Giữ đủ lâu ở mỗi nấc để quan sát steady-state.
7. Thu metrics theo nấc/node/route.
8. Khi vượt quality gates, giảm tải theo kế hoạch.
9. Quan sát recovery.
10. Ghi knee point, bottleneck hypothesis và kế hoạch retest.
11. Nếu tuning, tạo **run mới**, không thay cấu hình giữa cùng một run.

### 29.3. Diễn giải ví dụ

Nếu p95 tăng nhanh, Tomcat CPU chỉ 55%, JDBC waiters tăng và database lock waits cao, giả thuyết hợp lý là **DB pool/transaction contention**, không phải mặc định thiếu Tomcat threads.

Cần xác minh bằng SQL wait graph, transaction duration, thread dump và pool metrics trước khi tuning.

## 30. Thực hành B — spike và thời gian phục hồi

Bối cảnh: một sự kiện marketing làm traffic tăng nhanh trong khoảng ngắn.

### 30.1. Các bước

1. Chọn peak rate được phê duyệt và không vượt ngân sách môi trường.
2. Warm-up, giữ baseline.
3. Tạo spike bằng open model và ghi actual arrival rate.
4. Quan sát LB, Tomcat threads, JDBC, DB, HTTP failures.
5. Giảm traffic về baseline.
6. Quan sát đến khi hết recovery window hoặc các metrics hồi phục.
7. Chạy smoke test, kiểm tra session/authentication.
8. Nếu không hồi phục, xác định resource còn backlog.
9. Tối ưu/rate limit/backpressure trong một thay đổi có kiểm soát.
10. Chạy lại kịch bản để xác nhận.

### 30.2. Recovery PASS nghĩa là gì?

- Readiness ổn.
- 5xx/429 trở về mức chấp nhận.
- p95/p99 giảm về ngân sách.
- JDBC waiters/queue không tăng dai dẳng.
- Không có jobs bị xử lý trùng hoặc thất lạc ngoài contract.
- Cookie/session/authorization hoạt động.
- Generator đã thực sự tạo được peak theo kế hoạch.

### 30.3. Retry và idempotency

Một POST checkout timeout có thể đã commit database. Client retry có thể tạo thêm transaction nếu không có idempotency key/deduplication.

Dữ liệu synthetic nên có transaction ID để xác minh số nghiệp vụ đã commit, không chỉ status code.

## 31. Thực hành C — soak phát hiện leak

Chạy mức tải không bão hòa ổn định trong staging đủ lâu để có nhiều chu kỳ GC, session expiry, connection pool maintenance và background jobs.

### 31.1. Các bước

1. Seed dữ liệu và kiểm soát tốc độ tăng storage.
2. Warm-up JVM/JNDI/DB/cache.
3. Duy trì workload mix với dữ liệu synthetic.
4. Thu metrics định kỳ, đánh dấu periodic jobs/GC.
5. So post-GC heap, JDBC active, threads/FDs, p95 theo thời gian.
6. Kiểm tra business failures có drift không.
7. Giảm tải và quan sát residual resources.
8. Nếu có leak hypothesis, thu diagnostics được phép.
9. Sửa code, chạy lại cùng scenario.
10. Lưu báo cáo trước/sau.

### 31.2. Ví dụ nghi connection leak

~~~text
Giờ 0: JDBC active baseline=3, idle=7
Giờ 1: JDBC active baseline=5
Giờ 2: JDBC active baseline=8
Giờ 3: JDBC active baseline=10, idle=0, waiters tăng
~~~

Nếu throughput không tăng và không có transaction dài, cần kiểm tra borrow stacks và đường **Connection.close()**. Một database session idle không tự chứng minh connection leak phía pool.

### 31.3. Ví dụ nghi memory retention

~~~text
Post-GC heap đầu: 400 MiB
Post-GC heap giữa: 520 MiB
Post-GC heap cuối: 680 MiB
Active sessions: gần như không đổi
~~~

Đây chỉ là dấu hiệu điều tra. Có thể do cache warm-up, data growth, object giữ có chủ đích, hoặc leak. Dùng heap/object profiling theo chính sách bảo mật; không khẳng định leak chỉ từ vài số heap.

## 32. Bảng chẩn đoán kết quả test

| Triệu chứng | Giả thuyết | Bằng chứng cần kiểm tra | Hướng xử lý |
|---|---|---|---|
| RPS không đạt target, Tomcat còn rảnh | Generator thiếu VUs/CPU/network | Dropped iterations, generator metrics | Sửa test setup |
| p95 tăng, CPU Tomcat thấp | Blocking DB/I/O/lock | Thread dump, JDBC borrow wait, tracing | Giảm thời gian blocking |
| Busy threads sát maxThreads | Worker saturation | ThreadPool MBean, stacks | Tìm nguyên nhân trước khi tăng threads |
| Proxy 502/504 tăng | Upstream timeout/reset | Proxy log, Connector/network | Kiểm tra từng hop |
| HTTP 200 nhưng checkout fail | Business checks thiếu | DB outcome, assertions | Sửa correctness checks |
| Latency tăng, throughput chững | Capacity/knee point | Completions, queue, JDBC, CPU | Xác định bottleneck |
| JDBC active sát max, waiters tăng | DB/pool contention | JMX pool, SQL/locks | Tối ưu query/transaction |
| CPU sát quota, throttling | CPU bottleneck | Container CPU, JVM profiling | Tối ưu hoặc tăng capacity |
| GC pause tăng và p99 spike | Allocation/heap pressure | GC logs, allocation rate | Giảm allocation, đánh giá heap |
| Soak post-GC heap tăng | Session/cache/classloader retention | Heap trend, object profiling | Tìm owner và cleanup |
| JDBC active không hồi phục | Connection leak/long transaction | Borrow stack, code lifecycle | Try-with-resources |
| Sau spike vẫn lỗi | Retry storm/backlog | Retries, queue, downstream | Backpressure/idempotent retry |
| 401 tăng qua LB | Session affinity/cookie | Proxy route, cookie, Manager metrics | Sửa session routing |
| Một Tomcat node yếu hơn | Config/version/traffic lệch | Metrics theo node, checksum | So sánh node |
| Tải đầu chậm, sau warm-up nhanh | JIT/cache/classloading | Startup metrics/cache data | Tách cold/warm tests |
| Checkout tạo dữ liệu trùng | Non-idempotent retry | Transaction IDs/DB | Idempotency keys |
| Soak đầy DB/log disk | Test dataset/retention thiếu giới hạn | Storage/log volume | Quota và cleanup |

### 32.1. Không tối ưu một metric riêng lẻ

Một thay đổi làm GET nhanh hơn nhưng giữ nhiều DB connections hơn có thể khiến checkout/soak tệ hơn. Tuning phải đánh giá **đủ quality gates**, không chỉ peak throughput.

## 33. Những sai lầm phổ biến

1. **Chỉ báo cáo average latency:** che tail latency. Cần p95/p99 theo route, error rate và số lượng mẫu.
2. **Nhầm target với actual RPS:** generator có thể không đủ VUs/CPU. Ghi dropped iterations và actual arrivals.
3. **Chỉ kiểm tra HTTP 200:** không biết business outcome, duplicate transaction hoặc response schema có đúng không.
4. **Chỉ GET một URL cache-hot:** không đại diện DB writes, authentication, session hay data distribution.
5. **Không có metrics của Tomcat/JVM/JNDI/DB:** không đủ dữ liệu xác định nút thắt.
6. **Tăng threads/pool theo cảm tính:** có thể làm contention phía database tăng.
7. **Bỏ qua recovery phase:** không biết backlog, queue và session state đã phục hồi chưa.
8. **Tạo side effects ngoài scope:** có thể gửi email, payment, webhook hoặc dữ liệu thật.
9. **So sánh hai runs không tương đương:** khác WAR/JDK/DB/cache/traffic sẽ làm kết luận mất cơ sở.
10. **Coi VU count là RPS:** closed model và open model có ngữ nghĩa khác nhau.
11. **Bỏ qua test generator:** k6/JMeter quá tải có thể tạo số liệu sai lệch.
12. **Ẩn 429/503 có chủ đích:** cần đo load shedding và tác động người dùng.
13. **Không biết session strategy:** sticky/replication/cookie sai có thể tạo lỗi 401 ở peak.
14. **Không tính tổng DB connections toàn cụm:** scale thêm Tomcat nodes có thể làm DB quá tải.

## 34. Checklist trước khi tuyên bố PASS

- [ ] Target nằm trong phạm vi được cấp phép.
- [ ] Có owner, test window và kill switch.
- [ ] Không tác động dữ liệu thật hoặc API ngoài scope.
- [ ] Ghi Tomcat/JDK/WAR checksum, Connector/JNDI/DB/LB configs.
- [ ] Ghi node count, resource limits và autoscaling policy.
- [ ] Workload mix đại diện ứng dụng, không chỉ GET cache-hot.
- [ ] Dữ liệu synthetic có cleanup và storage budget.
- [ ] Authentication/session/cookie workflow tương đương topology thật.
- [ ] Phân biệt request, iteration và business transaction.
- [ ] Chọn open/closed model có lý do.
- [ ] Think time/arrival schedule có nghĩa rõ.
- [ ] Target và actual arrivals/throughput được báo cáo riêng.
- [ ] Generator CPU/network/VUs/dropped iterations được theo dõi.
- [ ] Có HTTP success, business success, p95/p99.
- [ ] Đo Tomcat busy threads, CPU, heap, GC.
- [ ] Đo JDBC active/idle/waiters, DB query/locks.
- [ ] Có proxy upstream status/time.
- [ ] Ramp giữ đủ lâu để xác định knee point.
- [ ] Spike có peak/recovery và phân tích theo phase.
- [ ] Soak đủ lâu để quan sát session/GC/background jobs.
- [ ] Xác minh session/JDBC/threads/heap recovery.
- [ ] Quality gates và abort conditions có trước run.
- [ ] Không che HTTP errors hoặc requests bị shed.
- [ ] Có logs/traces và event markers.
- [ ] Báo cáo hạn chế đo và kết quả PASS/FAIL/INCONCLUSIVE.
- [ ] Có retest sau tuning/bugfix và rollback plan.

## 35. Tổng kết

**Kiểm thử tải tăng dần, tải đột biến và tải kéo dài** là ba góc nhìn bổ sung cho nhau khi đánh giá hiệu năng Apache Tomcat:

1. **Ramp/stress** tìm knee point và capacity còn đáp ứng SLO. Peak RPS không có nghĩa là capacity hợp lệ nếu p95 hoặc error rate đã vượt ngân sách.
2. **Spike** kiểm tra cách hệ thống hấp thụ, giới hạn và hồi phục từ xung traffic. Phục hồi sau xung là một phần bắt buộc của kết quả.
3. **Soak/endurance** tìm memory leak, JDBC connection leak, session/cache growth, thread leak và suy giảm theo thời gian.
4. **Closed/open models** khác nhau về nhịp sinh tải; phải theo dõi VUs, actual arrivals, dropped iterations và coordinated omission.
5. **Tomcat không hoạt động một mình.** Connector, Servlet, JVM/GC, JNDI pool, session, reverse proxy, database và downstream cùng quyết định capacity.
6. **Báo cáo đáng tin** cần workload, phiên bản, SLO, actual load, raw metrics, phạm vi, recovery và quyết định có thể kiểm chứng.

Một bài thử hiệu năng có giá trị không chỉ trả lời **ứng dụng chịu được bao nhiêu request**, mà còn chứng minh **dịch vụ duy trì chất lượng đến đâu, suy giảm vì nguyên nhân nào, phục hồi ra sao sau traffic spike và có ổn định khi phục vụ liên tục trong thời gian dài hay không**.






