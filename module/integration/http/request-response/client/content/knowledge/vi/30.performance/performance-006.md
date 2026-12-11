# Ước lượng số request đang xử lý từ lưu lượng và độ trễ

## 1. Bài toán: HTTP client cần bao nhiêu request đồng thời?

Một ứng dụng Order Service gọi Inventory Service bằng HTTP. Dashboard cho biết:

- Trung bình có **120 lần gọi Inventory mỗi giây**.
- Mỗi lần gọi mất **250 mili giây** tính từ lúc bắt đầu đến khi hoàn tất.
- Ứng dụng dùng connection pooling, timeout, retry và circuit breaker để bảo vệ upstream.

Vậy tại một thời điểm có khoảng bao nhiêu lần gọi Inventory còn đang xử lý?

Nếu hệ thống tương đối ổn định:

```text
Số request đang xử lý trung bình
    ≈ Lưu lượng xử lý mỗi giây × Thời gian tồn tại của một request

    ≈ 120 request/giây × 0,250 giây
    ≈ 30 request
```

Kết quả **30 request** không có nghĩa luôn luôn đúng 30, không khẳng định phải tạo đúng 30 TCP connections và cũng không đồng nghĩa phải có 30 OS threads. Nó là **giá trị trung bình theo thời gian** của số công việc nằm trong một ranh giới đo đã được xác định, với giả thiết hệ thống đang ở trạng thái đủ ổn định.

Đây chính là ứng dụng của **định luật Little (Little's Law)** trong phân tích hiệu năng dịch vụ và HTTP client.

Bài thuộc chương **Hiệu năng** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, tập trung thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử mạng bất thường.

Sau bài này, bạn có thể:

1. Tính concurrency trung bình từ throughput và mean latency **cùng ranh giới đo**.
2. Phân biệt request logical, HTTP attempt, in-flight, pending queue, active connections và threads.
3. Giải thích các sai lệch do burst, timeout, retry, fan-out và hệ thống chưa ổn định.
4. Ước lượng nhu cầu pool/bulkhead ban đầu mà không dùng công thức một cách máy móc.
5. Đo và đối chiếu ước lượng với active-request gauge, latency histogram, request counters và pool metrics.
6. Thiết kế thí nghiệm tải và chẩn đoán hệ thống chậm hoặc quá tải.

> **Phạm vi:** Những công thức dưới đây giúp ước lượng và kiểm chứng. Chúng **không** thay thế load test, SLO, giới hạn của provider hay phép đo CPU/memory/network thực tế. Các ví dụ Java dùng Java 17+, Spring RestClient/WebClient và Micrometer/Reactor Netty tùy trường hợp; tên metrics/config phụ thuộc phiên bản và instrumentation.

## 2. Bốn khái niệm trước khi đặt vào công thức

| Ký hiệu | Đại lượng | Đơn vị | Ví dụ |
| --- | --- | --- | --- |
| `λ` (*lambda*) | Throughput: số công việc hoàn tất/đơn vị thời gian khi ổn định | request/s | 120 req/s |
| `W` | Mean residence time: thời gian **trung bình** một công việc ở trong hệ thống đang xét | giây/request | 0,25 s |
| `L` | Số công việc **trung bình theo thời gian** đang nằm trong hệ thống đó | request | 30 |
| `C` | Giới hạn concurrency hoặc resource slots do ta cấu hình | slot | 48 |

Định luật Little:

\[
\boxed{L = \lambda W}
\]

Đơn vị tự triệt tiêu:

\[
\frac{\text{request}}{\text{second}} \times
\frac{\text{second}}{\text{request}}
= \text{request}
\]

**Từ “trung bình” là bắt buộc:**

- `λ` đo theo một khoảng quan sát đủ đại diện; không phải peak của một điểm dữ liệu ngẫu nhiên.
- `W` là **mean**, không phải median/p95/p99.
- `L` là time-average count, không phải peak in-flight requests.
- Hệ thống phải có dòng công việc ổn định trong dài hạn và không tích lũy hàng đợi không giới hạn.
- Đầu vào và đầu ra phải nói về **cùng một tập công việc và cùng ranh giới**.

### 2.1. Sự khác biệt giữa offered load và achieved throughput

Giả sử load generator gửi 300 requests/s, nhưng provider chỉ hoàn tất 150 requests/s; 150 request/s còn lại bị giữ trong queue, timeout hoặc bị từ chối.

- **Offered arrival rate:** 300 requests/s.
- **Successful throughput:** Có thể chỉ 150 requests/s.
- **Completed attempt rate:** Có thể lớn hơn 150 nếu tính cả lỗi.
- **Admitted throughput:** Chỉ những requests đi vào ranh giới cần tính.

Không tùy tiện lấy 300 × latency của 150 successful requests rồi gọi kết quả là Little's Law. Khi hàng đợi tăng liên tục, hệ thống **chưa ở trạng thái cân bằng** và metric của completions dễ bỏ sót các request còn kẹt.

## 3. Chọn ranh giới: “request đang xử lý” là đang ở đâu?

Một outbound call không chỉ có giai đoạn dùng socket:

```mermaid
flowchart LR
    A["Logical operation"] --> B["Bulkhead / queue"]
    B --> C["Token acquisition"]
    C --> D["Pool acquire"]
    D --> E["DNS / TCP / TLS"]
    E --> F["HTTP request + response"]
    F --> G["Decode / validate"]
    G --> H["Domain result"]
```

Có ít nhất bốn cách đếm, đều hợp lệ **nếu được đặt tên rõ**:

| Ranh giới | Khi bắt đầu đếm | Khi ngừng đếm | Cái gì được tính |
| --- | --- | --- | --- |
| **Logical operation in-flight** | Caller bắt đầu một nghiệp vụ | Nghiệp vụ hoàn tất/cancel | Queue, token, attempts, retry backoff, mapping |
| **HTTP attempts in-flight** | Một attempt thực sự bắt đầu trong HTTP layer | Attempt xong/lỗi/cancel | Thời gian attempt; tùy điểm instrument có gồm pool wait |
| **Connection occupied** | Request/stream chiếm network resource | Resource được release | Socket/stream occupancy |
| **Pending-acquire requests** | Yêu cầu lấy connection bị chờ | Có slot hoặc timeout/cancel | Chờ connection pool |

Một logical operation có thể chứa **nhiều HTTP attempts** do retry. Một HTTP/2 connection có thể phục vụ **nhiều active streams**. Một request đang pending pool không hề sở hữu socket. Vì vậy, trước khi tính `L`, phải trả lời: **L của lớp nào?**

### 3.1. Ví dụ cùng một lần gọi nhưng nhiều thời gian đo

```text
Call Inventory:
  50 ms chờ token
  80 ms chờ pool
  15 ms thiết lập kết nối (nếu connection mới)
  200 ms server + transfer
  5 ms decode

Logical operation latency: 350 ms
HTTP attempt latency:      có thể 295 ms hoặc 215 ms,
                           tùy nơi bắt đầu timer
Connection occupancy:      khoảng 215 ms
Pool wait:                 80 ms
```

Nếu throughput là 100 logical calls/s:

- Logical in-flight trung bình ≈ `100 × 0,350 = 35`.
- Nếu mỗi logical call có một HTTP attempt và attempt timer bắt đầu trước pool, attempt in-flight ≈ `100 × 0,295 = 29,5`.
- Nếu chỉ đo connection occupancy 215 ms, cần khoảng `100 × 0,215 = 21,5` **đơn vị request-stream occupancy** trung bình.
- Pending pool trung bình ≈ `100 × 0,080 = 8` nếu chờ pool xảy ra đều.

Các con số không mâu thuẫn: chúng đo **những phần khác nhau của một hành trình**. Đừng dùng logical latency để kết luận trực tiếp có bao nhiêu active TCP sockets.

## 4. Vì sao công thức đúng: trực giác hình chữ nhật thời gian

Hãy tưởng tượng mỗi request là một thanh kéo dài từ thời điểm bắt đầu đến lúc hoàn tất:

```text
Time ---------->

Request A  [----------]
Request B     [-------------]
Request C          [--------]
Request D              [------------]

Tại mỗi thời điểm t: N(t) = số thanh đang che vị trí t.
```

Diện tích dưới đường `N(t)` trong khoảng quan sát `T` chính là tổng thời gian các request đã chiếm hệ thống **nằm trong khoảng đó**:

\[
\bar L_T = \frac{1}{T}\int_0^T N(t)\,dt
\]

Khi quan sát đủ lâu, dòng công việc ổn định, số hoàn tất `n` và tổng residence time `\sum_i W_i` gần đúng:

\[
\bar L \approx \frac{n}{T}\,
              \frac{\sum_{i=1}^{n} W_i}{n}
       = \lambda\,\bar W
\]

Diễn giải: nếu **100 request mỗi giây** liên tục ở trong lớp đo khoảng **0,4 giây**, sẽ có khoảng **40 request** ở đó tại một thời điểm trung bình. Nếu latency tăng gấp đôi mà throughput không đổi, số request in-flight trung bình cũng tăng gấp đôi.

### 4.1. Điều kiện quan trọng nhưng thường bị hiểu lầm

Little's Law **không bắt buộc** arrival phải Poisson, service time phải phân bố mũ hoặc hệ thống dùng FIFO. Nó là quan hệ bảo toàn dòng công việc trong điều kiện ổn định và đo nhất quán. Những giả thiết như Poisson/M/M/c chỉ cần khi muốn **dự đoán waiting time, queue length distribution hoặc tail probability** từ các tham số bổ sung.

Trong một cửa sổ ngắn, requests khởi đầu trước cửa sổ và kết thúc sau cửa sổ tạo sai số biên. Khi tải biến động nhanh, `λ \times W` từ metrics hoàn tất có thể lệch với gauge hiện tại; cần quan sát trực tiếp `N(t)`.

## 5. Cách tính thủ công đúng đơn vị

### 5.1. Ví dụ 1: 120 RPS và mean 250 ms

\[
\lambda = 120\ \mathrm{request/s}
\]

\[
W = 250\ \mathrm{ms} = 0,25\ \mathrm{s}
\]

\[
L = 120 \times 0,25 = 30\ \mathrm{request}
\]

**Kết luận:** Khoảng 30 HTTP attempts đang xử lý trung bình, **nếu** 120 RPS và 250 ms đo trên cùng HTTP attempt boundary, dòng đến/ra đủ ổn định và đã tính mọi outcomes trong population tương ứng.

### 5.2. Ví dụ 2: 75 RPS, mean 800 ms

\[
L = 75 \times 0,8 = 60
\]

Latency dài hơn khiến concurrency cao hơn dù RPS thấp hơn ví dụ 1.

### 5.3. Ví dụ 3: Từ concurrency suy ngược throughput

Hệ thống có trung bình 40 request in-flight, mean 200 ms. Trong trạng thái ổn định:

\[
\lambda = \frac{L}{W} = \frac{40}{0,2}
= 200\ \mathrm{request/s}
\]

Đây là throughput suy luận cho **ranh giới đã đo**, không phải bảo đảm provider có thể phục vụ 200 request/s khi tải tăng hay khi p99 latency tăng.

### 5.4. Ví dụ 4: Đổi RPS thành requests/minute

Hệ thống nhận 9.000 HTTP attempts/phút với mean 320 ms:

\[
\lambda = 9.000 / 60 = 150\ \mathrm{request/s}
\]

\[
L = 150 \times 0,320 = 48
\]

Không lấy 9.000 × 0,320 để ra 2.880 requests; đó là sai đơn vị (request/min × seconds).

### 5.5. Bảng tính nhanh

| Throughput (req/s) | Mean latency | Estimated mean in-flight |
| ---: | ---: | ---: |
| 20 | 50 ms | 1 |
| 50 | 200 ms | 10 |
| 100 | 300 ms | 30 |
| 120 | 250 ms | 30 |
| 200 | 500 ms | 100 |
| 500 | 80 ms | 40 |
| 1.000 | 1,5 s | 1.500 |

Không làm tròn lên số nguyên khi **báo cáo mean**: ví dụ `L=17,6` là hợp lệ vì đó là time average, dù tại từng thời điểm N(t) luôn là số nguyên. Khi chọn giới hạn slot mới cần số nguyên và headroom.

## 6. Mean latency khác median, p95 và p99

Một lỗi đặc biệt phổ biến:

```text
RPS = 100
p95 latency = 900 ms

100 × 0,9 = 90
```

**90 không phải Little's Law estimate cho mean in-flight** vì p95 **không phải mean**. Tích `λ × p95` có thể là một phép thử nhạy cảm để hình dung tail-duration, nhưng nó không cho biết p95 concurrency và cũng không chứng minh pool cần đúng 90 connections.

### 6.1. Ví dụ heavy tail

Trong 100 HTTP attempts:

- 95 request mất 100 ms.
- 5 request mất 2.000 ms.

Mean latency:

\[
W = \frac{95 \times 0,1 + 5 \times 2}{100}
  = \frac{19,5}{100}
  = 0,195\ \mathrm{s}
\]

Với `100 attempts/s`:

\[
L = 100 \times 0,195 = 19,5
\]

Trong khi median gần 100 ms; cách tính bằng median chỉ cho 10 in-flight, **đánh giá thấp workload trung bình gần một nửa**. Tails dài có thể chiếm tỷ trọng đáng kể trong tổng thời gian đang xử lý.

### 6.2. Không cộng percentile một cách máy móc

Latency tổng gồm pool wait, connect, server processing, transfer và decode. `p95(pool wait) + p95(server)` thường **không** bằng `p95(total)` vì các percentiles có thể đến từ những requests khác nhau, và phân phối có correlation. Với mean, **có thể cộng mean durations trên cùng population** (tính chất tuyến tính của kỳ vọng), nhưng phải đo các giai đoạn nhất quán và không double-count.

### 6.3. Đo mean bên cạnh percentiles

| Metric | Dùng để |
| --- | --- |
| Mean latency | Little's Law và tổng thời gian resource occupancy |
| p50 latency | Trải nghiệm điển hình |
| p95/p99 latency | Tail SLO, slow requests, variability |
| Active gauge | Số requests đang xử lý thực tế tại thời điểm đo |
| Max/p99 active requests | Quan sát bursts/capacity risks |
| Queue wait / pool pending | Phát hiện bottleneck ở admission/pool |

Percentiles là dữ liệu rất hữu ích cho sizing và SLO, nhưng không được thay vào công thức trung bình rồi gọi đó là định luật Little.

## 7. Thử nghiệm độ nhạy: latency tăng thì điều gì xảy ra?

Giữ throughput ổn định ở 100 attempts/s:

| Mean attempt latency | Estimated mean in-flight |
| ---: | ---: |
| 100 ms | 10 |
| 200 ms | 20 |
| 400 ms | 40 |
| 800 ms | 80 |
| 1,6 s | 160 |

Khi upstream chậm gấp 4, concurrency cần chứa workload tăng gấp 4 **nếu vẫn duy trì 100 attempts/s**. Điều này giải thích vì sao dịch vụ “chỉ chậm” có thể rất nhanh chuyển sang pool saturation, pending-queue growth và timeouts.

Nhưng trong hệ thống bị giới hạn concurrency, throughput có thể **giảm** chứ không giữ nguyên. Phần sau sẽ mô tả tác động của queues, retries, burst và capacity bound.

## 8. Hệ thống ổn định, bão hòa và hàng đợi tăng không giới hạn

Định luật Little mô tả một hệ thống ổn định; nó không nói rằng hệ thống luôn có thể tiếp nhận lượng work mà caller gửi.

Giả sử một integration adapter có bulkhead tối đa **40 attempts đồng thời**. Mỗi attempt chiếm slot trung bình 200 ms, và bỏ qua overhead để minh họa:

\[
\text{Throughput upper-bound sơ bộ}
\approx \frac{40}{0,2} = 200\ \mathrm{attempt/s}
\]

Nếu traffic đến ổn định ở 120 attempts/s, adapter có thể đủ chỗ. Nếu traffic tăng thành 300 attempts/s và service time vẫn 200 ms, **demand không giới hạn** sẽ là 60 active attempts theo `L=\lambda W`, nhưng bulkhead chỉ cho 40. Thực tế sẽ có:

- Attempts chờ permit/queue.
- Attempts bị từ chối nhanh nếu queue bounded.
- Requests hết deadline trước khi được xử lý.
- Throughput thực tế không theo kịp offered load.
- Mean **end-to-end** latency tăng vì queue wait.

### 8.1. Tại sao không thể “ép” 60 requests vào 40 slots?

Ở một thời điểm chỉ có 40 active attempts. Phần dư đang **pending** hoặc đã bị reject, không phải đã được xử lý bởi cùng 40 slots. Little's Law vẫn hữu ích nếu **đổi ranh giới**:

```text
Ranh giới A: active attempts
  L_active ≈ throughput_processed × mean_active_service_time

Ranh giới B: whole adapter (queue + active)
  L_system ≈ throughput_processed × mean_total_residence_time

Ranh giới C: rejected requests
  Không nằm trong A nếu bị từ chối trước khi vào.
```

Nếu giữ unbounded queue khi arrival 300/s và throughput 200/s, backlog tăng xấp xỉ **100 requests mỗi giây** trong giai đoạn chênh lệch: không có steady state, nên không thể dùng một cặp mean cố định để cam kết concurrency.

### 8.2. Quan hệ capacity gần đúng không phải throughput cam kết

\[
X \lesssim \frac{C}{S}
\]

Với `C` là số **slots phục vụ song song** và `S` là **mean occupancy duration** trong điều kiện tương ứng, tỷ số `C/S` là upper bound sơ bộ khi slots luôn bận. Nó không tính:

- Upstream quota/rate limits.
- CPU/network bottleneck.
- HTTP/2 streams per connection.
- Connection handshake, auth refresh, retries và pool wait.
- Service-time thay đổi theo load, queueing, payload size, lock contention.
- Fairness, timeouts, tail latency và backpressure.

Nếu provider có quota 100 RPS, pool có thể phục vụ 200 RPS về mặt kỹ thuật nhưng gọi 200 RPS vẫn dẫn đến 429; giới hạn quota độc lập với concurrency.

## 9. Một request logic có thể tạo nhiều HTTP attempts

Giả sử application nhận **100 logical operations/s**. Mỗi operation gọi Inventory một lần, nhưng 10% calls bị transient failure và retry đúng một lần. Nếu bỏ qua retry nhiều cấp:

```text
100 logical calls/s
  + 10 retry attempts/s
  = 110 HTTP attempts/s
```

Nếu mean attempt occupancy là 250 ms:

\[
L_\text{attempt} = 110 \times 0,25 = 27,5
\]

**Không** tính 100 × 0,25 = 25 nếu đang sizing pool theo physical HTTP attempts. Ngược lại, mean **logical operation latency** có thể bao gồm retry backoff 100–500 ms; dùng nó cho physical connections sẽ tính cả thời gian không sở hữu connection.

### 9.1. Retry amplification factor

Định nghĩa:

\[
A = \frac{\text{số HTTP attempts}}
         {\text{số logical calls}}
\]

Từ đó:

\[
\lambda_\text{attempt} \approx
\lambda_\text{logical} \times A
\]

Với một retry duy nhất cho tỷ lệ `p` logical calls:

\[
A = 1+p
\]

Với xác suất retry `p` mỗi attempt, các attempts retry được phát độc lập đến khi thành công và không giới hạn số lần, mô hình hình học có:

\[
E[\text{attempts}] = \frac{1}{1-p}
\]

**Đây chỉ là mô hình giả định**: thực tế thường giới hạn attempts, có correlated outages và deadline, vì vậy amplification phải đo từ counters thực. Không xem retry là cách tăng throughput thành công; retry có thể khuếch đại tải lúc upstream đang lỗi.

### 9.2. Backoff có cộng vào in-flight không?

Tùy ranh giới:

- Một logical call đang chờ backoff **vẫn logical in-flight**.
- HTTP attempt trước đã kết thúc: không còn chiếm slot của attempt ấy.
- Nếu wrapper giữ bulkhead permit xuyên suốt retry/backoff, nó **có thể** vẫn chiếm permit application; phải instrument đúng vị trí.
- Cancellation/deadline phải hủy cả backoff và attempts chưa bắt đầu.

```mermaid
sequenceDiagram
    participant Caller
    participant Adapter
    participant Provider
    Caller->>Adapter: Logical call starts
    Adapter->>Provider: Attempt 1
    Provider-->>Adapter: 503
    Note over Adapter: Backoff, no socket necessarily occupied
    Adapter->>Provider: Attempt 2
    Provider-->>Adapter: 200
    Adapter-->>Caller: Result
```

### 9.3. Retry nhiều tầng có thể nhân lên

Nếu HTTP client retry tối đa 3 attempts, service mesh retry 2 attempts cho mỗi attempt, caller cũng retry 2 lần, worst-case logical operation có thể tạo tới `3 × 2 × 2 = 12` backend attempts (tùy implementation). Nên quy định **một nơi sở hữu retry chính**, budget/max attempts tổng và idempotency rõ ràng; đo attempts tại chính nơi dùng network capacity.

## 10. Fan-out: một inbound request gọi nhiều downstream providers

Một request Order có thể gọi:

- Inventory để đọc tồn kho.
- Billing để đọc giá, áp dụng cho một phần các requests.
- Shipping để ước lượng phí nếu user chọn giao hàng.

Đừng lấy inbound RPS rồi giả mỗi provider cũng có cùng RPS. Tính request rate cho từng dependency.

Ví dụ 80 order operations/s:

| Provider | Expected calls / order | Retry amplification | Physical attempts/s | Mean attempt occupancy |
| --- | ---: | ---: | ---: | ---: |
| Inventory | 1,00 | 1,10 | 88,00 | 200 ms |
| Billing | 0,35 | 1,03 | 28,84 | 650 ms |
| Shipping | 0,10 | 1,02 | 8,16 | 1.250 ms |

Ước lượng:

\[
L_\text{inventory} = 88 \times 0,2 = 17,6
\]
\[
L_\text{billing} = 28,84 \times 0,65 = 18,746
\]
\[
L_\text{shipping} = 8,16 \times 1,25 = 10,2
\]

Tổng trung bình các attempts đang hoạt động trên ba downstream boundaries là khoảng **46,546**. Nó không phải số active inbound HTTP requests, không phải số threads, và không mô tả concurrency maximum. Nếu requests được fan-out song song, concurrency tổng có thể cao hơn concurrency của một provider riêng lẻ; nếu tuần tự, thời gian inbound request kéo dài.

### 10.1. Công thức tổng quát theo provider

Gọi:

- `λ_\text{in}`: inbound operations/s.
- `f_i`: mean number of logical calls đến provider `i` trên mỗi inbound operation.
- `a_i`: mean attempts trên logical call của provider `i`.
- `s_i`: mean physical attempt occupancy seconds.

Khi ổn định:

\[
\lambda_i \approx \lambda_\text{in} f_i a_i
\]
\[
L_i \approx \lambda_i s_i
\]

Nếu mỗi inbound request gọi provider `i` nhiều lần độc lập theo business rule, `f_i` có thể lớn hơn 1. Nếu workflow thất bại sớm, retry hoặc caching, fan-out thực tế thay đổi; nên đo số calls thực thay vì suy chỉ từ sơ đồ kiến trúc.

### 10.2. Không cộng các provider latencies thành inbound mean tùy tiện

Nếu calls chạy **tuần tự**, tổng latency có thể gần tổng mean phase latencies cộng overhead. Nếu chạy **song song**, latency workflow phụ thuộc maximum của các nhánh, không phải tổng latencies; với conditional branches/circuit breakers, tình hình phức tạp hơn. Đo inbound response-time distribution riêng.

## 11. Peak RPS và bursts khác trung bình dài hạn

Ví dụ Inventory:

```text
Trung bình 5 phút: 100 attempts/s
Mean attempt latency: 200 ms
L trung bình 5 phút ≈ 20

Trong 2 giây flash sale: 400 attempts/s
Latency có thể tăng tới 600 ms
Demand nếu 400/s được duy trì ở mean 600ms ≈ 240
```

Con số 240 là **what-if** cho một workload ở tốc độ/latency đó, không bảo đảm peak requests thực sự là 240 trong burst chỉ 2 giây. Trong cửa sổ ngắn, onset time, hàng đợi, warm connections và upstream throttle ảnh hưởng rất lớn.

### 11.1. Sliding windows

Nên so:

- 5–10 giây: phát hiện bursts nhanh và phản ứng admission/backpressure.
- 1 phút: xu hướng hoạt động hiện tại.
- 5–15 phút: baseline capacity và loại bỏ nhiễu ngắn hạn.
- Peak/percentile active gauges: workload biến thiên thực tế.

Chọn độ rộng cửa sổ theo traffic và mean latency. Nếu 10 requests/phút, cửa sổ 1 giây sẽ có quá nhiều zeroes; nếu 10.000 requests/s, cửa sổ 5 phút che giấu bursts ngắn.

### 11.2. Tại sao capacity không thể đặt bằng đúng mean?

Nếu mean in-flight = 30 và giới hạn concurrency cũng bằng 30, chỉ cần một burst nhỏ hoặc vài slow requests là request thứ 31 phải chờ/bị từ chối. Cần:

- Headroom dựa trên peak/variance đã quan sát.
- Rate/bulkhead limits phù hợp provider quotas và application SLO.
- Bounded pending queue thay vì unbounded.
- Timeout/deadline để workload không bị tích lũy mãi.
- Load tests để kiểm tail latencies khi gần saturation.

Một multiplier như `1,5×` hoặc `2×` chỉ là **giả thuyết khởi đầu**, không phải quy luật chung. Hệ thống có heavy tails, 429 quotas hoặc memory/CPU hạn chế có thể cần cấu hình khác hoặc từ chối bớt requests thay vì tăng pool.

## 12. Mean in-flight khác số connection và số thread

| Resource/metric | Có bằng `L = λW` không? | Lý do |
| --- | --- | --- |
| Active logical operations | Có thể ước lượng nếu `W` đúng logical boundary | Gồm queue/retry/backoff |
| Active HTTP attempts | Có thể ước lượng nếu `W` đúng attempt boundary | Có thể gồm pool wait nếu timer bắt đầu sớm |
| Pending pool waiters | Có thể tính riêng bằng `λ × mean pool wait` khi ổn định | Chưa sở hữu connection |
| TCP connections đang mở | **Không trực tiếp** | Có idle keep-alive, handshakes, HTTP/2 multiplexing |
| HTTP/2 active streams | Có thể gần active network exchanges | Một connection có nhiều streams |
| Java platform threads | **Không trực tiếp** | Blocking vs reactive/virtual threads |
| Memory của buffered bodies | **Không trực tiếp** | Mỗi request có payload/codec buffering khác nhau |
| Provider quota RPS | **Không** | Rate limit là dimension độc lập |

### 12.1. Blocking RestClient

Với synchronous `RestClient`, caller thread thông thường bị block trong request, vì vậy số **threads đang chờ call** có thể gần logical calls in-flight trong boundary đó. Tuy nhiên, điều này phụ thuộc thread model và nơi đo: thread còn có thể bị block ở app queue, token refresh, cache, lock hoặc local processing.

Với virtual threads, số concurrent blocking tasks có thể cao hơn rất nhiều số platform threads; CPU/network resources vẫn có giới hạn. Không tăng pool theo số virtual threads chỉ vì tạo được nhiều virtual threads.

### 12.2. Reactive WebClient

`WebClient`/Reactor Netty thường không gán một dedicated platform thread cho mỗi HTTP request. Một event-loop thread xử lý nhiều I/O events; active attempts 500 không có nghĩa cần 500 event-loop threads.

Nhưng mỗi request vẫn cần:

- State machine/subscription và metadata.
- Connection hoặc HTTP/2 stream.
- Buffers cho headers/body theo flow control.
- Backpressure/queueing capacity và deadline.

Reactive I/O giúp tránh giữ một platform thread cho mỗi request chờ network; **không loại bỏ concurrency limits**.

### 12.3. HTTP/1.1 và HTTP/2

Với HTTP/1.1, concurrent in-flight HTTP exchanges thường cần nhiều connections nếu không pipelining; pooled idle connections còn tồn tại ngay cả khi `L=0`. Với HTTP/2, nhiều streams đồng thời có thể chia sẻ một TCP connection, giới hạn bởi negotiated `SETTINGS_MAX_CONCURRENT_STREAMS`, client/transport behavior và provider policy.

Vì thế, muốn chọn `maxConnections` phải biết:

- HTTP protocol thực được negotiate.
- HTTP/2 streams/connection limits.
- Pool acquire logic và max pending requests.
- Upstream limits/connections per IP.
- Payload streaming, cancellation và connection reuse.

**Little's Law cho attempts không tự cho ra số TCP sockets cần tạo.**

## 13. Lấy số liệu đầu vào: counter, timer và gauge

Để ước lượng đúng, thường cần **ít nhất ba tín hiệu**:

1. **Request/attempt count:** Tổng số attempts đã kết thúc trong cửa sổ quan sát, gồm success/error/timeout theo định nghĩa.
2. **Total duration hoặc mean latency:** Thời gian residence time cùng loại attempts.
3. **Active in-flight gauge:** Số đang xử lý tức thời để kiểm tra giả thiết ổn định và sai lệch.

Thêm **pending acquire, busy/idle connections, rejected requests và cancellation count** để biết thời gian bị giữ ở đâu.

### 13.1. Vì sao count chỉ thành công là không đủ?

Giả sử trong 1 phút:

- 6.000 attempts thành công, mean 100 ms.
- 600 attempts timeout, mỗi attempt mất 2 giây.

Nếu chỉ đo successful calls:

\[
L_\text{success-only} =
\frac{6000}{60} \times 0,1 = 10
\]

Nhưng tính toàn bộ completed attempts theo cùng boundary:

\[
\lambda = \frac{6600}{60} = 110\ \mathrm{attempt/s}
\]
\[
\bar W = \frac{6000 \times 0,1 + 600 \times 2}{6600}
= \frac{1800}{6600} \approx 0,2727\ \mathrm{s}
\]
\[
L \approx 110 \times 0,2727 = 30
\]

Nếu đo mỗi success, ước lượng in-flight chỉ 10 thay vì 30. Timeout requests có thể chiếm **2/3 tổng thời gian occupancy**, dù chỉ khoảng 9% số completed attempts.

**Lưu ý:** Attempts còn treo chưa timeout/chưa hoàn tất vẫn không xuất hiện trong timer của completed requests; active gauge và inflight age metrics đặc biệt quan trọng khi upstream bị kẹt.

### 13.2. HTTP client instrumentation phải có cùng điểm bắt đầu và kết thúc

Một HTTP timer có thể:

- Bắt đầu trước connection pool acquisition.
- Bắt đầu khi socket đã được cấp.
- Kết thúc ở response headers.
- Kết thúc sau khi consume toàn bộ body.
- Không bao gồm token refresh.

Đọc tài liệu/kiểm thử instrumentation của client đang chạy, không tự suy từ metric name. Nếu timer chỉ đo tới headers, dùng nó để ước lượng **connection occupancy khi download body** sẽ sai. Một body stream dài có thể giữ connection lâu sau khi response headers đã về.

## 14. Viết hàm ước lượng bằng Java

Ví dụ một utility nhỏ nhận count completed attempts, cửa sổ quan sát và mean latency:

```java
import java.time.Duration;

public record AttemptWindow(
        long completedAttempts,
        Duration window,
        Duration meanAttemptLatency) {

    public AttemptWindow {
        if (completedAttempts < 0 || window == null
                || window.isZero() || window.isNegative()
                || meanAttemptLatency == null
                || meanAttemptLatency.isNegative()) {
            throw new IllegalArgumentException(
                    "Invalid attempt metrics");
        }
    }

    private static double seconds(Duration d) {
        return d.getSeconds() + d.getNano() / 1_000_000_000.0;
    }

    public double attemptsPerSecond() {
        return completedAttempts / seconds(window);
    }

    public double estimatedMeanInFlight() {
        return attemptsPerSecond() * seconds(meanAttemptLatency);
    }
}
```

Sử dụng:

```java
AttemptWindow data = new AttemptWindow(
        1_200,
        Duration.ofSeconds(10),
        Duration.ofMillis(250));

System.out.println(data.attemptsPerSecond());   // 120.0
System.out.println(data.estimatedMeanInFlight()); // 30.0
```

Đây là hàm **ước lượng trung bình**, không tự sinh pool size hoặc peak capacity. `meanAttemptLatency` phải được tính từ **cùng population** gồm 1.200 attempts; không đặt p95 vào vị trí mean. Trong hệ thống production, duration/window có thể là floating point seconds; validate finite values, window bounds và counters theo metric pipeline.

### 14.1. Tính mean từ tổng duration, không trung bình các mean sai trọng số

Giả sử hai worker replicas:

```text
Replica A: 1.000 attempts, mean 100 ms
Replica B:   100 attempts, mean 900 ms

Mean đúng:
  (1000 × 0,1 + 100 × 0,9) / 1100
  = 190/1100 ≈ 172,7 ms

Mean sai:
  (100 ms + 900 ms)/2 = 500 ms
```

Muốn ước lượng toàn cluster, tổng `attempts` và tổng `duration` ở cùng boundary; không lấy average của per-pod averages nếu traffic phân bố không đều.

### 14.2. Phiên bản dùng count và duration sum

Nếu có `count=N` và `totalDurationSeconds=D` trong cửa sổ dài `T` giây:

\[
\lambda = N/T,\qquad W = D/N
\]

Suy ra:

\[
\boxed{L \approx D/T}
\]

Tức là tổng **giây xử lý của các completed attempts** trên mỗi giây quan sát. Đây là phép biến đổi đại số của Little's Law, tiện khi metrics đã có timer count/sum. Với trạng thái ổn định và durations cùng boundary, `rate(duration_sum)` cho một **estimated mean concurrent attempts**; khi hệ thống dồn backlog/giảm completions, cần active gauge để tránh hiểu sai.

## 15. Kiểm chứng utility bằng JUnit

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class AttemptWindowTest {
    @Test
    void estimatesThirtyRequests() {
        AttemptWindow metrics = new AttemptWindow(
                1_200,
                Duration.ofSeconds(10),
                Duration.ofMillis(250));

        assertEquals(120.0,
                metrics.attemptsPerSecond(), 1e-9);
        assertEquals(30.0,
                metrics.estimatedMeanInFlight(), 1e-9);
    }

    @Test
    void zeroCompletedRequestsEstimateZero() {
        AttemptWindow metrics = new AttemptWindow(
                0,
                Duration.ofSeconds(10),
                Duration.ofMillis(0));

        assertEquals(0.0,
                metrics.estimatedMeanInFlight(), 1e-9);
    }

    @Test
    void rejectsInvalidWindow() {
        assertThrows(IllegalArgumentException.class,
                () -> new AttemptWindow(
                        10, Duration.ZERO,
                        Duration.ofMillis(100)));
    }
}
```

**Cẩn trọng với test zero:** zero completed attempts chỉ khiến **estimator dựa trên completed requests** bằng 0. Trong outage, có thể vẫn có 500 requests đang kẹt; active gauge phải phản ánh chúng. Đó là lý do không vận hành chỉ dựa vào công thức.

### 15.1. Test unit conversion

```text
120 req/s × 250 ms / 1000 = 30
  60 req/s ×   1 s             = 60
  30 req/s ×  80 ms / 1000     = 2.4
```

Kiểm những trường hợp mean dưới 1 ms, RPS rất lớn, zero throughput, negative/NaN metrics do ingestion lỗi và cửa sổ quá ngắn. Không ép `L` thành int trước khi hiển thị hoặc so với gauge; chỉ làm tròn khi chọn capacity slots.

## 16. Đếm active attempts trực tiếp trong Java

Định luật Little cho giá trị kỳ vọng; production nên có **gauge active attempts** thực tế để phát hiện spikes, stuck requests và ước lượng sai do measurement boundary.

### 16.1. Micrometer gauge cho HTTP attempts đồng bộ

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class InventoryAttemptTracker {
    private final AtomicInteger active = new AtomicInteger();

    public InventoryAttemptTracker(MeterRegistry registry) {
        Gauge.builder(
                "outbound.http.attempts.active",
                active,
                AtomicInteger::get)
            .description("HTTP attempts currently active")
            .tag("provider", "inventory")
            .register(registry);
    }

    public <T> T aroundAttempt(Supplier<T> work) {
        active.incrementAndGet();
        try {
            return work.get();
        } finally {
            active.decrementAndGet();
        }
    }
}
```

Sử dụng tại một HTTP attempt:

```java
public Stock findStock(String sku) {
    return inventoryTracker.aroundAttempt(
            () -> inventoryRestClient.get()
                    .uri("/v1/stocks/{sku}", sku)
                    .retrieve()
                    .body(Stock.class));
}
```

**Quan trọng:**

- Tracker này đo từ trước khi build/request tới sau khi đọc body và map thành `Stock`: nó có thể gồm pool wait/decode, tùy chính xác code. Đặt tên metric và mô tả boundary đúng, không gọi là connection occupancy.
- Nếu bên ngoài `aroundAttempt` còn retry wrapper, tracker được gọi mỗi lần retry; nếu đặt tracker bao quanh toàn bộ retry, nó đếm logical operation. Cần chọn đúng ranh giới.
- `finally` giúp decrement khi thành công hoặc exception. Với API trả future/publisher, **không** decrement ngay lúc trả future vì network có thể chưa xong.
- Gauge registry cần giữ reference sống tới `active`; tracker nên là singleton bean có lifecycle cùng client.
- Nếu một attempt kết thúc nhưng response body chưa được consume/release, metric của đoạn wrapper có thể giảm trước khi network resource được trả; kiểm thử body consumption.

### 16.2. Vì sao không chỉ sử dụng timer?

Timer thường ghi duration **khi attempt kết thúc**. Trong outage, rất nhiều request đang đứng ở pool/token/network có thể chưa ghi sample nào. Gauge active tăng ngay khi attempt bắt đầu, nên bộc lộ backlog trước khi completed timer phản ứng.

### 16.3. Đếm theo provider và operation

Một service có nhiều providers nên gắn các **bounded tags**:

```text
provider = inventory | billing | shipping
operation = get-stock | create-invoice | get-shipping-rate
phase = whole-adapter | http-attempt | pool-pending
```

Không gắn raw SKU/orderId/customerId/full URL vào gauge vì metric cardinality sẽ nổ. Authorization/API key/token tuyệt đối không xuất hiện trong metric attributes.

## 17. Reactive WebClient: increment khi subscribe, decrement khi terminate/cancel

Reactive `Mono` là lazy. Lúc tạo pipeline chưa có HTTP request; chỉ khi subscription diễn ra mới cần tăng gauge.

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class InventoryReactiveAdapter {
    private final WebClient client;
    private final AtomicInteger activeAttempts;

    public InventoryReactiveAdapter(
            WebClient client, AtomicInteger activeAttempts) {
        this.client = client;
        this.activeAttempts = activeAttempts;
    }

    public Mono<Stock> findStock(String sku) {
        return Mono.defer(() -> client.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class))
            .doOnSubscribe(subscription ->
                    activeAttempts.incrementAndGet())
            .doFinally(signalType ->
                    activeAttempts.decrementAndGet());
    }
}
```

Với placement này:

- Mỗi subscription được tính khi bắt đầu.
- `doFinally` chạy trên completion, error hoặc cancellation.
- Nếu có `retryWhen` ở ngoài returned Mono, re-subscription tạo attempt mới; tracker count phản ánh nhiều attempts.
- Nếu muốn đo toàn logical operation (gồm retry backoff), đặt tracker **ngoài** retry publisher và đặt tên khác.
- Nếu client tự retry/redirect ở tầng transport **bên trong** một subscription, instrumentation ở reactive publisher không nhìn thấy từng internal physical attempt; cần transport-level attempt metrics hoặc disable/đếm các retries ngầm.

### 17.1. Vị trí doFinally quyết định ranh giới đo

```java
import reactor.util.retry.Retry;
import java.time.Duration;

Mono<Stock> perAttempt =
        Mono.defer(() -> inventoryCall())
            .doOnSubscribe(s -> activeAttempts.incrementAndGet())
            .doFinally(s -> activeAttempts.decrementAndGet());

Mono<Stock> withRetry = perAttempt.retryWhen(
        Retry.fixedDelay(1, Duration.ofMillis(100)));
```

Với mã trên, gauge attempts giảm trong backoff giữa các lần thử. Nếu bọc một cặp `doOnSubscribe/doFinally` **sau** `retryWhen`, metric đo logical subscription bao gồm backoff và cả retries.

### 17.2. Cancellation và resource cleanup

Khi caller timeout/cancel, `doFinally(CANCEL)` có thể giảm gauge ở layer ứng dụng, nhưng không đủ chứng minh socket/response buffer đã được giải phóng. Test thêm pool active/pending, DataBuffer release và không có requests kéo dài sau cancellation.

### 17.3. Subscription kép

Một publisher có thể bị subscribe hai lần và tạo hai HTTP calls (cold publisher). Gauge sẽ tăng riêng từng subscription; nếu business logic mong chỉ một call, phải thiết kế lifecycle/caching phù hợp. Đừng suy “mỗi method invocation = một network request” trong reactive code.

## 18. Micrometer và Prometheus: phép tính từ duration sum

Giả sử adapter xuất một Timer custom tên `outbound.http.attempt.duration`, có tag `provider`, bao gồm **mọi attempts đã kết thúc** trong boundary xác định. Trên Prometheus thông thường có thể xuất các time series tương tự:

```text
outbound_http_attempt_duration_seconds_count{provider="inventory"}
outbound_http_attempt_duration_seconds_sum{provider="inventory"}
```

Tên thực tế phụ thuộc naming conventions, registry, instrumentation và version. Hãy kiểm tra endpoint metrics thực tế; các truy vấn dưới đây chỉ là minh họa khi đã có hai series này.

### 18.1. Attempt throughput theo giây

```promql
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_count[5m])
)
```

### 18.2. Mean duration tính theo seconds/attempt

```promql
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_sum[5m])
)
/
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_count[5m])
)
```

Truy vấn chia cho 0 khi không có completions cần được dashboard xử lý rõ (no data, không giả mean=0). Mọi status/outcome đã được tính nếu Timer gắn cho mọi finished attempts.

### 18.3. Little's Law estimate từ một phép rate

\[
\lambda \times W \equiv
\frac{\text{completed count}}{\text{second}}\times
\frac{\text{duration sum}}{\text{completed count}}
\]

Do đó:

```promql
sum by (provider) (
  rate(outbound_http_attempt_duration_seconds_sum[5m])
)
```

Giá trị có đơn vị **request-seconds/second** (về mặt số học là average number of attempts), phù hợp để đối chiếu với active-request gauge nếu:

1. Timer bao gồm đúng thời gian một attempt “được coi active”.
2. Attempt population, outcomes, scope tags giống nhau.
3. Throughput/durations đủ ổn định trong cửa sổ.
4. Không có lượng lớn attempts chưa hoàn tất bị loại khỏi sample.

### 18.4. Live active gauge để đối chiếu

Ví dụ với metric gauge xuất sang Prometheus:

```promql
sum by (provider) (
  outbound_http_attempts_active
)
```

Nếu predicted `L≈30` nhưng measured active thường xuyên trên 150, hãy kiểm:

- Time window có che burst không?
- Requests còn treo/chưa complete bị thiếu trong timer?
- `duration_sum` có tính cả body/pool wait như gauge?
- Đã cộng hết pods và outcomes chưa?
- Có duplicate request attempts/retries không?
- Gauge có decrement đúng trên error/cancel không?

Trong khi đó, nếu active gauge gần 0 nhưng pool có rất nhiều sockets mở, có thể phần lớn là **idle pooled connections**, không phải bug của Little's Law.

### 18.5. Histograms trả lời câu hỏi khác

Latency histograms và `histogram_quantile(0.95, ...)` giúp quan sát tail response time; chúng không trực tiếp trả p95 concurrent requests. Muốn p95/max của active gauge theo thời gian, phải thu active samples với sampling/scrape frequency phù hợp hoặc instrument high-water mark/concurrency histogram; các spikes ngắn hơn scrape interval có thể không được nhìn thấy.

## 19. Spring RestClient, JDK HttpClient và điều kiện đo

Với `RestClient`:

```java
public InventoryResult readInventory(String sku) {
    return inventoryTracker.aroundAttempt(() ->
            inventoryRestClient.get()
                    .uri("/v1/items/{sku}", sku)
                    .retrieve()
                    .body(InventoryResult.class));
}
```

Timer/gauge quanh call này tính từ trước build/retrieve tới sau body conversion, nhưng **không** tự đo một physical TCP connection đang bận bao lâu. Nếu interceptor/token provider chạy trong call, nó cũng có thể nằm trong duration.

### 19.1. JDK HttpClient synchronous

```java
HttpResponse<String> response = tracker.aroundAttempt(
        () -> {
            try {
                return jdkHttpClient.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());
            } catch (java.io.IOException error) {
                throw new java.io.UncheckedIOException(error);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "HTTP request interrupted", error);
            }
        });
```

Chú ý `BodyHandlers.ofString()` có thể buffer toàn response body; production phải có bounded body size và content handling phù hợp. Với body streaming, HTTP exchange có thể còn giữ network resources sau khi nhận headers; đo đến khi body được consume/close để phản ánh occupancy.

### 19.2. JDK HttpClient sendAsync

Với async, không viết:

```java
// SAI: finally chạy trước khi request future hoàn tất.
active.incrementAndGet();
try {
    return httpClient.sendAsync(request, handler);
} finally {
    active.decrementAndGet();
}
```

Phải decrement khi future hoàn tất/cancel, gắn instrumentation với đúng exchange lifecycle. Nếu chỉ đếm future completion nhưng body publisher còn streaming, timer vẫn không phản ánh full body residency. Cũng phải test cancellation có truyền đến exchange và cleanup socket/buffers thực tế trên JDK version sử dụng.

### 19.3. Tách latency của provider khỏi latency của ứng dụng

Quanh call có thể có:

- Chờ client-side rate limiter/bulkhead.
- Token refresh, serialization, connection pool acquisition.
- DNS/TLS, socket I/O, server processing.
- Download/decode body, mapping domain model.

Nếu dashboard hiển thị outbound latency = 900 ms nhưng server access logs chỉ 200 ms, có thể 700 ms xảy ra trong queue/token/pool/network client-side. Đo theo phases; không tự kết luận provider xử lý 900 ms.

## 20. Tách thời gian chờ pool và thời gian thực thi attempt

Thực tế một ứng dụng có cả HTTP concurrency và queueing:

```text
HTTP adapter request
    |
    +-- waiting for bulkhead
    +-- waiting for token
    +-- waiting for connection pool
    +-- active network exchange
    +-- consuming response body
    +-- mapping result
```

Nếu muốn ước lượng từng phase:

\[
L_\text{phase} \approx
\lambda_\text{passes phase} \times
W_\text{mean phase}
\]

Lưu ý `λ_\text{passes phase}` có thể khác nhau theo phase nếu một số attempts bị reject/cancel trước khi tới đó. Khi đo **mean duration của phase trên toàn bộ attempts**, có thể xem những calls không đi qua phase có duration = 0; khi ấy throughput chung × mean phase duration vẫn cho số active trung bình của phase.

### 20.1. Ví dụ 150 attempts/s

Giả sử 150 HTTP attempts/s ổn định:

- 20% attempts phải chờ pool 200 ms; 80% không phải chờ.
- Mean pool wait **trên tất cả attempts** = `0,2 × 0,2 = 0,04 s`.
- Mean active network/body occupancy = 220 ms/attempt.

Ước lượng:

\[
L_\text{pool-pending} = 150 \times 0,04 = 6
\]
\[
L_\text{network-active} = 150 \times 0,22 = 33
\]

Ở ranh giới chỉ gồm pool wait + active network, mean requests trong hệ thống khoảng `6 + 33 = 39` nếu các phase là tuần tự, không double-count, và dữ liệu ổn định.

Không nhầm **6 pending** với **6 idle connections**. Nếu pool max 32 connections trên HTTP/1.1, network concurrency ~33 đã gần bão hòa; nhưng nếu chạy HTTP/2, mapping từ active streams sang TCP connections khác hẳn.

### 20.2. Phân biệt pending, active và rejection

Với pool, đo ít nhất:

| Metric | Ý nghĩa |
| --- | --- |
| Connections allocated | Đang mở (có thể gồm idle) |
| Connections active/leased | Đang được sử dụng, semantics tùy transport |
| Connections idle | Có sẵn cho reuse |
| Pending acquire | Đang chờ connection/slot |
| Acquire duration | Thời gian chờ lấy connection |
| Pending-acquire timeouts | Không lấy được slot đúng hạn |
| HTTP request attempts active | Attempts đang tiến hành theo instrumentation |

Không kỳ vọng `active attempts = active connections` trong HTTP/2 hoặc khi metric attempt gồm pool wait. Thiết kế dashboard thể hiện các phase song song để tìm bottleneck.

### 20.3. Queueing có thể làm latency tăng không tuyến tính

Khi utilization tiến gần capacity, chỉ một biến động nhỏ về arrivals/service time có thể đẩy nhiều requests vào hàng đợi, làm p95/p99 tăng mạnh. Little's Law cho phép nhìn thấy queue đang tích tụ, nhưng **không dự báo chính xác queue wait distribution chỉ từ λ và mean latency**.

Để dự đoán distribution cần mô hình queueing phù hợp và thêm thông tin về interarrival/service-time distributions, servers, scheduling, batch và traffic burstiness. Với production HTTP client, đo/load-test thường đáng tin cậy hơn áp M/M/c giả định không phù hợp.

## 21. Từ mean in-flight đến cấu hình bulkhead và connection pool

Một phương pháp sizing có trách nhiệm:

1. Đo `λ_\text{attempt}` ở peak có ý nghĩa, không chỉ average toàn ngày.
2. Đo `W_\text{attempt}` hoặc **mean network occupancy** đúng boundary.
3. Tính `L_\text{mean}=\lambda W` làm baseline demand.
4. Đo trực tiếp histogram/time-series active attempts và pending queue.
5. Xác định HTTP/1.1 vs HTTP/2, provider quotas và max streams/connections.
6. Chọn initial bulkhead/pool limits phù hợp cùng bounded queue, headroom và deadline.
7. Load-test và điều chỉnh dựa trên SLO/error rate/resource usage.

### 21.1. Ví dụ 200 RPS, mean 180 ms

\[
L = 200 \times 0,18 = 36
\]

Một con số thử nghiệm ban đầu cho **HTTP attempt concurrency limit** có thể lớn hơn 36, ví dụ 48 hoặc 64; nhưng đây **không phải khuyến nghị phổ quát** và phải kiểm chứng ở peak/bursts. Nếu provider giới hạn 160 RPS, việc tăng pool lên 64 không làm 200 RPS hợp lệ; cần rate limiter, cache, batch, load shedding hoặc thương lượng quota.

Nếu HTTP/2 multiplexing, số TCP connections cần có thể thấp hơn 48; nếu connection pool còn gánh streaming body lớn hoặc nhiều origin hosts, pool sizing cần tính kỹ hơn.

### 21.2. Không dùng `Math.ceil(λW)` làm maxConnections

Số tính được chỉ là **time-average in-flight**. Một pool đúng bằng mean có nguy cơ:

- Pending-queue growth trong burst.
- Tail timeouts khi vài calls kéo dài.
- Head-of-line effects và fairness problems.
- Token/connection acquisition variability.

Một connection pool còn có idle capacity/keepalive policy, max idle, max lifetime và server-advertised concurrency. Cấu hình theo protocol, workload và empirical tests; không chuyển một phép tính trung bình thành một hard limit.

### 21.3. Bulkhead và pool không thay thế nhau

**Bulkhead** giới hạn số logical calls/attempts được phép vào một dependency. **Connection pool** quản lý các network resources. Nếu chỉ giới hạn connection pool nhưng cho hàng nghìn callers đợi vô hạn, toàn ứng dụng vẫn có thể hết heap/threads/deadline. Ngược lại, bulkhead quá thấp làm reject trước khi pool sử dụng hết capacity.

Phân rõ:

```text
Inbound admission/rate limit
  -> provider bulkhead
  -> bounded pending queue
  -> connection pool/HTTP2 streams
  -> upstream quota
```

Giới hạn tối ưu của từng tầng phải tính cả caller SLA và backpressure, không chỉ mean concurrency.

## 22. Timeout và cancellation làm thay đổi số request đang xử lý

Giả sử Inventory chạy 120 attempts/s, provider bỗng chuyển từ mean 250 ms sang gần 2 giây và gần như mọi call sẽ timeout:

```text
Trước sự cố:
  L ≈ 120 × 0,25 = 30

Sau sự cố, nếu 120 attempts/s vẫn được duy trì
và mỗi attempt hết hạn sau ~2 s:
  L ≈ 120 × 2 = 240
```

Đây là một **ước lượng trạng thái ổn định giả định sau khi timeout được áp dụng**, không phải peak tức thời hay điều chắc chắn vì rate limit/bulkhead có thể cản admission. Nhưng nó cho thấy timeout dài làm tăng thời gian chiếm tài nguyên.

### 22.1. Timeout ngắn hơn không đồng nghĩa thành công tốt hơn

Giảm timeout từ 2 s xuống 200 ms có thể làm giảm measured in-flight từ 240 xuống 24 với cùng offered attempt rate, nhưng phần lớn requests có thể thất bại. Không tối ưu chỉ số in-flight bằng cách “cắt” timeout vô lý:

- Kiểm success/error/cancellation rates.
- Kiểm business SLO và provider latency distribution.
- Kiểm số attempts thực tế từ retries.
- Kiểm resources được release sau timeout.

### 22.2. Cần giới hạn **tổng** operation deadline

Nếu mỗi attempt có timeout 2 s nhưng retry 4 attempts và backoff, logical operation có thể sống hơn 8 s. Caller deadline 3 s phải được truyền xuống và giảm dần theo remaining budget. Khi deadline hết, không khởi tạo attempt mới; cancellation phải được propagate tới transport nếu có thể.

### 22.3. Logical gauge có thể giảm nhưng connection vẫn leak

Nếu reactive publisher timeout và `doFinally` giảm active logical gauge, nhưng body publisher/socket chưa được cancel/release, network occupancy thực tế có thể vẫn cao. So gauge với pool active/idle, open connections, socket states và memory buffers; test cleanup trên partial-body, remote reset, cancellation và retries.

### 22.4. Timeout bị tính sai vào duration metric

Một HTTP client Timer có thể dừng khi future timed out dù socket exchange còn chạy, hoặc có transport-level attempt chưa được counted. Khi đó `rate(duration_sum)` đánh giá thấp **network occupancy**. Trong sự cố cần ưu tiên observed active resources và kiểm instrumentation semantics, không ép số liệu cho khớp Little's Law.

## 23. Mỗi request giữ bao nhiêu bộ nhớ?

Concurrency không chỉ làm tốn connection slots; request có thể giữ:

- Metadata, URI, headers, authentication state.
- Request/response body buffers.
- Deserialization DTO/object graphs.
- Retries/backoff/circuit breaker state.
- Pending subscriptions, callbacks hoặc blocked stack frames.

Giả sử mỗi active request phải giữ 128 KiB buffers trong một phase và `L=60` cho phase đó:

\[
60 \times 128\ \mathrm{KiB} = 7.680\ \mathrm{KiB}
\approx 7,5\ \mathrm{MiB}
\]

Đây mới là buffers giả định, chưa gồm object overhead, TLS, pool, Netty allocator, heap fragmentation hoặc GC. Nếu một endpoint vô tình buffer **2 MiB**/request và có **1.000 requests đồng thời**, chỉ riêng body buffers đã khoảng **2.000 MiB (≈1,95 GiB)**.

### 23.1. Streaming không có nghĩa memory bằng 0

Streaming response/backpressure có thể giới hạn bytes giữ trong memory tại mỗi thời điểm, nhưng cần:

- Consumer xử lý nhanh hoặc demand bounded.
- Max in-memory size và max response bytes.
- Backpressure đúng giữa network và downstream processing.
- Cancellation cleanup và không lưu toàn bộ stream trong logs.

Một response kéo dài nhiều giây cũng chiếm HTTP stream/connection lâu hơn, làm tăng occupancy trung bình dù không chiếm nhiều heap.

### 23.2. Khi nào tăng concurrency còn làm hiệu năng kém đi?

Tăng concurrency có thể gây:

- More context switching/blocking threads.
- GC pressure và memory allocation spikes.
- Connection churn hoặc TLS handshake overhead.
- Upstream 429/503/rate-limit.
- Head-of-line blocking và queue latency.
- Retry storms làm effective arrival rate tăng.

Lúc đó `W` tự tăng khi `C` tăng; không thể giữ giả định mean latency 200 ms cố định rồi dự đoán capacity tuyến tính mãi.

## 24. Thiết kế load test kiểm chứng Little's Law

Một phép tính từ metrics là điểm xuất phát; hãy dùng load test để kiểm khi traffic tăng, upstream chậm và retry/cancellation xuất hiện.

### 24.1. Thiết lập thử nghiệm

Một bài test Inventory HTTP client có thể chia thành các pha:

| Pha | Offered rate | Upstream simulated mean | Nội dung cần quan sát |
| --- | ---: | ---: | --- |
| Warm-up | 20 attempts/s | 150 ms | Pool, JIT, TLS/keep-alive ổn định |
| Baseline | 100 attempts/s | 200 ms | Predicted mean in-flight ≈20 |
| Peak hợp lệ | 200 attempts/s | 200 ms | Predicted ≈40 nếu duy trì ổn định |
| Slow dependency | 100 attempts/s | 800 ms | Predicted ≈80 nếu có đủ capacity |
| Burst | 400 attempts/s trong 3 s | Biến thiên | Peak gauge/queue, không áp steady state mù |
| Failure | 100 attempts/s | Timeout/503 | Retry amplification và resource cleanup |

Mọi rates/latencies ở đây là giả định để tạo thí nghiệm. Test phải có đủ duration để quan sát ổn định, ramp-up/ramp-down và warm connection. Đối với workload có TLS/proxy/DNS, mock server cần cấu hình transport sát thực tế khi đánh giá resource capacity.

### 24.2. Open-loop vs closed-loop load generation

**Open-loop** phát arrivals theo schedule/rate độc lập phần lớn với thời gian request trước hoàn tất, nên có thể duy trì offered load tới khi generator bị giới hạn. Đây là cách hữu ích để quan sát queueing/backpressure dưới traffic burst.

**Closed-loop** có `N` virtual users, mỗi user thường gửi request tiếp theo khi request trước hoàn tất (có thể chờ think time). Khi server chậm, generator tự giảm offered rate; vì vậy một test closed-loop cố định số users có thể che mất overload sẽ xảy ra khi traffic ngoài đời không giảm.

Với closed-loop cùng thời gian nghĩ `Z` và mean response time `R`, một quan hệ cơ bản của workload ổn định là:

\[
X \approx \frac{N}{R+Z}
\]

Đây là **interactive response-time law** cho fixed population, không thay cho phép đo arrival rates và không nghĩa client tự phát work vô hạn.

### 24.3. Coordinated omission

Nếu load generator chỉ đo những requests đã được gửi và generator dừng phát requests mới khi request trước chậm, histogram có thể **bỏ lỡ khoảng chờ mà real user phải trải qua**. Hiện tượng này gọi là coordinated omission.

Khi benchmark:

- Ghi cả **scheduled arrival time**, actual send time, response completion và rejection.
- Báo cáo offered RPS, achieved RPS và queueing inside generator.
- Không chỉ xuất latency của successful completions.
- Đảm bảo load generator không bị CPU/network bottleneck trước system under test.

Không kết luận provider chịu tải 300 RPS chỉ vì 300 requests/s được cấu hình trong test script; cần xác nhận actual offered/accepted/completed counts.

### 24.4. Các metric cần thu trong load test

```text
Arrival:
  scheduled_offered_rate
  actual_sent_attempts_rate
  rejected_before_client_rate

HTTP:
  completed_attempts_rate
  success_rate / error_rate / timeout_rate
  mean / p50 / p95 / p99 attempt latency
  logical operation mean / p95 / p99
  retry attempts per logical call

Resources:
  active_attempts gauge
  pending-acquire gauge + wait duration
  active/idle/allocated connections, HTTP/2 streams
  bulkhead permits, pending queue, rejects
  CPU, heap, GC, network bytes, TLS handshakes

Protection:
  deadline_exceeded count
  cancellation count
  provider 429/503
  open circuit breaker events
```

Đối chiếu `L_\text{estimated}=\lambda W` với time-average active gauge trong **từng giai đoạn tải ổn định**, không chỉ với một screenshot ngay sau khi traffic ngừng.

## 25. Kiểm chứng hình học bằng một test timeline

Không cần chạy network để minh họa bản chất time-average count. Giả sử có ba requests nằm hoàn toàn trong một cửa sổ `[0, 500 ms)`:

```text
Request A: [  0, 300) ms
Request B: [100, 400) ms
Request C: [200, 500) ms

Time t      Active N(t)
  0..100       1
100..200       2
200..300       3
300..400       2
400..500       1
```

Diện tích:

\[
\int_0^{500\mathrm{ms}} N(t)dt
  = 100(1+2+3+2+1)
  = 900\ \mathrm{request\cdot ms}
\]

\[
\bar L = 900/500 = 1,8
\]

Đếm theo completed requests:

\[
\lambda = 3/0,5 = 6\ \mathrm{request/s}
\qquad W = 0,3\ \mathrm{s}
\]
\[
\lambda W = 6\times0,3=1,8
\]

Trong ví dụ hữu hạn này, mọi request bắt đầu và kết thúc trong cửa sổ nên diện tích bằng tổng durations **chính xác**. Với production cửa sổ trượt, có requests đã bắt đầu trước hoặc kết thúc sau, cần tính **phần overlap với cửa sổ**, không lấy toàn bộ duration rồi kết luận equality ở mọi cửa sổ ngắn.

### 25.1. JUnit kiểm chứng cả hai cách tính

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class LittleLawTimelineTest {
    @Test
    void timeAverageMatchesThroughputTimesMean() {
        // [startMillis, endMillis), all inside [0, 500).
        long[][] intervals = {
            {0, 300}, {100, 400}, {200, 500}
        };

        long totalOccupiedMillis = 0;
        for (long[] interval : intervals) {
            totalOccupiedMillis +=
                    interval[1] - interval[0];
        }

        double observedTimeAverage =
                totalOccupiedMillis / 500.0;
        double throughput = 3 / 0.5;  // request/s
        double meanResidence = 0.3;   // s

        assertEquals(1.8, observedTimeAverage, 1e-9);
        assertEquals(observedTimeAverage,
                throughput * meanResidence, 1e-9);
    }
}
```

### 25.2. Trường hợp request vượt ranh giới cửa sổ

Giả sử request D bắt đầu ở -100 ms và kết thúc ở +200 ms trong cửa sổ `[0,500)`. Tổng thời gian request là 300 ms, nhưng đóng góp cho diện tích ở cửa sổ chỉ **200 ms**. Cần clip mỗi interval:

\[
\text{overlap}_i =
\max(0,\min(end_i,T)-\max(start_i,0))
\]

Đây là một lý do `rate(duration_sum)` của completed attempts trong thời gian ngắn có thể lệch đáng kể so với live active gauge; request crossing boundaries chưa được phản ánh đầy đủ trong completed-sample durations.

## 26. Đọc dashboard từ dữ liệu thực tế

Hãy nhìn đồng thời các biểu đồ:

```text
Panel 1: Offered logical calls/s
Panel 2: Completed HTTP attempts/s (by provider)
Panel 3: Attempt mean, p95, p99 latency
Panel 4: Estimated mean active attempts = rate(duration_sum)
Panel 5: Actual active attempts gauge
Panel 6: Pool active/idle/pending + acquire latency
Panel 7: Retries, timeouts, cancellation, 429/503
Panel 8: CPU/memory/GC/network
```

### 26.1. Dấu hiệu hệ thống tương đối ổn định

- Offered rate ≈ admitted/completed rate (sau khi account reject/response class).
- Active gauge dao động quanh estimated mean.
- Pending pool thấp, không có xu hướng tăng.
- p95/p99 và retries không tăng liên tục.
- Latency/resource usage đáp ứng SLO.

### 26.2. Dấu hiệu bắt đầu bão hòa

- Active gauge chạm sát bulkhead limit/pool stream limit.
- Pending acquire và queue wait tăng.
- p95/p99 tăng nhanh, throughput không tăng theo offered rate.
- Timeout/reject/cancel tăng và successful throughput chững lại.
- Attempts/logical call tăng do retry amplification.

### 26.3. Dấu hiệu instrumentation chưa đúng

- Estimate rất thấp nhưng gauge active cao và nhiều requests không kết thúc.
- Active gauge âm hoặc luôn tăng dù traffic dừng: increment/decrement không cân.
- `rate(duration_sum)` chỉ tính 2xx nhưng gauge tính cả 4xx/5xx/timeouts.
- Timer dừng ở headers nhưng network body stream tiếp tục.
- Một metric cộng across pods, metric còn lại chỉ lấy một replica.
- Metric label `route` dùng raw URI, làm cardinality rất cao và aggregation sai.

### 26.4. Alert dựa trên nhiều tín hiệu, không dựa vào một giá trị `L`

Một cảnh báo hữu ích có thể kết hợp:

- Provider-specific error/timeout rate vượt mức chấp nhận.
- Pending queue/active-to-limit ratio duy trì cao.
- p95 latency vi phạm SLO.
- Completed throughput thấp hơn offered/admitted rate đáng kể.
- Elevated retry amplification.

Ví dụ active ≈ 90% limit trong 1 giây chưa chắc cần alert nghiêm trọng nếu burst được xử lý nhanh. Nhưng cùng tỷ lệ trong nhiều phút, pending backlog tăng và p99 vi phạm SLO là tín hiệu rõ ràng hơn.

## 27. Runbook: tăng RPS nhưng throughput không tăng

**Sự cố minh họa:** Inventory dashboard lúc bình thường:

```text
Inbound logical operations: 180/s
Inventory attempts: 180/s
Mean attempt latency: 180 ms
Estimated mean active: 32.4
HTTP attempt bulkhead: 64 slots
```

Sau một rollout, provider response time tăng gần **1,2 giây**. Nếu giả sử attempts tiếp tục được admit ở 180/s, demand sẽ thành:

\[
L_\text{hypothetical} = 180 \times 1,2 = 216
\]

Nhưng bulkhead chỉ có 64 slots, nên **216 không phải actual active count**. Nếu active service duration giữ 1,2 giây, upper bound throughput lý tưởng chỉ khoảng:

\[
X_\text{slots} \lesssim 64/1,2 \approx 53,3\ \mathrm{attempt/s}
\]

Sự cố vì vậy có thể tạo pending queue, rejections và tăng deadline exceeded thay vì hoàn tất 180/s. Nếu 25% logical calls retry một lần, offered HTTP attempts có thể tăng tới 225/s trong mô hình đơn giản; nhưng thực tế nhiều retries bị queue/deadline chặn. Không dùng số offered 225/s × 1,2 s để khẳng định có 270 active attempts khi limit là 64.

### 27.1. Điều tra theo thứ tự

1. **Xác định đơn vị đo:** RPS là logical calls, admitted HTTP attempts hay completed attempts? W là mean hay p95?
2. **Kiểm ranh giới:** Timer tới response headers, full body hay có cả pool wait/retry?
3. **Kiểm active gauge:** Có chạm bulkhead limit không? Có attempts rất lâu không complete?
4. **Kiểm pending queues:** Bulkhead queue và pool pending có tăng không, có reject không?
5. **Kiểm retry amplification:** Lần thử/operation tăng bao nhiêu? Mesh/gateway có retry ngầm không?
6. **Kiểm upstream status:** 429, 503, latency distribution và provider quota?
7. **Kiểm client resources:** HTTP/1.1 vs HTTP/2, active streams/connections, TLS, heap, GC, event loops?
8. **Kiểm caller deadline:** Timeouts có hủy request thật không? Backoff có giữ permit không?
9. **Phân tách latency:** Token refresh, pool acquire, connect/TLS, server, body, mapping.
10. **Mitigate theo policy:** Bounded queue, load shedding, rate limiting, cache/async work và fail fast cho dependency noncritical.
11. **Tránh sửa thiếu căn cứ:** Không tăng pool vô hạn để “giải quyết” upstream chậm hoặc 429.
12. **Đo sau thay đổi:** Achieved throughput, success rate, p95/p99, active/pending, memory và retry attempts.

### 27.2. Biện pháp khắc phục có thể ngược nhau

| Quan sát | Giả thuyết | Hướng xử lý cần đánh giá |
| --- | --- | --- |
| Pool pending cao, provider latency ổn, sockets ít | Pool limit quá thấp, connection reuse kém | Điều chỉnh pool/protocol, kiểm leaks |
| Provider 429 tăng, active không quá cao | Rate quota bị vượt | Rate limit, batch/cache, giảm retries |
| 503/timeouts tăng và retry attempts tăng | Retry storm | Giảm attempts, jitter, breaker, deadlines |
| Event loop CPU cao, tail latency tăng | Blocking code trên reactive event loops | Loại blocking, profiler |
| Inbound app threads tăng nhưng HTTP active thấp | Chờ token/lock/queue trước HTTP | Tách phases và xử lý bottleneck |
| Gauge active cao, completed throughput gần 0 | Requests stuck/chưa có duration samples | Timeout/cancel, inspect resources, fix missing instrumentation |
| Active thấp nhưng pool sockets mở rất nhiều | Idle keep-alive/oversized pool | Xem idle/max lifetime, không coi là active overload |

## 28. Những nhầm lẫn thường gặp

| Khẳng định sai | Cách hiểu đúng |
| --- | --- |
| “100 RPS × p95 500 ms = p95 concurrency 50.” | Little's Law cần mean W; tích với p95 không cho p95 của concurrency. |
| “L=30 thì luôn có 30 requests đang chạy.” | L là time-average; instantaneous count dao động. |
| “L=30 nghĩa cần đúng 30 TCP connections.” | Idle pool, HTTP/2 streams và pool wait làm count khác nhau. |
| “L=30 nghĩa cần 30 event loop threads.” | Reactive I/O multiplexes many requests per thread. |
| “Mỗi logical call luôn có một HTTP request.” | Retry, redirect, fan-out và token requests tạo thêm attempts. |
| “Backoff giữ connection.” | Có thể giữ logical operation/permit, nhưng không nhất thiết socket. |
| “Chỉ đo successful latencies là đủ.” | Failed/timeout attempts có thể chiếm phần lớn total occupancy. |
| “0 completed RPS nghĩa không có in-flight.” | Có thể hàng nghìn requests đang stuck. |
| “Gộp mean của hai pods bằng trung bình cộng hai means.” | Cần weighted mean theo count hoặc total durations. |
| “Đường rate(duration_sum) luôn bằng live gauge.” | Chỉ gần trong steady state và khi boundaries/populations khớp. |
| “Thêm pool connections luôn tăng throughput.” | Upstream quota/CPU/network có thể là bottleneck. |
| “Đặt concurrency limit bằng ceil(λW) là tối ưu.” | Mean không mô tả burst, tail và SLO. |
| “HTTP/2 dùng một connection thì chỉ có một request.” | Một TCP connection có thể có nhiều concurrent streams. |
| “Càng rút ngắn timeout càng hiệu quả.” | Có thể tăng failure rate và retry amplification. |
| “Reactive không cần concurrency/backpressure limits.” | Nonblocking vẫn sử dụng memory, streams, provider capacity. |
| “Open-loop và closed-loop tests cho cùng kết quả.” | Closed-loop giảm offered load khi server chậm; có thể che overload. |
| “Tính capacity từ mean mà không cần load test.” | Mean chỉ là baseline; cần kiểm peak, p99 và resource limits. |
| “Một histogram latency nói luôn occupancy sockets.” | Cần phân biệt body consumption, pool, connection/stream occupancy. |

## 29. Checklist vận hành và capacity planning

1. **Đặt tên boundary:** logical operations, HTTP attempts, pool pending hay network occupancy?
2. **Kiểm đơn vị:** RPS = requests/s, mean latency đổi ms sang seconds?
3. **Cùng population:** Timer count/sum và gauge cùng provider, route, status outcomes, pods?
4. **Mean vs p95:** Có dùng đúng mean W cho `L=λW`?
5. **Steady state:** Offered, admitted và completed rates có cân bằng trong cửa sổ?
6. **Không che failures:** Đã tính cả timeouts, cancellations và lỗi vào durations?
7. **Active gauge:** Có đo direct in-flight và kiểm decrement cả success/error/cancel?
8. **Cross-window:** Samples chưa hoàn tất và calls crossing window có gây bias?
9. **Retry:** Có biết actual attempts/logical call, cả retries của mesh/gateway?
10. **Fan-out:** Mỗi downstream có arrival/attempt rate riêng?
11. **Bulkhead:** Concurrency slots và bounded queue có theo provider?
12. **Pool:** Active/idle/allocated/pending metrics được theo dõi?
13. **HTTP version:** Có phân biệt HTTP/1.1 connections với HTTP/2 streams?
14. **Timeout:** Connect, response, pool acquire và overall deadline được phân biệt?
15. **Cleanup:** Timeout/cancel có giải phóng socket/body buffer?
16. **Capacity:** Headroom dựa trên peak/variance/provider quotas, không chỉ mean?
17. **SLO:** p95/p99, error rate và throughput có đáp ứng mục tiêu?
18. **Backpressure:** Pending queues được bound, có reject/load shedding rõ?
19. **Metrics:** Labels bounded, không raw URLs, request IDs hoặc secrets?
20. **Testing:** Có open-loop load test, slow-body, errors, burst, retries và cancellation?
21. **Memory:** Body buffering × in-flight count có được giới hạn?
22. **Change management:** Mỗi lần đổi timeout/pool/retry có đo lại active/pending và latency?

## 30. Bài tập tổng hợp: traffic tăng và upstream chậm

**Bối cảnh:** Một HTTP integration adapter sử dụng Spring `WebClient` để gọi Inventory. Hệ thống đang có:

```text
Inbound logical operations:       160/s
Inventory calls per operation:      1
Retry rate lúc bình thường:         0%
Mean HTTP attempt latency:       175 ms
p95 HTTP attempt latency:        850 ms
Bulkhead max active attempts:       64
Bounded pending queue:              32
Client/protocol:                  HTTP/2
Overall caller deadline:          3 s
```

Sau đó provider tăng latency lên mean 1,2 s và 12% logical operations cần đúng một retry. Đội vận hành cân nhắc tăng `maxConnections` từ 8 lên 64.

**Câu hỏi:**

1. Mean Inventory in-flight attempts bình thường là bao nhiêu?
2. Có được lấy `160 × 0,850` rồi gọi đó là p95 in-flight không?
3. Khi 12% logical calls được retry một lần, nếu vẫn giữ 160 logical calls/s, attempt rate dự kiến là bao nhiêu?
4. Nếu mean attempt occupancy vẫn 175 ms, estimated mean active attempts sau retry là bao nhiêu?
5. Nếu attempt mean tăng lên 1,2 s, demand theoretical không giới hạn là bao nhiêu?
6. Với bulkhead 64 attempts và mean occupancy 1,2 s, slot capacity upper-bound sơ bộ là bao nhiêu attempts/s?
7. Nếu offered attempts lớn hơn processed attempts, phần dư sẽ đi đâu?
8. Tăng TCP connections từ 8 lên 64 có nhất thiết cải thiện HTTP/2 throughput không?
9. Nếu active gauge ở 64 liên tục nhưng `rate(duration_sum)` chỉ tương đương 10, cần điều tra những gì?
10. Vì sao giảm response timeout từ 3 s xuống 100 ms có thể khiến dashboard in-flight thấp nhưng business SLO tệ hơn?
11. Nêu ba tín hiệu nên quan sát trước khi đổi pool/bulkhead và ba test cần chạy sau khi đổi.
12. Nếu một số requests là payment POST thay vì Inventory GET, retry policy cần thay đổi thế nào?

### 30.1. Lời giải từng bước

**Câu 1:** Không có retry, 160 HTTP attempts/s, mean 0,175 s:

\[
L_\text{baseline} = 160 \times 0,175 = 28
\]

Ước lượng **28 active HTTP attempts trung bình** theo boundary của attempt timer.

**Câu 2:** Không. p95 là percentile latency, không phải mean; `160 × 0,850 = 136` chỉ là một what-if multiplication, **không phải p95 active requests**. Muốn biết peak/p95 concurrency cần time series/histogram của active count.

**Câu 3:** Retry amplification `A=1+0,12=1,12` khi 12% logical calls phát đúng một extra attempt:

\[
\lambda_\text{attempt} = 160 \times 1,12
= 179,2\ \mathrm{attempt/s}
\]

**Câu 4:** Giữ giả định mean occupancy 175 ms:

\[
L_\text{after retries} =
179,2 \times 0,175 = 31,36
\]

Đây là mean theoretical demand, không phải số nguyên bắt buộc tại từng thời điểm.

**Câu 5:** Nếu latency thực tăng lên 1,2 s và tất cả attempts vẫn admitted:

\[
L_\text{unconstrained} = 179,2 \times 1,2
= 215,04
\]

Khoảng 215 active attempts sẽ cần thiết để duy trì throughput đó **nếu provider/network có thể thực sự phục vụ** và service time không đổi dưới tải.

**Câu 6:** Với `C=64`:

\[
X_\text{bound} \lesssim 64/1,2
\approx 53,3\ \mathrm{attempt/s}
\]

Đây là upper-bound sơ bộ của attempt slots, không phải successful business throughput.

**Câu 7:** Attempts có thể xếp hàng trong 32 pending slots, bị bulkhead reject, hết deadline hoặc bị caller cancel. Nếu queue unbounded, backlog tăng mạnh; với bounded queue, rejected rate tăng nhưng system được bảo vệ hơn.

**Câu 8:** Không nhất thiết. HTTP/2 multiplex nhiều streams trên một connection; bottleneck có thể là provider processing, max streams, quota, bulkhead, memory hoặc queue. Tăng connections có thể tăng overhead/công suất đánh vào upstream mà không cải thiện SLO.

**Câu 9:** Kiểm population khác nhau, requests còn stuck chưa completed, timer dừng ở headers, statuses/errors bị exclude, gauge decrement bug, per-pod aggregation và time window. Nếu active vẫn 64 lâu, cần kiểm cancellation/network resources và per-attempt age.

**Câu 10:** Response timeout 100 ms có thể làm fail những calls hợp lệ 175 ms hoặc lâu hơn; thấp in-flight do cắt ngắn request, đổi lại failure/retry rate tăng. SLO là end-to-end outcomes, không phải giảm L bằng mọi giá.

**Câu 11:** Trước khi đổi: active/pending gauges, success/error/timeout + p95/p99, provider 429/503/attempt throughput; ngoài ra xem CPU/memory. Sau khi đổi: baseline/burst load test, slow-response/timeout test, cancellation/retry/connection cleanup test.

**Câu 12:** Payment POST cần idempotency key ổn định và contract/provider replay semantics, đặc biệt khi timeout khiến outcome unknown. Không retry POST bằng policy của GET chỉ vì provider trả 503.

### 30.2. Bài tập mở rộng

Thiết kế một dashboard cho ba providers Inventory/Billing/Shipping với các input:

```text
Inventory: 160 attempts/s × 175 ms
Billing:    35 attempts/s × 900 ms
Shipping:   12 attempts/s × 1.4 s
```

Tự tính estimated mean concurrency từng provider, so với observed gauges và giải thích vì sao tổng số in-flight HTTP attempts khác tổng inbound requests. Gợi ý đáp số:

```text
Inventory: 160 × 0.175 = 28.0
Billing:    35 × 0.9   = 31.5
Shipping:   12 × 1.4   = 16.8
Total expected mean attempts across providers = 76.3
```

Giá trị tổng là **sum of per-provider mean attempt occupancies** trong một population ổn định; không mô tả max, không tự quyết định thread count/connection count và có thể bao gồm fan-out cùng lúc.

## 31. Tổng kết

Một HTTP client hiệu quả phải biết **tốc độ work đi qua** và **mỗi work ở lại bao lâu**. Công thức nền tảng:

\[
\boxed{\text{Mean in-flight} \; L
= \text{Throughput}\; \lambda
\times \text{Mean residence time}\; W}
\]

Với `120 requests/s` và mean `250 ms` trên cùng boundary, có khoảng **30 requests đang xử lý trung bình**. Nhưng sử dụng đúng công thức còn quan trọng hơn thuộc công thức:

- **Chọn đúng ranh giới:** logical operation, HTTP attempt, pending pool hay active network exchange không phải cùng một đại lượng.
- **Dùng mean và đúng đơn vị:** Đổi ms sang s, không thay p95/p99 vào `W` rồi tuyên bố có p95 concurrency.
- **Kiểm steady state:** Offered arrivals, admitted/completed throughput và backlog phải được đọc cùng nhau; bursts và overload cần active gauges trực tiếp.
- **Tính retry/fan-out:** Một logical request có thể tạo nhiều HTTP attempts trên các providers, làm network throughput và occupancy tăng.
- **Không nhầm resource counts:** Active HTTP attempts không tự bằng TCP sockets, HTTP/2 streams, blocked threads hoặc heap buffers.
- **Đo thay vì chỉ đoán:** Timer count/sum, `rate(duration_sum)`, active gauge, pool pending, failure/timeout/cancellation và latency distributions cùng giúp xác minh giả định.
- **Bảo vệ hệ thống:** Bounded queues, bulkheads, overall deadlines, rate limits, idempotent retries và cancellation cleanup quan trọng hơn tăng pool vô hạn.
- **Thử nghiệm thực tế:** Open-loop/burst load tests cùng đo achieved throughput, p95/p99 và resource usage là bước cần thiết trước khi chốt capacity.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, định luật Little là cầu nối giữa **lưu lượng HTTP**, **độ trễ của dependency** và **khối lượng công việc đang tồn tại**. Sử dụng nó để đặt giả thuyết, dùng instrumentation để kiểm chứng, rồi quyết định concurrency, pooling và backpressure theo SLO và năng lực thực của từng nhà cung cấp.
