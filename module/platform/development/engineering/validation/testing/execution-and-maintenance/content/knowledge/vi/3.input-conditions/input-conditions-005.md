# Kiểm tra tài nguyên, dung lượng, kết nối và giới hạn hệ thống

Trước khi chạy một đợt kiểm thử, nhóm cần xác nhận rằng cả hệ thống được kiểm thử lẫn hạ tầng thực thi kiểm thử đều có đủ tài nguyên và có thể giao tiếp với nhau theo đúng cấu hình. Một máy chủ vẫn phản hồi yêu cầu đơn lẻ có thể hết bộ nhớ khi chạy đồng thời; một API có thể hoạt động nhưng connection pool đã gần cạn; một CI runner có thể thiếu dung lượng đĩa để lưu log và artifact. Nếu không kiểm tra các điều kiện này, nhóm dễ nhầm lỗi môi trường hoặc giới hạn hạ tầng thành lỗi sản phẩm, đồng thời tạo ra kết quả không thể tái lập.

Trong phạm vi vận hành kiểm thử, **điều kiện tài nguyên** bao gồm CPU, bộ nhớ, lưu trữ, I/O, băng thông, kết nối, tiến trình, luồng, hàng đợi, quota và các giới hạn cấu hình. Việc kiểm tra phải bao phủ đường đi từ máy chạy test đến các dịch vụ phụ thuộc, cũng như các thành phần được dùng để tạo tải, lưu kết quả và thu thập bằng chứng.

## 1. Mục tiêu và phạm vi kiểm tra

Kiểm tra tài nguyên và giới hạn hệ thống nhằm trả lời bốn câu hỏi:

1. Các thành phần cần thiết có đủ tài nguyên để thực thi phạm vi kiểm thử dự kiến không?
2. Máy chạy test có kết nối được đến đúng môi trường, cổng, giao thức và dịch vụ phụ thuộc không?
3. Những quota, ngưỡng, pool và giới hạn cấu hình nào có thể chặn hoặc làm suy giảm kết quả?
4. Nhóm có thể quan sát được tình trạng trước, trong và sau khi chạy để phân biệt lỗi sản phẩm với lỗi hạ tầng không?

Phạm vi cần xem xét tối thiểu gồm:

- **Test runner:** máy cá nhân, máy ảo, container, agent hoặc CI runner chạy test.
- **Hệ thống đích:** ứng dụng, API, worker, cơ sở dữ liệu, cache, message broker và các dịch vụ liên quan.
- **Đường truyền:** DNS, định tuyến, firewall, proxy, network policy, TLS, cổng và băng thông.
- **Nền tảng vận hành:** máy chủ, container runtime, Kubernetes hoặc nền tảng cloud, hệ điều hành và tài nguyên dùng chung.
- **Hệ thống hỗ trợ:** nơi lưu artifact, log, report, test management, secret store và dịch vụ giả lập.

Một bài kiểm tra kết nối từ laptop của kỹ sư không thay thế được kiểm tra từ CI runner nếu test thực tế chạy trong CI. Mỗi nguồn thực thi có thể đi qua mạng, proxy, DNS, quyền truy cập và giới hạn tài nguyên khác nhau.

## 2. Lập bản đồ tài nguyên và phụ thuộc

Trước khi đo, hãy lập danh sách thành phần theo luồng kiểm thử. Với mỗi thành phần, ghi vai trò, nơi triển khai, chủ sở hữu, phụ thuộc, nguồn tài nguyên và cách quan sát.

| Thành phần | Tài nguyên cần kiểm tra | Kết nối/phụ thuộc cần xác minh | Bằng chứng gợi ý |
|---|---|---|---|
| Test runner/CI agent | CPU, RAM, đĩa, số process/thread, network | Runner đến hệ thống đích, registry, artifact store | Metrics runner, job log, cấu hình agent |
| API/application | CPU, RAM, worker/thread pool, file descriptor, connection pool | Load balancer, DB, cache, service nội bộ | Metrics, health endpoint, application log |
| Cơ sở dữ liệu | RAM, CPU, dung lượng, IOPS, connection limit, lock | App đến DB, replication hoặc storage | DB metrics, trạng thái pool, log truy vấn |
| Cache | RAM, eviction, kết nối, throughput | App đến cache, cluster node | Memory usage, hit/miss, eviction, connection count |
| Message broker/worker | Queue depth, disk, memory, consumer, lag | Producer, broker, consumer | Queue metrics, consumer lag, dead-letter queue |
| Dịch vụ bên ngoài/sandbox | Quota, rate limit, timeout, quota theo tài khoản | DNS, TLS, endpoint, allowlist | Response header, dashboard, log tích hợp |
| Artifact/log store | Dung lượng, quota, tốc độ ghi, retention | Runner đến nơi lưu | Dung lượng còn lại, upload result, retention config |

Vẽ luồng yêu cầu giúp tìm ra điểm nghẽn bị bỏ sót. Ví dụ, một test đặt hàng có thể đi qua runner → gateway → order API → database → message broker → notification worker. Nếu chỉ kiểm tra CPU của order API mà không xem connection pool của DB hoặc queue depth của broker, nhóm chưa kiểm tra đủ đường đi.

Mỗi phụ thuộc nên có một định danh ổn định: tên môi trường, hostname hoặc service name, port, giao thức, namespace, phiên bản và chủ sở hữu. Không ghi secret, token hoặc mật khẩu vào sơ đồ hay tài liệu kiểm tra.

## 3. Kiểm tra CPU, bộ nhớ và tài nguyên thực thi

### 3.1. CPU

CPU ảnh hưởng đến tốc độ xử lý của ứng dụng và khả năng tạo tải của test runner. Cần quan sát nhiều khía cạnh:

- Mức sử dụng CPU trung bình và theo từng khoảng thời gian; xem cả đỉnh tải và percentile phù hợp với thời lượng kiểm thử.
- Run queue, load average hoặc số tác vụ đang chờ CPU.
- CPU throttling khi container bị giới hạn quota.
- CPU steal trên máy ảo nếu hypervisor đang chia sẻ CPU.
- Mức sử dụng của từng tiến trình hoặc container, để xác định thành phần tiêu thụ tài nguyên.

CPU trung bình thấp không đảm bảo hệ thống không nghẽn. Một tác vụ đơn luồng có thể bão hòa một core trong khi tổng CPU của máy nhiều core vẫn thấp. Container cũng có thể bị throttle do giới hạn CPU dù máy chủ vật lý còn dư tài nguyên.

### 3.2. Bộ nhớ

Kiểm tra RAM khả dụng, working set, mức sử dụng heap, garbage collection, cache, swap và giới hạn bộ nhớ của container. Cần phân biệt bộ nhớ đã cấp phát với bộ nhớ thực sự đang dùng và bộ nhớ mà hệ điều hành có thể thu hồi.

Các dấu hiệu cần điều tra gồm:

- Bộ nhớ khả dụng giảm đều trong thời gian chạy hoặc không phục hồi sau khi test kết thúc.
- Tăng swap, page fault hoặc garbage collection kéo dài.
- Container bị OOMKilled hoặc tiến trình bị hệ điều hành kết thúc.
- Heap, direct memory hoặc native memory tăng vượt dự kiến.
- Test runner hết RAM khi tạo nhiều browser, worker hoặc report song song.

Khi kiểm tra container, hãy so sánh mức dùng thực tế với `memory limit` của container và quota của namespace. Chỉ nhìn RAM tổng của host có thể bỏ sót việc container đã chạm giới hạn riêng.

### 3.3. Lưu trữ và I/O

Kiểm tra dung lượng còn trống, inode, tốc độ đọc/ghi, IOPS, độ trễ lưu trữ và giới hạn dung lượng volume. Test có thể ghi nhiều screenshot, video, trace, report, log, file tải xuống hoặc dữ liệu tạm; vì vậy dung lượng phải tính cả artifact phát sinh trong đợt và phần dự phòng.

Ổ đĩa còn dung lượng nhưng I/O latency cao vẫn có thể làm test chậm hoặc timeout. Ngược lại, inode cạn có thể khiến hệ thống không tạo được file dù dung lượng byte còn nhiều. Kiểm tra cả volume của runner, thư mục tạm, workspace CI, database volume và nơi lưu artifact.

### 3.4. Process, thread và file descriptor

Mỗi kết nối, socket, file mở hoặc worker có thể tiêu thụ một giới hạn của hệ điều hành hay runtime. Hãy kiểm tra:

- Giới hạn số process và thread của tài khoản, container hoặc hệ thống.
- Giới hạn file descriptor/socket mở trên mỗi process.
- Số kết nối TCP đang mở, trạng thái TIME_WAIT và cổng nguồn khả dụng.
- Thread pool, worker pool và số tác vụ đang chờ.
- Giới hạn PID hoặc `pids.max` của container khi có áp dụng.

Khi chạy browser automation song song, mỗi browser hoặc context có thể tạo nhiều process và file. Tăng số worker mà không kiểm tra giới hạn này có thể khiến runner thất bại trước khi hệ thống đích chịu tải đáng kể.

## 4. Kiểm tra dung lượng và năng lực phục vụ

Dung lượng (capacity) là mức tài nguyên hoặc lưu lượng mà thành phần có thể phục vụ trong một điều kiện xác định. Không có một con số dung lượng cố định cho mọi môi trường: năng lực phụ thuộc cấu hình, dữ liệu, độ phức tạp request, cache, phiên bản, tải nền và các phụ thuộc phía sau.

### 4.1. Xác định tải dự kiến

Trước khi chạy, chuyển kế hoạch kiểm thử thành các đại lượng có thể đo:

- Số người dùng hoặc virtual user đồng thời.
- Request/transaction mỗi giây và phân bố theo endpoint hoặc luồng nghiệp vụ.
- Kích thước request/response và dữ liệu cần đọc/ghi.
- Thời gian chạy, thời gian ramp-up, thời gian giữ tải và ramp-down.
- Tỷ lệ thao tác đọc/ghi, cache hit dự kiến và tác vụ nền phát sinh.
- Số test worker, browser, shard hoặc job CI chạy đồng thời.

Không nên chỉ dùng số virtual user để mô tả tải. Hai kịch bản có cùng số người dùng có thể tạo RPS khác nhau do think time, thời gian phản hồi và cách sinh request.

### 4.2. Ước tính đồng thời bằng định luật Little

Trong một hệ thống ổn định, định luật Little cho quan hệ gần đúng:

\[
L = \lambda \times W
\]

Trong đó:

- **L** là số yêu cầu trung bình đang ở trong hệ thống.
- λ là thông lượng trung bình (request/second).
- **W** là thời gian trung bình một yêu cầu ở trong hệ thống (second).

Ví dụ: nếu luồng có thông lượng 40 request/giây và thời gian phản hồi trung bình là 0,35 giây, số request trung bình đang được xử lý xấp xỉ 14. Đây là ước lượng cho trạng thái ổn định, không phải giới hạn đồng thời tối đa. Khi độ trễ tăng, số request tồn đọng có thể tăng theo và tạo áp lực lên thread pool, connection pool hoặc queue.

### 4.3. Tính headroom

Headroom là phần năng lực còn lại sau khi trừ mức sử dụng quan sát được. Với một tài nguyên có dung lượng hữu hạn:

\[
\text{Headroom} = \text{Capacity} - \text{Peak observed usage}
\]

\[
\text{Headroom (\%)} = \frac{\text{Capacity} - \text{Peak observed usage}}{\text{Capacity}} \times 100
\]

Ví dụ minh họa: volume có dung lượng 200 GB, mức dùng cao nhất dự kiến là 130 GB thì headroom là 70 GB, tương đương 35%. Nhóm cần xác định mức dự phòng phù hợp với tốc độ tăng log, dữ liệu và artifact trong suốt đợt. Một tỷ lệ dự phòng đạt yêu cầu với test ngắn có thể không đủ cho soak test kéo dài.

Với CPU, RAM, kết nối và IOPS, cần xem cả đỉnh ngắn hạn, xu hướng theo thời gian và ngưỡng throttling/timeout. Không nên kết luận chỉ từ một lần lấy mẫu.

### 4.4. Xác định điểm nghẽn đầu tiên

Năng lực của luồng thường bị giới hạn bởi thành phần yếu nhất trên đường đi. Một API có thể nhận nhiều request hơn mức database có thể xử lý; khi đó queue hoặc connection pool sẽ tích tụ. Hãy đánh giá từng tầng và ghi rõ giới hạn nào là giới hạn đã đo, giới hạn cấu hình hay giới hạn do nhà cung cấp công bố.

| Tầng | Chỉ số năng lực | Dấu hiệu bão hòa |
|---|---|---|
| Runner | Worker đồng thời, CPU, RAM, network | Tạo tải không tăng theo cấu hình, test timeout cục bộ |
| Gateway/API | RPS, latency, worker/thread pool | 429, 5xx, queue tăng, thread pool cạn |
| Database | Connections, query throughput, IOPS, lock wait | Pool acquire timeout, lock wait, query chậm |
| Cache | Ops/second, memory, hit ratio | Eviction tăng, latency tăng, connection errors |
| Broker | Message/second, queue depth, consumer lag | Hàng đợi tăng liên tục, consumer không bắt kịp |
| Storage | Throughput, IOPS, latency, free space | Ghi chậm, disk pressure, lỗi tạo file |
| External API | Quota, rate limit, concurrency cap | HTTP 429, quota exhausted, request bị trì hoãn |

## 5. Kiểm tra kết nối theo đúng đường đi

Kết nối cần được xác minh từ chính nguồn thực thi đến đúng đích. Một kiểm tra ping thành công chỉ cho biết một dạng kết nối IP có phản hồi; nó không chứng minh DNS, TCP port, TLS, xác thực ứng dụng hoặc quyền truy cập đều đúng.

### 5.1. DNS và định tuyến

- Hostname phân giải về địa chỉ mong đợi trong môi trường đang chạy test.
- Resolver, search domain và DNS policy của container/CI hoạt động.
- Đường định tuyến đến mạng đích tồn tại; VPN, proxy hoặc private endpoint được cấu hình đúng.
- Firewall, security group và network policy cho phép đúng luồng nguồn–đích–cổng.

Nếu laptop phân giải hostname thành địa chỉ nội bộ nhưng CI runner dùng DNS khác, test có thể đi đến endpoint sai hoặc không phân giải được. Hãy lưu hostname và kết quả phân giải cùng thời điểm kiểm tra.

### 5.2. TCP port và TLS

Kiểm tra cổng cần thiết có thể thiết lập kết nối từ runner. Sau đó kiểm tra TLS: hostname trong certificate, chuỗi chứng thư, thời hạn, SNI, phiên bản giao thức và cấu hình CA trust. Không bỏ xác minh certificate để làm cho test chạy qua; nếu môi trường dùng CA nội bộ, hãy cài đặt trust theo quy trình của môi trường.

### 5.3. HTTP/API và xác thực

Kiểm tra endpoint health hoặc một request nhẹ được cho phép, rồi xác minh:

- Đúng base URL, path, HTTP method và phiên bản API.
- Status code và response schema như mong đợi.
- Xác thực, vai trò và scope của tài khoản test.
- Header, proxy và cơ chế correlation ID.
- Timeout, retry và giới hạn request được áp dụng đúng.

Không dùng endpoint health đơn giản để kết luận mọi chức năng đã sẵn sàng. Health check có thể chỉ xác nhận tiến trình còn sống (liveness), trong khi readiness phải phản ánh khả năng phục vụ request cần thiết và các phụ thuộc bắt buộc.

### 5.4. Database, cache và broker

Ngoài việc mở được TCP port, cần xác minh handshake, xác thực, quyền tối thiểu và thao tác đọc/ghi phù hợp với phạm vi kiểm thử. Kiểm tra pool acquisition timeout, giới hạn kết nối, trạng thái replica, cluster membership, consumer group và queue routing nếu các thành phần đó được sử dụng.

Đối với dữ liệu dùng chung, xác minh namespace/schema, tenant, database hoặc queue đúng môi trường. Kết nối thành công đến nhầm môi trường có thể tạo ra kết quả nguy hiểm và làm sai dữ liệu.

## 6. Các giới hạn hệ thống thường gặp

Giới hạn có thể nằm ở hệ điều hành, runtime, container, nền tảng điều phối, database, gateway hoặc dịch vụ bên ngoài. Cần ghi cả giá trị hiện tại, giá trị cấu hình, phạm vi áp dụng và cách hệ thống phản ứng khi chạm giới hạn.

| Loại giới hạn | Ví dụ | Dấu hiệu khi chạm giới hạn | Cần kiểm tra |
|---|---|---|---|
| CPU quota | CPU limit của container | Throttling, latency tăng dù host còn CPU | CPU request/limit, throttled time |
| Memory limit | Container memory limit, heap max | OOMKilled, process restart, GC kéo dài | Working set, heap, native memory, limit |
| Process/PID | PID quota, process limit | Không tạo được process/thread mới | PID hiện tại, pids limit, thread count |
| File descriptor | `ulimit -n`, descriptor limit | Too many open files, không mở được socket/file | Limit và số descriptor đang dùng |
| Socket/port | Ephemeral port range, connection tracking | Lỗi bind/connect, nhiều TIME_WAIT | Port range, socket state, NAT table |
| Connection pool | DB/API pool max | Acquire timeout, request xếp hàng | Pool size, active/idle/pending, timeout |
| Database | Max connections, lock, statement timeout | Connection rejected, lock wait, query cancel | Server limit, reserved slots, workload khác |
| API quota | RPS, burst, daily quota | HTTP 429, quota exhausted | Limit theo key/tenant, reset window, Retry-After |
| Queue | Max queue length, message size | Publish bị từ chối, backlog tăng | Queue depth, consumer lag, retention |
| Storage | Volume quota, inode, IOPS | No space left, ghi chậm, upload fail | Byte, inode, latency, throughput |
| Payload/request | Body size, header size, timeout | 413, 431, 408 hoặc request bị đóng | Gateway, proxy, app limit và timeout |
| CI concurrency | Số job/agent/parallel slot | Job chờ, runner không được cấp | Quota, concurrency setting, queue time |

Một số giới hạn được áp dụng theo tài khoản hoặc tenant thay vì toàn hệ thống. Chẳng hạn, API sandbox có thể chia sẻ quota giữa nhiều nhóm; test runner tăng concurrency có thể tiêu thụ quota của một nhóm khác. Hãy hỏi chủ sở hữu dịch vụ về quota dùng chung và cửa sổ reset trước khi chạy.

### 6.1. Connection pool và timeout

Kích thước pool cần được xem cùng số replica và số tiến trình. Nếu mỗi replica có pool tối đa 30 kết nối và có 4 replica, ứng dụng có thể yêu cầu tối đa 120 kết nối đến DB. Cần cộng thêm các dịch vụ khác, tác vụ nền, công cụ quản trị và phần dự phòng để so sánh với giới hạn DB.

Không tăng pool một cách tùy tiện. Pool quá lớn có thể làm DB quá tải; pool quá nhỏ có thể khiến request xếp hàng dù DB còn năng lực. Hãy quan sát active, idle, pending, acquire wait và connection lifetime.

Timeout giữa các tầng cần có quan hệ hợp lý. Nếu timeout của client ngắn hơn thời gian xử lý hợp lệ của server, client có thể bỏ request trong khi server vẫn tiếp tục làm việc. Retry không có backoff có thể nhân tải lên dịch vụ đang quá tải. Dùng retry có giới hạn, backoff và jitter theo chính sách; ghi nhận attempt đầu tiên và các lần retry.

### 6.2. Rate limit và quota

Phân biệt giới hạn tốc độ tức thời, burst limit, quota theo phút/giờ/ngày và giới hạn đồng thời. Kiểm tra response header hoặc dashboard để biết cách tính quota và thời điểm reset. Khi gặp HTTP 429, lưu status, header liên quan, timestamp và request ID; không lặp request liên tục để cố vượt giới hạn.

Nếu mục tiêu là kiểm tra hành vi khi bị rate limit, phải đưa tình huống đó vào kế hoạch và dùng môi trường/tài khoản được phép. Nếu mục tiêu là kiểm tra chức năng thông thường, cần bảo đảm tải dự kiến nằm trong quota đã được cấp.

## 7. Công cụ kiểm tra thực tế

Chọn công cụ phù hợp với quyền truy cập và hệ điều hành. Các lệnh dưới đây chủ yếu đọc trạng thái; tên service, hostname, port và đường dẫn phải thay bằng giá trị đã được xác nhận trong kế hoạch.

### 7.1. Linux/container

```bash
# Dung lượng filesystem và inode
df -h
df -i

# Bộ nhớ và tải hệ thống
free -h
uptime

# Giới hạn file descriptor của shell hiện tại
ulimit -n

# Tổng quan socket và kết nối
ss -s

# Phân giải DNS
getent hosts api.test.example

# Kiểm tra TCP port từ đúng runner
nc -vz -w 3 api.test.example 443

# Kiểm tra HTTP/TLS và thời gian phản hồi
curl -sS -o /dev/null -w 'status=%{http_code} connect=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' https://api.test.example/health
```

Trong container dùng cgroup v2, có thể đọc các file giới hạn nếu quyền cho phép:

```bash
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current
```

Giá trị `max` thường biểu thị không đặt giới hạn tại cấp cgroup đó; vẫn cần kiểm tra giới hạn ở cấp cha hoặc nền tảng điều phối. Đường dẫn cgroup có thể khác theo runtime và phiên bản hệ thống.

### 7.2. Windows/PowerShell

```powershell
# Dung lượng các ổ đĩa
Get-PSDrive -PSProvider FileSystem

# Thông tin bộ nhớ hệ điều hành
Get-CimInstance Win32_OperatingSystem |
  Select-Object TotalVisibleMemorySize, FreePhysicalMemory

# Phân giải DNS
Resolve-DnsName api.test.example

# Kiểm tra TCP port từ đúng máy chạy test
Test-NetConnection api.test.example -Port 443

# Kết nối HTTP đến endpoint health đã được phê duyệt
Invoke-WebRequest -Uri 'https://api.test.example/health' -Method Get -TimeoutSec 10

# Số kết nối TCP theo trạng thái
Get-NetTCPConnection |
  Group-Object State |
  Select-Object Name, Count
```

Các lệnh này không thay thế dashboard của ứng dụng hoặc nền tảng. Ví dụ, `Get-PSDrive` cho biết dung lượng ổ đĩa nhìn thấy từ máy, nhưng không cho biết quota của một artifact store từ xa.

### 7.3. Kubernetes

Khi có quyền đọc cluster, các lệnh sau giúp kiểm tra tài nguyên và quota ở mức workload/namespace:

```bash
kubectl get pods -n test-namespace -o wide
kubectl top pods -n test-namespace
kubectl describe pod <pod-name> -n test-namespace
kubectl get resourcequota,limitrange -n test-namespace
kubectl get events -n test-namespace --sort-by=.lastTimestamp
```

Đối chiếu `requests` và `limits` của container với mức dùng thực tế. Kiểm tra restart count, OOMKilled, CPU throttling, pending pod, eviction và event liên quan. `kubectl top` phụ thuộc metrics pipeline; thiếu số liệu ở đây không chứng minh workload không dùng tài nguyên.

Không chạy lệnh thay đổi cấu hình, scale hoặc xóa tài nguyên trong bước preflight nếu chưa có quy trình và phê duyệt tương ứng. Mục tiêu ở đây là thu thập bằng chứng để quyết định Go/No-go.

## 8. Ngưỡng sẵn sàng và điều kiện Go/No-go

Ngưỡng phải được xác định theo kế hoạch kiểm thử, SLO, đặc tính hệ thống và rủi ro. Không có một ngưỡng CPU, RAM, latency hay headroom đúng cho mọi sản phẩm. Một hệ thống có thể chấp nhận CPU cao trong một đợt batch ngắn, trong khi một dịch vụ tương tác cần giữ đủ headroom để xử lý burst.

Mỗi gate nên có điều kiện đo, thời gian quan sát, nguồn dữ liệu, người xác nhận và phạm vi bị chặn khi không đạt.

| Gate | Điều kiện cần xác nhận | Ví dụ bằng chứng |
|---|---|---|
| Runner | Đủ CPU/RAM/đĩa và concurrency cho số worker dự kiến | Runner metrics, disk free, CI queue |
| Hệ thống đích | Không có dấu hiệu saturation bất thường trước khi chạy; quota đã biết | Dashboard CPU/memory, throttling, restart |
| Kết nối | DNS, TCP, TLS, auth và endpoint đúng từ runner | Kết quả kiểm tra có timestamp và endpoint |
| Database/cache/broker | Pool, quota, queue và quyền truy cập đủ cho phạm vi | Connection metrics, queue depth, DB status |
| Lưu trữ/bằng chứng | Đủ dung lượng và quyền ghi artifact/log | Upload thử, free space, retention policy |
| Giám sát | Có dashboard/log/trace để quan sát các tầng chính | Link dashboard, alert, correlation ID |
| An toàn phạm vi | Tải dự kiến, môi trường và cửa sổ chạy đã được xác nhận | Test plan và phê duyệt liên quan |

**No-go** khi một điều kiện bắt buộc không đạt, ví dụ runner gần hết đĩa, kết nối đến DB không ổn định, quota chưa được xác nhận hoặc không có khả năng quan sát một phụ thuộc trọng yếu. Nếu vấn đề chỉ ảnh hưởng đến một nhóm test, người điều phối có thể giới hạn phạm vi còn lại khi chứng minh được tính độc lập và ghi rõ phần bị chặn.

**Go có điều kiện** chỉ phù hợp khi ngoại lệ được cho phép, có đánh giá tác động, người có thẩm quyền chấp thuận và cách báo cáo giới hạn đã được thống nhất. Không dùng ngoại lệ để bỏ qua yêu cầu an toàn, bảo mật hoặc quyền sử dụng môi trường.

## 9. Theo dõi trong khi thực thi

Preflight là ảnh chụp tại một thời điểm. Tài nguyên và kết nối có thể thay đổi khi tải tăng, job khác chạy đồng thời hoặc dữ liệu tích lũy. Vì vậy, cần theo dõi trong toàn bộ đợt.

### 9.1. Thiết lập baseline

Trước khi tạo tải, ghi nhận mức nền của CPU, RAM, disk, network, connection pool, queue depth, latency và error rate. Nếu không có baseline, nhóm khó phân biệt tải do test tạo ra với tải nền vốn đã tồn tại.

### 9.2. Tăng tải có kiểm soát

Với kiểm thử tải hoặc kiểm thử hiệu năng, dùng các giai đoạn phù hợp với kế hoạch:

1. Smoke ở tải thấp để xác minh đường đi và tính đúng đắn.
2. Ramp-up theo từng nấc để quan sát điểm bắt đầu suy giảm.
3. Giữ tải ổn định đủ lâu để phát hiện tích lũy bộ nhớ, queue hoặc kết nối.
4. Ramp-down và quan sát khả năng phục hồi.

Ghi lại thời điểm mỗi nấc tải thay đổi để đối chiếu với metric và log. Không tăng đồng thời nhiều biến số nếu mục tiêu là xác định nguyên nhân điểm nghẽn.

### 9.3. Quan sát các chỉ số liên quan

- CPU usage, throttling, run queue và CPU steal.
- Memory working set, heap, GC, swap, OOM và restart.
- Disk free, inode, IOPS, throughput và I/O latency.
- Network throughput, retransmission, connection error và latency.
- Active/idle/pending connection, pool wait, timeout và connection reset.
- Request rate, latency p50/p95/p99, error rate, 429/5xx và timeout.
- Queue depth, consumer lag, retry và dead-letter count.
- Runner utilization, job queue time, worker count và thời gian upload artifact.

Chỉ số cần được đồng bộ thời gian giữa runner, ứng dụng và dịch vụ phụ thuộc. Nếu đồng hồ giữa các máy lệch đáng kể, causal analysis từ log có thể sai thứ tự. Ghi timezone và nguồn timestamp trong bằng chứng.

### 9.4. Điều kiện tạm dừng khi tài nguyên suy giảm

Tạm dừng phạm vi bị ảnh hưởng khi có dấu hiệu như OOM/restart, mất kết nối lặp lại, quota cạn, queue tăng không kiểm soát, disk gần đầy, latency vượt ngưỡng an toàn hoặc test runner không còn tạo tải ổn định. Lưu trạng thái, metric, log, build, cấu hình và tải tại thời điểm dừng. Nếu môi trường dùng chung, thông báo cho chủ sở hữu trước khi tiếp tục bất kỳ hoạt động có thể làm tăng tải.

## 10. Phân biệt lỗi tài nguyên với lỗi sản phẩm

Một timeout có thể do ứng dụng xử lý chậm, DB hết kết nối, runner quá tải, DNS lỗi hoặc mạng bị gián đoạn. Để tránh kết luận vội, đối chiếu bằng chứng ở cả phía client và server.

| Triệu chứng | Khả năng liên quan đến hạ tầng/tài nguyên | Hướng kiểm tra tiếp |
|---|---|---|
| Test timeout nhưng app log không có request | DNS, routing, firewall, TLS hoặc client không gửi được | Runner log, DNS, TCP, proxy, request ID |
| API latency tăng cùng DB pool pending | DB connection pool hoặc DB capacity | Pool metrics, DB connections, query/lock wait |
| 429 xuất hiện khi tăng worker | Rate limit/quota hoặc concurrency cap | Response headers, quota window, tenant key |
| Runner chậm trong khi app metrics bình thường | CPU/RAM/đĩa của runner hoặc network từ runner | Runner metrics, job queue, upload duration |
| Pod restart/OOMKilled khi tăng tải | Memory limit, leak, burst hoặc request sizing | Container memory, events, heap/GC, limit |
| Queue depth tăng dù API trả thành công | Consumer capacity, worker pool hoặc downstream dependency | Consumer lag, worker health, downstream latency |
| Lỗi chỉ xuất hiện ở CI | Khác biệt DNS, proxy, secret, quota hoặc tài nguyên runner | So sánh môi trường và cấu hình runner/CI |
| Lỗi chỉ xuất hiện khi chạy song song | Shared resource, lock, connection pool hoặc giới hạn concurrency | Chạy tuần tự đối chứng, theo dõi pool/lock/queue |

Một quy trình phân tích hữu ích là: xác định thời điểm và phạm vi lỗi; tìm request/correlation ID; đối chiếu client log với gateway và server log; kiểm tra tài nguyên ở cùng khoảng thời gian; sau đó tái hiện với tải thấp hơn hoặc môi trường đối chứng nếu phù hợp. Không loại một lỗi khỏi báo cáo chỉ vì môi trường có dấu hiệu thiếu tài nguyên; hãy ghi trạng thái môi trường và phân loại nguyên nhân bằng bằng chứng.

## 11. Ví dụ: chuẩn bị kiểm thử API đặt hàng

Một nhóm dự kiến chạy 40 request/giây trong 20 phút qua CI runner. Luồng đặt hàng gọi order API, database và message broker. Nhóm kiểm tra theo các bước sau:

**Bước 1 — Lập tải và phụ thuộc.** Ghi số worker, phân bố endpoint, kích thước payload, thời gian ramp-up và thời gian giữ tải. Xác nhận runner chạy trong cùng mạng được phép truy cập staging; liệt kê API, DB, broker và artifact store.

**Bước 2 — Kiểm tra runner.** Xác nhận CPU/RAM còn đủ cho load generator, đĩa đủ lưu log/report, số process và socket không sát giới hạn. Chạy smoke request từ chính runner và xác nhận artifact upload hoạt động.

**Bước 3 — Kiểm tra kết nối.** Xác minh DNS của API, TCP 443, TLS certificate, quyền của tài khoản test và endpoint health. Xác nhận kết nối DB/broker qua ứng dụng hoặc health check được phép; không dùng thao tác ghi tùy tiện lên dữ liệu dùng chung.

**Bước 4 — Kiểm tra capacity.** Xem CPU throttling và memory limit của API, DB connection count, pool pending, queue depth và consumer lag. Giả sử DB có giới hạn 120 kết nối: 10 kết nối dành cho quản trị, các dịch vụ khác dự kiến dùng 50, ứng dụng đặt hàng có thể dùng tối đa 40, còn 20 kết nối dự phòng. Đây là ngân sách minh họa; nhóm phải xác nhận số liệu thực tế và cách tính kết nối từ mọi replica.

**Bước 5 — Chạy thử và quan sát.** Bắt đầu bằng smoke, sau đó tăng tải theo từng nấc đã thống nhất. Nếu DB pool pending tăng liên tục và latency vượt ngưỡng, dừng tăng tải, lưu metric và log, rồi xác định giới hạn nằm ở pool, DB hay query. Không tăng pool chỉ để làm biến mất triệu chứng trước khi hiểu nguyên nhân.

**Bước 6 — Kết luận.** Báo cáo tải đạt được, latency/error rate, mức sử dụng tài nguyên, giới hạn đã chạm, thời gian phục hồi và các test bị chặn. Kết luận chỉ áp dụng cho build, cấu hình, dữ liệu, môi trường và tải đã ghi nhận.

## 12. Mẫu ghi nhận preflight và tài nguyên

Mẫu dưới đây giúp lưu trạng thái trước khi chạy và liên kết với test cycle. Giá trị chỉ là ví dụ; thay bằng dữ liệu từ môi trường thực tế.

```yaml
test_cycle: "order-api-capacity-01"
timestamp: "2026-12-11T09:00:00+07:00"
source_runner: "ci-runner-staging-03"
target_environment: "staging"
baseline:
  build: "build-2026.12.11.3"
  commit: "a1b2c3d"
  configuration: "order-staging-v4"
planned_load:
  request_rate_per_second: 40
  duration_minutes: 20
  ramp_up_minutes: 5
resources:
  runner_cpu: "PASS - evidence link"
  runner_memory: "PASS - evidence link"
  runner_disk: "PASS - evidence link"
  application_cpu_memory: "PASS - evidence link"
  database_connections: "PASS - evidence link"
  broker_queue_capacity: "PASS - evidence link"
connectivity:
  dns: "PASS - evidence link"
  tcp_tls: "PASS - evidence link"
  application_auth: "PASS - evidence link"
  dependencies: "PASS - evidence link"
limits:
  api_quota: "confirmed - owner/reference"
  database_max_connections: "confirmed - source"
  runner_concurrency: "confirmed - source"
monitoring:
  dashboard: "link-or-reference"
  log_query: "link-or-reference"
decision: "GO | NO_GO | GO_WITH_EXCEPTION"
exceptions: []
owner: "test-lead"
approver: ""
```

Không lưu secret, token hoặc giá trị xác thực trong mẫu. Dùng tham chiếu đến secret store hoặc hệ thống quản lý quyền nếu cần xác định credential được sử dụng.

## 13. Bằng chứng cần lưu và khả năng truy vết

Để kết quả có thể tái lập, hồ sơ kiểm tra nên chứa:

- Mã test cycle/test run, build, commit, cấu hình, môi trường và nguồn runner.
- Danh sách thành phần, hostname/service, port, giao thức và phụ thuộc đã kiểm tra.
- Kết quả DNS/TCP/TLS/HTTP, thời điểm, endpoint và correlation ID phù hợp.
- CPU, RAM, disk, I/O, network, connection pool, queue và quota trước/trong/sau đợt.
- Giá trị request/limit/quota, phạm vi áp dụng, nguồn xác nhận và người sở hữu.
- Tải dự kiến, tải thực tế, concurrency, ramp profile và các thay đổi trong lúc chạy.
- Log, metric, trace, screenshot dashboard và artifact có liên quan đến lỗi hoặc quyết định.
- Các lần No-go, pause/resume, ngoại lệ, quyết định chấp thuận và hành động khắc phục.

Đặt timestamp thống nhất, giữ nguyên kết quả thất bại và ghi lại khi cấu hình thay đổi. Bảo vệ log và artifact theo chính sách dữ liệu; loại bỏ hoặc che thông tin xác thực và dữ liệu cá nhân không cần thiết.

## 14. Checklist vận hành

**Trước khi chạy**

- [ ] Đã lập bản đồ runner, hệ thống đích và các dịch vụ phụ thuộc.
- [ ] Tải dự kiến, concurrency, thời lượng và phạm vi đã được xác nhận.
- [ ] CPU, RAM, disk, inode, I/O, process/thread và socket của runner đã được kiểm tra.
- [ ] Tài nguyên và giới hạn của ứng dụng, database, cache, broker và storage đã được kiểm tra.
- [ ] DNS, routing, TCP, TLS, authentication và endpoint đã được xác minh từ đúng runner.
- [ ] Connection pool, rate limit, quota, queue limit và timeout đã được xác nhận.
- [ ] Dashboard, log, trace, quyền truy cập và nơi lưu artifact hoạt động.
- [ ] Hard gate, ngưỡng, ngoại lệ và người quyết định Go/No-go đã rõ.

**Trong khi chạy**

- [ ] Có baseline trước tải và timestamp đồng bộ.
- [ ] Tải tăng theo từng giai đoạn đã thống nhất.
- [ ] CPU, memory, disk, network, pool, queue, latency và error rate được quan sát.
- [ ] Các dấu hiệu throttle, OOM, quota, timeout và restart được ghi nhận.
- [ ] Khi chạm điều kiện dừng, nhóm lưu bằng chứng và giới hạn đúng phạm vi.

**Sau khi chạy**

- [ ] Đã ghi tải thực tế và mức sử dụng tài nguyên cao nhất.
- [ ] Đã kiểm tra khả năng phục hồi và tài nguyên tồn dư sau khi tải kết thúc.
- [ ] Log, metric, trace, artifact và kết quả lỗi được lưu đúng nơi.
- [ ] Đã phân biệt lỗi sản phẩm, runner, mạng, quota và dịch vụ phụ thuộc bằng bằng chứng.
- [ ] Kết luận nêu rõ build, cấu hình, môi trường, tải và giới hạn áp dụng.

## 15. Nguyên tắc duy trì chất lượng kiểm thử

- **Kiểm tra từ đúng nguồn:** kết nối và quyền phải được xác minh từ máy hoặc container thực sự chạy test.
- **Đo cả hai phía:** theo dõi runner và hệ thống đích để phát hiện trường hợp công cụ tạo tải trở thành điểm nghẽn.
- **Biết giới hạn trước khi chạm ngưỡng:** ghi quota, pool, timeout và owner trước khi tăng concurrency.
- **Giữ headroom phù hợp:** dự phòng cho burst, tác vụ nền, log, artifact và thời lượng của đợt.
- **Không suy luận từ một chỉ số:** đối chiếu latency, error rate, queue, pool và tài nguyên theo cùng thời điểm.
- **Giữ lịch sử bằng chứng:** không xóa lần lỗi hoặc retry; liên kết mỗi kết quả với build và cấu hình cụ thể.
- **Cập nhật sau thay đổi:** khi scale, đổi runner, cấu hình mạng, pool hoặc quota, chạy lại các kiểm tra bị ảnh hưởng.

Kiểm tra tài nguyên, dung lượng, kết nối và giới hạn hệ thống là một phần của việc chuẩn bị và vận hành đợt kiểm thử. Khi các điều kiện này được đo, ghi nhận và theo dõi xuyên suốt, nhóm có thể tạo tải ổn định, phân loại thất bại chính xác hơn, quản lý defect dựa trên bằng chứng và duy trì test suite đáng tin cậy trong CI/CD.
