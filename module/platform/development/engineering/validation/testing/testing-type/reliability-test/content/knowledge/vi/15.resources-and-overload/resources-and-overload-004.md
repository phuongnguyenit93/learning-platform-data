# Cạn file descriptor, socket hoặc cổng kết nối

Một service có thể còn CPU, memory và dung lượng đĩa, nhưng vẫn không nhận được request mới vì đã cạn file descriptor, socket hoặc cổng kết nối. Ứng dụng có thể không mở được file, không tạo được socket, không accept được connection hoặc không thiết lập được kết nối outbound tới dependency. Các lỗi này thường xuất hiện khi traffic tăng, connection bị giữ quá lâu, resource không được đóng, pool cấu hình sai hoặc hệ điều hành chạm giới hạn.

Ba khái niệm liên quan nhưng không giống nhau: **file descriptor (FD)** là handle mà process dùng để tham chiếu file/socket/pipe; **socket** là endpoint giao tiếp mạng và thường chiếm một FD trong process trên Unix-like OS; **port** là số cổng trong địa chỉ transport. Cạn FD, cạn socket capacity, cạn ephemeral port và cạn NAT/conntrack entry có thể tạo biểu hiện gần giống nhau nhưng cần chẩn đoán và phục hồi khác nhau.

Bài học này thuộc module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, trong phạm vi tài nguyên và quá tải. Nội dung hướng dẫn phân biệt các giới hạn, nhận diện leak và exhaustion, thiết kế fault injection an toàn, đo SLI/SLO và xác minh khả năng phục hồi khi resource được giải phóng.

## 1. Phân biệt file descriptor, socket và port

| Thành phần | Là gì? | Giới hạn thường gặp | Triệu chứng khi cạn |
|---|---|---|---|
| File descriptor | Số/handle trong process tham chiếu file, socket, pipe, event hoặc resource khác | Per-process limit và system-wide file table | Mở file/socket thất bại, thường thấy `EMFILE` hoặc `ENFILE` trên Unix |
| Socket | Endpoint TCP/UDP hoặc socket nội bộ | FD, kernel memory, socket buffers, connection tracking, backlog và giới hạn runtime | Không tạo/accept/đọc/ghi connection đúng hạn |
| Local port | Số port trong local address/transport tuple | Dải port được phép bind và các tuple đang sử dụng | `bind`/connect thất bại, thường có `EADDRNOTAVAIL` hoặc `EADDRINUSE` tùy trường hợp |
| NAT/conntrack entry | Trạng thái theo dõi luồng mạng ở host, gateway hoặc firewall | Bảng conntrack/NAT và timeout | Kết nối mới bị drop/reject dù process còn FD và port |
| Listen backlog | Queue chờ accept cho một listening socket | Backlog cấu hình và giới hạn hệ điều hành | Connection setup chậm, bị reset/drop hoặc client timeout |

Một TCP connection thường tiêu thụ một socket ở mỗi đầu và một FD trong mỗi process sở hữu socket đó trên Unix-like OS. Tuy nhiên, connection không đồng nghĩa với một port riêng biệt ở mỗi phía: TCP connection được nhận diện bằng tuple gồm protocol, source IP/port và destination IP/port. Một server có thể phục vụ nhiều connection trên cùng local listening port.

Do đó, “hết port” thường không có nghĩa server đã dùng hết số port dịch vụ đang listen. Có thể client đã cạn ephemeral source port cho một destination, NAT gateway hết port dịch địa chỉ, hoặc một bind cụ thể xung đột với tuple đang tồn tại.

## 2. File descriptor exhaustion

### 2.1. Per-process và system-wide limit

Trên Unix-like OS, mỗi process có giới hạn số FD có thể mở. Giới hạn mềm (soft limit) áp dụng cho process; giới hạn cứng (hard limit) giới hạn mức mà process có thể tự nâng. Ngoài ra, kernel có giới hạn tài nguyên file table toàn hệ thống. Vì vậy có hai lỗi thường được phân biệt:

- `EMFILE`: process đã đạt giới hạn FD riêng.
- `ENFILE`: system-wide file table đã cạn.

Giá trị thực tế phụ thuộc OS, service manager, container runtime, user limit và cách process được khởi chạy. Một terminal có `ulimit` cao không chứng minh service do systemd, container hoặc orchestrator khởi chạy có cùng limit.

### 2.2. FD được dùng cho những gì?

FD không chỉ đại diện cho file thông thường. Một process server có thể giữ:

- Socket listener và socket của từng client.
- Kết nối database, broker, cache và HTTP client.
- File log, config, certificate và file dữ liệu.
- Pipe giữa process, subprocess stdin/stdout/stderr.
- Event descriptor, epoll/kqueue handle hoặc resource hệ điều hành khác.
- File tạm, upload stream và file đang được xử lý.

Một service có 2.000 connection không nhất thiết chỉ dùng 2.000 FD. Tổng FD còn gồm listener, log, file, pipe, runtime và các dependency khác. Cần đo số FD theo process và phân loại theo loại resource.

### 2.3. Leak khác với workload peak

FD count tăng khi workload tăng có thể là bình thường nếu số connection/file đang hoạt động tăng tương ứng. Dấu hiệu leak thường là số FD không giảm sau khi workload hạ, hoặc tăng dần qua nhiều chu kỳ dù traffic và concurrency ổn định.

Các nguyên nhân phổ biến:

- Mở file hoặc socket nhưng thiếu `close()` ở một nhánh exception.
- Không đóng response body hoặc stream của HTTP client.
- Connection không được trả về pool.
- Retry tạo socket mới nhưng connection cũ chưa đóng.
- Thread/process giữ reference khiến cleanup không chạy.
- Subprocess được tạo nhưng pipe hoặc process handle không được thu hồi.
- File watcher, JAR/classloader hoặc resource cache mở nhiều handle theo thời gian.
- Shutdown/redeploy không đóng listener và client đúng thứ tự.

Không kết luận leak chỉ từ một snapshot. Cần quan sát xu hướng FD, tốc độ tăng, resource type và khả năng trở về baseline sau khi tải giảm.

## 3. Socket exhaustion và connection lifecycle

Một socket đi qua nhiều trạng thái. Với TCP server, socket listener nhận yêu cầu kết nối; kernel hoàn tất handshake và đặt connection vào queue; ứng dụng accept connection, đọc/ghi dữ liệu rồi đóng socket. Với client, ứng dụng tạo socket, bind hoặc chọn local port, connect tới remote endpoint, trao đổi dữ liệu và đóng connection.

Những nguyên nhân làm socket bị giữ quá lâu:

- Keep-alive timeout quá dài so với traffic và capacity.
- Client hoặc server không đóng connection sau lỗi.
- Request bị treo chờ dependency nhưng socket vẫn mở.
- Thread/async task bị kẹt, không xử lý được close hoặc cancellation.
- Pool không giới hạn hoặc pool không thu hồi connection stale.
- Half-open connection hoặc peer biến mất nhưng timeout phát hiện quá dài.
- Retry storm tạo nhiều connection mới trong khi connection cũ còn tồn tại.

Socket exhaustion có thể xảy ra trước khi FD limit đạt ngưỡng nếu kernel memory, socket buffer, connection tracking hoặc giới hạn của runtime đã cạn. Ngược lại, một process có thể cạn FD dù số network connection không cao vì mở quá nhiều file hoặc pipe.

## 4. Port exhaustion: ephemeral port, TIME_WAIT và NAT

### 4.1. Ephemeral source port

Khi client tạo kết nối outbound mà không chỉ định local port, OS thường chọn một ephemeral port trong một dải cấu hình. Một kết nối TCP tới cùng destination cần một tuple hợp lệ. Nếu client tạo quá nhiều kết nối ngắn hạn, giữ nhiều tuple ở trạng thái chưa thể tái sử dụng hoặc kết nối tới nhiều destination theo cách làm cạn dải port, thao tác bind/connect có thể thất bại.

Port exhaustion thường xuất hiện ở client side hoặc proxy tạo nhiều outbound connection. Server listener có thể vẫn hoạt động trên port cố định, nhưng client không còn local port phù hợp để kết nối tới server.

### 4.2. TIME_WAIT

`TIME_WAIT` là trạng thái TCP giữ lại một tuple trong một khoảng thời gian sau khi một phía chủ động đóng connection, nhằm xử lý segment đến muộn và bảo đảm kết thúc kết nối đúng giao thức. Nhiều connection ngắn hạn có thể tạo nhiều entry TIME_WAIT.

Không nên coi mọi TIME_WAIT là leak hoặc tùy tiện giảm thời gian TIME_WAIT. Cần kiểm tra bên nào chủ động đóng connection, connection reuse, ephemeral range, traffic rate và semantics của OS. Tái sử dụng tuple không đúng cách có thể gây vấn đề với segment cũ hoặc connection mới.

### 4.3. NAT và conntrack exhaustion

Gateway/NAT/firewall có thể phải lưu trạng thái cho mỗi flow. Bảng conntrack đầy có thể làm connection mới bị drop hoặc từ chối dù process chưa đạt FD limit và local ephemeral ports còn trống. Đây là giới hạn ở network path, không phải nhất thiết ở ứng dụng.

Khi báo cáo port exhaustion, cần xác định điểm cạn là client ephemeral range, server bind namespace, NAT translation pool, conntrack table hay listen backlog. Không gom tất cả thành một chỉ số “socket count”.

## 5. Listen backlog và accept queue

Listening socket có queue cho các kết nối đang chờ được ứng dụng accept. Nếu ứng dụng không accept đủ nhanh vì thread pool bận, event loop bị block hoặc process thiếu FD, queue có thể đầy. Client thấy connect delay, reset hoặc timeout dù port dịch vụ vẫn listen.

Cần phân biệt:

- SYN/request queue: xử lý tiến trình bắt tay theo semantics của OS.
- Accept queue: connection đã hoàn tất handshake và chờ ứng dụng gọi accept.
- Application queue: request đã được nhận nhưng đang chờ worker xử lý.

Tăng backlog có thể hấp thụ burst ngắn nhưng không giải quyết nguyên nhân nếu application accept/serve rate thấp hơn arrival rate. Queue lớn còn làm tăng thời gian chờ và che giấu overload.

## 6. Giới hạn cần quan sát

Để chẩn đoán, cần đo từng lớp:

| Lớp | Thông tin cần thu | Ví dụ nguồn quan sát |
|---|---|---|
| Process FD | Tổng FD, limit soft/hard, FD theo loại | `/proc/<pid>/fd`, process metrics, service limit |
| System file table | File handle đã cấp và giới hạn hệ thống | OS counters như file-nr/file-max trên Linux |
| Socket | TCP/UDP state, established, close-wait, time-wait | `ss`, network stack metrics |
| Port | Ephemeral range, bind/connect failure | OS configuration và socket error log |
| Conntrack/NAT | Current entries, maximum, insert/drop failure | Gateway/firewall metrics |
| Listen queue | Queue depth, overflow/drop | Socket diagnostics và kernel counters |
| Application pool | Active/idle/pending, acquire wait, timeout | HTTP/database/broker client metrics |
| Runtime | Thread count, event-loop delay, blocked task | JFR, thread dump và runtime metrics |

Các lệnh chẩn đoán phải chạy với quyền và phạm vi phù hợp. Ví dụ trên Linux:

```bash
ulimit -n
cat /proc/<pid>/limits
ls /proc/<pid>/fd | wc -l
ss -s
ss -tan state time-wait
```

Các lệnh trên chỉ đọc thông tin. `ulimit -n` trong shell chỉ mô tả limit của shell hiện tại; để biết limit của service, kiểm tra process thực tế hoặc cấu hình service manager/container. Không dùng một lệnh snapshot làm kết luận cuối cùng.

## 7. Dấu hiệu chẩn đoán theo loại lỗi

| Triệu chứng | Khả năng cần kiểm tra | Bằng chứng phân biệt |
|---|---|---|
| Mở file và socket cùng thất bại | Process/system FD exhaustion | `EMFILE`/`ENFILE`, FD count và limit |
| Chỉ outbound connect thất bại | Ephemeral port, conntrack, route hoặc dependency | Bind/connect errno, port range, conntrack metrics |
| Server không accept connection mới | Accept queue, FD, event loop hoặc worker saturation | Listen queue, accept rate, FD và event-loop delay |
| FD tăng liên tục sau mỗi request | Resource leak | FD slope, open file/socket type, post-load baseline |
| Nhiều CLOSE_WAIT | Ứng dụng local chưa đóng socket sau khi peer đóng | Socket owner PID, connection lifecycle và close path |
| Nhiều TIME_WAIT | Nhiều connection đóng gần đây | Active closer, connection reuse và rate |
| Connection pool acquire timeout nhưng FD còn | Pool capacity hoặc connection bị giữ lâu | Active/idle/pending, lease duration, slow query/request |
| Client bị drop qua gateway | NAT/conntrack hoặc network path | Gateway counters, flow logs và app socket state |

`CLOSE_WAIT` và `TIME_WAIT` có ý nghĩa khác nhau. CLOSE_WAIT thường cho biết peer đã đóng và local application còn phải đóng socket; số lượng tăng kéo dài có thể chỉ ra close path bị bỏ sót. TIME_WAIT là trạng thái TCP bình thường sau đóng connection; số lượng lớn cần phân tích theo connection churn, không mặc định là leak.

## 8. Quản lý connection pool và reuse

Connection pool giảm chi phí tạo connection và giúp giới hạn tài nguyên. Nhưng pool quá lớn có thể làm cạn FD/port hoặc làm dependency quá tải; pool quá nhỏ có thể tạo queue và timeout dù hệ thống còn capacity.

Các tham số cần quản lý:

- Maximum total connections và maximum per route/host.
- Minimum idle và idle eviction.
- Connection acquisition timeout.
- Connect timeout và response/read timeout.
- Keep-alive duration và maximum connection age.
- Validation of idle/stale connection.
- Retry policy và số lần retry.
- Cancellation/close behavior khi request bị timeout.
- Pool metrics: active, idle, pending, leased, max và acquire latency.

Không tăng `maxConnections` như cách chữa mọi timeout. Nếu dependency chỉ chịu được 500 connection, pool 5.000 có thể đẩy quá tải sang downstream. Cần tính budget theo tổng số instance và pool:

\[
Total\ connections \approx Instance\ count \times Per\ instance\ pool\ limit
\]

Thêm các connection quản trị, health check, background worker và client khác vào budget. Autoscaling có thể làm tổng connection tăng nhanh dù pool per-instance không đổi.

## 9. Java: đóng resource đúng vòng đời

Với file/stream/socket, nên dùng `try-with-resources` để đóng resource khi block kết thúc, kể cả khi có exception:

```java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
```

Với socket:

```java
try (Socket socket = new Socket()) {
    socket.connect(remoteAddress, connectTimeoutMillis);
    socket.setSoTimeout(readTimeoutMillis);
    // Exchange data using bounded reads/writes.
}
```

Trong code production, connection pooling thường quản lý lifecycle thay vì tạo socket mới cho mỗi request. Khi dùng HTTP client, database driver hoặc broker client, cần tuân thủ API close/return resource của thư viện. Ví dụ, đóng response body và trả connection về pool sau khi đọc xong; đóng pool khi application shutdown.

`try-with-resources` chỉ giải quyết resource nằm trong lexical scope. Nó không tự đóng resource được chuyển cho component khác hoặc được giữ trong collection lâu dài. Cần xác định ownership: component nào acquire, component nào close, và khi cancellation/shutdown xảy ra ai chịu trách nhiệm.

## 10. Timeout, cancellation và connection leak

Một request bị timeout ở caller không nhất thiết dừng công việc ở server. Nếu cancellation không truyền xuống socket, database query hoặc async task, resource có thể tiếp tục bị giữ.

Một deadline end-to-end nên được chia thành budget cho:

- Queue wait.
- Connection pool acquire.
- DNS/connect/TLS handshake.
- Request/response I/O.
- Retry và backoff.
- Cleanup/cancellation.

Tổng budget không được vượt deadline của caller. Khi timeout, phải đóng/cancel operation theo semantics của client và giải phóng connection/stream. Retry nên dùng cùng operation identity nếu thao tác có side effect, đồng thời giới hạn retry budget.

Theo dõi connection age và time-in-use. Một pool có nhiều connection active lâu bất thường có thể phản ánh request bị treo hoặc response body chưa được tiêu thụ. Đừng chỉ xem pool active count; cần xem thời gian giữ connection và nguyên nhân waiter.

## 11. Backpressure và giới hạn tài nguyên

Khi FD/socket gần ngưỡng, hệ thống nên giảm nhận thêm công việc thay vì để mọi request cùng thất bại:

- Bounded queue và concurrency limit.
- Admission control dựa trên pool/FD headroom.
- Bulkhead tách critical dependency khỏi background traffic.
- Load shedding cho request không thiết yếu.
- Timeout và cancellation để giải phóng resource.
- Circuit breaker khi dependency không thể nhận thêm connection.
- Rate limit và retry budget để tránh connection storm.
- Graceful degradation: từ chối có kiểm soát hoặc tạm hoãn tác vụ không quan trọng.

Ngưỡng admission control cần có headroom cho listener, log, monitoring, health check và recovery. Không chờ tới đúng limit của OS mới phản ứng; ở ngưỡng đó service có thể không mở được FD cần cho cleanup hoặc chẩn đoán.

## 12. Thiết kế fault injection an toàn

FD/port exhaustion có thể làm mất khả năng quản trị host nếu áp dụng sai phạm vi. Chỉ gây lỗi trong process/container/network namespace test được cô lập và có thể tái tạo.

Trước khi chạy:

1. Xác nhận đúng process/container và giới hạn tài nguyên riêng.
2. Dùng test namespace hoặc host chuyên dụng; không thay đổi global limit của máy dùng chung.
3. Xác định số FD cần cho listener, telemetry, cleanup và health check.
4. Chốt workload, thời gian fault và stop condition.
5. Đảm bảo có kênh quản trị ngoài process đang thử.
6. Lưu baseline FD/socket/port/pool metrics.
7. Chuẩn bị cách dừng workload và restart process test.

Không tạo hàng loạt connection tới endpoint production hoặc làm cạn ephemeral port trên host dùng chung. Không thay đổi conntrack/global kernel limit trên node dùng chung để thử nghiệm. Dùng network namespace, container quota hoặc service giả lập được kiểm soát.

## 13. Ma trận kịch bản kiểm thử

| Kịch bản | Cách tạo điều kiện trong môi trường cô lập | Hành vi cần xác minh |
|---|---|---|
| Process FD limit thấp | Chạy service test với per-process FD limit nhỏ | Lỗi được xử lý có kiểm soát; không crash loop; resource được đóng |
| FD leak theo request | Lặp thao tác mở file/socket có instrumentation | FD count không tăng vô hạn và trở về gần baseline |
| Connection pool cạn | Giữ connection trong test dependency để pool đạt max | Acquire timeout có giới hạn; queue không tăng vô hạn |
| Socket không được đóng | Mô phỏng peer close hoặc exception path | CLOSE_WAIT không tăng kéo dài; close path được gọi |
| Outbound connection churn | Tạo nhiều kết nối ngắn hạn trong namespace test | Ephemeral port và TIME_WAIT được quan sát; reuse/pooling hoạt động |
| Ephemeral port exhaustion | Giới hạn port range trong network namespace test | Connect fail được phân loại; retry không tạo storm |
| Listen backlog pressure | Giảm accept rate hoặc làm server test accept chậm | Queue/overflow được đo; readiness và backpressure đúng |
| Conntrack pressure | Dùng network lab có giới hạn riêng | Gateway drops được phát hiện và không nhầm với FD exhaustion |
| Dependency slow/hang | Delay response và giữ socket có kiểm soát | Timeout/cancellation giải phóng resource và pool phục hồi |
| Restart dưới tải | Restart một instance test khi có in-flight connection | Request retry an toàn, connection cũ đóng và pool tái tạo |

Không gộp nhiều fault trong lần đầu nếu cần xác định nguyên nhân. Có thể chạy compound scenario sau khi từng giới hạn đã được hiểu và có stop condition riêng.

## 14. Workload và các giai đoạn đo

Một test nên gồm:

1. **Baseline:** tải ổn định; ghi FD, socket state, pool, port usage và SLI.
2. **Ramp-up:** tăng concurrency/connection rate theo bước để tìm điểm bão hòa.
3. **Fault window:** áp dụng giới hạn hoặc leak pattern đã định; tiếp tục workload.
4. **Saturation:** giữ tải ngắn trong giới hạn an toàn để quan sát backpressure và lỗi.
5. **Fault removal:** dừng injector hoặc workload gây leak; không xóa trạng thái bằng thao tác mù.
6. **Recovery:** đóng resource, drain queue, tái tạo connection và theo dõi FD/port trở về mức ổn định.
7. **Post-recovery:** tiếp tục tải để xác minh không còn leak hoặc connection churn bất thường.

Với open-loop workload, ghi offered rate và achieved throughput. Với closed-loop, ghi concurrency và response time vì throughput có thể tự giảm khi hệ thống chậm. Load generator không được trở thành bottleneck; theo dõi CPU, socket và scheduling delay của generator.

## 15. Metric, log và SLI/SLO

### 15.1. Resource metrics

- FD count theo process và FD limit.
- System-wide file table usage.
- Socket count theo TCP state: established, listen, close-wait, time-wait và các state liên quan.
- Outbound connect/bind error theo errno.
- Ephemeral port range và port allocation failure.
- Conntrack/NAT current entries, max và drop.
- Listen queue depth/overflow và accept rate.
- Pool active/idle/pending/max, acquire wait và timeout.
- Thread/event-loop delay, worker saturation và cancellation count.

### 15.2. User-facing SLI

| SLI | Ý nghĩa |
|---|---|
| Request success/error rate | Tỷ lệ hành trình được phục vụ |
| p95/p99 latency | Tác động ở tail khi resource gần cạn |
| Connection establishment success | Khả năng tạo kết nối mới |
| Pool acquire latency/timeout | Thời gian chờ resource trong pool |
| Rejected/queued request | Hiệu quả admission control và backpressure |
| Recovery duration | Thời gian resource và SLI trở lại ổn định |

SLO cần xác định population, denominator, time window và ngưỡng trước test. Ví dụ minh họa: 99,9% request của critical journey thành công trong cửa sổ test; p99 không vượt ngưỡng đã duyệt; sau khi fault được loại bỏ, FD/socket/pool trở về baseline envelope trong recovery objective. Giá trị thực tế phụ thuộc capacity và business contract.

Không chỉ theo dõi tổng FD. Metric nên có phân loại theo process/service và liên kết với workload phase. Tránh gắn từng remote IP hoặc FD number làm label có cardinality cao; dùng log/trace sampling để điều tra chi tiết.

## 16. Recovery sau khi resource được giải phóng

Khôi phục không đơn giản là tăng limit. Cần xác định nguyên nhân và bảo đảm resource thực sự được thu hồi:

1. Giảm hoặc dừng nguồn tạo connection/file theo runbook.
2. Xác định resource owner và phân biệt leak với workload hợp lệ.
3. Đóng/cancel request, stream hoặc socket hết hạn theo semantics của ứng dụng.
4. Drain hoặc restart process nếu cần và được phép; bảo toàn in-flight operation theo contract.
5. Xác minh FD count, socket state, pool và port allocation trở về mức ổn định.
6. Mở lại traffic theo giai đoạn; quan sát connection creation và reuse.
7. Đối chiếu operation đã ACK, request timeout/unknown và side effect để tránh mất/trùng.
8. Theo dõi thêm một cửa sổ post-recovery để phát hiện leak tái diễn.

Tăng `ulimit`, ephemeral port range hoặc pool size có thể giảm triệu chứng nhưng không sửa leak. Tăng limit mà không tính memory/kernel overhead có thể làm host mất ổn định hoặc đẩy quá tải sang dependency. Thay đổi limit cần dựa trên capacity model và được kiểm chứng riêng.

## 17. Ví dụ thực hành: HTTP client giữ response body

Một Java service gọi Inventory API qua HTTP client. Mỗi request mở response nhưng một nhánh xử lý lỗi không đóng body. Khi traffic tăng, connection không được trả về pool, FD và active connection tăng dần; các request sau chờ acquire rồi timeout.

**Giả thuyết:** khi response body luôn được consume/close, pool có giới hạn và cancellation hoạt động, FD count ổn định qua soak test; khi fault injection mô phỏng nhánh lỗi, resource được giải phóng và SLI phục hồi sau khi fault kết thúc.

**Chuẩn bị:** ghi JDK/client version, pool config, per-process FD limit, workload profile và baseline FD/socket/pool metrics. Mỗi operation có request ID và trace ID.

**Workload:** giữ arrival rate ổn định, tăng dần concurrency theo các bậc. Theo dõi active/idle/pending pool, FD count, socket states, p99 và generator health.

**Fault:** làm response chậm hoặc trả lỗi để đi qua nhánh exception đã xác định trong test. Xác minh fault tới đúng dependency; không tạo kết nối hàng loạt tới dịch vụ thật ngoài phạm vi.

**Quan sát:** FD/socket có tăng sau mỗi batch không? Pool pending có tăng liên tục không? CLOSE_WAIT có tích lũy không? Request timeout có đóng/cancel operation và trả resource về pool không?

**Recovery:** dừng fault, chờ request hoàn tất/cancel, đóng resource còn giữ theo runbook và tiếp tục workload. Đo thời gian pool/FD trở lại envelope và xác minh không còn slope tăng.

**Đối chiếu:** request đã ACK phải có kết quả nghiệp vụ hợp lệ; request unknown được tra cứu trước retry; không có side effect trùng. Nếu service healthy nhưng FD tiếp tục tăng qua mỗi chu kỳ, test chưa PASS.

## 18. Mẫu kế hoạch kiểm thử FD/socket/port exhaustion

```yaml
connection_resource_experiment:
  experiment_id: java-http-client-resource-limit-01
  scope:
    environment: isolated_test
    service: approved_test_service
    dependency: controlled_http_stub
  limits:
    process_fd_limit: approved_test_limit
    connection_pool_max: approved_pool_size
    ephemeral_port_scope: isolated_network_namespace
  workload:
    model: open_loop
    offered_rate: approved_rate
    concurrency_steps: approved_steps
    duration: approved_window
    continue_during_recovery: true
  fault:
    type:
      - delayed_dependency_response
      - controlled_resource_retention
    fault_id: connection-resource-fault-01
    target: controlled_test_dependency
  measurements:
    - process_fd_count_and_limit
    - system_file_table_usage
    - tcp_state_distribution
    - connect_bind_error_rate
    - ephemeral_port_and_conntrack_usage
    - pool_active_idle_pending_and_wait
    - request_success_error_and_p99
    - resource_recovery_duration
  acceptance:
    no_unbounded_fd_growth: true
    pool_wait_within_slo: true
    resources_released_after_fault: true
    no_lost_or_duplicate_operation: true
  stop_conditions:
    - host_or_shared_namespace_impact
    - management_channel_at_risk
    - dependency_safety_threshold_exceeded
    - unexpected_data_integrity_violation
```

Các giá trị `approved_*` phải được thay bằng giới hạn của môi trường test. Template không phải cấu hình để làm cạn tài nguyên host hoặc network production.

## 19. PASS, FAIL và INCONCLUSIVE

**PASS** khi:

- Fault được xác minh đúng process/namespace/dependency.
- Hệ thống phát hiện hoặc giới hạn resource exhaustion trước khi gây cascade ngoài phạm vi.
- FD/socket/port/pool có giới hạn và không tăng vô hạn qua workload.
- Timeout, cancellation và close path giải phóng resource.
- Request path đạt SLI/SLO trong mức fault được duyệt hoặc degrade theo contract.
- Resource trở về baseline envelope trong recovery objective.
- Không mất hoặc tạo trùng side effect; operation unknown được reconciliation.
- Artifact đủ để xác định nguyên nhân, impact và recovery.

**FAIL** khi:

- FD leak hoặc socket leak tăng liên tục và làm service mất khả năng nhận request.
- Process/system limit bị chạm mà không có backpressure hoặc xử lý lỗi an toàn.
- Port/conntrack exhaustion gây outage vượt SLO.
- Connection pool chờ vô hạn hoặc retry tạo connection storm.
- Resource không được thu hồi sau fault hoặc recovery vượt objective.
- Có mất dữ liệu hoặc duplicate side effect do timeout/retry.

**INCONCLUSIVE** khi fault không được xác minh, generator không đạt tải, thiếu telemetry để phân biệt FD/port/conntrack, hoặc môi trường bị tác động ngoài phạm vi; chưa có vi phạm bắt buộc khác được xác minh.

Không kết luận PASS chỉ vì service restart xong hoặc limit được tăng. Cần chứng minh nguyên nhân đã được xử lý, resource không tiếp tục rò rỉ và SLI/data invariant đã phục hồi.

## 20. Điều kiện dừng và an toàn

Stop condition phải được xác định trước:

- Fault tác động ra ngoài process/container/network namespace test.
- Host quản trị, agent giám sát hoặc kênh truy cập có nguy cơ mất FD/socket.
- Shared dependency/NAT/conntrack bị ảnh hưởng.
- Error rate, queue, CPU hoặc memory vượt ngưỡng dừng.
- Có dấu hiệu mất operation hoặc duplicate side effect ngoài fixture.
- Load generator hoặc telemetry không còn đủ tin cậy.
- Không thể dừng fault hoặc khôi phục process test an toàn.

Khi dừng, ngắt fault theo runbook, giảm tải, giữ artifact và phục hồi service test. Không nâng global OS limit hoặc xóa connection state trên host dùng chung để che lỗi. Ghi rõ phần test chưa hoàn tất và phân loại INCONCLUSIVE nếu không có đủ bằng chứng.

## 21. Những sai lầm thường gặp

- **Coi FD, socket và port là một loại tài nguyên.** Bỏ qua vị trí giới hạn thực tế.
- **Chỉ kiểm tra `ulimit` trong shell.** Service có thể chạy với limit khác.
- **Coi TIME_WAIT là leak.** Bỏ qua TCP lifecycle và active closer.
- **Bỏ qua CLOSE_WAIT.** Socket có thể đang chờ ứng dụng local đóng.
- **Tăng pool/FD limit ngay khi timeout.** Có thể đẩy quá tải sang kernel hoặc dependency.
- **Không theo dõi conntrack/NAT.** Client có thể thất bại dù FD còn trống.
- **Chỉ đo connection count.** Không biết pool pending, acquire wait hoặc connection age.
- **Không đóng response body/stream.** Resource bị giữ qua nhánh lỗi.
- **Timeout caller nhưng không cancel operation.** Socket và worker tiếp tục bị chiếm.
- **Dùng retry không giới hạn.** Tạo connection storm khi dependency suy giảm.
- **Không test recovery dưới tải.** Không biết pool và resource có trở lại ổn định hay không.
- **Không đối chiếu operation unknown.** Retry có thể tạo side effect trùng.

Cạn file descriptor, socket hoặc cổng kết nối có thể làm service mất khả năng mở file, accept request hoặc gọi dependency dù các tài nguyên khác còn bình thường. Chẩn đoán đúng cần tách FD limit, socket lifecycle, ephemeral port, TIME_WAIT, NAT/conntrack, backlog và connection pool. Reliability test phải tạo giới hạn trong môi trường cô lập, giữ workload có kiểm soát, quan sát resource theo process và network path, rồi xác minh cleanup, SLI/SLO và operation integrity sau recovery. Chỉ khi resource trở về trạng thái ổn định và hành trình người dùng được phục hồi, nhóm mới có bằng chứng rằng exhaustion đã được xử lý thay vì chỉ bị che bởi việc tăng limit hoặc restart process.
