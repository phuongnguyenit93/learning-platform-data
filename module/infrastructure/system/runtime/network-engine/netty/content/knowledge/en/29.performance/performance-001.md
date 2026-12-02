# Đặt mô hình tải trước khi chọn cấu hình

> **Chương:** Hiệu năng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP; thực hành `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` và tránh chặn event loop.  
> **Trọng tâm:** Chọn cấu hình Netty từ **mô hình tải định lượng** và **mục tiêu dịch vụ**, không đoán số thread, kích thước buffer hoặc timeout theo một benchmark echo không đại diện cho production.

## 1. Vì sao phải mô hình hóa tải trước khi tuning?

Cùng một server có thể đáp ứng 50.000 kết nối nhàn rỗi nhưng gặp quá tải khi chỉ 500 kết nối đồng thời gửi nhiều request lớn. Một benchmark echo trên localhost có thể báo throughput rất cao nhưng vẫn không dự báo được latency sản phẩm khi đi qua TLS, database, broker và mạng di động. Ngược lại, tăng số `NioEventLoopGroup` từ 4 lên 32 không cải thiện được một database đã bão hòa; tăng `WRITE_BUFFER_WATER_MARK` có thể chỉ giữ thêm bytes của client đọc chậm.

Một quyết định cấu hình có căn cứ phải trả lời ba câu:

1. **Tải nào?** Có bao nhiêu kết nối, request/s, message/s, kích thước payload, kiểu burst, vòng đời kết nối, tỷ lệ lỗi, TLS handshake và tốc độ downstream?
2. **Chất lượng nào?** p95/p99 end-to-end latency, tỷ lệ thành công, giới hạn bộ nhớ/CPU, throughput mục tiêu, thời gian phục hồi sau burst và hành vi khi quá tải?
3. **Bằng chứng nào?** Benchmark tái lập được, đo cả phía client và server, load generator đủ mạnh, so sánh một thay đổi mỗi lần và kiểm tra cả overload.

Không có “cấu hình Netty nhanh nhất” cho mọi ứng dụng. Netty là bộ khung I/O bất đồng bộ; bottleneck thực tế có thể nằm ở socket, `EventLoop`, codec, allocator, TLS, worker pool, database hoặc chính máy phát tải.

**Kết quả mong đợi:** sau bài này người học có thể viết một *workload contract*, ước lượng sơ bộ ngân sách CPU/network/memory/concurrency, chuyển workload thành giả thuyết cấu hình Netty và lập phép thử xác nhận/loại bỏ từng giả thuyết.

## 2. Những số liệu phải định nghĩa riêng

### 2.1. Không đánh đồng kết nối với request

| Đại lượng | Đơn vị | Ý nghĩa |
| --- | --- | --- |
| `open_connections` | TCP Channels | Tổng kết nối đang mở; nhiều kết nối có thể idle |
| `connection_arrival_rate` | Connections/s | Tốc độ tạo kết nối mới, ảnh hưởng accept, TLS và auth |
| `offered_load` | Requests/s | Tốc độ nguồn **muốn gửi**, kể cả khi server không theo kịp |
| `attempted_load` | Requests/s | Tốc độ client thực sự phát, có thể thấp hơn scheduled |
| `admitted_load` | Requests/s | Tốc độ server chấp nhận vào xử lý |
| `completed_throughput` | Requests/s | Request hoàn tất theo tiêu chí đã định |
| `in_flight_requests` | Requests | Đã gửi/chấp nhận nhưng chưa có kết quả cuối |
| `message_rate` | Frames/s | Số frame qua giao thức; không nhất thiết bằng requests/s |
| `service_time` | ms | Thời gian một tài nguyên xử lý công việc, không tính mọi chờ đợi |
| `response_time` | ms | Tổng thời gian theo ranh giới đo, có thể gồm queue/network |

Ví dụ 10.000 Channels mỗi kết nối phát một message/phút tạo trung bình khoảng 167 message/s. Cùng 10.000 Channels ấy nếu phát đồng loạt một message trong 0,1 giây sẽ tạo burst tương đương 100.000 message/s trong cửa sổ ngắn. Một con số “10.000 concurrent clients” không biểu đạt được khác biệt này.

Tương tự, không thể khẳng định “chịu được 3.000 RPS” nếu thực tế máy phát tải định gửi 3.000 RPS nhưng server chỉ hoàn tất 1.500 RPS, còn lại timeout hoặc bị từ chối.

### 2.2. Phân biệt các loại latency

Một request có thể trải qua: queue client → network → TLS/decode → queue business → CPU/DB/RPC → encode/write buffer → network → nhận response. Đo toàn tuyến từ client khác đo riêng thời gian handler:

- **End-to-end latency:** từ thời điểm request được lên lịch/phát tại client đến lúc client nhận đủ response, theo mô hình tải đã chọn.
- **Server application latency:** từ khi message được handler chấp nhận đến khi xử lý xong ở server.
- **Queue wait:** từ lúc task vào hàng đợi đến khi worker bắt đầu.
- **Write-future completion:** Netty đã hoàn tất/thất bại thao tác ghi theo transport; **không chứng minh peer đã đọc hoặc nghiệp vụ đã commit**.
- **Downstream latency:** thời gian thực tế trong DB, API, cache hoặc broker.

Đo phân phối p50/p95/p99 và tỷ lệ timeout/từ chối. Chỉ công bố thời gian trung bình của những request thành công có thể che giấu tail latency. Không cộng trực tiếp p99 của từng tầng rồi gọi đó là p99 end-to-end: phân phối và tương quan giữa các tầng khác nhau.

Một SLO ví dụ: “ở 3.000 request/s và 10.000 kết nối thường trú, p99 end-to-end dưới 200 ms, ít nhất 99,9% request thành công; hệ thống phục hồi sau burst trong 30 giây”. Đây là **giả định bài học**, không phải chuẩn chung.

### 2.3. Workload cần bao gồm phân phối chứ không chỉ số trung bình

Đừng ghi `payload = 2 KiB` nếu thực tế 70% request 256 B, 25% 4 KiB và 5% 64 KiB. Payload lớn có thể làm thay đổi chi phí cấp phát `ByteBuf`, direct memory, mã hóa TLS, write buffer và TCP segmentation.

Cũng cần biết request mix (đọc/ghi/streaming/heartbeat), có cần thứ tự response không, deadline của từng loại tác vụ, tỷ lệ retry, số request trên một Channel, nhóm client nhanh/chậm và tình huống nguồn phát đồng bộ.

## 3. Bảng workload contract cho một Netty service

| Nhóm tải | Phải khai báo | Vì sao quan trọng |
| --- | --- | --- |
| Kết nối sống lâu | Tổng Channel, thời gian sống, tỷ lệ nhàn rỗi | Chi phí FD, socket/Channel state, timers |
| Kết nối mới | New connections/s, TLS handshakes/s, reconnect burst | CPU handshake, accept backlog, giới hạn OS |
| Request-response | Offered RPS, mix, phân phối payload và response | CPU/codec, queue, bandwidth |
| Streaming | Frames/s, chiều dữ liệu, tốc độ consumer đọc | Backpressure, outbound pending bytes |
| Lệnh ghi | Tỷ lệ write, DB commit, idempotency | Downstream bottleneck và replay |
| Heartbeat | Interval, số Channel, frame size | Scheduler, connection liveness, overhead |
| Tải đỉnh/burst | Hệ số peak/average, thời gian và đồng bộ | Admission, queue và thời gian phục hồi |
| Tải sai/không tin cậy | Frame quá dài, parser errors, AUTH sai | Giới hạn frame, CPU và thời gian đóng |
| Mạng bất thường | RTT, jitter, packet loss, client đọc chậm | p99, write backlog và timeout |
| Phụ thuộc downstream | Service time, concurrency, timeout, pool size | Năng lực thực thường nằm ngoài Netty |

Nên xây dựng ít nhất ba kịch bản: **steady state**, **peak theo kế hoạch** và **overload/recovery**. Nếu production có TLS/mTLS thì benchmark phải dùng cấu hình xác minh chứng chỉ thật; không dùng kết quả plaintext thay cho TLS.

### 3.1. Ví dụ workload giả định

Một server nhận thông điệp từ thiết bị:

- 8.000 kết nối thường trú; 80% chỉ heartbeat 30 giây một lần.
- 20% hoạt động, mỗi thiết bị gửi 5 frame/s, kích thước 512 B.
- ACK mỗi frame 64 B; 200 kết nối/s được thiết lập lại trong các thời điểm xấu.
- 70% frame xử lý đơn giản, 30% cần gọi downstream.
- P99 latency mục tiêu 150 ms trong giờ cao điểm; không được bỏ lệnh nghiệp vụ đã ACK.

Tải message trung bình sơ bộ: 6.400 thiết bị idle / 30 giây ≈ 213 heartbeat/s; 1.600 thiết bị active × 5 = 8.000 frame/s. Tổng ít nhất ≈ 8.213 frame/s theo giả định; nếu heartbeat của active devices cũng phát riêng, phải cộng nó vào. Đây chỉ là thông số khởi đầu: cần bổ sung burst, response distribution, TLS handshake, CPU cost, số lệnh cần DB và retry behavior.

### 3.2. Tài nguyên bị ảnh hưởng bởi loại tải

```mermaid
flowchart LR
    A["Workload: connections / arrival / payload / mix"] --> B["Transport TCP/UDP + TLS"]
    B --> C["EventLoop + decoder + ByteBuf"]
    C --> D["Business queue + concurrency"]
    D --> E["Database / RPC / storage"]
    E --> F["Response encoding + ChannelOutboundBuffer"]
    F --> G["Client-perceived latency & success"]
```

Tăng khả năng của tầng trước không giúp toàn hệ nếu tầng sau vẫn là điểm nghẽn. Ví dụ tăng threads đọc socket khi DB đã bão hòa chỉ có thể làm tích lũy nhiều request hơn.

## 4. Mô hình phát tải: open-loop, closed-loop và coordinated omission

### 4.1. Closed-loop: mỗi client chờ response mới gửi tiếp

```text
Client A: send → wait → receive → think → send
Client B: send → wait → receive → think → send
```

Tốc độ request thường tự giảm khi server chậm, vì client phải chờ. Mô hình này có thể phù hợp với người dùng tương tác hoặc hệ thống có giới hạn concurrency thực sự, nhưng không đại diện cho nguồn telemetry phát theo đồng hồ độc lập.

### 4.2. Open-loop: phát theo lịch, không phụ thuộc response

```text
t = 0 ms:  send scheduled request 1
t = 1 ms:  send scheduled request 2
t = 2 ms:  send scheduled request 3
... response có thể đến muộn, không quyết định lịch phát.
```

Open-loop dùng một lịch arrival rate độc lập với latency server, phù hợp khi production nhận sự kiện theo lịch/từ nhiều nguồn độc lập. Máy phát tải cần đủ mạnh để không tự làm mất lịch phát; đo riêng thời điểm dự kiến, thời điểm thực gửi và khả năng chậm lịch.

### 4.3. Coordinated omission: đo thiếu những khoảng thời gian xấu

Khi server chậm, một client closed-loop ngừng gửi request mới và chỉ ghi latency của những request đã thực sự phát. Những request **lẽ ra xuất hiện** nếu nguồn phát độc lập sẽ biến mất khỏi tập đo, khiến p99 nhìn đẹp giả tạo.

Để tránh kết luận sai:

1. Lưu đủ scheduled, attempted, admitted, completed, failed và timed out.
2. Định nghĩa latency từ thời điểm lên lịch khi đánh giá open-loop, hoặc báo riêng scheduling delay.
3. Không lọc timeout khỏi báo cáo độ tin cậy rồi gọi phần còn lại là “toàn bộ workload”.
4. Đo CPU, NIC và queue của máy phát tải; khi generator quá tải, offered load thực không còn như yêu cầu.
5. Giữ nguyên mô hình phát tải khi so sánh cấu hình; không trộn kết quả open-loop với closed-loop.

**Kết luận bước mô hình:** Nếu chưa biết traffic phát ra theo quy luật nào và giới hạn nào khiến client ngừng gửi, chưa thể tin một biểu đồ throughput/latency.
## 5. Ước lượng ngân sách trước khi tăng tham số

### 5.1. Little's Law cho lượng request in-flight

Ở trạng thái ổn định, trong cùng một ranh giới đo:

\[
L = \lambda W
\]

Trong đó `L` là số request trung bình đang trong hệ, `λ` là throughput hoàn tất trung bình và `W` là response time trung bình (đơn vị giây).

Ví dụ `λ = 3.000 request/s`, `W = 25 ms = 0,025 s` thì:

\[
L = 3000 \times 0.025 = 75
\]

Trung bình có khoảng 75 request in-flight trong ranh giới này. **Không thay p99 vào công thức trên để tính “p99 concurrency”**: Little's Law sử dụng các đại lượng trung bình và giả định phù hợp. Burst và phân phối tail cần được đo thêm.

Đừng đánh đồng `L` với số TCP Channels. Một Channel có thể có 0 hoặc nhiều request outstanding tùy protocol, multiplexing và giới hạn per-channel.

### 5.2. Tính CPU demand sơ bộ

Nếu request cần trung bình `0,5 ms` CPU server, với 3.000 request/s, nhu cầu CPU xấp xỉ:

\[
3000 \times 0.0005 = 1.5 \ \text{CPU-seconds/second}
\]

Tức tương đương 1,5 logical cores chạy bận 100% chỉ cho phần CPU đó, chưa tính TLS, GC, kernel, logging, monitoring và các loại request khác. Với mục tiêu không vượt quá 60% utilization, phần việc này cần xấp xỉ `1,5 / 0,6 = 2,5` logical cores trước overhead.

**Đây không phải công thức chọn số EventLoop.** Khi xử lý có blocking, CPU còn có thể rảnh nhưng tail latency vẫn tăng. Cần đo `EventLoop` lag, CPU per-thread, runnable tasks, thread states và downstream latency để quyết định.

### 5.3. Tính lưu lượng theo chiều và kích thước frame

Với 3.000 request/s, request 1 KiB và response 4 KiB trung bình:

- Inbound payload ≈ 3.000 KiB/s ≈ **2,93 MiB/s**.
- Outbound payload ≈ 12.000 KiB/s ≈ **11,72 MiB/s**.

Đây mới là application payload, chưa có overhead TCP/IP, TLS records, ACK, retransmission, keepalive và mã hóa framing. Kích thước peak/burst có thể lớn hơn trung bình nhiều lần; traffic UDP lại có overhead datagram/drop khác TCP.

Với hàng trăm nghìn messages rất nhỏ mỗi giây, overhead *số frame/packets* có thể nổi bật hơn bandwidth tính bằng byte. Do đó benchmark phải ghi cả requests/s, messages/s, packets/s và bytes/s khi thích hợp.

### 5.4. Suy nghĩ về memory trên mỗi Channel và mỗi request

Một ngân sách tư duy:

\[
M_{total} \approx M_{JVM} + N_{conn}M_{conn}
+ N_{inflight}M_{request} + M_{outbound} + M_{TLS}
\]

Tùy công cụ đo, các nhóm có thể chồng nhau; đây là cách liệt kê chi phí, **không phải phép cộng chính xác nếu các nhóm đã tính trùng**. Theo dõi cả heap, direct memory, native allocator, thread stack, kernel socket memory và cgroup RSS.

Ví dụ 10.000 Channels có trung bình 12 KiB state/buffer liên quan mỗi Channel đã tiêu tốn khoảng 117 MiB trước các phần khác. Lấy số thực từ profiling và metrics, không coi 12 KiB là hằng số của Netty.

Với retained `ByteBuf` và business queue: một queue 2.000 phần tử × 64 KiB/frame có thể giữ gần 125 MiB payload, chưa tính worker đang chạy, buffers, object graph và những message đang chờ write. Bounded queue theo **số request** nên đi kèm giới hạn tổng **số byte** nếu payload phân phối rộng.

### 5.5. Queue budget theo deadline, không theo giá trị “rộng rãi”

Nếu mục tiêu p99 end-to-end 200 ms, ứng dụng không thể tiếp nhận một request có khả năng phải nằm trong queue hàng giây mà vẫn hứa đạt SLO. Cần:

1. Đo riêng `queue_wait` và `business_duration` theo phân phối.
2. Đặt deadline từng loại request, tính thời gian còn lại ngay lúc admission.
3. Giới hạn global/per-channel WIP và kích thước queue theo khả năng hoàn tất, không theo số kết nối.
4. Từ chối sớm hoặc tạm dừng nguồn phát khi không còn capacity; không âm thầm giữ request đến khi hết hạn.
5. Kiểm thử tail latency và tỷ lệ từ chối trong overload, đồng thời kiểm tra thời gian hệ thống trở lại bình thường sau burst.

Có thể dùng `L_q = \lambda W_q` cho **trung bình** ở đoạn queue khi hệ ổn định và ranh giới đo nhất quán; không dùng công thức này để tự suy ngưỡng p99.

## 6. Chuyển workload thành giả thuyết cấu hình Netty

Mỗi tham số nên gắn với **một bottleneck và phép đo có thể bác bỏ giả thuyết**.

| Hiện tượng quan sát | Đặt câu hỏi trước khi chỉnh | Nhóm cấu hình/thiết kế |
| --- | --- | --- |
| EventLoop CPU cao, lag tăng | Có CPU-bound/blocking code trong handler không? | Offload nghiệp vụ, cân nhắc số EventLoop |
| EventLoop rảnh nhưng p99 cao | DB/RPC chậm hay queue đã đầy? | Bounded business pool, downstream timeout/quota |
| Nhiều Channel idle, bộ nhớ cao | Per-channel state, TLS và socket buffers lớn bao nhiêu? | Connection lifecycle, timers, buffer budget |
| TLS handshakes/s cao | Kết nối churn hay client reconnect storm? | Reuse connection, TLS config, handshake capacity |
| Frame nhỏ, tốc độ message lớn | Overhead decoder/syscall/flush chiếm bao nhiêu? | Framing, batching phù hợp, pipeline tối giản |
| Payload lớn và direct memory tăng | Giữ `ByteBuf` bao lâu, release đúng không? | Allocator, copy/retain, byte budget, leak checks |
| Client đọc chậm, outbound ùn lại | `isWritable()` có giảm, pending bytes tăng? | Write buffer watermarks và inbound pause |
| Burst 5x làm queue tăng mãi | Có admission limit/deadline không? | Global/per-channel WIP, reject policy |
| Nhiều TCP connect lỗi | Kernel, FD, backlog hay TLS? | `SO_BACKLOG`, connect timeout, socket limits |
| UDP nhiều drop | Kernel receive buffer, packet rate? | Packet sizing, receive budget, drop policy |

### 6.1. Số EventLoop không tương ứng số connection

`NioEventLoopGroup` multiplex nhiều `Channel` lên một số luồng event loop. Không tạo một thread per connection. Số luồng cần xét CPU quota/cgroup, blocking trong pipeline, network syscall load, crypto/codec cost và phân bố channel.

Một kế hoạch thử hợp lý có thể là 2, 4, 8 EventLoop trên **cùng máy và cùng workload**; đây là mức so sánh minh họa, không phải khuyến nghị mặc định. Chỉ tăng nếu số liệu cho thấy EventLoop đang là bottleneck và CPU còn headroom.

**Không gọi** `Thread.sleep()`, `Future.get()`, blocking DB/RPC hoặc `sync()` trong handler chạy trên EventLoop. Đẩy việc chậm sang worker bounded hoặc API I/O bất đồng bộ. Tránh `CallerRunsPolicy` nếu nó có thể khiến task blocking chạy ngay trên EventLoop lúc worker pool đầy.

### 6.2. `ByteBuf`, codec và batching

- `LineBasedFrameDecoder(maxLength)` hoặc `LengthFieldBasedFrameDecoder(maxFrameLength, ...)` phải có giới hạn; không bỏ validation để lấy throughput cao.
- Tải nhiều frame nhỏ khác rất nhiều với tải ít frame lớn: frame nhỏ nhạy callback/flush overhead; frame lớn nhạy copy, direct-memory retention và bandwidth.
- Copy dữ liệu sang DTO nhỏ đôi khi an toàn/dễ kiểm soát hơn giữ `ByteBuf` qua queue. `retainedDuplicate()` tránh copy nhưng phải có owner release rõ ràng ở success/reject/cancel.
- `writeAndFlush()` cho từng thông điệp có thể tốn nhiều flush; batching hợp lý giúp throughput nhưng tăng chờ và cần tôn trọng deadline.
- TLS/mTLS làm thay đổi CPU, handshake latency, buffering và memory; **không dùng benchmark plaintext để suy hiệu năng TLS production**.

### 6.3. `autoRead` và `isWritable` không thay thế admission control

`Channel.isWritable()` phản ánh tình trạng outbound write buffer và writability flags; không cho biết database có thể nhận thêm request. `channel.config().setAutoRead(false)` giảm số lượt đọc tiếp theo, nhưng không hủy frame đã decode hoặc task đã vào queue. Cần kết hợp:

```text
Global WIP <= global admission limit
Per-Channel WIP <= per-Channel hard limit
Business queued <= bounded queue capacity
Business running <= worker/downstream concurrency cap
Outbound pending bytes <= backpressure policy
Frame length <= protocol maximum
Each request <= deadline / resource budget
```

Khi vượt hạn mức, định nghĩa trả lỗi, tạm dừng hoặc đóng kết nối theo giao thức. Không tạo hàng đợi vô hạn để “tránh lỗi”, vì như thế thường đổi failure nhanh thành timeout chậm và memory pressure.

### 6.4. Những tham số transport thường bị hiểu sai

| Tùy chọn | Tác dụng chính | Không được suy rằng |
| --- | --- | --- |
| `SO_BACKLOG` | Gợi ý backlog listen TCP, còn phụ thuộc OS | Tăng backlog sẽ tăng business throughput |
| `TCP_NODELAY` | Tác động lên Nagle's algorithm | Bật luôn tốt hơn trong mọi workload |
| `SO_KEEPALIVE` | TCP keepalive kernel | Có sẵn heartbeat ứng dụng hoặc request timeout |
| `SO_RCVBUF`/`SO_SNDBUF` | Socket buffers, chịu ảnh hưởng OS | Giá trị lớn luôn giảm tail latency |
| `CONNECT_TIMEOUT_MILLIS` | Timeout kết nối TCP | Đã giới hạn TLS handshake và app auth |
| `WRITE_BUFFER_WATER_MARK` | Low/high threshold trạng thái outbound writability | Giới hạn business queue hoặc tổng memory toàn tiến trình |

Đối với TLS phải có timeout riêng cho handshake, kiểm tra certificate chain/hostname theo chính sách; không dùng trust-all chỉ để “lấy benchmark đẹp”.

## 7. Biến mô hình thành kịch bản benchmark tái lập

Ví dụ **load contract** bằng YAML để minh họa cách đặc tả, không phải một file cần tạo thêm:

```yaml
scenario: netty-scenario-v1
environment:
  jdk: "17"
  netty_family: "4.1.x"
  transport: "TCP + TLS"
  machine_spec: "record CPU quota, memory, NIC, OS"
connections:
  concurrent_target: 10000
  new_per_second: 100
  mostly_idle_percentage: 70
traffic:
  arrival_model: open_loop
  offered_rps_steps: [1000, 2000, 3000, 4000]
  burst_multiplier: 5
  burst_duration_seconds: 10
  mix:
    read: 70
    write: 25
    heartbeat: 5
  payload_distribution:
    "256B": 70
    "4KiB": 25
    "64KiB": 5
timing:
  warmup_seconds: 120
  measure_seconds: 600
  recovery_seconds: 120
slo_example:
  completed_success_ratio_min: 0.999
  e2e_p99_ms_max: 200
  recovery_after_burst_seconds_max: 30
measure:
  - scheduled_attempted_admitted_completed_timeout
  - client_latency_p50_p95_p99
  - eventloop_lag_and_cpu
  - worker_queue_wait_and_downstream_latency
  - heap_direct_memory_and_gc
  - outbound_writability_and_pending_bytes
  - active_connections_and_tls_handshakes
```

Con số trong ví dụ chỉ dành cho bài học; cần điền từ yêu cầu thực tế. Phải lưu phiên bản Netty/JDK chính xác, TLS cipher/provider, JVM flags, hardware, số server instances, dataset/cache state và địa hình mạng.

### 7.1. Bộ kịch bản ít nhất cần có

| Kịch bản | Cách chạy | Đo điều gì |
| --- | --- | --- |
| Baseline | Tải thấp, ổn định | Chi phí handler không nghẽn |
| Step load | Tăng offered RPS theo từng bước đủ dài | Điểm saturation và p99 |
| Soak | Peak dự kiến trong nhiều giờ | Leak, GC, FD/direct memory |
| Burst | Tải 5× trong 10 giây | Queue/reject và time-to-recover |
| Connection churn | Mở/đóng TCP + TLS nhiều | Accept, handshake CPU, cleanup |
| Slow reader | Client gửi nhanh nhưng đọc response chậm | `isWritable()`, pending bytes |
| Slow downstream | Giả lập DB/RPC chậm | Queue wait, admission, timeouts |
| Malformed input | Oversized/invalid frames | Decoder limits và resource safety |
| Failure/reconnect | Restart upstream/cắt network | Retry storm, idempotency, phục hồi |

### 7.2. Vòng lặp benchmark có ý nghĩa

1. **Chuẩn hóa máy và dataset:** cố định topology, CPU quota, memory, JVM version, GC, TLS settings và trạng thái cache cần kiểm soát.
2. **Warmup:** để JIT và connection pools ổn định; có bài cold-start riêng nếu cần.
3. **Phát tải đúng lịch:** phân biệt scheduled vs actual sends, không để generator nghẽn mà không báo.
4. **Đo hai phía:** client end-to-end latency, server metrics và downstream metrics có cùng cửa sổ thời gian.
5. **Giữ nguyên biến nền:** cùng kịch bản/máy/dataset khi thay tham số; lặp lại nhiều lần để kiểm tra nhiễu.
6. **Kiểm chứng overload:** không chỉ đo điểm throughput đẹp nhất; xem memory, reject rate, backlog và recovery khi burst kết thúc.
7. **Ghi kết quả lẫn lỗi:** báo percentile, sample count, timeout, failed, rejected, offered/admitted/completed, resource peaks.
8. **Đặt điều kiện rollback:** nếu throughput cải thiện nhưng lỗi hoặc p99 vượt SLO, thay đổi có thể không chấp nhận.

**Tín hiệu cần giữ riêng:** write future của Netty thành công không chứng minh client đọc xong response; chỉ client mới đo được latency end-to-end theo hợp đồng dịch vụ.
## 8. Ví dụ Java Netty: đặt điểm đo tối thiểu trước khi tuning

Mẫu dưới dùng **Netty 4.1.x, JDK 17**, TCP line protocol để minh họa cách ghi nhận các bộ đếm ở những ranh giới có nghĩa. Ví dụ **không chạy TLS hay nghiệp vụ thực**, do đó không được dùng throughput của nó để tuyên bố năng lực của một service production dùng TLS, database hoặc payload lớn.

### 8.1. TCP line server có giới hạn frame và metrics

```java
// MeasuredLineServer.java -- Netty 4.1.x / JDK 17
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;

public final class MeasuredLineServer {
    // Các counter dùng chung giữa nhiều EventLoop.
    private static final LongAdder OPEN_CONNECTIONS = new LongAdder();
    private static final LongAdder RECEIVED_FRAMES = new LongAdder();
    private static final LongAdder WRITE_OK = new LongAdder();
    private static final LongAdder WRITE_FAILED = new LongAdder();
    private static final LongAdder OVERLOADED = new LongAdder();

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup io = new NioEventLoopGroup();

        // Reporter không chạy trên Netty EventLoop.
        ScheduledExecutorService reporter =
                Executors.newSingleThreadScheduledExecutor();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, io)
                    .channel(NioServerSocketChannel.class)
                    .childOption(
                            ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(
                                    32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                    .addLast("frame",
                                            new LineBasedFrameDecoder(4096))
                                    .addLast("decode",
                                            new StringDecoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("encode",
                                            new StringEncoder(
                                                    StandardCharsets.UTF_8))
                                    .addLast("handler",
                                            new MeasuredHandler());
                        }
                    });

            Channel server = bootstrap.bind(9001).sync().channel();
            System.out.println("Measured TCP line server on :9001");

            reporter.scheduleAtFixedRate(() -> {
                System.out.printf(
                        "connections=%d received=%d ok=%d "
                        + "failed=%d overloaded=%d%n",
                        OPEN_CONNECTIONS.sum(),
                        RECEIVED_FRAMES.sum(),
                        WRITE_OK.sum(),
                        WRITE_FAILED.sum(),
                        OVERLOADED.sum());
            }, 5, 5, TimeUnit.SECONDS);

            // Chờ ngoài EventLoop; server chạy tới khi listener đóng.
            server.closeFuture().sync();
        } finally {
            reporter.shutdownNow();
            boss.shutdownGracefully().syncUninterruptibly();
            io.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class MeasuredHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        public void channelActive(ChannelHandlerContext ctx)
                throws Exception {
            OPEN_CONNECTIONS.increment();
            super.channelActive(ctx);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            OPEN_CONNECTIONS.decrement();
            super.channelInactive(ctx);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            RECEIVED_FRAMES.increment();

            // Đây chỉ là tín hiệu outbound Netty, không phải
            // bằng chứng business worker/DB còn capacity.
            if (!ctx.channel().isWritable()) {
                OVERLOADED.increment();
                ctx.close(); // Demo: không tích lũy response thêm.
                return;
            }

            // Giả lập response cố định, không blocking EventLoop.
            ctx.writeAndFlush("OK\n")
                    .addListener((ChannelFutureListener) future -> {
                        if (future.isSuccess()) {
                            WRITE_OK.increment();
                        } else {
                            WRITE_FAILED.increment();
                            ctx.close();
                        }
                    });
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            WRITE_FAILED.increment();
            ctx.close();
        }
    }
}
```

Trong ví dụ:

- `RECEIVED_FRAMES` đếm **frame đã qua decoder**, không đếm byte TCP hay request nghiệp vụ hoàn chỉnh theo contract thực.
- `WRITE_OK` đếm thành công của write future Netty, không đếm số response client đã nhận/đọc.
- `OPEN_CONNECTIONS` đếm socket active theo handler, không phải số request in-flight.
- `OVERLOADED` chỉ đo một tình huống outbound không writable. Nó không đo worker queue, database pool hay overall admission.
- `LongAdder.sum()` là snapshot trong môi trường đa luồng, thích hợp quan sát; **không dùng** làm cơ chế admission nguyên tử.
- `LineBasedFrameDecoder(4096)` chặn frame quá giới hạn. Không bỏ max frame length để benchmark throughput.
- Không có phép đo p95/p99. Muốn làm benchmark thật phải thêm histogram và client-observed latency, không đo bằng cách in log từng request trên EventLoop.

Việc server trả một `OK` cực ngắn giúp cô lập chi phí I/O và một phần codec, nhưng để đo ứng dụng thật phải thay thế workload bằng request/response mix, business service time, TLS và các tình huống failure tương ứng. Khi muốn đánh giá khả năng chịu tải thực, cần benchmark với **client workload generator độc lập**, không tự suy từ tốc độ bộ đếm của echo server.

### 8.2. Một bản ghi kết quả benchmark có ý nghĩa

```text
Scenario:          netty-scenario-v1
Scheduled load:    3000 requests/s
Actual send rate:  (phải đo)
Server admitted:   (phải đo)
Client completed:  (phải đo)
Client timeout:    (phải đo)
Rejected:          (phải đo)
Client E2E p50:    (phải đo)
Client E2E p95:    (phải đo)
Client E2E p99:    (phải đo)
EventLoop lag p99: (phải đo)
Worker queue p99:  (phải đo)
Heap/direct peak:  (phải đo)
TLS handshake p99: (phải đo)
Time-to-recover:   (phải đo)
```

Các dấu “phải đo” là chỗ trống có chủ đích, **không phải số liệu thực tế**. Báo cáo phải chứa số lượng sample, khoảng thời gian đo và latency của request lỗi/timeout được xử lý trong thống kê thế nào.

## 9. Đọc số liệu để xác định bottleneck

### 9.1. Các nhóm metrics cần thu

| Nhóm | Metric | Dấu hiệu cần chú ý |
| --- | --- | --- |
| Transport | active connections, connect rate/failures, packet/byte rate | Connect surge, chạm FD/kernel limits |
| EventLoop | thread CPU, event-loop lag, handler execution time | Loop bị blocking/hot spot |
| Decoder | frame size, reject size, decode errors, allocations | Input xấu hoặc payload lớn |
| Memory | heap, direct memory, RSS, GC pauses, leak reports | Giữ `ByteBuf` quá lâu, cấp phát nhiều |
| Business | active workers, queue depth, queue wait, completion rate | Worker saturation hoặc WIP bão hòa |
| Downstream | DB/RPC latency, pool wait, timeout/retry | Bottleneck nằm ngoài Netty |
| Outbound | `isWritable()` transitions, pending write bytes | Client đọc chậm hoặc network nghẽn |
| TLS | handshake rate/time/failures, cipher/provider | CPU/latency tăng theo connection churn |
| Client | scheduled/attempted/completed, p50/p95/p99, timeout | End-to-end SLO có đạt không |
| Stability | time-to-recovery, reconnects, reject/drop rates | Phục hồi sau peak và failure |

Lưu ý chi phí metrics: histogram, tracing hoặc logging chi tiết có thể ảnh hưởng kết quả khi số message rất lớn. Kiểm soát label cardinality; không gắn request ID/Channel ID duy nhất vào mọi series. Có thể lấy mẫu trace để phân tích thay vì log toàn bộ payload.

### 9.2. Đọc một số dấu hiệu đối nghịch

- **CPU EventLoop thấp nhưng p99 cao:** có thể DB, lock, network hoặc client chậm. Đừng tăng số EventLoop trước khi thấy bằng chứng.
- **Throughput đứng lại, queue chờ tăng:** service rate đã gần trần. Tăng queue length chủ yếu làm tail latency tệ hơn; cần giảm tải, tăng năng lực phần nghẽn hoặc từ chối.
- **Direct memory tăng dù heap ổn:** kiểm tra `ByteBuf.retain()/release()`, queued payloads, TLS buffering và số Channel; không chỉ xem heap chart.
- **Server write/s cao nhưng client success thấp:** nhiều write không được peer nhận, client timeout hoặc lỗi format/framing; phải đo phía client và trace request IDs.
- **p99 trông rất thấp trong lúc nhiều request timeout:** báo cáo có thể loại request lỗi khỏi tập latency hoặc mắc coordinated omission. Đối chiếu với offered load và toàn bộ số lượng request.
- **Tăng số EventLoop nhưng CPU không giảm:** phần bottleneck có thể nằm tại tài nguyên dùng chung, GC, TLS provider hoặc downstream.
- **Hệ thống không sụp nhưng phục hồi rất chậm sau burst:** có thể do backlog quá lớn. Đặt giới hạn WIP/queue wait budget và chính sách fail fast.

### 9.3. Thử một thay đổi và dự kiến kết quả

Thay vì “tăng buffer vì latency cao”, hãy lập một thí nghiệm có thể bác bỏ:

> Ở open-loop 3.000 RPS, queue wait p99 lớn trong khi EventLoop lag thấp và worker pool đầy. Giả thuyết là throughput bị giới hạn bởi downstream. Nếu thêm concurrency downstream đã được kiểm chứng an toàn và giới hạn queue theo deadline, completion rate sẽ tăng hoặc thời gian chờ giảm mà không làm DB bão hòa.

Sau khi thay đổi, chạy lại **cùng** workload, so sánh client p99, success rate, queue wait, CPU, memory và downstream health. Nếu throughput tăng nhưng lỗi hoặc tail latency vượt SLO, phải đánh giá lại thay đổi. Không sửa đồng thời worker count, queue capacity, EventLoop count và TCP buffers rồi gán lợi ích cho một yếu tố.

## 10. Các sai lầm phổ biến

| Cách làm sai | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chọn thread count theo số Channel | Quá nhiều threads, context switching | Đo event-loop CPU/lag trên workload thật |
| Benchmark chỉ một frame 16 B | Che giấu payload/allocator/TLS cost | Dùng phân phối frame và response thật |
| Chỉ đo request thành công | Giấu timeout/reject và tail | Báo offered/admitted/completed/failed |
| Dùng closed-loop cho nguồn phát theo lịch | Tự giảm tải khi server chậm | Dùng open-loop và phát hiện coordinated omission |
| Dùng queue gần như vô hạn | Heap/direct memory và latency tăng | Bounded queue, deadline, admission |
| Tăng `SO_BACKLOG` để chữa database chậm | Sai lớp bottleneck | Đo accept path và downstream tách biệt |
| Tăng `WRITE_BUFFER_WATER_MARK` để chữa client chậm | Giữ nhiều bytes outbound hơn | Giới hạn writes, backpressure |
| `isWritable()==true` được coi như DB còn capacity | Không kiểm soát business queue | Downstream quota và WIP limit |
| Tắt TLS trong benchmark production | Bỏ qua CPU/handshake/latency thật | Test TLS/mTLS đúng chính sách |
| Dùng TLS trust-all cho nhanh | Làm sai thuộc tính bảo mật | Giữ certificate validation |
| Chọn max throughput ngay trước OOM | Không có headroom, không phục hồi tốt | Chọn vùng healthy theo SLO |
| Đổi nhiều tham số trong một lần | Không biết thay đổi nào gây hiệu ứng | Giữ điều kiện cố định, mỗi lần một giả thuyết |
| Không đo load generator | RPS thực tế thấp hơn target | Quan sát CPU/GC/client scheduling delay |
| Nhầm server write success là business success | Sai end-to-end kết quả | Client ACK/transaction-aware instrumentation |

### Checklist trước khi chốt cấu hình

- [ ] Workload mix, connection churn, payload distribution và burst đã được ghi thành contract.
- [ ] Có SLO cho throughput hoàn tất, p95/p99, tỷ lệ lỗi, resource cap và time-to-recovery.
- [ ] Chọn rõ open-loop/closed-loop; mọi số liệu đều có offered/attempted/completed.
- [ ] Có phép đo từ client và server, không bỏ timeout trong báo cáo.
- [ ] Frame/body limits, TLS authentication, ByteBuf ownership và backpressure vẫn được giữ.
- [ ] Có bài soak, slow-reader, overload và reconnect ngoài steady state.
- [ ] Load generator không chạm bottleneck hoặc mọi giới hạn generator đã được báo.
- [ ] Mỗi thay đổi cấu hình có giả thuyết, baseline, điều kiện rollback và kết quả lặp lại.

## 11. Bài tập áp dụng

### Bài 1 — Xây một workload model cho IoT

Service có 8.000 Channels, 80% heartbeat mỗi 30 giây, 20% gửi 5 telemetry frames/s. Frame 512 B, ACK 64 B. Hãy tính message/s và payload inbound/outbound trung bình theo giả định, rồi nêu điều gì cần bổ sung để ước lượng TLS, reconnect surge và peak.

### Bài 2 — Dùng Little's Law đúng chỗ

Hệ hoàn tất trung bình 2.000 request/s, response time trung bình 40 ms. Tính số request trung bình trong hệ thống. Vì sao số này **không** phải p99 concurrency và không nên dùng trực tiếp làm queue capacity?

### Bài 3 — Nhận diện coordinated omission

Benchmark đặt target 3.000 RPS nhưng trong lúc server chậm, máy phát tải chỉ gửi được 2.100 RPS và báo p99 = 20 ms cho request thành công. Hãy giải thích vì sao chưa thể kết luận hệ thống đạt 3.000 RPS với p99 đó, và chỉ ra cần báo thêm các số nào.

### Bài 4 — Tìm bottleneck trước khi tăng threads

Ở 3.000 RPS, EventLoop CPU 40%, DB p99 = 800 ms, worker queue tăng đều và request timeout tăng. Đề xuất ba phép đo/kiểm thử để xác định nguyên nhân. Liệu tăng NioEventLoopGroup có giúp không? Khi nào cần admission limit?

### Bài 5 — Kiểm tra slow reader và recovery

Client vẫn gửi request nhưng đọc response rất chậm. Thiết kế kịch bản đo `Channel.isWritable()`, outbound pending bytes, WIP, direct memory, p99 và overload error. Khi dừng burst, điều gì chứng minh hệ thống đã phục hồi? Vì sao tăng write buffer không tự sửa nghẽn?

### Bài 6 — Quyết định kỹ thuật có thể review

Chọn hai mức cấu hình khác nhau cho một giả thuyết Netty (ví dụ số EventLoop hoặc queue capacity). Viết một trang mô tả: workload cố định, SLO, cách phát tải, metrics, kiểm thử lặp lại, dữ liệu so sánh cần có và điều kiện không chấp nhận cấu hình mới.

### Câu hỏi tự kiểm tra

1. Vì sao 10.000 kết nối có thể tạo ra nhiều mức tải khác nhau?
2. Offered load, admitted load và completed throughput khác nhau thế nào?
3. Khi nào open-loop phù hợp hơn closed-loop?
4. Vì sao không thể lấy p99 latency thay cho thời gian trung bình trong Little's Law?
5. `WriteBufferWaterMark` và `SO_BACKLOG` giới hạn những tầng nào?
6. Khi nào nên tăng EventLoop và khi nào cần tối ưu downstream?
7. Benchmark không có TLS có áp dụng cho TLS/mTLS production không?
8. Vì sao time-to-recovery quan trọng khi hệ thống có backpressure?

**Điểm cốt lõi:** Mô hình tải là đầu vào của mọi quyết định tối ưu Netty. Hãy định lượng connection lifecycle, request arrival, message mix, kích thước payload, service time, TLS, burst và SLO trước; đo end-to-end từ client cùng tài nguyên server; xác định bottleneck rồi mới chỉnh `EventLoop`, worker pool, decoder, `ByteBuf` và buffer/watermarks. Cấu hình tốt là cấu hình **đạt mục tiêu dưới tải đại diện và phục hồi có kiểm soát**, không phải cấu hình có số thread hoặc buffer lớn nhất.



