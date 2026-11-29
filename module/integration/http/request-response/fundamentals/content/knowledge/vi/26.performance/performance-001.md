# Độ trễ, thông lượng và số yêu cầu đồng thời

Một hệ thống HTTP có thể trả **mỗi request rất nhanh** khi chỉ có một người dùng, nhưng chậm và lỗi khi 5.000 người truy cập cùng lúc. Ngược lại, một API mất 600 ms để trả báo cáo có thể vẫn phục vụ hàng nghìn requests mỗi giây khi nó xử lý song song hiệu quả. Muốn hiểu năng lực thật, cần phân biệt ba đại lượng thường bị trộn lẫn: **độ trễ (latency)**, **thông lượng (throughput)** và **số yêu cầu đồng thời (concurrency)**.

Bài này thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Từ hành trình URL → DNS/TCP/TLS → HTTP request → proxy → server → HTTP response (status, header, body) tới client, ta học cách đo từng đại lượng, lý giải mối liên hệ bằng **Little's Law**, đọc p50/p95/p99, phân tích queue và điểm nghẽn, thử tải an toàn bằng Java 17, JavaScript Fetch và `curl`. Các con số tải, deadline và ngưỡng ở đây là **ví dụ minh họa**, không phải thông số chuẩn áp dụng cho mọi hệ thống.

## 1. Ba đại lượng trả lời ba câu hỏi khác nhau

| Đại lượng | Câu hỏi | Ký hiệu | Đơn vị thường dùng |
|---|---|---|---|
| **Latency** | Một request mất bao lâu từ mốc A tới mốc B? | `W` hoặc `T` | ms, s |
| **Throughput** | Bao nhiêu request hoặc byte được hoàn thành trong một đơn vị thời gian? | `λ` hoặc `X` | requests/s (RPS), bytes/s, MB/s |
| **Concurrency** | Tại một thời điểm có bao nhiêu requests đang xử lý/chưa hoàn tất trong một phạm vi? | `L`, `N` | requests in flight |

Một ví dụ:

- Trung bình mỗi HTTP request có **latency 200 ms**.
- Hệ thống hoàn thành trung bình **500 requests/s**.
- Số requests đang ở trong hệ thống tại một thời điểm điển hình có thể khoảng **100**, nếu thỏa các giả định steady state của Little's Law: `500 req/s × 0,2 s = 100 requests`.

**Không được đổi trực tiếp “500 RPS = 500 người dùng đồng thời”**. Một người có thể gửi nhiều requests, browser có thể tải nhiều tài nguyên song song, và số in-flight phụ thuộc vào latency.

### “Nhanh” cần mô tả đủ ba chiều

- **Latency tốt, throughput kém:** hệ thống trả rất nhanh với một user nhưng không nhận thêm nhiều users vì pool nhỏ.
- **Throughput cao, latency cao:** hệ thống hoàn tất nhiều requests/s nhưng mỗi request phải queue lâu; người dùng vẫn thấy chậm.
- **Concurrency cao, throughput không tăng:** nhiều request đang chờ DB/lock/network, không chứng minh năng lực xử lý lớn.
- **Thấp cả latency và error rate ở tải phù hợp:** tín hiệu tốt nhưng phải xem p95/p99, tài nguyên và SLA cụ thể.

## 2. Định nghĩa điểm bắt đầu và kết thúc phép đo độ trễ

Không có một số “HTTP latency” duy nhất nếu không nói rõ **đo từ đâu tới đâu**.

Một hành trình request-response điển hình:

```mermaid
flowchart LR
    A["Caller bắt đầu thao tác"] --> B["Chờ connection pool"]
    B --> C["DNS / TCP hoặc QUIC / TLS"]
    C --> D["Gửi HTTP headers/body"]
    D --> E["Gateway / CDN / cache"]
    E --> F["App queue / logic / DB"]
    F --> G["Response status + headers"]
    G --> H["Đọc đủ response body"]
    H --> I["Giải nén / parse / validate"]
    I --> J["Caller dùng được dữ liệu"]
```

Có thể đo các đoạn:

| Tên phép đo | Bắt đầu | Kết thúc | Điều cần nhớ |
|---|---|---|---|
| **Client total elapsed** | Client bắt đầu một lời gọi/thao tác | Đã nhận đủ và xử lý dữ liệu cần thiết | Có thể gồm DNS, queue, redirect, body, parse |
| **HTTP exchange duration** | HTTP client bắt đầu gửi hoặc dùng connection | Thư viện xem response hoàn thành | Phụ thuộc `BodyHandler` và API |
| **Time to first byte (TTFB)** | Mốc phát request được công cụ xác định | Byte đầu của response tới client | Chưa nói body đã tải xong |
| **Server handler duration** | Handler server bắt đầu | Handler kết thúc | Có thể **không gồm** queue trước handler, upload/download qua proxy |
| **DB query duration** | Lệnh query bắt đầu | Nhận kết quả theo driver | Chỉ là một span bên trong request |
| **Network transfer duration** | Bắt đầu truyền response body | Body hoàn chỉnh | Tùy bytes, bandwidth, backpressure |
| **End-user interaction latency** | Người dùng bấm nút | Giao diện cho thấy kết quả có ích | Có thể gồm render/UI và nhiều HTTP calls |

**Chỉ so sánh các số cùng phạm vi.** Một metric server handler 20 ms không mâu thuẫn với client total 400 ms nếu 380 ms nằm ở DNS/TLS, proxy queue, body download, parse hoặc thread scheduling.

### Time to first byte không phải time to last byte

Ví dụ response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 2000000

... 2 MB dữ liệu JSON ...
```

Server có thể gửi status và headers sau 50 ms (**TTFB thấp**) nhưng client chỉ nhận đủ 2 MB sau 2 giây (**total lớn**). Với `200 OK` rồi body bị reset giữa chừng, client đã thấy status nhưng **không có dữ liệu hoàn chỉnh**. Do đó đừng đánh giá trải nghiệm chỉ bằng TTFB.

## 3. Đơn vị, tỷ lệ và mẫu đo phải được ghi rõ

Trong tài liệu/API dashboard, hãy gắn **đơn vị** và **phạm vi**:

- `latency_ms`: milli giây, không phải giây.
- `completed_requests_per_second`: số HTTP exchanges hoàn tất trong cửa sổ đo.
- `accepted_requests_per_second`: số HTTP requests nhận vào trong cửa sổ đo.
- `successful_requests_per_second`: số requests đáp ứng tiêu chí thành công theo contract.
- `in_flight_requests`: gauge tại thời điểm đo, không phải counter cộng dồn.
- `response_bytes_per_second`: bytes được gửi/nhận theo định nghĩa cụ thể.
- `active_users`: số người dùng/phiên, không phải requests in flight.

### Ví dụ tính RPS

Giả sử trong 20 giây hệ thống hoàn thành 8.000 HTTP requests (gồm cả 2xx và 5xx):

\[
X_{\text{completed}}=\frac{8000}{20}=400\ \text{requests/s}
\]

Nếu chỉ 7.600 requests được coi là thành công theo contract:

\[
X_{\text{successful}}=\frac{7600}{20}=380\ \text{successful requests/s}
\]

Một dashboard chỉ hiển thị **400 RPS** có thể làm người xem tưởng mọi request đều thành công. **Thông lượng và tỷ lệ lỗi phải được đọc cùng nhau.**

### Cửa sổ đo thay đổi kết quả

Nếu đo 400 requests trong 1 giây cuối, ta thấy 400 RPS tức thời; nếu 20 giây có tải dao động từ 50 tới 1.000 RPS, giá trị trung bình 400 RPS có thể che giấu spike. Ghi rõ:

- Khoảng đo (1 s, 10 s, 1 phút);
- Phạm vi (edge, service, endpoint, pod, tenant);
- Loại requests tính vào mẫu (2xx/3xx/4xx/5xx, cancel, timeout);
- Có tính traffic cache hit, retry, health-check, WebSocket/SSE không;
- Mốc hoàn thành là gửi headers, gửi đủ body hay caller parse xong.

## 4. Latency phân phối, không chỉ một số trung bình

Khi đo 10.000 requests, thường có requests nhanh và một nhóm chậm do queue, GC, DB lock, cache miss, cold connection hoặc downstream timeout. **Trung bình** chưa đủ để mô tả độ khó chịu của người dùng.

Các chỉ số thường gặp:

| Chỉ số | Cách đọc |
|---|---|
| **Mean** | Trung bình cộng thời gian các requests được đo |
| **Median / p50** | Khoảng 50% mẫu không vượt giá trị này |
| **p90** | Khoảng 90% mẫu không vượt giá trị này |
| **p95** | Khoảng 95% mẫu không vượt giá trị này |
| **p99** | Khoảng 99% mẫu không vượt giá trị này |
| **Max** | Giá trị lớn nhất trong mẫu/cửa sổ |

Ví dụ 1.000 successful requests:

```text
p50 =  80 ms
p90 = 170 ms
p95 = 300 ms
p99 = 900 ms
max = 3.2 s
```

Đây là **dữ liệu minh họa**, không phải benchmark. Diễn giải p99=900 ms: trong cửa sổ và population được đo, khoảng **1% mẫu ở phía đuôi** có latency từ mức này trở lên (tùy phương pháp tính percentile và cách xử lý bằng giá trị bằng nhau).

### Đuôi dài quan trọng với request tổng hợp

Một API trả kết quả sau khi chờ **5 downstream calls song song** thường bị chi phối bởi nhánh chậm nhất. Ngay cả khi mỗi call có latency trung bình tốt, khả năng ít nhất một call chậm có thể tăng khi fan-out lớn.

Ví dụ giả định các nhánh độc lập, mỗi nhánh hoàn tất dưới ngưỡng `t` với xác suất 0,99:

\[
P(\text{cả 5 nhanh})=0.99^5\approx0.951
\]

Nghĩa là xác suất **ít nhất một nhánh vượt ngưỡng** xấp xỉ 4,9%. **Độc lập** là giả định minh họa; trong thực tế các nhánh có thể cùng chậm do DB, network hoặc deployment.

### Không lấy trung bình các percentile

`p95` của hai pod khác nhau **không thể cộng rồi chia 2** để được p95 thật của cả cụm. Percentile phụ thuộc **toàn bộ phân phối và số mẫu**, không phải một số trung bình tuyến tính. Cần kết hợp histogram/distribution hoặc mẫu phù hợp rồi tính quantile ở phạm vi đúng.

**Đừng bỏ các requests timeout/lỗi khỏi mọi biểu đồ latency mà không nói rõ.** Nếu chỉ đo successful requests, p99 có thể “cải thiện” vì nhóm request chậm bị timeout và biến mất khỏi mẫu. Phải xem latency **cùng timeout rate, error rate và SLO**.

## 5. Thông lượng request khác thông lượng byte

Một server có thể xử lý 10.000 requests/s khi response mỗi request chỉ 200 bytes, nhưng chậm hơn nhiều khi mỗi response là file 10 MB.

| Chỉ số | Ví dụ | Đơn vị |
|---|---|---|
| HTTP request throughput | `1500 req/s` | requests/s |
| Response data throughput | `80 MB/s` | MB/s hoặc MiB/s, nói rõ |
| Upload throughput | `25 MB/s` | bytes nhận/s |
| Application operation throughput | `400 orders/s` | business operations/s |
| Queue/worker throughput | `50 jobs/s` | jobs/s |

**RPS của endpoint GET status không bằng jobs/s của worker.** Một job có thể được polling 20 lần; 20 requests GET status không phải 20 job được xử lý.

### Tính bytes/s

Giả sử một client tải đủ 100 MiB qua HTTP trong 5 giây:

\[
\text{average transfer rate}=\frac{100\ \text{MiB}}{5\ \text{s}}
=20\ \text{MiB/s}
\]

Đây là rate **đo ở client và phạm vi body**, không tự phản ánh bandwidth server toàn hệ thống hay tốc độ hữu ích của việc parse JSON.

### Response nén và kích thước đo

`Content-Encoding: gzip` có thể giảm **wire bytes**, nhưng client vẫn phải giải nén và có thể tốn CPU. Khi báo cáo tốc độ, phân biệt:

- Bytes **truyền trên wire** (có thể nén);
- Bytes **sau giải mã content encoding**;
- Bytes thực sự được ứng dụng sử dụng;
- Overhead TCP/TLS/QUIC/HTTP framing không nhất thiết nằm trong các số công cụ đo.

Không cộng/trộn các loại bytes này thành một con số duy nhất nếu tối ưu bandwidth, CPU và latency.

## 6. “Đang đồng thời” được đếm ở vị trí nào?

Concurrency là **số lượng requests/tasks chưa kết thúc tại một thời điểm** trong một phạm vi. Nhưng các phạm vi có thể khác nhau:

- **Client in-flight HTTP calls:** gửi rồi chưa hoàn thành (có thể bao gồm chờ connection pool).
- **Gateway in-flight requests:** đã được gateway nhận, chưa gửi response hoàn chỉnh.
- **Application active handlers:** handler đang chạy; không nhất thiết tính requests còn chờ trong server queue.
- **Downstream in-flight calls:** số HTTP calls tới DB/service cụ thể.
- **Database active queries:** truy vấn đang thực thi hoặc chờ lock.
- **Worker active jobs:** số job đang chạy, khác HTTP requests.

Vì vậy dashboard **`active_handlers=100`** không chứng minh chỉ có 100 HTTP requests trong hệ thống nếu còn 2.000 requests xếp hàng trước handler.

### Concurrency, users, connections và threads khác nhau

| Số đếm | Không được đồng nhất với |
|---|---|
| 1.000 người đăng nhập | 1.000 requests đang chạy |
| 100 TCP connections | 100 requests đang thực thi |
| 500 active HTTP/2 streams | 500 OS threads |
| 20 Java worker threads | Tối đa 20 HTTP requests client đang chờ trong toàn cluster |
| 300 requests queueing | 300 requests đang dùng CPU |

Trong Java, một request có thể **không có thread riêng** nếu server dùng async/nonblocking IO. Ngược lại, một blocking handler giữ thread trong khi chờ downstream. Biết implementation mới suy ra sức chứa từ thread count.

## 7. HTTP/1.1, HTTP/2 và HTTP/3 ảnh hưởng concurrency

### HTTP/1.1

HTTP/1.1 cho phép **connection reuse** (persistent connections) để giảm chi phí thiết lập TCP/TLS. Tuy nhiên trong nhiều client/server phổ biến, một connection HTTP/1.1 chỉ mang một request đang chờ response tại một thời điểm; HTTP/1.1 pipelining có tồn tại trong giao thức nhưng triển khai thực tế hạn chế và có vấn đề head-of-line trong response ordering.

Nếu client cần nhiều requests song song, nó có thể dùng **nhiều TCP connections** tới cùng origin, chịu connection pool limits và chi phí kết nối.

### HTTP/2

HTTP/2 cho phép **nhiều streams đồng thời trên một TCP/TLS connection**, nhờ multiplexing. Nhưng có:

- `SETTINGS_MAX_CONCURRENT_STREAMS`;
- Flow control ở stream/connection;
- Resource cap phía server/proxy;
- Shared TCP connection có thể chịu ảnh hưởng packet loss/transport head-of-line.

**Một TCP connection HTTP/2 không có nghĩa concurrency = 1.** Ngược lại, mở 10.000 streams không có nghĩa server có thể phục vụ 10.000 request CPU-heavy cùng lúc.

### HTTP/3

HTTP/3 dùng QUIC/UDP với streams, giảm một số dạng transport head-of-line blocking giữa streams so với HTTP/2/TCP; nhưng vẫn có limits về streams, flow control, CPU, congestion control và capacity của origin. Chuyển từ HTTP/2 sang HTTP/3 **không tự làm database nhanh hơn**.

### Connection pool và queue ở client

Ngay cả khi server chưa quá tải, HTTP client có thể chờ **connection/stream slot**. Nếu chỉ đo server handler latency, phần chờ này bị bỏ sót. Khi điều chỉnh pool, phải đo cả:

- Pool acquisition wait;
- Active/idle connections và streams;
- Connection reuse rate;
- DNS/connect/TLS time;
- Server in-flight, DB wait và 5xx/timeout.

**Tăng pool size** có thể chuyển bottleneck từ client sang server/DB, gây tail latency và lỗi cao hơn.

## 8. Little's Law: liên hệ throughput, latency và số in-flight

Trong một hệ thống ổn định với ranh giới đo nhất quán, **Little's Law** phát biểu:

\[
L=\lambda W
\]

Trong đó:

- `L`: số công việc/request **trung bình có mặt trong hệ thống** (bao gồm đang chờ queue và đang xử lý, theo boundary đã chọn);
- `λ`: tốc độ **hoàn tất dài hạn** (hoặc arrival rate trong steady state không mất requests);
- `W`: thời gian trung bình một công việc/request ở **chính hệ thống đó**.

Ví dụ:

\[
\lambda=500\ \text{req/s},\quad
W=0.2\ \text{s}
\Rightarrow L=100\ \text{requests}.
\]

Nếu throughput giữ ở 500 requests/s nhưng average latency tăng lên 0,8 s:

\[
L=500\times0.8=400\ \text{requests}.
\]

Tức là **số in-flight trung bình tăng gấp bốn** trong điều kiện steady state và cùng scope đo.

### Điều kiện dùng công thức đúng

- Hệ thống cần được quan sát trên khoảng đủ dài ở **trạng thái ổn định** (không tăng queue vô hạn).
- Arrival/throughput, in-flight và latency phải **cùng ranh giới**: không lấy RPS ở CDN chia cho server-handler latency rồi kết luận client in-flight.
- `W` trong Little's Law là **mean**, **không phải p95/p99**.
- Với requests bị timeout, cancel hay reject, cần định nghĩa rõ “rời hệ thống” và tập mẫu để các đại lượng nhất quán.
- Nếu queue đang tăng mạnh, thời điểm ngắn có `arrival rate > completion rate`; dùng công thức steady-state như đẳng thức tức thời sẽ sai.
- Công thức là **quan hệ quan sát**, không phải “tăng concurrency lên 10 lần thì throughput tự tăng 10 lần”.

### Một bảng ước lượng theo Little's Law

| Throughput ổn định | Mean latency | Mean in-flight (xấp xỉ) |
|---:|---:|---:|
| 100 req/s | 50 ms | 5 |
| 100 req/s | 500 ms | 50 |
| 500 req/s | 200 ms | 100 |
| 800 req/s | 250 ms | 200 |
| 1.000 req/s | 800 ms | 800 |

Bảng không nói 800 concurrent requests là cấu hình **tốt**. Nó chỉ mô tả một trạng thái có thể quan sát nếu hệ thống thực sự đạt throughput và latency đã nêu.

## 9. Queueing: vì sao tải tăng gần giới hạn khiến latency vọt lên?

Hãy tưởng tượng một quầy xử lý có năng lực phục vụ trung bình **100 requests/s**. Khi request đến 30/s, hàng đợi có thể nhỏ; khi đến 99/s, chỉ một đợt burst hoặc service time dao động cũng có thể khiến queue phình lên. Khi đến hơn 100/s trong thời gian dài và không có admission control, backlog sẽ tăng.

Một mô hình đơn giản **M/M/1** (Poisson arrivals, exponential service times, một server, hàng đợi không giới hạn, steady state, `λ<μ`) có:

\[
\rho=\frac{\lambda}{\mu},\qquad
W=\frac{1}{\mu-\lambda}.
\]

Nếu năng lực phục vụ `μ=100 req/s`:

| Arrival rate `λ` | Utilization `ρ` | Mean response time `W` trong M/M/1 |
|---:|---:|---:|
| 20/s | 20% | 12,5 ms |
| 60/s | 60% | 25 ms |
| 80/s | 80% | 50 ms |
| 90/s | 90% | 100 ms |
| 95/s | 95% | 200 ms |
| 99/s | 99% | 1.000 ms |

**Đây chỉ là mô hình toán học có giả định cụ thể**, không phải quy tắc dự đoán chính xác Java HTTP server hoặc PostgreSQL. Workloads thực có nhiều servers, service-time distributions, locks, caches, retries, non-Poisson traffic, load-shedding và hard limits.

Bài học định tính vẫn quan trọng: **gần capacity, dao động và queue wait có thể làm tail latency tăng mạnh trước khi throughput tăng đáng kể**.

### Service time khác response time

`Service time` là thời gian tài nguyên thực sự phục vụ một công việc theo mô hình; `response time` có thể gồm **queue wait + service time**. Một handler mất 20ms CPU nhưng queue 500ms sẽ có client latency ≥520ms (chưa tính network).

Không nên “tối ưu JSON serialization từ 5ms xuống 3ms” rồi kết luận API nhanh khi phần lớn request chờ DB connection 700ms.

## 10. Đọc biểu đồ throughput và latency cùng lúc

Ba giai đoạn tải thường thấy khi tăng offered load:

| Giai đoạn | Offered load | Completed throughput | Latency/error |
|---|---|---|---|
| **Dư năng lực** | Tăng từ thấp lên vừa | Tăng tương ứng | Thường ổn định |
| **Gần bão hòa** | Tiếp tục tăng | Tăng chậm, gần plateau | Queue, p95/p99 tăng |
| **Quá tải** | Vượt capacity | Plateau hoặc giảm | 429/503/504, timeout, reset, backlog |

**Offered load** là lượng công việc **bên phát tải muốn đưa vào**; **completed throughput** là lượng service thực sự hoàn tất. Khi hệ thống quá tải, hai số có thể khác xa nhau.

Ví dụ **dữ liệu giả định** (không phải kết quả benchmark):

| Offered RPS | Completed RPS | p95 latency | Error rate |
|---:|---:|---:|---:|
| 100 | 100 | 45 ms | 0% |
| 300 | 299 | 60 ms | 0,3% |
| 500 | 497 | 110 ms | 0,6% |
| 650 | 590 | 680 ms | 9,2% |
| 800 | 575 | 1.800 ms | 28,1% |

Không kết luận hệ thống “chịu được 800 RPS” chỉ vì tool đã **phát** 800 RPS. Khi đặt SLO, năng lực dùng được phải thỏa **latency, error rate và resource headroom** trong load shape đại diện.

## 11. Cache, compression, content negotiation và redirects thay đổi cả latency lẫn throughput

HTTP cho phép nhiều cách giảm số lần gọi origin hoặc giảm lượng dữ liệu truyền. Mỗi cơ chế tối ưu một loại chi phí khác nhau.

### Cache hit làm giảm origin work

```text
Client ──GET──> CDN/cache ──?──> Origin
                  │
             fresh hit
                  │
Client <──200──────┘
```

Khi response có thể tái sử dụng hợp lệ theo `Cache-Control`, `Vary` và cache key, CDN/browser có thể trả từ cache mà không đi tới origin. Khi đó:

- **Client latency** có thể giảm;
- **Origin RPS** có thể giảm mạnh;
- **Edge RPS** vẫn cao, thậm chí cao hơn nhờ cache;
- Thông lượng toàn hệ thống ở edge **không đồng nghĩa** năng lực origin;
- Cache miss và revalidation tạo latency distribution khác cache hit.

Vì vậy khi so sánh trước/sau bật CDN, phải tách **cache hit rate, origin request rate và client-perceived latency**. Không lấy origin RPS thấp làm bằng chứng ít người dùng.

### Conditional GET và `304 Not Modified`

```http
GET /products/SKU-42 HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"
Accept: application/json
```

Nếu representation chưa đổi, server có thể trả `304 Not Modified`, không có body mới. Nó giảm **response bytes** nhưng request vẫn cần tới nơi kiểm tra validator (hoặc cache có cơ chế phù hợp). Không coi `304` như lỗi vì thiếu JSON body.

Một `304` có thể giúp bandwidth nhưng vẫn tạo origin work nếu server phải query dữ liệu đắt tiền để xác định ETag; cần đo đúng implementation.

### Content negotiation và nén

- `Accept: application/json` so với `Accept: text/csv` có thể dẫn tới representation khác kích thước/chi phí.
- `Accept-Encoding: gzip, br` có thể giảm bytes truyền nhưng tăng CPU nén và giải nén.
- `Content-Type` xác định cách parse body; XML/JSON/binary có chi phí xử lý khác nhau.
- `Transfer-Encoding: chunked` ở HTTP/1.1 là cách framing, **không phải nén**.
- HTTP/2 và HTTP/3 có framing riêng, nên không coi `Transfer-Encoding: chunked` là cách truyền body bắt buộc ở mọi version.

Nếu response JSON 10 MB được nén còn 1 MB, **wire throughput thấp hơn** không có nghĩa service xử lý nhanh hơn nếu serialization, compression hoặc client parse trở thành bottleneck.

### Redirect chain

```text
GET /products      → 301 /v2/products
GET /v2/products   → 307 /region/products
GET /region/products → 200 JSON
```

Một thao tác người dùng có thể gồm **3 HTTP requests**. Hãy phân biệt:

- **HTTP RPS** đếm từng redirect exchange;
- **User operation throughput** đếm một thao tác logic;
- **Total client latency** gồm redirect, network và body ở bước cuối;
- **Request timeout per attempt** không tự là deadline end-to-end qua chain.

Đo `num_redirects` và URL cuối khi dùng công cụ HTTP. Nếu redirect đổi origin, không tự chuyển credential/token khi không được phép.

## 12. Timeout, cancel và retry làm méo quan sát hiệu năng

Khi tải tăng, caller có thể timeout vì queue và tail latency. Không nên phân tích các lỗi này như **một response HTTP status** nếu client chưa nhận status từ server.

| Tín hiệu | Loại | Ý nghĩa đúng |
|---|---|---|
| Java `HttpTimeoutException` | Client/local exception | Client không nhận đủ kết quả theo hạn của request |
| Fetch `AbortError`/`TimeoutError` | Caller abort hoặc timeout theo signal | Caller ngừng chờ; server có thể vẫn chạy |
| `curl exit 28` | Công cụ timeout | Không tự là HTTP 408/504 |
| HTTP `408 Request Timeout` | Response từ server/proxy | Server chưa nhận đủ request message đúng hạn |
| HTTP `429 Too Many Requests` | Response HTTP | Rate-limit/admission policy, có thể kèm Retry-After |
| HTTP `503 Service Unavailable` | Response HTTP | Tạm không sẵn sàng/overload/bảo trì theo semantics |
| HTTP `504 Gateway Timeout` | Response HTTP | Gateway/proxy không nhận upstream response cần thiết đúng hạn |
| `200 OK` rồi body thiếu/reset | Status đã tới, response không hoàn chỉnh | Không tính transfer thành công chỉ vì có headers |

### Retry tăng offered load

Một user gửi một GET. Nếu client retry 2 lần, gateway retry upstream thêm 2 lần, backend có thể thấy nhiều requests hơn operation ban đầu. Trong tình huống xấu, retries **khuếch đại traffic** ở nơi vốn đang quá tải.

Dùng:

- **Overall deadline** chung cho thao tác;
- Số attempt tối đa và **retry budget**;
- Exponential backoff + jitter;
- Circuit breaker/admission control để không tạo storm;
- Không retry mù với `POST` có side effects nếu không có idempotency contract.

### Cancellation không tự giải phóng server ngay

Một Java client `future.cancel(true)` hoặc browser `controller.abort()` có thể ngừng chờ, nhưng server đang chạy DB query có thể không nhận tín hiệu hoặc chưa thể dừng. Do đó metric **client in-flight** có thể giảm ngay trong khi **server active work** vẫn cao. Phải đo **cả hai phía** và quản lý resource cleanup.

### Timeout làm p99 trông “tốt” một cách sai lệch

Giả sử trước khi chỉnh timeout có 1.000 requests với một số response 4 giây. Sau khi giảm timeout xuống 1 giây, nhóm chậm bị loại khỏi histogram **chỉ gồm requests thành công**. p99 thành công có thể giảm, nhưng tỷ lệ timeout tăng mạnh và nhiều thao tác bị bỏ lỡ.

Không tuyên bố tối ưu thành công chỉ từ p99 của **survivors**. Báo cáo đồng thời:

- p50/p95/p99 của những mẫu được quan sát;
- Success, timeout, 429/503/504 counts;
- Offered rate và completed rate;
- In-flight/queue depth;
- Ghi rõ **requests timeout/cancel có được đưa vào mẫu latency** hay không.

## 13. Backpressure, admission control và giới hạn đồng thời

Khi hệ thống bão hòa, nhận thêm vô hạn requests có thể làm tất cả chậm hơn. **Backpressure/admission control** giúp giới hạn công việc đang mở.

Một phương án:

```text
Incoming request
    |
    v
Check route/tenant quota & concurrency permit
    |
    +-- Không đủ permit --> 429 hoặc 503 theo policy
    |
    +-- Có permit --> xử lý có deadline
                         |
                    release permit
                         |
                    HTTP response
```

### Semaphore và bounded queues

Giới hạn **8 handlers đang làm việc** có thể thực hiện bằng `Semaphore(8)`; khi hết slot, trả response `429` hoặc `503` theo contract thay vì giữ queue vô hạn.

Nhưng nhớ rằng:

- Limit số handler **không tự giới hạn** số requests chờ ở web server executor/connection pool phía trước.
- Một semaphore chỉ hạn chế pha mà nó bao quanh; DB pool, CPU và network có caps riêng.
- Nếu permit chỉ được release ở nhánh thành công mà quên `finally`, service sẽ dần tự cạn capacity.
- Một `ThreadPoolExecutor` có queue không giới hạn có thể vẫn nhận vô hạn tasks trước khi chạm semaphore trong handler.
- HTTP/2 stream limit và application concurrency limit là các tầng khác nhau.
- Phải cân bằng fairness giữa tenants, priorities và chi phí request.

### Khi nào trả 429, khi nào 503?

- **`429 Too Many Requests`:** phù hợp khi vượt **quota/rate-limit** của caller/tenant/resource policy.
- **`503 Service Unavailable`:** phù hợp khi service tạm không đủ năng lực xử lý, quá tải/bảo trì.
- Có thể dùng `Retry-After` khi contract và tình huống phù hợp; không phải một phương thuốc cho infinite retry.
- `504` do gateway timeout **khác** việc origin từ chối admission trước khi gọi downstream.

Không dùng `200 OK` giả khi thực tế request không được xử lý; điều đó làm metric success giả và gây lỗi ứng dụng.

## 14. SLO: “nhanh” phải gắn với ngưỡng và đối tượng

Một SLO minh họa cho `GET /catalog/items`:

> Trong một cửa sổ 28 ngày, ít nhất 99% HTTP requests hợp lệ được hoàn tất thành công với latency phía edge không quá 300 ms, theo định nghĩa đo rõ ràng.

Cần giải thích:

- **Đơn vị đo:** requests, không phải “người dùng”;
- **Population:** endpoint, tenants, vùng địa lý, các status được tính;
- **Boundary:** edge nhận request → gửi đủ body, hay client received/parsed;
- **Success criteria:** HTTP 2xx/3xx? `304`? business state?;
- **Deadline:** 300 ms tính theo đồng hồ nào;
- **Error budget:** phần requests không đạt có được tính hay không;
- **Measurement period:** ngày, tuần, 28 ngày;
- **Synthetic vs real traffic:** lab benchmark có đại diện production không.

### “99% nhanh” khác “p99 theo một tập mẫu”

Nếu SLO định nghĩa requests **thành công và ≤300ms**, một request timeout 301ms thường không đạt SLO. Chỉ lấy p99 latency trong **successful responses** có thể bỏ mất nhóm lỗi. Do đó metric **good event / total eligible event** thường phản ánh SLO rõ hơn so với một percentile đứng riêng lẻ.

### Đọc p95/p99 với số mẫu nhỏ

Trong 100 requests, p99 theo nearest-rank là giá trị ở khoảng vị trí 99 sau khi sort. Một request chậm bất thường có thể làm p99 dao động lớn. So sánh p99 giữa những khoảng chỉ có vài chục samples không đủ ổn định. Cần xem **sample count, histogram bucket resolution và confidence** trước khi ra quyết định.

## 15. Instrumentation: đo đúng ranh giới tại client, gateway, server

Một trace minh họa:

```text
Client total                     340 ms
├─ connection acquisition         30 ms
├─ DNS/TCP/TLS                     45 ms
├─ request upload                  5 ms
├─ gateway wait + upstream       200 ms
│  ├─ gateway queue               20 ms
│  ├─ application handler        160 ms
│  │  ├─ DB                        95 ms
│  │  ├─ downstream HTTP           40 ms
│  │  └─ local compute             25 ms
│  └─ other overhead              20 ms
├─ response body read             35 ms
└─ parse/validate                 25 ms
```

Đây là sơ đồ **giả định với các phần không chồng nhau để minh họa**; trace thực có spans lồng/đồng thời, nên **không cộng bừa mọi span duration**. Span DB 95 ms đã nằm **bên trong** handler 160 ms, không cộng thêm vào tổng 340ms.

### Các metrics nên có

| Nhóm | Metric | Vì sao cần |
|---|---|---|
| Traffic | `http_requests_started_total` | Lưu lượng vào |
| Traffic | `http_requests_completed_total` | Lưu lượng hoàn tất |
| Errors | `http_responses_by_status` | Phân biệt 2xx/3xx/4xx/5xx |
| Errors | `caller_timeouts_total` | Request không nhận phản hồi đúng hạn |
| Errors | `body_incomplete_total` | Có status nhưng body không hoàn chỉnh |
| Latency | `http_request_duration_seconds` (histogram) | p50/p95/p99 và phân phối |
| Latency | `gateway_queue_duration_seconds` | Tải xếp hàng trước handler |
| Latency | `db_pool_wait_seconds` | Chờ DB connection |
| Concurrency | `http_in_flight_requests` | Active requests trong boundary |
| Concurrency | `executor_queue_depth` | Backlog chưa vào handler |
| Capacity | `cpu_utilization`, `gc_pause` | CPU/GC saturation |
| Capacity | `db_pool_active`, `db_pool_waiters` | DB có là nút thắt? |
| Network | `response_body_bytes`, `network_errors` | Bandwidth, incomplete transfer |
| Retries | `attempts_per_operation` | Retry amplification |
| Cache | `cache_hits_total`/`cache_misses_total` | Edge/origin work khác nhau |

### Đặt label có kỷ luật

Các time series labels thường phù hợp: **route template** (`/items/{id}`), method, status class, service và cluster. **Không đưa user ID, request ID hoặc toàn URL chứa query** làm nhãn histogram vì cardinality có thể tăng vô hạn và làm hệ thống metrics quá tải.

Với tracing/log cần correlation ID riêng. Không log raw `Authorization`, cookies, tokens, card numbers hay payload nhạy cảm để đổi lấy observability.

### Ví dụ phân biệt edge và origin

```text
Edge:
  requests/s = 5000
  cache_hit_rate = 80%

Origin:
  requests/s ≈ 1000 (nếu cache hit loại bỏ origin call)
```

Đây chỉ là phép ước tính với giả định mỗi cache miss đi đến origin một lần và không có revalidation, retry, prefetch hoặc coalescing. Thực tế cần đo **request counts ở cả hai nơi**, không chỉ tính suy từ hit rate.

## 16. Thử tải kiểu closed-loop và open-loop

Hai cách tạo tải có thể cho kết luận rất khác.

### Closed-loop: client chờ xong mới gửi tiếp

```text
Client A: SEND → WAIT RESPONSE → THINK/DELAY → SEND tiếp
Client B: SEND → WAIT RESPONSE → THINK/DELAY → SEND tiếp
...
```

Với `N` client workers đồng thời, mỗi worker tạo request mới **sau khi request trước kết thúc**, một hệ thống chậm sẽ khiến **arrival rate tự giảm** vì các workers đang bận chờ.

Trong điều kiện đơn giản với `N` workers, think time `Z` và average response time `R`:

\[
X \approx \frac{N}{R+Z}
\]

Đây là quan hệ tương tác ở steady state cùng boundary đo; nếu `Z=0` và `N=20`, khi latency tăng từ 0,1 s lên 1 s, throughput generator có thể giảm từ khoảng 200 xuống 20 requests/s.

Điều này có thể **che dấu overload**: server càng chậm, tool càng gửi ít traffic.

### Open-loop: mục tiêu arrival rate độc lập với hoàn tất

```text
Scheduler: 100 requests/s
t=0ms SEND
t=10ms SEND
t=20ms SEND
...
Ngay cả khi request trước chưa hoàn thành
```

Open-loop hữu ích khi mô phỏng arrival rate từ bên ngoài **không tự giảm vì service chậm**. Tuy nhiên generator phải có **giới hạn in-flight/queue** và chính sách rõ khi không kịp phát tải; nếu không, chính tool load test bị quá tải và kết quả vô nghĩa.

### Coordinated omission

**Coordinated omission** xảy ra khi bộ tạo tải **ngừng hoặc giảm gửi samples đúng vào những lúc service bị chậm**, khiến những khoảng stall không được phản ánh đầy đủ trong latency distribution so với lịch arrival mong muốn.

Ví dụ closed-loop một worker định “mỗi 100ms gửi một request”, nhưng thực tế chờ response 3 giây trước khi gửi tiếp. Trong 3 giây stall, nhiều arrivals theo lịch đã **không được phát**, nên histogram chỉ thấy một sample 3 giây thay vì tác động mà người dùng đến theo lịch phải chịu.

Đừng nói mọi closed-loop test đều sai: nó mô phỏng đúng một lớp **interactive clients chờ rồi mới làm tiếp**. Nhưng nếu SLO cần mô phỏng tải arrival độc lập, phải dùng workload model phù hợp và báo cáo **scheduled rate, achieved rate, dropped launches, in-flight và latency**.

## 17. Quy trình benchmark có thể tái lập và an toàn

Không thử khả năng chịu tải lên API public hoặc hệ thống production mà bạn không được phép. Dùng **localhost hoặc staging đã được cấp quyền**, giới hạn tốc độ, thời gian, dữ liệu và concurrency. Bài học không cần DDoS/đánh sập dịch vụ để thấy queueing.

Một quy trình có kiểm soát:

1. **Xác định mục tiêu:** ví dụ đo `GET /work` trả 1 KiB, không side effects.
2. **Xác định boundary:** client total elapsed gồm full body, server active handlers và 503.
3. **Warm-up có giới hạn:** để JIT/cache/connection pools ổn định nhưng không tính lẫn warm-up với phần chính.
4. **Giữ môi trường nhất quán:** cùng máy/network/CPU limit, Java version, HTTP version và response size.
5. **Chọn cấp độ tải nhỏ:** ví dụ 1, 2, 4, 8, 12 client workers, mỗi cấp không quá vài chục requests.
6. **Đo throughput hoàn tất, p50/p95/p99, error rate và active/queue**, không chỉ thời gian tổng của script.
7. **Lặp lại thí nghiệm**, ghi thời điểm và số mẫu; tránh tin một lần chạy bị ảnh hưởng bởi máy đang cập nhật hệ điều hành.
8. **Dừng ngay** khi có dấu hiệu ảnh hưởng dịch vụ/máy, rate limit, resource exhaustion hoặc vượt phạm vi được phép.
9. **Thử phiên bản HTTP/response size/cache hit** chỉ khi môi trường cho phép và có cách so sánh tương đương.
10. **Ghi giới hạn của mô hình:** loopback/localhost không đại diện latency Internet, TLS, CDN hoặc hàng triệu users.

### Tối ưu một nút thắt mỗi lần

Nếu DB pool wait lớn nhưng CPU idle, thêm CPU không nhất thiết cải thiện. Nếu client connection pool chờ lâu nhưng server khỏe, có thể cần xem cấu hình HTTP transport. Nếu bandwidth saturated và JSON body lớn, có thể xem pagination, compression hoặc cache. Hãy đặt **giả thuyết đo được**, thay đổi một yếu tố rồi đo lại.

## 18. `curl`: đo DNS, connect, TLS, TTFB và tổng thời gian

`curl` có thể in các thời gian **cộng dồn từ mốc bắt đầu transfer của curl** qua `--write-out`:

```bash
curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 5 \
  --output /dev/null \
  --write-out 'http=%{http_code} exit=%{exitcode}\nlookup=%{time_namelookup}s\nconnect=%{time_connect}s\ntls=%{time_appconnect}s\npretransfer=%{time_pretransfer}s\nttfb=%{time_starttransfer}s\ntotal=%{time_total}s\nbytes=%{size_download} speed=%{speed_download}B/s redirects=%{num_redirects}\n' \
  'http://127.0.0.1:8097/work?delayMs=200&bytes=1024'
```

Trên **Windows PowerShell**, dùng `curl.exe` thay vì alias `curl` có thể trỏ tới `Invoke-WebRequest`; đầu ra file bỏ đi có thể dùng `--output NUL`. Ở Bash, `/dev/null` là đích bỏ dữ liệu. `--write-out` hỗ trợ các biến tùy phiên bản curl; xem manpage của curl đang dùng nếu biến nào không xuất hiện.

### Đọc đúng các biến

| Biến curl | Đọc như thế nào |
|---|---|
| `time_namelookup` | Thời gian tới khi name resolution hoàn tất |
| `time_connect` | Thời gian tới khi thiết lập kết nối tới remote hoàn tất |
| `time_appconnect` | Thời gian tới khi TLS/SSL handshake hoàn tất nếu có |
| `time_pretransfer` | Thời gian tới khi transfer sẵn sàng bắt đầu |
| `time_starttransfer` | Thời gian tới khi nhận byte đầu response; thường dùng gần với TTFB trong cách đo curl |
| `time_total` | Tổng thời gian của transfer do curl đo |
| `size_download` | Số bytes body download theo thống kê của curl |
| `speed_download` | Tốc độ download trung bình theo thống kê của curl |
| `http_code` | HTTP status cuối nếu có response |
| `exitcode` | Exit code của curl, **không phải HTTP status** |
| `num_redirects` | Số redirect curl đã thực sự theo |

Các `time_...` là **mốc cộng dồn**, không phải các pha riêng cần cộng lại. Ví dụ muốn ước lượng khoảng `TTFB → total`, lấy `time_total - time_starttransfer`, không cộng `time_starttransfer + time_total`.

### TTFB cao có thể do nhiều nguyên nhân

Nếu `time_starttransfer=0.800s`, có thể request chậm vì:

- DNS/connect/TLS;
- Proxy queue/connection acquisition;
- Backend CPU/DB/lock;
- Cache miss;
- Network RTT giữa hop;
- Server chưa flush headers;
- Redirect chain (theo cách các biến curl được báo cáo).

**Không suy ngay “DB chậm 800ms” chỉ từ curl.** Ghép client timing với gateway access logs, server handler spans và DB metrics.

### Một request `curl` không phải load test

Lặp lại một lệnh curl vài lần chỉ cho **mẫu latency của một client**. Nó không mô phỏng hàng nghìn arrival streams hoặc đầy đủ concurrency. Curl `--parallel` có thể gửi nhiều transfers trong một invocation nhưng phải kiểm soát `--parallel-max` và lượng targets được phép; phần sau dùng Java client giới hạn workers để dễ giải thích.

## 19. Java 17 HttpServer: đo active requests và giới hạn concurrency

Để quan sát bằng số thật trên máy của mình, tạo một HTTP server nhỏ chỉ bind `127.0.0.1:8097`. Server có:

- `GET /work?delayMs=200&bytes=1024`: giả lập công việc mất 200 ms và trả 1 KiB body.
- `GET /metrics`: số requests bắt đầu, đã trả thành công, bị từ chối, lỗi, active và peak active.
- Giới hạn **8 active work handlers** bằng `Semaphore`; khi không có slot, trả `503` theo **policy của bài thử**, không đợi vô hạn.
- `GET /`: một trang HTML nhỏ để có thể chạy JavaScript Fetch từ cùng origin trong DevTools.

Demo không có business side effects và không cần mạng Internet. Lưu vào `HttpPerformanceDemo.java` (JDK 17+):

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.LongAdder;

public final class HttpPerformanceDemo {
    private static final Semaphore WORK_SLOTS = new Semaphore(8);
    private static final AtomicInteger ACTIVE = new AtomicInteger();
    private static final AtomicInteger PEAK_ACTIVE = new AtomicInteger();

    private static final LongAdder STARTED = new LongAdder();
    private static final LongAdder SUCCEEDED = new LongAdder();
    private static final LongAdder REJECTED = new LongAdder();
    private static final LongAdder FAILED = new LongAdder();
    private static final LongAdder SUCCESS_NANOS = new LongAdder();

    private static long parameter(
            URI uri, String name, long fallback) {
        String query = uri.getRawQuery();
        if (query == null) return fallback;

        for (String pair : query.split("&")) {
            String[] parts = pair.split("=", 2);
            if (parts.length == 2 && name.equals(parts[0])) {
                return Long.parseLong(parts[1]);
            }
        }
        return fallback;
    }

    private static void write(
            HttpExchange exchange,
            int status,
            String contentType,
            byte[] body) throws IOException {
        exchange.getResponseHeaders().set(
            "Content-Type", contentType
        );
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );
        exchange.sendResponseHeaders(status, body.length);

        try (var stream = exchange.getResponseBody()) {
            stream.write(body);
        }
    }

    private static void sendText(
            HttpExchange x, int status, String text)
            throws IOException {
        write(x, status, "text/plain; charset=utf-8",
            text.getBytes(StandardCharsets.UTF_8));
    }

    private static void work(HttpExchange x) {
        STARTED.increment();
        long startedAt = System.nanoTime();
        boolean acquired = false;

        try {
            if (!"GET".equals(x.getRequestMethod())) {
                sendText(x, 405, "GET required");
                return;
            }

            final long delayMs;
            final long bytes;

            try {
                delayMs = parameter(
                    x.getRequestURI(), "delayMs", 200
                );
                bytes = parameter(
                    x.getRequestURI(), "bytes", 1024
                );
            } catch (NumberFormatException badValue) {
                sendText(x, 400, "Invalid query integer");
                return;
            }

            if (delayMs < 0 || delayMs > 2000
                    || bytes < 1 || bytes > 8192) {
                sendText(x, 400, "Out of range");
                return;
            }

            acquired = WORK_SLOTS.tryAcquire();
            if (!acquired) {
                REJECTED.increment();
                x.getResponseHeaders().set(
                    "Retry-After", "1"
                );
                sendText(x, 503, "No active work slot");
                return;
            }

            int current = ACTIVE.incrementAndGet();
            PEAK_ACTIVE.accumulateAndGet(current, Math::max);

            // Một phép "work" giả lập: thời gian ngủ không
            // sử dụng CPU nhiều, khác workload CPU-bound.
            Thread.sleep(delayMs);

            byte[] body = new byte[(int) bytes];
            Arrays.fill(body, (byte) 'x');
            write(x, 200, "application/octet-stream", body);

            // Gửi xong tới API transport chưa chắc client
            // cuối đã đọc/validate, nhưng server write không lỗi.
            SUCCESS_NANOS.add(
                System.nanoTime() - startedAt
            );
            SUCCEEDED.increment();

        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            FAILED.increment();
            try {
                sendText(x, 503, "Work interrupted");
            } catch (IOException ignored) {
                // Có thể client đã ngắt connection.
            }
        } catch (IOException e) {
            FAILED.increment();
            System.err.println(
                "HTTP write failed: "
                + e.getClass().getSimpleName()
            );
        } finally {
            if (acquired) {
                ACTIVE.decrementAndGet();
                WORK_SLOTS.release();
            }
            x.close();
        }
    }

    private static void metrics(HttpExchange x)
            throws IOException {
        if (!"GET".equals(x.getRequestMethod())) {
            sendText(x, 405, "GET required");
            return;
        }

        long success = SUCCEEDED.sum();
        double avgMs = success == 0
            ? 0.0
            : (SUCCESS_NANOS.sum() / 1_000_000.0) / success;

        String body = "{"
            + "\"started\":" + STARTED.sum() + ","
            + "\"succeeded\":" + success + ","
            + "\"rejected\":" + REJECTED.sum() + ","
            + "\"failed\":" + FAILED.sum() + ","
            + "\"active\":" + ACTIVE.get() + ","
            + "\"peakActive\":" + PEAK_ACTIVE.get() + ","
            + "\"avgServerHandlerMs\":"
            + String.format(Locale.ROOT, "%.3f", avgMs)
            + "}";

        write(x, 200, "application/json",
            body.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args)
            throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8097), 0
        );

        server.createContext("/work", HttpPerformanceDemo::work);

        server.createContext("/metrics", exchange -> {
            try {
                metrics(exchange);
            } finally {
                exchange.close();
            }
        });

        server.createContext("/", exchange -> {
            try {
                if (!"/".equals(
                        exchange.getRequestURI().getPath())) {
                    sendText(exchange, 404, "Not found");
                    return;
                }

                String html = "<!doctype html>"
                    + "<meta charset='utf-8'>"
                    + "<title>HTTP performance demo</title>"
                    + "<h1>HTTP Performance Demo</h1>"
                    + "<p>Open DevTools Console to run "
                    + "the Fetch example.</p>";

                write(exchange, 200,
                    "text/html; charset=utf-8",
                    html.getBytes(StandardCharsets.UTF_8));
            } finally {
                exchange.close();
            }
        });

        // Mục đích là demo; fixed thread pool có hàng đợi
        // executor không giới hạn theo workload policy.
        server.setExecutor(Executors.newFixedThreadPool(16));
        server.start();
        System.out.println(
            "Demo on http://127.0.0.1:8097/"
        );
        // Dừng bằng Ctrl+C.
    }
}
```

### Chạy server

Ở terminal A:

```bash
java --add-modules jdk.httpserver HttpPerformanceDemo.java
```

Ở terminal B:

```bash
curl --silent --show-error \
  'http://127.0.0.1:8097/work?delayMs=200&bytes=1024' \
  --output /dev/null \
  --write-out 'status=%{http_code} total=%{time_total}s bytes=%{size_download}\n'

curl --silent --show-error \
  'http://127.0.0.1:8097/metrics'
```

**Kỳ vọng:** một GET `/work` có khoảng 200ms phần ngủ trên server, cộng network/queue/transfer overhead. `/metrics` cho biết một số counter và peakActive. Không có bảo đảm client total luôn chính xác 200ms; thread scheduling và load trên máy cũng làm thay đổi.

### Hai giới hạn quan trọng của demo

1. `ACTIVE` chỉ đếm requests đã **lấy được `WORK_SLOTS` và vào đoạn work**. Nó **không gồm** request đang chờ web server executor, socket accept backlog, client connection pool hay network. Vì vậy `peakActive≤8` không chứng minh tổng in-flight toàn hệ thống ≤8.
2. `Executors.newFixedThreadPool(16)` có queue executor không giới hạn theo số lượng tasks chờ; ở tải lớn, requests có thể bị xếp hàng **trước khi vào semaphore** và vẫn bị trễ. Production cần bounded queues/admission ở các tầng thích hợp.

Ngoài ra:

- Server dùng HTTP server của JDK để minh họa; không có TLS, CDN hay DB.
- `Thread.sleep` mô phỏng **waiting workload**, không phải công việc ăn CPU 200ms. Kết quả không dự đoán capacity cho JSON serialization, crypto hay truy vấn thật.
- `avgServerHandlerMs` chỉ tính các `/work` mà server write xong không ném lỗi, **không có p95/p99** và không gồm client pool wait; không dùng nó làm client SLO.
- `started` có thể khác `succeeded + rejected + failed` trong lúc requests vẫn active, hoặc nếu có lỗi validation/405 (những request này không được tính vào ba counter kia). Cần định nghĩa counters rõ.
- Server không có auth/rate limit, không cho truy cập từ bên ngoài loopback. Không đưa code này vào production.
- Cấu hình `Retry-After: 1` trên `503` là policy demo; không nên để client retry vô hạn.

## 20. Java 17 HttpClient: thử 40 requests với 1–8 workers

Đây là **thử tải nhỏ, có giới hạn và không có side effect**. Client dùng một `HttpClient`, thread pool với số workers nhất định; mỗi worker xử lý một HTTP request tại một thời điểm. Đường `/work` chạy trên loopback như phần trước.

Lưu `BoundedHttpLoadDemo.java`:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class BoundedHttpLoadDemo {
    private record Result(
        int status, long elapsedNanos,
        int bodyBytes, String error
    ) {
        boolean successful() {
            return error == null
                && status == 200
                && bodyBytes == 1024;
        }
    }

    static double percentileMs(
            List<Long> sortedSamples, double q) {
        if (sortedSamples.isEmpty()) return Double.NaN;

        int index = Math.max(0,
            (int) Math.ceil(q * sortedSamples.size()) - 1
        );
        return sortedSamples.get(index) / 1_000_000.0;
    }

    public static void main(String[] args)
            throws Exception {
        int workers = args.length == 0
            ? 4
            : Integer.parseInt(args[0]);

        if (workers < 1 || workers > 8) {
            throw new IllegalArgumentException(
                "Worker count must be 1..8"
            );
        }

        final int totalRequests = 40;
        final URI endpoint = URI.create(
            "http://127.0.0.1:8097/work?delayMs=200&bytes=1024"
        );

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        ExecutorService pool =
            Executors.newFixedThreadPool(workers);
        CountDownLatch startGate = new CountDownLatch(1);
        List<Future<Result>> tasks = new ArrayList<>();

        for (int i = 0; i < totalRequests; i++) {
            Callable<Result> task = () -> {
                startGate.await();
                long started = System.nanoTime();

                HttpRequest request = HttpRequest.newBuilder()
                    .uri(endpoint)
                    .timeout(Duration.ofSeconds(3))
                    .GET()
                    .build();

                try {
                    HttpResponse<byte[]> response =
                        client.send(
                            request,
                            HttpResponse.BodyHandlers.ofByteArray()
                        );

                    return new Result(
                        response.statusCode(),
                        System.nanoTime() - started,
                        response.body().length,
                        null
                    );
                } catch (IOException e) {
                    return new Result(
                        0,
                        System.nanoTime() - started,
                        0,
                        e.getClass().getSimpleName()
                    );
                }
            };

            tasks.add(pool.submit(task));
        }

        long runStarted = System.nanoTime();
        startGate.countDown();

        List<Result> results = new ArrayList<>();
        for (Future<Result> task : tasks) {
            results.add(task.get());
        }

        double elapsedSeconds =
            (System.nanoTime() - runStarted) / 1_000_000_000.0;
        pool.shutdown();

        int successCount = 0;
        int httpResponses = 0;
        int rejected503 = 0;
        int localErrors = 0;
        List<Long> successfulLatencies = new ArrayList<>();

        for (Result result : results) {
            if (result.status() > 0) httpResponses++;
            if (result.status() == 503) rejected503++;
            if (result.error() != null) localErrors++;

            if (result.successful()) {
                successCount++;
                successfulLatencies.add(
                    result.elapsedNanos()
                );
            }
        }

        Collections.sort(successfulLatencies);

        System.out.printf(Locale.ROOT,
            "workers=%d requests=%d elapsed=%.3fs%n",
            workers, totalRequests, elapsedSeconds
        );
        System.out.printf(Locale.ROOT,
            "HTTP-responses/s=%.1f success/s=%.1f%n",
            httpResponses / elapsedSeconds,
            successCount / elapsedSeconds
        );
        System.out.printf(Locale.ROOT,
            "success=%d rejected503=%d localErrors=%d%n",
            successCount, rejected503, localErrors
        );
        System.out.printf(Locale.ROOT,
            "p50=%.1fms p95=%.1fms p99=%.1fms "
                + "(successful only, n=%d)%n",
            percentileMs(successfulLatencies, 0.50),
            percentileMs(successfulLatencies, 0.95),
            percentileMs(successfulLatencies, 0.99),
            successfulLatencies.size()
        );
    }
}
```

### Chạy với các mức concurrency nhỏ

Giữ server của mục 19 đang chạy. Trong terminal B:

```bash
java BoundedHttpLoadDemo.java 1
java BoundedHttpLoadDemo.java 2
java BoundedHttpLoadDemo.java 4
java BoundedHttpLoadDemo.java 8
```

Xem server metrics sau mỗi lần:

```bash
curl --silent --show-error \
  'http://127.0.0.1:8097/metrics'
```

**Quan sát mong đợi, không phải kết quả đã chạy sẵn:**

- `workers=1`: thường mỗi lần một HTTP request; tổng 40 lần ngủ ~200ms nên thời gian chạy có thể trên 8 giây.
- `workers=2`: có thể giảm tổng thời gian so với 1 nếu server đủ capacity.
- `workers=4` và `workers=8`: có thể đạt completed RPS cao hơn cho workload chủ yếu chờ, cho tới khi gặp giới hạn.
- `peakActive` của server không vượt 8 do semaphore, nhưng **không nhất thiết bằng workers** vì request scheduling, connection setup và timing.
- Nếu server bị quá tải/hết permit, `503` có thể xuất hiện; đó là **thất bại admission**, không phải một success nhanh.

### Các giới hạn đo rất quan trọng

**Đây là closed-loop test**: số Java worker threads đang xử lý HTTP calls tối đa bằng `workers`. Requests khác có thể nằm trong **queue của ExecutorService client**, đợi thread rảnh.

Do đó `elapsedNanos` của từng `Result` đo từ lúc task **bắt đầu request trên worker thread**, **không tính thời gian task đợi trong queue client**. Trong khi đó `elapsedSeconds` tổng chạy có tính thời gian cho toàn bộ 40 tasks. Không đem per-request latencies đó gắn nhãn “end-user operation latency bao gồm client queue”.

- `p50/p95/p99` trong code chỉ tính **thành công có body đủ 1024 byte**. Cần xem `503`/local errors riêng; không gọi p99 này là percentile của tất cả offered requests.
- `HttpClient` có thể tái sử dụng connection; warm-up/connection reuse làm các vòng khác nhau.
- Java HttpServer loopback thông thường không mô phỏng Internet latency, TLS, CDN, HTTP/2 hoặc HTTP/3.
- Bộ tạo tải 40 requests quá ít để kết luận p99 production; cần số mẫu lớn hơn và phương pháp thống kê phù hợp nếu đo thật.
- `CountDownLatch` giảm độ lệch giữa các worker bắt đầu, nhưng **không khiến 40 requests phát ra đồng thời** khi chỉ có 1–8 workers.
- Không chạy nhiều bản client chồng nhau ngoài dự định, và không sửa endpoint sang dịch vụ thật khi chưa được phép load-test.

## 21. JavaScript Fetch: đo full-body latency với concurrency giới hạn

Mở `http://127.0.0.1:8097/` trong browser khi server Java của mục 19 đang chạy. Trang HTML tối giản này cùng origin với `/work`, nên ví dụ Fetch có thể được thử trong DevTools Console **mà không vướng cross-origin CORS**.

Code sử dụng **4 JavaScript workers** và tối đa **24 GET** tới endpoint localhost. Mỗi worker chỉ gửi request tiếp theo **sau khi đọc đủ body** của request trước. Không dùng `setInterval` để tạo hàng trăm requests chồng nhau.

```javascript
async function probeHttpPerformance({
  concurrency = 4,
  totalRequests = 24,
  delayMs = 200
} = {}) {
  if (!Number.isInteger(concurrency) ||
      concurrency < 1 || concurrency > 8 ||
      !Number.isInteger(totalRequests) ||
      totalRequests < 1 || totalRequests > 40 ||
      !Number.isInteger(delayMs) ||
      delayMs < 0 || delayMs > 2000) {
    throw new Error("Probe values outside safe demo limits");
  }

  const url = "/work?delayMs=" + delayMs + "&bytes=1024";
  const measurements = [];
  let next = 0;
  const allStarted = performance.now();

  async function worker() {
    while (true) {
      const index = next++;
      if (index >= totalRequests) return;

      const started = performance.now();
      try {
        const response = await fetch(url, {
          method: "GET",
          cache: "no-store",
          signal: AbortSignal.timeout(3000)
        });

        // Phải đọc đủ body mới tính HTTP exchange xong.
        const bytes = (await response.arrayBuffer()).byteLength;
        const elapsedMs = performance.now() - started;

        measurements.push({
          index,
          status: response.status,
          bytes,
          latencyMs: elapsedMs,
          success: response.status === 200 && bytes === 1024
        });
      } catch (error) {
        measurements.push({
          index,
          status: null,
          bytes: 0,
          latencyMs: performance.now() - started,
          success: false,
          error: String(error?.name ?? error)
        });
      }
    }
  }

  const workers = Array.from(
    { length: concurrency },
    () => worker()
  );
  await Promise.all(workers);

  const wallSeconds =
    (performance.now() - allStarted) / 1000;

  const success = measurements.filter(r => r.success);
  const responses = measurements.filter(
    r => r.status !== null
  );
  const failures = measurements.length - success.length;

  const latencies = success
    .map(r => r.latencyMs)
    .sort((a, b) => a - b);

  function percentile(q) {
    if (latencies.length === 0) return null;
    const index = Math.max(
      0, Math.ceil(q * latencies.length) - 1
    );
    return Number(latencies[index].toFixed(2));
  }

  const summary = {
    requested: totalRequests,
    concurrency,
    wallSeconds: Number(wallSeconds.toFixed(3)),
    httpResponses: responses.length,
    successes: success.length,
    failures,
    responseRps: Number(
      (responses.length / wallSeconds).toFixed(2)
    ),
    successRps: Number(
      (success.length / wallSeconds).toFixed(2)
    ),
    successfulP50Ms: percentile(0.50),
    successfulP95Ms: percentile(0.95),
    successfulP99Ms: percentile(0.99)
  };

  console.table(summary);
  return { summary, measurements };
}

// Chỉ dùng trên trang http://127.0.0.1:8097/
await probeHttpPerformance({
  concurrency: 4,
  totalRequests: 24,
  delayMs: 200
});
```

### Những gì ví dụ đo được

- `latencyMs` tính từ trước `fetch` tới sau khi `arrayBuffer()` hoàn tất (hoặc lỗi); trong browser nó có thể gồm connection acquisition, network wait và body read.
- `responseRps` đếm attempts nhận HTTP response status cùng body đủ theo promise hoàn tất, dù status là `503`; `successRps` chỉ đếm đúng `200 + 1024 bytes`.
- `successfulP50Ms`, `successfulP95Ms` và `successfulP99Ms` **chỉ trên các requests thành công**; tỷ lệ failures được báo riêng.
- `performance.now()` đo elapsed trong browser context, không nên so trực tiếp mốc của nó với `System.nanoTime()` ở server.
- `AbortSignal.timeout(3000)` là timeout phía caller cho từng request; server có thể vẫn chạy sau khi browser timeout.

**Đây không phải benchmark production**: browser DevTools, render tab, connection scheduling và loopback network khác client thực. Nếu trang bị ẩn hoặc JavaScript bị tạm dừng, số đo có thể thay đổi. Đừng gọi `probeHttpPerformance` trên một endpoint khác khi chưa được phép.

### Một điều cần chú ý về p99 từ 24 mẫu

Với chỉ 24 successful samples, nearest-rank p99 chọn giá trị gần cuối hoặc lớn nhất. Nó **không ổn định** để đại diện p99 dưới tải production. Dùng demo để hiểu cơ chế đo, không để công bố một con số SLO đáng tin.

## 22. Đọc kết quả từ demo theo từng câu hỏi

Sau khi chạy Java client ở các mức 1, 2, 4, 8 workers và xem `/metrics`, trả lời lần lượt.

### Câu hỏi A: Tăng workers có làm throughput tăng không?

Với `/work?delayMs=200`, mỗi request chủ yếu **ngủ**. Nếu server cho phép tối đa 8 active tasks và không có overhead, một ước lượng capacity lý tưởng:

\[
X_{\mathrm{ideal}}\approx\frac{8}{0.2\ \mathrm{s}}
=40\ \mathrm{requests/s}.
\]

Đây **không phải throughput được bảo đảm**: network, scheduling, metrics, executor queue và connection pool sẽ làm kết quả lệch. Với 1 worker, upper bound lý tưởng do client tự giới hạn có thể khoảng 5 requests/s (mỗi request ≥0,2 s).

**Không dùng công thức này cho CPU-bound service nếu chỉ biết `Thread.sleep`**. Nếu mỗi request dùng 200ms CPU trên 2 cores, năng lực và điểm bão hòa rất khác.

### Câu hỏi B: `peakActive` nói gì?

Nếu `peakActive=7`, điều đó chứng minh ở một thời điểm server đã có tối đa 7 **work handlers đang ở trong semaphore** kể từ khi process start. Nó **không** nói đã có 7 users, 7 TCP connections, hay mean in-flight = 7.

Để áp Little's Law thật, cần **mean in-flight** trong cùng boundary với mean latency và throughput; chỉ peak không đủ.

### Câu hỏi C: `avgServerHandlerMs` có nhỏ hơn client p50 không?

Có thể. Server handler tính từ lúc vào work method, không gồm queue trong executor và client/network overhead. Ngay cả trong localhost, Java runtime còn scheduling và connection setup. Một client p50 lớn hơn server average là hợp lý.

Ngược lại, server average có thể lớn hơn client p50 nếu hai mẫu được lọc khác nhau (một bên mọi completed requests, bên kia chỉ thành công của một batch), nên phải đối chiếu population và interval trước khi kết luận.

### Câu hỏi D: Khi xuất hiện `503` thì throughput “tăng” có tốt không?

Nếu các `503` được trả rất nhanh, **HTTP responses/s** có thể tăng nhờ từ chối requests. Nhưng **successful requests/s** có thể không tăng, và trải nghiệm người dùng xấu đi. Vì vậy luôn xem **success RPS, rejected RPS, lỗi và latency** cùng nhau.

### Câu hỏi E: Nếu tăng `bytes=1024` lên `bytes=8192`, điều gì thay đổi?

Response body tăng gấp 8 lần. Trong localhost, khác biệt có thể nhỏ so với `delayMs=200`, nhưng trên mạng có bandwidth thấp hoặc nhiều requests đồng thời, total transfer duration và bytes/s có thể thay đổi đáng kể. **TTFB không nhất thiết tăng tương ứng với body size**.

Thử tăng body một cách có kiểm soát và ghi rõ request URL, client, connection reuse và số lần chạy.

## 23. Hiệu năng của synchronous API, long-running job và streaming không giống nhau

Không phải mọi endpoint đều nên tối ưu cùng một latency metric.

| Mô hình | Điều người dùng quan tâm | Metric cần tách |
|---|---|---|
| **GET JSON đồng bộ** | Nhận dữ liệu hợp lệ trước hạn | Client total, p95/p99, status, bytes |
| **POST tạo resource** | Có xác nhận rõ ràng, không tạo trùng | Response latency, idempotency, commit outcome |
| **`202 Accepted` + worker** | Request được nhận nhanh, job hoàn thành sau | Submit latency, queue wait, job completion latency |
| **Polling GET status** | Biết tiến độ với tần suất hợp lý | Status RPS, poll latency, freshness, 429 |
| **Long polling** | Cập nhật gần lúc có event | Pending waiters, time-to-notification, max wait |
| **SSE/WebSocket** | Nhận sự kiện liên tục | Event lag, dropped messages, connection/stream resource |
| **Download file** | Byte tải đủ, file toàn vẹn | TTFB, bytes/s, total transfer, integrity |
| **Upload** | File/server nhận đầy đủ theo contract | Upload bytes/s, body time, partial cleanup |

### `202 Accepted` không phải job completion latency

Một API có thể trả `202` sau 100ms và worker mất 2 phút để tạo báo cáo. Với tác vụ đó:

- **Submit HTTP latency:** khoảng 100ms.
- **Job completion latency:** khoảng 2 phút theo trạng thái nghiệp vụ.
- **Download latency:** tùy file/network, thêm một phép đo khác.

Không gộp chúng thành “request mất 2 phút” hoặc “toàn hệ thống hoàn thành trong 100ms”. Mỗi metric phục vụ một SLO riêng.

### Long polling có request latency dài theo thiết kế

Một `GET /events?waitMs=15000` trả `204 No Content` sau 15 giây **không phải performance bug** nếu API hợp đồng chủ động giữ request chờ event. Nhưng nó tiêu thụ **pending request slots/connections/streams**, nên concurrency và deadline vẫn cần giới hạn. Dashboard p99 của long-poll endpoint không nên bị so trực tiếp với p99 của GET JSON trả ngay.

## 24. Điều tra một API “chậm” từ bên ngoài tới trong

Một quy trình thực tế khi p95 tăng nhưng chưa biết vì sao:

**Bước 1 — Xác minh dấu hiệu người dùng thấy.** Đo end-to-end với response body hoàn chỉnh, kiểm tra timeout/redirect/cache status, không chỉ server logs.

**Bước 2 — Xác định phạm vi.** Endpoint nào, status class nào, region/tenant nào, response size nào, HTTP version nào, thời điểm nào? Đừng gộp `GET /small` với `GET /export`.

**Bước 3 — So offered load với completed throughput.** Nếu tải vào tăng 40% nhưng completed RPS không tăng và queue depth tăng, nghi ngờ saturation.

**Bước 4 — Kiểm tra concurrency và queue.** Active handlers, executor queue, DB pool wait, HTTP client pool wait, gateway pending upstream calls, retry count.

**Bước 5 — Xem waterfall/trace.** Latency nằm ở DNS/connect/TLS, gateway, DB, remote API, serialization, compression, hay body download?

**Bước 6 — Xem failures.** `429` do quota, `503` do overload, `504` do upstream timeout, `408` do request incomplete, hay local client abort? Phân biệt status thật với exception.

**Bước 7 — Kiểm tra caching/content negotiation.** Cache hit rate có giảm không? Response body có tăng? `Accept-Encoding` có khác? Redirect chain mới xuất hiện?

**Bước 8 — Đưa giả thuyết đo được.** Ví dụ: “Chờ DB pool 200ms khi active connections đạt 20” cụ thể hơn “server chậm do Java”.

**Bước 9 — Thử thay đổi có kiểm soát.** Tối ưu query, giảm serialization, giới hạn concurrency, tăng cache hoặc điều chỉnh pool **từng yếu tố**; đo lại latency, throughput và errors.

**Bước 10 — Đánh giá side effects.** Nếu tăng concurrency làm latency tăng và success RPS không tăng, hãy hoàn nguyên hoặc tìm bottleneck. Chỉ tăng pool size khi có bằng chứng điều đó cải thiện system-level SLO.

### Một ví dụ về nút thắt

```text
Client p95:          1100 ms
Gateway queue p95:    50 ms
App handler p95:     980 ms
DB pool wait p95:    760 ms
DB query p95:         70 ms
Serialization p95:    25 ms
```

**Giả thuyết:** phần lớn trễ nằm ở chờ DB connection, không phải truy vấn SQL hay JSON. Các p95 này đến từ **những phân phối riêng** và không cộng được trực tiếp thành p95 client; nhưng chúng giúp khoanh vùng để điều tra bằng trace từng request.

Giải pháp có thể là giảm concurrency vào DB, loại bỏ N+1 queries, cải thiện connection lifecycle, xử lý cache phù hợp hoặc xem pool sizing sau đo tải thật. **Không lập tức tăng DB pool gấp 10** vì database server cũng có giới hạn connection và CPU.

## 25. Những sai lầm khi nói về latency, throughput và concurrency

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| “500 RPS nghĩa 500 users đồng thời” | Users, request rate và in-flight khác nhau | Đo active users, request rate, concurrency riêng |
| “p95 100ms nên trung bình cũng 100ms” | Percentile khác mean | Báo cáo mean và percentile đúng nghĩa |
| Lấy average hai p95 pods | Percentiles không cộng tuyến tính | Merge distribution/histogram theo population |
| Đo `curl` một lần rồi nói capacity 10k RPS | Một request chỉ đo latency một mẫu | Thử tải có workload model và giới hạn |
| Đếm GET polling thành jobs completed | Status requests không phải business jobs | Metric job throughput riêng |
| Dùng server handler latency như browser total | Bỏ DNS/TLS, queue, body, parse | Định nghĩa boundary và đo cả hai |
| Chỉ đo TTFB, bỏ body | Body có thể lớn/truncated | Đo total/bytes/integrity |
| Bỏ các timeout khỏi thống kê | Survivorship bias, p99 trông đẹp giả | Báo lỗi/timeout cùng latency |
| CPU thấp = không quá tải | Có thể chờ DB/lock/network/pool | Đo wait, queue, external dependency |
| Nhiều threads = nhiều successful requests | Threads có thể block chờ | Xem throughput + latency + errors |
| Nhiều HTTP/2 streams = nhiều OS threads | Multiplex không ánh xạ 1:1 | Đo active tasks, stream caps |
| Tăng concurrency luôn tăng RPS | Có giới hạn capacity và contention | Tìm điểm bão hòa |
| Tăng connection pool luôn giảm latency | Có thể đẩy overload sang DB | So system-level SLO |
| HTTP `503` trả nhanh nên latency cải thiện | Thất bại nhanh không phải success | Phân biệt success RPS/reject rate |
| Cache hit trên CDN = origin nhanh hơn | Origin có thể không xử lý request ấy | Đo edge/origin riêng |
| Nén body nhỏ = luôn nhanh hơn | CPU nén/giải nén có thể chi phối | Đo bytes + CPU + total latency |
| `408` nghĩa server xử lý response lâu | `408` về nhận request không đủ | Phân biệt local timeout/504 |
| Client abort = server ngừng | Backend có thể vẫn chạy/commit | Cancellation + tracing + idempotency |
| Retry mọi 5xx ngay | Tăng offered load và retry storm | Backoff/jitter/budget/idempotency |
| So p99 của GET JSON với long poll | Long poll cố ý chờ event | SLO riêng theo endpoint semantics |
| Bỏ queue khỏi Little's Law boundary | `L`/`W` không cùng system | Dùng consistent scope |
| Thay `W` mean bằng p99 trong `L=λW` | Little's Law yêu cầu mean | Dùng mean response time |
| Đồng nhất sent bytes với bytes client nhận | Socket write có thể chưa được client validate | Đo client transfer completion |
| Chạy load test lên hệ thống chưa được phép | Rủi ro gây gián đoạn | Chỉ thử localhost/staging được phép |

## 26. Bài tập tự kiểm tra

**Câu 1.** Trong 10 giây, client nhận đủ 5.000 HTTP responses. Completed throughput trung bình là bao nhiêu?

**Đáp án:** `5000/10 = 500 responses/s` theo boundary của client.

**Câu 2.** Có 500 requests/s thành công ổn định với **mean response time 200ms**. Little's Law dự đoán mean in-flight khoảng bao nhiêu?

**Đáp án:** `L=500×0,2=100 requests`, nếu cả ba đại lượng cùng scope và hệ thống steady state.

**Câu 3.** Mean in-flight là 40 requests, throughput 80 req/s ở steady state. Mean time trong system khoảng bao nhiêu?

**Đáp án:** `W=L/λ=40/80=0,5s`.

**Câu 4.** `p99=900ms` có nghĩa **mọi request** đều dưới 900ms không?

**Đáp án:** Không. Khoảng 99% mẫu trong population/cửa sổ đo không vượt mốc đó theo phương pháp quantile; phần tail vẫn có thể chậm hơn.

**Câu 5.** Vì sao không cộng p95 của DB span vào p95 của HTTP handler để tính p95 client?

**Đáp án:** Percentiles của các distributions khác nhau không cộng tuyến tính, và DB span có thể đã nằm trong handler span. Cần trace/total latency distribution thực.

**Câu 6.** Một API có 1.000 HTTP requests/s do polling nhưng worker chỉ hoàn tất 20 jobs/s. Con số nào nói năng lực hoàn tất job?

**Đáp án:** **20 jobs/s** là business job throughput, không phải 1.000 status requests/s.

**Câu 7.** HTTP/2 multiplex 100 streams trên một connection. Có chắc 100 Java threads đang chạy không?

**Đáp án:** Không. Streams, connections, handlers và threads khác nhau; tùy async/blocking implementation.

**Câu 8.** Một response có TTFB 50ms và body chỉ hoàn tất sau 2s. Nếu UI cần parse hết JSON, latency nào quan trọng?

**Đáp án:** End-to-end/full-body + parse latency; TTFB 50ms chưa có dữ liệu hoàn chỉnh.

**Câu 9.** Trong 60 giây tải xong 120 MiB. Average body throughput là bao nhiêu?

**Đáp án:** `120/60=2 MiB/s` theo đơn vị và boundary đề bài.

**Câu 10.** Có 10.000 requests, 98% thành công. Bao nhiêu request không thành công?

**Đáp án:** `10.000×2%=200 requests`.

**Câu 11.** Server trả 503 rất nhanh nên p50 của mọi HTTP responses giảm. Có nên gọi đây là tối ưu thành công?

**Đáp án:** Không. Cần xem success RPS, failures và latency của requests thành công. Trả lỗi nhanh có thể giảm response latency nhưng làm trải nghiệm xấu.

**Câu 12.** `HttpTimeoutException` có phải HTTP response 504 không?

**Đáp án:** Không. Exception là local timeout. 504 chỉ tồn tại nếu gateway/proxy thực sự trả HTTP 504.

**Câu 13.** `GET /items` từ CDN cache hit 90%. Có thể kết luận origin nhận đúng 10% edge RPS không?

**Đáp án:** Chỉ khi giả định mỗi miss đi origin đúng một lần, không revalidation, coalescing, retries hay origin traffic khác. Cần đo origin thực.

**Câu 14.** `Cache-Control: no-cache` có nghĩa tuyệt đối cấm lưu response trong mọi cache không?

**Đáp án:** Không. no-cache yêu cầu revalidate trước khi tái sử dụng; no-store mới là directive không lưu theo semantics tương ứng.

**Câu 15.** Vì sao response JSON nén còn 1 MB chưa chắc parse nhanh hơn 10 MB JSON ban đầu?

**Đáp án:** Wire transfer giảm nhưng CPU nén/giải nén và JSON parse của nội dung sau giải nén có thể vẫn cao.

**Câu 16.** Một backend có capacity 100 req/s, offered 120 req/s liên tục và queue không giới hạn. Điều gì có thể xảy ra?

**Đáp án:** Backlog tăng, response latency/tail tăng, có thể dẫn tới timeout hoặc resource exhaustion. Cần admission/backpressure/bounded queue.

**Câu 17.** Tại sao một closed-loop load generator có thể giảm achieved RPS khi service chậm?

**Đáp án:** Workers chờ requests cũ hoàn thành trước khi gửi mới, nên service chậm làm arrival rate tự giảm.

**Câu 18.** Coordinated omission là gì trong bối cảnh đo latency?

**Đáp án:** Generator không phát/không ghi samples đúng khi hệ thống stall, khiến tác động latency theo lịch arrivals mong muốn bị đánh giá thấp.

**Câu 19.** Semaphore server giới hạn 8 active handlers. Có nghĩa chỉ tối đa 8 requests tồn tại trên toàn server không?

**Đáp án:** Không. Requests có thể đang chờ ở executor, socket backlog, proxy, HTTP client pool; semaphore chỉ giới hạn vùng được bảo vệ.

**Câu 20.** `peakActive=8` và mean handler latency 200ms. Có thể tính chính xác throughput thực bằng Little's Law không?

**Đáp án:** Không chỉ từ **peak**. Little's Law cần **mean in-flight**, mean latency và completed throughput cùng scope, ở steady state.

**Câu 21.** Một redirect chain dùng 301, 307 rồi mới 200. Đếm bao nhiêu HTTP exchanges và bao nhiêu user operations theo ví dụ một lượt truy cập?

**Đáp án:** Ba HTTP exchanges và một user operation, nếu theo dõi đúng một hành động.

**Câu 22.** Một API trả `202 Accepted` trong 100ms, nhưng worker chạy 2 phút. Có thể nói việc xuất báo cáo đã hoàn tất trong 100ms không?

**Đáp án:** Không. 100ms là latency của bước tiếp nhận; job completion latency khoảng 2 phút, chưa tính tải file.

**Câu 23.** `GET status` được long poll chờ 15s rồi trả 204 no-change. Có mặc định coi đây là bug hiệu năng không?

**Đáp án:** Không. Đó có thể là contract bình thường; cần đo max wait, pending resources và notification latency.

**Câu 24.** Khi thử Java client 40 requests với 4 worker threads, latency từng request có gồm thời gian đợi task trong client executor queue không?

**Đáp án:** Không theo demo: stopwatch bắt đầu **sau** khi task được worker chạy và đã qua start gate. Tổng wall time bao gồm tiến trình xử lý cả 40 tasks.

**Câu 25.** Một endpoint có server handler p95=50ms nhưng client p95=700ms. Nên kiểm tra gì trước khi đổ lỗi cho Java code?

**Đáp án:** Connection acquisition, DNS/TCP/TLS, proxy queue, cache miss, upstream waits, body download, parse, retry và phạm vi population/metric.

**Câu 26.** Tại sao p99 từ chỉ 24 requests không đáng dùng để công bố SLO production?

**Đáp án:** Sample quá nhỏ, percentile tail dao động lớn và thường không đại diện traffic/regions/modes thực.

**Câu 27.** Nếu tăng workers từ 4 lên 8 mà success RPS không tăng, p95 tăng và 503 xuất hiện, giả thuyết nào hợp lý?

**Đáp án:** Đã gần/vượt capacity hoặc một shared bottleneck; cần kiểm tra active slots, queue, DB, CPU, connection pool và admission policy thay vì tiếp tục tăng concurrency.

## 27. Checklist ngắn khi đánh giá hiệu năng HTTP

Trước khi kết luận một thay đổi “nhanh hơn” hoặc “chịu tải tốt hơn”, hãy kiểm tra:

- [ ] Đã nêu **HTTP endpoint/method, HTTP version, payload size và cache state**.
- [ ] Đã định nghĩa rõ **client/server latency boundary** và có đọc đủ body chưa.
- [ ] Có **mean, p50, p95, p99**, số mẫu và time window phù hợp.
- [ ] Có **offered load, completed RPS và successful RPS**, không chỉ request send rate.
- [ ] Có **error/timeout/429/503/504** và phân loại lỗi transport.
- [ ] Có **active in-flight, queue depth, DB pool wait và resource utilization**.
- [ ] Hiểu **connections vs streams vs threads vs users**.
- [ ] Dùng Little's Law với **mean và scope nhất quán**, không dùng p99/peak tùy tiện.
- [ ] Có kiểm tra **cache hit/miss, redirects, compression, content negotiation**.
- [ ] Có phân biệt **closed-loop vs open-loop**, tránh coordinated omission khi không phù hợp workload.
- [ ] Có giới hạn retry, backoff, budget và idempotency khi request có side effects.
- [ ] Benchmark chạy trong **môi trường được phép**, có guardrails về concurrency/rate/duration.
- [ ] So sánh **business outcome** với HTTP status; `202`/polling không phải job hoàn tất.
- [ ] Đã kiểm tra **incomplete response body** và thời gian parse dữ liệu.
- [ ] Ghi lại cấu hình và giả thuyết để người khác tái lập kết quả.

## Ghi nhớ

- **Latency:** mất bao lâu cho một HTTP request/thao tác được định nghĩa. Phải nói rõ điểm bắt đầu/kết thúc, đo cả body nếu UI cần dữ liệu hoàn chỉnh.
- **Throughput:** số requests, operations hoặc bytes được hoàn tất mỗi giây; cần tách offered, completed và successful rates.
- **Concurrency:** số requests chưa hoàn tất trong một boundary; **không** bằng số users, connections hoặc threads.
- Với steady state và scope nhất quán, **Little's Law `L=λW`** liên hệ mean concurrency, completion rate và mean time; không dùng p99 hoặc peak thay mean.
- Gần **capacity saturation**, queue wait và p95/p99 có thể tăng mạnh dù throughput gần như không tăng. Admission control và bounded queues có thể tốt hơn nhận mọi request vô hạn.
- HTTP/1.1 reuse connections, HTTP/2/3 multiplex streams, nhưng **transport multiplexing không làm database hay CPU trở nên vô hạn**.
- **TTFB không phải full-response latency**. Status `200` tới sớm nhưng body cắt hoặc parse lỗi vẫn chưa có kết quả hoàn chỉnh.
- **Caching, redirects, compression, retry, timeout và cancellation** đều ảnh hưởng phép đo. Đếm đúng ở client/edge/origin và business operation.
- **Đọc latency cùng errors và successful throughput**; bỏ timeouts/503 khỏi histogram có thể khiến biểu đồ đẹp giả.
- **Thử tải an toàn với workload model rõ ràng**; không lấy một lệnh curl, một lần chạy 40 requests hoặc kết quả localhost làm capacity production.
- Giữ **tracing và metrics cùng scope**, tránh cộng spans lồng nhau hoặc tính trung bình các percentile của pod.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: methods, status, content negotiation, Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Cache-Control, ETag, 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: persistent connections, message framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: multiplexing và concurrent streams](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: QUIC streams](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 6585 — Additional HTTP Status Codes: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [MDN — HTTP Overview](https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview)
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching)
- [MDN — HTTP/2](https://developer.mozilla.org/en-US/docs/Glossary/HTTP_2)
- [MDN — Performance API](https://developer.mozilla.org/en-US/docs/Web/API/Performance_API)
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime())
- [curl — manpage: --write-out, --max-time, --connect-timeout](https://curl.se/docs/manpage.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Distributed Traces](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/)
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
- [Gil Tene — How NOT to Measure Latency (coordinated omission)](https://www.youtube.com/watch?v=lJ8ydIuPFeU)
