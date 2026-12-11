# Kiểm thử tải, soak test và giải phóng tài nguyên

Kiểm thử tải TCP/UDP cần trả lời hai câu hỏi riêng: hệ thống xử lý được bao nhiêu lưu lượng trong điều kiện xác định, và hệ thống có giữ được hiệu năng cùng trạng thái tài nguyên ổn định khi chạy lâu hay không. Một bài benchmark ngắn có thể đạt throughput cao nhưng không phát hiện connection leak, socket queue tăng dần, file descriptor bị giữ, bộ nhớ tăng theo thời gian hoặc worker không dừng đúng cách.

**Load test** tạo tải có kiểm soát để đo capacity và hành vi khi số client, connection, packet rate hoặc bitrate tăng. **Soak test** duy trì một tải đại diện trong thời gian dài để tìm lỗi tích lũy và suy giảm theo thời gian. Cả hai cần có baseline, giới hạn tải, tiêu chí dừng, telemetry ở sender/receiver và quy trình cleanup có thể xác minh.

Sau bài học, bạn có thể:

- Phân biệt load test, stress test, spike test và soak test.
- Xây dựng workload TCP và UDP với concurrency, connection rate, bitrate và packet size được kiểm soát.
- Chia bài đo thành warm-up, ramp-up, steady state, ramp-down và cleanup.
- Chọn metric throughput, latency, loss, jitter, error rate và tài nguyên hệ thống.
- Phát hiện dấu hiệu socket/file descriptor leak, connection churn, queue buildup và memory growth.
- Thiết kế graceful shutdown cho client, server và worker tạo tải.
- Xác minh socket, process, timer, file và tài nguyên kiểm thử đã được giải phóng.
- Lưu kết quả, lặp lại thí nghiệm và phân biệt giới hạn của ứng dụng với giới hạn mạng.

## 1. Mục tiêu và loại kiểm thử

### 1.1. Load test

Load test tạo tải gần với workload dự kiến hoặc tăng dần đến mức mục tiêu để xác định capacity và điểm bắt đầu suy giảm. Với TCP, tải có thể được mô tả bằng số connection đồng thời, tốc độ mở connection, số request/giây, kích thước message và số stream. Với UDP, cần thêm datagram rate, payload size và bitrate mục tiêu.

Load test nên trả lời:

- Throughput/goodput đạt được là bao nhiêu?
- Latency p50/p95/p99 thay đổi thế nào khi tải tăng?
- Error rate, timeout, retransmission hoặc UDP loss bắt đầu tăng ở mức nào?
- CPU, memory, socket queue, NIC queue và file descriptor tiêu thụ ra sao?
- Khi giảm tải, hệ thống có quay lại baseline không?

### 1.2. Stress test

Stress test đẩy hệ thống vượt mức tải dự kiến để quan sát cách suy giảm, cách từ chối công việc và khả năng phục hồi. Mục tiêu không phải tạo tải lớn nhất bằng mọi giá mà xác định giới hạn và hành vi khi quá tải:

- Hệ thống có backpressure hoặc từ chối request có kiểm soát không?
- Queue có bị tăng không giới hạn không?
- Client có retry đồng loạt và tạo reconnect storm không?
- Server có tiếp tục phục vụ request hợp lệ khi một phần tài nguyên cạn không?
- Sau khi tải giảm, hệ thống có tự phục hồi hay cần restart?

Chỉ chạy stress test trong môi trường được phép và có giới hạn an toàn. Không hướng traffic vượt capacity vào dịch vụ hoặc mạng dùng chung khi chưa có kế hoạch và sự chấp thuận.

### 1.3. Spike test

Spike test tạo thay đổi tải đột ngột, ví dụ từ 10 lên 500 client trong thời gian ngắn, rồi giảm trở lại. Nó giúp quan sát burst handling, queue, autoscaling, accept backlog, SYN processing và cách ứng dụng phản ứng với reconnect đồng loạt.

Spike test khác soak test: nó tập trung vào phản ứng tức thời với biến động lớn, không phải sự tích lũy qua nhiều giờ.

### 1.4. Soak test

Soak test giữ workload đại diện ở mức ổn định trong một khoảng thời gian dài. Mục tiêu là tìm vấn đề chỉ xuất hiện sau nhiều chu kỳ hoặc khi tài nguyên tích lũy:

- Số file descriptor hoặc socket tăng dần.
- `CLOSE_WAIT`, `ESTABLISHED` hoặc UDP endpoint không giảm sau khi workload kết thúc.
- Bộ nhớ resident (RSS), heap hoặc native memory tăng liên tục.
- Connection pool không trả connection về trạng thái idle.
- Timer, task, goroutine, thread hoặc callback bị giữ lại.
- Queue, retry backlog hoặc log buffer tăng không giới hạn.
- Throughput giảm hoặc latency tăng theo thời gian dù tải đầu vào không đổi.

Một soak test có giá trị phải có giai đoạn kết thúc và kiểm tra cleanup. Chỉ chạy lâu rồi nhìn throughput trung bình sẽ bỏ lỡ nhiều lỗi tài nguyên.

### 1.5. So sánh nhanh

| Loại test | Thay đổi tải | Câu hỏi chính |
|---|---|---|
| Load | Tăng đến mức mục tiêu rồi giữ | Capacity và SLO ở tải dự kiến là gì? |
| Stress | Tăng vượt mức dự kiến | Hệ thống suy giảm và phục hồi thế nào? |
| Spike | Tăng/giảm rất nhanh | Hệ thống xử lý burst và reconnect storm ra sao? |
| Soak | Giữ tải ổn định lâu | Có lỗi tích lũy, leak hoặc suy giảm theo thời gian không? |

## 2. Thiết kế workload TCP và UDP

### 2.1. Xác định workload trước khi chọn công cụ

Không bắt đầu bằng một lệnh benchmark rồi mới đoán nó đại diện cho ứng dụng nào. Hãy mô tả workload:

- Số client và số connection đồng thời.
- Tốc độ tạo connection mới và thời gian sống trung bình của connection.
- Tỷ lệ connection được tái sử dụng.
- Số request/message mỗi giây và kích thước message.
- Tỷ lệ đọc/ghi và chiều truyền.
- Với UDP: datagram size, PPS, bitrate, burst pattern và deadline.
- Thời gian idle, keepalive, timeout và retry behavior.
- Tỷ lệ request hợp lệ, lỗi, timeout và cancellation.

Hai bài test cùng bitrate có thể tạo tải CPU rất khác nhau nếu một bài dùng packet lớn còn bài kia dùng packet nhỏ. Hai bài test cùng số connection cũng có thể khác xa nhau nếu một bài giữ connection lâu còn bài kia mở/đóng liên tục.

### 2.2. TCP workload

TCP test có thể tập trung vào một hoặc nhiều chiều:

1. **Throughput trên connection dài hạn:** giữ một vài connection mở và truyền dữ liệu liên tục.
2. **Connection establishment:** tạo connection mới theo tốc độ xác định, đo connect latency và lỗi handshake.
3. **Request/response:** gửi message theo kích thước và tốc độ đại diện, đo response latency.
4. **Connection churn:** đóng rồi mở connection theo chu kỳ để kiểm tra TIME_WAIT, ephemeral port và accept capacity.
5. **Concurrent sessions:** duy trì số connection đồng thời, có idle và active session theo tỷ lệ thực tế.

Không dùng một bài iperf3 throughput dài hạn để thay thế bài test connection churn hoặc request/response. Mỗi bài trả lời một câu hỏi khác nhau.

### 2.3. UDP workload

UDP test cần xác định:

- Datagram payload size và kích thước packet thực tế sau header.
- Bitrate mục tiêu và packet rate.
- Tải đều hay burst.
- Số flow, source/destination port và phân phối peer.
- Cách phát hiện loss, duplicate và reordering.
- Jitter/latency deadline mà ứng dụng chấp nhận.
- Receiver buffer và tốc độ xử lý ứng dụng.

UDP không có congestion control tích hợp tương đương TCP. Công cụ hoặc sender cần giới hạn bitrate và tăng tải theo từng bước. Không chạy UDP flood không giới hạn để “tìm capacity”; nó có thể làm mất packet của các dịch vụ khác.

### 2.4. Tạo tải đại diện và tải biên

Nên có ít nhất hai profile:

- **Representative profile:** gần với packet size, concurrency, request rate và thời gian idle thực tế.
- **Boundary profile:** thay đổi có chủ đích một yếu tố như PPS, số connection hoặc message size để tìm giới hạn.

Ghi rõ profile nào dùng cho SLO và profile nào chỉ dùng để xác định giới hạn. Không so sánh kết quả hai profile như thể cùng workload.

## 3. Các giai đoạn của một bài kiểm thử

### 3.1. Preflight

Trước khi tạo tải:

1. Xác nhận đúng endpoint, port, interface và môi trường.
2. Kiểm tra quyền chạy test, giới hạn bitrate/concurrency và cửa sổ thời gian.
3. Xác minh server, firewall, route và dependency đã sẵn sàng.
4. Ghi baseline CPU, memory, socket count, file descriptor, NIC counters và latency.
5. Đồng bộ hoặc ghi nhận sai lệch clock nếu đo one-way latency.
6. Chuẩn bị log, metrics, packet capture và điều kiện dừng.
7. Xác nhận có thể dừng client và server theo cách graceful.

Preflight tránh tình huống một bài test sai endpoint hoặc không có telemetry nhưng vẫn tạo tải lớn.

### 3.2. Warm-up

Warm-up đưa ứng dụng, JIT, connection pool, cache, TCP congestion window và hệ thống giám sát vào trạng thái hoạt động. Giai đoạn này không nên trộn vào steady-state summary nếu mục tiêu là đo hiệu năng ổn định.

Tuy nhiên, nếu mục tiêu là đo cold start hoặc trải nghiệm kết nối đầu tiên, warm-up phải được đo như một phần riêng thay vì bỏ qua.

### 3.3. Ramp-up

Ramp-up tăng tải theo các bước thay vì chuyển ngay từ 0 lên mức tối đa. Ví dụ:

| Giai đoạn | Tải mục tiêu minh họa | Thời gian giữ |
|---|---:|---:|
| Step 1 | 10% | 2 phút |
| Step 2 | 25% | 2 phút |
| Step 3 | 50% | 3 phút |
| Step 4 | 75% | 3 phút |
| Step 5 | 100% | 5 phút |

Các tỷ lệ và thời gian chỉ là ví dụ. Chọn theo capacity đã biết và giới hạn an toàn. Ở mỗi bước, quan sát latency, error rate, CPU, queue và drop. Dừng tăng nếu có dấu hiệu vượt ngưỡng.

### 3.4. Steady state

Giữ tải mục tiêu trong khoảng đủ dài để số liệu ổn định. Ghi interval metrics thay vì chỉ lấy tổng kết cuối. Đối với soak test, steady state có thể kéo dài hàng giờ hoặc lâu hơn tùy vòng đời tài nguyên cần kiểm tra.

Không loại bỏ các khoảng latency spike hoặc error burst khỏi báo cáo chỉ vì average tốt. Lưu percentile và time series để thấy thay đổi theo thời gian.

### 3.5. Ramp-down và cooldown

Giảm tải có kiểm soát, ngừng tạo connection/request mới và cho phép request đang chạy hoàn tất hoặc timeout theo chính sách. Ghi nhận tốc độ queue drain, connection close và thời gian hệ thống trở lại baseline.

Cooldown đặc biệt hữu ích để xem tài nguyên có được giải phóng sau khi tải dừng hay không. Một queue vẫn tăng sau ramp-down hoặc socket vẫn tồn tại ngoài thời gian dự kiến cần được điều tra.

### 3.6. Cleanup và post-check

Sau khi workload dừng:

- Xác nhận generator không còn tạo traffic.
- Xác nhận worker/task đã kết thúc.
- Đóng socket và file handle theo đúng owner.
- Chờ các connection đóng graceful và ghi nhận TIME_WAIT như trạng thái TCP hợp lệ.
- Kiểm tra queue, memory, file descriptor, timer và process.
- Dừng capture/monitor một cách an toàn và lưu file kết quả.
- So sánh tài nguyên với baseline sau cooldown.

Không yêu cầu số TIME_WAIT phải về 0 ngay lập tức. Điều cần xác minh là không còn tài nguyên ứng dụng bị giữ ngoài dự kiến và các trạng thái TCP giảm theo timer/hành vi hệ điều hành.

## 4. Đo tải TCP bằng iperf3

### 4.1. Server và baseline

Trên endpoint server:

```bash
iperf3 -s
```

Trên client, chạy baseline TCP có thời lượng và interval rõ ràng:

```bash
iperf3 -c 192.0.2.80 -t 60 -i 1
```

Địa chỉ `192.0.2.80` là ví dụ dành cho tài liệu. Thay bằng endpoint trong lab được phép kiểm thử.

### 4.2. Reverse và nhiều stream

```bash
iperf3 -c 192.0.2.80 -R -t 60 -i 1
iperf3 -c 192.0.2.80 -P 4 -t 60 -i 1
```

`-R` đo chiều server → client. `-P 4` tạo bốn stream song song. Chỉ tăng stream khi muốn kiểm tra tổng throughput hoặc giới hạn per-flow; không coi kết quả nhiều stream là hiệu năng của một connection ứng dụng đơn.

### 4.3. Đo connection churn riêng

iperf3 tập trung vào data throughput trên các luồng test; nó không mô phỏng đầy đủ ứng dụng mở/đóng hàng nghìn connection ngắn theo request. Để đo connection churn, cần một workload generator phù hợp với giao thức ứng dụng hoặc một client harness có thể điều khiển:

- Connection creation rate (connect/s).
- Concurrent connection target.
- Thời gian sống mỗi connection.
- Số request trên mỗi connection.
- Keep-alive/pool policy.
- Tỷ lệ đóng graceful và lỗi.

Đo connect latency, handshake completion, error code, TIME_WAIT và ephemeral port usage ở cùng khoảng thời gian.

### 4.4. TCP metrics cần ghi

- Receiver throughput/goodput.
- Connect latency và request latency nếu có application protocol.
- Retransmission, RTT, cwnd và receive window nếu công cụ cung cấp.
- Active/established connection count.
- SYN backlog/accept queue và accept rate khi test connection establishment.
- CPU per-core, memory, file descriptor và NIC counters.

## 5. Đo tải UDP bằng iperf3

### 5.1. UDP với bitrate giới hạn

```bash
iperf3 -c 192.0.2.80 -u -b 5M -l 1200 -t 60 -i 1
```

Lệnh ví dụ đặt bitrate mục tiêu 5 Mbit/s, datagram test length 1.200 byte và chạy 60 giây. Chọn kích thước phù hợp PMTU và workload. `-b` là tốc độ phát mục tiêu; receiver report mới cho biết lượng dữ liệu đến.

### 5.2. Ramp bitrate

Chạy các mức bitrate riêng biệt, ví dụ 2 Mbit/s, 5 Mbit/s và 10 Mbit/s, giữ nguyên endpoint, packet size và thời lượng. Ghi receiver bitrate, loss, jitter, NIC drops và CPU ở mỗi mức.

Nếu loss tăng mạnh khi bitrate vượt một ngưỡng, hạ tải và xác định điểm nghẽn. Không tiếp tục tăng chỉ để tìm giới hạn tuyệt đối khi môi trường chia sẻ có dấu hiệu bị ảnh hưởng.

### 5.3. Reverse và packet size

```bash
iperf3 -c 192.0.2.80 -u -b 5M -l 1200 -R -t 60 -i 1
iperf3 -c 192.0.2.80 -u -b 5M -l 256 -t 60 -i 1
```

Lệnh đầu đo chiều reverse; lệnh sau thay đổi kích thước datagram. Giữ các yếu tố còn lại cố định để biết thay đổi đến từ hướng truyền hay packet size.

### 5.4. UDP metrics cần ghi

- Bitrate gửi mục tiêu và bitrate nhận thực tế.
- Datagram sent/received, loss count và loss ratio.
- Jitter estimate và định nghĩa của công cụ.
- Packet size, PPS và burst pattern.
- NIC RX/TX drops, socket receive errors và capture drops.
- CPU/softirq và độ sâu queue ở receiver.

UDP không có retransmission transport tích hợp. Nếu ứng dụng có sequence number/retry riêng, ghi riêng loss của transport observation và retry/recovery của ứng dụng.

## 6. Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ phù hợp | Giới hạn cần nhớ |
|---|---|---|
| TCP/UDP throughput trên đường mạng | `iperf3` | Không mô phỏng đầy đủ logic ứng dụng. |
| Connection rate, request/response và keep-alive | Load generator ở tầng ứng dụng | Cần kiểm tra generator không phải bottleneck. |
| TCP handshake, retransmission, FIN/RST | Wireshark, `tcpdump` | Capture có thể drop packet hoặc bị ảnh hưởng offload. |
| Socket states và queue | `ss`, `netstat`, PowerShell | Snapshot cần ghép với time series. |
| File descriptor/process | `/proc`, `lsof`, `Get-Process` | TIME_WAIT thường không còn file descriptor của ứng dụng. |
| CPU, memory và scheduling | `mpstat`, `pidstat`, Performance Monitor | Cần đo theo core/process và cùng interval. |
| NIC queue/drop/offload | `ethtool`, adapter statistics | Counter phụ thuộc driver/vendor. |
| UDP loss/jitter end-to-end | `iperf3` UDP, RTP/RTCP hoặc sequence telemetry | Nêu rõ thuật toán, cửa sổ và điểm đo. |

Một công cụ không thể trả lời mọi câu hỏi. Kết hợp generator, ứng dụng, kernel counters và packet capture để phân biệt network bottleneck với endpoint bottleneck.

## 7. Theo dõi tài nguyên trong lúc test

### 7.1. CPU và memory

Trên Linux:

```bash
mpstat -P ALL 1
pidstat -p <PID> -u -r -d 1
```

Theo dõi CPU theo core, user/system/softirq, RSS và I/O của process. Nếu CPU một core hoặc softirq bão hòa, generator có thể không tạo đủ tải hoặc receiver không xử lý kịp packet.

Trên Windows, dùng Performance Monitor hoặc PowerShell để theo dõi process CPU/memory và adapter throughput. Ghi cả process generator lẫn server; generator bão hòa có thể khiến kết quả thấp giả tạo.

### 7.2. Socket và connection state

Linux:

```bash
ss -s
ss -tan state established
ss -tan state time-wait
ss -tan state close-wait
ss -u -a -m
```

Windows:

```powershell
Get-NetTCPConnection | Group-Object State | Select-Object Name,Count
Get-NetUDPEndpoint | Measure-Object
```

Đo cùng các mốc: trước test, sau warm-up, giữa steady-state, sau ramp-down và sau cooldown. Một snapshot đơn lẻ không cho biết socket count đang tăng hay giảm.

### 7.3. File descriptor trên Linux

```bash
ls /proc/<PID>/fd | wc -l
```

Có thể dùng `lsof -p <PID>` nếu được cài đặt và có quyền phù hợp. Đếm descriptor theo thời gian để tìm xu hướng tăng. Kiểm tra loại descriptor (socket, file, pipe, eventfd) để biết tài nguyên nào đang được giữ.

TIME_WAIT không nhất thiết xuất hiện trong danh sách fd của process vì ứng dụng đã đóng socket handle nhưng kernel vẫn giữ TCP state. Đừng dùng fd count làm đại diện cho tổng số TCP state.

### 7.4. UDP receive queue và NIC drops

Linux:

```bash
nstat -az | grep -E 'Udp(In|Out|Rcvbuf|Sndbuf|InErrors)'
ip -s link show dev eth0
ethtool -S eth0
```

Ghi delta của `UdpRcvbufErrors`, interface drops và counter theo queue. Nếu ứng dụng nhận thiếu datagram nhưng NIC counters tăng drop, điểm mất có thể nằm trước socket. Nếu capture ở host thấy packet nhưng ứng dụng không xử lý, kiểm tra socket queue, truncation, parser và tốc độ đọc.

### 7.5. Queue và backlog

Đối với TCP listener, quan sát accept queue và SYN-related counters. Với ứng dụng, ghi độ sâu input/output queue, số message đang xử lý và số request bị từ chối. Queue không giới hạn có thể khiến memory tăng trong soak test dù throughput trung bình trông ổn định.

## 8. Phát hiện leak và suy giảm theo thời gian

### 8.1. File descriptor leak

Triệu chứng:

- FD count tăng theo số request hoặc theo thời gian nhưng không giảm sau khi hoàn tất.
- Ứng dụng gặp `EMFILE` hoặc lỗi tạo socket/file.
- `lsof` cho thấy nhiều socket hoặc file cùng loại được giữ lâu.

Nguyên nhân thường gặp là thiếu `close()`, exception path bỏ qua cleanup, callback giữ reference hoặc worker không hoàn tất. Kiểm tra mọi nhánh thành công, lỗi, timeout và cancellation.

### 8.2. Socket/connection leak

Phân biệt:

- `CLOSE_WAIT` tăng: peer đã đóng nhưng ứng dụng chưa đóng socket local.
- `ESTABLISHED` tăng không giảm: connection pool hoặc session không được thu hồi, hoặc workload vẫn còn active.
- `TIME_WAIT` cao: có thể là kết quả bình thường của active close/connection churn; cần so sánh với connection rate và lỗi port.
- UDP endpoint/socket tăng: ứng dụng có thể tạo socket mới mà không đóng hoặc giữ socket theo từng task ngoài thiết kế.

Không kết luận leak chỉ từ TIME_WAIT. Kiểm tra process FD, socket owner, remote tuple, tốc độ tạo connection và xu hướng sau cooldown.

### 8.3. Memory leak và queue growth

Theo dõi RSS/heap/native memory cùng độ sâu queue. Nếu memory tăng trong warm-up rồi ổn định, có thể là cache/pool được làm nóng. Nếu tăng đều trong steady-state với tải không đổi và không giảm sau cooldown, điều tra object retention, buffer pool, pending future, retry queue, log buffer và metric label cardinality.

### 8.4. Task, thread và timer leak

Soak test nên theo dõi số thread, goroutine, async task, timer và callback pending. Mỗi connection hoặc request không nên để lại worker/timer vô hạn sau khi hoàn tất. Cancellation phải giải phóng waiter và trả buffer về pool đúng thời điểm.

### 8.5. Throughput giảm theo thời gian

Nếu throughput giảm trong khi offered load không đổi, kiểm tra:

- CPU throttling, nhiệt độ hoặc power limit.
- Memory pressure, garbage collection và paging.
- Queue buildup, socket buffer và NIC ring drops.
- File descriptor/port exhaustion.
- Log synchronous hoặc metrics exporter bị nghẽn.
- Connection pool hết connection hoặc chờ lâu.
- Retry storm và timeout dây chuyền.

## 9. Giải phóng tài nguyên đúng cách

### 9.1. Quy tắc ownership

Mỗi socket, thread, timer, buffer và file nên có owner rõ ràng. Owner chịu trách nhiệm đóng hoặc chuyển quyền sở hữu. Tránh để nhiều component cùng đóng một socket mà không có quy tắc, hoặc không component nào nhận trách nhiệm cleanup.

Với I/O bất đồng bộ, buffer chỉ được tái sử dụng sau khi API báo thao tác hoàn tất hoặc hợp đồng API xác nhận dữ liệu đã được copy. Đóng socket không có nghĩa mọi callback/task đã tự kết thúc; cần chờ chúng dừng trước khi giải phóng state liên quan.

### 9.2. Graceful shutdown của TCP client/server

Quy trình shutdown tổng quát:

1. Đánh dấu service/test đang dừng và ngừng nhận công việc mới.
2. Ngừng producer tạo request hoặc connection.
3. Cho request đang xử lý hoàn tất trong deadline đã định.
4. Flush output queue nếu giao thức yêu cầu gửi hết dữ liệu.
5. Gửi FIN/đóng socket theo semantics của ứng dụng; dùng `shutdown()` nếu cần half-close.
6. Chờ reader/writer/callback kết thúc hoặc hủy theo cơ chế hỗ trợ.
7. Đóng socket handle đúng một lần và giải phóng buffer/timer/worker.
8. Ghi nhận các connection còn ở trạng thái kernel như TIME_WAIT và theo dõi chúng giảm theo thời gian.

Nếu deadline hết, áp dụng chính sách abort có chủ đích và ghi rõ request nào có thể chưa hoàn tất. Không dùng RST/abortive close chỉ để làm số TIME_WAIT biến mất.

### 9.3. Graceful shutdown của UDP

UDP không có FIN handshake. Shutdown thường là quy trình ở tầng ứng dụng:

1. Ngừng phát datagram mới.
2. Ngừng nhận hoặc tiếp tục drain datagram đang chờ theo chính sách.
3. Hủy timer, retry task và worker liên quan.
4. Đóng socket UDP.
5. Chờ worker hoàn tất và giải phóng buffer/queue.
6. Xác minh endpoint/socket count và process đã trở về baseline.

Nếu protocol có session close message, gửi message đó trước khi đóng socket. Không giả định `close()` UDP sẽ thông báo cho peer rằng phiên logic đã kết thúc.

### 9.4. Dùng context manager/RAII

Python:

```python
import socket

def run_client(address):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(5.0)
        sock.connect(address)
        sock.sendall(b"health-check")
        response = sock.recv(1024)
        return response
```

`with` đảm bảo socket được đóng khi rời block, kể cả khi exception xảy ra. Ứng dụng production cần protocol framing và xử lý partial read/EOF phù hợp; ví dụ chỉ minh họa vòng đời tài nguyên.

Python UDP:

```python
import socket

def send_probe(address, payload):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(payload, address)
```

C/C++ có thể dùng RAII wrapper cho file descriptor/socket handle; Go dùng `defer conn.Close()` sau khi mở thành công; Rust dùng ownership/Drop. Dù ngôn ngữ nào, cleanup phải chạy cả trên success, error, timeout và cancellation.

### 9.5. Dừng generator và monitor

Dừng theo thứ tự:

1. Ra lệnh cho load generator ngừng tạo request mới.
2. Chờ in-flight operation hoàn tất hoặc timeout.
3. Dừng worker và đóng socket của generator.
4. Xác nhận process generator kết thúc.
5. Dừng packet capture và metrics collector sau khi lưu đủ dữ liệu.
6. Đảm bảo không còn tiến trình phụ, child process hoặc container test chạy nền.

Ưu tiên control channel hoặc signal graceful của công cụ. Chỉ force terminate process do bài test tạo ra khi graceful shutdown đã hết hạn và đã xác định đúng PID/process owner.

## 10. Kiểm tra cleanup sau bài test

### 10.1. Checklist post-test

- Generator không còn phát TCP/UDP traffic.
- Không còn request đang chờ hoặc queue test tăng.
- Worker/thread/task/timer của bài test đã kết thúc.
- File descriptor và process socket count gần baseline hoặc có giải thích rõ.
- UDP endpoints/socket count trở về mức dự kiến.
- TCP `ESTABLISHED`/`CLOSE_WAIT` do test tạo đã được đóng.
- TIME_WAIT còn tồn tại trong khoảng hợp lệ và giảm theo timer; không yêu cầu bằng 0 ngay.
- Memory/CPU/queue trở về baseline sau cooldown.
- Capture file và JSON/log kết quả đã được flush, đóng và lưu.
- Không còn server test hoặc port listener ngoài kế hoạch.

### 10.2. Linux post-check

```bash
ss -s
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -u -a
```

Với PID generator/server:

```bash
ls /proc/<PID>/fd | wc -l
ps -o pid,stat,etime,cmd -p <PID>
```

Thay `<PID>` bằng PID của process do bạn quản lý. Nếu process đã kết thúc, `/proc/<PID>` không còn tồn tại; điều đó khác với việc socket kernel TIME_WAIT còn tồn tại.

### 10.3. Windows post-check

```powershell
Get-NetTCPConnection | Group-Object State | Select-Object Name,Count
Get-NetUDPEndpoint | Measure-Object
Get-Process iperf3 -ErrorAction SilentlyContinue
```

Nếu dùng tên process khác, thay bằng process test thực tế. Kiểm tra listener/port và process owner để xác nhận server test đã dừng nếu đó là yêu cầu cleanup.

### 10.4. So sánh baseline, end-of-test và post-cooldown

Lưu ba mốc:

| Mốc | Ý nghĩa |
|---|---|
| Baseline | Trạng thái trước khi tạo tải. |
| End-of-test | Trạng thái ngay sau khi generator ngừng. |
| Post-cooldown | Trạng thái sau khoảng chờ đã định để queue drain và TCP timer tiến triển. |

Nếu FD count tăng ở end-of-test nhưng trở lại baseline sau cooldown, có thể chỉ là công việc đang hoàn tất. Nếu tăng liên tục qua nhiều chu kỳ soak và không giảm sau cleanup, cần điều tra leak.

## 11. Ví dụ kế hoạch soak test

### 11.1. Mục tiêu

Kiểm tra một TCP service giữ 300 connection đồng thời trong 2 giờ, mỗi connection gửi request nhỏ định kỳ; sau đó dừng client và xác minh server giải phóng tài nguyên. Các con số chỉ là ví dụ cho lab, cần thay theo capacity được phép.

### 11.2. Các giai đoạn

| Giai đoạn | Thời lượng ví dụ | Hành động |
|---|---:|---|
| Preflight | 5 phút | Ghi baseline, xác minh endpoint và telemetry. |
| Warm-up | 5 phút | Mở một phần connection, làm nóng pool/cache. |
| Ramp-up | 10 phút | Tăng dần đến 300 connection. |
| Steady soak | 120 phút | Duy trì request rate đại diện và ghi metrics theo interval. |
| Ramp-down | 5 phút | Ngừng request mới, drain in-flight request và đóng connection graceful. |
| Cooldown | 10 phút | Theo dõi socket, FD, memory và queue trở lại baseline. |
| Post-check | 5 phút | Lưu kết quả và xác nhận cleanup. |

### 11.3. Metrics và ngưỡng dừng

Theo dõi throughput, request latency p50/p95/p99, error/timeout rate, active connection, TIME_WAIT/CLOSE_WAIT, FD count, RSS/heap, worker count, queue depth, CPU per-core, NIC drops và retransmission.

Đặt ngưỡng dừng trước khi chạy, ví dụ error rate vượt SLO, latency p99 vượt giới hạn, memory vượt quota, FD sử dụng gần giới hạn, NIC/socket drops tăng nhanh hoặc dịch vụ khác bị ảnh hưởng. Giá trị ngưỡng phải do chủ hệ thống xác định theo SLO và capacity; không dùng con số ví dụ làm chuẩn chung.

### 11.4. Tiêu chí pass/fail

Một soak test có thể được coi là đạt khi:

- Tải mục tiêu được duy trì trong thời gian đã định.
- Throughput và latency nằm trong SLO.
- Error rate, retransmission hoặc UDP loss/jitter không vượt ngưỡng.
- FD, memory, socket, queue và worker count ổn định, không tăng không giới hạn.
- Sau ramp-down/cooldown, tài nguyên ứng dụng được giải phóng và process test kết thúc.
- Mọi phần còn lại như TIME_WAIT được giải thích bằng TCP lifecycle và giảm theo hành vi timer dự kiến.

Nếu một metric không có dữ liệu hoặc generator bão hòa trước server, kết quả là inconclusive cho mục tiêu tương ứng; không đánh dấu pass chỉ vì server không báo lỗi.

## 12. Ví dụ kế hoạch UDP soak test

### 12.1. Mục tiêu

Giữ luồng UDP ở bitrate giới hạn và packet size đại diện trong 60 phút để quan sát loss, jitter, socket receive errors và CPU. Không dùng tốc độ không giới hạn.

Server:

```bash
iperf3 -s
```

Client:

```bash
iperf3 -c 192.0.2.80 -u -b 5M -l 1200 -t 3600 -i 10
```

Đây là ví dụ lab với tốc độ mục tiêu 5 Mbit/s trong một giờ và interval báo cáo 10 giây. Xác minh capacity và quyền sử dụng endpoint trước khi chạy. Nếu công cụ/phiên bản có giới hạn khác, tham khảo `iperf3 --help`.

### 12.2. Metrics

- Sender bitrate mục tiêu và receiver bitrate.
- Datagrams sent/received, loss ratio và jitter estimate.
- UDP receive buffer errors và NIC RX drops.
- Socket memory, CPU/softirq, process RSS và queue depth.
- Capture drop nếu đang thu pcap.
- Thời gian xử lý datagram và late packet nếu ứng dụng có deadline.

### 12.3. Cleanup

Ngừng client, chờ báo cáo cuối, xác nhận server không còn nhận datagram test, đóng socket ứng dụng và dừng server nếu được tạo riêng cho bài test. UDP không có FIN; peer không thể suy ra phiên đã kết thúc chỉ từ việc sender dừng gửi.

## 13. Các lỗi thiết kế thường gặp trong load generator

### 13.1. Generator trở thành bottleneck

Nếu client generator hết CPU, thread hoặc ephemeral port, server không nhận được tải mục tiêu. Theo dõi generator giống như server: CPU, memory, NIC, socket, file descriptor và error rate. Có thể cần nhiều generator host, nhưng phải ghi tổng tải và tránh tạo quá tải ngoài kế hoạch.

### 13.2. Coordinated omission

Một closed-loop generator thường gửi request tiếp theo sau khi request trước hoàn tất. Khi server chậm, generator tự giảm tốc độ phát; nó có thể bỏ qua các khoảng thời gian mà request đáng lẽ phải được gửi nhưng chưa được tạo. Latency histogram vì vậy có thể đánh giá thấp tác động của overload.

Với workload cần tốc độ đến độc lập (open-loop), dùng lịch phát request theo thời gian mục tiêu và ghi nhận cả request bị trễ hoặc không được gửi đúng lịch. Chọn mô hình open-loop hay closed-loop theo hành vi thực tế của client production và mô tả rõ trong báo cáo.

### 13.3. Retry che giấu lỗi

Retry tự động có thể làm request cuối cùng thành công nhưng che giấu tỷ lệ lỗi ban đầu và tăng tải. Ghi riêng attempt count, retry count, first-attempt success, final success và thời gian toàn request.

Đặt backoff, jitter và retry budget. Với thao tác không idempotent, dùng idempotency key hoặc không retry tự động khi chưa biết request đã được xử lý hay chưa.

### 13.4. Queue không giới hạn

Generator hoặc server có queue không giới hạn có thể tiếp tục nhận việc dù xử lý không kịp. Soak test sẽ thấy memory tăng theo thời gian. Dùng bounded queue, đo queue depth và xác định chính sách khi đầy: block, reject, drop loại dữ liệu có thể bỏ hoặc backpressure.

### 13.5. Không đóng resource trên error path

Một test có thể chạy ổn khi tất cả request thành công nhưng leak socket khi timeout hoặc exception. Cần tạo test case cho success, connect failure, partial read/write, cancellation, server close, timeout và shutdown đồng thời. Dùng `finally`, `defer`, RAII hoặc ownership pattern của ngôn ngữ để cleanup mọi đường đi.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Benchmark 30 giây chứng minh hệ thống ổn định nhiều giờ | Soak test mới quan sát được lỗi tích lũy và suy giảm theo thời gian. |
| TIME_WAIT còn sau test nghĩa socket bị leak | Kernel có thể giữ TIME_WAIT hợp lệ sau khi app đã đóng descriptor; cần xem xu hướng và trạng thái khác. |
| UDP `sendto()` thành công chứng minh receiver nhận đủ | Cần receiver counters, sequence tracking hoặc công cụ đo loss. |
| iperf3 throughput test mô phỏng connection churn | iperf3 chủ yếu đo luồng dữ liệu; cần generator riêng cho connection rate/request lifecycle. |
| CPU server thấp nghĩa bài test hợp lệ | Generator, NIC, route hoặc firewall có thể là bottleneck; đo cả hai đầu. |
| Tăng số worker luôn tăng throughput | Có thể tăng contention, queue và memory; cần đo điểm bão hòa. |
| Dừng generator là cleanup hoàn tất | Cần chờ worker/callback, đóng socket, dừng process và kiểm tra tài nguyên sau cooldown. |
| UDP cần FIN để đóng | UDP không có FIN; session close nếu có là quy ước ở tầng ứng dụng. |
| Memory tăng trong warm-up luôn là leak | Cache/pool có thể tăng rồi ổn định; leak thường tiếp tục tăng và không được thu hồi sau cooldown. |
| Retry làm kết quả đáng tin hơn | Retry có thể che lỗi ban đầu và tăng tải; cần báo attempt và retry riêng. |
| Mọi test phải chạy đến mức tối đa | Mục tiêu là trả lời câu hỏi có kiểm soát; dừng theo ngưỡng an toàn đã định. |

## 15. Tự kiểm tra

**Tình huống 1:** Một TCP throughput test đạt mục tiêu trong 60 giây nhưng sau 90 phút, memory và số FD tăng đều. Nên chạy loại test nào và theo dõi gì?

**Gợi ý:** Soak test với tải đại diện; theo dõi RSS/heap, FD, socket states, queue, worker/task/timer và xu hướng sau cooldown.

**Tình huống 2:** Sau khi dừng client, `TIME_WAIT` vẫn còn nhưng process generator đã kết thúc và FD count trở về baseline. Có thể kết luận cleanup thất bại không?

**Gợi ý:** Không. TIME_WAIT là TCP state do kernel giữ sau close; theo dõi nó giảm theo timer. Xác minh thêm không còn ESTABLISHED/CLOSE_WAIT bất thường và process/FD đã được giải phóng.

**Tình huống 3:** UDP sender đạt 20 Mbit/s nhưng receiver chỉ nhận 14 Mbit/s và loss tăng. Cần làm gì?

**Gợi ý:** Giảm bitrate từng bước, kiểm tra receiver CPU, NIC drops, UDP receive buffer errors, packet size/PMTU và queue. UDP không tự giảm congestion.

**Tình huống 4:** Load generator chỉ gửi request mới sau khi response trước hoàn tất. Khi server chậm, latency report trông vẫn tốt hơn mong đợi. Hiện tượng nào có thể xảy ra?

**Gợi ý:** Coordinated omission của closed-loop generator. Nếu workload production là open-loop, cần phát theo lịch độc lập và ghi nhận request bị trễ/không phát đúng lịch.

**Tình huống 5:** Số `CLOSE_WAIT` tăng sau soak test. Nên kiểm tra điều gì?

**Gợi ý:** Peer đã gửi FIN nhưng ứng dụng local chưa đóng socket; kiểm tra cleanup trong success/error/timeout/cancellation path và owner của connection.

**Tình huống 6:** Server không báo lỗi nhưng generator CPU đạt 100% và không tạo đủ connection mục tiêu. Kết quả test có hợp lệ để kết luận server capacity không?

**Gợi ý:** Không. Generator là bottleneck; cần tối ưu hoặc phân phối tải sang generator khác rồi chạy lại với tổng offered load được đo chính xác.

**Tình huống 7:** Một UDP soak test kết thúc nhưng peer vẫn giữ session logic là active. Vì sao?

**Gợi ý:** UDP không có FIN/connection close ở transport. Nếu ứng dụng có session, cần protocol-level close/timeout và cleanup state riêng.

## Kết luận

Load test xác định capacity ở workload đã định; soak test tìm lỗi tích lũy và suy giảm khi giữ tải lâu. Một quy trình đáng tin cậy có preflight, warm-up, ramp-up, steady state, ramp-down, cooldown và post-check. Đo cả TCP throughput/connection lifecycle lẫn UDP bitrate/loss/jitter; đồng thời quan sát generator, server, NIC, socket queue, file descriptor, memory và worker. Khi dừng, ngừng tạo việc mới, drain request, đóng socket theo ownership, chờ task/callback kết thúc và xác minh tài nguyên sau cooldown. TIME_WAIT còn tồn tại trong thời gian hợp lệ không tự chứng minh leak; cần phân biệt nó với CLOSE_WAIT, connection chưa đóng, FD bị giữ và port exhaustion. Lưu workload, tham số, time series, ngưỡng dừng và kết quả cleanup để mỗi lần kiểm thử có thể lặp lại và giải thích được.
