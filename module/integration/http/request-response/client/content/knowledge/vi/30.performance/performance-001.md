# Thiết kế tải đo theo số request, concurrency và kích thước dữ liệu

Một HTTP client có thể xử lý 100 request JSON nhỏ trong môi trường phát triển rất nhanh, nhưng khi 500 request đồng thời tải response 1 MiB thì connection pool cạn, GC tăng và p99 vượt timeout. Ngược lại, một benchmark gửi 100.000 request **nối tiếp** có thể không phát hiện vấn đề pool acquire hay queueing, dù tổng số request rất lớn. Vì vậy, đánh giá hiệu năng HTTP client không thể chỉ hỏi “gửi được bao nhiêu request?” mà phải trả lời đồng thời: **bao nhiêu request**, **với nhịp đến và concurrency nào**, **mỗi request mang bao nhiêu dữ liệu**, và **kết quả thành công theo hợp đồng là gì**.

Bài học thuộc chương **Hiệu năng**, module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, tập trung xây dựng HTTP client tin cậy từ URI, headers, methods và response đến authentication, timeout, retry, connection pooling, quan sát và kiểm thử mạng bất thường. Trọng tâm bài này là **thiết kế tải đo có kiểm soát**, thực hành JDK `HttpClient`, Spring `RestClient` và `WebClient`; biết phân biệt giới hạn ở client, bộ sinh tải, network, proxy và dịch vụ phụ thuộc.

> **Nguyên tắc:** Mỗi kết quả benchmark chỉ có ý nghĩa khi đi kèm **hợp đồng workload**: request count, arrival rate/concurrency, request–response size và phân phối dữ liệu, phương pháp đo latency, timeout/retry, điều kiện kết nối, môi trường và tỉ lệ kết quả hợp lệ. Không gọi một cấu hình duy nhất là “hiệu năng tối đa của HTTP client”.

Tất cả endpoint `*.example`, RPS, byte size, ngưỡng SLO và kết quả thử nghiệm trong bài là **số liệu minh họa**, không phải báo cáo đo thực tế. Không dùng một benchmark ví dụ để hứa năng lực production khi chưa chạy trên hạ tầng và provider được phê duyệt.

## 1. Mục tiêu của phép đo và ranh giới hệ thống

Trước khi chọn công cụ, phải xác định **đối tượng cần đánh giá**. Có ít nhất bốn lớp:

| Phạm vi | Đường đi được đo | Phù hợp khi cần biết |
| --- | --- | --- |
| Microbenchmark serialization | Object ↔ JSON trong process | Chi phí DTO/Jackson, allocations/GC |
| HTTP client adapter | Code client → connection pool → HTTP response/body → parse | Timeout, connection reuse, full-body latency, error mapping |
| Tầng tích hợp | Service method → auth/cache/retry/adapter → domain result | Goodput, retry amplification, failover, SLA nghiệp vụ |
| End-to-end | Load generator → API của ta → DB/HTTP dependencies → caller | SLO mà người dùng thấy, queueing và tổng ảnh hưởng |

Ví dụ yêu cầu “đánh giá `Spring WebClient` nhanh hơn `RestClient` không” cần benchmark **cùng URL, cùng request shape, cùng timeout/TLS/pool và cùng điều kiện decode**, thay vì chạy một client qua localhost HTTP/1.1 rồi client còn lại qua proxy HTTPS/HTTP/2. Mọi sự khác biệt ngoài thư viện sẽ làm phép so sánh không công bằng.

### Câu hỏi nghiệm thu cần viết trước

- Ở `200 req/s` với response p50 10 KiB, p95 256 KiB, p99 1 MiB, **p95 của logical GET phải dưới 500 ms** hay không?
- Với `100 concurrent operations`, client có giữ `connection acquire timeout <0,1%` và `completed responses >99,9%` không?
- Khi response tăng lên 4 MiB, có giải phóng stream/buffer và giữ peak heap/direct memory trong quota không?
- Khi downstream có 2% HTTP 503, retry có làm tổng lưu lượng outbound vượt giới hạn đã định không?
- Khi downstream giảm tốc 10 lần, client có fail fast/cancel theo deadline và không gây queue vô hạn không?

Một SLO **không** chỉ là thông số throughput. Nếu 1.000 RPS đạt được nhờ bỏ qua validation JSON hoặc bỏ các request đã timeout ra khỏi báo cáo, thì throughput đó **không phải goodput**.

## 2. Ba trục thiết kế tải: số request, concurrency và kích thước dữ liệu

Hãy mô hình workload bằng bộ tham số:

\[
\mathcal{W}=(N,\ \lambda(t)\ \text{hoặc}\ C(t),\ S_{\mathrm{req}},\ S_{\mathrm{resp}},\ D,\ P,\ T)
\]

Trong đó:
- `N`: **tổng số logical requests/operations** dự định chạy, khác số HTTP attempts nếu có retry;
- `λ(t)`: **nhịp request đến** (requests per second, RPS) theo thời gian, trong mô hình open-loop;
- `C(t)`: **số request/operation đồng thời đang hoạt động**, trong closed-loop hoặc giới hạn in-flight;
- `S_req`, `S_resp`: kích thước request/response (phân phối bytes), bao gồm biến thể nén và decode;
- `D`: thời lượng, gồm ramp-up, warm-up, steady-state, ramp-down;
- `P`: phân phối loại thao tác (GET/POST, auth, cache, lỗi, endpoint, tenant/account hợp lệ);
- `T`: timeout, retry, connection, TLS/HTTP version và chính sách vận hành.

Nếu chỉ ghi “10.000 requests”, còn thiếu cả **tốc độ**, **độ đồng thời** và **data size**. 10.000 requests trong 1 giờ và trong 10 giây tạo mức tải khác nhau khoảng 360 lần.

### Định nghĩa các đại lượng cần tách

| Đại lượng | Đơn vị | Cách hiểu đúng |
| --- | --- | --- |
| Tổng số logical calls | count | Số lần nghiệp vụ yêu cầu; một call có thể thử HTTP nhiều lần |
| Tổng HTTP attempts | count | Số lần adapter gửi request; thường tăng bởi retries |
| Arrival rate `λ` | req/s | Tốc độ workload mới được phát hành bởi generator |
| Offered load | req/s | Tải được lên lịch; **không** đồng nghĩa requests thực sự bắt đầu |
| Achieved throughput | completed req/s | Số requests kết thúc theo kỳ đo |
| **Goodput** | valid completed operations/s | Chỉ kết quả thỏa contract, đúng hạn và đúng dữ liệu |
| Concurrency / in-flight | count | Số operations/attempts đang hoạt động tại một thời điểm |
| Parallel network connections | connections | Số TCP/TLS connections; có thể khác concurrency |
| Request bytes on wire | bytes | Headers/body/coding ở tầng đo được; network L2 có overhead thêm |
| Response bytes decoded | bytes | Dữ liệu thực được decoder/materializer xử lý |
| Latency | ms/s | Từ ranh giới start đến end đã công bố |
| Error/timeout rate | % | Numerator và denominator phải cùng tầng attempt hoặc operation |

Đừng gọi số worker threads là concurrency nếu threads có thể đang ngủ, xếp lịch hoặc chờ semaphore; đừng gọi số connection pool slots là số HTTP requests nếu HTTP/2 multiplex nhiều streams trên một TCP connection.

### Ma trận ba trục để không bỏ sót các góc

| Biến thể | N | Tải/Concurrency | Response size | Mục tiêu |
| --- | ---: | --- | --- | --- |
| Sanity | 100 | 1 in-flight | 1 KiB | Kiểm tra schema, metric, chính xác số requests |
| Baseline | 10.000 | 20 in-flight | 10 KiB | Pool reuse, p50/p95 |
| Arrival target | 60.000 | 200 req/s trong 5 phút | 10 KiB | SLO tại tải dự kiến |
| Pool stress | 30.000 | 200 in-flight | 10 KiB | Acquire wait, max connections, pending |
| Large response | 5.000 | 50 in-flight | 1 MiB | Memory/stream/body completion |
| Burst | 20.000 | 100 → 800 req/s | 64 KiB | Backpressure, queue và overload |
| Soak | Không cố định | 100 req/s trong 2 giờ | Mixed 1 KiB–1 MiB | Leaks, GC, pool health, DNS changes |

Tổng request `N` trong một thử nghiệm rate-based cần tính theo thời gian + ramp/cancellations thực tế; `200 req/s × 300 s = 60.000` là **số lượt dự kiến được lên lịch** trong steady-state, không phải cam kết 60.000 lượt thành công. Phải báo **planned/started/completed/dropped** riêng.

## 3. Little's Law: liên hệ RPS, concurrency và latency

Trong một hệ thống ổn định với workload gần stationary:

\[
L=\lambda W
\]

Ở đây `L` là **số operations trung bình đang ở trong hệ thống** (in-flight), `λ` là **throughput arrivals/completions trung bình** khi ổn định, và `W` là **thời gian trung bình một operation lưu trong hệ thống**, bao gồm các thời gian chờ **trong phạm vi đã xác định**.

Ví dụ:
- 250 successful GET/s ổn định;
- latency mean 0,4 giây tính từ lúc vào hàng đợi đến khi hoàn thành;
- số logical calls đang xử lý trung bình xấp xỉ `250 × 0,4 = 100`.

Nếu latency tăng lên 1,2 giây nhưng vẫn muốn duy trì 250 req/s, số in-flight trung bình có thể cần khoảng **300**. Nếu client đặt concurrency cap 100, nó **không giữ nổi arrival rate 250 req/s** trong điều kiện này; requests sẽ bị queue, drop hoặc backpressure.

### Tính số cụ thể

| λ (req/s) | W mean (s) | L ≈ λW | Ý nghĩa |
| ---: | ---: | ---: | --- |
| 50 | 0,1 | 5 | Gần 5 operations đồng thời trung bình |
| 200 | 0,2 | 40 | Bước baseline |
| 250 | 0,4 | 100 | Cần khoảng 100 in-flight trung bình |
| 250 | 1,2 | 300 | Tail/queue tăng có thể làm hệ thống quá tải |
| 100 | 3 | 300 | Một upstream chậm giữ tài nguyên lâu |

**Cẩn thận:**

1. `L=λW` áp cho **giá trị trung bình**, không phải công thức lấy p99 × RPS để tính chính xác max concurrency. Có thể dùng p99 để đánh giá buffer/headroom một cách bảo thủ, nhưng không gọi đó là định luật Little.
2. Công thức giả định hệ thống ổn định trong khoảng quan sát; khi tải tăng đột ngột, backlog chưa hội tụ nên đọc `λW` một cách máy móc dễ sai.
3. Phải nhất quán ranh giới đo: nếu `W` tính cả local queue nhưng `L` chỉ đếm sockets in-flight thì không cân bằng.
4. Khi có retries, throughput HTTP attempts có thể lớn hơn logical throughput; tính riêng hai mô hình.
5. Một closed-loop generator giới hạn `C` có thể **tự giảm RPS khi response chậm**, làm biểu đồ trông đẹp dù hệ thống đã suy giảm — vấn đề sẽ được phân tích ở mục 4.

### Queueing khi đạt giới hạn

```mermaid
flowchart LR
    G["Load generator: arrivals 250/s"] --> Q["Pending queue / admission"]
    Q --> L{"Concurrency slots: 100"}
    L -->|Có slot| H["HTTP client / pool"]
    L -->|Hết slot| W["Chờ / reject / dropped"]
    H --> P["Provider API"]
    P --> R["Response body + JSON decode"]
    R --> L
```

Khi thời gian phục vụ tăng mà rate không đổi, queue sẽ phình nếu không có bounded waiting và admission control. Tăng `maxConnections` không nhất thiết giải quyết vấn đề nếu upstream server chỉ xử lý được 150 req/s; nó có thể đẩy thêm tải và làm latency tệ hơn.

## 4. Open-loop, closed-loop và coordinated omission

Hai cách sinh tải phổ biến trả lời những câu hỏi **khác nhau**.

### Closed-loop: N workers lặp lại khi request trước hoàn thành

```text
Worker 1: GET → chờ response → GET → chờ response → ...
Worker 2: GET → chờ response → GET → chờ response → ...
...
Worker C: GET → chờ response → GET → chờ response → ...
```

Thường dùng để đo **client có thể giữ bao nhiêu concurrent operations** với fixed concurrency, phù hợp pool-saturation, streaming và stress. Nhưng nếu provider chậm gấp 10, mỗi worker tự phát request mới ít hơn; **offered rate giảm theo latency**. Vì vậy closed-loop không mô phỏng tốt một luồng người dùng đến với nhịp độc lập trong outage.

### Open-loop: lên lịch request theo arrival rate

```text
t=0.000: request #1 due
t=0.005: request #2 due
t=0.010: request #3 due
...
Target: 200 req/s even if earlier responses are slow
```

Open-loop phù hợp đánh giá hệ thống tại **một lưu lượng ngoại sinh cố định**, và có thể phơi bày backlog/drops khi provider chậm. Nhưng generator phải có capacity đủ lớn, giới hạn queue/in-flight và ghi rõ request nào **không được phát hành đúng lịch**. Nếu tool không còn worker rảnh, bạn có thể đo kết quả dưới tải thấp hơn nhiều so với mong đợi.

### Coordinated omission

Một benchmark chỉ đo latency của requests **thực sự đã phát** và đợi response xong rồi mới phát request khác có thể bỏ qua khoảng thời gian hệ thống bị treo. Trong thời gian 5 giây server không phản hồi, các request lẽ ra đến theo lịch **không được ghi nhận**. Kết quả latency percentile trông quá đẹp so với trải nghiệm của workload arrival-driven.

**Cách giảm sai lệch:**

- Dùng arrival-rate workload để mô phỏng real demand, với clock/schedule độc lập completion.
- Ghi `scheduled_at`, `actual_start_at` và `completed_at` để phân biệt **schedule delay** với network/client service time.
- Báo `dropped_iterations` / missed schedules và chậm trễ từ planned arrival; không âm thầm bỏ các request không phát.
- Nếu benchmark tool có chức năng hiệu chỉnh coordinated omission, hiểu cách nó tạo observations và báo rõ khi dùng.
- Đừng so trực tiếp p99 từ closed-loop và open-loop như thể chúng có cùng measurement definition.

### Closed-loop vẫn hữu ích

Nếu câu hỏi là “với tối đa 50 requests đồng thời, WebClient chiếm bao nhiêu heap và thời gian xử lý”, closed-loop là mô hình phù hợp. Nếu câu hỏi là “hệ thống chịu được **200 arrivals/s** khi downstream latency tăng từ 200 ms lên 2 s không”, phải có open-loop hoặc một load driver đo scheduled arrivals/bounded queue chính xác.

## 5. Vòng đời đo một request: socket, headers, body và domain validation

Một phép đo “request duration” cần nói rõ **đồng hồ bắt đầu và kết thúc ở đâu**.

```mermaid
flowchart LR
    A["Scheduled arrival"] --> B["Actual start / acquire slot"]
    B --> C["DNS + TCP + TLS nếu connection mới"]
    C --> D["Write request body"]
    D --> E["Response headers / first byte"]
    E --> F["Read response body"]
    F --> G["Decode + validate"]
    G --> H["Completed logical result"]
```

| Điểm đo | Bắt đầu–kết thúc | Khi nào có ý nghĩa |
| --- | --- | --- |
| Scheduling delay | planned arrival → actual start | Đánh giá generator/backpressure |
| Connection acquisition | chờ slot → được slot | Pool saturation |
| Connect + TLS | bắt đầu tạo socket → usable connection | Cold start/handshake |
| Response headers latency | attempt start → status/headers | Server/edge time-to-headers |
| **Full-body latency** | attempt start → body đọc xong và close | Download/streaming correctness |
| Parse/validation latency | body bytes sẵn → domain result | JSON mapping/CPU/memory |
| Logical operation latency | business start → validated success/failure/deadline | Retry/backoff/fallback/UX |
| Sojourn time | scheduled arrival → end | Bao gồm scheduling/queue delay |

**Lỗi kinh điển:** Với JDK `BodyHandlers.ofInputStream()`, `HttpClient.send()` có thể trả về khi response headers đã sẵn sàng nhưng trước khi ứng dụng đọc body. Dừng đồng hồ tại `send()` sẽ đánh giá thấp full-body latency. Với `WebClient`, một pipeline chỉ lấy status rồi bỏ body cũng không tương đương với `bodyToMono(MyDto.class)` giải mã JSON và kiểm tra nghiệp vụ.

### Cold vs warm connections

- **Cold client:** mới tạo HTTP client, DNS/cache/trust/session và pool chưa có. Chi phí connect/TLS có thể chiếm phần lớn.
- **Warm client:** connection reuse, HTTP keep-alive, caches đã có trạng thái và JIT đã nóng.
- **Reconnection:** server/idle timeout cắt socket, DNS đổi địa chỉ hoặc TLS session hết hạn; cần đo thực tế giữa cold/warm.
- **HTTP/2:** nhiều concurrent streams có thể chia sẻ một connection; max concurrency không đồng nghĩa max TCP sockets, và server có giới hạn max concurrent streams riêng.

Chỉ so sánh HttpClient A “warm keepalive” với B “cold new client mỗi request” nếu **đó là khác biệt thiết kế chủ đích**. Với hầu hết integrations, client/pool nên được reuse; benchmark tạo client mới cho từng request chủ yếu đo anti-pattern.

### HTTP response và domain result

Không coi `status==200` là hoàn thành nghiệp vụ nếu:
- Response JSON malformed hoặc thiếu field bắt buộc.
- Body bị cắt, checksum/Content-Length không hợp lệ.
- Provider trả `202 Accepted` nghĩa là pending.
- Dữ liệu thuộc sai tenant/account.
- Cursor pagination còn trang chưa lấy.
- Timeout xảy ra sau khi provider đã thực hiện một POST side effect, nên outcome remote chưa rõ.

Cần đồng thời đo **transport completion**, **contract-valid completion** và **business completion** theo policy; không “làm đẹp” benchmark bằng cách đếm mọi 2xx là goodput.


## 6. Kích thước dữ liệu: bytes, JSON shape, nén và streaming

Câu “response 1 MB” chưa đủ chính xác. Một response có thể có:
- 1 MiB **decoded** JSON;
- 1 MiB compressed **on wire** nhưng giải nén ra 6 MiB;
- 1 MiB body cộng thêm headers, TLS framing, TCP/IP overhead;
- 1 MiB nhiều số/chuỗi ngắn khiến parser cấp phát nhiều objects;
- 1 MiB là một chuỗi đơn, decode đơn giản hơn;
- 1 MiB CSV stream cần xử lý từng dòng, không materialize toàn bộ như DTO list.

Trong phép đo, ghi **bytes theo từng ranh giới**. Chọn đơn vị rõ ràng: 1 MiB = 1.048.576 byte; 1 MB thập phân = 1.000.000 byte. Tránh ghi chung “MB” khi đang đánh giá giới hạn memory/codec.

### Tải byte/s tăng theo RPS

Một xấp xỉ đơn giản khi sizes gần như cố định:

\[
B_{\text{decoded/s}} \approx \lambda_{\text{completed}} \times S_{\text{decoded}}
\]

| Response decoded trung bình | 250 completed req/s tương ứng | Tác động chính |
| --- | ---: | --- |
| 1 KiB | ≈ 0,244 MiB/s | Header/connection overhead nổi bật |
| 10 KiB | ≈ 2,44 MiB/s | JSON parse, objects |
| 100 KiB | ≈ 24,4 MiB/s | CPU/allocations bắt đầu đáng kể |
| 1 MiB | **250 MiB/s** | Memory bandwidth, buffering, GC, network |
| 4 MiB | **1.000 MiB/s** | Streaming và backpressure là bắt buộc |

Con số này chỉ xét **response payload decoded**; chưa gồm requests, HTTP headers, TCP/TLS overhead, copies, object graph và retries. Nếu response trung bình 1 MiB mà RPS target 250, năng lực network, CPU parsing và memory ở cả client/server có thể trở thành giới hạn trước khi thấy TCP connection count lớn.

Ví dụ 50 MiB/s bytes trên wire với gzip ratio 1:4 có thể giải nén thành khoảng 200 MiB/s dữ liệu ứng dụng, nhưng phải tính thêm CPU decompress. Không tính network bandwidth từ `Content-Length` một mình nếu response dùng streaming/chunked hoặc transparently decompressed.

### Phân phối kích thước thường quan trọng hơn mean

Một workload thực tế có thể là:

```text
GET /profile     60% requests, response 2 KiB
GET /orders      30% requests, response 64 KiB
GET /history      9% requests, response 1 MiB
GET /export       1% requests, response 16 MiB
```

Mặc dù 1% exports rất ít về **request count**, chúng có thể chiếm phần lớn bytes, pool occupancy, CPU decode hoặc heap pressure. Nếu benchmark chỉ gửi các response 10 KiB đồng đều, kết quả không đại diện.

**Kích thước phải là một chiều trong test matrix**, chẳng hạn:
- `small`: 1–4 KiB, chủ yếu headers/connection overhead;
- `medium`: 32–128 KiB, JSON mapping và metadata;
- `large`: 1–4 MiB, buffers và streaming;
- `tail`: 8–32 MiB, kiểm tra size cap, cancellation và backpressure.

Các mức trên mang tính minh họa. Chọn từ logs/metrics đã tổng hợp **không lưu PII**, sample payload đúng schema và data distribution thực tế.

### JSON shape và content coding

Hai body 128 KiB có cùng dung lượng nhưng chi phí có thể khác:

```json
{
  "items": [
    {"id": "A-1", "priceMinor": 12500, "state": "READY"},
    {"id": "A-2", "priceMinor": 14500, "state": "READY"}
  ],
  "nextCursor": null
}
```

và JSON chứa 50.000 keys nested, numeric strings, Unicode dài, timestamps cần parse có thể tạo số object/validation khác nhau. Cần đo:
- count objects, fields/levels, lists và strings;
- charset UTF-8 (kí tự tiếng Việt có thể nhiều byte);
- string length và entropy ảnh hưởng compression;
- JSON/Jackson coercion/validation và model constructors;
- gzip/brotli content coding nếu provider có;
- content length announced **và decoded body bytes thực tế**.

Không dùng dữ liệu thật nhạy cảm để benchmark. Synthetic payload phải đủ giống **kích thước, schema, tính nén và phân phối** mà không chứa thông tin khách hàng.

### Materialize vs stream

| Cách đọc body | Ưu điểm | Rủi ro đo |
| --- | --- | --- |
| JDK `BodyHandlers.ofByteArray()` | Đơn giản cho response nhỏ | Giữ toàn body trong heap; có thể OOM khi large |
| JDK `BodyHandlers.ofInputStream()` | Xử lý chunk, có thể giới hạn bytes | Phải close stream và đo đến khi đọc xong |
| RestClient `body(byte[].class)` | Converter/DTO dễ dùng | Không phù hợp large payload không cap |
| RestClient `exchange(...)` + bounded InputStream | Giới hạn và parse streaming | Cần kiểm tra status, body lifecycle, parser |
| WebClient `bodyToMono(MyDto.class)` | Reactive decode DTO | Codecs có memory buffering limits; object graph vẫn tốn RAM |
| WebClient `bodyToFlux(DataBuffer.class)` | Backpressure/streaming xử lý chunks | Phải release pooled DataBuffers đúng cách |
| `DataBufferUtils.join(...)` | Dễ gom dữ liệu khi bounded | Materialize/copy; cần enforce limit trước khi join |
| Streaming CSV/NDJSON | Ước lượng memory O(chunk) | Parser, chunk boundaries và cancellation phải đúng |

Một load test “thành công” vì chỉ tải headers, không đọc body, là sai nếu production client **phải** parse JSON 4 MiB. Ngược lại, với API download thực sự chỉ stream xuống file, ép toàn bộ response vào byte array cũng không phản ánh production.

### Bounded bytes là một điều kiện của benchmark đúng

Nếu response malformed hoặc vượt giới hạn, phải đo nó như **contract/size rejection**. Đừng cho GC/OOM quyết định điểm cắt. Với compressed body, kiểm tra cả encoded-size cap và **decoded-size cap**; tỷ lệ nén lớn có thể tạo decompression bomb. Benchmark payload lớn nhưng bỏ body limit có thể biến đo hiệu năng thành test cạn heap ngoài ý muốn.

## 7. Workload realism: request mix, authentication, cache và pagination

Một tải chỉ gồm `GET /health` trên một URL localhost thường đo những điều kiện thuận lợi nhất, không đại diện cho HTTP client gọi ba nhà cung cấp.

### Xây request mix theo production intent

| Operation | Tỷ trọng minh họa | Payload | Đặc tính |
| --- | ---: | --- | --- |
| `catalog.lookup` | 55% | GET 2–16 KiB | Cacheable theo scope, low CPU |
| `orders.list` | 25% | GET 32–512 KiB | Pagination, cursor/snapshot |
| `inventory.lookup` | 15% | GET 4–64 KiB | Fan-out, rate limit |
| `payment.authorize` | 4% | POST request 1 KiB, response 2 KiB | Side effect, strict idempotency |
| `reports.export` | 1% | GET 8–32 MiB | Streaming, long deadline |

**Không dùng các tỷ trọng này như mặc định**: đây chỉ là ví dụ về cách mô tả mix. Nếu thử side-effect POST, chỉ dùng fake provider hoặc sandbox có hợp đồng, idempotency key ổn định và cleanup; tuyệt đối không gửi một triệu yêu cầu thanh toán thật để stress hệ thống.

### Authentication overhead cũng cần phân tách

Nếu benchmark gửi static token hợp lệ còn production phải refresh token qua OAuth mỗi phút, benchmark đang bỏ qua một chi phí quan trọng. Tuy nhiên cũng không được **đổi token cho mỗi request** nếu production cache token theo registration/principal. Có thể chạy riêng:
- normal path: token cached, no refresh;
- token rotation: một lượt refresh đúng thời điểm;
- auth issuer slowness/outage: pending requests, stampede protection;
- per-tenant/provider credentials: không để token của tenant A dùng cho B.

Authentication không phải justification để log token trong generator/metrics. Với TLS client certificates hay proxies, dùng chính trust/proxy configuration production-like.

### Cache warm vs cold

Một GET catalogue có cache hit 95% và một GET không cache có đường xử lý khác hẳn. Báo:
- `cacheHitRate` và cache policy;
- token/DNS cache trạng thái trước run;
- HTTP conditional GET/ETag nếu có;
- origin/server cache bên kia;
- request identity và account partition;
- response content coding.

Không gọi kết quả cache-hit là hiệu năng **HTTP outbound** nếu request không thật sự rời service. Với cache tests, đo riêng cache path và provider-calling path.

### Pagination làm tăng request count

Một nghiệp vụ lấy 1.000 orders ở pageSize 100 cần tối thiểu 10 GET page attempts, còn `nextCursor` có thể kéo thêm khi dữ liệu thay đổi. Đo riêng:
- latency mỗi page;
- total latency của full collection;
- number of pages/records;
- failure at page N và retry snapshot consistency;
- `maxPages/maxItems/bytes`;
- completeness evidence: không chỉ tính 200 của page 1 là thành công.

Nếu generator mô phỏng một request trên HTTP nhưng production chạy 10 GET tuần tự, throughput logical operation sẽ thấp hơn nhiều. Không nhầm **10.000 HTTP requests** với **10.000 complete paginated business operations**.

### Request body và response body phải nhất quán

Dùng fixed seeds để tạo payload reproducible, nhưng tránh:
- cùng một ID khiến server trả cache hit cho mọi request dù production có nhiều IDs;
- chuỗi ngẫu nhiên hoàn toàn không nén được khi production chứa JSON lặp lại;
- thay đổi query/filter khiến response size lệch khỏi ma trận;
- dùng những IDs không tồn tại tạo HTTP 404 cực nhanh và coi là throughput tốt;
- đo GET route ít auth/validation rồi suy ra khả năng POST write.

## 8. Môi trường benchmark: cô lập biến và ghi baseline

Một test không cô lập được biến sẽ trả về thông số tổng hợp mà không biết bị chi phối bởi client, load generator hay provider.

### Ba lớp môi trường

1. **Local/mock provider:** HTTP server có responses deterministic theo size/status/delay; phù hợp kiểm tra adapter, pool, parse, memory và fault classification. Hạn chế: cùng JVM/máy với client có thể tranh CPU/GC/scheduler.
2. **Dedicated staging endpoint:** server/proxy/TLS/network giống production, riêng tài nguyên và quota; phù hợp end-to-end latency, connection lifecycle và concurrency. Hạn chế: cấu hình không đồng nhất production, dữ liệu giả ít representative.
3. **Production canary đã phê duyệt:** lưu lượng có giới hạn, budgets rõ, abort conditions; dùng để xác minh kết quả trên hạ tầng thật. **Không tự chạy stress/burst lớn trên production hoặc nhà cung cấp bên ngoài** khi chưa có phê duyệt, rate limits và kế hoạch dừng.

Tránh dùng internet public ngẫu nhiên hoặc API của bên thứ ba làm mục tiêu benchmark; điều đó dễ vi phạm terms/rate limit và tạo kết quả không kiểm soát.

### Biến phải được ghi trong test manifest

```yaml
experiment: payment-read-baseline-01
client:
  runtime: Java 21
  implementation: JDK HttpClient
  maxConnections: documented transport setting or "not directly configurable"
  httpVersion: "HTTP/2 preferred, record actual negotiated version"
  followRedirects: false
  connectTimeoutMs: 1000
  requestTimeoutMs: 3000
  retries: 0
server:
  kind: dedicated-test-provider
  origin: https://api.test.example
  region: same-egress-region
  compression: identity
workload:
  model: open-loop
  scheduledArrivalRps: 200
  duration: 300s
  warmup: 120s
  requestMix: read-only
  requestBytes: 512
  responseBytesDecoded: 65536
  concurrencyCap: 400
measurement:
  timeBoundary: scheduled-arrival-to-valid-complete-body
  latencySummary: p50,p95,p99,slow-fraction
  failures: transport,http,contract,deadline,dropped
  resources: cpu,heap,gc,threads,connections,pool-queue
```

Trên JDK HttpClient, không có một setting `maxConnections` tương đương hoàn toàn với mọi pool HTTP/1.1/HTTP/2; manifest phải ghi **các settings thực có và cách enforce concurrency** (semaphore/limit), không điền một con số giả như đã được JDK bảo đảm. Nếu HTTP/2 negotiation rơi về HTTP/1.1, ghi actual protocol cho từng run.

### Warm-up và cold-start

JIT compilation, class loading, TLS sessions, DNS cache, Jackson deserializers và connection reuse làm kết quả đầu run khác steady state. Do đó:
- chạy **cold-start test riêng** để đo first request;
- có warm-up trước khi lấy steady-state metrics;
- không dùng một số requests warm-up làm numerator/denominator của steady-state;
- xác minh đã ổn định CPU, GC, throughput, latency trước khi lấy số;
- nếu ứng dụng phục vụ job hiếm không bao giờ warm, cold result có thể quan trọng hơn warm result.

### Ghi cả cấu hình client và tài nguyên máy

Capture Java/OS/runtime, CPU quota/container limits, heap `-Xmx`/GC, DNS config, TLS and proxy, pool sizes, token caches, server worker limits, bandwidth, storage and metric collector overhead. Một lần benchmark mà client CPU bị giới hạn 1 core còn mock server cùng host chạy 8 workers thường đo **CPU contention**, không phải năng lực network thực.

## 9. Kịch bản thử nghiệm theo pha: baseline, ramp, burst, soak và failure

Không cần chạy toàn bộ số tổ hợp của mọi chiều (có thể bùng nổ test cases), nhưng phải chọn một **ma trận đại diện** có các giới hạn quan trọng và điểm giao giữa tải + size + failure.

| Kịch bản | Load shape | Size | Thời lượng minh họa | Câu hỏi |
| --- | --- | --- | --- | --- |
| S0 Sanity | 1 in-flight, 100 total | 1 KiB | Vài chục giây | Đúng schema/status/count, body read |
| S1 Steady baseline | 50 → 100 → 200 req/s | 10 KiB | 2m warm + 5m mỗi nấc | Capacity/SLO theo RPS |
| S2 Concurrency sweep | C=1, 10, 50, 100, 200 | 10 KiB | 5m mỗi nấc | Pool, queue, saturation |
| S3 Response-size sweep | Giữ 100 req/s | 1 KiB, 64 KiB, 1 MiB, 4 MiB | 5m mỗi size | Network, allocations, parse |
| S4 Combined stress | 250 req/s + 1 MiB | Mixed size distribution | 5–10m | Interaction size×concurrency |
| S5 Burst | 100 → 800 req/s → 100 | 64 KiB | 30s burst + recovery | Dropped arrivals/queue decay |
| S6 Soak | 100 req/s | Production-like mix | 60–120m | Leaks/GC/idle resets/rotation |
| S7 Fault under load | 100 req/s + 5% 503/2% delayed | 64 KiB | 10m | Retry amplification, timeout |
| S8 Cold/reconnect | Isolated first request / forced connection close | 10 KiB | Repeated cold cohorts | DNS/TLS/connection reuse |

*Các ngưỡng, thời lượng và tỷ lệ chỉ minh họa.* Mỗi run nên có một **primary question**. Nếu thay RPS, size, cache và pool cùng lúc, kết quả khó giải thích. Chạy sweeps từng biến trước, sau đó chạy một số combined stress cases để phát hiện interactions.

### Ramp-up, steady-state và ramp-down

```mermaid
flowchart LR
    A["Sanity + instrumentation"] --> B["Warm-up; exclude from SLO sample"]
    B --> C["Ramp đến mục tiêu"]
    C --> D["Steady-state measurement"]
    D --> E["Burst/fault phase nếu có"]
    E --> F["Recovery and ramp-down"]
    F --> G["Verify no leaked resources"]
    G --> H["Compare baseline & report"]
```

Không đánh giá kết quả chỉ trên 10 giây đầu khi connections chưa warm, cũng không bỏ **recovery phase**: một hệ thống trở lại p95 bình thường nhưng pool slots không được trả sau cancel vẫn có thể sập ở lần chạy tiếp.

### Arrival-rate step và concurrency cap

Một **arrival target 200 req/s** và **concurrency cap 100** có thể không tương thích khi latency tăng. Cần báo số requests bị:
- queued (có admission wait);
- dropped/late start (scheduled nhưng không phát đúng lúc);
- rejected (bulkhead/circuit admission);
- timed out;
- completed correctly.

Không “bù” những requests bị drop bằng cách cho generator chạy vô hạn thêm sau test window rồi gọi là đã đạt 200 req/s trong thời gian ban đầu.

### Soak tests cho leaks

Trong long-running test, quan sát:
- live heap **sau GC**, allocation rate, full GC pauses, direct/off-heap buffers;
- active/idle/pending connections, sockets in TIME_WAIT, pool lease expiries;
- thread counts, coroutine/reactor subscriptions, executor queues;
- CPU load và network throughput;
- DNS rotation / certificate changes trong môi trường kiểm thử nếu đây là failure mode yêu cầu;
- số requests hoàn thành/failed theo từng 5 phút, tránh chỉ xem average toàn 2 giờ.

Một biểu đồ heap tăng dần **trước GC** chưa đủ kết luận leak; cần phân tích live-set after GC, allocation profile, resource ownership và data retention của test harness.


## 10. Thu thập kết quả: throughput, goodput, latency và tài nguyên

Một load test cần báo cáo **hai lớp kết quả**: những gì load generator cố gắng tạo, và những gì HTTP client/ứng dụng thực sự hoàn tất theo hợp đồng.

### Counters và tỉ lệ bắt buộc

```text
planned_arrivals             60,000
started_operations           59,800
completed_operations         59,200
contract_valid_successes     58,800
http_429                        100
http_5xx                        100
network_timeouts                100
contract_invalid                 80
cancelled_or_deadline            20
dropped_before_start            200
still_inflight_at_cutoff        600
retry_http_attempts            1,000
```

Đây là số liệu **giả định minh họa**: 58.800 valid + 100 HTTP 429 + 100 HTTP 5xx + 100 network timeouts + 80 contract invalid + 20 cancelled/deadline = 59.200 terminal completions; 59.200 completed + 600 in-flight = 59.800 started; 59.800 started + 200 dropped = 60.000 planned. Khi tổng hợp thực, các tập terminal/in-flight/drop phải được định nghĩa **không đếm đôi** và phân biệt trạng thái của một logical operation với HTTP attempts do retry; 1.000 retry attempts ở đây là một thống kê **riêng**, không được cộng vào logical calls.

Ví dụ các công thức:

\[
\text{arrivalAdherence} =
\frac{\text{started on schedule}}{\text{planned arrivals}}
\]

\[
\text{throughput} =
\frac{\text{operations completed during measurement window}}{\text{window seconds}}
\]

\[
\text{goodput} =
\frac{\text{contract-valid, on-time logical completions}}{\text{window seconds}}
\]

\[
\text{errorFraction} =
\frac{\text{eligible failed/deadline operations}}{\text{eligible operations}}
\]

Nếu một operation kết thúc **sau** measurement window, cần quy tắc accounting nhất quán: đo theo start cohort hay completion interval, có grace period/timeout và thống kê in-flight. Không lấy `N started` chia cho toàn thời lượng rồi gọi là achieved throughput nếu hàng nghìn calls chưa hoàn thành.

### Latency distribution, không chỉ average

Nên báo ít nhất `p50`, `p90`, `p95`, `p99`, max, median, sample count, timeout fraction và fraction vượt deadline. Khi có histograms:
- Trên mỗi provider/operation và mỗi workload size bucket.
- Ghép histogram buckets của các pods trước khi tính cluster percentile.
- Không lấy trung bình p95 các pods; không dùng một p99 từ mẫu 20 requests.
- Làm rõ **timeout/cancel/dropped** có được tính vào percentile không; chúng không được biến mất khỏi SLO báo cáo.

Một phép đo `p95=180 ms` chỉ trên requests thành công, trong khi 12% requests timeout ở 3 giây, có thể rất đánh lừa. Báo percentile của valid completions **cùng** timeout/drop/error counts và deadline-violation fraction. Với SLO “99% đúng hạn”, dùng tỉ lệ mọi eligible operations hoàn tất trước deadline làm chỉ số chính.

### Phân loại outcome có tính nghiệp vụ

| Attempt outcome | Logical outcome có thể là | Ghi chú |
| --- | --- | --- |
| 200 + đúng contract | Success | Với paging, còn phải hoàn tất các pages |
| 200 nhưng body thiếu/JSON sai | Contract invalid | Không tính goodput |
| 202 Accepted | Pending | Chưa phải business-complete |
| 404 expected cho optional lookup | Có thể là kết quả hợp lệ | Do contract quyết định |
| 429 | Throttled | Cần tách provider quota/client load |
| 503/504 | Upstream/proxy failure | Có thể retry bounded nếu an toàn |
| DNS/TCP/TLS failure | Không có HTTP status | Classify theo phase |
| Timeout sau POST side effect | UNKNOWN | Không tự coi remote operation failed |
| Circuit breaker reject / local queue drop | Not started/rejected | Không tính là provider attempt |
| Caller cancel | Cancelled | Policy SLO eligibility phải công bố |

### Resource metrics

Ngoài request data, đo:
- client CPU utilisation, process/container CPU throttling, GC pauses/allocation rate/live heap;
- direct buffers/off-heap, file descriptors, socket count và network bytes/s;
- connection pool active/idle/pending/acquire wait/timeout;
- executor/scheduler queue depth, blocked threads, Reactor event-loop latency;
- server/mock provider CPU, queue time, error rate và request bytes;
- retries per operation, token refreshes, TLS handshakes, cache-hit ratio;
- errors by cause và phase, **không** biến exception messages thành high-cardinality labels.

### Giới hạn memory theo concurrency × buffer

Nếu 200 requests đồng thời mà mỗi request materialize 4 MiB byte array, riêng raw payloads có thể cần ~800 MiB **chưa tính copies, object graphs và Netty buffers**. Không dùng công thức đó như exact heap prediction; nó là cảnh báo sizing. Nếu streaming bounded theo chunk 64 KiB, active buffer footprint có thể thấp hơn nhiều, nhưng phải đo actual allocations, data retention, parsing và backpressure.

## 11. JDK `HttpClient`: một closed-loop benchmark giới hạn concurrency

Ví dụ Java 21 dưới đây đo **đúng N GET fixture requests** với **C worker threads cố định** và một shared `HttpClient`. Đây là **closed-loop**: khi một request kết thúc, worker mới phát request tiếp theo. Nó chủ yếu kiểm tra request execution + full small response materialization, không phải arrival-rate open-loop.

Chỉ dùng với **test server đã được phê duyệt** trả response nhỏ, predictable. Ví dụ dùng `ofByteArray()` để giảm code; **không dùng unbounded body materialization để test 32 MiB hoặc nội dung không tin cậy**.

### Chương trình minh họa độc lập

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public final class ClosedLoopHttpClientBench {
    record Sample(long latencyNanos, String result, int bytes) {}

    public static void main(String[] args) throws Exception {
        final int totalRequests = 5_000;
        final int concurrency = 32;
        final int expectedBytes = 64 * 1024;
        final URI fixture = URI.create(
                "http://127.0.0.1:8089/fixture?size=65536");

        HttpClient http = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .connectTimeout(Duration.ofSeconds(1))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(fixture)
                .GET()
                .header("Accept", "application/octet-stream")
                .timeout(Duration.ofSeconds(3))
                .build();

        AtomicInteger next = new AtomicInteger();
        ConcurrentLinkedQueue<Sample> samples =
                new ConcurrentLinkedQueue<>();
        CountDownLatch gate = new CountDownLatch(1);
        ExecutorService workers =
                Executors.newFixedThreadPool(concurrency);
        List<Future<?>> tasks = new ArrayList<>();

        long wallStarted = System.nanoTime();

        try {
            for (int worker = 0; worker < concurrency; worker++) {
                tasks.add(workers.submit(() -> {
                    try {
                        gate.await();
                        while (!Thread.currentThread().isInterrupted()) {
                            int sequence = next.getAndIncrement();
                            if (sequence >= totalRequests) {
                                break;
                            }
                            samples.add(one(http, request, expectedBytes));
                        }
                    } catch (InterruptedException interrupted) {
                        Thread.currentThread().interrupt();
                    }
                }));
            }

            gate.countDown();
            for (Future<?> task : tasks) {
                task.get();
            }
        } finally {
            gate.countDown();
            workers.shutdownNow();
        }

        double seconds =
                (System.nanoTime() - wallStarted) / 1_000_000_000.0;
        long ok = samples.stream()
                .filter(s -> "fixture_ok".equals(s.result())).count();
        long timeout = samples.stream()
                .filter(s -> s.result().contains("timeout")).count();
        List<Long> successLatencyNanos = samples.stream()
                .filter(s -> "fixture_ok".equals(s.result()))
                .map(Sample::latencyNanos)
                .sorted()
                .toList();

        long p95Nanos = successLatencyNanos.isEmpty()
                ? -1L
                : successLatencyNanos.get(
                    (int) Math.ceil(0.95 * successLatencyNanos.size()) - 1);

        System.out.printf(
                "planned=%d recorded=%d ok=%d timeout=%d%n",
                totalRequests, samples.size(), ok, timeout);
        System.out.printf(
                "wall=%.3fs completedRate=%.2f/s goodput=%.2f/s%n",
                seconds, samples.size() / seconds, ok / seconds);
        System.out.printf(
                "valid-response p95=%.2f ms (failures excluded)%n",
                p95Nanos < 0 ? Double.NaN : p95Nanos / 1_000_000.0);
    }

    private static Sample one(
            HttpClient http, HttpRequest request, int expectedBytes) {
        long began = System.nanoTime();
        try {
            HttpResponse<byte[]> response =
                    http.send(request, HttpResponse.BodyHandlers.ofByteArray());

            int bytes = response.body().length;
            String outcome = response.statusCode() == 200
                    && bytes == expectedBytes
                    ? "fixture_ok"
                    : "invalid_status_or_size";
            return new Sample(System.nanoTime() - began, outcome, bytes);
        } catch (HttpConnectTimeoutException e) {
            return new Sample(System.nanoTime() - began,
                    "connect_timeout", 0);
        } catch (HttpTimeoutException e) {
            return new Sample(System.nanoTime() - began,
                    "request_timeout", 0);
        } catch (IOException e) {
            return new Sample(System.nanoTime() - began,
                    "transport_error", 0);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return new Sample(System.nanoTime() - began,
                    "cancelled", 0);
        }
    }
}
```

**Điểm đúng và hạn chế của harness:**

- `totalRequests` là **số jobs được lên lịch trong closed-loop**; khi không bị interrupt, mỗi worker lấy một sequence ID duy nhất. In `recorded` để phát hiện thiếu samples.
- `samples` chứa một entry cho mỗi request được xử lý, nhưng việc giữ tất cả entries trong memory chỉ phù hợp test nhỏ. Với N hàng triệu, dùng histogram/streaming counters, không giữ mọi samples.
- `fixture_ok` chỉ chứng minh HTTP 200 và **đúng byte length** trong một binary fixture test. Nó **không** chứng minh JSON đúng, account đúng hoặc business success. Với DTO, bắt buộc parse và validate đúng contract.
- `ofByteArray()` chờ body được materialize và có thể sử dụng nhiều heap; chỉ dùng khi test server có response size được bảo đảm. BodyHandlers không có size cap tự động chỉ từ `expectedBytes`.
- `HTTP_1_1` được chọn chủ ý để xác định biến protocol. Khi so HTTP/2, thay setting và **ghi actual negotiated response.version()** chứ không tin option “preferred” sẽ luôn được server chấp nhận.
- `System.nanoTime()` là đồng hồ đơn điệu để đo elapsed duration; không dùng `currentTimeMillis()` cho timing.
- `wallStarted` bao gồm thời gian khởi tạo tasks/gate và completion; có thể di chuyển mốc sau warm-up cho steady-state, nhưng phải ghi rõ.
- `p95` trong snippet chỉ dành cho fixture-success samples; **đi kèm timeout/failed counts** và không dùng nó một mình làm SLO.
- Một fixed-thread-pool được dùng làm load generator; nếu concurrency rất cao, worker scheduling và threads cũng thành bottleneck. Java 21 virtual threads là một lựa chọn cho blocking IO workload, nhưng **không làm remote provider nhanh hơn** hoặc bỏ qua pool limits.

### Cách chạy test mà không lẫn warm-up

Chạy hai pha tách biệt: một pha warm-up ngắn không dùng để tính steady-state, rồi tạo một cohort mới và đo. Nếu reuse cùng client để test warm behavior, đừng tự reset pool/DNS/TLS session trong lúc chuyển pha. Có thể chạy nhiều lần ở cùng cấu hình, xen kẽ thứ tự A/B khi so client implementations để giảm bias do JIT/CPU/network.

## 12. Bounded streaming và async: đừng đo memory OOM như “throughput”

Khi response vài MiB trở lên, cần đo cả **số bytes đọc được**, **thời gian đọc đến EOF** và việc **close body** khi timeout/cancel. Với JDK streaming:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static long fetchAndDrainBounded(
        HttpClient http, HttpRequest request, long maxBytes)
        throws IOException, InterruptedException {

    HttpResponse<InputStream> response =
            http.send(request, HttpResponse.BodyHandlers.ofInputStream());

    // Với stream handler, thời điểm send() trả về có thể sớm
    // hơn lúc body được đọc xong.
    try (InputStream body = response.body()) {
        if (response.statusCode() != 200) {
            throw new IOException("Unexpected fixture status");
        }
        byte[] chunk = new byte[32 * 1024];
        long bytes = 0;
        int n;
        while ((n = body.read(chunk)) != -1) {
            if (n > maxBytes - bytes) {
                throw new IOException("Fixture exceeds byte cap");
            }
            bytes += n;
            // Nếu production parse stream/chunk, làm việc đó tại đây.
        }
        return bytes;
    }
}
```

Hàm cần được gọi trong phạm vi **absolute deadline** do harness/worker quản lý và ghi latency **từ trước khi send đến sau drain/validation**. `HttpRequest.timeout` khi dùng `BodyHandlers.ofInputStream()` không phải cam kết giới hạn tuyệt đối toàn bộ thời gian user code đọc `InputStream`. Phải thiết kế cancellation/close và read-progress timeout phù hợp với stack, kiểm thử slow trickle và blocked read.

### Bounded concurrency không đồng nghĩa bounded memory nếu mỗi request giữ body quá lớn

Nếu cho phép 100 in-flight và mỗi response 16 MiB được materialize, raw arrays có thể chiếm tới khoảng 1,6 GiB trước khi tính copies. Trái lại, body được stream từng 32 KiB có thể giảm buffers tạm, nhưng **consumer chậm** vẫn giữ connection slot lâu, tạo queueing; phải đo throughput/flow control.

### Với `HttpClient.sendAsync(...)`

`sendAsync` trả `CompletableFuture` và có thể tận dụng asynchronous transport, nhưng một vòng lặp tạo 1.000.000 futures ngay tức thì là **unbounded open-loop** sai: memory và pending requests tăng không kiểm soát. Dùng:
- semaphore/admission limiter có số permits xác định;
- một lịch arrival rate có deadline và bounded queue;
- record scheduled/start/completed/drop counts;
- timeout/cancel với hiểu biết rằng cancel future **không chứng minh remote side effect chưa xảy ra**;
- a completion callback giải phóng permits **khi request/response resources thực sự đã kết thúc**;
- giới hạn duration/size của body decode.

**Bẫy:** `future.orTimeout(...)` hoàn tất future exceptionally, nhưng không nên giả định mọi underlying socket/body work đã dừng ngay. Nếu release semaphore permit chỉ vì future timeout trong khi network resource vẫn chạy, concurrency thực có thể vượt cap. Với HTTP write side effects, phải phối hợp cùng idempotency/reconciliation contract.

### Đo JSON mapping riêng rồi ghép vào end-to-end

JMH phù hợp microbenchmark deserialization/Jackson allocations ở mức method/process, **không nên dùng nó như một công cụ chứng minh RPS network của ứng dụng**. Có thể đo parser với representative payloads (warmup/forks/blackhole đúng quy trình) rồi xác minh lại bằng HTTP integration benchmark. End-to-end measurements vẫn phải bao gồm TLS/pool/network/body validation và business mapping.


## 13. Spring `RestClient`: so sánh công bằng khi đọc hết body

Spring Framework 6.1+ cung cấp `RestClient` đồng bộ. Một benchmark RestClient có thể tái sử dụng cấu trúc **fixed-worker closed-loop** của mục 11, thay hàm thực hiện request bằng adapter tương ứng. Nhưng điều kiện phải giống nhau: request method/URI, response size, body consumption, connection reuse, authentication, TLS, timeout, redirect và retry policy.

### Adapter đọc một fixture với giới hạn bytes

```java
import java.io.IOException;
import java.io.InputStream;

import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record FixtureResponse(int status, long bytes, boolean valid) {}

final class RestClientFixtureReader {
    private static final long MAX_RESPONSE = 4L * 1024 * 1024;
    private final RestClient client;

    RestClientFixtureReader(RestClient client) {
        this.client = client;
    }

    FixtureResponse read(int expectedBytes) {
        if (expectedBytes < 0 || expectedBytes > MAX_RESPONSE) {
            throw new IllegalArgumentException("Unsafe fixture size");
        }

        return client.get()
                .uri(builder -> builder.path("/fixture")
                        .queryParam("size", expectedBytes)
                        .build())
                .accept(MediaType.APPLICATION_OCTET_STREAM)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    long actual = 0;
                    byte[] buffer = new byte[8192];

                    try (InputStream body = response.getBody()) {
                        int n;
                        while ((n = body.read(buffer)) != -1) {
                            if (n > MAX_RESPONSE - actual) {
                                throw new IOException(
                                        "Fixture body exceeds limit");
                            }
                            actual += n;
                        }
                    }

                    return new FixtureResponse(status, actual,
                            status == 200 && actual == expectedBytes);
                });
    }
}
```

**Đây là binary fixture test**, không kiểm tra JSON schema. Với API thực tế, phải deserialize và validate business fields sau body consumption; nếu một `200` có 64 KiB sai định dạng, `FixtureResponse.valid()` chưa đủ để gọi thành công domain.

### Cấu hình HTTP request factory phải được ghi

```java
import org.springframework.web.client.RestClient;

// Cấu hình transport/pool/TLS/timeout/redirect ở production-like
// ClientHttpRequestFactory, cung cấp bởi Spring Boot hoặc cấu hình riêng.
RestClient rest = RestClient.builder()
        .baseUrl("http://127.0.0.1:8089")
        // .requestFactory(configuredFactory)
        .build();

RestClientFixtureReader reader =
        new RestClientFixtureReader(rest);
```

Tính công bằng yêu cầu **ghi rõ request factory** dùng JDK, Apache HttpClient 5, SimpleClientHttpRequestFactory hay loại khác. Các factory có connection pool, DNS, retry và timeout behavior khác nhau. Nếu một RestClient được build bằng factory mới cho **mỗi request**, benchmark sẽ đo anti-pattern hơn là năng lực của framework.

### Trường hợp dễ đo sai

- Dùng `retrieve().toBodilessEntity()` cho RestClient nhưng `BodyHandlers.ofByteArray()` cho JDK; cả hai không đo cùng work.
- Đặt `maxConnections=20` cho Apache HttpClient nhưng cho JDK/Netty 200 concurrent active attempts.
- Bật gzip một bên, identity bên kia; network bytes và CPU decompress khác.
- Dùng `@Cacheable` ở RestClient adapter rồi gọi nó “HTTP throughput”.
- Để một provider trả HTTP 404 cực nhanh do dữ liệu không tồn tại, trong khi client kia nhận 200 1 MiB.
- Chạy blocking RestClient calls ngay trên Netty event-loop của một WebFlux server, gây scheduler bottleneck không liên quan thư viện.

Mục tiêu benchmark không phải “chứng minh async luôn nhanh hơn blocking”, mà là tìm **performance envelope** cho kiến trúc và resource budgets thực tế.

## 14. Spring `WebClient`: bounded `flatMap`, body codec và concurrency

Với WebClient, `Flux.range(0, N).flatMap(..., concurrency)` là một cách tạo **closed-loop workload**: số publishers active được giới hạn, khi một response hoàn thành thì request kế tiếp mới được subscribe. Nó **không** tự là mô hình 200 scheduled arrivals/s.

### Ví dụ WebClient với 50 in-flight requests tối đa

```java
import java.time.Duration;
import java.util.List;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record ReactiveSample(long elapsedNanos, boolean valid,
                      int decodedBytes, String outcome) {}

final class WebClientClosedLoopBench {
    private final WebClient client;

    WebClientClosedLoopBench(WebClient client) {
        this.client = client;
    }

    List<ReactiveSample> run(int n, int concurrency,
                             int expectedBytes) {
        if (n < 1 || n > 20_000 ||
                concurrency < 1 || concurrency > 200 ||
                expectedBytes < 0 || expectedBytes > 256 * 1024) {
            throw new IllegalArgumentException("Unsafe bench parameters");
        }

        return Flux.range(0, n)
                .flatMap(i -> Mono.defer(() -> {
                    long started = System.nanoTime();
                    return client.get()
                            .uri(builder -> builder.path("/fixture")
                                    .queryParam("size", expectedBytes)
                                    .build())
                            .accept(MediaType.APPLICATION_OCTET_STREAM)
                            .exchangeToMono(response -> {
                                int status =
                                        response.statusCode().value();
                                return response.bodyToMono(byte[].class)
                                        .defaultIfEmpty(new byte[0])
                                        .map(bytes -> new ReactiveSample(
                                                System.nanoTime() - started,
                                                status == 200 &&
                                                    bytes.length == expectedBytes,
                                                bytes.length,
                                                status == 200 &&
                                                    bytes.length == expectedBytes
                                                  ? "fixture_ok"
                                                  : "invalid_status_or_size"));
                            })
                            .timeout(Duration.ofSeconds(3))
                            .onErrorResume(error -> Mono.just(
                                    new ReactiveSample(
                                            System.nanoTime() - started,
                                            false, 0,
                                            "failed_or_timeout")));
                }), concurrency)
                // Chỉ dùng collectList cho N hạn chế trong test này.
                .collectList()
                // Đây là TEST DRIVER main thread, không phải Netty event loop.
                .block(Duration.ofMinutes(5));
    }
}
```

Code giả định một mock provider trả nội dung binary nhỏ, `WebClient` đã được cấu hình codec memory cap đủ cho `expectedBytes`, timeout/connection pool và approved test origin. Với `bodyToMono(byte[].class)`, body được materialize, nên ví dụ chỉ cho response tối đa 256 KiB. Với response 8 MiB, dùng `DataBuffer` streaming/NDJSON/Flux theo production path, kiểm tra release và backpressure.

Ví dụ cấu hình codec cap cho client test nhỏ (không thay thế giới hạn encoded/decoded bytes ở egress và upstream):

```java
WebClient fixtureClient = WebClient.builder()
        .baseUrl("http://127.0.0.1:8089")
        .codecs(config -> config.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
```

### Vì sao code dùng `Mono.defer(...)`?

Lúc benchmark, đồng hồ bắt đầu **khi publisher được subscribe**, không khi tất cả publishers mới được tạo để chờ `flatMap`. Nếu đặt `long started = System.nanoTime()` ở ngoài, một số requests có thể đo cả thời gian nằm trong danh sách “chưa subscribe”, làm sai latency boundary. Trong open-loop, ngược lại, ta **cần** đo planned-to-actual-start delay — hai đại lượng phải được tách.

### Một số giới hạn của đoạn mã

- `flatMap(..., concurrency)` giới hạn số inner publishers đang active, không cam kết chính xác TCP connection count. HTTP/2 multiplex và pool rules quyết định connections/streams.
- `onErrorResume` ở ví dụ gom failures thành một category nhằm minh họa; production cần tách `429`, `503`, DNS, TLS, pool acquire, timeout, schema error. Không tự gọi mọi error là provider down.
- Với code hiện tại, response HTTP 503 vẫn được **đọc body**, trả `valid=false` và outcome `http_error`. Nếu body lỗi cực lớn, cũng phải có cap.
- `collectList()` giữ toàn bộ N samples trong memory. Dùng counters/histograms streaming hoặc bounded aggregation khi N rất lớn.
- `block(Duration...)` chỉ chạy ở thread của test driver; **không** gọi `block()` bên trong event-loop.
- Nếu đang dùng Micrometer Observation, không đặt hai timing interceptors cùng tên gây double-count.
- Khi đo JSON business path, phải thêm deserialize/validation và tương tác schema y hệt production, không giữ binary fixture rồi kết luận về tốc độ JSON.
- Một `Mono.timeout` không rollback tác động ở upstream. Với POST side effects phải có idempotency/reconciliation; benchmark chỉ nên dùng GET hoặc fake provider.

### ConnectionProvider và so sánh Apache/JDK/Netty

Để so sánh WebClient và RestClient trong một workload:
- đặt cùng **tổng in-flight operations** và cùng intended arrival rate khi dùng generator open-loop;
- áp các hạn mức outbound connections/streams tương đương và ghi actual negotiated protocol;
- bật histogram per-operation và pool pending/acquire metric;
- đo CPU/heap/direct memory/thread count riêng;
- tắt retry ở cả hai khi tìm baseline transport, rồi bật **cùng retry policy** trong thử nghiệm resilience riêng.

Không chọn maxConnections theo kiểu “WebClient 500, RestClient 20” rồi suy rằng reactive nhanh gấp 25 lần.

## 15. Bộ sinh tải arrival-rate (k6) và ranh giới đo HTTP client thực

Một công cụ như **k6** có thể sinh tải HTTP **đến service đang kiểm thử**. Nó không tự đo các calls mà JDK HttpClient/WebClient **bên trong service** gửi tới downstream. Vì vậy, cần hai lớp số liệu:

```mermaid
flowchart LR
  K["k6 scheduled arrivals"] --> A["API under test"]
  A --> B["JDK HttpClient / RestClient / WebClient"]
  B --> C["Approved test provider"]
  B --> M["Client attempt + pool + logical operation metrics"]
  A --> E["End-to-end API latency"]
  K --> D["k6 planned/started/dropped, HTTP req duration"]
```

Nếu chỉ dùng k6 GET thẳng tới một mock provider, ta đang đo k6 → mock provider chứ **không** đo adapter Java. Để đo lớp Java HTTP client, đưa load qua endpoint ứng dụng **có đi qua adapter** và thu metrics/spans tại client, hoặc dùng một Java driver trực tiếp gọi adapter đã thiết kế.

### Ví dụ k6 open-loop: 200 arrivals/s trong 5 phút

```javascript
import http from "k6/http";
import { Rate } from "k6/metrics";

const businessValid = new Rate("business_valid");

export const options = {
  scenarios: {
    outbound_read: {
      executor: "constant-arrival-rate",
      rate: 200,
      timeUnit: "1s",
      duration: "5m",
      preAllocatedVUs: 100,
      maxVUs: 300,
      gracefulStop: "30s"
    }
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"],
    dropped_iterations: ["count==0"],
    business_valid: ["rate>0.999"]
  }
};

export default function () {
  // Test-only API chạy outbound Java client trong service.
  const response = http.get(
    "https://test-gateway.example/bench/outbound?responseBytes=65536",
    {
      headers: { Accept: "application/json" },
      tags: { operation: "fixture_read" },
      timeout: "3s"
    }
  );

  let valid = false;
  if (response.status === 200) {
    try {
      valid = response.json("state") === "COMPLETE";
    } catch (_) {
      valid = false;
    }
  }
  businessValid.add(valid);
}
```

**Điều kiện áp dụng:**
- Endpoint `/bench/outbound` phải là **test-only operation đã phê duyệt**, không cho phép arbitrary target URL (tránh SSRF), không lộ credential/payload, và thực sự gọi adapter Java.
- `preAllocatedVUs`/`maxVUs` là capacity của load generator k6, **không** là concurrency giới hạn của WebClient. Kiểm tra `dropped_iterations` và achieved iteration rate.
- `http_req_duration` ở k6 là latency từ k6 đến **API của ứng dụng** theo quy tắc k6, không phải riêng time-to-headers/bytes của outbound Java adapter. Kết hợp application telemetry để tách.
- `business_valid` minh họa kiểm tra JSON state; real contract có thể cần ID/account/amount/schema/snapshot validation. Một 200 không tự đủ.
- `http_req_failed` dựa trên response expectation của k6; tùy app contract, 404 hợp lệ có thể cần custom expected-response policy.
- Giá trị threshold `500 ms` và `99.9%` chỉ là ví dụ, phải dựa trên SLO đã chọn.
- Không dùng host giả này như target thực. Chỉ chạy trên test environment và quota được cho phép.

### Hãy xem `dropped_iterations` như một phép đo có ý nghĩa

Nếu yêu cầu 200 arrivals/s nhưng VUs không đủ, k6 có thể drop iterations. Khi đó:
- p95 trên các requests thực sự chạy có thể vẫn thấp;
- target load **chưa thật sự được thực hiện**;
- kết quả phải ghi `planned vs started vs dropped`, thay vì tuyên bố “hệ thống chịu 200 RPS”.

Nếu generator CPU chạm 100%, network từ máy generator bão hòa hoặc TLS setup của generator quá đắt, hãy phân biệt **generator-limited** với **server/client-limited**. Có thể tách generator host, phân tán load được kiểm soát, hoặc giảm monitoring overhead trước khi kết luận hệ thống không đáp ứng.

### k6 open-loop và Java closed-loop bổ trợ nhau

| Câu hỏi | Bài test phù hợp |
| --- | --- |
| C=20, 100, 200 thì HTTP client/pool bão hòa ở đâu? | Java closed-loop + resource metrics |
| 200 incoming requests/s khi downstream đột ngột chậm 5× thì sao? | k6 arrival-rate + internal HTTP client instrumentation |
| REST JSON 64KiB parse tốn CPU bao nhiêu? | JMH parser microbenchmark + full integration check |
| 1 MiB response streamed có dùng O(1) buffer/chunk không? | Java streaming test + memory/GC/netty buffer telemetry |
| Hệ thống có giữ p99 và goodput qua một giờ không? | Soak test với capacity + no-leak checks |


## 16. Fault injection dưới tải: timeout, 429/503, body chậm và backpressure

Đo hiệu năng chỉ trong happy path sẽ bỏ qua đúng những điều khiến HTTP client mất ổn định khi provider chậm. Có thể dùng test provider chủ động trả status/delay/body-size theo một **kịch bản fault được ghi trước**.

### Ma trận lỗi cần kết hợp với RPS, concurrency và size

| Fault | Workload áp dụng | Cần kiểm tra |
| --- | --- | --- |
| 1% request nhận `429 Retry-After` | 200 scheduled req/s, 10 KiB | Retry budget, rate limiter, không phát overload |
| 5% request nhận `503` | 100 in-flight, 64 KiB | Status taxonomy, bounded retries, goodput |
| Response header delay 2 s | 100 req/s, timeout 1 s | Timeout/deadline và queue release |
| HTTP 200 rồi body truyền chậm | 50 in-flight, response 4 MiB | **Full-body** latency, read progress, stream close |
| Disconnect giữa body | 100 in-flight, 1 MiB | Không parse incomplete payload thành valid result |
| Reset connection sau POST request | Fake provider idempotent only | Outcome UNKNOWN/reconciliation, không double-charge |
| DNS lookup failure | Cold/reconnection cohort | DNS error không có HTTP status |
| TLS cert/hostname invalid | Test TLS origin | Fail closed, không tắt cert verification |
| Pool max=20 nhưng C=200 | Closed-loop small body | Pending acquire/timeout/cancellation, không queue vô hạn |
| Slow provider trong burst | 100 → 800 arrivals/s | Dropped arrivals, backlog/circuit/bulkhead |
| Network throughput cap | 250 req/s × 1 MiB | Bandwidth bottleneck, bytes decoded vs on-wire |
| Compression 4:1 vs identity | C=100, 1 MiB decoded | CPU decode vs network bytes |
| Provider 202 pending | Real workflow fake endpoint | HTTP completion khác business completion |
| Pagination fail ở page cuối | Logical list-collection workload | Complete vs partial/failed, pages per operation |

Lỗi phải có **tỷ lệ đủ ổn định** để so sánh, ví dụ fixed seed hoặc deterministic response script; nhưng không giả vờ một script cố định đo được sự ngẫu nhiên của internet thực. Chạy nhiều repetitions với seed khác nhau để đánh giá variance.

### MockWebServer tạo response chậm và bị cắt

Ví dụ JUnit/JDK với OkHttp MockWebServer 4.x, chỉ trên localhost:

```java
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;

try (MockWebServer server = new MockWebServer()) {
    // Header có thể xuất hiện trước body.
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/octet-stream")
            .setBody("x".repeat(128 * 1024))
            .throttleBody(4096, 100, TimeUnit.MILLISECONDS));

    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Retry-After", "2")
            .setBody("{\"error\":\"temporarily_unavailable\"}"));

    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("y".repeat(128 * 1024))
            .setSocketPolicy(SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

    server.start();

    // Gọi JDK HttpClient/RestClient/WebClient dưới test ở đây.
    // Đo response status, bytes-read, latency, cancellation, retry.
    // Không suy rằng MockWebServer tự kiểm tra completeness.
}
```

**Giới hạn:** MockWebServer là test double, không chứng minh hiệu năng thực của một provider deployment; các knobs throttling/delay/socket policy có thể phụ thuộc library version và thời gian lập lịch OS. Với fixture 128 KiB, body đọc được có thể bị cắt tại các điểm khác nhau; test nên assert **contract-valid vs incomplete** và cleanup thay vì phụ thuộc exact byte offset.

Khi chạy load generator cùng host với MockWebServer, đo CPU, thread pools và memory **của cả hai**. Nếu mock server CPU bị bão hòa, throughput thu được có thể chỉ là sức của mock server.

### Cancellation phải giảm tài nguyên thực sự

Sau một benchmark timeout/burst:
- Outstanding requests/futures/Flux subscriptions có chấm dứt không?
- Pool pending acquires có về baseline không?
- `InputStream` và `DataBuffer` được close/release không?
- TCP connections active/idle có phù hợp pooling policy không?
- Thread count/heap live set có trở lại trạng thái ổn định sau GC không?
- Job queue có được bounded và drain theo policy không?
- Request **mới** có thành công qua cùng HTTP client/pool không?

Một benchmark dừng sau timeout mà còn hàng trăm requests chạy ngầm có thể làm kết quả run kế tiếp xấu đi. Điều này dễ xảy ra khi dùng `CompletableFuture.orTimeout(...)` và giả định underlying I/O đã được hủy hoàn toàn.

### Stop conditions và tránh gây hại

Bất kỳ test có rủi ro tải cao phải có:
- host/provider allowlist và test authorization;
- hard cap RPS/concurrency/duration/bytes;
- global abort nếu server 5xx vượt threshold, người dùng thật bị ảnh hưởng, CPU/memory sắp cạn, chi phí/quotas vượt giới hạn;
- limit retries, circuit/bulkhead và tránh queue không giới hạn;
- read-only/sandbox endpoints, không tạo payment/order side effects thật;
- recovery/cleanup step, có người chịu trách nhiệm quan sát;
- không chạy chaos network test trên production/third-party endpoint khi chưa có phê duyệt rõ.

**Tăng throughput tới khi nhà cung cấp sập** không phải mục tiêu của một benchmark có trách nhiệm. Mục tiêu là tìm **envelope sử dụng an toàn** và điểm mà system cần backpressure/reject thay vì để failure lan rộng.

## 17. Phân tích kết quả: tìm điểm bão hòa và trình bày kết luận có thể kiểm chứng

Sau khi chạy workload, kết quả thô thường gồm hàng nghìn timeseries/requests. Một báo cáo hữu ích phải cho thấy **ngưỡng chịu tải, độ trễ, tỉ lệ lỗi, tài nguyên chi phối và phạm vi kết luận**.

### Ví dụ báo cáo giả định

Giả sử đã warm-up, chạy closed-loop GET binary fixture trên dedicated test provider. Mỗi cấu hình được lặp lại nhiều lần; bảng sau **chỉ là dữ liệu minh họa, không phải kết quả chạy thực**.

| Run | C in-flight | Response size | Completed req/s | Valid results | p95 success latency | Pool pending / tình trạng |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| A | 20 | 16 KiB | 180 | 99,99% | 120 ms | Gần 0 |
| B | 100 | 16 KiB | 400 | 99,95% | 350 ms | Tăng nhẹ |
| C | 200 | 16 KiB | 405 | 98,0% | 1.500 ms | Pending lớn, timeout bắt đầu |
| D | 100 | 1 MiB | 120 | 99,8% | 1.300 ms | Network/GC cần kiểm tra |
| E | 50 | 1 MiB streaming | 115 | 99,9% | 800 ms | Heap có thể thấp hơn |

**Cách diễn giải hợp lý:**
- Tăng concurrency từ 20 lên 100 nâng throughput; từ 100 lên 200 gần như không tăng throughput nhưng p95 tăng mạnh và valid fraction giảm. Điểm C có thể đã vượt một bottleneck/queueing knee.
- Với 1 MiB, throughput giảm so 16 KiB; có thể do network bandwidth, decompression, CPU parser, heap/GC hoặc server fixtures. **Không kết luận nguyên nhân chỉ từ bảng**; xem bytes/s, CPU, heap, pending queue, server metrics.
- Run E có p95 tốt hơn run D nhưng concurrent cap khác; không được suy “streaming nhanh hơn materializing” chỉ từ hai cấu hình không tương đương. Cần **A/B với cùng C, size, protocol, server và CPU budgets**.

### Throughput plateau và latency knee

Một dấu hiệu saturation điển hình: khi C tăng, completed RPS tăng rồi chững lại, trong khi latency/queue/errors tăng. Không có một ngưỡng phổ quát cho mọi dependency. Tìm “knee” bằng **sweep các mức trước và sau** nơi throughput bắt đầu ít tăng nhưng tail latency và timeouts tăng mạnh; chọn operating point **thấp hơn điểm quá tải**, có headroom cho bursts và retry.

### Làm rõ nguyên nhân với các số đo phụ

| Nếu thấy | Kiểm tra tiếp |
| --- | --- |
| Throughput plateau, client CPU 100% | Parser, TLS, serialization, logging, JSON validation, CPU throttling |
| Throughput plateau, network interface gần cap | Payload bytes/s và compressed/decoded ratio |
| Pool pending cao, active=max | Client concurrency, leak, response time tăng, HTTP/2 streams |
| Connection count thấp nhưng request queue cao | HTTP/2 max streams, local semaphore/executor queue |
| p95 tăng với nhiều 429 | Quota/provider throttling, retries làm tăng attempt rate |
| 5xx thấp nhưng client timeouts cao | Requests không nhận HTTP response, per-phase timing |
| Live heap tăng sau mỗi run | Objects giữ lại, cached responses, buffering, fixture harness |
| GC cao khi chuyển 64 KiB → 1 MiB | Byte array copies, DTO object graph, codec buffers |
| Startup slow nhưng steady-state tốt | DNS/TLS/JIT/connection cold costs |
| p99 ở mỗi run dao động lớn | Sample count, GC, noisy neighbor, network fluctuations |
| Load generator dropped requests | Generator capacity hoặc target overload, phải phân biệt bằng metrics |

### Lặp lại thí nghiệm và tránh thiên lệch

- Ít nhất nhiều repetitions để kiểm tra run-to-run variability; đưa median/range hoặc confidence intervals khi phương pháp đủ cơ sở.
- Ghi commit/config/runtime/hardware, seed dữ liệu và workload manifest.
- Thay một biến chính mỗi lượt, dùng controlled A/B order nếu so libs.
- Tách warm-up khỏi measurement; ghi cold results nếu startup latency là nhu cầu.
- Kiểm tra các metrics của **cả load generator và target**.
- Ghi bản đồ topology: same host, same region, cross-region, proxy, NAT, LB, DNS cache.
- Không tự loại những run xấu khỏi kết luận vì “network không ổn” nếu mạng bất thường là một điều kiện production quan trọng.

### Mẫu báo cáo kỹ thuật đủ để review

```text
Experiment: partner-orders-read-64k
Scope: Order integration HTTP adapter, full response + JSON validate
Workload: 200 scheduled arrivals/s, 300 seconds, warm-up 120s
Request count: planned / started / completed / valid / dropped
Concurrency: observed in-flight p50/p95/max, upper safety cap
Data: request bytes; decoded response p50/p95/p99; compression ratio
Transport: HTTP version, TLS, DNS, pool, redirects, timeout/retry config
Results: goodput, p50/p95/p99, slow>500ms fraction,
         timeout/429/5xx/schema errors, retry amplification
Resources: client+provider CPU, heap, GC, direct memory, sockets,
           pool pending and network throughput
Limitations: e.g. mock provider on same host, no TLS, synthetic JSON
Conclusion: target SLO PASS/FAIL for this workload only
Action: recommended operating point, headroom and next experiment
```

Một kết luận đúng phải ở dạng:

> Với workload đã nêu và môi trường đo được phê duyệt, cấu hình B đáp ứng throughput 200 req/s và ngưỡng p95 mục tiêu; cấu hình C làm queue/timeout tăng mà throughput không cải thiện đáng kể. Cần tiếp tục xác minh trên staging TLS và payload mix thật trước khi áp dụng production.

Đừng viết “WebClient xử lý 400 RPS nên mọi API với WebClient sẽ xử lý 400 RPS” hoặc “500 connections luôn tốt hơn 100” — cả hai vượt xa những gì phép đo chứng minh.


## 18. Bài tập vận dụng và câu hỏi tự kiểm tra

### 18.1. Bài tập tính toán workload

**Bài 1 — Số request không tự xác định tải.** Hai đội cùng gửi 60.000 requests. Đội A gửi đều trong 5 phút, đội B gửi đều trong 1 giờ. Tính target RPS và giải thích vì sao cùng N không thể so sánh trực tiếp p95 nếu môi trường/provider có queue.

**Bài 2 — Little's Law.** Với 200 req/s ổn định và latency mean 0,5 s tính trên toàn operation, in-flight operations trung bình xấp xỉ bao nhiêu? Nếu mean tăng lên 2 s nhưng arrival rate không đổi, điều gì xảy ra khi cap C=150?

**Bài 3 — Bandwidth và memory.** Với 250 completed req/s, response decoded cố định 1 MiB, tính decoded bytes/s. Nếu cho phép 100 responses đồng thời materialize trọn 1 MiB, raw payload memory có thể xấp xỉ bao nhiêu trước khi tính copies/DTO/GC?

**Bài 4 — Goodput.** Một steady-state window 300 giây có 60.000 planned arrivals, 59.500 started, 58.000 contract-valid on-time completions. Tính achieved valid goodput và tỉ lệ planned arrivals có kết quả hợp lệ. Có được nói hệ thống “thành công 200 req/s” không?

**Bài 5 — Retry amplification.** 1.000 logical GET operations tạo 1.350 HTTP attempts do retries. Tính attempts per operation. Nếu một báo cáo sử dụng `350 attempt failures / 1.000 logical operations` để gọi là operation error rate, lỗi trong cách tính là gì?

**Bài 6 — Closed-loop vs open-loop.** Một benchmark 100 workers chạy nhanh ở 800 req/s lúc provider khỏe, nhưng chỉ 120 req/s khi provider chậm. Nếu người dùng thực vẫn đến với nhịp 400 req/s, benchmark đã bỏ sót tín hiệu gì?

**Bài 7 — Dữ liệu mixed size.** Một dịch vụ có 99% responses 2 KiB và 1% responses 16 MiB. Vì sao một workload fixed response 64 KiB không đại diện cho network/memory pressure dù mean size có thể nhìn gần một mức nhỏ?

### 18.2. Câu hỏi kiểm tra kiến thức

1. Ba trục tải bắt buộc của một phép đo HTTP client là gì?
2. `N total`, scheduled RPS và achieved throughput khác nhau như thế nào?
3. Một logical operation và HTTP attempt có khi nào bằng nhau? Khi nào khác?
4. Little's Law liên hệ những giá trị trung bình nào?
5. Vì sao không lấy p99 × RPS rồi tuyên bố đó là concurrency trung bình?
6. Closed-loop concurrency benchmark khác open-loop arrival benchmark ra sao?
7. Coordinated omission làm p99 có thể đẹp giả tạo thế nào?
8. Vì sao cần đo planned/start delay và dropped requests?
9. HTTP/2 multiplexing làm số TCP connections khác in-flight requests như thế nào?
10. `HttpClient.send()` với `BodyHandlers.ofInputStream()` đã đo đủ thời gian đọc body chưa?
11. Tại sao 1 MiB on-wire khác 1 MiB decoded?
12. Cùng 128 KiB, JSON nested rất sâu và một string dài có cùng CPU/GC cost không?
13. Response `200` thiếu required field được tính goodput không?
14. Vì sao HTTP `202 Accepted` chưa chắc hoàn tất business operation?
15. Khi POST timeout, có thể gửi lại với key mới để tăng throughput không?
16. Chạy nhiều requests có 404 do ID không tồn tại có thể tạo benchmark sai thế nào?
17. Warm-up khác cold-start measurement ở đâu?
18. Vì sao phải dùng cùng transport/protocol/pool/coding khi so RestClient và WebClient?
19. `Flux.flatMap(..., concurrency)` có cam kết một scheduled RPS cố định không?
20. Trong k6 `constant-arrival-rate`, `preAllocatedVUs` có đồng nghĩa HTTP client pool size không?
21. `dropped_iterations` tăng nói gì về mức tải thực sự đạt?
22. Vì sao k6 gọi API gateway chưa tự đo được latency của Java HTTP client nội bộ?
23. Khi TCP connect/TLS lỗi, có HTTP status để đưa vào failure numerator không?
24. Nếu p95 chỉ tính requests thành công nhưng 10% timeout, SLO có thể đã hỏng không?
25. Bị pool acquire timeout có nhất thiết phải tăng maxConnections không?
26. Tại sao tăng concurrency từ 100 lên 200 mà throughput không đổi, latency tăng là dấu hiệu cần dừng sweep?
27. Khi đo stream, vì sao phải kiểm tra bytes-to-EOF và close/release?
28. Vì sao một test dùng MockWebServer cùng JVM với client có thể bias?
29. Soak test nên theo dõi gì ngoài average heap?
30. Những thông tin tối thiểu nào phải có trong một benchmark report để người khác lặp lại?
31. Vì sao load generator cũng cần CPU/network metrics?
32. Khi fault injection, có được dùng endpoint thu tiền production để kiểm tra retry không?

### 18.3. Đáp án và lập luận ngắn

**Bài 1:** A có `60.000 / 300 = 200 req/s`; B có `60.000 / 3.600 ≈ 16,7 req/s`. Tải A cao hơn khoảng 12 lần, có thể tạo queue/saturation khác hẳn. **Bài 2:** `L≈200×0,5=100`; khi mean 2 s, ở trạng thái cân bằng cần khoảng 400 in-flight. Cap 150 buộc queue/drop/lower achieved rate. **Bài 3:** `250 MiB/s` decoded; raw arrays khoảng `100 MiB` cho 100×1 MiB, còn copies/DTO/GC làm cao hơn. **Bài 4:** `58.000/300 ≈ 193,3 valid ops/s`; `58.000/60.000 ≈ 96,67%` planned arrivals valid. Không thể báo đã đạt 200 **goodput**. **Bài 5:** `1,35 attempts/operation`; numerator attempts và denominator operations không cùng tập, có thể đếm lỗi nhiều lần trong một operation. **Bài 6:** Closed-loop tự giảm offered rate khi response chậm, bỏ qua backlog/arrivals có thể vẫn là 400/s và coordinated omission. **Bài 7:** 1% large bodies vẫn có thể chiếm phần lớn bytes/memory; test fixed 64 KiB không kiểm tra tail size và streaming.

**Đáp án trắc nghiệm mở:** (1) N, RPS/C, payload/response size. (2) N là tổng, RPS là nhịp lên lịch, throughput là hoàn tất thực. (3) Bằng nhau không retries/fanout; khác khi có retries/pages. (4) Mean in-flight, throughput và mean sojourn time. (5) Định luật dùng mean, không dùng percentile trực tiếp. (6) Completion-driven vs arrival-driven. (7) Không phát/ghi requests đáng lẽ đến trong pause. (8) Phát hiện generator/target không đạt offered load. (9) Một connection có nhiều streams. (10) Chưa chắc, phải đọc hết stream. (11) Compression/coding khác. (12) Không. (13) Không. (14) Pending/async. (15) Không; phải theo idempotency/UNKNOWN policy. (16) 404 thường xử lý nhanh và body nhỏ, không đại diện 200. (17) Cold tính DNS/TLS/JIT trước warm. (18) Tránh biến nhiễu. (19) Không. (20) Không, VUs là generator capacity. (21) Lượt được lên lịch nhưng không chạy; target load không đạt. (22) Cần instrument bên trong adapter. (23) Không. (24) Có. (25) Không, tìm resource/server/queue bottleneck. (26) Saturation knee. (27) Không close gây leak, chưa đọc hết thì chưa hoàn tất. (28) Tranh CPU/GC/scheduler. (29) Live heap after GC, direct memory, pool, threads, retries, rate stability. (30) Workload/seed, method, environment, time boundary, statuses, stats, resource limits, versions. (31) Để phân biệt generator-limited và target-limited. (32) Không; dùng fake/sandbox được phê duyệt.

## 19. Checklist triển khai và tài liệu tham khảo

### 19.1. Checklist xác định workload

- [ ] Ghi rõ **đối tượng đo**: serialization, HTTP adapter, integration layer hay user-facing end-to-end.
- [ ] Định nghĩa thành công theo **full body + schema/domain validation**, không chỉ HTTP 200.
- [ ] Xác định `N planned`, scheduled arrivals/s hoặc concurrency C, expected duration và admission cap.
- [ ] Chỉ rõ open-loop hay closed-loop, cách ghi scheduled/start/completed/dropped/queued.
- [ ] Phân biệt logical operations và HTTP attempts/pages, xác định retry policy.
- [ ] Dùng Little's Law theo **mean** và ranh giới đo nhất quán; không suy max C từ p99 như công thức chính xác.
- [ ] Ghi request–response decoded bytes, encoded/on-wire bytes và compression policy.
- [ ] Chọn size distribution/JSON shape/array depth đại diện, không chỉ một payload 10 KiB.
- [ ] Có request mix GET/POST/pagination, cache hit/miss, auth token, tenant/provider hợp lệ.
- [ ] Chạy các lát cắt baseline, concurrency sweep, size sweep, combined stress, burst, soak và fault case.
- [ ] Có warm-up, steady-state và recovery, cold-start test riêng khi quan trọng.
- [ ] Dùng deterministic seed/fixtures và lặp lại runs để đo variability.

### 19.2. Checklist cấu hình HTTP client

- [ ] Reuse HttpClient/RestClient/WebClient và connection pools; không tạo transport mới mỗi request.
- [ ] Ghi actual protocol HTTP/1.1/HTTP/2, TLS, proxy, DNS behavior, keep-alive và pool settings.
- [ ] Không so hai thư viện với limits/protocol/compression/DTO path khác nhau rồi quy mọi chênh lệch cho framework.
- [ ] Có connect, pool acquire, response/read và **absolute logical deadlines** phù hợp.
- [ ] Bounded concurrency, queue, response byte caps và decoded-size limits.
- [ ] Chọn body consumption tương đương: full JSON decode/validation hoặc bounded streaming, không chỉ status.
- [ ] Với RestClient blocking, tránh giữ DB transaction/Netty event-loop qua network.
- [ ] Với WebClient, `flatMap(concurrency)` giới hạn publisher active nhưng không tự tạo fixed arrival rate.
- [ ] Với JDK async, không tạo hàng triệu futures không kiểm soát và không coi timeout future là socket đã dừng.
- [ ] Nếu HTTP/2 multiplex, đo streams/pool pending thực thay vì suy từ TCP connections.
- [ ] Giới hạn retry ở một owner; không làm nhân tải qua generator + interceptor + gateway.
- [ ] Với write HTTP, chỉ test fake/sandbox có idempotency/cleanup và không coi timeout là proof chưa side effect.

### 19.3. Checklist đo lường và nghiệm thu

- [ ] Báo planned/started/completed/on-time-valid/dropped/failed và số còn in-flight.
- [ ] Tách throughput và **goodput**, attempt errors và logical operation failures.
- [ ] Đo p50/p90/p95/p99, slow fraction, timeouts và sample count; không chỉ mean.
- [ ] Xác định latency boundary headers/full-body/domain/scheduled-arrival, không trộn giữa runs.
- [ ] Với histogram, chọn buckets theo deadline và aggregate đúng trước percentile.
- [ ] Kiểm tra generator capacity: CPU/network, VUs/threads và dropped schedules.
- [ ] Kiểm tra target CPU, heap/direct memory/GC, connection pool, pending, network bytes/s.
- [ ] Có stop/abort conditions, phê duyệt phạm vi load test, không gây DoS cho provider ngoài ý muốn.
- [ ] Kiểm tra response 429/503, delayed headers/body, disconnect và cancellation cleanup.
- [ ] Kiểm tra recovery: pool/buffers/threads không leak, request mới sau fault thành công.
- [ ] Run reports có environment/runtime/version, test manifest, dữ liệu/seed, config và giới hạn tính đại diện.
- [ ] Nghiệm thu theo SLO và capacity **của workload được khai báo**, không diễn dịch thành “thông số chung cho mọi API”.

### 19.4. Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — request methods, statuses, connection-related semantics, retries và content.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — framing và HTTP/1.1 message exchange.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — multiplexed streams, flow control, connection behavior.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — caching và effects của cache-hit/miss.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP client, connection reuse, send/sendAsync.
- [Oracle Java — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request timeout, body publishers và method.
- [Oracle Java — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — streaming vs materialization, body lifecycle.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, HTTP request factories, message converters.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — WebClient request/response handling và codecs.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — pooled buffers, memory limits, release.
- [Reactor Core — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html) — `flatMap` concurrency, backpressure, operators.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection provider, acquire timeout, pooling, HTTP/2.
- [Micrometer — Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html) — timers, counters, distributions, tags.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/) — histogram aggregation, percentiles, limitations.
- [Grafana k6 — Constant Arrival Rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/) — open-loop arrival-rate generator và VUs.
- [Grafana k6 — Built-in Metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/) — duration, request count và dropped iterations.
- [OpenJDK — Java Microbenchmark Harness (JMH)](https://github.com/openjdk/jmh) — cách microbenchmark CPU/serialization đúng cách.
- [John D. C. Little — A Proof for the Queuing Formula L = λW (1961)](https://doi.org/10.1287/opre.9.3.383) — nền tảng quan hệ throughput, mean latency và average in-flight.
- [Google SRE Book — Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) — latency, traffic, errors và saturation.
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/) — backpressure, admission control và overload.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — controlled HTTP responses, throttling và fault injection.
