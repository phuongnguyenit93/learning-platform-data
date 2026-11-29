# Kiểm thử tải với số kết nối và số request được kiểm soát

Kiểm thử tải Apache Tomcat không chỉ là “bắn càng nhiều HTTP request càng tốt”. Một bài đo có giá trị phải xác định **bao nhiêu kết nối được mở, bao nhiêu request được phát, tốc độ phát request, số request đang xử lý đồng thời, thời lượng tải, dữ liệu đầu vào và giới hạn an toàn**. Nếu thiếu những điều kiện này, kết quả “Tomcat đạt 10.000 request/giây” rất khó so sánh và có thể vô tình chỉ đo HTTP keep-alive, cache hoặc giới hạn của máy tạo tải.

Bài học tập trung vào **HTTP/HTTPS request load testing trên Tomcat Connector và ứng dụng Java Servlet/Spring MVC**. Nội dung dành cho môi trường lab hoặc staging đã được cấp phép. Một phép kiểm thử tải có thể làm cạn connection pool, khiến database bị nghẽn hoặc ảnh hưởng hệ thống dùng chung, nên tuyệt đối không tự phát lưu lượng lên dịch vụ production hoặc hệ thống không thuộc quyền quản lý.

Sau bài học, bạn sẽ có khả năng thiết kế một thí nghiệm phân biệt **connection limit, concurrency limit, request count và request rate**; tạo kịch bản có thể lặp lại bằng k6 hoặc wrk2; đo p95/p99, throughput, 5xx, Tomcat worker saturation và JVM/DB metrics; đồng thời biết khi nào dừng bài test, phân tích bottleneck và báo cáo kết quả trung thực.

## 1. Bốn đại lượng thường bị nhầm lẫn

| Đại lượng | Ký hiệu thường dùng | Đơn vị | Ý nghĩa |
|---|---|---|---|
| Số TCP connections đang mở | `C` | connections | Kết nối mạng giữa client/proxy và HTTP server tại một thời điểm |
| Request đang in-flight | `L` | requests | Request đã phát nhưng chưa hoàn tất, có thể đang chờ trong nhiều tầng |
| Tổng số HTTP requests | `N` | requests | Bao nhiêu request thực sự được client gửi trong cửa sổ đo |
| Request arrival rate | `λ` | requests/second | Tần suất request đến theo thời gian |

Các chỉ số khác:

- **Concurrency / virtual users (VUs)**: số actor ảo của công cụ tạo tải, **không luôn bằng số kết nối TCP hay request đồng thời**.
- **Throughput:** số request **được xử lý hoàn tất** mỗi giây trong một cửa sổ.
- **Latency:** thời gian một request từ phía client quan sát được tới khi hoàn tất hoặc theo metric được định nghĩa.
- **Error rate:** tỷ lệ request thất bại theo hợp đồng HTTP/nghiệp vụ, không chỉ lỗi socket.
- **Offered load:** tải mà công cụ cố gắng đưa vào.
- **Achieved load:** tải thực tế tạo ra/được xử lý.

Ví dụ với HTTP/1.1 keep-alive, **một TCP connection có thể xử lý hàng trăm HTTP requests tuần tự**. Với HTTP/2, nhiều streams/requests có thể đồng thời chạy trên cùng một TCP/TLS connection. Vì vậy không được viết “100 requests = 100 connections” hoặc “20 VUs = 20 Tomcat worker threads”.

## 2. Mô hình đường đi của một request tới Tomcat

~~~mermaid
flowchart LR
    G[Load generator] --> C[TCP/TLS connections]
    C --> P[Proxy / ingress / LB]
    P --> K[Tomcat Connector]
    K --> W[Executor / Servlet worker]
    W --> A[Filters / Servlet / Spring MVC]
    A --> D[JDBC / downstream / file I/O]
    D --> A
    A --> R[HTTP response]
    R --> G
~~~

Khi đo, hãy xác định rõ **điểm đặt tải**:

1. **Direct-to-Tomcat:** đo Connector và ứng dụng, bỏ qua LB nếu được phép.
2. **Through-reverse-proxy:** đo đường đi giống production, có thêm giới hạn TLS/connection/timeout của proxy.
3. **End-to-end:** từ nơi client thực tế qua DNS/TLS/ingress đến database hoặc dependency.

Kết quả ở một đường không được tự suy ra cho đường khác. Ví dụ client có 50 connections tới ingress nhưng ingress có thể giữ 200 connections tới Tomcat, chia tải qua nhiều instance hoặc tái sử dụng backend connections theo chính sách riêng.

## 3. Kết nối không đồng nghĩa với số request

Với HTTP/1.1 khi keep-alive được bật:

~~~text
TCP connection #1
    GET /items/1   → 200
    GET /items/2   → 200
    GET /items/3   → 200
    ...
    GET /items/100 → 200
    connection closed
~~~

Đây có thể là **100 request trên cùng một connection**. Nếu không tái sử dụng kết nối, client sẽ tốn thêm TCP handshake, và với HTTPS có thể tốn thêm TLS handshake cho mỗi request.

Ở HTTP/2:

~~~text
One TLS connection (HTTP/2)
    stream #1  GET /items/1
    stream #3  GET /items/2
    stream #5  GET /items/3
    streams may overlap in time
~~~

Một kết nối có thể chứa nhiều request đang xử lý đồng thời; số stream tối đa còn phụ thuộc client/server/protocol settings và proxy. Không giả định cổng HTTPS dùng HTTP/2 chỉ vì bật TLS; cần xác minh ALPN/protocol negotiation.

**Mỗi báo cáo tải cần ghi rõ protocol HTTP/1.1 hay HTTP/2 và reuse policy**, nếu không kết luận về `maxConnections` rất dễ sai.

## 4. Client-side và server-side có thể đếm connection khác nhau

Trong hệ thống có load balancer:

~~~text
Client A -- TCP #1 --> Ingress
Client B -- TCP #2 --> Ingress
Client C -- TCP #3 --> Ingress

Ingress -- backend TCP #11 --> Tomcat A
Ingress -- backend TCP #12 --> Tomcat A
Ingress -- backend TCP #13 --> Tomcat B
~~~

- **Client connections:** đầu nối phía client vào ingress.
- **Backend connections:** đầu nối từ ingress vào Tomcat.
- **Tomcat connections:** socket Connector đang quản lý, có thể bao gồm keep-alive.
- **JDBC connections:** kết nối từ app tới database — loại kết nối hoàn toàn khác.

Khi kiểm thử `maxConnections` của Tomcat, đo thông số connection tại **Tomcat/backend side** chứ không chỉ từ client. Load balancer có thể pool/reuse, queue và multiplex traffic khiến hai phía có tổng số socket khác nhau.

Khi dùng HTTP/2 từ client và HTTP/1.1 từ ingress tới Tomcat, càng cần tách hai phía. Một metric “open TCP connections” từ máy tạo tải không mô tả toàn bộ đường đi.

## 5. Số VU khác số kết nối và concurrency

Một **virtual user** trong k6 hoặc JMeter thực hiện một vòng hành vi:

~~~text
VU #1: login → GET catalog → think 2s → POST cart
VU #2: GET catalog → think 1s → GET details
VU #3: GET health → finish
~~~

Một VU có thể:

- Mở một connection rồi tái sử dụng cho nhiều requests.
- Mở thêm connection khi truy cập nhiều hosts.
- Gửi các request tuần tự hoặc song song nếu script yêu cầu.
- Chờ “think time” mà không phát request mới.
- Dùng HTTP/2 multiplexing nếu runtime/client hỗ trợ.
- Gặp redirect/retry, khiến số HTTP requests lớn hơn số nghiệp vụ iterations.

Do đó, **20 VUs chỉ giới hạn số actors của mô hình closed workload**, không bảo đảm chính xác 20 TCP sockets, 20 HTTP requests/second hoặc 20 in-flight requests trong mọi lúc.

## 6. Tổng request khác tốc độ request

Hai bài test cùng phát **6.000 requests** nhưng mức áp lực khác nhau:

| Bài test | Tổng request | Thời lượng | Arrival rate bình quân mục tiêu |
|---|---:|---:|---:|
| A | 6.000 | 60 giây | 100 requests/giây |
| B | 6.000 | 600 giây | 10 requests/giây |
| C | 6.000 | 10 giây | 600 requests/giây |

Bài C có thể làm cạn Tomcat workers, DB pool hoặc socket backlog, trong khi bài B rất nhẹ. **Số request chính xác không thay cho việc giới hạn RPS hoặc concurrency.**

Ngược lại, giới hạn RPS trong 2 phút chỉ tạo ra gần lượng request dự kiến nếu máy tạo tải theo kịp, không có dropped iterations và một iteration tương ứng đúng số request bạn tưởng. Các phép đo phải báo **thực tế đã gửi** và **thực tế đã nhận response**, không chỉ kịch bản cấu hình.

## 7. Open workload và closed workload

Hai mô hình phát tải:

**Closed workload (số VU cố định):**

~~~text
VU1: request -- response -- think -- request
VU2: request ------ response -- request
VU3: request -- response ---- think -- request
~~~

Mỗi VU thường chờ request xong mới tiếp tục. Khi server chậm, VU bị kẹt và **request arrival rate tự giảm**. Mô hình này phù hợp mô phỏng số người dùng đồng thời và hành vi theo session.

**Open workload (arrival-rate định trước):**

~~~text
time:  0.00  0.01  0.02  0.03  0.04 s
send:   R1    R2    R3    R4    R5
responses may finish later or overlap
~~~

Rate scheduler cố phát request/iteration theo lịch bất kể request trước đã xong hay chưa; cần đủ VUs và năng lực máy tạo tải để giữ tốc độ. Đây là cách hữu ích khi muốn kiểm thử SLO ở một throughput mục tiêu.

**Cả hai đều cần giới hạn an toàn.** Open arrival-rate có thể khiến số in-flight tăng nhanh khi backend quá chậm. Cần cap `maxVUs`, test duration, thresholds và điều kiện abort ngoài công cụ khi có sự cố hệ thống.

## 8. Little's Law: liên hệ throughput và requests in-flight

Trong một hệ thống ổn định tương đối, định luật Little:

\[
L \approx \lambda \times W
\]

Với:

- `L`: số công việc/request trung bình đang trong hệ thống đang xét.
- `λ`: arrival/completion rate trung bình trong trạng thái ổn định.
- `W`: thời gian trung bình mỗi request ở cùng ranh giới đo.

Ví dụ, với **400 requests/s** và latency trung bình **0,15 s**:

\[
L \approx 400 \times 0{,}15 = 60 \text{ requests}
\]

Trung bình cần có khoảng 60 requests đang in-flight để duy trì rate đó trong điều kiện ổn định. Nếu latency tăng lên 0,5 s ở cùng 400 rps, concurrency trung bình có thể tăng tới khoảng 200 requests.

**Không dùng riêng p99 latency để thế vào công thức trung bình** rồi coi kết quả là chính xác; Little's Law nói về các giá trị trung bình trên cùng một ranh giới và trạng thái tương đối ổn định. Khi server overload, timeout hoặc traffic burst, phải xem thêm queue lengths và dropped requests.

## 9. Khi giới hạn connection làm nghẽn rate

Trong phép thử HTTP/1.1 không pipeline, giả sử có **50 TCP connections**, mỗi connection chỉ có tối đa một HTTP request in-flight trong lúc chờ response. Nếu service time trung bình 100 ms và không có think time:

~~~text
50 connections × (1 / 0.1 s) ≈ 500 requests/s
~~~

Đây là **ước lượng giới hạn throughput lý tưởng** theo thời gian chờ, không phải bảo đảm, vì còn network delay, client scheduling, server queues và connection management.

Nếu muốn đạt 1.000 requests/s ở cùng latency 100 ms, thường cần ít nhất khoảng 100 requests in-flight trung bình. Nhưng với HTTP/2 multiplexing, số **TCP connections** cần để có 100 in-flight có thể nhỏ hơn rất nhiều; giới hạn stream/concurrency và thực thi phía server vẫn tồn tại.

Vì vậy **cố định 20 connections đồng thời và yêu cầu 2.000 requests/s** có thể không khả thi trong bài đo HTTP/1.1, dù Tomcat còn đủ CPU. Hãy kiểm tra sự tương thích giữa target rate, concurrency và latency.

## 10. Những giới hạn phía Tomcat Connector

Một HTTP/1.1 NIO Connector thường có các tham số cần phân biệt:

| Tham số | Vai trò khái quát | Điều không nên hiểu nhầm |
|---|---|---|
| `maxConnections` | Giới hạn số connections Tomcat chấp nhận/quản lý theo Connector | Không phải số HTTP requests hoàn tất/giây |
| `maxThreads` | Giới hạn worker thread khi Connector dùng executor nội bộ | Có thể không hiệu lực như tưởng nếu dùng shared Executor |
| `minSpareThreads` | Mức thread nhàn rỗi mong muốn theo cơ chế executor | Không phải số request tối thiểu được xử lý |
| `acceptCount` | Độ dài hàng chờ TCP accept/backlog có tính OS-dependent | Không phải request queue vô hạn của servlet |
| `connectionTimeout` | Thời gian chờ với connection theo connector/protocol | Không phải timeout toàn bộ controller/SQL |
| `keepAliveTimeout` | Thời gian idle chờ request tiếp theo trên keep-alive connection | Không bằng request processing timeout |
| `maxKeepAliveRequests` | Giới hạn số HTTP requests được phép dùng một keep-alive connection theo cấu hình | Không phải tổng số requests của bài tải |

Một ví dụ cấu hình tham khảo:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="2000"
    maxThreads="200"
    minSpareThreads="20"
    acceptCount="100"
    connectionTimeout="20000"
    keepAliveTimeout="15000"
    maxKeepAliveRequests="100" />
~~~

**Những số này chỉ là ví dụ lab, không phải tuning production đề xuất.** Giá trị có hiệu lực phụ thuộc Tomcat version, protocol handler, executor, giới hạn OS, cgroup và cả reverse proxy. Với HTTP/2, số streams và cách phân bổ workers cũng cần xem riêng.

Thay đổi `maxConnections` hoặc `acceptCount` **không có nghĩa Tomcat sẽ tự xử lý nhanh hơn** khi bottleneck là SQL, CPU hay lock contention.

## 11. Socket backlog và accept queue không phải application queue

Một connection mới trải qua các bước như:

~~~text
TCP connection attempt
    |
    v
OS networking queues / listen backlog
    |
    v
Tomcat accepts socket
    |
    v
Connector/TLS/HTTP parsing
    |
    v
Executor worker / Servlet
    |
    v
Application response
~~~

Khi Tomcat/OS đã bão hòa:

- Kết nối mới có thể bị từ chối, timeout hoặc chờ.
- Reverse proxy có thể trả 502/503/504 tùy tình huống.
- TCP backlog có thể bị giới hạn hoặc điều chỉnh bởi OS.
- HTTP request trên keep-alive connections hiện hữu có hành vi khác connection mới.

**`acceptCount` liên quan socket backlog**, không phải một Redis-like queue lưu bền vững HTTP requests để Servlet xử lý sau. Không so sánh nó trực tiếp với số requests đến/giây mà bỏ qua keep-alive và OS constraints.

## 12. MaxThreads và JDBC pool là hai giới hạn khác nhau

Giả sử Tomcat `maxThreads=200`, JDBC pool `maximumPoolSize=30`. Nếu 150 requests cùng chạy SQL chậm, nhiều worker sẽ đợi connection từ pool dù Tomcat còn 200 workers. Kịch bản:

~~~text
Tomcat active worker threads: 150
JDBC connections active:     30 / 30
JDBC connection waiters:    120
CPU utilization:            25%
HTTP p99 latency:            high
~~~

Tín hiệu này gợi ý database/pool bottleneck hơn là thiếu CPU hay thiếu Tomcat workers. Tăng `maxThreads` lên 400 có thể làm nhiều requests chờ JDBC hơn và kéo dài queueing.

Khi test phải ghi lại các giới hạn phụ trợ:

- JDBC pool maximum connections và borrow timeout.
- Database connection/CPU/locking capacities.
- Outbound HTTP client max connections và timeouts.
- Rate limiter và connection limits của reverse proxy.
- JVM heap, CPU quota, GC và file descriptor limits.

**Bài test tải Tomcat thực chất còn đo bottleneck của toàn request path**, trừ khi endpoint được thiết kế cô lập riêng Connector/Servlet.

## 13. Chọn endpoint kiểm thử theo mục tiêu

Không nên dùng một endpoint duy nhất cho mọi kết luận.

| Endpoint | Đặc trưng | Dùng để phân tích |
|---|---|---|
| `GET /health/fast` | Response nhỏ, không DB, không cache quá phức tạp | Baseline HTTP stack/Connector |
| `GET /api/items/{id}` | Đọc DB/cache, JSON response | Workload đọc thực |
| `POST /api/cart` | Session hoặc DB transaction | Write path, concurrency và consistency |
| `GET /api/report` | CPU/DB nặng | Saturation và timeout |
| `GET /static/app.js` | Static resource/cache | Network/cache/response sizes |
| `GET /api/stream` | Long-held response | Active connections, streaming/backpressure |

Một response **200 trên `/health` không chứng minh endpoint checkout đạt SLO**. Ngược lại, một endpoint DB chậm không chứng minh Tomcat Connector có lỗi.

Với request POST, cần sử dụng **test tenant/data**, cleanup và idempotency để tránh tạo bản ghi/thanh toán thật. Không chạy load test trực tiếp lên production order/payment mà không có phê duyệt và cô lập giao dịch.

## 14. Kịch bản tải phải có workload contract

Trước khi chạy, ghi một bảng “hợp đồng”:

| Trường | Ví dụ lab | Tại sao cần |
|---|---|---|
| Environment | Staging riêng | Không ảnh hưởng user thật |
| Target | `https://shop-staging.example.test` | Định danh hệ thống được phép |
| Protocol | HTTP/1.1 qua TLS | Diễn giải đúng socket reuse |
| Endpoint mix | 80% GET items, 20% GET details | Gần hành vi muốn kiểm tra |
| Arrival target | 100 request/s | Offered load định lượng |
| Concurrent connections target | Tối đa 50 HTTP/1.1 connections ở client | Không nhầm với VUs |
| Duration | Warm-up 30s, đo 120s, cooldown 30s | Tách JIT/GC khởi đầu |
| Latency SLO | p95 dưới 300ms | Tiêu chí pass/fail |
| Error budget | HTTP 5xx dưới 0,1% | Ngưỡng chất lượng |
| Abort condition | DB latency/CPU/memory vượt guardrail | An toàn cho staging |
| Ownership | Đội chịu trách nhiệm duyệt test | Có người giám sát và dừng |
| Data | Read-only test data | Giảm tác động phụ |

Các số chỉ ví dụ, cần thay theo SLO/capacity của ứng dụng và hạ tầng. **Công cụ thử tải không phải tất cả đều điều khiển độc lập hai đại lượng “connections” và “RPS”**, nên phải chọn công cụ và verify achieved behavior trước khi tuyên bố chúng đã được kiểm soát.

## 15. Kiểm soát “tổng requests”, “in-flight” và “arrival rate”

Ba mục tiêu khác nhau cần ba loại ràng buộc:

1. **Tổng request cố định:** phát đúng `N` request logic, ví dụ 10.000, với concurrency cap; thời lượng phụ thuộc service speed.
2. **Concurrency cố định:** duy trì `V` actors hoặc requests đang chờ; tổng request phụ thuộc duration/latency.
3. **Arrival rate cố định:** cố gắng phát `R` iterations/s; concurrency tự thay đổi theo latency trong giới hạn VU/budget.

Nếu một iteration gọi **hai HTTP requests**, rate 100 iterations/s có thể tạo xấp xỉ 200 HTTP requests/s trước redirects/retries. Nếu công cụ tự follow redirect, một `GET` trong script có thể sinh nhiều HTTP requests trên wire.

Để đo một mục tiêu chính xác:

- Một iteration phải phát **một HTTP request rõ ràng** nếu muốn rate iterations/s xấp xỉ HTTP requests/s.
- Tắt redirect hoặc tính riêng redirects nếu không nằm trong hợp đồng.
- Không retry tự động mà không báo mỗi attempt.
- Ghi client request counters và server access log/request counters.
- Theo dõi failed/dropped/scheduled-but-not-executed iterations.
- Không hạ độ nghiêm của test chỉ vì client không theo kịp target.

## 16. Phân biệt ranh giới client, proxy và server khi báo số liệu

Có thể cùng lúc thấy:

~~~text
Load generator attempted:   12,000 iterations
Client HTTP requests sent:  11,900
Proxy requests received:   11,900
Tomcat access log entries: 11,700
Application 2xx responses: 11,620
Application 5xx responses:     80
Proxy timeouts before Tomcat:  200
~~~

Trong ví dụ giả lập, **không thể coi 12.000 iterations là 12.000 requests Tomcat xử lý thành công**. Phải giải thích nguồn chênh lệch, timeout ở từng tầng, redirects, connection errors và response codes.

Khi có CDN/cache/proxy:

- Proxy có thể trả 304/429/503 mà không chạm Tomcat.
- Cache có thể trả 200 không cần backend.
- Backend retries có thể **tăng số request tới Tomcat** so với client requests.
- Một lần request timeout ở proxy có thể vẫn chạy tiếp ở Servlet/DB nếu cancellation không propagated.

Do đó hãy thu thập timestamp, status và correlation ID an toàn, ghi rõ **cùng cửa sổ thời gian và cùng endpoint mix** khi đối chiếu.
## 17. k6: giới hạn số virtual users trong closed workload

k6 là công cụ scripting load testing; một bài đơn giản có thể giữ số VUs cố định:

~~~javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  scenarios: {
    steady_users: {
      executor: 'constant-vus',
      vus: 20,
      duration: '2m',
      gracefulStop: '20s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
  },
};

const TARGET = __ENV.TARGET_URL || 'http://127.0.0.1:8080';

export default function () {
  const response = http.get(
    TARGET + '/health/fast',
    { redirects: 0 },
  );
  check(response, { 'HTTP 200': (r) => r.status === 200 });
  sleep(1);
}
~~~

Ví dụ này giới hạn **20 VUs**, không phải “chính xác 20 TCP connections” hoặc “20 requests/s”:

- Sau khi request hoàn tất, mỗi VU nghỉ 1 giây.
- Khi response chậm, tổng số iterations/s giảm.
- Request có thể tái sử dụng connections.
- `http_req_duration` đo phần thời gian HTTP request theo metric k6, không phải toàn bộ iteration gồm `sleep`.
- Redirects bị tắt để một `http.get` không tự tạo chuỗi GET mới.
- `TARGET_URL` chỉ được thay bằng endpoint bạn có quyền kiểm thử.

Nếu muốn kiểm thử session login/cookie, cần mô hình dữ liệu/luồng riêng, không dùng endpoint health rồi kết luận về workload thật.

## 18. k6: đặt tốc độ request với constant-arrival-rate

Khi mục tiêu là **100 HTTP requests/giây** với endpoint đơn giản một request/iteration, dùng một arrival-rate executor:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    fixed_rate: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 30,
      maxVUs: 100,
      gracefulStop: '20s',
    },
  },
  thresholds: {
    http_req_failed: [{ threshold: 'rate<0.005',
      abortOnFail: true, delayAbortEval: '30s' }],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
  },
};

const TARGET = __ENV.TARGET_URL || 'http://127.0.0.1:8080';

export default function () {
  const res = http.get(
    TARGET + '/health/fast',
    {
      redirects: 0,
      timeout: '5s',
      tags: { endpoint: 'health-fast' },
    },
  );
  check(res, { 'status is 200': (r) => r.status === 200 });
}
~~~

**Hiểu chính xác từng giới hạn:**

- `rate=100` và `timeUnit=1s` có nghĩa k6 **cố khởi tạo 100 iterations mỗi giây**. Với một request/iteration, đây là mục tiêu khoảng 100 HTTP requests/s.
- `preAllocatedVUs=30` cấp VUs ban đầu; `maxVUs=100` đặt **giới hạn số VUs có thể được dùng**, không phải giới hạn TCP sockets.
- Nếu server chậm hoặc VUs không đủ, có thể xuất hiện `dropped_iterations`; actual request count sẽ thấp mục tiêu.
- Nếu client CPU/FD/network quá tải, arrival scheduler cũng không thể phát chính xác theo lịch.
- Check 200 giúp phát hiện lỗi nghiệp vụ ngay cả khi HTTP failures metric còn thấp.
- `abortOnFail` và threshold chỉ dựa trên metric client; **vẫn cần giám sát guardrails của hệ thống** như DB health, heap và memory.
- Một GET có thể trả 304/redirect tùy app; ví dụ cố định yêu cầu 200 theo hợp đồng endpoint lab.

Script này **không đồng thời giới hạn đúng 50 TCP connections**. Để kiểm soát cả connection count và request rate của một endpoint HTTP/1.1, xem công cụ ở phần wrk2 hoặc điều khiển connection pool của client và đo kết quả.

## 19. Chạy k6 an toàn và đọc các metric cần thiết

Chạy chỉ trên staging/lab:

~~~bash
TARGET_URL=http://127.0.0.1:8080 k6 run fixed-rate.js
~~~

Tên script `fixed-rate.js` là file của lab riêng, không phải file mà bài học hiện tại yêu cầu tạo. Trên Windows PowerShell, việc đặt environment variable trước lệnh khác bash; dùng cú pháp shell tương ứng.

Các metric nên ghi:

| Metric k6 | Ý nghĩa và cách diễn giải |
|---|---|
| `http_reqs` | Tổng số HTTP requests được phát theo k6 |
| `http_req_duration` | Duration metric request HTTP; xem avg/p95/p99 |
| `http_req_failed` | Tỷ lệ request không thành công theo response callback/expected statuses |
| `iterations` | Số vòng script hoàn thành |
| `dropped_iterations` | Iterations không thể bắt đầu đúng lịch/capacity |
| `vus`/`vus_max` | Virtual users, không phải socket count |
| `http_req_connecting` | Thời gian thiết lập TCP connection khi cần |
| `http_req_tls_handshaking` | Chi phí TLS handshake theo metric |
| `data_received`/`data_sent` | Lượng byte nhận/gửi từ phía client |
| `checks` | Kết quả assertions theo logic app |

**Không lấy `iterations/s` làm RPS nếu trong mỗi iteration có nhiều HTTP calls**. Không dùng `vus_max` làm bằng chứng thực tế đã dùng từng ấy socket. Cần so sánh request counters giữa k6 và Tomcat/access logs.

Với test rate ổn định, `dropped_iterations > 0` là dấu hiệu **tốc độ mong muốn đã không được phát đầy đủ**, dù số response hoàn tất trông vẫn tốt.

## 20. k6: số kết nối được tái sử dụng như thế nào?

k6 có các tùy chọn ảnh hưởng connection reuse, nhưng chúng không biến VU thành socket quota chính xác:

- **Mặc định:** client có thể dùng HTTP keep-alive/reuse tùy transport và target.
- **`noConnectionReuse`**: khi bật, công cụ hạn chế việc tái sử dụng TCP connections giữa HTTP requests theo cách được k6 hỗ trợ, khiến nhiều handshake hơn.
- **`noVUConnectionReuse`**: ảnh hưởng reuse giữa các iteration của một VU theo hành vi của phiên bản k6.

Các tùy chọn và semantics chi tiết cần kiểm tra trên **đúng phiên bản k6** dùng trong lab. Đừng bật `noConnectionReuse` chỉ để gây thêm connection churn khi câu hỏi là throughput của ứng dụng với keep-alive thực tế.

Nếu cần kiểm chứng:

1. Kiểm tra protocol qua client/debug/ingress metrics.
2. Quan sát số TCP established connections ở phía load generator.
3. Quan sát connection count thực tế của Tomcat Connector.
4. So sánh `http_req_connecting` và `http_req_tls_handshaking`.
5. Kiểm tra proxy backend pool có thay đổi không.

Kết luận phải nói rõ **mục tiêu kiểm thử là connection reuse thật trong production hay worst-case new-connection churn**.

## 21. wrk2: đặt đồng thời số HTTP/1.1 connections và target RPS

Một công cụ có khả năng điều chỉnh **cả số connections phía client và tốc độ phát requests** là **wrk2**, biến thể có rate limiter của wrk. Trên một bản cài hỗ trợ flag `-R`, ví dụ:

~~~bash
wrk -t2 -c50 -d120s -R100 --latency \
  http://127.0.0.1:8080/health/fast
~~~

**Lưu ý quan trọng:** binary thường có tên `wrk` ngay cả khi được build từ **wrk2**. `wrk` nguyên bản **không hỗ trợ `-R`**; trước khi chạy cần kiểm tra `wrk --help` và xác định đây đúng bản wrk2.

Ý nghĩa:

- `-t2`: hai client threads tạo tải.
- `-c50`: mục tiêu duy trì tới 50 HTTP client connections theo khả năng wrk2.
- `-d120s`: chạy khoảng 120 giây.
- `-R100`: target rate 100 requests/second của wrk2.
- `--latency`: hiển thị thống kê độ trễ khi công cụ hỗ trợ.

**Đừng báo “đã giữ đúng 50 established sockets trong toàn bộ 120 giây” chỉ từ flag `-c50`**. Connection errors, keep-alive/server close, warm-up và proxy pooling có thể khiến actual open sockets khác. Cần đo client/server counters.

wrk2 hữu ích cho các endpoint HTTP/1.1 tương đối đơn giản và rate-limited testing. Với kịch bản login, nhiều URL, browser behavior, HTTP/2 hoặc cookies phức tạp, hãy chọn công cụ hỗ trợ protocol/workload đó và đo connection count thực tế thay vì ép kết luận từ flag CLI.

## 22. wrk2 và vấn đề coordinated omission

Một lỗi phổ biến trong benchmark là **coordinated omission**: khi server chậm, client chờ request trước hoàn tất nên không gửi các request lẽ ra đã xảy ra trong lúc server nghẽn. Nếu công cụ chỉ tính các request đã phát/hoàn thành, latency có thể trông đẹp giả tạo.

Ví dụ:

~~~text
Tải dự kiến: mỗi 10 ms có một request
Server pause: 500 ms

Closed-loop generator:
  request A bị kẹt 500 ms
  các request “đáng ra” trong khoảng đó không được phát

Open-loop scheduled load:
  các arrivals vẫn được lên lịch trong giới hạn công cụ
  backlog/latency xấu được quan sát rõ hơn
~~~

wrk2 được thiết kế có cơ chế thống kê/hiệu chỉnh latency gắn với target rate để giảm bias coordinated omission. Tuy vậy, kết quả còn phụ thuộc **khả năng generator theo kịp rate**, network và phiên bản công cụ.

Khi báo cáo:

- Phân biệt latency đo trực tiếp và latency hiệu chỉnh/theo lịch nếu công cụ cung cấp.
- Trình bày target RPS, achieved RPS và số timeout/errors.
- Ghi rõ công cụ, version, flags và protocol.
- Không so sánh p99 của hai công cụ với định nghĩa latency khác nhau mà không chú thích.

## 23. Công cụ đặt tổng request: ví dụ hey

Nếu mục tiêu chính là gửi **N requests** với một mức concurrency giới hạn, `hey` là công cụ phù hợp cho HTTP load test đơn giản:

~~~bash
hey -n 1000 -c 20 \
  http://127.0.0.1:8080/health/fast
~~~

Ý nghĩa:

- `-n 1000`: tổng số requests công cụ **cố gửi**.
- `-c 20`: số workers/concurrency được cấu hình.
- Kết quả thời lượng và RPS phụ thuộc latency/hiệu năng, không bị khóa ở một target RPS.
- Không coi `-c 20` là bằng chứng chính xác có 20 TCP connections đang mở ở mọi thời điểm.
- Cần kiểm tra kết quả thực tế, số errors và behavior của bản hey được sử dụng.

Để kiểm thử giới hạn request totals, đây là bài hữu ích; để kiểm thử **target RPS cố định** hoặc **kết nối ở một mức xác định**, phải dùng điều khiển bổ sung/công cụ khác.

Không nhầm `-n` là số user sessions. Một user có thể thực hiện nhiều requests, và một request có thể qua nhiều proxies.

## 24. ApacheBench và JMeter: vẫn dùng được nhưng phải hiểu hạn chế

**ApacheBench (`ab`)** thường có tham số `-n` total requests, `-c` concurrent requests và `-k` keep-alive:

~~~bash
ab -n 1000 -c 20 -k \
  http://127.0.0.1:8080/health/fast
~~~

Đây là lab HTTP đơn giản, không phải lựa chọn tốt nhất cho mọi TLS/HTTP2/user-journey test. `-c 20` giới hạn outstanding requests trong mô hình tool, không điều khiển một RPS cố định; việc bật `-k` thay đổi connection reuse.

**Apache JMeter** phù hợp với nhiều bước HTTP, login, cookies và CSV test data. Tuy nhiên:

- Số threads/users không bằng số TCP sockets.
- Throughput timer hoặc arrivals phải được cấu hình/hiệu chuẩn phù hợp.
- Assertions và listeners nặng có thể làm chậm generator.
- Chạy non-GUI/distributed khi cần theo hướng dẫn của công cụ và theo năng lực hạ tầng.
- Không đặt GUI listeners lưu full response bodies cho hàng triệu requests.

Chọn công cụ theo yêu cầu thí nghiệm thay vì mặc định “tool có nhiều VUs” thì mô phỏng được kết nối và request rate chính xác.

## 25. Khi muốn thử new-connection churn

Một số sự cố chỉ xảy ra khi khách hàng **liên tục tạo kết nối mới**:

- TCP handshake/TLS handshake CPU tăng.
- File descriptor/sockets bị cạn.
- Reverse proxy connection pool không tái sử dụng.
- Accept queue và connection timeouts tăng.
- NAT/firewall state exhaustion ở tầng hạ tầng.

Vì vậy đôi khi cần hai bài đối chứng:

| Bài | Reuse | Mục tiêu |
|---|---|---|
| Keep-alive thực tế | Reuse nhiều requests/connection | Throughput/latency của traffic bình thường |
| Connection churn | Tạo nhiều connections mới có kiểm soát | Accept/TLS/fd limits và failure behavior |

**Không làm bài churn có tốc độ cao trên production.** Chỉ chạy staging cô lập, giới hạn số requests, tốc độ tạo kết nối, thời gian và quan sát FD/CPU/TLS. Nếu client có HTTP/2, hãy xác minh nó có đang multiplex hay không trước khi diễn giải “new connection per request”.

Không dùng scripts tự mở hàng chục nghìn socket vô thời hạn; mục tiêu ở đây là **đo lường và an toàn**, không phải làm cạn tài nguyên.

## 26. Ma trận thử nghiệm để tách connection limit và rate limit

Một ma trận staging ví dụ cho endpoint GET ngắn:

| Case | Connections phía client (HTTP/1.1) | Target RPS | Duration | Câu hỏi |
|---|---:|---:|---:|---|
| A | 10 | 50 | 120s | Baseline thấp |
| B | 10 | 200 | 120s | 10 connections có đủ khi latency tăng? |
| C | 50 | 200 | 120s | Tăng connections có giải phóng bottleneck không? |
| D | 50 | 500 | 120s | Ở rate cao, client/server có theo kịp? |
| E | 100 | 500 | 120s | So sánh với D để tách bottleneck |
| F | 100 | 800 | 120s | Tìm knee point trước overload |

Các giá trị chỉ được dùng **nếu staging đã cho phép ngân sách này** và có guardrails. Với HTTP/2, mô hình bảng cần thay connection/stream concurrency semantics; không dùng cùng nhãn “50 connections” để so sánh hai protocol mà không giải thích.

Giữ nguyên workload, response size, DB state, cache conditions và server resources giữa cases. Dùng thứ tự thử có cooldown; nếu hệ thống vẫn đang GC hoặc cache warm-up từ case trước, kết quả có thể nhiễu.

## 27. Baseline, warm-up, steady-state và cooldown

Một lượt kiểm thử nên tách:

~~~text
0–30 s:       Warm-up, JIT/class loading/caches
30–150 s:     Steady measurement window
150–180 s:    Cooldown / no new load
~~~

Đây là ví dụ thời lượng, không phải chuẩn bắt buộc. Với các phép thử ngắn như 120 giây, có thể chạy warm-up riêng rồi mới chạy steady-state bằng một command khác, bảo đảm cùng initial conditions.

Cần tránh:

- Đo lẫn cold-start JIT spike với steady-state latency khi không có chủ đích.
- Bỏ qua GC pauses vì run quá ngắn.
- Thử case tiếp theo ngay sau khi DB pool/queue chưa phục hồi.
- So sánh dữ liệu khi tỷ lệ cache hit khác nhau.
- Để background cron/job chạy trùng chỉ một case.
- Không làm sạch test data và tạo ảnh hưởng tích lũy.

Nếu mục tiêu là **cold-start under load**, phải ghi đó là một thí nghiệm khác với steady-state capacity.

## 28. Giới hạn an toàn trước khi bấm chạy

Kiểm thử tải phải có một **load budget** được cấp phép:

1. Xác định máy/namespace staging, đích IP/hostname và đường mạng.
2. Nhận xác nhận từ chủ sở hữu ứng dụng, database và platform nếu dùng tài nguyên chung.
3. Đặt giới hạn **target RPS, VUs/connections, duration và retries**.
4. Có cách dừng công cụ ngay và có người chịu trách nhiệm trực.
5. Chọn data set không chứa PII, không gửi emails/SMS/thanh toán thật.
6. Giới hạn endpoint POST và chuẩn bị cleanup/idempotency.
7. Giám sát CPU quota/throttling, RSS/cgroup memory, GC, DB pool wait, 5xx.
8. Theo dõi generator CPU/FD/network để biết khi công cụ trở thành bottleneck.
9. Không mở JMX/Manager/Tomcat debug ports ra mạng công khai.
10. Nếu thấy lỗi tăng vượt ngưỡng hoặc dependency chung suy giảm, dừng và phục hồi.

Một mức guardrail minh họa: dừng thử khi DB pool wait liên tục tăng, Tomcat 5xx tăng hoặc hệ thống staging tác động shared infrastructure. **Ngưỡng số cụ thể phải được xác nhận theo SLO của tổ chức**, không sao chép từ bài học vào production.

## 29. Phân biệt client capacity và Tomcat capacity

Máy tạo tải cũng có giới hạn:

- CPU cần cho TLS/HTTP encoding và JS scripting.
- TCP sockets, ephemeral ports và file descriptors.
- Network bandwidth/packet loss.
- Garbage collection của chính tool runtime.
- DNS lookup hoặc proxy settings.
- OS scheduler/timer resolution.
- Thời gian ghi CSV/log/file hoặc GUI listeners.
- Limit của load generator container.

Dấu hiệu **client không theo kịp**:

~~~text
Target rate:           500 rps
Actual offered rate:   310 rps
dropped_iterations:    increasing
Client CPU:            saturated
Tomcat busy threads:   low
DB pool:               mostly idle
~~~

Khi đó không được kết luận “Tomcat chỉ xử lý tối đa 310 RPS”. Tăng năng lực generator, giảm overhead script hoặc dùng distributed generators trong giới hạn được phê duyệt, rồi **đo lại thực tế**.

Dấu hiệu **Tomcat/backend bão hòa** khác:

~~~text
Target offered rate:   500 rps
Generator stable:      yes
Server p99:            rising
Tomcat busy threads:   near limit
DB waits:              rising
5xx/timeouts:          increasing
~~~

Trong trường hợp này cần phân tích application/DB/Connector, không chỉ tăng năng lực load generator.

## 30. Tác động của HTTPS và HTTP protocol lên kết quả

Một bài test HTTPS khác HTTP trực tiếp ở:

- TLS handshake và session resumption.
- Certificate validation và hostname/SNI.
- ALPN negotiation cho HTTP/2.
- Cipher/provider/JDK và CPU overhead.
- Sự khác biệt request routing qua proxy.
- Keep-alive và idle timeouts.
- HTTP/2 concurrent streams và flow control.
- Header compression và payload compression.

Nên ghi:

~~~text
Client -> ingress:    HTTPS, HTTP/2
Ingress -> Tomcat:    HTTP/1.1 keep-alive
TLS termination:      ingress
Hostname / SNI:       shop-staging.example.test
Response compression: enabled
~~~

Chỉ khi so sánh đồng nhất protocol/path mới có thể kết luận tuning thực sự có tác dụng. **Đừng dùng `curl -k` hoặc tắt certificate verification để làm benchmark “thành công” nếu điều đó che lỗi TLS config**.

## 31. Giới hạn redirect, retry và caching để kiểm soát số request

Các nguồn làm tổng request lệch kế hoạch:

- HTTP 301/302/307/308 redirect từ HTTP sang HTTPS hoặc login.
- Reverse proxy retry upstream theo status/timeout.
- HTTP client tự retry connection resets/timeouts.
- Browser tải thêm CSS, JS, images, favicon.
- App gọi thêm resource/redirect theo workflow.
- CDN trả cache hit mà không gửi tới Tomcat.
- Retry từ application JS hoặc load test script.

Kịch bản đơn giản muốn **1 iteration = 1 GET** thì phải tắt follow redirects và không tự retry, hoặc đo và báo đầy đủ số request thực tế.

Với kịch bản mô phỏng người dùng, **đừng tắt mọi redirect/retry chỉ để số đẹp**. Hãy giữ behavior thật và báo rõ tổng business journeys, HTTP requests per journey, retries và cache hit/miss; như vậy số liệu có thể giải thích.
## 32. JMX: quan sát Connector và request counters

Chỉ nhìn tốc độ phía client là chưa đủ. Khi muốn biết Tomcat bị nghẽn ở đâu, cần đo đúng **instance và Connector**.

| Nhóm MBean/metric | Tín hiệu thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| `Catalina:type=ThreadPool,...` | `currentThreadCount`, `currentThreadsBusy` và Executor counters theo implementation | Worker threads có bão hòa? |
| `Catalina:type=GlobalRequestProcessor,...` | `requestCount`, `errorCount`, `processingTime`, `bytesSent` | Tomcat thực xử lý bao nhiêu requests? |
| Connector/protocol | Connection counters được hỗ trợ | Số connections tới backend thay đổi ra sao? |
| JVM Memory/GC | Heap used, GC pause, allocation | JVM có gây latency spikes? |
| JVM Threading | Thread count/blocked/waiting | Có contention hoặc leaks? |
| Context/Manager | Active sessions, session expiry | Session state có ảnh hưởng workload? |

ObjectName/attributes **không nhất thiết giống nhau** giữa Tomcat 9, 10.1, 11, các protocol handlers và shared Executor. Hãy khám phá MBeans thực tế của đúng JVM, không tự coi một attribute vắng mặt là chứng cứ server không hoạt động.

Không mở remote JMX không xác thực lên Internet chỉ để benchmark. Dùng metrics exporter hoặc JMX client có quyền truy cập phù hợp với policy.

## 33. Xác minh connections tại hệ điều hành

OS socket counters hỗ trợ kiểm chứng số **TCP connections đang mở**. Ví dụ lệnh chỉ đọc trên máy Linux lab được cấp quyền:

~~~bash
ss -s
ss -tan state established '( sport = :8080 )'
ulimit -n
~~~

Những giới hạn cần nhớ:

- Socket ESTABLISHED có thể idle trong keep-alive.
- HTTP/2 multiplex nhiều streams trên cùng TCP socket.
- Socket giữa client→ingress không bằng sockets ingress→Tomcat.
- Một host có nhiều nguồn request; cần lọc đúng IP/port/PID.
- Network namespaces ở container làm góc nhìn khác host.
- `ulimit -n` của terminal không nhất thiết là FD limit của service Tomcat.
- TIME_WAIT/CLOSE_WAIT không phải established requests đang chạy.

Trên Windows, có thể dùng `Get-NetTCPConnection` và lọc LocalPort/PID theo quyền. Ghi rõ **tầng, thời điểm, protocol và loại socket state** khi báo connection count.

## 34. Access log giúp đối chiếu request count

Tomcat `AccessLogValve` có thể ghi method/path, status, response bytes và thời gian xử lý. Một đoạn cấu hình minh họa:

~~~xml
<Valve
    className="org.apache.catalina.valves.AccessLogValve"
    directory="logs"
    prefix="localhost_access_log"
    suffix=".txt"
    pattern='%h %t "%r" %s %b %D' />
~~~

Ở các bản Tomcat phổ biến, `%D` biểu thị request processing duration bằng milliseconds. Cần xác nhận semantics ở bản Tomcat đang chạy.

**Đừng log session cookie `JSESSIONID`, Authorization header, raw token hoặc PII** chỉ để kiểm thử. File logging và log shipping cũng tiêu CPU/disk I/O; các cases phải có cùng logging setup nếu muốn so sánh công bằng.

Access log có thể không ghi socket failures, TLS handshake errors hay proxy 502 xảy ra trước HTTP request đến Tomcat. Vì vậy phải đối chiếu client attempted requests, proxy counters, Tomcat requestCount và log entries trên cùng cửa sổ thời gian.

## 35. Theo dõi JVM và dependency song song

| Tầng | Metrics | Đầu mối chẩn đoán |
|---|---|---|
| Generator | Achieved RPS, CPU/network, dropped iterations | Client phát đủ tải không? |
| Proxy/LB | Backend connections, retries, 502/503/504 | Tắc trước Tomcat hay sau? |
| Tomcat | Busy threads, connections, requestCount/errors | Connector/Executor bão hòa? |
| JVM | CPU quota/throttling, GC, heap, thread states | CPU/GC/lock contention? |
| Application | p95/p99 theo route, business errors | Endpoint nào chậm? |
| JDBC pool | Active/idle/pending, borrow wait | Worker đang chờ pool? |
| Database | Query latency, locks, CPU, connection limit | SQL hoặc DB bottleneck? |
| Outbound client | Pool wait, retries, 429/5xx | Downstream đang bão hòa? |

Nếu Tomcat busy threads cao, CPU thấp và DB pool pending tăng, không nên tăng `maxThreads` theo phản xạ. Nếu generator CPU đã 100% và `dropped_iterations` tăng nhưng Tomcat đang rảnh, kết luận “Tomcat đạt throughput tối đa” cũng sai.

JFR/thread dump có thể hỗ trợ nhưng phải thu trong cửa sổ ngắn, có giới hạn duration/size và đánh giá overhead.

## 36. Capacity là mức đạt SLO, không phải target RPS

Khi tăng offered load, hệ thống có thể đến **knee point**: latency và error rate tăng mạnh trong khi achieved throughput tăng rất ít.

Ví dụ **số liệu giả lập**:

| Target RPS | Achieved RPS | p95 | p99 | Error rate |
|---:|---:|---:|---:|---:|
| 50 | 50 | 70 ms | 110 ms | 0% |
| 100 | 100 | 110 ms | 170 ms | 0% |
| 200 | 199 | 180 ms | 280 ms | 0,1% |
| 300 | 298 | 310 ms | 700 ms | 0,3% |
| 400 | 321 | 1.800 ms | 4.000 ms | 3% |
| 500 | 314 | 5.000 ms | 8.000 ms | 12% |

Nếu SLO là p95 dưới 300ms và lỗi dưới 0,5%, case 300 đã không đạt về latency. **Không công bố capacity 500 RPS khi achieved RPS chỉ 314 với 12% lỗi**.

Kết quả của endpoint health response nhỏ cũng không đại diện toàn bộ checkout/API. Cần ghi workload mix, response size, DB state, cache hit ratio, CPU/memory và thời điểm thử.

## 37. Error rate và latency: định nghĩa rõ mẫu số

Các nhóm lỗi cần phân biệt:

- **Transport:** TCP connect/reset, TLS failure, request timeout không có HTTP response.
- **HTTP 4xx:** sai test data/auth hoặc expected business response.
- **HTTP 429:** rate limiter phản hồi theo chính sách.
- **HTTP 5xx:** ứng dụng, Tomcat, proxy hoặc dependency gặp lỗi.
- **Semantic failures:** HTTP 200 nhưng body/response không đúng nghiệp vụ.
- **Dropped iterations:** request đáng lẽ được lên lịch nhưng chưa hề phát.

Báo cáo nên ghi riêng số requests attempted, responses received, 2xx/4xx/5xx, transport errors và dropped iterations. Nếu “5xx rate” tính trên HTTP responses, phải nói rõ transport errors không thuộc mẫu số đó.

Đối với latency:

1. Thu p50, p95, p99 và timeout distribution.
2. Nêu latency từ client end-to-end hay server processing time.
3. Kiểm tra công cụ có loại timed-out requests khỏi percentile không.
4. Không dùng mean thay tail latency.
5. Không suy luận p99.9 đáng tin từ một bài test quá ít samples.
6. Ghi protocol/retry/redirect và measurement window.

Kết luận cần dựa trên **offered và achieved load** cùng định nghĩa metric, không chỉ một biểu đồ p99 đẹp.

## 38. Các loại load test cần tách riêng

| Loại thử | Mục đích | Ràng buộc cần giữ |
|---|---|---|
| Smoke | Kiểm tra tool/script/endpoint | Ít request, không làm nghẽn |
| Baseline | Đo mức thấp ổn định | Fixed rate, duration |
| Step load | Tìm knee point | Tăng theo bậc, cooldown |
| Spike | Mô phỏng burst | Rate/connection/time cap |
| Soak | Tìm GC/memory/resource growth | Rate vừa, time window/monitoring |
| Connection churn | Quan sát TCP/TLS accept pressure | New connections/s và requests được cap |
| Recovery | Đo phục hồi sau spike | Giảm về baseline, theo dõi queue draining |

Tách warm-up, steady-state và cooldown. Đừng chạy case mới khi DB pool/JVM/queue chưa trở lại trạng thái hợp lý, hoặc đặt mọi loại test trong một kịch bản kéo dài không có người giám sát.

## 39. Lab A: giới hạn arrival rate với k6

**Môi trường:** staging riêng, endpoint `GET /health/fast` vô hại, Tomcat/JDK/quota đã ghi nhận.

1. Xác nhận hostname/port được phép thử và đường HTTP qua proxy.
2. Dùng k6 `constant-arrival-rate` ở phần 18, bắt đầu 25 iterations/s.
3. Kiểm tra một iteration thực hiện đúng một HTTP GET, không retries/redirects.
4. Thu `http_reqs`, `iterations`, `dropped_iterations`, 2xx/5xx và latency.
5. Nếu còn trong budget, tăng 50 rồi 100 iterations/s bằng các runs riêng.
6. Với mỗi case, giữ cùng app version, data, cache state và duration.
7. Thu Tomcat JMX, OS socket counts, CPU/GC và DB pool metrics.
8. Dừng nếu guardrails bị vượt; không tăng tiếp khi shared service đang suy giảm.
9. Ghi achieved RPS và percentile theo cùng steady-state window.
10. Chỉ kết luận đạt target khi generator không bỏ nhiều iterations.

Ví dụ bảng ghi **minh họa**, không phải kết quả thực:

~~~text
Target:                     100 iterations/s
Requests/iteration:            1
Steady duration:             120s
Theoretical request target: ~12,000
Actual requests:           11,990
Dropped iterations:            10
2xx:                       11,950
5xx:                           40
p95/p99:                (điền từ kết quả đo)
Busy threads:           (điền từ Tomcat JMX)
~~~

Đừng bịa p95/p99 còn thiếu. Nếu tool không theo kịp rate, ghi “không đạt offered load”, không tuyên bố server đã pass SLO ở target chưa thực sự phát.

## 40. Lab B: giữ connections rồi thay target RPS

Dùng wrk2 hoặc công cụ có **HTTP/1.1 client connection cap và request-rate limiter** sau khi kiểm tra binary/version.

~~~text
A: 10 connections,  50 RPS, 120s
B: 10 connections, 100 RPS, 120s
C: 50 connections, 100 RPS, 120s
D: 50 connections, 200 RPS, 120s
~~~

1. Kiểm tra binary hỗ trợ `-R` và target HTTP/1.1.
2. Chạy từng case với warm-up/cooldown, trong budget được duyệt.
3. Đo socket ESTABLISHED thực tế ở generator, ingress và Tomcat.
4. Thu target/achieved rate, HTTP status, timeouts, p95/p99 và request totals.
5. Đối chiếu JMX Connector, GlobalRequestProcessor và access logs.
6. Nếu tăng C giúp giữ target RPS, client concurrency có thể đang giới hạn rate.
7. Nếu tăng C không cải thiện throughput, tìm CPU/DB/lock/proxy bottleneck.
8. Nếu generator bão hòa, phải sửa generator rồi thử lại.

Không dùng kết quả wrk2 HTTP/1.1 để kết luận trực tiếp về giới hạn HTTP/2 stream multiplexing.

## 41. Lab C: tổng request cố định

Với endpoint test được phép:

~~~bash
hey -n 1000 -c 20 \
  http://127.0.0.1:8080/health/fast
~~~

- `-n` đặt tổng requests dự kiến.
- `-c` đặt mức concurrency/workers của tool, không bảo đảm số TCP sockets cố định.
- Duration và achieved RPS phụ thuộc latency và host/generator performance.
- Khi endpoint quá nhanh, 1.000 requests có thể tạo một burst đáng kể; hãy thử mức c thấp trước.

So sánh client counts với Tomcat access logs cùng cửa sổ, ghi 2xx/5xx/connection errors và thời lượng. Không coi “1.000 requests” là “1.000 users” hay “1.000 requests/second”.

## 42. Hai tình huống chẩn đoán phổ biến

**A. Tăng connections nhưng throughput không tăng**

Giả sử 20→100 client connections, achieved throughput vẫn quanh 200 RPS nhưng p99 tăng từ 300ms lên 3 giây. Kiểm tra target rate, endpoint mix, Tomcat busy threads, JDBC pool pending, DB locks, CPU/GC, proxy retries và generator errors. Khi root cause là DB wait/lock contention, tăng `maxThreads` có thể làm tệ hơn.

**B. RPS đạt nhưng Tomcat chỉ thấy ít connections**

Giả sử 100 VUs đạt 500 RPS nhưng ingress→Tomcat chỉ giữ 20 sockets. Điều này có thể bình thường do HTTP keep-alive, HTTP/2 multiplexing, proxy backend pooling hoặc LB chia traffic. Cần kiểm tra protocol từng hop, actual in-flight requests và per-node counters, không mặc nhiên coi tool không tạo tải.

**C. Client không phát đủ rate**

Target 500 RPS nhưng k6 chỉ phát 300, `dropped_iterations` tăng, client CPU bão hòa, Tomcat CPU thấp. Kết quả này **không đo được giới hạn Tomcat**. Cần nâng năng lực generator hoặc đơn giản hóa script trong giới hạn được phê duyệt rồi đo lại.

## 43. Mẫu báo cáo kết quả có thể kiểm toán

~~~text
Test ID / timestamp:       ...
Environment / owner:       ...
Tomcat / JDK / app version: ...
CPU/memory and DB pool:    ...
Endpoint and mix:          ...
Client -> ingress protocol: ...
Ingress -> Tomcat protocol: ...

Generator/tool version:    ...
Script/flags:              ...
Total request target:      ...
Connection cap:            ...
VU cap:                    ...
Arrival target RPS:        ...
Duration/warmup:           ...
Retry/redirect policy:     ...

Attempted requests:        ...
HTTP requests sent:        ...
HTTP responses:            ...
2xx/4xx/5xx:               ...
Transport errors:          ...
Dropped iterations:        ...
Achieved RPS:              ...
Latency p50/p95/p99:       ...
Timeout distribution:      ...

Tomcat busy threads:       ...
Tomcat connections:        ...
JVM CPU/GC:                ...
DB pool pending:           ...
Proxy errors/retries:      ...
Generator saturation:      ...

Decision: PASS / FAIL / INCONCLUSIVE
Evidence and caveats:      ...
Next controlled test:      ...
~~~

Nếu không có metric socket hoặc request count theo node, hãy ghi **“chưa thu thập”** và giới hạn kết luận. Không điền số liệu giả để làm báo cáo có vẻ đầy đủ.

## 44. Checklist trước khi kiểm thử tải

- [ ] Đã được phép thử đúng environment/hostname và có người giám sát.
- [ ] Mục tiêu là total requests, RPS, VUs, in-flight hay connections được ghi rõ.
- [ ] Không nhầm VUs với sockets, iterations với HTTP requests, HTTP/2 streams với TCP connections.
- [ ] Có caps cho RPS, connection/concurrency, retries và duration.
- [ ] Có abort conditions khi HTTP SLI, DB, CPU/memory hoặc hạ tầng dùng chung suy giảm.
- [ ] Chỉ dùng test data/endpoint hợp lệ, không gửi thanh toán/email/SMS thật.
- [ ] Có idempotency và cleanup cho writes.
- [ ] Ghi rõ client→proxy→Tomcat protocol, keep-alive và caching.
- [ ] Có warm-up, steady-state, cooldown và timestamp đồng bộ.
- [ ] Đã xác minh công cụ và flags: k6 arrival rate, wrk2 `-R`, hey total requests.
- [ ] Đã kiểm tra redirects, retries và số HTTP calls/iteration.
- [ ] Theo dõi actual sockets, không chỉ cấu hình `-c` hoặc VUs.
- [ ] Ghi target **và** achieved RPS, không bỏ qua dropped iterations.
- [ ] Thu status/semantic failures, transport errors, timeouts và request counts riêng.
- [ ] Theo dõi Tomcat JMX/requestCount/busy threads và access logs theo instance.
- [ ] Theo dõi proxy, JVM CPU/GC, JDBC pool, DB và generator metrics.
- [ ] Không nhầm `maxConnections`, `maxThreads`, `acceptCount` với JDBC pool limit.
- [ ] Không tắt TLS verification, authorization hay JMX security để test dễ dàng.
- [ ] p95/p99 đủ samples, cùng định nghĩa và có timeout distribution.
- [ ] Có rollback/cleanup và kế hoạch thử lại sau tuning.
- [ ] Báo cáo ghi phiên bản, config, thời gian, workload, chứng cứ và giới hạn.

**Kết luận:** Kiểm thử tải Tomcat đáng tin cậy phải **kiểm soát có chủ đích số TCP connections, tổng HTTP requests, request arrival rate, concurrency và thời lượng**, đồng thời đo **giá trị đạt được** chứ không chỉ đọc tham số lệnh. HTTP/1.1 keep-alive, HTTP/2 multiplexing, proxy pooling, Tomcat Connector/Executor, JDBC pool và giới hạn load generator đều có thể khiến VUs, connections và requests khác nhau. Hãy thử theo bậc với ngân sách an toàn, đo client/proxy/Tomcat/JVM/DB cùng cửa sổ, phân tích p95/p99 và errors rồi kết luận theo bằng chứng.





