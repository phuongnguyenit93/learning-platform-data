# Đo trước khi tối ưu và phân biệt nút thắt mạng với nút thắt xử lý

Một ứng dụng gọi API và phàn nàn: “Request mất gần 2 giây, phải tối ưu backend.” Nhóm phát triển định thêm cache, tăng số thread, thậm chí đổi HTTP/1.1 sang HTTP/2. Nhưng khi đo lại, họ thấy:

~~~text
Request A: GET https://api.example.com/reports

DNS lookup             25 ms
TCP connection         95 ms (tính từ sau DNS)
TLS handshake         125 ms (sau TCP)
Từ lúc gửi request
đến byte đầu phản hồi 115 ms
Đọc body 8 MB       1.520 ms
--------------------------------
Tổng                 ~1.880 ms
~~~

Trong ví dụ minh họa này, **phần lớn thời gian nằm ở truyền body**, không nằm ở việc tính toán trước phản hồi. Nếu chỉ tối ưu SQL từ 80 ms xuống 40 ms, người dùng có thể hầu như không cảm nhận khác biệt. Ngược lại, có request body chỉ vài kilobyte nhưng **TTFB 2 giây** vì server đang xếp hàng chờ connection database. **Cùng một tổng thời gian chậm, nguyên nhân và phương án xử lý hoàn toàn khác.**

Bài học **“Đo trước khi tối ưu và phân biệt nút thắt mạng với nút thắt xử lý”** thuộc chương **Hiệu năng**, trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Từ hành trình URL → kết nối → HTTP method/header/body → status/cache/redirect/content negotiation → phản hồi, mục tiêu là biết **đo ở đâu, đọc số liệu thế nào và đưa ra giả thuyết có thể kiểm chứng**, thay vì tối ưu theo cảm giác.

**Sau bài học, bạn có thể:**

- Phân rã latency thành **DNS, kết nối TCP/QUIC, TLS, gửi request, chờ phản hồi, truyền response, client processing**.
- Giải thích đúng **TTFB, total response time, throughput, p50/p95/p99, error rate, request rate, concurrency**.
- Nhận ra những **chỉ dấu có thể** gợi ý nút thắt mạng, server CPU, database, queue, cache, payload hoặc client.
- Đo bằng **curl --write-out**, Browser DevTools, Java HttpClient, **Server-Timing**, tracing và application metrics.
- Thiết kế thực nghiệm có **baseline, warm-up, control variables, repeated measurements, so sánh định lượng**.
- Tránh suy luận sai từ một con số duy nhất, benchmark chạy trên localhost, cache không đồng nhất hoặc tải vượt năng lực hệ thống.
- Chọn tối ưu dựa vào bằng chứng, rồi **đo lại** tác động trên latency, throughput, errors và tài nguyên.

## 1. Nguyên tắc gốc: đo trước, đặt giả thuyết, thử, đo lại

Hiệu năng HTTP không phải một thuộc tính đơn lẻ của server. Người dùng thấy độ trễ **đầu-cuối (end-to-end)**; mỗi lớp có thể cộng thêm thời gian:

~~~text
Ứng dụng client
     |
     | [DNS, TCP/QUIC, TLS, proxy, network RTT]
     v
CDN / load balancer / API gateway
     |
     | [routing, TLS termination, auth, cache lookup]
     v
Application server
     |
     | [request queue, thread pool, CPU, GC, locks]
     |
     +--> Database / Redis / external API
     |       [network, pool wait, query/remote processing]
     |
     v
Serialization + compression
     |
     | [response headers, body transfer, client parsing/render]
     v
Người dùng nhận kết quả
~~~

### 1.1. “Chậm” phải được chuyển thành một phép đo

Thay vì:

> API này chậm.

hãy đặt câu hỏi có thể kiểm chứng:

> Trong giờ cao điểm, POST /checkout từ một vùng người dùng nhất định có **p95 end-to-end latency** vượt ngưỡng mục tiêu, trong khi body nhỏ và p95 chờ DB connection tăng mạnh. Ta sẽ đo từng lớp, tìm nút thắt và kiểm tra sau thay đổi.

Các thông tin quan trọng:

| Câu hỏi | Ví dụ dữ liệu cần biết |
|---|---|
| Endpoint và method nào? | GET /products hay POST /orders |
| Ai bị ảnh hưởng? | Một quốc gia, một ISP, mọi vùng hay chỉ mobile |
| Chậm ở thời điểm nào? | Bình thường, sau deploy, lúc traffic tăng |
| Đo ở đâu? | Browser, máy chủ gọi API, gateway, application |
| Body lớn không? | 2 KB JSON hay 50 MB file |
| Có bao nhiêu requests đồng thời? | 10, 100, 1.000 |
| Có cache/redirect không? | 200 từ origin, 304, 302 nhiều hop, CDN HIT |
| Mức độ lan rộng? | 1 request, p95 của một giờ, lỗi cho cả tenant |
| KPI đích là gì? | p95 dưới ngưỡng, error rate, RPS bền vững |

### 1.2. Vòng lặp tối ưu có bằng chứng

~~~text
1. Xác định SLI/SLO hoặc triệu chứng cụ thể
                  |
                  v
2. Đo baseline trên cùng luồng request
                  |
                  v
3. Phân rã latency và xác định giả thuyết
                  |
                  v
4. Chỉ đổi một hoặc một nhóm biến được kiểm soát
                  |
                  v
5. Đo lại với workload và môi trường so sánh được
                  |
                  v
6. Tính lợi ích, kiểm tra lỗi/tài nguyên/regression
                  |
            +-----+------+
            |            |
          Đạt          Chưa đạt
            |            |
       Ghi kết quả     Cập nhật giả thuyết
~~~

### 1.3. Đừng tối ưu chỉ vì một request lẻ

Một sample có thể chịu:

- DNS lookup và TLS handshake **cold start**.
- TCP/QUIC connection mới thay vì connection reuse.
- JVM JIT warm-up hoặc class loading.
- Cache MISS.
- GC pause ngẫu nhiên.
- Server neighbor noisy.
- Network congestion hoặc retransmission thoáng qua.
- Browser scheduling, extension hoặc tab nền.

Một số sự kiện này quan trọng với người dùng thật, nhưng **một lần đo không mô tả được phân phối tổng thể**. Muốn quyết định, hãy lấy nhiều mẫu và phân tách **cold/warm, cache HIT/MISS, network vùng, traffic level**.

## 2. Phân rã vòng đời request-response theo thời gian

Một phép đo HTTP cần có **điểm bắt đầu và điểm kết thúc rõ ràng**.

~~~text
Client                         Network                         Server
  |                               |                               |
  |-- DNS lookup -----------------|                               |
  |-- TCP/QUIC connect ---------->|                               |
  |-- TLS handshake =============>|                               |
  |-- gửi request headers/body ------------------------------->    |
  |                               |                       Queue / auth
  |                               |                       Handler / DB
  |                               |                       Serialize
  |<---------- response headers / first byte -----------------    |
  |<------------------------ response body -------------------    |
  |-- parse JSON / render UI -->|                                 |
  |                               |                               |
 total HTTP transfer ở client?      user-visible completion?
~~~

### 2.1. Những đại lượng cần phân biệt

| Đại lượng | Điều đo được | Không thể kết luận chỉ từ số đó |
|---|---|---|
| **DNS time** | Thời gian client phân giải hostname theo đo lường của client | “DNS server” duy nhất chậm; kết quả có thể cache/đa bước |
| **Connect time** | Thời gian thiết lập kết nối theo công cụ/protocol | Toàn bộ thời gian server xử lý |
| **TLS handshake** | Thời gian đàm phán bảo mật khi có kết nối mới | Mỗi request đều mất như vậy khi connection reuse |
| **TTFB (time to first byte)** | Thời gian tới byte đầu response từ góc nhìn client | Đúng bằng application CPU time |
| **Response body transfer** | Thời gian nhận body sau khi bắt đầu response | Chỉ do bandwidth mạng; server có thể stream chậm |
| **Total transfer time** | Thời gian tổng theo ranh giới đo HTTP client | Luôn bằng UI time-to-interactive hoặc business completion |
| **Server processing time** | Thời gian trong một span/handler được instrument | Toàn bộ network+proxy+client overhead |
| **CPU time** | Thời gian thực sự tiêu thụ CPU trong scope được đo | Wall time chờ I/O, locks, DB pool |
| **Queue wait** | Thời gian request chờ tới lượt được phục vụ | DNS/RTT của client |

### 2.2. Một mô hình xấp xỉ hữu ích

Với **một request không redirect**, không cache HIT phía client và kết nối mới, có thể mô tả:

\[
T_{\mathrm{client,total}}
\approx T_{\mathrm{DNS}}
+ T_{\mathrm{connect}}
+ T_{\mathrm{TLS}}
+ T_{\mathrm{send}}
+ T_{\mathrm{network,request}}
+ T_{\mathrm{gateway+queue+app}}
+ T_{\mathrm{network,response}}
+ T_{\mathrm{receive}}
\]

Đây là **mô hình tư duy**, không phải công thức để cộng thẳng các trường thời gian của mọi công cụ. Nhiều giá trị đo là **mốc tích lũy từ đầu**, hoặc có các pha **chồng lấn/pipelining/connection reuse**. HTTP/2/3 và browser scheduling còn có thể làm giản đồ khác hẳn.

### 2.3. Phần trước TTFB không chỉ là backend

Giả sử client thấy **TTFB = 900 ms**. Nó có thể bao gồm:

- Đợi connection trong pool của client.
- DNS/TCP/TLS.
- Gửi request headers và body (nếu endpoint đợi nhận xong).
- Network RTT tới gateway/origin.
- Proxy queue, WAF/authentication.
- Backend queue.
- Thời gian truy vấn DB, gọi service khác, CPU/GC.
- Thời gian response headers đi về client.

Do đó **TTFB cao không tự chứng minh CPU chậm**. Cần đo **server-side spans/metrics** và phân tách connection/setup.

### 2.4. Response nhỏ nhưng mất nhiều thời gian

~~~text
GET /config
Body: 1 KB
TTFB: 1.800 ms
Body download: 2 ms
~~~

Rõ ràng không nên ưu tiên tối ưu nén 1 KB body. Hãy kiểm tra **DNS/connect/TLS, proxy/server queue, DB/external I/O, locks, GC và retry**.

### 2.5. Response lớn và TTFB thấp

~~~text
GET /export.csv
Body: 80 MB
TTFB: 120 ms
Total: 12 s
~~~

Server có thể trả headers sớm, sau đó stream dữ liệu từ DB/disk hoặc giới hạn outbound bandwidth. Cần phân biệt **network throughput**, **server streaming generation**, **client receive speed** và **backpressure**. Không kết luận “mạng chậm” chỉ từ khoảng cách giữa TTFB và total.

### 2.6. Redirect và cache làm thay đổi ranh giới một phép đo

~~~text
GET /old     -> 308 /new
GET /new     -> 200 JSON
~~~

“Total request time” của client có auto-follow có thể bao gồm **cả hai request**. Một phép đo application server trên **/new** chỉ đo **hop cuối**, bỏ qua DNS/TLS/cache và redirect đầu.

Với **304 Not Modified**, body có thể rất nhỏ nhưng client vẫn cần cache validation request; với **CDN HIT** backend có thể hoàn toàn không nhìn thấy request.

## 3. Nút thắt mạng và nút thắt xử lý: dấu hiệu, không phải định kiến

**Nút thắt (bottleneck)** là tài nguyên hoặc thành phần đang giới hạn hiệu năng quan sát được tại workload hiện tại. Một request có thể chậm vì mạng, backend, cả hai, hoặc một tầng thứ ba như client/proxy.

### 3.1. Những tình huống nghiêng về mạng hoặc kết nối

| Quan sát | Giả thuyết hợp lý | Cách kiểm chứng |
|---|---|---|
| Chậm chủ yếu ở vùng địa lý xa | RTT/peering/routing khác | So cùng endpoint từ nhiều vùng, kiểm soát CDN |
| DNS timing tăng bất thường | Resolver, cache miss, DNS config | Đo DNS riêng, so cache/cold và resolver được phép |
| TCP/TLS setup tăng, keep-alive nhanh | Cost kết nối mới, RTT/loss/TLS | So cold vs reused connection |
| Body lớn tải lâu, TTFB thấp | Bandwidth, congestion, server stream throttling | So bytes/sec, interface stats, server stream spans |
| RTT và retransmissions tăng | Mất gói/congestion | Network telemetry/tcpinfo từ môi trường được phép |
| Chỉ chậm trên mobile/ISP cụ thể | Radio/network quality, routing | RUM phân đoạn network type/region, test đối chứng |
| HTTP/1.1 nhiều resources bị nối đuôi | Connection limits/head-of-line tại client | Waterfall, so HTTP/2/3 cùng conditions |

**Lưu ý:** Một slow response body cũng có thể do server tạo nội dung từng chunk rất chậm, không phải bandwidth. DNS nhanh không tự chứng minh toàn mạng khỏe.

### 3.2. Những tình huống nghiêng về backend hoặc xử lý

| Quan sát | Giả thuyết hợp lý | Cách kiểm chứng |
|---|---|---|
| App span lớn, CPU gần bão hòa | CPU compute/serialization | CPU profile, CPU utilization, run queue |
| App span lớn, CPU thấp | Chờ DB/network, locks, thread pool | Traces, thread dumps, DB pool wait |
| p95 tăng mạnh khi RPS tăng | Queue/capacity saturation | Load test có kiểm soát, queue depth và concurrency |
| DB queries chậm, connection pool wait cao | Nút thắt DB/pool | DB metrics, query plan, pool metrics |
| Thỉnh thoảng spike dài | GC, lock contention, neighbor noise | JVM GC logs/metrics, profiler, system metrics |
| Cache MISS chậm, HIT nhanh | Dữ liệu/compute phía sau cache | So cache status và spans, không gộp 2 nhóm |
| JSON encode chiếm thời gian | CPU serialization hoặc payload quá lớn | Profiler, body bytes, encode/decode duration |
| Nhiều lần gọi downstream nối tiếp | Chờ external services | Distributed tracing, dependency timings |

**CPU utilization thấp không đồng nghĩa server không có bottleneck.** Một thread có thể đợi DB connection/lock, hoặc một lõi CPU bị bão hòa trong khi toàn máy còn nhiều lõi rảnh.

### 3.3. Một bảng phân biệt quan trọng

| Đầu cuối chậm | Server handler chậm | Điều có thể suy ra |
|---|---|---|
| Có | Có | Có phần chi phí nằm trong backend; cần phân rã tiếp |
| Có | Không | Xem network, proxy, queue trước handler, cache/redirect, body transfer, client |
| Không | Có | Có thể kết quả đến từ cache, request khác, clocks/trace sai hoặc đo không cùng mẫu |
| Không | Không | Hiện tại không có triệu chứng; vẫn cần xem tail latency và tải cao điểm |

Phải **liên kết đúng một request** khi so số liệu client và server. Nếu client đo request qua CDN HIT còn server span đến từ một request MISS khác, phép so sánh là vô nghĩa.

### 3.4. “Mạng” không chỉ là Internet giữa người dùng và server

Backend có thể chờ network nội bộ:

~~~text
Client -> API gateway -> Order service -> DB
                               |
                               +--> Payment service
                               |
                               +--> Inventory service
~~~

Trường hợp TTFB cao do payment service chờ 1.5 giây không nhất thiết là **network của người dùng**. Phải phân biệt:

- **Client-to-edge network**.
- **Edge-to-origin network**.
- **Service-to-service network**.
- **Database/third-party I/O latency**.
- **Application computation/queueing**.

Distributed tracing giúp đặt thời gian chờ ở đúng đoạn, nhưng vẫn cần metrics hạ tầng để biết **mạng chậm hay downstream tự xử lý chậm**.

### 3.5. Bottleneck có thể đổi theo workload

Ở **10 RPS**, hệ thống chậm vì RTT giữa hai vùng. Ở **300 RPS**, CPU serialization có thể bão hòa; ở **600 RPS**, DB connection pool có thể thành giới hạn. Một “nút thắt chính” ở một thời điểm không phải chân lý bất biến.

### 3.6. Câu hỏi chẩn đoán ban đầu

Khi nhận phản ánh “API chậm”, hãy hỏi theo thứ tự:

1. Chậm với **tất cả requests** hay chỉ p95/p99?
2. **Cold connection** hay **reused connection**?
3. Chậm trước **TTFB** hay sau **TTFB**?
4. **Server spans** cho cùng request có dài không?
5. Đang **CPU-bound, I/O-bound, queue-bound** hay chưa đủ bằng chứng?
6. Có **redirect, cache HIT/MISS, 304, compression** thay đổi workload không?
7. Có **TLS/DNS/packet loss** khác thường theo vùng/client không?
8. Khi thay một yếu tố được kiểm soát, kết quả có chuyển theo giả thuyết không?

## 4. Đo đại lượng đúng: latency, throughput, error và concurrency

Một ứng dụng không chỉ có “response time”. Chỉ số nên gắn với trải nghiệm và khả năng phục vụ.

### 4.1. Latency

**Latency** là thời gian hoàn thành một tác vụ theo ranh giới cụ thể. Các ví dụ:

- **HTTP response latency**: từ khi client bắt đầu tác vụ đến lúc nhận response body theo cách đo.
- **TTFB**: đến byte đầu response.
- **Handler latency**: từ khi handler bắt đầu đến khi kết thúc phần xử lý được instrument.
- **User-perceived latency**: từ thao tác người dùng đến khi UI hiển thị kết quả hữu ích.

Không dùng các tên này thay thế cho nhau mà không nói rõ scope.

### 4.2. Percentile: p50, p95, p99

Một hệ thống có 100 request hoàn tất với độ trễ phân bố khác nhau:

~~~text
50 request: ~100 ms
45 request: ~200 ms
 4 request: ~1.000 ms
 1 request : ~5.000 ms
~~~

Trung bình có thể trông chấp nhận được trong khi **request chậm nhất và tail latency** gây trải nghiệm rất xấu.

- **p50**: khoảng 50% requests có latency không lớn hơn ngưỡng này.
- **p95**: khoảng 95% requests không lớn hơn ngưỡng p95.
- **p99**: khoảng 99% requests không lớn hơn ngưỡng p99.

Quy tắc tính percentile (nearest-rank, interpolation, histogram approximation) khác theo công cụ. Khi so kết quả, dùng **cùng cách tính và cùng tập mẫu**.

### 4.3. RPS / throughput

**Request rate (RPS)** là số request xử lý trong một giây. **Throughput** có thể nói đến:

- Requests/s.
- Responses/s hoàn tất.
- Bytes/s truyền qua mạng.
- Transactions/s nghiệp vụ hoàn thành.

Không suy 100 RPS đồng nghĩa 100 giao dịch thành công/s, vì có thể có **4xx/5xx, retries, redirects, cache và background processing**.

### 4.4. Error rate là rào chắn cho benchmark

Một phiên test đo **p95=80 ms** nhưng tỷ lệ **503=30%** không thể được xem là “tối ưu thành công” nếu các failed requests kết thúc nhanh. Phải công bố cả:

~~~text
Request rate
Success rate
4xx/5xx rate
Timeouts / connection errors
Latency của successful requests
Latency của failed requests
Resource utilization
~~~

### 4.5. Concurrency và Little's Law

Trong hệ ổn định, giả thiết phù hợp, **Little's Law**:

\[
L = \lambda W
\]

trong đó:

- \(L\): số công việc trung bình trong hệ thống.
- \(\lambda\): tốc độ đến/hoàn thành trung bình (trên trạng thái ổn định).
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ **100 requests/s** và mỗi request ở trong hệ thống trung bình **0,2 s** thì số request đồng thời trung bình trong scope đó xấp xỉ:

\[
L = 100 \times 0.2 = 20
\]

**Cảnh báo:** Đây là mô hình thống kê cho một hệ ổn định và ranh giới đo nhất quán; không phải công thức dự báo chính xác p99 hay khả năng chịu tải khi hàng đợi tăng vô hạn.

### 4.6. Saturation và queueing

Giả sử worker pool có thể hoàn thành tối đa xấp xỉ **120 requests/s** với workload hiện tại. Khi gửi **110 RPS**, queue có thể còn kiểm soát được; khi liên tục gửi **150 RPS**, request đến nhanh hơn tốc độ phục vụ và queue tăng, gây timeout và tail latency.

~~~text
Arrival rate (RPS)
     |
     v
 [ waiting queue ] ---> [ worker pool ] ---> responses
           ^                   |
           |                   |
       queue grows        service capacity
       if arrival >       is finite
       completion
~~~

Không nên “sửa p99” bằng cách tăng timeout vô hạn. Cần điều chỉnh capacity, concurrency, backpressure, queueing hoặc công việc mỗi request, dựa trên metrics.

### 4.7. SLO và error budget

Một mục tiêu minh họa:

~~~text
99% GET /products thành công trong < 300 ms
trên một cửa sổ đo xác định,
không tính các requests chủ động bị hủy theo contract.
~~~

Để không tạo SLO đánh lừa, phải nói rõ:

- Mốc bắt đầu/kết thúc latency.
- Phạm vi endpoints/methods/regions/tenants.
- Cách tính failed requests/timeouts.
- Có bao gồm redirects và connection setup không.
- Nguồn metrics: RUM/client, gateway hoặc server.

**Không tự đặt mục tiêu p95 “càng thấp càng tốt” mà bỏ qua lỗi, chi phí và workload.**

## 5. curl --write-out: đo DNS, connect, TLS, TTFB và total

**curl** là công cụ tốt để bắt đầu vì nó giúp phân biệt response HTTP với những mốc thời gian ở client.

Chỉ dùng các URL của môi trường **bạn sở hữu hoặc được phép kiểm thử**. Các hostname **example.com** trong bài là minh họa, không phải cam kết endpoints đang hoạt động.

### 5.1. Lệnh cơ bản

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}\nconnect=%{time_connect}\ntls=%{time_appconnect}\npretransfer=%{time_pretransfer}\nttfb=%{time_starttransfer}\ntotal=%{time_total}\nbytes=%{size_download}\nspeed=%{speed_download}\ncode=%{response_code}\nurl=%{url_effective}\n' \
  'https://api.example.com/reports'
~~~

Các con số thời gian curl báo thường ở **giây** (với phần thập phân); throughput ở **bytes/s** theo cách công cụ đo.

Trong Bash, **-o /dev/null** bỏ body trên màn hình nhưng vẫn **tải/nhận response** để đo transfer. Trên Windows dùng **curl.exe** và **-o NUL** khi thích hợp.

### 5.2. Các trường thời gian curl là mốc tích lũy

| Biến curl | Khái niệm chính | Cách đọc |
|---|---|---|
| **time_namelookup** | Đến lúc phân giải tên xong | Không phải riêng thời gian DNS server xử lý |
| **time_connect** | Đến lúc TCP connection thiết lập xong | Mốc tích lũy từ đầu transfer, nếu có kết nối mới |
| **time_appconnect** | Đến khi TLS/SSL handshake hoàn tất | Mốc tích lũy với HTTPS; không nhất thiết có trong mọi tình huống |
| **time_pretransfer** | Đến lúc sẵn sàng bắt đầu transfer | Tích lũy, bao gồm các bước protocol setup thích hợp |
| **time_starttransfer** | Đến byte đầu response | **TTFB** từ góc nhìn curl |
| **time_total** | Đến cuối transfer | Tổng theo ranh giới curl |
| **size_download** | Số bytes tải theo curl | Không phải kích thước DOM/render cuối |
| **speed_download** | Tốc độ tải trung bình theo curl | Có thể bị ảnh hưởng bởi server streaming, không chỉ mạng |
| **response_code** | HTTP status cuối được nhận | Không đủ kết luận thành công nếu curl exit code khác 0 |
| **url_effective** | URI hiệu lực ở điểm kết thúc | Có thể khác URL đầu khi follow redirect |

**Quan trọng:** Không cộng trực tiếp **time_namelookup + time_connect + time_appconnect + time_starttransfer**. Các biến này chủ yếu là **mốc thời gian tích lũy**, nên phép cộng sẽ đếm trùng.

### 5.3. Ví dụ đọc mốc tích lũy

Giả sử một request cold connection có kết quả minh họa:

~~~text
time_namelookup    = 0.030 s
time_connect       = 0.120 s
time_appconnect    = 0.250 s
time_pretransfer   = 0.260 s
time_starttransfer = 0.420 s
time_total         = 1.920 s
~~~

Trong tình huống tuần tự đơn giản này có thể lấy chênh lệch xấp xỉ:

| Phần | Tính minh họa | Kết quả |
|---|---|---|
| DNS | 0.030 | 30 ms |
| TCP sau DNS | 0.120 − 0.030 | 90 ms |
| TLS sau TCP | 0.250 − 0.120 | 130 ms |
| Setup sau TLS | 0.260 − 0.250 | 10 ms |
| Từ pretransfer đến byte đầu | 0.420 − 0.260 | 160 ms |
| Từ byte đầu đến transfer xong | 1.920 − 0.420 | 1.500 ms |

**Chênh lệch không phải CPU time hay server processing time thuần túy.** Đoạn 160 ms có thể gồm gửi request, network RTT, proxy/queue/backend. Đoạn 1.500 ms có thể gồm server streaming và network/client receive. Với connection reuse, proxy, redirect, HTTP/2/3 hoặc các sự kiện chồng lấn, bảng xấp xỉ cần được diễn giải lại.

### 5.4. Phân biệt connect time và TTFB

**time_connect** và **time_starttransfer** không đo cùng một việc:

- Connect chậm thường gợi ý vấn đề network establishment hoặc proxy connection.
- TTFB chậm có thể là kết nối hoặc **chờ server**.
- Total chậm so với TTFB thường yêu cầu xem **body transfer**.

Nếu TTFB ≈ total, phần chuyển body sau byte đầu nhỏ. Nhưng đó **không chứng minh CPU chậm**, vì body nhỏ và kết nối chậm cũng có thể tạo kết quả tương tự.

### 5.5. Đo một URL nhiều lần

~~~bash
for i in 1 2 3 4 5; do
  curl -sS -o /dev/null \
    -w 'total=%{time_total} ttfb=%{time_starttransfer} bytes=%{size_download} status=%{response_code}\n' \
    'https://api.example.com/reports'
done
~~~

Mỗi lần gọi **một process curl** thường là **một quá trình kết nối riêng**, không đại diện cho keep-alive reuse trong một client lâu sống. Vì vậy cần ghi rõ đây là **cold-ish connection experiment**, có thể vẫn có DNS/TLS session caches ở tầng khác.

Nếu muốn kiểm tra reuse, hãy dùng **cùng một client/process** thực hiện nhiều requests tuần tự và đo **num_connects** hoặc connection trace, không chỉ lặp shell process.

### 5.6. Xem redirect chain

~~~bash
curl -L -v \
  --max-redirs 5 \
  --max-time 15 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} total=%{time_total} last_url=%{url_effective}\n' \
  'https://api.example.com/old'
~~~

**-L** bật follow theo chính sách curl. **time_total** khi theo redirects phản ánh tác vụ lớn hơn một request cuối. Nếu muốn phân tích từng hop, xem verbose trace hoặc **tắt -L** để đo từng URL riêng trong môi trường kiểm soát.

### 5.7. Giữ status và errors trong báo cáo

~~~bash
curl -sS -o /dev/null \
  -w 'code=%{response_code} total=%{time_total}\n' \
  'https://api.example.com/reports'
~~~

Mặc định curl có thể trả exit code 0 với nhiều HTTP 4xx/5xx vì transfer đã hoàn tất về mặt giao thức. Nếu muốn coi HTTP error status là lỗi của lệnh, có thể dùng **--fail** hoặc **--fail-with-body** tùy nhu cầu và phiên bản curl.

**Không loại các requests thất bại khỏi thống kê mà không công bố cách lọc.** Timeout/retry/error rate là tín hiệu hệ thống bão hòa hoặc mạng bất ổn.

### 5.8. Nén và kích thước response

~~~bash
curl --compressed -sS -o /dev/null \
  -w 'status=%{response_code} bytes=%{size_download} total=%{time_total}\n' \
  'https://api.example.com/large-json'
~~~

**--compressed** yêu cầu loại nén curl hỗ trợ và giải nén response phù hợp; cần hiểu **size_download** đo bytes trên transfer theo curl, khác kích thước representation sau decode và memory object sau JSON parse.

Khi so hai lần đo, giữ cố định **Accept-Encoding**, response body và cache state. Không so một response nén với một response không nén rồi kết luận server code nhanh hơn.

### 5.9. Những điều curl không tự cho biết

Một lệnh curl từ laptop không trực tiếp cho bạn:

- CPU time của handler.
- Thời gian đợi database connection.
- SQL query plan.
- Số worker threads đang chờ.
- Tỷ lệ cache HIT tại gateway nếu không có metadata.
- User interface render time trong browser.
- Độ trễ từ tất cả người dùng/ISP.

Vì vậy, curl là **một nguồn quan sát đầu-cuối**, không phải profiler backend.

## 6. Browser DevTools: waterfall của nhiều requests

Một trang web thường tải **HTML, CSS, JavaScript, fonts, images, API requests** và còn xử lý/render ở client. Waterfall DevTools giúp nhìn **thời điểm và phụ thuộc giữa resources**, điều mà một curl GET đơn không thể tái hiện.

### 6.1. Các pha thường thấy

~~~text
Resource A: |Queue|DNS|Connect|TLS|Request| Waiting TTFB |Download|
Resource B:           |Queue| Request |Waiting|Download|
Resource C:                          |Queue| Request |Waiting|DL|
Timeline:  ------------------------------------------------------->
~~~

Các nhãn thực tế tùy browser và HTTP version:

- **Queueing/Stalled/Blocked**: có thể là scheduling hoặc chờ resources/connection.
- **DNS Lookup**.
- **Initial connection / TCP**.
- **SSL/TLS**.
- **Request sent**.
- **Waiting (TTFB)**.
- **Content Download**.

Không nhất thiết mọi request đều có đầy đủ các pha: kết nối có thể **reuse**, DNS có cache, HTTP/2 multiplexing chia sẻ connection, service worker/CDN cache có thể ảnh hưởng.

### 6.2. Một waterfall không đồng nghĩa backend chain

Nhiều resources có thể được tải **song song**, còn JavaScript có thể tự tạo request sau khi HTML/CSS đã xong. Một request API xuất hiện muộn không chắc là do network chậm; có thể bị **client scheduling, render hoặc dependency graph**.

Ví dụ:

~~~text
DOMContentLoaded at 700 ms
JavaScript computes 600 ms
Then fetch /recommendations starts at 1.3 s
API transfer only 80 ms
~~~

Với trường hợp này, tối ưu API từ 80 ms xuống 60 ms không giải quyết phần chờ JavaScript 600 ms.

### 6.3. Performance API và Resource Timing

Browser hỗ trợ các API timing như:

~~~javascript
const entries = performance.getEntriesByType("resource");
for (const entry of entries) {
  if (entry.name.includes("/api/")) {
    console.log({
      name: entry.name,
      durationMs: entry.duration,
      dnsMs: entry.domainLookupEnd - entry.domainLookupStart,
      connectMs: entry.connectEnd - entry.connectStart,
      responseMs: entry.responseEnd - entry.responseStart,
      transferSize: entry.transferSize,
      encodedBodySize: entry.encodedBodySize,
      decodedBodySize: entry.decodedBodySize
    });
  }
}
~~~

**Không phải mọi timing field đều luôn có giá trị hữu ích**, nhất là response cross-origin, cached resources hoặc transports đặc thù. Các timestamps là tương đối với origin thời gian của performance timeline.

### 6.4. Timing-Allow-Origin cho cross-origin đo lường

Với cross-origin resources, browser có thể hạn chế chi tiết Resource Timing nếu server không cho phép qua **Timing-Allow-Origin**.

Ví dụ do server được phép đo kiểm:

~~~http
Timing-Allow-Origin: https://app.example.com
~~~

Đây **không phải** header thay thế **Access-Control-Allow-Origin**. Timing-Allow-Origin kiểm soát việc lộ một số timing details; CORS kiểm soát quyền truy cập response của JavaScript trong trường hợp tương ứng.

Không mở rộng Timing-Allow-Origin hoặc Server-Timing cho toàn bộ origins mà chưa xem rủi ro lộ thông tin nội bộ.

### 6.5. Cache và Service Worker

Một resource tải từ **memory cache** có thể có network timings bằng 0 hoặc không giống request mạng. Service worker có thể trả response từ cache hoặc tự fetch.

Khi chẩn đoán, tách các nhóm:

~~~text
Network transfer
Browser memory/disk cache
Service Worker response
CDN HIT
Origin MISS
~~~

Đừng gộp chúng thành một phân phối mà rồi suy backend xử lý trung bình bao nhiêu.

### 6.6. Nút thắt frontend không nằm trong HTTP transfer

Sau khi nhận JSON, browser còn có thể:

- Parse JSON và xử lý dữ liệu.
- Thực hiện React/Vue rendering, layout, paint.
- Chạy JavaScript main-thread tasks.
- Giải mã hình ảnh.
- Đợi user interaction/callback.

Nếu **Network duration 120 ms** nhưng UI cập nhật sau **1.2 s**, cần dùng **Performance panel / client metrics** bên cạnh Network panel.

### 6.7. RUM so với synthetic testing

**Real User Monitoring (RUM)** phản ánh những điều kiện mạng và thiết bị người dùng thật, còn **synthetic testing** chủ động chạy các luồng được thiết kế trước với môi trường kiểm soát.

| Phương pháp | Ưu điểm | Cảnh báo |
|---|---|---|
| **RUM** | Thấy phân bố thực tế theo địa lý/device/network | Sampling, privacy, bias về phiên dùng ứng dụng |
| **Synthetic** | Lặp lại cùng bước, dễ so trước/sau | Không đại diện mọi ISP/device/cache state |
| **Lab local** | Dễ cô lập server logic | Độ trễ mạng cực thấp, không dự báo WAN |
| **Load test** | Xem saturation, queue, p95 theo throughput | Có thể gây tải; cần môi trường/quyền kiểm thử |

Khi đủ nguồn, so **RUM → synthetic → server metrics/traces** để tìm nguyên nhân, không chỉ chọn một nguồn thuận tiện.

## 7. Đo phía server: Server-Timing, metrics và distributed tracing

Tại client, TTFB có thể bao gồm network, proxy và backend. Muốn biết **server đã làm gì**, cần instrumentation bên trong service hoặc các hệ thống upstream.

### 7.1. Server-Timing: thông tin bổ sung, không phải đồng hồ tuyệt đối

Một response có thể chứa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Server-Timing: app;dur=84.2, db;dur=57.9, cache;desc="MISS"
Content-Length: 1024
~~~

**Server-Timing** là HTTP response header mà server dùng để công bố metrics/timing cho client tools hỗ trợ, theo Server Timing specification.

Trong ví dụ:

- **app;dur=84.2**: ứng dụng công bố một duration 84,2 ms.
- **db;dur=57.9**: duration khác do ứng dụng chọn đo.
- **cache;desc="MISS"**: mô tả một cache outcome.

**Không cộng 84,2 + 57,9 = 142,1 ms** nếu db time là **một phần nằm trong app time**. Cũng không mặc định app duration = CPU time.

### 7.2. Định nghĩa scope cho từng metric

Server nên tài liệu hóa:

~~~text
app.duration:
  start = handler entry
  end   = body object constructed

db.duration:
  start = before query API call
  end   = after query returns

gateway.duration:
  start = gateway receives client request
  end   = gateway writes response headers
~~~

Nếu ghi nhãn **serverTime** nhưng không biết mốc bắt đầu/kết thúc, không thể so với client TTFB một cách chính xác.

### 7.3. Spring MVC minh họa đo phần tạo body

Ví dụ dùng **Spring Boot 3 / Spring MVC**, với scope rất hẹp: chỉ đo thời gian trong handler đến khi tạo xong String response.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Locale;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TimingDemoController {

    @GetMapping("/demo/report")
    public ResponseEntity<String> report() throws InterruptedException {
        long start = System.nanoTime();

        // Giả lập chờ một dependency; KHÔNG phải CPU computation.
        Thread.sleep(80);
        String body = "{\"status\":\"ok\",\"items\":[1,2,3]}";

        double handlerMs =
            (System.nanoTime() - start) / 1_000_000.0;

        return ResponseEntity.ok()
            .contentType(MediaType.APPLICATION_JSON)
            .header(
                "Server-Timing",
                String.format(Locale.ROOT, "app;dur=%.1f", handlerMs)
            )
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

**Điểm học thuật quan trọng:** Con số **app;dur=...** trên chỉ đo **Thread.sleep + tạo String + phần mã trong handler được đặt giữa hai mốc**. Nó **không đo** thời gian chờ trong servlet container trước khi vào handler, HTTP response serialization/writing, TLS, network hay browser rendering.

Đồng thời, **Thread.sleep(80)** là *chờ* khoảng 80 ms, **không tiêu thụ 80 ms CPU time**.

### 7.4. Vì sao không đặt Server-Timing sau khi response đã gửi?

Một số người viết filter:

~~~text
start = now
filterChain.doFilter(request, response)
response.addHeader("Server-Timing", elapsed)
~~~

Nhưng khi **response đã committed** trong quá trình doFilter, việc thêm header sau có thể **không đến được client**. Cần instrumentation thích hợp để tính thời gian trước khi headers được gửi, hoặc dùng trailers khi protocol/stack hỗ trợ và client hiểu (không mặc định).

Đối với tổng thời gian server tới cuối response streaming, nên ghi **metrics/log/traces** riêng, không gượng ép một Server-Timing header đã gửi trước body.

### 7.5. Cần thêm backend metrics nào?

| Nhóm | Những metric hữu ích |
|---|---|
| HTTP server | Request rate, active requests, duration histogram, status count |
| Thread pool | Active, queued, rejected, wait time |
| CPU | CPU usage, CPU time, run queue, CPU throttling |
| JVM | GC pause, heap use, allocations, safepoints |
| Database pool | Active/idle, pending, acquire wait, timeouts |
| Database | Query latency, slow queries, locks, connection count |
| Cache | Hit ratio, miss latency, eviction, refresh cost |
| Dependencies | Client outbound duration, error rate, retries |
| Network | Retransmissions, RTT, socket errors, throughput |
| Proxy/gateway | Upstream connect time, response time, queue, cache status |

Chỉ dùng metrics mà stack của bạn thực sự cung cấp; tên cụ thể (ví dụ Micrometer, HikariCP, NGINX variables) phụ thuộc phiên bản và cấu hình.

### 7.6. HTTP request duration ở server khác client duration

Một application metric có thể bắt đầu khi **server framework nhận request**, kết thúc khi handler hoàn thành. Nếu request đã chờ ở gateway 400 ms, metric app có thể chỉ báo 50 ms.

~~~text
Client total: 500 ms
Gateway queue: 400 ms
App handler: 50 ms
Network and other: ~50 ms
~~~

Các số trên là ví dụ giả định, không phải phép đo có thể suy trực tiếp bằng cách trừ hai timestamp của hai máy khác clock.

### 7.7. Distributed tracing và context propagation

Trong một request xuyên nhiều services:

~~~text
traceId=abc

Client request
   |
   +--- Gateway span: 900 ms
            |
            +--- App span: 700 ms
                     |
                     +--- DB span: 500 ms
                     |
                     +--- Cache span: 30 ms
~~~

Traces giúp thấy **span nào chiếm thời gian**, quan hệ cha-con và thời điểm xảy ra. HTTP thường truyền context bằng các headers chuẩn như **traceparent** (W3C Trace Context), nhưng việc sử dụng/phát sinh IDs phải tuân chính sách tin cậy và bảo mật.

**Không cộng các spans cha-con** để lấy tổng: DB span thường nằm **bên trong** App span, App span nằm trong Gateway span.

### 7.8. Spans không luôn nói rõ tại sao chậm

Một span **db.query 500 ms** có thể do:

- DB chờ lock.
- Query scan dữ liệu lớn.
- DB connection pool wait bị gộp vào span.
- Network giữa app và DB.
- Truy vấn đang thực thi nhưng I/O disk nghẽn.

Sau khi tracing tìm đúng dependency, cần kết hợp **database metrics, query plan, locks, pool stats và network telemetry** để biết nguyên nhân.

### 7.9. Correlation ID và trace ID

Nên liên kết:

~~~text
Client:
  request_id=abc
  total_ms=820

Gateway:
  request_id=abc
  upstream_ms=660

Application:
  request_id=abc
  handler_ms=610

Dependency:
  trace_id=...
  db_ms=550
~~~

**Các IDs giúp gắn đúng request**, nhưng đừng coi giá trị header do client cung cấp là hoàn toàn đáng tin hoặc log nguyên token nhạy cảm. Nên tạo/chuẩn hóa request IDs theo policy.

### 7.10. Wall-clock versus monotonic time

Để đo duration **trong một process Java**:

~~~java
long start = System.nanoTime();
// do work
long durationNs = System.nanoTime() - start;
double durationMs = durationNs / 1_000_000.0;
~~~

Dùng **monotonic elapsed time** thay vì lấy chênh lệch **System.currentTimeMillis()** cho microbenchmark/duration, vì wall clocks có thể được điều chỉnh.

Để so timestamps **giữa nhiều máy**, cần đồng bộ clock và hiểu các sai số. Distributed tracing có thể dùng timestamp hiệu chỉnh/quan hệ span; không nên lấy hai wall-clock timestamps bất kỳ rồi coi chênh lệch là network RTT chính xác.

### 7.11. Rủi ro lộ thông tin từ timing

Server-Timing hoặc logs có thể vô tình tiết lộ cache state, tên database, cấu trúc hệ thống, tenant identifiers hoặc thời gian xử lý của hoạt động nhạy cảm.

Không đưa raw SQL, token, customer IDs hoặc internal topology tùy tiện vào header client-visible. Kiểm soát **CORS/Timing-Allow-Origin, access policy, sampling** và cardinality của metrics.

## 8. Chẩn đoán mạng: RTT, bandwidth, loss và connection reuse

Một request HTTP có thể chậm vì việc **thiết lập kết nối**, **độ trễ đường truyền** hoặc **khả năng vận chuyển byte**. Ba vấn đề này cần những phép đo khác nhau.

### 8.1. RTT: thời gian khứ hồi

**RTT (round-trip time)** là thời gian một tín hiệu đi từ điểm A tới điểm B và phản hồi quay lại theo một mô hình đo thích hợp. Khoảng cách địa lý, routing, congestion, radio scheduling và processing của thiết bị mạng đều có thể ảnh hưởng.

Ví dụ giả định:

~~~text
Client trong cùng vùng với server: RTT ~10 ms
Client ở lục địa khác:            RTT ~180 ms
~~~

Các giá trị **chỉ là minh họa**, không đại diện hạ tầng thực tế. Với nhiều chuyến khứ hồi bắt buộc, độ trễ tăng dù backend code giống nhau.

### 8.2. Cold connection và reused connection

~~~text
Cold HTTPS connection:
  DNS (nếu chưa cache)
  TCP hoặc QUIC establishment
  TLS authentication/negotiation
  HTTP request

Reused HTTPS connection:
  HTTP request trên connection đã có
  không lặp đủ DNS/TCP/TLS setup
~~~

Nếu request đầu chậm hơn request thứ hai rất nhiều, **đừng vội kết luận JIT hoặc cache server**; có thể là connection establishment. Cần đo **cùng client process** và quan sát connection reuse.

### 8.3. TLS handshake và certificate validation

TLS thiết lập bảo mật và xác minh peer. Handshake có thể bị ảnh hưởng bởi:

- RTT và transport.
- TLS version/negotiation.
- Connection/session resumption.
- Certificate chain và trust checks.
- Proxy/middlebox và network loss.

Không nên “tối ưu TLS” bằng cách **bỏ certificate validation**. Việc đó gây mất bảo mật, không phải cải thiện hiệu năng hợp lệ.

### 8.4. Bandwidth và giới hạn truyền dữ liệu

Một response **10 MiB** qua một liên kết thực tế chỉ tải được **5 MiB/s** cần tối thiểu khoảng **2 giây truyền bytes**, chưa kể setup, server generation, congestion và overhead:

\[
T_{\mathrm{data,ideal}}\approx\frac{\mathrm{payload\ size}}{\mathrm{effective\ throughput}}
\]

Điều này giúp kiểm tra xem tốc độ tải body có phù hợp với giới hạn truyền dữ liệu không. Nhưng **effective throughput** của một HTTP transfer không nhất thiết bằng tốc độ danh nghĩa Wi-Fi/4G hay link NIC.

### 8.5. Mất gói và retransmission

Packet loss, congestion, retransmission hoặc radio handoff có thể làm tăng latency, nhất là các transfers dài hoặc kết nối phải phục hồi. Để xác định, dùng network telemetry phù hợp như TCP retransmission counters, connection RTT hoặc công cụ tracing tại môi trường được phép.

**Một lệnh ping có RTT thấp không chứng minh HTTP nhanh**, vì ping có thể đi qua path/policy khác, chưa có TLS, chưa chạm gateway/backend và thường không tải body lớn.

### 8.6. Bandwidth-delay product (BDP)

Một khái niệm mạng hữu ích:

\[
BDP=\mathrm{bandwidth}\times RTT
\]

Ví dụ đường truyền có bandwidth lý tưởng **100 Mbit/s**, RTT **0,1 s**, thì:

\[
BDP=100\,\mathrm{Mbit/s}\times0.1\,\mathrm{s}
=10\,\mathrm{Mbit}\approx1.25\,\mathrm{MB}
\]

Đó là lượng dữ liệu xấp xỉ cần “đang bay trên đường” để tận dụng đầy đủ bandwidth trong điều kiện lý tưởng. TCP congestion/window control, application writes và receiver limits có thể làm throughput thấp hơn.

**BDP không phải giá trị phải đặt trực tiếp thành một buffer size duy nhất** mà không xét transport/client/server.

### 8.7. Một response nhỏ có thể vẫn bị RTT chi phối

Ngay cả **200 bytes** body, request có thể mất hàng trăm ms nếu:

- DNS chưa cache.
- Phải thiết lập TCP và TLS.
- Client/server cách xa.
- Có redirect nhiều hops.
- Authentication cần thêm round trips.

Với trường hợp này, nén 200 bytes hầu như không giúp. Cần xem **connection reuse, giảm redirect/auth round trips, CDN/edge, protocol** tùy bằng chứng.

### 8.8. Giảm payload có cải thiện tất cả không?

Nếu response bị giới hạn bởi **server CPU tạo JSON**, giảm số fields có thể giảm cả CPU time và bytes. Nếu mạng là nút thắt, nén/pagination/caching có thể giúp.

Nhưng compression cũng tiêu thụ CPU:

~~~text
Trước nén:
  8 MB body; 0 ms compression CPU; transfer chậm

Sau nén:
  1 MB body; 40 ms compression CPU; transfer nhanh hơn
~~~

Phải đo **tổng lợi ích**, không chỉ bytes giảm. Với response vốn rất nhỏ, compression overhead thậm chí có thể tăng latency.

### 8.9. HTTP/1.1, HTTP/2 và HTTP/3

| Phiên bản | Điểm liên quan hiệu năng | Cảnh báo |
|---|---|---|
| **HTTP/1.1** | Keep-alive, nhiều connections, request/response tuần tự theo connection theo cách phổ biến | Browser concurrency/connection pool có thể giới hạn |
| **HTTP/2** | Multiplexing nhiều streams trên một connection, header compression | Packet loss trên TCP vẫn có thể ảnh hưởng nhiều streams |
| **HTTP/3** | HTTP semantics trên QUIC, stream-level transport khác HTTP/2/TCP | Không bảo đảm nhanh hơn ở mọi mạng/workload |

Chuyển HTTP/1.1 → HTTP/2/3 có thể giúp khi waterfall cho thấy nhiều resources cạnh tranh connections/RTT; nhưng nếu **DB query p99=2 giây**, đổi protocol không giải quyết nguyên nhân chính.

### 8.10. Proxy và service mesh cũng là network hops

Một service mesh sidecar hoặc gateway có thể thêm:

- Chặng connection riêng.
- Queueing hoặc circuit breaker.
- TLS/mTLS handshake.
- Retry logic.
- Compression/transform.
- Logging/authentication checks.

Một phép đo chỉ ở app handler bỏ qua chi phí đó. Cần đồng thời metrics ở proxy và client.

## 9. Chẩn đoán xử lý: CPU, I/O, pool wait, locks và GC

Khi xác định thời gian **phía server** là thành phần lớn, bước tiếp theo là tìm **server đang tiêu thụ CPU, chờ tài nguyên hay xếp hàng**.

### 9.1. CPU-bound

Các ví dụ CPU-bound:

- Chuyển đổi dữ liệu phức tạp.
- Encode/decode JSON payload lớn.
- Mã hóa/nén/giải nén.
- Tính checksum/hash.
- Kết xuất report hoặc xử lý hình ảnh.

Chỉ dấu: CPU profile có nhiều samples ở code liên quan, CPU utilization/run queue tăng theo RPS, thời gian handler tăng khi CPU tranh chấp.

**Không tự dùng Task Manager “CPU chỉ 20%” để phủ định CPU-bound**: một core có thể bão hòa trên máy nhiều core, hoặc container bị CPU quota/throttling.

### 9.2. I/O-bound

Các ví dụ:

~~~text
Handler total: 800 ms
  DB query:    650 ms
  Remote API:  100 ms
  App code:     50 ms
~~~

Ở đây tăng CPU cores có thể không cải thiện nhiều nếu phần chờ DB/remote service không giảm. Cần kiểm tra **query plans, indexes, dependency latency, connection pool, network nội bộ**.

Lưu ý: Các spans có thể **chồng lấn**, ví dụ DB và remote API gọi song song; không được cộng bừa nếu timings không tuần tự.

### 9.3. Queue-bound

Một request có thể đợi trước khi handler bắt đầu:

~~~text
Gateway receives request
       |
       v
Load balancer upstream queue 300 ms
       |
       v
App worker available
       |
       v
Handler 70 ms
~~~

Server handler metric có thể chỉ báo **70 ms**; client/gateway thấy hơn **370 ms**. Nếu chỉ profile handler, bạn sẽ không nhìn thấy 300 ms queue.

Nguồn queue:

- API gateway/ingress worker/connection pool.
- Servlet container request queue.
- Executor/thread pool.
- DB pool acquire queue.
- External worker/message queue.

### 9.4. Thread pool: không phải tăng càng nhiều càng tốt

Tăng worker threads có thể giảm queue khi tải I/O-bound và còn tài nguyên. Nhưng quá nhiều threads có thể:

- Tăng context switching.
- Tăng memory/stack overhead.
- Tạo nhiều requests đồng thời đến DB đang bão hòa.
- Làm tail latency và timeouts tệ hơn.

Hãy đo **active/queued/rejected** và downstream capacity. Có thể dùng backpressure, bulkheads hoặc giới hạn concurrency phù hợp thay vì tăng thread pool vô hạn.

### 9.5. Database connection pool

Giả sử:

~~~text
App HTTP request: 700 ms
  - Wait to acquire DB connection: 500 ms
  - SQL query execution:           40 ms
  - Other app logic:              160 ms
~~~

Nếu chỉ xem SQL query plan thấy 40 ms, bạn có thể bỏ lỡ **500 ms pool wait**. Cần theo dõi acquire duration/pending connections và số requests đồng thời giữ connection.

### 9.6. Lock contention

Nhiều requests cùng tranh một lock:

~~~java
// Minh họa một critical section có thể serialize requests.
synchronized (sharedLock) {
    updateSharedState();
}
~~~

Nếu critical section lâu, requests chờ dù CPU tổng máy thấp. Thread dumps/profiler có thể cho thấy blocked threads và lock owner.

**Không thay synchronized bừa** nếu cần bảo toàn tính nhất quán; tối ưu phải giữ correctness.

### 9.7. Garbage collection và allocation

Một JVM có thể có p99 spike do GC hoặc allocation pressure. Để chứng minh, so:

- GC pause events theo thời gian.
- Allocation rate.
- Heap usage/GC frequency.
- p95/p99 request latency.
- CPU/memory pressure và container limits.

Không kết luận GC là thủ phạm chỉ vì thấy JVM process dùng nhiều RAM.

### 9.8. Cache HIT/MISS phân tách workload

~~~text
GET /products/42 cache HIT  -> handler 10 ms
GET /products/42 cache MISS -> handler 220 ms
~~~

Nếu 90% HIT và 10% MISS, p50 có thể thấp trong khi p95 tăng. Muốn biết cache có giải quyết đúng nút thắt, cần đo:

- Hit/miss ratio.
- Miss backend latency.
- Eviction/thrashing.
- Key cardinality.
- Freshness/invalidation correctness.
- Cold/warm cache behavior.

**Cache tăng tốc không được đánh đổi tính đúng của dữ liệu hoặc security**, nhất là response chứa user-specific credentials.

### 9.9. N+1 queries và downstream fan-out

Một endpoint:

~~~text
GET /orders/42
  -> SELECT order        1 query
  -> SELECT item for each of 100 items
  -> total 101 queries
~~~

có thể chậm vì nhiều round trips DB hơn là một query lớn. Trace/query counters giúp thấy pattern.

Tương tự, một request gọi **20 microservices nối tiếp** có thể chịu tổng latency lớn dù mỗi service đơn lẻ nhanh.

### 9.10. Serialization và body generation

Nếu server mất **500 ms** để tạo JSON trước khi trả byte đầu, TTFB sẽ cao dù network tốt. Nhưng nếu server stream JSON dần, TTFB có thể thấp còn transfer kéo dài.

Vì vậy cần phân biệt:

- Time to prepare representation.
- Time to first write/flush.
- Time to complete writes.
- Bytes produced.
- Compression/encoding CPU cost.

Chỉ một TTFB không đủ biết server đã hoàn tất response body hay mới gửi headers.

## 10. Thực nghiệm đối chứng: thay một biến để kiểm chứng giả thuyết

Điều quan trọng nhất sau khi đo baseline là **thử một thay đổi có chủ đích**. Chỉ sửa code rồi thấy request nhanh hơn chưa đủ để kết luận; có thể môi trường đồng thời thay đổi.

### 10.1. Thiết kế cặp đối chứng

Một thử nghiệm tốt ghi lại:

~~~text
Question:
  Có phải connection setup chiếm phần lớn latency?

Control:
  Cùng client, cùng server, cùng endpoint, cùng body.

Variable:
  Cold new connection vs reused connection.

Measurements:
  p50/p95 total, connect/TLS times, status, body size.

Prediction:
  Reuse connection giảm setup portion, không đổi app processing.

Result:
  Đánh giá bằng nhiều mẫu và mức độ ổn định.
~~~

### 10.2. Thử body nhỏ so với body lớn

Giữ cùng vùng mạng và server:

~~~text
/tiny  -> 1 KB
/large -> 4 MB
~~~

Nếu:

~~~text
TTFB tiny  = 90 ms
TTFB large = 95 ms
Total tiny = 100 ms
Total large= 1.100 ms
~~~

thì **có một phần chi phí lớn sau TTFB liên quan body**. Giả thuyết có thể là bandwidth, server streaming hoặc receive overhead.

Để phân biệt, tiếp tục kiểm tra **server write duration, bytes/s, network telemetry, cùng file tải từ vị trí gần và xa**. Chỉ hai số này **chưa chứng minh bandwidth**.

### 10.3. Thử cùng body nhưng thay vùng client

~~~text
Vùng A gần origin: RTT 15 ms, total 120 ms
Vùng B xa origin:  RTT 200 ms, total 520 ms
~~~

Nếu server handler metrics của cùng loại request tương đương, phần khác biệt có thể nằm ở mạng, TLS hoặc routing. Cần kiểm tra CDN mapping, cache và consistency của backend instance để tránh nhầm.

### 10.4. Thử cache HIT/MISS

~~~text
Case 1: CDN HIT, app không nhận request, total 25 ms
Case 2: CDN MISS, app + DB query, total 240 ms
~~~

Điều này **chứng minh cache path có tác động lớn với workload thử**, không chứng minh rằng mọi requests sau này sẽ HIT hoặc cache là giải pháp hợp lệ cho dữ liệu có tính riêng tư.

### 10.5. Thử CPU pressure

Khi nghi CPU:

- Chạy cùng workload ở mức concurrency thấp rồi tăng dần trong môi trường được phép.
- Ghi **CPU usage theo core, CPU throttling, p95/p99, RPS, queue depth**.
- Profile stack/hotspots ở thời điểm chậm.
- Nếu tối ưu serialization hoặc thuật toán, so **cùng input data** và kiểm tra output đúng.

Nếu latency tăng cùng CPU run queue và handler CPU profiles tập trung tại một function, giả thuyết CPU-bound có thêm bằng chứng.

### 10.6. Thử DB pool wait

Khi nghi chờ DB connection:

~~~text
Pool size = 10
Concurrent DB operations = 50
Acquisition queue grows
~~~

Đừng chỉ tăng pool lên 100; DB có thể không chịu được 100 queries đồng thời. Thử giảm thời gian giữ connection, tối ưu queries/transactions hoặc giới hạn concurrency trước; đo **acquire wait, DB CPU/IO/lock wait và errors**.

### 10.7. Warm-up có kiểm soát

Một Java application có thể thay đổi hiệu năng trong phút đầu:

- Class loading.
- JIT compilation.
- Cache warming.
- DB connection establishment.
- TLS session/cache state.

Nên báo cáo **cold-start results** riêng nếu đó là trải nghiệm quan trọng, và đo **steady-state** sau warm-up có thể tái lập. Không lặng lẽ loại cold starts khỏi báo cáo nếu người dùng thật vẫn thường gặp.

### 10.8. Paired runs và noise

Nếu thử trước/sau deploy cách nhau một tuần, kết quả có thể bị ảnh hưởng bởi traffic, CDN, region, bản database, payload hoặc thời tiết mạng. Tốt hơn có:

- A/B hoặc canary cùng thời điểm khi hợp lệ.
- Workload cố định.
- Thời lượng thử đủ dài.
- Cùng cách tính metrics.
- Baseline và rollback criteria rõ.

**Không dùng phép thử tải cao trên production ngoài phạm vi được phê duyệt.**

## 11. Các bẫy đo lường làm chẩn đoán sai

### 11.1. Cold và warm connection bị trộn

Một curl process mới thường chịu thêm chi phí connection. Một Java client lâu sống có connection pool lại không chịu như vậy ở mọi request.

Nếu benchmark curl từ terminal rồi suy user backend p95 cũng như thế, kết luận có thể sai.

### 11.2. Cache không đồng nhất

~~~text
Request 1: CDN MISS -> 300 ms
Request 2: CDN HIT  -> 20 ms
~~~

Mức giảm không nhất thiết do code tối ưu. Ghi **cache status**, query/body và headers phù hợp; không nghĩ thêm tham số cache-busting vô hại nếu nó thay routing hoặc backend logic.

### 11.3. Response khác nhau

Hai URLs cùng route nhưng:

~~~text
User A: 10 records, 2 KB JSON
User B: 10000 records, 8 MB JSON
~~~

Không thể so latency mà bỏ qua **payload size, số bản ghi, auth path và query complexity**.

### 11.4. Compression và content negotiation

Client gửi:

~~~http
Accept-Encoding: gzip, br
Accept: application/json
~~~

có thể nhận representation khác client không hỗ trợ nén. **Content-Encoding**, **Vary**, **Content-Type**, kích thước bytes và CPU compression cần được giữ cố định hoặc tách thành nhóm.

### 11.5. Browser extension/client-side CPU

DevTools trên máy yếu, browser extensions, background tabs hoặc main thread bận có thể làm timeline lệch. Đừng coi duration giữa click và render là hoàn toàn do HTTP.

### 11.6. Test generator là nút thắt

Máy chạy load test có thể bị CPU/network giới hạn trước server:

~~~text
Load generator CPU: 100%
Target CPU:         20%
Reported RPS:       thấp
~~~

Trong trường hợp này không thể kết luận target chỉ chịu được RPS thấp. Cần đo cả load generator utilization, network, client timeouts và số requests thực được phát.

### 11.7. Closed-loop test có thể che tail latency

Trong **closed-loop load test**, mỗi virtual user gửi request mới sau khi request trước hoàn thành. Khi server chậm, tốc độ request tự giảm.

Trong **open-loop/arrival-rate test**, hệ thống nhận requests theo lịch đến mục tiêu và có thể lộ rõ queue buildup khi bão hòa.

**Coordinated omission** xảy ra khi benchmark không ghi nhận đầy đủ thời gian chờ mà người dùng sẽ trải nghiệm vì client không phát request trong khoảng hệ thống đang chậm. Công cụ/thiết kế test cần được chọn để tránh bóp méo tail latency.

### 11.8. Ứng dụng chỉ đo successful requests

Nếu 40% requests timeout nhưng dashboard latency chỉ tính 60% thành công, biểu đồ có thể nhìn “nhanh hơn” khi service bị lỗi nhiều hơn. Cần báo cáo:

~~~text
Total attempted
Successful
4xx / 5xx
Timeout / connection failures
Latency distribution including timeout semantics
Sustained throughput
~~~

### 11.9. Mốc đo khác nhau

Một nhóm đo **từ lúc client gọi send() đến full body**, nhóm khác đo **từ lúc server vào controller đến khi trả object**. Hai duration khác scope.

Đặt tên metrics rõ ràng:

~~~text
client.fullResponseMs
client.headersReadyMs
gateway.upstreamDurationMs
app.handlerMs
db.connectionAcquireMs
db.queryMs
~~~

### 11.10. Overhead của instrumentation

Quá nhiều logging/trace sampling nặng hoặc profiler cấu hình sai có thể làm hệ thống chậm hơn. Khi profiling production, theo dõi overhead và chọn sampling/rate giới hạn; không log body/credentials.

### 11.11. Clock skew giữa servers

Không lấy timestamp wall-clock từ hai servers chưa đồng bộ rồi trừ để suy **one-way latency** chính xác. NTP/PTP và tracing tooling hỗ trợ nhưng vẫn có sai số.

Trong một process, dùng **monotonic clock** để đo duration.

### 11.12. Cải thiện trung bình nhưng làm xấu p99

Một cache hoặc batching technique có thể giảm p50 và tăng p99 vì cache stampede/lock contention. Báo cáo cả phân phối và error/resource impacts.

### 11.13. Tối ưu vi mô khi bottleneck ở nơi khác

Nếu app serialization chỉ **5 ms**, giảm xuống 2 ms không giải quyết response **2 giây** do third-party API. Quy tắc gần với Amdahl's Law: phần không được cải thiện sẽ giới hạn lợi ích tổng.

Ví dụ tổng 1.000 ms, có 50 ms CPU:

~~~text
Trước:  50 ms CPU + 950 ms phần khác = 1000 ms
Sau:    5 ms CPU + 950 ms phần khác = 955 ms
~~~

Dù CPU code nhanh gấp **10 lần**, end-to-end chỉ giảm khoảng **4,5%** trong mô hình tuần tự này.

## 12. Java lab: một HTTP server có bốn kiểu workload

Để hiểu khác biệt giữa **chờ** và **tính toán**, ta tạo một server Java dùng **JDK HttpServer**, chỉ nghe ở **127.0.0.1:8080**. Mục tiêu là minh họa, không phải xây server production.

| Endpoint | Hành vi | Giả thuyết cần quan sát |
|---|---|---|
| **/demo/fast** | Trả body nhỏ ngay | Mốc latency gần baseline local |
| **/demo/wait** | Sleep ~250 ms | Wall time cao, CPU work thấp |
| **/demo/cpu** | Tính SHA-256 nhiều lần | Có CPU work đo được |
| **/demo/bytes** | Trả ~4 MiB | Body transfer chiếm nhiều bytes |

### 12.1. Mã đầy đủ

Lưu class dưới tên **PerfProbeServer.java** trong một project thử nghiệm riêng do học viên tạo. Nội dung sau nằm **trong bài học**, không yêu cầu chỉnh sửa các file của module:

~~~java
import com.sun.net.httpserver.Headers;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.Executors;

public class PerfProbeServer {

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0
        );
        server.setExecutor(Executors.newFixedThreadPool(8));

        server.createContext("/demo/fast", exchange -> {
            long start = System.nanoTime();
            send(
                exchange, "ok\n".getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=utf-8", start
            );
        });

        server.createContext("/demo/wait", exchange -> {
            long start = System.nanoTime();
            try {
                Thread.sleep(250);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException("interrupted during demo", e);
            }
            send(
                exchange, "waited\n".getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=utf-8", start
            );
        });

        server.createContext("/demo/cpu", exchange -> {
            long start = System.nanoTime();
            byte[] current = new byte[1024];

            try {
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                for (int i = 0; i < 100_000; i++) {
                    current = digest.digest(current);
                }
            } catch (NoSuchAlgorithmException e) {
                throw new IOException("SHA-256 unavailable", e);
            }

            String checksum = java.util.HexFormat
                .of().formatHex(current);
            send(
                exchange,
                ("digest=" + checksum + "\n")
                    .getBytes(StandardCharsets.UTF_8),
                "text/plain; charset=utf-8", start
            );
        });

        server.createContext("/demo/bytes", exchange -> {
            long start = System.nanoTime();
            byte[] data = new byte[4 * 1024 * 1024];
            Arrays.fill(data, (byte) 'A');
            send(
                exchange, data, "application/octet-stream", start
            );
        });

        server.start();
        System.out.println("Demo server on http://127.0.0.1:8080");
        System.out.println("Stop with Ctrl+C");
    }

    private static void send(
        HttpExchange exchange,
        byte[] body,
        String contentType,
        long startNanos
    ) throws IOException {
        double preparationMs =
            (System.nanoTime() - startNanos) / 1_000_000.0;

        Headers headers = exchange.getResponseHeaders();
        headers.set("Content-Type", contentType);
        headers.set("Cache-Control", "no-store");
        headers.set(
            "Server-Timing",
            String.format(
                Locale.ROOT, "prep;dur=%.2f", preparationMs
            )
        );

        exchange.sendResponseHeaders(200, body.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }
}
~~~

### 12.2. Chạy trong JDK 17+

~~~bash
javac --add-modules jdk.httpserver PerfProbeServer.java
java --add-modules jdk.httpserver PerfProbeServer
~~~

Nếu port **8080** đang được dùng, hãy điều chỉnh cả Java server và commands trong bài. JDK **jdk.httpserver** là server đơn giản phục vụ ví dụ; không cung cấp mặc định TLS, authentication, production rate limiting hoặc observability toàn diện.

### 12.3. Đo cả bốn endpoints

~~~bash
for path in fast wait cpu bytes; do
  echo "TEST $path"
  curl -sS -o /dev/null \
    -w 'status=%{response_code} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download}\n' \
    "http://127.0.0.1:8080/demo/$path"
done
~~~

**Các giả thuyết cần kiểm tra:**

| Endpoint | Dự kiến quan sát | Không thể kết luận |
|---|---|---|
| **fast** | Body nhỏ, server prep thấp | Latency WAN production |
| **wait** | prep khoảng 250 ms, TTFB tăng | CPU đã chạy 250 ms |
| **cpu** | prep và CPU activity tăng theo số vòng | Thuật toán thật của production cũng vậy |
| **bytes** | size_download khoảng 4 MiB, transfer nhiều hơn | Internet bandwidth bottleneck chỉ từ localhost |

Thời gian thực tế thay đổi theo CPU, JIT, OS, tải máy, Java version và cách curl chạy. **Không khẳng định giá trị cụ thể cho mọi máy.**

### 12.4. So Header Server-Timing với curl

~~~bash
curl -i -sS -o /dev/null \
  -w 'TTFB=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:8080/demo/wait'
~~~

**Lưu ý:** Với **-o /dev/null**, headers thường không xuất hiện như ý nếu cấu hình output khác nhau; muốn xem headers đồng thời với timing có thể dùng:

~~~bash
curl -sS -D - -o /dev/null \
  -w 'TTFB=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:8080/demo/wait'
~~~

Nhìn:

~~~http
HTTP/1.1 200 OK
Server-Timing: prep;dur=250.XX
Cache-Control: no-store
~~~

Giá trị **250.XX** chỉ là ví dụ. **prep** đo *trước khi gửi response headers*, nên **không bao gồm thời gian thực sự ghi body vào socket**. Nó cũng không tính waiting queue trước khi handler chạy.

### 12.5. Test CPU khác waiting qua concurrency

Trong môi trường local test được phép, có thể gửi một nhóm requests đồng thời tới **/demo/wait** và **/demo/cpu** bằng một load generator có giới hạn, rồi xem:

- CPU utilization theo core.
- RPS và p95.
- Thread pool active/queued.
- Prep duration.

Với **/demo/wait**, các thread ngủ có thể làm đầy pool dù CPU thấp. Với **/demo/cpu**, CPU contention có thể tăng và làm p95 cao hơn khi concurrency vượt số core hiệu dụng.

Không chạy load test quá cao hoặc để mở ra ngoài Internet. Server demo cố ý chỉ bind loopback.

### 12.6. Test payload lớn trên localhost có giới hạn gì?

**/demo/bytes** gửi 4 MiB qua loopback, thường nhanh hơn nhiều so với Internet. Dùng nó để hiểu **body size và thời gian đọc body**; không dùng kết quả để ước lượng tốc độ tải của người dùng qua 4G/ISP ở quốc gia khác.

Nếu muốn nghiên cứu mạng WAN, cần test từ client thực tế hoặc synthetic probes được phép ở nhiều vùng, không công bố server demo thiếu auth ra Internet.

### 12.7. Một server chỉ đo prep chưa đủ để chẩn đoán queue

Trong code:

~~~text
HttpServer executor queue wait
        |
        v
handler begins (startNanos)
        |
        v
prep;dur calculated
        |
        v
headers/body written
~~~

Nếu executor chỉ có 8 threads và 100 requests tới cùng lúc, request có thể **chờ trước khi vào handler**. Server-Timing prep **không thấy queue wait**; curl total/TTFB vẫn tăng.

Để đo queue, cần instrumentation ở accept/dispatch/worker-pool hoặc metrics từ framework/server phù hợp.

## 13. Java HttpClient: đo thời gian nhận headers và đọc body

Một client backend dùng **java.net.http.HttpClient** có thể đo thời gian của một request bằng **System.nanoTime()**. Nhưng phải phân biệt **thời điểm nhận headers** với **thời điểm đọc hết body**.

### 13.1. Ví dụ đọc headers trước, body sau

Đoạn code dưới đây dùng **HttpResponse.BodyHandlers.ofInputStream()**, áp dụng cho demo local Java server:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public class ClientTimingProbe {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI uri = URI.create(
            "http://127.0.0.1:8080/demo/bytes"
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        long start = System.nanoTime();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream()
        );

        long headersReady = System.nanoTime();
        byte[] body;
        try (InputStream input = response.body()) {
            body = input.readAllBytes();
        }
        long bodyDone = System.nanoTime();

        double toHeadersMs =
            (headersReady - start) / 1_000_000.0;
        double bodyReadMs =
            (bodyDone - headersReady) / 1_000_000.0;
        double totalMs =
            (bodyDone - start) / 1_000_000.0;

        System.out.printf(
            Locale.ROOT,
            "status=%d headersReady=%.2f ms "
            + "bodyRead=%.2f ms total=%.2f ms bytes=%d%n",
            response.statusCode(),
            toHeadersMs, bodyReadMs, totalMs, body.length
        );
    }
}
~~~

### 13.2. headersReady không phải phép đo TTFB chuẩn tuyệt đối

Với **BodyHandlers.ofInputStream()**, Java HttpClient có thể trả về HttpResponse khi body stream sẵn sàng sau xử lý headers. **headersReadyMs** là mốc gần với *headers available at application*, không nhất thiết trùng **first-byte-on-the-wire** theo curl hoặc Browser Resource Timing.

Nó có thể bao gồm:

- Thời gian client queue/send.
- Connection establishment.
- Request travel.
- Server/proxy processing trước response.
- Response headers về client.
- Scheduling/overhead của Java library.

**bodyReadMs** đo từ lúc code nhận response object đến khi đọc hết InputStream. Nó cũng gồm client processing/copy memory và có thể bị server streaming hoặc network flow control.

### 13.3. Vì sao không dùng BodyHandlers.ofString() để phân tách hai pha?

~~~java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
~~~

Với **ofString()**, HTTP client hoàn thành body handling/decoding trước khi trả response cho caller. Lấy một timestamp sau send() chỉ cho **thời gian tổng đến body được decode**, không tách được mốc headers ready so với body.

### 13.4. Không mặc định readAllBytes() cho response Internet tùy ý

Trong demo, body cố định **4 MiB** nên đọc toàn bộ là dễ hiểu. Nhưng với file vài gigabyte hoặc URL do người dùng nhập, **readAllBytes() có thể tiêu thụ memory lớn**.

Trong ứng dụng thực, hãy streaming body, áp size limit, cancellation/timeouts và backpressure. Phép đo cũng cần phân biệt client decompression/JSON parsing khỏi transport.

### 13.5. Tái sử dụng HttpClient

Để đo connection reuse, giữ cùng instance:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

for (int i = 0; i < 20; i++) {
    // Gửi cùng endpoint qua cùng HttpClient instance.
    // Ghi số đo từng request; không chỉ giữ lần cuối.
}
~~~

**Không tạo HttpClient mới cho mỗi request trong production** nếu muốn tận dụng pooling theo thư viện. Nhưng cũng không suy rằng connection chắc chắn được reuse: server có thể đóng, idle timeout, DNS/proxy hoặc HTTP version có thể thay đổi.

### 13.6. Đặt timeout

Trong Java HttpClient:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest req = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(8))
    .GET()
    .build();
~~~

Connection timeout và request timeout không đồng nghĩa; deadline toàn **multi-request workflow, retries và redirects** cần được xử lý theo contract nếu một lần thử có thể tạo nhiều request.

### 13.7. Java client không tự cho biết server CPU

Client có thể đo request end-to-end nhưng không biết server đang **sleep, tính toán, chờ DB connection hay chờ lock**. Muốn biết cần:

~~~text
client total + headersReady
           +
server Server-Timing
           +
thread/CPU/pool/database metrics
           +
distributed tracing
~~~

### 13.8. Không so nanoseconds từ hai JVM khác nhau

**System.nanoTime()** là nguồn thời gian để tính elapsed duration trong một JVM/process, không phải timestamp toàn cục có thể dùng chung giữa máy client và server. Không lấy **nanoTime client − nanoTime server**.

### 13.9. Đo body decoding riêng nếu cần

Một response JSON có thể hoàn tất transfer sau 150 ms nhưng Jackson parser mất thêm 200 ms để dựng object phức tạp. Để tách:

~~~text
network/body read complete
          |
          v
parse JSON start
          |
          v
parse JSON end
          |
          v
business processing
~~~

Ghi timestamps đúng ranh giới, không gộp JSON parsing vào network RTT.

## 14. Phân tích số liệu giả lập theo từng ca

Các bảng sau là **số liệu minh họa** để luyện suy luận. Chúng **không phải số đo từ môi trường đang chạy** và không đủ làm kết luận khi chưa có metrics đối chứng.

### 14.1. Ca A — Chi phí kết nối lạnh

| Chỉ số | Cold request | Reused connection |
|---|---:|---:|
| DNS | 30 ms | Gần 0 ms trong sample |
| TCP/TLS setup | 220 ms | Gần 0 ms trong sample |
| App handler | 35 ms | 35 ms |
| Total client | 315 ms | 65 ms |
| Body size | 2 KB | 2 KB |

**Giả thuyết:** Setup là phần khác biệt lớn, không phải handler. **Kiểm tra tiếp:** kết nối reuse thật hay cache khác, region/RTT, TLS version, client pool, keep-alive.

**Hướng tối ưu nếu được chứng minh:** Reuse connections, giảm redirects/chuyển hosts không cần thiết, TLS/session/edge tối ưu đúng policy.

### 14.2. Ca B — Body transfer chi phối

| Chỉ số | Giá trị |
|---|---:|
| TTFB | 100 ms |
| Total | 5.100 ms |
| Body | 25 MiB |
| App prep | 45 ms |
| Client receive | Phần đáng kể sau TTFB |

**Giả thuyết:** Bytes transfer, server streaming hoặc throughput giới hạn. **Kiểm tra:** server write duration, bytes/sec, mạng các vùng, compression, content negotiation, tải cùng body từ origin/edge.

**Không kết luận:** CPU backend chắc chắn khỏe, vì nó có thể tiếp tục tính toán/chờ I/O trong quá trình stream.

### 14.3. Ca C — Server handler chậm vì DB

| Chỉ số | Giá trị |
|---|---:|
| Client total | 1.250 ms |
| App handler | 1.110 ms |
| DB span | 980 ms |
| Network setup | 30 ms |
| Body | 3 KB |

**Giả thuyết:** DB dependency chiếm phần lớn thời gian. **Kiểm tra:** query plan, locks, pool acquire, DB CPU/IO, DB network và kết quả cache.

**Không nên ưu tiên:** Tối ưu gzip của 3 KB JSON trước.

### 14.4. Ca D — Queue trước handler

| Chỉ số | Giá trị |
|---|---:|
| Client TTFB | 1.020 ms |
| Gateway queue | 800 ms |
| Handler | 80 ms |
| CPU app | Trung bình 25% |
| Requests rejected | Bắt đầu tăng |

**Giả thuyết:** Gateway/worker capacity hoặc downstream concurrency limitation. **Kiểm tra:** ingress queue, active workers, rate limits, connection pool và error rate.

**Không kết luận:** App nên tăng CPU cores chỉ vì client TTFB cao.

### 14.5. Ca E — CPU bão hòa

| Load | CPU utilization | p50 | p99 | Error |
|---|---:|---:|---:|---:|
| 20 RPS | 25% | 60 ms | 120 ms | 0% |
| 100 RPS | 90% | 95 ms | 600 ms | 0% |
| 150 RPS | ~100% | 450 ms | 2.500 ms | 4% |

**Giả thuyết:** Bão hòa CPU tại workload cao. **Kiểm tra:** CPU throttling/cores, profiler, request mix, queue depth; thử giảm work/request hoặc mở rộng capacity có kiểm soát.

**Không kết luận:** Tỷ lệ CPU 100% tự chứng minh chỉ có một function gây chậm; cần profile.

### 14.6. Ca F — Chỉ một khu vực chậm

| Vùng client | App handler | Client total | Loss/RTT quan sát |
|---|---:|---:|---|
| Vùng gần | 70 ms | 120 ms | Thấp |
| Vùng xa | 72 ms | 700 ms | RTT/loss cao hơn |

**Giả thuyết:** Network path/edge placement khác; cần so CDN routing, TLS setup, geographic RTT/packet loss.

**Không kết luận:** Đổi query DB chắc chắn không có lợi ở mọi workload; chỉ là nó không giải thích **chênh lệch theo vùng** trong ví dụ.

### 14.7. Ca G — Response cuối 200 nhưng trải nghiệm chậm

~~~text
GET /api/data    120 ms
JSON parsing     180 ms
Main-thread work 500 ms
UI render        300 ms
-----------------------
Total click→UI ~1100 ms
~~~

**Giả thuyết:** Frontend processing/render chiếm phần lớn, không chỉ API transfer. **Kiểm tra:** browser Performance panel, JS profiling, React/Vue render metrics.

### 14.8. Ca H — Cache che backend

~~~text
90% CDN HIT: 15 ms
10% CDN MISS: 900 ms
~~~

Nếu dashboard chỉ báo **p50 = 15 ms**, người dùng nằm trong nhóm MISS vẫn có thể chịu gần 1 giây. Theo dõi **p95/p99 theo cache status**, cache warming và correctness.

### 14.9. Ca I — Redirect làm latency tăng

~~~text
GET http://example.com/old
  -> 301 https://www.example.com/old
  -> 302 https://example.com/new
  -> 200
~~~

**Giả thuyết:** Nhiều RTT, hostname/connection setup và cache lookups trước khi đến resource cuối. **Kiểm tra:** từng hop của curl -L -v, Server-Timing, canonical URL và HSTS state.

**Hướng cải thiện:** Cung cấp final HTTPS URL ngay từ frontend/API, giảm redirects không cần thiết; vẫn giữ canonicalization đúng hợp đồng.

### 14.10. Ca J — POST chậm khi bị retry

~~~text
POST /orders #1 -> timeout
retry POST #2  -> 201 Created
~~~

Client thấy total > 2 giây, nhưng backend metrics có thể ghi **hai requests khác nhau**. Nếu chỉ đo request thứ hai, dễ bỏ qua timeout/circuit breaker/connection problems của lần đầu.

**Cần đo:** retry count, attempt latency, overall workflow duration, idempotency và transaction outcome.

## 15. Chọn tối ưu theo nút thắt đã được đo

Không có một mẹo “tăng tốc HTTP” nào tối ưu mọi endpoint. Sau khi đã phân loại nguồn chi phí, chọn thay đổi có tác động lớn nhất **mà không phá correctness, security hoặc reliability**.

### 15.1. Khi DNS/connect/TLS chiếm phần đáng kể

**Có thể cân nhắc:**

- Reuse connections và HTTP client có connection pool đúng.
- Tránh tạo client/process mới cho mỗi request.
- Giảm redirects qua nhiều hostname.
- Dùng public HTTPS URL cuối ngay từ đầu.
- Kiểm tra DNS TTL/resolver và endpoint placement.
- Tối ưu TLS setup, session resumption và edge routing theo hạ tầng.

**Không nên:** Tắt TLS certificate verification, bỏ HTTPS hoặc hard-code IP không xét certificates/DNS policy chỉ để giảm thời gian.

### 15.2. Khi RTT là nguyên nhân chủ yếu

**Có thể cân nhắc:**

- Đặt edge/CDN gần người dùng nếu nội dung phù hợp caching.
- Giảm số request nối tiếp.
- Batching các requests phù hợp.
- Tránh redirect/authorization round trips không cần thiết.
- Giảm dependency depth trên critical path.
- Kiểm thử HTTP/2/3 ở mạng phù hợp.

**Cảnh báo:** Batching có thể tăng payload và làm xấu tail latency nếu gộp những requests cần hoàn thành độc lập. Hãy đo cả throughput, p95/p99 và lỗi.

### 15.3. Khi body transfer là giới hạn

**Có thể cân nhắc:**

- Response pagination/filtering, chỉ lấy fields cần thiết.
- Compression phù hợp **Accept-Encoding, Content-Encoding, Vary**.
- CDN caching với dữ liệu được phép cache.
- Streaming/resumable transfer.
- Hình ảnh định dạng/kích thước phù hợp.
- Client parsing theo stream khi contract cho phép.

**Không nên:** Cắt bỏ trường dữ liệu bắt buộc, cache thông tin người dùng qua shared cache trái policy hoặc nén payload vốn đã nén khiến CPU tốn vô ích.

### 15.4. Khi CPU-bound

**Có thể cân nhắc:**

- Profiling CPU để tìm hot path thật.
- Giảm dữ liệu tính toán lặp lại.
- Cải thiện thuật toán/độ phức tạp.
- Cache các kết quả có tính đúng và freshness phù hợp.
- Điều chỉnh batch/vectorization khi có bằng chứng.
- Giảm allocation/serialization work.
- Mở rộng CPU capacity khi workload biện minh.

**Không nên:** Tối ưu “hotspot” do profiler nhầm hoặc đổi thuật toán mà chưa kiểm chứng output.

### 15.5. Khi DB/downstream I/O chiếm thời gian

**Có thể cân nhắc:**

- SQL query plan/index phù hợp.
- Giảm N+1 queries.
- Cải thiện connection pool use và transaction duration.
- Giảm gọi downstream nối tiếp.
- Batching/parallel calls nếu các thao tác độc lập và capacity cho phép.
- Caching tại mức hợp lý.
- Timeouts/circuit breakers để tránh chờ vô hạn.

**Không nên:** Parallelize 100 DB queries gây thêm tải và làm p99 tệ hơn nếu DB đã bão hòa.

### 15.6. Khi queueing/saturation là giới hạn

**Có thể cân nhắc:**

- Backpressure/admission control.
- Giới hạn concurrency ở các dependencies.
- Kiểm soát queue sizes và thời gian chờ.
- Scaling workers/instances theo năng lực thật.
- Giảm work/request trên critical path.
- Rate limiting và workload shaping có contract rõ.

**Không nên:** Chỉ tăng request timeout hoặc worker pool đến mức DB/CPU bị bão hòa nặng hơn.

### 15.7. Khi frontend processing chiếm phần lớn

**Có thể cân nhắc:**

- Giảm JSON size/complexity.
- Tránh parse/transform dữ liệu trùng lặp.
- Giảm main-thread blocking work.
- Virtualization danh sách lớn.
- Chia nhỏ rendering tasks khi UX cho phép.
- Đo từ interaction đến UI completion riêng với HTTP duration.

**Không nên:** Dồn toàn bộ công việc lên server mà bỏ qua network/payload trade-off.

### 15.8. Khi cache HIT và MISS khác biệt lớn

**Có thể cân nhắc:**

- Prewarming có kiểm soát.
- Eviction/freshness tuning.
- Tránh cache stampede.
- Query tối ưu cho MISS.
- Phân nhóm metrics theo HIT/MISS và data shape.

**Không nên:** Kéo TTL đến mức dữ liệu sai hoặc lộ representation theo user/Authorization.

### 15.9. Khi redirects/retries là nguồn chi phí

**Có thể cân nhắc:**

- Cập nhật client sử dụng canonical final URI.
- Loại bỏ vòng canonical host/scheme/path không cần thiết.
- Giới hạn redirects và retries, đặt operation deadline.
- Không retry request không idempotent nếu contract không bảo vệ.
- Dùng idempotency key khi API hỗ trợ, không tự phát minh semantics.

**Không nên:** Bỏ kiểm tra TLS/Authorization, tự động copy POST body tới host ngoài hoặc tăng số hops vô hạn.

### 15.10. Sau tối ưu: phải đo bằng cùng workload

Một thay đổi có thể:

~~~text
Giảm p50:   100 -> 70 ms
Tăng p99:  1000 -> 1500 ms
Tăng 5xx:  0.1% -> 1.0%
~~~

Không gọi đây là chiến thắng chỉ vì p50 đẹp. Quyết định còn phụ thuộc **SLO, cost, error budgets, user segments và correctness**.

## 16. Thiết kế một phép load test HTTP có kiểm soát

**Load test** giúp quan sát throughput/latency dưới tải, nhưng cũng có thể làm gián đoạn hệ thống. Chỉ chạy trong **môi trường bạn được phép tải thử**, với giới hạn RPS/duration và kế hoạch dừng.

### 16.1. Trước khi test: mô tả workload

Một hợp đồng test minh họa:

~~~yaml
environment: staging
target: https://staging-api.example.com
workload:
  GET /products/{id}: 80%
  POST /search: 20%
payload:
  search_terms: test-fixtures
  product_ids: seeded-dataset
arrival_rates:
  - 20 requests_per_second
  - 50 requests_per_second
  - 100 requests_per_second
duration_each: 3 minutes
report:
  - success_rate
  - p50_p95_p99_total_latency
  - throughput
  - CPU_memory
  - DB_pool_wait
  - queue_depth
  - retries_and_timeouts
~~~

Đây là **kịch bản minh họa**, không phải cấu hình trực tiếp của một load-generator cụ thể. Test phải dùng dữ liệu giả không chứa thông tin cá nhân, không kích hoạt thanh toán/gửi email hay side effects ngoài dự kiến.

### 16.2. Ramp-up và steady state

~~~text
RPS
100 |                         +-----------+
 80 |                   +-----+
 50 |             +-----+
 20 |       +-----+
  0 |-------+
    +------------------------------------> time
         ramp-up     steady intervals
~~~

Đừng nhảy ngay lên mức tải lớn nếu chưa có safeguards. Ở mỗi mức tải, theo dõi errors và resource utilization; dừng nếu vi phạm tiêu chí an toàn.

### 16.3. Tách warm-up khỏi phép đo chính

Ghi rõ khi nào bắt đầu:

~~~text
Preparation: preload test data
Warm-up: JVM JIT / connections / caches
Measurement window: steady-state metrics
Cooldown: giảm tải
~~~

Nếu cold start là hành vi cần tối ưu, có **một test riêng cho cold start**, không xóa nó khỏi câu chuyện.

### 16.4. Kịch bản open-loop và closed-loop

**Closed-loop:** N users gửi request mới sau khi request trước hoàn thành; throughput có thể tự giảm khi server chậm.

**Open-loop:** Phát requests theo tốc độ đến được cấu hình độc lập hơn với response completion; queue buildup dễ lộ rõ.

Cả hai có chỗ dùng; cần biết mục tiêu là mô phỏng user sessions hay đánh giá arrival-rate saturation. Khi báo cáo p99, kiểm tra **coordinated omission** và missing attempts.

### 16.5. Đo đúng tải thực tới server

Nếu load generator dự kiến 200 RPS nhưng thực tế chỉ phát 80 RPS vì chính nó bão hòa, benchmark 80 RPS là tất cả những gì bạn đã đo.

Đồng thời cần đo:

- Requests attempted/s.
- Requests actually sent/s.
- Responses completed/s.
- Timeouts/cancellations.
- Queue trong load generator.
- CPU/network của máy phát tải.

### 16.6. Không chỉ đo endpoint 200

Với workload thực tế cần bao gồm:

- Authorization paths và 401/403 khi phù hợp.
- Errors và slow dependencies.
- Cache HIT/MISS.
- Các payload sizes.
- Pagination/filtering cases.
- Redirects/304 validation nếu clients thực dùng.
- Connection churn và keep-alive.

Nếu chỉ test **GET /health** trả body 2 bytes, kết quả không dự báo hiệu năng **POST /checkout**.

### 16.7. Chọn ngưỡng dừng và rollback

Ví dụ:

~~~text
Stop test if:
  error rate > agreed threshold
  p99 exceeds safe limit for sustained interval
  DB connection utilization high with timeouts
  application CPU throttling causes cascading failures
  production-like dependencies show unsafe pressure
~~~

Ngưỡng số cụ thể phải do đội vận hành xác định theo hạ tầng, **không có một ngưỡng universal**. Cần người có quyền phê duyệt load test và khả năng dừng nhanh.

### 16.8. Báo cáo sau test

Một báo cáo hữu ích:

~~~text
Build/version:
Environment:
Region:
HTTP version:
Cache state:
Connection reuse:
Request mix:
Payload distribution:
Target and achieved RPS:
Duration/warm-up:
Success/4xx/5xx/timeout counts:
p50/p95/p99:
CPU/memory/GC:
Queue/DB pool/dependency spans:
Findings and confidence:
Suggested next controlled experiment:
~~~

### 16.9. Đừng lấy RPS tối đa làm một con số marketing

Nếu service xử lý 1.000 RPS với 20% errors và p99=30 giây, đó không phải capacity sử dụng được cho ứng dụng có SLO chặt. **Sustainable throughput** phải gắn với latency, error, tải ổn định và mức tài nguyên được chấp nhận.

## 17. Runbook điều tra khi “API chậm”

Runbook này là **thứ tự điều tra**, không phải danh sách phải làm đủ mọi bước cho mọi sự cố.

### 17.1. Bước 1 — Xác định triệu chứng có thể đo

Ghi lại:

~~~text
API: GET /reports
Thời gian: 10:00–10:30 UTC
Vùng bị ảnh hưởng: mobile users tại region X
Latency: p95 2.4 s, bình thường 0.4 s
Error: 503 tăng từ 0.1% lên 3%
Body: ~5 KB
Trace IDs: có một số examples
~~~

Đây là ví dụ giả định. Không gộp các request types khác nhau nếu chúng có workload hoàn toàn khác.

### 17.2. Bước 2 — Xác định dữ liệu client và network

Quan sát curl/DevTools/RUM:

- TTFB và total.
- DNS/TCP/TLS setup.
- Thời gian nhận body.
- HTTP status, redirect count, final URL.
- Response size, Content-Encoding, cache status.
- Region/device/network type khi được phép và đủ dữ liệu.

Nếu request chậm **trước khi gửi tới backend**, cần điều tra DNS/edge/gateway/connection chứ không ưu tiên SQL.

### 17.3. Bước 3 — Liên kết request tới gateway và app

Tìm cùng requestId/traceId:

~~~text
Client total:       2400 ms
Gateway duration:   2200 ms
App handler:         120 ms
~~~

Đây là dấu hiệu cần xem **gateway queue, upstream connection, proxy retries, response streaming** và đo lường scope. Không lấy 2200 − 1200 = network time nếu các metrics không cùng mốc; trong ví dụ app 120 ms, phần còn lại là **khoảng thời gian cần tiếp tục phân rã**.

### 17.4. Bước 4 — Nếu app span dài, phân rã dependency

Ví dụ:

~~~text
App handler: 1850 ms
DB acquire wait: 1200 ms
DB query:         90 ms
Remote service:  200 ms
Other:           ...
~~~

Ưu tiên kiểm tra DB connection pool và số concurrent operations. Đừng tăng pool size bất kỳ khi chưa xem năng lực DB.

### 17.5. Bước 5 — Kiểm tra saturation và tail

Một graph p95 tăng đồng thời với queue depth/CPU throttling hoặc pool wait là bằng chứng tốt hơn một snapshot CPU.

Kiểm tra:

- Arrival vs completion rate.
- Requests in flight.
- Queue length/wait.
- Rejection/timeouts.
- CPU per core/container throttling.
- DB pool active/pending.
- GC pause và lock wait.

### 17.6. Bước 6 — Kiểm soát các nguyên nhân đánh lừa

Trước khi sửa code, hỏi:

| Có điều gì thay đổi? | Vì sao cần biết |
|---|---|
| CDN cache HIT/MISS | Có thể làm p50 thay đổi mạnh |
| Payload/query parameters | Body/compute khác |
| HTTP version | Connection/multiplexing thay đổi |
| TLS/hostname/certificate | Setup và connection path khác |
| Redirect chain | Thêm network hops |
| Client retries | Một tác vụ gồm nhiều attempts |
| Upstream deployment | Dependency mới chậm |
| Region/ISP routing | Network path khác |
| Browser Service Worker | Response có thể không đến origin |
| Auth/content negotiation | Response khác representation |

### 17.7. Bước 7 — Nêu giả thuyết có dự đoán rõ

Không chỉ ghi:

> Database chậm.

Mà:

> Khi concurrent DB operations vượt 20, pool wait tăng lên hơn 500 ms, trong khi query execution vẫn khoảng 40 ms. Nếu giảm thời gian giữ connection hoặc áp concurrency limit có kiểm soát, pool wait và p95 client phải giảm ở cùng workload, không làm tăng error rate.

Giả thuyết cần **có thể bị chứng minh sai**. Nếu thay đổi không làm metrics dự đoán chuyển động, quay lại phân tích.

### 17.8. Bước 8 — Đo lại và đánh giá chi phí

So baseline và change:

~~~text
Before:
  p50=130 ms, p95=900 ms, p99=2300 ms
  error=1.0%, CPU=80%

After:
  p50=120 ms, p95=350 ms, p99=600 ms
  error=0.2%, CPU=70%
~~~

Nếu workload, traffic và sampling so sánh được, đây là cải thiện đáng chú ý. Nhưng vẫn cần kiểm chứng correctness, chi phí, hệ quả cache/consistency và khả năng tái lập.

### 17.9. Bước 9 — Ghi kết luận theo mức độ chắc chắn

Một báo cáo có thể nói:

> Trong test staging với cùng payload, cùng mức 100 RPS, pool wait p95 giảm từ 700 ms xuống 100 ms sau khi giải quyết connection leak; client p95 cũng giảm đáng kể. Không thấy tăng 5xx. Cần quan sát thêm trong canary và region thực tế.

Tránh phát biểu tuyệt đối kiểu **“Đã chứng minh mọi request chậm đều do database”**.

## 18. Checklist dùng ngay trước và sau tối ưu

### 18.1. Trước khi đo

- Định nghĩa **endpoint, method, payload, headers, auth, cache, redirects**.
- Ghi **vùng, client type, HTTP version, TLS, proxy**.
- Ghi rõ **cold/warm** connection và application.
- Chọn metric đầu-cuối có ranh giới bắt đầu/kết thúc.
- Chọn phân vị **p50/p95/p99**, error rate và throughput.
- Bảo đảm quyền kiểm thử và giới hạn tải.
- Không đưa secrets/user data vào test logs.

### 18.2. Trong lúc đo

- Đo **DNS, connect, TLS, TTFB, total, bytes** khi phù hợp.
- Đo **server handler, queue, CPU, DB, dependencies, GC**.
- Dùng **requestId/traceId** để gắn đúng các lớp.
- Ghi **response code, Content-Type, Content-Encoding, Cache-Control, Location** khi có ý nghĩa.
- Kiểm tra requests thất bại/timeout, không chỉ thành công.
- Phân biệt **cache HIT/MISS**, redirects và retries.
- Ghi actual traffic/workload mà load generator gửi được.

### 18.3. Khi phân tích

- Không cộng các **curl cumulative timestamps**.
- Không coi TTFB = server CPU.
- Không coi body download time = network thuần túy.
- Không coi CPU thấp = server rảnh hoàn toàn.
- Không so **handler duration** với **full client latency** như hai đại lượng đồng nhất.
- Không so một request cold với một request warm rồi tự suy tối ưu code.
- Không loại errors/timeouts khỏi báo cáo một cách im lặng.
- Không so percentiles có phạm vi/cách tính khác nhau.

### 18.4. Khi tối ưu

- Chọn thành phần chiếm **phần thời gian/tải lớn nhất có thể tác động**.
- Ghi rõ hypothesis, variable thay đổi và expected metric.
- Ưu tiên sửa **root cause**, không chỉ tăng timeout/thread pool.
- Không bỏ TLS, auth, caching correctness hoặc idempotency vì tốc độ.
- Giữ request/response contract đúng.
- Dùng canary/rollback phù hợp rủi ro.

### 18.5. Sau khi tối ưu

- Đo lại **cùng workload** và phân phối payload tương đương.
- So **p50/p95/p99, RPS, errors, memory/CPU/DB**.
- Kiểm tra các vùng/users bị ảnh hưởng.
- Kiểm tra cold start, cache MISS và tail.
- Ghi kết quả và giới hạn kết luận.
- Tạo alert/dashboard cho triệu chứng đã xử lý.

### 18.6. Bảng tra nhanh theo triệu chứng

| Triệu chứng | Đo đầu tiên | Không nên sửa ngay |
|---|---|---|
| TTFB cao, body nhỏ | curl phases + server/gateway spans | Compression |
| Total cao, TTFB thấp, body lớn | Bytes/s, server writes, client receive | SQL index nếu chưa có bằng chứng |
| Chỉ request đầu chậm | DNS/TCP/TLS, JIT, cache cold | Tăng thread pool |
| Chỉ vùng xa chậm | RTT/ISP/edge placement | Đổi Java algorithm |
| Chậm khi RPS tăng | CPU, queue, DB pool, errors | Chỉ tăng timeout |
| CPU thấp, handler lâu | DB/remote I/O, locks, pool wait | Thêm CPU ngay |
| p99 spike ngẫu nhiên | GC, locks, network loss, noisy neighbor | Kết luận từ một sample |
| Browser click chậm, API nhanh | JS profiling, render, client scheduling | Tăng server instances |
| 200 HTML thay vì JSON | Redirect/login/content negotiation | JSON parser trước |
| Cached request nhanh, MISS chậm | Hit ratio và origin MISS spans | Tăng TTL vô điều kiện |
| Có nhiều 301/302 hops | Redirect chain/final URL | Bỏ HTTPS/auth checks |
| POST timeout/retry | Attempts, idempotency, body replay | Retry vô hạn |

## 19. Bài tập thực hành có đáp án

Các câu dưới đây dùng **dữ liệu giả định**. Mục tiêu là chọn **phép đo tiếp theo và giả thuyết kiểm chứng**, không gán một nguyên nhân chắc chắn chỉ từ một chỉ số.

### Bài 1 — TTFB cao có luôn là CPU?

Client thấy **TTFB 1,5 giây**, response body 2 KB. Có thể kết luận CPU server là nút thắt không?

**Đáp án:** **Không.** TTFB có thể gồm DNS/connect/TLS, proxy, request upload, queue, DB/remote I/O, CPU và network. Cần đo **server/gateway spans, CPU, pool wait và curl timing phases**.

### Bài 2 — Tổng thời gian sau TTFB

~~~text
TTFB = 0.2 s
Total = 4.2 s
Body = 20 MiB
~~~

Khoảng thời gian sau first byte bao nhiêu? Bước đo tiếp theo?

**Đáp án:** **4,0 giây**. Kiểm tra bytes/s, server streaming/write duration, network throughput/loss và client receive. Không tự kết luận chỉ do mạng vì server có thể stream chậm.

### Bài 3 — Các giá trị curl có cộng được không?

~~~text
time_namelookup = 0.02
time_connect = 0.11
time_appconnect = 0.23
time_starttransfer = 0.35
time_total = 0.90
~~~

Có đúng tổng là 0.02 + 0.11 + 0.23 + 0.35 + 0.90 giây không?

**Đáp án:** **Không.** Đây là các mốc thời gian chủ yếu tích lũy từ đầu transfer. Trong mô hình tuần tự đơn giản, TCP sau DNS xấp xỉ **0,09 s**, TLS sau TCP **0,12 s**, phần sau first byte **0,55 s**.

### Bài 4 — Tỷ lệ 200 nhưng p95 xấu

API p50=60 ms và p95=1.000 ms. Có thể nói “mọi người dùng đều nhận phản hồi 60 ms” không?

**Đáp án:** **Không.** p50 là trung vị; gần 5% requests có thể chậm hơn p95 tùy phân phối và cách tính. Cần xem p95/p99 theo endpoint, vùng, payload và lỗi.

### Bài 5 — Một request đầu chậm

Request đầu mất 500 ms; 20 requests sau cùng endpoint mất 60 ms. Hãy nêu ba giả thuyết.

**Đáp án:** **Cold DNS/TCP/TLS**, JVM JIT/class loading, cache/database connection warm-up hoặc CDN MISS rồi HIT. Kiểm tra connection reuse, cache status và server spans trước khi kết luận.

### Bài 6 — Server handler 40 ms, client 800 ms

Cùng requestId cho thấy handler 40 ms, client total 800 ms. Có phải 760 ms còn lại chính là network RTT?

**Đáp án:** **Không.** Còn có gateway queue, TLS, upload, response transfer, serialization ngoài handler, proxy retries, client processing và scope đo. Cần phân rã thêm, không coi phép trừ là RTT.

### Bài 7 — CPU thấp nhưng p99 cao

App CPU trung bình 20%, p99 client 2 giây. Nêu bốn khả năng backend vẫn là nút thắt.

**Đáp án:** Đợi DB connection, slow query/remote I/O, locks, thread-pool queue, GC pause, hoặc một CPU core/container throttling. CPU tổng trung bình thấp không phủ định những vấn đề đó.

### Bài 8 — Database pool wait

Request total trong app 800 ms, trong đó **pool acquire 600 ms**, query 30 ms. Tối ưu query từ 30→15 ms có thể giảm tối đa bao nhiêu trong mô hình tuần tự và những phần khác giữ nguyên?

**Đáp án:** Khoảng **15 ms**, từ 800→785 ms, tương đương **1,875%**. Ưu tiên điều tra connection acquire wait và concurrency/resource leaks hơn là chỉ query micro-optimization.

### Bài 9 — Little's Law

Một dịch vụ ổn định nhận/hoàn tất trung bình **200 requests/s**, thời gian trung bình trong scope là **0,25 s**. Số requests in flight trung bình xấp xỉ?

**Đáp án:** \(L=\lambda W=200\times0.25=\mathbf{50}\). Chỉ đúng với scope và giả thiết ổn định; không dùng để dự báo p99 trực tiếp.

### Bài 10 — Queue tăng dưới tải

Server có khả năng hoàn thành bền vững **100 RPS** ở workload hiện tại, nhưng arrival rate liên tục **140 RPS**. Điều gì có khả năng xảy ra?

**Đáp án:** Nếu không có admission control và capacity không đổi, queue tăng, tail latency/timeout/rejections xuất hiện. Cần đo actual arrivals/completions, queue depth và capacity; không chỉ tăng timeout.

### Bài 11 — Browser UI chậm

API GET hoàn thành trong 90 ms nhưng từ click đến UI hiển thị mất 1,2 giây. Có nên lập tức tăng server CPU không?

**Đáp án:** **Không.** Dùng Browser Performance panel đo JavaScript parse/render/scheduling và network waterfall. Có thể bottleneck ở client.

### Bài 12 — Cache HIT vs MISS

90% requests là CDN HIT 20 ms, 10% MISS 900 ms. Vì sao p50 thấp chưa đủ?

**Đáp án:** Tail requests trong nhóm MISS vẫn rất chậm; cần phân tách metrics theo cache status và kiểm tra p95/p99, hit ratio, origin cost và cache correctness.

### Bài 13 — Cache-Control no-store

Một endpoint trả **Cache-Control: no-store**. Có thể dùng test HIT/MISS CDN của endpoint đó theo cách thông thường không?

**Đáp án:** Không nên mặc định có shared-cache HIT. Cần xem thực tế các caching layers có tuân policy không, và chỉ đo caching trên resource được phép cache; no-store có mục đích bảo vệ representation khỏi lưu trữ không mong muốn.

### Bài 14 — Server-Timing app và db

Response có:

~~~http
Server-Timing: app;dur=200, db;dur=150
~~~

Có nên cộng thành server total 350 ms không?

**Đáp án:** **Không mặc định.** DB span thường nằm trong app duration, nên cộng sẽ đếm trùng. Phải biết scope và nested/parallel relationship.

### Bài 15 — Thread.sleep và CPU

Java handler dùng **Thread.sleep(250)**, client thấy TTFB tăng khoảng 250 ms. Có nghĩa Java đã dùng 250 ms CPU cho request không?

**Đáp án:** **Không.** Thread.sleep mô phỏng wall-clock waiting, không phải CPU-intensive computation. Cần CPU profiling/process metrics để đo CPU thật.

### Bài 16 — Monotonic time

Trong Java, vì sao đo duration bằng **System.nanoTime()** thường thích hợp hơn lấy chênh lệch **System.currentTimeMillis()**?

**Đáp án:** nanoTime phù hợp để đo elapsed time trong process và tránh phụ thuộc vào wall-clock adjustments. Không dùng nanoTime như timestamp chung giữa hai máy.

### Bài 17 — Client headers vs body

Java HttpClient dùng **BodyHandlers.ofInputStream()** và đo trước/sau khi đọc body. Phép đo đến khi **send()** trả về có nhất thiết là TTFB trên wire chính xác không?

**Đáp án:** **Không.** Nó biểu thị thời gian đến khi headers/response object sẵn sàng cho Java application, có overhead của library/scheduling. Có thể gần phase nhận headers nhưng không đồng nhất với curl TTFB.

### Bài 18 — BodyHandlers.ofString()

Khi Java **client.send(..., BodyHandlers.ofString())** trả về, có thể dùng timestamp đó như thời gian đến response headers mà chưa nhận body không?

**Đáp án:** **Không.** ofString() hoàn thành body handling/decoding trước khi trả response, nên thời gian đo bao gồm cả body transfer và decode.

### Bài 19 — Byte lớn và RTT

Response 16 MiB, effective throughput 4 MiB/s. Bỏ qua setup/overhead, giới hạn lý tưởng thời gian truyền body là bao lâu?

**Đáp án:** Khoảng **4 giây**. Trên thực tế có thể lâu hơn do server streaming, network loss, flow control và client receive.

### Bài 20 — Bandwidth-delay product

Một đường truyền có bandwidth lý tưởng **80 Mbit/s**, RTT **0,05 s**. BDP xấp xỉ bao nhiêu?

**Đáp án:** \(80\times0.05=4\,\mathrm{Mbit}\), khoảng **0,5 MB** (decimal). Đây là khái niệm lý tưởng về lượng dữ liệu in flight, không phải lời khuyên đặt buffer duy nhất.

### Bài 21 — HTTP/2 có chữa DB query chậm?

API GET body 5 KB có DB query p95=2 s, network setup thấp. Đổi HTTP/1.1 sang HTTP/2 có chắc giảm p95 còn 100 ms không?

**Đáp án:** **Không.** HTTP/2 có thể cải thiện multiplexing/connection use ở workload phù hợp, nhưng không tự rút ngắn DB query. Phải tối ưu DB/dependencies nếu số đo xác nhận.

### Bài 22 — HTTP/3 có luôn nhanh nhất?

Có đúng “HTTP/3 luôn nhanh hơn HTTP/2 trên mọi mạng, mọi request” không?

**Đáp án:** **Không.** Kết quả phụ thuộc network loss/RTT, implementation, QUIC/TCP connection reuse, workload và hỗ trợ hạ tầng. Cần benchmark thực tế dưới cùng điều kiện.

### Bài 23 — Redirect làm tăng latency

Một browser theo **HTTP→HTTPS→canonical host→resource**. Có thể giảm latency bằng cách nào mà không bỏ HTTPS?

**Đáp án:** Cung cấp final canonical HTTPS URL ngay trong HTML/API/client, tối ưu redirect rules để giảm hops, dùng HSTS khi phù hợp. Kiểm tra cache/credentials/URL semantics trước khi thay đổi.

### Bài 24 — Compression có trade-off gì?

Nén response 8 MB thành 1 MB nhưng tốn 60 ms CPU. Làm sao biết có lợi?

**Đáp án:** Đo tổng response time, body bytes, CPU cost và throughput ở nhiều network conditions. Nếu tiết kiệm truyền nhiều hơn overhead và không làm CPU bão hòa, có thể có lợi. Không chỉ nhìn kích thước giảm.

### Bài 25 — Load generator bị bão hòa

Tool đặt mục tiêu 500 RPS nhưng máy chạy tool CPU 100%, server chỉ thấy 150 RPS. Có thể nói server chịu tối đa 150 RPS không?

**Đáp án:** **Không.** Load generator có thể là nút thắt. Cần đo actual arrivals và tăng/điều chỉnh năng lực tool trong môi trường test được phép trước khi kết luận server capacity.

### Bài 26 — Coordinated omission

Vì sao một closed-loop test có thể báo p99 thấp hơn trải nghiệm của hệ thống khi server tắc nghẽn?

**Đáp án:** Client không phát requests mới trong lúc chờ request cũ hoàn thành, làm giảm observed arrival rate và có thể bỏ sót khoảng chờ mà một arrival-rate workload thực phải chịu. Cần hiểu coordinated omission và chọn load model phù hợp.

### Bài 27 — Chỉ tính latency thành công

Trước sửa: p95 800 ms, timeout 0%. Sau sửa: p95 300 ms nhưng timeout 20%, dashboard bỏ timeouts. Có thể kết luận thành công không?

**Đáp án:** **Không.** Metric có thể đẹp giả vì requests thất bại bị loại. Phải báo cáo error/timeout rate, attempted requests và cách tính latency, rồi đánh giá SLO.

### Bài 28 — Backend slow nhưng client nhanh do cache

DB report handler mất 900 ms trên origin; user client thấy 30 ms từ CDN HIT. Có mâu thuẫn không?

**Đáp án:** **Không.** User request có thể không tới origin. Phải phân biệt cache HIT/MISS và liên kết đúng request, không so hai tập mẫu khác nhau.

### Bài 29 — Test cải thiện CPU theo Amdahl

Một request tổng 1.000 ms, trong đó 100 ms CPU, 900 ms I/O. Tối ưu CPU nhanh gấp 2 lần, các phần khác giữ nguyên. Total mới xấp xỉ?

**Đáp án:** \(50+900=950\) ms, cải thiện **50 ms = 5%**. Đừng suy từ CPU code nhanh 2 lần rằng whole request cũng nhanh 2 lần.

### Bài 30 — Đề xuất kế hoạch điều tra

Bạn nhận số liệu:

~~~text
GET /orders p95 client = 2.2 s
Body size = 3 KB
DNS+TCP+TLS (client) ~90 ms
Gateway upstream duration ~1.9 s
App handler p95 ~1.8 s
CPU utilization ~25%
DB pool acquire p95 ~1.4 s
SQL execution p95 ~60 ms
Error rate tăng lúc tải cao
~~~

Hãy nêu giả thuyết, ít nhất ba metric cần xác minh và một thực nghiệm an toàn.

**Đáp án:** Giả thuyết mạnh là **chờ DB connection pool** chi phối handler; CPU thấp và SQL execution ngắn hỗ trợ nhưng chưa chứng minh nguyên nhân. Cần đo **DB pool active/pending/acquire wait**, app concurrency/request queue, DB connections/locks/CPU và error/timeouts theo cùng traffic. Thực nghiệm có kiểm soát: giảm thời gian giữ DB connection hoặc điều chỉnh concurrency/transactions trên staging, giữ cùng request mix và arrival rate, đo lại **p95/p99 end-to-end, pool wait, errors và DB load**. Không tăng pool size vô hạn hay tối ưu compression 3 KB trước khi xác nhận.

## 20. Tổng kết

~~~text
                    "HTTP API chậm"
                           |
                           v
                Xác định SLI và scope
                           |
                           v
                    Đo nhiều mẫu
                  p50 / p95 / p99
              status / RPS / errors
                           |
                           v
                Phân rã thời gian:
       DNS + connect + TLS + TTFB + body + client
                           |
                           v
             Đối chiếu request/traceId
                           |
          +----------------+----------------+
          |                                 |
    Client chậm,                       Server span dài
    server span ngắn                         |
          |                                 v
          v                      CPU / queue / DB / locks
   Network / proxy / body         GC / cache / dependencies
   client / cache / redirects               |
          |                                 |
          +----------------+----------------+
                           |
                           v
               Đặt giả thuyết đo được
                           |
                           v
                 Thực nghiệm có đối chứng
                           |
                           v
              So sánh latency + throughput
                 + errors + resources
                           |
                           v
                  Giữ / rollback / lặp
~~~

**Tám nguyên tắc quan trọng nhất:**

1. **Đo trước khi tối ưu.** Biến “chậm” thành SLI có phạm vi, đơn vị và workload cụ thể.
2. **TTFB không đồng nghĩa server CPU time.** Nó chứa nhiều pha client/network/proxy/server khác nhau.
3. **Không cộng các mốc curl tích lũy.** Hãy lấy chênh lệch đúng và hiểu tác động của connection reuse, redirects, HTTP versions.
4. **Phân biệt mạng với xử lý bằng phép đo ở nhiều tầng.** Đối chiếu curl/DevTools với gateway, server spans, CPU/DB/queue/network telemetry.
5. **Đọc phân phối và lỗi, không chỉ trung bình.** p95/p99, RPS, saturation và timeouts quyết định khả năng phục vụ thực tế.
6. **Cache, nén, redirects, retries, content negotiation và payload size** có thể khiến hai requests trông giống nhau nhưng chi phí khác hẳn.
7. **Thử một giả thuyết có đối chứng**, giữ workload/môi trường so sánh được, đo lại hiệu quả cùng correctness/security/cost.
8. **Tối ưu đúng bottleneck hiện tại**, sau đó đo lại vì bottleneck có thể chuyển sang thành phần khác.

Mục tiêu cuối cùng không phải làm một con số benchmark đẹp hơn. Đó là làm cho **người dùng và hệ thống thực sự hoàn thành tác vụ HTTP nhanh hơn, ổn định hơn và đúng ngữ nghĩa**, với đầy đủ bằng chứng về độ trễ, lỗi và tài nguyên.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): request/response, representation, content negotiation, 3xx, 304.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation, 304, Cache-Control và Vary.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing và connection-related behavior.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing và HTTP/2 stream semantics.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics trên QUIC.
- [curl — Everything curl: time measurements](https://everything.curl.dev/usingcurl/verbose/writeout.html): write-out và timing variables.
- [curl manual](https://curl.se/docs/manpage.html): time_namelookup/time_connect/time_appconnect/time_starttransfer/time_total, size_download, speed_download, redirect count.
- [W3C Server Timing](https://www.w3.org/TR/server-timing/): Server-Timing response header, metric durations.
- [W3C Resource Timing](https://www.w3.org/TR/resource-timing-2/): Resource Timing API và privacy restrictions.
- [W3C Navigation Timing](https://www.w3.org/TR/navigation-timing-2/): navigation performance timestamps.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent và distributed trace propagation.
- [OpenTelemetry Concepts](https://opentelemetry.io/docs/concepts/): traces, metrics, spans và observability.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client APIs và request execution.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): ofInputStream, ofString, body handling.
- [Java SE 21 — System.nanoTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic elapsed-time measurement.
- [Java SE 21 — jdk.httpserver](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/module-summary.html): lightweight built-in HTTP server for experiments.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): response headers và status.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): application metrics/tracing concepts.
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API/Resource_timing): browser resource timing.
- [MDN — Server-Timing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Server-Timing): server-provided timing metadata.












