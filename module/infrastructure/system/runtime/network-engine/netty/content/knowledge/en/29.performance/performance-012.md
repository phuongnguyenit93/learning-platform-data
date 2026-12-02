# Kiểm thử tải tăng dần, đột biến và kéo dài cho hệ thống Netty

> **Chương:** Hiệu năng  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Ngữ cảnh:** Đánh giá hiệu năng client/server bất đồng bộ bằng Netty, bao gồm TCP/UDP, TLS, Channel, EventLoop, pipeline handler, codec, ByteBuf, backpressure và executor nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt ramp/load test, spike test và soak test; chọn đúng mục tiêu cho từng loại.
2. Thiết kế workload với số kết nối, tốc độ đến, số request in-flight, kích thước payload và thời gian chạy có kiểm soát.
3. Phân biệt mô hình tải open và closed, hiểu vì sao mô hình closed có thể che giấu quá tải.
4. Tăng tải theo bậc để tìm điểm bão hòa, đo phản ứng với burst và phát hiện suy giảm tích lũy khi chạy lâu.
5. Đo throughput, p50/p95/p99 latency, lỗi, EventLoop lag, queue, ByteBuf direct memory, GC và khả năng phục hồi.
6. Phát hiện khi load generator trở thành nút thắt, tránh coordinated omission và kiểm tra dữ liệu đầu ra để không nhầm nhanh với bỏ request.
7. Xây dựng kịch bản phù hợp TCP, TLS, WebSocket hoặc UDP và đưa ra tiêu chí pass/fail dựa trên SLO.
8. Lập báo cáo có thể tái lập, xác định capacity limit và headroom trước khi triển khai.

## 2. Ba loại kiểm thử trả lời ba câu hỏi khác nhau

Không có một bài test duy nhất chứng minh hệ thống đủ hiệu năng. Ba kiểu tải chính bổ sung cho nhau:

| Loại kiểm thử | Cách tạo tải | Câu hỏi chính | Kết quả cần tìm |
| --- | --- | --- | --- |
| **Ramp / load tăng dần** | Tăng kết nối hoặc request rate theo bậc/độ dốc | Hệ thống chịu được bao nhiêu tải trước khi SLO suy giảm? | Capacity, saturation knee, headroom |
| **Spike / burst** | Tăng tải rất nhanh từ mức thấp lên đỉnh cao, giữ ngắn rồi giảm | Hệ thống phản ứng thế nào với đột biến? | Khả năng hấp thụ burst, queue peak, thời gian hồi phục |
| **Soak / tải kéo dài** | Giữ tải ổn định trong thời gian dài | Có lỗi hoặc suy giảm tích lũy sau nhiều giờ không? | Memory leak, resource leak, latency drift, connection churn |

```mermaid
flowchart LR
    A[Baseline] --> B[Ramp: tăng theo bậc]
    B --> C[Spike: tăng đột ngột]
    C --> D[Recovery: hạ về nền]
    D --> E[Soak: giữ tải lâu]
    E --> F[Cooldown và đối soát]
```

Một bài **stress test** có thể tiếp tục tăng tải vượt năng lực dự kiến để quan sát cách hệ thống thất bại và giới hạn bảo vệ. Nó khác load test dùng để xác nhận SLO trong vùng tải được hỗ trợ. Trong kế hoạch thực tế, ghi rõ đang chạy loại nào để tránh lấy kết quả “đã quá tải” làm capacity vận hành.

### 2.1. Ramp test: tìm vùng năng lực

Ramp test tăng tải có kiểm soát. Có thể tăng:

- Số Channel kết nối đồng thời.
- Tốc độ request đến (requests/s hoặc messages/s).
- Số request đang in-flight trên mỗi Channel.
- Kích thước payload hoặc tỷ lệ message lớn.
- Tỷ lệ kết nối TLS, WebSocket hay client phải reconnect.

Một ramp tốt không tăng tất cả biến cùng lúc. Nếu đồng thời tăng số connection, payload và request rate, sẽ khó biết biến nào làm hệ thống bão hòa.

### 2.2. Spike test: thử khả năng chịu burst

Ví dụ tải nền 1.000 request/s tăng lên 8.000 request/s trong 10 giây, rồi trở lại 1.000 request/s. Cần quan sát:

- Request nào được xử lý, request nào bị từ chối hoặc timeout.
- Queue có tăng trong giới hạn dự kiến không.
- Channel.isWritable() và thời gian unwritable có tăng không.
- CPU, EventLoop lag, GC và direct memory phản ứng ra sao.
- Sau khi spike kết thúc, backlog giảm về baseline trong bao lâu.

Một spike test tốt đo cả **quá trình hồi phục**, không chỉ peak throughput trong 10 giây.

### 2.3. Soak test: phát hiện vấn đề chỉ xuất hiện theo thời gian

Một hệ thống có thể chạy tốt 10 phút nhưng hỏng sau 6 giờ vì:

- ByteBuf hoặc object được retain nhưng không release.
- Channel, timer, scheduled task hoặc listener không được dọn.
- Queue nhỏ tăng chậm do tốc độ vào nhỉnh hơn tốc độ ra.
- Thread, file descriptor, socket hoặc connection pool bị rò.
- Cache không giới hạn hoặc metric label tạo cardinality tăng.
- TLS session, reconnect, retry hoặc log buffer tích lũy.
- Latency tăng dần vì GC, fragmentation, lock contention hoặc downstream degradation.

Soak test phải đủ lâu để quan sát chu kỳ GC, reconnect, rotation, cache expiry và những công việc định kỳ của ứng dụng. Một bài chạy dài nhưng workload quá thấp hoặc không đại diện vẫn có thể bỏ lỡ vấn đề.

## 3. Xác định workload trước khi chạy

Trước khi mở load generator, viết rõ mô hình tải và đơn vị đo.

| Thành phần | Ví dụ | Cần làm rõ |
| --- | --- | --- |
| Kết nối đồng thời | 20.000 TCP clients | Số Channel active hay số user logic? |
| Tốc độ đến | 5.000 request/s | Open arrival rate hay tốc độ phản hồi của VU? |
| In-flight | Tối đa 4 request/Channel | Có pipelining hoặc multiplexing không? |
| Payload | 128 B, 4 KiB, 64 KiB | Kích thước trung bình và phân phối |
| Response | Echo, JSON, binary, streaming | Có phụ thuộc DB hoặc service khác không? |
| Protocol | TCP line, TLS, WebSocket, UDP | Handshake, framing, control frames |
| Thời lượng | Ramp 20 phút, spike 10 giây, soak 4 giờ | Có warm-up, cooldown và recovery không? |
| Phân phối client | 80% message nhỏ, 20% message lớn | Có phản ánh production không? |
| Think time | 0–500 ms hoặc không có | Client chờ response trước request kế tiếp? |
| Kết quả mong đợi | SLO p99 dưới 150 ms | Tính trên response nào và cửa sổ nào? |

### 3.1. Dùng workload thực tế, không chỉ một payload cố định

Một benchmark chỉ gửi chuỗi hello 16 byte thường không đại diện cho hệ thống thật. Hãy lấy phân phối đã được ẩn danh hoặc mô phỏng có kiểm soát:

- Payload nhỏ, vừa, lớn và tỷ lệ tương ứng.
- Request hợp lệ, lỗi validation và một tỷ lệ nhỏ response lỗi dự kiến.
- Kết nối mới, kết nối giữ lâu, reconnect và client ngắt đột ngột.
- TLS handshake và traffic sau handshake.
- WebSocket Ping/Pong, fragment hoặc message lớn nếu sản phẩm dùng WebSocket.
- UDP datagram với kích thước hợp lý và tỷ lệ mất gói giả lập nếu cần.

Không dùng dữ liệu production nhạy cảm trong môi trường test. Dữ liệu sinh cần có độ dài, cấu trúc, entropy và chi phí parse gần với traffic thật.

### 3.2. Tách connection load khỏi request load

Hai hệ thống có thể cùng 10.000 Channel nhưng tải hoàn toàn khác nhau:

- 10.000 Channel idle, mỗi 30 giây gửi heartbeat.
- 10.000 Channel liên tục gửi 20 request/s mỗi Channel.

Kết nối đồng thời kiểm tra tài nguyên theo connection: descriptor, memory per Channel, pipeline, TLS state. Request rate kiểm tra năng lực xử lý: decoder, EventLoop, worker, database, outbound. Hãy đo và tăng hai trục này có chủ đích.

## 4. Open workload và closed workload

Hai mô hình tạo tải thường dùng có đặc điểm khác nhau.

### 4.1. Closed model: số virtual user cố định

Trong mô hình closed, mỗi virtual user gửi request, đợi response rồi mới gửi request tiếp theo (có thể thêm think time). Khi server chậm, mỗi user tự giảm tốc độ tạo request.

```text
1000 virtual users
Mỗi user:
    gửi request
    chờ response
    đợi 100 ms
    gửi request kế tiếp
```

Ưu điểm: dễ mô phỏng số người dùng đồng thời và hành vi request-response. Nhược điểm: khi server bắt đầu chậm, tốc độ đến giảm theo; test có thể **không duy trì áp lực đến** như hệ thống production có nguồn sự kiện độc lập.

### 4.2. Open model: tốc độ đến được định trước

Trong mô hình open, generator lên lịch request theo tốc độ đến mong muốn, không phụ thuộc request trước đã hoàn tất hay chưa.

Ví dụ 2.000 request/s vẫn được phát theo lịch ngay cả khi response latency tăng. Điều này giúp phát hiện queue tăng, overload và tail latency khi nguồn tải không tự giảm tốc.

Nhưng generator phải có giới hạn in-flight và chính sách overload của riêng nó. Nếu generator không phát được 2.000 request/s nhưng dashboard vẫn ghi “target 2.000”, kết quả không hợp lệ. Cần báo cả **target arrival rate** và **achieved arrival rate**.

### 4.3. Chọn mô hình theo câu hỏi

| Câu hỏi | Mô hình phù hợp |
| --- | --- |
| 5.000 người dùng giữ kết nối, thao tác theo nhịp thực tế | Closed hoặc mô hình user/session |
| Event stream gửi 3.000 event/s độc lập với phản hồi | Open |
| Đo giới hạn request/s trước khi queue tăng | Open ramp |
| Đo trải nghiệm một user gửi request rồi chờ response | Closed |
| Đánh giá overload khi downstream chậm | Open, có arrival rate đo được |
| Kiểm tra connection churn | Mô hình tạo/đóng connection có tốc độ xác định |

Không có mô hình nào luôn tốt hơn. Một hệ thống thường cần cả test session/connection (closed) và test arrival rate (open).

## 5. Thiết kế ramp test theo bậc

Thay vì tăng tải liên tục không có khoảng quan sát, có thể dùng staircase:

| Giai đoạn | Connection mục tiêu | Request rate mục tiêu | Thời gian giữ |
| --- | ---: | ---: | ---: |
| Baseline | 1.000 | 500/s | 5 phút |
| Step 1 | 2.000 | 1.000/s | 5 phút |
| Step 2 | 4.000 | 2.000/s | 5 phút |
| Step 3 | 6.000 | 3.000/s | 5 phút |
| Step 4 | 8.000 | 4.000/s | 5 phút |
| Step 5 | 10.000 | 5.000/s | 5 phút |
| Cooldown | Giảm dần | Giảm dần | 5 phút |

Các số trên chỉ minh họa cách lập kế hoạch; phải thay bằng quy mô workload của dịch vụ.

Tại mỗi step:

1. Chờ warm-up đủ để kết nối, JIT, TLS và cache ổn định.
2. Ghi target rate, achieved rate và số Channel active.
3. Đo p50/p95/p99, throughput, errors, timeout, queue và memory.
4. Kiểm tra SLO có giữ được trong toàn bộ khoảng giữ hay chỉ một phần.
5. Nếu SLO vượt ngưỡng hoặc tài nguyên chạm giới hạn bảo vệ, dừng tăng và ghi rõ điểm bão hòa.
6. Giảm tải, quan sát backlog có trở về mức bình thường không.

### 5.1. Tìm saturation knee

```text
Tải tăng:
    throughput tăng gần tuyến tính
        ↓
    throughput bắt đầu phẳng
        ↓
    latency p95/p99 tăng nhanh
        ↓
    queue / rejection / timeout tăng
        ↓
    hệ thống bão hòa
```

Điểm throughput bắt đầu phẳng trong khi latency tăng là dấu hiệu quan trọng. Không nhất thiết chờ tới khi CPU đạt 100%: bottleneck có thể là database pool, lock, NIC, EventLoop, direct memory hoặc giới hạn connection.

**Capacity vận hành** nên nằm dưới saturation knee với headroom cho burst, deploy, node mất và biến động workload. Không lấy điểm “vừa đủ chưa lỗi” làm target production.

### 5.2. Giữ từng biến độc lập

Có thể làm các lượt test riêng:

- Giữ connection cố định, tăng request rate.
- Giữ request rate trên mỗi client cố định, tăng connection.
- Giữ byte/s gần cố định, thay đổi kích thước message.
- Giữ message/s cố định, thay đổi payload size.
- Giữ tải ứng dụng cố định, bật TLS hoặc tăng tỷ lệ TLS handshake.
- Giữ workload cố định, thay đổi số EventLoop/worker để tìm điểm phù hợp.

Mỗi lần thay một nhóm biến sẽ giúp diễn giải kết quả dễ hơn.

## 6. Thiết kế spike test

Một spike profile cần có ít nhất bốn pha:

```text
          ┌─────────────── Peak ───────────────┐
Rate      /                                    \
   ↑     /                                      \
   |____/                                        \____
   +--------------------------------------------------> time
       baseline    ramp-up      hold      ramp-down  recovery
```

Ví dụ:

| Pha | Tải | Thời lượng | Quan sát |
| --- | ---: | ---: | --- |
| Baseline | 1.000/s | 5 phút | Xác nhận nền ổn định |
| Spike up | 8.000/s | 1–2 giây | Khả năng chịu tăng đột ngột |
| Peak hold | 8.000/s | 10 giây | Queue, rejection, p99, memory |
| Spike down | 1.000/s | 1–2 giây | Giảm tải có được phản ánh đúng |
| Recovery | 1.000/s | 5–10 phút | Backlog, latency, error trở lại nền |

### 6.1. Những điều phải quan sát

- Queue có tăng đến đúng hard limit không?
- Backpressure có truyền về producer hay chỉ dời backlog sang executor khác?
- Channel có chuyển unwritable rồi trở lại writable không?
- Số request bị reject có đúng với policy không?
- Sau spike, EventLoop lag và worker queue có giảm không?
- Heap/direct memory có trở về baseline hợp lý sau GC và cleanup không?
- Client có tạo retry storm sau timeout không?
- Server có đóng hàng loạt kết nối hợp lệ không?

Một hệ thống khỏe có thể **từ chối một phần tải** trong spike nhưng phải làm việc đó có kiểm soát, giữ các request được chấp nhận đúng semantics và phục hồi nhanh.

### 6.2. Test nhiều kiểu spike

- **Short spike:** vài giây, kiểm tra buffer và backpressure.
- **Long spike:** vài phút, kiểm tra giới hạn tài nguyên và khả năng drain.
- **Repeated spike:** lặp lại nhiều chu kỳ, kiểm tra tích lũy và cooldown.
- **Connection spike:** tạo nhiều TCP/TLS connection trong thời gian ngắn.
- **Reconnect spike:** mô phỏng server restart làm nhiều client đồng loạt reconnect; xác minh exponential backoff và jitter phân tán tải.

## 7. Thiết kế soak test

Soak test giữ workload đại diện trong một khoảng thời gian đủ dài. Ví dụ:

| Pha | Thời gian | Mục đích |
| --- | --- | --- |
| Warm-up | 15 phút | JIT, TLS, cache và pool ổn định |
| Steady load | 4 giờ | Quan sát memory/latency/queue drift |
| Periodic burst | Mỗi 30 phút | Mô phỏng đỉnh tải định kỳ |
| Recovery interval | 2 phút sau burst | Kiểm tra backlog drain |
| Cooldown | 15 phút | Đóng tải và kiểm tra cleanup |

Thời lượng phải dựa trên vòng đời thực tế. Nếu cache expire sau 24 giờ hoặc certificate rotation mỗi ngày, soak test 4 giờ không thể kiểm tra những sự kiện đó.

### 7.1. Tìm memory leak và resource leak

Không chỉ chụp heap lúc bắt đầu và kết thúc. Theo dõi xu hướng:

- Heap sau GC (nếu có thể quan sát bằng công cụ phù hợp).
- Direct memory và số lượng allocation/deallocation của ByteBuf allocator.
- RSS của process/container.
- Số Channel active, open file descriptors và socket.
- Thread count, scheduled task count, executor queue.
- Pending request, retry queue, timer và subscription.
- TLS session/cache, connection pool và metric series.
- GC frequency, pause duration và allocation rate.

Nếu memory tăng trong giai đoạn warm-up rồi ổn định, có thể là cache/pool được làm nóng. Nếu memory sau các chu kỳ GC tiếp tục tăng gần tuyến tính trong khi workload ổn định, cần điều tra object retention, reference count, cache và queue.

### 7.2. Tìm latency drift

Vẽ p50/p95/p99 theo từng khoảng 1 hoặc 5 phút. So sánh:

- Đầu soak sau warm-up.
- Sau 30 phút, 1 giờ, 2 giờ.
- Trước và sau periodic spike.
- Gần cuối soak.

Nếu p99 tăng dần nhưng throughput không đổi, có thể là queue wait, GC, downstream pool saturation, lock contention hoặc connection state tăng. Nếu latency ổn nhưng error rate tăng, có thể hệ thống đang fail fast/drop nhiều request; phải xem tỷ lệ thành công cùng achieved rate.

## 8. Thiết kế kịch bản phù hợp Netty

Netty là framework bất đồng bộ, do đó benchmark cần bao gồm cả kết nối, pipeline và resource lifecycle.

### 8.1. TCP

- Dùng framing thực tế; TCP là byte stream, không giữ ranh giới request.
- Đo connection setup riêng với steady-state message throughput.
- Kiểm tra cả long-lived connection và connection churn.
- Đo TCP_NODELAY, socket buffer, RTT và retransmission khi có quyền quan sát.
- Tạo peer đọc chậm để kiểm tra outbound watermark/backpressure.
- Tránh để load generator vô tình tái sử dụng cùng một Channel cho nhiều request không tương thích với protocol.

### 8.2. TLS

Tách các lượt đo:

1. TCP connect không TLS để xác định baseline transport.
2. TLS handshake rate và handshake latency.
3. TLS steady-state throughput với connection đã thiết lập.
4. Tỷ lệ reconnect/handshake đồng thời sau spike.
5. CPU, allocation, direct memory và certificate validation.

Không gộp chi phí TLS handshake vào throughput ổn định mà không ghi rõ tỷ lệ connection mới. Kiểm thử dùng certificate hợp lệ và hostname verification thực; không dùng trust-all để làm benchmark nhanh hơn.

### 8.3. WebSocket

- Đo số connection active và message/s.
- Tách text/binary, message size và fragmentation.
- Bao gồm Ping/Pong, Close handshake và reconnect nếu production có dùng.
- Đo fanout/broadcast riêng với message client→server.
- Có nhóm client đọc chậm để kiểm tra queue per-client và chính sách drop/close.
- Đếm logical message theo protocol; không coi mỗi continuation frame là một business message.

### 8.4. UDP

- Đo datagram/s, bytes/s, drop/loss và reorder.
- Sender UDP không tự giảm tốc theo TCP receive window; test cần quan sát loss và queue overflow.
- Tách send call success khỏi datagram được receiver xác nhận ở tầng ứng dụng.
- Thử nhiều payload size, burst và tốc độ vượt năng lực receiver.
- Nếu cần delivery guarantee, protocol phải có ACK/sequence/retry; đo chi phí đó riêng.

## 9. Load generator cũng phải được kiểm chứng

Một kết quả test chỉ đáng tin khi **generator có đủ năng lực tạo tải**.

Các dấu hiệu generator bị nghẽn:

- CPU của máy load generator chạm cao, event loop/client worker lag.
- Achieved request rate thấp hơn target dù server còn headroom.
- Socket ephemeral port, file descriptor hoặc NIC của generator chạm giới hạn.
- Generator tự tạo queue pending lớn và latency đo tăng ngay tại client.
- GC/heap/direct memory của generator tăng.
- Một máy generator đơn lẻ không đủ network bandwidth hoặc connection capacity.

### 9.1. Dùng nhiều generator khi cần

Có thể phân tải qua nhiều máy/instance, nhưng phải:

- Đồng bộ cấu hình và workload seed.
- Ghi nhận target/achieved rate theo từng generator.
- Tổng hợp histogram đúng cách; không lấy trung bình các percentile đã tính riêng để suy ra percentile toàn cụm.
- Tránh nhiều generator khởi động cùng giây nếu đang đo jitter/connection spike; trừ khi đó là mục tiêu.
- Kiểm tra network path của generator có tương đương client thật không.

### 9.2. Tránh coordinated omission

Nếu generator chỉ gửi request tiếp theo **sau khi** request trước trả lời, khi server chậm generator tự giảm tải. Các khoảng thời gian mà request đáng lẽ phải được gửi nhưng không được gửi sẽ không xuất hiện trong latency sample. Kết quả có thể đánh giá thấp tail latency trong quá tải.

Đối với workload open, schedule arrival độc lập với response; ghi nhận:

- Scheduled arrival time.
- Actual send time.
- Response receive time.
- Delay do generator không gửi kịp.
- Request bị bỏ qua/rejected tại generator.

Có thể dùng histogram/recorder hỗ trợ coordinated-omission correction khi phù hợp, nhưng phải hiểu correction giả định gì. Tốt nhất là generator duy trì lịch arrival, đo achieved rate và báo riêng generator lag.

## 10. Bộ chỉ số cần thu thập

| Nhóm | Chỉ số | Vì sao quan trọng |
| --- | --- | --- |
| Load | Target và achieved connections/s | Biết generator tạo đủ kết nối không |
| Load | Target và achieved requests/messages/s | Đo tải thực sự tới server |
| Throughput | Inbound/outbound bytes/s | Phát hiện payload lớn hoặc network saturation |
| Latency | p50/p95/p99/max theo request type | Đo trải nghiệm và tail latency |
| Correctness | Success, reject, timeout, protocol error | Phân biệt xử lý thành công với bỏ request |
| Netty | EventLoop task lag/duration | Phát hiện handler blocking hoặc quá tải I/O thread |
| Netty | Active/unwritable channels | Đánh giá connection và outbound pressure |
| Netty | Pending outbound bytes / app queue | Backlog có giới hạn hay không |
| Executor | Active threads, queue depth, rejection | Worker có bị bão hòa không |
| Memory | Heap, direct memory, RSS | Phát hiện leak/pressure ngoài heap |
| GC | Allocation rate, pause, frequency | Độ trễ do GC |
| OS | CPU, run queue, NIC, socket, FD | Giới hạn hệ thống |
| Dependency | DB pool, downstream latency, timeout | Bottleneck ngoài Netty |
| Recovery | Time to drain, time to baseline | Khả năng phục hồi sau burst |

Không chỉ lưu số trung bình. Dùng histogram và time series theo cửa sổ phù hợp, đồng thời giữ metric label có cardinality hữu hạn.

### 10.1. Các định nghĩa phải thống nhất

- **Request accepted:** server đã xác nhận nhận request theo policy.
- **Request completed:** nghiệp vụ hoàn tất theo hợp đồng.
- **Response write success:** Netty write promise hoàn tất.
- **Client observed response:** client đã decode response tương quan.
- **Failed request:** cần định nghĩa gồm timeout, reject, protocol error, business failure hay disconnect.

Không gộp các mốc này thành một success rate không rõ nghĩa.

## 11. Tiêu chí pass/fail dựa trên SLO và capacity

Ví dụ tiêu chí cho một dịch vụ request-response (số liệu minh họa, cần thay bằng SLO thực):

| Điều kiện | Tiêu chí mẫu |
| --- | --- |
| Ramp ở 4.000 request/s | p95 dưới 100 ms, p99 dưới 200 ms |
| Success rate ở tải mục tiêu | Ít nhất 99,9% |
| Rejection | Chỉ xuất hiện khi vượt giới hạn admission đã định nghĩa |
| Memory | Không tăng không giới hạn sau warm-up |
| EventLoop | Lag p99 dưới budget nội bộ |
| Spike 3× baseline trong 10 giây | Không crash; queue không vượt hard cap |
| Recovery sau spike | Backlog và latency trở về baseline trong 2 phút |
| Soak 4 giờ | Không có memory/FD/thread leak; p99 không drift ngoài SLO |
| Correctness | Không mất/nhân đôi logical operation ngoài semantics đã công bố |

Không lấy các con số mẫu này làm mặc định cho production. Tiêu chí cần có owner, cửa sổ đo, lượng mẫu tối thiểu, loại workload và điều kiện môi trường.

### 11.1. Dừng test an toàn

Định nghĩa điều kiện dừng trước khi chạy:

- Error rate vượt ngưỡng an toàn trong thời gian liên tục.
- Memory/FD/socket tiến gần hard limit.
- DB/downstream dùng chung với môi trường khác bị ảnh hưởng.
- Generator đạt saturation.
- Có dấu hiệu mất dữ liệu hoặc side effect không kiểm soát.
- Test vượt phạm vi được phê duyệt.

Load test cần chạy ở môi trường được kiểm soát hoặc có phê duyệt phù hợp; không tạo spike/stress tùy tiện trên production hoặc hệ thống bên thứ ba.

## 12. Ví dụ kế hoạch kiểm thử hoàn chỉnh

Giả sử một Netty gateway nhận message TCP/TLS, giải mã JSON, chuyển business task sang bounded executor rồi trả response.

### 12.1. Mục tiêu

- Xác định capacity request/s khi 5.000 Channel duy trì kết nối.
- Xác nhận p99 response latency dưới 250 ms ở tải mục tiêu.
- Kiểm tra spike 3× baseline không làm queue vượt hard cap.
- Kiểm tra soak 4 giờ không có direct memory, Channel hoặc task leak.
- Xác minh khi downstream chậm, backpressure/rejection hoạt động và gateway phục hồi.

### 12.2. Profile

| Bài test | Profile | Thời gian |
| --- | --- | --- |
| Baseline | 1.000 Channel, 500 request/s | 10 phút |
| Ramp | 1.000 → 5.000 Channel; 500 → 4.000 request/s theo bậc | 30 phút |
| Spike | 1.000 → 12.000 request/s trong 2 giây, giữ 15 giây, hạ về 1.000 | 5 phút gồm recovery |
| Soak | 5.000 Channel, 2.500 request/s, burst 3× mỗi 30 phút | 4 giờ |
| Slow downstream | Giữ tải 2.000 request/s, tăng business latency mô phỏng | 15 phút |
| Cooldown | Dừng tải, chờ pending về 0 và đóng client | 10 phút |

### 12.3. Báo cáo phải ghi

- Commit/build version, JDK, Netty version, OS/kernel và cấu hình JVM.
- CPU/RAM/NIC, container limits, số node và topology.
- TLS provider, cipher policy, certificate, protocol và codec.
- Payload distribution, connection model, open/closed arrival model.
- Target/achieved rate, active Channel, in-flight limit.
- p50/p95/p99, error/reject/timeout, throughput.
- EventLoop lag, worker queue, pending bytes, direct memory, heap, GC, FD.
- Thời điểm từng step, saturation knee, điều kiện dừng và thời gian recovery.
- Những sai khác giữa test và production cần được ghi nhận.

Không báo cáo duy nhất “server đạt 10.000 request/s”. Phải nêu latency, success/error rate, payload, số connection, thời lượng và resource consumption đi kèm.

## 13. Cách đọc một số kết quả thường gặp

| Kết quả | Khả năng cần điều tra |
| --- | --- |
| Throughput phẳng, p99 tăng nhanh, CPU cao | CPU-bound handler, encode/decode, TLS hoặc allocation |
| Throughput phẳng, p99 tăng, CPU thấp | DB/network wait, lock, pool saturation, EventLoop task queue |
| Active channels tăng nhưng request/s không tăng | Connection overhead, idle clients hoặc admission/worker bottleneck |
| Direct memory tăng đều trong soak | ByteBuf retain/release, outbound pending, allocator hoặc buffer queue |
| Heap ổn định, RSS tăng | Direct/native memory, TLS provider, allocator, socket buffers |
| EventLoop lag tăng khi business latency tăng | Blocking lọt vào EventLoop hoặc callback quá nặng |
| Spike xong latency không trở lại nền | Queue chưa drain, retry storm, leak, cache/connection pool bị ảnh hưởng |
| Client timeout tăng nhưng server completed vẫn cao | Response outbound chậm, network/client đọc chậm hoặc timeout budget sai |
| Achieved rate thấp hơn target, server còn rảnh | Load generator, client scheduler hoặc network generator bottleneck |
| Soak đầu tốt, cuối test p99 xấu | Memory/resource leak, GC, periodic task, downstream drift |

Đây là giả thuyết để điều tra, không phải chẩn đoán tự động. Dùng tracing, thread dump, heap/native memory profiling và network metrics khi cần xác định nguyên nhân.

## 14. Những lỗi thường gặp khi load test Netty

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chạy một benchmark vài giây | Không thấy JIT, GC, leak hoặc latency drift | Có warm-up, ramp và soak |
| Dùng closed model cho nguồn tải độc lập | Server chậm làm generator tự giảm tải | Dùng open model và đo achieved rate |
| Chỉ tăng request/s, không tăng connection | Bỏ qua chi phí per-Channel | Test hai trục riêng |
| Mọi payload cùng kích thước nhỏ | Kết quả không đại diện production | Dùng phân phối payload thực tế |
| Không tính TLS handshake | Đánh giá thấp chi phí connection churn | Đo handshake và steady state riêng |
| Chỉ đo throughput | Không thấy tail latency hoặc error | Thu p95/p99, success/reject/timeout |
| Coi write future là response delivery | Báo success sai | Đo client response hoặc ACK nghiệp vụ |
| Generator không đạt target nhưng vẫn báo target | Capacity kết quả sai | Báo target, achieved và generator lag |
| Coordinated omission | Latency khi overload bị đánh giá thấp | Open schedule, đo thời điểm dự kiến và thực gửi |
| Tất cả client reconnect cùng lúc | Test tạo herd không thực tế hoặc vô tình | Mô phỏng jitter nếu đó là hành vi production |
| Không xác minh correctness | Throughput cao do drop/duplicate | Kiểm tra sequence, count, checksum hoặc operation ID |
| Không theo dõi direct memory | OOM ngoài heap | Theo dõi native/direct memory và allocator |
| Không quan sát queue/backpressure | Không biết dữ liệu đang tích tụ ở đâu | Metric per-layer, hard cap và rejection |
| Không kiểm tra recovery | Bỏ lỡ trạng thái kẹt sau burst | Đo drain và time-to-baseline |
| Chỉ test một node | Không phát hiện load balancing/hot shard | Test topology và phân phối nhiều node |
| Thay nhiều cấu hình cùng lúc | Không biết thay đổi nào tạo khác biệt | Thay từng yếu tố, lưu config/version |

## 15. Quy trình thực hiện và báo cáo

1. **Chốt mục tiêu:** capacity, spike resilience, soak stability hay stress behavior.
2. **Định nghĩa workload:** connection, request rate, in-flight, payload, protocol, open/closed model.
3. **Định nghĩa SLO/pass-fail:** throughput, latency percentile, error rate, memory và recovery time.
4. **Kiểm tra generator:** đủ CPU, network, socket, connection và achieved rate.
5. **Warm-up/baseline:** xác nhận môi trường và metric hoạt động đúng.
6. **Chạy ramp:** tăng từng bậc, tìm saturation knee và headroom.
7. **Chạy spike:** quan sát peak, hard limit, rejection và recovery.
8. **Chạy soak:** giữ tải đủ lâu, theo dõi memory/latency/FD/thread drift.
9. **Đối soát correctness:** request accepted/completed, duplicate, missing, checksum/sequence và response correlation.
10. **Phân tích:** kết hợp application metrics, Netty, JVM, OS, network và dependency.
11. **Lặp lại có kiểm soát:** thay một biến, giữ nguyên workload và môi trường còn lại.
12. **Báo cáo:** lưu profile, version, raw metrics, biểu đồ, saturation point, giới hạn và rủi ro còn lại.

## 16. Câu hỏi tự kiểm tra

1. Ramp test, spike test và soak test trả lời ba câu hỏi khác nhau nào?
2. Vì sao một test closed model có thể không duy trì áp lực khi server bắt đầu chậm?
3. Khi tăng số Channel nhưng giữ request rate cố định, bạn đang kiểm tra khía cạnh nào?
4. Saturation knee được nhận biết qua những dấu hiệu throughput/latency/queue nào?
5. Tại sao spike test phải đo thời gian phục hồi sau khi hạ tải?
6. Một heap tăng trong warm-up rồi ổn định khác gì heap sau GC tăng liên tục trong soak?
7. Vì sao target arrival rate và achieved arrival rate phải được báo riêng?
8. Coordinated omission có thể làm sai p99 theo hướng nào?
9. Vì sao cần đo TLS handshake riêng với steady-state throughput?
10. Nếu p99 tăng nhưng CPU thấp, bạn sẽ kiểm tra những queue và dependency nào?
11. Làm sao chứng minh throughput cao không phải do server âm thầm drop request?
12. Khi nào nên dừng một stress test vì an toàn?
13. Vì sao không thể lấy trung bình p99 của nhiều load generator để có p99 toàn cụm?
14. Một bài soak 4 giờ có thể bỏ lỡ loại vấn đề nào nếu certificate rotation xảy ra mỗi 24 giờ?

## 17. Tài liệu tham khảo

- **Netty 4.1 API:** Bootstrap, ServerBootstrap, Channel, EventLoop, ChannelPipeline, WriteBufferWaterMark, Channel.isWritable(), EmbeddedChannel.
- **Netty memory management:** ByteBuf, reference counting, pooled allocator và direct memory.
- **JVM observability:** JFR, GC logs, heap/native memory metrics, thread dump và process RSS.
- **Load testing:** mô hình open/closed workload, ramp/staircase, spike, soak, stress, coordinated omission và percentile histogram.
- **Prometheus/OpenTelemetry/Micrometer:** Counter, Gauge, Histogram, rate, latency buckets và cardinality.

> **Ghi nhớ:** Một bài load test đáng tin phải chứng minh đồng thời **tải đã thực sự tới server**, **kết quả nghiệp vụ vẫn đúng**, **latency/error nằm trong SLO** và **hệ thống phục hồi sau khi tải giảm**. Ramp tìm giới hạn, spike thử phản ứng với burst, còn soak tìm vấn đề tích lũy theo thời gian.
